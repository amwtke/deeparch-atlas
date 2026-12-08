#!/usr/bin/env python3
"""把一份内核函数跟踪(ftrace)的记录按时间切成几"阵"：相邻两行隔了超过 2 毫秒，就算新的一阵。
实验里每段链路都加了 10 毫秒延迟，所以一个包每过一段链路，记录里就自然断开一次。
用法：python3 burst.py 记录文件          列出每一阵从什么时候开始、有多少行
      python3 burst.py 记录文件 N        打印第 N 阵(从 1 数)
      python3 burst.py 记录文件 N M      打印第 N 到第 M 阵
打印时把每行的绝对时间换成"离第一行过了多少毫秒"，其余原样。
"""
import re
import sys

GAP = 0.002
STAMP = re.compile(r" (\d+\.\d+): ")

lines = [l.rstrip("\n") for l in open(sys.argv[1], encoding="utf-8", errors="replace") if STAMP.search(l)]
if not lines:
    sys.exit("记录是空的")
times = [float(STAMP.search(l).group(1)) for l in lines]
t0 = times[0]
bursts, cur = [], [0]
for i in range(1, len(lines)):
    if times[i] - times[i - 1] > GAP:
        bursts.append(cur)
        cur = []
    cur.append(i)
bursts.append(cur)

if len(sys.argv) == 2:
    for k, b in enumerate(bursts, 1):
        who = sorted({lines[i].split()[0].rsplit("-", 1)[0] for i in b})
        print(f"第 {k} 阵：+{(times[b[0]] - t0) * 1000:8.3f} 毫秒开始，{len(b):3d} 行，出现的任务：{' '.join(who)}")
else:
    first = int(sys.argv[2])
    last = int(sys.argv[3]) if len(sys.argv) > 3 else first
    for k in range(first, min(last, len(bursts)) + 1):
        for i in bursts[k - 1]:
            print(STAMP.sub(lambda m: f" +{(float(m.group(1)) - t0) * 1000:.3f}ms: ", lines[i], count=1))
