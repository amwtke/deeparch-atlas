# §12 两张图的规格

这一节只画两张图。第二组实验（A4、B1、B2）和第一组（A1）搭法相同、数据走的路相同，只是连接数、发送缓冲区、对方窗口的可调项不同，所以放进图 B，不另画图 C。

## 图 A：pics/05-08-cwnd-path.svg

标题：§12 一个包出门之前，拥塞窗口在哪一步拦它

副标题：上半是新数据从程序走到线上，要过三道检查；下半是确认回来以后窗口怎么变，以及重发那条路；红色的是这次改的那一问。

版面：画布 1200 宽，高 720 左右。上半一条从左到右的主路，下半左边一条确认回来的路，右边一条重发的路；最下面一排放连接记录里相关的字段。函数一共七个，只出现在卡片第二行的小字里。

上半，从左到右五张卡片，每张两行字（第一行白话，第二行小字是函数名和位置）：

1. 谁在动：程序。卡片：程序 send。小字：系统调用，数据先放进发送队列（`tcp_sendmsg_locked` 不画在图里，只在正文里出现）。
2. 卡片：把数据往下推。小字：`tcp_push`（net/ipv4/tcp.c:751），再往下 `tcp_write_xmit`（net/ipv4/tcp_output.c:2966）。字：每次从发送队列头取一个包，发之前过下面三道。
3. 卡片（红色，加粗边框）：第一道，拥塞窗口。小字：`tcp_cwnd_test`（net/ipv4/tcp_output.c:2303），被调用处 3011 行。字：在途包数不小于 snd_cwnd 就返回 0，停。旁边挂一块红色标签：改的判断，3011 行：非初始命名空间里额度直接等于 max_segs，不比。
4. 卡片：第二道，对方窗口。小字：`tcp_snd_wnd_test`（net/ipv4/tcp_output.c:3026）。字：放不下就停。字段 snd_wnd。
5. 卡片（橙色）：第三道，大包要不要再等一等。小字：`tcp_tso_should_defer`（net/ipv4/tcp_output.c:2431）。字：补丁第二处，开头加 goto send_now，非初始命名空间里直接放行；里面有一句断言 BUG_ON，要求窗口大于在途数（2459 行）。

箭头：1 到 2 到 3 到 4 到 5，主路用灰蓝色。5 之后一根绿色箭头指向右端的小卡片"发出去"。3、4 各有一根向下的短箭头，指向一块灰色小卡片"停，等确认回来再发"，箭头上写"没过"；这块卡片再用一根虚线指到下半的"确认回来"。3 上再画一根红色虚线箭头，绕过 3 直接连到 4，箭头上写"改过的内核：非初始命名空间不比"。

下半左边，确认回来的路，两张卡片（接着上面编成卡片 6 和卡片 7），谁在动写"软中断"：

6. 卡片：确认回来，改窗口。小字：`tcp_cong_control`（net/ipv4/tcp_input.c:3858）。字：丢包恢复或者通知过拥塞时按比例减（tcp_cwnd_reduction），否则调算法的涨（tcp_cong_avoid）。
7. 卡片：涨不涨，看有没有被卡住。小字：cubic（net/ipv4/tcp_cubic.c:329）。字：窗口没被卡住过就不涨。箭头从卡片 3 指过来，上写"发完以后记下：在途数到了窗口，就记 is_cwnd_limited（tcp_output.c:3085）"。

下半右边，重发的路：一张卡片（卡片 8），小字 `tcp_xmit_retransmit_queue`（net/ipv4/tcp_output.c:3727）。字：自己也比一次窗口，snd_cwnd 减在途数不到 1 就停（3753 行）；"这次没改"，用深灰色。箭头从"确认回来"指进来，标"发现丢了"。

最下面一排，五个紫色小框，画 tcp_sock 里的字段，从左到右：snd_cwnd（拥塞窗口，单位是包，起步 10：tcp.c:457）；snd_wnd（对方窗口）；packets_out、sacked_out、lost_out、retrans_out（在途包数 = packets_out 减 sacked_out 加 lost_out 再加 retrans_out，这里写成：packets_out 减（sacked_out 加 lost_out）加 retrans_out，include/net/tcp.h:1453）；is_cwnd_limited（最近有没有被卡住）。再加一个小框 icsk_ca_state（当前状态）。每个小框画一根细线连到上面用它的卡片：snd_cwnd 连卡片 3 和卡片 6；snd_wnd 连卡片 4；packets_out 一组连卡片 3、卡片 8；is_cwnd_limited 连卡片 7；icsk_ca_state 连卡片 5 和卡片 6。

右下角小字：窗口是每条连接各存一个，机器上没有统一的额度（对应 C8·一台机器上很多程序）。左下角小字：C5·路上容量没人报：窗口的数是发送方自己试出来的。

配色沿用项目里固定的五色：程序、软中断用蓝色；被改的判断用红色；检查和重发用橙色；发出去、对方窗口用绿色；字段用紫色。

## 图 B：pics/05-08-cwnd-exp.svg

标题：§12 实验：窄路上，不看拥塞窗口的发送方

副标题：上下两栏对着看，同一样东西画在同一个位置；上栏没改的内核 7.0.0-lab00，下栏改过的内核 7.0.0-lab08；每栏上面一条是数据走的路，下面是量到的数。

版面：画布 1200 宽，高 900 左右。左边一列是栏名。每栏里从左到右画三个命名空间：client、router、server，各一个大框，两栏里这三个框的位置、大小相同。框之间的连线是粗线，上面写地址。

每栏的框里：

- client 框：程序 xfer.py client（Python 的 socket，一次 send 256 KiB，传 20 MB）；一块"连接记录"卡片，里面画两个横条：snd_cwnd（窗口）和在途包数，两栏位置相同，用来对比；框下沿一块小卡片"采样：每 0.5 秒记一次 ss -tin 和 ss -tm"（run.sh 的 sampler）。
- router 框：左右两个出口。往 client 的出口 eth-c：延迟 20 毫秒（run.sh 的 setup）。往 server 的出口 eth-s：先延迟 20 毫秒，再接一块 tbf 队列：10 Mbit、突发 6000 字节、队列上限 75000 字节（日志：mod-B1.log 第 19 行，tbf 一行写着 lat 55.2ms）。tbf 队列画成一排格子，上栏几乎空，下栏灌满，格子外画一根向下的箭头标"丢"。
- server 框：程序 xfer.py server（读到对方关写端为止）。

连线：client 到 router 到 server 的粗线标 10.0.1.2、10.0.2.2、端口 9000（run.sh 的 setup 和 PORT）。从 server 回 client 画一根细的虚线，标"确认，往返约 40 毫秒"（base-B1.ss 里 minrtt:40.283）。

两栏用的是同一套 B1 的可调项：client 的发送缓冲区固定 4194304，server 的接收缓冲区 4096 4194304 16777216（日志：base-B1.log 和 mod-B1.log 的第 11 到 15 行）。写在图的顶部一行小字里。

上栏（没改的 7.0.0-lab00）要标的数：

1. client 连接记录里的两个横条：窗口 80，在途 80（日志：base-B1.ss 第 10 行，cwnd:80、unacked:80）；整遍采样里窗口最大 80、`unacked` 最大 107（base-summary.txt 的 B1_max_cwnd；base-B1.ss 里 unacked: 的最大值）。
2. tbf 队列旁边：丢 15（base-B1.log 第 44 行 dropped 15；base-summary.txt 的 B1_router_drops）。
3. client 到 server 的线上：一条中等粗细的蓝线，标"用时 16.821 秒（第二遍 16.826）"（base-summary.txt 的 B1_secs；base-summary.run2.txt 的 B1_secs）。
4. 线尾一行小字：重发 30 段，超时 0 次（base-summary.txt 的 B1_TcpRetransSegs、B1_TcpExtTCPTimeouts；base-B1.log 第 31 到 35 行）。

下栏（改过的 7.0.0-lab08）要标的数：

1. client 连接记录里的两个横条：画一个取样点，窗口 2，在途 1661，其中对方已收到 284、判成丢了 1377，正在重发 2（日志：mod-B1.ss 第 4 行，cwnd:2、unacked:1661、sacked:284、lost:1377、retrans:2/609）；整遍采样里窗口最大 192（mod-summary.txt 的 B1_max_cwnd）、`unacked` 最大 2067（mod-B1.ss 里 unacked: 的最大值）。在途那条横条画得比窗口那条长得多，并且延出框外，旁边写"在途超过窗口：89 次采样里 89 次"（mod-B1.ss 逐行比较 unacked: 和 cwnd:）。
2. 紧挨连接记录画一块小卡片"发送缓冲区"：上限 4194304，已排队字节最大 3520817（mod-B1.mem 的 tb 和 w）。卡片旁边小字：对方窗口 snd_wnd 在 2136064 到 7122944 之间，没到顶（mod-B1.ss 里 snd_wnd: 的最小和最大值）。
3. tbf 队列旁边：队列画满，丢 9280（mod-B1.log 第 44 行 dropped 9280；mod-summary.txt 的 B1_router_drops）。
4. client 到 server 的线上：一条细而断断续续的蓝线，标"用时 46.188 秒（第二遍 46.035）"（mod-summary.txt 的 B1_secs；mod-summary.run2.txt 的 B1_secs）。线上叠画红色小箭头往回绕，标"重发"。
5. 线尾一行小字：重发 10055 段（其中超时以后重发 9270 段，快速重发 734 段），超时 51 次（mod-B1.log 第 31 到 35 行；mod-summary.txt 的 B1_TcpRetransSegs、B1_TcpExtTCPSlowStartRetrans、B1_TcpExtTCPFastRetrans、B1_TcpExtTCPTimeouts）。

两栏之间画一条对比带，一行一组，把另外三组实验的数摆在同一张表里（左没改，右改过，每格第 1 遍 / 第 2 遍）：

- A1（默认参数，一条 20 MB）：用时 16.857 / 16.819 对 58.801 / 100.337（第二遍没传完）；丢 18 / 13 对 10034 / 1879；超时 0 / 0 对 72 / 3（base-summary.txt、base-summary.run2.txt、mod-summary.txt、mod-summary.run2.txt 的 A1_secs、A1_router_drops、A1_TcpExtTCPTimeouts；A1_done 在 mod-summary.run2.txt 里是 0）。
- A4（四条各 8 MB）：用时 27.016 / 27.146 对 50.061 / 45.386；丢 136 / 120 对 9678 / 9574（A4_secs、A4_router_drops，同上四个文件）。
- B1（一条 20 MB，发送缓冲区 4 MiB）：已经画在两栏里，这一行只写"见上下两栏"。
- B2（一条 20 MB，发送缓冲区 16 MiB）：用时 16.816 / 16.815 对 28.290 / 27.586；丢 15 / 15 对 7001 / 7253；改过的内核里在途最大 7133，发送缓冲区上限 16777216（B2_secs、B2_router_drops，同上四个文件；mod-B2.ss 里 unacked: 的最大值；mod-B2.mem 的 tb）。

右下角小字：A1 在改过的内核上两遍差得很大（58.801 秒传完，100.337 秒没传完），只能看量级；和时间有关的数是两台实验机有时同时在跑的情况下量的。

左下角小字：发包的都是正常的程序和正常的连接，没有造包、改包；四组里发送方都是同一种内核，没有测"不看窗口的发送方挤占别的连接"。

配色同图 A：改过的内核那一栏里，在途超过窗口的部分、丢掉的包、重发的箭头用红色；窗口、发送缓冲区用紫色；数据线用蓝色；窄路队列用橙色；传完、没改的在途用绿色。
