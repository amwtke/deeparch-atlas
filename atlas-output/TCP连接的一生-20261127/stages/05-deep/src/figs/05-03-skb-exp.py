#!/usr/bin/env python3
"""pics/05-03-skb-exp.svg：§7 实验，同样的传输，底稿和副本共用数据与否（没改的内核对改过的内核）。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "05-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

W, H = 1200, 1124
s = L.Fig(W, H, "§7 实验：同样的传输，底稿和副本共用数据与否",
          "上下两栏对着看，同一样东西画在同一个位置；上栏没改的内核 7.0.0-lab00，下栏改过的内核 7.0.0-lab03")

REDB, REDT = "#e05050", "#ff8888"
BLUE, BLUET = L.EDGE["blue"], L.LIGHT["blue"]
ORT, GRT, PUT = L.LIGHT["orange"], L.LIGHT["green"], L.LIGHT["purple"]
GREY, DIMT = L.GREY, "#8a95a5"
BASEV = "#c4cedc"

BAND_H = 424
B1 = 84
CMP_H = 78
B2 = B1 + BAND_H + CMP_H + 8
BOX_Y, BOX_H = 10, 152
CX, CW = 135, 400
RX, RW = 645, 190
SX, SW = 945, 235
PAN_Y = BOX_Y + BOX_H + 12
PAN_H = 244
PANS = [("T", 30, 268), ("N", 310, 262), ("A", 584, 312), ("K", 908, 262)]


def frame(x, y, w, h, name):
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="#ffffff" fill-opacity="0.035" '
          f'stroke="#ffffff" stroke-opacity="0.2" stroke-width="1.2"/>')
    s.text(x + 14, y + 22, name, GREY, 13, weight="bold")


def card(x, y, w, h, color, rx=10):
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="url(#g-{color})" '
          f'stroke="{L.EDGE[color]}" stroke-width="1.3"/>')


def vr(px, pw, y, label, val, unit="", hot=False, small=None, vcol=None):
    """一行：左边名称（和范围），右边数（热的大一号、红色）。"""
    s.text(px + 14, y, label, GREY, 12)
    if small:
        s.text(px + 14 + L.tw(label, 12) + 6, y, small, DIMT, 11.5)
    xr = px + pw - 14
    if unit:
        s.text(xr, y, unit, GREY, 12, "end")
        xr -= L.tw(unit, 12) + 4
    s.text(xr, y, val, vcol or (REDT if hot else BASEV), 18 if hot else 15, "end", "bold")


def panel(px, pw, py, letter, title, subs, mod):
    s.raw(f'<rect x="{px}" y="{py}" width="{pw}" height="{PAN_H}" rx="12" fill="#ffffff" fill-opacity="0.04" '
          f'stroke="{REDB if mod else "#ffffff"}" stroke-opacity="{0.28 if mod else 0.16}" stroke-width="1.1"/>')
    s.badge(px + 22, py + 22, letter, "orange", r=11)
    s.text(px + 40, py + 27, title, L.WHITE, 13, weight="bold")
    for i, t in enumerate(subs):
        s.text(px + 14, py + 46 + i * 15, t, DIMT, 11.5)


def band(b, kind):
    base = kind == "base"
    by = b + BOX_Y
    ecol = BLUE if base else REDB
    s.raw(f'<rect x="20" y="{b}" width="1160" height="{BAND_H}" rx="14" fill="#ffffff" fill-opacity="0.028"/>')
    s.raw(f'<rect x="20" y="{b + 14}" width="5" height="{BAND_H - 28}" rx="2.5" fill="{ecol}"/>')
    s.text(38, by + 30, "没改的内核" if base else "改过的内核", L.WHITE, 15, weight="bold")
    s.text(38, by + 52, "7.0.0-lab00" if base else "7.0.0-lab03", BLUET if base else REDT, 12.5, weight="bold")
    frame(CX, by, CW, BOX_H, "client")
    frame(RX, by, RW, BOX_H, "router")
    frame(SX, by, SW, BOX_H, "server")
    my = by + 117
    # ---- 链路（两栏一样，调暗） ----
    with s.dim(0.62):
        s.flow(f"M {CX + CW - 12} {my} H {RX - 2}", "blue", sw=4.5)
        s.flow(f"M {RX + RW + 2} {my} H {SX + 14}", "blue", sw=4.5)
        s.text((CX + CW + RX) / 2 - 6, my - 10, "10.0.1.2", GREY, 12, "middle")
        s.text((RX + RW + SX) / 2, my - 10, "10.0.2.2", GREY, 12, "middle")
        s.text((RX + RW + SX) / 2, my + 22, "端口 9000", GREY, 12, "middle")
        # router：只转发
        s.text(RX + RW / 2, by + 56, "只做转发", L.WHITE, 13, "middle", "bold")
        s.text(RX + RW / 2, by + 76, "路上不加延迟、", GREY, 12, "middle")
        s.text(RX + RW / 2, by + 93, "不加丢包、不限速", GREY, 12, "middle")
        s.flow(f"M {RX + 12} {my} H {RX + RW - 12}", "d", sw=2, dash="6,4")
        # client：发送程序
        px, py, pw, ph = CX + 12, by + 34, 150, 84
        card(px, py, pw, ph, "blue")
        s.text(px + 12, py + 24, "发送程序", L.WHITE, 14, weight="bold")
        s.text(px + 12, py + 46, "每次交 1 MiB", GREY, 12)
        s.text(px + 12, py + 64, "钉在 CPU 0", GREY, 12)
        s.flow(f"M {px + pw} {py + 24} H {CX + 174}", "blue", sw=2.4)
        # server：接收程序
        sx = SX + 12
        card(sx, by + 34, SW - 24, 98, "blue")
        s.text(sx + 12, by + 58, "接收程序", L.WHITE, 14, weight="bold")
        s.text(sx + 12, by + 79, "每次读 1 MiB，钉在 CPU 2", GREY, 11.5)
        s.text(sx + 12, by + 96, "读到连接结束，", GREY, 12)
        s.text(sx + 12, by + 113, "回一个字节", GREY, 12)
    # ---- client：底稿 和 副本（两栏的区别） ----
    qx, qw = CX + 176, 212
    card(qx, by + 34, qw, 46, "purple")
    s.text(qx + 12, by + 55, "发送队列：底稿", L.WHITE, 12.5, weight="bold")
    s.slots(qx + 12, by + 62, "ppp", 11, 3)
    card(qx, by + 100, qw, 34, "green")
    s.text(qx + 12, by + 121, "副本：发出去的", GRT, 12.5, weight="bold")
    lx = qx + 30
    if base:
        s.flow(f"M {lx} {by + 81} V {by + 99}", "blue", sw=4, head=False)
        s.text(lx + 12, by + 94, "共用同一块数据", BLUET, 12, weight="bold")
    else:
        s.flow(f"M {lx} {by + 81} V {by + 86}", "red", sw=3.2, head=False)
        s.flow(f"M {lx} {by + 94} V {by + 99}", "red", sw=3.2, head=False)
        s.raw(f'<path d="M{lx - 5},{by + 85} L{lx + 5},{by + 95}M{lx + 5},{by + 85} L{lx - 5},{by + 95}" '
              f'stroke="{REDB}" stroke-width="2" stroke-linecap="round"/>')
        s.text(lx + 12, by + 94, "各自一份数据", REDT, 12, weight="bold")
        s.slots(qx + 156, by + 111, "rrr", 11, 3)
    # ---- 四块面板 ----
    py = b + PAN_Y
    mod = not base
    # T 步
    px, pw = PANS[0][1], PANS[0][2]
    panel(px, pw, py, "T", "T 步：传 16 GiB", ["三遍，每遍传 3 次，不开跟踪", "9 个值：中位数（最小~最大）"], mod)
    rows = [("用时", "(0.99~1.20)", "1.05", "(2.19~2.45)", "2.26", "秒"),
            ("吞吐", "(115~139)", "131", "(56.0~62.8)", "60.8", "Gbit/s"),
            ("整机 CPU 忙", "(1.90~2.25)", "1.99", "(3.47~3.79)", "3.60", "秒"),
            ("其中系统态", "(1.50~1.80)", "1.59", "(2.45~2.65)", "2.55", "秒"),
            ("其中软中断", "(0.30~0.38)", "0.35", "(0.82~0.99)", "0.89", "秒"),
            ("发送进程系统态", "(0.97~1.19)", "1.03", "(2.17~2.35)", "2.24", "秒")]
    y = py + 84
    for lab, rb, vb, rm, vm, un in rows:
        if base:
            vr(px, pw, y, lab, vb, un, False, rb)
        else:
            vr(px, pw, y, lab, vm, un, True, rm)
        y += 21
    if mod:
        s.text(px + 14, py + 220, "两个范围不重叠，中位数之比约 2.2。", ORT, 11.5)
        s.text(px + 14, py + 235, "用时和 CPU 只看量级和范围（§2.5）", DIMT, 11.5)
    else:
        s.text(px + 14, py + 220, "两台实验机有时同时在跑，", DIMT, 11.5)
        s.text(px + 14, py + 235, "时间类的数只能看量级和范围", DIMT, 11.5)
    # N 步
    px, pw = PANS[1][1], PANS[1][2]
    panel(px, pw, py, "N", "N 步：传 512 MiB", ["bpftrace 数拷贝函数的调用次数", "三遍各一个数"], mod)
    items = [("skb_clone 次数", "8723 / 8712 / 8721", "1 / 0 / 0"),
             ("skb_copy 次数", "0 / 0 / 0", "8819 / 8848 / 9046"),
             ("__pskb_copy_fclone 次数", "0 / 0 / 0", "0 / 0 / 0"),
             ("平均每个容器带的字节", "61546 / 61624 / 61560", "60869 / 60677 / 59348")]
    y = py + 80
    for i, (lab, vb, vm) in enumerate(items):
        s.text(px + 14, y, lab, GREY, 12)
        hot = mod and i != 2
        val = vm if mod else vb
        s.text(px + pw - 14, y + 19, val, REDT if hot else (BASEV if not mod else "#8a95a5"), 17 if hot else 14, "end", "bold")
        y += 40
    # A 步
    px, pw = PANS[2][1], PANS[2][2]
    panel(px, pw, py, "A", "A 步：传 512 MiB", ["bpftrace 数 4096 字节以上的内核", "内存分配，只算来自 __alloc_skb 的"], mod)
    y = py + 84
    s.text(px + 14, y, "分配次数", GREY, 12)
    s.text(px + pw - 14, y, "8791 / 8808 / 8822" if mod else "88 / 80 / 88", REDT if mod else BASEV, 17 if mod else 14, "end", "bold")
    y += 26
    s.text(px + 14, y, "申请字节", GREY, 12)
    vals = ["1077055488", "1069408256", "1057357824"] if mod else ["360448", "327680", "360448"]
    for k, v in enumerate(vals):
        s.text(px + pw - 14 - L.tw("字节", 12) - 4, y + k * 19, v, REDT if mod else BASEV, 16 if mod else 14, "end", "bold")
        s.text(px + pw - 14, y + k * 19, "字节", GREY, 12, "end")
    if mod:
        s.text(px + 14, py + 178, "约是发送量的 2 倍", REDT, 14, weight="bold")
        s.text(px + 14, py + 194, "发送量 536870912 字节，1.97~2.01 倍", GREY, 11.5)
        s.text(px + 14, py + 220, "平均每次约 12 万字节，没有看分布", DIMT, 11.5)
    else:
        s.text(px + 14, py + 220, "这 88 次的来源没有查", DIMT, 11.5)
    # K 步
    px, pw = PANS[3][1], PANS[3][2]
    panel(px, pw, py, "K", "K 步：传 128 MiB", ["取 skb_copy 的调用栈"], mod)
    if base:
        s.text(px + 14, py + 84, "skb_copy", DIMT, 12)
        s.text(px + 14, py + 112, "一次都没有", "#c4cedc", 18, weight="bold")
        s.text(px + 14, py + 220, "日志里只有 Attached 1 probe", DIMT, 11.5)
    else:
        stack = ["skb_copy", "← __tcp_transmit_skb", "← tcp_write_xmit", "← tcp_push_one", "← tcp_sendmsg_locked"]
        for i, t in enumerate(stack):
            s.text(px + 14, py + 78 + i * 15, t, REDT if i == 0 else GREY, 11.5, weight="bold" if i == 0 else None)
        s.text(px + 14, py + 170, "最多的一条：", GREY, 12)
        xx = px + 14 + L.tw("最多的一条：", 12) + 4
        s.text(xx, py + 172, "1502", REDT, 20, weight="bold")
        s.text(xx + L.tw("1502", 20) + 4, py + 172, "次", GREY, 12)
        s.text(px + 14, py + 205, "每条栈都经过 __tcp_transmit_skb、", DIMT, 11.5)
        s.text(px + 14, py + 220, "tcp_write_xmit；有一条是 tcp_connect", DIMT, 11.5)


band(B1, "base")
band(B2, "mod")

# ---------------- 对比带 ----------------
sy = B1 + BAND_H + 4
s.raw(f'<rect x="20" y="{sy}" width="1160" height="{CMP_H}" rx="12" fill="#ffffff" fill-opacity="0.07" stroke="#ffffff" stroke-opacity="0.18"/>')
s.text(38, sy + 30, "两栏对比", L.WHITE, 14, weight="bold")


def seg(x, y, parts):
    for txt, col, sz, wt in parts:
        s.text(x, y, txt, col, sz, weight=wt)
        x += L.tw(txt, sz) + 3
    return x


col_y1, col_y2 = sy + 30, sy + 58
s.text(150, col_y1 - 6, "用时（T 步，中位数）", GREY, 11.5)
seg(150, col_y2, [("1.05", BLUET, 17, "bold"), ("对", GREY, 12, None), ("2.26", REDT, 17, "bold"), ("秒", GREY, 12, None)])
s.text(380, col_y1 - 6, "拷贝函数调用次数（N 步，三遍）", GREY, 11.5)
seg(380, col_y2, [("skb_clone 约", GREY, 12, None), ("8700", BLUET, 17, "bold"), ("次 对", GREY, 12, None),
                  ("skb_copy 约", GREY, 12, None), ("8800 到 9050", REDT, 17, "bold"), ("次", GREY, 12, None)])
s.text(870, col_y1 - 6, "大分配（A 步，三遍）", GREY, 11.5)
seg(870, col_y2, [("约", GREY, 12, None), ("88", BLUET, 17, "bold"), ("次 对 约", GREY, 12, None), ("8800", REDT, 17, "bold"), ("次", GREY, 12, None)])

# ---------------- 最下面 ----------------
ey = B2 + BAND_H + 34
s.text(40, ey, "说明了什么", L.WHITE, 13, weight="bold")
for i, ln in enumerate(L.wrap("没改的内核里底稿和副本共用数据，传 16 GiB 用 1.05 秒；改过的内核每次发送整份拷贝，用 2.26 秒。用时为什么变长，没有查清。", 13, 290)):
    s.text(40, ey + 22 + i * 19, ln, L.WHITE if i < 9 else GREY, 13)
s.text(380, ey, "没有量到的", L.WHITE, 13, weight="bold")
notes = ["用时变长有多少是拷贝本身、多少是大块分配，没有分开量，原因没有查清。",
         "路上有丢包和延迟时的重发路径，真网卡拆包，机器跑了很久以后的大块分配失败，都没有测。",
         "所有发包的都是正常的程序和正常的连接，没有自己造包、改包。"]
cx = [380, 640, 900]
for k, t in enumerate(notes):
    for i, ln in enumerate(L.wrap(t, 11.5, 250)):
        s.text(cx[k], ey + 22 + i * 16, ln, GREY, 11.5)

s.save("05-03-skb-exp.svg")
