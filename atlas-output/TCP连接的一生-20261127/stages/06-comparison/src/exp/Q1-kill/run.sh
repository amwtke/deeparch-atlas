#!/bin/bash
# 实验 Q1：断网时杀掉进程。四个步骤，每个步骤重搭一次拓扑：
#   tcp-kill    第一篇 S09 原样重跑(TCP，kill -9)
#   quic-kill   同样的时间点，换成 QUIC(quiche)
#   quic-nokill 对照：QUIC，不杀进程
#   quic-stop   对照：QUIC，kill -STOP，恢复转发 5 秒后 kill -CONT
# 在实验机里以 root 运行：
#   bash run.sh          整套跑一遍，日志写到 logs/<步骤>.log，汇总 logs/summary.txt
#   bash run.sh .run2    再跑一遍，日志 logs/<步骤>.run2.log，汇总 logs/summary.run2.txt
# 需要：/lab/echo_server、/lab/echo_client(第一篇的 TCP 程序)，
#       /lab/cmp/quiche 里已经编好 qecho_server、qecho_client(见 ../qecho/BUILD.md)。
# 日志里 "$ " 开头是实际执行的命令，"# " 开头是脚本加的说明，其余是命令的原始输出。
# 时间都是 CLOCK_REALTIME 的 Unix 秒数(tcpdump -tt、strace -ttt、date +%s.%N、qecho 记录同一把尺子)。
set -u
SUF=${1:-}
BASE=/lab/cmp/Q1-kill
LOGDIR=$BASE/logs
RAW=$LOGDIR/raw$SUF
SUM=$LOGDIR/summary$SUF.txt
QBIN=/lab/cmp/quiche/target/release/examples
CERTDIR=/lab/cmp/quiche/quiche/examples
mkdir -p "$LOGDIR" "$RAW"
: > "$SUM"
export LC_ALL=C

note() { printf '# %s\n' "$*" >> "$LOG"; }
cmd()  { printf '$ %s\n' "$*" >> "$LOG"; eval "$*" >> "$LOG" 2>&1; }
quiet() { eval "$* 9<&- &"; }
rt()   { date +%s.%N; }
nowl() { cmd "date +%s.%N"; }
sumline() { printf '%s=%s\n' "$1" "$2" >> "$SUM"; }
# 把文件里还没贴过的部分贴进日志
declare -A SEEN
new() {
  local f=$1 from=$(( ${SEEN[$1]:-0} + 1 ))
  printf '$ tail -n +%d %s   # (%s)\n' "$from" "$(basename $f)" "$(basename $f)" >> "$LOG"
  tail -n +"$from" "$f" | sed -e '$a\' >> "$LOG"
  SEEN[$f]=$(wc -l < "$f")
}
skip() { SEEN[$1]=$(wc -l < "$1"); }

# 抓包文件里 源地址是 10.0.1.2 的包：数个数 / 列时刻。参数：文件 起 止
pkts() { awk -v a="$2" -v b="$3" '$1>a && $1<b && index($3,"10.0.1.2")==1' "$1"; }
npkts() { pkts "$@" | wc -l; }
# strace 里某个系统调用在 [起,止] 内的行。参数：文件 调用名 起 止
sysc() { awk -v a="$3" -v b="$4" -v c="$2" '{for(i=1;i<=2;i++) if($i ~ /^[0-9]+\.[0-9]+$/ && $i>10000000){t=$i; if(t>a && t<b && index($(i+1),c"(")==1) print; break}}' "$1"; }
elapsed() { echo "$2 - $1" | bc -l | awk '{printf "%.2f", $1}'; }

topo() {
  pkill -x echo_server 2>/dev/null; pkill -x echo_client 2>/dev/null
  pkill -x qecho_server 2>/dev/null; pkill -x qecho_client 2>/dev/null
  pkill -x tcpdump 2>/dev/null
  for n in client router server; do ip netns exec $n ss -K -t >/dev/null 2>&1; ip netns del $n 2>/dev/null; done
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
}

# step <名字> <tcp|quic> <kill|nokill|stop>
step() {
  local name=$1 proto=$2 mode=$3
  LOG=$LOGDIR/$name$SUF.log; : > "$LOG"
  local P=$RAW/$name
  rm -f $P.*; SEEN=()
  topo
  local TRACE CLI SRV FILT CNAME SNAME
  if [ $proto = tcp ]; then
    TRACE="strace -f -ttt -T -e trace=socket,bind,listen,accept,connect,read,write,close"
    SRV="/lab/echo_server 2>$P.server.log"
    CLI="/lab/echo_client 10.0.2.2"
    FILT="tcp port 9000"; CNAME=echo_client; SNAME=echo_server
  else
    TRACE="strace -f -ttt -T -e trace=socket,bind,sendto,sendmsg,recvfrom,recvmsg"
    SRV="$QBIN/qecho_server $CERTDIR 2>$P.server.log"
    CLI="$QBIN/qecho_client 10.0.2.2:9000 10.0.1.2:0 2>$P.client.log"
    FILT="udp port 9000 or icmp"; CNAME=qecho_client; SNAME=qecho_server
  fi
  quiet "ip netns exec server $TRACE -o $P.server.strace $SRV"
  sleep 1
  quiet "ip netns exec client tcpdump -i eth0 -n -l -tt --immediate-mode $FILT > $P.cap-client.txt 2>/dev/null"
  quiet "ip netns exec server tcpdump -i eth0 -n -l -tt --immediate-mode $FILT > $P.cap-server.txt 2>/dev/null"
  sleep 2
  rm -f $P.in.fifo; mkfifo $P.in.fifo
  exec 9<>$P.in.fifo
  quiet "ip netns exec client $TRACE -o $P.client.strace $CLI < $P.in.fifo > $P.client.out"
  sleep 2
  echo hello > $P.in.fifo
  sleep 1
  local f
  for f in $P.client.strace $P.server.strace $P.cap-client.txt $P.cap-server.txt $P.server.log; do skip $f; done
  [ $proto = quic ] && skip $P.client.log

  note "步骤 $name：协议 $proto，模式 $mode。三台机器已搭好，hello 已经收发过一次。"
  cmd "uname -r"
  cmd "cat $P.client.out"
  note "client 这台机器上这条连接的记录(-p：归哪个进程)"
  if [ $proto = tcp ]; then cmd "ip netns exec client ss -tnp"; else cmd "ip netns exec client ss -uanp"; fi
  [ $proto = quic ] && { note "服务端到现在为止的记录"; new $P.server.log; }

  note "断网：让 router 停止转发"
  nowl
  cmd "ip netns exec router sysctl -w net.ipv4.ip_forward=0"
  local T0; T0=$(rt)
  sleep 10
  note "断网第 10 秒：往客户端送一行 are you there(14 个字节)"
  local TW; TW=$(rt); nowl
  cmd "echo are you there > $P.in.fifo"
  sleep 2
  note "断网第 12 秒之前，客户端的系统调用"
  new $P.client.strace
  local TK
  case $mode in
    kill)
      note "断网第 12 秒：kill -9 杀掉客户端进程(它来不及做任何事)"
      nowl; cmd "pkill -9 -x $CNAME"; TK=$(rt) ;;
    stop)
      note "断网第 12 秒：kill -STOP 暂停客户端进程"
      nowl; cmd "pkill -STOP -x $CNAME"; TK=$(rt) ;;
    nokill)
      note "断网第 12 秒：什么都不动(对照)"
      nowl; TK=$(rt) ;;
  esac
  sleep 1
  note "断网第 13 秒：客户端进程还在不在、它又做了哪些系统调用"
  cmd "pgrep -x $CNAME || echo '(没有叫 $CNAME 的进程了)'"
  cmd "ip netns exec client ps -o pid,stat,comm -C $CNAME || true"
  new $P.client.strace
  if [ $proto = tcp ]; then
    note "进程状态之外，client 这台机器上的连接记录还在不在(-a 所有状态，-p 归哪个进程，-i 内部数值)"
    cmd "ip netns exec client ss -tanpi"
    cmd "ip netns exec server ss -tn"
  else
    note "client 这台机器上的 UDP socket 还在不在"
    cmd "ip netns exec client ss -uanp"
  fi
  # 等到断网满 30 秒
  sleep $(echo "30 - ($(rt) - $T0)" | bc -l)
  note "断网满 30 秒：恢复转发"
  nowl
  cmd "ip netns exec router sysctl -w net.ipv4.ip_forward=1"
  local TR; TR=$(rt)
  local TC=""
  local readt="none" got=0 i
  # 等待：看服务端读到那一行没有
  local maxw=75; [ $proto = tcp ] && maxw=120
  for i in $(seq 1 $((maxw*10))); do
    if [ $mode = stop ] && [ -z "$TC" ] && [ $(echo "$(rt) - $TR >= 5" | bc -l) = 1 ]; then
      note "恢复转发后第 5 秒：kill -CONT 让客户端继续"
      nowl; cmd "pkill -CONT -x $CNAME"; TC=$(rt)
    fi
    if [ $proto = tcp ]; then
      grep -q 'are you there' $P.server.strace && { got=1; break; }
    elif [ $mode != kill ]; then
      grep -q 'are you there' $P.client.out && { got=1; break; }
    fi
    sleep 0.1
  done
  [ $mode = kill ] && [ $proto = quic ] && note "(quic-kill 要等满恢复后 75 秒，看服务端那条连接怎么结束)"
  [ $proto = tcp ] && { note "服务端读到东西了，现在的时间"; nowl; }
  [ $got = 1 ] && sleep 3
  note "client 网卡上这一路的包(发出去的都在这里，源地址 10.0.1.2)"
  new $P.cap-client.txt
  note "server 网卡上这一路的包(真正送到的才会在这里)"
  new $P.cap-server.txt
  note "服务端的系统调用"
  new $P.server.strace
  [ $proto = quic ] && { note "服务端自己的记录"; new $P.server.log; note "客户端自己的记录"; new $P.client.log; }
  note "客户端的系统调用"
  new $P.client.strace
  if [ $proto = tcp ]; then
    note "最后两台机器上还有没有这条连接的记录"
    cmd "ip netns exec client ss -tan"
    cmd "ip netns exec server ss -tan"
  else
    note "最后 client 上的 UDP socket"
    cmd "ip netns exec client ss -uanp"
  fi

  # ---------- 汇总 ----------
  local TEND; TEND=$(rt)
  # 服务端读到那一行的时刻
  if [ $proto = tcp ]; then
    # strace 的时间是系统调用开始的时刻，read 返回的时刻 = 开始时刻 + 行尾 <耗时>
    readt=$(awk '{for(i=1;i<=2;i++) if($i ~ /^[0-9]+\.[0-9]+$/ && $i>10000000){ if(index($0,"are you there")&&index($(i+1),"read(")==1){d=$NF; gsub(/[<>]/,"",d); printf "%.6f\n", $i+d; exit}}}' $P.server.strace)
    rb=$(grep 'are you there' $P.server.strace | grep -o '= [0-9]*' | head -1 | tr -d '= ')
  else
    readt=$(awk '/ RX conn.*are you there/{print $1; exit}' $P.server.log)
    rb=$(awk '/ RX conn.*are you there/{for(i=1;i<=NF;i++) if($i ~ /^bytes=/){sub("bytes=","",$i); print $i}; exit}' $P.server.log)
  fi
  [ -z "${readt:-}" ] && readt=none
  [ -z "${rb:-}" ] && rb=0
  sumline "$name.t_cut_to_kill_s" "$(elapsed $T0 $TK)"
  sumline "$name.pkts_from_client_after_kill_before_restore" "$(npkts $P.cap-client.txt $TK $TR)"
  sumline "$name.pkts_from_client_whole_cut_period" "$(npkts $P.cap-client.txt $T0 $TR)"
  sumline "$name.pkts_from_client_after_restore" "$(npkts $P.cap-client.txt $TR $TEND)"
  if [ $proto = quic ]; then
    sumline "$name.client_sendto_calls_before_kill_after_cut" "$(sysc $P.client.strace sendto $T0 $TK | wc -l)"
    sumline "$name.client_sendto_calls_after_kill_before_restore" "$(sysc $P.client.strace sendto $TK $TR | wc -l)"
  fi
  sumline "$name.server_read_bytes_of_are_you_there" "$rb"
  if [ "$readt" = none ]; then
    sumline "$name.restore_to_server_read_s" none
  else
    sumline "$name.restore_to_server_read_s" "$(elapsed $TR $readt)"
  fi
  if [ $proto = quic ]; then
    sumline "$name.client_got_echo" "$(grep -c 'echo: are you there' $P.client.out)"
    cl=$(awk '/ CLOSED conn/{print; exit}' $P.server.log)
    if [ -n "$cl" ]; then
      ct=$(echo "$cl" | cut -d' ' -f1)
      sumline "$name.server_conn_closed_at_s_after_cut" "$(elapsed $T0 $ct)"
      sumline "$name.server_conn_closed_line" "$(echo "$cl" | cut -d' ' -f2-)"
    else
      sumline "$name.server_conn_closed_at_s_after_cut" "not-closed-in-observation"
      sumline "$name.server_conn_closed_line" none
    fi
  fi
  sumline "$name.observed_s_after_restore" "$(elapsed $TR $TEND)"
  sumline "$name.times_T0_TW_TK_TR" "$T0 $TW $TK $TR"

  # ---------- 收尾 ----------
  exec 9>&-
  pkill -x $CNAME 2>/dev/null; pkill -CONT -x $CNAME 2>/dev/null; pkill -x $SNAME 2>/dev/null; pkill -x tcpdump 2>/dev/null
  sleep 0.5
  for n in client router server; do ip netns exec $n ss -K -t >/dev/null 2>&1; ip netns del $n; done
  echo "$name done: $(wc -l < $LOG) lines"
}

step tcp-kill    tcp  kill
step quic-kill   quic kill
step quic-nokill quic nokill
step quic-stop   quic stop
echo "summary:"; cat "$SUM"
