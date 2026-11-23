#!/bin/bash
# 用法: 03-how-switch-trace.sh <空的工作目录> <日志目录>
# 实验 H3a: 一次 git switch 里读写的顺序(strace)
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
LOG="$LOGDIR/H3a-switch-trace.log"; : > "$LOG"
build "$WORK/demo" 3
cd "$WORK/demo"
git switch -q main < /dev/null || exit 3
note "脚本静默重建到第三次提交(已核对三个哈希),再静默 git switch -q main,现在站在 main 上"
sleep 2; note "sleep 2(让 .git/index 里记录的时间戳和之后的写入错开)"
note "被 strace 跟踪的 git 命令都加了 -c gc.auto=0 -c maintenance.auto=false,免得后台维护进程混进 trace"
note "===== 1. 切换之前 ====="
cmd "git status --short --branch"
cmd "ls src"
cmd "cat .git/HEAD"
cmd "git ls-files -s"
note "===== 2. 在 strace 下 git switch feature ====="
cmd "strace -f -o ../trace.txt -e trace=openat,renameat,renameat2,rename,linkat,unlinkat,mkdirat,write,newfstatat,statx git $GC switch feature; echo \"exit=\$?\""
cp ../trace.txt "$LOGDIR/H3a-switch-trace-full.txt"
cmd "wc -l ../trace.txt"
note "完整的未过滤 trace 另存为 H3a-switch-trace-full.txt(行号与下面一致)"
note "===== 3. 切换之后 ====="
cmd "ls src"
cmd "cat .git/HEAD"
cmd "git ls-files -s"
cmd "tail -1 .git/logs/HEAD"
cmd "git count-objects -v"
note "===== 4. 对象哈希对照表(用来认 trace 里打开的是哪个对象) ====="
note "main 是 $FULL2 开头的提交,feature 是 $FULL3 开头的提交"
cmd "git rev-parse main 'main^{tree}' main:src feature 'feature^{tree}' feature:src feature:src/util.c"
cmd "git ls-tree -r -t main"
cmd "git ls-tree -r -t feature"
note "下面把两边的对象整理成 哈希 类型 标签 的对照表(写到 ../lookup.txt),同一个哈希在两边都有时标签用 | 连起来"
cat > ../lookup.sh <<'SHEOF'
{
  for r in main feature; do
    echo "$(git rev-parse $r) commit $r"
    echo "$(git rev-parse $r^{tree}) tree $r:(root)"
    git ls-tree -r -t $r | awk -v r=$r '{print $3, $2, r":"$4}'
  done
} | awk '{ if (!($1 in k)) { k[$1]=$2; l[$1]=$3; ord[++n]=$1 } else l[$1]=l[$1] "|" $3 } END { for (i=1;i<=n;i++) print ord[i], k[ord[i]], l[ord[i]] }' > ../lookup.txt
SHEOF
cmd "cat ../lookup.sh"
cmd "sh ../lookup.sh; cat ../lookup.txt"
note "===== 5. 过滤 trace 用的程序 03-trace-events.py(写到 ../events.py) ====="
cat > ../events.py <<'PYEOF'
#!/usr/bin/env python3
"""用法: python3 03-trace-events.py <模式> <strace -f -o 输出文件>
模式:
  objects  成功打开的对象文件 .git/objects/xx/yyyy...(只读/写都算),每行 "行号 40位哈希"
  wt       工作区路径(不在 .git/ 下、不是绝对路径)上的 写/创建式 openat、rename、unlink、mkdir
  git      .git/ 下的 写/创建式 openat、rename、unlink、mkdir
  merged   上面三类合并,再加上对这些写打开的文件的 write(),按 trace 顺序
失败的调用(返回 -1)一律丢掉。被 strace 拆成 <unfinished ...> / <... NAME resumed> 两行的调用先拼回一行,行号是调用开始的那一行。
"""
import re, sys
mode, path = sys.argv[1], sys.argv[2]
pending = {}
def joined(p):
    for n, line in enumerate(open(p, errors='replace'), 1):
        line = line.rstrip('\n')
        m = re.match(r'(\d+)\s+<\.\.\. \w+ resumed>(.*)', line)
        if m:
            pid, rest = m.groups()
            if pid not in pending: continue
            n0, head = pending.pop(pid)
            yield n0, head + rest
        elif line.endswith('<unfinished ...>'):
            pending[line.split()[0]] = (n, line[:-len(' <unfinished ...>')])
        else:
            yield n, line
OBJ = re.compile(r'(?:^|/)\.git/objects/([0-9a-f]{2})/([0-9a-f]{38})$')
WRITEFLAGS = re.compile(r'O_WRONLY|O_RDWR|O_CREAT|O_TRUNC|O_APPEND')
def under_git(p): return p.startswith('.git/') or p == '.git' or '/.git/' in p
fdmap = {}   # (pid, fd) -> (path, 是不是写打开)
out = []     # (行号, 类别, 文本)  类别: obj / wt / git
for n, line in joined(path):
    m = re.match(r'(\d+)\s+(\w+)\((.*)', line)
    if not m: continue
    pid, name, _ = m.groups()
    args, _, res = line.rpartition(' = ')
    if not _ or res.startswith('-1'): continue
    q = re.findall(r'"((?:[^"\\]|\\.)*)"', args)
    if name == 'openat' and q:
        p = q[0]; flags = args.split('"')[2].rstrip(')') if args.count('"') >= 2 else ''
        wr = bool(WRITEFLAGS.search(flags)); fd = int(res.split()[0])
        fdmap[(pid, fd)] = (p, wr)
        mo = OBJ.search(p)
        if mo:
            out.append((n, 'obj', 'read-object  %s%s  [%s]' % (mo.group(1), mo.group(2), flags.strip(', ')), mo.group(1) + mo.group(2)))
        elif wr and not p.startswith('/dev/'):
            cat = 'git' if under_git(p) else ('wt' if not p.startswith('/') else None)
            if cat: out.append((n, cat, 'open-write    %s  [%s]' % (p, flags.strip(', ')), None))
    elif name == 'close':
        fdmap.pop((pid, int(re.search(r'close\((\d+)', args).group(1))), None)
    elif name in ('rename', 'renameat', 'renameat2') and len(q) >= 2:
        cat = 'git' if under_git(q[0]) or under_git(q[1]) else 'wt'
        out.append((n, cat, 'rename        %s -> %s' % (q[0], q[1]), None))
    elif name in ('unlink', 'unlinkat') and q:
        cat = 'git' if under_git(q[0]) else 'wt'
        out.append((n, cat, 'unlink        %s%s' % (q[0], '  [AT_REMOVEDIR]' if 'AT_REMOVEDIR' in args else ''), None))
    elif name in ('mkdir', 'mkdirat') and q:
        cat = 'git' if under_git(q[0]) else 'wt'
        out.append((n, cat, 'mkdir         %s' % q[0], None))
    elif name == 'write':
        fd = int(re.search(r'write\((\d+)', args).group(1))
        f = fdmap.get((pid, fd))
        if f and f[1] and not OBJ.search(f[0]):
            cat = 'git' if under_git(f[0]) else 'wt'
            out.append((n, cat + 'w', 'write         %s bytes -> %s' % (res.split()[0], f[0]), None))
for n, cat, text, h in out:
    if mode == 'objects':
        if cat == 'obj': print(n, h)
    elif mode == 'wt':
        if cat == 'wt': print('%d: %s' % (n, text))
    elif mode == 'git':
        if cat == 'git': print('%d: %s' % (n, text))
    elif mode == 'merged':
        print('%d: %s' % (n, text))
PYEOF
cmd "cat ../events.py"
note "===== 6. (i) 成功打开的对象文件,按 trace 顺序: 行号 哈希 类型 它是什么 ====="
cmd "python3 ../events.py objects ../trace.txt | while read n h; do echo \"\$n \$h \$(git cat-file -t \$h) \$(grep \"^\$h \" ../lookup.txt | cut -d' ' -f3)\"; done"
cmd "python3 ../events.py objects ../trace.txt | wc -l"
cmd "python3 ../events.py objects ../trace.txt | awk '{print \$2}' | sort | uniq -c | awk '\$1>1'"
note "===== 7. (ii) 工作区路径上的 创建/写打开/改名/删除/建目录 ====="
cmd "python3 ../events.py wt ../trace.txt"
note "===== 8. (iii) .git/ 下的 创建/写打开/改名/删除/建目录 ====="
cmd "python3 ../events.py git ../trace.txt"
note "===== 9. (iv) (i)-(iii) 合并,按 trace 顺序(write 行是对写打开的文件的 write 调用) ====="
cmd "python3 ../events.py merged ../trace.txt"
