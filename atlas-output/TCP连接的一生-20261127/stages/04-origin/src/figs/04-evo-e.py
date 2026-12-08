#!/usr/bin/env python3
"""§9 一把锁和待办队列：从 1992 到今天变了几次。写出 pics/04-evo-e.svg。
内容取自 src/parts/09-e.md 和 09-e.extra.md 的"图的规格"。用法：python3 figs/04-evo-e.py
"""
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "04-figlib.py")
L = importlib.util.module_from_spec(_sp)
_sp.loader.exec_module(L)
LIGHT, EDGE, GREY, DIM, WHITE = L.LIGHT, L.EDGE, L.GREY, L.DIM, L.WHITE

ROW_H = 204
s, ys = L.evo_canvas(
    "§9 一把锁和待办队列：从 1992 到今天变了几次",
    "每一行是一个时期，同一样东西在每一行画在同一个位置。绿色标签是这一期新加的或改了的，灰掉的是没变的，红色虚线是删掉的",
    4, ROW_H,
    legend_extra=[("orange", "包一侧（中断、下半部、软中断）"), ("blue", "程序一侧、占用标记"), ("purple", "队列"),
                  ("red", "定时器、关中断"), ("green", "放手时补做")])

# ---- 每样东西的固定位置(相对本行顶部 y) ----
PKT = (290, 12, 140, 62)        # 包到了
PRE = (290, 104, 140, 80)       # prequeue
REC = (490, 12, 340, 114)       # 连接记录
SUBA = (502, 50, 148, 60)       # 记录里：占用标记
SUBB = (662, 50, 156, 60)       # 记录里：小锁 / 关中断
QUE = (490, 132, 340, 52)       # 待办队列
TMR = (840, 64, 112, 60)        # 定时器
PRG = (960, 6, 210, 38)        # 程序
REL = (960, 62, 210, 122)       # 放手时做的事


def at(box, y):
    x, dy, w, h = box
    return x, y + dy, w, h


rows = [
    dict(period="1992 到 1994", ver="0.98 到 1.0",
         left=["一个 CPU，靠关中断保护", "占着时到的包挂进待办", "待办无上限，来多少挂多少"]),
    dict(period="1996 到 1999", ver="1.3.65 到 2.3.4pre1",
         left=["多个 CPU，关中断管不住", "换成自旋锁加占用标记", "程序占着时，别的程序可以睡着等"]),
    dict(period="2000 到 2009", ver="2.3.41pre2 起",
         left=["多了 prequeue 一路", "处理待办时先放开自旋锁", "定时器遇占着，50 毫秒后再试"]),
    dict(period="2010 到今天", ver="2.6.34 到 7.0",
         left=["待办无上限 → 2.6.34 起有上限", "50 毫秒后再试 → 3.6 起放手时补做",
               "推迟标志 4 个(3.6) → 5 个(6.7)", "6.7：每秒确认 240,000 → 40,000", "5.0：挂进待办时和队尾合并"]),
]

for i, (y, r) in enumerate(zip(ys, rows)):
    L.evo_left(s, y, ROW_H, r["period"], r["ver"], r["left"])

    # --- 包到了 ---
    x, yy, w, h = at(PKT, y)
    s.card(x, yy, w, h, "orange", "包到了", [(LIGHT["orange"], ["(中断 / 下半部里)", "(下半部里)", "(软中断里)", "(软中断里)"][i])], align="middle")

    # --- 连接记录 ---
    x, yy, w, h = at(REC, y)
    s.raw(f'<rect x="{x}" y="{yy}" width="{w}" height="{h}" rx="12" fill="#ffffff" fill-opacity="0.05" '
          f'stroke="#c4cedc" stroke-opacity="0.6" stroke-width="1.5" filter="url(#sh)"/>')
    s.text(x + 14, yy + 24, "连接记录 sock", WHITE, 14, weight="bold")
    # 占用标记
    a_title, a_line, a_tag, a_state = [
        ("占用标记", "inuse(1 位)", None, None),
        ("占用标记", "计数（users）", "1.3.65", "chg"),
        ("占用标记", "程序占着的标记", None, "same"),
        ("占用标记", "程序占着的标记", None, "same"),
    ][i]
    x, yy, w, h = at(SUBA, y)
    s.ecard(x, yy, w, h, "blue", a_title, [(LIGHT["blue"], a_line)], state=a_state, tag=a_tag, size=13)
    # 小锁 / 关中断
    x, yy, w, h = at(SUBB, y)
    if i == 0:
        s.ecard(x, yy, w, h, "red", "关中断", [(LIGHT["red"], "cli() / sti()")], size=13)
    elif i == 1:
        s.ecard(x, yy, w, h, "orange", "自旋锁 slock", [(LIGHT["orange"], "程序可睡着等(wq)")], state="new", tag="2.3.4pre1", size=13)
    else:
        s.ecard(x, yy, w, h, "orange", "自旋锁 slock", [(LIGHT["orange"], "程序可睡着等(wq)")], state="same", size=13)

    # --- 待办队列 ---
    x, yy, w, h = at(QUE, y)
    if i < 3:
        with s.dim(1.0 if i == 0 else 0.45):
            s.card(x, yy, w, h, "purple")
            s.text(x + 14, yy + 23, "待办队列", WHITE, 14, weight="bold")
            ex = s.slots(x + 112, yy + 10, "pppppppp", 13, 4)
            s.text(ex + 2, yy + 24, "…", GREY, 14)
            s.text(x + 14, yy + 44, "无上限，来多少挂多少", GREY, 12)
    else:
        s.card(x, yy, w, h, "purple")
        s.text(x + 14, yy + 23, "待办队列", WHITE, 14, weight="bold")
        s.slots(x + 112, yy + 10, "pppppp", 13, 4)
        ex = s.slots(x + 112 + 6 * 17, yy + 10, "xx", 13, 4)
        s.text(ex + 4, yy + 23, "超过就丢", LIGHT["red"], 12)
        s.text(x + 14, yy + 44, "上限 = 2×接收缓冲区 + 发送缓冲区的一半 + 64 KB", LIGHT["purple"], 12)
        s.tag(x + w - 8, yy, "2.6.34", "new")

    # --- 定时器 ---
    x, yy, w, h = at(TMR, y)
    if i == 2:
        s.ecard(x, yy, w, h, "red", "定时器", [(LIGHT["red"], "50 毫秒后再试")], state="new", tag="2.4.0", size=13)
    elif i == 3:
        s.ecard(x, yy, w, h, "red", "定时器", [(LIGHT["red"], "遇占着只记标志")], state="chg", tag="3.6", size=13)

    # --- prequeue ---
    x, yy, w, h = at(PRE, y)
    if i == 2:
        s.ecard(x, yy, w, h, "orange", "prequeue", [(LIGHT["orange"], "有任务睡在 read"), (LIGHT["orange"], "里时才收")],
                state="new", tag="2.3.41pre2", size=13)
        s.vl(330, y + 76, y + 102, color="orange")
        s.flow(f"M 330 {y + 185} V {y + 191} H 1090 V {y + 187}", color="orange", sw=1.8, dash="6,4")
        s.text(450, y + 202, "留给睡在 read 里的程序自己处理", LIGHT["orange"], 11.5)
    elif i == 3:
        s.ecard(x, yy, w, h, "orange", "prequeue", [("#8892a0", "服务器改用 epoll"), ("#8892a0", "用不上了")], state="del", tag="删 4.14", size=13)
        with s.dim(0.55):
            s.vl(330, y + 76, y + 102, color="red", dash="4,4")

    # --- 包到了 → 记录 / 待办 ---
    s.hl(430, 488, y + 34, color="orange", label="没占着", lx=459, ly=y + 27, lcolor=LIGHT["green"], lsize=11.5)
    s.flow(f"M 430 {y + 58} H 458 V {y + 156} H 488", color="purple", label="占着", lx=463, ly=y + 120, lcolor=LIGHT["red"], anchor="start")
    # --- 程序 ---
    x, yy, w, h = at(PRG, y)
    s.card(x, yy, w, h, "blue", "程序(read / write)", [], size=14, align="middle")
    s.hl(958, 832, y + 25, color="blue", label="进来时占用", lx=895, ly=y + 18, lcolor=LIGHT["blue"])
    # --- 放手时做的事 ---
    x, yy, w, h = at(REL, y)
    rel_title = "放手时做的事"
    if i == 0:
        s.ecard(x, yy, w, h, "green", rel_title, [(LIGHT["green"], "关中断，逐个处理"), (LIGHT["green"], "待办里的包，清标记")])
    elif i == 1:
        s.ecard(x, yy, w, h, "green", rel_title, [(LIGHT["green"], "逐个处理待办里的包"), (LIGHT["green"], "清占用标记")], state="same")
    elif i == 2:
        s.ecard(x, yy, w, h, "green", rel_title, [(LIGHT["green"], "先整个取走待办，"), (LIGHT["green"], "放开自旋锁再逐个处理")], state="chg", tag="2.3.41pre2")
    else:
        s.ecard(x, yy, w, h, "green", rel_title, [(LIGHT["green"], "逐个处理待办里的包"), (LIGHT["green"], "再补做推迟的事：")], state="chg", tag="3.6")
        s.slots(x + 16, yy + 84, "aaaaa", 14, 5)
        s.text(x + 16, yy + 116, "4 个(3.6) → 5 个(6.7)", LIGHT["orange"], 12)
    s.hl(832, 958, y + 156, color="green", label="放手时", lx=895, ly=y + 149, lcolor=LIGHT["green"])

L.evo_between(s, ys, 0, ROW_H, "多个 CPU 来了")
L.evo_between(s, ys, 1, ROW_H, "想把处理算在读数据的进程头上")
L.evo_between(s, ys, 2, ROW_H, "2010：回环 UDP 灌满内存")
s.save("04-evo-e.svg")
