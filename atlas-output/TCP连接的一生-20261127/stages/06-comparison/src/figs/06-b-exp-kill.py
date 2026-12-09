#!/usr/bin/env python3
"""pics/06-b-exp-kill.svg：§5.4 实验一，断网时杀掉客户端进程。
本文件同时放两张实验图共用的版面部件(06-b-exp-migrate.py 载入它)。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "06-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

GREYT = "#8a95a5"
LX, CW, RX, AX = 30, 530, 640, 600     # 左栏、栏宽、右栏、时间轴 x


# ============================== 版面部件 ==============================
def wrapl(lines, size, maxw):
    out = []
    for ln in lines:
        col, txt = ln if isinstance(ln, tuple) else (None, ln)
        ps = L.wrap(txt, size, maxw)
        if len(ps) > 1 and any(len(p) <= 2 for p in ps):
            print("警告：断行过短", ps)
        out += [(col, p) for p in ps]
    return out


class Card:
    """彩色卡片(或虚线空框)：第一行粗体，后面小字。frac 是占栏宽的比例。"""
    def __init__(self, color, title=None, lines=(), frac=1.0, empty=False):
        self.color, self.title, self.lines, self.frac, self.empty = color, title, lines, frac, empty

    def _lay(self, w):
        iw = w * self.frac - 30
        t = wrapl([self.title], 14, min(iw, 22 * 14)) if self.title else []
        ls = wrapl(self.lines, 12, min(iw, 22 * 12))
        by = (25 + 18 * (len(t) - 1) + 21) if t else 24
        return t, ls, by

    def h(self, w):
        t, ls, by = self._lay(w)
        if not t and not ls:
            return 40
        last = (by + 18 * (len(ls) - 1)) if ls else (25 + 18 * (len(t) - 1))
        return last + 14

    def draw(self, s, x, y, w):
        h = self.h(w)
        cw = w * self.frac
        if self.empty:
            e = L.EDGE.get(self.color, "#7a8595")
            s.raw(f'<rect x="{x}" y="{y}" width="{cw:g}" height="{h}" rx="11" fill="#ffffff" fill-opacity="0.03" '
                  f'stroke="{e}" stroke-width="1.6" stroke-dasharray="7,5"/>')
        else:
            s.card(x, y, cw, h, self.color)
        t, ls, by = self._lay(w)
        for i, (_, p) in enumerate(t):
            s.text(x + 15, y + 25 + 18 * i, p, "#c4cedc" if self.empty else L.WHITE, 14, weight="bold")
        for i, (col, p) in enumerate(ls):
            s.text(x + 15, y + by + 18 * i, p, col or (GREYT if self.empty else L.GREY), 12)
        return h


class Big:
    """量到的数：大一号的字(17 号粗体)，下面几行灰色小字。"""
    def __init__(self, color, big, lines=()):
        self.color, self.big, self.lines = color, big, lines

    def h(self, w):
        return 26 + 18 * len(wrapl(self.lines, 12, 22 * 12))

    def draw(self, s, x, y, w):
        s.text(x + 4, y + 18, self.big, L.LIGHT[self.color], 17, weight="bold")
        for i, (col, p) in enumerate(wrapl(self.lines, 12, 22 * 12)):
            s.text(x + 4, y + 40 + 18 * i, p, col or L.GREY, 12)
        return self.h(w)


class Boxes:
    """一排小方块卡片(几个时刻)。"""
    def __init__(self, color, labels, bw=112, gap=8):
        self.color, self.labels, self.bw, self.gap = color, labels, bw, gap

    def h(self, w):
        return 34

    def draw(self, s, x, y, w):
        for i, t in enumerate(self.labels):
            bx = x + i * (self.bw + self.gap)
            s.card(bx, y, self.bw, 34, self.color)
            s.text(bx + self.bw / 2, y + 22, t, L.WHITE, 12.5, "middle", "bold")
        return 34


class Blocked:
    """卡片，右边一条橙色短箭头指向 router，尽头一个红叉加"被卡住"。"""
    def __init__(self, card):
        self.card = card

    def h(self, w):
        return self.card.h(w)

    def draw(self, s, x, y, w):
        h = self.card.draw(s, x, y, w)
        cw = w * self.card.frac
        ay = y + h / 2
        s.flow(f"M {x + cw + 8} {ay} H {x + cw + 86}", "orange", 2.6)
        cx = x + cw + 100
        s.raw(f'<path d="M{cx - 7},{ay - 7} L{cx + 7},{ay + 7} M{cx + 7},{ay - 7} L{cx - 7},{ay + 7}" '
              f'stroke="{L.EDGE["red"]}" stroke-width="3" stroke-linecap="round"/>')
        s.text(cx + 16, ay + 4.5, "被卡住", L.LIGHT["red"], 12.5, weight="bold")
        return h


class Wire:
    """带箭头的短线加一句话；empty 时画灰色虚线(没有包)。"""
    def __init__(self, label, color="orange", empty=False):
        self.label, self.color, self.empty = label, color, empty

    def h(self, w):
        return 28

    def draw(self, s, x, y, w):
        if self.empty:
            s.flow(f"M {x + 6} {y + 12} H {x + 150}", "d", 2, dash="6,5")
            s.text(x + 160, y + 17, self.label, GREYT, 12)
        else:
            s.flow(f"M {x + 6} {y + 12} H {x + 150}", self.color, 2.6)
            s.text(x + 160, y + 17, self.label, L.LIGHT[self.color], 12)
        return 28


def stack_h(items, w, gap=8):
    return sum(i.h(w) for i in items) + gap * (len(items) - 1)


def stack_draw(s, items, x, y, w, gap=8):
    for it in items:
        y += it.draw(s, x, y, w) + gap


def row_heights(rows):
    return [max(stack_h(l, CW), stack_h(r, CW)) + 24 for _, _, l, r in rows]


def draw_rows(s, y0, rows):
    """rows: (时刻标签行列表, 是否调暗, 左栏条目, 右栏条目)。"""
    hs = row_heights(rows)
    tot = sum(hs)
    s.raw(f'<path d="M {AX} {y0 + 2} V {y0 + tot - 30}" stroke="#4a5566" stroke-width="2" stroke-dasharray="2,5"/>')
    s.flow(f"M {AX} {y0 + tot - 34} V {y0 + tot - 4}", "d", 2)
    y = y0
    for (lab, dim, l, r), h in zip(rows, hs):
        if y > y0:
            s.raw(f'<path d="M {LX + 8} {y} H {LX + CW - 8} M {RX + 8} {y} H {RX + CW - 8}" '
                  f'stroke="#ffffff" stroke-opacity="0.09" stroke-width="1"/>')
        col = "#c4cedc" if not dim else "#7a8595"
        ph = 14 + 15 * len(lab)
        s.raw(f'<rect x="{AX - 36}" y="{y + 10}" width="72" height="{ph}" rx="10" fill="#0a0c10" '
              f'stroke="{col}" stroke-opacity="0.8" stroke-width="1.2"/>')
        for i, t in enumerate(lab):
            s.text(AX, y + 10 + 18 + i * 15, t, col, 12, "middle", "bold" if i == 0 else None)
        if dim:
            s.raw('<g opacity="0.5">')
        stack_draw(s, l, LX, y + 12, CW)
        stack_draw(s, r, RX, y + 12, CW)
        if dim:
            s.raw('</g>')
        y += h
    return y


def column_frame(s, y0, y1, left_label, right_label):
    s.panel(LX - 10, y0, CW + 20, y1 - y0, strong=True)
    s.panel(RX - 10, y0, CW + 20, y1 - y0, strong=True)
    s.pill(LX + 4, y0 + 10, left_label, "blue")
    s.pill(RX + 4, y0 + 10, right_label, "orange")


# ============================== 本图 ==============================
def build():
    rows = [
        (["T0"], True,
         [Card("red", "router 关掉转发", ["client 和 server 之间不通"])],
         [Card("red", "router 关掉转发", ["client 和 server 之间不通"])]),
        (["第 10 秒"], True,
         [Blocked(Card("blue", "客户端写 are you there", ["14 字节，内核第一次发出", "（第 10.01 秒）"], frac=0.52))],
         [Blocked(Card("blue", "客户端写同一行", ["库发出第一个包", "（第 10.01 秒）"], frac=0.52))]),
        (["第 12 秒"], True,
         [Card("red", "kill -9 客户端进程", ["第 12.04 秒"], frac=0.62)],
         [Card("red", "kill -9 客户端进程", ["第 12.04 秒"], frac=0.62)]),
        (["第 12 到", "30 秒"], False,
         [Card("purple", "连接记录还在内核里", ["FIN-WAIT-1，发送队列 15 字节", "ss -p 的进程一栏是空的"]),
          Boxes("orange", ["第 13.31 秒", "第 16.57 秒", "第 23.48 秒"]),
          Big("orange", "client 网卡上又出现 3 个包",
              ["内核接着重发，间隔每次翻倍", "第二遍 13.33、16.60、23.38 秒"])],
         [Card("red", "UDP socket 没有了", ["ss -uanp 的输出是空的"], empty=True),
          Wire("时间线上没有包", empty=True),
          Big("red", "client 网卡上 0 个包", ["两遍都是"])]),
        (["第 30 秒"], True,
         [Card("green", "恢复转发", frac=0.4)], [Card("green", "恢复转发", frac=0.4)]),
        (["恢复转发", "以后"], False,
         [Wire("包到了 server"),
          Big("blue", "6.78 秒送到（第二遍 6.68 秒）", ["服务端读到 14 字节"]),
          Card("orange", "服务端把 14 字节写回", ["client 的内核发现没有进程要它，", "回了一个 RST"])],
         [Wire("没有包", empty=True),
          Big("red", "server 网卡上 0 个包", ["观察到恢复转发后 80 秒"])]),
        (["最后"], False,
         [Card("blue", "服务端读到 14 字节", ["数据送到"])],
         [Big("red", "第 59.02 秒空闲超时结束", ["两遍都是 59.02 秒"]),
          Card("red", "are you there 没有送到", ["timed_out=true", "收到的流数据只有 hello",
                                                  "超时从最后一次收到包算起", "所以不是第 72 秒"])]),
    ]
    half = (CW - 10) / 2
    ctrl = [Card("orange", "不杀进程（quic-nokill）", ["进程自己按探测超时重发", "间隔每次翻倍"]),
            Card("orange", "暂停进程（quic-stop）", ["第 12 秒 kill -STOP", "恢复转发后 5 秒 kill -CONT",
                                                 "暂停期间 0 个包"])]
    ctrl_big = [Big("orange", "17.65 秒送到", ["第二遍 3.17 秒", "等的是下一次重发"]),
                Big("blue", "5.02 秒送到", ["第二遍 5.11 秒"])]
    chh = max(c.h(half) for c in ctrl)
    cbh = max(b.h(half) for b in ctrl_big)

    Y0 = 372
    Y1 = Y0 + 46 + sum(row_heights(rows)) + 14
    CY = Y1 + 14
    CY1 = CY + 36 + chh + 6 + cbh + 14
    H = CY1 + 74

    s = L.Fig(1200, H, "实验一：断网时杀掉客户端进程，TCP 的数据送到了，QUIC 的没有",
              "上半是三个命名空间；下半左 TCP、右 QUIC，时间从上往下；时间从 T0 算起，第二遍的数写在括号里")

    # ---- 上半：拓扑 ----
    PY, PH = 84, 206
    s.panel(20, PY, 380, PH, strong=True)
    s.panel(500, PY, 200, PH, strong=True)
    s.panel(800, PY, 380, PH, strong=True)
    s.text(36, PY + 24, "client，10.0.1.2", L.LIGHT["blue"], 14, weight="bold")
    s.text(516, PY + 24, "router", L.LIGHT["blue"], 14, weight="bold")
    s.text(816, PY + 24, "server，10.0.2.2，端口 9000", L.LIGHT["blue"], 14, weight="bold")
    r1y, r1h, r2y, r2h = PY + 38, 70, PY + 38 + 70 + 12, 78
    for px, tcpname, quicname in ((34, "echo_client", "qecho_client"), (814, "echo_server", "qecho_server")):
        s.pill(px, r1y + 22, "TCP", "blue", w=48)
        s.card(px + 56, r1y, 140, r1h, "blue", tcpname, ["进程"])
        s.pill(px, r2y + 26, "QUIC", "orange", w=48)
        s.card(px + 56, r2y, 150, r2h, "orange", quicname, ["进程", "用 UDP socket"])
    s.card(34 + 56 + 150, r1y, 136, r1h, "purple", "连接记录", ["在内核里"])
    s.card(34 + 56 + 160, r2y, 126, r2h, "purple", "连接记录", ["在进程里"])
    s.card(516, r1y, 168, r1h, "red", "转发开关", ["ip_forward"])
    s.raw(f'<rect x="{516 + 168 - 50}" y="{r1y + 12}" width="36" height="17" rx="8.5" fill="{L.C["red"][0]}" '
          f'stroke="{L.EDGE["red"]}" stroke-width="1.5"/><circle cx="{516 + 168 - 41}" cy="{r1y + 20.5}" r="6" fill="{L.LIGHT["red"]}"/>')
    s.pill(516, r2y + 8, "T0 关", "red", w=70)
    s.pill(594, r2y + 8, "第 30 秒开", "grey", w=90)
    for x1, x2, ip in ((400, 500, "10.0.1.0/24"), (700, 800, "10.0.2.0/24")):
        cx = (x1 + x2) / 2
        s.raw(f'<path d="M {x1} {PY + 112} H {x2}" stroke="#7a8595" stroke-width="2.6"/>')
        s.text(cx, PY + 90, "veth", L.GREY, 12, "middle")
        s.text(cx, PY + 132, ip, L.GREY, 12, "middle")
        s.text(cx, PY + 152, "没有加延迟", GREYT, 12, "middle")
        s.text(cx, PY + 168, "和限速", GREYT, 12, "middle")
    s.note(22, PY + PH + 22, ["实验机内核 7.0.0-38-generic", "不是第五篇自己编的内核"], GREYT, 12, 18)
    s.note(504, PY + PH + 22, ["QUIC 的空闲超时 60 秒", "是实验程序自己设的"], GREYT, 12, 18)
    s.note(800, PY + PH + 22, ["QUIC 用 quiche（提交 499e8a28）", "只用普通的 UDP socket"], GREYT, 12, 18)

    # ---- 下半 ----
    column_frame(s, Y0, Y1, "TCP（tcp-kill）", "QUIC（quic-kill）")
    draw_rows(s, Y0 + 46, rows)

    # ---- 对照：只有 QUIC，右栏下方 ----
    s.text(RX + 4, CY + 20, "两个对照（只有 QUIC，各跑两遍）", L.GREY, 13, weight="bold")
    s.text(LX + 4, CY + 20, "TCP 没有做这两个对照", GREYT, 12.5)
    for i, x in enumerate((RX, RX + half + 10)):
        s.raw(f'<rect x="{x - 6}" y="{CY + 30}" width="{half + 12}" height="{chh + 6 + cbh + 14}" rx="12" '
              f'fill="#ffffff" fill-opacity="0.04"/>')
        ctrl[i].draw(s, x, CY + 36, half)
        ctrl_big[i].draw(s, x, CY + 36 + chh + 6, half)

    # ---- 最下面一句 ----
    s.pill(30, CY1 + 14, "C7·进程不一定在场", "purple")
    s.text(30, CY1 + 58, "连接记录在内核里，进程死了内核接着发，数据送到；连接记录在程序里，进程死了没有谁再发包，对方只能等空闲超时。",
           L.WHITE, 14.5)
    s.save("06-b-exp-kill.svg")


if __name__ == "__main__":
    build()
