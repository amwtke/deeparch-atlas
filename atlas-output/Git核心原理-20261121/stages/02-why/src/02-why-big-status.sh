#!/bin/bash
# 用法: 02-why-big-status.sh <仓库路径> <临时目录> <日志目录> <02-index-ext.py 的路径> [要改的文件=drivers/net/e1000/e1000_main.c]
# 量 git status 的开销:计时、系统调用证据、对比全部哈希一遍,以及 touch 之后第一次 status。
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
[ $# -ge 4 ] || { echo "用法: $0 <仓库路径> <临时目录> <日志目录> <02-index-ext.py 的路径> [要改的文件]" >&2; exit 2; }
REPO=$(cd "$1" && pwd) || exit 2
mkdir -p "$2" "$3"; SCR=$(cd "$2" && pwd); LOGDIR=$(cd "$3" && pwd)
PARSER=$(cd "$(dirname "$4")" && pwd)/$(basename "$4")
FILE=${5:-drivers/net/e1000/e1000_main.c}
LOG="$LOGDIR/W5a-status-2005.log"; : > "$LOG"
cd "$REPO"
note "仓库 $REPO, HEAD=$(git rev-parse --short HEAD), 参数文件 $FILE"
note "说明: 没有清 page cache;所有计时都是文件缓存已热的状态。git status 默认会开多个线程并行 stat(preload-index)。"
cmd "git --version; strace -V | head -1; uname -sr; nproc"

note "===== 1. index 里有多少条、多大、记着什么扩展 ====="
cmd "git ls-files | wc -l"
cmd "ls -l .git/index"
cmd "python3 $PARSER --summary .git/index"

note "===== 2. git status --short 计时 ====="
cmd "git status --short | wc -l"
timed "git status --short | wc -l"

note "===== 3. 系统调用证据 ====="
note "3a. strace -f -c 汇总(strace 自己会让进程变慢,这里只看调用次数,不看时间)"
printf '$ strace -f -c -o %s/sc.txt git status --short\n' "$SCR" >> "$LOG"
strace -f -c -o "$SCR/sc.txt" git status --short >/dev/null 2>&1
cat "$SCR/sc.txt" >> "$LOG"
note "3b. strace -f 逐条记录: 只跟踪 openat,open,newfstatat,statx,lstat,stat,getdents64,read"
printf '$ strace -f -o %s/tr.txt -e trace=openat,open,newfstatat,statx,lstat,stat,getdents64,read git status --short\n' "$SCR" >> "$LOG"
strace -f -o "$SCR/tr.txt" -e trace=openat,open,newfstatat,statx,lstat,stat,getdents64,read git status --short >/dev/null 2>&1
T="$SCR/tr.txt"
note "跟踪记录共几行,线程/进程号有几个"
cmd "wc -l < $T"
cmd "awk '{print \$1}' $T | sort -u | wc -l"
note "筛选规则: 取每行第一个双引号里的字符串作路径;排除以 / 开头的绝对路径(系统文件,以及 git 自己用绝对路径访问的仓库根和 .git)和以 .git/ 开头或等于 .git 的路径;剩下的就是相对仓库根的工作区路径。多线程时 strace 把一次调用拆成 '<unfinished ...>' 和 'resumed' 两行,这里只数调用开始的那一行,所以每次调用只数一次。"
note "3c. 工作区路径上的 stat 类调用(newfstatat/statx/lstat/stat)的次数"
cmd "awk '\$2 ~ /^(newfstatat|statx|lstat|stat)\\(/ { if (match(\$0, /\"[^\"]*\"/)) { p=substr(\$0,RSTART+1,RLENGTH-2); if (p !~ /^\\// && p !~ /^\\.git(\\/|\$)/) n++ } } END{print n, \"stat-family calls on work-tree paths\"}' $T"
cmd "awk '\$2 ~ /^(newfstatat|statx|lstat|stat)\\(/ { if (match(\$0, /\"[^\"]*\"/)) { p=substr(\$0,RSTART+1,RLENGTH-2); if (p !~ /^\\// && p !~ /^\\.git(\\/|\$)/) print p } }' $T | sort -u | wc -l"
note "上一条是不重复的路径数;下一条是其中恰好是 index 里某个文件的路径数(与 git ls-files 取交集)"
cmd "awk '\$2 ~ /^(newfstatat|statx|lstat|stat)\\(/ { if (match(\$0, /\"[^\"]*\"/)) { p=substr(\$0,RSTART+1,RLENGTH-2); if (p !~ /^\\// && p !~ /^\\.git(\\/|\$)/) print p } }' $T | sort -u > $SCR/statted.txt; git ls-files | sort > $SCR/tracked.txt; comm -12 $SCR/statted.txt $SCR/tracked.txt | wc -l"
note "stat 类调用的返回值: 工作区路径上成功(= 0)和失败的次数(只统计没被拆成两行的调用)"
cmd "awk '\$2 ~ /^(newfstatat|statx|lstat|stat)\\(/ && \$0 !~ /unfinished/ { if (match(\$0, /\"[^\"]*\"/)) { p=substr(\$0,RSTART+1,RLENGTH-2); if (p !~ /^\\// && p !~ /^\\.git(\\/|\$)/) { if (\$0 ~ /= 0\$/) ok++; else bad++ } } } END{print ok+0, \"ok,\", bad+0, \"failed (complete lines only)\"}' $T"
note "3d. 工作区路径上的 openat/open: 调用开始的行数(含被拆成两行的),其中返回值已知的成功次数,按是否 O_DIRECTORY 分"
cmd "awk '\$2 ~ /^(openat|open)\\(/ { if (match(\$0, /\"[^\"]*\"/)) { p=substr(\$0,RSTART+1,RLENGTH-2); if (p !~ /^\\// && p !~ /^\\.git(\\/|\$)/) { all++; if (\$0 ~ /unfinished/) unf++; else if (\$0 ~ /= -1 /) fail++; else if (\$0 ~ /O_DIRECTORY/) dir++; else oth++ } } } END{print all+0, \"opens started on work-tree paths;\", dir+0, \"successful O_DIRECTORY;\", oth+0, \"successful other;\", fail+0, \"failed;\", unf+0, \"unfinished (return unknown)\"}' $T"
note "成功的、非 O_DIRECTORY 的 open(最多列 20 条;只列路径和标志)"
cmd "awk '\$2 ~ /^(openat|open)\\(/ && \$0 !~ /unfinished/ && \$0 !~ /= -1 / && \$0 !~ /O_DIRECTORY/ { if (match(\$0, /\"[^\"]*\"/)) { p=substr(\$0,RSTART+1,RLENGTH-2); if (p !~ /^\\// && p !~ /^\\.git(\\/|\$)/) print \$0 } }' $T | head -20"
cmd "awk '\$2 ~ /^(openat|open)\\(/ && \$0 !~ /unfinished/ && \$0 !~ /= -1 / && \$0 !~ /O_DIRECTORY/ { if (match(\$0, /\"[^\"]*\"/)) { p=substr(\$0,RSTART+1,RLENGTH-2); if (p !~ /^\\// && p !~ /^\\.git(\\/|\$)/) n++ } } END{print n+0, \"in total\"}' $T"
note "有没有任何 openat 打开了 index 里的跟踪文件(路径与 git ls-files 取交集,含失败的)"
cmd "awk '\$2 ~ /^(openat|open)\\(/ { if (match(\$0, /\"[^\"]*\"/)) { p=substr(\$0,RSTART+1,RLENGTH-2); if (p !~ /^\\// && p !~ /^\\.git(\\/|\$)/) print p } }' $T | sort -u > $SCR/opened.txt; comm -12 $SCR/opened.txt $SCR/tracked.txt | wc -l"
note "被 open 的工作区路径里,哪些目录(最多 10 条) / 一共几个不重复路径"
cmd "sort -u $SCR/opened.txt | head -10"
cmd "sort -u $SCR/opened.txt | wc -l"
note "3e. getdents64 调用次数(所有目录,含 .git 和系统目录) 和 read 调用次数"
cmd "grep -c ' getdents64(' $T"
cmd "grep -c ' read(' $T"
rm -f "$SCR/tr.txt" "$SCR/sc.txt" "$SCR/statted.txt" "$SCR/opened.txt" "$SCR/tracked.txt"

note "===== 4. 把每个跟踪文件都读一遍并算哈希要多久 ====="
git ls-files > "$SCR/list"
cmd "wc -l < $SCR/list"
timed "git hash-object --stdin-paths < $SCR/list > /dev/null"
timed "xargs -d '\\n' sha1sum < $SCR/list > /dev/null"

note "===== 5. 让每个文件都'可能变了': touch 全部,再连续跑三次 git status ====="
cmd "ls -l .git/index"
cmd "git ls-files -z | xargs -0 touch"
note "下面两条是完整时间戳(纳秒),用来对照 index 文件的修改时间和被 touch 的文件的修改时间"
cmd "stat -c '%y  %n' .git/index $FILE"
note "uptime: $(uptime)"
for n in 1st 2nd 3rd; do
  printf '$ git status --short | wc -l    # %s run after the touch\n' "$n" >> "$LOG"
  { time git status --short | wc -l >> "$LOG" 2>&1; } 2>> "$LOG"
  cmd "stat -c '%y  %n' .git/index $FILE"
done
cmd "ls -l .git/index"

note "===== 6. index 为一个文件记着什么,和文件系统里的 stat 对照 ====="
cmd "git ls-files --debug -- $FILE"
cmd "stat $FILE"
rm -f "$SCR/list"
