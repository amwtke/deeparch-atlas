#!/bin/bash
# 用法: 03-how-pack-deltas.sh <仓库路径(只读)> <日志目录> [文件=kernel/sched.c] [版本=v2.6.12]
# 量一个 pack 里同一个文件的各个版本:哪些存整份、哪些存成差分、链多深、读起来多慢。只读。
set -u
[ $# -ge 2 ] || { echo "用法: $0 <仓库路径(只读)> <日志目录> [文件=kernel/sched.c] [版本=v2.6.12]" >&2; exit 2; }
REPO=$(cd "$1" && pwd) || exit 2
mkdir -p "$2"; LOGDIR=$(cd "$2" && pwd)
FILE=${3:-kernel/sched.c}; TAG=${4:-v2.6.12}

export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null GIT_CONFIG_NOSYSTEM=1
export LC_ALL=C TZ=Asia/Shanghai GIT_OPTIONAL_LOCKS=0
TIMEFORMAT="%R real %U user %S sys"

# 脚本是从标准输入读进来的,所以所有子进程都不能读标准输入
note() { printf '# %s\n' "$*" >> "$LOG"; }
cmd()  { printf '$ %s\n' "$*" >> "$LOG"; eval "$*" >> "$LOG" 2>&1 < /dev/null; }
# timed CMD: 先不记日志地热身一次,再记日志地跑 5 次(bash time,每次一行)
timed() {
  printf '$ %s\n' "$1" >> "$LOG"
  note "uptime: $(uptime)"
  note "热身 1 次(不记) + 记录 5 次,每行是 bash time 的 real/user/sys(秒)"
  eval "$1" >/dev/null 2>&1
  for i in 1 2 3 4 5; do { time eval "$1" >/dev/null 2>&1; } 2>> "$LOG"; done
}
# stats <列号> <文件>: 该列的 n / min / median(偶数个时取中间两个的平均) / max
stats() { awk -v c="$1" '{print $c}' "$2" | sort -n | awk '{v[NR]=$1} END{ if(NR==0){print "n=0"; exit} m=(NR%2)?v[(NR+1)/2]:(v[NR/2]+v[NR/2+1])/2; printf "n=%d min=%s median=%s max=%s\n", NR, v[1], m, v[NR] }'; }

main() {
exec </dev/null
LOG="$LOGDIR/H5d-pack-deltas-2005.log"; : > "$LOG"
cd "$REPO" || exit 2
SCR=$(mktemp -d -p "$LOGDIR" scr.XXXXXX)
Z=0000000000000000000000000000000000000000
note "仓库(只读,脚本不改它) $REPO; 文件 $FILE; 版本 $TAG; GIT_OPTIONAL_LOCKS=0。文件缓存是热的。"
cmd "git --version; uname -sr"
cmd "git rev-parse HEAD; git status --short | wc -l"

note "===== 1. pack 文件 ====="
cmd "ls -l .git/objects/pack/"
cmd "stat -c '%s bytes  %n' .git/objects/pack/*"
PACK=$(ls .git/objects/pack/*.pack | head -1); IDX=${PACK%.pack}.idx

note "===== 2. $FILE 在 $TAG 之前的历史里有多少个版本 ====="
git log --format=%H "$TAG" -- "$FILE" > "$SCR/commits"
for c in $(cat "$SCR/commits"); do git rev-parse "$c:$FILE" 2>/dev/null; done | awk '!seen[$0]++' > "$SCR/blobs"
printf '$ git log --format=%%H %s -- %s | wc -l\n' "$TAG" "$FILE" >> "$LOG"; wc -l < "$SCR/commits" >> "$LOG"
printf '$ for c in <上面的提交>; do git rev-parse $c:%s; done | awk %s | wc -l     # 按历史顺序(新的在前)去重后的 blob 个数\n' "$FILE" "'!seen[\$0]++'" >> "$LOG"; wc -l < "$SCR/blobs" >> "$LOG"

note "===== 3. 这些 blob 在 pack 里怎么存的 ====="
printf '$ git cat-file --batch-check=%s < <这些 blob 名,新的在前>\n' "'%(objectname) %(objecttype) %(objectsize) %(objectsize:disk) %(deltabase)'" >> "$LOG"
note "列: 对象名 类型 未压缩大小 在 pack 里占的字节 差分的基(全 0 = 存整份)"
git cat-file --batch-check='%(objectname) %(objecttype) %(objectsize) %(objectsize:disk) %(deltabase)' < "$SCR/blobs" > "$SCR/table"
NL=$(wc -l < "$SCR/table")
if [ "$NL" -le 60 ]; then cat "$SCR/table" >> "$LOG"
else head -30 "$SCR/table" >> "$LOG"; echo "... (共 $NL 行,中间省略)" >> "$LOG"; tail -10 "$SCR/table" >> "$LOG"; fi
awk -v z=$Z '$5==z' "$SCR/table" > "$SCR/whole"
awk -v z=$Z '$5!=z' "$SCR/table" > "$SCR/delta"
note "汇总(awk 算): 全 0 deltabase = 存整份; 否则 = 存成差分。median: 个数为偶数时取中间两个的平均"
printf '$ awk 汇总\n' >> "$LOG"
{
  echo "存整份的个数: $(wc -l < "$SCR/whole")   存成差分的个数: $(wc -l < "$SCR/delta")"
  echo "存整份  objectsize(未压缩):      $(stats 3 "$SCR/whole")"
  echo "存整份  objectsize:disk(pack里): $(stats 4 "$SCR/whole")"
  echo "存差分  objectsize(未压缩):      $(stats 3 "$SCR/delta")"
  echo "存差分  objectsize:disk(pack里): $(stats 4 "$SCR/delta")"
  awk -v z=$Z 'NR==FNR{s[$1]=1;next} $5!=z{ if($5 in s) y++; else n++ } END{printf "差分的基本身就是这个文件的某个版本: yes=%d  no=%d\n", y+0, n+0}' "$SCR/blobs" "$SCR/table"
  echo "存整份的那些行(对象名 类型 未压缩 pack里):"; awk '{print $1,$2,$3,$4}' "$SCR/whole"
} >> "$LOG"

note "===== 4. 链的深度(verify-pack -v 整个 pack 只跑一次存到临时文件,日志里只放这些 blob 的行和结尾统计) ====="
printf '$ git verify-pack -v %s > <临时文件>\n' "$IDX" >> "$LOG"
{ time git verify-pack -v "$IDX" > "$SCR/vp" 2>&1; } 2>> "$LOG"
note "verify-pack 行格式: 对象名 类型 未压缩大小 pack里大小 偏移 [深度 基对象名](只有差分才有后两列)"
printf '$ awk 取出第一列在这些 blob 名里的行\n' >> "$LOG"
awk 'NR==FNR{s[$1]=1;next} ($1 in s)' "$SCR/blobs" "$SCR/vp" >> "$LOG"
printf '$ awk 这些行里第 6 列(深度)的最大值\n' >> "$LOG"
awk 'NR==FNR{s[$1]=1;next} ($1 in s) && NF==7 {if($6+0>m)m=$6+0} END{print "max depth among these blobs:", m+0}' "$SCR/blobs" "$SCR/vp" >> "$LOG"
cmd "grep -E '^(non delta|chain length)' $SCR/vp"
DEEP=$(awk 'NR==FNR{s[$1]=1;next} ($1 in s) && NF==7 {if($6+0>m){m=$6+0;h=$1}} END{print h}' "$SCR/blobs" "$SCR/vp")
NEW=$(head -1 "$SCR/blobs")
note "最新版本的 blob: $NEW; 深度最大的 blob(并列时取 verify-pack 里先出现的): $DEEP"
cmd "grep -E '^($NEW|$DEEP) ' $SCR/vp"

note "===== 5. 读的代价 ====="
timed "git cat-file -p $NEW > /dev/null"
timed "git cat-file -p $DEEP > /dev/null"
note "补充(超出要求): 单次只有几毫秒,看不出差别,所以每种再连续跑 100 次取总时间; 对照组是不读对象的 git rev-parse HEAD"
printf '$ time (for i in $(seq 100); do git cat-file -p %s > /dev/null; done)   # 最新版本\n' "$NEW" >> "$LOG"
{ time (for i in $(seq 100); do git cat-file -p "$NEW" > /dev/null; done); } 2>> "$LOG"
printf '$ time (for i in $(seq 100); do git cat-file -p %s > /dev/null; done)   # 深度最大\n' "$DEEP" >> "$LOG"
{ time (for i in $(seq 100); do git cat-file -p "$DEEP" > /dev/null; done); } 2>> "$LOG"
printf '$ time (for i in $(seq 100); do git rev-parse HEAD > /dev/null; done)   # 对照\n' >> "$LOG"
{ time (for i in $(seq 100); do git rev-parse HEAD > /dev/null; done); } 2>> "$LOG"

note "===== 6. 手册里的说法(原样;man 的 troff 警告扔掉了) ====="
cmd "man git-pack-objects 2>/dev/null | col -b | grep -n -A12 -- '--window=<n>, --depth=<n>'"
cmd "man git-config 2>/dev/null | col -b | grep -n -A6 '^ *pack\\.\\(window\\|depth\\)\$'"
rm -rf "$SCR"
}
main
