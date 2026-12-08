#!/bin/bash
# 第五篇：让虚拟机下一次启动用指定的内核，只管一次；再下一次启动回到默认的发行版内核。
#   bash boot-once.sh 7.0.0-lab05     然后关机再开机
set -eu
V=$1
ADV=$(grep -oE "gnulinux-advanced-[0-9a-f-]+" /boot/grub/grub.cfg | head -1)
ENT=$(grep -oE "gnulinux-$V-advanced-[0-9a-f-]+" /boot/grub/grub.cfg | head -1)
[ -n "$ENT" ] || { echo "启动菜单里没有 $V"; exit 4; }
grub-reboot "$ADV>$ENT"
echo "NEXT-BOOT $V"
