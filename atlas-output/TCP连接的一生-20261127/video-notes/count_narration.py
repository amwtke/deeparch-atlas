"""数每一集的口播字数（[narration] 加 [example]，去掉空白）。
用法: count_narration.py <vmd> [<vmd> ...]"""
import re, sys, unicodedata
from pathlib import Path
RATE = 73235 / 223.4          # 上一部实测：73235 字口播渲染出 223.4 分钟
def W(s): return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s)
tot = [0, 0, 0, 0]; used = set(); rows = []
for a in sys.argv[1:]:
    t = Path(a).read_text()
    scenes = [s for s in re.split(r'\n---\n', t) if '[visual:' in s]
    chars = cjk = longp = wide = 0
    for s in scenes:
        n = s.split('[narration]', 1)[1] if '[narration]' in s else ''
        ex = re.search(r'\[example\](.*?)(?=\n\[narration\]|\Z)', s, re.S)
        txt = n + (ex.group(1) if ex else '')
        chars += len(re.sub(r'\s', '', txt)); cjk += len(re.findall(r'[一-鿿]', txt))
        longp += sum(1 for p in re.split(r'\n\s*\n', n) if len(re.sub(r'\s', '', p)) > 150)
        if re.match(r'\s*(## [^\n]*\n+)?\[visual:\s*ascii', s.lstrip('\n')) or '[visual: ascii' in s:
            vis = s.split('[visual:', 1)[1].split('\n', 1)[1]
            vis = re.split(r'\n\[(?:sidebar|narration|example)\]', vis)[0]
            if '[visual: ascii' in s: wide += sum(1 for l in vis.split('\n') if W(l) > 70)
        used.update(re.findall(r'image="pics/([\w\-.]+)\.png"', s))
    rows.append((Path(a).stem.replace('tcp-', ''), len(scenes), chars, cjk, chars / RATE, longp, wide))
    tot[0] += len(scenes); tot[1] += chars; tot[2] += cjk
print(f"{'集':18s} {'场景':>4s} {'口播字数':>8s} {'其中汉字':>8s} {'估时(分)':>8s} {'超150字的段':>6s} {'超70列的行':>6s}")
for r in rows: print(f"{r[0]:18s} {r[1]:6d} {r[2]:10d} {r[3]:10d} {r[4]:10.1f} {r[5]:8d} {r[6]:8d}")
print(f"{'合计':16s} {tot[0]:6d} {tot[1]:10d} {tot[2]:10d} {tot[1]/RATE:10.1f}  = {tot[1]/RATE/60:.1f} 小时")
Path('/dev/null')
import os
if os.environ.get('LIST_USED'): print('\n'.join(sorted(used)))
