"""高图改成满宽滚动显示。
渲染器对「高/宽 <= 1.05」的图整张缩进显示区（960 高），1920x1650 的终端图会被缩到 58%，字看不清。
做法（不改渲染器）：把高度 > 1150 的图在底部补空白到 2040 高，另存到 pics/tall/，
渲染器就按满宽显示并滚动；再把场景里的 `scroll auto` 换成手动的几个停靠位置，最远只滚到原图底部，不露出补的空白。
用法: tall_images.py <列模型 vmd>   （原地改；可重复运行）"""
import re, sys
from pathlib import Path
from PIL import Image
D = Path(__file__).resolve().parent.parent
DISPLAY_H, PAD_H, LIMIT = 960, 2040, 1150
p = Path(sys.argv[1]); t = p.read_text()
parts = re.split(r'(\n---\n)', t); n = 0
for i, s in enumerate(parts):
    m = re.search(r'\[visual:\s*html_slide[^\n]*image="pics/([\w\-.]+\.png)"', s)
    if not m: continue
    name = m.group(1); src = D / "pics" / name
    with Image.open(src) as im:
        w, h = im.size
        if w != 1920 or h <= LIMIT: continue
        out = D / "pics" / "tall" / name; out.parent.mkdir(exist_ok=True)
        if not out.exists():
            im = im.convert("RGB"); bg = im.getpixel((5, 5))
            # 高度已经超过 PAD_H 的图，渲染器本来就按满宽滚动，不补白，原样另存
            canvas = Image.new("RGB", (w, max(PAD_H, h)), bg); canvas.paste(im, (0, 0)); canvas.save(out)
    S = h - DISPLAY_H
    k = max(1, -(-S // 760))                      # 每屏最多滚 760 像素
    stops = [round(S * j / k) for j in range(k + 1)]
    names = ["第一屏", "第二屏", "第三屏", "第四屏", "第五屏", "第六屏"]
    steps = "\n\n".join(f"[step: {names[k]}]\nscroll {y}" for k, y in enumerate(stops))
    s2 = s.replace(f'image="pics/{name}"', f'image="pics/tall/{name}"')
    s2, c = re.subn(r'\[step:\s*auto\]\s*\n\s*scroll auto', steps, s2)
    assert c == 1, (p.name, name)
    parts[i] = s2; n += 1
p.write_text("".join(parts)); print(p.name, "tall scenes converted:", n)
