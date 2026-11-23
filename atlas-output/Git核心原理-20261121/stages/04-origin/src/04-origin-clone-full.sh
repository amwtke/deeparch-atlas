#!/bin/bash
# 正式使用的 clone: 普通完整 clone。
# 背景: 先前第一次 clone 起初网速只有约 25-30 KB/s (已中止删除), 随后的 blobless/v1.0.0 试验 (04-origin-clone.sh, O0-clone*.log)
# 在网速恢复到约 20 MiB/s 后几十秒即完成; 因此删除试验目录, 改用普通完整 clone。
r(){ echo "\$ $*"; "$@" 2>&1; }
cd /home/lima.guest/lab/origin || exit 1
date
r rm -rf git.git-src git.git-2005
r git clone https://github.com/git/git.git git.git-src
date
cd git.git-src
r git rev-parse HEAD
r git rev-list --count HEAD
r git count-objects -vH
