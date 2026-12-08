#!/usr/bin/env python3
"""生成第三篇的手绘图和曲线图(不是日志渲染)，放进 pics/：
  03-overview.svg    三样东西：一份记录、两个队列、三个入口
  03-two-doors.svg   两条路通到同一份记录：程序拿 fd 找，包拿四个数找
  03-life.svg        一生：两端各经过哪些状态，哪些对象在什么时候出现和消失
  03-send.svg        发：一次 write 往下经过哪几层
  03-recv.svg        收：一个包从网卡到 read 返回
  03-accept.svg      握手时排队的两个地方
  03-cwnd.svg        拥塞窗口 25 秒里的变化(数据取自 src/logs/H9-cwnd.csv)
  03-buffers.svg     数据一路上在哪些地方排队，满了以后各怎么办
用法：python3 03-gen-figs.py
"""
import csv
from html import escape as E
from pathlib import Path

PICS = Path(__file__).resolve().parent.parent / "pics"
C = {  # 填充, 边框, 文字
    "blue":   ("#1e3a5f", "#4080c0", "#88c0ff"),
    "red":    ("#5f1e1e", "#c04040", "#ff8888"),
    "green":  ("#1e5f3a", "#40c060", "#88ff88"),
    "orange": ("#5f3a1e", "#c08040", "#ffaa55"),
    "purple": ("#3a1e5f", "#8040c0", "#c088ff"),
}
WHITE, GREY, DIM = "#e0e6f0", "#a8b3c2", "#5c6675"


class Svg:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.o = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" '
            f'font-family="JetBrains Mono, Consolas, monospace" font-size="14">',
            '  <defs>',
            '    <marker id="aw" markerWidth="9" markerHeight="8" refX="8" refY="4" orient="auto">'
            f'<path d="M0,0 L9,4 L0,8 z" fill="{WHITE}"/></marker>',
            '    <marker id="ao" markerWidth="9" markerHeight="8" refX="8" refY="4" orient="auto">'
            f'<path d="M0,0 L9,4 L0,8 z" fill="{C["orange"][1]}"/></marker>',
            '    <marker id="ag" markerWidth="9" markerHeight="8" refX="8" refY="4" orient="auto">'
            f'<path d="M0,0 L9,4 L0,8 z" fill="{C["green"][1]}"/></marker>',
            '    <marker id="ar" markerWidth="9" markerHeight="8" refX="8" refY="4" orient="auto">'
            f'<path d="M0,0 L9,4 L0,8 z" fill="{C["red"][1]}"/></marker>',
            '  </defs>',
            f'  <rect width="{w}" height="{h}" fill="#0a0c10"/>',
        ]

    def rect(self, x, y, w, h, color=None, fill=None, stroke=None, rx=6, dash=None, sw=1.5):
        if color:
            fill, stroke = C[color][0], C[color][1]
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.o.append(f'  <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" '
                      f'fill="{fill or "none"}" stroke="{stroke or "none"}" stroke-width="{sw}"{d}/>')

    def text(self, x, y, s, fill=WHITE, size=14, anchor="start", weight=None):
        wt = f' font-weight="{weight}"' if weight else ""
        self.o.append(f'  <text x="{x}" y="{y}" fill="{fill}" font-size="{size}" '
                      f'text-anchor="{anchor}"{wt} xml:space="preserve">{E(s)}</text>')

    def line(self, x1, y1, x2, y2, stroke=WHITE, sw=1.5, dash=None, marker=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        m = f' marker-end="url(#{marker})"' if marker else ""
        self.o.append(f'  <line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{stroke}" '
                      f'stroke-width="{sw}"{d}{m}/>')

    def path(self, d, stroke=WHITE, sw=2, dash=None, marker=None):
        ds = f' stroke-dasharray="{dash}"' if dash else ""
        m = f' marker-end="url(#{marker})"' if marker else ""
        self.o.append(f'  <path d="{d}" fill="none" stroke="{stroke}" stroke-width="{sw}"{ds}{m}/>')

    def save(self, name):
        self.o.append("</svg>")
        PICS.mkdir(exist_ok=True)
        (PICS / name).write_text("\n".join(self.o) + "\n", encoding="utf-8")
        print(f"{name}: {self.w}x{self.h}")


def box(s, x, y, w, h, color, lines, size=13, align="middle", sub=None):
    """一个带文字的框。lines 是一行或几行；sub 是下面一行小字。"""
    s.rect(x, y, w, h, color)
    if isinstance(lines, str):
        lines = [lines]
    n = len(lines) + (1 if sub else 0)
    y0 = y + h / 2 - (n - 1) * (size + 5) / 2 + size * 0.36
    tx = x + w / 2 if align == "middle" else x + 12
    for i, l in enumerate(lines):
        s.text(tx, y0 + i * (size + 5), l, C[color][2], size, align)
    if sub:
        s.text(tx, y0 + len(lines) * (size + 5), sub, GREY, size - 1.5, align)


def arrow(s, x1, y1, x2, y2, color=WHITE, dash=None, sw=1.8):
    mk = {WHITE: "aw", C["orange"][1]: "ao", C["green"][1]: "ag", C["red"][1]: "ar"}.get(color, "aw")
    s.line(x1, y1, x2, y2, color, sw, dash, mk)


# ---------------------------------------------------------------- 图 1：三样东西
def overview():
    s = Svg(1200, 660)
    s.text(600, 38, "三样东西：一份连接记录、两个队列、三个入口", WHITE, 18, "middle", "bold")
    # 程序和对象链
    box(s, 40, 80, 230, 62, "blue", ["程序", "手里只有一个数：fd = 3"])
    arrow(s, 155, 142, 155, 172)
    box(s, 40, 174, 230, 48, "purple", "file · 192 字节")
    arrow(s, 155, 222, 155, 252)
    box(s, 40, 254, 230, 48, "purple", "socket · 832 字节")
    s.text(155, 326, "从 fd 走到连接记录，", GREY, 12.5, "middle")
    s.text(155, 344, "中间隔着这两个对象", GREY, 12.5, "middle")
    # 连接记录
    s.rect(360, 110, 500, 400, "green", sw=2.5)
    s.text(610, 138, "连接记录(sock) · 2432 字节", C["green"][2], 15, "middle", "bold")
    for i, l in enumerate(["状态：现在走到一生的哪一步", "发到哪了、对方确认到哪了、下一个该收的是几号",
                           "两个窗口：对方报的、自己试的", "几个定时器：重发、询问、保活……"]):
        s.text(384, 170 + i * 24, "· " + l, WHITE, 13)
    s.text(384, 290, "发送队列：要发的，和发了还没确认的", C["orange"][2], 13.5)
    for i, (c, t) in enumerate([("blue", "已发·等确认"), ("blue", "已发·等确认"), ("orange", "还没发"), ("orange", "还没发")]):
        box(s, 384 + i * 114, 302, 106, 42, c, t, 12)
    s.text(384, 388, "接收队列：收到了，程序还没读走的", C["blue"][2], 13.5)
    for i in range(3):
        box(s, 384 + i * 114, 400, 106, 42, "blue", "收到·没读", 12)
    s.text(384, 478, "队列里的每一格是一个\"包的容器\"(256 字节)，后面挂着数据", GREY, 12.5)
    # 三个入口
    arrow(s, 270, 278, 356, 278, C["green"][1], sw=2.5)
    s.text(40, 404, "入口一：系统调用", C["green"][2], 14, weight="bold")
    s.text(40, 426, "write / read / close ……", WHITE, 13)
    s.text(40, 446, "在程序自己的时间里跑", GREY, 12.5)
    box(s, 500, 572, 220, 50, "orange", "网卡：一个包到了")
    arrow(s, 610, 572, 610, 514, C["orange"][1], sw=2.5)
    s.text(736, 590, "入口二：包进来", C["orange"][2], 14, weight="bold")
    s.text(736, 612, "在软中断里跑，借的是那一刻正好在 CPU 上的任务的时间", GREY, 12.5)
    box(s, 950, 250, 210, 50, "red", "定时器：到点了")
    arrow(s, 950, 275, 864, 275, C["red"][1], sw=2.5)
    s.text(950, 326, "入口三：定时器到点", C["red"][2], 14, weight="bold")
    s.text(950, 348, "该重发了、该问一句了……", WHITE, 13)
    s.text(950, 368, "也在软中断里跑", GREY, 12.5)
    # 锁
    s.rect(900, 96, 262, 92, stroke=WHITE, rx=8, sw=1.5, dash="6,4")
    s.text(916, 122, "三个入口动的是同一份记录，", WHITE, 13)
    s.text(916, 144, "所以记录上有一把锁：", WHITE, 13)
    s.text(916, 166, "同一时刻只让一个入口动它", C["green"][2], 13)
    s.line(900, 150, 864, 150, WHITE, 1.2, "4,4")
    s.save("03-overview.svg")


# ---------------------------------------------------------------- 图 2：两条路通到同一份记录
def two_doors():
    s = Svg(1200, 560)
    s.text(600, 38, "两条路通到同一份连接记录：程序拿 fd 找，包拿四个数找", WHITE, 18, "middle", "bold")
    # 上面一条路
    s.text(40, 92, "从上面来：程序的系统调用", C["green"][2], 14, weight="bold")
    box(s, 40, 108, 150, 56, "blue", ["程序", "write(3, ...)"])
    arrow(s, 190, 136, 226, 136)
    s.rect(228, 104, 196, 64, "purple")
    s.text(326, 124, "这个进程的 fd 表", C["purple"][2], 12.5, "middle")
    for i in range(4):
        col = "green" if i == 3 else "purple"
        s.rect(240 + i * 44, 132, 40, 28, col, rx=3)
        s.text(260 + i * 44, 151, str(i), C[col][2], 13, "middle")
    arrow(s, 424, 136, 460, 136)
    box(s, 462, 108, 150, 56, "purple", ["file", "192 字节"])
    arrow(s, 612, 136, 648, 136)
    box(s, 650, 108, 170, 56, "purple", ["socket", "832 字节"])
    arrow(s, 820, 150, 908, 236)
    # 连接记录
    s.rect(880, 238, 270, 110, "green", sw=2.5)
    s.text(1015, 272, "连接记录(sock)", C["green"][2], 15, "middle", "bold")
    s.text(1015, 296, "2432 字节", WHITE, 13.5, "middle")
    s.text(1015, 320, "client 10.0.1.2 : 53766", GREY, 12, "middle")
    s.text(1015, 338, "server 10.0.2.2 : 9000", GREY, 12, "middle")
    # 下面一条路
    s.text(40, 420, "从下面来：网卡上到的包", C["orange"][2], 14, weight="bold")
    box(s, 40, 436, 150, 56, "orange", ["一个包", "到了网卡"])
    arrow(s, 190, 464, 226, 464, C["orange"][1])
    s.rect(228, 424, 270, 88, "orange")
    s.text(363, 444, "包头里的四个数", C["orange"][2], 12.5, "middle")
    s.text(363, 466, "从 10.0.2.2 : 9000", WHITE, 12.5, "middle")
    s.text(363, 486, "到 10.0.1.2 : 53766", WHITE, 12.5, "middle")
    s.text(363, 504, "(两端的地址和端口)", GREY, 11.5, "middle")
    arrow(s, 498, 464, 534, 464, C["orange"][1])
    s.rect(536, 424, 296, 88, "purple")
    s.text(684, 444, "按这四个数算出一个格子号，查表", C["purple"][2], 12.5, "middle")
    for i in range(9):
        col = "green" if i == 5 else "purple"
        s.rect(550 + i * 30, 456, 26, 26, col, rx=3)
    s.text(684, 502, "整台机器一张表，32768 个格子", GREY, 11.5, "middle")
    arrow(s, 832, 450, 920, 352, C["orange"][1])
    s.text(40, 250, "程序认的是 fd，这个数只在它自己的进程里有意义。", GREY, 13)
    s.text(40, 272, "包里没有 fd，只有两端的地址和端口。", GREY, 13)
    s.text(40, 294, "所以同一份记录要能从两头找到：", GREY, 13)
    s.text(40, 316, "一头挂在进程的 fd 表下面，一头挂在全机共用的那张表里。", WHITE, 13)
    s.save("03-two-doors.svg")


# ---------------------------------------------------------------- 图 3：一生
def life():
    s = Svg(1200, 740)
    s.text(600, 38, "一生：两端各经过哪些状态，哪些对象在什么时候出现和消失", WHITE, 18, "middle", "bold")
    XC, XS = 400, 800
    s.text(XC, 76, "client", WHITE, 14, "middle", "bold")
    s.text(XS, 76, "server", WHITE, 14, "middle", "bold")
    s.line(XC, 86, XC, 660, DIM, 1.5)
    s.line(XS, 86, XS, 660, DIM, 1.5)

    def left(y, state, note, color="purple"):
        box(s, 150, y - 19, 228, 38, color, state, 12.5)
        if note:
            s.text(20, y + 5, note, GREY, 12)

    def right(y, state, note, color="purple"):
        box(s, 822, y - 19, 228, 38, color, state, 12.5)
        if note:
            s.text(1062, y + 5, note, GREY, 12)

    def pkt(y, label, to_server=True, color=WHITE):
        if to_server:
            arrow(s, XC + 4, y, XS - 4, y + 34, color)
        else:
            arrow(s, XS - 4, y, XC + 4, y + 34, color)
        s.text(600, y + 10, label, color, 12.5, "middle")

    right(110, "LISTEN", "listen()")
    left(160, "SYN_SENT", "connect()")
    pkt(160, "握手第一个包(SYN)")
    right(212, "还没有连接记录", "", "orange")
    s.text(1062, 208, "只记 328 字节", GREY, 12)
    s.text(1062, 226, "的小记录", GREY, 12)
    pkt(212, "握手第二个包(SYN + 确认)", False)
    left(264, "ESTABLISHED", "connect 返回")
    pkt(264, "握手第三个包(确认)")
    right(316, "SYN_RECV → ESTABLISHED", "", "green")
    s.text(1062, 312, "建出 2432 字节", GREY, 12)
    s.text(1062, 330, "的记录", GREY, 12)
    s.text(1062, 348, "accept 返回", GREY, 12)
    s.text(20, 392, "write / read", GREY, 12)
    s.text(1062, 392, "read / write", GREY, 12)
    pkt(376, "数据，和对数据的确认", True, C["blue"][2])
    pkt(400, "", False, C["blue"][2])
    left(470, "FIN_WAIT1", "close()")
    pkt(470, "结束包(FIN)")
    right(522, "CLOSE_WAIT → LAST_ACK", "")
    s.text(1062, 518, "read 返回 0", GREY, 12)
    s.text(1062, 536, "close()", GREY, 12)
    pkt(522, "结束包(FIN) + 确认", False)
    left(574, "FIN_WAIT2 → 记录释放", "", "green")
    left(622, "TIME_WAIT，60 秒", "", "orange")
    s.text(20, 618, "换成 280 字节", GREY, 12)
    s.text(20, 636, "的小记录守着", GREY, 12)
    pkt(574, "确认")
    right(626, "CLOSE，记录释放", "", "green")
    s.rect(150, 692, 14, 14, "purple", rx=3)
    s.text(172, 704, "状态", GREY, 12)
    s.rect(230, 692, 14, 14, "green", rx=3)
    s.text(252, 704, "2432 字节的连接记录出现 / 消失", GREY, 12)
    s.rect(470, 692, 14, 14, "orange", rx=3)
    s.text(492, 704, "只有一个小记录", GREY, 12)
    s.save("03-life.svg")


# ---------------------------------------------------------------- 图 4：发
def send():
    s = Svg(1200, 640)
    s.text(600, 38, "发：一次 write，从程序到网卡", WHITE, 18, "middle", "bold")
    layers = [
        ("blue", "程序", "write(fd, \"hello\\n\", 6)", "在程序自己的时间里，一口气往下走到底"),
        ("purple", "socket 层", "sock_write_iter", "从 fd 找到连接记录。所有协议共用这一层"),
        ("green", "TCP", "tcp_sendmsg → tcp_write_xmit → __tcp_transmit_skb", "数据拷进内核，挂进发送队列；过两个窗口；加 TCP 头；留底稿，上定时器"),
        ("orange", "IP", "__ip_queue_xmit → ip_output", "查路由：从哪块网卡出去；加 IP 头"),
        ("red", "网卡这一层", "__dev_queue_xmit → 网卡驱动", "加以太网头，排队，交给网卡"),
    ]
    for i, (col, name, fn, what) in enumerate(layers):
        y = 70 + i * 100
        s.rect(40, y, 700, 80, col)
        s.text(60, y + 28, name, C[col][2], 15, weight="bold")
        s.text(200, y + 28, fn, WHITE, 13)
        s.text(60, y + 56, what, GREY, 12.5)
        if i < 4:
            arrow(s, 390, y + 80, 390, y + 98)
    # 发送队列
    s.text(790, 92, "连接记录里的发送队列", C["green"][2], 14, weight="bold")
    xs = 790
    for i, (c, t) in enumerate([("blue", "已发"), ("blue", "已发"), ("orange", "没发"), ("orange", "没发")]):
        box(s, xs + i * 92, 108, 86, 44, c, t, 12.5)
    s.line(xs, 160, xs, 190, GREY, 1.2)
    s.text(xs + 4, 204, "最早没确认的", GREY, 12)
    s.line(xs + 184, 160, xs + 184, 176, GREY, 1.2)
    s.text(xs + 150, 190, "下一个要发的", GREY, 12)
    s.text(790, 250, "一个包什么时候可以从\"没发\"变成\"已发\"：", WHITE, 13)
    s.text(790, 274, "· 对方报的窗口里还有位置", GREY, 12.5)
    s.text(790, 296, "· 自己试的窗口里还有位置", GREY, 12.5)
    s.text(790, 340, "什么时候从队列里删掉：", WHITE, 13)
    s.text(790, 364, "· 对方的确认到了(那是\"收\"的事)", GREY, 12.5)
    s.text(790, 386, "· 在那之前它是底稿，丢了要靠它重发", GREY, 12.5)
    s.rect(790, 430, 370, 110, stroke=WHITE, rx=8, sw=1.5, dash="6,4")
    s.text(806, 458, "write 什么时候返回？", WHITE, 13.5, weight="bold")
    s.text(806, 482, "数据拷进发送队列就返回。", C["green"][2], 13)
    s.text(806, 504, "不等包发出去，更不等对方确认。", C["green"][2], 13)
    s.text(806, 526, "队列放不下时才在 write 里等。", GREY, 12.5)
    s.line(740, 310, 786, 180, DIM, 1.2, "4,4")
    s.save("03-send.svg")


# ---------------------------------------------------------------- 图 5：收
def recv():
    s = Svg(1200, 800)
    s.text(600, 38, "收：一个包从网卡到 read 返回", WHITE, 18, "middle", "bold")
    X, Wd = 60, 560
    steps = [
        (690, "red", "① 硬件中断", "网卡说\"有包到了\"。只记一笔就走，不处理包", "手头不管在跑什么，都被打断"),
        (590, "orange", "② 软中断：取包", "从网卡把包取出来，装进\"包的容器\"", "virtnet_poll / process_backlog"),
        (490, "orange", "③ IP 层", "是给本机的吗？是，往上交；不是，转发或者丢", "ip_rcv → ip_local_deliver"),
        (390, "orange", "④ TCP：找到是哪条连接的", "拿包头里的四个数查表，找到连接记录", "tcp_v4_rcv"),
    ]
    for y, col, name, what, fn in steps:
        s.rect(X, y, Wd, 76, col)
        s.text(X + 18, y + 28, name, C[col][2], 14.5, weight="bold")
        s.text(X + 18, y + 54, what, WHITE, 12.5)
        s.text(X + Wd - 14, y + 28, fn, GREY, 12, "end")
    for y in (690, 590, 490):
        arrow(s, X + Wd / 2, y, X + Wd / 2, y - 22, C["orange"][1])
    arrow(s, X + Wd / 2, 390, X + Wd / 2, 356, C["orange"][1])
    # 判断
    s.rect(X + 110, 304, 340, 50, stroke=WHITE, rx=24, sw=1.8)
    s.text(X + 280, 334, "程序这时正占着这份记录的锁吗？", WHITE, 13, "middle")
    arrow(s, X + 170, 304, X + 150, 262, C["orange"][1])
    s.text(X + 108, 290, "没有", C["green"][2], 12.5)
    arrow(s, X + 390, 304, X + 430, 262, C["orange"][1])
    s.text(X + 428, 290, "占着", C["red"][2], 12.5)
    s.rect(X, 82, 330, 178, "orange")
    s.text(X + 16, 108, "⑤ 当场处理", C["orange"][2], 14.5, weight="bold")
    s.text(X + 314, 108, "tcp_rcv_established", GREY, 12, "end")
    for i, l in enumerate(["看确认号：对方确认到的底稿，删掉", "数据挂进接收队列",
                           "叫醒在 read 里等的程序", "回一个确认(或者过一会儿再回)"]):
        s.text(X + 16, 138 + i * 26, f"· {l}", WHITE, 12.5)
    s.text(X + 16, 248, "", GREY, 12)
    s.rect(X + 350, 150, 210, 110, "purple")
    s.text(X + 366, 176, "⑤′ 先记进待办", C["purple"][2], 14.5, weight="bold")
    s.text(X + 366, 202, "包挂进记录上的待办队列", WHITE, 12.5)
    s.text(X + 366, 224, "程序放开锁的时候，", WHITE, 12.5)
    s.text(X + 366, 246, "由程序自己把 ⑤ 补做一遍", WHITE, 12.5)
    # 程序一侧
    PX = 700
    s.text(PX + 220, 78, "程序这一侧(在程序自己的时间里)", C["blue"][2], 14, "middle", "bold")
    box(s, PX, 96, 440, 50, "blue", "read(fd, buf, 1024)")
    arrow(s, PX + 220, 146, PX + 220, 170)
    s.rect(PX + 50, 172, 340, 50, stroke=WHITE, rx=24, sw=1.8)
    s.text(PX + 220, 202, "接收队列里有数据吗？", WHITE, 13, "middle")
    arrow(s, PX + 110, 222, PX + 90, 262)
    s.text(PX + 52, 248, "没有", C["red"][2], 12.5)
    arrow(s, PX + 330, 222, PX + 350, 262)
    s.text(PX + 356, 248, "有", C["green"][2], 12.5)
    box(s, PX, 264, 200, 70, "blue", ["睡下，让出 CPU", "(sk_wait_data)"], 12.5)
    box(s, PX + 240, 264, 200, 70, "blue", ["把数据拷给程序", "从队列里拿掉"], 12.5)
    arrow(s, PX + 200, 300, PX + 238, 300)
    s.text(PX + 219, 290, "醒了", GREY, 11, "middle")
    arrow(s, PX + 340, 334, PX + 340, 368)
    box(s, PX + 140, 370, 300, 70, "blue", ["腾出了地方：", "要不要马上告诉对方窗口变大了"], 12.5)
    arrow(s, PX + 290, 440, PX + 290, 474)
    box(s, PX + 140, 476, 300, 50, "blue", "read 返回，程序拿到数据")
    # 叫醒的虚线
    s.path(f"M {X + 330} 100 C 520 60, 650 150, {PX - 4} 292", C["green"][1], 2, "7,5", "ag")
    s.text(560, 82, "叫醒", C["green"][2], 13, "middle")
    # 图例
    for i, (col, t) in enumerate([("red", "硬件中断里"), ("orange", "软中断里：借的是那一刻正好在 CPU 上的任务的时间"), ("blue", "程序自己的时间里")]):
        s.rect(PX, 600 + i * 30, 16, 16, col, rx=3)
        s.text(PX + 26, 613 + i * 30, t, GREY, 12.5)
    s.text(PX, 712, "从 ② 到 ⑤ 这一段，接收这个包的程序", WHITE, 12.5)
    s.text(PX, 732, "可能正睡着，也可能在别的 CPU 上忙别的。", WHITE, 12.5)
    s.text(PX, 752, "包不等它。", C["green"][2], 12.5)
    s.save("03-recv.svg")


# ---------------------------------------------------------------- 图 6：握手时排队的两个地方
def accept_fig():
    s = Svg(1200, 520)
    s.text(600, 38, "握手时排队的两个地方(listen 时给的 backlog 管这两处)", WHITE, 18, "middle", "bold")
    box(s, 40, 130, 150, 60, "orange", ["握手第一个包", "到了"], 12.5)
    arrow(s, 190, 160, 226, 160)
    s.rect(228, 96, 250, 128, "purple")
    s.text(353, 122, "第一处：握到一半的", C["purple"][2], 13.5, "middle", "bold")
    for i in range(4):
        s.rect(246 + i * 54, 136, 48, 34, "orange", rx=4)
        s.text(270 + i * 54, 158, "328", C["orange"][2], 12, "middle")
    s.text(353, 192, "每个只是 328 字节的小记录", WHITE, 12, "middle")
    s.text(353, 212, "还不是连接", GREY, 12, "middle")
    arrow(s, 478, 160, 514, 160)
    box(s, 516, 130, 150, 60, "orange", ["握手第三个包", "到了"], 12.5)
    arrow(s, 666, 160, 702, 160)
    s.rect(704, 96, 250, 128, "purple")
    s.text(829, 122, "第二处：握完了、等 accept 的", C["purple"][2], 13.5, "middle", "bold")
    for i in range(3):
        s.rect(722 + i * 74, 136, 66, 34, "green", rx=4)
        s.text(755 + i * 74, 158, "2432", C["green"][2], 12, "middle")
    s.text(829, 192, "这时才建出 2432 字节的连接记录", WHITE, 12, "middle")
    s.text(829, 212, "最多 backlog + 1 个", GREY, 12, "middle")
    arrow(s, 954, 160, 990, 160)
    box(s, 992, 130, 170, 60, "blue", ["accept()", "程序拿到新 fd"], 12.5)
    # 满了怎么办
    arrow(s, 353, 224, 353, 286, C["red"][1])
    s.rect(180, 288, 346, 110, "red")
    s.text(196, 314, "第一处满了(实测：最多留 backlog + 1 个)", C["red"][2], 13, weight="bold")
    s.text(196, 338, "不再留小记录。把本来要记的东西算进", WHITE, 12.5)
    s.text(196, 360, "回包的起始编号里(cookie)，照常回第二个包。", WHITE, 12.5)
    s.text(196, 382, "第三个包带着这个编号回来，再验一下就行", GREY, 12)
    arrow(s, 829, 224, 829, 286, C["red"][1])
    s.rect(656, 288, 346, 110, "red")
    s.text(672, 314, "第二处满了", C["red"][2], 13, weight="bold")
    s.text(672, 338, "第三个包被丢掉，不建连接记录，也不通知对方。", WHITE, 12.5)
    s.text(672, 360, "对方以为连上了，发的数据没人确认，", WHITE, 12.5)
    s.text(672, 382, "只能一遍一遍重发", WHITE, 12.5)
    s.text(40, 448, "实测(H7)：listen(backlog=2) 后不 accept，6 个连接同时来。", WHITE, 13)
    s.text(40, 472, "6 个客户端的 connect 全部返回成功；服务端只有 3 条连接。另外 3 条的数据 3 秒里重发了 3 次，没有人确认。", GREY, 12.5)
    s.text(40, 494, "内核计数：改用 cookie 3 次；因为第二处满了丢掉 18 次。", GREY, 12.5)
    s.save("03-accept.svg")


# ---------------------------------------------------------------- 图 7：拥塞窗口的曲线
def cwnd():
    rows = list(csv.reader(open(Path(__file__).resolve().parent / "logs" / "H9-cwnd.csv", encoding="utf-8")))[1:]
    t = [float(r[0]) for r in rows]
    cw = [int(r[1]) for r in rows]
    ss = [int(r[2]) if r[2] else None for r in rows]
    st = [int(r[4]) for r in rows]
    tmax = int(t[-1]) + 2
    s = Svg(1200, 560)
    s.text(600, 36, f"内核的 TCP 在窄路上传 3000000 字节：自己试的那个数(snd_cwnd){t[-1]:.0f} 秒里的变化", WHITE, 17, "middle", "bold")
    X0, X1, Y0, H, YM = 90, 1150, 80, 380, 50

    def px(v):
        return X0 + (X1 - X0) * v / tmax

    def py(v):
        return Y0 + H - H * min(v, YM) / YM

    s.rect(X0, Y0, X1 - X0, H, fill="#0d1016", stroke=DIM, rx=0, sw=1)
    for v in range(0, YM + 1, 10):
        s.line(X0, py(v), X1, py(v), "#1c222c", 1)
        s.text(X0 - 8, py(v) + 4, str(v), GREY, 11.5, "end")
    s.text(X0 - 8, Y0 - 10, "包", GREY, 11.5, "end")
    for v in range(0, tmax + 1, 2):
        s.line(px(v), Y0 + H, px(v), Y0 + H + 5, DIM, 1)
        s.text(px(v), Y0 + H + 19, f"{v} 秒", GREY, 11.5, "middle")
    # 正在补丢包的时段
    i = 0
    while i < len(rows):
        if st[i] == 3:
            j = i
            while j + 1 < len(rows) and st[j + 1] == 3:
                j += 1
            s.rect(px(t[i]), Y0, max(2, px(t[j]) - px(t[i])), H, fill="#5f1e1e", stroke="none", rx=0)
            s.o[-1] = s.o[-1].replace('fill="#5f1e1e"', 'fill="#5f1e1e" fill-opacity="0.55"')
            i = j + 1
        else:
            i += 1
    d = []
    last = None
    for a, b in zip(t, ss):
        if b is None:
            last = None
            continue
        d.append(("M" if last is None else "H") + (f"{px(a):.1f},{py(b):.1f}" if last is None else f"{px(a):.1f}V{py(b):.1f}"))
        last = b
    s.o.append(f'  <path d="{" ".join(d)}" fill="none" stroke="{C["purple"][2]}" stroke-width="1.6" stroke-dasharray="6,4"/>')
    d = [("M" if k == 0 else "H") + (f"{px(a):.1f},{py(b):.1f}" if k == 0 else f"{px(a):.1f}V{py(b):.1f}") for k, (a, b) in enumerate(zip(t, cw))]
    s.o.append(f'  <path d="{" ".join(d)}" fill="none" stroke="{C["orange"][2]}" stroke-width="2"/>')
    lx = X0 + 10
    for col, name, dash in ((C["orange"][2], "snd_cwnd：自己试的上限", None), (C["purple"][2], "ssthresh：上次出事后记下的位置", "6,4")):
        s.line(lx, Y0 + H + 46, lx + 30, Y0 + H + 46, col, 2.5, dash)
        s.text(lx + 38, Y0 + H + 50, name, col, 12.5)
        lx += 60 + 13 * len(name)
    s.rect(lx, Y0 + H + 38, 18, 16, fill="#5f1e1e", stroke="none", rx=2)
    s.text(lx + 26, Y0 + H + 50, "正在补丢的包(Recovery)", GREY, 12.5)
    # 三处标注
    def callout(tx, ty, lines, ax, ay):
        s.line(tx, ty + 6, ax, ay, GREY, 1, "3,3")
        for i, l in enumerate(lines):
            s.text(tx, ty - (len(lines) - 1 - i) * 17, l, WHITE, 12)
    callout(px(0.9), py(47.5), ["① 起步：每个确认都加，0.3 秒从 10 到 36"], px(0.3), py(34))
    callout(px(3.1), py(10), ["② 丢包：砍到七成(42 → 29 → 20)，不是砍回 1"], px(2.5), py(21))
    callout(px(11.2), py(34), ["③ 慢慢长回去：刚砍完时慢，", "中间快，接近上次出事的位置又慢"], px(13.0), py(27))
    s.save("03-cwnd.svg")


# ---------------------------------------------------------------- 图 8：一路上排队的地方
def buffers():
    W, H = 1200, 900
    s = Svg(W, H)
    G, R, P = C["green"][2], C["red"][2], C["purple"][2]
    # 渐变和阴影
    k = s.o.index('  </defs>')
    extra = []
    for name, (fill, stroke, _) in C.items():
        extra.append(f'    <linearGradient id="g-{name}" x1="0" y1="0" x2="0" y2="1">'
                     f'<stop offset="0" stop-color="{stroke}" stop-opacity="0.42"/>'
                     f'<stop offset="1" stop-color="{fill}" stop-opacity="0.95"/></linearGradient>')
    extra.append('    <filter id="sh" x="-10%" y="-10%" width="120%" height="140%">'
                 '<feDropShadow dx="0" dy="4" stdDeviation="5" flood-color="#000" flood-opacity="0.55"/></filter>')
    for mid, col in (("m-w", "#c4cedc"), ("m-g", C["green"][1])):
        extra.append(f'    <marker id="{mid}" markerUnits="userSpaceOnUse" markerWidth="12" markerHeight="10" refX="11" refY="5" orient="auto">'
                     f'<path d="M0,0 L12,5 L0,10 z" fill="{col}"/></marker>')
    s.o[k:k] = extra

    def raw(t):
        s.o.append("  " + t)

    def card(x, y, w, h, color):
        raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="url(#g-{color})" '
            f'stroke="{C[color][1]}" stroke-width="1.4" filter="url(#sh)"/>')

    def badge(cx, cy, n, color):
        raw(f'<circle cx="{cx}" cy="{cy}" r="13" fill="{C[color][1]}"/>')
        s.text(cx, cy + 5, str(n), "#0a0c10", 13.5, "middle", "bold")

    def slots(x, y, states, size=13, gap=4):
        """states：一串字符。f=满的格子 a=另一种颜色的满格子 .=空格子 x=被丢掉的 _=缺口"""
        for i, c in enumerate(states):
            sx = x + i * (size + gap)
            if c == "f":
                raw(f'<rect x="{sx}" y="{y}" width="{size}" height="{size}" rx="3" fill="#cfd8e6" fill-opacity="0.9"/>')
            elif c == "a":
                raw(f'<rect x="{sx}" y="{y}" width="{size}" height="{size}" rx="3" fill="{C["orange"][2]}" fill-opacity="0.9"/>')
            elif c == "x":
                raw(f'<rect x="{sx}" y="{y}" width="{size}" height="{size}" rx="3" fill="none" stroke="{R}" stroke-width="1.4"/>')
                raw(f'<path d="M{sx + 3},{y + 3} L{sx + size - 3},{y + size - 3} M{sx + size - 3},{y + 3} L{sx + 3},{y + size - 3}" stroke="{R}" stroke-width="1.4"/>')
            elif c == "_":
                raw(f'<rect x="{sx}" y="{y}" width="{size}" height="{size}" rx="3" fill="none" stroke="#e0e6f0" stroke-opacity="0.55" stroke-width="1" stroke-dasharray="3,2"/>')
            else:
                raw(f'<rect x="{sx}" y="{y}" width="{size}" height="{size}" rx="3" fill="#ffffff" fill-opacity="0.07" stroke="#ffffff" stroke-opacity="0.22" stroke-width="1"/>')
        return x + len(states) * (size + gap)

    def pill(x, y, text, color, w=None):
        w = w or 22 + sum(12.6 if ord(ch) > 255 else 7.4 for ch in text)
        raw(f'<rect x="{x}" y="{y}" width="{w:.0f}" height="24" rx="12" fill="{color}" fill-opacity="0.14" stroke="{color}" stroke-opacity="0.75" stroke-width="1"/>')
        s.text(x + 11, y + 16.5, text, color, 12.5)

    def queue(x, y, w, h, color, n, title, desc, states, cap, full, fullcolor):
        card(x, y, w, h, color)
        badge(x + 24, y + 26, n, color)
        s.text(x + 46, y + 31, title, WHITE, 14.5, weight="bold")
        s.text(x + 16, y + 56, desc, GREY, 12)
        end = slots(x + 16, y + 68, states)
        s.text(end + 6, y + 79, cap, C[color][2], 12)
        pill(x + 14, y + h - 36, "满了 → " + full, fullcolor)

    def flow(d, color="#c4cedc", sw=2.2, dash=None, marker="m-w"):
        ds = f' stroke-dasharray="{dash}"' if dash else ""
        raw(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round"{ds} marker-end="url(#{marker})"/>')

    # 标题
    s.text(W / 2, 40, "数据一路上在哪些地方排队", WHITE, 21, "middle", "bold")
    s.text(W / 2, 64, "十一处排的是数据，两处排的是连接。每一处都在两边快慢或时机对不上的地方", GREY, 13, "middle")

    # 四列：从左到右是 程序 / 连接记录 / 网卡这一层 / 网卡
    cols = [(34, 196, "程序(用户态)"), (262, 388, "内核 · 连接记录"), (660, 240, "内核 · 网卡这一层"), (910, 256, "网卡")]
    for n, (cx, cw, name) in enumerate(cols):
        raw(f'<rect x="{cx}" y="84" width="{cw}" height="592" rx="14" fill="#ffffff" fill-opacity="{0.022 if n % 2 == 0 else 0.04}"/>')
        s.text(cx + cw / 2, 106, name, DIM, 12.5, "middle", "bold")
    # 两行：上面是发送方，下面是接收方
    for ty, name in ((196, "发送方的机器"), (536, "接收方的机器")):
        raw(f'<text x="18" y="{ty}" fill="{DIM}" font-size="12.5" font-weight="bold" text-anchor="middle" transform="rotate(-90 18 {ty})">{name}</text>')

    # ---- 发送方 ----
    Y1, HC = 124, 146
    queue(44, Y1, 176, HC, "blue", "①", "程序的缓冲", "准备好、还没 write 的", "ff...", "", "程序自己定", GREY)
    queue(274, Y1, 364, HC, "green", "②", "发送队列", "发了没确认的，和还没发的", "fffaa.......", "上限会自动调", "write 睡下等", G)
    s.text(290, Y1 + 100, "白格：发了没确认(底稿)　橙格：还没发", GREY, 11)
    queue(672, Y1, 216, HC, "orange", "③", "网卡前的排队", "加好了头，等着交给网卡", "ffff....", "1000 个", "丢", R)
    queue(922, Y1, 232, HC, "orange", "④", "网卡的发送环", "已经在网卡手里", "fff.....", "256 个", "让 ③ 先别给", G)
    flow(f"M 222 {Y1 + 44} H 270")
    flow(f"M 640 {Y1 + 44} H 668")
    flow(f"M 890 {Y1 + 44} H 918")
    s.text(246, Y1 + 34, "write", GREY, 11, "middle")

    # ---- 路上 ----
    queue(866, 318, 288, 124, "red", "⑤", "路上：路由器的队列", "不在两端的任何一台机器上", "ffffffffffx", "20 个", "丢，不通知任何人", R)
    flow(f"M 1090 {Y1 + HC + 4} V 313")
    flow("M 1090 446 V 485")

    # ---- 接收方 ----
    Y2 = 490
    queue(922, Y2, 232, HC, "orange", "⑥", "网卡的接收环", "到了，还没被取走", "ff......", "256 个", "网卡直接丢", R)
    queue(672, Y2, 216, HC, "orange", "⑦", "每个 CPU 的待处理队列", "取出来了，等着往上交", "fff.....", "1000 个", "丢", R)
    # 连接记录上的三个队列
    card(274, Y2, 364, 176, "green")
    s.text(290, Y2 + 28, "连接记录上的三个队列", WHITE, 14.5, weight="bold")
    s.text(624, Y2 + 28, "合用一个上限，会自动调", C["green"][2], 12, "end")
    rows = [("⑧", "待办队列", "程序占着锁时到的", "ff....."), ("⑨", "乱序队列", "提前到的，前面还缺", "_ff_f.."), ("⑩", "接收队列", "排好了，等 read", "ffff...")]
    for r, (n, name, what, st) in enumerate(rows):
        ry = Y2 + 40 + r * 34
        raw(f'<rect x="286" y="{ry}" width="340" height="28" rx="7" fill="#000000" fill-opacity="0.22"/>')
        badge(302, ry + 14, n, "green")
        s.text(322, ry + 19, name, WHITE, 12.5, weight="bold")
        s.text(384, ry + 19, what, GREY, 11.5)
        slots(502, ry + 7, st, 13, 4)
    pill(288, Y2 + 144, "快满了 → 报给对方的窗口变小，直到 0", G)
    queue(44, Y2, 176, HC, "blue", "⑪", "程序的缓冲", "读出来、还没处理的", "fff..", "", "程序自己定", GREY)
    flow(f"M 918 {Y2 + 44} H 892")
    flow(f"M 668 {Y2 + 44} H 642")
    flow(f"M 270 {Y2 + 44} H 224")
    s.text(247, Y2 + 34, "read", GREY, 11, "middle")

    # ---- 背压是怎么传回去的 ----
    flow(f"M 456 {Y2 - 6} V {Y1 + HC + 8}", C["green"][1], 2, "7,6", "m-g")
    s.text(474, 322, "背压从这里传回去", G, 13.5, weight="bold")
    s.text(474, 346, "⑩ 快满 → 接收方在包头里把窗口报小", WHITE, 12)
    s.text(474, 368, "→ ② 里的包发不出去 → ② 也满", WHITE, 12)
    s.text(474, 390, "→ 程序的 write 不返回", WHITE, 12)
    s.text(474, 420, "③ ~ ⑦ 没有这样的回路，满了只能丢", GREY, 11.5)
    flow(f"M 270 {Y1 + 96} H 224", C["green"][1], 2, "7,6", "m-g")
    s.text(247, Y1 + 114, "不返回", G, 11, "middle")

    # ---- listen 的两处 ----
    raw('<rect x="34" y="700" width="1132" height="176" rx="14" fill="#ffffff" fill-opacity="0.03"/>')
    s.text(52, 726, "listen 的那份记录上另有两处：排的是连接，不是数据", DIM, 12.5, weight="bold")
    queue(44, 738, 360, 126, "purple", "⑫", "握到一半的", "每格是一个 328 字节的小记录", "fff", "最多 backlog + 1 个", "不留记录，改用 cookie 握手", P)
    queue(440, 738, 380, 126, "purple", "⑬", "握完了、等 accept 的", "每格是一份 2432 字节的连接记录", "fff", "最多 backlog + 1 个", "丢掉握手的第三个包，不通知对方", R)
    flow("M 406 782 H 436")
    flow("M 822 782 H 850")
    raw(f'<rect x="854" y="764" width="118" height="36" rx="10" fill="url(#g-blue)" stroke="{C["blue"][1]}" stroke-width="1.2"/>')
    s.text(913, 787, "accept()", C["blue"][2], 13, "middle")
    # 图例
    s.text(1000, 752, "满了以后的三种做法", WHITE, 12.5, weight="bold")
    pill(1000, 764, "让上游等", G, 150)
    pill(1000, 796, "丢", R, 150)
    pill(1000, 828, "换一种不占地方的办法", P, 150)
    s.save("03-buffers.svg")


if __name__ == "__main__":
    # 2026-12-06 起，总览图和各实验的示意图改由 03-flow-figs.py 按新画法生成；
    # 上面 overview / two_doors / life / send / recv / accept_fig 是第一版的平铺画法，留着备查，不再调用。
    cwnd()
    buffers()
