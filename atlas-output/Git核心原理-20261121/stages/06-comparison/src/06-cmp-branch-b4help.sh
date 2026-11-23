#!/bin/bash
# B4 svn 有没有逐个重放分支提交的命令(Git rebase 的对应物): 只记录 svn help 的命令列表和 svn help merge 的前 40 行, 不下结论。
. /home/lima.guest/lab/cmp/branch/tools/06-cmp-branch-lib.sh
RUN=$BR/runs/b4help
main() {
echo "# 只记录, 不下结论: svn help 的命令列表(整页)和 svn help merge 的前 40 行"
echo "\$ svn --version --quiet"; svn --version --quiet
echo "\$ svn help"; svn help 2>&1
echo "# exit code: $?"
echo "\$ svn help merge | head -40"; svn help merge 2>&1 | head -40
echo "# svn help merge 一共 $(svn help merge 2>&1 | wc -l) 行"
echo "# 命令列表里含 rebase/replay/reintegrate 字样的行(grep -i):"
svn help 2>&1 | grep -in 'rebase\|replay\|reintegrate' ; echo "# grep 退出码 $?(1 表示没有匹配)"
echo "# svnsync 之类另外的程序(不在 svn help 里)不在本次记录范围"
}
main 2>&1 | scrub
