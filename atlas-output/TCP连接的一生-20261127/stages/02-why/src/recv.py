#!/usr/bin/env python3
"""用 UDP 传一个文件 —— 接收方。--level 的含义和 send.py 相同：
  0  收到什么就往文件里写什么，收到空包结束
  1  认得包头；收到一个数据包就写下来，并回一个确认
  2  只按编号顺序往文件里写：重复的丢掉，提前到的先存着
  4  存包的地方有上限(--cap 块)；在确认里报"还能收多少"
  6  先握手，记下对方的起始编号；收到编号对得上的结束包才算完整
--rate R 模拟"写盘慢"：每秒只能往文件里写 R 块。
用法：python3 recv.py --level N 输出文件
"""
import argparse
import collections
import os
import select
import signal
import socket
import struct
import time

HDR = struct.Struct("!cII")       # 包头 9 字节：类型(1) 编号(4) 窗口(4)
M = 0xFFFFFFFF

p = argparse.ArgumentParser()
p.add_argument("out")
p.add_argument("--level", type=int, default=6)
p.add_argument("--port", type=int, default=9000)
p.add_argument("--rate", type=float, default=0, help="每秒最多写几块，0 = 不限")
p.add_argument("--cap", type=int, default=64, help="最多存几块(第 4 步起)")
p.add_argument("--idle", type=float, default=3.0, help="多少秒没有新包就不等了")
p.add_argument("--linger", type=float, default=1.0, help="收完后多留多少秒(第 6 步)")
p.add_argument("--name", default="接收方")
a = p.parse_args()
L = a.level

s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
s.bind(("", a.port))
out = open(a.out, "wb")
got = wrote = dropped = full = 0
t_first = t_last = None
why = ""


def say(msg):
    print(f"[{a.name}] {msg}", flush=True)


def wait_packet(timeout):
    """等一个包。返回 (内容, 来源)；超时返回 (None, None)。"""
    global t_first, t_last, got
    if not select.select([s], [], [], max(0.0, timeout))[0]:
        return None, None
    pkt, src = s.recvfrom(2048)
    t_last = time.monotonic()
    t_first = t_first or t_last
    got += 1
    return pkt, src


def write(block):
    global wrote, t_last
    out.write(block)
    wrote += 1
    t_last = time.monotonic()


def report():
    took = (t_last - t_first) if t_first else 0.0
    parts = [f"收到 {got} 个包", f"写下 {wrote} 块"]
    if L >= 2:
        parts.append(("丢掉重复或不属于这次传输的" if L >= 6 else "丢掉重复的") + f" {dropped} 个")
    if L >= 4:
        parts.append(f"存不下丢掉 {full} 个")
    say("，".join(parts) + f"，用时 {took:.2f} 秒。{why}")


def stopped(*_):
    global why
    why = "被中止"
    out.flush()
    report()
    os._exit(1)


signal.signal(signal.SIGTERM, stopped)                    # 实验脚本用 timeout 限时
IDLE = f"等了 {a.idle:g} 秒没有新包，不等了"

# ---------------------------------------------------------------- 第 0 步
if L == 0:
    while True:
        pkt, src = wait_packet(a.idle)
        if pkt is None:
            why = IDLE
            break
        if pkt == b"":
            why = "收到结束包"
            break
        write(pkt)                                        # 收到什么写什么

# ---------------------------------------------------------------- 第 1 步
elif L == 1:
    while True:
        pkt, src = wait_packet(a.idle)
        if pkt is None:
            why = IDLE
            break
        kind, num, _ = HDR.unpack(pkt[:HDR.size])
        if kind == b"F":
            why = "收到结束包"
            break
        write(pkt[HDR.size:])                             # 收到就写
        s.sendto(HDR.pack(b"A", num + 1, 0), src)         # 确认：下一个该是 num+1

# ---------------------------------------------------------------- 第 2 ~ 6 步
else:
    expected = 0                    # 下一个该往文件里写的编号
    early = {}                      # 提前到的包：编号 -> 内容
    queue = collections.deque()     # 顺序已经对了、还没来得及写盘的块(第 4 步)
    peer = None                     # 握手之后只认这个来源(第 6 步)
    fin = None                      # 结束包的编号
    done_at = None                  # 收完之后，留到这个时刻再退出
    next_write = 0.0
    last_src, last_win = None, a.cap
    idle_until = time.monotonic() + a.idle     # 到这个时刻还没有新包来，就不等了

    def window():
        """还能收多少块。第 4 步之前不管这件事，报一个很大的数。"""
        return a.cap - len(queue) if L >= 4 else 1 << 30

    def ack(dst):
        global last_win
        last_win = window()
        s.sendto(HDR.pack(b"A", expected, last_win), dst)

    def drain():
        """把写得动的块写掉。不限速就全写；限速就按时间一块一块写。"""
        global next_write
        while queue:
            now = time.monotonic()
            if a.rate:
                if now < next_write:
                    return
                next_write = now + 1 / a.rate
            write(queue.popleft())

    def accept(block):
        """顺序对上了的一块。"""
        global expected
        if L >= 4:
            queue.append(block)
        else:
            write(block)
            if a.rate:
                time.sleep(1 / a.rate)                    # 写盘慢：这段时间程序顾不上收包
        expected = (expected + 1) & M

    while True:
        now = time.monotonic()
        if done_at is not None:
            timeout = done_at - now
        elif queue:
            timeout = next_write - now
        else:
            timeout = idle_until - now
        pkt, src = wait_packet(timeout)
        drain()
        if L >= 4 and last_src and last_win == 0 and window() >= a.cap // 2:
            ack(last_src)                                 # 腾出一半地方了，主动告诉对方

        if pkt is None:
            if done_at is not None:
                if time.monotonic() >= done_at:
                    break
            elif not queue and time.monotonic() >= idle_until:
                why = IDLE + ("；对方没有说发完，文件不完整" if L >= 6 else "")
                break
            continue
        idle_until = time.monotonic() + a.idle
        if len(pkt) < HDR.size:
            continue
        kind, num, _ = HDR.unpack(pkt[:HDR.size])

        if L >= 6:
            if kind == b"S":                              # 握手：记下对方的起始编号
                if peer is None:
                    peer, expected = src, (num + 1) & M
                if src == peer:
                    s.sendto(HDR.pack(b"S", (num + 1) & M, window()), src)
                continue
            if src != peer:                               # 没握过手的来源，不认
                dropped += 1
                continue
        last_src = src

        if kind == b"P":                                  # 对方问：现在能收了吗
            ack(src)
            continue
        if kind == b"F" and L < 6:
            why = "收到结束包"
            break
        if kind not in (b"D", b"F"):
            continue

        d = (num - expected) & M                          # 这个包离"下一个该写的"有多远
        if d >= 1 << 31 or num in early or num == fin:    # 已经写过，或者已经存着：重复
            dropped += 1
        elif d >= window():                               # 超出了现在能收的范围
            if L >= 6 and d >= a.cap:
                dropped += 1                              # 编号离得太远，不是这次传输的
            else:
                full += 1                                 # 存不下
        else:
            if kind == b"F":
                fin = num
            else:
                early[num] = pkt[HDR.size:]
            while expected in early:                      # 能接上的都接上
                accept(early.pop(expected))
            if fin is not None and expected == fin and done_at is None:
                expected = (expected + 1) & M             # 结束包前面的都齐了
                done_at = time.monotonic() + a.linger          # 多留一会儿：确认要是丢了，对方会重发结束包
                why = "收到结束包，编号对得上，文件完整"
        drain()
        ack(src)

    while queue:                                          # 退出前把还没写的块写完
        time.sleep(max(0.0, next_write - time.monotonic()))
        drain()

out.close()
report()
