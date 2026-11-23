#!/usr/bin/env python3
"""用法: python3 02-trace-summary.py <strace -f -o 输出文件> [标签]
读 strace -f -o 的输出(行首是 pid),只看 openat / write / rename / renameat / renameat2。
处理被拆开的行: 先看到 `PID name(args... <unfinished ...>` 就按 pid 暂存前半行;
之后同一个 pid 的 `<... name resumed>rest` 出现时,把 `rest` 接在暂存的前半行后面,当成一行完整的调用。
输出:
 (i) 成功的 openat,路径不是绝对路径、不在 .git/ 下、不带 O_DIRECTORY: 个数,以及路径+标志(<=20 个全列,否则列前 20 个),分只读 / 写或创建;
 (ii) 每一次成功创建 .git/index.lock 的 openat: pid, fd, 从 openat 到该 pid 把 index.lock 改名之间 write(fd) 的字节数之和, 是否改名成 .git/index。
"""
import re, sys
path = sys.argv[1]; label = sys.argv[2] if len(sys.argv) > 2 else path
pending = {}   # pid -> 暂存的前半行(已去掉 <unfinished ...>)
calls = []     # (序号, pid, name, args, ret)
LINE = re.compile(r'^(\d+)\s+(.*)$')
UNF = re.compile(r'\s*<unfinished \.\.\.>\s*$')
RES = re.compile(r'^<\.\.\. (\w+) resumed>(.*)$')
CALL = re.compile(r'^(\w+)\((.*)\)\s+=\s+(-?\d+|\?)(.*)$')
nsplit = 0
for raw in open(path, errors='replace'):
    raw = raw.rstrip('\n')
    m = LINE.match(raw)
    if not m: continue
    pid, rest = int(m.group(1)), m.group(2)
    if UNF.search(rest):
        pending[pid] = UNF.sub('', rest); continue
    r = RES.match(rest)
    if r:
        if pid not in pending: continue
        rest = pending.pop(pid) + r.group(2); nsplit += 1
    c = CALL.match(rest)
    if not c: continue
    name, args, ret = c.group(1), c.group(2), c.group(3)
    calls.append((len(calls), pid, name, args, None if ret == '?' else int(ret)))
print(f"== {label}: {len(calls)} 个完整的 openat/write/rename 调用, 其中 {nsplit} 个由 unfinished/resumed 两半拼成")

# (i)
ok = []
for i, pid, name, args, ret in calls:
    if name != 'openat' or ret is None or ret < 0: continue
    q = re.findall(r'"((?:[^"\\]|\\.)*)"', args)
    if not q: continue
    p = q[0]
    flags = args.split('"')[-1].lstrip(', ').strip()
    if p.startswith('/') or p.startswith('.git/') or p == '.git' or '/.git/' in p: continue
    if 'O_DIRECTORY' in flags: continue
    ok.append((p, flags))
def kind(f): return 'w' if re.search(r'O_WRONLY|O_RDWR|O_CREAT', f) else 'r'
for k, title in (('r', '只读打开'), ('w', '写/创建打开')):
    L = [x for x in ok if kind(x[1]) == k]
    print(f"(i) {title}: {len(L)} 个" + ("" if len(L) <= 20 else " (只列前 20 个)"))
    for p, f in L[:20]: print(f"    {p}  [{f}]")

# (ii)
segs = []
for i, pid, name, args, ret in calls:
    q = re.findall(r'"((?:[^"\\]|\\.)*)"', args)
    if name == 'openat' and ret is not None and ret >= 0 and q and q[0].endswith('.git/index.lock') and 'O_CREAT' in args:
        segs.append({'pid': pid, 'fd': ret, 'bytes': 0, 'writes': 0, 'renamed': None, 'open': True})
    elif name == 'write' and ret is not None and ret >= 0:
        fd = int(args.split(',')[0])
        for s in segs:
            if s['open'] and s['pid'] == pid and s['fd'] == fd: s['bytes'] += ret; s['writes'] += 1
    elif name.startswith('rename') and ret == 0 and len(q) >= 2 and q[0].endswith('.git/index.lock'):
        for s in segs:
            if s['open'] and s['pid'] == pid:
                s['open'] = False; s['renamed'] = q[1]; break
print(f"(ii) 成功创建 .git/index.lock 的次数: {len(segs)}")
for n, s in enumerate(segs, 1):
    print(f"    第 {n} 次: pid {s['pid']}, fd {s['fd']}, write 调用 {s['writes']} 次, 共写入 {s['bytes']} 字节, "
          + (f"随后改名为 {s['renamed']}" if s['renamed'] else "trace 里没有看到把它改名"))
