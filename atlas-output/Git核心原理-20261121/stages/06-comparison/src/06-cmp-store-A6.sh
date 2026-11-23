#!/bin/bash
# A6: 大小。用法: 06-cmp-store-A6.sh small|big <名字>      (svn 用端口 3709; big 的 n = 1000)
. "$(dirname "$(readlink -f "$0")")/06-cmp-store-lib.sh"
proj=$1; name=$2; N=1000
BASE=$ST/A6-$proj-$name
nfiles() { find "$@" -type f | wc -l; }
fbytes() { find "$@" -type f -printf '%s\n' | awk '{s+=$1} END{print s+0}'; }
# 说明: "字节(文件之和)" = 所有普通文件的大小相加; "du" = du -sb --apparent-size(把每个目录项按 4096 字节也算进去); "磁盘块" = du -sB1(实际分配的块,每个小文件至少占一个块)
m_svn() { # <标签>
  local wc=$WCDIR repo=$RUNDIR/repo
  echo "## svn $1   (db/current = r$(tr -d '\n' < $repo/db/current))"
  echo "  工作文件(不含 .svn): 文件 $(find $wc -path $wc/.svn -prune -o -type f -print | wc -l) 个; 字节(文件之和) $(find $wc -path $wc/.svn -prune -o -type f -printf '%s\n' | awk '{s+=$1} END{print s+0}'); du $(du -sb --apparent-size --exclude=.svn $wc | cut -f1)"
  echo "  .svn 整个: 文件 $(nfiles $wc/.svn) 个; 字节(文件之和) $(fbytes $wc/.svn); du $(du -sb --apparent-size $wc/.svn | cut -f1); 磁盘块 $(du -sB1 $wc/.svn | cut -f1)"
  echo "    wc.db $(stat -c %s $wc/.svn/wc.db) 字节 (其余 .svn 下非 pristine 文件字节: $(find $wc/.svn -type f -not -path '*/pristine/*' -not -name wc.db -printf '%s\n' | awk '{s+=$1} END{print s+0}'))"
  echo "    pristine: 文件 $(nfiles $wc/.svn/pristine) 个; 字节(文件之和) $(fbytes $wc/.svn/pristine); du $(du -sb --apparent-size $wc/.svn/pristine | cut -f1); 磁盘块 $(du -sB1 $wc/.svn/pristine | cut -f1)"
  echo "    wc.db 表行数: NODES=$(sqlite3 -readonly $wc/.svn/wc.db 'select count(*) from NODES') PRISTINE=$(sqlite3 -readonly $wc/.svn/wc.db 'select count(*) from PRISTINE') ACTUAL_NODE=$(sqlite3 -readonly $wc/.svn/wc.db 'select count(*) from ACTUAL_NODE')"
  echo "  服务器 repo/db: 文件 $(nfiles $repo/db) 个; 字节(文件之和) $(fbytes $repo/db); du $(du -sb --apparent-size $repo/db | cut -f1); 磁盘块 $(du -sB1 $repo/db | cut -f1)"
  echo "    其中 revs 文件之和 $(fbytes $repo/db/revs) ($(nfiles $repo/db/revs) 个), revprops 文件之和 $(fbytes $repo/db/revprops) ($(nfiles $repo/db/revprops) 个), rep-cache.db $(stat -c %s $repo/db/rep-cache.db), fsfs.conf $(stat -c %s $repo/db/fsfs.conf)"
  echo "  服务器整个 repo: du $(du -sb --apparent-size $repo | cut -f1) (含 conf、hooks 模板、locks)"
}
m_git() { # <目录> <标签>   (在 env.sh 的子 shell 里调用)
  local g=$1 gd=$1/.git
  echo "## git $2"
  echo "  工作文件(不含 .git): 文件 $(find $g -path $gd -prune -o -type f -print | wc -l) 个; 字节(文件之和) $(find $g -path $gd -prune -o -type f -printf '%s\n' | awk '{s+=$1} END{print s+0}'); du $(du -sb --apparent-size --exclude=.git $g | cut -f1)"
  echo "  .git(不含 hooks): 文件 $(find $gd -path $gd/hooks -prune -o -type f -print | wc -l) 个; 字节(文件之和) $(find $gd -path $gd/hooks -prune -o -type f -printf '%s\n' | awk '{s+=$1} END{print s+0}'); du $(du -sb --apparent-size --exclude=hooks $gd | cut -f1); 磁盘块 $(du -sB1 --exclude=hooks $gd | cut -f1)"
  echo "    objects: 松散对象 $(find $gd/objects -type f -path '*/objects/??/*' | wc -l) 个, 字节 $(find $gd/objects -type f -path '*/objects/??/*' -printf '%s\n' | awk '{s+=$1} END{print s+0}'); pack 文件 $(find $gd/objects/pack -name '*.pack' | wc -l) 个 字节 $(find $gd/objects/pack -type f \( -name '*.pack' -o -name '*.idx' -o -name '*.rev' \) -printf '%s\n' | awk '{s+=$1} END{print s+0}') (含 .idx .rev)"
  echo "    index $(stat -c %s $gd/index) 字节; $(git -C $g count-objects -v | tr '\n' ' ')"
}
chg_files() { # <k> : 第 k 次提交要改的三个文件(相对路径,每行一个)
  if [ $proj = small ]; then printf '%s\n' README.md src/main.c src/util.c
  else for j in 0 1 2; do i=$(( $1 * 3 + j )); printf 'd%03d/f%05d.txt\n' $((i/50)) $i; done; fi
}
apply_changes() { # <k> : 在当前目录追加一行
  chg_files $1 | while read f; do printf 'change %d\n' $1 >> "$f"; done
}

say "A6 项目: $proj$([ $proj = big ] && echo " (n=$N 个小文件)")"
# ---- svn 基础状态
if [ $proj = small ]; then
  newrun A6-$proj-$name/svn 3709 || exit 1; svn_mk_B >/dev/null
else
  SVN_PORT=3709 mk_big_svn $BASE/svn $N || exit 1
  RUNDIR=$BASE/svn; export RUNDIR
fi
RUNDIR=$BASE/svn; export RUNDIR; WCDIR=$RUNDIR/wc
say "== 基础状态 =="
m_svn "基础(small: A+B 即 r3; big: r2)"
# ---- git 基础状态
GITDIR=$BASE/git
(
. /home/lima.guest/lab/deep/tools/base.sh
if [ $proj = small ]; then mk_A $GITDIR >/dev/null; mk_B; else mk_big_git $GITDIR $N; fi
m_git $GITDIR "基础,只有松散对象(未 gc)"
rm -rf $GITDIR-gc; cp -a $GITDIR $GITDIR-gc
git -C $GITDIR-gc gc -q
m_git $GITDIR-gc "基础,git gc 之后(这是 $GITDIR 的拷贝)" | sed "s#$GITDIR-gc#<GIT-gc>#g"
) | sed -e "s#$GITDIR#<GIT>#g" -e "s#$BASE#<BASE>#g"
# ---- 20 次提交
say "== 再做 20 次提交,每次改 3 个文件各追加一行('change k') =="
cd $WCDIR
if [ $proj = small ]; then say "每次改的文件: README.md src/main.c src/util.c"; else say "第 k 次(k=0..19)改 f<3k> f<3k+1> f<3k+2>.txt, 共 60 个不同的文件, 分在 d000 和 d001 两个目录"; fi
for k in $(seq 0 19); do apply_changes $k; svn commit -q -m "change $k" 2>&1 | _filt; done
echo "\$ svn log -q -l 3 ^/   (20 次 svn commit 之后)"; svn log -q -l 3 ^/ | _filt
m_svn "20 次提交之后"
cx svn cleanup --vacuum-pristines
m_svn "20 次提交之后,又执行了 svn cleanup --vacuum-pristines"
(
. /home/lima.guest/lab/deep/tools/base.sh
for G in $GITDIR $GITDIR-gc; do
  cd $G
  for k in $(seq 0 19); do apply_changes $k; git commit -q -a -m "change $k"; done
done
cd $GITDIR; echo "\$ git log --oneline | wc -l -> $(git log --oneline | wc -l)"
m_git $GITDIR "20 次提交之后,仍是松散对象(从未 gc 的那份)"
git gc -q
m_git $GITDIR "20 次提交之后再 git gc(从未 gc 的那份,首次 gc)"
cd $GITDIR-gc
m_git $GITDIR-gc "先 gc 过,再 20 次提交,松散对象叠在旧 pack 上(未再 gc)" | sed "s#$GITDIR-gc#<GIT-gc>#g"
git gc -q
m_git $GITDIR-gc "先 gc 过,再 20 次提交,再 git gc 一次" | sed "s#$GITDIR-gc#<GIT-gc>#g"
) | sed -e "s#$GITDIR#<GIT>#g" -e "s#$BASE#<BASE>#g"
say "== 两侧都是同样的 20 次改动; 提交次数: svn r$(tr -d '\n' < $RUNDIR/repo/db/current), git 基础 $([ $proj = small ] && echo 2 || echo 1) + 20 个 =="
stop_server
