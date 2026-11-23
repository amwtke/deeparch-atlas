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

echo "######## 13. 标签与人"
for t in v0.99 v1.0.0 v1.5.0 v2.0.0; do
  echo "# --- tag $t"
  echo "\$ git cat-file -t $t"; git cat-file -t $t 2>&1
  echo "\$ git cat-file -p $t | head -12"; git cat-file -p $t 2>&1 | head -12
  echo "\$ git for-each-ref refs/tags/$t --format='%(refname) %(objecttype) tagger=%(taggername) %(taggerdate:iso-strict) -> %(*objectname:short) commit-author-date=%(*authordate:iso-strict) commit-committer-date=%(*committerdate:iso-strict)'"
  git for-each-ref refs/tags/$t --format='%(refname) %(objecttype) tagger=%(taggername) %(taggerdate:iso-strict) -> %(*objectname:short) commit-author-date=%(*authordate:iso-strict) commit-committer-date=%(*committerdate:iso-strict)'
  echo "\$ git log -1 --format=fuller --date=iso-strict $t^{commit}"; git log -1 --format=fuller --date=iso-strict "$t^{commit}" 2>&1 | head -12
done
echo "# 第一个 committer 是 Junio C Hamano 的提交, 以及最后一个 2005 年 committer 是 Linus Torvalds 的提交 在 O1c-stats.log 中; 这里再确认一次"
rs "git log --reverse --format='%h C:%cd %cn | A:%an | %s' --date=iso-strict --committer='Junio C Hamano' | head -3"
rs "git log --format='%h C:%cd %cn | A:%an | %s' --date=iso-strict --committer='Linus Torvalds' --until=2005-12-31T23:59:59Z | head -3"
rs "git log --format='%h C:%cd %cn | A:%an | %s' --date=iso-strict --committer='Linus Torvalds' --since=2005-12-01T00:00:00Z --until=2006-01-31T23:59:59Z | head -5"

echo; echo "######## 14. staging area / git stage / --staged / switch / restore"
list 6 -S'staging area' -- Documentation
show -S'staging area' -- Documentation
list 6 -S'staging area'
addfull builtin-stage.c git-stage.sh Documentation/git-stage.txt
list 5 -S'"stage"' -- git.c
list 5 -S'--staged' -- diff.c builtin/diff.c Documentation/git-diff.txt
show -S'--staged' -- Documentation/git-diff.txt
addfull builtin/switch.c Documentation/git-switch.txt builtin/restore.c Documentation/git-restore.txt
list 5 -S'cmd_switch' -- builtin/checkout.c
list 5 -S'cmd_restore' -- builtin/checkout.c

echo; echo "######## 15. commit-graph / hash-function-transition / cruft / reftable"
for p in commit-graph.c Documentation/technical/hash-function-transition.txt Documentation/technical/hash-function-transition.adoc pack-mtimes.c reftable/basics.c reftable/reftable-writer.h; do
  c=$(git log --reverse --diff-filter=A --format=%h -- "$p" | head -1)
  if [ -z "$c" ]; then echo "# NOT FOUND (diff-filter=A): $p"; else echo "\$ git log --reverse --diff-filter=A --format='%h %ad %an | %s' --date=iso-strict -- $p | head -2"; git log --reverse --diff-filter=A --format='%h %ad %an | %s' --date=iso-strict -- "$p" | head -2; fi
done
list 5 -S'cruft' -- builtin/repack.c
list 5 --diff-filter=A -- 'reftable/*'
list 3 --diff-filter=A -- Documentation/technical/reftable.txt
list 3 --diff-filter=A -- Documentation/technical/commit-graph.txt
