#!/bin/sh
# 把一张 SVG 用无界面的 Chrome 画成 PNG，用来检查图有没有字压字、出框。
# 用法：sh 06-svg2png.sh <图.svg> <输出.png>
# 只用无界面模式，不碰正在用的浏览器窗口。
set -e
svg="$1"; out="$2"
[ -f "$svg" ] || { echo "找不到 $svg" >&2; exit 1; }
chrome="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
[ -x "$chrome" ] || { echo "找不到 Chrome" >&2; exit 1; }
tmp=$(mktemp -d)
cp "$svg" "$tmp/fig.svg"
size=$(python3 - "$svg" <<'PY'
import re,sys
s=open(sys.argv[1],encoding='utf-8').read(2000)
m=re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"',s)
print(f"{int(float(m.group(1)))},{int(float(m.group(2)))}")
PY
)
"$chrome" --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=1 \
  --window-size="$size" --screenshot="$tmp/out.png" "file://$tmp/fig.svg" >/dev/null 2>&1
mv "$tmp/out.png" "$out"
rm -rf "$tmp"
echo "写出 $out ($size)"
