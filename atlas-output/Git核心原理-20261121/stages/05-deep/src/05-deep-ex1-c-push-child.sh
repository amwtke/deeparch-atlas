#!/bin/bash
# 例一 c: 单独重放 push 的子进程, 用 gdb 看内部。用法: bash -s -- <packobj|unpack|revlist|recv> < 本脚本
# 输入全部来自 D1-d-record.log 里 strace 录下的字节 (ex1/rec/)
W=$1
E=/home/lima.guest/lab/deep/ex1; . $E/lib.sh
G=/home/lima.guest/lab/deep/tools/gdbrun.sh
T=2026-11-22T10:01:00+08:00
export GIT_AUTHOR_DATE=$T GIT_COMMITTER_DATE=$T
case $W in
packobj)
  fresh gdb-po S2
  echo "# 目录 <RUN>=$E/runs/gdb-po (发送端仓库, 与 push 时相同)"
  echo '$ gdbrun.sh packobj.gdb -- git pack-objects --all-progress-implied --revs --stdout --thin --delta-base-offset -q   (stdin=rec/packobj.in, stdout=rec/pack.gdbrun)'
  $G $E/packobj.gdb -- git pack-objects --all-progress-implied --revs --stdout --thin --delta-base-offset -q 2>&1 | sed "s|$E/runs/gdb-po|<RUN>|g"
  echo "# 输出 pack 与 strace 录到的是否相同:"
  run "cmp $E/rec/pack.gdbrun $E/rec/pack.bin && echo 相同"
  ;;
unpack)
  fresh gdb-un S2
  cd $E/runs/gdb-un/remote.git || exit 1
  Q=$PWD/objects/tmp_objdir-incoming-REPLAY
  mkdir -p $Q/pack
  export GIT_OBJECT_DIRECTORY=$Q GIT_ALTERNATE_OBJECT_DIRECTORIES=$PWD/objects GIT_QUARANTINE_PATH=$Q
  echo "# 目录 <RUN>=$E/runs/gdb-un ; 手工建隔离目录 <RUN>/remote.git/objects/tmp_objdir-incoming-REPLAY, 环境变量照 D1-d-push-trace.log 里 receive-pack 传给 unpack-objects 的那三个"
  echo '$ gdbrun.sh unpack.gdb -- git unpack-objects --pack_header=2,4 -q   (stdin=rec/unpack.in, 在 remote.git 目录里运行)'
  $G $E/unpack.gdb -- git unpack-objects --pack_header=2,4 -q 2>&1 | sed "s|$E/runs/gdb-un|<RUN>|g"
  echo "# 跑完后: 隔离目录里的文件 / 正式 objects 里的松散对象个数 (仍是 7 个, 新对象只在隔离目录):"
  run "cd $E/runs/gdb-un/remote.git && find objects/tmp_objdir-incoming-REPLAY -type f | sort; echo ---; find objects -maxdepth 2 -type f -path 'objects/??/*' | sort | wc -l"
  ;;
revlist)
  fresh gdb-rl S2
  cd $E/runs/gdb-rl/remote.git || exit 1
  # 先把对象放进隔离目录 (真实接收端此时的状态), 再跑连通性检查
  Q=$PWD/objects/tmp_objdir-incoming-REPLAY
  mkdir -p $Q/pack
  (export GIT_OBJECT_DIRECTORY=$Q GIT_ALTERNATE_OBJECT_DIRECTORIES=$PWD/objects; git unpack-objects --pack_header=2,4 -q < $E/rec/unpack.in)
  export GIT_OBJECT_DIRECTORY=$Q GIT_ALTERNATE_OBJECT_DIRECTORIES=$PWD/objects GIT_QUARANTINE_PATH=$Q
  echo "# 目录 <RUN>=$E/runs/gdb-rl/remote.git ; 对象已在隔离目录, refs/heads/main 仍是 1fc4a4e (和 receive-pack 做连通性检查时一样)"
  echo '$ gdbrun.sh revlist.gdb -- git rev-list --objects --stdin --not --exclude-hidden=receive --all --quiet --alternate-refs   (stdin=rec/revlist.in)'
  $G $E/revlist.gdb -- git rev-list --objects --stdin --not --exclude-hidden=receive --all --quiet --alternate-refs 2>&1 | sed "s|$E/runs/gdb-rl|<RUN>|g"
  ;;
recv)
  fresh gdb-recv S2
  rm -f $E/rec/recv.stdout
  echo "# 目录 <RUN>=$E/runs/gdb-recv ; 在 remote.git 的父目录运行 git receive-pack remote.git (实际由 gdb 命令文件里的 run 行给出绝对路径)"
  echo '$ gdbrun.sh recv.gdb -- git receive-pack <RUN>/remote.git   (stdin=rec/request.bin 573 字节, stdout=rec/recv.stdout)'
  cd $E/runs/gdb-recv
  $G $E/recv.gdb -- git receive-pack x 2>&1 | sed "s|$E/runs/gdb-recv|<RUN>|g"
  echo "# receive-pack 写给发送端的字节 (rec/recv.stdout, 前 400 字节, cat -v):"
  head -c 400 $E/rec/recv.stdout | cat -v; echo
  echo "# 远端结果:"
  run "git -C $E/runs/gdb-recv/remote.git log --oneline main; ls $E/runs/gdb-recv/remote.git/objects"
  ;;
esac
