#!/usr/bin/env python3
"""§11 重发的两条路：从 1992 到今天变了几次。写出 pics/04-evo-g.svg。
内容取自 src/parts/11-g.md 和 11-g.extra.md 的"图的规格"(两者对不上时以正文为准)。用法：python3 figs/04-evo-g.py
"""
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "04-figlib.py")
L = importlib.util.module_from_spec(_sp)
_sp.loader.exec_module(L)
LIGHT, GREY, WHITE = L.LIGHT, L.GREY, L.WHITE

ROW_H = 252
s, ys = L.evo_canvas(
    "§11 重发的两条路：从 1992 到今天变了几次",
    "每一行是一个时期，同一样东西在每一行画在同一个位置。绿色标签是这一期新加的或改了的，灰掉的是没变的，红色虚线是删掉的",
    4, ROW_H,
    legend_extra=[("orange", "路一：定时器到点才重发"), ("blue", "路二：处理确认时当场重发、判断哪个包丢了")])

# ---- 固定位置：(x, 相对行顶的 y, 宽, 高) ----
CH = 82
LANE_A = [(290, 26, 208, CH), (514, 26, 208, CH), (738, 26, 208, CH), (962, 26, 208, CH)]
LANE_B = [(290, 144, 120, CH), (418, 144, 132, CH), (558, 144, 160, CH),
          (726, 144, 110, CH), (844, 144, 126, CH), (978, 144, 192, CH)]
A1, A2, A3, A4 = LANE_A
B_DUP, B_SACK, B_STATE, B_FACK, B_ER, B_RACK = LANE_B


def at(box, y):
    x, dy, w, h = box
    return x, y + dy, w, h


def card(box, y, color, title, lines, state=None, tag=None):
    x, yy, w, h = at(box, y)
    cw = w - 32
    for ln in lines:
        if L.tw(ln, 12) > cw:
            print(f"警告：卡片「{title}」一行超宽 {L.tw(ln, 12) - cw:.0f}px：{ln}")
    if L.tw(title, 14) > cw:
        print(f"警告：卡片标题超宽：{title}")
    col = LIGHT[color] if state != "del" else "#8892a0"
    s.ecard(x, yy, w, h, color, title, [(col, ln) for ln in lines], state=state, tag=tag)


rows = [
    dict(period="1992 到 1994", ver="0.98 到 0.99.15",
         left=["只有一条路：等定时器到点再重发",
               "0.98：每个确认取一半平均，超时把估计值乘 2",
               "0.99.11：有了平均偏差"]),
    dict(period="1994 到 2000", ver="1.1.x 到 2.4.0-test7",
         left=["多了第二条路：收到确认时当场重发",
               "1996 重复确认，1998 选择确认，2000 整套判断改成五个状态"]),
    dict(period="2012 到 2013", ver="3.5 到 3.10",
         left=["外面的包太少，凑不够 3 个重复确认",
               "定时器到点之前，先试探着发一个包"]),
    dict(period="2015 到 2018", ver="4.4 到 4.15",
         left=["改成按发送时间的先后判断丢包",
               "4.11 起它能触发恢复",
               "4.15：重发队列从链表改成红黑树"]),
]

for i, (y, r) in enumerate(zip(ys, rows)):
    L.evo_left(s, y, ROW_H, r["period"], r["ver"], r["left"])

    # 车道名
    s.text(290, y + 18, "路一：定时器到点才重发", LIGHT["orange"], 12, weight="bold")
    s.text(290, y + 128, "路二：处理确认时当场重发", LIGHT["blue"], 12, weight="bold")

    # ---------- 路一 ----------
    # A1 等待时间的下限和上限
    if i == 0:
        card(A1, y, "orange", "等待时间的下限和上限", ["下限 0.1 秒", "上限 2 分钟(=120 秒)"], "chg", "0.99.11")
    elif i == 1:
        card(A1, y, "orange", "等待时间的下限和上限", ["下限 0.2 秒(原 0.1)", "上限 120 秒"], "chg", "1.1.x")
    else:
        card(A1, y, "orange", "等待时间的下限和上限", ["下限 0.2 秒", "上限 120 秒"], "same")
    # A2 重发间隔
    if i == 0:
        card(A2, y, "orange", "重发间隔", ["每次重发翻倍", "封顶 120 秒"], "chg", "0.99.15")
    else:
        card(A2, y, "orange", "重发间隔", ["每次重发翻倍", "封顶 120 秒"], "same")
    # A3 放弃前最多重发
    if i == 0:
        card(A3, y, "orange", "放弃前最多重发", ["10 → 25 → 15 (次)", "0.98 → 0.99.1 → 0.99.10"], "chg", "0.99.10")
    else:
        card(A3, y, "orange", "放弃前最多重发", ["15 次", "从 0.99.10 起没变"], "same")
    # A4 试探定时器
    if i == 2:
        card(A4, y, "orange", "试探定时器(TLP)", ["取较大者：2 倍往返时间", "或 1.5 倍往返时间+200 毫秒"], "new", "3.10")
    elif i == 3:
        card(A4, y, "orange", "试探定时器(TLP)", ["定时公式改了", "旧的有 10 毫秒下限"], "chg", "4.14")

    # ---------- 路二 ----------
    if i == 0:
        s.text(290, y + 168, "这一期没有这一路：", GREY, 12)
        s.text(290, y + 188, "丢了包，发送方只能等定时器到点", GREY, 12)
    # 重复确认
    if i == 1:
        card(B_DUP, y, "blue", "重复确认", ["门槛 3 个", "不等定时器"], "new", "2.1.8")
    elif i >= 2:
        card(B_DUP, y, "blue", "重复确认", ["门槛 3 个", "不等定时器"], "same")
    # 选择确认
    if i == 1:
        card(B_SACK, y, "blue", "选择确认", ["多带收到的段", "默认开"], "new", "2.1.91")
    elif i >= 2:
        card(B_SACK, y, "blue", "选择确认", ["多带收到的段", "默认开"], "same")
    # 五个状态
    if i == 1:
        card(B_STATE, y, "blue", "五个状态", ["Open Disorder CWR", "Recovery Loss"], "new", "2.4.0-test7")
    elif i >= 2:
        card(B_STATE, y, "blue", "五个状态", ["Open Disorder CWR", "Recovery Loss"], "same")
    # FACK
    if i == 1:
        card(B_FACK, y, "blue", "FACK", ["看最靠前的", "选择确认"], "new")
    elif i == 2:
        card(B_FACK, y, "blue", "FACK", ["看最靠前的", "选择确认"], "same")
    elif i == 3:
        card(B_FACK, y, "blue", "FACK", ["4.11 默认关", "4.15 删除"], "del", "删 4.15")
    # 提前重发 ER
    if i == 2:
        card(B_ER, y, "blue", "提前重发 ER", ["外面少于 4 个包", "门槛调低"], "new", "3.5")
    elif i == 3:
        card(B_ER, y, "blue", "提前重发 ER", ["被按时间判断", "包含了"], "del", "删 4.11")
    # RACK
    if i == 3:
        card(B_RACK, y, "blue", "按发送时间(RACK)", ["乱序窗口 1 毫秒起", "见乱序后 1/4 最小往返时间"], "new", "4.4")

    # 第三行：提交说明里的测量
    if i == 2:
        s.text(290, y + 242, "提交说明的测量(短网页事务)：重发超时 −15%，HTTP 响应时间平均 −6%，第 99 百分位 −10%",
               LIGHT["green"], 12)

L.evo_between(s, ys, 0, ROW_H, "丢一个包白等一个超时")
L.evo_between(s, ys, 1, ROW_H, "包太少或丢的是最后一个")
L.evo_between(s, ys, 2, ROW_H, "数个数遇乱序就不准")
s.save("04-evo-g.svg")
