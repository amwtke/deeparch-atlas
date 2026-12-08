# §9 两张图的规格

## 图 A：pics/05-05-backlog-path.svg

标题：§9 程序占着连接记录的时候，包去哪里

副标题：上半是包到了，软中断在占用标记上分成两条路；下半是程序放锁时把待办补做完；红色的是这次改的那一步。

版面：画布 1200 宽，高 700 左右。上下两条泳道，左边各有一块泳道名。上泳道名"软中断（包到了）"，下泳道名"程序（占着，再放手）"。右侧留一列画连接记录上的几样东西。

上泳道，从左到右：

1. 卡片：收包入口，看占用标记。小字：`tcp_v4_rcv`（net/ipv4/tcp_ipv4.c:2147）。卡片里画一个判断：`sock_owned_by_user`（include/net/sock.h:1807），问"占用标记 owned 是 1 吗"。
2. 判断的上出口（标"0，没占着"，蓝色）：卡片"当场处理"，小字 `tcp_v4_do_rcv`（net/ipv4/tcp_ipv4.c:1859）。字：软中断自己把包处理完。
3. 判断的下出口（标"1，占着"，橙色）：卡片"排进待办队列"，小字 `tcp_add_backlog`（net/ipv4/tcp_ipv4.c:1973）。卡片里竖着列三步：先试着并到队尾的包（net/ipv4/tcp_ipv4.c:2008，字"这一步不看上限"）；算 `limit`（net/ipv4/tcp_ipv4.c:2088 到 2098，字"接收缓冲区的 2 倍加发送缓冲区的一半加 64 KB"）；调 `sk_add_backlog`（include/net/sock.h:1156）。
4. 算 `limit` 那一行用红色，加粗边框，旁边挂红色标签："改的那一步：不是初始网络命名空间的连接，limit 换成 32 位整数的最大值（插在 net/ipv4/tcp_ipv4.c:2098 之后）"。
5. 从卡片 3 往右一个判断：`sk_rcvqueues_full`（include/net/sock.h:1148），字"待办字节数加接收队列字节数，大于 limit 吗"。判断的上出口（"没超"，绿色）：箭头指向右侧的"待办队列"；下出口（"超了"，红色）：卡片"丢掉，计一次 TcpExtTCPBacklogDrop"（net/ipv4/tcp_ipv4.c:2108）。

下泳道，从左到右：

1. 卡片：程序读数据。小字：`tcp_recvmsg`（net/ipv4/tcp.c:2965）。字：在这个调用里占着记录，拷数据。
2. 箭头"`lock_sock_nested`：owned 置 1（net/core/sock.c:3786）"，从这张卡片指向右侧连接记录上的 owned，同时一根虚线箭头上去，指到上泳道的判断，字"软中断看到的就是它"。
3. 卡片：拷数据，可能睡着或者被缺页卡住。字：这期间上泳道的包一直在往待办里排。
4. 箭头"`release_sock`（net/core/sock.c:3791）"，指向卡片：补做待办，小字 `__release_sock`（net/core/sock.c:3196）。卡片里三行：摘下整条链表，放掉自旋锁；逐个调 `sk_backlog_rcv`（include/net/sock.h:1180）；最后把 `len` 清零（net/core/sock.c:3230）。
5. 箭头从卡片 4 指向卡片：`tcp_v4_do_rcv`（net/ipv4/tcp_ipv4.c:1859），字"和软中断当场处理调的是同一个函数"；再往右一个判断，字"接收队列已占字节数超过 sk_rcvbuf 吗"（net/ipv4/tcp_input.c:5381）。判断的上出口（"没超"，绿色）：卡片"进接收队列，程序读走"；下出口（"超了"，红色）：卡片"收缩队列，不够就丢"，小字 `tcp_prune_queue`（net/ipv4/tcp_input.c:6012），旁边写计数 TcpExtTCPOFODrop（net/ipv4/tcp_input.c:5413）、TcpExtRcvPruned（net/ipv4/tcp_input.c:6052）。这一关用红色细边框，旁边小字"补丁没有动这一关"。

右侧一列，连接记录（`struct sock`）上的几样东西，画成一个竖卡片：
- `sk_lock`（include/net/sock.h:468）：里面两个小格 `slock`（自旋锁）和 `owned`（占用标记）。
- `sk_backlog`（include/net/sock.h:415 到 421）：四个小格 `head`、`tail`、`len`、`rmem_alloc`，橙色。`len` 旁标"待办的字节数，放锁补做完清零"。
- `sk_rcvbuf`（include/net/sock.h:438）、`sk_sndbuf`（include/net/sock.h:521）：两个小格，紫色，旁边写"limit 用它们算"。

图例：蓝色是程序和当场处理，红色是被改的一步和丢包，橙色是待办队列，绿色是放行，紫色是锁和缓冲区上限。

左下角小字：C7·进程不一定在场：程序占着记录时，包不等它，先排进待办。右下角小字：C8·一台机器上很多程序：limit 防的是一条连接的待办吃光共用的内存。

## 图 B：pics/05-05-backlog-exp.svg

标题：§9 实验：程序占着连接记录，待办队列装到哪里

副标题：上下两栏对着看，同一样东西画在同一个位置；上栏没改的内核 7.0.0-lab00，下栏改过的内核 7.0.0-lab05；数是 main 一组第一遍和第二遍。

版面：画布 1200 宽，高 880 左右。左边一列是栏名；每栏从左到右画三个命名空间 client、router、server，各一个大框，两栏里位置、大小相同。栏的最下面，两栏之间留一条横带画时间线。栏的最下方单独一条小带写 check 和 norto 两组的数。

每栏每个框里：

client 框：client 程序，字"普通 send，每次写 64 KB，一直写"（出处：exp/05-backlog/tcp_client.py 的开头说明）。框下沿小字：client 网卡 tso off、gso off，每个包一个满包 1448 字节（日志：run.sh 的 ethtool 设置；ss 里 mss:1448）。
router 框：写"两个方向各加 5 毫秒延迟，去 server 方向限速 400 Mbit/s，没加丢包"（run.sh 的 netem 设置）。
server 框：server 程序（出处：exp/05-backlog/stuck_reader.c）；框里画连接记录卡片，卡片里是 owned 小格（画成 1，红色边）、待办队列条（橙色，横条，条上画一条竖线标"上限 104960 字节"，来自 base-02-main-r1.log 的 RESULT 行 hold_limit=104960；条的长度按字节数比例，改过的内核那一条画得很长，超出竖线很远）、接收缓冲区小格"8192 字节"（base-02-main-r1.log 里卡住期间 server 的 ss 输出，skmem 里 rb 那一项）。
连线：client 到 router，router 到 server，各一根粗线，写 10.0.1.2、10.0.2.2、端口 9000（和 §5 一致）。

时间线（两栏共用，画在两栏之间）：0 到 3 秒"server 正常读，接收缓冲区自己长到约 9.4 MB"；第 3 秒"SO_RCVBUF 改成 4096，内核翻倍成 8192"；第 3 到 11 秒"recv 卡在缺页上，占着记录 8 秒"；第 11 秒"放手，SO_RCVBUF 改回 4 MB，再读 10 秒"。时刻来自 base-02-main-r1.log 里 server 程序输出的 t= 字样（t=3000.1ms、t=11003.6ms）。

上栏（没改的内核）要标的数：

1. 待办队列条的终点：100048 字节（第一遍）/ 107288 字节（第二遍），在竖线附近（base-summary.txt 的 main_r1_probe_hold_maxlen、main_r2_probe_hold_maxlen）。
2. 竖线旁红色标签：第一次丢包是卡住后的第 67 次 / 第 72 次调用，当时待办加接收队列 105288 / 113976 字节（base-02-main-r1.log、base-02-main-r2.log 的 FIRSTDROP 行：hold_call_no、len+rmem）。
3. client 到 server 的线上：一条粗线，线上画被丢的小红叉，标"卡住期间 tcp_add_backlog 被调用 1911 / 1915 次，丢 1845 / 1844 个"（base-summary.txt 的 main_r1_probe_hold_calls、main_r2_probe_hold_calls；main_r1_BacklogDrop、main_r2_BacklogDrop）。
4. client 框下沿小字：client 一侧 ss 里没确认的包 1910 / 1915 个（base-02-main-r1.log、base-02-main-r2.log 里 client 第一次 ss 输出的"没确认的包数"那一项）。
5. server 框右下角小字：放手后补做待办用 74 / 108 微秒（base-summary.txt 的 main_r1_release_duration_us、main_r2_release_duration_us；只是量级）。
6. 重发一行小字：TcpRetransSegs 1892 / 2014；快速重传 999、慢启动重发 888（第一遍）（base-summary.txt 的 main_r1_client_RetransSegs、main_r2_client_RetransSegs；base-02-main-r1.log 的 TcpExtTCPFastRetrans、TcpExtTCPSlowStartRetrans）。
7. 接收队列一关小字：TcpExtTCPOFODrop 2 / 3，TcpExtRcvPruned 3 / 4（base-summary.txt 的 main_r1_server_TcpExtTCPOFODrop 等四项）。

下栏（改过的内核）要标的数：

1. 待办队列条的终点：2851832 字节（第一遍）/ 2856176 字节（第二遍），远远超出竖线（mod-summary.txt 的 main_r1_probe_hold_maxlen、main_r2_probe_hold_maxlen）；在条的右端写"约 27 倍上限"（2851832 除以 104960，算出来的）。
2. 竖线旁没有丢包标记；线上标"卡住期间 tcp_add_backlog 被调用 1889 / 1891 次，丢 0 个"（mod-summary.txt 的 main_r1_probe_hold_calls、main_r2_probe_hold_calls；main_r1_BacklogDrop、main_r2_BacklogDrop）。
3. client 框下沿小字：没确认的包 1888 / 1892 个（mod-02-main-r1.log、mod-02-main-r2.log 里 client 第一次 ss 输出的同一项）。
4. server 框右下角小字：放手后补做待办用 361 / 463 微秒（mod-summary.txt 的 main_r1_release_duration_us、main_r2_release_duration_us；只是量级）。
5. 放手后，在 server 的连接记录里画一道红色虚线箭头，从待办队列条指到接收缓冲区小格，标"补做时进接收队列，只有 8192 字节，后面的包被丢"；旁边小字：TcpExtTCPOFODrop 125 / 125，TcpExtRcvPruned 126 / 126（mod-summary.txt 的 main_r1_server_TcpExtTCPOFODrop、main_r2_server_TcpExtTCPOFODrop、main_r1_server_TcpExtRcvPruned、main_r2_server_TcpExtRcvPruned）。
6. 重发一行小字：TcpRetransSegs 1939 / 1939；快速重传 0、慢启动重发 1934（第一遍）（mod-summary.txt 的 main_r1_client_RetransSegs、main_r2_client_RetransSegs；mod-02-main-r1.log 的 TcpExtTCPFastRetrans、TcpExtTCPSlowStartRetrans）。

两栏之间的对比带，三行小字：待办最大值 100048 对 2851832 字节（第一遍）；待办一关丢包 1845 对 0（第一遍）；重发数 1892 对 1939（第一遍），重发数没有变少。

栏的最下方小带，写另外两组（只是参数不同，不另画图）：
- check（不改接收缓冲区）：待办最大 2851344 / 2861360（没改的内核），2880880 / 2846168（改过的内核）；丢包都是 0；上限约 19 MB（base-summary.txt 的 check_r1_probe_hold_maxlen、check_r2_probe_hold_maxlen、check_r1_probe_hold_limit、check_r2_probe_hold_limit；mod-summary.txt 里同名的几项）。
- norto（client 去 server 的路由上设 rto_min 20s）：待办最大 118320 / 102944（没改的内核），2882024 / 2885632（改过的内核）；丢包 1841 / 1824 对 0 / 0（base-summary.txt、mod-summary.txt 的 norto_r1_probe_hold_maxlen、norto_r2_probe_hold_maxlen；norto_r1_BacklogDrop、norto_r2_BacklogDrop）。

右下角小字：这是守规矩的发送方：client 是一条普通的 TCP 连接，没有造包；不看窗口一直发的对方没有测，所以 2.85 MB 不是改过的内核上待办能涨到的最大值。再加一行：C8·一台机器上很多程序。

配色同图 A：待办队列橙色，被丢的包和被改的内核里接收队列那一关的丢包用红色，数据线用蓝色，放行用绿色。

不画图 C 的原因：check、main、norto 三组的搭法和数据走的路相同，只有参数不同（接收缓冲区改不改、client 的 rto_min），所以都放进图 B。
