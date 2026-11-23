#!/bin/bash
# Mac 端驱动: 把 05-map-*.sh / *.gdb / 05-mini-objects.py 复制到虚拟机, 运行指定脚本, 日志存到 logs/
# 用法: bash 05-map-run.sh <脚本名(不含路径)> <日志名>
HERE="$(cd "$(dirname "$0")" && pwd)"
S="$1"; LOG="$2"
cd /tmp
limactl shell git-lab bash -c 'mkdir -p /home/lima.guest/lab/deep/map/src'
for f in "$HERE"/05-map-*.gdb "$HERE"/05-map-*.sh "$HERE"/05-mini-objects.py; do
  [ -f "$f" ] && limactl copy "$f" git-lab:/home/lima.guest/lab/deep/map/src/ >/dev/null 2>&1
done
limactl shell git-lab bash -s < "$HERE/$S" > "$HERE/logs/$LOG" 2>&1
echo "wrote logs/$LOG: $(wc -l < "$HERE/logs/$LOG") lines"
