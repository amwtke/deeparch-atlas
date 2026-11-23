#!/bin/bash
# 用法: 01-what-plumbing.sh <空的工作目录> <日志目录>
# 不用 git add 和 git commit,改用五条底层命令重做第 5 步,每条之后列出 .git 里新增和内容变了的文件。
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

# obs: 在被观察的命令之前取快照,命令之后再取一次,把新增和内容变了的文件写进日志
obs() {
  { echo ". ."; snap; } > "$TMPD/before"
  printf '$ %s\n' "$1" >> "$LOG"
  OUT=$(eval "$1" 2>&1)
  [ -z "$OUT" ] || printf '%s\n' "$OUT" >> "$LOG"
  { echo ". ."; snap; } > "$TMPD/after"
  note ".git 里新增的文件(脚本前后对比算出来的,不是 git 的输出)"
  awk 'NR==FNR{a[$1]=$2;next} !($1 in a){print $1}' "$TMPD/before" "$TMPD/after" | sort > "$TMPD/new"
  if [ -s "$TMPD/new" ]; then cat "$TMPD/new" >> "$LOG"; else note "(没有)"; fi
  note ".git 里内容变了的文件"
  awk 'NR==FNR{a[$1]=$2;next} ($1 in a)&&a[$1]!=$2{print $1}' "$TMPD/before" "$TMPD/after" | sort > "$TMPD/chg"
  if [ -s "$TMPD/chg" ]; then cat "$TMPD/chg" >> "$LOG"; else note "(没有)"; fi
}

LOG="$LOGDIR/S05z-plumbing.log"; : > "$LOG"
wr src/main.c "$MAIN_V2"
note "仓库已经做到第一次提交之后(HEAD = 5e79627);脚本已把 src/main.c 改成第二版"
note "下面不用 git add 和 git commit,改用五条底层命令;每条之后列出 .git 里新增和变了的文件"
cmd "git status --short"
cmd "git count-objects"

note "===== 第 1 步:把文件内容存成 blob ====="
obs "git hash-object -w src/main.c"
HB=$OUT
cmd "git ls-files -s src/main.c"
cmd "git count-objects"

note "===== 第 2 步:在 index 里把 src/main.c 这一行改成新 blob 的哈希 ====="
obs "git update-index --cacheinfo 100644,$HB,src/main.c"
cmd "git ls-files -s src/main.c"
cmd "git count-objects"

note "===== 第 3 步:按 index 生成 tree ====="
obs "git write-tree"
HT=$OUT
cmd "git count-objects"

note "===== 第 4 步:生成 commit 对象(tree 用第 3 步的输出,parent 是第一次提交) ====="
setdate 2026-11-21T10:05:00+08:00
obs "GIT_AUTHOR_DATE=$GIT_AUTHOR_DATE GIT_COMMITTER_DATE=$GIT_COMMITTER_DATE git commit-tree $HT -p 5e79627c3727b78a3fa7acf0bb86864026214ae1 -m 'second commit'"
HC=$OUT
cmd "git count-objects"
cmd "cat .git/refs/heads/main"

note "===== 第 5 步:把 main 改成指向新提交 ====="
obs "git update-ref refs/heads/main $HC"
cmd "cat .git/refs/heads/main"
cmd "git count-objects"

note "===== 做完之后 ====="
cmd "git status --short"
cmd "git log --oneline"
cmd "git cat-file -p HEAD"
cmd "git ls-tree -r HEAD"
