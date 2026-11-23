#!/bin/bash
# Mac 端: 运行 05-map-mod.sh 的某个例子 (ex1|ex2|ex3), 日志写到 logs/DS-modules-<ex>.log
HERE="$(cd "$(dirname "$0")" && pwd)"
cd /tmp
for f in "$HERE"/05-map-*.gdb "$HERE"/05-map-*.sh; do limactl copy "$f" git-lab:/home/lima.guest/lab/deep/map/src/ >/dev/null 2>&1; done
limactl shell git-lab bash -s -- "$1" < "$HERE/05-map-mod.sh" > "$HERE/logs/DS-modules-$1.log" 2>&1
echo "wrote logs/DS-modules-$1.log: $(wc -l < "$HERE/logs/DS-modules-$1.log") lines"
