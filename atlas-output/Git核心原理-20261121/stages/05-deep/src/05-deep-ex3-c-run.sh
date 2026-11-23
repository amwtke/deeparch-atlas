#!/bin/bash
# ex3 (c): 在调试器里跑 R1 (merge) 或 R2 (rebase)。用法: bash -s -- merge|rebase < 本脚本
# gdb 命令文件由驱动 05-deep-ex3-drive-c.sh 先复制到虚拟机的 $E/gdb/ 下
. /home/lima.guest/lab/deep/ex3/lib.sh
W=${1:-merge}
echo "# 在调试器下运行; 命令文件 05-deep-ex3-c-$W.gdb; 地址每次不同, 对象名固定"
if [ $W = merge ]; then
  fresh gm diverged
  export GIT_AUTHOR_DATE=$T_MERGE GIT_COMMITTER_DATE=$T_MERGE
  echo "\$ git merge topic -m 'merge topic'   (GIT_AUTHOR_DATE=GIT_COMMITTER_DATE=$T_MERGE)"
  /home/lima.guest/lab/deep/tools/gdbrun.sh $E/gdb/c-merge.gdb -- git merge topic -m 'merge topic'
else
  fresh gr diverged
  GIT_COMMITTER_DATE=2026-11-22T10:08:30+08:00 git switch -q topic
  export GIT_COMMITTER_DATE=$T_REBASE
  echo "\$ git rebase main   (GIT_COMMITTER_DATE=$T_REBASE)"
  /home/lima.guest/lab/deep/tools/gdbrun.sh $E/gdb/c-rebase.gdb -- git rebase main
fi
echo "# 运行结束后的结果:"
git log --graph --oneline --all
