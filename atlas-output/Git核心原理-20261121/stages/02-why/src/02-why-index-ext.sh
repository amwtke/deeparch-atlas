#!/bin/bash
# 用法: 02-why-index-ext.sh <空的工作目录> <日志目录> <02-index-ext.py 的路径>
# 在小仓库里一步步走,每个时刻打出 index 的 TREE(cache tree)扩展和 git ls-files -s。
set -u
[ $# -eq 3 ] || { echo "用法: $0 <空的工作目录> <日志目录> <02-index-ext.py 的路径>" >&2; exit 2; }
WORK=$(cd "$1" && pwd) || exit 2
mkdir -p "$2"; LOGDIR=$(cd "$2" && pwd)
PARSER=$(cd "$(dirname "$3")" && pwd)/$(basename "$3")
[ -f "$PARSER" ] || { echo "找不到解析器: $PARSER" >&2; exit 2; }
[ -z "$(ls -A "$WORK")" ] || { echo "工作目录不是空的: $WORK" >&2; exit 2; }
if git -C "$WORK" rev-parse --git-dir >/dev/null 2>&1; then
  echo "工作目录在某个 git 仓库里,退出: $WORK" >&2; exit 2
fi

export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null GIT_CONFIG_NOSYSTEM=1
export LC_ALL=C TZ=Asia/Shanghai
export GIT_AUTHOR_NAME="Demo User" GIT_AUTHOR_EMAIL="demo@example.com"
export GIT_COMMITTER_NAME="Demo User" GIT_COMMITTER_EMAIL="demo@example.com"

LOG="$LOGDIR/W4f-index-tree-small.log"; : > "$LOG"
note() { printf '# %s\n' "$*" >> "$LOG"; }
cmd()  { printf '$ %s\n' "$*" >> "$LOG"; eval "$*" >> "$LOG" 2>&1; }
setdate() { export GIT_AUTHOR_DATE="$1" GIT_COMMITTER_DATE="$1"; }

README_TXT='# demo
A tiny repo for looking inside Git.
'
MAIN_V1='#include <stdio.h>

int main(void) {
    printf("hello\n");
    return 0;
}
'
MAIN_V2='#include <stdio.h>

int main(void) {
    printf("hello, git\n");
    return 0;
}
'
wr() { mkdir -p "$(dirname "$1")"; printf '%s' "$2" > "$1"; }
moment() {  # $1 = 标签
  note "===== $1 ====="
  cmd "python3 $PARSER .git/index"
  cmd "git ls-files -s"
}

cd "$WORK"
git init -q -b main demo; cd demo
cmd "git --version"
wr README.md "$README_TXT"
wr src/main.c "$MAIN_V1"
cmd "git add README.md src/main.c"
moment "(a) git add 之后,还没有任何提交"
setdate 2026-11-21T10:00:00+08:00
cmd "GIT_AUTHOR_DATE=$GIT_AUTHOR_DATE GIT_COMMITTER_DATE=$GIT_COMMITTER_DATE git commit -q -m 'first commit'"
cmd "git rev-parse HEAD 'HEAD^{tree}' HEAD:src"
moment "(b) 第一次提交之后"
wr src/main.c "$MAIN_V2"
moment "(c) 把 src/main.c 改成第二版之后,还没 git add"
cmd "git add src/main.c"
moment "(d) git add src/main.c 之后"
cd "$WORK"
cp -a demo demo-g      # (g) 用的第二份 (d) 状态
cd demo
cmd "git write-tree"
moment "(e) git write-tree 之后"
HT=$(git write-tree)
setdate 2026-11-21T10:05:00+08:00
PARENT=$(git rev-parse HEAD)
cmd "GIT_AUTHOR_DATE=$GIT_AUTHOR_DATE GIT_COMMITTER_DATE=$GIT_COMMITTER_DATE git commit-tree $HT -p $PARENT -m 'second commit'"
HC=$(GIT_AUTHOR_DATE=$GIT_AUTHOR_DATE GIT_COMMITTER_DATE=$GIT_COMMITTER_DATE git commit-tree $HT -p $PARENT -m 'second commit')
cmd "git update-ref refs/heads/main $HC"
cmd "git rev-parse HEAD"
note "预期的第二次提交哈希 30dd457270450d83b3a5e1e71daaa237cf80ac44"
moment "(f) commit-tree + update-ref 之后"

cd "$WORK/demo-g"
note "(g) 在另一份 (d) 状态的拷贝里(拷自 git add 之后、write-tree 之前),用普通 git commit"
cmd "git status --short"
cmd "python3 $PARSER .git/index"
cmd "GIT_AUTHOR_DATE=$GIT_AUTHOR_DATE GIT_COMMITTER_DATE=$GIT_COMMITTER_DATE git commit -q -m 'second commit'"
cmd "git rev-parse HEAD"
moment "(g) 普通 git commit 之后"
