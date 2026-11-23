"""B 站多 P 上传：8 个 mp4 作为 1 个稿件的 8 个分 P。先写文件再跑，输出直接重定向到日志。
用法: venv/bin/python upload_run.py <D> "<稿件标题>"  > logs/upload.log 2>&1
"""
import sys, os, json, hashlib, datetime
from pathlib import Path
sys.path.insert(0, os.path.join(os.environ.get("DEEPARCH_VIDEO", str(Path.home() / "workshop/deeparch-video")), "scripts"))
import bili_upload

D = Path(sys.argv[1]); title = sys.argv[2]
B = "git"
# 主控稍后填写
PARTS = [
    ("ep0-toc", "P0 目录：三个问题和七集路线"),
    ("ep1-what", "P1 What：三个文件的仓库，每条命令在磁盘上留下什么"),
    ("ep2-why", "P2 Why：更早的做法在哪里做不下去，九条硬条件怎么来的"),
    ("ep3-how", "P3 How：对象库、index、引用，每条命令读什么写什么"),
    ("ep4-origin", "P4 Origin：2005 年 4 月到 12 月，这些做法是怎么定下来的"),
    ("ep5-deep", "P5 Deep：Git 2.53.0 源码里的三个例子"),
    ("ep6-comparison", "P6 Comparison：同样的操作在 Subversion 上做一遍"),
    ("ep7-synthesis", "P7 Synthesis：十八条结论，再看 Btrfs 的快照"),
]
(D / "parts").mkdir(exist_ok=True)
parts = []
for ep, name in PARTS:
    assert "/" not in name
    src = D / f"{B}-{ep}.mp4"; dst = D / "parts" / f"{name}.mp4"
    v = json.loads((D / "video-notes" / "logs" / f"{B}-{ep}.verification.json").read_text())
    assert v["status"] == "PASS", (ep, v["status"])
    if dst.exists():
        dst.unlink()
    os.link(src, dst)
    parts.append(dst)
assert len(parts) == 8
# 主控稍后填写
tags = ["Git", "版本管理", "分支", "index", "暂存区", "对象库", "merge", "rebase", "Subversion", "Btrfs", "源码分析", "系统设计"]
assert len(tags) <= 12 and all(len(t) <= 20 for t in tags)
desc = (D / f"{B}-ep0-toc.desc.txt").read_text()
assert len(desc) <= 2000
assert "atlas" not in (title + desc + ",".join(tags) + "".join(n for _, n in PARTS)).lower()
cover = D / "cover-atlas.png"; assert cover.exists()
req = {"platform": "bilibili", "title": title, "tags": tags, "cover": cover.name, "desc_file": f"{B}-ep0-toc.desc.txt",
       "parts": [{"file": p.name, "bytes": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in parts],
       "multipart": True, "season": None, "charging": False, "scheduled": False,
       "authorized_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds")}
(D / "upload-request.json").write_text(json.dumps(req, ensure_ascii=False, indent=2))
for p in parts:
    print(" ", p.name, flush=True)
r = bili_upload.upload_multipart([str(p) for p in parts], str(Path.home() / ".biliup/cookies.json"),
                                 title=title, desc=desc, tags=tags, cover_path=str(cover))
print("RESULT", r, flush=True)
