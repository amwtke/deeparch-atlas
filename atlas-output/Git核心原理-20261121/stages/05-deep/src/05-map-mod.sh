#!/bin/bash
# 任务8: 三个例子的模块调用关系 (谁调谁)。在 gdb 里给各模块入口函数下断点, 只打印调用栈 (最多 7 层)
# 用法: 参数 ex1 | ex2 | ex3m(merge) | ex3r(rebase) 选择例子, 每个例子一份日志
run() { echo "\$ $*"; eval "$@" 2>&1; echo "# exit=$?"; }
. /home/lima.guest/lab/deep/tools/base.sh
M=/home/lima.guest/lab/deep/map
G=/home/lima.guest/lab/deep/tools/gdbrun.sh
filt() { grep -v '^\[Inferior\|^\[Thread\|libthread_db\|^Using host\|^Breakpoint [0-9]* at\|^\[Detaching\|^\[New inferior\|^Download'; }
short() { sed -E 's/ \([^()]*\) at / at /; s/^(#[0-9]+) +0x[0-9a-f]+ in /\1 /; s#/home/lima.guest/lab/deep/git-2.53.0/##'; }
EX="$1"
case "$EX" in
ex1)
  mk_A $M/repoEx1 >/dev/null
  write_guide; git add docs/guide.md
  export GIT_AUTHOR_DATE='2026-11-22T10:01:00+08:00' GIT_COMMITTER_DATE='2026-11-22T10:01:00+08:00'
  echo "# 例一 (1/3): git add docs/guide.md 之前, 先在工作目录写 docs/guide.md, 这里再造一个新文件走完整的 add"
  printf 'x\n' > docs/extra.md
  echo "\$ gdbrun.sh 05-map-mod-ex1-add.gdb -- git add docs/extra.md"
  $G $M/src/05-map-mod-ex1-add.gdb -- git add docs/extra.md 2>&1 | filt | short
  git rm -q --cached docs/extra.md; rm docs/extra.md
  echo; echo "# 例一 (2/3): git commit -m 'B: add guide' (docs/guide.md 已暂存)"
  echo "\$ gdbrun.sh 05-map-mod-ex1-commit.gdb -- git commit -q -m 'B: add guide'"
  $G $M/src/05-map-mod-ex1-commit.gdb -- git commit -q -m 'B: add guide' 2>&1 | filt | short
  run "git log --oneline"
  echo; echo "# 例一 (3/3): git push origin main 到一个本地裸仓库。先用 GIT_TRACE 看会启动哪些子进程"
  chmod -R u+w $M/ex1-remote.git $M/ex1-remote2.git 2>/dev/null; rm -rf $M/ex1-remote.git $M/ex1-remote2.git
  git init -q --bare $M/ex1-remote.git
  git remote add origin $M/ex1-remote.git
  run "GIT_TRACE=1 git push origin main 2>&1 | grep -v "^remote:" | cut -c1-260"
  run "git --git-dir=$M/ex1-remote.git log --oneline main"
  echo "# 在另一个新的裸仓库上, 对父进程 git push 下断点 (子进程 pack-objects / receive-pack 不跟踪, gdb 只看父进程)"
  git init -q --bare $M/ex1-remote2.git
  git remote add origin2 $M/ex1-remote2.git
  echo "\$ gdbrun.sh 05-map-mod-ex1-push.gdb -- git push origin2 main"
  $G $M/src/05-map-mod-ex1-push.gdb -- git push origin2 main 2>&1 | filt | short
  ;;
ex2)
  mk_A $M/repoEx2 >/dev/null; mk_B; mk_C_on_feature
  run "git log --oneline --all --graph"
  echo "\$ gdbrun.sh 05-map-mod-ex2.gdb -- git checkout main     (从 feature 切回 main)"
  $G $M/src/05-map-mod-ex2.gdb -- git checkout main 2>&1 | filt | short
  run "git status --short; git branch"
  ;;
ex3m)
  mk_A $M/repoEx3 >/dev/null; mk_B; mk_diverged
  run "git log --oneline --all --graph"
  echo "\$ gdbrun.sh 05-map-mod-ex3-merge.gdb -- git merge topic -m 'merge topic'     (在 main 上)"
  GIT_AUTHOR_DATE='2026-11-22T10:20:00+08:00' GIT_COMMITTER_DATE='2026-11-22T10:20:00+08:00' $G $M/src/05-map-mod-ex3-merge.gdb -- git merge topic -m 'merge topic' 2>&1 | filt | short
  run "git log --oneline --graph"
  ;;
ex3r)
  mk_A $M/repoEx3r >/dev/null; mk_B; mk_diverged
  run "git log --oneline --all --graph"
  echo "\$ gdbrun.sh 05-map-mod-ex3-rebase.gdb -- git rebase main topic"
  GIT_AUTHOR_DATE='2026-11-22T10:20:00+08:00' GIT_COMMITTER_DATE='2026-11-22T10:20:00+08:00' $G $M/src/05-map-mod-ex3-rebase.gdb -- git rebase main topic 2>&1 | filt | short
  run "git log --oneline --graph --all"
  ;;
esac
