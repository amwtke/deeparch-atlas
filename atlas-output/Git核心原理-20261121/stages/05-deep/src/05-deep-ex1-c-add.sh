#!/bin/bash
# 例一 c: gdb 跟踪 git add
E=/home/lima.guest/lab/deep/ex1; . $E/lib.sh
fresh gdb-add S0
echo "# 目录: $PWD"
echo "# 命令文件: 05-deep-ex1-add.gdb"
echo '$ gdbrun.sh add.gdb -- git add docs/guide.md'
/home/lima.guest/lab/deep/tools/gdbrun.sh $E/add.gdb -- git add docs/guide.md 2>&1 | sed "s|$E/runs/gdb-add|<RUN>|g"
echo "# 跟踪后的状态:"
run "git status --short"
