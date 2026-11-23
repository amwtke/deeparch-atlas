#!/bin/bash
# 用法: 02-why-names.sh <空的工作目录> <日志目录>
# 实验 A: 一个对象的名字从哪来(blob/commit/tree 的哈希、改一个字节)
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

LOG="$LOGDIR/W4a-names.log"; : > "$LOG"
build "$WORK/demo" 3
cd "$WORK/demo"
note "脚本静默重建了 3 次提交的小仓库(已核对三个提交的哈希);下面全是真实命令的输出。当前目录是 demo 仓库"

note "===== 2. blob: 名字 = sha1(头 + 内容) ====="
cmd "git cat-file -s 21c9551"
cmd "(printf 'blob 76\\0'; git cat-file -p 21c9551) | sha1sum"
note "脚本把第一版 main.c 写进 ../plain/main.c;这个目录不在任何仓库里"
mkdir -p ../plain; wr ../plain/main.c "$MAIN_V1"
cmd "git -C ../plain rev-parse --git-dir; echo \"exit=\$?\""
cmd "(printf 'blob 76\\0'; cat ../plain/main.c) | sha1sum"
cmd "git hash-object ../plain/main.c"

note "===== 3. commit 和 tree 的名字也是同样算出来的 ====="
cmd "git cat-file -p 5e79627"
CS=$(git cat-file -s 5e79627)
cmd "git cat-file -s 5e79627"
cmd "(printf 'commit $CS\\0'; git cat-file commit 5e79627) | sha1sum"
RT=$(git rev-parse 5e79627^{tree})
note "下面用的是第一次提交的根 tree,哈希来自上一次 cat-file -p 输出里的 tree 行"
cmd "git cat-file -s $RT"
TS=$(git cat-file -s $RT)
cmd "(printf 'tree $TS\\0'; git cat-file tree $RT) | sha1sum"
cmd "git cat-file -p $RT"

note "===== 4. 同一棵 tree、同一条说明,日期差 1 秒 ====="
cmd "GIT_AUTHOR_DATE=2026-11-21T10:00:00+08:00 GIT_COMMITTER_DATE=2026-11-21T10:00:00+08:00 git commit-tree $RT -m 'first commit'"
N=$(GIT_AUTHOR_DATE=2026-11-21T10:00:01+08:00 GIT_COMMITTER_DATE=2026-11-21T10:00:01+08:00 git commit-tree $RT -m 'first commit')
cmd "GIT_AUTHOR_DATE=2026-11-21T10:00:01+08:00 GIT_COMMITTER_DATE=2026-11-21T10:00:01+08:00 git commit-tree $RT -m 'first commit'"
note "下一条里的哈希,是上一条输出的哈希"
cmd "git cat-file -p $N"
cmd "cat .git/refs/heads/main"
cmd "cat .git/refs/heads/feature"

note "===== 5. 两个互不相干的仓库 ====="
cmd "git init -q ../p1; git init -q ../p2"
note "脚本把 README 的内容写进 ../p1/README.md 和 ../p2/README.md,把 'written by bob' 写进 ../p2/bob.txt"
wr ../p1/README.md "$README_TXT"; wr ../p2/README.md "$README_TXT"; wr ../p2/bob.txt 'written by bob
'
cmd "git -C ../p1 hash-object -w README.md"
cmd "git -C ../p2 hash-object -w README.md"
cmd "git -C ../p2 hash-object -w bob.txt"

note "===== 6. 只改一个字节 ====="
note "脚本静默重建 ../alt: 日期、说明、作者都一样,只有第一版 main.c 里 hello 改成 hellO"
build "$WORK/alt" 3 "${MAIN_V1/hello/hellO}"
cmd "git -C ../alt show 21c9551 2>&1 | head -1; git -C ../alt log --oneline --all"
note "第 4 步在 demo 里多写了一个孤儿提交,所以这里另外静默重建一份干净的 ../orig(同样 3 次提交)来对比"
build "$WORK/orig" 3
cmd "git -C ../orig cat-file --batch-check --batch-all-objects"
cmd "git -C ../alt cat-file --batch-check --batch-all-objects"
note "下面五条:先各自排序存成清单,再用 comm 比较(每行是 哈希 类型 大小;哈希相同则类型和大小必然相同)"
cmd "git -C ../orig cat-file --batch-check --batch-all-objects | sort > ../orig.lst; git -C ../alt cat-file --batch-check --batch-all-objects | sort > ../alt.lst; wc -l ../orig.lst ../alt.lst"
cmd "echo '== 两边都有'; comm -12 ../orig.lst ../alt.lst | awk '{print} END{print NR \" 个\"}'"
cmd "echo '== 只在原仓库'; comm -23 ../orig.lst ../alt.lst | awk '{print} END{print NR \" 个\"}'"
cmd "echo '== 只在 alt'; comm -13 ../orig.lst ../alt.lst | awk '{print} END{print NR \" 个\"}'"
