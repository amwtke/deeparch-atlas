#!/usr/bin/env python3
"""把 src/logs/ 里实跑日志的一段摘录渲染成终端样式的 SVG,放进 pics/。

和第一篇的 01-render-shots.py 外观相同,区别是这里只画规格文件里列出的摘录,不画整份日志。
图里的每一行文字都逐字取自日志指定的行号范围,本脚本只负责排版、上色和折行,不改内容
(制表符按 8 列展开,这是唯一的变形):
  - `$ ` 开头的行:命令。`$ ` 绿色,命令白色
  - `# ` 开头的行:脚本加的说明,橙色
  - 其余:命令的原始输出,灰蓝色
  - 超过一屏宽的行按终端的方式折行

用法:python3 03-render-shots.py 03-shots-a.tsv [更多.tsv ...]

规格文件每行 4 列,用制表符分隔(空行和 # 开头的行忽略):
  <图名>  <日志文件名>  <起始行>  <结束行>
可选第 5 列 `out=137,165`:这些日志行是命令的输出(例如文件内容恰好以 `# ` 开头),
按输出色画,不按说明色画。

输出 pics/03-shot-<图名>.svg。规则:
  - 一张图最多 40 行日志,超过就拒绝(整批都不写)
  - 图名只能是小写字母、数字和连字符;日志文件名不能带路径;只写 03-shot-*.svg
  - 起始行不是 `$ ` 或 `# ` 开头时只给出警告
  - 每张图的页脚写明 `<日志文件名> 第 <起> – <止> 行`
"""
import html
import re
import sys
import unicodedata
from pathlib import Path

SRC = Path(__file__).resolve().parent
LOGS = SRC / "logs"
PICS = SRC.parent / "pics"

MAX_LINES = 40
W = 1200
PAD_X = 28
FONT = 14
CH = 8.43
COLS = int((W - 2 * PAD_X) / CH)
LH = 21
BAR = 34
TOP = BAR + 30
FOOT = 46
TITLE = "Linux 虚拟机 git-lab · 实跑日志摘录"

NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
OUT_RE = re.compile(r"^out=(\d+(?:,\d+)*)$")


def cw(c):
    return 2 if unicodedata.east_asian_width(c) in "WF" else 1


def wrap(s, cols):
    out, cur, w = [], "", 0
    for c in s:
        if w + cw(c) > cols:
            out.append(cur)
            cur, w = "", 0
        cur += c
        w += cw(c)
    out.append(cur)
    return out


def rows_of(lines, force_out):
    """lines: [(行号, 原文)]。force_out: 行号集合,这些行一律按输出画。"""
    rows = []
    for no, raw in lines:
        raw = raw.rstrip("\n").expandtabs(8)
        if no in force_out:
            rows += [("out", p, 0) for p in wrap(raw, COLS)]
        elif raw.startswith("$ "):
            parts = wrap(raw, COLS)
            rows.append(("prompt", parts[0], 2))
            rows += [("cmd", p, 0) for p in parts[1:]]
        elif raw.startswith("# "):
            rows += [("note", p, 0) for p in wrap(raw, COLS)]
        else:
            rows += [("out", p, 0) for p in wrap(raw, COLS)]
    return rows


def draw(name, log, first, last, lines, force_out):
    rows = rows_of(lines, force_out)
    H = TOP + len(rows) * LH + FOOT
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" '
         f'font-family="JetBrains Mono, Consolas, monospace" font-size="{FONT}">',
         f'  <rect width="{W}" height="{H}" fill="#0a0c10"/>',
         f'  <rect x="8" y="8" width="{W-16}" height="{H-16}" rx="10" fill="#0d1117" stroke="#30363d"/>',
         f'  <path d="M8,{BAR+8} L{W-8},{BAR+8}" stroke="#30363d"/>',
         '  <circle cx="30" cy="25" r="6" fill="#ff5f56"/><circle cx="50" cy="25" r="6" fill="#ffbd2e"/>'
         '<circle cx="70" cy="25" r="6" fill="#27c93f"/>',
         f'  <text x="{W/2}" y="30" text-anchor="middle" fill="#8892a0" font-size="13">{html.escape(TITLE)}</text>']
    y = TOP
    for kind, text, plen in rows:
        common = f'x="{PAD_X}" y="{y}" xml:space="preserve" style="white-space:pre"'
        if kind == "prompt":
            o.append(f'  <text {common}><tspan fill="#88ff88">{html.escape(text[:plen])}</tspan>'
                     f'<tspan fill="#e0e6f0">{html.escape(text[plen:])}</tspan></text>')
        else:
            fill = {"cmd": "#e0e6f0", "note": "#ffaa55", "out": "#a8b3c2"}[kind]
            o.append(f'  <text {common} fill="{fill}">{html.escape(text)}</text>')
        y += LH
    foot = f"{log} 第 {first}–{last} 行 · 图中每一行都逐字取自日志"
    o.append(f'  <text x="{W/2}" y="{H-22}" text-anchor="middle" fill="#5c6675" font-size="11">{html.escape(foot)}</text>')
    o.append("</svg>")
    PICS.mkdir(exist_ok=True)
    target = PICS / f"03-shot-{name}.svg"
    assert target.parent == PICS and target.name.startswith("03-shot-") and target.suffix == ".svg"
    target.write_text("\n".join(o) + "\n", encoding="utf-8")
    print(f"{target.name}: 日志 {log} 第 {first}–{last} 行, {len(rows)} 行, {W}x{H}")


def read_specs(paths):
    specs, errors, seen = [], [], set()
    for spec_path in paths:
        sp = Path(spec_path)
        for ln, line in enumerate(sp.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip() or line.startswith("#"):
                continue
            where = f"{sp.name}:{ln}"
            cols = line.split("\t")
            if len(cols) not in (4, 5):
                errors.append(f"{where}: 需要 4 列(可选第 5 列 out=...),实际 {len(cols)} 列")
                continue
            name, log, a, b = cols[:4]
            if not NAME_RE.match(name):
                errors.append(f"{where}: 图名只能是小写字母、数字和连字符: {name!r}")
                continue
            if name in seen:
                errors.append(f"{where}: 图名重复: {name}")
                continue
            seen.add(name)
            if "/" in log or "\\" in log or log in ("", ".", ".."):
                errors.append(f"{where}: 日志文件名不能带路径: {log!r}")
                continue
            lp = LOGS / log
            if not lp.is_file():
                errors.append(f"{where}: 找不到日志 {lp}")
                continue
            try:
                first, last = int(a), int(b)
            except ValueError:
                errors.append(f"{where}: 起止行必须是整数")
                continue
            if first < 1 or last < first:
                errors.append(f"{where}: 行号范围不合法 {first}-{last}")
                continue
            if last - first + 1 > MAX_LINES:
                errors.append(f"{where}: {name} 取 {last-first+1} 行,超过上限 {MAX_LINES}")
                continue
            force_out = set()
            if len(cols) == 5:
                m = OUT_RE.match(cols[4])
                if not m:
                    errors.append(f"{where}: 第 5 列格式应为 out=137,165")
                    continue
                force_out = {int(x) for x in m.group(1).split(",")}
            all_lines = lp.open(encoding="utf-8", newline="\n").read().split("\n")  # 只按换行符数行,和 sed -n 的行号一致
            if last > len(all_lines):
                errors.append(f"{where}: {log} 只有 {len(all_lines)} 行,取不到第 {last} 行")
                continue
            chosen = [(i, all_lines[i - 1]) for i in range(first, last + 1)]
            if not (chosen[0][1].startswith("$ ") or chosen[0][1].startswith("# ")):
                print(f"警告 {where}: {name} 的起始行不是 `$ ` 或 `# ` 开头", file=sys.stderr)
            specs.append((name, log, first, last, chosen, force_out))
    return specs, errors


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    specs, errors = read_specs(argv)
    if errors:
        for e in errors:
            print("拒绝:", e, file=sys.stderr)
        print("有规格不合格,一张图都没有写。", file=sys.stderr)
        return 1
    for name, log, first, last, chosen, force_out in specs:
        draw(name, log, first, last, chosen, force_out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
