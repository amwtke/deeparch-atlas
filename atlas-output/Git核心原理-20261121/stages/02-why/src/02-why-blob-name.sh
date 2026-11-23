#!/bin/bash
# 用法: 02-why-blob-name.sh <空的工作目录> <日志目录>
# 同一份内容放在四个名字/位置、改时间和权限、改名、两个内容相同的目录,看对象库里多出什么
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

MAIN_V1='#include <stdio.h>

int main(void) {
    printf("hello\n");
    return 0;
}
'
# 注意: 上面单引号里的 \n 是两个字符(反斜杠和 n),要原样写进 C 源码,所以用 printf '%s' 而不是 echo -e
wr() { mkdir -p "$(dirname "$1")"; printf '%s' "$2" > "$1"; }

BLOB=21c95519c0624784ddc4edbbd0057a6bf3db08a8
PY_READ='import zlib;d=zlib.decompress(open(".git/objects/21/c95519c0624784ddc4edbbd0057a6bf3db08a8","rb").read());print(len(d));print(repr(d[:40]))'
PY_NAMES='import zlib;d=zlib.decompress(open(".git/objects/21/c95519c0624784ddc4edbbd0057a6bf3db08a8","rb").read());[print(n,n.encode() in d) for n in ("a.c","b.txt","dir1","zzz")]'

main() {
  exec </dev/null
  local got
  got=$(printf '%s' "$MAIN_V1" | git hash-object --stdin)
  [ "$got" = $BLOB ] || { echo "哈希不符: 第一版 main.c 的 blob 是 $got, 应为 $BLOB" >&2; exit 3; }

  LOG="$LOGDIR/W7c-blob-name.log"; : > "$LOG"

  note "===== 0. 起点 ====="
  git init -q -b main "$WORK/repo"; cd "$WORK/repo" || exit 3
  note "git init -q -b main repo,已进入 repo(脚本核对过第一版 main.c 的 blob 是 $BLOB)"
  cmd "git --version"

  note "===== 1. 同一份内容放在四个名字/位置 ====="
  wr a.c "$MAIN_V1"; wr b.txt "$MAIN_V1"; wr dir1/a.c "$MAIN_V1"; wr dir1/dir2/zzz "$MAIN_V1"
  note "第一版 main.c(76 字节)原样写进 a.c、b.txt、dir1/a.c、dir1/dir2/zzz"
  cmd "wc -c a.c b.txt dir1/a.c dir1/dir2/zzz"
  cmd "git hash-object a.c b.txt dir1/a.c dir1/dir2/zzz"

  note "===== 2. 改不属于内容的东西: 修改时间、可执行位 ====="
  cmd "touch -d '2001-01-01 00:00:00' a.c"
  cmd "chmod +x b.txt"
  cmd "ls -l --time-style=long-iso a.c b.txt"
  cmd "git hash-object a.c b.txt"

  note "===== 3. 全部 add ====="
  cmd "git count-objects -v"
  cmd "git add ."
  cmd "git count-objects -v"
  cmd "git ls-files -s"
  cmd "find .git/objects -type f | sort"

  note "===== 4. 那一个对象文件里面有什么 ====="
  cmd "git cat-file -t 21c9551"
  cmd "git cat-file -s 21c9551"
  cmd "python3 -c '$PY_READ'"
  cmd "python3 -c '$PY_NAMES'"

  note "===== 5. 提交 ====="
  cmd "GIT_AUTHOR_DATE=2026-11-21T13:00:00+08:00 GIT_COMMITTER_DATE=2026-11-21T13:00:00+08:00 git commit -q -m 'four files, one content'"
  cmd "git count-objects -v"
  cmd "git cat-file --batch-check --batch-all-objects"
  cmd "git cat-file -p HEAD"
  cmd "git cat-file -p 'HEAD^{tree}'"
  cmd "git cat-file -p HEAD:dir1"
  cmd "git cat-file -p HEAD:dir1/dir2"

  note "===== 6. 改名 a.c -> renamed.c ====="
  cmd "git mv a.c renamed.c"
  cmd "git status --short"
  cmd "git count-objects -v"
  cmd "GIT_AUTHOR_DATE=2026-11-21T13:01:00+08:00 GIT_COMMITTER_DATE=2026-11-21T13:01:00+08:00 git commit -q -m 'rename a.c'"
  cmd "git count-objects -v"
  cmd "git cat-file --batch-check --batch-all-objects"
  cmd "git cat-file -p 'HEAD^{tree}'"
  cmd "git rev-parse 'HEAD~1:dir1' 'HEAD:dir1'"

  note "===== 7. 改一个字节 ====="
  cmd "sed -i 's/hello/hellO/' renamed.c"
  cmd "git hash-object renamed.c"
  cmd "git checkout -q -- renamed.c"
  cmd "git status --short; echo \"exit=\$?\""

  note "===== 8. 两个内容完全相同的目录 ====="
  mkdir x y; wr x/a.c "$MAIN_V1"; wr y/a.c "$MAIN_V1"
  note "mkdir x y,第一版 main.c(76 字节)原样写进 x/a.c 和 y/a.c"
  cmd "git add x y"
  cmd "git count-objects -v"
  cmd "GIT_AUTHOR_DATE=2026-11-21T13:02:00+08:00 GIT_COMMITTER_DATE=2026-11-21T13:02:00+08:00 git commit -q -m 'two identical directories'"
  cmd "git count-objects -v"
  cmd "git cat-file --batch-check --batch-all-objects"
  cmd "git cat-file -p 'HEAD^{tree}'"
  cmd "git rev-parse HEAD:x HEAD:y"
  cmd "git cat-file -p HEAD:x"
}
main
