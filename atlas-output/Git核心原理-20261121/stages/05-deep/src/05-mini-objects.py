#!/usr/bin/env python3
"""05-mini-objects.py <repo> <object>   read one loose object by hand (no git involved).
<object> is a full or abbreviated hex name (>= 4 digits), or HEAD / a branch name."""
import os, sys, zlib, glob

def resolve(gitdir, name):
    """Turn HEAD / refs/heads/x / x into hex, following 'ref: ' lines. Hex names pass through."""
    if all(c in "0123456789abcdef" for c in name) and len(name) >= 4:
        return name
    for cand in (name, "refs/" + name, "refs/heads/" + name):
        path = os.path.join(gitdir, cand)
        if os.path.isfile(path):
            text = open(path).read().strip()
            return resolve(gitdir, text[5:]) if text.startswith("ref: ") else text
    sys.exit("cannot resolve " + name)

def find_loose(gitdir, hexname):
    matches = glob.glob(os.path.join(gitdir, "objects", hexname[:2], hexname[2:] + "*"))
    if len(matches) != 1:
        sys.exit("%d loose objects match %s (packed objects are not handled)" % (len(matches), hexname))
    return matches[0]

def main():
    repo, name = sys.argv[1], sys.argv[2]
    gitdir = os.path.join(repo, ".git")
    path = find_loose(gitdir, resolve(gitdir, name))
    raw = zlib.decompress(open(path, "rb").read())
    header, _, body = raw.partition(b"\0")            # header is "<type> <size>"
    typ, size = header.decode().split(" ")
    print("file    :", os.path.relpath(path, repo))
    print("header  : %r  (then a NUL byte, then %s bytes of body)" % (header.decode(), size))
    print("type    :", typ)
    print("size    :", size, "(matches body length: %s)" % (int(size) == len(body)))
    if typ == "commit":
        head = body.split(b"\n\n", 1)[0].decode()
        for line in head.splitlines():
            if line.split(" ")[0] in ("tree", "parent", "author", "committer"):
                print("  " + line)
        print("  message:", body.split(b"\n\n", 1)[1].decode().rstrip())
    elif typ == "tree":
        i = 0
        while i < len(body):                            # entry = "<mode> <name>\0" + 20 raw bytes
            sp = body.index(b" ", i)
            nul = body.index(b"\0", sp)
            mode, ename = body[i:sp].decode(), body[sp + 1:nul].decode()
            oid = body[nul + 1:nul + 21].hex()
            print("  %6s %s  %s" % (mode, oid, ename))
            i = nul + 21
    elif typ == "blob":
        for line in body.decode(errors="replace").splitlines()[:5]:
            print("  | " + line)

main()
