#!/bin/bash
# 任务4: 内存里的索引。mk_A + mk_B 后, 看磁盘上的 .git/index, 再在 gdb 下跑 git status 看 index_state
run() { echo "\$ $*"; eval "$@" 2>&1; echo "# exit=$?"; }
. /home/lima.guest/lab/deep/tools/base.sh
M=/home/lima.guest/lab/deep/map
G=/home/lima.guest/lab/deep/tools/gdbrun.sh
filt() { grep -v '^\[Inferior\|^\[Thread\|libthread_db\|^Using host\|^Breakpoint [0-9]* at\|^\[Detaching'; }
mk_A $M/repoAB >/dev/null; mk_B
echo "# 一、磁盘上的索引文件"
run "ls -l .git/index"
run "xxd .git/index | head -12"
echo "# 头 12 字节: 44495243 = 'DIRC';  00000002 = 版本 2;  00000005 = 5 个条目"
run "git ls-files --stage"
run "git ls-files --debug"
run "strings -n 4 .git/index | grep -n 'TREE\\|docs\\|src' | head"
run "git ls-files --format='%(objectmode) %(objectname) %(stage) %(path)'"
echo "# 索引文件尾部: TREE 扩展 (4 字节名 'TREE', 4 字节长度, 内容 '5 2\\n' + 根 tree 的 20 字节名 + 子目录 'src\\0 3 0\\n' + 20 字节 ...), 最后 20 字节是整个文件的 SHA-1"
run "xxd -s 0x150 .git/index"
echo "# 二、gdb 下跑 git status, 在索引读完处停下"
echo "\$ gdbrun.sh 05-map-index.gdb -- git status --short"
$G $M/src/05-map-index.gdb -- git status --short 2>&1 | filt | cut -c1-400
