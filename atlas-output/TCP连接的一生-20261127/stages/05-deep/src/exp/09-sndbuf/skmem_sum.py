#!/usr/bin/env python3
# 从 ss -m 的输出(标准输入)里把每条连接的 skmem:(...) 各项加起来，打印 键=和。
# skmem 各项：r=收队列已用 rb=收缓冲上限 t=已交给下层未释放 tb=发缓冲上限(sk_sndbuf)
#             f=预留额度 w=发送队列已占(sk_wmem_queued) o=选项内存 bl=待办队列 d=丢包
import re, sys

sums = {}
n = 0
tb_max = 0
for m in re.finditer(r"skmem:\(([^)]*)\)", sys.stdin.read()):
    n += 1
    for item in m.group(1).split(","):
        k = re.match(r"^([a-z]+)(\d+)$", item)
        if not k:
            continue
        sums[k.group(1)] = sums.get(k.group(1), 0) + int(k.group(2))
        if k.group(1) == "tb":
            tb_max = max(tb_max, int(k.group(2)))
print("n=%d" % n)
for key in ("r", "rb", "t", "tb", "f", "w", "o", "bl", "d"):
    print("%s=%d" % (key, sums.get(key, 0)))
print("tb_max=%d" % tb_max)
