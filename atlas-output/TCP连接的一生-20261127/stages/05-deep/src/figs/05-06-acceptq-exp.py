#!/usr/bin/env python3
"""pics/05-06-acceptq-exp.svg：§10 实验，不 accept 的 server 能收下多少连接（没改的内核对改过的内核）。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "05-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

W = 1200
# 高度在下面算完以后再定，先用占位，画完回填
H = 1040
s = L.Fig(W, H, "§10 实验：不 accept 的 server 能收下多少连接",
          "上面是搭法，下面三条是三个步骤；每条上行是没改的内核 7.0.0-lab00，下行是改过的内核 7.0.0-lab06；数都是 第一遍 / 第二遍")

REDB, REDT = "#e05050", "#ff8888"
BLUE, BLUET = L.EDGE["blue"], L.LIGHT["blue"]
GRN, GRNT = L.EDGE["green"], L.LIGHT["green"]
ORT, ORB = L.LIGHT["orange"], L.EDGE["orange"]
GREY, WHITE = L.GREY, L.WHITE


def kv(x, y, label, val, unit="", vcol=WHITE, vsize=16, lsize=12, lcol=GREY):
    """小字名称 + 大字数 + 小字单位；返回右端 x。"""
    if label:
        s.text(x, y, label, lcol, lsize)
        x += L.tw(label, lsize) + 7
    s.text(x, y, val, vcol, vsize, weight="bold")
    x += L.tw(val, vsize) + 3
    if unit:
        s.text(x, y, unit, lcol, lsize)
        x += L.tw(unit, lsize)
    return x


# ============================ 上半：搭法 ============================
TOP, TOPH = 80, 160
s.panel(20, TOP, 1160, TOPH, "搭法：三个网络命名空间，两段虚拟网线", strong=True)
BY, BH = TOP + 34, 118
CX, CW = 34, 316
RX, RW = 474, 252
SX, SW = 850, 316


def frame(x, w, name, addr):
    s.raw(f'<rect x="{x}" y="{BY}" width="{w}" height="{BH}" rx="12" fill="#ffffff" fill-opacity="0.035" stroke="#ffffff" stroke-opacity="0.2" stroke-width="1.2"/>')
    s.text(x + 14, BY + 20, name, GREY, 13, weight="bold")
    s.text(x + w - 14, BY + 20, addr, GREY, 12, "end")


frame(CX, CW, "client", "10.0.1.2")
frame(RX, RW, "router", "")
frame(SX, SW, "server", "10.0.2.2，端口 9000")


def prog(x, name, lines):
    s.raw(f'<rect x="{x + 12}" y="{BY + 32}" width="{CW - 24}" height="{BH - 44}" rx="10" fill="url(#g-blue)" stroke="{BLUE}" stroke-width="1.3"/>')
    s.text(x + 24, BY + 55, name, WHITE, 14, weight="bold")
    for i, ln in enumerate(lines):
        s.text(x + 24, BY + 75 + i * 17, ln, GREY, 12)


prog(CX, "acq_conn", ["非阻塞 connect，共 20000 条，", "建成的不关"])
prog(SX, "acq_listen", ["listen(fd, 8)，之后不 accept；", "收到信号才一次取空"])
rx = RX + RW / 2
s.text(rx, BY + 42, "两个出口各加 5 毫秒延迟", GREY, 12.5, "middle")
s.text(rx, BY + 64, "来回约 10 毫秒", WHITE, 16, "middle", "bold")
s.text(rx, BY + 85, "没加丢包，没限速", GREY, 12, "middle")
s.text(rx, BY + 106, "tc -s qdisc：limit 1000 delay 5ms", L.DIM, 11.5, "middle")

# 两段网线：三根箭头，SYN 去，SYN-ACK 回，ACK 去
for gx0, gx1 in ((CX + CW, RX), (RX + RW, SX)):
    s.raw(f'<rect x="{gx0 + 4}" y="{BY + 22}" width="{gx1 - gx0 - 8}" height="{BH - 34}" rx="9" fill="#ffffff" fill-opacity="0.05" stroke="#8a95a5" stroke-opacity="0.45" stroke-width="1.5"/>')
    a, b = gx0 + 16, gx1 - 16
    mid = (gx0 + gx1) / 2
    s.hl(a, b, BY + 50, color="orange", sw=2.4)
    s.text(mid, BY + 44, "SYN", ORT, 11.5, "middle", "bold")
    s.hl(b, a, BY + 76, color="orange", sw=2.4)
    s.text(mid, BY + 70, "SYN-ACK", ORT, 11.5, "middle", "bold")
    s.hl(a, b, BY + 102, color="orange", sw=2.4)
    s.text(mid, BY + 96, "ACK", ORT, 11.5, "middle", "bold")

# ============================ 下半：三个步骤 ============================
BASE_X, BAR_X, BAR_W = 38, 268, 200
QX, CNX, ELX = 478, 688, 950


def barlen(n):
    return {20000: 200, 19120: 191, 18693: 187, 942: 36, 833: 32, 9: 6}[n]


def bar(ry, base, n):
    y = ry + 8
    col = BLUE if base else GRN
    s.raw(f'<rect x="{BAR_X}" y="{y}" width="{BAR_W}" height="24" rx="5" fill="#ffffff" fill-opacity="0.05" stroke="#ffffff" stroke-opacity="0.2" stroke-width="1"/>')
    for k in range(1, 10):
        s.raw(f'<line x1="{BAR_X + k * 20}" y1="{y + 3}" x2="{BAR_X + k * 20}" y2="{y + 21}" stroke="#ffffff" stroke-opacity="0.07"/>')
    s.raw(f'<rect x="{BAR_X}" y="{y}" width="{barlen(n)}" height="24" rx="5" fill="{col}" fill-opacity="0.85" stroke="{col}" stroke-width="1.2"/>')


def row(ry, base, d):
    """一行：左边内核名，横条画等 accept 队列，右边 client 连上、用时，下面是计数。"""
    ecol = "blue" if base else "green"
    s.pill(BASE_X, ry + 8, "没改的 7.0.0-lab00" if base else "改过的 7.0.0-lab06", ecol, w=206)
    bar(ry, base, d["bar"])
    good = BLUET if base else GRNT
    kv(QX, ry + 27, "队列", d["q"], "条", good, 18)
    kv(CNX, ry + 27, "client 连上", d["conn"], "条", good, 18)
    if "el" in d:
        kv(ELX, ry + 27, "用时", d["el"], "秒", REDT if base else GRNT, 16)
        if d.get("stop"):
            s.text(ELX, ry + 56, "到时间停，没发完", REDT, 11.5)
    y2 = ry + 56
    for cx_, (lab, val, bad) in zip((268, 600), d["c2"]):
        kv(cx_, y2, lab, val, "", REDT if bad else GRNT, 16)
    y3 = ry + 78
    for lab, val, unit in d.get("c3", []):
        kv(268, y3, lab, val, unit, WHITE, 15)


def band(y, name, params, rows):
    """rows: [(行高, 底行数据), (行高, 改过行数据)]。返回底边 y。"""
    h = 28 + sum(r[0] for r in rows) + 10
    s.raw(f'<rect x="20" y="{y}" width="1160" height="{h}" rx="14" fill="#ffffff" fill-opacity="0.028"/>')
    s.text(38, y + 21, name, WHITE, 15, weight="bold")
    s.text(38 + L.tw(name, 15) + 16, y + 21, params, GREY, 12.5)
    ry = y + 28
    for i, (rh, d) in enumerate(rows):
        row(ry, i == 0, d)
        if i == 0:
            s.raw(f'<line x1="38" y1="{ry + rh - 2}" x2="1162" y2="{ry + rh - 2}" stroke="#ffffff" stroke-opacity="0.10"/>')
        ry += rh
    return y + h


y = TOP + TOPH + 10

# ---- paced ----
y = band(y, "paced", "syncookie 关；每 25 毫秒发 8 个 connect；最多等 100 秒", [
    (92, dict(bar=9, q="9 / 9", conn="16 / 16", el="100.023 / 100.093", stop=True,
              c2=[("ListenOverflows", "210889 / 210881", True), ("client 重发 SYN", "190872 / 190864", True)],
              c3=[("slab 里 TCP 对象增加数（client、server 合计）", "19848 / 19836", "")])),
    (92, dict(bar=20000, q="20000 / 20000", conn="20000 / 20000", el="62.490 / 62.497",
              c2=[("ListenOverflows", "0 / 0", False), ("client 重发 SYN", "0 / 0", False)],
              c3=[("slab 里 TCP 对象增加数（client、server 合计）", "39840 / 39852", "")])),
])
# 红色小标注（没改的 paced 行）
PY0 = 80 + 160 + 10 + 28
s.raw(f'<rect x="760" y="{PY0 + 66}" width="260" height="22" rx="11" fill="{REDB}" fill-opacity="0.18" stroke="{REDB}" stroke-width="1.2"/>')
s.text(890, PY0 + 82, "19984 条 client 还在重发 SYN", REDT, 12, "middle", "bold")
y += 8

# ---- burst-cookie ----
y = band(y, "burst-cookie", "syncookie 开；每轮 500 个不等；最多等 30 秒", [
    (92, dict(bar=9, q="9 / 9", conn="993 / 1952", el="30.081 / 30.098", stop=True,
              c2=[("ListenOverflows", "123690 / 110763", True)],
              c3=[("SyncookiesSent / Recv", "984 / 984，1943 / 1026", "")])),
    (136, dict(bar=19120, q="19120 / 18693", conn="20000 / 20000", el="2.714 / 1.909",
               c2=[("ListenOverflows", "0 / 0", False)],
               c3=[("SyncookiesSent / Recv", "18587 / 17702，18817 / 17510", "")])),
])
CY0 = y - 10 - 136
ax, aw, ay, ah = 872, 298, CY0 + 38, 90
s.raw(f'<rect x="{ax}" y="{ay}" width="{aw}" height="{ah}" rx="10" fill="{ORB}" fill-opacity="0.14" stroke="{ORB}" stroke-width="1.4" stroke-dasharray="6,4"/>')
s.text(ax + 12, ay + 20, "client 以为连上、server 没有记录的", ORT, 12.5, weight="bold")
s.text(ax + 12, ay + 41, "少 880 / 1307 条", ORT, 16, weight="bold")
s.text(ax + 12, ay + 60, "推断是最后的 ACK 在延迟队列里被丢，", GREY, 11.5)
s.text(ax + 12, ay + 77, "没有抓包证实（tc dropped 2585 / 2628）", GREY, 11.5)
y += 8

# ---- burst-nocookie ----
y = band(y, "burst-nocookie", "syncookie 关；每轮 500 个不等；最多等 30 秒", [
    (68, dict(bar=9, q="9 / 9", conn="13 / 9",
              c2=[("TCPReqQFullDrop", "1670 / 601", True), ("ListenOverflows", "118703 / 104653", True)])),
    (98, dict(bar=942, q="942 / 833", conn="942 / 833",
              c2=[("TCPReqQFullDrop", "114084 / 109934", True), ("ListenOverflows", "0 / 0", False)])),
])
NY0 = y - 10 - 98
s.raw(f'<rect x="266" y="{NY0 + 64}" width="352" height="24" rx="12" fill="#ffffff" fill-opacity="0.06" stroke="#c4cedc" stroke-opacity="0.6" stroke-width="1.2" stroke-dasharray="6,4"/>')
s.text(442, NY0 + 80, "握到一半的队列还在限制：只去掉了等 accept 的上限", WHITE, 12, "middle")

# ---- 最下面 ----
y += 24
s.text(40, y, "没改的内核：等 accept 的队列停在 9，paced 里 client 只连上 16 条。", WHITE, 13.5)
s.text(40, y + 22, "改过的内核：paced 的 20000 条全进了队列。", WHITE, 13.5)
s.text(1160, y - 2, "横条长度不按比例：20000 画满，9 画成很短的一截。", GREY, 11.5, "end")
s.text(1160, y + 15, "burst 两条的数两遍相差一成到几倍，只看量级；", GREY, 11.5, "end")
s.text(1160, y + 32, "paced 的 9、16、20000 两遍相同。", GREY, 11.5, "end")
y += 12

s.o[s.o.index(next(l for l in s.o if l.startswith('<svg')))] = s.o[1 if False else 0].replace('0 0 1200 1040', f'0 0 1200 {int(y + 40)}')
s.o[3] = s.o[3]
H = int(y + 40)
s.h = H
s.o = [l.replace('<rect width="1200" height="1040"', f'<rect width="1200" height="{H}"') for l in s.o]
s.save("05-06-acceptq-exp.svg")
