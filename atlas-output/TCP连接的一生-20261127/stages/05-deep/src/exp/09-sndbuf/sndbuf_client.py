#!/usr/bin/env python3
# 一直写，直到写不动、写够字节数、全机 TCP 内存页数到上限、或到时间。
# 用法见 run.sh。只用标准库。
#   --conns 1 且 --sndtimeo > 0 : 阻塞套接字 + SO_SNDTIMEO，走内核里 sk_stream_wait_memory 那条等待路径
#   其余情况                    : 非阻塞套接字，轮流写
import argparse, socket, struct, sys, time

ap = argparse.ArgumentParser()
ap.add_argument("--dst", required=True)
ap.add_argument("--port", type=int, default=9000)
ap.add_argument("--conns", type=int, default=1)
ap.add_argument("--sndtimeo", type=int, default=0, help="秒，只对单连接阻塞模式")
ap.add_argument("--sndbuf-force", type=int, default=0, help="字节，SO_SNDBUFFORCE，内核实际取 2 倍")
ap.add_argument("--cap-mb", type=int, default=1536, help="写入字节数上限(MiB)")
ap.add_argument("--memcap-mb", type=int, default=1536, help="全机 TCP 内存上限(MiB)，到了就停")
ap.add_argument("--time", type=float, default=100.0, help="整个写入阶段最长秒数")
ap.add_argument("--stall", type=float, default=4.0, help="非阻塞模式：这么多秒一个字节都写不进就算写不动")
ap.add_argument("--hold", type=float, default=60.0, help="停下以后保持连接的秒数(run.sh 会提前杀掉)")
a = ap.parse_args()

PAGE = 4096
try:
    import os
    PAGE = os.sysconf("SC_PAGE_SIZE")
except Exception:
    pass

mono = time.monotonic
buf = b"x" * (256 * 1024)
cap_bytes = a.cap_mb * 1024 * 1024
memcap_pages = a.memcap_mb * 1024 * 1024 // PAGE


def mem_pages():
    with open("/proc/net/sockstat") as f:
        for line in f:
            if line.startswith("TCP:"):
                p = line.split()
                return int(p[p.index("mem") + 1])
    return -1


def connect_all():
    socks = []
    for _ in range(a.conns):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        if a.sndbuf_force:
            s.setsockopt(socket.SOL_SOCKET, getattr(socket, "SO_SNDBUFFORCE", 32), a.sndbuf_force)
        for _try in range(50):
            try:
                s.connect((a.dst, a.port))
                break
            except ConnectionRefusedError:
                time.sleep(0.1)
        else:
            print("ERROR connect failed", flush=True)
            sys.exit(2)
        socks.append(s)
    return socks


socks = connect_all()
blocking = (a.conns == 1 and a.sndtimeo > 0)
if blocking:
    socks[0].setblocking(True)
    socks[0].setsockopt(socket.SOL_SOCKET, socket.SO_SNDTIMEO, struct.pack("@ll", a.sndtimeo, 0))
else:
    for s in socks:
        s.setblocking(False)

per = [0] * len(socks)
total = 0
peak = mem_pages()
mem0 = peak
t0 = mono()
next_mem = t0
next_prog = 64 * 1024 * 1024
last_progress = t0
last_block = 0.0
max_call = 0.0
reason = None
print("START conns=%d mode=%s page=%d mem_pages=%d cap_bytes=%d memcap_pages=%d" %
      (len(socks), "blocking" if blocking else "nonblocking", PAGE, mem0, cap_bytes, memcap_pages), flush=True)


def check_limits(now):
    """返回停下的原因，或 None。"""
    global peak, next_mem, next_prog
    if now - t0 > a.time:
        return "time"
    if total >= cap_bytes:
        return "cap"
    if now >= next_mem:
        m = mem_pages()
        peak = max(peak, m)
        next_mem = now + 0.1
        if m >= memcap_pages:
            return "memcap"
    if total >= next_prog:
        print("PROG t=%.2f bytes=%d mem_pages=%d" % (now - t0, total, mem_pages()), flush=True)
        next_prog += 64 * 1024 * 1024
    return None


while reason is None:
    now = mono()
    reason = check_limits(now)
    if reason:
        break
    if blocking:
        c0 = mono()
        try:
            n = socks[0].send(buf)
        except BlockingIOError:
            last_block = mono() - c0
            reason = "stall"
            break
        d = mono() - c0
        max_call = max(max_call, d)
        per[0] += n
        total += n
    else:
        progressed = False
        for i, s in enumerate(socks):
            try:
                n = s.send(buf)
            except BlockingIOError:
                continue
            per[i] += n
            total += n
            progressed = True
        if progressed:
            last_progress = mono()
        elif mono() - last_progress > a.stall:
            reason = "stall"
            break
        else:
            time.sleep(0.02)

elapsed = mono() - t0
m_end = mem_pages()
peak = max(peak, m_end)
print("END reason=%s bytes=%d elapsed=%.2f last_block=%.2f max_send_call=%.2f mem_before=%d mem_end=%d peak_mem_pages=%d page=%d per_conn=%s" %
      (reason, total, elapsed, last_block, max_call, mem0, m_end, peak, PAGE,
       ",".join(str(x) for x in per)), flush=True)
print("READY", flush=True)
time.sleep(a.hold)
