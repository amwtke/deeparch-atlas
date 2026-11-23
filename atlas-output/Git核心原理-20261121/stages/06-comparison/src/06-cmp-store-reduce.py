#!/usr/bin/env python3
"""把 strace -f -yy -ttt 的原始输出缩成文件级事件。
用法: 06-cmp-store-reduce.py [--from T] [--to T] [--t0 T] 标签=原始文件 [标签=原始文件 ...]
 保留: openat/creat(路径在 /lab/cmp/store 下)、read/write/pread64/pwrite64/recvfrom/sendto/sendmsg/recvmsg
       (目标是该目录下的文件,或端口 37xx 的 TCP 套接字,只记返回的字节数)、connect/accept(端口 37xx)、
       rename/unlink/mkdir/rmdir/link/symlink/truncate/ftruncate/fsync/fdatasync/flock、
       对非 sqlite 文件的 fcntl 加锁、clone/fork/execve/exit_group。
 压缩: 同一进程对同一目标连续的同类调用合并成一行 "xN 合计B字节"; sqlite 文件(wc.db、rep-cache.db 及其 -journal)
       上的 fcntl 加锁调用不列出,只算在合并行里(锁的次数记 locks=N)。
 输出每行: +秒(相对 --t0,默认窗口起点) 标签 pid 事件。多个文件按时间合并。
"""
import re, sys, argparse

RUNRE = re.compile(r'/home/lima\.guest/lab/cmp/store/[^/"<>\s,)]+')
ap = argparse.ArgumentParser()
ap.add_argument('--from', dest='t_from', type=float, default=0)
ap.add_argument('--to', dest='t_to', type=float, default=1e18)
ap.add_argument('--t0', type=float, default=None)
ap.add_argument('--nosock', action='store_true')
ap.add_argument('--compact', action='store_true', help='只读 open+read 合成一行; db/transactions/<txn>/ 和 db/txn-protorevs/ 下的文件按文件汇总成一行(开了几次、读写多少字节),临时文件 svn-XXXXXX 除外')
ap.add_argument('files', nargs='+')
a = ap.parse_args()

LINE = re.compile(r'^(\d+)\s+(\d+\.\d+)\s+(.*)$')
CALL = re.compile(r'^(\w+)\((.*)\)\s+=\s+(-?\d+|\?)(.*)$')
FDRE = re.compile(r'^(\d+)<(.*?)>(?=[,)\s]|$)')   # fd<decoration>
SQL = re.compile(r'(wc\.db|rep-cache\.db)(-journal)?$')

def norm(s): return RUNRE.sub('<RUN>', s)

def sock_port(deco):
    m = re.search(r'TCP:\[([\d.]+):(\d+)->([\d.]+):(\d+)\]', deco)
    if m and (37 <= int(m.group(2)) // 100 <= 37 or 37 <= int(m.group(4)) // 100 <= 37):
        return m.group(0)
    m = re.search(r'TCPv6|UNIX', deco)
    return None

def parse(path):
    pend = {}
    for raw in open(path, errors='replace'):
        raw = raw.rstrip('\n')
        m = LINE.match(raw)
        if not m: continue
        pid, ts, rest = m.group(1), float(m.group(2)), m.group(3)
        if rest.endswith('<unfinished ...>'):
            pend[pid] = rest[:-len('<unfinished ...>')]
            continue
        if rest.startswith('<... '):
            r = re.match(r'<\.\.\. \w+ resumed>(.*)$', rest)
            if pid in pend and r:
                rest = pend.pop(pid) + r.group(1)
            else: continue
        if rest.startswith('+++') or rest.startswith('---'):
            if rest.startswith('+++ exited'): yield (pid, ts, 'exit', rest, None)
            continue
        c = CALL.match(rest)
        if not c: continue
        yield (pid, ts, c.group(1), c.group(2), (c.group(3), c.group(4)))

TXN = re.compile(r'<RUN>/repo/db/(transactions/[^/]+|txn-protorevs)/([^/]+)$')
def compact(agg):
    res = []; summ = {}
    i = 0
    while i < len(agg):
        e = agg[i]
        # 只读 open + 紧随的 read
        if e['k'] == 'open' and 'O_RDONLY' in e['text'] and 'O_CREAT' not in e['text'] and 'O_DIRECTORY' not in e['text'] and i + 1 < len(agg):
            f = agg[i+1]
            if f['k'] == 'read' and f['pid'] == e['pid'] and f['tgt'] == e['tgt'] and not TXN.search(e['tgt']):
                f['text'] = 'read %s: %d byte (open+read%s)' % (f['tgt'], f['bytes'], '' if f['n'] == 1 else ', %d calls' % f['n'])
                res.append(f); i += 2; continue
        tgt = e['tgt'] if e['k'] in ('open', 'read', 'write') else None
        if e['k'] == 'open':
            tgt = e['tgt']
        m = TXN.search(tgt) if tgt else None
        if m and not m.group(2).startswith('svn-') and not m.group(2).startswith('.'):
            key = (e['pid'], tgt)
            if key not in summ:
                summ[key] = dict(ts=e['ts'], pid=e['pid'], k='sum', tgt=tgt, n=1, bytes=0, locks=0, text=None, opens=0, rb=0, wb=0, label=e.get('label'))
                res.append(summ[key])
            d = summ[key]
            if e['k'] == 'open': d['opens'] += 1
            elif e['k'] == 'read': d['rb'] += e['bytes']
            else: d['wb'] += e['bytes']
            i += 1; continue
        res.append(e); i += 1
    for d in summ.values():
        d['text'] = '%s: 打开%d次 读%dB 写%dB (汇总,首次出现的时刻)' % (d['tgt'], d['opens'], d['rb'], d['wb'])
    return res

def events(label, path):
    out = []
    for pid, ts, name, args, res in parse(path):
        if ts < a.t_from or ts > a.t_to: continue
        if name == 'exit': continue
        ret, tail = res
        err = ''
        if ret.startswith('-'):
            e = re.match(r'\s*(E\w+)', tail); err = ' ' + (e.group(1) if e else 'ERR')
        if name in ('openat', 'open', 'creat', 'openat2'):
            p = re.search(r'"([^"]*)"', args)
            if not p or '/lab/cmp/store/' not in p.group(1): continue
            fl = ','.join(re.findall(r'O_\w+', args))
            dec = re.match(r'\d+<(.*?)>', ret + tail)
            out.append((ts, pid, 'open', norm(p.group(1)), 'open %s [%s]%s' % (norm(p.group(1)), fl, ('' if not err else err)), 0))
        elif name in ('read', 'write', 'pread64', 'pwrite64', 'recvfrom', 'sendto', 'sendmsg', 'recvmsg', 'readv', 'writev', 'recvmmsg'):
            f = FDRE.match(args)
            if not f: continue
            deco = f.group(2)
            if '/lab/cmp/store/' in deco:
                tgt = norm(deco)
            else:
                tgt = sock_port(deco)
                if tgt is None or a.nosock: continue
                tgt = 'sock ' + tgt
            n = int(ret) if not ret.startswith('-') and ret != '?' else 0
            k = {'read':'read','pread64':'read','recvfrom':'read','recvmsg':'read','readv':'read','recvmmsg':'read'}.get(name, 'write')
            out.append((ts, pid, k, tgt, None, n))
        elif name in ('connect', 'accept', 'accept4'):
            if 'sin_port=htons(37' in args or 'TCP:[' in args and ':37' in args:
                p = re.search(r'sin_port=htons\((\d+)\)', args)
                f = FDRE.match(args)
                d = (f.group(2) if f else '') + ((' ' + ret + tail.strip()) if name != 'connect' else '')
                out.append((ts, pid, name, '', '%s%s %s%s' % (name, (' port=' + p.group(1)) if p else '', ('ret=' + ret), err), 0))
        elif name in ('rename', 'renameat', 'renameat2'):
            q = re.findall(r'"([^"]*)"', args)
            if len(q) >= 2 and '/lab/cmp/store/' in q[0] + q[1] or (len(q) >= 2 and ('db' in q[0])):
                out.append((ts, pid, 'rename', '', '%s %s -> %s%s' % (name, norm(q[0]), norm(q[1]), err), 0))
        elif name in ('unlink', 'unlinkat', 'mkdir', 'mkdirat', 'rmdir', 'link', 'linkat', 'symlink', 'symlinkat', 'truncate'):
            q = re.findall(r'"([^"]*)"', args)
            if q and '/lab/cmp/store/' in ''.join(q):
                out.append((ts, pid, 'misc', '', '%s %s%s' % (name, ' '.join(norm(x) for x in q), err), 0))
        elif name in ('fsync', 'fdatasync', 'ftruncate', 'flock', 'fallocate', 'sync_file_range', 'syncfs'):
            f = FDRE.match(args)
            if f and '/lab/cmp/store/' in f.group(2):
                extra = ''
                if name in ('ftruncate', 'fallocate'): extra = ' ' + args.split(',', 1)[1].strip()
                if name == 'flock': extra = ' ' + args.split(',', 1)[1].strip()
                out.append((ts, pid, 'sync', norm(f.group(2)), '%s %s%s%s' % (name, norm(f.group(2)), extra, err), 0))
        elif name == 'fcntl':
            f = FDRE.match(args)
            if f and '/lab/cmp/store/' in f.group(2) and re.search(r'F_(OFD_)?SETLK', args):
                tg = norm(f.group(2))
                if SQL.search(tg):
                    out.append((ts, pid, 'lock', tg, None, 0))
                else:
                    ty = re.search(r'l_type=(\w+)', args)
                    out.append((ts, pid, 'sync', tg, 'fcntl %s %s %s%s' % (re.search(r'F_\w+', args).group(0), ty.group(1) if ty else '', tg, err), 0))
        elif name in ('clone', 'clone3', 'fork', 'vfork'):
            out.append((ts, pid, 'proc', '', '%s -> child %s' % (name, ret), 0))
        elif name == 'execve':
            q = re.search(r'"([^"]*)"', args)
            out.append((ts, pid, 'proc', '', 'execve %s%s' % (q.group(1) if q else '', err), 0))
        elif name in ('exit_group',):
            out.append((ts, pid, 'proc', '', 'exit_group(%s)' % args, 0))
    # aggregate
    agg = []
    for ts, pid, k, tgt, text, n in out:
        if k == 'lock':
            if agg and agg[-1]['pid'] == pid and agg[-1]['tgt'] == tgt and agg[-1]['k'] in ('read', 'write'):
                agg[-1]['locks'] += 1
            continue
        if k in ('read', 'write'):
            if agg and agg[-1]['pid'] == pid and agg[-1]['k'] == k and agg[-1]['tgt'] == tgt:
                agg[-1]['n'] += 1; agg[-1]['bytes'] += n; continue
            agg.append(dict(ts=ts, pid=pid, k=k, tgt=tgt, n=1, bytes=n, locks=0, text=None))
        else:
            agg.append(dict(ts=ts, pid=pid, k=k, tgt=tgt, n=1, bytes=0, locks=0, text=text))
    if a.compact:
        agg = compact(agg)
    for e in agg:
        if e['text'] is None:
            e['text'] = '%s %s: %s byte%s' % (e['k'], e['tgt'], e['bytes'], '' if e['n'] == 1 else ' (x%d calls)' % e['n'])
            if e['locks']: e['text'] += ' [fcntl-lock x%d]' % e['locks']
        e['label'] = label
    return agg

allev = []
for spec in a.files:
    label, path = spec.split('=', 1)
    allev += events(label, path)
allev.sort(key=lambda e: e['ts'])
if not allev:
    print('(窗口内没有符合条件的事件)'); sys.exit(0)
t0 = a.t0 if a.t0 is not None else allev[0]['ts']
for e in allev:
    print('+%.3f %s p%s %s' % (e['ts'] - t0, e['label'], e['pid'], e['text']))
