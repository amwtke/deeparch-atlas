#!/bin/bash
# 用法: 02-why-big-cvs.sh <工作目录(必须在 .../lab/why-old/ 之下)> <日志目录> [源树=/home/lima.guest/lab/why-big/scr/plain-v1]
# 把 2005 年的内核源码树导入 CVS,再连续 5 次用 rtag -b 创建分支,看每次改了多少个 ,v 文件。
# 整个脚本包在 main 函数里并在开头把标准输入指向 /dev/null(脚本由 bash -s 从标准输入喂入,防止命令吃掉脚本)。
main() {
exec </dev/null
set -u
export LC_ALL=C TZ=Asia/Shanghai
TIMEFORMAT="%R real %U user %S sys"
note() { printf "# %s\n" "$*" >> "$LOG"; }
cmd()  { printf "\$ %s\n" "$*" >> "$LOG"; eval "$*" >> "$LOG" 2>&1; }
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
LOG="$LOGDIR/W2c-cvs-branch-2005.log"; : > "$LOG"
trap 'rm -rf "$W/root" "$W/root2" "$W/tree" "$W/marker"' EXIT
rm -rf "$W/root" "$W/root2" "$W/tree" "$W/marker"; mkdir -p "$W"
ROOT="$W/root"
note "CVS: 导入 $SRC,然后 rtag -b 创建分支 5 次。没有清 page cache;计时都是文件缓存已热的状态。"
cmd "uname -sr; nproc; cvs --version | sed -n 2p"
cmd "find $SRC -type f | wc -l; find $SRC ! -type f ! -type d | wc -l; du -sk $SRC"

note "===== 1. 导入 ====="
cmd "cp -R $SRC $W/tree; find $W/tree -type f | wc -l"
cd "$W/tree"
note "先用默认设置导入,看 cvs 是否漏文件(cvs 默认有一串忽略规则,如 *.o *.a core tags 等)"
cmd "cvs -d $ROOT init"
timed_once "cvs -Q -d $ROOT import -m 'import 2.6.12-rc2' linux vendor start"
N1=$(find "$ROOT/linux" -name '*,v' | wc -l)
note "默认导入后仓库里的 ,v 文件数: $N1(源树 17291 个文件)"
cmd "find $ROOT/linux -name '*,v' | wc -l"
if [ "$N1" -ne 17291 ]; then
  note "数量不等于 17291。找出被忽略的文件(前 15 个,按文件名)和是否因 cvs 默认忽略规则;改用 -I ! 关掉所有忽略规则重导入"
  find . -type f | sed 's#^\./##' | sort > "$W/src.list"
  (cd "$ROOT/linux" && find . -name '*,v' | sed 's#^\./##; s#,v$##' | sort) > "$W/imp.list"
  cmd "comm -23 $W/src.list $W/imp.list | head -15"
  cmd "comm -23 $W/src.list $W/imp.list | wc -l"
  rm -f "$W/src.list" "$W/imp.list"
  cmd "du -sk $ROOT"
  rm -rf "$ROOT"
  note "删掉第一个仓库,重新 init 并用 -I ! 导入"
  cmd "cvs -d $ROOT init"
  timed_once "cvs -Q -d $ROOT import -I ! -m 'import 2.6.12-rc2' linux vendor start"
  note "(这是第二次导入;第一次的时间见上)"
fi
cmd "find $ROOT/linux -name '*,v' | wc -l"
cmd "find $ROOT/linux -type f ! -name '*,v' | wc -l"
cmd "du -sk $ROOT"
cmd "head -15 $ROOT/linux/kernel/sched.c,v"
cd "$W"

note "===== 2. rtag -b 创建分支 5 次 ====="
for n in 1 2 3 4 5; do
  note "--- feature$n ---"
  rm -f "$W/marker"; touch "$W/marker"; sleep 1
  cmd "du -sk $ROOT"
  note "uptime: $(uptime)"
  printf '$ cvs -Q -d %s rtag -b feature%s linux\n' "$ROOT" "$n" >> "$LOG"
  { time cvs -Q -d "$ROOT" rtag -b "feature$n" linux >> "$LOG" 2>&1; } 2>> "$LOG"
  cmd "find $ROOT/linux -name '*,v' | wc -l"
  cmd "find $ROOT/linux -name '*,v' -newer $W/marker | wc -l"
  cmd "du -sk $ROOT"
  if [ $n -eq 1 ]; then
    cmd "grep -c 'feature1:' $ROOT/linux/kernel/sched.c,v"
    cmd "sed -n '/^symbols/,\$p' $ROOT/linux/kernel/sched.c,v | head -12"
    cmd "grep -rl 'feature1:' $ROOT/linux --include='*,v' | wc -l"
  fi
done
cmd "sed -n '/^symbols/,\$p' $ROOT/linux/kernel/sched.c,v | head -12"
cmd "ls -l $ROOT/linux/kernel/sched.c,v"

note "===== 3. Git 的对照 ====="
note "Git 创建分支的数字见 W5c-branch-switch-2005.log(同一棵 2005 年的树,git branch 只写一个 41 字节的文件)。这里没有对 k2005 做任何操作。"

note "===== 4. 清理 ====="
cd "$W"/..
cmd "rm -rf $W/root $W/tree $W/marker; echo removed"
cmd "df -h /home/lima.guest | tail -1"
}
main "$@"; exit $?
