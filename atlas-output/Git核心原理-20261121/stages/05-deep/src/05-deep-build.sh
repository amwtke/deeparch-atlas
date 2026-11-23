#!/bin/bash
# 任务4-5: 带调试信息构建并验证
run() { echo "\$ $*"; eval "$@" 2>&1; echo "# exit=$?"; }
cd /home/lima.guest/lab/deep/git-2.53.0
P=/home/lima.guest/lab/deep/inst
echo "# 构建: -O0 -g3, 关闭 gettext/tcl/perl/python/expat/curl/openssl"
echo "\$ make -j4 prefix=$P CFLAGS='-O0 -g3 -fno-omit-frame-pointer' NO_GETTEXT=1 NO_TCLTK=1 NO_PERL=1 NO_PYTHON=1 NO_EXPAT=1 NO_CURL=1 NO_OPENSSL=1 install"
t0=$(date +%s)
make -j4 prefix=$P CFLAGS='-O0 -g3 -fno-omit-frame-pointer' NO_GETTEXT=1 NO_TCLTK=1 NO_PERL=1 NO_PYTHON=1 NO_EXPAT=1 NO_CURL=1 NO_OPENSSL=1 install > /tmp/deep-build.out 2>&1
rc=$?
t1=$(date +%s)
echo "# --- build output tail (40 lines) ---"
tail -40 /tmp/deep-build.out
echo "# build exit=$rc elapsed=$((t1-t0))s"
echo "# 验证"
G=$P/bin/git
run "$G --version"
run "$G --exec-path"
run "file $P/bin/git | cut -c1-200"
run "ls $P/libexec/git-core | head -40"
run "ls $P/libexec/git-core | wc -l"
run "ls -li $P/bin"
run "ls -li $P/libexec/git-core/git $P/libexec/git-core/git-receive-pack $P/libexec/git-core/git-upload-pack"
echo "# 调试信息"
run "gdb -batch -ex 'info line cmd_add' -ex 'info line write_object_file' -ex 'info line unpack_trees' -ex 'info line merge_incore_recursive' -ex 'info line sequencer_pick_revisions' -ex 'info line send_pack' $G"
