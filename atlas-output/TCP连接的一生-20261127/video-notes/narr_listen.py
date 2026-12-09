"""配音把句子里的 listen 读错（元音读成 ei）。只改口播：并列列举里的 listen 不动（那种写法读得对），
其余按上下文换成「监听调用」或「监听」。画面不动。
用法: narr_listen.py <vmd> [--dry]"""
import re, sys
from pathlib import Path
p = Path(sys.argv[1]); dry = '--dry' in sys.argv
parts = re.split(r'(\n---\n)', p.read_text()); n = 0; shown = []
def fix(narr):
    global n
    def rep(m):
        global n
        pre, post = m.group(1), m.group(3)
        before = narr[max(0, m.start() - 4):m.start() + len(pre)]
        after = narr[m.end() - len(post):m.end() + 3]
        if before.rstrip().endswith('、') or after.lstrip().startswith('、'): return m.group(0)
        nxt = after.lstrip()[:1]
        word = '监听调用' if nxt in '给的时里只把有参那开，。' and not re.search(r'(正在|没人|上|各自|找|服务端)\s*$', before) else '监听'
        n += 1; shown.append((narr[max(0, m.start() - 8):m.start()] + '[' + word + ']' + narr[m.end():m.end() + 8]).replace('\n', ' '))
        return word
    return re.sub(r'( ?)(listen)( ?)', rep, narr)
for i, s in enumerate(parts):
    if '[narration]' not in s: continue
    head, narr = s.split('[narration]', 1)
    parts[i] = head + '[narration]' + fix(narr)
if not dry: p.write_text(''.join(parts))
print(p.name, n)
if dry:
    for x in shown: print('   ', x)
