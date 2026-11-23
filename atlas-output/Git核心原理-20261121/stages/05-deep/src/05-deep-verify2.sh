#!/bin/bash
# 补充: 5 中 write_object_file 不是函数, 找等价物; 并确认 -O0 -g3 确实生效
run() { echo "\$ $*"; eval "$@" 2>&1; echo "# exit=$?"; }
G=/home/lima.guest/lab/deep/inst/bin/git
cd /home/lima.guest/lab/deep/git-2.53.0
echo "# write_object_file 在 2.53 里是 odb.h 的注释/宏? 搜源码"
run "grep -rn 'write_object_file' --include=*.h . | head"
run "grep -n 'odb_write_object' odb.h | head"
run "gdb -batch -ex 'info functions write_loose_object' -ex 'info functions odb_write_object' -ex 'info functions ^write_object_file' $G"
run "gdb -batch -ex 'info line odb_write_object_ext' -ex 'info line write_loose_object' -ex 'info line write_loose_object_common' -ex 'info line cmd_commit' -ex 'info line cmd_push' -ex 'info line receive_pack' -ex 'info line cmd_receive_pack' -ex 'info line cmd_rebase' -ex 'info line merge_ort_recursive' -ex 'info line merge_incore_nonrecursive' -ex 'info line cmd_merge' $G"
run "gdb -batch -ex 'info functions sequencer_' $G | head -30"
echo "# DWARF producer: 确认 -O0 -g3"
run "readelf --debug-dump=info $G 2>/dev/null | grep -m1 DW_AT_producer"
run "readelf -S $G | grep -c debug_macro"
