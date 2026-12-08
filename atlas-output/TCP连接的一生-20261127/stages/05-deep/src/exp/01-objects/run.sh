#!/bin/bash
# 第五篇 01·两个对象：close 以后连接记录还剩下什么。
# 在虚拟机里以 root 运行：
#   mkdir -p /lab/deep/01 && cp -r ./* /lab/deep/01 && cd /lab/deep/01 && bash run.sh base   (没改的内核)
#                                                                         bash run.sh mod    (改过的内核)
# 标签只用来给日志起名，脚本不判断内核版本，两种内核跑的步骤完全相同。
# 需要：gcc、python3 不用；iproute2(ip / tc / ss / nstat)、tcpdump、bpftrace。
# 日志写到 logs/<标签>-<步骤>.log，三种行："$ " 开头 = 实际执行的命令；"# " 开头 = 脚本加的说明；其余 = 命令的原始输出。
# 整套预计 1 分钟左右，每一步都有时间上限，最长不超过 120 秒。
set -u
LABEL=${1:-base}
cd "$(dirname "$(readlink -f "$0")")" || exit 2
LOGDIR=logs; OUT=out
mkdir -p "$LOGDIR" "$OUT"
export LC_ALL=C
note() { printf '# %s\n' "$*" >> "$LOG"; }
cmd()  { printf '$ %s\n' "$*" >> "$LOG"; eval "$*" >> "$LOG" 2>&1; }
begin() { LOG="$LOGDIR/$LABEL-$1.log"; : > "$LOG"; echo "== $LABEL $1 $(date +%T)"; printf '# uname -r\n%s\n' "$(uname -r)" >> "$LOG"; }
C="ip netns exec client"; S="ip netns exec server"; R="ip netns exec router"
SUMMARY="$LOGDIR/$LABEL-summary.txt"; : > "$SUMMARY"
kv() { printf '%s=%s\n' "$1" "$2" >> "$SUMMARY"; }

# wait_for 文件 正则 最多等几秒：等到文件里出现某一行
wait_for() {
  local f=$1 re=$2 max=$3 i=0
  while [ $i -lt $((max * 10)) ]; do
    grep -qE "$re" "$f" 2>/dev/null && return 0
    sleep 0.1; i=$((i + 1))
  done
  return 1
}

# ---- 清场 + 三台机器重搭(拓扑和前几篇相同)，两段链路各加 10 毫秒延迟 ----
setup() {
  pkill -x slow_server 2>/dev/null; pkill -x bulk_client 2>/dev/null
  pkill -x tcpdump 2>/dev/null; pkill -x bpftrace 2>/dev/null
  # 上一步留下的、已经没有程序管的连接还会继续重发；先销毁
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
  $R tc qdisc add dev eth-s root netem delay 10ms
  $R tc qdisc add dev eth-c root netem delay 10ms
  sleep 2
  $C ping -c 1 -q 10.0.2.2 > /dev/null
}

cleanup() {
  pkill -x slow_server 2>/dev/null; pkill -x bulk_client 2>/dev/null
  pkill -x tcpdump 2>/dev/null; pkill -x bpftrace 2>/dev/null
  for n in client server; do ip netns exec $n ss -K -t > /dev/null 2>&1; done
  for n in client router server; do ip netns del $n 2>/dev/null; done
}
trap cleanup EXIT

gcc -O2 -Wall -o slow_server slow_server.c || exit 3
gcc -O2 -Wall -o bulk_client bulk_client.c || exit 3

# run_one 标签 要不要跟踪(1/0)：client 写 2 MB 马上 close，server 慢慢读；close 之后马上看 client 一侧还剩什么
BYTES=2097152
run_one() {
  local tag=$1 trace=$2 bp=0 dp=0 cp
  setup
  rm -f $OUT/*.$tag
  note "[$tag] 链路：client - router - server，两段各 10 毫秒延迟；client 发送缓冲区用 SO_SNDBUFFORCE 开到 4 MB"
  if [ "$trace" = 1 ]; then
    bpftrace trace.bt > $OUT/trace.$tag 2>&1 & bp=$!
    $C tcpdump -nn -i eth0 -l 'tcp port 9000 and (tcp[tcpflags] & (tcp-fin|tcp-rst) != 0)' > $OUT/dump.$tag 2>&1 & dp=$!
    wait_for $OUT/trace.$tag 'Attaching' 5 || true   # 输出被缓冲时看不到这一行，所以后面无论如何再等 3 秒
    wait_for $OUT/dump.$tag 'listening' 5 || true
    sleep 3
  fi
  $S ./slow_server 9000 > $OUT/server.$tag 2>&1 &
  wait_for $OUT/server.$tag 'listening' 5 || note "server 没有起来"
  cmd "date +%s.%N   # 起 client"
  $C ./bulk_client 10.0.2.2 9000 $BYTES 3 > $OUT/client.$tag 2>&1 & cp=$!
  wait_for $OUT/client.$tag 'CLOSED' 15 || note "client 没有走到 close"
  sleep 0.2
  note "[$tag] client 刚 close 完 0.2 秒。client 进程还活着，但它已经没有这条连接的 fd："
  cmd "ls -l /proc/$cp/fd | grep -c socket   # client 进程里还剩几个 socket 的 fd"
  note "[$tag] client 这一侧还能看到几条到 9000 端口的连接？(没有 users: 字段 = 没有进程在管)"
  cmd "$C ss -tanpoemi '( dport = :9000 )'"
  cmd "$C cat /proc/net/sockstat"
  cmd "$C nstat -az TcpExtTCPAbortOnData TcpExtTCPAbortOnClose TcpExtTCPAbortOnTimeout TcpOutRsts"
  cmd "$C ss -tanH '( dport = :9000 )' | wc -l"
  cmd "$C ss -tanpH '( dport = :9000 )' | grep -c users:"
  ORPHAN=$($C cat /proc/net/sockstat | sed -n 's/.*orphan \([0-9]*\).*/\1/p')
  CONN=$($C ss -tanH '( dport = :9000 )' | wc -l)
  WITHPROC=$($C ss -tanpH '( dport = :9000 )' | grep -c users:)
  ABORT_DATA=$($C nstat -az TcpExtTCPAbortOnData | awk '/TcpExtTCPAbortOnData/{print $2}')
  RSTS=$($C nstat -az TcpOutRsts | awk '/TcpOutRsts/{print $2}')
  wait_for $OUT/server.$tag 'server_total' 60 || note "server 60 秒内没有读完"
  sleep 1
  note "[$tag] server 读完 1 秒之后，client 一侧还有几条："
  cmd "$C ss -tanH '( dport = :9000 )'"
  cmd "$C cat /proc/net/sockstat"
  if [ "$trace" = 1 ]; then
    sleep 1
    kill -INT $dp $bp 2>/dev/null; wait $dp $bp 2>/dev/null
    note "[$tag] 线上的 FIN / RST (client 一侧抓的)："
    cmd "cat $OUT/dump.$tag"
    note "[$tag] tcp_close 被调了几次，连接记录是在哪里最后销毁的(调用栈里去掉 bpf_ 开头的行)："
    cmd "grep -v '^ *bpf_' $OUT/trace.$tag"
  fi
  note "[$tag] client / server 各自打印的结果："
  cmd "cat $OUT/client.$tag"
  cmd "cat $OUT/server.$tag"
  wait $cp 2>/dev/null
  # 汇总
  for w in $(grep -ohE '[a-z_]+=[^ ]+' $OUT/client.$tag $OUT/server.$tag); do
    kv "${tag}_${w%%=*}" "${w#*=}"
  done
  kv "${tag}_client_side_conn_lines_after_close" "$CONN"
  kv "${tag}_client_side_conn_lines_with_process" "$WITHPROC"
  kv "${tag}_orphan_count_after_close" "$ORPHAN"
  kv "${tag}_TcpExtTCPAbortOnData" "$ABORT_DATA"
  kv "${tag}_TcpOutRsts" "$RSTS"
  if [ "$trace" = 1 ]; then
    kv "${tag}_fin_lines_on_wire" "$(grep -c 'Flags \[F' $OUT/dump.$tag)"
    kv "${tag}_rst_lines_on_wire" "$(grep -c 'Flags \[R' $OUT/dump.$tag)"
    kv "${tag}_tcp_close_calls" "$(grep -c '^EV tcp_close' $OUT/trace.$tag)"
    awk '/^EV destroy_sock/{if(ev)print r; ev=1; r="no"; next} /^EV /{if(ev)print r; ev=0} ev && /__tcp_close/{r="yes"} END{if(ev)print r}' $OUT/trace.$tag > $OUT/destroy.$tag
    kv "${tag}_destroy_calls" "$(wc -l < $OUT/destroy.$tag)"
    kv "${tag}_destroy_called_from___tcp_close" "$(grep -c yes $OUT/destroy.$tag)"
  fi
}

begin close
note "实验：client 写 2 MB 后马上 close，server 每 5 毫秒读 16 KB。"
note "没改的内核预计：线上有 FIN、没有 RST；close 之后 client 一侧还有一条 FIN-WAIT-1 的连接、没有 users:、orphan 计数 >= 1；server 读满 2097152 字节后读到 eof。"
note "改过的内核预计：线上有 RST、没有 FIN；close 之后 client 一侧没有这条连接、orphan 为 0、TcpExtTCPAbortOnData 加 1；server 只读到 close 前已经发出去的那一小部分，然后读到 ECONNRESET。"
run_one a 1

begin repeat
note "同一个实验再跑 2 遍(不开跟踪)，看 server_total 稳不稳"
for k in b c; do
  note "== 第 $k 遍"
  run_one $k 0
done

begin summary
cmd "cat $SUMMARY"
echo "汇总写在 $SUMMARY"
