#!/bin/bash
# 用法: 01-what-moments.sh <空的工作目录> <日志目录>
# 把第 5 步拆成三个时刻,各打印一次 src/main.c 在三个区域里是哪一版。
set -u
[ $# -eq 2 ] || { echo "用法: $0 <空的工作目录> <日志目录>" >&2; exit 2; }
WORK=$(cd "$1" && pwd) || exit 2
mkdir -p "$2"; LOGDIR=$(cd "$2" && pwd)
[ -z "$(ls -A "$WORK")" ] || { echo "工作目录不是空的: $WORK" >&2; exit 2; }
if git -C "$WORK" rev-parse --git-dir >/dev/null 2>&1; then
  echo "工作目录在某个 git 仓库里,退出: $WORK" >&2; exit 2
fi

export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null GIT_CONFIG_NOSYSTEM=1
export LC_ALL=C TZ=Asia/Shanghai
export GIT_AUTHOR_NAME="Demo User" GIT_AUTHOR_EMAIL="demo@example.com"
export GIT_COMMITTER_NAME="Demo User" GIT_COMMITTER_EMAIL="demo@example.com"

TMPD=$(mktemp -d); trap 'rm -rf "$TMPD"' EXIT
cd "$WORK"

snap() {  # 每个 .git 文件: <路径> <内容 sha1>
  [ -d .git ] || return 0
  find .git -type f | sort | while IFS= read -r f; do
    printf '%s %s\n' "$f" "$(shasum -a 1 < "$f" | cut -d' ' -f1)"
  done
}
note() { printf '# %s\n' "$*" >> "$LOG"; }
cmd()  { printf '$ %s\n' "$*" >> "$LOG"; eval "$*" >> "$LOG" 2>&1; }
begin() { LOG="$LOGDIR/$1.log"; : > "$LOG"; { echo ". ."; snap; } > "$TMPD/before"; }
regions() {
  { echo ". ."; snap; } > "$TMPD/after"
  note "===== 三个区域现在的样子 ====="
  note "1. 工作目录(不含 .git)"
  cmd "find . -path ./.git -prune -o -type f -print | sort"
  note "2. index"
  cmd "git ls-files -s"
  note "HEAD 和 refs/heads 下每个分支文件的内容"
  cmd "cat .git/HEAD"
  cmd "find .git/refs/heads -type f | sort | xargs grep -H ''"
  note "3. .git 的变化"
  note "下面两个清单是脚本算的,不是 git 命令的输出:本步开始前和本步命令跑完后,各给 .git 下每个文件算一次 sha1;路径只在后者出现 = 新增"
  awk 'NR==FNR{a[$1]=$2;next} !($1 in a){print $1}' "$TMPD/before" "$TMPD/after" | sort > "$TMPD/new"
  if [ -s "$TMPD/new" ]; then cat "$TMPD/new" >> "$LOG"; else note "(没有)"; fi
  note "路径前后都在、但 sha1 不同 = 内容变了"
  awk 'NR==FNR{a[$1]=$2;next} ($1 in a)&&a[$1]!=$2{print $1}' "$TMPD/before" "$TMPD/after" | sort > "$TMPD/chg"
  if [ -s "$TMPD/chg" ]; then cat "$TMPD/chg" >> "$LOG"; else note "(没有)"; fi
  awk 'NR==FNR{b[$1]=1;next} !($1 in b){print $1}' "$TMPD/after" "$TMPD/before" | sort > "$TMPD/gone"
  if [ -s "$TMPD/gone" ]; then note "路径只在前者出现 = 消失"; cat "$TMPD/gone" >> "$LOG"; fi
}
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
UTIL_TXT='int add(int a, int b) {
    return a + b;
}
'
# 注意: 上面单引号里的 \n 是两个字符(反斜杠和 n),要原样写进 C 源码,所以用 printf '%s' 而不是 echo -e
wr() { mkdir -p "$(dirname "$1")"; printf '%s' "$2" > "$1"; }
objs() { find .git/objects -type f | sort | sed -E 's#^\.git/objects/([0-9a-f]{2})/#\1#' | grep -E '^[0-9a-f]{40}$'; }


# ---------- 先不写日志,把仓库做到第一次提交之后
LOG=/dev/null
git init -q -b main demo
cd demo
wr README.md "$README_TXT"
wr src/main.c "$MAIN_V1"
git add README.md src/main.c
setdate 2026-11-21T10:00:00+08:00
git commit -q -m 'first commit'
[ "$(git rev-parse HEAD)" = 5e79627c3727b78a3fa7acf0bb86864026214ae1 ] || { echo "HEAD 不是预期的 5e79627…: $(git rev-parse HEAD)" >&2; exit 1; }

LOG="$LOGDIR/S05x-moments.log"; : > "$LOG"
note "仓库已经做到第一次提交之后(HEAD = 5e79627),下面把第 5 步拆成三个时刻"
note "===== 时刻 1:main.c 改成第二版,还没 git add ====="
wr src/main.c "$MAIN_V2"
cmd "git status --short"
note "只算哈希,不写入对象库"
cmd "git hash-object src/main.c"
H2=$(git hash-object src/main.c)
note "index 里登记的 main.c"
cmd "git ls-files -s src/main.c"
note "main 指向的提交里的 main.c"
cmd "git ls-tree -r HEAD src/main.c"
note "对象库里有没有第二版的 blob(哈希取自上面 hash-object 的输出)"
cmd "git cat-file -t $H2"
cmd "git count-objects"
note "git diff 比的是工作目录和 index;git diff --cached 比的是 index 和 HEAD"
cmd "git diff --name-only"
cmd "git diff --cached --name-only"

note "===== 时刻 2:git add 之后,还没 git commit ====="
cmd "git add src/main.c"
cmd "git status --short"
cmd "git ls-files -s src/main.c"
cmd "git ls-tree -r HEAD src/main.c"
cmd "git cat-file -t $H2"
cmd "git count-objects"
cmd "cat .git/refs/heads/main"
cmd "git diff --name-only"
cmd "git diff --cached --name-only"

note "===== 时刻 3:git commit 之后 ====="
setdate 2026-11-21T10:05:00+08:00
cmd "GIT_AUTHOR_DATE=$GIT_AUTHOR_DATE GIT_COMMITTER_DATE=$GIT_COMMITTER_DATE git commit -q -m 'second commit'"
cmd "git status --short"
cmd "git ls-files -s src/main.c"
cmd "git ls-tree -r HEAD src/main.c"
cmd "git count-objects"
cmd "cat .git/refs/heads/main"
note "第一版的 blob 还在不在"
cmd "git cat-file -t 21c95519c0624784ddc4edbbd0057a6bf3db08a8"
cmd "git diff --name-only"
cmd "git diff --cached --name-only"
