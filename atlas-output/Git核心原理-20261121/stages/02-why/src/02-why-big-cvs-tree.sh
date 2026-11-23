#!/bin/bash
# 用法: 02-why-big-cvs-tree.sh <工作目录(必须在 .../lab/why-old/ 之下)> <日志目录> [源树=/home/lima.guest/lab/why-big/scr/plain-v1]
# CVS 的历史按文件存。量整棵树层面的问题: 两个只差一个文件的版本之间 rdiff、整棵树按标签检出、在已有工作副本里 update 来回切。
# 整个脚本包在 main 函数里并在开头把标准输入指向 /dev/null(脚本由 bash -s 从标准输入喂入,防止命令吃掉脚本)。
main() {
exec </dev/null
set -u
export LC_ALL=C TZ=Asia/Shanghai
TIMEFORMAT="%R real %U user %S sys"
note() { printf "# %s\n" "$*" >> "$LOG"; }
cmd()  { printf "\$ %s\n" "$*" >> "$LOG"; eval "$*" >> "$LOG" 2>&1; }
# timed CMD: 先不记日志地热身一次,再记日志地跑 5 次(bash time,每次一行)
timed() {
  printf "\$ %s\n" "$1" >> "$LOG"
  note "uptime: $(uptime)"
  note "热身 1 次(不记) + 记录 5 次,每行是 bash time 的 real/user/sys(秒)"
  eval "$1" >/dev/null 2>&1
  for i in 1 2 3 4 5; do { time eval "$1" >/dev/null 2>&1; } 2>> "$LOG"; done
}
# timed_once CMD: 只跑一次并计时,命令输出照常记入日志
timed_once() {
  printf "\$ %s\n" "$1" >> "$LOG"
  note "uptime: $(uptime)"
  { time eval "$1" >> "$LOG" 2>&1; } 2>> "$LOG"
}
[ $# -ge 2 ] || { echo "用法: $0 <工作目录> <日志目录> [源树]" >&2; return 2; }
mkdir -p "$1" "$2"; W=$(cd "$1" && pwd); LOGDIR=$(cd "$2" && pwd)
case "$W" in */lab/why-old/*) ;; *) echo "工作目录必须在 */lab/why-old/ 之下" >&2; return 2;; esac
SRC=${3:-/home/lima.guest/lab/why-big/scr/plain-v1}
LOG="$LOGDIR/W2d-cvs-tree-ops-2005.log"; : > "$LOG"
cleanup() { rm -rf "$W/root" "$W/tree" "$W/wc" "$W/co-v1" "$W/marker" "$W/strace.txt"; }
trap cleanup EXIT
cleanup; mkdir -p "$W"
ROOT="$W/root"
F=drivers/net/e1000/e1000_main.c
note "CVS 整棵树层面的操作。没有清 page cache;计时都是文件缓存已热的状态。"
cmd "uname -sr; nproc; cvs --version | sed -n 2p; strace -V | head -1"

note "===== 1. 导入并打标签 v1 ====="
cmd "cp -R $SRC $W/tree; find $W/tree -type f | wc -l"
cd "$W/tree"
cmd "cvs -d $ROOT init"
timed_once "cvs -Q -d $ROOT import -I ! -m 'import 2.6.12-rc2' linux vendor start"
cmd "find $ROOT/linux -name '*,v' | wc -l"
cmd "du -sk $ROOT"
cd "$W"; rm -rf "$W/tree"
timed_once "cvs -Q -d $ROOT rtag v1 linux"

note "===== 2. 检出工作副本,改一个文件,提交,打标签 v2 ====="
timed_once "cvs -Q -d $ROOT checkout -d wc linux"
cmd "find wc -path '*/CVS' -prune -o -type f -print | wc -l"
cmd "du -sk wc"
cd "$W/wc"
cmd "echo '/* one-line change */' >> $F; tail -2 $F"
timed_once "cvs -Q commit -m 'one-line change' $F"
cmd "cvs status $F | head -8"
cd "$W"
timed_once "cvs -Q -d $ROOT rtag v2 linux"

note "===== 3. 哪些文件在 v1 和 v2 之间不同: rdiff -s ====="
note "第一次运行的输出(完整)"
cmd "cvs -Q -d $ROOT rdiff -s -r v1 -r v2 linux"
note "下面是 5 次计时,输出只数行数(| wc -l)"
timed "cvs -Q -d $ROOT rdiff -s -r v1 -r v2 linux | wc -l"
note "各次运行输出的行数:"
cmd "cvs -Q -d $ROOT rdiff -s -r v1 -r v2 linux | wc -l"

note "===== 4. rdiff 读了多少个历史文件: strace -f -e trace=openat ====="
printf '$ strace -f -o %s/strace.txt -e trace=openat cvs -Q -d %s rdiff -s -r v1 -r v2 linux\n' "$W" "$ROOT" >> "$LOG"
strace -f -o "$W/strace.txt" -e trace=openat cvs -Q -d "$ROOT" rdiff -s -r v1 -r v2 linux >> "$LOG" 2>&1
T="$W/strace.txt"
note "筛选规则: 取每行第一个双引号里的路径;路径以 ,v 结尾;排除被拆成 <unfinished ...> 的行(没有返回值);成功 = 返回值不是 -1"
cmd "wc -l < $T"
cmd "awk '/openat\\(/ && !/unfinished/ && !/= -1 / { if (match(\$0, /\"[^\"]*,v\"/)) n++ } END{print n+0, \"successful opens of paths ending in ,v\"}' $T"
cmd "awk '/openat\\(/ && !/unfinished/ && !/= -1 / { if (match(\$0, /\"[^\"]*,v\"/)) print substr(\$0,RSTART+1,RLENGTH-2) }' $T | sort -u | wc -l"
cmd "awk '/openat\\(/ && !/unfinished/ && /= -1 / { if (match(\$0, /\"[^\"]*,v\"/)) n++ } END{print n+0, \"failed opens of paths ending in ,v\"}' $T"
cmd "grep -c unfinished $T"
cmd "awk '/openat\\(/ && !/unfinished/ && !/= -1 / { if (match(\$0, /\"[^\"]*,v\"/)) print substr(\$0,RSTART+1,RLENGTH-2) }' $T | sort | uniq -c | awk '{print \$1}' | sort | uniq -c"
rm -f "$T"

note "===== 5. 按标签 v1 检出整棵树 ====="
note "每次运行前删除上一次的目录(删除不计时)。3 次,每次都记日志"
for n in 1 2 3; do
  rm -rf "$W/co-v1"
  timed_once "cvs -Q -d $ROOT checkout -r v1 -d co-v1 linux"
  if [ $n -eq 1 ]; then
    cmd "find co-v1 -path '*/CVS' -prune -o -type f -print | wc -l"
    cmd "du -sk co-v1"
    cmd "tail -1 co-v1/$F"
  fi
done
rm -rf "$W/co-v1"

note "===== 6. 在已有工作副本里 update 来回切 v1 和 v2 ====="
note "wc 当前是 HEAD(= v2)。3 个来回,每一段单独计时。第 1 来回的去程之后用标记文件法数 CVS/ 以外 mtime 变了的文件。"
cd "$W/wc"
for n in 1 2 3; do
  if [ $n -eq 1 ]; then rm -f "$W/marker"; touch "$W/marker"; sleep 1; fi
  note "round $n, leg 1: update -r v1"
  timed_once "cvs -Q update -r v1"
  if [ $n -eq 1 ]; then
    cmd "find . -path '*/CVS' -prune -o -type f -newer $W/marker -print"
    cmd "tail -1 $F"
    rm -f "$W/marker"; touch "$W/marker"; sleep 1
  fi
  note "round $n, leg 2: update -r v2"
  timed_once "cvs -Q update -r v2"
  if [ $n -eq 1 ]; then
    note "第 1 来回的回程之后(标记在去程之后重新打的),mtime 变了的文件:"
    cmd "find . -path '*/CVS' -prune -o -type f -newer $W/marker -print"
    cmd "tail -1 $F"
  fi
done

note "===== 对照 ====="
note "Git 的对照数字见 W5c-branch-switch-2005.log: 差一个文件的近对, diff-tree 0.001 s, switch 0.010 s, 写 1 个文件, 1076 个目录里 3 个哈希不同。这里没有对 k2005 做任何操作。"

note "===== 7. 清理 ====="
cd "$W"/..
cmd "rm -rf $W/root $W/tree $W/wc $W/co-v1 $W/marker; echo removed"
cmd "df -h /home/lima.guest | tail -1"
}
main "$@"; exit $?
