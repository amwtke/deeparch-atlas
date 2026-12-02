#!/bin/bash
# 追加实验 S09：断网期间 write 已经返回，这时用 kill -9 杀掉客户端进程，那 14 个字节还会不会送到服务端。
# 在跑过 01-lab.sh 的同一台虚拟机里以 root 运行(三个程序已经编译在 /lab 下)：
#   cp 01-lab-kill.sh /lab && cd /lab && bash 01-lab-kill.sh
# 只写一个日志 logs/S09-kill.log，不动 S00 ~ S08。日志里三种行的含义和 01-lab.sh 相同。
set -u
cd /lab || exit 2
LOGDIR=/lab/logs; OUT=out-kill
rm -rf "$OUT"; mkdir -p "$LOGDIR" "$OUT"
export LC_ALL=C

note() { printf '# %s\n' "$*" >> "$LOG"; }
cmd()  { printf '$ %s\n' "$*" >> "$LOG"; eval "$*" >> "$LOG" 2>&1; }
bg()   { printf '$ %s &\n' "$*" >> "$LOG"; eval "$* 9<&- &"; }
quiet() { eval "$* 9<&- &"; }
begin() { LOG="$LOGDIR/$1.log"; : > "$LOG"; }
now()  { cmd "date +%H:%M:%S.%N"; }
declare -A SEEN
new() {
  local f=$1 from=$(( ${SEEN[$1]:-0} + 1 ))
  printf '$ tail -n +%d %s\n' "$from" "$f" >> "$LOG"
  tail -n +"$from" "$f" | sed -e '$a\' >> "$LOG"
  SEEN[$f]=$(wc -l < "$f")
}
skip() { SEEN[$1]=$(wc -l < "$1"); }
TRACE="strace -tt -T -e trace=socket,bind,listen,accept,connect,read,write,close"

# ---------- 清理，然后把 S01 的三台机器原样重搭一遍(不记日志) ----------
pkill -x echo_server 2>/dev/null; pkill -x echo_client 2>/dev/null; pkill -x tcpdump 2>/dev/null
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
ip netns exec router sysctl -q -w net.ipv4.ip_forward=1
sleep 3

# ---------- 和 S03 / S04 一样：起服务端、抓包、起客户端、收发一次 hello(不记日志) ----------
quiet "ip netns exec server $TRACE -o $OUT/server.strace ./echo_server"
sleep 1
quiet "ip netns exec client tcpdump -i eth0 -n -l --immediate-mode tcp port 9000 > $OUT/cap-client.txt 2>/dev/null"
quiet "ip netns exec server tcpdump -i eth0 -n -l --immediate-mode tcp port 9000 > $OUT/cap-server.txt 2>/dev/null"
sleep 2
mkfifo $OUT/in.fifo
exec 9<>$OUT/in.fifo
quiet "ip netns exec client $TRACE -o $OUT/client.strace ./echo_client 10.0.2.2 < $OUT/in.fifo > $OUT/client.out"
sleep 1
echo hello > $OUT/in.fifo
sleep 1
skip $OUT/client.strace; skip $OUT/server.strace
skip $OUT/cap-client.txt; skip $OUT/cap-server.txt

# ---------- S09 ----------
begin S09-kill
note "三台机器照 S01 重搭，连接照 S03 / S04 重建，hello 已经收发过一次。现在的状态："
cmd "cat $OUT/client.out"
note "client 这台机器上的连接记录(-p：这份记录现在归哪个进程)"
cmd "ip netns exec client ss -tnp"
note "断网：让 router 停止转发"
now
cmd "ip netns exec router sysctl -w net.ipv4.ip_forward=0"
T0=$(date +%s.%N)
sleep 10
note "断网第 10 秒：往客户端送一行 are you there(14 个字节)"
now
cmd "echo are you there > $OUT/in.fifo"
sleep 2
note "客户端的系统调用：write 返回了 14，然后停在 read 里等回声"
new $OUT/client.strace
note "断网第 12 秒：用 kill -9 杀掉客户端进程(它来不及做任何事)"
now
cmd "pkill -9 -x echo_client"
sleep 1
new $OUT/client.strace
cmd "pgrep -x echo_client || echo '(没有叫 echo_client 的进程了)'"
note "进程没了。client 这台机器上的连接记录还在不在(-a 所有状态，-p 归哪个进程，-i 内部数值)"
cmd "ip netns exec client ss -tanpi"
note "server 那一端"
cmd "ip netns exec server ss -tn"
sleep $(echo "30 - ($(date +%s.%N) - $T0)" | bc -l)
note "断网满 30 秒：恢复转发"
now
cmd "ip netns exec router sysctl -w net.ipv4.ip_forward=1"
for i in $(seq 1 1200); do
  grep -q 'are you there' $OUT/server.strace && break
  sleep 0.1
done
note "服务端读到东西了，现在的时间"
now
sleep 2
note "服务端的系统调用"
new $OUT/server.strace
note "client 网卡上这段时间的包(发出去的都能在这里看到)"
new $OUT/cap-client.txt
note "server 网卡上这段时间的包(真正送到的才会在这里出现)"
new $OUT/cap-server.txt
note "最后两台机器上还有没有这条连接的记录"
cmd "ip netns exec client ss -tan"
cmd "ip netns exec server ss -tan"

# ---------- 收尾 ----------
exec 9>&-
pkill -x echo_server; pkill -x tcpdump
sleep 0.5
for n in client router server; do ip netns del $n; done
echo "done: $(wc -l < $LOGDIR/S09-kill.log) lines"
