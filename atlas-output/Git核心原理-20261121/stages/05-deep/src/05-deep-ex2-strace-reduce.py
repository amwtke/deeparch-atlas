#!/usr/bin/env python3
"""把 strace -ttt -f -y 的输出缩减为仓库相关的系统调用。
用法: strace-reduce.py <strace文件> [--labels <oid标签文件>] [--digest]
默认输出缩减后的逐条记录: 序号 / 距第一条的微秒数 / 调用 / 参数 [/ 标注]
--digest 另外输出"顺序摘要": 只列对象文件打开、工作区文件的创建/改写/删除、目录创建/删除、锁文件的创建与改名。
"""
import re, sys
args = sys.argv[1:]
labels = {}
if "--labels" in args:
    for ln in open(args[args.index("--labels") + 1]):
        oid, _, lab = ln.rstrip("\n").partition(" ")
        labels[oid] = lab
digest = "--digest" in args
path = args[0]
line_re = re.compile(r'^(\d+)\s+(\d+\.\d+)\s+(\w+)\((.*)\)\s+=\s+(-?\d+|\?)(.*)$')
fdpath = re.compile(r'(\d+)<([^>]*)>')
WANT = {"openat", "open", "mkdirat", "mkdir", "unlinkat", "unlink", "rmdir", "rename", "renameat", "renameat2",
        "linkat", "link", "write", "pwrite64", "fsync", "fdatasync", "newfstatat", "stat", "lstat", "statx",
        "symlinkat", "fchmodat", "utimensat", "execve"}
rows = []; t0 = None; fdmap = {}; nstat_git = 0
WD = re.compile(r'^/home/lima.guest/lab/deep/ex2/work/[^/]+/?')
def norm(p): return WD.sub(lambda m: "", p) or "."
def strs(a): return [norm(x) for x in re.findall(r'"((?:[^"\\]|\\.)*)"', a)]
def objlabel(p):
    m = re.match(r'\.git/objects/([0-9a-f]{2})/([0-9a-f]{38,62})$', p)
    if not m: return ""
    oid = m.group(1) + m.group(2)
    return "对象 %s %s" % (oid[:7], labels.get(oid, "?"))
for ln in open(path, errors="replace"):
    m = line_re.match(ln.rstrip("\n"))
    if not m: continue
    pid, ts, sc, a, ret, tail = m.groups(); ts = float(ts)
    if t0 is None: t0 = ts
    us = int(round((ts - t0) * 1e6))
    if sc == "openat" and ret.lstrip("-").isdigit() and int(ret) >= 0:
        s = strs(a); 
        if s: fdmap[(pid, ret)] = s[0]
    if sc not in WANT: continue
    s = strs(a)
    if sc == "write":
        m2 = fdpath.match(a)
        if not m2: continue
        p = fdmap.get((pid, m2.group(1)), m2.group(2))
        if p.startswith("/") and "/.git/" not in p and not re.match(r'/home/lima.guest/lab/deep/ex2/work/', p): continue
        p = re.sub(r'^/home/lima.guest/lab/deep/ex2/work/[^/]+/', '', p)
        rows.append((us, pid, "write", "fd=%s %s size=%s" % (m2.group(1), p, ret), objlabel(p)))
        continue
    if sc in ("fsync", "fdatasync"):
        m2 = fdpath.match(a)
        p = re.sub(r'^/home/lima.guest/lab/deep/ex2/work/[^/]+/', '', m2.group(2)) if m2 else a
        rows.append((us, pid, sc, p, "")); continue
    if sc == "execve":
        rows.append((us, pid, sc, s[0] if s else "", "")); continue
    if not s: continue
    p = s[0] if sc not in ("renameat", "renameat2", "linkat", "unlinkat", "mkdirat", "newfstatat", "statx", "openat", "fchmodat", "utimensat", "symlinkat") else (s[0] if sc not in ("renameat","renameat2","linkat") else s[0])
    if p.startswith("/"): continue          # 系统库、/proc、/etc 等
    isgit = p.startswith(".git") or p == ".git"
    if sc in ("newfstatat", "stat", "lstat", "statx"):
        if isgit: nstat_git += 1; continue
    flags = a
    if sc in ("rename", "renameat", "renameat2", "linkat", "link"):
        desc = " -> ".join(s[:2])
    else:
        desc = p
    extra = ""
    if sc == "openat":
        fl = re.findall(r'\b(O_[A-Z_|]+)', a); desc += "  " + (fl[0] if fl else ""); extra = objlabel(p)
        if ret.startswith("-"): desc += "  => " + tail.strip().split()[0] if tail.strip() else ""
    if sc in ("unlinkat",):
        desc += "  (rmdir)" if "AT_REMOVEDIR" in a else "  (unlink)"
    if sc in ("mkdirat", "mkdir"):
        mm = re.search(r'(0[0-7]{3})\s*$', a); desc += "  mode=" + (mm.group(1) if mm else "")
    if sc in ("newfstatat",):
        desc += "  lstat" if "AT_SYMLINK_NOFOLLOW" in a else "  stat"
        if ret.startswith("-"): desc += "  => ENOENT"
    if ret.startswith("-") and sc not in ("openat", "newfstatat"): desc += "  => " + (tail.strip().split() or ["error"])[0]
    rows.append((us, pid, sc, desc, extra))
# 输出
print("# strace 缩减: 保留仓库相关调用; 忽略对 .git 下路径的 stat(共 %d 次) 以及系统库/proc 路径" % nstat_git)
print("# 序号 | 距首条(us) | pid | 调用 | 参数 | 标注")
for i, (us, pid, sc, desc, extra) in enumerate(rows, 1):
    print("%3d | %8d | %s | %-9s | %s%s" % (i, us, pid, sc, desc, (" | " + extra) if extra else ""))
if digest:
    print("\n# ===== 顺序摘要 =====")
    k = 0
    for (us, pid, sc, desc, extra) in [(r[0], r[1], r[2], r[3], r[4]) for r in rows]:
        tag = None
        if sc == "openat" and extra and "=> " not in desc: tag = "读 " + extra
        elif sc == "openat" and "O_CREAT" in desc:
            tag = ("创建锁文件 " if desc.split()[0].endswith(".lock") else "创建/打开写入 ") + desc.split()[0]
        elif sc == "openat" and desc.split()[0].startswith(".git/logs"): tag = "打开 reflog " + desc
        elif sc == "unlinkat" and "=> ENOENT" in desc: tag = None
        elif sc == "unlinkat": tag = ("删除目录 " if "(rmdir)" in desc else "删除文件 ") + desc.split()[0]
        elif sc in ("mkdirat", "mkdir"): tag = "创建目录 " + desc.split()[0]
        elif sc in ("rename", "renameat", "renameat2"): tag = "改名 " + desc
        elif sc == "write" and not desc.split()[1].startswith(".git/objects"): tag = "写 " + desc
        elif sc in ("fsync", "fdatasync"): tag = sc + " " + desc
        if tag:
            if "=> " in desc and sc != "openat": tag += "  [失败]"
            k += 1; print("%3d | %8d us | %s" % (k, us, tag))
