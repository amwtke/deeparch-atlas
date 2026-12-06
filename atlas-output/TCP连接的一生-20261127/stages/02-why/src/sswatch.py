#!/usr/bin/env python3
"""每隔一小段时间用 ss 看一次发往 9000 端口的那个 TCP 连接，把几个数记下来。
用法：python3 sswatch.py 输出文件 [间隔秒数]     (收到 SIGTERM / SIGINT 就停)
记的栏目：cwnd(自己试的，单位是包) ssthresh snd_wnd(对方报的，字节) unacked(已发出没确认的包数) mss 定时器
"""
import re
import signal
import subprocess
import sys
import time

out = open(sys.argv[1], "w", buffering=1)
gap = float(sys.argv[2]) if len(sys.argv) > 2 else 0.1
out.write("秒,cwnd,ssthresh,snd_wnd,unacked,mss,定时器\n")
signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
t0 = None


def pick(name, text):
    m = re.search(rf"\b{name}:(\d+)", text)
    return m.group(1) if m else ""


while True:
    r = subprocess.run(["ss", "-tinoH", "dport = :9000"], capture_output=True, text=True).stdout
    if "cwnd:" in r:
        t0 = t0 or time.monotonic()
        tm = re.search(r"timer:\((\w+),", r)
        # ss 对值为 0 的栏目不打印：snd_wnd、unacked 没出现就是 0；ssthresh 没出现是还没定过
        out.write(",".join([f"{time.monotonic() - t0:.2f}", pick("cwnd", r), pick("ssthresh", r), pick("snd_wnd", r) or "0",
                            pick("unacked", r) or "0", pick("mss", r), tm.group(1) if tm else ""]) + "\n")
    time.sleep(gap)
