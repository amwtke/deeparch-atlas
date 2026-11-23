#!/bin/bash
# B5 分支是一个目录(svn)。场景 1: r1 layout, r2 A, r3 B, r4 branch feature, r5 C。用法: bash 06-cmp-branch-b5svn.sh <名字> <端口>
. /home/lima.guest/lab/cmp/branch/tools/06-cmp-branch-lib.sh
RUN=$BR/runs/b5svn-$1; PORT=$2
rm -rf "$RUN"; mkdir -p "$RUN"
main() {
echo "# B5 svn: 检出仓库根, 看 trunk 和 branches 并排; 打 tag 后往 tag 里提交"
svn_mk_server "$RUN/s" $PORT && svn_mk_A "$RUN/s" && svn_mk_B && svn_mk_C_on_feature || echo "# FAIL setup"
echo "# ===== 检出仓库根(整个仓库, HEAD=r5) ====="
runs checkout "$(svn_url)" "$RUN/root"
cd "$RUN/root"
echo "\$ find . -maxdepth 3 -path ./.svn -prune -o -print | sort"; find . -maxdepth 3 -path ./.svn -prune -o -print | sort
echo "# 工作文件(不含 .svn)普通文件个数与字节数: $(find . -path ./.svn -prune -o -type f -print | wc -l) 个, $(find . -path ./.svn -prune -o -type f -printf '%s\n' | awk '{s+=$1} END{print s+0}') 字节"
echo "# .svn 目录个数: $(find . -name .svn -type d | wc -l); .svn 总字节: $(du -sb .svn | cut -f1); wc.db 字节: $(stat -c %s .svn/wc.db); pristine 文件数 $(find .svn/pristine -type f | wc -l), 字节 $(find .svn/pristine -type f -printf '%s\n' | awk '{s+=$1} END{print s+0}')"
echo "# 同一文件在 trunk 和 feature 里各一份(它们是独立的工作文件): README.md 相同内容?"
echo "\$ cmp trunk/README.md branches/feature/README.md"; cmp trunk/README.md branches/feature/README.md && echo "(相同)"
echo "\$ stat -c '%i %s %n' trunk/README.md branches/feature/README.md (inode 不同, 说明是两个文件)"; stat -c '%i %s %n' trunk/README.md branches/feature/README.md
runs ls -R ^/
runs info --show-item relative-url trunk
runs info --show-item relative-url branches/feature
runs log -v -l 3 ^/branches/feature
runs log -v -l 3 ^/trunk
echo; echo "# ===== 打 tag ====="
runs copy ^/trunk ^/tags/v1 -m tag
runs log -v -r HEAD ^/
echo "# --- 全新检出 tag 本身, 改 README.md, 提交 ---"
runs checkout "$(svn_url tags/v1)" "$RUN/tagwc"
cd "$RUN/tagwc"
echo "\$ echo 'edit inside the tag' >> README.md"; echo 'edit inside the tag' >> README.md
runs status
runs commit -m 'commit into tag'
runs update
runs log -v -l 3 ^/tags/v1
echo "# tag 和 trunk 现在的 README.md(svn cat):"
echo "\$ svn cat ^/tags/v1/README.md"; svn cat ^/tags/v1/README.md
echo "\$ svn cat ^/trunk/README.md"; svn cat ^/trunk/README.md
runs ls -R ^/tags
echo "# 仓库根 HEAD 现在: r$(cat $RUN/s/repo/db/current)"
echo "# 服务器上有没有 hooks 脚本在拦截(hooks 目录里除 .tmpl 外的文件):"
ls $RUN/s/repo/hooks | grep -v '\.tmpl$' ; echo "# (无输出表示没有)"
svn_stop_server "$RUN/s"
}
main 2>&1 | scrub
