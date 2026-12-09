#!/usr/bin/env python3
"""把七篇文稿和两份附篇合成一份综合 Markdown。

用法：python3 build_atlas.py
输入：../stages/0X-*/0X-*.md，同目录的 frame.md（导读、过渡段、结尾）
输出：../TCP连接的一生-atlas.md
网页版用套件公用的 scripts/md2html.py 另外生成。
"""
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RUN = os.path.abspath(os.path.join(HERE, '..'))
FRAME = os.path.join(HERE, 'frame.md')
OUT_MD = os.path.join(RUN, 'TCP连接的一生-atlas.md')

# (目录, 文件名, 约束速查取自这一篇?)
ARTICLES = [
    ('01-what', '01-what.md'),
    ('02-why', '02-why.md'),
    ('03-how', '03-how.md'),
    ('04-origin', '04-origin.md'),
    ('05-deep', '05-deep.md'),
    ('06-comparison', '06-comparison.md'),
    ('07-synthesis', '07-synthesis.md'),
]
APPENDICES = [
    ('02-why', '02-windows.md'),
    ('07-synthesis', '07-two-systems.md'),
]
CONSTRAINTS_FROM = ('03-how', '03-how.md')
# 篇与篇之间互相指的链接，合成以后改成相对这份综合文档的路径
DOC_LINKS = {
    '02-windows.html': 'stages/02-why/02-windows.html',
    '07-two-systems.html': 'stages/07-synthesis/07-two-systems.html',
}

FENCE_OPEN = re.compile(r'^\s*(`{3,}|~{3,})')
IMG_RE = re.compile(r'!\[([^\]]*)\]\(([^)\s]+)\)')


def fence_flags(lines):
    """这一行在代码块里（或者是代码块的边界）时为 True。"""
    flags, fence = [], None
    for ln in lines:
        if fence is None:
            m = FENCE_OPEN.match(ln)
            if m:
                fence = m.group(1)
            flags.append(bool(m))
        else:
            flags.append(True)
            s = ln.strip()
            if s and set(s) == {fence[0]} and len(s) >= len(fence):
                fence = None
    return flags


def find_heading(lines, flags, prefix, start=0):
    for i in range(start, len(lines)):
        if not flags[i] and lines[i].startswith(prefix):
            return i
    return None


def next_h2(lines, flags, start):
    for i in range(start, len(lines)):
        if not flags[i] and lines[i].startswith('## '):
            return i
    return len(lines)


def read_frame():
    blocks, cur = {}, None
    for ln in open(FRAME, encoding='utf-8').read().split('\n'):
        m = re.match(r'^<!--([A-Z0-9-]+)-->\s*$', ln)
        if m:
            cur = m.group(1)
            blocks[cur] = []
        elif cur is not None:
            blocks[cur].append(ln)
    return {k: '\n'.join(v).strip('\n') for k, v in blocks.items()}


def path_exists(stage, p):
    toks = p.split()
    p = toks[0] if toks else p
    p = re.sub(r'[:：]\d[\d,:\-–]*$', '', p)
    p = p.rstrip('，。、）);；,.')
    full = os.path.join(RUN, 'stages', stage, p)
    return os.path.exists(full) or bool(glob.glob(full))


SKIPPED = []


def process(stage, name):
    """去掉约束速查和修订记录，把 pics/、src/ 的相对路径改成相对综合文档的路径。"""
    lines = open(os.path.join(RUN, 'stages', stage, name), encoding='utf-8').read().split('\n')
    flags = fence_flags(lines)
    constraints = None
    i = find_heading(lines, flags, '## 约束清单速查')
    if i is not None:
        j = next_h2(lines, flags, i + 1)
        constraints = lines[i:j]
        lines = lines[:i] + lines[j:]
        flags = fence_flags(lines)
    i = find_heading(lines, flags, '## 修订记录')
    if i is not None:
        lines, flags = lines[:i], flags[:i]
    while lines and not lines[-1].strip():
        lines.pop()
        flags.pop()
    out = []
    for ln, inf in zip(lines, flags):
        if not inf:
            ln = re.sub(r'\]\((pics|src)/', lambda m: '](stages/%s/%s/' % (stage, m.group(1)), ln)
            for old, new in DOC_LINKS.items():
                ln = ln.replace('](%s)' % old, '](%s)' % new)

            def code_sub(m, stage=stage):
                span = m.group(1)
                if path_exists(stage, span):
                    return '`stages/%s/%s`' % (stage, span)
                SKIPPED.append((stage, span))
                return m.group(0)
            ln = re.sub(r'`((?:pics|src)/[^`]*)`', code_sub, ln)
        out.append(ln)
    return '\n'.join(out), constraints


def count_images(text):
    lines = text.split('\n')
    flags = fence_flags(lines)
    return sum(len(IMG_RE.findall(ln)) for ln, inf in zip(lines, flags) if not inf)


def main():
    fr = read_frame()
    bodies, cons = [], None
    for stage, name in ARTICLES + APPENDICES:
        body, c = process(stage, name)
        bodies.append(body)
        if (stage, name) == CONSTRAINTS_FROM:
            cons = c
    assert cons, '没有找到约束清单速查'
    # 只留八条本身：从第一个 "#### C" 开始
    k = next(i for i, ln in enumerate(cons) if ln.startswith('#### C'))
    constraint_md = fr['CONSTRAINT-INTRO'] + '\n\n' + '\n'.join(cons[k:]).strip('\n')

    parts = [fr['TOP'], constraint_md]
    n = len(ARTICLES)
    for i in range(n):
        if i >= 1:
            parts.append('---\n\n' + fr['T%d%d' % (i, i + 1)] + '\n\n---')
        parts.append(bodies[i])
    parts.append('---\n\n' + fr['TA'] + '\n\n---')
    parts.extend(bodies[n:])
    parts.append('---\n\n' + fr['END'])

    merged = '\n\n'.join(parts) + '\n'
    nfig = count_images(merged)
    nlines = merged.count('\n')
    merged = merged.replace('{{N_LINES}}', str(nlines)).replace('{{N_FIGS}}', str(nfig))
    with open(OUT_MD, 'w', encoding='utf-8') as f:
        f.write(merged)

    # 自检
    problems = []
    lines = merged.split('\n')
    flags = fence_flags(lines)
    for i, (ln, inf) in enumerate(zip(lines, flags), 1):
        if inf:
            continue
        for m in IMG_RE.finditer(ln):
            if not os.path.exists(os.path.join(RUN, m.group(2))):
                problems.append('%d: 图不存在 %s' % (i, m.group(2)))
        if re.search(r'/Users/|/private/tmp|/home/[a-z]+/', ln):
            problems.append('%d: 有本机路径' % i)
    h1 = sum(1 for ln, inf in zip(lines, flags) if not inf and ln.startswith('# '))
    print('写出 %s：%d 行，%d 张图，%d 个一级标题' % (os.path.basename(OUT_MD), nlines, nfig, h1))
    if SKIPPED:
        print('没有改写的行内路径（目标不存在，多半是泛指或带通配的写法）：%d 处' % len(SKIPPED))
        for st, sp in SKIPPED[:40]:
            print('   %s  %s' % (st, sp))
    if problems:
        print('要看一眼：')
        for p in problems[:40]:
            print('   ' + p)
        return 1
    print('自检：没有发现问题')
    return 0


if __name__ == '__main__':
    sys.exit(main())
