#!/bin/bash
# 冒烟测试。用法(虚拟机里): bash 06-cmp-setup.sh <全新的运行目录>  ; 输出里目录前缀替换为 <RUN>
RUN=$(realpath -m "$1"); rm -rf "$RUN"; mkdir -p "$RUN"
main() {
. /home/lima.guest/lab/cmp/tools/svnbase.sh
run() { echo "\$ $*"; "$@" 2>&1; }
gitq() { ( . /home/lima.guest/lab/deep/tools/env.sh; git "$@" ); }
echo "# 版本"; run svn --version --quiet; run svnadmin --version --quiet; run svnserve --version --quiet; sqlite3 --version | cut -d' ' -f1 | sed 's/^/$ sqlite3 --version\n/'
echo "# 默认仓库: 新建后的后端和格式"
svnadmin create "$RUN/probe"
run cat "$RUN/probe/db/format"; run cat "$RUN/probe/format"; run cat "$RUN/probe/db/fs-type"
run svnadmin info "$RUN/probe"
rm -rf "$RUN/probe"

echo; echo "# ===== 场景 1: svn://127.0.0.1:3691/  r1 layout, r2 A, r3 B, r4 branch feature, r5 C ====="
svn_mk_server "$RUN/s1" 3691 && svn_mk_A "$RUN/s1" && svn_mk_B && svn_mk_C_on_feature || echo "# FAIL scenario 1"
echo "# svnserve 进程(pid 文件内容对应的命令行):"; ps -o args= -p "$(cat "$RUN/s1/svnserve.pid")"   # pid 每次不同,不打印
run svn log -v "$(svn_url)"
cd "$RUN/s1/wc"; run svn info
for p in trunk branches/feature; do run svn ls -R "$(svn_url $p)@HEAD"; done
run svn ls -R "$(svn_url trunk)@3"

echo; echo "# ===== 场景 2: svn://127.0.0.1:3692/  r1..r3 同上, r4 branch topic, r5 T1, r6 T2, r7 M1, r8 M2 ====="
svn_mk_server "$RUN/s2" 3692 && svn_mk_A "$RUN/s2" && svn_mk_B && svn_mk_diverged || echo "# FAIL scenario 2"
run svn log -v "$(svn_url)"
cd "$RUN/s2/wc"; run svn info
for p in trunk branches/topic; do run svn ls -R "$(svn_url $p)@HEAD"; done

echo; echo "# ===== 内容核对: svn export 出来的字节做 git hash-object, 与 Git 侧 ls-tree 的 blob 名比较 ====="
# Git 侧: base.sh 在 $RUN/git1 建 A B C(main=B, feature=C),在 $RUN/git2 建 A B mk_diverged(main=M2, topic=T2)
( . /home/lima.guest/lab/deep/tools/base.sh; mk_A "$RUN/git1" && mk_B && mk_C_on_feature; mk_A "$RUN/git2" && mk_B && mk_diverged ) >/dev/null 2>&1
svnlist() { # <URL@peg> -> "hash path"
  local x="$RUN/x"; rm -rf "$x"; svn export -q "$1" "$x" >/dev/null 2>&1
  ( cd "$x" && find . -type f | sort | sed 's|^\./||' | while read -r f; do echo "$(gitq hash-object "$f") $f"; done )
}
gitlist() { gitq -C "$1" ls-tree -r "$2" | sed 's/^[0-9]* blob \([0-9a-f]*\)\t\(.*\)$/\1 \2/' | sort -k2; }
cmpcase() { # <名字> <svnURL@peg> <gitdir> <gitref>
  echo "\$ [$1] svn export $2   vs   git ls-tree -r $4 (in $(basename "$3"))"
  gitlist "$3" "$4" > "$RUN/g.txt"; svnlist "$2" > "$RUN/s.txt"
  echo "# 左: Git blob 名 路径   右: svn export 字节的 git hash-object 路径"
  diff -y -W 200 "$RUN/g.txt" "$RUN/s.txt"
  if cmp -s "$RUN/g.txt" "$RUN/s.txt"; then echo "RESULT [$1]: equal ($(wc -l < "$RUN/g.txt") files)"; else echo "RESULT [$1]: NOT equal"; fi
}
cmpcase "trunk@r3 (B)" "$(SVN_LAB_DIR=$RUN/s1 svn_url trunk)@3" "$RUN/git1" main
cmpcase "feature@HEAD (C)" "$(SVN_LAB_DIR=$RUN/s1 svn_url branches/feature)@HEAD" "$RUN/git1" feature
cmpcase "trunk@HEAD (M2)" "$(SVN_LAB_DIR=$RUN/s2 svn_url trunk)@HEAD" "$RUN/git2" main
cmpcase "topic@HEAD (T2)" "$(SVN_LAB_DIR=$RUN/s2 svn_url branches/topic)@HEAD" "$RUN/git2" topic

echo; echo "# ===== 冲突场景 (在场景 2 的仓库上继续): r9 T3 on topic, r10 M3 on trunk ====="
SVN_LAB_DIR=$RUN/s2; cd "$RUN/s2/wc"; svn_mk_conflict
run svn log -v -r 9:10 "$(svn_url)"
run svn info --show-item url
run svn status

echo; echo "# ===== SVN_MODE=file: file:// 访问, 无 svnserve ====="
SVN_MODE=file svn_mk_server "$RUN/s3" && SVN_MODE=file svn_mk_A "$RUN/s3" && ( SVN_MODE=file; cd "$RUN/s3/wc" && svn_mk_B )
run ls "$RUN/s3"
SVN_LAB_DIR=$RUN/s3; run svn log "file://$RUN/s3/repo"

echo; echo "# ===== mk_big_git / mk_big_svn (n=120, 3 个目录) ====="
mk_big_git "$RUN/bg" 120; echo "# 工作文件数(不含 .git): $(find "$RUN/bg" -path '*/.git' -prune -o -type f -print | wc -l)"
gitq -C "$RUN/bg" log --format='%H %s';
SVN_PORT=3693 mk_big_svn "$RUN/bs" 120; run svn log "$(svn_url)"; run svn ls "$(svn_url trunk)"; echo "# svn ls -R trunk 行数(文件+目录): $(svn ls -R "$(svn_url trunk)" | wc -l)"
echo "# 两边首尾文件内容:"; cat "$RUN/bg/d000/f00000.txt" "$RUN/bs/wc/d002/f00119.txt"

for s in s1 s2 bs; do svn_stop_server "$RUN/$s"; done
echo "# servers stopped"
}
main 2>&1 | sed "s|$RUN|<RUN>|g"
