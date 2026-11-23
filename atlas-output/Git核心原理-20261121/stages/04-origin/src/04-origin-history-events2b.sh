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

echo "######## 7. update-cache -> update-index (及其他 *-cache)"
list 6 --diff-filter=A -- update-index.c
show --diff-filter=A -- update-index.c
show --diff-filter=R -- update-index.c
list 10 --grep='cache' --grep='index' --all-match --until=2005-06-30 -i
list 10 -i --grep='Rename.*-cache' --until=2005-12-31
list 10 -i --grep='Rename.*cache.*index' --until=2005-12-31
list 10 -i --grep='dircache' --grep='index' --all-match --until=2005-12-31
echo "# 其他 *-cache 程序改名: 检查 diff-cache / checkout-cache / fsck-cache / merge-cache / convert-cache / ls-files(show-files)"
for n in diff-index.c checkout-index.c fsck-objects.c merge-index.c ls-files.c; do echo "\$ git log --reverse --diff-filter=A --format='%h %ad %an | %s' --date=iso-strict -- $n | head -2"; git log --reverse --diff-filter=A --format='%h %ad %an | %s' --date=iso-strict -- $n | head -2; done

echo; echo "######## 8. rename detection in diff"
list 5 --diff-filter=A -- diffcore-rename.c
show --diff-filter=A -- diffcore-rename.c
list 5 -S'diffcore_rename' 
list 8 -S'-M' -- diff.c diff-tree.c
list 5 --until=2005-05-31 -i --grep='rename'
list 5 --until=2005-05-31 -i --grep='-M'

echo; echo "######## 9. porcelain scripts 的第一次出现"
addfull git-add-script git-add.sh git-commit-script git-checkout-script git-branch-script git-status-script
