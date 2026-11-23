#!/bin/bash
# 任务1-3: 确认 tag、导出源码、安装依赖
run() { echo "\$ $*"; eval "$@" 2>&1; echo "# exit=$?"; }
S=/home/lima.guest/lab/origin/git.git-src
echo "# 任务1: 确认 tag v2.53.0"
run "cd $S && git rev-parse 'v2.53.0^{commit}'"
run "cd $S && git log -1 --format='%H %cI %s' v2.53.0"
echo "# 任务2: 导出源码到 deep/git-2.53.0"
run "mkdir -p /home/lima.guest/lab/deep"
run "cd $S && git archive --prefix=git-2.53.0/ v2.53.0 | tar -x -C /home/lima.guest/lab/deep/"
run "cd /home/lima.guest/lab/deep/git-2.53.0 && ls"
cd /home/lima.guest/lab/deep/git-2.53.0
echo "# .c 与 .h 文件数"
run "find . -name '*.c' | wc -l"
run "find . -name '*.h' | wc -l"
echo "# 总行数 (xargs 可能分批, 取 tail 可能是最后一批; 另用 cat|wc -l 校对)"
run "find . -name '*.c' -o -name '*.h' | xargs wc -l | tail -1"
run "find . -name '*.c' -o -name '*.h' | xargs cat | wc -l"
echo "# 关键文件行数"
for f in git.c builtin/add.c builtin/commit.c builtin/push.c builtin/checkout.c builtin/merge.c builtin/rebase.c builtin/branch.c read-cache.c object-file.c object.c commit.c tree.c blob.c cache-tree.c unpack-trees.c merge-ort.c sequencer.c send-pack.c builtin/receive-pack.c builtin/pack-objects.c refs.c refs/files-backend.c lockfile.c tempfile.c entry.c transport.c; do
  if [ -f "$f" ]; then run "wc -l $f"; else echo "\$ wc -l $f"; echo "# MISSING: $f 不存在"; fi
done
echo "# 任务3: 依赖"
run "sudo apt-get update -qq | tail -3"
run "sudo apt-get install -y gcc make zlib1g-dev gdb ltrace 2>&1 | tail -15"
run "gcc --version | head -1"
run "make --version | head -1"
run "gdb --version | head -1"
run "strace -V | head -1"
run "ltrace -V | head -1"
run "python3 --version"
