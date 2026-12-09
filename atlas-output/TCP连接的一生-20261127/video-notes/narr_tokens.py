"""列出口播（[narration] 和 [example]）里的英文词、带字母的记号，以及指定汉字词的出现次数和例句。
用法: narr_tokens.py <out.tsv> <vmd> [<vmd> ...]"""
import re, sys
from pathlib import Path
out = Path(sys.argv[1]); tok = {}
for a in sys.argv[2:]:
    ep = Path(a).stem.replace('tcp-', '').split('-')[0]
    for i, s in enumerate([x for x in re.split(r'\n---\n', Path(a).read_text()) if '[visual:' in x], 1):
        n = s.split('[narration]', 1)[1] if '[narration]' in s else ''
        ex = re.search(r'\[example\](.*?)(?=\n\[narration\]|\Z)', s, re.S)
        txt = n + ('\n' + ex.group(1) if ex else '')
        for sent in re.split(r'(?<=[。！？；\n])', txt):
            sent = sent.strip()
            for m in re.finditer(r'[A-Za-z][A-Za-z0-9_.+\-/]*[A-Za-z0-9]|[A-Za-z]', sent):
                w = m.group(0)
                d = tok.setdefault(w, [0, set(), sent[:90], f'{ep} S{i}'])
                d[0] += 1; d[1].add(ep)
rows = sorted(tok.items(), key=lambda kv: (-kv[1][0], kv[0].lower()))
out.write_text('词\t次数\t出现在\t第一处\t例句\n' + '\n'.join(f'{w}\t{d[0]}\t{",".join(sorted(d[1]))}\t{d[3]}\t{d[2]}' for w, d in rows) + '\n')
print(len(rows), 'distinct;', sum(d[0] for _, d in rows), 'occurrences')
