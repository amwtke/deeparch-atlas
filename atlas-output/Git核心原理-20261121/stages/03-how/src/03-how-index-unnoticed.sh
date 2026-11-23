#!/bin/bash
# 用法: 03-how-index-unnoticed.sh <空的工作目录> <日志目录> <03-index-ext.py 的路径>
# 从"没被发现"的状态(原地改内容、大小和修改时间不变、忽略 ctime)出发,试 7 种办法,看哪些让 git 注意到
set -u
[ $# -eq 3 ] || { echo "用法: $0 <空的工作目录> <日志目录> <03-index-ext.py 的路径>" >&2; exit 2; }
WORK=$(cd "$1" && pwd) || exit 2
PARSER=$3
[ -f "$PARSER" ] || { echo "找不到解析脚本: $PARSER" >&2; exit 2; }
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
LOG="$LOGDIR/H1d-index-unnoticed.log"; : > "$LOG"
TC="-c core.trustctime=false"
# prep <目录名> [pre]: 每次尝试都从头重建同样的状态(复制会换 inode,所以不复制)
# 带 pre 时,在改内容之前先跑一次 status(实验 3 就是这样做的)
prep() {
  build "$WORK/$1" 1
  cd "$WORK/$1"
  note "脚本静默重建了只有第一次提交的小仓库(已核对提交哈希 5e79627),下面是这一份的状态"
  cmd "sleep 2"
  cmd "stat -c '%n size=%s mtime=%y ctime=%z ino=%i' src/main.c"
  M=$(stat -c %y src/main.c)
  cmd "git ls-files --debug src/main.c"
  if [ "${2-}" = pre ]; then cmd "git $TC status --short; echo \"exit=\$?\""; cmd "git ls-files --debug src/main.c"; fi
  cmd "python3 -c \"f=open('src/main.c','r+b'); d=f.read(); f.seek(0); f.write(d.replace(b'hello',b'HELLO')); f.close()\""
  cmd "touch -d '$M' src/main.c"
  cmd "stat -c '%n size=%s mtime=%y ctime=%z ino=%i' src/main.c"
  cmd "git hash-object src/main.c"
}
snap() {
  cmd "git ls-files -s src/main.c"
  cmd "git count-objects -v | head -1"
  cmd "git $TC status --short; echo \"exit=\$?\""
}
# attempt <编号> <说明> <命令...>(命令在 cd 到仓库之后逐条执行,脚本里用 ; 分开多条)
attempt() {
  local n=$1 desc=$2; shift 2
  note "################ 尝试 $n: $desc ################"
  prep "a$n" pre
  note "--- 尝试之前 ---"; snap
  note "--- 尝试 ---"
  local c; for c in "$@"; do cmd "$c"; done
  note "--- 尝试之后 ---"; snap
}
main() {
  exec </dev/null
  note "################ 起点: 原地改写,大小和修改时间不变,忽略 ctime ################"
  note "---- 起点 X: 改内容之前没有跑过 status ----"
  prep s0x
  cmd "git ls-files -s src/main.c"
  cmd "git $TC status --short; echo \"exit=\$?\""
  note "---- 起点 Y: 改内容之前跑过一次 status(和实验 3 相同);下面 7 个尝试都从 Y 出发 ----"
  prep s0y pre
  cmd "git ls-files -s src/main.c"
  cmd "git $TC status --short; echo \"exit=\$?\""
  attempt 1 "git add src/main.c" "git $TC add src/main.c; echo \"exit=\$?\""
  attempt 2 "git add -A" "git $TC add -A; echo \"exit=\$?\""
  attempt 3 "git commit -a" "GIT_AUTHOR_DATE=2026-11-21T10:30:00+08:00 GIT_COMMITTER_DATE=2026-11-21T10:30:00+08:00 git $TC commit -a -q -m 'try'; echo \"exit=\$?\"" "git log --oneline"
  attempt 4 "git diff,再直接比内容" "git $TC diff --stat; echo \"exit=\$?\"" "git cat-file -p :src/main.c > ../index-version.txt" "git $TC diff --no-index --stat ../index-version.txt src/main.c; echo \"exit=\$?\""
  attempt 5 "touch src/main.c" "touch src/main.c" "stat -c '%n size=%s mtime=%y ctime=%z ino=%i' src/main.c"
  attempt 6 "删掉索引,reset 重建" "rm .git/index; git $TC reset -q; echo \"exit=\$?\""
  note "################ 尝试 7: 默认配置(不带 -c)的 status ################"
  prep a7 pre
  note "--- 尝试之前 ---"; snap
  note "--- 尝试 ---"
  cmd "git status --short; echo \"exit=\$?\""
}
main "$@"; exit
