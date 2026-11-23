#!/bin/bash
# 后续查询 4-6: 早期脚本和第一版源码全文
r(){ echo "\$ $*"; "$@" 2>&1; }
cd /home/lima.guest/lab/origin/git.git-src || exit 1
export TZ=UTC
r git show 37f1a519f2^ --stat --format=fuller
r git show 37f1a519f2:git-branch-script
r git show 303e5f4c32:git-checkout-script
r git show e83c5163:cache.h
r git show e83c5163:init-db.c
r git show e83c5163:write-tree.c
echo "\$ git show e83c5163:commit-tree.c | sed -n 1,60p"; git show e83c5163:commit-tree.c | sed -n 1,60p
