#!/usr/bin/env python3
"""pics/07-rtp.svg：附篇 §2.2 丢了一个包以后，TCP 和实时音视频各怎么办（照规范画，没有量过数）。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "07-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

W, H = 1200, 712
s = L.Fig(W, H, "丢了一个包以后：TCP 等它补上，实时音视频不等",
          "两边都是发 6 个包，第 3 个丢在路上；照规范画，没有量过数")
LT = L.LIGHT
GT = "#8a95a5"
LX, RX, CW = 24, 606, 570
PY, PH = 104, 392
G0 = 110          # 方块起点(相对栏左)
PITCH, SZ = 52, 40
R1, R2, R4 = 118, 190, 396   # 各行方块顶


def sq(x, y, size, color, txt, dashed=False, fs=15, dim=False):
    op = ' opacity="0.5"' if dim else ""
    if dashed:
        s.raw(f'<rect x="{x}" y="{y}" width="{size}" height="{SZ if size == SZ else size}" rx="7" fill="#5f1e1e" fill-opacity="0.18" '
              f'stroke="{L.EDGE["red"]}" stroke-width="1.8" stroke-dasharray="5,4"/>')
        if txt:
            s.text(x + size / 2, y + size / 2 + 4.5, txt, LT["red"], 12, "middle")
        return
    s.raw(f'<g{op}><rect x="{x}" y="{y}" width="{size}" height="{size}" rx="7" fill="url(#g-{color})" '
          f'stroke="{L.EDGE[color]}" stroke-width="1.4" filter="url(#sh)"/></g>')
    s.text(x + size / 2, y + size / 2 + fs * 0.35, txt, LT[color], fs, "middle", "bold")


def gx(i):
    return G0 + i * PITCH


cols = [
    dict(x=LX, pill=("TCP：丢了一定补，按顺序交", "blue"), tcp=True),
    dict(x=RX, pill=("实时音视频（RTP）：过了时间就不补", "orange"), tcp=False),
]
for c in cols:
    x = c["x"]
    s.pill(x, 74, c["pill"][0], c["pill"][1], w=CW)
    s.panel(x, PY, CW, PH)
    # 行名
    for y0, t in ((R1, "发送方发出的包"), (R2, "接收方收到的"), (300, "回话和重发"),
                  (R4, "交给程序的次序" if c["tcp"] else "播出的次序")):
        for k, ln in enumerate(L.wrap(t, 12, 92)):
            s.text(x + 10, y0 + 16 + k * 15, ln, L.GREY, 12, weight="bold")

    # 第一行：发出
    for i in range(6):
        if i == 2:
            sq(x + gx(i), R1, SZ, "red", "3")
            cx, cy = x + gx(i) + SZ - 2, R1 + 2
            s.raw(f'<circle cx="{cx}" cy="{cy}" r="9" fill="#2a0e0e" stroke="{L.EDGE["red"]}" stroke-width="1.6"/>')
            s.raw(f'<path d="M {cx-4} {cy-4} L {cx+4} {cy+4} M {cx+4} {cy-4} L {cx-4} {cy+4}" '
                  f'stroke="#ff8888" stroke-width="2" stroke-linecap="round"/>')
            s.text(x + gx(i) + SZ / 2, R1 + SZ + 18, "丢在路上", LT["red"], 12.5, "middle")
        else:
            sq(x + gx(i), R1, SZ, "orange", str(i + 1), dim=True)
    # 第二行：收到
    for i in range(6):
        if i == 2:
            sq(x + gx(i), R2, SZ, "red", None, dashed=True)
        else:
            sq(x + gx(i), R2, SZ, "orange", str(i + 1), dim=True)
    s.text(x + gx(3), R2 + SZ + 22, "到了，先存着，不往上交" if c["tcp"] else "到了，照各自的时刻播",
           L.WHITE, 12.5)

    # 第三行：回话
    CY = 300
    s.flow(f"M {x + gx(0) + 20} {R2 + SZ + 4} V {CY}", "d", 2, dash="6,4")
    if c["tcp"]:
        s.text(x + gx(0) + 30, 276, "确认停在 2", "#c4cedc", 12.5)
        s.raw(f'<rect x="{x + G0}" y="{CY}" width="300" height="60" rx="10" fill="url(#g-orange)" '
              f'stroke="{L.EDGE["orange"]}" stroke-width="1.4" filter="url(#sh)"/>')
        s.text(x + G0 + 12, CY + 23, "重发第 3 个", L.WHITE, 13.5, weight="bold")
        s.text(x + G0 + 12, CY + 44, "一定重发，底稿一直留着", L.GREY, 11.5)
        s.flow(f"M {x + gx(2) + 20} {CY} V {R2 + SZ + 4}", "orange", 2.4)
    else:
        s.text(x + gx(0) + 30, 276, "反馈：第 3 个没收到", "#c4cedc", 12.5)
        s.raw(f'<rect x="{x + G0}" y="{CY}" width="300" height="60" rx="10" fill="#ffffff" fill-opacity="0.025" '
              f'stroke="#7a8595" stroke-width="1.5" stroke-dasharray="7,5"/>')
        s.text(x + G0 + 12, CY + 23, "认为还来得及才重发", "#c4cedc", 13.5, weight="bold")
        s.text(x + G0 + 12, CY + 44, "可以不理会这条反馈", GT, 11.5)

    # 第四行：时间线
    LY = R4 + SZ + 10
    s.flow(f"M {x + G0 - 6} {LY} H {x + CW - 14}", "d", 1.8)
    if c["tcp"]:
        sq(x + gx(0), R4, SZ, "orange", "1")
        sq(x + gx(1), R4, SZ, "orange", "2")
        gx0, gx1 = x + gx(2), x + 356 - 8
        s.raw(f'<rect x="{gx0}" y="{R4}" width="{gx1 - gx0}" height="{SZ}" rx="7" fill="#c04040" fill-opacity="0.38" '
              f'stroke="#ff6060" stroke-width="2.2"/>')
        s.text((gx0 + gx1) / 2, R4 + 25, "等第 3 个补上", "#ffb0b0", 13.5, "middle", "bold")
        for k, n in enumerate("3456"):
            sq(x + 356 + k * 31, R4 + 6, 28, "orange", n, fs=12.5)
    else:
        for i in range(6):
            if i == 2:
                sq(x + gx(i), R4, SZ, "red", "跳过", dashed=True)
            else:
                sq(x + gx(i), R4, SZ, "orange", str(i + 1))
        for k, ln in enumerate(["第 3 个补到的时候，如果已经过了", "该播的时刻，就不用了"]):
            s.text(x + G0, R4 + SZ + 36 + k * 17, ln, L.WHITE, 12.5)

# 下面的带子
BY, BH = 512, 140
s.raw(f'<rect x="24" y="{BY}" width="1152" height="{BH}" rx="14" fill="#ffffff" fill-opacity="0.025" stroke="#4a566a" stroke-width="1.5"/>')
s.text(42, BY + 26, "三样留着，三样变了", L.WHITE, 14, weight="bold")
cells = [
    ("留着", "grey", ["编号", "边传边量延迟", "自己试路上能过多少"]),
    ("变了", "purple", ["丢了一定补 → 可选", "按顺序交 → 不等", "接收窗口 → 读过的规范里没有"]),
    ("因为", "green", ["多了一条硬条件：", "数据过了时间就没用"]),
]
for i, (h, col, lines) in enumerate(cells):
    x = 36 + i * 376
    y = BY + 40
    if col == "grey":
        s.raw(f'<rect x="{x}" y="{y}" width="364" height="92" rx="10" fill="#ffffff" fill-opacity="0.04" stroke="#7a8595" stroke-width="1.4"/>')
        hc = "#c4cedc"
    elif col == "green":
        s.raw(f'<rect x="{x}" y="{y}" width="364" height="92" rx="10" fill="url(#g-green)" stroke="{L.EDGE["green"]}" stroke-width="2.6" filter="url(#sh)"/>')
        hc = LT["green"]
    else:
        s.raw(f'<rect x="{x}" y="{y}" width="364" height="92" rx="10" fill="url(#g-purple)" stroke="{L.EDGE["purple"]}" stroke-width="1.4" filter="url(#sh)"/>')
        hc = LT["purple"]
    s.text(x + 14, y + 22, h, hc, 14, weight="bold")
    for k, ln in enumerate(lines):
        s.text(x + 14, y + 44 + k * 18, ln, L.WHITE, 13)

s.text(600, 690, "网络没有变；硬条件多一条，重发就从必须变成了可选。", L.WHITE, 14.5, "middle", "bold")
s.save("07-rtp.svg")
