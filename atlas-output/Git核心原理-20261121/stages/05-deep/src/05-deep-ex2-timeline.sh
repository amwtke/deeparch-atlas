#!/bin/bash
# D2-d: T2 的时间线. 先在 strace 下跑一次(GIT_TRACE2_PERF + GIT_TRACE_PERFORMANCE 同时打开)合并成表, 再不带 strace 跑一次取各区域的耗时
. /home/lima.guest/lab/deep/ex2/scripts/05-deep-ex2-lib.sh
fresh timeline-A
rm -f /tmp/ex2-A.strace /tmp/ex2-A.perf /tmp/ex2-A.perfm
say "A 次: strace -ttt -f -y + GIT_TRACE2_PERF + GIT_TRACE_PERFORMANCE, 命令 git checkout feature"
printf '$ GIT_TRACE2_PERF=/tmp/ex2-A.perf GIT_TRACE_PERFORMANCE=/tmp/ex2-A.perfm strace -ttt -f -y -s 40 -o /tmp/ex2-A.strace git checkout feature\n'
GIT_TRACE2_PERF=/tmp/ex2-A.perf GIT_TRACE_PERFORMANCE=/tmp/ex2-A.perfm strace -ttt -f -y -s 40 -o /tmp/ex2-A.strace git checkout feature; echo "# exit=$?"
printf '$ python3 05-deep-ex2-timeline.py /tmp/ex2-A.strace /tmp/ex2-A.perf /tmp/ex2-A.perfm\n'
python3 $EX/scripts/05-deep-ex2-timeline.py /tmp/ex2-A.strace /tmp/ex2-A.perf /tmp/ex2-A.perfm
say "---- trace2 原始区域事件(A 次, 在 strace 下), 供核对 ----"
q "grep -E 'region_enter|region_leave' /tmp/ex2-A.perf | awk -F'|' '{printf \"%s|t_abs=%s|t_rel=%s|%s|%s\\n\", \$4, \$6, \$7, \$8, \$9}'"
q "cat /tmp/ex2-A.perfm | sed 's/^[0-9:.]* [^ ]* //'"
fresh timeline-B
rm -f /tmp/ex2-B.perf /tmp/ex2-B.perfm
say "B 次: 不带 strace, 只开 GIT_TRACE2_PERF + GIT_TRACE_PERFORMANCE, 命令 git checkout feature"
printf '$ GIT_TRACE2_PERF=/tmp/ex2-B.perf GIT_TRACE_PERFORMANCE=/tmp/ex2-B.perfm git checkout feature\n'
GIT_TRACE2_PERF=/tmp/ex2-B.perf GIT_TRACE_PERFORMANCE=/tmp/ex2-B.perfm git checkout feature; echo "# exit=$?"
q "grep -E 'region_enter|region_leave' /tmp/ex2-B.perf | awk -F'|' '{printf \"%s|t_abs=%s|t_rel=%s|%s|%s\\n\", \$4, \$6, \$7, \$8, \$9}'"
q "cat /tmp/ex2-B.perfm | sed 's/^[0-9:.]* [^ ]* //'"
