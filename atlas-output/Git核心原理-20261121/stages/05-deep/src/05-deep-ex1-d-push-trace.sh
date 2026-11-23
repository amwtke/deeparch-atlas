#!/bin/bash
# 例一 d: 用 GIT_TRACE / GIT_TRACE_PACKET / GIT_TRACE2_PERF 记录整个 push 对话, 并抓 execve 的环境(看隔离目录)
E=/home/lima.guest/lab/deep/ex1; . $E/lib.sh
T=2026-11-22T10:01:00+08:00
export GIT_AUTHOR_DATE=$T GIT_COMMITTER_DATE=$T
mkdir -p $E/raw
fresh trace-push S2
R=$E/runs/trace-push
rm -f $E/raw/push.perf $E/raw/push.packfile
echo "# 目录: <RUN>=$R"
echo "# 命令: GIT_TRACE=1 GIT_TRACE_PACKET=1 GIT_TRACE2_PERF=<file> GIT_TRACE_PACKFILE=<file> git push origin main"
echo "# GIT_TRACE / GIT_TRACE_PACKET 写 stderr, 本地 git 与它启动的 receive-pack 等子进程共用同一个 stderr, 所以两边的行混在一起(按 pid / 行里的名字区分: push> push< 是本地, receive-pack> receive-pack< 是远端)"
echo "# 二进制 pack 数据: 这条路径上 pack 不走 pkt-line, 下面 PACK 行之后不会有数据行; 见 trace2 与 GIT_TRACE_PACKFILE 小节"
echo
echo '$ git push origin main   (stderr 全部如下, 仅把每行里的随机时间戳保留, <RUN> 替换路径)'
GIT_TRACE=1 GIT_TRACE_PACKET=1 GIT_TRACE2_PERF=$E/raw/push.perf GIT_TRACE_PACKFILE=$E/raw/push.packfile git push origin main 2>&1 | sed "s|$R|<RUN>|g" | cut -c1-300
echo
echo "# GIT_TRACE_PACKFILE 文件: $(ls -l $E/raw/push.packfile 2>&1 | awk '{print $5, $9}')"
echo
echo "# ===== trace2 perf: 进程树相关事件 (去掉 def_param/def_repo/version/start/的噪声; <RUN> 替换路径) ====="
grep -vE '\| (def_param|def_repo|version|start|cmd_ancestry|cmd_alias|too_many_files|data_json|exec_result|thread_)' $E/raw/push.perf | sed "s|$R|<RUN>|g; s|/home/lima.guest/lab/deep/inst/libexec/git-core/||g" | cut -c1-260 | head -150
echo
echo "# ===== 每个进程的 cmd_name 与 argv (trace2 perf) ====="
grep -E '\| (cmd_name|start|child_start|child_exit) ' $E/raw/push.perf | sed "s|$R|<RUN>|g; s|/home/lima.guest/lab/deep/inst/libexec/git-core/||g" | cut -c1-260
