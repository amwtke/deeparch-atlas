#!/bin/bash
# 用法: 02-why-now-branch-switch.sh <仓库路径> <临时目录> <日志目录> <起点T> <近A> <近B> <中A> <中B> <远A> <远B>
# 与 02-why-big-branch-switch.sh 的区别: 原脚本三对共用同一个 A,近的 B 是 A 通往远 B 路上的第一个孩子;
# 今天的三对(近 X^→X,中 两个最新正式版,远 v5.0→较新的正式版)起点各不相同,所以改成每对自己带 A 和 B。
# 创建分支的基点用 T;结束时切回 T(分离)。其余(命令、计时方法、统计)与原脚本相同。要求工作区是干净的。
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
[ $# -ge 10 ] || { echo "用法: $0 <仓库> <临时目录> <日志目录> <T> <近A> <近B> <中A> <中B> <远A> <远B>" >&2; exit 2; }
REPO=$(cd "$1" && pwd) || exit 2
mkdir -p "$2" "$3"; SCR=$(cd "$2" && pwd); LOGDIR=$(cd "$3" && pwd)
T=$4; NA=$5; NB=$6; MA=$7; MB=$8; FA=$9; FB=${10}
LOG="$LOGDIR/W6d-branch-switch-now.log"; : > "$LOG"
cd "$REPO"
note "仓库 $REPO; 起点 T=$T; 近 $NA→$NB; 中 $MA→$MB; 远 $FA→$FB"
note "说明: 文件缓存是热的。switch 用 --detach,每一段(A→B 或 B→A)单独计时,5 个来回 = 每个方向 5 次。"
cmd "git --version; uname -sr"
cmd "git status --short | wc -l"

note "===== 1. 创建分支 ====="
cmd "git switch -q --detach $T"
cmd "du -sk .git"
cmd "git count-objects -v"
cmd "ls .git/refs/heads/"
git branch warm "$T"; git branch -D warm >/dev/null     # 热身,不记日志
note "uptime: $(uptime)"
for n in 1 2 3 4 5; do
  printf '$ git branch t%s %s\n' "$n" "$T" >> "$LOG"
  { time git branch "t$n" "$T" >> "$LOG" 2>&1; } 2>> "$LOG"
done
cmd "ls -l .git/refs/heads/"
cmd "wc -c .git/refs/heads/t1"
cmd "cat .git/refs/heads/t1"
cmd "du -sk .git"
cmd "git count-objects -v"

note "===== 三对版本的提交信息 ====="
for R in "$NA" "$NB" "$MA" "$MB" "$FA" "$FB"; do cmd "git log -1 --format='%H %an %ad%n%s' --date=iso $R^{commit}"; done
cmd "git rev-list --count $NA..$NB"

pair() {  # $1 = 名字, $2 = A, $3 = B
  NAME=$1; A=$2; B=$3
  note ""
  note "################ 一对版本: $NAME  A=$A  B=$B ################"
  note "--- 2. 哪些路径不同 ---"
  cmd "git diff --name-status $A $B | awk '{print \$1}' | sort | uniq -c"
  note "上面是默认设置(会做改名检测,R 表示改名)。下面关掉改名检测,A/D/M 就是路径的增/删/改"
  cmd "git diff --no-renames --name-status $A $B | awk '{print \$1}' | sort | uniq -c"
  cmd "git diff --shortstat $A $B"
  note "--- 3. 有几个目录对象不同 ---"
  cmd "git rev-parse $A^{tree} $B^{tree}"
  for X in A B; do
    if [ $X = A ]; then R=$A; else R=$B; fi
    { printf '.\t%s\n' "$(git rev-parse "$R^{tree}")"; git ls-tree -r -t -d "$R" | awk -F'\t' '{split($1,a," "); print $2 "\t" a[3]}'; } | sort > "$SCR/dirs$X"
  done
  cmd "wc -l < $SCR/dirsA"
  cmd "wc -l < $SCR/dirsB"
  note "dirsA/dirsB 每行是 <目录路径>TAB<目录 tree 的哈希>,根目录写作 . ;下面按路径合并比较"
  cmd "awk -F'\t' 'NR==FNR{a[\$1]=\$2; next} {b[\$1]=\$2} END{for(p in a){ if(!(p in b)) oa++; else if(a[p]==b[p]) same++; else diff++ } for(p in b){ if(!(p in a)) ob++ } print \"directories in A:\", length(a); print \"directories in B:\", length(b); print \"same path and same hash:\", same+0; print \"same path, different hash:\", diff+0; print \"only in A:\", oa+0; print \"only in B:\", ob+0; print \"differ or one-sided (same-path-different + only A + only B, counted per path):\", diff+oa+ob+0}' $SCR/dirsA $SCR/dirsB"
  rm -f "$SCR/dirsA" "$SCR/dirsB"
  note "--- 4. 切换 ---"
  cmd "git switch -q --detach $A"
  cmd "git status --short | wc -l"
  cmd "find . -path ./.git -prune -o -type f -print | wc -l"
  note "第 1 个来回的 A→B 这一段: 先建标记文件(在仓库外),睡 0.05 秒,再 switch,再数比标记新的文件"
  MARK="$SCR/mark-$NAME"; : > "$MARK"; sleep 0.05
  note "uptime: $(uptime)"
  printf '$ git switch -q --detach %s    # round 1, A->B\n' "$B" >> "$LOG"
  { time git switch -q --detach "$B" >> "$LOG" 2>&1; } 2>> "$LOG"
  cmd "find . -path ./.git -prune -o -type f -newer $MARK -print | wc -l    # files written by this switch"
  cmd "find . -path ./.git -prune -o -type f ! -newer $MARK -print | wc -l    # files whose mtime did not change (total minus written, among files present now)"
  cmd "find . -path ./.git -prune -o -type f -print | wc -l    # files present now"
  cmd "git diff --no-renames --name-status $A $B | awk '\$1==\"A\"||\$1==\"M\"||\$1==\"T\"' | wc -l    # paths added+modified (type-changed) in the diff"
  cmd "git diff --no-renames --name-status $A $B | awk '\$1==\"D\"' | wc -l    # paths deleted in the diff"
  MARK2="$SCR/mark2-$NAME"; : > "$MARK2"; sleep 0.05
  printf '$ git switch -q --detach %s    # round 1, B->A\n' "$A" >> "$LOG"
  { time git switch -q --detach "$A" >> "$LOG" 2>&1; } 2>> "$LOG"
  cmd "find . -path ./.git -prune -o -type f -newer $MARK2 -print | wc -l    # files written by the B->A switch"
  for i in 2 3 4 5; do
    printf '$ git switch -q --detach %s    # round %s, A->B\n' "$B" "$i" >> "$LOG"
    { time git switch -q --detach "$B" >> "$LOG" 2>&1; } 2>> "$LOG"
    printf '$ git switch -q --detach %s    # round %s, B->A\n' "$A" "$i" >> "$LOG"
    { time git switch -q --detach "$A" >> "$LOG" 2>&1; } 2>> "$LOG"
  done
  rm -f "$MARK" "$MARK2"
  cmd "git status --short | wc -l"
  note "--- 5. git diff-tree 计时 ---"
  timed "git diff-tree -r --name-only $A $B | wc -l"
  cmd "git diff-tree -r --name-only $A $B | wc -l"
}
pair near "$NA" "$NB"
pair medium "$MA" "$MB"
pair far "$FA" "$FB"

note "################ 收尾 ################"
cmd "git switch -q --detach $T"
cmd "git branch -D t1 t2 t3 t4 t5"
cmd "git branch"
cmd "git status --short | wc -l"
cmd "git rev-parse HEAD"
cmd "git count-objects -v"
