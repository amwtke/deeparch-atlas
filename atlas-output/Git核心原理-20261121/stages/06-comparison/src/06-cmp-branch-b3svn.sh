#!/bin/bash
# B3 带本地改动的 svn switch。用法: bash 06-cmp-branch-b3svn.sh <abc|defg> <名字> <端口>
#   场景: r1 layout, r2 A, r3 B, r4 branch feature, r5 C(feature 上: main.c 改 printf 行, 加 src/net/socket.c, 删 docs/guide.md)
#   每个用例都从 svn checkout 全新的 trunk@HEAD(内容是 B)开始, 先做本地改动, 再 svn switch ^/branches/feature
. /home/lima.guest/lab/cmp/branch/tools/06-cmp-branch-lib.sh
CASES=$1; RUN=$BR/runs/b3svn-$CASES-$2; PORT=$3
rm -rf "$RUN"; mkdir -p "$RUN"
doit() { echo "\$ $1"; eval "$1" 2>&1; echo "# exit code: $?"; }
state() {   # 当前状态: status / 版本路径 / 工作文件
  runs status
  runs info --show-item relative-url
  echo "\$ find . -path ./.svn -prune -o -type f -print | sort   (一行)"; find . -path ./.svn -prune -o -type f -print | sort | tr '\n' ' '; echo
}
# case_start <id> <说明>: 全新检出 trunk 到 case-<id> 并站进去
case_start() {
  echo; echo "# ================= ($1) $2 ================="
  rm -rf "$RUN/c-$1"; svn checkout -q "$(svn_url trunk)" "$RUN/c-$1"; cd "$RUN/c-$1"
  echo "# 全新检出 trunk@HEAD(r5, 内容 B)到 c-$1; svn status 为空: $(svn status | wc -l) 行"
}
do_switch() { runs switch ^/branches/feature; }
# remedy <说明> <工作副本副本名> <命令...>: 在 cp -a 出来的副本里试一个收尾办法
remedy() {
  local why=$1 name=$2; shift 2
  echo; echo "# ---- 收尾办法: $why (在 c 的副本 $name 里试, 副本是切换命令刚结束时 cp -a 出来的) ----"
  rm -rf "$RUN/$name"; cp -a "$PWD" "$RUN/$name"; ( cd "$RUN/$name"; "$@"; runs status )
}
main() {
echo "# B3 svn switch 带本地改动, 用例 $CASES。每次 svn 调用带 SVN_OPTS(含 --non-interactive, 所以冲突不会交互提问)"
svn_mk_server "$RUN/s" $PORT && svn_mk_A "$RUN/s" && svn_mk_B && svn_mk_C_on_feature || echo "# FAIL setup"
runs log -q -r 3:5 ^/
for c in $(echo $CASES | fold -w1); do
case $c in
a) case_start a "README.md 本地改动(末尾追加 local note); README.md 在两个分支上相同"
   doit "echo 'local note' >> README.md"; runs status; do_switch; state; runs diff ;;
b) case_start b "src/main.c 本地改动在文件末尾(追加 /* local edit */), 分支改的是中间的 printf 行"
   doit "echo '/* local edit */' >> src/main.c"; runs status; do_switch; state; runs diff ;;
c) case_start c "(a) 和 (b) 同时"
   doit "echo 'local note' >> README.md"; doit "echo '/* local edit */' >> src/main.c"; runs status; do_switch; state; runs diff ;;
d) case_start d "src/main.c 本地改了分支也改的同一行(printf 行变成 local=%d)"
   doit 'printf "#include <stdio.h>\n#include \"util.h\"\n\nint main(void)\n{\n    printf(\"local=%%d\\\\n\", add(1, 2));\n    return 0;\n}\n" > src/main.c'
   runs status; runs diff; do_switch; state; runs diff
   echo "\$ ls -l src"; ls -l src
   for f in src/main.c.mine; do echo "\$ cat $f"; cat $f; done
   echo "\$ cat src/main.c  (带冲突标记的合并结果)"; cat src/main.c
   remedy "svn resolve --accept working src/main.c" d1 runs resolve --accept working src/main.c
   remedy "svn resolve --accept mine-full src/main.c" d2 runs resolve --accept mine-full src/main.c
   remedy "svn resolve --accept theirs-full src/main.c" d3 runs resolve --accept theirs-full src/main.c
   remedy "svn revert src/main.c" d4 runs revert src/main.c
   remedy "svn revert -R ." d5 runs revert -R . ;;
e) case_start e "docs/guide.md 本地改动(追加一行), 分支删掉了这个文件"
   doit "echo 'local guide note' >> docs/guide.md"; runs status; do_switch; state; runs diff
   echo "\$ cat docs/guide.md"; cat docs/guide.md
   remedy "svn resolve --accept working docs/guide.md" e1 runs resolve --accept working docs/guide.md
   remedy "svn resolve --accept mine-conflict docs/guide.md" e2 runs resolve --accept mine-conflict docs/guide.md
   remedy "svn resolve --accept theirs-conflict docs/guide.md" e3 runs resolve --accept theirs-conflict docs/guide.md
   remedy "svn revert docs/guide.md" e4 runs revert docs/guide.md
   remedy "svn revert -R ." e5 runs revert -R . ;;
f) case_start f "本地有一个没有纳入版本控制的 src/net/socket.c(内容和分支的不同), 分支要新增这个路径"
   doit "mkdir -p src/net && printf 'int local_socket(void)\n{\n    return 1;\n}\n' > src/net/socket.c"
   runs status; do_switch; state; runs diff
   echo "\$ cat src/net/socket.c"; cat src/net/socket.c
   remedy "svn resolve --accept working src/net/socket.c (冲突记在 src/net 上, 不是这个文件)" f1 runs resolve --accept working src/net/socket.c
   remedy "svn resolve --accept working src/net" f2 runs resolve --accept working src/net
   remedy "svn resolve --accept mine-conflict src/net" f3 runs resolve --accept mine-conflict src/net
   remedy "svn resolve --accept theirs-conflict src/net" f4 runs resolve --accept theirs-conflict src/net
   remedy "svn revert src/net" f6 runs revert src/net
   remedy "svn revert -R ." f5 runs revert -R . ;;
g) case_start g "新文件 notes.txt 已 svn add, 未提交"
   doit "echo notes > notes.txt"; runs add notes.txt; runs status; do_switch; state; runs diff ;;
esac
done
svn_stop_server "$RUN/s"
}
main 2>&1 | scrub
