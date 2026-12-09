#!/usr/bin/env python3
"""pics/07-writeback.svg：§9 发数据和写文件，两条路上形状相同的零件；下面附写文件这一边量到的数。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "07-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

W, H = 1200, 950
s = L.Fig(W, H, "发数据和写文件：两条路上形状相同的零件",
          "左边是 TCP 发数据，右边是往文件里写；数据都从上往下走，下面是右边这条路上量到的数")
GT = "#8a95a5"
PAD = 11
LT = L.LIGHT
LX, RX, CW = 24, 606, 570
CARD = 280


def card(x, y, w, h, color, title, lines=(), tsize=13, lsize=11.5, dashed=False, bright=False):
    inner = w - 2 * PAD
    if dashed:
        s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="#ffffff" fill-opacity="0.025" '
              f'stroke="#7a8595" stroke-width="1.5" stroke-dasharray="7,5"/>')
    elif bright:
        s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="url(#g-grey)" '
              f'stroke="#f2f6fc" stroke-width="2.4" filter="url(#sh)"/>')
    else:
        s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="url(#g-{color})" '
              f'stroke="{L.EDGE[color]}" stroke-width="1.4" filter="url(#sh)"/>')
    cy = y + 21
    for ln in L.wrap(title, tsize, inner):
        s.text(x + PAD, cy, ln, "#c4cedc" if dashed else L.WHITE, tsize, weight="bold")
        cy += tsize + 3
    cy += 1
    for txt in lines:
        for ln in L.wrap(txt, lsize, inner):
            s.text(x + PAD, cy, ln, GT if dashed else L.GREY, lsize)
            cy += 15.5
    if cy - 11 > y + h:
        print(f"警告：放不下 {title} 底 {cy - 11:.0f} > {y + h}")


def lab(x, y, t, c, anchor="start", size=11.5, weight=None):
    s.text(x, y, t, LT.get(c, c), size, anchor, weight)


s.pill(LX, 74, "TCP：程序发数据", "blue", w=CW)
s.pill(RX, 74, "写文件：脏页回写", "orange", w=CW)

# 各层 y
Y1, Y2, Y4, Y5, Y6 = 108, 190, 322, 430, 506
SYS = 176

cols = [
    dict(x=LX, queue="发送队列", qdesc="拷进来就返回", lim="这条连接的发送缓冲区上限",
         limlab=["满了，write 睡下"], t4="软中断和定时器", d4=["程序不在也接着发"],
         t5="网络和对方", uplab=["确认和窗口：对方报"], up_y=235,
         e_left=("bright", "编号、确认、重发", None),
         e_right=("empty", "没有", "要确认对方收到，只能让对方回一句")),
    dict(x=RX, queue="页缓存里的脏页", qdesc="拷进来、打上脏的记号就返回", lim="全机脏页的上限",
         limlab=["超了，写的人睡，一次最多 200 毫秒"], t4="内核的回写线程",
         d4=["wb_workfn", "超过后台线，或者脏了超过 30 秒，就写"],
         t5="盘", uplab=["盘有多快：按最近写下去的量估"], up_y=360,
         e_left=("empty", "没有", "盘在本机，写完会报成败"),
         e_right=("bright", "fsync：等落盘了再返回", None)),
]
for c in cols:
    x = c["x"]
    # 层 1：程序 + 系统调用
    card(x + 16, Y1, CARD, 52, "blue", "程序", ["调 write"])
    s.raw(f'<path d="M {x} {SYS} H {x + CW}" stroke="#7a8595" stroke-width="1.6" stroke-dasharray="7,5" fill="none"/>')
    s.text(x + CW - 6, SYS - 4, "系统调用", L.GREY, 11.5, "end")
    # 层 2：先放数据的地方 + 上限
    card(x + 16, Y2, CARD, 80, "purple", c["queue"], [c["qdesc"]])
    s.slots(x + 27, Y2 + 56, "pppp.", 15, 4)
    card(x + 336, Y2, 218, 80, "red", c["lim"])
    # 红色虚线：上限指回程序
    s.flow(f"M {x + 445} {Y2} V 134 H {x + 298}", "red", 2, dash="6,4")
    lab(x + 312, 126, c["limlab"][0], "red")
    # 层 4、5
    card(x + 16, Y4, CARD, 76, "orange", c["t4"], c["d4"])
    card(x + 16, Y5, CARD, 52, "grey", c["t5"])
    # 向下的箭头
    s.vl(x + 156, Y1 + 52, Y2, color="w", sw=2.4)
    s.vl(x + 250, Y2 + 80, Y4, color="w", sw=2.4)
    s.vl(x + 156, Y4 + 76, Y5, color="w", sw=2.4)
    # 灰色虚线：慢的那头往回报
    s.flow(f"M {x + 296} {Y5 + 26} H {x + 316} V {c['up_y']} H {x + 298}", "d", 2, dash="6,4")
    lab(x + 328, Y5 + 22, c["uplab"][0], "#a8b3c2")

# 层 2 右栏：大字
s.text(RX + 16, 300, "256 MiB，44 毫秒全部返回", LT["purple"], 16, weight="bold")

# 第六行：有 / 没有 成对
EW = 262
for c in cols:
    x = c["x"]
    for pos, (kind, title, sub) in ((x + 16, c["e_left"]), (x + 292, c["e_right"])):
        if kind == "bright":
            card(pos, Y6, EW, 62, "grey", title, bright=True)
        else:
            card(pos, Y6, EW, 62, "grey", title, [sub], dashed=True)

# ---------------- 下半部：实验 ----------------
TY = 596
BH = 292
s.raw(f'<rect x="24" y="{TY}" width="1152" height="{BH}" rx="14" fill="#ffffff" fill-opacity="0.025" stroke="#4a566a" stroke-width="1.5"/>')
s.text(42, TY + 28, "量到的数（右边这条路，256 MiB，每次 write 64 KiB）", L.WHITE, 13.5, weight="bold")

rows = [
    ("写完就退出", [("44.4 毫秒全部返回", "w"), ("退出时脏页 262236 kB", "w"),
                   ("退出以后，内核写下去 256.2 MiB", "w")]),
    ("上限 16 MiB，盘限到每秒 10 MiB", [("全部写完用了 24.8 秒", "w"), ("约每秒 10.3 MiB，和盘一样快", "green"),
                                  ("脏页加正在写的页最高 16592 kB", "w")]),
    ("上限用默认值，盘限到每秒 10 MiB", [("43.4 毫秒全部返回", "w"), ("脏页没到线，写的人感觉不到盘慢", "w")]),
]
RH = 70
SZ = 15.5
for i, (label, segs) in enumerate(rows):
    cy = TY + 40 + RH * i + RH / 2
    if i:
        s.raw(f'<path d="M 42 {cy - RH / 2} H 1158" stroke="#2a3140" stroke-width="1"/>')
    wl = L.wrap(label, 12.5, 250)
    for k, ln in enumerate(wl):
        s.text(42, cy + 5 + (k - (len(wl) - 1) / 2) * 16, ln, "#c4cedc", 12.5, weight="bold")
    x = 320
    for k, (t, col) in enumerate(segs):
        green = col == "green"
        w = L.tw(t, 17 if green else SZ)
        s.text(x, cy + 6, t, LT["green"] if green else L.WHITE, 17 if green else SZ, weight="bold" if green else None)
        x += w
        if k < len(segs) - 1:
            s.hl(x + 10, x + 38, cy, color="w", sw=2)
            x += 50
    if x > 1170:
        print("警告：实验行太长", i, x)

s.text(42, TY + BH - 18, "只写 8 MiB 就退出：30.5 秒以后才开始写盘；过期时间改成 5 秒：10.0 秒", L.GREY, 12.5)

s.text(600, 926, "程序不一定在场、慢的那头有多快没人报、缓冲是共用的：硬条件形状相同，零件的形状就相同。",
       L.WHITE, 14, "middle", "bold")
s.save("07-writeback.svg")
