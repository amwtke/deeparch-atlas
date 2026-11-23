#!/bin/bash
# 用法: 02-why-tamper-transfer.sh <空的工作目录> <日志目录>
# 跟进实验 1: 被改坏的对象在克隆/fetch 时会不会被发现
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

LOG="$LOGDIR/W4c-tamper-transfer.log"; : > "$LOG"
build "$WORK/bad" 3
cd "$WORK/bad"
note "脚本静默重建了 3 次提交的小仓库 bad(已核对哈希),HEAD 在 feature。下面所有命令的当前目录是 bad,../ 是工作目录"
note "===== 1. 同 02-why-tamper.sh,把 21c9551 的对象文件换成合法 zlib、内容差一个字符 ====="
OBJ=.git/objects/21/c95519c0624784ddc4edbbd0057a6bf3db08a8
cmd "ls -l $OBJ"
cmd "chmod u+w $OBJ"
cmd "python3 -c \"import zlib; p='$OBJ'; d=zlib.decompress(open(p,'rb').read()); assert d.startswith(b'blob 76'); print('before:', len(d)); d=d.replace(b'hello', b'hellO'); open(p,'wb').write(zlib.compress(d)); print('after:', len(d))\""
cmd "ls -l $OBJ"
note "===== 2. 在 bad 里切到第一个提交,看 index、工作目录里的文件 ====="
cmd "git switch -q --detach 5e79627c3727b78a3fa7acf0bb86864026214ae1; echo \"exit=\$?\""
cmd "git ls-files -s src/main.c"
cmd "git hash-object src/main.c"
cmd "git status --short; echo \"exit=\$?\""
cmd "cat src/main.c"
cmd "git switch -q feature; echo \"exit=\$?\""
note "===== 3. 走传输协议的克隆(--no-local) ====="
cmd "git clone -q --no-local ../bad ../clone-proto; echo \"exit=\$?\""
if [ -d ../clone-proto ]; then
  note "克隆目录存在(这一行由脚本按 -d 判断选择)"
  cmd "git -C ../clone-proto fsck --no-progress; echo \"exit=\$?\""
  cmd "git -C ../clone-proto cat-file -t 21c9551; echo \"exit=\$?\""
else
  note "克隆目录不存在(这一行由脚本按 -d 判断选择)"
  cmd "ls -d ../clone-proto; echo \"exit=\$?\""
fi
note "===== 4. 往一个空仓库里 fetch ====="
cmd "git init -q -b main ../recv"
cmd "git -C ../recv fetch -q file://$WORK/bad 'refs/heads/*:refs/remotes/bad/*'; echo \"exit=\$?\""
cmd "git -C ../recv count-objects -v"
cmd "git -C ../recv for-each-ref"
note "===== 5. 普通本地克隆(不走传输协议) ====="
cmd "git clone -q $WORK/bad ../clone-local; echo \"exit=\$?\""
cmd "git -C ../clone-local fsck --no-progress; echo \"exit=\$?\""
cmd "git -C ../clone-local cat-file -p 21c9551; echo \"exit=\$?\""
cmd "ls -li $OBJ ../clone-local/$OBJ"
note "===== 6. 对照: 没有被改坏的 good,同样的第 3、4 步 ====="
build "$WORK/good" 3
note "脚本静默重建了未改动的 good"
cmd "git clone -q --no-local ../good ../clone-proto-good; echo \"exit=\$?\""
cmd "git -C ../clone-proto-good rev-list --all --objects | wc -l"
cmd "git -C ../clone-proto-good fsck --no-progress; echo \"exit=\$?\""
cmd "git init -q -b main ../recv-good"
cmd "git -C ../recv-good fetch -q file://$WORK/good 'refs/heads/*:refs/remotes/good/*'; echo \"exit=\$?\""
cmd "git -C ../recv-good rev-list --all --objects | wc -l"
cmd "git -C ../recv-good fsck --no-progress; echo \"exit=\$?\""
