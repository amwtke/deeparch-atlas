#!/bin/bash
# 例一 c: gdb 跟踪 git commit
E=/home/lima.guest/lab/deep/ex1; . $E/lib.sh
T=2026-11-22T10:01:00+08:00
export GIT_AUTHOR_DATE=$T GIT_COMMITTER_DATE=$T
fresh gdb-commit S1
echo "# 目录: $PWD"
echo "# 命令文件: 05-deep-ex1-commit.gdb"
echo "\$ gdbrun.sh commit.gdb -- git commit -m 'B: add guide'"
/home/lima.guest/lab/deep/tools/gdbrun.sh $E/commit.gdb -- git commit -m 'B: add guide' 2>&1 | sed "s|$E/runs/gdb-commit|<RUN>|g"
echo "# 跟踪后的状态:"
run "git log --oneline"
