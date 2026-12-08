#!/bin/bash
# 第五篇 11 nagle 的实验。复制到虚拟机的 /lab/deep/11/ 里运行： bash run.sh <base|mod>
# 需要：gcc、python3、iproute2(ip / tc / ss / nstat)、tcpdump。
# 拓扑：client(10.0.1.2) - router(10.0.1.1 / 10.0.2.1) - server(10.0.2.2)，router 两侧各加 10 毫秒延迟，往返 20 毫秒。
# client 每 100 微秒写 1 个字节，写 10000 次(约 1 秒)。每一轮都重搭命名空间。
# 六轮：
#   dflt      默认（Nagle 开，autocorking 开）
#   noac      Nagle 开，autocorking 关
#   nodelay   TCP_NODELAY，autocorking 开
#   nodelay_noac  TCP_NODELAY，autocorking 关
#   quickack  Nagle 开，autocorking 关，server 每次 read 后设 TCP_QUICKACK（不做延迟确认）
#   dack_hold Nagle 开，autocorking 关，server 在 accept 之后 3 秒内不 read（确认只能靠延迟确认定时器）
#   iw10      TCP_NODELAY，autocorking 关，初始拥塞窗口保持默认 10（对照：发送被拥塞窗口卡住时的样子）
# 其余各轮把 client 一侧的初始拥塞窗口设成 1000，免得 20 毫秒内要发出的上百个小包被拥塞窗口挡住。
set -u
LABEL=${1:-base}
cd /lab/deep/11 || exit 2
LOGDIR=logs; OUT=out
mkdir -p "$LOGDIR" "$OUT"
export LC_ALL=C
PORT=9000
N=10000; GAP_US=100
SUMMARY="$LOGDIR/$LABEL-summary.txt"; : > "$SUMMARY"
note() { printf '# %s\n' "$*" >> "$LOG"; }
cmd()  { printf '$ %s\n' "$*" >> "$LOG"; eval "$*" >> "$LOG" 2>&1; }
begin() { LOG="$LOGDIR/$LABEL-$1.log"; : > "$LOG"; echo "== $LABEL $1 $(date +%T)"; echo "$ uname -r" >> "$LOG"; uname -r >> "$LOG"; }
C="ip netns exec client"; S="ip netns exec server"; R="ip netns exec router"
kv() { echo "$1" >> "$SUMMARY"; }   # 名字=数值

cleanup() {
  pkill -x nl_client 2>/dev/null; pkill -x nl_server 2>/dev/null; pkill -x tcpdump 2>/dev/null
  for n in client server; do ip netns exec $n ss -K -t > /dev/null 2>&1; done
  for n in client router server; do ip netns del $n 2>/dev/null; done
}
trap cleanup EXIT
cleanup
sleep 0.5

setup() {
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
  $R tc qdisc add dev eth-s root netem delay 10ms
  $R tc qdisc add dev eth-c root netem delay 10ms
  sleep 2
  $C ping -c 1 -q 10.0.2.2 > /dev/null
}

gcc -O2 -o nl_client nl_client.c && gcc -O2 -o nl_server nl_server.c || { echo "编译失败"; exit 1; }

# round <名字> <autocork 0|1> <nodelay 0|1> <server quickack 0|1> <initcwnd> [server 先不读的毫秒]
round() {
  local name=$1 ac=$2 nd=$3 qa=$4 iw=$5 hold=${6:-0}
  begin "$name"
  cleanup; sleep 0.5; setup
  note "本轮：autocorking=$ac TCP_NODELAY=$nd server_quickack=$qa initcwnd=$iw server_hold_ms=$hold；往返 20 毫秒，每 ${GAP_US} 微秒写 1 字节共 $N 次"
  cmd "$C sysctl -w net.ipv4.tcp_autocorking=$ac"
  cmd "$C ip route change default via 10.0.1.1 initcwnd $iw"
  cmd "$C ip route show"
  $S timeout 60 ./nl_server $PORT $qa 50 $hold > "$OUT/$LABEL-$name.server" 2>&1 &
  local spid=$!
  $S tcpdump -nn -i eth0 -B 8192 -s 128 -U -w "$OUT/$LABEL-$name.pcap" "tcp port $PORT" > "$OUT/$LABEL-$name.tcpdump" 2>&1 &
  sleep 1.5
  note "client 开始写"
  printf '$ %s\n' "$C ./nl_client 10.0.2.2 $PORT $N $GAP_US $nd 1500" >> "$LOG"
  $C timeout 60 ./nl_client 10.0.2.2 $PORT $N $GAP_US $nd 1500 > "$OUT/$LABEL-$name.client" 2>&1 &
  local cpid=$!
  sleep 0.6
  note "写到一半时 client 一侧这条连接的状态（cwnd / 在途包数 / rtt）"
  cmd "$C ss -tin dport = :$PORT"
  wait $cpid
  wait $spid
  sleep 1
  pkill -x tcpdump; sleep 0.5
  note "client 一侧的计数（TCPAutoCorking 是 autocorking 压住了多少次）"
  cmd "$C nstat -az TcpOutSegs TcpExtTCPAutoCorking TcpRetransSegs"
  note "client 程序输出"
  cmd "cat $OUT/$LABEL-$name.client"
  note "server 程序输出"
  cmd "cat $OUT/$LABEL-$name.server"
  note "tcpdump 输出(含丢包统计)"
  cmd "cat $OUT/$LABEL-$name.tcpdump"
  note "pcap 统计"
  cmd "python3 pcap_stats.py $OUT/$LABEL-$name.pcap $name $PORT"
  python3 pcap_stats.py "$OUT/$LABEL-$name.pcap" "$name" $PORT | grep -v '^#' >> "$SUMMARY"
  sed -e "s/^/${name}_/" "$OUT/$LABEL-$name.client" >> "$SUMMARY"
  sed -e "s/^/${name}_/" "$OUT/$LABEL-$name.server" >> "$SUMMARY"
  local ac_n
  ac_n=$($C nstat -az TcpExtTCPAutoCorking | awk '/TcpExtTCPAutoCorking/ {print $2}')
  kv "${name}_autocork_hits=${ac_n:-0}"
}

#      名字          ac nd qa iw hold
round  dflt          1  0  0  1000
round  noac          0  0  0  1000
round  nodelay       1  1  0  1000
round  nodelay_noac  0  1  0  1000
round  quickack      0  0  1  1000
round  dack_hold     0  0  0  1000 3000
round  iw10          0  1  0  10

echo "== 完成，汇总见 $SUMMARY"
cat "$SUMMARY"
