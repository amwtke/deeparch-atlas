#!/bin/bash
# 实验 10：零窗口探测定时器。复制到虚拟机的 /lab/deep/10/ 里运行：
#   mkdir -p /lab/deep/10 && cp * /lab/deep/10 && cd /lab/deep/10 && bash run.sh base   (或 mod)
# 需要：python3、iproute2(ip / ss / nstat)、nftables。整套大约 1~2 分钟。
set -u
cd "$(dirname "$0")" || exit 2
LABEL=${1:-base}
mkdir -p logs
export LC_ALL=C
echo "== probe0 $LABEL $(uname -r)"

setup() {
  pkill -x python3 2>/dev/null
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
  ip netns exec router sysctl -q -w net.ipv4.ip_forward=1
  # 两段链路各加 10 毫秒延迟，往返约 40 毫秒
  ip netns exec router tc qdisc add dev eth-s root netem delay 10ms
  ip netns exec router tc qdisc add dev eth-c root netem delay 10ms
  sleep 2
  ip netns exec client ping -c 1 -q 10.0.2.2 > /dev/null
}

setup
# 整套的时间上限：drive.py 里最多约 30 + 0.5 + 60 秒，这里再加一道保险
timeout 480 python3 drive.py "$LABEL"
rc=$?
echo "drive.py exit=$rc"

for n in client server; do ip netns exec $n ss -K -t > /dev/null 2>&1; done
for n in client router server; do ip netns del $n 2>/dev/null; done
echo "== summary ($LABEL)"
cat "logs/$LABEL-summary.txt"
