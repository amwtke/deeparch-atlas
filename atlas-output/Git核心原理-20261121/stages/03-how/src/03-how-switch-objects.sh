#!/bin/bash
# 用法: 03-how-switch-objects.sh <空的工作目录> <日志目录>
# 实验 H3b: 较大的树里,一次 git switch 打开了哪些对象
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

wr() { mkdir -p "$(dirname "$1")"; printf '%s' "$2" > "$1"; }

GC='-c gc.auto=0 -c maintenance.auto=false'
LOG="$LOGDIR/H3b-switch-objects.log"; : > "$LOG"
mkdir -p "$WORK/demo"; cd "$WORK/demo"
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
git init -q -b main . < /dev/null
note "脚本在空目录里生成 100 个文件: d1..d5 各有 s1..s4,各有 f1.txt..f5.txt;每个文件第一行是它自己的路径,后面 20 行 line 1 .. line 20"
for d in 1 2 3 4 5; do for s in 1 2 3 4; do for f in 1 2 3 4 5; do
  p="d$d/s$s/f$f.txt"; mkdir -p "d$d/s$s"
  { echo "$p"; i=1; while [ $i -le 20 ]; do echo "line $i"; i=$((i+1)); done; } > "$p"
done; done; done
note "被 strace 跟踪的 git 命令都加了 -c gc.auto=0 -c maintenance.auto=false,免得后台维护进程混进 trace;所有对象保持松散"
note "===== 1. 提交 A 和 B ====="
cmd "git add -A"
setdate 2026-11-21T14:00:00+08:00
cmd "git commit -q -m 'tree A'"
cmd "git tag A"
cmd "git count-objects -v"
printf '%s\n' 'extra line' >> d3/s2/f4.txt; note "脚本在 d3/s2/f4.txt 末尾追加一行 extra line"
cmd "git add -A"
setdate 2026-11-21T14:01:00+08:00
cmd "git commit -q -m 'change one deep file'"
cmd "git tag B"
cmd "git count-objects -v"
note "(A、B 是脚本打的两个轻量标签,只为了在命令里方便地指到这两个提交)"
note "===== 2. 一个提交里有多少树和 blob ====="
cmd "git ls-tree -r -t A | awk '{print \$2}' | sort | uniq -c"
cmd "git cat-file -t 'A^{tree}'"
note "上面不含根树,所以一个提交里的树 = 上面的 tree 数 + 1(根树)"
cmd "git ls-tree -r -t B | awk '{print \$2}' | sort | uniq -c"
cmd "git rev-list --objects A..B | while read h rest; do echo \"\$h \$(git cat-file -t \$h) \$rest\"; done"
note "===== 3. 对象哈希对照表(两个提交的全部对象;同一个哈希在两边都有时标签用 | 连起来) ====="
cat > ../lookup.sh <<'SHEOF'
{
  for r in A B; do
    echo "$(git rev-parse $r) commit commit-$r"
    echo "$(git rev-parse $r^{tree}) tree $r:(root)"
    git ls-tree -r -t $r | awk -v r=$r '{print $3, $2, r":"$4}'
  done
} | awk '{ if (!($1 in k)) { k[$1]=$2; l[$1]=$3; ord[++n]=$1 } else l[$1]=l[$1] "|" $3 } END { for (i=1;i<=n;i++) print ord[i], k[ord[i]], l[ord[i]] }' > ../lookup.txt
SHEOF
cmd "cat ../lookup.sh"
cmd "sh ../lookup.sh; wc -l ../lookup.txt"
cmd "grep -E ' (commit|tree) ' ../lookup.txt | grep -E 'commit-|:\\(root\\)|:d3$|:d3/s2$'"
cmd "grep -E 'd3/s2/f4.txt' ../lookup.txt"
cat > ../onpath.awk <<'AWKEOF'
# 输入: 行号 哈希 类型 标签。把每个打开的对象归类并统计
function onpath(l,   i, n, a) { n = split(l, a, "|"); for (i = 1; i <= n; i++) if (a[i] ~ /^[AB]:(\(root\)|d3|d3\/s2)$/) return 1; return 0 }
{ kind[$3]++; if ($3 == "tree" && !onpath($4)) offtree++; if ($3 == "blob" && $4 != "B:d3/s2/f4.txt" && $4 != "A:d3/s2/f4.txt") offblob++
  if ($3 == "tree" && onpath($4)) ontree++; if ($3 == "blob" && ($4 == "B:d3/s2/f4.txt" || $4 == "A:d3/s2/f4.txt")) tgt++ }
END { printf "commit %d  tree %d  blob %d\n", kind["commit"], kind["tree"], kind["blob"]
      printf "路径上的树(root, d3, d3/s2,任一边): %d\n", ontree
      printf "不在路径上的树: %d\n", offtree
      printf "f4.txt 那个 blob(A 或 B 的版本): %d\n", tgt
      printf "f4.txt 以外的 blob: %d\n", offblob }
AWKEOF
note "归类用的 awk 程序(写到 ../onpath.awk)"
cmd "cat ../onpath.awk"

# one <标签> <出发提交> <目标提交> ; 只读 trace 里成功的 openat
one() {
  local tag=$1 from=$2 to=$3
  note "===== $tag: 从 $from 切到 $to ====="
  cmd "git switch -q --detach $from"
  sleep 2; note "sleep 2"
  cmd "git status --short --branch"
  cmd "git rev-parse HEAD $from"
  cmd "strace -f -o ../trace-$tag.txt -e trace=openat git $GC switch --detach $to; echo \"exit=\$?\""
  cp ../trace-$tag.txt "$LOGDIR/H3b-switch-objects-$tag-trace-full.txt"
  note "完整的未过滤 trace 另存为 H3b-switch-objects-$tag-trace-full.txt"
  cmd "git rev-parse HEAD $to"
  cmd "wc -l ../trace-$tag.txt"
  note "成功的 openat 里,路径是 .git/objects/<2 位>/<38 位> 的个数(03-trace-events.py objects 模式;含重复打开)"
  cmd "python3 ../events.py objects ../trace-$tag.txt | wc -l"
  cmd "python3 ../events.py objects ../trace-$tag.txt | awk '{print \$2}' | sort -u | wc -l"
  note "逐个打开的对象: 行号 哈希 类型 标签"
  cmd "python3 ../events.py objects ../trace-$tag.txt | while read n h; do echo \"\$n \$h \$(git cat-file -t \$h) \$(grep \"^\$h \" ../lookup.txt | cut -d' ' -f3)\"; done | tee ../opened-$tag.txt"
  note "归类统计"
  cmd "awk -f ../onpath.awk ../opened-$tag.txt"
  note "打开的对象里,标签是空的(对照表里没有的)个数"
  cmd "awk 'NF<4' ../opened-$tag.txt | wc -l"
  note "工作区里被打开来写的文件(openat 带写标志,不在 .git/ 下)"
  cmd "python3 ../events.py wt ../trace-$tag.txt"
  note ".git/ 下 创建/写打开/改名/删除 的事件"
  cmd "python3 ../events.py git ../trace-$tag.txt"
  cmd "git status --short --branch"
}
one fwd A B
one back B A
