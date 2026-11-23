#!/bin/bash
# B2 小仓库(普通运行): 干净工作副本在 trunk, svn switch ^/branches/feature, 再切回。用法: bash 06-cmp-branch-b2plain.sh <名字> <端口>
. /home/lima.guest/lab/cmp/branch/tools/06-cmp-branch-lib.sh
RUN=$BR/runs/b2plain-$1; PORT=$2
rm -rf "$RUN"; mkdir -p "$RUN"
main() {
echo "# B2 切换干净的工作副本(普通运行)。场景: r1 layout, r2 A, r3 B, r4 branch feature, r5 C; 然后全新检出 trunk 到 wc2"
b2_build
runs update
runs info
runs status
echo "# --- 切换前的 wc.db NODES (local_relpath|op_depth|repos_path|revision|kind|presence|checksum) ---"
wc_nodes
echo "# 切换前 pristine:"; wc_pristine
echo "# 切换前工作文件:"; wc_files
wc_files > $RUN/files.before; cp .svn/wc.db $RUN/wc.before.db; wc_nodes > $RUN/nodes.before; wc_pristine > $RUN/pr.before
for f in README.md docs/guide.md src/main.c src/util.c src/util.h; do echo "$(sha1sum $f | cut -c1-40) $f"; done
sleep 1.1; touch $RUN/marker; sleep 1.1
echo; echo "# --- 命令 ---"
runs switch ^/branches/feature
echo; echo "# --- 切换后 ---"
runs info
runs status
echo "# 切换后 wc.db NODES:"; wc_nodes
echo "# 切换后 pristine:"; wc_pristine
echo "# 切换后工作文件:"; wc_files
wc_files > $RUN/files.after; wc_nodes > $RUN/nodes.after; wc_pristine > $RUN/pr.after
for f in README.md src/main.c src/util.c src/util.h src/net/socket.c; do echo "$(sha1sum $f | cut -c1-40) $f"; done
echo "# 工作文件前后差异(< 之前 > 之后; 含 inode 和 mtime, 看谁被重建):"
diff $RUN/files.before $RUN/files.after
echo "# pristine 前后差异:"
diff $RUN/pr.before $RUN/pr.after
echo "# NODES 前后差异:"
diff $RUN/nodes.before $RUN/nodes.after
echo "# NODES 里 repos_path 变了的行数(用 attach 比较切换前的 wc.db 副本; 只比 op_depth=0 的行):"
sqlite3 .svn/wc.db "attach '$RUN/wc.before.db' as b; select count(*) from nodes n join b.nodes o on n.wc_id=o.wc_id and n.local_relpath=o.local_relpath and n.op_depth=o.op_depth where n.repos_path<>o.repos_path; select count(*) from nodes n join b.nodes o on n.wc_id=o.wc_id and n.local_relpath=o.local_relpath and n.op_depth=o.op_depth where n.repos_path=o.repos_path and n.revision=o.revision and ifnull(n.checksum,'')=ifnull(o.checksum,'');"
echo "# (第一个数: repos_path 变了的行数; 第二个数: repos_path、revision、checksum 都没变的行数)"
echo "# wc.db 大小前后: $(stat -c %s $RUN/wc.before.db) -> $(stat -c %s .svn/wc.db)"
echo "# 工作副本里比 marker 新的文件和目录(find -newer, 不含 .svn):"
find . -path ./.svn -prune -o -newer $RUN/marker -printf '%p %y %s\n' | sort
echo "# .svn 里比 marker 新的文件:"
find .svn -newer $RUN/marker -type f -printf '%p %s\n' | sort
echo
echo "# --- 切回 trunk ---"
runs switch ^/trunk
runs info --show-item relative-url
runs info --show-item revision
runs status
echo "# 切回后工作文件 sha1(与切换前相同?):"
for f in README.md docs/guide.md src/main.c src/util.c src/util.h; do echo "$(sha1sum $f | cut -c1-40) $f"; done
ls -R . | grep -v '^$' | head -30
svn_stop_server "$RUN/s"
}
main 2>&1 | scrub
