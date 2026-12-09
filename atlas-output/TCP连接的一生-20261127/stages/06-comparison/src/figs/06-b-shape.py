#!/usr/bin/env python3
"""pics/06-b-shape.svg：§5 QUIC（quiche）整体的样子：连接记录在程序里，程序的循环推着它走。左边 Linux 的 TCP，右边 quiche。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "06-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

W, H = 1200, 1064
s = L.Fig(W, H, "QUIC（quiche）整体的样子：连接记录在程序里，程序的循环推着它走",
          "左边是 Linux 的 TCP，右边是 QUIC（quiche）；同一样东西画在同一个位置，没有的地方留空，标“没有”")
GT = "#8a95a5"
PAD = 11
LT = L.LIGHT


def card(x, y, w, h, color, title, lines=(), tsize=13, lsize=11.5, dashed=False, slots=None):
    inner = w - 2 * PAD
    if dashed:
        s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="#ffffff" fill-opacity="0.025" '
              f'stroke="#7a8595" stroke-width="1.5" stroke-dasharray="7,5"/>')
    else:
        s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="url(#g-{color})" '
              f'stroke="{L.EDGE[color]}" stroke-width="1.4" filter="url(#sh)"/>')
    cy = y + 21
    for ln in L.wrap(title, tsize, inner):
        s.text(x + PAD, cy, ln, "#c4cedc" if dashed else L.WHITE, tsize, weight="bold")
        cy += tsize + 3
    if slots:
        cy += 2
        s.slots(x + PAD, cy - 6, slots, size=14, gap=4)
        cy += 22
    cy += 1
    for txt in lines:
        for ln in L.wrap(txt, lsize, inner):
            s.text(x + PAD, cy, ln, GT if dashed else (LT.get(color) if False else L.GREY), lsize)
            cy += 15.5
    if cy - 11 > y + h:
        print(f"警告：放不下 {title} 底 {cy - 11:.0f} > {y + h}")


def empty(x, y, w, h, title, lines=()):
    card(x, y, w, h, "grey", title, lines, dashed=True)


def bigbox(x, y, w, h, label, color="#4a566a", lx=None, anchor="start"):
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="#ffffff" fill-opacity="0.025" '
          f'stroke="{color}" stroke-width="1.4"/>')
    s.text(lx if lx is not None else x + 16, y + 21, label, L.WHITE, 12.5, anchor, "bold")


def plate(x, y, w, h, label):
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{L.C["purple"][0]}" fill-opacity="0.38" '
          f'stroke="{L.EDGE["purple"]}" stroke-width="1.5"/>')
    s.text(x + 12, y + 22, label, LT["purple"], 12.5, weight="bold")


def lab(x, y, t, c, anchor="start", size=11.5):
    s.text(x, y, t, LT.get(c, c), size, anchor)


def vlab(x, y, t, c):
    s.raw(f'<text transform="translate({x},{y}) rotate(-90)" fill="{LT.get(c, c)}" font-size="11.5" text-anchor="middle">{t}</text>')


def banner(x, y, w, h, kind, pill_text, text):
    col = "green" if kind == "g" else "red"
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{L.C[col][0]}" fill-opacity="0.45" '
          f'stroke="{L.EDGE[col]}" stroke-width="1.3"/>')
    s.pill(x + 12, y + 10, pill_text, col)
    for i, ln in enumerate(L.wrap(text, 12, w - 24)):
        s.text(x + 12, y + 54 + i * 16, ln, L.WHITE, 12)


# ------------------------------------------------------------ 位置（左半 OFF=0，右半 OFF=580）
TOP = 108
L1Y, L1H = 142, 104
PY = 306                  # 连接记录底板顶
R0, R0H = PY + 34, 74
R1, R1H = R0 + R0H + 8, 106
R2, R2H = R1 + R1H + 8, 126
R3, R3H = R2 + R2H + 8, 58
PE = R3 + R3H + 12        # 底板底
L3Y, L3H = PE + 60, 64
NICY, NICH = L3Y + L3H + 44, 84
PXr = 106                 # 底板 x（相对半边）
PW = 472
CW_ = 144
C1, C2, C3 = 10, 164, 318  # 一排三张卡片的相对 x
D1, D2, D3 = 112, 144, 176  # 第三排宽度
E1, E2, E3 = 10, 132, 286

s.pill(30, 76, "Linux 的 TCP", "blue")
s.pill(610, 76, "QUIC（quiche）", "orange")
s.raw('<path d="M 600 100 V 1030" stroke="#2a3140" stroke-width="1.2" stroke-dasharray="5,5" fill="none"/>')

# ============================== 左半：Linux 的 TCP ==============================
o = 0
bigbox(30, TOP, 560, L1Y + L1H + 12 - TOP, "用户态进程")
bigbox(30, L1Y + L1H + 24, 560, L3Y + L3H + 14 - (L1Y + L1H + 24), "内核")
card(84, L1Y, 324, L1H, "blue", "程序", ["socket、write、read、close"])
empty(428, L1Y, 138, L1H, "没有", ["程序里没有连接表，内核按四个数查表"])
x0 = PXr
plate(x0, PY, PW, PE - PY, "连接记录：struct tcp_sock，在内核里")
banner(x0 + 10, R0, PW - 20, R0H, "g", "记录在内核里，程序不在它也在",
       "程序 close 或进程被杀：记录留在内核里，把没发完的数据发完")
card(x0 + C1, R1, CW_, R1H, "purple", "发送队列、重发队列、窗口")
card(x0 + C2, R1, CW_, R1H, "purple", "接收队列")
card(x0 + C3, R1, CW_, R1H, "purple", "待办队列", ["程序占着记录时，包先排在这里"], slots="ppp...")
card(x0 + E1, R2, D1, R2H, "purple", "一把锁", ["程序占着时，", "包进待办队列"])
card(x0 + E2, R2, D2, R2H, "red", "定时器",
     ["每条连接自己的", "重发、零窗口询问、", "延迟确认、保活等", "到点：占着就记一位，", "放锁时补做"])
card(x0 + E3, R2, D3, R2H, "blue", "三个入口",
     ["系统调用、收包软中断、", "到点的定时器", "可以在不同的 CPU 上", "同时发生"])
empty(x0 + 10, R3, PW - 20, R3H, "没有", ["TCP 里没有连接 ID 表、路径表、流表这几样"])
card(42, L3Y, 190, L3H, "orange", "IP 层")
card(256, L3Y, 310, L3H, "purple", "一张表：按四个数查", ["本机地址端口、对方地址端口"])
card(42, NICY + 0, 0, 0, "orange", "") if False else None
s.raw(f'<rect x="30" y="{NICY}" width="560" height="{NICH}" rx="12" fill="url(#g-grey)" stroke="#5c6675" stroke-width="1.3"/>')
s.text(46, NICY + 24, "网卡", L.GREY, 13, weight="bold")
card(110, NICY + 10, 464, NICH - 20, "orange", "大容器：一个容器装几十个包", ["到网卡前才拆开"])
# 箭头
s.flow(f"M 150 {L1Y + L1H} V {PY}", "blue", 2.4)
lab(158, 284, "write：拷进内核", "blue")
s.flow(f"M 330 {PY} V {L1Y + L1H}", "blue", 2.4)
lab(338, 284, "read", "blue")
s.flow(f"M 70 {NICY} V {L3Y + L3H}", "orange", 2.4)
lab(78, NICY - 16, "收包软中断", "orange")
s.flow(f"M 160 {L3Y + L3H} V {NICY}", "blue", 2.4)
lab(168, NICY - 16, "装成包发出", "blue")
s.flow(f"M 256 {L3Y + 32} H 232", "orange", 2.4)
lab(244, L3Y - 8, "凭四个数找", "orange", "middle")
s.flow(f"M 188 {PE} V {L3Y}", "blue", 2.4)
lab(196, PE + 20, "发送队列→IP 层", "blue")
s.flow(f"M 330 {L3Y} V {PE}", "orange", 2.4)
lab(338, PE + 28, "找到记录：没占着，当场处理", "orange")
s.flow(f"M 520 {L3Y} V {PE}", "orange", 2.4)
lab(512, PE + 46, "程序占着：排队", "orange", "end")

# ============================== 右半：QUIC（quiche） ==============================
o = 580
bigbox(610, TOP, 560, PE + 12 - TOP, "程序进程", "#4080c0")
kt = L3Y - 38
bigbox(610, kt, 560, L3Y + L3H + 14 - kt, "内核", lx=1154, anchor="end")
card(664, L1Y, 136, L1H, "blue", "程序的循环", ["poll、recv_from、", "sendto"])
card(840, L1Y, 148, L1H, "blue", "quiche 库", ["recv、send、", "on_timeout", "库不收包、不设定时器"])
card(1008, L1Y, 138, L1H, "purple", "程序里存连接的表", ["键是连接 ID", "示例服务端的", "ClientMap"])
x0 = PXr + o
plate(x0, PY, PW, PE - PY, "连接记录：Connection，在程序的内存里")
banner(x0 + 10, R0, PW - 20, R0H, "r", "没有谁再发包",
       "程序被杀：连接记录和 UDP socket 一起没了")
card(x0 + C1, R1, CW_, R1H, "purple", "发送：每条流的发送缓冲区", ["重发的是帧，不是原来的包"])
card(x0 + C2, R1, CW_, R1H, "purple", "接收：每条流的接收缓冲区")
empty(x0 + C3, R1, CW_, R1H, "没有待办队列", ["没有包在程序", "占着时排队"])
empty(x0 + E1, R2, D1, R2H, "没有锁", ["方法都是", "&mut self"])
card(x0 + E2, R2, D2, R2H, "red", "定时器",
     ["只算出还要等多久", "timeout()", "没有一个定时器", "真的挂在库里"])
card(x0 + E3, R2, D3, R2H, "blue", "三个入口",
     ["recv、send、on_timeout", "都是程序的循环在依次调", "没有软中断，没有别的", "上下文打断"])
card(x0 + 10, R3, PW - 20, R3H, "purple", "连接 ID 表、路径表、流表", ["TCP 里没有这几样"])
card(622, L3Y, 190, L3H, "orange", "UDP socket", ["普通的 UDP socket", "程序自己开"])
empty(836, L3Y, 310, L3H, "没有", ["内核里没有这条连接的记录"])
s.raw(f'<rect x="610" y="{NICY}" width="560" height="{NICH}" rx="12" fill="url(#g-grey)" stroke="#5c6675" stroke-width="1.3"/>')
s.text(626, NICY + 24, "网卡", L.GREY, 13, weight="bold")
empty(690, NICY + 10, 464, NICH - 20, "没有：库一次只给一个数据报", ["命令行服务端可选 UDP_SEGMENT"])
# 箭头
s.flow(f"M 700 {L1Y + L1H} V {PY}", "blue", 2.4)
lab(708, 284, "stream_send", "blue")
s.flow(f"M 860 {PY} V 262 H 770 V {L1Y + L1H}", "blue", 2.4)
lab(868, 284, "stream_recv", "blue")
s.flow(f"M 960 {L1Y + L1H} V {PY}", "orange", 2.4)
lab(968, 284, "改连接", "orange")
s.flow(f"M 800 170 H 840", "orange", 2.2)
lab(820, 162, "recv", "orange", "middle")
s.flow(f"M 840 202 H 800", "blue", 2.2)
lab(820, 195, "send", "blue", "middle")
# 通道里的两条
s.flow(f"M 630 {L3Y} V 172 H 664", "orange", 2.4)
vlab(621, 540, "程序自己读出来", "orange")
s.flow(f"M 664 204 H 650 V {L3Y}", "blue", 2.4)
vlab(666, 540, "sendto", "blue")
s.flow(f"M 660 {NICY} V {L3Y + L3H}", "orange", 2.4)
lab(668, NICY - 16, "UDP 数据报", "orange")
s.flow(f"M 740 {L3Y + L3H} V {NICY}", "blue", 2.4)
lab(748, NICY - 16, "写好的数据报发出", "blue")

# 最下面两行
y = NICY + NICH + 34
for i, ln in enumerate(["TCP 的连接记录在内核里，三个入口可以在不同的 CPU 上同时发生，要一把锁和待办队列排先后；",
                        "quiche 的连接记录在程序里，三个入口是程序循环里依次的三个调用，没有锁，也没有待办队列。"]):
    s.text(600, y + i * 20, ln, L.WHITE, 13, "middle")
s.save("06-b-shape.svg")
