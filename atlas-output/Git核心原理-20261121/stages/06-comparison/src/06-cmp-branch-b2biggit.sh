#!/bin/bash
# B2 大仓库(git): n 个文件, feature 与 main 只差 3 个文件(改 d000/f00000.txt, 加 d000/new.txt, 删 d000/f00001.txt)。用法: bash 06-cmp-branch-b2biggit.sh <n>
. /home/lima.guest/lab/cmp/branch/tools/06-cmp-branch-lib.sh
N=$1; RUN=$BR/runs/b2big-git-$N
rm -rf "$RUN"; mkdir -p "$RUN"
main() {
echo "# B2 大仓库 git, n=$N"
mk_big_git "$RUN/g" $N >/dev/null 2>&1; cd "$RUN/g"
. $GENV
git switch -q -c feature
printf 'changed on feature\n' >> d000/f00000.txt
printf 'new on feature\n' > d000/new.txt
git add d000/new.txt d000/f00000.txt; git rm -q d000/f00001.txt
GIT_AUTHOR_DATE=2026-11-22T10:05:00+08:00 GIT_COMMITTER_DATE=2026-11-22T10:05:00+08:00 git commit -q -m 'feature: 1 changed, 1 added, 1 deleted'
git switch -q main
echo "# 场景: main = 'big: $N files', feature 上多一个提交(改 d000/f00000.txt, 加 d000/new.txt, 删 d000/f00001.txt); 工作区现在在 main"
echo "\$ git diff --name-status main feature"; git diff --name-status main feature
echo "\$ git status --short --branch"; git status --short --branch
echo "# 工作区文件数: $(find . -path ./.git -prune -o -type f -print | wc -l); .git/index 字节 $(stat -c %s .git/index)"
echo
echo "# ===== 一次切换的输出(不带 -q) ====="
echo "\$ git checkout feature"; git checkout feature 2>&1; echo "# exit code: $?"
echo "\$ git checkout main"; git checkout main 2>&1; echo "# exit code: $?"
echo
echo "# ===== 计时: git checkout -q feature, 共 5 次(每次之前先 git checkout -q main, 不计时); 单位 ms ====="
ts=""
for i in 1 2 3 4 5; do
  a=$(now); git checkout -q feature; b=$(now)
  ts="$ts $(ms $a $b)"; git checkout -q main
done
echo "# 5 次: $ts"
echo "# 最快: $(echo $ts | tr ' ' '\n' | sort -n | head -1) ms"
echo
echo "# ===== 跟踪: 一次 git checkout feature ====="
sleep 1.1; touch $RUN/marker; sleep 1.1
cp .git/index $RUN/index.before
echo "\$ strace -f ... git checkout feature"
strace -f -yy -ttt -s 256 -o $BR/raw/b2big-git-$N.raw -e trace=$STR_EVENTS $GITBIN checkout feature 2>&1; echo "# exit code: $?"
echo "# --- 缩减汇总 ---"
$REDUCE $BR/raw/b2big-git-$N.raw --cwd "$RUN/g" --map "$RUN/g/.git=<GITDIR>" --map "$RUN/g=<WORK>" --summary --cap 14 | scrub | grep -v "UDP:"
echo
echo "# --- 切换后的磁盘变化 ---"
echo "# 工作文件(不含 .git)比 marker 新的普通文件: $(find . -path ./.git -prune -o -type f -newer $RUN/marker -print | wc -l) 个:"
find . -path ./.git -prune -o -type f -newer $RUN/marker -printf '  %p %s\n' | sort | head -10
echo "# .git 里比 marker 新的文件:"
find .git -type f -newer $RUN/marker -printf '  %p %s\n' | sort
echo "# .git/index 字节: $(stat -c %s $RUN/index.before) -> $(stat -c %s .git/index); 其中条目数 $(git ls-files | wc -l)"
echo
echo "# ===== strace -c: 一次 git checkout main (切回), 按系统调用种类计数 ====="
echo "\$ strace -c -f git checkout main"
strace -c -f -o $BR/raw/b2big-git-$N.count $GITBIN checkout main 2>&1
head -60 $BR/raw/b2big-git-$N.count
echo
echo "# ===== strace -c: 一次 git checkout feature ====="
echo "\$ strace -c -f git checkout -q feature"
strace -c -f -o $BR/raw/b2big-git-$N.count2 $GITBIN checkout -q feature 2>&1
head -60 $BR/raw/b2big-git-$N.count2
}
main 2>&1 | scrub
