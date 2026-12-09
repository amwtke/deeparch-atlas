#!/usr/bin/env python3
"""画 pics/07-skeleton.svg：一份连接记录、两个队列、三个入口(§3.1)。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "07-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

W, H = 1200, 868
s = L.Fig(W, H, "一份连接记录、两个队列、三个入口",
          "中间是连接记录；程序从上面来，包从下面来，定时器从旁边来")
GR = L.C["green"][1]; GRL = L.C["green"][2]
PL = L.LIGHT["purple"]


def cells(x, y, states, size=24, gap=4):
    """states: d 深格, l 浅格, . 空格"""
    for i, c in enumerate(states):
        sx = x + i * (size + gap)
        if c in "dl":
            op = 0.95 if c == "d" else 0.33
            s.raw(f'<rect x="{sx}" y="{y}" width="{size}" height="{size}" rx="3" fill="{PL}" fill-opacity="{op}" stroke="{PL}" stroke-opacity="0.8" stroke-width="1"/>')
        else:
            s.raw(f'<rect x="{sx}" y="{y}" width="{size}" height="{size}" rx="3" fill="#ffffff" fill-opacity="0.07" stroke="#ffffff" stroke-opacity="0.22" stroke-width="1"/>')
    return x + len(states) * (size + gap) - gap


def num(cx, cy, n):
    s.raw(f'<circle cx="{cx}" cy="{cy}" r="13" fill="#0a0c10" stroke="{GR}" stroke-width="2.2"/>')
    s.text(cx, cy + 5, n, GRL, 14, "middle", "bold")


# ---- 三层底板 ----
s.panel(20, 80, 1160, 130, "用户态")
s.panel(20, 224, 1160, 402, "内核")
s.panel(20, 632, 1160, 196, "收包一侧（也在内核里）")
s.raw('<line x1="20" y1="216" x2="1180" y2="216" stroke="#5c6675" stroke-width="1.6" stroke-dasharray="8,6"/>')
s.text(1170, 210, "系统调用", L.GREY, 13, "end", "bold")

CX = 600
# ---- 上层 ----
s.card(500, 92, 200, 70, "blue", "程序", ["手里只有一个 fd"], align="middle")
s.vl(CX, 162, 240, color="blue", sw=2.6)
num(CX, 190, "①")
s.text(625, 184, "入口一：程序的系统调用", L.LIGHT["blue"], 14, weight="bold")
s.text(625, 203, "write、read、close；在程序自己的时间里跑", L.GREY, 12)

# ---- 中层：file / socket / 连接记录 ----
s.card(500, 240, 200, 60, "purple", "file（192 字节）", ["打开了一个东西"], align="middle")
s.card(500, 322, 200, 60, "purple", "socket（832 字节）", ["下面用哪种协议"], align="middle")
s.vl(CX, 300, 322, color="blue", sw=2.4)
s.vl(CX, 382, 404, color="blue", sw=2.4)

s.card(460, 404, 280, 204, "purple", "连接记录", ["struct tcp_sock", "2432 字节（实验机上）"], align="middle", size=15)
s.raw('<line x1="480" y1="488" x2="720" y2="488" stroke="#c088ff" stroke-opacity="0.35"/>')
for i, t in enumerate(["发到哪、确认到哪", "收到哪", "两个窗口", "定时器"]):
    s.text(484, 510 + i * 22, t, L.WHITE, 13)

# 右上：file/socket 旁的量到的数
s.text(740, 262, "close 只收回 fd、file、socket；", L.WHITE, 14)
s.text(740, 283, "连接记录留下把数据发完", L.WHITE, 14)
s.text(740, 312, "去掉这一点：2097152 字节", L.LIGHT["red"], 14, weight="bold")
s.text(740, 333, "只到了 14480 字节", L.LIGHT["red"], 14, weight="bold")

# 锁、待办队列
s.raw('<rect x="752" y="426" width="16" height="12" rx="2" fill="#c4cedc"/>')
s.raw('<path d="M755,426 V421 a5,5 0 0 1 10,0 V426" fill="none" stroke="#c4cedc" stroke-width="2"/>')
s.text(776, 437, "一把锁", L.WHITE, 13, weight="bold")
s.text(780, 364, "待办队列", L.LIGHT["purple"], 13, weight="bold")
cells(780, 372, "dddl")
s.text(780, 414, "程序占着时，包先放这里", L.GREY, 12)
s.text(930, 388, "一次 echo 的 10 个包：", L.WHITE, 15)
s.text(930, 410, "6 个由软中断当场处理，", L.WHITE, 15)
s.text(930, 432, "4 个进了待办队列", GRL, 16, weight="bold")

# 接收队列
s.text(780, 506, "接收队列", L.LIGHT["purple"], 13, weight="bold")
e = cells(780, 515, "dddd..")
s.hl(740, 780, 527, color="purple", sw=1.8, head=False)
s.text(780, 562, "收到了，程序还没读的", L.GREY, 12)

# 发送队列
s.text(230, 506, "发送队列", L.LIGHT["purple"], 13, weight="bold")
cells(230, 515, "dddlll")
s.hl(398, 460, 527, color="purple", sw=1.8, head=False)
s.text(230, 562, "要发的，和发了还没确认的", L.GREY, 12)
s.raw(f'<rect x="230" y="572" width="11" height="11" rx="2" fill="{PL}" fill-opacity="0.95"/>')
s.text(248, 582, "深：发了没确认", L.GREY, 12)
s.raw(f'<rect x="230" y="590" width="11" height="11" rx="2" fill="{PL}" fill-opacity="0.33" stroke="{PL}" stroke-opacity="0.8"/>')
s.text(248, 600, "浅：还没发", L.GREY, 12)

# 定时器
s.card(40, 406, 190, 64, "red", "定时器", ["重发、窗口为 0 时去问"], align="middle")
s.hl(230, 460, 438, color="red", sw=2.6)
num(400, 438, "③")
s.text(250, 424, "入口三：定时器到点", L.LIGHT["red"], 14, weight="bold")

# ---- 下层：全机一张表、网卡 ----
s.card(500, 640, 200, 58, "purple", "全机一张表", ["凭两端地址和端口四个数找"], align="middle")
s.card(500, 764, 200, 54, "orange", "网卡", [], align="middle")
s.vl(CX, 764, 698, color="orange", sw=2.6)
s.vl(CX, 640, 610, color="orange", sw=2.6)
num(CX, 732, "②")
s.text(625, 724, "入口二：收包的软中断", L.LIGHT["orange"], 14, weight="bold")
s.text(625, 745, "不属于哪个程序；包到就跑", L.GREY, 12)
s.text(840, 764, "从包到网卡到叫醒程序", L.WHITE, 15)
s.text(840, 790, "0.038 毫秒", L.LIGHT["orange"], 18, weight="bold")
s.text(840, 814, "这段时间程序一直睡着", L.WHITE, 15)

s.text(W / 2, 852, "连接的一生，就是三个入口轮流动这份记录。", L.WHITE, 16, "middle", "bold")
s.save("07-skeleton.svg")
