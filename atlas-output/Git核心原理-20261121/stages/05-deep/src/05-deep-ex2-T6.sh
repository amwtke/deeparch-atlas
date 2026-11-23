#!/bin/bash
# T6: main 上同时改 README.md(46->57 字节) 和 src/main.c(102->119 字节), 在三个时刻各执行一次 git checkout feature
# 用法: 05-deep-ex2-T6.sh <a|b|c> <plain|strace|gdb>
#   a = 改完, 都没 add;  b = 改完并 git add (不 commit);  c = 改完, add, 再用固定时间 commit 到 main
. /home/lima.guest/lab/deep/ex2/scripts/05-deep-ex2-lib.sh
t=$1; mode=$2
fresh T6$t-$mode
say "T6$t ($mode): 起点 main(提交 B), 目标 feature(提交 C)"
q 'printf "local note\n" >> README.md'
q 'printf "/* local edit */\n" >> src/main.c'
[ "$t" = b ] || [ "$t" = c ] && q 'git add README.md src/main.c'
[ "$t" = c ] && q "commit_at 10 'M-local: edit readme and main'"
rec() {
  say "==== $1 ===="
  q 'git status --short --branch'
  q 'cat .git/HEAD'
  q 'git ls-files -s'
  q 'wc -c README.md src/main.c'
  q 'git hash-object README.md src/main.c'
  q 'git count-objects -v'
  q 'git log --oneline --all'
}
case $mode in
 plain)
  rec "命令之前"
  say "---- 执行 git checkout feature (stdout、stderr、退出码分开记) ----"
  printf '$ git checkout feature\n'
  git checkout feature >/tmp/ex2-t6.out 2>/tmp/ex2-t6.err; rc=$?
  say "stdout:"; sed 's/^/#   /' /tmp/ex2-t6.out; say "stderr:"; sed 's/^/#   /' /tmp/ex2-t6.err; say "exit=$rc"
  rec "命令之后"
  if [ "$t" = c ]; then
    say "确认改动在 main 的提交里"
    q 'git cat-file -p main:README.md | wc -c'
    q 'git cat-file -p main:src/main.c | wc -c'
  fi ;;
 strace)
  L=/tmp/ex2-labels-T6$t; : > $L
  for c in main feature; do
    echo "$(git rev-parse $c) commit($c)" >> $L
    echo "$(git rev-parse $c^{tree}) tree(root of $c)" >> $L
    git ls-tree -r -t $c | awk -v c=$c '{printf "%s %s(%s %s)\n",$3,$2,c,$4}' >> $L
  done
  sort -u $L -o $L
  printf '$ strace -ttt -f -y -s 40 -o /tmp/ex2-T6.strace git checkout feature\n'
  strace -ttt -f -y -s 40 -o /tmp/ex2-T6.strace git checkout feature; say "exit=$?"
  say "原始 strace $(wc -l < /tmp/ex2-T6.strace) 行, 进程: $(awk '{print $1}' /tmp/ex2-T6.strace | sort -u | tr '\n' ' ')"
  printf '$ python3 05-deep-ex2-strace-reduce.py /tmp/ex2-T6.strace --labels labels --digest\n'
  python3 $EX/scripts/05-deep-ex2-strace-reduce.py /tmp/ex2-T6.strace --labels $L --digest ;;
 gdb)
  say "gdb 命令文件: 05-deep-ex2-T6.gdb"
  printf '$ gdbrun.sh 05-deep-ex2-T6.gdb -- git checkout feature\n'
  $GDB $EX/scripts/05-deep-ex2-T6.gdb -- git checkout feature
  echo "# gdb 结束"
  q 'git status --short --branch' ;;
esac
