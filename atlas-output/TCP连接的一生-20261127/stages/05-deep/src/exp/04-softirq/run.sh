#!/bin/bash
# 04 softirq：收包软中断"一次最多 300 个包、2 毫秒"的上限。
#   mkdir -p /lab/deep/04 && cp * /lab/deep/04 && cd /lab/deep/04 && bash run.sh base   (或 mod)
# 需要：root、gcc、python3、iproute2、nftables、bpftrace；虚拟机至少 4 个 CPU。
# 环境变量：FLOOD_SECS 灌包秒数（默认 6，最多 10）；NRULES 服务端 nft 里的空规则条数（默认 60，用来让 CPU 2 处理每个包更慢）。
# BIGBUDGET=1：不改内核，只把 netdev_budget 和 netdev_budget_usecs 用 sysctl 调到很大（用来对照：只放开这两个数，够不够去掉上限）。结束时恢复。用法：BIGBUDGET=1 bash run.sh base-sysctl
# 注意：改过的内核在灌包期间，CPU 2 会一直待在收包软中断里；虚拟机自己的 ssh 若恰好走 CPU 2 上的中断，灌包期间会卡住，结束后恢复。
# 日志里三种行："$ " 开头 = 实际执行的命令；"# " 开头 = 脚本加的说明；其余 = 命令的原始输出。
set -u
cd /lab/deep/04 || exit 2
LABEL=${1:-base}
FLOOD_SECS=${FLOOD_SECS:-6}
NRULES=${NRULES:-60}
# $H run 不传环境变量，所以标签里带关键字也能切换：*nobt* 不开 bpftrace（避免它拖慢 CPU 2，量 ticker 时用）；
# *s2* 灌 2 秒；*s4* 灌 4 秒；*sysctl* 等于 BIGBUDGET=1；*r300* 等于 NRULES=300
case "$LABEL" in *nobt*) NOBT=1;; esac
case "$LABEL" in *s2*) FLOOD_SECS=2;; *s4*) FLOOD_SECS=4;; esac
case "$LABEL" in *sysctl*) BIGBUDGET=1;; esac
case "$LABEL" in *r300*) NRULES=300;; esac
NOBT=${NOBT:-0}
[ "$FLOOD_SECS" -gt 10 ] && FLOOD_SECS=10
LOGDIR=/lab/deep/04/logs; mkdir -p "$LOGDIR"
export LC_ALL=C
TARGET=2                      # 收包的 CPU
FLOOD_CPUS="0 1 3"            # 灌包进程钉在这三个 CPU 上
SUMMARY="$LOGDIR/$LABEL-summary.txt"; : > "$SUMMARY"
note() { printf '# %s\n' "$*" >> "$LOG"; }
cmd()  { printf '$ %s\n' "$*" >> "$LOG"; eval "$*" >> "$LOG" 2>&1; }
begin() { LOG="$LOGDIR/$LABEL-$1.log"; : > "$LOG"; echo "== $1 $(date +%T)"; printf '$ uname -r\n%s\n' "$(uname -r)" >> "$LOG"; }
kv() { echo "$1=$2" >> "$SUMMARY"; echo "$1=$2" >> "$LOG"; }
C="ip netns exec client"; S="ip netns exec server"; R="ip netns exec router"

[ "$(nproc)" -ge 4 ] || { echo "need >= 4 CPUs"; exit 2; }

SINKPID=""
OLD_BUDGET=$(sysctl -n net.core.netdev_budget); OLD_USECS=$(sysctl -n net.core.netdev_budget_usecs)
cleanup() {
  sysctl -q -w net.core.netdev_budget="$OLD_BUDGET" net.core.netdev_budget_usecs="$OLD_USECS" 2>/dev/null
  pkill -x flood 2>/dev/null; pkill -x ticker 2>/dev/null; pkill -x bpftrace 2>/dev/null
  [ -n "$SINKPID" ] && kill "$SINKPID" 2>/dev/null
  $S sh -c 'echo 0 > /sys/class/net/eth0/queues/rx-0/rps_cpus' 2>/dev/null
  for n in client server; do ip netns exec $n ss -K -t > /dev/null 2>&1; done
  for n in client router server; do ip netns del $n 2>/dev/null; done
}
trap cleanup EXIT

# ---- 编译 ----
mkdir -p bin
gcc -O2 -Wall -o bin/flood flood.c || exit 1
gcc -O2 -Wall -o bin/ticker ticker.c || exit 1

# ---- 三台机器：client - router - server，不加延迟、不限速 ----
setup() {
  pkill -x flood 2>/dev/null; pkill -x ticker 2>/dev/null; pkill -x bpftrace 2>/dev/null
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
  $C ping -c 1 -q 10.0.2.2 > /dev/null
  # 服务端：入口加 NRULES 条永远不命中的计数规则，让每个包多花一点时间
  {
    echo "table ip lab {"; echo " chain in { type filter hook input priority 0; policy accept;"
    for i in $(seq 1 "$NRULES"); do echo "  ip saddr 192.0.2.$((i % 250 + 1)) counter"; done
    echo " }"; echo "}"
  } > out.nft
  $S nft -f out.nft
  # RPS：服务端网卡收到的包，都指到 CPU 2（位图 0x4）
  $S sh -c "printf '%x\n' $((1 << TARGET)) > /sys/class/net/eth0/queues/rx-0/rps_cpus"
}

softnet_cpu() {   # 输出：processed dropped time_squeeze received_rps（十进制），取 CPU $1 那一行
  local f
  while read -r -a f; do
    if [ $((16#${f[12]})) -eq "$1" ]; then
      echo "$((16#${f[0]})) $((16#${f[1]})) $((16#${f[2]})) $((16#${f[9]}))"; return
    fi
  done < /proc/net/softnet_stat
}
netrx_cpu()  { awk -v c="$1" '/NET_RX:/ {print $(2+c)}' /proc/softirqs; }
kd_ticks()   { local p; p=$(pgrep -x "ksoftirqd/$1" | head -1); if [ -n "$p" ]; then awk '{print $14+$15}' /proc/$p/stat; else echo 0; fi; }
stat_cpu()   { awk -v c="cpu$1" '$1==c {t=0; for(i=2;i<=9;i++) t+=$i; print $8, t}' /proc/stat; }   # softirq 和总计（单位：1/100 秒）
udp_in()     { $S nstat -az UdpInDatagrams UdpRcvbufErrors 2>/dev/null | awk '/Udp/ {s+=$2} END {print s+0}'; }

echo "== setup $(date +%T)"
setup
if [ "${BIGBUDGET:-0}" = 1 ]; then sysctl -q -w net.core.netdev_budget=1000000 net.core.netdev_budget_usecs=1000000; fi

# ---------------------------------------------------------------
begin env
note "和收包软中断有关的几个数。预计：netdev_budget=300，netdev_budget_usecs=2000，dev_weight=64，netdev_max_backlog=1000"
cmd "cat /proc/cmdline"
cmd "sysctl net.core.netdev_budget net.core.netdev_budget_usecs net.core.dev_weight net.core.netdev_max_backlog"
cmd "nproc"
cmd "$S cat /sys/class/net/eth0/queues/rx-0/rps_cpus"
note "veth 在没有 XDP 程序、没开 GRO 时走 netif_rx，进的是每个 CPU 一个的 backlog 队列(process_backlog)；下面看 GRO 有没有开"
cmd "$S ethtool -k eth0 2>/dev/null | grep -i generic-receive || true"
cmd "cat /proc/net/softnet_stat"

# ---------------------------------------------------------------
begin idle
note "对照：不灌包，CPU $TARGET 上的程序每 1 毫秒醒一次，量晚醒了多久（3 秒）"
printf '$ ./bin/ticker %s 3 1000 idle\n' "$TARGET" >> "$LOG"
./bin/ticker $TARGET 3 1000 idle | tee -a "$LOG" >> "$SUMMARY"

# ---------------------------------------------------------------
begin flood
note "灌包：三个进程钉在 CPU $FLOOD_CPUS，在 client 里往 server 的 UDP 9000 端口连续发 18 字节的小包，各发 $FLOOD_SECS 秒。"
note "server 一侧的 eth0 用 RPS 把所有包指到 CPU $TARGET。同时 CPU $TARGET 上的 ticker 每 1 毫秒醒一次，量晚醒了多久。"
note "NRULES=$NRULES FLOOD_SECS=$FLOOD_SECS"
$S python3 sink.py 9000 $((FLOOD_SECS + 20)) &
SINKPID=$!
sleep 1

# 灌包前的读数
read -r P0 D0 Q0 R0 < <(softnet_cpu $TARGET)
NR0=$(netrx_cpu $TARGET); KD0=$(kd_ticks $TARGET); read -r SI0 TT0 < <(stat_cpu $TARGET); U0=$(udp_in)

# 内核跟踪：CPU $TARGET 上每次收包软中断的时长
BTPID=""
if [ "$NOBT" != 1 ]; then
timeout -s INT $((FLOOD_SECS + 12)) bpftrace napi.bt > "$LOGDIR/$LABEL-napi.raw" 2>&1 &
BTPID=$!
for _ in $(seq 1 40); do grep -q Attached "$LOGDIR/$LABEL-napi.raw" 2>/dev/null && break; sleep 0.5; done
sleep 1
else echo "(NOBT=1：没开 bpftrace)" > "$LOGDIR/$LABEL-napi.raw"; fi

./bin/ticker $TARGET $((FLOOD_SECS + 3)) 1000 flood > "$LOGDIR/$LABEL-ticker.raw" &
TKPID=$!
sleep 1
FP=()
for c in $FLOOD_CPUS; do
  printf '$ ip netns exec client ./bin/flood 10.0.2.2 9000 18 %s %s\n' "$FLOOD_SECS" "$c" >> "$LOG"
  $C ./bin/flood 10.0.2.2 9000 18 "$FLOOD_SECS" "$c" > "$LOGDIR/$LABEL-flood$c.raw" &
  FP+=($!)
done
for p in "${FP[@]}"; do wait "$p"; done
wait $TKPID
[ -n "$BTPID" ] && { kill -INT $BTPID 2>/dev/null; wait $BTPID 2>/dev/null; }
sleep 1

# 灌包后的读数
read -r P1 D1 Q1 R1 < <(softnet_cpu $TARGET)
NR1=$(netrx_cpu $TARGET); KD1=$(kd_ticks $TARGET); read -r SI1 TT1 < <(stat_cpu $TARGET); U1=$(udp_in)

note "三个灌包进程各自的输出"
for c in $FLOOD_CPUS; do printf 'flood@cpu%s: ' "$c" >> "$LOG"; cat "$LOGDIR/$LABEL-flood$c.raw" >> "$LOG"; done
note "ticker 的输出"
cat "$LOGDIR/$LABEL-ticker.raw" >> "$LOG"
note "bpftrace 的输出"
cat "$LOGDIR/$LABEL-napi.raw" >> "$LOG"
note "softnet_stat 全部行(灌包后)：第 1 列 processed，第 2 列 dropped，第 3 列 time_squeeze，第 10 列 received_rps，第 13 列 CPU 编号"
cmd "cat /proc/net/softnet_stat"
cmd "$S nstat -az UdpInDatagrams UdpRcvbufErrors UdpNoPorts"
cmd "grep -E 'NET_RX|NET_TX' /proc/softirqs"
cmd "ps -eo pid,psr,stat,time,comm | grep ksoftirqd"
cmd "dmesg | tail -n 30 | grep -iE 'rcu|stall|lockup|hung' || echo '(dmesg 里没有 rcu / stall / lockup / hung)'"

SENT=0
for c in $FLOOD_CPUS; do s=$(sed -n 's/.*sent=\([0-9]*\).*/\1/p' "$LOGDIR/$LABEL-flood$c.raw"); SENT=$((SENT + ${s:-0})); done
kv flood_sent_total "$SENT"
kv flood_sent_pps "$((SENT / FLOOD_SECS))"
cat "$LOGDIR/$LABEL-ticker.raw" >> "$SUMMARY"
kv cpu${TARGET}_processed_delta "$((P1 - P0))"
kv cpu${TARGET}_dropped_delta "$((D1 - D0))"
kv cpu${TARGET}_time_squeeze_delta "$((Q1 - Q0))"
kv cpu${TARGET}_received_rps_delta "$((R1 - R0))"
kv cpu${TARGET}_net_rx_softirq_delta "$((NR1 - NR0))"
kv cpu${TARGET}_ksoftirqd_ticks_delta "$((KD1 - KD0))"
kv cpu${TARGET}_softirq_pct "$(( (SI1 - SI0) * 100 / (TT1 - TT0) ))"
kv udp_reached_socket_layer "$((U1 - U0))"
for k in max_us runs total_us; do
  v=$(sed -n "s/^@${k}: \([0-9]*\).*/\1/p" "$LOGDIR/$LABEL-napi.raw" | head -1)
  kv net_rx_${k} "${v:-na}"
done
echo "== done $(date +%T), summary: $SUMMARY"
