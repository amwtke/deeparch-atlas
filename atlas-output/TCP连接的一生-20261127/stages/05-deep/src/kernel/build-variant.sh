#!/bin/bash
# 第五篇：编一个版本的内核。在编内核的虚拟机里以 root 运行：
#   bash build-variant.sh 00                      没改过的，版本名 7.0.0-lab00
#   bash build-variant.sh 05 /build/patches/05-backlog.patch    打上一个补丁，版本名 7.0.0-lab05
# 每次只带一个补丁：先把上一次改过的文件恢复成原样，再打这一次的。
# 输出 /build/out/<版本名>.tar.zst，里面是 boot/ 和 usr/lib/modules/ 两个目录。
set -eu
NN=$1; PATCH=${2:-}
cd /build/linux-7.0
if [ -f /build/applied.list ]; then
  while read -r f; do cp "/build/pristine/linux-7.0/$f" "$f"; done < /build/applied.list
  rm -f /build/applied.list
fi
if [ -n "$PATCH" ]; then
  grep -E '^\+\+\+ b/' "$PATCH" | sed -E 's#^\+\+\+ b/##; s#[[:space:]].*$##' > /build/applied.list
  patch -p1 --no-backup-if-mismatch < "$PATCH"
fi
scripts/config --set-str LOCALVERSION "-lab$NN"
make olddefconfig > /dev/null
t0=$(date +%s)
if ! make -j"$(nproc)" > "/build/make-$NN.log" 2>&1; then
  grep -nE "error|Error|undefined" "/build/make-$NN.log" | head -30
  echo "BUILD-FAILED $NN"; exit 40
fi
t1=$(date +%s)
grep -nE "warning:" "/build/make-$NN.log" | head -10 || true
V=$(make -s kernelrelease)
S=/build/stage/$V; rm -rf "$S"; mkdir -p "$S/boot" "$S/usr" /build/out
make -s modules_install INSTALL_MOD_PATH="$S/usr" INSTALL_MOD_STRIP=1 > /dev/null 2>&1
rm -f "$S/usr/lib/modules/$V/build" "$S/usr/lib/modules/$V/source"
cp arch/arm64/boot/vmlinuz.efi "$S/boot/vmlinuz-$V"
cp System.map "$S/boot/System.map-$V"
cp .config "$S/boot/config-$V"
tar -C "$S" -cf - boot usr | zstd -q -3 -f -o "/build/out/$V.tar.zst"
echo "BUILT $V seconds=$((t1-t0)) size=$(stat -c %s "/build/out/$V.tar.zst")"
