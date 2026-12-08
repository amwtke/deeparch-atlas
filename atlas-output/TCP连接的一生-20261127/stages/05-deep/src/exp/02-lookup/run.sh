#!/bin/bash
# 第五篇 02：包找连接记录。用法（在虚拟机里，root）：
#   mkdir -p /lab/deep/02 && cp * /lab/deep/02 && cd /lab/deep/02 && bash run.sh base   # 没改的内核
#   bash run.sh mod                                                                    # 改过的内核
# 需要：gcc、iproute2、bpftrace。脚本不判断内核版本，两种内核步骤完全相同。
# 日志写到 logs/<标签>-<步骤>.log：
#   "$ " 开头 = 实际执行的命令；"# " 开头 = 脚本加的说明；其余 = 命令的原始输出。
# 汇总写到 logs/<标签>-summary.txt，一行一个 名字=数值。
set -u
cd "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)" || exit 2
TAG=${1:-}
[ -n "$TAG" ] || { echo "usage: bash run.sh <base|mod>"; exit 2; }
LOGDIR=logs; OUT=out
mkdir -p "$LOGDIR" "$OUT"
export LC_ALL=C
SUM="$LOGDIR/$TAG-summary.txt"; : > "$SUM"
LEVELS="1000 5000 20000 50000"
PORT=9000                      # 要和 lookup.bt 里的 9000 一致
GROW_LIMIT=100                 # 每一档 grow 最长 100 秒（档与档之间连接数是累计的）
TOTAL_LIMIT=500                # 整套超过 500 秒，就不再开始新的一档

note()  { printf '# %s\n' "$*" >> "$LOG"; }
cmd()   { printf '$ %s\n' "$*" >> "$LOG"; eval "$*" >> "$LOG" 2>&1; }
begin() { LOG="$LOGDIR/$TAG-$1.log"; : > "$LOG"; printf '$ uname -r\n%s\n' "$(uname -r)" >> "$LOG"; echo "== $1 $(date +%T)"; }
C="ip netns exec client"; S="ip netns exec server"; R="ip netns exec router"
SPID=""; CPID=""; BPID=""

cleanup() {
  { exec 9>&-; } 2>/dev/null
  [ -n "$BPID" ] && kill -INT "$BPID" 2>/dev/null
  # 先杀服务端：它的连接设了 SO_LINGER 0，退出时发 RST，客户端一侧的查找链很短
  [ -n "$SPID" ] && kill "$SPID" 2>/dev/null
  sleep 2
  [ -n "$CPID" ] && kill "$CPID" 2>/dev/null
  wait 2>/dev/null
  for n in client server; do ip netns exec $n ss -K -t > /dev/null 2>&1; done
  for n in client router server; do ip netns del $n 2>/dev/null; done
}
trap cleanup EXIT

# ---- 清掉上一次留下的东西，重搭三台机器（和前几篇相同，两段链路不加延迟）----
pkill -x lk_server 2>/dev/null; pkill -x lk_client 2>/dev/null; pkill -x bpftrace 2>/dev/null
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
# 路由器上不做 early demux：转发的包在那里也会查一遍连接表，会把路由器那一侧的查找也算进来
$R sysctl -q -w net.ipv4.ip_early_demux=0
# 客户端的本地端口范围放宽到 1024~65535(64512 个)，才装得下 50000 条到同一个 地址:端口 的连接
$C sysctl -q -w net.ipv4.ip_local_port_range="1024 65535"
$S sysctl -q -w net.core.somaxconn=65535 net.ipv4.tcp_max_syn_backlog=65535
sleep 2
$C ping -c 1 -q 10.0.2.2 > /dev/null

[ lk_server -nt lk_server.c ] || gcc -O2 -o lk_server lk_server.c || exit 3
[ lk_client -nt lk_client.c ] || gcc -O2 -o lk_client lk_client.c || exit 3

# ---- 启动服务端和客户端；客户端的命令从 fd 9 进，输出写到 out/client.out ----
ulimit -n 200000 2>/dev/null
: > $OUT/server.out; : > $OUT/client.out
$S ./lk_server $PORT > $OUT/server.out 2>&1 &
SPID=$!
sleep 1
rm -f $OUT/in.fifo; mkfifo $OUT/in.fifo
$C ./lk_client 10.0.2.2 $PORT < $OUT/in.fifo > $OUT/client.out 2>&1 &
CPID=$!
exec 9> $OUT/in.fifo

# ccmd <汇总里的名字前缀> <客户端命令...>：发一条命令，等到客户端打印 DONE，
# 把新增的输出写进日志，"KV 名字=数值" 的行加上前缀写进 summary
ccmd() {
  local pre=$1; shift
  local before dn i=0
  before=$(wc -l < $OUT/client.out)
  dn=$(grep -c '^DONE' $OUT/client.out)
  printf '$ (client) %s\n' "$*" >> "$LOG"
  echo "$*" >&9
  while [ "$(grep -c '^DONE' $OUT/client.out)" = "$dn" ]; do
    sleep 0.2; i=$((i+1))
    if [ $i -gt 900 ]; then note "等了 180 秒客户端还没做完，整套中止"; exit 4; fi
  done
  tail -n +$((before+1)) $OUT/client.out > $OUT/new.txt
  cat $OUT/new.txt >> "$LOG"
  grep '^KV ' $OUT/new.txt | sed "s/^KV /${pre}_/" >> "$SUM"
}

# chain_window <层前缀> <位置>：开 chain.bt（直接数链），在这个位置的连接上来回 400 趟，关掉，取数
chain_window() {
  local pre=$1 pos=$2
  : > $OUT/ch.out
  bpftrace chain.bt > $OUT/ch.out 2>&1 &
  BPID=$!
  local i
  for i in $(seq 1 100); do grep -q Attaching $OUT/ch.out && break; sleep 0.1; done
  sleep 2
  ccmd "$pre" pingpong "$pos" 400 "${pos}_ch"
  kill -INT "$BPID" 2>/dev/null; wait "$BPID" 2>/dev/null; BPID=""
  printf '$ bpftrace chain.bt  (位置 %s 的输出)\n' "$pos" >> "$LOG"
  cat $OUT/ch.out >> "$LOG"
  local side
  for side in srv cli; do
    grep "^CH side=$side " $OUT/ch.out | sed 's/[a-z]*=//g' | awk -v p="${pre}_${pos}_ch_${side}" '
      { n++; pos_sum+=$4; len_sum+=$5; if ($4>pm) pm=$4; if ($5>lm) lm=$5; if (n==1||$4<pn) pn=$4; if (n==1||$5<ln) ln=$5; slots[$3]=1 }
      END { ns=0; for (k in slots) ns++; if (n>0) {
        printf "%s_samples=%d\n%s_pos_avg=%.1f\n%s_pos_min=%d\n%s_pos_max=%d\n%s_len_min=%d\n%s_len_max=%d\n%s_distinct_slots=%d\n", p,n,p,pos_sum/n,p,pn,p,pm,p,ln,p,lm,p,ns } else printf "%s_samples=0\n", p }' >> "$SUM"
  done
}

# bt_window <层前缀> <位置>：开 bpftrace，在这个位置的连接上再来回 2000 趟，关掉，取数
bt_window() {
  local pre=$1 pos=$2
  : > $OUT/bt.out
  bpftrace lookup.bt > $OUT/bt.out 2>&1 &
  BPID=$!
  local i
  for i in $(seq 1 100); do grep -q Attaching $OUT/bt.out && break; sleep 0.1; done
  sleep 2
  ccmd "$pre" pingpong "$pos" 2000 "${pos}_bt"
  kill -INT "$BPID" 2>/dev/null; wait "$BPID" 2>/dev/null; BPID=""
  printf '$ bpftrace lookup.bt  (位置 %s 的输出)\n' "$pos" >> "$LOG"
  cat $OUT/bt.out >> "$LOG"
  local k
  for k in srv_avg srv_max srv_n srv_miss cli_avg cli_n; do
    sed -n "s/^@${k}: *//p" $OUT/bt.out | tail -1 | sed "s/^/${pre}_${pos}_bt_${k}=/" >> "$SUM"
  done
}

# ---- 步骤 env ----
begin env
note "记下机器和内核的基本情况；ehash 的格数看开机时的那一行"
cmd "dmesg | grep -i 'Hash tables configured'"
cmd "nproc"
cmd "grep -E 'MemTotal|MemAvailable' /proc/meminfo"
cmd "sysctl net.ipv4.tcp_child_ehash_entries net.ipv4.ip_early_demux"
cmd "$C sysctl net.ipv4.ip_local_port_range"
cmd "$S sysctl net.core.somaxconn net.ipv4.tcp_max_syn_backlog"
echo "kernel=$(uname -r)" >> "$SUM"
dmesg 2>/dev/null | sed -n 's/.*Hash tables configured (established \([0-9]*\).*/ehash_entries=\1/p' | tail -1 >> "$SUM"

# ---- 每一档：长到 N 条，量建连接花的时间，再在三个位置的连接上量来回时间 ----
for N in $LEVELS; do
  if [ $SECONDS -gt $TOTAL_LIMIT ]; then echo "超过整套时限，跳过 L$N" >> "$SUM"; continue; fi
  begin L$N
  note "把到服务端 $PORT 端口的连接数长到 $N 条。位置：old=最先建的那条，new=最后建的那条，mid=中间一条"
  note "预计：没改的内核里三个位置差不多；改过的内核里 old 最慢、new 最快（新插入的排在链头）"
  cmd "$S cat /proc/net/sockstat"
  ccmd "L$N" grow $N $GROW_LIMIT
  REACHED=$(grep '^KV grow_reached=' $OUT/client.out | tail -1 | cut -d= -f2)
  cmd "$S cat /proc/net/sockstat"
  cmd "grep -E 'MemAvailable' /proc/meminfo"
  note "不开 bpftrace，三个位置各来回 2000 趟，量往返时间"
  for pos in old mid new; do ccmd "L$N" pingpong $pos 2000 $pos; done
  note "开 bpftrace 直接数链：找到的记录在链上排第几、这一格的链有多长。old 和 new 各一次"
  chain_window "L$N" old
  chain_window "L$N" new
  note "开 bpftrace 量 __inet_lookup_established 每次的耗时：old 和 new 各一次"
  bt_window "L$N" old
  bt_window "L$N" new
  cat $OUT/server.out | tail -n 3 >> "$LOG"
  if [ "${REACHED:-0}" -lt "$N" ]; then
    echo "L${N}_note=没长到 $N 条(实际 ${REACHED:-0})，不再往上走" >> "$SUM"
    break
  fi
done

echo "total_seconds=$SECONDS" >> "$SUM"
echo "完成。汇总：$SUM"
