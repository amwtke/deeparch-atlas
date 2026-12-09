#!/usr/bin/env python3
"""第六篇：核对正文和调研记录里的源码摘录是不是原文。

约定：每一段源码摘录是一个代码块，代码块上面三行之内有一个出处，写成
    路径:起始行-结束行        例如 lwip/src/core/tcp_in.c:659-662
脚本把代码块的每一行和源码树里那个文件的那几行逐行比对，除了行尾的空白，其余字符必须完全一样。
上面三行之内没有出处的代码块（命令输出、补丁、算例）不检查，只计数。

用法：
    python3 06-check-excerpts.py <源码树根目录> <markdown 文件> [更多文件 ...]
源码树根目录下面是 lwip/、quiche/、kquic/、rfc/、linux/ 五个目录。
"""
import re
import sys
from pathlib import Path

REF = re.compile(r'((?:lwip|quiche|kquic|rfc|linux)/[\w./+-]+\.(?:c|h|rs|txt|md|rst)):(\d+)(?:-(\d+))?')
FENCE = re.compile(r'^\s*(```|~~~)')


def blocks(lines):
    """给出 (代码块第一行的行号, 代码块内容, 代码块上面的三行非空文字)。"""
    i, n = 0, len(lines)
    while i < n:
        if FENCE.match(lines[i]):
            start = i
            j = i + 1
            while j < n and not FENCE.match(lines[j]):
                j += 1
            body = lines[start + 1:j]
            above, k = [], start - 1
            while k >= 0 and len(above) < 3:
                if lines[k].strip():
                    above.append(lines[k])
                k -= 1
            yield start + 1, body, above
            i = j + 1
        else:
            i += 1


def check(root: Path, md: Path):
    text = md.read_text(encoding='utf-8').split('\n')
    ok = bad = skipped = 0
    for lineno, body, above in blocks(text):
        ref = None
        for a in above:
            m = REF.search(a)
            if m:
                ref = m
                break
        if not ref:
            skipped += 1
            continue
        path, s = ref.group(1), int(ref.group(2))
        e = int(ref.group(3)) if ref.group(3) else s
        src = root / path
        if not src.is_file():
            print(f'失败 {md.name}:{lineno} 源码树里没有 {path}')
            bad += 1
            continue
        srclines = src.read_text(encoding='utf-8', errors='replace').split('\n')
        want = [x.rstrip() for x in srclines[s - 1:e]]
        got = [x.rstrip() for x in body]
        if got == want:
            ok += 1
            continue
        bad += 1
        if len(got) != len(want):
            print(f'失败 {md.name}:{lineno} {path}:{s}-{e} 行数不对：摘录 {len(got)} 行，源码 {len(want)} 行')
        for idx, (g, w) in enumerate(zip(got, want)):
            if g != w:
                print(f'失败 {md.name}:{lineno} {path}:{s + idx}')
                print(f'    摘录: {g!r}')
                print(f'    源码: {w!r}')
                break
    return ok, bad, skipped


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    root = Path(sys.argv[1])
    tot_ok = tot_bad = tot_skip = 0
    for f in sys.argv[2:]:
        ok, bad, skipped = check(root, Path(f))
        print(f'{Path(f).name}: 通过 {ok} 段, 失败 {bad} 段, 没有出处不检查的代码块 {skipped} 个')
        tot_ok += ok
        tot_bad += bad
        tot_skip += skipped
    print(f'合计: 通过 {tot_ok} 段, 失败 {tot_bad} 段, 不检查 {tot_skip} 个')
    return 1 if tot_bad else 0


if __name__ == '__main__':
    sys.exit(main())
