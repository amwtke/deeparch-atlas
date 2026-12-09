#!/usr/bin/env python3
"""pics/06-overview.svg：§1 概览图，四份实现的连接记录各放在哪一层。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "06-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

W, H = 1200, 706
s = L.Fig(W, H, "四份实现，连接记录各放在哪", "紫色卡片是连接记录；看它和程序在不在同一层")
GREYT = "#8a95a5"
CW = 258
XS = [90, 360, 648, 918]          # 四栏左边 x
CX = 10                            # 卡片相对栏左边的偏移
CWD = 200                          # 卡片宽
ARR = 226                          # 右侧竖箭头的相对 x
TOP = 146
CK = 292                           # 连接记录卡片顶
NICY = 528


def board(x, y, h, label=None, color="#4a566a"):
    s.raw(f'<rect x="{x}" y="{y}" width="{CW}" height="{h}" rx="14" fill="#ffffff" fill-opacity="0.03" '
          f'stroke="{color}" stroke-width="1.4"/>')
    if label:
        s.text(x + 14, y + 22, label, L.WHITE, 12.5, weight="bold")


def empty(x, y, w, h, text):
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" fill="#ffffff" fill-opacity="0.03" '
          f'stroke="#7a8595" stroke-width="1.5" stroke-dasharray="7,5"/>')
    s.text(x + w / 2, y + h / 2 + 4.5, text, GREYT, 12, "middle")


def syscall(x, y):
    s.raw(f'<line x1="{x}" y1="{y}" x2="{x + CW}" y2="{y}" stroke="#8a95a5" stroke-width="1.3" stroke-dasharray="7,5"/>')
    w = L.tw("系统调用", 12) + 14
    s.raw(f'<rect x="{x + CW / 2 - w / 2}" y="{y - 10}" width="{w}" height="20" fill="#0a0c10"/>')
    s.text(x + CW / 2, y + 4.5, "系统调用", "#c4cedc", 12, "middle")


def lock_icon(x, y):
    s.raw(f'<path d="M {x + 3} {y + 6} V {y + 3} a 4 4 0 0 1 8 0 V {y + 6}" fill="none" stroke="{L.LIGHT["purple"]}" stroke-width="1.8"/>')
    s.raw(f'<rect x="{x}" y="{y + 6}" width="14" height="10" rx="2" fill="{L.LIGHT["purple"]}"/>')


def cluster(x, rec_sub, timer, lock):
    """连接记录 + 锁行 + 定时器，位置各栏一致。lock=None 画空框，timer=None 画空框。"""
    s.card(x + CX, CK, CWD, 72, "purple", "连接记录", [rec_sub])
    if lock:
        lock_icon(x + 14, CK + 85)
        s.slots(x + 40, CK + 88, "ppp", size=13, gap=4)
        s.text(x + 106, CK + 100, lock, L.LIGHT["purple"], 12)
    else:
        empty(x + CX, CK + 82, CWD, 28, "没有锁、没有待办队列")
    if timer[0]:
        s.card(x + CX, CK + 124, CWD, 58, "red", "定时器", [timer[0]])
    else:
        empty(x + CX, CK + 124, CWD, 58, timer[1])


# 药丸和两组说明
for i, name in enumerate(["Linux 的 TCP", "lxin/quic（QUIC）", "lwIP（TCP）", "quiche（QUIC）"]):
    s.pill(XS[i] + CW / 2, 112, name, "purple" if i < 2 else "blue", anchor="middle", size=13)
s.text((XS[0] + XS[1] + CW) / 2, 100, "连接记录在内核里，和程序分开", L.WHITE, 12.5, "middle", "bold")
s.text((XS[2] + XS[3] + CW) / 2, 100, "连接记录和程序在一起", L.WHITE, 12.5, "middle", "bold")
s.raw('<line x1="633" y1="92" x2="633" y2="640" stroke="#2a303b" stroke-width="1" stroke-dasharray="3,5"/>')

# 层名
for name, y in (("程序", 190), ("协议栈", 380), ("网卡 / UDP", 556)):
    s.text(80, y, name, L.GREY, 12.5, "end", "bold")

# ---------- 栏 1、2：内核里的连接记录 ----------
specs = [
    ("tcp_sock", "网卡", "软中断里收包", "每条连接自己的"),
    ("quic_sock", "内核的 UDP", "软中断里，UDP 的收包钩子", "每条连接五个"),
]
for i, (st, nic, lab, tm) in enumerate(specs):
    x = XS[i]
    board(x, TOP, 86)
    s.card(x + CX, TOP + 14, CWD, 58, "blue", "程序", ["用户态进程"])
    syscall(x, 246)
    board(x, 260, 324, "内核")
    cluster(x, f"struct {st}", (tm, None), "锁、待办队列")
    s.text(x + CX, 518, lab, L.LIGHT["orange"], 11.5)
    s.card(x + CX, NICY, CWD, 44, "orange", nic)
    s.flow(f"M {x + CX + CWD} {NICY + 22} H {x + ARR} V {CK + 36} H {x + CX + CWD}", "orange", 2.4)

# ---------- 栏 3：lwIP ----------
x = XS[2]
board(x, TOP, 334, "同一个线程")
s.card(x + CX, 178, CWD, 44, "blue", "程序登记的函数")
cluster(x, "struct tcp_pcb", ("全机一个滴答", None), None)
s.flow(f"M {x + 30} {CK - 6} V 228", "blue", 2.4)
s.text(x + 44, 264, "包到了直接调", L.LIGHT["blue"], 12)
board(x, 504, 80)
s.card(x + CX, NICY, CWD, 44, "orange", "网卡驱动")
s.flow(f"M {x + CX + CWD} {NICY + 22} H {x + ARR} V {CK + 36} H {x + CX + CWD}", "orange", 2.4)

# ---------- 栏 4：quiche ----------
x = XS[3]
board(x, TOP, 334, "程序的进程")
s.card(x + CX, 178, CWD, 44, "blue", "程序的循环")
cluster(x, "Connection", (None, "库不设定时器"), None)
s.flow(f"M {x + 30} {CK - 6} V 228", "blue", 2.4)
s.flow(f"M {x + 44} 228 V {CK - 6}", "blue", 2.4)
s.text(x + 58, 252, "程序来调", L.LIGHT["blue"], 12)
s.text(x + 58, 269, "recv、send、on_timeout", L.LIGHT["blue"], 12)
syscall(x, 492)
board(x, 504, 80, None)
s.text(x + 14, 522, "内核", L.WHITE, 12.5, weight="bold")
s.text(x + 218, 522, "程序自己读出来", L.LIGHT["orange"], 11.5, "end")
s.card(x + CX, NICY, CWD, 44, "orange", "内核的 UDP socket", size=13.5)
s.flow(f"M {x + CX + CWD} {NICY + 22} H {x + ARR} V 200 H {x + CX + CWD}", "orange", 2.4)

# 每栏最下面一行
notes = ["第五篇读过、改过、跑过；这一篇跑了两个对照实验", "只读源码，没有跑", "只读源码，没有跑",
         "读规范和源码，跑了两个实验"]
for i, t in enumerate(notes):
    for j, ln in enumerate(L.wrap(t, 12, CW - 16)):
        s.text(XS[i] + CX, 614 + j * 17, ln, GREYT, 12)

s.text(W / 2, 674, "连接记录和程序分开的两份都有锁和待办队列；在一起的两份都没有。", L.LIGHT["green"], 14, "middle", "bold")
s.save("06-overview.svg")
