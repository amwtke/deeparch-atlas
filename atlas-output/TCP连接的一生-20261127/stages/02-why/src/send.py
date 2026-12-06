#!/usr/bin/env python3
"""用 UDP 传一个文件 —— 发送方。文件按 1000 字节切成块，一个包带一块。
--level 选做到第几步(每一步在上一步的基础上加东西)：
  0  什么都不加：一块一个包直接发，最后发一个空包表示结束
  1  每个包带编号；发一个，等对方确认，等不到就重发(一次只发一个)
  2  一次可以有多个包在路上(--window 个)
  3  自己量往返时间来定"等多久重发"；连续超时就把等待时间加倍
  4  听对方在确认里报的"还能收多少"，不超过它
  5  自己再加一个上限：没丢包就慢慢加，丢了包就降下来
  6  开始前先握手交换起始编号；结束包也编号、也要等确认
用法：python3 send.py --level N 文件 对方地址
"""
import argparse
import random
import os
import select
import signal
import socket
import struct
import sys
import time

HDR = struct.Struct("!cII")       # 包头 9 字节：类型(1) 编号(4) 窗口(4)
BLOCK = 1000                      # 每个包带多少字节的文件内容
RTO_MIN, RTO_MAX = 0.01, 60.0     # 等待时间的下限和上限(秒)
GIVE_UP = 12                      # 同一个包连续超时这么多次就放弃

p = argparse.ArgumentParser()
p.add_argument("file")
p.add_argument("host")
p.add_argument("--level", type=int, default=6)
p.add_argument("--port", type=int, default=9000)
p.add_argument("--sport", type=int, default=5000)
p.add_argument("--window", type=int, default=None, help="最多几个包同时在路上")
p.add_argument("--rto", type=float, default=0.2, help="固定的等待时间；第 3 步起只作初始值")
p.add_argument("--pace", type=float, default=0.001, help="第 0 步：每发一个包停多少秒")
p.add_argument("--no-cc", action="store_true", help="关掉第 5 步的减速")
p.add_argument("--greedy", action="store_true",
               help="另一种写法：不做第 3、5 步；固定等 --rto 秒，超时就把在路上的包全部重发")
p.add_argument("--trace", action="store_true", help="每次超时重发打印一行")
p.add_argument("--tracefile", help="把每一刻的三个窗口记到这个文件(逗号分隔)")
p.add_argument("--name", default="发送方")
a = p.parse_args()
L = a.level
W = a.window or (1 if L == 1 else 32 if L < 4 else 256)

data = open(a.file, "rb").read()
blocks = [data[i:i + BLOCK] for i in range(0, len(data), BLOCK)]
N = len(blocks)
peer = (a.host, a.port)
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
s.bind(("", a.sport))
t0 = time.monotonic()
sent = resent = 0


def say(msg):
    print(f"[{a.name}] {msg}", flush=True)


# ---------------------------------------------------------------- 第 0 步
if L == 0:
    for b in blocks:
        s.sendto(b, peer)
        if a.pace:
            time.sleep(a.pace)            # 每发一个包停 1 毫秒(为什么要停，第 4 步再说)
    s.sendto(b"", peer)                   # 空包 = 发完了
    say(f"发完：{N} 块，发出 {N + 1} 个包，用时 {time.monotonic() - t0:.2f} 秒")
    sys.exit(0)

# ---------------------------------------------------------------- 第 6 步：握手
isn = 0                                   # 第 1 块在包里的编号
win = 1                                   # 对方报的"还能收多少"：没听到之前先当它是 1(第 4 步起才用)
if L >= 6:
    start = random.getrandbits(32)        # 这一次传输的起始编号，随机挑
    isn = (start + 1) & 0xFFFFFFFF
    wait = a.rto
    for attempt in range(GIVE_UP):
        s.sendto(HDR.pack(b"S", start, 0), peer)          # S = 我要开始，起始编号是 start
        if select.select([s], [], [], wait)[0]:
            kind, num, w = HDR.unpack(s.recv(2048)[:HDR.size])
            if kind == b"S" and num == isn:               # 对方回：收到，下一个该是 start+1
                win = w
                break
        wait *= 2
    else:
        say("握手一直没有回应，放弃")
        sys.exit(1)

TOTAL = N + (1 if L >= 6 else 0)          # 第 6 步起，结束包也占一个编号


def wire(i):
    return (isn + i) & 0xFFFFFFFF


def send(i):
    global sent
    if i < N:
        s.sendto(HDR.pack(b"D", wire(i), 0) + blocks[i], peer)
    else:
        s.sendto(HDR.pack(b"F", wire(i), 0), peer)        # F = 我发完了
    sent += 1


# ---------------------------------------------------------------- 第 1 ~ 6 步的主循环
base = 0                # 对方确认到哪了：编号小于 base 的都已确认
nxt = 0                 # 下一个要发的新包
sent_at = {}            # 编号 -> 发出的时刻
again = set()           # 重发过的编号(它们的确认不拿来量时间)
rto = a.rto             # 现在等多久算超时
srtt = rttvar = None    # 往返时间的平均值、波动值(第 3 步)
cwnd, ssthresh = 1.0, float("inf")        # 自己加的上限(第 5 步)
deadline = None         # 最早那个没确认的包，到这个时刻还没确认就重发
timeouts = 0            # 连续超时了几次
probe_at, probe_gap = None, 0.05          # 对方说"收不下了"时，隔一会儿问一句
use_cc = L >= 5 and not a.no_cc and not a.greedy
adaptive = L >= 3 and not a.greedy


def stopped(*_):
    say(f"被中止：{N} 块里只确认了 {min(base, N)} 块，已发出 {sent} 个包(其中重发 {resent} 个)，"
        f"用时 {time.monotonic() - t0:.2f} 秒")
    os._exit(1)


signal.signal(signal.SIGTERM, stopped)                    # 实验脚本用 timeout 限时
tf = open(a.tracefile, "w", buffering=1) if a.tracefile else None
if tf:
    tf.write("秒,已确认到,在路上,对方报的,自己试的,实际上限\n")

while base < TOTAL:
    limit = W
    if L >= 4:
        limit = min(limit, win)
    if use_cc:
        limit = min(limit, int(cwnd))
    while nxt < TOTAL and nxt - base < limit:             # 还有名额就接着发新包
        sent_at[nxt] = time.monotonic()
        send(nxt)
        nxt += 1
        if deadline is None:
            deadline = time.monotonic() + rto
    if tf:                                                # 每处理完一件事(确认 / 超时 / 询问)记一行
        tf.write(f"{time.monotonic() - t0:.4f},{base},{nxt - base},{win if L >= 4 else ''},"
                 f"{format(cwnd, '.2f') if use_cc else ''},{limit}\n")
    if nxt == base and L >= 4 and win == 0:               # 没有包在路上，对方又说收不下
        probe_at = probe_at or time.monotonic() + probe_gap
    else:
        probe_at, probe_gap = None, 0.05

    wake = min(x for x in (deadline, probe_at) if x is not None)
    if select.select([s], [], [], max(0.0, wake - time.monotonic()))[0]:
        pkt = s.recv(2048)
        if len(pkt) < HDR.size:
            continue
        kind, num, w = HDR.unpack(pkt[:HDR.size])
        if kind != b"A":
            continue
        ack = (num - isn) & 0xFFFFFFFF                    # 对方说：ack 之前的都收到了
        if ack > nxt:
            continue
        win = w
        if ack > base:                                    # 有新的包被确认
            now = time.monotonic()
            if adaptive and not any(i in again for i in range(base, ack)):   # 量一次往返时间(重发过的不算)
                r = now - sent_at[ack - 1]
                if srtt is None:
                    srtt, rttvar = r, r / 2
                else:
                    rttvar = 0.75 * rttvar + 0.25 * abs(srtt - r)
                    srtt = 0.875 * srtt + 0.125 * r
            if adaptive:                                  # 有进展了：等待时间回到按量出来的值
                rto = a.rto if srtt is None else min(RTO_MAX, max(RTO_MIN, srtt + 4 * rttvar))
            if use_cc:
                for _ in range(ack - base):               # 每确认一个包，上限加一点
                    cwnd += 1 if cwnd < ssthresh else 1 / cwnd
            base = ack
            timeouts = 0
            deadline = now + rto if base < nxt else None
        continue

    now = time.monotonic()
    if probe_at and now >= probe_at:                      # 问一句：现在能收了吗
        s.sendto(HDR.pack(b"P", wire(base), 0), peer)
        probe_gap = min(probe_gap * 2, 1.0)
        probe_at = now + probe_gap
        continue
    if deadline and now >= deadline:                      # 超时：重发最早那个没确认的包
        timeouts += 1
        if timeouts > GIVE_UP:
            say(f"第 {base} 块连续 {GIVE_UP} 次没有等到确认，放弃")
            sys.exit(1)
        for i in range(base, nxt if a.greedy else base + 1):
            send(i)                                       # 平时只重发最早的那一个
            resent += 1
            again.add(i)
        if a.trace:
            say(f"  +{now - t0:7.3f} 秒 重发第 {base} 块(第 {timeouts} 次)，这次等了 {rto:.3f} 秒")
        if adaptive:
            rto = min(RTO_MAX, rto * 2)                   # 等待时间加倍
        if use_cc:
            ssthresh = max(cwnd / 2, 2)                   # 丢包了：上限砍下来
            cwnd = 1.0
        deadline = now + rto

if L < 6:
    s.sendto(HDR.pack(b"F", N, 0), peer)                  # 结束包：只发一次，不等确认
    sent += 1
extra = f"，最后的等待时间 {rto:.3f} 秒" if adaptive else ""
say(f"发完：{N} 块，发出 {sent} 个包(其中重发 {resent} 个)，用时 {time.monotonic() - t0:.2f} 秒{extra}")
