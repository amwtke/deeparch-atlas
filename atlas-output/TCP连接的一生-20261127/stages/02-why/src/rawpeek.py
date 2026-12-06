#!/usr/bin/env python3
"""不经过端口，直接向内核要"这台机器收到的所有 UDP 包"(原始套接字，需要 root)。
收到一个就打印出来然后退出；3 秒没收到也退出。
用法：python3 rawpeek.py 名字"""
import socket, struct, sys
s = socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_UDP)
s.settimeout(3)
try:
    pkt, src = s.recvfrom(2048)
except socket.timeout:
    print(f"[{sys.argv[1]}] 3 秒内没有收到任何 UDP 包", flush=True)
    sys.exit(0)
ihl = (pkt[0] & 15) * 4                            # IP 头的长度
sport, dport = struct.unpack("!HH", pkt[ihl:ihl + 4])
print(f"[{sys.argv[1]}] 收到 {src[0]}:{sport} 发往端口 {dport} 的包，内容 {pkt[ihl + 8:]!r}", flush=True)
