#!/usr/bin/env python3
"""把正文和调研笔记引用到的源码、规范文件，从取好的源码目录里原样复制到 src/sources/。

用法（在 src/ 下）：python3 07-collect-sources.py <源码目录> [文件...]
<源码目录> 下面是 lwip/、quiche/、kquic/、rfc/、linux/ 五个目录。
不给文件时，扫 parts/、parts-x/ 和 notes/ 下所有 .md。各仓库的许可证文件一并复制。
"""
import re
import shutil
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent
DST = SRC / "sources"
PAT = re.compile(r"(?<![\w-])((?:lwip|quiche|kquic|rfc|linux)/[\w./+-]+\.(?:c|h|rs|txt|md|rst)):\d+")
LICENSES = ["lwip/COPYING", "quiche/COPYING", "kquic/COPYING", "kquic/LICENSE", "linux/COPYING"]


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    tree = Path(sys.argv[1])
    files = [Path(a) for a in sys.argv[2:]] or sorted((SRC / "parts").glob("*.md")) + sorted((SRC / "parts-x").glob("*.md")) + sorted((SRC / "notes").glob("*.md"))
    wanted = set()
    for f in files:
        if f.exists():
            wanted.update(PAT.findall(f.read_text(encoding="utf-8")))
    wanted.update(x for x in LICENSES if (tree / x).is_file())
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
    print(f"引用到的文件 {len(wanted)} 个，这次复制 {copied} 个，src/sources/ 现在共 {total // 1024} KB")
    if missing:
        print("源码目录里找不到的：" + "、".join(missing))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
