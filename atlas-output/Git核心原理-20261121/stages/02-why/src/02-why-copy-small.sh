#!/bin/bash
# 用法: 02-why-copy-small.sh <空的工作目录> <日志目录>
set -u
[ $# -eq 2 ] || { echo "用法: $0 <空的工作目录> <日志目录>" >&2; exit 2; }
WORK=$(cd "$1" && pwd) || exit 2
mkdir -p "$2"; LOGDIR=$(cd "$2" && pwd)
[ -z "$(ls -A "$WORK")" ] || { echo "工作目录不是空的: $WORK" >&2; exit 2; }
export LC_ALL=C TZ=Asia/Shanghai
cd "$WORK"

note() { printf '# %s\n' "$*" >> "$LOG"; }
cmd()  { printf '$ %s\n' "$*" >> "$LOG"; eval "$*" >> "$LOG" 2>&1; }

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

LOG="$LOGDIR/W1a-copy-small.log"; : > "$LOG"

note "步骤 1: 脚本写入 proj/README.md 和 proj/src/main.c(第一版),然后复制成 proj-v1"
cmd "mkdir proj"
wr proj/README.md "$README_TXT"
wr proj/src/main.c "$MAIN_V1"
cmd "cp -R proj proj-v1"

note "步骤 2: 脚本把 proj/src/main.c 改成第二版,然后复制成 proj-v2"
wr proj/src/main.c "$MAIN_V2"
cmd "cp -R proj proj-v2"

note "步骤 3: 脚本把 proj-v2 复制成 proj-feature(当作分支),并往里写入 src/util.c"
cmd "cp -R proj-v2 proj-feature"
wr proj-feature/src/util.c "$UTIL_TXT"

note "步骤 4: 目录、文件、字节数"
cmd "ls"
cmd "find proj-v1 proj-v2 proj-feature -type f | sort"
cmd "find proj-v1 proj-v2 proj-feature -type f -printf '%s %p\n' | sort -k2"
cmd "find proj-v1 proj-v2 proj-feature -type f -printf '%s %p\n' | awk '{s+=\$1} END {print s, \"bytes total in\", NR, \"files\"}'"

note "步骤 5: 重复的内容"
cmd "find proj-v1 proj-v2 proj-feature -type f -exec sha1sum {} + | sort"
cmd "find proj-v1 proj-v2 proj-feature -type f -exec sha1sum {} + | sort | awk '{print \$1}' | sort | uniq -c"

note "步骤 6: 差异"
cmd "diff -r proj-v1 proj-v2; echo \"exit=\$?\""
cmd "diff -rq proj-v2 proj-feature; echo \"exit=\$?\""

note "步骤 7: 每个副本里留下了什么"
cmd "ls -R proj-v1"
cmd "find proj-v1 proj-v2 proj-feature -maxdepth 1"
note "上面任何一个副本里,都没有文件记录: 是谁做的、什么时候做的、是从哪个副本复制来的"

note "步骤 8: 悄悄改一个字节"
cmd "sed -i 's/hello/hellO/' proj-v1/src/main.c"
cmd "cat proj-v1/src/main.c"
cmd "diff -rq proj-v1 proj-v2; echo \"exit=\$?\""
note "没有任何东西告诉你 proj-v1 已经不是它被复制时的样子"
