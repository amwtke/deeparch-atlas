#!/bin/bash
# B4 合并(场景 2: svn_mk_diverged)第一次 svn merge ^/branches/topic, 提交, 与 Git 的合并结果比较。用法: bash 06-cmp-branch-b4merge.sh <名字> <端口>
. /home/lima.guest/lab/cmp/branch/tools/06-cmp-branch-lib.sh
RUN=$BR/runs/b4merge-$1; PORT=$2
rm -rf "$RUN"; mkdir -p "$RUN"
gitq() { ( . $GENV; git "$@" ); }
main() {
echo "# B4 合并。场景 2: r1 layout, r2 A, r3 B, r4 branch topic, r5 T1(topic), r6 T2(topic), r7 M1(trunk), r8 M2(trunk); 工作副本在 trunk 且已 update"
svn_mk_server "$RUN/s" $PORT && svn_mk_A "$RUN/s" && svn_mk_B && svn_mk_diverged || echo "# FAIL setup"
cd "$RUN/s/wc"; R=$RUN/s/repo
runs log -q -r 4:8 ^/
runs info --show-item relative-url
runs info --show-item revision
echo "# trunk 上的 src/main.c(合并之前):"; cat src/main.c
echo; echo "# ===== 命令 ====="
runs merge ^/branches/topic
runs status
echo "# 合并之后(未提交)的 svn diff(含属性变化):"
runs diff
runs propget svn:mergeinfo .
runs proplist -v .
echo "# 合并之后、提交之前, src/main.c:"; cat src/main.c
echo; echo "# ===== 提交 ====="
runs commit -m 'merge topic'
runs update
runs log -v -g -r HEAD ^/trunk
runs mergeinfo --show-revs merged ^/branches/topic ^/trunk
runs mergeinfo --show-revs eligible ^/branches/topic ^/trunk
runs log -v -r HEAD ^/
echo
echo "# ===== 仓库里这个版本留下了什么 ====="
echo "\$ cat $R/db/current"; cat $R/db/current
echo "# db/revs/0/9 字节: $(stat -c %s $R/db/revs/0/9); db/revprops/0/9 字节: $(stat -c %s $R/db/revprops/0/9)"
echo "\$ svnlook info -r 9 <REPO>"; svnlook info -r 9 $R
echo "\$ svnlook changed -r 9 <REPO>"; svnlook changed -r 9 $R
echo "\$ svnlook changed --copy-info -r 9 <REPO>"; svnlook changed --copy-info -r 9 $R
echo "\$ svnlook proplist -v --revprop -r 9 <REPO>"; svnlook proplist -v --revprop -r 9 $R
echo "\$ svnlook proplist -v -r 9 <REPO> /trunk"; svnlook proplist -v -r 9 $R /trunk
echo "\$ svnlook proplist -v -r 8 <REPO> /trunk   (合并前一个版本: 没有属性则无输出)"; svnlook proplist -v -r 8 $R /trunk
echo "\$ svnlook history -r 9 <REPO> /trunk"; svnlook history -r 9 $R /trunk
echo "\$ cat -v <REPO>/db/revprops/0/9"; cat -v $R/db/revprops/0/9
echo "\$ cat -v <REPO>/db/revs/0/9   (二进制索引部分之前的文本部分)"
cat -v $R/db/revs/0/9
echo
echo "\$ svnadmin dump -q --incremental -r 9 <REPO> | head -60   (这一版的变更记录; 只取开头)"
svnadmin dump -q --incremental -r 9 $R 2>/dev/null | head -60
echo
echo "# ===== 内容与 Git 的合并结果比较 ====="
echo "# Git 侧: base.sh 的 mk_A mk_B mk_diverged, 然后在 main 上 git merge topic"
git_scene "$RUN/g" mk_B mk_diverged
cd "$RUN/g"
echo "\$ git merge --no-edit topic"; gitq merge --no-edit topic 2>&1; echo "# exit code: $?"
echo "\$ git log --graph --oneline"; gitq log --graph --oneline
echo "\$ git rev-parse --short HEAD^{tree}   (期望 76926bd)"; gitq rev-parse --short HEAD^{tree}
echo "\$ git cat-file -p HEAD   (头几行: 两个 parent)"; gitq cat-file -p HEAD | sed 's/ lab <.*$/ lab <...>/'
echo "\$ git ls-tree -r HEAD"; gitq ls-tree -r HEAD
rm -rf "$RUN/x"; svn export -q "$(svn_url trunk)@HEAD" "$RUN/x"
echo "# svn export trunk@HEAD 的每个文件做 git hash-object, 与上面 Git 合并结果的 blob 名逐个比较"
( cd "$RUN/x"; find . -type f | sort | sed 's|^\./||' | while read -r f; do h=$(gitq hash-object "$f"); g=$(gitq -C "$RUN/g" rev-parse HEAD:"$f" 2>&1); echo "$h $f   git 合并结果里是 $g   $([ "$h" = "$g" ] && echo equal || echo DIFFERENT)"; done )
echo "# Git 合并结果的文件个数: $(gitq -C $RUN/g ls-tree -r HEAD | wc -l); svn export 的文件个数: $(find $RUN/x -type f | wc -l)"
svn_stop_server "$RUN/s"
}
main 2>&1 | scrub
