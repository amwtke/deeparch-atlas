#!/bin/bash
# 任务3: 内存里的对象模型。mk_A + mk_B 之后, 在 gdb 下跑 git log -1 --stat 和 git hash-object -w
run() { echo "\$ $*"; eval "$@" 2>&1; echo "# exit=$?"; }
. /home/lima.guest/lab/deep/tools/base.sh
M=/home/lima.guest/lab/deep/map
G=/home/lima.guest/lab/deep/tools/gdbrun.sh
filt() { grep -v '^\[Inferior\|^\[Thread\|libthread_db\|^Using host\|^Breakpoint [0-9]* at\|^\[Detaching'; }
mk_A $M/repoAB >/dev/null; mk_B
echo "# 仓库状态:"
run "git log --oneline"
run "git cat-file -p HEAD"
run "git cat-file -p HEAD^{tree}"
echo "# sizeof 各结构 (gdb 里算, 不跑程序, 只读符号):"
cat > $M/src/05-map-sizeof.gdb <<'EOT'
printf "sizeof(struct object_id)=%d\n", sizeof(struct object_id)
printf "sizeof(struct object)=%d\n", sizeof(struct object)
printf "sizeof(struct blob)=%d\n", sizeof(struct blob)
printf "sizeof(struct tree)=%d\n", sizeof(struct tree)
printf "sizeof(struct commit)=%d\n", sizeof(struct commit)
printf "sizeof(struct tag)=%d\n", sizeof(struct tag)
printf "sizeof(struct cache_entry)=%d\n", sizeof(struct cache_entry)
printf "sizeof(struct stat_data)=%d\n", sizeof(struct stat_data)
printf "sizeof(struct index_state)=%d\n", sizeof(struct index_state)
printf "sizeof(struct ondisk_cache_entry)=%d\n", sizeof(struct ondisk_cache_entry)
printf "sizeof(struct cmd_struct)=%d\n", sizeof(struct cmd_struct)
printf "sizeof(struct repository)=%d\n", sizeof(struct repository)
printf "GIT_MAX_RAWSZ=%d  OBJ_COMMIT=%d OBJ_TREE=%d OBJ_BLOB=%d OBJ_TAG=%d\n", 32, OBJ_COMMIT, OBJ_TREE, OBJ_BLOB, OBJ_TAG
ptype struct object
ptype struct commit
ptype struct tree
ptype struct blob
ptype struct object_id
EOT
/home/lima.guest/lab/deep/gdb16/bin/gdb -nx -batch -iex 'set pagination off' -x $M/src/05-map-sizeof.gdb /home/lima.guest/lab/deep/inst/bin/git 2>&1
echo
echo "\$ gdbrun.sh 05-map-objects.gdb -- git log -1 --stat   (cwd=repoAB)"
$G $M/src/05-map-objects.gdb -- git log -1 --stat 2>&1 | filt
echo
echo
echo "# 遍历所有对象: tree 和 blob 怎样被创建/解析 (rev-list --objects 会走 lookup_blob、parse_object_buffer 解析 tree)"
echo "\$ gdbrun.sh 05-map-objects3.gdb -- git rev-list --objects HEAD"
$G $M/src/05-map-objects3.gdb -- git rev-list --objects HEAD 2>&1 | filt | cut -c1-240
echo "# 写一个新 blob, 看对象头 'blob 12\\0' 在哪里生成、怎么写盘"
printf 'hello world\n' > $M/hello.txt
echo "\$ gdbrun.sh 05-map-objects2.gdb -- git hash-object -w ../hello.txt"
$G $M/src/05-map-objects2.gdb -- git hash-object -w $M/hello.txt 2>&1 | filt
run "git cat-file -t 3b18e512dba79e4c8300dd08aeb37f8e728b8dad"
