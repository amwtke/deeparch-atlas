#!/bin/bash
# 用法: 03-how-rebase.sh <空的工作目录> <日志目录>
# rebase 简述: 新提交、旧提交仍在对象库
set -u
main() {
exec </dev/null
[ $# -eq 2 ] || { echo "用法: 03-how-rebase.sh <空的工作目录> <日志目录>" >&2; exit 2; }
WORK=$(cd "$1" && pwd) || exit 2
mkdir -p "$2"; LOGDIR=$(cd "$2" && pwd)
[ -z "$(ls -A "$WORK")" ] || { echo "工作目录不是空的: $WORK" >&2; exit 2; }
if git -C "$WORK" rev-parse --git-dir >/dev/null 2>&1; then
  echo "工作目录在某个 git 仓库里,退出: $WORK" >&2; exit 2
fi

export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null GIT_CONFIG_NOSYSTEM=1
export LC_ALL=C TZ=Asia/Shanghai
export GIT_AUTHOR_NAME="Demo User" GIT_AUTHOR_EMAIL="demo@example.com"
export GIT_COMMITTER_NAME="Demo User" GIT_COMMITTER_EMAIL="demo@example.com"

# 脚本是从标准输入读进来的,所以所有子进程都不能读标准输入
note() { printf '# %s\n' "$*" >> "$LOG"; }
cmd()  { printf '$ %s\n' "$*" >> "$LOG"; eval "$*" >> "$LOG" 2>&1 < /dev/null; }
setdate() { export GIT_AUTHOR_DATE="$1" GIT_COMMITTER_DATE="$1"; }
dt() { printf 'GIT_AUTHOR_DATE=%s GIT_COMMITTER_DATE=%s' "$1" "$1"; }
wr() { mkdir -p "$(dirname "$1")"; printf '%s' "$2" > "$1"; }

T0=2026-11-21T15:00:00+08:00; T1=2026-11-21T15:05:00+08:00; T2=2026-11-21T15:06:00+08:00
T3=2026-11-21T15:07:00+08:00; T10=2026-11-21T15:10:00+08:00; T12=2026-11-21T15:12:00+08:00
T20=2026-11-21T15:20:00+08:00

# 起点仓库: main 上一个提交 base,story.txt(10 行)、a.txt、b.txt
build() {
  local d=$1
  (
    set -e
    git init -q -b main "$d"; cd "$d"
    for i in 1 2 3 4 5 6 7 8 9 10; do echo "line $i"; done > story.txt
    printf 'alpha\n' > a.txt; printf 'beta\n' > b.txt
    git add story.txt a.txt b.txt
    setdate $T0; git commit -q -m 'base'
  ) < /dev/null || { echo "重建仓库失败,中止: $d" >&2; exit 3; }
}
startlog() { cmd "git log --oneline --graph --all"; cmd "git ls-files"; }
objs() { cmd "git count-objects -v | head -1"; }
LISTCMD() { echo "find .git/objects -type f -newer $1 | sed -E 's#^\\.git/objects/([0-9a-f]{2})/#\\1#' | sort | while read h; do echo \"\$h \$(git cat-file -t \$h) \$(git cat-file -s \$h)\"; done"; }
newobjs() { cmd "$(LISTCMD "$1")"; cmd "find .git/objects -type f -newer $1 | wc -l"; }
mkmark() { MARK="$WORK/marker"; : > "$MARK"; sleep 0.1; note "脚本在仓库外建了标记文件 ../marker;下面'自标记以来新建的对象文件'都是相对它"; }
LOG="$LOGDIR/H4f-rebase.log"; : > "$LOG"
build "$WORK/repo"
cd "$WORK/repo"
note "脚本静默建好起点仓库(main 上一个提交 base,三个文件)"
startlog
note "===== 1. topic 两个提交,main 一个提交 ====="
cmd "git switch -q -c topic"
cmd "printf 'alpha 2\n' > a.txt; git add a.txt"
cmd "$(dt $T1) git commit -q -m 'topic 1'"
cmd "sed -i '2s/.*/line 2 (topic)/' story.txt; git add story.txt"
cmd "$(dt $T2) git commit -q -m 'topic 2'"
cmd "git switch -q main"
cmd "printf 'beta 2\n' > b.txt; git add b.txt"
cmd "$(dt $T3) git commit -q -m 'main 1'"
cmd "git log --oneline --graph --all"
note "topic 上两个提交的短哈希、tree 名、标题"
cmd "git log --format='%h %T %s' main..topic"
objs
note "===== 2. rebase ====="
cmd "git switch -q topic"
cmd "GIT_COMMITTER_DATE=$T20 git rebase main; echo \"exit=\$?\""
note "===== 3. rebase 之后 ====="
cmd "git log --oneline --graph --all"
cmd "git log --format='%h %T %an %ad %cd %s' --date=iso main..topic"
cmd "git cat-file -p topic~1 | sed -n '1,4p'"
cmd "cat .git/ORIG_HEAD"
cmd "git reflog -6"
objs
cmd 'git fsck --no-progress; echo "exit=$?"'
cmd 'git fsck --no-progress --no-reflogs; echo "exit=$?"'
}
main "$@"
