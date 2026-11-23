#!/bin/bash
# ex3 (b): 用 strace -f -ttt 记录 R1 (merge) 或 R2 (rebase) 的系统调用,再筛成仓库相关的行
# 用法: bash -s -- merge|rebase < 本脚本
. /home/lima.guest/lab/deep/ex3/lib.sh
W=${1:-merge}
RAW=/tmp/ex3_strace_$W.raw
if [ $W = merge ]; then
  fresh sm diverged; CMD="git merge topic -m 'merge topic'"; export GIT_AUTHOR_DATE=$T_MERGE GIT_COMMITTER_DATE=$T_MERGE
else
  fresh sr diverged; GIT_COMMITTER_DATE=2026-11-22T10:08:30+08:00 git switch -q topic
  CMD="git rebase main"; export GIT_COMMITTER_DATE=$T_REBASE
fi
echo "# 命令: $CMD   (git 是调试版 2.53.0; strace -f -ttt)"
echo "# 只跟踪这些调用: openat rename unlink mkdir rmdir execve clone/vfork link fsync; 用 -y 不需要,路径取 openat 参数"
eval "strace -f -ttt -s 200 -e trace=openat,rename,renameat,renameat2,unlink,unlinkat,mkdir,mkdirat,rmdir,execve,clone,clone3,vfork,link,linkat,fsync,fdatasync,symlinkat,fchmodat,chmod -o $RAW $CMD" 2>&1
echo "# exit=$?"
echo "# 原始行数: $(wc -l < $RAW)"
# 去噪: 动态库、locale、/proc /sys /etc 配置探测、失败的 ENOENT 配置查找保留 .git 相关的
echo "# 去噪规则: 丢掉 /lib /usr/lib /etc/ld /proc /sys /dev/null /usr/share/locale 以及 gconv; 其余原样保留; 时间戳换算成距第一条的毫秒数"
T0=$(head -1 $RAW | awk '{print $2}')
grep -v -E '/lib/|/usr/lib|/etc/ld\.so|/proc/|/sys/|/dev/null|locale|gconv|/etc/(nsswitch|passwd|gai)|resolv|\+\+\+ exited|--- SIG' $RAW \
 | awk -v t0=$T0 '{ $2=sprintf("+%.1fms", ($2-t0)*1000); print }' > /tmp/ex3_strace_$W.flt
echo "# 去噪后行数: $(wc -l < /tmp/ex3_strace_$W.flt)"
echo "# 第二轮去噪 (只为篇幅): 再丢掉这些行: .git/config 的读取、gitattributes/.gitignore/info/exclude/attributes 的探测、grafts/shallow/commit-graph/alternates/multi-pack-index 的 ENOENT 探测、/etc/localtime"
grep -c -E 'openat\(AT_FDCWD, "\.git/config"' /tmp/ex3_strace_$W.flt | sed 's/^/# 其中读 .git\/config 的次数: /'
grep -v -E 'ENOENT.*(attributes|grafts|shallow|commit-graph|alternates|multi-pack-index|gitignore)|openat\(AT_FDCWD, "\.git/config"|gitattributes|info/exclude|/etc/localtime' /tmp/ex3_strace_$W.flt > /tmp/ex3_strace_$W.flt2
echo "# 第二轮之后行数: $(wc -l < /tmp/ex3_strace_$W.flt2)"
echo
echo "######## 全部去噪后的行 (pid 时间 调用)"
cat /tmp/ex3_strace_$W.flt2 | sed -e "s|$E/s[mr]/||g" -e 's|AT_FDCWD, ||' | cut -c1-230
