#!/usr/bin/env python3
"""生成第一篇的三张手绘图(不是日志渲染)，放进 pics/：
  01-overview.svg         三台机器、五层：一个包怎么走，连接记在哪
  01-three-views.svg      一次收发，三处同时看
  01-outage-timeline.svg  断网 30 秒的时间线
图里的数字全部取自 src/logs/ 的 S04、S05、S06。用法：python3 01-gen-figs.py
"""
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


# ---------------------------------------------------------------- 图 1：总纲
def overview():
    s = Svg(1200, 690)
    s.text(600, 36, "三台机器、五层：一个包怎么走，连接记在哪", size=20, anchor="middle")
    s.text(600, 60, "实验里的三台机器：client 发 hello，经过 router，到 server", GREY, 13, "middle")

    cols = {"client": (40, 380), "router": (460, 280), "server": (780, 380)}
    heads = {"client": "client  10.0.1.2", "router": "router  10.0.1.1 | 10.0.2.1", "server": "server  10.0.2.2"}
    for k, (x, w) in cols.items():
        s.rect(x, 80, w, 500, fill="#0d1117", stroke="#30363d", rx=10)
        s.text(x + w / 2, 104, heads[k], WHITE, 15, "middle")

    rows = [  # y, h, 颜色, 层名
        (120, 62, "blue", "程序"),
        (194, 62, "purple", "socket 层"),
        (268, 100, "orange", "TCP 层"),
        (380, 76, "green", "IP 层"),
        (468, 62, "blue", "网卡"),
    ]
    body = {
        "client": [
            ["echo_client", 'write(3, "hello\\n", 6)'],
            ["给程序一个 fd", "fd 3 → socket"],
            ["连接记录(这一端)", "状态 ESTAB", "发到 / 被确认到 / 收到第几个字节", "发送缓冲区 + 接收缓冲区"],
            ["查路由表", "去 10.0.2.2：下一跳 10.0.1.1"],
            ["eth0"],
        ],
        "server": [
            ["echo_server", 'read(4, …) = 6'],
            ["给程序一个 fd", "fd 4 → socket"],
            ["连接记录(这一端)", "状态 ESTAB", "发到 / 被确认到 / 收到第几个字节", "发送缓冲区 + 接收缓冲区"],
            ["查路由表", "目的地址是本机：往上交"],
            ["eth0"],
        ],
    }
    for k in ("client", "server"):
        x, w = cols[k]
        for (y, h, color, name), lines in zip(rows, body[k]):
            s.rect(x + 16, y, w - 32, h, color)
            s.text(x + 28, y + 22, name, C[color][2], 14)
            for i, t in enumerate(lines):
                s.text(x + 108, y + 22 + i * 20, t, WHITE if i == 0 else GREY, 13)
    # router：只有下面两层
    x, w = cols["router"]
    s.rect(x + 16, 120, w - 32, 248, stroke="#30363d", dash="6,4", rx=6)
    s.text(x + w / 2, 196, "这台机器上没有", GREY, 14, "middle")
    s.text(x + w / 2, 220, "这条连接的任何记录", GREY, 14, "middle")
    s.text(x + w / 2, 248, "ss -tan 查出来是空的", DIM, 12, "middle")
    s.text(x + w / 2, 272, "它只看每个包头里的目的地址", DIM, 12, "middle")
    y, h, color, name = rows[3]
    s.rect(x + 16, y, w - 32, h, color)
    s.text(x + 28, y + 22, name, C[color][2], 14)
    s.text(x + 96, y + 22, "查路由表", WHITE, 13)
    s.text(x + 28, y + 44, "去 10.0.2.2：直接从 eth-s 发出", GREY, 13)
    y, h, color, name = rows[4]
    s.rect(x + 16, y, w - 32, h, color)
    s.text(x + 28, y + 22, name, C[color][2], 14)
    s.text(x + 100, y + 38, "eth-c", WHITE, 13)
    s.text(x + w - 60, y + 38, "eth-s", WHITE, 13, "end")

    # 连接：两份记录之间的虚线
    cy = 318
    s.line(cols["client"][0] + cols["client"][1] - 16, cy, cols["server"][0] + 16, cy,
           C["orange"][1], 2, "8,5")
    s.text(600, cy - 96, "", GREY)
    s.rect(478, cy - 15, 244, 30, fill="#0a0c10", stroke=C["orange"][1], rx=15, sw=1.2)
    s.text(600, cy + 5, "连接 = 两端各一份记录", C["orange"][2], 13, "middle")

    # 包走的路：client 往下 → router 上到 IP 再下 → server 往上
    cx = cols["client"][0] + cols["client"][1] - 34
    rx1, rx2 = cols["router"][0] + 90, cols["router"][0] + cols["router"][1] - 50
    sx = cols["server"][0] + cols["server"][1] - 34
    wire = 556
    s.path(f"M{cx},150 L{cx},{wire} L{rx1},{wire} L{rx1},446 L{rx2},446 L{rx2},{wire} L{sx},{wire} L{sx},156",
           WHITE, 2.2, marker="aw")
    s.text((cx + rx1) / 2, wire - 8, "虚拟网线", DIM, 12, "middle")
    s.text((rx2 + sx) / 2, wire - 8, "虚拟网线", DIM, 12, "middle")

    # 图例与读图提示
    s.line(60, 612, 110, 612, WHITE, 2.2, marker="aw")
    s.text(120, 617, "一个包走的路：两头走完五层，中间的 router 只到 IP 层", GREY, 13)
    s.line(60, 640, 110, 640, C["orange"][1], 2, "8,5")
    s.text(120, 645, "连接：不是一条线，是两端 TCP 层各存的一份记录，互相对得上", GREY, 13)
    lx = 760
    for i, (color, label) in enumerate([("blue", "程序 / 网卡"), ("purple", "socket 层"),
                                        ("orange", "TCP 层"), ("green", "IP 层")]):
        s.rect(lx + i * 108, 632, 14, 14, color, rx=3)
        s.text(lx + i * 108 + 20, 644, label, GREY, 12)
    s.text(600, 674, "数字和地址取自实跑日志 S02、S04、S05", DIM, 11, "middle")
    s.save("01-overview.svg")


# ---------------------------------------------------------------- 图 2：三处同时看
def three_views():
    s = Svg(1200, 800)
    s.text(600, 36, "一次收发，三处同时看：程序、网线、程序", size=20, anchor="middle")
    s.text(600, 60, "时间从上往下。数字取自实跑日志 S03、S04(时刻是 00:29 分的秒数)", GREY, 13, "middle")

    LX, RX = 395, 805          # 两条竖线：client 内核、server 内核
    s.rect(20, 80, 350, 690, fill="#0d1117", stroke="#30363d", rx=10)
    s.rect(830, 80, 350, 690, fill="#0d1117", stroke="#30363d", rx=10)
    s.text(195, 104, "client 程序做的系统调用", C["blue"][2], 14, "middle")
    s.text(1005, 104, "server 程序做的系统调用", C["blue"][2], 14, "middle")
    s.text(600, 104, "router 上抓到的包", C["orange"][2], 14, "middle")
    s.line(LX, 116, LX, 760, "#30363d", 2)
    s.line(RX, 116, RX, 760, "#30363d", 2)
    s.text(LX, 778, "client 内核", DIM, 12, "middle")
    s.text(RX, 778, "server 内核", DIM, 12, "middle")

    def call(side, y, t, code, note=None, color="blue"):
        x = 34 if side == "L" else 844
        s.rect(x, y - 18, 322, 46 if note else 28, color, rx=5)
        s.text(x + 10, y, f"{t}  {code}", WHITE, 12.5)
        if note:
            s.text(x + 10, y + 19, note, GREY, 12)

    def pkt(y, direction, flags, detail, color="orange", t=""):
        st = C[color][1]
        mk = {"orange": "ao", "green": "ag"}[color]
        if direction == ">":
            s.line(LX + 4, y, RX - 6, y, st, 1.8, marker=mk)
        else:
            s.line(RX - 4, y, LX + 6, y, st, 1.8, marker=mk)
        s.text(600, y - 7, f"{flags}  {detail}", C[color][2], 12.5, "middle")
        if t:
            s.text(600, y + 15, t, DIM, 11, "middle")

    def band(y1, y2, label):
        s.line(LX + 18, y1, LX + 18, y2, DIM, 1)
        s.text(600, y1 - 8, label, WHITE, 13, "middle")

    # 服务端先准备好
    call("R", 140, "48.029", "socket() = 3")
    call("R", 174, "48.029", "bind(3, 0.0.0.0:9000) = 0")
    call("R", 208, "48.030", "listen(3, 16) = 0")
    call("R", 242, "48.030", "accept(3, …)  开始等", "等了 3.047622 秒才返回 4", "purple")

    # 建立连接
    s.text(600, 262, "① 建立连接：3 个包，共 95 微秒", WHITE, 13, "middle")
    call("L", 290, "51.077", "socket() = 3")
    call("L", 324, "51.077", "connect(3, 10.0.2.2:9000)", "0.000318 秒后返回 0", "purple")
    pkt(300, ">", "[S]", "seq 3528754874", t="51.077686")
    pkt(338, "<", "[S.]", "seq 2105014217, ack 3528754875", t="51.077750")
    pkt(376, ">", "[.]", "ack 1", t="51.077781")
    call("R", 310, "51.077", "accept 返回 4", "4 = 这条连接的 fd", "purple")
    call("R", 372, "51.077", "read(4, …)  开始等")

    # 发 6 个字节
    s.text(600, 428, "② client 发 6 个字节：2 个包", WHITE, 13, "middle")
    call("L", 462, "52.080", 'write(3, "hello\\n", 6) = 6', "0.000429 秒后返回", "green")
    pkt(466, ">", "[P.]", "seq 1:7, ack 1, length 6", "green", "52.080333")
    pkt(504, "<", "[.]", "ack 7", t="52.080434")
    call("R", 462, "52.080", 'read(4, "hello\\n", 1024) = 6', "一共等了 1.002640 秒", "green")

    # 回 6 个字节
    s.text(600, 556, "③ server 回 6 个字节：2 个包", WHITE, 13, "middle")
    call("R", 590, "52.080", 'write(4, "hello\\n", 6) = 6', None, "green")
    pkt(594, "<", "[P.]", "seq 1:7, ack 7, length 6", "green", "52.080793")
    pkt(632, ">", "[.]", "ack 7", t="52.080838")
    call("L", 590, "52.080", 'read(3, "hello\\n", 1024) = 6', "0.000223 秒后返回", "green")
    call("L", 652, "52.081", 'write(1, "echo: hello\\n", 12)', "打印到屏幕")

    # 读图提示
    s.rect(420, 664, 360, 92, fill="#0d1117", stroke="#30363d", rx=8)
    s.text(434, 686, "seq 1:7  = 这个包带的是第 1 到第 6 个字节", GREY, 12)
    s.text(434, 706, "ack 7    = 7 之前的都收到了，下一个要第 7 个", GREY, 12)
    s.text(434, 726, "[S] 开始  [P] 带数据  [.] 确认  [F] 结束", GREY, 12)
    s.text(434, 746, "两个方向各编各的号，都从 1 数起", GREY, 12)
    s.save("01-three-views.svg")


# ---------------------------------------------------------------- 图 3：断网时间线
def outage():
    s = Svg(1200, 560)
    s.text(600, 36, "断网 30 秒：连接记录还在，数据晚 26.5 秒送到", size=20, anchor="middle")
    s.text(600, 60, "横轴是从 router 停止转发算起的秒数。数字取自实跑日志 S06", GREY, 13, "middle")

    X0, PX = 190, 24.0          # 0 秒的位置；每秒多少像素
    def x(t): return X0 + t * PX
    T_END = 40.5
    CUT, WRITE, BACK, OK = 0.0, 10.013, 30.013, 36.513
    sends = [10.013, 10.216, 10.423, 10.834, 11.680, 13.343, 16.607, 23.199, 36.513]

    rows = {"fw": 110, "cs": 190, "snd": 270, "srv": 350, "app": 430}
    labels = {"fw": ["router", "是否转发"], "cs": ["两端的", "连接记录"], "snd": ["client 网卡", "发出的包"],
              "srv": ["server 网卡", "收到的包"], "app": ["client", "程序"]}
    for k, y in rows.items():
        s.text(30, y - 2, labels[k][0], WHITE, 13)
        s.text(30, y + 16, labels[k][1], GREY, 13)

    # 时间轴
    ax = 490
    s.line(x(-2), ax, x(T_END), ax, DIM, 1)
    for t in range(0, 41, 5):
        s.line(x(t), ax - 4, x(t), ax + 4, DIM, 1)
        s.text(x(t), ax + 20, f"{t} 秒", DIM, 12, "middle")

    # router：转发 / 不转发
    y = rows["fw"]
    s.rect(x(-2), y - 16, x(CUT) - x(-2), 32, "green", rx=4)
    s.rect(x(CUT), y - 16, x(BACK) - x(CUT), 32, "red", rx=4)
    s.rect(x(BACK), y - 16, x(T_END) - x(BACK), 32, "green", rx=4)
    s.text(x(15), y + 5, "停止转发 30 秒：经过它的包全部丢掉", C["red"][2], 13, "middle")
    s.text(x(35.3), y + 5, "恢复转发", C["green"][2], 13, "middle")

    # 连接记录：一直是 ESTAB
    y = rows["cs"]
    s.rect(x(-2), y - 16, x(T_END) - x(-2), 32, "orange", rx=4)
    s.text(x(19), y + 5, "client 和 server 上一直都是 ESTAB(第 12 秒用 ss 查过)", C["orange"][2], 13, "middle")

    # client 发出的包
    y = rows["snd"]
    for i, t in enumerate(sends):
        ok = i == len(sends) - 1
        col = C["green"][1] if ok else C["red"][1]
        s.line(x(t), y - 16, x(t), y + 16, col, 2.5)
    s.text(x(10.0) - 6, y - 24, "同一个包(seq 7:21，14 字节)发了 9 次", WHITE, 12.5)
    gaps = [("0.20", 10.11), ("0.21", 10.32), ("0.41", 10.63), ("0.85", 11.26), ("1.66", 12.51),
            ("3.26", 14.98), ("6.59", 19.90), ("13.31", 29.86)]
    for g, t in gaps[4:]:
        s.text(x(t), y + 5, g + " 秒", GREY, 12, "middle")
    s.text(x(10.0) - 6, y + 34, "前 4 次间隔：0.20、0.21、0.41、0.85 秒；之后每次大约翻一倍", GREY, 12)
    s.text(x(OK) + 8, y - 4, "第 9 次", C["green"][2], 12)
    s.text(x(OK) + 8, y + 13, "送到了", C["green"][2], 12)

    # server 收到的包
    y = rows["srv"]
    s.line(x(-2), y, x(T_END), y, "#30363d", 1, "4,4")
    s.line(x(OK), y - 16, x(OK), y + 16, C["green"][1], 2.5)
    s.text(x(15), y - 8, "前 8 次，server 一个都没收到", GREY, 12.5, "middle")
    s.text(x(OK) + 8, y + 5, "36.513 秒", C["green"][2], 12)

    # client 程序
    y = rows["app"]
    s.line(x(WRITE), y - 22, x(WRITE), y + 16, C["blue"][1], 2.5)
    s.text(x(WRITE) - 8, y - 2, "write 14 字节", C["blue"][2], 12.5, "end")
    s.text(x(WRITE) - 8, y + 15, "0.000140 秒就返回", GREY, 12, "end")
    s.rect(x(WRITE) + 4, y - 14, x(OK) - x(WRITE) - 8, 28, "blue", rx=4)
    s.text((x(WRITE) + x(OK)) / 2, y + 5, "read 一直等，等了 26.499213 秒", C["blue"][2], 13, "middle")
    s.text(x(OK) + 8, y + 5, "收到回声", C["green"][2], 12)

    # 竖向参考线
    for t, label in [(CUT, "0：断网"), (BACK, "30.013：恢复")]:
        s.line(x(t), 84, x(t), ax, DIM, 1, "3,4")
    s.text(x(T_END), 468, "恢复后没有人通知 client，它等到自己的下一次重发(恢复后 6.50 秒)才送到", GREY, 12, "end")
    s.text(600, 540, "红色竖线 = 发出去但被丢掉   绿色竖线 = 送到了", DIM, 12, "middle")
    s.save("01-outage-timeline.svg")


overview()
three_views()
outage()
