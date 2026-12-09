"""ascii 表里有的单元格文字紧贴右边的竖线（中间没有空格），像素对齐脚本没有空白可调，竖线会偏。
这里把这种表按「每格左右各留一个空格」重排一遍（列模型，只动空白和横线长度，不动文字）。
用法: retable_tight.py <列模型 vmd>   （原地改；可重复运行）"""
import re, sys, unicodedata
from pathlib import Path
def W(s): return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s)
p = Path(sys.argv[1]); lines = p.read_text().split("\n"); out = []; i = 0; fixed = 0
while i < len(lines):
    if lines[i].startswith("┌"):
        j = i
        while j < len(lines) and lines[j] and lines[j][0] in "┌│├└": j += 1
        blk = lines[i:j]
        rows = [l for l in blk if l.startswith("│")]
        tight = any(re.search(r'[^\s│]│', l) for l in rows)
        ncol = {l.count("│") for l in rows}
        if tight and len(ncol) == 1:
            cells = [[c.strip() for c in l.strip("│").split("│")] for l in rows]
            ws = [max(W(r[k]) for r in cells) for k in range(len(cells[0]))]
            def rule(a, b, c): return a + b.join("─" * (w + 2) for w in ws) + c
            it = iter(cells); new = []
            for l in blk:
                if l.startswith("┌"): new.append(rule("┌", "┬", "┐"))
                elif l.startswith("├"): new.append(rule("├", "┼", "┤"))
                elif l.startswith("└"): new.append(rule("└", "┴", "┘"))
                else:
                    r = next(it); new.append("│ " + " │ ".join(c + " " * (w - W(c)) for c, w in zip(r, ws)) + " │")
            assert max(W(x) for x in new) <= 70, (max(W(x) for x in new), new[1])
            blk = new; fixed += 1
        out += blk; i = j
    else:
        out.append(lines[i]); i += 1
p.write_text("\n".join(out)); print(p.name, "tables re-laid:", fixed)
