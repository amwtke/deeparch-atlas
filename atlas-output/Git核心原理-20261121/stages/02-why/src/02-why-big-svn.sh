#!/bin/bash
# 用法: 02-why-big-svn.sh <工作目录(必须在 .../lab/why-old/ 之下)> <日志目录> [源树=/home/lima.guest/lab/why-big/scr/plain-v1]
# Subversion 用 svnserve(127.0.0.1:3692,匿名可写)处理同一棵 2005 年内核树: 导入、服务器端分支 5 次、检出、status、switch。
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
LOG="$LOGDIR/W3b-svn-2005.log"; : > "$LOG"
PID="$W/svnserve.pid"
cleanup() {
  [ -f "$PID" ] && kill "$(cat "$PID")" 2>/dev/null
  rm -rf "$W/big" "$W/wc" "$W/marker" "$W/cfg" "$PID"
}
trap cleanup EXIT
rm -rf "$W/big" "$W/wc" "$W/marker" "$W/cfg" "$PID"; mkdir -p "$W"
URL=svn://127.0.0.1:3692/big
SVN="svn --non-interactive --config-dir $W/cfg"
note "Subversion: 导入 $SRC。没有清 page cache;计时都是文件缓存已热的状态。所有 svn 命令都带 --non-interactive 和独立的 --config-dir(不用用户配置)。"
cmd "uname -sr; nproc; svn --version | head -1; svnserve --version | head -1"
cmd "find $SRC -type f | wc -l; du -sk $SRC"

note "===== 1. 建库、启动服务器 ====="
cmd "svnadmin create $W/big"
cmd "cat $W/big/db/format; cat $W/big/format"
cat > "$W/big/conf/svnserve.conf" <<CONF
[general]
anon-access = write
auth-access = write
CONF
cmd "grep -v '^#' $W/big/conf/svnserve.conf | grep -v '^\$'"
svnserve -d -r "$W" --listen-host 127.0.0.1 --listen-port 3692 --pid-file "$PID"
sleep 1
note "svnserve 已启动 (pid $(cat "$PID" 2>/dev/null)),根目录 $W,监听 127.0.0.1:3692"
cmd "$SVN mkdir -q $URL/branches -m 'branches dir'"
cmd "svnlook youngest $W/big"

note "===== 2. 导入 ====="
if svn import --help | grep -q -- --no-auto-props; then AP="--no-auto-props"; note "这个 svn 版本有 --no-auto-props,导入时使用"; else AP=""; note "这个 svn 版本没有 --no-auto-props"; fi
timed_once "$SVN import -q --no-ignore $AP $SRC $URL/trunk -m 'import 2.6.12-rc2'"
note "完整性: svn list 列出的文件数(不含目录)对比源树 17291"
cmd "$SVN list -R $URL/trunk | grep -vc '/\$'"
cmd "$SVN list -R $URL/trunk | grep -c '/\$'"
cmd "du -sk $W/big"
cmd "du -sb $W/big"
cmd "svnlook youngest $W/big"

note "===== 3. 服务器端 svn copy 创建分支 5 次 ====="
for n in 1 2 3 4 5; do
  note "--- b$n ---"
  cmd "du -sk $W/big; du -sb $W/big"
  timed_once "$SVN copy -q $URL/trunk $URL/branches/b$n -m 'branch b$n'"
  cmd "du -sk $W/big; du -sb $W/big"
  if [ $n -eq 1 ]; then
    cmd "$SVN log -v -r HEAD $URL"
    Y=$(svnlook youngest "$W/big")
    cmd "find $W/big/db/revs -type f -name $Y"
    cmd "ls -l \$(find $W/big/db/revs -type f -name $Y)"
  fi
done
cmd "$SVN list $URL/branches"
cmd "svnlook youngest $W/big"

note "===== 4. 检出 ====="
cd "$W"
timed_once "$SVN checkout -q $URL/trunk wc"
cmd "find wc -path '*/.svn' -prune -o -type f -print | wc -l"
cmd "du -sk wc"
cmd "du -sk wc/.svn"
cmd "ls wc/.svn; ls wc/.svn/pristine | head -3; find wc/.svn/pristine -type f | wc -l"
cmd "du -sb wc; du -sb wc/.svn"

note "===== 5. 没有任何改动时的 svn status ====="
cd "$W/wc"
cmd "$SVN status | wc -l"
timed "$SVN status | wc -l"

note "===== 6. 在内容完全相同的两个分支之间 switch,5 个来回,每一段单独计时 ====="
note "svn switch -q ^/branches/b1(trunk -> b1)与 svn switch -q ^/trunk(b1 -> trunk)。b1 是 trunk 的拷贝,内容相同。第 1 来回的去程之后用标记文件法数工作区里 mtime 变了的文件(排除 .svn)"
for n in 1 2 3 4 5; do
  if [ $n -eq 1 ]; then rm -f "$W/marker"; touch "$W/marker"; sleep 1; fi
  printf '$ %s switch -q ^/branches/b1    # round %s, leg 1\n' "$SVN" "$n" >> "$LOG"
  note "uptime: $(uptime)"
  { time $SVN switch -q ^/branches/b1 >> "$LOG" 2>&1; } 2>> "$LOG"
  if [ $n -eq 1 ]; then
    cmd "find . -path ./.svn -prune -o -type f -newer $W/marker -print | wc -l"
    cmd "$SVN info --show-item relative-url"
    rm -f "$W/marker"; touch "$W/marker"; sleep 1
  fi
  printf '$ %s switch -q ^/trunk    # round %s, leg 2\n' "$SVN" "$n" >> "$LOG"
  { time $SVN switch -q ^/trunk >> "$LOG" 2>&1; } 2>> "$LOG"
  if [ $n -eq 1 ]; then
    note "第 1 来回的回程之后(标记在去程之后重新打的),mtime 变了的文件数:"
    cmd "find . -path ./.svn -prune -o -type f -newer $W/marker -print | wc -l"
    cmd "$SVN info --show-item relative-url"
  fi
done
cmd "$SVN status | wc -l"

note "===== 7. 清理 ====="
cd "$W"/..
kill "$(cat "$PID")" 2>/dev/null; sleep 1
cmd "rm -rf $W/big $W/wc $W/marker $W/cfg; echo removed"
cmd "pgrep -c svnserve"
cmd "df -h /home/lima.guest | tail -1"
}
main "$@"; exit $?
