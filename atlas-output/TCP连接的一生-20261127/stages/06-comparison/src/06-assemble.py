#!/usr/bin/env python3
"""把 src/parts/ 里的各节按固定次序拼成 06-comparison.md，并做几项机械检查。

用法（在 src/ 下）：python3 05-assemble.py
还没写的节会跳过，并在输出里列出来。
"""
import re
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent
PARTS = SRC / "parts"
OUT = SRC.parent / "06-comparison.md"

ORDER = [
    "a0-head.md",        # 标题、怎么读、约束清单速查
    "a1-three.md",       # §0 三件事
    "a2-overview.md",    # §1 概览图
    "a3-method.md",      # §2 做法
    "a4-why.md",         # §3 三个对象各是为什么做的
    "b1-lwip.md",        # §4 lwIP
    "b2-quic.md",        # §5 QUIC：规范加 quiche（含两个实验）
    "b3-kquic.md",       # §6 Linux 内核里的 QUIC
    "z1-matrix.md",      # §7 四份实现放在一起
    "z3-constraints.md", # §8 约束回扣
    "z4-soul.md",        # §9 回到开头的问题
    "z5-todo.md",        # 没有查清的和没有测到的
    "z6-appendix.md",    # 资料和实验备查
    "z9-changelog.md",   # 修订记录
]


def main() -> int:
    chunks, missing = [], []
    for name in ORDER:
        p = PARTS / name
        if not p.exists():
            missing.append(name)
            continue
        chunks.append(p.read_text(encoding="utf-8").strip("\n"))
    text = "\n\n".join(chunks) + "\n"
    OUT.write_text(text, encoding="utf-8")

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
            if not (OUT.parent / m.group(1)).exists():
                problems.append(f"{i}: 图不存在 {m.group(1)}")
    # 节号是否连续
    nums = [int(m.group(1)) for m in re.finditer(r"^## §(\d+)", text, re.M)]
    print(f"写出 {OUT.name}：{len(lines)} 行，{len(chunks)} 个部分，二级标题的节号 {nums}")
    if missing:
        print("还没有的部分：" + "、".join(missing))
    if problems:
        print("检查发现的问题：")
        for p in problems:
            print("  " + p)
        return 1
    print("机械检查：没有发现问题")
    return 0


if __name__ == "__main__":
    sys.exit(main())
