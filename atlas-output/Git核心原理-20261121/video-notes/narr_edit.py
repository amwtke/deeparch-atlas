"""只改口播（[narration] 之后到场景结束）里的文字，画面不动。
用法: narr_edit.py <vmd> <json: [[old,new],...]>   每个 old 必须至少命中一次，否则报错。"""
import re, sys, json
from pathlib import Path
p = Path(sys.argv[1]); pairs = json.loads(Path(sys.argv[2]).read_text())
parts = re.split(r'(\n---\n)', p.read_text()); hit = {a: 0 for a, _ in pairs}
for i, s in enumerate(parts):
    if '[narration]' not in s: continue
    head, narr = s.split('[narration]', 1)
    for a, b in pairs:
        c = narr.count(a)
        if c: narr = narr.replace(a, b); hit[a] += c
    parts[i] = head + '[narration]' + narr
p.write_text(''.join(parts))
print(p.name, {k[:14]: v for k, v in hit.items() if v})
