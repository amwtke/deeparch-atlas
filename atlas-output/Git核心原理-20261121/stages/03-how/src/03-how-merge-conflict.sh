#!/bin/bash
# 用法: 03-how-merge-conflict.sh <空的工作目录> <日志目录>
# 两边改了同一行: index 三项、MERGE_HEAD、三条出路
set -u
main() {
exec </dev/null
[ $# -eq 2 ] || { echo "用法: 03-how-merge-conflict.sh <空的工作目录> <日志目录>" >&2; exit 2; }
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
LOG="$LOGDIR/H4d-merge-conflict.log"; : > "$LOG"
build "$WORK/repo"
cd "$WORK/repo"
note "脚本静默建好起点仓库(main 上一个提交 base,三个文件)"
startlog
note "===== 1. topic 和 main 都改 story.txt 第 5 行 ====="
cmd "git switch -q -c topic"
cmd "sed -i '5s/.*/line 5 (topic)/' story.txt; git add story.txt"
cmd "$(dt $T1) git commit -q -m 'topic: line 5'"
cmd "git switch -q main"
cmd "sed -i '5s/.*/line 5 (main)/' story.txt; git add story.txt"
cmd "$(dt $T2) git commit -q -m 'main: line 5'"
cmd "git log --oneline --graph --all"
mkmark
note "===== 2. 合并,冲突 ====="
cmd 'git merge --no-edit topic; echo "exit=$?"'
cmd "git status --short"
cmd "git ls-files -s"
cmd "git ls-files -u"
for h in $(git ls-files -u | awk '{print $2}'); do
  note "下一条里的哈希,来自上面 git ls-files -u 的一行"
  cmd "git cat-file -p $h | sed -n '5p'"
done
cmd "sed -n '1,14p' story.txt"
cmd "ls .git | sort"
cmd "cat .git/MERGE_HEAD"
cmd "cat .git/MERGE_MSG"
note "自标记以来新建的对象(冲突状态下)"
newobjs ../marker
cmd "git diff --name-only --diff-filter=U"
note "===== 3. 出路 1: 放弃合并 ====="
cmd 'git merge --abort; echo "exit=$?"'
cmd 'git status --short; echo "exit=$?"'
cmd "git ls-files -s"
cmd 'ls .git/MERGE_HEAD; echo "exit=$?"'
note "===== 4. 出路 2: 解决后提交 ====="
note "脚本静默重做一次同样的合并(冲突),并把冲突状态的仓库整个复制到 ../repo3 留给出路 3"
git merge --no-edit topic > /dev/null 2>&1 < /dev/null
cp -R "$WORK/repo" "$WORK/repo3"
cmd "git ls-files -u | wc -l"
note "脚本把 story.txt 第 5 行写成 line 5 (main and topic),下面的 sed 是真实命令"
cmd "sed -i '5s/.*/line 5 (main and topic)/' story.txt"
cmd "git add story.txt"
cmd "git ls-files -s"
cmd "$(dt $T12) git commit -q -m 'merge topic'"
cmd "git cat-file -p HEAD"
cmd "git log --oneline --graph --all"
note "自第一个标记以来新建的对象: 哈希 类型 大小(字节)"
newobjs ../marker
note "===== 5. 出路 3: 在冲突状态的副本(../repo3)里选 theirs ====="
cd "$WORK/repo3"
cmd "git ls-files -s story.txt"
cmd "git checkout --theirs story.txt"
cmd "sed -n '5p' story.txt"
cmd "git ls-files -s story.txt"
cmd "git status --short"
cmd "git add story.txt"
cmd "git ls-files -s story.txt"
cmd "git status --short"
}
main "$@"
