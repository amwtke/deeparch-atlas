#!/bin/bash
# Job 2a/2b: 导出第一个提交并按原样 make
r(){ echo "\$ $*"; "$@" 2>&1; }
rs(){ echo "\$ $1"; bash -c "$1" 2>&1; }
export TZ=UTC
ROOT=e83c5163316f89bfbde7d9ab23ca2e25604af290
rs "rm -rf /home/lima.guest/lab/origin/first && mkdir -p /home/lima.guest/lab/origin/first"
rs "cd /home/lima.guest/lab/origin/git.git-src && git archive $ROOT | tar -x -C /home/lima.guest/lab/origin/first"
cd /home/lima.guest/lab/origin/first || exit 1
r ls -l
rs "wc -l *.c *.h"
echo "# Makefile 全文"
r cat Makefile
echo "# ---- 尝试 1: 原样 make ----"
rs "make; echo exit=\$?"
echo "# ---- 尝试 2: 只改编译标准: gcc 15 默认 gnu23, 隐式函数声明是错误; -std=gnu89 允许. LIBS 仍按原 Makefile (-lssl). 只显示 error/链接信息 ----"
rs "make clean; make CFLAGS='-g -std=gnu89' > /tmp/attempt2.out 2>&1; echo exit=\$?; grep -c warning /tmp/attempt2.out; grep -v 'warning\|note:\|^ *[0-9]* |\|^ *|\|^ *+++\|In function\|deprecated\|declared here\|In file included\|^ *from ' /tmp/attempt2.out | cut -c1-220"
echo "# ---- 尝试 3: gnu89 + LIBS 换成 -lcrypto -lz (仍然会遇到 multiple definition; 只显示 error/链接信息) ----"
rs "make clean; make CFLAGS='-g -std=gnu89 -Wno-deprecated-declarations' LIBS='-lcrypto -lz' > /tmp/attempt3.out 2>&1; echo exit=\$?; grep 'error\|multiple\|undefined\|^make' /tmp/attempt3.out | cut -c1-220"
echo "# ---- 尝试 4: 再加 -fcommon (gcc 10 起默认 -fno-common; 2005 年的 cache.h 在头文件里定义全局变量) ----"
rs "make clean; make CFLAGS='-g -std=gnu89 -fcommon -Wno-deprecated-declarations' LIBS='-lcrypto -lz'; echo exit=\$?"
echo "# 成功的是尝试 4: 只用 make 命令行变量 CFLAGS='-g -std=gnu89 -fcommon -Wno-deprecated-declarations' LIBS='-lcrypto -lz', 未改动源码或 Makefile (下面 diff 验证)"
rs "ls -l update-cache show-diff init-db write-tree read-tree commit-tree cat-file; file update-cache | cut -c1-150"
rs "rm -rf /tmp/first-pristine && mkdir /tmp/first-pristine && cd /home/lima.guest/lab/origin/git.git-src && git archive e83c5163316f89bfbde7d9ab23ca2e25604af290 | tar -x -C /tmp/first-pristine && diff -r /tmp/first-pristine /home/lima.guest/lab/origin/first -x '*.o' -x update-cache -x show-diff -x init-db -x write-tree -x read-tree -x commit-tree -x cat-file && echo source-unchanged"
