#!/bin/bash
# 用法: 01-what-demo.sh <空的工作目录> <日志目录>
# 在一个全新的小仓库里走完 11 步,每步一个日志文件,并在每步末尾打出三个区域的内容。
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

# ---------- S00
begin S00-env
cmd "git --version"
cmd "uname -sr"

# ---------- S01
begin S01-init
cmd "git init -q -b main demo"
cd demo
note "(上一行之后脚本进入了 demo 目录;之后所有命令都在 demo 里,用相对路径)"
cmd "find .git | sort"
cmd "cat .git/HEAD"
regions

# ---------- S02
begin S02-write
note "脚本把 README.md 和 src/main.c(第一版)写进工作目录;下面的 cat 和 wc 是真实命令"
wr README.md "$README_TXT"
wr src/main.c "$MAIN_V1"
cmd "cat README.md"
cmd "cat src/main.c"
cmd "wc -c README.md src/main.c"
cmd "git status --short"
regions

# ---------- S03
begin S03-add
cmd "git add README.md src/main.c"
H=$(objs)
for h in $H; do
  cmd "git cat-file -t $h"
  cmd "git cat-file -s $h"
  cmd "git cat-file -p $h"
done
h1=$(echo "$H" | head -1)
f=".git/objects/${h1:0:2}/${h1:2}"
cmd "file $f"
cmd "wc -c $f"
regions

# ---------- S04
begin S04-commit1
setdate 2026-11-21T10:00:00+08:00
cmd "GIT_AUTHOR_DATE=$GIT_AUTHOR_DATE GIT_COMMITTER_DATE=$GIT_COMMITTER_DATE git commit -q -m 'first commit'"
cmd "cat .git/refs/heads/main"
cmd "wc -c .git/refs/heads/main"
cmd "git cat-file -p HEAD"
cmd "git cat-file -p 'HEAD^{tree}'"
t=$(git rev-parse HEAD:src)
note "下一条里的哈希,是上一条输出里 src 那一行的哈希"
cmd "git cat-file -p $t"
cmd "git count-objects -v"
regions

# ---------- S05
begin S05-commit2
note "脚本把 src/main.c 改成第二版(只改了 printf 那一行)"
wr src/main.c "$MAIN_V2"
cmd "cat src/main.c"
cmd "wc -c src/main.c"
cmd "git status --short"
cmd "git add src/main.c"
setdate 2026-11-21T10:05:00+08:00
cmd "GIT_AUTHOR_DATE=$GIT_AUTHOR_DATE GIT_COMMITTER_DATE=$GIT_COMMITTER_DATE git commit -q -m 'second commit'"
cmd "git cat-file -p HEAD"
cmd "git cat-file -p 'HEAD^{tree}'"
t=$(git rev-parse HEAD:src)
note "下一条里的哈希,是上一条输出里 src 那一行的哈希"
cmd "git cat-file -p $t"
cmd "git cat-file -p 'HEAD~1^{tree}'"
cmd "git count-objects -v"
regions

# ---------- S06
begin S06-branch
cmd "git branch feature"
cmd "cat .git/refs/heads/feature"
cmd "cat .git/refs/heads/main"
cmd "wc -c .git/refs/heads/feature"
cmd "cat .git/HEAD"
cmd "git count-objects -v"
regions

# ---------- S07
begin S07-switch-feature
cmd "git switch feature"
cmd "cat .git/HEAD"
cmd "git status --short --branch"
regions

# ---------- S08
begin S08-commit3
note "脚本写入 src/util.c"
wr src/util.c "$UTIL_TXT"
cmd "cat src/util.c"
cmd "wc -c src/util.c"
cmd "git add src/util.c"
setdate 2026-11-21T10:10:00+08:00
cmd "GIT_AUTHOR_DATE=$GIT_AUTHOR_DATE GIT_COMMITTER_DATE=$GIT_COMMITTER_DATE git commit -q -m 'add util'"
cmd "cat .git/refs/heads/feature"
cmd "cat .git/refs/heads/main"
cmd "git cat-file -p HEAD"
cmd "git cat-file -p 'HEAD^{tree}'"
t=$(git rev-parse HEAD:src)
note "下一条里的哈希,是上一条输出里 src 那一行的哈希"
cmd "git cat-file -p $t"
cmd "git count-objects -v"
regions

# ---------- S09
begin S09-switch-main
cmd "git switch main"
cmd "cat .git/HEAD"
cmd "ls src"
cmd "git status --short --branch"
regions

# ---------- S10
begin S10-switch-back
cmd "git switch feature"
cmd "cat .git/HEAD"
cmd "ls src"
cmd "cat src/util.c"
regions

# ---------- S11
begin S11-final
cmd "git log --oneline --graph --all"
cmd "git count-objects -v"
cmd "find .git/objects -type f | sort"
cmd "git cat-file --batch-check --batch-all-objects"
note "上一条是 <哈希> <类型> <大小>;下面是每个对象文件在磁盘上的字节数(最后一行 total 是 wc 算的总和)"
cmd "find .git/objects -type f | sort | xargs wc -c"
regions
