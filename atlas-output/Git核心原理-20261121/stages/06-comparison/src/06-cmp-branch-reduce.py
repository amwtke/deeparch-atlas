#!/usr/bin/env python3
"""strace -f -ttt -yy -s 256 的原始输出 -> 文件级事件缩减。
用法: reduce.py <raw> --map 前缀=标签 [--map ...] [--cwd 起始目录] [--summary] [--cap N] [--list-max N]
缩减规则:
  - 只保留路径落在 --map 前缀之下的文件调用(其余如 /usr /lib /etc /proc 丢弃), 路径换成 标签/相对路径
  - openat/open: 路径、flags、成功或错误码; read/write/pread/pwrite 在文件上: 连续同路径同方向合并成 "N 次共 B 字节"(不记内容)
  - 套接字(TCP/socket)上的 read/write/send/recv/sendto/recvfrom/sendmsg/recvmsg: 连续同方向合并成 "N 次共 B 字节"
  - rename unlink rmdir mkdir link symlink fsync fdatasync ftruncate connect execve 逐条保留
  - --summary 只打印汇总, 不打印逐条列表; --list-max 限制逐条列表行数(超过就截断并说明)
最后一行 TOTAL 给出可 grep 的数字。
"""
import re, sys, argparse, collections, posixpath
ap = argparse.ArgumentParser()
ap.add_argument("raw"); ap.add_argument("--map", action="append", default=[])
ap.add_argument("--cwd", default="/"); ap.add_argument("--summary", action="store_true")
ap.add_argument("--cap", type=int, default=30); ap.add_argument("--list-max", type=int, default=300)
a = ap.parse_args()
maps = [m.split("=", 1) for m in a.map]
def label(p):
    for pre, lab in maps:
        if p == pre: return lab
        if p.startswith(pre + "/"): return lab + p[len(pre):]
    return None
cwd = a.cwd
pend = {}; pids = {}
def pid_s(p):
    if p not in pids: pids[p] = "P%d" % (len(pids) + 1)
    return pids[p]
line_re = re.compile(r'^(\d+)\s+(\d+\.\d+)\s+(.*)$')
call_re = re.compile(r'^(\w+)\((.*)\)\s+=\s+(-?\d+|\?|0x[0-9a-f]+)(.*)$')
fd_re = re.compile(r'^(\d+)<(.*?)>(?:,|$)')
strs_re = re.compile(r'"((?:[^"\\]|\\.)*)"')
events = []   # [kind, target, extra...]
def add(kind, target, nbytes=0, detail=""):
    if events and events[-1][0] == kind and events[-1][1] == target and kind in ("read","write","sock-send","sock-recv"):
        events[-1][2] += 1; events[-1][3] += nbytes; return
    events.append([kind, target, 1, nbytes, detail, None])
opens = collections.Counter(); open_fail = collections.Counter(); created = []; wr = collections.OrderedDict()
rd = collections.OrderedDict(); socks = collections.OrderedDict()
unl = []; rmd = []; mk = []; ren = []
def is_sock(p): return p.startswith("TCP:") or p.startswith("socket:") or p.startswith("UNIX") or p.startswith("UDP")
def fdinfo(args):
    m = fd_re.match(args); return (m.group(1), m.group(2)) if m else (None, None)
def resolve(p, base=None):
    if not p.startswith("/"): p = (base or cwd) + "/" + p
    return posixpath.normpath(p)
def at_base(args):
    # *at 调用的第一个参数: AT_FDCWD 或 N<dir>
    if args.startswith("AT_FDCWD"): return None
    fd, p = fdinfo(args); return p
for ln in open(a.raw, errors="replace"):
    ln = ln.rstrip("\n")
    m = line_re.match(ln)
    if not m: continue
    pid, ts, rest = m.groups()
    if rest.startswith("+++") or rest.startswith("---"): continue
    if rest.endswith("<unfinished ...>"):
        pend[pid] = rest[:-len(" <unfinished ...>")]; continue
    mm = re.match(r'^<\.\.\. (\w+) resumed>(.*)$', rest)
    if mm:
        if pid not in pend: continue
        rest = pend.pop(pid) + mm.group(2).lstrip()
    c = call_re.match(rest)
    if not c: continue
    sc, args, ret, tail = c.groups()
    fail = ret.startswith("-")
    err = tail.strip().split(" ")[0] if fail else ""
    rv = int(ret) if re.match(r'^-?\d+$', ret) else 0
    P = pid_s(pid)
    if sc == "chdir":
        s = strs_re.findall(args)
        if s and not fail: cwd = resolve(s[0])
        continue
    if sc in ("openat", "open", "creat"):
        s = strs_re.findall(args)
        if not s: continue
        base = at_base(args) if sc == "openat" else None
        p = resolve(s[0], base); lab = label(p)
        if lab is None: continue
        flags = args.split('"')[-1].lstrip(", ").split(",")[0].strip()
        if sc == "creat": flags = "O_CREAT|O_WRONLY|O_TRUNC"
        if fail: open_fail[lab] += 1; add("open", lab, 0, "%s FAIL %s" % (flags, err))
        else:
            opens[lab] += 1
            add("open", lab, 0, flags)
            if "O_CREAT" in flags: created.append((lab, flags))
        continue
    if sc in ("read", "pread64", "readv", "preadv", "write", "pwrite64", "writev", "pwritev",
              "send", "sendto", "sendmsg", "recv", "recvfrom", "recvmsg"):
        fd, p = fdinfo(args)
        if p is None or fail or rv <= 0: continue
        isw = sc.startswith("w") or sc.startswith("pw") or sc.startswith("send")
        if is_sock(p):
            d = socks.setdefault(p, [0, 0, 0, 0])
            if isw: d[0] += 1; d[1] += rv
            else: d[2] += 1; d[3] += rv
            add("sock-send" if isw else "sock-recv", p, rv)
            continue
        if p.startswith("pipe:") or p.startswith("anon_inode") : continue
        lab = label(p)
        if lab is None: continue
        if isw:
            d = wr.setdefault(lab, [0, 0]); d[0] += 1; d[1] += rv
            off = ""
            if sc in ("pwrite64", "pwritev"):
                off = " @" + args.rsplit(",", 1)[-1].strip()
            add("write", lab, rv)
        else:
            d = rd.setdefault(lab, [0, 0]); d[0] += 1; d[1] += rv
            add("read", lab, rv)
        continue
    if sc in ("rename", "renameat", "renameat2"):
        s = strs_re.findall(args)
        if len(s) >= 2 and not fail:
            p1 = resolve(s[0]); p2 = resolve(s[1]); l1 = label(p1); l2 = label(p2)
            if l1 or l2: ren.append((l1, l2)); add("rename", "%s -> %s" % (l1 or p1, l2 or p2))
        continue
    if sc in ("unlink", "unlinkat", "rmdir"):
        s = strs_re.findall(args)
        if not s: continue
        base = at_base(args) if sc == "unlinkat" else None
        p = resolve(s[0], base); lab = label(p)
        if lab is None: continue
        isdir = sc == "rmdir" or "AT_REMOVEDIR" in args
        (rmd if isdir else unl).append((lab, err))
        add("rmdir" if isdir else "unlink", lab, 0, "FAIL " + err if fail else "")
        continue
    if sc in ("mkdir", "mkdirat"):
        s = strs_re.findall(args)
        if not s: continue
        base = at_base(args) if sc == "mkdirat" else None
        p = resolve(s[0], base); lab = label(p)
        if lab is None: continue
        if not fail: mk.append(lab)
        add("mkdir", lab, 0, "FAIL " + err if fail else "")
        continue
    if sc in ("link", "linkat", "symlink", "symlinkat"):
        s = strs_re.findall(args)
        if len(s) >= 2:
            l = label(resolve(s[1])) or label(resolve(s[0]))
            if l: add(sc, "%s -> %s" % (s[0], s[1]))
        continue
    if sc in ("fsync", "fdatasync", "ftruncate"):
        fd, p = fdinfo(args)
        if p and label(p): add(sc, label(p))
        continue
    if sc == "connect":
        fd, p = fdinfo(args)
        mm = re.search(r'sin_port=htons\((\d+)\), sin_addr=inet_addr\("([\d.]+)"\)', args)
        if mm: add("connect", "%s:%s" % (mm.group(2), mm.group(1)), 0, "FAIL " + err if fail else "")
        continue
    if sc == "execve":
        s = strs_re.findall(args)
        if s and not fail: add("execve", s[0])
        continue

out = []
def pr(x=""): print(x)
if not a.summary:
    pr("# 逐条事件(连续同类合并; 编号为缩减后的行号)")
    n = 0
    for k, t, calls, nb, det, _ in events:
        n += 1
        if n > a.list_max:
            pr("# ... 还有 %d 条事件未列出(超过 --list-max %d), 汇总见下" % (len(events) - a.list_max, a.list_max)); break
        if k in ("read", "write"): pr("%4d %-9s %s  %d 次共 %d 字节" % (n, k, t, calls, nb))
        elif k in ("sock-send", "sock-recv"): pr("%4d %-9s %s  %d 次共 %d 字节" % (n, k, t.replace("TCP:", "").replace("[", "").replace("]", ""), calls, nb))
        elif k == "open": pr("%4d %-9s %s  %s" % (n, "openat", t, det))
        else: pr("%4d %-9s %s %s" % (n, k, t, det))
pr("# 汇总")
def top(d, fmt, cap=None):
    cap = cap or a.cap
    items = list(d.items())
    for k, v in items[:cap]: pr(fmt(k, v))
    if len(items) > cap: pr("  ... 另有 %d 项未列出" % (len(items) - cap))
pr("套接字:")
ts = tr = 0
ots = otr = 0
for s, (sc_, sb, rc, rb) in socks.items():
    tcp = s.startswith("TCP:")
    pr("  %s  发 %d 次 %d 字节, 收 %d 次 %d 字节%s" % (s.replace("TCP:", "").replace("[", "").replace("]", ""), sc_, sb, rc, rb, "" if tcp else "  (非 TCP, 不计入合计)"))
    if tcp: ts += sb; tr += rb
    else: ots += sb; otr += rb
pr("  TCP 合计 发 %d 字节, 收 %d 字节; 非 TCP(DNS 等) 发 %d 收 %d" % (ts, tr, ots, otr))
pr("写过的文件(共 %d 个, 路径: 调用次数 字节):" % len(wr)); top(wr, lambda k, v: "  %s: %d 次 %d 字节" % (k, v[0], v[1]))
pr("读过的文件(共 %d 个; 不含套接字):" % len(rd)); top(rd, lambda k, v: "  %s: %d 次 %d 字节" % (k, v[0], v[1]))
tot_open = sum(opens.values())
pr("openat 成功 %d 次, 涉及不同路径 %d 个, 失败 %d 次" % (tot_open, len(opens), sum(open_fail.values())))
pr("openat 次数最多的路径:")
for k, v in opens.most_common(a.cap): pr("  %s: %d" % (k, v))
cr = collections.OrderedDict()
for lab, fl in created: cr[lab] = fl
pr("带 O_CREAT 打开成功的路径(共 %d 个):" % len(cr)); top(cr, lambda k, v: "  %s  %s" % (k, v))
pr("unlink 共 %d 个(失败 %d)" % (len(unl), sum(1 for u in unl if u[1])))
for u, e in unl[:a.cap]: pr("  %s %s" % (u, e))
if len(unl) > a.cap: pr("  ... 另有 %d 项未列出" % (len(unl) - a.cap))
pr("rmdir 共 %d 个: %s" % (len(rmd), ", ".join("%s%s" % (x, (" FAIL " + e) if e else "") for x, e in rmd[:a.cap])))
pr("mkdir 成功 %d 个: %s" % (len(mk), ", ".join(mk[:a.cap])))
pr("rename 共 %d 个" % len(ren))
for r in ren[:a.cap]: pr("  %s -> %s" % r)
if len(ren) > a.cap: pr("  ... 另有 %d 项未列出" % (len(ren) - a.cap))
wcdb = [(k, v) for k, v in wr.items() if k.endswith("/wc.db")]
wcj = [(k, v) for k, v in wr.items() if k.endswith("/wc.db-journal")]
idx = [(k, v) for k, v in wr.items() if k.endswith("/index") or k.endswith("/index.lock")]
workwrites = [(k, v) for k, v in wr.items() if "/.svn/" not in k and "/.git/" not in k and not k.startswith("<REPO>") and not k.startswith("<GITDIR>")]
print("TOTAL sock_sent=%d sock_recv=%d opens_ok=%d opens_distinct=%d open_fail=%d files_created=%d unlinks=%d rmdirs=%d mkdirs=%d renames=%d wcdb_writes=%d wcdb_write_bytes=%d wcdb_journal_writes=%d wcdb_journal_bytes=%d index_write_calls=%d index_write_bytes=%d workfile_writes=%d workfile_write_bytes=%d files_written=%d" % (
    ts, tr, tot_open, len(opens), sum(open_fail.values()), len(cr), len(unl), len(rmd), len(mk), len(ren),
    sum(v[0] for k, v in wcdb), sum(v[1] for k, v in wcdb), sum(v[0] for k, v in wcj), sum(v[1] for k, v in wcj),
    sum(v[0] for k, v in idx), sum(v[1] for k, v in idx), sum(v[0] for k, v in workwrites), sum(v[1] for k, v in workwrites), len(wr)))
