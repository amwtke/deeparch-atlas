#!/bin/bash
# 03 skb：包的容器。用法：把本目录复制到 /lab/deep/03/，在那里运行 bash run.sh base 或 bash run.sh mod
# 需要：python3、iproute2(ip / nstat)、bpftrace。
# 步骤：
#   T  吞吐和 CPU：client 向 server 传 16 GiB，重复 3 次，不开任何跟踪(跟踪本身会占 CPU)
#   N  拷贝函数调用次数：同样的传输传 512 MiB，bpftrace 数 skb_clone / skb_copy / __pskb_copy_fclone
#   K  调用者：传 128 MiB，bpftrace 取 skb_copy 的调用栈
# 日志写到 logs/<标签>-<步骤>.log；汇总写到 logs/<标签>-summary.txt。
set -u
cd "$(dirname "$0")" || exit 2
LABEL=${1:-base}
LOGDIR=logs; OUT=out
mkdir -p "$LOGDIR" "$OUT"
export LC_ALL=C
PORT=9000
REPS=3
MB_T=16384; MB_N=512; MB_K=128
SUM="$LOGDIR/$LABEL-summary.txt"; : > "$SUM"
note() { printf '# %s\n' "$*" >> "$LOG"; }
cmd()  { printf '$ %s\n' "$*" >> "$LOG"; eval "$*" >> "$LOG" 2>&1; }
begin() { LOG="$LOGDIR/$LABEL-$1.log"; : > "$LOG"; echo "== $LABEL $1 $(date +%T)"; echo "$ uname -r" >> "$LOG"; uname -r >> "$LOG"; }
C="ip netns exec client"; S="ip netns exec server"; R="ip netns exec router"
BTPID=""

# 按脚本名杀会连带杀掉命令行里带这个名字的外层 shell，所以用进程号：只杀 python3 里跑 xfer.py 的
killxfer() {
  for p in $(pgrep -x python3); do
    tr '\0' ' ' < /proc/$p/cmdline 2>/dev/null | grep -q 'xfer\.py' && kill $p 2>/dev/null
  done
  return 0
}

cleanup() {
  [ -n "$BTPID" ] && kill -INT "$BTPID" 2>/dev/null
  pkill -x bpftrace 2>/dev/null
  killxfer
  for n in client server; do ip netns exec $n ss -K -t > /dev/null 2>&1; done
  for n in client router server; do ip netns del $n 2>/dev/null; done
}

# ---- 三台机器重搭一遍(和前几篇相同)，不加延迟、丢包、限速 ----
setup() {
  pkill -x bpftrace 2>/dev/null
  killxfer
  for n in client server; do ip netns exec $n ss -K -t > /dev/null 2>&1; done
  for n in client router server; do ip netns del $n 2>/dev/null; done
  sleep 0.5
  for n in client router server; do ip netns add $n; done
  ip link add eth0 netns client type veth peer name eth-c netns router
  ip link add eth0 netns server type veth peer name eth-s netns router
  ip -n client addr add 10.0.1.2/24 dev eth0
  ip -n router addr add 10.0.1.1/24 dev eth-c
  ip -n router addr add 10.0.2.1/24 dev eth-s
  ip -n server addr add 10.0.2.2/24 dev eth0
  for pair in "client eth0" "client lo" "router eth-c" "router eth-s" "router lo" "server eth0" "server lo"; do
    set -- $pair; ip -n "$1" link set "$2" up
  done
  ip -n client route add default via 10.0.1.1
  ip -n server route add default via 10.0.2.1
  $R sysctl -q -w net.ipv4.ip_forward=1
  sleep 2
  $C ping -c 1 -q 10.0.2.2 > /dev/null
}

# xfer MBYTES：起 server(CPU 2)、client(CPU 0)，传 MBYTES MiB。结果行追加到当前日志；同时留一份在 $OUT/last.txt
xfer() {
  local mb=$1
  rm -f $OUT/ready $OUT/server.txt $OUT/client.txt
  $S timeout 115 taskset -c 2 python3 xfer.py server $PORT $OUT/ready > $OUT/server.txt 2>&1 &
  local spid=$!
  local i=0
  while [ ! -e $OUT/ready ] && [ $i -lt 50 ]; do sleep 0.1; i=$((i+1)); done
  $C timeout 115 taskset -c 0 python3 xfer.py client 10.0.2.2 $PORT "$mb" > $OUT/client.txt 2>&1
  wait $spid 2>/dev/null
  { echo '$ client output'; cat $OUT/client.txt; echo '$ server output'; cat $OUT/server.txt; } >> "$LOG"
  cat $OUT/client.txt $OUT/server.txt > $OUT/last.txt
}
val() { grep "^$1=" $OUT/last.txt | head -1 | cut -d= -f2; }

# bt_start 脚本：在后台起 bpftrace，等它挂上探针；失败(例如 fentry 不可用)返回 1
bt_start() {
  rm -f $OUT/bt.txt
  bpftrace "$1" > $OUT/bt.txt 2>&1 &
  BTPID=$!
  local i=0
  while ! grep -q '^Attaching' $OUT/bt.txt 2>/dev/null && [ $i -lt 100 ]; do
    kill -0 $BTPID 2>/dev/null || return 1
    sleep 0.1; i=$((i+1))
  done
  sleep 1
  kill -0 $BTPID 2>/dev/null
}
bt_stop() { kill -INT $BTPID 2>/dev/null; wait $BTPID 2>/dev/null; BTPID=""; }

trap cleanup EXIT
T0=$(date +%s)

# ===== T：吞吐和 CPU =====
begin T
setup
note "client(CPU 0) -> router -> server(CPU 2)，路上没有延迟、丢包、限速；每次传 $MB_T MiB，重复 $REPS 次，没有开跟踪"
cmd "$C ip link show eth0 | head -2"
for r in $(seq 1 $REPS); do
  note "第 $r 次"
  xfer $MB_T
  for k in sent_bytes wall_s goodput_gbit_s cpu_busy_s cpu_softirq_s cpu_system_s cpu_user_s sender_stime_s server_bytes; do
    echo "T${r}_$k=$(val $k)" >> "$SUM"
  done
done
cmd "$C nstat -az TcpOutSegs TcpRetransSegs TcpExtTCPTimeouts TcpExtTCPFastRetrans"
# TcpOutSegs 按报文段个数算(一个大容器按它带的段数计)，除出来是平均每段字节数，仅供参考
OUTSEGS=$($C nstat -az TcpOutSegs 2>/dev/null | awk '$1=="TcpOutSegs"{print $2}')
echo "T_tcpoutsegs=${OUTSEGS:-NA}" >> "$SUM"
cmd "$C nstat -az TcpRetransSegs | awk '\$1==\"TcpRetransSegs\"{print}'"
echo "T_retranssegs=$($C nstat -az TcpRetransSegs 2>/dev/null | awk '$1=="TcpRetransSegs"{print $2}')" >> "$SUM"
cmd "dmesg | tail -n 5"
note "三次取中位数写进汇总"
python3 - "$SUM" >> "$SUM" <<'PY'
import sys, statistics
kv = {}
for l in open(sys.argv[1]):
    l = l.strip()
    if '=' in l:
        k, v = l.split('=', 1); kv[k] = v
names = ['wall_s', 'goodput_gbit_s', 'cpu_busy_s', 'cpu_softirq_s', 'cpu_system_s', 'sender_stime_s']
for n in names:
    vals = []
    for r in (1, 2, 3):
        try: vals.append(float(kv['T%d_%s' % (r, n)]))
        except Exception: pass
    if vals:
        print('median_%s=%.3f' % (n, statistics.median(vals)))
PY

# ===== N：调用次数 =====
begin N
setup
note "同样的传输，传 $MB_N MiB；bpftrace 数三个拷贝函数被调了多少次(整台机器，所以包含别的命名空间里的调用，但这时机器上没有别的流量)"
BTF=count.bt
if ! bt_start count.bt; then
  note "fentry 版没挂上，改用 kprobe 版"; cat $OUT/bt.txt >> "$LOG"
  bt_stop; BTF=count-kprobe.bt
  bt_start count-kprobe.bt || note "kprobe 版也没挂上"
fi
note "用的脚本：$BTF"
xfer $MB_N
bt_stop
cat $OUT/bt.txt >> "$LOG"
for f in skb_clone skb_copy __pskb_copy_fclone; do
  n=$(grep -E "^@c\[.*:$f\]" $OUT/bt.txt | sed -E 's/.*: *([0-9]+)$/\1/')
  echo "N_${f}_calls=${n:-0}" >> "$SUM"
done
CL=$(grep '^N_skb_clone_calls=' "$SUM" | cut -d= -f2); CP=$(grep '^N_skb_copy_calls=' "$SUM" | cut -d= -f2)
SB=$(val sent_bytes)
python3 - "$SB" "${CL:-0}" "${CP:-0}" >> "$SUM" <<'PY'
import sys
b, cl, cp = (int(x) for x in sys.argv[1:4])
n = cl + cp
print('N_sent_bytes=%d' % b)
if n: print('N_avg_bytes_per_container=%d' % (b // n))
PY

# ===== A：大块内存分配 =====
begin A
setup
note "传 $MB_N MiB，bpftrace 数 >= 4096 字节的 kmalloc 分配(按调用点分组：次数、申请字节、实际给的字节)；整台机器，机器上没有别的流量"
if bt_start alloc.bt; then
  xfer $MB_N
  bt_stop
  cat $OUT/bt.txt >> "$LOG"
  for m in n req got; do
    v=$(grep -E "^@$m\[(__alloc_skb|skb_copy|kmalloc_reserve|pskb_expand_head)[^]]*\]" $OUT/bt.txt | sed -E 's/^@[a-z]+\[([^]+]*)(\+[0-9]+)?\]: *([0-9]+)$/\1=\3/')
    for kv in $v; do echo "A_${m}_${kv%%=*}=${kv##*=}" >> "$SUM"; done
  done
else
  note "alloc.bt 没挂上"; cat $OUT/bt.txt >> "$LOG"; bt_stop
fi

# ===== K：调用者 =====
begin K
setup
note "传 $MB_K MiB，取 skb_copy 的调用栈(最深 8 层)；没改的内核预计一次都不会有"
if bt_start stack.bt; then
  xfer $MB_K
  bt_stop
  note "调用栈(去掉 bpf_ 开头的行)"
  grep -v 'bpf_' $OUT/bt.txt >> "$LOG"
else
  note "stack.bt 没挂上"; cat $OUT/bt.txt >> "$LOG"; bt_stop
fi

echo "total_seconds=$(( $(date +%s) - T0 ))" >> "$SUM"
echo "== done, summary: $SUM"
