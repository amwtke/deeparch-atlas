#!/bin/bash
# 等排队渲染结束后，把指定的几集重渲一遍（没改的场景走缓存）。用法: rerender-after-queue.sh ep1-what [...]
D="$(cd "$(dirname "$0")/.." && pwd)"
while pgrep -f "video-notes/render-queue.sh" >/dev/null; do sleep 30; done
for ep in "$@"; do
  [ -f "$D/tcp-$ep.mp4" ] && mv "$D/tcp-$ep.mp4" "$D/video-notes/logs/tcp-$ep.before-fix.mp4"
done
EPS="$*" "$D/video-notes/render-queue.sh"
