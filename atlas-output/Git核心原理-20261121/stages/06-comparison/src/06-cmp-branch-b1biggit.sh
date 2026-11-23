#!/bin/bash
# B1 大仓库(git): n 个文件, git branch <名>。用法: bash 06-cmp-branch-b1biggit.sh <n>
. /home/lima.guest/lab/cmp/branch/tools/06-cmp-branch-lib.sh
N=$1; RUN=$BR/runs/b1big-git-$N
rm -rf "$RUN"; mkdir -p "$RUN"
main() {
echo "# B1 大仓库 git, n=$N。mk_big_git: 分支 main, 一次提交 'big: $N files'"
mk_big_git "$RUN/g" $N >/dev/null 2>&1; cd "$RUN/g"
GG() { ( . $GENV; git "$@" ); }
echo "# 工作区文件数: $(find . -path ./.git -prune -o -type f -print | wc -l)"
echo "\$ git count-objects -v"; GG count-objects -v
echo "# .git 普通文件数: $(find .git -type f | wc -l), 总字节数: $(repo_bytes .git), .git/index 字节数: $(stat -c %s .git/index)"
echo
echo "# ===== 计时: 3 次 git branch(普通运行) ====="
for t in t1 t2 t3; do
  a=$(now); GG branch $t; rc=$?; b=$(now)
  echo "# git branch $t : 退出码 $rc, wall time $(ms $a $b) ms, refs/heads/$t 字节 $(stat -c %s .git/refs/heads/$t)"
done
repo_files .git > $RUN/git.before
sleep 1.1; touch $RUN/marker; sleep 1.1
echo
echo "# ===== strace: git branch feature ====="
echo "\$ strace -f ... git branch feature"
gtrace $BR/raw/b1big-git-$N.raw branch feature; echo "# exit code: $?"
echo "# 命令之后比 marker 新的文件(find -newer; 含 .git 和工作区):"
find . -newer $RUN/marker -type f -printf '%p %s 字节\n' | sort
echo "# 这些文件的内容:"
echo "\$ cat -A .git/refs/heads/feature"; cat -A .git/refs/heads/feature
echo "\$ cat .git/logs/refs/heads/feature"; cat .git/logs/refs/heads/feature
repo_files .git > $RUN/git.after
echo "# .git 文件前后差异(< 之前 > 之后):"; diff $RUN/git.before $RUN/git.after
echo "# .git 普通文件数 $(find .git -type f | wc -l), 总字节数 $(repo_bytes .git); .git/index 字节数 $(stat -c %s .git/index)"
echo
echo "# ----- 缩减结果(只列汇总) -----"
$REDUCE $BR/raw/b1big-git-$N.raw --cwd "$RUN/g" --map "$RUN/g/.git=<GITDIR>" --map "$RUN/g=<WORK>" --summary --cap 30 | scrub
echo
echo "# ----- strace -c 风格的系统调用汇总(另跑一次 strace -c -f, 不含时间准确性) -----"
echo "\$ strace -c -f git branch feature2"
gcount $BR/raw/b1big-git-$N.count branch feature2; echo "# exit code: $?"
cat $BR/raw/b1big-git-$N.count
}
main 2>&1 | scrub
