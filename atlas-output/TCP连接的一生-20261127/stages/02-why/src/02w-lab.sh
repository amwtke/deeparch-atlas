#!/bin/bash
# 《三个窗口》那份文档的实验。和 02-lab.sh 在同一台虚拟机、同一个目录里以 root 运行：
#   cd /lab/why && bash 02w-lab.sh          只跑其中几步：bash 02w-lab.sh W6
# 需要：send.py recv.py tcpxfer.py sswatch.py data.txt(没有会自动生成)。全程大约 1 分半钟。
# 每一步写一个日志 logs/Wx-*.log，格式和 02-lab.sh 相同；每一刻的窗口数值另存成 logs/Wx-*.csv。
set -u
cd /lab/why || exit 2
LOGDIR=/lab/why/logs; OUT=out
mkdir -p "$LOGDIR" "$OUT"
export LC_ALL=C
ONLY=" $* "
want() { [ "$ONLY" = "  " ] || [[ "$ONLY" == *" $1 "* ]]; }
note() { printf '# %s\n' "$*" >> "$LOG"; }
cmd()  { printf '$ %s\n' "$*" >> "$LOG"; eval "$*" >> "$LOG" 2>&1; }
begin() { LOG="$LOGDIR/$1.log"; : > "$LOG"; echo "== $1 $(date +%T)"; }
C="ip netns exec client"; S="ip netns exec server"; R="ip netns exec router"
net() {
  $R tc qdisc del dev eth-s root 2>/dev/null; $R tc qdisc del dev eth-c root 2>/dev/null
  cmd "$R tc qdisc add dev eth-s root netem $1"
  cmd "$R tc qdisc add dev eth-c root netem $2"
}
WIDE="delay 10ms"; NARROW="delay 10ms rate 1mbit limit 20"

# ---------- 三台机器重搭一遍(和 02-lab.sh 相同) ----------
pkill -f recv.py 2>/dev/null; pkill -f send.py 2>/dev/null; pkill -f tcpxfer.py 2>/dev/null; pkill -x tcpdump 2>/dev/null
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
sleep 3
[ -f data.txt ] || python3 mkdata.py data.txt

# 本篇的程序传一次，发送方把每一刻的三个窗口记到 $3。$1 = 接收方参数
ours() {
  printf '$ %s python3 recv.py %s out.txt &\n' "$S" "$1" >> "$LOG"
  $S python3 recv.py $1 out.txt > $OUT/recv.log 2>&1 & local rp=$!
  sleep 0.5
  cmd "$C python3 send.py --level 6 --tracefile $2 data.txt 10.0.2.2"
  wait $rp; cat $OUT/recv.log >> "$LOG"
  cmd "$R tc -s qdisc show dev eth-s | sed -n 2p"
  note "发送方记下来的每一刻的数，每隔一段取一行(栏目见第一行)"
  cmd "awk 'NR == 1 || NR % $3 == 0' $2 | head -12"
  cmd "python3 winsum.py $2"
}
# 内核的 TCP 传一次。$1 = 接收方参数，$2 = 记录文件，$3 = 抽样间隔
kern() {
  $C tcpdump -n -i eth0 tcp port 9000 > $OUT/tcp.txt 2>/dev/null & local tp=$!
  sleep 1
  printf '$ %s python3 tcpxfer.py listen %s out.txt &\n' "$S" "$1" >> "$LOG"
  $S python3 tcpxfer.py listen $1 out.txt > $OUT/recv.log 2>&1 & local rp=$!
  sleep 0.5
  printf '$ %s python3 sswatch.py %s 0.1 &     (每 0.1 秒用 ss 看一次这个连接)\n' "$C" "$2" >> "$LOG"
  $C python3 sswatch.py $2 0.1 & local wp=$!
  cmd "$C python3 tcpxfer.py send data.txt 10.0.2.2"
  wait $rp; cat $OUT/recv.log >> "$LOG"
  kill $wp; sleep 0.5; kill -INT $tp; wait $wp $tp 2>/dev/null
  cmd "cmp data.txt out.txt && echo 两个文件一样"
  cmd "$R tc -s qdisc show dev eth-s | sed -n 2p"
  note "ss 的记录，每隔一段取一行(snd_wnd 的单位是字节，cwnd 和 unacked 的单位是包)"
  cmd "awk 'NR == 1 || NR % $3 == 0' $2 | head -12"
  cmd "python3 winsum.py $2"
}

# ---------- W1 本篇的程序：路宽，接收方慢 ----------
if want W1; then
begin W1-ours-slow-receiver
note "路是宽的(只加 10 毫秒延迟)，接收方每秒只写 100 块"
net "$WIDE" "$WIDE"
ours "--level 6 --rate 100" $LOGDIR/W1-ours-slow-receiver.csv 100
fi

# ---------- W2 本篇的程序：路窄，接收方快 ----------
if want W2; then
begin W2-ours-narrow-path
note "路是窄的(每秒约 119 个包，最多排 20 个)，接收方写盘不限速"
net "$NARROW" "$WIDE"
ours "--level 6" $LOGDIR/W2-ours-narrow-path.csv 100
fi

# ---------- W3 内核的 TCP：路宽，接收方读得慢 ----------
if want W3; then
begin W3-tcp-slow-reader
note "换成内核的 TCP 传同一个文件。路宽；接收方的缓冲区固定成 65536 字节，程序每秒只读 100000 字节"
net "$WIDE" "$WIDE"
kern "--rcvbuf 65536 --rate 100000" $LOGDIR/W3-tcp-slow-reader.csv 8
note "握手时双方各报的倍数(wscale)"
cmd "grep -o 'Flags \[S.*' $OUT/tcp.txt | sed -E 's/TS val [0-9]+ ecr [0-9]+,//'"
note "win 0 一共出现了几次"
cmd "grep -c 'win 0,' $OUT/tcp.txt"
# 找这样连着的三行：对方报 0 → 发送方发一个不带数据的包 → 对方再回一次 0
N=$(awk '{a=b; b=c; c=$0} a ~ /win 0,/ && b ~ /> 10.0.2.2.9000: Flags \[\.\]/ && b ~ /length 0$/ && c ~ /win 0,/ {print NR-1; exit}' $OUT/tcp.txt)
note "对方报 0 之后发生了什么：抓包里第 $((N-2)) 到 $((N+4)) 行(去掉 options 那一段)"
cmd "sed -n '$((N-2)),$((N+4))p' $OUT/tcp.txt | sed -E 's/, options \[[^]]*\]//'"
note "发送方那个不带数据的包(对方报 0 之后，从 client 发出、length 0)一共有几个"
cmd "awk '/win 0,/{z=NR} z==NR-1 && /> 10.0.2.2.9000: Flags \[\.\]/ && /length 0\$/' $OUT/tcp.txt | wc -l"
cp $OUT/tcp.txt $LOGDIR/W3-tcpdump.txt
fi

# ---------- W4 内核的 TCP：路窄，接收方读得快 ----------
if want W4; then
begin W4-tcp-narrow-path
note "内核的 TCP，路窄(和 W2 同一条路)，接收方不限速"
net "$NARROW" "$WIDE"
kern "" $LOGDIR/W4-tcp-narrow-path.csv 8
note "发送方内核的重发计数"
cmd "$C nstat -az TcpRetransSegs | tail -1"
cp $OUT/tcp.txt $LOGDIR/W4-tcpdump.txt
fi

# ---------- W6 内核的 TCP：发送方的 write 会不会被卡住 ----------
# (W5 这个编号给了 02w-acks.sh：它不传数据，只从 W4 的抓包里挑几行)
if want W6; then
begin W6-tcp-write-blocks
note "路宽。两端的缓冲区都固定成 65536 字节。发送方一次 write 10000 字节，每过 1 秒报一次已经交给内核多少"
net "$WIDE" "$WIDE"
note "一、接收方不限速地读"
printf '$ %s python3 tcpxfer.py listen --rcvbuf 65536 out.txt &\n' "$S" >> "$LOG"
$S python3 tcpxfer.py listen --rcvbuf 65536 out.txt > $OUT/recv.log 2>&1 & rp=$!
sleep 0.5
cmd "$C python3 tcpxfer.py send --sndbuf 65536 --progress data.txt 10.0.2.2"
wait $rp; cat $OUT/recv.log >> "$LOG"
note "二、接收方每秒只读 100000 字节"
printf '$ %s python3 tcpxfer.py listen --rcvbuf 65536 --rate 100000 out.txt &\n' "$S" >> "$LOG"
$S python3 tcpxfer.py listen --rcvbuf 65536 --rate 100000 out.txt > $OUT/recv.log 2>&1 & rp=$!
sleep 0.5
cmd "$C python3 tcpxfer.py send --sndbuf 65536 --progress data.txt 10.0.2.2"
wait $rp; cat $OUT/recv.log >> "$LOG"
cmd "cmp data.txt out.txt && echo 两个文件一样"
fi

pkill -x tcpdump 2>/dev/null
for n in client router server; do ip netns del $n; done
echo "done"
