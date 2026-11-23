#!/usr/bin/env python3
"""用法: 02-index-ext.py [--summary] <.git/index 文件>
解析 .git/index(版本 2 / 3),列出头部、每个扩展,并解出 TREE(cache tree)的每个节点。
只用标准库。格式依据: man gitformat-index (git 2.53.0)。版本 4 或格式不符时直接停止。"""
import struct, sys

def die(msg):
    print("ERROR: " + msg, file=sys.stderr); sys.exit(1)

def parse_tree(data):
    """pre-order 递归解 TREE 扩展,返回节点列表 (path, entry_count, subtrees, oid_or_None)"""
    pos = 0; nodes = []
    def node(parent):
        nonlocal pos
        z = data.index(b"\0", pos)
        comp = data[pos:z].decode("utf-8", "surrogateescape"); pos = z + 1
        nl = data.index(b"\n", pos)
        try:
            cnt_s, sub_s = data[pos:nl].split(b" ")
            cnt, sub = int(cnt_s), int(sub_s)
        except ValueError:
            die("TREE 节点格式不符: %r" % data[pos:nl])
        pos = nl + 1
        oid = None
        if cnt >= 0:
            oid = data[pos:pos + 20].hex(); pos += 20
        path = "(root)" if parent is None else (comp if parent == "(root)" else parent + "/" + comp)
        nodes.append((path, cnt, sub, oid))
        for _ in range(sub):
            node(path)
    node(None)
    if pos != len(data):
        die("TREE 扩展没有被完整解析: 用了 %d 字节,共 %d 字节" % (pos, len(data)))
    return nodes

def main():
    args = sys.argv[1:]
    summary = False
    if args and args[0] == "--summary":
        summary = True; args = args[1:]
    if len(args) != 1:
        die("用法: 02-index-ext.py [--summary] <.git/index>")
    with open(args[0], "rb") as f:
        buf = f.read()
    if len(buf) < 32 or buf[:4] != b"DIRC":
        die("签名不是 DIRC")
    ver, n = struct.unpack(">II", buf[4:12])
    if ver not in (2, 3):
        die("index 版本 %d,本解析器只支持 2 和 3" % ver)
    pos = 12
    for i in range(n):
        if pos + 62 > len(buf): die("第 %d 个 entry 越界" % i)
        flags = struct.unpack(">H", buf[pos + 60:pos + 62])[0]
        hdr = 62
        if flags & 0x4000:
            if ver < 3: die("v2 里出现 extended flag")
            hdr = 64
        nlen = flags & 0xFFF
        if nlen == 0xFFF:
            nlen = buf.index(b"\0", pos + hdr) - (pos + hdr)
        if buf[pos + hdr + nlen] != 0: die("第 %d 个 entry 的路径不是以 NUL 结尾" % i)
        pos += (hdr + nlen + 8) & ~7
    end = len(buf) - 20
    exts = []
    while pos < end:
        if pos + 8 > end: die("扩展头越界")
        sig = buf[pos:pos + 4]; size = struct.unpack(">I", buf[pos + 4:pos + 8])[0]
        if pos + 8 + size > end: die("扩展 %r 越界" % sig)
        exts.append((sig.decode("ascii", "replace"), size, buf[pos + 8:pos + 8 + size]))
        pos += 8 + size
    if pos != end: die("扩展之后的位置与校验和不衔接")
    nodes = None
    for sig, size, d in exts:
        if sig == "TREE":
            nodes = parse_tree(d)
    if summary:
        print("entries: %d" % n)
        print("extensions: %s" % (", ".join("%s(%d)" % (s, z) for s, z, _ in exts) or "(none)"))
        if nodes is None:
            print("TREE nodes: (no TREE extension)")
        else:
            inv = [p for p, c, s, o in nodes if c < 0]
            print("TREE nodes: %d" % len(nodes))
            print("TREE invalid: %d" % len(inv))
            for p in inv[:20]: print("  invalid: " + p)
            if len(inv) > 20: print("  ... (%d more)" % (len(inv) - 20))
        return
    print("signature: DIRC  version: %d  entries: %d  file size: %d bytes" % (ver, n, len(buf)))
    print("extensions: %d" % len(exts))
    for sig, size, _ in exts:
        print("  %s  size=%d" % (sig, size))
    if nodes is None:
        print("TREE: (no TREE extension)")
    else:
        print("TREE nodes: %d" % len(nodes))
        for p, c, s, o in nodes:
            print("  %-40s entry_count=%-6d subtrees=%-4d %s" % (p, c, s, o if o else "invalid"))

main()
