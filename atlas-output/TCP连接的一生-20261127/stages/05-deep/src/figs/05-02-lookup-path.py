#!/usr/bin/env python3
"""pics/05-02-lookup-path.svg：§6 包进来以后，怎么找到它的连接记录（源码里的那条路）。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "05-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

W, H = 1200, 1184
s = L.Fig(W, H, "§6 包进来以后，怎么找到它的连接记录",
          "上半是包经过的几个函数，下半是表里的格子和链，右边是另外两处同样要算格子号的地方；红色的是这次改的函数")

REDB, REDT, REDH = "#e05050", "#ffb0b0", "#ff6a6a"
PAD = 10
NOSTART = set("，。、；！？）)」』,.;!?")


def wrap2(text, size, maxw):
    """自己的换行：汉字处可断，英文单词不拆，行首不出现中文标点（冒号和点号可以放行首）。"""
    toks, cur = [], ""
    for ch in text:
        if ord(ch) > 255:
            if cur:
                toks.append(cur); cur = ""
            toks.append(ch)
        elif ch == " ":
            if cur:
                toks.append(cur); cur = ""
            toks.append(" ")
        else:
            cur += ch
    if cur:
        toks.append(cur)
    lines, line = [], ""
    for t in toks:
        if t == " " and not line:
            continue
        if line and L.tw(line + t, size) > maxw and t[0] not in NOSTART:
            lines.append(line.rstrip())
            line = "" if t == " " else t
        else:
            line += t
    if line.strip():
        lines.append(line.rstrip())
    return lines


def cn_count(t):
    return sum(1 for ch in t if ord(ch) > 255 and ch not in "，。、：；（）「」")


def lay(w, items):
    """排版：返回 (行列表, 需要的高)。items: t 标题 / b 白话 / f 函数名 / g 灰小字 / r 红字 / sp 留白"""
    inner = w - 2 * PAD
    out, cy = [], 26
    for kind, txt in items:
        if kind == "sp":
            cy += txt
            continue
        size = {"t": 14, "b": 12, "f": 11.5, "g": 11.5, "r": 12}[kind]
        col = {"t": L.WHITE, "b": L.GREY, "f": None, "g": "#8a95a5", "r": REDT}[kind]
        gap = {"t": 21, "b": 18, "f": 16, "g": 16, "r": 18}[kind]
        for ln in wrap2(txt, size, inner):
            if cn_count(ln) > 22:
                print("警告：一行超过 22 个汉字：", ln)
            if L.tw(ln, size) > inner + 0.5:
                print("警告：一行放不下：", ln, round(L.tw(ln, size)), inner)
            out.append((cy, ln, col, size, "bold" if kind == "t" else None))
            cy += gap
    return out, cy + 2


def draw(x, y, w, h, color, rows):
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="11" fill="url(#g-{color})" '
          f'stroke="{L.EDGE[color]}" stroke-width="1.4" filter="url(#sh)"/>')
    for ty, ln, col, size, wt in rows:
        s.text(x + PAD, y + ty, ln, col or L.LIGHT[color], size, weight=wt)


def chip(x, y, w, h, color, text, size=12, tcol=None, bold=True):
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="7" fill="url(#g-{color})" stroke="{L.EDGE[color]}" stroke-width="1.2"/>')
    s.text(x + w / 2, y + h / 2 + 4.2, text, tcol or L.WHITE, size, "middle", "bold" if bold else None)


# ======================================================== 上半：先排版，再画
TY = 84
CY = TY + 50
CWID, GAP = 200, 20
xs = [39 + i * (CWID + GAP) for i in range(4)]
cards = [
    ("orange", [("t", "包进 IP 层"), ("f", "ip_rcv_finish_core"), ("g", "ip_input.c:322"), ("sp", 6),
                ("b", "包头里只有四个数："), ("b", "对方地址、对方端口、"), ("b", "本机地址、本机端口，"), ("b", "没有 fd")]),
    ("orange", [("t", "早期查表，查到就把记录挂在包上"), ("f", "tcp_v4_early_demux"), ("g", "tcp_ipv4.c:1935"),
                ("g", "查表在 1954，挂记录在 1958"), ("sp", 6),
                ("b", "两处最后都落到同一个函数")]),
    ("orange", [("t", "收包函数再查一次"), ("f", "tcp_v4_rcv"), ("g", "tcp_ipv4.c:2147"), ("f", "__inet_lookup_skb"),
                ("g", "inet_hashtables.h:486"), ("sp", 4),
                ("b", "包上有记录就直接用"), ("g", "第 497 行"), ("b", "包上没有才去查"), ("g", "第 504 行"), ("b", "两处最后都落到同一个函数")]),
    ("orange", [("t", "到表里找"), ("f", "__inet_lookup_established"), ("g", "inet_hashtables.c:527"), ("sp", 6),
                ("b", "取表、算哈希值、与上 ehash_mask 得格子号、沿那一格的链往后比"),
                ("g", "inet_hashtables.c:540-559")]),
]
laid = [lay(CWID, it) for _, it in cards]
CH = max(h for _, h in laid)
RH = 200
RY = CY + CH + 44
TB = RY + RH + 22

s.panel(20, TY, 1160, TB - TY, None, strong=True)
s.text(36, TY + 24, "软中断（包到的时候，在服务端一侧收包）", L.DIM, 12.5, weight="bold")

for i, ((color, _), (rows, _h)) in enumerate(zip(cards, laid)):
    draw(xs[i], CY, CWID, CH, color, rows)
    s.badge(xs[i] + 6, CY + 2, i + 1, color, r=11)
for i in range(3):
    s.hl(xs[i] + CWID + 1, xs[i + 1] - 2, CY + CH / 2, color="orange", sw=2.6)
# 卡片 2 到卡片 4：绕过卡片 3，从上面走
ay = CY - 16
s.flow(f"M {xs[1] + CWID / 2} {CY - 1} V {ay} H {xs[3] + 150} V {CY - 3}", color="orange", sw=2.2, dash="7,5")

# ---- 红色卡片 ----
RW0 = 186
RX0 = xs[3] + 40
s.raw(f'<rect x="{RX0 - 4}" y="{RY - 4}" width="{RW0 + 8}" height="{RH + 8}" rx="13" fill="{REDB}" fill-opacity="0.2"/>')
s.raw(f'<rect x="{RX0}" y="{RY}" width="{RW0}" height="{RH}" rx="9" fill="#5f1e1e" stroke="{REDB}" stroke-width="3" filter="url(#sh)"/>')
s.text(RX0 + 10, RY + 26, "算格子号", L.WHITE, 14, weight="bold")
s.text(RX0 + 10, RY + 44, "inet_ehashfn", "#ff9a9a", 11.5)
s.text(RX0 + 10, RY + 60, "inet_hashtables.c:33", "#c98a8a", 11.5)
s.tag(RX0 + RW0 - 6, RY, "这次改的", "del")
s.text(RX0 + 10, RY + 84, "判断：连接不在初始", "#ffffff", 12, weight="bold")
s.text(RX0 + 10, RY + 101, "命名空间里吗？", "#ffffff", 12, weight="bold")
TX = RX0 + 16
c1y, c2y = RY + 124, RY + 160
s.raw(f'<line x1="{TX}" y1="{RY + 108}" x2="{TX}" y2="{c2y + 14}" stroke="{REDB}" stroke-width="2.2"/>')
s.flow(f"M {TX} {c1y + 14} H {TX + 38}", color="red", sw=2.4)
s.flow(f"M {TX} {c2y + 14} H {TX + 38}", color="d", sw=2.0)
s.text(TX + 4, c1y + 8, "过了", REDT, 11.5, weight="bold")
s.text(TX + 4, c2y + 8, "没过", L.GREY, 11.5, weight="bold")
chip(TX + 40, c1y, RW0 - 16 - 40 - 8, 28, "red", "只返回本机端口", 12, "#ffffff")
chip(TX + 40, c2y, RW0 - 16 - 40 - 8, 28, "grey", "照旧，不改", 12, L.GREY)

# 红色卡片 -> 卡片 4：哈希值
hx = RX0 + 40
s.vl(hx, RY - 5, CY + CH + 2, color="red", sw=2.6)
s.text(hx + 9, (RY + CY + CH) / 2 + 4, "哈希值", REDT, 12, weight="bold")

# ---- 红卡片左边：改前改后 ----
LX, LW = 39, 676
s.raw(f'<rect x="{LX}" y="{RY}" width="{LW}" height="{RH}" rx="11" fill="#0a0c10" fill-opacity="0.35" stroke="#ffffff" stroke-opacity="0.14"/>')
s.text(LX + 14, RY + 24, "算格子号的办法，改前改后", L.WHITE, 13, weight="bold")
s.text(LX + 14, RY + 54, "原来（没改的内核）", L.GREY, 12.5, weight="bold")
chip(LX + 14, RY + 64, 96, 34, "orange", "本机端口", 12.5)
s.text(LX + 120, RY + 86, "加上", L.GREY, 12)
s.raw(f'<rect x="{LX + 160}" y="{RY + 62}" width="{LW - 160 - 16}" height="60" rx="7" fill="url(#g-purple)" stroke="{L.EDGE["purple"]}" stroke-width="1.2"/>')
s.text(LX + 172, RY + 82, "__inet_ehashfn 混出的值", L.WHITE, 12.5, weight="bold")
s.text(LX + 172, RY + 100, "混进对方地址、对方端口、本机地址三个数，", L.GREY, 12)
s.text(LX + 172, RY + 117, "再混进开机随机数和命名空间自己的随机数", L.GREY, 12)
s.text(LX + 14, RY + 150, "改过以后（不在初始命名空间的连接）", REDT, 12.5, weight="bold")
chip(LX + 14, RY + 160, 96, 34, "red", "本机端口", 12.5, "#ffffff")
s.text(LX + 126, RY + 182, "只剩这一项：连到同一个端口的连接，哈希值都一样", REDH, 12.5, weight="bold")

# ---- 右列：别处也要用 ----
GX, GW = 954, 212
s.text(GX, TY + 24, "别处也要用同一个函数", L.DIM, 12.5, weight="bold")
ra = lay(GW, [("t", "a 插入记录"), ("g", "服务端收到 SYN"), ("f", "reqsk_queue_hash_req"), ("g", "inet_connection_sock.c:1148"),
              ("f", "inet_ehash_insert"), ("g", "inet_hashtables.c:705"), ("sp", 4),
              ("b", "经 sk_ehashfn（第 56 行）算出哈希值，存进 skc_hash，插在链头（第 734 行）")])
draw(GX, CY, GW, ra[1], "orange", ra[0])
s.badge(GX + 6, CY + 2, "a", "orange", r=11)
rb = lay(GW, [("t", "b 客户端挑端口"), ("g", "inet_hashtables.c:1242"), ("sp", 4),
              ("b", "先算端口为 0 时的哈希值 hash_port0，再给每个候选端口加上端口号"),
              ("r", "这个等式要成立，所以改成返回本机端口，不能返回固定的数")])
BY = CY + ra[1] + 22
draw(GX, BY, GW, rb[1], "blue", rb[0])
s.badge(GX + 6, BY + 2, "b", "blue", r=11)
ya, yb = RY + 70, RY + 150
s.flow(f"M {GX} {CY + ra[1] - 30} H {GX - 14} V {ya} H {RX0 + RW0 + 4}", color="orange", sw=2.4)
s.flow(f"M {GX} {BY + rb[1] - 30} H {GX - 14} V {yb} H {RX0 + RW0 + 4}", color="blue", sw=2.4)

# ---- 卡片 4 -> 表 ----
gx = xs[3] + 18
GAPY = TB + 22
ARRX = 100
s.flow(f"M {gx} {CY + CH + 1} V {GAPY} H {ARRX} V {TB + 40 + 98}", color="purple", sw=2.8)
s.text(ARRX + 14, GAPY - 7, "格子号 = 哈希值 与上 ehash_mask，到表里的那一格", L.LIGHT["purple"], 12, weight="bold")

# ======================================================== 下半
LP = TB + 40
LH = 526
s.panel(20, LP, 1160, LH, None, strong=True)
s.text(140, LP + 24, "连接记录（内存里的结构）：表里的格子和链", L.DIM, 12.5, weight="bold")

AX, AW = 70, 84
CELLH, CELLG = 54, 8
BW, BH, BSTEP = 112, 50, 134
CX0 = AX + AW + 10


def cell(y, label, red=False, h=CELLH):
    col = "red" if red else "purple"
    s.raw(f'<rect x="{AX}" y="{y}" width="{AW}" height="{h}" rx="6" fill="url(#g-{col})" stroke="{L.EDGE[col]}" stroke-width="{2.6 if red else 1.2}"/>')
    s.text(AX - 8, y + h / 2 + 4.5, label, REDT if red else L.GREY, 12, "end", "bold" if red else None)


def rec(x, y, hot=False):
    col = "red" if hot else "purple"
    s.raw(f'<rect x="{x}" y="{y}" width="{BW}" height="{BH}" rx="6" fill="url(#g-{col})" stroke="{L.EDGE[col]}" stroke-width="1.2"/>')
    s.text(x + 8, y + 15, "skc_hash", L.GREY, 11.5)
    if hot:
        s.text(x + 8 + L.tw("skc_hash ", 11.5), y + 15, "9000", REDH, 12, weight="bold")
    s.text(x + 8, y + 30, "skc_addrpair", L.GREY, 11.5)
    s.text(x + 8, y + 45, "skc_portpair", L.GREY, 11.5)


def link(x1, x2, y, color="purple"):
    s.hl(x1, x2, y, color=color, sw=1.8)


def tail(x, y):
    s.raw(f'<circle cx="{x}" cy="{y}" r="5" fill="{L.EDGE["green"]}"/>')


s.text(CX0 + 6, LP + 62, "表（ehash）", L.WHITE, 13, weight="bold")
s.text(CX0 + 6 + 96, LP + 62, "实验机上 32768 格", L.GREY, 12)
RA = LP + 72
s.pill(CX0 + 6, RA, "没改的内核", "blue", size=12)
CA = RA + 36
for i, lab in enumerate(["0", "1"]):
    cell(CA + i * (CELLH + CELLG), lab)
for i, n in enumerate([3, 2]):
    y = CA + i * (CELLH + CELLG) + 2
    link(AX + AW, CX0 + 6, y + BH / 2)
    for j in range(n):
        bx = CX0 + 6 + j * BSTEP
        rec(bx, y)
        if j < n - 1:
            link(bx + BW, bx + BSTEP - 1, y + BH / 2)
    ex = CX0 + 6 + (n - 1) * BSTEP + BW + 26
    link(CX0 + 6 + (n - 1) * BSTEP + BW, ex - 6, y + BH / 2)
    tail(ex, y + BH / 2)
nx = CX0 + 6 + 3 * BSTEP + 14
s.text(nx, CA + 16, "抽到的格子，链长 1 到 6", L.WHITE, 13.5, weight="bold")
for i, ln in enumerate(["chain.bt 在各档抽到的格子，", "服务端、客户端两侧都算；", "连接散在各格，每格只有几条，", "哈希值各不相同"]):
    s.text(nx, CA + 38 + i * 17, ln, L.GREY, 12)
dots_y = CA + 2 * (CELLH + CELLG)
cell(dots_y, "⋮", h=24)
# ---- 行 B ----
RB = dots_y + 24 + 18
s.pill(CX0 + 6, RB, "改过的内核", "red", size=12)
CB = RB + 36
cell(CB, "9000", red=True)
yb0 = CB + 2
link(AX + AW, CX0 + 6, yb0 + BH / 2, "red")
pos = [CX0 + 6 + k * BSTEP for k in range(3)]
for bx in pos:
    rec(bx, yb0, hot=True)
    link(bx + BW, bx + BSTEP - 1, yb0 + BH / 2, "red")
dx0 = pos[-1] + BSTEP
s.text(dx0 + 6, yb0 + BH / 2 + 7, "· · ·", REDT, 20, weight="bold")
link(dx0 + 50, dx0 + 68, yb0 + BH / 2, "red")
ox = dx0 + 68
rec(ox, yb0, hot=True)
link(ox + BW, ox + BW + 22, yb0 + BH / 2, "red")
tx_ = ox + BW + 28
tail(tx_, yb0 + BH / 2)
s.text(tx_ + 12, yb0 + 12, "链尾标记：", L.LIGHT["green"], 11.5)
s.text(tx_ + 12, yb0 + 28, "本格的格子号", L.LIGHT["green"], 11.5)
s.text(tx_ + 12, yb0 + 44, "tcp.c:5312", L.LIGHT["green"], 11.5)
s.text(pos[0], yb0 + BH + 18, "new：最后建的，排第 1", "#ffffff", 12, weight="bold")
s.text(ox, yb0 + BH + 18, "old：最先建的，排在最后", "#ffffff", 12, weight="bold")
ny = yb0 + BH + 52
s.text(pos[0], ny, "链长 = 连接数", REDT, 15, weight="bold")
for i, ln in enumerate(["5000 条时 5000；20000 条时 20000 或 20002；", "最后一档 37074、38455、36654"]):
    s.text(pos[0], ny + 22 + i * 17, ln, L.GREY, 12)
s.text(pos[0] + 360, ny, "哈希值全相等", REDH, 15, weight="bold")
for i, ln in enumerate(["预筛一条也筛不掉，每一条都要走 inet_match；", "chain.bt 抽到的服务端一侧只有这一格"]):
    s.text(pos[0] + 360, ny + 22 + i * 17, ln, L.GREY, 12)
fy = ny + 22 + 17 + 30
s.text(CX0 + 6, fy, "沿链走到链尾，要核对尾巴上的标记是不是自己这一格的格子号（inet_hashtables.c:565）。", L.LIGHT["green"], 11.5)

# ---- 握手第三个包 ----
HX, HW = 940, 226
hr = lay(HW, [("t", "握手第三个包的路"), ("f", "tcp_v4_syn_recv_sock"), ("g", "tcp_ipv4.c:1789"), ("sp", 4),
              ("b", "带着旧记录插入，新记录原位替换旧记录（inet_hashtables.c:723），不沿链走")])
HY = RB
s.text(HX, HY - 8, "握手第三个包", L.DIM, 12.5, weight="bold")
draw(HX, HY, HW, hr[1] + 4, "green", hr[0])
s.text(HX, LP + LH - 40, "对应 C8·一台机器上很多程序：", L.GREY, 12)
s.text(HX, LP + LH - 22, "包里只有四个数，要凭它们找到记录", L.GREY, 12)
s.text(39, LP + LH - 12, "文件名前省略了目录：.c 在 net/ipv4/，.h 在 include/net/", L.DIM, 11.5)

s.save("05-02-lookup-path.svg")
print("TB", TB, "LP+LH", LP + LH, "fy", fy)
