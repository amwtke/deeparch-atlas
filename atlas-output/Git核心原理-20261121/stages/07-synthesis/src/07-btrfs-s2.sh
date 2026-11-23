#!/bin/bash
# S2: 代价是否随文件数增长。用法(在虚拟机里): 07-btrfs-s2.sh <run标签>   (含计时, 只跑一次; 标签用于日志名)
. "$(dirname "$(readlink -f "$0")")/07-btrfs-lib.sh"

bench() { # $1=项目名(proj-xxx) $2=种类(snap|plain|reflink) ; 5 次, 每次新建目标
  local p=$1 kind=$2 i walls="" secs="" cmd
  for i in 1 2 3 4 5; do
    case $kind in
      snap)    cmd="btrfs subvolume snapshot $MNT/$p $MNT/s-$p-$i";;
      plain)   cmd="cp -a $MNT/$p $MNT/cp-$p-$i";;
      reflink) cmd="cp -a --reflink=always $MNT/$p $MNT/rl-$p-$i";;
    esac
    echo "\$ $cmd"
    measure $cmd
    echo "  run $i: $(tail -c 200 $RUN/m.err | head -c 200)"
    walls="$walls $LASTWALL"; secs="$secs $LASTSEC"
  done
  echo "SUMMARY $p $kind: wall_ms(5 次)=$walls ; best=$(echo $walls | tr ' ' '\n' | sort -n | head -1) ; sectors(5 次)=$secs"
  # 用 strace -c 再做第 6 次
  case $kind in
    snap)    cmd="btrfs subvolume snapshot $MNT/$p $MNT/s-$p-6";;
    plain)   cmd="cp -a $MNT/$p $MNT/cp-$p-6";;
    reflink) cmd="cp -a --reflink=always $MNT/$p $MNT/rl-$p-6";;
  esac
  echo "\$ strace -c -f -o <st.txt> $cmd     (第 6 次; 下面是 strace -c 的前 14 行)"
  measure strace -c -f -o $RUN/st.txt $cmd
  head -14 $RUN/st.txt
  echo "  strace -c 的 total 行: $(tail -1 $RUN/st.txt)"
}

main() {
  setup_fs s2; env_info
  say "基线: 什么也不做, 只 sync, 设备写了多少(5 次)"
  for i in 1 2 3 4 5; do measure true; done
  say "构造四个项目子卷: proj-small(五个文件) proj-100 proj-1000 proj-5000 (n 个小文件, 每目录 50 个, d000 d001 ...)"
  mk_small_src $RUN/src-small; mk_subvol proj-small $RUN/src-small
  for n in 100 1000 5000; do mk_big_src $RUN/src-$n $n; mk_subvol proj-$n $RUN/src-$n; done
  sync_fs
  for p in proj-small proj-100 proj-1000 proj-5000; do
    cs "find $MNT/$p -type f | wc -l; du -sb --apparent-size $MNT/$p | cut -f1"
  done
  c sudo btrfs filesystem usage -b $MNT
  for p in proj-small proj-100 proj-1000 proj-5000; do
    say "=================== $p ==================="
    say "--- btrfs subvolume snapshot ---"; bench $p snap
    cs "find $MNT/s-$p-1 -type f | wc -l"
    say "--- cp -a (普通复制) ---"; bench $p plain
    cs "find $MNT/cp-$p-1 -type f | wc -l"
    say "--- cp -a --reflink=always ---"; bench $p reflink
    cs "find $MNT/rl-$p-1 -type f | wc -l"
    cs "sudo btrfs filesystem usage -b $MNT | grep -E '^ *Used:|^Data,|^Metadata,'"
  done
  say "全部子卷(只列个数和前后几行)"
  cs "sudo btrfs subvolume list $MNT | wc -l"
  cs "sudo btrfs subvolume list -pguq $MNT | head -4 | cut -c1-200"
}
(main) 2>&1 | filt > $LOGDIR/SB-S2-cost-$1.log
