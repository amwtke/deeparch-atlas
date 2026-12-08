#!/usr/bin/env python3
"""第三篇每个实验配的数据流示意图(加强版画法)，放进 pics/，文件名 03-flow-*.svg。
图上的数字都取自 src/logs/H*.log。用法：python3 03-flow-figs.py [只画哪几张的名字片段]
画图用的公用部件在文件前半；后半每个函数画一张。
"""
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("base", HERE / "03-gen-figs.py")
_base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_base)
Svg, C, WHITE, GREY, DIM = _base.Svg, _base.C, _base.WHITE, _base.GREY, _base.DIM

LIGHT = {k: v[2] for k, v in C.items()}
EDGE = {k: v[1] for k, v in C.items()}
EDGE["grey"] = "#5c6675"
LIGHT["grey"] = "#a8b3c2"
# 四种"在谁的时间里"的颜色
CTX = {"proc": "blue", "soft": "orange", "hard": "red", "timer": "red"}


def tw(text, size):
    """估一段文字画出来有多宽。"""
    return sum(size * (1.0 if ord(ch) > 255 else 0.6) for ch in text)


class Fig(Svg):
    def __init__(self, w, h, title, sub=None):
        super().__init__(w, h)
        k = self.o.index('  </defs>')
        extra = []
        for name, (fill, stroke, _) in C.items():
            extra.append(f'    <linearGradient id="g-{name}" x1="0" y1="0" x2="0" y2="1">'
                         f'<stop offset="0" stop-color="{stroke}" stop-opacity="0.42"/>'
                         f'<stop offset="1" stop-color="{fill}" stop-opacity="0.95"/></linearGradient>')
        extra.append('    <linearGradient id="g-grey" x1="0" y1="0" x2="0" y2="1">'
                     '<stop offset="0" stop-color="#5c6675" stop-opacity="0.35"/>'
                     '<stop offset="1" stop-color="#1a1f28" stop-opacity="0.95"/></linearGradient>')
        extra.append('    <filter id="sh" x="-10%" y="-10%" width="120%" height="140%">'
                     '<feDropShadow dx="0" dy="4" stdDeviation="5" flood-color="#000" flood-opacity="0.55"/></filter>')
        for mid, col in (("m-w", "#c4cedc"), ("m-d", DIM), ("m-blue", EDGE["blue"]), ("m-green", EDGE["green"]),
                         ("m-orange", EDGE["orange"]), ("m-red", EDGE["red"]), ("m-purple", EDGE["purple"])):
            extra.append(f'    <marker id="{mid}" markerUnits="userSpaceOnUse" markerWidth="12" markerHeight="10" '
                         f'refX="11" refY="5" orient="auto"><path d="M0,0 L12,5 L0,10 z" fill="{col}"/></marker>')
        self.o[k:k] = extra
        self.text(w / 2, 40, title, WHITE, 21, "middle", "bold")
        if sub:
            self.text(w / 2, 64, sub, GREY, 13, "middle")

    def raw(self, t):
        self.o.append("  " + t)

    # ---- 底板、卡片 ----
    def panel(self, x, y, w, h, label=None, strong=False):
        self.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="#ffffff" fill-opacity="{0.045 if strong else 0.028}"/>')
        if label:
            self.text(x + 16, y + 24, label, DIM, 12.5, weight="bold")

    def card(self, x, y, w, h, color, title=None, lines=(), badge=None, size=14, align="start", shadow=True):
        stroke = EDGE.get(color, "#5c6675")
        sh = ' filter="url(#sh)"' if shadow else ""
        self.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="11" fill="url(#g-{color})" '
                 f'stroke="{stroke}" stroke-width="1.4"{sh}/>')
        tx = x + 16
        if badge is not None:
            self.badge(x + 24, y + 25, badge, color)
            tx = x + 46
        ty = y + 30
        if title:
            if align == "middle":
                self.text(x + w / 2, ty, title, WHITE, size, "middle", "bold")
            else:
                self.text(tx, ty, title, WHITE, size, weight="bold")
            ty += 23
        else:
            ty = y + 24
        for ln in lines:
            col, txt = (ln if isinstance(ln, tuple) else (GREY, ln))
            if align == "middle":
                self.text(x + w / 2, ty, txt, col, 12, "middle")
            else:
                self.text(x + 16, ty, txt, col, 12)
            ty += 19

    def badge(self, cx, cy, n, color, r=13):
        self.raw(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{EDGE.get(color, "#8892a0")}"/>')
        self.text(cx, cy + 5, str(n), "#0a0c10", 13 if r >= 13 else 11.5, "middle", "bold")

    def pill(self, x, y, text, color, w=None, anchor="start", size=12.5):
        col = {"w": "#c4cedc"}.get(color) or LIGHT.get(color, color)
        w = w or tw(text, size) + 24
        if anchor == "middle":
            x = x - w / 2
        elif anchor == "end":
            x = x - w
        self.raw(f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="24" rx="12" fill="{col}" fill-opacity="0.14" '
                 f'stroke="{col}" stroke-opacity="0.75" stroke-width="1"/>')
        self.text(x + w / 2, y + 16.5, text, col, size, "middle")
        return w

    def slots(self, x, y, states, size=13, gap=4, labels=None):
        """f=白色满格 a=橙色满格 g=绿色满格 b=蓝色满格 .=空格 x=被丢掉的 _=缺口"""
        fills = {"f": "#cfd8e6", "a": LIGHT["orange"], "g": LIGHT["green"], "b": LIGHT["blue"], "p": LIGHT["purple"], "r": LIGHT["red"]}
        for i, c in enumerate(states):
            sx = x + i * (size + gap)
            if c in fills:
                self.raw(f'<rect x="{sx}" y="{y}" width="{size}" height="{size}" rx="3" fill="{fills[c]}" fill-opacity="0.92"/>')
            elif c == "x":
                self.raw(f'<rect x="{sx}" y="{y}" width="{size}" height="{size}" rx="3" fill="none" stroke="{LIGHT["red"]}" stroke-width="1.4"/>')
                self.raw(f'<path d="M{sx + 3},{y + 3} L{sx + size - 3},{y + size - 3} M{sx + size - 3},{y + 3} L{sx + 3},{y + size - 3}" '
                         f'stroke="{LIGHT["red"]}" stroke-width="1.4"/>')
            elif c == "_":
                self.raw(f'<rect x="{sx}" y="{y}" width="{size}" height="{size}" rx="3" fill="none" stroke="#e0e6f0" '
                         f'stroke-opacity="0.55" stroke-width="1" stroke-dasharray="3,2"/>')
            else:
                self.raw(f'<rect x="{sx}" y="{y}" width="{size}" height="{size}" rx="3" fill="#ffffff" fill-opacity="0.07" '
                         f'stroke="#ffffff" stroke-opacity="0.22" stroke-width="1"/>')
        return x + len(states) * (size + gap)

    # ---- 线 ----
    def flow(self, d, color="w", sw=2.2, dash=None, label=None, lx=None, ly=None, lcolor=None, lsize=11.5, anchor="middle", head=True):
        stroke = {"w": "#c4cedc", "d": DIM}.get(color) or EDGE[color]
        ds = f' stroke-dasharray="{dash}"' if dash else ""
        mk = f' marker-end="url(#m-{color})"' if head else ""
        self.raw(f'<path d="{d}" fill="none" stroke="{stroke}" stroke-width="{sw}" stroke-linecap="round" '
                 f'stroke-linejoin="round"{ds}{mk}/>')
        if label:
            self.text(lx, ly, label, lcolor or ({"w": GREY, "d": DIM}.get(color) or LIGHT[color]), lsize, anchor)

    def hl(self, x1, x2, y, **kw):
        self.flow(f"M {x1} {y} H {x2}", **kw)

    def vl(self, x, y1, y2, **kw):
        self.flow(f"M {x} {y1} V {y2}", **kw)

    # ---- 时序图用的竖线和消息 ----
    def lane(self, x, y1, y2, name, color, sub=None):
        self.raw(f'<line x1="{x}" y1="{y1 + 34}" x2="{x}" y2="{y2}" stroke="{EDGE[color]}" stroke-opacity="0.45" stroke-width="2" stroke-dasharray="2,6" stroke-linecap="round"/>')
        w = max(tw(name, 13) + 30, 120)
        self.raw(f'<rect x="{x - w / 2:.1f}" y="{y1}" width="{w:.1f}" height="30" rx="15" fill="url(#g-{color})" stroke="{EDGE[color]}" stroke-width="1.3"/>')
        self.text(x, y1 + 20, name, WHITE, 13, "middle", "bold")
        if sub:
            self.text(x, y1 + 48, sub, DIM, 11, "middle")

    def event(self, x, y, text, color, w=None, sub=None, anchor="middle", h=None):
        """竖线上的一件事：一个小卡片。"""
        w = w or tw(text, 12.5) + 26
        h = h or (44 if sub else 28)
        x0 = x - w / 2 if anchor == "middle" else (x if anchor == "start" else x - w)
        self.raw(f'<rect x="{x0:.1f}" y="{y - 14}" width="{w:.1f}" height="{h}" rx="8" fill="url(#g-{color})" stroke="{EDGE[color]}" stroke-width="1.2" filter="url(#sh)"/>')
        self.text(x0 + w / 2, y + 5, text, WHITE, 12.5, "middle", "bold")
        if sub:
            self.text(x0 + w / 2, y + 22, sub, GREY, 11, "middle")

    def msg(self, x1, y1, x2, y2, label=None, color="w", dash=None, sub=None):
        self.flow(f"M {x1} {y1} L {x2} {y2}", color=color, dash=dash)
        if label:
            mx, my = (x1 + x2) / 2, (y1 + y2) / 2
            w = tw(label, 12) + 16
            self.raw(f'<rect x="{mx - w / 2:.1f}" y="{my - 22}" width="{w:.1f}" height="20" rx="6" fill="#0a0c10" fill-opacity="0.9"/>')
            self.text(mx, my - 8, label, {"w": WHITE}.get(color) or LIGHT[color], 12, "middle")
            if sub:
                self.text(mx, my + 16, sub, DIM, 11, "middle")

    def tick(self, x, y, text, color=DIM, anchor="end"):
        self.text(x, y + 4, text, color, 11.5, anchor)

    def note(self, x, y, lines, color=None, size=12, gap=19, anchor="start"):
        for i, ln in enumerate(lines):
            col, txt = (ln if isinstance(ln, tuple) else (color or GREY, ln))
            self.text(x, y + i * gap, txt, col, size, anchor)

    def ctx_legend(self, x, y, items=("proc", "soft", "timer")):
        names = {"proc": "程序自己的时间里", "soft": "软中断里(包到了)", "hard": "硬件中断里", "timer": "软中断里(定时器到点)"}
        for k in items:
            col = CTX[k]
            self.raw(f'<rect x="{x}" y="{y - 11}" width="14" height="14" rx="4" fill="url(#g-{col})" stroke="{EDGE[col]}" stroke-width="1.2"/>')
            self.text(x + 22, y, names[k], GREY, 12)
            x += 22 + tw(names[k], 12) + 26


FIGS = {}


def fig(fn):
    FIGS[fn.__name__] = fn
    return fn


# ====================================================================== H1：两条路通到同一份记录
@fig
def h1_objects():
    s = Fig(1200, 640, "H1 从 fd 到连接记录：两条路通到同一份记录", "程序拿 fd 找，包拿包头里的四个数找。地址和大小都是实测")
    s.panel(30, 86, 820, 236, "从上面来：程序的系统调用")
    s.card(48, 126, 150, 96, "blue", "程序", ["write(3, …)", "手里只有 fd = 3"])
    s.hl(198, 226, 174)
    s.card(230, 126, 168, 96, "purple", "进程的 fd 表")
    s.slots(246, 172, "pppg", 22, 6)
    for i, n in enumerate("0123"):
        s.text(246 + i * 28 + 11, 189, n, "#0a0c10", 12.5, "middle", "bold")
    s.text(246, 212, "3 号指着一个 file", GREY, 11.5)
    s.hl(398, 426, 174)
    s.card(430, 126, 190, 96, "purple", "file", ["192 字节", (LIGHT["purple"], "0xffff0000ca83ba80")])
    s.hl(620, 648, 174)
    s.card(652, 126, 186, 96, "purple", "socket", ["连 inode 共 832 字节", (LIGHT["purple"], "0xffff0000c34d7740")])
    s.note(48, 252, ["file：记着\"打开了一个东西\"，fork 后父子共用它", "socket：记着这是个 socket，下面用的是哪种协议"], GREY, 12)
    s.note(48, 296, [(DIM, "inode 号 1036341：/proc/进程号/fd 里的 socket:[1036341] 和 ss 里的 ino 是同一个")], size=11.5)

    s.raw(f'<rect x="880" y="230" width="290" height="184" rx="14" fill="url(#g-green)" stroke="{EDGE["green"]}" stroke-width="2" filter="url(#sh)"/>')
    s.text(1025, 262, "连接记录 sock", WHITE, 16, "middle", "bold")
    s.text(1025, 284, "2432 字节", LIGHT["green"], 13, "middle")
    s.text(1025, 304, "0xffff0000ca959c80", LIGHT["green"], 12, "middle")
    s.note(900, 332, ["下一个要发的  snd_nxt = 2757061583", "最早没确认的  snd_una = 2757061583", "下一个该收的  rcv_nxt = 3102572645",
                      "自己试的 10 个包 · 对方报的 65160 字节"], WHITE, 11.5, 18)
    s.flow("M 838 174 C 900 174, 960 190, 1000 226", label="socket 的 sk 指着它", lx=968, ly=180, lcolor=GREY)

    s.panel(30, 344, 820, 236, "从下面来：网卡上到的包")
    s.card(48, 384, 150, 96, "orange", "一个包", ["到了网卡", "包里没有 fd"])
    s.hl(198, 226, 432, color="orange")
    s.card(230, 384, 230, 96, "orange", "包头里的四个数", [(WHITE, "从 10.0.2.2 : 9000"), (WHITE, "到 10.0.1.2 : 53766")])
    s.hl(460, 488, 432, color="orange")
    s.card(492, 384, 346, 96, "purple", "全机共用的查找表", ["32768 个格子，开机时定的"])
    s.slots(508, 444, "....p.....g.......", 13, 4)
    s.note(48, 510, ["拿四个数算出一个格子号，到那一格里找连接记录", "握手的第一个包查不到连接，退一步只按端口找 listen 的那一份"], GREY, 12)
    s.flow("M 838 432 C 900 432, 960 440, 1000 418", color="orange", label="查到的是同一份", lx=968, ly=452)
    s.note(880, 470, ["同一份记录，一头挂在进程的 fd 表下面，", "一头挂在全机共用的表里。", (LIGHT["green"], "所以 fd 没了，包照样找得到它。")], WHITE, 12, 20)
    s.save("03-flow-h1-objects.svg")


# ====================================================================== H2：一生
@fig
def h2_life():
    s = Fig(1200, 820, "H2 一生里的 11 次状态变化", "4 次在程序自己的时间里(蓝点)，7 次在软中断里(橙点)。两侧的竖带是哪种对象在场")
    XC, XS = 400, 700
    s.lane(XC, 86, 770, "client", "blue")
    s.lane(XS, 86, 770, "server", "blue")

    def st(side, y, text, ctx, note=None, below=False):
        x = XC if side == "c" else XS
        w = tw(text, 12.5) + 30
        s.event(x - 16 if side == "c" else x + 16, y, text, "purple", w, anchor="end" if side == "c" else "start")
        s.raw(f'<circle cx="{x}" cy="{y}" r="6" fill="{LIGHT[CTX[ctx]]}" stroke="#0a0c10" stroke-width="2"/>')
        if note and below:
            s.text(x + 30 if side == "s" else x - 30, y + 32, note, GREY, 11.5, "start" if side == "s" else "end")
        elif note:
            s.text(x + 30 + w if side == "s" else x - 30 - w, y + 4, note, GREY, 11.5, "start" if side == "s" else "end")

    st("s", 150, "CLOSE → LISTEN", "proc", "listen()")
    st("c", 200, "CLOSE → SYN_SENT", "proc", "connect()")
    s.msg(XC + 8, 204, XS - 8, 238, "握手第一个包")
    s.msg(XS - 8, 254, XC + 8, 288, "握手第二个包")
    st("c", 296, "SYN_SENT → ESTABLISHED", "soft", "connect 返回")
    s.msg(XC + 8, 300, XS - 8, 334, "握手第三个包")
    st("s", 342, "LISTEN → SYN_RECV → ESTABLISHED", "soft", "连着两次，隔 24 微秒；accept 返回", True)
    s.msg(XC + 8, 412, XS - 8, 440, "hello", "blue")
    s.msg(XS - 8, 452, XC + 8, 480, "回声", "blue")
    st("c", 524, "ESTABLISHED → FIN_WAIT1", "proc", "close()")
    s.msg(XC + 8, 528, XS - 8, 562, "结束包")
    st("s", 570, "ESTABLISHED → CLOSE_WAIT", "soft")
    st("s", 610, "CLOSE_WAIT → LAST_ACK", "proc", "read 返回 0，close()", True)
    s.msg(XS - 8, 652, XC + 8, 682, "结束包 + 确认")
    st("c", 690, "FIN_WAIT1 → FIN_WAIT2 → CLOSE", "soft")
    s.msg(XC + 8, 696, XS - 8, 726, "确认")
    st("s", 734, "LAST_ACK → CLOSE", "soft")

    def band(x, y1, y2, color):
        s.raw(f'<rect x="{x}" y="{y1}" width="16" height="{y2 - y1}" rx="8" fill="{EDGE[color]}" fill-opacity="0.85"/>')

    s.text(30, 132, "client 这边在场的对象", DIM, 12, weight="bold")
    band(30, 190, 690, "green")
    s.note(54, 400, [(LIGHT["green"], "连接记录"), "2432 字节"], size=12, gap=17)
    band(30, 696, 770, "orange")
    s.note(54, 730, [(LIGHT["orange"], "小记录，守 60 秒"), "280 字节"], size=12, gap=17)
    s.text(1030, 132, "server 这边在场的对象", DIM, 12, weight="bold")
    band(1030, 150, 770, "purple")
    s.note(1054, 176, [(LIGHT["purple"], "listen 的那份"), "2432 字节"], size=12, gap=17)
    band(1100, 246, 336, "orange")
    s.note(1124, 286, [(LIGHT["orange"], "小记录"), "328 字节"], size=12, gap=17)
    band(1100, 342, 734, "green")
    s.note(1124, 520, [(LIGHT["green"], "连接记录"), "2432 字节"], size=12, gap=17)
    s.ctx_legend(420, 794, ("proc", "soft"))
    s.save("03-flow-h2-life.svg")


def seq4(h, title, sub, names=("client 的程序", "client 的内核", "server 的内核", "server 的程序")):
    """四条竖线的时序图：两边的程序、两边的内核，中间是 router。最左边一栏写时刻。"""
    s = Fig(1200, h, title, sub)
    X = [200, 450, 820, 1070]
    for x, n, c in zip(X, names, ("blue", "green", "green", "blue")):
        s.lane(x, 86, h - 44, n, c)
    mx = (X[1] + X[2]) / 2
    s.raw(f'<rect x="{mx - 34}" y="128" width="68" height="{h - 176}" rx="10" fill="#ffffff" fill-opacity="0.03"/>')
    s.text(mx, 148, "router", DIM, 11, "middle")
    s.text(mx, 164, "每段 10 毫秒", DIM, 10.5, "middle")
    s.text(24, 110, "时刻(毫秒)", DIM, 11)
    return s, X


def asleep(s, x, y1, y2, label="睡着", side="right"):
    s.raw(f'<line x1="{x}" y1="{y1}" x2="{x}" y2="{y2}" stroke="#8892a0" stroke-width="5" stroke-opacity="0.35" stroke-linecap="round"/>')
    if label:
        s.text(x + 12 if side == "right" else x - 12, (y1 + y2) / 2 + 4, label, DIM, 11.5, "start" if side == "right" else "end")


def wake(s, x1, y1, x2, y2, label="叫醒", off=(0, 0)):
    c1 = (x1 + (x2 - x1) * 0.35, y1 + 22)
    c2 = (x1 + (x2 - x1) * 0.7, y2 - 18)
    s.flow(f"M {x1} {y1} C {c1[0]:.0f} {c1[1]:.0f}, {c2[0]:.0f} {c2[1]:.0f}, {x2} {y2}", color="green", dash="6,5",
           label=label, lx=(x1 + x2) / 2 + off[0], ly=(y1 + y2) / 2 - 6 + off[1])


# ====================================================================== H3：建
@fig
def h3_build():
    s, X = seq4(800, "H3 建：三次握手是四阵，两边的程序都睡着", "握手的三个包全是内核在软中断里处理的。服务端到第三个包才建出 2432 字节的连接记录")
    s.event(X[3] + 6, 150, "socket() bind() listen()", "blue", 208)
    s.hl(X[3] - 100, X[2] + 130, 150, color="blue")
    s.event(X[2], 150, "建出 sock / socket / file", "green", 252, "CLOSE → LISTEN，挂进按端口找的表")
    s.event(X[3], 216, "accept()：队列空，睡下", "grey", 190)
    asleep(s, X[3], 232, 700)

    s.tick(24, 282, "+0.000", LIGHT["blue"], "start")
    s.event(X[0], 282, "connect()", "blue", 110)
    s.hl(X[0] + 57, X[1] - 112, 282, color="blue")
    s.event(X[1], 282, "挑端口，SYN_SENT", "blue", 216, "tcp_v4_connect → tcp_connect")
    asleep(s, X[0], 298, 556, side="left")
    s.msg(X[1] + 92, 292, X[2] - 138, 356, "握手第一个包")

    s.tick(24, 372, "+10.701", LIGHT["orange"], "start")
    s.event(X[2], 372, "查不到连接 → 按端口找到 listen 的", "orange", 270, "tcp_conn_request：只记 328 字节的小记录")
    s.msg(X[2] - 138, 404, X[1] + 108, 466, "握手第二个包")

    s.tick(24, 482, "+23.257", LIGHT["orange"], "start")
    s.event(X[1], 482, "SYN_SENT → ESTABLISHED", "orange", 210, "tcp_finish_connect")
    wake(s, X[1] - 108, 498, X[0] + 64, 562, off=(-22, -14))
    s.event(X[0], 572, "connect 返回", "blue", 122)
    s.msg(X[1] + 108, 496, X[2] - 152, 574, "握手第三个包")

    s.tick(24, 592, "+35.529", LIGHT["orange"], "start")
    s.event(X[2], 592, "核对小记录 → 建出 2432 字节的连接记录", "orange", 300, "tcp_check_req → tcp_create_openreq_child")
    s.event(X[2], 660, "挂进按四个数找的表，ESTABLISHED", "orange", 266, "放进\"等 accept\"的队列")
    wake(s, X[2] + 134, 672, X[3] - 70, 708)
    s.event(X[3], 718, "accept 返回：新的 fd 4", "blue", 188)
    s.ctx_legend(340, 780, ("proc", "soft"))
    s.save("03-flow-h3-build.svg")


def packet(s, x, y, parts, h=26):
    """画一个包：parts 是 [(名字, 宽, 颜色), ...]，从左到右拼起来。"""
    for name, w, col in parts:
        s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="5" fill="url(#g-{col})" stroke="{EDGE[col]}" stroke-width="1.1"/>')
        s.text(x + w / 2, y + h / 2 + 4, name, WHITE, 11, "middle")
        x += w + 3
    return x


ETH, IPH, TCPH, DATA = ("以太网头 14", 92, "red"), ("IP 头 20", 74, "orange"), ("TCP 头 32", 80, "green"), ("数据 6", 60, "blue")


# ====================================================================== H4：发
@fig
def h4_send():
    s = Fig(1200, 720, "H4 发：一次 write，从程序到网卡用了 0.032 毫秒", "全程在 echo_client 自己的时间里。每过一层，包前面多一个头")
    rows = [
        ("blue", "程序", "write(fd, \"hello\\n\", 6)", "+0.000", [DATA], "6 个字节在程序的内存里"),
        ("purple", "socket 层", "sock_write_iter", "+0.000", [DATA], "这个 fd 是个 socket，交给它的协议"),
        ("green", "TCP", "tcp_sendmsg → tcp_write_xmit → __tcp_transmit_skb", "+0.003", [TCPH, DATA], "拷进内核，挂进发送队列；过两个窗口；加 TCP 头"),
        ("orange", "IP", "__ip_queue_xmit → ip_output", "+0.023", [IPH, TCPH, DATA], "查路由：从哪块网卡出去；加 IP 头"),
        ("red", "网卡这一层", "__dev_queue_xmit → veth_xmit", "+0.027", [ETH, IPH, TCPH, DATA], "加以太网头，排队，交给网卡"),
    ]
    s.text(40, 108, "时刻(毫秒)", DIM, 11)
    for k, (col, name, fn, t, parts, what) in enumerate(rows):
        y = 124 + k * 108
        s.card(110, y, 720, 92, col)
        s.text(128, y + 30, name, WHITE, 15, weight="bold")
        s.text(232, y + 30, fn, LIGHT[col], 12.5)
        s.text(128, y + 54, what, GREY, 12)
        packet(s, 128, y + 60, parts)
        s.tick(40, y + 30, t, LIGHT["blue"], "start")
        if k < 4:
            s.vl(470, y + 92, y + 106)
    s.text(40, 124 + 5 * 108 + 6, "+0.032", LIGHT["blue"], 11.5)
    s.text(110, 124 + 5 * 108 + 6, "包交到了网卡手里", WHITE, 12.5)

    s.panel(860, 110, 310, 566, "连接记录这时的样子")
    s.card(876, 148, 278, 118, "green", "发送队列", ["这个包发出去的是副本", "原件留在队列里当底稿"])
    s.slots(892, 236, "f.......", 15, 5)
    s.text(1060, 248, "占 966 字节", LIGHT["green"], 12)
    s.card(876, 282, 278, 96, "red", "重发定时器：挂上", ["+0.049  tcp_rearm_rto", "到点没等到确认，它自己进来重发"])
    s.card(876, 394, 278, 96, "blue", "write 已经返回", ["+0.05 毫秒左右", "这时包才刚离开本机"])
    s.note(880, 520, [(WHITE, "write 返回 ≠ 发到了对方"), "对方收到还要 10 毫秒，", "确认回来还要 20 毫秒。", (LIGHT["green"], "底稿要等确认回来才删(见\"收\")")], size=12, gap=20)
    s.flow("M 830 386 C 852 386, 848 226, 872 212", color="green", dash="5,5")
    s.save("03-flow-h4-send.svg")


# ====================================================================== H4：收
@fig
def h4_recv():
    s = Fig(1200, 800, "H4 收：从包到网卡到叫醒程序 0.038 毫秒，程序一直睡着", "左边从下往上是软中断里的路，右边是程序自己的线。每过一层，包前面少一个头")
    s.text(40, 108, "时刻(毫秒)", DIM, 11)
    rows = [
        ("orange", "⑤ TCP：处理这个包", "tcp_rcv_established", "+11.041", [DATA], None),
        ("orange", "④ TCP：找到是哪条连接的", "tcp_v4_rcv", "+11.033", [TCPH, DATA], "拿包头里的四个数查表(+11.025)，找到连接记录"),
        ("orange", "③ IP 层", "ip_rcv → ip_local_deliver", "+11.023", [IPH, TCPH, DATA], "是给本机的，往上交"),
        ("orange", "② 软中断：取包", "process_backlog", "+11.021", [ETH, IPH, TCPH, DATA], "从网卡那边把包取出来"),
        ("grey", "① 包到了网卡", "", "+11.015", [ETH, IPH, TCPH, DATA], "真网卡这里先有一次硬件中断，只记一笔(见 H14)"),
    ]
    ys = [124, 316, 424, 532, 640]
    hs = [176, 92, 92, 92, 92]
    for (col, name, fn, t, parts, what), y, hh in zip(rows, ys, hs):
        s.card(110, y, 640, hh, col)
        s.text(128, y + 30, name, WHITE, 15, weight="bold")
        s.text(732, y + 30, fn, LIGHT[col], 12.5, "end")
        s.tick(40, y + 30, t, LIGHT["orange"] if col == "orange" else GREY, "start")
        if what:
            s.text(128, y + 54, what, GREY, 12)
            packet(s, 128, y + 60, parts)
    for y in (640, 532, 424, 316):
        s.vl(430, y - 2, y - 14, color="orange")
    # ⑤ 里面的四件事
    steps = [("+11.041", "看确认号：对方确认到的底稿可以删了", "tcp_ack"), ("+11.047", "数据挂进接收队列", "tcp_queue_rcv"),
             ("+11.053", "叫醒在 read 里等的程序", "sock_def_readable"), ("+11.066", "回一个确认给对方(程序这时还没醒)", "__tcp_send_ack")]
    for k, (t, what, fn) in enumerate(steps):
        yy = 124 + 44 + k * 31
        s.raw(f'<rect x="126" y="{yy}" width="608" height="26" rx="7" fill="#000000" fill-opacity="0.24"/>')
        s.text(138, yy + 18, t, LIGHT["orange"], 11.5)
        s.text(208, yy + 18, what, WHITE, 12.5)
        s.text(724, yy + 18, fn, GREY, 11.5, "end")

    # 程序一侧
    PX = 800
    s.panel(PX - 14, 110, 384, 520, "程序这一侧：echo_server 自己的时间里")
    s.card(PX, 148, 356, 62, "blue", "read(fd, buf, 1024)", ["接收队列是空的"])
    s.vl(PX + 178, 210, 228, color="blue")
    s.card(PX, 232, 356, 78, "grey", "睡下，让出 CPU", ["sk_wait_data", "把自己登记在连接记录的等待队列上"])
    s.vl(PX + 178, 310, 368, color="blue")
    s.card(PX, 372, 356, 78, "blue", "醒了：把 6 个字节拷给程序", [(LIGHT["blue"], "+11.090  skb_copy_datagram_iter"), "数据早就在队列里放好了"])
    s.vl(PX + 178, 450, 468, color="blue")
    s.card(PX, 472, 356, 62, "blue", "read 返回 6", [(LIGHT["blue"], "+11.108  接着 write 回声")])
    s.flow(f"M 734 229 C 770 229, 770 271, {PX - 4} 271", color="green", dash="6,5", label="叫醒", lx=768, ly=222)
    s.text(1010, 344, "0.037 毫秒后轮到它跑", DIM, 11.5)
    s.note(PX, 572, [(WHITE, "叫醒只是标成\"可以跑了\"。"), "什么时候真的跑起来，看调度。"], size=12, gap=19)
    s.note(PX, 664, [(WHITE, "这一路从 ② 到 ⑤，CPU 上的任务是"), (WHITE, "<idle>(空转)，不是 echo_server。"), (LIGHT["green"], "包不等程序。")], size=12.5, gap=21)
    s.ctx_legend(110, 772, ("proc", "soft"))
    s.save("03-flow-h4-recv.svg")


# ====================================================================== H4：一来一回
@fig
def h4_roundtrip():
    s, X = seq4(800, "H4 一来一回：四阵，34 毫秒", "程序自己做的只有两次 write、两次 read。收包、确认、叫醒、删底稿，都是内核在软中断里做的")
    asleep(s, X[3], 150, 330, label="睡在 read 里")
    s.tick(24, 150, "+0.000", LIGHT["blue"], "start")
    s.event(X[0], 150, "write(\"hello\")", "blue", 140)
    s.hl(X[0] + 72, X[1] - 118, 150, color="blue")
    s.event(X[1], 150, "0.032 毫秒走到网卡", "blue", 230, "包留在发送队列当底稿，上定时器")
    s.event(X[0], 216, "read()：空的，睡下", "grey", 160)
    asleep(s, X[0], 232, 520, side="left")
    s.msg(X[1] + 118, 164, X[2] - 120, 262, "hello，6 字节", "blue")

    s.tick(24, 278, "+11.015", LIGHT["orange"], "start")
    s.event(X[2], 278, "挂进接收队列，叫醒程序", "orange", 232, "+11.066 回确认，程序还没醒")
    wake(s, X[2] + 118, 290, X[3] - 82, 334)
    s.event(X[3], 344, "read 返回 6 → write 回声", "blue", 210, "+11.090 醒来；+11.108 write")
    s.hl(X[3] - 107, X[2] + 100, 386, color="blue")
    s.event(X[2], 392, "0.016 毫秒走到网卡", "blue", 196, "回声也留底稿")
    s.msg(X[2] - 118, 300, X[1] + 128, 420, "确认")
    s.msg(X[2] - 100, 406, X[1] + 128, 452, "回声，6 字节", "blue")

    s.tick(24, 450, "+21.671", LIGHT["orange"], "start")
    s.event(X[1], 440, "确认到了：删掉 hello 的底稿", "orange", 250, "+21.682 tcp_clean_rtx_queue，撤定时器")
    s.event(X[1], 510, "回声到了：挂进接收队列，叫醒", "orange", 250, "+21.695 回确认")
    wake(s, X[1] - 128, 522, X[0] + 62, 566)
    s.event(X[0], 576, "read 返回 6", "blue", 120, "+21.704")
    s.msg(X[1] + 128, 532, X[2] - 128, 640, "确认")

    s.tick(24, 656, "+33.964", LIGHT["orange"], "start")
    s.event(X[2], 656, "确认到了：删掉回声的底稿", "orange", 246, "+33.969 tcp_clean_rtx_queue")
    asleep(s, X[3], 410, 720, label="又睡在 read 里")
    s.ctx_legend(340, 780, ("proc", "soft"))
    s.save("03-flow-h4-roundtrip.svg")


# ====================================================================== H5：关
@fig
def h5_close():
    s, X = seq4(780, "H5 关：三个包；先关的一头换成小记录再守 60 秒", "客户端的 close 一发出结束包就返回了。后面处理对方的结束包、回确认、释放记录，全是内核做的")
    asleep(s, X[3], 150, 300, label="睡在 read 里")
    s.tick(24, 150, "+0.000", LIGHT["blue"], "start")
    s.event(X[0], 150, "close()", "blue", 100)
    s.hl(X[0] + 52, X[1] - 118, 150, color="blue")
    s.event(X[1], 150, "ESTABLISHED → FIN_WAIT1", "blue", 232, "tcp_close → tcp_send_fin")
    s.event(X[0], 216, "close 返回，程序退出", "grey", 176)
    s.raw(f'<line x1="{X[0] - 12}" y1="252" x2="{X[0] + 12}" y2="252" stroke="{LIGHT["red"]}" stroke-width="3" stroke-linecap="round"/>')
    s.text(X[0], 276, "程序已经不在了", LIGHT["red"], 11.5, "middle")
    s.msg(X[1] + 118, 164, X[2] - 112, 250, "结束包")

    s.tick(24, 266, "+10.255", LIGHT["orange"], "start")
    s.event(X[2], 266, "ESTABLISHED → CLOSE_WAIT", "orange", 220, "tcp_fin：对方发完了，叫醒程序")
    wake(s, X[2] + 112, 278, X[3] - 92, 308)
    s.event(X[3], 318, "read 返回 0 → close()", "blue", 180, "+10.284")
    s.hl(X[3] - 92, X[2] + 112, 362, color="blue")
    s.event(X[2], 368, "CLOSE_WAIT → LAST_ACK", "blue", 220, "发自己的结束包，带着确认")
    s.msg(X[2] - 112, 382, X[1] + 132, 468, "结束包 + 确认")

    s.tick(24, 484, "+21.300", LIGHT["orange"], "start")
    s.event(X[1], 484, "FIN_WAIT1 → FIN_WAIT2 → CLOSE", "orange", 258, "回确认；tcp_time_wait")
    s.card(X[1] - 129, 532, 258, 78, "green", "2432 字节的连接记录：释放", [(LIGHT["orange"], "换成 280 字节的小记录，守 60 秒"), "ss 里显示 TIME-WAIT"])
    s.msg(X[1] + 132, 498, X[2] - 112, 640, "确认")

    s.tick(24, 656, "+33.872", LIGHT["orange"], "start")
    s.event(X[2], 656, "LAST_ACK → CLOSE", "orange", 220, "连接记录释放，什么都不留")
    s.note(X[0] - 110, 330, ["从这里往下，client 这边", "没有任何程序参与。"], DIM, 11.5, 17)
    s.ctx_legend(340, 760, ("proc", "soft"))
    s.save("03-flow-h5-close.svg")


def stat(s, x, y, num, label, color="green", w=124):
    """一个数字牌：上面大数字，下面一行说明。"""
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="62" rx="10" fill="#000000" fill-opacity="0.26" stroke="{EDGE[color]}" stroke-opacity="0.6" stroke-width="1"/>')
    s.text(x + w / 2, y + 28, str(num), LIGHT[color], 20, "middle", "bold")
    s.text(x + w / 2, y + 49, label, GREY, 11.5, "middle")


# ====================================================================== H6：异常结束
@fig
def h6_abnormal():
    s = Fig(1200, 800, "H6 异常结束的四种", "程序看到的是 read 或 connect 的返回值；内核里发生的事各不相同")
    P = [(30, 88), (614, 88), (30, 444), (614, 444)]
    for (px, py), name in zip(P, ("一、程序被 kill -9", "二、程序退出时，收下的数据还没读", "三、对方不见了(路断了)", "四、连一个没人 listen 的端口")):
        s.panel(px, py, 556, 336)
        s.text(px + 18, py + 30, name, WHITE, 15, weight="bold")

    # 一
    px, py = P[0]
    s.card(px + 18, py + 52, 150, 84, "grey", "echo_client", ["被杀，来不及 close"])
    s.hl(px + 168, px + 192, py + 94)
    s.card(px + 196, py + 52, 342, 84, "blue", "内核替它把每个 fd 都 close", [(LIGHT["blue"], "do_exit → sock_close → tcp_close → tcp_send_fin")])
    s.vl(px + 367, py + 136, py + 172)
    s.pill(px + 367, py + 176, "结束包", "w", anchor="middle")
    s.vl(px + 367, py + 200, py + 226)
    s.card(px + 196, py + 230, 342, 62, "blue", "对方的程序：read 返回 0", ["和正常关闭没有区别"])
    s.note(px + 18, py + 178, ["走的就是正常", "关闭那条路"], GREY, 12, 19)
    s.pill(px + 18, py + 300, "对方看到：对方发完了", "green")

    # 二
    px, py = P[1]
    s.card(px + 18, py + 52, 236, 84, "green", "接收队列里还有 100 字节没读")
    s.slots(px + 34, py + 100, "ffffff..", 15, 5)
    s.hl(px + 254, px + 278, py + 94)
    s.card(px + 282, py + 52, 256, 84, "blue", "tcp_close：不发结束包", [(LIGHT["red"], "改发复位包"), "原因 TCP_ABORT_ON_CLOSE"])
    s.vl(px + 410, py + 136, py + 172, color="red")
    s.pill(px + 410, py + 176, "复位包(标志 R)", "red", anchor="middle")
    s.vl(px + 410, py + 200, py + 226, color="red")
    s.card(px + 282, py + 230, 256, 62, "red", "对方的程序：read 报错", [(WHITE, "Connection reset by peer")])
    s.note(px + 18, py + 178, ["正常关闭等于告诉对方", "\"你发的我都收下了\"。", "这里是假话，所以换成复位。"], GREY, 12, 19)
    s.pill(px + 18, py + 300, "对方看到：数据没被读走", "red")

    # 三：时间线
    px, py = P[2]
    x0, sc = px + 30, 34.0
    s.raw(f'<line x1="{x0}" y1="{py + 150}" x2="{x0 + 15 * sc}" y2="{py + 150}" stroke="#5c6675" stroke-width="2"/>')
    for t in (0, 5, 10, 15):
        s.raw(f'<line x1="{x0 + t * sc}" y1="{py + 150}" x2="{x0 + t * sc}" y2="{py + 157}" stroke="#5c6675" stroke-width="1.5"/>')
        s.text(x0 + t * sc, py + 172, f"{t} 秒", DIM, 11, "middle")
    s.raw(f'<circle cx="{x0}" cy="{py + 150}" r="6" fill="{LIGHT["blue"]}"/>')
    s.text(x0 - 6, py + 62, "write 返回成功", LIGHT["blue"], 12)
    s.raw(f'<line x1="{x0}" y1="{py + 70}" x2="{x0}" y2="{py + 142}" stroke="{EDGE["blue"]}" stroke-width="1.5"/>')
    for k, t in enumerate((0.227, 0.462, 0.918, 1.868, 3.725, 7.370)):
        tx = x0 + t * sc
        s.raw(f'<line x1="{tx:.1f}" y1="{py + 116}" x2="{tx:.1f}" y2="{py + 150}" stroke="{LIGHT["red"]}" stroke-width="2.4" stroke-linecap="round"/>')
        s.raw(f'<circle cx="{tx:.1f}" cy="{py + 112}" r="4" fill="{LIGHT["red"]}"/>')
    s.text(x0 + 104, py + 62, "定时器进来重发 6 次：+0.23 +0.46 +0.92 +1.87 +3.73 +7.37 秒", LIGHT["red"], 11.5)
    s.text(x0 + 104, py + 80, "间隔每次加倍，都在软中断里(当时 CPU 上是空转任务)", GREY, 11)
    ex = x0 + 14.602 * sc
    s.raw(f'<line x1="{ex:.1f}" y1="{py + 96}" x2="{ex:.1f}" y2="{py + 150}" stroke="{LIGHT["red"]}" stroke-width="2" stroke-dasharray="5,4"/>')
    s.text(ex - 8, py + 124, "+14.6 秒 放弃", LIGHT["red"], 12, "end")
    s.card(px + 18, py + 196, 520, 62, "red", "程序：14.6 秒后 read 才报错", [(WHITE, "Connection timed out")])
    s.note(px + 18, py + 282, ["同一个包重发几次才放弃由 tcp_retries2 定。默认 15，要等十几分钟；", "实验里调成了 5。"], GREY, 11.5, 18)

    # 四
    px, py = P[3]
    s.card(px + 18, py + 52, 168, 84, "blue", "connect()", ["发握手的第一个包"])
    s.hl(px + 186, px + 222, py + 94)
    s.card(px + 226, py + 52, 312, 84, "orange", "对方内核：两张表里都查不到", ["没有这条连接，9001 端口也没人 listen"])
    s.flow(f"M {px + 382} {py + 136} V {py + 190} H {px + 190}", color="red")
    s.pill(px + 290, py + 156, "复位包，25 毫秒后回来", "red", anchor="middle")
    s.card(px + 18, py + 162, 168, 62, "red", "connect 报错", [(WHITE, "Connection refused")])
    s.note(px + 18, py + 262, ["这个复位包是对方的内核回的，", "对方机器上没有任何程序参与。"], GREY, 12, 19)
    s.save("03-flow-h6-abnormal.svg")


# ====================================================================== H7：握手时排队的两处
@fig
def h7_queues():
    s = Fig(1200, 790, "H7 握手时排队的两个地方", "listen 时给的 backlog 管这两处。实测都是最多 backlog + 1 个")
    s.card(40, 108, 150, 76, "orange", "握手第一个包", ["到了"], align="middle")
    s.hl(190, 222, 146)
    s.card(226, 96, 300, 124, "purple", "握到一半的", ["每格一个 328 字节的小记录", "还不是连接"], badge="⑫")
    s.slots(246, 186, "aaa..", 18, 6)
    s.hl(526, 558, 146)
    s.card(562, 108, 150, 76, "orange", "握手第三个包", ["到了"], align="middle")
    s.hl(712, 744, 146)
    s.card(748, 96, 300, 124, "purple", "握完了、等 accept 的", ["每格一份 2432 字节的连接记录", "这时才建出来"], badge="⑬")
    s.slots(768, 186, "ggg..", 18, 6)
    s.hl(1048, 1076, 146)
    s.card(1080, 114, 90, 64, "blue", "accept()", align="middle")
    s.vl(376, 220, 250, color="purple")
    s.card(226, 254, 300, 76, "purple", "满了：不留记录，改用 cookie", ["把要记的东西算进回包的起始编号里", "第三个包带着它回来，再验一遍"], size=13)
    s.vl(898, 220, 250, color="red")
    s.card(748, 254, 300, 76, "red", "满了：丢掉第三个包", ["不建连接记录，也不通知对方", "对方以为连上了"], size=13)

    s.panel(30, 356, 556, 404, "实测一：listen(backlog=2) 之后不 accept，6 个连接同时来", True)
    stat(s, 48, 396, 6, "客户端 connect 成功", "blue", 164)
    stat(s, 222, 396, 3, "服务端真有的连接", "green", 164)
    stat(s, 396, 396, 3, "改用 cookie 的握手", "purple", 164)
    stat(s, 48, 470, 18, "因为 ⑬ 满了丢掉的包", "red", 164)
    stat(s, 222, 470, 0, "发出的复位包", "grey", 164)
    stat(s, 396, 470, 3, "3 秒里数据重发的次数", "red", 164)
    for i in range(6):
        ok = i < 3
        cy = 566 + i * 28
        s.raw(f'<circle cx="62" cy="{cy}" r="7" fill="{LIGHT["blue"]}"/>')
        s.text(78, cy + 4, f"第 {i + 1} 个：connect 成功", GREY, 11.5)
        s.flow(f"M 214 {cy} H 300", color="green" if ok else "purple", sw=1.8)
        s.text(308, cy + 4, "服务端有这条连接，5 个字节被确认" if ok else "服务端没有它，5 个字节一直在重发", LIGHT["green"] if ok else LIGHT["red"], 11.5)
    s.text(48, 748, "两端对\"连没连上\"的看法不一致，而且没有人通知客户端", WHITE, 12)

    s.panel(614, 356, 556, 196, "实测二：握手的第二个包全被丢掉，12 个连接同时来", True)
    stat(s, 632, 396, 5, "停在半路的(SYN-RECV)", "orange", 164)
    stat(s, 806, 396, 21, "改用 cookie 的次数", "purple", 164)
    stat(s, 980, 396, 0, "客户端 connect 成功", "grey", 164)
    s.note(632, 484, ["留小记录的只有 5 个(backlog 是 4)，其余 7 个连同它们的重试", "都没有占位置。内核日志：Possible SYN flooding … Sending cookies."], GREY, 11.5, 18)

    s.panel(614, 564, 556, 196, "实测三：把丢包的规则撤掉，那 5 个还占着位置，再连 3 个", True)
    stat(s, 632, 604, 3, "客户端 connect 成功", "blue", 164)
    stat(s, 806, 604, 3, "cookie 验过、建成连接", "purple", 164)
    stat(s, 980, 604, 3, "服务端程序 accept 到", "green", 164)
    s.note(632, 692, ["这 3 条连接从头到尾没有占过\"握到一半\"的位置，", "是靠 cookie 握成的。"], GREY, 11.5, 18)
    s.save("03-flow-h7-queues.svg")


# ====================================================================== H8：重发的两条路
@fig
def h8_retransmit():
    s = Fig(1200, 600, "H8 重发的两条路", "每次重发的那一刻，录下\"是从哪里一路调用过来的\"。两种调用栈，对应两个入口")
    s.panel(30, 88, 540, 312, "第一条：等定时器到点(第三个入口)")
    s.panel(630, 88, 540, 312, "第二条：处理对方的确认时当场重发(第二个入口)")

    def chain(x, y, names, color):
        for k, n in enumerate(names):
            s.card(x, y + k * 62, 250, 44, color, shadow=False)
            s.text(x + 125, y + k * 62 + 27, n, WHITE, 12.5, "middle", "bold")
            if k < len(names) - 1:
                s.vl(x + 125, y + k * 62 + 44, y + k * 62 + 60, color=color)

    chain(60, 128, ["定时器到点", "call_timer_fn", "tcp_write_timer", "tcp_retransmit_timer"], "red")
    stat(s, 350, 128, 4, "次，普通的超时重发", "red", 196)
    stat(s, 350, 204, 1, "次，不经过最后一格：试探", "red", 196)
    s.note(350, 296, [(WHITE, "实验：连接建好后路断 3 秒，"), (WHITE, "这期间发一行 hello"), "断着时这条连接身上：", "rto:888  backoff:2  cwnd:1", "等待时间加倍了 2 次，上限砍到 1"], size=12, gap=19)
    chain(660, 128, ["一个包到了(对方的确认)", "tcp_v4_rcv → tcp_rcv_established", "tcp_ack", "tcp_xmit_recovery"], "orange")
    stat(s, 950, 128, 3, "次，全部从这条路补上", "orange", 196)
    stat(s, 950, 204, 0, "次超时", "grey", 196)
    s.note(950, 296, [(WHITE, "实验：窄路上传 1000000 字节，"), (WHITE, "router 丢了 3 个包"), "对方在确认里说\"后面的收到了，", "中间缺一段\"，处理这个确认时", "当场补上"], size=12, gap=19)
    s.card(420, 432, 360, 64, "green", "__tcp_retransmit_skb", ["把发送队列里留着的底稿再发一遍"], align="middle")
    s.flow("M 185 358 V 464 H 416", color="red")
    s.flow("M 785 358 V 384 H 870 V 464 H 784", color="orange")
    s.note(40, 540, [(LIGHT["red"], "慢：至少等一个量出来的往返时间再加余量，连着超时还要加倍。但什么情况下都用得上，包括对方一个字都不回。")], size=12)
    s.note(40, 566, [(LIGHT["orange"], "快：确认一到就补。但要丢的包后面还有别的包到了对方，对方才说得出\"缺一段\"。丢的是最后一个包时用不上。")], size=12)
    s.save("03-flow-h8-retransmit.svg")


# ====================================================================== H10：两个缓冲区
@fig
def h10_buffers():
    s = Fig(1200, 800, "H10 两个缓冲区：write 在哪里等、谁放行；接收缓冲区自己变大", "上半是发送这一头，下半是接收这一头")
    s.panel(30, 88, 1140, 372, "发送这一头：接收方每秒只读 100000 字节，发送方一口气 write 1000000 字节")
    s.card(48, 128, 200, 110, "blue", "程序：write", ["一口气要写 1000000 字节"])
    s.pill(64, 200, "睡在 sk_stream_wait_memory", "grey", size=11.5)
    s.hl(248, 284, 183)
    s.card(288, 128, 340, 110, "green", "发送队列：满了", ["上限 tb 131072 字节", (LIGHT["red"], "现在占着 w 155918 字节")])
    s.slots(304, 214, "ffffaaaaaaaaaaaax", 14, 4)
    s.hl(628, 664, 183)
    s.card(668, 128, 250, 110, "orange", "tcp_write_xmit：不让发", ["对方报的窗口只剩 13086 字节", (LIGHT["orange"], "还有 136112 字节排着没发")])
    s.hl(918, 954, 183)
    s.card(958, 128, 196, 110, "grey", "对方", ["程序读得慢", "接收队列是满的"])

    s.text(288, 288, "谁来放行：对方的确认回来(软中断里)，从右往左", WHITE, 13, weight="bold")
    s.card(958, 306, 196, 70, "orange", "确认到了", ["对方读走了一些"])
    s.hl(954, 922, 341, color="orange")
    s.card(668, 306, 250, 70, "orange", "删掉被确认的底稿", ["tcp_clean_rtx_queue"])
    s.hl(664, 632, 341, color="orange")
    s.card(288, 306, 340, 70, "orange", "看看腾出的地方够不够", ["sk_stream_write_space"])
    stat(s, 300, 392, 19, "1 秒里看了这么多次", "orange", 156)
    stat(s, 464, 392, 1, "只有这么多次够了、叫醒", "green", 156)
    s.flow("M 284 341 C 230 341, 150 300, 148 244", color="green", dash="6,5", label="叫醒", lx=200, ly=304)
    s.note(668, 404, ["腾出一点点地方不值得叫醒程序：", "它醒来写一小块，马上又得睡。"], GREY, 12, 19)

    s.panel(30, 476, 1140, 296, "接收这一头：路宽、不限速传 3000000 字节。内核每次调接收缓冲区的上限都记一行")
    vals = [("+0 毫秒", 131072, 88064), ("+73.7 毫秒", 475814, 336896), ("+120.1 毫秒", 555249, 379904), ("+285.0 毫秒", 555249, 367104)]
    bx, by, bh = 70, 730, 170
    for k, (t, rb, wnd) in enumerate(vals):
        x0 = bx + k * 150
        h1, h2 = bh * rb / 600000, bh * wnd / 600000
        s.raw(f'<rect x="{x0}" y="{by - h1:.1f}" width="74" height="{h1:.1f}" rx="6" fill="url(#g-green)" stroke="{EDGE["green"]}" stroke-width="1.2"/>')
        s.raw(f'<rect x="{x0 + 14}" y="{by - h2:.1f}" width="46" height="{h2:.1f}" rx="5" fill="{LIGHT["purple"]}" fill-opacity="0.55"/>')
        s.text(x0 + 37, by - h1 - 8, str(rb), LIGHT["green"], 12, "middle", "bold")
        s.text(x0 + 37, by + 18, t, GREY, 11.5, "middle")
    s.raw(f'<rect x="700" y="520" width="16" height="16" rx="4" fill="url(#g-green)" stroke="{EDGE["green"]}"/>')
    s.text(724, 533, "接收缓冲区的上限(字节)", GREY, 12)
    s.raw(f'<rect x="700" y="548" width="16" height="16" rx="4" fill="{LIGHT["purple"]}" fill-opacity="0.55"/>')
    s.text(724, 561, "这时报给对方的窗口：88064 → 336896 → 379904 → 367104", GREY, 12)
    s.note(700, 600, [(WHITE, "起步 131072 字节，0.12 秒里涨到四倍多。"), "内核看程序每个往返时间里读走了多少，读得多就往上调。",
                      "定小了：路再宽也被接收窗口卡住。", "定大了：每条连接都占一大块内存，而一台机器上有很多连接。",
                      (DIM, "最大能调到 30545152 字节")], size=12, gap=21)
    s.save("03-flow-h10-buffers.svg")


# ====================================================================== H11：保活
@fig
def h11_keepalive():
    s = Fig(1200, 600, "H11 保活：连接闲着，对方不见了，靠定时器发现", "两边的程序从头到尾什么都没做。客户端的程序一直睡在 read 里")
    x0, sc, ya = 110, 104.0, 300
    s.raw(f'<line x1="{x0}" y1="{ya}" x2="{x0 + 10 * sc}" y2="{ya}" stroke="#5c6675" stroke-width="2"/>')
    for t in range(0, 11):
        s.raw(f'<line x1="{x0 + t * sc}" y1="{ya}" x2="{x0 + t * sc}" y2="{ya + 7}" stroke="#5c6675" stroke-width="1.5"/>')
        s.text(x0 + t * sc, ya + 24, f"{t} 秒", DIM, 11, "middle")
    s.text(40, 190, "client 的内核", LIGHT["green"], 12.5, weight="bold")
    s.text(40, 208, "(定时器到点)", DIM, 11)
    s.text(110, 366, "client 的程序", LIGHT["blue"], 12.5, weight="bold")
    # 问和答
    for t, ok in ((2.03, True), (4.08, True), (6.13, False), (7.15, False), (8.17, False)):
        tx = x0 + t * sc
        col = "green" if ok else "red"
        s.flow(f"M {tx:.0f} {ya - 6} V {ya - 96}", color=col, sw=2)
        s.pill(tx, ya - 124, "问一句", col, anchor="middle", size=11.5)
        s.text(tx, ya - 134, "回了" if ok else "没有回音", LIGHT[col], 11.5, "middle")
    cx = x0 + 5.5 * sc
    s.raw(f'<line x1="{cx}" y1="{ya - 170}" x2="{cx}" y2="{ya + 110}" stroke="{LIGHT["red"]}" stroke-width="2" stroke-dasharray="6,5"/>')
    s.text(cx + 8, ya - 160, "5.5 秒：路断了", LIGHT["red"], 12)
    rx = x0 + 9.2 * sc
    s.raw(f'<circle cx="{rx:.0f}" cy="{ya}" r="7" fill="{LIGHT["red"]}"/>')
    s.text(rx, ya - 16, "发复位包，放弃", LIGHT["red"], 11.5, "middle")
    # 程序
    s.raw(f'<rect x="{x0}" y="{ya + 78}" width="{9.2 * sc:.0f}" height="26" rx="13" fill="#8892a0" fill-opacity="0.22" stroke="#5c6675"/>')
    s.text(x0 + 4.6 * sc, ya + 96, "一直睡在 read 里", GREY, 12, "middle")
    s.card(860, ya + 124, 300, 62, "red", "9.2 秒：read 报错", [(WHITE, "Connection timed out")])
    s.note(110, ya + 150, [(WHITE, "这次的设置：闲 2 秒开始问，每 1 秒问一次，3 次没回音算断"), (DIM, "默认：闲 7200 秒才开始问，每 75 秒一次，9 次没回音算断"),
                           "问的那个包不带数据，对方的内核回一个确认，两边的程序都不知道。"], size=12, gap=21)
    s.note(110, 110, ["没有保活的话：一条闲着的连接，对方突然断电，这一头没有数据要发，就不会有重发，也就永远发现不了。"], GREY, 12)
    s.save("03-flow-h11-keepalive.svg")


# ====================================================================== H12：小包合并和延迟确认
@fig
def h12_nagle():
    s = Fig(1200, 800, "H12 小包合并遇上延迟确认：两边互相等", "客户端每轮先后 write 两次、各 10 字节；服务端凑满 20 字节才回 1 字节。来回一趟约 20 毫秒")
    sc, y0 = 5.6, 170

    def side(px, title, total, color):
        s.panel(px, 88, 556, 682)
        s.text(px + 18, 116, title, WHITE, 15, weight="bold")
        s.pill(px + 538, 98, f"一轮 {total} 毫秒", color, anchor="end")
        xc, xs = px + 150, px + 410
        s.lane(xc, 130, 750, "client 的内核", "green")
        s.lane(xs, 130, 750, "server 的内核", "green")
        return xc, xs

    def y(t):
        return y0 + t * sc

    # 左：默认
    xc, xs = side(30, "默认设置", 98, "red")
    s.event(xc, y(0) + 8, "write 第 1 块：马上发", "blue", 170)
    s.msg(xc + 86, y(0) + 14, xs - 8, y(10) + 8, "10 字节", "blue")
    s.raw(f'<rect x="{xc - 110}" y="{y(4) + 8}" width="20" height="{y(73) - y(4) - 8:.0f}" rx="10" fill="{EDGE["orange"]}" fill-opacity="0.8"/>')
    s.note(xc - 84, y(26), [(LIGHT["orange"], "write 第 2 块："), (LIGHT["orange"], "先不发"), "有数据没确认，", "小块攒着"], size=11.5, gap=17)
    s.raw(f'<rect x="{xs + 94}" y="{y(10) + 8}" width="20" height="{y(63) - y(10) - 8:.0f}" rx="10" fill="{EDGE["red"]}" fill-opacity="0.8"/>')
    s.note(xs + 12, y(24), [(LIGHT["red"], "收到 10 字节"), "没凑满 20，", "没数据可回；", "确认先不回"], size=11.5, gap=17)
    s.event(xs, y(63), "延迟确认的定时器到点", "red", 176)
    s.msg(xs - 8, y(63) + 12, xc + 8, y(73), "确认")
    s.event(xc, y(73) + 12, "确认到了：发第 2 块", "orange", 164)
    s.msg(xc + 84, y(73) + 20, xs - 8, y(83) + 16, "10 字节", "blue")
    s.event(xs, y(83) + 26, "凑满 20：回 1 字节", "blue", 160)
    s.msg(xs - 82, y(83) + 34, xc + 8, y(96) + 20, "1 字节", "blue")
    s.event(xc, y(96) + 30, "read 返回", "blue", 96)
    s.tick(xc - 124, y(0) + 8, "0", DIM)
    s.tick(xc - 124, y(73) + 12, "73 毫秒", LIGHT["orange"])
    s.tick(xc - 124, y(96) + 30, "98 毫秒", LIGHT["red"])
    # 右：关掉合并
    xc, xs = side(614, "客户端关掉小包合并(TCP_NODELAY)", 27, "green")
    s.event(xc, y(0) + 8, "两块连着发出去", "blue", 150)
    s.msg(xc + 76, y(0) + 10, xs - 8, y(10), "10 字节 × 2", "blue")
    s.msg(xc + 76, y(3) + 12, xs - 8, y(13) + 4, None, "blue")
    s.event(xs, y(12) + 16, "凑满 20：回 1 字节", "blue", 160)
    s.msg(xs - 82, y(12) + 24, xc + 8, y(24) + 8, "1 字节", "blue")
    s.event(xc, y(24) + 18, "read 返回", "blue", 96)
    s.tick(xc - 60, y(24) + 18, "27 毫秒", LIGHT["green"])
    s.note(xc - 100, y(48), [(WHITE, "两个办法各自都是为了少发包："), "小包合并(发送方)：有数据没确认时，新来的小块先攒着",
                             "延迟确认(接收方)：先不回确认，等有数据可以顺路带", "",
                             (WHITE, "碰到一起就互相等，"), (WHITE, "解开的是延迟确认的定时器。"), (DIM, "20 轮里它到点了 35 次")], size=12, gap=21)
    s.save("03-flow-h12-nagle.svg")


# ====================================================================== H13：合并和拆分
@fig
def h13_offload():
    s = Fig(1200, 660, "H13 网卡一侧的合并和拆分", "传 1000000 字节，数三样：发送方的 TCP 往下交了几次，线上抓到几个包，接收方的 TCP 从下面收到几次")
    cols = [(250, "发送方的 TCP 往下交"), (560, "线上抓到的"), (870, "接收方的 TCP 收到")]
    for cx, name in cols:
        s.text(cx + 130, 112, name, DIM, 12.5, "middle", "bold")

    def big(x, y, n, col="green"):
        for i in range(n):
            s.raw(f'<rect x="{x + i * 42}" y="{y}" width="38" height="30" rx="5" fill="url(#g-{col})" stroke="{EDGE[col]}" stroke-width="1.1"/>')

    def small(x, y, col="orange"):
        for r in range(3):
            for c in range(28):
                s.raw(f'<rect x="{x + c * 9}" y="{y + r * 11}" width="7" height="8" rx="1.5" fill="{LIGHT[col]}" fill-opacity="0.85"/>')

    rows = [("一、默认", "发的时候晚拆，收的时候先合", ("82 次", "平均每次 12195 字节"), ("83 行", "最大一行 55024 字节"), ("81 次", ""), "0.23 秒", (True, True, True)),
            ("二、全关掉", "拆和合都不做", ("89 次", "平均每次 11235 字节"), ("698 行", "每行最多 1448 字节"), ("697 次", "是原来的 8 倍多"), "0.37 秒", (True, False, False)),
            ("三、只开接收方的合并", "线上还是小包，上来之前先合", ("73 次", ""), ("693 行", "每行最多 1448 字节"), ("73 次", "又回到大块"), "0.20 秒", (True, False, True))]
    for k, (name, what, a, b, c, t, shape) in enumerate(rows):
        y = 130 + k * 168
        s.panel(30, y, 1140, 152, None, k == 1)
        s.text(48, y + 34, name, WHITE, 14.5, weight="bold")
        s.text(48, y + 58, what, GREY, 12)
        s.pill(48, y + 104, "传完用了 " + t, "red" if k == 1 else "green")
        for (cx, _), (n1, n2), isbig, col in zip(cols, (a, b, c), shape, ("green", "orange", "green")):
            if isbig:
                big(cx + 4, y + 22, 6, col)
            else:
                small(cx + 4, y + 22, col)
            s.text(cx + 4, y + 88, n1, LIGHT["red"] if (k == 1 and cx == 870) else WHITE, 17, weight="bold")
            if n2:
                s.text(cx + 4, y + 110, n2, GREY, 12)
        s.hl(512, 552, y + 38)
        s.hl(822, 862, y + 38)
    s.note(48, 646, [(WHITE, "每个包往上往下走一遍，要查表、拿锁、过两层检查，这些开销按\"个\"算，不按字节算。所以协议栈里尽量走大块。")], size=12)
    s.save("03-flow-h13-offload.svg")


# ====================================================================== H14：真网卡
@fig
def h14_nic():
    s = Fig(1200, 620, "H14 真网卡：硬件中断只记一笔，活在软中断里干", "虚拟机自己的网卡 eth0，从虚拟机外面下载 20 兆字节。下面是其中连着的一段，时刻的单位是毫秒")
    steps = [("red", "硬件中断", "网卡：有包到了", "+0.000", "d.h1."), ("orange", "软中断开始", "NET_RX = 收包", "+0.001", "..s1."),
             ("orange", "从网卡取包", "virtnet_poll", "+0.002", "..s1."), ("orange", "IP → TCP，查到连接", "tcp_v4_rcv", "+0.007", "..s1."),
             ("orange", "挂进接收队列，叫醒 curl", "sock_def_readable", "+0.010", "..s2.")]
    x = 40
    for k, (col, name, fn, t, flag) in enumerate(steps):
        w = 204
        s.card(x, 150, w, 116, col, name, [(LIGHT[col], fn)])
        s.pill(x + 14, 228, t, col, size=11.5)
        s.text(x + w - 14, 245, flag, GREY, 12, "end")
        if k < len(steps) - 1:
            s.hl(x + w, x + w + 22, 208, color="orange")
        x += w + 26
    s.text(40, 132, "标志栏第三个字符：h = 在硬件中断里，s = 在软中断里。任务名一栏都是 <idle>：CPU 本来闲着", DIM, 12)
    # 被打断
    s.card(710, 296, 300, 84, "red", "做到一半，又来一次硬件中断", [(LIGHT["red"], "+0.009   d.H2.   大写 H：打断的是软中断"), "记一笔就走，软中断接着做完"])
    s.flow("M 860 296 V 270", color="red")
    s.note(40, 318, [(WHITE, "为什么分两步"), "硬件中断进行时别的中断进不来，必须尽快结束，所以它只记一笔。", "处理一个包要走完 IP 和 TCP 两层、要动连接记录，快不了，",
                     "所以放到稍后的软中断里做，而且做的时候可以被打断。"], size=12, gap=20)
    s.panel(30, 420, 1140, 170, "整次下载的计数")
    stat(s, 48, 458, 5793, "硬件中断", "red", 200)
    stat(s, 262, 458, 5780, "软中断(收包)", "orange", 200)
    stat(s, 476, 458, 6261, "走到 tcp_v4_rcv", "orange", 200)
    stat(s, 690, 458, 693, "叫醒 curl", "green", 200)
    stat(s, 904, 458, "4 / 64", "一轮取的包 / 一轮最多", "grey", 248)
    s.note(48, 552, ["/proc/interrupts 里这块网卡的中断计数：246811 → 252604，正好多了 5793。两处对得上。"], GREY, 12)
    s.save("03-flow-h14-nic.svg")


@fig
def h14_rps():
    s = Fig(1200, 620, "H14 多个 CPU 怎么分：同一条连接的包总是去同一个 CPU", "4 个下载同时开。圆的大小是这条连接在这个 CPU 上被处理的次数")
    colors = ["blue", "green", "orange", "purple"]

    def grid(px, title, data, names):
        s.panel(px, 88, 556, 440, title, True)
        for c in range(4):
            cx = px + 150 + c * 100
            s.raw(f'<rect x="{cx - 44}" y="{128}" width="88" height="380" rx="10" fill="#ffffff" fill-opacity="0.03"/>')
            s.text(cx, 150, f"CPU{c}", DIM, 12.5, "middle", "bold")
        for r in range(4):
            cy = 200 + r * 78
            s.text(px + 18, cy + 4, names[r], LIGHT[colors[r]], 12, weight="bold")
            for c in range(4):
                v = data[r][c]
                if not v:
                    continue
                cx = px + 150 + c * 100
                rad = max(4, (v / 5300) ** 0.5 * 32)
                s.raw(f'<circle cx="{cx}" cy="{cy}" r="{rad:.1f}" fill="url(#g-{colors[r]})" stroke="{EDGE[colors[r]]}" stroke-width="1.4"/>')
                if v > 1000:
                    s.text(cx, cy + 4, str(v), WHITE, 12, "middle", "bold")

    grid(30, "默认：网卡只有一个接收队列，中断都落在 CPU0",
         [[4891, 0, 0, 387], [4962, 340, 0, 0], [5285, 8, 0, 0], [4965, 0, 422, 0]], ["连接 45640", "连接 45642", "连接 45644", "连接 45646"])
    grid(614, "打开 RPS：按连接算一个数，决定交给哪个 CPU",
         [[0, 4834, 29, 0], [322, 74, 4354, 0], [0, 0, 4463, 35], [99, 0, 4659, 133]], ["连接 45664", "连接 45666", "连接 45668", "连接 45670"])
    s.note(40, 556, [(WHITE, "同一条连接的包要按顺序处理，还要拿同一把锁，所以不是来一个包轮一个 CPU，而是拿包头里那四个数算出去哪个。"),
                     "小圆是程序占着锁时进了待办、后来由程序自己在它所在的 CPU 上补做的。右边这次 4 条里有 3 条碰巧算到了同一个 CPU，连接多了才分得匀。"], size=12, gap=22)
    s.save("03-flow-h14-rps.svg")


# ====================================================================== H15：锁和待办队列
@fig
def h15_lock():
    s = Fig(1200, 660, "H15 包到的时候程序正占着记录：先记进待办，程序放手时自己补做", "去掉链路延迟传 21000000 字节，数接收方那条连接上每种情况发生了几次")
    s.card(470, 96, 260, 62, "orange", "一个包到了(软中断里)", ["按四个数查到了连接记录"], align="middle")
    s.vl(600, 158, 186, color="orange")
    s.raw(f'<rect x="420" y="190" width="360" height="46" rx="23" fill="#0a0c10" stroke="#e0e6f0" stroke-width="1.6"/>')
    s.text(600, 218, "程序这时正占着这份记录的锁吗？", WHITE, 13.5, "middle", "bold")
    # 没占着
    s.flow("M 420 213 H 250 V 286", color="orange", label="没占着", lx=330, ly=204, lcolor=LIGHT["green"])
    s.card(60, 290, 380, 96, "orange", "当场处理", [(LIGHT["orange"], "tcp_v4_do_rcv，从收包那条路 tcp_v4_rcv 调下来"), "在软中断里跑"])
    stat(s, 60, 400, 91, "次", "orange", 380)
    # 占着
    s.flow("M 780 213 H 950 V 286", color="purple", label="占着", lx=870, ly=204, lcolor=LIGHT["red"])
    s.card(760, 290, 380, 96, "purple", "不等，挂进记录的待办队列就走", [(LIGHT["purple"], "tcp_add_backlog")])
    s.slots(776, 352, "pppppp....", 15, 5)
    stat(s, 760, 400, 417, "次", "purple", 380)
    s.vl(950, 462, 492, color="blue")
    s.card(760, 496, 380, 96, "blue", "程序放开锁时，自己把待办里的包补着处理", [(LIGHT["blue"], "tcp_v4_do_rcv，从 release_sock 调下来"), "在程序自己的时间里跑：290 次(另有 1 次在关闭时)"])
    # 比例条
    total = 508
    s.text(60, 508, "这次传输里的 508 个包", WHITE, 13, weight="bold")
    s.raw(f'<rect x="60" y="522" width="{640 * 91 / total:.0f}" height="26" rx="6" fill="url(#g-orange)" stroke="{EDGE["orange"]}"/>')
    s.raw(f'<rect x="{60 + 640 * 91 / total + 4:.0f}" y="522" width="{640 * 417 / total - 4:.0f}" height="26" rx="6" fill="url(#g-purple)" stroke="{EDGE["purple"]}"/>')
    s.text(64, 568, "当场处理 91", LIGHT["orange"], 12)
    s.text(700, 568, "先进待办 417(五个里有四个)", LIGHT["purple"], 12, "end")
    s.note(60, 606, [(WHITE, "软中断不能睡、不能等，所以遇到占着就绕开；程序可以等，所以补做的活归程序。"),
                     "同一个函数 tcp_v4_do_rcv：91 次在软中断里跑，290 次在程序自己的时间里跑。"], size=12, gap=21)
    s.save("03-flow-h15-lock.svg")


# ====================================================================== H16：包的容器和两个队列
@fig
def h16_queues():
    s = Fig(1200, 600, "H16 一个 6 字节的包，在两个队列里各待了多久", "客户端发一行 hello。在四个时刻各看一眼：发送方的发送队列，接收方的接收队列")
    moments = [("①", "包交给下面去发了", "tcp_event_new_data_sent", "f", ".", "966 字节", "空"),
               ("②", "包放进接收队列", "tcp_queue_rcv", "f", "f", "966 字节", "966 字节"),
               ("③", "程序 read 拿走 6 字节", "tcp_cleanup_rbuf", "f", ".", "966 字节", "空"),
               ("④", "对方的确认处理完", "tcp_clean_rtx_queue", ".", ".", "0 字节", "空")]
    s.text(40, 250, "发送方的", LIGHT["green"], 12.5, weight="bold")
    s.text(40, 268, "发送队列", LIGHT["green"], 12.5, weight="bold")
    s.text(40, 366, "接收方的", LIGHT["blue"], 12.5, weight="bold")
    s.text(40, 384, "接收队列", LIGHT["blue"], 12.5, weight="bold")
    for k, (n, name, fn, sq, rq, sv, rv) in enumerate(moments):
        x = 130 + k * 262
        s.panel(x, 96, 246, 330)
        s.badge(x + 26, 124, n, "grey")
        s.text(x + 48, 129, name, WHITE, 13.5, weight="bold")
        s.text(x + 18, 156, fn, GREY, 11.5)
        s.card(x + 16, 218, 214, 76, "green", shadow=False)
        s.slots(x + 30, 236, sq + "....", 22, 7)
        s.text(x + 30, 282, "占 " + sv, LIGHT["green"] if sq == "f" else GREY, 12)
        s.card(x + 16, 334, 214, 76, "blue", shadow=False)
        s.slots(x + 30, 352, rq + "....", 22, 7)
        s.text(x + 30, 398, "占 " + rv if rq == "f" else rv, LIGHT["blue"] if rq == "f" else GREY, 12)
        if k < 3:
            s.hl(x + 248, x + 260, 260, color="d")
    # 底稿的跨度
    s.raw(f'<path d="M 146 196 V 186 H 898 V 196" fill="none" stroke="{LIGHT["green"]}" stroke-width="1.6"/>')
    s.text(522, 180, "① 到 ③：包已经发出去了，但底稿一直占着发送方 966 字节", LIGHT["green"], 12, "middle")
    s.card(40, 456, 520, 110, "grey", "数据 6 字节，连容器一共占 966 字节", ["容器本身 256 字节，其余是给数据和各层的头留的地方"])
    s.raw(f'<rect x="56" y="532" width="480" height="14" rx="5" fill="#ffffff" fill-opacity="0.12"/>')
    s.raw(f'<rect x="56" y="532" width="4" height="14" rx="2" fill="{LIGHT["blue"]}"/>')
    s.raw(f'<rect x="62" y="532" width="{480 * 256 / 966:.0f}" height="14" rx="4" fill="{LIGHT["purple"]}" fill-opacity="0.7"/>')
    s.note(600, 480, [(WHITE, "发出去 ≠ 可以扔：确认处理完(④)，发送队列才清空。"), (WHITE, "两边各有一份：同一个包，在两台机器的内核里各占一块内存。"),
                      "每一层只改容器上\"头从哪里开始\"的标记，不用每过一层把数据重拷一遍。"], size=12, gap=22)
    s.save("03-flow-h16-queues.svg")


# ====================================================================== H17：没被 accept 的连接
@fig
def h17_accept_data():
    s = Fig(1200, 640, "H17 没被 accept 的连接：排队的是连接记录，数据在各自记录的接收队列里", "服务端 listen 后先睡 3 秒不 accept；客户端连 3 个，各发 5 个字节")
    s.card(40, 110, 220, 110, "blue", "服务端的程序", ["睡着，还没 accept", (LIGHT["blue"], "手里只有 fd 3(listen 的)")])
    s.hl(260, 300, 165, color="blue", label="fd 3", lx=280, ly=156)
    s.raw(f'<rect x="304" y="96" width="560" height="330" rx="14" fill="url(#g-purple)" stroke="{EDGE["purple"]}" stroke-width="1.6" filter="url(#sh)"/>')
    s.text(324, 126, "listen 的那份记录", WHITE, 15, weight="bold")
    s.text(848, 126, "等 accept 的队列里有 3 个(Recv-Q 3)", LIGHT["purple"], 12, "end")
    for k, port in enumerate((33410, 33426, 33442)):
        y = 144 + k * 92
        s.card(324, y, 520, 78, "green", f"连接记录 · 2432 字节 · 对方端口 {port}", size=13)
        s.text(340, y + 58, "它自己的接收队列：", GREY, 12)
        s.slots(458, y + 46, "f....", 15, 5)
        s.text(566, y + 58, "5 个字节，收到了、没人读(Recv-Q 5)", LIGHT["green"], 12)
        s.card(920, y + 6, 240, 66, "orange", f"客户端 {k + 1}", ["connect 成功；5 字节已被确认"], size=13)
        s.hl(916, 848, y + 39, color="orange")
    s.note(40, 264, ["这时 3 条连接已经建好，", "数据已经收下并确认，", (LIGHT["red"], "程序还碰不到它们。")], GREY, 12, 20)
    s.panel(30, 452, 1140, 160, "3 秒后程序才开始 accept，每 accept 到一个就马上 read")
    for k, (a, r, port) in enumerate(((0.08, 0.01, 33410), (0.08, 0.00, 33426), (0.02, 0.00, 33442))):
        x = 48 + k * 376
        s.card(x, 488, 356, 62, "blue", f"第 {k + 1} 次 accept：拿到端口 {port} 的连接", [(LIGHT["blue"], f"accept {a:.2f} 毫秒；read {r:.2f} 毫秒，读到 5 字节")], size=13)
    s.note(48, 584, [(WHITE, "数据早就在那里等着，read 不用睡。连接能收数据，靠的是那份记录，不是 fd。")], size=12)
    s.save("03-flow-h17-accept-data.svg")


# ====================================================================== 总览：三样东西(按新画法重画)
@fig
def overview():
    s = Fig(1200, 700, "三样东西：一份连接记录、两个队列、三个入口", "后面五站、七个分支里的所有细节，都挂在这三样上")
    s.card(40, 110, 220, 78, "blue", "程序", ["手里只有一个数：fd = 3"])
    s.vl(150, 188, 212)
    s.card(40, 216, 220, 56, "purple", "file · 192 字节", align="middle")
    s.vl(150, 272, 296)
    s.card(40, 300, 220, 56, "purple", "socket · 832 字节", align="middle")
    s.note(40, 384, ["从 fd 走到连接记录，", "中间隔着这两个对象"], DIM, 12, 18)
    s.raw(f'<rect x="350" y="120" width="500" height="420" rx="16" fill="url(#g-green)" stroke="{EDGE["green"]}" stroke-width="2.2" filter="url(#sh)"/>')
    s.badge(378, 150, "1", "green")
    s.text(400, 155, "连接记录(sock) · 2432 字节", WHITE, 16, weight="bold")
    s.note(374, 186, ["状态：现在走到一生的哪一步", "发到哪了、对方确认到哪了、下一个该收几号", "两个窗口：对方报的、自己试的", "几个定时器：重发、询问、保活……"], WHITE, 12.5, 22)
    s.badge(378, 292, "2", "green")
    s.text(400, 297, "两个队列", WHITE, 15, weight="bold")
    s.raw(f'<rect x="372" y="312" width="456" height="92" rx="10" fill="#000000" fill-opacity="0.22"/>')
    s.text(388, 336, "发送队列：发了没确认的，和还没发的", LIGHT["orange"], 12.5)
    s.slots(388, 350, "fffaa......", 22, 7)
    s.text(712, 366, "白：等确认  橙：没发", GREY, 11)
    s.raw(f'<rect x="372" y="414" width="456" height="92" rx="10" fill="#000000" fill-opacity="0.22"/>')
    s.text(388, 438, "接收队列：收到了，程序还没读走的", LIGHT["blue"], 12.5)
    s.slots(388, 452, "bbb........", 22, 7)
    s.text(374, 528, "每一格是一个\"包的容器\"(256 字节)，后面挂着数据", GREY, 12)
    # 三个入口
    s.badge(72, 470, "3", "grey")
    s.text(94, 475, "三个入口", WHITE, 15, weight="bold")
    s.hl(260, 346, 328, color="blue", sw=2.6)
    s.card(40, 496, 250, 86, "blue", "入口一：系统调用", ["write / read / close ……", "在程序自己的时间里"])
    s.card(475, 596, 250, 78, "orange", "入口二：包进来", ["软中断里；借的是当时在 CPU 上的任务"])
    s.vl(600, 596, 544, color="orange", sw=2.6)
    s.card(910, 250, 250, 86, "red", "入口三：定时器到点", ["该重发了、该问一句了……", "也在软中断里"])
    s.hl(910, 854, 293, color="red", sw=2.6)
    s.raw(f'<rect x="910" y="120" width="250" height="96" rx="12" fill="#0a0c10" stroke="#e0e6f0" stroke-opacity="0.7" stroke-width="1.4" stroke-dasharray="6,4"/>')
    s.note(926, 148, [(WHITE, "三个入口动的是同一份记录，"), (WHITE, "所以记录上有一把锁："), (LIGHT["green"], "同一时刻只让一个入口动它")], size=12.5, gap=21)
    s.flow("M 910 168 H 856", color="d", dash="4,4", head=False)
    s.save("03-overview.svg")


# ====================================================================== H19：记进待办的那一刻，确认发了没有
@fig
def h19_backlog_ack():
    s = Fig(1200, 796, "H19 包记进待办的那一刻，确认没有发出去",
            "跟住接收方一个被记进待办的包(第 101361 到第 126448 个字节)，在三个时刻各看一眼")
    for y, a, b, col in ((236, "待办队列", "(还没处理的包)", "purple"), (322, "接收队列", "(处理过的包)", "blue"),
                         (408, "记录里记的", "\"已收到\"", "green"), (504, "给对方的", "确认", "orange")):
        s.text(34, y, a, LIGHT[col], 12.5, weight="bold")
        s.text(34, y + 18, b, LIGHT[col] if col in ("green", "orange") else DIM, 12.5 if col in ("green", "orange") else 11,
               weight="bold" if col in ("green", "orange") else "normal")
    moments = [
        ("①", "+0 微秒", "orange", "软中断里", "包到了，程序正占着记录", "tcp_add_backlog：挂上去就走",
         "f.....", "这个包在这里，还没人看过它", "......", "这个包不在这里",
         "101360", GREY, "不含这个包(它从第 101361 个字节开始)",
         "red", "没有发", "包没被核对过，记录里一个数都没改"),
        ("②", "+3 微秒", "blue", "程序自己的时间里", "程序放开记录，补着处理待办", "release_sock 里的 tcp_v4_do_rcv",
         "......", "空了", "f.....", "这个包进了接收队列",
         "126448", LIGHT["green"], "含这个包了",
         "red", "还没有发", "放开记录这一步，整条连接发确认 0 次"),
        ("③", "+15 微秒", "blue", "程序自己的时间里", "后面一次 read 把数据拷走之后", "tcp_cleanup_rbuf 里的 tcp_send_ack",
         "......", "空", "f.....", "还在这里：程序才读到第 20000 个字节",
         "126448", LIGHT["green"], "没变",
         "green", "发出：确认号 126448", "含这个包；这时程序只读走了 20000 个字节"),
    ]
    for k, (n, when, ctx, ctxname, what, fn, bq, bqt, rq, rqt, num, numcol, numt, acol, atitle, asub) in enumerate(moments):
        x = 150 + k * 346
        s.panel(x, 96, 330, 472)
        s.badge(x + 26, 124, n, "grey")
        s.text(x + 48, 129, when, WHITE, 14, weight="bold")
        s.pill(x + 316, 112, ctxname, ctx, anchor="end", size=12)
        s.text(x + 18, 160, what, WHITE, 13, weight="bold")
        s.text(x + 18, 180, fn, GREY, 11.5)
        s.card(x + 16, 204, 298, 70, "purple", shadow=False)
        s.slots(x + 32, 218, bq, 20, 6)
        s.text(x + 32, 262, bqt, LIGHT["purple"] if "f" in bq else GREY, 12)
        s.card(x + 16, 290, 298, 70, "blue", shadow=False)
        s.slots(x + 32, 304, rq, 20, 6)
        s.text(x + 32, 348, rqt, LIGHT["blue"] if "f" in rq else GREY, 12)
        s.card(x + 16, 376, 298, 76, "grey", shadow=False)
        s.text(x + 32, 410, num + " 个字节", numcol, 19, weight="bold")
        s.text(x + 32, 436, numt, GREY, 12)
        s.card(x + 16, 468, 298, 84, acol)
        s.text(x + 32, 502, atitle, LIGHT[acol], 16, weight="bold")
        s.text(x + 32, 530, asub, WHITE if acol == "green" else GREY, 12)
        if k < 2:
            s.hl(x + 332, x + 344, 332, color="d")
    # 整次传输的统计
    s.text(40, 598, "整次传输的统计(接收方那条连接，21000000 字节)", DIM, 12.5, weight="bold")
    stat(s, 40, 612, "0 / 420", "记进待办那一刻，已算进\"已收到\"的", "red", 258)
    stat(s, 312, 612, "291 / 291", "由程序在放开记录那一步处理", "blue", 258)
    stat(s, 584, 612, "291 / 291", "包含它的确认：后面的 read 之后才发", "blue", 258)
    stat(s, 856, 612, "0~5 / 2~40 微秒", "记进待办→被处理 / →确认发出(平均 12)", "green", 304)
    s.text(40, 708, "整条连接一共发出确认 506 次", WHITE, 13, weight="bold")
    s.raw(f'<rect x="40" y="720" width="8" height="24" rx="4" fill="url(#g-orange)" stroke="{EDGE["orange"]}"/>')
    s.raw(f'<rect x="52" y="720" width="668" height="24" rx="6" fill="url(#g-blue)" stroke="{EDGE["blue"]}"/>')
    s.text(40, 766, "包到时在软中断里当场发：4 次", LIGHT["orange"], 12)
    s.text(720, 766, "程序的 read 把数据拷走之后发：502 次", LIGHT["blue"], 12, "end")
    s.note(760, 716, [(WHITE, "506 次里有 339 次，确认号超过程序已经读走的字节数，"),
                      (WHITE, "也就是确认了程序还没读的数据。"),
                      "确认号取的是记录里的\"已收到\"：包要先被处理，才算数。"], size=12, gap=21)
    s.save("03-flow-h19-backlog-ack.svg")


# ====================================================================== H20：程序一直不读
@fig
def h20_noread():
    s = Fig(1200, 820, "H20 程序一直不读：接收方没有丢新数据，它让发送方停下",
            "接收方的程序 accept 后 6 秒不 read；发送方一口气 write 3000000 字节。下面是中间那 5.84 秒里两边的样子")
    # ---- 上半：两台机器，四样东西
    s.panel(30, 92, 500, 250, "发送方那台机器")
    s.panel(670, 92, 500, 250, "接收方那台机器")
    s.card(46, 130, 220, 196, "blue", "发送方的程序", ["第 88 次 write 没有返回", "睡在 sk_stream_wait_memory", (LIGHT["blue"], "已完整交出 870000 字节"), (LIGHT["blue"], "前后卡了 6.47 秒")])
    s.card(294, 130, 220, 196, "green", "发送队列", [])
    s.slots(310, 172, "ffffffff", 17, 5)
    s.note(310, 216, [(LIGHT["green"], "746888 字节留在这里"), (WHITE, "一个字节也没发出去过"), "挂着的定时器：persist", "(对方报了 0，隔一阵问一句)"], size=12, gap=20)
    s.hl(268, 292, 228, color="blue")
    s.card(686, 130, 220, 196, "purple", "接收队列", [])
    s.slots(702, 172, "ffffffff", 17, 5)
    s.note(702, 216, [(LIGHT["purple"], "123224 字节，没人读"), (WHITE, "占内存 126104 / 上限 131072"), "记录里的\"已收到\"：123224", (LIGHT["green"], "5.84 秒里没有动过")], size=12, gap=20)
    s.card(934, 130, 220, 196, "grey", "接收方的程序", ["accept 之后 6 秒不 read", (WHITE, "读走了 0 字节")])
    # ---- 中间：线上只有两种包
    s.text(600, 122, "这 5.84 秒，线上只有", DIM, 12, "middle")
    s.flow("M 518 176 H 682", color="orange", dash="6,5")
    s.text(600, 166, "问一句(不带数据)：4 次", LIGHT["orange"], 12, "middle")
    s.flow("M 682 236 H 518", color="red")
    s.text(600, 226, "回答：5 次", LIGHT["red"], 12, "middle")
    s.text(600, 256, "确认号 123225，窗口 0", LIGHT["red"], 12, "middle")
    s.raw(f'<line x1="540" y1="300" x2="660" y2="300" stroke="#5c6675" stroke-width="2" stroke-dasharray="3,5"/>')
    s.raw(f'<path d="M 592 292 L 608 308 M 608 292 L 592 308" stroke="{LIGHT["green"]}" stroke-width="2.2"/>')
    s.text(600, 328, "新数据：0 个包", LIGHT["green"], 12.5, "middle", "bold")
    # ---- 数字牌
    stat(s, 30, 360, "0 个", "带新数据的包被接收方扔掉", "green", 256)
    stat(s, 298, 360, "5 个", "被扔掉的包：4 个不带数据的询问 + 1 个重复的 280 字节", "orange", 356)
    stat(s, 666, 360, "0 / 0", "TCPRcvQDrop / TCPZeroWindowDrop", "green", 264)
    stat(s, 942, 360, "3000000", "最后程序读到的字节数，一个不少", "blue", 228)
    # ---- 下半：时间线
    x0, sc, ya = 110, 152.0, 610
    s.text(30, 470, "时间线(在接收方那台机器上抓的包)", DIM, 12.5, weight="bold")
    s.raw(f'<line x1="{x0}" y1="{ya}" x2="{x0 + 6.6 * sc:.0f}" y2="{ya}" stroke="#5c6675" stroke-width="2"/>')
    for k in range(0, 7):
        s.raw(f'<line x1="{x0 + k * sc:.0f}" y1="{ya}" x2="{x0 + k * sc:.0f}" y2="{ya + 7}" stroke="#5c6675" stroke-width="1.5"/>')
        s.text(x0 + k * sc, ya + 24, f"{k} 秒", DIM, 11, "middle")
    zx, ox = x0 + 0.195 * sc, x0 + 6.033 * sc
    s.raw(f'<rect x="{zx:.0f}" y="{ya - 22}" width="{ox - zx:.0f}" height="16" rx="8" fill="{LIGHT["red"]}" fill-opacity="0.16" stroke="{LIGHT["red"]}" stroke-opacity="0.6"/>')
    s.text((zx + ox) / 2, ya - 10, "5.84 秒：报的窗口一直是 0，确认号一直是 123225", LIGHT["red"], 11.5, "middle")
    s.raw(f'<line x1="{zx:.0f}" y1="{ya - 116}" x2="{zx:.0f}" y2="{ya}" stroke="{LIGHT["red"]}" stroke-width="2" stroke-dasharray="6,5"/>')
    s.text(zx + 8, ya - 106, "0.195 秒：接收方第一次报窗口 0", LIGHT["red"], 12)
    s.text(zx + 8, ya - 88, "这时内核收下 123224 字节，程序读走 0", GREY, 11.5)
    for tt in (0.494, 1.007, 1.998, 3.981):
        tx = x0 + tt * sc
        s.flow(f"M {tx:.0f} {ya - 26} V {ya - 58}", color="orange", sw=2)
        s.text(tx, ya - 64, "问", LIGHT["orange"], 11.5, "middle")
    s.text(x0 + 2.99 * sc, ya - 40, "间隔 0.5 → 1 → 2 秒，越来越长", LIGHT["orange"], 11.5, "middle")
    s.text(x0 + 0.2 * sc, ya + 52, "四次\"问\"都是发送方的定时器到点发的，不带数据", LIGHT["orange"], 11.5)
    s.raw(f'<line x1="{ox:.0f}" y1="{ya - 116}" x2="{ox:.0f}" y2="{ya}" stroke="{LIGHT["green"]}" stroke-width="2" stroke-dasharray="6,5"/>')
    s.text(ox - 8, ya - 106, "6.033 秒：程序开始 read，窗口重新打开(36864 字节)", LIGHT["green"], 12, "end")
    s.text(ox - 8, ya - 88, "这个确认是程序的 read 把数据拷走之后发的", GREY, 11.5, "end")
    s.text(ox - 8, ya + 52, "6.059 秒：发送方从第 123225 个字节接着发", LIGHT["blue"], 12, "end")
    s.note(30, 716, [(WHITE, "接收队列快满时，接收方在每个确认里把窗口报小，报到 0。发送方看到 0 就不再发新数据，数据留在它自己的发送队列里，"),
                     (WHITE, "发送队列也满了，程序的 write 就睡下。整条链上没有一处丢新数据。"),
                     "\"丢\"是最后一步：只有包真的到了、又确实放不下时才丢。内核为它留了计数(TCPRcvQDrop、TCPZeroWindowDrop)，这次都是 0。"], size=12, gap=22)
    s.save("03-flow-h20-noread.svg")


# ====================================================================== H21：write 进去的数据是谁发出去的
@fig
def h21_who_sends():
    s = Fig(1200, 800, "H21 write 进去的 3000000 字节，是谁发出去的",
            "接收方正常读，连做三遍。内核每把一块新数据交给下面去发，就记一次：在谁的时间里、因为什么")
    runs = [(14480, 848528, 2136992), (14480, 1222560, 1762960), (168312, 969136, 1862552)]
    s.card(30, 150, 196, 150, "blue", "发送方的程序", ["write 3000000 字节", (WHITE, "write 做的事："), (WHITE, "把数据放进发送队列")])
    s.hl(228, 262, 225, color="blue")
    s.card(264, 150, 216, 150, "green", "发送队列", [])
    s.slots(280, 192, "fffff...", 17, 5)
    s.note(280, 236, [(LIGHT["green"], "数据在这里等着被发"), "什么时候往下交，", "不由 write 一个说了算"], size=12, gap=20)
    rows = [("blue", "①", "write 里当场发", "程序自己的时间里", "tcp_sendmsg_locked → tcp_push_one → tcp_write_xmit", 0, 100),
            ("orange", "②", "对方的确认到了，接着发", "软中断里", "tcp_v4_rcv → tcp_rcv_established → tcp_write_xmit", 1, 218),
            ("purple", "③", "下面排队的地方腾出来了，接着发", "软中断里", "tcp_wfree 通知 → tcp_tsq_workfn → tcp_write_xmit", 2, 336)]
    for col, n, name, ctx, chain, k, y in rows:
        s.card(560, y, 610, 104, col)
        s.badge(584, y + 26, n, col)
        s.text(606, y + 31, name, WHITE, 14, weight="bold")
        s.pill(1154, y + 13, ctx, "blue" if k == 0 else "orange", anchor="end", size=11.5)
        s.text(576, y + 58, chain, GREY, 11.5)
        vals = [r[k] for r in runs]
        pct = [100.0 * r[k] / 3000000 for r in runs]
        s.text(576, y + 86, "三遍：" + " / ".join(str(v) for v in vals) + " 字节", LIGHT[col], 12.5, weight="bold")
        s.text(1154, y + 86, f"占 {min(pct):.1f}% ~ {max(pct):.1f}%", WHITE, 12.5, "end", "bold")
        s.flow(f"M 482 225 C 520 225, 520 {y + 52}, 556 {y + 52}", color=col)
    s.raw(f'<rect x="560" y="454" width="610" height="40" rx="10" fill="#000000" fill-opacity="0.26" stroke="{EDGE["red"]}" stroke-opacity="0.6"/>')
    s.text(576, 479, "④ 定时器到点发：三遍都是 0 字节(没有丢包，没有重发)", LIGHT["red"], 12.5)
    s.text(30, 340, "\"下面\"指网卡这一层的排队处(§16)。", GREY, 12)
    s.text(30, 362, "一条连接压在那里的数据太多时，", GREY, 12)
    s.text(30, 384, "内核先不往下交；下面每取走一个包，", GREY, 12)
    s.text(30, 406, "回头通知一声，再接着交。", GREY, 12)
    # ---- 三遍的比例条
    s.text(30, 536, "三遍各自的比例(每条 3000000 字节)", DIM, 12.5, weight="bold")
    x0, w = 120, 1050
    for i, r in enumerate(runs):
        y = 552 + i * 40
        s.text(30, y + 18, f"第 {i + 1} 遍", WHITE, 12.5, weight="bold")
        x = x0
        for k, col in enumerate(("blue", "orange", "purple")):
            ww = max(4.0, w * r[k] / 3000000)
            s.raw(f'<rect x="{x:.1f}" y="{y}" width="{ww - 3:.1f}" height="26" rx="6" fill="url(#g-{col})" stroke="{EDGE[col]}"/>')
            if ww > 120:
                s.text(x + ww / 2, y + 18, f"{100.0 * r[k] / 3000000:.1f}%", WHITE, 12, "middle", "bold")
            x += ww
    s.note(30, 700, [(WHITE, "三遍里，write 当场发出去的最多 5.6%。其余都是软中断里发的，不是 write 这次调用自己往下发的。"),
                     "14480 字节 = 10 个 1448 字节的包，数字上正好是拥塞窗口起步的量(§11)。比例是这个实验环境的数，真机上会不一样。",
                     "所以 write 返回成功，只说明数据进了发送队列。"], size=12, gap=22)
    s.save("03-flow-h21-who-sends.svg")


def main():
    want = sys.argv[1:]
    for name, fn in FIGS.items():
        if not want or any(w in name for w in want):
            fn()


if __name__ == "__main__":
    main()
