#!/bin/bash
# S4: 删除。用法(在虚拟机里): 07-btrfs-s4.sh <run1|run2>
. "$(dirname "$(readlink -f "$0")")/07-btrfs-lib.sh"

U() { cs "sudo btrfs filesystem usage -b $MNT | grep -E '^ *Used:|^Data,|^Metadata,'"; }
subs() { c sudo btrfs subvolume list -pguq $MNT; }
shas() { # 打印各子卷的 tree_sha (个数 + 整体哈希)
  local v; for v in "$@"; do echo "  $v: $(tree_sha $MNT/$v)"; done
}

# timed <命令...>: 只计时(不 sync); 打印 "$ 命令"、原始输出和 TIMED 行
timed() {
  local t0 t1 r; echo "\$ $*"
  t0=$(date +%s%N); "$@" 2>&1; r=$?; t1=$(date +%s%N)
  echo "TIMED exit=$r wall_ms=$(awk -v a=$t0 -v b=$t1 'BEGIN{printf "%.1f",(b-a)/1e6}')"
}
# step <命令...>: 先 sync 并记下设备写扇区和 generation, 再计时执行(不 sync), 之后由 settle 收尾
step() { sync_fs; DW0=$(devw); DG0=$(sbgen); timed "$@"; }
# settle: 做 btrfs subvolume sync(计时), 再 sync, 打印自 step 之前起设备共写了多少
settle() {
  timed sudo btrfs subvolume sync $MNT
  sync_fs
  echo "DEVICE-WRITE 自 step 之前: sectors=$(( $(devw) - DW0 )) bytes=$(( ($(devw) - DW0)*512 )) sb_generation=$DG0->$(sbgen)"
}

main() {
  setup_fs s4; env_info
  mk_big_src $RUN/src 1000; mk_subvol proj $RUN/src
  say "proj = n=1000 项目 + big.txt(200000 字节) + blob.bin(20 MiB, 重复行, 一个大文件让空间变化看得见)"
  mkbig $MNT/proj/big.txt 0
  yes 'blob data line 0123456789abcdef' | head -c 20971520 > $MNT/proj/blob.bin
  sync_fs
  cd $MNT
  c btrfs subvolume snapshot proj snap1
  say "snap2 之前先在 proj 里改一个小文件(追加一行), 让 snap2 和 snap1 不完全一样"
  cs "echo 'one more line' >> $MNT/proj/d000/f00000.txt"
  c btrfs subvolume snapshot proj snap2
  sync_fs
  say "---- 删除之前 ----"
  subs
  U
  c sudo btrfs filesystem du -s $MNT/proj $MNT/snap1 $MNT/snap2
  say "各子卷的文件个数和全体文件 sha1sum 的再哈希(tree_sha1)"
  shas proj snap1 snap2
  cs "cd $MNT && sha1sum proj/blob.bin snap1/blob.bin snap2/blob.bin proj/big.txt snap1/big.txt snap2/big.txt"
  P_SHA=$(tree_sha $MNT/proj); S1_SHA=$(tree_sha $MNT/snap1); S2_SHA=$(tree_sha $MNT/snap2)

  say "================ 删 proj ================"
  say "基线: sudo 本身的启动开销(sudo true, 3 次)"
  timed sudo true; timed sudo true; timed sudo true
  step sudo btrfs subvolume delete $MNT/proj
  say "-- 命令刚返回(还没 sync)时 --"
  c ls -la $MNT
  subs
  cs "sudo btrfs subvolume list -d $MNT"
  U
  say "snap1 / snap2 现在读得到吗, 内容和删之前一致吗(此时仍未 sync)"
  shas snap1 snap2
  echo "  对照删之前: snap1 $S1_SHA | snap2 $S2_SHA"
  [ "$(tree_sha $MNT/snap1)" = "$S1_SHA" ] && echo "RESULT snap1 与删之前相同"
  [ "$(tree_sha $MNT/snap2)" = "$S2_SHA" ] && echo "RESULT snap2 与删之前相同"
  cs "cd $MNT && sha1sum snap1/blob.bin snap2/blob.bin"
  say "-- btrfs subvolume sync 之后 --"
  settle
  cs "sudo btrfs subvolume list -d $MNT"
  U
  c sudo btrfs filesystem du -s $MNT/snap1 $MNT/snap2

  say "================ rm -rf 对 btrfs subvolume delete: 用 snap2 的两个快照 snapA snapB ================"
  c btrfs subvolume snapshot snap2 snapA
  c btrfs subvolume snapshot snap2 snapB
  sync_fs
  cs "find $MNT/snapA | wc -l; find $MNT/snapB | wc -l"
  U
  subs
  say "-- btrfs subvolume delete snapA --"
  step sudo btrfs subvolume delete $MNT/snapA
  U
  settle
  U
  say "-- rm -rf snapB(普通用户, 不加 sudo) --"
  step rm -rf $MNT/snapB
  say "-- rm -rf 刚返回时 --"
  U
  settle
  c ls -la $MNT
  subs
  cs "sudo btrfs subvolume list -d $MNT"
  c ls -la $MNT/snapB
  say "snapB 还在吗? 如果还在, 再用 rmdir 和 btrfs subvolume delete 试"
  cs "rmdir $MNT/snapB; echo exit=\$?"
  c ls -la $MNT
  U

  say "================ 删 snap1 ================"
  step sudo btrfs subvolume delete $MNT/snap1
  say "-- 命令刚返回(还没 sync)时 --"
  subs
  U
  shas snap2
  echo "  对照删之前: snap2 $S2_SHA"
  [ "$(tree_sha $MNT/snap2)" = "$S2_SHA" ] && echo "RESULT snap2 与删之前相同"
  say "-- btrfs subvolume sync 之后 --"
  settle
  cs "sudo btrfs subvolume list -d $MNT"
  U
  c sudo btrfs filesystem du -s $MNT/snap2

  say "================ (额外) 删最后一个 snap2 ================"
  step sudo btrfs subvolume delete $MNT/snap2
  say "-- 命令刚返回时 --"
  U
  settle
  subs
  U
  c ls -la $MNT
}
(main) 2>&1 | filt > $LOGDIR/SB-S4-delete-$1.log
