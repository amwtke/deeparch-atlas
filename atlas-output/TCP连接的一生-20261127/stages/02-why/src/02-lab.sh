#!/bin/bash
# 第二篇的全部实验。在跑过第一篇实验的同一台 Linux 虚拟机里以 root 运行：
#   mkdir -p /lab/why && cp send.py recv.py mkdata.py stale.py rawpeek.py 02-lab.sh /lab/why && cd /lab/why && bash 02-lab.sh
# 需要：python3、iproute2(ip / tc / nstat)、nftables、tcpdump、bc。全程大约 15 分钟。
# 每一步写一个日志 logs/Ex-*.log。日志里三种行：
#   "$ " 开头 = 实际执行的命令；"# " 开头 = 脚本加的说明；其余 = 命令的原始输出。
# 只跑其中几步：bash 02-lab.sh E3 E5
set -u
cd /lab/why || exit 2
LOGDIR=/lab/why/logs; OUT=out
mkdir -p "$LOGDIR" "$OUT"
export LC_ALL=C NSTAT_HISTORY=/lab/why/$OUT/nstat.hist
ONLY=" $* "
want() { [ "$ONLY" = "  " ] || [[ "$ONLY" == *" $1 "* ]]; }

note() { printf '# %s\n' "$*" >> "$LOG"; }
cmd()  { printf '$ %s\n' "$*" >> "$LOG"; eval "$*" >> "$LOG" 2>&1; }
begin() { LOG="$LOGDIR/$1.log"; : > "$LOG"; echo "== $1 $(date +%T)"; }
now()  { cmd "date +%H:%M:%S.%N"; }
C="ip netns exec client"; S="ip netns exec server"; R="ip netns exec router"

# 设置两个方向的链路条件(在 router 的两块网卡上各挂一个 netem)。
#   $1 = client → server 方向的参数，$2 = server → client 方向的参数；空 = 这个方向不动
net() {
  $R tc qdisc del dev eth-s root 2>/dev/null; $R tc qdisc del dev eth-c root 2>/dev/null
  [ -n "${1:-}" ] && cmd "$R tc qdisc add dev eth-s root netem $1"
  [ -n "${2:-}" ] && cmd "$R tc qdisc add dev eth-c root netem $2"
  [ -z "${1:-}${2:-}" ] && note "(链路恢复原样：不丢包，不加延迟，不限速)"
  return 0
}
# 传一次文件。$1 = 接收方的参数，$2 = 发送方的参数，$3 = 可选的前缀(比如 "timeout 60")
# 接收方在后台，它打印的那一行等它退出后再贴进日志。
xfer() {
  local pre="${3:+$3 }"
  printf '$ %s%s python3 recv.py %s out.txt &\n' "$pre" "$S" "$1" >> "$LOG"
  $pre $S python3 recv.py $1 out.txt > $OUT/recv.log 2>&1 &
  local rp=$!
  sleep 0.5
  cmd "$pre$C python3 send.py $2 data.txt 10.0.2.2"
  wait $rp
  cat $OUT/recv.log >> "$LOG"
}
same() { cmd "cmp data.txt out.txt && echo 两个文件一样"; }
# 两个程序同时传。$1 = 两个接收方共用的参数，$2 = 甲的发送参数，$3 = 乙的发送参数
xfer2() {
  printf '$ %s python3 recv.py %s --port 9000 --name 甲的接收方 out-a.txt &\n' "$S" "$1" >> "$LOG"
  printf '$ %s python3 recv.py %s --port 9001 --name 乙的接收方 out-b.txt &\n' "$S" "$1" >> "$LOG"
  $S python3 recv.py $1 --port 9000 --name 甲的接收方 out-a.txt > $OUT/ra.log 2>&1 & local r1=$!
  $S python3 recv.py $1 --port 9001 --name 乙的接收方 out-b.txt > $OUT/rb.log 2>&1 & local r2=$!
  sleep 0.5
  printf '$ %s python3 send.py %s --sport 5000 --port 9000 --name 甲 data.txt 10.0.2.2 &\n' "$C" "$2" >> "$LOG"
  printf '$ %s python3 send.py %s --sport 5001 --port 9001 --name 乙 data.txt 10.0.2.2 &\n' "$C" "$3" >> "$LOG"
  $C python3 send.py $2 --sport 5000 --port 9000 --name 甲 data.txt 10.0.2.2 > $OUT/sa.log 2>&1 & local s1=$!
  $C python3 send.py $3 --sport 5001 --port 9001 --name 乙 data.txt 10.0.2.2 > $OUT/sb.log 2>&1 & local s2=$!
  wait $s1 $s2 $r1 $r2
  cat $OUT/sa.log $OUT/sb.log $OUT/ra.log $OUT/rb.log >> "$LOG"
  cmd "cmp data.txt out-a.txt && cmp data.txt out-b.txt && echo 两份都和原文件一样"
}

# ---------- 清理，然后把第一篇的三台机器原样重搭一遍(不记日志) ----------
pkill -f recv.py 2>/dev/null; pkill -f send.py 2>/dev/null; pkill -x tcpdump 2>/dev/null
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
head -c 100000 data.txt > data100.txt

# ---------- E0 起点：只用 UDP，什么都不加 ----------
if want E0; then
begin E0-base
cmd "uname -sr"
cmd "python3 --version"
note "三台机器和第一篇相同：client 10.0.1.2 —— router —— server 10.0.2.2"
cmd "$C ping -c 2 -q 10.0.2.2 | tail -1"
note "要传的文件：1000 行，每行正好 1000 字节，行首 4 位是行号"
cmd "python3 mkdata.py data.txt"
cmd "wc -lc data.txt"
cmd "cut -c1-24 data.txt | head -3"
note "第 0 版：文件切成 1000 字节一块，一块一个 UDP 包，直接发"
xfer "--level 0" "--level 0"
cmd "wc -lc out.txt"
same
fi

# ---------- E1 丢包 ----------
if want E1; then
begin E1-loss
note "让 router 把发往 server 的包随机丢掉 5%"
net "loss 5% seed 7"
note "还是第 0 版"
xfer "--level 0" "--level 0"
cmd "wc -lc out.txt"
note "收到的文件里，前 12 行的行号"
cmd "cut -c1-4 out.txt | head -12 | tr '\n' ' '; echo"
same
note "第 1 版：每个包带编号，发一个等一个确认，0.2 秒等不到就重发"
xfer "--level 1" "--level 1"
cmd "wc -lc out.txt"
same
fi

# ---------- E2 重复和乱序 ----------
if want E2; then
begin E2-dup-reorder
note "两个方向都丢 5%：这回确认包也会丢"
net "loss 5% seed 7" "loss 5% seed 8"
note "还是第 1 版(发送方、接收方都是)"
xfer "--level 1" "--level 1"
cmd "wc -lc out.txt"
note "文件里连着出现两次的行号有多少个，前 8 个是哪些"
cmd "cut -c1-4 out.txt | uniq -d | wc -l"
cmd "cut -c1-4 out.txt | uniq -d | head -8 | tr '\n' ' '; echo"
note "接收方换成第 2 版：只按编号顺序写，重复的丢掉。发送方不变"
xfer "--level 2" "--level 1"
same
note "换一种链路：不丢包，但每个方向加 10 毫秒延迟(来回 20 毫秒)"
net "delay 10ms" "delay 10ms"
cmd "$C ping -c 2 -q 10.0.2.2 | tail -1"
note "发送方还是第 1 版：一次只发一个"
xfer "--level 2" "--level 1"
note "发送方换成第 2 版：允许 32 个包同时在路上"
xfer "--level 2" "--level 2"
same
note "再换一种链路：去 server 方向每个包的延迟在 2 到 18 毫秒之间随机，后发的可能先到"
net "delay 10ms 8ms seed 3" "delay 10ms"
note "发送方第 2 版(一次多发)，接收方退回第 1 版(收到就写)"
xfer "--level 1" "--level 2"
note "收到的文件里，前 16 行的行号"
cmd "cut -c1-4 out.txt | head -16 | tr '\n' ' '; echo"
same
note "接收方用第 2 版"
xfer "--level 2" "--level 2"
same
fi

# ---------- E3 等多久重发 ----------
if want E3; then
begin E3-timeout
note "远的链路：每个方向 150 毫秒延迟(来回 0.3 秒)，不丢包。只传 100 块"
net "delay 150ms" "delay 150ms"
note "第 1 版，等 0.2 秒就重发"
printf '$ %s python3 recv.py --level 2 out.txt &\n' "$S" >> "$LOG"
$S python3 recv.py --level 2 out.txt > $OUT/recv.log 2>&1 & rp=$!
sleep 0.5
cmd "$C python3 send.py --level 1 --rto 0.2 data100.txt 10.0.2.2"
wait $rp; cat $OUT/recv.log >> "$LOG"
note "下面六次都传完整的 1000 块，发送方一次最多 32 个包在路上，去 server 方向丢 5%"
note "(接收方加 --idle 15：15 秒没有新包才不等。默认是 3 秒，固定等 1 秒时连丢两三次就会超过)"
note "近的链路(来回 2 毫秒)：固定等 0.2 秒 / 固定等 1 秒 / 第 3 版自己量"
net "delay 1ms loss 5% seed 7" "delay 1ms"
xfer "--level 2 --idle 15" "--level 2 --rto 0.2"
xfer "--level 2 --idle 15" "--level 2 --rto 1.0"
xfer "--level 2 --idle 15" "--level 3"
note "远的链路(来回 0.3 秒)：同样三种"
net "delay 150ms loss 5% seed 7" "delay 150ms"
xfer "--level 2 --idle 15" "--level 2 --rto 0.2"
xfer "--level 2 --idle 15" "--level 2 --rto 1.0"
xfer "--level 2 --idle 15" "--level 3"
same
note "最后看"加倍"：链路不加延迟。先让 router 停止转发，再启动发送方，2 秒后恢复。只传 100 块，一次只发一个"
net
note "固定等 0.2 秒"
cmd "$R sysctl -w net.ipv4.ip_forward=0"
printf '$ %s python3 recv.py --level 2 --idle 10 out.txt &\n' "$S" >> "$LOG"
$S python3 recv.py --level 2 --idle 10 out.txt > $OUT/recv.log 2>&1 & rp=$!
printf '$ %s python3 send.py --level 1 --rto 0.2 --trace data100.txt 10.0.2.2 &\n' "$C" >> "$LOG"
$C python3 send.py --level 1 --rto 0.2 --trace data100.txt 10.0.2.2 > $OUT/send.log 2>&1 & sp=$!
sleep 2
cmd "$R sysctl -w net.ipv4.ip_forward=1"
wait $sp $rp; cat $OUT/send.log >> "$LOG"
note "第 3 版：每超时一次，等待时间加倍"
cmd "$R sysctl -w net.ipv4.ip_forward=0"
printf '$ %s python3 recv.py --level 2 --idle 10 out.txt &\n' "$S" >> "$LOG"
$S python3 recv.py --level 2 --idle 10 out.txt > $OUT/recv.log 2>&1 & rp=$!
printf '$ %s python3 send.py --level 3 --window 1 --trace data100.txt 10.0.2.2 &\n' "$C" >> "$LOG"
$C python3 send.py --level 3 --window 1 --trace data100.txt 10.0.2.2 > $OUT/send.log 2>&1 & sp=$!
sleep 2
cmd "$R sysctl -w net.ipv4.ip_forward=1"
wait $sp $rp; cat $OUT/send.log >> "$LOG"
fi

# ---------- E4 对方来不及收 ----------
if want E4; then
begin E4-flow
note "链路不丢包、不加延迟。把第 0 版里"每发一个包停 1 毫秒"去掉，全速发"
net
$S nstat -n > /dev/null
xfer "--level 0" "--level 0 --pace 0"
cmd "wc -lc out.txt"
note "server 这台机器的内核，从这次传输开始到现在的 UDP 计数：收下多少个包，因为缓冲区满丢了多少个"
cmd "$S nstat -z UdpInDatagrams UdpRcvbufErrors"
note "下面用第 3 版的发送方。接收方加 --rate 100：每秒只能往盘上写 100 块"
note "同时在路上最多 32 个包"
$S nstat -n > /dev/null
xfer "--level 2 --rate 100" "--level 3 --window 32"
cmd "$S nstat -z UdpInDatagrams UdpRcvbufErrors"
note "同时在路上最多 256 个包(限时 60 秒)"
$S nstat -n > /dev/null
xfer "--level 2 --rate 100" "--level 3 --window 256" "timeout 60"
cmd "$S nstat -z UdpInDatagrams UdpRcvbufErrors"
note "那就一直用 32？换成远的链路(来回 0.3 秒)，接收方不限速"
net "delay 150ms" "delay 150ms"
xfer "--level 2" "--level 3 --window 32"
note "第 4 版：接收方最多存 64 块，在每个确认里报"还能收多少"；发送方不超过这个数"
note "慢的接收方(每秒写 100 块)，链路不加延迟"
net
$S nstat -n > /dev/null
xfer "--level 4 --rate 100" "--level 4"
cmd "$S nstat -z UdpInDatagrams UdpRcvbufErrors"
same
note "快的接收方，远的链路"
net "delay 150ms" "delay 150ms"
xfer "--level 4" "--level 4"
same
fi

# ---------- E5 路上挤 ----------
if want E5; then
begin E5-congestion
BN="delay 10ms rate 1mbit limit 20"
note "router 通往 server 的那段变成一条窄路：每秒 1 兆比特(大约 119 个包)，最多排 20 个包，排不下就丢"
net "$BN" "delay 10ms"
note "第 4 版，一个程序自己传"
xfer "--level 4" "--level 4"
note "router 这块网卡上的统计：dropped 是排不下丢掉的包数"
cmd "$R tc -s qdisc show dev eth-s | sed -n 2p"
note "第 4 版，两个程序同时传(甲用端口 9000，乙用 9001)"
net "$BN" "delay 10ms"
xfer2 "--level 4" "--level 4" "--level 4"
cmd "$R tc -s qdisc show dev eth-s | sed -n 2p"
note "第 5 版：发送方自己再加一个上限，没丢包慢慢加，丢了包就降下来。先一个程序自己传"
net "$BN" "delay 10ms"
xfer "--level 4" "--level 5"
cmd "$R tc -s qdisc show dev eth-s | sed -n 2p"
note "第 5 版，两个程序同时传"
net "$BN" "delay 10ms"
xfer2 "--level 4" "--level 5" "--level 5"
cmd "$R tc -s qdisc show dev eth-s | sed -n 2p"
fi

# ---------- E6 开头和结尾 ----------
if want E6; then
begin E6-start-end
net
note "一、迟到的旧包。接收方先起来等着；这时到了一个旧包(用 stale.py 模拟)；然后才开始真正的传输"
printf '$ %s python3 recv.py --level 4 out.txt &\n' "$S" >> "$LOG"
$S python3 recv.py --level 4 out.txt > $OUT/recv.log 2>&1 & rp=$!
sleep 0.5
cmd "$C python3 stale.py 10.0.2.2"
sleep 0.3
cmd "$C python3 send.py --level 5 data.txt 10.0.2.2"
wait $rp; cat $OUT/recv.log >> "$LOG"
same
note "原文件和收到的文件的第 31 行(行号 0030)各是什么"
cmd "sed -n 31p data.txt | cut -c1-40"
cmd "sed -n 31p out.txt | cut -c1-40"
note "第 6 版：开始前先握手，起始编号随机。旧包来两次：握手之前一次，传到一半再一次"
printf '$ %s python3 recv.py --level 6 --rate 400 out.txt &\n' "$S" >> "$LOG"
$S python3 recv.py --level 6 --rate 400 out.txt > $OUT/recv.log 2>&1 & rp=$!
sleep 0.5
cmd "$C python3 stale.py 10.0.2.2"
sleep 0.3
printf '$ %s python3 send.py --level 6 data.txt 10.0.2.2 &\n' "$C" >> "$LOG"
$C python3 send.py --level 6 data.txt 10.0.2.2 > $OUT/send.log 2>&1 & sp=$!
sleep 1
cmd "$C python3 stale.py 10.0.2.2"
wait $sp $rp; cat $OUT/send.log $OUT/recv.log >> "$LOG"
same

note "二、结尾。让 router 把类型是 F(结束)的包全部丢掉，别的包照常转发"
$R nft add table ip lab
$R nft add chain ip lab drops '{ type filter hook forward priority 0; }'
cmd "$R nft add rule ip lab drops udp dport 9000 @th,64,8 0x46 drop"
note "第 5 版：结束包只发一次"
xfer "--level 4" "--level 5"
same
note "对照：不丢结束包，但传到一半把发送方杀掉(接收方每秒写 200 块，2 秒后杀)"
cmd "$R nft flush chain ip lab drops"
printf '$ %s python3 recv.py --level 4 --rate 200 out.txt &\n' "$S" >> "$LOG"
$S python3 recv.py --level 4 --rate 200 out.txt > $OUT/recv.log 2>&1 & rp=$!
sleep 0.5
printf '$ %s python3 send.py --level 5 data.txt 10.0.2.2 &\n' "$C" >> "$LOG"
$C python3 send.py --level 5 data.txt 10.0.2.2 > $OUT/send.log 2>&1 & disown
sleep 2
cmd "pkill -9 -f send.py"
wait $rp; cat $OUT/recv.log >> "$LOG"
note "第 6 版：结束包也编号、也要等确认。先把结束包丢 1.5 秒，再放行"
cmd "$R nft add rule ip lab drops udp dport 9000 @th,64,8 0x46 drop"
printf '$ %s python3 recv.py --level 6 out.txt &\n' "$S" >> "$LOG"
$S python3 recv.py --level 6 out.txt > $OUT/recv.log 2>&1 & rp=$!
sleep 0.5
printf '$ %s python3 send.py --level 6 --trace data.txt 10.0.2.2 &\n' "$C" >> "$LOG"
$C python3 send.py --level 6 --trace data.txt 10.0.2.2 > $OUT/send.log 2>&1 & sp=$!
sleep 1.5
cmd "$R nft flush chain ip lab drops"
wait $sp $rp; cat $OUT/send.log $OUT/recv.log >> "$LOG"
same
note "第 6 版，同样传到一半把发送方杀掉"
printf '$ %s python3 recv.py --level 6 --rate 200 out.txt &\n' "$S" >> "$LOG"
$S python3 recv.py --level 6 --rate 200 out.txt > $OUT/recv.log 2>&1 & rp=$!
sleep 0.5
printf '$ %s python3 send.py --level 6 data.txt 10.0.2.2 &\n' "$C" >> "$LOG"
$C python3 send.py --level 6 data.txt 10.0.2.2 > $OUT/send.log 2>&1 & disown
sleep 2
cmd "pkill -9 -f send.py"
wait $rp; cat $OUT/recv.log >> "$LOG"
$R nft delete table ip lab
fi

# ---------- E7 程序不在场 ----------
if want E7; then
begin E7-absent
net
note "一、发送方被杀。第 6 版，接收方每秒写 100 块(整个传输要 10 秒左右)。在 client 的网卡上抓包"
$C tcpdump -i eth0 -n -l --immediate-mode udp port 9000 > $OUT/cap.txt 2>/dev/null & tp=$!
sleep 1
printf '$ %s python3 recv.py --level 6 --rate 100 --idle 6 out.txt &\n' "$S" >> "$LOG"
$S python3 recv.py --level 6 --rate 100 --idle 6 out.txt > $OUT/recv.log 2>&1 & rp=$!
sleep 0.5
printf '$ %s python3 send.py --level 6 data.txt 10.0.2.2 &\n' "$C" >> "$LOG"
$C python3 send.py --level 6 data.txt 10.0.2.2 > $OUT/send.log 2>&1 & disown
sleep 2
note "传了 2 秒：断网(router 停止转发)"
now
cmd "$R sysctl -w net.ipv4.ip_forward=0"
SKIP=$(wc -l < $OUT/cap.txt)
sleep 2
note "断网 2 秒：用 kill -9 杀掉发送方"
now
cmd "pkill -9 -f send.py"
sleep 3
note "断网 5 秒：恢复转发"
now
cmd "$R sysctl -w net.ipv4.ip_forward=1"
wait $rp
kill $tp; sleep 0.3
note "从断网那一刻起，client 网卡上出现过的全部包"
printf '$ tail -n +%d %s\n' $((SKIP + 1)) "$OUT/cap.txt" >> "$LOG"
tail -n +$((SKIP + 1)) $OUT/cap.txt >> "$LOG"
note "接收方最后打印的"
cat $OUT/recv.log >> "$LOG"

note "二、接收方被暂停 2 秒(进程还在，只是不运行)。这次接收方不限速，慢的是链路："
note "每秒 1 兆比特，队列足够长(不会因为排不下而丢包)。发送方加 --trace，每次超时重发打印一行"
net "delay 10ms rate 1mbit limit 1000" "delay 10ms"
note "先完整传一遍，不暂停，作对照"
xfer "--level 6" "--level 6 --trace"
note "再传一遍，传到第 3 秒把接收方暂停 2 秒"
printf '$ %s python3 recv.py --level 6 out.txt &\n' "$S" >> "$LOG"
$S python3 recv.py --level 6 out.txt > $OUT/recv.log 2>&1 & rp=$!
sleep 0.5
printf '$ %s python3 send.py --level 6 --trace data.txt 10.0.2.2 &\n' "$C" >> "$LOG"
$C python3 send.py --level 6 --trace data.txt 10.0.2.2 > $OUT/send.log 2>&1 & sp=$!
sleep 3
cmd "pkill -STOP -f recv.py"
sleep 2
cmd "pkill -CONT -f recv.py"
wait $sp $rp; cat $OUT/send.log $OUT/recv.log >> "$LOG"
same
fi

# ---------- E8 一台机器上有很多程序 ----------
if want E8; then
begin E8-many
net
note "一、包给谁。两个程序都想在 server 上收 9000 端口的 UDP 包"
BIND="import socket,time; s=socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.bind(('', 9000)); print('占到了 9000 端口', flush=True); time.sleep(2)"
printf '$ %s python3 -c "%s" &\n' "$S" "$BIND" >> "$LOG"
$S python3 -c "$BIND" >> "$LOG" 2>&1 & bp=$!
sleep 0.5
cmd "$S python3 -c \"$BIND\" 2>&1 | tail -1"
wait $bp
note "换成不经过端口的做法：两个程序都直接向内核要"这台机器收到的所有 UDP 包"(rawpeek.py)"
printf '$ %s python3 rawpeek.py 程序A &\n' "$S" >> "$LOG"
printf '$ %s python3 rawpeek.py 程序B &\n' "$S" >> "$LOG"
$S python3 rawpeek.py 程序A > $OUT/pa.log 2>&1 & p1=$!
$S python3 rawpeek.py 程序B > $OUT/pb.log 2>&1 & p2=$!
sleep 0.5
note "client 往 server 的 7777 端口发一个包，内容是 for-A-only"
cmd "$C python3 -c \"import socket; socket.socket(socket.AF_INET, socket.SOCK_DGRAM).sendto(b'for-A-only', ('10.0.2.2', 7777))\""
wait $p1 $p2; cat $OUT/pa.log $OUT/pb.log >> "$LOG"

BN="delay 10ms rate 1mbit limit 20"
note "二、各写各的规则。还是第 5 步那条窄路(每秒约 119 个包，最多排 20 个)"
note "甲、乙都是完整的第 6 版"
net "$BN" "delay 10ms"
xfer2 "--level 6" "--level 6" "--level 6"
cmd "$R tc -s qdisc show dev eth-s | sed -n 2p"
G="--level 6 --greedy --rto 0.1"
note "乙换成另一个人写的发送方(--greedy)：不量往返时间，也不降速；固定等 0.1 秒，超时就把在路上的包全部重发"
note "先看乙自己传"
net "$BN" "delay 10ms"
xfer "--level 6" "$G"
cmd "$R tc -s qdisc show dev eth-s | sed -n 2p"
note "甲(完整的第 6 版)和乙同时传"
net "$BN" "delay 10ms"
xfer2 "--level 6" "--level 6" "$G"
cmd "$R tc -s qdisc show dev eth-s | sed -n 2p"
note "甲也换成乙那种写法，两个同时传"
net "$BN" "delay 10ms"
xfer2 "--level 6" "$G" "$G"
cmd "$R tc -s qdisc show dev eth-s | sed -n 2p"
fi

# ---------- E9 追加：接收方报的数里，有没有路上的情况 ----------
# 两种情况各传一次(都是第 4 版)，在 client 的网卡上把接收方回来的确认包抓下来，看里面报的数。
if want E9; then
begin E9-two-limits
cap9() {   # $1 = 接收方参数
  $C tcpdump -i eth0 -U -w $OUT/acks.pcap udp src port 9000 2>/dev/null & local tp=$!
  sleep 1
  xfer "$1" "--level 4"
  sleep 1; kill -INT $tp; wait $tp 2>/dev/null
  cmd "python3 winstat.py $OUT/acks.pcap"
  cmd "$R tc -s qdisc show dev eth-s | sed -n 2p"
}
note "情况一：路是宽的(不限速，只加 10 毫秒延迟)，接收方写盘慢(每秒 100 块)"
net "delay 10ms" "delay 10ms"
note "client 的网卡上抓确认包：$C tcpdump -i eth0 -w acks.pcap udp src port 9000"
cap9 "--level 4 --rate 100"
note "情况二：路是窄的(每秒约 119 个包，最多排 20 个)，接收方写盘不限速"
net "delay 10ms rate 1mbit limit 20" "delay 10ms"
cap9 "--level 4"
fi

# ---------- E10 追加：确认是个什么包 ----------
# 各抓一个"确认"，连同字节一起打印：一个是本篇程序回的，一个是内核的 TCP 回的。
if want E10; then
begin E10-ack-bytes
net
note "一、本篇的程序(第 1 版)传一遍文件。在 client 的网卡上抓接收方回来的第一个包，-x 把整个 IP 包的字节打出来"
$C timeout 8 tcpdump -n -x -c 1 -i eth0 udp src port 9000 > $OUT/ack-udp.txt 2>/dev/null & tp=$!
sleep 1
xfer "--level 1" "--level 1"
wait $tp
printf '$ %s tcpdump -n -x -c 1 -i eth0 udp src port 9000\n' "$C" >> "$LOG"
cat $OUT/ack-udp.txt >> "$LOG"
note "二、换成内核的 TCP 传 6 个字节。抓 server 回来的、只带 ACK 标志的第一个包"
$C timeout 8 tcpdump -n -x -c 1 -i eth0 'tcp src port 9000 and tcp[tcpflags] == tcp-ack' > $OUT/ack-tcp.txt 2>/dev/null & tp=$!
sleep 1
printf '$ %s python3 tcpone.py listen &\n' "$S" >> "$LOG"
$S python3 tcpone.py listen > $OUT/recv.log 2>&1 & rp=$!
sleep 0.5
cmd "$C python3 tcpone.py send 10.0.2.2"
wait $rp $tp
cat $OUT/recv.log >> "$LOG"
printf '$ %s tcpdump -n -x -c 1 -i eth0 %s\n' "$C" "'tcp src port 9000 and tcp[tcpflags] == tcp-ack'" >> "$LOG"
cat $OUT/ack-tcp.txt >> "$LOG"
fi

# ---------- 收尾 ----------
pkill -x tcpdump 2>/dev/null
for n in client router server; do ip netns del $n; done
echo "done: $(ls $LOGDIR | wc -l) logs"
