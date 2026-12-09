#!/usr/bin/env python3
"""pics/07-placement.svg：§6.2 连接记录放在哪，决定有没有锁和待办队列；下面附断网杀进程的实验。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "07-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

W, H = 1200, 990
s = L.Fig(W, H, "连接记录放在哪，决定有没有锁和待办队列",
          "左边记录在内核里，右边记录在程序里；下面是断网时杀掉进程以后两边各发生了什么")
GT = "#8a95a5"
PAD = 11
LT = L.LIGHT
LX, LW = 24, 456
MX, MW = 490, 220
RX, RW = 720, 456


def card(x, y, w, h, color, title, lines=(), tsize=13, lsize=11.5, dashed=False, edge=None):
    inner = w - 2 * PAD
    if dashed:
        s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="#ffffff" fill-opacity="0.025" '
              f'stroke="{edge or "#7a8595"}" stroke-width="1.5" stroke-dasharray="7,5"/>')
    else:
        s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="url(#g-{color})" '
              f'stroke="{L.EDGE[color]}" stroke-width="1.4" filter="url(#sh)"/>')
    cy = y + 21
    for ln in L.wrap(title, tsize, inner):
        s.text(x + PAD, cy, ln, "#c4cedc" if dashed else L.WHITE, tsize, weight="bold")
        cy += tsize + 3
    cy += 1
    for txt in lines:
        for ln in L.wrap(txt, lsize, inner):
            s.text(x + PAD, cy, ln, GT if dashed else L.GREY, lsize)
            cy += 15.5
    if cy - 11 > y + h:
        print(f"警告：放不下 {title} 底 {cy - 11:.0f} > {y + h}")


def box(x, y, w, h, label, color="#4a566a"):
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="#ffffff" fill-opacity="0.025" '
          f'stroke="{color}" stroke-width="1.5"/>')
    s.text(x + 16, y + 20, label, L.WHITE, 12.5, weight="bold")


def lab(x, y, t, c, anchor="start", size=11.5, weight=None):
    s.text(x, y, t, LT.get(c, c), size, anchor, weight)


def dline(y, x1, x2, label, lx, anchor="start"):
    s.raw(f'<path d="M {x1} {y} H {x2}" stroke="#7a8595" stroke-width="1.6" stroke-dasharray="7,5" fill="none"/>')
    s.text(lx, y - 4, label, L.GREY, 11.5, anchor)


s.pill(LX, 74, "Linux 的 TCP：连接记录在内核里", "blue", w=LW)
s.pill(RX, 74, "QUIC（quiche）：连接记录在程序的进程里", "orange", w=RW)

CW = 424                    # 程序卡 / 程序的循环 宽
PY, RY = 138, 256           # 程序卡 y；连接记录 y
BAR = 166                   # 竖箭头 x 偏移
# ---------------- 第一、二行 ----------------
# 左
card(LX + 16, PY, CW, 52, "blue", "程序", ["用户态进程"])
dline(206, LX, LX + LW, "系统调用", LX + LW - 6, "end")
box(LX, 214, LW, 110, "内核", "#8040c0")
card(LX + 66, RY, 200, 52, "purple", "连接记录", ["struct tcp_sock"])
# 右
box(RX, 106, RW, 218, "程序的进程", "#4080c0")
card(RX + 16, PY, CW, 52, "blue", "程序的循环", ["等包、读包、交给连接、发包"])
card(RX + 66, RY, 200, 52, "purple", "连接记录", ["Connection"])

# ---------------- 第三行：谁会改它 ----------------
s.flow(f"M {LX + BAR} 190 V 254", "blue", 2.6)
lab(LX + BAR + 10, 232, "程序的系统调用", "blue")
s.flow(f"M {LX + BAR} 378 V 311", "orange", 2.6)
lab(LX + BAR + 10, 352, "收包的软中断", "orange")
s.raw(f'<circle cx="{LX + 266}" cy="{RY + 26}" r="10" fill="#5f1e1e" stroke="{L.EDGE["red"]}" stroke-width="1.6"/>')
s.text(LX + 266, RY + 31, "!", LT["red"], 14, "middle", "bold")
s.flow(f"M {RX + BAR} 190 V 254", "blue", 2.6)
lab(RX + BAR + 10, 232, "只有这一个循环", "blue")

# ---------------- 第四行：锁和待办队列 ----------------
R4 = 396
s.raw(f'<rect x="{LX + 16}" y="{R4}" width="84" height="64" rx="10" fill="url(#g-purple)" stroke="{L.EDGE["purple"]}" stroke-width="1.4" filter="url(#sh)"/>')
lx0 = LX + 58
s.raw(f'<path d="M {lx0 - 7} {R4 + 24} V {R4 + 19} a 7 7 0 0 1 14 0 V {R4 + 24}" fill="none" stroke="{LT["purple"]}" stroke-width="2"/>')
s.raw(f'<rect x="{lx0 - 11}" y="{R4 + 24}" width="22" height="15" rx="3" fill="{LT["purple"]}"/>')
s.text(lx0, R4 + 56, "一把锁", L.WHITE, 12, "middle", "bold")
card(LX + 112, R4, 288, 64, "purple", "待办队列", ["程序占着时，包先放这里"])
s.slots(LX + 232, R4 + 9, "ppp.", 15, 4)
# 右：同样大小的空框(覆盖锁 + 队列)
card(RX + 16, R4, 384, 64, "grey", "没有", ["库里一把锁也没有"], dashed=True)

# ---------------- 第五行：包到的时候程序正忙 ----------------
R5 = 520
card(LX + 16, R5, 190, 52, "orange", "网卡")
s.flow(f"M {LX + 150} {R5} V {R4 + 66}", "orange", 2.6)
lab(LX + 160, R5 - 22, "进这条连接的待办队列", "orange")
dline(486, RX, RX + RW, "系统调用", RX + 6)
box(RX, 494, RW, 104, "内核", "#8040c0")
card(RX + 16, R5, 190, 52, "orange", "内核的 UDP socket")
e = s.slots(RX + 226, R5 + 6, "aaa.", 15, 4)
lab(RX + 226, R5 + 44, "UDP 的接收队列", "orange")
s.flow(f"M {e + 4} {R5 + 13} H {RX + 424} V 192", "orange", 2.6)
lab(RX + 414, 372, "程序这一圈做完，再来读", "orange", "end")

# ---------------- 中间窄栏：重点 ----------------
CY0, CH = 326, 146
s.raw(f'<rect x="{MX}" y="{CY0}" width="{MW}" height="{CH}" rx="12" fill="#1e5f3a" fill-opacity="0.18" '
      f'stroke="{L.EDGE["green"]}" stroke-width="2.4" filter="url(#sh)"/>')
s.text(MX + MW / 2, CY0 + 24, "同一时刻有几处会改它", L.WHITE, 13, "middle", "bold")
s.flow(f"M {MX + 120} {CY0 + 46} H {MX + 16}", "w", 2.2)
s.text(MX + 16, CY0 + 66, "两处，所以要锁、", L.WHITE, 12.5)
s.text(MX + 16, CY0 + 82, "要待办队列", L.WHITE, 12.5)
s.flow(f"M {MX + 100} {CY0 + 102} H {MX + MW - 16}", "w", 2.2)
s.text(MX + 16, CY0 + 122, "一处，所以都不要", L.WHITE, 12.5)

# ---------------- 下半部：实验 ----------------
TY = 614
s.raw(f'<rect x="24" y="{TY}" width="1152" height="262" rx="14" fill="#ffffff" fill-opacity="0.025" stroke="#4a566a" stroke-width="1.5"/>')
s.text(42, TY + 26, "实验：先断网，写 14 个字节，杀掉客户端进程，再恢复网络", L.WHITE, 13.5, weight="bold")
XT = [150, 330, 510, 690]
names = ["断网", "写 14 字节", "杀掉进程", "恢复网络"]
LY1, LY2 = TY + 112, TY + 202
for x, n in zip(XT, names):
    s.text(x, TY + 56, n, L.WHITE, 12.5, "middle", "bold")
    s.raw(f'<path d="M {x} {TY + 66} V {LY2 + 12}" stroke="#2a3140" stroke-width="1" stroke-dasharray="4,5"/>')
s.pill(40, LY1 - 12, "TCP", "blue", w=60)
s.pill(40, LY2 - 12, "QUIC", "orange", w=60)
# TCP 行
s.hl(110, 1160, LY1, color="d", sw=1.8, head=False)
s.hl(110, 850, LY1, color="w", sw=2, head=False)
for x in XT + [850]:
    s.raw(f'<circle cx="{x}" cy="{LY1}" r="5" fill="#c4cedc"/>')
for x in (545, 595, 645):
    s.raw(f'<rect x="{x - 11}" y="{LY1 - 24}" width="22" height="14" rx="3" fill="url(#g-orange)" stroke="{L.EDGE["orange"]}" stroke-width="1.3"/>')
lab(600, LY1 + 24, "内核又发了 3 个包", "orange", "middle", 12.5)
s.text(866, LY1 - 4, "6.78 秒后，", LT["green"], 16, weight="bold")
s.text(866, LY1 + 17, "对方读到 14 个字节", LT["green"], 16, weight="bold")
# QUIC 行
s.hl(110, 510, LY2, color="w", sw=2, head=False)
s.hl(510, 690, LY2, color="d", sw=1.8, dash="6,5", head=False)
s.hl(690, 1160, LY2, color="d", sw=1.8, head=False)
for x in XT:
    s.raw(f'<circle cx="{x}" cy="{LY2}" r="5" fill="#c4cedc"/>')
s.raw(f'<path d="M 1160 {LY2 - 10} V {LY2 + 10}" stroke="{L.EDGE["red"]}" stroke-width="3"/>')
lab(600, LY2 - 12, "0 个包", "red", "middle", 15, "bold")
s.text(706, LY2 - 12, "对方没有读到", L.WHITE, 12.5)
lab(1150, LY2 - 12, "60 秒空闲超时，对方才结束这条连接", "red", "end", 15, "bold")
s.text(1150, LY2 + 24, "60 秒是实验程序自己设的", L.GREY, 12, "end")

# ---------------- 带子下面两行 ----------------
def notes(x, text):
    ys = 898
    for ln in L.wrap(text, 12.5, 22 * 12.5 + 14):
        s.text(x, ys, ln, L.GREY, 12.5)
        ys += 18
notes(30, "lxin/quic：同一个 QUIC 协议，记录搬进内核，锁和待办队列都回来了（只读了源码）")
notes(RX - 100, "tokio-quiche：用多个任务时，一条连接只归一个任务；每条连接多一个 2048 个包的队列")
s.text(600, 960, "要不要锁和队列，看的是同一时刻有几处会改这份记录。", L.WHITE, 14, "middle", "bold")
s.save("07-placement.svg")
