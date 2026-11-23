#!/bin/bash
D="$(cd "$(dirname "$0")" && pwd)"
cd /tmp
limactl shell git-lab mkdir -p /home/lima.guest/lab/deep/ex3/gdb
limactl copy "$D/05-deep-ex3-g-T7.gdb" git-lab:/home/lima.guest/lab/deep/ex3/gdb/g-T7.gdb
limactl shell git-lab bash -s -- plain < "$D/05-deep-ex3-g-T7.sh" > "$D/logs/D3-g-T7-plain.log" 2>&1
for c in 1a 1b 2a 2b; do
  limactl shell git-lab bash -s -- gdb $c < "$D/05-deep-ex3-g-T7.sh" 2>&1 | grep -v "^Breakpoint [0-9]* at" > "$D/logs/D3-g-T7-$c-gdb.log"
done
wc -l "$D"/logs/D3-g-T7-*.log
