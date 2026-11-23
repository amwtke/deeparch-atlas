#!/bin/bash
# S3: 快照之后改一个文件。用法(在虚拟机里): 07-btrfs-s3.sh <run1|run2>
. "$(dirname "$(readlink -f "$0")")/07-btrfs-lib.sh"

L2000='line 2000 XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX'   # 改动后的第 2000 行(50 字节含换行)
O2000='line 2000 abcdefghijklmnopqrstuvwxyz0123456789ABC'   # 原来的第 2000 行

look() { # $1=标签 $2,$3=两个子卷
  local a=$2 b=$3
  say "--- $1 ---"
  cs "cd $MNT && stat -c 'name=%n inode=%i dev=%d(hex %D) blocks=%b size=%s' $a/big.txt $b/big.txt"
  cs "cd $MNT && sha1sum $a/big.txt $b/big.txt"
  c sudo btrfs filesystem du $MNT/$a/big.txt $MNT/$b/big.txt
  c sudo btrfs filesystem du $MNT/$a/big.txt
  c sudo btrfs filesystem du $MNT/$b/big.txt
  c filefrag -v $MNT/$a/big.txt
  c filefrag -v $MNT/$b/big.txt
}

main() {
  setup_fs s3; env_info
  mk_big_src $RUN/src 1000; mk_subvol proj $RUN/src
  say "proj = n=1000 的项目(1000 个小文件, 20 个目录) + big.txt(4000 行 x 50 字节 = 200000 字节, 生成方式同 Subversion 实验 A3)"
  mkbig $MNT/proj/big.txt 0
  mkbig $RUN/big-changed.txt 2000
  cp $MNT/proj/big.txt $RUN/big-orig.txt
  sync_fs
  c wc -c $MNT/proj/big.txt
  c sha1sum $RUN/big-orig.txt $RUN/big-changed.txt
  cs "cmp $RUN/big-orig.txt $RUN/big-changed.txt | head -2; diff <(sed -n 2000p $RUN/big-orig.txt) <(sed -n 2000p $RUN/big-changed.txt)"
  say "第 2000 行从文件偏移 $((1999*50)) 开始, 50 字节"
  c filefrag -v $MNT/proj/big.txt
  say "================ 建快照 snap1(可写, 默认) ================"
  cd $MNT
  c btrfs subvolume snapshot proj snap1
  sync_fs
  look "快照之后、改之前" proj snap1
  say "================ (a) 在 proj 里原地改第 2000 行(同长度): dd conv=notrunc ================"
  sync_fs; w0=$(devw); g0=$(sbgen)
  cs "printf '%s\n' '$L2000' | dd of=$MNT/proj/big.txt bs=1 seek=$((1999*50)) count=50 conv=notrunc 2>&1"
  say "(此时还没 sync)"
  c filefrag -v $MNT/proj/big.txt
  sync_fs
  echo "MEASURE (a) 改 50 字节: sectors=$(( $(devw) - w0 )) bytes=$(( ($(devw) - w0)*512 )) sb_generation=$g0->$(sbgen)   (从 dd 之前的 sync 之后算起, 到 dd 之后 sync 为止)"
  look "(a) 改完并 sync 之后" proj snap1
  c sudo btrfs filesystem du -s $MNT/proj $MNT/snap1
  c sudo btrfs filesystem usage -b $MNT
  say "================ (b) 把 proj/big.txt 改回原内容(同样的 dd) ================"
  sync_fs
  w0=$(devw); g0=$(sbgen)
  cs "printf '%s\n' '$O2000' | dd of=$MNT/proj/big.txt bs=1 seek=$((1999*50)) count=50 conv=notrunc 2>&1"
  sync_fs
  echo "MEASURE (b) 改回: sectors=$(( $(devw) - w0 )) bytes=$(( ($(devw) - w0)*512 )) sb_generation=$g0->$(sbgen)"
  look "(b) 改回之后" proj snap1
  c sudo btrfs filesystem du -s $MNT/proj $MNT/snap1
  say "================ (e) 再改一次同样的 dd, 对照有无快照共享时的设备写量 ================"
  c btrfs subvolume snapshot proj snap2
  sync_fs
  w0=$(devw); g0=$(sbgen)
  cs "printf '%s\n' '$L2000' | dd of=$MNT/proj/big.txt bs=1 seek=$((1999*50)) count=50 conv=notrunc 2>&1"
  sync_fs
  echo "MEASURE (改 proj/big.txt 50 字节, 此时 proj 与 snap1、snap2 共享该文件) sectors=$(( $(devw) - w0 )) bytes=$(( ($(devw) - w0)*512 )) sb_generation=$g0->$(sbgen)"
  say "对照: 同样的文件内容放在一个没有任何快照的子卷 solo 里, 做同样的 dd, 量设备写量"
  sudo btrfs subvolume create $MNT/solo >/dev/null; sudo chown $ME $MNT/solo
  cp $RUN/big-orig.txt $MNT/solo/big.txt
  sync_fs
  c filefrag -v $MNT/solo/big.txt
  w0=$(devw); g0=$(sbgen)
  cs "printf '%s\n' '$L2000' | dd of=$MNT/solo/big.txt bs=1 seek=$((1999*50)) count=50 conv=notrunc 2>&1"
  sync_fs
  echo "MEASURE (改 solo/big.txt 50 字节, 没有快照) sectors=$(( $(devw) - w0 )) bytes=$(( ($(devw) - w0)*512 )) sb_generation=$g0->$(sbgen)"
  c filefrag -v $MNT/solo/big.txt
  c sudo btrfs filesystem du $MNT/solo/big.txt
  say "================ (c)(额外) 另一种改法: 用 shell 重写整个文件(截断后重写 200000 字节) ================"
  say "此刻 proj/big.txt = 已改(第 2000 行是 X), snap1/snap2 = 原内容; 先建 snap3 = 当前 proj"
  c btrfs subvolume snapshot proj snap3
  sync_fs
  w0=$(devw); g0=$(sbgen)
  mkbig $MNT/proj/big.txt 0
  sync_fs
  echo "MEASURE (c) mkbig 重写 proj/big.txt(改回原内容, 200000 字节, 截断重写) sectors=$(( $(devw) - w0 )) bytes=$(( ($(devw) - w0)*512 )) sb_generation=$g0->$(sbgen)"
  look "(c) 重写之后: proj 对 snap3(重写前的内容) 和 snap1(原内容)" proj snap3
  c sudo btrfs filesystem du $MNT/proj/big.txt $MNT/snap1/big.txt
  c filefrag -v $MNT/snap1/big.txt
  say "================ (d)(额外) 第三种改法: sed -i (写新文件再 rename 覆盖) ================"
  c btrfs subvolume snapshot proj snap4
  sync_fs
  w0=$(devw); g0=$(sbgen)
  cs "sed -i '2000s/abcdefghijklmnopqrstuvwxyz0123456789ABC/XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX/' $MNT/proj/big.txt"
  sync_fs
  echo "MEASURE (d) sed -i 改第 2000 行 sectors=$(( $(devw) - w0 )) bytes=$(( ($(devw) - w0)*512 )) sb_generation=$g0->$(sbgen)"
  look "(d) sed -i 之后: proj 对 snap4(改之前)" proj snap4
  c sudo btrfs subvolume list -pguq $MNT
}
(main) 2>&1 | filt > $LOGDIR/SB-S3-change-$1.log
