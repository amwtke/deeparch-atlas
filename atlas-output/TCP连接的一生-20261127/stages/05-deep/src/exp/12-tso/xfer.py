#!/usr/bin/env python3
"""传大量数据的小程序，只用标准库。
  python3 xfer.py listen 端口
  python3 xfer.py send 地址 端口 总共多少MiB 最多跑几秒
两边都打印 key=value 行：字节数、用时(time.monotonic)、本进程的用户态 / 内核态 CPU 时间。
发送方到时间(或写够)就停，shutdown 后等对方关连接，这样用时包含"对方全部收下"。
"""
import resource
import socket
import sys
import time

CHUNK = 1 << 20


def cpu():
    r = resource.getrusage(resource.RUSAGE_SELF)
    return r.ru_utime, r.ru_stime


def report(d):
    for k, v in d.items():
        print(f"{k}={v}", flush=True)


mode = sys.argv[1]
if mode == "listen":
    port = int(sys.argv[2])
    ls = socket.socket()
    ls.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    ls.bind(("", port))
    ls.listen(1)
    ls.settimeout(60)
    c, _ = ls.accept()
    c.settimeout(60)
    buf = bytearray(256 * 1024)
    t0, total, calls = time.monotonic(), 0, 0
    while True:
        n = c.recv_into(buf)
        if n == 0:
            break
        total += n
        calls += 1
    t1 = time.monotonic()
    u, s = cpu()
    c.close()
    report({"bytes": total, "secs": f"{t1 - t0:.3f}", "recv_calls": calls,
            "utime": f"{u:.2f}", "stime": f"{s:.2f}"})
elif mode == "send":
    host, port = sys.argv[2], int(sys.argv[3])
    want = int(sys.argv[4]) * (1 << 20)
    maxsecs = float(sys.argv[5])
    c = socket.socket()
    c.connect((host, port))
    mss = c.getsockopt(socket.IPPROTO_TCP, socket.TCP_MAXSEG)
    buf = memoryview(bytearray(CHUNK))
    sent, calls = 0, 0
    t0 = time.monotonic()
    deadline = t0 + maxsecs
    while sent < want and time.monotonic() < deadline:
        c.sendall(buf)
        sent += CHUNK
        calls += 1
    c.shutdown(socket.SHUT_WR)
    c.settimeout(20)
    try:
        while c.recv(4096):
            pass
    except socket.timeout:
        pass
    t1 = time.monotonic()
    u, s = cpu()
    c.close()
    report({"bytes": sent, "secs": f"{t1 - t0:.3f}", "send_calls": calls, "mss": mss,
            "capped": int(sent < want), "utime": f"{u:.2f}", "stime": f"{s:.2f}"})
else:
    sys.exit("mode?")
