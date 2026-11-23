#!/bin/bash
# 用法: 03-how-prune-age.sh <空的工作目录> <日志目录>
# 实验 H5b: 没人指着的对象按修改时间删,重新 add 同样的内容会重置时间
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

MAIN_V3='#include <stdio.h>

int main(void) {
    printf("hello, git v3\n");
    return 0;
}
'
MAIN_V4='#include <stdio.h>

int main(void) {
    printf("hello, git v4\n");
    return 0;
}
'
H3=0d38494c7768d6b834a788de4ce59b715b0c6aee

main() {
exec </dev/null
LOG="$LOGDIR/H5b-prune-age.log"; : > "$LOG"
build "$WORK/demo" 3
cd "$WORK/demo"
note "脚本静默重建了 3 次提交的小仓库(已核对三个提交的哈希),HEAD 在 feature。git 默认设置"
cmd "git --version"
note "===== 1. 造三个没人指着的 blob ====="
printf 'old object\n'       > "$WORK/s-old.txt"
printf 'fresh object\n'     > "$WORK/s-fresh.txt"
printf 'refreshed object\n' > "$WORK/s-refreshed.txt"
note "脚本在仓库外写了三个临时文件 $WORK/s-old.txt s-fresh.txt s-refreshed.txt,内容分别是 'old object' 'fresh object' 'refreshed object' 加换行"
OLD=$(git hash-object "$WORK/s-old.txt"); FRESH=$(git hash-object "$WORK/s-fresh.txt"); REF=$(git hash-object "$WORK/s-refreshed.txt")
OF=".git/objects/${OLD:0:2}/${OLD:2}"; FF=".git/objects/${FRESH:0:2}/${FRESH:2}"; RF=".git/objects/${REF:0:2}/${REF:2}"
cmd "date '+%F %T %z'"
cmd "git hash-object -w $WORK/s-old.txt"
cmd "git hash-object -w $WORK/s-fresh.txt"
cmd "git hash-object -w $WORK/s-refreshed.txt"
cmd "git count-objects -v"
note "===== 2. 改对象文件的修改时间: old 和 refreshed 改成三周前, fresh 不动 ====="
cmd "touch -d '3 weeks ago' $OF"
cmd "touch -d '3 weeks ago' $RF"
cmd "stat -c '%n %y' $OF $FF $RF"
note "上面三行依次是 old / fresh / refreshed"
note "===== 3. 把 refreshed 的内容重新 add 一次再撤销(之后没有任何东西指着它) ====="
cmd "date '+%F %T %z'"
cmd "printf 'refreshed object\\n' > tmp-refreshed.txt"
cmd "git add tmp-refreshed.txt"
cmd "git rm -q --cached tmp-refreshed.txt"
cmd "rm tmp-refreshed.txt"
cmd "git status --short; echo \"exit=\$?\""
cmd "stat -c '%n %y' $OF $FF $RF"
note "上面三行依次是 old / fresh / refreshed"
cmd "git fsck --no-progress; echo \"exit=\$?\""
note "===== 4. 备份这个状态给后面的 git gc 用(cp -a 保留修改时间) ====="
cd "$WORK"
cmd "cp -a demo demo-gc"
cmd "stat -c '%n %y' demo-gc/$OF demo-gc/$FF demo-gc/$RF"
cd "$WORK/demo"
note "===== 5. git prune --expire=2.weeks.ago -v ====="
cmd "git prune --expire=2.weeks.ago -v; echo \"exit=\$?\""
note "依次: old / fresh / refreshed"
cmd "git cat-file -t $OLD; echo \"exit=\$?\""
cmd "git cat-file -t $FRESH; echo \"exit=\$?\""
cmd "git cat-file -t $REF; echo \"exit=\$?\""
cmd "find .git/objects -type f | sort"
cmd "git fsck --no-progress; echo \"exit=\$?\""

note "===== 6. 备份副本里跑默认的 git gc ====="
cd "$WORK/demo-gc"
cmd "git gc; echo \"exit=\$?\""
note "依次: old / fresh / refreshed"
cmd "git cat-file -t $OLD; echo \"exit=\$?\""
cmd "git cat-file -t $FRESH; echo \"exit=\$?\""
cmd "git cat-file -t $REF; echo \"exit=\$?\""
cmd "find .git/objects -type f | sort"
cmd "ls -l .git/objects/pack/"
cmd "git count-objects -v"
cmd "git fsck --no-progress; echo \"exit=\$?\""
note "每个 pack 里这三个对象的 verify-pack 行(old=${OLD:0:7} fresh=${FRESH:0:7} refreshed=${REF:0:7})"
cmd "for i in .git/objects/pack/*.idx; do echo \"== \$i\"; git verify-pack -v \"\$i\" | grep -E '^(${OLD}|${FRESH}|${REF}) '; done"

note "===== 7. 手册里的说法(原样) ====="
cd "$WORK/demo"
cmd "man git-gc 2>/dev/null | col -b | grep -n -i -B2 -A6 'pruneExpire\\|prune=<date>\\|2 weeks'"
cmd "man git-prune 2>/dev/null | col -b | sed -n '1,40p'"
}
main
