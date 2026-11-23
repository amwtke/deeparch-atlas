#!/bin/bash
# A7: 被打断的提交。用法: 06-cmp-store-A7.sh <尝试编号 1|2|3>   (n=1000 的大项目,改 500 个文件,端口 3709)
. "$(dirname "$(readlink -f "$0")")/06-cmp-store-lib.sh"
att=$1; N=1000
BASE=$ST/A7-$att
SVN_PORT=3709 mk_big_svn $BASE/svn $N || exit 1
RUNDIR=$BASE/svn; PORT=3709; export RUNDIR PORT
R=$RUNDIR/repo; W=$RUNDIR/wc
cd $W
cxq() { # 同 cx,但长输出只留头 3 行、尾 3 行和总行数
  _q "$@" | _filt; "$@" > /tmp/_a7_q.$$ 2>&1; local e=$?; _filt < /tmp/_a7_q.$$ > /tmp/_a7_q2.$$
  local n; n=$(wc -l < /tmp/_a7_q2.$$)
  if [ $n -le 8 ]; then cat /tmp/_a7_q2.$$; else head -3 /tmp/_a7_q2.$$; echo "  ... (输出共 $n 行,中间省略; 其中 Sending 行 $(grep -c '^Sending' /tmp/_a7_q2.$$) 条)"; tail -3 /tmp/_a7_q2.$$; fi
  echo "[exit $e]"; return $e
}
snap() { # <标签>
  echo; echo "# ----- $1 -----"
  echo "\$ svn status | awk '{print substr(\$0,1,3)}' | sort | uniq -c   # 前三列(第 3 列是锁列 L)"
  svn status | awk '{print substr($0,1,3)}' | sort | uniq -c
  echo "\$ svn status | grep -c '^..L'  -> $(svn status | grep -c '^..L')"
  echo "# wc.db: WC_LOCK 行数=$(sqlite3 -readonly .svn/wc.db 'select count(*) from WC_LOCK') WORK_QUEUE 行数=$(sqlite3 -readonly .svn/wc.db 'select count(*) from WORK_QUEUE') NODES=$(sqlite3 -readonly .svn/wc.db 'select count(*) from NODES') PRISTINE=$(sqlite3 -readonly .svn/wc.db 'select count(*) from PRISTINE')"
  echo "\$ sqlite3 wc.db 'select * from WC_LOCK'"; sqlite3 -readonly -header .svn/wc.db 'select * from WC_LOCK'
  echo "\$ sqlite3 wc.db 'select id, length(work) from WORK_QUEUE limit 5'"; sqlite3 -readonly -header .svn/wc.db 'select id, length(work) as work_bytes from WORK_QUEUE limit 5'
  echo "\$ sqlite3 wc.db 'select count(*), min(revision), max(revision) from NODES where kind=\"file\"'  (已提交修订号的分布)"; sqlite3 -readonly .svn/wc.db "select count(*), min(revision), max(revision), sum(revision=2), sum(revision>2) from NODES where kind='file' and op_depth=0"
  echo "# .svn/tmp: $(ls -A .svn/tmp | wc -l) 个文件; pristine 文件 $(find .svn/pristine -type f | wc -l) 个; 工作副本里 *.tmp / *.svn-base 之类散落文件: $(find . -path ./.svn -prune -o \( -name '*.tmp' -o -name '*.svn-base' \) -print | wc -l)"
}
srv() { # <标签>
  echo "# 服务器($1): db/current=$(tr -d '\n' < $R/db/current) txn-current=$(tr -d '\n' < $R/db/txn-current); db/revs/0 = [$(ls $R/db/revs/0 | sort -V | tr '\n' ' ')]"
  echo "#   db/transactions: [$(ls -A $R/db/transactions | tr '\n' ' ')] ; db/txn-protorevs: [$(ls -A $R/db/txn-protorevs | tr '\n' ' ')]"
  for t in $(ls -A $R/db/transactions); do echo "#   $t 内文件 $(ls $R/db/transactions/$t | wc -l) 个, 字节 $(find $R/db/transactions/$t -type f -printf '%s\n' | awk '{s+=$1} END{print s+0}')"; done
  for t in $(ls -A $R/db/txn-protorevs); do echo "#   txn-protorevs/$t 字节 $(stat -c %s $R/db/txn-protorevs/$t)"; done
  echo "\$ svnadmin lstxns repo"; svnadmin lstxns $R
}
say "尝试 $att: n=$N 的大项目(r2),改 500 个文件(f00000..f00499 各追加一行)"
for i in $(seq 0 499); do printf 'edit\n' >> "$(printf 'd%03d/f%05d.txt' $((i/50)) $i)"; done
c svn status | head -3
say "svn status 条数: $(svn status | wc -l)"
snap "提交前"
srv "提交前"
export STRACE_S=64
restart_server_strace "$RAW/A7-$att-server.raw"
raw=$RAW/A7-$att-client.raw; rm -f $raw
say "在 strace 下启动 svn commit(后台),轮询原始 strace 文件,出现往套接字写的 'open-root'(编辑器驱动开始: 客户端发出 open-root 命令)后立刻 kill -9"
setsid strace -f -ttt -yy -s 64 -e "$STRACE_E" -o $raw $SVN_LAB_TOOLS/svn-lab commit -m 'big edit' >/tmp/_a7_out.$att 2>&1 &
SP=$!
for _ in $(seq 1 3000); do grep -q 'write(.*TCP.*open-root' $raw 2>/dev/null && break; sleep 0.002; done
t_seen=$(now)
CP=$(pgrep -P $SP | head -1)
kill -9 $CP; t_kill=$(now)
say "kill -9 发给 svn 进程(pid 见下)。从看到 open-root 的写到发出 kill: $(printf '%.0f' $(echo "($t_kill - $t_seen) * 1000" | bc)) 毫秒(轮询间隔 2 ms + 进程创建)。"
sleep 2
wait $SP 2>/dev/null
echo "\$ (被打断的 svn commit 的标准输出/错误)"; n=$(wc -l < /tmp/_a7_out.$att); head -3 /tmp/_a7_out.$att | _filt; echo "  ... (共 $n 行; 其中 Sending 行 $(grep -c '^Sending' /tmp/_a7_out.$att) 条, 有 Transmitting 行吗: $(grep -c '^Transmitting' /tmp/_a7_out.$att))"; tail -2 /tmp/_a7_out.$att | _filt
tw=$(grep -c 'write(.*TCP' $raw); tr_=$(grep -c 'read(.*TCP' $raw)
say "客户端原始 strace: 往套接字的 write 调用 $tw 次, read 调用 $tr_ 次; 总行数 $(wc -l < $raw); 结尾: $(tail -1 $raw | cut -c1-120)"
say "--- 客户端 strace 缩减(最后 12 条事件;缩减方法见 CS-A1-strace.log 开头) ---"
"$RED" C=$raw | tail -12 | _filt
say "客户端 往套接字写 的字节合计: $(grep 'write(.*TCP' $raw | grep -o ') = [0-9]*$' | awk '{s+=$3} END{print s+0}'); 从套接字读的字节合计: $(grep 'read(.*TCP' $raw | grep -o ') = [0-9]*$' | awk '{s+=$3} END{print s+0}')"
say "--- 服务器 strace: 从 kill 之前一点到结束(缩减 --compact;只看 kill 之后) ---"
"$RED" --compact --from $t_seen --t0 $t_seen S=$RAW/A7-$att-server.raw | _filt > /tmp/_a7_srv.$att; say "(服务器压缩列表共 $(wc -l < /tmp/_a7_srv.$att) 行,下面只列开头 22 行和最后 12 行)"; head -22 /tmp/_a7_srv.$att; echo "..."; tail -12 /tmp/_a7_srv.$att
say "服务器原始 strace 中 kill 之后的 unlink/unlinkat 数: $(awk -v t=$t_kill '$2>=t' $RAW/A7-$att-server.raw | grep -c -E 'unlink(at)?\(')"
snap "kill 之后"
srv "kill 之后(已等 2 秒)"
stop_server
svn_stop_server $RUNDIR
# 重新用普通 svnserve 起服务器(继续用同一个仓库)
svnserve -d -r "$R" --listen-host 127.0.0.1 --listen-port 3709 --pid-file "$RUNDIR/svnserve.pid"; sleep 0.5
say "== 工作副本拷贝 wcB(cp -a): 一份直接再 commit,另一份先 svn cleanup =="
cp -a $W $RUNDIR/wcB
say "-- 直接 svn commit(原工作副本) --"
cd $W
cxq svn commit -m 'big edit again'
snap "再 commit 之后(原工作副本)"
srv "再 commit 之后"
say "-- wcB: svn cleanup --"
cd $RUNDIR/wcB
cx svn status | head -3
cx svn cleanup
snap "wcB svn cleanup 之后"
srv "cleanup 之后"
cxq svn commit -m 'big edit after cleanup'
snap "wcB cleanup 后再 commit"
srv "最后"
c svn log -q -l 3 ^/
stop_server
