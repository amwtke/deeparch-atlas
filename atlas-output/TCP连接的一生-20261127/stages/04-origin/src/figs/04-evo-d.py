#!/usr/bin/env python3
"""§8 包从网卡到协议处理的入口：从 1992 到今天变了几次。写出 pics/04-evo-d.svg。
内容取自 src/parts/08-d.md 和 08-d.extra.md 的"图的规格"。用法：python3 figs/04-evo-d.py
"""
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "04-figlib.py")
L = importlib.util.module_from_spec(_sp)
_sp.loader.exec_module(L)
LIGHT, GREY, DIM, WHITE = L.LIGHT, L.GREY, L.DIM, L.WHITE

ROW_H = 204
s, ys = L.evo_canvas(
    "§8 包从网卡到协议处理的入口：从 1992 到今天变了几次",
    "每一行是一个时期，同一样东西画在同一个位置。绿色标签是这一期新加的或改了的，灰掉的是没变的，红色虚线是删掉的",
    4, ROW_H,
    legend_extra=[("red", "硬件中断里做的事"), ("orange", "下半部、软中断里做的事"),
                  ("purple", "队列"), ("grey", "网卡")])

# ---- 固定位置(相对本行顶部 y) ----
NIC = (290, 18, 90, 112)
HRD = (410, 18, 250, 112)
QUE = (690, 18, 230, 112)
PRO = (950, 18, 220, 98)
KSD = (950, 128, 220, 62)
AY = 74                       # 箭头的高度
STRIP_X = 410                 # 下方说明条


def at(b, y):
    return b[0], y + b[1], b[2], b[3]


rows = [
    dict(period="1992 到 1994", ver="0.98",
         left=["中断函数里一路处理完", "没有下半部", "队列每块网卡一个"]),
    dict(period="1994 到 1999", ver="1.0 到 2.2",
         left=["中断里只排队", "稍后由全机唯一的下半部处理", "队列上限 100 → 300 个包"]),
    dict(period="2000 到 2001", ver="2.3.43 到 2.4.7-pre5",
         left=["每个 CPU 一份队列", "下半部改叫软中断", "加内核线程兜底"]),
    dict(period="2002 到今天", ver="2.5.7(2.4.20 已带)到 7.0",
         left=["网卡先中断一次再关掉", "之后由软中断去取包", "这套办法叫 NAPI"]),
]

for i, (y, r) in enumerate(zip(ys, rows)):
    L.evo_left(s, y, ROW_H, r["period"], r["ver"], r["left"])
    R, O, P = LIGHT["red"], LIGHT["orange"], LIGHT["purple"]

    # --- 网卡 ---
    x, yy, w, h = at(NIC, y)
    if i == 3:
        s.ecard(x, yy, w, h, "grey", "网卡", [("#c4cedc", "包留在自己的"), ("#c4cedc", "收包环里")], state="chg", tag="2.5.7", size=13)
    else:
        s.ecard(x, yy, w, h, "grey", "网卡", [], state=None if i == 0 else "same", size=13)

    # --- 硬件中断里做的事 ---
    x, yy, w, h = at(HRD, y)
    if i == 0:
        s.ecard(x, yy, w, h, "red", "硬件中断里全做完",
                [(R, "收包，放进这块网卡的"), (R, "队列，再取出一个，"), (R, "直接调协议处理函数")], size=14)
    elif i == 1:
        s.ecard(x, yy, w, h, "red", "硬件中断里只排队",
                [(R, "放进全机唯一的队列"), (R, "标记下半部有事做")], state="chg", tag="1.0", size=14)
    elif i == 2:
        s.ecard(x, yy, w, h, "red", "硬件中断里只排队",
                [(R, "放进当前 CPU 的队列"), (R, "触发收包软中断")], state="same", size=14)
    else:
        s.ecard(x, yy, w, h, "red", "硬件中断里只做两件事",
                [(R, "关掉这个队列的接收中断"), (R, "把轮询挂到当前 CPU"), (R, "的待轮询表上")], state="chg", size=14)
        s.tag(x + 60, yy, "2.5.7", "new")

    # --- 队列 ---
    x, yy, w, h = at(QUE, y)
    if i == 0:
        s.text(x + 10, y + 112, "没有下半部", GREY, 12)
        s.text(x + 10, y + 131, "队列每块网卡一个", GREY, 12)
    elif i == 1:
        s.card(x, yy, w, h, "purple", "全机唯一的队列", [], size=14)
        s.slots(x + 16, yy + 40, "pppppppp", 13, 4)
        s.text(x + 16, yy + 80, "上限 300 个包", P, 12)
        s.text(x + 16, yy + 99, "(1.1.73 起，之前是 100)", GREY, 12)
        s.tag(x + w - 8, yy, "1.0", "new")
    elif i == 2:
        s.card(x, yy, w, h, "purple", "每个 CPU 一份队列", [], size=14)
        s.text(x + 16, yy + 63, "CPU0", GREY, 12)
        s.slots(x + 62, yy + 51, "pppppp", 13, 4)
        s.text(x + 16, yy + 92, "CPU1", GREY, 12)
        s.slots(x + 62, yy + 80, "ppppp", 13, 4)
        s.tag(x + w - 8, yy, "2.3.43", "new")
    else:
        s.ecard(x, yy, w, h, "purple", "老驱动走的队列", [(P, "每个 CPU 一份"), (P, "上限 1000 个包")], state="same", size=14)

    # --- 协议处理 / 下半部 / 软中断 ---
    x, yy, w, h = at(PRO, y)
    if i == 0:
        s.ecard(x, yy, w, h, "red", "协议处理", [(R, "调协议的处理函数"), (R, "在这个中断里做完")], size=14)
    elif i == 1:
        s.ecard(x, yy, w, h, "orange", "下半部",
                [(O, "全机同一时刻只有一个"), (O, "中断返回时跑")], state="new", tag="1.0", size=14)
    elif i == 2:
        s.ecard(x, yy, w, h, "orange", "软中断 NET_RX",
                [(O, "每个 CPU 一个"), (O, "一次最多处理 300 个包"), (O, "或跑满 1 个时钟滴答")], state="new", tag="2.3.43", size=14)
    else:
        s.ecard(x, yy, w, h, "orange", "软中断 NET_RX",
                [(O, "反复去网卡里取包"), (O, "每块网卡一轮最多取"), (O, "64 个包(权重)")], state="chg", tag="2.5.7", size=14)

    # --- ksoftirqd ---
    x, yy, w, h = at(KSD, y)
    if i == 2:
        s.ecard(x, yy, w, h, "orange", "ksoftirqd 线程", [(O, "没跑完或被漏掉的交给它")], state="new", tag="2.4.7-pre5", size=14)
        s.flow(f"M 1060 {y + 117} V {y + 126}", color="orange", dash="4,3")
    elif i == 3:
        s.ecard(x, yy, w, h, "orange", "ksoftirqd 线程", [(O, "用完重来次数交给它")], state="same", size=14)
        with s.dim():
            s.flow(f"M 1060 {y + 117} V {y + 126}", color="orange", dash="4,3")

    # --- 箭头 ---
    ay = y + AY
    if i == 0:
        s.hl(384, 408, ay, color="red")
        s.flow(f"M 660 {ay} H 948", color="red", label="直接调用，不排队等",
               lx=804, ly=ay - 8, lcolor=R)
    elif i == 1:
        s.hl(384, 408, ay, color="red")
        s.hl(662, 688, ay, color="purple")
        s.hl(922, 948, ay, color="orange")
    elif i == 2:
        with s.dim():
            s.hl(384, 408, ay, color="red")
            s.hl(662, 688, ay, color="purple")
            s.hl(922, 948, ay, color="orange")
    else:
        s.hl(384, 408, ay, color="red")
        s.flow(f"M 600 {y + 18} V {y + 7} H 1060 V {y + 17}", color="orange",
               label="挂轮询，由软中断来取", lx=830, ly=y + 4, lcolor=O)
        with s.dim():
            s.flow(f"M 662 {ay} H 688", color="purple", dash="4,3")
            s.flow(f"M 922 {ay} H 948", color="orange", dash="4,3")

    # --- 下方说明条 ---
    sx, sy = STRIP_X, y + 156
    if i == 0:
        s.text(sx, sy + 9, "驱动里的注释：这段可能要占用很久，所以应该把中断重新打开", GREY, 12)
    elif i == 1:
        s.text(sx, sy + 3, "1.0 叫 INET_BH，2.0 起叫 NET_BH，在系统调用或中断返回时跑", GREY, 12)
        s.text(sx, sy + 22, "2.2：一轮处理超过 1 个时钟滴答就停，让别的下半部也有机会跑", O, 12)
    elif i == 2:
        s.text(sx, sy + 3, "2001-05 实测：软中断从触发到真正执行，最长隔了 140 毫秒", R, 12)
        s.text(sx, sy + 22, "起因：x86 上有两种情况软中断被漏掉，所以加了线程", GREY, 12)
    else:
        s.text(sx, sy + 3, "软中断一次最多处理 300 个包或跑满 2 个时钟滴答", O, 12)
        s.text(sx, sy + 22, "整个软中断最多重来 10 次或 2 毫秒，用完交给 ksoftirqd", O, 12)

L.evo_between(s, ys, 0, ROW_H, "改动原因没查到")
L.evo_between(s, ys, 1, ROW_H, "1999：四 CPU 测试输给 NT")
L.evo_between(s, ys, 2, ROW_H, "约每秒 6 万包就崩溃")
s.save("04-evo-d.svg")
