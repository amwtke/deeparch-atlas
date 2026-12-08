#!/usr/bin/env python3
"""§12 拥塞窗口：从 1992 到今天变了几次。写出 pics/04-evo-h.svg。
内容取自 src/parts/12-h.md 和 12-h.extra.md 的"图的规格"。用法：python3 figs/04-evo-h.py
"""
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "04-figlib.py")
L = importlib.util.module_from_spec(_sp)
_sp.loader.exec_module(L)
LIGHT, EDGE, GREY, DIM, WHITE = L.LIGHT, L.EDGE, L.GREY, L.DIM, L.WHITE

ROW_H = 204
s, ys = L.evo_canvas(
    "§12 拥塞窗口：从 1992 到今天变了几次",
    "每一行是一个时期，同一样东西画在同一个位置。绿色标签是这一期新加的或改了的，灰掉的是没变的，红色虚线是删掉的。左边小图只画窗口随时间涨减的形状",
    4, ROW_H,
    legend_extra=[("blue", "窗口"), ("green", "起步和默认算法"), ("red", "丢包、超时"), ("purple", "算法接口")])

CHART = (290, 10, 400, 186)
START = (710, 10, 210, 78)
ALGO = (930, 10, 240, 78)
INFO = (710, 104, 460, 86)
AX = 362          # 小图纵轴 x
BLUE, GREEN, RED, ORANGE = LIGHT["blue"], LIGHT["green"], LIGHT["red"], LIGHT["orange"]


def at(box, y):
    x, dy, w, h = box
    return x, y + dy, w, h


def chip(x, y, text, color, dim=False, size=12):
    w = L.tw(text, size) + 16
    op = ' opacity="0.45"' if dim else ""
    s.raw(f'<g{op}><rect x="{x}" y="{y}" width="{w:.1f}" height="22" rx="6" fill="url(#g-{color})" stroke="{EDGE[color]}" stroke-width="1.2"/></g>')
    s.text(x + w / 2, y + 15.5, text, LIGHT[color] if not dim else GREY, size, "middle")
    return x + w + 8


def path(d, col, sw=2.4, dash=None, head=False):
    ds = f' stroke-dasharray="{dash}"' if dash else ""
    mk = ' marker-end="url(#m-%s)"' % head if head else ""
    s.raw(f'<path d="{d}" fill="none" stroke="{col}" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round"{ds}{mk}/>')


def chart(y, i, caption):
    x, yy, w, h = at(CHART, y)
    s.raw(f'<rect x="{x}" y="{yy}" width="{w}" height="{h}" rx="10" fill="#ffffff" fill-opacity="0.03" stroke="#ffffff" stroke-opacity="0.12"/>')
    Y0 = y + 146
    s.flow(f"M {AX} {Y0} V {y + 32}", color="d", sw=1.6)
    s.flow(f"M {AX} {Y0} H 684", color="d", sw=1.6)
    s.text(AX, y + 26, "窗口", DIM, 11.5, "middle")
    s.text(684, y + 162, "时间", DIM, 11.5, "end")
    cy = y + 178
    for k, ln in enumerate(L.wrap(caption, 11.5, 372)):
        s.text(300, cy + 15 * k - 2 if k else cy - 2, ln, GREY, 11.5)
    if len(L.wrap(caption, 11.5, 372)) > 2:
        print("警告：说明文字超过两行", i)
    B, G, R = "#4080c0", EDGE["green"], EDGE["red"]
    if i == 0:
        s.text(356, Y0 - 4, "1 个包", GREEN, 11.5, "end")
        path(f"M {AX + 10} {Y0 - 8} C 402 {Y0 - 12} 432 {Y0 - 40} 452 {Y0 - 100}", B)
        path(f"M 452 {Y0 - 100} V {Y0 - 12}", R, 2, "5,4", "red")
        path(f"M 452 {Y0 - 8} C 468 {Y0 - 12} 495 {Y0 - 40} 510 {Y0 - 54} L 660 {Y0 - 84}", B)
        path(f"M {AX} {Y0 - 54} H 664", EDGE["orange"], 1.4, "6,4")
        s.text(664, Y0 - 38, "门限 = 窗口 / 2", ORANGE, 11.5, "end")
        s.text(460, Y0 - 78, "超时，回到 1", RED, 11.5)
    elif i == 1:
        path(f"M {AX} {Y0 - 100} H 664", EDGE["red"], 1.4, "6,4")
        s.text(664, Y0 - 106, "上次出事的位置", RED, 11.5, "end")
        path(f"M {AX + 10} {Y0 - 50} L 660 {Y0 - 68}", "#8892a0", 2.2)
        s.text(664, Y0 - 30, "标准：每个往返加 1 个包", GREY, 11.5, "end")
        path(f"M {AX + 10} {Y0 - 50} C 410 {Y0 - 90} 470 {Y0 - 98} 540 {Y0 - 99}", B)
        s.text(AX + 12, Y0 - 106, "BIC：窗口小时二分逼近", BLUE, 11.5)
    else:
        grp = s.dim(0.45) if i == 3 else None
        if grp:
            grp.__enter__()
        s.text(356, Y0 - 36, "10 个包", GREEN, 11.5, "end")
        path(f"M {AX + 10} {Y0 - 40} C 410 {Y0 - 60} 450 {Y0 - 92} 480 {Y0 - 100}", B)
        gcol = G if i == 2 else B
        path(f"M 480 {Y0 - 100} L 550 {Y0 - 66} C 580 {Y0 - 70} 620 {Y0 - 90} 660 {Y0 - 98}", gcol)
        if i == 2:
            s.text(356, Y0 - 6, "2~4 个包", GREY, 11.5, "end")
            path(f"M {AX} {Y0 - 12} H 400", "#8892a0", 1.6, "4,4")
            path(f"M 480 {Y0 - 100} V {Y0 - 12}", R, 2, "5,4", "red")
            s.text(488, Y0 - 18, "改之前：压到在途包数加 1", RED, 11.5)
            s.text(486, Y0 - 106, "丢包", RED, 11.5)
            s.text(560, Y0 - 44, "改后：按比例降", GREEN, 11.5)
        if grp:
            grp.__exit__(None, None, None)


rows = [
    dict(period="1992 到 1994", ver="0.98 到 1.0",
         left=["起步 1 个包，收到确认就涨", "超时：0.98 版窗口减半", "0.99.14x 起记住出事的位置"],
         cap="示意 1.0 版的形状：门限以前每个确认加 1 个包，过了以后每满一个窗口的确认数才加 1 个包。只画形状。"),
    dict(period="2004 到 2006", ver="2.6.6 到 2.6.19",
         left=["BIC：2.6.7 默认关，2.6.8 起默认开", "2.6.13 算法可以替换", "2.6.19 默认换成 CUBIC"],
         cap="示意丢包减半之后窗口怎么涨。10Gbps、1500 字节的包、往返 100 毫秒：标准做法涨满要 83,333 个往返。只画形状。"),
    dict(period="2011", ver="2.6.39 到 3.2",
         left=["起步从 2 到 4 个包改成 10 个", "恢复期间窗口按比例降", "增长的曲线没变"],
         cap="示意起步高度从 2 到 4 个包抬到 10 个包；恢复期间窗口按比例降，不再一次压到最低。只画形状。"),
    dict(period="2016 到 7.0", ver="4.9 到 7.0",
         left=["BBR：测带宽，主控量是发送速率", "4.13 起 TCP 自己做 pacing", "5.6 起算法可以用 BPF 写", "默认仍是 CUBIC"],
         cap="示意默认的 CUBIC，涨减的形状和上一行一样。BBR 的主控量是发送速率，不画在窗口图上。"),
]

for i, (y, r) in enumerate(zip(ys, rows)):
    L.evo_left(s, y, ROW_H, r["period"], r["ver"], r["left"])
    chart(y, i, r["cap"])

    # --- 起步窗口 ---
    x, yy, w, h = at(START, y)
    if i == 0:
        s.ecard(x, yy, w, h, "green", "起步窗口", [(GREEN, "1 个包"), (GREEN, "收到确认就涨")])
    elif i == 1:
        s.ecard(x, yy, w, h, "green", "起步窗口", [(GREEN, "2 到 4 个包"), (GREEN, "按段的大小取")])
    elif i == 2:
        s.ecard(x, yy, w, h, "green", "起步窗口", [(GREEN, "10 个包"), (GREEN, "依据 Google 的测量")], state="new", tag="2.6.39")
    else:
        s.ecard(x, yy, w, h, "green", "起步窗口", [(GREEN, "10 个包"), (GREEN, "(没变)")], state="same")

    # --- 默认算法 ---
    x, yy, w, h = at(ALGO, y)
    if i == 0:
        s.ecard(x, yy, w, h, "green", "拥塞算法", [(GREEN, "只有一种做法"), (GREEN, "没有可选的")])
    elif i == 1:
        s.ecard(x, yy, w, h, "green", "默认算法", [(GREEN, "BIC(2.6.8) → CUBIC(2.6.19)"), (GREEN, "2.6.19 = 2006-11-29")], state="new", tag="2.6.19")
    elif i == 2:
        s.ecard(x, yy, w, h, "green", "默认算法", [(GREEN, "CUBIC"), (GREEN, "(没变)")], state="same")
    else:
        s.ecard(x, yy, w, h, "green", "默认算法", [(GREEN, "CUBIC"), (GREEN, "7.0 里还是它")], state="same")

    # --- 右下大卡片 ---
    x, yy, w, h = at(INFO, y)
    if i == 0:
        s.ecard(x, yy, w, h, "red", "超时以后", [(RED, "0.98：窗口减半，没有记住出事的位置"),
                (RED, "0.99.14x：回到 1，记下 门限 = 窗口 / 2")], state="chg", tag="0.99.14x")
    elif i == 1:
        s.ecard(x, yy, w, h, "purple", "核心 TCP + 可插拔的算法", [], state="new", tag="2.6.13")
        cx = x + 16
        for name in ["BIC", "Westwood", "Vegas", "HighSpeed", "Hybla", "H-TCP"]:
            cx = chip(cx, yy + 42, name, "purple")
        s.text(x + 16, yy + 78, "核心里留着 new RENO：起点和退路(2005-08-28 发布)", LIGHT["purple"], 12)
    elif i == 2:
        s.ecard(x, yy, w, h, "red", "恢复期间的窗口", [(RED, "改之前：每个确认都压到在途包数 + 1"),
                (RED, "改后：按比例降到算法算出的窗口")], state="chg", tag="3.2")
    else:
        s.ecard(x, yy, w, h, "purple", "算法接口", [], state="chg", tag="5.6")
        cx = x + 16
        cx = chip(cx, yy + 42, "原来那一组(BIC … H-TCP)", "purple", dim=True)
        cx = chip(cx, yy + 42, "BBR 4.9", "green")
        cx = chip(cx, yy + 42, "BPF 写的算法 5.6", "green")
        s.text(x + 16, yy + 78, "4.13 起 TCP 自己做 pacing，没有 fq 也能跑", LIGHT["purple"], 12)

L.evo_between(s, ys, 0, ROW_H, "线路越来越快越长")
L.evo_between(s, ys, 1, ROW_H, "网页短，起步太小")
L.evo_between(s, ys, 2, ROW_H, "只靠丢包判断不够")
s.save("04-evo-h.svg")
