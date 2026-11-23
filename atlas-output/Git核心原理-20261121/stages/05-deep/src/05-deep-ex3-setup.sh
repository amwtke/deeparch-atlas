#!/bin/bash
# ex3 准备: 在虚拟机里建共用的函数库 lib.sh 和三份原始仓库(diverged / ff / conflict)
# 用法: cd /tmp && limactl shell git-lab bash -s < 05-deep-ex3-setup.sh
E=/home/lima.guest/lab/deep/ex3
mkdir -p $E; cd $E
cat > $E/lib.sh <<'EOT'
E=/home/lima.guest/lab/deep/ex3
. /home/lima.guest/lab/deep/tools/base.sh
run() { echo "\$ $*"; eval "$@" 2>&1; }
# fresh <新目录名> <原始仓库名>: 从原始仓库 cp -a 一份新的并 cd 进去
fresh() { rm -rf $E/$1; cp -a $E/pristine-$2 $E/$1; cd $E/$1; }
objs() { git cat-file --batch-all-objects --batch-check='%(objectname) %(objecttype)' | sort; }
# 固定时间
T_MERGE=2026-11-22T10:09:00+08:00
T_REBASE=2026-11-22T10:10:00+08:00
EOT
. $E/lib.sh
echo "# git: $(git --version) at $(command -v git)"
echo "# 1. pristine-diverged: mk_A + mk_B + mk_diverged (结束时在 main 上)"
mk_A $E/pristine-diverged >/dev/null; mk_B; mk_diverged
git log --graph --oneline --all
echo "# 2. pristine-ff: 复制一份, main 重置到 B, topic 仍是 T2 (main 上没有新提交)"
rm -rf $E/pristine-ff; cp -a $E/pristine-diverged $E/pristine-ff; cd $E/pristine-ff
git reset -q --hard b945320
git log --graph --oneline --all
echo "# 3. pristine-conflict: mk_diverged 之后 mk_conflict"
mk_A $E/pristine-conflict >/dev/null; mk_B; mk_diverged; mk_conflict
git log --graph --oneline --all
echo "# 4. 文件内容 (diverged, main 上)"
cd $E/pristine-diverged
for c in b945320 4f4995a 06dd411 8b65486; do echo "## src/main.c at $c"; git show $c:src/main.c; done
echo "## 树名"
for c in b945320 cc94b12 4f4995a 06dd411 8b65486; do echo "$c tree=$(git rev-parse $c^{tree})"; done
