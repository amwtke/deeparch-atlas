#!/usr/bin/env python3
"""pics/06-a-shape.svg：§4 lwIP 整体的样子，左边 Linux，右边 lwIP。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "06-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

W, H = 1200, 925
s = L.Fig(W, H, "lwIP 整体的样子：一个线程，一个结构体，包到了直接调程序的函数",
          "左边 Linux，右边 lwIP；同一样东西画在同一个位置，没有的地方留虚线空框并标“没有”")
GREYT = "#8a95a5"
BG = "#10131a"


def empty(x, y, w, h, title, lines):
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="11" fill="#ffffff" fill-opacity="0.03" '
          f'stroke="#7a8595" stroke-width="1.5" stroke-dasharray="7,5"/>')
    s.text(x + 16, y + 30, title, "#c4cedc", 14, weight="bold")
    for i, ln in enumerate(lines):
        s.text(x + 16, y + 53 + i * 19, ln, GREYT, 12)


def bigbox(x, y, w, h, label, sub=None, color="#4a566a"):
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="#ffffff" fill-opacity="0.025" '
          f'stroke="{color}" stroke-width="1.4"/>')
    s.text(x + 16, y + 24, label, L.WHITE, 12.5, weight="bold")
    if sub:
        s.text(x + 16 + L.tw(label, 12.5) + 10, y + 24, sub, GREYT, 11.5)


# 行位置：两边共用
L1, L1H = 144, 84
L2, L2H = 298, 100
L3, L3H = 462, 160
L3B, L3BH = 638, 78
NIC, NICH = 772, 64

# 两个半边的标签
s.pill(30, 76, "Linux", "blue")
s.pill(680, 76, "lwIP", "orange")

# ============================== 左半：Linux ==============================
bigbox(30, 108, 480, 132, "用户态进程")
bigbox(30, 248, 480, 484, "内核")
s.card(46, L1, 220, L1H, "blue", "程序", ["系统调用 write、read"])
s.note(282, L1 + 40, ["程序和连接记录不在一起，", "中间隔着系统调用"], GREYT, size=11.5, gap=17)
for i, (col, t, ln) in enumerate([("blue", "系统调用", ["tcp_sendmsg"]),
                                  ("orange", "收包软中断", ["net_rx_action"]),
                                  ("red", "定时器", ["各种定时器", "每条连接各一套"])]):
    s.card(46 + i * 150, L2, 130, L2H, col, t, ln)
s.card(46, L3, 220, L3H, "purple", "连接记录（一个结构体）", ["struct tcp_sock"])
s.card(332, L3, 154, 136, "purple", "全机一张哈希表", ["（第五篇 §6）"])
s.slots(348, L3 + 66, "p.pp.pp", size=13, gap=4)
s.card(46, L3B, 120, L3BH, "purple", "记录上的锁", ["sk_lock"])
s.card(178, L3B, 120, L3BH, "purple", "待办队列")
s.slots(194, L3B + 44, "ppp", size=16, gap=5)
s.card(46, NIC, 440, NICH, "orange", "网卡驱动")
s.vl(106, L3 + L3H, L3B, head=False, color="d", sw=1.4)
s.vl(238, L3 + L3H, L3B, head=False, color="d", sw=1.4)

# 箭头
s.flow("M 110 228 V 298", "blue", 2.4)
s.text(120, 272, "write", L.LIGHT["blue"], 11.5)
s.flow("M 110 398 V 462", "blue", 2.4)
s.flow("M 186 462 V 230", "green", 2.4)
s.text(198, 273, "系统调用里拷给程序", L.LIGHT["green"], 11.5)
s.flow("M 315 772 V 398", "orange", 2.4)
s.flow("M 236 398 V 462", "orange", 2.4)
s.note(338, 414, ["先拿锁；", "程序占着记录", "就进待办队列"], L.LIGHT["orange"], size=11.5, gap=13)
s.flow("M 440 398 V 452 H 260 V 462", "red", 2, dash="6,4")

# ============================== 右半：lwIP ==============================
bigbox(680, 108, 496, 624, "同一个线程", "有操作系统时叫 tcpip_thread，没有时是程序的主循环")
s.card(696, L1, 468, L1H, "blue", "程序登记的五个函数", ["recv、sent、connected、poll、errf"])
s.card(724, L2, 220, L2H, "orange", "协议栈代码", ["tcp_input、tcp_output", "tcp_tmr"])
s.card(1010, L2, 154, L2H, "red", "全局定时器", ["tcp_tmr", "每 250 毫秒一次"])
s.raw('<rect x="540" y="298" width="110" height="100" rx="11" fill="url(#g-grey)" stroke="#5c6675" stroke-width="1.3"/>')
s.text(556, 328, "别的线程", L.GREY, 14, weight="bold")
s.text(556, 351, "顺序接口、", GREYT, 12)
s.text(556, 370, "socket 接口", GREYT, 12)
s.note(540, 416, ["发消息，", "或者拿全局锁"], GREYT, size=11.5, gap=14)
s.card(724, L3, 220, L3H, "purple", "连接记录（一个结构体）",
       ["struct tcp_pcb", "状态和编号", "窗口", "三条队列", "unsent、unacked、ooseq", "五个回调指针"])
# 链表
s.card(1010, L3, 154, 136, "purple", "活动连接链表", ["tcp_active_pcbs"])
for i in range(3):
    bx = 1026 + i * 44
    s.raw(f'<rect x="{bx}" y="{L3 + 66}" width="26" height="16" rx="3" fill="{L.LIGHT["purple"]}" fill-opacity="0.9"/>')
    if i < 2:
        s.flow(f"M {bx + 27} {L3 + 74} H {bx + 43}", "purple", 1.6)
s.note(1026, L3 + 104, ["没有哈希表，", "沿链表挨个比"], GREYT, size=11.5, gap=15)
empty(724, L3B, 120, L3BH, "没有", ["每条连接的锁"])
empty(856, L3B, 120, L3BH, "没有", ["待办队列"])
s.note(1004, L3B + 18, ["有操作系统时才有", "一把可选的全局锁"], GREYT, size=11.5, gap=15)
s.note(1010, 417, ["没有每条连接自己的", "定时器，记录里只有", "计数器"], GREYT, size=11.5, gap=14)
s.card(724, NIC, 440, NICH, "orange", "网卡驱动", ["netif->input"])
s.vl(784, L3 + L3H, L3B, head=False, color="d", sw=1.4)
s.vl(916, L3 + L3H, L3B, head=False, color="d", sw=1.4)

# 箭头
s.flow("M 990 772 V 430 H 925 V 398", "orange", 2.4)
s.text(1000, 756, "驱动把帧装进 pbuf 交上来", L.LIGHT["orange"], 11.5, anchor="start")
s.flow("M 770 398 V 462", "orange", 2.4)
s.note(782, 424, ["沿链表找到记录", "跑状态机"], L.LIGHT["orange"], size=11.5, gap=14)
s.flow("M 930 228 V 298", "blue", 2.4)
s.flow("M 880 398 V 462", "blue", 2.4)
s.text(942, 266, "程序调 tcp_write、tcp_output", L.LIGHT["blue"], 11.5)
s.flow("M 724 540 H 707 V 230", "green", 4.5)
s.text(720, 258, "直接调函数指针，同一条调用栈", L.LIGHT["green"], 12.5, weight="bold")
s.text(720, 275, "TCP_EVENT_RECV", GREYT, 11.5)
s.flow("M 1010 348 H 944", "red", 2, dash="6,4")
s.flow("M 944 372 H 968 V 505 H 1010", "purple", 1.6)
s.flow("M 650 348 H 678", "d", 1.4, dash="5,4")

# 最下面一行
s.text(600, 876, "Linux 三个入口可以在不同的 CPU 上同时发生（第五篇 §0.3）；lwIP 里同一时刻只有一处在改协议栈。",
       L.WHITE, 13, "middle")
s.save("06-a-shape.svg")
