#!/bin/bash
# S1: 快照在磁盘上是什么。用法(在虚拟机里): 07-btrfs-s1.sh <run1|run2> [a|b]   (a = 五个文件的小项目; b = 带 20 KB 和 200 KB 文件的额外实验; 各用一个全新的文件系统, 日志分开)
. "$(dirname "$(readlink -f "$0")")/07-btrfs-lib.sh"

report() { # $1=标签; 对当前存在的 proj / snap1 各做一遍同样的检查
  local v ex=""
  say "---------------- $1 ----------------"
  sync_fs
  say "子卷列表: -p 父子卷 ID, -g 当前 generation, -c 创建时 generation, -u UUID, -q 来源(parent) UUID, -R received UUID"
  c sudo btrfs subvolume list -pguqRc $MNT
  for v in proj snap1; do [ -d $MNT/$v ] && ex="$ex $v"; done
  for v in $ex; do c sudo btrfs subvolume show $MNT/$v; done
  c ls -la $MNT
  for v in $ex; do cs "stat -c 'name=%n inode=%i dev=%d(hex %D) blocks=%b size=%s links=%h' $MNT/$v/README.md $MNT/$v/src/main.c $MNT/$v"; done
  for v in $ex; do cs "cd $MNT/$v && sha1sum README.md docs/guide.md src/main.c src/util.c src/util.h"; done
  for v in $ex; do c sudo btrfs filesystem du -s $MNT/$v; done
  [ "$ex" = " proj snap1" ] && c sudo btrfs filesystem du -s $MNT/proj $MNT/snap1
  for v in $ex; do c sudo btrfs filesystem du $MNT/$v; done
  [ "$ex" = " proj snap1" ] && c sudo btrfs filesystem du $MNT/proj $MNT/snap1
  c sudo btrfs filesystem df $MNT
  c sudo btrfs filesystem usage -b $MNT
  for v in $ex; do cs "cd $MNT/$v && filefrag README.md docs/guide.md src/main.c src/util.c src/util.h"; done
  for v in $ex; do c filefrag -v $MNT/$v/README.md; done
}

main_a() {
  setup_fs s1; env_info
  mk_small_src $RUN/src; mk_subvol proj $RUN/src
  say "proj = 小项目的五个文件(README.md docs/guide.md src/main.c src/util.c src/util.h), 没有 .git"
  report "快照之前(只有 proj)"
  say "================ 建快照 ================"
  cd $MNT
  c btrfs subvolume snapshot proj snap1
  report "快照之后(proj 和 snap1)"
  say "================ 快照可写吗: 往 snap1/README.md 追加一行 ================"
  cs "cat $MNT/proj/README.md; echo ----; cat $MNT/snap1/README.md"
  cs "echo 'line added in snap1' >> $MNT/snap1/README.md; echo exit=\$?"
  cs "echo '== proj/README.md =='; cat $MNT/proj/README.md; echo '== snap1/README.md =='; cat $MNT/snap1/README.md"
  cs "cd $MNT && sha1sum proj/README.md snap1/README.md"
  say "追加之后、sync 之前(文件还没落盘, filefrag 可能显示 delalloc)"
  c filefrag -v $MNT/proj/README.md
  c filefrag -v $MNT/snap1/README.md
  c sudo btrfs filesystem du $MNT/proj/README.md $MNT/snap1/README.md
  say "sync 之后"
  sync_fs
  c filefrag -v $MNT/proj/README.md
  c filefrag -v $MNT/snap1/README.md
  c sudo btrfs filesystem du $MNT/proj/README.md $MNT/snap1/README.md
  c sudo btrfs filesystem du -s $MNT/proj $MNT/snap1
  say "未改动的 src/main.c 在两边"
  c filefrag -v $MNT/proj/src/main.c
  c filefrag -v $MNT/snap1/src/main.c
  c sudo btrfs filesystem du $MNT/proj/src/main.c $MNT/snap1/src/main.c
  c sudo btrfs subvolume list -pguqRc $MNT
  say "================ 只读快照: btrfs subvolume snapshot -r ================"
  c btrfs subvolume snapshot -r proj snap-ro
  c sudo btrfs subvolume show $MNT/snap-ro
  c btrfs property get -ts $MNT/snap-ro ro
  c btrfs property get -ts $MNT/snap1 ro
  say "往只读快照里写: 追加、新建文件、删文件、建目录、chmod"
  cs "echo 'x' >> $MNT/snap-ro/README.md; echo exit=\$?"
  cs "touch $MNT/snap-ro/newfile; echo exit=\$?"
  cs "rm $MNT/snap-ro/README.md; echo exit=\$?"
  cs "mkdir $MNT/snap-ro/newdir; echo exit=\$?"
  cs "chmod 600 $MNT/snap-ro/README.md; echo exit=\$?"
  cs "cat $MNT/snap-ro/README.md; ls $MNT/snap-ro"
  c sudo btrfs subvolume list -pguqRc $MNT
}
main_b() {
  setup_fs s1b; env_info
  mk_small_src $RUN/src
  say "================ S1b: 带不是 inline 的文件时, 数据区段共享吗(额外实验) ================"
  say "projx = 小项目五个文件 + medium.txt(20000 字节, 400 行 x 50 字节) + big.txt(200000 字节, 4000 行 x 50 字节); 先 sync 再建快照 snapx"
  mk_subvol projx $RUN/src
  mkbig $MNT/projx/big.txt 0
  head -400 $MNT/projx/big.txt > $MNT/projx/medium.txt
  sync_fs
  cd $MNT
  c btrfs subvolume snapshot projx snapx
  sync_fs
  cs "cd $MNT && stat -c 'name=%n inode=%i dev=%d(hex %D) blocks=%b size=%s' projx/medium.txt snapx/medium.txt projx/big.txt snapx/big.txt projx/README.md snapx/README.md"
  c filefrag -v $MNT/projx/medium.txt
  c filefrag -v $MNT/snapx/medium.txt
  c filefrag -v $MNT/projx/big.txt
  c filefrag -v $MNT/snapx/big.txt
  c filefrag -v $MNT/projx/README.md
  c filefrag -v $MNT/snapx/README.md
  c sudo btrfs filesystem du -s $MNT/projx
  c sudo btrfs filesystem du -s $MNT/snapx
  c sudo btrfs filesystem du -s $MNT/projx $MNT/snapx
  c sudo btrfs filesystem du $MNT/projx $MNT/snapx
  c sudo btrfs filesystem usage -b $MNT
  cs "cd $MNT && sha1sum projx/medium.txt snapx/medium.txt projx/big.txt snapx/big.txt"
}
if [ "${2:-a}" = a ]; then (main_a) 2>&1 | filt > $LOGDIR/SB-S1-snapshot-$1.log
else (main_b) 2>&1 | filt > $LOGDIR/SB-S1b-extents-$1.log; fi
