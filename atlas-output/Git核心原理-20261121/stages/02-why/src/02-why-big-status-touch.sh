#!/bin/bash
# 用法: 02-why-big-status-touch.sh <仓库路径> <临时目录> <日志目录> [要观察的跟踪文件=drivers/net/e1000/e1000_main.c]
# touch 全部文件之后 git status 为什么有时连续几次都慢:带时间戳的三个对照实验。
set -u
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null GIT_CONFIG_NOSYSTEM=1
export LC_ALL=C TZ=Asia/Shanghai
export GIT_AUTHOR_NAME="Demo User" GIT_AUTHOR_EMAIL="demo@example.com"
export GIT_COMMITTER_NAME="Demo User" GIT_COMMITTER_EMAIL="demo@example.com"
TIMEFORMAT="%R real %U user %S sys"
note() { printf "# %s\n" "$*" >> "$LOG"; }
cmd()  { printf "\$ %s\n" "$*" >> "$LOG"; eval "$*" >> "$LOG" 2>&1; }
# timed N CMD: 先不记日志地热身一次,再记日志地跑 5 次(bash time,每次一行)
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
[ $# -ge 3 ] || { echo "用法: $0 <仓库路径> <临时目录> <日志目录> [要观察的跟踪文件=drivers/net/e1000/e1000_main.c]" >&2; exit 2; }
REPO=$(cd "$1" && pwd) || exit 2
mkdir -p "$2" "$3"; SCR=$(cd "$2" && pwd); LOGDIR=$(cd "$3" && pwd)
FILE=${4:-drivers/net/e1000/e1000_main.c}
LOG="$LOGDIR/W5a2-status-touch-2005.log"; : > "$LOG"
cd "$REPO"
note "仓库 $REPO, HEAD=$(git rev-parse --short HEAD), 观察的文件 $FILE"
note "uptime: $(uptime)"
cmd "git --version; uname -sr"
cmd "git version --build-options"
cmd "git config --get core.trustctime; echo \"exit=\$?\""
cmd "git config --get core.checkstat; echo \"exit=\$?\""
cmd "git status --short | wc -l"

stamps() { cmd "date +%H:%M:%S.%N"; cmd "stat -c '%y  .git/index' .git/index"; cmd "stat -c '%y  $FILE' $FILE"; }
run() {  # $1 = 标签
  note "--- $1 ---"
  stamps
  printf '$ git status --short | wc -l    # %s\n' "$1" >> "$LOG"
  { time git status --short | wc -l >> "$LOG" 2>&1; } 2>> "$LOG"
}
# 筛选逻辑与 02-why-big-status.sh 相同: 第一个双引号里的字符串当路径,排除绝对路径和 .git;成功 = 返回值不是 -1;排除 O_DIRECTORY
count_opens() {  # $1 = strace 输出文件
  T=$1
  cmd "awk '\$2 ~ /^(openat|open)\\(/ && \$0 !~ /unfinished/ && \$0 !~ /= -1 / && \$0 !~ /O_DIRECTORY/ { if (match(\$0, /\"[^\"]*\"/)) { p=substr(\$0,RSTART+1,RLENGTH-2); if (p !~ /^\\// && p !~ /^\\.git(\\/|\$)/) n++ } } END{print n+0, \"successful non-directory opens outside .git (relative paths)\"}' $T"
  cmd "awk '\$2 ~ /^(openat|open)\\(/ && \$0 !~ /unfinished/ && \$0 !~ /= -1 / && \$0 !~ /O_DIRECTORY/ { if (match(\$0, /\"[^\"]*\"/)) { p=substr(\$0,RSTART+1,RLENGTH-2); if (p !~ /^\\// && p !~ /^\\.git(\\/|\$)/) print p } }' $T | sort -u | wc -l    # distinct paths"
  cmd "grep -c 'unfinished' $T    # lines split by strace (return value unknown)"
  cmd "awk '\$2 ~ /^(openat|open)\\(/ && \$0 !~ /= -1 / && \$0 !~ /O_DIRECTORY/' $T | grep -c '\\.git/index'    # opens of .git/index (any form)"
}

note "################ Case 1: touch, 等 2 秒, 再连续 4 次 status ################"
cmd "git ls-files -z | xargs -0 touch"
cmd "sleep 2"
for n in 1st 2nd 3rd 4th; do run "case 1, $n"; done
stamps

note "################ Case 2: 先等 2 秒, touch, 立刻连续 4 次 status, 再等 2 秒, 再 3 次 ################"
cmd "sleep 2"
cmd "git ls-files -z | xargs -0 touch"
for n in 1st 2nd 3rd 4th; do run "case 2, $n"; done
cmd "sleep 2"
for n in 5th 6th 7th; do run "case 2, $n"; done
stamps

note "################ Case 3: 慢的和快的那次 status 各打开了多少文件 ################"
cmd "git ls-files -z | xargs -0 touch"
cmd "sleep 2"
for n in "first (after touch+sleep)" "second"; do
  note "--- case 3, $n ---"
  stamps
  printf '$ strace -f -o %s/tr3.txt -e trace=openat git status --short\n' "$SCR" >> "$LOG"
  { time strace -f -o "$SCR/tr3.txt" -e trace=openat git status --short >> "$LOG" 2>&1; } 2>> "$LOG"
  note "(上面的时间是 strace 下的,会比平常慢,只用来参考)"
  count_opens "$SCR/tr3.txt"
  stamps
done
rm -f "$SCR/tr3.txt"

note "################ 收尾 ################"
cmd "git status --short | wc -l"
cmd "git rev-parse HEAD"
