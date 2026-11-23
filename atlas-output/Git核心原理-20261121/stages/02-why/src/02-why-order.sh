#!/bin/bash
# 用法: 02-why-order.sh <空的工作目录> <日志目录>
# 实验 C: 分支文件先写会怎样;真实 git commit 的写入顺序(strace)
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

# ---------------- 第 1 部分: 分支文件先写 ----------------
LOG="$LOGDIR/W4d-ref-first.log"; : > "$LOG"
build "$WORK/demo" 1; precommit "$WORK/demo"
cd "$WORK/demo"
note "脚本静默重建到: 第一次提交已做;src/main.c 改成第二版并 git add;第二次提交还没做"
note "===== 1. 这时的状态 ====="
cmd "cat .git/refs/heads/main"
cmd "git status --short"
cmd "git count-objects -v"
note "===== 2. 手工把将来的哈希写进分支文件(这个提交对象还不存在) ====="
cmd "echo 30dd457270450d83b3a5e1e71daaa237cf80ac44 > .git/refs/heads/main"
note "===== 3. 各命令的反应 ====="
cmd "git cat-file -t 30dd457270450d83b3a5e1e71daaa237cf80ac44; echo \"exit=\$?\""
cmd "git log --oneline; echo \"exit=\$?\""
cmd "git status --short; echo \"exit=\$?\""
cmd "git branch; echo \"exit=\$?\""
cmd "git fsck --no-progress; echo \"exit=\$?\""
cmd "git log --oneline 5e79627c3727b78a3fa7acf0bb86864026214ae1; echo \"exit=\$?\""
note "===== 4. 用底层命令把缺的对象补上,日期同真实的第二次提交 ====="
cmd "git write-tree"
TREE=$(git write-tree)
cmd "GIT_AUTHOR_DATE=2026-11-21T10:05:00+08:00 GIT_COMMITTER_DATE=2026-11-21T10:05:00+08:00 git commit-tree $TREE -p 5e79627c3727b78a3fa7acf0bb86864026214ae1 -m 'second commit'"
cmd "git log --oneline; echo \"exit=\$?\""
cmd "git status --short; echo \"exit=\$?\""
cmd "git fsck --no-progress; echo \"exit=\$?\""

# ---------------- 第 2 部分: 真实 git commit 的写入顺序 ----------------
LOG="$LOGDIR/W4d-strace-commit.log"; : > "$LOG"
build "$WORK/demo2" 1; precommit "$WORK/demo2"
cd "$WORK/demo2"
note "脚本静默重建到同样的提交前状态(另一份新仓库 demo2)"
note "===== 5. fsync 相关的配置(没有设置时 git config --get 无输出,退出码 1) ====="
cmd "git config --get core.fsync; echo \"exit=\$?\""
cmd "git config --get core.fsyncmethod; echo \"exit=\$?\""
note "===== 6. 在 strace 下跑真实的提交 ====="
cmd "git status --short"
cmd "GIT_AUTHOR_DATE=2026-11-21T10:05:00+08:00 GIT_COMMITTER_DATE=2026-11-21T10:05:00+08:00 strace -f -o ../trace.txt -e trace=openat,creat,rename,renameat,renameat2,link,linkat,unlink,unlinkat,fsync,fdatasync,sync_file_range,mkdir,mkdirat,write,close git commit -q -m 'second commit'; echo \"exit=\$?\""
cmd "git rev-parse HEAD"
cmd "wc -l ../trace.txt"
cp ../trace.txt "$LOGDIR/W4d-strace-full.txt"
note "完整的未过滤 trace 另存为 W4d-strace-full.txt(行号与下面一致)"
note "===== 7. 从 trace 里挑出 .git 下的创建/改名/链接/删除/fsync 事件,按原顺序,每行前面是 trace 行号 ====="
note "过滤用的程序如下(脚本写到 ../events.py;它记住每个 openat 返回的 fd 对应的路径,碰到 fsync/fdatasync 时标出这个 fd 是哪个文件;丢掉只读打开和 ENOENT;被打断的调用先拼回一行,行号是调用开始那一行)"
cat > ../events.py <<'PYEOF'
import re, sys
# strace -f 会把被别的进程打断的调用拆成 "<unfinished ...>" 和 "<... NAME resumed>" 两行;
# 这里先把它们拼回一行,行号用调用开始的那一行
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
fdmap = {}
names = ('creat','rename','renameat','renameat2','link','linkat','unlink','unlinkat','mkdir','mkdirat')
for n, line in joined(sys.argv[1]):
    m = re.match(r'(\d+)\s+(\w+)\((.*)', line)
    if not m:
        continue
    pid, name, _ = m.groups()
    args, _, res = line.rpartition(' = ')
    if name == 'openat':
        path = re.search(r'"([^"]*)"', args).group(1)
        if not res.startswith('-1'):
            fdmap[(pid, int(res.split()[0]))] = path
        if '.git' in path and 'O_CREAT' in args and 'ENOENT' not in res:
            print('%d: %s' % (n, line))
    elif name == 'close':
        fd = int(re.search(r'close\((\d+)', line).group(1))
        fdmap.pop((pid, fd), None)
    elif name in ('fsync', 'fdatasync', 'sync_file_range'):
        fd = int(re.search(r'\((\d+)', args).group(1))
        print('%d: %s   <== fd %d = %s' % (n, line, fd, fdmap.get((pid, fd), '?')))
    elif name in names and '.git' in args and 'ENOENT' not in res:
        print('%d: %s' % (n, line))
PYEOF
cmd "cat ../events.py"
cmd "python3 ../events.py ../trace.txt"
note "对照: trace 里 fsync/fdatasync/sync_file_range 的行数(完整 trace 里直接 grep,不经过上面的程序)"
cmd "grep -c -E \"(fsync|fdatasync|sync_file_range)\\(\" ../trace.txt"
