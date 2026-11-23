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

echo "######## 1. .dircache -> .git"
list 5 -S'.dircache' -- cache.h init-db.c
list 5 -S'".git"' -- cache.h init-db.c
show -S'.dircache' -- init-db.c cache.h
echo "# 改名提交 4bb04f2190 (Rename .dircache to .git) 的完整消息与统计:"
show --grep='Rename ".dircache" directory'

echo; echo "######## 2. changeset -> commit"
echo "# 初始版本里 README 与代码中的 changeset / commit 字样"
rs "git grep -n -i changeset e83c516331 -- '*.c' '*.h' | head; echo ---; git grep -n -c -i changeset e83c516331 -- README"
rs "git grep -n '\"commit \\|\"tree \\|\"blob ' e83c516331 -- '*.c' '*.h' | head -20"
list 8 -S'changeset' -- README
list 8 -i --grep='changeset' --until=2005-12-31
show -S'changeset' -- README
echo "# David Greaves 的 s/changeset/commit/g 提交"
show --grep='s/changeset/commit/g'
echo "# 对象类型名在 commit-tree.c 中的写法历史"
list 8 -- commit-tree.c

echo; echo "######## 3. hash compressed -> uncompressed"
list 5 --until=2005-04-30 --grep='_before_ compression'
show --until=2005-04-30 --grep='_before_ compression'
echo '# 该提交 sha1_file.c / update-cache.c 里 write_sha1_file 的 diff (只看关键行, 限 60 行)'
rs "git show d98b46f8d9 -- sha1_file.c | head -60"
echo "# 后续修补提交:"
show --until=2005-04-30 -i --grep='hash/compression switch-over'
echo "# 之前 (改动前) write_sha1_file 的写法: 4/20 前的 sha1_file.c 提交"
list 20 --until=2005-04-20T01:10:46-07:00 -- sha1_file.c

