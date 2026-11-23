#!/bin/bash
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
# 用法: 02-why-now-history.sh <今天的仓库> <临时目录> <日志目录> <T(版本)> [提交数=2000]
# 历史:commit-graph 前后读历史的耗时;最近 N 个非合并提交各带来多少新对象、各改多少文件。
# 与 02-why-big-storage.sh 的区别:不做对象普查/整份存储估计(在 02-why-now-census.sh)、不做 unpack-objects/verify-pack/fsck/clone(仓库太大);
# "新对象"循环改成最近 N 个非合并提交(原来是 rc2..v2.6.12 全部 1859 个);新增 commit-graph 前后对比和每提交改动文件数。
[ $# -ge 4 ] || { echo "用法: $0 <仓库> <临时目录> <日志目录> <T> [提交数]" >&2; exit 2; }
REPO=$(cd "$1" && pwd) || exit 2
mkdir -p "$2" "$3"; SCR=$(cd "$2" && pwd); LOGDIR=$(cd "$3" && pwd)
T=$4; NN=${5:-2000}
LOG="$LOGDIR/W6f-history-now.log"; : > "$LOG"
cd "$REPO"
note "仓库 $REPO; T=$T; 样本 = T 往前数的 $NN 个非合并提交。文件缓存没有清。"
note "没有运行 git verify-pack / unpack-objects / fsck(仓库太大)。"
cmd "git --version; uname -sr; nproc; free -m | head -2"

note "===== 1. 存储现状、commit-graph 有没有 ====="
cmd "git count-objects -vH"
cmd "ls -l .git/objects/info/commit-graph .git/objects/info/commit-graphs 2>&1"
cmd "git config --get fetch.writeCommitGraph; echo exit=\$?"
cmd "git config --get gc.writeCommitGraph; echo exit=\$?"

note "===== 2. 读整段历史(克隆之后的状态,没有 commit-graph 文件)====="
timed "git rev-list --count $T"
cmd "git rev-list --count $T"
timed "git log --oneline $T | wc -l"
cmd "git log --oneline $T | wc -l"

note "===== 3. 写 commit-graph ====="
timed_once "git commit-graph write --reachable"
cmd "ls -l .git/objects/info/commit-graph .git/objects/info/commit-graphs 2>&1"
cmd "du -sk .git/objects/info"
note "写完之后再量同样两条(5 次)"
timed "git rev-list --count $T"
timed "git log --oneline $T | wc -l"

note "===== 4. 每个提交带来多少新对象(最近 $NN 个非合并提交)====="
note "对每个提交 c: git rev-list --objects --no-object-names c --not c^@ | wc -l  (c^@ = c 的所有父提交; 对象 = 新 commit + 新 tree + 新 blob)"
note "uptime: $(uptime)"
git rev-list --no-merges -n "$NN" "$T" > "$SCR/recent.txt"
cmd "wc -l < $SCR/recent.txt"
cmd "git log -1 --format='newest: %H %cd %s' --date=iso \$(head -1 $SCR/recent.txt)"
cmd "git log -1 --format='oldest: %H %cd %s' --date=iso \$(tail -1 $SCR/recent.txt)"
printf '$ for c in $(cat recent.txt); do echo "$(git rev-list --objects --no-object-names $c --not $c^@ | wc -l) $c"; done > newobjs.txt\n' >> "$LOG"
T0=$(date +%s.%N)
: > "$SCR/newobjs.txt"
for c in $(cat "$SCR/recent.txt"); do echo "$(git rev-list --objects --no-object-names "$c" --not "$c^@" | wc -l) $c" >> "$SCR/newobjs.txt"; done
T1=$(date +%s.%N)
note "这个循环的运行时间(秒): $(awk -v a=$T0 -v b=$T1 'BEGIN{printf "%.1f", b-a}')"
sort -k1,1n -k2,2 "$SCR/newobjs.txt" > "$SCR/newobjs.sorted"
note "统计(中位数取排序后正中间; n 为偶数时取中间两个的平均;百分位用 nearest-rank: 第 ceil(p*n) 个)"
cmd "awk '{v[NR]=\$1; s+=\$1; if(\$1<=5)a++; if(\$1<=10)b++; if(\$1<=20)c++} END{n=NR; m=(n%2)?v[(n+1)/2]:(v[n/2]+v[n/2+1])/2; p90=v[int(0.9*n+0.999999)]; p99=v[int(0.99*n+0.999999)]; printf \"commits=%d min=%d median=%s mean=%.2f p90=%d p99=%d max=%d\\n\", n, v[1], m, s/n, p90, p99, v[n]; printf \"<=5: %d  <=10: %d  <=20: %d\\n\", a, b, c}' $SCR/newobjs.sorted"
cmd "awk '{print \$1}' $SCR/newobjs.sorted | uniq -c | head -12"
note "上一条: 每种新对象个数有多少个提交(前 12 种,按个数从小到大)"
cmd "awk '{print \$1}' $SCR/newobjs.sorted | tail -5"
note "最大的 5 个值(提交哈希见下一条)"
cmd "tail -3 $SCR/newobjs.sorted"

note "===== 5. 每个提交改了多少文件(同样的 $NN 个提交)====="
note "对每个提交 c: git diff-tree -r --name-only --no-commit-id --root c | wc -l (和第一父提交比;不做改名检测)"
note "uptime: $(uptime)"
printf '$ for c in $(cat recent.txt); do git diff-tree -r --name-only --no-commit-id --root $c | wc -l; done > files.txt\n' >> "$LOG"
T0=$(date +%s.%N)
for c in $(cat "$SCR/recent.txt"); do git diff-tree -r --name-only --no-commit-id --root "$c" | wc -l; done > "$SCR/files.txt"
T1=$(date +%s.%N)
note "这个循环的运行时间(秒): $(awk -v a=$T0 -v b=$T1 'BEGIN{printf "%.1f", b-a}')"
sort -n "$SCR/files.txt" > "$SCR/files.sorted"
cmd "awk '{v[NR]=\$1; s+=\$1; if(\$1==1)a++; if(\$1<=3)b++; if(\$1==0)z++} END{n=NR; m=(n%2)?v[(n+1)/2]:(v[n/2]+v[n/2+1])/2; p90=v[int(0.9*n+0.999999)]; printf \"commits=%d min=%d median=%s mean=%.2f p90=%d max=%d\\n\", n, v[1], m, s/n, p90, v[n]; printf \"touch exactly 1 file: %d (%.1f%%)   touch <=3 files: %d (%.1f%%)   touch 0 files: %d\\n\", a, 100*a/n, b, 100*b/n, z+0}' $SCR/files.sorted"
cmd "uniq -c $SCR/files.sorted | head -8"
rm -f "$SCR/recent.txt" "$SCR/newobjs.txt" "$SCR/newobjs.sorted" "$SCR/files.txt" "$SCR/files.sorted"
note "结束时: "
cmd "ls -l .git/objects/info/"
