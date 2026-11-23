#!/bin/bash
# A3: 一个版本的文件里有什么、增长多少。用法: 06-cmp-store-A3.sh <ab|git|pack> <名字> <端口>   (ab = 修订文件内容 + 200KB 三步; git = 同样三步在 Git; pack = svnadmin pack)
. "$(dirname "$(readlink -f "$0")")/06-cmp-store-lib.sh"
part=$1; name=$2; port=$3
if [ $part = ab ]; then
newrun "$name" "$port" || exit 1
svn_mk_B >/dev/null
R=$RUNDIR/repo; W=$RUNDIR/wc
fi
RUNDIR=${RUNDIR:-$ST/A3-$part-$name}; export RUNDIR; mkdir -p $RUNDIR
revfile() { # 打印修订文件: 大小 + cat -v | head -$2
  echo "\$ stat -c %s db/revs/0/$1  -> $(stat -c %s $R/db/revs/0/$1)"
  echo "\$ cat -v db/revs/0/$1 | head -$2"; cat -v $R/db/revs/0/$1 | head -$2
  echo "[共 $(wc -l < $R/db/revs/0/$1) 个换行, $(stat -c %s $R/db/revs/0/$1) 字节]"
}
look() { # svnlook 三件套
  c svnlook info -r $1 $R
  c svnlook changed -r $1 $R
  c svnlook tree --show-ids -r $1 $R
}
repcache() { echo "\$ sqlite3 db/rep-cache.db 'select * from rep_cache'   # 列: hash|revision|offset|size|expanded_size"; ls -l $R/db/rep-cache.db | awk '{print "  rep-cache.db 大小 " $5}'; sqlite3 $R/db/rep-cache.db 'select * from rep_cache'; echo "  (行数 $(sqlite3 $R/db/rep-cache.db 'select count(*) from rep_cache'))"; }
mkbig() { for i in $(seq 1 4000); do if [ "$i" = "$2" ]; then printf 'line %04d XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX\n' $i; else printf 'line %04d abcdefghijklmnopqrstuvwxyz0123456789ABC\n' $i; fi; done > "$1"; }
looks() { c svnlook info -r $1 $R; c svnlook changed -r $1 $R; }
if [ $part = ab ]; then
say "==================== (a) A 和 B 两个版本的修订文件 ===================="
say "A 是 r2, B 是 r3; r1 只建了 trunk/branches/tags 三个目录。cat -v 把不可打印字节显示成 ^X / M-x。文件格式的含义: 需要文档出处。"
say "-- r2 (A) --"; revfile 2 80; look 2
say "-- r3 (B) --"; revfile 3 80; look 3
say "-- 此时的 rep-cache --"; repcache
say "-- 此时 db/revs/0 --"; (cd $R/db/revs/0 && stat -c '  %n %s' * | sort -V)

say "==================== (b) 200 KB 文本文件: 提交、改一行、改回去 ===================="
say "big.txt: 4000 行,每行 50 字节 = 200000 字节; 行 = 'line NNNN ' + 39 个固定字符 + 换行; 第 2000 行改成 'line 2000 ' + 39 个 X。放在工作副本根(trunk/big.txt)。"
mkbig big.txt 0
c wc -c big.txt
c sha1sum big.txt
c svn add -q big.txt
cx svn commit -m 'C1: add big.txt (200000 bytes)'
BIGSHA1=$(sha1sum big.txt | cut -d' ' -f1)
say "-- r4 --"; revfile 4 8; looks 4; repcache
c svnlook filesize -r 4 $R trunk/big.txt
mkbig big.txt 2000
c sha1sum big.txt
c svn diff
cx svn commit -m 'C2: change line 2000'
say "-- r5 --"; revfile 5 30; looks 5; repcache
c svnlook filesize -r 5 $R trunk/big.txt
mkbig big.txt 0
c sha1sum big.txt
cx svn commit -m 'C3: change line 2000 back (content = r4)'
say "-- r6 --"; revfile 6 30; looks 6; repcache
c svnlook filesize -r 6 $R trunk/big.txt
say "-- 四个版本 4 5 6 中 big.txt 的节点 id --"
for r in 4 5 6; do echo "\$ svnlook tree --show-ids -r $r $R trunk | grep big.txt" | _filt; svnlook tree --show-ids -r $r $R trunk | grep big.txt; done
say "-- 修订文件大小汇总 --"
(cd $R/db/revs/0 && stat -c '  r%n %s' * | sort -V)
say "-- 内容核对: r4 和 r6 的 big.txt 是否相同 --"
echo "\$ svn cat -r 4 | sha1sum ; svn cat -r 6 | sha1sum; svn cat -r 5 | sha1sum"
for r in 4 6 5; do echo "  r$r: $(svn cat -r $r "$(svn_url trunk/big.txt)" | sha1sum | cut -d' ' -f1)"; done
echo "  本地文件(原内容): $BIGSHA1"
c svnadmin verify -q $R
stop_server
fi

if [ $part = git ]; then
say "==================== (c) 同样三步在 Git ===================="
say "git: mk_A、mk_B 之后(两个提交)在根目录放 big.txt,三个提交 C1 C2 C3,内容与 svn 一侧相同; 时间固定"
(
. /home/lima.guest/lab/deep/tools/base.sh
G=$RUNDIR/git
mk_A "$G" >/dev/null; mk_B
cd "$G"
objs() { (cd .git && find objects -type f -path 'objects/??/*' -printf '%P %s\n' | sort); }
newobjs() { # 与上次快照比较: 新对象 名字 类型 内容大小 磁盘大小
  objs > /tmp/_objs_new.$$
  comm -13 /tmp/_objs_old.$$ /tmp/_objs_new.$$ | while read p sz; do o=$(echo $p | tr -d /); echo "  新对象 $o $(git cat-file -t $o) content=$(git cat-file -s $o) disk=$sz"; done
  echo "  (本次新松散对象 $(comm -13 /tmp/_objs_old.$$ /tmp/_objs_new.$$ | wc -l) 个; 松散对象总数 $(wc -l < /tmp/_objs_new.$$); count-objects: $(git count-objects -v | tr '\n' ' '))"
  cp /tmp/_objs_new.$$ /tmp/_objs_old.$$
}
objs > /tmp/_objs_old.$$
mkbig big.txt 0
c sha1sum big.txt; c git hash-object big.txt
c git add big.txt; commit_at 2 'C1: add big.txt'; echo '$ git commit -m C1'; c git log --oneline
newobjs
mkbig big.txt 2000
c git add big.txt; commit_at 3 'C2: change line 2000'; echo '$ git commit -m C2'
newobjs
mkbig big.txt 0
c git add big.txt; commit_at 4 'C3: back'; echo '$ git commit -m C3'
newobjs
c git log --oneline --format='%h %s tree=%t'
say "-- gc 之前 --"
c du -sb --apparent-size .git
c du -sb --apparent-size --exclude=hooks .git
cs "find .git -type f -not -path '.git/hooks/*' | wc -l"
cs "du -sb --apparent-size .git/objects"
c git gc -q
say "-- gc 之后 --"
c du -sb --apparent-size .git
c du -sb --apparent-size --exclude=hooks .git
cs "find .git -type f -not -path '.git/hooks/*' | wc -l"
cs "du -sb --apparent-size .git/objects"
c git count-objects -v
cs "ls -l .git/objects/pack | awk '{print \$5, \$9}'"
say "git verify-pack -v 的完整输出(列: 名字 类型 内容大小 pack内大小 偏移 [深度 基对象])"
cs "git verify-pack -v .git/objects/pack/*.idx"
)
fi

if [ $part = pack ]; then
say "==================== (d) svnadmin pack ===================="
say "d1: 上面那个 7 个版本(r0-r6)的仓库"
P=$ST/A3-pack-$name
rm -rf $P; mkdir -p $P; FILT_P=$P
svnadmin create $P/repo
echo "\$ (在新建仓库里造 7 个版本: svn mkdir file://.../dN, N=1..6 -> r1..r6)"
export SVN_MODE=file; SVN_LAB_DIR=$P
for i in 1 2 3 4 5 6; do svn mkdir -q -m "d$i" "file://$P/repo/d$i"; done
cs "ls -l $P/repo/db/revs; ls $P/repo/db/revs/0 | tr '\n' ' '; echo"
cx svnadmin pack $P/repo
cs "ls -l $P/repo/db/revs; ls $P/repo/db/revs/0 | tr '\n' ' '; echo"
say "d2: 1001 个版本(r0-r1000)的仓库: db/format 里分片大小是 1000, 所以 r0-r999 是一个满了的分片"
P2=$ST/A3-pack1000-$name
rm -rf $P2; mkdir -p $P2; FILT_P2=$P2
svnadmin create $P2/repo
echo "\$ (循环 1000 次 svn mkdir file://$P2/repo/dN -> r1..r1000)" | _filt
for i in $(seq 1 1000); do svn mkdir -q -m "d$i" "file://$P2/repo/d$i"; done
cs "cat $P2/repo/db/current; ls $P2/repo/db/revs; ls $P2/repo/db/revs/0 | wc -l; ls $P2/repo/db/revs/1 | tr '\n' ' '; echo"
cs "du -sb --apparent-size $P2/repo/db/revs/0 $P2/repo/db/revprops/0; ls -l $P2/repo/db/revs/0 | awk 'NR>1{s+=\$5; if(\$5>m)m=\$5} END{print \"r0-r999 修订文件: 个数\", NR-1, \"字节合计\", s, \"最大\", m}'"
say "pack 之前,一个版本文件(r500)"
cs "cd $P2/repo/db/revs/0 && stat -c '%n %s' 500"
cx svnadmin pack $P2/repo
cs "ls -l $P2/repo/db/revs; ls $P2/repo/db/revs/0.pack; ls -l $P2/repo/db/revs/0.pack | awk 'NR>1{print \$5, \$9}'"
cs "ls $P2/repo/db/revs/0 2>&1 | head -3; ls $P2/repo/db/revprops/ ; ls $P2/repo/db/revprops/0.pack 2>&1 | head"
cs "cat $P2/repo/db/min-unpacked-rev"
c svnadmin verify -q $P2/repo
c svn log -q -r 499:501 "file://$P2/repo"
c svn cat file://$P2/repo/d500 2>&1 | head -2
fi
