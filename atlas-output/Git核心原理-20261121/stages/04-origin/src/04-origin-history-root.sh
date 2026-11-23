#!/bin/bash
# 1a root commit. clone was done before this script: git clone https://github.com/git/git.git git.git-src
r(){ echo "\$ $*"; "$@" 2>&1; }
rs(){ echo "\$ $1"; bash -c "$1" 2>&1; }
cd /home/lima.guest/lab/origin/git.git-src || exit 1
export TZ=UTC
rs 'git remote -v; git rev-parse HEAD; git rev-list --count HEAD'
echo '# 仓库有多个根提交 (合并进来的其它项目历史); 列出全部及日期, 取作者日期最早的一个'
rs "git rev-list --max-parents=0 HEAD | while read c; do git log -1 --format='%h %ad %an | %s' --date=iso-strict \$c; done"
R=$(git rev-list --max-parents=0 HEAD | while read c; do echo "$(git log -1 --format=%at $c) $c"; done | sort -n | head -1 | cut -d' ' -f2)
echo "# root=$R"
r git show --stat --format=fuller $R
r git ls-tree -r -l $R
echo "# 每个文件行数"
for f in $(git ls-tree -r --name-only $R); do echo "\$ git show $R:$f | wc -l"; git show $R:$f | wc -l; done
echo "# 总行数: 全部文件 / 仅 .c .h"
rs "for f in \$(git ls-tree -r --name-only $R); do git show $R:\$f; done | wc -l"
rs "for f in \$(git ls-tree -r --name-only $R | grep -E '\.(c|h)\$'); do git show $R:\$f; done | wc -l"
echo "# README 全文"
r git show $R:README
git show $R:README > /home/lima.guest/lab/origin/O1-first-README.txt
