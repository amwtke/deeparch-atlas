#!/bin/bash
# 用法: 02-why-rcs-small.sh <空的工作目录> <日志目录>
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
export LOGNAME=demo USER=demo
MAIN_V3='#include <stdio.h>

int main(void) {
    printf("hello, rcs\n");
    return 0;
}
'

LOG="$LOGDIR/W2a-rcs-small.log"; : > "$LOG"
CI='ci -q -l -wdemo'

note "工具版本"
cmd "rcs --version | head -1"

note "步骤 1: 脚本写入 README.md 和 src/main.c(第一版);每个文件各自 check in,日期固定,作者固定为 demo"
wr README.md "$README_TXT"
wr src/main.c "$MAIN_V1"
cmd "$CI -d'2026-11-21 10:00:00 +08:00' -m'first commit' -t-'readme' README.md"
cmd "$CI -d'2026-11-21 10:00:00 +08:00' -m'first commit' -t-'main source' src/main.c"
cmd "find . -type f | sort"
cmd "cat src/main.c,v"

note "步骤 2: 脚本把 src/main.c 改成第二版,check in"
wr src/main.c "$MAIN_V2"
cmd "$CI -d'2026-11-21 10:05:00 +08:00' -m'second commit' src/main.c"
cmd "cat src/main.c,v"

note "步骤 3: 取出旧版和新版;每个文件各自的最新版本号"
cmd "co -q -p -r1.1 src/main.c"
cmd "co -q -p -r1.2 src/main.c"
cmd "rlog -h README.md"
cmd "rlog -h src/main.c"

note "步骤 4: 一次逻辑上的改动涉及两个文件: README.md 追加一行,src/main.c 的 printf 改成 hello, rcs"
printf 'Now greets RCS.\n' >> README.md
wr src/main.c "$MAIN_V3"
cmd "cat README.md"
cmd "cat src/main.c"
cmd "$CI -d'2026-11-21 10:10:00 +08:00' -m'greet rcs' README.md"
cmd "rlog -h README.md | grep -E '^head:'"
cmd "rlog -h src/main.c | grep -E '^head:'"
note "上面两行是这个人在两次 check in 之间被打断时的状态: README.md 已经是新的一版,src/main.c 还是旧的一版"
cmd "$CI -d'2026-11-21 10:11:00 +08:00' -m'greet rcs' src/main.c"
cmd "rlog -h README.md | grep -E '^head:'"
cmd "rlog -h src/main.c | grep -E '^head:'"

note "步骤 5: 给整个项目打一个版本名 V3"
cmd "sha1sum README.md,v src/main.c,v"
cmd "rcs -q -nV3: README.md,v src/main.c,v"
cmd "sha1sum README.md,v src/main.c,v"
cmd "rlog -h README.md"
cmd "rlog -h src/main.c"

note "步骤 6: 悄悄改动 src/main.c,v 里 1.1 那一版的内容: hello 变成 hellO,只改这一处"
cmd "cp src/main.c,v main.c,v.before"
cmd "grep -c '^    printf(\"hello\\\\n\");\$' src/main.c,v"
cmd "sed -i 's/^    printf(\"hello\\\\n\");\$/    printf(\"hellO\\\\n\");/' src/main.c,v"
cmd "diff main.c,v.before src/main.c,v; echo \"exit=\$?\""
cmd "co -q -p -r1.1 src/main.c; echo \"exit=\$?\""
cmd "rlog -h src/main.c > /dev/null; echo \"exit=\$?\""
