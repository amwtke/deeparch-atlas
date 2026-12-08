#!/bin/bash
# 第五篇 08 cwnd 的实验。在虚拟机里以 root 运行：
#   mkdir -p /lab/deep/08 && cp -r 08-cwnd/* /lab/deep/08 && cd /lab/deep/08 && bash run.sh base   (或 mod)
# 需要：python3、iproute2(ip / tc / ss / nstat)。标签只用来给日志起名，脚本不判断内核版本。
# 只跑其中几步：bash run.sh mod A1 B1
#   A1 一条连接传 20 MB，系统参数全部用默认值
#   A4 四条连接同时各传 8 MB(共 32 MB，免得整套超时)，默认值
#   B1 一条连接传 20 MB，并且把发送缓冲区和接收缓冲区都放得很大，去掉另外两个会限制在途数据量的东西
#   B2 同 B1，但发送缓冲区固定 16 MiB(B1 的四倍)；用来看改过的内核上在途量是不是随发送缓冲区变大而变大
# 窄路：router 往 server 的方向，先延迟 20 毫秒，再用 tbf 限速 10 Mbit、队列 75000 字节(约 50 个 1500 字节的包)。
# 日志里三种行："$ " 开头 = 实际执行的命令；"# " 开头 = 脚本加的说明；其余 = 命令的原始输出。
set -u
cd "$(dirname "$0")" || exit 2
TAG=${1:?usage: bash run.sh <base|mod> [step...]}
shift
ONLY=" $* "
LOGDIR=logs; OUT=out
mkdir -p "$LOGDIR" "$OUT"
export LC_ALL=C
want() { [ "$ONLY" = "  " ] || [[ "$ONLY" == *" $1 "* ]]; }
note() { printf '# %s\n' "$*" >> "$LOG"; }
cmd()  { printf '$ %s\n' "$*" >> "$LOG"; eval "$*" >> "$LOG" 2>&1; }
begin() { LOG="$LOGDIR/$TAG-$1.log"; : > "$LOG"; echo "== $TAG-$1 $(date +%T)"; }
C="ip netns exec client"; S="ip netns exec server"; R="ip netns exec router"
SUMMARY="$LOGDIR/$TAG-summary.txt"; : > "$SUMMARY"
PORT=9000
SRV_PID=""; SMP_PID=""

stop_bg() {
  [ -n "$SMP_PID" ] && kill "$SMP_PID" 2>/dev/null
  [ -n "$SRV_PID" ] && kill "$SRV_PID" 2>/dev/null
  SMP_PID=""; SRV_PID=""
}

# 清掉上一次的进程和命名空间，再搭三台机器；
# 窄路只在 router 往 server 的方向，往 client 的方向只有延迟
setup() {
  stop_bg
  pkill -x tcpdump 2>/dev/null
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
  $R tc qdisc add dev eth-c root netem delay 20ms
  $R tc qdisc add dev eth-s root handle 1: netem delay 20ms limit 1000
  $R tc qdisc add dev eth-s parent 1:1 handle 10: tbf rate 10mbit burst 6000 limit 75000
  sleep 2
  $C ping -c 1 -q 10.0.2.2 > /dev/null          # 先把邻居表填好
}

# 每 0.5 秒记一次 client 一侧各条连接的 ss -tin，每行前面带虚拟机开机以来的秒数
sampler() {
  while :; do
    read -r up _ < /proc/uptime
    $C ss -tin "( dport = :$PORT )" 2>/dev/null | awk -v t="$up" 'NR>1 && /cwnd:/ {print "t=" t " " $0}'
    $C ss -tm "( dport = :$PORT )" 2>/dev/null | awk -v t="$up" '/skmem:/ {print "t=" t " " $0}' >> "$1.mem"
    sleep 0.5
  done >> "$1"
}

# 从 ss 的采样里数：最大拥塞窗口、最大在途包数、在途包数超过拥塞窗口的采样次数
# 在途包数 = unacked - sacked - lost + 正在重发的(retrans:当前/累计 的第一个数)，和内核里 tcp_packets_in_flight 同一个算法
ss_stats() {
  awk '
    function num(re,   m) { if (match(" " $0, "[ ]" re)) { m = substr(" " $0, RSTART + 1, RLENGTH - 1); sub(/^[a-z_]+:/, "", m); sub(/\/.*/, "", m); return m + 0 } return 0 }
    { c = num("cwnd:[0-9]+"); u = num("unacked:[0-9]+"); s = num("sacked:[0-9]+"); l = num("lost:[0-9]+"); r = num("retrans:[0-9]+")
      f = u - s - l + r; n++
      if (c > mc) mc = c
      if (f > mf) mf = f
      if (f > c) over++ }
    END { printf "samples=%d max_cwnd=%d max_inflight=%d over_cwnd_samples=%d\n", n, mc, mf, over }' "$1"
}

# 一步：step 名、连接数、每条字节数、client 的 tcp_wmem、server 的 tcp_rmem(空 = 用默认)
run_step() {
  local step=$1 nconn=$2 nbytes=$3 wmem=$4 rmem=$5
  want "$step" || return 0
  begin "$step"
  setup
  note "uname -r 在下一行"; cmd "uname -r"
  note "拥塞控制算法、初始窗口相关设置(client 一侧)"
  cmd "$C sysctl net.ipv4.tcp_congestion_control net.ipv4.tcp_wmem net.ipv4.tcp_rmem net.ipv4.tcp_slow_start_after_idle"
  [ -n "$wmem" ] && { note "把 client 的发送缓冲区放大(每条连接固定 4 MiB)"; cmd "$C sysctl -w net.ipv4.tcp_wmem='$wmem'"; }
  [ -n "$rmem" ] && { note "把 server 的接收缓冲区放大(起始 4 MiB，上限 16 MiB)"; cmd "$S sysctl -w net.ipv4.tcp_rmem='$rmem'"; }
  note "窄路的设置"
  cmd "$R tc qdisc show dev eth-s"
  local ssf="$OUT/$TAG-$step.ss"; : > "$ssf"; : > "$ssf.mem"
  rm -f "$OUT/$TAG-$step.srv"
  $S python3 xfer.py server $PORT "$nconn" > "$OUT/$TAG-$step.srv" 2>&1 &
  SRV_PID=$!
  for _ in $(seq 1 50); do grep -q ready "$OUT/$TAG-$step.srv" 2>/dev/null && break; sleep 0.1; done
  sampler "$ssf" &
  SMP_PID=$!
  note "开始传：$nconn 条连接，每条 $nbytes 字节，最长 110 秒"
  printf '$ python3 xfer.py client 10.0.2.2 %s %s %s\n' "$PORT" "$nconn" "$nbytes" >> "$LOG"
  timeout 110 $C python3 xfer.py client 10.0.2.2 $PORT "$nconn" "$nbytes" > "$OUT/$TAG-$step.cli" 2>&1
  cat "$OUT/$TAG-$step.cli" >> "$LOG"
  stop_bg
  note "服务端收到的字节数"
  sleep 1; cat "$OUT/$TAG-$step.srv" >> "$LOG"
  note "client 一侧的计数(新建的命名空间，从 0 开始数)"
  cmd "$C nstat -az TcpOutSegs TcpRetransSegs TcpExtTCPTimeouts TcpExtTCPFastRetrans TcpExtTCPSlowStartRetrans TcpExtTCPLossProbes TcpExtTCPLostRetransmit TcpExtTCPSpuriousRTOs"
  note "窄路上的队列统计(tbf 那一行的 dropped = 队列满了丢的包数)"
  cmd "$R tc -s qdisc show dev eth-s"
  cp "$ssf" "$LOGDIR/$TAG-$step.ss"; cp "$ssf.mem" "$LOGDIR/$TAG-$step.mem"
  note "发送缓冲区取值(skmem 里 tb = 发送缓冲区上限，t = 已占用)采样在 logs/$TAG-$step.mem；前 3 行和最后 3 行如下"
  head -3 "$ssf.mem" >> "$LOG"; tail -3 "$ssf.mem" >> "$LOG"
  note "ss 采样的汇总(采样原文在 logs/$TAG-$step.ss)"
  local st; st=$(ss_stats "$ssf"); echo "$st" >> "$LOG"
  # 汇总进 summary
  local res; res=$(grep '^RESULT' "$OUT/$TAG-$step.cli")
  {
    echo "${step}_secs=$(echo "$res" | sed -n 's/.*secs=\([0-9.]*\).*/\1/p')"
    echo "${step}_goodput_mbit=$(echo "$res" | sed -n 's/.*goodput_mbit=\([0-9.]*\).*/\1/p')"
    echo "${step}_done=$(echo "$res" | sed -n 's/.*done=\([0-9]\).*/\1/p')"
    echo "${step}_router_drops=$($R tc -s qdisc show dev eth-s | awk '/^qdisc tbf/{f=1;next} /^qdisc/{f=0} f && /Sent/ {gsub(/[(),]/,""); for(i=1;i<=NF;i++) if($i=="dropped") print $(i+1)}' | head -1)"
    for k in TcpOutSegs TcpRetransSegs TcpExtTCPTimeouts TcpExtTCPFastRetrans TcpExtTCPSlowStartRetrans TcpExtTCPLossProbes; do
      echo "${step}_$k=$($C nstat -az $k | awk -v k=$k '$1==k {print $2}')"
    done
    for kv in $st; do echo "${step}_$kv"; done
  } >> "$SUMMARY"
  for n in client server; do ip netns exec $n ss -K -t > /dev/null 2>&1; done
}

M32=4194304
run_step A1 1 20000000 "" ""
run_step A4 4 8000000 "" ""
run_step B1 1 20000000 "$M32 $M32 $M32" "4096 $M32 16777216"
M64=16777216
run_step B2 1 20000000 "$M64 $M64 $M64" "4096 $M32 33554432"

stop_bg
for n in client router server; do ip netns del $n 2>/dev/null; done
echo "== done; summary: $SUMMARY"
cat "$SUMMARY"
