#!/bin/bash
# 例一 c: gdb 跟踪 git push (本地一侧)
E=/home/lima.guest/lab/deep/ex1; . $E/lib.sh
T=2026-11-22T10:01:00+08:00
export GIT_AUTHOR_DATE=$T GIT_COMMITTER_DATE=$T
fresh gdb-push S2
echo "# 目录: $PWD  (<RUN>=$E/runs/gdb-push)"
echo "# 命令文件: 05-deep-ex1-push.gdb (gdb 默认只跟父进程 git push; receive-pack / pack-objects 是子进程, 它们的内部见 D1-c-push-recv.log 与 D1-c-push-packobj.log)"
echo '$ gdbrun.sh push.gdb -- git push origin main'
/home/lima.guest/lab/deep/tools/gdbrun.sh $E/push.gdb -- git push origin main 2>&1 | sed "s|$E/runs/gdb-push|<RUN>|g"
