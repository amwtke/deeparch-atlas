#!/bin/bash
D="$(cd "$(dirname "$0")" && pwd)"
cd /tmp
limactl copy "$D/05-mini-merge-rebase.py" git-lab:/home/lima.guest/lab/deep/ex3/mini.py
limactl shell git-lab bash -s < "$D/05-deep-ex3-e-mini.sh" > "$D/logs/D3-e-mini.log" 2>&1
cat "$D/logs/D3-e-mini.log"
