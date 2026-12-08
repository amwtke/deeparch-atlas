#!/bin/bash
# 06 acceptq：握完手等 accept 的队列没有上限会怎样。
# 用法：bash run.sh <base|mod>，在 /lab/deep/06/ 里运行。
TAG=${1:?usage: run.sh base|mod}
cd "$(dirname "$(readlink -f "$0")")" || exit 2
LOGDIR=logs; OUT=out
mkdir -p "$LOGDIR" "$OUT"
export LC_ALL=C
NCONN=20000
note() { printf '# %s\n' "$*" >> "$LOG"; }
cmd()  { printf '$ %s\n' "$*" >> "$LOG"; eval "$*" >> "$LOG" 2>&1; }
begin() { LOG="$LOGDIR/$1.log"; : > "$LOG"; echo "== $1 $(date +%T)"; note "uname -r: $(uname -r)"; }
C="ip netns exec client"; S="ip netns exec server"; R="ip netns exec router"
SUM="$LOGDIR/$TAG-summary.txt"; : > "$SUM"
put() { echo "$1=$2" >> "$SUM"; note "$1=$2"; }

gcc -O2 -o acq_listen acq_listen.c || exit 2
gcc -O2 -o acq_conn acq_conn.c || exit 2

cleanup() {
  pkill -x acq_listen 2>/dev/null; pkill -x acq_conn 2>/dev/null
  # 上一步留下的连接先销毁，免得删命名空间时还在重发
  for n in client server; do ip netns exec $n ss -K -t > /dev/null 2>&1; done
  for n in client router server; do ip netns del $n 2>/dev/null; done
}
setup() {
  cleanup; sleep 0.5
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
  # 每段 5 毫秒，一个来回 20 毫秒
  $R tc qdisc add dev eth-s root netem delay 5ms
  $R tc qdisc add dev eth-c root netem delay 5ms
  sleep 2
  $C ping -c 1 -q 10.0.2.2 > /dev/null
}
nst() { ip netns exec "$1" nstat -az "$2" 2>/dev/null | awk -v n="$2" '$1==n{print $2}'; }
slab_active() { awk -v n="$1" '$1==n{print $2}' /proc/slabinfo 2>/dev/null; }
memavail() { awk '/^MemAvailable:/{print $2}' /proc/meminfo; }
sockstat_tcp() { ip netns exec "$2" awk -v k="$1" '/^TCP:/{for(i=2;i<=NF;i++) if($i==k) print $(i+1)}' /proc/net/sockstat; }
lsn_q() { $S ss -H -ltn 'sport = :9000' | awk -v c="$1" '{print $c}'; }   # 2=Recv-Q(accept 队列长度) 3=Send-Q(上限)

# step <名字> <syncookies 0/1> <batch> <tick_ms> <window_s>
step() {
  local name=$1 cookies=$2 batch=$3 tick=$4 window=$5 p="$1" i v
  begin "$TAG-$name"; setup
  note "步骤 $name：server 一侧 tcp_syncookies=$cookies；listen(8)；client 每 ${tick}ms 发起 $batch 个 connect（0 表示不等），共 $NCONN 条，最多等 ${window}s"
  cmd "$S sysctl -w net.ipv4.tcp_syncookies=$cookies"
  cmd "$S sysctl net.core.somaxconn net.ipv4.tcp_max_syn_backlog"
  cmd "$C sysctl net.ipv4.ip_local_port_range"
  local slab0 rsl0 mem0
  slab0=$(slab_active TCP); rsl0=$(slab_active request_sock_TCP); mem0=$(memavail)
  put "${p}_slab_TCP_before" "${slab0:-NA}"
  put "${p}_slab_reqsock_before" "${rsl0:-NA}"

  note "起监听程序，只 listen 不 accept"
  $S ./acq_listen 9000 8 > "$OUT/$name.lsn" 2>&1 &
  sleep 1
  cmd "$S ss -ltn 'sport = :9000'"
  note "起客户端，开始建连接"
  $C ./acq_conn 10.0.2.2 9000 $NCONN $window $batch $tick > "$OUT/$name.cli" 2>&1 &
  for i in $(seq 1 $(( (window + 30) * 2 ))); do
    grep -q '^done=1' "$OUT/$name.cli" && break
    # 内存保护：MemAvailable 比起点少了 1.5 GB（1572864 kB）就停
    if [ $(( mem0 - $(memavail) )) -gt 1572864 ]; then note "内存涨过 1.5 GB，停止"; pkill -x acq_conn; put "${p}_mem_guard_hit" 1; break; fi
    sleep 0.5
  done
  sleep 2    # 让在路上的包落地

  note "---- 建完以后的状态 ----"
  cmd "cat $OUT/$name.cli"
  cmd "$S ss -ltn 'sport = :9000'"
  cmd "$S cat /proc/net/sockstat"
  cmd "$R tc -s qdisc show dev eth-s"
  cmd "$R tc -s qdisc show dev eth-c"
  cmd "$S nstat -az | grep -E 'TcpExt(ListenOverflows|ListenDrops|TCPReqQFull|Syncookies)'"
  cmd "$C cat /proc/net/sockstat"
  cmd "grep -E '^(TCP|request_sock_TCP) ' /proc/slabinfo"
  cmd "grep -E '^(MemTotal|MemAvailable)' /proc/meminfo"
  for v in TcpExtListenOverflows TcpExtListenDrops TcpExtTCPReqQFullDoCookies TcpExtTCPReqQFullDrop TcpExtSyncookiesSent TcpExtSyncookiesRecv; do
    put "${p}_server_$v" "$(nst server $v)"
  done
  put "${p}_client_TcpExtTCPSynRetrans" "$(nst client TcpExtTCPSynRetrans)"
  for v in issued client_connected client_failed client_pending connect_err first_errno first_ok_s last_ok_s elapsed_s; do
    put "${p}_$v" "$(awk -F= -v k=$v '$1==k{print $2}' "$OUT/$name.cli")"
  done
  put "${p}_accept_queue_len" "$(lsn_q 2)"
  put "${p}_accept_queue_max" "$(lsn_q 3)"
  put "${p}_server_established" "$($S ss -H -tan state established '( sport = :9000 )' | wc -l)"
  put "${p}_server_synrecv" "$($S ss -H -tan state syn-recv '( sport = :9000 )' | wc -l)"
  put "${p}_client_established" "$($C ss -H -tan state established '( dport = :9000 )' | wc -l)"
  put "${p}_client_synsent" "$($C ss -H -tan state syn-sent '( dport = :9000 )' | wc -l)"
  put "${p}_sockstat_server_inuse" "$(sockstat_tcp inuse server)"
  put "${p}_sockstat_client_inuse" "$(sockstat_tcp inuse client)"
  put "${p}_sockstat_tcp_mem_pages" "$(sockstat_tcp mem server)"
  local slab1 rsl1
  slab1=$(slab_active TCP); rsl1=$(slab_active request_sock_TCP)
  put "${p}_slab_TCP_after" "${slab1:-NA}"
  put "${p}_slab_reqsock_after" "${rsl1:-NA}"
  [ -n "$slab0" ] && [ -n "$slab1" ] && put "${p}_slab_TCP_delta" "$((slab1 - slab0))"
  put "${p}_memavail_delta_kB" "$(( $(memavail) - mem0 ))"

  note "---- 让程序一次 accept 光 ----"
  pkill -USR1 -x acq_listen
  for i in $(seq 1 60); do grep -q '^drained=' "$OUT/$name.lsn" && break; sleep 0.5; done
  cmd "cat $OUT/$name.lsn"
  put "${p}_drained" "$(sed -n 's/^drained=\([0-9]*\).*/\1/p' "$OUT/$name.lsn")"
  put "${p}_drain_ms" "$(sed -n 's/.*drain_ms=\([0-9.]*\)/\1/p' "$OUT/$name.lsn")"
  cmd "$S ss -ltn 'sport = :9000'"
  cleanup
}

# 步骤 1：一口气发（每轮 500 个、不等），cookies 打开（系统默认）
step burst-cookie   1 500 0  30
# 步骤 2：握一半队列不让满（每 25ms 只发 8 个，一个来回 20ms），cookies 关掉：只剩 accept 队列在限制
step paced          0 8   25 100
# 步骤 3：一口气发，cookies 关掉：握一半的那个队列也在限制
step burst-nocookie 0 500 0  30

cleanup
echo "summary: $SUM"
