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

echo "######## 6. delta / pack"
addfull mkdelta.c diff-delta.c patch-delta.c pack-objects.c unpack-objects.c show-index.c Documentation/technical/pack-format.txt
echo "# builtin/ 或 Documentation 下可能的其它路径:"
for n in mkdelta.c diff-delta.c patch-delta.c pack-objects.c unpack-objects.c show-index.c pack-format.txt; do echo "\$ git log --reverse --diff-filter=A --format='%h %ad %an | %s' --date=iso-strict --name-only -- '*$n' | head -4"; git log --reverse --diff-filter=A --format='%h %ad %an | %s' --date=iso-strict --name-only -- "*$n" | head -4; done
