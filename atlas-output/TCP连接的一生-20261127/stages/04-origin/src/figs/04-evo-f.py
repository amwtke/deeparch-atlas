#!/usr/bin/env python3
"""§10 握手时排队的两个地方和 cookie：从 1983 到今天变了几次。写出 pics/04-evo-f.svg。
内容取自 src/parts/10-f.md 和 10-f.extra.md 的"图的规格"。用法：python3 figs/04-evo-f.py
"""
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "04-figlib.py")
L = importlib.util.module_from_spec(_sp)
_sp.loader.exec_module(L)
LIGHT, GREY, WHITE = L.LIGHT, L.GREY, L.WHITE
TXT = "#c4cedc"

ROW_H = 224
s, ys = L.evo_canvas(
    "§10 握手时排队的两个地方和 cookie：从 1983 到今天变了几次",
    "每一行是一个时期，同一样东西在每一行画在同一个位置。绿色标签是这一期新加或改了的，灰掉的是没变的",
    4, ROW_H,
    legend_extra=[("purple", "两处排队的格子(红叉是丢掉的)"), ("grey", "上限怎么比"), ("orange", "cookie：满了时不存记录")])

# ---- 固定位置(相对本行顶部 y)：x, dy, w, h ----
HALF = (290, 12, 300, 78)     # 握到一半的
DONE = (602, 12, 280, 78)     # 握完了等 accept 的
LIM = (290, 110, 592, 108)    # 上限怎么比
CKI = (894, 12, 276, 206)     # cookie


def draw(state, fn):
    if state == "same":
        with s.dim():
            fn()
    else:
        fn()


def qcard(box, y, state, tag, title, sub, slots, note=None):
    x, dy, w, h = box
    yy = y + dy

    def f():
        s.card(x, yy, w, h, "purple")
        s.text(x + 14, yy + 25, title, WHITE, 14, weight="bold")
        s.text(x + 14, yy + 44, sub, GREY, 12)
        ex = s.slots(x + 14, yy + 55, slots, 13, 4)
        if note:
            s.text(ex + 6, yy + 66, note, LIGHT["purple"], 11.5)
    draw(state, f)
    if tag:
        s.tag(x + w - 8, yy, tag, "new")


def lcard(y, state, tag, lines):
    x, dy, w, h = LIM
    yy = y + dy

    def f():
        s.card(x, yy, w, h, "grey")
        s.text(x + 14, yy + 23, "上限怎么比：哪个数和哪个数比，超了怎么办", WHITE, 13, weight="bold")
        ty = yy + 43
        for ln in lines:
            for part in L.wrap(ln, 12, w - 32):
                s.text(x + 14, ty, part, TXT, 12)
                ty += 15.5
        if ty - 15.5 > yy + h - 5:
            print(f"警告：上限卡片文字超出底 {ty - 15.5 - (yy + h - 5):.0f}px")
    draw(state, f)
    if tag:
        s.tag(x + w - 8, yy, tag, "new")


def cookie(y, state, tag, lines):
    x, dy, w, h = CKI
    yy = y + dy

    def f():
        s.card(x, yy, w, h, "orange")
        s.text(x + 14, yy + 25, "cookie", WHITE, 14, weight="bold")
        ty = yy + 46
        for ln in lines:
            for part in L.wrap(ln, 12, w - 28):
                s.text(x + 14, ty, part, LIGHT["orange"], 12)
                ty += 17
            ty += 5
        if ty - 22 > yy + h - 5:
            print(f"警告：cookie 卡片文字超出底 {ty - 22 - (yy + h - 5):.0f}px")
    draw(state, f)
    if tag:
        s.tag(x + w - 8, yy, tag, "new")


def bracket(y, label):
    x1, x2, by = 300, 872, y + 98
    half = (L.tw(label, 11.5) + 14) / 2
    mid = (x1 + x2) / 2
    s.flow(f"M {x1} {y + 92} V {by} H {mid - half}", color="purple", sw=1.6, head=False)
    s.flow(f"M {mid + half} {by} H {x2} V {y + 92}", color="purple", sw=1.6, head=False)
    s.text(mid, by + 4, label, LIGHT["purple"], 11.5, "middle")


rows = [
    dict(period="1983 到 1992-09", ver="4.2BSD；Linux 0.98",
         left=["BSD 有上限，两处合起来算", "Linux 0.98 没有上限"]),
    dict(period="1992-12 到 1997", ver="0.99 到 2.0.21；cookie 2.1.44",
         left=["第一次有上限，两处共用一个计数", "握到一半的满了，多一条 cookie 出路(1997)"]),
    dict(period="1997 到 2015", ver="2.1.53 到 4.3",
         left=["两处各有各的数", "握到一半的有了自己的哈希表(2.3.41)", "cookie 默认改成开(2.6.33)"]),
    dict(period="2015 到今天", ver="4.4 到 7.0",
         left=["握到一半的上限直接比 backlog", "握到一半的记录进全机连接表", "握完了的满了，第一个包就丢"]),
]

for i, (y, r) in enumerate(zip(ys, rows)):
    L.evo_left(s, y, ROW_H, r["period"], r["ver"], r["left"])

    # --- 握到一半的 ---
    sub = ["收到第一个包，等第三个包回来", "收到第一个包，等第三个包回来",
           "记录放在每个监听 socket 一张哈希表里", "记录放进全机连接表(和已建立的放一起)"][i]
    slots = ["ppp", "ppp", "pppppp", "pppx"][i]
    note = "实测 backlog=2：留 3 个" if i == 3 else None
    state = [None, "same", "chg", "chg"][i]
    tag = [None, None, "2.3.41", "4.4"][i]
    qcard(HALF, y, state, tag, "握到一半的", sub, slots, note)

    # --- 握完了等 accept 的 ---
    slots = ["ppppp", "pp", "ppp", "pppx"][i]
    note = "满了：第一个包就丢" if i == 3 else None
    qcard(DONE, y, [None, "same", "same", "chg"][i], [None, None, None, "4.10"][i],
          "握完了等 accept 的", "等程序来 accept", slots, note)

    # --- 括号：两处合起来算 ---
    if i == 0:
        bracket(y, "BSD：两处长度相加；backlog=5 时合计最多 8 个")
    elif i == 1:
        bracket(y, "两处合计，共用一个计数，不超过 backlog")

    # --- 上限怎么比 ---
    if i == 0:
        lcard(y, None, None, [
            "4.2BSD：两处长度相加，和 backlog×3/2 比，大于就放弃新连接",
            "backlog 取 listen 给的数和 SOMAXCONN(=5)中小的一个；取 5 时最多排 8 个",
            "Linux 0.98：不比，没有上限，listen 给的数没用到；只有分不到内存才丢包"])
    elif i == 1:
        lcard(y, "chg", "0.99", [
            "两处合计(握到一半 + 握完了)和 backlog 比，大于等于就丢，丢了不回包",
            "计数在回第二个包时加 1，程序 accept 取走时减 1",
            "backlog 是 listen 给的数被截断后的：1.1.70 起截到 5，1.3.2 起截到 128",
            "1.3.63 起注释写明不要 BSD 的 3/2 倍(2.0.21 里仍是一个计数)"])
    elif i == 2:
        lcard(y, "chg", "2.1.53", [
            "握到一半的：和 tcp_max_syn_backlog 比，上限取 2 的幂，最小 64(2.3.41 起)",
            "满了又没开 cookie：丢这个新的第一个包(2.1.93 起)",
            "该项默认：1024(2.1.53) → 128(2.1.112) → 256(2.3.41，开机按内存调成 128 或 1024)",
            "握完了的：和 listen 给的 backlog 比(2.2.0 起)"])
    else:
        lcard(y, "chg", "4.4", [
            "握到一半的：和 listen 给的 backlog 直接比，不再取 2 的幂(4.4 起)",
            "6.13 起比较改成“大于”：最多 backlog+1 个。实测 backlog=2 时留了 3 个",
            "握完了的：也是 backlog+1(2.2.0 起就是)；满了，第一个包就丢，不回第二个包(4.10 起)"])

    # --- cookie ---
    if i == 1:
        cookie(y, "new", "2.1.44", [
            "握到一半的满了时：不存记录，把要记的算成第二个包的序号，对方第三个包带回来，当场核对再建连接",
            "1997-02 Schenk：给 2.0.29 的补丁(外部)",
            "1997-07 Kleen：自己的文件进主线 2.1.44"])
    elif i >= 2:
        cookie(y, "chg" if i == 2 else "same", "2.6.26" if i == 2 else None, [
            "握到一半的满了才发(同前)",
            "默认关；2.6.33 起默认开",
            "2.6.26 起借时间戳带回 SACK 和窗口扩大(客户端带了时间戳才行)",
            "3.13 起 cookie 里能表示的 MSS 表从 8 个减到 4 个"])

L.evo_between(s, ys, 0, ROW_H, "防 SYN 把内存吃光")
L.evo_between(s, ys, 1, ROW_H, "1996：Panix 被灌满")
L.evo_between(s, ys, 2, ROW_H, "多个 CPU 同时收包")
s.save("04-evo-f.svg")
