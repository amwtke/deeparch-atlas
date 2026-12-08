#!/usr/bin/env python3
"""第三篇分支实验用的几个小程序，都走内核的 TCP，端口都是 9000。
  listen-noaccept [--backlog N]      listen，但一直不 accept
  listen-accept   [--backlog N]      listen，来一个 accept 一个，拿着不关也不读
  listen-late [--backlog N] [--delay D] [-n N]
                                     listen 后先睡 D 秒不 accept；然后 accept N 次，每次紧接着 read 一次，报各用了多久
  listen-hold-read [--delay D]       listen，accept 之后先 D 秒不 read，然后一直 read 到对方关；报读到多少字节
  connect-many HOST -n N [--wait S] [--hold H] [--send]
                                     同时发起 N 个连接，等 S 秒，报每个连接这时连上没有；再拿着 H 秒。
                                     加 --send：连上的每个连接发 5 个字节，H 秒后报这 5 个字节对方确认了没有
  talker                             服务端：accept 后先发 100 字节，再 read；打印 read 的结果
  noread HOST [--sleep S]            客户端：连上后一个字节也不读，S 秒后直接退出
  writer HOST [--delay D]            客户端：连上后等 D 秒，写一行，然后 read 等回音；打印结果和等了多久
  keepalive HOST --idle I --intvl V --cnt C
                                     客户端：打开保活，然后 read 等着；打印结果和等了多久
  nagle-server                       服务端：每凑满 20 字节回 1 字节
  nagle-client HOST [--nodelay] [--rounds N]
                                     客户端：每轮先后 write 两次、各 10 字节，再 read 1 字节；报每轮用时
"""
import argparse
import select
import socket
import statistics
import struct
import sys
import time

PORT = 9000
p = argparse.ArgumentParser()
p.add_argument("mode")
p.add_argument("host", nargs="?")
p.add_argument("-n", type=int, default=6)
p.add_argument("--backlog", type=int, default=2)
p.add_argument("--wait", type=float, default=3.0)
p.add_argument("--hold", type=float, default=0.0)
p.add_argument("--sleep", type=float, default=0.5)
p.add_argument("--delay", type=float, default=1.0)
p.add_argument("--idle", type=int, default=2)
p.add_argument("--intvl", type=int, default=1)
p.add_argument("--cnt", type=int, default=3)
p.add_argument("--rounds", type=int, default=20)
p.add_argument("--nodelay", action="store_true")
p.add_argument("--send", action="store_true")
a = p.parse_args()


def say(msg):
    print(msg, flush=True)


def listener(backlog):
    ls = socket.socket()
    ls.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    ls.bind(("", PORT))
    ls.listen(backlog)
    return ls


if a.mode == "listen-noaccept":
    ls = listener(a.backlog)
    say(f"[服务端] listen(backlog={a.backlog})，不 accept")
    time.sleep(3600)

elif a.mode == "listen-accept":
    ls = listener(a.backlog)
    held = []
    while True:
        c, peer = ls.accept()
        held.append(c)
        say(f"[服务端] accept 到第 {len(held)} 个连接，来自端口 {peer[1]}")

elif a.mode == "listen-late":
    ls = listener(a.backlog)
    say(f"[服务端] listen(backlog={a.backlog})，先睡 {a.delay:g} 秒，不 accept")
    time.sleep(a.delay)
    for i in range(a.n):
        t0 = time.monotonic()
        c, peer = ls.accept()
        t1 = time.monotonic()
        d = c.recv(100)
        t2 = time.monotonic()
        say(f"[服务端] 第 {i + 1} 次 accept 用了 {(t1 - t0) * 1000:.2f} 毫秒，拿到来自端口 {peer[1]} 的连接；"
            f"紧接着 read 用了 {(t2 - t1) * 1000:.2f} 毫秒，读到 {len(d)} 字节")

elif a.mode == "listen-hold-read":
    ls = listener(16)
    c, peer = ls.accept()
    say(f"[接收方的程序] accept 了，接下来 {a.delay:g} 秒不 read")
    time.sleep(a.delay)
    t0, total = time.monotonic(), 0
    while True:
        d = c.recv(65536)
        if not d:
            break
        total += len(d)
    c.close()
    say(f"[接收方的程序] 第 {a.delay:g} 秒开始 read，又过 {time.monotonic() - t0:.2f} 秒读完，一共读到 {total} 字节")

elif a.mode == "connect-many":
    t0 = time.monotonic()
    socks = []
    for _ in range(a.n):
        s = socket.socket()
        s.setblocking(False)
        s.connect_ex((a.host, PORT))
        socks.append(s)
    done = {}
    while time.monotonic() - t0 < a.wait and len(done) < a.n:
        pending = [s for s in socks if s not in done]
        _, w, _ = select.select([], pending, [], 0.05)
        for s in w:
            err = s.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR)
            done[s] = (time.monotonic() - t0, err)
    ok = 0
    for i, s in enumerate(socks, 1):
        if s in done and done[s][1] == 0:
            ok += 1
            say(f"[客户端] 第 {i} 个：connect 成功，用了 {done[s][0] * 1000:.0f} 毫秒，本端端口 {s.getsockname()[1]}")
        elif s in done:
            say(f"[客户端] 第 {i} 个：connect 失败，错误号 {done[s][1]}")
        else:
            say(f"[客户端] 第 {i} 个：等了 {a.wait:g} 秒，connect 还没有结果")
    say(f"[客户端] {a.n} 个里，connect 成功的有 {ok} 个")
    good = [s for s in socks if s in done and done[s][1] == 0]
    if a.send:
        for s in good:
            s.send(b"x" * 5)
        say(f"[客户端] 给连上的 {len(good)} 个连接各发了 5 个字节，send 都返回成功")
    time.sleep(a.hold)
    if a.send:
        for s in good:                                   # 从内核要这条连接的状态：重发过几次、还有几个包没被确认
            info = s.getsockopt(socket.IPPROTO_TCP, socket.TCP_INFO, 104)
            retrans = info[2]
            unacked = struct.unpack_from("I", info, 24)[0]
            what = "对方已确认" if unacked == 0 else f"对方一直没确认，内核已经重发了 {retrans} 次"
            say(f"[客户端] {a.hold:g} 秒后，本端端口 {s.getsockname()[1]} 的那 5 个字节：{what}")

elif a.mode == "talker":
    ls = listener(16)
    c, _ = ls.accept()
    c.sendall(b"x" * 100)
    say("[服务端] accept 后发了 100 字节，现在 read 等对方")
    try:
        d = c.recv(100)
        say(f"[服务端] read 返回 {len(d)} 字节" + ("(0 = 对方正常关了)" if not d else ""))
    except OSError as e:
        say(f"[服务端] read 报错：{e.strerror}")

elif a.mode == "noread":
    s = socket.create_connection((a.host, PORT))
    time.sleep(a.sleep)
    say(f"[客户端] 连上后等了 {a.sleep:g} 秒，一个字节没读，现在直接退出")
    sys.exit(0)

elif a.mode == "writer":
    s = socket.create_connection((a.host, PORT))
    time.sleep(a.delay)
    t0 = time.monotonic()
    s.sendall(b"hello\n")
    say("[客户端] write 6 字节，返回成功。现在 read 等回音")
    try:
        d = s.recv(100)
        say(f"[客户端] {time.monotonic() - t0:.1f} 秒后 read 返回 {len(d)} 字节")
    except OSError as e:
        say(f"[客户端] {time.monotonic() - t0:.1f} 秒后 read 报错：{e.strerror}")

elif a.mode == "keepalive":
    s = socket.create_connection((a.host, PORT))
    s.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
    s.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPIDLE, a.idle)
    s.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPINTVL, a.intvl)
    s.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPCNT, a.cnt)
    say(f"[客户端] 打开保活：闲 {a.idle} 秒后开始问，每 {a.intvl} 秒问一次，{a.cnt} 次没回音就算断了。现在 read 等着，不发任何数据")
    t0 = time.monotonic()
    try:
        d = s.recv(100)
        say(f"[客户端] {time.monotonic() - t0:.1f} 秒后 read 返回 {len(d)} 字节")
    except OSError as e:
        say(f"[客户端] {time.monotonic() - t0:.1f} 秒后 read 报错：{e.strerror}")

elif a.mode == "nagle-server":
    ls = listener(16)
    while True:
        c, _ = ls.accept()
        got = 0
        while True:
            d = c.recv(100)
            if not d:
                break
            got += len(d)
            while got >= 20:
                got -= 20
                c.sendall(b"k")
        c.close()

elif a.mode == "nagle-client":
    s = socket.create_connection((a.host, PORT))
    if a.nodelay:
        s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    took = []
    for _ in range(a.rounds):
        t0 = time.monotonic()
        s.sendall(b"a" * 10)
        s.sendall(b"b" * 10)
        s.recv(1)
        took.append((time.monotonic() - t0) * 1000)
        time.sleep(0.05)
    s.close()
    kind = "关掉了合并小包(TCP_NODELAY)" if a.nodelay else "默认设置"
    say(f"[客户端] {kind}，{a.rounds} 轮，每轮用时(毫秒)：" + " ".join(f"{t:.0f}" for t in took))
    say(f"[客户端] 中位数 {statistics.median(took):.0f} 毫秒，最短 {min(took):.0f}，最长 {max(took):.0f}")

else:
    sys.exit("不认识的模式：" + a.mode)
