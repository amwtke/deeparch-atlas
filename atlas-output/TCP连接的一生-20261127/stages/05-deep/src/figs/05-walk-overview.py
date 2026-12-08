#!/usr/bin/env python3
"""pics/05-walk-overview.svg：§3 总图，echo 实验的 16 步和 10 个包（4 个包进待办队列）。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "05-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

# ---------------- 道的位置 ----------------
LANES = {1: (138, 190), 2: (328, 180), 3: (508, 130), 4: (638, 180), 5: (818, 190)}
def lx(n): return LANES[n][0]
def lc(n): return LANES[n][0] + LANES[n][1] / 2
def card_box(n, narrow=None):
    x, w = LANES[n]
    if n == 5:
        return x + w - 6 - 164, 164
    return x + 6, (narrow or w - 12)
LANE_COL = {1: "blue", 2: "orange", 4: "orange", 5: "blue"}
SMALL = 130                      # 软中断道里"收下，进待办队列"小卡片的宽
RED = "#e05050"

# ---------------- 行 ----------------
PITCH, CH = 42, 36
SEGS = [("建 · 步骤 1 到 3", [0, 1, 2]), ("握手 · 步骤 4 到 8", [3, 4, 5, 6, 7, 8]),
        ("一次收发 · 步骤 9 到 13", [9, 10, 11, 12, 13, 14]), ("关闭 · 步骤 14 到 16", [15, 16, 17, 18, 19])]
ROWH = {12: 60, 18: 66, 19: 58}
PAD, GAP = 6, 8
TOP = 116
ry, seg_y = {}, []
y = TOP
for name, rows in SEGS:
    y0 = y; y += PAD
    for r in rows:
        ry[r] = y; y += ROWH.get(r, PITCH)
    y += PAD
    seg_y.append((y0, y - y0)); y += GAP
BOTTOM = y - GAP
H = BOTTOM + 112
W = 1200
s = L.Fig(W, H, "echo 实验的 16 步和 10 个包",
          "从上往下是时间，分建、握手、一次收发、关闭四段；中间一道是线上的 10 个包，红色的 4 个包进了待办队列，由程序处理；"
          "两端在同一台机器上，软中断借的是发包程序的时间。")

# ---------------- 道的底色和道名 ----------------
tint = {1: ("#4080c0", 0.07), 2: ("#c08040", 0.07), 3: ("#ffffff", 0.03), 4: ("#c08040", 0.07), 5: ("#4080c0", 0.07)}
for n, (x, w) in LANES.items():
    col, op = tint[n]
    s.raw(f'<rect x="{x}" y="{TOP - 8}" width="{w}" height="{BOTTOM - TOP + 8}" fill="{col}" fill-opacity="{op}"/>')
names = {1: ("客户端的程序", "blue"), 2: ("客户端一侧的软中断", "orange"), 3: ("线上(router 只转发)", "w"),
         4: ("服务端一侧的软中断", "orange"), 5: ("服务端的程序", "blue")}
for n, (t, col) in names.items():
    s.text(lc(n), TOP - 14, t, L.LIGHT.get(col, L.GREY), 12.5, "middle", "bold")
for cx, a, b in ((90, "客户端", "连接记录"), (1058, "服务端", "连接记录"), (1142, "服务端", "监听记录")):
    s.text(cx, TOP - 28, a, L.LIGHT["purple"], 12, "middle", "bold")
    s.text(cx, TOP - 14, b, L.LIGHT["purple"], 12, "middle", "bold")

# ---------------- 四段底板 ----------------
for (name, rows), (y0, h) in zip(SEGS, seg_y):
    s.raw(f'<rect x="20" y="{y0}" width="1160" height="{h}" rx="12" fill="#ffffff" fill-opacity="0.035" '
          f'stroke="#ffffff" stroke-opacity="0.12"/>')
    s.raw(f'<text transform="translate(40,{y0 + h / 2:g}) rotate(-90)" fill="{L.GREY}" font-size="13" '
          f'text-anchor="middle" font-weight="bold">{name}</text>')
for n in (2, 3, 4, 5):
    s.raw(f'<line x1="{lx(n)}" y1="{TOP - 8}" x2="{lx(n)}" y2="{BOTTOM}" stroke="#ffffff" stroke-opacity="0.07"/>')

def ctop(r): return ry[r] + 3
def cy(r): return ctop(r) + CH / 2
e = ctop

# ---------------- 连接记录细带 ----------------
BAND_C = (54, 78)
BAND_S = (1018, 80)
BAND_L = (1112, 62)
def seg(band, ya, yb, text, top=False, size=11.5):
    x, w = band
    s.raw(f'<rect x="{x}" y="{ya:g}" width="{w}" height="{yb - ya:g}" rx="6" fill="url(#g-purple)" '
          f'stroke="{L.EDGE["purple"]}" stroke-width="1.3"/>')
    if text:
        ty = ya + 22 if top else ya + (yb - ya) / 2 + 4
        s.text(x + w / 2, ty, text, L.WHITE, size, "middle", "bold")

# 客户端：步骤 4 出生，步骤 15 销毁
seg(BAND_C, e(3), e(6), "SYN_SENT")
seg(BAND_C, e(6) + 2, e(15), "ESTABLISHED")
seg(BAND_C, e(15) + 2, e(18), "FIN_WAIT1")
seg(BAND_C, e(18) + 2, e(18) + 32, "FIN_WAIT2")
s.tag(BAND_C[0] + BAND_C[1] - 6, e(3), "出生 4", "new")
s.tag(BAND_C[0] + BAND_C[1] - 6, e(18) + 34, "销毁 15", "del")
sy0, sy1 = e(18) + 48, ry[19] + 52
s.raw(f'<rect x="{BAND_C[0]}" y="{sy0}" width="{BAND_C[1]}" height="{sy1 - sy0}" rx="6" fill="url(#g-purple)" '
      f'fill-opacity="0.55" stroke="{L.EDGE["purple"]}" stroke-width="1.3" stroke-dasharray="5,3"/>')
for i, t in enumerate(["小记录", "TIME_WAIT", "留 60 秒"]):
    s.text(BAND_C[0] + BAND_C[1] / 2, sy0 + 22 + i * 17, t, L.WHITE, 11.5, "middle", "bold" if i == 1 else None)
# 服务端：步骤 7 出生，步骤 16 销毁
seg(BAND_S, e(7), e(16), "ESTABLISHED", top=True)
seg(BAND_S, e(16) + 2, e(17), "CLOSE_WAIT", top=True)
seg(BAND_S, e(17) + 2, e(19), "LAST_ACK", top=True)
seg(BAND_S, e(19) + 2, e(19) + 36, "CLOSE", top=True)
s.tag(BAND_S[0] + BAND_S[1] - 6, e(7), "出生 7", "new")
s.tag(BAND_S[0] + BAND_S[1] - 6, e(19) + 38, "销毁 16", "del")
# 监听：步骤 2 出生，一直在
seg(BAND_L, e(1), BOTTOM - PAD, "")
for yy in (e(4), e(11), e(16)):
    s.text(BAND_L[0] + BAND_L[1] / 2, yy + 14, "LISTEN", L.WHITE, 11.5, "middle", "bold")
s.tag(BAND_L[0] + BAND_L[1] - 6, e(1), "出生 2", "new")
s.text(BAND_L[0] + BAND_L[1] / 2, BOTTOM - PAD - 8, "一直在", L.GREY, 11.5, "middle")

# ---------------- 卡片 ----------------
def card(lane, r, lines, n=None, sub=None, kind=None, narrow=None):
    """kind: None 按道配色；"bq" 软中断收下进待办队列(红)；"pq" 程序处理待办队列(蓝加红描边)。"""
    col = {"bq": "red"}.get(kind) or LANE_COL[lane]
    x, w = card_box(lane, narrow or (SMALL if kind == "bq" else None))
    y = ctop(r)
    nl = len(lines) + (1 if sub else 0)
    h = max(CH, 14 * nl + 10)
    stroke = RED if kind == "pq" else L.EDGE[col]
    sw = 2 if kind == "pq" else 1.4
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="url(#g-{col})" '
          f'stroke="{stroke}" stroke-width="{sw}" filter="url(#sh)"/>')
    tx = x + 10
    if n is not None:
        s.badge(x + 19, y + CH / 2, n, col if kind != "pq" else "blue", r=11)
        tx = x + 36
    maxw = x + w - 4 - tx
    base = y + h / 2 + 4 - (nl - 1) * 7
    for i, ln in enumerate(lines):
        assert L.tw(ln, 12) <= maxw, (ln, L.tw(ln, 12), maxw)
        s.text(tx, base + i * 14, ln, L.WHITE, 12)
    if sub:
        assert L.tw(sub, 11.5) <= maxw, (sub, L.tw(sub, 11.5), maxw)
        s.text(tx, base + len(lines) * 14, sub, L.LIGHT[col] if kind != "pq" else L.GREY, 11.5)
    return x, w, h

def pkt(lane, r, to, label, connect_to=None, end_x=None, red=False, narrow=None):
    x, w = card_box(lane, narrow)
    right = lane < to
    x0 = x + w if right else x
    x1 = end_x if end_x else lc(to)
    yy = cy(r)
    d = f"M {x0} {yy} H {x1}" + (f" V {ctop(connect_to) - 1}" if connect_to is not None else "")
    s.flow(d, "red" if red else "orange", sw=2.8)
    s.text(lc(3), yy - 6, label, L.LIGHT["red" if red else "orange"], 12.5, "middle", "bold")

def wake(path):
    s.flow(path, "d", sw=2, dash="6,4")
def qarrow(path, label=None, lx_=None, ly_=None):
    s.flow(path, "red", sw=2, dash="6,4")
    if label:
        s.text(lx_, ly_, label, L.LIGHT["red"], 11.5, "middle")

X4R = card_box(4)[0] + card_box(4)[1]
X4S = card_box(4)[0] + SMALL
# 建
card(5, 0, ["服务端建三个对象"], 1)
card(5, 1, ["占端口，登记等连接"], 2)
card(5, 2, ["accept 睡下"], 3)
# 握手
card(1, 3, ["客户端发 SYN"], 4);                         pkt(1, 3, 4, "包 1  S", 4)
card(4, 4, ["记握到一半，回包 2"], 5, sub="借客户端 connect")
pkt(4, 4, 2, "包 2  S.", 5, end_x=lx(2) + 6 + SMALL / 2, red=True)
card(2, 5, ["收下，进待办队列"], sub="借客户端 connect", kind="bq")
card(1, 6, ["connect 里处理包 2", "变 ESTABLISHED"], 6, kind="pq")
qarrow(f"M {card_box(2)[0]} {cy(5)} H {lc(1)} V {ctop(6) - 1}", "程序放锁时处理", 288, cy(5) - 6)
pkt(1, 6, 4, "包 3  .", 7)
card(4, 7, ["建完整记录，叫醒"], 7, sub="借客户端 connect")
wake(f"M {X4R} {cy(7)} H {lc(5)} V {ctop(8) - 1}")
card(5, 8, ["accept 返回"], 8)
# 一次收发
card(1, 9, ["数据拷进内核"], 9)
card(1, 10, ["过检查，发包 4"], 10);                      pkt(1, 10, 4, "包 4  P. 6 字节", 11)
card(4, 11, ["收包 4，回包 5"], 11, sub="借客户端 write")
pkt(4, 11, 2, "包 5  .", 12, end_x=lx(2) + 6 + SMALL / 2, red=True)
wake(f"M {X4R} {cy(11)} H {lc(5)} V {ctop(12) - 1}")
card(2, 12, ["收下，进待办队列"], sub="借客户端 write", kind="bq")
card(1, 12, ["write 里处理包 5", "删底稿", "读走 6 字节"], 13, kind="pq", narrow=150)
qarrow(f"M {card_box(2)[0]} {cy(12)} H {card_box(1, 150)[0] + 150 + 1}")
card(5, 12, ["读走，写回"], 12)
s.flow(f"M {card_box(5)[0]} {cy(12)} H 486 V {ctop(13) - 1}", "orange", sw=2.8)
s.text(lc(3), cy(12) - 6, "包 6  P. 6 字节", L.LIGHT["orange"], 12.5, "middle", "bold")
card(2, 13, ["包 6 当场，回包 7"], 13, sub="借服务端 write")
pkt(2, 13, 4, "包 7  .", 14, end_x=lx(4) + 6 + SMALL / 2, red=True)
card(4, 14, ["收下，进待办队列"], sub="借服务端 write", kind="bq")
card(5, 14, ["write 里处理包 7"], 13, kind="pq")
qarrow(f"M {X4S} {cy(14)} H {card_box(5)[0] - 1}")
# 关闭
card(1, 15, ["close，发包 8"], 14);                       pkt(1, 15, 4, "包 8  F.", 16)
card(4, 16, ["收包 8"], 14, sub="借客户端 close")
card(5, 16, ["read 返回 0"], 14)
wake(f"M {X4R} {cy(16)} H {card_box(5)[0] - 1}")
card(5, 17, ["close，发包 9"], 15);                       pkt(5, 17, 2, "包 9  F.", 18)
card(2, 18, ["收包 9、发包 10"], 15, sub="借服务端 close")
pkt(2, 18, 4, "包 10  .", 19, end_x=lx(4) + 6 + SMALL / 2, red=True)
card(4, 19, ["收下，进待办队列"], sub="借服务端 close", kind="bq")
card(5, 19, ["close 里处理包 10", "记录销毁"], 16, kind="pq")
qarrow(f"M {X4S} {cy(19)} H {card_box(5)[0] - 1}")

# ---------------- 图例和说明 ----------------
gy = BOTTOM + 26
x = 34
for col, t in (("blue", "程序在系统调用里动"), ("orange", "软中断在收包时动"), ("purple", "连接记录")):
    s.raw(f'<rect x="{x}" y="{gy - 10}" width="30" height="20" rx="5" fill="url(#g-{col})" stroke="{L.EDGE[col]}" stroke-width="1.2"/>')
    s.text(x + 40, gy + 5, t, L.GREY, 12.5)
    x += 40 + L.tw(t, 12.5) + 30
s.flow(f"M {x} {gy} H {x + 44}", "orange", sw=2.8)
s.text(x + 54, gy + 5, "包（右是客户端到服务端）", L.GREY, 12.5)
x += 54 + L.tw("包（右是客户端到服务端）", 12.5) + 30
s.flow(f"M {x} {gy} H {x + 44}", "d", sw=2, dash="6,4")
s.text(x + 54, gy + 5, "叫醒睡着的程序", L.GREY, 12.5)
gy2 = gy + 28
x = 34
s.raw(f'<rect x="{x}" y="{gy2 - 10}" width="30" height="20" rx="5" fill="url(#g-red)" stroke="{L.EDGE["red"]}" stroke-width="1.2"/>')
s.flow(f"M {x + 38} {gy2} H {x + 82}", "red", sw=2, dash="6,4")
s.raw(f'<rect x="{x + 90}" y="{gy2 - 10}" width="30" height="20" rx="5" fill="url(#g-blue)" stroke="{RED}" stroke-width="1.8"/>')
s.text(x + 130, gy2 + 5, "进待办队列，由程序处理（红色的包：2、5、7、10）", L.GREY, 12.5)
s.text(34, gy2 + 30, "包 1、3、4、6、8、9 由软中断当场处理；包 2、5、7、10 到的时候程序占着连接记录，进待办队列，由程序放锁时处理。",
       L.GREY, 12.5)
s.text(34, gy2 + 50, "客户端的记录步骤 4 出生、步骤 15 销毁，换成留 60 秒的小记录；服务端这条连接的记录步骤 7 出生、步骤 16 在 close 里销毁；监听那一份步骤 2 出生，一直在。",
       L.GREY, 12.5)
s.save("05-walk-overview.svg")
