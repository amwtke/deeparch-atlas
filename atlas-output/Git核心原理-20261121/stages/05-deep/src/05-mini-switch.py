#!/usr/bin/env python3
"""mini-switch: 只用 git read-tree 手册里的两树规则, 预测 `git checkout <分支>` 会对每个路径做什么(不改动任何文件)。
用法: 05-mini-switch.py <仓库目录> <目标分支>
输入: H=当前提交里的条目, I=index 里的条目, M=目标分支里的条目, 以及工作区文件是否和 index 一致。
读取只用: git ls-tree -r / git ls-files -s / git hash-object。规则编号对应手册表格的行号(见 unpack-trees.c 里 twoway_merge 的注释 "4 and 5" 等)。
不处理: 子模块、符号链接、目录/文件冲突、稀疏检出、unmerged 条目、--merge/--force。
"""
import os, subprocess, sys

def git(repo, *a):
    return subprocess.run(["git", "-C", repo, *a], capture_output=True, text=True, check=True).stdout

def read_tree(repo, rev):                       # {路径: (模式, 对象名)}
    d = {}
    for ln in git(repo, "ls-tree", "-r", rev).splitlines():
        meta, path = ln.split("\t", 1); mode, _, oid = meta.split()
        d[path] = (mode, oid)
    return d

def read_index(repo):
    d = {}
    for ln in git(repo, "ls-files", "-s").splitlines():
        meta, path = ln.split("\t", 1); mode, oid, stage = meta.split()
        if stage != "0": sys.exit("有 unmerged 条目, 本程序不处理")
        d[path] = (mode, oid)
    return d

def wt_state(repo, path, ientry):               # 'missing' / 'clean' / 'dirty'(和 index 不一致) / 'untracked-present'
    full = os.path.join(repo, path)
    if not os.path.lexists(full): return "missing"
    if ientry is None: return "untracked-present"
    oid = git(repo, "hash-object", "--", path).strip()
    return "clean" if oid == ientry[1] else "dirty"

def decide(H, I, M, wt):
    """返回 (动作, 手册行号, 原因)。wt 为 'clean'/'missing' 时视为和 index 一致(verify_uptodate 对不存在的文件放行)。"""
    same = lambda a, b: a is not None and b is not None and a == b
    ok = wt in ("clean", "missing")
    if I is not None:
        if H is None and M is None: return "keep", "4/5", "只在 index 里"
        if H is None:                                           # M 存在
            return ("keep", "6/7", "index 已等于目标") if same(I, M) else ("refuse", "8/9", "index 里的新增和目标不同")
        if M is None:                                           # H 存在
            if same(I, H): return ("remove", "10", "目标里没有") if ok else ("refuse", "11", "要删除的文件有本地修改")
            return "refuse", "12/13", "index 和当前提交不同, 目标要删除"
        if same(H, M): return "keep", "14/15", "两个提交里相同: 保持 index, 工作区文件不动"
        if same(I, M): return "keep", "18/19", "index 已等于目标"
        if same(I, H): return ("write", "20", "目标版本替换当前版本") if ok else ("refuse", "21", "要替换的文件有本地修改")
        return "refuse", "16/17", "index 与两个提交都不同"
    if H is None and M is not None:                             # 行 1
        return ("refuse", "1+absent", "工作区有未跟踪的同名文件会被覆盖") if wt == "untracked-present" else ("write", "1", "目标新增")
    if H is not None and M is None: return "keep", "2", "index 里已暂存删除, 保持"
    return ("keep", "3", "两提交相同, 保持 index 的暂存删除") if same(H, M) else ("refuse", "3", "暂存删除但两提交不同")

def main(repo, target):
    H, I, M = read_tree(repo, "HEAD"), read_index(repo), read_tree(repo, target)
    plan = {}
    print("%-18s %-9s %-9s %-9s %-9s %-7s %-5s %s" % ("path", "H", "I", "M", "worktree", "action", "row", "why"))
    for p in sorted(set(H) | set(I) | set(M)):
        wt = wt_state(repo, p, I.get(p))
        act, row, why = decide(H.get(p), I.get(p), M.get(p), wt)
        plan[p] = (act, wt)
        f = lambda e: (e[1][:7] if e else "-")
        print("%-18s %-9s %-9s %-9s %-9s %-7s %-5s %s" % (p, f(H.get(p)), f(I.get(p)), f(M.get(p)), wt, act, row, why))
    refused = [p for p, (a, _) in plan.items() if a == "refuse"]
    writes = [p for p, (a, _) in plan.items() if a == "write"]
    removes = [p for p, (a, _) in plan.items() if a == "remove"]
    print("\n== predicted result ==")
    if refused:
        print("exit code: 1   nothing is written or removed")
        print("message  : error: Your local changes to the following files would be overwritten by checkout: " + " ".join(refused))
        return
    print("exit code: 0")
    print("WRITE  (create/replace): " + (", ".join("%s%s" % (p, " [file exists now: git replaces it]" if plan[p][1] != "missing" else "") for p in writes) or "-"))
    print("REMOVE (unlink)        : " + (", ".join(removes) or "-"))
    kept = {p for p, (a, _) in plan.items() if a == "write" or (a == "keep" and p in I)}          # 切换后仍在 index 里的路径
    gone, mk = set(), set()
    for p in removes:                                                          # 删除后会变空的目录: 其下所有现存文件都在 removes 里
        d = os.path.dirname(p)
        while d:
            left = [os.path.join(dp, n) for dp, dn, fn in os.walk(os.path.join(repo, d)) for n in fn]
            left = [os.path.relpath(x, repo) for x in left]
            if all(x in removes for x in left): gone.add(d)
            d = os.path.dirname(d)
    for p in writes:
        d = os.path.dirname(p)
        while d:
            if not os.path.isdir(os.path.join(repo, d)): mk.add(d)
            d = os.path.dirname(d)
    print("RMDIR  (become empty)  : " + (", ".join(sorted(gone)) or "-"))
    print("MKDIR  (do not exist)  : " + (", ".join(sorted(mk)) or "-"))
    carried = [p for p, (a, w) in plan.items() if a == "keep" and w == "dirty"]
    print("CARRIED (stay modified): " + (", ".join(carried) or "-"))
    print("index after            : " + ", ".join(sorted(kept)))

if __name__ == "__main__":
    if len(sys.argv) != 3: sys.exit(__doc__)
    main(os.path.abspath(sys.argv[1]), sys.argv[2])
