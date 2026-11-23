#!/bin/bash
# A1: 一个新文件从工作副本到仓库。用法: 06-cmp-store-A1.sh plain <名字> <端口> | strace <名字> <端口>
. "$(dirname "$(readlink -f "$0")")/06-cmp-store-lib.sh"
mode=$1; name=$2; port=$3
newrun "$name" "$port" || exit 1
R=$RUNDIR/repo; W=$RUNDIR/wc
moment() {
  echo; echo "# ===== 时刻 $1: $2 ====="
  c svn status
  wcdb docs docs/guide.md
  pristine_list "$W"
  srvstate "$R"
}
say "A1: 起点 = svn_mk_A 之后(r2)"
moment 0 "起点(已有 A, r2)"
say "svn_write_guide 写出 docs/guide.md(44 字节),还没有 svn add"
svn_write_guide
echo "\$ svn_write_guide   # mkdir docs; printf ... > docs/guide.md"
c ls -l docs/guide.md
moment 1 "只写了文件,未 add"
if [ $mode = strace ]; then
  restart_server_strace "$RAW/A1-$name-server.raw"
  say "svnserve 已换成 strace 下的实例(原始输出 <ST>/raw/A1-$name-server.raw)"
  t_add0=$(now); cx tstrace "$RAW/A1-$name-client-add.raw" add docs; t_add1=$(now)
else
  cx svn add docs
fi
moment 2 "svn add docs 之后"
if [ $mode = strace ]; then
  t_c0=$(now); cx tstrace "$RAW/A1-$name-client-commit.raw" commit -m 'B: add guide'; t_c1=$(now)
else
  cx svn commit -m 'B: add guide'
fi
moment 3 "svn commit -m 'B: add guide' 之后"
c svn log -v -r HEAD
c svn status
c svn info --show-item revision
c svn info --show-item last-changed-revision
if [ $mode = strace ]; then
  sleep 0.5
  echo; echo "# ============ strace 缩减 ============"
  say "缩减方法: 06-cmp-store-reduce.py,strace -f -yy -ttt -s 0 -e trace=%file,%desc,%process,%network;只保留运行目录下的文件事件和端口 37xx 的套接字事件,同一进程对同一目标连续的同类调用合并成一行(xN 次、合计字节),sqlite 文件上的 fcntl 加锁只计数。+秒 相对于窗口内第一个事件。C=客户端 svn 进程,S=服务器 svnserve 进程。"
  echo; say "--- svn add docs: 客户端 ---"
  "$RED" --from $t_add0 --to $t_add1 C=$RAW/A1-$name-client-add.raw | _filt
  say "--- svn add docs 期间服务器端的事件(窗口 $(printf '%.2f' $(echo "$t_add1 - $t_add0" | bc)) 秒) ---"
  "$RED" --from $t_add0 --to $t_add1 S=$RAW/A1-$name-server.raw | _filt
  echo; say "--- svn commit: 客户端(时间起点 = commit 命令开始) ---"
  "$RED" --from $t_c0 --to $t_c1 --t0 $t_c0 C=$RAW/A1-$name-client-commit.raw | _filt
  echo; say "--- svn commit: 服务器端,压缩版(时间起点同上,所以与客户端的 +秒 可直接对照;db/transactions/<txn>/ 和 db/txn-protorevs/ 下的文件按文件汇总,只读 open+read 合并;完整版在 CS-A1-strace-server-full.log) ---"
  "$RED" --compact --from $t_c0 --to $t_c1 --t0 $t_c0 S=$RAW/A1-$name-server.raw | _filt
  "$RED" --from $t_c0 --to $t_c1 --t0 $t_c0 S=$RAW/A1-$name-server.raw | _filt > "$LOGS/CS-A1-strace-server-full.log"
  echo; say "原始文件行数: add 客户端 $(wc -l < $RAW/A1-$name-client-add.raw), commit 客户端 $(wc -l < $RAW/A1-$name-client-commit.raw), 服务器(全程) $(wc -l < $RAW/A1-$name-server.raw)"
  say "svn add 的客户端 strace 里 socket/connect 调用数: $(grep -c -E ' (socket|connect)\(' $RAW/A1-$name-client-add.raw)"
fi
stop_server
