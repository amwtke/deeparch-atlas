#!/usr/bin/env python3
"""把 src/parts/ 里的各节按固定次序拼成 05-deep.md，并做几项机械检查。

用法（在 src/ 下）：python3 05-assemble.py
还没写的节会跳过，并在输出里列出来。
"""
import re
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent
PARTS = SRC / "parts"
OUT = SRC.parent / "05-deep.md"

ORDER = [
    "a0-head.md",        # 标题、怎么读、约束清单速查
    "a1-three.md",       # §0 三件事
    "a2-overview.md",    # §1 概览图
    "a3-method.md",      # §2 做法
    "a4-walk.md",        # §3 echo 实验顺着源码走一遍
    "a5-table.md",       # §4 十二处改动一览
    "01-objects.md",     # §5
    "02-lookup.md",      # §6
    "03-skb.md",         # §7
    "04-softirq.md",     # §8
    "05-backlog.md",     # §9
    "06-acceptq.md",     # §10
    "07-fastrexmit.md",  # §11
    "08-cwnd.md",        # §12
    "09-sndbuf.md",      # §13
    "10-probe0.md",      # §14
    "11-nagle.md",       # §15
    "12-tso.md",         # §16
    "z2-summary.md",     # 十二处改动的结果放在一起
    "z3-constraints.md", # 约束回扣
    "z4-soul.md",        # 回到开头的问题
    "z5-todo.md",        # 没有查清的和没有测到的
    "z6-appendix.md",    # 实验备查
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
        if line.startswith(">"):
            problems.append(f"{i}: 有引用块")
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
