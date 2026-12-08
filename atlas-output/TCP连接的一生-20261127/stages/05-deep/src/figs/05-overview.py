#!/usr/bin/env python3
"""pics/05-overview.svg：全文 §1 总览图，十二个判断在一条连接里的位置。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "05-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

W, H = 1200, 862
s = L.Fig(W, H, "十二个零件，各改了哪一处",
          "从上到下是程序、内核里的连接记录、包进出的路。红色标签是这一篇改掉的十二个判断，标签上的 § 是讲它的那一节")

LBL_W = 115
def layer(y, h, name, sub):
    s.panel(20, y, 1160, h, strong=True)
    s.raw(f'<line x1="{20 + LBL_W}" y1="{y + 12}" x2="{20 + LBL_W}" y2="{y + h - 12}" stroke="#ffffff" stroke-opacity="0.10"/>')
    s.text(34, y + 34, name, L.WHITE, 15, weight="bold")
    for i, t in enumerate(sub):
        s.text(34, y + 56 + i * 17, t, L.DIM, 12)

def rtag(right, y, text):
    """红色标签：右端对齐 right，上沿 y，高 24。"""
    w = L.tw(text, 12) + 26
    x = right - w
    s.raw(f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="24" rx="12" fill="#5f1e1e" stroke="#e05050" stroke-width="1.8"/>')
    s.text(x + w / 2, y + 16.5, text, "#ffb0b0", 12, "middle", "bold")

def qcard(x, y, w, h, title, sub, slots, tsize=13):
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="11" fill="url(#g-purple)" stroke="{L.EDGE["purple"]}" stroke-width="1.4" filter="url(#sh)"/>')
    s.text(x + 14, y + 28, title, L.WHITE, tsize, weight="bold")
    ty = y + 50
    for ln in sub:
        s.text(x + 14, ty, ln, L.GREY, 12); ty += 18
    s.slots(x + 14, y + h - 26, slots, 13, 4)

# ---------------- 四层底板 ----------------
Y1, H1 = 80, 96
Y2, H2 = 186, 330
Y3, H3 = 526, 190
Y4, H4 = 726, 70
layer(Y1, H1, "程序", ["系统调用里"])
layer(Y2, H2, "连接记录", ["内核内存里"])
layer(Y3, H3, "包的路", ["发送路径和", "软中断"])
layer(Y4, H4, "线上", ["网卡和对方"])

# ---------------- 第 1 层：程序 ----------------
c1y, c1h, c1w = 100, 64, 225
L1 = [(160, "socket / listen / accept", "建"), (420, "write", "发"), (680, "read", "收"), (940, "close", "关")]
for x, t, sub in L1:
    s.card(x, c1y, c1w, c1h, "blue", t, [sub], align="middle")

# ---------------- 第 2 层：连接记录 ----------------
ty, th = 216, 110
s.card(145, ty, 175, th, "purple", "socket 和连接记录", ["两个对象，寿命不一样"])
qcard(335, ty, 155, th, "握到一半的", [], "pppp..")
qcard(500, ty, 185, th, "握完了等 accept 的", [], "ppp...")
qcard(695, ty, 175, th, "发送队列", ["write 进来的数据，", "没确认的留着"], "ppppp..")
qcard(880, ty, 95, th, "接收队列", [], "pppp")
qcard(985, ty, 150, th, "待办队列", L.wrap("程序占着记录时，包先放这里", 12, 122), "pppp..")
py = ty + th + 6
rtag(320, py, "§5 close 时不留记录")
rtag(685, py, "§10 去掉等 accept 的上限")
rtag(870, py, "§13 去掉发送缓冲区上限")
rtag(1135, py, "§9 去掉待办队列上限")

ly, lh = 382, 80
LOW = [(145, "orange", "小包合并", "不满一个包的数据，先不发", "§15 去掉这个判断"),
       (405, "orange", "拥塞窗口", "路上最多放多少个包", "§12 去掉这道检查"),
       (665, "orange", "重发", "两条路：看确认、等定时器", "§11 只留定时器"),
       (925, "red", "定时器", "重发、询问、保活、延迟确认", "§14 去掉零窗口询问")]
for x, col, t, sub, tag in LOW:
    s.card(x, ly, 210, lh, col, t, [sub])
    rtag(x + 210, ly + lh + 6, tag)

# ---------------- 第 3 层：包的路 ----------------
c3y, c3h = Y3 + 46, 84
s.raw(f'<line x1="680" y1="{Y3 + 14}" x2="680" y2="{Y3 + H3 - 14}" stroke="#ffffff" stroke-opacity="0.10"/>')
s.text(145, Y3 + 28, "发出去", L.GREY, 13, weight="bold")
s.text(700, Y3 + 28, "收进来", L.GREY, 13, weight="bold")
s.card(145, c3y, 270, c3h, "orange", "包的容器", ["sk_buff：底稿和发出去的共用数据"])
s.card(450, c3y, 210, c3h, "orange", "攒成大包，最后再拆", ["一趟带几十个包的数据"])
s.card(700, c3y, 205, c3h, "orange", "软中断收包", ["一次最多收多少，有上限"])
s.card(940, c3y, 225, c3h, "purple", "查表", ["按四个数算格子，找到连接记录"])
rtag(415, c3y + c3h + 6, "§7 每次整份拷贝")
rtag(660, c3y + c3h + 6, "§16 一趟只带一个包")
rtag(905, c3y + c3h + 6, "§8 去掉这个上限")
rtag(1165, c3y + c3h + 6, "§6 只按端口算格子")

# ---------------- 第 4 层：线上 ----------------
c4y, c4h = Y4 + 12, 46
s.card(145, c4y, 615, c4h, "grey", "本机网卡（实验里是 veth）", [], align="middle")
s.card(940, c4y, 225, c4h, "grey", "对方", [], align="middle")
my = c4y + c4h / 2
s.flow(f"M 775 {my} H 925", "w", 2.2)
s.flow(f"M 925 {my} H 775", "w", 2.2)
s.text(850, c4y + 4, "包", L.WHITE, 13, "middle", "bold")

# ---------------- 箭头 ----------------
# 蓝：程序一侧
s.flow(f"M 590 {ty} V 198 H 340 V {c1y + c1h + 2}", "blue")              # 握完了 -> 建
s.flow(f"M 620 {c1y + c1h} V 190 H 745 V {ty - 2}", "blue")               # write -> 发送队列
s.flow(f"M 940 {ty} V 198 H 890 V {c1y + c1h + 2}", "blue")               # 接收队列 -> read
s.flow(f"M 1052 {c1y} V 88 H 150 V 206 H 235 V {ty - 2}", "blue")         # close -> 记录
# 橙：包一侧
s.flow(f"M 701 {ty + th} V 368 H 380 V {c3y - 2}", "orange")              # 发送队列 -> 包的容器
s.hl(415, 448, c3y + c3h / 2, color="orange")
s.vl(470, c3y + c3h, c4y - 2, color="orange")                              # 攒成大包 -> 线上
s.vl(730, c4y, c3y + c3h + 2, color="orange")                              # 线上 -> 软中断
s.hl(905, 938, c3y + c3h / 2, color="orange")
s.flow(f"M 960 {c3y} V 504 H 900 V {ty + th + 2}", "orange")              # 查表 -> 接收队列
s.flow(f"M 1155 {c3y} V 262 H 1137", "orange")                            # 查表 -> 待办队列
# 红虚线：定时器 -> 重发（在 x=900 处跳过橙线）
my2 = ly + lh / 2
s.flow(f"M 925 {my2} H 909 A 9 9 0 0 0 891 {my2} H 877", "red", dash="5,4")

# ---------------- 图例 ----------------
gy = 826
x = 34
for col, t in (("blue", "程序一侧"), ("orange", "包一侧"), ("purple", "队列、表、结构")):
    s.raw(f'<rect x="{x}" y="{gy - 10}" width="30" height="20" rx="5" fill="url(#g-{col})" stroke="{L.EDGE[col]}" stroke-width="1.2"/>')
    s.text(x + 40, gy + 5, t, L.GREY, 13)
    x += 40 + L.tw(t, 13) + 36
s.raw(f'<rect x="{x}" y="{gy - 10}" width="46" height="20" rx="10" fill="#5f1e1e" stroke="#e05050" stroke-width="1.8"/>')
s.text(x + 58, gy + 5, "这一篇改掉的那一个判断", L.GREY, 13)
s.save("05-overview.svg")
