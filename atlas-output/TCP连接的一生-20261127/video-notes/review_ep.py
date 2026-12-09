import re, sys, subprocess
from pathlib import Path
D = Path(__file__).resolve().parent.parent
vmd = Path(sys.argv[1]); t = vmd.read_text()
scenes = [s for s in re.split(r'\n---\n', t) if '[visual:' in s]
narr = []; issues = []
types = {}
for i, s in enumerate(scenes, 1):
    m = re.search(r'\[visual:\s*(\w+)', s); ty = m.group(1); types[ty] = types.get(ty, 0) + 1
    n = s.split('[narration]', 1)[1].strip() if '[narration]' in s else ''
    ex = re.search(r'\[example\](.*?)(?=\n\[narration\]|\Z)', s, re.S)
    narr.append(n + (ex.group(1) if ex else ''))
    if re.search(r'(?i)atlas|facetime|html_slide|\bcode\b|spotlight|adv_animation|statemap|recap|analogy|layers|timeline|ascii|场景类型|visual:', n): issues.append(f"S{i} narration 术语: {n[:40]}")
    if re.search(r'\*\*|`|^#', n, re.M): issues.append(f"S{i} narration markdown")
    fig = re.findall(r'闸门|搭车|监工|账本|记账|撞线|撞墙|隐身|赌注|栅栏|杀手锏|钉死|灵魂|基石|魔法|秘密武器|优雅|精妙|好比|想象一下|打个比方|待核|未核实|验收', n)
    if fig: issues.append(f"S{i} 旁白不是白话: {sorted(set(fig))}")
    if re.search(r'C[1-9](?![·，,、0-9])', n): issues.append(f"S{i} 旁白里约束编号没带短名")
    vis = s.split('[narration]')[0]
    if ty not in ('code', 'code_explain') and re.search(r'[→①②③④⑤⑥⑦⑧⑨]', vis): issues.append(f"S{i} 画面豆腐字 {re.findall(r'[→①-⑨]', vis)[:3]}")
    if ty in ('code', 'code_explain'):
        title = re.search(r'\[visual:[^\]]*\]', s).group(0)
        body = s[s.index(title)+len(title):]
        code = re.split(r'\n===HIGHLIGHT===|\n\[narration\]|\n\[sidebar\]|\n\[example\]', body)[0].strip('\n')
        if re.search(r'伪代码|示意|demo|演示', title): continue
        # 画面上为了不超宽，会把 tab 换成空格、把长行折成两行、把长注释拆开；比较时忽略空白，
        # 每一行（去掉行尾续行符、去掉注释行开头的 #）必须是出处里某一行的一部分。
        def norm(x): return re.sub(r'[\s\u2800]+', '', x)
        lines = [l for l in code.split('\n') if l.strip() and l.strip() not in ('...', '…', '/* ... */')]
        def cands(l):
            l = l.rstrip(); l = l[:-1] if l.endswith('\\') else l
            c = [norm(l)]
            if l.strip().startswith('#'): c.append(norm(l.strip().lstrip('#')))
            return [x for x in c if x]
        if re.search(r'实测|日志|原文', title):
            if '_MDN' not in globals(): globals()['_MDN'] = norm((D/'TCP连接的一生-atlas.md').read_text())
            miss = [l for l in lines if not any(c in _MDN for c in cands(l))]
            if miss: issues.append(f"S{i} 实测日志不是原文（{title[:50]}），{len(miss)} 行找不到: {miss[:2]}")
            continue
        if '_SRCN' not in globals():
            SKIP = {'logs', 'logs-old', 'pages', 'parts', 'parts-x', 'parts-v1', 'notes', '__pycache__', 'figs'}
            SUF = {'.py', '.sh', '.c', '.h', '.bt', '.rs', '.java', '.patch', '.diff', '.S', '.txt', '.rst'}
            roots = []
            for sd in (D/'stages').glob('*/src'):
                for p in sd.rglob('*'):
                    if p.is_file() and p.suffix in SUF and not (SKIP & set(p.relative_to(sd).parts)):
                        roots.append(p)
            globals()['_SRCN'] = [norm(p.read_text(errors='ignore')) for p in roots]
        miss = [l for l in lines if not any(any(c in x for x in _SRCN) for c in cands(l))]
        whole = norm(''.join(l for l in lines if not l.strip().startswith('#')))
        if miss: issues.append(f"S{i} 源码有 {len(miss)} 行在出处里找不到（{title[:60]}）: {miss[:2]}")
chars = sum(len(re.sub(r'\s', '', x)) for x in narr)
print(f"{vmd.name}: {len(scenes)} 场景, 类型 {types}, 口播 {chars} 字, 估时 {(chars/5.4+len(scenes)*1.5)/60:.1f} min")
first = scenes[0]; last = scenes[-1]
print("首场:", re.search(r'\[visual:\s*\w+', first).group(0), first.split('\n')[first.split('\n').index([l for l in first.split('\n') if l.startswith('[visual')][0])+1][:30])
print("末场:", re.search(r'\[visual:\s*\w+', last).group(0), '|', last.split('[narration]')[-1].strip()[-60:])
for x in issues: print("  !", x)
print("ISSUES", len(issues))
