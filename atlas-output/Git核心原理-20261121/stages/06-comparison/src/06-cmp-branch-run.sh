#!/bin/bash
# Mac 上的驱动: bash 06-cmp-branch-run.sh <脚本名x> <日志名> [参数...]
#   把 06-cmp-branch-*.sh/.py 拷到虚拟机 $BR/tools, 在虚拟机里跑 06-cmp-branch-<x>.sh <参数...>, 标准输出存到 logs/<日志名>
#   (脚本自己把运行目录前缀换成 <RUN>; 这里不改日志内容)
OUT="$(cd "$(dirname "$0")" && pwd)"
x=$1; log=$2; shift 2
cd /tmp
limactl shell git-lab mkdir -p /home/lima.guest/lab/cmp/branch/tools >/dev/null 2>&1
limactl copy "$OUT"/06-cmp-branch-*.sh "$OUT"/06-cmp-branch-reduce.py git-lab:/home/lima.guest/lab/cmp/branch/tools/ >/dev/null 2>&1
limactl shell git-lab bash /home/lima.guest/lab/cmp/branch/tools/06-cmp-branch-$x.sh "$@" > "$OUT/logs/$log" 2>"$OUT/logs/.$log.stderr"
echo "exit=$? lines=$(wc -l < "$OUT/logs/$log")"
[ -s "$OUT/logs/.$log.stderr" ] && head -5 "$OUT/logs/.$log.stderr"
rm -f "$OUT/logs/.$log.stderr"
