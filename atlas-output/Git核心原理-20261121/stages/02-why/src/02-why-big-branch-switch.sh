#!/bin/bash
# 用法: 02-why-big-branch-switch.sh <仓库路径> <临时目录> <日志目录> [A=v2.6.12-rc2] [中等距离的B=v2.6.12-rc3] [远的B=v2.6.12]
# 量创建分支、比较两个版本、切换版本(近/中/远三对)的开销。要求仓库的工作区是干净的。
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
[ $# -ge 3 ] || { echo "用法: $0 <仓库路径> <临时目录> <日志目录> [A=v2.6.12-rc2] [中等距离的 B=v2.6.12-rc3] [远的 B=v2.6.12]" >&2; exit 2; }
REPO=$(cd "$1" && pwd) || exit 2
mkdir -p "$2" "$3"; SCR=$(cd "$2" && pwd); LOGDIR=$(cd "$3" && pwd)
A=${4:-v2.6.12-rc2}; MID=${5:-v2.6.12-rc3}; FAR=${6:-v2.6.12}
LOG="$LOGDIR/W5c-branch-switch-2005.log"; : > "$LOG"
cd "$REPO"
note "仓库 $REPO; A=$A, 中等=$MID, 远=$FAR"
note "说明: 文件缓存是热的。switch 用 --detach,每一段(A→B 或 B→A)单独计时,5 个来回 = 每个方向 5 次。"
cmd "git --version; uname -sr"
cmd "git status --short | wc -l"

note "===== 1. 创建分支 ====="
cmd "git switch -q --detach $A"
cmd "du -sk .git"
cmd "git count-objects -v"
cmd "ls .git/refs/heads/"
git branch warm "$A"; git branch -D warm >/dev/null     # 热身,不记日志
note "uptime: $(uptime)"
for n in 1 2 3 4 5; do
  printf '$ git branch t%s %s\n' "$n" "$A" >> "$LOG"
  { time git branch "t$n" "$A" >> "$LOG" 2>&1; } 2>> "$LOG"
done
cmd "ls -l .git/refs/heads/"
cmd "wc -c .git/refs/heads/t1"
cmd "cat .git/refs/heads/t1"
cmd "du -sk .git"
cmd "git count-objects -v"

note "===== 找出 A 在通往 $FAR 的路上的第一个孩子 ====="
cmd "git rev-list --reverse --ancestry-path $A..$FAR | head -1"
NEAR=$(git rev-list --reverse --ancestry-path "$A..$FAR" | head -1)
cmd "git log -1 --format='%H %an %ad%n%s' $NEAR"
cmd "git rev-parse $A"
cmd "git rev-list --count $A..$NEAR"

pair() {  # $1 = 名字, $2 = B
  NAME=$1; B=$2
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
pair near "$NEAR"
pair medium "$MID"
pair far "$FAR"

note "################ 收尾 ################"
cmd "git switch -q --detach $A"
cmd "git branch -D t1 t2 t3 t4 t5"
cmd "git branch"
cmd "git status --short | wc -l"
cmd "git rev-parse HEAD"
cmd "git count-objects -v"
