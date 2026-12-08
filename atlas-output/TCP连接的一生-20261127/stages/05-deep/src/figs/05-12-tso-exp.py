#!/usr/bin/env python3
"""pics/05-12-tso-exp.svg：§16 实验，同一份数据在哪里被拆、被拆几次（没改的内核对改过的内核，各两种网卡设置）。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "05-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

REDB, REDT = "#e05050", "#ff8888"
BLUE, BLUET = L.EDGE["blue"], L.LIGHT["blue"]
ORB, ORT = L.EDGE["orange"], L.LIGHT["orange"]
GRB, GRT = L.EDGE["green"], L.LIGHT["green"]
GREYT = "#8a95a5"

W = 1200
# ---- 版面常量 ----
TOP_Y, TOP_H = 76, 130
HDR_Y = 232
LANE_H = 124
LANE_Y = [244, 374, 566, 696]          # 四条泳道的顶
MID_Y, MID_H = 502, 58                 # 两组之间的箭头带
CMP_Y = LANE_Y[3] + LANE_H + 12
BOX_DY, BOX_H = 6, 112
# 五个位置的 x、宽（四条泳道完全一样）
POS = [(162, 180), (364, 206), (592, 180), (794, 180), (996, 176)]

H = CMP_Y + 112 + 134

s = L.Fig(W, H, "§16 实验：同一份数据，在哪里被拆、被拆几次",
          "四条路对着看，上面两条是没改的内核 7.0.0-lab00，下面两条是改过的 7.0.0-lab12；每个内核各有 default 和 off 两种网卡设置，同一样东西画在同一个位置。")


def warn(txt, size, limit, what=""):
    if L.tw(txt, size) > limit + 0.5:
        print("警告：行太宽", what, txt, round(L.tw(txt, size)), ">", limit)


def seq(x, y, parts, limit=None, what=""):
    """同一行依次画几段字：parts = [(字, 颜色, 字号, 粗细)]。"""
    x0 = x
    for txt, col, size, wt in parts:
        s.text(x, y, txt, col, size, weight=wt)
        x += L.tw(txt, size)
    if limit is not None and x - x0 > limit + 0.5:
        print("警告：行太宽", what, round(x - x0), ">", limit)
    return x


def box(x, y, w, color, stroke=None, sw=1.3, glow=False):
    if glow:
        s.raw(f'<rect x="{x - 4}" y="{y - 4}" width="{w + 8}" height="{BOX_H + 8}" rx="13" fill="{stroke}" fill-opacity="0.18"/>')
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{BOX_H}" rx="10" fill="url(#g-{color})" '
          f'stroke="{stroke or L.EDGE[color]}" stroke-width="{sw}" filter="url(#sh)"/>')


def pipe(x1, x2, y, t, color):
    """粗细表示一个包有多大：一段带箭头的粗线。"""
    hh = max(t / 2 + 3.5, 6)
    s.raw(f'<rect x="{x1}" y="{y - t / 2:.1f}" width="{x2 - x1 - 7}" height="{t}" fill="{color}"/>')
    s.raw(f'<path d="M{x2 - 9},{y - hh:.1f} L{x2},{y} L{x2 - 9},{y + hh:.1f} z" fill="{color}"/>')


# ================= 最上面：拓扑 =================
s.panel(20, TOP_Y, 1160, TOP_H, strong=True)
BX = TOP_Y + 8
BH = 90


def frame(x, w, name):
    s.raw(f'<rect x="{x}" y="{BX}" width="{w}" height="{BH}" rx="12" fill="#ffffff" fill-opacity="0.035" '
          f'stroke="#ffffff" stroke-opacity="0.22" stroke-width="1.2"/>')
    s.text(x + 12, BX + 20, name, L.GREY, 13, weight="bold")


def prog(x, text1, text2):
    s.raw(f'<rect x="{x}" y="{BX + 30}" width="148" height="52" rx="9" fill="url(#g-blue)" stroke="{BLUE}" stroke-width="1.3"/>')
    s.text(x + 10, BX + 51, text1, L.WHITE, 12.5, weight="bold")
    s.text(x + 10, BX + 70, text2, L.GREY, 12)


frame(30, 380, "client")
prog(42, "发送程序", "固定在 CPU0")
# client eth0 + 放大镜
ex, ew = 206, 194
s.raw(f'<rect x="{ex}" y="{BX + 30}" width="{ew}" height="52" rx="9" fill="url(#g-green)" stroke="{GRB}" stroke-width="1.5"/>')
s.text(ex + 10, BX + 49, "client eth0", L.WHITE, 12.5, weight="bold")
s.text(ex + 10, BX + 64, "tcpdump 抓包点", GRT, 11.5)
s.text(ex + 10, BX + 78, "在 veth 之前", L.GREY, 11.5)
mx, my = ex + ew - 30, BX + 56
s.raw(f'<circle cx="{mx}" cy="{my}" r="9" fill="none" stroke="{GRT}" stroke-width="2.4"/>')
s.raw(f'<path d="M{mx + 6.5},{my + 6.5} L{mx + 14},{my + 14}" stroke="{GRT}" stroke-width="3" stroke-linecap="round"/>')
s.flow(f"M {px if False else 190} {BX + 56} H {ex - 2}", "blue", sw=2.2)

frame(520, 200, "router")
s.text(620, BX + 50, "两对 veth", L.GREY, 12.5, "middle")
s.text(620, BX + 68, "没有延迟、没有丢包", L.GREY, 12, "middle")
s.text(620, BX + 84, "没有限速", L.GREY, 12, "middle")
frame(830, 340, "server")
prog(842, "接收程序", "固定在 CPU1")
s.raw(f'<rect x="1008" y="{BX + 30}" width="150" height="52" rx="9" fill="#ffffff" fill-opacity="0.05" stroke="#8a95a5" stroke-width="1.1"/>')
s.text(1018, BX + 51, "server eth0", L.WHITE, 12.5, weight="bold")
s.text(1018, BX + 70, "端口 9000", L.GREY, 12)
s.flow(f"M 990 {BX + 56} H 1006", "blue", sw=2.2)

# 链路
ly = BX + 56
for x1, x2, lab in [(410, 520, "10.0.1.2"), (720, 830, "10.0.2.2")]:
    s.raw(f'<line x1="{x1}" y1="{ly}" x2="{x2}" y2="{ly}" stroke="#8a95a5" stroke-width="5" stroke-linecap="round"/>')
    s.text((x1 + x2) / 2, ly - 10, lab, L.GREY, 12, "middle")
s.text(775, ly + 22, "端口 9000", L.GREY, 12, "middle")
s.text(600, TOP_Y + TOP_H - 6, "这是 veth，没有真网卡，下面的“线上”都是 client eth0 这个抓包点看到的。", GREYT, 11.5, "middle")

# ================= 列标题 =================
heads = ["client：tcp_write_xmit", "拆的位置", "client eth0（抓包点）", "server：tcp_v4_rcv", "结果（传 16 GiB）"]
for (x, w), h in zip(POS, heads):
    warn(h, 12, w, "列标题")
    s.text(x + w / 2, HDR_Y + 4, h, L.GREY, 12, "middle", "bold")

# ================= 四条泳道 =================
LANES = [
    dict(base=True, mode="default", note=["tso、gso 开", "gro 关"],
         tso="45", cont="8714 / 8721", per="1.06 / 1.06",
         p2="none", p2head="没有拆：veth 接受大容器，原样送到对端", skb="93 / 102", gso=None,
         avg="61671", mx="65160", pk="8714 / 8721", pkw=True,
         est="7322 / 8092", v4="13543 / 15648",
         thr="113", thr_r="88 到 137", cpu="152", cpu_r="121 到 184"),
    dict(base=True, mode="off", note=["tso、gso、gro 全关"],
         tso="45", cont="8858 / 9014", per="1.17 / 1.19",
         p2="gso", p2head=["validate_xmit_skb 里", "tcp_gso_segment", "一次切整个容器"], skb="612 / 599", gso="8759 / 8848",
         avg="1448", mx="1448", pk="371251 / 371313",
         est="273816 / 253204", v4="386990 / 388566",
         thr="22.2", thr_r="16.9 到 22.8", cpu="560", cpu_r="541 到 719"),
    dict(base=False, mode="default", note=["tso、gso 开", "gro 关"],
         tso="1", cont="371204 / 371204", per="2.7 / 3.2",
         p2="split", p2head="tcp_write_xmit 里 tso_fragment 一个包一个包地切", skb="366025 / 365455", gso=None,
         avg="1446", mx="1448", pk="371204 / 371204",
         est="364517 / 350511", v4="525307 / 502732",
         thr="6.8", thr_r="6.6 到 7.2", cpu="2291", cpu_r="2131 到 2344"),
    dict(base=False, mode="off", note=["tso、gso、gro 全关"],
         tso="1", cont="371204 / 371204", per="1.4 / 3.4",
         p2="split", p2head="同上：到抓包点已是 1448 字节的包，开关关不关没有区别", skb="368674 / 365554", gso=None,
         avg="1446", mx="1448", pk="371204 / 371204",
         est="364314 / 361095", v4="518530 / 522941",
         thr="6.9", thr_r="6.1 到 7.3", cpu="2297", cpu_r="2129 到 2540"),
]


def lane(i, d):
    y0 = LANE_Y[i]
    base = d["base"]
    acc = BLUE if base else REDB
    s.raw(f'<rect x="20" y="{y0}" width="1160" height="{LANE_H}" rx="14" fill="#ffffff" fill-opacity="0.028"/>')
    s.raw(f'<rect x="20" y="{y0 + 12}" width="5" height="{LANE_H - 24}" rx="2.5" fill="{acc}"/>')
    # 泳道名
    s.text(36, y0 + 28, "没改的内核" if base else "改过的内核", L.WHITE, 13.5, weight="bold")
    s.text(36, y0 + 47, "7.0.0-lab00" if base else "7.0.0-lab12", BLUET if base else REDT, 12, weight="bold")
    s.pill(36, y0 + 54, d["mode"], "blue" if base else "red", w=70, size=12)
    for k, ln in enumerate(d["note"]):
        s.text(36, y0 + 98 + k * 15, ln, GREYT, 11.5)
    by = y0 + BOX_DY
    mid = by + 48
    # ---- 数据线（先画，盒子盖在上面）----
    (x1, w1), (x2, w2), (x3, w3), (x4, w4), (x5, w5) = POS
    big_after = d["p2"] in ("none",)
    t2 = 10 if big_after else 3
    pipe(x1 + w1, x2, mid, 10, BLUE)
    pipe(x2 + w2, x3, mid, t2, BLUE)
    pipe(x3 + w3, x4, mid, t2, BLUE)
    # ---- P1 ----
    changed = not base
    box(x1, by, w1, "blue", stroke=REDB if changed else None, sw=2.6 if changed else 1.3, glow=changed)
    ix = x1 + 12
    seq(ix, by + 22, [("tcp_tso_segs 平均 ", L.GREY, 11.5, None),
                      (d["tso"], REDT if changed else BLUET, 18 if changed else 16, "bold")], w1 - 24, "P1 tso")
    s.text(ix, by + 46, "容器数", L.GREY, 11.5)
    seq(ix, by + 65, [(d["cont"], REDT if changed and False else L.WHITE, 15, "bold"), (" 个", L.GREY, 11.5, None)], w1 - 24, "P1 容器")
    seq(ix, by + 90, [("每趟 ", GREYT, 11.5, None), (d["per"], L.GREY, 11.5, None), (" 个容器", GREYT, 11.5, None)], w1 - 24, "P1 每趟")
    # ---- P2 ----
    col2 = {"none": "grey", "gso": "orange", "split": "red"}[d["p2"]]
    box(x2, by, w2, col2, stroke=REDB if d["p2"] == "split" else None, sw=2.6 if d["p2"] == "split" else 1.3,
        glow=d["p2"] == "split")
    hc = {"none": L.GREY, "gso": L.WHITE, "split": L.WHITE}[d["p2"]]
    for k, ln in enumerate(d["p2head"] if isinstance(d["p2head"], list) else L.wrap(d["p2head"], 11.5, w2 - 24)):
        warn(ln, 11.5, w2 - 24, "P2 头")
        s.text(x2 + 12, by + 19 + k * 15, ln, hc, 11.5, weight="bold" if k == 0 and d["p2"] != "none" else None)
    ry = by + 80
    if d["p2"] == "gso":
        s.text(x2 + 12, ry - 14, "tcp_gso_segment 调用", ORT, 11.5, weight="bold")
        seq(x2 + 12, ry + 5, [(d["gso"], ORT, 16, "bold"), (" 次", L.GREY, 11.5, None)], w2 - 24, "P2 gso")
        seq(x2 + 12, ry + 26, [("skb_split ", GREYT, 11.5, None), (d["skb"], L.GREY, 11.5, None), (" 次", GREYT, 11.5, None)], w2 - 24, "P2 skb")
    elif d["p2"] == "split":
        s.text(x2 + 12, ry - 14, "skb_split 调用", REDT, 11.5, weight="bold")
        seq(x2 + 12, ry + 5, [(d["skb"], REDT, 16, "bold"), (" 次", L.GREY, 11.5, None)], w2 - 24, "P2 skb")
        s.text(x2 + 12, ry + 26, "tcp_gso_segment 没被调用", GREYT, 11.5)
    else:
        s.text(x2 + 12, ry - 14, "skb_split 调用", L.GREY, 11.5)
        seq(x2 + 12, ry + 5, [(d["skb"], L.WHITE, 15, "bold"), (" 次", L.GREY, 11.5, None)], w2 - 24, "P2 skb")
    # ---- P3 抓包点 ----
    box(x3, by, w3, "green")
    ix = x3 + 12
    seq(ix, by + 22, [("平均 ", L.GREY, 11.5, None), (d["avg"], GRT, 17, "bold"), (" 字节", L.GREY, 11.5, None)], w3 - 24, "P3 平均")
    seq(ix, by + 44, [("最大 ", L.GREY, 11.5, None), (d["mx"], GRT, 17, "bold"), (" 字节", L.GREY, 11.5, None)], w3 - 24, "P3 最大")
    s.text(ix, by + 68, "发出的包", L.GREY, 11.5)
    seq(ix, by + 88, [(d["pk"], L.WHITE, 15, "bold"), (" 个", L.GREY, 11.5, None)], w3 - 24, "P3 发出")
    # ---- P4 server ----
    box(x4, by, w4, "grey")
    ix = x4 + 12
    s.text(ix, by + 19, "tcp_rcv_established", L.GREY, 11.5)
    seq(ix, by + 39, [(d["est"], L.WHITE, 15, "bold"), (" 次", L.GREY, 11.5, None)], w4 - 24, "P4 est")
    s.text(ix, by + 55, "（收数据的那一侧）", GREYT, 11.5)
    s.text(ix, by + 73, "tcp_v4_rcv（全机）", L.GREY, 11.5)
    seq(ix, by + 93, [(d["v4"], L.WHITE, 15, "bold"), (" 次", L.GREY, 11.5, None)], w4 - 24, "P4 v4")
    # ---- P5 结果 ----
    box(x5, by, w5, "grey")
    ix = x5 + 12
    rc = BLUET if base else REDT
    s.text(ix, by + 18, "吞吐", L.GREY, 11.5)
    seq(ix, by + 38, [(d["thr"], rc, 19, "bold"), (" Gbit/s", L.GREY, 11.5, None)], w5 - 24, "P5 吞吐")
    s.text(ix, by + 52, f"（{d['thr_r']}）", GREYT, 11.5)
    s.text(ix, by + 72, "全机 CPU", L.GREY, 11.5)
    seq(ix, by + 92, [(d["cpu"], rc, 19, "bold"), (" 毫秒每 GiB", L.GREY, 11.5, None)], w5 - 24, "P5 CPU")
    s.text(ix, by + 106, f"（{d['cpu_r']}）", GREYT, 11.5)


for i, d in enumerate(LANES):
    lane(i, d)

# ================= 两组之间：红色竖箭头 =================
s.raw(f'<rect x="20" y="{MID_Y}" width="1160" height="{MID_H}" rx="12" fill="{REDB}" fill-opacity="0.06" '
      f'stroke="{REDB}" stroke-opacity="0.35" stroke-dasharray="6,4"/>')
ay0, ay1 = MID_Y + 8, MID_Y + MID_H - 6
s.flow(f"M 260 {ay0} V {ay1}", "red", sw=3.4)
s.text(278, MID_Y + 25, "default：容器数 8714 变成 371204", REDT, 13, weight="bold")
s.text(278, MID_Y + 44, "没改的 default 对改过的 default", GREYT, 11.5)
s.flow(f"M 640 {ay0} V {ay1}", "red", sw=3.4)
la = L.wrap("off：拆的位置从 validate_xmit_skb 里的一次，变成 tso_fragment 里每个包一次", 12.5, 510)
for k, ln in enumerate(la):
    warn(ln, 12.5, 510, "红箭头")
    s.text(658, MID_Y + 25 + k * 19, ln, REDT, 12.5, weight="bold")

# ================= 对比带 =================
cy = CMP_Y
s.raw(f'<rect x="20" y="{cy}" width="1160" height="112" rx="12" fill="#ffffff" fill-opacity="0.07" stroke="#ffffff" stroke-opacity="0.18"/>')
s.text(38, cy + 24, "四条路的数", L.WHITE, 14, weight="bold")
cols = [330, 530, 730, 930]
names = [("没改 default", BLUET), ("没改 off", BLUET), ("改过 default", REDT), ("改过 off", REDT)]
for x, (nm, c) in zip(cols, names):
    s.text(x, cy + 24, nm, c, 12, weight="bold")
rows = [("吞吐", "Gbit/s", ["113", "22.2", "6.8", "6.9"]),
        ("全机 CPU", "毫秒每 GiB", ["152", "560", "2291", "2297"]),
        ("交给 __tcp_transmit_skb 的容器数", "个", ["8714", "8858", "371204", "371204"])]
for k, (lab, un, vals) in enumerate(rows):
    y = cy + 52 + k * 25
    s.text(38, y, lab, L.GREY, 12)
    for x, v, (_, c) in zip(cols, vals, names):
        seq(x, y, [(v, c, 16, "bold"), (" " + un, L.GREY, 11.5, None)], 190, "对比带")

# ================= 最下面 =================
ny = cy + 112 + 24
notes = ["1  吞吐和 CPU 只看量级和范围：两台实验机有时同时在跑；没改的 default 第一遍三次是 88 到 92 Gbit/s，第二遍是 134 到 137 Gbit/s。",
         "2  次数类的量是 512 MiB 那一遍，写成第一遍 / 第二遍；吞吐和 CPU 是传 16 GiB 的 6 个值，取中位数，小字是最小到最大。",
         "3  四个口的 generic-receive-offload 全程是 off，接收时的合并没有测。“容器数”指交给 __tcp_transmit_skb 的次数。"]
for k, t in enumerate(notes):
    warn(t, 11.5, 1130, "注")
    s.text(36, ny + k * 17, t, GREYT, 11.5)
sent = "没改的 default 里没有任何东西拆大容器；改过的内核在 tso_fragment 里一个包一个包地切，skb_split 约 36.6 万次，约等于发出的包数，吞吐从 113 降到 6.8 Gbit/s。"
warn(sent, 13, 1130, "结论")
s.text(36, ny + 62, sent, L.WHITE, 13)

# 线粗细的图例
lx = 36
s.raw(f'<rect x="{lx}" y="{ny + 83}" width="26" height="10" fill="{BLUE}"/>')
s.text(lx + 34, ny + 92, "粗线：大容器（最大 65160 字节）", L.GREY, 11.5)
s.raw(f'<rect x="{lx + 290}" y="{ny + 86}" width="26" height="3" fill="{BLUE}"/>')
s.text(lx + 324, ny + 92, "细线：1448 字节的包", L.GREY, 11.5)

s.save("05-12-tso-exp.svg")
