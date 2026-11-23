#!/bin/bash
# 用法: 02-why-big-storage.sh <干净的克隆路径> <临时目录> <日志目录> <克隆来源(bundle 或仓库路径)> [终点版本=v2.6.12] [起点版本=v2.6.12-rc2]
# 量历史的存储:对象普查、每个提交存整份的假想成本、松散形式、pack 差分、每提交新对象数、读历史、fsck、clone。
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
[ $# -ge 4 ] || { echo "用法: $0 <干净的克隆路径> <临时目录> <日志目录> <克隆来源(bundle 或仓库路径)> [终点版本=v2.6.12] [起点版本=v2.6.12-rc2]" >&2; exit 2; }
REPO=$(cd "$1" && pwd) || exit 2
mkdir -p "$2" "$3"; SCR=$(cd "$2" && pwd); LOGDIR=$(cd "$3" && pwd)
SRC=$(cd "$(dirname "$4")" && pwd)/$(basename "$4")
TIP=${5:-v2.6.12}; BASE=${6:-v2.6.12-rc2}
LOG="$LOGDIR/W5d-storage-2005.log"; : > "$LOG"
cd "$REPO"
note "仓库(干净的克隆,没有被任何实验改过) $REPO; 终点 $TIP; 起点 $BASE; 克隆来源 $SRC"
note "说明: 文件缓存是热的。"
cmd "git --version; uname -sr"
cmd "git branch -a | head -5; git rev-parse HEAD; git status --short | wc -l"

note "===== 1. 对象总数和各类型的未压缩字节数 ====="
cmd "git count-objects -vH"
cmd "ls -l .git/objects/pack/"
PACK=$(ls .git/objects/pack/*.pack | head -1); IDX=${PACK%.pack}.idx
cmd "git cat-file --batch-all-objects --batch-check | awk '{c[\$2]++; s[\$2]+=\$3; n++; t+=\$3} END{for(k in c) printf \"%-8s count=%d  uncompressed_bytes=%d\\n\", k, c[k], s[k]; printf \"%-8s count=%d  uncompressed_bytes=%d\\n\", \"TOTAL\", n, t}'"

note "===== 2. 如果每个提交都存成自己的一整份 ====="
note "对 $TIP 能到达的每个提交: git ls-tree -r -t -l <提交> 列出所有文件(blob,带大小)和所有子目录(tree,不含根)。"
note "约定: 目录数 = 列出的 tree 数 + 1(根目录);每个提交的对象数 = 文件数 + 目录数 + 1(提交对象本身)。"
note "uptime: $(uptime)"
printf '$ for c in $(git rev-list %s); do git ls-tree -r -t -l $c; echo COMMIT; done | awk ...\n' "$TIP" >> "$LOG"
T0=$(date +%s.%N)
git rev-list "$TIP" > "$SCR/commits"
{ for c in $(cat "$SCR/commits"); do git ls-tree -r -t -l "$c"; echo COMMIT; done; } | awk '
  $1=="COMMIT" { nc++; F+=f; B+=b; D+=d+1; O+=f+d+1+1; if (f>mx) mx=f; if (mn==""||f<mn) mn=f; f=0; b=0; d=0; next }
  $2=="blob" { f++; b+=$4; next }
  $2=="tree" { d++; next }
  END { printf "commits: %d\nsum of file counts: %d  (per commit: min %d, max %d)\nsum of blob bytes: %d  = %.1f GB (10^9) = %.1f GiB\nsum of directory counts (incl. root): %d\nsum of (files + directories + 1 commit) = objects with no sharing: %d\n", nc, F, mn, mx, B, B/1e9, B/1073741824, D, O }' >> "$LOG"
T1=$(date +%s.%N)
note "这个循环的运行时间(秒,date 前后相减): $(awk -v a=$T0 -v b=$T1 'BEGIN{printf "%.1f", b-a}')"
rm -f "$SCR/commits"

note "===== 3. 松散形式: 每个对象单独压缩、不做差分 ====="
rm -rf "$SCR/loose"
cmd "git init -q $SCR/loose"
timed_once "git -C $SCR/loose unpack-objects -q < $REPO/$PACK"
LD="$SCR/loose/.git/objects"
cmd "find $LD -type f -not -path '*/pack/*' -not -path '*/info/*' | wc -l"
cmd "find $LD -type f -not -path '*/pack/*' -not -path '*/info/*' -printf '%s\\n' | awk '{s+=\$1} END{print s, \"bytes (apparent size)\"}'"
cmd "du -sk $LD"
cmd "git -C $SCR/loose count-objects -v"
rm -rf "$SCR/loose"
note "已删除 $SCR/loose"

note "===== 4. pack 内部: 差分 ====="
cmd "git verify-pack -v $IDX | grep -E '^(non delta|chain length)'"
note "下面 awk 数每个对象行: 5 列 = 不是差分; 7 列 = 差分(多了 depth 和 base)"
cmd "git verify-pack -v $IDX | awk 'NF==5 && \$1 ~ /^[0-9a-f]{40}\$/ {nd[\$2]++} NF==7 && \$1 ~ /^[0-9a-f]{40}\$/ {d[\$2]++} END{for(t in nd) tt[t]=1; for(t in d) tt[t]=1; for(t in tt) printf \"%-8s non-delta=%d  delta=%d\\n\", t, nd[t]+0, d[t]+0}'"

note "===== 5. 每个提交带来多少新对象 ====="
note "对 $BASE..$TIP 里每个提交 c: git rev-list --objects --no-object-names c --not c^@ | wc -l  (c^@ = c 的所有父提交; 对象 = 本提交的新 commit + 新 tree + 新 blob)"
note "uptime: $(uptime)"
printf '$ for c in $(git rev-list %s..%s); do echo "$(git rev-list --objects --no-object-names $c --not $c^@ | wc -l) $c"; done > newobjs.txt\n' "$BASE" "$TIP" >> "$LOG"
T0=$(date +%s.%N)
: > "$SCR/newobjs.txt"
for c in $(git rev-list "$BASE..$TIP"); do echo "$(git rev-list --objects --no-object-names "$c" --not "$c^@" | wc -l) $c" >> "$SCR/newobjs.txt"; done
T1=$(date +%s.%N)
note "这个循环的运行时间(秒): $(awk -v a=$T0 -v b=$T1 'BEGIN{printf "%.1f", b-a}')"
cmd "wc -l < $SCR/newobjs.txt"
sort -k1,1n -k2,2 "$SCR/newobjs.txt" > "$SCR/newobjs.sorted"
note "统计(awk 算,数据是上面循环写出的 <个数> <哈希>;中位数取排序后正中间那条(个数为奇数时),百分位用 nearest-rank: 第 ceil(p*n) 个)"
cmd "awk '{v[NR]=\$1; s+=\$1; if(\$1<=5)a++; if(\$1<=10)b++; if(\$1<=20)c++} END{n=NR; m=(n%2)?v[(n+1)/2]:(v[n/2]+v[n/2+1])/2; p90=v[int(0.9*n+0.999999)]; p99=v[int(0.99*n+0.999999)]; printf \"commits=%d min=%d median=%s mean=%.2f p90=%d p99=%d max=%d\\n\", n, v[1], m, s/n, p90, p99, v[n]; printf \"<=5: %d  <=10: %d  <=20: %d\\n\", a, b, c}' $SCR/newobjs.sorted"
cmd "awk '{print \$1}' $SCR/newobjs.sorted | uniq -c | head -12"
note "上一条: 每种新对象个数有多少个提交(前 12 种,按个数从小到大)"
MED=$(awk '{v[NR]=$0} END{print v[int((NR+1)/2)]}' "$SCR/newobjs.sorted")
MC=${MED#* }
note "排序后正中间的那个提交: $MED"
cmd "git log -1 --format='%H %an %ad%n%s' $MC"
cmd "git rev-list --objects $MC --not $MC^@ | git cat-file --batch-check='%(objectname) %(objecttype) %(objectsize) %(rest)'"
rm -f "$SCR/newobjs.txt" "$SCR/newobjs.sorted"

note "===== 6. 读历史 ====="
timed "git log --oneline $TIP | wc -l"
timed "git rev-list --count $TIP"
cmd "git log --oneline $TIP | wc -l"

note "===== 7. fsck 和 clone ====="
note "uptime: $(uptime)"
timed_once "git fsck --no-progress; echo \"fsck exit code: \$?\""
note "uptime: $(uptime)"
printf '$ git clone -q %s %s/cloneN    # 3 次,每次之间删掉(删除不计时);克隆会同时检出工作区\n' "$SRC" "$SCR" >> "$LOG"
for i in 1 2 3; do
  rm -rf "$SCR/clone$i"
  { time git clone -q "$SRC" "$SCR/clone$i" >> "$LOG" 2>&1; } 2>> "$LOG"
  if [ $i = 3 ]; then break; fi
  if [ $i = 1 ]; then cmd "du -sk $SCR/clone1/.git"; cmd "du -sk $SCR/clone1"; cmd "git -C $SCR/clone1 count-objects -v"; fi
  rm -rf "$SCR/clone$i"
done
rm -rf "$SCR/clone1" "$SCR/clone2" "$SCR/clone3"
note "已删除所有克隆"
