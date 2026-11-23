#!/bin/bash
# B1 小仓库的 strace: 客户端 svn copy 和 svnserve 同时被跟踪。用法: bash 06-cmp-branch-b1strace.sh <端口>
. /home/lima.guest/lab/cmp/branch/tools/06-cmp-branch-lib.sh
RUN=$BR/runs/b1strace; PORT=$1
rm -rf "$RUN"; mkdir -p "$RUN"
main() {
echo "# B1 strace: 客户端 /usr/bin/svn 在 strace -f -yy -ttt 下; svnserve 也在 strace -f -yy -ttt 下(从头启动)。原始文件留在虚拟机 \$BR/raw/b1-client.raw 和 b1-server.raw"
svn_mk_server "$RUN/s" $PORT && svn_mk_A "$RUN/s" && svn_mk_B || echo "# FAIL setup"
cd "$RUN/s/wc"; R=$RUN/s/repo
srv_trace_start "$RUN/s" $BR/raw/b1-server.raw
svnt $BR/raw/b1-client.raw copy ^/trunk ^/branches/feature -m 'branch feature'
srv_trace_stop "$RUN/s"
echo "# 命令之后: db/current=$(cat $R/db/current); db/revs/0/4 字节=$(stat -c %s $R/db/revs/0/4)"
echo
echo "# ===== 客户端(svn)缩减结果 ====="
echo "# 缩减规则: 只留路径在工作副本(<WC>)或仓库(<REPO>)下的文件调用, 其余(/usr /lib /etc /proc ...)丢弃; 套接字读写按方向合并; 列表最多 120 条"
reduce_client $BR/raw/b1-client.raw "$RUN/s/wc" "$RUN/s/wc" "$RUN/s/repo" --list-max 120 | scrub
echo
echo "# ===== 客户端: 套接字之外有没有对工作副本的写(grep 原始 strace 里 openat 带 O_WRONLY/O_RDWR/O_CREAT 且路径在 wc 下) ====="
grep -E 'openat\(.*(O_WRONLY|O_RDWR|O_CREAT)' $BR/raw/b1-client.raw | grep "$RUN/s/wc" | cut -c1-200 | sed -E 's/^[0-9]+ +[0-9.]+ //'
echo "# (上面列出的是以可写方式打开的调用; 有没有真正的 write/pwrite 调用见上面缩减结果里的 '写过的文件' 为 0 个)"
echo "# 原始 strace 里在 wc 下的 write/pwrite64/rename/unlink/mkdir 调用条数: $(grep -E '^[0-9]+ +[0-9.]+ (write|pwrite64|rename|renameat|renameat2|unlink|unlinkat|mkdir|mkdirat)\(' $BR/raw/b1-client.raw | grep -c "$RUN/s/wc")"
echo
echo "# ===== 服务器(svnserve)缩减结果 ====="
echo "# 缩减规则同上, 只有仓库(<REPO>)目录映射; 列表最多 150 条"
reduce_client $BR/raw/b1-server.raw "$RUN/s" "$RUN/s/wc" "$RUN/s/repo" --list-max 150 | scrub
svn_stop_server "$RUN/s"
}
main 2>&1 | scrub
