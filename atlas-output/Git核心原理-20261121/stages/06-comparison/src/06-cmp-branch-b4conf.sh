#!/bin/bash
# B4 冲突合并。用法: bash 06-cmp-branch-b4conf.sh <名字> <端口>
#   场景: 全新服务器, svn_mk_diverged 之后 svn_mk_conflict(r9 T3 在 topic, r10 M3 在 trunk, 两边都改 README.md 第一行); wc 在 trunk 且已 update
. /home/lima.guest/lab/cmp/branch/tools/06-cmp-branch-lib.sh
RUN=$BR/runs/b4conf-$1; PORT=$2
rm -rf "$RUN"; mkdir -p "$RUN"
main() {
echo "# B4 冲突合并"
svn_mk_server "$RUN/s" $PORT && svn_mk_A "$RUN/s" && svn_mk_B && svn_mk_diverged && svn_mk_conflict || echo "# FAIL setup"
cd "$RUN/s/wc"
runs log -q -r 9:10 ^/
runs info --show-item revision
echo "\$ cat README.md  (trunk@10)"; cat README.md
echo; echo "# ===== 命令 ====="
runs merge ^/branches/topic --non-interactive
runs status
echo "\$ ls -l (工作副本根目录)"; ls -l
for f in README.md README.md.working README.md.merge-left* README.md.merge-right*; do [ -f "$f" ] && { echo "\$ cat $f"; cat "$f"; }; done
echo "\$ ls -l src"; ls -l src
runs propget svn:mergeinfo .
runs diff --depth empty .
echo; echo "# ===== 收尾办法 1: 手改 README.md 后 svn resolve --accept working, 提交 (在切换命令结束时 cp -a 出来的副本 fin 里做) ====="
rm -rf "$RUN/fin"; cp -a "$PWD" "$RUN/fin"; cd "$RUN/fin"
echo "# 手改: 把 README.md 写成下面的内容(去掉冲突标记, 取两边标题合并)"
echo "\$ printf '# demo (main+topic)\\n\\nA small project used in the examples.\\n\\nSee docs/guide.md.\\n' > README.md"
printf '# demo (main+topic)\n\nA small project used in the examples.\n\nSee docs/guide.md.\n' > README.md
runs commit -m 'merge topic' 
echo "# (上一条: 没解决冲突就提交, 看 svn 的反应)"
runs resolve --accept working README.md
runs status
echo "\$ ls   (解决之后根目录里的东西)"; ls
runs commit -m 'merge topic with resolved README'
runs update
runs status
runs log -v -r HEAD ^/
runs propget svn:mergeinfo .
runs mergeinfo --show-revs eligible ^/branches/topic ^/trunk
echo; echo "# ===== 收尾办法 2: 放弃, svn revert -R . (在另一个 cp -a 副本 giveup 里做) ====="
cd "$RUN/s/wc"; rm -rf "$RUN/giveup"; cp -a "$PWD" "$RUN/giveup"; cd "$RUN/giveup"
runs revert -R .
runs status
echo "\$ ls -l . src"; ls -l . src
echo "# 恢复后的 README.md:"; cat README.md
runs propget svn:mergeinfo .
echo "# 恢复后 src/extra.c 是否还在: $([ -e src/extra.c ] && echo 在 || echo 不在)"
svn_stop_server "$RUN/s"
}
main 2>&1 | scrub
