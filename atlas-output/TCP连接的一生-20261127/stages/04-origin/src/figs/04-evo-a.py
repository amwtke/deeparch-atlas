#!/usr/bin/env python3
"""§5 socket 接口和两个对象：从 1983 到今天变了几次。写出 pics/04-evo-a.svg。
内容取自 src/parts/05-a.md(正文)和 05-a.extra.md 的"图的规格"；两者不一致处以正文为准。
用法：python3 figs/04-evo-a.py
"""
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "04-figlib.py")
L = importlib.util.module_from_spec(_sp)
_sp.loader.exec_module(L)
LIGHT, EDGE, GREY, DIM, WHITE, C = L.LIGHT, L.EDGE, L.GREY, L.DIM, L.WHITE, L.C

ROW_H = 230
s, ys = L.evo_canvas(
    "§5 socket 接口和两个对象：从 1983 到今天变了几次",
    "每一行是一个时期，同一样东西在每一行画在同一个位置。绿色标签是这一期新加的或改了的，灰掉的是没变的，红色虚线是删掉的",
    4, ROW_H,
    legend_extra=[("blue", "file、socket"), ("purple", "sock，以及 inpcb、tcpcb 这类协议自己的部分"),
                  ("orange", "inode"), ("grey", "函数、存放位置")])

# ---- 固定位置(x, 相对行顶的 y, 宽, 高) ----
FD = (300, 66, 44, 76)
FILE = (366, 66, 50, 76)
FRAME = (518, 44, 162, 108)       # inode 框(行 2、3)
FRAME4 = (518, 44, 220, 108)      # socket_alloc 框(行 4)
SOCK = (536, 66, 126, 76)
INODE4 = (676, 66, 52, 76)
SK = (770, 66, 130, 76)           # sock / inpcb
TC = (960, 66, 130, 76)           # tcpcb / 联合体
BAR = (300, 176, 296, 38)         # socket 的存放
AY = 104                          # 主箭头的 y(相对行顶)


def at(b, y):
    x, dy, w, h = b
    return x, y + dy, w, h


def minitag(xr, yb, text, size=11.5):
    w = L.tw(text, size) + 12
    s.raw(f'<rect x="{xr - w:.1f}" y="{yb - 13}" width="{w:.1f}" height="18" rx="9" fill="{C["green"][0]}" '
          f'stroke="{C["green"][1]}" stroke-width="1.2"/>')
    s.text(xr - w / 2, yb, text, C["green"][2], size, "middle", "bold")


rows = [
    dict(period="1983 年", ver="4.2BSD(还不是 Linux)",
         left=["从 fd 走到 TCP 的记录要四步：file、socket、inpcb、tcpcb", "inpcb 存地址和端口，tcpcb 存 TCP 的状态"]),
    dict(period="1992 到 1995", ver="0.96a 到 1.1.81",
         left=["0.96a：只有 socket 一个对象", "0.98：多了 sock，BSD 的 inpcb 和 tcpcb 并进里面", "0.99.13k：sock 能指回 socket",
               "socket 的存放：数组、链表、inode 里"]),
    dict(period="1996 到 2001", ver="2.1.8 到 2.4.0",
         left=["fd、sock 的接线各收进一个函数", "socket 的 inode 挂到 sockfs", "sock 里背着各协议的联合体"]),
    dict(period="2002 到 2026", ver="2.5.4 到 7.0",
         left=["socket 和 inode 并排放", "sock 一层套一层", "每层第一成员是上一层",
               "7.0：file 的 private_data 直接指着 socket"]),
]

for i, (y, r) in enumerate(zip(ys, rows)):
    L.evo_left(s, y, ROW_H, r["period"], r["ver"], r["left"])

    # ---------- fd、file ----------
    st = None if i == 0 else "same"
    x, yy, w, h = at(FD, y)
    s.ecard(x, yy, w, h, "blue", "fd", [], state=st, align="middle")
    x, yy, w, h = at(FILE, y)
    s.ecard(x, yy, w, h, "blue", "file", [], state=st, align="middle")
    # fd -> file
    with s.dim(1.0 if i == 0 else 0.45):
        s.hl(346, 364, y + AY, color="w")

    # ---------- inode 框 / socket_alloc 框 ----------
    if i in (1, 2):
        fx, fy, fw, fh = at(FRAME, y)
        ctx = s.dim(0.45) if i == 2 else None
        if ctx:
            ctx.__enter__()
        s.raw(f'<rect x="{fx}" y="{fy}" width="{fw}" height="{fh}" rx="12" fill="{C["orange"][0]}" fill-opacity="0.35" '
              f'stroke="{EDGE["orange"]}" stroke-width="1.5"/>')
        s.text(fx + 12, fy + 17, "inode", LIGHT["orange"], 12.5, weight="bold")
        if ctx:
            ctx.__exit__(None, None, None)
        if i == 1:
            s.tag(fx + fw - 8, fy, "1.1.81", "new")
    if i == 3:
        fx, fy, fw, fh = at(FRAME4, y)
        s.raw(f'<rect x="{fx}" y="{fy}" width="{fw}" height="{fh}" rx="12" fill="{C["orange"][0]}" fill-opacity="0.35" '
              f'stroke="{EDGE["orange"]}" stroke-width="1.5"/>')
        s.text(fx + 12, fy + 17, "socket_alloc", LIGHT["orange"], 12.5, weight="bold")
        s.tag(fx + fw - 8, fy, "2002-02", "new")
        x, yy, w, h = at(INODE4, y)
        s.ecard(x, yy, w, h, "orange", "inode", [], state="same", align="middle")

    # ---------- socket ----------
    x, yy, w, h = at(SOCK, y)
    sl = {0: ["管接口"], 1: ["管接口", "(socket_i)"], 2: ["管接口", "(socket_i)"], 3: ["管接口"]}[i]
    s.ecard(x, yy, w, h, "blue", "socket", [(LIGHT["blue"], t) for t in sl], state=None if i == 0 else "same")

    # ---------- file -> socket / inode ----------
    if i == 0:
        s.hl(418, 534, y + AY, color="blue", label="f_data", lx=476, ly=y + 120, lcolor=LIGHT["blue"])
    elif i in (1, 2):
        with s.dim(1.0 if i == 1 else 0.45):
            s.hl(418, 516, y + AY, color="blue")
    else:
        s.hl(418, 534, y + AY, color="blue", label="private_data", lx=470, ly=y + 120, lcolor=LIGHT["blue"])

    # ---------- sock / inpcb ----------
    x, yy, w, h = at(SK, y)
    if i == 0:
        s.ecard(x, yy, w, h, "purple", "inpcb", [(LIGHT["purple"], "地址和端口")])
    elif i == 1:
        s.ecard(x, yy, w, h, "purple", "sock", [(LIGHT["purple"], "管协议")], state="new", tag="0.98")
    elif i == 2:
        s.ecard(x, yy, w, h, "purple", "sock", [(LIGHT["purple"], "管协议")], state="same")

    # ---------- socket -> sock ----------
    if i < 3:
        lab = ["so_pcb", "data", "sk"][i]
        with s.dim(0.45 if i == 2 else 1.0):
            s.hl(664, 768, y + AY, color="blue" if i == 0 else "purple", label=lab, lx=725, ly=y + 120,
                 lcolor=LIGHT["blue"] if i == 0 else LIGHT["purple"])
    else:
        s.flow(f"M 611 {y + 142} V {y + 164} H 750 V {y + AY} H 768", color="purple", sw=2.2)
        s.text(620, y + 181, "sk → sock 这一层", LIGHT["purple"], 11.5)

    # ---------- 指回 socket 的箭头(行 1 到 3) ----------
    if i < 3:
        dimmed = (i == 2)
        with s.dim(0.45 if dimmed else 1.0):
            col = "purple"
            s.flow(f"M 835 {y + 142} V {y + 160} H 611 V {y + 144}", color=col, sw=2.0)
            lab = ["inp_socket", "指回 socket /* identd */", "指回 socket"][i]
            s.text(620, y + 181, lab, LIGHT[col] if not dimmed else GREY, 11.5)
        if i == 1:
            s.tag(770, y + 160, "0.99.13k", "new")

    # ---------- tcpcb / 联合体 ----------
    x, yy, w, h = at(TC, y)
    if i == 0:
        s.ecard(x, yy, w, h, "purple", "tcpcb", [(LIGHT["purple"], "TCP 的状态")])
        s.hl(902, 958, y + AY, color="purple", label="inp_ppcb", lx=930, ly=y + 120, lcolor=LIGHT["purple"])
    elif i == 1:
        s.note(960, y + 96, L.wrap("BSD 的 inpcb、tcpcb：Linux 里是 sock 一个对象", 12, 205), GREY, 12, 17)
    elif i == 2:
        un = [("链路层专属", "netrom、ax_25", "草图 2.1.8"), ("网络层专属", "ipv4、ipv6、ipx", None),
              ("传输层专属", "tcp、udp、spx", None)]
        for k, (t1, t2, tg) in enumerate(un):
            uy = y + 34 + k * 44
            s.card(960, uy, 210, 38, "purple", shadow=False)
            s.text(972, uy + 24, t1, WHITE, 12.5, weight="bold")
            s.text(1160, uy + 24, t2, LIGHT["purple"], 11.5, "end")
            if tg:
                s.tag(1162, uy, tg, "new")
        s.hl(902, 958, y + 108, color="purple", sw=1.8)
        s.note(960, y + 184, ["三个联合体是 2.1.8 的设计草图；", "2.4.0 里传输层这个仍在"], GREY, 11.5, 15)

    # ---------- 行 3：两个函数 ----------
    if i == 2:
        x, yy, w, h = 300, y + 10, 190, 38
        s.ecard(x, yy, w, h, "grey", "sock_map_fd", [], state="new", tag="2.3.15pre3", size=13)
        s.flow(f"M 355 {y + 48} V {y + AY - 3}", color="green", sw=1.6, dash="5,4")
        x, yy, w, h = 690, y + 10, 150, 38
        s.ecard(x, yy, w, h, "grey", "sock_init_data", [], state="new", tag="2.1.22", size=13)
        s.flow(f"M 715 {y + 48} V {y + AY - 3}", color="green", sw=1.6, dash="5,4")

    # ---------- 存放 ----------
    x, yy, w, h = at(BAR, y)
    if i == 1:
        s.ecard(x, yy, w, h, "grey", "存放：128 项数组→链表→inode 里", [], state="chg", tag="1.1.81", size=12.5)
    elif i == 2:
        s.ecard(x, yy, w, h, "grey", "存放：inode 里，inode 挂在 sockfs", [], state="chg", tag="2.4.0-test3pre3", size=12.5)
    elif i == 3:
        s.ecard(x, yy, w, h, "grey", "存放：和 inode 并排", [], state="chg", tag="2.5.4", size=12.5)

    # ---------- 行 4：一层套一层 ----------
    if i == 3:
        layers = [("tcp_sock", "purple", "2002-02"), ("inet_connection_sock", "purple", "2.6.14"),
                  ("inet_sock", "purple", "2004-12"), ("sock", "purple", None), ("sock_common", "purple", "2003-06")]
        for k, (nm, col, dt) in enumerate(layers):
            lx, ly_, lw, lh = 770 + 10 * k, y + 10 + 24 * k, 260 - 20 * k, 206 - 34 * k
            s.card(lx, ly_, lw, lh, col, shadow=False)
            s.text(lx + 10, ly_ + 17, nm, LIGHT[col], 12.5, weight="bold")
            if dt:
                minitag(lx + lw - 8, ly_ + 17, dt)
        s.text(790 + 80 - 70, y + 106 + 40, "和 TIME_WAIT 小记录", GREY, 11.5)
        s.text(790 + 80 - 70, y + 106 + 56, "共用这个头", GREY, 11.5)
        # DCCP、sctp 也套在 sock 外面
        for k, (nm, dt) in enumerate([("DCCP", "2005-08"), ("sctp", "2004-09")]):
            cy = y + 44 + k * 56
            s.ecard(1056, cy, 112, 52, "purple", nm, [(LIGHT["purple"], dt)])
            s.flow(f"M 1056 {cy + 26} H 1033", color="purple", sw=1.8, dash="5,4")
        s.note(1056, y + 176, L.wrap("别的协议(DCCP、sctp)也套在同一个 sock 外面，提交说明里点了名", 11.5, 112), GREY, 11.5, 15)
        # 32 位 x86 系统调用入口
        s.ecard(300, y + 4, 210, 60, "grey", "socketcall 总入口", [(GREY, "32 位 x86 加直接调用号")], state="new", tag="4.3", size=13)

L.evo_between(s, ys, 0, ROW_H, "1992：Linux 照着写")
L.evo_between(s, ys, 1, ROW_H, "起因没找到")
L.evo_between(s, ys, 2, ROW_H, "sock 太肥；要加 DCCP")
s.save("04-evo-a.svg")
