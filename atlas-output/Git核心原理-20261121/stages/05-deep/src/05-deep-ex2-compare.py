#!/usr/bin/env python3
"""把 05-mini-switch.py 的预测和真实 git 的行为(strace + 退出码 + 提示信息)逐项对照。
用法: compare.py <mini输出文件> <strace文件> <退出码> <git的stderr文件> <git的stdout文件>
真实行为从 strace 里取: 工作区里 openat(O_CREAT) = 写出的文件; unlinkat(无 AT_REMOVEDIR) 成功 = 删除的文件; unlinkat(AT_REMOVEDIR) 成功 = 删掉的目录; mkdirat 成功 = 新建的目录。
"""
import re, sys
mini, st, rc, errf, outf = sys.argv[1:6]
pred = {"WRITE": set(), "REMOVE": set(), "RMDIR": set(), "MKDIR": set(), "CARRIED": set()}; pcode = None; pmsg = ""
for ln in open(mini):
    m = re.match(r'^(WRITE|REMOVE|RMDIR|MKDIR|CARRIED)\s+\([^)]*\)\s*:\s*(.*)$', ln.rstrip())
    if m:
        pred[m.group(1)] = {re.sub(r' \[.*\]$', '', x.strip()) for x in m.group(2).split(",") if x.strip() and x.strip() != "-"}
    if ln.startswith("exit code:"): pcode = int(ln.split()[2])
    if ln.startswith("message  :"): pmsg = ln.split(":", 1)[1]
act = {"WRITE": set(), "UNLINK": set(), "RMDIR": set(), "MKDIR": set()}
WD = re.compile(r'/home/lima.guest/lab/deep/ex2/work/[^/>"]+/?')
rx = re.compile(r'^\d+\s+(?:\d+\.\d+\s+)?(\w+)\((.*)\)\s+=\s+(-?\d+)')
nlines = 0
for ln in open(st, errors="replace"):
    nlines += 1
    m = rx.match(ln)
    if not m: continue
    sc, a, ret = m.group(1), re.sub(r"AT_FDCWD<[^>]*>", "AT_FDCWD", WD.sub("", m.group(2))), int(m.group(3))
    q = re.findall(r'"((?:[^"\\]|\\.)*)"', a)
    if not q or ret < 0 or q[0].startswith(".git") or q[0].startswith("/"): continue
    if sc == "openat" and "O_CREAT" in a: act["WRITE"].add(q[0])
    elif sc == "unlinkat" and "AT_REMOVEDIR" in a: act["RMDIR"].add(q[0])
    elif sc == "unlinkat": act["UNLINK"].add(q[0])
    elif sc == "mkdirat": act["MKDIR"].add(q[0])
print("# parsed strace lines: %d ; actual creates=%d unlinks=%d rmdirs=%d mkdirs=%d" % (nlines, len(act["WRITE"]), len(act["UNLINK"]), len(act["RMDIR"]), len(act["MKDIR"])))
amsg = open(errf).read()
def row(name, p, a, note=""):
    ok = "MATCH   " if p == a else "MISMATCH"
    print("%s %-7s predicted=%s  actual=%s%s" % (ok, name, sorted(p), sorted(a), note))
row("WRITE", pred["WRITE"], act["WRITE"])
row("REMOVE", pred["REMOVE"], act["UNLINK"], "   [actual unlink set also contains every file git replaced: %s]" % sorted(act["UNLINK"] - pred["REMOVE"]) if act["UNLINK"] != pred["REMOVE"] else "")
row("RMDIR", pred["RMDIR"], act["RMDIR"])
row("MKDIR", pred["MKDIR"], act["MKDIR"])
row("CARRIED", pred["CARRIED"], {l.split("\t", 1)[1].strip() for l in open(outf) if l.startswith("M\t")}, "   [actual = 'M<TAB>path' lines on stdout]")
print("%s %-7s predicted=%s  actual=%s" % ("MATCH   " if pcode == int(rc) else "MISMATCH", "EXIT", pcode, rc))
paths = re.findall(r'(\S+)$', pmsg.strip())
if pcode == 0:
    print("actual stderr: %r" % amsg.strip())
else:
    first = pmsg.strip().split(": ")[-1].split()
    ok = all(("\t" + p) in amsg for p in first) and "would be overwritten by checkout" in amsg
    print("%s %-7s predicted refused files=%s ; actual stderr=%r" % ("MATCH   " if ok else "MISMATCH", "MESSAGE", first, amsg.strip()))
