#!/bin/bash
# A2: 改动已跟踪文件,选择哪些进提交。用法: 06-cmp-store-A2.sh plain <名字> <端口> | strace <名字> <端口>
. "$(dirname "$(readlink -f "$0")")/06-cmp-store-lib.sh"
mode=$1; name=$2; port=$3
newrun "$name" "$port" || exit 1
svn_mk_B >/dev/null
R=$RUNDIR/repo; W=$RUNDIR/wc
st() { # 状态快照: 两个文件的 wc.db 行 + pristine + 服务器
  echo; echo "# ----- 快照: $1 -----"
  wcdb README.md src/main.c
  pristine_list "$W"
  echo "# 服务器 db/current = $(tr -d '\n' < $R/db/current)"
}
say "A2 起点: svn_mk_A + svn_mk_B 之后(r3), 站在 wc(trunk)里"
c svn status
st "起点(未改)"
say "各追加一行(echo >>)"
cs "echo 'second line appended to readme' >> README.md"
cs "echo '/* tail comment */' >> src/main.c"
if [ $mode = strace ]; then
  say "== svn status / svn diff 的客户端 strace(只看有没有套接字) =="
  for k in status diff; do
    t0=$(now); tstrace "$RAW/A2-$name-$k.raw" $k >/dev/null 2>&1; t1=$(now)
    echo; say "--- svn $k 的 strace 缩减(含端口 37xx 的套接字事件; 缩减方法见 CS-A1-strace.log 开头说明) ---"
    "$RED" --from $t0 --to $t1 C=$RAW/A2-$name-$k.raw | _filt | grep -v 'wc.db' 
    say "svn $k 的原始 strace 里 socket()/connect() 调用数: $(grep -c -E ' (socket|connect)\(' $RAW/A2-$name-$k.raw) ; 其中 AF_INET 的: $(grep -c 'AF_INET' $RAW/A2-$name-$k.raw)"
    say "原始行数 $(wc -l < $RAW/A2-$name-$k.raw); 已从上面列表去掉 wc.db 的读行(太多,另有: wc.db 的 O_WRONLY/O_RDWR 打开: $(grep -c -E 'openat.*wc.db.*O_(RDWR|WRONLY)' $RAW/A2-$name-$k.raw) 次, 写 wc.db 的 write/pwrite64 调用: $(grep -c -E '^[0-9]+ +[0-9.]+ +pwrite64\(.*wc.db' $RAW/A2-$name-$k.raw) 次)"
  done
  stop_server; exit 0
fi
c svn status
cx svn diff
st "改了两个文件,还没提交"
say "== 只提交 README.md =="
cx svn commit -m 'only readme' README.md
c svn status
c svn log -v -r HEAD
st "只提交了 README.md 之后"
say "服务器 db/current = $(tr -d '\n' < $R/db/current); 这次提交的修订文件:"
c svnlook changed -r 4 $R
say "== 再提交另一个 =="
cx svn commit -m 'then main'
c svn status
c svn log -v -r HEAD
st "两个都提交之后"
say "== 已跟踪的文件在 修改 和 提交 之间有没有别的状态? 对已跟踪且已修改的文件执行 svn add =="
cs "echo 'third line' >> README.md"
c svn status
cx svn add README.md
c svn status
cx svn add --force README.md
c svn status
cx svn rm --keep-local README.md
c svn status
cx svn revert README.md
c svn status
st "svn add / rm --keep-local / revert 之后(README.md 已 revert)"
say "== changelist: 只做机制 =="
cs "echo 'fourth line' >> README.md"
cs "echo '/* second tail */' >> src/main.c"
c svn status
cx svn changelist grp1 README.md
c svn status
st "README.md 放进 changelist grp1 之后(两个文件都已改)"
cx svn commit --changelist grp1 -m 'commit changelist grp1'
c svn status
c svn log -v -r HEAD
st "svn commit --changelist grp1 之后(src/main.c 仍是 M)"
stop_server
