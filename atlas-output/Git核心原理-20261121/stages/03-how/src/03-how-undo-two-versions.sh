#!/bin/bash
# 用法: 03-how-undo-two-versions.sh <空的工作目录> <日志目录>
# 第二版 add 过、第三版没 add,两处都撤销之后,两个版本各还找不找得回来
set -u
[ $# -eq 2 ] || { echo "用法: $0 <空的工作目录> <日志目录>" >&2; exit 2; }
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

README_TXT='# demo
A tiny repo for looking inside Git.
'
MAIN_V1='#include <stdio.h>

int main(void) {
    printf("hello\n");
    return 0;
}
'
MAIN_V2='#include <stdio.h>

int main(void) {
    printf("hello, git\n");
    return 0;
}
'
MAIN_FEAT='#include <stdio.h>

int main(void) {
    printf("hello, feature\n");
    return 0;
}
'
UTIL_TXT='int add(int a, int b) {
    return a + b;
}
'
# 注意: 上面单引号里的 \n 是两个字符(反斜杠和 n),要原样写进 C 源码,所以用 printf '%s' 而不是 echo -e
wr() { mkdir -p "$(dirname "$1")"; printf '%s' "$2" > "$1"; }

FULL1=5e79627c3727b78a3fa7acf0bb86864026214ae1
FULL2=30dd457270450d83b3a5e1e71daaa237cf80ac44
FULL3=db00dc58003caad875e83c77a4f9917657688cca
T1=2026-11-21T10:00:00+08:00; T2=2026-11-21T10:05:00+08:00; T3=2026-11-21T10:10:00+08:00

# build <目录> <1|2|3> : 静默重建小仓库并核对哈希(3=HEAD 在 feature)
build() {
  local d=$1 st=$2
  (
    set -e
    git init -q -b main "$d"; cd "$d"
    wr README.md "$README_TXT"; wr src/main.c "$MAIN_V1"
    git add README.md src/main.c
    setdate $T1; git commit -q -m 'first commit'
    [ "$(git rev-parse HEAD)" = $FULL1 ] || { echo "哈希不符: 第一次提交 $(git rev-parse HEAD) != $FULL1" >&2; exit 1; }
    if [ $st -ge 2 ]; then
      wr src/main.c "$MAIN_V2"; git add src/main.c
      setdate $T2; git commit -q -m 'second commit'
      [ "$(git rev-parse HEAD)" = $FULL2 ] || { echo "哈希不符: 第二次提交 $(git rev-parse HEAD) != $FULL2" >&2; exit 1; }
    fi
    if [ $st -ge 3 ]; then
      git branch feature; git switch -q feature
      wr src/util.c "$UTIL_TXT"; git add src/util.c
      setdate $T3; git commit -q -m 'add util'
      [ "$(git rev-parse HEAD)" = $FULL3 ] || { echo "哈希不符: 第三次提交 $(git rev-parse HEAD) != $FULL3" >&2; exit 1; }
    fi
  ) < /dev/null || { echo "重建仓库失败或哈希不符,中止: $d" >&2; exit 3; }
}

# 记下四处: HEAD 文件 / 暂存区 / 工作区每个文件的 blob 哈希 / status
STATE_FILES='find . -name .git -prune -o -type f -print | sed "s#^\./##" | sort | while read p; do echo "$p $(git hash-object "$p")"; done'
state() {
  note "--- state: $1 ---"
  cmd "cat .git/HEAD"
  cmd "git ls-files -s"
  cmd "$STATE_FILES"
  cmd "git status --short --branch"
}
# fresh <名字> [基础仓库]: 从准备好的仓库整个复制一份,进去
fresh() { cp -R "${2:-$BASE}" "$WORK/$1"; cd "$WORK/$1"; note "(脚本把准备好的小仓库整个 cp -R 成 $1 ,站在 $(cut -d/ -f3- .git/HEAD))"; }

main() {
exec </dev/null
LOG="$LOGDIR/H3i-undo-two-versions.log"; : > "$LOG"

# ---- 静默准备(和 03-how-switch-cases.sh 相同的小仓库) ----
BASE="$WORK/base"
build "$BASE" 3
(
  set -e; cd "$BASE"
  wr src/main.c "$MAIN_FEAT"; git add src/main.c
  setdate 2026-11-21T10:12:00+08:00; git commit -q -m 'feature edits main.c'
  git switch -q main
) < /dev/null || { echo "准备 feature 上的额外提交失败" >&2; exit 3; }

cd "$BASE"
note "脚本静默准备了小仓库(已核对前三个提交的哈希),并在 feature 上再提交了一次 'feature edits main.c'(10:12),最后站在 main"
note "下面从这个仓库整个 cp -R 出一份新的开始"
cmd "git log --oneline --graph --all"

objs() {
  cmd "git count-objects -v | head -2"
  cmd "find .git/objects -type f | grep -v '/pack/\|/info/' | sort | wc -l"
}

note "===== case T: 第二版 add,第三版不 add,然后两处都撤销 ====="
fresh caseT
note "--- 起点 ---"
objs
cmd "git ls-files -s src/main.c"
cmd "git hash-object src/main.c"
note "--- 第二版: 追加 '// local edit' 并 add ---"
cmd "printf '// local edit\n' >> src/main.c"
cmd "git hash-object src/main.c"
cmd "git add src/main.c"
cmd 'git cat-file -t 32a29cb; echo "exit=$?"'
objs
cmd "git status --short"
note "--- 第三版: 再追加 '// third version',不 add ---"
cmd "printf '// third version\n' >> src/main.c"
cmd "git hash-object src/main.c"
V3=$(git hash-object src/main.c)
note "第三版的完整哈希(脚本取自上一条命令的输出): $V3"
cmd "git cat-file -t $V3; echo \"exit=\$?\""
objs
cmd "git status --short"
cmd "git ls-files -s src/main.c"
cmd "tail -3 src/main.c"
note "--- 两处都撤销 ---"
cmd 'git restore --staged --worktree src/main.c; echo "exit=$?"'
cmd 'git status --short; echo "(status end)"'
cmd "git ls-files -s src/main.c"
cmd "git hash-object src/main.c"
cmd "tail -2 src/main.c"
note "--- 找两个版本 ---"
cmd 'git cat-file -t 32a29cb; echo "exit=$?"'
cmd "git cat-file -p 32a29cb | tail -2"
cmd "git cat-file -t $V3; echo \"exit=\$?\""
objs
cmd 'git fsck --unreachable; echo "exit=$?"'
cmd "grep -rl 'third version' . ; echo \"exit=\$?\""
cmd "grep -rl 'local edit' . ; echo \"exit=\$?\""
}
main "$@"
