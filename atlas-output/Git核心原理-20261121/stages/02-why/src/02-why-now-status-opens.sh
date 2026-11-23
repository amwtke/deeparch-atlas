#!/bin/bash
# 用法: 02-why-now-status-opens.sh <仓库路径> <临时目录> <日志文件>
# 只读: 用 strace -e openat 看 git status --short 打开了工作区里的哪些文件,按文件名分组,并数仓库里被跟踪的 .gitignore 个数。
set -u
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null GIT_CONFIG_NOSYSTEM=1
export LC_ALL=C TZ=Asia/Shanghai
export GIT_AUTHOR_NAME="Demo User" GIT_AUTHOR_EMAIL="demo@example.com"
export GIT_COMMITTER_NAME="Demo User" GIT_COMMITTER_EMAIL="demo@example.com"
note() { printf "# %s\n" "$*" >> "$LOG"; }
cmd()  { printf "\$ %s\n" "$*" >> "$LOG"; eval "$*" >> "$LOG" 2>&1; }
main() {
  exec </dev/null
  [ $# -ge 3 ] || { echo "用法: $0 <仓库路径> <临时目录> <日志文件>" >&2; exit 2; }
  REPO=$(cd "$1" && pwd) || exit 2
  mkdir -p "$2"; SCR=$(cd "$2" && pwd)
  LOG=$(cd "$(dirname "$3")" && pwd)/$(basename "$3"); : > "$LOG"
  T=$SCR/status-trace
  cd "$REPO"
  note "仓库 $REPO; 只读命令,不改仓库"
  cmd "git --version"
  cmd "git status --short | wc -l   # 热身"
  cmd "strace -f -o $T -e trace=openat git status --short | wc -l"
  note "成功的 openat 行: 返回值 >= 0。去掉绝对路径、.git/ 下的路径、带 O_DIRECTORY 的(目录)"
  F="grep -v 'O_DIRECTORY' $T | grep -E 'openat\\(AT_FDCWD, \"[^/]' | grep -v 'openat(AT_FDCWD, \".git/' | grep -vE '= -[0-9]+ '"
  cmd "$F | wc -l"
  note "上面这些路径,按最后一级文件名分组计数"
  cmd "$F | sed -E 's/^[0-9]+ +openat\\(AT_FDCWD, \"([^\"]*)\".*/\\1/' | awk -F/ '{print \$NF}' | sort | uniq -c"
  note "对照: 被跟踪的 .gitignore 文件个数"
  cmd "git ls-files | grep -c '\\.gitignore\$'"
  cmd "rm -f $T"
}
main "$@"
