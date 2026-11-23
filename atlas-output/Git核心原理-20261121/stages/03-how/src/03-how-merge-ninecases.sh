#!/bin/bash
# 用法: 03-how-merge-ninecases.sh <空的工作目录> <日志目录>
# 一次合并里九种逐文件情形
set -u
main() {
exec </dev/null
[ $# -eq 2 ] || { echo "用法: 03-how-merge-ninecases.sh <空的工作目录> <日志目录>" >&2; exit 2; }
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
LOG="$LOGDIR/H4e-merge-ninecases.log"; : > "$LOG"
(
  set -e
  git init -q -b main "$WORK/repo"; cd "$WORK/repo"
  for n in 1 2 3 4 5 6 7; do printf 'f%s base\n' $n > f$n; done
  git add -A; setdate $T0; git commit -q -m 'base'
) < /dev/null || { echo "重建仓库失败,中止" >&2; exit 3; }
cd "$WORK/repo"
note "脚本静默建好仓库(main 上一个提交 base,f1~f7 各一行 'fN base')"
cmd "git log --oneline --graph --all"
cmd "git ls-files"
note "===== 1. theirs 分支的改动 ====="
cmd "git switch -q -c theirs"
cmd "printf 'f3 theirs\n' > f3; printf 'f4 same\n' > f4; printf 'f5 theirs\n' > f5; printf 'f7 theirs\n' > f7; printf 'f8 theirs\n' > f8; printf 'f9 same\n' > f9; git add -A"
cmd "$(dt $T1) git commit -q -m 'theirs'"
note "===== 2. ours(main)的改动 ====="
cmd "git switch -q main"
cmd "printf 'f2 ours\n' > f2; printf 'f4 same\n' > f4; printf 'f5 ours\n' > f5; git rm -q f6 f7; printf 'f9 same\n' > f9; git add -A"
cmd "$(dt $T2) git commit -q -m 'ours'"
cmd "git log --oneline --graph --all"
note "===== 3. 合并之前: 每个文件在 base(main~1)、ours(main)、theirs 里的 blob 名(- 表示不存在) ====="
cmd 'printf "%-4s %-40s %-40s %-40s\n" file base ours theirs; for f in f1 f2 f3 f4 f5 f6 f7 f8 f9; do b=$(git rev-parse -q --verify main~1:$f || echo -); o=$(git rev-parse -q --verify main:$f || echo -); t=$(git rev-parse -q --verify theirs:$f || echo -); printf "%-4s %-40s %-40s %-40s\n" $f $b $o $t; done'
note "===== 4. 合并 ====="
cmd "$(dt $T10) git merge --no-edit theirs; echo \"exit=\$?\""
cmd "git status --short"
cmd "git ls-files -s"
cmd "ls"
note "===== 5. 逐个文件: 文件 | index 里的 stage:短哈希 | 工作区里有没有 | 工作区文件第一行 ====="
cmd 'for f in f1 f2 f3 f4 f5 f6 f7 f8 f9; do st=$(git ls-files -s -- $f | awk "{printf \"%s:%s \", \$3, substr(\$2,1,7)}"); if [ -e $f ]; then ex=yes; l1=$(head -n1 $f); else ex=no; l1=-; fi; printf "%s | %s | %s | %s\n" $f "${st:--}" $ex "$l1"; done'
}
main "$@"
