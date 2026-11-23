#!/bin/bash
# Job 2c + 2d: 在空目录 $1 里运行 2005 年的程序, 并与现代 git 对照。用法: sudo bash -s -- <play目录> < 本脚本
# 以 root 运行是故意的: commit-tree 从 Unix 账号读 gecos/用户名, root 的 gecos 是 "root", 避免写入真实姓名。
# 程序是上一步在 /home/lima.guest/lab/origin/first 里编译好的 (O2-first-commit-build.log 尝试 4)。
BIN=/home/lima.guest/lab/origin/first
P=$1
r(){ echo "\$ $*"; "$@" 2>&1 </dev/null; }
rs(){ echo "\$ $1"; bash -c "$1" 2>&1 </dev/null; }
lay(){ echo "\$ find . -type f | sort | head -50"; find . -type f | sort | head -50; echo "\$ ls -la"; ls -la; }
export TZ=UTC
mkdir -p /tmp/o3 && cat > /tmp/o3/dec.py <<'PYEOF'
import zlib, sys
sys.stdout.buffer.write(zlib.decompress(open(sys.argv[1], 'rb').read()))
PYEOF
cat > /tmp/o3/info.py <<'PYEOF'
import zlib, hashlib, sys
raw = open(sys.argv[1], 'rb').read()
print('stored file size', len(raw), 'bytes; sha1(stored bytes) =', hashlib.sha1(raw).hexdigest())
d = zlib.decompress(raw)
print('decompressed', len(d), 'bytes; repr =', repr(d))
print('header bytes:', d[:d.index(b'\x00') + 1])
print('sha1(decompressed bytes) =', hashlib.sha1(d).hexdigest())
PYEOF
echo "# whoami / 账号信息 (commit-tree 会读这个)"
rs "id -un; getent passwd \$(id -u); hostname"
rs "date; rm -rf $P; mkdir -p $P"
cd $P || exit 1

echo; echo "######## 2c.1 init-db"
r $BIN/init-db
echo "exit=$?"
r ls -la
rs "find .dircache -type d | wc -l"
rs "find .dircache | sort | head -8; echo ...; find .dircache | sort | tail -3"
rs "ls .dircache; ls .dircache/objects | head -3; ls .dircache/objects | tail -2; ls .dircache/objects | wc -l"
rs "find . -type f | wc -l"
r $BIN/init-db
echo "(上一行: 再次运行 init-db 的输出 -- 目录已存在)"

echo; echo "######## 2c.2 update-cache"
printf 'hello world\n' > hello.txt
mkdir src
printf '#include <stdio.h>\nint main(void)\n{\n\treturn 0;\n}\n' > src/main.c
rs "cat hello.txt; echo ---; cat src/main.c"
echo "# 先看没有 update-cache 之前对象库里有没有文件:"
rs "find .dircache -type f | wc -l"
r $BIN/update-cache hello.txt src/main.c
echo "exit=$?"
lay
rs "find .dircache -type f -exec ls -l {} +"
rs "ls -l .dircache/index; stat -c '%s bytes' .dircache/index"
rs "xxd .dircache/index | head -20"

echo; echo "######## 2c.3 write-tree"
TREE=$($BIN/write-tree 2>/tmp/wt.err </dev/null); echo "\$ $BIN/write-tree  ->  stdout: $TREE"; cat /tmp/wt.err
rs "find .dircache -type f | sort | head -50"
echo "# tree 对象文件 (名字 = 前2位目录 + 后38位):"
rs "ls -l .dircache/objects/${TREE:0:2}/"

echo; echo "######## 2c.4 commit-tree"
C1=$(echo "first commit" | $BIN/commit-tree $TREE 2>/tmp/ct.err); echo "\$ echo 'first commit' | $BIN/commit-tree $TREE  ->  stdout: $C1"; echo "stderr:"; cat /tmp/ct.err
rs "find .dircache -type f | sort | head -50"
rs "ls -l .dircache/objects/${C1:0:2}/"

echo; echo "######## 2c.5 cat-file (blob / tree / commit); 它写出 temp_git_file_XXXXXX 并打印 '文件名: 类型'"
rs "$BIN/read-tree $TREE"
BLOB_HELLO=$($BIN/read-tree $TREE </dev/null | awk '$2=="hello.txt"{gsub(/[()]/,"",$3); print $3}')
BLOB_MAIN=$($BIN/read-tree $TREE </dev/null | awk '$2=="src/main.c"{gsub(/[()]/,"",$3); print $3}')
echo "# blob hello.txt = $BLOB_HELLO ; blob src/main.c = $BLOB_MAIN"
out=$($BIN/cat-file $BLOB_HELLO </dev/null); echo "\$ $BIN/cat-file $BLOB_HELLO  ->  $out"; f=${out%%:*}; rs "cat $f; echo '---'; xxd $f"
out=$($BIN/cat-file $TREE </dev/null); echo "\$ $BIN/cat-file $TREE  ->  $out"; f=${out%%:*}; rs "xxd $f"
out=$($BIN/cat-file $C1 </dev/null); echo "\$ $BIN/cat-file $C1  ->  $out"; f=${out%%:*}; rs "cat $f; echo '---'; xxd $f"
lay

echo; echo "######## 2c.6 修改 hello.txt -> show-diff -> update-cache -> write-tree -> 第二个 commit"
printf 'hello world, second line\n' > hello.txt
r $BIN/show-diff
echo "(show-diff exit=$?)"
r $BIN/update-cache hello.txt
TREE2=$($BIN/write-tree </dev/null 2>/tmp/wt.err); echo "\$ $BIN/write-tree  ->  $TREE2"; cat /tmp/wt.err
C2=$(echo "second commit" | $BIN/commit-tree $TREE2 -p $C1 2>/tmp/ct.err); echo "\$ echo 'second commit' | $BIN/commit-tree $TREE2 -p $C1  ->  $C2"; cat /tmp/ct.err
out=$($BIN/cat-file $C2 </dev/null); echo "\$ $BIN/cat-file $C2  ->  $out"; f=${out%%:*}; rs "cat $f; echo '---'; xxd $f"
rs "find .dircache -type f | sort | head -50"

echo; echo "######## 2c.7 read-tree"
rs "$BIN/read-tree $TREE"
rs "$BIN/read-tree $TREE2"
rs "$BIN/read-tree $C1; echo exit=\$?"

echo; echo "######## 2c.8 哪些东西不存在"
rs "find .dircache -maxdepth 1"
rs "ls -la .dircache"
rs "find . -name 'HEAD' -o -name 'refs' -o -name 'heads' -o -name 'tags' -o -name 'branches' -o -name 'config' | grep -v temp_git || echo '(没有 HEAD / refs / heads / tags / branches / config)'"
echo "# 父提交名只能手动传入: 第二个提交用 -p $C1 (上面 2c.6); 程序不会自己记住最新提交。"

echo; echo "######## 2d.1 与现代 git 的对象名对照"
rs "git --version"
rs "printf 'hello world\n' | git hash-object --stdin"
echo "# 2005 年程序给 hello.txt (内容 'hello world\n') 的名字: (第一次 update-cache 时, 内容是 'hello world\n') = $BLOB_HELLO"
OBJ=.dircache/objects/${BLOB_HELLO:0:2}/${BLOB_HELLO:2}
rs "ls -l $OBJ"
rs "sha1sum $OBJ; echo 'object 文件名(2005 程序给的名字): $BLOB_HELLO'"
echo "# 压缩后的字节的 sha1 是否等于文件名? 看上面 sha1sum 与名字是否相同"
rs "python3 -I /tmp/o3/info.py $OBJ"
rs "python3 -I /tmp/o3/dec.py $OBJ | xxd"

echo; echo "######## 2d.2 让现代 git 读它 (在 scratch 副本里)"
S=${P}-scratch
rs "rm -rf $S; cp -a $P $S"
cd $S
rs "GIT_DIR=.dircache git status; echo exit=\$?"
rs "GIT_OBJECT_DIRECTORY=.dircache/objects git cat-file -t $BLOB_HELLO; echo exit=\$?"
echo "# 补充: 在一个新的空 git 仓库里把对象目录指向 2005 对象库 (git 的对象目录布局与 2005 的一样)"
rs "rm -rf $S/modern && git init -q $S/modern && cd $S/modern && GIT_OBJECT_DIRECTORY=$S/.dircache/objects git cat-file -t $BLOB_HELLO; echo exit=\$?"
rs "cd $S/modern && GIT_OBJECT_DIRECTORY=$S/.dircache/objects git cat-file -t $TREE; echo exit=\$?"
rs "cd $S/modern && GIT_OBJECT_DIRECTORY=$S/.dircache/objects git cat-file -t $C1; echo exit=\$?"
rs "cd $S/modern && GIT_OBJECT_DIRECTORY=$S/.dircache/objects git fsck --full 2>&1 | head -10; echo exit=\$?"
cd $P

echo; echo "######## 2d.3 解压 2005 的 tree 和 commit 对象"
for n in $TREE $C1 $C2 $BLOB_MAIN; do
  f=.dircache/objects/${n:0:2}/${n:2}
  echo "# object $n"
  rs "python3 -I /tmp/o3/dec.py $f | xxd"
done
echo "# commit 文本 (decompressed):"
rs "python3 -I /tmp/o3/dec.py .dircache/objects/${C1:0:2}/${C1:2} | cat -A"
echo "# 现代 git 的 commit 对象头为 'commit <size>\\0' + 'tree <hex>\\n...' ; 对照: 上面 2005 commit 解压后的头."
echo "# 现代 git 的 tree 条目: '<mode> <name>\\0<20 raw bytes>', 2005 的 write-tree 是否一样: 见上面 tree 的 xxd."
