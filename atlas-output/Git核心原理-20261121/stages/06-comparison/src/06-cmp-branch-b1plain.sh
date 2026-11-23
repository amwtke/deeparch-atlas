#!/bin/bash
# B1 小仓库: svn copy ^/trunk ^/branches/feature (URL 到 URL)。用法(虚拟机): bash 06-cmp-branch-b1plain.sh <名字如 run1> <端口>
. /home/lima.guest/lab/cmp/branch/tools/06-cmp-branch-lib.sh
RUN=$BR/runs/b1plain-$1; PORT=$2
rm -rf "$RUN"; mkdir -p "$RUN"
main() {
echo "# B1 创建分支(普通运行, 无 strace)。每次 svn 调用都带 SVN_OPTS(--config-dir <空配置> --non-interactive --no-auth-cache --username lab --password labpw), 下面不再显示"
svn_mk_server "$RUN/s" $PORT && svn_mk_A "$RUN/s" && svn_mk_B || echo "# FAIL setup"
cd "$RUN/s/wc"; R=$RUN/s/repo
echo "# 起点: r1 layout, r2 A, r3 B; 工作副本在 trunk"
runs info --show-item revision
runs log -q -r HEAD ^/
echo "# --- 复制前的仓库 ---"
runsh "cat $R/db/current"
runsh "ls -l $R/db/revs/0 $R/db/revprops/0"
echo "# 仓库普通文件总字节数(find -type f, 不含目录项): $(repo_bytes $R)   du -sb: $(du -sb $R | cut -f1)"
repo_files $R > $RUN/repo.before; tree_snap . > $RUN/wc.before
sleep 1.1; touch $RUN/marker; sleep 1.1
echo; echo "# --- 命令 ---"
runs copy ^/trunk ^/branches/feature -m 'branch feature'
echo; echo "# --- 复制之后 ---"
runs log -v -r HEAD ^/
runs info --show-item revision
echo "# (上一行: 工作副本根目录的版本号)"
runs info --show-item last-changed-revision
runsh "cat $R/db/current"
runsh "ls -l $R/db/revs/0 $R/db/revprops/0"
echo "# 新版本文件 db/revs/0/4 的字节数: $(stat -c %s $R/db/revs/0/4)"
runsh "cat -v $R/db/revs/0/4"
runsh "cat -v $R/db/revprops/0/4"
echo "# 仓库普通文件总字节数: $(repo_bytes $R)   du -sb: $(du -sb $R | cut -f1)"
repo_files $R > $RUN/repo.after
echo "# 仓库里文件的前后差异(find -type f -printf '%p %s' 的 diff, < 之前 > 之后):"
diff $RUN/repo.before $RUN/repo.after
echo "# 仓库里比 marker 新的文件(find -newer):"
(cd $R; find . -type f -newer $RUN/marker | sort)
echo "# 工作副本里比 marker 新的文件或目录(find -newer, 期望无输出):"
(cd "$RUN/s/wc"; find . -newer $RUN/marker | sort)
echo "# 工作副本前后快照 diff(路径 类型 字节 纳秒级 mtime; 期望无输出):"
tree_snap . > $RUN/wc.after; diff $RUN/wc.before $RUN/wc.after && echo "(无差异)"
runs status
echo "# 分支内容(服务器上的树): "
runs ls -R ^/branches/feature
svn_stop_server "$RUN/s"
}
main 2>&1 | scrub
