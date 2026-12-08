#!/usr/bin/env python3
"""pics/05-07-fastrexmit-exp.svg：§11 实验，丢了包以后两种内核怎么补（没改的内核对改过的内核）。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "05-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

W, H = 1200, 1166
s = L.Fig(W, H, "§11 实验：丢了包以后，两种内核怎么补",
          "上栏没改的内核 7.0.0-lab00，下栏改过的内核 7.0.0-lab07，同一样东西画在同一个位置；数是两遍的值，用 / 隔开，第 1 遍在前")

REDB, REDT = "#e05050", "#ff8888"
BLUE, BLUET = L.EDGE["blue"], L.LIGHT["blue"]
ORB, ORT = L.EDGE["orange"], L.LIGHT["orange"]
PURT = L.LIGHT["purple"]
GREENT = L.LIGHT["green"]

BAND_H = 404
B1 = 84
B2 = B1 + BAND_H + 56
BOX_Y, BOX_H = 10, 232
CX, CW = 125, 510      # client 框
RX, RW = 705, 190      # router 框
SX, SW = 965, 215      # server 框
LANE = BOX_Y + BOX_H + 4
PX, PW, PH_ = CX + 10, 160, 88          # client 程序卡片
KX, KW, KH = CX + 180, 320, 158         # client 计数卡片
ER3R, ER0R = 236, 316                   # 计数卡片里两列的右端（相对卡片左边）


def frame(x, y, w, h, name):
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="#ffffff" fill-opacity="0.035" '
          f'stroke="#ffffff" stroke-opacity="0.2" stroke-width="1.2"/>')
    s.text(x + 14, y + 22, name, L.GREY, 13, weight="bold")


def pcard(x, y, w, h, title, lines):
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="url(#g-blue)" stroke="{BLUE}" stroke-width="1.3"/>')
    s.text(x + 12, y + 24, title, L.WHITE, 14, weight="bold")
    for i, ln in enumerate(lines):
        s.text(x + 12, y + 44 + i * 16, ln, L.GREY, 12)


def band(b, kind):
    base = kind == "base"
    by = b + BOX_Y
    ecol = BLUE if base else REDB
    s.raw(f'<rect x="20" y="{b}" width="1160" height="{BAND_H}" rx="14" fill="#ffffff" fill-opacity="0.028"/>')
    s.raw(f'<rect x="20" y="{b + 14}" width="5" height="{BAND_H - 28}" rx="2.5" fill="{ecol}"/>')
    s.text(36, by + 30, "没改的内核" if base else "改过的内核", L.WHITE, 15, weight="bold")
    s.text(36, by + 52, "7.0.0-lab00" if base else "7.0.0-lab07", BLUET if base else REDT, 12, weight="bold")
    frame(CX, by, CW, BOX_H, "client")
    frame(RX, by, RW, BOX_H, "router")
    frame(SX, by, SW, BOX_H, "server")

    # ---- 连线（两栏一样，调暗） ----
    my = by + 112
    with s.dim(0.6):
        s.raw(f'<line x1="{CX + CW}" y1="{my}" x2="{RX}" y2="{my}" stroke="#8a95a5" stroke-width="5" stroke-linecap="round"/>')
        s.raw(f'<line x1="{RX + RW}" y1="{my}" x2="{SX}" y2="{my}" stroke="#8a95a5" stroke-width="5" stroke-linecap="round"/>')
        s.text((CX + CW + RX) / 2, my - 22, "10.0.1.2", L.GREY, 12, "middle")
        s.text((RX + RW + SX) / 2, my - 22, "10.0.2.2", L.GREY, 12, "middle")
        s.text((RX + RW + SX) / 2, my + 46, "端口 9000", L.GREY, 12, "middle")
    # 路由器到 server 这一段：丢 123 个（两栏一样）
    mx = (RX + RW + SX) / 2
    s.raw(f'<path d="M{mx - 8},{my - 8} L{mx + 8},{my + 8} M{mx + 8},{my - 8} L{mx - 8},{my + 8}" stroke="{REDB}" stroke-width="3.2" stroke-linecap="round"/>')
    s.text(mx, my + 26, "丢 123 个", REDT, 12, "middle", "bold")

    # ---- client：程序（两栏一样，调暗）----
    py = by + 34
    with s.dim(0.62):
        pcard(PX, py, PW, PH_, "传文件的小程序", ["发送端，传", "20971520 字节，传完", "等 server 回一个字节"])
        s.text(PX + 4, py + PH_ + 20, "RetransSegs", L.GREY, 12)
        s.text(PX + 4 + L.tw("RetransSegs", 12) + 8, py + PH_ + 20, "123", L.WHITE, 14, weight="bold")
    # ss 样本里最大的 rto、cwnd（不一样，亮色）
    ty = py + PH_ + 40
    s.text(PX + 4, ty, "ss 样本里最大的", L.GREY, 11.5)
    rto, cwnd = ("224 到 225", "17 到 23") if base else ("448 到 450", "30 到 44")
    hc = BLUET if base else REDT
    s.text(PX + 4, ty + 18, "rto", L.GREY, 12)
    s.text(PX + 34, ty + 18, rto, hc, 15, weight="bold")
    s.text(PX + 34 + L.tw(rto, 15) + 4, ty + 18, "毫秒", L.GREY, 12)
    s.text(PX + 4, ty + 36, "cwnd", L.GREY, 12)
    s.text(PX + 42, ty + 36, cwnd, hc, 15, weight="bold")
    s.text(PX + 42 + L.tw(cwnd, 15) + 4, ty + 36, "个包", L.GREY, 12)

    # ---- client：计数卡片 ----
    kx, ky = KX, by + 34
    s.raw(f'<rect x="{kx}" y="{ky}" width="{KW}" height="{KH}" rx="11" fill="url(#g-orange)" stroke="{ORB}" stroke-width="1.6" filter="url(#sh)"/>')
    s.text(kx + 12, ky + 22, "client 一侧的计数", L.WHITE, 14, weight="bold")
    s.text(kx + ER3R, ky + 40, "er3", L.GREY, 11.5, "end")
    s.text(kx + ER0R, ky + 40, "er0", L.GREY, 11.5, "end")
    DIMC = "#8a95a5"
    if base:
        rows = [("TCPFastRetrans", "123 / 123", "123 / 123", BLUET),
                ("TCPSackRecovery", "109 / 112", "110 / 110", BLUET),
                ("TCPTimeouts", "0", "0", DIMC),
                ("TCPSlowStartRetrans", "0", "0", DIMC),
                ("TCPLossProbes", "0", "0", DIMC)]
    else:
        rows = [("TCPFastRetrans", "0 / 0", "0 / 0", REDT),
                ("TCPSackRecovery", "0", "0", REDT),
                ("TCPTimeouts", "78 / 79", "75 / 76", ORT),
                ("TCPSlowStartRetrans", "45 / 44", "48 / 47", ORT),
                ("TCPLossProbes", "0", "0", DIMC)]
    for i, (nm, a, c, col) in enumerate(rows):
        yy = ky + 62 + i * 22
        hot = col != DIMC
        s.text(kx + 12, yy, nm, L.WHITE if hot else DIMC, 11.5)
        s.text(kx + ER3R, yy + (1 if hot else 0), a, col, 16 if hot else 13, "end", "bold" if hot else None)
        s.text(kx + ER0R, yy, c, col, 13, "end", "bold" if hot else None)

    # ---- 用时（client 框底）----
    uy = by + BOX_H - 9
    x = CX + 14
    s.text(x, uy, "用时", L.GREY, 12)
    x += 36
    vals = [("er3", "26.763 / 26.873", "35.482 / 36.299"), ("er0", "26.140 / 26.769", "36.660 / 36.239")]
    for lab, a, c in vals:
        v = a if base else c
        s.text(x, uy, lab, L.GREY, 12)
        x += L.tw(lab, 12) + 6
        s.text(x, uy, v, BLUET if base else REDT, 15, weight="bold")
        x += L.tw(v, 15) + 4
        s.text(x, uy, "秒", L.GREY, 12)
        x += 12 + 22

    # ---- router（两栏一样，调暗）----
    rx = RX + RW / 2
    with s.dim(0.7):
        s.text(rx, by + 52, "两个出口各加", L.GREY, 12, "middle")
        s.text(rx, by + 76, "10 毫秒延迟", L.WHITE, 16, "middle", "bold")
        s.text(rx, by + 96, "来回约 20 毫秒", L.GREY, 12, "middle")
        s.text(rx, by + 128, "连接建好后，往 server", L.GREY, 12, "middle")
        s.text(rx, by + 146, "一侧的出口再加", L.GREY, 12, "middle")
        s.text(rx, by + 170, "1% 随机丢包", L.WHITE, 16, "middle", "bold")
        s.text(rx, by + 188, "（netem，seed 7）", L.GREY, 11.5, "middle")
        s.text(rx, by + 214, "丢包数 123", REDT, 15, "middle", "bold")

    # ---- server（两栏一样）----
    sx = SX + 12
    with s.dim(0.62):
        pcard(sx, by + 34, SW - 24, 96, "传文件的小程序", ["接收端，读到对方", "关闭，回一个字节"])
    s.raw(f'<circle cx="{sx + 8}" cy="{by + 162}" r="6" fill="{L.EDGE["green"]}"/>')
    s.text(sx + 22, by + 167, "传完", GREENT, 15, weight="bold")
    s.text(sx + 22 + L.tw("传完", 15) + 8, by + 167, "（四组都传完）", L.GREY, 12)

    # ---- 线上 ----
    y0 = b + LANE
    ly = y0 + 54
    x_from, x_to = 590, 1075
    bot = by + BOX_H
    with s.dim(0.7):
        s.pill(CX, y0 + 6, "线上", "w", w=52)
        # 网卡一个包带一个 MSS
        gx = CX + 70
        s.raw(f'<rect x="{gx}" y="{y0 + 7}" width="20" height="14" rx="3" fill="url(#g-orange)" stroke="{ORB}" stroke-width="1.2"/>')
        s.raw(f'<line x1="{gx + 10}" y1="{y0 + 7}" x2="{gx + 10}" y2="{y0 + 21}" stroke="{ORB}" stroke-width="1"/>')
        s.text(gx + 28, y0 + 19, "client 的网卡每个包只带一个 MSS", L.GREY, 11.5)
        s.text(gx + 28, y0 + 36, "（gso_max_segs 1，日志里读回）", L.GREY, 11.5)
    if base:
        s.flow(f"M {x_from} {bot + 1} V {ly} H {x_to} V {bot + 3}", "blue", sw=7)
        s.text((x_from + x_to) / 2, ly - 14, "丢了的包大多在确认里被发现，当场补上", BLUET, 14, "middle", "bold")
        # 确认：从 server 弧形回 client
        s.flow(f"M {x_to - 20} {ly + 14} Q {(x_from + x_to) / 2} {ly + 66} {x_from + 36} {ly + 14}", "orange", sw=2.6)
        s.text((x_from + x_to) / 2, ly + 62, "确认里写着：后面的收到了，中间缺一段", ORT, 13, "middle", "bold")
        s.text(CX + 14, ly + 62, "TCPTimeouts 0：一次定时器都没到点", L.GREY, 12)
    else:
        s.flow(f"M {x_from} {bot + 1} V {ly} H {x_to} V {bot + 3}", "blue", sw=7)
        bx = 694
        s.raw(f'<rect x="{bx - 6}" y="{ly - 16}" width="12" height="32" rx="3" fill="{REDB}" stroke="#ffb0b0" stroke-width="1.2"/>')
        s.text(bx, ly - 24, "确认里的信息不再标丢（补丁）", REDT, 13, "middle", "bold")
        # 橙色小钟表
        cx0, cy0 = 806, ly - 32
        s.raw(f'<circle cx="{cx0}" cy="{cy0}" r="10" fill="url(#g-orange)" stroke="{ORB}" stroke-width="1.6"/>')
        s.raw(f'<path d="M{cx0},{cy0 - 6} V{cy0} L{cx0 + 5},{cy0 + 3}" fill="none" stroke="{ORT}" stroke-width="1.6" stroke-linecap="round"/>')
        s.text(cx0 + 18, cy0 + 1, "丢了的包等重发定时器到点，约 224 毫秒", ORT, 12.5, weight="bold")
        s.text(cx0 + 18, cy0 + 17, "（用没改的内核的 rto 代替，没有单独量）", L.GREY, 11.5)
        # 下方小字
        s.text(CX + 14, ly + 38, "超时次数加超时之后重发的包数 = 123", L.WHITE, 12.5, weight="bold")
        s.text(CX + 14, ly + 55, "78 加 45，79 加 44，75 加 48，76 加 47（由两个数相加得来）", L.GREY, 11.5)
        s.text(CX + 14, ly + 78, "TCPSpuriousRTOs", L.GREY, 11.5)
        s.text(CX + 14 + 125, ly + 78, "er3 13 / 12，er0 7 / 8", L.WHITE, 12.5, weight="bold")
        s.text(CX + 14, ly + 96, "TCPSackFailures", L.GREY, 11.5)
        s.text(CX + 14 + 125, ly + 96, "er3 78 / 79，er0 74 / 76", L.WHITE, 12.5, weight="bold")
        # 样本小卡片
        qx, qy, qw, qh = 760, ly + 28, 400, 76
        s.raw(f'<rect x="{qx}" y="{qy}" width="{qw}" height="{qh}" rx="10" fill="url(#g-grey)" stroke="{L.EDGE["grey"]}" stroke-width="1.3"/>')
        s.text(qx + 14, qy + 22, "传到第 6 秒的 ss 样本", L.WHITE, 13, weight="bold")
        s.text(qx + 14, qy + 43, "rto:448 backoff:1，cwnd:1", L.GREY, 12.5)
        s.text(qx + 14, qy + 62, "sacked:49，lost:3", L.GREY, 12.5)


band(B1, "base")
band(B2, "mod")

# ---------------- 对比带 ----------------
sy = B1 + BAND_H + 7
s.raw(f'<rect x="20" y="{sy}" width="1160" height="42" rx="12" fill="#ffffff" fill-opacity="0.07" stroke="#ffffff" stroke-opacity="0.18"/>')
s.text(38, sy + 26, "两栏对比", L.WHITE, 14, weight="bold")
x = 130
groups = [("用时", "26 到 27", "秒", "约 36", "秒"),
          ("TCPFastRetrans", "123", "", "0", ""),
          ("TCPTimeouts", "0", "", "75 到 79", ""),
          ("TCPSackRecovery", "109 到 112", "", "0", "")]
for lab, a, ua, b_, ub in groups:
    s.text(x, sy + 26, lab, L.GREY, 12.5)
    x += L.tw(lab, 12.5) + 8
    s.text(x, sy + 27, a, BLUET, 16, weight="bold"); x += L.tw(a, 16) + 3
    if ua:
        s.text(x, sy + 26, ua, L.GREY, 12); x += L.tw(ua, 12) + 3
    s.text(x, sy + 26, "对", L.GREY, 12); x += 12 + 6
    s.text(x, sy + 27, b_, REDT, 16, weight="bold"); x += L.tw(b_, 16) + 3
    if ub:
        s.text(x, sy + 26, ub, L.GREY, 12); x += L.tw(ub, 12) + 3
    x += 30
s.text(1162, sy + 26, "用时多约三分之一", REDT, 12.5, "end", "bold")

# ---------------- 最下面：超时前的试探 ----------------
TY = B2 + BAND_H + 14
TH = 132
s.raw(f'<rect x="20" y="{TY}" width="760" height="{TH}" rx="12" fill="url(#g-purple)" stroke="{L.EDGE["purple"]}" stroke-width="1.5" filter="url(#sh)"/>')
s.text(36, TY + 26, "超时前的试探：改过的内核上另挂一遍探针（只开前 60 秒）", L.WHITE, 14, weight="bold")
# 横条：2749 次里 1383 挂上了
bx0, bw = 36, 500
by0 = TY + 44
frac = 1383 / 2749
s.raw(f'<rect x="{bx0}" y="{by0}" width="{bw}" height="22" rx="4" fill="#ffffff" fill-opacity="0.08" stroke="#ffffff" stroke-opacity="0.25"/>')
s.raw(f'<rect x="{bx0}" y="{by0}" width="{bw * frac:.1f}" height="22" rx="4" fill="{L.LIGHT["purple"]}" fill-opacity="0.85"/>')
s.text(bx0, by0 + 42, "tcp_schedule_loss_probe 被调用", L.GREY, 12)
s.text(bx0 + L.tw("tcp_schedule_loss_probe 被调用", 12) + 8, by0 + 43, "2749", L.WHITE, 17, weight="bold")
s.text(bx0 + L.tw("tcp_schedule_loss_probe 被调用", 12) + 8 + L.tw("2749", 17) + 4, by0 + 42, "次", L.GREY, 12)
s.text(bx0 + 4, by0 + 15, "返回“挂上了”", "#0a0c10", 12, weight="bold")
s.text(bx0 + bw * frac + 8, by0 + 15, "没挂", L.GREY, 12)
s.text(bx0 + 4, by0 + 15, "", L.GREY, 12)
s.text(bx0 + bw + 14, by0 + 15, "1383 次挂上了", L.WHITE, 15, weight="bold")
s.text(bx0 + bw + 14, by0 + 40, "0 次到点发包", GREENT, 15, weight="bold")
s.text(36, TY + TH - 14, "试探定时器挂上了，一次也没到点", ORT, 12.5, weight="bold")
s.text(36 + L.tw("试探定时器挂上了，一次也没到点", 12.5) + 14, TY + TH - 14,
       "（没有 tcp_send_loss_probe 的计数行，按 0 次算；TCPLossProbes 四组都是 0）", L.GREY, 11.5)

# 右下角小字
for i, ln in enumerate(["只有 netem 的随机丢包一种丢法；", "发包的是正常程序和正常连接，", "没有自己造包、改包；", "这套数是 1% 丢包、来回约 20 毫秒、", "传 20 MiB 下的结果。"]):
    s.text(1160, TY + 26 + i * 18, ln, L.GREY, 12, "end")

# 最下面一句
ey = TY + TH + 32
s.text(40, ey, "只拿掉“从确认里标丢”这一步，丢了的包就只能等定时器：超时从 0 次变成 75 到 79 次，用时多约三分之一。", L.WHITE, 13.5)
s.text(1160, ey + 24, "数来自 base-summary.txt、base2-summary.txt、mod-summary.txt、mod2-summary.txt、mod-tlp-probe.txt。", L.GREY, 11.5, "end")

s.save("05-07-fastrexmit-exp.svg")
