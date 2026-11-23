#!/bin/bash
# B6 Git 补充: (1) 重复合并 (2) 冲突没解决就提交。用法: bash 06-cmp-branch-b6git.sh <名字>
. /home/lima.guest/lab/cmp/branch/tools/06-cmp-branch-lib.sh
RUN=$BR/runs/b6git-$1
rm -rf "$RUN"; mkdir -p "$RUN"
doit() { echo "\$ $1"; eval "$1" 2>&1; echo "# exit code: $?"; }
snap() { # <标签>
  echo "# --- $1 ---"
  echo "main = $(git rev-parse main)"
  echo "count-objects -v: $(git count-objects -v | tr '\n' ' ')"
  echo "index sha1 = $(sha1sum .git/index | cut -c1-40)"
  echo "logs/HEAD 行数 = $(wc -l < .git/logs/HEAD)"
  echo "ORIG_HEAD = $(cat .git/ORIG_HEAD 2>&1)  mtime = $(stat -c %.9Y .git/ORIG_HEAD 2>&1)"
}
main() {
echo "# B6 Git 补充实验"
git_scene "$RUN/g1" mk_B mk_diverged
. $GBASE
cd "$RUN/g1"
echo; echo "# ===== 1. 重复合并 ====="
echo "\$ git log --graph --oneline --all"; git log --graph --oneline --all
export GIT_AUTHOR_DATE=2026-11-22T10:09:00+08:00 GIT_COMMITTER_DATE=2026-11-22T10:09:00+08:00
doit "git merge topic -m 'merge topic'"
echo "\$ git rev-parse --short main^{tree}"; git rev-parse --short 'main^{tree}'
unset GIT_AUTHOR_DATE GIT_COMMITTER_DATE
snap "第二次 merge 之前"; sleep 1.1
echo "# strace 下执行第二次 git merge topic"
echo "\$ strace -f ... git merge topic"
strace -f -yy -ttt -s 256 -o $BR/raw/b6-merge2.raw -e trace=$STR_EVENTS $GITBIN merge topic 2>&1; echo "# exit code: $?"
snap "第二次 merge 之后"
echo "# 缩减规则同 B1(只留 .git 与工作区下的文件调用); 列表最多 60 条"
$REDUCE $BR/raw/b6-merge2.raw --cwd "$RUN/g1" --map "$RUN/g1/.git=<GITDIR>" --map "$RUN/g1=<WORK>" --list-max 60 --cap 15 | grep -v "UDP:"
echo "# 写过的文件个数见上面汇总的 '写过的文件(共 N 个'; O_CREAT 打开: 见 '带 O_CREAT' 一项"
echo
echo "# --- 在 topic 上加 T4 (新增 src/more.c, 固定时间 10:11), 回 main ---"
doit "git switch -q topic"
doit "printf 'int more(void)\n{\n    return 7;\n}\n' > src/more.c"
doit "git add src/more.c"
commit_at 11 'T4: add more'
doit "git switch -q main"
export GIT_AUTHOR_DATE=2026-11-22T10:12:00+08:00 GIT_COMMITTER_DATE=2026-11-22T10:12:00+08:00
doit "git merge topic -m 'merge again'"
unset GIT_AUTHOR_DATE GIT_COMMITTER_DATE
echo "\$ git cat-file -p HEAD | grep -E '^(tree|parent)'"; git cat-file -p HEAD | grep -E '^(tree|parent)'
echo "\$ git rev-parse HEAD^1 HEAD^2"; git rev-parse HEAD^1 HEAD^2
echo "\$ git log --graph --oneline --all"; git log --graph --oneline --all

echo; echo "# ===== 2. 冲突没解决就提交 ====="
git_scene "$RUN/g2" mk_B mk_diverged mk_conflict
cd "$RUN/g2"
doit "git merge topic"
doit "git status --short"
doit "git ls-files -s README.md"
doit "ls .git/MERGE_HEAD"
echo "# --- git commit -m 'try' ---"
doit "git commit -m 'try'"
doit "git status --short"
doit "git ls-files -s README.md"
doit "ls .git/MERGE_HEAD"
echo "# --- 手工把 README.md 改成没有冲突标记的内容, 不 git add ---"
doit "printf '# demo (main+topic)\n\nA small project used in the examples.\n\nSee docs/guide.md.\n' > README.md"
doit "grep -c '<<<<<<<' README.md"
echo "# --- git commit -m 'try2' ---"
doit "git commit -m 'try2'"
doit "git status --short"
doit "git ls-files -s README.md"
doit "ls .git/MERGE_HEAD"
echo "# --- git commit -a -m 'try3' (固定时间 10:13) ---"
export GIT_AUTHOR_DATE=2026-11-22T10:13:00+08:00 GIT_COMMITTER_DATE=2026-11-22T10:13:00+08:00
doit "git commit -a -m 'try3'"
unset GIT_AUTHOR_DATE GIT_COMMITTER_DATE
doit "git status --short"
doit "git ls-files -s README.md"
doit "ls .git/MERGE_HEAD"
echo "\$ git cat-file -p HEAD | grep -E '^(tree|parent)'"; git cat-file -p HEAD | grep -E '^(tree|parent)'
echo "\$ git log --graph --oneline --all"; git log --graph --oneline --all
}
main 2>&1 | scrub
