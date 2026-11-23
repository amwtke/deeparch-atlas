#!/bin/bash
# B2 小仓库的 strace: svn switch ^/branches/feature (客户端和 svnserve 同时跟踪), 再 svn switch ^/trunk。用法: bash 06-cmp-branch-b2strace.sh <端口>
. /home/lima.guest/lab/cmp/branch/tools/06-cmp-branch-lib.sh
RUN=$BR/runs/b2strace; PORT=$1
rm -rf "$RUN"; mkdir -p "$RUN"
main() {
echo "# B2 strace。原始文件在虚拟机 \$BR/raw/b2-switch-{client,server}.raw 和 b2-back-{client,server}.raw"
b2_build
runs update
cp .svn/wc.db $RUN/wc.before.db
srv_trace_start "$RUN/s" $BR/raw/b2-switch-server.raw
svnt $BR/raw/b2-switch-client.raw switch ^/branches/feature
srv_trace_stop "$RUN/s"
runs info --show-item relative-url
echo
echo "# ===== 客户端缩减(switch ^/branches/feature) ====="
echo "# 缩减规则: 只留路径在工作副本(<WC>)或仓库(<REPO>)下的文件调用; 套接字读写按方向合并; 逐条列表最多 140 条(其后只有汇总)。<WC> 即 wc2"
reduce_client $BR/raw/b2-switch-client.raw "$RUN/s/wc2" "$RUN/s/wc2" "$RUN/s/repo" --list-max 140 --cap 10 | scrub
echo
echo "# ===== wc.db 写入明细(原始 strace 里对 wc.db / wc.db-journal 的 pwrite64/write, 只列前 14 条: 路径 数据 长度 偏移) ====="
grep -E '^[0-9]+ +[0-9.]+ (pwrite64|write)\(' $BR/raw/b2-switch-client.raw | grep -E 'wc\.db' | sed -E 's/^[0-9]+ +[0-9.]+ //; s/"[^"]*"(\.\.\.)?/DATA/' | sed "s#$RUN#<RUN>#" | head -14
echo "# wc.db 页数: 大小 $(stat -c %s .svn/wc.db), page_size $(sqlite3 .svn/wc.db 'pragma page_size')"
echo
echo "# ===== 服务器缩减(switch) ====="
reduce_client $BR/raw/b2-switch-server.raw "$RUN/s" "$RUN/s/wc2" "$RUN/s/repo" --list-max 45 --cap 12 | scrub
echo "# 服务器 strace 里 db/revs db/revprops 下被打开的文件(去重计数):"
grep -E 'openat\(' $BR/raw/b2-switch-server.raw | grep -o "\"$RUN/s/repo/db/\(revs\|revprops\|rep-cache\)[^\"]*\"" | tr -d '"' | sort | uniq -c | scrub
echo
echo "# ===== 切回 trunk ====="
srv_trace_start "$RUN/s" $BR/raw/b2-back-server.raw
svnt $BR/raw/b2-back-client.raw switch ^/trunk
srv_trace_stop "$RUN/s"
echo "# ----- 客户端汇总 -----"
reduce_client $BR/raw/b2-back-client.raw "$RUN/s/wc2" "$RUN/s/wc2" "$RUN/s/repo" --summary --cap 8 | scrub | grep -E 'TCP 合计|^(unlink|rmdir|mkdir|rename) |^TOTAL|^  <WC>/.svn/wc.db'
echo "# (只摘了汇总里的 套接字合计/unlink/rmdir/mkdir/rename/TOTAL/wc.db 行)"
echo "# ----- 服务器汇总 -----"
reduce_client $BR/raw/b2-back-server.raw "$RUN/s" "$RUN/s/wc2" "$RUN/s/repo" --summary --cap 10 | scrub | grep -E 'TCP 合计|^TOTAL'
echo "# (只摘了 套接字合计 和 TOTAL 行)"
svn_stop_server "$RUN/s"
}
main 2>&1 | scrub
