"""渲染后目检发现的排版问题，统一在列模型 vmd 上修（不改渲染器）：
1. timeline / statemap 场景改成 ascii 表：渲染器的 timeline 按像素逐字换行，会把英文词从中间拆开；statemap 的框和字错位。
2. code_explain 里的 tab 换成空格（渲染器按 8 列展开 tab，超过约 80 列的行被直接裁掉）。
用法: fix_layout.py <列模型 vmd>   （原地改；可重复运行）"""
import re, sys, unicodedata
from pathlib import Path

def W(s): return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s)
def pad(s, n): return s + " " * (n - W(s))
PUNCT = "，。；：、！？）」』》,.;:!?)]"
def tokens(s):
    out = []
    for m in re.finditer(r'[\x21-\x7e]+|\s+|.', s):
        tk = m.group(0)
        if tk.isspace(): tk = " "
        if out and tk in PUNCT: out[-1] += tk       # 标点跟前一个词，不放行首
        else: out.append(tk)
    return out
def _wrap_once(s, width):
    lines, cur = [], ""
    for tk in tokens(s):
        if W(cur + tk) > width and cur.strip():
            lines.append(cur.rstrip()); cur = "" if tk == " " else tk
        else: cur += tk
    if cur.strip(): lines.append(cur.rstrip())
    return lines or [""]
def wrap(s, width):
    best = _wrap_once(s, width)
    for w in range(width - 2, max(width - 16, 20), -2):
        if len(best) == 1 or W(best[-1]) >= 8: break
        cand = _wrap_once(s, w)
        if len(cand) > len(best): break
        best = cand
    return best

def to_table(lines, total=68):
    rows = []
    for k, ln in enumerate(lines, 1):
        ln = ln.strip()
        m = re.match(r'^T=(.*?)\s*(?:\[(.*?)\])\s*(.*)$', ln) or re.match(r'^T=(\S+)()\s+(.*)$', ln)
        if m: rows.append((m.group(1).strip(), (m.group(2) or "").strip(), m.group(3).strip())); continue
        m = re.match(r'^(\d+)\s+(.*)$', ln)
        if m: rows.append((m.group(1), "", m.group(2).strip())); continue
        rows.append((str(k), "", ln))
    has_label = any(r[1] for r in rows)
    w1 = max(W(r[0]) for r in rows); w2 = max(W(r[1]) for r in rows) if has_label else 0
    ncol = 3 if has_label else 2
    w3 = total - w1 - w2 - (3 * ncol + 1)
    body = [(r[0], r[1], wrap(r[2], w3)) for r in rows]
    w3 = max(W(x) for _, _, ls in body for x in ls)
    nlines = sum(len(ls) for _, _, ls in body)
    sep = nlines + len(body) + 1 <= 22
    ws = [w1, w2, w3] if has_label else [w1, w3]
    def rule(a, b, c): return a + b.join("─" * (w + 2) for w in ws) + c
    out = [rule("┌", "┬", "┐")]
    for bi, (a, b, ls) in enumerate(body):
        for li, x in enumerate(ls):
            cells = [pad(a if li == 0 else "", w1)] + ([pad(b if li == 0 else "", w2)] if has_label else []) + [pad(x, w3)]
            out.append("│ " + " │ ".join(cells) + " │")
        if sep and bi < len(body) - 1: out.append(rule("├", "┼", "┤"))
    out.append(rule("└", "┴", "┘"))
    assert len(out) <= 22 and max(W(x) for x in out) <= 70, (len(out), max(W(x) for x in out))
    side = [r[1] for r in rows if r[1]][:5] or [f"共 {len(rows)} 步", "从上往下是先后顺序"]
    return out, side

p = Path(sys.argv[1]); t = p.read_text()
parts = re.split(r'(\n---\n)', t); nt = nc = 0
for i, s in enumerate(parts):
    m = re.search(r'\[visual:\s*(timeline|statemap)\b([^\n]*)\]\n', s)
    if m:
        head, rest = s[:m.start()], s[m.end():]
        vis, narr = rest.split('[narration]', 1)
        vis_lines = [x for x in vis.split('[sidebar]')[0].split("\n") if x.strip()]
        table, side = to_table(vis_lines)
        parts[i] = (head + f"[visual: ascii{m.group(2)}]\n" + "\n".join(table) + "\n\n[sidebar]\n" + "\n".join(side) + "\n\n[narration]" + narr)
        nt += 1; continue
    m = re.search(r'\[visual:\s*code_explain\b[^\n]*\]\n', s)
    if m and "\t" in s:
        head, rest = s[:m.end()], s[m.end():]
        k = min(x for x in (rest.find("\n===HIGHLIGHT==="), rest.find("\n[narration]")) if x >= 0)
        code, tail = rest[:k], rest[k:]
        for tabw in (4, 2):
            new = "\n".join(re.sub(r'^\t+', lambda mm: " " * (tabw * len(mm.group(0))), ln).replace("\t", " " * tabw) for ln in code.split("\n"))
            if max(W(x) for x in new.split("\n")) <= 78: break
        parts[i] = head + new + tail; nc += 1
p.write_text("".join(parts)); print(p.name, "timeline/statemap -> ascii:", nt, "; code scenes re-indented:", nc)
