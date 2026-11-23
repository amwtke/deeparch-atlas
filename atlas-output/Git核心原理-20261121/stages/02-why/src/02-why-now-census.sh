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
# 用法: 02-why-now-census.sh <今天的仓库> <临时目录> <日志目录> <T(版本)> <2005 年的仓库> <2005 年的版本=v2.6.12>
# 在今天的内核仓库上做普查:文件/目录/字节、历史规模、身份数、对象按类型的普查、200 个提交的抽样(估计"每个提交存整份")。
[ $# -ge 5 ] || { echo "用法: $0 <仓库> <临时目录> <日志目录> <T> <2005 仓库> [2005 版本]" >&2; exit 2; }
REPO=$(cd "$1" && pwd) || exit 2
mkdir -p "$2" "$3"; SCR=$(cd "$2" && pwd); LOGDIR=$(cd "$3" && pwd)
T=$4; R05=$(cd "$5" && pwd) || exit 2; V05=${6:-v2.6.12}
LOG="$LOGDIR/W6a-census-now.log"; : > "$LOG"
SAMPLES="$LOGDIR/W6a-census-now-samples.txt"; : > "$SAMPLES"
cd "$REPO"
note "仓库 $REPO, T=$T; 2005 仓库 $R05 ($V05)。文件缓存没有清。"
note "uptime: $(uptime)"
cmd "git --version; uname -sr; nproc"
cmd "git rev-parse HEAD $T^{commit}; git status --short | wc -l"

note "===== 1. 检出的树 ====="
cmd "git ls-files | wc -l"
note "目录数 = ls-tree -r -t -d 列出的 tree 数 + 1(根)"
cmd "git ls-tree -r -t -d $T | wc -l"
cmd "git ls-tree -r -l $T | awk '{n++; s+=\$4} END{print n, \"blobs (incl. any gitlink/symlink entries listed), total bytes\", s}'"
cmd "git ls-tree -r $T | awk '{c[\$1\" \"\$2]++} END{for(k in c) print c[k], k}' | sort -rn"
cmd "du -sk --exclude=.git ."
cmd "du -sk .git"
cmd "ls -l .git/index"
cmd "git count-objects -vH"
cmd "ls -l .git/objects/pack/"

note "===== 2. 历史规模 ====="
timed_once "git rev-list --count $T"
cmd "git rev-list --count --merges $T"
note "根提交(没有父提交的提交): 哈希 作者日期 主题"
cmd "git rev-list --max-parents=0 $T | wc -l"
cmd "git log --max-parents=0 --format='%H %ad %s' --date=iso $T"
note "沿第一父链走到头的最老的提交(--first-parent)"
cmd "git log -1 --format='%H %ad %s' --date=iso $(git rev-list --first-parent $T | tail -1)"
cmd "git log -1 --format='%H %ad %s' --date=iso $T"
cmd "git cat-file -t $T; git log -1 --format='%H %cd' --date=iso $T^{commit}"
cmd "git tag | wc -l"
note "shortlog: 作者(-sne)和提交者(-sce)的不同身份数(姓名+邮箱);各计时一次"
timed_once "git shortlog -sne $T | wc -l"
timed_once "git shortlog -sce $T | wc -l"
note "提交最多的前十个提交者(今天的仓库, T)"
timed_once "git shortlog -scn $T | head -10"

note "===== 3. 2005 仓库(只读命令)=====  $R05  $V05"
cmd "git -C $R05 rev-list --count $V05"
cmd "git -C $R05 rev-list --count --merges $V05"
cmd "git -C $R05 shortlog -sne $V05 | wc -l"
cmd "git -C $R05 shortlog -sce $V05 | wc -l"
cmd "git -C $R05 shortlog -scn $V05 | head -10"
cmd "git -C $R05 tag | wc -l"

note "===== 4. 对象按类型的普查(数量与未压缩字节) ====="
note "uptime: $(uptime)"
printf '$ git cat-file --batch-all-objects --unordered --batch-check | awk ...\n' >> "$LOG"
{ time git cat-file --batch-all-objects --unordered --batch-check | awk '{c[$2]++; s[$2]+=$3; n++; t+=$3} END{for(k in c) printf "%-8s count=%d  uncompressed_bytes=%d\n", k, c[k], s[k]; printf "%-8s count=%d  uncompressed_bytes=%d\n", "TOTAL", n, t}' >> "$LOG" 2>&1; } 2>> "$LOG"

note "===== 5. 抽样估计: 如果每个提交都存成自己的一整份 ====="
note "沿 git rev-list --first-parent $T 均匀取 200 个提交(第 1 个是 T,最后 1 个是链上最老的一个;第 k 个取链上第 1+round((k-1)*(N-1)/199) 个);每个提交 ls-tree -r -l 数文件数和 blob 总字节。明细表见 W6a-census-now-samples.txt。这是抽样估计,不是精确值。"
note "uptime: $(uptime)"
T0=$(date +%s.%N)
git rev-list --first-parent "$T" > "$SCR/fp.txt"
N=$(wc -l < "$SCR/fp.txt")
NC=$(git rev-list --count "$T")
note "第一父链长度 N=$N; 全部提交数 NC=$NC"
printf '# idx\tcommit\tcommitter_date\tfiles\tblob_bytes\n' >> "$SAMPLES"
for k in $(seq 1 200); do
  pos=$(awk -v k=$k -v n=$N 'BEGIN{printf "%d", 1+int((k-1)*(n-1)/199+0.5)}')
  c=$(sed -n "${pos}p" "$SCR/fp.txt")
  d=$(git log -1 --format=%cs "$c")
  git ls-tree -r -l "$c" | awk -v k=$k -v c=$c -v d=$d '{f++; b+=$4} END{printf "%d\t%s\t%s\t%d\t%d\n", k, c, d, f, b}' >> "$SAMPLES"
done
T1=$(date +%s.%N)
note "抽样循环运行时间(秒): $(awk -v a=$T0 -v b=$T1 'BEGIN{printf "%.1f", b-a}')"
cmd "wc -l < $SAMPLES"
for col in 4 5; do
  if [ $col = 4 ]; then lab="files per commit"; else lab="blob bytes per commit"; fi
  note "$lab (200 个样本): min / median / mean / max"
  cmd "grep -v '^#' $SAMPLES | cut -f$col | sort -n | awk '{v[NR]=\$1; s+=\$1} END{m=(NR%2)?v[(NR+1)/2]:(v[NR/2]+v[NR/2+1])/2; printf \"n=%d min=%d median=%s mean=%.1f max=%d\n\", NR, v[1], m, s/NR, v[NR]}'"
done
note "估计(来自 200 个提交的抽样,不是精确值): 每提交平均 blob 字节 × 提交总数 $NC"
cmd "grep -v '^#' $SAMPLES | awk -v nc=$NC '{s+=\$5; f+=\$4} END{m=s/NR; printf \"mean blob bytes %.0f x %d commits = %.3e bytes = %.1f TB (10^12) = %.1f TiB\n\", m, nc, m*nc, m*nc/1e12, m*nc/1099511627776; printf \"mean files %.1f x %d commits = %.3e file entries\n\", f/NR, nc, (f/NR)*nc}'"
rm -f "$SCR/fp.txt"
