#!/usr/bin/env python3
# 把 strace -f -ttt -y 的原始输出缩减成"落在仓库里的那些调用"。用法: strace-reduce.py <raw> [--all-reads]
# 保留: openat/open/creat/link/linkat/rename*/unlink*/mkdir*/rmdir (路径不在系统目录), write/pwrite64/writev (只留 字节数),
#       fsync/fdatasync, execve (全部), clone/clone3/fork/vfork (全部), exit_group, pipe2 (说明进程之间的管道)
# 时间显示为相对第一行的毫秒。write 的 fd 用 -y 带出的路径, 只留路径在仓库(含 .git / remote.git)里的。
import re, sys
raw = open(sys.argv[1]).read().splitlines()
SYS = ('/usr', '/lib', '/etc', '/proc', '/sys', '/dev/', '/home/lima.guest/lab/deep/emptyhome', '/bin', '/run')
KEEP = {'openat','open','creat','link','linkat','rename','renameat','renameat2','unlink','unlinkat','mkdir','mkdirat','rmdir',
        'fsync','fdatasync','execve','clone','clone3','fork','vfork','exit_group','pipe2'}
WR = {'write','pwrite64','writev'}
t0 = None
pat = re.compile(r'^(\d+)\s+(\d+\.\d+)\s+(\w+)\((.*)\)\s+=\s+(.*)$')
unfinished = {}
out = []
for ln in raw:
    m = re.match(r'^(\d+)\s+(\d+\.\d+)\s+(\w+)\((.*) <unfinished \.\.\.>$', ln)
    if m: unfinished[m.group(1)] = (m.group(2), m.group(3), m.group(4)); continue
    m = re.match(r'^(\d+)\s+(\d+\.\d+)\s+<\.\.\. (\w+) resumed>(.*)\)\s+=\s+(.*)$', ln)
    if m and m.group(1) in unfinished:
        t, name, head = unfinished.pop(m.group(1)); ln = f'{m.group(1)} {t} {name}({head}{m.group(4)}) = {m.group(5)}'
    m = pat.match(ln)
    if not m: 
        if ' +++ exited' in ln or '--- SIG' in ln: pass
        continue
    pid, t, name, args, ret = m.groups(); t = float(t)
    if t0 is None: t0 = t
    ms = (t - t0) * 1000
    if name in WR:
        fd = re.match(r'(\d+)(<[^>]*>)?', args)
        path = fd.group(2) or ''
        if '.git' in path or 'runs/' in path:
            n = ret.split()[0]
            out.append(f'{pid:>6} {ms:9.3f}  {name}(fd {fd.group(1)}{path}) = {n} bytes')
        continue
    if name not in KEEP: continue
    if name in ('openat','open','creat','link','linkat','rename','renameat','renameat2','unlink','unlinkat','mkdir','mkdirat','rmdir'):
        q = re.findall(r'"([^"]*)"', args)
        if not q or q[0].startswith(SYS) and not (len(q) > 1 and 'runs/' in q[1]): continue
        if q[0] == '' : continue
        if 'ENOENT' in ret and name == 'openat' and not ('.git' in q[0]): continue
    if name in ('execve',):
        ret = ret.split()[0]
        if name == 'execve' and ret != '0': continue
    out.append(f'{pid:>6} {ms:9.3f}  {name}({args[:500]}) = {ret[:240]}')
print('\n'.join(out))
