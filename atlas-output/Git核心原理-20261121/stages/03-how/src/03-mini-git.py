#!/usr/bin/env python3
# 用法: 03-mini-git.py <空目录>
# 不调用 git 命令,只用 hashlib 和 zlib 手写 5 个对象、一个分支文件和 HEAD。
import hashlib, os, sys, zlib

root = os.path.join(sys.argv[1], ".git")

def put(kind, body):
    # 对象 = "<类型> <长度>\0<内容>";名字 = 这串字节的 SHA-1;文件内容 = 这串字节 zlib 压缩后的结果
    raw = kind.encode() + b" " + str(len(body)).encode() + b"\0" + body
    name = hashlib.sha1(raw).hexdigest()
    path = os.path.join(root, "objects", name[:2], name[2:])
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(zlib.compress(raw))
    print(name, kind)
    return name

def tree(entries):
    # 目录对象每一项 = "<模式> <名字>\0<对象名的 20 字节原始值>",按名字排序
    out = b""
    for mode, name, hexname in sorted(entries, key=lambda e: e[1]):
        out += mode + b" " + name + b"\0" + bytes.fromhex(hexname)
    return put("tree", out)

readme = b"# demo\nA tiny repo for looking inside Git.\n"
# 注意: 下面字符串里的 \\n 是两个字符(反斜杠和 n),要原样写进 C 源码
main_c = b'#include <stdio.h>\n\nint main(void) {\n    printf("hello\\n");\n    return 0;\n}\n'

b1 = put("blob", readme)
b2 = put("blob", main_c)
t_src = tree([(b"100644", b"main.c", b2)])
t_root = tree([(b"100644", b"README.md", b1), (b"40000", b"src", t_src)])

who = "Demo User <demo@example.com> 1795226400 +0800"   # 2026-11-21 10:00:00 +08:00
commit = ("tree %s\nauthor %s\ncommitter %s\n\nfirst commit\n" % (t_root, who, who)).encode()
c = put("commit", commit)

# 分支文件和 HEAD 都是普通文本文件
os.makedirs(os.path.join(root, "refs", "heads"), exist_ok=True)
with open(os.path.join(root, "refs", "heads", "main"), "w") as f:
    f.write(c + "\n")
with open(os.path.join(root, "HEAD"), "w") as f:
    f.write("ref: refs/heads/main\n")
