#!/bin/bash
# A4: 版本号。用法: 06-cmp-store-A4.sh plain <名字> | strace <名字>   (端口 3706 和 3707 各一台服务器)
. "$(dirname "$(readlink -f "$0")")/06-cmp-store-lib.sh"
part=$1; name=$2
build() { # build <目录名> <端口> : 场景 2 (A B + diverged)
  newrun "$1" "$2" || return 1
  svn_mk_B >/dev/null
  svn_mk_diverged >/dev/null
}
collect() { # 站在 wc 里
  c svn log -q ^/
  c svn log -q ^/trunk
  c svn log -q ^/branches/topic
  cs "svn info | grep -E '^(Repository UUID|Revision|Last Changed Rev|URL|Relative URL)'"
  c svn log -v -r 4 ^/
  cs "head -1 $RUNDIR/repo/db/uuid; cat $RUNDIR/repo/db/current"
}
if [ $part = plain ]; then
  say "========== 服务器 1(端口 3706) =========="
  build A4-$name-s1 3706; D1=$RUNDIR
  collect > /tmp/_a4_s1.$$ 2>&1; cat /tmp/_a4_s1.$$
  say "========== 服务器 2(端口 3707),同样的步骤,另一台独立的 svnserve、另一个仓库目录 =========="
  build A4-$name-s2 3707; D2=$RUNDIR
  collect > /tmp/_a4_s2.$$ 2>&1; cat /tmp/_a4_s2.$$
  say "========== 两台服务器输出的比较 =========="
  echo '$ diff <(服务器 1 的输出,日期换成 DATE) <(服务器 2 的输出,日期换成 DATE)   # 路径已换成 <RUN>;日期不比较(svn:date 是提交时刻)'
  diff <(sed -E 's/20[0-9-]+ [0-9:]+ \+0000/DATE/' /tmp/_a4_s1.$$) <(sed -E 's/20[0-9-]+ [0-9:]+ \+0000/DATE/' /tmp/_a4_s2.$$)
  echo "[diff exit $?]"
  echo '$ diff 仅比较 svn log -q 的版本号与作者(去掉日期)'
  diff <(grep -E '^r[0-9]+ \|' /tmp/_a4_s1.$$ | sed 's/ | 20.*//') <(grep -E '^r[0-9]+ \|' /tmp/_a4_s2.$$ | sed 's/ | 20.*//'); echo "[diff exit $?]"
  say "说明: svnbase.sh 的 svn_mk_server 对每个新仓库都执行 svnadmin setuuid,固定为同一个 UUID,所以上面两台的 UUID 相同(这是助手工具的设定,不是 svn 自己的行为)。"
  say "下面是不经 svn_mk_server、直接 svnadmin create 的两个仓库,看 svn 自己给的 UUID:"
  for k in 1 2; do rm -rf $ST/A4-$name-raw$k; svnadmin create $ST/A4-$name-raw$k; done
  echo "  两个 UUID 是否相同: $([ "$(svnlook uuid $ST/A4-$name-raw1)" = "$(svnlook uuid $ST/A4-$name-raw2)" ] && echo 相同 || echo 不同)  (UUID 本身每次随机,不写入日志)"
  svn_stop_server $D1; svn_stop_server $D2

  say "========== 在服务器 1 的同样重建上: 两个工作副本轮流提交 =========="
  build A4-$name-s3 3706
  R=$RUNDIR/repo; W1=$RUNDIR/wc; W2=$RUNDIR/wc2
  say "重建后 db/current = $(cat $R/db/current)"
  c svn checkout -q "$(svn_url trunk)" $W2
  cur() { echo "  [服务器 db/current = $(tr -d '\n' < $R/db/current)]"; }
  step() { echo; echo "# --- $1 ---"; }
  step "wc1: 改 docs/guide.md 并提交"; cd $W1; cs "echo wc1-a >> docs/guide.md"; cx svn commit -m 'wc1 a'; cur
  step "wc2: 改 src/util.c 并提交(wc2 在 wc1 提交之前检出,停在 r8,没有 update)"; cd $W2; c svn info --show-item revision; cs "echo '/* wc2-b */' >> src/util.c"; cx svn commit -m 'wc2 b'; cur
  step "wc1: 改 src/util.h 并提交(wc1 没 update,它的 src 目录仍在旧版本)"; cd $W1; c svn status -u; cs "echo '/* wc1-c */' >> src/util.h"; cx svn commit -m 'wc1 c'; cur
  step "wc2: 改 README.md 并提交"; cd $W2; cs "echo wc2-d >> README.md"; cx svn commit -m 'wc2 d'; cur
  step "wc1: 再改 src/util.h 提交"; cd $W1; cs "echo '/* wc1-e */' >> src/util.h"; cx svn commit -m 'wc1 e'; cur
  c svn log -q -r 9:HEAD ^/
  c svn log -v -r 9:HEAD ^/
  step "过期: wc1 没有 update,README.md 已被 wc2 在服务器上改过; wc1 也改 README.md 并提交"
  cd $W1; c svn status -u; cs "echo wc1-f >> README.md"; c svn status -u
  cx svn commit -m 'wc1 f (out of date)'; cur
  c svn status
  step "再试: README.md 还原,改 src/util.c(服务器上 wc2 改过它,wc1 里是旧版本)"
  cs "svn revert README.md"; cs "echo '/* wc1-g */' >> src/util.c"; cx svn commit -m 'wc1 g (util.c changed on server)'; cur
  stop_server
fi
if [ $part = strace ]; then
  newrun A4-$name-t 3706; svn_mk_B >/dev/null; svn_mk_diverged >/dev/null
  R=$RUNDIR/repo
  export STRACE_S=300
  restart_server_strace "$RAW/A4-$name-server.raw"
  cs "echo trace-a >> docs/guide.md"
  t0=$(now); cx tstrace "$RAW/A4-$name-client.raw" commit -m 'trace commit'; t1=$(now)
  say "db/current 现在 = $(tr -d '\n' < $R/db/current)"
  sleep 0.5
  say "提取(原始 strace 行,-s 300;时间 = 秒,相对 commit 开始;strace 的时间戳是系统调用开始的时刻,read 阻塞到数据到达才返回)"
  python3 - "$RAW/A4-$name-server.raw" "$RAW/A4-$name-client.raw" $t0 $t1 <<'PY' | sed -e "s#$RUNDIR#<RUN>#g"
import re,sys
srv,cli,t0,t1=sys.argv[1],sys.argv[2],float(sys.argv[3]),float(sys.argv[4])
def lines(p):
    for l in open(p,errors='replace'):
        m=re.match(r'(\d+)\s+(\d+\.\d+)\s+(.*)',l.rstrip('\n'))
        if m and t0<=float(m.group(2))<=t1: yield m.group(1),float(m.group(2))-t0,m.group(3)
S=list(lines(srv)); C=list(lines(cli))
print('# 服务器: 写 db/svn-XXXX 临时文件(内容是编号)、fdatasync、rename 成 db/txn-current 或 db/current,以及 rev 文件的 rename')
for pid,t,r in S:
    if re.match(r'write\(\d+<[^>]*/repo/db/svn-\w+>',r) or re.search(r'renameat.*/repo/db/(txn-)?current"',r) or re.search(r'fdatasync\(\d+<[^>]*/repo/db/svn-',r) or re.search(r'renameat.*txn-protorevs.*db/revs',r):
        print('+%.3f S p%s %s'%(t,pid,r[:230]))
print('# 服务器: 写套接字(最后 3 条)')
ws=[(pid,t,r) for pid,t,r in S if re.match(r'(write|sendto)\(\d+<TCP',r)]
for pid,t,r in ws[-3:]: print('+%.3f S p%s %s'%(t,pid,r[:330]))
print('# 客户端: 读套接字(最后 3 条)')
rs=[(pid,t,r) for pid,t,r in C if re.match(r'(read|recvfrom)\(\d+<TCP',r)]
for pid,t,r in rs[-3:]: print('+%.3f C p%s %s'%(t,pid,r[:330]))
print('# 客户端: 往套接字写(全部)')
for pid,t,r in C:
    if re.match(r'(write|sendto)\(\d+<TCP',r): print('+%.3f C p%s %s'%(t,pid,r[:300]))
print('# 客户端: 写标准输出(最后 3 条, 即 Committed revision N 那行)')
ow=[(pid,t,r) for pid,t,r in C if re.match(r'write\(1<',r)]
for pid,t,r in ow[-3:]: print('+%.3f C p%s %s'%(t,pid,r[:200]))
PY
  stop_server
fi
if [ $part = git ]; then
  RUNDIR=$ST/A4-git-$name; export RUNDIR; mkdir -p $RUNDIR
  say "Git 一侧: 用 base.sh 在两个独立目录里各建一遍 场景 2(mk_A, mk_B, mk_C 之前的 mk_diverged),比较提交名"
  (
  . /home/lima.guest/lab/deep/tools/base.sh
  for k in 1 2; do
    mk_A $RUNDIR/g$k >/dev/null; mk_B; mk_diverged
    echo "# --- 仓库 $k ---"
    git log --all --format='%H %s' | tee /tmp/_a4_g$k.$$
    echo "\$ git rev-parse main topic HEAD"; git rev-parse main topic HEAD
  done
  echo '$ diff <(仓库 1 的 git log --all) <(仓库 2 的 git log --all)'
  diff /tmp/_a4_g1.$$ /tmp/_a4_g2.$$; echo "[diff exit $?]"
  echo '$ git log --oneline --graph --all (仓库 1)'; cd $RUNDIR/g1; git log --oneline --graph --all
  echo '$ git rev-list --count --all; git rev-list --count main; git rev-list --count topic'
  git rev-list --count --all; git rev-list --count main; git rev-list --count topic
  )
fi
