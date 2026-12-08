#!/usr/bin/env python3
"""pics/05-04-softirq-exp.svg：§8 实验，灌包 6 秒，CPU 2 上每 1 毫秒醒一次的程序晚醒多久（没改的内核对改过的内核）。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "05-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

W, H = 1200, 1240
s = L.Fig(W, H, "§8 实验：灌包 6 秒，CPU 2 上每 1 毫秒醒一次的程序晚醒多久",
          "上下两栏对着看，同一样东西画在同一个位置；上栏没改的内核 7.0.0-lab00，下栏改过的内核 7.0.0-lab04；"
          "每栏先写 300 条规则，再写 60 条规则")

REDB, REDT = "#e05050", "#ff8888"
BLUE, BLUET = L.EDGE["blue"], L.LIGHT["blue"]
ORT = L.LIGHT["orange"]
GRNT = L.LIGHT["green"]
MUTE = "#8a95a5"

BH = 452
B1 = 84
CMP_Y = B1 + BH + 8
CMP_H = 100
B2 = CMP_Y + CMP_H + 8
BOX_Y, BOX_H = 14, 290
CX, CW = 135, 164
RX, RW = 365, 108
SX, SW = 539, 326
TX, TW = 890, 290


def kv(x, y, label, val, unit, vcol=L.WHITE, vsize=15, lcol=L.GREY, bright=True):
    s.text(x, y, label, lcol, 12)
    x += L.tw(label, 12) + 6
    s.text(x, y, val, vcol, vsize, weight="bold")
    x += L.tw(val, vsize) + 4
    if unit:
        s.text(x, y, unit, lcol, 12)
        x += L.tw(unit, 12)
    return x


def frame(x, y, w, h, name):
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="#ffffff" fill-opacity="0.035" '
          f'stroke="#ffffff" stroke-opacity="0.2" stroke-width="1.2"/>')
    s.text(x + 14, y + 22, name, L.GREY, 13, weight="bold")


def layer(x, y, w, h, color, title, subs, dashed=False, tcol=None):
    if dashed:
        s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" fill="#ffffff" fill-opacity="0.04" stroke="#8a95a5" '
              f'stroke-width="1.5" stroke-dasharray="6,4"/>')
    else:
        s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" fill="url(#g-{color})" stroke="{L.EDGE[color]}" stroke-width="1.3"/>')
    s.text(x + w / 2, y + 17, title, tcol or L.WHITE, 12, "middle", "bold")
    for i, (txt, col) in enumerate(subs):
        s.text(x + w / 2, y + 33 + i * 14.5, txt, col, 11.5, "middle")


def band(b, kind):
    base = kind == "base"
    by = b + BOX_Y
    ecol = BLUE if base else REDB
    s.raw(f'<rect x="20" y="{b}" width="1160" height="{BH}" rx="14" fill="#ffffff" fill-opacity="0.028"/>')
    s.raw(f'<rect x="20" y="{b + 14}" width="5" height="{BH - 28}" rx="2.5" fill="{ecol}"/>')
    s.text(38, by + 30, "没改的内核" if base else "改过的内核", L.WHITE, 15, weight="bold")
    s.text(38, by + 52, "7.0.0-lab00" if base else "7.0.0-lab04", BLUET if base else REDT, 12.5, weight="bold")
    frame(CX, by, CW, BOX_H, "client")
    frame(RX, by, RW, BOX_H, "router")
    frame(SX, by, SW, BOX_H, "server")
    # ---- client：三个 flood（两栏一样，调暗） ----
    with s.dim(0.65):
        for i, cpu in enumerate((0, 1, 3)):
            fx = CX + 8 + i * 52
            s.raw(f'<rect x="{fx}" y="{by + 38}" width="46" height="40" rx="8" fill="url(#g-blue)" stroke="{BLUE}" stroke-width="1.2"/>')
            s.text(fx + 23, by + 63, "flood", L.WHITE, 11.5, "middle", "bold")
            s.text(fx + 23, by + 94, f"CPU {cpu}", L.GREY, 11.5, "middle")
        for i, ln in enumerate(L.wrap("往 server 的 UDP 9000 发 18 字节的小包，各发 6 秒", 12, 142)):
            s.text(CX + 12, by + 124 + i * 17, ln, L.GREY, 12)
    # ---- router（调暗） ----
    with s.dim(0.65):
        for i, ln in enumerate(["转发；", "不加延迟、", "不加丢包、", "不限速"]):
            s.text(RX + RW / 2, by + 90 + i * 19, ln, L.GREY, 12, "middle")
    # ---- 连线 ----
    my = by + 140
    with s.dim(0.7):
        s.flow(f"M {CX + CW + 2} {my} H {RX - 2}", "w", sw=4)
        s.flow(f"M {RX + RW + 2} {my} H {SX - 2}", "w", sw=4)
        s.text((CX + CW + RX) / 2, my - 10, "10.0.1.2", L.GREY, 11.5, "middle")
        s.text((RX + RW + SX) / 2, my - 10, "10.0.2.2", L.GREY, 11.5, "middle")
        s.text((RX + RW + SX) / 2, my + 20, "端口 9000", L.GREY, 11.5, "middle")
    # ---- server：eth0 → CPU 2 竖条 ----
    lx, lw = SX + 104, 118
    ly = by + 50
    qh, sh_, nh, uh, gp = 56, 44, 44, 54, 9
    # eth0
    with s.dim(0.65):
        s.raw(f'<rect x="{SX + 8}" y="{ly}" width="56" height="{qh}" rx="9" fill="url(#g-orange)" stroke="{L.EDGE["orange"]}" stroke-width="1.2"/>')
        s.text(SX + 36, ly + 24, "eth0", L.WHITE, 12, "middle", "bold")
        s.text(SX + 36, ly + 42, "虚拟网卡", L.GREY, 11.5, "middle")
        s.flow(f"M {SX + 66} {ly + qh / 2} H {lx - 2}", "orange", sw=2.4)
        s.text(SX + 36, ly + qh + 18, "RPS 指到", L.LIGHT["orange"], 11.5, "middle")
        s.text(SX + 36, ly + qh + 33, "CPU 2", L.LIGHT["orange"], 11.5, "middle")
    # 竖条背景
    s.raw(f'<rect x="{lx - 6}" y="{ly - 24}" width="{lw + 12}" height="{qh + sh_ + nh + uh + 3 * gp + 34}" rx="10" fill="#ffffff" fill-opacity="0.05" '
          f'stroke="#ffffff" stroke-opacity="0.16"/>')
    s.text(lx + lw / 2, ly - 8, "CPU 2", L.WHITE, 12.5, "middle", "bold")
    # 队列
    with s.dim(0.7):
        s.raw(f'<rect x="{lx}" y="{ly}" width="{lw}" height="{qh}" rx="9" fill="url(#g-purple)" stroke="{L.EDGE["purple"]}" stroke-width="1.3"/>')
        s.text(lx + lw / 2, ly + 15, "收包队列", L.WHITE, 12, "middle", "bold")
        s.slots(lx + 11, ly + 21, "pppppppp", 10, 3)
        s.text(lx + lw / 2, ly + 49, "input_pkt_queue", L.LIGHT["purple"], 11.5, "middle")
    y2 = ly + qh + gp
    s.vl(lx + lw / 2, ly + qh, y2, color="purple", sw=1.8)
    # 软中断（两栏不同）
    if base:
        layer(lx, y2, lw, sh_, "blue", "收包软中断", [("每轮 64 个就返回", BLUET)])
    else:
        layer(lx, y2, lw, sh_, "red", "收包软中断", [("不返回", REDT)], tcol="#ffd0d0")
        s.raw(f'<rect x="{lx - 3}" y="{y2 - 3}" width="{lw + 6}" height="{sh_ + 6}" rx="11" fill="none" stroke="{REDB}" stroke-width="2.2"/>')
    y3 = y2 + sh_ + gp
    s.vl(lx + lw / 2, y2 + sh_, y3, color="blue", sw=1.8)
    with s.dim(0.7):
        layer(lx, y3, lw, nh, "orange", "入口链 nft 规则", [("300 条（或 60 条）", ORT)])
    y4 = y3 + nh + gp
    s.vl(lx + lw / 2, y3 + nh, y4, color="orange", sw=1.8)
    with s.dim(0.7):
        layer(lx, y4, lw, uh, "blue", "UDP 9000", [("sink.py 占着不读，", L.GREY), ("缓冲区满就丢", L.GREY)])
    # ticker、ksoftirqd
    kx, kw = SX + 232, 86
    with s.dim(0.7):
        s.raw(f'<rect x="{kx}" y="{ly}" width="{kw}" height="86" rx="9" fill="url(#g-red)" stroke="{L.EDGE["red"]}" stroke-width="1.3"/>')
        s.text(kx + kw / 2, ly + 18, "ticker", L.WHITE, 12, "middle", "bold")
        for i, t in enumerate(["钉在 CPU 2", "每 1 毫秒", "醒一次"]):
            s.text(kx + kw / 2, ly + 36 + i * 15, t, L.GREY, 11.5, "middle")
    ky2 = ly + 86 + 14
    if base:
        s.raw(f'<rect x="{kx}" y="{ky2}" width="{kw}" height="78" rx="9" fill="url(#g-green)" stroke="{L.EDGE["green"]}" stroke-width="1.6"/>')
        s.text(kx + kw / 2, ky2 + 20, "ksoftirqd/2", L.WHITE, 11.5, "middle", "bold")
        s.text(kx + kw / 2, ky2 + 40, "接手收包", GRNT, 12, "middle", "bold")
        s.flow(f"M {lx + lw + 2} {y2 + sh_ / 2} H {kx - 6} V {ky2 + 40} H {kx - 2}", "green", sw=2.4)
    else:
        s.raw(f'<rect x="{kx}" y="{ky2}" width="{kw}" height="78" rx="9" fill="#ffffff" fill-opacity="0.04" stroke="{MUTE}" '
              f'stroke-width="1.5" stroke-dasharray="6,4"/>')
        s.text(kx + kw / 2, ky2 + 20, "ksoftirqd/2", MUTE, 11.5, "middle", "bold")
        s.text(kx + kw / 2, ky2 + 40, "几乎没有", MUTE, 12, "middle")
        s.text(kx + kw / 2, ky2 + 56, "接手", MUTE, 12, "middle")
        s.flow(f"M {lx + lw + 2} {y2 + sh_ / 2} H {kx - 6} V {ky2 + 40} H {kx - 2}", "d", sw=1.8, dash="5,4")
    # ticker → 时间条
    s.flow(f"M {kx + kw + 2} {ly + 43} H {TX - 2}", "d", sw=2, dash="5,4")

    # ---- ticker 时间条面板 ----
    frame(TX, by, TW, BOX_H, "ticker 的晚醒")
    big = "12.3" if base else "6002"
    s.text(TX + 14, by + 56, "最晚晚醒", L.GREY, 12)
    x = TX + 14 + L.tw("最晚晚醒", 12) + 8
    s.text(x, by + 58, big, BLUET if base else REDT, 24, weight="bold")
    x += L.tw(big, 24) + 5
    s.text(x, by + 58, "毫秒", L.GREY, 12)
    s.text(TX + 14, by + 78, ("（5.4 到 33.1）" if base else "（6001 到 6003）") + "300 条规则，3 遍", L.GREY, 11.5)
    # 时间条
    bx0, bw, byy = TX + 14, 262, by + 100
    s.raw(f'<rect x="{bx0}" y="{byy}" width="{bw}" height="28" rx="5" fill="#ffffff" fill-opacity="0.05" stroke="#ffffff" stroke-opacity="0.2"/>')
    fx0, fx1 = bx0 + 40, bx0 + bw - 40
    if base:
        x = fx0 + 2
        while x < fx1:
            s.raw(f'<line x1="{x}" y1="{byy + 3}" x2="{x}" y2="{byy + 25}" stroke="{BLUET}" stroke-width="1.5"/>')
            x += 4
    else:
        s.raw(f'<rect x="{fx0}" y="{byy + 2}" width="{fx1 - fx0}" height="24" rx="3" fill="{REDB}"/>')
    s.raw(f'<path d="M{fx0},{byy + 36} v5 H{fx1} v-5" fill="none" stroke="{L.GREY}" stroke-width="1.2"/>')
    s.text((fx0 + fx1) / 2, byy + 56, "灌包 6 秒", L.WHITE, 12.5, "middle", "bold")
    s.text(bx0 + bw / 2, byy + 74, "示意，不按比例" + ("：细线是一次次醒来" if base else "：红块是一次也没醒"), MUTE, 11.5, "middle")
    # 另两组
    ty = byy + 100
    if base:
        s.text(TX + 14, ty, "60 条规则：", L.GREY, 12)
        s.text(TX + 14 + L.tw("60 条规则：", 12), ty, "11.4", BLUET, 15, weight="bold")
        s.text(TX + 14 + L.tw("60 条规则：", 12) + 42, ty, "毫秒（11.2 到 20.6）", L.GREY, 12)
        s.text(TX + 14, ty + 24, "开 bpftrace、60 条规则：", L.GREY, 12)
        s.text(TX + 14, ty + 44, "11.0 毫秒（5.9 到 52.6）", L.GREY, 12)
    else:
        s.text(TX + 14, ty, "60 条规则：", L.GREY, 12)
        s.text(TX + 14 + L.tw("60 条规则：", 12), ty, "4548", REDT, 15, weight="bold")
        s.text(TX + 14 + L.tw("60 条规则：", 12) + 44, ty, "毫秒（2119 到 4823）", L.GREY, 12)
        s.text(TX + 14, ty + 19, "晚醒超过 50 毫秒的 2 / 2 / 6 次", L.GREY, 12)
        s.text(TX + 14, ty + 44, "开 bpftrace、60 条规则：", L.GREY, 12)
        s.text(TX + 14, ty + 62, "11.1 毫秒（10.2 到 12.4）", L.GREY, 12)
        s.text(TX + 14, ty + 80, "和没改的分不出来", L.GREY, 12)

    # ---- 下方小字：三列 ----
    ny = by + BOX_H + 28
    # 左列：丢包、time_squeeze
    s.text(CX, ny, "收包队列满了丢的包（个）", L.WHITE, 12.5, weight="bold")
    d300 = "1407 万 / 1390 万 / 1380 万" if base else "1371 万 / 1340 万 / 1345 万"
    d60 = "170 万 / 171 万 / 225 万" if base else "205 万 / 186 万 / 156 万"
    for i, (lab, v) in enumerate((("300 条规则", d300), ("60 条规则", d60))):
        s.text(CX, ny + 22 + i * 22, lab, L.GREY, 12)
        s.text(CX + 92, ny + 23 + i * 22, v, L.GREY if False else L.WHITE, 14, weight="bold")
    with s.dim(0.6):
        kv(CX, ny + 76, "time_squeeze 增量", "0", "（11 遍）" if base else "（12 遍）", L.WHITE, 15)
    # 中列：CPU 2 竖条旁的数
    s.text(SX, ny, "开 bpftrace，300 条规则，1 遍", L.WHITE, 12.5, weight="bold")
    if base:
        s.text(SX, ny + 20, "net_rx_action 91841 次，一次最多", L.GREY, 12)
        s.text(SX, ny + 38, "64 个包，最长 263 微秒", L.GREY, 12)
        s.text(SX, ny + 60, "ksoftirqd/2 里跑了 91207 / 91841 次；", GRNT, 12)
        s.text(SX, ny + 78, "CPU 时间增量 591 到 592（1/100 秒）", GRNT, 12)
    else:
        s.text(SX, ny + 20, "net_rx_action 只进来 8 次，一次", REDT, 12, weight="bold")
        s.text(SX, ny + 38, "6001655 微秒、收了 5917695 个包", REDT, 12, weight="bold")
        s.text(SX, ny + 60, "ksoftirqd/2 几乎没有接手；", MUTE, 12)
        s.text(SX, ny + 78, "CPU 时间增量 0（300 条规则）", MUTE, 12)
    # 右列：NET_RX 增量
    s.text(TX, ny, "收包软中断（NET_RX）次数增量", L.WHITE, 12.5, weight="bold")
    n300 = "87515 到 90247" if base else "1 到 6"
    n60 = "252586 到 256124" if base else "42 到 583"
    for i, (lab, v) in enumerate((("300 条规则", n300), ("60 条规则", n60))):
        s.text(TX, ny + 22 + i * 22, lab, L.GREY, 12)
        s.text(TX + 92, ny + 23 + i * 22, v, BLUET if base else REDT, 14, weight="bold")


band(B1, "base")
band(B2, "mod")

# ---------------- 对比带 ----------------
s.raw(f'<rect x="20" y="{CMP_Y}" width="1160" height="{CMP_H}" rx="12" fill="#ffffff" fill-opacity="0.07" stroke="#ffffff" stroke-opacity="0.18"/>')
s.text(38, CMP_Y + 30, "两栏对比", L.WHITE, 14, weight="bold")
rows = [("晚醒最大（300 条规则）", "12.3", "毫秒", "6002", "毫秒"),
        ("ksoftirqd/2 的 CPU 时间增量（1/100 秒）", "591 到 592", "", "0", ""),
        ("net_rx_action 一次最长（开 bpftrace，300 条规则）", "263", "微秒", "6001655", "微秒")]
for i, (lab, a, ua, b_, ub) in enumerate(rows):
    y = CMP_Y + 28 + i * 27
    x = 160
    s.text(x, y, lab, L.GREY, 12.5)
    x = 560
    s.text(x, y + 1, a, BLUET, 17, weight="bold"); x += L.tw(a, 17) + 3
    if ua:
        s.text(x, y, ua, L.GREY, 12); x += L.tw(ua, 12) + 3
    s.text(x + 6, y, "对", L.GREY, 12); x += 12 + 18
    s.text(x, y + 1, b_, REDT, 17, weight="bold"); x += L.tw(b_, 17) + 3
    if ub:
        s.text(x, y, ub, L.GREY, 12)

# ---------------- 最下面 ----------------
ey = B2 + BH + 32
s.text(40, ey, "没改的内核里 CPU 2 的软中断每次收一轮 64 个就返回，ticker 最多晚醒十几毫秒；", L.WHITE, 13.5)
s.text(40, ey + 22, "改过的内核里 300 条规则那一组，软中断 6 秒不返回，ticker 一次醒不过来。", L.WHITE, 13.5)
for i, ln in enumerate(L.wrap("实验机是虚拟机，用虚拟网卡 veth，没有硬件中断；灌包的是普通程序发的普通 UDP 包，没有自己造包、改包。"
                              "没有测：真网卡的中断风暴、一块网卡有多个轮询对象、TCP 流量。", 11.5, 1120)):
    s.text(40, ey + 52 + i * 16, ln, L.GREY, 11.5)
s.text(1160, ey + 84, "数字出自各遍的 summary 和 bpftrace 日志（base-*、mod-*）。", MUTE, 11.5, "end")
print("需要高度", ey + 96)
s.save("05-04-softirq-exp.svg")
