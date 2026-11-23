# branch 助手共用函数。用法(虚拟机里): . /home/lima.guest/lab/cmp/branch/tools/06-cmp-branch-lib.sh
# 工作目录: /home/lima.guest/lab/cmp/branch/ ; svnserve 端口只用 3711-3719
BR=/home/lima.guest/lab/cmp/branch
TOOLS=$BR/tools
mkdir -p "$BR/runs" "$BR/raw"
. /home/lima.guest/lab/cmp/tools/svnbase.sh      # svn 函数、svn_mk_* 、mk_big_svn、mk_big_git
GITBIN=/home/lima.guest/lab/deep/inst/bin/git
GENV=/home/lima.guest/lab/deep/tools/env.sh
GBASE=/home/lima.guest/lab/deep/tools/base.sh
REDUCE="python3 $TOOLS/06-cmp-branch-reduce.py"
STR_EVENTS=openat,open,read,pread64,readv,write,pwrite64,writev,sendto,recvfrom,sendmsg,recvmsg,send,recv,connect,rename,renameat,renameat2,unlink,unlinkat,rmdir,mkdir,mkdirat,link,linkat,symlink,symlinkat,fsync,fdatasync,ftruncate,chdir,execve,sendfile,copy_file_range

# 每次 svn 调用都带 --config-dir <空配置> --non-interactive --no-auth-cache --username lab --password labpw (svnenv.sh 里的 SVN_OPTS); 日志里只显示 svn 子命令
show() { local o="" a; for a in "$@"; do case "$a" in *[[:space:]\"\'\(\)\;\|\&\<\>\$\`]*|"") o="$o '${a//\'/\'\\\'\'}'";; *) o="$o $a";; esac; done; echo "${o# }"; }
runs() { echo "\$ svn $(show "$@")"; svn "$@" 2>&1; echo "# exit code: $?"; }
# git 用 env.sh 的环境(在子 shell 里)
rung() { echo "\$ git $(show "$@")"; ( . $GENV; git "$@" ) 2>&1; echo "# exit code: $?"; }
# run: 任意命令
run() { echo "\$ $(show "$@")"; "$@" 2>&1; echo "# exit code: $?"; }
# runsh '<shell 字符串>'
runsh() { echo "\$ $1"; bash -c "$1" 2>&1; echo "# exit code: $?"; }
q() { "$@" >/dev/null 2>&1; }
# git 场景: git_scene <目录> <函数...>  例: git_scene $RUN/g mk_A mk_B mk_C_on_feature
git_scene() { local d=$1; shift; ( . $GBASE; mk_A "$d"; for f in "$@"; do $f; done ) >/dev/null 2>&1; }

now() { date +%s.%N; }
ms() { awk -v a="$1" -v b="$2" 'BEGIN{printf "%.1f", (b-a)*1000}'; }

# 仓库里文件的总字节数(只算普通文件)
repo_bytes() { find "$1" -type f -printf '%s\n' | awk '{s+=$1} END{print s+0}'; }
repo_files() { ( cd "$1"; find . -type f -printf '%p %s\n' | sort ); }
tree_snap() { ( cd "$1"; find . -printf '%p %y %s %T+\n' | sort ); }

# 服务器放到 strace 下: srv_trace_start <dir> <raw>
srv_trace_start() {
  local d=$1 raw=$2 port; port=$(cat "$d/port")
  svn_stop_server "$d"
  strace -f -yy -ttt -s 256 -o "$raw" -e trace=$STR_EVENTS \
    svnserve -d --foreground -r "$d/repo" --listen-host 127.0.0.1 --listen-port "$port" --pid-file "$d/svnserve.pid" &
  SRV_STRACE_PID=$!
  for _ in $(seq 1 80); do (exec 3<>/dev/tcp/127.0.0.1/$port) 2>/dev/null && break; sleep 0.1; done
  sleep 0.3
}
# srv_trace_stop <dir>: 停掉被跟踪的 svnserve, 等 strace 写完, 再起一个不跟踪的
srv_trace_stop() {
  local d=$1 port; port=$(cat "$d/port")
  sleep 0.5
  svn_stop_server "$d"
  wait "$SRV_STRACE_PID" 2>/dev/null
  svnserve -d -r "$d/repo" --listen-host 127.0.0.1 --listen-port "$port" --pid-file "$d/svnserve.pid"
  for _ in $(seq 1 80); do (exec 3<>/dev/tcp/127.0.0.1/$port) 2>/dev/null && break; sleep 0.1; done
}
# 客户端 strace: ctrace <raw> <命令...>
ctrace() { local raw=$1; shift; strace -f -yy -ttt -s 256 -o "$raw" -e trace=$STR_EVENTS "$@"; }
# 在 strace 下跑一条 svn 子命令: svnt <raw> <svn 参数...>
svnt() { local raw=$1; shift; echo "\$ strace -f ... svn $(show "$@")"; ctrace "$raw" /usr/bin/svn $SVN_OPTS "$@" 2>&1; echo "# exit code: $?"; }
# 缩减: reduce_client <raw> <cwd> <wc> <repo> [额外参数]
reduce_client() { local raw=$1 cwd=$2 wc=$3 repo=$4; shift 4; $REDUCE "$raw" --cwd "$cwd" --map "$wc=<WC>" --map "$repo=<REPO>" "$@"; }
# 把 <RUN> 前缀换掉: main ... | scrub
scrub() { sed -e "s#$RUN#<RUN>#g" -e "s#$BR#<BR>#g"; }
# git 在 strace 下: gtrace <raw> <git 参数...> (在 env.sh 环境里, 用 lab 身份)
gtrace() { local raw=$1; shift; ( . $GENV; strace -f -yy -ttt -s 256 -o "$raw" -e trace=$STR_EVENTS $GITBIN "$@" ); }
# git 的 strace -c: gcount <outfile> <git 参数...>
gcount() { local o=$1; shift; ( . $GENV; strace -c -f -o "$o" $GITBIN "$@" ); }

# b2_build: (需要 RUN PORT) 造场景 1: r1 layout, r2 A, r3 B, r4 branch feature, r5 C(在 feature 上)。
#   然后在 $RUN/s/wc2 里全新检出 trunk(HEAD=r5, 内容是 B), 站在 wc2 里。
b2_build() {
  svn_mk_server "$RUN/s" $PORT && svn_mk_A "$RUN/s" && svn_mk_B && svn_mk_C_on_feature || echo "# FAIL setup"
  svn checkout -q "$(svn_url trunk)" "$RUN/s/wc2" || echo "# FAIL checkout"
  cd "$RUN/s/wc2"
}
# wc_nodes: 打印 NODES 表(当前目录是工作副本根)
wc_nodes() { sqlite3 .svn/wc.db "select local_relpath, op_depth, repos_path, revision, kind, presence, ifnull(checksum,'') from nodes order by local_relpath" ; }
# wc_files: 工作文件(不含 .svn)的 路径 类型 字节 inode 修改时间
wc_files() { find . -path ./.svn -prune -o -printf '%p %y %s ino=%i %T+\n' | sort; }
wc_pristine() { find .svn/pristine -type f -printf '%p %s\n' | sort; }
