#!/bin/bash
# 例一 b: 用 strace 看 add / commit / push 落到仓库里的系统调用。用法: bash -s -- <add|commit|push> < 本脚本
CMD=$1
E=/home/lima.guest/lab/deep/ex1; . $E/lib.sh
T=2026-11-22T10:01:00+08:00
export GIT_AUTHOR_DATE=$T GIT_COMMITTER_DATE=$T
mkdir -p $E/raw
case $CMD in
  add)    fresh strace-add S0;    ARGS="add docs/guide.md" ;;
  commit) fresh strace-commit S1; ARGS="commit -m 'B: add guide'" ;;
  push)   fresh strace-push S2;   ARGS="push origin main" ;;
esac
echo "# strace -f -ttt -y -s 256 -e trace=file,desc,process -o raw git $ARGS   (原始输出在 VM 的 ex1/raw/ 里, 此处缩减后列出)"
echo "# 目录: $PWD"
eval "strace -f -ttt -y -s 256 -e trace=file,desc,process -o $E/raw/$CMD.raw git $ARGS" 2>&1
echo "# 原始行数: $(wc -l < $E/raw/$CMD.raw)"
echo "# 缩减规则: 只留 openat/creat/link/rename/unlink/mkdir/rmdir (排除 /usr /lib /etc /proc /sys /dev 等系统路径)、写入字节数、fsync、execve、clone、pipe2、exit_group; 时间为相对毫秒"
python3 $E/strace-reduce.py $E/raw/$CMD.raw | sed "s|$E/runs/strace-$CMD|<RUN>|g"
