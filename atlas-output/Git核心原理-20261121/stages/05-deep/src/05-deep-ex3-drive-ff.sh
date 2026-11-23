#!/bin/bash
D="$(cd "$(dirname "$0")" && pwd)"
cd /tmp
limactl shell git-lab mkdir -p /home/lima.guest/lab/deep/ex3/gdb
limactl copy "$D/05-deep-ex3-ff.gdb" git-lab:/home/lima.guest/lab/deep/ex3/gdb/ff.gdb
limactl shell git-lab bash -s < "$D/05-deep-ex3-ff.sh" > "$D/logs/D3-d-ff.log" 2>&1
wc -l "$D/logs/D3-d-ff.log"
