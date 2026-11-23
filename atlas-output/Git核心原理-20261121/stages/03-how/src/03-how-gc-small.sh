#!/bin/bash
# 用法: 03-how-gc-small.sh <空的工作目录> <日志目录>
# 实验 H5a: 小仓库里 git gc 做了什么、没人指着的 blob 去了哪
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
LOG="$LOGDIR/H5a-gc-small.log"; : > "$LOG"
build "$WORK/demo" 3
cd "$WORK/demo"
note "脚本静默重建了 3 次提交的小仓库(已核对三个提交的哈希),HEAD 在 feature。git 默认设置(没有任何配置文件)"
cmd "git --version"
note "===== 1. 起点: 13 个松散对象,再造一个没人指着的对象 ====="
cmd "git log --oneline"
cmd "git count-objects -v"
printf '%s' "$MAIN_V3" > "$WORK/scratch-v3.c"
note "脚本在仓库外写了第三版 main.c 的临时文件 $WORK/scratch-v3.c(printf 行是 hello, git v3)"
[ "$(git hash-object "$WORK/scratch-v3.c")" = $H3 ] || { echo "第三版 blob 的哈希不是 $H3" >&2; exit 3; }
cmd "git hash-object -w $WORK/scratch-v3.c"
cmd "git count-objects -v"
cmd "find .git/objects -type f | sort"
cmd "git fsck --no-progress; echo \"exit=\$?\""

note "===== 2. 默认的 git gc ====="
cmd "git gc; echo \"exit=\$?\""
cmd "git count-objects -v"
cmd "find .git/objects -type f | sort"
cmd "ls -l .git/objects/pack/"
cmd "git fsck --no-progress; echo \"exit=\$?\""
note "对 .git/objects/pack/ 里每个 .idx 做 verify-pack -v(完整输出),先列出哪些 pack 带 .mtimes"
cmd "ls .git/objects/pack/*.mtimes 2>&1; echo \"exit=\$?\""
cmd 'for i in .git/objects/pack/*.idx; do echo "== $i"; git verify-pack -v "$i"; done'
cmd "cat .git/packed-refs 2>&1; echo \"exit=\$?\""
cmd "find .git/refs -type f | sort"

note "===== 3. 没人指着的 blob 还在不在、在哪 ====="
cmd "git cat-file -t $H3; echo \"exit=\$?\""
cmd "ls -l .git/objects/0d/ 2>&1; echo \"exit=\$?\""
note "哪个 pack 里有 $H3(对每个 idx 的 verify-pack -v 输出 grep)"
cmd "for i in .git/objects/pack/*.idx; do echo \"== \$i\"; git verify-pack -v \"\$i\" | grep ${H3%${H3#???????}}; done"

note "===== 4. git gc --prune=now ====="
cmd "git gc --prune=now; echo \"exit=\$?\""
cmd "git count-objects -v"
cmd "find .git/objects -type f | sort"
cmd "ls -l .git/objects/pack/"
cmd "git fsck --no-progress; echo \"exit=\$?\""
cmd 'for i in .git/objects/pack/*.idx; do echo "== $i"; git verify-pack -v "$i"; done'
cmd "cat .git/packed-refs 2>&1; echo \"exit=\$?\""
cmd "git cat-file -t $H3; echo \"exit=\$?\""
cmd "ls -l .git/objects/0d/ 2>&1; echo \"exit=\$?\""
}
main
