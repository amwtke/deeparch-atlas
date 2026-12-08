#!/usr/bin/env python3
"""pics/05-method.svg：§2 开头的做法图，源码 -> 编内核 -> 实验机 -> 跑两遍 -> 正文，加两道核对。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "05-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

W, H = 1200, 706
s = L.Fig(W, H, "这一篇是怎么做出来的",
          "从左到右：一份源码，编成十三个内核，同一套实验在没改的和改过的内核上各跑一遍，日志进正文；最下面一行是两道核对")

P, PH = 84, 414                       # 上层底板顶、高
COLS = [(20, 170), (218, 230), (476, 270), (774, 205), (1007, 173)]   # (x, w)
NAMES = ["源码", "编内核", "实验机", "同一个脚本跑两遍", "正文"]
for i, ((x, w), nm) in enumerate(zip(COLS, NAMES)):
    s.panel(x, P, w, PH, strong=True)
    s.badge(x + 22, P + 24, i + 1, "grey", r=11)
    s.text(x + 42, P + 29, nm, L.WHITE, 14, weight="bold")

def sub(x, y, text, w, color=None, size=12, gap=18):
    ls = L.wrap(text, size, w)
    s.note(x, y, ls, color or L.GREY, size, gap)
    return len(ls)

# ---------- 第 1 栏 ----------
x, w = COLS[0]
s.card(x + 10, P + 50, w - 20, 88, "purple", "linux-7.0.tar.xz",
       L.wrap("kernel.org，2026 年 4 月 12 日发布", 12, w - 52), size=13)
sub(x + 12, P + 162, "文中摘录的行号，都是这一份的行号", 130)

# ---------- 第 2 栏 ----------
x, w = COLS[1]
sub(x + 14, P + 54, "8 核的虚拟机，gcc 15.2.0，arm64", w - 28)
s.card(x + 14, P + 84, 200, 84, "blue", "不改", ["→ 7.0.0-lab00", "整份编一次 242 秒"])
s.card(x + 14, P + 190, 200, 38, "purple", None, ["src/patches/ 十二个补丁"])
FY, FH = P + 262, 106
for off in (20, 10):                  # 叠着的两张在后面，表示有很多个
    s.raw(f'<rect x="{x + 14 + off}" y="{FY - off * 0.8}" width="200" height="{FH}" rx="11" fill="#2a1d12" '
          f'stroke="{L.EDGE["orange"]}" stroke-width="1.4" stroke-opacity="0.8"/>')
s.card(x + 14, FY, 200, FH, "orange", "各改一处",
       ["→ 7.0.0-lab01 … lab12"] + L.wrap("每个补丁 3 到 10 行，重编 37 到 56 秒", 12, 170))
s.flow(f"M {x + 114} {P + 228} V {FY - 18}", "purple", 2.4)
# 红色标签
tx, ty, tw_ = x + 14, FY + FH + 6, 214
s.raw(f'<rect x="{tx}" y="{ty}" width="{tw_}" height="38" rx="10" fill="#5f1e1e" stroke="#e05050" stroke-width="1.6"/>')
for i, t in enumerate(["只在另建的命名空间里", "生效（§8 除外）"]):
    s.text(tx + tw_ / 2, ty + 16 + i * 16, t, "#ffb0b0", 12, "middle", "bold")

# ---------- 第 3 栏 ----------
x, w = COLS[2]
sub(x + 14, P + 54, "Linux 虚拟机，4 核，4 GiB", w - 28)
bx, bw, bh, by = x + 12, 74, 62, P + 84
for i, (nm, ip) in enumerate([("client", "10.0.1.2"), ("router", ""), ("server", "10.0.2.2")]):
    cx = bx + i * (bw + 14)
    s.card(cx, by, bw, bh, "grey", nm, [ip] if ip else [], size=13, align="middle")
    if i < 2:
        s.raw(f'<line x1="{cx + bw}" y1="{by + bh / 2}" x2="{cx + bw + 14}" y2="{by + bh / 2}" stroke="{L.GREY}" stroke-width="2.4"/>')
n = sub(x + 14, by + bh + 28, "三个网络命名空间，veth 相连；延迟、丢包、限速加在 router 上", w - 28)
sub(x + 14, by + bh + 28 + n * 18 + 22, "改过的内核每次只启动一回，重启回到发行版内核", w - 28, color=L.DIM)

# ---------- 第 4 栏 ----------
x, w = COLS[3]
s.card(x + 12, P + 50, 150, 64, "blue", "run.sh base", ["在 7.0.0-lab00 上"])
s.card(x + 12, P + 134, 150, 64, "orange", "run.sh mod", ["在 7.0.0-labNN 上"])
LY = P + 262
s.card(x + 12, LY, 181, 112, "purple", "logs/",
       ["base-*.log、mod-*.log", "base-summary.txt、", "mod-summary.txt"])
s.flow(f"M {x + 162} {P + 82} H {x + 180} V {LY - 2}", "blue", 2.4)
s.flow(f"M {x + 87} {P + 198} V {LY - 2}", "orange", 2.4)
s.text(x + 14, LY + 112 + 24, "要紧的数至少跑两遍", L.GREY, 12)

# ---------- 第 5 栏 ----------
x, w = COLS[4]
cx0, cy0, cw, ch = x + 10, P + 50, w - 20, 134
s.raw(f'<rect x="{cx0}" y="{cy0}" width="{cw}" height="{ch}" rx="11" fill="url(#g-grey)" stroke="#e0e6f0" stroke-width="1.8" filter="url(#sh)"/>')
s._card_text(cx0, cy0, cw, "每一节", ["先说结论", "源码摘录", "改的那一处", "两种内核的结果表"], None, 14, "start")

# ---------- 栏与栏之间的主箭头 ----------
ay = P + 215
for i in range(4):
    gx0 = COLS[i][0] + COLS[i][1]
    gx1 = COLS[i + 1][0]
    a, b = gx0 - 3, gx1 + 3
    s.raw(f'<polygon points="{a},{ay - 7} {b - 15},{ay - 7} {b - 15},{ay - 17} {b},{ay} {b - 15},{ay + 17} {b - 15},{ay + 7} {a},{ay + 7}" '
          f'fill="#e8863a" stroke="#ffb070" stroke-width="1"/>')

# ---------- 核对层 ----------
KY, KH = 514, 128
s.panel(20, KY, 1160, KH, strong=True)
s.text(34, KY + 38, "核对", L.WHITE, 15, weight="bold")
s.raw(f'<line x1="120" y1="{KY + 12}" x2="120" y2="{KY + KH - 12}" stroke="#ffffff" stroke-opacity="0.10"/>')
cy = KY + 24
ch2 = 92
def check(x, w, title, lines):
    s.raw(f'<rect x="{x}" y="{cy}" width="{w}" height="{ch2}" rx="11" fill="url(#g-green)" stroke="{L.EDGE["green"]}" stroke-width="2" filter="url(#sh)"/>')
    s._card_text(x, cy, w, title, lines, None, 14, "start")
check(160, 480, "摘录逐字比对", ["src/05-check-excerpts.py", "代码块和源码文件里那几行，差一个字符就报错"])
check(660, 500, "数字回到日志", ["正文里的每个数，都能在日志里找到那一行", "预计和实际对不上的，两个都写"])
DASH = "6,5"
tgt = cy - 3
hop = P + PH + 8           # 上层底板和核对层之间的横线
s.flow(f"M 178 {P + 138} V {tgt}", "w", 2, DASH)                                   # 源码 -> 逐字比对
s.flow(f"M 1060 {P + 184} V {hop} H 957 A 9 9 0 0 0 939 {hop} H 600 V {tgt}", "w", 2, DASH)   # 正文 -> 逐字比对
s.flow(f"M 948 {LY + 112} V {tgt}", "w", 2, DASH)                                  # logs -> 数字回到日志
s.flow(f"M 1120 {P + 184} V {tgt}", "w", 2, DASH)                                  # 正文 -> 数字回到日志

# ---------- 图例 ----------
gy = 676
x = 34
for col, t in (("blue", "没改的内核"), ("orange", "改过的内核"), ("purple", "文件（源码、补丁、日志）")):
    s.raw(f'<rect x="{x}" y="{gy - 10}" width="30" height="20" rx="5" fill="url(#g-{col})" stroke="{L.EDGE[col]}" stroke-width="1.2"/>')
    s.text(x + 40, gy + 5, t, L.GREY, 13)
    x += 40 + L.tw(t, 13) + 36
s.raw(f'<rect x="{x}" y="{gy - 10}" width="30" height="20" rx="5" fill="none" stroke="{L.EDGE["green"]}" stroke-width="2.4"/>')
s.text(x + 40, gy + 5, "核对", L.GREY, 13)
s.save("05-method.svg")
