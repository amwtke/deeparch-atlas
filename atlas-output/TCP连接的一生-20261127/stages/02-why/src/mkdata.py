#!/usr/bin/env python3
"""生成实验用的文件：1000 行，每行正好 1000 字节，行首 4 位是这一行的序号(0000 ~ 0999)。
这样收到的文件少了哪行、多了哪行、顺序对不对，用 cut / uniq 就能直接看出来。
用法：python3 mkdata.py data.txt"""
import sys
with open(sys.argv[1], "w") as f:
    for i in range(1000):
        f.write(f"{i:04d} " + chr(97 + i % 26) * 994 + "\n")
