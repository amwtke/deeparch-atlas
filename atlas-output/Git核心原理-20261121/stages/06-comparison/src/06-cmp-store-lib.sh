# store 助手公用函数。用法: source 本文件。
. /home/lima.guest/lab/cmp/tools/svnbase.sh
ST=/home/lima.guest/lab/cmp/store
LOGS=$ST/logs; RAW=$ST/raw; mkdir -p "$LOGS" "$RAW"
SRC=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")
RED=$SRC/06-cmp-store-reduce.py
STRACE_E='trace=%file,%desc,%process,%network'
export TZ=UTC

# 把运行目录前缀换成 <RUN>(RUNDIR 由 newrun 设置)
_filt() { sed -e "s#${FILT_P2:-@@@@}#<P2>#g" -e "s#${FILT_P:-@@@@}#<P1>#g" -e "s#$RUNDIR#<RUN>#g" -e "s#$ST#<ST>#g"; }
say() { echo "# $*"; }
# c 命令...: 打印 "$ 命令" 再打印原始输出(stdout+stderr);cx 另外打印退出码
_q() { local o="" a; for a in "$@"; do case "$a" in *[!A-Za-z0-9_./=:@%+,^-]*|"") o="$o '${a//\'/\'\\\'\'}'";; *) o="$o $a";; esac; done; echo "\$${o}"; }
c()  { _q "$@" | _filt; "$@" 2>&1 | _filt; return ${PIPESTATUS[0]}; }
cx() { _q "$@" | _filt; "$@" 2>&1 | _filt; local e=${PIPESTATUS[0]}; echo "[exit $e]"; return $e; }
# cs "命令字符串": 在子 shell 里用 bash -c 风格执行(用于管道/重定向),打印命令串
cs() { echo "\$ $1" | _filt; bash -c "$1" 2>&1 | _filt; }

# newrun <名字> <端口>: 新建运行目录 $ST/<名字>,起 svnserve,做出 A(r2)。结束时站在 $RUNDIR/wc。
newrun() {
  RUNDIR=$ST/$1; PORT=$2; export RUNDIR PORT
  svn_mk_server "$RUNDIR" "$PORT" || return 1
  svn_mk_A "$RUNDIR" >/dev/null || return 1
  cd "$RUNDIR/wc" || return 1
}
# 把已启动的 svnserve 换成 strace 下的 svnserve(原始输出写到 $1)
restart_server_strace() {
  local raw=$1 d=$RUNDIR
  svn_stop_server "$d"
  rm -f "$raw"
  setsid nohup strace -f -ttt -yy -s ${STRACE_S:-0} -e "$STRACE_E" -o "$raw" \
    svnserve -d -r "$d/repo" --listen-host 127.0.0.1 --listen-port "$PORT" --pid-file "$d/svnserve.pid" </dev/null >/dev/null 2>&1 &
  for _ in $(seq 1 50); do (exec 3<>/dev/tcp/127.0.0.1/$PORT) 2>/dev/null && break; sleep 0.1; done
  sleep 0.3
}
# 停服务器(含 strace 下的),等 strace 收尾
stop_server() { svn_stop_server "$RUNDIR"; sleep 0.5; }
# tstrace <原始文件> <svn 参数...>: 在 strace 下跑 svn(用 svn-lab 脚本)
tstrace() { local raw=$1; shift; rm -f "$raw"; strace -f -ttt -yy -s ${STRACE_S:-0} -e "$STRACE_E" -o "$raw" "$SVN_LAB_TOOLS/svn-lab" "$@"; }
now() { date +%s.%N; }

# wcdb <相对路径...>: 打印 wc.db 里这些路径的 NODES 行、ACTUAL_NODE 行,以及几张表的行数
wcdb() {
  local db=.svn/wc.db q list=""
  for p in "$@"; do list="$list,'$p'"; done; list=${list#,}
  echo "# wc.db NODES 行(local_relpath in $list)"
  sqlite3 -readonly -header -separator ' | ' -nullvalue - $db "select local_relpath,op_depth,presence,kind,revision,repos_path,substr(checksum,1,14)||'..' as checksum,translated_size as size,changed_revision as chg_rev from NODES where local_relpath in ($list) order by local_relpath,op_depth;" | _filt
  echo "# wc.db ACTUAL_NODE 行"
  sqlite3 -readonly -header -separator ' | ' -nullvalue - $db "select local_relpath,changelist,conflict_data is not null as conflict,properties is not null as props from ACTUAL_NODE order by local_relpath;" | _filt
  echo "# wc.db 行数: NODES=$(sqlite3 -readonly $db 'select count(*) from NODES') ACTUAL_NODE=$(sqlite3 -readonly $db 'select count(*) from ACTUAL_NODE') WORK_QUEUE=$(sqlite3 -readonly $db 'select count(*) from WORK_QUEUE') WC_LOCK=$(sqlite3 -readonly $db 'select count(*) from WC_LOCK') PRISTINE=$(sqlite3 -readonly $db 'select count(*) from PRISTINE')"
}
# pristine_list: .svn/pristine 下的文件(相对路径 字节)
pristine_list() {
  echo "# .svn/pristine 文件列表(相对路径 字节)"
  (cd "$1/.svn/pristine" 2>/dev/null && find . -type f -printf '%P %s\n' | sort) | sed 's/^/  /'
  echo "# (共 $(find "$1/.svn/pristine" -type f | wc -l) 个)"
}
# srvstate <repo>: 服务器端状态
srvstate() {
  local r=$1
  echo "# 服务器 db/current = $(cat $r/db/current | tr -d '\n') ; db/txn-current = $(cat $r/db/txn-current | tr -d '\n')"
  echo "# db/revs/0:";       (cd $r/db/revs/0 && stat -c '  %n %s' * | sort -V)
  echo "# db/revprops/0:";   (cd $r/db/revprops/0 && stat -c '  %n %s' * | sort -V)
  echo "# db/transactions: [$(ls -A $r/db/transactions | tr '\n' ' ')]"
  echo "# db/txn-protorevs: [$(ls -A $r/db/txn-protorevs | tr '\n' ' ')]"
  echo "# db/ 顶层文件: $(cd $r/db && stat -c '%n(%s)' current txn-current write-lock txn-current-lock rep-cache.db 2>&1 | tr '\n' ' ')"
}
# listing <dir>: find 列表(不含 .svn、.git)
