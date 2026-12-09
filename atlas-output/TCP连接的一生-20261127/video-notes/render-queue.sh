#!/bin/bash
# 串行渲染 12 集；mp4 已存在且 >1MB 的跳过（FORCE=1 时不跳过，旧的挪到 logs/old-render/）。用 render_ep.py 带上这一部片子的读音补充表。
D="$(cd "$(dirname "$0")/.." && pwd)"
REPO="${DEEPARCH_VIDEO:-$HOME/workshop/deeparch-video}"
B=tcp
caffeinate -i -w $$ &
# render_ep.py 的补丁会改画面，流水线自己的缓存键看不到，所以用单独的缓存目录；上限放大，改几个场景重渲时其余场景能走缓存
export DEEPARCH_CACHE_DIR="${DEEPARCH_CACHE_DIR:-${TMPDIR:-/tmp}/tcp-film-render-cache}"
export DEEPARCH_CACHE_MAX_GB="${DEEPARCH_CACHE_MAX_GB:-200}"
# 注意：同一个目录下不要同时跑两个渲染（包括 --only-scenes 的试渲染），它们共用一个临时目录，会互相删文件
EPS="${EPS:-ep0-toc ep1-what ep2-why ep2x-windows ep3-how ep4a-origin ep4b-origin ep5a-deep ep5b-deep ep6-comparison ep7-synthesis ep7x-two-systems}"
mkdir -p "$D/video-notes/logs"
for ep in $EPS; do
  n=${ep%%-*}; n=${n#ep}
  MP4="$D/$B-$ep.mp4"
  if [ -f "$MP4" ] && [ $(stat -f%z "$MP4") -gt 1000000 ] && [ -z "$FORCE" ]; then continue; fi
  if [ -f "$MP4" ]; then mkdir -p "$D/video-notes/logs/old-render"; mv "$MP4" "$D/video-notes/logs/old-render/"; fi
  echo "$(date '+%F %T') >>> render $ep" >> "$D/video-notes/logs/queue.log"
  sha_before=$(shasum -a 256 "$D/$B-$ep.vmd" | cut -d' ' -f1)
  "$REPO/venv/bin/python" "$D/video-notes/render_ep.py" "$D/$B-$ep.vmd" --theme anthropic --lint strict > "$D/video-notes/logs/render-ep$n.log" 2>&1
  rc=$?
  sha_after=$(shasum -a 256 "$D/$B-$ep.vmd" | cut -d' ' -f1)
  (cd "$REPO" && venv/bin/python "$D/video-notes/verify_ep.py" "$D" "$B-$ep" "$rc" "$sha_before" "$sha_after") >> "$D/video-notes/logs/queue.log" 2>&1
  echo "$(date '+%F %T') <<< done $ep rc=$rc" >> "$D/video-notes/logs/queue.log"
done
echo "$(date '+%F %T') QUEUE COMPLETE" >> "$D/video-notes/logs/queue.log"
