#!/usr/bin/env python3
"""逐字核对文章里的引文。

用法:python3 04-check-quotes.py <文章.md> <存档目录> [<存档目录> ...]

规则:
  - 引文 = 连续的以 `> ` 开头的行。它后面 6 行之内要有一行以「来源:」开头,并且写着 存档 `文件名`。
  - 在给出的目录里找这个文件,把文件内容和引文都做同样的处理再比:
      去掉每行行首的 `>` 和空白(邮件里引用别人的话);去掉每行行首的 `*`(源码注释);
      连续空白合成一个空格。
  - 引文里的 [...] 表示省略,前后各段必须按顺序出现在文件里。
  - 没有「来源」行的引文单独列出,不算通过也不算失败(例如文章开头引的读者原话)。
退出码:有引文找不到时为 1。
"""
import re
import sys
from pathlib import Path


def norm(text):
    lines = []
    for ln in text.split("\n"):
        ln = re.sub(r"^(\s*>)+\s?", "", ln)
        ln = re.sub(r"^\s*\*\s?", "", ln)
        lines.append(ln)
    return re.sub(r"\s+", " ", " ".join(lines)).strip()


def main():
    md = Path(sys.argv[1])
    dirs = [Path(d) for d in sys.argv[2:]]
    lines = md.read_text(encoding="utf-8").split("\n")
    i, ok, bad, nosrc = 0, 0, 0, 0
    used = set()
    while i < len(lines):
        if not lines[i].startswith(">"):
            i += 1
            continue
        j = i
        while j < len(lines) and lines[j].startswith(">"):
            j += 1
        quote = "\n".join(l[1:].strip() for l in lines[i:j])
        src = None
        for k in range(j, min(j + 7, len(lines))):
            if lines[k].startswith("来源："):
                src = lines[k]
                break
            if lines[k].startswith(">") or lines[k].startswith("#"):
                break
        if src is None:
            nosrc += 1
            print(f"无来源行  第 {i+1} 行: {quote[:60]}")
            i = j
            continue
        m = re.findall(r"存档 `([^`]+)`", src)
        if not m:
            bad += 1
            print(f"失败 第 {i+1} 行: 来源行没有写存档文件名")
            i = j
            continue
        fname = m[0]
        path = next((d / fname for d in dirs if (d / fname).is_file()), None)
        if path is None:
            bad += 1
            print(f"失败 第 {i+1} 行: 找不到存档文件 {fname}")
            i = j
            continue
        hay = norm(path.read_text(encoding="utf-8", errors="replace"))
        pos, good = 0, True
        for piece in re.split(r"\s*\[\.\.\.\]\s*", norm(quote)):
            if not piece:
                continue
            at = hay.find(piece, pos)
            if at < 0:
                good = False
                print(f"失败 第 {i+1} 行: 在 {fname} 里找不到这一段: {piece[:90]}")
                break
            pos = at + len(piece)
        if good:
            ok += 1
            used.add(fname)
            print(f"通过 第 {i+1} 行 -> {fname}")
        else:
            bad += 1
        i = j
    print(f"合计: 通过 {ok} 条, 失败 {bad} 条, 无来源行 {nosrc} 条; 用到的存档文件 {len(used)} 个")
    print("用到的存档文件: " + " ".join(sorted(used)))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
