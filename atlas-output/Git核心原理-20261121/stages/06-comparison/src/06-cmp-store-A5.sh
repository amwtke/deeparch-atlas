#!/bin/bash
# A5: 没有服务器。用法: 06-cmp-store-A5.sh svn <名字> | git <名字>   (svn 用端口 3708)
. "$(dirname "$(readlink -f "$0")")/06-cmp-store-lib.sh"
part=$1; name=$2
if [ $part = svn ]; then
  newrun A5-$name 3708 || exit 1
  svn_mk_B >/dev/null; svn_mk_C_on_feature
  svn switch -q "$(svn_url trunk)"
  say "起点: 场景 1(r1 layout, r2 A, r3 B, r4 branch feature, r5 C),工作副本已切回 trunk(svn switch ^/trunk)"
  c svn info --show-item url
  c svn info --show-item revision
  c svn status
  say "停掉 svnserve"
  svn_stop_server $RUNDIR
  cx bash -c "(exec 3<>/dev/tcp/127.0.0.1/3708) 2>&1; echo connect-test"
  say "== 不改任何东西时 =="
  cx svn status
  cx svn diff
  say "== 本地改 README.md 后 =="
  cs "echo local-edit >> README.md"
  cx svn status
  cx svn diff
  cx svn revert README.md
  cx svn status
  cx svn info
  cx svn log -l 3
  say "== 本地改 README.md 后 commit =="
  cs "echo local-edit >> README.md"
  cx svn commit -m 'offline commit'
  cx svn status
  cx svn update
  cx svn copy ^/trunk ^/branches/x -m x
  cx svn switch ^/branches/feature
  cx svn cat -r 2 README.md
  cx svn cat README.md
  cx svn diff -r 2
  cx svn diff -r 2 README.md
  cx svn blame README.md
  cx svn mkdir newdir
  cs "printf 'new file\n' > newfile.txt"
  cx svn add newfile.txt
  cx svn delete src/util.h
  cx svn status
  cx svn merge ^/branches/feature
  cx svn status
  say "补充(brief 之外): svn list / svn log 带路径 / svn diff -c / svn propset / svn rename 在没有服务器时"
  cx svn list ^/trunk
  cx svn log README.md
  cx svn diff -c 3 README.md
  cx svn rename README.md README2.md
  cx svn status
  cx svn revert -R .
  cx svn status
fi
if [ $part = git ]; then
  RUNDIR=$ST/A5-git-$name; export RUNDIR; rm -rf $RUNDIR; mkdir -p $RUNDIR
  (
  . /home/lima.guest/lab/deep/tools/base.sh
  gcx() { echo "\$ $*" | _filt; "$@" 2>&1 | _filt; echo "[exit ${PIPESTATUS[0]}]"; }
  cd $RUNDIR
  mk_A $RUNDIR/orig >/dev/null; mk_B; mk_C_on_feature; git switch -q main
  git init -q --bare -b main $RUNDIR/remote.git
  git remote add origin $RUNDIR/remote.git; git push -q origin main feature
  git clone -q $RUNDIR/remote.git $RUNDIR/clone
  cd $RUNDIR/clone
  say "起点: 05 的例子仓库(A、B 在 main,C 在 feature)推到 remote.git,再克隆出 clone/;clone 里本地分支只有 main,feature 只有 origin/feature"
  gcx git branch -a -vv
  gcx git remote -v
  say "把远端目录改名: remote.git -> remote.git.gone"
  mv $RUNDIR/remote.git $RUNDIR/remote.git.gone
  gcx ls $RUNDIR
  say "== 不改任何东西时 =="
  gcx git status
  gcx git diff
  gcx git log --oneline
  say "== 本地改 README.md 后 commit =="
  cs "echo local-edit >> README.md"
  gcx git status --short
  gcx git diff
  GIT_AUTHOR_DATE=2026-11-22T10:09:00+08:00 GIT_COMMITTER_DATE=2026-11-22T10:09:00+08:00 gcx git commit -a -m 'offline commit'
  gcx git status --short
  gcx git branch x
  gcx git switch feature
  gcx git branch -vv
  gcx git switch main
  gcx git merge feature -m 'merge feature'
  gcx git log --oneline --graph
  gcx git show HEAD~1:README.md
  gcx git blame README.md
  gcx git fetch
  gcx git push
  gcx git push origin main
  gcx git pull
  gcx git ls-remote origin
  gcx git status
  )
fi
