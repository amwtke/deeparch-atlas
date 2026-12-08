#!/usr/bin/env python3
"""pics/05-17-summary.svg：§17 汇总图，十二处改动放在数据走的那条路上，标去掉以后量到的数。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "05-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

W = 1200
SUB = ["数据从发送方的程序走到接收方的程序。十二处按位置标在路上；",
       "卡片的颜色是去掉以后的坏法，数字是没改的内核对改过的内核"]

# ---------------------------------------------------------------- 卡片内容（数字照规格表抄）
# 节, 标题, 坏法, 负载, 没改, 改过, 标签
CARDS = {
    5:  ("§5 close 以后留下连接记录", "red", "写完 2097152 字节马上 close", "对方读到 2097152 字节", "只读到 14480 字节", "没接住"),
    13: ("§13 发送缓冲区上限", "orange", "对方一个字节都不读", "write 收下 509480 字节", "1610612736 字节，全机内存 4.4 倍上限", "接住一部分"),
    15: ("§15 小包合并", "blue", "每 100 微秒写 1 字节，|共 10000 次", "46 到 48 个包", "10000 个包", "没接住"),
    12: ("§12 拥塞窗口", "orange", "10 Mbit 的窄路上传 20 MB", "窄路丢 15 到 16 个包", "丢约 9300 个", "没接住"),
    16: ("§16 一个大容器装几十个包", "blue", "传 16 GiB", "113 Gbit/s", "6.8 Gbit/s", "不是把关"),
    7:  ("§7 底稿和副本共用数据", "blue", "传 16 GiB", "1.05 秒", "2.26 秒", "不是把关"),
    11: ("§11 从确认里判断丢包", "blue", "1% 丢包下传 20 MiB", "26 到 27 秒，超时 0 次", "35.5 到 36.7 秒，超时 75 到 79 次", "接住了"),
    14: ("§14 零窗口询问", "red", '说"窗口开了"的包被丢', "询问 3 到 4 次，写完", "停在 524288 字节，240 秒不动", "没接住"),
    8:  ("§8 一次软中断收多少包", "orange", "灌包 6 秒，队列一直不空", "同 CPU 的程序晚醒|12.3 毫秒", "6002 毫秒", "没接住"),
    6:  ("§6 包找连接记录", "blue", "20000 条连接连同一个端口", "一来一回 25.6 微秒", "1176 微秒", "没接住"),
    9:  ("§9 待办队列上限", "orange", "程序占着连接记录 8 秒", "待办约 100 到 118 KB", "约 2.85 MB", "接住一部分"),
    10: ("§10 握完等 accept 的队列", "orange", "listen 给 8，程序不 accept", "队列里 9 条", "20000 条", "接住一部分"),
}
TAGC = {"没接住": ("#5f1e1e", "#e05050", "#ffb0b0"),
        "接住一部分": ("#5f3a1e", "#e0a050", "#ffc080"),
        "接住了": ("#1e5f3a", "#40c060", "#88ff88"),
        "不是把关": ("#2a303b", "#8892a0", "#c4cedc")}
KC = {"red": "#ff8888", "orange": "#ffaa55", "blue": "#88c0ff"}
BASEC = "#88c0ff"

CW = 210            # 卡片宽
INW = CW - 22       # 卡片内文字宽
LBLW = 30           # 没改/改过 小标签占的宽


def wrap_bar(text, size, maxw):
    out = []
    for part in text.split("|"):
        out += L.wrap(part, size, maxw)
    return out


def card_lines(n):
    title, kind, pay, base, chg, tag = CARDS[n]
    pl = wrap_bar(pay, 11.5, INW)
    bl = wrap_bar(base, 12.5, INW - LBLW)
    cl = wrap_bar(chg, 15, INW - LBLW)
    return pl, bl, cl


def card_h(n):
    pl, bl, cl = card_lines(n)
    return 26 + 8 + 15 * len(pl) + 12 + 16 * len(bl) + 8 + 19 * len(cl) + 12


def tagpill(rx, ty, text, size=11.5):
    """右端对齐 rx，垂直中心 ty 的小标签。"""
    f, st, tc = TAGC[text]
    w = L.tw(text, size) + 16
    s.raw(f'<rect x="{rx - w:.1f}" y="{ty - 10}" width="{w:.1f}" height="20" rx="10" fill="{f}" stroke="{st}" stroke-width="1.4"/>')
    s.text(rx - w / 2, ty + 4, text, tc, size, "middle", "bold")


def kcard(n, x, y, h):
    title, kind, pay, base, chg, tag = CARDS[n]
    pl, bl, cl = card_lines(n)
    s.raw(f'<rect x="{x}" y="{y}" width="{CW}" height="{h}" rx="11" fill="url(#g-{kind})" '
          f'stroke="{L.EDGE[kind]}" stroke-width="1.6" filter="url(#sh)"/>')
    tagpill(x + CW - 8, y, tag)
    x0 = x + 12
    ty = y + 26
    s.text(x0, ty, title, L.WHITE, 13, weight="bold")
    ty += 8
    for ln in pl:
        ty += 15
        s.text(x0, ty, ln, L.GREY, 11.5)
    ty += 7
    s.raw(f'<line x1="{x0}" y1="{ty}" x2="{x + CW - 12}" y2="{ty}" stroke="#ffffff" stroke-opacity="0.14"/>')
    ty += 5
    s.text(x0, ty + 11, "没改", BASEC, 11.5, weight="bold")
    for ln in bl:
        ty += 16
        s.text(x0 + LBLW, ty, ln, BASEC, 12.5)
    ty += 8
    s.text(x0, ty + 14, "改过", KC[kind], 11.5, weight="bold")
    for ln in cl:
        ty += 19
        s.text(x0 + LBLW, ty, ln, KC[kind], 15, weight="bold")


# ---------------------------------------------------------------- 先算各层高度
H_A = max(card_h(n) for n in (5, 13, 15))
H_B = max(card_h(n) for n in (12, 16, 7))
H_L2 = max(card_h(11), card_h(14))
H_R9 = max(card_h(n) for n in (8, 6, 9))
H_R10 = card_h(10)

Y1 = 112
RA_Y = Y1 + 50
RB_Y = RA_Y + H_A + 46
Y1_END = RB_Y + H_B + 22
Y2 = Y1_END + 12
C2_Y = Y2 + 22
Y2_END = C2_Y + H_L2 + 22
Y3 = Y2_END + 12
QR_Y = Y3 + 46                 # 接收队列那一行
R9_Y = QR_Y + 64 + 52
R10_Y = R9_Y + H_R9 + 32
Y3_END = R10_Y + H_R10 + 22
YB = Y3_END + 12
HB = 128
FOOT = YB + HB + 24
H = FOOT + 30

s = L.Fig(W, H, "§17 十二处改动，放在一条路上看")
# 副标题两行（Fig 默认只画一行，这里自己画）
for i, ln in enumerate(SUB):
    s.text(W / 2, 64 + i * 18, ln, L.GREY, 13, "middle")

# 粗箭头的箭头头
k = s.o.index('  </defs>')
s.o[k:k] = ['    <marker id="m-main" markerUnits="userSpaceOnUse" markerWidth="18" markerHeight="14" refX="17" refY="7" '
            'orient="auto"><path d="M0,0 L18,7 L0,14 z" fill="#c4cedc"/></marker>']

MAIN = "#c4cedc"


def main(d, sw=4.2):
    s.raw(f'<path d="{d}" fill="none" stroke="{MAIN}" stroke-width="{sw}" stroke-linecap="round" '
          f'stroke-linejoin="round" marker-end="url(#m-main)"/>')


LBL_W = 115


def layer(y, h, name, sub):
    s.panel(20, y, 1160, h, strong=True)
    s.raw(f'<line x1="{20 + LBL_W}" y1="{y + 12}" x2="{20 + LBL_W}" y2="{y + h - 12}" stroke="#ffffff" stroke-opacity="0.10"/>')
    s.text(34, y + 34, name, L.WHITE, 15, weight="bold")
    for i, t in enumerate(sub):
        s.text(34, y + 56 + i * 17, t, L.DIM, 12)


layer(Y1, Y1_END - Y1, "发送方", ["程序和", "发送路径"])
layer(Y2, Y2_END - Y2, "发送方", ["确认回来时，", "和定时器"])
layer(Y3, Y3_END - Y3, "接收方", ["软中断和", "程序"])


def small(x, y, w, h, color, title, lines=(), slots=None, tsize=13):
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="11" fill="url(#g-{color})" '
          f'stroke="{L.EDGE[color]}" stroke-width="1.4" filter="url(#sh)"/>')
    s.text(x + 12, y + 24, title, L.WHITE, tsize, weight="bold")
    ty = y + 42
    for ln in lines:
        s.text(x + 12, ty, ln, L.GREY, 11.5)
        ty += 15
    if slots:
        s.slots(x + 12, y + h - 24, slots, 13, 4)


# ---------------------------------------------------------------- 第一层 行 A（向右）
GAP = 26
PX, PW = 150, 104
XA5 = PX + PW + GAP            # 280
XA13 = XA5 + CW + GAP          # 516
QX, QW = XA13 + CW + GAP, 100  # 752
XA15 = QX + QW + GAP           # 878
MA = RA_Y + H_A / 2
SM_H = 64

small(PX, MA - SM_H / 2, PW, SM_H, "blue", "程序")
s.text(PX + 12, MA - SM_H / 2 + 42, "write", L.GREY, 11.5)
s.text(PX + 12, MA - SM_H / 2 + 57, "close", L.GREY, 11.5)
kcard(5, XA5, RA_Y, H_A)
kcard(13, XA13, RA_Y, H_A)
small(QX, MA - SM_H / 2, QW, SM_H, "purple", "发送队列", slots="ppp.")
kcard(15, XA15, RA_Y, H_A)

main(f"M {PX + PW} {MA} H {XA5 - 3}")
main(f"M {XA5 + CW} {MA} H {XA13 - 3}")
main(f"M {XA13 + CW} {MA} H {QX - 3}")
main(f"M {QX + QW} {MA} H {XA15 - 3}")

# ---------------------------------------------------------------- 第一层 行 B（向左）
XB12 = XA15
XB16 = XB12 - GAP - CW         # 642
XB7 = XB16 - GAP - CW          # 406
NX, NW = PX, XB7 - GAP - PX    # 网卡口
MB = RB_Y + H_B / 2
kcard(12, XB12, RB_Y, H_B)
kcard(16, XB16, RB_Y, H_B)
kcard(7, XB7, RB_Y, H_B)
s.raw(f'<rect x="{NX}" y="{MB - SM_H / 2}" width="{NW}" height="{SM_H}" rx="11" fill="url(#g-grey)" '
      f'stroke="{L.EDGE["grey"]}" stroke-width="1.4" filter="url(#sh)"/>')
s.text(NX + NW / 2, MB + 5, "网卡口", L.WHITE, 14, "middle", "bold")

# §15 → §12（向下拐）
main(f"M {XA15 + CW / 2} {RA_Y + H_A} V {RB_Y - 3}")
main(f"M {XB12} {MB} H {XB16 + CW + 3}")
main(f"M {XB16} {MB} H {XB7 + CW + 3}")
main(f"M {XB7} {MB} H {NX + NW + 3}")

# ---------------------------------------------------------------- 第二层
X11 = 340
X14 = 770
kcard(11, X11, C2_Y, H_L2)
kcard(14, X14, C2_Y, H_L2)
# 定时器图标
TCX, TCY = X14 + CW + 54, C2_Y + H_L2 / 2
s.raw(f'<circle cx="{TCX}" cy="{TCY}" r="20" fill="url(#g-red)" stroke="{L.EDGE["red"]}" stroke-width="1.8" filter="url(#sh)"/>')
s.raw(f'<path d="M {TCX} {TCY - 12} V {TCY} L {TCX + 9} {TCY + 6}" fill="none" stroke="#ffb0b0" stroke-width="2" stroke-linecap="round"/>')
s.text(TCX, TCY + 38, "定时器", "#ffb0b0", 11.5, "middle")
s.flow(f"M {X14 + CW + 2} {TCY} H {TCX - 21}", "red", 1.6, head=False)
# 定时器 → 发送队列（走最右边，再沿第一层最上面一条）
TX = 1146
TS = Y1 + 32
s.flow(f"M {TCX + 21} {TCY} H {TX} V {TS} H {QX + QW / 2} V {MA - SM_H / 2 - 3}", "red", 1.8)
s.text(TX - 12, TS - 8, "窗口是 0 时隔一会儿问一次", "#ffb0b0", 11.5, "end")

# ---------------------------------------------------------------- 第三层
X8 = PX
X6 = X8 + CW + 28
CW6 = CW
XBR = X6 + CW6 + 104           # 分叉后的列
QRX, QRW = XBR + CW + 24, 110
PGX, PGW = QRX + QRW + 18, 1166 - (QRX + QRW + 18)
R9H, R10H = H_R9, H_R10
kcard(8, X8, R9_Y, H_R9)
kcard(6, X6, R9_Y, H_R9)
kcard(9, XBR, R9_Y, H_R9)
kcard(10, XBR, R10_Y, R10H)
small(QRX, QR_Y, QRW, 64, "purple", "接收队列", slots="pp...")
# 程序卡
PGY = R9_Y + 24
PGH = 118
s.raw(f'<rect x="{PGX}" y="{PGY}" width="{PGW}" height="{PGH}" rx="11" fill="url(#g-blue)" '
      f'stroke="{L.EDGE["blue"]}" stroke-width="1.4" filter="url(#sh)"/>')
s.text(PGX + 12, PGY + 26, "程序", L.WHITE, 13, weight="bold")
s.text(PGX + 12, PGY + 48, "read", L.GREY, 11.5)
s.text(PGX + 12, PGY + 64, "accept", L.GREY, 11.5)

# 主线：网卡口 → §8 → §6
DX = NX + 35
main(f"M {DX} {MB + SM_H / 2} V {R9_Y - 3}")
s.text(DX + 14, Y2 + 62, "包经过网络", L.GREY, 11.5)
s.text(DX + 14, Y2 + 78, "到接收方", L.GREY, 11.5)
M9 = R9_Y + H_R9 / 2
main(f"M {X8 + CW} {M9} H {X6 - 3}")

# 从 §6 出来的三条
R6R = X6 + CW6
B1X = R6R + 30
Q_MID = QR_Y + 32
ya = R9_Y + 38
yc = R9_Y + H_R9 - 38
M10 = R10_Y + R10H / 2
main(f"M {R6R} {ya} H {B1X} V {Q_MID} H {QRX - 3}", 3.2)
s.text(B1X + 20, Q_MID - 8, "没人占：当场处理", MAIN, 12)
main(f"M {R6R} {M9} H {XBR - 3}", 3.2)
s.text(B1X + 10, M9 - 24, "程序占着：", MAIN, 12)
s.text(B1X + 10, M9 - 9, "先排待办", MAIN, 12)
main(f"M {R6R} {yc} H {B1X} V {M10} H {XBR - 3}", 3.2)
s.text(B1X + 10, M10 - 8, "握手的包", MAIN, 12)
# §9 → 接收队列；接收队列 → 程序；§10 → 程序
main(f"M {XBR + CW} {M9} H {QRX + 40} V {QR_Y + 64 + 3}", 3.2)
main(f"M {QRX + QRW} {Q_MID} H {PGX + PGW - 28} V {PGY - 3}", 3.2)
main(f"M {XBR + CW} {M10} H {PGX + 30} V {PGY + PGH + 3}", 3.2)

# 确认往回走：灰色虚线，从第三层回到第一层，经过 §11
AX = X6 + 110
s.flow(f"M {AX} {R9_Y} V {C2_Y + H_L2 + 3}", "d", 2.4, dash="7,5")
s.text(AX + 10, R9_Y - 22, "确认往回走", L.GREY, 12)
s.flow(f"M {X11 + 40} {C2_Y} V {MB + SM_H / 2 + 3}", "d", 2.4, dash="7,5")

# ---------------------------------------------------------------- 最下面的横带
s.panel(20, YB, 1160, HB, strong=True)
s.text(40, YB + 28, "三种坏法", L.WHITE, 14, weight="bold")
rows = [("red", "结果错了，或者停住不动：2 处（§5、§14）"),
        ("orange", "占掉大家共用的东西：5 处（§8 CPU；§9、§10、§13 内存；§12 路）"),
        ("blue", "结果对，多花时间或多发包：5 处（§6、§7、§11、§15、§16）")]
for i, (col, t) in enumerate(rows):
    yy = YB + 52 + i * 26
    s.raw(f'<rect x="40" y="{yy - 12}" width="16" height="16" rx="4" fill="url(#g-{col})" stroke="{L.EDGE[col]}" stroke-width="1.6"/>')
    s.text(66, yy + 1, t, L.GREY, 12.5)
s.raw(f'<line x1="600" y1="{YB + 14}" x2="600" y2="{YB + HB - 14}" stroke="#ffffff" stroke-opacity="0.10"/>')
s.text(620, YB + 28, "去掉以后，后面有没有接住", L.WHITE, 14, weight="bold")
rows2 = [("接住了", "1 处（§11，重发定时器）"),
         ("接住一部分", "3 处（§9、§10、§13）"),
         ("没接住", "6 处（§5、§6、§8、§12、§14、§15）"),
         ("不是把关", "2 处（§7、§16）")]
for i, (tg, t) in enumerate(rows2):
    yy = YB + 52 + i * 22
    tagpill(620 + 82, yy - 4, tg)
    s.text(716, yy, t, L.GREY, 12.5)

s.text(W / 2, FOOT, "和时间有关的数只看量级；每一处的负载、遍数和日志在各节的", L.DIM, 12, "middle")
s.text(W / 2, FOOT + 17, '"两种内核各跑一遍"。', L.DIM, 12, "middle")
s.save("05-17-summary.svg")
