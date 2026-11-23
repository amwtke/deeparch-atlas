#!/usr/bin/env python3
"""Build the merged Markdown and the self-contained HTML for the Git series.

Usage: python3 build_atlas.py
Inputs : RUN/stages/0X-*/0X-*.md, FRAME (framing texts)
Outputs: RUN/Git核心原理-atlas.md, RUN/Git核心原理-atlas.html
"""
import base64
import glob
import html as htmlmod
import os
import re

RUN = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
FRAME = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'frame.md')
OUT_MD = os.path.join(RUN, 'Git核心原理-atlas.md')
OUT_HTML = os.path.join(RUN, 'Git核心原理-atlas.html')

STAGES = ['01-what', '02-why', '03-how', '04-origin', '05-deep', '06-comparison', '07-synthesis']
NUMS = ['一', '二', '三', '四', '五', '六', '七']

# ---------------------------------------------------------------- fences

FENCE_OPEN = re.compile(r'^\s*(`{3,}|~{3,})')


def fence_flags(lines):
    """True when the line is inside (or is a delimiter of) a fenced block."""
    flags = []
    fence = None
    for ln in lines:
        if fence is None:
            m = FENCE_OPEN.match(ln)
            if m:
                fence = m.group(1)
            flags.append(bool(m))
        else:
            flags.append(True)
            s = ln.strip()
            if s and set(s) == {fence[0]} and len(s) >= len(fence):
                fence = None
    return flags


def find_heading(lines, flags, prefix, start=0):
    for i in range(start, len(lines)):
        if not flags[i] and lines[i].startswith(prefix):
            return i
    return None


def next_h2(lines, flags, start):
    for i in range(start, len(lines)):
        if not flags[i] and lines[i].startswith('## '):
            return i
    return len(lines)

# ---------------------------------------------------------------- part A: markdown


def read_frame():
    blocks = {}
    cur = None
    for ln in open(FRAME, encoding='utf-8').read().split('\n'):
        m = re.match(r'^<!--([A-Z0-9-]+)-->\s*$', ln)
        if m:
            cur = m.group(1)
            blocks[cur] = []
        elif cur is not None:
            blocks[cur].append(ln)
    return {k: '\n'.join(v).strip('\n') for k, v in blocks.items()}


def path_exists(stage, p):
    toks = p.split()
    p = toks[0] if toks else p
    p = re.sub(r'[:：]\d[\d,:\-–]*$', '', p)
    p = p.rstrip('，。、）);；,.')
    full = os.path.join(RUN, 'stages', stage, p)
    return os.path.exists(full) or bool(glob.glob(full))


SKIPPED = []


def process_article(stage):
    path = os.path.join(RUN, 'stages', stage, stage + '.md')
    lines = open(path, encoding='utf-8').read().split('\n')
    flags = fence_flags(lines)
    # 1. hard-condition section
    i = find_heading(lines, flags, '## 硬条件速查')
    constraints = None
    if i is not None:
        j = next_h2(lines, flags, i + 1)
        constraints = lines[i:j]
        lines = lines[:i] + lines[j:]
        flags = fence_flags(lines)
    # 2. revision log
    i = find_heading(lines, flags, '## 修订记录')
    if i is not None:
        lines = lines[:i]
        flags = flags[:i]
    while lines and not lines[-1].strip():
        lines.pop()
        flags.pop()
    # 3. path rewrite (outside fences only)
    out = []
    for ln, inf in zip(lines, flags):
        if not inf:
            ln = re.sub(r'\]\((pics|src)/', lambda m: '](stages/%s/%s/' % (stage, m.group(1)), ln)

            def code_sub(m, stage=stage):
                span = m.group(1)
                if path_exists(stage, span):
                    return '`stages/%s/%s`' % (stage, span)
                SKIPPED.append((stage, span))
                return m.group(0)
            ln = re.sub(r'`((?:pics|src)/[^`]*)`', code_sub, ln)
        out.append(ln)
    return '\n'.join(out), constraints


def build_markdown():
    fr = read_frame()
    articles = []
    cons7 = None
    for k, st in enumerate(STAGES):
        body, cons = process_article(st)
        articles.append(body)
        if k == 6:
            cons7 = cons
    flags = fence_flags(cons7)
    subs = []
    cur = None
    for ln, inf in zip(cons7, flags):
        if not inf and re.match(r'^#{1,4} ', ln):
            if ln.startswith('#### C'):
                cur = [ln]
                subs.append(cur)
            else:
                cur = None
            continue
        if cur is not None:
            if ln.startswith('这一篇里：'):
                continue
            cur.append(ln)
    cons_parts = [fr['CONSTRAINT-INTRO']] + ['\n'.join(s).strip('\n') for s in subs]
    constraint_md = '\n\n'.join(cons_parts)

    parts = [('top', fr['TOP']), ('constraints', constraint_md)]
    for k in range(7):
        if k >= 1:
            parts.append(('transition', '---\n\n' + fr['T%d%d' % (k, k + 1)] + '\n\n---'))
        parts.append(('article%d' % (k + 1), articles[k]))
    parts.append(('end', fr['END']))

    merged = '\n\n'.join(p[1] for p in parts) + '\n'
    nfig = count_images(merged.split('\n'))
    nlines = merged.count('\n')
    parts[0] = ('top', parts[0][1].replace('{{N_LINES}}', str(nlines)).replace('{{N_FIGS}}', str(nfig)))
    merged = '\n\n'.join(p[1] for p in parts) + '\n'
    assert merged.count('\n') == nlines
    with open(OUT_MD, 'w', encoding='utf-8') as f:
        f.write(merged)
    return parts, merged, nlines, nfig, subs


IMG_RE = re.compile(r'!\[([^\]]*)\]\(([^)\s]+)\)')


def count_images(lines):
    flags = fence_flags(lines)
    return sum(len(IMG_RE.findall(ln)) for ln, inf in zip(lines, flags) if not inf)

# ---------------------------------------------------------------- part B: markdown -> html


def esc(s):
    return htmlmod.escape(s, quote=False)


def inline(s):
    codes = []

    def code_sub(m):
        codes.append('<code>' + esc(m.group(2).strip()) + '</code>')
        return '\x00%d\x00' % (len(codes) - 1)
    s = re.sub(r'(`+)(?!`)(.+?)(?<!`)\1(?!`)', code_sub, s)
    s = re.sub(r'\\([\\`*_\[\]()#|~.!\-<>])', lambda m: '\x01%d\x01' % ord(m.group(1)), s)
    s = esc(s)
    s = re.sub(r'!\[([^\]]*)\]\(([^)\s]+)\)', lambda m: '<img alt="%s" src="%s">' % (m.group(1), m.group(2)), s)
    s = re.sub(r'\[([^\]]+)\]\(([^)\s]+)\)', lambda m: '<a href="%s">%s</a>' % (m.group(2), m.group(1)), s)
    s = re.sub(r'\*\*(?=\S)(.+?)(?<=\S)\*\*', r'<strong>\1</strong>', s)
    s = re.sub(r'(?<![\w])_(?=[^\s_])(.+?)(?<=[^\s_])_(?![\w])', r'<em>\1</em>', s)
    s = re.sub(r'(?<![\*\w])\*(?=[^\s*])(.+?)(?<=[^\s*])\*(?![\*\w])', r'<em>\1</em>', s)
    s = re.sub(r'\x01(\d+)\x01', lambda m: esc(chr(int(m.group(1)))), s)
    s = re.sub(r'\x00(\d+)\x00', lambda m: codes[int(m.group(1))], s)
    return s


def plain(s):
    s = re.sub(r'`([^`]*)`', r'\1', s)
    s = re.sub(r'\*\*(.+?)\*\*', r'\1', s)
    s = re.sub(r'\[([^\]]+)\]\([^)]*\)', r'\1', s)
    return s


MARK = re.compile(r'^( *)([-*+]|\d+[.)])( +|$)')
HR = re.compile(r'^\s{0,3}([-*_])(\s*\1){2,}\s*$')
HEAD = re.compile(r'^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$')
IMGLINE = re.compile(r'^\s*!\[(.*)\]\(([^)\s]+)\)\s*$')
DELIM = re.compile(r'^:?-+:?$')


def indent_of(l):
    return len(l) - len(l.lstrip(' '))


def split_row(line):
    line = line.strip()
    if line.startswith('|'):
        line = line[1:]
    if line.endswith('|') and not line.endswith('\\|'):
        line = line[:-1]
    cells, cur, i, incode = [], '', 0, False
    while i < len(line):
        c = line[i]
        if c == '`':
            j = i
            while j < len(line) and line[j] == '`':
                j += 1
            # a run of backticks toggles code state (single-run approximation)
            incode = not incode
            cur += line[i:j]
            i = j
            continue
        if c == '\\' and i + 1 < len(line) and line[i + 1] == '|':
            cur += '|'
            i += 2
            continue
        if c == '|' and not incode:
            cells.append(cur.strip())
            cur = ''
        else:
            cur += c
        i += 1
    cells.append(cur.strip())
    return cells


def is_delim_row(line):
    if '-' not in line or not line.strip().startswith('|'):
        return False
    return all(DELIM.match(c) for c in split_row(line))


def svg_dims(data):
    head = data[:2000].decode('utf-8', 'ignore')
    m = re.search(r'<svg[^>]*>', head)
    tag = m.group(0) if m else ''
    vb = re.search(r'viewBox="\s*[-\d.]+[ ,]+[-\d.]+[ ,]+([\d.]+)[ ,]+([\d.]+)"', tag)
    if vb:
        w, h = vb.group(1), vb.group(2)
    else:
        w = re.search(r'\swidth="([\d.]+)', tag)
        h = re.search(r'\sheight="([\d.]+)', tag)
        if not (w and h):
            return ''
        w, h = w.group(1), h.group(1)
    return ' width="%d" height="%d"' % (round(float(w)), round(float(h)))


class Converter:
    def __init__(self, base_dir, prefix):
        self.base = base_dir
        self.prefix = prefix
        self.used = set()
        self.headings = []             # (level, id, text)
        self.n_fig = 0
        self.n_table = 0
        self.warn = []
        self.hcount = 0

    def make_id(self, level, text):
        m = re.match(r'^§\s*(\d+(?:\.\d+)*)', text) or re.match(r'^(\d+(?:\.\d+)*)[\s.、]', text)
        cm = re.match(r'^(C\d+)', text)
        if m:
            base = '%s-s%s' % (self.prefix, m.group(1).replace('.', '-'))
        elif cm and level == 4:
            base = '%s-%s' % (self.prefix, cm.group(1).lower())
        else:
            self.hcount += 1
            base = '%s-h%d' % (self.prefix, self.hcount)
        cand, k = base, 1
        while cand in self.used:
            k += 1
            cand = '%s-%d' % (base, k)
        self.used.add(cand)
        return cand

    def starts_block(self, lines, i):
        l = lines[i]
        if HEAD.match(l) or FENCE_OPEN.match(l) or HR.match(l) or l.lstrip().startswith('>') \
                or MARK.match(l) or IMGLINE.match(l):
            return True
        return l.lstrip().startswith('|') and i + 1 < len(lines) and is_delim_row(lines[i + 1])

    def parse(self, lines):
        out = []
        i, n = 0, len(lines)
        while i < n:
            line = lines[i]
            if not line.strip():
                i += 1
                continue
            m = FENCE_OPEN.match(line)
            if m:
                fence = m.group(1)
                ind = indent_of(line)
                lang = line.strip()[len(fence):].strip().split()
                lang = lang[0] if lang else ''
                code = []
                i += 1
                while i < n:
                    s = lines[i].strip()
                    if s and set(s) == {fence[0]} and len(s) >= len(fence):
                        i += 1
                        break
                    l = lines[i]
                    k = 0
                    while k < ind and k < len(l) and l[k] == ' ':
                        k += 1
                    code.append(l[k:])
                    i += 1
                attr = ' data-lang="%s"' % esc(lang) if lang else ''
                cls = ' class="language-%s"' % esc(lang) if lang else ''
                out.append('<pre%s><code%s>%s</code></pre>' % (attr, cls, esc('\n'.join(code))))
                continue
            m = IMGLINE.match(line)
            if m:
                out.append(self.figure(m.group(1), m.group(2)))
                i += 1
                continue
            m = HEAD.match(line)
            if m:
                level = len(m.group(1))
                text = m.group(2)
                hid = self.make_id(level, text)
                self.headings.append((level, hid, plain(text)))
                out.append('<h%d id="%s">%s</h%d>' % (level, hid, inline(text), level))
                i += 1
                continue
            if HR.match(line):
                out.append('<hr>')
                i += 1
                continue
            if line.lstrip().startswith('>'):
                q = []
                while i < n:
                    l = lines[i]
                    if l.lstrip().startswith('>'):
                        l = l.lstrip()[1:]
                        if l.startswith(' '):
                            l = l[1:]
                        q.append(l)
                        i += 1
                    elif l.strip() and q and q[-1].strip() and not self.starts_block(lines, i):
                        q.append(l.strip())
                        i += 1
                    else:
                        break
                out.append('<blockquote>%s</blockquote>' % self.parse(q))
                continue
            if line.lstrip().startswith('|') and i + 1 < n and is_delim_row(lines[i + 1]):
                head = split_row(line)
                aligns = []
                for c in split_row(lines[i + 1]):
                    if c.startswith(':') and c.endswith(':'):
                        aligns.append('center')
                    elif c.endswith(':'):
                        aligns.append('right')
                    else:
                        aligns.append('')
                i += 2
                rows = []
                while i < n and lines[i].strip().startswith('|'):
                    rows.append(split_row(lines[i]))
                    i += 1

                def tr(tag, cells, head=head, aligns=aligns):
                    cs = []
                    for ci in range(len(head)):
                        c = cells[ci] if ci < len(cells) else ''
                        a = aligns[ci] if ci < len(aligns) else ''
                        st = ' style="text-align:%s"' % a if a else ''
                        if ci == 0 and len(c) <= 8 and ' ' not in c:
                            st += ' class="n"'
                        cs.append('<%s%s>%s</%s>' % (tag, st, inline(c), tag))
                    return '<tr>%s</tr>' % ''.join(cs)
                self.n_table += 1
                for r in rows:
                    if len(r) != len(head):
                        self.warn.append('table row has %d cells, header %d: %s' % (len(r), len(head), r[0][:30]))
                out.append('<div class="tw"><table><thead>%s</thead><tbody>%s</tbody></table></div>' % (
                    tr('th', head), ''.join(tr('td', r) for r in rows)))
                continue
            m = MARK.match(line)
            if m and len(m.group(1)) < 4:
                html_, i = self.parse_list(lines, i)
                out.append(html_)
                continue
            para = [line.strip()]
            i += 1
            while i < n and lines[i].strip() and not self.starts_block(lines, i):
                para.append(lines[i].strip())
                i += 1
            out.append('<p>%s</p>' % '<br>\n'.join(inline(p) for p in para))
        return '\n'.join(out)

    def parse_list(self, lines, i):
        n = len(lines)
        first = MARK.match(lines[i])
        ordered = first.group(2)[0].isdigit()
        start = int(re.match(r'\d+', first.group(2)).group(0)) if ordered else None
        items = []
        while i < n:
            m = MARK.match(lines[i])
            if not m or len(m.group(1)) >= 4 or m.group(2)[0].isdigit() != ordered or HR.match(lines[i]):
                break
            ind = len(m.group(1))
            sp = len(m.group(3))
            cindent = ind + len(m.group(2)) + (sp if 1 <= sp <= 4 else 1)
            content = [lines[i][cindent:] if sp <= 4 else lines[i][ind + len(m.group(2)) + 1:]]
            i += 1
            infence = None
            fo = FENCE_OPEN.match(content[0])
            if fo:
                infence = fo.group(1)
            while i < n:
                l = lines[i]
                if infence:
                    d = l[cindent:] if indent_of(l) >= cindent else l.lstrip(' ')
                    content.append(d)
                    s = d.strip()
                    if s and set(s) == {infence[0]} and len(s) >= len(infence):
                        infence = None
                    i += 1
                    continue
                if not l.strip():
                    k = i + 1
                    while k < n and not lines[k].strip():
                        k += 1
                    if k < n and indent_of(lines[k]) >= cindent:
                        content.extend([''] * (k - i))
                        i = k
                        continue
                    break
                if indent_of(l) >= cindent:
                    d = l[cindent:]
                    content.append(d)
                    fo = FENCE_OPEN.match(d)
                    if fo:
                        infence = fo.group(1)
                    i += 1
                    continue
                if content[-1].strip() and not MARK.match(l) and not self.starts_block(lines, i):
                    content.append(l.strip())
                    i += 1
                    continue
                break
            while content and not content[-1].strip():
                content.pop()
            items.append(content)
            k = i
            while k < n and not lines[k].strip():
                k += 1
            if k < n and k > i:
                mm = MARK.match(lines[k])
                if mm and len(mm.group(1)) < 4 and mm.group(2)[0].isdigit() == ordered and not HR.match(lines[k]):
                    i = k
                else:
                    break
        tag = 'ol' if ordered else 'ul'
        st = ' start="%d"' % start if ordered and start != 1 else ''
        lis = ['<li>%s</li>' % self.parse(c) for c in items]
        return '<%s%s>%s</%s>' % (tag, st, '\n'.join(lis), tag), i

    def figure(self, alt, src):
        full = os.path.normpath(os.path.join(self.base, src))
        cls = 'fig shot' if '-shot-' in os.path.basename(src) else 'fig'
        if not os.path.exists(full):
            self.warn.append('missing image: ' + src)
            uri = ''
        else:
            data = open(full, 'rb').read()
            dim = svg_dims(data)
            mime = 'image/svg+xml' if full.endswith('.svg') else 'image/png'
            uri = 'data:%s;base64,%s' % (mime, base64.b64encode(data).decode('ascii'))
        self.n_fig += 1
        a = htmlmod.escape(alt, quote=True)
        return '<figure class="%s"><img loading="lazy"%s alt="%s" src="%s"><figcaption>%s</figcaption></figure>' % (
            cls, dim, a, uri, inline(alt))


# ---------------------------------------------------------------- html page

CSS = r"""
:root{
  --bg:#FAF9F5; --panel:#F0EEE6; --border:#E3DFD3; --text:#1F1E1D; --text2:#6B6860;
  --accent:#E8632B; --clay:#D97757; --pale:#FBE9DF; --code-fg:#B4491C;
  --serif:"Noto Serif SC","Source Han Serif SC","Songti SC",Georgia,serif;
  --sans:"Noto Sans SC","PingFang SC","Helvetica Neue",Arial,sans-serif;
  --mono:"JetBrains Mono","SF Mono",Menlo,Consolas,monospace;
  --side:300px;
}
*{box-sizing:border-box}
html{scroll-behavior:smooth;scroll-padding-top:20px}
body{margin:0;background:var(--bg);color:var(--text);font-family:var(--sans);font-size:16px;line-height:1.8;
  -webkit-text-size-adjust:100%}
a{color:var(--accent);text-decoration:none;border-bottom:1px solid transparent}
a:hover{color:var(--clay);border-bottom-color:var(--clay)}
#side{position:fixed;left:0;top:0;bottom:0;width:var(--side);background:var(--panel);border-right:1px solid var(--border);
  overflow-y:auto;padding:22px 16px 40px 18px;z-index:30;font-size:14px;line-height:1.5}
#side .brand{font-family:var(--serif);font-size:20px;font-weight:700;color:var(--text);margin:0 0 4px}
#side .sub{color:var(--text2);font-size:12.5px;margin:0 0 16px}
#side nav a{display:block;color:var(--text);padding:5px 8px;border-radius:6px;border-bottom:0;border-left:3px solid transparent}
#side nav a:hover{background:var(--pale);color:var(--clay)}
#side nav a.active{color:var(--accent);font-weight:600;border-left-color:var(--accent);background:var(--pale)}
#side nav details{margin:2px 0}
#side nav summary{cursor:pointer;list-style:none;display:flex;align-items:flex-start;gap:2px}
#side nav summary::-webkit-details-marker{display:none}
#side nav summary::before{content:"\25B8";color:var(--text2);padding:5px 4px 0 2px;font-size:11px;transition:transform .15s}
#side nav details[open]>summary::before{transform:rotate(90deg)}
#side nav summary a{flex:1}
#side nav .sec{margin:2px 0 6px 18px;padding-left:6px;border-left:1px solid var(--border)}
#side nav .sec a{font-size:12.5px;color:var(--text2);padding:3px 8px}
#side nav .sec a:hover{color:var(--clay)}
#side nav .grp{font-size:11.5px;letter-spacing:.08em;color:var(--text2);margin:14px 8px 4px}
#bar{display:none}
#main{margin-left:var(--side);padding:48px 40px 120px}
#main>*{max-width:900px;margin-left:auto;margin-right:auto}
h1,h2,h3,h4,h5,h6{font-family:var(--serif);color:var(--text);line-height:1.4;font-weight:700}
.doc-title{font-size:40px;margin:0 0 .6em;letter-spacing:.01em}
h2{font-size:26px;margin:2.2em 0 .7em;padding-bottom:.3em;border-bottom:1px solid var(--border)}
h3{font-size:21px;margin:1.9em 0 .5em}
h4{font-size:18px;margin:1.6em 0 .4em}
h5,h6{font-size:16px;margin:1.4em 0 .3em;color:var(--text2)}
p,li,h1,h2,h3,h4,h5,h6,figcaption,blockquote{overflow-wrap:anywhere}
p{margin:0 0 1.05em}
ul,ol{margin:0 0 1.1em;padding-left:1.6em}
li{margin:.3em 0}
li>p{margin:.35em 0}
li>ul,li>ol{margin:.3em 0 .4em}
strong{font-weight:700}
hr{border:0;border-top:1px solid var(--border);margin:2.4em 0}
code{font-family:var(--mono);font-size:.88em;background:var(--panel);color:var(--code-fg);padding:.1em .38em;border-radius:4px;
  word-break:break-word}
pre{background:var(--panel);border:1px solid var(--border);border-radius:8px;padding:14px 16px;overflow-x:auto;margin:0 0 1.2em;
  line-height:1.55;position:relative}
pre code{background:none;color:var(--text);padding:0;font-size:13.5px;word-break:normal;white-space:pre}
pre[data-lang]::after{content:attr(data-lang);position:absolute;top:4px;right:10px;font:11px var(--mono);color:var(--text2);opacity:.8}
blockquote{margin:0 0 1.3em;padding:.2em 0 .2em 1.2em;border-left:3px solid var(--accent);font-family:var(--serif);font-size:17.5px;
  color:var(--text)}
blockquote p{margin:.5em 0}
blockquote code{font-size:.85em}
.tw{overflow-x:auto;margin:0 0 1.4em;-webkit-overflow-scrolling:touch}
table{border-collapse:collapse;width:100%;font-size:14.5px;line-height:1.6}
th,td{padding:8px 12px;text-align:left;vertical-align:top;border-bottom:1px solid var(--border)}
td.n,th.n{white-space:nowrap}
th{border-bottom:2px solid var(--accent);font-weight:600}
tbody tr:nth-child(even){background:rgba(240,238,230,.45)}
figure.fig{margin:1.8em auto;text-align:center}
figure.fig img{display:block;max-width:100%;height:auto;margin:0 auto;border-radius:10px;
  box-shadow:0 2px 12px rgba(31,30,29,.18),0 0 0 1px rgba(31,30,29,.06);background:#0a0c10}
figure.fig figcaption{margin-top:.7em;color:var(--text2);font-size:13.5px;line-height:1.6;padding:0 1em}
li figure.fig{margin:1.2em auto}
.card{background:var(--panel);border:1px solid var(--border);border-radius:14px;padding:28px 32px;margin:0 auto 2em;
  display:flex;gap:26px;align-items:center}
.card .no{font-family:var(--serif);font-size:54px;font-weight:700;color:var(--accent);line-height:1.1;white-space:nowrap;
  padding-right:26px;border-right:2px solid var(--clay)}
.card .ttl{font-family:var(--serif);font-size:28px;line-height:1.35;margin:0 0 .3em;border:0;padding:0}
.card .desc{color:var(--text2);margin:0;font-size:15px;line-height:1.6}
section.article{padding-top:12px}
.trans{background:var(--pale);border-radius:10px;padding:16px 22px;margin:3em auto}
.trans p{margin:0;color:var(--text)}
.trans hr{display:none}
#top{position:fixed;right:22px;bottom:22px;z-index:40;background:var(--accent);color:#fff;border:0;border-radius:22px;
  padding:9px 16px;font:14px var(--sans);cursor:pointer;box-shadow:0 2px 8px rgba(0,0,0,.2);opacity:0;pointer-events:none;
  transition:opacity .2s}
#top.show{opacity:1;pointer-events:auto}
#top:hover{background:var(--clay)}
@media (max-width:900px){
  #bar{display:flex;position:fixed;top:0;left:0;right:0;height:48px;z-index:40;background:var(--panel);
    border-bottom:1px solid var(--border);align-items:center;padding:0 12px;gap:12px}
  #bar button{background:var(--accent);color:#fff;border:0;border-radius:6px;padding:6px 12px;font:14px var(--sans)}
  #bar span{font-family:var(--serif);font-weight:700}
  #side{transform:translateX(-100%);transition:transform .2s;top:48px;width:min(86vw,320px);box-shadow:4px 0 20px rgba(0,0,0,.15)}
  body.nav-open #side{transform:none}
  #main{margin-left:0;padding:68px 16px 100px}
  .doc-title{font-size:30px}
  h2{font-size:22px}
  .card{flex-direction:column;align-items:flex-start;gap:10px;padding:20px}
  .card .no{border-right:0;padding-right:0;font-size:40px}
  .card .ttl{font-size:23px}
  html{scroll-padding-top:60px}
}
@media print{
  #side,#bar,#top{display:none!important}
  #main{margin:0;padding:0}
  body{background:#fff}
  figure.fig,pre,table{break-inside:avoid}
  a{color:var(--text)}
}
"""

JS = r"""
(function(){
  var secs=[].slice.call(document.querySelectorAll('[data-nav]'));
  var links={};
  [].forEach.call(document.querySelectorAll('#side nav a[data-t]'),function(a){links[a.getAttribute('data-t')]=a;});
  var cur=null;
  function setActive(id){
    if(cur===id)return; cur=id;
    for(var k in links){links[k].classList.remove('active');}
    var a=links[id]; if(a){a.classList.add('active');
      [].forEach.call(document.querySelectorAll('#side nav details'),function(x){x.open=false;});
      var d=a.closest('details'); if(d){d.open=true;}
      var sd=document.getElementById('side'); var r=a.getBoundingClientRect();
      if(r.top<60||r.bottom>window.innerHeight-20){sd.scrollTop+=r.top-window.innerHeight/3;}}
  }
  if('IntersectionObserver' in window){
    var vis={};
    var io=new IntersectionObserver(function(es){
      es.forEach(function(e){vis[e.target.getAttribute('data-nav')]=e.isIntersecting;});
      for(var i=0;i<secs.length;i++){var id=secs[i].getAttribute('data-nav'); if(vis[id]){setActive(id);break;}}
    },{rootMargin:'-10% 0px -80% 0px',threshold:0});
    secs.forEach(function(s){io.observe(s);});
  }
  var btn=document.getElementById('top');
  window.addEventListener('scroll',function(){btn.classList.toggle('show',window.scrollY>600);},{passive:true});
  btn.addEventListener('click',function(){window.scrollTo({top:0,behavior:'smooth'});});
  var tg=document.getElementById('toggle');
  if(tg){tg.addEventListener('click',function(){document.body.classList.toggle('nav-open');});}
  document.getElementById('side').addEventListener('click',function(e){
    if(e.target.closest('a')&&window.innerWidth<=900){document.body.classList.remove('nav-open');}});
})();
"""


def build_html(parts):
    desc = {}
    for ln in parts[0][1].split('\n'):
        m = re.match(r'^\|\s*第(.)篇\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|$', ln)
        if m and m.group(1) in NUMS:
            desc[NUMS.index(m.group(1)) + 1] = m.group(2)

    body, nav, all_ids, warns = [], [], [], []
    tot = {'fig': 0, 'table': 0}

    def run(conv, text):
        h = conv.parse(text.split('\n'))
        tot['fig'] += conv.n_fig
        tot['table'] += conv.n_table
        warns.extend(conv.warn)
        return h

    c = Converter(RUN, 'g')
    top_html = run(c, parts[0][1])
    top_html = re.sub(r'<h1 id="([^"]+)">.*?</h1>', r'<h1 class="doc-title" id="\1">Git 核心原理</h1>', top_html, count=1)
    guide_id = [h[1] for h in c.headings if h[0] == 2 and h[2] == '导读'][0]
    body.append('<section data-nav="guide">%s</section>' % top_html)
    nav.append('<a href="#%s" data-t="guide">导读</a>' % guide_id)

    c = Converter(RUN, 'con')
    ch = run(c, parts[1][1])
    cid = [h[1] for h in c.headings if h[0] == 2][0]
    body.append('<section data-nav="cons">%s</section>' % ch)
    nav.append('<a href="#%s" data-t="cons">硬条件速查（C1~C9）</a>' % cid)

    nav.append('<div class="grp">七篇</div>')
    trans = [p for p in parts if p[0] == 'transition']
    for k in range(1, 8):
        if k >= 2:
            c = Converter(RUN, 'tr%d' % k)
            body.append('<div class="trans">%s</div>' % run(c, trans[k - 2][1]))
        txt = [p for p in parts if p[0] == 'article%d' % k][0][1]
        first, rest = txt.split('\n', 1)
        mt = re.match(r'^#\s*Git 核心原理 · 第.篇：(.*)$', first)
        title = mt.group(1).strip() if mt else first
        c = Converter(RUN, 'a%d' % k)
        c.used.add('a%d' % k)
        ah = run(c, rest)
        card = ('<header class="card"><div class="no">第%s篇</div><div><h1 class="ttl" id="a%d">%s</h1>'
                '<p class="desc">%s</p></div></header>') % (NUMS[k - 1], k, inline(title), inline(desc.get(k, '')))
        body.append('<section class="article" data-nav="a%d">%s%s</section>' % (k, card, ah))
        secs = ''.join('<a href="#%s">%s</a>' % (hid, esc(t)) for lvl, hid, t in c.headings if lvl == 2)
        nav.append('<details><summary><a href="#a%d" data-t="a%d">第%s篇　%s</a></summary><div class="sec">%s</div></details>'
                   % (k, k, NUMS[k - 1], esc(plain(title)), secs))

    c = Converter(RUN, 'z')
    eh = run(c, [p for p in parts if p[0] == 'end'][0][1])
    body.append('<section data-nav="end">%s</section>' % eh)
    nav.append('<div class="grp">附</div>')
    first_end = True
    for lvl, hid, t in c.headings:
        if lvl == 2:
            dt = ' data-t="end"' if first_end else ''
            first_end = False
            nav.append('<a href="#%s"%s>%s</a>' % (hid, dt, esc(t)))

    page = '''<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Git 核心原理</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600&family=Noto+Sans+SC:wght@400;500;700&family=Noto+Serif+SC:wght@600;700&display=swap" rel="stylesheet">
<style>%s</style>
</head>
<body>
<div id="bar"><button id="toggle" type="button">目录</button><span>Git 核心原理</span></div>
<aside id="side">
<p class="brand">Git 核心原理</p>
<p class="sub">七篇文章 · 综合文档</p>
<nav>%s</nav>
</aside>
<main id="main">
%s
</main>
<button id="top" type="button">回到顶部</button>
<script>%s</script>
</body>
</html>
''' % (CSS, '\n'.join(nav), '\n'.join(body), JS)
    with open(OUT_HTML, 'w', encoding='utf-8') as f:
        f.write(page)
    return page, tot, warns


# ---------------------------------------------------------------- main

def main():
    parts, merged, nlines, nfig, subs = build_markdown()
    lines = merged.split('\n')
    flags = fence_flags(lines)
    targets = []
    for ln, inf in zip(lines, flags):
        if not inf:
            targets += [m.group(2) for m in IMG_RE.finditer(ln)]
    missing_img = [t for t in targets if not os.path.exists(os.path.join(RUN, t))]
    n_hc = sum(1 for ln, inf in zip(lines, flags) if not inf and ln.startswith('## 硬条件速查'))
    n_rev = sum(1 for ln, inf in zip(lines, flags) if not inf and ln.startswith('## 修订记录'))
    h1s = [ln for ln, inf in zip(lines, flags) if not inf and re.match(r'^# Git 核心原理 · 第.篇', ln)]
    print('[md] lines=%d size=%d' % (nlines, os.path.getsize(OUT_MD)))
    print('[md] image links=%d, missing targets=%d' % (len(targets), len(missing_img)), missing_img[:5])
    print('[md] "## 硬条件速查" headings=%d, "## 修订记录" headings=%d' % (n_hc, n_rev))
    print('[md] article h1 present: %d/7 all-seven=%s' % (len(h1s), all(
        any(h.startswith('# Git 核心原理 · 第%s篇' % NUMS[k]) for h in h1s) for k in range(7))))
    print('[md] constraint subsections=%d; "{{" left: %s' % (len(subs), '{{' in merged))
    print('[md] inline-code src/pics paths NOT rewritten (file not found): %d' % len(SKIPPED))
    for s in SKIPPED[:12]:
        print('     ', s)

    page, tot, warns = build_html(parts)
    size = len(page.encode('utf-8'))
    print('[html] size=%d bytes (%.1f MB)' % (size, size / 1e6))
    print('[html] <figure> count=%d (md image links=%d)' % (page.count('<figure'), nfig))
    bad, open_p = 0, False
    for m in re.finditer(r'<p[ >]|</p>|<figure', page):
        t = m.group(0)
        if t.startswith('<p'):
            open_p = True
        elif t == '</p>':
            open_p = False
        elif open_p:
            bad += 1
    print('[html] <figure> inside open <p>: %d' % bad)
    print('[html] <table> count=%d' % page.count('<table'))
    ids = re.findall(r'\sid="([^"]+)"', page)
    dup = {i for i in ids if ids.count(i) > 1}
    print('[html] ids=%d, duplicates=%d %s' % (len(ids), len(dup), sorted(dup)[:5]))
    print('[html] "{{" left: %s' % ('{{' in re.sub(r'<script>.*?</script>', '', page, flags=re.S)))
    print('[html] converter warnings: %d' % len(warns), warns[:8])
    text = re.sub(r'<script>.*?</script>|<style>.*?</style>', '', page, flags=re.S)
    text = re.sub(r'<pre.*?</pre>', '', text, flags=re.S)
    text = re.sub(r'<code>.*?</code>', '', text, flags=re.S)
    text = re.sub(r'<[^>]+>', '\n', text)
    text = htmlmod.unescape(text)
    tl = text.split('\n')
    pipe = [l for l in tl if l.strip().startswith('|')]
    h3 = [l for l in tl if l.strip().startswith('###')]
    fenc = [l for l in tl if '```' in l]
    star = [l for l in tl if '**' in l]
    print('[html] leftover text lines: |:%d ###:%d ```:%d **:%d' % (len(pipe), len(h3), len(fenc), len(star)))
    for l in (pipe + h3 + fenc + star)[:6]:
        print('     ', l[:100])


if __name__ == '__main__':
    main()
