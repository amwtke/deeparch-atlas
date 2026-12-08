#!/usr/bin/env python3
"""§13 两个缓冲区和"下面压太多先不交"：从 1992 到今天变了几次。写出 pics/04-evo-i.svg。
内容取自 src/parts/13-i.md 和 13-i.extra.md 的"图的规格"。用法：python3 figs/04-evo-i.py
"""
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "04-figlib.py")
L = importlib.util.module_from_spec(_sp)
_sp.loader.exec_module(L)
LIGHT, EDGE, GREY, DIM, WHITE = L.LIGHT, L.EDGE, L.GREY, L.DIM, L.WHITE

HS = [190, 190, 312, 312]      # 四行各自的行高
GAP = 40
TOP = 92
TITLE = "§13 两个缓冲区和“下面压太多先不交”：从 1992 到今天变了几次"
SUB = "每一行是一个时期，上半部是两个缓冲区的上限，下半部是“下面压太多先不交”的限额。绿色标签是这一期新加的或改了的，灰掉的是没变的"
LEG = [("purple", "缓冲区上限、发送队列"), ("blue", "谁来定上限、闸"), ("orange", "排队处和网卡队列"), ("red", "逼着改的原因")]
ys, _y = [], TOP
for h_ in HS:
    ys.append(_y)
    _y += h_ + GAP
bottom = _y - GAP
s = L.Fig(1200, bottom + 78, TITLE, SUB)
for y_, h_ in zip(ys, HS):
    s.panel(L.PANEL_X, y_, L.PANEL_W, h_, strong=True)
    s.raw(f'<line x1="{L.RIGHT_X - 10}" y1="{y_ + 14}" x2="{L.RIGHT_X - 10}" y2="{y_ + h_ - 14}" '
          f'stroke="#ffffff" stroke-opacity="0.10" stroke-width="1"/>')
# 图例(照 figlib.evo_canvas 的画法)
ly = bottom + 30
x = 30
s.raw(f'<rect x="{x}" y="{ly - 12}" width="42" height="24" rx="6" fill="url(#g-grey)" stroke="{EDGE["grey"]}"/>')
s.tag(x + 40, ly - 12, "新", "new")
lg = "这一期新加的 / 改了的"
s.text(x + 54, ly + 4, lg, GREY, 12)
x += 54 + L.tw(lg, 12) + 34
s.raw(f'<g opacity="0.45"><rect x="{x}" y="{ly - 12}" width="42" height="24" rx="6" fill="url(#g-grey)" stroke="{EDGE["grey"]}"/></g>')
s.text(x + 54, ly + 4, "没变的(调暗)", GREY, 12)
x += 54 + L.tw("没变的(调暗)", 12) + 34
s.raw(f'<rect x="{x}" y="{ly - 12}" width="42" height="24" rx="6" fill="{L.C["red"][0]}" fill-opacity="0.16" '
      f'stroke="{L.C["red"][1]}" stroke-width="1.6" stroke-dasharray="6,4"/>')
s.tag(x + 40, ly - 12, "删", "del")
s.text(x + 54, ly + 4, "删掉的", GREY, 12)
x = 30
for col, label in LEG:
    s.raw(f'<rect x="{x}" y="{ly + 22}" width="14" height="14" rx="4" fill="url(#g-{col})" stroke="{EDGE[col]}" stroke-width="1.2"/>')
    s.text(x + 22, ly + 34, label, GREY, 12)
    x += 22 + L.tw(label, 12) + 28

# ---- 固定位置(相对本行顶部 y) ----
SND = (290, 8, 270, 118)
RCV = (575, 8, 270, 118)
THR = (860, 8, 310, 118)
QA = (290, 136, 150, 80)      # 发送队列
GATE = (480, 136, 230, 80)    # 闸
QC = (850, 136, 320, 80)      # 排队处和网卡队列
TL_Y, TL_H, TL_W, TL_STEP = 230, 80, 200, 226   # 限额时间线：四张小卡


def at(box, y):
    x, dy, w, h = box
    return x, y + dy, w, h


def chk(box, lines, title=""):
    """估每行文字有没有超出卡片内宽(卡片宽 - 32)，超了打印警告。"""
    w = box[2] - 32
    for ln in lines:
        t = ln[1] if isinstance(ln, tuple) else ln
        if L.tw(t, 12) > w:
            print(f"警告：{title} 行太宽 {L.tw(t, 12):.0f}>{w}：{t}")


def card(box, y, color, title, lines, state=None, tag=None):
    x, yy, w, h = at(box, y)
    chk(box, lines, title)
    ls = [(LIGHT[color], t) for t in lines]
    s.ecard(x, yy, w, h, color, title, ls, state=state, tag=tag)


# ---------------- 上半部文字(每行一个时期) ----------------
SND_TXT = [
    ("发送内存上限(单位：字节)", ["0.98：所有连接共用，写死 8192", "1.1.0：改成 32767"]),
    ("发送 tcp_wmem(每条连接)", ["最小 4K、默认 16K、最大 128K", "发送缓冲区跟着拥塞窗口变大", "最大值：2.6.17 起最多 4 MB"]),
    None,
    ("发送 tcp_wmem(每条连接)", ["最大值 4 MB，且不超过按内存", "算的值(压力阈值的 1/128)"]),
]
SND_TXT[2] = SND_TXT[1]
RCV_TXT = [
    ("接收内存上限(单位：字节)", ["0.98：所有连接共用，写死 32767", "1.3.10：编译选项打开后 65535"]),
    ("接收 tcp_rmem(每条连接)", ["最小 4K、默认 87380、最大 174760", "按每个往返读走的量自己变大", "2.6.8 起默认打开(2.6.7 默认关)",
                                "最大值：2.6.17 起 4 MB，3.4 起 6 MB"]),
    None,
    ("接收 tcp_rmem(每条连接)", ["默认 131072(4.20 起，此前 87380)", "最大值 32 MB(6.16 起，此前 6 MB)，",
                                "且不超过按内存算的值", "第三篇实验机：最大 30545152 字节"]),
]
RCV_TXT[2] = RCV_TXT[1]
THR_TXT = [
    ("谁来定上限", ["0.99.13k：每条连接带自己的上限，", "程序用 SO_SNDBUF 最多改到 32767 字节", "2.1.37pre3：管理员能改，初值 32767"]),
    ("谁来定上限", ["内核在最小和最大之间自己挑", "tcp_mem：全机合计页数，按内存算", "默认 87380 的 3/4 是 65535", "4 MB 约是跨大陆 100 Mbps 所需"]),
    None,
    ("谁来定上限", ["内核在最小和最大之间自己挑", "tcp_mem：全机合计页数，按内存算"]),
]
THR_TXT[2] = THR_TXT[1]

LEFT = [
    ("1992 到 1998", "0.98 到 2.1.100pre1",
     ["所有连接共用两个写死的数", "后来每条连接各带一个", "管理员也能改了(2.1.37pre3)", "没有下面压太多先不交"]),
    ("2000 到 2012", "2.4.0-test7pre1 到 3.4",
     ["收、发、全机三组数", "内核在最小最大之间自己挑", "接收缓冲区也自己变大", "最大值 4 MB，再到 6 MB"]),
    ("2012 到 2015", "3.6 到 4.2",
     ["缓冲区自己变大后，一个连接", "能在本机排队处堆几兆字节", "加一道闸：下面压太多先不交", "限额改了三次"]),
    ("2018 到 2025", "4.20 到 6.16(7.0 仍如此)",
     ["接收默认值和最大值往上走", "限额 256K 到 1 MB 到 4 MB", "有节奏发送的连接先放开又收回"]),
]

for i, y in enumerate(ys):
    L.evo_left(s, y, HS[i], *LEFT[i])

    # ---- 上半部 ----
    st_snd = [None, "chg", "same", "same"][i]
    tg_snd = [None, "2.4.0-test7pre1", None, None][i]
    t, ls = SND_TXT[i]; card(SND, y, "purple", t, ls, st_snd, tg_snd)
    st_rcv = [None, "chg", "same", "chg"][i]
    tg_rcv = [None, "2.6.7", None, "4.20、6.16"][i]
    t, ls = RCV_TXT[i]; card(RCV, y, "purple", t, ls, st_rcv, tg_rcv)
    st_thr = [None, "new", "same", "same"][i]
    t, ls = THR_TXT[i]; card(THR, y, "blue", t, ls, st_thr, "三组数" if i == 1 else None)

    # ---- 下半部 ----
    if i < 2:
        x, yy, w, h = 290, y + 136, 880, 44
        with s.dim(1.0 if i == 0 else 0.45):
            s.raw(f'<rect x="{x}" y="{yy}" width="{w}" height="{h}" rx="11" fill="#ffffff" fill-opacity="0.03" '
                  f'stroke="{EDGE["grey"]}" stroke-width="1.4" stroke-dasharray="7,5"/>')
            s.text(x + w / 2, yy + 27, "下面压太多先不交：这一期还没有，2012 年(3.6)才加", WHITE, 14, "middle", "bold")
        continue

    dimmed = (i == 3)
    qa_state = "same" if dimmed else None
    qc_state = "same" if dimmed else None
    x, yy, w, h = at(QA, y)
    s.ecard(x, yy, w, h, "purple", "发送队列", [(LIGHT["purple"], "程序的数据先进这里")], state=qa_state)
    x, yy, w, h = at(QC, y)
    s.ecard(x, yy, w, h, "orange", "排队处和网卡队列",
            [(LIGHT["orange"], "整机的连接共用，排队的包等着被取走"), (LIGHT["orange"], "通知后，后台小任务接着交")], state=qc_state)
    x, yy, w, h = at(GATE, y)
    if i == 2:
        s.ecard(x, yy, w, h, "blue", "闸：超限额先不交",
                [(LIGHT["blue"], "每条连接在排队处和网卡队列里"), (LIGHT["blue"], "没被取走的数据超限额就停")],
                state="new", tag="3.6")
    else:
        s.ecard(x, yy, w, h, "blue", None,
                [(WHITE, "闸：限额怎么算"), (LIGHT["blue"], "3.19(2015)起：两个包的内存、"), (LIGHT["blue"], "约 1 毫秒的量取大，再不超过可调项")], state="same")
    # 箭头
    ctx = s.dim() if dimmed else None
    if ctx:
        ctx.__enter__()
    s.hl(440, 478, y + 176, color="w")
    s.hl(710, 848, y + 168, color="w", label="交下去", lx=779, ly=y + 161)
    s.hl(848, 710, y + 192, color="orange", label="取走一个包，通知一次", lx=779, ly=y + 208, lcolor=LIGHT["orange"])
    if ctx:
        ctx.__exit__(None, None, None)

    # ---- 限额时间线(四张小卡) ----
    if i == 2:
        cards = [
            ("3.6：每条连接约 128 KB", "新的限额，超过就先不交", ["bufferbloat：一个连接", "在排队处堆出 4 MB"], "3.6"),
            ("3.12：动态限额", "两个包，或 1 到 2 毫秒的量", ["固定值对低速太大、", "对高速太小"], "3.12"),
            ("3.13：退回", "可调项成最小值，131072 字节", ["wifi 和一种网卡", "吞吐倒退"], "3.13"),
            ("4.2：默认改成 256K", "应急的数，不是算出来的", ["Xen 虚拟网卡", "吞吐倒退 30%"], "4.2"),
        ]
        kinds = ["new"] * 4
    else:
        cards = [
            ("4.2 起：默认 256K", "每条连接的限额", [], None),
            ("5.0：默认改成 1 MB，放开", "有节奏发送的连接不受限额管", [], "5.0"),
            ("6.16：有节奏的连接又受管", None, ["多排约 2 毫秒，接收", "方量的往返时间偏大，", "接收缓冲区被撑大"], "6.16"),
            ("6.16：默认改成 4 MB", "每条连接的限额", ["网卡速度比 2018 年", "快了 4 倍"], "6.16"),
        ]
        kinds = ["same", "new", "new", "new"]
    for k, (title, sub, reasons, tg) in enumerate(cards):
        cx, cy = 290 + k * TL_STEP, y + TL_Y
        first = {}
        def body():
            s.card(cx, cy, TL_W, TL_H, "purple")
            s.text(cx + 14, cy + 22, title, WHITE, 12, weight="bold")
            ty = cy + 40
            if sub:
                s.text(cx + 14, ty, sub, GREY, 11.5)
                ty += 16
            first["y"] = ty
            for r in reasons:
                if L.tw(r, 11.5) + 32 > TL_W - 14:
                    print(f"警告：时间线卡片文字太宽：{r}")
                s.text(cx + 32, ty, r, LIGHT["red"], 11.5)
                ty += 15
            if ty - 15 > cy + TL_H - 4:
                print(f"警告：时间线卡片 {title} 文字超出卡片底 {ty - 15 - (cy + TL_H - 4):.0f}px")
        if kinds[k] == "same":
            with s.dim():
                body()
        else:
            body()
            if reasons:
                s.hl(cx + 12, cx + 28, first["y"] - 4, color="red", sw=1.8)
        if tg and kinds[k] != "same":
            s.tag(cx + TL_W - 8, cy, tg, "new")
    if i == 3:
        # 放开又收回：5.0 到 6.16
        s.hl(290 + 1 * TL_STEP + TL_W + 2, 290 + 2 * TL_STEP - 2, y + TL_Y + TL_H / 2, color="red", dash="4,3", sw=2)

L.evo_between(s, ys, 0, HS[0], "一个写死的数不合适")
L.evo_between(s, ys, 1, HS[1], "本机排队处堆出 4 MB")
L.evo_between(s, ys, 2, HS[2], "网卡更快、设备吞吐掉了")
s.save("04-evo-i.svg")
