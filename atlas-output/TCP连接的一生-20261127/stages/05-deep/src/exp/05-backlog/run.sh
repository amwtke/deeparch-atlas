#!/bin/bash
# run.sh <base|mod>
#
# 05 backlog：一把锁和待办队列。
# 只用普通 TCP 连接（socket/connect/accept/send/recv/setsockopt）和普通网络配置命令
# （ip、tc、sysctl、ethtool），不造包、不改包。
#
# 做法（想法甲；想法乙没有用，见 notes/05-backlog.md 第二版实验设计）：server 先正常读几秒，让接收缓冲区自己长大、通告出大窗口，client 的
# 拥塞窗口也长大；然后 server 用 setsockopt(SO_RCVBUF) 把接收缓冲区改小，马上进入一次
# 卡住的 recv（用 userfaultfd 让拷贝卡在缺页上），此时连接记录被程序占着。client 手里
# 还是原来的大窗口，会继续合规地发；待办队列的上限却已经按新的小缓冲区算。
#
# 环境变量（都有默认值）：
#   ROUNDS=2      每个场景重复几遍
#   STEPS="check main norto"   跑哪几步：check main norto
#   DELAY_MS=5    router 上给两个方向各加的 netem 延迟（毫秒），0 表示不加
#   RESTORE_RCVBUF=4194304  recv 返回后 server 把 SO_RCVBUF 改回这个值（0 表示不改）
#   RTO_MIN=      client 路由的 rto_min（例如 20s）；空表示不设
#   GSO_OFF=1     client 网卡关 tso/gso（每个包一个 MSS）
#   RATE_MBIT=400 router 发往 server 方向的限速（Mbit/s），只在 DELAY_MS 不为 0 时生效
set -u
TAG="${1:-base}"
ROUNDS="${ROUNDS:-2}"
STEPS="${STEPS:-check main norto}"
DELAY_MS="${DELAY_MS:-5}"
RATE_MBIT="${RATE_MBIT:-400}"
GSO_OFF="${GSO_OFF:-1}"
RTO_MIN="${RTO_MIN:-}"
RESTORE_RCVBUF="${RESTORE_RCVBUF:-4194304}"

LOGDIR=/lab/deep/05/logs
mkdir -p "$LOGDIR"
export LC_ALL=C
cd "$(dirname "$0")"

C="ip netns exec client"
R="ip netns exec router"
S="ip netns exec server"
PORT=9000
SUMMARY="$LOGDIR/${TAG}-summary.txt"
: > "$SUMMARY"

note() { printf '# %s\n' "$*" >> "$LOG"; }
cmd()  { printf '$ %s\n' "$*" >> "$LOG"; eval "$*" >> "$LOG" 2>&1; }
begin() { LOG="$LOGDIR/${TAG}-$1.log"; : > "$LOG"; echo "== $1 $(date +%T)"; }
sum() { echo "$1=$2" >> "$SUMMARY"; }

cleanup() {
    pkill -x stuck_reader 2>/dev/null
    pkill -x bpftrace 2>/dev/null
    pkill -f "tcp_client[.]py" 2>/dev/null
    for n in client server; do ip netns exec "$n" ss -K -t > /dev/null 2>&1; done
    for n in client router server; do ip netns del "$n" 2>/dev/null; done
}
trap cleanup EXIT

setup() {
    pkill -x stuck_reader 2>/dev/null; pkill -x bpftrace 2>/dev/null; pkill -f "tcp_client[.]py" 2>/dev/null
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
    # RTO_MIN 不为空时，client 去 server 的路由上设最小重发超时，让"没有 ACK"本身不触发超时重发
    if [ -n "$RTO_MIN" ]; then
        ip -n client route add 10.0.2.0/24 via 10.0.1.1 rto_min $RTO_MIN
    fi
    $R sysctl -q -w net.ipv4.ip_forward=1
    # eth-s 是 router 发往 server 的方向：加延迟并限速，让发送方的速度低于 server 读的速度，
    # 正常读的时候接收队列保持接近空；eth-c 是返回方向，只加延迟。
    if [ "$DELAY_MS" != "0" ]; then
        $R tc qdisc add dev eth-c root netem delay ${DELAY_MS}ms limit 100000
        $R tc qdisc add dev eth-s root netem delay ${DELAY_MS}ms rate ${RATE_MBIT}mbit limit 100000
    fi
    # 发送方网卡关掉分段卸载，让每个包只有一个 MSS 大小（不然在 veth 上是几万字节的大包，
    # 一个包就跨过上限，看不出上限的位置）。普通网络配置，不改包的内容。
    if [ "$GSO_OFF" = "1" ]; then
        $C ethtool -K eth0 tso off gso off > /dev/null 2>&1
    fi
    sleep 2
    $C ping -c 1 -q 10.0.2.2 > /dev/null
}

# scenario <步骤名> <phase1秒> <小缓冲区字节(0=不改)> <hold秒> <after秒> [client: switch_sec small_bytes]
# 跑一遍并把现象写进当前日志；结果量放进 $SUMMARY，键名前缀是 <步骤名>。
scenario() {
    local name=$1 p1=$2 small=$3 hold=$4 after=$5; shift 5
    local total=$(( p1 + hold + after + 4 ))
    local W=/tmp/05-work; mkdir -p $W; rm -f $W/*
    setup
    note "场景 $name: phase1=${p1}s 小缓冲区=${small} hold=${hold}s after=${after}s 延迟=${DELAY_MS}ms client额外参数=$*"
    note "pre: server 命名空间 sysctl"
    cmd "$S sysctl net.ipv4.tcp_rmem net.ipv4.tcp_wmem net.ipv4.tcp_moderate_rcvbuf"
    bpftrace probe.bt > $W/probe.out 2>&1 &
    local BPF=$!
    for i in $(seq 1 60); do grep -q "probe ready" $W/probe.out 2>/dev/null && break; sleep 0.5; done
    $S ./stuck_reader $PORT $p1 $small $hold $after $RESTORE_RCVBUF > $W/server.out 2>&1 &
    local SRV=$!
    sleep 1
    $C python3 ./tcp_client.py 10.0.2.2 $PORT $total "$@" > $W/client.out 2>&1 &
    local CLI=$!

    sleep $(( p1 + 1 ))
    note "phase1 结束前后: client ss -ti（拥塞窗口、对方窗口）"
    cmd "$C ss -tin dst 10.0.2.2"
    sleep 2
    note "卡住期间: server 进程状态"
    cmd "cat /proc/$SRV/wchan; echo; cat /proc/$SRV/stack | head -12"
    cmd "grep -E 'State|voluntary' /proc/$SRV/status"
    note "卡住期间: server ss -tm（skmem 里 r=接收队列 rb=接收缓冲上限 bl=待办队列字节）"
    cmd "$S ss -tmin sport = :$PORT"
    note "卡住期间: client ss -ti"
    cmd "$C ss -tin dst 10.0.2.2"
    note "卡住期间: server nstat"
    cmd "$S nstat -az TcpExtTCPBacklogDrop TcpExtTCPBacklogCoalesce TcpExtTCPRcvQDrop TcpExtTCPRcvCollapsed"
    sleep $(( hold - 3 + 3 ))
    note "放手后约 3 秒: server ss -tm"
    cmd "$S ss -tmin sport = :$PORT"
    note "放手后约 3 秒: client ss -ti"
    cmd "$C ss -tin dst 10.0.2.2"
    note "放手后约 3 秒: server nstat 全部非零计数"
    cmd "$S nstat -a"
    wait $SRV
    sleep 1
    note "server 程序输出"
    cat $W/server.out >> $LOG
    note "client 程序输出"
    cat $W/client.out >> $LOG
    kill -INT $BPF 2>/dev/null; wait $BPF 2>/dev/null
    note "bpftrace 输出（S=每 200 次采样；FIRSTDROP=第一次丢；RELEASE=放手后处理待办（__release_sock）的耗时；RESULT=汇总）"
    cat $W/probe.out >> $LOG
    note "结束后 nstat（server 命名空间）"
    cmd "$S nstat -az TcpExtTCPBacklogDrop TcpExtTCPBacklogCoalesce TcpExtTCPRcvQDrop TcpExtTCPRcvCollapsed TcpExtTCPTimeouts"
    note "结束后 nstat（server 命名空间，全部非零计数）"
    cmd "$S nstat -a"
    note "结束后 nstat（client 命名空间，全部非零计数）"
    cmd "$C nstat -a"
    note "结束后 nstat（client 命名空间，发送方的重发）"
    cmd "$C nstat -az TcpRetransSegs TcpExtTCPLostRetransmit TcpExtTCPFastRetrans TcpExtTCPTimeouts TcpExtTCPSlowStartRetrans"

    local drop coal retr
    drop=$($S nstat -az TcpExtTCPBacklogDrop | awk '/TcpExtTCPBacklogDrop/{print $2}')
    coal=$($S nstat -az TcpExtTCPBacklogCoalesce | awk '/TcpExtTCPBacklogCoalesce/{print $2}')
    retr=$($C nstat -az TcpRetransSegs | awk '/TcpRetransSegs/{print $2}')
    sum "${name}_BacklogDrop" "${drop:-NA}"
    sum "${name}_BacklogCoalesce" "${coal:-NA}"
    sum "${name}_client_RetransSegs" "${retr:-NA}"
    local res; res=$(grep '^RESULT' $W/probe.out | tail -1)
    for kv in $res; do case $kv in all_calls=*|all_drops=*|hold_calls=*|hold_drops=*|hold_maxlen=*|hold_maxrmem=*|hold_rcvbuf=*|hold_sndbuf=*|hold_limit=*) sum "${name}_probe_${kv%%=*}" "${kv#*=}";; esac; done
    local fd; fd=$(grep '^FIRSTDROP' $W/probe.out | head -1)
    for kv in $fd; do case $kv in n=*|len=*|rmem=*|len+rmem=*|truesize=*|limit=*) sum "${name}_firstdrop_${kv%%=*}" "${kv#*=}";; esac; done
    local rel; rel=$(grep '^RELEASE' $W/probe.out | head -1)
    for kv in $rel; do case $kv in backlog_len_at_entry=*|duration_us=*) sum "${name}_release_${kv%%=*}" "${kv#*=}";; esac; done
    for c in TcpExtTCPRcvQDrop TcpExtTCPOFODrop TcpExtPruneCalled TcpExtRcvPruned TcpExtTCPRcvCollapsed; do
        sum "${name}_server_$c" "$($S nstat -az $c | awk -v k=$c '$1==k{print $2}')"
    done
    sum "${name}_client_TCPTimeouts" "$($C nstat -az TcpExtTCPTimeouts | awk '/TcpExtTCPTimeouts/{print $2}')"
    for k in $(seq 1 $after); do
        sum "${name}_after_s${k}_bytes" "$(grep "after second $k:" $W/server.out | awk '{print $6}')"
    done
    sum "${name}_server_recv_returned" "$(grep -o 'recv returned [-0-9]*' $W/server.out | awk '{print $3}')"
    sum "${name}_server_rcvbuf_phase1" "$(grep -o 'SO_RCVBUF=[0-9]*' $W/server.out | head -1 | cut -d= -f2)"
    cleanup
}

begin "00-prep"
note "uname -r"; cmd "uname -r"
cmd "gcc -O2 -Wall -o stuck_reader stuck_reader.c -lpthread"
cmd "python3 --version"
cmd "bpftrace --version"
cmd "free -m"
sum tag "$TAG"
sum kernel "$(uname -r)"

if [[ " $STEPS " == *" check "* ]]; then
  for r in $(seq 1 $ROUNDS); do
    begin "01-check-r$r"
    note "uname -r"; cmd "uname -r"
    note "第一步：证明 recv 卡住期间到的包进了 tcp_add_backlog。不改接收缓冲区，只看计数。"
    scenario "check_r$r" 3 0 8 3
  done
fi

if [[ " $STEPS " == *" main "* ]]; then
  for r in $(seq 1 $ROUNDS); do
    begin "02-main-r$r"
    note "uname -r"; cmd "uname -r"
    note "第二、三步：正常读 3 秒让窗口长大，再把 SO_RCVBUF 改成 4096，进入卡住的 recv，卡 8 秒"
    scenario "main_r$r" 3 4096 8 10
  done
fi

if [[ " $STEPS " == *" norto "* ]]; then
  for r in $(seq 1 $ROUNDS); do
    begin "03-norto-r$r"
    note "uname -r"; cmd "uname -r"
    note "同第二步，但 client 去 server 的路由上设 rto_min 20s，这样卡住期间没有 ACK 不会引发超时重发；之后的重发就是丢包造成的。放手后观察 25 秒"
    RTO_MIN=20s scenario "norto_r$r" 3 4096 8 25
  done
fi
echo "done: $TAG, summary -> $SUMMARY"
