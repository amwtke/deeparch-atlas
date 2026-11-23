#!/bin/bash
# Mac 端驱动: 复制 gdb 命令文件进虚拟机, 在调试器下跑 merge / rebase, 日志放 logs/D3-c-*.log
# 用法: bash 05-deep-ex3-drive-c.sh merge|rebase
D="$(cd "$(dirname "$0")" && pwd)"
W=${1:-merge}
cd /tmp
limactl shell git-lab mkdir -p /home/lima.guest/lab/deep/ex3/gdb
limactl copy "$D/05-deep-ex3-c-$W.gdb" git-lab:/home/lima.guest/lab/deep/ex3/gdb/c-$W.gdb
limactl shell git-lab bash -s -- $W < "$D/05-deep-ex3-c-run.sh" > "$D/logs/D3-c-$W.log" 2>&1
wc -l "$D/logs/D3-c-$W.log"
