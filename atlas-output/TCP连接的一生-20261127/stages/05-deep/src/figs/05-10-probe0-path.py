#!/usr/bin/env python3
"""pics/05-10-probe0-path.svg：§14 零窗口询问的定时器，怎么装上、怎么续、怎么到点（源码里的那条路）。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "05-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

W, H = 1200, 1050
s = L.Fig(W, H, "§14 零窗口询问的定时器：怎么装上，怎么续，怎么到点",
          "上半是发不出去时第一次装上，再到点发询问、自己续自己；下半是收到确认时续装；红色的是这次改的两个地方")

REDB, REDT = "#e05050", "#ffb0b0"
PAD = 12


def blk(x, y, w, color, items, h=None, tag=None, hot=False):
    """渐变卡片，自动排版。items: ('t',标题) ('b',白话) ('f',函数名) ('g',灰小字) ('r',红字) ('sp',留白)。返回底边 y。"""
    inner = w - 2 * PAD
    out, cy = [], y + 26
    for kind, txt in items:
        if kind == "sp":
            cy += txt
            continue
        size = {"t": 14, "b": 12, "f": 11.5, "g": 11.5, "r": 12}[kind]
        col = {"t": L.WHITE, "b": L.GREY, "f": L.LIGHT[color], "g": "#8a95a5", "r": REDT}[kind]
        wt = "bold" if kind in ("t", "r") else None
        gap = {"t": 21, "b": 18, "f": 16, "g": 16, "r": 18}[kind]
        for ln in L.wrap(txt, size, inner):
            out.append((cy, ln, col, size, wt))
            cy += gap
    need = cy - y + 2
    hh = max(h or 0, need)
    if hot:
        s.raw(f'<rect x="{x - 4}" y="{y - 4}" width="{w + 8}" height="{hh + 8}" rx="13" fill="{REDB}" fill-opacity="0.22"/>')
        s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{hh}" rx="11" fill="url(#g-red)" '
              f'stroke="{REDB}" stroke-width="3" filter="url(#sh)"/>')
    else:
        s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{hh}" rx="11" fill="url(#g-{color})" '
              f'stroke="{L.EDGE[color]}" stroke-width="1.4" filter="url(#sh)"/>')
    for ty, ln, col, size, wt in out:
        s.text(x + PAD, ty, ln, col, size, weight=wt)
    if tag:
        s.tag(x + w - 8, y, tag, "del")
    return y + hh


def xmark(cx, cy, r=8):
    s.raw(f'<circle cx="{cx}" cy="{cy}" r="{r + 5}" fill="#0a0c10"/>')
    s.raw(f'<path d="M{cx - r},{cy - r} L{cx + r},{cy + r} M{cx + r},{cy - r} L{cx - r},{cy + r}" '
          f'stroke="{REDB}" stroke-width="3.4" stroke-linecap="round"/>')


# ================= 版面常量 =================
TOP_Y, TOP_H = 84, 352
CY = TOP_Y + 38                      # 上半卡片顶
MID_Y, MID_H = 450, 232
BOT_Y, BOT_H = 696, 262

s.panel(20, TOP_Y, 643, TOP_H, "程序（系统调用里）", strong=True)
s.panel(677, TOP_Y, 503, TOP_H, "定时器（到点时，没有程序在场也能跑）", strong=True)
c1x, c1w = 34, 172
c2x, c2w = 232, 205
c3x, c3w = 463, 186
c4x, c4w = 691, 200
c5x, c5w = 913, 247
CH = 192

# 卡片 1 写数据
blk(c1x, CY, c1w, "blue", [("t", "程序 write"), ("b", "把数据写进发送队列"), ("sp", 4),
                           ("f", "sk_write_queue"), ("g", "include/net/sock.h:486")], h=CH)
s.badge(c1x + 6, CY + 2, 1, "blue", r=11)
# 卡片 2 发不出去
blk(c2x, CY, c2w, "blue", [("t", "窗口放不下，没发出去"), ("b", "想发，对方窗口放不下，什么也没发出去"), ("sp", 4),
                           ("f", "tcp_write_xmit"), ("g", "net/ipv4/tcp_output.c:2966"),
                           ("g", "里面返回 true，:3098"), ("b", "没有在途的包，packets_out 为 0")], h=CH)
s.badge(c2x + 6, CY + 2, 2, "blue", r=11)
# 卡片 3 被改的地方一
blk(c3x, CY, c3w, "red", [("t", "装询问的定时器"), ("f", "tcp_check_probe_timer"), ("g", "include/net/tcp.h:1604"), ("sp", 4),
                          ("b", "基数取重发超时和 200 毫秒里较大的，icsk_pending 写成 3"), ("sp", 4),
                          ("r", "改的地方一：非初始命名空间里到这里就返回，不装")],
    h=CH, tag="这次改的", hot=True)
s.badge(c3x + 6, CY + 2, 3, "red", r=11)
# 卡片 4 到点分派
blk(c4x, CY, c4w, "orange", [("t", "到点，处理函数分派"), ("f", "tcp_write_timer"), ("g", "net/ipv4/tcp_timer.c:729"),
                             ("f", "tcp_write_timer_handler"), ("g", "net/ipv4/tcp_timer.c:694"), ("sp", 4),
                             ("b", "按 icsk_pending 分派，先清成 0，:722"), ("sp", 2),
                             ("b", "程序占着连接时，只记一个延后位，:742，等放手再做")], h=CH)
s.badge(c4x + 6, CY + 2, 4, "orange", r=11)
# 卡片 5a / 5b
b5a = blk(c5x, CY, c5w, "orange", [("t", "放弃，还是发询问"), ("f", "tcp_probe_timer"), ("g", "net/ipv4/tcp_timer.c:388"), ("sp", 2),
                                   ("b", "询问个数到了 tcp_retries2 就关连接，否则往下发"),
                                   ("g", "默认 15，include/net/tcp.h:119")])
s.badge(c5x + 6, CY + 2, 5, "orange", r=11)
y5b = b5a + 24
b5b = blk(c5x, y5b, c5w, "orange", [("t", "发询问并续装"), ("f", "tcp_send_probe0"), ("g", "net/ipv4/tcp_output.c:4602"),
                                    ("f", "tcp_write_wakeup 发出询问包"), ("g", "net/ipv4/tcp_output.c:4556"), ("sp", 2),
                                    ("b", "icsk_probes_out、icsk_backoff 各加一，间隔翻倍")])

# ---- 上半的箭头 ----
my = CY + 100
s.hl(c1x + c1w + 1, c2x - 2, my, color="blue", sw=2.6)
s.hl(c2x + c2w + 1, c3x - 2, my, color="blue", sw=2.6)
s.hl(c3x + c3w + 1, c4x - 2, my, color="d", sw=2.2, dash="6,5")
s.text((c3x + c3w + c4x) / 2, my - 8, "稍后", L.GREY, 12, "middle")
s.hl(c4x + c4w + 1, c5x - 2, my, color="orange", sw=2.6)
s.vl(c5x + 60, b5a + 1, y5b - 2, color="orange", sw=2.6)
s.text(c5x + 70, b5a + 17, "没到上限", L.LIGHT["orange"], 12)

# ================= 中间：连接记录 =================
s.panel(20, MID_Y, 1160, MID_H, None, strong=True)
s.text(142, MID_Y + 24, "连接记录（内存里的结构）", L.DIM, 12.5, weight="bold")
SY = MID_Y + 34
sx, sw_, sh_ = 34, 340, 186
s.raw(f'<rect x="{sx}" y="{SY}" width="{sw_}" height="{sh_}" rx="11" fill="url(#g-purple)" stroke="{L.EDGE["purple"]}" stroke-width="1.4" filter="url(#sh)"/>')
s.text(sx + 14, SY + 24, "连接记录里用到的字段", L.WHITE, 14, weight="bold")
rows = [("sk_write_queue", "没发出去的数据", "include/net/sock.h:486"),
        ("packets_out", "在途的包数，这时是 0", "include/linux/tcp.h:308"),
        ("icsk_backoff", "退避次数", "include/net/inet_connection_sock.h:109"),
        ("icsk_probes_out", "没人答的询问个数", "include/net/inet_connection_sock.h:111")]
for i, (nm, zh, path) in enumerate(rows):
    ry = SY + 52 + i * 33
    s.text(sx + 14, ry, nm, L.LIGHT["purple"], 12, weight="bold")
    s.text(sx + 14 + L.tw(nm, 12) + 10, ry, zh, L.GREY, 12)
    s.text(sx + 14, ry + 14, path, "#8a95a5", 11.5)
s.slots(sx + sw_ - 14 - 3 * 15 - 15, SY + 40, "ppp", 11, 4)
bx, bw, bh = 396, 444, 188
by = SY - 4
s.raw(f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="12" fill="url(#g-purple)" stroke="{L.EDGE["orange"]}" stroke-width="2.2" filter="url(#sh)"/>')
s.text(bx + 14, by + 26, "共用的定时器", L.WHITE, 15, weight="bold")
s.text(bx + 14, by + 46, "tcp_retransmit_timer", L.LIGHT["orange"], 12, weight="bold")
s.text(bx + 14 + L.tw("tcp_retransmit_timer", 12) + 10, by + 46, "include/net/sock.h:490", "#8a95a5", 11.5)
s.text(bx + 14, by + 74, "这次到点做哪一件：", L.GREY, 12)
s.text(bx + 14 + L.tw("这次到点做哪一件：", 12) + 4, by + 74, "icsk_pending", L.LIGHT["purple"], 12, weight="bold")
s.text(bx + 14, by + 90, "include/net/inet_connection_sock.h:108", "#8a95a5", 11.5)
cells = [("重发", False), ("零窗口询问 3", True), ("超时之前的试探", False), ("乱序等待", False)]
cx0 = bx + 12
cwid = [74, 116, 130, 90]
for (txt, hot), cw_ in zip(cells, cwid):
    if hot:
        s.raw(f'<rect x="{cx0}" y="{by + 100}" width="{cw_}" height="30" rx="7" fill="url(#g-orange)" stroke="{L.EDGE["orange"]}" stroke-width="2"/>')
        s.text(cx0 + cw_ / 2, by + 120, txt, "#ffffff", 12.5, "middle", "bold")
    else:
        s.raw(f'<rect x="{cx0}" y="{by + 100}" width="{cw_}" height="30" rx="7" fill="#0a0c10" fill-opacity="0.4" stroke="{L.EDGE["purple"]}" stroke-width="1.1"/>')
        s.text(cx0 + cw_ / 2, by + 120, txt, L.GREY, 12, "middle")
    cx0 += cw_ + 6
s.text(bx + 14, by + 152, "同一时刻只能为一件事服务，装新的顶掉旧的", L.GREY, 12)
s.text(bx + 14, by + 170, "include/net/inet_connection_sock.h:243", "#8a95a5", 11.5)

ox, ow = 935, 225
OY = SY + 4
s.raw(f'<rect x="{ox}" y="{OY}" width="{ow}" height="64" rx="11" fill="url(#g-grey)" stroke="#8a95a5" stroke-width="1.4" filter="url(#sh)"/>')
s.text(ox + ow / 2, OY + 28, "对方", L.WHITE, 15, "middle", "bold")
s.text(ox + ow / 2, OY + 48, "窗口是 0，也要回确认", L.GREY, 12, "middle")

# ---- 上下之间的箭头 ----
x_set, x_due, x_renew = 556, 730, 810
cb = CY + CH            # 卡片 1~4 的底边
s.flow(f"M {c1x + 90} {cb + 1} V {SY - 2}", color="purple", sw=2.2)
s.text(c1x + 98, cb + 40, "写进队列", L.LIGHT["purple"], 12)
s.flow(f"M {c2x + 100} {cb + 1} V {SY - 2}", color="purple", sw=2.2)
s.text(c2x + 108, cb + 40, "看有没有在途的包", L.LIGHT["purple"], 12)
s.flow(f"M {x_set} {cb + 4} V {by - 2}", color="orange", sw=2.8)
s.text(x_set + 10, cb + 22, "装上", L.LIGHT["orange"], 12.5, weight="bold")
xmark(x_set, cb + 62, 7)
s.text(x_set + 16, cb + 66, "改过的内核：", REDT, 12)
s.text(x_set + 16, cb + 82, "到这里被拦住", REDT, 12)
s.flow(f"M {x_due} {by - 1} V {cb + 3}", color="orange", sw=2.8)
s.text(x_due + 10, cb + 26, "到点", L.LIGHT["orange"], 12.5, weight="bold")
s.note(x_due + 24, cb + 52, ["改过的内核里，装询问的", "两个地方都被拦住，", "定时器一直装不上"], REDT, 12, 17)
s.flow(f"M {c5x + 30} {b5b + 1} V {b5b + 14} H {x_renew} V {by - 2}", color="orange", sw=2.6, dash="7,5")
s.text(x_renew + 12, b5b + 31, "自己续自己", L.LIGHT["orange"], 12.5, weight="bold")
s.text(x_renew + 12, b5b + 46, "net/ipv4/tcp_output.c:4633", "#8a95a5", 11.5)
qx = 1140
s.flow(f"M {qx} {b5b + 1} V {OY - 2}", color="orange", sw=2.8)
s.text(qx - 10, b5b + 20, "询问包", L.LIGHT["orange"], 12.5, "end", "bold")
s.text(qx - 10, b5b + 36, "内容没有读，没抓包看", "#8a95a5", 11.5, "end")

# ================= 下半 =================
s.panel(20, BOT_Y, 1160, BOT_H, "软中断（包到的时候）", strong=True)
BY2 = BOT_Y + 38
c6x, c6w = 935, 225
blk(c6x, BY2, c6w, "orange", [("t", "对方回带窗口的确认"), ("b", "没有在途的包，走 no_queue"), ("sp", 2),
                              ("f", "tcp_ack"), ("g", "net/ipv4/tcp_input.c:4246"), ("sp", 4),
                              ("b", "收到任何确认，询问个数清零"), ("g", "net/ipv4/tcp_input.c:4360")], h=206)
s.badge(c6x + 6, BY2 + 2, 6, "orange", r=11)
c7x, c7w = 565, 300
blk(c7x, BY2, c7w, "red", [("t", "看窗口开了没有"), ("f", "tcp_ack_probe"), ("g", "net/ipv4/tcp_input.c:3807"), ("sp", 4),
                           ("b", "写队列第一个包的结尾落在对方窗口右端之内，就算窗口打开了"),
                           ("g", "窗口右端：tcp_wnd_end，include/net/tcp.h:1518"), ("sp", 4),
                           ("r", "改的地方二：非初始命名空间里窗口还是 0 就返回，不再装")],
    h=206, tag="这次改的", hot=True)
s.badge(c7x + 6, BY2 + 2, 7, "red", r=11)
dx, dw = 34, 451
by_blue = BY2
blk(dx, by_blue, dw, "blue", [("t", "窗口还是 0：按新的退避次数再装一次"),
                              ("f", "tcp_probe0_when、tcp_reset_xmit_timer"),
                              ("g", "include/net/tcp.h:1571")], h=80)
by_green = BY2 + 96
blk(dx, by_green, dw, "green", [("t", "继续发数据"),
                                ("b", "清退避、清定时器，接着由 tcp_data_snd_check 去发"),
                                ("g", "这是没改的内核恢复的路")], h=110)
ay = BY2 + 100
s.flow(f"M {c6x - 2} {ay} H {c7x + c7w + 3}", color="orange", sw=2.8)
s.text((c6x + c7x + c7w) / 2, ay - 10, "确认进来", L.LIGHT["orange"], 12, "middle", "bold")
yb = by_blue + 40
s.flow(f"M {c7x - 2} {yb} H {dx + dw + 3}", color="blue", sw=2.8)
s.text((c7x + dx + dw) / 2, yb - 10, "窗口还是 0", L.LIGHT["blue"], 12, "middle", "bold")
yg = by_green + 55
s.flow(f"M {c7x - 2} {yg} H {dx + dw + 3}", color="green", sw=2.8)
s.text((c7x + dx + dw) / 2, yg - 10, "窗口打开", L.LIGHT["green"], 12, "middle", "bold")
lx = 440
s.flow(f"M {lx} {by_blue - 2} V {by + bh + 3}", color="blue", sw=2.8)
s.text(lx + 14, by_blue - 24, "续装", L.LIGHT["blue"], 12.5, weight="bold")
xmark(lx, by_blue - 28, 7)
s.flow(f"M {qx} {OY + 65} V {BY2 - 2}", color="orange", sw=2.8)
s.text(qx - 10, MID_Y + MID_H + 10, "带窗口的确认", L.LIGHT["orange"], 12.5, "end", "bold")

# ================= 底部小字 =================
fy = BOT_Y + BOT_H + 26
s.text(40, fy, "箭头颜色：蓝 程序一侧的调用，橙 包一侧或定时器的调用，紫 读写字段，红 拦住或丢掉，灰虚线 稍后才发生", L.GREY, 12)
s.text(40, fy + 20, "红色的叉：改过的内核里这一步走不通；没改的内核里，两条路都通", L.GREY, 12)
s.note(1160, fy, ["C4·对方能收多少只有对方知道：窗口通知会丢，发送方只能自己问",
                  "C3·延迟不可预知：间隔按重发超时起步，指数拉长",
                  "C7·进程不一定在场：定时器自己续，不靠程序"], L.GREY, 12, 18, "end")
s.save("05-10-probe0-path.svg")
