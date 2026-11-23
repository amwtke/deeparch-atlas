#!/bin/bash
# ex3 (e): 运行 05-mini-merge-rebase.py (已由驱动复制到 $E/mini.py), 与 git 自己的结果对照
. /home/lima.guest/lab/deep/ex3/lib.sh
PY="python3 -I $E/mini.py"
for W in merge rebase; do
  echo "################ 小程序: $W"
  fresh mini-$W diverged
  [ $W = rebase ] && GIT_COMMITTER_DATE=2026-11-22T10:08:30+08:00 git switch -q topic
  objs > /tmp/ex3_m_before
  run "git rev-parse main topic HEAD"
  echo "\$ $PY $W    (在仓库副本 mini-$W 里运行)"
  $PY $W $E/mini-$W | tee /tmp/ex3_m_$W.out
  run "git rev-parse main topic HEAD"
  echo "# 分支没有动. 新写入的对象 (类型 名字):"
  objs | comm -13 /tmp/ex3_m_before -
  echo
done
echo "################ git 自己的结果 (另两份新拷贝, 与 R1 / R2 同样的命令和固定时间)"
fresh gitm diverged
GIT_AUTHOR_DATE=$T_MERGE GIT_COMMITTER_DATE=$T_MERGE git merge topic -m 'merge topic' >/dev/null 2>&1
GM=$(git rev-parse HEAD); GMT=$(git rev-parse HEAD^{tree})
echo "git merge : commit=$GM tree=$GMT"
fresh gitr diverged
GIT_COMMITTER_DATE=2026-11-22T10:08:30+08:00 git switch -q topic
GIT_COMMITTER_DATE=$T_REBASE git rebase main >/dev/null 2>&1
R2=$(git rev-parse topic); R1=$(git rev-parse topic~1)
echo "git rebase: T1'=$R1 tree=$(git rev-parse topic~1^{tree})"
echo "git rebase: T2'=$R2 tree=$(git rev-parse topic^{tree})"
echo
echo "################ 对照"
cmp1() { # 名字 小程序值 git值
  if [ "$2" = "$3" ]; then echo "相同  $1: $2"; else echo "不同  $1: 小程序=$2 git=$3"; fi; }
MM=$(grep "RESULT merge" /tmp/ex3_m_merge.out | sed 's/.*commit=//'); MMT=$(grep "RESULT merge" /tmp/ex3_m_merge.out | sed 's/.*tree=\([0-9a-f]*\).*/\1/')
P1=$(grep "RESULT pick 06dd411" /tmp/ex3_m_rebase.out | sed 's/.*commit=//'); P1T=$(grep "RESULT pick 06dd411" /tmp/ex3_m_rebase.out | sed 's/.*tree=\([0-9a-f]*\).*/\1/')
P2=$(grep "RESULT pick 8b65486" /tmp/ex3_m_rebase.out | sed 's/.*commit=//'); P2T=$(grep "RESULT pick 8b65486" /tmp/ex3_m_rebase.out | sed 's/.*tree=\([0-9a-f]*\).*/\1/')
cmp1 "merge 的树" $MMT $GMT
cmp1 "merge 的提交" $MM $GM
cmp1 "rebase T1' 的树" $P1T $(cd $E/gitr; git rev-parse topic~1^{tree})
cmp1 "rebase T1' 的提交" $P1 $R1
cmp1 "rebase T2' 的树" $P2T $(cd $E/gitr; git rev-parse topic^{tree})
cmp1 "rebase T2' 的提交" $P2 $R2
cmp1 "merge 的树 vs rebase 最后一个的树 (小程序)" $MMT $P2T
echo
echo "# 提交文本逐字节比较 (小程序 vs git):"
cd $E/mini-merge;  echo "--- merge 提交, 小程序:"; git cat-file -p $MM | tee /tmp/ex3_a.txt; cd $E/gitm; echo "--- merge 提交, git:"; git cat-file -p $GM | tee /tmp/ex3_b.txt; diff /tmp/ex3_a.txt /tmp/ex3_b.txt && echo "# 文本相同"
cd $E/mini-rebase; echo "--- T2' 提交, 小程序:"; git cat-file -p $P2 | tee /tmp/ex3_a.txt; cd $E/gitr; echo "--- T2' 提交, git:"; git cat-file -p $R2 | tee /tmp/ex3_b.txt; diff /tmp/ex3_a.txt /tmp/ex3_b.txt && echo "# 文本相同"
