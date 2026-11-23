#!/bin/bash
# 用法: 02-why-readd-strace.sh <空的工作目录> <日志目录>
# git add 一个已经在对象库里的内容,对象库里发生什么(对照新内容)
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
MAIN_V5='#include <stdio.h>

int main(void) {
    printf("hello, git v5\n");
    return 0;
}
'
FULL4=c64eddd0541f1e44445c00286adb661e55685e0f
BLOB3=.git/objects/0d/38494c7768d6b834a788de4ce59b715b0c6aee
STR="strace -f -e trace=openat,linkat,unlinkat,renameat,renameat2,utimensat,futimesat,utime,utimes,mkdirat,write"
LOG="$LOGDIR/W7b-readd-strace.log"; : > "$LOG"
build "$WORK/demo" 3
( set -e; cd "$WORK/demo"
  wr src/main.c "$MAIN_V3"; git add src/main.c
  wr src/main.c "$MAIN_V4"; git add src/main.c
  setdate 2026-11-21T10:30:00+08:00; git commit -q -m 'fourth version'
  [ "$(git rev-parse HEAD)" = $FULL4 ] || { echo "哈希不符: 第四个提交 $(git rev-parse HEAD) != $FULL4" >&2; exit 1; }
) < /dev/null || { echo "重建失败或哈希不符,中止" >&2; exit 3; }
cd "$WORK/demo"
note "脚本静默重建到: 三个原始提交,然后加入第三版、第四版,提交 'fourth version'(c64eddd,已核对);第三版的 blob 0d38494 在对象库里,没有任何东西指向它"
note "===== 0. 起点 ====="
cmd "git count-objects -v"
cmd "git fsck --no-progress; echo \"exit=\$?\""
cmd "git ls-files -s src/main.c"
note "===== 1. 添加之前: inode、大小、修改时间 ====="
cmd "stat -c '%i %s %y' $BLOB3"
cmd "sleep 2"
note "===== 2. 把第三版写回去,在 strace 下 git add(已存在的内容) ====="
wr src/main.c "$MAIN_V3"
cmd "git hash-object src/main.c"
cmd "$STR -o ../trace1.txt git add src/main.c; echo \"exit=\$?\""
cp ../trace1.txt "$LOGDIR/W7b-strace-readd-full.txt"
note "完整的未过滤 trace 另存为 W7b-strace-readd-full.txt(行号与下面一致)"
note "===== 3. 添加之后 ====="
cmd "stat -c '%i %s %y' $BLOB3"
cmd "git count-objects -v"
cmd "git ls-files -s src/main.c"
cmd "git fsck --no-progress; echo \"exit=\$?\""
note "===== 4. trace1 里 .git/objects/ 下的所有行(含失败的打开),前面是 trace 行号 ====="
cmd "wc -l ../trace1.txt"
cmd "grep -n '\\.git/objects/' ../trace1.txt"
cmd "grep -c 'tmp_obj_' ../trace1.txt"
cmd "grep -c 'linkat(' ../trace1.txt"
cmd "grep -c -E '(utimensat|futimesat|utimes|utime)\\(' ../trace1.txt"
cmd "grep -n -E '(utimensat|futimesat|utimes|utime)\\(' ../trace1.txt"
note "===== 5. 对照: 新内容(第五版) ====="
wr src/main.c "$MAIN_V5"
cmd "git hash-object src/main.c"
cmd "$STR -o ../trace2.txt git add src/main.c; echo \"exit=\$?\""
cp ../trace2.txt "$LOGDIR/W7b-strace-new-full.txt"
note "完整的未过滤 trace 另存为 W7b-strace-new-full.txt(行号与下面一致)"
cmd "git count-objects -v"
cmd "git ls-files -s src/main.c"
cmd "wc -l ../trace2.txt"
cmd "grep -n '\\.git/objects/' ../trace2.txt"
cmd "grep -c 'tmp_obj_' ../trace2.txt"
cmd "grep -c 'linkat(' ../trace2.txt"
cmd "grep -c -E '(utimensat|futimesat|utimes|utime)\\(' ../trace2.txt"
cmd "grep -n -E '(utimensat|futimesat|utimes|utime)\\(' ../trace2.txt"
