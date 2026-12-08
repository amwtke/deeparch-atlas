#!/bin/bash
# 第 09 项(两个缓冲区)的实验。在虚拟机里以 root 运行：
#   mkdir -p /lab/deep/09 && cp * /lab/deep/09 && cd /lab/deep/09 && bash run.sh base   (没改的内核)
#   bash run.sh mod                                                                       (改过的内核)
# 需要：python3、iproute2(ip / ss / nstat)。
# 只跑其中一段：bash run.sh base A    或    bash run.sh base B
# 跳过会把全机 TCP 内存顶到上限的 B 段：SKIP_GLOBAL=1 bash run.sh mod
#
# 两段：
#   A：1 条连接，server 不读，client 一直写(最多 1.5 GiB)。量 write 收下多少字节。
#   B：8 条连接，每条用 SO_SNDBUFFORCE 把发送缓冲区上限设成 256 MiB，server 不读。
#      这一段里每条连接自己的上限远远用不到，只剩全机的 TCP 内存上限在管。
#      没改的内核和改过的内核在 B 里预计结果一样；它回答"第二道把关自己管不管用"。
# 日志写到 logs/<标签>-<步骤>.log：
#   "$ " 开头 = 实际执行的命令；"# " 开头 = 脚本加的说明；其余 = 命令的原始输出。
# 注意：A 段在改过的内核上、B 段在两种内核上，都会让全机 TCP 内存到 tcp_mem 的上限附近甚至以上，
#       持续几秒到十几秒；这段时间初始命名空间里的连接(包括虚拟机自己的 ssh)可能收包变慢。
set -u
cd "$(dirname "$0")" || exit 2
LABEL=${1:-run}; shift || true
ONLY=" $* "
LOGDIR=logs; OUT=out
mkdir -p "$LOGDIR" "$OUT"
export LC_ALL=C
want() { [ "$ONLY" = "  " ] || [[ "$ONLY" == *" $1 "* ]]; }
note() { printf '# %s\n' "$*" >> "$LOG"; }
cmd()  { printf '$ %s\n' "$*" >> "$LOG"; eval "$*" >> "$LOG" 2>&1; }
begin() { LOG="$LOGDIR/$1.log"; : > "$LOG"; echo "== $1 $(date +%T)"; }
C="ip netns exec client"; S="ip netns exec server"; R="ip netns exec router"
SUM="$LOGDIR/$LABEL-summary.txt"
PAGE=$(getconf PAGESIZE)
SPID=""; CPID=""

# ---- 三台机器重搭一遍(和前几篇相同)；这一项不加延迟，也不限速 ----
cleanup() {
  for n in client server; do ip netns exec $n ss -K -t > /dev/null 2>&1; done
  [ -n "$CPID" ] && kill "$CPID" 2>/dev/null
  [ -n "$SPID" ] && kill "$SPID" 2>/dev/null
  wait 2>/dev/null
  for n in client router server; do ip netns del $n 2>/dev/null; done
  CPID=""; SPID=""
}
# 标签以 -lowmem 结尾时：整个实验期间把全机 tcp_mem 调低(单位页，8192/16384/24576 = 32/64/96 MiB)，结束(含异常退出)时恢复。
# 目的：让"被 tcp_mem 挡住"在 1.5 GiB 之前就出现，同时和不调的那一轮用同一版脚本对照。
TCPMEM_OLD=""
restore_tcpmem() { [ -n "$TCPMEM_OLD" ] && echo "$TCPMEM_OLD" > /proc/sys/net/ipv4/tcp_mem; TCPMEM_OLD=""; }
if [[ "$LABEL" == *-lowmem ]]; then
  TCPMEM_OLD=$(cat /proc/sys/net/ipv4/tcp_mem)
  echo "8192 16384 24576" > /proc/sys/net/ipv4/tcp_mem
fi
trap 'cleanup; restore_tcpmem' EXIT
setup() {
  for p in $(pgrep -f 'sndbuf_(client|server)\.py' 2>/dev/null); do [ "$p" != "$$" ] && kill "$p" 2>/dev/null; done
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
  sleep 1
  $C ping -c 1 -q 10.0.2.2 > /dev/null
}

kv() { sed -n "/^END /s/.* $1=\([^ ]*\).*/\1/p" "$2" | tail -1; }
sockstat_mem() { awk '/^TCP:/{for(i=1;i<=NF;i++) if($i=="mem") print $(i+1)}' /proc/net/sockstat; }

# phase 名字 连接数 客户端参数...   ——跑一段，写日志，往 summary 里追加 "<名字>_<项>=<值>"
phase() {
  local name=$1 conns=$2; shift 2
  begin "$LABEL-$name"
  cmd "uname -r"
  note "页大小 $PAGE 字节；tcp_mem 三个数的单位是页"
  cmd "cat /proc/sys/net/ipv4/tcp_mem /proc/sys/net/ipv4/tcp_wmem /proc/sys/net/ipv4/tcp_rmem"
  setup
  local CO="$OUT/$LABEL-$name-client.out" SO="$OUT/$LABEL-$name-server.out"
  : > "$CO"; : > "$SO"
  note "开始前全机 TCP 内存页数：$(sockstat_mem)"
  note "server 收 $conns 条连接，一个字节都不读；client 的参数：$*"
  $S python3 sndbuf_server.py 10.0.2.2 9000 "$conns" 200 > "$SO" 2>&1 &
  SPID=$!
  sleep 1
  $C python3 sndbuf_client.py --dst 10.0.2.2 --port 9000 --conns "$conns" "$@" > "$CO" 2>&1 &
  CPID=$!
  local i
  for i in $(seq 1 260); do grep -q '^READY' "$CO" && break; kill -0 "$CPID" 2>/dev/null || break; sleep 0.5; done
  note "client 的输出(START / PROG / END)："
  cmd "cat $CO"
  note "停下的这一刻(client 还没关)的状态："
  cmd "cat /proc/net/sockstat | grep '^TCP'"
  cmd "cat /proc/sys/net/ipv4/tcp_mem; free -m; dmesg | tail -5"
  cmd "$C ss -tnmiH dport = :9000"
  cmd "$S ss -tnmiH sport = :9000"
  cmd "$C nstat -az TcpExtTCPMemoryPressures TcpExtTCPMemoryPressuresChrono TcpExtTCPWqueueTooBig TcpExtTCPZeroWindowDrop"
  cmd "$S nstat -az TcpExtTCPRcvQDrop TcpExtTCPZeroWindowDrop TcpExtRcvPruned"
  $C ss -tnmH dport = :9000 > "$OUT/$LABEL-$name-ss-client.txt" 2>&1
  $S ss -tnmH sport = :9000 > "$OUT/$LABEL-$name-ss-server.txt" 2>&1
  local m_stop; m_stop=$(sockstat_mem)
  # 先把连接销毁、进程杀掉，把内存还回去
  cleanup
  sleep 2
  note "tcp_mem 当前值：$(cat /proc/sys/net/ipv4/tcp_mem)"
  note "清理后 2 秒，全机 TCP 内存页数：$(sockstat_mem)"
  {
    echo "${name}_bytes=$(kv bytes "$CO")"
    echo "${name}_reason=$(kv reason "$CO")"
    echo "${name}_elapsed_s=$(kv elapsed "$CO")"
    echo "${name}_last_block_s=$(kv last_block "$CO")"
    echo "${name}_max_send_call_s=$(kv max_send_call "$CO")"
    echo "${name}_mem_before_pages=$(kv mem_before "$CO")"
    echo "${name}_mem_end_pages=$(kv mem_end "$CO")"
    echo "${name}_mem_at_sample_pages=$m_stop"
    echo "${name}_peak_mem_pages=$(kv peak_mem_pages "$CO")"
    echo "${name}_per_conn_bytes=$(kv per_conn "$CO")"
    python3 skmem_sum.py < "$OUT/$LABEL-$name-ss-client.txt" | sed "s/^/${name}_client_skmem_/"
    python3 skmem_sum.py < "$OUT/$LABEL-$name-ss-server.txt" | sed "s/^/${name}_server_skmem_/"
  } >> "$SUM"
  note "summary 已追加到 $SUM"
}

: > "$SUM"
{
  echo "label=$LABEL"
  echo "kernel=$(uname -r)"
  echo "page_size=$PAGE"
  read -r m0 m1 m2 < /proc/sys/net/ipv4/tcp_mem
  echo "tcp_mem_min_pages=$m0"; echo "tcp_mem_pressure_pages=$m1"; echo "tcp_mem_max_pages=$m2"
  read -r w0 w1 w2 < /proc/sys/net/ipv4/tcp_wmem
  echo "tcp_wmem_min=$w0"; echo "tcp_wmem_default=$w1"; echo "tcp_wmem_max=$w2"
} >> "$SUM"

if want A; then
  # 单连接、阻塞写，每次 write 最多等 4 秒(SO_SNDTIMEO)
  phase A 1 --sndtimeo 4 --cap-mb 1536 --memcap-mb 1536 --time 100
fi
if want B && [ "${SKIP_GLOBAL:-0}" != 1 ]; then
  # 8 条连接，每条发送缓冲区上限 2 x 128 MiB；非阻塞轮流写，4 秒一个字节都写不进就算停
  phase B 8 --sndbuf-force 134217728 --cap-mb 1536 --memcap-mb 1536 --time 60 --stall 4
fi
echo "== 完成，汇总在 $SUM"
cat "$SUM"
