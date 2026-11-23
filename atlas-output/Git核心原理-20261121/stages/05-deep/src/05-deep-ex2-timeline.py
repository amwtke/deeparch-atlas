#!/usr/bin/env python3
"""把 strace(-ttt) 和 GIT_TRACE2_PERF / GIT_TRACE_PERFORMANCE 的时间合到一张表里。
用法: timeline.py <strace文件> <trace2_perf文件> <trace_performance文件>
两种日志用的都是同一个系统时钟(CLOCK_REALTIME): strace 给的是 epoch 秒, trace2 perf 行首是本地时间 HH:MM:SS.ffffff,
这里把 trace2 的时间转成 epoch 再合并. 表里每行的"函数"列是人工对应的(依据 D2-c-* 日志里的调用栈), 不是程序自动得到的.
"""
import re, sys, time, datetime
st_path, perf_path, perfm_path = sys.argv[1:4]
today = datetime.date.today()
def hms(s):
    h, m, rest = s.split(":"); sec, us = rest.split(".")
    d = datetime.datetime(today.year, today.month, today.day, int(h), int(m), int(sec), int(us))
    return time.mktime(d.timetuple()) + int(us) / 1e6
# ---- strace
rx = re.compile(r'^(\d+)\s+(\d+\.\d+)\s+(\w+)\((.*)\)\s+=\s+(-?\d+|\?)(.*)$')
WD = re.compile(r'/home/lima.guest/lab/deep/ex2/work/[^/>"]+/?')
S = []
for ln in open(st_path, errors="replace"):
    m = rx.match(ln.rstrip("\n"))
    if m:
        pid, ts, sc, a, ret, tail = m.groups()
        S.append(dict(t=float(ts), sc=sc, a=re.sub(r"AT_FDCWD<[^>]*>", "AT_FDCWD", WD.sub("", a)), ret=ret))
t0 = S[0]["t"]
# ---- trace2 perf
P = []
for ln in open(perf_path):
    f = [x.strip() for x in ln.split("|")]
    if len(f) < 9: continue
    P.append(dict(t=hms(f[0].split()[0]), ev=f[3], cat=f[7], label=f[8], msg=f[8], trel=f[6]))
# ---- trace_performance (行首时间是"结束"时刻, 行里有耗时)
Q = {}
for ln in open(perfm_path):
    m = re.match(r'^(\d\d:\d\d:\d\d\.\d+)\s+\S+\s+performance: ([\d.]+) s:\s+(.*)$', ln.strip())
    if m:
        end = hms(m.group(1)); dur = float(m.group(2)); lab = m.group(3).strip()
        Q.setdefault(lab.split(" ")[0] if not lab.startswith("read cache") else "read", []).append((end - dur, end, dur, lab))
def us(t): return int(round((t - t0) * 1e6))
def find(pred, start=0):
    for i in range(start, len(S)):
        if pred(S[i]): return i
    raise SystemExit("没找到符合条件的系统调用 (已匹配 %d 行之后, 起点下标 %d)" % (len(rows), start))
def has(*subs): return lambda r: all(s in r["a"] for s in subs)
rows = []; pos = 0
def add(t, what, func, sc): rows.append((t, what, func, sc))
def sys_row(pred, what, func, label=None):
    global pos
    i = find(pred, pos); pos = i + 1
    r = S[i]; add(r["t"], what, func, label or "%s(%s)" % (r["sc"], r["a"].split(",")[1].strip() if r["sc"] == "openat" else r["a"].split(",")[0] if r["sc"] != "write" else r["a"][:0] + "fd, ..., size=" + r["ret"]))
    return i
def perf_row(ev, label_has, what, func, which=0, enter=True):
    c = [p for p in P if p["ev"] == ev and label_has in p["label"] + p["msg"]]
    p = c[which]; add(p["t"], what, func, "(trace2 %s)" % ev)
sys_row(lambda r: r["sc"] == "execve", "进程启动", "execve (git.c main)", "execve(git)")
sys_row(has('refs/heads/feature') , "按名字读 feature 的分支文件(取得提交名)", "setup_new_branch_info_and_source_tree → setup_branch_path → repo_dwim_ref (checkout.c:755)", "openat(.git/refs/heads/feature)")
sys_row(lambda r: r["sc"] == "openat" and ".git/index.lock" in r["a"] and "O_CREAT" in r["a"], "创建 index.lock (抢到 index 的写锁)", "merge_working_tree → repo_hold_locked_index (checkout.c:798)", "openat(.git/index.lock, O_CREAT|O_EXCL)")
perf_row("region_enter", "do_read_index", "读入 index", "repo_read_index_preload → do_read_index (read-cache.c:2364)", 0)
sys_row(has('.git/objects/f6/490b8'), "打开当前提交的根目录树", "merge_working_tree → repo_parse_tree_indirect (checkout.c:845)", "openat(objects/f6/490b8…)=tree(root of main)")
perf_row("region_enter", "label:unpack_trees", "进入 unpack_trees", "unpack_trees (unpack-trees.c:1905)", 0)
perf_row("region_leave", "traverse_trees", "遍历结束(6 个路径都已判完)", "traverse_trees 返回", 0)
q = Q["check_updates"][0]; add(q[0], "check_updates 开始 (起点=结束时刻-耗时)", "check_updates (unpack-trees.c:424)", "(trace_performance)")
sys_row(has('docs/guide.md') if False else (lambda r: r["sc"] == "unlinkat" and r["a"].startswith('AT_FDCWD, "docs/guide.md"')), "删除 docs/guide.md", "unlink_entry → remove_or_warn → unlink_or_warn (entry.c:595)", "unlinkat(docs/guide.md)")
sys_row(lambda r: r["sc"] == "unlinkat" and r["a"].startswith('AT_FDCWD, "docs"') and "AT_REMOVEDIR" in r["a"], "删除空目录 docs", "remove_scheduled_dirs → do_remove_scheduled_dirs (symlinks.c:283)", "unlinkat(docs, AT_REMOVEDIR)")
sys_row(lambda r: r["sc"] == "openat" and 'src/main.c' in r["a"] and "O_CREAT" in r["a"], "新建 src/main.c (旧文件已先被 unlink)", "checkout_entry_ca → write_entry → create_file (entry.c:86)", "openat(src/main.c, O_WRONLY|O_CREAT|O_EXCL)")
sys_row(lambda r: r["sc"] == "write" and r["ret"] == "106", "写入 src/main.c 的内容 106 字节", "write_entry → write_in_full (entry.c:388)", "write(…, 106)")
sys_row(lambda r: r["sc"] == "mkdirat" and 'src/net' in r["a"], "创建目录 src/net", "create_directories (entry.c:19)", "mkdirat(src/net, 0777)")
sys_row(lambda r: r["sc"] == "write" and r["ret"] == "41", "写入 src/net/socket.c 的内容 41 字节", "write_entry → write_in_full (entry.c:388)", "write(…, 41)")
q = Q["check_updates"][0]; add(q[1], "check_updates 结束", "check_updates 返回 (unpack-trees.c:513)", "(trace_performance)")
perf_row("region_enter", "do_write_index", "开始写新 index (写进 index.lock)", "write_locked_index → do_write_index (read-cache.c:3148)", 0)
sys_row(lambda r: r["sc"] == "renameat" and "index.lock" in r["a"], "index.lock 改名为 index (新 index 生效)", "commit_locked_index → commit_lock_file (lockfile.c:206)", "renameat(index.lock → index)")
sys_row(lambda r: r["sc"] == "openat" and "HEAD.lock" in r["a"] and "O_CREAT" in r["a"], "创建 HEAD.lock", "refs_update_symref → lock_raw_ref → hold_lock_file_for_update_timeout", "openat(.git/HEAD.lock, O_CREAT|O_EXCL)")
sys_row(lambda r: r["sc"] == "write" and r["ret"] == "163", "往 logs/HEAD 追加一行 reflog (163 字节)", "files_log_ref_write → log_ref_write_fd (files-backend.c:1918)", "write(logs/HEAD, 163)")
sys_row(lambda r: r["sc"] == "renameat" and "HEAD.lock" in r["a"], "HEAD.lock 改名为 HEAD (HEAD 指向 feature)", "commit_ref → commit_lock_file (files-backend.c:1795)", "renameat(HEAD.lock → HEAD)")
sys_row(lambda r: r["sc"] == "write" and r["ret"] == "29", "向 stderr 打印 Switched to branch 'feature'", "update_refs_for_switch (checkout.c:1050)", "write(2, 29)")
e = [p for p in P if p["ev"] == "exit"][0]; add(e["t"], "命令退出 (exit code 0)", "handle_builtin (git.c:782)", "(trace2 exit)")
rows.sort(key=lambda r: r[0])
print("# 说明: 本表来自同一次运行, strace 会让每个系统调用慢几十微秒, 所以总时长远大于不开 strace 的运行, 见本日志后半段 B 次的各区域耗时")
print("# %-9s | %-44s | %-70s | %s" % ("us(自execve)", "发生了什么", "函数", "系统调用/事件"))
prev = None
for t, what, func, sc in rows:
    print("  %9d | %-44s | %-70s | %s" % (us(t), what, func, sc))
print("# 行数: %d" % len(rows))
