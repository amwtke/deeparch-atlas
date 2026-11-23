#!/bin/bash
# 例一 a: 三条命令各自的"前/后"记录。用法: bash -s -- <add|commit|push> < 本脚本
# 每次都从模板 cp -a 一个新副本再执行; 提交/推送用固定时间, 使两次运行的输出可以逐字比较
CMD=$1
E=/home/lima.guest/lab/deep/ex1; . $E/lib.sh
T=2026-11-22T10:01:00+08:00
export GIT_AUTHOR_DATE=$T GIT_COMMITTER_DATE=$T

snap_work() {   # 工作仓库的一次快照
  run "git status --short"
  run "git ls-files -s"
  run "git count-objects -v"
  run "ls -l .git/index | awk '{print \$5, \$9}'"
  run "cat .git/HEAD; cat .git/refs/heads/main; ls .git/refs/remotes/origin 2>&1; cat .git/refs/remotes/origin/main 2>&1"
  echo "# .git 下的文件 (名字 字节数; 不含 hooks/ 样例):"; files .git | tee $E/runs/files.$1 
  echo "# 松散对象 (名字 类型 内容字节 磁盘字节):"; loose .git
  echo "# 日志文件:"; for f in .git/logs/HEAD .git/logs/refs/heads/main .git/logs/refs/remotes/origin/main .git/COMMIT_EDITMSG; do echo "--- $f"; cat $f 2>&1; done
  echo "# index 解析 (idxdump):"; $IDX .git/index --nosum
}
snap_remote() {
  cd $E/runs/p1/remote.git
  run "git count-objects -v"
  run "cat HEAD; cat refs/heads/main; ls logs 2>&1"
  echo "# remote.git 下的文件 (不含 hooks/):"; files . | tee $E/runs/rfiles.$1
  echo "# 松散对象:"; loose .
  run "ls objects/pack objects/info 2>&1"
  cd $E/runs/p1/work
}
describe_objs() {   # 对 .git 里新出现的松散对象逐个 cat-file -p
  for o in "$@"; do echo "\$ git cat-file -p $o   # $(git cat-file -t $o)"; git cat-file -p $o; done
}

case $CMD in
add)
  fresh p1 S0
  echo "### BEFORE git add docs/guide.md"; snap_work before
  run "git add docs/guide.md"
  echo "### AFTER git add docs/guide.md"; snap_work after
  echo "# .git 文件列表前后差异 (< 前, > 后):"; run "diff $E/runs/files.before $E/runs/files.after"
  NEW=$(comm -13 <(cd $E/S0/work && loose .git | awk '{print $1}') <(loose .git | awk '{print $1}'))
  echo "# 新对象:"; describe_objs $NEW
  ;;
commit)
  fresh p1 S1
  echo "### BEFORE git commit -m 'B: add guide'"; snap_work before
  run "git commit -m 'B: add guide'"
  echo "### AFTER git commit"; snap_work after
  echo "# .git 文件列表前后差异 (< 前, > 后):"; run "diff $E/runs/files.before $E/runs/files.after"
  echo "# 新对象:"
  NEW=$(comm -13 <(cd $E/S1/work && loose .git | awk '{print $1}') <(loose .git | awk '{print $1}'))
  describe_objs $NEW
  run "git rev-parse HEAD"
  ;;
push)
  fresh p1 S2
  echo "### BEFORE git push origin main -- 本地"; snap_work before
  echo "### BEFORE -- 远端 remote.git"; snap_remote before
  run "git push origin main"
  echo "### AFTER git push -- 本地"; snap_work after
  echo "### AFTER -- 远端 remote.git"; snap_remote after
  echo "# 本地 .git 文件列表前后差异:"; run "diff $E/runs/files.before $E/runs/files.after"
  echo "# 远端文件列表前后差异:"; run "diff $E/runs/rfiles.before $E/runs/rfiles.after"
  echo "# 远端新对象:"
  NEW=$(comm -13 <(cd $E/S2/remote.git && loose . | awk '{print $1}') <(cd $E/runs/p1/remote.git && loose . | awk '{print $1}'))
  describe_objs $NEW
  ;;
esac
