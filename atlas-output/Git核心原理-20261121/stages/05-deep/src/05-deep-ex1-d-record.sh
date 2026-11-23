#!/bin/bash
# 例一 d: 用 strace 录下真实 push 里两条管道上的字节, 供之后用 gdb 单独重放 pack-objects / receive-pack
E=/home/lima.guest/lab/deep/ex1; . $E/lib.sh
T=2026-11-22T10:01:00+08:00
export GIT_AUTHOR_DATE=$T GIT_COMMITTER_DATE=$T
mkdir -p $E/raw $E/rec
fresh rec-push S2
R=$E/runs/rec-push
echo "# 目录 <RUN>=$R"
echo '$ strace -f -y -s 100000 -e trace=read,write,execve -o raw git push origin main'
strace -f -y -s 100000 -e trace=read,write,execve -o $E/raw/rec.raw git push origin main 2>&1
echo "# raw 行数: $(wc -l < $E/raw/rec.raw)"
echo '$ python3 record.py raw rec/'
python3 $E/record.py $E/raw/rec.raw $E/rec 2>&1 | sed "s|$R|<RUN>|g"
echo
echo "# 验证: 手工用录下的 stdin 重跑 pack-objects (在同一个仓库 S2 的新副本里), 输出应与 request 里的 pack 部分逐字节相同"
fresh rec-po S2
run "git pack-objects --all-progress-implied --revs --stdout --thin --delta-base-offset -q < $E/rec/packobj.in > $E/rec/pack.byhand"
run "cmp $E/rec/pack.bin $E/rec/pack.byhand && echo 'pack 完全相同'"
run "ls -l $E/rec | awk '{print \$5, \$9}'"
run "xxd $E/rec/pack.bin | head -3"
