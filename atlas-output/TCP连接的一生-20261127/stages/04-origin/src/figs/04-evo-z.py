#!/usr/bin/env python3
"""§3 Linux 动手之前，规则已经写下来了：1974 到 1992。写出 pics/04-evo-z.svg。
内容取自 src/parts/03-z.md(§3.1~§3.6)和 03-z.extra.md 的"图的规格"。用法：python3 figs/04-evo-z.py
"""
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "04-figlib.py")
L = importlib.util.module_from_spec(_sp)
_sp.loader.exec_module(L)
LIGHT, EDGE, GREY, DIM, WHITE, C = L.LIGHT, L.EDGE, L.GREY, L.DIM, L.WHITE, L.C

W, H = 1200, 700
s = L.Fig(W, H, "§3 Linux 动手之前，规则已经写下来了：1974 到 1992",
          "横轴按年份等比。上下的卡片用细线连到横轴上的年月；紫色是协议文件，蓝色是实现，红色是出事的，下面一条分成四段")

X0, SC = 50, 56
def X(y, m):
    return X0 + (y - 1974 + (m - 1) / 12) * SC

AX_Y, AX_H = 270, 24           # 横轴条
TOP_Y, BOT_Y, CH = 84, 392, 86  # 卡片位置、高度

# ---- 横轴 ----
s.raw(f'<rect x="{X0 - 10}" y="{AX_Y}" width="{X(1993, 1) - X0 + 20:.0f}" height="{AX_H}" rx="12" fill="#ffffff" fill-opacity="0.07" stroke="#c4cedc" stroke-opacity="0.45"/>')
for yr in range(1974, 1993, 2):
    x = X(yr, 1)
    s.raw(f'<line x1="{x:.1f}" y1="{AX_Y + 3}" x2="{x:.1f}" y2="{AX_Y + AX_H - 3}" stroke="#c4cedc" stroke-opacity="0.5"/>')
    s.text(x + 4, AX_Y + 16.5, str(yr), GREY, 11.5)

# ---- 事件 ----
# (年, 月, 色, 日期+名字, 白话行, 标注行, 卡片中心x, 宽, 上/下, 中间折线高度)
EV = [
    (1974, 5, "purple", "1974-05 论文", ["端到端协议", "重发一节里有窗口办法"], None, 100, 150, "t", 200),
    (1977, 8, "purple", "1977-08 IEN 2", ["建议 TCP 与网络间", "协议分成两层"], None, 255, 150, "t", 214),
    (1981, 9, "purple", "1981-09 RFC 793", ["TCP 的正式规格", "一直用到 2022 年"], "C6·两端只能靠包对齐状态", 430, 168, "t", 200),
    (1983, 7, "blue", "1983-07 4.2BSD", ["第一份被大家照着", "用的实现，窗口栏 16 位"], None, 600, 160, "t", 214),
    (1986, 10, "red", "1986-10 吞吐骤降", ["LBL 到伯克利：", "32 Kbps 掉到 40 bps"], "C5·路上容量没人报", 770, 168, "t", 200),
    (1989, 10, "purple", "1989-10 RFC 1122", ["主机要求，TCP 部分", "有了必须做的清单"], None, 930, 150, "t", 214),
    (1991, 9, "blue", "1991-09 Linux 0.01", ["文件清单里", "没有网络代码"], None, 1095, 170, "t", 200),
    (1974, 12, "purple", "1974-12 RFC 675", ["第一份 TCP 规格", "16 位窗口栏、三次握手"], "C4·对方能收多少只有对方知道", 112, 190, "b", 360),
    (1982, 7, "purple", "1982-07 RFC 813", ["窗口和确认的", "实现策略"], None, 365, 150, "b", 336),
    (1984, 1, "red", "1984-01 RFC 896", ["说出拥塞崩溃", "小包问题"], "C5·路上容量没人报", 545, 150, "b", 348),
    (1988, 10, "purple", "1988-10 RFC 1072", ["窗口放大选项", "给窗口值乘一个倍数"], None, 715, 150, "b", 336),
    (1992, 5, "blue", "1992-05 0.96a", ["net 目录有 5 个文件", "协议表只有 AF_UNIX"], None, 880, 150, "b", 348),
    (1992, 9, "green", "1992-09-29 Linux 0.98", ["net/tcp/tcp.c", "Ross Biro"], None, 1075, 190, "b", 336),
]

def cards():
    for yr, mo, col, title, lines, mark, cx, w, side, ymid in EV:
        top = side == "t"
        y = TOP_Y if top else BOT_Y
        ex = X(yr, mo) if not (yr, mo) == (1992, 9) else X(1992, 9) + 28 * SC / 30
        x = cx - w / 2
        stroke = EDGE[col]
        hi = col == "green"
        # 连线
        y_edge = y + CH if top else y
        y_ax = AX_Y if top else AX_Y + AX_H
        lx = cx if not hi else ex
        s.raw(f'<path d="M {lx:.1f} {y_edge} V {ymid} H {ex:.1f} V {y_ax}" fill="none" stroke="{stroke}" stroke-width="1.4" stroke-opacity="0.9"/>')
        s.raw(f'<circle cx="{ex:.1f}" cy="{y_ax}" r="4.5" fill="{stroke}" stroke="#0a0c10" stroke-width="1.5"/>')
        # 卡片
        s.raw(f'<rect x="{x:.1f}" y="{y}" width="{w}" height="{CH}" rx="11" fill="url(#g-{col})" stroke="{stroke}" '
              f'stroke-width="{2.4 if hi else 1.4}" filter="url(#sh)"/>')
        s.text(x + 12, y + 22, title, WHITE, 12.5, weight="bold")
        for i, ln in enumerate(lines):
            s.text(x + 12, y + 41 + i * 17, ln, L.GREY if not hi else LIGHT["green"], 12)
        if mark:
            s.text(x + 12, y + 41 + 2 * 17 + 1, mark, "#ffaa55", 11.5)
        if hi:
            tw = L.tw("Linux 第一份 TCP", 12.5) + 18
            s.raw(f'<rect x="{x + w - tw - 6:.1f}" y="{y + CH - 11}" width="{tw:.1f}" height="22" rx="11" fill="{C["green"][1]}" stroke="#88ff88" stroke-width="1.2"/>')
            s.text(x + w - tw / 2 - 6, y + CH + 4, "Linux 第一份 TCP", "#0a0c10", 12.5, "middle", "bold")
cards()

# ---- 分段色带 ----
BAND_Y, BAND_H = 520, 96
segs = [
    (X(1974, 1), X(1982, 1), "1974 到 1981", "规则写下来：论文里有窗口，RFC 675 有窗口栏和三次握手，RFC 793 成为 TCP 的正式规格"),
    (X(1982, 1), X(1985, 7), "1982 到 1984", "实现很慢、小包太多，各补了一份文件；有了第一份被大家照着用的实现"),
    (X(1985, 7), X(1990, 1), "1986 到 1989", "吞吐骤降；窗口放大选项；RFC 1122 把前面这些收进主机要求"),
    (X(1990, 1), 1175, "1991 到 1992", "Linux 动手时没有网络代码，0.98 才有第一份 TCP"),
]
for i, (a, b, yrs, txt) in enumerate(segs):
    a2, b2 = a + (0 if i == 0 else 2), b - (0 if i == 3 else 2)
    last = i == 3
    col = "green" if last else "grey"
    s.raw(f'<rect x="{a2:.1f}" y="{BAND_Y}" width="{b2 - a2:.1f}" height="{BAND_H}" rx="10" fill="url(#g-{col})" '
          f'stroke="{EDGE[col]}" stroke-width="1.3"/>')
    s.pill(a2 + 10, BAND_Y + 9, yrs, "green" if last else "w", size=12)
    for j, ln in enumerate(L.wrap(txt, 12, b2 - a2 - 22)):
        s.text(a2 + 12, BAND_Y + 52 + j * 17, ln, WHITE if not last else LIGHT["green"], 12)

# ---- 图例 ----
ly = 650
x = 30
for col, lab in (("purple", "协议文件（论文、RFC、IEN）"), ("blue", "实现（4.2BSD、Linux 的版本）"),
                 ("red", "出事的"), ("green", "Linux 第一份 TCP")):
    s.raw(f'<rect x="{x}" y="{ly - 11}" width="22" height="16" rx="4" fill="url(#g-{col})" stroke="{EDGE[col]}" stroke-width="1.2"/>')
    s.text(x + 30, ly + 2, lab, GREY, 12)
    x += 30 + L.tw(lab, 12) + 30
s.text(x, ly + 2, "橙色小字：这份文件里写下了哪条硬条件（编号·短名）", "#ffaa55", 12)
s.text(30, ly + 26, "1992-05 的日期在存档里带问号；1983-07 取的是 4.2BSD 的 tcp.h 版本行 83/07/29", DIM, 11.5)

s.save("04-evo-z.svg")
