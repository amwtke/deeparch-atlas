#!/bin/bash
# ex3 R3: 快进情形。main=B, topic=T2, main 上没有新提交。记录: 前后状态、strace、调试器
# 用法: cd /tmp && limactl copy 05-deep-ex3-ff.gdb git-lab:.../ex3/gdb/ff.gdb 后, limactl shell git-lab bash -s < 本脚本 (见驱动)
. /home/lima.guest/lab/deep/ex3/lib.sh
fresh ffa ff
echo "################ R3 plain: 快进"
run git log --graph --oneline --all
run "echo main: \$(cat .git/refs/heads/main); echo topic: \$(cat .git/refs/heads/topic)"
objs > /tmp/ex3_ff_before
run "wc -l < /tmp/ex3_ff_before"
run "cp .git/logs/HEAD /tmp/ex3_ff_logHEAD; cp .git/logs/refs/heads/main /tmp/ex3_ff_logmain"
run "ls -l --time-style=+ .git/index | awk '{print \$5, \$6}'"
run "GIT_AUTHOR_DATE=$T_MERGE GIT_COMMITTER_DATE=$T_MERGE git merge topic -m 'merge topic'"
run git log --graph --oneline --all
run "echo main: \$(cat .git/refs/heads/main); echo topic: \$(cat .git/refs/heads/topic); echo ORIG_HEAD: \$(cat .git/ORIG_HEAD)"
objs > /tmp/ex3_ff_after
run "wc -l < /tmp/ex3_ff_after"
run "diff /tmp/ex3_ff_before /tmp/ex3_ff_after && echo '# 对象列表完全相同: 没有任何新对象'"
run "diff /tmp/ex3_ff_logHEAD .git/logs/HEAD"
run "diff /tmp/ex3_ff_logmain .git/logs/refs/heads/main"
run "git cat-file -p HEAD | head -3"
run "git status --short; ls .git | tr '\n' ' '; echo"
run "ls .git/MERGE_HEAD .git/AUTO_MERGE 2>&1"
run "git rev-parse main topic main^{tree} topic^{tree}"

echo
echo "################ R3 strace: 对象目录里有没有写入"
fresh ffb ff
GIT_AUTHOR_DATE=$T_MERGE GIT_COMMITTER_DATE=$T_MERGE strace -f -ttt -s 200 -e trace=openat,rename,renameat,renameat2,unlink,unlinkat,mkdirat,linkat,execve,clone,clone3 -o /tmp/ex3_ff.raw git merge topic -m 'merge topic' 2>&1
run "grep -c . /tmp/ex3_ff.raw"
echo "# 写入/创建类调用 (O_CREAT 或 O_WRONLY / rename / unlink / mkdir / link / execve / clone), 去掉 .git/config 与库文件:"
grep -E 'O_CREAT|O_WRONLY|O_RDWR|rename|unlink|mkdirat|linkat|execve|clone' /tmp/ex3_ff.raw | grep -v -E '/lib/|/usr/lib|ld\.so|/proc/|locale|gconv' | sed -e 's|AT_FDCWD, ||' | cut -c1-200
echo "# .git/objects 下 O_CREAT 的次数: $(grep -c 'objects/.*O_CREAT' /tmp/ex3_ff.raw)"
echo "# 读了哪些对象文件:"
grep -E 'openat\(AT_FDCWD, "\.git/objects/[0-9a-f]{2}/' /tmp/ex3_ff.raw | grep -v ENOENT | sed -e 's|.*objects/||' -e 's|".*||' | sort | uniq -c

echo
echo "################ R3 调试器: 哪些函数被调用"
fresh ffc ff
export GIT_AUTHOR_DATE=$T_MERGE GIT_COMMITTER_DATE=$T_MERGE
/home/lima.guest/lab/deep/tools/gdbrun.sh $E/gdb/ff.gdb -- git merge topic -m 'merge topic' | grep -v "^Breakpoint"
