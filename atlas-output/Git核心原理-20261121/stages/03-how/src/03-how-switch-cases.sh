#!/bin/bash
# 用法: 03-how-switch-cases.sh <空的工作目录> <日志目录>
# 切换分支时,Git 对每条路径做了什么: 七种日常情形,每种都记下 HEAD / 暂存区 / 工作区 / status 四处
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
LOG="$LOGDIR/H3c-switch-cases.log"; : > "$LOG"

# ---- 静默准备 ----
BASE="$WORK/base"
build "$BASE" 3
(
  set -e; cd "$BASE"
  wr src/main.c "$MAIN_FEAT"; git add src/main.c
  setdate 2026-11-21T10:12:00+08:00; git commit -q -m 'feature edits main.c'
  git switch -q main
) < /dev/null || { echo "准备 feature 上的额外提交失败" >&2; exit 3; }
# 5b 专用: 在 feature 上再加 docs/guide.md
BASE5B="$WORK/base5b"
cp -R "$BASE" "$BASE5B"
(
  set -e; cd "$BASE5B"
  git switch -q feature
  wr docs/guide.md '# guide
'
  git add docs/guide.md
  setdate 2026-11-21T10:20:00+08:00; git commit -q -m 'add docs/guide.md'
) < /dev/null || { echo "准备 5b 仓库失败" >&2; exit 3; }

cd "$BASE"
note "脚本静默准备了小仓库(已核对前三个提交的哈希),并在 feature 上再提交了一次 'feature edits main.c'(10:12),最后站在 main"
note "下面每个情形都从这个仓库整个 cp -R 出一份新的开始(5b 用另一份,feature 上多一个 docs/guide.md 的提交)"
cmd "git log --oneline --graph --all"
cmd "git diff --name-status main feature"

note "===== case 1: 工作区干净,git switch feature ====="
fresh case1
state before
cmd 'git switch feature; echo "exit=$?"'
state after

note "===== case 2a: README.md(两个分支上相同)有未暂存的修改,git switch feature ====="
fresh case2a
cmd "printf 'local note\n' >> README.md"
state before
cmd 'git switch feature; echo "exit=$?"'
state after

note "===== case 2b: README.md(两个分支上相同)的修改已 git add,git switch feature ====="
fresh case2b
cmd "printf 'local note\n' >> README.md"
cmd "git add README.md"
state before
cmd 'git switch feature; echo "exit=$?"'
state after

note "===== case 3a: src/main.c(两个分支上不同)有未暂存的修改,git switch feature ====="
fresh case3a
cmd "printf '// local edit\n' >> src/main.c"
state before
cmd 'git switch feature; echo "exit=$?"'
state after

note "===== case 3b: src/main.c(两个分支上不同)的修改已 git add,git switch feature ====="
fresh case3b
cmd "printf '// local edit\n' >> src/main.c"
cmd "git add src/main.c"
state before
cmd 'git switch feature; echo "exit=$?"'
state after

note "===== case 4a: 无关的未跟踪文件 notes.txt,git switch feature ====="
fresh case4a
cmd "printf 'my notes\n' > notes.txt"
state before
cmd 'git switch feature; echo "exit=$?"'
state after

note "===== case 4b: 未跟踪文件 src/util.c(内容和 feature 上的不同),目标分支有这条路径,git switch feature ====="
fresh case4b
cmd "printf 'int untracked(void);\n' > src/util.c"
state before
cmd 'git switch feature; echo "exit=$?"'
state after

note "===== case 5a: 从 feature 切回 main,src/util.c 应该消失 ====="
fresh case5a
cmd "git switch -q feature"
state before
cmd "ls -R src"
cmd 'git switch main; echo "exit=$?"'
cmd "ls -R src; echo \"exit=\$?\""
state after

note "===== case 5b: feature 上有 docs/guide.md(新目录),从 feature 切回 main ====="
fresh case5b "$BASE5B"
cmd "git log --oneline --graph --all"
state before
cmd 'ls -d docs; echo "exit=$?"'
cmd 'git switch main; echo "exit=$?"'
cmd 'ls -d docs; echo "exit=$?"'
state after

note "===== case 6: 切到一个提交(不是分支),在那里提交,再离开 ====="
fresh case6
state before
cmd "git switch --detach $FULL1; echo \"exit=\$?\""
state detached
cmd "printf 'detached line\n' >> README.md"
cmd "git add README.md"
cmd "GIT_AUTHOR_DATE=2026-11-21T10:40:00+08:00 GIT_COMMITTER_DATE=2026-11-21T10:40:00+08:00 git commit -q -m 'detached commit'; echo \"exit=\$?\""
cmd "git log --oneline -2"
cmd "find .git/refs -type f | sort"
cmd "cat .git/HEAD"
cmd 'git switch main; echo "exit=$?"'
state after
cmd "git log --oneline --all"
cmd 'git fsck --no-progress; echo "exit=$?"'
cmd 'git fsck --no-progress --no-reflogs; echo "exit=$?"'

note "===== case 7a: src/main.c 被写成乱码(未 add),git restore src/main.c ====="
fresh case7a
cmd "printf 'garbage\n' > src/main.c"
state before
cmd 'git restore src/main.c; echo "exit=$?"'
state after

note "===== case 7b: 同样的乱码,git restore --source=<第一个提交> src/main.c ====="
fresh case7b
cmd "printf 'garbage\n' > src/main.c"
state before
cmd "git restore --source=$FULL1 src/main.c; echo \"exit=\$?\""
state after

note "===== case 7c: 同样的乱码,git checkout <第一个提交> -- src/main.c ====="
fresh case7c
cmd "printf 'garbage\n' > src/main.c"
state before
cmd "git checkout $FULL1 -- src/main.c; echo \"exit=\$?\""
state after
}
main "$@"
