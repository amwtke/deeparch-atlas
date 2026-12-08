#!/usr/bin/env python3
"""pics/05-08-cwnd-exp.svg：§12 实验，窄路上不看拥塞窗口的发送方（没改的内核对改过的内核）。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "05-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

W, H = 1200, 1235
s = L.Fig(W, H, "§12 实验：窄路上，不看拥塞窗口的发送方",
          "上下两栏对着看，同一样东西画在同一个位置；上栏没改的内核 7.0.0-lab00，下栏改过的内核 7.0.0-lab08")
s.text(600, 86, "两栏用同一套 B1 的可调项：client 的发送缓冲区固定 4194304，", L.GREY, 12, "middle")
s.text(600, 103, "server 的接收缓冲区 4096 4194304 16777216", L.GREY, 12, "middle")

REDB, REDT = "#e05050", "#ff8888"
BLUE, BLUET = L.EDGE["blue"], L.LIGHT["blue"]
ORT, ORB = L.LIGHT["orange"], L.EDGE["orange"]
GRNT, GRNB = L.LIGHT["green"], L.EDGE["green"]
PURT, PURB = L.LIGHT["purple"], L.EDGE["purple"]

BAND_H = 444
B1 = 116
BOX_Y, BOX_H = 10, 316
CX, CW = 135, 470
RX, RW = 680, 230
SX, SW = 990, 190
LANE_H = 116


def kv(x, y, label, val, unit, vcol=L.WHITE, vsize=16, lcol=L.GREY, wt="bold"):
    if label:
        s.text(x, y, label, lcol, 12)
        x += L.tw(label, 12) + 6
    s.text(x, y, val, vcol, vsize, weight=wt)
    x += L.tw(val, vsize) + 4
    if unit:
        s.text(x, y, unit, lcol, 12)
        x += L.tw(unit, 12) + 4
    return x


def frame(x, y, w, h, name):
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="#ffffff" fill-opacity="0.035" '
          f'stroke="#ffffff" stroke-opacity="0.2" stroke-width="1.2"/>')
    s.text(x + 14, y + 22, name, L.GREY, 13, weight="bold")


def band(b, kind):
    base = kind == "base"
    by = b + BOX_Y
    ecol = BLUE if base else REDB
    s.raw(f'<rect x="20" y="{b}" width="1160" height="{BAND_H}" rx="14" fill="#ffffff" fill-opacity="0.028"/>')
    s.raw(f'<rect x="20" y="{b + 14}" width="5" height="{BAND_H - 28}" rx="2.5" fill="{ecol}"/>')
    s.text(38, by + 30, "没改的内核" if base else "改过的内核", L.WHITE, 15, weight="bold")
    s.text(38, by + 52, "7.0.0-lab00" if base else "7.0.0-lab08", BLUET if base else REDT, 12.5, weight="bold")
    frame(CX, by, CW, BOX_H, "client")
    frame(RX, by, RW, BOX_H, "router")
    frame(SX, by, SW, BOX_H, "server")

    # ---- 框之间的连线（两栏一样，调暗）----
    l1, l2 = by + 56, by + 112
    with s.dim(0.62):
        s.raw(f'<line x1="{CX + CW}" y1="{l1}" x2="{RX}" y2="{l1}" stroke="#8a95a5" stroke-width="5" stroke-linecap="round"/>')
        s.raw(f'<line x1="{RX + RW}" y1="{l2}" x2="{SX}" y2="{l2}" stroke="#8a95a5" stroke-width="5" stroke-linecap="round"/>')
        s.text((CX + CW + RX) / 2, l1 - 10, "10.0.1.2", L.GREY, 11.5, "middle")
        s.text((RX + RW + SX) / 2, l2 - 10, "10.0.2.2", L.GREY, 11.5, "middle")
        s.text((RX + RW + SX) / 2, l2 + 24, "端口 9000", L.GREY, 11.5, "middle")

    # ---- client：程序 ----
    px, py, pw, ph = CX + 12, by + 34, CW - 24, 40
    with s.dim(0.62):
        s.raw(f'<rect x="{px}" y="{py}" width="{pw}" height="{ph}" rx="10" fill="url(#g-blue)" stroke="{BLUE}" stroke-width="1.3"/>')
        s.text(px + 12, py + 17, "xfer.py client", L.WHITE, 13, weight="bold")
        s.text(px + 12, py + 33, "Python 的 socket，一次 send 256 KiB，传 20 MB", L.GREY, 12)

    # ---- client：连接记录卡片 ----
    cx, cy, cw, ch = CX + 12, by + 84, 322, 192
    s.raw(f'<rect x="{cx}" y="{cy}" width="{cw}" height="{ch}" rx="11" fill="url(#g-purple)" stroke="{PURB}" stroke-width="1.6" filter="url(#sh)"/>')
    s.text(cx + 10, cy + 21, "连接记录", L.WHITE, 14, weight="bold")
    s.text(cx + 88, cy + 21, "取样点：", L.GREY, 12)
    TX, TW = cx + 104, 124
    SC = 1.2
    cwnd, unacked = (80, 80) if base else (2, 1661)
    rows = [("窗口 snd_cwnd", cwnd, PURT, "#b070ff", cy + 50), ("在途 unacked", unacked, GRNT if base else REDT,
                                                                 GRNB if base else REDB, cy + 80)]
    for lab, v, tcol, bcol, yy in rows:
        s.text(cx + 10, yy + 4, lab, L.GREY, 12)
        s.raw(f'<rect x="{TX}" y="{yy - 8}" width="{TW}" height="16" rx="4" fill="#ffffff" fill-opacity="0.06"/>')
        bw = max(3, min(TW, v * SC))
        s.raw(f'<rect x="{TX}" y="{yy - 8}" width="{bw:g}" height="16" rx="4" fill="{bcol}"/>')
        if v * SC > TW:   # 画不下：一路画到头，再加两个箭头表示还没完
            for k in range(2):
                xx = TX + TW + 3 + k * 6
                s.raw(f'<path d="M{xx},{yy - 6} L{xx + 5},{yy} L{xx},{yy + 6}" fill="none" stroke="{bcol}" stroke-width="2"/>')
        nx = TX + TW + 28
        kv(nx, yy + 6, "", str(v), "个", tcol, 17)
    # 整遍最大
    my = cy + 112
    s.text(cx + 10, my, "整遍采样最大", L.GREY, 12)
    xx = cx + 10 + L.tw("整遍采样最大", 12) + 8
    xx = kv(xx, my + 1, "窗口", "80" if base else "192", "", PURT, 15)
    xx = kv(xx + 4, my + 1, "unacked", "107" if base else "2067", "", GRNT if base else REDT, 15)
    s.text(cx + 10, my + 24, "unacked 比窗口大：", L.GREY, 12)
    xx = cx + 10 + L.tw("unacked 比窗口大：", 12) + 6
    xx = kv(xx, my + 25, "", "2" if base else "89", "", L.WHITE if base else REDT, 15)
    s.text(xx, my + 24, "/ 32 次采样" if base else "/ 89 次采样", L.GREY, 12)
    if not base:
        s.text(cx + 10, my + 46, "取样点里 1661 个：已收到 284，判成丢了 1377", REDT, 11.5)
        s.text(cx + 10, my + 62, "按公式算在途只有 2（正在重发的）", L.GREY, 11.5)
    # 发送缓冲区卡片（紧挨连接记录）
    bx, bw_ = cx + cw + 8, CW - 24 - cw - 8
    s.raw(f'<rect x="{bx}" y="{cy}" width="{bw_}" height="{ch}" rx="11" fill="url(#g-purple)" stroke="{PURB}" stroke-width="1.4"/>')
    s.text(bx + 10, cy + 21, "发送缓冲区", L.WHITE, 13, weight="bold")
    s.text(bx + 10, cy + 46, "上限(字节)", L.GREY, 11.5)
    s.text(bx + 10, cy + 66, "4194304", PURT, 15, weight="bold")
    if not base:
        s.text(bx + 10, cy + 96, "已排队字节", L.GREY, 11.5)
        s.text(bx + 10, cy + 112, "最大", L.GREY, 11.5)
        s.text(bx + 10, cy + 134, "3520817", REDT, 15, weight="bold")
    # 对方窗口
    sy_ = cy + ch + 20
    s.text(cx + 2, sy_, "对方窗口 snd_wnd：", L.GREY, 12)
    xw = cx + 2 + L.tw("对方窗口 snd_wnd：", 12) + 4
    lo, hi = ("2974208", "3194880") if base else ("2136064", "7122944")
    xw = kv(xw, sy_, "", lo, "到", L.WHITE, 13)
    xw = kv(xw, sy_, "", hi, "", L.WHITE, 13)
    if not base:
        s.text(xw + 2, sy_, "没到顶", L.GREY, 12)

    # ---- router ----
    with s.dim(0.62):
        s.text(RX + 14, by + 52, "eth-c 往 client", L.WHITE, 12, weight="bold")
        s.text(RX + 14, by + 70, "延迟 20 毫秒", L.GREY, 12.5)
        s.text(RX + 14, by + 100, "eth-s 往 server", L.WHITE, 12, weight="bold")
        s.text(RX + 14, by + 118, "延迟 20 毫秒", L.GREY, 12.5)
        s.text(RX + 14, by + 138, "再接 tbf 队列：", L.GREY, 12.5)
        s.text(RX + 14, by + 156, "10 Mbit，突发 6000 字节", L.GREY, 12)
        s.text(RX + 14, by + 174, "队列上限 75000 字节", L.GREY, 12)
    # tbf 队列：一格一格，上栏几乎空，下栏灌满
    qx, qy = RX + 14, by + 186
    s.slots(qx, qy, "aaaaaaaaaaaaaa" if not base else "a.............", 11, 3)
    s.text(qx, qy + 26, "队列（示意）", L.GREY, 11.5)
    dx = qx + 13 * 14 + 5
    s.flow(f"M {dx} {qy + 13} V {qy + 30}", color="red", sw=2.4)
    s.text(dx - 8, qy + 38, "丢", REDT, 12, "end", "bold")
    ny = by + BOX_H - 12
    kv(RX + 14, ny, "窄路丢", "15" if base else "9280", "个包", L.WHITE if base else REDT, 17)

    # ---- server ----
    sx = SX + 12
    with s.dim(0.62):
        s.raw(f'<rect x="{sx}" y="{by + 34}" width="{SW - 24}" height="62" rx="10" fill="url(#g-blue)" stroke="{BLUE}" stroke-width="1.3"/>')
        s.text(sx + 10, by + 58, "xfer.py server", L.WHITE, 13, weight="bold")
        s.text(sx + 10, by + 78, "读到对方关写端为止", L.GREY, 12)

    # ---- 线上 ----
    y0 = b + BOX_Y + BOX_H + 4
    ly = y0 + 34
    x_from, x_to = CX + 380, SX + 95
    bot = by + BOX_H
    # 取样小卡片，挂在 client 框下沿
    s.raw(f'<rect x="{CX + 12}" y="{bot + 8}" width="190" height="42" rx="8" fill="url(#g-grey)" stroke="{L.EDGE["grey"]}" stroke-width="1.1"/>')
    s.text(CX + 22, bot + 26, "采样：每 0.5 秒记一次", L.GREY, 12)
    s.text(CX + 22, bot + 42, "ss -tin 和 ss -tm", L.GREY, 12)
    if base:
        s.flow(f"M {x_from} {bot + 1} V {ly} H {x_to} V {bot + 3}", "blue", sw=7)
        xm = (x_from + x_to) / 2
        s.text(xm, ly - 14, "用时 16.821 秒（第二遍 16.826）", BLUET, 16, "middle", "bold")
        s.text(1160, y0 + 98, "重发 30 段，超时 0 次", L.WHITE, 15, "end", "bold")
    else:
        xs = x_from + 130
        s.flow(f"M {x_from} {bot + 1} V {ly} H {xs}", "blue", sw=3, dash="9,7", head=False)
        s.flow(f"M {xs + 30} {ly} H {xs + 100}", "blue", sw=3, dash="9,7", head=False)
        s.flow(f"M {xs + 130} {ly} H {x_to} V {bot + 3}", "blue", sw=3, dash="9,7")
        xm = (x_from + x_to) / 2
        s.text(xm, ly - 14, "用时 46.188 秒（第二遍 46.035）", REDT, 16, "middle", "bold")
        # 重发：红色小箭头往回绕
        for i in range(4):
            xa = x_to - 60 - i * 110
            s.flow(f"M {xa} {ly + 10} C {xa - 10} {ly + 28} {xa - 50} {ly + 28} {xa - 60} {ly + 10}", "red", sw=2.2)
        s.text(x_from + 20, ly + 20, "重发", REDT, 12, "start", "bold")
        s.text(1160, y0 + 98, "重发 10055 段，超时 51 次", REDT, 15, "end", "bold")
        s.text(1160, y0 + 114, "其中超时以后重发 9270 段，快速重发 734 段", L.GREY, 11.5, "end")
    # 确认（回程）
    ry = y0 + 70
    s.flow(f"M {x_to} {ry} H {x_from + 40}", "d", sw=2.2, dash="7,5")
    s.text(x_from + 52, ry + 18, "确认，往返约 40 毫秒", L.GREY, 12)


band(B1, "base")
B2 = B1 + BAND_H + 6 + 140 + 8
band(B2, "mod")

# ---------------- 对比带：另外三组实验 ----------------
sy = B1 + BAND_H + 6
SH = 140
s.raw(f'<rect x="20" y="{sy}" width="1160" height="{SH}" rx="12" fill="#ffffff" fill-opacity="0.07" stroke="#ffffff" stroke-opacity="0.18"/>')
s.text(38, sy + 22, "另外三组实验", L.WHITE, 14, weight="bold")
s.text(1160, sy + 22, "每格：第 1 遍 / 第 2 遍；左没改（蓝），右改过（红）", L.GREY, 12, "end")
cols = [38, 250, 590, 850]
heads = ["组", "用时（秒）", "窄路丢包（个）", "其他"]
for x, h_ in zip(cols, heads):
    s.text(x, sy + 44, h_, L.DIM, 12, weight="bold")


def pair(x, y, a, b, unit=""):
    s.text(x, y, a, BLUET, 14, weight="bold")
    x += L.tw(a, 14) + 8
    s.text(x, y, "对", L.GREY, 12)
    x += 12 + 8
    s.text(x, y, b, REDT, 14, weight="bold")


rows = [
    ("A1 默认，一条 20 MB", "16.857 / 16.819", "58.801 / 100.337", "18 / 13", "10034 / 1879", "超时 0 / 0 对 72 / 3；第 2 遍没传完"),
    ("A4 四条各 8 MB", "27.016 / 27.146", "50.061 / 45.386", "136 / 120", "9678 / 9574", ""),
    ("B1 缓冲区 4 MiB", "见上下两栏", None, "见上下两栏", None, ""),
    ("B2 缓冲区 16 MiB", "16.816 / 16.815", "28.290 / 27.586", "15 / 15", "7001 / 7253", "改过的在途最大 7133；缓冲区上限 16777216"),
]
for i, (g, t1, t2, d1, d2, extra) in enumerate(rows):
    y = sy + 70 + i * 21
    s.text(cols[0], y, g, L.WHITE, 12.5)
    if t2 is None:
        s.text(cols[1], y, t1, L.GREY, 13)
        s.text(cols[2], y, d1, L.GREY, 13)
    else:
        pair(cols[1], y, t1, t2)
        pair(cols[2], y, d1, d2)
    if extra:
        s.text(cols[3], y, extra, L.GREY, 11.5)

# ---------------- 最下面 ----------------
ey = B2 + BAND_H + 26
def para(x, y, text, color, size=12.5, n=22, anchor="start"):
    for i, ln in enumerate(L.wrap(text, size, n * size)):
        s.text(x, y + i * 18, ln, color, size, anchor)

para(40, ey, "没改的内核里，在途数始终贴着窗口，窄路上几乎不丢；改过的内核里，在途数远大于窗口，窄路队列被灌满，丢包、超时一大堆。", L.WHITE, 13)
para(450, ey, "发包的都是正常的程序和正常的连接，没有造包、改包；四组里发送方都是同一种内核，没有测“不看窗口的发送方挤占别的连接”。", L.GREY, 12)
para(830, ey, "A1 在改过的内核上两遍差得很大，只能看量级；和时间有关的数，是两台实验机有时同时在跑的情况下量的。", L.GREY, 12)

s.save("05-08-cwnd-exp.svg")
