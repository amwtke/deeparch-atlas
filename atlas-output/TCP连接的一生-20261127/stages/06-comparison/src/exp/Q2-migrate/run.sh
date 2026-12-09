#!/bin/bash
# 实验 Q2：连接中途换掉客户端的地址。两个步骤，每个步骤重搭一次拓扑：
#   tcp-readdr    TCP：连上、收发 hello，client 的 eth0 加 10.0.1.3、删 10.0.1.2，再写一行
#   quic-migrate  QUIC(quiche)：同样换地址，让客户端探测新路径并迁移，再写一行
# 在实验机里以 root 运行：
#   bash run.sh          整套跑一遍，日志写到 logs/<步骤>.log，汇总 logs/summary.txt
#   bash run.sh .run2    再跑一遍，日志 logs/<步骤>.run2.log，汇总 logs/summary.run2.txt
# 需要：/lab/echo_server、/lab/echo_client，/lab/cmp/quiche 里已经编好 qecho_server、qecho_client。
# 日志里 "$ " 开头是实际执行的命令，"# " 开头是脚本加的说明，其余是命令的原始输出。
# 时间都是 CLOCK_REALTIME 的 Unix 秒数。
set -u
SUF=${1:-}
BASE=/lab/cmp/Q2-migrate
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
quiet() { eval "$* 9<&- 8<&- &"; }
rt()   { date +%s.%N; }
nowl() { cmd "date +%s.%N"; }
sumline() { printf '%s=%s\n' "$1" "$2" >> "$SUM"; }
declare -A SEEN
new() {
  local f=$1 from=$(( ${SEEN[$1]:-0} + 1 ))
  printf '$ tail -n +%d %s\n' "$from" "$(basename $f)" >> "$LOG"
  tail -n +"$from" "$f" | sed -e '$a\' >> "$LOG"
  SEEN[$f]=$(wc -l < "$f")
}
skip() { SEEN[$1]=$(wc -l < "$1"); }
elapsed() { echo "$2 - $1" | bc -l | awk '{printf "%.3f", $1}'; }
ms() { echo "($2 - $1) * 1000" | bc -l | awk '{printf "%.1f", $1}'; }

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
  # 删掉主地址时，同一网段的第二个地址不要跟着被删
  ip netns exec client sysctl -q -w net.ipv4.conf.eth0.promote_secondaries=1
  sleep 3
}

# 换地址：先加 10.0.1.3，再删 10.0.1.2，默认路由丢了就补上(都写进日志)
readdr() {
  cmd "ip netns exec client sysctl net.ipv4.conf.eth0.promote_secondaries"
  cmd "ip -n client addr add 10.0.1.3/24 dev eth0"
  cmd "ip -n client addr del 10.0.1.2/24 dev eth0"
  cmd "ip -n client addr show dev eth0"
  cmd "ip -n client route show"
  if ! ip -n client route show | grep -q '^default'; then
    note "默认路由跟着没了，补上"
    cmd "ip -n client route add default via 10.0.1.1"
    cmd "ip -n client route show"
  fi
}

# 抓包文件里源地址(去掉端口)统计。参数：文件 起 止
srcstat() { awk -v a="$2" -v b="$3" '$1>a && $1<b && $2=="IP" {s=$3; if (s ~ /\.[0-9]+$/) sub(/\.[0-9]+$/,"",s); c[s]++} END{for(k in c) printf "%s:%d ", k, c[k]; printf "\n"}' "$1"; }
nconn() { ip netns exec server ss -H -tan 'sport = :9000' | grep -vc LISTEN; }
NST="TcpRetransSegs|TcpExtTCPTimeouts|TcpOutRsts|IpOutNoRoutes|IpOutRequests|IpExtOutOctets|TcpExtTCPSynRetrans|TcpExtTCPLossProbes|TcpOutSegs"
nst() { ip netns exec client nstat -asz 2>/dev/null | grep -E "^($NST) "; }

step_tcp() {
  local name=tcp-readdr
  LOG=$LOGDIR/$name$SUF.log; : > "$LOG"; local P=$RAW/$name; rm -f $P.*; SEEN=()
  topo
  local TRACE="strace -f -ttt -T -e trace=socket,bind,listen,accept,connect,read,write,close"
  quiet "ip netns exec server $TRACE -o $P.server.strace /lab/echo_server 2>$P.server.log"
  sleep 1
  quiet "ip netns exec client tcpdump -i eth0 -n -l -tt --immediate-mode 'tcp port 9000 or icmp' > $P.cap-client.txt 2>/dev/null"
  quiet "ip netns exec server tcpdump -i eth0 -n -l -tt --immediate-mode 'tcp port 9000 or icmp' > $P.cap-server.txt 2>/dev/null"
  sleep 2
  mkfifo $P.in.fifo; exec 9<>$P.in.fifo
  quiet "ip netns exec client $TRACE -o $P.client.strace /lab/echo_client 10.0.2.2 < $P.in.fifo > $P.client.out"
  sleep 2
  echo hello > $P.in.fifo
  sleep 1
  local f; for f in $P.client.strace $P.server.strace $P.cap-client.txt $P.cap-server.txt; do skip $f; done
  note "步骤 $name：连接已建好，hello 已经收发过一次。"
  cmd "uname -r"
  cmd "cat $P.client.out"
  note "换地址之前两边的连接记录"
  cmd "ip netns exec client ss -tani"
  cmd "ip netns exec server ss -tani"
  local C0; C0=$(nconn)
  note "服务端 9000 端口上的连接记录数(不含 LISTEN)：$C0"
  note "client 的计数器(换地址前)"
  cmd "ip netns exec client nstat -asz | grep -E '^($NST) '"
  local NB; NB=$(nst)
  note "换地址：加上 10.0.1.3、删掉 10.0.1.2"
  nowl
  local TC; TC=$(rt)
  readdr
  note "让客户端再写一行 are you there(14 个字节)"
  nowl
  local TW; TW=$(rt)
  cmd "echo are you there > $P.in.fifo"
  local s
  for s in 1 3 6 10 15 20; do
    sleep $(echo "$s - ($(rt) - $TW)" | bc -l)
    note "写完第 $s 秒，两边的连接记录"
    cmd "ip netns exec client ss -tani"
    cmd "ip netns exec server ss -tani"
  done
  local TE; TE=$(rt)
  note "观察满 20 秒。客户端的系统调用"
  new $P.client.strace
  note "服务端的系统调用"
  new $P.server.strace
  note "client 网卡上的包(写完以后)"
  new $P.cap-client.txt
  note "server 网卡上的包"
  new $P.cap-server.txt
  note "client 的计数器(换地址后)"
  cmd "ip netns exec client nstat -asz | grep -E '^($NST) '"
  local NA; NA=$(nst)
  local got
  got=$(grep -c 'are you there' $P.server.strace)
  note "另起一个 echo_client(这时它只能从 10.0.1.3 出去)连同一个服务端"
  mkfifo $P.in2.fifo; exec 8<>$P.in2.fifo
  quiet "ip netns exec client $TRACE -o $P.client2.strace /lab/echo_client 10.0.2.2 < $P.in2.fifo > $P.client2.out"
  sleep 2
  echo hello2 > $P.in2.fifo
  sleep 2
  cmd "cat $P.client2.out"
  note "两边的连接记录(新连接建好以后)"
  cmd "ip netns exec client ss -tani"
  cmd "ip netns exec server ss -tani"
  local C1; C1=$(nconn)
  note "服务端 9000 端口上的连接记录数(不含 LISTEN)：$C1"
  note "新连接的抓包"
  new $P.cap-client.txt
  note "服务端的系统调用(新连接)"
  new $P.server.strace

  rb=$(grep 'are you there' $P.server.strace | grep -o '= [0-9]*' | head -1 | tr -d '= ')
  sumline "$name.server_read_bytes_within_20s" "${rb:-0}"
  sumline "$name.client_nic_pkts_after_readdr_20s_by_source" "$(srcstat $P.cap-client.txt $TW $TE)"
  sumline "$name.client_nic_pkts_total_after_readdr_20s" "$(awk -v a=$TW -v b=$TE '$1>a && $1<b' $P.cap-client.txt | wc -l)"
  sumline "$name.client_nic_pkts_before_write_after_readdr" "$(awk -v a=$TC -v b=$TW '$1>a && $1<b' $P.cap-client.txt | wc -l)"
  sumline "$name.server_conn_records_before_readdr" "$C0"
  sumline "$name.server_conn_records_after_new_conn" "$C1"
  sumline "$name.client2_echo" "$(tr '\n' ' ' < $P.client2.out)"
  sumline "$name.nstat_before" "$(echo "$NB" | awk '{printf "%s=%s ", $1,$2}')"
  sumline "$name.nstat_after_20s" "$(echo "$NA" | awk '{printf "%s=%s ", $1,$2}')"
  sumline "$name.times_TC_TW_TE" "$TC $TW $TE"

  exec 9>&- 8>&-
  pkill -x echo_client 2>/dev/null; pkill -x echo_server 2>/dev/null; pkill -x tcpdump 2>/dev/null
  sleep 0.5
  for n in client router server; do ip netns exec $n ss -K -t >/dev/null 2>&1; ip netns del $n; done
  echo "$name done: $(wc -l < $LOG) lines"
}

step_quic() {
  local name=quic-migrate
  LOG=$LOGDIR/$name$SUF.log; : > "$LOG"; local P=$RAW/$name; rm -f $P.*; SEEN=()
  topo
  local TRACE="strace -f -ttt -T -e trace=socket,bind,sendto,sendmsg,recvfrom,recvmsg"
  quiet "ip netns exec server $TRACE -o $P.server.strace $QBIN/qecho_server $CERTDIR 2>$P.server.log"
  sleep 1
  quiet "ip netns exec client tcpdump -i eth0 -n -l -tt --immediate-mode 'udp port 9000 or icmp' > $P.cap-client.txt 2>/dev/null"
  quiet "ip netns exec server tcpdump -i eth0 -n -l -tt --immediate-mode 'udp port 9000 or icmp' > $P.cap-server.txt 2>/dev/null"
  sleep 2
  mkfifo $P.in.fifo; exec 9<>$P.in.fifo
  quiet "ip netns exec client $TRACE -o $P.client.strace $QBIN/qecho_client 10.0.2.2:9000 10.0.1.2:0 < $P.in.fifo > $P.client.out 2>$P.client.log"
  sleep 2
  echo hello > $P.in.fifo
  sleep 2
  local f; for f in $P.client.strace $P.server.strace $P.cap-client.txt $P.cap-server.txt $P.server.log $P.client.log; do skip $f; done
  note "步骤 $name：连接已建好，hello 已经收发过一次。"
  cmd "uname -r"
  cmd "cat $P.client.out"
  note "到现在为止服务端的记录(新连接、连接 ID 表)"
  printf '$ cat server.log   # (到现在为止)\n' >> "$LOG"; cat $P.server.log >> "$LOG"
  printf '$ cat client.log   # (到现在为止)\n' >> "$LOG"; cat $P.client.log >> "$LOG"
  cmd "ip netns exec client ss -uanp"
  local NB; NB=$(wc -l < $P.cap-server.txt)
  note "换地址：加上 10.0.1.3、删掉 10.0.1.2"
  nowl
  local TA; TA=$(rt)
  readdr
  cmd "ip netns exec client ss -uanp"
  note "往客户端送迁移命令"
  nowl
  local TCMD; TCMD=$(rt)
  cmd "echo '!migrate 10.0.1.3:0' > $P.in.fifo"
  local i ok=0
  for i in $(seq 1 150); do
    grep -q 'MIGRATE ok\|MIGRATE-ERR\|FailedValidation' $P.client.log && { ok=1; break; }
    sleep 0.1
  done
  sleep 1
  note "送迁移命令之后客户端的记录"
  new $P.client.log
  note "送迁移命令之后服务端的记录"
  new $P.server.log
  note "迁移完成(或失败)之后，再送一行 are you there"
  nowl
  local TW; TW=$(rt)
  cmd "echo are you there > $P.in.fifo"
  for i in $(seq 1 200); do
    grep -q 'echo: are you there' $P.client.out && break
    sleep 0.1
  done
  local TE; TE=$(rt)
  sleep 3
  cmd "cat $P.client.out"
  note "最后客户端的记录"
  new $P.client.log
  note "最后服务端的记录"
  new $P.server.log
  note "client 网卡上的包"
  new $P.cap-client.txt
  note "server 网卡上的包"
  new $P.cap-server.txt
  cmd "ip netns exec client ss -uanp"
  note "客户端的系统调用"
  new $P.client.strace
  note "服务端的系统调用"
  new $P.server.strace

  local echo_ok=0; grep -q 'echo: are you there' $P.client.out && echo_ok=1
  local echo_ts; echo_ts=$(awk '/ RX stream=.*are you there/{print $1; exit}' $P.client.log)
  sumline "$name.echo_returned" "$echo_ok"
  if [ -n "$echo_ts" ]; then
    sumline "$name.ms_from_migrate_command_to_echo" "$(ms $TCMD $echo_ts)"
    sumline "$name.ms_from_line_write_to_echo" "$(ms $TW $echo_ts)"
  else
    sumline "$name.ms_from_migrate_command_to_echo" none
    sumline "$name.ms_from_line_write_to_echo" none
  fi
  local mts; mts=$(awk '/ MIGRATE ok/{print $1; exit}' $P.client.log)
  [ -n "$mts" ] && sumline "$name.ms_from_migrate_command_to_MIGRATE_ok" "$(ms $TCMD $mts)" || sumline "$name.ms_from_migrate_command_to_MIGRATE_ok" none
  sumline "$name.server_nic_src_before_readdr" "$(awk -v b=$TA '$1<b && $2=="IP"{s=$3; c[s]++} END{for(k in c) printf "%s:%d ",k,c[k]; printf "\n"}' $P.cap-server.txt)"
  sumline "$name.server_nic_src_after_readdr" "$(awk -v b=$TA '$1>b && $2=="IP"{s=$3; c[s]++} END{for(k in c) printf "%s:%d ",k,c[k]; printf "\n"}' $P.cap-server.txt)"
  sumline "$name.server_PKT_records(src,dcid,on_change)" "$(grep ' PKT conn' $P.server.log | sed 's/^\([0-9.]*\) PKT conn#\([0-9]*\) from=\([^ ]*\) dcid=\([0-9a-f]*\).*/\1 from=\3 dcid=\4/' | tr '\n' ';')"
  sumline "$name.client_dcid_before" "$(awk '/ ESTABLISHED/{for(i=1;i<=NF;i++) if($i ~ /^dcid=/) print substr($i,6); exit}' $P.client.log)"
  sumline "$name.client_dcid_after_migrate" "$(awk '/ MIGRATE ok/{for(i=1;i<=NF;i++) if($i=="dcid=") print $(i+1); else if($i ~ /^dcid=/) print substr($i,6); exit}' $P.client.log | tail -1)"
  sumline "$name.client_ACTIVE_DCID_changes" "$(grep 'ACTIVE-DCID' $P.client.log | cut -d' ' -f1,4- | tr '\n' ';')"
  sumline "$name.server_new_connections" "$(grep -c ' NEW conn#' $P.server.log)"
  sumline "$name.server_table_keys_last_dump" "$(grep ' TABLE now conn#\| TABLE after-new conn#' $P.server.log | tail -1)"
  sumline "$name.path_events" "$(grep -h ' PATH ' $P.server.log $P.client.log | sed 's/ conn#[0-9]*//' | tr '\n' ';')"
  sumline "$name.times_TA_TCMD_TW_TE" "$TA $TCMD $TW $TE"

  exec 9>&-
  pkill -x qecho_client 2>/dev/null; pkill -x qecho_server 2>/dev/null; pkill -x tcpdump 2>/dev/null
  sleep 0.5
  for n in client router server; do ip netns del $n; done
  echo "$name done: $(wc -l < $LOG) lines"
}

step_tcp
step_quic
echo "summary:"; cat "$SUM"
