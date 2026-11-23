#!/usr/bin/env python3
"""手工做 git add docs/guide.md + git commit -m 'B: add guide' (只用标准库)。
用法: 05-mini-add-commit.py <仓库工作目录>   (仓库在提交 A, docs/guide.md 已写在工作目录里)"""
import hashlib, os, struct, sys, zlib
from datetime import datetime

repo = sys.argv[1]
os.chdir(repo)
GIT = '.git'

def write_object(kind, body):
    """松散对象: 'kind 长度\\0' + 内容, 整体 zlib 压缩; 先写临时文件再 rename 成 <xx>/<38位>。返回 20 字节名字。"""
    raw = b'%s %d\0' % (kind, len(body)) + body
    sha = hashlib.sha1(raw).digest()
    hexname = sha.hex()
    d = f'{GIT}/objects/{hexname[:2]}'
    path = f'{d}/{hexname[2:]}'
    if os.path.exists(path):
        print(f'  已有 {kind.decode()} {hexname}')
        return sha
    os.makedirs(d, exist_ok=True)
    tmp = f'{d}/tmp_obj_mini'
    with open(tmp, 'wb') as f:
        f.write(zlib.compress(raw, 1))          # git 写松散对象用 Z_BEST_SPEED = 1
    os.chmod(tmp, 0o444)
    os.rename(tmp, path)
    print(f'  写入 {kind.decode()} {hexname} ({len(raw)} 字节未压缩头+内容)')
    return sha

def read_old_index():
    """解析现有 index (version 2), 返回 {路径: (mode, sha)}"""
    d = open(f'{GIT}/index', 'rb').read()
    sig, ver, n = struct.unpack('>4sII', d[:12]); assert sig == b'DIRC' and ver == 2
    off, out = 12, {}
    for _ in range(n):
        f = struct.unpack('>10I20sH', d[off:off + 62])
        end = d.index(b'\0', off + 62)
        out[d[off + 62:end].decode()] = (f[6], f[10])
        off += ((end - off) + 8) & ~7
    return out

def build_index(entries):
    """entries: {路径: (mode, sha)}; stat 字段全部取自 os.stat; 不写任何扩展; 末尾 20 字节 SHA-1"""
    body = struct.pack('>4sII', b'DIRC', 2, len(entries))
    for path in sorted(entries, key=lambda p: p.encode()):
        mode, sha = entries[path]
        st = os.stat(path)
        name = path.encode()
        fixed = struct.pack('>10I20sH',
            st.st_ctime_ns // 10**9 & 0xffffffff, st.st_ctime_ns % 10**9,
            st.st_mtime_ns // 10**9 & 0xffffffff, st.st_mtime_ns % 10**9,
            st.st_dev & 0xffffffff, st.st_ino & 0xffffffff, mode, st.st_uid, st.st_gid,
            st.st_size & 0xffffffff, sha, min(len(name), 0xfff))
        entry = fixed + name
        body += entry + b'\0' * (8 - len(entry) % 8)      # 补 1~8 个 NUL, 总长是 8 的倍数
    return body + hashlib.sha1(body).digest()

def write_trees(entries, prefix=''):
    """自底向上: 对 prefix 目录下的条目, 子目录先递归写 tree, 再写自己; 返回自己的名字"""
    items = {}                                       # 本层名字 -> (mode字符串, sha)
    for path, (mode, sha) in entries.items():
        if not path.startswith(prefix): continue
        rest = path[len(prefix):]
        if '/' in rest:
            sub = rest.split('/', 1)[0]
            if sub not in items:
                print(f'  目录 {prefix}{sub}/ 的 tree:')
                items[sub] = ('40000', write_trees(entries, f'{prefix}{sub}/'))
        else:
            items[rest] = ('%o' % mode, sha)
    # git 的 tree 排序: 目录当作名字后面带 '/'
    key = lambda n: (n + '/' if items[n][0] == '40000' else n).encode()
    body = b''.join(b'%s %s\0%s' % (items[n][0].encode(), n.encode(), items[n][1]) for n in sorted(items, key=key))
    return write_object(b'tree', body)

print('1) blob')
data = open('docs/guide.md', 'rb').read()
blob = write_object(b'blob', data)

print('2) index (版本 2, 5 条, 无扩展)')
entries = read_old_index()
entries['docs/guide.md'] = (0o100644, blob)
idx = build_index(entries)
with open(f'{GIT}/index.lock', 'wb') as f:      # 和 git 一样先写 index.lock 再 rename
    f.write(idx)
os.rename(f'{GIT}/index.lock', f'{GIT}/index')
print(f'  index {len(idx)} 字节, {len(entries)} 条')

print('3) tree (自底向上)')
print('  根目录的 tree:')
root = write_trees(entries)

print('4) commit')
parent = open(f'{GIT}/refs/heads/main').read().strip()
ts = int(datetime.fromisoformat('2026-11-22T10:01:00+08:00').timestamp())
who = f'lab <lab@example.invalid> {ts} +0800'
text = f'tree {root.hex()}\nparent {parent}\nauthor {who}\ncommitter {who}\n\nB: add guide\n'
commit = write_object(b'commit', text.encode())

print('5) refs/heads/main')
with open(f'{GIT}/refs/heads/main.lock', 'w') as f:
    f.write(commit.hex() + '\n')
os.rename(f'{GIT}/refs/heads/main.lock', f'{GIT}/refs/heads/main')
print(f'  main -> {commit.hex()}  (没写 reflog)')
