#!/bin/bash
# 附篇《三个窗口》§6 的 Reactive Streams 演示。和网络无关，只需要 JDK：
#   apt-get install -y --no-install-recommends openjdk-21-jdk-headless
#   cd /lab/why && bash 02w-rs.sh            只跑后加的那两次：bash 02w-rs.sh W8
set -u
cd /lab/why || exit 2
ONLY="${1:-all}"
note() { printf '# %s\n' "$*" >> "$LOG"; }
cmd()  { printf '$ %s\n' "$*" >> "$LOG"; eval "$*" >> "$LOG" 2>&1; }
if [ "$ONLY" = all ] || [ "$ONLY" = W7 ]; then
LOG=logs/W7-reactive-streams.log; : > "$LOG"
cmd "java -version 2>&1 | head -1"
note "上游(Publisher)手里有现成的数，想发多快都行；下游(Subscriber)每秒只处理 100 个，最多存 64 个"
note "一、下游先 request(64)，之后每处理完 1 个再 request(1)。一共 1000 个"
cmd "java RsDemo.java paced 1000"
note "二、同上，但下游处理到第 200 个时停 2 秒，这 2 秒里不调用 request。一共 500 个"
cmd "java RsDemo.java pause 500"
note "三、下游一上来就 request(Long.MAX_VALUE)。一共 500 个"
cmd "java RsDemo.java unbounded 500"
fi

# 下面两次是后加的：回答"背压为什么不用拥塞窗口"。单独记一个日志
if [ "$ONLY" = all ] || [ "$ONLY" = W8 ]; then
LOG=logs/W8-relay.log; : > "$LOG"
note "在上游和下游之间加一个中间环节，照着第二篇的窄路做：每秒只转 119 个，最多存 20 个。下游不限速。一共 1000 个"
note "一、中间环节也用 request 向上游报余量：先要 20 个，每转走 1 个再要 1 个"
cmd "java RsDemo.java relay 1000"
note "二、中间环节不报余量(一上来就要 Long.MAX_VALUE)，存不下就丢"
cmd "java RsDemo.java relay-drop 1000"
fi
