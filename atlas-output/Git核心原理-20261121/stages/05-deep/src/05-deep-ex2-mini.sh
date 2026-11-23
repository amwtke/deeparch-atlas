#!/bin/bash
# D2-e-mini: 对 T2/T3/T4/T5 先跑 05-mini-switch.py 预测, 再跑真正的 git checkout (strace), 对照结果
. /home/lima.guest/lab/deep/ex2/scripts/05-deep-ex2-lib.sh
for c in T2 T3 T4 T5; do
  case $c in
    T2) pre=""; target=feature; cmd="git checkout feature" ;;
    T3) pre="git switch -q feature"; target=main; cmd="git checkout main" ;;
    T4) pre='printf "/* local edit */\n" >> src/main.c'; target=feature; cmd="git checkout feature" ;;
    T5) pre='printf "local note\n" >> README.md'; target=feature; cmd="git checkout feature" ;;
  esac
  say "################ $c ################"
  fresh mini-$c
  [ -n "$pre" ] && { say "准备:"; q "$pre"; }
  q 'git status --short --branch'
  say "---- 预测(真正执行之前) ----"
  printf '$ python3 05-mini-switch.py . %s\n' "$target"
  python3 $EX/scripts/05-mini-switch.py . $target | tee /tmp/ex2-mini-$c.out
  say "---- 真实命令(strace 记录系统调用) ----"
  printf '$ strace -f -y -o /tmp/ex2-mini-%s.strace %s\n' $c "$cmd"
  strace -f -y -o /tmp/ex2-mini-$c.strace $cmd 2>/tmp/ex2-mini-$c.err >/tmp/ex2-mini-$c.stdout; rc=$?
  echo "# exit=$rc"; echo "# stdout:"; sed 's/^/#   /' /tmp/ex2-mini-$c.stdout; echo "# stderr:"; sed 's/^/#   /' /tmp/ex2-mini-$c.err
  q 'git status --short --branch'
  say "---- 对照 ----"
  printf '$ python3 05-deep-ex2-compare.py mini-out strace exit stderr stdout\n'
  python3 $EX/scripts/05-deep-ex2-compare.py /tmp/ex2-mini-$c.out /tmp/ex2-mini-$c.strace $rc /tmp/ex2-mini-$c.err /tmp/ex2-mini-$c.stdout
done
