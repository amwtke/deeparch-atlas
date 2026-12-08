#!/usr/bin/env python3
# 在某个网络命名空间里读 /proc/net/netstat 和 /proc/net/snmp，按"名字=数值"打印几个重发相关的计数。
# 命名空间是新建的，计数从 0 开始，所以直接读就是这一步的总数。
import sys
WANT = {
    "TcpExt": ["TCPFastRetrans", "TCPSlowStartRetrans", "TCPTimeouts", "TCPLossProbes",
               "TCPLossProbeRecovery", "TCPSackRecovery", "TCPRenoRecovery",
               "TCPLostRetransmit", "TCPSpuriousRTOs", "TCPDSACKUndo", "TCPLossUndo",
               "TCPSackFailures", "TCPLossFailures", "TCPSACKReorder"],
    "Tcp": ["OutSegs", "RetransSegs", "InSegs"],
}
vals = {}
for path in ("/proc/net/netstat", "/proc/net/snmp"):
    lines = open(path).read().splitlines()
    for i in range(0, len(lines) - 1, 2):
        h, v = lines[i].split(), lines[i + 1].split()
        if h[0] != v[0]:
            continue
        sect = h[0].rstrip(":")
        for k, x in zip(h[1:], v[1:]):
            vals[(sect, k)] = int(x)
for sect, names in WANT.items():
    for n in names:
        print("%s=%s" % (n, vals.get((sect, n), "NA")))
