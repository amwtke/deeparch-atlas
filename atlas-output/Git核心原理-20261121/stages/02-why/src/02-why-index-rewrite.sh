#!/bin/bash
# 用法: 02-why-index-rewrite.sh <仓库路径> <起点tag> <要改的文件> <近对 A> <近对 B> <临时目录> <日志文件> <02-trace-summary.py 的路径>
# 在一个 supp-idx 分支上做 add / commit / 近距离 switch,用 strace 看它们打开了哪些工作区文件、往 .git/index.lock 写了多少字节。
# 结束时回到 detached 的 <起点tag> 并删掉 supp-idx。
set -u
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null GIT_CONFIG_NOSYSTEM=1
export LC_ALL=C TZ=Asia/Shanghai
export GIT_AUTHOR_NAME="Demo User" GIT_AUTHOR_EMAIL="demo@example.com"
export GIT_COMMITTER_NAME="Demo User" GIT_COMMITTER_EMAIL="demo@example.com"
note() { printf "# %s\n" "$*" >> "$LOG"; }
cmd()  { printf "\$ %s\n" "$*" >> "$LOG"; eval "$*" >> "$LOG" 2>&1; }
main() {
  exec </dev/null
  [ $# -ge 8 ] || { echo "用法: $0 <仓库路径> <tag> <要改的文件> <A> <B> <临时目录> <日志文件> <02-trace-summary.py>" >&2; exit 2; }
  REPO=$(cd "$1" && pwd) || exit 2; TAG=$2; FILE=$3; A=$4; B=$5
  mkdir -p "$6"; SCR=$(cd "$6" && pwd)
  LOG=$(cd "$(dirname "$7")" && pwd)/$(basename "$7"); : > "$LOG"
  SUM=$(cd "$(dirname "$8")" && pwd)/$(basename "$8")
  cd "$REPO"
  ST="-f -e trace=openat,write,renameat,renameat2,rename"
  note "仓库 $REPO, 起点 $TAG, 要改的文件 $FILE, 近对 A=$A B=$B"
  note "strace 的拆行: 同一 pid 的 '<unfinished ...>' 行暂存,下一条该 pid 的 '<... name resumed>' 把后半接上,02-trace-summary.py 就当一行处理"
  note "===== 0. 开始 ====="
  cmd "git --version"
  cmd "ls -l .git/index"
  cmd "git ls-files | wc -l"
  cmd "git switch -q -c supp-idx $TAG"
  cmd "git status --short | wc -l"

  note "===== 1. 改一行,等 2 秒,strace git add ====="
  cmd "printf '%s\n' '/* supp one-line change */' >> $FILE"
  cmd "sleep 2"
  cmd "strace $ST -o $SCR/t1 git add $FILE"
  cmd "ls -l .git/index"
  cmd "python3 $SUM $SCR/t1 'git add'"

  note "===== 2. 等 2 秒,strace git commit ====="
  cmd "sleep 2"
  D=2026-11-21T12:00:00+08:00
  cmd "GIT_AUTHOR_DATE=$D GIT_COMMITTER_DATE=$D strace $ST -o $SCR/t2 git commit -q -m 'supp one-line change'"
  cmd "ls -l .git/index"
  cmd "python3 $SUM $SCR/t2 'git commit (after 2s)'"

  note "===== 3. 不等待: 再追加一行,马上 git add(不 strace),马上 strace git commit ====="
  D=2026-11-21T12:01:00+08:00
  cmd "printf '%s\n' '/* supp second change */' >> $FILE"
  cmd "git add $FILE"
  cmd "GIT_AUTHOR_DATE=$D GIT_COMMITTER_DATE=$D strace $ST -o $SCR/t3 git commit -q -m 'supp second change'"
  cmd "ls -l .git/index"
  cmd "python3 $SUM $SCR/t3 'git commit (no wait)'"

  note "===== 4. 近距离 switch: 先切到 A(不 strace),等 2 秒,strace 切到 B ====="
  cmd "git switch -q --detach '$A'"
  cmd "git status --short | wc -l"
  cmd "sleep 2"
  cmd "strace $ST -o $SCR/t4 git switch -q --detach '$B'"
  cmd "ls -l .git/index"
  cmd "git diff-tree -r --name-status '$A' '$B'"
  cmd "python3 $SUM $SCR/t4 'git switch A->B'"

  note "===== 6. 收尾 ====="
  cmd "git switch -q --detach $TAG"
  cmd "git branch -q -D supp-idx"
  cmd "git branch"
  cmd "git status --short | wc -l"
  cmd "rm -f $SCR/t1 $SCR/t2 $SCR/t3 $SCR/t4"
}
main "$@"
