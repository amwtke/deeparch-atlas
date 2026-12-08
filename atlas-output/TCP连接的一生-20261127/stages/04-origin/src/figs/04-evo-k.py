#!/usr/bin/env python3
"""§15 小包合并和延迟确认：从 1984 到今天变了几次。写出 pics/04-evo-k.svg。
内容取自 src/parts/15-k.md 和 15-k.extra.md 的"图的规格"。用法：python3 figs/04-evo-k.py
规格里的格 3(2000 年确认留给 read 之后发)并进第 2 行的接收方一侧，作为一张小卡片，所以画三个时期。
"""
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "04-figlib.py")
L = importlib.util.module_from_spec(_sp)
_sp.loader.exec_module(L)
LIGHT, EDGE, GREY, DIM, WHITE = L.LIGHT, L.EDGE, L.GREY, L.DIM, L.WHITE

ROW_H = 258
s, ys = L.evo_canvas(
    "§15 小包合并和延迟确认：从 1984 到今天变了几次",
    "每一行是一个时期，发送方、接收方、中间两条线都画在同一个位置。绿色标签是这一期新加的或改了的，灰掉的是没变的，红色是两头互相等",
    3, ROW_H,
    legend_extra=[("blue", "发送方、程序一侧的开关"), ("orange", "接收方"), ("purple", "待办队列"),
                  ("red", "两头互相等"), ("green", "这一头改了")])

# ---- 固定位置(相对本行顶部 y) ----
SND = (290, 16, 240, 232)      # 发送方
SND_SUB = (302, 134, 216, 104)  # 发送方里的小卡片
RCV = (780, 16, 390, 232)      # 接收方
RCV_A = (792, 134, 178, 104)    # 接收方小卡片 A
RCV_B = (980, 134, 178, 104)    # 接收方小卡片 B
MID_X0, MID_X1 = 536, 774       # 中间两条线
MID_BOX = (538, 142, 234, 96)   # 中间的说明框


def chk(text, size, maxw, what):
    w = L.tw(text, size)
    if w > maxw:
        print(f"警告：{what} 太宽 {w:.0f}>{maxw}：{text}")


def at(box, y):
    x, dy, w, h = box
    return x, y + dy, w, h


def card(box, y, color, title, lines, state=None, tag=None, size=14, maxw=None):
    x, yy, w, h = at(box, y)
    mw = maxw or (w - 32)
    chk(title, size, mw, "标题")
    for ln in lines:
        chk(ln[1] if isinstance(ln, tuple) else ln, 12, mw, "行")
    s.ecard(x, yy, w, h, color, title, lines, state=state, tag=tag, size=size)


rows = [
    dict(period="1984 到 1992", ver="RFC 896 到 0.99",
         left=["有没确认的数据，新的小块先不发", "确认也不立刻发，先等一阵"]),
    dict(period="1998 到 2001", ver="2.1.90 到 2.4.4",
         left=["发送方：只看最近发出的小包", "接收方：按到达间隔估时长",
               "延迟范围换成 40 到 200 毫秒", "2000 年起，窗口没涨够的确认留到 read 之后发"]),
    dict(period="2013 到 2023", ver="3.14 到 6.7",
         left=["发送方：内核替程序攒小包(3.14)", "接收方：待办里的确认合成一个(6.7)",
               "7.0：延迟 40 到 200 毫秒"]),
]

for i, (y, r) in enumerate(zip(ys, rows)):
    L.evo_left(s, y, ROW_H, r["period"], r["ver"], r["left"])
    first, second, third = i == 0, i == 1, i == 2

    # ---------- 发送方 ----------
    if first:
        card(SND, y, "blue", "发送方：小包合并",
             ["有没确认的数据，", "新的小块先不发", "0.99：放进半成品包 send_tmp"], state=None)
    elif second:
        card(SND, y, "blue", "发送方：小包合并",
             ["只看最近发出的小包", "有没有确认", ("#8892a0", "(原来：所有没确认的数据)")],
             state="chg", tag="2.3.41pre2")
        card(SND_SUB, y, "blue", "TCP_CORK 开关", ["程序关掉开关前，", "不满的包先攒着"],
             state="new", tag="2.1.127", size=12.5)
    else:
        card(SND, y, "blue", "发送方：小包合并",
             ["只看最近发出的小包", "有没有确认", ("#8892a0", "(原来：所有没确认的数据)")], state="same")
        card(SND_SUB, y, "blue", "自动 cork", ["包小且队列里还有包，", "内核替程序推迟发", "9410.39 对 6624.89"],
             state="new", tag="3.14", size=12.5)

    # ---------- 接收方 ----------
    if first:
        card(RCV, y, "orange", "接收方：延迟确认",
             ["4.3BSD：全局定时器每秒 5 次，等 0 到 200 毫秒",
              "0.98：TCP_ACK_TIME 35，约 350 毫秒(单位是推断)",
              "不判断一问一答，也不估时长"], state=None)
    elif second:
        card(RCV, y, "orange", "接收方：延迟确认",
             ["上限 200 毫秒：2.3.43pre5 起",
              "下限 40 毫秒：2.4.0-test12 预发起",
              "按间隔估；一问一答；连接刚开始快确认"], state="chg", tag="2.3.41pre2")
        card(RCV_A, y, "blue", "确认留给 read 之后发", ["窗口没涨够，收包路径不发", "实测 506 次确认里", "502 次在 read 之后"],
             state="new", tag="2.3.99pre4-1", size=12.5)
        card(RCV_B, y, "blue", "TCP_QUICKACK 开关", ["切进或切出快确认，", "不是永久的"],
             state="new", tag="2.4.4", size=12.5)
    else:
        card(RCV, y, "orange", "接收方：延迟确认",
             ["7.0：40 到 200 毫秒，按间隔估时长", "上限跟着 rto_min 走(6.7 起)", "6.15 起上限可按套接字设"],
             state="chg", tag="6.7")
        card(RCV_A, y, "blue", "确认留给 read 之后发", ["窗口没涨够，收包路径不发", "实测 506 次确认里", "502 次在 read 之后"],
             state="same", size=12.5)
        card(RCV_B, y, "purple", "待办里合成一个确认", ["放开记录时只发一个：", "每秒确认", "240,000 → 40,000"],
             state="new", tag="6.7", size=12.5)

    # ---------- 中间两条线 ----------
    sx0, sx1 = MID_X0, MID_X1
    s.hl(sx0, sx1, y + 66, color="w", label="数据 →", lx=(sx0 + sx1) / 2, ly=y + 56)
    s.hl(sx1, sx0, y + 108, color="w", label="← 确认", lx=(sx0 + sx1) / 2, ly=y + 128)

    bx, by, bw, bh = at(MID_BOX, y)
    if first:
        s.raw(f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="10" fill="{L.C["red"][0]}" fill-opacity="0.35" '
              f'stroke="{EDGE["red"]}" stroke-width="1.6" stroke-dasharray="6,4"/>')
        s.note(bx + bw / 2, by + 21, [(LIGHT["red"], "发送方等确认才发下一块"), (LIGHT["red"], "接收方等数据才回确认"),
                                      ("#ffbbbb", "两头互相等"), (GREY, "Nagle 2015 年事后：组合很糟")],
               size=12, gap=19, anchor="middle")
    else:
        if second:
            lines = [(LIGHT["green"], "发送方这头：只看最近的小包"), (LIGHT["green"], "接收方这头：按间隔估时长、"),
                     (LIGHT["green"], "一问一答、连接刚开始快确认"), (GREY, "另多两个让程序关掉的开关")]
        else:
            lines = [(LIGHT["green"], "改的起因换了：网卡变快、"), (LIGHT["green"], "包太密，不再是互相等"),
                     (GREY, "发送方这头：内核替程序攒包"), (GREY, "接收方这头：确认合成一个")]
        s.raw(f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="10" fill="{L.C["green"][0]}" fill-opacity="0.28" '
              f'stroke="{EDGE["green"]}" stroke-width="1.4"/>')
        for k, (c, t) in enumerate(lines):
            chk(t, 12, bw - 20, "中间说明")
        s.note(bx + bw / 2, by + 21, lines, size=12, gap=19, anchor="middle")

L.evo_between(s, ys, 0, ROW_H, "两头互相等，卡住")
L.evo_between(s, ys, 1, ROW_H, "2013：网卡变快、包太密")
s.save("04-evo-k.svg")
