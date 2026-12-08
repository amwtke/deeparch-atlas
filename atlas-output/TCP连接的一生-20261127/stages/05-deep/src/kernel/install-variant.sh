#!/bin/bash
# 第五篇：把编好的内核装进跑实验的虚拟机。在那台虚拟机里以 root 运行：
#   bash install-variant.sh /lab/kernels/7.0.0-lab05.tar.zst
# 包里只有 boot/ 和 usr/lib/modules/。这个系统上 /lib 是指向 usr/lib 的链接，
# 包里如果带着顶层的 lib/ 目录，直接解到 / 会把这个链接换成目录，之后所有程序都起不来（这一篇准备时踩过）。
set -eu
T=$1; V=$(basename "$T" .tar.zst)
bad=$(zstd -dc "$T" | tar -tf - | awk -F/ '{print $1}' | sort -u | grep -vxE 'boot|usr' || true)
if [ -n "$bad" ]; then echo "包里有 boot 和 usr 以外的顶层目录：$bad，不装"; exit 3; fi
zstd -dc "$T" | tar -C / --keep-directory-symlink --no-same-owner -xf -
test -L /lib
depmod "$V"
if [ -f "/boot/initrd.img-$V" ]; then update-initramfs -u -k "$V" > /dev/null 2>&1 || true
else update-initramfs -c -k "$V" > /dev/null 2>&1 || true; fi
test -f "/boot/initrd.img-$V"
update-grub > /dev/null 2>&1
grep -q "gnulinux-$V-advanced" /boot/grub/grub.cfg
echo "INSTALLED $V boot_free=$(df -m /boot | tail -1 | awk '{print $4}')MB"
