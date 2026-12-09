#!/usr/bin/env python3
"""pics/06-matrix.svg：§7 总表图，十二个零件 × 四份实现。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "06-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

W, H = 1200, 884
s = L.Fig(W, H, "十二个零件，四份实现", "暗的格子和 Linux 的 TCP 做法基本一样；亮的不同；虚线框是没有这样东西")

NAME_X, NAME_W = 90, 150
COL_X = [248, 432, 616, 800]
COL_W = 178
CON_X, CON_W = 984, 198
HEAD_Y, ROW_Y0, PITCH, CELL_H = 132, 168, 54, 48
GREYT = "#8a95a5"

D, B, X = "dark", "bright", "dash"
rows = [
    ("01", "两个对象", ("socket 加连接记录", D), ("只有记录一个", B), ("只有进程里的对象", B), ("close 后不留记录", B), ("换了：跟放法", "o")),
    ("02", "包找连接记录", ("四个数，哈希表", D), ("四个数，链表", B), ("连接 ID，表在程序里", B), ("连接 ID，四张表", B), ("换了：跟协议", "o")),
    ("03", "包的容器", ("底稿和包共用数据", D), ("同一个 pbuf", B), ("底稿是流的缓冲", B), ("底稿是帧，拷两次", B), ("换了", "o")),
    ("04", "三个入口", ("三处可同时发生", D), ("同一线程里轮流", B), ("程序的循环来调", B), ("三处可同时发生", D), ("换了：跟放法", "o")),
    ("05", "锁和待办队列", ("有", D), ("没有", X), ("没有", X), ("有", D), ("换了：跟放法", "o")),
    ("06", "握手时的排队", ("两个队列，加 cookie", D), ("没有队列", X), ("没有队列，用 Retry", B), ("一个队列，用 Retry", B), ("换了：跟放法", "o")),
    ("07", "重发的两条路", ("超时；3 个重复确认", D), ("超时；3 个重复确认", D), ("探测超时；包号差 3", D), ("探测超时；包号差 3", D), ("躲不掉", "b")),
    ("08", "拥塞窗口", ("起步 10 个包", D), ("起步 4 个满包", D), ("起步 10 个包", D), ("起步 10 个包", D), ("躲不掉", "b")),
    ("09", "两个缓冲区", ("有上限，写不下睡", D), ("编译常数，不睡", B), ("流和连接两级窗口", B), ("缓冲上限加两级窗口", D), ("对方报窗口躲不掉", "b")),
    ("10", "定时器", ("每条连接几个", D), ("全机一个滴答", B), ("库不设，程序来调", B), ("每条连接五个", D), ("要有定时器躲不掉", "b")),
    ("11", "小包合并和延迟确认", ("合并；等 40 到 200 毫秒", D), ("合并；最多等 250 毫秒", D), ("不合并，没有定时器", B), ("合并；最多等 25 毫秒", D), ("换了", "o")),
    ("12", "网卡一侧的合并和拆分", ("有", D), ("没有", X), ("库里没有", X), ("没有", X), ("只有 Linux 的 TCP 有", "g")),
]


def cell(x, y, w, h, text, kind):
    if kind == D:
        s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" fill="#151a22" stroke="#2b323e" stroke-width="1"/>')
        col = "#7f8a9b"
    elif kind == B:
        s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" fill="url(#g-orange)" stroke="{L.EDGE["orange"]}" stroke-width="1.6"/>')
        col = "#ffd2a6"
    else:
        s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" fill="#ffffff" fill-opacity="0.02" '
              f'stroke="#7a8595" stroke-width="1.4" stroke-dasharray="6,4"/>')
        col = GREYT
    lines = L.wrap(text, 12.5, w - 22)
    assert len(lines) <= 2, text
    y0 = y + h / 2 + (4.5 if len(lines) == 1 else -3)
    for i, ln in enumerate(lines):
        s.text(x + 12, y0 + i * 17, ln, col, 12.5, weight="bold" if kind == B else None)


# 图例
lx = 300
for kind, label, wd in ((D, "暗：和 Linux 的 TCP 基本一样", 230), (B, "亮：做法不同", 150), (X, "虚线：没有这样东西", 190)):
    cell(lx, 80, 22, 16, "", kind)
    s.text(lx + 32, 93, label, L.GREY, 12.5)
    lx += wd + 40

# 表头
heads = ["Linux 的 TCP", "lwIP（TCP）", "quiche（QUIC）", "lxin/quic（QUIC）"]
s.text(NAME_X + 4, HEAD_Y + 18, "零件", L.WHITE, 13.5, weight="bold")
for x, t in zip(COL_X, heads):
    s.text(x + COL_W / 2, HEAD_Y + 18, t, L.WHITE, 13.5, "middle", "bold")
s.text(CON_X + CON_W / 2, HEAD_Y + 18, "结论", L.WHITE, 13.5, "middle", "bold")
s.raw(f'<line x1="{NAME_X}" y1="{HEAD_Y + 28}" x2="{CON_X + CON_W}" y2="{HEAD_Y + 28}" stroke="#2b323e" stroke-width="1"/>')

PILL = {"o": "orange", "b": "blue", "g": "#8a95a5"}
for i, (no, name, *cs, concl) in enumerate(rows):
    y = ROW_Y0 + i * PITCH
    # 零件名
    s.badge(NAME_X + 12, y + CELL_H / 2, int(no), "purple", r=13)
    nl = {"小包合并和延迟确认": ["小包合并和", "延迟确认"], "网卡一侧的合并和拆分": ["网卡一侧的", "合并和拆分"]}.get(name) or L.wrap(name, 12.5, NAME_W - 38)
    assert len(nl) <= 2, name
    y0 = y + CELL_H / 2 + (4.5 if len(nl) == 1 else -3)
    for j, ln in enumerate(nl):
        s.text(NAME_X + 32, y0 + j * 17, ln, L.WHITE, 12.5)
    for x, (t, k) in zip(COL_X, cs):
        cell(x, y, COL_W, CELL_H, t, k)
    t, c = concl
    w = L.tw(t, 12.5) + 24
    assert w <= CON_W, t
    s.pill(CON_X, y + (CELL_H - 24) / 2, t, PILL[c], w=w, size=12.5)

# 括线：07 到 10 行
gy1 = ROW_Y0 + 6 * PITCH
gy2 = ROW_Y0 + 9 * PITCH + CELL_H
bx = 78
s.raw(f'<path d="M {bx - 5} {gy1} H {bx} V {gy2} H {bx - 5}" fill="none" stroke="{L.EDGE["blue"]}" stroke-width="1.8" stroke-linecap="round"/>')
cy = (gy1 + gy2) / 2
for dx, t, col, sz in ((-47, "管包在路上会怎样", L.LIGHT["blue"], 12.5), (-32, "C1·发包带上指纹", L.GREY, 11.5),
                       (-16, "到 C5·路上容量没人报", L.GREY, 11.5)):
    x = bx + dx
    s.raw(f'<text transform="translate({x},{cy}) rotate(-90)" fill="{col}" font-size="{sz}" text-anchor="middle" '
          f'xml:space="preserve">{t}</text>')

s.text(W / 2, 852, "亮的格子集中在“连接记录放在哪、谁来动它”的那几行；管重发和拥塞窗口的两行，四份实现都是暗的。",
       L.LIGHT["green"], 14, "middle", "bold")
s.save("06-matrix.svg")
