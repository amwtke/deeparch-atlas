#!/usr/bin/env python3
"""pics/05-09-sndbuf-path.svg：§13 write 进来的数据，先过哪几道关（源码里的那条路）。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "05-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

W, H = 1200, 1010
s = L.Fig(W, H, "§13 write 进来的数据，先过哪几道关",
          "上半是 write 从程序走到发送队列，下半是新开包的容器时先后过的两道关；红色的是这次改的那一问")

REDB = "#e05050"
REDT = "#ffb0b0"
GREYT = "#8a95a5"
PAD = 12


def blk(x, y, w, color, items, h=None, tag=None, hot=False, wrapw=264):
    """渐变卡片，自动排版。items: ('t',标题) ('b',白话) ('f',函数名) ('g',灰小字) ('r',红字) ('sp',留白)。返回底边 y。"""
    inner = min(w - 2 * PAD, wrapw)
    out, cy = [], y + 26
    for kind, txt in items:
        if kind == "sp":
            cy += txt
            continue
        size = {"t": 14, "b": 12, "f": 11.5, "g": 11.5, "r": 12}[kind]
        col = {"t": L.WHITE, "b": L.GREY, "f": L.LIGHT[color], "g": GREYT, "r": REDT}[kind]
        wt = "bold" if kind == "t" else None
        gap = {"t": 21, "b": 18, "f": 16, "g": 16, "r": 18}[kind]
        for ln in L.wrap(txt, size, inner):
            out.append((cy, ln, col, size, wt))
            cy += gap
    need = cy - y + 6
    hh = max(h or 0, need)
    if hot:
        s.raw(f'<rect x="{x - 4}" y="{y - 4}" width="{w + 8}" height="{hh + 8}" rx="14" fill="{REDB}" fill-opacity="0.22"/>')
        s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{hh}" rx="11" fill="url(#g-{color})" '
              f'stroke="{REDB}" stroke-width="3" filter="url(#sh)"/>')
    else:
        s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{hh}" rx="11" fill="url(#g-{color})" '
              f'stroke="{L.EDGE[color]}" stroke-width="1.4" filter="url(#sh)"/>')
    for ty, ln, col, size, wt in out:
        s.text(x + PAD, ty, ln, col, size, weight=wt)
    if tag:
        s.tag(x + w - 8, y, tag, "del")
    return y + hh


def mini(x, y, w, h, color, lines, size=12):
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="url(#g-{color})" stroke="{L.EDGE[color]}" stroke-width="1.2"/>')
    n = len(lines)
    y0 = y + h / 2 - (n - 1) * 8.5 + 4.5
    for i, ln in enumerate(lines):
        if isinstance(ln, tuple):
            col, t, sz, wt = ln
        else:
            col, t, sz, wt = L.WHITE, ln, size, None
        s.text(x + w / 2, y0 + i * 17, t, col, sz, "middle", wt)


# ============================== 上半 ==============================
TOP_Y = 84
TOP_H = 382
s.panel(20, TOP_Y, 1160, TOP_H, "上半：write 从程序走到发送队列，到被改的那一问为止", strong=True)
CY = TOP_Y + 40
x1, w1 = 39, 185
x2, w2 = 256, 250
x3, w3 = 538, 235
x4, w4 = 821, 340
CH = 214   # 四张卡片同高

blk(x1, CY, w1, "blue", [("t", "程序 write"), ("f", "write(fd, 256 KiB)"), ("g", "系统调用"), ("sp", 8),
                         ("b", "数据要先拷进内核，对方确认了才释放")], h=CH)
s.badge(x1 + 6, CY + 2, 1, "blue", r=11)

blk(x2, CY, w2, "blue", [("t", "进到 TCP"),
                         ("f", "sock_write_iter"), ("g", "net/socket.c:1175"),
                         ("f", "inet_sendmsg"), ("g", "net/ipv4/af_inet.c:858"),
                         ("f", "tcp_sendmsg"), ("g", "net/ipv4/tcp.c:1460"), ("sp", 8),
                         ("b", "前面经过 VFS，这次不读")], h=CH)
s.badge(x2 + 6, CY + 2, 2, "blue", r=11)

blk(x3, CY, w3, "blue", [("t", "循环：装满就回到这里"), ("f", "tcp_sendmsg_locked"), ("g", "net/ipv4/tcp.c:1130"), ("sp", 8),
                         ("b", "队列最后一个包装满了，或者不能再往里并，就要新开一个包的容器")], h=CH)
s.badge(x3 + 6, CY + 2, 3, "blue", r=11)

# 卡片 4：被改的那一问
y4b = blk(x4, CY, w4, "red", [("t", "问：发送缓冲区还有没有空"), ("f", "sk_stream_memory_free"), ("g", "include/net/sock.h:1419"), ("sp", 6),
                              ("r", "任何一个成立就回答没空："),
                              ("b", "① 队列占的字节 sk_wmem_queued 不小于上限 sk_sndbuf"),
                              ("b", "② 写进来还没发出的字节，不小于 TCP_NOTSENT_LOWAT 的限额（默认 UINT_MAX，即不限，net/ipv4/tcp_ipv4.c:3531）")],
          h=CH, tag="这次改的", hot=True, wrapw=300)
s.badge(x4 + 6, CY + 2, 4, "red", r=11)

# 主路箭头
my = CY + 100
s.hl(x1 + w1 + 1, x2 - 2, my, color="blue", sw=2.6)
s.hl(x2 + w2 + 1, x3 - 2, my, color="blue", sw=2.6)
s.hl(x3 + w3 + 1, x4 - 5, my, color="blue", sw=2.6)

# 被改以后的框（卡片 4 左下）
BY0 = CY + CH + 16
BXH = 100
s.raw(f'<rect x="39" y="{BY0}" width="741" height="{BXH}" rx="11" fill="{REDB}" fill-opacity="0.10" stroke="{REDB}" stroke-width="2" stroke-dasharray="8,5"/>')
s.text(55, BY0 + 26, "被改以后", REDT, 15, weight="bold")
s.text(142, BY0 + 26, "非初始命名空间里的连接，从卡片 4 直接穿过，不进「睡下」", L.WHITE, 13, weight="bold")
s.text(55, BY0 + 52, "第一问跳过；拒绝之前的最后一关，对这样的连接一律放行", REDT, 13)
s.text(55, BY0 + 76, "（net/core/sock.c:3374）。初始命名空间里的连接，判断原样不动。", GREYT, 12)
# 小示意：红色实线穿过
s.flow(f"M 640 {BY0 + 62} H 760", "red", sw=3.2)
s.raw(f'<path d="M 690 {BY0 + 52} L 710 {BY0 + 72} M 710 {BY0 + 52} L 690 {BY0 + 72}" stroke="{GREYT}" stroke-width="2.4" stroke-linecap="round"/>')
s.text(700, BY0 + 90, "这一问不再拦", GREYT, 11.5, "middle")

# 量到的两个数（卡片 4 下方，中间留出两条出路）
MX, MW = 872, 240
for k, (c, ec, head, line1, line2) in enumerate([
    ("#1a1f28", "#e05050", "没改的 A 组：停在这一问", "w 389440", "不小于 tb 373248"),
    ("#1a1f28", "#40c060", "改过的 A 组：一路通过", "w 1641655784", "远大于 tb 46080"),
]):
    yy = BY0 + k * 52
    s.raw(f'<rect x="{MX}" y="{yy}" width="{MW}" height="48" rx="8" fill="{c}" stroke="{ec}" stroke-width="1.6"/>')
    s.text(MX + 10, yy + 18, head, L.GREY, 11.5)
    s.text(MX + 10, yy + 39, line1, "#ff8888" if k == 0 else "#88ff88", 15, weight="bold")
    s.text(MX + 10 + L.tw(line1, 15) + 8, yy + 39, line2, L.WHITE, 12.5)

# ============================== 下半 ==============================
LOW_Y = TOP_Y + TOP_H + 14
LOW_H = H - LOW_Y - 14
s.panel(20, LOW_Y, 1160, LOW_H, "下半：问过以后，往哪走（红：没空；绿：有空）", strong=True)
RC = LOW_Y + 82      # 第一排卡片顶
R1H = 196
R2Y = RC + R1H + 28  # 第二排卡片顶

# ---- 出路箭头（先画，卡片压在上面）----
c4_bot = CY + CH
red_x, grn_x = 846, 1140
y_red, y_grn = LOW_Y + 54, LOW_Y + 66
nx = 316 + 190 / 2   # 新开容器卡片中线
s.flow(f"M {red_x} {c4_bot + 2} V {y_red} H 150 V {RC - 2}", color="orange", sw=3)
s.text(red_x - 8, BY0 + 36, "没空", L.LIGHT["orange"], 14, "end", "bold")
s.flow(f"M {grn_x} {c4_bot + 2} V {y_grn} H {nx} V {RC - 2}", color="green", sw=3)
s.text(grn_x + 8, BY0 + 36, "有空", L.LIGHT["green"], 14, "start", "bold")

# ---- 第一排 ----
sx, sw = 39, 245
blk(sx, RC, sw, "orange", [("t", "睡下"), ("f", "wait_for_space"), ("f", "sk_stream_wait_memory"),
                           ("g", "net/ipv4/tcp.c:1411"), ("g", "net/core/stream.c:122"), ("sp", 6),
                           ("b", "阻塞的 write 睡到有空，或者 SO_SNDTIMEO 到时；非阻塞的返回 EAGAIN")], h=R1H)

nxx, nw = 316, 190
blk(nxx, RC, nw, "green", [("t", "新开包的容器"), ("f", "tcp_stream_alloc_skb"), ("g", "net/ipv4/tcp.c:940"), ("sp", 6),
                           ("b", "有空，往下新开一个包的容器")], h=R1H)
s.badge(nxx + 6, RC + 2, 1, "green", r=11)

bx, bw = 538, 225
blk(bx, RC, bw, "green", [("t", "向全机借额度"), ("f", "sk_wmem_schedule"), ("g", "include/net/sock.h:1573"),
                          ("f", "__sk_mem_schedule"), ("g", "net/core/sock.c:3404"), ("sp", 6),
                          ("b", "连接手上有预借的额度 sk_forward_alloc 就不用问全机")], h=R1H)
s.badge(bx + 6, RC + 2, 2, "green", r=11)

cx_, cw_ = 795, 366
blk(cx_, RC, cw_, "green", [("t", "比三条线"), ("f", "__sk_mem_raise_allocated"), ("g", "net/core/sock.c:3286"), ("sp", 6),
                            ("b", "全机已占的页数，和 tcp_mem 的三个数比")], h=R1H)
s.badge(cx_ + 6, RC + 2, 3, "green", r=11)
# 横条：0 到 100000 页的示意刻度，三个刻度按真实比例
bx0, blen, by_ = cx_ + 20, 326, RC + 124
def px(v):
    return bx0 + blen * v / 100000
lo, pr, up = px(45567), px(60758), px(91134)
s.raw(f'<rect x="{bx0}" y="{by_}" width="{lo - bx0:.1f}" height="22" fill="{L.EDGE["green"]}" fill-opacity="0.75"/>')
s.raw(f'<rect x="{lo:.1f}" y="{by_}" width="{pr - lo:.1f}" height="22" fill="#8a95a5" fill-opacity="0.45"/>')
s.raw(f'<rect x="{pr:.1f}" y="{by_}" width="{up - pr:.1f}" height="22" fill="{L.EDGE["orange"]}" fill-opacity="0.85"/>')
s.raw(f'<rect x="{up:.1f}" y="{by_}" width="{bx0 + blen - up:.1f}" height="22" fill="{L.EDGE["red"]}" fill-opacity="0.9"/>')
s.text((bx0 + lo) / 2, by_ + 16, "放行", "#0a0c10", 12, "middle", "bold")
s.text((pr + up) / 2, by_ + 16, "进入压力状态", "#0a0c10", 12, "middle", "bold")
s.text((up + bx0 + blen) / 2, by_ + 16, "拒绝", "#ffffff", 11.5, "middle", "bold")
for xx, lab in ((lo, "低线"), (pr, "压力线"), (up, "上限")):
    s.raw(f'<line x1="{xx:.1f}" y1="{by_ - 4}" x2="{xx:.1f}" y2="{by_ + 27}" stroke="#e0e6f0" stroke-width="1.6"/>')
    s.text(xx, by_ + 42, lab, L.WHITE, 12, "middle", "bold")
s.text(cx_ + 14, by_ + 62, "压力线之上：TcpExtTCPMemoryPressures 加 1", L.LIGHT["orange"], 12)

# 绿色箭头：新开 → 借额度 → 比三条线
s.hl(nxx + nw + 1, bx - 2, RC + 90, color="green", sw=2.6)
s.hl(bx + bw + 1, cx_ - 2, RC + 90, color="green", sw=2.6)

# ---- 第二排：左下“确认回来”，中间最后一关 ----
mi_x, mi_w = 39, 245
mini(mi_x, R2Y + 6, mi_w, 62, "purple", [(L.WHITE, "腾出够多：叫醒睡着的 write", 11.5, None), (L.LIGHT["purple"], "sk_stream_write_space", 11.5, None), (GREYT, "net/core/stream.c:34", 11.5, None)])
mini(mi_x, R2Y + 96, mi_w, 62, "purple", [(L.WHITE, "对方确认到了：释放队列", 11.5, None), (L.LIGHT["purple"], "tcp_clean_rtx_queue", 11.5, None), (GREYT, "net/ipv4/tcp_input.c:3602", 11.5, None)])
s.text(mi_x + 4, R2Y + 182, "这两步在稍后才发生", GREYT, 11.5)
s.flow(f"M {mi_x + mi_w / 2} {R2Y + 95} V {R2Y + 70}", "d", sw=2.2, dash="6,4")
s.flow(f"M {mi_x + mi_w / 2} {R2Y + 5} V {RC + R1H + 3}", "d", sw=2.2, dash="6,4")
s.text(mi_x + mi_w / 2 + 10, R2Y - 8, "叫醒", L.GREY, 11.5)

px_, pw_ = 316, 330
pend = blk(px_, R2Y, pw_, "purple", [("t", "拒绝之前，最后一关"), ("f", "suppress_allocation"), ("g", "net/core/sock.c:3366"), ("sp", 6),
                                      ("b", "先把没被定死的连接的上限压低："),
                                      ("f", "sk_stream_moderate_sndbuf"), ("g", "include/net/sock.h:2592"), ("sp", 4),
                                      ("b", "队列占的字节加这次要的，不小于上限，就强行放行；小于上限才真的拒绝")], h=0)
# 比三条线 → 最后一关（红）
ay = R2Y + 36
s.flow(f"M {cx_ + 300} {RC + R1H + 2} V {ay} H {px_ + pw_ + 2}", color="red", sw=3)
s.text(cx_ + 292, RC + R1H + 26, "超过上限，去最后一关", L.LIGHT["red"], 12.5, anchor="end", weight="bold")
# 最后一关 → 睡下：借不到，同样睡下
ry_ = pend - 40
s.flow(f"M {px_ - 1} {ry_} H 300 V {RC + 130} H {sx + sw + 2}", color="red", sw=2.6)
s.text(px_ + 4, R2Y - 8, "借不到，同样睡下", L.LIGHT["red"], 12, weight="bold")

# ---- 右下：三条硬条件 ----
NX1, NX2 = 690, 940
ny = R2Y + 84
s.text(NX1, ny, "C4·对方能收多少只有对方知道：", L.LIGHT["blue"], 12, weight="bold")
for i, ln in enumerate(L.wrap("对方不读，队列只能涨，所以要有上限", 12, 230)):
    s.text(NX1, ny + 18 + i * 17, ln, L.GREY, 12)
ny2 = ny + 76
s.text(NX1, ny2, "C8·一台机器上很多程序：", L.LIGHT["blue"], 12, weight="bold")
s.text(NX1, ny2 + 18, "所以有全机的三条线", L.GREY, 12)
s.text(NX2, ny, "C3·延迟不可预知、", L.LIGHT["blue"], 12, weight="bold")
s.text(NX2, ny + 18, "C5·路上容量没人报：", L.LIGHT["blue"], 12, weight="bold")
for i, ln in enumerate(["所以上限由 tcp_sndbuf_expand", "（net/ipv4/tcp_input.c:605）", "按拥塞窗口算，不写死"]):
    s.text(NX2, ny + 38 + i * 17, ln, L.GREY, 12)

s.save("05-09-sndbuf-path.svg")
