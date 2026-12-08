#!/usr/bin/env python3
"""pics/05-11-nagle-path.svg：§15 一次 write 要不要现在发，接收方什么时候回确认（源码里的那条路）。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "05-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

REDB, REDT = "#e05050", "#ffb0b0"
GREYT = "#8a95a5"
PAD = 12

# ---------------- 版面常量 ----------------
W = 1200
UP_Y = 84
ROW1_Y, ROW1_H = 140, 200
ROW2_Y = 384
C5_H = 304
UP_H = (ROW2_Y + C5_H + 16) - UP_Y
LOW_Y = UP_Y + UP_H + 14
LOW_H = 232
H = LOW_Y + LOW_H + 14

s = L.Fig(W, H, "§15 一次 write 要不要现在发，接收方什么时候回确认",
          "上半是发送方，一次 write 从程序一路走到“要不要现在发”，红色是这次改的判断；下半是接收方什么时候回确认，本节不改。")


def blk(x, y, w, color, items, h, badge=None):
    """渐变卡片，自动换行。items: (kind, text)；kind: t 标题 / b 白话 / f 函数名 / g 灰小字 / o 橙色强调 / sp 留白。返回 (底边 y, 下一行 y)。"""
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
            if L.tw(ln, size) > inner + 0.5:
                print("警告：行太宽", ln, L.tw(ln, size), inner)
            out.append((cy, ln, col, size, wt))
            cy += gap
    if cy - y > h:
        print("警告：卡片放不下", items[0], cy - y, h)
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="11" fill="url(#g-{color})" '
          f'stroke="{L.EDGE[color]}" stroke-width="1.4" filter="url(#sh)"/>')
    for ty, ln, col, size, wt in out:
        s.text(x + PAD, ty, ln, col, size, weight=wt)
    if badge:
        s.badge(x + 6, y + 2, badge, color, r=11)
    return y + h, cy


# ================= 上半：发送方 =================
s.panel(20, UP_Y, 1160, UP_H, "发送方（client）", strong=True)

# 谁在动：小图标 + 一句话
px, py = 190, UP_Y + 8
pw = L.tw("谁在动：程序，在 write 系统调用里", 12.5) + 46
s.raw(f'<rect x="{px}" y="{py}" width="{pw:.1f}" height="24" rx="12" fill="{L.LIGHT["blue"]}" fill-opacity="0.14" '
      f'stroke="{L.LIGHT["blue"]}" stroke-opacity="0.75"/>')
s.raw(f'<circle cx="{px + 16}" cy="{py + 12}" r="6" fill="none" stroke="{L.LIGHT["blue"]}" stroke-width="1.6"/>')
s.raw(f'<path d="M{px + 13},{py + 12} L{px + 19},{py + 12} M{px + 16},{py + 9} L{px + 19},{py + 12} L{px + 16},{py + 15}" '
      f'stroke="{L.LIGHT["blue"]}" stroke-width="1.4" fill="none"/>')
s.text(px + 30, py + 16.5, "谁在动：程序，在 write 系统调用里", L.LIGHT["blue"], 12.5)

# ---- 第一行：五张卡片 ----
x1, w1 = 30, 164
x2, w2 = 218, 206
x3, w3 = 448, 192
x4, w4 = 664, 188
CY = ROW1_Y

# 1 数据拷进发送队列
bot, ny = blk(x1, CY, w1, "blue", [("t", "数据拷进发送队列"), ("f", "tcp_sendmsg_locked"), ("f", "net/ipv4/tcp.c:1130"), ("sp", 6),
                                   ("b", "拷完以后，在 out: 标号处调 tcp_push（tcp.c:1428）")], ROW1_H, badge=1)
sy = ny + 6
s.text(x1 + PAD, sy + 10, "发送队列", L.GREY, 11.5)
s.slots(x1 + PAD, sy + 18, "pppa", 14, 4)
s.text(x1 + PAD + 4 * 18 + 6, sy + 30, "新数据排最后", L.LIGHT["orange"], 11.5)

# 2 先问能不能先攒着
bot, ny = blk(x2, CY, w2, "blue", [("t", "先问：能不能先攒着"), ("f", "tcp_push"), ("f", "tcp_should_autocork"), ("f", "net/ipv4/tcp.c:751、741"), ("sp", 6),
                                   ("b", "包没满、开关开着、有包没确认、前一个包还没从本机放掉："),
                                   ("o", "四条都满足就攒着，不往下走")], ROW1_H, badge=2)

# 3 对队列里的包逐个检查
bot, ny = blk(x3, CY, w3, "blue", [("t", "对队列里的包逐个检查"), ("f", "tcp_write_xmit"), ("f", "tcp_output.c:2966"), ("sp", 4),
                                   ("b", "数据不超过一个包的才问 Nagle（3031）")], ROW1_H, badge=3)
sy = ny + 2
s.slots(x3 + PAD, sy, "pppa", 14, 4)
s.text(x3 + PAD + 4 * 18 + 6, sy + 12, "前面的包传 PUSH", L.GREY, 11.5)
s.text(x3 + PAD, sy + 36, "最后一个包（橙格）传连接真正的", L.GREY, 11.5)
s.text(x3 + PAD, sy + 52, "nonagle（3032）", L.LIGHT["blue"], 11.5)

# 4 三种直接放行
bot, ny = blk(x4, CY, w4, "blue", [("t", "先看三种直接放行"), ("f", "tcp_nagle_test"), ("f", "tcp_output.c:2337、2346"), ("sp", 6),
                                   ("b", "带 PUSH 位；有紧急数据；是结束包。"),
                                   ("b", "三种都不是，才往下问。")], ROW1_H, badge=4)

# 绿色：发出一个包
GX, GY, GW, GH = 1000, ROW1_Y + 34, 170, 116
blk(GX, GY, GW, "green", [("t", "发出一个包"), ("b", "不用等，这个包就发出去")], GH, badge=6)

# 第一行主路箭头（蓝：程序一侧的调用）
ay = ROW1_Y + 110
s.hl(x1 + w1 + 1, x2 - 2, ay, color="blue", sw=2.6)
s.hl(x2 + w2 + 1, x3 - 2, ay, color="blue", sw=2.6)
s.hl(x3 + w3 + 1, x4 - 2, ay, color="blue", sw=2.6)

# 4 -> 绿（三种直接放行）
PASSY = ROW1_Y + 92
s.hl(x4 + w4 + 1, GX - 2, PASSY, color="green", sw=2.8)
for i, ln in enumerate(["带 PUSH 位", "有紧急数据", "是结束包"]):
    s.text(x4 + w4 + 10, PASSY - 44 + i * 16, ln, L.LIGHT["green"], 11.5)
s.text(x4 + w4 + 10, PASSY + 18, "直接放行", L.LIGHT["green"], 11.5)

# ---- 第二行：被改的判断（红色）----
X5, W5 = 586, 374
Y5 = ROW2_Y
s.raw(f'<rect x="{X5 - 5}" y="{Y5 - 5}" width="{W5 + 10}" height="{C5_H + 10}" rx="14" fill="{REDB}" fill-opacity="0.20"/>')
s.raw(f'<rect x="{X5}" y="{Y5}" width="{W5}" height="{C5_H}" rx="11" fill="#5f1e1e" stroke="{REDB}" stroke-width="3.2" filter="url(#sh)"/>')
s.tag(X5 + W5 - 8, Y5, "这次改的", "del")
s.badge(X5 + 6, Y5 + 2, 5, "red", r=11)
s.text(X5 + 16, Y5 + 30, "要不要等", L.WHITE, 14, weight="bold")
s.text(X5 + 16, Y5 + 49, "tcp_nagle_check   tcp_output.c:2213", L.LIGHT["red"], 11.5)
s.text(X5 + 16, Y5 + 74, "改的判断：非初始命名空间里永远返回“不用等”", "#ffffff", 12.5, weight="bold")
s.text(X5 + 16, Y5 + 92, "补丁加在函数开头（tcp_output.c:2213 起）", REDT, 11.5)
s.raw(f'<line x1="{X5 + 14}" y1="{Y5 + 104}" x2="{X5 + W5 - 14}" y2="{Y5 + 104}" stroke="{REDB}" stroke-opacity="0.5" stroke-width="1"/>')
ry = Y5 + 126
rows = [("返回“要等”，必须同时满足：", L.WHITE, True),
        ("① 不满一个满包", L.WHITE, False),
        ("② 并且下面两条有一条成立：打了 CORK", L.WHITE, False),
        ("③ 或者 没设 TCP_NODELAY、有包在路上、", L.WHITE, False),
        ("    最近的小包还没被确认", L.WHITE, False),
        ("    （snd_sml 在 snd_una 之后，tcp_output.c:2185）", GREYT, False)]
for txt, col, bold in rows:
    size = 11.5 if col == GREYT else 12
    if L.tw(txt, size) > W5 - 28:
        print("警告：红卡行太宽", txt, L.tw(txt, size))
    s.text(X5 + 16, ry, txt, col, size, weight="bold" if bold else None)
    ry += 19
# 三个字段小条（紫）
chip_y = Y5 + C5_H - 52
s.text(X5 + 16, chip_y - 6, "用到的字段（include/linux/tcp.h）", GREYT, 11.5)
for i, (nm, ps) in enumerate([("nonagle", "tcp.h:291"), ("packets_out", "tcp.h:308"), ("snd_sml", "tcp.h:266")]):
    cx = X5 + 14 + i * 119
    s.raw(f'<rect x="{cx}" y="{chip_y}" width="108" height="38" rx="8" fill="url(#g-purple)" stroke="{L.EDGE["purple"]}" stroke-width="1.2"/>')
    s.text(cx + 9, chip_y + 16, nm, L.LIGHT["purple"], 12, weight="bold")
    s.text(cx + 9, chip_y + 31, ps, L.GREY, 11.5)

# 4 -> 5（蓝：往下问）
s.vl(758, ROW1_Y + ROW1_H + 1, Y5 - 4, color="blue", sw=2.6)
s.text(768, Y5 - 16, "都不是，往下问", L.LIGHT["blue"], 11.5)

# 5 -> 绿（过了）
P2X = 976
s.flow(f"M {X5 + W5 + 3} {Y5 + 40} H {P2X} V {PASSY + 2}", color="green", sw=3.0)
s.text(P2X + 10, Y5 - 10, "过了（不用等）", L.LIGHT["green"], 13, weight="bold")

# ---- 第二行左：分支卡片 ----
# 攒着
AX, AW = 30, 252
bot, _ = blk(AX, ROW2_Y, AW, "orange", [("t", "攒着，等前一个包被释放时再发"), ("g", "net/ipv4/tcp.c:765-783"), ("sp", 4),
                                        ("o", "这次实验里计数一直是 0")], 116)
s.flow(f"M 252 {ROW1_Y + ROW1_H + 1} V {ROW2_Y - 3}", color="orange", sw=2.6)
s.text(262, ROW2_Y - 16, "四条都满足", L.LIGHT["orange"], 11.5)

# 数据留在发送队列里
QX, QW = 300, 240
qb, qn = blk(QX, ROW2_Y, QW, "orange", [("t", "数据留在发送队列里"), ("sp", 28),
                                        ("w", "①  收到确认以后，软中断再进一次发送（tcp_input.c:6127）"), ("sp", 4),
                                        ("w", "②  程序设了 TCP_NODELAY，当场推出去（tcp.c:3710）")], 196)
s.slots(QX + PAD, ROW2_Y + 36, "pppp", 14, 4)
s.text(QX + PAD + 4 * 18 + 6, ROW2_Y + 48, "没发出去的", L.GREY, 11.5)
# 5 -> 数据留在队列（没过，橙）
s.flow(f"M {X5 - 2} {Y5 + 150} H {QX + QW + 3}", color="orange", sw=3.0)
s.text((QX + QW + X5) / 2, Y5 + 140, "没过", L.LIGHT["orange"], 13, "middle", "bold")
# 队列 -> 回到主路：① 橙（软中断），② 蓝（程序）
s.flow(f"M 478 {ROW2_Y - 3} V {ROW1_Y + ROW1_H + 3}", color="orange", sw=2.2)
s.flow(f"M 530 {ROW2_Y - 3} V {ROW1_Y + ROW1_H + 3}", color="blue", sw=2.2)
s.badge(478, ROW2_Y - 22, 1, "orange", r=9)
s.badge(530, ROW2_Y - 22, 2, "blue", r=9)

# ---- 第二行右：另一个调用者 ----
MX, MW = 984, 186
mb, _ = blk(MX, ROW2_Y + 80, MW, "blue", [("t", "另一个调用者也问它"), ("f", "tcp_mss_split_point"), ("f", "tcp_output.c:2294"), ("sp", 4),
                                          ("b", "大包末尾不满一个满包的那一段，也问同一个判断")], 156)
s.flow(f"M {MX - 2} {Y5 + 150} H {X5 + W5 + 3}", color="d", sw=2.2, dash="6,5")

# ---- 左下：颜色、文件说明 ----
lx, ly = 30, ROW2_Y + 148
s.text(lx, ly, "箭头颜色", L.GREY, 11.5, weight="bold")
legend = [("blue", "蓝：程序一侧的调用"), ("orange", "橙：包一侧的调用"), ("purple", "紫：连接记录里的字段"),
          ("red", "红：这次改的判断"), ("green", "绿：放行、发出的包")]
for i, (c, t) in enumerate(legend):
    cx_, cy_ = lx + (i % 2) * 140, ly + 18 + (i // 2) * 19
    s.raw(f'<rect x="{cx_}" y="{cy_ - 9}" width="14" height="6" rx="3" fill="{L.EDGE[c]}"/>')
    s.text(cx_ + 20, cy_ - 2, t, L.GREY, 11.5)
cx_, cy_ = lx + 140, ly + 18 + 2 * 19
s.raw(f'<line x1="{cx_ - 1}" y1="{cy_ - 6}" x2="{cx_ + 15}" y2="{cy_ - 6}" stroke="{L.DIM}" stroke-width="2" stroke-dasharray="4,3"/>')
s.text(cx_ + 20, cy_ - 2, "灰虚线：稍后才发生", L.GREY, 11.5)
s.text(lx, ly + 100, "tcp.c、tcp_output.c、tcp_input.c 都在 net/ipv4/ 下。", GREYT, 11.5)
s.text(lx, ly + 118, "括号里的数字是行号。", GREYT, 11.5)

# ---- 右下：对应的硬条件 ----
hx = MX
hy = ROW2_Y + 252
for i, ln in enumerate(["对应 C5·路上容量没人报", "（发送方限制同时在路上的小包）", "C3·延迟不可预知（用确认当节拍）",
                        "C1·发包带上指纹（确认也是包）"]):
    s.text(hx, hy + i * 16, ln, GREYT, 11.5)

# ================= 下半：接收方 =================
s.panel(20, LOW_Y, 1160, LOW_H, "接收方（server）", strong=True)
CARD_Y = LOW_Y + 64
CARD_H = LOW_H - 64 - 14
lw = 268
lxs = [28 + i * (lw + 24) for i in range(4)]

# L1 当场确认的三种情况
blk(lxs[0], CARD_Y, lw, "orange", [("t", "每次收到数据，三种情况当场确认"), ("f", "tcp_input.c:6141-6153"), ("sp", 4),
                                   ("b", "① 自上次确认以来收到的超过一个包"),
                                   ("b", "② 还在名额里（icsk_ack.quick）"),
                                   ("b", "③ 协议状态要求马上确认")], CARD_H)
# L2 名额
b2, n2 = blk(lxs[1], CARD_Y, lw, "purple", [("t", "当场确认的名额：最多 16 个"), ("f", "tcp.h:99、tcp_input.c:1034"), ("sp", 4),
                                            ("b", "连接收到第一个数据包时设成 16；发送方刚开始要靠确认涨窗口，前几个包当场确认")], CARD_H)
s.slots(lxs[1] + PAD, CARD_Y + CARD_H - 24, "p" * 16, 11, 4)
# L3 延迟确认定时器
blk(lxs[2], CARD_Y, lw, "orange", [("t", "名额用完又不满足别的条件"), ("f", "tcp_input.c:6168"), ("sp", 4),
                                   ("b", "挂延迟确认定时器，等待时长 ato 初值 40 毫秒（HZ/25，tcp.h:157；设置在 tcp_input.c:1035）")], CARD_H)
# L4 read 时
blk(lxs[3], CARD_Y, lw, "blue", [("t", "程序 read 的时候"), ("f", "tcp.c:1574-1587"), ("sp", 4),
                                 ("b", "这次读把接收缓冲读空，且之前收到过小包（tcp_input.c:307 置上 ICSK_ACK_PUSHED），就当场发确认，不等定时器")], CARD_H)

# 箭头：名额 -> 当场确认的第二种情况；用完 -> 挂定时器
mid_y = CARD_Y + 40
s.hl(lxs[1] - 1, lxs[0] + lw + 3, mid_y, color="purple", sw=2.4)
s.hl(lxs[1] + lw + 1, lxs[2] - 2, mid_y, color="orange", sw=2.4)

# 确认回到发送方：虚线总线
BUS_Y = LOW_Y + 40
BX = 760
tops = [lxs[0] + lw / 2, lxs[2] + lw / 2, lxs[3] + lw / 2]
s.flow(f"M {tops[0]:.0f} {CARD_Y - 1} V {BUS_Y} H {BX - 1}", color="d", sw=2.2, dash="6,5", head=False)
s.flow(f"M {tops[2]:.0f} {CARD_Y - 1} V {BUS_Y} H {BX + 1}", color="d", sw=2.2, dash="6,5", head=False)
s.flow(f"M {BX} {CARD_Y - 1} V {Y5 + C5_H + 3}", color="d", sw=2.2, dash="6,5")
s.text(BX + 14, BUS_Y - 8, "确认回来，snd_una 前进，下一次判断才会放行", L.GREY, 11.5)

s.save("05-11-nagle-path.svg")
