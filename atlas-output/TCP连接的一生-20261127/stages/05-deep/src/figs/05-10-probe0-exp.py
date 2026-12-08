#!/usr/bin/env python3
"""pics/05-10-probe0-exp.svg：§14 实验，窗口打开的通知被丢掉以后（没改的内核对改过的内核）。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "05-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

W, H = 1200, 1040
s = L.Fig(W, H, "§14 实验：窗口打开的通知被丢掉以后",
          "上下两栏对着看，同一样东西画在同一个位置；上栏没改的内核 7.0.0-lab00，下栏改过的内核 7.0.0-lab10")

REDB, REDT = "#e05050", "#ff8888"
BLUE, BLUET = L.EDGE["blue"], L.LIGHT["blue"]
ORB, ORT = L.EDGE["orange"], L.LIGHT["orange"]
GRNB, GRNT = L.EDGE["green"], L.LIGHT["green"]
MUTE = "#8a95a5"

BAND_H = 358
B1 = 178
STRIP_Y = B1 + BAND_H + 6
B2 = STRIP_Y + 60 + 6
BOX_Y, BOX_H = 10, 250
CX, CW = 130, 440      # client 框
RX, RW = 640, 190      # router 框
SX, SW = 900, 280      # server 框


def frame(x, y, w, h, name):
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="#ffffff" fill-opacity="0.035" '
          f'stroke="#ffffff" stroke-opacity="0.2" stroke-width="1.2"/>')
    s.text(x + 14, y + 22, name, L.GREY, 13, weight="bold")


def kv(x, y, label, val, unit="", vcol=L.WHITE, vsize=15, lcol=L.GREY):
    """一行：小字名称 + 大字数 + 小字单位；返回右端 x。"""
    s.text(x, y, label, lcol, 12)
    x += L.tw(label, 12) + 6
    s.text(x, y, val, vcol, vsize, weight="bold")
    x += L.tw(val, vsize) + 4
    if unit:
        s.text(x, y, unit, lcol, 12)
        x += L.tw(unit, 12)
    return x


def timeline():
    ty = 104
    s.raw(f'<line x1="130" y1="{ty}" x2="1170" y2="{ty}" stroke="#8a95a5" stroke-width="2.4" stroke-linecap="round"/>')
    ticks = [(200, ["client 写满，停住", "已写 524288 字节"], L.WHITE),
             (470, ["建 go 文件，server 开始读", "同时丢包开始"], REDT),
             (790, ["0.8 秒后撤掉丢包"], L.WHITE),
             (1060, ["观察 60 秒", "（另一遍 240 秒，只在下栏）"], L.WHITE)]
    # 丢包的那一段
    s.raw(f'<line x1="470" y1="{ty}" x2="790" y2="{ty}" stroke="{REDB}" stroke-width="5" stroke-linecap="round"/>')
    s.text(630, ty - 10, "丢 server 发往 client 的包", REDT, 12, "middle")
    for x, lines, col in ticks:
        s.raw(f'<circle cx="{x}" cy="{ty}" r="6" fill="#0a0c10" stroke="{col}" stroke-width="2.4"/>')
        for i, ln in enumerate(lines):
            s.text(x, ty + 26 + i * 17, ln, col if i == 0 else L.GREY, 12, "middle", "bold" if i == 0 else None)


def band(b, kind):
    base = kind == "base"
    by = b + BOX_Y
    ecol = BLUE if base else REDB
    s.raw(f'<rect x="20" y="{b}" width="1160" height="{BAND_H}" rx="14" fill="#ffffff" fill-opacity="0.028"/>')
    s.raw(f'<rect x="20" y="{b + 14}" width="5" height="{BAND_H - 28}" rx="2.5" fill="{ecol}"/>')
    s.text(38, by + 30, "没改的内核" if base else "改过的内核", L.WHITE, 15, weight="bold")
    s.text(38, by + 52, "7.0.0-lab00" if base else "7.0.0-lab10", BLUET if base else REDT, 12.5, weight="bold")
    frame(CX, by, CW, BOX_H, "client")
    frame(RX, by, RW, BOX_H, "router")
    frame(SX, by, SW, BOX_H, "server")
    my = by + 120
    with s.dim(0.6):
        s.raw(f'<line x1="{CX + CW}" y1="{my}" x2="{RX}" y2="{my}" stroke="#8a95a5" stroke-width="5" stroke-linecap="round"/>')
        s.raw(f'<line x1="{RX + RW}" y1="{my}" x2="{SX}" y2="{my}" stroke="#8a95a5" stroke-width="5" stroke-linecap="round"/>')
        s.text((CX + CW + RX) / 2, my - 10, "10.0.1.2", L.GREY, 12, "middle")
        s.text((RX + RW + SX) / 2, my - 10, "10.0.2.2", L.GREY, 12, "middle")
        s.text((RX + RW + SX) / 2, my + 22, "端口 9000", L.GREY, 12, "middle")

    # ---- client：程序（两栏一样，调暗）----
    px, py, pw, ph = CX + 12, by + 34, 166, 96
    with s.dim(0.62):
        s.raw(f'<rect x="{px}" y="{py}" width="{pw}" height="{ph}" rx="10" fill="url(#g-blue)" stroke="{BLUE}" stroke-width="1.3"/>')
        s.text(px + 12, py + 24, "client 程序", L.WHITE, 14, weight="bold")
        for i, ln in enumerate(["写 4194304 字节", "每 64 KiB 记一行进度", "发送缓冲区 256 KiB"]):
            s.text(px + 12, py + 46 + i * 18, ln, L.GREY, 12)

    # ---- client：连接记录和定时器卡片 ----
    cx, cy, cw, ch = CX + 192, by + 34, 236, 148
    if base:
        s.raw(f'<rect x="{cx}" y="{cy}" width="{cw}" height="{ch}" rx="11" fill="url(#g-orange)" stroke="{ORB}" stroke-width="2" filter="url(#sh)"/>')
        s.text(cx + 12, cy + 22, "连接记录和定时器", L.WHITE, 14, weight="bold")
        s.text(cx + 12, cy + 42, "有定时器 persist", ORT, 13, weight="bold")
        s.text(cx + 12, cy + 60, "停住时 ss 里：", L.GREY, 11.5)
        s.text(cx + 12, cy + 76, "timer:(persist,593ms,1)", L.WHITE, 11.5)
        s.text(cx + 12, cy + 94, "退避次数 backoff:2", L.GREY, 12)
        x = kv(cx + 12, cy + 118, "停住时已发询问", "2", "个", ORT, 17)
        s.text(cx + 12, cy + 138, "TcpExtTCPWinProbe 2", MUTE, 11.5)
    else:
        s.raw(f'<rect x="{cx}" y="{cy}" width="{cw}" height="{ch}" rx="11" fill="{REDB}" fill-opacity="0.08" '
              f'stroke="#8a95a5" stroke-width="1.8" stroke-dasharray="7,5"/>')
        s.text(cx + 12, cy + 22, "连接记录和定时器", "#a8b3c2", 14, weight="bold")
        s.text(cx + 12, cy + 42, "没有定时器", REDT, 13, weight="bold")
        s.text(cx + 12, cy + 60, "停住时 ss 里：", L.GREY, 11.5)
        s.text(cx + 12, cy + 76, "没有 timer 字段", L.WHITE, 11.5)
        s.text(cx + 12, cy + 94, "240 秒 48 次快照也没有", L.GREY, 12)
        kv(cx + 12, cy + 118, "停住时已发询问", "0", "个", REDT, 17)
        s.text(cx + 12, cy + 138, "TcpExtTCPWinProbe 0", MUTE, 11.5)

    # ---- client：量到的三个数 ----
    sy = by + 160
    colx = [CX + 12, CX + 12 + 118, CX + 12 + 268]
    if base:
        items = [("停住已写", "524288", "字节", L.WHITE), ("新进度（建文件后）", "约 0.9 / 2.5", "秒", BLUET),
                 ("写完（建文件后）", "约 2.1 / 3.7", "秒", BLUET)]
    else:
        items = [("停住已写", "524288", "字节", L.WHITE), ("观察 60 / 60 / 240 秒", "都是 524288", "", REDT),
                 ("写完？", "没写完", "", REDT)]
    for x, (lab, val, un, col) in zip(colx, items):
        s.text(x, sy + 40, lab, L.GREY, 11.5)
        s.text(x, sy + 62, val, col, 15, weight="bold")
        if un:
            s.text(x + L.tw(val, 15) + 4, sy + 62, un, L.GREY, 12)
    if not base:
        s.text(CX + 12, sy + 80, "240 秒那遍：发出的包数一直 90，收到的一直 24", MUTE, 11.5)

    # ---- router ----
    rx = RX + 12
    with s.dim(0.62):
        s.text(rx, by + 44, "两个出口各加 10 毫秒延迟", L.GREY, 12)
        s.text(rx, by + 64, "没加随机丢包，没限速", L.GREY, 12)
    kv(rx, by + 88, "最小往返", "20.246" if base else "20.18", "毫秒", L.WHITE, 14)
    # nft 规则（两栏一样位置）
    ny = by + 104
    s.raw(f'<rect x="{rx}" y="{ny}" width="{RW - 24}" height="76" rx="8" fill="url(#g-red)" stroke="{REDB}" stroke-width="1.4"/>')
    for i, ln in enumerate(["nft 规则：丢 server", "发往 client 的包", "源 10.0.2.2", "源端口 9000，持续 0.8 秒"]):
        s.text(rx + 9, ny + 18 + i * 16, ln, "#ffffff" if i == 0 else REDT, 11.5, weight="bold" if i == 0 else None)
    if base:
        kv(rx, by + 204, "丢了", "3", "个包，156 字节", REDT, 17)
    else:
        kv(rx, by + 204, "丢了", "2", "个包，104 字节", REDT, 17)
        s.text(rx, by + 224, "每个 52 字节", MUTE, 11.5)
        s.text(rx, by + 240, "（104 除以 2 算的）", MUTE, 11.5)

    # ---- server ----
    sx = SX + 12
    with s.dim(0.62):
        s.raw(f'<rect x="{sx}" y="{by + 34}" width="{SW - 24}" height="78" rx="10" fill="url(#g-blue)" stroke="{BLUE}" stroke-width="1.3"/>')
        s.text(sx + 12, by + 58, "server 程序", L.WHITE, 14, weight="bold")
        s.text(sx + 12, by + 78, "接收缓冲区 64 KiB（ss 里 131072）", L.GREY, 12)
        s.text(sx + 12, by + 98, "accept 以后不读，等 go 文件", L.GREY, 12)
    if base:
        s.text(sx, by + 134, "收到（两遍相同）", L.GREY, 12)
        s.text(sx, by + 158, "4194304", BLUET, 17, weight="bold")
        s.text(sx + L.tw("4194304", 17) + 6, by + 158, "字节", L.GREY, 12)
    else:
        s.text(sx, by + 134, "收到（三遍）", L.GREY, 12)
        s.text(sx, by + 158, "124696 / 125042 / 124792", REDT, 15, weight="bold")
        s.text(sx + L.tw("124696 / 125042 / 124792", 15) + 6, by + 158, "字节", L.GREY, 12)
        s.text(sx, by + 180, "读了两次：65536 和 125042 字节", L.GREY, 12)
        s.text(sx, by + 198, "Recv-Q 0，收到的已全读走", L.GREY, 12)
        s.text(sx, by + 216, "发出的包数一直 25", L.GREY, 12)

    # ---- 线上 ----
    y0 = by + BOX_H + 6
    bot = by + BOX_H
    s.pill(CX, y0 + 4, "线上", "w", w=52)
    xf, xt = 300, 1035
    ly, ry = y0 + 32, y0 + 62
    if base:
        s.flow(f"M {xf} {bot + 1} V {ly} H {xt} V {bot + 3}", "blue", sw=5)
        for dx in (560, 640, 720):
            s.raw(f'<circle cx="{dx}" cy="{ly}" r="6.5" fill="{ORT}" stroke="#0a0c10" stroke-width="2"/>')
        s.text(640, ly - 14, "询问包，总数 3 / 4（两遍）", ORT, 14, "middle", "bold")
        s.text(430, ly - 14, "数据线", BLUET, 12, "middle")
        s.flow(f"M 1060 {bot + 1} V {ry} H 280 V {bot + 3}", "green", sw=4)
        s.text(670, ry + 24, "撤掉丢包以后，带窗口的确认到了", GRNT, 14, "middle", "bold")
    else:
        s.text(660, ly + 4, "线上没有询问包，询问数 0", MUTE, 13, "middle")
        s.flow(f"M 1060 {bot + 1} V {ry} H 280 V {bot + 3}", "red", sw=3.4, dash="9,6")
        xc = (RX + RX + RW) / 2 + 0
        s.raw(f'<circle cx="{xc}" cy="{ry}" r="13" fill="#0a0c10"/>')
        s.raw(f'<path d="M{xc - 8},{ry - 8} L{xc + 8},{ry + 8} M{xc + 8},{ry - 8} L{xc - 8},{ry + 8}" stroke="{REDB}" stroke-width="3.6" stroke-linecap="round"/>')
        s.text(670, ry + 24, "server 回的两个窗口打开的确认，被丢掉（从计数推的，没有抓包）", REDT, 14, "middle", "bold")


timeline()
band(B1, "base")
band(B2, "mod")

# ---------------- 对比带 ----------------
sy = STRIP_Y
s.raw(f'<rect x="20" y="{sy}" width="1160" height="60" rx="12" fill="#ffffff" fill-opacity="0.07" stroke="#ffffff" stroke-opacity="0.18"/>')
cols = [(40, "询问总数", [("3 或 4", BLUET, 17), (" 对 ", L.GREY, 12), ("0", REDT, 17)]),
        (360, "建文件以后写完 对 240 秒后", [("约 2 到 4 秒", BLUET, 15), (" 对 ", L.GREY, 12), ("仍停在 524288 字节", REDT, 15)]),
        (800, "server 收到的字节", [("4194304", BLUET, 17), (" 对 ", L.GREY, 12), ("约 12.5 万", REDT, 17)])]
for x, lab, parts in cols:
    s.text(x, sy + 22, lab, L.GREY, 12)
    xx = x
    for txt, col, sz in parts:
        s.text(xx, sy + 46, txt, col, sz, weight="bold" if sz > 12 else None)
        xx += L.tw(txt, sz) + 2

# ---------------- 最下面 ----------------
ey = B2 + BAND_H + 28
s.text(40, ey, "没改的内核里，窗口打开的通知被丢掉以后，client 靠询问拿到新窗口，写完；改过的内核里没有东西再去问，client 停在 524288 字节。",
       L.WHITE, 13.5)
s.text(1160, ey + 24, "两台实验机有时同时在跑，时间只当量级看；询问数取自发送方内核的计数器（TcpExtTCPWinProbe），没有抓包；", L.GREY, 11.5, "end")
s.text(1160, ey + 42, "没有跑不丢包的对照。", L.GREY, 11.5, "end")

s.save("05-10-probe0-exp.svg")
