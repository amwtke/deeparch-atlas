#!/bin/bash
# 磁盘布局记录(建完 A、B 之后)。用法(虚拟机里): bash 06-cmp-layout.sh <全新的运行目录> ; 输出里目录前缀替换为 <RUN>
RUN=$(realpath -m "$1"); rm -rf "$RUN"; mkdir -p "$RUN"
main() {
. /home/lima.guest/lab/cmp/tools/svnbase.sh
run() { echo "\$ $*"; "$@" 2>&1; }
gitq() { ( . /home/lima.guest/lab/deep/tools/env.sh; git "$@" ); }
svn_mk_server "$RUN/s" 3694 && svn_mk_A "$RUN/s" && svn_mk_B || echo "# FAIL build"
svn_stop_server "$RUN/s"   # 之后只看磁盘,不再需要服务器
REPO=$RUN/s/repo; WC=$RUN/s/wc
echo "# ===== 一、服务器端仓库 (r1 layout, r2 A, r3 B) ====="
echo "\$ cd <RUN>/s/repo && find . -printf '%y %s %p\\n' | sort -k3   # y=类型 f/d, s=字节数"
( cd "$REPO" && find . -printf '%y %s %p\n' | sort -k3 )
for f in db/current db/format format db/uuid db/fs-type; do run cat "$REPO/$f"; done
echo "# --- db/revs 与 db/revprops 的文件(字节数) ---"
echo "\$ find db/revs db/revprops -type f -printf '%s %p\\n' | sort -k2"
( cd "$REPO" && find db/revs db/revprops -type f -printf '%s %p\n' | sort -k2 )
echo "# --- db/revprops/0/1 .. 3 的内容(每个文件 cat -v 全部) ---"
for r in 1 2 3; do echo "\$ cat -v db/revprops/0/$r"; cat -v "$REPO/db/revprops/0/$r"; done
echo "# --- db/revs/0/3 的内容(cat -v, 前 40 行) ---"
echo "\$ cat -v db/revs/0/3 | head -40"; cat -v "$REPO/db/revs/0/3" | head -40
echo "\$ du -sb repo"; du -sb "$REPO"

echo; echo "# ===== 二、工作副本 .svn ====="
echo "\$ cd <RUN>/s/wc && find .svn -printf '%y %s %p\\n' | sort -k3"
( cd "$WC" && find .svn -printf '%y %s %p\n' | sort -k3 )
echo "# 工作副本里有几个 .svn 目录: $(find "$WC" -name .svn -type d | wc -l)"
echo "\$ find . -path ./.svn -prune -o -printf '%y %s %p\\n' | sort -k3   # 工作文件"
( cd "$WC" && find . -path ./.svn -prune -o -printf '%y %s %p\n' | sort -k3 )
DB=$WC/.svn/wc.db
run file "$DB"
echo "\$ sqlite3 .svn/wc.db .tables"; sqlite3 -readonly "$DB" .tables
echo "# 各表行数"
for t in $(sqlite3 -readonly "$DB" "select name from sqlite_master where type='table' order by name"); do
  echo "\$ sqlite3 .svn/wc.db 'select count(*) from $t'  -> $(sqlite3 -readonly "$DB" "select count(*) from $t")"
done
echo "\$ sqlite3 .svn/wc.db '.schema NODES'"; sqlite3 -readonly "$DB" '.schema NODES'
echo "\$ sqlite3 -header -column .svn/wc.db 'SELECT local_relpath, op_depth, repos_path, revision, presence, kind, checksum, translated_size FROM nodes ORDER BY local_relpath'"
sqlite3 -readonly -header -column "$DB" 'SELECT local_relpath, op_depth, repos_path, revision, presence, kind, checksum, translated_size FROM nodes ORDER BY local_relpath'
echo "\$ sqlite3 -header -column .svn/wc.db 'select * from REPOSITORY'"; sqlite3 -readonly -header -column "$DB" 'select * from REPOSITORY'
echo "\$ sqlite3 -header -column .svn/wc.db 'select id, local_abspath from WCROOT'  (绝对路径替换为 <RUN>)"; sqlite3 -readonly -header -column "$DB" 'select id, local_abspath from WCROOT'
echo "\$ sqlite3 -header -column .svn/wc.db 'select * from PRISTINE order by checksum'"; sqlite3 -readonly -header -column "$DB" 'select * from PRISTINE order by checksum'
echo "\$ cat .svn/format"; cat "$WC/.svn/format" 2>/dev/null || echo "(no such file)"
echo "\$ sqlite3 .svn/wc.db 'PRAGMA user_version'"; sqlite3 -readonly "$DB" 'PRAGMA user_version'

echo; echo "# ===== 三、pristine 文件与工作文件 ====="
echo "# 工作文件的 sha1sum:"
( cd "$WC" && find . -path ./.svn -prune -o -type f -print | sort | sed 's|^\./||' | xargs sha1sum )
echo "# 每个 pristine 文件: 大小 / 同 SHA-1 的工作文件 / cmp 结果"
for p in $(find "$WC/.svn/pristine" -type f | sort); do
  sz=$(stat -c %s "$p"); h=$(sha1sum "$p" | cut -d' ' -f1)
  w=$(cd "$WC" && find . -path ./.svn -prune -o -type f -print | sed 's|^\./||' | while read -r f; do [ "$(sha1sum "$f" | cut -d' ' -f1)" = "$h" ] && echo "$f"; done)
  if [ -n "$w" ] && cmp -s "$p" "$WC/$w"; then c="cmp: identical"; else c="cmp: differ or no working file"; fi
  echo "${p#$WC/}  size=$sz  sha1(file)=$h  name_matches_sha1=$([ "$(basename "$p" .svn-base)" = "$h" ] && echo yes || echo no)  working_file=${w:-none}  $c"
done
echo "\$ du -sb wc/.svn"; du -sb "$WC/.svn"
echo "\$ du -sb wc (含 .svn)"; du -sb "$WC"

echo; echo "# ===== 四、对照: 同一内容在 Git 里(base.sh 的 mk_A、mk_B, 提交 A、B) ====="
( . /home/lima.guest/lab/deep/tools/base.sh; mk_A "$RUN/g" && mk_B ) >/dev/null 2>&1
echo "\$ cd <RUN>/g && find .git -type f -not -path '.git/hooks/*' -printf '%s %p\\n' | sort -k2"
( cd "$RUN/g" && find .git -type f -not -path '.git/hooks/*' -printf '%s %p\n' | sort -k2 )
echo "\$ git count-objects -v"; gitq -C "$RUN/g" count-objects -v
echo "\$ git count-objects -v -H"; gitq -C "$RUN/g" count-objects -v -H
echo "\$ du -sb .git"; du -sb "$RUN/g/.git"
echo "\$ du -sb .git --exclude=hooks"; du -sb --exclude=hooks "$RUN/g/.git"
echo "\$ du -sb <git 工作目录, 含 .git>"; du -sb "$RUN/g"
echo "# 比较: svn repo=$(du -sb "$REPO" | cut -f1) 字节, svn wc/.svn=$(du -sb "$WC/.svn" | cut -f1) 字节, git .git=$(du -sb "$RUN/g/.git" | cut -f1) 字节(含 hooks 样例)"
}
main 2>&1 | sed "s|$RUN|<RUN>|g"
