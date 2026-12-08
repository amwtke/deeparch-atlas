#!/usr/bin/env python3
"""pics/05-09-sndbuf-exp.svg：§13 实验一，对方一个字节都不读，write 收下多少（没改的内核对改过的内核）。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "05-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

W, H = 1200, 1006
s = L.Fig(W, H, "§13 实验一：对方一个字节都不读，write 收下多少",
          "上下两栏对着看，同一样东西画在同一个位置；上栏没改的内核 7.0.0-lab00，下栏改过的内核 7.0.0-lab09")

REDB, REDT = "#e05050", "#ff8888"
BLUE, BLUET = L.EDGE["blue"], L.LIGHT["blue"]
ORB, ORT = L.EDGE["orange"], L.LIGHT["orange"]
PUT = L.LIGHT["purple"]
GREYT = "#8a95a5"

BAND_H = 300
B1 = 84
STRIP_Y = B1 + BAND_H + 6
B2 = STRIP_Y + 44 + 6
BOX_Y, BOX_H = 10, 206
CX, CW = 135, 420
RX, RW = 625, 170
SX, SW = 870, 300


def frame(x, y, w, h, name):
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="#ffffff" fill-opacity="0.035" '
          f'stroke="#ffffff" stroke-opacity="0.2" stroke-width="1.2"/>')
    s.text(x + 14, y + 22, name, L.GREY, 13, weight="bold")


def kv(x, y, label, val, unit, vcol=L.WHITE, vsize=17):
    s.text(x, y, label, L.GREY, 12)
    x += L.tw(label, 12) + 6
    s.text(x, y, val, vcol, vsize, weight="bold")
    x += L.tw(val, vsize) + 4
    if unit:
        s.text(x, y, unit, L.GREY, 12)
        x += L.tw(unit, 12)
    return x


def band(b, kind):
    base = kind == "base"
    by = b + BOX_Y
    ecol = BLUE if base else REDB
    s.raw(f'<rect x="20" y="{b}" width="1160" height="{BAND_H}" rx="14" fill="#ffffff" fill-opacity="0.028"/>')
    s.raw(f'<rect x="20" y="{b + 14}" width="5" height="{BAND_H - 28}" rx="2.5" fill="{ecol}"/>')
    s.text(38, by + 30, "没改的内核" if base else "改过的内核", L.WHITE, 15, weight="bold")
    s.text(38, by + 52, "7.0.0-lab00" if base else "7.0.0-lab09", BLUET if base else REDT, 12.5, weight="bold")
    frame(CX, by, CW, BOX_H, "client")
    frame(RX, by, RW, BOX_H, "router")
    frame(SX, by, SW, BOX_H, "server")

    # ---- 网线（两栏一样，调暗）----
    my = by + 104
    with s.dim(0.6):
        s.raw(f'<line x1="{CX + CW}" y1="{my}" x2="{RX}" y2="{my}" stroke="#8a95a5" stroke-width="5" stroke-linecap="round"/>')
        s.raw(f'<line x1="{RX + RW}" y1="{my}" x2="{SX}" y2="{my}" stroke="#8a95a5" stroke-width="5" stroke-linecap="round"/>')
        s.text((CX + CW + RX) / 2, my - 10, "10.0.1.2", L.GREY, 12, "middle")
        s.text((RX + RW + SX) / 2, my - 10, "10.0.2.2", L.GREY, 12, "middle")
        s.text((RX + RW + SX) / 2, my + 22, "端口 9000", L.GREY, 12, "middle")
    # ---- router（两栏一样，调暗）----
    with s.dim(0.62):
        rcx = RX + RW / 2
        s.text(rcx, by + 96, "只转发", L.WHITE, 16, "middle", "bold")
        s.text(rcx, by + 124, "不加延迟，", L.GREY, 12.5, "middle")
        s.text(rcx, by + 144, "不限速", L.GREY, 12.5, "middle")

    # ---- client：程序（两栏一样，调暗）----
    px, py, pw, ph = CX + 12, by + 34, 200, 54
    with s.dim(0.7):
        s.raw(f'<rect x="{px}" y="{py}" width="{pw}" height="{ph}" rx="10" fill="url(#g-blue)" stroke="{BLUE}" stroke-width="1.3"/>')
        s.text(px + 12, py + 22, "阻塞写，每次 256 KiB", L.WHITE, 13, weight="bold")
        s.text(px + 12, py + 42, "SO_SNDTIMEO 4 秒", L.GREY, 12)
    # ---- client：量到的数（左下，两栏同位置）----
    r1, r2, r3, r4, r5 = by + 114, by + 138, by + 156, by + 178, by + 198
    s.text(px, r1, "write 收下", L.GREY, 12)
    nbig = "509480" if base else "1610612736"
    nx0 = px + L.tw("write 收下", 12) + 10
    s.text(nx0, r1, nbig, BLUET if base else REDT, 16, weight="bold")
    s.text(nx0 + L.tw(nbig, 16) + 4, r1, "字节", L.GREY, 12)
    s.text(px, r2, "停下原因", L.GREY, 12)
    x2_ = px + L.tw("停下原因", 12) + 10
    if base:
        s.text(x2_, r2, "stall", L.WHITE, 14, weight="bold")
        s.text(px, r3, "（4 秒一个字节没写进去）", L.GREY, 12)
        s.text(px, r4, "最后一次 write 等了", L.GREY, 12)
        x4_ = px + L.tw("最后一次 write 等了", 12) + 8
        s.text(x4_, r4, "4.03", BLUET, 16, weight="bold")
        s.text(x4_ + L.tw("4.03", 16) + 4, r4, "秒", L.GREY, 12)
    else:
        s.text(x2_, r2, "cap", L.WHITE, 14, weight="bold")
        s.text(px, r3, "（脚本数到 1536 MiB 自己停）", L.GREY, 12)
        s.text(px, r4, "write 没等过，最长一次", L.GREY, 12)
        x4_ = px + L.tw("write 没等过，最长一次", 12) + 8
        s.text(x4_, r4, "0.00", REDT, 16, weight="bold")
        s.text(x4_ + L.tw("0.00", 16) + 4, r4, "秒", L.GREY, 12)
        s.text(px, r5, "用时", L.GREY, 12)
        s.text(px + 36, r5, "0.08", REDT, 16, weight="bold")
        s.text(px + 36 + L.tw("0.08", 16) + 4, r5, "秒（另一遍 0.27 秒）", L.GREY, 12)

    # ---- client：发送队列（紫色）、全机 TCP 内存（橙色）----
    qx, qy, qw, qh = CX + 230, by + 34, 180, 78
    s.raw(f'<rect x="{qx}" y="{qy}" width="{qw}" height="{qh}" rx="11" fill="url(#g-purple)" stroke="{L.EDGE["purple"]}" stroke-width="1.6" filter="url(#sh)"/>')
    s.text(qx + 10, qy + 22, "发送队列", L.WHITE, 14, weight="bold")
    tbv = "373248" if base else "46080"
    wv = "389440" if base else "1641655784"
    s.text(qx + 10, qy + 44, "tb 上限", L.GREY, 12)
    s.text(qx + 66, qy + 44, tbv, L.WHITE, 16, weight="bold")
    s.text(qx + 10, qy + 68, "w 占用", L.GREY, 12)
    s.text(qx + 66, qy + 68, wv, "#ffffff" if base else REDT, 16 if base else 17, weight="bold")
    # 这一问的状态
    pyy = qy + qh + 6
    if base:
        s.raw(f'<rect x="{qx}" y="{pyy}" width="{qw}" height="24" rx="12" fill="{REDB}" fill-opacity="0.22" stroke="{REDB}" stroke-width="1.4"/>')
        s.text(qx + qw / 2, pyy + 16.5, "这一问挡住了：w 不小于 tb", REDT, 11.5, "middle", "bold")
    else:
        s.raw(f'<rect x="{qx}" y="{pyy}" width="{qw}" height="24" rx="12" fill="none" stroke="{GREYT}" stroke-width="1.4" stroke-dasharray="5,4"/>')
        s.text(qx + 14, pyy + 16.5, "这一问被跳过", GREYT, 12, "start", "bold")
        s.raw(f'<path d="M{qx + qw - 30},{pyy + 6} L{qx + qw - 16},{pyy + 18} M{qx + qw - 16},{pyy + 6} L{qx + qw - 30},{pyy + 18}" '
              f'stroke="{REDB}" stroke-width="2.6" stroke-linecap="round"/>')
    mx_, my_, mw_, mh_ = qx, by + 148, qw, 50
    s.raw(f'<rect x="{mx_}" y="{my_}" width="{mw_}" height="{mh_}" rx="10" fill="url(#g-orange)" '
          f'stroke="{ORB}" stroke-width="{1.4 if base else 3}" filter="url(#sh)"/>')
    s.text(mx_ + 10, my_ + 19, "全机 TCP 内存", L.WHITE, 12.5, weight="bold")
    mv = "417" if base else "400794"
    s.text(mx_ + 10, my_ + 41, mv, "#ffffff" if base else "#ffd0a0", 17, weight="bold")
    s.text(mx_ + 10 + L.tw(mv, 17) + 4, my_ + 41, "页", L.GREY, 12)

    # ---- server ----
    sx = SX + 12
    with s.dim(0.7):
        s.raw(f'<rect x="{sx}" y="{by + 34}" width="{SW - 24}" height="54" rx="10" fill="url(#g-blue)" stroke="{BLUE}" stroke-width="1.3"/>')
        s.text(sx + 12, by + 56, "accept 以后", L.WHITE, 13, weight="bold")
        s.text(sx + 12, by + 76, "一个字节都不读", L.GREY, 12)
    if not base:
        s.text(sx, by + 112, "写完时 free -m：", GREYT, 11.5)
        s.text(sx, by + 130, "used 1981 MiB、available 1917 MiB", GREYT, 11.5)
    s.raw(f'<rect x="{sx}" y="{by + 150}" width="170" height="46" rx="10" fill="url(#g-purple)" stroke="{L.EDGE["purple"]}" stroke-width="1.4"/>')
    s.text(sx + 10, by + 169, "接收缓冲区", L.WHITE, 12.5, weight="bold")
    s.text(sx + 10, by + 189, "rb", L.GREY, 12)
    s.text(sx + 28, by + 189, "131072", L.WHITE, 15, weight="bold")

    # ---- 线上 ----
    ly = by + BOX_H + 32
    x_from, x_to = 340, 1020
    bot = by + BOX_H
    s.pill(CX - 100, ly - 12, "线上", "w", w=52)
    if base:
        s.flow(f"M {x_from} {bot + 1} V {ly} H {x_to} V {bot + 3}", "blue", sw=3)
        s.text((x_from + x_to) / 2, ly - 10, "server 收到 127208 字节；client 还有 382272 字节没发出去", BLUET, 13.5, "middle", "bold")
        s.text(x_from + 10, ly + 24, "对方窗口限住 99.4% 的时间", L.WHITE, 13)
        s.text(x_from + 10, ly + 44, "TcpExtTCPMemoryPressures 0", L.GREY, 12)
        s.text(x_to + 140, ly + 24, "417 页：小量读数不可信", L.GREY, 12, "end")
        s.text(x_to + 140, ly + 44, "（第一遍读到 174）", L.GREY, 12, "end")
    else:
        s.flow(f"M {x_from} {bot + 1} V {ly} H {x_to} V {bot + 3}", "blue", sw=8)
        s.text((x_from + x_to) / 2, ly - 12, "一直写，不等", BLUET, 15, "middle", "bold")
        s.text(x_from + 10, ly + 26, "停下时 client 一侧 cwnd:1、retrans:1/1、lost:13", REDT, 12.5, weight="bold")
        s.text(x_from + 10, ly + 46, "client cwnd:1 的原因没有查", GREYT, 12)
        s.text(x_to + 140, ly + 26, "server 一侧 rcv_wnd:6144，TcpExtTCPRcvQDrop 1", REDT, 12.5, "end", "bold")
        s.text(x_to + 140, ly + 46, "TcpExtTCPMemoryPressures 1", ORT, 12.5, "end", "bold")


band(B1, "base")
band(B2, "mod")

# ---------------- 对比带 ----------------
sy = STRIP_Y
s.raw(f'<rect x="20" y="{sy}" width="1160" height="44" rx="12" fill="#ffffff" fill-opacity="0.07" stroke="#ffffff" stroke-opacity="0.18"/>')
s.text(38, sy + 27, "两栏对比", L.WHITE, 14, weight="bold")
x = 140
for lab, a, b_, un in [("write 收下", "509480", "1610612736", "字节"), ("client 队列占", "389440", "1641655784", "字节"), ("全机 TCP 内存", "417", "400794", "页")]:
    s.text(x, sy + 27, lab, L.GREY, 12.5)
    x += L.tw(lab, 12.5) + 8
    s.text(x, sy + 28, a, BLUET, 16, weight="bold"); x += L.tw(a, 16) + 5
    s.text(x, sy + 27, "对", L.GREY, 12); x += 12 + 6
    s.text(x, sy + 28, b_, REDT, 16, weight="bold"); x += L.tw(b_, 16) + 4
    s.text(x, sy + 27, un, L.GREY, 12); x += L.tw(un, 12) + 34

# ---------------- 底部：全机 TCP 内存页数 ----------------
y0 = B2 + BAND_H + 14
s.text(1160, y0 + 14, "全机 TCP 内存页数（两栏共用，线性刻度，0 到 420000 页）", L.WHITE, 13, "end", "bold")
BX0, BLEN, BY = 135, 960, y0 + 50
SC = 420000


def px_(v):
    return BX0 + BLEN * v / SC


s.raw(f'<rect x="{BX0}" y="{BY}" width="{BLEN}" height="18" rx="4" fill="#ffffff" fill-opacity="0.07" stroke="#ffffff" stroke-opacity="0.22"/>')
s.raw(f'<rect x="{BX0}" y="{BY}" width="{px_(400794) - BX0:.1f}" height="18" rx="4" fill="{ORB}" fill-opacity="0.85"/>')
lo, pr, up = px_(45567), px_(60758), px_(91134)
# 三个刻度和它们的标签（错开，不互相压）
s.raw(f'<line x1="{lo:.1f}" y1="{BY - 8}" x2="{lo:.1f}" y2="{BY + 22}" stroke="#ffffff" stroke-width="2"/>')
s.raw(f'<line x1="{pr:.1f}" y1="{BY - 26}" x2="{pr:.1f}" y2="{BY + 22}" stroke="#ffffff" stroke-width="2"/>')
s.raw(f'<line x1="{up:.1f}" y1="{BY - 8}" x2="{up:.1f}" y2="{BY + 22}" stroke="#ffffff" stroke-width="2"/>')
s.text(lo - 5, BY - 10, "低线 45567", L.WHITE, 12, "end")
s.text(pr, BY - 31, "压力线 60758", L.WHITE, 12, "middle")
s.text(up + 5, BY - 10, "上限 91134", L.WHITE, 12, "start")
s.text(up + 90, BY - 10, "（改过的内核三个数略有不同：45570、60762、91140，画在同一位置）", GREYT, 11.5, "start")
# 两个标记
b_mx, m_mx = px_(417) + 1, px_(400794)
for mxx, col in ((b_mx, "#c4cedc"), (m_mx, "#ffffff")):
    s.raw(f'<path d="M{mxx - 6:.1f},{BY + 34} L{mxx + 6:.1f},{BY + 34} L{mxx:.1f},{BY + 21} z" fill="{col}"/>')
s.text(b_mx - 2, BY + 58, "没改的 417 页", L.WHITE, 13, "start", "bold")
s.text(m_mx + 12, BY + 58, "改过的 400794 页", "#ffd0a0", 14, "end", "bold")
ay_ = BY + 34
s.flow(f"M {up:.1f} {ay_} H {m_mx - 14:.1f}", "red", sw=3)
s.text((up + m_mx) / 2, ay_ + 22, "上限的约 4.4 倍", REDT, 14, "middle", "bold")

# 调低后的一轮
ly0 = BY + 90
s.text(38, ly0, "tcp_mem 调成 8192、16384、24576 页以后（参数不同，一行带过）：", L.GREY, 12, weight="bold")
s.text(54, ly0 + 20, "没改的内核 A 组仍收下 509480 字节、stall，峰值 349 页（遍1）和 0 页（遍2）。", L.GREY, 12)
s.text(54, ly0 + 40, "改过的内核 A 组仍收下 1610612736 字节、cap，峰值 401210 页，约为 24576 页的 16 倍（只留下遍2，遍1 的汇总没有保存）。", L.GREY, 12)

# 最下面
ey = ly0 + 70
s.text(40, ey, "没改的内核里 write 在上限附近睡下；改过的内核里 write 不停，全机内存页数超过上限。", L.WHITE, 13.5)
s.text(1160, ey + 24, "两遍里要紧的数一致（base-summary.run1.txt、base-summary.run2.txt、mod-summary.run1.txt、mod-summary.run2.txt 的 A_ 一组）。", L.GREY, 11.5, "end")

print("need H >=", ey + 40)
s.save("05-09-sndbuf-exp.svg")
