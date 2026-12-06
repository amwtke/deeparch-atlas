#!/usr/bin/env python3
"""模拟一个迟到的旧包：格式和 send.py 第 1 ~ 5 步的数据包完全一样，编号 30，
内容是"上一次传输"的一块。从和发送方相同的地址、相同的端口(5000)发出。
用法：python3 stale.py 对方地址"""
import socket, struct, sys
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
s.bind(("", 5000))
old = b"0030 " + b"OLD-" * 248 + b"OL\n"          # 1000 字节，一看就不是这次的内容
s.sendto(struct.pack("!cII", b"D", 30, 0) + old, (sys.argv[1], 9000))
print("[旧包] 发出 1 个编号 30 的数据包，内容是上一次传输的第 30 块", flush=True)
