#!/bin/bash
# 用法: 02-why-big-commit.sh <仓库路径> <临时目录> <日志目录> <02-index-ext.py 的路径> [要改的文件=drivers/net/e1000/e1000_main.c] [起点版本=v2.6.12-rc2]
# 在大仓库里改一行并 add / commit,5 轮,每轮计时;第 1 轮详细记录新增对象和 cache tree 失效。
set -u
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null GIT_CONFIG_NOSYSTEM=1
export LC_ALL=C TZ=Asia/Shanghai
export GIT_AUTHOR_NAME="Demo User" GIT_AUTHOR_EMAIL="demo@example.com"
export GIT_COMMITTER_NAME="Demo User" GIT_COMMITTER_EMAIL="demo@example.com"
TIMEFORMAT="%R real %U user %S sys"
note() { printf "# %s\n" "$*" >> "$LOG"; }
cmd()  { printf "\$ %s\n" "$*" >> "$LOG"; eval "$*" >> "$LOG" 2>&1; }
# timed N CMD: 先不记日志地热身一次,再记日志地跑 5 次(bash time,每次一行)
timed() {
  printf "\$ %s\n" "$1" >> "$LOG"
  note "uptime: $(uptime)"
  note "热身 1 次(不记) + 记录 5 次,每行是 bash time 的 real/user/sys(秒)"
  eval "$1" >/dev/null 2>&1
  for i in 1 2 3 4 5; do { time eval "$1" >/dev/null 2>&1; } 2>> "$LOG"; done
}
# timed_once CMD: 只跑一次并计时,命令输出照常记入日志
timed_once() {
  printf "\$ %s\n" "$1" >> "$LOG"
  note "uptime: $(uptime)"
  { time eval "$1" >> "$LOG" 2>&1; } 2>> "$LOG"
}
[ $# -ge 4 ] || { echo "用法: $0 <仓库路径> <临时目录> <日志目录> <02-index-ext.py 的路径> [要改的文件] [起点版本]" >&2; exit 2; }
REPO=$(cd "$1" && pwd) || exit 2
mkdir -p "$2" "$3"; SCR=$(cd "$2" && pwd); LOGDIR=$(cd "$3" && pwd)
PARSER=$(cd "$(dirname "$4")" && pwd)/$(basename "$4")
FILE=${5:-drivers/net/e1000/e1000_main.c}
REV=${6:-v2.6.12-rc2}
LOG="$LOGDIR/W5b-commit-2005.log"; : > "$LOG"
cd "$REPO"
note "仓库 $REPO, 起点 $REV, 要改的文件 $FILE"
note "说明: 文件缓存是热的;add 和 commit 各只计时一次(每一轮一次,共 5 轮)。"
cmd "git --version; uname -sr"

note "===== 1. 改之前 ====="
if git rev-parse -q --verify refs/heads/work-commit >/dev/null; then cmd "git switch -q work-commit"; else cmd "git checkout -q -b work-commit $REV"; fi
cmd "git status --short | wc -l"
cmd "git count-objects -v"
cmd "python3 $PARSER --summary .git/index"
note "一整棵树里的对象: ls-tree -r -t 列出所有文件(blob)和所有子目录(tree),不含根 tree 自己,所以 tree 数要再加 1"
cmd "git ls-tree -r -t HEAD | awk '{print \$2}' | sort | uniq -c"

round() {  # $1 = 第几轮, $2 = 日志详细程度 (full / brief)
  N=$1; MODE=$2
  MARK="$SCR/marker$N"; : > "$MARK"; sleep 0.05
  if [ "$N" = 1 ]; then LINE='/* one-line change */'; else LINE="/* one-line change $N */"; fi
  DATE="2026-11-21T11:0$((N-1)):00+08:00"
  if [ "$MODE" = full ]; then
    note "===== 第 $N 轮(详细) ====="
    note "标记文件 $MARK 已创建;脚本往 $FILE 末尾追加一行: $LINE"
  else
    note "===== 第 $N 轮(简略: 只记两个计时和新增松散对象的个数) ====="
  fi
  printf '%s\n' "$LINE" >> "$FILE"
  note "uptime: $(uptime)"
  printf '$ git add %s\n' "$FILE" >> "$LOG"
  { time git add "$FILE" >> "$LOG" 2>&1; } 2>> "$LOG"
  if [ "$MODE" = full ]; then
    cmd "git count-objects -v"
    cmd "python3 $PARSER --summary .git/index"
    cmd "find .git/objects -type f -newer $MARK | wc -l"
  else
    cmd "find .git/objects -type f -newer $MARK | wc -l    # 新增松散对象个数(git add 之后)"
  fi
  note "uptime: $(uptime)"
  printf '$ GIT_AUTHOR_DATE=%s GIT_COMMITTER_DATE=%s git commit -q -m '"'one-line change'"'\n' "$DATE" "$DATE" >> "$LOG"
  { time GIT_AUTHOR_DATE=$DATE GIT_COMMITTER_DATE=$DATE git commit -q -m 'one-line change' >> "$LOG" 2>&1; } 2>> "$LOG"
  if [ "$MODE" = full ]; then
    cmd "git count-objects -v"
    note "自标记文件之后新建的所有松散对象: 哈希 类型 大小(字节)"
    cmd "find .git/objects -type f -newer $MARK | sed -E 's#^\\.git/objects/([0-9a-f]{2})/#\\1#' | sort | while read h; do echo \"\$h \$(git cat-file -t \$h) \$(git cat-file -s \$h)\"; done"
    cmd "find .git/objects -type f -newer $MARK | wc -l"
    cmd "python3 $PARSER --summary .git/index"
    cmd "git diff-tree -r --name-status HEAD~1 HEAD"
  else
    cmd "find .git/objects -type f -newer $MARK | wc -l    # 新增松散对象个数(commit 之后,自本轮标记起累计)"
  fi
  rm -f "$MARK"
}
round 1 full
for n in 2 3 4 5; do round $n brief; done

note "===== 全部 5 轮之后 ====="
cmd "git count-objects -v"
cmd "git log --oneline $REV..HEAD"
cmd "git status --short | wc -l"
