#!/usr/bin/env python3
"""对照用：用内核的 TCP 传一个文件。
  python3 tcpxfer.py listen [--rcvbuf 字节] [--rate 每秒读几个字节] 输出文件
  python3 tcpxfer.py send [--sndbuf 字节] [--progress] 文件 对方地址
--rcvbuf 把接收缓冲区定成一个固定的小值(不让内核自动加大)；--rate 模拟"程序读得慢"。
--sndbuf 把发送缓冲区也定成固定的小值；--progress 每过 1 秒打印一行：程序已经把多少字节交给了内核。
"""
import argparse
import socket
import time

p = argparse.ArgumentParser()
p.add_argument("mode", choices=["listen", "send"])
p.add_argument("file")
p.add_argument("host", nargs="?")
p.add_argument("--port", type=int, default=9000)
p.add_argument("--rcvbuf", type=int, default=0)
p.add_argument("--rate", type=int, default=0)
p.add_argument("--sndbuf", type=int, default=0)
p.add_argument("--progress", action="store_true")
a = p.parse_args()

if a.mode == "listen":
    ls = socket.socket()
    ls.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    if a.rcvbuf:
        ls.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, a.rcvbuf)   # 要在 listen 之前设
    ls.bind(("", a.port))
    ls.listen(1)
    c, _ = ls.accept()
    out = open(a.file, "wb")
    t0, total = time.monotonic(), 0
    while True:
        d = c.recv(10000)
        if not d:
            break
        out.write(d)
        total += len(d)
        if a.rate:
            time.sleep(len(d) / a.rate)               # 读得慢：读一点，歇一会儿
    out.close()
    c.close()
    print(f"[TCP 接收方] 读到 {total} 字节，用时 {time.monotonic() - t0:.2f} 秒", flush=True)
else:
    data = open(a.file, "rb").read()
    c = socket.socket()
    if a.sndbuf:
        c.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, a.sndbuf)    # 要在 connect 之前设
    c.connect((a.host, a.port))
    t0 = time.monotonic()
    if not a.progress:
        c.sendall(data)
    else:                                             # 一次写 10000 字节，记下每次 write 卡了多久
        done = shown = 0
        stuck, calls, slow = 0.0, 0, 0
        next_tick = 1.0
        for i in range(0, len(data), 10000):
            w0 = time.monotonic()
            c.sendall(data[i:i + 10000])
            w1 = time.monotonic()
            w = w1 - w0
            # 这次 write 返回之前跨过的那些整秒：那一刻这一块还没有完整交出去，所以报的是它之前的数
            while w1 - t0 >= next_tick:
                tail = f"，第 {calls + 1} 次 write 正卡着" if w > 0.001 else ""
                print(f"[TCP 发送方] 第 {next_tick:.0f} 秒末：已完整交给内核 {done} 字节(这一秒 {done - shown} 字节){tail}", flush=True)
                shown = done
                next_tick += 1.0
            done += len(data[i:i + 10000])
            calls += 1
            if w > 0.001:
                stuck += w
                slow += 1
        print(f"[TCP 发送方] 一共调用 write {calls} 次，其中 {slow} 次被卡住超过 1 毫秒，合计卡了 {stuck:.2f} 秒", flush=True)
    t1 = time.monotonic()
    c.shutdown(socket.SHUT_WR)
    c.recv(1)                                         # 等对方读完、关掉
    print(f"[TCP 发送方] {len(data)} 字节：程序把数据全部交给内核用了 {t1 - t0:.2f} 秒，"
          f"对方全部读完用了 {time.monotonic() - t0:.2f} 秒", flush=True)
