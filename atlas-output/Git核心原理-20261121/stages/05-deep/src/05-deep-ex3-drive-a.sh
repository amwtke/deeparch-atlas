#!/bin/bash
# Mac 端驱动: 跑两次 (a),比较两份日志
D="$(cd "$(dirname "$0")" && pwd)"
cd /tmp
for n in 1 2; do
  limactl shell git-lab bash -s -- $n < "$D/05-deep-ex3-a-plain.sh" > "$D/logs/D3-a-plain$([ $n = 2 ] && echo -run2).log" 2>&1
done
{ echo "# diff D3-a-plain.log D3-a-plain-run2.log (目录后缀不同, 其余应一致)"; diff "$D/logs/D3-a-plain.log" "$D/logs/D3-a-plain-run2.log" && echo "# 两份日志逐字节相同"; } > "$D/logs/D3-a-diff.log" 2>&1
cat "$D/logs/D3-a-diff.log"
