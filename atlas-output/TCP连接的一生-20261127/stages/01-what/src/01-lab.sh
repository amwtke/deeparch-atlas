#!/bin/bash
# 第一篇的全部实验。在一台 Linux 虚拟机里以 root 运行：
#   mkdir -p /lab && cp echo_server.c echo_client.c burst_client.c 01-lab.sh /lab && cd /lab && bash 01-lab.sh
# 需要：gcc、strace、tcpdump、iproute2、ping。
# 每一步写一个日志 logs/Sxx-*.log。日志里三种行：
#   "$ " 开头 = 实际执行的命令；"# " 开头 = 脚本加的说明；其余 = 命令的原始输出。
set -u
cd /lab || exit 2
LOGDIR=/lab/logs; OUT=out
rm -rf "$LOGDIR" "$OUT"; mkdir -p "$LOGDIR" "$OUT"
export LC_ALL=C

note() { printf '# %s\n' "$*" >> "$LOG"; }
cmd()  { printf '$ %s\n' "$*" >> "$LOG"; eval "$*" >> "$LOG" 2>&1; }
# 后台启动一个长时间运行的命令（日志里记成 "$ 命令 &"）
bg()   { printf '$ %s &\n' "$*" >> "$LOG"; eval "$* 9<&- &"; }
begin() { LOG="$LOGDIR/$1.log"; : > "$LOG"; }
now()  { cmd "date +%H:%M:%S.%N"; }
# 只打印某个输出文件里上次之后新增的行（文件末尾若没有换行就补一个，方便看）
declare -A SEEN
new() {
  local f=$1 from=$(( ${SEEN[$1]:-0} + 1 ))
  printf '$ tail -n +%d %s\n' "$from" "$f" >> "$LOG"
  tail -n +"$from" "$f" | sed -e '$a\' >> "$LOG"
  SEEN[$f]=$(wc -l < "$f")
}
TRACE="strace -tt -T -e trace=socket,bind,listen,accept,connect,read,write,close"

# ---------- 清理上一次留下的东西 ----------
pkill -x echo_server 2>/dev/null; pkill -x echo_client 2>/dev/null; pkill -x tcpdump 2>/dev/null
for n in client router server; do ip netns del $n 2>/dev/null; done
sleep 0.5

# ---------- S00 环境 ----------
begin S00-env
cmd "uname -sr"
cmd "grep PRETTY_NAME /etc/os-release"
cmd "gcc --version | head -1"
cmd "strace -V | head -1"
cmd "tcpdump --version 2>&1 | head -1"
cmd "ss -V"
note "编译三个程序。-static 是为了让 strace 的输出里没有加载动态库的那些 read / close"
cmd "gcc -O1 -static -o echo_server echo_server.c"
cmd "gcc -O1 -static -o echo_client echo_client.c"
cmd "gcc -O1 -static -o burst_client burst_client.c"

# ---------- S01 三台机器 ----------
begin S01-topology
note "用三个网络命名空间当三台机器：client、router、server。每个都有自己的网卡、IP 和路由表"
cmd "ip netns add client"
cmd "ip netns add router"
cmd "ip netns add server"
note "两根虚拟网线：client 的 eth0 接 router 的 eth-c；server 的 eth0 接 router 的 eth-s"
cmd "ip link add eth0 netns client type veth peer name eth-c netns router"
cmd "ip link add eth0 netns server type veth peer name eth-s netns router"
note "配 IP：client 在 10.0.1.0/24 网段，server 在 10.0.2.0/24 网段，router 两边各占一个地址"
cmd "ip -n client addr add 10.0.1.2/24 dev eth0"
cmd "ip -n router addr add 10.0.1.1/24 dev eth-c"
cmd "ip -n router addr add 10.0.2.1/24 dev eth-s"
cmd "ip -n server addr add 10.0.2.2/24 dev eth0"
for pair in "client eth0" "client lo" "router eth-c" "router eth-s" "router lo" "server eth0" "server lo"; do
  set -- $pair; ip -n "$1" link set "$2" up
done
note "(七块网卡已用 ip link set ... up 启用，命令从略)"
note "client 和 server 各加一条默认路由：不在本网段的包，都交给 router"
cmd "ip -n client route add default via 10.0.1.1"
cmd "ip -n server route add default via 10.0.2.1"
note "让 router 肯转发不是发给自己的包"
cmd "ip netns exec router sysctl -w net.ipv4.ip_forward=1"
sleep 3
note "三台机器各自的网卡和地址"
cmd "ip -n client -br addr"
cmd "ip -n router -br addr"
cmd "ip -n server -br addr"

# ---------- S02 每一层各管什么 ----------
begin S02-layers
note "1. IP 层：查路由表，决定下一步交给谁"
cmd "ip -n client route"
cmd "ip -n client route get 10.0.2.2"
cmd "ip -n router route"
cmd "ip -n router route get 10.0.2.2"
note "从 client ping server。留意 ttl：发出时是 64，每经过一台路由器减 1"
cmd "ip netns exec client ping -c 2 10.0.2.2"
note "2. 端口：客户端的端口由内核从这个范围里临时挑一个"
cmd "sysctl net.ipv4.ip_local_port_range"
note "3. 给程序和管理员留的可调参数"
cmd "sysctl net.ipv4.tcp_rmem net.ipv4.tcp_wmem"
cmd "sysctl -a 2>/dev/null | grep -c '^net\.ipv4\.tcp_'"

# ---------- S03 服务端等连接 ----------
begin S03-listen
note "在 server 这台机器上启动服务端，用 strace 记下它做的系统调用"
bg "ip netns exec server $TRACE -o $OUT/server.strace ./echo_server"
sleep 1
SPID=$(pgrep -x echo_server)
note "服务端到目前为止做了哪些系统调用(最后一行没有返回值：它停在 accept 里等)"
new $OUT/server.strace
note "server 这台机器上处于监听状态的 TCP socket"
cmd "ip netns exec server ss -ltnp"
note "服务端进程打开的文件描述符(进程号 $SPID)"
cmd "ls -l /proc/$SPID/fd"

# ---------- S04 一次收发，三处同时看 ----------
begin S04-echo
note "三处抓包：client 的网卡、router 朝 client 的网卡、server 的网卡"
bg "ip netns exec client tcpdump -i eth0 -n -l --immediate-mode tcp port 9000 > $OUT/cap-client.txt 2>/dev/null"
bg "ip netns exec router tcpdump -i eth-c -n -l --immediate-mode tcp port 9000 > $OUT/cap-router.txt 2>/dev/null"
bg "ip netns exec server tcpdump -i eth0 -n -l --immediate-mode tcp port 9000 > $OUT/cap-server.txt 2>/dev/null"
sleep 2
note "客户端的标准输入接到一个管道上，这样脚本可以在想要的时刻往里送一行字"
cmd "mkfifo $OUT/in.fifo"
exec 9<>$OUT/in.fifo
bg "ip netns exec client $TRACE -o $OUT/client.strace ./echo_client 10.0.2.2 < $OUT/in.fifo > $OUT/client.out"
sleep 1
note "送进去一行 hello(连同换行一共 6 个字节)"
cmd "echo hello > $OUT/in.fifo"
sleep 1
note "客户端打印了什么"
cmd "cat $OUT/client.out"
note "视角一：客户端程序做的系统调用"
new $OUT/client.strace
note "视角一：服务端程序新增的系统调用"
new $OUT/server.strace
note "视角二：router 上看到的包(它在两台机器中间)"
new $OUT/cap-router.txt
CPID=$(pgrep -x echo_client)

# ---------- S05 内核里的那份记录 ----------
begin S05-record
note "连接还开着。分别到三台机器上列出 TCP 连接"
cmd "ip netns exec client ss -tn"
cmd "ip netns exec server ss -tn"
cmd "ip netns exec router ss -tan"
note "客户端进程的 3 号文件描述符指向什么(进程号 $CPID)"
cmd "ls -l /proc/$CPID/fd/3"
note "让 ss 把 client 这一端的记录打印得详细一些(-m 缓冲区，-i TCP 内部数值)"
cmd "ip netns exec client ss -tnmi"
note "server 这一端的记录"
cmd "ip netns exec server ss -tnmi"
note "内核里登记的协议(在 server 这台机器上看)：名字、每个 socket 对象占多少字节、当前有几个"
cmd "ip netns exec server awk '{print \$1, \$2, \$3}' /proc/net/protocols | column -t"

# ---------- S06 断网 30 秒 ----------
begin S06-outage
# 把 client / server 两处抓包的"已看到"位置推到当前：这一步只看断网期间新增的包
SEEN[$OUT/cap-client.txt]=$(wc -l < $OUT/cap-client.txt)
SEEN[$OUT/cap-server.txt]=$(wc -l < $OUT/cap-server.txt)
note "连接已经建好，客户端和服务端都没动。现在让 router 停止转发：两台机器之间的包全部被丢掉"
now
cmd "ip netns exec router sysctl -w net.ipv4.ip_forward=0"
T0=$(date +%s.%N)
sleep 10
note "断网第 10 秒：往客户端送一行 are you there(14 个字节)"
now
cmd "echo are you there > $OUT/in.fifo"
sleep 2
note "客户端的系统调用：write 返回了吗"
new $OUT/client.strace
note "两端的连接记录还在不在(client 端多打印一些内部数值)"
cmd "ip netns exec client ss -tni"
cmd "ip netns exec server ss -tn"
# 等到距离断网开始满 30 秒
sleep $(echo "30 - ($(date +%s.%N) - $T0)" | bc -l)
note "断网满 30 秒：恢复转发"
now
cmd "ip netns exec router sysctl -w net.ipv4.ip_forward=1"
for i in $(seq 1 1200); do
  [ "$(wc -l < $OUT/client.out)" -ge 2 ] && break
  sleep 0.1
done
note "客户端收到回声了，现在的时间"
now
sleep 1
cmd "cat $OUT/client.out"
note "客户端的系统调用：read 是什么时候返回的"
new $OUT/client.strace
note "client 网卡上这段时间的包(发出去的都能在这里看到)"
new $OUT/cap-client.txt
note "server 网卡上这段时间的包(真正送到的才会在这里出现)"
new $OUT/cap-server.txt
note "服务端的系统调用"
new $OUT/server.strace

# ---------- S07 关闭 ----------
begin S07-close
SEEN[$OUT/cap-router.txt]=$(wc -l < $OUT/cap-router.txt)
note "让客户端的标准输入结束(相当于在键盘上按 Ctrl-D)，客户端会调用 close"
now
cmd "exec 9>&-"
sleep 1
note "客户端新增的系统调用"
new $OUT/client.strace
note "服务端新增的系统调用"
new $OUT/server.strace
note "router 上看到的包"
new $OUT/cap-router.txt
note "关闭之后，两台机器上还有没有这条连接的记录"
cmd "ip netns exec client ss -tan"
cmd "ip netns exec server ss -tan"

# ---------- S08 字节流：三次 write，一次 read ----------
begin S08-stream
pkill -x echo_server; sleep 1
SEEN[$OUT/cap-router.txt]=$(wc -l < $OUT/cap-router.txt)
note "重新启动服务端，这次带参数 1：接受连接后先睡 1 秒再开始读"
bg "ip netns exec server $TRACE -o $OUT/server2.strace ./echo_server 1"
sleep 1
note "客户端连续 write 三次，每次 2 个字节：ab、cd、ef"
cmd "ip netns exec client $TRACE -o $OUT/burst.strace ./burst_client 10.0.2.2"
sleep 1
note "客户端的系统调用"
new $OUT/burst.strace
note "router 上看到的包"
new $OUT/cap-router.txt
note "服务端的系统调用"
new $OUT/server2.strace

# ---------- 收尾 ----------
pkill -x echo_server; pkill -x tcpdump
sleep 0.5
for n in client router server; do ip netns del $n; done
echo "done: $(ls $LOGDIR | wc -l) logs"
