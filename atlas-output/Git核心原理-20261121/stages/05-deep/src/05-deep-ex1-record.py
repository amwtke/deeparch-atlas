#!/usr/bin/env python3
# 从 strace -f -y -s 100000 -e trace=read,write,execve 的原始输出里还原:
#   1) 本地 git push 发给 receive-pack 的全部字节 (所有写进"receive-pack 的 fd 0 那根管道"的 write, 按出现顺序拼起来)
#   2) pack-objects 从自己的 fd 0 读到的字节 (它的 stdin)
# 用法: record.py <raw> <输出目录>
import re, sys, os
raw0 = open(sys.argv[1], 'rb').read().decode('latin-1').splitlines()
# 合并 "<unfinished ...>" 与 "<... xxx resumed>" 两行
raw = []; pend = {}
for ln in raw0:
    m = re.match(r'^(\d+)\s+(.*?)\s*<unfinished \.\.\.>$', ln)
    if m: pend[m.group(1)] = m.group(2); continue
    m = re.match(r'^(\d+)\s+<\.\.\. \w+ resumed>(.*)$', ln)
    if m and m.group(1) in pend:
        head = pend.pop(m.group(1)); rest = m.group(2)
        raw.append(f'{m.group(1)} {head}{rest if rest.startswith(")") else (", " if not head.endswith(",") and not head.endswith(">") else "") + rest}'); continue
    raw.append(ln)
out = sys.argv[2]; os.makedirs(out, exist_ok=True)
def unesc(s):
    def f(m):
        t = m.group(1)
        if t[0] == 'x': return chr(int(t[1:], 16))
        if t[0] in '01234567': return chr(int(t, 8))
        return {'n': '\n', 't': '\t', 'r': '\r', '\\': '\\', '"': '"', 'a': '\a', 'b': '\b', 'f': '\f', 'v': '\v'}.get(t, t)
    return re.sub(r'\\(x[0-9a-fA-F]{2}|[0-7]{1,3}|.)', f, s).encode('latin-1')
recv_pid = None; po_pid = None; rl_pid = None; un_pid = None
for ln in raw:
    m = re.match(r'^(\d+)\s+execve\("([^"]+)", \["([^"]*)"(?:, "([^"]*)")?', ln)
    if m and m.group(3) == 'git-receive-pack': recv_pid = m.group(1)
    if m and m.group(4) == 'pack-objects': po_pid = m.group(1)
    if m and m.group(4) == 'rev-list': rl_pid = m.group(1)
    if m and m.group(4) == 'unpack-objects': un_pid = m.group(1)
print(f'# receive-pack pid={recv_pid} pack-objects pid={po_pid}')
pipe = None; po_in = b''; rl_in = b''; un_in = b''
for ln in raw:
    m = re.match(r'^(\d+)\s+read\(0<(pipe:\[\d+\])>, "(.*)", \d+\)\s+= (\d+)$', ln)
    if m and m.group(1) == recv_pid and pipe is None: pipe = m.group(2)
    if m and m.group(1) == po_pid and m.group(2) is not None:
        po_in += unesc(m.group(3))
    m2 = re.match(r'^(\d+)\s+read\(0<pipe:\[\d+\]>, "(.*)", \d+\)\s+= (\d+)$', ln)
    if m2 and m2.group(1) == rl_pid: rl_in += unesc(m2.group(2))
    if m2 and m2.group(1) == un_pid: un_in += unesc(m2.group(2))
print(f'# receive-pack 的 fd 0 是 {pipe}')
req = b''; nwrites = 0
for ln in raw:
    m = re.match(r'^(\d+)\s+write\((\d+)<(pipe:\[\d+\])>, "(.*)"(\.\.\.)?, (\d+)\)\s+= (\d+)$', ln)
    if m and m.group(3) == pipe:
        data = unesc(m.group(4))
        assert not m.group(5), 'strace 截断了字符串'
        assert len(data) == int(m.group(6)) == int(m.group(7)), (len(data), m.group(6), m.group(7))
        req += data; nwrites += 1
        print(f'#   write pid={m.group(1)} {len(data)} bytes  开头={data[:24]!r}')
open(f'{out}/request.bin', 'wb').write(req)
open(f'{out}/packobj.in', 'wb').write(po_in)
open(f'{out}/revlist.in', 'wb').write(rl_in)
open(f'{out}/unpack.in', 'wb').write(un_in)
i = req.index(b'PACK')
open(f'{out}/pack.bin', 'wb').write(req[i:])
open(f'{out}/cmd.pkt', 'wb').write(req[:i])
print(f'# request.bin = {len(req)} 字节 (来自 {nwrites} 次 write); 命令部分(含 flush) = {i} 字节; pack = {len(req)-i} 字节')
print(f'# packobj.in (pack-objects 的 stdin) = {len(po_in)} 字节: {po_in!r}')
print(f'# 接收端 rev-list(连通性检查) 的 stdin = {rl_in!r}')
print(f'# 接收端 unpack-objects 的 stdin = {len(un_in)} 字节, 是否等于 pack 去掉前 12 字节: {un_in == req[i+12:]}')
print(f'# 命令部分 cmd.pkt = {req[:i]!r}')
