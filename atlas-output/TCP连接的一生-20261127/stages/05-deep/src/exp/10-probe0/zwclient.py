#!/usr/bin/env python3
# 发送端：连上去，一口气写 N 字节（每次 64 KiB，每写完一次记一行），写完后关写端，等对方关连接。
# 用法：python3 zwclient.py <端口> <字节数> <最长秒数>
import socket, sys, time

port, size, limit = int(sys.argv[1]), int(sys.argv[2]), float(sys.argv[3])
s = socket.socket()
s.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 262144)
s.settimeout(limit)
s.connect(("10.0.2.2", port))
print("connected t=%.6f" % time.monotonic(), flush=True)
chunk = b"x" * 65536
sent = 0
while sent < size:
    n = min(len(chunk), size - sent)
    s.sendall(chunk[:n])
    sent += n
    print("sent=%d t=%.6f" % (sent, time.monotonic()), flush=True)
s.shutdown(socket.SHUT_WR)
print("write_done t=%.6f" % time.monotonic(), flush=True)
try:
    while s.recv(4096):
        pass
except socket.timeout:
    print("wait_eof_timeout", flush=True)
print("done t=%.6f" % time.monotonic(), flush=True)
