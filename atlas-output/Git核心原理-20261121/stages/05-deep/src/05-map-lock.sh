#!/bin/bash
# 任务7: 锁文件。看 git add 对 .git/index.lock 做了什么, 以及进程在持锁时被杀会怎样
run() { echo "\$ $*"; eval "$@" 2>&1; echo "# exit=$?"; }
. /home/lima.guest/lab/deep/tools/base.sh
M=/home/lima.guest/lab/deep/map
G=/home/lima.guest/lab/deep/tools/gdbrun.sh
filt() { grep -v '^\[Inferior\|^\[Thread\|libthread_db\|^Using host\|^Breakpoint [0-9]* at\|^\[Detaching'; }
mk_A $M/repoLock >/dev/null; mk_B
echo "# 一、strace: git add 新文件时 index.lock 的一生 (openat O_EXCL -> write -> renameat)"
printf 'new\n' > docs/new.md
strace -f -e trace=openat,write,renameat,renameat2,unlinkat -o $M/strace-add.txt git add docs/new.md
run "grep -n 'index\\|\\.lock' $M/strace-add.txt | cut -c1-200"
run "ls .git/index.lock 2>&1"
echo
echo "# 二、gdb 下跑 git add, 在 do_write_index 停下, 发 SIGTERM"
printf 'new2\n' > docs/new2.md
echo "\$ gdbrun.sh 05-map-lock-term.gdb -- git add docs/new2.md"
$G $M/src/05-map-lock-term.gdb -- git add docs/new2.md 2>&1 | filt | cut -c1-260
run "ls .git/index.lock 2>&1"
echo "# 锁已被信号处理函数 remove_tempfiles_on_signal 删掉; 索引没被改 (new2.md 没进索引):"
run "git ls-files docs"
echo
echo "# 三、同样的位置, 发 SIGKILL (信号处理函数不会运行)"
echo "\$ gdbrun.sh 05-map-lock-kill.gdb -- git add docs/new2.md"
$G $M/src/05-map-lock-kill.gdb -- git add docs/new2.md 2>&1 | filt | cut -c1-260
run "ls -l .git/index.lock 2>&1"
echo "# 锁文件留下了, 之后任何要写索引的命令都被拒绝:"
run "git add docs/new2.md"
echo "# 人工删掉遗留的锁后恢复正常:"
run "rm .git/index.lock && git add docs/new2.md && git ls-files docs"
echo
echo "# 四、在持锁时让进程自己 exit(3) (走 atexit)"
printf 'new3\n' > docs/new3.md
echo "\$ gdbrun.sh 05-map-lock-exit.gdb -- git add docs/new3.md"
$G $M/src/05-map-lock-exit.gdb -- git add docs/new3.md 2>&1 | filt | cut -c1-260
run "ls .git/index.lock 2>&1"
