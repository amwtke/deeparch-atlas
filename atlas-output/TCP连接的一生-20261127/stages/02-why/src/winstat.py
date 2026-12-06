#!/usr/bin/env python3
"""读 tcpdump 抓下来的文件，统计接收方在确认包里报的"还能收多少"。
用法：python3 winstat.py 抓包文件
只认本实验的包：以太网 + IPv4 + UDP，UDP 内容开头是 9 字节包头(类型 1、编号 4、窗口 4)。
"""
import collections
import struct
import sys

HDR = struct.Struct("!cII")
raw = open(sys.argv[1], "rb").read()
magic = raw[:4]
if magic in (b"\xd4\xc3\xb2\xa1", b"\x4d\x3c\xb2\xa1"):
    E = "<"
elif magic in (b"\xa1\xb2\xc3\xd4", b"\xa1\xb2\x3c\x4d"):
    E = ">"
else:
    sys.exit("不是 tcpdump 的抓包文件")

wins = []
pos = 24                                              # 文件头 24 字节
while pos + 16 <= len(raw):
    _, _, n, _ = struct.unpack(E + "IIII", raw[pos:pos + 16])   # 每个包前面 16 字节：时间、长度
    pkt = raw[pos + 16:pos + 16 + n]
    pos += 16 + n
    ip = pkt[14:]                                     # 跳过以太网头 14 字节
    if len(ip) < 20 or ip[9] != 17:                   # 17 = UDP
        continue
    body = ip[(ip[0] & 15) * 4 + 8:]                  # 跳过 IP 头和 UDP 头
    if len(body) < HDR.size:
        continue
    kind, _, win = HDR.unpack(body[:HDR.size])
    if kind == b"A":
        wins.append(win)

if not wins:
    sys.exit("没有抓到确认包")
print(f"确认包 {len(wins)} 个。里面报的\"还能收多少\"：最小 {min(wins)}，最大 {max(wins)}")
c = collections.Counter(wins)
top = max(wins)
print(f"  报 0 的 {c[0]} 个，报 1 ~ {top // 2} 的 {sum(v for k, v in c.items() if 1 <= k <= top // 2)} 个，"
      f"报 {top // 2 + 1} ~ {top - 1} 的 {sum(v for k, v in c.items() if top // 2 < k < top)} 个，报 {top} 的 {c[top]} 个")
