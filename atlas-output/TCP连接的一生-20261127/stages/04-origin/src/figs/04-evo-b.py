#!/usr/bin/env python3
"""§6 包怎么找到连接记录：从 1992 到今天变了几次。写出 pics/04-evo-b.svg。
内容取自 src/parts/06-b.md 和 06-b.extra.md 的"图的规格"。用法：python3 figs/04-evo-b.py
"""
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "04-figlib.py")
L = importlib.util.module_from_spec(_sp)
_sp.loader.exec_module(L)
LIGHT, EDGE, GREY, DIM, WHITE, C = L.LIGHT, L.EDGE, L.GREY, L.DIM, L.WHITE, L.C

ROW_H = 204
s, ys = L.evo_canvas(
    "§6 包怎么找到连接记录：从 1992 到今天变了几次",
    "每一行是一个时期，同一样东西在每一行画在同一个位置。绿色标签是这一期新加的或改了的，灰掉的是没变的，红色虚线是删掉的",
    4, ROW_H,
    legend_extra=[("orange", "包、保护查表的锁"), ("purple", "表、缓存"), ("grey", "选格子的办法")])

# ---- 固定位置 (x, 相对行顶 dy, w, h) ----
PKT = (290, 14, 120, 166)
CACHE = (430, 14, 140, 76)
HASH = (430, 98, 140, 82)
EH = (590, 14, 300, 84)
LIS = (590, 112, 300, 68)
BIND = (900, 112, 270, 68)
LOCK = (900, 14, 270, 84)


def at(b, y):
    return b[0], y + b[1], b[2], b[3]


def box(b, y, color, title, lines, state=None, tag=None, extra=None, ty=22, gap=18):
    x, yy, w, h = at(b, y)

    def body(tf=WHITE, lf=None):
        s.text(x + 14, yy + ty, title, tf, 13.5, weight="bold")
        for k, ln in enumerate(lines):
            col, txt = ln if isinstance(ln, tuple) else (lf or LIGHT.get(color, GREY), ln)
            s.text(x + 14, yy + ty + (gap + 2 if extra is None else gap) * (k + 1) + (0 if extra is None else extra[1]), txt, col, 12)
    if state == "del":
        s.raw(f'<rect x="{x}" y="{yy}" width="{w}" height="{h}" rx="11" fill="{C["red"][0]}" fill-opacity="0.16" '
              f'stroke="{C["red"][1]}" stroke-width="1.8" stroke-dasharray="7,5"/>')
        body("#c4cedc", "#8892a0")
        s.tag(x + w - 8, yy, tag or "删", "del")
        return
    if state == "same":
        with s.dim():
            s.card(x, yy, w, h, color)
            body()
            if extra:
                extra[0](x, yy)
    else:
        s.card(x, yy, w, h, color)
        body()
        if extra:
            extra[0](x, yy)
        if state == "new" and not tag:
            tag = "新"
        if tag:
            s.tag(x + w - 8, yy, tag, "new")


def eh_slots(x, yy):
    ex = s.slots(x + 14, yy + 30, "pppppppppp", 13, 4)
    s.text(ex + 2, yy + 42, "…", GREY, 14)


rows = [
    dict(period="1992 到 1996", ver="0.98 到 2.0",
         left=["一张数组，只用本机端口选格子", "格子里一条链，挨个比", "1.3.0 起前面加一格缓存"]),
    dict(period="1997 到 1999", ver="2.1.28 到 2.3.4",
         left=["按四个数算格子", "已建立的连接和监听的记录分成两张表", "表扩到 512 格，再按内存定"]),
    dict(period="1999 到 2007", ver="2.3.15pre3 到 2.6.24-rc3",
         left=["每格一把读写锁", "一级缓存删掉", "选格子加开机随机数(2.6.22)"]),
    dict(period="2008 到 7.0", ver="2.6.29 到 7.0",
         left=["读的时候不加锁", "握手到一半的记录也进表", "监听表加本机地址", "表按内存大小，每 128 KB 一格"]),
]

for i, (y, r) in enumerate(zip(ys, rows)):
    L.evo_left(s, y, ROW_H, r["period"], r["ver"], r["left"])
    px, pyy, pw, ph = at(PKT, y)

    # --- 箭头 ---
    def arrows():
        s.hl(410, 428, y + 136, color="orange")                       # 包 -> 选格子
        if i == 0:
            s.hl(410, 428, y + 52, color="orange")
        s.flow(f"M 570 {y + 112} H 580 V {y + 56} H 588", color="purple")   # 选格子 -> 已建立表
        if i >= 1:
            s.hl(570, 588, y + 150, color="purple")                   # 选格子 -> 监听表
    if i >= 2:
        with s.dim():
            arrows()
    else:
        arrows()
    if i == 1:
        s.hl(410, 428, y + 52, color="orange")
    if i == 2:
        s.hl(410, 428, y + 52, color="red", dash="4,4")

    # --- 包到了 ---
    used_all = i >= 1
    pk = [(WHITE if used_all else GREY, "对方地址"), (WHITE if used_all else GREY, "对方端口"),
          (WHITE if used_all else GREY, "本机地址"), (WHITE, "本机端口")]
    x, yy, w, h = at(PKT, y)
    pkt_state = {0: None, 1: "chg", 2: "same", 3: "same"}[i]
    pkt_tag = "用 4 个" if i == 1 else None
    s.ecard(x, yy, w, h, "orange", "包到了", pk + [(LIGHT["orange"], "包里只有这四个"), (LIGHT["orange"], "数(白色=用到)")]
            if False else pk + [(LIGHT["orange"], "(白色的是查表"), (LIGHT["orange"], " 用到的数)")],
            state=pkt_state, tag=pkt_tag, size=14)

    # --- 缓存 ---
    if i == 0:
        box(CACHE, y, "purple", "上一次命中", ["只有一格", "先比它，对上免查"], state="new", tag="1.3.0", ty=32)
    elif i == 1:
        box(CACHE, y, "purple", "一级缓存", ["缓存项数 32"], state="new", tag="2.1.90pre1", ty=32)
    elif i == 2:
        box(CACHE, y, "purple", "一级缓存", ["缓存项数 32", "删它的理由没找到"], state="del", tag="删 2.3.15pre3", ty=32)

    # --- 选格子的办法 ---
    hash_rows = [
        ("grey", ["只用本机端口", "(0.98：取低 6 位)"], None, None),
        ("grey", ["四个数异或", "再取低位"], "new", "2.1.28"),
        ("grey", ["jhash 加开机随机数", "外人算不出落哪格"], "chg", "2.6.22"),
        ("grey", ["jhash 加开机随机数", "7.0 里仍如此"], "same", None),
    ]
    c, ln, st, tg = hash_rows[i]
    box(HASH, y, c, "选格子的办法", [(GREY, t) for t in ln], state=st, tag=tg, ty=32)

    # --- 已建立表 ---
    eh = [
        ("一张表(全部连接)", ["格子数 64；2.0 起 256", "格子里一条链，挨个比"], None, None),
        ("已建立表", ["格子数 128 → 512(一半给 TIME_WAIT)", "2.3.4：改成开机时按内存算"], "chg", "2.1.28"),
        ("已建立表", ["格子数开机时按内存定", "2.4.0：约每 8 MiB 内存一格"], "same", None),
        ("已建立表", ["格子数：每 128 KB 内存一格，上限 512K", "表里多了握手到一半的记录"], "chg", "4.4"),
    ][i]
    box(EH, y, "purple", eh[0], eh[1], state=eh[2], tag=eh[3], extra=(eh_slots, 20), ty=22, gap=18)

    # --- 监听表 / 绑定表 ---
    if i == 1:
        box(LIS, y, "purple", "监听表", ["格子数 16 → 32", "只按本机端口，不看地址"], state="new", tag="2.1.28")
        box(BIND, y, "purple", "绑定表(本机端口占用)", ["格子数 64"], state="new", tag="2.1.28")
    elif i == 2:
        box(LIS, y, "purple", "监听表", ["只按本机端口，不看地址"], state="same")
        box(BIND, y, "purple", "绑定表(本机端口占用)", ["格子数 64"], state="same")
    elif i == 3:
        box(LIS, y, "purple", "监听表", ["按端口加本机地址选格子，找不到再用", "端口加任意地址(5.19 去掉旧表)"], state="chg", tag="4.16")
        box(BIND, y, "purple", "绑定表(本机端口占用)", ["7.0 里仍要锁(自旋锁)"], state="same")

    # --- 保护办法 ---
    lock = [
        ("查表时的保护", ["函数体里没有锁", "当时的并发情形没查"], None, None),
        ("查表时的保护", ["查表不加锁，只在下半部调用", "增删表项：关掉下半部"], "chg", "2.1.28"),
        ("每格一把读写锁", ["读的人先加读锁，找到加引用", "2.6.24-rc3 起换成一小组锁"], "chg", "2.3.15pre3"),
        ("读的时候不加锁", ["拿到记录先加引用，再核对", "走到链尾核对标记，不对重查"], "chg", "2.6.29"),
    ][i]
    box(LOCK, y, "orange", lock[0], lock[1], state=lock[2], tag=lock[3])

L.evo_between(s, ys, 0, ROW_H, "80 端口上的连接挤一格")
L.evo_between(s, ys, 1, ROW_H, "多个 CPU 来了")
L.evo_between(s, ys, 2, ROW_H, "CPU 争读锁、监听表变链")
s.save("04-evo-b.svg")
