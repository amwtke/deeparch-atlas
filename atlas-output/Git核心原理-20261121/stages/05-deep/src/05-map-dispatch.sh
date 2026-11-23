#!/bin/bash
# 任务1+6: 命令如何到达 cmd_xxx; 哪些是内建命令; struct repository 的初始化
run() { echo "\$ $*"; eval "$@" 2>&1; echo "# exit=$?"; }
. /home/lima.guest/lab/deep/tools/base.sh
M=/home/lima.guest/lab/deep/map
GD=/home/lima.guest/lab/deep/inst/libexec/git-core
echo "# 一、13 个命令是内建还是独立程序: 看 git --list-cmds=builtins 和 git-core 目录里文件的 inode"
for c in add commit push checkout switch branch merge rebase receive-pack pack-objects unpack-objects index-pack rev-list; do
  if git --list-cmds=builtins | grep -qx "$c"; then b=builtin; else b=NOT-builtin; fi
  printf '%-14s %-12s inode(git-core/git-%s)=%s  inode(git-core/git)=%s\n' "$c" "$b" "$c" "$(stat -c %i $GD/git-$c 2>&1)" "$(stat -c %i $GD/git)"
done
run "stat -c '%i links=%h %n' $GD/git $GD/git-add"
run "git --list-cmds=builtins | wc -l"
echo "# git-core 里不是 git 同一文件(即真正独立的程序/脚本)的前 15 个:"
run "cd $GD && for f in git-*; do [ \"\$(stat -c %i \$f)\" != \"\$(stat -c %i git)\" ] && echo \$f; done | head -15"
echo "# 二、在 mk_A + 暂存 docs/guide.md 的仓库里, 在 gdb 下跑 git commit"
mk_A $M/repoAB >/dev/null
write_guide; git add docs/guide.md
export GIT_AUTHOR_DATE='2026-11-22T10:01:00+08:00' GIT_COMMITTER_DATE='2026-11-22T10:01:00+08:00'
echo "\$ gdbrun.sh 05-map-dispatch.gdb -- git commit -q -m 'B: add guide'"
/home/lima.guest/lab/deep/tools/gdbrun.sh $M/src/05-map-dispatch.gdb -- git commit -q -m 'B: add guide' 2>&1 | grep -v '^\[Inferior\|^\[Thread\|libthread_db\|^Using host'
echo "# 提交完成后 git log:"
run "git log --oneline"
