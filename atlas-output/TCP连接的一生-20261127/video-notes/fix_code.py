"""代码场景的三处修正（列模型，原地改，可重复运行）：
1. 高亮区写成 lines=4 的，渲染器不认（它只认 lines=4-4），会把「lines=4」当说明文字显示出来，并且高亮停在第 1 行。统一改成 lines=N-N。
2. 整段代码去掉共同的前导空格（摘出来的代码常常整体缩进 8 格以上，右边容易顶出画面）。
3. 渲染器会吃掉第一行的前导空格。第一行去掉共同缩进后还有缩进的，把这些空格换成 U+2800（盲文空白，不算空白字符，不会被吃掉）；
   render_ep.py 渲染时再把它当空格画。
用法: fix_code.py <列模型 vmd>"""
import re, sys
from pathlib import Path
p = Path(sys.argv[1]); parts = re.split(r'(\n---\n)', p.read_text()); n1 = n2 = n3 = 0
for i, s in enumerate(parts):
    m = re.search(r'\[visual:\s*code[^\]]*\]\n', s)
    if not m: continue
    head, rest = s[:m.end()], s[m.end():]
    cut = re.search(r'\n===HIGHLIGHT===|\n\[narration\]|\n\[sidebar\]|\n\[example\]', rest)
    code, tail = (rest[:cut.start()], rest[cut.start():]) if cut else (rest, '')
    tail, k = re.subn(r'^(lines?=)(\d+)[ \t]*$', r'\1\2-\2', tail, flags=re.M); n1 += k
    lines = code.replace('⠀', ' ').split('\n')
    ne = [l for l in lines if l.strip()]
    if ne:
        ind = min(len(l) - len(l.lstrip(' ')) for l in ne)
        if ind: lines = [l[ind:] if l.strip() else l for l in lines]; n2 += 1
        f = next(k for k, l in enumerate(lines) if l.strip())
        lead = len(lines[f]) - len(lines[f].lstrip(' '))
        if lead: lines[f] = '⠀' * lead + lines[f][lead:]; n3 += 1
    parts[i] = head + '\n'.join(lines) + tail
p.write_text(''.join(parts)); print(p.name, f"lines=N 改了 {n1} 处；去共同缩进 {n2} 段；首行缩进保住 {n3} 段")
