#!/usr/bin/env python3
"""由 funcs.txt 和 attach-ok.txt 生成 trace.bt。
用法: gen_bt.py funcs.txt attach-ok.txt > trace.bt
attach-ok.txt 每行 "<模块> <函数> <模式>"，只有在里面的才生成探针。
参数类型从 `bpftrace -lv` 的输出里读，每个函数按它的参数类型决定怎么取"连接记录指针"和"网络命名空间"。
trace.bt 运行时带三个参数：三个命名空间(client router server)的 inode 号，只记属于它们的命中。

每次命中打一行(字段用空格分开，最后的 | 后面是这个函数特有的附加字段)：
  T cpu comm pid tid sf pc 函数名 sk=指针 lp=本地端口 dp=对端端口 st=状态 | 附加
  T   = 距跟踪开始的纳秒
  sf  = net_rx_action 里置的标记(1 = 这个 CPU 正在跑收包软中断)
  pc  = 当前任务 thread_info 里的 preempt_count(十六进制)；0x100 位 = 正在软中断里(in_serving_softirq)
  函数名后面带 < 的是 fexit(函数返回)。
"""
import subprocess, sys

def sig(mod, fn, mode):
    kind = "fexit" if mode == "exit" else "fentry"
    out = subprocess.run(["bpftrace", "-lv", f"{kind}:{mod}:{fn}"], capture_output=True, text=True, stdin=subprocess.DEVNULL).stdout
    args, ret = [], None
    for line in out.splitlines()[1:]:
        line = line.strip()
        if not line: continue
        t, _, name = line.rpartition(" ")
        if name == "retval": ret = t.strip()
        else: args.append((t.strip(), name))
    return args, ret

NOFILTER = {"net_rx_action", "handle_softirqs", "process_backlog"}
EXTRA = {}

def build(mod, fn, mode):
    args, ret = sig(mod, fn, mode)
    kind = "fexit" if mode == "exit" else "fentry"
    pre, ns, sk = [], None, "0"
    def find(pred):
        for t, n in args:
            if pred(t.replace("const ", "")): return n
    a = find(lambda t: t == "struct sock *")
    s = find(lambda t: t == "struct socket *")
    b = find(lambda t: t == "struct sk_buff *")
    d = find(lambda t: t == "struct net_device *")
    nap = find(lambda t: t == "struct napi_struct *")
    if b and (a or s):
        pre.append(f"$skb = (struct sk_buff *)args.{b};")
    if a:
        pre.append(f"$sk = (struct sock *)args.{a};")
        ns = "$sk->__sk_common.skc_net.net->ns.inum"
    elif s:
        pre.append(f"$sk = ((struct socket *)args.{s})->sk;")
        ns = "$sk->__sk_common.skc_net.net->ns.inum"
    elif b:
        pre.append(f"$skb = (struct sk_buff *)args.{b};")
        pre.append("$sk = $skb->sk;")
        ns = "$skb->dev->nd_net.net->ns.inum"
    elif d:
        pre.append(f"$dev = (struct net_device *)args.{d};")
        pre.append("$sk = (struct sock *)0;")
        ns = "$dev->nd_net.net->ns.inum"
    elif nap:
        pre.append(f"$dev = ((struct napi_struct *)args.{nap})->dev;")
        pre.append("$sk = (struct sock *)0;")
        ns = "$dev->nd_net.net->ns.inum"
    else:
        pre.append("$sk = (struct sock *)0;")
        ns = None if fn in NOFILTER else "((struct task_struct *)curtask)->nsproxy->net_ns->ns.inum"
    if ret in ("struct sock *",) and mode == "exit":
        pre.append("$sk = (struct sock *)retval;")
    if ns and (a or s):
        # sk 可能还是空的(例如 inet_create 的时候 sock->sk 还没建)，空就按当前任务的命名空间算
        pre.append("$ns = ((struct task_struct *)curtask)->nsproxy->net_ns->ns.inum;")
        pre.append(f"if ($sk != 0) {{ $ns = {ns}; }}")
        cond = "@lab[$ns] == 1"
    elif ns and fn in NOFILTER:
        cond = "1"
    elif ns:
        pre.append(f"$ns = {ns};")
        cond = "@lab[$ns] == 1"
    else:
        cond = "1"
    # 这个函数特有的附加字段
    ex_fmt, ex_args = "", ""
    if fn == "tcp_v4_rcv" and mode == "entry":
        pre.append("$th = (struct tcphdr *)$skb->data;")
        ex_fmt = "rx %s sport=%u dport=%u syn=%d fin=%d rst=%d psh=%d ack=%d plen=%u seq=%u ack_seq=%u"
        ex_args = ("$skb->dev->name, bswap($th->source), bswap($th->dest), $th->syn, $th->fin, $th->rst, $th->psh, $th->ack, "
                   "$skb->len - ($th->doff * 4), bswap($th->seq), bswap($th->ack_seq)")
    elif fn in ("__tcp_transmit_skb", "tcp_transmit_skb") and mode == "entry":
        pre.append("$cb = (struct tcp_skb_cb *)$skb->cb;")
        ex_fmt = "tx flags=0x%x len=%u"
        ex_args = "$cb->tcp_flags, $skb->len"
    elif fn == "tcp_set_state":
        ex_fmt = "new_state=%d"; ex_args = "args.state"
    elif fn in ("tcp_write_xmit", "tcp_schedule_loss_probe") and mode == "exit":
        pre.append("$icsk = (struct inet_connection_sock *)$sk;")
        ex_fmt = "ret=%d icsk_pending=%d"; ex_args = "retval, $icsk->icsk_pending"
    elif fn == "inet_csk_complete_hashdance":
        ex_fmt = "child=%p child_lport=%u child_state=%d"
        ex_args = "args.child, args.child->__sk_common.skc_num, args.child->__sk_common.skc_state"
    elif fn in ("veth_xmit", "__netif_rx", "enqueue_to_backlog"):
        dv = "args.dev->name" if d else "$skb->dev->name"
        ex_fmt = "dev=%s"; ex_args = dv
    elif fn in ("veth_poll", "process_backlog"):
        ex_fmt = "dev=%s"; ex_args = "$dev->name" if nap else '"-"'
    elif fn == "tcp_v4_syn_recv_sock" or fn == "tcp_check_req" or fn == "inet_csk_accept":
        pass
    if mode == "exit" and ret and fn not in ("tcp_write_xmit", "tcp_schedule_loss_probe"):
        if ret == "struct sock *":
            ex_fmt, ex_args = "retsk=%p", "retval"
        elif ret != "void":
            ex_fmt, ex_args = "ret=%d", "(int64)retval"
    name = fn + ("<" if mode == "exit" else "")
    # 把 sk 相关字段统一打印；$sk 为空时是 0
    body = []
    body += pre
    body.append("$pc = ((struct task_struct *)curtask)->thread_info.preempt.count;")
    body.append("$lp = (uint64)0; $dp = (uint64)0; $st = -1;")
    body.append("if ($sk != 0) { $lp = (uint64)$sk->__sk_common.skc_num; $dp = (uint64)bswap($sk->__sk_common.skc_dport); $st = (int64)$sk->__sk_common.skc_state; }")
    fmt = f"%llu %d %s %d %d %d %x {name} sk=%p lp=%u dp=%u st=%d |" + (" " + ex_fmt if ex_fmt else "") + "\\n"
    a = "nsecs - @t0, cpu, comm, pid, tid, @sirq[cpu], $pc, $sk, $lp, $dp, $st" + (", " + ex_args if ex_args else "")
    body.append(f'if ({cond}) {{ printf("{fmt}", {a}); }}')
    extra = ""
    if fn == "net_rx_action":
        extra = "@sirq[cpu] = 1;" if mode == "entry" else "@sirq[cpu] = 0;"
        # 标记要先置好再打印(进入)，先打印再清掉(退出)
        if mode == "entry":
            body = [extra] + body
        else:
            body = body + [extra]
    return f"{kind}:{mod}:{fn} {{\n  " + "\n  ".join(body) + "\n}\n"

def main():
    funcs = [l.split() for l in open(sys.argv[1]) if l.strip() and not l.startswith("#")]
    ok = set(tuple(l.split()) for l in open(sys.argv[2]) if l.strip())
    out = ['BEGIN { @t0 = nsecs; @lab[$1] = 1; @lab[$2] = 1; @lab[$3] = 1; printf("READY\\n"); }']
    for mod, fn, mode in funcs:
        if (mod, fn, mode) in ok:
            out.append(build(mod, fn, mode))
        elif (mod, fn, "kprobe") in ok and mode == "entry":
            out.append("kprobe:FN {\n  $ns = ((struct net *)arg0)->ns.inum;\n  if (@lab[$ns] == 1) { printf(\"%llu %d %s %d %d %d %x FN(kprobe) sk=0x0 lp=0 dp=0 st=-1 |\\n\", nsecs - @t0, cpu, comm, pid, tid, @sirq[cpu], ((struct task_struct *)curtask)->thread_info.preempt.count); }\n}\n".replace("FN", fn))
    out.append("END { clear(@lab); clear(@sirq); delete(@t0); }")
    print("\n".join(out))
main()
