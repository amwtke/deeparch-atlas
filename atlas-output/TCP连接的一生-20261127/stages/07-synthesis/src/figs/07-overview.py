#!/usr/bin/env python3
"""pics/07-overview.svg：§1 概览图，八条硬条件、十二个零件、三件事。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "07-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

W, H = 1200, 716
s = L.Fig(W, H, "八条硬条件、十二个零件、三件事",
          "从上往下看：硬条件定了要有哪些零件，放在哪定了另外四样，机器和用法定了每一样现在的样子")

# ---------------- 第一层：八个药丸 ----------------
PW, PG, GG, PY, PH = 132, 8, 36, 104, 74
conds = [("C1", "发包带上指纹"), ("C2", "到的次序不保证"), ("C3", "延迟不可预知"),
         ("C4", "对方能收多少只有对方知道"), ("C5", "路上容量没人报"), ("C6", "两端只能靠包对齐状态"),
         ("C7", "进程不一定在场"), ("C8", "一台机器上很多程序")]
BRK = {"C4": ["对方能收多少", "只有对方知道"], "C6": ["两端只能靠包", "对齐状态"]}
px = []
for i, (cid, nm) in enumerate(conds):
    x = 30 + i * (PW + PG) + (GG - PG if i >= 6 else 0)
    px.append(x)
    col = "orange" if i < 6 else "blue"
    s.raw(f'<rect x="{x}" y="{PY}" width="{PW}" height="{PH}" rx="12" fill="url(#g-{col})" '
          f'stroke="{L.EDGE[col]}" stroke-width="1.4" filter="url(#sh)"/>')
    lines = [cid + "·"] + BRK.get(cid, L.wrap(nm, 12, PW - 16))
    y0 = PY + PH / 2 - (len(lines) - 1) * 8.5 + 4.5
    for j, ln in enumerate(lines):
        s.text(x + PW / 2, y0 + j * 17, ln, L.WHITE if j else L.LIGHT[col], 12, "middle", "bold" if j == 0 else None)
cx = [x + PW / 2 for x in px]
s.text((px[0] + px[5] + PW) / 2, 96, "来自网络", L.LIGHT["orange"], 12.5, "middle", "bold")
s.text((px[6] + px[7] + PW) / 2, 96, "来自操作系统", L.LIGHT["blue"], 12.5, "middle", "bold")

# ---------------- 第二层：三个底板 ----------------
PT, PHH = 282, 222
boards = [
    (30, 440, "换什么实现都在", "管包在路上会怎样；\n读过的四份实现里都有，数也相近", 264,
     ["03 留底稿", "07 重发的两条路", "08 拥塞窗口", "09 对方报的窗口", "10 要有定时器"], 2, 200, False),
    (486, 424, "跟着连接记录放在哪变", "记录在内核里才有；放在程序里的两份实现没有", 264,
     ["01 两个对象", "04 三个入口", "05 一把锁和待办队列", "06 握手时排队的两个地方"], 2, 192, True),
    (926, 244, "跟着协议和机器变", "凭什么认连接；机器多大、网卡多快", 150,
     ["02 包找连接记录", "11 小包合并和延迟确认", "12 网卡一侧的合并和拆分"], 1, 212, False),
]
for bx, bw, title, sub, wmax, cards, ncol, cw, strong in boards:
    stroke = L.EDGE["green"] if strong else "#4a566a"
    s.raw(f'<rect x="{bx}" y="{PT}" width="{bw}" height="{PHH}" rx="14" fill="#ffffff" fill-opacity="0.04" '
          f'stroke="{stroke}" stroke-width="{2.2 if strong else 1.3}"/>')
    s.text(bx + 16, PT + 26, title, L.WHITE, 14, weight="bold")
    for j, ln in enumerate(sub.split("\n") if "\n" in sub else L.wrap(sub, 12, wmax)):
        s.text(bx + 16, PT + 46 + j * 16, ln, L.GREY, 12)
    for k, t in enumerate(cards):
        r, c = divmod(k, ncol)
        x = bx + 16 + c * (cw + 8)
        y = PT + 78 + r * 46
        s.raw(f'<rect x="{x}" y="{y}" width="{cw}" height="36" rx="9" fill="url(#g-purple)" '
              f'stroke="{L.EDGE["purple"]}" stroke-width="1.3"/>')
        s.text(x + 12, y + 23, t, L.WHITE, 13)

# ---------------- 第一层到第二层的箭头 ----------------
bot = PY + PH
for i in range(5):
    s.vl(cx[i], bot, 198, color="orange", sw=2.4, head=False)
s.hl(cx[0], cx[4], 198, color="orange", sw=2.4, head=False)
s.flow(f"M {cx[2]} 198 V {PT - 2}", "orange", 4.5)
# 蓝色：重点
s.vl(cx[6], bot, 200, color="blue", sw=2.4, head=False)
x8 = px[7] + 118
s.vl(x8, bot, 200, color="blue", sw=2.4, head=False)
s.hl(cx[6], x8, 200, color="blue", sw=2.4, head=False)
xm = (cx[6] + x8) / 2
s.flow(f"M {xm} 200 V 234 H 860 V {PT - 2}", "blue", 4.5)
s.text(944, 224, "一个决定带出四样零件", L.LIGHT["green"], 13, "middle", "bold")
# 灰色虚线：C6、C8 到 02
s.flow(f"M {cx[5]} {bot} V 258 H 918 V 378 H 940", "grey" if False else "d", 1.8, dash="6,5")
s.flow(f"M {px[7] + 98} {bot} V 358", "d", 1.8, dash="6,5")

# ---------------- 第二层到第三层 ----------------
s.flow(f"M 60 {PT + PHH + 4} V 576", "w", 1.8)
s.text(76, 534, "每个零件现在的样子，在这条线上一次次改出来", L.GREY, 12.5)

# ---------------- 第三层：时间带 ----------------
BY = 582
s.raw(f'<rect x="30" y="{BY}" width="1140" height="26" rx="13" fill="url(#g-grey)" stroke="{L.EDGE["grey"]}" stroke-width="1.2"/>')
for tx in (44, 1156):
    s.raw(f'<circle cx="{tx}" cy="{BY + 13}" r="7" fill="{L.WHITE}"/>')
s.text(600, BY + 18, "之后的改动数了 63 行，34 行对不上八条", L.WHITE, 13, "middle", "bold")
for j, ln in enumerate(L.wrap("1992 年 Linux 0.98：十二个零件里已有九个", 13, 22 * 13)):
    s.text(30, BY + 40 + j * 18, ln, L.WHITE, 13)
s.text(1170, BY + 40, "今天的 7.0：骨架没有换", L.WHITE, 13, "end")
labs = ["CPU 变多", "网卡变快", "有人攻击", "程序的写法变了"]
ws = [L.tw(t, 12.5) + 24 for t in labs]
x = 600 - (sum(ws) + 12 * 3) / 2
for t, w in zip(labs, ws):
    s.pill(x, BY + 34, t, "red", w=w)
    x += w + 12

s.text(600, 694, "硬条件定了要有哪些零件；连接记录放在哪，定了另外四样；机器和用法定了每一样现在的样子",
       L.WHITE, 13, "middle")
s.save("07-overview.svg")
