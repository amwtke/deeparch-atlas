#!/usr/bin/env python3
"""pics/05-08-cwnd-path.svg：§12 一个包出门之前，拥塞窗口在哪一步拦它（源码里的那条路）。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "05-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

W, H = 1200, 966
s = L.Fig(W, H, "§12 一个包出门之前，拥塞窗口在哪一步拦它",
          "上半是新数据从程序走到线上，要过三道检查；下半是确认回来以后窗口怎么变，以及重发那条路；红色的是这次改的那一问")

REDB, REDT = "#e05050", "#ffb0b0"
PAD = 12


def blk(x, y, w, color, items, h=None, tag=None, bw=1.4):
    """渐变卡片。items: ('t',标题) ('b',白话) ('f',函数名) ('g',灰小字) ('r',红字) ('sp',留白)。返回底边 y。"""
    inner = w - 2 * PAD
    out, cy = [], y + 26
    for kind, txt in items:
        if kind == "sp":
            cy += txt
            continue
        size = {"t": 14, "b": 12, "f": 11.5, "g": 11.5, "r": 12}[kind]
        col = {"t": L.WHITE, "b": L.GREY, "f": L.LIGHT.get(color, L.GREY) if color != "grey" else "#c4cedc",
               "g": "#8a95a5", "r": REDT}[kind]
        wt = "bold" if kind in ("t",) else None
        gap = {"t": 21, "b": 18, "f": 16, "g": 16, "r": 18}[kind]
        for ln in L.wrap(txt, size, inner):
            out.append((cy, ln, col, size, wt))
            cy += gap
    hh = max(h or 0, cy - y + 4)
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{hh}" rx="11" fill="url(#g-{color})" '
          f'stroke="{L.EDGE[color]}" stroke-width="{bw}" filter="url(#sh)"/>')
    for ty, ln, col, size, wt in out:
        s.text(x + PAD, ty, ln, col, size, weight=wt)
    if tag:
        s.tag(x + w - 8, y, tag, "del")
    return y + hh


def mini(x, y, w, h, color, text, size=12.5):
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="7" fill="url(#g-{color})" stroke="{L.EDGE[color]}" stroke-width="1.2"/>')
    s.text(x + w / 2, y + h / 2 + 4.5, text, L.WHITE, size, "middle", "bold")


# ================= 上半 =================
TOP_Y = 84
CY = 160
TH = 176
s.panel(20, TOP_Y, 1160, 350, "程序（系统调用里）", strong=True)
s.text(190, TOP_Y + 24, "确认回来时，同一条推送路也会走一次", L.DIM, 12.5)

c1x, c1w = 40, 116
c2x, c2w = 180, 204
c3x, c3w = 408, 226
c4x, c4w = 666, 190
c5x, c5w = 888, 196
ox, ow = 1104, 62

# 1 程序
blk(c1x, CY, c1w, "blue", [("t", "程序 send"), ("g", "系统调用"), ("sp", 4), ("b", "数据先放进发送队列")], h=100)
s.badge(c1x + 6, CY + 2, 1, "blue", r=11)
# 发送队列(一格一格)
qy = CY + 132
s.raw(f'<rect x="{c1x}" y="{qy}" width="{c1w}" height="70" rx="9" fill="url(#g-purple)" stroke="{L.EDGE["purple"]}" stroke-width="1.3"/>')
s.text(c1x + 12, qy + 22, "发送队列", L.WHITE, 13, weight="bold")
s.slots(c1x + 12, qy + 38, "pppppp", 11, 3)
s.vl(c1x + c1w / 2, CY + 101, qy - 2, color="blue", sw=2.2)

# 2 往下推
blk(c2x, CY, c2w, "blue", [("t", "把数据往下推"), ("f", "tcp_push"), ("g", "tcp.c:751"), ("sp", 4),
                           ("f", "tcp_write_xmit"), ("g", "tcp_output.c:2966"), ("sp", 6),
                           ("b", "每次从发送队列头取一个包，发之前过下面三道")], h=TH)
s.badge(c2x + 6, CY + 2, 2, "blue", r=11)

# 3 拥塞窗口（被改）
s.raw(f'<rect x="{c3x - 5}" y="{CY - 5}" width="{c3w + 10}" height="{TH + 10}" rx="13" fill="{REDB}" fill-opacity="0.22"/>')
blk(c3x, CY, c3w, "red", [("t", "第一道：拥塞窗口"), ("f", "tcp_cwnd_test"), ("g", "tcp_output.c:2303，3011 行调用"), ("sp", 6),
                          ("b", "在途包数不小于 snd_cwnd，就返回 0，停"), ("sp", 6),
                          ("r", "改的判断：非初始命名空间里，额度直接等于 max_segs，不比")], h=TH, bw=3)
s.badge(c3x + 6, CY + 2, 3, "red", r=11)
s.tag(c3x + c3w - 6, CY, "这次改的", "del")

# 4 对方窗口
blk(c4x, CY, c4w, "green", [("t", "第二道：对方窗口"), ("f", "tcp_snd_wnd_test"), ("g", "tcp_output.c:3026"), ("sp", 6),
                            ("b", "放不下就停"), ("sp", 6), ("g", "读字段 snd_wnd")], h=TH)
s.badge(c4x + 6, CY + 2, 4, "green", r=11)

# 5 大包要不要等
blk(c5x, CY, c5w, "orange", [("t", "第三道：大包再等？"), ("f", "tcp_tso_should_defer"), ("g", "tcp_output.c:2431"), ("sp", 6),
                             ("b", "补丁第二处：开头加 goto send_now，非初始命名空间里直接放行"), ("sp", 4),
                             ("b", "里面有断言 BUG_ON，要求窗口大于在途数（2459 行）")], h=TH)
s.badge(c5x + 6, CY + 2, 5, "orange", r=11)

# 发出去
mini(ox, CY + 90, ow, 40, "green", "发出去", 12)

# 主路箭头
my = CY + 62
s.hl(c1x + c1w + 1, c2x - 2, my, color="blue", sw=2.6)
s.hl(c2x + c2w + 1, c3x - 6, my, color="blue", sw=2.6)
s.hl(c3x + c3w + 6, c4x - 2, my, color="blue", sw=2.6)
s.text((c3x + c3w + c4x) / 2, my - 8, "过了", L.LIGHT["blue"], 12, "middle", "bold")
s.hl(c4x + c4w + 1, c5x - 2, my, color="blue", sw=2.6)
s.text((c4x + c4w + c5x) / 2, my - 8, "过了", L.LIGHT["blue"], 12, "middle", "bold")
s.hl(c5x + c5w + 1, ox - 2, CY + 110, color="green", sw=2.6)
# 发送队列 -> 卡片 2（紫）
s.flow(f"M {c1x + c1w + 1} {qy + 35} H {c2x - 2}", color="purple", sw=2.2)

# 红色虚线弧：绕过 3 直接连到 4
ay = CY - 26
s.flow(f"M {c3x + 40} {CY - 6} V {ay} H {c4x + 60} V {CY - 3}", color="red", sw=2.4, dash="7,5")
s.text((c3x + 40 + c4x + 60) / 2, ay - 8, "改过的内核：非初始命名空间不比", REDT, 12, "middle", "bold")

# 停
sx, sw_ = 470, 380
sy = CY + TH + 36
s.raw(f'<rect x="{sx}" y="{sy}" width="{sw_}" height="40" rx="9" fill="url(#g-grey)" stroke="{L.EDGE["grey"]}" stroke-width="1.3"/>')
s.text(sx + sw_ / 2, sy + 25, "停，等确认回来再发", L.WHITE, 13, "middle", "bold")
for cx_ in (c3x + c3w / 2 - 40, c4x + c4w / 2):
    s.vl(cx_, CY + TH + 1, sy - 2, color="red", sw=2.4)
    s.text(cx_ + 10, CY + TH + 22, "没过", REDT, 12, weight="bold")

# ================= 下半 =================
LOW = 448
s.panel(20, LOW, 1160, 262, "软中断（包到的时候）", strong=True)
RY = LOW + 96
RH = 150
c7x, c7w = 40, 270
c6x, c6w = 380, 300
c8x, c8w = 760, 400

b7 = blk(c7x, RY, c7w, "blue", [("t", "涨不涨，看有没有被卡住"), ("f", "cubic"), ("g", "tcp_cubic.c:329"), ("sp", 4),
                                ("b", "窗口没被卡住过就不涨")], h=RH)
s.badge(c7x + 6, RY + 2, 7, "blue", r=11)
b6 = blk(c6x, RY, c6w, "blue", [("t", "确认回来，改窗口"), ("f", "tcp_cong_control"), ("g", "tcp_input.c:3858"), ("sp", 4),
                                ("b", "丢包恢复或通知过拥塞：按比例减"), ("g", "tcp_cwnd_reduction"), ("sp", 4),
                                ("b", "否则调算法的涨"), ("g", "tcp_cong_avoid")], h=RH)
s.badge(c6x + 6, RY + 2, 6, "blue", r=11)
b8 = blk(c8x, RY, c8w, "grey", [("t", "重发：自己也比一次窗口"), ("f", "tcp_xmit_retransmit_queue"), ("g", "tcp_output.c:3727"), ("sp", 4),
                                ("b", "snd_cwnd 减在途数不到 1 就停（3753 行）")], h=RH)
s.badge(c8x + 6, RY + 2, 8, "grey", r=11)
# 灰色标签：这次没改
tw_ = L.tw("这次没改", 11.5) + 14
s.raw(f'<rect x="{c8x + c8w - 8 - tw_:.1f}" y="{RY - 10}" width="{tw_:.1f}" height="19" rx="9.5" fill="#2a303b" stroke="#7a8595" stroke-width="1.2"/>')
s.text(c8x + c8w - 8 - tw_ / 2, RY + 3.5, "这次没改", "#c4cedc", 11.5, "middle", "bold")

# 箭头：停 -> 确认回来（灰虚线）
s.flow(f"M {sx + 150} {sy + 41} V {RY - 2}", color="d", sw=2.2, dash="6,5")
s.text(sx + 160, RY - 26, "确认回来", L.GREY, 12)
# 6 -> 7 / 6 -> 8（橙）
s.hl(c6x - 2, c7x + c7w + 2, RY + 76, color="orange", sw=2.4)
s.text((c6x + c7x + c7w) / 2, RY + 64, "问它涨不涨", L.LIGHT["orange"], 11.5, "middle")
s.hl(c6x + c6w + 1, c8x - 2, RY + 76, color="orange", sw=2.4)
s.text((c6x + c6w + c8x) / 2, RY + 64, "发现丢了", L.LIGHT["orange"], 11.5, "middle")
# 3 -> 7：发完以后记下
px_ = c3x + 22
hy_ = LOW + 74
s.flow(f"M {px_} {CY + TH + 1} V {hy_} H {c7x + 140} V {RY - 2}", color="blue", sw=2.2, dash="6,5")
for i, ln in enumerate(["发完以后记下：在途数到了窗口，", "就记 is_cwnd_limited（tcp_output.c:3085）"]):
    s.text(60, LOW + 42 + i * 16, ln, L.LIGHT["blue"], 11.5)

# ================= 字段 =================
FY = LOW + 262 + 12
s.panel(20, FY, 1160, 176, "连接记录里的字段", strong=True)
BY = FY + 40
BH = 120


def field(x, w, name, lines, used):
    s.raw(f'<rect x="{x}" y="{BY}" width="{w}" height="{BH}" rx="8" fill="url(#g-purple)" stroke="{L.EDGE["purple"]}" stroke-width="1.2"/>')
    s.text(x + 10, BY + 21, name, L.WHITE, 12.5, weight="bold")
    for i, ln in enumerate(lines):
        s.text(x + 10, BY + 40 + i * 16, ln, L.GREY, 11.5)
    s.text(x + 10, BY + BH - 7, used, L.LIGHT["purple"], 11.5)


f1x, f1w = 40, 270
field(f1x, f1w, "is_cwnd_limited", ["最近有没有被卡住"], "卡片 3 发完后记，卡片 7 读")
f2x, f2w = 380, 140
field(f2x, f2w, "icsk_ca_state", ["当前状态"], "卡片 5、6 用")
f3x, f3w = 540, 150
field(f3x, f3w, "snd_cwnd", ["拥塞窗口，单位", "是包，起步 10"], "卡片 3、6 用")
f4x, f4w = 710, 130
field(f4x, f4w, "snd_wnd", ["对方窗口"], "卡片 4 用")
f5x, f5w = 860, 300
field(f5x, f5w, "在途包数", [], "卡片 3、8 用")
for i, nm in enumerate(["packets_out", "sacked_out", "lost_out", "retrans_out"]):
    s.text(f5x + 100 + (i % 2) * 100, BY + 21 + (i // 2) * 16, nm, L.WHITE, 11.5)
s.text(f5x + 10, BY + 58, "= packets_out 减（sacked_out", L.GREY, 11.5)
s.text(f5x + 10, BY + 74, "加 lost_out）加 retrans_out", L.GREY, 11.5)
s.text(f5x + 10, BY + 92, "include/net/tcp.h:1453", "#8a95a5", 11.5)
# 细线：字段 -> 下半卡片
def up(x, y1, y2):
    s.flow(f"M {x} {y1} V {y2}", color="purple", sw=1.4, dash="3,3")
up(f1x + 135, BY - 1, RY + RH + 2)
up(f2x + 70, BY - 1, RY + RH + 2)
up(f3x + 75, BY - 1, RY + RH + 2)
up(f5x + 150, BY - 1, RY + RH + 2)

# 角落小字
cy_ = FY + 176 + 24
s.text(40, cy_, "C5·路上容量没人报：窗口的数是发送方自己试出来的。", L.GREY, 12)
s.text(1160, cy_, "窗口是每条连接各存一个，机器上没有统一的额度（C8·一台机器上很多程序）。", L.GREY, 12, "end")
s.text(40, cy_ + 20, "文件名前省略了 net/ipv4/；字段下面写的卡片编号，对应上面圆圈里的数字。", L.DIM, 11.5)

s.save("05-08-cwnd-path.svg")
