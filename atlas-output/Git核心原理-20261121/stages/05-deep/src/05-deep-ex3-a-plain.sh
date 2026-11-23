#!/bin/bash
# ex3 (a): R1 merge 和 R2 rebase 的前后记录(无调试器、无计时)。参数 $1 = 目录后缀(两次运行用不同后缀)
. /home/lima.guest/lab/deep/ex3/lib.sh
S=${1:-1}
describe() {  # describe <before-objs-file>: 列出新对象并说明每个是什么
  objs > /tmp/ex3_after.$$
  echo "# 新增对象 (类型 / 名字 / 是什么)"
  comm -13 "$1" /tmp/ex3_after.$$ | while read o t; do
    what=""
    for c in $(git rev-list --all --reflog); do
      [ "$(git rev-parse $c^{tree})" = "$o" ] && what="$what root tree of $(git log -1 --format=%s $c | cut -c1-30)"
      [ "$(git rev-parse $c^{tree}:src 2>/dev/null)" = "$o" ] && what="$what src/ tree of $(git log -1 --format=%s $c | cut -c1-30)"
      [ "$(git rev-parse $c:src/main.c 2>/dev/null)" = "$o" ] && what="$what src/main.c blob in $(git log -1 --format=%s $c | cut -c1-30)"
      [ "$c" = "$o" ] && what="$what commit: $(git log -1 --format=%s $c)"
    done
    echo "$t $o :$what"
  done
  echo "# 对象总数 前: $(wc -l < $1)  后: $(wc -l < /tmp/ex3_after.$$)"
  rm -f /tmp/ex3_after.$$
}
state() {
  run git log --graph --oneline --all
  run "echo HEAD: \$(cat .git/HEAD); echo main: \$(cat .git/refs/heads/main); echo topic: \$(cat .git/refs/heads/topic); echo ORIG_HEAD: \$(cat .git/ORIG_HEAD 2>&1)"
  run "ls .git | tr '\n' ' '; echo"
  run git count-objects -v
}
echo "################ R1: git merge topic (在 main 上)"
fresh merge$S diverged
echo "# 开始前"; state
objs > /tmp/ex3_before.$$
run "wc -l .git/logs/HEAD .git/logs/refs/heads/main .git/logs/refs/heads/topic"
run "cp .git/logs/HEAD /tmp/ex3_logHEAD.before; cp .git/logs/refs/heads/main /tmp/ex3_logmain.before"
run "GIT_AUTHOR_DATE=$T_MERGE GIT_COMMITTER_DATE=$T_MERGE git merge topic -m 'merge topic'"
echo "# 之后"; state
M=$(git rev-parse HEAD)
run git cat-file -p $M
run git cat-file -p $M^{tree}
run git cat-file -p $M^{tree}:src
run git cat-file -p $M:src/main.c
describe /tmp/ex3_before.$$
echo "# reflog 新增的行 (diff 旧文件)"
run "diff /tmp/ex3_logHEAD.before .git/logs/HEAD"
run "diff /tmp/ex3_logmain.before .git/logs/refs/heads/main"
run "cat .git/logs/refs/heads/topic"
run "cat .git/logs/HEAD | cut -c83-"
run "git status --short; git diff --stat HEAD"
run "git rev-parse --verify AUTO_MERGE 2>&1"
echo "# AUTO_MERGE 是否存在: $(cat .git/AUTO_MERGE 2>&1)"
echo "# merge 提交的树 = $(git rev-parse $M^{tree})"
echo "$(git rev-parse $M^{tree})" > /tmp/ex3_mtree.$$
rm -f /tmp/ex3_before.$$ /tmp/ex3_logHEAD.before /tmp/ex3_logmain.before

echo
echo "################ R2: git rebase main (在 topic 上)"
fresh rebase$S diverged
GIT_COMMITTER_DATE=2026-11-22T10:08:30+08:00 git switch -q topic   # 固定时间,让 reflog 这一行也可重复
echo "# 开始前"; state
objs > /tmp/ex3_before.$$
run "cp .git/logs/HEAD /tmp/ex3_logHEAD.before; cp .git/logs/refs/heads/topic /tmp/ex3_logtopic.before; cat /tmp/ex3_logtopic.before | cut -c83-"
run "GIT_COMMITTER_DATE=$T_REBASE git rebase main"
echo "# 之后"; state
for c in topic~1 topic; do echo "######## $c = $(git rev-parse --short $c)"; run git cat-file -p $c; done
run git cat-file -p topic^{tree}
run git cat-file -p topic^{tree}:src
describe /tmp/ex3_before.$$
echo "# reflog 新增的行 (HEAD 和 topic)"
run "diff /tmp/ex3_logHEAD.before .git/logs/HEAD"
run "diff /tmp/ex3_logtopic.before .git/logs/refs/heads/topic"
run "cat .git/logs/HEAD | cut -c83-"
echo "# 旧提交 T1 (06dd411) 和 T2 (8b65486) 还在吗"
run git cat-file -t 06dd411
run git cat-file -t 8b65486
run "git branch -a --contains 8b65486; echo '--- (空表示没有分支包含)'"
run "git for-each-ref --format='%(refname) %(objectname:short)'"
run "git log --oneline --all"
run "echo AUTO_MERGE: \$(cat .git/AUTO_MERGE 2>&1); git rev-parse HEAD^{tree}"
run "git rev-list --no-walk --reflog | while read c; do echo \$(git log -1 --format='%h %s' \$c); done"
run "git log -g --format='%h %gd %gs' topic"
run "cat .git/ORIG_HEAD"
run "git fsck --unreachable --no-reflogs 2>&1 | grep commit"
run "git fsck --unreachable 2>&1 | grep -c commit; echo '--- (带 reflog 时不可达提交数: 0 表示 reflog 仍保住它们)'"
run "git range-diff main 8b65486 topic 2>&1 | head -20"
run "git cherry -v main 8b65486 | head"
echo
echo "################ 两种方式最终树比较"
echo "merge 提交的树: $(cat /tmp/ex3_mtree.$$)"
echo "rebase 后 topic 的树: $(git rev-parse topic^{tree})"
[ "$(cat /tmp/ex3_mtree.$$)" = "$(git rev-parse topic^{tree})" ] && echo "# 相同" || echo "# 不同"
rm -f /tmp/ex3_*.$$ /tmp/ex3_log*.before
