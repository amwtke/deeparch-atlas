"""渲染后抽帧：每集挑最容易出排版问题的场景（最宽/最长的表、最长的代码、行最多的文字、分屏最多的大图），
在场景快结束时截一帧。用法: check_frames.py <输出目录> [ep 名...]"""
import json, re, subprocess, sys, unicodedata
from pathlib import Path
D = Path(__file__).resolve().parent.parent
out = Path(sys.argv[1]); eps = sys.argv[2:] or [p.stem[4:] for p in sorted(D.glob("tcp-ep*.vmd"))]
W = lambda s: sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s)
for ep in eps:
    vmd = (D / f"tcp-{ep}.vmd").read_text(); js = json.loads((D / f"tcp-{ep}.scenes.json").read_text())[1:]
    scenes = [s for s in re.split(r'\n---\n', vmd) if '[visual:' in s]
    assert len(scenes) == len(js), (ep, len(scenes), len(js))
    info = []
    for i, (s, j) in enumerate(zip(scenes, js), 1):
        body = s.split('[visual:', 1)[1].split('\n', 1)[1] if '\n' in s.split('[visual:', 1)[1] else ''
        for tag in ('[narration]', '[sidebar]', '[example]'): body = body.split(tag, 1)[0]
        lines = [l for l in body.split('\n') if l.strip()]
        info.append(dict(i=i, ty=j["type"], title=j["title"], start=j["start"], end=j["end"], nl=len(lines), w=max([W(l) for l in lines] or [0]), stops=len(re.findall(r'^scroll \d+', body, flags=re.M))))
    pick = {}
    def top(ty, key, n, why):
        for x in sorted([x for x in info if x["ty"] == ty], key=lambda x: -x[key])[:n]: pick.setdefault(x["i"], (x, why))
    top("ascii", "w", 3, "表最宽"); top("ascii", "nl", 2, "表行数最多"); top("code", "nl", 2, "代码行数最多"); top("code", "w", 2, "代码行最长")
    top("text", "nl", 2, "文字行数最多"); top("text", "w", 1, "文字行最长"); top("layers", "nl", 1, "层数最多"); top("html_slide", "stops", 2, "分屏最多"); top("spotlight", "w", 1, "大字最长")
    d = out / ep; d.mkdir(parents=True, exist_ok=True); rows = []
    for i in sorted(pick):
        x, why = pick[i]; t = max(x["start"], x["end"] - 1.5)
        f = d / f"s{i:03d}-{x['ty']}.jpg"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(D / f"tcp-{ep}.mp4"), "-frames:v", "1", "-vf", "scale=1600:-1", "-q:v", "3", str(f)], check=True)
        rows.append(f"{f.name}\t场景 {i}\t{x['ty']}\t{why}\t{x['title'][:40]}")
    (d / "index.tsv").write_text("\n".join(rows) + "\n"); print(ep, len(rows))
