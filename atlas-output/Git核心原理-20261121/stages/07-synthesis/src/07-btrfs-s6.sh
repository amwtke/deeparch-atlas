#!/bin/bash
# S6: 被打断。用法(在虚拟机里): 07-btrfs-s6.sh <run标签>   (含计时, 只跑一次)
. "$(dirname "$(readlink -f "$0")")/07-btrfs-lib.sh"
PY="$(dirname "$(readlink -f "$0")")/07-btrfs-s6.py"

main() {
  setup_fs s6; env_info
  mk_big_src $RUN/src 5000; mk_subvol proj5000 $RUN/src
  sync_fs
  cs "find $MNT/proj5000 -type f | wc -l"
  say "---- 不打断时的耗时(各 3 次): snapshot / cp -a --reflink=always ----"
  for i in 1 2 3; do measure btrfs subvolume snapshot $MNT/proj5000 $MNT/t-snap-$i; done
  for i in 1 2 3; do measure cp -a --reflink=always $MNT/proj5000 $MNT/t-cp-$i; done
  say "---- 用 SIGKILL 打断 btrfs subvolume snapshot: 启动后等 0 / 0.5 / 1 / 1.5 / 2 / 3 / 5 ms 再 kill -9, 各 4 次 ----"
  say "(Python 的 Popen 到 exec 本身要占去约 1 ms 以上; 下面每行给出实际 kill 发出的时刻和进程结束的时刻)"
  c python3 -I $PY snap $MNT proj5000 0,0.5,1,1.5,2,3,5 4
  sync_fs
  cs "sudo btrfs subvolume list $MNT | grep -c 'k-snap-'"
  say "每个存在的 k-snap-N 里的文件个数(应该都是 5000)"
  cs "for d in $MNT/k-snap-*; do echo \$(basename \$d) \$(find \$d -type f | wc -l); done | awk '{print \$2}' | sort | uniq -c"
  say "---- 用 SIGKILL 打断 cp -a --reflink=always: 启动后等 10 / 20 / 30 / 40 / 50 / 60 ms 再 kill -9, 各 2 次 (不被打断时约 65 ms) ----"
  c python3 -I $PY cp $MNT proj5000 10,20,30,40,50,60 2
  sync_fs
  say "留下的东西: 对每个 k-cp-N 与源 proj5000 比较(cp 的目标目录本身就是副本)。diff -rq 把整个缺失的目录算一行, 所以另外列: 内容不同的文件数, 只在目标里有的条目数"
  for d in $MNT/k-cp-*; do
    diff -rq $MNT/proj5000 $d > $RUN/diff.out 2>&1
    echo "$(basename $d): 条目 $(find $d | wc -l), diff 行数 $(wc -l < $RUN/diff.out), 其中 differ $(grep -c ' differ$' $RUN/diff.out), 只在目标里 $(grep -c "^Only in $d" $RUN/diff.out)"
  done | sort -t- -k3 -n
  say "挑一个被打断的目标看内容: 已存在文件的内容是否与源相同(只比较已存在的文件)"
  cs "d=$MNT/k-cp-4; cd \$d && find . -type f | while read f; do cmp -s \$f $MNT/proj5000/\$f || echo DIFF \$f; done | wc -l"
  cs "cd $MNT/k-cp-4 && find . -type f | wc -l; find . -type f -size 0 | head; cd $MNT/k-cp-2 && find . -type f -size 0 | head"
  cs "diff -rq $MNT/proj5000 $MNT/k-cp-2 | head -5"
  c sudo btrfs filesystem usage -b $MNT
  say "================ scrub 和 check ================"
  c sudo btrfs scrub start -B $MNT
  c sudo btrfs scrub status $MNT
  c sudo btrfs device stats $MNT
  cd /; c sudo umount $MNT
  cs "mount | grep -c syn/mnt"
  say "卸载之后在回环设备上 btrfs check --readonly"
  c sudo btrfs check --readonly $LOOP
}
(main) 2>&1 | filt > $LOGDIR/SB-S6-interrupt-$1.log
