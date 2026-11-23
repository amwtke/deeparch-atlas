#!/usr/bin/env python3
"""用 git 的底层命令(只读写对象,不动分支)实现 merge 与 rebase 的核心, 对照 git 自己的结果。
用法: 05-mini-merge-rebase.py <merge|rebase> [仓库目录]
三路合并只做到路径一级: 三个版本的对象名逐路径比较,
  两边相同 -> 取它;  只有一边改 -> 取改的那边;  两边都改 -> 调 git merge-file 合并内容。
"""
import os, subprocess, sys, tempfile

def git(*args, inp=None, env=None):
    e = dict(os.environ, **(env or {}))
    r = subprocess.run(["git", *args], input=inp, capture_output=True, env=e)
    if r.returncode not in (0, 1) or (r.returncode == 1 and args[0] != "merge-file"):
        sys.exit("git %s 失败: %s" % (" ".join(args), r.stderr.decode()))
    return r.stdout, r.returncode

def out(*args, **kw):
    return git(*args, **kw)[0].decode().strip()

# ---- 树 <-> 扁平字典 {路径: (模式, 对象名)} ----
def flat(tree):
    d = {}
    for ent in git("ls-tree", "-r", "-z", tree)[0].split(b"\0"):
        if ent:
            meta, path = ent.decode().split("\t", 1)
            mode, _type, oid = meta.split()
            d[path] = (mode, oid)
    return d

def write_tree(d, prefix=""):
    """把扁平字典按目录层层 git mktree, 返回根树的对象名"""
    ents, subdirs = [], {}
    for path, mo in d.items():
        head, _, rest = path.partition("/")
        if rest:
            subdirs.setdefault(head, {})[rest] = mo
        else:
            ents.append("%s blob %s\t%s" % (mo[0], mo[1], head))
    for name, sub in subdirs.items():
        ents.append("040000 tree %s\t%s" % (write_tree(sub), name))
    return out("mktree", inp=("\n".join(ents) + "\n").encode())

# ---- (1) 三路合并, 路径级 ----
def three_way(base_tree, ours_tree, theirs_tree, log):
    B, O, T = flat(base_tree), flat(ours_tree), flat(theirs_tree)
    result = {}
    for path in sorted(set(B) | set(O) | set(T)):
        b, o, t = B.get(path), O.get(path), T.get(path)
        if o == t:                       # 两边一样(含两边都删)
            r, why = o, "两边相同"
        elif b == o:                     # 只有 theirs 改了(含新增/删除)
            r, why = t, "只有 theirs 改了, 取 theirs"
        elif b == t:                     # 只有 ours 改了
            r, why = o, "只有 ours 改了, 取 ours"
        elif b and o and t:              # 两边都改了同一个文件 -> 内容级三路合并
            r, why = (o[0], content_merge(b[1], o[1], t[1])), "两边都改了, 调 git merge-file"
        else:
            sys.exit("冲突(本程序不处理): " + path)
        log("  %-12s base=%s ours=%s theirs=%s -> %s  (%s)" % (
            path, *(x[1][:7] if x else "-------" for x in (b, o, t)), r[1][:7] if r else "删除", why))
        if r:
            result[path] = r
    return write_tree(result)

def content_merge(b, o, t):
    with tempfile.TemporaryDirectory() as d:
        paths = []
        for name, oid in (("ours", o), ("base", b), ("theirs", t)):
            p = os.path.join(d, name)
            open(p, "wb").write(git("cat-file", "blob", oid)[0])
            paths.append(p)
        merged, rc = git("merge-file", "-p", *paths)
        if rc != 0:
            sys.exit("文件内容有冲突, 本程序不处理")
    return out("hash-object", "-w", "--stdin", inp=merged)

def tree_of(c):
    return out("rev-parse", c + "^{tree}")

# ---- (2) merge: 只调一次 three_way, 提交有两个父亲 ----
def do_merge(env):
    ours, theirs = out("rev-parse", "main"), out("rev-parse", "topic")
    base = out("merge-base", ours, theirs)
    print("merge base =", base[:7], " ours =", ours[:7], " theirs =", theirs[:7])
    tree = three_way(tree_of(base), tree_of(ours), tree_of(theirs), print)
    c = out("commit-tree", tree, "-p", ours, "-p", theirs, "-m", "merge topic", env=env)
    return [("merge", tree, c)]

# ---- (3) rebase: topic 上 merge base 之后的每个提交依次重放, 每次一个父亲, 抄原作者 ----
def do_rebase(env):
    cur = out("rev-parse", "main")
    res = []
    for c in out("rev-list", "--reverse", "--topo-order", "main..topic").split():
        parent = out("rev-parse", c + "^")
        print("pick %s: 三路合并 (base=%s的树, ours=当前%s的树, theirs=%s的树)" % (c[:7], parent[:7], cur[:7], c[:7]))
        tree = three_way(tree_of(parent), tree_of(cur), tree_of(c), print)
        raw = out("cat-file", "commit", c)
        header, _, msg = raw.partition("\n\n")
        a = [l for l in header.split("\n") if l.startswith("author ")][0]   # author lab <e-mail> 秒数 时区
        name, rest = a[len("author "):].split(" <", 1)
        email, when = rest.split("> ", 1)
        e = dict(env, GIT_AUTHOR_NAME=name, GIT_AUTHOR_EMAIL=email, GIT_AUTHOR_DATE="@" + when)
        cur = out("commit-tree", tree, "-p", cur, inp=(msg + "\n").encode(), env=e)
        res.append(("pick " + c[:7], tree, cur))
    return res

if __name__ == "__main__":
    what = sys.argv[1]
    if len(sys.argv) > 2:
        os.chdir(sys.argv[2])
    when = {"merge": "2026-11-22T10:09:00+08:00", "rebase": "2026-11-22T10:10:00+08:00"}[what]
    env = {"GIT_COMMITTER_DATE": when}
    if what == "merge":
        env["GIT_AUTHOR_DATE"] = when
    for name, tree, commit in (do_merge if what == "merge" else do_rebase)(env):
        print("RESULT %-12s tree=%s commit=%s" % (name, tree, commit))
