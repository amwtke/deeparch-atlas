#!/usr/bin/env python3
"""§16 网卡一侧的拆、合、分：从 1995 到今天变了几次。写出 pics/04-evo-l.svg。
内容取自 src/parts/16-l.md 和 16-l.extra.md 的"图的规格"。用法：python3 figs/04-evo-l.py
"""
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "04-figlib.py")
L = importlib.util.module_from_spec(_sp)
_sp.loader.exec_module(L)
LIGHT, EDGE, GREY, DIM, WHITE, C, tw = L.LIGHT, L.EDGE, L.GREY, L.DIM, L.WHITE, L.C, L.tw

ROW_H, GAP, TOP, N = 280, 44, 92, 4
bottom = TOP + N * ROW_H + (N - 1) * GAP
STRIP_Y, STRIP_H = bottom + 14, 72
ly = STRIP_Y + STRIP_H + 30
H = ly + 56

s = L.Fig(1200, H,
          "§16 网卡一侧的拆、合、分：从 1995 到今天变了几次",
          "每一行是一个时期。三列是发的时候拆、收的时候合、多个 CPU 怎么分，每列上层是内核做的，下层是网卡做的。"
          "绿色标签是这一期新加的，灰掉的是没变的，红色虚线是删掉的")
ys = [TOP + i * (ROW_H + GAP) for i in range(N)]
for y in ys:
    s.panel(L.PANEL_X, y, L.PANEL_W, ROW_H, strong=True)
    s.raw(f'<line x1="{L.RIGHT_X - 10}" y1="{y + 14}" x2="{L.RIGHT_X - 10}" y2="{y + ROW_H - 14}" '
          f'stroke="#ffffff" stroke-opacity="0.10" stroke-width="1"/>')

# ---- 固定位置(相对本行顶部 y) ----
COLS = [("发的时候：拆", 290, 240), ("收的时候：合", 544, 350), ("多个 CPU 怎么分：分", 908, 258)]
KB, NB = (24, 104), (134, 88)          # 内核层、网卡层底条 (y 偏移, 高)
KC, NC = (28, 96), (138, 80)           # 内核层、网卡层卡片
CARD = {"chai": (312, 210), "lro": (566, 156), "gro": (730, 156), "hewide": (566, 320), "fen": (930, 228)}


def warn(msg):
    print("警告：", msg)


def bands(y):
    for name, x0, w in COLS:
        s.text(x0 + 4, y + 17, name, WHITE, 13, weight="bold")
        for (dy, h), col, lab in ((KB, "blue", "内核"), (NB, "orange", "网卡")):
            s.raw(f'<rect x="{x0}" y="{y + dy}" width="{w}" height="{h}" rx="8" fill="{EDGE[col]}" fill-opacity="0.08"/>')
            cy = y + dy + h / 2
            s.raw(f'<text x="{x0 + 11}" y="{cy}" transform="rotate(-90 {x0 + 11} {cy})" text-anchor="middle" '
                  f'dominant-baseline="central" fill="{LIGHT[col]}" font-size="11.5" font-weight="bold">{lab}</text>')


def card(y, key, layer, color, title, lines, state=None, tag=None, tsize=14):
    x, w = CARD[key]
    dy, h = KC if layer == "k" else NC
    if tw(title, tsize) * 1.04 > w - 32:
        warn(f"标题过宽：{title}")
    if len(lines) > (3 if layer == "k" else 2):
        warn(f"行数过多：{title}")
    for ln in lines:
        if tw(ln, 12) > w - 30:
            warn(f"行过宽：{ln}")
    fill = "#8892a0" if state == "del" else LIGHT[color]
    s.ecard(x, y + dy, w, h, color, title, [(fill, ln) for ln in lines], state=state, tag=tag, size=tsize)


def empty(y, key, layer, extra=None):
    x, w = CARD[key]
    dy, h = KC if layer == "k" else NC
    s.raw(f'<rect x="{x}" y="{y + dy}" width="{w}" height="{h}" rx="11" fill="none" stroke="#5c6675" '
          f'stroke-width="1.2" stroke-dasharray="5,4"/>')
    if extra:
        s.text(x + w / 2, y + dy + h / 2 - 2, "还没有", "#8892a0", 13, "middle", "bold")
        s.text(x + w / 2, y + dy + h / 2 + 18, extra, "#8892a0", 11.5, "middle")
    else:
        s.text(x + w / 2, y + dy + h / 2 + 5, "还没有", "#8892a0", 13, "middle", "bold")


def meas(y, lines):
    if len(lines) > 3:
        warn("下方说明超过 3 行")
    for k, ln in enumerate(lines):
        if tw(ln, 11.5) > 860:
            warn(f"下方说明过宽 {tw(ln, 11.5):.0f}：{ln[:12]}")
        s.text(300, y + 240 + 16.5 * k, ln, GREY, 11.5)


rows = [
    dict(period="1995 到 2001", ver="1.3.7 到 2.4.0",
         left=["内核把每个包一个一个做好，交给网卡", "收的时候每个包各自往上走一遍",
               "网卡只帮着算校验和", "校验和是包头里的一个数，接收方重算一遍核对，对不上说明包改坏了"]),
    dict(period="2002 到 2006", ver="2.5.33 到 2.6.18",
         left=["TCP 交下去的改成一大块", "2002：网卡把大块拆成满包再发(TSO)",
               "2006：没有 TSO 的网卡，内核到驱动入口前才拆(GSO)", "2005：把整个 TCP 交给网卡的做法被拒绝，见下方红框"]),
    dict(period="2007 到 2010", ver="2.6.24 到 2.6.38",
         left=["2007：收的时候内核里的库把小包合成大包(LRO)", "2008-12：换成条件更严的 GRO",
               "GRO 留着等合并的包放在链表里，最多 8 项，每轮轮询结束放出",
               "2010：内核按连接把包分给多个 CPU", "RFS 改去新 CPU 之前，要等旧 CPU 的队列里这条连接的包处理完"]),
    dict(period="2013 到今天", ver="3.12 到 6.3",
         left=["3.12(2013-08-27)：大块的大小按发送速度定，约每毫秒一个包，最小默认 2 个满包",
               "4.6(2016-02-15)：LRO 库删掉，理由是树里再没有驱动用它",
               "5.19、6.3：大包上限从 64KB 放开(BIG TCP)；100Gb/s 下 CPU 处理一个包只有约 120 纳秒(LWN 引 2015 年算法)"]),
]

for i, (y, r) in enumerate(zip(ys, rows)):
    L.evo_left(s, y, ROW_H, r["period"], r["ver"], r["left"])
    bands(y)

    # ===== 拆 =====
    if i == 0:
        card(y, "chai", "k", "blue", "一个个包交下去", ["TCP 每次交一个", "不超过满包的包"])
        card(y, "chai", "n", "orange", "只帮着算校验和", ["2.4.0 的特性位里", "列出了硬件算校验和"])
    elif i == 1:
        card(y, "chai", "k", "blue", "GSO 通用分段卸载", ["没有 TSO 的网卡也走大块", "到驱动入口前才拆"], "new", "2.6.18")
        card(y, "chai", "n", "orange", "TSO TCP 分段卸载", ["TCP 交一大块下去", "网卡拆成满包再发"], "new", "2.5.33")
    elif i == 2:
        card(y, "chai", "k", "blue", "GSO 通用分段卸载", ["没有 TSO 的网卡也走大块", "到驱动入口前才拆"], "same")
        card(y, "chai", "n", "orange", "TSO TCP 分段卸载", ["TCP 交一大块下去", "网卡拆成满包再发"], "same")
    else:
        card(y, "chai", "k", "blue", "GSO 通用分段卸载",
             ["TSO 大块按发送速度定大小", "约每毫秒一个包(3.12)", "大块上限放开(5.19、6.3)"], "chg", "3.12、5.19")
        card(y, "chai", "n", "orange", "TSO TCP 分段卸载", ["TCP 交一大块下去", "网卡拆成满包再发"], "same")

    # ===== 合 =====
    if i == 0:
        card(y, "hewide", "k", "blue", "每个包各自往上走一遍协议栈",
             ["1.3.7：拷进包的容器时 CPU 顺手算校验和", "1.3.61：TCP 先试用设备给的校验和", "还没有把小包合成大包的做法"])
    elif i == 1:
        card(y, "hewide", "k", "blue", "每个包各自往上走一遍协议栈",
             ["1.3.7：拷进包的容器时 CPU 顺手算校验和", "1.3.61：TCP 先试用设备给的校验和", "还没有把小包合成大包的做法"], "same")
    elif i == 2:
        card(y, "lro", "k", "blue", "LRO 库", ["大块接收卸载", "内核里的库", "见什么包都合"], "new", "2.6.24", tsize=13)
        card(y, "gro", "k", "blue", "GRO 通用接收卸载", ["只合包头基本相同的包", "合完仍能切开还原", "取代 LRO"], "new", "2.6.29", tsize=13)
    else:
        card(y, "lro", "k", "blue", "LRO 库", ["内核树里再没有", "驱动用它", "(2016-02-15)"], "del", "删 4.6", tsize=13)
        card(y, "gro", "k", "blue", "GRO 通用接收卸载", ["大包上限放开", "IPv6 5.19", "IPv4 6.3"], "chg", "5.19、6.3", tsize=13)
    if i == 1:
        empty(y, "hewide", "n", "2005 年 Neterion 的硬件版没进主线")
    else:
        empty(y, "hewide", "n")

    # ===== 分 =====
    if i < 2:
        empty(y, "fen", "k")
    elif i == 2:
        card(y, "fen", "k", "blue", "RPS 接收包分流",
             ["按连接哈希分给某个 CPU", "RFS 把包送到应用的 CPU", "XPS 发的时候按 CPU 选队列"], "new", "2.6.35、2.6.38")
    else:
        card(y, "fen", "k", "blue", "RPS 接收包分流",
             ["按连接哈希分给某个 CPU", "RFS 把包送到应用的 CPU", "XPS 发的时候按 CPU 选队列"], "same")
    if i == 0:
        empty(y, "fen", "n")
    elif i == 1:
        card(y, "fen", "n", "orange", "RSS 网卡里分队列", ["按连接把包分到不同队列", "微软 2004 年文档已有"], "new", "2004")
    else:
        card(y, "fen", "n", "orange", "RSS 网卡里分队列", ["按连接把包分到不同队列", "微软 2004 年文档已有"], "same")

    # ===== 下方说明(数字都带来源和单位) =====
    if i == 0:
        meas(y, ["1995-07-06(1.3.7 压缩包日期)：CPU 把数据从网卡内存拷进包的容器时，顺手算 IP 包的校验和。",
                 "1996-02-09(1.3.61 压缩包日期)：校验和字段定成三种取值：没算、设备给了校验和、已确认无误不用再算。",
                 "2001-01-04(2.4.0)：头文件列出能不能只算 IPv4 上 TCP 和 UDP 的校验和等标志。"])
    elif i == 1:
        meas(y, ["TSO 的数字(Intel 的 Scott Feldman，2002-09-02)：双 P4 工作站、Chariot 测试软件、e1000 网卡，只发送的长 TCP 文件传输，",
                 "有没有 TSO 吞吐都是 940Mbps，CPU 占用从 40% 降到 19%。GSO：Herbert Xu，2006-06-22 提交。",
                 "RSS：微软 2004 年文档(2004-04-14，只找到抄件)里已有，Linux 里最早的驱动没查到。"])
    elif i == 2:
        meas(y, ["RPS 的数字(Tom Herbert，合入时的提交说明)：8 核 Intel、e1000e 网卡、500 个 netperf 一问一答，",
                 "每秒事务数 10.8 万到 31.1 万，CPU 占用 33% 到 64%。",
                 "RFS(他另一次测量，8 核 Intel、e1000e、500 个)：每秒事务数 无 RFS 无 RPS 10.4 万；最好的 RPS 29 万；RFS 30.3 万。CPU 占用 30%、63%、61%。"])
    else:
        meas(y, ["BIG TCP 的测量(Eric Dumazet，合并说明，机器型号没写)：两台机器都是 100Gbit 网卡、4K MTU，netperf 一问一答，",
                 "请求和回应各 80000 字节，各测 10 次。每秒事务数：原来的 74KB 上限下 8115 到 9561；",
                 "两台机器的 GRO 和 GSO 上限都设到 185000 以后 10877 到 14212。"])

L.evo_between(s, ys, 0, ROW_H, "网卡变快，CPU 吃紧")
L.evo_between(s, ys, 1, ROW_H, "10G 每秒 80 万个包")
L.evo_between(s, ys, 2, ROW_H, "100G 每包 120 纳秒")

# ---- 没走的路：整个 TCP 交给网卡 ----
s.raw(f'<rect x="20" y="{STRIP_Y}" width="1160" height="{STRIP_H}" rx="12" fill="{C["red"][0]}" fill-opacity="0.16" '
      f'stroke="{C["red"][1]}" stroke-width="1.8" stroke-dasharray="7,5"/>')
s.text(40, STRIP_Y + 26, "没进内核：把整个 TCP 交给网卡(TOE，TCP 卸载引擎)", "#c4cedc", 14, weight="bold")
s.text(40, STRIP_Y + 47, "网卡里自己保存每条连接的记录，自己做重发、窗口和拥塞控制，内核只和它交换数据。2005-08 Chelsio 提交了补丁。",
       "#8892a0", 12)
s.text(40, STRIP_Y + 64, "David Miller 2005-08-18：「不需要网卡保存连接状态也能得到 TOE 的性能，一切有价值的事都可以用无状态的卸载做到」，补丁没有进内核。",
       "#8892a0", 12)
s.tag(1180 - 14, STRIP_Y, "被拒绝 2005", "del")

# ---- 图例 ----
x = 30
s.raw(f'<rect x="{x}" y="{ly - 12}" width="42" height="24" rx="6" fill="url(#g-grey)" stroke="{EDGE["grey"]}"/>')
s.tag(x + 40, ly - 12, "新", "new")
s.text(x + 54, ly + 4, "这一期新加的 / 改了的", GREY, 12)
x += 54 + tw("这一期新加的 / 改了的", 12) + 34
s.raw(f'<g opacity="0.45"><rect x="{x}" y="{ly - 12}" width="42" height="24" rx="6" fill="url(#g-grey)" stroke="{EDGE["grey"]}"/></g>')
s.text(x + 54, ly + 4, "没变的(调暗)", GREY, 12)
x += 54 + tw("没变的(调暗)", 12) + 34
s.raw(f'<rect x="{x}" y="{ly - 12}" width="42" height="24" rx="6" fill="{C["red"][0]}" fill-opacity="0.16" '
      f'stroke="{C["red"][1]}" stroke-width="1.6" stroke-dasharray="6,4"/>')
s.tag(x + 40, ly - 12, "删", "del")
s.text(x + 54, ly + 4, "删掉的 / 被拒绝的", GREY, 12)
x += 54 + tw("删掉的 / 被拒绝的", 12) + 34
s.raw(f'<rect x="{x}" y="{ly - 12}" width="42" height="24" rx="6" fill="none" stroke="#5c6675" stroke-width="1.2" stroke-dasharray="5,4"/>')
s.text(x + 54, ly + 4, "这一格还没有这件事", GREY, 12)
x = 30
for col, label in (("blue", "内核做的(上层)"), ("orange", "网卡做的(下层)")):
    s.raw(f'<rect x="{x}" y="{ly + 22}" width="14" height="14" rx="4" fill="url(#g-{col})" stroke="{EDGE[col]}" stroke-width="1.2"/>')
    s.text(x + 22, ly + 34, label, GREY, 12)
    x += 22 + tw(label, 12) + 28

s.save("04-evo-l.svg")
