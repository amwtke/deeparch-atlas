#!/bin/bash
# 第十二个零件(tso)：发送时把多个包的数据攒成一个大容器，到最后一步才拆。
# 在虚拟机里以 root 运行：
#   mkdir -p /lab/deep/12 && cp run.sh xfer.py /lab/deep/12 && cd /lab/deep/12 && bash run.sh base|mod
# 标签只用来给日志起名；两种内核跑完全相同的步骤。
# 三种设置各跑一遍(每种设置里重搭一次网络)：
#   default  网卡的 tso / gso 保持默认(开)
#   off      client / router / server 四个网卡口的 tso gso gro 全关(和第三篇 H13 一样)
# 每种设置：先跑 2 遍"计时"(量用时、CPU)，再跑 1 遍"计数"(开 bpftrace 数函数被调了几次)，
#           再跑 1 遍"抓包"(量线上每个包多大、ss 里的 mss / minrtt / pacing_rate)。
# 时间上限：计时每遍最多 30 秒，计数、抓包每遍最多 40 秒；整套最坏约 8 分钟。
set -u
cd "$(dirname "$0")" || exit 2
L=${1:?用法: bash run.sh base|mod}
LOGDIR=logs; OUT=out
mkdir -p "$LOGDIR" "$OUT"
export LC_ALL=C
SIZE_MB=16384         # 计时：最多传 16 GiB（2 GiB 在没改的内核上只要 0.13 秒，全机 CPU 计数 1/100 秒太粗）
TRACE_MB=512          # 计数：最多传 512 MiB
DUMP_MB=1024          # 抓包：最多传 1 GiB
SUM="$LOGDIR/$L-summary.txt"; : > "$SUM"
C="ip netns exec client"; S="ip netns exec server"; R="ip netns exec router"
TF=/sys/kernel/tracing/available_filter_functions

note()  { printf '# %s\n' "$*" >> "$LOG"; }
cmd()   { printf '$ %s\n' "$*" >> "$LOG"; eval "$*" >> "$LOG" 2>&1; }
begin() { LOG="$LOGDIR/$L-$1.log"; : > "$LOG"; echo "== $L $1 $(date +%T)"; printf '$ uname -r\n%s\n' "$(uname -r)" >> "$LOG"; }
# runlog "命令" 输出文件：记命令，执行，输出写进文件同时追加进日志
runlog() { printf '$ %s\n' "$1" >> "$LOG"; eval "$1" > "$2" 2>&1; cat "$2" >> "$LOG"; }
# sumfile 前缀 文件：把文件里的 key=value 行加上前缀写进 summary
sumfile() { grep -E '^[A-Za-z_]+=' "$2" | sed "s/^/$1./" >> "$SUM"; }
sumkv() { echo "$1=$2" >> "$SUM"; }
have() { grep -q "^$1\( \|\$\)" "$TF" 2>/dev/null; }
cpu_busy() { awk '/^cpu /{print $2+$3+$4+$7+$8}' /proc/stat; }   # user+nice+system+irq+softirq，单位 1/100 秒
cpu_sirq() { awk '/^cpu /{print $8}' /proc/stat; }
cnt() { ip netns exec $1 cat /sys/class/net/$2/statistics/$3 2>/dev/null; }     # 在命名空间 $1 里读网卡计数

cleanup() {
  pkill -x tcpdump 2>/dev/null; pkill -x bpftrace 2>/dev/null
  pkill -f '^python3 xfer.py' 2>/dev/null
  for n in client server; do ip netns exec $n ss -K -t > /dev/null 2>&1; done
  for n in client router server; do ip netns del $n 2>/dev/null; done
}
trap cleanup EXIT

# 搭网：和第三篇 03-lab.sh 的 setup 一样，但不加延迟。$1 = default 或 off
setup() {
  local MODE=$1   # 下面的 set -- 会改掉 $1，所以先存起来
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
  if [ "$MODE" = off ]; then
    for h in "client eth0" "server eth0" "router eth-c" "router eth-s"; do
      set -- $h; cmd "ip netns exec $1 ethtool -K $2 tso off gso off gro off"
    done
  fi
  sleep 1
  $C ping -c 1 -q 10.0.2.2 > /dev/null
}

feat() {
  cmd "$C ethtool -k eth0 | grep -E '^(tcp-segmentation-offload|generic-segmentation-offload|generic-receive-offload|rx-gro-list|large-receive-offload):'"
  cmd "$R ethtool -k eth-c | grep -E '^(tcp-segmentation-offload|generic-segmentation-offload|generic-receive-offload):'"
  cmd "$R ethtool -k eth-s | grep -E '^(tcp-segmentation-offload|generic-segmentation-offload|generic-receive-offload):'"
  cmd "$S ethtool -k eth0 | grep -E '^(tcp-segmentation-offload|generic-segmentation-offload|generic-receive-offload):'"
}

# 计时一遍：$1 = 设置名 $2 = 第几遍。server 钉在 CPU1，client 钉在 CPU0。
# 不加延迟时，对方的软中断处理是在发送方的系统调用里跑完的，所以大部分 CPU 时间记在 client 的内核态里。
timed() {
  local tag=$1.r$2
  $S taskset -c 1 timeout 100 python3 xfer.py listen 9000 > $OUT/$tag.srv 2>&1 & local RP=$!
  sleep 0.5
  local b0 s0 b1 s1
  b0=$(cpu_busy); s0=$(cpu_sirq)
  note "第 $2 遍：client 最多传 $SIZE_MB MiB，最多 30 秒"
  runlog "$C taskset -c 0 timeout 100 python3 xfer.py send 10.0.2.2 9000 $SIZE_MB 30" $OUT/$tag.snd
  b1=$(cpu_busy); s1=$(cpu_sirq)
  wait $RP 2>/dev/null
  printf '$ (server 一侧的输出)\n' >> "$LOG"; cat $OUT/$tag.srv >> "$LOG"
  sumfile $tag.snd $OUT/$tag.snd
  sumfile $tag.srv $OUT/$tag.srv
  local bytes secs
  bytes=$(grep '^bytes=' $OUT/$tag.snd | cut -d= -f2); secs=$(grep '^secs=' $OUT/$tag.snd | cut -d= -f2)
  sumkv $tag.cpu_busy_total_cs $((b1 - b0))
  sumkv $tag.cpu_softirq_cs $((s1 - s0))
  if [ -n "${bytes:-}" ] && [ -n "${secs:-}" ] && [ "$bytes" -gt 0 ]; then
    sumkv $tag.mbit_per_s "$(awk -v b=$bytes -v t=$secs 'BEGIN{printf "%.0f", b*8/t/1e6}')"
    sumkv $tag.cpu_ms_per_GiB "$(awk -v b=$bytes -v c=$((b1 - b0)) 'BEGIN{printf "%.0f", c*10/(b/1073741824)}')"
  fi
  note "$tag：全机 CPU 忙了 $((b1 - b0)) 个 1/100 秒，其中软中断 $((s1 - s0))"
}

# 计数一遍：bpftrace 数函数被调了几次；同时读几个网卡口的包计数
traced() {
  local tag=$1.trace
  local prog='fentry:tcp_v4_rcv { @tcp_v4_rcv = count(); }
fentry:tcp_rcv_established /args->sk->__sk_common.skc_num == 9000/ { @server_data_rcv = count(); @server_data_bytes = sum(args->skb->len); }
fentry:tcp_rcv_established /bswap(args->sk->__sk_common.skc_dport) == 9000/ { @client_ack_rcv = count(); }
fentry:__tcp_transmit_skb /bswap(args->sk->__sk_common.skc_dport) == 9000/ { @client_xmit = count(); @client_xmit_bytes = sum(args->skb->len); if (@in[tid]) { @cur[tid] = @cur[tid] + 1; } }
fentry:tcp_write_xmit /bswap(args->sk->__sk_common.skc_dport) == 9000/ { @write_xmit = count(); @in[tid] = 1; @cur[tid] = 0; }
fexit:tcp_write_xmit /@in[tid]/ { @trip_stats = stats(@cur[tid]); @trip_hist = hist(@cur[tid]); delete(@in[tid]); delete(@cur[tid]); }
fexit:tcp_tso_segs /bswap(args->sk->__sk_common.skc_dport) == 9000/ { @tso_segs_hist = hist(retval); @tso_segs_stats = stats(retval); }'
  have skb_split && prog="$prog
fentry:skb_split { @skb_split = count(); }"
  have tso_fragment && prog="$prog
fentry:tso_fragment { @tso_fragment = count(); }"
  have tcp_gso_segment && prog="$prog
fentry:tcp_gso_segment { @tcp_gso_segment = count(); }"
  have tcp_ack && prog="$prog
fentry:tcp_ack { @tcp_ack = count(); }"
  cmd "for f in tso_fragment tcp_write_xmit tcp_tso_segs skb_split; do echo \"== \$f\"; bpftrace -l \"kprobe:\$f\"; done"
  note "bpftrace 程序："; printf '%s\n' "$prog" | sed 's/^/# /' >> "$LOG"
  note "symbols: skb_split=$(have skb_split && echo yes || echo no) tso_fragment=$(have tso_fragment && echo yes || echo no) tcp_gso_segment=$(have tcp_gso_segment && echo yes || echo no) tcp_ack=$(have tcp_ack && echo yes || echo no)"
  $S taskset -c 1 timeout 100 python3 xfer.py listen 9000 > $OUT/$tag.srv 2>&1 & local RP=$!
  timeout 90 bpftrace -e "$prog" > $OUT/$tag.bt 2>&1 & local BT=$!
  sleep 4
  local ccp scp
  ccp=$(cnt client eth0 tx_packets); scp=$(cnt server eth0 rx_packets)
  note "client eth0 tx_packets 起点 $ccp；server eth0 rx_packets 起点 $scp"
  local ctx1 srx1 crx0 crx1
  crx0=$(cnt client eth0 rx_packets)
  runlog "$C taskset -c 0 timeout 100 python3 xfer.py send 10.0.2.2 9000 $TRACE_MB 40" $OUT/$tag.snd
  wait $RP 2>/dev/null
  ctx1=$(cnt client eth0 tx_packets); srx1=$(cnt server eth0 rx_packets); crx1=$(cnt client eth0 rx_packets)
  sleep 0.5
  pkill -INT -x bpftrace 2>/dev/null; wait $BT 2>/dev/null
  printf '$ (bpftrace 的输出，去掉 Attaching 行)\n' >> "$LOG"; grep -v '^Attaching' $OUT/$tag.bt | grep -v '^$' >> "$LOG"
  sumfile $tag.snd $OUT/$tag.snd
  grep -E '^@(trip_stats|tso_segs_stats): ' $OUT/$tag.bt | sed -E 's/^@([a-z_]+): \{ \.count = ([0-9]+), \.average = ([0-9.]+), \.total = ([0-9]+) \}/\1_count=\2\n\1_avg=\3\n\1_total=\4/' | sed "s/^/$tag./" >> "$SUM"
  sumkv $tag.client_eth0_tx_packets $((ctx1 - ccp))
  sumkv $tag.server_eth0_rx_packets $((srx1 - scp))
  sumkv $tag.client_eth0_rx_packets $((crx1 - crx0))
  # bpftrace 的 map 打印成 "@name: 数"
  grep -E '^@[a-z0-9_]+: [0-9]+' $OUT/$tag.bt | sed -E 's/^@([a-z0-9_]+): ([0-9]+).*/\1=\2/' | sed "s/^/$tag./" >> "$SUM"
  local bytes calls
  bytes=$(grep '^bytes=' $OUT/$tag.snd | cut -d= -f2)
  for k in server_data_rcv client_xmit client_ack_rcv; do
    calls=$(grep "^@$k: " $OUT/$tag.bt | sed -E 's/^@[a-z_]+: ([0-9]+).*/\1/')
    if [ -n "${calls:-}" ] && [ "$calls" -gt 0 ] && [ -n "${bytes:-}" ]; then
      sumkv $tag.avg_bytes_per_${k} "$(awk -v b=$bytes -v n=$calls 'BEGIN{printf "%.0f", b/n}')"
    fi
  done
}

# 抓包一遍：client 网卡上抓 3000 个带数据的包，取后 1000 个看大小；同时每 0.1 秒用 ss 记一次 mss / minrtt / pacing_rate
dumped() {
  local tag=$1.dump
  $S taskset -c 1 timeout 100 python3 xfer.py listen 9000 > $OUT/$tag.srv 2>&1 & local RP=$!
  $C timeout 60 tcpdump -l -n -i eth0 -c 3000 'tcp dst port 9000 and greater 100' > $OUT/$tag.dump 2> $OUT/$tag.dump.err & local DP=$!
  sleep 1.5
  $C taskset -c 0 timeout 100 python3 xfer.py send 10.0.2.2 9000 $DUMP_MB 40 > $OUT/$tag.snd 2>&1 & local SP=$!
  : > $OUT/$tag.ss
  while kill -0 $SP 2>/dev/null; do
    $C ss -tin dst 10.0.2.2:9000 > $OUT/$tag.ss.tmp 2>/dev/null
    [ "$(wc -l < $OUT/$tag.ss.tmp)" -ge 3 ] && cp $OUT/$tag.ss.tmp $OUT/$tag.ss
    sleep 0.1
  done
  wait $SP $RP 2>/dev/null; kill $DP 2>/dev/null; wait $DP 2>/dev/null
  note "抓到的包，一共几行、最后 1000 行里最大的一个多少字节、平均多少字节、一共几种大小"
  printf '$ tail -n 1000 | grep -o "length [0-9]*" | ...\n' >> "$LOG"
  tail -n 1000 $OUT/$tag.dump | grep -o 'length [0-9]*' | awk '{n++; s+=$2; if($2>m)m=$2; c[$2]++} END{k=0; for(x in c)k++; printf "pkts=%d\nmax_len=%d\navg_len=%.0f\nkinds=%d\n", n, m, s/(n?n:1), k}' > $OUT/$tag.stat
  cat $OUT/$tag.stat >> "$LOG"; sumfile $tag $OUT/$tag.stat
  printf '$ (抓包前 3 行和最后 3 行)\n' >> "$LOG"; { head -3 $OUT/$tag.dump; tail -3 $OUT/$tag.dump; } >> "$LOG"
  printf '$ (最后一次 ss -tin，传输还在进行时)\n' >> "$LOG"; cat $OUT/$tag.ss >> "$LOG"
  local mt pr cw
  mt=$(grep -o 'minrtt:[0-9.]*' $OUT/$tag.ss | head -1 | cut -d: -f2)
  pr=$(grep -o 'pacing_rate [0-9.]*[A-Za-z]*' $OUT/$tag.ss | head -1 | cut -d' ' -f2)
  cw=$(grep -o ' cwnd:[0-9]*' $OUT/$tag.ss | head -1 | cut -d: -f2)
  [ -n "$mt" ] && sumkv $tag.ss_minrtt_ms "$mt"
  [ -n "$pr" ] && sumkv $tag.ss_pacing_rate "$pr"
  [ -n "$cw" ] && sumkv $tag.ss_cwnd "$cw"
}

for CFG in default off; do
  begin $CFG
  setup $CFG
  note "设置 $CFG：client 网卡的三个开关现在是"
  feat
  cmd "sysctl net.ipv4.tcp_min_tso_segs net.ipv4.tcp_tso_rtt_log net.ipv4.tcp_tso_win_divisor net.ipv4.tcp_limit_output_bytes"
  cmd "$C ip -d link show eth0 | grep -o 'gso_max_size [0-9]*\|gso_max_segs [0-9]*\|gso_ipv4_max_size [0-9]*' | tr '\\n' ' '"
  timed $CFG 1
  timed $CFG 2
  timed $CFG 3
  traced $CFG
  dumped $CFG
  # 收尾：销毁没人管的连接
  for n in client server; do ip netns exec $n ss -K -t > /dev/null 2>&1; done
done
echo "== 完成，汇总在 $SUM"
