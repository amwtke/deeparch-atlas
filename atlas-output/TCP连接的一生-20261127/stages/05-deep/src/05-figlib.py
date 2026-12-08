#!/usr/bin/env python3
"""第五篇画图的公用部件(自己完整，不依赖第三篇目录)。画 pics/05-*.svg 用。

载入方法(文件名带连字符，不能直接 import)，放在每张图脚本的开头：

    import importlib.util
    from pathlib import Path
    HERE = Path(__file__).resolve().parent
    _sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "05-figlib.py")
    L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

============================== 部件一览 ==============================
常量
  C           五种语义色 (填充, 边框, 文字)：blue 程序一侧 / orange 包一侧 / purple 队列表 / red 定时器和删掉 / green 新加
  WHITE GREY DIM   三档文字灰度；EDGE[色名]=边框色，LIGHT[色名]=文字色 (EDGE/LIGHT 另有 "grey")
函数
  tw(text, size)             估文字宽度：汉字(及全角符号)按 1 个字宽，英文数字和半角符号按 0.6 个字宽
  wrap(text, size, maxw)     按宽度自动换行，返回行的列表；英文单词不拆，行首不出现标点
类 Fig(Svg)  —— 画布。Fig(w, h, title, sub) 画好深色底、渐变、投影、箭头样式、标题、副标题
  s.text(x, y, 字, fill, size, anchor, weight)      一行字(y 是基线)
  s.note(x, y, 行列表, color, size, gap, anchor)    几行小字；行可写成 (颜色, 字)
  s.panel(x, y, w, h, label=None)                   浅色圆角底板
  s.card(x, y, w, h, color, title, lines, badge, size, align)   渐变圆角卡片，第一行粗体，后面是小字
  s.ecard(x, y, w, h, color, title, lines, state, tag)          演变图用卡片，state 见下
  s.tag(x, y, text, kind)                           卡片右上角压边的小标签：kind="new" 绿 / "del" 红
  s.badge(cx, cy, n, color)                         圆形编号
  s.pill(x, y, text, color, w, anchor)              药丸形标签(高 24)，返回宽度
  s.slots(x, y, "ppp..x", size, gap)                一格一格的队列：f/a/g/b/p/r 满格(白/橙/绿/蓝/紫/红)，. 空，x 丢掉，_ 缺口
  s.flow(d, color, sw, dash, label, lx, ly)         带箭头的路径 d (SVG path 写法)，color: w/d/blue/green/orange/red/purple
  s.hl(x1, x2, y, **kw)  s.vl(x, y1, y2, **kw)      横线、竖线箭头(参数同 flow)
  s.dim(opacity)                                    with s.dim(): ...  括号里画的东西整体调暗
  s.raw(svgtext)                                    直接写一段 SVG
演变图专用
  s, ys = evo_canvas(title, sub, n, row_h=204, gap=44, legend_extra=[(色名, 说明), ...])
        画好标题、副标题、n 行底板、左右栏分隔线、底部图例；返回画布和每行顶部的 y。右栏从 x=RIGHT_X(290) 到 1170
  evo_left(s, y, row_h, period, version, lines)     左栏：时期药丸、版本一行、几行白话(自动换行，放不下会打印警告)
  evo_between(s, ys, i, row_h, label)               第 i 行和第 i+1 行之间：向下箭头加"是什么事逼着改的"药丸
  state 取值(ecard 的参数)：
    None / "chg"  正常亮度；给了 tag 就在右上角加绿色小标签(写"新"或版本号)——"chg" 和 None 一样，只是读脚本时好认
    "new"         新加的：正常亮度，右上角绿色小标签(tag 默认写"新")
    "same"        没变的：整体透明度 0.45
    "del"         删掉的：红色虚线框，右上角红色小标签(tag 默认写"删")
  同一样东西在每一行要画在同一个 x、y、宽、高：在脚本里把位置写成常量，每行只改状态和文字。
使用
  s.save("05-NN-xxx-path.svg")                            写到 pics/ (本文件所在目录的上一层)，目录不存在会建

============================== 容易出错的地方 ==============================
1 标签压标题：tag 压在卡片上边缘，上下各约 10px，卡片内顶部或外框上方 25px 内不能有字，否则被标签盖住。
2 位置没对齐：同一样东西每一行用同一组位置常量，只改状态和文字，不要每行重新估坐标。
3 药丸和左栏超长：药丸文字不超过 16 字，evo_between 超了会打印警告；左栏一行约 18 个汉字，自动换行，超出行底只打印警告，要看终端输出。
4 变暗：state="same" 只管卡片本身，卡片外的箭头和文字要自己放进 with s.dim():。
5 行高：按 row_h=204 算，行内内容要在行顶往下 184px 以内，放不下就删内容。
6 标签宽度：tag 的宽度按 tw 估算，版本号长(如 2.3.41pre2)的标签会向左伸出，要留出空位。

============================== 最小的例子 ==============================
    s, ys = L.evo_canvas("§X 零件：从 1992 到今天变了几次", "每一行是一个时期。……", n=2)
    for i, y in enumerate(ys):
        L.evo_left(s, y, 204, ["1992 到 1994", "1996 到 1999"][i], "0.98 到 1.0", ["一行白话", "又一行白话"])
        s.ecard(300, y + 20, 200, 70, "purple", "待办队列", ["无上限"], state=None if i == 0 else "same")
        if i == 1:
            s.ecard(560, y + 20, 200, 70, "blue", "新东西", ["说明"], state="new", tag="2.3.4")
    L.evo_between(s, ys, 0, 204, "多个 CPU 来了")
    s.save("05-NN-xxx-path.svg")
"""
from contextlib import contextmanager
from html import escape as E
from pathlib import Path

PICS = Path(__file__).resolve().parent.parent / "pics"

C = {  # 填充, 边框, 文字
    "blue":   ("#1e3a5f", "#4080c0", "#88c0ff"),
    "red":    ("#5f1e1e", "#c04040", "#ff8888"),
    "green":  ("#1e5f3a", "#40c060", "#88ff88"),
    "orange": ("#5f3a1e", "#c08040", "#ffaa55"),
    "purple": ("#3a1e5f", "#8040c0", "#c088ff"),
}
WHITE, GREY, DIM = "#e0e6f0", "#a8b3c2", "#5c6675"
LIGHT = {k: v[2] for k, v in C.items()}
EDGE = {k: v[1] for k, v in C.items()}
EDGE["grey"] = "#5c6675"
LIGHT["grey"] = "#a8b3c2"

RIGHT_X = 290        # 演变图右栏起点
LEFT_X = 30          # 演变图左栏起点
PANEL_X, PANEL_W = 20, 1160


def tw(text, size):
    """估一段文字画出来有多宽：汉字按 1 个字宽，英文数字按 0.6 个字宽。"""
    return sum(size * (1.0 if ord(ch) > 255 else 0.6) for ch in text)


_NOSTART = set("，。、：；！？）)」』,.:;!?")


def wrap(text, size, maxw):
    """按宽度换行。英文单词(连续的非汉字非空格字符)不拆；标点不放行首。返回行的列表。"""
    toks, cur = [], ""
    for ch in text:
        if ord(ch) > 255:
            if cur:
                toks.append(cur)
                cur = ""
            toks.append(ch)
        elif ch == " ":
            if cur:
                toks.append(cur)
                cur = ""
            toks.append(" ")
        else:
            cur += ch
    if cur:
        toks.append(cur)
    lines, line = [], ""
    for t in toks:
        if t == " " and not line:
            continue
        if line and tw(line + t, size) > maxw and not (t[0] in _NOSTART):
            lines.append(line.rstrip())
            line = "" if t == " " else t
        else:
            line += t
    if line.strip():
        lines.append(line.rstrip())
    return lines


class Svg:
    """最底层：一个 SVG 文件的写入器。一般不直接用，用 Fig。"""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.o = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" '
            f'font-family="JetBrains Mono, Consolas, monospace" font-size="14">',
            '  <defs>',
            '  </defs>',
            f'  <rect width="{w}" height="{h}" fill="#0a0c10"/>',
        ]

    def text(self, x, y, s, fill=WHITE, size=14, anchor="start", weight=None):
        wt = f' font-weight="{weight}"' if weight else ""
        self.o.append(f'  <text x="{x:g}" y="{y:g}" fill="{fill}" font-size="{size}" '
                      f'text-anchor="{anchor}"{wt} xml:space="preserve">{E(s)}</text>')

    def save(self, name):
        self.o.append("</svg>")
        PICS.mkdir(exist_ok=True)
        (PICS / name).write_text("\n".join(self.o) + "\n", encoding="utf-8")
        print(f"{name}: {self.w}x{self.h}")


class Fig(Svg):
    def __init__(self, w, h, title, sub=None):
        super().__init__(w, h)
        k = self.o.index('  </defs>')
        extra = []
        for name, (fill, stroke, _) in C.items():
            extra.append(f'    <linearGradient id="g-{name}" x1="0" y1="0" x2="0" y2="1">'
                         f'<stop offset="0" stop-color="{stroke}" stop-opacity="0.42"/>'
                         f'<stop offset="1" stop-color="{fill}" stop-opacity="0.95"/></linearGradient>')
        extra.append('    <linearGradient id="g-grey" x1="0" y1="0" x2="0" y2="1">'
                     '<stop offset="0" stop-color="#5c6675" stop-opacity="0.35"/>'
                     '<stop offset="1" stop-color="#1a1f28" stop-opacity="0.95"/></linearGradient>')
        extra.append('    <filter id="sh" x="-10%" y="-10%" width="120%" height="140%">'
                     '<feDropShadow dx="0" dy="4" stdDeviation="5" flood-color="#000" flood-opacity="0.55"/></filter>')
        for mid, col in (("m-w", "#c4cedc"), ("m-d", DIM), ("m-blue", EDGE["blue"]), ("m-green", EDGE["green"]),
                         ("m-orange", EDGE["orange"]), ("m-red", EDGE["red"]), ("m-purple", EDGE["purple"])):
            extra.append(f'    <marker id="{mid}" markerUnits="userSpaceOnUse" markerWidth="12" markerHeight="10" '
                         f'refX="11" refY="5" orient="auto"><path d="M0,0 L12,5 L0,10 z" fill="{col}"/></marker>')
        self.o[k:k] = extra
        self.text(w / 2, 40, title, WHITE, 21, "middle", "bold")
        if sub:
            self.text(w / 2, 64, sub, GREY, 13, "middle")

    def raw(self, t):
        self.o.append("  " + t)

    @contextmanager
    def dim(self, opacity=0.45):
        """with s.dim(): ... 括号里画的东西整体变暗(表示"没变的")。"""
        self.raw(f'<g opacity="{opacity}">')
        yield
        self.raw('</g>')

    # ---- 底板、卡片 ----
    def panel(self, x, y, w, h, label=None, strong=False):
        self.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="#ffffff" fill-opacity="{0.045 if strong else 0.028}"/>')
        if label:
            self.text(x + 16, y + 24, label, DIM, 12.5, weight="bold")

    def _card_text(self, x, y, w, title, lines, badge, size, align, tfill=WHITE, lfill=None):
        tx = x + 16
        if badge is not None:
            self.badge(x + 24, y + 25, badge, "blue")
            tx = x + 46
        ty = y + 30
        if title:
            if align == "middle":
                self.text(x + w / 2, ty, title, tfill, size, "middle", "bold")
            else:
                self.text(tx, ty, title, tfill, size, weight="bold")
            ty += 23
        else:
            ty = y + 24
        for ln in lines:
            col, txt = (ln if isinstance(ln, tuple) else (lfill or GREY, ln))
            if align == "middle":
                self.text(x + w / 2, ty, txt, col, 12, "middle")
            else:
                self.text(x + 16, ty, txt, col, 12)
            ty += 19

    def card(self, x, y, w, h, color, title=None, lines=(), badge=None, size=14, align="start", shadow=True):
        stroke = EDGE.get(color, "#5c6675")
        sh = ' filter="url(#sh)"' if shadow else ""
        self.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="11" fill="url(#g-{color})" '
                 f'stroke="{stroke}" stroke-width="1.4"{sh}/>')
        self._card_text(x, y, w, title, lines, badge, size, align)

    def tag(self, x, y, text, kind="new", size=11.5):
        """压在卡片上边缘的小标签，(x, y) 是标签右端、上边缘的位置：x 取 卡片右边 - 8，y 取卡片顶。"""
        w = tw(text, size) + 14
        fill, stroke, tcol = (C["green"][0], C["green"][1], C["green"][2]) if kind == "new" else \
                             (C["red"][0], C["red"][1], C["red"][2])
        self.raw(f'<rect x="{x - w:.1f}" y="{y - 10}" width="{w:.1f}" height="19" rx="9.5" fill="{fill}" '
                 f'stroke="{stroke}" stroke-width="1.2"/>')
        self.text(x - w / 2, y + 3.5, text, tcol, size, "middle", "bold")

    def ecard(self, x, y, w, h, color, title=None, lines=(), state=None, tag=None, size=14, align="start"):
        """演变图的卡片，state: None/"chg"/"new" 正常亮度(有 tag 或 new 则加绿标签)，"same" 调暗，"del" 红虚线框。"""
        if state == "same":
            with self.dim():
                self.card(x, y, w, h, color, title, lines, size=size, align=align)
        elif state == "del":
            self.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="11" fill="{C["red"][0]}" fill-opacity="0.16" '
                     f'stroke="{C["red"][1]}" stroke-width="1.8" stroke-dasharray="7,5"/>')
            self._card_text(x, y, w, title, lines, None, size, align, tfill="#c4cedc", lfill="#8892a0")
            self.tag(x + w - 8, y, tag or "删", "del")
        else:
            self.card(x, y, w, h, color, title, lines, size=size, align=align)
            if state == "new" and not tag:
                tag = "新"
            if tag:
                self.tag(x + w - 8, y, tag, "new")

    def badge(self, cx, cy, n, color, r=13):
        self.raw(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{EDGE.get(color, "#8892a0")}"/>')
        self.text(cx, cy + 5, str(n), "#0a0c10", 13 if r >= 13 else 11.5, "middle", "bold")

    def pill(self, x, y, text, color="w", w=None, anchor="start", size=12.5):
        col = {"w": "#c4cedc"}.get(color) or LIGHT.get(color, color)
        w = w or tw(text, size) + 24
        if anchor == "middle":
            x = x - w / 2
        elif anchor == "end":
            x = x - w
        self.raw(f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="24" rx="12" fill="{col}" fill-opacity="0.14" '
                 f'stroke="{col}" stroke-opacity="0.75" stroke-width="1"/>')
        self.text(x + w / 2, y + 16.5, text, col, size, "middle")
        return w

    def slots(self, x, y, states, size=13, gap=4):
        """一格一格的队列。f/a/g/b/p/r=白/橙/绿/蓝/紫/红满格，.=空格，x=被丢掉的，_=缺口。返回右端 x。"""
        fills = {"f": "#cfd8e6", "a": LIGHT["orange"], "g": LIGHT["green"], "b": LIGHT["blue"],
                 "p": LIGHT["purple"], "r": LIGHT["red"]}
        for i, c in enumerate(states):
            sx = x + i * (size + gap)
            if c in fills:
                self.raw(f'<rect x="{sx}" y="{y}" width="{size}" height="{size}" rx="3" fill="{fills[c]}" fill-opacity="0.92"/>')
            elif c == "x":
                self.raw(f'<rect x="{sx}" y="{y}" width="{size}" height="{size}" rx="3" fill="none" stroke="{LIGHT["red"]}" stroke-width="1.4"/>')
                self.raw(f'<path d="M{sx + 3},{y + 3} L{sx + size - 3},{y + size - 3} M{sx + size - 3},{y + 3} L{sx + 3},{y + size - 3}" '
                         f'stroke="{LIGHT["red"]}" stroke-width="1.4"/>')
            elif c == "_":
                self.raw(f'<rect x="{sx}" y="{y}" width="{size}" height="{size}" rx="3" fill="none" stroke="#e0e6f0" '
                         f'stroke-opacity="0.55" stroke-width="1" stroke-dasharray="3,2"/>')
            else:
                self.raw(f'<rect x="{sx}" y="{y}" width="{size}" height="{size}" rx="3" fill="#ffffff" fill-opacity="0.07" '
                         f'stroke="#ffffff" stroke-opacity="0.22" stroke-width="1"/>')
        return x + len(states) * (size + gap)

    # ---- 线 ----
    def flow(self, d, color="w", sw=2.2, dash=None, label=None, lx=None, ly=None, lcolor=None, lsize=11.5, anchor="middle", head=True):
        stroke = {"w": "#c4cedc", "d": DIM}.get(color) or EDGE[color]
        ds = f' stroke-dasharray="{dash}"' if dash else ""
        mk = f' marker-end="url(#m-{color})"' if head else ""
        self.raw(f'<path d="{d}" fill="none" stroke="{stroke}" stroke-width="{sw}" stroke-linecap="round" '
                 f'stroke-linejoin="round"{ds}{mk}/>')
        if label:
            self.text(lx, ly, label, lcolor or ({"w": GREY, "d": DIM}.get(color) or LIGHT[color]), lsize, anchor)

    def hl(self, x1, x2, y, **kw):
        self.flow(f"M {x1} {y} H {x2}", **kw)

    def vl(self, x, y1, y2, **kw):
        self.flow(f"M {x} {y1} V {y2}", **kw)

    def note(self, x, y, lines, color=None, size=12, gap=19, anchor="start"):
        for i, ln in enumerate(lines):
            col, txt = (ln if isinstance(ln, tuple) else (color or GREY, ln))
            self.text(x, y + i * gap, txt, col, size, anchor)


# ====================================================================== 演变图专用
def evo_canvas(title, sub, n, row_h=204, gap=44, top=92, legend_extra=(), legend_new="这一期新加的 / 改了的"):
    """演变图画布：标题、副标题、n 行底板(左右栏之间一条分隔线)、底部图例。返回 (画布, 每行顶部 y 的列表)。"""
    bottom = top + n * row_h + (n - 1) * gap
    s = Fig(1200, bottom + 78, title, sub)
    ys = [top + i * (row_h + gap) for i in range(n)]
    for y in ys:
        s.panel(PANEL_X, y, PANEL_W, row_h, strong=True)
        s.raw(f'<line x1="{RIGHT_X - 10}" y1="{y + 14}" x2="{RIGHT_X - 10}" y2="{y + row_h - 14}" '
              f'stroke="#ffffff" stroke-opacity="0.10" stroke-width="1"/>')
    # ---- 图例：第一行三种状态，第二行用到的颜色 ----
    ly = bottom + 30
    x = 30
    s.raw(f'<rect x="{x}" y="{ly - 12}" width="42" height="24" rx="6" fill="url(#g-grey)" stroke="{EDGE["grey"]}"/>')
    s.tag(x + 40, ly - 12, "新", "new")
    s.text(x + 54, ly + 4, legend_new, GREY, 12)
    x += 54 + tw(legend_new, 12) + 34
    s.raw(f'<g opacity="0.45"><rect x="{x}" y="{ly - 12}" width="42" height="24" rx="6" fill="url(#g-grey)" stroke="{EDGE["grey"]}"/></g>')
    s.text(x + 54, ly + 4, "没变的(调暗)", GREY, 12)
    x += 54 + tw("没变的(调暗)", 12) + 34
    s.raw(f'<rect x="{x}" y="{ly - 12}" width="42" height="24" rx="6" fill="{C["red"][0]}" fill-opacity="0.16" '
          f'stroke="{C["red"][1]}" stroke-width="1.6" stroke-dasharray="6,4"/>')
    s.tag(x + 40, ly - 12, "删", "del")
    s.text(x + 54, ly + 4, "删掉的", GREY, 12)
    x = 30
    for col, label in legend_extra:
        s.raw(f'<rect x="{x}" y="{ly + 22}" width="14" height="14" rx="4" fill="url(#g-{col})" stroke="{EDGE[col]}" stroke-width="1.2"/>')
        s.text(x + 22, ly + 34, label, GREY, 12)
        x += 22 + tw(label, 12) + 28
    return s, ys


def evo_left(s, y, row_h, period, version, lines, size=12.5, maxw=226):
    """左栏：时期药丸、版本一行、几行白话。返回最后一行的基线 y，放不下会打印警告。"""
    s.pill(LEFT_X + 6, y + 14, period, "w", size=13)
    s.text(LEFT_X + 6, y + 62, version, LIGHT["orange"], size, weight="bold")
    ty = y + 88
    for ln in lines:
        for part in wrap(ln, size, maxw):
            s.text(LEFT_X + 6, ty, part, GREY, size)
            ty += 19
    last = ty - 19
    if last > y + row_h - 10:
        print(f"警告：{period} 左栏文字超出行底 {last - (y + row_h - 10):.0f}px")
    return last


def evo_between(s, ys, i, row_h, label):
    """第 i 行和第 i+1 行之间：左栏位置一个向下的箭头，旁边一个药丸写"是什么事逼着改的"(不超过 16 个字)。"""
    y1, y2 = ys[i] + row_h + 3, ys[i + 1] - 3
    if len(label) > 16:
        print(f"警告：药丸文字超过 16 字：{label}")
    s.vl(150, y1, y2, color="w", sw=2.4)
    s.pill(170, (y1 + y2) / 2 - 12, label, "w", size=13)
