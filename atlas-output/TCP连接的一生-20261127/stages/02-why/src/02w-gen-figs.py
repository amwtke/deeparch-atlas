#!/usr/bin/env python3
"""《三个窗口》那份文档的手绘图和曲线图，放进 pics/：
  02w-overview.svg   三个窗口画在同一排编号上：两种情况
  02w-ours.svg       本篇的程序：W1、W2 两次传输里三个数随时间的变化
  02w-kernel.svg     内核的 TCP：W3、W4 两次传输里三个数随时间的变化
曲线图的每个点都取自 src/logs/W*.csv。用法：python3 02w-gen-figs.py
"""
import csv
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("figs", HERE / "02-gen-figs.py")
figs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(figs)
Svg, C, WHITE, GREY, DIM = figs.Svg, figs.C, figs.WHITE, figs.GREY, figs.DIM
LOGS = HERE / "logs"
PURPLE, ORANGE, GREEN = C["purple"][2], C["orange"][2], C["green"][1]


# ---------------------------------------------------------------- 图 1：三个窗口在同一排编号上
def overview():
    s = Svg(1200, 600)
    s.text(600, 38, "三个窗口：两个是各自定的数，第三个是两个里取小的结果", WHITE, 18, "middle", "bold")
    X0, CW, CH = 130, 44, 38

    def case(y, label, peer, mine):
        s.text(X0 - 16, y + 62, label, WHITE, 14, "end", "bold")
        use = min(peer, mine)
        for i in range(20):
            x = X0 + i * CW
            col = "green" if i < 4 else "blue" if i < 4 + use else None
            if col:
                s.rect(x + 2, y + 38, CW - 4, CH, col, rx=4)
                s.text(x + CW / 2, y + 63, str(i), C[col][2], 13.5, "middle")
            else:
                s.rect(x + 2, y + 38, CW - 4, CH, fill="#12151b", stroke=DIM, rx=4, sw=1)
                s.text(x + CW / 2, y + 63, str(i), DIM, 13.5, "middle")
        fx = X0 + 4 * CW
        s.rect(fx, y + 12, peer * CW, 14, "purple", rx=3)
        s.text(fx + peer * CW + 10, y + 24, f"对方报的 = {peer}  (接收窗口)", PURPLE, 13)
        s.rect(fx, y + 88, mine * CW, 14, "orange", rx=3)
        s.text(fx + mine * CW + 10, y + 100, f"自己试的 = {mine}  (拥塞窗口)", ORANGE, 13)
        s.rect(fx - 3, y + 31, use * CW + 6, CH + 14, stroke=WHITE, rx=8, sw=2.5)
        who = "对方报的更小，听它的" if peer < mine else "自己试的更小，听它的"
        s.text(X0 + 20 * CW + 14, y + 55, f"发送窗口 = {use}", WHITE, 13.5, weight="bold")
        s.text(X0 + 20 * CW + 14, y + 75, who, GREY, 12)

    case(70, "情况一", 5, 12)
    case(250, "情况二", 14, 6)
    s.text(130, 428, "0 到 3 号已经确认。从 4 号起：", GREY, 13)
    rows = [("purple", "紫条 · 接收窗口", "接收方定：我还存得下多少。写在每个包头里，对方看得到"),
            ("orange", "橙条 · 拥塞窗口", "发送方定：路上过得去多少。靠试出来，不写在包里，对方看不到"),
            (None, "白框 · 发送窗口", "不是谁定的，是算出来的：两条里短的那一条。白框里的编号现在允许在路上")]
    for k, (col, name, what) in enumerate(rows):
        y = 448 + k * 40
        if col:
            s.rect(130, y, 190, 30, col)
            s.text(225, y + 20, name, C[col][2], 13.5, "middle")
        else:
            s.rect(130, y, 190, 30, stroke=WHITE, rx=6, sw=2)
            s.text(225, y + 20, name, WHITE, 13.5, "middle")
        s.text(336, y + 20, what, WHITE, 13.5)
    s.save("02w-overview.svg")


# ---------------------------------------------------------------- 曲线图
def load(name):
    rows = list(csv.reader(open(LOGS / name, encoding="utf-8")))[1:]
    return rows


def panel(s, y0, title, sub, tmax, ymax, ylab, series, yticks, note=None):
    """series: [(名字, 颜色, 线宽, 透明度, [(t, v)...], 阶梯?)]"""
    X0, X1, H = 100, 1130, 230
    s.text(X0, y0 - 34, title, WHITE, 15, weight="bold")
    s.text(X0, y0 - 14, sub, GREY, 12.5)
    s.rect(X0, y0, X1 - X0, H, fill="#0d1016", stroke=DIM, rx=0, sw=1)

    def px(t):
        return X0 + (X1 - X0) * t / tmax

    def py(v):
        return y0 + H - H * min(v, ymax) / ymax

    for v in yticks:
        s.line(X0, py(v), X1, py(v), "#1c222c", 1)
        s.text(X0 - 8, py(v) + 4, str(v), GREY, 11.5, "end")
    s.text(X0 - 8, y0 - 10, ylab, GREY, 11.5, "end")
    t = 0
    while t <= tmax:
        s.line(px(t), y0 + H, px(t), y0 + H + 5, DIM, 1)
        s.text(px(t), y0 + H + 19, f"{t} 秒", GREY, 11.5, "middle")
        t += 2
    lx = X0 + 14
    for name, color, sw, op, pts, step in series:
        d, last = [], None
        for tt, v in pts:
            x, yy = px(tt), py(v)
            if last is None:
                d.append(f"M{x:.1f},{yy:.1f}")
            elif step:
                d.append(f"H{x:.1f}V{yy:.1f}")
            else:
                d.append(f"L{x:.1f},{yy:.1f}")
            last = yy
        s.o.append(f'  <path d="{" ".join(d)}" fill="none" stroke="{color}" stroke-width="{sw}" '
                   f'stroke-opacity="{op}" stroke-linejoin="round"/>')
        s.line(lx, y0 + H + 42, lx + 30, y0 + H + 42, color, max(sw, 2.5))
        s.o[-1] = s.o[-1].replace("/>", f' stroke-opacity="{op}"/>')
        s.text(lx + 38, y0 + H + 46, name, color if op == 1 else GREY, 12.5)
        lx += 38 + 13 * len(name) + 34
    if note:
        s.text(X1 - 10, y0 + 18, note, GREY, 12, "end")


def ours():
    s = Svg(1200, 760)
    s.text(600, 34, "本篇的程序：每一刻是哪个数在管着(单位：包)", WHITE, 18, "middle", "bold")
    for k, (name, title, sub, note) in enumerate([
        ("W1-ours-slow-receiver.csv", "W1  路宽，接收方每秒只写 100 块", "对方报的很快掉到 2，一直是它更小 → 实际上限跟着它走",
         "自己试的一路涨到 {top}，图只画到 75"),
        ("W2-ours-narrow-path.csv", "W2  路窄(每秒约 119 个包)，接收方不限速", "对方报的一直是 64；自己试的总是更小，后半段在 13 和 22 之间来回 → 实际上限跟着它走", None),
    ]):
        r = load(name)
        tmax = 12 if k == 0 else 16
        lim = [(float(x[0]), int(x[5])) for x in r]
        win = [(float(x[0]), int(x[3])) for x in r]
        cw = [(float(x[0]), float(x[4])) for x in r]
        note = note and note.format(top=int(max(v for _, v in cw)))
        panel(s, 110 + k * 340, title, sub, tmax, 75, "包", [
            ("实际上限(两个里小的)", GREEN, 7, 0.45, lim, True),
            ("对方报的", PURPLE, 1.8, 1, win, True),
            ("自己试的", ORANGE, 1.8, 1, cw, True),
        ], [0, 10, 20, 30, 40, 50, 60, 70], note)
    s.save("02w-ours.svg")


def kernel():
    s = Svg(1200, 760)
    s.text(600, 34, "内核的 TCP：同样两种情况，用 ss 每 0.1 秒看一次(单位：千字节)", WHITE, 18, "middle", "bold")
    for k, (name, title, sub, ymax, ticks) in enumerate([
        ("W3-tcp-slow-reader.csv", "W3  路宽，接收方每秒只读 100000 字节", "对方报的(snd_wnd)大部分时间是 0 或者很小；已发出没确认的贴着它走",
         130, [0, 20, 40, 60, 80, 100, 120]),
        ("W4-tcp-narrow-path.csv", "W4  路窄，接收方不限速", "对方报的涨到 {top} 千字节，用不上；已发出没确认的贴着自己试的(cwnd × mss)走",
         270, [0, 50, 100, 150, 200, 250]),
    ]):
        r = load(name)
        fly = [(float(x[0]), int(x[4]) * int(x[5]) / 1000) for x in r]
        wnd = [(float(x[0]), int(x[3]) / 1000) for x in r]
        cw = [(float(x[0]), int(x[1]) * int(x[5]) / 1000) for x in r]
        sub = sub.format(top=int(max(v for _, v in wnd)))
        panel(s, 110 + k * 340, title, sub, 12, ymax, "千字节", [
            ("已发出、没确认的(unacked × mss)", GREEN, 7, 0.45, fly, False),
            ("对方报的(snd_wnd)", PURPLE, 1.8, 1, wnd, False),
            ("自己试的(cwnd × mss)", ORANGE, 1.8, 1, cw, False),
        ], ticks)
    s.save("02w-kernel.svg")


if __name__ == "__main__":
    overview()
    ours()
    kernel()
