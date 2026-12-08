#!/usr/bin/env python3
"""§3 的四张分段图：建 / 握手 / 一次收发 / 关闭。同一个版式，五道的位置、宽度、颜色只在这里定一次。
运行后写出 pics/05-walk-1-setup.svg、05-walk-2-handshake.svg、05-walk-3-data.svg、05-walk-4-close.svg。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "05-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

# ============================================================ 版式常量(四张图共用)
W = 1200
B = [14, 298, 534, 674, 910, 1186]                      # 五道的左右边界
LANES = [("客户端的程序", "blue"), ("客户端一侧的软中断", "orange"), ("线上", "orange"),
         ("服务端一侧的软中断", "orange"), ("服务端的程序", "blue")]
CARD = {1: (26, 252), 2: (322, 204), 4: (682, 204), 5: (926, 248)}   # 道 -> (卡片 x, 卡片宽)
TOP = 136               # 第一张卡片的最小 y
GAP = 6                 # 同一道里叠放的间距
PADX = 10
REDB = "#e05050"
PURPLE_NAME = "#c88cff"
PURPLE_TEXT = "#d9dfeb"
GREYLINE = "#8a95a5"
GREEN_T = "#88ff88"


def wrap2(text, size, maxw):
    """同 L.wrap，但左括号不留在行尾：挪到下一行开头。"""
    if "\n" in text:
        out = []
        for part in text.split("\n"):
            out += wrap2(part, size, maxw)
        return out
    lines = L.wrap(text, size, maxw)
    for i in range(len(lines) - 1):
        while lines[i] and lines[i][-1] in "（([「":
            lines[i + 1] = lines[i][-1] + lines[i + 1]
            lines[i] = lines[i][:-1]
    return lines


def lane_color(lane):
    return "blue" if lane in (1, 5) else "orange"


class Rect:
    def __init__(self, x, y, w, h, lane, name):
        self.x, self.y, self.w, self.h, self.lane, self.name = x, y, w, h, lane, name

    @property
    def b(self):
        return self.y + self.h


# ============================================================ 块：测量 + 画
def m_step(sp, lane, w):
    col = lane_color(lane)
    inner = w - 2 * PADX
    prefix = f"步骤 {sp['n']}"
    tl = wrap2(f"{prefix} {sp['text']}", 12.5, inner)
    fl = []
    for f in sp.get("fn", []):
        fl += wrap2(f, 11.5, inner)
    note = sp.get("note")
    ncol = GREYLINE
    if isinstance(note, tuple):
        note, ncol = note
    nl = wrap2(note, 11.5, inner) if note else []
    base = 27
    ys = [base + i * 17 for i in range(len(tl))]
    last = ys[-1]
    fys = []
    for i in range(len(fl)):
        last += 17 if i == 0 else 15
        fys.append(last)
    nys = []
    for i in range(len(nl)):
        last += 17 if (i == 0 and not fl) else 15
        nys.append(last)
    h = last + 12
    tags = list(sp.get("tags", []))
    avail = w - 16
    def tw_all(t):
        return sum(L.tw(x, 11.5) + 14 for x in t) + 4 * (len(t) - 1)
    if tw_all(tags) > avail:
        print(f"警告：步骤 {sp['n']} 标签放不下，只留前 3 个：{tags}")
        tags = tags[:3]

    def draw(s, x, y, w_, h_):
        s.raw(f'<rect x="{x}" y="{y}" width="{w_}" height="{h_}" rx="11" fill="url(#g-{col})" '
              f'stroke="{REDB if sp.get("edge") == "red" else L.EDGE[col]}" '
              f'stroke-width="{2.4 if sp.get("edge") == "red" else 1.4}" filter="url(#sh)"/>')
        for i, ln in enumerate(tl):
            if i == 0 and ln.startswith(prefix):
                s.text(x + PADX, y + ys[i], prefix, L.LIGHT[col], 12.5, weight="bold")
                s.text(x + PADX + L.tw(prefix, 12.5), y + ys[i], ln[len(prefix):], L.WHITE, 12.5, weight="bold")
            else:
                s.text(x + PADX, y + ys[i], ln, L.WHITE, 12.5, weight="bold")
        for ln, yy in zip(fl, fys):
            s.text(x + PADX, y + yy, ln, L.LIGHT[col], 11.5)
        for ln, yy in zip(nl, nys):
            s.text(x + PADX, y + yy, ln, ncol, 11.5)
        tx = x + w_ - 8
        for t in reversed(tags):
            s.tag(tx, y, t, "new")
            tx -= L.tw(t, 11.5) + 14 + 4
    return h, draw


def purple_layout(items, inner, size=12):
    """返回 [(类型, 字, 缩进)] 行列表。类型 n=字段名 g=白话 nm=名+白话同一行。"""
    rows = []
    for it in items:
        if isinstance(it, tuple):
            name, gloss = it
            if L.tw(f"{name}：{gloss}", size) <= inner:
                rows.append(("nm", (name, gloss), 0))
            else:
                rows.append(("n", name + "：", 0))
                for ln in wrap2(gloss, size, inner - 10):
                    rows.append(("g", ln, 10))
        else:
            for ln in wrap2(it, size, inner):
                rows.append(("g", ln, 0))
        rows.append(("gap", None, 0))
    rows.pop()
    return rows


def m_purple(sp, lane, w):
    inner = w - 2 * 10
    rows = purple_layout(sp["items"], inner)
    ys, y = [], 19
    for kind, _, _ in rows:
        if kind == "gap":
            y += 4 - 16 + 16  # 条目之间多空 4
            ys.append(None)
            continue
        ys.append(y)
        y += 16
    h = y - 16 + 9 + 3

    def draw(s, x, yy, w_, h_):
        s.raw(f'<rect x="{x}" y="{yy}" width="{w_}" height="{h_}" rx="9" fill="url(#g-purple)" '
              f'stroke="{L.EDGE["purple"]}" stroke-width="1.2"/>')
        for (kind, txt, ind), y0 in zip(rows, ys):
            if kind == "gap":
                continue
            if kind == "nm":
                s.text(x + 10, yy + y0, txt[0] + "：", PURPLE_NAME, 12, weight="bold")
                s.text(x + 10 + L.tw(txt[0] + "：", 12), yy + y0, txt[1], PURPLE_TEXT, 12)
            elif kind == "n":
                s.text(x + 10, yy + y0, txt, PURPLE_NAME, 12, weight="bold")
            else:
                s.text(x + 10 + ind, yy + y0, txt, PURPLE_TEXT, 12)
    return h, draw


def m_judge(sp, lane, w):
    lines = sp["lines"]
    h = 12 + 17 * len(lines) + 2

    def draw(s, x, y, w_, h_):
        s.raw(f'<rect x="{x}" y="{y}" width="{w_}" height="{h_}" rx="9" fill="#0a0c10" fill-opacity="0.55" '
              f'stroke="{GREYLINE}" stroke-width="1.2"/>')
        for i, (t, c) in enumerate(lines):
            s.text(x + 10, y + 21 + 17 * i, t, c, 12)
    return h, draw


def m_gates(sp, lane, w):
    rows = sp["rows"]
    h = 14 + 17 + 19 * len(rows) + 2

    def draw(s, x, y, w_, h_):
        s.raw(f'<rect x="{x}" y="{y}" width="{w_}" height="{h_}" rx="9" fill="#0a0c10" fill-opacity="0.55" '
              f'stroke="{GREYLINE}" stroke-width="1.2"/>')
        s.text(x + 10, y + 20, "三道检查，依次过", L.GREY, 11.5)
        for i, (name, fn) in enumerate(rows):
            yy = y + 40 + 19 * i
            s.text(x + 10, yy, f"{i + 1} {name}", L.WHITE, 12)
            s.text(x + 10 + L.tw(f"{i + 1} {name}", 12) + 8, yy, fn, GREYLINE, 11.5)
            s.text(x + w_ - 10, yy, "通过", GREEN_T, 12, "end", "bold")
    return h, draw


def m_pill(sp, lane, w):
    pw = L.tw(sp["text"], 12) + 24

    def draw(s, x, y, w_, h_):
        s.raw(f'<rect x="{x}" y="{y}" width="{pw:.1f}" height="24" rx="12" fill="#ffffff" fill-opacity="0.05" '
              f'stroke="{GREYLINE}" stroke-width="1.2" stroke-dasharray="4,3"/>')
        s.text(x + pw / 2, y + 16.5, sp["text"], L.GREY, 12, "middle")
    return 24, draw, pw


def m_queue(sp, lane, w):
    bw = 128

    def draw(s, x, y, w_, h_):
        s.raw(f'<rect x="{x}" y="{y}" width="{bw}" height="30" rx="8" fill="#5f1e1e" fill-opacity="0.5" '
              f'stroke="{REDB}" stroke-width="2"/>')
        s.slots(x + 9, y + 8, "r", 14, 4)
        s.text(x + 32, y + 20, "待办队列", "#ffb0b0", 12, weight="bold")
    return 30, draw, bw


def m_closefig(sp, lane, w):
    h = 88

    def draw(s, x, y, w_, h_):
        s.raw(f'<rect x="{x}" y="{y}" width="{w_}" height="{h_}" rx="9" fill="#0a0c10" fill-opacity="0.55" '
              f'stroke="{GREYLINE}" stroke-width="1.2"/>')
        boxes = [("file", 58, "blue", True), ("socket", 72, "blue", True), ("连接记录", 78, "purple", False)]
        bx = x + 12
        for name, bw, col, dead in boxes:
            s.raw(f'<rect x="{bx}" y="{y + 16}" width="{bw}" height="28" rx="7" fill="url(#g-{col})" '
                  f'stroke="{L.EDGE[col]}" stroke-width="1.2" opacity="{0.6 if dead else 1}"/>')
            s.text(bx + bw / 2, y + 35, name, L.WHITE, 12, "middle", "bold")
            if dead:
                cx, cy = bx + bw - 3, y + 16
                s.raw(f'<circle cx="{cx}" cy="{cy}" r="8" fill="#5f1e1e" stroke="#ff7070" stroke-width="1.5"/>')
                s.raw(f'<path d="M{cx - 3.5},{cy - 3.5} L{cx + 3.5},{cy + 3.5} M{cx + 3.5},{cy - 3.5} L{cx - 3.5},{cy + 3.5}" '
                      f'stroke="#ff9090" stroke-width="1.8" stroke-linecap="round"/>')
            bx += bw + 10
        s.text(x + 12, y + 62, "file、socket 先没，连接记录留下", L.GREY, 11.5)
        s.text(x + 12, y + 78, "（在 close 的系统调用里）", L.GREY, 11.5)
    return h, draw


MEASURE = {"step": m_step, "purple": m_purple, "judge": m_judge, "gates": m_gates, "closefig": m_closefig}


# ============================================================ 画图器
class FB:
    def __init__(self, name, title, sub):
        self.name, self.title, self.sub = name, title, sub
        self.R = {}
        self.draws = []
        self.rects = []      # (name, x0, y0, x1, y1)
        self.arrows = []
        self.bot = {1: TOP, 2: TOP, 4: TOP, 5: TOP}
        self.frees = []

    # ---- 放一摞块
    def put(self, lane, y, blocks, end=None):
        x, w = CARD[lane]
        y = y(self.R) if callable(y) else y
        if y < self.bot[lane] + 12 and self.bot[lane] > TOP:
            print(f"提示[{self.name}]：道 {lane} 上 y={y:.0f} 低于已有内容底边 {self.bot[lane]:.0f}，自动下推")
            y = self.bot[lane] + 12
        y = max(y, TOP)
        for sp in blocks:
            res = MEASURE[sp["t"]](sp, lane, w) if sp["t"] not in ("pill", "queue") else \
                (m_pill if sp["t"] == "pill" else m_queue)(sp, lane, w)
            if sp["t"] in ("pill", "queue"):
                h, draw, pw = res
                bw = pw
            else:
                h, draw = res
                bw = w
            xx = x + w - bw if sp.get("align") == "right" else x
            r = Rect(xx, y, bw, h, lane, sp.get("id") or f"{sp['t']}@{lane}:{y:.0f}")
            if sp.get("id"):
                self.R[sp["id"]] = r
            self.rects.append((r.name, xx, y, xx + bw, y + h))
            self.draws.append(lambda s, d=draw, xx=xx, y=y, bw=bw, h=h: d(s, xx, y, bw, h))
            y += h + GAP
        self.bot[lane] = y - GAP
        if end:
            self.R[end] = Rect(x, y - GAP, w, 0, lane, end)

    def free(self, x, y, w, h, drawfn, name):
        self.R[name] = Rect(x, y, w, h, 0, name)
        self.rects.append((name, x, y, x + w, y + h))
        self.frees.append((drawfn, x, y, w, h))

    def packet(self, src, dst, label, sub=None, fy1=30, fy2=22, xv=604):
        self.arrows.append(("pkt", src, dst, label, sub, fy1, fy2, xv))

    def wake(self, src, dst, fy1, fy2, kind="grey"):
        self.arrows.append(("wake", src, dst, fy1, fy2, kind))

    # ---- 收尾：出图
    def finish(self, left, right, mid="这一段结束时", legend=None, wire_note=None, key=False, key_lane=1):
        R = self.R
        if key:
            kx, kw = CARD[key_lane]
            ky = self.bot[key_lane] + 14
            self.rects.append(("key", kx, ky, kx + kw, ky + 84))
        lane_bot = max(max(self.bot.values()), max((r[4] for r in self.rects), default=0)) + 16
        # 线上的小说明(放在线上这一道底部)
        leg_h = 0
        if legend:
            leg_h = 18 * len(legend) + 14
        # 箭头几何
        geo = []
        for a in self.arrows:
            if a[0] == "pkt":
                _, src, dst, label, sub, fy1, fy2, xv = a
                A, Bb = R[src], R[dst]
                goes_right = (A.lane in (1, 2)) and (Bb.lane in (4, 5))
                xs = A.x + A.w if goes_right else A.x
                xe = Bb.x if goes_right else Bb.x + Bb.w
                ys, ye = A.y + fy1, Bb.y + fy2
                pts = [(xs, ys), (xv, ys), (xv, ye), (xe, ye)] if abs(ys - ye) > 5 else [(xs, ys), (xe, ys)]
                my = (ys + ye) / 2
                lw = max(L.tw(label, 12.5), L.tw(sub, 11.5) if sub else 0) + 18
                lh = 24 if not sub else 40
                lab = (xv if abs(ys - ye) > 5 else 604, my, lw, lh)
                geo.append(("pkt", pts, label, sub, lab, src, dst))
                self.rects_label = getattr(self, "rects_label", [])
            else:
                _, src, dst, fy1, fy2, wkind = a
                A, Bb = R[src], R[dst]
                toleft = Bb.x < A.x
                xs = A.x if toleft else A.x + A.w
                xe = (Bb.x + Bb.w) if toleft else Bb.x
                ys, ye = A.y + fy1, Bb.y + fy2
                xm = (xs + xe) / 2 + (-9 if wkind == "red" else 9) * (1 if toleft else -1)
                pts = [(xs, ys), (xm, ys), (xm, ye), (xe, ye)] if abs(ys - ye) > 5 else [(xs, ys), (xe, ys)]
                geo.append(("wake", pts, wkind, None, None, src, dst))
        # 页脚高度
        def rows_h(rows):
            hh = 0
            for kind, val in rows:
                if kind == "l":
                    hh += 18
                elif kind == "s":
                    hh += 21 * len(L.wrap(val, 14, 476))
                elif kind == "chips":
                    hh += 32
                elif kind == "t":
                    hh += 18 * len(L.wrap(val, 12, 476))
            return hh
        fh = max(rows_h(left), rows_h(right)) + 22
        y_leg = lane_bot
        pill_bot = max([g[4][1] + g[4][3] / 2 for g in geo if g[0] == "pkt"], default=0)
        lane_bot2 = max(lane_bot, pill_bot + 14 + leg_h)
        yf = lane_bot2 + 6
        H = int(yf + fh + 16)
        s = L.Fig(W, H, self.title, self.sub)
        # 灰色箭头标记
        k = s.o.index("  </defs>")
        s.o.insert(k, f'    <marker id="m-wk" markerUnits="userSpaceOnUse" markerWidth="12" markerHeight="10" refX="11" refY="5" '
                      f'orient="auto"><path d="M0,0 L12,5 L0,10 z" fill="#b4bfce"/></marker>')
        # 五道底板
        for i, (nm, col) in enumerate(LANES):
            x0, x1 = B[i] + 3, B[i + 1] - 3
            if i == 2:
                s.raw(f'<rect x="{x0}" y="82" width="{x1 - x0}" height="{lane_bot2 - 82}" rx="12" fill="#ffffff" fill-opacity="0.022" '
                      f'stroke="{L.EDGE["orange"]}" stroke-opacity="0.45" stroke-width="1" stroke-dasharray="5,5"/>')
            else:
                s.raw(f'<rect x="{x0}" y="82" width="{x1 - x0}" height="{lane_bot2 - 82}" rx="12" fill="{L.EDGE[col]}" fill-opacity="0.075" '
                      f'stroke="{L.EDGE[col]}" stroke-opacity="0.35" stroke-width="1"/>')
            cx = (x0 + x1) / 2
            s.text(cx, 106, nm, L.LIGHT[col] if i != 2 else L.LIGHT["orange"], 14, "middle", "bold")
            if i == 2:
                s.text(cx, 124, "router 只转发", L.GREY, 11.5, "middle")
        # 自由块(底图)和卡片
        for fn, x, y, w, h in self.frees:
            fn(s, x, y, w, h)
        for d in self.draws:
            d(s)
        # 箭头
        lab_rects = []
        for g in geo:
            kind, pts, label, sub, lab, src, dst = g
            if kind == "pkt":
                s.flow(rpath(pts), "orange", sw=2.8)
        for g in geo:
            kind, pts, label, sub, lab, src, dst = g
            if kind == "wake":
                d = rpath(pts)
                if label == "red":
                    s.raw(f'<path d="{d}" fill="none" stroke="{REDB}" stroke-width="2.4" stroke-dasharray="6,4" '
                          f'stroke-linecap="round" stroke-linejoin="round" marker-end="url(#m-red)"/>')
                    continue
                s.raw(f'<path d="{d}" fill="none" stroke="#b4bfce" stroke-width="2" stroke-dasharray="6,5" '
                      f'stroke-linecap="round" stroke-linejoin="round" marker-end="url(#m-wk)"/>')
                # 标签放在最长的横线上方
                segs = [(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
                hs = [sg for sg in segs if abs(sg[0][1] - sg[1][1]) < 1]
                best = max(hs, key=lambda sg: abs(sg[1][0] - sg[0][0]))
                vs = [sg for sg in segs if abs(sg[0][0] - sg[1][0]) < 1]
                if abs(best[1][0] - best[0][0]) < 40 and vs and abs(vs[0][1][1] - vs[0][0][1]) > 60:
                    vx, vy = vs[0][0][0], (vs[0][0][1] + vs[0][1][1]) / 2
                    s.raw(f'<text x="{vx - 5:g}" y="{vy:g}" fill="#c4cedc" font-size="12" font-weight="bold" text-anchor="middle" '
                          f'transform="rotate(-90 {vx - 5:g} {vy:g})">叫醒</text>')
                    lab_rects.append((f"叫醒:{src}", vx - 16, vy - 14, vx + 2, vy + 14))
                else:
                    lx = (best[0][0] + best[1][0]) / 2
                    s.text(lx, best[0][1] - 6, "叫醒", "#c4cedc", 12, "middle", "bold")
                    lab_rects.append((f"叫醒:{src}", lx - 14, best[0][1] - 19, lx + 14, best[0][1] - 3))
        for g in geo:
            kind, pts, label, sub, lab, src, dst = g
            if kind == "pkt":
                cx, cy, lw, lh = lab
                s.raw(f'<rect x="{cx - lw / 2:.1f}" y="{cy - lh / 2:.1f}" width="{lw:.1f}" height="{lh}" rx="8" fill="#161b24" '
                      f'stroke="{L.EDGE["orange"]}" stroke-width="1.3"/>')
                if sub:
                    s.text(cx, cy - 4, label, L.LIGHT["orange"], 12.5, "middle", "bold")
                    s.text(cx, cy + 12, sub, L.GREY, 11.5, "middle")
                else:
                    s.text(cx, cy + 4.5, label, L.LIGHT["orange"], 12.5, "middle", "bold")
                lab_rects.append((f"包:{label}", cx - lw / 2, cy - lh / 2, cx + lw / 2, cy + lh / 2))
        # 线上的小说明
        if legend:
            ly = lane_bot2 - leg_h + 4
            s.raw(f'<line x1="{B[2] + 14}" y1="{ly - 6}" x2="{B[3] - 14}" y2="{ly - 6}" stroke="#ffffff" stroke-opacity="0.12"/>')
            for i, (t, c) in enumerate(legend):
                s.text(B[2] + 16, ly + 12 + 18 * i, t, c, 11.5)
            lab_rects.append(("线上小说明", B[2] + 14, ly, B[3] - 14, ly + leg_h - 6))
        if wire_note:
            for i, t in enumerate(wire_note):
                s.text((B[2] + B[3]) / 2, TOP + 190 + 18 * i, t, L.GREY, 12, "middle")
        if key:
            kx, kw = CARD[key_lane]
            ky = self.bot[key_lane] + 14
            s.raw(f'<rect x="{kx}" y="{ky}" width="{kw}" height="84" rx="9" fill="#0a0c10" fill-opacity="0.55" stroke="{GREYLINE}" stroke-width="1"/>')
            s.raw(f'<rect x="{kx + 10}" y="{ky + 9}" width="26" height="14" rx="4" fill="url(#g-orange)" stroke="{L.EDGE["orange"]}" stroke-width="1.2"/>')
            s.text(kx + 46, ky + 21, "软中断当场处理", L.WHITE, 11.5)
            s.raw(f'<rect x="{kx + 10}" y="{ky + 33}" width="26" height="14" rx="4" fill="url(#g-orange)" stroke="{REDB}" stroke-width="2"/>')
            s.raw(f'<rect x="{kx + 38}" y="{ky + 35}" width="10" height="10" rx="2" fill="#ffb0b0"/>')
            s.text(kx + 56, ky + 45, "软中断收下，进待办队列", L.WHITE, 11.5)
            s.raw(f'<rect x="{kx + 10}" y="{ky + 57}" width="26" height="14" rx="4" fill="url(#g-blue)" stroke="{REDB}" stroke-width="2"/>')
            s.text(kx + 46, ky + 69, "程序放锁时处理待办队列", L.WHITE, 11.5)
        # 页脚
        s.raw(f'<rect x="14" y="{yf}" width="1172" height="{fh}" rx="12" fill="#ffffff" fill-opacity="0.04" '
              f'stroke="{L.EDGE["purple"]}" stroke-opacity="0.5" stroke-width="1"/>')
        s.text((B[2] + B[3]) / 2, yf + fh / 2 + 5, mid, L.GREY, 13, "middle", "bold")
        for rows, bx, bw in ((left, 28, 490), (right, 690, 490)):
            yy = yf + 24
            for kind, val in rows:
                if kind == "l":
                    s.text(bx, yy, val, L.GREY, 12.5, weight="bold")
                    yy += 18
                elif kind == "s":
                    for ln in L.wrap(val, 14, 476):
                        s.text(bx, yy + 2, ln, PURPLE_NAME, 14, weight="bold")
                        yy += 21
                elif kind == "t":
                    for ln in L.wrap(val, 12, 476):
                        s.text(bx, yy, ln, L.WHITE, 12)
                        yy += 18
                elif kind == "chips":
                    cx = bx
                    for i, st in enumerate(val):
                        cw = L.tw(st, 12) + 18
                        last = i == len(val) - 1
                        s.raw(f'<rect x="{cx:.1f}" y="{yy - 15}" width="{cw:.1f}" height="22" rx="11" fill="url(#g-purple)" '
                              f'stroke="{L.EDGE["purple"] if not last else "#d9b3ff"}" stroke-width="{1.2 if not last else 2}"/>')
                        s.text(cx + cw / 2, yy, st, L.WHITE if last else PURPLE_TEXT, 12, "middle", "bold" if last else None)
                        cx += cw
                        if not last:
                            s.text(cx + 7, yy, "→", L.GREY, 12, "middle")
                            cx += 14
                    yy += 32
        s.save(self.name)
        self.check(geo, lab_rects, H, lane_bot2, yf)

    # ---- 自动检查
    def check(self, geo, lab_rects, H, lane_bot2, yf):
        name = self.name
        rs = list(self.rects)
        for i in range(len(rs)):
            for j in range(i + 1, len(rs)):
                a, b = rs[i], rs[j]
                if a[1] < b[3] - 1 and b[1] < a[3] - 1 and a[2] < b[4] - 1 and b[2] < a[4] - 1:
                    print(f"警告[{name}]：块重叠 {a[0]} / {b[0]}")
        for lr in lab_rects:
            for r in rs:
                if lr[1] < r[3] and r[1] < lr[3] and lr[2] < r[4] and r[2] < lr[4]:
                    print(f"警告[{name}]：标签 {lr[0]} 压到块 {r[0]}")
        for i in range(len(lab_rects)):
            for j in range(i + 1, len(lab_rects)):
                a, b = lab_rects[i], lab_rects[j]
                if a[1] < b[3] and b[1] < a[3] and a[2] < b[4] and b[2] < a[4]:
                    print(f"警告[{name}]：标签重叠 {a[0]} / {b[0]}")
        for g in geo:
            kind, pts, label, sub, lab, src, dst = g
            segs = [(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
            for (p, q) in segs:
                x0, x1 = sorted((p[0], q[0])); y0, y1 = sorted((p[1], q[1]))
                for r in rs:
                    if r[0] in (src, dst):
                        continue
                    if x0 < r[3] and r[1] < x1 and y0 < r[4] and r[2] < y1:
                        print(f"警告[{name}]：{kind} 箭头 {src}->{dst} 穿过块 {r[0]}")
                for lr in lab_rects:
                    if lr[0] == f"包:{label}":
                        continue
                    if x0 < lr[3] and lr[1] < x1 and y0 < lr[4] and lr[2] < y1:
                        print(f"警告[{name}]：{kind} 箭头 {src}->{dst} 穿过标签 {lr[0]}")
        # 两条箭头互相穿
        for i in range(len(geo)):
            for j in range(i + 1, len(geo)):
                for (p, q) in [(geo[i][1][a], geo[i][1][a + 1]) for a in range(len(geo[i][1]) - 1)]:
                    for (u, v) in [(geo[j][1][b], geo[j][1][b + 1]) for b in range(len(geo[j][1]) - 1)]:
                        if seg_cross(p, q, u, v):
                            print(f"警告[{name}]：箭头 {geo[i][5]}->{geo[i][6]} 与 {geo[j][5]}->{geo[j][6]} 相交")
        print(f"{name}: 高 {H}，道底 {lane_bot2:.0f}")


def seg_cross(p, q, u, v):
    # 只处理横竖线
    def box(a, b):
        return (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]))
    a, b = box(p, q), box(u, v)
    return a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]


def rpath(pts, r=10):
    def dist(a, b):
        return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** .5

    def toward(a, b, d):
        n = dist(a, b)
        return (a[0] + (b[0] - a[0]) / n * d, a[1] + (b[1] - a[1]) / n * d)
    d = f"M {pts[0][0]:g} {pts[0][1]:g}"
    for i in range(1, len(pts) - 1):
        p0, p1, p2 = pts[i - 1], pts[i], pts[i + 1]
        rr = min(r, dist(p0, p1) / 2, dist(p1, p2) / 2)
        a = toward(p1, p0, rr)
        b = toward(p1, p2, rr)
        d += f" L {a[0]:.1f} {a[1]:.1f} Q {p1[0]:g} {p1[1]:g} {b[0]:.1f} {b[1]:.1f}"
    d += f" L {pts[-1][0]:g} {pts[-1][1]:g}"
    return d


def step(id, n, text, fn=(), tags=(), note=None, edge=None):
    return dict(t="step", id=id, n=n, text=text, fn=list(fn), tags=list(tags), note=note, edge=edge)


def purple(*items):
    return dict(t="purple", items=list(items))


def pill(id, text):
    return dict(t="pill", id=id, text=text)


FLAGS = [("标志（tcpdump 写法）", L.GREY), ("S：SYN", L.GREY), (".：ACK", L.GREY), ("P：PSH", L.GREY), ("F：FIN", L.GREY)]


# ============================================================ 图 1　建
def fig_setup():
    fb = FB("05-walk-1-setup.svg", "建：服务端准备好（步骤 1 到 3）",
            "只有服务端的程序在动，没有包；紫色小卡片是这一步改的字段，右上角的标签是走到的零件。")
    fb.put(5, TOP, [step("s1", 1, "服务端建三个对象", ["__sys_socket"], ["§5", "§12", "§13"]),
                    purple(("sk_state", "CLOSE"), ("icsk_rto", "1 秒"), ("拥塞窗口初值", "10 个包"),
                           "fd、file、socket、连接记录互相指上")])
    fb.put(5, TOP, [step("s2", 2, "占端口，登记等连接", ["inet_bind、inet_listen"], ["§5", "§6", "§10"]),
                    purple(("sk_state", "CLOSE → LISTEN"), "端口 9000 登记进端口表",
                           ("sk_max_ack_backlog", "16"), ("sk_ack_backlog", "0"), "放进监听表")])
    fb.put(5, TOP, [step("s3", 3, "accept 睡下", ["inet_csk_wait_for_connect"], ["§5", "§9", "§10"]),
                    purple("监听记录没变", "程序登记进等待队列", "握完等 accept 的队列是空的")])

    def objs(s, x, y, w, h):
        s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="#0d1017" stroke="{L.EDGE["purple"]}" '
              f'stroke-opacity="0.6" stroke-width="1.2"/>')
        s.text(x + 18, y + 28, "步骤 1 在服务端造出的三个对象，互相指上", L.WHITE, 13.5, weight="bold")
        bw, bh, gap = 130, 54, 60
        bx = x + 28
        by = y + 56
        items = [("file", "blue", "随 fd 和进程走"), ("socket", "blue", ""), ("连接记录", "purple", "寿命和 file 分开")]
        for i, (nm, col, cap) in enumerate(items):
            xx = bx + i * (bw + gap)
            s.raw(f'<rect x="{xx}" y="{by}" width="{bw}" height="{bh}" rx="10" fill="url(#g-{col})" stroke="{L.EDGE[col]}" '
                  f'stroke-width="1.4" filter="url(#sh)"/>')
            s.text(xx + bw / 2, by + 33, nm, L.WHITE, 15, "middle", "bold")
            if cap:
                s.text(xx + bw / 2, by + bh + 20, cap, L.GREY, 12, "middle")
            if i < 2:
                s.hl(xx + bw + 5, xx + bw + gap - 5, by + 20, color="purple", sw=2.4)
                s.hl(xx + bw + gap - 5, xx + bw + 5, by + 36, color="purple", sw=2.4)
    fb.free(310, TOP, 580, 140, objs, "objs")
    fb.finish(left=[("l", "客户端的连接记录"), ("s", "还没有")],
              right=[("l", "服务端的连接记录"), ("s", "监听的那一份：LISTEN"), ("t", "程序睡在 accept 里")],
              wire_note=["这一段", "线上没有包"])


# ============================================================ 图 2　握手
def queue(id, align=None):
    return dict(t="queue", id=id, align=align)


def fig_handshake():
    fb = FB("05-walk-2-handshake.svg", "握手：三个包（步骤 4 到 8）",
            "三次握手整个发生在客户端 connect 这一次系统调用里，三个包的收发都借它的时间；红色的包 2 进待办队列，由程序放锁时处理")
    fb.put(1, TOP, [step("s4", 4, "客户端发 SYN", ["tcp_v4_connect"], ["§6", "§7", "§8", "§9", "§14"]),
                    purple(("sk_state", "CLOSE → SYN_SENT"), ("本端端口", "内核挑的（这次是 48430）"),
                           ("write_seq", "起始编号，加 1（SYN 占一个编号）"),
                           ("packets_out", "1，重发定时器 1 秒")),
                    purple("connect 在等握手完成时放锁")], end="e4")
    fb.put(4, lambda R: R["s4"].y + 62,
           [step("s5", 5, "记握到一半，回包 2", ["tcp_v4_rcv", "tcp_conn_request、", "tcp_v4_send_synack"],
                 ["§6", "§7", "§8", "§10", "§14"], note=("借客户端 connect 的时间，当场处理", GREEN_T)),
            purple("新出现握到一半的记录\n（request_sock，\n状态 TCP_NEW_SYN_RECV）\n放进连接表",
                   ("qlen", "加 1"), ("sk_ack_backlog", "不变"))], end="e5")
    fb.put(2, lambda R: R["s5"].y + 150,
           [step("s6q", 6, "收下包 2，进待办队列", ["tcp_v4_rcv", "tcp_add_backlog"], ["§6", "§8", "§9"],
                 note="借客户端 connect 的时间", edge="red"),
            queue("q6")], end="e6q")
    fb.put(1, lambda R: max(R["q6"].y - 16, R["e4"].y + 14),
           [step("s6", 6, "connect 里处理包 2，\n变 ESTABLISHED，回包 3", ["tcp_v4_do_rcv", "tcp_finish_connect"],
                 ["§9", "§12", "§14"], note="程序在 connect 里放锁时处理", edge="red"),
            purple(("sk_state", "SYN_SENT → ESTABLISHED"), ("rcv_nxt", "服务端起始编号加 1"),
                   ("packets_out", "0，重发队列清空"), ("拥塞窗口", "10 个包"))], end="e6")
    fb.put(4, lambda R: max(R["e5"].y + 18, R["s6"].y + 92),
           [step("s7", 7, "建完整记录，\n叫醒 accept", ["tcp_check_req", "tcp_v4_syn_recv_sock、", "inet_ehash_nolisten"],
                 ["§5", "§6", "§8", "§9", "§10"], note=("借客户端 connect 的时间，当场处理，在 tcp_check_req 里处理", GREEN_T)),
            purple(("sk_state", "新连接记录出生，SYN_RECV → ESTABLISHED"), ("rcv_nxt", "客户端起始编号加 1"),
                   ("qlen", "减 1"), ("sk_ack_backlog", "加 1"), "握到一半的记录被新记录顶替")], end="e7")
    fb.put(5, lambda R: R["s7"].y + 10,
           [step("s8", 8, "accept 返回，read 睡下", ["inet_accept"], ["§5", "§9", "§10"],
                 note="第一次 read 睡在 sk_wait_data"),
            purple(("sk_socket", "指向新 socket"), ("sk_wq", "换成 socket 自带的"), ("sk_ack_backlog", "减 1"),
                   "fd 4、file、socket、\n连接记录连成一串")], end="e8")
    fb.packet("s4", "s5", "包 1 S", fy1=30, fy2=22, xv=586)
    fb.packet("s5", "s6q", "包 2 S.", fy1=70, fy2=22, xv=622)
    fb.wake("q6", "s6", 15, 30, kind="red")
    fb.packet("s6", "s7", "包 3 .", fy1=70, fy2=22, xv=586)
    fb.wake("s7", "s8", 46, 36)
    fb.finish(left=[("l", "客户端的连接记录"), ("s", "ESTABLISHED"), ("t", "包 2 由客户端的程序在 connect 里处理")],
              right=[("l", "服务端的连接记录"), ("s", "ESTABLISHED（程序睡在 read 里）"), ("t", "监听那一份仍是 LISTEN")],
              legend=FLAGS, key=True)


# ============================================================ 图 3　一次收发
def fig_data():
    fb = FB("05-walk-3-data.svg", "一次收发：四个包（步骤 9 到 13）",
            "橙色箭头是包 4 到包 7；红色的包 5、7 进待办队列，由程序放锁时处理；紫色小卡片是那一步改的队列和计数")
    fb.put(1, TOP, [step("s9", 9, "数据拷进内核", ["tcp_sendmsg_locked"], ["§7", "§9", "§13", "§16"], note="这一步没有包发出"),
                    purple(("sk_write_queue", "多一个容器，6 字节数据在页里"), ("write_seq", "加 6"),
                           ("sk_wmem_queued", "加上容器占的内存"))], end="e9")
    fb.put(1, lambda R: R["e9"].y + 18,
           [step("s10", 10, "过检查，发出包 4", ["tcp_write_xmit"], ["§7", "§9", "§12", "§15"],
                 note="发包 4 时，服务端的软中断借这次 write 的时间收下它"),
            dict(t="gates", rows=[("拥塞窗口", "tcp_cwnd_test"), ("对方窗口", "tcp_snd_wnd_test"), ("小包合并", "tcp_nagle_test")]),
            purple(("snd_nxt", "前进到容器末尾"), "容器从发送队列移到重发队列，发出去的是克隆的副本",
                   ("packets_out", "0 → 1"), "挂的是试探定时器（icsk_pending 是 5），不是重发定时器")], end="e10")
    fb.put(4, lambda R: R["s10"].y + 46,
           [step("s11", 11, "收包 4，回包 5", ["tcp_rcv_established"], ["§9", "§7", "§13"],
                 note=("借客户端 write 的时间，当场处理", GREEN_T)),
            dict(t="judge", lines=[("判断：程序占着吗？", L.WHITE), ("答：没占，当场处理", GREEN_T)]),
            purple(("rcv_nxt", "加 6"), ("接收队列", "多一个容器"), ("sk_rmem_alloc", "加上这个容器"), ("确认号", "7"))], end="e11")
    fb.put(5, lambda R: R["s11"].y + 20, [pill("p_read", "read 被叫醒")])
    fb.put(5, lambda R: R["e11"].y + 14,
           [step("s12", 12, "读走，写回", ["tcp_recvmsg_locked"], ["§7", "§9", "§13", "§15"]),
            purple(("copied_seq", "加 6"), "接收队列空了", "回声 6 字节进发送队列，再进重发队列",
                   ("write_seq、snd_nxt", "各加 6"), ("packets_out", "1，挂的也是试探定时器"),
                   "write 回声时占着记录，包 7 在这期间到达，进待办队列")], end="e12")
    fb.put(2, lambda R: R["s11"].y + 130,
           [step("s13q", 13, "包 5 进待办队列", ["tcp_v4_rcv", "tcp_add_backlog"], ["§6", "§8", "§9"],
                 note="借客户端 write 的时间", edge="red"),
            queue("q13")], end="e13q")
    fb.put(1, lambda R: max(R["q13"].y - 16, R["e10"].y + 14),
           [step("s13a", 13, "write 里处理包 5，\n删底稿", ["tcp_ack"], ["§7", "§9", "§14"],
                 note="程序在 write 里放锁时处理", edge="red"),
            purple(("snd_una", "前进到 write_seq"), "重发队列清空", ("packets_out", "0，定时器撤掉"),
                   ("srtt_us、icsk_rto", "更新"))], end="e13a")
    fb.put(2, lambda R: max(R["e13q"].y + 24, R["s12"].y + 10),
           [step("s13g", 13, "包 6 当场处理，\n回包 7", ["tcp_rcv_established"], ["§6", "§8"],
                 note=("借服务端 write 的时间，当场处理", GREEN_T)),
            purple(("rcv_nxt", "加 6"), "接收队列进一个出一个")], end="e13g")
    fb.put(1, lambda R: max(R["s13g"].y + 8, R["e13a"].y + 14),
           [step("s13r", 13, "read 读走 6 字节", note="三遍里两遍先睡下、被包 6 叫醒，一遍没睡")])
    fb.put(4, lambda R: max(R["s13g"].y + 92, R["e11"].y + 14),
           [step("s13k", 13, "包 7 进待办队列", ["tcp_v4_rcv", "tcp_add_backlog"], ["§6", "§8", "§9"],
                 note="借服务端 write 的时间", edge="red"),
            queue("q13b", align="right")], end="e13k")
    fb.put(5, lambda R: max(R["q13b"].y - 16, R["e12"].y + 14),
           [step("s13c", 13, "write 里处理包 7，\n删底稿", ["tcp_ack"], ["§7", "§9", "§14"],
                 note="程序在 write 里放锁时处理", edge="red"),
            purple("服务端的 snd_una、重发队列、packets_out 和定时器同样回到空")], end="e13c")
    fb.packet("s10", "s11", "包 4 P.", sub="6 字节", fy1=34, fy2=22, xv=604)
    fb.packet("s11", "s13q", "包 5 .", fy1=60, fy2=22, xv=566)
    fb.wake("q13", "s13a", 15, 30, kind="red")
    fb.packet("s12", "s13g", "包 6 P.", sub="6 字节", fy1=28, fy2=22, xv=612)
    fb.packet("s13g", "s13k", "包 7 .", fy1=66, fy2=22, xv=566)
    fb.wake("q13b", "s13c", 15, 30, kind="red")
    fb.wake("s11", "p_read", 32, 12)
    fb.wake("s13g", "s13r", 40, 24)
    fb.finish(left=[("l", "客户端的连接记录"), ("s", "ESTABLISHED"), ("t", "发送、重发、接收三个队列都空，定时器撤掉"),
                    ("t", "10 个包里这一段占 4 个，其中包 5、7 进了待办队列")],
              right=[("l", "服务端的连接记录"), ("s", "ESTABLISHED"), ("t", "发送、重发、接收三个队列都空，定时器撤掉")],
              legend=FLAGS, key=True, key_lane=4)


# ============================================================ 图 4　关闭
def fig_close():
    fb = FB("05-walk-4-close.svg", "关闭：三个包（步骤 14 到 16）",
            "两份连接记录各一条状态线；服务端的连接记录在服务端程序 close 的系统调用里销毁，客户端的换成小记录")
    fb.put(1, TOP, [step("s14", 14, "close，发出包 8", ["tcp_close"], ["§5", "§7", "§14"]),
                    purple(("sk_state", "ESTABLISHED → FIN_WAIT1"), ("write_seq", "加 1"), "挂的是试探定时器（icsk_pending 是 5）",
                           ("SOCK_DEAD", "置上，没有 socket（sock_orphan）")),
                    dict(t="closefig")], end="e14")
    fb.put(4, lambda R: R["s14"].y + 40,
           [step("s14b", 14, "收包 8，\n变 CLOSE_WAIT", ["tcp_data_queue、", "tcp_fin"],
                 note=("借客户端 close 的时间，当场处理包 8", GREEN_T)),
            purple(("sk_state", "ESTABLISHED → CLOSE_WAIT"), ("rcv_nxt", "加 1"),
                   "收包 8 时调了 tcp_send_delayed_ack，没调 tcp_send_ack")], end="e14b")
    fb.put(5, lambda R: R["s14b"].y + 60,
           [step("s14c", 14, "read 返回 0", note="靠“对方不会再发了”的标记")], end="e14c")
    fb.put(5, lambda R: max(R["e14c"].y + 40, R["e14b"].y + 30),
           [step("s15", 15, "close，发出包 9", ["tcp_close（同步骤 14）", "tcp_close_state"], ["§5", "§6", "§8", "§14", "§15"],
                 note="包 10 发出时服务端的程序还在 close 里"),
            purple(("sk_state", "CLOSE_WAIT → LAST_ACK"), "确认带在包 9 里；发完挂的是试探定时器")], end="e15")
    fb.put(2, lambda R: R["s15"].y + 20,
           [step("s15b", 15, "收包 9，回包 10，\n进 TIME_WAIT", ["tcp_fin", "tcp_time_wait、", "tcp_done"],
                 note=("借服务端 close 的时间，当场处理包 9", GREEN_T)),
            purple(("sk_state", "FIN_WAIT1 → FIN_WAIT2 → TIME_WAIT 的处理"),
                   "2368 字节的连接记录销毁，换成只留 60 秒、280 字节的小记录 inet_timewait_sock")], end="e15b")
    fb.put(4, lambda R: max(R["s15b"].y + 100, R["e14b"].y + 40),
           [step("s16q", 16, "包 10 进待办队列", ["tcp_v4_rcv", "tcp_add_backlog"], ["§6", "§8", "§9"],
                 note="借服务端 close 的时间", edge="red"),
            queue("q16", align="right")], end="e16q")
    fb.put(5, lambda R: max(R["q16"].y - 16, R["e15"].y + 14),
           [step("s16", 16, "服务端的程序在 close 里\n处理包 10，连接记录销毁", ["tcp_rcv_state_process", "tcp_done"],
                 ["§5", "§6", "§8", "§9", "§14"], note="程序在 close 里放锁时处理", edge="red"),
            purple(("sk_state", "LAST_ACK → CLOSE"), "从连接表摘掉", "定时器清掉（tcp_done、inet_csk_destroy_sock）")], end="e16")
    fb.packet("s14", "s14b", "包 8 F.", fy1=30, fy2=22, xv=604)
    fb.packet("s15", "s15b", "包 9 F.", sub="带着对包 8 的确认", fy1=30, fy2=24, xv=604)
    fb.packet("s15b", "s16q", "包 10 .", fy1=60, fy2=22, xv=604)
    fb.wake("q16", "s16", 15, 30, kind="red")
    fb.finish(left=[("l", "客户端的连接记录：状态线"),
                    ("chips", ["ESTABLISHED", "FIN_WAIT1", "FIN_WAIT2", "TIME_WAIT"]),
                    ("s", "只剩一个留 60 秒的小记录")],
              right=[("l", "服务端的连接记录：状态线"),
                     ("chips", ["ESTABLISHED", "CLOSE_WAIT", "LAST_ACK", "CLOSE"]),
                     ("s", "只剩监听的那一份（LISTEN）"), ("t", "服务端的连接记录在服务端 close 里销毁")],
              legend=FLAGS, key=True)


if __name__ == "__main__":
    fig_setup()
    fig_handshake()
    fig_data()
    fig_close()
