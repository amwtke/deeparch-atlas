#!/usr/bin/env python3
"""pics/06-a-diff.svg：§4 lwIP 做法最不一样的一处：同一个线程里直接调回调，不要锁和待办队列。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "06-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

W, H = 1200, 790
s = L.Fig(W, H, "同一个线程里直接调回调，所以 lwIP 不要锁和待办队列",
          "左边 Linux 三个入口都要先过一把锁；右边 lwIP 一次只处理一件；中间是 C7·进程不一定在场 在这里怎么变了")
GREYT = "#8a95a5"


def empty(x, y, w, h, title, lines):
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="11" fill="#ffffff" fill-opacity="0.03" '
          f'stroke="#7a8595" stroke-width="1.5" stroke-dasharray="7,5"/>')
    s.text(x + 16, y + 30, title, "#c4cedc", 14, weight="bold")
    for i, ln in enumerate(lines):
        s.text(x + 16, y + 53 + i * 19, ln, GREYT, 12)


# 栏位
LX, RX, MX = 36, 746, 498
s.pill(20, 76, "Linux", "blue")
s.pill(730, 76, "lwIP", "orange")
s.pill(490, 76, "变了什么", "w")
s.panel(20, 108, 450, 664)
s.panel(730, 108, 450, 664)
s.panel(486, 108, 228, 664)

R1, R1H = 120, 100      # 入口
R2, R2H = 256, 100      # 锁的位置
R3, R3H = 410, 150      # 记录和队列
R4 = 632                # 数字

# ============================== 左栏：Linux ==============================
for i, (col, t1, t2, cpu) in enumerate([("blue", "程序的", "系统调用", "CPU 0"),
                                        ("orange", "收包", "软中断", "CPU 1"),
                                        ("red", "到点的", "定时器", "CPU 2")]):
    x = LX + i * 105
    s.card(x, R1, 90, R1H, col)
    s.text(x + 12, R1 + 28, t1, L.WHITE, 14, weight="bold")
    s.text(x + 12, R1 + 50, t2, L.WHITE, 14, weight="bold")
    s.text(x + 12, R1 + 78, cpu, L.GREY, 12)
    s.flow(f"M {x + 45} {R1 + R1H} V {R2}", col, 2.4)
s.card(LX, R2, 300, R2H, "purple", "连接记录上的锁", ["sk_lock", "分两层：自旋锁 slock、占用标记 owned"])
s.flow(f"M {LX + 100} {R2 + R2H} V {R3}", "purple", 2.4)
s.card(LX, R3, 200, 80, "purple", "连接记录", ["struct tcp_sock"])
s.card(LX + 220, R3, 202, R3H, "purple", "待办队列")
s.slots(LX + 236, R3 + 42, "ppppppp", size=16, gap=4)
s.note(LX + 236, R3 + 86, ["程序占着记录时，", "到的包排在这里，", "放锁时由程序处理"], L.GREY, size=12, gap=18)
s.flow(f"M {LX + 220} {R3 + 40} H {LX + 202}", "d", 1.6, dash="4,3")
# 数字
s.card(LX, R4, 422, 124, "purple", "程序占着记录 8 秒的实验（第五篇 §9）")
s.text(LX + 16, R4 + 62, "104960 字节", L.LIGHT["purple"], 17, weight="bold")
s.text(LX + 16, R4 + 82, "待办队列的上限", L.GREY, 12)
s.text(LX + 160, R4 + 62, "约 100 KB", L.LIGHT["orange"], 17, weight="bold")
s.text(LX + 160, R4 + 82, "的包进了队列", L.GREY, 12)
s.text(LX + 290, R4 + 62, "1844 到 1845", L.LIGHT["red"], 17, weight="bold")
s.text(LX + 290, R4 + 82, "个包被丢掉", L.GREY, 12)
s.text(LX + 16, R4 + 108, "队列有字节上限，占着的时间一长，超出的包就丢。", L.GREY, 12)

# ============================== 右栏：lwIP ==============================
s.card(RX, R1, 270, R1H, "orange", "协议栈线程（或主循环）", ["tcpip_thread 的循环"])
s.text(RX + 176, R1 + 53, "一次只处理一件", L.GREY, 11.5)
for i, t in enumerate(["包到了", "程序调用", "定时器到点"]):
    cx = RX + 12 + i * 82
    s.raw(f'<rect x="{cx}" y="{R1 + 68}" width="74" height="20" rx="5" fill="#0a0c10" fill-opacity="0.45" stroke="{L.EDGE["orange"]}" stroke-width="1"/>')
    s.text(cx + 37, R1 + 83, t, L.LIGHT["orange"], 11.5, "middle")
s.card(RX + 282, R1, 140, R1H, "blue", "程序登记的函数", ["recv"])
empty(RX, R2, 300, R2H, "没有每条连接的锁", ["有操作系统时才有一把", "全局锁，默认开"])
s.card(RX, R3, 200, 80, "purple", "连接记录", ["struct tcp_pcb"])
empty(RX + 220, R3, 202, 70, "没有待办队列", [])
s.card(RX + 220, R3 + 80, 202, 70, "purple", "refused_data", ["只存一包"])
s.card(RX, R3 + 96, 200, 110, "orange", "tcp_input_pcb", ["正在处理哪条连接", "回调里的发送推迟", "到包处理完"])
s.flow(f"M {RX + 100} {R3 + 96} V {R3 + 82}", "orange", 2)
# 绿色粗箭头：记录 -> 程序登记的函数
s.flow(f"M {RX + 184} {R3} V {R3 - 18} H {RX + 380} V {R1 + R1H + 2}", "green", 4.5)
s.text(RX + 200, R3 - 26, "直接调函数，同一条调用栈", L.LIGHT["green"], 12.5, weight="bold")
# 数字
s.card(RX, R4, 422, 124, "purple", "默认连接记录池（MEMP_NUM_TCP_PCB）")
s.text(RX + 16, R4 + 66, "5 条", L.LIGHT["purple"], 18, weight="bold")
s.text(RX + 90, R4 + 66, "默认只有 5 条连接记录", L.GREY, 12)
s.text(RX + 16, R4 + 96, "这是 opt.h 里的默认，真实产品会覆盖。", L.GREY, 12)

# ============================== 中栏：变了什么 ==============================
def mid(y, lines, size=12, gap=18, color=None):
    for i, ln in enumerate(lines):
        col, txt = ln if isinstance(ln, tuple) else (color or L.GREY, ln)
        s.text(MX + 10, y + i * gap, txt, col, size)

mid(R1 + 24, [(L.LIGHT["blue"], "Linux：程序会死、"), (L.LIGHT["blue"], "会睡着，包到时不能"), (L.LIGHT["blue"], "等它。"),
              (L.LIGHT["orange"], "lwIP：程序就是回调"), (L.LIGHT["orange"], "函数，和协议栈一起启动、"), (L.LIGHT["orange"], "一起结束。")], gap=16)
s.raw(f'<rect x="{MX}" y="{R2 + 10}" width="212" height="80" rx="10" fill="#ffffff" fill-opacity="0.06" stroke="#c4cedc" stroke-width="1.4"/>')
s.text(MX + 106, R2 + 36, "C7·进程不一定在场", L.WHITE, 14, "middle", "bold")
s.text(MX + 106, R2 + 58, "在回调接口里不成立", L.LIGHT["green"], 13, "middle", "bold")
mid(R2 + 118, ["用顺序接口时，程序在", "别的线程里，记录仍在", "协议栈这一边：换了", "地方成立。"], gap=16, size=11.5)
mid(R3 + 70, ["Linux 靠队列排先后；", "lwIP 靠轮流跑。"], gap=18, size=12)
mid(R4 + 24, ["代价：回调里不能做慢事，", "否则所有连接一起停。"], gap=18, size=12, color=L.LIGHT["red"])
s.save("06-a-diff.svg")
