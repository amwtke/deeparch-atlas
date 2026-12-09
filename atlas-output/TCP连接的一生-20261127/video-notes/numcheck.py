"""把一集 vmd 里出现的数字（口播 + 非代码画面）逐个到原文里查，列出原文里找不到的。
用法: numcheck.py <vmd>   （只读；找不到不一定是错，可能是换了单位或合计，需人工看）"""
import re, sys
from pathlib import Path
D = Path(__file__).resolve().parent.parent
md = (D / "TCP连接的一生-atlas.md").read_text()
mdn = md.replace(",", "").replace("，", "")
vmd = Path(sys.argv[1]).read_text()
CN = dict(zip("零一二两三四五六七八九十", [0,1,2,2,3,4,5,6,7,8,9,10]))
miss = {}
for i, sc in enumerate([s for s in re.split(r'\n---\n', vmd) if '[visual:' in s], 1):
    m = re.search(r'\[visual:\s*(\w+)', sc); ty = m.group(1)
    body = sc
    if ty in ("code_explain", "code"):
        body = sc.split('[narration]', 1)[1] if '[narration]' in sc else ''
    body = re.sub(r'pics/[\w\-./]+', '', body); body = re.sub(r'^scroll \d+$', '', body, flags=re.M); body = re.sub(r'^## .*$', '', body, flags=re.M)
    for num in re.findall(r'(?<![\w.])\d[\d,]*(?:\.\d+)?(?![\w])', body):
        n = num.replace(",", "")
        if len(n.replace(".", "")) < 3 and "." not in n: continue      # 忽略 1~2 位整数
        if n in mdn: continue
        miss.setdefault(n, []).append(i)
print(f"{Path(sys.argv[1]).name}: 原文里找不到的数字 {len(miss)} 个")
for n, sc in miss.items(): print(f"   {n}  场景 {sorted(set(sc))}")
