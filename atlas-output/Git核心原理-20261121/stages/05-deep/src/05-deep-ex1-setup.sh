#!/bin/bash
# 例一准备: 建模板 S0(A + 远端已有 A + 工作目录里有 docs/guide.md), S1(S0 + git add), S2(S1 + git commit)
# 用法(Mac): 先 limactl copy 05-deep-ex1-lib.sh / 05-deep-ex1-idxdump.py 到 VM 的 ex1/ 目录, 再 limactl shell git-lab bash -s < 本脚本
E=/home/lima.guest/lab/deep/ex1
mkdir -p $E; . $E/lib.sh
echo "# 例一模板 S0/S1/S2; 每个模板里有 work/ 和 remote.git/"
run "rm -rf $E/S0 $E/S1 $E/S2 $E/runs; mkdir -p $E/S0"
mk_A $E/S0/work
run "git log --oneline"
run "git init -q --bare -b main $E/S0/remote.git"
run "git remote add origin $E/S0/remote.git"
run "git push -q origin main"
run "git -C $E/S0/remote.git log --oneline main"
run "write_guide; cat docs/guide.md; git status --short"
echo "# 等 2 秒, 让文件时间戳早于之后写的 index (避免 racy-git 的涂抹)"
sleep 2; git update-index -q --refresh
echo "# S1 = S0 + git add docs/guide.md (不跟踪)"
fresh s1build S0; cp -a $E/runs/s1build $E/S1
git -C $E/S1/work remote set-url origin $E/S1/remote.git
git -C $E/S1/work add docs/guide.md; sleep 2; git -C $E/S1/work update-index -q --refresh
run "git -C $E/S1/work status --short"
echo "# S2 = S1 + git commit (固定时间, 不跟踪)"
cp -a $E/S1 $E/S2; git -C $E/S2/work remote set-url origin $E/S2/remote.git
cd $E/S2/work
T=2026-11-22T10:01:00+08:00
GIT_AUTHOR_DATE=$T GIT_COMMITTER_DATE=$T git commit -q -m 'B: add guide'
run "git log --oneline"
run "git rev-parse HEAD   # 期望 b945320..."
run "git -C $E/S2/remote.git log --oneline main"
run "git status --short"
rm -rf $E/runs
