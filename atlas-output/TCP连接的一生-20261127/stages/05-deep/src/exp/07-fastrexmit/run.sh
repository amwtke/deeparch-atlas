#!/bin/bash
# 第五篇 07：重发的两条路。放进 /lab/deep/07/ 以 root 运行：  bash run.sh base   或   bash run.sh mod
# 标签只用来给日志起名；两种内核跑的步骤完全一样。
# 拓扑：client(10.0.1.2) - router(10.0.1.1 / 10.0.2.1, 转发) - server(10.0.2.2)，两段链路各加 10 毫秒延迟（往返约 20 毫秒）。
# 丢包：router 往 server 那一侧的出口(eth-s)，连接建好以后再加 1% 随机丢包(netem, seed 固定)，只影响数据方向。
# client 把 veth 的 gso_max_segs 设成 1，让每个发出去的包只带一个 MSS；否则 netem 一次丢掉的是一个最大 64 KB 的大包。
# 情况：er3 = tcp_early_retrans 3（默认，超时前试探开着）；er0 = 0（关掉超时前试探）。
# 每步最长 120 秒，整套不超过 10 分钟。
set -u
LABEL=${1:-base}
cd /lab/deep/07 || exit 2
LOGDIR=logs; OUT=out
mkdir -p "$LOGDIR" "$OUT"
export LC_ALL=C
SIZE_MB=20
TMAX=100          # 每个情况里，client 最多发这么多秒
note() { printf '# %s\n' "$*" >> "$LOG"; }
cmd()  { printf '$ %s\n' "$*" >> "$LOG"; eval "$*" >> "$LOG" 2>&1; }
begin() { LOG="$LOGDIR/$LABEL-$1.log"; : > "$LOG"; echo "== $LABEL $1 $(date +%T)"; echo "$ uname -r" >> "$LOG"; uname -r >> "$LOG"; }
C="ip netns exec client"; S="ip netns exec server"; R="ip netns exec router"
T0=$SECONDS

cleanup() {
  pkill -x tcpdump 2>/dev/null; pkill -x ss 2>/dev/null
  pkill -x python3 2>/dev/null   # 实验机里只有本实验用 python3
  for n in client server; do ip netns exec $n ss -K -t > /dev/null 2>&1; done
  for n in client router server; do ip netns del $n 2>/dev/null; done
}

setup() {
  cleanup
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
  $R tc qdisc add dev eth-s root netem delay 10ms limit 10000
  $R tc qdisc add dev eth-c root netem delay 10ms limit 10000
  sleep 2
  $C ping -c 1 -q 10.0.2.2 > /dev/null
}

run_case() {          # $1 = 情况名, $2 = tcp_early_retrans 的值
  local name=$1 er=$2
  begin "$name"
  setup
  note "情况 $name：client 一侧 tcp_early_retrans=$er；20 MB 从 client 发到 server；往返约 20 毫秒；连接建好后 router 往 server 一侧丢 1%"
  cmd "$C sysctl -w net.ipv4.tcp_early_retrans=$er"
  cmd "$C sysctl net.ipv4.tcp_early_retrans net.ipv4.tcp_recovery net.ipv4.tcp_sack net.ipv4.tcp_reordering"
  cmd "ip -n client link set dev eth0 gso_max_segs 1"
  cmd "ip -n client -d link show dev eth0 | grep -o 'gso_max_segs [0-9]*'"
  rm -f "$OUT/$LABEL-$name-"* "$OUT/$LABEL-$name.err" "$OUT/go-$name" "$OUT/conn-$name"
  note "起 server（最长 $((TMAX+10)) 秒）"
  $S python3 xfer.py server 9000 "$OUT/$LABEL-$name-server.json" $((TMAX+10)) &
  local spid=$!
  sleep 0.5
  note "起 client；连上以后它写标记文件 $OUT/conn-$name，等 $OUT/go-$name 出现才开始发"
  $C python3 xfer.py client 10.0.2.2 9000 $SIZE_MB $TMAX "$OUT/$LABEL-$name-client.json" "$OUT/conn-$name" "$OUT/go-$name" &
  local cpid=$!
  local i=0
  while [ ! -e "$OUT/conn-$name" ] && [ $i -lt 200 ]; do sleep 0.05; i=$((i+1)); done
  note "连接已建好，现在给 eth-s 加 1% 丢包（seed 7）再放行"
  cmd "$R tc qdisc change dev eth-s root netem delay 10ms limit 10000 loss random 1% seed 7"
  cmd "$R tc qdisc show dev eth-s"
  if $R tc qdisc show dev eth-s | grep -q 'loss 1%'; then note "检查：netem 丢包规则在"; else note "错误：netem 丢包规则没生效"; echo "ERROR netem" >> "$OUT/$LABEL-$name.err"; fi
  touch "$OUT/go-$name"
  # 每 2 秒记一次 client 一侧这条连接的状态，写到单独的文件，最多 $TMAX 秒
  ( j=0; while [ $j -lt $((TMAX/2)) ]; do
      printf '== t=%ss\n' $((j*2)); $C ss -tin dst 10.0.2.2:9000 2>&1; sleep 2; j=$((j+1)); done ) > "$LOGDIR/$LABEL-$name-ss.log" 2>&1 &
  local sspid=$!
  wait $cpid
  wait $spid
  kill $sspid 2>/dev/null; pkill -x ss 2>/dev/null
  note "client 结果："
  cmd "cat $OUT/$LABEL-$name-client.json"
  note "server 结果："
  cmd "cat $OUT/$LABEL-$name-server.json"
  note "client 一侧的重发相关计数（命名空间是新建的，从 0 起）："
  $C python3 counters.py > "$OUT/$LABEL-$name.cnt" 2>&1
  cmd "cat $OUT/$LABEL-$name.cnt"
  note "server 一侧的计数（收到多少个重复、乱序）："
  cmd "$S nstat -az TcpExtTCPDSACKOldSent TcpExtTCPDSACKOfoSent TcpExtTCPOFOQueue TcpExtTCPSACKReorder"
  note "router 往 server 一侧的 netem 丢了多少个包："
  cmd "$R tc -s qdisc show dev eth-s"
  $R tc -s qdisc show dev eth-s | grep -o 'dropped [0-9]*' | head -1 | awk '{print $2}' > "$OUT/$LABEL-$name.drops"
  cmd "$C ss -tin dst 10.0.2.2:9000"
  if [ "$(cat $OUT/$LABEL-$name.drops)" = "" ] || [ "$(cat $OUT/$LABEL-$name.drops)" = "0" ]; then note "错误：netem 没有丢任何包"; echo "ERROR drops0" >> "$OUT/$LABEL-$name.err"; fi
  cleanup
}

echo "== $LABEL start $(date +%T)"
run_case er3 3
run_case er0 0
LOG="$LOGDIR/$LABEL-summary.log"; : > "$LOG"
python3 summarize.py "$LABEL" er3 er0 > /dev/null
echo "== $LABEL done, $((SECONDS-T0)) s; summary:"
cat "$LOGDIR/$LABEL-summary.txt"
