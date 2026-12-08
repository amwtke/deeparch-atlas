#!/usr/bin/env python3
"""pics/05-11-nagle-exp.svg：§15 实验，每 100 微秒写 1 字节，线上有多少个包（没改的内核对改过的内核）。"""
import importlib.util
import math
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "05-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

BAND_H = 316
B1 = 84
STRIP_Y = B1 + BAND_H + 8
STRIP_H = 58
B2 = STRIP_Y + STRIP_H + 8
END_Y = B2 + BAND_H
W, H = 1200, END_Y + 140

s = L.Fig(W, H, "§15 实验：每 100 微秒写 1 字节，线上有多少个包",
          "上下两栏对着看，同一样东西画在同一个位置；上栏没改的内核 7.0.0-lab00，下栏改过的内核 7.0.0-lab11。"
          "图画的是 dflt 那一轮，右侧的条形图是七轮的包数。")

REDB, REDT = "#e05050", "#ff8888"
BLUE, BLUET = L.EDGE["blue"], L.LIGHT["blue"]
ORB, ORT = L.EDGE["orange"], L.LIGHT["orange"]
PURT = L.LIGHT["purple"]
GREYT = "#8a95a5"

BOX_Y, BOX_H = 10, 200
CX, CW = 130, 330
RX, RW = 526, 124
SX, SW = 716, 174
CH_X, CH_W = 905, 275            # 右端条形图区
PROG_W = 156
CARD_X, CARD_W = 306, 148        # client 框里的“攒着的数据”卡片


def kv(x, y, label, val, unit, vcol=L.WHITE, vsize=17, lcol=L.GREY):
    """一行：小字名称 + 大字数 + 小字单位；返回右端 x。"""
    s.text(x, y, label, lcol, 12)
    x += L.tw(label, 12) + 5
    s.text(x, y, val, vcol, vsize, weight="bold")
    x += L.tw(val, vsize) + 4
    if unit:
        s.text(x, y, unit, lcol, 12)
        x += L.tw(unit, 12)
    return x


def frame(x, y, w, h, name):
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="#ffffff" fill-opacity="0.035" '
          f'stroke="#ffffff" stroke-opacity="0.2" stroke-width="1.2"/>')
    s.text(x + 14, y + 22, name, L.GREY, 13, weight="bold")


# 七轮的包数：(轮名, 没改的(第一遍, 显示), 改过的(第一遍, 显示), 两边一样?)
ROUNDS = [("dflt", (48, "48（47）"), (10000, "10000"), False),
          ("noac", (46, "46（46）"), (10000, "10000"), False),
          ("nodelay", (10000, "10000"), (10000, "10000"), True),
          ("nodelay_noac", (10000, "10000"), (10000, "10000"), True),
          ("quickack", (46, "46（46）"), (10000, "10000"), False),
          ("dack_hold", (29, "29（29）"), (10000, "10000"), False),
          ("iw10", (9214, "9214（9177）"), (9187, "9187（9206）"), True)]


def chart(by, base):
    """右端的小条形图：对数刻度。上栏画没改的内核，下栏画改过的内核，行次、位置、比例都一样。"""
    s.raw(f'<rect x="{CH_X}" y="{by}" width="{CH_W}" height="{BOX_H}" rx="12" fill="#ffffff" fill-opacity="0.035" '
          f'stroke="#ffffff" stroke-opacity="0.2" stroke-width="1.2"/>')
    s.text(CH_X + 12, by + 22, "七轮带数据的包数", L.GREY, 13, weight="bold")
    s.text(CH_X + CH_W - 12, by + 22, "对数刻度", GREYT, 11.5, "end")
    x0, mx = CH_X + 104, 80
    # 刻度：100 和 10000
    for v in (100, 10000):
        gx = x0 + math.log10(v) / 4 * mx
        s.raw(f'<line x1="{gx:.1f}" y1="{by + 44}" x2="{gx:.1f}" y2="{by + BOX_H - 8}" stroke="#ffffff" stroke-opacity="0.12" stroke-dasharray="3,3"/>')
        s.text(gx, by + 40, str(v), GREYT, 11.5, "middle")
    y = by + 56
    for i, (name, bs, ms, same) in enumerate(ROUNDS):
        v1, txt = bs if base else ms
        ry = y + i * 20
        op = 0.5 if same else 1.0
        if name == "dflt":
            s.raw(f'<rect x="{CH_X + 5}" y="{ry - 14}" width="{CH_W - 10}" height="19" rx="5" fill="#ffffff" fill-opacity="0.07"/>')
            s.raw(f'<rect x="{CH_X + 5}" y="{ry - 14}" width="3" height="19" rx="1.5" fill="{PURT}"/>')
        s.raw(f'<g opacity="{op}">')
        s.text(CH_X + 14, ry, name, L.GREY, 11.5)
        bl = max(2.0, math.log10(v1) / 4 * mx)
        col = BLUE if base else REDB
        s.raw(f'<rect x="{x0}" y="{ry - 10}" width="{bl:.1f}" height="11" rx="2.5" fill="{col}" fill-opacity="0.9"/>')
        s.text(x0 + bl + 6, ry, txt, PURT if base else REDT, 11.5, weight="bold")
        s.raw('</g>')


def band(b, kind):
    """kind: 'base' 没改的内核；'mod' 改过的内核。"""
    base = kind == "base"
    by = b + BOX_Y
    ecol = BLUE if base else REDB
    s.raw(f'<rect x="20" y="{b}" width="1160" height="{BAND_H}" rx="14" fill="#ffffff" fill-opacity="0.028"/>')
    s.raw(f'<rect x="20" y="{b + 14}" width="5" height="{BAND_H - 28}" rx="2.5" fill="{ecol}"/>')
    s.text(38, by + 30, "没改的内核" if base else "改过的内核", L.WHITE, 15, weight="bold")
    s.text(38, by + 52, "7.0.0-lab00" if base else "7.0.0-lab11", BLUET if base else REDT, 12.5, weight="bold")
    frame(CX, by, CW, BOX_H, "client")
    frame(RX, by, RW, BOX_H, "router")
    frame(SX, by, SW, BOX_H, "server")
    # ---- 连线（两栏一样，调暗）----
    my = by + 100
    with s.dim(0.6):
        s.raw(f'<line x1="{CX + CW}" y1="{my}" x2="{RX}" y2="{my}" stroke="#8a95a5" stroke-width="5" stroke-linecap="round"/>')
        s.raw(f'<line x1="{RX + RW}" y1="{my}" x2="{SX}" y2="{my}" stroke="#8a95a5" stroke-width="5" stroke-linecap="round"/>')
        s.text((CX + CW + RX) / 2, my - 10, "10.0.1.2", L.GREY, 11.5, "middle")
        s.text((RX + RW + SX) / 2, my - 10, "10.0.2.2", L.GREY, 11.5, "middle")
        s.text((RX + RW + SX) / 2, my + 22, "端口 9000", L.GREY, 11.5, "middle")
    # ---- client：程序（两栏一样，调暗）----
    px, py, ph = CX + 12, by + 34, 82
    with s.dim(0.62):
        s.raw(f'<rect x="{px}" y="{py}" width="{PROG_W}" height="{ph}" rx="10" fill="url(#g-blue)" stroke="{BLUE}" stroke-width="1.3"/>')
        s.text(px + 12, py + 24, "client 程序", L.WHITE, 13, weight="bold")
        for i, ln in enumerate(["每 100 微秒写 1 字节", "共写 10000 次，", "约 1 秒写完"]):
            s.text(px + 12, py + 43 + i * 16, ln, L.GREY, 12)
        kv(px, by + 150, "初始拥塞窗口", "1000", "")
        s.text(px, by + 172, "写完再等 1.5 秒才 close", L.GREY, 11.5)
    # ---- client：写到 0.6 秒时的连接状态 ----
    cx, cy, cw, ch = CARD_X, by + 34, CARD_W, 164
    ix = cx + 10
    if base:
        s.raw(f'<rect x="{cx}" y="{cy}" width="{cw}" height="{ch}" rx="11" fill="url(#g-orange)" stroke="{ORB}" stroke-width="2" filter="url(#sh)"/>')
        s.text(ix, cy + 22, "攒着的数据", L.WHITE, 13, weight="bold")
        s.text(ix, cy + 39, "写到 0.6 秒时", L.GREY, 12)
        kv(ix, cy + 62, "在途", "1", "个包", ORT)
        s.text(ix, cy + 77, "unacked:1", GREYT, 11.5)
        kv(ix, cy + 101, "攒着", "82", "字节", ORT, 19)
        s.text(ix, cy + 116, "notsent:82", GREYT, 11.5)
        kv(ix, cy + 139, "已发", "28", "个包", L.WHITE)
        s.text(ix, cy + 154, "data_segs_out:28", GREYT, 11.5)
    else:
        s.raw(f'<rect x="{cx}" y="{cy}" width="{cw}" height="{ch}" rx="11" fill="url(#g-grey)" stroke="#5c6675" stroke-width="1.6"/>')
        s.text(ix, cy + 22, "攒着的数据", "#a8b3c2", 13, weight="bold")
        s.text(ix, cy + 39, "写到 0.6 秒时", L.GREY, 12)
        kv(ix, cy + 62, "在途", "200", "个包", REDT)
        s.text(ix, cy + 77, "unacked:200", GREYT, 11.5)
        s.text(ix, cy + 101, "攒着  没单独量", "#6b7585", 12)
        kv(ix, cy + 139, "已发", "5774", "个包", REDT)
        s.text(ix, cy + 154, "data_segs_out:5774", GREYT, 11.5)
    # ---- router（两栏一样，调暗）----
    with s.dim(0.62):
        rcx = RX + RW / 2
        s.text(rcx, by + 66, "两个出口各加", L.GREY, 12, "middle")
        s.text(rcx, by + 92, "10 毫秒", L.WHITE, 19, "middle", "bold")
        s.text(rcx, by + 126, "延迟，来回约", L.GREY, 12, "middle")
        s.text(rcx, by + 152, "20 毫秒", L.WHITE, 18, "middle", "bold")
        s.text(rcx, by + 180, "没加丢包，没限速", L.GREY, 11.5, "middle")
    # ---- server（两栏一样，调暗）+ tcpdump ----
    sx = SX + 10
    with s.dim(0.62):
        s.raw(f'<rect x="{sx}" y="{by + 34}" width="{SW - 20}" height="74" rx="10" fill="url(#g-blue)" stroke="{BLUE}" stroke-width="1.3"/>')
        s.text(sx + 12, by + 58, "server 程序", L.WHITE, 13, weight="bold")
        s.text(sx + 12, by + 78, "一直在 read 里等，", L.GREY, 12)
        s.text(sx + 12, by + 95, "只读不回", L.GREY, 12)
    s.raw(f'<rect x="{sx}" y="{by + 130}" width="{SW - 20}" height="52" rx="10" fill="url(#g-purple)" stroke="{L.EDGE["purple"]}" stroke-width="1.3"/>')
    s.raw(f'<circle cx="{sx + 20}" cy="{by + 156}" r="9" fill="none" stroke="{PURT}" stroke-width="1.6"/>')
    s.raw(f'<circle cx="{sx + 20}" cy="{by + 156}" r="3.5" fill="{PURT}"/>')
    s.text(sx + 38, by + 152, "tcpdump 抓包", L.WHITE, 12, weight="bold")
    s.text(sx + 38, by + 169, "server 一侧网卡", L.GREY, 11.5)

    # ---- 线上：client 到 server，一排小方块 ----
    y0 = b + BOX_Y + BOX_H
    ly = y0 + 30
    s.pill(CX, y0 + 12, "线上", "w", w=52)
    x_from, x_to = 270, 803
    s.flow(f"M {x_from} {y0 + 1} V {ly} H {x_to} V {y0 + 3}", "blue" if base else "red", sw=5)
    lo, hi = x_from + 14, x_to - 16
    if base:
        n = 48
        pitch = (hi - lo) / (n - 1)
        for i in range(n):
            s.raw(f'<rect x="{lo + i * pitch - 3:.1f}" y="{ly - 3.5}" width="7" height="7" rx="1.5" fill="{BLUET}"/>')
    else:
        pitch = 3.6
        n = int((hi - lo) / pitch)
        for i in range(n):
            s.raw(f'<rect x="{lo + i * pitch:.1f}" y="{ly - 4}" width="3" height="8" fill="{BLUET}"/>')
    # ---- 线上的数 ----
    cy1, cy2 = y0 + 62, y0 + 84
    if base:
        s.text(CX, cy1, "带数据的包", L.GREY, 12)
        x = CX + L.tw("带数据的包", 12) + 6
        s.text(x, cy1 + 1, "48", PURT, 19, weight="bold")
        s.text(x + L.tw("48", 19) + 4, cy1, "个（第二遍 47 个）", L.GREY, 12)
        s.text(CX, cy2, "线上共 13168 字节，最大包 249 到 251 字节", L.GREY, 12)
        s.text(560, cy1, "相邻两个包间隔的中位数", L.GREY, 12)
        x = 560 + L.tw("相邻两个包间隔的中位数", 12) + 6
        s.text(x, cy1 + 1, "约 22 到 24", PURT, 19, weight="bold")
        s.text(x + L.tw("约 22 到 24", 19) + 4, cy1, "毫秒", L.GREY, 12)
    else:
        s.text(CX, cy1, "带数据的包", L.GREY, 12)
        x = CX + L.tw("带数据的包", 12) + 6
        s.text(x, cy1 + 1, "10000", REDT, 19, weight="bold")
        s.text(x + L.tw("10000", 19) + 4, cy1, "个", L.GREY, 12)
        s.text(CX, cy2, "线上共 670000 字节，最大包 1 字节", L.GREY, 12)
        s.text(560, cy1, "相邻两个包间隔的中位数", L.GREY, 12)
        x = 560 + L.tw("相邻两个包间隔的中位数", 12) + 6
        s.text(x, cy1 + 1, "0.10", REDT, 19, weight="bold")
        s.text(x + L.tw("0.10", 19) + 4, cy1, "毫秒，等于写的间隔", L.GREY, 12)
        s.text(CX + 245, cy2, "小方块是示意，数以字为准", GREYT, 11.5)
    s.text(560, cy2, "自动合并计数 TcpExtTCPAutoCorking 0", GREYT, 11.5)
    chart(by, base)


band(B1, "base")
band(B2, "mod")

# ---------------- 对比带 ----------------
sy = STRIP_Y
s.raw(f'<rect x="20" y="{sy}" width="1160" height="{STRIP_H}" rx="12" fill="#ffffff" fill-opacity="0.07" stroke="#ffffff" stroke-opacity="0.18"/>')
s.text(38, sy + 34, "两栏对比", L.WHITE, 14, weight="bold")


def pair(x, label, a, b_, ua="", ub=""):
    s.text(x, sy + 22, label, L.GREY, 12)
    yy = sy + 46
    s.text(x, yy, a, PURT, 17, weight="bold")
    x += L.tw(a, 17) + 3
    if ua:
        s.text(x, yy, ua, L.GREY, 12)
        x += L.tw(ua, 12) + 3
    s.text(x, yy, "对", L.GREY, 12)
    x += 12 + 6
    s.text(x, yy, b_, REDT, 17, weight="bold")
    x += L.tw(b_, 17) + 3
    if ub:
        s.text(x, yy, ub, L.GREY, 12)


pair(140, "带数据的包", "46 到 48", "10000", "个", "个")
pair(450, "线上字节（dflt 两遍）", "13168 / 13102", "670000", "", "")
pair(830, "相邻包间隔的中位数", "约 22 到 24", "0.10", "毫秒", "毫秒")

# ---------------- 最下面 ----------------
ey = END_Y + 32
s.text(40, ey, "没改的内核里，client 在等确认的时候攒数据；改过的内核里，每次 write 立刻一个包。", L.WHITE, 14, weight="bold")
notes = [
    "条形图里 nodelay、nodelay_noac、iw10 三轮，client 设了 TCP_NODELAY，没改的内核上这个判断本来就是“不用等”，所以两边一样（调暗的几行）。",
    "iw10 的包数少于 10000 是拥塞窗口的作用：写到一半时拥塞窗口是 369（base-iw10.log）和 357（mod-iw10.log）。",
    "dack_hold 一轮 server 不 read：没改的内核包长是 16 个 200 字节、10 个 610 字节、另有 3 个零散的；改过的内核全是 1 字节。",
    "610 字节对应的约 61 毫秒是从包长算的，日志里没有逐个包的间隔。",
    "搭法是三个网络命名空间，来回约 20 毫秒，不能直接当成真实网络上的数；发包的都是正常的程序和连接，没有自己造包。",
]
for i, t in enumerate(notes):
    if L.tw(t, 12) > 1140:
        print("警告：注释太宽", t, L.tw(t, 12))
    s.text(40, ey + 26 + i * 18, t, L.GREY, 12)

s.save("05-11-nagle-exp.svg")
