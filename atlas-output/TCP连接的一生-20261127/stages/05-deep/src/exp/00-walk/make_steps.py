#!/usr/bin/env python3
"""从 bpftrace 的原始输出生成 <标签>-steps.txt 和往 <标签>-summary.txt 追加汇总。
用法: make_steps.py <标签> <日志目录>
这个脚本只整理，不改跟踪结果。步骤的划分规则见下面 attribute()。"""
import re, sys, os, collections

LABEL, LOGDIR = sys.argv[1], sys.argv[2]
RUNS = [("", "第 1 遍"), (".run2", "第 2 遍"), (".run3", "第 3 遍")]

# 正文 §3 十六步各自调用链里的函数，顺序 = 正文里自上而下的顺序
STEPS = {
 1: ["__sys_socket", "__sock_create", "inet_create", "sk_alloc", "sock_init_data"],
 2: ["inet_bind", "__inet_bind", "inet_csk_get_port", "inet_listen", "inet_csk_listen_start", "inet_hash"],
 3: ["__sys_accept4", "do_accept", "inet_accept", "inet_csk_accept", "inet_csk_wait_for_connect"],
 4: ["__inet_stream_connect", "tcp_v4_connect", "inet_hash_connect", "tcp_connect", "tcp_transmit_skb", "inet_wait_for_connect"],
 5: ["net_rx_action", "process_backlog", "ip_local_deliver", "tcp_v4_rcv", "__inet_lookup_listener", "tcp_v4_do_rcv", "tcp_conn_request", "tcp_v4_send_synack"],
 6: ["tcp_v4_rcv", "tcp_v4_do_rcv", "tcp_rcv_synsent_state_process", "tcp_ack", "tcp_finish_connect"],
 7: ["tcp_v4_rcv", "tcp_check_req", "tcp_v4_syn_recv_sock", "inet_ehash_nolisten", "inet_csk_complete_hashdance"],
 8: ["inet_accept", "inet_csk_accept", "__inet_accept", "sock_graft", "tcp_recvmsg_locked", "sk_wait_data"],
 9: ["sock_write_iter", "inet_sendmsg", "tcp_sendmsg", "tcp_sendmsg_locked", "tcp_push"],
 10: ["tcp_push", "__tcp_push_pending_frames", "tcp_write_xmit", "tcp_cwnd_test", "tcp_nagle_test", "tcp_transmit_skb", "ip_queue_xmit", "veth_xmit"],
 11: ["tcp_v4_rcv", "tcp_v4_do_rcv", "tcp_rcv_established", "tcp_queue_rcv", "tcp_send_ack"],
 12: ["tcp_recvmsg_locked", "tcp_eat_recv_skb", "tcp_sendmsg_locked"],
 13: ["tcp_rcv_established", "tcp_ack", "tcp_clean_rtx_queue"],
 14: ["sock_close", "inet_release", "tcp_close", "__tcp_close", "tcp_close_state", "tcp_send_fin", "sock_orphan", "tcp_data_queue", "tcp_fin"],
 15: ["tcp_close_state", "tcp_rcv_state_process", "tcp_data_queue", "tcp_fin", "tcp_time_wait", "tcp_done", "inet_csk_destroy_sock"],
 16: ["tcp_rcv_state_process", "tcp_done", "inet_csk_destroy_sock", "tcp_v4_destroy_sock"],
}
WHO = {  # 正文说的"谁在动"
 1: "服务端的程序", 2: "服务端的程序", 3: "服务端的程序", 4: "客户端的程序", 5: "服务端一侧的软中断",
 6: "客户端一侧的软中断", 7: "服务端一侧的软中断", 8: "服务端的程序", 9: "客户端的程序", 10: "客户端的程序",
 11: "服务端一侧的软中断", 12: "服务端的程序", 13: "客户端一侧的软中断，再加客户端的程序",
 14: "客户端的程序，服务端一侧的软中断，服务端的程序", 15: "服务端的程序，客户端一侧的软中断", 16: "服务端一侧的软中断",
}
PKT_STEP = {1: 5, 2: 6, 3: 7, 4: 11, 5: 13, 6: 13, 7: 13, 8: 14, 9: 15, 10: 16}
# 包号 -> (flags 期望 "syn fin psh ack", 数据长度)
PKT_EXPECT = {1: ("S", 0), 2: ("S.", 0), 3: (".", 0), 4: ("P.", 6), 5: (".", 0), 6: ("P.", 6), 7: (".", 0), 8: ("F.", 0), 9: ("F.", 0), 10: (".", 0)}
TIMER = {0: "无", 1: "RETRANS(重发)", 2: "DACK(延迟确认)", 3: "PROBE0(零窗口探测)", 5: "LOSS_PROBE(尾部丢失探测)", 6: "REO_TIMEOUT(乱序)"}
DOC_FUNCS = []
for s in sorted(STEPS):
    for f in STEPS[s]:
        if f not in DOC_FUNCS: DOC_FUNCS.append(f)

LINE = re.compile(r"^(\d+) (\d+) (\S+) (\d+) (\d+) (\d+) ([0-9a-f]+) (\S+) sk=(\S+) lp=(\d+) dp=(\d+) st=(-?\d+) \|(.*)$")
class Ev:
    __slots__ = ("t", "cpu", "comm", "pid", "tid", "sf", "pc", "fn", "sk", "lp", "dp", "st", "extra", "idx", "step", "ctx", "raw")
def load(path):
    evs = []
    for i, line in enumerate(open(path, encoding="utf-8", errors="replace")):
        m = LINE.match(line.rstrip("\n"))
        if not m: continue
        e = Ev(); g = m.groups()
        e.t, e.cpu, e.comm, e.pid, e.tid, e.sf = int(g[0]), int(g[1]), g[2], int(g[3]), int(g[4]), int(g[5])
        e.pc, e.fn, e.sk, e.lp, e.dp, e.st, e.extra = int(g[6], 16), g[7].replace("(kprobe)", ""), g[8], int(g[9]), int(g[10]), int(g[11]), g[12].strip()
        e.idx, e.step, e.ctx, e.raw = i, None, "", line.rstrip("\n")
        evs.append(e)
    evs.sort(key=lambda e: e.t)  # 稳定排序：同一时刻保持文件里的先后
    return evs

def kv(e, key):
    m = re.search(r"\b%s=(\S+)" % re.escape(key), e.extra)
    return m.group(1) if m else None

def attribute(evs):
    """给每个事件标上它属于第几步(e.step)和属于哪个包的哪种处理(e.ctx)。返回包的信息。"""
    pkts = []              # 每个包: dict
    cur_rx = {}            # cpu -> 当前 tcp_v4_rcv 窗口
    cur_def = {}           # tid -> 延后处理窗口
    pending = []           # 进了待办队列、还没处理的包
    pre = collections.defaultdict(list)   # cpu -> 窗口外的收包路径事件，留给下一个 tcp_v4_rcv
    episode = {}           # cpu -> net_rx_action 进入时刻
    def close(cpu):
        p = cur_rx.get(cpu)
        if p is not None:
            p["rx_done"] = True
            if not p["direct"]: pending.append(p)
            cur_rx[cpu] = None
    for e in evs:
        f = e.fn
        # 窗口的结束：tcp_v4_rcv 的 fexit 在包被挂进待办队列时读不到有效的 skb，所以不能靠它；
        # 改为：下一个 ip_local_deliver、net_rx_action 返回、或者这个 CPU 上出现程序上下文(sf=0)的事件，就算这个包的窗口结束了
        if cur_rx.get(e.cpu) is not None and (e.sf == 0 or f in ("net_rx_action<", "ip_local_deliver")):
            close(e.cpu)
        if f == "net_rx_action": episode[e.cpu] = e.t
        if f == "tcp_v4_rcv":                       # 进入
            n = len(pkts) + 1
            p = dict(n=n, cpu=e.cpu, comm=e.comm, tid=e.tid, sf=e.sf, t=e.t, sk=e.sk, entry=e, direct=False, rx_done=False,
                     def_entry=None, ep=episode.get(e.cpu), pre=list(pre[e.cpu]), flags=None)
            th = {k: kv(e, k) for k in ("sport", "dport", "syn", "fin", "rst", "psh", "ack", "plen")}
            fl = ("S" if th["syn"] == "1" else "") + ("F" if th["fin"] == "1" else "") + ("R" if th["rst"] == "1" else "") + ("P" if th["psh"] == "1" else "") + ("." if th["ack"] == "1" else "")
            p["flags"], p["plen"] = fl, int(th["plen"] or 0)
            pkts.append(p); cur_rx[e.cpu] = p
            for x in pre[e.cpu]: x.ctx = "rx#%d" % n
            pre[e.cpu] = []
            e.ctx = "rx#%d" % n
            continue
        if e.sf == 1 and cur_rx.get(e.cpu) is not None:
            p = cur_rx[e.cpu]; e.ctx = "rx#%d" % p["n"]
            if f in ("tcp_v4_do_rcv", "tcp_check_req", "tcp_child_process", "tcp_rcv_state_process"): p["direct"] = True   # 窗口内当场处理(包 3 是在 tcp_check_req 里处理的)
            continue
        if e.sf == 1:
            if f in ("net_rx_action", "process_backlog", "ip_local_deliver", "__inet_lookup_listener", "net_rx_action<"):
                pre[e.cpu].append(e); e.ctx = "pre"
                if f == "net_rx_action<": episode.pop(e.cpu, None)
            else:
                e.ctx = "fwd"      # 两个包之间的转发段(veth_xmit / __netif_rx / enqueue_to_backlog)
            continue
        # sf == 0
        if f == "tcp_v4_do_rcv" and pending:
            for p in pending:
                if p["sk"] == e.sk or p["sk"] in ("0", "0x0"):
                    pending.remove(p); p["def_entry"] = e; cur_def[e.tid] = p; break
        if e.tid in cur_def:
            p = cur_def[e.tid]; e.ctx = "def#%d" % p["n"]
            if f == "tcp_v4_do_rcv<": cur_def.pop(e.tid)
            continue
    # 包号 -> 步骤
    for e in evs:
        m = re.match(r"(rx|def)#(\d+)", e.ctx)
        if m: e.step = PKT_STEP.get(int(m.group(2)))
    return pkts

SERVER_FIRST_READ_SLEPT = [None]
def proc_steps(evs):
    """程序上下文(sf=0 且不在延后处理窗口里)的事件，按服务端/客户端各自的系统调用序列分到各步。"""
    for role, comm in (("S", "echo_server"), ("C", "echo_client")):
        P = [e for e in evs if e.comm == comm and e.sf == 0 and not e.ctx.startswith("def") and not e.ctx.startswith("rx")]
        def first(fn, after=0):
            for i in range(after, len(P)):
                if P[i].fn == fn: return i
            return None
        if role == "S":
            i_sock = first("__sys_socket"); i_bind = first("inet_bind"); i_acc = first("__sys_accept4")
            i_acc_ret = first("inet_csk_accept<")
            iA = first("tcp_recvmsg_locked", i_acc_ret or 0); iAx = first("tcp_recvmsg_locked<", iA or 0)
            iw = first("sk_wait_data", iA or 0)
            if iw is not None and iAx is not None and iw > iAx: iw = None     # 第一次 read 里有没有睡(sk_wait_data)
            iB = first("tcp_recvmsg_locked", (iAx or 0) + 1); iBx = first("tcp_recvmsg_locked<", (iB or 0) + 1)
            i_close = first("sock_close", (iBx or 0))
            if None in (i_sock, i_bind, i_acc, i_acc_ret, iA, iAx, iB, iBx, i_close): continue
            cut = (iw + 1) if iw is not None else iA          # 步骤 8 到"read 睡下"为止；没睡的话到 read 进入之前
            bounds = [(i_sock, i_bind, 1), (i_bind, i_acc, 2), (i_acc, i_acc_ret, 3), (i_acc_ret, cut, 8),
                      (cut, iBx, 12), (iBx, i_close, 14), (i_close, len(P), 15)]
            SERVER_FIRST_READ_SLEPT[0] = iw is not None
        else:
            i_conn = first("__inet_stream_connect"); i_conn_ret = first("__inet_stream_connect<")
            i_wr = first("sock_write_iter"); i_push = first("tcp_push", i_wr or 0); i_wr_ret = first("sock_write_iter<", i_wr or 0)
            i_close = first("sock_close", i_wr_ret or 0)
            if None in (i_conn, i_conn_ret, i_wr, i_push, i_wr_ret, i_close): continue
            bounds = [(i_conn, i_conn_ret + 1, 4), (i_wr, i_push + 1, 9), (i_push + 1, i_wr_ret + 1, 10),
                      (i_wr_ret + 1, i_close, 13), (i_close, len(P), 14)]
        for a, b, st in bounds:
            for e in P[a:b]:
                if e.step is None:
                    e.step = st; e.ctx = e.ctx or "proc"
    # 服务端的 close(步骤 15)、客户端的 close(步骤 14) 里嵌套着的收包窗口，它们的步骤已由包号给定，不动

def fmt_t(ns): return "%.1fus" % (ns / 1000.0)

def who_text(e):
    return "%s(cpu%d)%s" % (e.comm, e.cpu, "，软中断里" if e.sf else "，不在软中断里")

def analyze(path):
    evs = load(path)
    if not evs: return None
    t0 = min(e.t for e in evs if e.fn == "__sys_socket" and e.comm == "echo_server")
    pkts = attribute(evs); SERVER_FIRST_READ_SLEPT[0] = None; proc_steps(evs)
    return dict(evs=evs, pkts=pkts, t0=t0, slept=SERVER_FIRST_READ_SLEPT[0])

def first_hits(A, step):
    """某一步里，正文列的每个函数第一次(入口)命中的事件；没有则 None。"""
    res = {}
    S = [e for e in A["evs"] if e.step == step]
    for f in STEPS[step]:
        hit = None
        for e in S:
            if e.fn == f:
                hit = e; break
        res[f] = hit
    return res

def any_hit(A, f):
    for e in A["evs"]:
        if e.fn == f: return e
    return None

def render_steps(A, attach):
    L = []
    t0 = A["t0"]
    evs, pkts = A["evs"], A["pkts"]
    L.append("# 十六步对照：正文列的函数，在这一遍(第 1 遍)里有没有被调到、第一次命中的相对时间(以服务端第一次 socket() 为 0)、comm、是不是在软中断里")
    L.append("# 这个文件由 make_steps.py 从 %s-trace.log 生成，不手写。" % LABEL)
    L.append("# 划分规则：收包按 tcp_v4_rcv 进入的先后给包编号 1..10，一个包从 net_rx_action/ip_local_deliver 到 tcp_v4_rcv 返回是一个窗口；"
             "如果这个窗口里没有 tcp_v4_do_rcv(包被挂进待办队列)，就把之后同一条连接记录上、在程序上下文里调到的那次 tcp_v4_do_rcv 到它返回算作这个包的延后处理。"
             "程序上下文里的事件按两个程序各自的系统调用序列分段(见 make_steps.py 的 proc_steps)。")
    L.append("")
    L.append("## 10 个包到达时的情况")
    L.append("包 | 标志/数据 | 与正文表一致 | tcp_v4_rcv 进入时 cpu、comm、软中断 | 窗口里有 tcp_v4_do_rcv 吗(没有=被挂进待办队列) | 窗口里调了 tcp_add_backlog 吗 | 实际处理 tcp_v4_do_rcv 的 comm、软中断、相对时间")
    for p in pkts:
        exp = PKT_EXPECT.get(p["n"])
        ok = exp and exp[0] == p["flags"] and exp[1] == p["plen"]
        de = p["def_entry"]
        proc = "同一个窗口里(软中断)" if p["direct"] else ("%s，%s，%s" % (de.comm, "软中断里" if de.sf else "不在软中断里", fmt_t(de.t - t0)) if de else "没找到")
        bl = sum(1 for e in evs if e.fn == "tcp_add_backlog" and e.ctx == "rx#%d" % p["n"])
        L.append("%d | %s/%dB | %s | cpu%d %s sf=%d @%s | %s | %s | %s" % (p["n"], p["flags"], p["plen"], "是" if ok else "否(期望 %s/%sB)" % exp if exp else "-",
                 p["cpu"], p["comm"], p["sf"], fmt_t(p["t"] - t0), "有" if p["direct"] else "没有", "是" if bl else "否", proc))
    L.append("")
    for s in range(1, 17):
        L.append("=" * 100)
        L.append("步骤 %d  正文说谁在动：%s" % (s, WHO[s]))
        H = first_hits(A, s)
        S = [e for e in evs if e.step == s]
        comms = collections.Counter((e.comm, e.sf) for e in S if e.fn in STEPS[s])
        L.append("  这一步的事件里，正文列的函数由谁调到(comm, 软中断标记 → 次数)：" + ("；".join("%s sf=%d → %d" % (c, f, n) for (c, f), n in comms.most_common()) or "无"))
        order = []
        for f in STEPS[s]:
            e = H[f]
            if e:
                extra = ""
                if f in ("tcp_v4_rcv",): extra = " [%s]" % e.extra
                L.append("  [调到]   %-28s @%-12s comm=%-12s cpu%d 软中断=%s(sf=%d,pc=0x%x) sk=%s lp=%d dp=%d st=%d%s" % (f, fmt_t(e.t - t0), e.comm, e.cpu, "是" if (e.sf or e.pc & 0x100) else "否", e.sf, e.pc, e.sk, e.lp, e.dp, e.st, extra))
                order.append(f)
            else:
                st = attach.get(f, "?")
                if st != "OK" and st != "kprobe":
                    L.append("  [挂不上] %-28s %s" % (f, st))
                else:
                    g = any_hit(A, f)
                    # 同一函数更早在别的步骤里命中过，或者本步里是它的返回
                    ex = [x for x in S if x.fn == f + "<"]
                    prev = [x for x in evs if x.fn == f and x.t < (min([y.t for y in S]) if S else 0)]
                    if ex:
                        L.append("  [本步无新命中] %-24s 它在更早的 %s 进入(@%s，步骤 %s)，本步里是它的返回(@%s)" % (f, prev[-1].comm if prev else "?", fmt_t(prev[-1].t - t0) if prev else "?", prev[-1].step if prev else "?", fmt_t(ex[0].t - t0)))
                    elif prev:
                        L.append("  [本步无新命中] %-24s 最近一次命中 @%s 属于步骤 %s(%s)" % (f, fmt_t(prev[-1].t - t0), prev[-1].step, prev[-1].comm))
                    elif g:
                        L.append("  [在别处命中] %-26s @%s 属于步骤 %s(%s)" % (f, fmt_t(g.t - t0), g.step, g.comm))
                    else:
                        L.append("  [没命中] %-28s 挂上了但整次跟踪都没调到" % f)
        # 次序
        pos = {f: i for i, f in enumerate(STEPS[s])}
        seq = [H[f] for f in STEPS[s] if H[f]]
        seq_by_time = [e.fn for e in sorted(seq, key=lambda e: (e.t, e.idx))]
        doc_order = [f for f in STEPS[s] if H[f]]
        # 正文调用链里"祖先 → 后代"的顺序和同级的上下顺序，都表现为自上而下；入口时刻应当单调不降
        ok = seq_by_time == doc_order
        L.append("  次序：按第一次命中时间排 = %s" % (" → ".join(seq_by_time) or "(无)"))
        L.append("  次序与正文自上而下一致：%s" % ("是" if ok else "否；正文次序 = " + " → ".join(doc_order)))
        # 延后处理说明
        for p in pkts:
            if PKT_STEP.get(p["n"]) == s:
                L.append("  包 %d：tcp_v4_rcv 在 %s(软中断=%d)进入；%s" % (p["n"], p["comm"], p["sf"], "窗口内就调了 tcp_v4_do_rcv" if p["direct"] else "窗口内没调 tcp_v4_do_rcv，挂进待办队列，之后由 %s 在%s里处理(@%s)" % (p["def_entry"].comm, "软中断" if p["def_entry"].sf else "程序上下文(不在软中断里)", fmt_t(p["def_entry"].t - t0)) if p["def_entry"] else "没找到处理它的 tcp_v4_do_rcv"))
    L.append("=" * 100)
    L.append("## 没有归进任何一步的事件数(sf=1 的转发段、ksoftirqd/swapper 上的别的流量、socket 前后的 close 等)：%d" % sum(1 for e in evs if e.step is None))
    return L

def read_attach():
    st = {}
    for line in open(os.path.join(LOGDIR, LABEL + "-attach.log"), encoding="utf-8", errors="replace"):
        p = line.split()
        if len(p) >= 4 and p[0] in ("vmlinux", "veth"):
            fn, mode, res = p[1], p[2], p[3]
            if mode == "entry":
                st[fn] = res if res == "OK" else (res + " " + " ".join(p[4:]))
            elif mode == "kprobe" and res == "OK":
                st[fn] = "kprobe"
    return st

def signature(A):
    """每步：正文列的函数里命中的，按次序 (函数, comm, sf)；加上每个包是不是延后处理。"""
    sig = {}
    for s in range(1, 17):
        H = first_hits(A, s)
        seq = sorted([e for e in H.values() if e], key=lambda e: (e.t, e.idx))
        sig[s] = [(e.fn, e.comm, e.sf) for e in seq]
    pk = [(p["n"], p["comm"], p["sf"], p["direct"], (p["def_entry"].comm if p["def_entry"] else None)) for p in A["pkts"]]
    return sig, pk

def main():
    attach = read_attach()
    As = []
    for sfx, name in RUNS:
        path = os.path.join(LOGDIR, "%s-trace%s.log" % (LABEL, sfx))
        As.append(analyze(path) if os.path.exists(path) else None)
    A = As[0]
    out = []
    if A is None:
        open(os.path.join(LOGDIR, LABEL + "-steps.txt"), "w").write("第 1 遍没有解析出任何事件\n"); return
    out += render_steps(A, attach)
    # 三遍对比
    out.append("")
    out.append("## 三遍对比：每步里命中的函数及其次序、comm、软中断标记，和每个包的处理方式，是否与第 1 遍相同")
    sig0 = signature(A)
    for k, (sfx, name) in enumerate(RUNS[1:], 1):
        B = As[k]
        if B is None: out.append("%s：没有日志" % name); continue
        sig1 = signature(B)
        diffs = [s for s in range(1, 17) if sig0[0][s] != sig1[0][s]]
        pdiff = [i + 1 for i, (a, b) in enumerate(zip(sig0[1], sig1[1])) if a != b]
        out.append("%s：步骤签名不同的步 = %s；包处理方式不同的包 = %s；包数 = %d" % (name, diffs or "无", pdiff or "无", len(B["pkts"])))
        for s in diffs:
            out.append("   步骤 %d 第1遍: %s" % (s, sig0[0][s]))
            out.append("   步骤 %d %s: %s" % (s, name, sig1[0][s]))
        for i in pdiff:
            out.append("   包 %d 第1遍: %s    %s: %s" % (i, sig0[1][i - 1], name, sig1[1][i - 1]))
    # 三遍里每个包是在哪个 comm 的软中断里到达(表)
    out.append("")
    out.append("## 服务端 accept 返回后的第一次 read：数据已经到了(没睡)还是睡在 sk_wait_data 里等 —— " + "；".join("%s：%s" % (n, "睡了" if B and B["slept"] else "没睡，read 直接返回 6" if B else "-") for (_, n), B in zip(RUNS, As)))
    out.append("")
    out.append("## 三遍里每个包 tcp_v4_rcv 进入时的 comm / cpu / 是否挂进待办队列后延后处理")
    out.append("包 | " + " | ".join(n for _, n in RUNS))
    for i in range(10):
        cells = []
        for B in As:
            if B is None or i >= len(B["pkts"]): cells.append("-"); continue
            p = B["pkts"][i]
            cells.append("%s cpu%d sf=%d %s" % (p["comm"], p["cpu"], p["sf"], "当场处理" if p["direct"] else "延后(%s sf=%d)" % (p["def_entry"].comm, p["def_entry"].sf) if p["def_entry"] else "?"))
        out.append("%d | %s" % (i + 1, " | ".join(cells)))
    open(os.path.join(LOGDIR, LABEL + "-steps.txt"), "w", encoding="utf-8").write("\n".join(out) + "\n")

    # ---- 汇总 ----
    S = []
    def put(k, v): S.append("%s=%s" % (k, v))
    tcpdump = os.path.join(LOGDIR, LABEL + "-tcpdump.log")
    npk = sum(1 for l in open(tcpdump, encoding="utf-8", errors="replace") if re.match(r"^\d+\.\d+ IP ", l))
    put("tcpdump_packets", npk)
    put("tcpdump_packets_run2", sum(1 for l in open(tcpdump.replace(".log", ".run2.log"), encoding="utf-8", errors="replace") if re.match(r"^\d+\.\d+ IP ", l)))
    put("tcpdump_packets_run3", sum(1 for l in open(tcpdump.replace(".log", ".run3.log"), encoding="utf-8", errors="replace") if re.match(r"^\d+\.\d+ IP ", l)))
    put("tcp_v4_rcv_windows", len(A["pkts"]))
    pk_ok = all(PKT_EXPECT[p["n"]] == (p["flags"], p["plen"]) for p in A["pkts"] if p["n"] in PKT_EXPECT) and len(A["pkts"]) == 10
    put("packet_flags_match_text", "yes" if pk_ok else "no")
    listed_ok = [f for f in DOC_FUNCS if attach.get(f) in ("OK", "kprobe")]
    listed_no = [f for f in DOC_FUNCS if f not in listed_ok]
    put("doc_funcs_total", len(DOC_FUNCS))
    put("doc_funcs_attached", len(listed_ok))
    put("doc_funcs_not_attached", len(listed_no))
    put("doc_funcs_not_attached_names", ",".join(listed_no))
    hit = [f for f in listed_ok if any_hit(A, f)]
    put("doc_funcs_attached_and_hit", len(hit))
    put("doc_funcs_attached_never_hit", ",".join(f for f in listed_ok if f not in hit) or "none")
    put("extra_funcs_attached", sum(1 for f, s in attach.items() if s in ("OK", "kprobe") and f not in DOC_FUNCS))
    # 每步命中情况
    same = 0
    for s in range(1, 17):
        H = first_hits(A, s)
        seq = sorted([e for e in H.values() if e], key=lambda e: (e.t, e.idx))
        doc_order = [f for f in STEPS[s] if H[f]]
        okord = [e.fn for e in seq] == doc_order
        put("step%02d_order_same_as_text" % s, "yes" if okord else "no")
        put("step%02d_funcs_hit" % s, "%d/%d" % (len(doc_order), len(STEPS[s])))
        same += okord
    put("steps_order_same", same)
    # 问题 1
    cnt = collections.Counter(e.fn for e in A["evs"])
    put("q1___netif_rx_hits", cnt["__netif_rx"]); put("q1_enqueue_to_backlog_hits", cnt["enqueue_to_backlog"])
    put("q1_process_backlog_hits", cnt["process_backlog"]); put("q1_veth_poll_hits", cnt["veth_poll"])
    put("q1_veth_rx_path", "backlog(__netif_rx->enqueue_to_backlog->process_backlog)" if cnt["veth_poll"] == 0 and cnt["enqueue_to_backlog"] > 0 else "napi(veth_poll)" if cnt["veth_poll"] else "unknown")
    # 问题 2：客户端发包 4 的 tcp_write_xmit 返回时 icsk_pending
    xs = [e for e in A["evs"] if e.fn == "tcp_write_xmit<" and e.comm == "echo_client" and e.step == 10]
    if xs:
        v = int(kv(xs[0], "icsk_pending")); put("q2_icsk_pending_at_tcp_write_xmit_exit", "%d(%s)" % (v, TIMER.get(v, "?")))
    else: put("q2_icsk_pending_at_tcp_write_xmit_exit", "no_data")
    put("q2_tcp_schedule_loss_probe_hits_in_step10", sum(1 for e in A["evs"] if e.step == 10 and e.fn == "tcp_schedule_loss_probe"))
    # 问题 3
    for p in A["pkts"]:
        de = p["def_entry"]
        put("q3_pkt%02d" % p["n"], "rx_comm=%s,rx_softirq=%d,cpu=%d,%s" % (p["comm"], p["sf"], p["cpu"], "processed_in_softirq" if p["direct"] else ("deferred_to_%s_softirq=%d" % (de.comm, de.sf) if de else "unknown")))
    put("q3_pkt4_comm", A["pkts"][3]["comm"] if len(A["pkts"]) > 3 else "n/a")
    # 问题 4/5/6：窗口里的函数
    def wfns(n):
        return [e for e in A["evs"] if re.match(r"(rx|def)#%d$" % n, e.ctx)]
    for n, key in ((4, "q4_pkt4"), (6, "q4_pkt6")):
        W = wfns(n); fs = collections.Counter(e.fn for e in W)
        put(key + "_tcp_rcv_established", fs["tcp_rcv_established"]); put(key + "_tcp_data_queue", fs["tcp_data_queue"]); put(key + "_tcp_queue_rcv", fs["tcp_queue_rcv"])
        put(key + "_path", "slow(tcp_data_queue called)" if fs["tcp_data_queue"] else ("fast(tcp_queue_rcv direct)" if fs["tcp_queue_rcv"] else "none"))
    W = wfns(4); fs = collections.Counter(e.fn for e in W)
    put("q5_pkt4_tcp_send_ack_in_window", fs["tcp_send_ack"]); put("q5___tcp_send_ack_in_window", fs["__tcp_send_ack"]); put("q5_tcp_send_delayed_ack_in_window", fs["tcp_send_delayed_ack"])
    inside = False; same_call = "no"
    for e in W:
        if e.fn == "tcp_rcv_established": inside = True
        if e.fn == "tcp_rcv_established<": inside = False
        if e.fn == "tcp_send_ack" and inside: same_call = "yes"
    put("q5_ack_sent_inside_same_tcp_rcv_established", same_call)
    W = wfns(8); fs = collections.Counter(e.fn for e in W)
    put("q6_pkt8_tcp_send_delayed_ack", fs["tcp_send_delayed_ack"]); put("q6_pkt8_tcp_send_ack", fs["tcp_send_ack"]); put("q6_pkt8___tcp_send_ack", fs["__tcp_send_ack"])
    srv_fin = [e for e in A["evs"] if e.fn == "tcp_send_fin" and e.comm == "echo_server"]
    put("q6_server_tcp_send_fin_hits", len(srv_fin))
    put("q6_server_tcp_send_delayed_ack_total", sum(1 for e in A["evs"] if e.fn == "tcp_send_delayed_ack"))
    for k, B in enumerate(As):
        if B: put("run%d_server_first_read_slept" % (k + 1), "yes" if B["slept"] else "no")
    put("tcp_add_backlog_pkts", ",".join(str(p["n"]) for p in A["pkts"] if any(e.fn == "tcp_add_backlog" and e.ctx == "rx#%d" % p["n"] for e in A["evs"])) or "none")
    put("deferred_pkts", ",".join(str(p["n"]) for p in A["pkts"] if not p["direct"]) or "none")
    mm = sum(1 for e in A["evs"] if e.comm.startswith("echo_") and ((e.sf == 1) != bool(e.pc & 0x100)))
    put("softirq_flag_vs_preempt_count_mismatch_in_echo_events", mm)
    put("softirq_events_echo_total", sum(1 for e in A["evs"] if e.comm.startswith("echo_") and e.sf == 1))
    # 稳定性
    for k, (sfx, name) in enumerate(RUNS[1:], 1):
        B = As[k]
        if B is None: continue
        s0, s1 = signature(A), signature(B)
        put("run%d_steps_same_as_run1" % (k + 1), "yes" if s0 == s1 else "no")
    with open(os.path.join(LOGDIR, LABEL + "-summary.txt"), "a") as f:
        f.write("\n".join(S) + "\n")
main()
