#!/bin/bash
# D2-c: 在 gdb 下跑被跟踪命令. 用法: 05-deep-ex2-gdb.sh <T1|T2|T3|T4|T5|T2lib> <gdb命令文件名(在 scripts 目录)>
. /home/lima.guest/lab/deep/ex2/scripts/05-deep-ex2-lib.sh
case=$1; gdbfile=$EX/scripts/$2
src=$PRISTINE; pre=""; cmd="git checkout feature"
case $case in
 T1) cmd="git branch topic2" ;;
 T2) ;;
 T2lib) src=$PRISTINE_LIB ;;
 T3) pre="git switch -q feature"; cmd="git checkout main" ;;
 T4) pre='printf "/* local edit */\n" >> src/main.c' ;;
 T5) pre='printf "local note\n" >> README.md' ;;
 T2switch) cmd="git switch feature" ;;
esac
fresh gdb-$case $src
[ -n "$pre" ] && { say "准备: $pre"; eval "$pre"; }
say "场景 $case: 在 $(git symbolic-ref --short HEAD) 上, 工作区 git status --short:"; git status --short | sed 's/^/#   /'
say "gdb 命令文件: $2 (与本日志同目录的 scripts 中)"
printf '$ gdbrun.sh %s -- %s\n' "$2" "$cmd"
$GDB $gdbfile -- $cmd
echo "# gdb 结束"
say "命令结束后: HEAD=$(cat .git/HEAD)"
q 'git status --short --branch'
