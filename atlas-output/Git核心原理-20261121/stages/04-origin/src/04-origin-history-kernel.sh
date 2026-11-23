#!/bin/bash
# 1e Linux 内核仓库 (只读)
r(){ echo "\$ $*"; "$@" 2>&1; }
rs(){ echo "\$ $1"; bash -c "$1" 2>&1; }
export TZ=UTC
cd /home/lima.guest/lab/now/linux || exit 1
r git show --no-patch --format=fuller 1da177e4c3f41524e886b7f1b8a0c1fc7321cac2
echo "# 1da177e 之后第一父链上的前 3 个合并提交 (时间顺序)。用 --first-parent 沿主线, --merges, --reverse, 范围 1da177e..HEAD"
rs "git log --first-parent --merges --reverse --format=fuller --date=iso-strict 1da177e4c3f41524e886b7f1b8a0c1fc7321cac2..HEAD | head -80"
echo "# 注意 git log --reverse 与 head 的组合会先取全部再反转; 另外用 rev-list 精确确认前三个的哈希:"
rs "git rev-list --first-parent --merges --reverse 1da177e4c3f41524e886b7f1b8a0c1fc7321cac2..HEAD | head -3"
