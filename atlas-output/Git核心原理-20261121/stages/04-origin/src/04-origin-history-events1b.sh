#!/bin/bash
r(){ echo "\$ $*"; "$@" 2>&1; }
rs(){ echo "\$ $1"; bash -c "$1" 2>&1; }
cd /home/lima.guest/lab/origin/git.git-src || exit 1
export TZ=UTC
# list N <git log args>: 最早 N 个匹配提交 (一行); show <git log args>: 最早匹配提交的 --stat --format=fuller (无补丁)
list(){ n=$1; shift; echo "\$ git log --reverse --format='%h %ad %an | %s' --date=iso-strict $* | head -$n"; git log --reverse --format='%h %ad %an | %s' --date=iso-strict "$@" 2>&1 | head -$n; }
show(){ c=$(git log --reverse --format=%h "$@" 2>/dev/null | head -1); if [ -z "$c" ]; then echo "# NOT FOUND with: $*"; else echo "\$ git show --stat --format=fuller $c   # 最早命中: git log --reverse $*"; git show --stat --format=fuller $c 2>&1; fi; }
# addfile <path...>: 每个路径第一个加入它的提交 (diff-filter=A); 不存在则 NOT FOUND
addfile(){ for p in "$@"; do c=$(git log --reverse --diff-filter=A --format=%h -- "$p" 2>/dev/null | head -1); if [ -z "$c" ]; then echo "# NOT FOUND (diff-filter=A): $p"; else echo "\$ git log --reverse --diff-filter=A --format=fuller -- $p | head   # 取第一个"; git log --reverse --diff-filter=A --format=fuller -- "$p" | head -8; fi; echo; done; }
# addfull <path...>: 同上但打印第一个加入提交的完整消息和 --stat
addfull(){ for p in "$@"; do c=$(git log --reverse --diff-filter=A --format=%h -- "$p" 2>/dev/null | head -1); if [ -z "$c" ]; then echo "# NOT FOUND (diff-filter=A): $p"; else echo "# 第一个加入 $p 的提交"; echo "\$ git show --stat --format=fuller $c"; git show --stat --format=fuller $c | head -60; fi; echo; done; }
echo; echo "######## 4. three-way merge in read-tree / merge stages"
list 8 -S'read-tree -m'
list 8 -S'threeway_merge' -- read-tree.c
list 8 -S'three-way' -- read-tree.c
list 8 -S'-m' -- read-tree.c
list 5 -S'CE_STAGEMASK' -- cache.h
list 5 -S'ce_stage' -- cache.h
list 5 -S'CE_STAGESHIFT' -- cache.h
show --grep='consecutive states'
show -S'CE_STAGEMASK' -- cache.h
echo '# read-tree.c 中第一次出现 merge 字样的提交, 以及 read-tree 的完整提交列表 (2005 年)'
list 12 -i -S'merge' -- read-tree.c
list 20 --until=2005-06-10 -- read-tree.c
show -S'3-way' -- read-tree.c
show --grep='3-way merge' --until=2005-06-30
show --grep='three-way' --until=2005-06-30

echo; echo "######## 5. 合并相关文件的第一次出现"
addfile git-merge-one-file-script git-resolve-script git-merge.sh git-merge-script git-merge-recursive.py merge-recursive.c git-merge-octopus git-merge-octopus.sh git-merge-octopus-script git-merge-recursive.sh git-merge-resolve.sh git-merge-recursive-old.sh
echo "# 路径可能在顶层、scripts/、contrib/ 或 builtin/; 再按文件名搜索 (任意目录):"
for n in git-merge-one-file-script git-resolve-script git-merge-script git-merge-recursive.py merge-recursive.c git-merge-octopus; do echo "\$ git log --reverse --diff-filter=A --format='%h %ad %an | %s' --date=iso-strict -- '*$n*' | head -3"; git log --reverse --diff-filter=A --format='%h %ad %an | %s' --date=iso-strict --name-only -- "*$n*" | head -6; done

echo "# 'fredrik' 合并策略的前身及其他脚本 (按文件名)"
for n in git-merge-fredrik git-merge-resolve git-merge-octopus git-merge-recursive git-merge git-merge-one-file; do echo "\$ git log --reverse --diff-filter=A --format='%h %ad %an | %s' --date=iso-strict --name-only -- '*$n*' | head -6"; git log --reverse --diff-filter=A --format='%h %ad %an | %s' --date=iso-strict --name-only -- "*$n*" | head -6; done
echo "# 加入 git-merge.sh / git-merge-octopus.sh 的提交完整消息"
show --diff-filter=A -- git-merge.sh
echo "# git-resolve-script 的加入提交完整消息"
show --diff-filter=A -- git-resolve-script
echo "# merge-recursive.py 前身 git-merge-fredrik 见上; 'fredrik' 策略首次出现:"
list 3 -S'fredrik' -- '*merge*'
