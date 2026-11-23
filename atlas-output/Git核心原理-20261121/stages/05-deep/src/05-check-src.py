#!/usr/bin/env python3
"""逐行核对文章里引用的源码段。

用法:python3 05-check-src.py <文章.md> <目录> [<目录> ...]

规则:
  - 只检查第一行是出处标记的代码块:
        /* 路径:起始行-结束行 */        (Git 源码,路径相对源码树根)
        # 文件名:起始行-结束行           (本篇的手写小程序)
  - 在给出的目录里依次找这个路径,取出第 起始行 到 结束行。
  - 代码块里出处标记之后的每一行,去掉行首行尾空白、把连续空白合成一个空格之后,
    必须和源文件里的行相同,并且顺序一致、中间不能跳行。
    要跳行必须单独写一行 `...`,之后的行在这个范围里往后找。空行不参加比较。
  - 没有出处标记的代码块(命令、提交文本等)只计数,不检查。
退出码:有代码块对不上时为 1。
"""
import re
import sys
from pathlib import Path

MARK = re.compile(r"^\s*(?:/\*|#)\s*([A-Za-z0-9_./+-]+):(\d+)-(\d+)\s*(?:\*/)?\s*$")


def norm(s):
    return re.sub(r"\s+", " ", s.strip())


def main():
    md = Path(sys.argv[1])
    roots = [Path(d) for d in sys.argv[2:]]
    lines = md.read_text(encoding="utf-8").split("\n")
    ok = bad = unmarked = 0
    used = set()
    i = 0
    while i < len(lines):
        if not lines[i].startswith("```"):
            i += 1
            continue
        j = i + 1
        while j < len(lines) and not lines[j].startswith("```"):
            j += 1
        block = lines[i + 1:j]
        m = MARK.match(block[0]) if block else None
        if not m:
            unmarked += 1
            i = j + 1
            continue
        path, a, b = m.group(1), int(m.group(2)), int(m.group(3))
        src = next((r / path for r in roots if (r / path).is_file()), None)
        if src is None:
            bad += 1
            print(f"失败 第 {i+2} 行: 找不到源文件 {path}")
            i = j + 1
            continue
        src_lines = src.read_text(encoding="utf-8", errors="replace").split("\n")
        want = [(n, norm(src_lines[n - 1])) for n in range(a, min(b, len(src_lines)) + 1)]
        want = [(n, t) for n, t in want if t]
        pos, good, skip = 0, True, False
        for k, raw in enumerate(block[1:], start=i + 3):
            t = norm(raw)
            if not t:
                continue
            if t == "...":
                skip = True
                continue
            if skip:
                found = next((q for q in range(pos, len(want)) if want[q][1] == t), None)
                if found is None:
                    good = False
                    print(f"失败 第 {k} 行: {path}:{a}-{b} 里(省略号之后)找不到这一行: {t[:80]}")
                    break
                pos, skip = found + 1, False
            else:
                if pos >= len(want) or want[pos][1] != t:
                    exp = want[pos][1][:80] if pos < len(want) else "(范围已结束)"
                    good = False
                    print(f"失败 第 {k} 行: {path}:{a}-{b} 对不上。文章: {t[:80]} | 源码第 {want[pos][0] if pos < len(want) else b} 行: {exp}")
                    break
                pos += 1
        if good:
            ok += 1
            used.add(path)
            print(f"通过 第 {i+2} 行 -> {path}:{a}-{b}")
        else:
            bad += 1
        i = j + 1
    print(f"合计: 通过 {ok} 段, 失败 {bad} 段, 没有出处标记的代码块 {unmarked} 个; 用到的源文件 {len(used)} 个")
    print("用到的源文件: " + " ".join(sorted(used)))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
