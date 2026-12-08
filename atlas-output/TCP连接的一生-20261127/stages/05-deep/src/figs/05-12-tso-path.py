#!/usr/bin/env python3
"""pics/05-12-tso-path.svg：§16 一个大容器从攒出来到被拆开，走哪条路（源码里的那条路）。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "05-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

REDB, REDT = "#e05050", "#ffb0b0"
GREYT = "#8a95a5"
PAD = 12

W = 1200
UP_Y = 84
R1Y, R1H = 124, 258          # 第一行卡片
R2Y, R2H = 424, 176          # 第二行卡片
UP_H = R2Y + R2H + 14 - UP_Y
FK_Y, FK_H = 660, 184        # 两个分叉
H = FK_Y + FK_H + 84

s = L.Fig(W, H, "§16 一个大容器从攒出来到被拆开，走哪条路",
          "上半从左到右是 TCP 一侧的三步（攒、发、切）和交给网卡口；下半是最后一步的两个分叉，红色的是这次改的那个数。")


def warn(txt, size, limit, what=""):
    if L.tw(txt, size) > limit + 0.5:
        print("警告：行太宽", what, txt, round(L.tw(txt, size)), ">", limit)


def blk(x, y, w, color, items, h, badge=None, stroke=None, sw=1.4):
    """渐变卡片，自动换行。kind: t 标题 / b 白话 / f 函数名 / g 灰小字 / o 橙色强调 / w 白字 / sp 留白。返回 (底边, 下一行 y)。"""
    inner = w - 2 * PAD
    out, cy = [], y + 28
    for kind, txt in items:
        if kind == "sp":
            cy += txt
            continue
        size = {"t": 14, "b": 12, "f": 11.5, "g": 11.5, "o": 12, "w": 12}[kind]
        col = {"t": L.WHITE, "b": L.GREY, "f": L.LIGHT[color], "g": GREYT, "o": L.LIGHT["orange"], "w": L.WHITE}[kind]
        wt = "bold" if kind in ("t", "o") else None
        gap = {"t": 21, "b": 18, "f": 16, "g": 16, "o": 18, "w": 18}[kind]
        for ln in L.wrap(txt, size, inner):
            warn(ln, size, inner, "卡片")
            out.append((cy, ln, col, size, wt))
            cy += gap
    if cy - y > h:
        print("警告：卡片放不下", items[0], cy - y, ">", h)
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="11" fill="url(#g-{color})" '
          f'stroke="{stroke or L.EDGE[color]}" stroke-width="{sw}" filter="url(#sh)"/>')
    for ty, ln, col, size, wt in out:
        s.text(x + PAD, ty, ln, col, size, weight=wt)
    if badge:
        s.badge(x + 6, y + 2, badge, color, r=11)
    return y + h, cy


def seq(x, y, parts, limit=None, what=""):
    """同一行里依次画几段字：parts = [(字, 颜色, 字号, 粗细)]。返回右端 x。"""
    x0 = x
    for txt, col, size, wt in parts:
        s.text(x, y, txt, col, size, weight=wt)
        x += L.tw(txt, size)
    if limit is not None and x - x0 > limit + 0.5:
        print("警告：行太宽", what, round(x - x0), ">", limit)
    return x


# ================= 上半 =================
s.panel(20, UP_Y, 1160, UP_H, "发送方（client）：程序调用 write 以后，在系统调用里一路走到网卡口", strong=True)

# ---- 谁在动 ----
px, py = 770, UP_Y + 6
pw = L.tw("谁在动：程序，在 write 系统调用里", 12.5) + 46
s.raw(f'<rect x="{px}" y="{py}" width="{pw:.1f}" height="24" rx="12" fill="{L.LIGHT["blue"]}" fill-opacity="0.14" '
      f'stroke="{L.LIGHT["blue"]}" stroke-opacity="0.75"/>')
s.raw(f'<circle cx="{px + 16}" cy="{py + 12}" r="6" fill="none" stroke="{L.LIGHT["blue"]}" stroke-width="1.6"/>')
s.raw(f'<path d="M{px + 13},{py + 12} L{px + 19},{py + 12} M{px + 16},{py + 9} L{px + 19},{py + 12} L{px + 16},{py + 15}" '
      f'stroke="{L.LIGHT["blue"]}" stroke-width="1.4" fill="none"/>')
s.text(px + 30, py + 16.5, "谁在动：程序，在 write 系统调用里", L.LIGHT["blue"], 12.5)

# ---- 第一行 ----
x1, w1, h1 = 30, 150, 124
x2, w2, h2 = 222, 330, 168
x3, w3 = 592, 578
CHIP_Y = R1Y + h2 + 14

# 1 程序写数据
blk(x1, R1Y, w1, "blue", [("t", "程序写数据"), ("sp", 2), ("f", "write(fd, buf, n)"), ("g", "系统调用"), ("sp", 4),
                          ("b", "一次写进来的数据")], h1, badge=1)

# 2 攒大容器
blk(x2, R1Y, w2, "blue", [("t", "攒大容器"), ("f", "tcp_sendmsg"), ("f", "tcp_xmit_size_goal"), ("g", "net/ipv4/tcp.c:971"), ("sp", 4),
                          ("b", "每个容器最多装 sk_gso_max_size 字节"),
                          ("b", "实验里线上最大的一个是"),
                          ("o", "65160 字节 = 45 乘 1448")], h2, badge=2)
# 紫色字段条
for i, (nm, ps) in enumerate([("sk_gso_max_size", "sock.h:518"), ("sk_gso_max_segs", "sock.h:517")]):
    cx = x2 + 4 + i * 166
    s.raw(f'<rect x="{cx}" y="{CHIP_Y}" width="156" height="40" rx="8" fill="url(#g-purple)" stroke="{L.EDGE["purple"]}" stroke-width="1.2"/>')
    s.text(cx + 9, CHIP_Y + 17, nm, L.LIGHT["purple"], 12, weight="bold")
    s.text(cx + 9, CHIP_Y + 32, ps, L.GREY, 11.5)
s.flow(f"M {x2 + 82} {CHIP_Y - 1} V {R1Y + h2 + 2}", color="purple", sw=2.2)
s.text(x2 + 92, R1Y + h2 + 11, "读", L.LIGHT["purple"], 11.5)

# 3 被改的卡片（红）
Y3, H3 = R1Y, R1H
s.raw(f'<rect x="{x3 - 5}" y="{Y3 - 5}" width="{w3 + 10}" height="{H3 + 10}" rx="14" fill="{REDB}" fill-opacity="0.20"/>')
s.raw(f'<rect x="{x3}" y="{Y3}" width="{w3}" height="{H3}" rx="11" fill="#5f1e1e" stroke="{REDB}" stroke-width="3.2" filter="url(#sh)"/>')
s.tag(x3 + w3 - 8, Y3, "这次改的", "del")
s.badge(x3 + 6, Y3 + 2, 3, "red", r=11)
s.text(x3 + 16, Y3 + 30, "发的时候，问一次：一个容器最多装几个包", L.WHITE, 14, weight="bold")
s.text(x3 + 16, Y3 + 49, "tcp_write_xmit  tcp_output.c:2966", REDT, 11.5)
s.text(x3 + 16, Y3 + 65, "tcp_tso_segs    tcp_output.c:2255", REDT, 11.5)
s.text(x3 + 16, Y3 + 86, "里面调 tcp_tso_autosize 算大小，四步：", L.GREY, 12)
steps = [("发送速率 sk_pacing_rate 右移", "sk_pacing_shift 位（初值 10）"),
         ("加最小往返时间项：小于 512 微秒时，", "整个 sk_gso_max_size 都加上"),
         ("不超过 sk_gso_max_size、", "sk_gso_max_segs"),
         ("除以 MSS", "最少 min_tso_segs 个")]
SX0, SW0, SH0 = x3 + 14, 290, 36
step_y = []
for i, (a, b) in enumerate(steps):
    sy = Y3 + 96 + i * 39
    step_y.append(sy)
    s.raw(f'<rect x="{SX0}" y="{sy}" width="{SW0}" height="{SH0}" rx="8" fill="#ffffff" fill-opacity="0.07" '
          f'stroke="{REDB}" stroke-opacity="0.55" stroke-width="1"/>')
    s.raw(f'<circle cx="{SX0 + 17}" cy="{sy + SH0 / 2}" r="9" fill="{REDB}"/>')
    s.text(SX0 + 17, sy + SH0 / 2 + 4.2, str(i + 1), "#0a0c10", 11.5, "middle", "bold")
    warn(a, 11.5, SW0 - 42, "步骤"); warn(b, 11.5, SW0 - 42, "步骤")
    s.text(SX0 + 34, sy + 15, a, L.WHITE, 11.5)
    s.text(SX0 + 34, sy + 29, b, L.GREY, 11.5)

# 右侧：返回值
RXb, RWb = x3 + 336, 228
RYb, RHb = Y3 + 98, 150
s.raw(f'<rect x="{RXb}" y="{RYb}" width="{RWb}" height="{RHb}" rx="10" fill="#000000" fill-opacity="0.28" '
      f'stroke="{REDB}" stroke-width="1.6"/>')
s.text(RXb + 12, RYb + 22, "被改的是返回值", L.WHITE, 13, weight="bold")
s.text(RXb + 12, RYb + 42, "非初始网络命名空间里", "#ffffff", 12, weight="bold")
s.text(RXb + 12, RYb + 60, "一律返回 1", "#ffffff", 12, weight="bold")
s.text(RXb + 12, RYb + 77, "补丁，tcp_output.c:2255 起", REDT, 11.5)
s.raw(f'<line x1="{RXb + 10}" y1="{RYb + 86}" x2="{RXb + RWb - 10}" y2="{RYb + 86}" stroke="{REDB}" stroke-opacity="0.5"/>')
colx = [RXb + 12, RXb + 122]
s.text(colx[0], RYb + 103, "没改的内核", L.GREY, 11.5)
s.text(colx[1], RYb + 103, "改过的内核", REDT, 11.5, weight="bold")
s.text(colx[0], RYb + 121, "调用 8243 次", L.WHITE, 12)
s.text(colx[1], RYb + 121, "调用 136815 次", L.WHITE, 12)
seq(colx[0], RYb + 143, [("平均 ", L.GREY, 12, None), ("45", L.LIGHT["blue"], 20, "bold")], 100, "平均45")
seq(colx[1], RYb + 143, [("平均 ", L.GREY, 12, None), ("1", REDT, 22, "bold")], 100, "平均1")
# 步骤 4 -> 返回值
s.flow(f"M {SX0 + SW0 + 2} {step_y[3] + SH0 / 2} H {RXb - 2}", color="red", sw=2.6)

# 紫色：字段条 -> 第 3 张（读上限）
s.flow(f"M {x2 + 4 + 166 + 156 + 1} {CHIP_Y + 20} H {x3 - 7}", color="purple", sw=2.2)
s.text(x2 + 4 + 166 + 156 + 6, CHIP_Y + 12, "读", L.LIGHT["purple"], 11.5)

# 主路箭头 1 -> 2 -> 3（蓝）
ay = R1Y + 62
s.hl(x1 + w1 + 1, x2 - 2, ay, color="blue", sw=2.6)
s.hl(x2 + w2 + 1, x3 - 7, ay, color="blue", sw=2.6)

# ---- 第二行 ----
x4, w4 = 30, 400
x5, w5 = 470, 330
x6, w6 = 840, 330

# 3 -> 4：绕到第二行
CH_Y = R1Y + R1H + 16
s.flow(f"M {x3 + 150} {R1Y + R1H + 6} V {CH_Y} H {x4 + 200} V {R2Y - 3}", color="blue", sw=2.6)
s.text(x4 + 220, CH_Y - 8, "容器比这一趟能带的长才切", L.LIGHT["blue"], 12, weight="bold")

# 4 切
bot, ny = blk(x4, R2Y, w4, "blue", [("t", "容器比这一趟能带的长，就切下前面一段先发"), ("f", "tso_fragment  tcp_output.c:2379"),
                                    ("f", "里面调 skb_split"), ("sp", 2),
                                    ("b", "剩下的留在写队列，等下一圈")], R2H, badge=4)
s.slots(x4 + PAD, R2Y + 106, "bbbppppp", 13, 4)
s.text(x4 + PAD + 8 * 17 + 6, R2Y + 117, "切下的先发 / 留在写队列", L.GREY, 11.5)
yy = R2Y + 142
s.text(x4 + PAD, yy, "skb_split 调用", L.GREY, 12)
x = x4 + PAD + L.tw("skb_split 调用", 12) + 8
x = seq(x, yy, [("没改 ", L.GREY, 11.5, None), ("93", L.LIGHT["blue"], 17, "bold"), (" 次", L.GREY, 11.5, None)])
x = seq(x + 12, yy, [("改过 ", REDT, 11.5, None), ("366025", REDT, 17, "bold"), (" 次", L.GREY, 11.5, None)])
warn("skb_split 调用 没改 93 次  改过 366025 次", 14, w4 - 24, "skb_split 行")
s.text(x4 + PAD, R2Y + 164, "tso_fragment 被内联，数不到，用 skb_split 代替", GREYT, 11.5)

# 5 交给 IP 层
bot, ny = blk(x5, R2Y, w5, "blue", [("t", "交给 IP 层，往网卡口走"), ("f", "__tcp_transmit_skb"), ("g", "net/ipv4/tcp_output.c:1512"), ("sp", 4),
                                    ("b", "交下去的容器（512 MiB 那一遍）：")], R2H, badge=5)
yy = R2Y + 106
seq(x5 + PAD, yy, [("没改的内核 ", L.GREY, 12, None), ("8714", L.LIGHT["blue"], 19, "bold"), (" 个", L.GREY, 12, None)], w5 - 24, "5 没改")
seq(x5 + PAD, yy + 34, [("改过的内核 ", REDT, 12, None), ("371204", REDT, 19, "bold"), (" 个", L.GREY, 12, None)], w5 - 24, "5 改过")

# 6 网卡口
bot, ny = blk(x6, R2Y, w6, "green", [("t", "网卡口接不接受大容器"), ("f", "validate_xmit_skb"), ("g", "net/core/dev.c:4019"), ("sp", 4),
                                     ("b", "netif_needs_gso 看这个网卡口的功能位，接受就原样交给驱动，不接受就拆。")], R2H, badge=6)
yy = R2Y + 140
s.text(x6 + PAD, yy, "default（tso、gso 开）：接受", L.LIGHT["green"], 12)
s.text(x6 + PAD, yy + 20, "off（tso、gso 关）：不接受", L.LIGHT["orange"], 12)

# 4 -> 5 蓝，5 -> 6 橙（包一侧）
s.hl(x4 + w4 + 1, x5 - 2, R2Y + 70, color="blue", sw=2.6)
s.hl(x5 + w5 + 1, x6 - 2, R2Y + 70, color="orange", sw=2.6)

# ================= 下半：两个分叉 =================
BUS_Y = R2Y + R2H + 38
LX, LW = 30, 440
RXf, RWf = 730, 440
MX, MW = 490, 220

# 两条箭头：从 6 号卡片出来
s.flow(f"M {x6 + 80} {R2Y + R2H + 1} V {BUS_Y} H {LX + 220} V {FK_Y - 3}", color="green", sw=3.0)
s.text(560, BUS_Y - 8, "接受：原样交给驱动", L.LIGHT["green"], 13, "middle", "bold")
s.flow(f"M {x6 + 250} {R2Y + R2H + 1} V {FK_Y - 3}", color="orange", sw=3.0)
s.text(x6 + 240, BUS_Y - 6, "不接受：内核在这里拆", L.LIGHT["orange"], 13, "end", "bold")

# 左：接受
blk(LX, FK_Y, LW, "green", [("t", "接受大容器：原样交给驱动"), ("f", "veth_xmit  drivers/net/veth.c:347"), ("sp", 4),
                            ("b", "真网卡上，由网卡硬件拆成 1448 字节一个再上线。"),
                            ("b", "这台机器上没有真网卡，这一步没有测到。"),
                            ("b", "veth 直接把大容器送进对端的收包队列。")], FK_H)
seq(LX + PAD, FK_Y + 136, [("client eth0 上抓到 ", L.GREY, 12, None), ("65160", L.LIGHT["blue"], 19, "bold"), (" 字节", L.GREY, 12, None)], LW - 24, "左")
s.text(LX + PAD, FK_Y + 154, "（没改的内核，default 设置）", L.GREY, 11.5)
s.text(LX + PAD, FK_Y + 174, "这条路上没有任何东西拆它。", L.WHITE, 12.5, weight="bold")

# 右：不接受
blk(RXf, FK_Y, RWf, "green", [("t", "不接受大容器：内核用软件拆"), ("f", "tcp_gso_segment  net/ipv4/tcp_offload.c:133"),
                              ("sp", 4),
                              ("b", "由 skb_gso_segment 调到，一次切完整个容器。"),
                              ("b", "ethtool -K 把 tso、gso 关掉就走这条。")], FK_H, stroke=L.EDGE["orange"], sw=2)
seq(RXf + PAD, FK_Y + 120, [("没改的内核，off 设置：", L.GREY, 12, None)], RWf - 24)
seq(RXf + PAD, FK_Y + 144, [("tcp_gso_segment 调用 ", L.LIGHT["orange"], 12, "bold"), ("8759", L.LIGHT["orange"], 19, "bold"), (" 次", L.GREY, 12, None)], RWf - 24, "右")
seq(RXf + PAD, FK_Y + 170, [("线上变成 ", L.GREY, 12, None), ("1448", L.LIGHT["blue"], 17, "bold"), (" 字节一个", L.GREY, 12, None)], RWf - 24, "右线上")

# 中：改过的内核
s.raw(f'<rect x="{MX}" y="{FK_Y}" width="{MW}" height="{FK_H}" rx="11" fill="{REDB}" fill-opacity="0.07" '
      f'stroke="{REDB}" stroke-opacity="0.6" stroke-width="1.2" stroke-dasharray="6,4"/>')
s.text(MX + 12, FK_Y + 24, "改过的内核", REDT, 13, weight="bold")
ml = ["两种设置（default、off）都在 tso_fragment 里切完。", "到这一步时已经是 1448 字节的包，tcp_gso_segment 没有被调用。",
      "（mod-default.log、mod-off.log 的 bpftrace 输出里没有这一项）"]
cy = FK_Y + 46
for t in ml:
    for ln in L.wrap(t, 11.5, MW - 24):
        warn(ln, 11.5, MW - 24, "中间")
        s.text(MX + 12, cy, ln, L.GREY if "bpftrace" not in t else GREYT, 11.5)
        cy += 16
    cy += 4
if cy > FK_Y + FK_H:
    print("警告：中间说明放不下", cy)

# ---- 下方小字与图例 ----
ny = FK_Y + FK_H + 24
s.text(30, ny, "不是八条硬条件里的哪一条，是机器变了（第四篇 §16.2）。", GREYT, 11.5)
s.text(1170, ny, "C5·路上容量没人报：包做不大，只好把大块留到最后一步才拆。这是推断，实验没有测。", GREYT, 11.5, "end")

ly = ny + 28
s.text(30, ly, "箭头颜色", L.GREY, 11.5, weight="bold")
lx = 108
for c, t in [("blue", "蓝：程序一侧的调用"), ("orange", "橙：包一侧的调用"), ("purple", "紫：读连接记录里的字段"),
             ("red", "红：这次改的"), ("green", "绿：网卡口和最后一步")]:
    s.raw(f'<rect x="{lx}" y="{ly - 9}" width="14" height="6" rx="3" fill="{L.EDGE[c]}"/>')
    s.text(lx + 20, ly - 2, t, L.GREY, 11.5)
    lx += 20 + L.tw(t, 11.5) + 28
s.raw(f'<line x1="{lx}" y1="{ly - 6}" x2="{lx + 16}" y2="{ly - 6}" stroke="{L.DIM}" stroke-width="2" stroke-dasharray="4,3"/>')
s.text(lx + 22, ly - 2, "虚线框：改过的内核", L.GREY, 11.5)

s.save("05-12-tso-path.svg")
