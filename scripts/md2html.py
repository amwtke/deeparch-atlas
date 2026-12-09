#!/usr/bin/env python3
"""把一份 atlas 的 Markdown 文稿转成单文件网页(只用标准库)。

用法:
    python3 md2html.py <文稿.md> [-o 输出.html] [--theme warm|dark] [--label 草稿] [--open]

  - 输出默认写在文稿旁边,同名 .html
  - 文稿里 ![](pics/xxx.svg) 引用的图全部以 base64 内嵌,网页可以单独拿走
  - 左侧目录按标题自动生成:文稿只有一个一级标题时,目录列二级标题(展开到三级);
    有多个一级标题时(各篇融合后的综合文稿),目录列一级标题(展开到二级)
  - --theme warm:暖白底、亮橙色点缀(默认);dark:暗色科技风
  - --label:左上角副标题后面加的小字,比如"草稿"
  - --open:生成后在默认浏览器里打开
  - 结尾打印自检结果:图 / 表 / 标题数、找不到的图、没转干净的 Markdown 痕迹

Markdown 支持范围:标题、段落、有序 / 无序列表(可嵌套)、表格、围栏代码块、引用块、
分隔线、图片、行内代码、加粗、斜体、链接。不支持脚注和行内 HTML。
"""
import argparse
import base64
import html as htmlmod
import os
import pathlib
import re
import sys
import webbrowser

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

# ---------------------------------------------------------------- markdown -> html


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
            dim = ''
        else:
            data = open(full, 'rb').read()
            dim = svg_dims(data)
            mime = 'image/svg+xml' if full.endswith('.svg') else 'image/png'
            uri = 'data:%s;base64,%s' % (mime, base64.b64encode(data).decode('ascii'))
        self.n_fig += 1
        a = htmlmod.escape(alt, quote=True)
        return '<figure class="%s"><img loading="lazy"%s alt="%s" src="%s"><figcaption>%s</figcaption></figure>' % (
            cls, dim, a, uri, inline(alt))



# ---------------------------------------------------------------- style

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

DARK_CSS = r"""
:root[data-theme="dark"]{
  --bg:#0a0c10; --panel:#10141b; --border:#232a35; --text:#e0e6f0; --text2:#8892a0;
  --accent:#4a9eff; --clay:#88c0ff; --pale:#142033; --code-fg:#ffaa55;
  --serif:"Noto Sans SC","PingFang SC","Helvetica Neue",Arial,sans-serif;
}
:root[data-theme="dark"] tbody tr:nth-child(even){background:rgba(255,255,255,.03)}
:root[data-theme="dark"] figure.fig img{box-shadow:0 0 0 1px #232a35}
:root[data-theme="dark"] #top,:root[data-theme="dark"] #bar button{color:#0a0c10}
h1{font-size:32px;margin:2.4em 0 .6em}
"""


# ---------------------------------------------------------------- page


def build(md_path, out_path, theme='warm', label=''):
    base = os.path.dirname(os.path.abspath(md_path))
    lines = open(md_path, encoding='utf-8').read().split('\n')
    flags = fence_flags(lines)
    h1s = [i for i, (l, f) in enumerate(zip(lines, flags)) if not f and l.startswith('# ')]
    multi = len(h1s) > 1
    mark, top, child = ('# ', 1, 2) if multi else ('## ', 2, 3)
    cuts = [i for i, (l, f) in enumerate(zip(lines, flags)) if not f and l.startswith(mark)]
    if not cuts:
        chunks = [lines]
    else:
        chunks = ([lines[:cuts[0]]] if any(l.strip() for l in lines[:cuts[0]]) else []) + \
                 [lines[a:b] for a, b in zip(cuts, cuts[1:] + [len(lines)])]

    conv = Converter(base, 'd')
    body, nav = [], []
    title = ''
    for chunk in chunks:
        before = len(conv.headings)
        html_ = conv.parse(chunk)
        heads = conv.headings[before:]
        if not title:
            first_h1 = [h for h in heads if h[0] == 1]
            if first_h1:
                title = first_h1[0][2]
                html_ = re.sub(r'<h1 id="([^"]+)">', r'<h1 class="doc-title" id="\1">', html_, count=1)
        lead = heads[0] if heads and heads[0][0] == top else None
        if lead is None:
            anchor = heads[0][1] if heads else ''
            body.append('<section data-nav="top"%s>%s</section>' % ('' if anchor else ' id="d-top"', html_))
            nav.append('<a href="#%s" data-t="top">开头</a>' % (anchor or 'd-top'))
            continue
        key = lead[1]
        subs = [h for h in heads[1:] if h[0] == child]
        body.append('<section data-nav="%s">%s</section>' % (key, html_))
        link = '<a href="#%s" data-t="%s">%s</a>' % (key, key, esc(lead[2]))
        if subs:
            sec = ''.join('<a href="#%s">%s</a>' % (hid, esc(t)) for _, hid, t in subs)
            nav.append('<details><summary>%s</summary><div class="sec">%s</div></details>' % (link, sec))
        else:
            nav.append(link)

    if not title:
        title = os.path.splitext(os.path.basename(md_path))[0]
    brand, _, sub = title.partition(' · ')
    sub = ' · '.join(x for x in (sub, label) if x)
    page = """<!doctype html>
<html lang="zh-CN" data-theme="%s">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>%s</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600&family=Noto+Sans+SC:wght@400;500;700&family=Noto+Serif+SC:wght@600;700&display=swap" rel="stylesheet">
<style>%s%s</style>
</head>
<body>
<div id="bar"><button id="toggle" type="button">目录</button><span>%s</span></div>
<aside id="side">
<p class="brand">%s</p>
<p class="sub">%s</p>
<nav>%s</nav>
</aside>
<main id="main">
%s
</main>
<button id="top" type="button">回到顶部</button>
<script>%s</script>
</body>
</html>
""" % (theme, esc(title), CSS, DARK_CSS, esc(brand), esc(brand), esc(sub), '\n'.join(nav), '\n'.join(body), JS)
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write(page)
    return page, conv


def check(page, conv):
    """返回 (统计文字, 问题列表)。问题列表非空时网页仍然写出,但要人看一眼。"""
    problems = list(conv.warn)
    ids = re.findall(r'\sid="([^"]+)"', page)
    dup = sorted({i for i in ids if ids.count(i) > 1})
    if dup:
        problems.append('重复的 id: %s' % dup[:5])
    bad, open_p = 0, False
    for m in re.finditer(r'<p[ >]|</p>|<figure', page):
        t = m.group(0)
        if t.startswith('<p'):
            open_p = True
        elif t == '</p>':
            open_p = False
        elif open_p:
            bad += 1
    if bad:
        problems.append('<figure> 落在未闭合的 <p> 里: %d 处' % bad)
    text = re.sub(r'<script>.*?</script>|<style>.*?</style>|<pre.*?</pre>|<code>.*?</code>', '', page, flags=re.S)
    text = htmlmod.unescape(re.sub(r'<[^>]+>', '\n', text))
    left = [l.strip() for l in text.split('\n')
            if l.strip().startswith(('|', '###')) or '```' in l or '**' in l]
    if left:
        problems.append('没转干净的 Markdown 痕迹 %d 行,例: %s' % (len(left), left[0][:60]))
    stat = '%.1f MB,图 %d 张,表 %d 张,标题 %d 个' % (
        len(page.encode('utf-8')) / 1e6, conv.n_fig, conv.n_table, len(conv.headings))
    return stat, problems


def main(argv=None):
    ap = argparse.ArgumentParser(description='把 atlas 的 Markdown 文稿转成单文件网页')
    ap.add_argument('md', help='Markdown 文稿路径')
    ap.add_argument('-o', '--out', help='输出路径(默认:文稿旁边同名 .html)')
    ap.add_argument('--theme', choices=['warm', 'dark'], default='warm', help='warm=暖白底亮橙色(默认),dark=暗色科技风')
    ap.add_argument('--label', default='', help='副标题后面的小字,比如 草稿')
    ap.add_argument('--open', action='store_true', help='生成后在默认浏览器里打开')
    a = ap.parse_args(argv)
    if not os.path.isfile(a.md):
        print('找不到文稿: %s' % a.md, file=sys.stderr)
        return 2
    out = a.out or os.path.splitext(a.md)[0] + '.html'
    page, conv = build(a.md, out, a.theme, a.label)
    stat, problems = check(page, conv)
    print('写出 %s (%s,%s)' % (out, a.theme, stat))
    for p in problems:
        print('要看一眼: %s' % p)
    if a.open:
        webbrowser.open(pathlib.Path(out).resolve().as_uri())
    return 0


if __name__ == '__main__':
    sys.exit(main())
