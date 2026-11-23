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

echo "######## 10. refs/heads 与 HEAD 符号链接 / symref"
list 6 -S'refs/heads'
show -S'refs/heads'
list 6 -S'refs/heads' -- '*.c' '*.h' 
list 6 -S'symlink' -- init-db.c
list 6 -S'.git/HEAD'
list 6 -S'HEAD' -- init-db.c
list 6 -S'symref' 
list 6 -S'create_symref'
list 6 -i --until=2005-12-31 --grep='symbolic'
list 6 -i --until=2005-12-31 --grep='symref'
list 6 -i --until=2005-12-31 --grep='HEAD' -- init-db.c
list 6 -S'ln -s' -- git-commit-script git-pull-script git-init-db-script git-checkout-script
echo "# .git/HEAD 在 2005-04 的脚本里怎么被用 (早期 git-pull-script / gitXnormid.sh)"
list 10 --until=2005-04-20 -S'HEAD' 
rs "git grep -n 'HEAD' \$(git log --reverse --format=%h --until=2005-04-30 | tail -1) -- . | head -5"
rs "git ls-tree -r --name-only \$(git rev-list -1 --until=2005-04-25T00:00:00Z HEAD) | head -80"
rs "git show \$(git rev-list -1 --until=2005-04-25T00:00:00Z HEAD):init-db.c | grep -n -i 'head\\|refs\\|symlink' | head"
echo "# git-init-db 让 HEAD 成为指向 refs/heads/master 的符号链接 (cad88fdf8d) 的完整消息"
r git show --stat --format=fuller cad88fdf8d
rs "git show cad88fdf8d -- init-db.c | grep -n 'HEAD\\|refs\\|symlink' | head -20"
echo "# 早期用 .git/HEAD 的最早提交 (任意 -S'HEAD')"
list 6 -S'.git/HEAD' -- '*'
list 6 -S'refs/heads/master'

echo; echo "######## 11. reflog"
list 6 -S'log_ref_write' -- refs.c
show -S'log_ref_write' -- refs.c
list 6 -S'logs/' -- refs.c
show -S'logs/' -- refs.c
list 5 -S'reflog' -- Documentation
list 5 --diff-filter=A -- Documentation/git-reflog.txt
list 5 --diff-filter=A -- builtin-reflog.c builtin/reflog.c reflog-walk.c

echo; echo "######## 12. pack-refs"
addfull builtin-pack-refs.c builtin/pack-refs.c git-pack-refs.sh
list 5 -S'pack-refs'
list 5 -S'cmd_pack_refs'
list 5 -S'pack_refs' -- '*.c'
show -S'cmd_pack_refs'
list 5 --diff-filter=A -- Documentation/git-pack-refs.txt
