#!/usr/bin/env python3
"""pics/06-b-diff.svg：§5 连接记录放在内核里，还是放在程序里：进程被杀的时候。左 Linux 的 TCP，右 QUIC（quiche），中间写 C7 在这里的变化。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "06-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

W, H = 1200, 832
s = L.Fig(W, H, "连接记录放在内核里，还是放在程序里：进程被杀的时候",
          "左边是 Linux 的 TCP，右边是 QUIC（quiche）；两栏上下对齐，中间一栏写 C7·进程不一定在场 在这里的变化")
GT = "#8a95a5"
PAD = 11
LT = L.LIGHT
LX, LW = 30, 470           # 左栏
MX, MW = 512, 176          # 中栏
RX, RW = 700, 470          # 右栏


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


def empty(x, y, w, h, title, lines=(), edge=None):
    card(x, y, w, h, "grey", title, lines, dashed=True, edge=edge)


def box(x, y, w, h, label, color="#4a566a", dashed=False, lcol=None):
    ds = ' stroke-dasharray="7,5"' if dashed else ""
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="#ffffff" fill-opacity="0.025" '
          f'stroke="{color}" stroke-width="1.5"{ds}/>')
    s.text(x + 16, y + 20, label, lcol or L.WHITE, 12.5, weight="bold")


def lab(x, y, t, c, anchor="start", size=11.5, weight=None):
    s.text(x, y, t, LT.get(c, c), size, anchor, weight)


def para(x, y, text, color, size=11.5, maxw=MW - 8, gap=15.5):
    ls = text.split('|') if '|' in text else L.wrap(text, size, maxw)
    for i, ln in enumerate(ls):
        s.text(x, y + i * gap, ln, color, size)
    return y + len(ls) * gap


s.pill(LX, 76, "Linux 的 TCP", "blue")
s.pill(MX + MW / 2, 76, "变了什么", "w", anchor="middle")
s.pill(RX, 76, "QUIC（quiche）", "orange")

# 行位置
P1, K1 = 106, 192             # 第一层：进程框、内核框 (各高 76)
P2, K2 = 292, 378             # 第二层
BH = 76
K2H = 100
T3 = 498                      # 第三层顶
T4 = 624                      # 第四层顶
for y in (282, 488, 612):
    s.raw(f'<path d="M 30 {y} H 1170" stroke="#2a3140" stroke-width="1" stroke-dasharray="4,5" fill="none"/>')

# ============================== 第一层：连接记录放在哪 ==============================
box(LX, P1, LW, BH, "程序进程", "#4080c0")
card(LX + 16, P1 + 28, 200, 42, "blue", "程序")
box(LX, K1, LW, BH, "内核", "#8040c0")
card(LX + 16, K1 + 28, 220, 42, "purple", "连接记录", ["struct tcp_sock"])
s.flow(f"M {LX + 80} {P1 + 70} V {K1 + 28}", "blue", 2.4)
lab(LX + 90, K1 - 5, "系统调用", "blue")

box(RX, P1, RW, BH, "程序进程", "#4080c0")
card(RX + 16, P1 + 28, 220, 42, "purple", "连接记录", ["Connection"])
card(RX + 252, P1 + 28, 200, 42, "blue", "程序的循环")
box(RX, K1, RW, BH, "内核", "#8040c0")
card(RX + 16, K1 + 28, 220, 42, "orange", "UDP socket")
empty(RX + 252, K1 + 28, 200, 42, "没有", ["内核里没有这条连接的记录"])

para(MX + 4, P1 + 20, "① 连接记录放在哪", L.WHITE, 12)
para(MX + 4, P1 + 44, "Linux：记录在内核里；|QUIC：记录在程序里", GT)

# ============================== 第二层：kill -9 ==============================
box(LX, P2, LW, BH, "程序进程：第 12 秒被 kill -9", "#c04040", dashed=True, lcol=LT["red"])
s.text(LX + 16, P2 + 54, "已经不存在了", GT, 12)
box(LX, K2, LW, K2H, "内核", "#8040c0")
card(LX + 16, K2 + 34, 300, 56, "purple", "连接记录原样保持", ["还在内核里：FIN-WAIT-1，发送队列 15 字节"])
s.pill(LX + LW - 12, K2 + 7, "记录还在", "green", anchor="end")

box(RX, P2, RW, BH, "程序进程：第 12 秒被 kill -9", "#c04040", dashed=True, lcol=LT["red"])
empty(RX + 16, P2 + 28, 220, 42, "没有了", ["连接记录：Connection"], edge=L.EDGE["red"])
box(RX, K2, RW, K2H, "内核", "#8040c0")
empty(RX + 16, K2 + 34, 300, 56, "UDP socket 也没了", ["随进程一起没了（ss -uanp 空）"], edge=L.EDGE["red"])

# 中栏：C7
s.raw(f'<rect x="{MX}" y="{P2 - 2}" width="{MW}" height="46" rx="10" fill="#ffffff" fill-opacity="0.07" stroke="#c4cedc" stroke-width="1.5"/>')
s.text(MX + MW / 2, P2 + 17, "C7·进程不一定", L.WHITE, 13, "middle", "bold")
s.text(MX + MW / 2, P2 + 35, "在场", L.WHITE, 13, "middle", "bold")
y = para(MX + 4, P2 + 62, "② 进程被杀的时候", L.WHITE, 12)
y = para(MX + 4, y + 6, "Linux：记录在内核里，|进程死了它还在", LT["blue"])
y = para(MX + 4, y + 6, "QUIC（quiche）没有去满足它：|程序不跑，连接就不动", LT["orange"])

# ============================== 第三层：杀进程以后，client 网卡上的包 ==============================
lab(LX, T3 + 2, "client 网卡上，杀进程之后、恢复转发之前", GT)
for i, (t, x) in enumerate([("第 13.31 秒", 0), ("第 16.57 秒", 108), ("第 23.48 秒", 216)]):
    card(LX + x, T3 + 14, 100, 50, "orange", t, ["内核接着重发"], tsize=12)
lab(LX + 336, T3 + 46, "3 个包", "orange", size=16, weight="bold")
s.text(LX, T3 + 86, "第二遍：第 13.33、16.60、23.38 秒", L.GREY, 11.5)
lab(RX, T3 + 2, "client 网卡上，杀进程之后、恢复转发之前", GT)
s.flow(f"M {RX} {T3 + 40} H {RX + 320}", "d", 1.8, dash="6,5")
for i in range(4):
    s.raw(f'<path d="M {RX + 40 + i * 80} {T3 + 34} V {T3 + 46}" stroke="{L.DIM}" stroke-width="1.4"/>')
lab(RX + 6, T3 + 31, "一个包也没有", GT, size=12)
lab(RX + 336, T3 + 46, "0 个包", "red", size=16, weight="bold")
s.text(RX, T3 + 86, "两遍都是", L.GREY, 11.5)
para(MX + 4, T3 + 14, "③ 杀了以后的包", L.WHITE, 12)
para(MX + 4, T3 + 38, "Linux：内核替走了的|程序接着发|QUIC（quiche）：|没有谁再发", GT)

# ============================== 第四层：第 30 秒恢复转发以后 ==============================
lab(LX, T4 + 2, "第 30 秒恢复转发以后", GT)
card(LX, T4 + 12, 110, 40, "orange", "client 网卡", tsize=12)
s.flow(f"M {LX + 112} {T4 + 32} H {LX + 214}", "orange", 2.6)
lab(LX + 163, T4 + 24, "重发的包送到", "orange", "middle")
card(LX + 216, T4 + 12, 90, 40, "blue", "server", tsize=12)
lab(LX + 322, T4 + 40, "6.78 秒", "blue", size=17, weight="bold")
para(LX, T4 + 74, "从恢复转发到服务端读到 14 字节；第二遍 6.68 秒；第一篇 S09 量到 6.74 秒", L.GREY, 11.5, maxw=LW)

lab(RX, T4 + 2, "第 30 秒恢复转发以后", GT)
card(RX, T4 + 12, 110, 40, "orange", "client 网卡", tsize=12)
s.flow(f"M {RX + 112} {T4 + 32} H {RX + 214}", "d", 1.8, dash="6,5")
lab(RX + 163, T4 + 24, "没有包出来", GT, "middle")
card(RX + 216, T4 + 12, 90, 40, "blue", "server", tsize=12)
lab(RX + 322, T4 + 40, "第 59.02 秒", "red", size=17, weight="bold")
y = para(RX, T4 + 74, "服务端因空闲超时结束连接（timed_out=true），读到 0 字节；两遍都是 59.02 秒", L.GREY, 11.5, maxw=RW)
para(RX, y + 6, "空闲超时 60 秒是实验程序自己设的。quiche 库的默认是不限时，示例服务端 5000 毫秒，"
     "命令行程序 30000 毫秒。超时从最后一次收到包算起，所以是第 59 秒。", GT, 11.5, maxw=RW)

para(MX + 4, T4 + 14, "④ 恢复转发以后", L.WHITE, 12)
y = para(MX + 4, T4 + 38, "进程不在，连接就不动", LT["orange"])
para(MX + 4, y + 6, "暂停进程（kill -STOP）|也一样：恢复转发后|5 秒 kill -CONT，|数据 5.02 秒后送到|（第二遍 5.11 秒）", GT)

# ============================== 最下面两行 ==============================
fy = T4 + 168
s.text(600, fy + 10, "连接记录在内核里，进程死了内核接着发；连接记录在程序里，进程死了，连 UDP socket 都没有了，对方只能等空闲超时。",
       L.WHITE, 13, "middle")
s.save("06-b-diff.svg")
