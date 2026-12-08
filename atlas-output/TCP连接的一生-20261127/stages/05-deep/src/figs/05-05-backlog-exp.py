#!/usr/bin/env python3
"""pics/05-05-backlog-exp.svg：§9 实验，程序占着连接记录，待办队列装到哪里（没改的内核对改过的内核）。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "05-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

BAND_H = 314
B1 = 84
MID_Y = B1 + BAND_H + 10
MID_H = 132
B2 = MID_Y + MID_H + 10
STRIP_Y = B2 + BAND_H + 10
STRIP_H = 124
END_Y = STRIP_Y + STRIP_H + 24
W, H = 1200, END_Y + 56

s = L.Fig(W, H, "§9 实验：程序占着连接记录，待办队列装到哪里",
          "上下两栏对着看，同一样东西画在同一个位置；上栏没改的内核 7.0.0-lab00，下栏改过的内核 7.0.0-lab05；数是 main 一组第一遍和第二遍")

REDB, REDT = "#e05050", "#ff8888"
BLUE, BLUET = L.EDGE["blue"], L.LIGHT["blue"]
ORE, ORT = L.EDGE["orange"], L.LIGHT["orange"]
GREENT = L.LIGHT["green"]
BG = "#10131a"

BOX_Y, BOX_H = 8, 228
CX, CW = 140, 240
RX, RW = 450, 150
SX, SW = 670, 510
BAR_X0 = SX + 32            # 待办条起点
BAR_W = 446                 # 待办条最大长度
LIM_PX = 70                 # 上限竖线离条起点多远
LIM_X = BAR_X0 + LIM_PX


def kv(x, y, label, val, unit, vcol=L.WHITE, vsize=16, lcol=L.GREY, wt="bold", lsize=12):
    """一行：小字名称 + 大字数 + 小字单位；返回右端 x。"""
    if label:
        s.text(x, y, label, lcol, lsize)
        x += L.tw(label, lsize) + 5
    s.text(x, y, val, vcol, vsize, weight=wt)
    x += L.tw(val, vsize) + 4
    if unit:
        s.text(x, y, unit, lcol, lsize)
        x += L.tw(unit, lsize) + 2
    return x


def frame(x, y, w, h, name):
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="#ffffff" fill-opacity="0.035" '
          f'stroke="#ffffff" stroke-opacity="0.2" stroke-width="1.2"/>')
    s.text(x + 14, y + 22, name, L.GREY, 13, weight="bold")


def cross(cx, cy, r=5):
    s.raw(f'<path d="M{cx - r},{cy - r} L{cx + r},{cy + r} M{cx + r},{cy - r} L{cx - r},{cy + r}" '
          f'stroke="{REDB}" stroke-width="2.6" stroke-linecap="round"/>')


def band(b, kind):
    base = kind == "base"
    Y0 = b + 8
    ecol = BLUE if base else REDB
    # ---- 栏底板和栏名 ----
    s.raw(f'<rect x="20" y="{b}" width="1160" height="{BAND_H}" rx="14" fill="#ffffff" fill-opacity="0.028"/>')
    s.raw(f'<rect x="20" y="{b + 14}" width="5" height="{BAND_H - 28}" rx="2.5" fill="{ecol}"/>')
    s.text(38, Y0 + 30, "没改的内核" if base else "改过的内核", L.WHITE, 15, weight="bold")
    s.text(38, Y0 + 52, "7.0.0-lab00" if base else "7.0.0-lab05", BLUET if base else "#ffb0b0", 12.5, weight="bold")
    frame(CX, Y0, CW, BOX_H, "client")
    frame(RX, Y0, RW, BOX_H, "router")
    frame(SX, Y0, SW, BOX_H, "server")

    # ---- 连线：两栏一样，调暗；只有丢包的小叉是亮的 ----
    my = Y0 + 112
    with s.dim(0.6):
        s.flow(f"M {CX + CW} {my} H {RX - 3}", "blue", sw=5)
        s.flow(f"M {RX + RW} {my} H {SX - 3}", "blue", sw=5)
        s.text((CX + CW + RX) / 2, my - 17, "10.0.1.2", L.GREY, 12, "middle")
        s.text((RX + RW + SX) / 2, my - 17, "10.0.2.2", L.GREY, 12, "middle")
        s.text((RX + RW + SX) / 2, my + 24, "端口 9000", L.GREY, 12, "middle")
    if base:
        for cxx in (RX + RW + 17, RX + RW + 35, RX + RW + 53):
            cross(cxx, my)

    # ---- client ----
    with s.dim(0.62):
        s.raw(f'<rect x="{CX + 12}" y="{Y0 + 32}" width="{CW - 24}" height="66" rx="10" fill="url(#g-blue)" stroke="{BLUE}" stroke-width="1.3"/>')
        s.text(CX + 24, Y0 + 55, "client 程序", L.WHITE, 14, weight="bold")
        s.text(CX + 24, Y0 + 75, "普通 send，每次写 64 KB，", L.GREY, 12)
        s.text(CX + 24, Y0 + 91, "一直写", L.GREY, 12)
        s.text(CX + 14, Y0 + 120, "client 网卡 tso off、gso off", L.GREY, 12)
        s.text(CX + 14, Y0 + 138, "每个包一个满包 1448 字节", L.GREY, 12)
    s.text(CX + 14, Y0 + 168, "没确认的包", L.GREY, 12)
    a, b2 = ("1910 / 1915", "") if base else ("1888 / 1892", "")
    kv(CX + 14, Y0 + 192, "", a, "个", BLUET if base else ORT, 17)

    # ---- router ----
    with s.dim(0.62):
        rx = RX + RW / 2
        for i, ln in enumerate(["两个方向各加", "5 毫秒延迟"]):
            s.text(rx, Y0 + 64 + i * 22, ln, L.WHITE, 14 if i else 12.5, "middle", "bold" if i else None)
        for i, ln in enumerate(["去 server 方向", "限速 400 Mbit/s", "没加丢包"]):
            s.text(rx, Y0 + 134 + i * 20, ln, L.GREY, 12, "middle")

    # ---- server ----
    with s.dim(0.62):
        s.raw(f'<rect x="{SX + 12}" y="{Y0 + 30}" width="250" height="48" rx="10" fill="url(#g-blue)" stroke="{BLUE}" stroke-width="1.3"/>')
        s.text(SX + 24, Y0 + 51, "stuck_reader", L.WHITE, 13.5, weight="bold")
        s.text(SX + 24, Y0 + 69, "recv 卡在缺页上，占着记录 8 秒", L.GREY, 12)
    # 放手后补做待办用时
    rel = "74 / 108" if base else "361 / 463"
    s.text(SX + 282, Y0 + 46, "放手后补做待办用（只是量级）", L.GREY, 12)
    kv(SX + 282, Y0 + 70, "", rel, "微秒", BLUET if base else ORT, 17)

    # ---- server：连接记录卡片 ----
    cy0 = Y0 + 86
    s.raw(f'<rect x="{SX + 12}" y="{cy0}" width="{SW - 24}" height="130" rx="11" fill="url(#g-purple)" '
          f'stroke="{L.EDGE["purple"]}" stroke-width="1.6" filter="url(#sh)"/>')
    s.text(SX + 24, cy0 + 20, "连接记录", L.WHITE, 14, weight="bold")
    # owned 小格（两栏一样，红色边）
    s.raw(f'<rect x="{SX + 116}" y="{cy0 + 5}" width="104" height="22" rx="6" fill="#0a0c10" fill-opacity="0.5" stroke="{REDB}" stroke-width="2"/>')
    s.text(SX + 168, cy0 + 21, "owned = 1", REDT, 13, "middle", "bold")
    # 接收缓冲区小格
    rbx = SX + SW - 12 - 12 - 196
    s.raw(f'<rect x="{rbx}" y="{cy0 + 5}" width="196" height="22" rx="6" fill="#0a0c10" fill-opacity="0.5" stroke="{L.EDGE["purple"]}" stroke-width="1.4"/>')
    s.text(rbx + 10, cy0 + 21, "接收缓冲区", L.GREY, 12)
    s.text(rbx + 10 + 62, cy0 + 21, "8192", L.WHITE, 14, weight="bold")
    s.text(rbx + 10 + 62 + L.tw("8192", 14) + 4, cy0 + 21, "字节", L.GREY, 12)
    # 待办条
    s.text(SX + 24, cy0 + 52, "待办队列", ORT, 12, weight="bold")
    by = cy0 + 60
    bh = 24
    s.raw(f'<rect x="{BAR_X0}" y="{by}" width="{BAR_W}" height="{bh}" rx="5" fill="#ffffff" fill-opacity="0.06" stroke="#ffffff" stroke-opacity="0.2" stroke-width="1"/>')
    if base:
        n = 100048 / 104960 * LIM_PX
        s.raw(f'<rect x="{BAR_X0}" y="{by}" width="{n:.1f}" height="{bh}" rx="5" fill="url(#g-orange)" stroke="{ORE}" stroke-width="1.4"/>')
    else:
        end = BAR_X0 + BAR_W - 22
        s.raw(f'<rect x="{BAR_X0}" y="{by}" width="{end - BAR_X0}" height="{bh}" rx="5" fill="url(#g-orange)" stroke="#ffaa55" stroke-width="2"/>')
        # 条被截断的标记
        for dx in (0, 7):
            s.raw(f'<path d="M{end + dx + 6},{by - 3} L{end + dx - 2},{by + bh / 2} L{end + dx + 6},{by + bh + 3}" fill="none" stroke="#c4cedc" stroke-width="1.8" stroke-linecap="round"/>')
    # 上限竖线
    s.raw(f'<line x1="{LIM_X}" y1="{by - 12}" x2="{LIM_X}" y2="{by + bh + 8}" stroke="#ffffff" stroke-width="2.4"/>')
    s.text(LIM_X + 8, by - 3, "上限 104960 字节", L.WHITE, 12, weight="bold")
    # 条上的数
    if base:
        kv(LIM_X + 10, by + 18, "", "100048 / 107288", "字节", ORT, 16)
    else:
        kv(LIM_X + 14, by + 18, "", "2851832 / 2856176", "字节", "#ffffff", 16)
        s.text(BAR_X0 + BAR_W - 30, by + 18, "约 27 倍上限", "#ffffff", 14, "end", "bold")
    # 记录卡片下面一行
    if base:
        s.text(SX + 24, cy0 + 110, "第一次丢包：卡住后第 67 / 72 次调用，", REDT, 12, weight="bold")
        s.text(SX + 24 + L.tw("第一次丢包：卡住后第 67 / 72 次调用，", 12) + 4, cy0 + 110, "待办加接收队列 105288 / 113976 字节", REDT, 12)
    else:
        # 补做时进接收队列：红色虚线箭头，从条指向接收缓冲区小格
        ax = rbx + 98
        s.flow(f"M {ax} {by - 1} V {cy0 + 30}", "red", sw=2.4, dash="6,4")
        s.text(SX + 24, cy0 + 106, "补做时进接收队列，只有 8192 字节，后面的包被丢；", REDT, 12, weight="bold")
        s.text(SX + 24, cy0 + 122, "TcpExtTCPOFODrop 125 / 125，TcpExtRcvPruned 126 / 126", REDT, 12)

    # ---- 框下面的三行 ----
    ly = Y0 + BOX_H + 28
    x = CX
    x = kv(x, ly, "卡住期间 tcp_add_backlog 被调用", "1911 / 1915" if base else "1889 / 1891", "次，丢 ", BLUET, 15)
    kv(x, ly, "", "1845 / 1844" if base else "0", "个", REDT if base else GREENT, 17)
    if base:
        kv(CX, ly + 21, "重发 TcpRetransSegs", "1892 / 2014", "；快速重传 999、慢启动重发 888（第一遍）", L.WHITE, 12.5, wt=None)
        s.text(CX, ly + 40, "接收队列一关：TcpExtTCPOFODrop 2 / 3，TcpExtRcvPruned 3 / 4", L.GREY, 12)
    else:
        kv(CX, ly + 21, "重发 TcpRetransSegs", "1939 / 1939", "；快速重传 0、慢启动重发 1934（第一遍）", L.WHITE, 12.5, wt=None)
        s.text(CX, ly + 40, "接收队列一关：TcpExtTCPOFODrop 125 / 125，TcpExtRcvPruned 126 / 126", REDT, 12)


band(B1, "base")
band(B2, "mod")

# ---------------- 时间线 + 对比带 ----------------
s.raw(f'<rect x="20" y="{MID_Y}" width="1160" height="{MID_H}" rx="14" fill="#ffffff" fill-opacity="0.07" stroke="#ffffff" stroke-opacity="0.18"/>')
s.text(38, MID_Y + 30, "时间线", L.WHITE, 15, weight="bold")
s.text(38, MID_Y + 50, "两栏共用", L.GREY, 12)
tl = [
    ("0 到 3 秒", "", "server 正常读，接收缓冲区自己长到约 9.4 MB", False),
    ("第 3 秒", "t=3000.1ms", "SO_RCVBUF 改成 4096，内核翻倍成 8192", False),
    ("第 3 到 11 秒", "", "recv 卡在缺页上，占着记录 8 秒", True),
    ("第 11 秒", "t=11003.6ms", "放手，SO_RCVBUF 改回 4 MB，再读 10 秒", False),
]
cw_, gap_ = 244, 21
tx0 = 140
for i, (t1, t2, tx, hot) in enumerate(tl):
    x = tx0 + i * (cw_ + gap_)
    ec = ORE if hot else "#8a95a5"
    s.raw(f'<rect x="{x}" y="{MID_Y + 12}" width="{cw_}" height="70" rx="10" fill="url(#g-{"orange" if hot else "grey"})" stroke="{ec}" stroke-width="{1.8 if hot else 1.1}"/>')
    s.text(x + 12, MID_Y + 32, t1, ORT if hot else L.WHITE, 13.5, weight="bold")
    if t2:
        s.text(x + cw_ - 10, MID_Y + 32, t2, "#8a95a5", 11.5, "end")
    for j, ln in enumerate(L.wrap(tx, 12, cw_ - 24)):
        s.text(x + 12, MID_Y + 52 + j * 16, ln, L.GREY, 12)
    if i < 3:
        s.flow(f"M {x + cw_ + 2} {MID_Y + 47} H {x + cw_ + gap_ - 2}", "w", sw=2)
# 对比三项
cy_ = MID_Y + 112
x = 140
s.text(38, cy_, "两栏对比", L.WHITE, 14, weight="bold")
for lab, a, b_, tail in [("待办最大值", "100048", "2851832", "字节（第一遍）"),
                         ("待办一关丢包", "1845", "0", "（第一遍）"),
                         ("重发数", "1892", "1939", "（第一遍），没有变少")]:
    s.text(x, cy_, lab, L.GREY, 12.5)
    x += L.tw(lab, 12.5) + 8
    s.text(x, cy_ + 1, a, BLUET, 17, weight="bold"); x += L.tw(a, 17) + 5
    s.text(x, cy_, "对", L.GREY, 12); x += 12 + 6
    s.text(x, cy_ + 1, b_, REDT if b_ != "0" else GREENT, 17, weight="bold"); x += L.tw(b_, 17) + 4
    s.text(x, cy_, tail, L.GREY, 12); x += L.tw(tail, 12) + 34

# ---------------- 另外两组 ----------------
s.raw(f'<rect x="20" y="{STRIP_Y}" width="1160" height="{STRIP_H}" rx="14" fill="#ffffff" fill-opacity="0.028"/>')
s.text(38, STRIP_Y + 28, "另外两组", L.WHITE, 15, weight="bold")
s.text(38, STRIP_Y + 48, "参数不同，", L.GREY, 12)
s.text(38, STRIP_Y + 64, "搭法一样", L.GREY, 12)
c1, c2 = 380, 780
s.text(c1, STRIP_Y + 26, "没改的内核 7.0.0-lab00", BLUET, 12.5, weight="bold")
s.text(c2, STRIP_Y + 26, "改过的内核 7.0.0-lab05", REDT, 12.5, weight="bold")
rows = [
    ("check（不改接收缓冲区）", "待办最大 2851344 / 2861360 字节，丢包 0", "待办最大 2880880 / 2846168 字节，丢包 0"),
    ("norto（rto_min 20s）", "待办最大 118320 / 102944 字节，丢包 1841 / 1824", "待办最大 2882024 / 2885632 字节，丢包 0 / 0"),
]
for i, (n1, a_, b_) in enumerate(rows):
    y = STRIP_Y + 54 + i * 26
    s.text(140, y, n1, L.WHITE, 12.5, weight="bold")
    s.text(c1, y, a_, L.GREY, 12)
    s.text(c2, y, b_, L.GREY, 12)
s.text(140, STRIP_Y + 54 + 50, "check：上限约 19 MB，待办装不到，两种内核一样。norto：client 去 server 的路由上，重发超时下限设成 20 秒。", "#8a95a5", 11.5)

# ---------------- 最下面 ----------------
ey = END_Y
s.text(40, ey, "没改的内核里待办装到上限附近就丢；改过的内核里待办装到 2.85 MB 左右，不丢，", L.WHITE, 13.5)
s.text(40, ey + 21, "丢包转到了接收队列那一关，重发数没有变少。", L.WHITE, 13.5)
s.text(1160, ey - 4, "这是守规矩的发送方：client 是一条普通的 TCP 连接，没有造包；", L.GREY, 11.5, "end")
s.text(1160, ey + 12, "不看窗口一直发的对方没有测，所以 2.85 MB 不是改过的内核上待办能涨到的最大值。", L.GREY, 11.5, "end")
s.text(1160, ey + 30, "C8·一台机器上很多程序", L.GREY, 12, "end")

s.save("05-05-backlog-exp.svg")
