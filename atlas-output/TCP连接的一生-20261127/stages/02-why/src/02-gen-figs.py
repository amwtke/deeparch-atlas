#!/usr/bin/env python3
"""生成第二篇的手绘图(不是日志渲染)，放进 pics/：
  02-overview.svg   八步：每一步坏在哪、补了什么、记下哪条硬条件
  02-window.svg     发送方和接收方各自手里的编号：六个办法落在哪
  02-window-slide.svg  窗口是一段编号范围，确认回来就往前挪
图里的数字全部取自 src/logs/ 的 E0 ~ E8。用法：python3 02-gen-figs.py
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


# ---------------------------------------------------------------- 图 1：八步
def overview():
    rows = [
        ("第 1 步", "丢包",
         ["链路丢 5% 的包：1000 块只收到 950 块，", "发送方和接收方都以为传完了"],
         ["包带编号；对方回确认；", "等不到确认就重发"], "C1·发包带上指纹"),
        ("第 2 步", "重复和乱序",
         ["确认丢了引起重发：文件多出 52 行；", "后发的包先到：文件里的行号乱了"],
         ["接收方只按编号顺序往下写：", "重复的丢掉，提前到的先存着"], "C2·到的次序不保证"),
        ("第 3 步", "等多久重发",
         ["固定等 0.2 秒：近的链路上传了 10.74 秒；", "远的链路上每个包都发了两遍"],
         ["边传边量往返时间(近的链路 0.64 秒)；", "超时一次，等待时间加倍"], "C3·延迟不可预知"),
        ("第 4 步", "对方来不及收",
         ["全速发：链路没丢包，接收方内核丢了 305 个；", "接收方写盘慢：60 秒只确认了 134 块"],
         ["接收方在确认里报“还能收多少”，", "发送方不超过它(10.76 秒传完，一个不丢)"], "C4·对方能收多少只有对方知道"),
        ("第 5 步", "路上挤",
         ["窄路每秒只过 119 个包：1 MB 传了 130.33 秒，", "路由器丢了 352 个"],
         ["发送方自己试探：没丢包慢慢加，", "丢了包就降下来(15.31 秒，丢 26 个)"], "C5·路上容量没人报"),
        ("第 6 步", "开头和结尾",
         ["一个迟到的旧包被写进了文件第 31 行；", "结束包丢了：分不清“传完了”和“对方死了”"],
         ["握手：互报一个随机的起始编号；", "结束包也编号、也要等确认"], "C6·两端只能靠包对齐状态"),
        ("第 7 步", "程序不在场",
         ["发送方被杀：从那一刻起一个包都不再发；", "接收方暂停 2 秒：对方白白重发 2 次"],
         ["连接的记录和定时器不放在进程里，", "放进内核"], "C7·进程不一定在场"),
        ("第 8 步", "一台机器上很多程序",
         ["发给 A 的包，B 也收到了一份；两个程序", "都不降速：各传 25 秒，路由器丢 18729 个"],
         ["包给谁、发多快，由所有程序都经过的", "那一层来定"], "C8·一台机器上很多程序"),
    ]
    rh, top = 66, 118
    H = top + len(rows) * rh + 74
    s = Svg(1200, H)
    s.text(600, 36, "八步：一个只会发包的程序，坏一次补一次", size=20, anchor="middle")
    s.text(600, 60, "每一行：这一步实测坏成什么样 → 补了什么办法 → 记下哪条绕不过去的硬条件", GREY, 13, "middle")
    cols = [(64, 150, "步", WHITE), (222, 400, "坏在哪(实测)", C["red"][2]),
            (630, 320, "补的办法", C["green"][2]), (958, 218, "硬条件", C["purple"][2])]
    for x, w, name, col in cols:
        s.text(x + 8, top - 12, name, col, 14)
    for i, (step, name, bad, fix, cons) in enumerate(rows):
        y = top + i * rh
        s.rect(64, y, 150, rh - 8, fill="#0d1117", stroke="#30363d")
        s.text(74, y + 24, step, GREY, 13)
        s.text(74, y + 44, name, WHITE, 14)
        s.rect(222, y, 400, rh - 8, "red")
        s.rect(630, y, 320, rh - 8, "green")
        s.rect(958, y, 218, rh - 8, "purple")
        for k, line in enumerate(bad):
            s.text(232, y + 24 + k * 20, line, C["red"][2], 12.5)
        for k, line in enumerate(fix):
            s.text(640, y + 24 + k * 20, line, C["green"][2], 12.5)
        s.text(968, y + 34, cons, C["purple"][2], 12.5)
    # 左边的两组
    y1, y2, y3 = top, top + 6 * rh - 8, top + 8 * rh - 8
    s.path(f"M52,{y1} L44,{y1} L44,{y2} L52,{y2}", C["orange"][1], 2)
    s.path(f"M52,{y2 + 8} L44,{y2 + 8} L44,{y3} L52,{y3}", C["blue"][1], 2)
    s.o.append(f'  <text transform="translate(30,{(y1 + y2) / 2}) rotate(-90)" fill="{C["orange"][2]}" '
               f'font-size="13" text-anchor="middle">为什么要有这些办法</text>')
    s.o.append(f'  <text transform="translate(30,{(y2 + 8 + y3) / 2}) rotate(-90)" fill="{C["blue"][2]}" '
               f'font-size="13" text-anchor="middle">为什么放进内核</text>')
    yb = top + len(rows) * rh + 18
    s.text(64, yb, "前六步补出来的六个办法，合起来就是 TCP 的形状；后两步说明这六个办法为什么不留在程序里。", C["orange"][2], 13)
    s.text(64, yb + 22, "数字取自 src/logs/ 的 E1 ~ E8。实验程序的重发办法很简单，绝对时间比真正的 TCP 差得多，看的是每一步前后的变化。", GREY, 12)
    s.save("02-overview.svg")


# ---------------------------------------------------------------- 图 2：两端手里的编号
def window():
    s = Svg(1200, 590)
    s.text(600, 36, "两端各自手里的编号：六个办法落在哪", size=20, anchor="middle")
    s.text(600, 60, "每一格是一个包(一块文件内容)。上面是发送方看到的，下面是接收方看到的", GREY, 13, "middle")

    x0, cw, ch = 60, 36, 44
    # ---- 发送方
    y = 120
    s.text(x0, y - 14, "发送方", WHITE, 16)
    segs = [("已经被确认", 6, None), ("在路上，还没确认", 7, "orange"), ("现在还可以发", 5, "green"), ("现在不能发", 12, None)]
    x = x0
    marks = {}
    for name, n, color in segs:
        for i in range(n):
            if color:
                s.rect(x + i * cw, y, cw - 4, ch, color)
            else:
                s.rect(x + i * cw, y, cw - 4, ch, fill="#0d1117", stroke="#30363d")
        tc = C[color][2] if color else (DIM if name == "现在不能发" else GREY)
        s.text(x + n * cw / 2 - 2, y + ch + 20, name, tc, 13, "middle")
        marks[name] = (x, x + n * cw)
        x += n * cw
    a, b = marks["在路上，还没确认"]
    c = marks["现在还可以发"][1]
    for xx, label, sub in [(a, "对方确认到这里", "之前的可以扔掉"), (b, "下一个要发的新包", ""), (c, "上限", "")]:
        s.line(xx - 2, y - 8, xx - 2, y + ch + 6, C["purple"][1], 2)
        s.text(xx - 2, y - 14, label, C["purple"][2], 12, "middle")
    s.text(a - 2, y + ch + 40, "第 1 步：最早那个没确认的包配一个定时器，到点还没确认就重发", GREY, 12)
    s.text(a - 2, y + ch + 58, "第 3 步：定时多久，按量出来的往返时间算；连续超时就加倍", GREY, 12)
    s.text(720, y + ch + 40, "第 2 步：在路上的可以不止一个", GREY, 12)
    s.text(720, y + ch + 58, "上限 = 对方确认到的位置 + 下面两个数里小的那个：", GREY, 12)
    s.text(720, y + ch + 76, "  第 4 步：对方报的“还能收多少”", C["blue"][2], 12)
    s.text(720, y + ch + 94, "  第 5 步：自己试出来的“路上容得下多少”", C["green"][2], 12)

    # ---- 中间的两种包
    ym = 290
    s.line(330, 248, 430, 372, C["orange"][1], 2, marker="ao")
    s.text(395, ym + 6, "数据包：编号 + 内容", C["orange"][2], 13)
    s.line(250, 372, 180, 248, C["blue"][1], 2, dash="6,4", marker="aw")
    s.text(40, ym + 6, "确认包：下一个该收的编号", C["blue"][2], 13)
    s.text(40, ym + 24, "＋ 我还能收多少", C["blue"][2], 13)
    s.text(720, ym + 30, "第 6 步：开始前先互报起始编号(握手)，编号从一个随机数起算；", GREY, 12)
    s.text(720, ym + 48, "“我发完了”也占一个编号，也要等确认", GREY, 12)

    # ---- 接收方
    y = 400
    s.text(x0, y - 14, "接收方", WHITE, 16)
    x = x0
    kinds = [None] * 4 + ["blue"] * 3 + ["exp"] + ["hole", "purple", "purple", "hole", "purple"] + ["free"] * 3 + ["out"] * 14
    for i, k in enumerate(kinds):
        xx = x0 + i * cw
        if k in ("blue", "purple"):
            s.rect(xx, y, cw - 4, ch, k)
        elif k == "exp":
            s.rect(xx, y, cw - 4, ch, fill="#0d1117", stroke=C["green"][1], sw=2.5)
        elif k in ("hole", "free"):
            s.rect(xx, y, cw - 4, ch, fill="#0d1117", stroke=C["blue"][1], dash="4,3")
        else:
            s.rect(xx, y, cw - 4, ch, fill="#0d1117", stroke="#30363d")
    lab = [(0, 4, "已经写进文件", GREY), (4, 3, "顺序对了，等写盘", C["blue"][2]),
           (8, 5, "提前到的先存着", C["purple"][2]), (13, 3, "空位", C["blue"][2]), (16, 14, "超出范围的包：不收", DIM)]
    for i, n, name, col in lab:
        s.text(x0 + (i + n / 2) * cw - 2, y + ch + 20, name, col, 13, "middle")
    xe = x0 + 7 * cw + (cw - 4) / 2
    s.line(xe, y - 26, xe, y - 3, C["green"][1], 2, marker="ag")
    s.text(xe, y - 32, "下一个该收的", C["green"][2], 12, "middle")
    bx1, bx2 = x0 + 7 * cw, x0 + 16 * cw - 4
    s.path(f"M{bx1},{y + ch + 30} L{bx1},{y + ch + 36} L{bx2},{y + ch + 36} L{bx2},{y + ch + 30}", C["blue"][1], 1.5)
    s.text((bx1 + bx2) / 2, y + ch + 52, "从“下一个该收的”起还能收 9 个：确认里报 9", C["blue"][2], 12, "middle")
    s.text(x0, y + ch + 78, "第 2 步：只按编号顺序往文件里写。编号在“下一个该收的”之前的是重复，丢掉；之后的先存着，等中间的空洞补上", GREY, 12)
    s.text(x0, y + ch + 96, "第 4 步：存包的地方有上限(这里画了 12 格，其中 3 格被等写盘的占着)。还能收几个，就在确认里报几", GREY, 12)
    s.text(x0, y + ch + 114, "这两排格子、几个指针、一个定时器，就是第一篇里说的“两端各一份记录”", C["orange"][2], 12)
    s.save("02-window.svg")


# ---------------------------------------------------------------- 图 3：窗口怎么往前挪
def slide():
    s = Svg(1200, 600)
    s.text(600, 38, "窗口 = 一段允许的编号范围；确认回来，这段范围往前挪", WHITE, 18, "middle", "bold")
    X0, CW, CH = 120, 48, 40

    def row(y, label, acked, flying, ready, note):
        s.text(X0 - 14, y + 26, label, GREY, 13, "end")
        for i in range(20):
            x = X0 + i * CW
            col = "green" if i < acked else "blue" if i < flying else "orange" if i < ready else None
            if col:
                s.rect(x + 2, y, CW - 4, CH, col, rx=4)
                s.text(x + CW / 2, y + 26, str(i), C[col][2], 14, "middle")
            else:
                s.rect(x + 2, y, CW - 4, CH, fill="#12151b", stroke=DIM, rx=4, sw=1)
                s.text(x + CW / 2, y + 26, str(i), DIM, 14, "middle")
        fx, fw = X0 + acked * CW, (ready - acked) * CW
        s.rect(fx - 3, y - 8, fw + 6, CH + 16, stroke=WHITE, rx=8, sw=2.5)
        s.text(fx + fw / 2, y - 18, note, WHITE, 13.5, "middle")
        ax = fx + CW / 2
        s.line(ax, y + CH + 34, ax, y + CH + 12, GREY, 1.2, marker="aw")
        s.text(ax, y + CH + 50, f"最早没确认的 = {acked}", GREY, 12.5, "end" if flying - acked < 4 else "middle")
        nx = X0 + flying * CW + CW / 2
        s.line(nx, y + CH + 34, nx, y + CH + 12, GREY, 1.2, marker="aw")
        s.text(nx, y + CH + 50, f"下一个要发的 = {flying}", GREY, 12.5, "start" if flying - acked < 4 else "middle")

    row(110, "这一刻", 4, 9, 12, "窗口：4 到 11，共 8 个编号")
    s.path("M 600 222 L 600 262", C["orange"][1], 2, marker="ao")
    s.text(616, 247, "收到一个确认：“下一个该是 6 号”(也就是 4 号、5 号收到了)", C["orange"][2], 13.5)
    row(310, "下一刻", 6, 9, 14, "窗口往前挪了 2 格：6 到 13。12 号、13 号现在可以发了")

    s.text(120, 458, "窗口有多长(图里画的是 8)，取下面两个数里小的那个：", WHITE, 14)
    s.rect(120, 474, 470, 56, "purple")
    s.text(136, 497, "对方在确认里报的：我还能收多少", C["purple"][2], 13.5)
    s.text(136, 518, "接收窗口 · 第 4 步 · C4·对方能收多少只有对方知道", GREY, 12.5)
    s.rect(610, 474, 470, 56, "orange")
    s.text(626, 497, "发送方自己试的：路上过得去多少", C["orange"][2], 13.5)
    s.text(626, 518, "拥塞窗口 cwnd · 第 5 步 · C5·路上容量没人报", GREY, 12.5)

    lx = 120
    for col, name in (("green", "已确认"), ("blue", "已发出，还没确认"), ("orange", "可以发，还没发")):
        s.rect(lx, 558, 18, 18, col, rx=3)
        s.text(lx + 26, 572, name, GREY, 12.5)
        lx += 60 + len(name) * 13
    s.rect(lx, 558, 18, 18, fill="#12151b", stroke=DIM, rx=3, sw=1)
    s.text(lx + 26, 572, "现在不许发", GREY, 12.5)
    s.text(1080, 572, "白框 = 窗口", WHITE, 12.5, "end")
    s.save("02-window-slide.svg")


if __name__ == "__main__":
    overview()
    window()
    slide()
