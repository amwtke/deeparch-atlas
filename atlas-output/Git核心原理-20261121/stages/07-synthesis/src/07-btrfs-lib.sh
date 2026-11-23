# Btrfs 快照实验的公共函数。用法: source 本文件(在虚拟机里,脚本放在 /home/lima.guest/lab/syn/scripts/)
# 约定: 磁盘 = 稀疏文件 $RUN/disk.img(2 GiB) 经 losetup 挂成回环设备, mkfs.btrfs 后挂到 $MNT; 脚本结束(trap EXIT)时卸载并摘掉回环设备。
SYN=/home/lima.guest/lab/syn
MNT=$SYN/mnt
MNT2=$SYN/mnt2
export LC_ALL=C
FSUUID=5a9b1c2d-0000-4000-8000-0000000b7f50   # 固定的文件系统 UUID, 两次运行可比较
FSUUID2=5a9b1c2d-0000-4000-8000-0000000b7f51
LOGDIR=$SYN/logs
mkdir -p $LOGDIR
ME="$(id -u):$(id -g)"

say() { echo "# $*"; }
# c 命令...: 打印 "$ 命令" 再打印原始输出; 退出码非 0 时追加一行 "# exit=N"
c()  { echo "\$ $*"; "$@" 2>&1; local r=$?; [ $r -ne 0 ] && echo "# exit=$r"; return 0; }
# cs '命令串': 同 c, 但命令串里可以有管道/重定向(在子 shell 里 eval)
cs() { echo "\$ $1"; (eval "$1") 2>&1; local r=$?; [ $r -ne 0 ] && echo "# exit=$r"; return 0; }

# filt: 日志过滤, 把每次运行都不同的路径换成固定记号(只做路径替换, 不改其他内容)
filt() { sed -e "s#$MNT2#<MNT2>#g" -e "s#$MNT#<MNT>#g" -e "s#$SYN/work-[A-Za-z0-9_.-]*#<RUN>#g" -e "s#$SYN/scripts/[^: ]*#<SCRIPT>#g" -e 's#/dev/loop[0-9][0-9]*#<LOOP>#g' -e 's#/sys/block/loop[0-9][0-9]*#/sys/block/<LOOP>#g'; }

LOOP=; LOOP2=
cleanup() {
  cd /
  sudo umount $MNT2 2>/dev/null; sudo umount $MNT 2>/dev/null
  [ -n "$LOOP2" ] && sudo losetup -d $LOOP2 2>/dev/null
  [ -n "$LOOP" ] && sudo losetup -d $LOOP 2>/dev/null
  rm -f $RUN/disk.img $RUN/disk2.img
  echo "# cleanup: findmnt 命中 $(findmnt -rn | grep -c "$SYN/mnt") 个, 属于本实验的回环设备 $(losetup -a | grep -c "$SYN/work-") 个"
}

# setup_fs <标签> [2]: 建磁盘文件、回环设备、btrfs、挂载; 带 2 时再建第二个文件系统挂到 $MNT2
setup_fs() {
  RUN=$SYN/work-$1
  mountpoint -q $MNT && { echo "# $MNT 已有挂载, 中止(不动别人的挂载)"; exit 1; }
  rm -rf $RUN; mkdir -p $RUN $MNT
  truncate -s 2G $RUN/disk.img
  LOOP=$(sudo losetup -f --show $RUN/disk.img)
  trap cleanup EXIT
  say "磁盘: 2 GiB 稀疏文件 disk.img -> 回环设备; mkfs 选项: 除 -f 和固定 -U 外全部默认"
  c sudo mkfs.btrfs -f -U $FSUUID $LOOP
  c sudo mount $LOOP $MNT
  sudo chown $ME $MNT
  if [ "$2" = 2 ]; then
    mountpoint -q $MNT2 && { echo "# $MNT2 已有挂载, 中止"; exit 1; }
    mkdir -p $MNT2; truncate -s 2G $RUN/disk2.img
    LOOP2=$(sudo losetup -f --show $RUN/disk2.img)
    c sudo mkfs.btrfs -q -f -U $FSUUID2 $LOOP2
    c sudo mount $LOOP2 $MNT2; sudo chown $ME $MNT2
  fi
}

env_info() {
  say "环境"
  c uname -r
  c btrfs --version
  c mkfs.btrfs --version
  cs "findmnt -no SOURCE,FSTYPE,OPTIONS $MNT"
  cs "grep -F ' $MNT ' /proc/self/mountinfo"
  cs "sudo btrfs inspect-internal dump-super $LOOP | grep -E '^(magic|fsid|generation|sectorsize|nodesize|csum_type|compat_flags|compat_ro_flags|incompat_flags|total_bytes)'"
}

# ---- 项目内容 ----
# mk_small_src <目录>: 小项目 = mk_A + mk_B 之后的五个工作文件(不含 .git)
mk_small_src() { ( . /home/lima.guest/lab/deep/tools/base.sh; mk_A "$1" >/dev/null; mk_B >/dev/null ); }
# mk_big_src <目录> <n>: mk_big_git 生成的 n 个小文件(不含 .git)
mk_big_src()   { ( . /home/lima.guest/lab/cmp/tools/svnbase.sh; mk_big_git "$1" "$2" >/dev/null ); }
# mk_subvol <子卷名> <源目录>: 在 $MNT 下建子卷并把源目录里除 .git 之外的内容复制进去(tar 保留时间和权限)
mk_subvol() {
  sudo btrfs subvolume create $MNT/$1 >/dev/null || return 1
  sudo chown $ME $MNT/$1
  tar -C "$2" --exclude=.git -cf - . | tar -C $MNT/$1 -xf -
}
# mkbig <文件> <变样的行号>: 200000 字节: 4000 行, 每行 50 字节; 变样行 = 'line NNNN ' + 39 个 X(与 Subversion 实验 A3 相同)
mkbig() { for i in $(seq 1 4000); do if [ "$i" = "$2" ]; then printf 'line %04d XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX\n' $i; else printf 'line %04d abcdefghijklmnopqrstuvwxyz0123456789ABC\n' $i; fi; done > "$1"; }

# ---- 度量 ----
# sync_fs: 把文件系统写干净
sync_fs() { sync; sudo btrfs filesystem sync $MNT >/dev/null; sync; }
devw()  { awk '{print $7}' /sys/block/${LOOP#/dev/}/stat; }          # 回环设备累计写出的扇区数(512 字节)
sbgen() { sudo btrfs inspect-internal dump-super $LOOP | awk '$1=="generation"{print $2}'; }
# measure <命令...>: 先 sync, 读设备写扇区和超级块 generation, 计时执行命令, 再 sync, 再读; 输出一行 MEASURE
measure() {
  local w0 g0 t0 t1 w1 g1 r
  sync_fs; w0=$(devw); g0=$(sbgen)
  t0=$(date +%s%N); "$@" >$RUN/m.out 2>$RUN/m.err; r=$?; t1=$(date +%s%N)
  sync_fs; w1=$(devw); g1=$(sbgen)
  echo "MEASURE exit=$r wall_ms=$(awk -v a=$t0 -v b=$t1 'BEGIN{printf "%.1f",(b-a)/1e6}') sectors=$((w1-w0)) bytes=$(((w1-w0)*512)) sb_generation=$g0->$g1"
  LASTSEC=$((w1-w0)); LASTWALL=$(awk -v a=$t0 -v b=$t1 'BEGIN{printf "%.1f",(b-a)/1e6}')
}
# tree_sha <目录>: 目录里所有常规文件的 sha1sum (按路径排序) 的再哈希, 前面带文件个数
tree_sha() { (cd "$1" && echo "files=$(find . -type f | wc -l) tree_sha1=$(find . -type f -print0 | sort -z | xargs -0 sha1sum | sha1sum | cut -c1-40)"); }
