#!/bin/bash
# B5 Git 对照: git tag v1; 在 v1 的分离 HEAD 上提交, v1 会不会动。用法: bash 06-cmp-branch-b5git.sh <名字>
. /home/lima.guest/lab/cmp/branch/tools/06-cmp-branch-lib.sh
RUN=$BR/runs/b5git-$1
rm -rf "$RUN"; mkdir -p "$RUN"
main() {
echo "# B5 git: 场景 mk_A mk_B mk_C_on_feature, 回到 main"
git_scene "$RUN/g" mk_B mk_C_on_feature; cd "$RUN/g"; . $GENV; git switch -q main
echo "\$ git log --oneline --all --graph"; git log --oneline --all --graph
repo_files .git > $RUN/git.before; sleep 1.1; touch $RUN/marker; sleep 1.1
echo; echo "# ===== git tag v1 (strace + 文件前后) ====="
echo "\$ strace -f ... git tag v1"
strace -f -yy -ttt -s 256 -o $BR/raw/b5git-tag.raw -e trace=$STR_EVENTS $GITBIN tag v1 2>&1; echo "# exit code: $?"
echo "# 缩减规则: 只留 .git 和工作区下的文件调用(同 B1), 逐条列表最多 40 条"
$REDUCE $BR/raw/b5git-tag.raw --cwd "$RUN/g" --map "$RUN/g/.git=<GITDIR>" --map "$RUN/g=<WORK>" --list-max 40 --cap 12 | scrub | grep -v "UDP:"
echo "# .git 文件前后差异(< 之前 > 之后):"; repo_files .git > $RUN/git.after; diff $RUN/git.before $RUN/git.after
echo "# 比 marker 新的文件(含工作区):"; find . -newer $RUN/marker -type f -printf '  %p %s 字节\n' | sort
echo "\$ cat -A .git/refs/tags/v1"; cat -A .git/refs/tags/v1
echo "\$ git rev-parse main v1"; git rev-parse main v1
echo "\$ git tag -l"; git tag -l
echo; echo "# ===== 在 v1 的分离 HEAD 上提交 ====="
echo "\$ git checkout v1"; git checkout v1 2>&1; echo "# exit code: $?"
echo "\$ cat .git/HEAD"; cat .git/HEAD
echo "\$ echo 'edit inside the tag' >> README.md"; echo 'edit inside the tag' >> README.md
echo "\$ cat -A .git/refs/tags/v1   (提交之前)"; cat -A .git/refs/tags/v1
echo "\$ git commit -a -m 'commit on detached tag'"; git commit -a -m 'commit on detached tag' 2>&1; echo "# exit code: $?"
echo "\$ cat -A .git/refs/tags/v1   (提交之后)"; cat -A .git/refs/tags/v1
echo "\$ cat .git/HEAD"; cat .git/HEAD
echo "\$ git rev-parse HEAD v1 main"; git rev-parse HEAD v1 main
echo "\$ git log --oneline --all --graph --decorate"; git log --oneline --all --graph --decorate
echo "\$ git status"; git status 2>&1 | head -5
echo "\$ git branch -a"; git branch -a
echo "# 再用同名 git tag v1 指向别处(不加 -f):"
echo "\$ git tag v1 feature"; git tag v1 feature 2>&1; echo "# exit code: $?"
echo "\$ cat .git/refs/tags/v1  (仍然是原来的)"; cat .git/refs/tags/v1
}
main 2>&1 | scrub
