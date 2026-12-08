#!/usr/bin/env python3
"""H20 用：把 tcpdump 的记录整理成几段。只做三件事：时间换成"离第一个包过了多少秒"；去掉 options；挑行、计数。
用法：python3 dump20.py 抓包文件 [接收方端口，默认 9000]
"""
import re
import sys

PORT = sys.argv[2] if len(sys.argv) > 2 else "9000"
pat = re.compile(r"^(\d+\.\d+) IP (\S+) > (\S+): Flags \[([^\]]*)\],(.*)$")
rows = []
for line in open(sys.argv[1], encoding="utf-8", errors="replace"):
    m = pat.match(line.strip())
    if not m:
        continue
    ts, src, dst, flags, rest = m.groups()
    rest = re.sub(r", options \[[^\]]*\]", "", rest)
    f = lambda k: (re.search(k + r" (\d+)", rest) or [None, None])[1]
    seq = re.search(r"seq (\d+)(?::(\d+))?", rest)
    rows.append(dict(ts=float(ts), from_rcv=src.endswith("." + PORT), flags=flags, rest=rest.strip(),
                     seq=(int(seq.group(1)), int(seq.group(2) or seq.group(1))) if seq else None,
                     ack=int(f("ack")) if f("ack") else None, win=int(f("win")) if f("win") else None,
                     length=int(f("length") or 0)))
if not rows:
    sys.exit("没有抓到包")
t0 = rows[0]["ts"]


def show(r):
    who = "接收方 → 发送方" if r["from_rcv"] else "发送方 → 接收方"
    print(f"+{r['ts'] - t0:9.6f} 秒  {who}  [{r['flags']}] {r['rest']}")


rcv = [r for r in rows if r["from_rcv"] and r["win"] is not None and "S" not in r["flags"]]
zeros = [r for r in rcv if r["win"] == 0]
if not zeros:
    print("整个过程里接收方没有报过 win 0")
    sys.exit(0)
z0 = zeros[0]["ts"]
reopen = next((r for r in rcv if r["ts"] > z0 and r["win"] > 0), None)
z1 = reopen["ts"] if reopen else rows[-1]["ts"] + 1

print("一、窗口是怎么关上的：接收方回的确认，从头到第一次报 0(中间的隔几个挑一个)")
before = [r for r in rcv if r["ts"] <= z0]
step = max(1, len(before) // 8)
for i, r in enumerate(before):
    if i % step == 0 or r is before[-1]:
        show(r)

print("二、从第一次报 0 之后，到窗口重新打开之前，线上所有的包")
mid = [r for r in rows if z0 < r["ts"] < z1]
for r in mid:
    show(r)

print("三、窗口重新打开，和它后面的 4 个包")
if reopen:
    k = rows.index(reopen)
    for r in rows[k:k + 5]:
        show(r)

print("四、数一数")
mr = [r for r in mid if r["from_rcv"]]
ms = [r for r in mid if not r["from_rcv"]]
acks = sorted({r["ack"] for r in mr})
print(f"报 0 的这段时间一共 {z1 - z0:.2f} 秒。接收方发了 {len(mr)} 个包，确认号有 {len(acks)} 种：{' '.join(map(str, acks))}；"
      f"窗口都是 0 吗：{'是' if all(r['win'] == 0 for r in mr) else '不是'}")
acked = max(r["ack"] for r in rcv if r["ts"] <= z0)        # 第一次报 0 时，接收方已经确认到哪
dup = [r for r in ms if r["length"] > 0 and r["seq"] and r["seq"][1] <= acked]
print(f"这段时间发送方发了 {len(ms)} 个包：不带数据的 {sum(1 for r in ms if r['length'] == 0)} 个；"
      f"带数据的 {sum(1 for r in ms if r['length'] > 0)} 个，其中带的是接收方已经确认过的数据(重复的) {len(dup)} 个，带新数据的 "
      f"{sum(1 for r in ms if r['length'] > 0) - len(dup)} 个")
seen, again, top = [], 0, 0
for r in rows:
    if not r["from_rcv"] and r["length"] > 0 and r["seq"]:
        if r["seq"][1] <= top:
            again += 1
        top = max(top, r["seq"][1])
print(f"整个传输里，发送方发出的带数据的包 {sum(1 for r in rows if not r['from_rcv'] and r['length'] > 0)} 个，"
      f"其中把发过的数据又发一遍的(重发) {again} 个")
