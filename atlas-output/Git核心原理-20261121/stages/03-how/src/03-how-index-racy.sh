#!/bin/bash
# 用法: 03-how-index-racy.sh <空的工作目录> <日志目录> <03-index-ext.py 的路径>
# 只改索引文件自己的修改时间 I(文件的修改时间 F 固定),看 git status 打不打开内容没变的文件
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
LOG="$LOGDIR/H1b-index-racy.log"; : > "$LOG"
F='2026-01-01 00:00:04.800000000'
SEDX='sed -n -E "s/^[0-9]+ +openat\([A-Za-z_0-9]+, \"([^\"]*)\".*/\1/p"'
# opens <trace 文件>: 成功打开的、不是目录的、工作区内路径(不是绝对路径,不在 .git/ 下)
opens() { cmd "grep -E ' = [0-9]+\$' $1 | grep -v O_DIRECTORY | $SEDX | grep -v -e '^/' -e '^\\.git/' > $1.opens; echo count=\$(wc -l < $1.opens); cat $1.opens"; }
# runcase <编号> <I> [标签]
runcase() {
  local c=$1 I=$2 lab=${3-}
  note "===== case $c$lab: F=$F  I=$I ====="
  cmd "touch -d '$F' src/main.c README.md"
  cmd "sleep 2"
  cmd "git update-index --refresh; echo \"exit=\$?\""
  cmd "git ls-files --debug src/main.c | sed -n '1,4p'"
  cmd "touch -d '$I' .git/index"
  cmd "stat -c '%n %y' .git/index src/main.c"
  cmd "strace -f -o ../trace-$c.txt -e trace=openat git status --short; echo \"exit=\$?\""
  opens ../trace-$c.txt
  cmd "stat -c '%n %y' .git/index"
}
main() {
  exec </dev/null
  build "$WORK/demo" 1
  cd "$WORK/demo"
  note "脚本静默重建了只有第一次提交的小仓库(已核对提交哈希 5e79627)"
  note "===== 0. 环境 ====="
  cmd "git version --build-options"
  cmd "git config --get core.trustctime; echo \"exit=\$?\""
  cmd "git config --get core.checkstat; echo \"exit=\$?\""
  cmd "stat -c '%n %y' .git/index src/main.c README.md"
  runcase A '2026-01-01 00:00:06.800000000'
  runcase B '2026-01-01 00:00:04.800000000'
  runcase C '2026-01-01 00:00:04.900000000'
  runcase D '2026-01-01 00:00:05.100000000'
  runcase E '2026-01-01 00:00:03.800000000'
  runcase F '2026-01-01 00:00:05.000000000'
  note "以下三个是额外加的 case(标 [extra]),用来区分'按整秒比较'和'按纳秒比较'"
  runcase G '2026-01-01 00:00:04.800000001' ' [extra]'
  runcase H '2026-01-01 00:00:04.999999999' ' [extra]'
  runcase J '2026-01-01 00:00:04.000000000' ' [extra]'
}
main "$@"; exit
