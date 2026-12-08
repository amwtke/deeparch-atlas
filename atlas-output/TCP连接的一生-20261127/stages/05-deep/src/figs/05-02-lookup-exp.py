#!/usr/bin/env python3
"""pics/05-02-lookup-exp.svg：§6 实验，同一批连接进表以后链有多长（没改的内核对改过的内核）。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "05-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

W, H = 1200, 1172
s = L.Fig(W, H, "§6 实验：同一批连接，进表以后链有多长",
          "上下两栏对着看，同一样东西画在同一个位置；上栏没改的内核 7.0.0-lab00，下栏改过的内核 7.0.0-lab02")

REDB, REDT, REDH = "#e05050", "#ff8888", "#ff6a6a"
BLUE, BLUET = L.EDGE["blue"], L.LIGHT["blue"]
GREEN_T = L.LIGHT["green"]

BAND_H = 434
B1 = 84
CMP_H = 122
B2 = B1 + BAND_H + 8 + CMP_H + 8
BOX_Y, BOX_H = 12, 262
CX, CW = 135, 262
RX, RW = 467, 140
SX, SW = 677, 205
TX, TW = 912, 258
STRIP = BOX_Y + BOX_H + 12      # 框下面的文字带，相对栏顶


def cn_count(t):
    return sum(1 for ch in t if ord(ch) > 255 and ch not in "，。、：；（）「」")


def T(x, y, t, fill=L.GREY, size=12, anchor="start", weight=None):
    if cn_count(t) > 22:
        print("警告：一行超过 22 个汉字：", t)
    s.text(x, y, t, fill, size, anchor, weight)


def segs(x, y, parts, anchor="start"):
    """一行里连着画几段字，每段 (字, 颜色, 字号, 粗)。"""
    total = sum(L.tw(t, sz) for t, _, sz, _ in parts)
    if anchor == "middle":
        x -= total / 2
    for t, col, sz, bold in parts:
        T(x, y, t, col, sz, weight="bold" if bold else None)
        x += L.tw(t, sz)
    return x


def frame(x, y, w, h, name):
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="#ffffff" fill-opacity="0.035" '
          f'stroke="#ffffff" stroke-opacity="0.2" stroke-width="1.2"/>')
    T(x + 14, y + 22, name, L.GREY, 13, weight="bold")


def prog(x, y, w, h, title, lines):
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="url(#g-blue)" stroke="{BLUE}" stroke-width="1.3"/>')
    T(x + 12, y + 22, title, L.WHITE, 14, weight="bold")
    for i, ln in enumerate(lines):
        T(x + 12, y + 41 + i * 17, ln, L.GREY, 12)


def row(x, y, name, val, unit, vcol, vsize, namew=44):
    T(x, y, name, L.GREY, 12)
    xx = x + namew
    T(xx, y, val, vcol, vsize, weight="bold")
    xx += L.tw(val, vsize) + 4
    T(xx, y, unit, L.GREY, 11.5)


def chain(x, y, n, color, size=13, gap=5):
    s.slots(x, y, color * n, size, gap)
    return x + n * (size + gap)


def band(b, kind):
    base = kind == "base"
    by = b + BOX_Y
    ecol = BLUE if base else REDB
    s.raw(f'<rect x="20" y="{b}" width="1160" height="{BAND_H}" rx="14" fill="#ffffff" fill-opacity="0.028"/>')
    s.raw(f'<rect x="20" y="{b + 14}" width="5" height="{BAND_H - 28}" rx="2.5" fill="{ecol}"/>')
    T(38, by + 30, "没改的内核" if base else "改过的内核", L.WHITE, 15, weight="bold")
    T(38, by + 52, "7.0.0-lab00" if base else "7.0.0-lab02", BLUET if base else REDT, 12.5, weight="bold")
    frame(CX, by, CW, BOX_H, "client")
    frame(RX, by, RW, BOX_H, "router")
    frame(SX, by, SW, BOX_H, "server")
    frame(TX, by, TW, BOX_H, "连接表，32768 格")

    # ---------- 链路（两栏一样，调暗）----------
    ya, yb = by + 98, by + 128
    with s.dim(0.7):
        for (x1, x2, top, bot) in ((CX + CW, RX, "10.0.1.2", "1 字节"), (RX + RW, SX, "10.0.2.2", "端口 9000")):
            s.flow(f"M {x1 + 2} {ya} H {x2 - 2}", color="blue", sw=4.5)
            s.flow(f"M {x2 - 2} {yb} H {x1 + 2}", color="blue", sw=2.6, dash="6,4")
            T((x1 + x2) / 2, ya - 10, top, L.GREY, 11.5, "middle")
            T((x1 + x2) / 2, yb + 18, bot, L.GREY, 11.5, "middle")
    # ---------- client ----------
    with s.dim(0.7):
        prog(CX + 10, by + 32, CW - 20, 78, "lk_client", ["长到 N 条连接，", "在 old、mid、new 三条上", "来回发 1 个字节"])
    sx0, sy0 = CX + 14, by + 134
    T(sx0, sy0 - 6, "N 条连接，左边最先建", L.GREY, 11.5)
    st = ["b"] * 15
    for i in (0, 7, 14):
        st[i] = "f"
    s.slots(sx0, sy0, "".join(st), 12, 4)
    for i, nm in ((0, "old"), (7, "mid"), (14, "new")):
        T(sx0 + i * 16 + 6, sy0 + 28, nm, L.WHITE, 12, "middle", "bold")
    T(sx0, by + 192, "往返时间（不开跟踪，中位数）", L.GREY, 11.5)
    if base:
        vals = [("old", "25.8", L.WHITE, 15), ("mid", "28.0", L.WHITE, 15), ("new", "25.8", L.WHITE, 15)]
    else:
        vals = [("old", "2135", REDH, 19), ("mid", "999", REDH, 19), ("new", "24.5", L.WHITE, 15)]
    yy = by + 210
    for nm, v, col, sz in vals:
        row(CX + 14, yy, nm, v, "微秒", col, sz)
        yy += 19 if sz <= 15 else 22
    # ---------- router ----------
    with s.dim(0.7):
        for i, ln in enumerate(["两段链路都不加", "延迟、不丢包、", "不限速；", "关掉早期查表"]):
            T(RX + RW / 2, by + 78 + i * 20, ln, L.GREY if i < 3 else L.WHITE, 12, "middle")
    # ---------- server ----------
    with s.dim(0.7):
        prog(SX + 10, by + 32, SW - 20, 82, "lk_server", ["单线程 epoll，收到", "1 个字节原样回，", "连接设 SO_LINGER 为 0"])
    T(SX + 14, by + 152, "查表耗时（含 kprobe 开销）", L.GREY, 11.5)
    if base:
        row(SX + 14, by + 178, "old", "814", "纳秒", L.WHITE, 15)
        row(SX + 14, by + 202, "new", "708", "纳秒", L.WHITE, 15)
    else:
        row(SX + 14, by + 180, "old", "2148029", "纳秒", REDH, 19)
        row(SX + 14, by + 204, "new", "738", "纳秒", L.WHITE, 15)
    T(SX + 14, by + 238, "服务端一侧的平均值", L.DIM, 11.5)
    # ---------- 表 ----------
    ax, ay, aw, ah = TX + 14, by + 38, 26, 120
    s.raw(f'<rect x="{ax}" y="{ay}" width="{aw}" height="{ah}" rx="5" fill="url(#g-purple)" stroke="{L.EDGE["purple"]}" stroke-width="1.2"/>')
    for k in range(1, 10):
        s.raw(f'<line x1="{ax}" y1="{ay + k * ah / 10}" x2="{ax + aw}" y2="{ay + k * ah / 10}" stroke="#ffffff" stroke-opacity="0.12"/>')
    x0 = TX + 54
    s.flow(f"M {SX + SW + 2} {by + 98} H {TX - 2}", color="purple", sw=2.4)
    if base:
        for cy, n in ((by + 56, 2), (by + 96, 6), (by + 136, 2)):
            s.hl(ax + aw, x0 - 2, cy, color="purple", sw=1.6)
            e = chain(x0, cy - 6.5, n, "p")
            T(e + 4, cy + 4, f"链长 {n}", L.WHITE, 13, weight="bold")
        T(TX + 14, ay + ah + 20, "三遍各抽到的一格，链长 2、6、2", L.GREY, 11.5)
    else:
        cy = by + 96
        s.raw(f'<rect x="{ax - 2}" y="{cy - 9}" width="{aw + 4}" height="18" rx="3" fill="{REDB}" stroke="{REDH}" stroke-width="1.6"/>')
        s.hl(ax + aw + 2, x0 - 2, cy, color="red", sw=2.2)
        e = chain(x0, cy - 6.5, 3, "r")
        T(e, cy + 6, "· · ·", REDT, 17, weight="bold")
        e2 = chain(e + 34, cy - 6.5, 2, "r")
        T(x0, cy - 20, "第 9000 格，服务端一侧只有这一格", REDT, 11.5, weight="bold")
        T(x0, cy + 26, "new", L.WHITE, 11.5, weight="bold")
        T(x0, cy + 41, "排第 1", L.GREY, 11.5)
        T(TX + TW - 12, cy + 26, "old", L.WHITE, 11.5, "end", "bold")
        T(TX + TW - 12, cy + 41, "排第 37074", L.GREY, 11.5, "end")
        T(TX + 14, ay + ah + 20, "链长 37074、38455、36654，", REDT, 12.5, weight="bold")
        T(TX + 14, ay + ah + 37, "等于连接数加 2", REDT, 12, weight="bold")
        # 下一行放在 client 一侧之前
    # client 一侧的表
    cyy = by + 214 if True else 0
    s.raw(f'<line x1="{TX + 12}" y1="{by + 210}" x2="{TX + TW - 12}" y2="{by + 210}" stroke="#ffffff" stroke-opacity="0.14"/>')
    if base:
        T(TX + 14, by + 228, "client 一侧抽到的链长", L.GREY, 11.5)
        T(TX + 14, by + 250, "3 到 6", L.WHITE, 15, weight="bold")
        chain(TX + 80, by + 239, 3, "p", 11, 4)
        chain(TX + 80 + 3 * 15 + 12, by + 239, 6, "p", 11, 4)
    else:
        T(TX + 14, by + 228, "client 一侧抽到的链长", L.GREY, 11.5)
        T(TX + 14, by + 250, "1 到 2", L.WHITE, 15, weight="bold")
        chain(TX + 80, by + 239, 1, "p", 11, 4)
        chain(TX + 80 + 15 + 12, by + 239, 2, "p", 11, 4)

    # ---------- 框下文字带 ----------
    y0 = b + STRIP
    s.raw(f'<line x1="{CX}" y1="{y0 - 4}" x2="{TX + TW}" y2="{y0 - 4}" stroke="#ffffff" stroke-opacity="0.12"/>')
    T(CX + 4, y0 + 16, "client 建连接：累计到 1000、5000、20000、50000 条，每档最多 100 秒", L.GREY, 12)
    if base:
        segs(CX + 4, y0 + 40, [("最后一档：三遍都建到 ", L.GREY, 12.5, False), ("50000", L.WHITE, 16, True),
                               (" 条，新建 30000 条用 ", L.GREY, 12.5, False), ("27.1", L.WHITE, 16, True),
                               (" 秒（26.8 到 27.4）", L.GREY, 12.5, False)])
        T(CX + 4, y0 + 64, "每建一条的平均用时（毫秒，第 1 遍）", L.GREY, 12)
        segs(CX + 4, y0 + 86, [("n=32000 时 ", L.GREY, 12, False), ("0.009", L.WHITE, 15, True),
                               ("，n=33000 时 ", L.GREY, 12, False), ("0.978", L.WHITE, 15, True)])
        T(CX + 4, y0 + 106, "33000 条前后的跳变是客户端挑端口，不是补丁", L.DIM, 11.5)
    else:
        segs(CX + 4, y0 + 40, [("最后一档：三遍都在 100 秒时停下，只建到 ", L.GREY, 12.5, False),
                               ("37072、38453、36652", REDH, 16, True), (" 条", L.GREY, 12.5, False)])
        T(CX + 4, y0 + 64, "每建一条的平均用时（毫秒，第 1 遍）", L.GREY, 12)
        segs(CX + 4, y0 + 86, [("n=1000 时 ", L.GREY, 12, False), ("0.026", L.WHITE, 13, True), ("，5000 时 ", L.GREY, 12, False),
                               ("0.224", L.WHITE, 13, True), ("，20000 时 ", L.GREY, 12, False), ("2.993", REDH, 15, True),
                               ("，", L.GREY, 12, False)])
        segs(CX + 4, y0 + 106, [("30000 时 ", L.GREY, 12, False), ("4.865", REDH, 15, True), ("，36000 时 ", L.GREY, 12, False),
                                ("10.421", REDH, 17, True)])
    T(CX + 4, y0 + 128, "client 的本地端口范围放宽到 1024 到 65535", L.DIM, 11.5)
    # 链长随连接数涨
    T(TX + 4, y0 + 16, "链长随连接数涨（抽到的格子，三遍各一）", L.GREY, 11.5, weight="bold")
    if base:
        rows = [("5000 条", "1、2、1"), ("20000 条", "1、4、2"), ("最后一档", "2、6、2")]
        cols = [L.WHITE] * 3
        szs = [14] * 3
    else:
        rows = [("5000 条", "5000"), ("20000 条", "20002、20000、20002"), ("最后一档", "37074、38455、36654")]
        cols = [REDH] * 3
        szs = [15, 15, 15]
    for i, (a, v) in enumerate(rows):
        yy = y0 + 44 + i * 28
        T(TX + 4, yy, a, L.GREY, 12)
        T(TX + 80, yy, v, cols[i], szs[i] if base or i < 2 else 13.5, weight="bold")


band(B1, "base")
band(B2, "mod")

# ---------------- 对比带 ----------------
cy0 = B1 + BAND_H + 8
s.raw(f'<rect x="20" y="{cy0}" width="1160" height="{CMP_H}" rx="12" fill="#ffffff" fill-opacity="0.07" stroke="#ffffff" stroke-opacity="0.18"/>')
T(38, cy0 + 28, "两栏对比", L.WHITE, 14, weight="bold")
segs(160, cy0 + 34, [("20000 条时，old 一来一回的中位数：", L.GREY, 15, False), ("25.6", BLUET, 24, True),
                     (" 对 ", L.GREY, 15, False), ("1176", REDH, 28, True), (" 微秒", L.GREY, 15, False)])
lines = [
    [("服务端一侧最后一档，old 所在格的链长：", L.GREY, 13, False), ("2 到 6", BLUET, 15, True), (" 对 ", L.GREY, 13, False), ("36654 到 38455", REDH, 15, True)],
    [("最后一档，old 的往返时间：", L.GREY, 13, False), ("25.8", BLUET, 15, True), (" 对 ", L.GREY, 13, False), ("2135", REDH, 15, True), (" 微秒", L.GREY, 13, False)],
    [("100 秒内建到的连接数：", L.GREY, 13, False), ("50000", BLUET, 15, True), (" 对 ", L.GREY, 13, False), ("36652 到 38453", REDH, 15, True)],
]
for i, ln in enumerate(lines):
    segs(160, cy0 + 62 + i * 21, ln)

# ---------------- 最下面 ----------------
ey = B2 + BAND_H + 28
T(40, ey, "没改的内核里，连接散在表里各格，每格只有几条；", L.WHITE, 13.5)
T(40, ey + 20, "改过的内核里，服务端一侧的连接全在第 9000 格，", L.WHITE, 13.5)
T(40, ey + 40, "old 排在链尾、new 排在链头。", L.WHITE, 13.5)
T(1160, ey, "每种内核整套脚本跑 3 遍，", L.GREY, 11.5, "end")
T(1160, ey + 17, "链长等于连接数这一点每遍一致；", L.GREY, 11.5, "end")
T(1160, ey + 34, "时间的数只看量级和范围，两台实验机有时同时在跑。", L.GREY, 11.5, "end")

s.save("05-02-lookup-exp.svg")
print("B2 end", B2 + BAND_H, "ey", ey)
