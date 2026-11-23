#!/bin/bash
# 任务: 用 05-mini-objects.py 读 mk_A + mk_B 仓库里的 HEAD 提交、它的 tree、一个 blob, 并与 git cat-file 对比
run() { echo "\$ $*"; eval "$@" 2>&1; echo "# exit=$?"; }
. /home/lima.guest/lab/deep/tools/base.sh
M=/home/lima.guest/lab/deep/map
mk_A $M/repoMini >/dev/null; mk_B
P="python3 -I $M/src/05-mini-objects.py $M/repoMini"
TREE=$(git rev-parse HEAD^{tree}); SRC=$(git rev-parse HEAD:src); BLOB=$(git rev-parse HEAD:src/util.h); BLOB2=$(git rev-parse HEAD:docs/guide.md)
echo "# ---- 1. HEAD 提交"
run "$P HEAD"
run "git cat-file -t HEAD; git cat-file -s HEAD; git cat-file -p HEAD"
echo "# ---- 2. 根 tree $TREE"
run "$P $TREE"
run "git cat-file -t $TREE; git cat-file -s $TREE; git cat-file -p $TREE"
echo "# ---- 3. 子 tree src $SRC (用 7 位缩写)"
run "$P ${SRC:0:7}"
run "git cat-file -p $SRC"
echo "# ---- 4. blob docs/guide.md $BLOB2"
run "$P $BLOB2"
run "git cat-file -t $BLOB2; git cat-file -s $BLOB2; git cat-file -p $BLOB2"
echo "# ---- 5. blob src/util.h $BLOB"
run "$P $BLOB"
run "git cat-file -p $BLOB"
echo "# ---- 6. 自动比较: 把脚本的 tree 条目 / 提交头 与 git 输出逐行比对"
python3 -I $M/src/05-mini-objects.py $M/repoMini $TREE | awk 'NR>4{print $1, "blob-or-tree", $2, $3}' > $M/mine.txt
git cat-file -p $TREE | sed -e 's/^100644 blob/100644 blob-or-tree/;s/^040000 tree/040000 blob-or-tree/' | awk '{print $1, $2, $3, $4}' | sed 's/^040000/40000/' > $M/git.txt
run "diff $M/mine.txt $M/git.txt && echo SAME-TREE-ENTRIES"
python3 -I $M/src/05-mini-objects.py $M/repoMini HEAD | grep -E '^  (tree|parent|author|committer) ' | sed 's/^  //' > $M/mine-c.txt
git cat-file -p HEAD | grep -E '^(tree|parent|author|committer) ' > $M/git-c.txt
run "diff $M/mine-c.txt $M/git-c.txt && echo SAME-COMMIT-HEADER-LINES"
