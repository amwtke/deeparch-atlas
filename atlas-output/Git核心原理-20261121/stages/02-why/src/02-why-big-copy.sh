#!/bin/bash
# 用法: 02-why-big-copy.sh <仓库路径> <临时目录(不要放 tmpfs)> <日志目录> [版本=v2.6.12-rc2]
# 把一个版本整棵导出成普通目录,量文件数/字节数,并给 cp -R 计时 5 次。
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
[ $# -ge 3 ] || { echo "用法: $0 <仓库路径> <临时目录> <日志目录> [版本]" >&2; exit 2; }
REPO=$(cd "$1" && pwd) || exit 2
mkdir -p "$2" "$3"; SCR=$(cd "$2" && pwd); LOGDIR=$(cd "$3" && pwd)
REV=${4:-v2.6.12-rc2}
LOG="$LOGDIR/W1b-copy-2005.log"; : > "$LOG"
cd "$SCR"
rm -rf plain-v1 plain-copy
cmd "git --version; uname -sr"
mkdir plain-v1
timed_once "git -C $REPO archive $REV | tar -x -C $SCR/plain-v1"
cmd "find plain-v1 -type f | wc -l"
cmd "find plain-v1 -type f -printf '%s\\n' | awk '{s+=\$1} END{print s, \"bytes\"}'"
cmd "du -sk plain-v1"
note "cp -R plain-v1 plain-copy: 每次计时前删掉副本(删除不计时)"
note "uptime: $(uptime)"
note "热身 1 次(不记) + 记录 5 次,每行是 bash time 的 real/user/sys(秒)"
cp -R plain-v1 plain-copy; rm -rf plain-copy
printf '$ cp -R plain-v1 plain-copy\n' >> "$LOG"
for i in 1 2 3 4 5; do
  { time cp -R plain-v1 plain-copy; } 2>> "$LOG"
  [ $i -lt 5 ] && rm -rf plain-copy
done
cmd "find plain-copy -type f | wc -l"
cmd "du -sk plain-copy"
rm -rf plain-copy
note "已删除 plain-copy。下面两条量的是仓库本身(含全部历史)"
cmd "du -sk $REPO/.git"
cmd "git -C $REPO rev-list --count v2.6.12"
SZ=$(du -sk plain-v1 | cut -f1)
if [ "$SZ" -lt 307200 ]; then note "plain-v1 保留($SZ KB < 300 MB)"; else rm -rf plain-v1; note "plain-v1 已删除($SZ KB >= 300 MB)"; fi
