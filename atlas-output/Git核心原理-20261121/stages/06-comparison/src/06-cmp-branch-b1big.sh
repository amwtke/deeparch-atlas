#!/bin/bash
# B1 大仓库(svn): n 个文件的 trunk, svn copy ^/trunk ^/branches/<名>。用法: bash 06-cmp-branch-b1big.sh <n> <端口>
. /home/lima.guest/lab/cmp/branch/tools/06-cmp-branch-lib.sh
N=$1; PORT=$2; RUN=$BR/runs/b1big-svn-$N
rm -rf "$RUN"; mkdir -p "$RUN"
main() {
echo "# B1 大仓库 svn, n=$N。mk_big_svn: r1 layout, r2 'big: $N files'"
SVN_PORT=$PORT mk_big_svn "$RUN/s" $N || echo "# FAIL setup"
cd "$RUN/s/wc"; R=$RUN/s/repo
echo "# 工作副本文件数: $(find . -path ./.svn -prune -o -type f -print | wc -l)"
runsh "cat $R/db/current; ls $R/db/revs/*/ | head -5; ls -l $R/db/revs/0/2 $R/db/revprops/0/2"
echo "# 仓库普通文件总字节数: $(repo_bytes $R)   文件数: $(find $R -type f | wc -l)"
echo
echo "# ===== 计时: 3 次 svn copy(普通运行, 无 strace), 每次到不同的分支名 ====="
for t in t1 t2 t3; do
  a=$(now); svn copy -q ^/trunk ^/branches/$t -m "branch $t" >/dev/null 2>&1; rc=$?; b=$(now)
  rev=$(cat $R/db/current)
  echo "# svn copy ^/trunk ^/branches/$t : 退出码 $rc, 客户端 wall time $(ms $a $b) ms, 新版本 r$rev, db/revs/0/$rev 字节 $(stat -c %s $R/db/revs/0/$rev), db/revprops/0/$rev 字节 $(stat -c %s $R/db/revprops/0/$rev)"
done
echo "# 仓库普通文件总字节数(3 次复制之后): $(repo_bytes $R)   文件数: $(find $R -type f | wc -l)"
runs log -v -r HEAD ^/
rev=$(cat $R/db/current)
echo "# 最后一个新版本文件的开头 700 字节 cat -v (其余部分是二进制索引):"
head -c 700 $R/db/revs/0/$rev | cat -v
echo
echo "# ===== strace: 客户端与 svnserve 同时跟踪, svn copy ^/trunk ^/branches/feature ====="
srv_trace_start "$RUN/s" $BR/raw/b1big-svn-$N-server.raw
svnt $BR/raw/b1big-svn-$N-client.raw copy -q ^/trunk ^/branches/feature -m 'branch feature'
srv_trace_stop "$RUN/s"
rev=$(cat $R/db/current)
echo "# 这一次: 新版本 r$rev, db/revs/0/$rev 字节 $(stat -c %s $R/db/revs/0/$rev)"
echo
echo "# ----- 客户端缩减汇总(只打印汇总, 不列逐条) -----"
reduce_client $BR/raw/b1big-svn-$N-client.raw "$RUN/s/wc" "$RUN/s/wc" "$RUN/s/repo" --summary --cap 12 | scrub
echo
echo "# ----- 服务器缩减汇总(只打印汇总) -----"
echo "# 服务器 openat 次数含 txn 目录里的临时文件; '文件打开次数' 即下面的 openat 成功次数"
reduce_client $BR/raw/b1big-svn-$N-server.raw "$RUN/s" "$RUN/s/wc" "$RUN/s/repo" --summary --cap 14 | scrub
echo "# 服务器 strace 里 db/revs 和 db/revprops 下被打开的文件(去重计数):"
grep -E 'openat\(' $BR/raw/b1big-svn-$N-server.raw | grep -o "\"$RUN/s/repo/db/\(revs\|revprops\|rep-cache\)[^\"]*\"" | tr -d '"' | sort | uniq -c | scrub
svn_stop_server "$RUN/s"
}
main 2>&1 | scrub
