#!/usr/bin/env python3
"""pics/06-c-shape.svg：§6 lxin/quic 整体的样子，左边 Linux 7.0 TCP，右边 lxin/quic。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "06-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

W, H = 1200, 990
s = L.Fig(W, H, "lxin/quic 整体的样子：连接记录在内核里，三处推着它走",
          "左边是 Linux 7.0 TCP，右边是 lxin/quic；同一样东西画在同一个位置，没有的地方留空框写“没有”")

GT = "#8a95a5"
BG = "#10131a"
PAD = 12
KC = {"t": L.WHITE, "n": L.GREY, "f": None, "g": GT, "r": "#ff9a9a", "o": L.LIGHT["orange"]}


def card(x, y, w, h, color, title, lines=(), tsize=13, dashed=False, edge=None, sw=1.4):
    """lines: (kind, text)；kind n 白话 / f 函数名(跟卡片同色) / g 灰小字 / r 红字 / o 橙字。"""
    inner = w - 2 * PAD
    if dashed:
        s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="#ffffff" fill-opacity="0.025" '
              f'stroke="{edge or "#6c7686"}" stroke-width="1.5" stroke-dasharray="7,5"/>')
    else:
        s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="url(#g-{color})" '
              f'stroke="{edge or L.EDGE[color]}" stroke-width="{sw}" filter="url(#sh)"/>')
    cy = y + 22
    tcol = "#9aa4b2" if dashed else L.WHITE
    for ln in L.wrap(title, tsize, inner):
        s.text(x + PAD, cy, ln, tcol, tsize, weight="bold")
        cy += tsize + 4
    cy += 1
    for kind, txt in lines:
        col = KC[kind] or L.LIGHT.get(color, L.GREY)
        if dashed and kind == "n":
            col = GT
        for ln in L.wrap(txt, 11.5, inner):
            s.text(x + PAD, cy, ln, col, 11.5)
            cy += 15
    if cy - 11 > y + h:
        print(f"警告：卡片放不下 {title} 底 {cy - 11:.0f} > {y + h}")


def empty(x, y, w, h, title, sub=None, red=False):
    ls = sub if isinstance(sub, list) else ([("n", sub)] if sub else [])
    card(x, y, w, h, "grey", title, ls, dashed=True, edge="#b04a4a" if red else None)


def lab(x, y, text, color, anchor="start", size=11.5):
    s.text(x, y, text, L.LIGHT.get(color, color), size, anchor)


def lock_icon(x, y, col):
    s.raw(f'<rect x="{x}" y="{y + 7}" width="16" height="12" rx="2.5" fill="{col}" fill-opacity="0.85"/>')
    s.raw(f'<path d="M{x + 3.5},{y + 7} V{y + 4} a4.5,4.5 0 0 1 9,0 V{y + 7}" fill="none" stroke="{col}" stroke-width="2"/>')


# ---------- 几何(两栏共用，相对栏的左边 x0) ----------
CW = 560
L1Y, L1H = 120, 80
L2Y = 250
RA, RB, RC = 54, 54 + 84 + 14, 54 + 84 + 14 + 84 + 14   # 三行卡片相对面板顶
HA, HB, HC = 84, 84, 100
L2H = RC + HC + 12
L3Y, L3H = L2Y + L2H + 50, 84
L4Y, L4H = L3Y + L3H + 50, 140
CX = [12, 200, 388]      # 面板里三列
CWD = 160


def column(x0, kind):
    q = kind == "quic"
    # ---- 栏头 ----
    s.pill(x0 + CW / 2, 84, "lxin/quic 这个项目里的实现" if q else "Linux 7.0 TCP", "w", w=330, anchor="middle", size=13)

    # ---- 第一层：程序 ----
    with s.dim(0.55):
        card(x0, L1Y, 232, L1H, "blue", "程序",
             [("f", "socket(…, IPPROTO_QUIC)、sendmsg、recvmsg、accept、close")] if q else
             [("f", "socket、write、read、accept、close")])
    if q:
        card(x0 + 244, L1Y, 152, L1H, "blue", "用户态握手库", [("f", "libquic 加 GnuTLS：做 TLS 握手")])
        card(x0 + 408, L1Y, 152, L1H, "blue", "内核里的使用者", [("f", "SMB、NFS：经 netlink 找 tlshd")])
    else:
        empty(x0 + 244, L1Y, 152, L1H, "没有", "握手不在用户态")

    # ---- 第二层：连接记录 ----
    py = L2Y
    s.raw(f'<rect x="{x0}" y="{py}" width="{CW}" height="{L2H}" rx="13" fill="url(#g-purple)" fill-opacity="0.5" '
          f'stroke="{L.EDGE["purple"]}" stroke-width="1.6" filter="url(#sh)"/>')
    s.text(x0 + 14, py + 24, "连接记录：struct quic_sock" if q else "连接记录：struct tcp_sock（四层套起来）", L.WHITE, 14, weight="bold")
    s.text(x0 + 14, py + 43, "第一个成员是 inet_sock，所以是普通的内核 sock" if q else "第一个成员也是 inet_sock，同一类东西", GT, 11.5)
    # 第一行
    ya = py + RA
    if q:
        card(x0 + CX[0], ya, CWD, HA, "purple", "流表、连接 ID 集合、路径组", [("g", "QUIC 有而 TCP 没有")])
        card(x0 + CX[1], ya, CWD, HA, "purple", "三个包号空间、各层级加密状态")
        card(x0 + CX[2], ya, CWD, HA, "red", "五个定时器", [("n", "丢包和探测、确认和空闲、路径、路径 MTU、发送节奏")])
    else:
        empty(x0 + CX[0], ya, CWD, HA, "没有", [("n","流表、连接 ID 集合、"),("n","路径组")])
        empty(x0 + CX[1], ya, CWD, HA, "没有", [("n","包号空间、"),("n","各层级加密状态")])
        card(x0 + CX[2], ya, CWD, HA, "red", "定时器", [("n", "重发、零窗口询问、延迟确认、保活")])
    # 第二行
    yb = py + RB
    if q:
        card(x0 + CX[0], yb, CWD, HB, "orange", "工作队列", [("n", "延后解密、密钥更新"), ("f", "quic_wq")])
        s.tag(x0 + CX[0] + CWD - 8, yb, "多出的入口", "new")
    else:
        empty(x0 + CX[0], yb, CWD, HB, "没有", "工作队列这个入口")
    with s.dim(0.55):
        card(x0 + CX[1], yb, CWD, HB, "purple", "占用标记", [("n", "程序占着时包进待办队列、定时器记一位")])
        lock_icon(x0 + CX[1] + CWD - 28, yb + 8, L.LIGHT["purple"])
    if q:
        card(x0 + CX[2], yb, CWD, HB, "blue", "程序 close", [("n", "发一个关闭帧，连接记录当场释放"), ("r", "没有：孤儿记录")])
    else:
        card(x0 + CX[2], yb, CWD, HB, "blue", "程序 close", [("n", "连接记录留着，把没发完的数据发完")])
        s.tag(x0 + CX[2] + CWD - 8, yb, "孤儿记录", "new")
    # 第三行
    yc = py + RC
    if q:
        card(x0 + CX[0], yc, CWD, HC, "purple", "发送队列加没确认的帧", [("n", "重发的是帧"), ("f", "quic_frame")])
    else:
        card(x0 + CX[0], yc, CWD, HC, "purple", "发送队列、重发队列、窗口")
    with s.dim(0.55):
        card(x0 + CX[1], yc, CWD, HC, "purple", "接收队列")
    if q:
        card(x0 + CX[2], yc, CWD, HC, "purple", "待办队列", [("f", "sk_add_backlog"), ("r", "上限 = sk_rcvbuf")], edge="#e05050", sw=2.4)
        s.slots(x0 + CX[2] + 84, yc + 10, "pppp", size=11, gap=3)
    else:
        card(x0 + CX[2], yc, CWD, HC, "purple", "待办队列",
             [("f", "tcp_add_backlog"), ("r", "上限 = 两倍 sk_rcvbuf 加一半 sk_sndbuf 加 64 KB")], edge="#e05050", sw=2.4)
        s.slots(x0 + CX[2] + 84, yc + 10, "pppp", size=11, gap=3)

    # ---- 第三层：UDP / IP ----
    ty = L3Y
    if q:
        card(x0, ty, 136, L3H, "orange", "UDP 隧道 socket", [("f", "设了收包钩子 quic_udp_rcv")])
        card(x0 + 204, ty, 148, L3H, "purple", "四张表", [("n", "先凭连接 ID，四个数是后备")])
        empty(x0 + 408, ty, 148, L3H, "没有", "只有一个等 accept 的请求链表")
    else:
        card(x0, ty, 136, L3H, "orange", "IP 层", [("f", "交给 tcp_v4_rcv")])
        card(x0 + 204, ty, 148, L3H, "purple", "一张表", [("n", "按四个数查")])
        card(x0 + 408, ty, 148, L3H, "purple", "半连接队列和等 accept 的队列")
    s.flow(f"M {x0 + 137} {ty + 46} H {x0 + 203}", "orange", sw=2.4)
    if q:
        s.text(x0 + 170, ty + 38, "收包钩子", L.LIGHT["orange"], 11.5, "middle")

    # ---- 第四层：网卡 ----
    ny = L4Y
    s.raw(f'<rect x="{x0}" y="{ny}" width="{CW}" height="{L4H}" rx="12" fill="url(#g-grey)" stroke="#5c6675" stroke-width="1.4" filter="url(#sh)"/>')
    s.text(x0 + 16, ny + 36, "网卡", L.WHITE, 14, weight="bold")
    if q:
        empty(x0 + 70, ny + 10, 478, 58, "没有：网卡一侧的大容器（没有 GSO，没有 GRO）", None, red=True)
        s.text(x0 + 82, ny + 56, "每个 UDP 数据报单独发一次", GT, 11.5)
        s.text(x0 + 16, ny + 96, "QUIC 3.48 对 kTLS 10.8 Gbit/s", L.WHITE, 16, weight="bold")
        s.text(x0 + 16, ny + 120, "MTU 1500、每次 65536 字节，作者自己量，没有第三方复现", GT, 11.5)
    else:
        card(x0 + 70, ny + 10, 478, 58, "orange", "大容器：一个容器装几十个包，到最后才拆（GSO）", [("n", "只给 TCP 开")])
        s.text(x0 + 16, ny + 96, "113 → 6.8 Gbit/s", L.WHITE, 16, weight="bold")
        s.text(x0 + 16, ny + 120, "改成一趟一个包后的吞吐；虚拟网卡，只看量级", GT, 11.5)

    # ---- 箭头 ----
    g1a, g1b = L1Y + L1H, L2Y          # 程序层和连接记录之间
    s.flow(f"M {x0 + 60} {g1a + 2} V {g1b - 1}", "blue", sw=2.6)
    lab(x0 + 68, g1a + 20, "sendmsg：" if q else "write：", "blue")
    lab(x0 + 68, g1a + 35, "拷一次进帧" if q else "拷进发送队列", "blue")
    s.flow(f"M {x0 + 190} {g1b - 1} V {g1a + 2}", "blue", sw=2.6)
    lab(x0 + 198, g1a + 30, "recvmsg" if q else "read", "blue")
    if q:
        s.flow(f"M {x0 + 292} {g1a + 2} V {g1b - 1}", "blue", sw=2.2, dash="6,4")
        s.flow(f"M {x0 + 318} {g1b - 1} V {g1a + 2}", "blue", sw=2.2, dash="6,4")
        lab(x0 + 330, g1a + 20, "握手消息走控制消息；", "blue")
        lab(x0 + 330, g1a + 36, "密钥用 setsockopt 交给内核", "blue")

    g2a, g2b = L2Y + L2H, L3Y          # 连接记录和 UDP/IP 之间
    s.flow(f"M {x0 + 60} {g2a + 2} V {g2b - 1}", "blue", sw=2.6)
    lab(x0 + 68, g2a + 20, "装包：再拷一次" if q else "装包：交给", "blue")
    lab(x0 + 68, g2a + 35, "进 sk_buff" if q else "IP 层", "blue")
    s.flow(f"M {x0 + 250} {g2b - 1} V {g2a + 2}", "orange", sw=2.6)           # 没占着，当场处理，进接收队列
    lab(x0 + 242, g2a + 20, "没占着：", "orange", "end")
    lab(x0 + 242, g2a + 35, "当场处理", "orange", "end")
    ymid = g2a + 26
    s.flow(f"M {x0 + 330} {g2b - 1} V {ymid} H {x0 + 468} V {g2a + 2}", "orange", sw=2.6)   # 占着，排队
    lab(x0 + 340, ymid - 8, "程序占着：排队", "orange")
    lab(x0 + 340, ymid + 15, "查到连接记录", "orange")

    g3a, g3b = L3Y + L3H, L4Y          # UDP/IP 和网卡之间
    s.flow(f"M {x0 + 24} {g3b - 1} V {g3a + 2}", "orange", sw=2.6)
    lab(x0 + 34, g3a + 20, "UDP 在软中断" if q else "软中断里", "orange")
    lab(x0 + 34, g3a + 35, "里收包" if q else "收包", "orange")
    s.flow(f"M {x0 + 124} {g3a + 2} V {g3b - 1}", "blue", sw=2.6)
    lab(x0 + 134, g3a + 20, "一个数据报" if q else "交给网卡", "blue")
    if q: lab(x0 + 134, g3a + 35, "发一次", "blue")


column(30, "tcp")
column(610, "quic")
s.raw('<line x1="600" y1="112" x2="600" y2="%d" stroke="#ffffff" stroke-opacity="0.12" stroke-width="1.2"/>' % (L4Y + L4H))
yy = L4Y + L4H + 30
s.text(600, yy, "两边的入口一样：程序、软中断、定时器；这份代码多两个：工作队列和异步解密回调。", L.GREY, 13, "middle")
s.text(600, yy + 20, "放锁时能补做的事，TCP 五位，这份代码八位。", L.GREY, 13, "middle")
s.save("06-c-shape.svg")
