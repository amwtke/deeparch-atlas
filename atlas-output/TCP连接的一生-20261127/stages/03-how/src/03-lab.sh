#!/bin/bash
# 第三篇的实验。和前两篇在同一台 Linux 虚拟机里以 root 运行：
#   mkdir -p /lab/how && cp *.c *.py *.sh *.bt /lab/how && cd /lab/how && bash 03-lab.sh
# 需要：gcc、python3、iproute2(ip / tc / ss / nstat)、tcpdump、bpftrace，内核要开着 ftrace(/sys/kernel/tracing)。
# 只跑其中几步：bash 03-lab.sh H3 H4
# 每一步写一个日志 logs/Hx-*.log。日志里三种行：
#   "$ " 开头 = 实际执行的命令；"# " 开头 = 脚本加的说明；其余 = 命令的原始输出。
# 打开和关闭内核跟踪的那几条命令没有记进日志(见下面的 tr_* 几个函数)，记进日志的是读结果的命令。
set -u
cd /lab/how || exit 2
LOGDIR=/lab/how/logs; OUT=out
mkdir -p "$LOGDIR" "$OUT"
export LC_ALL=C
ONLY=" $* "
want() { [ "$ONLY" = "  " ] || [[ "$ONLY" == *" $1 "* ]]; }
note() { printf '# %s\n' "$*" >> "$LOG"; }
cmd()  { printf '$ %s\n' "$*" >> "$LOG"; eval "$*" >> "$LOG" 2>&1; }
begin() { LOG="$LOGDIR/$1.log"; : > "$LOG"; echo "== $1 $(date +%T)"; }
C="ip netns exec client"; S="ip netns exec server"; R="ip netns exec router"
T=/sys/kernel/tracing

# ---- 内核跟踪的开关 ----
tr_reset() {
  echo 0 > $T/tracing_on; echo nop > $T/current_tracer
  echo > $T/set_ftrace_filter; echo > $T/set_event; echo > $T/trace
  echo 0 > $T/events/sched/sched_waking/filter 2>/dev/null
}
# tr_start "函数名 函数名 ..." [事件 ...]：只跟踪列出的函数，再加上列出的事件
tr_start() {
  tr_reset
  echo "$1" > $T/set_ftrace_filter
  shift
  for e in "$@"; do echo 1 > $T/events/$e/enable; done
  if [ -e $T/events/sched/sched_waking/enable ] && [[ " $* " == *" sched/sched_waking "* ]]; then
    echo 'comm ~ "echo_*" || comm == "python3"' > $T/events/sched/sched_waking/filter
  fi
  echo function > $T/current_tracer
  echo 1 > $T/tracing_on
}
# tr_stop 文件：停下，把记录存成文件。只留两种行：实验程序(echo_* / python3)自己的；别的任务里处在软中断 / 硬中断里的。
tr_stop() {
  echo 0 > $T/tracing_on
  grep -v '^#' $T/trace | awk '$1 ~ /^(echo_|python3)/ || $3 ~ /^..[sh]/' \
    | sed -E 's/family=AF_INET protocol=IPPROTO_TCP //; s/ saddrv6=[^ ]+ daddrv6=[^ ]+//; s/ prio=[0-9]+//' > "$1"
  tr_reset
}

# ---- 三台机器重搭一遍(和前两篇相同)，两段链路各加 10 毫秒延迟 ----
setup() {
  pkill -x echo_server 2>/dev/null; pkill -x echo_client 2>/dev/null; pkill -x tcpdump 2>/dev/null; pkill -x bpftrace 2>/dev/null
  pkill -f tcptool.py 2>/dev/null; pkill -f tcpxfer.py 2>/dev/null
  # 上一步留下的、已经没有程序管的连接还会继续重发；先销毁，免得混进后面的跟踪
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
  $C ping -c 1 -q 10.0.2.2 > /dev/null          # 先把两边的邻居表填好，免得第一次跟踪里混进 ARP
}
# 起一个 echo 客户端，它的标准输入接在 fd 9 上：echo xxx >&9 就是让它发一行；exec 9>&- 就是让它关连接
client_start() {
  rm -f $OUT/in.fifo; mkfifo $OUT/in.fifo
  $C ./echo_client 10.0.2.2 < $OUT/in.fifo > $OUT/client.out 2>&1 &
  CPID=$!
  exec 9> $OUT/in.fifo
}
client_stop() { exec 9>&-; wait $CPID 2>/dev/null; }
# 先等客户端的结束包走到服务端、服务端自己关掉这条连接，再停服务端
server_stop() { sleep 0.3; kill $SPID 2>/dev/null; wait $SPID 2>/dev/null; }

[ -x echo_server ] || gcc -O1 -static -o echo_server echo_server.c
[ -x echo_client ] || gcc -O1 -static -o echo_client echo_client.c
[ -f data.txt ] || python3 mkdata.py data.txt
# 打印一份跟踪记录的每一阵，每阵前面加一行说明。$1 = 记录文件，$2 = 说明的前缀
bursts() {
  cmd "python3 burst.py $1"
  local n k; n=$(python3 burst.py $1 | wc -l)
  for k in $(seq 1 $n); do
    note "$2，第 $k 阵"
    cmd "python3 burst.py $1 $k | sed -E 's/inet_sock_set_state: /状态 /; s/saddr=[0-9.]+ daddr=[0-9.]+ //; s/sched_waking: /叫醒 /' | cut -c1-128"
  done
}
# 去掉抓包行里的 options
NOOPT="sed -E 's/, options \\[[^]]*\\]//'"
tr_reset

# ====================================================================== H1 从 fd 到连接记录
if want H1; then
begin H1-objects
setup
cmd "uname -r"
note "链路：client —— router —— server，每段加了 10 毫秒延迟。先起服务端，再起客户端并连上"
$S ./echo_server & SPID=$!
sleep 0.5
client_start
sleep 0.5
note "程序手里有什么：客户端进程打开的 fd"
cmd "ls -l /proc/$CPID/fd | awk 'NR > 1 {print \$9, \$10, \$11}'"
note "ss 里同一条连接：ino 就是上面 socket:[...] 方括号里的号"
cmd "$C ss -tne 2>/dev/null | sed -n 2p | tr -s ' ' | sed -E 's/ cgroup:[^ ]+//'"
note "用 bpftrace 在内核函数 tcp_sendmsg 入口停一下，把一路上几个对象的地址打出来。然后让客户端发一行"
bpftrace -q -e 'fentry:tcp_sendmsg /comm == "echo_client"/ {
  $sk = args->sk; $so = $sk->sk_socket; $f = $so->file; $tp = (struct tcp_sock *)$sk;
  printf("file   在 %p   (它记着的 inode 号 = %lu)\n", $f, $f->f_inode->i_ino);
  printf("socket 在 %p   (file 的 private_data 指着它)\n", $f->private_data);
  printf("sock   在 %p   (socket 的 sk 指着它；sock 的 sk_socket 指回 %p)\n", $so->sk, $sk->sk_socket);
  printf("连接记录里的几个数：下一个要发的编号 snd_nxt=%u，最早没确认的 snd_una=%u，下一个该收的 rcv_nxt=%u\n", $tp->snd_nxt, $tp->snd_una, $tp->rcv_nxt);
  printf("                    自己试的 snd_cwnd=%u 个包，对方报的 snd_wnd=%u 字节，我报给对方的 rcv_wnd=%u 字节\n", $tp->snd_cwnd, $tp->snd_wnd, $tp->rcv_wnd);
  exit(); }' > $OUT/bt-objects.txt 2>&1 &
BT=$!
sleep 4
echo hello >&9
wait $BT
printf '$ %s\n' "bpftrace -q -e 'fentry:tcp_sendmsg /comm == \"echo_client\"/ { ...打印 file / socket / sock 的地址和连接记录里的几个数... }'" >> "$LOG"
grep -v '^$' $OUT/bt-objects.txt >> "$LOG"
note "这几种对象各占多少字节(内核给每种对象单开一个池子，/proc/slabinfo 里第 4 栏是每个对象的大小)"
cmd "awk '\$1 ~ /^(filp|sock_inode_cache|TCP|request_sock_TCP|tw_sock_TCP|skbuff_head_cache)\$/ {printf \"%-20s 每个 %5d 字节\\n\", \$1, \$4}' /proc/slabinfo"
note "内核按\"两端的地址和端口\"找连接用的那张表有多大(开机时定的)"
cmd "journalctl -k -b --no-pager | grep -E 'TCP established hash table' | sed -E 's/.*kernel: //'; sysctl net.ipv4.tcp_ehash_entries"
client_stop; server_stop
fi

# ====================================================================== H2 一生的状态
if want H2; then
begin H2-life
setup
note "打开内核里\"连接状态变了\"这个事件，然后完整走一遍：服务端起来、客户端连上、发一行 hello、收到回声、关闭"
tr_start "tcp_v4_destroy_sock" sock/inet_sock_set_state
$S ./echo_server & SPID=$!
sleep 0.5
client_start
sleep 1
echo hello >&9
sleep 1
client_stop
sleep 0.5
tr_stop $OUT/life.txt
note "每一行：在哪个任务里跑的、第几个 CPU、标志栏、时刻(秒)、这条连接的哪一端(sport 是本端端口)、从什么状态变成什么状态"
cmd "sed -E 's/inet_sock_set_state: //; s/saddr=[0-9.]+ daddr=[0-9.]+ //' $OUT/life.txt | cut -c1-140"
server_stop
fi

# ====================================================================== H3 建：三个系统调用和三次握手
if want H3; then
begin H3-build
setup
note "一、服务端的 socket、bind、listen 三个系统调用，在内核里各走了哪些函数"
tr_start "__sys_socket inet_create sk_alloc tcp_v4_init_sock sock_alloc_file __sys_bind inet_bind __sys_listen inet_listen inet_csk_listen_start __sys_accept4 inet_csk_accept" sock/inet_sock_set_state
$S ./echo_server & SPID=$!
sleep 0.5
tr_stop $OUT/build.txt
note "(换成 echo_server 之前，ip 命令自己也开过两个别的 socket，下面从 TCP 的那一个开始打印)"
cmd "python3 burst.py $OUT/build.txt 1 | awk '{l[NR] = \$0} /inet_create/ && !s {s = NR - 1} END {for (i = s; i <= NR; i++) print l[i]}' | sed -E 's/inet_sock_set_state: sport=9000 dport=0 saddr=0.0.0.0 daddr=0.0.0.0 /状态：/' | cut -c1-130"
note "服务端现在停在哪：它在 accept 里睡着，/proc/进程号/stack 是它在内核里的调用栈(从下往上读)"
cmd "sed -E 's/^\\[<0>\\] //; s/\\+0x.*//' /proc/$SPID/stack | head -12"
note "二、客户端 connect，三次握手。跟踪两边内核里的函数"
tr_start "__sys_connect tcp_v4_connect tcp_connect __tcp_transmit_skb tcp_v4_rcv __inet_lookup_listener __inet_lookup_established tcp_v4_do_rcv tcp_rcv_state_process tcp_conn_request tcp_v4_send_synack tcp_check_req tcp_v4_syn_recv_sock tcp_create_openreq_child inet_csk_complete_hashdance inet_csk_reqsk_queue_add tcp_finish_connect inet_csk_accept ip_forward" sock/inet_sock_set_state sched/sched_waking
client_start
sleep 0.5
tr_stop $OUT/shake.txt
cmd "python3 burst.py $OUT/shake.txt"
for k in 1 2 3 4 5; do
  [ "$(python3 burst.py $OUT/shake.txt | wc -l)" -ge $k ] || break
  note "握手，第 $k 阵"
  cmd "python3 burst.py $OUT/shake.txt $k | sed -E 's/inet_sock_set_state: /状态 /; s/saddr=[0-9.]+ daddr=[0-9.]+ //; s/sched_waking: /叫醒 /' | cut -c1-130"
done
note "握手完成后，服务端 accept 返回，多了一个 fd"
cmd "ls -l /proc/$SPID/fd | awk 'NR > 1 {print \$9, \$10, \$11}'"
cmd "$S ss -tnl | tr -s ' ' | cut -c1-80; $S ss -tn | sed -n 2p | tr -s ' ' | cut -c1-80"
client_stop; server_stop
fi

# ====================================================================== H4 一来一回：发、收、叫醒、确认
if want H4; then
begin H4-roundtrip
setup
note "连接已经建好。客户端发一行 hello(6 个字节)，服务端原样发回。跟踪这一来一回里两边内核走过的函数"
$S ./echo_server & SPID=$!
sleep 0.5
client_start
sleep 1
note "发之前，服务端的程序在哪：在 read 里睡着"
cmd "sed -E 's/^\\[<0>\\] //; s/\\+0x.*//' /proc/$SPID/stack | head -12"
tr_start "sock_write_iter tcp_sendmsg tcp_sendmsg_locked tcp_push tcp_write_xmit __tcp_transmit_skb __ip_queue_xmit ip_output __dev_queue_xmit veth_xmit __netif_rx process_backlog __netif_receive_skb ip_rcv ip_forward ip_local_deliver tcp_v4_rcv __inet_lookup_established tcp_v4_do_rcv tcp_rcv_established tcp_ack tcp_clean_rtx_queue tcp_data_queue tcp_queue_rcv tcp_data_ready sock_def_readable sock_read_iter tcp_recvmsg tcp_recvmsg_locked sk_wait_data skb_copy_datagram_iter tcp_cleanup_rbuf tcp_send_delayed_ack tcp_delack_timer __tcp_send_ack tcp_event_new_data_sent tcp_rearm_rto tcp_add_backlog" sched/sched_waking
echo hello >&9
sleep 0.5
tr_stop $OUT/rt.txt
cmd "python3 burst.py $OUT/rt.txt"
n=$(python3 burst.py $OUT/rt.txt | wc -l)
for k in $(seq 1 $n); do
  note "一来一回，第 $k 阵"
  cmd "python3 burst.py $OUT/rt.txt $k | sed -E 's/sched_waking: /叫醒 /' | cut -c1-118"
done
cp $OUT/rt.txt $LOGDIR/H4-trace-full.txt
client_stop; server_stop
fi

# ====================================================================== H5 关
if want H5; then
begin H5-close
setup
note "连接建好、发过一行 hello 之后，客户端 close。跟踪两边内核里的函数和状态变化"
$S ./echo_server & SPID=$!
sleep 0.5; client_start; sleep 0.5; echo hello >&9; sleep 0.5
tr_start "tcp_close __tcp_close tcp_send_fin tcp_fin tcp_time_wait tcp_done inet_csk_destroy_sock tcp_v4_destroy_sock tcp_v4_rcv tcp_rcv_state_process tcp_rcv_established sock_def_readable __tcp_transmit_skb tcp_timewait_state_process" sock/inet_sock_set_state sched/sched_waking
client_stop
sleep 0.5
tr_stop $OUT/close.txt
bursts $OUT/close.txt "关闭"
note "关完以后，先关的那一头(客户端)还留着什么。-o 让 ss 把定时器也打出来"
cmd "$C ss -tano 2>/dev/null | sed -n '2,3p' | tr -s ' '"
cmd "$C sed -n 2p /proc/net/sockstat"
note "后关的那一头(服务端)：只剩 listen 的那一个"
cmd "$S ss -tan 2>/dev/null | sed -n '2,4p' | tr -s ' '"
server_stop
fi

# ====================================================================== H6 异常结束
if want H6; then
begin H6-abnormal
setup
note "一、程序被 kill -9，它自己来不及 close"
$S ./echo_server & SPID=$!
sleep 0.5; client_start; sleep 0.5; echo hello >&9; sleep 0.5
disown $CPID
tr_start "do_exit sock_close inet_release tcp_close tcp_send_fin tcp_send_active_reset" sock/inet_sock_set_state
cmd "kill -9 $CPID"
sleep 0.3
tr_stop $OUT/kill.txt
exec 9>&-
cmd "grep -E 'echo_client' $OUT/kill.txt | python3 burst.py /dev/stdin 1 | sed -E 's/inet_sock_set_state: /状态 /; s/saddr=[0-9.]+ daddr=[0-9.]+ //' | cut -c1-128"
server_stop

note "二、程序退出时，内核替它收下的数据它还没读"
$S python3 tcptool.py talker > $OUT/talker.txt 2>&1 & TP=$!
sleep 0.5
$R tcpdump -n -i eth-c tcp port 9000 > $OUT/rst.txt 2>/dev/null & DP=$!
sleep 1
tr_start "tcp_close tcp_send_fin tcp_send_active_reset tcp_reset" tcp/tcp_send_reset tcp/tcp_receive_reset sock/inet_sock_set_state
cmd "$C python3 tcptool.py noread 10.0.2.2 --sleep 0.5"
sleep 0.5
tr_stop $OUT/rst-trace.txt
kill -INT $DP; wait $TP $DP 2>/dev/null
note "router 上抓到的包(去掉 options)：最后一个包的标志是 R"
cmd "$NOOPT $OUT/rst.txt | cut -c1-110"
note "两边内核里的函数和状态(只留客户端 close 之后的)"
cmd "awk '/tcp_close/ {on = 1} on' $OUT/rst-trace.txt | python3 burst.py /dev/stdin 1 2 | sed -E 's/inet_sock_set_state: /状态 /; s/saddr=[0-9.]+ daddr=[0-9.]+ //; s/skbaddr=[^ ]+ skaddr=[^ ]+ //; s/family=AF_INET //; s/ saddr=[0-9.]+ daddr=[0-9.]+//; s/ sock_cookie=[0-9a-f]+//' | cut -c1-150"
note "服务端的程序看到的"
cmd "cat $OUT/talker.txt"

note "三、对方不见了：连接建好后把 router 的转发关掉，客户端再发一行，然后 read 等回音"
$S ./echo_server & SPID=$!
sleep 0.5
note "同一个包最多重发多少次由 tcp_retries2 定，默认 15，要等十几分钟。这里在 client 上调成 5"
cmd "$C sysctl -w net.ipv4.tcp_retries2=5"
bpftrace -q -e 'fentry:tcp_sendmsg /comm == "python3"/ { @t0 = nsecs; printf("+    0 毫秒  程序 write\n"); }
  tracepoint:tcp:tcp_retransmit_skb /@t0 != 0/ { printf("+%5d 毫秒  内核重发一次(当时借的是 %s 这个任务的时间)\n", (nsecs - @t0) / 1000000, comm); }
  fentry:tcp_write_err /@t0 != 0/ { printf("+%5d 毫秒  内核放弃这条连接(tcp_write_err)\n", (nsecs - @t0) / 1000000); }
  END { clear(@t0); }' > $OUT/giveup.txt 2>&1 &
BT=$!
sleep 4
$C python3 tcptool.py writer 10.0.2.2 --delay 1 > $OUT/writer.txt 2>&1 & WP=$!
sleep 0.5
cmd "$R sysctl -w net.ipv4.ip_forward=0"
wait $WP
kill -INT $BT; wait $BT 2>/dev/null
printf '$ %s\n' "bpftrace -q -e '...程序 write 时记下时刻；内核每重发一次、以及放弃时，打印离 write 过了多久...'" >> "$LOG"
grep -v '^$' $OUT/giveup.txt >> "$LOG"
note "客户端的程序看到的"
cmd "cat $OUT/writer.txt"
cmd "$R sysctl -w net.ipv4.ip_forward=1"
kill $SPID 2>/dev/null; wait $SPID 2>/dev/null

note "四、连一个没有人 listen 的端口(9001)"
$R tcpdump -l -n -i eth-c tcp port 9001 > $OUT/refused.txt 2>/dev/null & DP=$!
sleep 1.5
cmd "$C python3 -c \"import socket; socket.create_connection(('10.0.2.2', 9001))\" 2>&1 | tail -1"
sleep 1; kill -INT $DP; wait $DP 2>/dev/null
cmd "$NOOPT $OUT/refused.txt | cut -c1-110"
fi

# ====================================================================== H7 握手时的两个队列
if want H7; then
begin H7-queues
setup
note "一、服务端 listen(backlog=2) 之后一直不 accept。客户端同时发起 6 个连接，连上的各发 5 个字节"
$S python3 tcptool.py listen-noaccept --backlog 2 > $OUT/srv.txt 2>&1 & SP=$!
sleep 0.5
$C python3 tcptool.py connect-many 10.0.2.2 -n 6 --wait 1 --hold 3 --send > $OUT/many.txt 2>&1 & MP=$!
sleep 2.5
note "2.5 秒时，服务端这边。listen 的那一行：Recv-Q 是已经握完手、等着 accept 的连接数，Send-Q 是 listen 时给的 backlog"
cmd "$S ss -tnl 2>/dev/null | tr -s ' ' | cut -c1-70"
note "服务端这边一共有几条连接、各是什么状态"
cmd "$S ss -tan 2>/dev/null | awk 'NR > 1 {print \$1}' | sort | uniq -c"
note "客户端这边"
cmd "$C ss -tan 2>/dev/null | awk 'NR > 1 {print \$1}' | sort | uniq -c"
wait $MP
note "客户端的程序看到的"
cmd "cat $OUT/many.txt"
note "服务端内核的计数(-a 是从这台\"机器\"起来到现在的总数)"
cmd "$S nstat -az TcpPassiveOpens TcpExtTCPReqQFullDoCookies TcpExtSyncookiesSent TcpExtSyncookiesRecv TcpExtListenOverflows TcpExtListenDrops TcpOutRsts | tail -7"
kill $SP 2>/dev/null; wait $SP 2>/dev/null

note "二、换一种满法：服务端正常 accept(backlog=4)，但握手的第二个包全在 router 上被丢掉，握手都停在半路"
setup
$S python3 tcptool.py listen-accept --backlog 4 > $OUT/srv.txt 2>&1 & SP=$!
sleep 0.5
$R nft add table ip lab
$R nft 'add chain ip lab drops { type filter hook forward priority 0; }'
cmd "$R nft 'add rule ip lab drops tcp sport 9000 tcp flags & (syn | ack) == (syn | ack) drop'"
DM0=$(dmesg | wc -l)
$C python3 tcptool.py connect-many 10.0.2.2 -n 12 --wait 2.5 > $OUT/many.txt 2>&1 & MP=$!
sleep 1.5
note "客户端同时发起 12 个连接。1.5 秒时，服务端这边停在半路的握手(SYN-RECV)有几个"
cmd "$S ss -tan 2>/dev/null | awk 'NR > 1 {print \$1}' | sort | uniq -c"
wait $MP
cmd "tail -1 $OUT/many.txt"
note "内核日志和计数"
cmd "dmesg | tail -n +$((DM0 + 1)) | grep -i -E 'syn flood|cookies' | sed -E 's/^\\[ *[0-9.]+\\] //' | cut -c1-120"
cmd "$S nstat -az TcpPassiveOpens TcpExtTCPReqQFullDoCookies TcpExtSyncookiesSent TcpExtSyncookiesRecv | tail -4"
cmd "$S sysctl net.ipv4.tcp_syncookies net.ipv4.tcp_max_syn_backlog net.core.somaxconn"
note "三、把丢包的规则撤掉，半路上那 5 个还占着位置。这时再连 3 个"
$R nft delete table ip lab
cmd "$C python3 tcptool.py connect-many 10.0.2.2 -n 3 --wait 2 --hold 1 | tail -1"
sleep 0.5
cmd "$S nstat -az TcpPassiveOpens TcpExtTCPReqQFullDoCookies TcpExtSyncookiesSent TcpExtSyncookiesRecv | tail -4"
note "服务端的程序看到的"
cmd "cat $OUT/srv.txt"
kill $SP 2>/dev/null; wait $SP 2>/dev/null
fi

# 把一段 bpftrace 的输出贴进日志。$1 = 写在日志里的命令摘要，$2 = 输出文件
btlog() { printf '$ %s\n' "$1" >> "$LOG"; grep -v '^$' "$2" >> "$LOG"; }
STACK='sed -E "s/^\\[<0>\\] //; s/\\+0x.*//"'

# ====================================================================== H8 重发的两条路
if want H8; then
begin H8-retransmit
setup
note "一、等超时的那条路。连接建好后把 router 的转发关 3 秒，这期间客户端发一行"
$S ./echo_server & SPID=$!
sleep 0.5; client_start; sleep 0.5
bpftrace -q -e 'fentry:tcp_sendmsg /comm == "echo_client"/ { @sk = (uint64)args->sk; } kprobe:__tcp_retransmit_skb /arg0 == @sk/ { @[kstack(5)] = count(); } END { clear(@sk); }' > $OUT/stack1.txt 2>&1 & BT=$!
sleep 4
cmd "$R sysctl -w net.ipv4.ip_forward=0"
echo hello >&9
sleep 1.2
note "断着的时候，客户端这条连接的状态(ss -oi 里挑几项)"
cmd "$C ss -tnoi 2>/dev/null | tr -s ' ' | grep -o -E 'timer:[^ ]+| rto:[0-9]+| backoff:[0-9]+| cwnd:[0-9]+| ssthresh:[0-9]+| unacked:[0-9]+' | tr -d '\n'; echo"
sleep 1.8
cmd "$R sysctl -w net.ipv4.ip_forward=1"
sleep 6
kill -INT $BT; wait $BT 2>/dev/null
note "每次重发的那一刻，内核是从哪里一路调用过来的(从下往上读)，冒号后面是次数"
btlog "bpftrace -q -e 'kprobe:__tcp_retransmit_skb /是客户端这条连接/ { @[kstack(5)] = count(); }'" $OUT/stack1.txt
note "恢复之后，客户端的程序最后收到了回声"
cmd "cat $OUT/client.out"
client_stop; server_stop

note "二、不等超时的那条路。换成窄路(每秒 1 兆比特，最多排 20 个包)，用内核的 TCP 传 1000000 字节"
setup
cmd "$R tc qdisc replace dev eth-s root netem delay 10ms rate 1mbit limit 20"
$S python3 tcpxfer.py listen out.txt > $OUT/recv.log 2>&1 & RP=$!
sleep 0.5
bpftrace -q -e 'fentry:tcp_sendmsg /comm == "python3"/ { @sk = (uint64)args->sk; } kprobe:__tcp_retransmit_skb /arg0 == @sk/ { @[kstack(8)] = count(); } END { clear(@sk); }' > $OUT/stack2.txt 2>&1 & BT=$!
sleep 4
cmd "$C python3 tcpxfer.py send data.txt 10.0.2.2"
wait $RP
kill -INT $BT; wait $BT 2>/dev/null
btlog "bpftrace -q -e 'kprobe:__tcp_retransmit_skb /是发送方这条连接/ { @[kstack(8)] = count(); }'" $OUT/stack2.txt
cmd "$R tc -s qdisc show dev eth-s | sed -n 2p"
cmd "$C nstat -az TcpRetransSegs TcpExtTCPFastRetrans TcpExtTCPSackRecovery TcpExtTCPTimeouts TcpExtTCPLossProbes | tail -5"
fi

# ====================================================================== H9 拥塞窗口怎么加减
if want H9; then
begin H9-cwnd
setup
cmd "$C sysctl net.ipv4.tcp_congestion_control"
note "窄路(每秒 1 兆比特，最多排 20 个包)，用内核的 TCP 传 3000000 字节，大约 25 秒"
cmd "$R tc qdisc replace dev eth-s root netem delay 10ms rate 1mbit limit 20"
cat data.txt data.txt data.txt > $OUT/data3.txt
$S python3 tcpxfer.py listen out.txt > $OUT/recv.log 2>&1 & RP=$!
sleep 0.5
tr_reset
echo 20000 > $T/buffer_size_kb
echo 'dport == 9000' > $T/events/tcp/tcp_probe/filter
echo 'dport == 9000' > $T/events/tcp/tcp_cong_state_set/filter
echo 1 > $T/events/tcp/tcp_probe/enable; echo 1 > $T/events/tcp/tcp_cong_state_set/enable
echo 1 > $T/tracing_on
cmd "$C python3 tcpxfer.py send $OUT/data3.txt 10.0.2.2"
wait $RP
echo 0 > $T/tracing_on
grep -v '^#' $T/trace > $OUT/probe.txt
echo 0 > $T/events/tcp/tcp_probe/filter; echo 0 > $T/events/tcp/tcp_cong_state_set/filter
tr_reset; echo 1408 > $T/buffer_size_kb
cp $OUT/probe.txt $LOGDIR/H9-probe-full.txt
note "内核里有个事件叫 tcp_probe，发送方每收到一个包记一行。原始记录的样子(第 300 行，只留几栏)"
cmd "grep tcp_probe $OUT/probe.txt | sed -n 300p | grep -o -E '^ *[^ ]+ +\\[[0-9]+\\] +[^ ]+|snd_cwnd=[0-9]+|ssthresh=[0-9]+|snd_wnd=[0-9]+|srtt=[0-9]+' | tr '\n' ' '; echo"
cmd "python3 probe.py $OUT/probe.txt $LOGDIR/H9-cwnd.csv"
cmd "$R tc -s qdisc show dev eth-s | sed -n 2p"
cmd "$C nstat -az TcpRetransSegs TcpExtTCPTimeouts | tail -2"
fi

# ====================================================================== H10 两个缓冲区
if want H10; then
begin H10-buffers
setup
note "内核给每条连接的发送、接收缓冲区定的三个数：最小、起步、最大(字节)"
cmd "sysctl net.ipv4.tcp_wmem net.ipv4.tcp_rmem net.ipv4.tcp_moderate_rcvbuf"
note "一、发送这一头。接收方读得慢(每秒 100000 字节，接收缓冲区固定 65536)；发送方把发送缓冲区也固定成 65536，一口气 write 1000000 字节"
$S python3 tcpxfer.py listen --rcvbuf 65536 --rate 100000 out.txt > $OUT/recv.log 2>&1 & RP=$!
sleep 0.5
$C python3 tcpxfer.py send --sndbuf 65536 data.txt 10.0.2.2 > $OUT/send.log 2>&1 & XP=$!
sleep 2
note "2 秒时，发送方的程序停在哪(它在内核里的调用栈，从下往上读)"
cmd "$STACK /proc/$XP/stack | head -9"
note "这条连接的内存账(ss -m)：tb 是发送缓冲区的上限，w 是现在占着的"
cmd "$C ss -tnmi 2>/dev/null | tr -s ' ' | grep -o -E 'skmem:\\([^)]*\\)|notsent:[0-9]+|unacked:[0-9]+|snd_wnd:[0-9]+' | tr '\n' ' '; echo"
tr_start "sk_stream_wait_memory sk_stream_write_space" sched/sched_waking
sleep 1
tr_stop $OUT/wspace.txt
note "被卡住的 write 是谁放行的：录 1 秒。先数三样：程序进去等了几次、内核查了几次\"腾出地方没有\"、叫醒发送方的程序几次"
cmd "grep -c sk_stream_wait_memory $OUT/wspace.txt; grep -c sk_stream_write_space $OUT/wspace.txt; grep -c 'sched_waking: comm=python3 pid=$XP' $OUT/wspace.txt"
note "其中一次叫醒，和它前面的一行"
cmd "grep -B1 -m1 'sched_waking: comm=python3 pid=$XP' $OUT/wspace.txt | sed -E 's/sched_waking: /叫醒 /; s/ +[0-9]+\\.[0-9]+: /  /' | cut -c1-110"
wait $XP $RP
cmd "cat $OUT/send.log $OUT/recv.log"

note "二、接收这一头。路宽、不限速，传 3000000 字节，看接收缓冲区的上限自己怎么变"
setup
cat data.txt data.txt data.txt > $OUT/data3.txt
$S python3 tcpxfer.py listen out.txt > $OUT/recv.log 2>&1 & RP=$!
sleep 0.5
note "传之前，服务端 listen 的那个 socket 的接收缓冲区上限(rb)"
cmd "$S ss -tnlm 2>/dev/null | grep -o -E 'rb[0-9]+' | head -1"
tr_reset
echo 'sport == 9000' > $T/events/tcp/tcp_rcvbuf_grow/filter
echo 1 > $T/events/tcp/tcp_rcvbuf_grow/enable; echo 1 > $T/tracing_on
cmd "$C python3 tcpxfer.py send $OUT/data3.txt 10.0.2.2"
wait $RP
echo 0 > $T/tracing_on; grep -v '^#' $T/trace > $OUT/grow.txt
echo 0 > $T/events/tcp/tcp_rcvbuf_grow/filter; tr_reset
note "内核里有个事件叫 tcp_rcvbuf_grow，每次调接收缓冲区时记一行。一共几行，以及每一行里的几栏"
cmd "grep -c tcp_rcvbuf_grow $OUT/grow.txt"
cmd "python3 burst.py $OUT/grow.txt 1 99 2>/dev/null | grep -o -E '\\+[0-9.]+ms|rtt_us=[0-9]+|copied=[0-9]+|rcvbuf=[0-9]+|rcv_wnd=[0-9]+' | paste - - - - - | head -12"
cmd "cat $OUT/recv.log"
fi

# ====================================================================== H11 定时器：保活
if want H11; then
begin H11-timers
setup
note "几个和定时器有关的默认值"
cmd "sysctl net.ipv4.tcp_keepalive_time net.ipv4.tcp_keepalive_intvl net.ipv4.tcp_keepalive_probes net.ipv4.tcp_retries2 net.ipv4.tcp_syn_retries net.ipv4.tcp_synack_retries"
note "保活。客户端在这条连接上打开保活：闲 2 秒开始问，每 1 秒问一次，3 次没回音算断。然后两边都不发数据"
$S python3 tcptool.py listen-accept --backlog 16 > $OUT/srv.txt 2>&1 & SP=$!
sleep 0.5
$R tcpdump -l -n -i eth-c tcp port 9000 > $OUT/ka.txt 2>/dev/null & DP=$!
sleep 1.5
$C python3 tcptool.py keepalive 10.0.2.2 --idle 2 --intvl 1 --cnt 3 > $OUT/ka-client.txt 2>&1 & KP=$!
sleep 1
cmd "$C ss -tno 2>/dev/null | sed -n 2p | tr -s ' '"
sleep 4.5
note "5.5 秒时把 router 的转发关掉(对方不见了)"
cmd "$R sysctl -w net.ipv4.ip_forward=0"
wait $KP
sleep 0.5; kill -INT $DP; wait $DP 2>/dev/null
note "router 靠客户端这一侧抓到的包(去掉 options，握手的三个包略去)"
cmd "$NOOPT $OUT/ka.txt | sed -n '4,\$p' | cut -c1-100"
note "客户端的程序看到的"
cmd "cat $OUT/ka-client.txt"
kill $SP 2>/dev/null; wait $SP 2>/dev/null
fi

# ====================================================================== H12 小包合并和延迟确认
if want H12; then
begin H12-nagle
setup
note "客户端每一轮先后 write 两次、各 10 字节；服务端凑满 20 字节才回 1 字节。链路来回一趟约 20 毫秒"
$S python3 tcptool.py nagle-server > /dev/null 2>&1 & SP=$!
sleep 0.5
$R tcpdump -l -n -i eth-c tcp port 9000 > $OUT/nagle.txt 2>/dev/null & DP=$!
sleep 1.5
tr_start "tcp_delack_timer"
note "一、默认设置"
cmd "$C python3 tcptool.py nagle-client 10.0.2.2 --rounds 20"
tr_stop $OUT/delack.txt
sleep 0.5; kill -INT $DP; wait $DP 2>/dev/null
note "其中一轮(第 10 轮)在 router 上抓到的包"
cmd "$NOOPT $OUT/nagle.txt | awk '/length 10\$/ {n++} n >= 19 && n <= 20' | cut -c1-112"
note "这 20 轮里，内核的\"延迟确认\"定时器到点了几次；其中两行"
cmd "grep -c tcp_delack_timer $OUT/delack.txt; grep tcp_delack_timer $OUT/delack.txt | sed -n '5,6p' | cut -c1-110"
note "二、客户端关掉合并小包(TCP_NODELAY)，其余不变"
cmd "$C python3 tcptool.py nagle-client 10.0.2.2 --rounds 20 --nodelay"
kill $SP 2>/dev/null; wait $SP 2>/dev/null
fi

# ====================================================================== H13 网卡一侧的合并和拆分
if want H13; then
begin H13-offload
setup
note "三个开关：发送时晚一点再拆(TSO / GSO)，接收时先合起来再往上交(GRO)。先看 client 网卡上现在的状态"
cmd "$C ethtool -k eth0 | grep -E '^(tcp-segmentation-offload|generic-segmentation-offload|generic-receive-offload):'"
measure() {
  $S python3 tcpxfer.py listen out.txt > $OUT/recv.log 2>&1 & RP=$!
  sleep 0.5
  bpftrace -q -e 'fentry:__tcp_transmit_skb /bswap(args->sk->__sk_common.skc_dport) == 9000 && args->skb->len > 0/ { @down = @down + 1; @bytes = @bytes + args->skb->len; }
    fentry:tcp_rcv_established /args->sk->__sk_common.skc_num == 9000/ { @up = @up + 1; }
    END { printf("发送方：TCP 把数据往下交了 %d 次，平均每次 %d 字节\n接收方：TCP 从下面收到 %d 次\n", @down, @bytes / @down, @up); clear(@down); clear(@bytes); clear(@up); }' > $OUT/off.txt 2>&1 & BT=$!
  $C tcpdump -l -n -i eth0 'tcp dst port 9000 and greater 100' > $OUT/off-dump.txt 2>/dev/null & DP=$!
  sleep 4
  cmd "$C python3 tcpxfer.py send data.txt 10.0.2.2"
  wait $RP
  sleep 0.5; kill -INT $BT $DP; wait $BT $DP 2>/dev/null
  btlog "bpftrace -q -e '...数一数：发送方的 TCP 往下交了几次、每次多大；接收方的 TCP 从下面收到几次...'" $OUT/off.txt
  note "client 网卡上抓到的数据包：一共几行，最大的一行多少字节"
  cmd "wc -l < $OUT/off-dump.txt; grep -o 'length [0-9]*' $OUT/off-dump.txt | sort -t' ' -k2 -n | tail -1"
}
note "一、开着的时候，传 1000000 字节"
measure
note "二、把三个开关都关掉(两头和 router 的网卡都关)，再传一次"
for h in "client eth0" "server eth0" "router eth-c" "router eth-s"; do set -- $h; ip netns exec $1 ethtool -K $2 tso off gso off gro off > /dev/null 2>&1; done
cmd "$C ethtool -k eth0 | grep -E '^(tcp-segmentation-offload|generic-segmentation-offload|generic-receive-offload):'"
measure
note "三、只把接收方网卡的\"先合起来再往上交\"(GRO)打开，再传一次"
cmd "$S ethtool -K eth0 gro on; $S ethtool -k eth0 | grep -E '^generic-receive-offload:'"
measure
fi

# ====================================================================== H14 真网卡：硬件中断到软中断；多核怎么分
if want H14; then
begin H14-realnic
URL=${HOSTURL:-http://192.168.5.2:8765/blob.bin}
note "前面三台\"机器\"其实在同一个内核里，网卡是一对虚拟的(veth)，没有硬件中断。这一步换成虚拟机自己的网卡 eth0，从虚拟机外面下载一个 20 兆字节的文件"
cmd "ethtool -i eth0 | head -1; ethtool -l eth0 | tail -1"
cmd "grep -E 'CPU0|virtio0-input' /proc/interrupts | tr -s ' ' | cut -c1-90"
tr_reset
echo 'name ~ "virtio0-input*"' > $T/events/irq/irq_handler_entry/filter
echo 'vec == 3' > $T/events/irq/softirq_entry/filter
echo 'dev_name == "eth0"' > $T/events/napi/napi_poll/filter
echo 'comm == "curl"' > $T/events/sched/sched_waking/filter
echo "virtnet_poll tcp_v4_rcv tcp_rcv_established sock_def_readable" > $T/set_ftrace_filter
for e in irq/irq_handler_entry irq/softirq_entry napi/napi_poll sched/sched_waking; do echo 1 > $T/events/$e/enable; done
echo function > $T/current_tracer; echo 1 > $T/tracing_on
cmd "curl -s -o /dev/null -w '下载了 %{size_download} 字节，用时 %{time_total} 秒\n' $URL"
echo 0 > $T/tracing_on
grep -v '^#' $T/trace | sed -E 's/ prio=[0-9]+//' > $OUT/nic.txt
for e in irq/irq_handler_entry irq/softirq_entry napi/napi_poll sched/sched_waking; do echo 0 > $T/events/$e/filter; done
tr_reset
note "记录里各种行的数量"
cmd "grep -o -E 'irq_handler_entry|softirq_entry|napi_poll|virtnet_poll|tcp_v4_rcv|sock_def_readable|sched_waking' $OUT/nic.txt | sort | uniq -c"
# 挑一段完整的：一次硬件中断，紧跟着软中断，几行之内叫醒了 curl
N=$(awk 'NR > 200 && /irq_handler_entry/ && $3 ~ /^d\.h/ {i = NR} /softirq_entry/ && NR == i + 1 {j = i} /sched_waking/ && j && NR - j <= 7 {print j; exit}' $OUT/nic.txt)
note "其中连着的一段，从一次硬件中断开始(标志栏第三个字符：h 是在硬件中断里，s 是在软中断里)"
cmd "sed -n '$N,$((N + 8))p' $OUT/nic.txt | python3 burst.py /dev/stdin 1 | sed -E 's/sched_waking: /叫醒 /; s/napi poll on napi struct [^ ]+ /napi_poll /' | cut -c1-124"
cmd "grep -E 'virtio0-input' /proc/interrupts | tr -s ' ' | cut -c1-90"

note "这块网卡只有一个接收队列，包都由一个 CPU 来收。内核可以在软件里再分一次：按连接算出一个数，决定交给哪个 CPU 往上处理(RPS)。现在是关着的"
cmd "cat /sys/class/net/eth0/queues/rx-0/rps_cpus"
percpu() {
  bpftrace -q -e 'fentry:tcp_rcv_established /bswap(args->sk->__sk_common.skc_dport) == 8765/ { @[args->sk->__sk_common.skc_num, cpu] = count(); }' > $OUT/rps.txt 2>&1 & BT=$!
  sleep 4
  for i in 1 2 3 4; do curl -s -o /dev/null $URL & done
  wait %2 %3 %4 %5 2>/dev/null; sleep 1
  kill -INT $BT; wait $BT 2>/dev/null
  btlog "bpftrace -q -e 'fentry:tcp_rcv_established /对方端口是 8765/ { @[本端端口, cpu] = count(); }'    (同时开 4 个下载)" $OUT/rps.txt
}
percpu
note "打开 RPS，允许分给全部 4 个 CPU，再来一次"
cmd "echo f > /sys/class/net/eth0/queues/rx-0/rps_cpus; cat /sys/class/net/eth0/queues/rx-0/rps_cpus"
percpu
echo 0 > /sys/class/net/eth0/queues/rx-0/rps_cpus
fi

# ====================================================================== H15 三个入口怎么不打架
if want H15; then
begin H15-lock
setup
note "把两段链路上的 10 毫秒延迟去掉，用内核的 TCP 传 21000000 字节。数一数接收方那条连接上，包到的时候是当场处理的，还是先记进待办的"
$R tc qdisc del dev eth-s root; $R tc qdisc del dev eth-c root
for i in 1 2 3 4 5 6 7; do cat data.txt data.txt data.txt; done > $OUT/data21.txt
$S python3 tcpxfer.py listen out.txt > $OUT/recv.log 2>&1 & RP=$!
sleep 0.5
bpftrace -q -e 'kprobe:tcp_v4_do_rcv /((struct sock *)arg0)->__sk_common.skc_num == 9000/ { @[kstack(2)] = count(); }
  kprobe:tcp_add_backlog /((struct sock *)arg0)->__sk_common.skc_num == 9000/ { @[kstack(2)] = count(); }' > $OUT/lock.txt 2>&1 & BT=$!
sleep 4
cmd "$C python3 tcpxfer.py send $OUT/data21.txt 10.0.2.2"
wait $RP
sleep 0.5; kill -INT $BT; wait $BT 2>/dev/null
note "每一种调用路径各走了几次(每组两行，下面一行是调用它的函数)"
btlog "bpftrace -q -e 'kprobe:tcp_v4_do_rcv /本端端口是 9000/ { @[kstack(2)] = count(); } kprobe:tcp_add_backlog /本端端口是 9000/ { @[kstack(2)] = count(); }'" $OUT/lock.txt
fi

# ====================================================================== H16 包的容器和两个队列
if want H16; then
begin H16-queues
setup
note "连接建好后客户端发一行 hello。在四个地方停一下，看发送队列和接收队列里有什么"
$S ./echo_server & SPID=$!
sleep 0.5; client_start; sleep 0.5
bpftrace -q -e '
fentry:tcp_event_new_data_sent /comm == "echo_client"/ { printf("[发送方] 包交给下面去发了，底稿留在发送队列里。这个包：数据 %d 字节，连容器一共占 %d 字节。发送队列现在占着 %d 字节\n", args->skb->len, args->skb->truesize, args->sk->sk_wmem_queued); }
fexit:tcp_clean_rtx_queue /bswap(args->sk->__sk_common.skc_dport) == 9000/ { printf("[发送方] 对方的确认处理完了。发送队列现在占着 %d 字节\n", args->sk->sk_wmem_queued); }
fentry:tcp_queue_rcv /args->sk->__sk_common.skc_num == 9000/ { printf("[接收方] 包放进接收队列。这个包：数据 %d 字节，连容器一共占 %d 字节\n", args->skb->len, args->skb->truesize); }
fentry:tcp_cleanup_rbuf /comm == "echo_server" && args->copied > 0/ { printf("[接收方] 程序的 read 拿走了 %d 字节。接收队列里还剩 %d 个包\n", args->copied, args->sk->sk_receive_queue.qlen); }
' > $OUT/q16.txt 2>&1 & BT=$!
sleep 4
echo hello >&9
sleep 1
kill -INT $BT; wait $BT 2>/dev/null
btlog "bpftrace -q -e '...在四个内核函数上各打印一行：包发出后、确认处理完后、包放进接收队列时、read 返回时...'" $OUT/q16.txt
client_stop; server_stop
fi

# ====================================================================== H17 没被 accept 的连接，收到的数据放在哪
if want H17; then
begin H17-accept-data
setup
note "服务端 listen(backlog=2) 后先睡 3 秒，不 accept。客户端发起 3 个连接，连上后各发 5 个字节"
$S python3 tcptool.py listen-late --backlog 2 --delay 3 -n 3 > $OUT/late.txt 2>&1 & SP=$!
sleep 0.5
$C python3 tcptool.py connect-many 10.0.2.2 -n 3 --wait 1 --hold 4 --send > $OUT/many.txt 2>&1 & MP=$!
sleep 1.5
note "2 秒时，服务端的程序还没有 accept。listen 的那一行：等着 accept 的有几个"
cmd "$S ss -tnl 2>/dev/null | tr -s ' ' | cut -c1-70"
note "这时服务端的 3 条连接。Recv-Q 一栏是\"收到了、程序还没读\"的字节数"
cmd "$S ss -tn 2>/dev/null | tr -s ' ' | cut -c1-70"
note "服务端的程序这时手里有哪些 fd"
cmd "ls -l /proc/$SP/fd | awk 'NR > 1 {print \$9, \$10, \$11}' | grep socket"
wait $SP
note "3 秒后服务端的程序才开始 accept，每 accept 到一个就马上 read 一次"
cmd "cat $OUT/late.txt"
wait $MP
cmd "grep -c 对方已确认 $OUT/many.txt"
fi

# ====================================================================== H18 一路上排队的地方：各有多大
if want H18; then
begin H18-buffers
setup
$S ./echo_server & SPID=$!
sleep 0.5; client_start; sleep 0.5; echo hello >&9; sleep 0.5
note "一、连接记录上的账。一条刚发过一行 hello 的连接，ss -m 打出它的内存账"
cmd "$C ss -tnm 2>/dev/null | grep -o 'skmem:([^)]*)'"
note "rb = 接收缓冲区上限，r = 接收这边现在占着的；tb = 发送缓冲区上限，w = 发送队列现在占着的；bl = 待办队列里占着的；d = 这条连接上因为放不下丢过的包数"
note "这两个上限的最小、起步、最大三个数"
cmd "sysctl net.ipv4.tcp_wmem net.ipv4.tcp_rmem"
note "二、listen 的那份记录上：等 accept 的最多几个(Send-Q 一栏)"
cmd "$S ss -tnl 2>/dev/null | tr -s ' ' | cut -c1-60"
note "三、网卡前的排队(发送方向)。看虚拟机自己的网卡 eth0：用的是哪种排队规则，最多排几个包"
cmd "tc qdisc show dev eth0 | cut -c1-40; ip link show eth0 | grep -o 'qlen [0-9]*'"
note "四、网卡里的收发环：各能放多少个包"
cmd "ethtool -g eth0 | sed -n '6,10p' | grep -E '^(RX|TX):'"
note "五、每个 CPU 的待处理队列：最多放几个包"
cmd "sysctl net.core.netdev_max_backlog"
note "这个队列从开机到现在处理过多少包、因为满了丢过多少(每行一个 CPU，十六进制)"
cmd "awk '{print \"CPU\" NR - 1 \": 处理过 0x\" \$1 \" 个，丢过 0x\" \$2 \" 个\"}' /proc/net/softnet_stat"
note "网卡自己从开机到现在收了多少包、丢过多少(dropped、missed 两栏)"
cmd "ip -s link show eth0 | sed -n '3,4p'"
client_stop; server_stop
fi

# ====================================================================== H19 包记进待办的那一刻，确认发了没有
if want H19; then
begin H19-backlog-ack
setup
note "和 H15 一样：去掉链路上的延迟，传 21000000 字节。这次跟住被记进待办的包，看三个时刻：记进待办、被处理、包含它的确认发出"
$R tc qdisc del dev eth-s root; $R tc qdisc del dev eth-c root
for i in 1 2 3 4 5 6 7; do cat data.txt data.txt data.txt; done > $OUT/data21.txt
$S python3 tcpxfer.py listen out.txt > $OUT/recv.log 2>&1 & RP=$!
sleep 0.5
bpftrace -q h19-backlog-ack.bt > $OUT/h19.txt 2>&1 & BT=$!
sleep 6
cmd "$C python3 tcpxfer.py send $OUT/data21.txt 10.0.2.2"
wait $RP
sleep 0.5; kill -INT $BT; wait $BT 2>/dev/null
note "跟踪脚本 h19-backlog-ack.bt 的输出。编号是\"第几个字节\"。调用栈里 bpf_ 开头的几行是跟踪工具自己的，去掉了；函数名后面的偏移也去掉了"
grep -v 'bpf_' $OUT/h19.txt | sed -E 's/\+[0-9]+$//' | uniq > $OUT/h19-clean.txt
btlog "bpftrace -q h19-backlog-ack.bt | grep -v bpf_ | sed -E 's/\+[0-9]+\$//' | uniq" $OUT/h19-clean.txt
note "接收方的两个计数：待办放不下而丢掉的包(TCPBacklogDrop)；在待办里被并进前一个包的(TCPBacklogCoalesce)"
cmd "$S nstat -az TcpExtTCPBacklogDrop TcpExtTCPBacklogCoalesce | sed 1d"
fi

# ====================================================================== H20 程序一直不读：接收队列满了以后
if want H20; then
begin H20-noread
setup
note "接收方的程序 accept 之后先 6 秒不 read，然后一直读到完。发送方一口气 write 3000000 字节。两段链路各 10 毫秒延迟，不限速"
cat data.txt data.txt data.txt > $OUT/data3.txt
$S tcpdump -l -n -i eth0 -tt tcp port 9000 > $OUT/dump20.txt 2>/dev/null & DP=$!; disown $DP
$S python3 tcptool.py listen-hold-read --delay 6 > $OUT/hold.txt 2>&1 & SP=$!
bpftrace -q h20-noread.bt > $OUT/h20.txt 2>&1 & BT=$!
sleep 6
$C python3 tcpxfer.py send --progress $OUT/data3.txt 10.0.2.2 > $OUT/send20.txt 2>&1 & XP=$!
sleep 3
note "3 秒时，接收方那条连接。Recv-Q 一栏(第 2 个数)是内核收下了、程序还没读的字节数；skmem 里 r 是这些数据占的内存，rb 是上限"
cmd "$S ss -tnm 2>/dev/null | grep -A1 ESTAB | tr -s ' ' | sed -E 's/^ESTAB ([0-9]+) ([0-9]+) .*/ESTAB  Recv-Q \\1  Send-Q \\2/' | grep -o -E 'ESTAB.*|skmem:\\([^)]*\\)' | tr '\n' ' '; echo"
note "3 秒时，发送方那条连接。Send-Q 是还留在发送队列里的字节数；timer 是现在挂着的定时器(persist = 对方报了 0，隔一阵问一句)；notsent 是其中还没发出去过的"
cmd "$C ss -tnoi 2>/dev/null | grep -A1 ESTAB | tr -s ' ' | sed -E 's/^ESTAB ([0-9]+) ([0-9]+) .*(timer:\\([^)]*\\)).*/ESTAB  Recv-Q \\1  Send-Q \\2  \\3/' | grep -o -E 'ESTAB.*|notsent:[0-9]+|unacked:[0-9]+|snd_wnd:[0-9]+' | tr '\n' ' '; echo"
note "3 秒时，发送方的程序停在哪(它在内核里的调用栈，从下往上读)"
cmd "$STACK /proc/$XP/stack | head -6"
sleep 2
note "5 秒时再看接收方：和 3 秒时比"
cmd "$S ss -tnm 2>/dev/null | grep -A1 ESTAB | tr -s ' ' | sed -E 's/^ESTAB ([0-9]+) ([0-9]+) .*/ESTAB  Recv-Q \\1  Send-Q \\2/' | grep -o -E 'ESTAB.*|skmem:\\([^)]*\\)' | tr '\n' ' '; echo"
wait $XP $SP
sleep 0.5; kill -INT $BT; wait $BT 2>/dev/null; pkill -x tcpdump; sleep 0.3
note "两边的程序自己打印的"
cmd "cat $OUT/send20.txt $OUT/hold.txt"
note "内核里看到的(跟踪脚本 h20-noread.bt)。调用栈里 bpf_ 开头的几行是跟踪工具自己的，去掉了；函数名后面的偏移也去掉了"
grep -v 'bpf_' $OUT/h20.txt | sed -E 's/\+[0-9]+$//' | uniq > $OUT/h20-clean.txt
btlog "bpftrace -q h20-noread.bt | grep -v bpf_ | sed -E 's/\\+[0-9]+\$//' | uniq" $OUT/h20-clean.txt
note "接收方内核自己的计数。三种丢：接收队列放不下丢的(TCPRcvQDrop)、窗口是 0 时到了带新数据的包丢的(TCPZeroWindowDrop)、待办放不下丢的(TCPBacklogDrop)"
cmd "$S nstat -az TcpExtTCPRcvQDrop TcpExtTCPZeroWindowDrop TcpExtTCPBacklogDrop | sed 1d"
note "还是接收方：窗口报成 0 的次数、从 0 重新报开的次数；该回的确认因为离上一个太近而省掉没回的次数(同一种回答半秒内只回一次，间隔是下面那个 sysctl，单位毫秒)"
cmd "$S nstat -az TcpExtTCPToZeroWindowAdv TcpExtTCPFromZeroWindowAdv TcpExtTCPACKSkippedSeq | sed 1d; $S sysctl net.ipv4.tcp_invalid_ratelimit"
note "发送方内核的计数：一共重发了几个包；其中等超时重发的几次、超时之前试探性重发的几次"
cmd "$C nstat -az TcpRetransSegs TcpExtTCPTimeouts TcpExtTCPLossProbes | sed 1d"
note "抓包(在接收方那台机器上抓的)，整理成四段"
cmd "python3 dump20.py $OUT/dump20.txt"
cp $OUT/dump20.txt $LOGDIR/H20-dump-full.txt
fi

# ====================================================================== H21 write 进去的数据，最后是谁发出去的
if want H21; then
begin H21-who-sends
setup
note "接收方正常读。发送方一口气 write 3000000 字节。两段链路各 10 毫秒延迟，不限速。数一数：每一块新数据是在谁的时间里、因为什么发出去的。连做三遍，每遍是一条新连接"
cat data.txt data.txt data.txt > $OUT/data3.txt
for k in 1 2 3; do
$S python3 tcpxfer.py listen out.txt > $OUT/recv.log 2>&1 & RP=$!
bpftrace -q h21-who-sends.bt $((k == 1)) > $OUT/h21.txt 2>&1 & BT=$!
sleep 6
note "第 $k 遍"
cmd "$C python3 tcpxfer.py send $OUT/data3.txt 10.0.2.2; cat $OUT/recv.log"
wait $RP
sleep 0.5; kill -INT $BT; wait $BT 2>/dev/null
grep -v 'bpf_' $OUT/h21.txt | sed -E 's/\+[0-9]+$//' | uniq > $OUT/h21-clean.txt
if [ $k = 1 ]; then
  note "跟踪脚本 h21-who-sends.bt 的输出。第 1 遍里每一类第一次出现时打印一次调用栈；bpf_ 开头的几行是跟踪工具自己的，去掉了，函数名后面的偏移也去掉了"
  btlog "bpftrace -q h21-who-sends.bt 1 | grep -v bpf_ | sed -E 's/\\+[0-9]+\$//' | uniq" $OUT/h21-clean.txt
else
  btlog "bpftrace -q h21-who-sends.bt 0" $OUT/h21-clean.txt
fi
done
fi

# ---------- 收尾 ----------
tr_reset
pkill -x echo_server 2>/dev/null; pkill -x tcpdump 2>/dev/null
for n in client router server; do ip netns del $n 2>/dev/null; done
echo "done"
