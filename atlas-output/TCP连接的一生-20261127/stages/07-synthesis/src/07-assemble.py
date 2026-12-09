#!/usr/bin/env python3
"""把 src/parts/ 里的各节拼成正文 07-synthesis.md，把 src/parts-x/ 里的各节拼成附篇 07-two-systems.md，并做几项机械检查。

用法（在 src/ 下）：python3 07-assemble.py
还没写的节会跳过，并在输出里列出来。
"""
import re
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent
PARTS = SRC / "parts"
OUT = SRC.parent / "07-synthesis.md"

ORDER = [
    "a0-head.md",        # 标题、这篇文章是什么、约束清单速查、十二个零件的名字
    "a1-three.md",       # §0 三件事
    "a2-overview.md",    # §1 概览图
    "b1-problem.md",     # §2 原理：八条硬条件（洞察 1 到 4）
    "b2-skeleton.md",    # §3 实现：一份记录、两个队列、三个入口（洞察 5 到 9）
    "b3-history.md",     # §4 来历（洞察 10 到 14）
    "b4-break.md",       # §5 改一行会怎样（洞察 15 到 17）
    "b5-others.md",      # §6 换一个实现（洞察 18 到 21）
    "c1-table.md",       # §7 设计决定的总表
    "c2-optimum.md",     # §8 为什么是这个样子：把前提改一条；这份实现的局限
    "c3-others.md",      # §9 拿同一套问法看另外两个系统（只列结果，细节在附篇）
    "c4-method.md",      # §10 这套问法：五步
    "z3-constraints.md", # §11 约束回扣
    "z4-soul.md",        # §12 回到开头的问题
    "z5-todo.md",        # 没有查清的
    "z6-appendix.md",    # 出处和备查
    "z9-changelog.md",   # 修订记录
]


ORDER_X = [
    "x0-head.md",        # 标题、这份附篇是什么、约束清单速查、用到的零件
    "x1-method.md",      # §0 先说结论；§1 五步问法
    "x2-rtp.md",         # §2 实时音视频
    "x3-writeback.md",   # §3 脏页回写
    "x4-together.md",    # §4 两个系统放在一起
    "x5-todo.md",        # 没有查清的
    "x6-appendix.md",    # 实验备查
    "x9-changelog.md",   # 修订记录
]

DOCS = [
    (OUT, PARTS, ORDER),
    (SRC.parent / "07-two-systems.md", SRC / "parts-x", ORDER_X),
]


def build(out: Path, parts: Path, order) -> int:
    chunks, missing = [], []
    for name in order:
        p = parts / name
        if not p.exists():
            missing.append(name)
            continue
        chunks.append(p.read_text(encoding="utf-8").strip("\n"))
    text = "\n\n".join(chunks) + "\n"
    out.write_text(text, encoding="utf-8")

    problems = []
    lines = text.split("\n")
    in_code = False
    for i, line in enumerate(lines, 1):
        if line.startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        if "**" in line:
            problems.append(f"{i}: 有加粗")
        for m in re.finditer(r"(?<![A-Za-z0-9_])C[1-8](?![·0-9A-Za-z_])", line):
            problems.append(f"{i}: 硬条件只写了编号 {m.group(0)}")
        if re.search(r"/Users/|/private/tmp|/home/[a-z]", line):
            problems.append(f"{i}: 有本机路径")
        for m in re.finditer(r"!\[[^\]]*\]\(([^)]+)\)", line):
            if not (out.parent / m.group(1)).exists():
                problems.append(f"{i}: 图不存在 {m.group(1)}")
    nums = [int(m.group(1)) for m in re.finditer(r"^## §(\d+)", text, re.M)]
    han = len(re.findall(r"[\u4e00-\u9fff]", text))
    print(f"写出 {out.name}：{len(lines)} 行，{han} 个汉字，{len(chunks)} 个部分，二级标题的节号 {nums}")
    if missing:
        print("还没有的部分：" + "、".join(missing))
    if problems:
        print("检查发现的问题：")
        for p in problems:
            print("  " + p)
        return 1
    print("机械检查：没有发现问题")
    return 0


def main() -> int:
    rc = 0
    for out, parts, order in DOCS:
        rc |= build(out, parts, order)
    return rc


if __name__ == "__main__":
    sys.exit(main())
