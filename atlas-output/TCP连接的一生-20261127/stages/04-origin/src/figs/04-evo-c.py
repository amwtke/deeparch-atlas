#!/usr/bin/env python3
"""§7 包的容器：从 1992 到今天变了几次。写出 pics/04-evo-c.svg。
内容取自 src/parts/07-c.md 和 07-c.extra.md 的"图的规格"。用法：python3 figs/04-evo-c.py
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
    "§7 包的容器：从 1992 到今天变了几次",
    "每一行是一个时期，右半边是这个时期容器和数据的样子，同一样东西画在同一个位置。绿色标签是这一期新加的或改了的，灰掉的是没变的",
    4, ROW_H,
    legend_extra=[("purple", "容器 sk_buff、共享信息"), ("orange", "数据"), ("grey", "空位和说明")])

# ---- 固定位置(相对本行顶部 y)：x, dy, w, h ----
CONT = (720, 36, 170, 76)       # 容器
DATA = (900, 36, 270, 76)       # 数据
BLK = (1030, 52, 136, 58)       # 数据末尾的小块：引用计数 / 共享信息
BOX_X, BOX_Y, BOX_W, BOX_G = 930, 138, 32, 8   # 页片段的页


def at(box, y):
    x, dy, w, h = box
    return x, y + dy, w, h


def bracket(x1, x2, y, text):
    s.flow(f"M {x1} {y + 120} V {y + 128} H {x2} V {y + 120}", color="d", sw=1.6, head=False)
    s.text((x1 + x2) / 2, y + 148, text, GREY, 12, "middle")


def pages(y, label=False):
    for i in range(6):
        bx = BOX_X + i * (BOX_W + BOX_G)
        s.raw(f'<rect x="{bx}" y="{y + BOX_Y}" width="{BOX_W}" height="26" rx="4" fill="#ffffff" fill-opacity="0.07" '
              f'stroke="{EDGE["purple"]}" stroke-width="1.2"/>')
        s.text(bx + BOX_W / 2, y + BOX_Y + 18, "页", GREY, 12, "middle")
        s.flow(f"M {1050 + 20 * i} {y + 112} L {bx + BOX_W / 2:g} {y + BOX_Y - 2}", color="purple", sw=1.5)
    if label:
        s.text(920, y + 148, "页缓存里的页", LIGHT["purple"], 12, "end")
        s.text(920, y + 166, "每个片段记：页、偏移、长度", GREY, 11.5, "end")


rows = [
    dict(period="1992 到 1995", ver="0.98 到 1.2.x",
         left=["容器和数据在同一块内存里", "容器在前，数据紧跟在后", "一次分配，数据前后没有空位"]),
    dict(period="1995 到 1999", ver="1.3.6 到 2.2.0",
         left=["数据前后各留一段空位", "驱动收包时前面多留 16 字节", "容器放在内存块末尾", "1998 起容器和数据分开分配"]),
    dict(period="2001 年 4 月中旬", ver="2.4.4-pre3",
         left=["数据可以由内存页拼成", "起因：把文件内容直接发到网络"]),
    dict(period="2004 到 2007 和 7.0", ver="2.6.8 到 2.6.22，7.0",
         left=["改动多数是把容器自己缩小", "2005 起发一个包一次分配两个容器"]),
]

for i, (y, r) in enumerate(zip(ys, rows)):
    L.evo_left(s, y, ROW_H, r["period"], r["ver"], r["left"])

    # ================= 右半边：容器、数据 =================
    x, yy, w, h = at(CONT, y)
    cl = [None, None, None, None]
    if i == 0:
        s.ecard(x, yy, w, h, "purple", "容器 sk_buff", [(LIGHT["purple"], "约 19 个成员(估算)")])
    elif i == 1:
        s.ecard(x, yy, w, h, "purple", "容器 sk_buff",
                [(LIGHT["purple"], "来自专用缓存(slab)"), (LIGHT["purple"], "私有空间 48 字节")], state="new", tag="2.1.91pre1")
    elif i == 2:
        s.ecard(x, yy, w, h, "purple", "容器 sk_buff",
                [(LIGHT["purple"], "来自专用缓存(slab)"), (LIGHT["purple"], "私有空间 48 字节")], state="same")
    else:
        s.ecard(x, yy, w, h, "purple", "容器 sk_buff",
                [(LIGHT["purple"], "64 位机 256 字节"), (LIGHT["purple"], "私有空间 48 字节")], state="chg", tag="2.6.22")

    x, yy, w, h = at(DATA, y)
    if i == 0:
        s.ecard(x, yy, w, h, "orange", "数据", [(LIGHT["orange"], "紧跟在容器后面")])
    elif i == 1:
        s.ecard(x, yy, w, h, "orange", "数据", [(LIGHT["orange"], "单独分配")])
    elif i == 2:
        s.ecard(x, yy, w, h, "orange", "数据", [(LIGHT["orange"], "可部分是页片段")])
    else:
        s.ecard(x, yy, w, h, "orange", "数据", [(LIGHT["orange"], "可部分是页片段")], state="same")

    # 数据末尾的小块
    x, yy, w, h = at(BLK, y)
    if i == 1:
        s.ecard(x, yy, w, h, "purple", "引用计数", [(LIGHT["purple"], "在数据末尾")], state="new", size=13)
    elif i == 2:
        s.ecard(x, yy, w, h, "purple", "共享信息", [(LIGHT["purple"], "最多 6 个片段")], state="new", tag="2.4.4-pre3", size=13)
    elif i == 3:
        s.ecard(x, yy, w, h, "purple", "共享信息", [(LIGHT["purple"], "最多 17 个片段")], state="chg", tag="6→17", size=13)

    # 括号 / 页片段 / 第二个容器
    if i == 0:
        bracket(720, 1170, y, "一次分配：容器加数据")
    elif i == 1:
        bracket(720, 890, y, "专用缓存分配")
        bracket(900, 1170, y, "数据另外分配")
    elif i == 2:
        pages(y, label=True)
    else:
        with s.dim():
            pages(y)
        s.ecard(720, y + 128, 170, 58, "purple", "第二个容器", [(LIGHT["purple"], "一次分配两个(2005)")], state="new", tag="2.6.14")
        s.flow(f"M 890 {y + 157} H 915 V {y + 114}", color="purple", sw=1.8)

    # ================= 左半边 =================
    if i == 0:
        s.ecard(290, y + 14, 410, 82, "grey", "估算大小(i386，按当时的结构算)",
                ["0.98：52 字节", "1.0：84 字节"])
        s.ecard(290, y + 104, 410, 80, "grey", "没有的东西",
                ["没有数据起点和数据终点这两个成员", "前面没有预留空位"])
    elif i == 1:
        s.text(296, y + 20, "1.3.6(1995)：一次分配，容器在末尾", LIGHT["orange"], 12)
        s.text(720, y + 20, "2.2.0(1999)：容器和数据分开", LIGHT["orange"], 12)
        s.ecard(296, y + 36, 96, 70, "grey", "前空位", [(GREY, "16 字节")], state="new", tag="新", size=13)
        s.ecard(392, y + 36, 140, 70, "orange", "数据", [(LIGHT["orange"], "放在中间")], state="same", size=13)
        s.ecard(532, y + 36, 72, 70, "grey", "后空位", [], state="new", tag="新", size=13)
        s.ecard(604, y + 36, 96, 70, "purple", "容器", [], state="new", tag="移到末尾", size=13)
        for ax, lx, ly, txt, anc in ((296, 292, 150, "缓冲区起点", "start"), (532, 532, 150, "数据终点", "middle"),
                                     (392, 392, 172, "数据起点", "middle"), (604, 604, 172, "缓冲区终点", "middle")):
            s.vl(ax, y + ly - 10, y + 110, color="blue", sw=1.8)
            s.text(lx, y + ly + 3, txt, LIGHT["blue"], 12, anc)
    elif i == 2:
        s.ecard(290, y + 14, 410, 82, "grey", "文件内容怎么发出去",
                ["改之前：先从页缓存拷进数据带", "改之后：网卡直接从页缓存的页取"])
        s.ecard(290, y + 104, 410, 80, "grey", "新的限制",
                ["用了页数据后，不能再往数据尾部追加(skb_put)", "对数据区的操作都受限制"])
    else:
        s.ecard(290, y + 14, 200, 82, "grey", "容器大小", ["64 位机 256 字节", "= 4 个 64 字节缓存行"], state="new", tag="2.6.22", size=13)
        s.ecard(500, y + 14, 200, 82, "grey", "私有空间", ["2004：48 → 40 字节", "2006：40 → 48 字节"], state="new", tag="2.6.8", size=13)
        s.ecard(290, y + 104, 410, 80, "grey", "7.0 里各个位置怎么记",
                ["数据起点、缓冲区起点：指针", "数据终点、缓冲区终点：偏移"], state="new", tag="2.6.22")

L.evo_between(s, ys, 0, ROW_H, "各层加头，不想重拷数据")
L.evo_between(s, ys, 1, ROW_H, "要把文件内容直接发出去")
L.evo_between(s, ys, 2, ROW_H, "包多了，容器自己占内存")
s.save("04-evo-c.svg")
