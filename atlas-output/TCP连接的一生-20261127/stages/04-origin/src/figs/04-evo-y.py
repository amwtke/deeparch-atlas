#!/usr/bin/env python3
"""§4 这三十年是谁在写：1992 到 2026 年的版本号和人。写出 pics/04-evo-y.svg。
内容取自 src/parts/04-y.md(§4.1 到 §4.6)和 04-y.extra.md 的"图的规格"。用法：python3 figs/04-evo-y.py
"""
import importlib.util
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "04-figlib.py")
L = importlib.util.module_from_spec(_sp)
_sp.loader.exec_module(L)
LIGHT, EDGE, GREY, DIM, WHITE, C, tw = L.LIGHT, L.EDGE, L.GREY, L.DIM, L.WHITE, L.C, L.tw

W = 1200
X0, X1, Y0, Y1 = 40, 1160, 1992.0, 2027.0
PX = (X1 - X0) / (Y1 - Y0)
HALO = "#0a0c10"


def yr(y, m=1, d=1):
    t = date(y, m, d)
    return y + (t - date(y, 1, 1)).days / (366 if y % 4 == 0 else 365)


def X(y, m=1, d=1):
    return X0 + (yr(y, m, d) - Y0) * PX


# ---------------- 数据(全部取自正文 §4.6 的表和 §4.1 到 §4.5) ----------------
VERS = [  # §4.6 表里的版本和发布日期；按放置的优先顺序排
    ("0.98", 1992, 9, 29), ("0.99.10", 1993, 6, 7), ("1.0", 1994, 3, 14), ("1.2.0", 1995, 3, 7),
    ("2.0.0", 1996, 6, 9), ("2.2.0", 1999, 1, 25), ("2.3.43", 2000, 2, 10), ("2.6.0", 2003, 12, 17),
    ("2.6.13", 2005, 8, 28), ("2.6.34", 2010, 5, 16), ("2.6.37", 2011, 1, 4), ("3.3", 2012, 3, 18),
    ("3.6", 2012, 9, 30), ("4.14", 2017, 11, 12), ("6.7", 2024, 1, 7), ("7.0", 2026, 4, 12),
    ("1.3.62", 1996, 2, 11), ("1.3.42", 1995, 11, 16), ("2.1.8", 1996, 11, 9), ("2.1.28", 1997, 3, 3),
    ("2.1.30", 1997, 3, 26), ("2.1.44", 1997, 7, 7), ("2.6.35", 2010, 8, 1), ("2.6.38", 2011, 3, 14),
    ("3.4", 2012, 5, 20),
]

s = L.Fig(W, 846, "§4 这三十年是谁在写：1992 到 2026 年的版本号和人",
          "横轴是年份，每两年一条淡竖线。最上面是内核版本(按发布日期)，下面是每个人的横条，蓝色是写代码，橙色是主要负责合入")
k = s.o.index('  </defs>')
_gid = [0]


def grad(color, stops, kind="fill"):
    _gid[0] += 1
    gid = f"gy{_gid[0]}"
    st = "".join(f'<stop offset="{o:.3f}" stop-color="{color}" stop-opacity="{a:.2f}"/>' for o, a in stops)
    s.o.insert(k + _gid[0] - 1, f'    <linearGradient id="{gid}" x1="0" y1="0" x2="1" y2="0">{st}</linearGradient>')
    return gid


def txt(x, y, t, fill=WHITE, size=12, anchor="start", weight=None):
    wt = f' font-weight="{weight}"' if weight else ""
    from html import escape
    s.raw(f'<text x="{x:g}" y="{y:g}" fill="{fill}" font-size="{size}" text-anchor="{anchor}"{wt} '
          f'stroke="{HALO}" stroke-width="3.5" stroke-linejoin="round" paint-order="stroke" xml:space="preserve">{escape(t)}</text>')


def tb(t, size=12):  # 粗体估宽
    return tw(t, size) * 1.06


# ---------------- 竖直布局 ----------------
YR_LBL = 96
AX = 160            # 版本轴线 y
LAYER = {"A1": 134, "B1": 166, "A2": 112, "B2": 188}   # 药丸顶部 y
PH = 20
RIB_Y = 218
ROW0 = 300
RH = 32
NROWS = 15
ROWS_END = ROW0 + NROWS * RH

# ---------------- 年份网格 ----------------
for y in range(1992, 2027, 2):
    x = X(y)
    s.raw(f'<line x1="{x:.1f}" y1="{YR_LBL + 6}" x2="{x:.1f}" y2="{ROWS_END}" stroke="#ffffff" stroke-opacity="0.06" stroke-width="1"/>')
    if y % 4 == 0:
        s.text(x, YR_LBL, str(y), GREY, 12.5, "middle")

# ---------------- 版本刻度 ----------------
s.raw(f'<line x1="{X0}" y1="{AX}" x2="{X1}" y2="{AX}" stroke="#c4cedc" stroke-opacity="0.55" stroke-width="1.4"/>')
placed = []   # (layer, x, w, name)
dropped = []
for name, yy, mm, dd in VERS:
    x = X(yy, mm, dd)
    w = tb(name, 11.5) + 12
    ok_layer = None
    for ly in ("A1", "B1", "A2", "B2"):
        top = LAYER[ly]
        up = ly.startswith("A")
        good = True
        for (pl, px, pw, pn) in placed:
            if pl == ly and abs(px - x) < (pw + w) / 2 + 4:
                good = False
            # 新药丸的引线穿过已放的药丸
            if pl[0] == ly[0] and pl != ly:
                outer_new = ly[1] == "2"
                if outer_new and abs(px - x) < pw / 2 + 3:
                    good = False
                if (not outer_new) and abs(px - x) < (w / 2 + 3) and pl[1] == "2":
                    pass
            # 已放的外层药丸的引线穿过新药丸
            if pl[0] == ly[0] and pl[1] == "2" and ly[1] == "1" and abs(px - x) < w / 2 + 3:
                good = False
        if good:
            ok_layer = ly
            break
    if not ok_layer:
        dropped.append(name)
        continue
    placed.append((ok_layer, x, w, name))
for ly, x, w, name in placed:
    top = LAYER[ly]
    up = ly.startswith("A")
    ytip = top + PH if up else top
    s.raw(f'<line x1="{x:.1f}" y1="{ytip}" x2="{x:.1f}" y2="{AX}" stroke="#c4cedc" stroke-opacity="0.6" stroke-width="1"/>')
    s.raw(f'<circle cx="{x:.1f}" cy="{AX}" r="2.8" fill="#c4cedc"/>')
for ly, x, w, name in placed:
    top = LAYER[ly]
    s.raw(f'<rect x="{x - w / 2:.1f}" y="{top}" width="{w:.1f}" height="{PH}" rx="10" fill="{HALO}"/>')
    s.raw(f'<rect x="{x - w / 2:.1f}" y="{top}" width="{w:.1f}" height="{PH}" rx="10" fill="#c4cedc" fill-opacity="0.14" '
          f'stroke="#c4cedc" stroke-opacity="0.75" stroke-width="1"/>')
    s.text(x, top + 14.5, name, "#e0e6f0", 11.5, "middle")
print("没放下的版本：", dropped)
s.text(X(2023, 1, 1), AX - 8, "版本号 · 按发布日期", DIM, 11.5, "end")

# ---------------- 启动时打印的名字 ----------------
segs = [  # (起, 止, 填充透明度)
    ((1992, 9, 29), (1993, 6, 7)),
    ((1993, 6, 7), (1994, 3, 14)),
    ((1994, 3, 14), (1995, 3, 7)),
    ((1995, 3, 7), (1996, 6, 9)),
    ((1996, 6, 9), (1999, 1, 25)),
]
pc = C["purple"]
for i, (a, b) in enumerate(segs):
    xa, xb = X(*a), X(*b)
    fid = grad("#6a3aa8", [(0, 0.55 if i % 2 == 0 else 0.35), (1, 0.55 if i % 2 == 0 else 0.35)])
    if i == 2:   # 1.0 到 1.2.0：中间 1.1.56 的日期没查，两段颜色渐变
        fid = grad("#6a3aa8", [(0, 0.55), (1, 0.35)])
    s.raw(f'<rect x="{xa:.1f}" y="{RIB_Y}" width="{xb - xa:.1f}" height="16" rx="3" fill="url(#{fid})" stroke="{EDGE["purple"]}" stroke-width="1"/>')
xa = X(1999, 1, 25)
fid = grad("#6a3aa8", [(0, 0.55), (0.18, 0.55), (1, 0)])
s.raw(f'<rect x="{xa:.1f}" y="{RIB_Y}" width="{X(2008) - xa:.1f}" height="16" rx="3" fill="url(#{fid})" stroke="none"/>')
s.raw(f'<line x1="{xa:.1f}" y1="{RIB_Y}" x2="{X(2005):.1f}" y2="{RIB_Y}" stroke="{EDGE["purple"]}" stroke-width="1"/>')
s.raw(f'<line x1="{xa:.1f}" y1="{RIB_Y + 16}" x2="{X(2005):.1f}" y2="{RIB_Y + 16}" stroke="{EDGE["purple"]}" stroke-width="1"/>')
PUR = LIGHT["purple"]
txt(X(1996, 6, 9) + 5, RIB_Y + 12, "NET3.034", PUR, 11.5)
txt(xa + 5, RIB_Y + 12, "NET4(2.2.0pre5 起，正文没写到哪一版)", PUR, 11.5)
# 窄段的名字：写在下面两行，用短引线
LR1, LR2 = RIB_Y + 32, RIB_Y + 47
def lead(x, yb):
    s.raw(f'<line x1="{x:.1f}" y1="{RIB_Y + 16}" x2="{x:.1f}" y2="{yb - 11}" stroke="{EDGE["purple"]}" stroke-width="1" stroke-opacity="0.8"/>')
x1_ = X(1992, 9, 29); lead(x1_, LR1); txt(x1_ + 3, LR1, "net-1", PUR, 11.5, "end")
x2_ = X(1993, 6, 7); lead(x2_ + 6, LR2); txt(x2_ + 3, LR2, "net-2", PUR, 11.5, "end")
x3_ = X(1994, 3, 14); lead(x3_ + 6, LR2); txt(x3_ + 10, LR2, "Net2Debugged [1.30](1.0 打印) 到 NET3.017(1.1.56 起，日期没查)", PUR, 11.5)
x4_ = X(1995, 3, 7); lead(x4_ + 6, LR1); txt(x4_ + 10, LR1, "NET3.019(1.2.0 打印)", PUR, 11.5)
s.text(X1 - 4, RIB_Y + 12, "启动时打印的名字", DIM, 11.5, "end")

# ---------------- 人的横条 ----------------
BLUE = ("#3a78c0", "#4080c0")
ORG = ("#b8702c", "#c08040")


def rowy(i):
    return ROW0 + i * RH


def bar(i, xa, xb, col, solid_to=None, fuzzy_left=0, fade_len=None):
    """xa 起，xb 止；solid_to 之后渐淡到 xb；fuzzy_left>0 表示起点左端渐淡的宽度(px)。"""
    y = rowy(i) + 7
    wd = xb - xa
    st = []
    if fuzzy_left:
        st += [(0, 0.05), (fuzzy_left / wd, 0.85)]
    else:
        st += [(0, 0.85)]
    if solid_to is not None:
        st += [((solid_to - xa) / wd, 0.85), (1, 0.0)]
    else:
        st += [(1, 0.85)]
    f = grad(col[0], st)
    g = grad(col[1], [(o, min(1, a + 0.15)) for o, a in st])
    s.raw(f'<rect x="{xa:.1f}" y="{y}" width="{wd:.1f}" height="18" rx="4" fill="url(#{f})" stroke="url(#{g})" stroke-width="1.2"/>')


def dot(i, x, label=None, lx=None, anchor="start"):
    cy = rowy(i) + 16
    s.raw(f'<circle cx="{x:.1f}" cy="{cy}" r="4.5" fill="#ffffff" stroke="{HALO}" stroke-width="1.5"/>')


def name_in(i, x, name, size=12):
    txt(x, rowy(i) + 20.5, name, "#ffffff", size, weight="bold")


def desc(i, x, t, color=GREY, anchor="start", size=12):
    txt(x, rowy(i) + 20.5, t, color, size, anchor)


# 行 0 Ross Biro
xa, xb = X(1992, 8, 6), X(1993, 6, 7)
bar(0, xa, xb, BLUE)
name_in(0, xb + 8, "Ross Biro")
desc(0, xb + 8 + tb("Ross Biro") + 10, "写第一版(net-1)，到 net-2 出现")

# 行 1 Fred van Kempen
xa, xb = X(1993, 2, 9), X(1994, 3, 14)
bar(1, xa, xb, BLUE, solid_to=xa + 6)
name_in(1, xb + 8, "Fred van Kempen")
desc(1, xb + 8 + tb("Fred van Kempen") + 10, "net-2 的维护者")

# 行 2 Alan Cox
xa, xs, xb = X(1993, 9, 19), X(1996, 6, 9), X(1997, 6, 9)
bar(2, xa, xb, BLUE, solid_to=xs)
name_in(2, xa + 6, "Alan Cox")
desc(2, xb + 8, "接手修 net-2，至 2.0.29(日期没查)")

# 行 3 Alexey Kuznetsov：起点 1.1.25 的日期没查，左端渐淡；MAINTAINERS 里到 5.10，5.11 起不见
xa, xs = X(1994, 3, 14), X(2000, 2, 10)
bar(3, xa, xs + 1, BLUE, fuzzy_left=40)
name_in(3, xa + 30, "Alexey Kuznetsov")
desc(3, xs + 10, "1.1.25 起，路由、softirq.c")
xe = X(2021, 2, 14)
cy = rowy(3) + 16
xd = xs + 10 + tw("1.1.25 起，路由、softirq.c", 12) + 10
s.raw(f'<line x1="{xd:.1f}" y1="{cy}" x2="{xe:.1f}" y2="{cy}" stroke="{BLUE[1]}" stroke-width="2" stroke-dasharray="2,4" stroke-linecap="round"/>')
s.raw(f'<circle cx="{xe:.1f}" cy="{cy}" r="3.5" fill="none" stroke="{BLUE[1]}" stroke-width="1.5"/>')
desc(3, xe + 8, "5.11 起不在 IPv4/IPv6 栏", GREY)
txt((xd + xe) / 2, cy - 7, "MAINTAINERS 里到 5.10", DIM, 11.5, "middle")

# 行 4 Pedro Roque
xa, xs, xb = X(1994, 3, 14), X(1999, 1, 25), X(2000, 7, 1)
bar(4, xa, xb, BLUE, solid_to=xs, fuzzy_left=40)
name_in(4, xa + 30, "Pedro Roque")
desc(4, xb + 8, "1.1.38 起，tcp_ipv6.c、首部预测")

# 行 5 Eric Schenk
xa, xs, xb = X(1996, 2, 11), X(1999, 1, 25), X(2000, 7, 1)
bar(5, xa, xb, BLUE, solid_to=xs, fuzzy_left=40)
name_in(5, xa + 26, "Eric Schenk")
desc(5, xb + 8, "1.3.87 起，慢启动、延迟确认的修正")

# 行 6 Andi Kleen
xa, xs, xb = X(1997, 7, 7), X(1999, 1, 25), X(2003, 12, 17)
bar(6, xa, xb, BLUE, solid_to=xs)
name_in(6, xa + 6, "Andi Kleen")
desc(6, xb + 8, "syncookies.c；2.6.0 的 MAINTAINERS 里已不在")

# 行 7 David S. Miller：2.1.28 起写代码(蓝)，2005 年起合入(橙)
xa, xg, xs, xb = X(1997, 3, 3), X(2005, 4, 1), X(2025, 12, 31), X(2026, 8, 1)
bar(7, xa, xg + 1, BLUE)
bar(7, xg, xb, ORG, solid_to=xs)
name_in(7, X(1999, 4, 1) + 14, "David S. Miller")
desc(7, xg + 8, "合入：2005 年 123/133 → 2025 年 14/190", "#ffffff")
desc(7, xa - 6, "2.1.28 起", GREY, "end")

# 行 8 Eric Dumazet
xa, xs, xb = X(2005, 6, 22), X(2025, 12, 31), X(2026, 8, 1)
bar(8, xa, xb, BLUE, solid_to=xs)
dot(8, xa)
name_in(8, xa + 10, "Eric Dumazet")
desc(8, xa + 10 + tb("Eric Dumazet") + 8, "2005-06-22", "#e0e6f0", size=11.5)
x2 = X(2012, 4, 16)
dot(8, x2)
desc(8, x2 + 9, "2012-04-16 首个 google.com 邮箱提交", "#e0e6f0", size=11.5)
desc(8, xa - 8, "2010 起作者数第一(2022 除外)", GREY, "end")

# 行 9 到 13 Google 邮箱的一批人：第一个提交点
G = [("Tom Herbert", 2010, 3, 16, "RPS，收包按 CPU 分发"),
     ("Jerry Chu", 2010, 8, 27, "TCP_USER_TIMEOUT"),
     ("Yuchung Cheng", 2010, 9, 24, "TSO 下丢包标记的修正"),
     ("Nandita Dukkipati", 2010, 12, 3, "接收窗口初始化的修正"),
     ("Neal Cardwell", 2011, 11, 16, "用 DSACK 撤销窗口缩减")]
for j, (nm, y_, m_, d_, ds) in enumerate(G):
    i = 9 + j
    xa = X(y_, m_, d_)
    bar(i, xa, xa + 170, BLUE, solid_to=xa + 8)
    dot(i, xa)
    name_in(i, xa + 10, nm)
    desc(i, xa + 10 + tb(nm) + 8, f"{y_}-{m_:02d}-{d_:02d}  {ds}", "#e0e6f0", size=11.5)

# 行 14 Jakub Kicinski
xa, xs, xb = X(2020, 1, 26), X(2025, 12, 31), X(2026, 8, 1)
bar(14, xa, xb, ORG, solid_to=xs)
name_in(14, xa + 10, "Jakub Kicinski")
desc(14, xa - 8, "合入：2024 年 85/168，2025 年 134/190", "#ffffff", "end")

# ---------------- 三条贯穿的竖虚线 ----------------
EV = [((2005, 4, 1), "2.6.12-rc2 · 2005 年 4 月 · git 历史从这里起", "left", 464),
      ((1999, 1, 25), "2.2.0 · 1999-01-25 · IPv4/IPv6 维护者列三人", "right", 266),
      ((2020, 1, 26), "5.5 · 2020-01-26 · Kicinski 进通用栏", "left", 938)]
PY = ROWS_END + 8   # 药丸放在行区底下？不：放在行区顶上
PY = ROW0 - 30
for (dt, label, how, _x) in EV:
    x = X(*dt)
    w = tb(label, 11.5) + 22
    if how == "left":
        px = x
    else:
        px = x - w
    px = max(24, min(px, W - 24 - w))
    s.raw(f'<line x1="{x:.1f}" y1="{PY + 22}" x2="{x:.1f}" y2="{ROWS_END}" stroke="#ffd060" stroke-opacity="0.8" stroke-width="1.4" stroke-dasharray="6,5"/>')
    s.raw(f'<rect x="{px:.1f}" y="{PY}" width="{w:.1f}" height="22" rx="11" fill="{HALO}"/>')
    s.raw(f'<rect x="{px:.1f}" y="{PY}" width="{w:.1f}" height="22" rx="11" fill="#ffd060" fill-opacity="0.14" stroke="#ffd060" stroke-opacity="0.85"/>')
    s.text(px + w / 2, PY + 15, label, "#ffd060", 11.5, "middle")

# ---------------- 合入比例表(放在 Google 几行左边的空处) ----------------
tx0, ty0, tw_, th_ = 40, rowy(9) + 3, 560, rowy(13) - rowy(9) + RH - 6
s.raw(f'<rect x="{tx0}" y="{ty0}" width="{tw_}" height="{th_}" rx="10" fill="#10141b" stroke="#c08040" stroke-opacity="0.55"/>')
s.text(tx0 + 14, ty0 + 22, "合入的人：某年 net/ipv4/tcp*.c 的提交，谁合入了几个", WHITE, 12.5, weight="bold")
s.text(tx0 + 14, ty0 + 40, "格子里是 合入数 / 当年提交数", GREY, 11.5)
cols = ["2005", "2015", "2020", "2023", "2024", "2025"]
M = ["123/133", "237/242", "121/200", "82/187", "42/168", "14/190"]
K = ["0/133", "0/242", "34/200", "69/187", "85/168", "134/190"]
cx0 = tx0 + 150
for c, (h, a, b) in enumerate(zip(cols, M, K)):
    cx = cx0 + c * 66 + 30
    s.text(cx, ty0 + 60, h + " 年", GREY, 11.5, "middle")
    s.text(cx, ty0 + 80, a, LIGHT["orange"], 12, "middle")
    s.text(cx, ty0 + 100, b, LIGHT["orange"], 12, "middle")
s.text(tx0 + 14, ty0 + 80, "David S. Miller", WHITE, 12)
s.text(tx0 + 14, ty0 + 100, "Jakub Kicinski", WHITE, 12)
s.text(tx0 + 14, ty0 + th_ - 8, "2005 到 2018 年每年 Miller 合入 88% 以上", GREY, 11.5)

# ---------------- 图例 ----------------
ly = ROWS_END + 24
x = 30
def sw(x, w, f, st):
    s.raw(f'<rect x="{x}" y="{ly - 9}" width="{w}" height="14" rx="4" fill="{f}" stroke="{st}" stroke-width="1.2"/>')
sw(x, 26, BLUE[0], BLUE[1]); s.text(x + 34, ly + 3, "写代码", GREY, 12); x += 34 + tw("写代码", 12) + 24
sw(x, 26, ORG[0], ORG[1]); s.text(x + 34, ly + 3, "主要负责合入", GREY, 12); x += 34 + tw("主要负责合入", 12) + 24
f = grad(BLUE[0], [(0, 0.85), (0.3, 0.85), (1, 0)])
s.raw(f'<rect x="{x}" y="{ly - 9}" width="40" height="14" rx="4" fill="url(#{f})"/>')
t = "右端渐淡：正文没给结束年份"
s.text(x + 48, ly + 3, t, GREY, 12); x += 48 + tw(t, 12) + 24
f = grad(BLUE[0], [(0, 0.05), (0.4, 0.85), (1, 0.85)])
s.raw(f'<rect x="{x}" y="{ly - 9}" width="40" height="14" rx="4" fill="url(#{f})"/>')
t = "左端渐淡：起点版本的日期没查"
s.text(x + 48, ly + 3, t, GREY, 12)
ly2 = ly + 24
x = 30
s.raw(f'<circle cx="{x + 10}" cy="{ly2 - 2}" r="4.5" fill="#ffffff"/>')
t = "第一个提交(带日期)"
s.text(x + 26, ly2 + 3, t, GREY, 12); x += 26 + tw(t, 12) + 24
s.raw(f'<line x1="{x}" y1="{ly2 - 2}" x2="{x + 36}" y2="{ly2 - 2}" stroke="{BLUE[1]}" stroke-width="2" stroke-dasharray="2,4" stroke-linecap="round"/>')
t = "点线：仍在 MAINTAINERS 栏里"
s.text(x + 44, ly2 + 3, t, GREY, 12); x += 44 + tw(t, 12) + 24
s.raw(f'<rect x="{x}" y="{ly2 - 9}" width="36" height="14" rx="3" fill="#6a3aa8" fill-opacity="0.5" stroke="{EDGE["purple"]}"/>')
t = "启动时打印的名字"
s.text(x + 44, ly2 + 3, t, GREY, 12); x += 44 + tw(t, 12) + 24
s.raw(f'<line x1="{x}" y1="{ly2 - 2}" x2="{x + 36}" y2="{ly2 - 2}" stroke="#ffd060" stroke-width="1.4" stroke-dasharray="6,5"/>')
s.text(x + 44, ly2 + 3, "贯穿的事件", GREY, 12)

s.save("04-evo-y.svg")
