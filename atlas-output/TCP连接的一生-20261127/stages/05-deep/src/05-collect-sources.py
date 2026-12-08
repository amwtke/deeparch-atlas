#!/usr/bin/env python3
"""把正文引用到的源码文件，从一份完整的 linux-7.0 源码树里原样复制到 src/linux-7.0/。

用法（在 src/ 下）：python3 05-collect-sources.py <linux-7.0 源码树目录> [正文文件...]
不给正文文件时，扫 parts/ 下所有 .md 和 ../05-deep.md。
"""
import re
import shutil
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent
DST = SRC / "linux-7.0"
PAT = re.compile(r"((?:include|net|fs|kernel|drivers|Documentation)/[\w/.\-]+\.(?:c|h|rst|txt)):\d+")


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    tree = Path(sys.argv[1])
    files = [Path(a) for a in sys.argv[2:]] or sorted((SRC / "parts").glob("*.md")) + [SRC.parent / "05-deep.md"]
    wanted = set()
    for f in files:
        if f.exists():
            wanted.update(PAT.findall(f.read_text(encoding="utf-8")))
    copied, missing = 0, []
    for rel in sorted(wanted):
        s = tree / rel
        if not s.is_file():
            missing.append(rel)
            continue
        d = DST / rel
        d.parent.mkdir(parents=True, exist_ok=True)
        if not d.exists() or d.read_bytes() != s.read_bytes():
            shutil.copyfile(s, d)
            copied += 1
    total = sum(p.stat().st_size for p in DST.rglob("*") if p.is_file())
    print(f"引用到的源码文件 {len(wanted)} 个，这次复制 {copied} 个，src/linux-7.0/ 现在共 {total // 1024} KB")
    if missing:
        print("源码树里找不到的：" + "、".join(missing))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
