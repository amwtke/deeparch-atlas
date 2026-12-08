#!/usr/bin/env python3
"""pics/05-05-backlog-path.svg：§9 程序占着连接记录的时候，包去哪里（源码里的那条路）。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "05-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

W, H = 1200, 1100
s = L.Fig(W, H, "§9 程序占着连接记录的时候，包去哪里",
          "上半是包到了，软中断在占用标记上分成两条路；下半是程序放锁时把待办补做完；红色的是这次改的那一步")

REDB, REDT = "#e05050", "#ffb0b0"
PAD = 12
GREYT = "#8a95a5"
BG = "#10131a"


def blk(x, y, w, color, items, h=None, tag=None, edge=None, sw=1.4, fill=None):
    """渐变卡片，自动排版。items: ('t',标题) ('b',白话) ('f',函数名) ('g',灰小字) ('r',红字) ('o',橙字) ('sp',留白)。返回底边 y。"""
    inner = w - 2 * PAD
    out, cy = [], y + 26
    for kind, txt in items:
        if kind == "sp":
            cy += txt
            continue
        size = {"t": 14, "b": 12, "f": 11.5, "g": 11.5, "r": 12, "o": 12}[kind]
        col = {"t": L.WHITE, "b": L.GREY, "f": L.LIGHT.get(color, L.GREY), "g": GREYT, "r": REDT, "o": L.LIGHT["orange"]}[kind]
        wt = "bold" if kind == "t" else None
        gap = {"t": 21, "b": 18, "f": 16, "g": 16, "r": 18, "o": 18}[kind]
        for ln in L.wrap(txt, size, inner):
            out.append((cy, ln, col, size, wt))
            cy += gap
    need = cy - y + 4
    hh = max(h or 0, need)
    fl = fill or f"url(#g-{color})"
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{hh}" rx="11" fill="{fl}" '
          f'stroke="{edge or L.EDGE.get(color, "#8a95a5")}" stroke-width="{sw}" filter="url(#sh)"/>')
    for ty, ln, col, size, wt in out:
        s.text(x + PAD, ty, ln, col, size, weight=wt)
    if tag:
        s.tag(x + w - 8, y, tag, "del")
    return y + hh


def lab(cx, cy, text, color, size=12, bold=True):
    """压在线上的小标签：不透明底，字不会被线穿过。"""
    w = L.tw(text, size) + 16
    s.raw(f'<rect x="{cx - w / 2:.1f}" y="{cy - 11}" width="{w:.1f}" height="22" rx="11" fill="{BG}" '
          f'stroke="{L.EDGE[color]}" stroke-width="1.1"/>')
    s.text(cx, cy + 4.5, text, L.LIGHT[color], size, "middle", "bold" if bold else None)


def decision(x, y, w, h, lines, thin_red=False):
    """判断：深底，白色边，左上一个问号小圆。lines: [(颜色, 字, 字号, 粗)]"""
    ec = "#c04040" if thin_red else "#c4cedc"
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" fill="#0a0c10" fill-opacity="0.72" stroke="{ec}" stroke-width="{1.3 if thin_red else 1.6}"/>')
    ty = y + 20
    for col, txt, size, bold in lines:
        s.text(x + 12, ty, txt, col, size, weight="bold" if bold else None)
        ty += size + 5


def mini(x, y, w, h, color, lines):
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="#0a0c10" fill-opacity="0.38" stroke="{L.EDGE[color]}" stroke-width="1.1"/>')
    for i, (col, txt, size, bold) in enumerate(lines):
        s.text(x + 9, y + 19 + i * 17, txt, col, size, weight="bold" if bold else None)


# ===================== 底板 =====================
UP_Y, UP_H = 84, 452
LOW_Y = UP_Y + UP_H + 14
LOW_H = H - 64 - LOW_Y
s.panel(20, UP_Y, 1160, UP_H, strong=True)
s.panel(20, LOW_Y, 1160, LOW_H, strong=True)
for yy, hh, t1, t2, col in [(UP_Y, UP_H, "软中断", "（包到了）", "orange"), (LOW_Y, LOW_H, "程序", "（占着，再放手）", "blue")]:
    s.raw(f'<rect x="20" y="{yy + 14}" width="5" height="{hh - 28}" rx="2.5" fill="{L.EDGE[col]}"/>')
    s.text(38, yy + 34, t1, L.WHITE, 14, weight="bold")
    s.text(38, yy + 53, t2, L.GREY, 12)

# ===================== 右侧：连接记录 =====================
SX, SW, SY, SH = 985, 195, 98, 462
s.raw(f'<rect x="{SX}" y="{SY}" width="{SW}" height="{SH}" rx="13" fill="url(#g-purple)" fill-opacity="0.55" stroke="{L.EDGE["purple"]}" stroke-width="1.6" filter="url(#sh)"/>')
s.text(SX + 14, SY + 26, "连接记录", L.WHITE, 14, weight="bold")
s.text(SX + 14, SY + 43, "struct sock", L.LIGHT["purple"], 11.5)
bx, bw = SX + 10, SW - 20
# 上限用到的两个
s.text(bx + 4, SY + 70, "上限用到的两个", L.GREY, 11.5)
for i, (nm, ln) in enumerate([("sk_rcvbuf", "sock.h:438"), ("sk_sndbuf", "sock.h:521")]):
    cx = bx + i * 90
    s.raw(f'<rect x="{cx}" y="{SY + 80}" width="85" height="30" rx="7" fill="url(#g-purple)" stroke="{L.EDGE["purple"]}" stroke-width="1.2"/>')
    s.text(cx + 42.5, SY + 100, nm, L.WHITE, 12, "middle", "bold")
    s.text(cx + 42.5, SY + 126, ln, GREYT, 11.5, "middle")
s.text(bx + 4, SY + 148, "limit 用它们算", L.LIGHT["purple"], 12, weight="bold")
# sk_backlog
BY0 = SY + 170
s.raw(f'<rect x="{bx}" y="{BY0}" width="{bw}" height="170" rx="9" fill="url(#g-orange)" stroke="{L.EDGE["orange"]}" stroke-width="1.5"/>')
s.text(bx + 10, BY0 + 20, "sk_backlog", L.WHITE, 13, weight="bold")
s.text(bx + 10, BY0 + 36, "sock.h:415-421", GREYT, 11.5)
for k, nm in enumerate(["head", "tail", "len", "rmem_alloc"]):
    cx = bx + 10 + (k % 2) * 84
    cy = BY0 + 46 + (k // 2) * 34
    cw = 78
    hot = nm == "len"
    s.raw(f'<rect x="{cx}" y="{cy}" width="{cw}" height="28" rx="6" fill="#0a0c10" fill-opacity="0.45" stroke="{L.EDGE["orange"] if not hot else "#ffaa55"}" stroke-width="{1.1 if not hot else 2}"/>')
    s.text(cx + cw / 2, cy + 19, nm, L.LIGHT["orange"] if hot else L.WHITE, 11.5 if nm == "rmem_alloc" else 12, "middle", "bold" if hot else None)
for i, ln in enumerate(L.wrap("len：待办的字节数，放锁补做完清零", 11.5, bw - 20)):
    s.text(bx + 10, BY0 + 128 + i * 15.5, ln, L.LIGHT["orange"], 11.5)
# sk_lock
LY0 = SY + 372
s.text(bx + 4, LY0 + 4, "sk_lock", L.WHITE, 13, weight="bold")
s.text(bx + 4 + L.tw("sk_lock", 13) + 8, LY0 + 4, "sock.h:468", GREYT, 11.5)
s.text(bx + 4, LY0 + 22, "两层：自旋锁和占用标记", L.GREY, 11.5)
for i, (nm, sub) in enumerate([("slock", ""), ("owned", "1")]):
    cx = bx + i * 90
    ec = "#ffaa55" if nm == "owned" else L.EDGE["purple"]
    s.raw(f'<rect x="{cx}" y="{LY0 + 32}" width="85" height="32" rx="7" fill="url(#g-purple)" stroke="{ec}" stroke-width="{2 if nm == "owned" else 1.2}"/>')
    s.text(cx + 42.5, LY0 + 53, nm, L.WHITE, 12.5, "middle", "bold")

# ===================== 上泳道 =====================
# 1 收包入口 + 判断
EX, EY, EW = 168, 104, 216
eb = blk(EX, EY, EW, "orange", [("t", "收包入口，看占用标记"), ("f", "tcp_v4_rcv"), ("f", "net/ipv4/tcp_ipv4.c:2147")], h=172)
DBX, DBY, DBW, DBH = EX + 12, EY + 72, EW - 24, 90
decision(DBX, DBY, DBW, DBH, [(L.WHITE, "占用标记 owned 是 1 吗？", 12.5, True),
                               (L.LIGHT["orange"], "sock_owned_by_user", 11.5, False),
                               (GREYT, "include/net/sock.h:1807", 11.5, False),
                               (GREYT, "net/ipv4/tcp_ipv4.c:2318", 11.5, False)])
TOPY, BOTY = DBY + 18, DBY + 74   # 两个出口的 y
# 当场处理
DX, DY, DW = 740, 136, 205
dob = blk(DX, DY, DW, "blue", [("t", "当场处理"), ("f", "tcp_v4_do_rcv"), ("f", "net/ipv4/tcp_ipv4.c:1859"), ("b", "软中断自己把包处理完")], h=108)
s.flow(f"M {DBX + DBW} {TOPY} H {DX - 2}", "blue", sw=2.8)
lab(560, TOPY, "0，没占着", "blue")
# 排进待办
AX, AY, AW = 480, 214, 230
STX, STW = AX + 12, AW - 24
s.raw(f'<rect x="{AX}" y="{AY}" width="{AW}" height="304" rx="11" fill="url(#g-orange)" stroke="{L.EDGE["orange"]}" stroke-width="1.4" filter="url(#sh)"/>')
s.text(AX + PAD, AY + 26, "排进待办队列", L.WHITE, 14, weight="bold")
s.text(AX + PAD, AY + 47, "tcp_add_backlog", L.LIGHT["orange"], 11.5)
s.text(AX + PAD, AY + 63, "net/ipv4/tcp_ipv4.c:1973", L.LIGHT["orange"], 11.5)
# step 1
y1 = AY + 76
mini(STX, y1, STW, 62, "orange", [(L.WHITE, "① 先试着并到队尾的包", 12, True), (GREYT, "net/ipv4/tcp_ipv4.c:2008", 11.5, False), (L.GREY, "这一步不看上限", 12, False)])
# step 2 (红)
y2 = y1 + 62 + 8
H2 = 98
s.raw(f'<rect x="{STX - 4}" y="{y2 - 4}" width="{STW + 8}" height="{H2 + 8}" rx="11" fill="{REDB}" fill-opacity="0.22"/>')
s.raw(f'<rect x="{STX}" y="{y2}" width="{STW}" height="{H2}" rx="8" fill="#5f1e1e" stroke="{REDB}" stroke-width="3"/>')
s.text(STX + 10, y2 + 20, "② 算 limit", "#ffffff", 12.5, weight="bold")
for i, ln in enumerate(L.wrap("接收缓冲区的 2 倍加发送缓冲区的一半加 64 KB", 12, STW - 20)):
    s.text(STX + 10, y2 + 39 + i * 17, ln, REDT, 12)
s.text(STX + 10, y2 + H2 - 9, "tcp_ipv4.c:2088 到 2098", GREYT, 11.5)
s.tag(STX + STW - 6, y2, "这次改的", "del")
# step 3
y3 = y2 + H2 + 8
mini(STX, y3, STW, 44, "orange", [(L.WHITE, "③ 调 sk_add_backlog", 12, True), (GREYT, "include/net/sock.h:1156", 11.5, False)])
y3c = y3 + 22
# 入口箭头
s.flow(f"M {DBX + DBW} {BOTY} H {AX - 2}", "orange", sw=2.8)
lab(426, BOTY, "1，占着", "orange")

# 红色挂牌（E 卡片下面，连到红色一步）
CLX, CLW = 206, 258
cly, clh = y2 - 8, H2 + 16
s.raw(f'<rect x="{CLX}" y="{cly}" width="{CLW}" height="{clh}" rx="9" fill="{REDB}" fill-opacity="0.14" stroke="{REDB}" stroke-width="1.6"/>')
s.text(CLX + 12, cly + 21, "改的这一步", REDT, 13, weight="bold")
for i, ln in enumerate(["不是初始网络命名空间的连接，", "limit 换成 32 位整数的最大值", "（插在 tcp_ipv4.c:2098 之后）"]):
    s.text(CLX + 12, cly + 41 + i * 17, ln, REDT, 12)
s.flow(f"M {CLX + CLW} {y2 + H2 / 2} H {STX - 5}", "red", sw=2.6)

# 判断：待办是不是满了
QX, QY, QW = 740, 276, 205
qb = blk(QX, QY, QW, "purple", [("t", "待办满了吗"), ("f", "sk_rcvqueues_full"), ("f", "include/net/sock.h:1148"),
                                ("b", "待办字节数加接收队列"), ("b", "字节数，大于 limit 吗")], h=118)
qcy = QY + 59
s.flow(f"M {AX + AW} {y3c} H 726 V {qcy} H {QX - 2}", "orange", sw=2.6)
# 没超 -> 连接记录 sk_backlog
okx = QX + QW
s.flow(f"M {okx + 1} {qcy} H {bx - 2}", "green", sw=2.8)
s.text((okx + bx) / 2, qcy - 10, "没超", L.LIGHT["green"], 12, "middle", "bold")
# 超了 -> 丢
DRY = QY + 118 + 30
drb = blk(QX, DRY, QW, "red", [("t", "丢掉"), ("b", "计一次 TcpExtTCPBacklogDrop"), ("g", "net/ipv4/tcp_ipv4.c:2108")], h=88)
s.flow(f"M {QX + QW / 2} {QY + 119} V {DRY - 2}", "red", sw=2.8)
s.text(QX + QW / 2 + 10, QY + 119 + 18, "超了", L.LIGHT["red"], 12, weight="bold")

# ===================== 下泳道 =====================
RA = LOW_Y + 86          # 第一排卡片上沿
# 程序读数据
l1x, l1w = 168, 170
l1b = blk(l1x, RA, l1w, "blue", [("t", "程序读数据"), ("f", "tcp_recvmsg"), ("f", "net/ipv4/tcp.c:2965"), ("b", "在这个调用里占着记录，"), ("b", "拷数据")], h=150)
# 拷数据
l3x, l3w = 372, 170
l3b = blk(l3x, RA, l3w, "blue", [("t", "拷数据"), ("b", "可能睡着，或者被缺页卡住"), ("sp", 4), ("o", "这期间上泳道的包一直在往待办里排")], h=150)
s.flow(f"M {l1x + l1w + 1} {RA + 75} H {l3x - 2}", "blue", sw=2.6)
# 占用标记置 1：从 L1 上去，沿顶部走到 owned
ly = LOW_Y + 62
ox = bx + 90 + 42
s.flow(f"M 290 {RA - 1} V {ly} H {ox} V {SY + 404 + 32 + 5}", "blue", sw=2.8)
s.text(560, ly - 9, "lock_sock_nested：owned 置 1（net/core/sock.c:3786）", L.LIGHT["blue"], 12, "middle", "bold")
# 虚线：软中断看到的就是它
s.flow(f"M 190 {RA - 1} V {EY + 172 + 4}", "d", sw=2.2, dash="7,5")
for i, ln in enumerate(["软中断看到的", "就是它"]):
    s.text(198, UP_Y + UP_H - 38 + i * 16, ln, L.GREY, 12)
# 放手补做
l4x, l4w = 700, 470
s.raw(f'<rect x="{l4x}" y="{RA}" width="{l4w}" height="150" rx="11" fill="url(#g-blue)" stroke="{L.EDGE["blue"]}" stroke-width="1.4" filter="url(#sh)"/>')
s.text(l4x + PAD, RA + 26, "放手时补做待办", L.WHITE, 14, weight="bold")
s.text(l4x + PAD, RA + 46, "__release_sock", L.LIGHT["blue"], 11.5)
s.text(l4x + PAD + 112, RA + 46, "net/core/sock.c:3196", L.LIGHT["blue"], 11.5)
mw = 143
mx0 = l4x + 12
my0 = RA + 60
steps = [
    [(L.WHITE, "摘下整条链表，", 12, True), (L.WHITE, "放掉自旋锁", 12, True)],
    [(L.WHITE, "逐个调", 12, True), (L.LIGHT["blue"], "sk_backlog_rcv", 12, False), (GREYT, "sock.h:1180", 11.5, False)],
    [(L.WHITE, "最后把 len 清零", 12, True), (GREYT, "sock.c:3230", 11.5, False)],
]
for k, st in enumerate(steps):
    xx = mx0 + k * (mw + 8)
    mini(xx, my0, mw, 80, "blue", st)
    if k:
        s.flow(f"M {xx - 9} {my0 + 40} H {xx - 1}", "blue", sw=2)
# 箭头 release_sock
s.flow(f"M {l3x + l3w + 1} {RA + 75} H {l4x - 2}", "blue", sw=2.8)
s.text((l3x + l3w + l4x) / 2, RA + 56, "release_sock", L.LIGHT["blue"], 12, "middle", "bold")
s.text((l3x + l3w + l4x) / 2, RA + 72 + 18, "net/core/sock.c:3791", GREYT, 11.5, "middle")

# ---- 第二排：补做的包怎么走 ----
RB = RA + 150 + 64
cxm = mx0 + 1 * (mw + 8) + mw / 2        # 第二个小格的中线
l5x, l5w = 168, 232
s.flow(f"M {cxm} {my0 + 81} V {RA + 150 + 22} H {l5x + l5w / 2} V {RB - 2}", "blue", sw=2.6)
s.text(560, RA + 150 + 41, "每个包都交给它：TCP 的 sk_backlog_rcv 就是 tcp_v4_do_rcv", L.LIGHT["blue"], 12, "middle", "bold")
l5b = blk(l5x, RB, l5w, "blue", [("t", "处理摘下来的包"), ("f", "tcp_v4_do_rcv"), ("f", "net/ipv4/tcp_ipv4.c:1859"),
                                 ("b", "和软中断当场处理调的是同一个函数")], h=124)
# 判断：接收队列
d3x, d3w, d3h = 448, 222, 140
d3y = RB
decision(d3x, d3y, d3w, d3h, [(L.WHITE, "接收队列这一关", 13, True), (L.GREY, "已占字节数超过", 12, False), (L.GREY, "sk_rcvbuf 吗？", 12, False),
                               (GREYT, "net/ipv4/tcp_input.c:5381", 11.5, False)], thin_red=True)
s.flow(f"M {l5x + l5w + 1} {RB + 62} H {d3x - 2}", "blue", sw=2.6)
# 没超 -> 进接收队列
gx, gw = 724, 250
gy = RB
blk(gx, gy, gw, "green", [("t", "进接收队列"), ("b", "程序读走")], h=60)
s.flow(f"M {d3x + d3w} {gy + 30} H {gx - 2}", "green", sw=2.8)
s.text((d3x + d3w + gx) / 2, gy + 20, "没超", L.LIGHT["green"], 12, "middle", "bold")
# 超了 -> 收缩队列
ry = RB + 76
rx, rw = 724, 446
rb_ = blk(rx, ry, rw, "red", [("t", "收缩队列，不够就丢"), ("f", "tcp_prune_queue  net/ipv4/tcp_input.c:6012"),
                              ("b", "TcpExtTCPOFODrop（net/ipv4/tcp_input.c:5413）"),
                              ("b", "TcpExtRcvPruned（net/ipv4/tcp_input.c:6052）")], h=104, edge="#c04040", sw=1.3)
s.flow(f"M {d3x + d3w} {ry + 52} H {rx - 2}", "red", sw=2.8)
s.text((d3x + d3w + rx) / 2, ry + 42, "超了", L.LIGHT["red"], 12, "middle", "bold")
s.text(d3x + d3w / 2, d3y + d3h + 22, "补丁没有动这一关", REDT, 12.5, "middle", "bold")

# ===================== 图例和小字 =====================
ey = H - 52
x = 38
for col, t in [("blue", "程序和当场处理"), ("red", "被改的一步和丢包"), ("orange", "待办队列"), ("green", "放行"), ("purple", "锁和缓冲区上限")]:
    s.raw(f'<rect x="{x}" y="{ey - 11}" width="14" height="14" rx="4" fill="url(#g-{col})" stroke="{L.EDGE[col]}" stroke-width="1.2"/>')
    s.text(x + 22, ey + 1, t, L.GREY, 12)
    x += 22 + L.tw(t, 12) + 26
s.text(38, ey + 26, "C7·进程不一定在场：程序占着记录时，包不等它，先排进待办。", L.GREY, 12)
s.text(1160, ey + 26, "C8·一台机器上很多程序：limit 防的是一条连接的待办吃光共用的内存。", L.GREY, 12, "end")

s.save("05-05-backlog-path.svg")
