#!/usr/bin/env python3
"""pics/05-01-objects-exp.svg：§5 实验，close 之后连接记录还剩什么（没改的内核对改过的内核）。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "05-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

W, H = 1200, 880
s = L.Fig(W, H, "§5 实验：close 之后连接记录还剩什么",
          "上下两栏对着看，同一样东西画在同一个位置；上栏没改的内核 7.0.0-lab00，下栏改过的内核 7.0.0-lab01")

REDB, REDT = "#e05050", "#ff8888"
BLUE, BLUET = L.EDGE["blue"], L.LIGHT["blue"]
ORT = L.LIGHT["orange"]

BAND_H = 340
B1 = 84
B2 = B1 + BAND_H + 54
BOX_Y, BOX_H = 10, 196
CX, CW = 135, 400      # client 框
RX, RW = 645, 190      # router 框
SX, SW = 945, 235      # server 框
CARD_X, CARD_W = CX + 224, 164   # 连接记录卡片（client 框内）
LANE = BOX_Y + BOX_H + 4         # 线上那一条，相对于栏顶


def kv(x, y, label, val, unit, vcol=L.WHITE, vsize=17, lcol=L.GREY, wt="bold"):
    """一行：小字名称 + 大字数 + 小字单位；返回右端 x。"""
    s.text(x, y, label, lcol, 12)
    x += L.tw(label, 12) + 6
    s.text(x, y, val, vcol, vsize, weight=wt)
    x += L.tw(val, vsize) + 4
    if unit:
        s.text(x, y, unit, lcol, 12)
        x += L.tw(unit, 12)
    return x


def frame(x, y, w, h, name):
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="#ffffff" fill-opacity="0.035" '
          f'stroke="#ffffff" stroke-opacity="0.2" stroke-width="1.2"/>')
    s.text(x + 14, y + 22, name, L.GREY, 13, weight="bold")


def band(b, kind):
    """kind: 'base' 没改的内核；'mod' 改过的内核。"""
    base = kind == "base"
    by = b + BOX_Y
    ecol = BLUE if base else REDB
    # ---- 栏名 ----
    s.raw(f'<rect x="20" y="{b}" width="1160" height="{BAND_H}" rx="14" fill="#ffffff" fill-opacity="0.028"/>')
    s.raw(f'<rect x="20" y="{b + 14}" width="5" height="{BAND_H - 28}" rx="2.5" fill="{ecol}"/>')
    s.text(38, by + 30, "没改的内核" if base else "改过的内核", L.WHITE, 15, weight="bold")
    s.text(38, by + 52, "7.0.0-lab00" if base else "7.0.0-lab01", BLUET if base else REDT, 12.5, weight="bold")
    # ---- 三个框 ----
    frame(CX, by, CW, BOX_H, "client")
    frame(RX, by, RW, BOX_H, "router")
    frame(SX, by, SW, BOX_H, "server")
    # ---- 连线（两栏一样，调暗） ----
    my = by + 98
    with s.dim(0.6):
        s.raw(f'<line x1="{CX + CW}" y1="{my}" x2="{RX}" y2="{my}" stroke="#8a95a5" stroke-width="5" stroke-linecap="round"/>')
        s.raw(f'<line x1="{RX + RW}" y1="{my}" x2="{SX}" y2="{my}" stroke="#8a95a5" stroke-width="5" stroke-linecap="round"/>')
        s.text((CX + CW + RX) / 2, my - 10, "10.0.1.2", L.GREY, 12, "middle")
        s.text((RX + RW + SX) / 2, my - 10, "10.0.2.2", L.GREY, 12, "middle")
        s.text((RX + RW + SX) / 2, my + 22, "端口 9000", L.GREY, 12, "middle")
    # ---- client：程序（两栏一样，调暗）----
    px, py, pw, ph = CX + 12, by + 34, 200, 80
    with s.dim(0.62):
        s.raw(f'<rect x="{px}" y="{py}" width="{pw}" height="{ph}" rx="10" fill="url(#g-blue)" stroke="{BLUE}" stroke-width="1.3"/>')
        s.text(px + 12, py + 24, "bulk_client", L.WHITE, 14, weight="bold")
        for i, ln in enumerate(["写 2097152 字节，马上", "close，进程再活 3 秒"]):
            s.text(px + 12, py + 45 + i * 18, ln, L.GREY, 12)
    # 量到的数
    ky = by + 140
    with s.dim(0.62):
        kv(px, ky, "write", "0.15" if base else "0.21 到 0.63", "毫秒")
        kv(px, ky + 22, "没发出去", "2082672", "字节")
        kv(px, ky + 44, "已发出去", "14480", "字节")
    # ---- client：连接记录卡片 ----
    cx, cy, cw, ch = CARD_X, by + 34, CARD_W, 152
    if base:
        s.raw(f'<rect x="{cx}" y="{cy}" width="{cw}" height="{ch}" rx="11" fill="url(#g-orange)" stroke="{L.EDGE["orange"]}" stroke-width="2" filter="url(#sh)"/>')
        s.text(cx + 10, cy + 22, "连接记录", L.WHITE, 14, weight="bold")
        s.text(cx + 10, cy + 42, "孤儿，没有进程", ORT, 12.5, weight="bold")
        s.text(cx + 10, cy + 62, "close 后 0.2 秒还在", L.GREY, 12)
        s.text(cx + 10, cy + 85, "FIN-WAIT-1", L.WHITE, 15, weight="bold")
        s.text(cx + 10, cy + 105, "发送队列还剩", L.GREY, 12)
        s.text(cx + 10, cy + 126, "1024185", ORT, 17, weight="bold")
        s.text(cx + 10 + L.tw("1024185", 17) + 5, cy + 126, "字节", L.GREY, 12)
        s.text(cx + 10, cy + 144, "sockstat orphan 1", L.DIM if False else "#8a95a5", 11.5)
    else:
        s.raw(f'<rect x="{cx}" y="{cy}" width="{cw}" height="{ch}" rx="11" fill="{REDB}" fill-opacity="0.10" '
              f'stroke="#8a95a5" stroke-width="1.8" stroke-dasharray="7,5"/>')
        s.raw(f'<path d="M{cx + 6},{cy + 6} L{cx + cw - 6},{cy + ch - 6} M{cx + cw - 6},{cy + 6} L{cx + 6},{cy + ch - 6}" '
              f'stroke="{REDB}" stroke-opacity="0.28" stroke-width="3" stroke-linecap="round"/>')
        s.text(cx + 10, cy + 22, "连接记录", "#8a95a5", 14, weight="bold")
        s.text(cx + 10, cy + 42, "当场销毁", REDT, 13, weight="bold")
        s.text(cx + 10, cy + 62, "close 后 0.2 秒", L.GREY, 12)
        s.text(cx + 10, cy + 86, "0", REDT, 20, weight="bold")
        s.text(cx + 10 + 16, cy + 86, "条连接", L.GREY, 12)
        s.text(cx + 10, cy + 106, "orphan 0", L.GREY, 12)
        s.text(cx + 10, cy + 124, "TcpExtTCPAbortOnData", "#8a95a5", 11.5)
        s.text(cx + 10, cy + 144, "1", REDT, 17, weight="bold")
    # ---- router（两栏一样，调暗）----
    with s.dim(0.62):
        rx = RX + RW / 2
        s.text(rx, by + 66, "两个出口各加", L.GREY, 12, "middle")
        s.text(rx, by + 92, "10 毫秒", L.WHITE, 20, "middle", "bold")
        s.text(rx, by + 114, "延迟，来回约", L.GREY, 12, "middle")
        s.text(rx, by + 140, "20 毫秒", L.WHITE, 18, "middle", "bold")
        s.text(rx, by + 168, "没加丢包，没限速", L.GREY, 12, "middle")
    # ---- server ----
    sx = SX + 12
    with s.dim(0.62):
        s.raw(f'<rect x="{sx}" y="{by + 34}" width="{SW - 24}" height="62" rx="10" fill="url(#g-blue)" stroke="{BLUE}" stroke-width="1.3"/>')
        s.text(sx + 12, by + 58, "slow_server", L.WHITE, 14, weight="bold")
        s.text(sx + 12, by + 79, "每次读 16 KB，睡 5 毫秒", L.GREY, 12)
    if base:
        kv(sx, by + 126, "读到", "2097152", "字节", BLUET)
        s.text(sx, by + 152, "正常结束，用", L.GREY, 12)
        x = sx + L.tw("正常结束，用", 12) + 6
        s.text(x, by + 152, "0.771", BLUET, 17, weight="bold")
        s.text(x + L.tw("0.771", 17) + 4, by + 152, "秒", L.GREY, 12)
    else:
        kv(sx, by + 126, "读到", "14480", "字节", REDT)
        s.text(sx, by + 150, "然后读到连接被重置，", REDT, 12.5, weight="bold")
        s.text(sx, by + 172, "用", L.GREY, 12)
        s.text(sx + 18, by + 172, "0.006", REDT, 17, weight="bold")
        s.text(sx + 18 + L.tw("0.006", 17) + 4, by + 172, "秒", L.GREY, 12)

    # ---- 线上 ----
    y0 = b + LANE
    ly = y0 + 34
    s.pill(CX, y0 + 6, "线上", "w", w=52)
    x_from, x_to = 320, 1060
    bot = by + BOX_H
    if base:
        s.flow(f"M {x_from} {bot + 1} V {ly} H {x_to} V {bot + 3}", BLUE and "blue", sw=7)
        s.text((x_from + x_to) / 2, ly - 14, "数据继续发，直到发完", BLUET, 16, "middle", "bold")
        s.text(1160, y0 + 104, "线上 FIN 2 行，RST 0 行", L.WHITE, 16, "end", "bold")
        s.text(340, y0 + 70, "server 读完 1 秒后，client 一侧是 1 条 TIME-WAIT，orphan 0。", L.GREY, 12)
    else:
        xs = 440
        s.flow(f"M {x_from} {bot + 1} V {ly} H {xs}", "blue", sw=7, head=False)
        s.text((x_from + xs) / 2, ly - 14, "14480 字节", BLUET, 16, "middle", "bold")
        s.flow(f"M {xs} {ly} H {x_to} V {bot + 3}", "red", sw=5)
        s.text((xs + x_to) / 2 + 10, ly - 14, "RST 第 1 行（带 ACK，seq 3915753271）", REDT, 14, "middle", "bold")
        ay = y0 + 62
        s.flow(f"M {x_to} {ay} H 520", "d", sw=2.2, dash="7,5")
        s.text((520 + x_to) / 2, ay - 8, "server 回的 5 个确认，约 20 毫秒后到；抓包没有抓它们，这是从序号推的", L.GREY, 12, "middle")
        ry = y0 + 82
        for i in range(5):
            x1 = 520 + i * 48
            s.flow(f"M {x1} {ry} H {x1 + 36}", "red", sw=2.4)
        s.text(520 + 5 * 48 + 6, ry + 4, "每个确认换回一个 RST：第 2 到 6 行，seq 每次加 2896", REDT, 12, "start")
        s.text(1160, y0 + 108, "线上 FIN 0 行，RST 6 行，TcpOutRsts 6", REDT, 16, "end", "bold")


band(B1, "base")
band(B2, "mod")

# ---------------- 对比带 ----------------
sy = B1 + BAND_H + 6
s.raw(f'<rect x="20" y="{sy}" width="1160" height="42" rx="12" fill="#ffffff" fill-opacity="0.07" stroke="#ffffff" stroke-opacity="0.18"/>')
s.text(38, sy + 26, "两栏对比", L.WHITE, 14, weight="bold")
x = 160
for lab, a, b_, un in [("server 读到的字节", "2097152", "14480", ""), ("client 一侧留下的记录", "1", "0", "条"), ("线上", "FIN", "RST", "")]:
    s.text(x, sy + 26, lab, L.GREY, 12.5)
    x += L.tw(lab, 12.5) + 10
    s.text(x, sy + 27, a, BLUET, 17, weight="bold"); x += L.tw(a, 17) + 3
    if un:
        s.text(x, sy + 26, un, L.GREY, 12); x += L.tw(un, 12) + 3
    s.text(x, sy + 26, "对", L.GREY, 12); x += 12 + 6
    s.text(x, sy + 27, b_, REDT, 17, weight="bold"); x += L.tw(b_, 17) + 3
    if un:
        s.text(x, sy + 26, un, L.GREY, 12); x += L.tw(un, 12) + 3
    x += 44

# ---------------- 最下面 ----------------
ey = B2 + BAND_H + 30
s.text(40, ey, "没改的内核里，client 一侧留下一条没有进程的记录，server 读满；改过的内核里记录当场没了，server 只读到 close 前发出去的那一点。",
       L.WHITE, 13.5)
s.text(1160, ey + 26, "三遍里要紧的数一致（base-summary.txt、mod-summary.txt 的 a_、b_、c_ 三组）。", L.GREY, 11.5, "end")

s.save("05-01-objects-exp.svg")
