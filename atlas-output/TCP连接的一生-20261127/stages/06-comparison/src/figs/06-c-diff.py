#!/usr/bin/env python3
"""pics/06-c-diff.svg：§6 同一件事三种放法：程序占着连接记录时，包到了、定时器到点了。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "06-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

W, H = 1200, 1014
s = L.Fig(W, H, "同一件事，三种放法：程序占着连接记录时，包到了、定时器到点了",
          "左边 Linux TCP，中间 lxin/quic，右边用户态的 quiche；前两栏做法一样，只有待办队列的上限不同，右边没有这件事")
GT = "#8a95a5"
PAD = 10
RED = "#ff9a9a"
KC = {"n": L.GREY, "g": GT, "r": RED, "f": None, "w": L.WHITE}


def card(x, y, w, h, color, title, lines=(), tsize=13, dashed=False, edge=None, sw=1.4):
    inner = w - 2 * PAD
    if dashed:
        s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="#ffffff" fill-opacity="0.025" '
              f'stroke="{edge or "#6c7686"}" stroke-width="1.5" stroke-dasharray="7,5"/>')
    else:
        s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="url(#g-{color})" '
              f'stroke="{edge or L.EDGE[color]}" stroke-width="{sw}" filter="url(#sh)"/>')
    cy = y + 21
    for ln in L.wrap(title, tsize, inner):
        s.text(x + PAD, cy, ln, "#9aa4b2" if dashed else L.WHITE, tsize, weight="bold")
        cy += tsize + 3
    cy += 1
    for kind, txt in lines:
        col = KC[kind] or L.LIGHT.get(color, L.GREY)
        if dashed and kind == "n":
            col = GT
        for ln in L.wrap(txt, 11.5, inner):
            s.text(x + PAD, cy, ln, col, 11.5)
            cy += 15
    if cy - 11 > y + h:
        print(f"警告：放不下 {title} 底 {cy - 11:.0f} > {y + h}")
    return cy


def empty(x, y, w, h, title, lines=()):
    card(x, y, w, h, "grey", title, lines, dashed=True, tsize=12.5)


def decision(x, y, w, h, fn=None):
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" fill="#0a0c10" fill-opacity="0.72" stroke="#c4cedc" stroke-width="1.6"/>')
    s.text(x + w / 2, y + (17 if fn else 25), "程序占着吗", L.WHITE, 13, "middle", "bold")
    if fn:
        s.text(x + w / 2, y + 33, fn, L.LIGHT["orange"], 11.5, "middle")


def lab(x, y, t, c, anchor="start"):
    s.text(x, y, t, L.LIGHT.get(c, c), 11.5, anchor)


COLS = [30, 420, 810]
CWD = 360
LW, RW, GAP = 180, 172, 8
# 竖向位置
H1, HD, HB, HR, H2, HB2 = 58, 38, 214, 46, 56, 74

# 栏头
heads = [("Linux 7.0 TCP", "blue"), ("lxin/quic 这个项目里的实现", "green"), ("quiche（用户态）", "orange")]
for x0, (t, c) in zip(COLS, heads):
    s.pill(x0 + CWD / 2, 84, t, c, w=CWD, anchor="middle", size=13)
s.text(600, 126, "程序占着连接记录 = 程序在系统调用里，把占用标记置了 1", GT, 12, "middle")

Y1 = 176
YD = Y1 + H1 + 16
YB = YD + HD + 22
YR = YB + HB + 16
PILL2 = YR + HR + 10
Y2 = PILL2 + 40
YD2 = Y2 + H2 + 16
YB2 = YD2 + HD + 22
YR2 = YB2 + HB2 + 16
s.text(20, 150, "第一行：包到了", L.WHITE, 13, weight="bold")
s.text(20, PILL2 + 16, "第二行：定时器到点了", L.WHITE, 13, weight="bold")
for y, t in ((136, "C7·进程不一定在场：包到了不能等程序"), (PILL2, "C7·进程不一定在场：定时器也不能等程序")):
    for sx in (405, 795):
        s.pill(sx, y, t, "red", anchor="middle", size=12)


def build(x0, kind):
    xl, xr = x0, x0 + LW + GAP
    q = kind == "quic"
    # ===== 第一行：包到了 =====
    card(x0, Y1, CWD, H1, "orange", "软中断：UDP 收包钩子 quic_udp_rcv" if q else "软中断：tcp_v4_rcv",
         [("n", "IP 层交给 UDP，UDP 先验校验和再调钩子" if q else "IP 层交过来")])
    dx, dw = x0 + 80, 200
    s.flow(f"M {x0 + 180} {Y1 + H1 + 1} V {YD - 1}", "orange", sw=2.4)
    decision(dx, YD, dw, HD, None if q else "sock_owned_by_user")
    # 占着
    s.flow(f"M {x0 + 110} {YD + HD + 1} V {YB - 1}", "purple", sw=2.4)
    lab(x0 + 118, YD + HD + 16, "占着", "purple")
    s.flow(f"M {x0 + 262} {YD + HD + 1} V {YB - 1}", "blue", sw=2.4)
    lab(x0 + 270, YD + HD + 16, "没占着", "blue")
    if q:
        card(xl, YB, LW, HB, "purple", "sk_add_backlog", [("n", "没有并包这一步"), ("r", "上限 = sk_rcvbuf"), ("n", "同样的缓冲大小代入：")],
             edge="#e05050", sw=2.8)
        s.text(xl + PAD, YB + 176, "8192 字节", RED, 15, weight="bold")
        s.slots(xl + 110, YB + 162, "pppp", size=11, gap=3)
        s.text(xl + PAD, YB + HB - 8, "只是代入公式，没有跑过实验", GT, 11.5)
    else:
        card(xl, YB, LW, HB, "purple", "tcp_add_backlog", [("n", "先试着并到队尾的包，"), ("n", "再算上限"),
             ("r", "上限 = 2 × sk_rcvbuf + sk_sndbuf/2 + 64 KB")])
        s.note(xl + PAD, YB + 106, ["程序占着 8 秒、上限", "104960 字节时，丢了", "1844 到 1845 个包"], color=RED, size=11.5, gap=15)
        s.text(xl + PAD, YB + 176, "104960 字节", RED, 15, weight="bold")
        s.slots(xl + 118, YB + 162, "pppp", size=11, gap=3)
    card(xr, YB, RW, HB, "blue", "当场处理", [("f", "quic_backlog_rcv" if q else "tcp_v4_do_rcv")])
    s.flow(f"M {x0 + 90} {YB + HB + 1} V {YR - 1}", "purple", sw=2.4)
    s.flow(f"M {x0 + 270} {YB + HB + 1} V {YR - 1}", "blue", sw=2.4)
    card(x0, YR, CWD, HR, "blue", "程序放锁：release_sock", [("n", "把待办逐个交给 " + ("quic_backlog_rcv" if q else "tcp_v4_do_rcv"))])
    # ===== 第二行：定时器到点 =====
    card(x0, Y2, CWD, H2, "red", "定时器到点：" + ("quic_timer_timeout" if q else "tcp_write_timer"),
         [("n", "五个定时器共用这个壳")] if q else [])
    s.flow(f"M {x0 + 180} {Y2 + H2 + 1} V {YD2 - 1}", "red", sw=2.4)
    decision(dx, YD2, dw, HD, None)
    s.flow(f"M {x0 + 110} {YD2 + HD + 1} V {YB2 - 1}", "purple", sw=2.4)
    lab(x0 + 118, YD2 + HD + 16, "占着", "purple")
    s.flow(f"M {x0 + 262} {YD2 + HD + 1} V {YB2 - 1}", "blue", sw=2.4)
    lab(x0 + 270, YD2 + HD + 16, "没占着", "blue")
    if q:
        card(xl, YB2, LW, HB2, "purple", "记一位，持有引用", [("f", "sk_tsq_flags")])
        card(xr, YB2, RW, HB2, "blue", "当场处理", [("n", "各自的处理函数")])
        card(x0, YR2, CWD, 62, "blue", "程序放锁：quic_release_cb 补做", [("n", "注释：Similar to tcp_release_cb()")])
    else:
        card(xl, YB2, LW, HB2, "purple", "记一位，持有引用", [("f", "TCP_WRITE_TIMER_DEFERRED")])
        card(xr, YB2, RW, HB2, "blue", "当场处理", [("f", "tcp_write_timer_handler")])
        card(x0, YR2, CWD, 62, "blue", "程序放锁：tcp_release_cb 补做")
    s.flow(f"M {x0 + 90} {YB2 + HB2 + 1} V {YR2 - 1}", "purple", sw=2.4)
    s.flow(f"M {x0 + 270} {YB2 + HB2 + 1} V {YR2 - 1}", "blue", sw=2.4)
    s.text(x0, YR2 + 82, "放锁时能补做的事：" + ("八位，其中五位是定时器" if q else "五位"), L.GREY, 12)


def quiche(x0):
    card(x0, Y1, CWD, H1 + 12, "orange", "应用的循环", [("n", "自己从 UDP socket 读出一个数据报，调 Connection::recv")])
    empty(x0, YD - 4, CWD, 46 + 8, "没有：没有锁，没有占用标记", [("n", "recv、send、on_timeout 都是 &mut self")])
    empty(x0, YB, CWD, HB, "没有待办队列", [("n", "唯一接近的：密钥还没到时先存着的包，最多 10 个")])
    card(x0, YR, CWD, HR + 6, "blue", "同一时刻只有应用的一个调用在改连接")
    card(x0, Y2, CWD, H2 + 14, "orange", "应用的循环：poll 等到 timeout() 的时间",
         [("n", "timeout() 只算出还要等多久，没有定时器真的挂在库里")])
    empty(x0, YD2 + 6, CWD, 44, "没有这件事：定时器和包都在应用的同一个循环里依次做")
    card(x0, YB2 + 10, CWD, HB2 - 4, "blue", "应用调 on_timeout()", [("n", "到点由应用的循环自己去调")])


build(COLS[0], "tcp")
build(COLS[1], "quic")
quiche(COLS[2])
yy = YR2 + 62 + 62
s.text(COLS[0], yy, "TCP：占用标记加待办队列，放锁时补做。", L.GREY, 12.5)
s.text(COLS[1], yy, "lxin/quic：同一套做法，待办上限不同。", L.GREY, 12.5)
s.text(COLS[2], yy, "quiche：没有这件事；程序不来调，连接就不动。", L.GREY, 12.5)
s.save("06-c-diff.svg")
