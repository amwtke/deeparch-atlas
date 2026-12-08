#!/usr/bin/env python3
"""pics/05-01-objects-path.svg：§5 close 以后，连接记录走哪条路（源码里的那条路）。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "05-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

W, H = 1200, 926
s = L.Fig(W, H, "§5 close 以后，连接记录走哪条路",
          "上半是 close 从程序一路走到连接记录，下半是连接记录在 close 之后能去的两个地方；红色的是这次改的那个判断")

REDB = "#e05050"
REDT = "#ffb0b0"
PAD = 12


def blk(x, y, w, color, items, h=None, tag=None):
    """渐变卡片，自动排版。items: ('t',标题) ('b',白话) ('f',函数名) ('g',灰小字) ('r',红字) ('sp',留白)。返回底边 y。"""
    inner = w - 2 * PAD
    out, cy = [], y + 26
    for kind, txt in items:
        if kind == "sp":
            cy += txt
            continue
        size = {"t": 14, "b": 12, "f": 11.5, "g": 11.5, "r": 12}[kind]
        col = {"t": L.WHITE, "b": L.GREY, "f": L.LIGHT[color], "g": "#8a95a5", "r": REDT}[kind]
        wt = "bold" if kind in ("t",) else None
        gap = {"t": 21, "b": 18, "f": 16, "g": 16, "r": 18}[kind]
        for ln in L.wrap(txt, size, inner):
            out.append((cy, ln, col, size, wt))
            cy += gap
    need = cy - y + 4
    hh = max(h or 0, need)
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{hh}" rx="11" fill="url(#g-{color})" '
          f'stroke="{L.EDGE[color]}" stroke-width="1.4" filter="url(#sh)"/>')
    for ty, ln, col, size, wt in out:
        s.text(x + PAD, ty, ln, col, size, weight=wt)
    if tag:
        s.tag(x + w - 8, y, tag, "del")
    return y + hh


def mini(x, y, w, h, color, text, size=12.5, tcol=None):
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="7" fill="url(#g-{color})" stroke="{L.EDGE[color]}" stroke-width="1.2"/>')
    s.text(x + w / 2, y + h / 2 + 4.5, text, tcol or L.WHITE, size, "middle", "bold")


# ================= 上半 =================
TOP_Y = 84
TH = 368
s.panel(20, TOP_Y, 1160, TH + 54, "上半：close 从程序走到连接记录（到卡片 4 为止，进程都还在）", strong=True)
CY = TOP_Y + 40
cols = [(39, 128), (191, 190), (405, 184), (613, 292), (971, 190)]
(x1, w1), (x2, w2), (x3, w3), (x4, w4), (x5, w5) = cols

# 1 程序
b1 = blk(x1, CY, w1, "blue", [("t", "程序关掉 fd"), ("f", "close(fd)"), ("g", "系统调用"), ("sp", 8),
                              ("b", "fd 这一格马上可以被别的 open 复用")], h=150)
s.badge(x1 + 6, CY + 2, 1, "blue", r=11)

# 2 socket 收尾
yb = CY
b2 = blk(x2, CY, w2, "blue", [("t", "socket 收尾"), ("f", "sock_close"), ("f", "__sock_release"), ("f", "net/socket.c:653")], h=TH)
s.badge(x2 + 6, CY + 2, 2, "blue", r=11)
dy = CY + 108
mini(x2 + 12, dy, 66, 28, "blue", "file")
mini(x2 + 106, dy, 72, 28, "blue", "socket")
cx = x2 + 142
by = dy + 100
s.raw(f'<line x1="{cx}" y1="{dy + 30}" x2="{cx}" y2="{by - 2}" stroke="{REDB}" stroke-width="2.2" stroke-dasharray="5,4" marker-end="url(#m-red)"/>')
s.raw(f'<path d="M{cx - 8},{dy + 59} L{cx + 8},{dy + 75} M{cx + 8},{dy + 59} L{cx - 8},{dy + 75}" stroke="{REDB}" stroke-width="3" stroke-linecap="round"/>')
mini(x2 + 98, by, 80, 28, "purple", "连接记录")
s.note(x2 + 12, dy + 52, ["socket 的 sk 指针，", "在这里被清成空", "net/socket.c:663"], L.LIGHT["red"], 11.5, 16)

# 3 协议族
b3 = blk(x3, CY, w3, "blue", [("t", "协议族决定要不要等"), ("f", "inet_release"), ("f", "net/ipv4/af_inet.c:419"), ("sp", 8),
                              ("b", "默认不等，timeout 为 0；设了 SO_LINGER 才取程序设的时间"), ("g", "af_inet.c:439-442")], h=TH)
s.badge(x3 + 6, CY + 2, 3, "blue", r=11)

# 4 TCP 收尾
b4 = blk(x4, CY, w4, "blue", [("t", "TCP 决定怎么收尾"), ("f", "tcp_close、__tcp_close"), ("f", "net/ipv4/tcp.c:3347、3175")], h=TH)
s.badge(x4 + 6, CY + 2, 4, "blue", r=11)
RX, RW = x4 + 12, w4 - 24
ry = CY + 82
rows = [  # (颜色, 行们, 高)，次序照源码
    ("n", ["监听的、已经是 CLOSE 的：", "跳过下面三个判断", "tcp.c:3183、3207"], 60),
    ("n", ["读队列里还有没读走的数据：", "发 RST"], 46),
    ("red", ["SO_LINGER 且时间为 0，当场断开", "非初始命名空间里每次 close 都算这一条", "tcp.c:3225"], 76),
    ("n", ["否则发 FIN", "tcp.c:3229"], 46),
]
ys4 = []
for i, (kind, lines, rh) in enumerate(rows):
    ys4.append(ry)
    if kind == "red":
        s.raw(f'<rect x="{RX - 4}" y="{ry - 4}" width="{RW + 8}" height="{rh + 8}" rx="11" fill="{REDB}" fill-opacity="0.22"/>')
        s.raw(f'<rect x="{RX}" y="{ry}" width="{RW}" height="{rh}" rx="8" fill="#5f1e1e" stroke="{REDB}" stroke-width="3"/>')
        s.text(RX + 10, ry + 20, lines[0], "#ffffff", 12.5, weight="bold")
        s.text(RX + 10, ry + 40, lines[1], REDT, 12, weight="bold")
        s.text(RX + 10, ry + 59, lines[2], REDT, 11.5)
        s.tag(RX + RW - 6, ry, "这次改的", "del")
    else:
        s.raw(f'<rect x="{RX}" y="{ry}" width="{RW}" height="{rh}" rx="8" fill="#0a0c10" fill-opacity="0.35" stroke="{L.EDGE["blue"]}" stroke-width="1"/>')
        for j, ln in enumerate(lines):
            small = ln.startswith("tcp.c")
            s.text(RX + 10, ry + 20 + j * 18, ln, "#8a95a5" if small else L.WHITE, 11.5 if small else 12)
    ry += rh + 18
# 行与行之间的小箭头：(a)到(b)都不是，(b)到(c)没有，(c)到(d)没过
for i, lab in enumerate(["都不是", "没有", "没过"]):
    ya = ys4[i] + rows[i][2]
    s.vl(RX + 18, ya + 1, ya + 19, color="d", sw=1.6)
    s.text(RX + 30, ya + 14, lab, L.GREY, 11.5)

# 5 孤儿
b5 = blk(x5, CY, w5, "orange", [("t", "摘开连接记录，变成孤儿"), ("f", "sock_orphan"), ("f", "include/net/sock.h:2123"), ("sp", 6),
                                ("b", "标上 SOCK_DEAD；sk_socket、sk_wq 清空"),
                                ("b", "引用计数 1 变 2"), ("g", "（tcp.c:3266）")], h=TH)
s.badge(x5 + 6, CY + 2, 5, "orange", r=11)

# 主路箭头
my = CY + 80
s.hl(x1 + w1 + 1, x2 - 2, CY + 120, color="blue", sw=2.6)
s.hl(x2 + w2 + 1, x3 - 2, CY + 120, color="blue", sw=2.6)
s.hl(x3 + w3 + 1, x4 - 2, CY + 120, color="blue", sw=2.6)
fin_y = ys4[3] + rows[3][2] / 2
s.hl(x4 + w4 + 1, x5 - 2, fin_y, color="blue", sw=2.6)
mx = (x4 + w4 + x5) / 2
s.text(mx, fin_y - 22, "FIN", L.LIGHT["blue"], 12, "middle", "bold")
s.text(mx, fin_y - 8, "那条路", L.LIGHT["blue"], 12, "middle", "bold")

# ================= 下半 =================
LOW_Y = TOP_Y + TH + 54 + 14
s.panel(20, LOW_Y, 1160, 396, "下半：close 之后连接记录去哪（红：当场断开；蓝：留作孤儿）", strong=True)
BY = LOW_Y + 74          # 两侧卡片和销毁卡片的上沿
# 当场断开
d1x, d1w = 39, 240
d1b = blk(d1x, BY, d1w, "red", [("t", "当场断开"), ("f", "tcp_disconnect"), ("f", "net/ipv4/tcp.c:3400"), ("sp", 6),
                                ("b", "发 RST（3417）"), ("b", "清掉发送队列和重发队列（3436）")], h=130)
s.text(d1x, d1b + 22, "销毁时状态已经是 CLOSE，当场销毁，", L.GREY, 11.5)
s.text(d1x, d1b + 38, "没有孤儿（tcp.c:3327）", L.GREY, 11.5)
# 销毁
dx, dw = 402, 296
dstroy_b = blk(dx, BY, dw, "green", [("t", "销毁"), ("f", "inet_csk_destroy_sock"), ("f", "net/ipv4/inet_connection_sock.c:1259"), ("sp", 6),
                                      ("b", "引用计数 1 变 0，释放"),
                                      ("g", "tcp.c:3354 放掉 1；"), ("g", "inet_connection_sock.c:1278 放掉最后 1")], h=130)
# 孤儿
ox, ow = 910, 250
orph_b = blk(ox, BY, ow, "orange", [("t", "孤儿：没有进程管的"), ("t", "连接记录，留在内核里")], h=200)
iy = BY + 62
for k, (txt, sub, col) in enumerate([("发送队列、重发队列", "还握着没发的数据", "purple"),
                                      ("重发定时器", "", "purple"),
                                      ("状态：FIN_WAIT1 往 CLOSE 走", "", "grey")]):
    hh = 44 if sub else 30
    s.raw(f'<rect x="{ox + 10}" y="{iy}" width="{ow - 20}" height="{hh}" rx="7" fill="url(#g-{col})" stroke="{L.EDGE[col]}" stroke-width="1.1"/>')
    s.text(ox + 20, iy + 19, txt, L.WHITE, 12)
    if sub:
        s.text(ox + 20, iy + 36, sub, L.GREY, 11.5)
        s.slots(ox + ow - 10 - 10 - 5 * 15 + 3, iy + 12, "ppp..", 11, 4)
    iy += hh + 8
# 推它的两样
PY = BY + 200 + 44
s.text(ox, PY - 10, "谁来推它", L.GREY, 12, weight="bold")
mini(ox, PY, 118, 34, "orange", "收包（软中断）", 12)
mini(ox + 132, PY, 118, 34, "purple", "定时器", 12)
s.vl(ox + 59, PY - 1, BY + 200 + 4, color="orange", sw=2.2)
s.vl(ox + 191, PY - 1, BY + 200 + 4, color="purple", sw=2.2)

# 箭头
# 卡片 5 -> 孤儿
s.vl(x5 + w5 / 2 + 0, CY + TH + 1, BY - 2, color="orange", sw=2.6)
# 被改的判断 -> 当场断开（红）
rx0 = RX - 4
gx = x4 - 12
rrow_y = ys4[2] + rows[2][2] / 2
hy = LOW_Y + 48
s.flow(f"M {rx0} {rrow_y} H {gx} V {hy} H {d1x + d1w / 2} V {BY - 2}", color="red", sw=3.2)
s.text(gx - 14, hy - 8, "过了", REDT, 13, "end", "bold")
# 当场断开 -> 销毁
ay = BY + 64
s.hl(d1x + d1w + 1, dx - 2, ay, color="red", sw=2.6)
s.text((d1x + d1w + dx) / 2, ay - 22, "没发出去的", L.LIGHT["red"], 11.5, "middle")
s.text((d1x + d1w + dx) / 2, ay - 8, "数据在这里没了", L.LIGHT["red"], 11.5, "middle")
# 孤儿 -> 销毁
s.hl(ox - 2, dx + dw + 2, ay, color="orange", sw=2.6)
gx0, gx1 = dx + dw, ox
mid = (gx0 + gx1) / 2
for i, ln in enumerate(["收包或者定时器把状态", "推到 CLOSE，tcp_done", "看到 SOCK_DEAD，直接", "销毁（tcp.c:5080）"]):
    s.text(mid, ay - 74 + i * 16, ln, L.LIGHT["orange"], 11.5, "middle")
# 灰色虚线：稍后才发生的提示

# 角落小字
cy_ = LOW_Y + 396 - 14
s.text(39, cy_, "C7·进程不一定在场：卡片 5 往后，没有进程。", L.GREY, 12)
s.text(1160, cy_ - 18, "孤儿有两道限制：tcp_fin_timeout（tcp.c:3303），sysctl_tcp_max_orphans（tcp.c:5339）。", L.GREY, 12, "end")
s.text(1160, cy_, "对应 C8·一台机器上很多程序。", L.GREY, 12, "end")

s.save("05-01-objects-path.svg")
