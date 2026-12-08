#!/bin/bash
# 第五篇 00·十六步：用 bpftrace 把 a4-walk.md §3 的 echo 实验在没改的内核上函数级地跟踪一遍。
# 在虚拟机里以 root 运行：
#   mkdir -p /lab/deep/00 && cp -r ./* /lab/deep/00 && cd /lab/deep/00 && bash run.sh base
# 需要：gcc、python3、iproute2、tcpdump、bpftrace、ethtool。
# 日志写到 logs/<标签>-*.log，三种行："$ " 开头 = 实际执行的命令；"# " 开头 = 脚本加的说明；其余 = 命令的原始输出。
# 整套重复 3 遍(第 1 遍的日志不带后缀，第 2、3 遍带 .run2 / .run3)。预计 3 分钟左右。
set -u
LABEL=${1:-base}
cd "$(dirname "$(readlink -f "$0")")" || exit 2
LOGDIR=logs; OUT=out
rm -rf "$LOGDIR" "$OUT"; mkdir -p "$LOGDIR" "$OUT"
export LC_ALL=C
C="ip netns exec client"; S="ip netns exec server"; R="ip netns exec router"
SUMMARY="$LOGDIR/$LABEL-summary.txt"; : > "$SUMMARY"
note() { printf '# %s\n' "$*" >> "$LOG"; }
cmd()  { printf '$ %s\n' "$*" >> "$LOG"; eval "$*" >> "$LOG" 2>&1; }
begin() { LOG="$1"; : > "$LOG"; printf '# uname -r\n%s\n' "$(uname -r)" >> "$LOG"; }
wait_for() { local f=$1 re=$2 max=$3 i=0; while [ $i -lt $((max * 10)) ]; do grep -qE "$re" "$f" 2>/dev/null && return 0; sleep 0.1; i=$((i + 1)); done; return 1; }

# ---- 编译 ----
gcc -O1 -o echo_server echo_server.c && gcc -O1 -o echo_client echo_client.c || { echo "编译失败"; exit 2; }

# ---- 三台机器：client 10.0.1.2 / router 10.0.1.1 + 10.0.2.1 / server 10.0.2.2，不加延迟不加丢包 ----
setup() {
  pkill -x echo_server 2>/dev/null; pkill -x echo_client 2>/dev/null; pkill -x tcpdump 2>/dev/null; pkill -x bpftrace 2>/dev/null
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
  $C ping -c 1 -q 10.0.2.2 > /dev/null    # 先把邻居表填好，免得抓包里混进 ARP
}

# ---- 环境 ----
begin "$LOGDIR/$LABEL-env.log"
cmd "uname -r"
cmd "grep PREEMPT /boot/config-\$(uname -r)"
cmd "grep -E '^(TCP|request_sock_TCP|tw_sock_TCP) ' /proc/slabinfo"
cmd "nproc"
cmd "bpftrace --version"
cmd "grep -E 'CONFIG_HZ=|CONFIG_NO_HZ|CONFIG_IRQ_FORCED_THREADING|CONFIG_PREEMPT_RT' /boot/config-\$(uname -r)"
cmd "cat /proc/sys/net/ipv4/tcp_autocorking /proc/sys/net/ipv4/tcp_low_latency 2>&1"
setup
for pair in "client eth0" "router eth-c" "router eth-s" "server eth0"; do
  set -- $pair
  note "ethtool -k $2 (在 $1 里)：只列 gro、gso、tso、lro、rx-gro-list 相关行"
  cmd "ip netns exec $1 ethtool -k $2 | grep -E 'generic-receive-offload|generic-segmentation-offload|tcp-segmentation-offload|large-receive-offload|rx-gro-list|rx-udp-gro-forwarding'"
done
note "veth 的详细信息(ip -d link)"
cmd "$C ip -d link show eth0"
cmd "$R ip -d link show eth-c"
cmd "$R ip -d link show eth-s"
cmd "$S ip -d link show eth0"
note "net.core.backlog / netdev 相关"
cmd "sysctl net.core.netdev_max_backlog net.core.dev_weight net.core.netdev_budget"
cmd "$C ip link show eth0 | head -1"

# ---- 哪些函数挂得上 ----
begin "$LOGDIR/$LABEL-attach.log"
note "对 funcs.txt 里的每个函数，各用一条只含这一个探针的 bpftrace 试挂一次(fentry / fexit；没有登记的再试同一个函数的 kprobe)"
note "OK = 挂上；NOT_LISTED = fentry 和 kprobe 都没有这个符号(没有独立的函数体，多半被内联进调用它的函数)；ATTACH_FAIL = 登记了但挂不上"
grep -v '^#' funcs.txt | awk 'NF==3' > $OUT/funcs.list
cat $OUT/funcs.list | xargs -P 3 -L 1 bash ./attach1.sh > $OUT/attach.res 2>&1
sort -k2,2 -k3,3 $OUT/attach.res >> "$LOG"
awk '$4=="OK" || ($3=="kprobe" && $4=="OK"){print $1, $2, $3}' $OUT/attach.res > $OUT/attach-ok.txt
nfail=$(awk '$3=="entry" && $4!="OK"' $OUT/attach.res | wc -l)
kv() { printf '%s=%s\n' "$1" "$2" >> "$SUMMARY"; }
python3 gen_bt.py funcs.txt $OUT/attach-ok.txt > $OUT/trace.bt 2> $OUT/gen_bt.err
note "生成的 bpftrace 脚本是 trace.bt(同目录)；生成时的报错(应为空)："
cmd "cat $OUT/gen_bt.err"

IC=$(stat -L -c %i /var/run/netns/client); IR=$(stat -L -c %i /var/run/netns/router); IS=$(stat -L -c %i /var/run/netns/server)

# ---- 跟踪：整套 3 遍 ----
one_round() {
  local r=$1 sfx=$2
  setup
  IC=$(stat -L -c %i /var/run/netns/client); IR=$(stat -L -c %i /var/run/netns/router); IS=$(stat -L -c %i /var/run/netns/server)
  rm -f $OUT/tcpdump.$r $OUT/bt.$r $OUT/server.$r $OUT/client.$r
  $C tcpdump -i eth0 -nn -tt -S -l 'tcp port 9000' > $OUT/tcpdump.$r 2>&1 &
  wait_for $OUT/tcpdump.$r "listening on" 10
  bpftrace $OUT/trace.bt $IC $IR $IS > $OUT/bt.$r 2>&1 &
  BTPID=$!
  wait_for $OUT/bt.$r "^READY" 60 || echo "bpftrace 没起来" >> $OUT/bt.$r
  $S ./echo_server > $OUT/server.$r 2>&1 &
  sleep 1
  printf 'hello\n' | timeout 10 $C ./echo_client 10.0.2.2 > $OUT/client.$r 2>&1
  sleep 2
  kill -INT $BTPID 2>/dev/null; wait $BTPID 2>/dev/null
  pkill -INT -x tcpdump; sleep 0.5
  pkill -x echo_server; pkill -x echo_client; sleep 0.3
  # 日志：命令行 + 原始输出
  begin "$LOGDIR/$LABEL-trace$sfx.log"
  note "bpftrace trace.bt $IC $IR $IS    (三个数 = client、router、server 命名空间的 inode 号)"
  note "字段见 gen_bt.py 开头的说明；下面是 bpftrace 的原始输出，未排序未加工"
  cat $OUT/bt.$r >> "$LOGDIR/$LABEL-trace$sfx.log"
  begin "$LOGDIR/$LABEL-tcpdump$sfx.log"
  note "client 的 eth0 上抓 tcp port 9000：tcpdump -i eth0 -nn -tt -S -l 'tcp port 9000'"
  cat $OUT/tcpdump.$r >> "$LOGDIR/$LABEL-tcpdump$sfx.log"
  begin "$LOGDIR/$LABEL-prog$sfx.log"
  note "客户端、服务端程序自己的输出"
  note "client:"; cat $OUT/client.$r >> "$LOGDIR/$LABEL-prog$sfx.log"
  note "server:"; cat $OUT/server.$r >> "$LOGDIR/$LABEL-prog$sfx.log"
}
echo "== $LABEL round1 $(date +%T)"; one_round 1 ""
echo "== $LABEL round2 $(date +%T)"; one_round 2 ".run2"
echo "== $LABEL round3 $(date +%T)"; one_round 3 ".run3"

# ---- 整理：步骤表和汇总由脚本从跟踪输出生成 ----
echo "== $LABEL steps $(date +%T)"
python3 make_steps.py "$LABEL" "$LOGDIR" > "$OUT/make_steps.out" 2>&1; tail -5 "$OUT/make_steps.out"
echo "# 汇总在 $SUMMARY"; cat "$SUMMARY" | head -80
