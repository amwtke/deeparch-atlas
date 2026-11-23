#!/bin/bash
# S5: 快照之间的关系。用法(在虚拟机里): 07-btrfs-s5.sh <run1|run2> [a|h]   (a = 关系/send/receive; h = 命令列表, 不建文件系统)
. "$(dirname "$(readlink -f "$0")")/07-btrfs-lib.sh"

meta() { # 每个子卷: UUID Parent UUID Received UUID Generation Flags
  local v
  for v in "$@"; do
    echo "--- $v ---"
    sudo btrfs subvolume show $v 2>&1 | grep -E 'Name:|UUID:|Subvolume ID|Generation|Gen at|Flags|Send transid|Receive transid|Snapshot\(s\)|^\s+snap'
  done
}

main_a() {
  setup_fs s5 2; env_info
  mk_big_src $RUN/src 1000; mk_subvol proj $RUN/src
  mkbig $MNT/proj/big.txt 0
  sync_fs
  cd $MNT
  say "proj = n=1000 项目 + big.txt(200000 字节)。 snap1 = proj 的只读快照"
  c btrfs subvolume snapshot -r proj snap1
  say "之后改动: proj/big.txt 第 2000 行原地改 50 字节(同长度); 新增 new.txt(1000 字节)。 所以数据层面的改动 = 50 字节被改写 + 1000 字节新文件"
  cs "printf '%s\n' 'line 2000 XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX' | dd of=$MNT/proj/big.txt bs=1 seek=$((1999*50)) count=50 conv=notrunc 2>&1"
  cs "head -c 1000 /dev/zero | tr '\\0' 'n' > $MNT/proj/new.txt; wc -c $MNT/proj/new.txt"
  sync_fs
  c btrfs subvolume snapshot -r proj snap2
  say "snap1b = snap1 的快照(默认可写); snap1c = snap1 的只读快照"
  c btrfs subvolume snapshot snap1 snap1b
  c btrfs subvolume snapshot -r snap1 snap1c
  sync_fs
  say "================ 各子卷的 UUID / Parent UUID / generation ================"
  c sudo btrfs subvolume list -pguqRc $MNT
  meta proj snap1 snap2 snap1b snap1c
  say "各自的内容(文件个数和 sha1 再哈希)"
  for v in proj snap1 snap2 snap1b snap1c; do echo "  $v: $(tree_sha $MNT/$v)"; done
  cs "cd $MNT && sha1sum snap1/big.txt snap2/big.txt snap1b/big.txt snap1c/big.txt proj/big.txt; ls snap1/new.txt snap2/new.txt 2>&1"

  say "================ btrfs send / receive ================"
  say "完整发送 snap1 -> 文件"
  c sudo btrfs send -f $RUN/snap1.send $MNT/snap1
  c stat -c '%n %s 字节' $RUN/snap1.send
  say "增量发送: send -p snap1 snap2 -> 文件"
  c sudo btrfs send -p $MNT/snap1 -f $RUN/snap1-snap2.send $MNT/snap2
  c stat -c '%n %s 字节' $RUN/snap1-snap2.send
  say "对照: 项目总大小(apparent) 与 改动的数据量"
  cs "du -sb --apparent-size $MNT/snap1 $MNT/snap2 | cut -f1,2"
  say "改动的数据 = 50 字节(big.txt 被改写) + 1000 字节(new.txt)= 1050 字节"
  say "两个流里的命令种类统计(btrfs receive --dump 的第一列)"
  cs "sudo btrfs receive --dump -f $RUN/snap1.send | awk '{print \$1}' | sort | uniq -c | sort -rn"
  cs "sudo btrfs receive --dump -f $RUN/snap1-snap2.send | awk '{print \$1}' | sort | uniq -c | sort -rn"
  say "增量流的全部内容(--dump 逐条列出; 若超过 40 行只显示前 40 行)"
  cs "sudo btrfs receive --dump -f $RUN/snap1-snap2.send | wc -l"
  cs "sudo btrfs receive --dump -f $RUN/snap1-snap2.send | head -40 | cut -c1-200"
  say "完整流里 big.txt 和 new.txt 相关的几条"
  cs "sudo btrfs receive --dump -f $RUN/snap1.send | grep -E 'big.txt|new.txt' | cut -c1-200 | head"
  say "接收到第二个文件系统 <MNT2>"
  c sudo btrfs receive -f $RUN/snap1.send $MNT2
  c sudo btrfs receive -f $RUN/snap1-snap2.send $MNT2
  sync
  c sudo btrfs subvolume list -pguqRc $MNT2
  meta $MNT2/snap1 $MNT2/snap2
  say "内容核对(与源端比较)"
  for v in snap1 snap2; do echo "  源 $v: $(tree_sha $MNT/$v)"; echo "  收 $v: $(tree_sha $MNT2/$v)"; done
  cs "cd $MNT && sha1sum snap1/big.txt snap2/big.txt snap2/new.txt; cd $MNT2 && sha1sum snap1/big.txt snap2/big.txt snap2/new.txt"
  cs "diff -r $MNT/snap1 $MNT2/snap1 && echo snap1-same; diff -r $MNT/snap2 $MNT2/snap2 && echo snap2-same"
  c btrfs property get -ts $MNT2/snap1 ro
  c btrfs property get -ts $MNT2/snap2 ro
  say "接收端文件系统里 snap1 与 snap2 共享区段吗: filefrag 和 du"
  c filefrag -v $MNT2/snap1/big.txt
  c filefrag -v $MNT2/snap2/big.txt
  c sudo btrfs filesystem du $MNT2/snap1/big.txt $MNT2/snap2/big.txt
  say "源端同样的对照"
  c filefrag -v $MNT/snap1/big.txt
  c filefrag -v $MNT/snap2/big.txt
  c sudo btrfs filesystem du $MNT/snap1/big.txt $MNT/snap2/big.txt
}

main_h() {
  say "不建文件系统, 只记录命令清单(btrfs-progs v$(btrfs --version | head -1 | sed 's/.*v//'))"
  c btrfs --version
  c btrfs --help
  c btrfs subvolume --help
  say "没有 merge / 共同祖先 之类子命令? 逐个试(不存在的子命令会报错)"
  say "(未知子命令会连带打印整份用法, 这里只留前 3 行)"
  cs "btrfs subvolume merge a b 2>&1 | head -3"
  cs "btrfs subvolume ancestor a b 2>&1 | head -3"
  cs "btrfs merge a b 2>&1 | head -3"
  say "在全部帮助文本里搜 merge / ancestor / common / diff / parent / clone-range 等词"
  cs "(btrfs --help; btrfs subvolume --help; btrfs send --help; btrfs receive --help; btrfs filesystem --help) 2>&1 | grep -n -i -E 'merge|ancestor|common|diff|parent|clone|snapshot' | cut -c1-200"
  say "send / receive / filesystem 的完整帮助太长, 这里只用上面的 grep 结果; send 的选项行:"
  cs "btrfs send --help | sed -n 1,40p"
}
if [ "${2:-a}" = a ]; then (main_a) 2>&1 | filt > $LOGDIR/SB-S5-relations-$1.log
else (main_h) 2>&1 | filt > $LOGDIR/SB-S5h-help-$1.log; fi
