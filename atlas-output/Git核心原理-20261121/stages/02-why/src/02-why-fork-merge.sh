#!/bin/bash
# 用法: 02-why-fork-merge.sh <空的工作目录> <日志目录>
# 实验 D: 两个人互不通气各自提交,合并冲突时 index 里有三项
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

# build <目录> <1|2|3> [第一版 main.c 的内容]
# 静默重建小仓库: 1=到第一次提交, 2=到第二次提交(只有 main), 3=到第三次提交(HEAD 在 feature)
# 第一版 main.c 是默认内容时,每次提交后核对哈希,不符就中止
build() {
  local d=$1 st=$2 v1=${3-$MAIN_V1} chk=1
  [ "$v1" = "$MAIN_V1" ] || chk=0
  (
    set -e
    git init -q -b main "$d"; cd "$d"
    wr README.md "$README_TXT"; wr src/main.c "$v1"
    git add README.md src/main.c
    setdate $T1; git commit -q -m 'first commit'
    [ $chk = 0 ] || [ "$(git rev-parse HEAD)" = $FULL1 ] || { echo "哈希不符: 第一次提交 $(git rev-parse HEAD) != $FULL1" >&2; exit 1; }
    if [ $st -ge 2 ]; then
      wr src/main.c "$MAIN_V2"; git add src/main.c
      setdate $T2; git commit -q -m 'second commit'
      [ $chk = 0 ] || [ "$(git rev-parse HEAD)" = $FULL2 ] || { echo "哈希不符: 第二次提交 $(git rev-parse HEAD) != $FULL2" >&2; exit 1; }
    fi
    if [ $st -ge 3 ]; then
      git branch feature; git switch -q feature
      wr src/util.c "$UTIL_TXT"; git add src/util.c
      setdate $T3; git commit -q -m 'add util'
      [ $chk = 0 ] || [ "$(git rev-parse HEAD)" = $FULL3 ] || { echo "哈希不符: 第三次提交 $(git rev-parse HEAD) != $FULL3" >&2; exit 1; }
    fi
  ) < /dev/null || { echo "重建仓库失败或哈希不符,中止: $d" >&2; exit 3; }
}
# 第一次提交已做、src/main.c 改成第二版并 git add、第二次提交还没做
precommit() { ( set -e; cd "$1"; wr src/main.c "$MAIN_V2"; git add src/main.c ) < /dev/null || { echo "失败" >&2; exit 3; }; }

LOG="$LOGDIR/W4e-fork-merge.log"; : > "$LOG"
build "$WORK/base" 2
cd "$WORK"
note "脚本静默在 base 里建好 main 分支上的两次提交(已核对哈希,没有 feature 分支)"
inr() { local d=$1; shift; cmd "(cd $d && $*)"; }
CD="GIT_AUTHOR_DATE=%s GIT_COMMITTER_DATE=%s"
dt() { printf 'GIT_AUTHOR_DATE=%s GIT_COMMITTER_DATE=%s' "$1" "$1"; }

note "===== 1. 同一个起点,复制成 alice 和 bob ====="
inr base "git log --oneline; git branch"
cmd "cp -R base alice; cp -R base bob"
note "===== 2. 各改一行,各自提交,互不通气 ====="
cmd "sed -i 's/hello, git/hello, alice/' alice/src/main.c; sed -i 's/hello, git/hello, bob/' bob/src/main.c"
inr alice "git diff"
inr bob "git diff"
inr alice "git add src/main.c; $(dt 2026-11-21T10:20:00+08:00) git commit -q -m 'alice change'"
inr bob "git add src/main.c; $(dt 2026-11-21T10:21:00+08:00) git commit -q -m 'bob change'"
inr alice "git log --oneline"
inr bob "git log --oneline"
note "===== 3. bob 把 alice 的 main 取过来 ====="
inr bob "git fetch -q ../alice main:refs/remotes/alice/main"
inr bob "git log --oneline --graph --all"
inr bob "git merge-base main alice/main"
inr bob "git branch -a"
inr bob "find .git/refs -type f | sort"
note "===== 4. 合并 ====="
inr bob "git merge alice/main; echo \"exit=\$?\""
inr bob "git ls-files -s"
for h in $(cd bob && git ls-files -s src/main.c | awk '{print $2}'); do
  note "下一条里的哈希,来自上面 git ls-files -s 里 src/main.c 的一行"
  inr bob "git cat-file -p $h"
done
inr bob "git status --short"
inr bob "cat src/main.c"
inr bob "cat .git/MERGE_HEAD"
note "===== 5. 解决冲突 ====="
note "脚本把 bob/src/main.c 写成解决后的版本(第二版,printf 那一行改成 hello, alice and bob),下面的 cat 是真实命令"
wr bob/src/main.c "${MAIN_V2/hello, git/hello, alice and bob}"
inr bob "cat src/main.c"
inr bob "git add src/main.c; git ls-files -s"
inr bob "$(dt 2026-11-21T10:25:00+08:00) git commit -q -m 'merge alice'"
inr bob "git cat-file -p HEAD"
inr bob "git log --oneline --graph"
