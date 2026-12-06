#!/usr/bin/env python3
"""对照用：用内核的 TCP 传 6 个字节。
  python3 tcpone.py listen          在 9000 端口等一个连接，收一次数据就关
  python3 tcpone.py send 对方地址   连过去，发 6 个字节 "hello\\n"，然后关
"""
import socket
import sys
import time

if sys.argv[1] == "listen":
    ls = socket.socket()
    ls.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    ls.bind(("", 9000))
    ls.listen(1)
    c, _ = ls.accept()
    time.sleep(0.5)                 # 故意晚一点再读：确认是内核回的，不等程序读
    print(f"[接收方] 读到 {c.recv(100)!r}", flush=True)
    time.sleep(0.5)
    c.close()
else:
    c = socket.create_connection((sys.argv[2], 9000))
    c.sendall(b"hello\n")
    print("[发送方] 用 TCP 发出 6 个字节", flush=True)
    time.sleep(1.5)
    c.close()
