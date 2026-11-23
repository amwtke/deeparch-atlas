#!/usr/bin/env python3
# 解析 .git/index (version 2/3/4 头 + 条目 + 扩展), 只读。用法: idxdump.py <index文件> [--stat]
import struct, sys, hashlib
p = sys.argv[1]; stat = '--stat' in sys.argv
d = open(p, 'rb').read()
sig, ver, n = struct.unpack('>4sII', d[:12])
print(f'file={p} size={len(d)} sig={sig.decode()} version={ver} entries={n}')
off = 12
for i in range(n):
    f = struct.unpack('>IIIIIIIIII20sH', d[off:off+62])
    ctime, ctn, mtime, mtn, dev, ino, mode, uid, gid, size, sha, flags = f
    end = d.index(b'\0', off+62)
    name = d[off+62:end].decode()
    # v2: 条目 = 62 字节定长 + 路径 + 1~8 个 NUL, 总长补齐到 8 的倍数
    nxt = off + (((end - off) + 8) & ~7)
    line = f'  [{i}] {mode:06o} {sha.hex()} stage={(flags>>12)&3} flags=0x{flags:04x} namelen={flags&0xfff} {name}  (entry bytes={nxt-off})'
    if stat:
        line += f'\n       ctime={ctime}.{ctn} mtime={mtime}.{mtn} dev={dev} ino={ino} uid={uid} gid={gid} size={size}'
    print(line)
    off = nxt
while off < len(d) - 20:
    esig, esz = struct.unpack('>4sI', d[off:off+8])
    body = d[off+8:off+8+esz]
    print(f'  extension {esig.decode()} size={esz}')
    if esig == b'TREE':
        q = 0
        while q < len(body):
            z = body.index(b'\0', q); path = body[q:z].decode()
            sp = body.index(b' ', z); nl = body.index(b'\n', sp)
            cnt = int(body[z+1:sp]); sub = int(body[sp+1:nl]); q = nl + 1
            if cnt >= 0:
                h = body[q:q+20].hex(); q += 20
            else:
                h = '(invalid, no object name)'
            print(f'     tree path={path!r} entry_count={cnt} subtrees={sub} oid={h}')
    off += 8 + esz
ck = d[-20:]
ok = ck == hashlib.sha1(d[:-20]).digest()
if '--nosum' in sys.argv: print(f'  trailer sha1 checksum ok={ok} (值省略: 含 stat 数据, 每个副本不同)')
else: print(f'  trailer sha1={ck.hex()} ok={ok}')
