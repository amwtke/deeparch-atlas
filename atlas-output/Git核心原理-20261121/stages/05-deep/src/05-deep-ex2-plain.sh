#!/bin/bash
# D2-a: 被跟踪命令的"前/后"白话记录。参数 1 = 第一组(T1 T2 T2b T3), 2 = 第二组(T4 T5)
# 整个脚本跑两次(run1/run2), 比较两份日志
. /home/lima.guest/lab/deep/ex2/scripts/05-deep-ex2-lib.sh
if [ "$1" = 1 ]; then
trace_case T1-branch-create '' 'git branch topic2'
say "T1 补充: 新分支文件和它的 reflog 内容"
cd $EX/work/plain-T1-branch-create; r 'cat .git/refs/heads/topic2; wc -c < .git/refs/heads/topic2; cat .git/logs/refs/heads/topic2; git branch -v'
trace_case T2-checkout-feature '' 'git checkout feature'
say "################ T2b: git switch feature (同一场景, 看输出差别) ################"
fresh plain-T2b; r 'git switch feature'; q 'cat .git/HEAD'; q 'git status --short --branch'
trace_case T3-checkout-main-from-feature 'git switch -q feature' 'git checkout main'
else
trace_case T4-refused 'printf "/* local edit */\n" >> src/main.c' 'git checkout feature'
trace_case T5-carry-change 'printf "local note\n" >> README.md' 'git checkout feature'
fi
