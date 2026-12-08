#!/usr/bin/env python3
"""把 src/parts/ 里的各节合并成 ../04-origin.md。
只用于第一次合并。之后改稿直接改 04-origin.md(它是唯一的源)，不要再跑这个脚本，否则会把后来的修改盖掉。
用法：python3 04-build.py [--force]
"""
import re, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "04-origin.md"
ORDER = ["00-head", "02-method", "03-z", "04-y", "05-a", "06-b", "07-c", "08-d", "09-e", "10-f",
         "11-g", "12-h", "13-i", "14-j", "15-k", "16-l", "17-timeline", "18-oddities",
         "19-constraints", "20-soul", "21-tail"]

if OUT.exists() and "--force" not in sys.argv:
    sys.exit(f"{OUT.name} 已经存在。确认要重新合并(会盖掉后来的修改)就加 --force")

doc = "\n\n".join((HERE / "parts" / f"{n}.md").read_text(encoding="utf-8").strip() for n in ORDER) + "\n"
quotes = len(re.findall(r"^来源：", doc, re.M))
pages = sum(1 for p in (HERE / "pages").iterdir() if p.is_file())
OUT.write_text(doc, encoding="utf-8")
r = subprocess.run([sys.executable, str(HERE / "04-check-quotes.py"), str(OUT), str(HERE / "pages")],
                   capture_output=True, text=True)
m = re.search(r"用到的存档文件 (\d+) 个", r.stdout)
used = m.group(1) if m else "?"
doc = doc.replace("{{PAGES}}", str(pages)).replace("{{QUOTES}}", str(quotes)).replace("{{USED_PAGES}}", used)
left = re.findall(r"\{\{[A-Z0-9_]+\}\}", doc)
OUT.write_text(doc, encoding="utf-8")
print(f"写出 {OUT.name}: {len(doc.splitlines())} 行, 引文 {quotes} 条, 存档 {pages} 个, 引文用到 {used} 个; 没填的占位: {left}")
print([l for l in r.stdout.splitlines() if l.startswith("合计")])
