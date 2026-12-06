#!/usr/bin/env python3
"""读一份窗口记录(send.py --tracefile 或 sswatch.py 写的)，数一数每一刻是哪个数在起作用。
用法：python3 winsum.py 记录文件
"""
import csv
import sys

rows = list(csv.reader(open(sys.argv[1], encoding="utf-8")))
head, rows = rows[0], rows[1:]
if head[1] == "cwnd":                                  # sswatch.py：内核的 TCP，单位换成字节
    wnd = [int(r[3]) for r in rows]
    cw = [int(r[1]) * int(r[5]) for r in rows]
    print(f"抽样 {len(rows)} 次。对方报的(snd_wnd)：{min(wnd)} ~ {max(wnd)} 字节；"
          f"自己试的(cwnd × mss)：{min(cw)} ~ {max(cw)} 字节")
    small = sum(w < c for w, c in zip(wnd, cw))
    print(f"  对方报的更小：{small} 次(其中报 0 的 {wnd.count(0)} 次)；自己试的更小：{len(rows) - small} 次；"
          f"定时器是 persist 的 {sum(r[6] == 'persist' for r in rows)} 次")
else:                                                  # send.py：本篇的程序，单位是包
    wnd = [int(r[3]) for r in rows]
    cw = [int(float(r[4])) for r in rows]
    lim = [int(r[5]) for r in rows]
    print(f"记录 {len(rows)} 行。对方报的：{min(wnd)} ~ {max(wnd)}；自己试的：{min(cw)} ~ {max(cw)}；"
          f"实际上限：{min(lim)} ~ {max(lim)}")
    a = sum(w < c for w, c in zip(wnd, cw))
    b = sum(c < w for w, c in zip(wnd, cw))
    print(f"  对方报的更小：{a} 行；自己试的更小：{b} 行；两个一样：{len(rows) - a - b} 行")
