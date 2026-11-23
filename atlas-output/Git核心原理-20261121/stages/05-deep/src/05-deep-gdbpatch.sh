#!/bin/bash
# gdb 16.3 / 17.1 在本 VM (Apple 芯片: 有 SME, 无 SVE) 上 run 时, 取 SVE/SSVE 寄存器失败.
# 对策: 给自编 gdb 16.3 打一个本地小补丁, 让它忽略 SME (svq 恒为 0), 只用普通 FP/SIMD 寄存器. 只改调试器, 不改 git 源码.
run() { echo "\$ $*"; eval "$@" 2>&1; echo "# exit=$?"; }
cd /home/lima.guest/lab/deep/gdbsrc/gdb-16.3/gdb
run "cp -n aarch64-linux-nat.c aarch64-linux-nat.c.orig"
run "python3 - <<'PY'
p='aarch64-linux-nat.c'
s=open(p).read()
a='  features.svq = aarch64_za_get_svq (tid);\n'
assert a in s
s=s.replace(a,'  features.svq = 0; /* lab patch: ignore SME */\n')
b='  if ((hwcap2 & HWCAP2_SME2) || (hwcap2 & HWCAP2_SME2P1))\n    features.sme2'
assert b in s
s=s.replace(b,'  if (0 && ((hwcap2 & HWCAP2_SME2) || (hwcap2 & HWCAP2_SME2P1)))\n    features.sme2')
c='  uint64_t svq = aarch64_za_get_svq (ptid.lwp ());\n  if (vq == tdep->vq'
assert c in s
s=s.replace(c,'  uint64_t svq = 0; /* lab patch: ignore SME */\n  if (vq == tdep->vq')
open(p,'w').write(s)
PY"
run "diff -u aarch64-linux-nat.c.orig aarch64-linux-nat.c"
cd ../../build
t0=$(date +%s)
echo "\$ make -j4 MAKEINFO=true all-gdb && make MAKEINFO=true install-gdb"
make -j4 MAKEINFO=true all-gdb > /tmp/gdbmake2.out 2>&1; echo "# make exit=$?"; tail -3 /tmp/gdbmake2.out
make MAKEINFO=true install-gdb > /tmp/gdbinst2.out 2>&1; echo "# install exit=$?"
echo "# elapsed=$(( $(date +%s)-t0 ))s"
run "/home/lima.guest/lab/deep/gdb16/bin/gdb --version | head -1"
