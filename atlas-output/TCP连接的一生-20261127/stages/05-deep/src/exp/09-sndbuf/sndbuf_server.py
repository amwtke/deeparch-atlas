#!/usr/bin/env python3
# 只收连接，不读。用法: sndbuf_server.py <地址> <端口> <连接数> <存活秒数>
import socket, sys, time

addr, port, n, life = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), float(sys.argv[4])
ls = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
ls.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
ls.bind((addr, port))
ls.listen(128)
print("LISTEN", addr, port, flush=True)
conns = []
for _ in range(n):
    c, peer = ls.accept()
    conns.append(c)           # 留着引用，一个字节也不读
print("ACCEPTED", len(conns), flush=True)
time.sleep(life)
