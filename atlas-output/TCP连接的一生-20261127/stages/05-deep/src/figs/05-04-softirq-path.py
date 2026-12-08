#!/usr/bin/env python3
"""pics/05-04-softirq-path.svg：§8 一个包怎么走到 CPU 2 的软中断，在哪里被停下（源码里的那条路）。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "05-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

W, H = 1200, 1222
s = L.Fig(W, H, "§8 一个包怎么走到 CPU 2 的软中断，在哪里被停下",
          "上排是包从发包程序走到 CPU 2 的收包队列；中间一框是 CPU 2 上软中断一轮一轮轮询；"
          "红色是这次改的两处；最下一排是原来停下以后的去处")

REDB, REDT = "#e05050", "#ffb0b0"
ORT = L.LIGHT["orange"]
PAD = 12
KIND = {"t": (14, 21, L.WHITE, "bold"), "b": (12, 18, L.GREY, None), "f": (11.5, 16, None, None),
        "g": (11.5, 16, "#8a95a5", None), "r": (12, 18, REDT, "bold"), "o": (13, 20, ORT, "bold"), "d": (13, 20, L.WHITE, "bold")}


def blk(x, y, w, color, items, h=None, tag=None, tagcolor=None):
    """渐变卡片自动排版。items: (kind, 文字)；kind 见 KIND，("sp", n) 留白。返回底边 y。"""
    inner = w - 2 * PAD
    out, cy = [], y + 27
    for kind, txt in items:
        if kind == "sp":
            cy += txt
            continue
        size, gap, col, wt = KIND[kind]
        col = col or L.LIGHT[color]
        for ln in L.wrap(txt, size, inner):
            out.append((cy, ln, col, size, wt))
            cy += gap
    hh = max(h or 0, cy - y + 4)
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{hh}" rx="11" fill="url(#g-{color})" '
          f'stroke="{L.EDGE[color]}" stroke-width="1.4" filter="url(#sh)"/>')
    for ty, ln, col, size, wt in out:
        s.text(x + PAD, ty, ln, col, size, weight=wt)
    if tag:
        ctag(x + w - 8, y, tag, tagcolor or "blue")
    return y + hh


def ctag(x, y, text, color, size=11.5):
    w = L.tw(text, size) + 14
    fill, stroke, tcol = L.C[color]
    s.raw(f'<rect x="{x - w:.1f}" y="{y - 10}" width="{w:.1f}" height="19" rx="9.5" fill="{fill}" stroke="{stroke}" stroke-width="1.2"/>')
    s.text(x - w / 2, y + 3.5, text, tcol, size, "middle", "bold")


def decision(x, y, w, h, items):
    """被改的判断：红色粗边框，右上角小标签“这次改的”，左上角一个小菱形。"""
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="url(#g-red)" stroke="{REDB}" stroke-width="3.2" filter="url(#sh)"/>')
    dx, dy = x + 20, y + 24
    s.raw(f'<path d="M{dx},{dy - 11} L{dx + 11},{dy} L{dx},{dy + 11} L{dx - 11},{dy} z" fill="{REDB}"/>')
    s.text(dx, dy + 4.5, "?", "#0a0c10", 13, "middle", "bold")
    ctag(x + w - 10, y, "这次改的", "red", 12)
    cy = y + 28
    for kind, txt in items:
        if kind == "sp":
            cy += txt
            continue
        size, gap, col, wt = KIND[kind]
        col = col or L.WHITE
        tx = x + 40 if kind in ("t", "d") else x + 16
        for ln in L.wrap(txt, size, w - (tx - x) - 24):
            s.text(tx, cy, ln, col, size, weight=wt)
            cy += gap
    if cy > y + h:
        print("警告：判断卡片内容超出", cy - y - h)


# ============================== 第一排 ==============================
R1 = 84
s.panel(20, R1, 1160, 214, "第一排  谁在动：发包程序所在的 CPU 0、1、3，借的是发包程序的时间", strong=True)
CY1 = R1 + 42
X1, W1 = 36, 270
X2, W2 = 376, 380
X3, W3 = 876, 294
H1 = 156
blk(X1, CY1, W1, "blue", [("t", "灌包程序 flood 调 send"), ("f", "CPU 0、1、3"), ("sp", 4),
                          ("b", "包先经过 client、router 两个命名空间的虚拟网卡，在发包程序所在的 CPU 上走完"),
                          ("g", "读源码得到的，日志里没有逐跳跟踪")], h=H1)
s.badge(X1 + 6, CY1 + 2, 1, "blue", r=11)
# 卡片 2：队列
blk(X2, CY1, W2, "blue", [("t", "放进 CPU 2 的收包队列"), ("f", "enqueue_to_backlog"), ("g", "net/core/dev.c:5345")], h=H1)
s.badge(X2 + 6, CY1 + 2, 2, "blue", r=11)
qy = CY1 + 84
s.raw(f'<rect x="{X2 + 12}" y="{qy - 8}" width="{W2 - 24}" height="62" rx="8" fill="url(#g-purple)" stroke="{L.EDGE["purple"]}" stroke-width="1.2"/>')
s.slots(X2 + 22, qy + 2, "ppppppppppppp", 13, 4)
s.text(X2 + 22 + 13 * 17 + 8, qy + 13, "input_pkt_queue", L.LIGHT["purple"], 11.5, weight="bold")
s.text(X2 + 22, qy + 34, "满 1000 个就丢", REDT, 13, weight="bold")
s.text(X2 + 22 + L.tw("满 1000 个就丢", 13) + 8, qy + 34, "max_backlog，net/core/hotdata.c:19", L.GREY, 11.5)
s.text(X2 + 22, qy + 50, "判断在 net/core/dev.c:5363", "#8a95a5", 11.5)
# 卡片 3：叫 CPU 2
blk(X3, CY1, W3, "orange", [("t", "队列从空变非空，叫 CPU 2"), ("f", "napi_schedule_rps"), ("g", "net/core/dev.c:5256"), ("sp", 4),
                            ("b", "队列从空变成非空的那一刻，才发核间中断叫 CPU 2 来收")], h=H1)
s.badge(X3 + 6, CY1 + 2, 3, "orange", r=11)
# 箭头
s.hl(X1 + W1 + 2, X2 - 2, CY1 + 78, color="blue", sw=2.6)
ay = CY1 + 112
s.hl(X2 + W2 + 2, X3 - 2, ay, color="blue", sw=2.6)
for i, t in enumerate(["RPS 指到", "CPU 2，发", "核间中断", "（IPI）"]):
    s.text((X2 + W2 + X3) / 2, ay - 52 + i * 15, t, L.LIGHT["blue"], 11.5, "middle")

# ============================== 第二排 ==============================
R2 = R1 + 214 + 32          # 330
HX, HW = 814, 338            # 判断卡片
LX, LW = 444, 300            # 回环框
HH = 190                     # 一个判断卡片的高
STACK = 2 * HH + 12          # 346
R2H = 44 + STACK + 36
s.panel(20, R2, 1160, R2H, None, strong=True)
s.text(150, R2 + 24, "第二排  谁在动：CPU 2 的收包软中断（借当时正在 CPU 2 上的任务的时间）", L.DIM, 12.5, weight="bold")
CY2 = R2 + 44
# 3 → 4 ：橙色，经过两排之间
bx = X3 + W3 / 2
mid1 = R1 + 214 + 20
c4x, c4w = 36, 164
# 卡片 4
b4 = blk(c4x, CY2, c4w, "orange", [("t", "CPU 2 被叫起来"), ("f", "rps_trigger_softirq"), ("g", "net/core/dev.c:5226"), ("sp", 4),
                                   ("b", "把收包队列的轮询对象挂上链表，并置上收包软中断")], h=0)
s.badge(c4x + 6, CY2 + 2, 4, "orange", r=11)
py = b4 - 52
s.raw(f'<rect x="{c4x + 12}" y="{b4 + 8}" width="{c4w - 24}" height="36" rx="8" fill="url(#g-purple)" stroke="{L.EDGE["purple"]}" stroke-width="1.2"/>')
s.text(c4x + c4w / 2, b4 + 24, "poll_list", L.LIGHT["purple"], 11.5, "middle", "bold")
s.text(c4x + c4w / 2, b4 + 39, "← backlog", L.GREY, 11.5, "middle")
s.flow(f"M {bx} {CY1 + H1 + 2} V {mid1} H {c4x + c4w / 2} V {CY2 - 2}", "orange", sw=2.6)
s.text(bx - 12, mid1 - 6, "核间中断到了 CPU 2，处理函数是 rps_trigger_softirq", L.LIGHT["orange"], 11.5, "end")
# 卡片 5
c5x, c5w = 218, 206
b5 = blk(c5x, CY2, c5w, "blue", [("t", "软中断一次进来"), ("f", "handle_softirqs"), ("g", "kernel/softirq.c:579"),
                                 ("f", "调 net_rx_action"), ("g", "net/core/dev.c:7890"), ("sp", 6),
                                 ("b", "进来先定两个上限："), ("o", "budget = 300"), ("g", "netdev_budget，net/core/hotdata.c:14"), ("sp", 4),
                                 ("o", "time_limit = 现在 + 2 个滴答"),
                                 ("g", "netdev_budget_usecs = 2000 微秒，HZ 为 1000，net/core/hotdata.c:16")], h=0)
s.badge(c5x + 6, CY2 + 2, 5, "blue", r=11)
s.hl(c4x + c4w + 2, c5x - 2, CY2 + 60, color="orange", sw=2.6)
# 回环框
s.raw(f'<rect x="{LX}" y="{CY2}" width="{LW}" height="{STACK}" rx="13" fill="#4080c0" fill-opacity="0.08" stroke="{L.EDGE["blue"]}" stroke-width="1.6" stroke-dasharray="8,5"/>')
s.text(LX + 12, CY2 + 24, "循环：每次取 list 里的", L.LIGHT["blue"], 13, weight="bold")
s.text(LX + 12, CY2 + 42, "第一个对象", L.LIGHT["blue"], 13, weight="bold")
s.hl(c5x + c5w + 2, LX - 2, CY2 + 60, color="orange", sw=2.6)
ba = blk(LX + 12, CY2 + 54, LW - 24, "blue", [("t", "轮询一个对象"), ("f", "__napi_poll"), ("g", "net/core/dev.c:7695"),
                                              ("f", "调 process_backlog"), ("g", "net/core/dev.c:6623"), ("sp", 6),
                                              ("o", "一轮最多取 64 个"), ("g", "dev_rx_weight，net/core/hotdata.c:22；存在 weight 里"), ("sp", 4),
                                              ("b", "每个包交给 __netif_receive_skb（net/core/dev.c:6274），往上是 IP 层、UDP 层")], h=0)
bb_y = ba + 22
bb = blk(LX + 12, bb_y, LW - 24, "blue", [("t", "从 budget 里减掉"), ("b", "这次收的包数")], h=0)
s.vl(LX + LW / 2, ba + 1, bb_y - 1, color="orange", sw=2.4)
s.text(LX + LW / 2, bb + 22, "改过的内核：不返回，", REDT, 12, "middle", "bold")
s.text(LX + LW / 2, bb + 40, "队列不空就一直在这里", REDT, 12, "middle", "bold")
print("回环框内容底边", bb, "框底", CY2 + STACK)

# 判断卡片
Y1 = CY2
Y2 = CY2 + HH + 12
decision(HX, Y1, HW, HH, [
    ("d", "list 空了，repoll 里还有用满额度的对象？"), ("g", "net/core/dev.c:7912 到 7925"), ("sp", 4),
    ("r", "改的第二处：repoll 并回 list，continue，在这一次调用里接着轮询"), ("sp", 3),
    ("g", "原来：走到 7925 行 break，退出循环")])
decision(HX, Y2, HW, HH, [
    ("d", "budget 用完了，或者到了 time_limit？"), ("g", "net/core/dev.c:7935"), ("sp", 4),
    ("r", "改的第一处：0 &&，永远不成立"), ("sp", 3),
    ("g", "原来：记一次 time_squeeze（net/core/dev.c:7938），退出循环")])
gx1, gx2 = LX + LW, HX
# 回环 → 判断（橙色）
for yy, lab in ((Y1 + 40, "list 空了"), (Y2 + 40, "轮询完")):
    s.hl(gx1 + 2, gx2 - 2, yy, color="orange", sw=2.4)
    s.text((gx1 + gx2) / 2, yy - 7, lab, L.LIGHT["orange"], 11.5, "middle")
# 红色回到回环框
for yy, lab in ((Y1 + 130, "是（改过）"), (Y2 + 130, "不成立")):
    s.hl(gx2 - 2, gx1 + 2, yy, color="red", sw=2.8)
    s.text((gx1 + gx2) / 2, yy - 7, lab, REDT, 11.5, "middle")

# ============================== 第三排 ==============================
R3 = R2 + R2H + 40
s.panel(20, R3, 1160, 290, None, strong=True)
s.text(190, R3 + 24, "第三排  谁在动：左边是没改的内核里退出以后的去处，右边是改过的内核", L.DIM, 12.5, weight="bold")
CY3 = R3 + 48
# 原来的退出：从两个判断右边汇到一条线，到卡片 8
busx = 1166
liney = R2 + R2H + 20
s.flow(f"M {HX + HW} {Y1 + 86} H {busx} V {liney} H 151 V {CY3 - 2}", "d", sw=2.4, dash="7,5")
s.flow(f"M {HX + HW} {Y2 + 86} H {busx}", "d", sw=2.4, dash="7,5", head=False)
s.text(700, liney - 7, "原来：这两个判断一成立，就从这里退出循环（虚线是原来的走法）", L.GREY, 11.5, "middle")
c8x, c8w = 36, 230
b8 = blk(c8x, CY3, c8w, "blue", [("t", "退出，放回链表，重新置软中断标记"), ("g", "net/core/dev.c:7945 到 7949")], h=0,
         tag="没改的内核")
c10x, c10w = 292, 320
b10 = blk(c10x, CY3, c10w, "blue", [("t", "外面一层 handle_softirqs 再判断"), ("f", "kernel/softirq.c:543、544，637 到 646"), ("sp", 4),
                                    ("o", "外层上限：2 毫秒、10 次"), ("b", "又有活、没到 2 毫秒、没有别的任务要调度、重启不到 10 次，就再来一轮"), ("sp", 4),
                                    ("b", "否则叫醒 ksoftirqd"), ("g", "wakeup_softirqd 在 645 行")], h=0)
c11x, c11w = 636, 250
b11 = blk(c11x, CY3, c11w, "green", [("t", "ksoftirqd/2 线程里接着收"), ("g", "kernel/softirq.c:1055 到 1068"), ("sp", 4),
                                     ("b", "每次跑完 cond_resched，调度器才能把 CPU 切给别的程序"), ("sp", 6),
                                     ("o", "91207 / 91841 次"), ("b", "300 条规则：net_rx_action 在 ksoftirqd/2 里跑的次数"),
                                     ("g", "base-bt-r300-flood.log 的 @comm[ksoftirqd/2]、@runs")], h=0)
c9x, c9w = 910, 260
b9 = blk(c9x, CY3, c9w, "red", [("t", "不返回：CPU 2 上的程序都等着"),
                                ("b", "软中断运行期间调度器不能把 CPU 切走"), ("g", "读源码得到的，没有单独量"), ("sp", 6),
                                ("o", "只进来 8 次"), ("b", "300 条规则：net_rx_action 的次数"),
                                ("o", "6001655 微秒"), ("b", "一次最长"),
                                ("o", "5917695 个包"), ("b", "一次最多收的包数"),
                                ("g", "mod-bt-r300-flood.log 的 @runs、@max_us、@max_pkts")], h=0, tag="改过的内核", tagcolor="red")
bot3 = max(b8, b10, b11, b9)
print("第三排内容底边", bot3, "底板底", R3 + 290)
s.hl(c8x + c8w + 2, c10x - 2, CY3 + 40, color="orange", sw=2.6)
s.hl(c10x + c10w + 2, c11x - 2, CY3 + 40, color="orange", sw=2.6)
# 红：不返回
s.vl(1030, Y2 + HH + 2, CY3 - 2, color="red", sw=2.8)
s.text(1022, liney + 20, "改过的内核：回环框里出不来", REDT, 11.5, "end")

# ============================== 脚注 ==============================
fy = R3 + 290 + 24
s.text(40, fy, "里层和外层", L.WHITE, 12.5, weight="bold")
for i, ln in enumerate(L.wrap("外层的 2 毫秒、10 次对这条路一直在起作用；里层的 300 个包、2 个滴答没有轮到（time_squeeze 增量所有 23 遍都是 0，来自各遍 summary 的 cpu2_time_squeeze_delta）。", 11.5, 540)):
    s.text(40, fy + 20 + i * 16, ln, L.GREY, 11.5)
s.text(620, fy, "对应的硬条件", L.WHITE, 12.5, weight="bold")
for i, ln in enumerate(L.wrap("最接近 C8·一台机器上很多程序：CPU 是大家共用的，收包不算在任何程序头上，调度器管不到它，所以要有上限。", 11.5, 540)):
    s.text(620, fy + 20 + i * 16, ln, L.GREY, 11.5)
print("需要高度", fy + 20 + 3 * 16 + 14)
s.save("05-04-softirq-path.svg")
