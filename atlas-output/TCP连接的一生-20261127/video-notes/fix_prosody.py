"""旁白里句号太少的场景，渲染流程会在空格处自己补句号（为了给字幕找时间锚点），
结果补在「fd。和 sock」「write。在发送队列」这类位置，配音停顿和字幕断句都错。
流程的判断是：句号/问号/叹号的个数 >= 字数 // 60 就不动。这里把这些场景旁白里的分号改成句号，
让它达到这个数；字数不变。用法: fix_prosody.py <视频仓库 scripts 目录> [--dry] <ascii-src 里的 vmd...>"""
import re, sys
from pathlib import Path
scripts = sys.argv[1]; sys.path.insert(0, scripts)
import narration_pipeline as npl
from vmd_parser import parse_video_script
dry = "--dry" in sys.argv; files = [a for a in sys.argv[2:] if a != "--dry"]
chain = npl.build_default_chain(npl._load_pronunciations())
pros = [p for p in chain if isinstance(p, npl.ProsodyPunctuationProcessor)][0]; pre = [p for p in chain if p is not pros]
def touched(t):
    for p in pre:
        if p.applies_to("zh"): t = p.process(t, "zh")
    return pros.process(t, "zh") != t
def narr(block):
    m = re.search(r'\[narration\]\s*\n(.*?)(?=\[visual:|\[sidebar\]|\[example\]|\Z)', block, re.S)
    return m
total = left = 0
for f in files:
    p = Path(f); parts = re.split(r'(\n---\n)', p.read_text()); n = 0; hit = []; bad = []
    for k in range(0, len(parts), 2):
        b = parts[k]
        if '[visual:' not in b: continue
        n += 1; m = narr(b)
        if not m: continue
        t = re.sub(r'\n+', ' ', m.group(1).strip()).strip()
        if not touched(t): continue
        new = m.group(1).replace('；', '。')
        t2 = re.sub(r'\n+', ' ', new.strip()).strip()
        if touched(t2):
            # 分号不够：再把「，另外」「，所以」前的逗号之类留给人工
            bad.append(n)
        hit.append(n); parts[k] = b[:m.start(1)] + new + b[m.end(1):]
    assert n == len(parse_video_script(p.read_text())), (f, n)
    if hit: print(p.name, "改", len(hit), "场景:", hit, "| 改后仍会被补句号:", bad)
    total += len(hit); left += len(bad)
    if hit and not dry: p.write_text(''.join(parts))
print("共", total, "场景;仍需人工", left)
