"""ascii 表里有的格子是按字数硬折行的：数字、英文词、版本号被从中间折断，或者最后一行只剩一个字、以标点开头。
数字和后面的量词（「300 / 个包」「4 / 倍」）被折开的也算。
这里只处理有这种折行的那一行：把这一格的几行接回去，按「英文词和数字不拆、标点不放行首、末行不留孤字」重新折行；
表格总宽不到 70 列时先把这一列放宽。不改文字。列模型，原地改，可重复运行。
用法: rewrap_cells.py <列模型 vmd> [--dry] [--skip 场景:列,场景:列]"""
import re, sys, unicodedata
from pathlib import Path
def W(s): return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s)
UNIT = "个包秒毫微倍格年月日次条字位行页块段层号集处种项份台核兆千万亿度分天周篇组遍轮步张批件名只类级代版期帧跳比字节"
A = r'[A-Za-z0-9]'; CLOSE = "，。、；：）》」！？,.;:)%"; OPEN = "（《「("
def tokens(t):
    out = []
    for m in re.finditer(r'\s+|[\x21-\x7e]+|.', t):
        x = m.group(0)
        if x.isspace(): out.append(' ')
        elif out and out[-1] != ' ' and (x[0] in CLOSE or out[-1][-1] in OPEN): out[-1] += x
        else: out.append(x)
    k = 0                                                # 数字和后面的量词不拆：「300 个」「4 倍」「200 毫」
    while k + 2 < len(out):
        if out[k][-1].isdigit() and out[k + 1] == ' ' and out[k + 2][0] in UNIT: out[k:k + 3] = [out[k] + ' ' + out[k + 2]]
        k += 1
    return out
def wrap(t, w):
    lines, cur = [], ''
    for tk in tokens(t):
        if tk == ' ':
            if cur: cur += ' '
            continue
        if cur and W(cur.rstrip()) + (1 if cur.endswith(' ') else 0) + W(tk) > w and cur.strip():
            lines.append(cur.rstrip()); cur = ''
        cur += tk
    if cur.strip(): lines.append(cur.rstrip())
    return lines
def nice(t, w):
    base = wrap(t, w)
    if len(base) > 1 and W(base[-1]) <= 3:            # 末行孤字：收窄一点让各行匀开
        for w2 in range(w - 1, max(4, w // 2), -1):
            alt = wrap(t, w2)
            if len(alt) == len(base) and max(W(x) for x in alt) <= w and W(alt[-1]) >= 4: return alt
    return base
def join(a_raw, b_raw, w):
    a, b = a_raw.rstrip(), b_raw.strip()
    if b_raw.startswith(' '): return a + ' ' + b
    aa, bb = re.match(A, a[-1]), re.match(A, b[0])
    if (aa and W(b[0]) == 2 and b[0] not in CLOSE) or (bb and W(a[-1]) == 2 and a[-1] not in OPEN + CLOSE): return a + ' ' + b   # 汉字和英文数字之间按全片写法留空格
    if aa and bb and W(a) < w: return a + ' ' + b       # 两个词之间折的行
    return a + b                                        # 词或数字中间硬折的行，或两边都是汉字
def bad(a_raw, b_raw, w, last):
    a, b = a_raw.rstrip(), b_raw.strip()
    if not a or not b: return None
    full = W(a) >= w - 1
    if full and (re.match(A, a[-1]) or a[-1] in './-_') and re.match(A, b[0]) and not b_raw.startswith(' ') and W(a) == w: return 'mid'
    if full and last and W(b) <= 2: return 'orphan'
    if full and b[0] in CLOSE: return 'punct'
    if a[-1].isdigit() and b[0] in UNIT: return 'unit'
    return None
p = Path(sys.argv[1]); dry = '--dry' in sys.argv
SKIP = set(sys.argv[sys.argv.index('--skip') + 1].split(',')) if '--skip' in sys.argv else set()     # 形如 101:2 = 场景 101 第 2 列不动
lines = p.read_text().split("\n"); out = []; i = 0; nfix = 0; scene = 0; log = []
while i < len(lines):
    if lines[i].startswith('## '): scene = lines[i].split()[1]
    if not lines[i].startswith("┌"): out.append(lines[i]); i += 1; continue
    j = i
    while j < len(lines) and lines[j] and lines[j][0] in "┌│├└": j += 1
    blk = lines[i:j]; i = j
    ws = [len(s) - 2 for s in blk[0][1:-1].split('┬')]
    rows = [l for l in blk if l.startswith('│')]
    if any(l.count('│') != len(ws) + 1 for l in rows) or min(ws) < 1: out += blk; continue
    cell = lambda l: [(c[1:] if c.startswith(' ') else c).rstrip() for c in l[1:-1].split('│')]
    groups, g = [], []                                   # groups: 两条横线之间的行
    for l in blk[1:]:
        if l[0] in '├└': groups.append(g); g = []
        else: g.append(cell(l))
    sep_all = len(groups) >= 3 and all(len(x) >= 1 for x in groups)
    full_sep = blk.count and sum(1 for l in blk if l.startswith('├')) == len(groups) - 1 and any(len(x) > 1 for x in groups) and len(groups) >= 3
    logical = []                                         # [(group_idx, [lines])]
    for gi, g in enumerate(groups):
        if full_sep: logical.append((gi, g)); continue
        cur = None
        for r in g:
            if cur is None or r[0].strip(): cur = [r]; logical.append((gi, cur))
            else: cur.append(r)
    changed = False; ws2 = ws[:]; slack = 70 - (sum(ws) + 3 * len(ws) + 1); newlog = []
    for gi, rws in logical:
        cols = []
        for k in range(len(ws)):
            frags = [r[k] for r in rws]
            idx = [n for n, f in enumerate(frags) if f.strip()]
            kinds = [bad(frags[a], frags[b], ws[k], b == idx[-1]) for a, b in zip(idx, idx[1:]) if b == a + 1]
            if any(kinds) and f"{scene}:{k + 1}" not in SKIP:
                paras = [frags[idx[0]].rstrip()]                  # 没写满就换行的，是有意分的段，保留
                for a, n in zip(idx, idx[1:]):
                    if W(frags[a].rstrip()) <= ws[k] - 4 and not bad(frags[a], frags[n], ws[k], n == idx[-1]): paras.append(frags[n].strip())
                    else: paras[-1] = join(paras[-1], frags[n], ws[k])
                cols.append((paras, True)); changed = True
                log.append(f"  场景 {scene} 列 {k + 1} [{','.join(x for x in kinds if x)}]: {' / '.join(f.strip() for f in frags if f.strip())}  =>  {' ¶ '.join(paras)}")
            else: cols.append((frags, False))
        newlog.append((gi, cols))
    if not changed: out += blk; continue
    for gi, cols in newlog:                               # 先放宽：让接回去的文字尽量少折行
        for k, (t, isbad) in enumerate(cols):
            if not isbad: continue
            longest = max(W(x) for q in t for x in tokens(q)); wt = max(W(q) for q in t)
            need = max(longest, min(wt, ws2[k] + slack)) if wt <= ws2[k] + slack and wt - ws2[k] <= 8 else longest
            if need > ws2[k]:
                add = min(need - ws2[k], slack); ws2[k] += add; slack -= add
    newgroups = [[] for _ in groups]
    for gi, cols in newlog:
        cl = [[x for q in t for x in nice(q, ws2[k])] if isbad else [f.rstrip() for f in t] for k, (t, isbad) in enumerate(cols)]
        for k in range(len(cl)):                              # 去掉各格末尾的空行，行数由最长的一格定
            while len(cl[k]) > 1 and not cl[k][-1].strip(): cl[k].pop()
        n = max(len(x) for x in cl)
        while n > 1 and all((len(x) < n or not x[n - 1].strip()) for x in cl): n -= 1
        for r in range(n): newgroups[gi].append([x[r] if r < len(x) else '' for x in cl])
    rule = lambda a, b, c: a + b.join("─" * (w + 2) for w in ws2) + c
    new = [rule("┌", "┬", "┐")]
    for gi, g in enumerate(newgroups):
        for r in g:
            assert all(W(c) <= w for c, w in zip(r, ws2)), (scene, r, ws2)
            new.append("│ " + " │ ".join(c + " " * (w - W(c)) for c, w in zip(r, ws2)) + " │")
        new.append(rule("├", "┼", "┤") if gi < len(newgroups) - 1 else rule("└", "┴", "┘"))
    assert max(W(x) for x in new) <= 70, (scene, max(W(x) for x in new))
    if len(new) > 22: log.append(f"  !! 场景 {scene} 重排后 {len(new)} 行，超过 22 行")
    out += new; nfix += 1
print(p.name, "改了", nfix, "张表"); print("\n".join(log))
if not dry: p.write_text("\n".join(out))
