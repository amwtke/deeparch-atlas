#!/usr/bin/env python3
"""pics/05-03-skb-path.svg：§7 发一个包，底稿和副本怎么分开（源码里的那条路）。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "05-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

W, H = 1200, 850
s = L.Fig(W, H, "§7 发一个包，底稿和副本怎么分开",
          "左边是几个会发包的入口，汇到同一个发送函数；中间红色的是这次改的判断，三条出路；右边是新容器去发，底稿留在重发队列里")

REDB, REDT = "#e05050", "#ffb0b0"
GREYT = "#8a95a5"
ORT = L.LIGHT["orange"]
BLUET = L.LIGHT["blue"]
GRT = L.LIGHT["green"]
PUT = L.LIGHT["purple"]


def rect(x, y, w, h, color, sw=1.4, dash=None, shadow=True, rx=11):
    ds = f' stroke-dasharray="{dash}"' if dash else ""
    sh = ' filter="url(#sh)"' if shadow else ""
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="url(#g-{color})" '
          f'stroke="{L.EDGE[color]}" stroke-width="{sw}"{ds}{sh}/>')


# ============================ 上半 ============================
TOP = 84
s.panel(20, TOP, 1160, 442, "上半：一个包从入口走到新容器，底稿留在队列里", strong=True)
Y0, Y1 = 118, 510

# ---- 第一列：三个入口 ----
C1X, C1W, CH = 30, 244, 124
ys = [Y0, Y0 + CH + 10, Y0 + 2 * (CH + 10)]
# 入口 1：程序 write
rect(C1X, ys[0], C1W, CH, "blue")
s.text(C1X + 14, ys[0] + 25, "程序 write", L.WHITE, 14, weight="bold")
s.text(C1X + 14, ys[0] + 44, "tcp_sendmsg_locked", BLUET, 11.5)
s.text(C1X + 14, ys[0] + 61, "调 tcp_push_one 或", GREYT, 11.5)
s.text(C1X + 14, ys[0] + 77, "__tcp_push_pending_frames", GREYT, 11.5)
s.text(C1X + 14, ys[0] + 98, "改过的内核传 128 MiB：", L.GREY, 11.5)
s.text(C1X + 14, ys[0] + 116, "1502 + 129 + 14 次", ORT, 13.5, weight="bold")
# 入口 2：收到对方的包
rect(C1X, ys[1], C1W, CH, "orange")
s.text(C1X + 14, ys[1] + 25, "收到对方的包，接着发", L.WHITE, 14, weight="bold")
s.text(C1X + 14, ys[1] + 44, "tcp_rcv_established", ORT, 11.5)
s.text(C1X + 14, ys[1] + 61, "调 __tcp_push_pending_frames", GREYT, 11.5)
s.text(C1X + 14, ys[1] + 98, "同一次传 128 MiB：", L.GREY, 11.5)
s.text(C1X + 14, ys[1] + 116, "203 + 380 次", ORT, 13.5, weight="bold")
# 入口 3：重发等（灰色虚线）
rect(C1X, ys[2], C1W, CH, "grey", dash="7,5", shadow=False)
s.text(C1X + 14, ys[2] + 25, "重发、零窗口询问等", "#c4cedc", 14, weight="bold")
s.text(C1X + 14, ys[2] + 44, "__tcp_retransmit_skb", GREYT, 11.5)
s.text(C1X + 14, ys[2] + 60, "tcp_write_wakeup", GREYT, 11.5)
s.text(C1X + 14, ys[2] + 76, "tcp_mtu_probe", GREYT, 11.5)
s.text(C1X + 14, ys[2] + 98, "这次 128 MiB 的日志里", L.GREY, 11.5)
s.text(C1X + 14, ys[2] + 114, "没有出现", L.GREY, 11.5)

# ---- 第二列：一次发一个容器 ----
C2X, C2W = 322, 168
C2Y, C2H = 232, 162
rect(C2X, C2Y, C2W, C2H, "blue")
s.text(C2X + 14, C2Y + 26, "一次发一个容器", L.WHITE, 14, weight="bold")
s.text(C2X + 14, C2Y + 46, "tcp_write_xmit", BLUET, 11.5)
s.text(C2X + 14, C2Y + 72, "调", L.GREY, 12)
s.text(C2X + 14, C2Y + 90, "__tcp_transmit_skb", BLUET, 11.5)
s.text(C2X + 14, C2Y + 118, "克隆的要求", L.GREY, 12)
s.text(C2X + 14, C2Y + 136, "clone_it 为 1", ORT, 12.5, weight="bold")
mid2 = C2Y + C2H / 2
# 入口 -> 第二列（程序侧蓝，包侧橙，其余灰虚线）
s.flow(f"M {C1X + C1W} {ys[0] + CH / 2} H 298 V {mid2 - 24} H {C2X - 2}", color="blue", sw=2.6)
s.flow(f"M {C1X + C1W} {ys[1] + CH / 2} H {C2X - 2}", color="orange", sw=2.6)
s.flow(f"M {C1X + C1W} {ys[2] + CH / 2} H 298 V {mid2 + 24} H {C2X - 2}", color="d", sw=2.2, dash="7,5")

# ---- 第三列：拿新容器去发 ----
C3X, C3W = 540, 400
rect(C3X, Y0, C3W, Y1 - Y0, "grey", sw=1.6)
s.text(C3X + 14, Y0 + 26, "拿新容器去发", L.WHITE, 14, weight="bold")
s.text(C3X + 14, Y0 + 45, "__tcp_transmit_skb", BLUET, 11.5)
s.text(C3X + 14, Y0 + 63, "传进来的是发送队列里的底稿 oskb", L.GREY, 11.5)
s.flow(f"M {C2X + C2W} {mid2} H {C3X - 2}", color="blue", sw=2.6)

RX0, RW0, RH = C3X + 12, C3W - 24, 98
RYS = [192, 300, 408]
FX = RX0 + 296          # 右侧函数名的起点
for i, ry in enumerate(RYS):
    midy = ry + RH / 2
    if i == 0:      # 灰蓝：skb_cloned -> pskb_copy
        s.raw(f'<rect x="{RX0}" y="{ry}" width="{RW0}" height="{RH}" rx="9" fill="#0a0c10" fill-opacity="0.38" stroke="#5c6675" stroke-width="1.2"/>')
        s.text(RX0 + 12, ry + 24, "底稿的数据区已被别人共用着", L.WHITE, 12.5, weight="bold")
        s.text(RX0 + 12, ry + 42, "skb_cloned", "#a8b3c2", 11.5)
        s.text(RX0 + 12, ry + 62, "N 步里 __pskb_copy_fclone", L.GREY, 11.5)
        s.text(RX0 + 12, ry + 78, "0 次（两种内核各三遍）", L.GREY, 11.5)
        s.flow(f"M {RX0 + 262} {midy} H {FX - 6}", color="w", sw=2.2)
        s.text(FX, midy - 3, "pskb_copy", "#c4cedc", 12, weight="bold")
        s.text(FX, midy + 15, "几乎走不到", L.GREY, 11.5)
        s.flow(f"M {RX0 + RW0} {midy} H 976 V 252 H 994", color="w", sw=2.2)
    elif i == 1:    # 红：这次改的
        s.raw(f'<rect x="{RX0 - 4}" y="{ry - 4}" width="{RW0 + 8}" height="{RH + 8}" rx="12" fill="{REDB}" fill-opacity="0.22"/>')
        s.raw(f'<rect x="{RX0}" y="{ry}" width="{RW0}" height="{RH}" rx="9" fill="#5f1e1e" stroke="{REDB}" stroke-width="3.2"/>')
        s.text(RX0 + 12, ry + 28, "不是初始网络命名空间", "#ffffff", 13, weight="bold")
        s.text(RX0 + 12, ry + 50, "改的判断：为假就走这一支", REDT, 12, weight="bold")
        s.text(RX0 + 12, ry + 70, "net_eq(sock_net(sk), &init_net)", REDT, 11.5)
        s.tag(RX0 + RW0 - 8, ry, "这次改的", "del")
        s.flow(f"M {RX0 + 262} {midy} H {FX - 6}", color="red", sw=3)
        s.text(FX, midy - 3, "skb_copy", REDT, 12, weight="bold")
        s.text(FX, midy + 15, "整份拷贝", REDT, 11.5)
        s.flow(f"M {RX0 + RW0} {midy} H 958 V 272 H 994", color="red", sw=3)
    else:           # 蓝：默认克隆
        s.raw(f'<rect x="{RX0}" y="{ry}" width="{RW0}" height="{RH}" rx="9" fill="url(#g-blue)" stroke="{L.EDGE["blue"]}" stroke-width="1.3"/>')
        s.text(RX0 + 12, ry + 28, "否则", L.WHITE, 13, weight="bold")
        s.text(RX0 + 12, ry + 50, "默认就是克隆", L.GREY, 12)
        s.flow(f"M {RX0 + 262} {midy} H {FX - 6}", color="blue", sw=2.6)
        s.text(FX, midy - 3, "skb_clone", BLUET, 12, weight="bold")
        s.text(FX, midy + 15, "只分配一个头", L.GREY, 11.5)
        s.text(FX, midy + 31, "数据区共用", L.GREY, 11.5)
        s.flow(f"M {RX0 + RW0} {midy} H 970 V 290 H 994", color="blue", sw=2.6)

# ---- 第四列 ----
C4X, C4W = 996, 174
rect(C4X, Y0, C4W, 182, "green")
s.text(C4X + 14, Y0 + 26, "副本（新容器）", L.WHITE, 14, weight="bold")
s.text(C4X + 14, Y0 + 50, "交给下面去发", GRT, 12.5, weight="bold")
s.text(C4X + 14, Y0 + 90, "加 TCP 头、算校验和，", L.GREY, 11.5)
s.text(C4X + 14, Y0 + 106, "都在副本上做", L.GREY, 11.5)

PY, PH = 322, 188
rect(C4X, PY, C4W, PH, "purple")
s.text(C4X + 14, PY + 25, "底稿", L.WHITE, 14, weight="bold")
s.text(C4X + 14, PY + 44, "发送队列", L.GREY, 11.5)
s.text(C4X + 14, PY + 60, "sk_write_queue", PUT, 11.5)
s.slots(C4X + 124, PY + 49, "pp.", 12, 3)
s.flow(f"M {C4X + 28} {PY + 70} V {PY + 108}", color="purple", sw=2.4)
s.text(C4X + 40, PY + 84, "tcp_event_", PUT, 11.5)
s.text(C4X + 40, PY + 99, "new_data_sent", PUT, 11.5)
s.text(C4X + 14, PY + 128, "重发队列", L.GREY, 11.5)
s.text(C4X + 14, PY + 144, "tcp_rtx_queue", PUT, 11.5)
s.slots(C4X + 124, PY + 133, "pp.", 12, 3)
s.text(C4X + 14, PY + 172, "等确认才删", ORT, 13, weight="bold")
# 稍后才发生：发完以后底稿挪队列（灰虚线）
s.flow(f"M {C3X + C3W} 490 H {C4X - 2}", color="d", sw=2.2, dash="7,5")
s.text(C3X + C3W + 5, 483, "发完以后", L.GREY, 11.5)

# ============================ 下半 ============================
LOW = TOP + 442 + 14
s.panel(20, LOW, 1160, 296, "下半：三个函数各拷什么（上一排是原来的容器，下一排是新的）", strong=True)
DY = LOW + 40
DW, DH = 360, 206
DXS = [32, 420, 808]


def hbox(x, y, w, h, color, text, tcol=None, size=12, dash=None):
    ds = f' stroke-dasharray="{dash}"' if dash else ""
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="7" fill="url(#g-{color})" stroke="{L.EDGE[color]}" stroke-width="1.2"{ds}/>')
    if text:
        s.text(x + w / 2, y + h / 2 + 4.5, text, tcol or L.WHITE, size, "middle", "bold")


def dia(x0, kind):
    s.raw(f'<rect x="{x0}" y="{DY}" width="{DW}" height="{DH}" rx="12" fill="#ffffff" fill-opacity="0.035" '
          f'stroke="#ffffff" stroke-opacity="0.2" stroke-width="1.2"/>')
    name = {"clone": "skb_clone", "pskb": "pskb_copy", "copy": "skb_copy"}[kind]
    tcol = {"clone": BLUET, "pskb": "#c4cedc", "copy": REDT}[kind]
    s.text(x0 + 14, DY + 24, name, tcol, 14, weight="bold")
    if kind == "clone":
        s.text(x0 + DW - 14, DY + 24, "现在用的", L.GREY, 11.5, "end")
    if kind == "copy":
        s.tag(x0 + DW - 8, DY, "这次换成的", "del")
    r1, r2 = DY + 46, DY + 106
    # 原来的容器：一个头 + 一块线性区 + 页
    hbox(x0 + 12, r1, 84, 32, "purple", "底稿的头", PUT)
    s.flow(f"M {x0 + 96} {r1 + 16} H {x0 + 138}", color="w", sw=1.8)
    s.raw(f'<rect x="{x0 + 140}" y="{r1}" width="72" height="32" rx="7" fill="#ffffff" fill-opacity="0.06" '
          f'stroke="{L.EDGE["blue"]}" stroke-width="1.3"/>')
    s.raw(f'<rect x="{x0 + 144}" y="{r1 + 4}" width="14" height="24" rx="3" fill="{L.EDGE["blue"]}" fill-opacity="0.45"/>')
    s.text(x0 + 186, r1 + 20, "线性区", BLUET, 11.5, "middle")
    s.text(x0 + 140, r1 + 48, "几乎是空的", L.GREY, 11.5)
    s.text(x0 + 228, r1 - 6, "页 frags[]", ORT, 11.5, weight="bold")
    s.flow(f"M {x0 + 212} {r1 + 16} H {x0 + 226}", color="w", sw=1.4, head=False)
    for k in range(3):
        px = x0 + 228 + k * 40
        s.raw(f'<rect x="{px}" y="{r1}" width="34" height="32" rx="5" fill="url(#g-blue)" stroke="{L.EDGE["blue"]}" stroke-width="1.2"/>')
        for q in range(3):
            s.raw(f'<line x1="{px + 7}" y1="{r1 + 9 + q * 7}" x2="{px + 27}" y2="{r1 + 9 + q * 7}" stroke="{BLUET}" stroke-opacity="0.6" stroke-width="1.6"/>')
    # 新容器
    hbox(x0 + 12, r2, 84, 32, "green", "新头", GRT)
    if kind == "clone":
        s.flow(f"M {x0 + 96} {r2 + 10} H {x0 + 204} V {r1 + 34}", color="green", sw=2.2)
        s.flow(f"M {x0 + 96} {r2 + 24} H {x0 + 245} V {r1 + 34}", color="green", sw=2.2)
        s.text(x0 + 262, r2 + 22, "dataref 加 1", ORT, 12, weight="bold")
        lines = [("white", "新头指向同一块线性区和同一批页"), ("green", "数据一个字节不拷")]
    elif kind == "pskb":
        s.flow(f"M {x0 + 96} {r2 + 16} H {x0 + 138}", color="green", sw=2.2)
        s.raw(f'<rect x="{x0 + 140}" y="{r2}" width="72" height="32" rx="7" fill="url(#g-green)" stroke="{L.EDGE["green"]}" stroke-width="1.3"/>')
        s.text(x0 + 176, r2 + 20, "新线性区", GRT, 11.5, "middle")
        s.flow(f"M {x0 + 212} {r2 + 16} H {x0 + 245} V {r1 + 34}", color="green", sw=2.2)
        s.text(x0 + 262, r2 + 22, "每页引用加 1", ORT, 12, weight="bold")
        lines = [("white", "新头加一块新线性区，拷线性区里那点内容"), ("white", "页还是同一批，给每页引用加 1"),
                 ("green", "页里的数据不拷")]
    else:
        s.flow(f"M {x0 + 96} {r2 + 16} H {x0 + 138}", color="red", sw=2.6)
        s.raw(f'<rect x="{x0 + 140}" y="{r2}" width="202" height="32" rx="7" fill="url(#g-red)" stroke="{REDB}" stroke-width="2"/>')
        s.text(x0 + 241, r2 + 21, "新线性区：装下全部数据", REDT, 12, "middle", "bold")
        lines = [("white", "新头加一块装得下全部数据的新线性区"), ("white", "页里的数据全拷进来，data_len 是 0"),
                 ("red", "和原来的容器什么也不共用")]
    ty = DY + 162
    for col, t in lines:
        c = {"white": L.GREY, "green": GRT, "red": REDT}[col]
        wt = "bold" if col != "white" else None
        if "data_len" in t:
            a, b = t.split("data_len")
            s.text(x0 + 14, ty, a, c, 12)
            xa = x0 + 14 + L.tw(a, 12)
            s.text(xa, ty, "data_len", ORT, 12, weight="bold")
            s.text(xa + L.tw("data_len", 12), ty, b, c, 12)
        else:
            s.text(x0 + 14, ty, t, c, 12, weight=wt)
        ty += 17


for x0, k in zip(DXS, ["clone", "pskb", "copy"]):
    dia(x0, k)

by = DY + DH + 22
s.text(40, by, "C1·发包带上指纹：底稿留到确认回来，", L.GREY, 12)
s.text(40, by + 17, "所以发的是第二个容器。", L.GREY, 12)
s.text(1160, by, "C7·进程不一定在场：数据在 tcp_sendmsg_locked 里拷进", L.GREY, 12, "end")
s.text(1160, by + 17, "内核自己的页，进程退了底稿还在。", L.GREY, 12, "end")

s.save("05-03-skb-path.svg")
