#!/bin/bash
# 用法: 02-why-big-rcs.sh <工作目录(必须在 .../lab/why-old/ 之下)> <日志目录> [源树=/home/lima.guest/lab/why-big/scr/plain-v1]
# 同一个文件(kernel/sched.c)的 2000 个版本,分别放进 RCS(存差异)和 Git(2000 个提交),量取回旧版本的时间。
# 整个脚本包在 main 函数里并在开头把标准输入指向 /dev/null:脚本是通过 bash -s 从标准输入喂进来的,防止任何命令把脚本后半截吃掉。
main() {
exec </dev/null
set -u
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null GIT_CONFIG_NOSYSTEM=1
export LC_ALL=C TZ=Asia/Shanghai
export GIT_AUTHOR_NAME="Demo User" GIT_AUTHOR_EMAIL="demo@example.com"
export GIT_COMMITTER_NAME="Demo User" GIT_COMMITTER_EMAIL="demo@example.com"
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
LOG="$LOGDIR/W2b-rcs-old-revision.log"; : > "$LOG"
trap 'rm -rf "$W/vers" "$W/rcs" "$W/git"' EXIT
rm -rf "$W/vers" "$W/rcs" "$W/git"; mkdir -p "$W/vers" "$W/rcs/RCS" "$W/git"
BASE=1104537600   # 2005-01-01 00:00:00 UTC
NS="1 500 1000 1500 2000"

note "RCS vs Git: 同一个文件的 2000 个版本。源 $SRC/kernel/sched.c"
note "说明: 没有清 page cache;所有计时都是文件缓存已热的状态。"
cmd "uname -sr; nproc; rcs --version | head -1; git --version"
note "===== 0. 生成 2000 个版本 ====="
note "生成方法: v0 = 源文件;第 i 版 = 第 i-1 版,在第 k 行之后插入一行 '/* rev i */',k = (i*37 mod T)+1,T = 第 i-1 版的行数(k>T 时取 T)。命令: awk -v k=\$k -v t=\"/* rev \$i */\" '{print} NR==k{print t}' vers/\$((i-1)) > vers/\$i"
cp "$SRC/kernel/sched.c" "$W/vers/0"
cd "$W"
cmd "wc -l vers/0; stat -c '%s bytes' vers/0"
note "uptime: $(uptime)"
GEN='for i in $(seq 1 2000); do T=$(wc -l < vers/$((i-1))); k=$(( (i*37) % T + 1 )); [ $k -gt $T ] && k=$T; awk -v k=$k -v t="/* rev $i */" "{print} NR==k{print t}" vers/$((i-1)) > vers/$i; done'
printf '$ %s\n' "$GEN" >> "$LOG"
{ time eval "$GEN" >> "$LOG" 2>&1; } 2>> "$LOG"
cmd "wc -l vers/1 vers/500 vers/1000 vers/1500 vers/2000"
cmd "stat -c '%s bytes  %n' vers/1 vers/500 vers/1000 vers/1500 vers/2000"
cmd "sha1sum vers/1 vers/500 vers/1000 vers/1500 vers/2000"
cmd "diff vers/1 vers/2 | head -5"

note "===== 1. RCS: 把 2000 个版本依次检入 ====="
cd "$W/rcs"
RLOOP='for i in $(seq 1 2000); do cp ../vers/$i sched.c; ci -q -l -wdemo -d"$(date -d @$((BASE+i*60)) "+%Y-%m-%d %H:%M:%S")" -m"rev $i" -t- sched.c; done'
note "每次检入 -q -l(检入后保持锁定、工作文件仍在) -wdemo(作者) -d(日期,每版比上一版晚 60 秒) -m(日志) -t-(空描述)"
export BASE
timed_once "$RLOOP"
cmd "ls -l RCS/"
cmd "rlog -h sched.c"
cmd "rlog -r1.2000 sched.c | head -12"
note "===== 2. RCS: 正确性,co -p 取出的内容的 sha1 对比保存的原文 ====="
for N in $NS; do
  cmd "co -q -p -r1.$N sched.c | sha1sum"
  printf '# expected (vers/%s): %s\n' "$N" "$(sha1sum < ../vers/$N)" >> "$LOG"
done
note "===== 3. RCS: 取出各个修订的时间 ====="
for N in 2000 1500 1000 500 1; do timed "co -q -p -r1.$N sched.c > /dev/null"; done

note "===== 4. Git: 同样的 2000 个版本,2000 个提交 ====="
cd "$W/git"; git init -q .; git config gc.auto 0
note "为保证'松散对象'状态,仓库里设了 gc.auto=0(2000 个提交约 6000 个对象,默认阈值 6700,本来也不会触发)"
GLOOP='for i in $(seq 1 2000); do cp ../vers/$i sched.c; git add sched.c; GIT_AUTHOR_DATE="@$((BASE+i)) +0800" GIT_COMMITTER_DATE="@$((BASE+i)) +0800" git commit -q -m "rev $i"; done'
note "每个提交的时间 = 基准 + i 秒"
timed_once "$GLOOP"
cmd "git rev-list --count HEAD"
H1=$(git rev-list --reverse HEAD | sed -n 1p); H500=$(git rev-list --reverse HEAD | sed -n 500p)
H1000=$(git rev-list --reverse HEAD | sed -n 1000p); H1500=$(git rev-list --reverse HEAD | sed -n 1500p); H2000=$(git rev-list --reverse HEAD | sed -n 2000p)
note "版本 1/500/1000/1500/2000 的提交哈希:"
note "v1    $H1"; note "v500  $H500"; note "v1000 $H1000"; note "v1500 $H1500"; note "v2000 $H2000"
cmd "git count-objects -v"
cmd "du -sk .git/objects; du -sb .git/objects"
note "===== 5. Git: 正确性 ====="
for P in "1 $H1" "500 $H500" "1000 $H1000" "1500 $H1500" "2000 $H2000"; do
  set -- $P
  cmd "git cat-file -p $2:sched.c | sha1sum"
  printf '# expected (vers/%s): %s\n' "$1" "$(sha1sum < ../vers/$1)" >> "$LOG"
done
note "===== 6. Git: 松散对象时取出各版本的时间 ====="
for H in $H2000 $H1500 $H1000 $H500 $H1; do timed "git cat-file -p $H:sched.c > /dev/null"; done
LOOSE_K=$(du -sk .git/objects | cut -f1); LOOSE_B=$(du -sb .git/objects | cut -f1)

note "===== 7. git gc 之后 ====="
timed_once "git gc -q"
cmd "git count-objects -vH"
cmd "du -sk .git"
cmd "du -sk .git/objects/pack; du -sb .git/objects/pack"
PACK_K=$(du -sk .git/objects/pack | cut -f1); PACK_B=$(du -sb .git/objects/pack | cut -f1)
note "verify-pack 只记尾部汇总行(non delta 和各链长度的对象数)"
cmd "git verify-pack -v .git/objects/pack/*.idx | grep -E '^(non delta|chain length)'"
cmd "git verify-pack -v .git/objects/pack/*.idx | awk 'NF==5 && \$2 ~ /^(commit|tree|blob)\$/ {n[\$2]++} END{for(t in n) print n[t], t}'"
note "===== 8. 打包后取出各版本的时间 ====="
for H in $H2000 $H1500 $H1000 $H500 $H1; do timed "git cat-file -p $H:sched.c > /dev/null"; done
note "打包后正确性再核对一遍(5 个版本)"
for P in "1 $H1" "500 $H500" "1000 $H1000" "1500 $H1500" "2000 $H2000"; do
  set -- $P
  cmd "git cat-file -p $2:sched.c | sha1sum"
done

note "===== 9. 尺寸并排 ====="
cd "$W"
cmd "stat -c '%s bytes  %n' rcs/RCS/sched.c,v"
cmd "stat -c '%s' vers/[1-9] vers/[1-9][0-9] vers/[1-9][0-9][0-9] vers/[1-9][0-9][0-9][0-9] | awk '{s+=\$1; n++} END{print s, \"bytes in\", n, \"full copies (versions 1..2000)\"}'"
note "Git 松散对象(gc 之前,.git/objects): ${LOOSE_K} KiB(du -sk), ${LOOSE_B} bytes(du -sb 表观大小)"
note "Git 打包后(.git/objects/pack): ${PACK_K} KiB(du -sk), ${PACK_B} bytes(du -sb)"

note "===== 10. 清理 ====="
cd "$W"/..
cmd "rm -rf $W/vers $W/rcs $W/git; echo removed"
cmd "df -h /home/lima.guest | tail -1"
}
main "$@"; exit $?
