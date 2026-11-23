#!/bin/bash
# 用法: 01-what-stop-before-ref.sh <空的工作目录> <日志目录>
# 五条底层命令做完第 4 步、不做第 5 步就停下,看 git log 能不能看到第二次提交(模拟「命令只做到第 4 步」,不是真的断电)。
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

LOG="$LOGDIR/S05za-stop-before-ref.log"; : > "$LOG"
wr src/main.c "$MAIN_V2"
# step: 命令写进日志,输出也写进日志,同时把输出存进 $OUT 供后面取哈希
step() { printf '$ %s\n' "$1" >> "$LOG"; OUT=$(eval "$1" 2>&1); [ -z "$OUT" ] || printf '%s\n' "$OUT" >> "$LOG"; }
note "仓库已经做到第一次提交之后(HEAD = 5e79627);脚本已把 src/main.c 改成第二版"
note "===== 做前四步,不做第 5 步 ====="
step "git hash-object -w src/main.c"
HB=$OUT
step "git update-index --cacheinfo 100644,$HB,src/main.c"
step "git write-tree"
HT=$OUT
setdate 2026-11-21T10:05:00+08:00
step "GIT_AUTHOR_DATE=$GIT_AUTHOR_DATE GIT_COMMITTER_DATE=$GIT_COMMITTER_DATE git commit-tree $HT -p 5e79627c3727b78a3fa7acf0bb86864026214ae1 -m 'second commit'"
HC=$OUT
note "===== 停在这里:第 5 步(git update-ref)没有做 ====="
cmd "git log --oneline"
cmd "cat .git/HEAD"
cmd "cat .git/refs/heads/main"
note "新的 commit 对象在不在对象库里(哈希取自上面 commit-tree 的输出)"
cmd "git cat-file -t $HC"
cmd "git count-objects"
cmd "git status --short"
note "直接把这个哈希交给 git log"
cmd "git log --oneline $HC"
note "让 git 自己检查一遍仓库"
cmd "git fsck --no-progress"
note "===== 现在补上第 5 步 ====="
cmd "git update-ref refs/heads/main $HC"
cmd "git log --oneline"
cmd "git status --short"
cmd "git fsck --no-progress"
