#!/bin/bash
# 不传新数据，只从 W4 的抓包全文里把"接收方回的包"挑出来看。在 02w-lab.sh 跑完之后运行：
#   cd /lab/why && bash 02w-acks.sh
set -u
cd /lab/why || exit 2
LOG=logs/W5-ack-content.log; : > "$LOG"
note() { printf '# %s\n' "$*" >> "$LOG"; }
cmd()  { printf '$ %s\n' "$*" >> "$LOG"; eval "$*" >> "$LOG" 2>&1; }
note "这一步不传新的数据。W4(内核的 TCP，窄路)的抓包全文在 logs/W4-tcpdump.txt，从里面挑接收方回的包来看"
note "先去掉每行里的时间戳选项，短一点好读；行号不变"
cmd "sed -E 's/TS val [0-9]+ ecr [0-9]+,?//; s/nop,nop,?//g; s/, options \[\]//' logs/W4-tcpdump.txt > out/w4.txt; wc -l < out/w4.txt"
note "一、包按顺序到的时候：发送方的头两个数据包(第 4、5 行)，接收方回的头两个包(第 9、12 行)"
cmd "sed -n '4,5p;9p;12p' out/w4.txt"
N=$(grep -n -m1 'sack 1' out/w4.txt | cut -d: -f1)
note "二、中间少了一段的时候：第 $((N-2)) 到 $((N+2)) 行"
cmd "sed -n '$((N-2)),$((N+2))p' out/w4.txt"
M=$(awk -v n=$N 'NR > n && /10.0.2.2.9000 >/ && !/ack 209961,/ {print NR; exit}' out/w4.txt)
note "三、缺的那一段补到了：接收方的确认号第一次往前走(第 $M 行)，连同它前面那一个确认"
cmd "awk -v m=$M 'NR < m && /10.0.2.2.9000 >/ {last = \$0} NR == m {print last; print}' out/w4.txt"
note "接收方一共回了多少个不带数据的确认，其中多少个带着 sack"
cmd "grep -c '10.0.2.2.9000 >.*Flags \[\.\].*length 0' out/w4.txt; grep -c 'sack [0-9]' out/w4.txt"
note "发送方一共发了多少个带数据的包(抓包里的行数)"
cmd "grep '> 10.0.2.2.9000' out/w4.txt | grep -vc 'length 0'"
