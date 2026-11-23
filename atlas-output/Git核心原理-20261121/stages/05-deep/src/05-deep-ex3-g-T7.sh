#!/bin/bash
# ex3 T7: rebase "搬 T2" 这一步换两种共同祖先, 用 git merge-tree --write-tree --merge-base 重做
# 用法: bash -s -- plain | gdb <1a|1b|2a|2b> < 本脚本   (gdb 命令文件 g-T7.gdb 由驱动先复制到 $E/gdb/)
. /home/lima.guest/lab/deep/ex3/lib.sh
MODE=${1:-plain}
FIXED=2026-11-22T10:11:00+08:00
prep() {
  rm -rf $E/t7base; cp -a $E/pristine-diverged $E/t7base; cd $E/t7base
  GIT_COMMITTER_DATE=2026-11-22T10:08:30+08:00 git switch -q topic
  GIT_COMMITTER_DATE=$T_REBASE git rebase main >/dev/null 2>&1
  T1p=$(git rev-parse topic~1); T2p=$(git rev-parse topic)
  git switch -q -c tmpX $T1p
  sed -i 's|#include <stdlib.h>|#include <stdlib.h> /* kept by hand */|' src/main.c
  git add src/main.c
  GIT_AUTHOR_DATE=$FIXED GIT_COMMITTER_DATE=$FIXED git commit -q -m 'X: T1 picked, edited by hand'
  X=$(git rev-parse HEAD)
  git switch -q topic
}
prep
case_args() { case $1 in
  1a) BASE=06dd411; OURS=43f3e3f;;
  1b) BASE=b945320; OURS=43f3e3f;;
  2a) BASE=06dd411; OURS=${X:0:7};;
  2b) BASE=b945320; OURS=${X:0:7};; esac; THEIRS=8b65486; }
if [ $MODE = gdb ]; then
  case_args $2
  rm -rf $E/t7-$2; cp -a $E/t7base $E/t7-$2; cd $E/t7-$2
  echo "# 情形 $2: git merge-tree --write-tree --merge-base=$BASE $OURS $THEIRS  (调试器下运行)"
  /home/lima.guest/lab/deep/tools/gdbrun.sh $E/gdb/g-T7.gdb -- git merge-tree --write-tree --merge-base=$BASE $OURS $THEIRS
  exit 0
fi
cd $E/t7base
echo "################ 准备 (名字 / 树 / src/main.c)"
run git log --graph --oneline --all
for n in "b945320 B" "06dd411 旧T1" "8b65486 旧T2" "43f3e3f T1'" "9aaa672 T2'" "4f4995a M2" "${X:0:7} X"; do set -- $n
  echo "$2 = $(git rev-parse $1)  tree=$(git rev-parse $1^{tree})  src/main.c=$(git rev-parse $1:src/main.c)"; done
echo "# 说明: 每种情形都从 t7base 新 cp -a 一份运行, 所以新增对象互不影响"
echo "# X 的 src/main.c 全文:"; git cat-file -p tmpX:src/main.c
for c in 1a 1b 2a 2b; do
  case_args $c
  echo; echo "################ 情形 $c: ours=$OURS theirs=$THEIRS merge-base=$BASE"
  rm -rf $E/t7-$c; cp -a $E/t7base $E/t7-$c; cd $E/t7-$c
  find .git/objects -type f | sort > /tmp/ex3_t7_before
  echo "\$ git count-objects -v   (前)"; git count-objects -v | head -2
  echo "\$ git merge-tree --write-tree --merge-base=$BASE $OURS $THEIRS"
  git merge-tree --write-tree --merge-base=$BASE $OURS $THEIRS >/tmp/ex3_t7_out 2>/tmp/ex3_t7_err; rc=$?
  echo "--- stdout:"; cat /tmp/ex3_t7_out; echo "--- stderr:"; cat /tmp/ex3_t7_err; echo "--- 退出码: $rc"
  T=$(head -1 /tmp/ex3_t7_out); echo "# 输出的树名: $T"
  echo "\$ git count-objects -v   (后)"; git count-objects -v | head -2
  find .git/objects -type f | sort > /tmp/ex3_t7_after
  echo "# 新增对象文件 (diff):"; diff /tmp/ex3_t7_before /tmp/ex3_t7_after | grep '^>' | while read _ f; do h=$(echo $f | sed 's|.git/objects/||; s|/||'); echo "$f  $(git cat-file -t $h)"; done
  echo "\$ git ls-tree -r $T"; git ls-tree -r $T
  echo "\$ git cat-file -p $T:src/main.c"; git cat-file -p $T:src/main.c
  cd $E
done
