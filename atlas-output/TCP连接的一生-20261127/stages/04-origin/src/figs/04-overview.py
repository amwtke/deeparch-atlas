#!/usr/bin/env python3
"""§1 总览图：十二个零件各自在哪几年被改过。写出 pics/04-overview.svg。
内容取自 src/parts/01-overview-spec.md。用法：python3 figs/04-overview.py
调试：python3 figs/04-overview.py --crop x0 x1 y0 y1 输出.svg [放大倍数]   只输出某个范围(放大)，不动正式的图
"""
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "04-figlib.py")
L = importlib.util.module_from_spec(_sp)
_sp.loader.exec_module(L)
tw, WHITE, GREY, DIM, LIGHT, EDGE = L.tw, L.WHITE, L.GREY, L.DIM, L.LIGHT, L.EDGE

# ---------------- 数据表：行名，[(年份, 版本, 标签, 颜色)] ----------------
# 颜色：w 白 / b 蓝 / o 橙 / r 红 / p 紫 / d 空心红圈(删掉)
ROWS = [
    ("§5 socket 接口", [
        (1992, "0.98", "第二个对象 sock", "w"), (1995, "1.1.81", "socket 搬进 inode", "p"),
        (2002, "2.5.4", "协议专属部分拆出去", "p"), (2005, "2.6.14", "一层套一层", "p"),
        (2015, "4.3", "直接的系统调用", "p")]),
    ("§6 包找连接记录", [
        (1992, "0.98", "按端口分 64 格", "w"), (1997, "2.1.28", "按四个数算格子", "p"),
        (1999, "2.3.15", "每格一把锁", "b"), (2007, "2.6.22", "散列加开机随机数", "r"),
        (2008, "2.6.29", "查的时候不加锁", "b"), (2012, "3.6", "提前查表", "p"),
        (2017, "4.16", "监听表按地址加端口", "p")]),
    ("§7 包的容器", [
        (1992, "0.98", "已有 sk_buff", "w"), (1995, "1.3.6", "前后留空的布局", "p"),
        (1998, "2.1.91", "容器和数据分开", "p"), (2001, "2.4.4", "数据可以由页拼成", "o"),
        (2004, "2.6.8", "容器缩到 256 字节", "p"), (2005, "2.6.14", "两个容器一次分配", "p")]),
    ("§8 三个入口", [
        (1992, "0.98", "中断里一路处理完", "w"), (1994, "1.0", "中断里只排队", "p"),
        (2000, "2.3.43", "每 CPU 一份软中断", "b"), (2001, "2.4.7", "内核线程接手", "p"),
        (2002, "2.5.7", "包多时改成轮询", "o")]),
    ("§9 一把锁和待办队列", [
        (1992, "0.98", "占用标记加待办", "w"), (1999, "2.3.4", "自旋锁加占用标记", "b"),
        (2000, "2.3.41", "加 prequeue", "p"), (2010, "2.6.34", "待办有了上限", "r"),
        (2012, "3.6", "放手时补做", "p"), (2017, "4.14", "删 prequeue", "d"),
        (2023, "6.7", "确认推迟到放手", "o")]),
    ("§10 握手队列和 cookie", [
        (1992, "0.99", "一个计数管两处", "w"), (1997, "2.1.44", "cookie 进主线", "r"),
        (1998, "2.1.93", "两处各有上限", "r"), (2015, "4.4", "半连接进全机的表", "b"),
        (2025, "6.13", "变成 backlog 加 1", "p")]),
    ("§11 重发", [
        (1992, "0.98", "定时器到点重发", "w"), (1994, "1.1.20", "最短 200 毫秒", "p"),
        (1996, "1.3.87", "重复确认就重发", "p"), (1998, "2.1.91", "用上对方报的已收段", "p"),
        (2013, "3.10", "超时前先试探", "p"), (2015, "4.4", "按时间判断丢包", "p"),
        (2017, "4.15", "删 FACK", "d")]),
    ("§12 拥塞窗口", [
        (1992, "0.98", "起步 1 个包", "w"), (1993, "0.99.14", "记住出事的位置", "p"),
        (1996, "2.1.8", "Vegas 默认开又关", "d"), (2004, "2.6.8", "BIC 成默认", "o"),
        (2006, "2.6.19", "CUBIC 成默认", "p"), (2011, "2.6.39", "起步 10 个包", "p"),
        (2016, "4.9", "BBR", "o")]),
    ("§13 两个缓冲区", [
        (1992, "0.98", "上限写死", "w"), (1997, "2.1.37", "上限可调", "o"),
        (2000, "2.4.0", "三个数一组", "o"), (2004, "2.6.8", "接收上限自己变大", "o"),
        (2012, "3.6", "下面压太多先不交", "p"), (2025, "6.16", "限额加到 4 MB", "o")]),
    ("§14 定时器", [
        (1992, "0.98", "一条连接一个", "w"), (1996, "2.0", "一个变四个", "p"),
        (1999, "2.3.15", "保活各连接自己管", "p"), (2000, "2.4.0", "四个收成三个", "p"),
        (2015, "4.1", "全机共用的都拿掉", "b"), (2018, "4.18", "加两个高精度的", "o")]),
    ("§15 小包合并和延迟确认", [
        (1992, "0.98", "默认延迟确认", "w"), (1998, "2.1.127", "程序自己决定何时放", "p"),
        (2000, "2.3.41", "只看最近的小包", "p"), (2000, "2.4.0", "定 40 和 200 毫秒", "p"),
        (2013, "3.14", "内核替程序合并", "o"), (2023, "6.7", "确认合成一个", "o")]),
    ("§16 网卡一侧和多核", [
        (1995, "1.3.7", "只有校验和交网卡", "w"), (2002, "2.5.33", "网卡帮忙拆包", "o"),
        (2006, "2.6.18", "内核也能晚点拆", "o"), (2008, "2.6.29", "收的时候合并", "o"),
        (2010, "2.6.35", "按连接分给各个 CPU", "b"), (2016, "4.6", "删旧的合并做法", "d"),
        (2022, "5.19", "一个包可以超过 64 KB", "o")]),
]
# (年.月, 药丸文字)
VLINES = [(1996 + 8 / 12, "1996-09 SYN 攻击"), (1999 + 2 / 12, "1999-03 四个 CPU 的对比测试"),
          (2005 + 3 / 12, "2005-04 内核开始用 Git")]
# 外面出了什么事：(起, 止(含), 第一行, 第二行)
ERAS = [(1992, 1995, "一个 CPU", "照规则写第一版"),
        (1996, 2000, "多个 CPU 的服务器；1996 年 SYN 攻击", "加锁、分表、软中断"),
        (2001, 2009, "千兆网卡；跨洋的高速线路", "成批收包、让网卡帮忙、换拥塞算法"),
        (2010, 2026, "万兆到 200G 网卡；一台机器几十个核", "限流、合并、按时间判断丢包")]
# 点的颜色：填充 / 边
DOT = {"w": ("#e0e6f0", "#ffffff"), "b": (LIGHT["blue"], "#bfe0ff"), "o": (LIGHT["orange"], "#ffd09a"),
       "r": (LIGHT["red"], "#ffc0c0"), "p": (LIGHT["purple"], "#e0c4ff")}
TXT = {"w": WHITE, "b": LIGHT["blue"], "o": LIGHT["orange"], "r": LIGHT["red"], "p": LIGHT["purple"],
       "d": LIGHT["red"]}

# ---------------- 版式常量 ----------------
W = 1200
X0, X1 = 200, 1160
Y0, Y1 = 1992, 2026
ROW_GAP = 52
R = 5.5
FS = 11.5
GAPX = 6          # 标签左右各留的间隔
BG = "#0a0c10"


def X(year):
    return X0 + (year - Y0) / (Y1 - Y0) * (X1 - X0)


# ---------------- 纵向排布 ----------------
STRIP_Y = 80
# 先算四段的文字行数以定高度
SEG_PAD = 8


def era_box(a, b):
    xa, xb = X(a), X(b + 1)
    return xa + 2, xb - 2


strip_lines = []
for a, b, t1, t2 in ERAS:
    xa, xb = era_box(a, b)
    strip_lines.append((L.wrap(t1, FS, xb - xa - 2 * SEG_PAD), L.wrap(t2, FS, xb - xa - 2 * SEG_PAD)))
STRIP_H = max(len(p) + len(q) for p, q in strip_lines) * 15 + 18
PILL_A = STRIP_Y + STRIP_H + 14
PILL_B = PILL_A + 30
ROW0 = PILL_B + 24 + 46          # 第一行圆心
rows_cy = [ROW0 + i * ROW_GAP for i in range(len(ROWS))]
AXIS_Y = rows_cy[-1] + 40
LEG_Y = AXIS_Y + 34
H = LEG_Y + 2 * 28 + 16

s = L.Fig(W, H, "十二个零件，各自在哪几年被改过",
          "横轴是年份。每一行是第四篇的一节。圆点是一次要紧的改动，点旁边写改了什么。最上面一条是当时外面出了什么事")

# ---------------- 1 外面出了什么事 ----------------
for (a, b, t1, t2), (p, q) in zip(ERAS, strip_lines):
    xa, xb = era_box(a, b)
    s.raw(f'<rect x="{xa:.1f}" y="{STRIP_Y}" width="{xb - xa:.1f}" height="{STRIP_H}" rx="10" fill="#ffffff" '
          f'fill-opacity="0.05" stroke="#5c6675" stroke-opacity="0.6" stroke-width="1"/>')
    yy = STRIP_Y + 18
    for ln in p:
        s.text(xa + SEG_PAD, yy, ln, WHITE, FS, weight="bold")
        yy += 15
    for ln in q:
        s.text(xa + SEG_PAD, yy, ln, GREY, FS)
        yy += 15
# 左边的小卡片
s.card(30, STRIP_Y, 148, STRIP_H, "grey", None, [], shadow=False)
s.text(42, STRIP_Y + 22, "1974 到 1989", WHITE, 12.5, weight="bold")
for i, ln in enumerate(L.wrap("规则已经写下来（§3）", FS, 128)):
    s.text(42, STRIP_Y + 42 + i * 15, ln, GREY, FS)
my = STRIP_Y + STRIP_H / 2
s.flow(f"M 180 {my:.1f} L 199 {my:.1f}", "w", sw=2)

# ---------------- 2 竖线(在点和标签下层) ----------------
y_top, y_bot = rows_cy[0] - 34, AXIS_Y
for yr in range(1992, 2027, 2):
    s.raw(f'<line x1="{X(yr):.1f}" y1="{y_top}" x2="{X(yr):.1f}" y2="{y_bot}" stroke="#ffffff" stroke-opacity="0.045"/>')
for yr in range(1992, 2025, 4):
    s.text(X(yr), AXIS_Y + 16, str(yr), GREY, 12, "middle")
    s.raw(f'<line x1="{X(yr):.1f}" y1="{AXIS_Y}" x2="{X(yr):.1f}" y2="{AXIS_Y + 4}" stroke="#a8b3c2"/>')
for cy in rows_cy:
    s.raw(f'<line x1="{X0}" y1="{cy}" x2="{X1}" y2="{cy}" stroke="#ffffff" stroke-opacity="0.10"/>')
pill_rows = [(PILL_A, "end"), (PILL_A, "start"), (PILL_B, "start")]
for (ym, txt), (py, anc) in zip(VLINES, pill_rows):
    x = X(ym)
    s.raw(f'<line x1="{x:.1f}" y1="{py + 24}" x2="{x:.1f}" y2="{y_bot}" stroke="#c4cedc" stroke-opacity="0.38" '
          f'stroke-width="1.2" stroke-dasharray="5 4"/>')
    s.pill(x, py, txt, "w", anchor=anc)

# ---------------- 3 点和标签 ----------------
dots = []   # (row, cx, cy, ver, label, color)
for ri, (name, pts) in enumerate(ROWS):
    cy = rows_cy[ri]
    byyear = {}
    for p in pts:
        byyear.setdefault(p[0], []).append(p)
    for yr, grp in byyear.items():
        n = len(grp)
        for k, (_, ver, lab, col) in enumerate(grp):
            off = (k - (n - 1) / 2) * 0.5
            dots.append((ri, X(yr + off), cy, ver, lab, col, yr))
dots.sort(key=lambda d: (d[0], d[1]))

blocked = []   # (x0, y0, x1, y1) 已占用：所有点 + 已放的标签
for ri, cx, cy, *_ in dots:
    blocked.append((cx - R - 2, cy - R - 2, cx + R + 2, cy + R + 2))
rowname_boxes = []


def hit(b):
    for o in blocked:
        if b[0] < o[2] and b[2] > o[0] and b[1] < o[3] and b[3] > o[1]:
            return True
    return False


label_boxes = []   # 已放标签的字面范围(不含间隔)，引线不许穿过


def leader_crosses(cx, cy, x0, w, by, tname):
    px = min(max(cx, x0 + 2), x0 + w - 2)
    up = tname.startswith("up")
    ey = by + 3 if up else by - 10
    sy = cy - R if up else cy + R
    for k in range(1, 20):
        t = k / 20
        x, y = cx + (px - cx) * t, sy + (ey - sy) * t
        for b in label_boxes:
            if b[0] - 1 < x < b[2] + 1 and b[1] - 1 < y < b[3] + 1:
                return True
    return False


# 标签的竖直位置：基线相对圆心的偏移；框是 基线-10 到 基线+3
TIERS = [("up1", -10), ("down1", 19), ("up2", -24), ("down2", 33)]
placed = []
skipped = []
for ri, cx, cy, ver, lab, col, yr in dots:
    w = tw(lab, FS)
    got = None
    for sh in [0] + [m * d for m in range(1, 16) for d in (10, -10)] if False else [0] + [v for m in range(1, 17) for v in (10 * m, -10 * m)]:
        for tname, bl in TIERS:
            if sh == 0 and tname.endswith("2"):
                pass
            x0 = min(max(cx + sh - w / 2, 198), W - 6 - w)
            box = (x0 - GAPX, cy + bl - 10, x0 + w + GAPX, cy + bl + 3)
            if hit(box):
                continue
            leader = tname.endswith("2") or abs(x0 + w / 2 - cx) > 1.5 and (x0 > cx or x0 + w < cx)
            if tname.endswith("2") and sh == 0:
                leader = True
            if leader and leader_crosses(cx, cy, x0, w, cy + bl, tname):
                continue
            got = (x0, cy + bl, box, tname, leader)
            break
        if got:
            break
    if not got:
        skipped.append((ROWS[ri][0], yr, lab))
        continue
    x0, by, box, tname, leader = got
    blocked.append(box)
    label_boxes.append((box[0] + GAPX, box[1], box[2] - GAPX, box[3]))
    placed.append((cx, cy, x0, w, by, tname, leader, lab, col, ver))

for cx, cy, x0, w, by, tname, leader, lab, col, ver in placed:
    if leader:
        px = min(max(cx, x0 + 2), x0 + w - 2)
        up = tname.startswith("up")
        ey = by + 3 if up else by - 10
        sy = cy - R if up else cy + R
        s.raw(f'<line x1="{cx:.1f}" y1="{sy:.1f}" x2="{px:.1f}" y2="{ey:.1f}" stroke="#7a8696" stroke-width="0.9"/>')
    s.raw(f'<text x="{x0:.1f}" y="{by:.1f}" fill="{TXT[col]}" font-size="{FS}" stroke="{BG}" stroke-width="3" '
          f'paint-order="stroke" stroke-linejoin="round" xml:space="preserve">{L.E(lab)}</text>')

for ri, cx, cy, ver, lab, col, yr in dots:
    if col == "d":
        s.raw(f'<circle cx="{cx:.1f}" cy="{cy}" r="{R}" fill="{BG}" stroke="{LIGHT["red"]}" stroke-width="2.2"><title>{yr} ({ver}) {L.E(lab)}</title></circle>')
    else:
        f, e = DOT[col]
        s.raw(f'<circle cx="{cx:.1f}" cy="{cy}" r="{R}" fill="{f}" stroke="{e}" stroke-width="1"><title>{yr} ({ver}) {L.E(lab)}</title></circle>')

# 行名
for (name, _), cy in zip(ROWS, rows_cy):
    ls = L.wrap(name, 12, 160)
    y = cy + 4 - (len(ls) - 1) * 7
    for ln in ls:
        s.text(30, y, ln, WHITE, 12)
        y += 14
    if len(ls) > 2:
        print("行名超过两行：", name)

# ---------------- 4 图例 ----------------
LEG = [("w", "这一行查到的最早的样子"), ("b", "多个 CPU 逼着改的"), ("o", "网卡或线路变了(更快、更长、缓冲更大)逼着改的"),
       ("r", "攻击、内存被耗光这类事故逼着改的"),
       ("p", "其余的：硬条件本身、连接多了、用法变了、整理结构，或没找到原因"), ("d", "这一年删掉了一样东西")]
lay = [LEG[0:3], LEG[3:6]]
for li, items in enumerate(lay):
    x = 40
    y = LEG_Y + li * 28
    for col, txt in items:
        if col == "d":
            s.raw(f'<circle cx="{x + R}" cy="{y}" r="{R}" fill="{BG}" stroke="{LIGHT["red"]}" stroke-width="2.2"/>')
        else:
            f, e = DOT[col]
            s.raw(f'<circle cx="{x + R}" cy="{y}" r="{R}" fill="{f}" stroke="{e}" stroke-width="1"/>')
        s.text(x + 2 * R + 8, y + 4, txt, GREY, 12)
        x += 2 * R + 8 + tw(txt, 12) + 32

if skipped:
    print("没写标签只画了点：", skipped)
else:
    print("所有点都有标签")

# ---------------- 输出 ----------------
if "--crop" in sys.argv:
    i = sys.argv.index("--crop")
    cx0, cx1, cy0, cy1 = (float(v) for v in sys.argv[i + 1:i + 5])
    out = Path(sys.argv[i + 5])
    z = float(sys.argv[i + 6]) if len(sys.argv) > i + 6 else 2
    k = s.o.index("  </defs>") + 1
    head = s.o[:k]
    head[0] = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {int((cx1 - cx0) * z)} {int((cy1 - cy0) * z)}" '
               f'font-family="JetBrains Mono, Consolas, monospace" font-size="14">')
    body = [f'<g transform="scale({z}) translate({-cx0},{-cy0})">'] + s.o[k:] + ["</g>", "</svg>"]
    out.write_text("\n".join(head + body) + "\n", encoding="utf-8")
else:
    s.save("04-overview.svg")
