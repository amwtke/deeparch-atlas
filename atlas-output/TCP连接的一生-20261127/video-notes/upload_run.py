"""B 站多 P 上传：12 个 mp4 作为 1 个稿件的 12 个分 P。输出直接重定向到日志。
用法: <视频仓库>/venv/bin/python upload_run.py <片子目录> "<稿件标题>"  > logs/upload.log 2>&1
视频仓库的位置取环境变量 DEEPARCH_VIDEO，默认 ~/workshop/deeparch-video。
"""
import sys, os, json, hashlib, datetime
from pathlib import Path
sys.path.insert(0, os.path.join(os.environ.get("DEEPARCH_VIDEO", str(Path.home() / "workshop/deeparch-video")), "scripts"))
import bili_upload

D = Path(sys.argv[1]).resolve(); title = sys.argv[2]
B = "tcp"
PARTS = [
    ("ep0-toc", "P1 目录：开头的问题、三件事和播放顺序"),
    ("ep1-what", "P2 第 1 集 What：两个 echo 程序，一次收发留下什么"),
    ("ep2-why", "P3 第 2 集 Why：只用 UDP 传文件，坏八次补八次"),
    ("ep2x-windows", "P4 附篇一：接收窗口、拥塞窗口、发送窗口"),
    ("ep3-how", "P5 第 3 集 How：一份连接记录、两个队列、三个入口"),
    ("ep4a-origin", "P6 第 4 集 Origin（上）：前六个零件的来历"),
    ("ep4b-origin", "P7 第 4 集 Origin（下）：后六个零件的来历"),
    ("ep5a-deep", "P8 第 5 集 Deep（上）：Linux 7.0 源码走 16 步，改前五个零件"),
    ("ep5b-deep", "P9 第 5 集 Deep（下）：后七个零件，十二处改动"),
    ("ep6-comparison", "P10 第 6 集 Comparison：换成 lwIP 和 QUIC"),
    ("ep7-synthesis", "P11 第 7 集 Synthesis：八条硬条件、十二个零件、五步问法"),
    ("ep7x-two-systems", "P12 附篇二：同一套问法问音视频传输和脏页回写"),
]
(D / "parts").mkdir(exist_ok=True)
parts = []
for ep, name in PARTS:
    assert "/" not in name and len(name) <= 80
    src = D / f"{B}-{ep}.mp4"; dst = D / "parts" / f"{name}.mp4"
    vf = D / "video-notes" / "logs" / f"{B}-{ep}.verification.json"
    v = json.loads(vf.read_text())
    assert v["status"] == "PASS" and vf.stat().st_mtime >= src.stat().st_mtime, (ep, v["status"])
    if dst.exists():
        dst.unlink()
    os.link(src, dst)
    parts.append(dst)
assert len(parts) == 12
tags = ["TCP", "Linux内核", "网络协议栈", "三次握手", "重传", "拥塞控制", "滑动窗口", "socket", "QUIC", "lwIP", "源码分析", "系统设计"]
assert len(tags) <= 12 and all(len(t) <= 20 for t in tags)
desc = (D / f"{B}-ep0-toc.desc.txt").read_text()
assert len(desc) <= 2000 and len(title) <= 80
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
