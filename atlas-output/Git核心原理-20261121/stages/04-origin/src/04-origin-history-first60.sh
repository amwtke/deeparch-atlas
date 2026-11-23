#!/bin/bash
# 1b first 60 commits chronological (--reverse of default order, i.e. by topology/commit order)
r(){ echo "\$ $*"; "$@" 2>&1; }
rs(){ echo "\$ $1"; bash -c "$1" 2>&1; }
cd /home/lima.guest/lab/origin/git.git-src || exit 1
export TZ=UTC
rs "git log --reverse --format='%h %ad %an | %s' --date=iso-strict | head -60"
echo "# 同样的 60 条,改显示提交者日期和提交者,看作者/提交者差异"
rs "git log --reverse --format='%h A:%ad C:%cd %cn | %s' --date=iso-strict | head -60"
