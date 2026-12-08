#!/usr/bin/env python3
"""读内核 tcp_probe / tcp_cong_state_set 两个事件的记录，把拥塞窗口的变化整理出来。
用法：python3 probe.py 记录文件 输出.csv
tcp_probe 每收到一个包记一行，里面有当时的 snd_cwnd(自己试的上限，单位是包)和 ssthresh。
"""
import csv
import re
import sys

STATE = {0: "Open(正常)", 1: "Disorder(有包可能丢了)", 2: "CWR(被通知要减速)", 3: "Recovery(正在补丢的包)", 4: "Loss(等到超时了)"}
rows, changes = [], []
state = 0
t0 = None
for line in open(sys.argv[1], encoding="utf-8", errors="replace"):
    m = re.search(r" (\d+\.\d+): (tcp_probe|tcp_cong_state_set): (.*)", line)
    if not m:
        continue
    t = float(m.group(1))
    if m.group(2) == "tcp_probe":
        f = dict(re.findall(r"(\w+)=(\S+)", m.group(3)))
        if t0 is None:
            t0 = t
            port = f["src"].rsplit(":", 1)[1]
        ss = int(f["ssthresh"])
        rows.append((t - t0, int(f["snd_cwnd"]), ss if ss < 2000000000 else None, int(f["srtt"]) / 1000, state))
    elif t0 is not None and f"sport={port} " in m.group(3):      # 只认这一条连接的
        new = int(re.search(r"cong_state=(\d+)", m.group(3)).group(1))
        changes.append((t - t0, state, new, rows[-1][1] if rows else 0))
        state = new

with open(sys.argv[2], "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["秒", "snd_cwnd", "ssthresh", "srtt毫秒", "状态"])
    for t, c, s, r, st in rows:
        w.writerow([f"{t:.4f}", c, "" if s is None else s, f"{r:.1f}", st])

print(f"一共 {len(rows)} 条 tcp_probe 记录，历时 {rows[-1][0]:.2f} 秒。snd_cwnd 最小 {min(r[1] for r in rows)}，最大 {max(r[1] for r in rows)}")
print("起步阶段，snd_cwnd 每次变化(时刻 → 值)：")
out, last = [], None
for t, c, s, r, st in rows:
    if c != last:
        out.append(f"{t * 1000:.0f}ms→{c}")
        last = c
    if len(out) >= 16 or st != 0:
        break
print("  " + "  ".join(out))
print("状态变化：")
for t, a, b, c in changes[:14]:
    after = next((r for r in rows if r[0] > t), rows[-1])
    print(f"  +{t:6.2f} 秒  {STATE.get(a, a)} → {STATE.get(b, b)}；变之前 snd_cwnd={c}，变之后 snd_cwnd={after[1]}，ssthresh={after[2]}")
if len(changes) > 14:
    print(f"  ……后面还有 {len(changes) - 14} 次")
print("每 2 秒一段，snd_cwnd 的范围和这段末尾的 ssthresh：")
k = 0
while k * 2 < rows[-1][0]:
    seg = [r for r in rows if k * 2 <= r[0] < k * 2 + 2]
    if seg:
        print(f"  {k * 2:2d} ~ {k * 2 + 2:2d} 秒：snd_cwnd {min(r[1] for r in seg):3d} ~ {max(r[1] for r in seg):3d}，ssthresh {seg[-1][2]}")
    k += 1
