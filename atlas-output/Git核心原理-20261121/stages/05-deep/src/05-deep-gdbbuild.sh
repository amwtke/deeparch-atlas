#!/bin/bash
# apt 的 gdb 17.1 在本 VM(aarch64, 有 SME 无 SVE)上 run 时报 "Unable to fetch SVE/SSVE vector length", 见 D0-smoke.log
# (第二次尝试: 第一次缺 g++, 日志见 D0-gdbbuild-attempt1.log)
# 尝试: 从源码构建 gdb 16.3 到 deep/gdb16
run() { echo "\$ $*"; eval "$@" 2>&1; echo "# exit=$?"; }
run "sudo apt-get remove -y lldb 2>&1 | tail -2"
run "sudo apt-get install -y g++ libgmp-dev libmpfr-dev libncurses-dev texinfo xz-utils curl 2>&1 | tail -3"
run "rm -rf /home/lima.guest/lab/deep/gdbsrc/build"
run "mkdir -p /home/lima.guest/lab/deep/gdbsrc && cd /home/lima.guest/lab/deep/gdbsrc && curl -fsSL -o gdb-16.3.tar.xz https://ftp.gnu.org/gnu/gdb/gdb-16.3.tar.xz && ls -l gdb-16.3.tar.xz"
run "cd /home/lima.guest/lab/deep/gdbsrc && tar xf gdb-16.3.tar.xz && ls"
t0=$(date +%s)
mkdir -p /home/lima.guest/lab/deep/gdbsrc/build && cd /home/lima.guest/lab/deep/gdbsrc/build
echo "\$ ../gdb-16.3/configure --prefix=/home/lima.guest/lab/deep/gdb16 --disable-werror --disable-sim --disable-docs --without-python --without-babeltrace --without-debuginfod --without-guile --with-system-zlib"
../gdb-16.3/configure --prefix=/home/lima.guest/lab/deep/gdb16 --disable-werror --disable-sim --disable-docs --without-python --without-babeltrace --without-debuginfod --without-guile --with-system-zlib > /tmp/gdbconf.out 2>&1; echo "# configure exit=$?"; tail -5 /tmp/gdbconf.out
echo "\$ make -j4 MAKEINFO=true all-gdb && make MAKEINFO=true install-gdb"
make -j4 MAKEINFO=true all-gdb > /tmp/gdbmake.out 2>&1; echo "# make exit=$?"; tail -5 /tmp/gdbmake.out
make MAKEINFO=true install-gdb > /tmp/gdbinst.out 2>&1; echo "# install exit=$?"; tail -3 /tmp/gdbinst.out
echo "# elapsed=$(( $(date +%s)-t0 ))s"
run "/home/lima.guest/lab/deep/gdb16/bin/gdb --version | head -1"
