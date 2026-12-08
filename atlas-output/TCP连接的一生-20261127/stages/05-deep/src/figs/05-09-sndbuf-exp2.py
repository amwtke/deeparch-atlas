#!/usr/bin/env python3
"""pics/05-09-sndbuf-exp2.svg：§13 实验二，八条连接、上限定得很大，只剩全机上限在管（没改的内核对改过的内核）。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "05-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

W, H = 1200, 1114
s = L.Fig(W, H, "§13 实验二：八条连接，上限定得很大，只剩全机上限在管",
          "8 条连接的 tb 先被定死在 268435456，那一问对它们本来就不起作用；看全机 TCP 内存停在哪。上栏没改的 7.0.0-lab00，下栏改过的 7.0.0-lab09")

REDB, REDT = "#e05050", "#ff8888"
BLUE, BLUET = L.EDGE["blue"], L.LIGHT["blue"]
ORB, ORT = L.EDGE["orange"], L.LIGHT["orange"]
PUT = L.LIGHT["purple"]
GREYT = "#8a95a5"

BAND_H = 316
B1 = 84
STRIP_Y = B1 + BAND_H + 6
STRIP_H = 54
B2 = STRIP_Y + STRIP_H + 6
BOX_Y, BOX_H = 10, 206
CX, CW = 135, 460
RX, RW = 645, 170
SX, SW = 865, 305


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
    s.text(38, by + 52, "7.0.0-lab00" if base else "7.0.0-lab09", BLUET if base else REDT, 12.5, weight="bold")
    frame(CX, by, CW, BOX_H, "client")
    frame(RX, by, RW, BOX_H, "router")
    frame(SX, by, SW, BOX_H, "server")

    # ---- 网线 ----
    my = by + 104
    with s.dim(0.6):
        s.raw(f'<line x1="{CX + CW}" y1="{my}" x2="{RX}" y2="{my}" stroke="#8a95a5" stroke-width="5" stroke-linecap="round"/>')
        s.raw(f'<line x1="{RX + RW}" y1="{my}" x2="{SX}" y2="{my}" stroke="#8a95a5" stroke-width="5" stroke-linecap="round"/>')
    # ---- client：程序 ----
    px, py, pw, ph = CX + 12, by + 34, 214, 164
    with s.dim(0.7):
        s.raw(f'<rect x="{px}" y="{py}" width="{pw}" height="{ph}" rx="10" fill="url(#g-blue)" stroke="{BLUE}" stroke-width="1.3"/>')
        s.text(px + 12, py + 24, "8 条连接", L.WHITE, 14, weight="bold")
        yy = py + 46
        for ln in L.wrap("各用 SO_SNDBUFFORCE 先定上限 134217728 字节", 12, pw - 24) + \
                  L.wrap("非阻塞轮流写", 12, pw - 24) + L.wrap("4 秒一个字节都写不进算停", 12, pw - 24):
            s.text(px + 12, yy, ln, L.GREY, 12)
            yy += 18
    # ---- client：8 个小方块（八条连接，每条的 tb）----
    qx0, qy0 = CX + 240, by + 34
    for i in range(8):
        c, r = i % 2, i // 2
        x = qx0 + c * 108
        y = qy0 + r * 42
        s.raw(f'<rect x="{x}" y="{y}" width="100" height="38" rx="8" fill="url(#g-purple)" stroke="{L.EDGE["purple"]}" stroke-width="1.3"/>')
        s.text(x + 8, y + 15, f"连接 {i + 1}", L.GREY, 11.5)
        s.text(x + 8, y + 31, "tb 268435456", L.WHITE, 11.5, weight="bold")
    # ---- router ----
    with s.dim(0.62):
        rcx = RX + RW / 2
        s.text(rcx, by + 54, "只转发", L.WHITE, 15, "middle", "bold")
        s.text(rcx, by + 76, "不加延迟，不限速", L.GREY, 12, "middle")
    # 全机 TCP 内存（橙色）
    mx_, my_, mw_, mh_ = RX + 10, by + 112, RW - 20, 86
    s.raw(f'<rect x="{mx_}" y="{my_}" width="{mw_}" height="{mh_}" rx="10" fill="url(#g-orange)" stroke="{ORB}" stroke-width="2.4" filter="url(#sh)"/>')
    s.text(mx_ + 10, my_ + 20, "全机 TCP 内存", L.WHITE, 12.5, weight="bold")
    mv = "60792" if base else "60968"
    s.text(mx_ + 10, my_ + 46, mv, "#ffd0a0", 19, weight="bold")
    s.text(mx_ + 10 + L.tw(mv, 19) + 5, my_ + 46, "页", L.GREY, 12)
    s.text(mx_ + 10, my_ + 70, "压力线 60758 页" if base else "压力线 60762 页", GREYT, 11.5)
    # ---- server ----
    sx = SX + 12
    with s.dim(0.7):
        s.raw(f'<rect x="{sx}" y="{by + 34}" width="{SW - 24}" height="60" rx="10" fill="url(#g-blue)" stroke="{BLUE}" stroke-width="1.3"/>')
        s.text(sx + 12, by + 58, "accept 8 条连接", L.WHITE, 13, weight="bold")
        s.text(sx + 12, by + 78, "一个字节都不读", L.GREY, 12)
    if not base:
        s.text(sx, by + 128, "sockstat 一行：", GREYT, 11.5)
        s.text(sx, by + 146, "TCP: inuse 3 orphan 0 tw 0", GREYT, 11.5)
        s.text(sx, by + 164, "alloc 21 mem 60968", "#ffd0a0", 12.5, weight="bold")

    # ---- 线上 ----
    ly = by + BOX_H + 32
    x_from, x_to = 360, 1020
    bot = by + BOX_H
    s.pill(CX - 100, ly - 12, "线上", "w", w=52)
    s.flow(f"M {x_from} {bot + 1} V {ly} H {x_to} V {bot + 3}", "blue", sw=5)
    tot = "242547520" if base else "243819968"
    s.text((x_from + x_to) / 2, ly - 10, f"8 条连接一共收下 {tot} 字节，停下原因 stall", BLUET, 13.5, "middle", "bold")
    if base:
        s.text(x_from + 10, ly + 24, "每条收下 30159384 到 30420248 字节", L.WHITE, 12.5)
        s.text(x_to + 140, ly + 24, "TcpExtTCPMemoryPressures 1", ORT, 12.5, "end", "bold")
        s.text(x_to + 140, ly + 44, "另一遍：243064256 字节、60844 页", GREYT, 12, "end")
    else:
        s.text(x_from + 10, ly + 24, "每条收下 30420248 到 30681112 字节", L.WHITE, 12.5)
        s.text(x_from + 10, ly + 44, "client 每条的 w：30879744 到 31145984 字节", GREYT, 12)
        s.text(x_from + 10, ly + 62, "约 7500 到 7600 页", GREYT, 12)
        s.text(x_to + 140, ly + 24, "TcpExtTCPMemoryPressures 1", ORT, 12.5, "end", "bold")
        s.text(x_to + 140, ly + 44, "另一遍：243434816 字节、60819 页", GREYT, 12, "end")


band(B1, "base")
band(B2, "mod")

# ---------------- 对比带 ----------------
sy = STRIP_Y
s.raw(f'<rect x="20" y="{sy}" width="1160" height="{STRIP_H}" rx="12" fill="#ffffff" fill-opacity="0.07" stroke="#ffffff" stroke-opacity="0.18"/>')
s.text(38, sy + 32, "两栏对比", L.WHITE, 14, weight="bold")
s.text(140, sy + 23, "两种内核停的位置一样，都在压力线附近", L.WHITE, 13.5, weight="bold")
s.text(140, sy + 43, "每条连接自己的 tb 没到，挡住它们的是后面借额度那一步", L.GREY, 12.5)

# ---------------- 底部：全机 TCP 内存页数 ----------------
y0 = B2 + BAND_H + 14
s.text(1160, y0 + 14, "全机 TCP 内存页数（两栏共用，线性刻度，0 到 100000 页）", L.WHITE, 13, "end", "bold")
BX0, BLEN, BY = 135, 960, y0 + 50
SC = 100000


def px_(v):
    return BX0 + BLEN * v / SC


s.raw(f'<rect x="{BX0}" y="{BY}" width="{BLEN}" height="18" rx="4" fill="#ffffff" fill-opacity="0.07" stroke="#ffffff" stroke-opacity="0.22"/>')
s.raw(f'<rect x="{BX0}" y="{BY}" width="{px_(60968) - BX0:.1f}" height="18" rx="4" fill="{ORB}" fill-opacity="0.85"/>')
lo, pr, up = px_(45567), px_(60758), px_(91134)
for xx in (lo, pr, up):
    s.raw(f'<line x1="{xx:.1f}" y1="{BY - 8}" x2="{xx:.1f}" y2="{BY + 22}" stroke="#ffffff" stroke-width="2"/>')
s.text(lo - 5, BY - 10, "低线 45567", L.WHITE, 12, "end")
s.text(pr + 5, BY - 10, "压力线 60758", L.WHITE, 12, "start")
s.text(up, BY - 10, "上限 91134", L.WHITE, 12, "middle")
# 四个标记：贴在压力线上，用细线，base 蓝、mod 红
for v, col in ((60792, BLUE), (60844, BLUE), (60819, REDB), (60968, REDB)):
    xx = px_(v)
    s.raw(f'<line x1="{xx:.1f}" y1="{BY - 3}" x2="{xx:.1f}" y2="{BY + 21}" stroke="{col}" stroke-width="1.6"/>')
mk = px_(60850)
s.raw(f'<path d="M{mk - 6:.1f},{BY + 34} L{mk + 6:.1f},{BY + 34} L{mk:.1f},{BY + 22} z" fill="#ffffff"/>')
s.text(mk - 10, BY + 54, "没改 60792、60844", BLUET, 13, "end", "bold")
s.text(mk + 10, BY + 54, "改过 60968、60819", REDT, 13, "start", "bold")
# 预计位置（虚线）
s.raw(f'<path d="M{up - 6:.1f},{BY + 34} L{up + 6:.1f},{BY + 34} L{up:.1f},{BY + 22} z" fill="none" stroke="#e0e6f0" stroke-width="1.4" stroke-dasharray="3,2"/>')
s.text(up, BY + 54, "预计停在这里", GREYT, 12.5, "middle")
s.text(BX0, BY + 54, "改过的内核三个数略有不同：", GREYT, 11.5)
s.text(BX0, BY + 72, "45570、60762、91140", GREYT, 11.5)
s.text(mk, BY + 84, "实际停在压力线附近，原因没有查清", WHITE if False else L.WHITE, 13, "middle", "bold")

# 左：调低后的一轮；右：推断
cy0 = BY + 116
s.text(38, cy0, "tcp_mem 调成 8192、16384、24576 页以后", L.GREY, 12, weight="bold")
s.text(38, cy0 + 18, "（参数不同，一行带过；压力线 16384 页）：", L.GREY, 12)
s.text(54, cy0 + 40, "没改的 8 条连接一共收下 66515264 字节（遍2）", L.GREY, 12)
s.text(54, cy0 + 58, "和 64750656 字节（遍1），峰值 16584 页和 16424 页", L.GREY, 12)
s.text(54, cy0 + 80, "改过的收下 64457024 字节，峰值 16531 页", L.GREY, 12)
s.text(54, cy0 + 98, "（只留下遍2，遍1 的汇总没有保存）", L.GREY, 12)

NX = 640
s.text(NX, cy0, "推断，没有用探针确认：", GREYT, 12, weight="bold")
for i, ln in enumerate(["改过的内核这一组那一问被跳过了，仍然停下，",
                        "所以挡住它的是借额度那一步。读源码的推断是：",
                        "全机进入压力状态以后，每条连接占的约 7500",
                        "到 7600 页，超过 91140 页平均到 21 个连接",
                        "的 4340 页。"]):
    s.text(NX, cy0 + 22 + i * 18, ln, GREYT, 12)

ey = cy0 + 132
s.text(1160, ey, "每个量两遍的数见上；要紧的结论两遍一致。", L.GREY, 11.5, "end")
print("need H >=", ey + 16)
s.save("05-09-sndbuf-exp2.svg")
