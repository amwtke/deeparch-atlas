#!/bin/bash
run() { echo "\$ $*"; eval "$@" 2>&1; echo "# exit=$?"; }
echo "# 构建发生在 git-2.53.0 内, 另导出一份未污染的源码树供拷贝到 Mac"
run "mkdir -p /home/lima.guest/lab/deep/pristine"
run "cd /home/lima.guest/lab/origin/git.git-src && git archive --prefix=git-2.53.0/ v2.53.0 | tar -x -C /home/lima.guest/lab/deep/pristine/"
run "find /home/lima.guest/lab/deep/pristine/git-2.53.0 -type f | wc -l"
run "find /home/lima.guest/lab/deep/pristine/git-2.53.0 -name '*.o' | wc -l"
