#!/bin/bash
# 用法: 03-how-commit-graph.sh <仓库路径(只读)> <日志目录> [版本=v7.4-rc1]
# 有没有 commit-graph 文件,数提交 / 列哈希 / 列时间戳 / 列标题各要多久。只读,不动 commit-graph 文件。
set -u
[ $# -ge 2 ] || { echo "用法: $0 <仓库路径(只读)> <日志目录> [版本=v7.4-rc1]" >&2; exit 2; }
REPO=$(cd "$1" && pwd) || exit 2
mkdir -p "$2"; LOGDIR=$(cd "$2" && pwd)
TAG=${3:-v7.4-rc1}

export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null GIT_CONFIG_NOSYSTEM=1
export LC_ALL=C TZ=Asia/Shanghai GIT_OPTIONAL_LOCKS=0
TIMEFORMAT="%R real %U user %S sys"

# 脚本是从标准输入读进来的,所以所有子进程都不能读标准输入
note() { printf '# %s\n' "$*" >> "$LOG"; }
cmd()  { printf '$ %s\n' "$*" >> "$LOG"; eval "$*" >> "$LOG" 2>&1 < /dev/null; }
# timedn N CMD: 先不记日志地热身一次(输出记成一行注释),再记日志地跑 N 次(bash time,每次一行)
timedn() {
  local n=$1 out
  printf '$ %s\n' "$2" >> "$LOG"
  note "uptime: $(uptime)"
  note "热身 1 次(不记时) + 记录 $n 次,每行是 bash time 的 real/user/sys(秒)"
  out=$(eval "$2" 2>&1 < /dev/null | tail -3 | tr '\n' ' ')
  note "热身那次的输出: $out"
  for i in $(seq "$n"); do { time eval "$2" >/dev/null 2>&1 < /dev/null; } 2>> "$LOG"; done
}

main() {
exec </dev/null
LOG="$LOGDIR/H5e-commit-graph-now.log"; : > "$LOG"
cd "$REPO" || exit 2
note "仓库(只读,脚本不改它) $REPO; 版本 $TAG; GIT_OPTIONAL_LOCKS=0。文件缓存是热的。"
cmd "git --version; uname -sr; nproc"
cmd "git rev-parse HEAD; git status --short | wc -l"
cmd "git rev-parse $TAG"
note "===== 1. commit-graph 文件 ====="
cmd "ls -l .git/objects/info/commit-graph"
cmd "ls -l .git/objects/info/"
cmd "ls -l .git/objects/pack/ | tail -5"
cmd "git config --show-origin --get-all core.commitGraph; echo \"exit=\$? (1 = 没设置, 用默认值)\""
note "===== 2. 用 commit-graph(默认): 热身 1 次 + 5 次 ====="
timedn 5 "git rev-list --count $TAG"
timedn 5 "git log --format=%H $TAG | wc -l"
timedn 5 "git log --format=%ct $TAG | wc -l"
timedn 5 "git log --oneline $TAG | wc -l"
note "===== 3. 不用 commit-graph(git -c core.commitGraph=false;文件没动): 热身 1 次 + 3 次 ====="
timedn 3 "git -c core.commitGraph=false rev-list --count $TAG"
timedn 3 "git -c core.commitGraph=false log --format=%H $TAG | wc -l"
timedn 3 "git -c core.commitGraph=false log --format=%ct $TAG | wc -l"
timedn 3 "git -c core.commitGraph=false log --oneline $TAG | wc -l"
note "===== 4. 做完之后再看一眼文件没变 ====="
cmd "ls -l .git/objects/info/commit-graph"
note "===== 5. 手册里的说法(原样;man 的 troff 警告扔掉了) ====="
cmd "man gitformat-commit-graph 2>/dev/null | col -b | sed -n '1,80p'"
}
main
