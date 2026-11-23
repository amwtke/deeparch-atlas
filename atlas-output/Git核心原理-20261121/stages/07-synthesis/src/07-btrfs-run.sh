#!/bin/bash
# 在 Mac 上用: 07-btrfs-run.sh <脚本名> <参数...>  把 src 目录里的脚本拷到虚拟机并运行, 日志拷回 logs/
D="$(cd "$(dirname "$0")" && pwd)"
cd /tmp
limactl shell git-lab mkdir -p /home/lima.guest/lab/syn/scripts /home/lima.guest/lab/syn/logs
for f in "$D"/07-btrfs-*.sh "$D"/07-btrfs-*.py; do limactl copy "$f" git-lab:/home/lima.guest/lab/syn/scripts/; done
limactl shell git-lab bash /home/lima.guest/lab/syn/scripts/"$@"
