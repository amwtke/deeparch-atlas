#!/bin/bash
# 任务5: 引用。mk_A + mk_B 后, 在 gdb / strace 下跑 git branch x
run() { echo "\$ $*"; eval "$@" 2>&1; echo "# exit=$?"; }
. /home/lima.guest/lab/deep/tools/base.sh
M=/home/lima.guest/lab/deep/map
G=/home/lima.guest/lab/deep/tools/gdbrun.sh
filt() { grep -v '^\[Inferior\|^\[Thread\|libthread_db\|^Using host\|^Breakpoint [0-9]* at\|^\[Detaching'; }
mk_A $M/repoAB >/dev/null; mk_B
echo "# 一、磁盘上的引用 (branch x 创建之前)"
run "cat .git/HEAD"
run "find .git/refs .git/logs -type f | sort"
run "cat .git/refs/heads/main"
run "cat .git/logs/HEAD"
run "ls .git/packed-refs 2>&1"
echo "# 二、strace: git branch x 碰到的引用相关文件 (openat / rename / write 只保留 refs、logs、lock 相关行)"
chmod -R u+w $M/repoAB-strace 2>/dev/null; rm -rf $M/repoAB-strace; cp -r $M/repoAB $M/repoAB-strace
( cd $M/repoAB-strace && strace -f -e trace=openat,rename,renameat,renameat2,unlink,unlinkat,write -o $M/strace-branch.txt git branch x; )
run "grep -n 'refs/heads\\|logs/\\|\\.lock\\|HEAD\\|packed-refs\\|rename' $M/strace-branch.txt | grep -v ENOENT | cut -c1-220"
echo "# 与上面 strace 对应的 ENOENT 行 (检查 x 是否已存在 / packed-refs 是否存在):"
run "grep -n 'ENOENT' $M/strace-branch.txt | grep 'refs\\|logs\\|packed' | cut -c1-200"
echo "# 三、gdb 下跑 git branch x"
echo "\$ gdbrun.sh 05-map-refs.gdb -- git branch x"
$G $M/src/05-map-refs.gdb -- git branch x 2>&1 | filt | cut -c1-330
echo
run "cat .git/refs/heads/x"
run "cat .git/logs/refs/heads/x"
run "git log --oneline --decorate -n 2"
echo
echo "# 三b、HEAD 怎样被解析: git rev-parse HEAD"
echo "\$ gdbrun.sh 05-map-refs-head.gdb -- git rev-parse HEAD"
$G $M/src/05-map-refs-head.gdb -- git rev-parse HEAD 2>&1 | filt | cut -c1-260
echo
echo "# 四、ref_store 的结构 (在另一个新仓库里再跑一次 git branch y, 在 ref_transaction_commit 处看结构)"
echo "\$ gdbrun.sh 05-map-refs-struct.gdb -- git branch y"
$G $M/src/05-map-refs-struct.gdb -- git branch y 2>&1 | filt | cut -c1-600
