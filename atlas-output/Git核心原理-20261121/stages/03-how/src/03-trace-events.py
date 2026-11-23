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
