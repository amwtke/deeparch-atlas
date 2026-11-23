#!/bin/bash
# 后续查询 A (内核, 只读), 7-9 (git 仓库, 只读)
r(){ echo "\$ $*"; "$@" 2>&1; }
rs(){ echo "\$ $1"; bash -c "$1" 2>&1; }
export TZ=UTC
FMT='%H%n parents: %P%n author: %an %aI%n committer: %cn %cI%n subject: %s'
echo "######## A.1 First ever true git merge (内核)"
cd /home/lima.guest/lab/now/linux || exit 1
rs "git log --all --grep='First ever true git merge' --format='%H%nparents: %P' ; echo ---; git log --all --grep='First ever true git merge' --format=fuller --date=iso-strict"
M=$(git log --all --grep='First ever true git merge' --format=%H | tail -1)
echo "# M=$M"
echo "######## A.2 1da177e4c3f4..v2.6.12 中最早的 8 个 merge"
rs "git rev-list --merges --date-order --reverse 1da177e4c3f4..v2.6.12 | head -8"
for c in $(git rev-list --merges --date-order --reverse 1da177e4c3f4..v2.6.12 | head -8); do echo "\$ git show --no-patch --format='...' $c"; git show --no-patch --format="$FMT" $c; done
echo "# 交叉检查: 按 committer 时间戳升序排序 (不依赖 --date-order) 的前 8 个"
rs "git log --merges --format='%ct %H %cI %cn | %s' 1da177e4c3f4..v2.6.12 | sort -n | head -8"
rs "git rev-list --merges --count 1da177e4c3f4..v2.6.12"
rs "git log --merges --format='%cn' 1da177e4c3f4..v2.6.12 | sort | uniq -c | sort -rn | head -10"
rs "git log --merges --format='%cn' 1da177e4c3f4..v2.6.12 | sort -u | wc -l"
rs "git log --merges --format='%cn <%ce>' 1da177e4c3f4..v2.6.12 | sort -u | wc -l"
echo "######## A.3 第 A.1 个提交"
P1=$(git rev-parse $M^1); P2=$(git rev-parse $M^2)
echo "# parent1=$P1 parent2=$P2"
rs "git diff --stat $P1 $M | tail -1"
rs "git diff --stat $P2 $M | tail -1"
rs "git merge-base $P1 $P2"
cd /home/lima.guest/lab/origin/git.git-src || exit 1
echo "######## 7 最新提交名存在哪里"
rs "git grep -n 'HEAD' e83c5163 -- ; echo exit=\$?"
rs "git log --reverse --format='%h %ad %an | %s' --date=iso-strict -S'/HEAD' | head -5"
r git show 853916ff7f --stat --format=fuller
rs "git show 853916ff7f | grep -n 'HEAD'"
echo "######## 8 git 自己历史中最早的 merge (两个父提交)"
rs "git rev-list --merges --reverse --date-order HEAD | head -3"
for c in $(git rev-list --merges --reverse --date-order HEAD | head -3); do echo "\$ git show --no-patch --format='...' $c"; git show --no-patch --format="$FMT" $c; done
rs "git log --merges --format='%ct %h %cI %cn | %s' | sort -n | head -3"
echo "######## 9 历史规模 (tip = 当日 00:00Z 之前最近的提交, 沿 HEAD 的 rev-list)"
for d in 2005-04-20 2005-07-27 2005-12-21; do
  c=$(git rev-list -1 --until=${d}T00:00:00Z HEAD)
  echo "# $d -> $c"
  rs "git log -1 --format='%h %cI %cn | %s' $c"
  rs "git rev-list --count $c"
  rs "git ls-tree -r $c | wc -l"
  rs "git ls-tree -r --name-only $c | grep -E '\\.(c|h)\$' | while read f; do git show $c:\"\$f\"; done | wc -l"
done
