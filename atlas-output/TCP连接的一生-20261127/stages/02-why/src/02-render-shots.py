#!/usr/bin/env python3
"""把 src/logs/E*.log(实跑日志原文)渲染成终端样式的 SVG,放进 pics/。

图里的每一行文字都逐字取自日志,本脚本只负责排版、上色和拆图,不改内容:
  - `$ ` 开头的行:命令。`$ ` 绿色,命令白色
  - `# ` 开头的行:脚本加的说明,橙色
  - 其余:命令的原始输出,灰蓝色
  - 超过一屏宽的行按终端的方式折行
  - 超过约 45 行的日志在命令边界处拆成 -a、-b、-c ……

用法:python3 02-render-shots.py
"""
import html
import re
import unicodedata
from pathlib import Path

SRC = Path(__file__).resolve().parent
LOGS = SRC / "logs"
PICS = SRC.parent / "pics"

W = 1200
PAD_X = 28
FONT = 14
CH = 8.43
COLS = int((W - 2 * PAD_X) / CH)
LH = 21
BAR = 34
TOP = BAR + 30
FOOT = 46
MAX_ROWS = 45


def cw(c):
    return 2 if unicodedata.east_asian_width(c) in "WF" else 1


def wrap(s, cols):
    out, cur, w = [], "", 0
    for c in s:
        if w + cw(c) > cols:
            out.append(cur)
            cur, w = "", 0
        cur += c
        w += cw(c)
    out.append(cur)
    return out


def rows_of(lines):
    rows = []
    for raw in lines:
        raw = raw.rstrip("\n").expandtabs(8)
        if raw.startswith("$ "):
            parts = wrap(raw, COLS)
            rows.append(("prompt", parts[0], 2))
            rows += [("cmd", p, 0) for p in parts[1:]]
        elif raw.startswith("# "):
            rows += [("note", p, 0) for p in wrap(raw, COLS)]
        else:
            rows += [("out", p, 0) for p in wrap(raw, COLS)]
    return rows


def blocks(lines):
    """按命令边界切块:每个 `$ ` 行开启一块;紧挨在它前面的 `# ` 说明行跟它同块,
    这样拆图时说明不会和它引出的命令分开。"""
    out, cur = [], []
    for l in lines:
        if l.startswith("$ ") and cur and all(
                c.startswith("# ") or (c.startswith("$ ") and c.endswith(" &")) for c in cur):
            cur.append(l)                # 前面只有"后台启动"的命令和说明：和这条命令放在同一块，不拆开
            continue
        if l.startswith("$ "):
            k = len(cur)
            while k > 0 and cur[k - 1].startswith("# "):
                k -= 1
            if k > 0:
                out.append(cur[:k])
            cur = cur[k:]
        cur.append(l)
    if cur:
        out.append(cur)
    return out


def split(lines, limit=MAX_ROWS):
    parts, cur, n = [], [], 0
    for b in blocks(lines):
        h = len(rows_of(b))
        if cur and n + h > limit:
            parts.append(cur)
            cur, n = [], 0
        cur += b
        n += h
    if cur:
        parts.append(cur)
    # 最后一张只剩几行时(不到 10 行),改成各张行数大致相等,不留一张几乎空的图
    if limit == MAX_ROWS and len(parts) > 1 and len(rows_of(parts[-1])) < 10:
        total = sum(len(rows_of(p)) for p in parts)
        for lim in range(-(-total // len(parts)), MAX_ROWS):
            even = split(lines, lim)
            if len(even) <= len(parts):
                return even
    return parts


def draw(name, title, lines, source):
    rows = rows_of(lines)
    H = TOP + len(rows) * LH + FOOT
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" '
         f'font-family="JetBrains Mono, Consolas, monospace" font-size="{FONT}">',
         f'  <rect width="{W}" height="{H}" fill="#0a0c10"/>',
         f'  <rect x="8" y="8" width="{W-16}" height="{H-16}" rx="10" fill="#0d1117" stroke="#30363d"/>',
         f'  <path d="M8,{BAR+8} L{W-8},{BAR+8}" stroke="#30363d"/>',
         '  <circle cx="30" cy="25" r="6" fill="#ff5f56"/><circle cx="50" cy="25" r="6" fill="#ffbd2e"/>'
         '<circle cx="70" cy="25" r="6" fill="#27c93f"/>',
         f'  <text x="{W/2}" y="30" text-anchor="middle" fill="#8892a0" font-size="13">{html.escape(title)}</text>']
    y = TOP
    for kind, text, plen in rows:
        common = f'x="{PAD_X}" y="{y}" xml:space="preserve" style="white-space:pre"'
        if kind == "prompt":
            o.append(f'  <text {common}><tspan fill="#88ff88">{html.escape(text[:plen])}</tspan>'
                     f'<tspan fill="#e0e6f0">{html.escape(text[plen:])}</tspan></text>')
        else:
            fill = {"cmd": "#e0e6f0", "note": "#ffaa55", "out": "#a8b3c2"}[kind]
            o.append(f'  <text {common} fill="{fill}">{html.escape(text)}</text>')
        y += LH
    day = "2026-12-03"
    for keys, d in ((("E9-", "E10-", "/W1-", "/W2-", "/W3-", "/W4-"), "2026-12-04"), (("/W5-",), "2026-12-05"),
                    (("/W6-", "/W7-", "/W8-"), "2026-12-06")):
        if any(k in source for k in keys):
            day = d
    foot = f"实跑留档 {day} · 日志原文 {source} · 图中每一行都逐字取自日志"
    o.append(f'  <text x="{W/2}" y="{H-22}" text-anchor="middle" fill="#5c6675" font-size="11">{html.escape(foot)}</text>')
    o.append("</svg>")
    PICS.mkdir(exist_ok=True)
    (PICS / name).write_text("\n".join(o) + "\n", encoding="utf-8")
    print(f"{name}: {len(rows)} 行, {W}x{H}")


TITLE = "Lima 虚拟机 tcp-lab · Ubuntu 26.04 · Linux 7.0.0-38 · root"
for log in sorted(LOGS.glob("E*.log")) + sorted(LOGS.glob("W?-*.log")):
    stem = log.stem                      # 如 E1-loss
    sid = stem.lower()                   # e1-loss
    lines = log.read_text(encoding="utf-8").splitlines()
    parts = split(lines)
    for i, p in enumerate(parts):
        suffix = "" if len(parts) == 1 else "-" + "abcdefgh"[i]
        title = TITLE if len(parts) == 1 else f"{TITLE} · {stem}({i+1}/{len(parts)})"
        draw(f"02-shot-{sid}{suffix}.svg", title, p,
             f"src/logs/{log.name}" + ("" if len(parts) == 1 else f"(第 {i+1}/{len(parts)} 张)"))
