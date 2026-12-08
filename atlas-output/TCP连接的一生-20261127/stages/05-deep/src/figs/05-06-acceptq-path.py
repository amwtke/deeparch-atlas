#!/usr/bin/env python3
"""pics/05-06-acceptq-path.svg：§10 握手时，连接在两个队列之间走的路（源码里的那条路）。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "05-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

W, H = 1200, 862
s = L.Fig(W, H, "§10 握手时，连接在两个队列之间走的路",
          "上半是 SYN 和最后一个 ACK 在软中断里走的路，红色是这次改的判断；下半是程序 accept 把连接从链头取走的路")

REDB, REDT = "#e05050", "#ffb0b0"
GREYT = "#8a95a5"
PAD = 12


def box(x, y, w, h, color, items, tag=None, fill=None, stroke=None, sw=1.4, dash=None, shadow=True):
    """卡片 + 自动排版。items: (种类, 文字)；种类 t 标题 b 白话 f 函数名 g 灰小字 r 红字 w 白字 m 等宽白字 sp 留白。"""
    st = stroke or L.EDGE[color]
    fl = fill or f"url(#g-{color})"
    ds = f' stroke-dasharray="{dash}"' if dash else ""
    sh = ' filter="url(#sh)"' if shadow else ""
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="11" fill="{fl}" stroke="{st}" stroke-width="{sw}"{ds}{sh}/>')
    cy = y + 26
    inner = w - 2 * PAD
    for kind, txt in items:
        if kind == "sp":
            cy += txt
            continue
        size = {"t": 14, "b": 12, "f": 11.5, "g": 11.5, "r": 12, "w": 12.5, "m": 12}[kind]
        col = {"t": L.WHITE, "b": L.GREY, "f": L.LIGHT[color] if color in L.LIGHT else L.GREY,
               "g": GREYT, "r": REDT, "w": L.WHITE, "m": L.WHITE}[kind]
        wt = "bold" if kind in ("t", "r", "w") else None
        gap = {"t": 21, "b": 17, "f": 16, "g": 16, "r": 17, "w": 18, "m": 17}[kind]
        for ln in L.wrap(txt, size, inner):
            s.text(x + PAD, cy, ln, col, size, weight=wt)
            cy += gap
    if cy - 12 > y + h:
        print(f"警告：卡片内容超出底边 {cy - 12 - (y + h):.0f}px，起点 {y}，第一项 {items[0][1]}")
    if tag:
        s.tag(x + w - 8, y, tag, "del")


def sub(x, y, w, h, kind, items, tag=None):
    """卡片里的判断小块。kind: 'red' 红色粗框；'blue' 灰蓝；'cookie' 虚线。"""
    if kind == "red":
        s.raw(f'<rect x="{x - 3}" y="{y - 3}" width="{w + 6}" height="{h + 6}" rx="11" fill="{REDB}" fill-opacity="0.22"/>')
        box(x, y, w, h, "red", items, tag=tag, fill="#5f1e1e", stroke=REDB, sw=3, shadow=False)
    elif kind == "blue":
        box(x, y, w, h, "blue", items, fill="#0a0c10", stroke=L.EDGE["blue"], sw=1.2, shadow=False)
    else:
        box(x, y, w, h, "grey", items, fill="#0a0c10", stroke="#8a95a5", sw=1.2, dash="5,4", shadow=False)


# ================= 上半：软中断 =================
TOP_Y, TOP_H = 84, 516
s.panel(20, TOP_Y, 1160, TOP_H, "软中断：收包，程序不在场", strong=True)
CY = 124

# 卡片 1
c1x, c1w = 32, 132
box(c1x, CY, c1w, 118, "orange", [("t", "包进来，找到"), ("t", "监听 socket"), ("f", "tcp_v4_rcv")])
# 卡片 2
c2x, c2w, c2b = 190, 340, 482
box(c2x, CY, c2w, c2b - CY, "orange", [("t", "收到 SYN，先判握到一半的队列"), ("f", "tcp_conn_request")])
jx, jw = c2x + 12, c2w - 24
sub(jx, 182, jw, 92, "blue", [("w", "先判：qlen > sk_max_ack_backlog ？"),
                              ("g", "inet_csk_reqsk_queue_is_full"),
                              ("b", "满了：开着 syncookie 就改发 cookie；关着就丢 SYN，计 TCPReqQFullDrop")])
J2Y, J2H = 298, 104
sub(jx, J2Y, jw, J2H, "red", [("w", "判断 2：sk_acceptq_is_full"),
                              ("m", "sk_ack_backlog > sk_max_ack_backlog ？"),
                              ("b", "满了：丢 SYN，计 ListenOverflows"),
                              ("r", "改后：非初始命名空间里永远当作没满")], tag="这次改的")
OUT_Y, OUT_H = 424, 44
s.raw(f'<rect x="{jx}" y="{OUT_Y}" width="{jw}" height="{OUT_H}" rx="8" fill="url(#g-orange)" stroke="{L.EDGE["orange"]}" stroke-width="1.2"/>')
s.text(jx + 10, OUT_Y + 19, "两个都没满：记一条握到一半的记录", L.WHITE, 12, weight="bold")
s.text(jx + 10, OUT_Y + 36, "request_sock，回 SYN-ACK", L.LIGHT["orange"], 11.5)
# 判断之间的小箭头
s.vl(jx + 20, 274, J2Y - 3, color="d", sw=1.6)
s.text(jx + 30, 290, "没满", L.GREY, 11.5)
s.vl(jx + 20, J2Y + J2H + 3, OUT_Y - 1, color="d", sw=1.6)
s.text(jx + 30, J2Y + J2H + 14, "没满", L.GREY, 11.5)

# 结构体卡片（紫色）
sx, sw_, sy = 560, 220, 369
s.raw(f'<rect x="{sx}" y="{sy}" width="{sw_}" height="206" rx="11" fill="url(#g-purple)" stroke="{L.EDGE["purple"]}" stroke-width="1.4" filter="url(#sh)"/>')
s.text(sx + 12, sy + 24, "监听 socket 的握手队列", L.WHITE, 13.5, weight="bold")
s.text(sx + 12, sy + 42, "icsk_accept_queue", L.LIGHT["purple"], 11.5)
rows = [("qlen", "握到一半的记录数"), ("sk_ack_backlog", "握完等 accept 的连接数"), ("sk_max_ack_backlog", "上限，listen 给的，两队列共用")]
ROW0 = sy + 58
for i, (f, m) in enumerate(rows):
    ry = ROW0 + i * 44
    s.raw(f'<rect x="{sx + 10}" y="{ry}" width="{sw_ - 20}" height="38" rx="7" fill="#0a0c10" fill-opacity="0.45" stroke="{L.EDGE["purple"]}" stroke-width="1.1"/>')
    s.text(sx + 20, ry + 16, f, L.WHITE, 12.5, weight="bold")
    s.text(sx + 20, ry + 31, m, L.GREY, 11.5)
QLEN_Y = ROW0 + 19
ACK_Y = ROW0 + 44 + 19

# 丢掉卡片、BPF 小块
box(560, 214, 220, 78, "red", [("t", "丢掉"), ("r", "client 稍后重发 SYN"), ("g", "不回 RST")])
s.raw(f'<rect x="560" y="{CY}" width="220" height="72" rx="9" fill="{REDB}" fill-opacity="0.10" stroke="{REDB}" stroke-width="1.4" stroke-dasharray="6,4"/>')
s.text(572, CY + 20, "改的判断 1", REDT, 12, weight="bold")
s.text(572, CY + 38, "tcp_get_syncookie_mss", L.GREY, 11.5)
s.text(572, CY + 55, "BPF 辅助函数，实验没走到", GREYT, 11.5)

# 卡片 4
c4x, c4w, c4b = 836, 324, 466
box(c4x, CY, c4w, c4b - CY, "orange", [("t", "最后的 ACK 到了，有记录"), ("f", "tcp_check_req"), ("f", "再进 tcp_v4_syn_recv_sock")])
j3x, j3w = c4x + 12, c4w - 24
J3Y, J3H = 212, 112
sub(j3x, J3Y, j3w, J3H, "red", [("w", "判断 3：同一个判断，ACK 到时再判"),
                                ("m", "sk_acceptq_is_full ？"),
                                ("b", "满了：计 ListenOverflows，返回空指针，ACK 悄悄丢掉；记录标成 acked，留在原处。tcp_abort_on_overflow 为 0 时这样")],
    tag="这次改的")
CK_Y = 350
sub(j3x, CK_Y, j3w, 54, "cookie", [("b", "没有记录、带 cookie 的 ACK："), ("g", "走 cookie_v4_check，也到这个判断")])
s.flow(f"M {j3x + j3w - 40} {CK_Y - 1} V {J3Y + J3H + 4}", color="d", sw=1.6, dash="4,3")

# 卡片 5
c5x, c5w, c5y, c5h = 836, 324, 492, 92
box(c5x, c5y, c5w, c5h, "green", [("t", "没满，连接挂进链尾"), ("f", "inet_csk_reqsk_queue_add"), ("b", "sk_ack_backlog 加 1，没有任何上限判断")])

# 上半的箭头
s.hl(c1x + c1w + 1, c2x - 2, CY + 60, color="orange", sw=2.6)
s.hl(jx + jw + 1, sx - 2, OUT_Y + OUT_H / 2, color="purple", sw=2.6)
# 判断 2 -> 丢掉
s.flow(f"M {jx + jw + 1} {J2Y + 56} H 546 V 253 H {560 - 2}", color="red", sw=3)
# 判断 3 -> 丢掉
s.flow(f"M {j3x - 1} 268 H 790 V 252 H {780 + 2}", color="red", sw=3)
# 结构体 -> 卡片 4（稍后）
s.flow(f"M {sx + sw_ + 1} {QLEN_Y} H {c4x - 2}", color="d", sw=2.2, dash="6,4")
s.text(808, QLEN_Y - 22, "一个来回", L.GREY, 11.5, "middle")
s.text(808, QLEN_Y - 8, "以后", L.GREY, 11.5, "middle")
# 卡片 4 -> 卡片 5
s.vl(c4x + 80, c4b + 1, c5y - 2, color="green", sw=2.6)
s.text(c4x + 92, c4b + 17, "没满", L.LIGHT["green"], 11.5)
# 卡片 5 -> sk_ack_backlog
s.flow(f"M {c5x - 1} {c5y + 50} H 806 V {ACK_Y} H {sx + sw_ + 2}", color="purple", sw=2.6)

# ================= 下半：程序 accept =================
LOW_Y, LOW_H = 612, 240
s.panel(20, LOW_Y, 1160, LOW_H, "程序（系统调用里）：accept 把连接从链头取走", strong=True)
BX = [380, 536, 692, 848, 1004]
BW, BY_, BH = 96, 676, 50
ICON_Y = 752
for i, bx in enumerate(BX):
    s.raw(f'<rect x="{bx}" y="{BY_}" width="{BW}" height="{BH}" rx="9" fill="url(#g-orange)" stroke="{L.EDGE["orange"]}" stroke-width="1.4" filter="url(#sh)"/>')
    s.text(bx + BW / 2, BY_ + 29, "request_sock", L.WHITE, 11.5, "middle", "bold")
    s.vl(bx + BW / 2, BY_ + BH + 1, ICON_Y - 2, color="purple", sw=1.6)
    s.raw(f'<rect x="{bx + 8}" y="{ICON_Y}" width="{BW - 16}" height="30" rx="7" fill="url(#g-purple)" stroke="{L.EDGE["purple"]}" stroke-width="1.1"/>')
    s.text(bx + BW / 2, ICON_Y + 20, "连接记录", L.WHITE, 12, "middle")
    if i < len(BX) - 1:
        s.hl(bx + BW + 2, BX[i + 1] - 2, BY_ + BH / 2, color="purple", sw=2)
s.text((BX[0] + BW + BX[1]) / 2, BY_ + 17, "dl_next", L.LIGHT["purple"], 11.5, "middle")
s.text(BX[0] + 4, BY_ - 8, "rskq_accept_head", L.LIGHT["orange"], 11.5, weight="bold")
tail_c = BX[-1] + BW / 2
s.text(tail_c + 4, BY_ - 8, "rskq_accept_tail", L.LIGHT["orange"], 11.5, "end", "bold")
s.text(BX[0] + 4, ICON_Y + 50, "每块的 sk 指向握完手新建的连接记录，", L.GREY, 11.5)
s.text(BX[0] + 4, ICON_Y + 66, "dl_next 指向链上的下一块。", L.GREY, 11.5)
# 卡片 5 -> 链尾
s.vl(tail_c + 18, c5y + c5h + 1, BY_ - 2, color="green", sw=2.6)
s.text(tail_c + 30, c5y + c5h + 40, "挂到链尾", L.LIGHT["green"], 11.5)
# accept 卡片
ax, aw = 32, 288
box(ax, 656, aw, 126, "blue", [("t", "程序 accept，从链头取走一个"), ("f", "inet_csk_accept"), ("sp", 4),
                               ("b", "链是空的：非阻塞返回 -EAGAIN，阻塞就睡"),
                               ("b", "链不空：从链头摘一个，"), ("b", "sk_ack_backlog 减 1")])
s.hl(BX[0] - 2, ax + aw + 2, BY_ + BH / 2, color="blue", sw=2.8)
s.text((BX[0] + ax + aw) / 2, BY_ + BH / 2 - 9, "先进先出", L.LIGHT["blue"], 12, "middle", "bold")

# 角落小字
s.text(36, 836, "C8·一台机器上很多程序：上限判断（sk_acceptq_is_full）三处。", L.GREY, 12)
s.text(1164, 836, "C7·进程不一定在场：握手在软中断里完成，链上的连接等程序来取。", L.GREY, 12, "end")

s.save("05-06-acceptq-path.svg")
