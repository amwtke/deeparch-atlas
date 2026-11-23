#!/bin/bash
# B2 大仓库(svn): n 个文件, 分支 feature 与 trunk 只差 3 个文件(改 d000/f00000.txt, 加 d000/new.txt, 删 d000/f00001.txt)。
# 用法: bash 06-cmp-branch-b2big.sh <n> <端口>
. /home/lima.guest/lab/cmp/branch/tools/06-cmp-branch-lib.sh
N=$1; PORT=$2; RUN=$BR/runs/b2big-svn-$N
rm -rf "$RUN"; mkdir -p "$RUN"
main() {
echo "# B2 大仓库 svn, n=$N"
SVN_PORT=$PORT mk_big_svn "$RUN/s" $N || echo "# FAIL setup"
cd "$RUN/s/wc"; R=$RUN/s/repo
svn copy -q ^/trunk ^/branches/feature -m 'branch feature' >/dev/null 2>&1
svn switch -q ^/branches/feature
printf 'changed on feature\n' >> d000/f00000.txt
printf 'new on feature\n' > d000/new.txt
svn add -q d000/new.txt; svn rm -q d000/f00001.txt
svn commit -q -m 'feature: 1 changed, 1 added, 1 deleted'
svn switch -q ^/trunk; svn update -q
echo "# 场景: r1 layout, r2 big, r3 branch feature, r4 feature 上 改 1 个/加 1 个/删 1 个 (d000/f00000.txt 改, d000/new.txt 加, d000/f00001.txt 删); 工作副本现在在 trunk"
runs info --show-item relative-url
runs info --show-item revision
echo "# 工作副本文件数: $(find . -path ./.svn -prune -o -type f -print | wc -l); wc.db 字节 $(stat -c %s .svn/wc.db); NODES 行数 $(sqlite3 .svn/wc.db 'select count(*) from nodes'); pristine 文件数 $(find .svn/pristine -type f | wc -l)"
echo "# 分支与 trunk 的差别(svn diff --summarize):"
runs diff --summarize ^/trunk ^/branches/feature
echo
echo "# ===== 一次切换的输出(不带 -q) ====="
runs switch ^/branches/feature
runs switch ^/trunk
echo
echo "# ===== 计时: svn switch -q ^/branches/feature, 共 5 次(每次之前先切回 trunk, 不计时); 单位 ms ====="
ts=""
for i in 1 2 3 4 5; do
  a=$(now); svn switch -q ^/branches/feature >/dev/null 2>&1; b=$(now)
  ts="$ts $(ms $a $b)"; svn switch -q ^/trunk >/dev/null 2>&1
done
echo "# 5 次: $ts"
echo "# 最快: $(echo $ts | tr ' ' '\n' | sort -n | head -1) ms"
echo "# (svn switch -q ^/trunk 切回的 5 次未计时)"
echo
echo "# ===== 跟踪: 一次 svn switch ^/branches/feature, 客户端与服务器同时 strace ====="
cp .svn/wc.db $RUN/wc.before.db; wc_nodes > $RUN/nodes.before
sleep 1.1; touch $RUN/marker; sleep 1.1
srv_trace_start "$RUN/s" $BR/raw/b2big-svn-$N-server.raw
svnt $BR/raw/b2big-svn-$N-client.raw switch ^/branches/feature
srv_trace_stop "$RUN/s"
echo "# --- 客户端汇总 ---"
reduce_client $BR/raw/b2big-svn-$N-client.raw "$RUN/s/wc" "$RUN/s/wc" "$RUN/s/repo" --summary --cap 8 | scrub | grep -v "^  <WC>/.svn/tmp\|UDP:"
echo "# --- 服务器汇总 ---"
reduce_client $BR/raw/b2big-svn-$N-server.raw "$RUN/s" "$RUN/s/wc" "$RUN/s/repo" --summary --cap 12 | scrub | grep -E "TCP 合计|^openat|^TOTAL|^  <REPO>/db/rev"
echo "# 服务器 strace 里 db/revs db/revprops 下被打开的文件(去重计数):"
grep -E 'openat\(' $BR/raw/b2big-svn-$N-server.raw | grep -o "\"$RUN/s/repo/db/\(revs\|revprops\|rep-cache\)[^\"]*\"" | tr -d '"' | sort | uniq -c | scrub
echo
echo "# --- 切换后的磁盘变化 ---"
echo "# 工作文件(不含 .svn)比 marker 新的普通文件: $(find . -path ./.svn -prune -o -type f -newer $RUN/marker -print | wc -l) 个:"
find . -path ./.svn -prune -o -type f -newer $RUN/marker -printf '  %p %s\n' | sort | head -10
echo "# 工作副本里比 marker 新的目录(不含 .svn): $(find . -path ./.svn -prune -o -type d -newer $RUN/marker -print | wc -l) 个"
echo "# 新增的 pristine 文件: $(find .svn/pristine -type f -newer $RUN/marker | wc -l)"
echo "# wc.db 字节: $(stat -c %s $RUN/wc.before.db) -> $(stat -c %s .svn/wc.db)   NODES 行数: $(sqlite3 $RUN/wc.before.db 'select count(*) from nodes') -> $(sqlite3 .svn/wc.db 'select count(*) from nodes')"
echo "# NODES 里 repos_path 变了的行数 / repos_path 没变的行数(attach 切换前 wc.db 的副本):"
sqlite3 .svn/wc.db "attach '$RUN/wc.before.db' as b; select count(*) from nodes n join b.nodes o on n.wc_id=o.wc_id and n.local_relpath=o.local_relpath and n.op_depth=o.op_depth where n.repos_path<>o.repos_path; select count(*) from nodes n join b.nodes o on n.wc_id=o.wc_id and n.local_relpath=o.local_relpath and n.op_depth=o.op_depth where n.repos_path=o.repos_path;"
echo "# 其中 repos_path 变了、而 revision 和 checksum 都没变的行数(即纯粹因为路径变了而重写的行):"
sqlite3 .svn/wc.db "attach '$RUN/wc.before.db' as b; select count(*) from nodes n join b.nodes o on n.wc_id=o.wc_id and n.local_relpath=o.local_relpath and n.op_depth=o.op_depth where n.repos_path<>o.repos_path and n.revision=o.revision and ifnull(n.checksum,'')=ifnull(o.checksum,'');"
echo
echo "# ===== strace -c: 客户端一次 svn switch ^/trunk (切回), 按系统调用种类计数 ====="
echo "\$ strace -c -f svn switch ^/trunk"
strace -c -f -o $BR/raw/b2big-svn-$N.count /usr/bin/svn $SVN_OPTS switch ^/trunk 2>&1
head -60 $BR/raw/b2big-svn-$N.count
echo
echo "# ===== strace -c: 客户端一次 svn switch ^/branches/feature ====="
echo "\$ strace -c -f svn switch ^/branches/feature"
strace -c -f -o $BR/raw/b2big-svn-$N.count2 /usr/bin/svn $SVN_OPTS switch -q ^/branches/feature 2>&1
head -60 $BR/raw/b2big-svn-$N.count2
svn_stop_server "$RUN/s"
}
main 2>&1 | scrub
