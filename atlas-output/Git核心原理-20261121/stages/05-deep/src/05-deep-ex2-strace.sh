#!/bin/bash
# D2-b: 对 T1/T2/T3(以及 T4/T5/T2lib 作对照)跑 strace -ttt -f -y, 用 05-deep-ex2-strace-reduce.py 缩减. 参数: T1|T2|T3|T4|T5|T2lib
. /home/lima.guest/lab/deep/ex2/scripts/05-deep-ex2-lib.sh
case=$1; src=$PRISTINE
case $case in
 T1) pre=""; cmd="git branch topic2" ;;
 T2) pre=""; cmd="git checkout feature" ;;
 T3) pre="git switch -q feature"; cmd="git checkout main" ;;
 T4) pre='printf "/* local edit */\n" >> src/main.c'; cmd="git checkout feature" ;;
 T5) pre='printf "local note\n" >> README.md'; cmd="git checkout feature" ;;
 T2lib) pre=""; cmd="git checkout feature"; src=$PRISTINE_LIB ;;
esac
fresh strace-$case $src
[ -n "$pre" ] && eval "$pre"
say "场景 $case: 在 $(git symbolic-ref --short HEAD) 上执行: $cmd"
# 对象名到标签的对照(从 main/feature 两个提交的所有树和文件得到)
L=/tmp/ex2-labels-$case; : > $L
for c in main feature; do
  echo "$(git rev-parse $c) commit($c)" >> $L
  echo "$(git rev-parse $c^{tree}) tree(root of $c)" >> $L
  git ls-tree -r -t $c | awk -v c=$c '{printf "%s %s(%s %s)\n",$3,$2,c,$4}' >> $L
done
sort -u $L -o $L
say "对象名对照表(来自 git ls-tree -r -t main / feature):"; q "cat $L | awk '{print substr(\$0,1,7), substr(\$0,42)}'"
say "实际执行(下面这条 strace 命令的原始输出存在 VM 的 /tmp/ex2-$case.strace, 这里只放缩减结果):"
printf '$ strace -ttt -f -y -s 40 -o /tmp/ex2-%s.strace %s\n' $case "$cmd"
strace -ttt -f -y -s 40 -o /tmp/ex2-$case.strace $cmd; echo "# exit=$?"
say "原始 strace 共 $(wc -l < /tmp/ex2-$case.strace) 行; 涉及进程: $(awk '{print $1}' /tmp/ex2-$case.strace | sort -u | tr '\n' ' ')"
printf '$ python3 05-deep-ex2-strace-reduce.py /tmp/ex2-%s.strace --labels labels --digest\n' $case
python3 $EX/scripts/05-deep-ex2-strace-reduce.py /tmp/ex2-$case.strace --labels $L --digest
