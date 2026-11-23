#!/bin/bash
# 用法: 03-how-refs.sh <空的工作目录> <日志目录>
# 实验 H2a: HEAD、分支文件、两份日志、packed-refs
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

GC='-c gc.auto=0 -c maintenance.auto=false'
LOG="$LOGDIR/H2a-refs.log"; : > "$LOG"
build "$WORK/demo" 2
cd "$WORK/demo"
note "脚本静默重建到第二次提交(只有 main,还没有 feature 分支);已核对两个提交的哈希"
note "被 strace 跟踪的 git 命令都加了 -c gc.auto=0 -c maintenance.auto=false,免得后台维护进程混进 trace"
note "===== 1. 只有 main 时的 HEAD、分支文件、两份日志 ====="
cmd "cat .git/HEAD"
cmd "find .git/refs .git/logs -type f | sort"
cmd "cat .git/refs/heads/main"
cmd "cat .git/logs/HEAD"
cmd "cat .git/logs/refs/heads/main"
cmd "git reflog"
note "===== 2. 在 strace 下建分支 feature ====="
cat > ../events.py <<'PYEOF'
import re, sys
# strace -f 会把被别的进程打断的调用拆成 "<unfinished ...>" 和 "<... NAME resumed>" 两行;先拼回一行,行号用调用开始的那一行
pending = {}
def joined(path):
    for n, line in enumerate(open(path), 1):
        line = line.rstrip('\n')
        m = re.match(r'(\d+)\s+<\.\.\. \w+ resumed>(.*)', line)
        if m:
            pid, rest = m.groups()
            n0, head = pending.pop(pid)
            yield n0, head + rest
        elif line.endswith('<unfinished ...>'):
            pending[line.split()[0]] = (n, line[:-len(' <unfinished ...>')])
        else:
            yield n, line
names = ('creat','rename','renameat','renameat2','link','linkat','unlink','unlinkat','mkdir','mkdirat')
for n, line in joined(sys.argv[1]):
    m = re.match(r'(\d+)\s+(\w+)\((.*)', line)
    if not m:
        continue
    pid, name, _ = m.groups()
    args, _, res = line.rpartition(' = ')
    if name == 'openat':
        path = re.search(r'"([^"]*)"', args).group(1)
        if '.git' in path and 'O_CREAT' in args and 'ENOENT' not in res:
            print('%d: %s' % (n, line))
    elif name in names and '.git' in args and 'ENOENT' not in res:
        print('%d: %s' % (n, line))
PYEOF
cmd "strace -f -o ../trace.txt -e trace=openat,renameat,renameat2,rename,linkat,unlinkat,mkdirat,write git $GC branch feature; echo \"exit=\$?\""
cp ../trace.txt "$LOGDIR/H2a-refs-branch-trace-full.txt"
note "完整的未过滤 trace 另存为 H2a-refs-branch-trace-full.txt(行号与下面一致)"
note "过滤用的程序如下(写到 ../events.py): 留下 .git 下带 O_CREAT 的 openat 和 rename/link/unlink/mkdir 类调用,丢掉 ENOENT;被打断的调用先拼回一行"
cmd "cat ../events.py"
cmd "python3 ../events.py ../trace.txt"
cmd "find .git/refs .git/logs -type f | sort"
cmd "cat .git/refs/heads/feature"
cmd "cat .git/logs/refs/heads/feature"
cmd "git count-objects -v"
note "===== 3. 切到 feature,再提交 util.c ====="
cmd "git switch -q feature"
cmd "cat .git/HEAD"
cmd "tail -1 .git/logs/HEAD"
wr src/util.c "$UTIL_TXT"; note "脚本把 src/util.c 写进工作区(内容同第三次提交)"
cmd "git add src/util.c"
setdate $T3
cmd "git commit -q -m 'add util'"
[ "$(git rev-parse HEAD)" = $FULL3 ] || { echo "哈希不符: 第三次提交 != $FULL3" >&2; exit 3; }
note "脚本已核对: 这次提交的哈希是 $FULL3"
cmd "cat .git/refs/heads/feature"
cmd "cat .git/logs/refs/heads/feature"
cmd "git reflog -3"
note "===== 4. git pack-refs --all ====="
cmd "git pack-refs --all"
cmd "find .git/refs -type f | sort; echo \"exit=\$?\""
cmd "cat .git/packed-refs"
cmd "git branch -v"
cmd "git rev-parse feature main"
note "===== 5. pack-refs 之后在 feature 上再提交一次 ====="
printf '%s\n' '/* after pack-refs */' >> src/util.c; note "脚本在 src/util.c 末尾追加一行 /* after pack-refs */"
cmd "git add src/util.c"
setdate 2026-11-21T10:15:00+08:00
cmd "git commit -q -m 'after pack-refs'"
cmd "find .git/refs -type f | sort"
cmd "cat .git/refs/heads/feature"
cmd "cat .git/packed-refs"
cmd "git rev-parse feature"
note "===== 6. 分离 HEAD ====="
cmd "git switch -q --detach $FULL1"
cmd "cat .git/HEAD"
cmd "git status --short --branch"
cmd "git switch -q main"
cmd "cat .git/HEAD"
