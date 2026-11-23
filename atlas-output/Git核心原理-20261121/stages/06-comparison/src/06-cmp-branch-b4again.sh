#!/bin/bash
# B4 第二次、第三次合并。用法: bash 06-cmp-branch-b4again.sh <名字> <端口>
#   先 svn_mk_diverged 并做第一次 svn merge + commit (r9, 与 b4merge 相同, 这里只静默做); topic 上再提交 T4(新增 src/more.c) 为 r10
. /home/lima.guest/lab/cmp/branch/tools/06-cmp-branch-lib.sh
RUN=$BR/runs/b4again-$1; PORT=$2
rm -rf "$RUN"; mkdir -p "$RUN"
main() {
echo "# B4 第二次/第三次合并。场景: r1..r8 同 b4merge; r9 = 第一次 svn merge ^/branches/topic 的提交('merge topic', 静默做); r10 = topic 上的 T4(新增 src/more.c)"
svn_mk_server "$RUN/s" $PORT && svn_mk_A "$RUN/s" && svn_mk_B && svn_mk_diverged || echo "# FAIL setup"
cd "$RUN/s/wc"
svn merge -q ^/branches/topic >/dev/null 2>&1; svn commit -q -m 'merge topic' >/dev/null 2>&1; svn update -q
runs log -q -r 9:9 ^/
svn checkout -q "$(svn_url branches/topic)" "$RUN/s/wc-topic"
( cd "$RUN/s/wc-topic"; printf 'int more(void)\n{\n    return 7;\n}\n' > src/more.c; svn add -q src/more.c; svn commit -q -m 'T4: add more' )
runs log -v -r 10 ^/
runs update
echo "# 第二次合并之前 trunk 的 svn:mergeinfo:"
runs propget svn:mergeinfo .
runs mergeinfo --show-revs merged ^/branches/topic ^/trunk
runs mergeinfo --show-revs eligible ^/branches/topic ^/trunk
echo; echo "# ===== 第二次合并 ====="
runs merge ^/branches/topic
runs status
runs diff
echo "# 第二次合并之后(未提交)trunk 的 svn:mergeinfo:"
runs propget svn:mergeinfo .
runs commit -m 'merge topic again'
runs update
echo "# 提交之后:"
runs propget svn:mergeinfo .
runs mergeinfo --show-revs merged ^/branches/topic ^/trunk
runs mergeinfo --show-revs eligible ^/branches/topic ^/trunk
runs log -v -g -r HEAD ^/trunk
echo "# 版本 11 的 svnlook changed 和文件大小:"
echo "\$ svnlook changed -r 11 <REPO>"; svnlook changed -r 11 $RUN/s/repo
echo "# db/revs/0/11 字节: $(stat -c %s $RUN/s/repo/db/revs/0/11)"
echo; echo "# ===== 第三次合并(topic 上没有新提交) ====="
runs merge ^/branches/topic
runs status
runs propget svn:mergeinfo .
runs mergeinfo --show-revs eligible ^/branches/topic ^/trunk
echo "# 第三次之后 svn diff(期望无输出):"
runs diff
echo "\$ cat $RUN/s/repo/db/current  (第三次合并还没提交, 所以仍是 11)"; cat $RUN/s/repo/db/current
echo; echo "# ===== 把第三次合并的结果也提交, 再合并第四次 ====="
runs commit -m 'merge topic (nothing new)'
runs update
echo "\$ svnlook changed -r 12 <REPO>"; svnlook changed -r 12 $RUN/s/repo
echo "# db/revs/0/12 字节: $(stat -c %s $RUN/s/repo/db/revs/0/12)"
runs merge ^/branches/topic
runs status
runs propget svn:mergeinfo .
svn_stop_server "$RUN/s"
}
main 2>&1 | scrub
