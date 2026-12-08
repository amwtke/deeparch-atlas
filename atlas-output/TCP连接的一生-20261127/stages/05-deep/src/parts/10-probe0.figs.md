# §14 两张图的规格

## 图 A：pics/05-10-probe0-path.svg

标题：§14 零窗口询问的定时器：怎么装上，怎么续，怎么到点

副标题：上半是发不出去时第一次装上，再到点发询问、自己续自己；下半是收到确认时续装；红色的是这次改的两个地方。

版面：画布 1200 宽，高 700 左右。上半一条从左到右的主路，下半一条从右到左的支路，中间画一块居中的大卡片"共用的那一个定时器"。

中间的大卡片（紫色，画在上下两条路之间，居中）：标题"共用的定时器"，小字 `tcp_retransmit_timer`（include/net/sock.h:490）。卡片里画一个小格子"这次到点做哪一件"，小字 `icsk_pending`（include/net/inet_connection_sock.h:108），格子里写：1 重发、3 零窗口询问、5 超时之前的试探、6 乱序等待（编号出自 include/net/inet_connection_sock.h:146 到 150 的常量；3 是 include/net/inet_connection_sock.h:148）。卡片旁小字：同一时刻只能为一件事服务，装新的顶掉旧的（include/net/inet_connection_sock.h:243）。

上半，从左到右五张卡片，每张两行字（第一行白话，第二行小字是函数名和位置）：

1. 谁在动：程序 write。卡片：把数据写进发送队列。小字：`sk_write_queue`（include/net/sock.h:486）。
2. 卡片：想发，对方窗口放不下，什么也没发出去。小字：`tcp_write_xmit`（net/ipv4/tcp_output.c:2966），在它里面返回 true（net/ipv4/tcp_output.c:3098）。旁边写：没有在途的包，`packets_out` 为 0（include/linux/tcp.h:308）。
3. 卡片（红色，加粗边框，旁边挂红色标签"改的地方一：非初始命名空间里到这里就返回，不装"）：装询问的定时器。小字：`tcp_check_probe_timer`（include/net/tcp.h:1604）。字：基数取当前重发超时和 200 毫秒里较大的，装进中间的大卡片，`icsk_pending` 写成 3。
4. 卡片：到点，处理函数分派。小字：`tcp_write_timer`（net/ipv4/tcp_timer.c:729）、`tcp_write_timer_handler`（net/ipv4/tcp_timer.c:694）。字：程序占着这条连接时，只记一个延后位，等程序放手再做（net/ipv4/tcp_timer.c:742）。
5. 卡片：放弃，还是发询问。小字：`tcp_probe_timer`（net/ipv4/tcp_timer.c:388）。字：询问个数到了 tcp_retries2（默认 15，include/net/tcp.h:119）就关连接，否则往下发。接着一张小卡片：发询问并续装。小字：`tcp_send_probe0`（net/ipv4/tcp_output.c:4602），里面的 `tcp_write_wakeup`（net/ipv4/tcp_output.c:4556）发出询问包。字：个数加一（`icsk_probes_out`，include/net/inet_connection_sock.h:111），退避次数加一（`icsk_backoff`，include/net/inet_connection_sock.h:109），间隔翻倍。

箭头：1 到 2 到 3 到 4 到 5，主路灰蓝色。3 向下画一根箭头指向中间的大卡片，写"装上"。中间大卡片向右上画一根箭头指向 4，写"到点"。5 的小卡片画一根弯箭头回到中间大卡片，写"自己续自己（net/ipv4/tcp_output.c:4633）"。5 到发出的询问包再画一根箭头指向右边的"对方"，写"询问包（内容没有读，也没有抓包看）"。

下半，从右到左三张卡片：

6. 卡片：对方回一个带窗口的确认；没有在途的包，走 no_queue。小字：`tcp_ack`（net/ipv4/tcp_input.c:4246）。旁边写：收到任何确认，询问个数清零（net/ipv4/tcp_input.c:4360）。
7. 卡片（红色，加粗边框，旁边挂红色标签"改的地方二：非初始命名空间里窗口还是 0 就返回，不再装"）：看窗口开了没有。小字：`tcp_ack_probe`（net/ipv4/tcp_input.c:3807）。字：写队列第一个包的结尾落在对方窗口右端之内（右端是 `tcp_wnd_end`，include/net/tcp.h:1518）就算窗口打开了。
8. 两个去处，从卡片 7 引出：
   - 窗口打开（绿色）：清退避、清定时器，接着由 `tcp_data_snd_check` 去发；箭头指向一张绿色卡片"继续发数据"。字：这是没改的内核恢复的路。
   - 窗口还是 0（蓝色）：按新的退避次数再装一次，箭头回到中间的大卡片，写"续装"。这一条被改的地方二截断：画成红色的叉。

两处红色标签的上面各写一行小字：改过的内核里，装询问的两个地方都被拦住，中间的大卡片里 `icsk_pending` 一直是 0。

右下角小字：对应 C4·对方能收多少只有对方知道（窗口通知会丢，发送方只能自己问）、C3·延迟不可预知（间隔按重发超时起步，指数拉长）、C7·进程不一定在场（定时器自己续，不靠程序）。

配色沿用项目里固定的五色：程序和发送队列用蓝色；被改的两个地方用红色；共用的定时器、延后位用橙色；继续发数据用绿色；`icsk_pending` 这一类小格子和队列用紫色。

## 图 B：pics/05-10-probe0-exp.svg

标题：§14 实验：窗口打开的通知被丢掉以后

副标题：上下两栏对着看，同一样东西画在同一个位置；上栏没改的内核 7.0.0-lab00，下栏改过的内核 7.0.0-lab10。

版面：画布 1200 宽，高 820 左右。左边一列是栏名；每栏里从左到右画三个命名空间：client、router、server，各一个大框。两栏里这三个框的位置、大小相同。

每栏每个框里：

client 框：client 程序（写 4194304 字节，每 64 KiB 记一行进度；发送缓冲区 256 KiB）；框下沿一块小卡片"连接记录和定时器"，两栏位置相同。

router 框：写"两个出口各加 10 毫秒延迟，最小往返约 20 毫秒（ss 里量到的最小往返：20.18 毫秒，来自 mod-1-stall.log；20.246 毫秒，来自 base-1-stall.log）；没加随机丢包，没限速"。再画一个小方块"nft 规则：丢 server 发往 client 的包（源 10.0.2.2，源端口 9000），持续 0.8 秒"，两栏位置相同。

server 框：server 程序（接收缓冲区 64 KiB，ss 里看到 131072；accept 以后不读，等 go 文件）。

连线：client 到 router，router 到 server，各一根粗线，写 10.0.1.2、10.0.2.2、端口 9000。

顶部画一条时间线，横跨两栏上方，四个刻度：client 写满停住，已写 524288 字节（两栏的 base-summary.txt、mod-summary.txt 的 stall_sent_bytes）；建 go 文件、server 开始读、丢包开始；0.8 秒后撤掉丢包（drop_secs：base 0.823、mod 0.814，来自 base-summary.txt、mod-summary.txt）；观察 60 秒（另一遍 240 秒，只在下栏）。

上栏（没改的内核）要标的东西：

1. client 的"连接记录和定时器"卡片：画成橙色，标"有定时器 persist"；字：停住时 `ss` 里 timer:(persist,593ms,1)（base-1-stall.log 第 6 行，第 2 遍），退避次数 2（同一行的下一行 backoff:2）；停住时已发 2 个询问（base-1-stall.log 的 TcpExtTCPWinProbe 2）。
2. router 的丢包方块下面小字：丢了 3 个包，156 字节（base-2-drop-and-read.log 第 11 行，第 2 遍）。
3. client 到 server 的线上：画几个小圆点代表询问包，标"询问，总数 3 / 4（两遍）"（base-summary.run1.txt、base-summary.run2.txt 的 win_probes_total）；撤掉丢包以后，从 server 回 client 画一根绿色箭头"带窗口的确认到了"。
4. client 框内：建文件（server 开始读）以后约 0.9 秒 / 约 2.5 秒第一次有新进度（first_progress_secs_after_go：0.922、2.536，来自两份 base-summary.run*.txt；只当量级看；这两个时间都从建文件那一刻算起，丢包是在第 0.8 秒撤掉的）；写完 4194304 字节，从建文件算起约 2.1 秒 / 约 3.7 秒（recover_secs_after_go：2.099、3.697）。
5. server 框：收到 4194304 字节（server_recv_bytes，两遍相同）。

下栏（改过的内核）要标的东西：

1. client 的"连接记录和定时器"卡片：画成灰色虚线，标"没有定时器"；字：停住时 `ss` 里没有 timer 字段（mod-1-stall.log 第 6 行），询问数 0（mod-1-stall.log 的 TcpExtTCPWinProbe 0）。
2. router 的丢包方块下面小字：丢了 2 个包，104 字节，每个 52 字节（mod-2-drop-and-read.log 第 11 行，第 2 遍；"每个 52 字节"是 104 除以 2 算的）。
3. client 到 server 的线上：不画询问包。server 回 client 的两个窗口打开的确认画成红色虚线，被 router 上的丢包方块拦住，打叉，标"被丢掉（从计数推的，没有抓包）"；server 读了两次，65536 和 125042 字节（mod-server.out 第 4、5 行）。
4. client 框内：停在 524288 字节；标"观察 60 / 60 / 240 秒，client 已写都是 524288"（mod-summary.run1.txt、mod-summary.run2.txt、modlong-summary.txt 的 final_sent_bytes 和 observed_secs）；再标"240 秒那遍 48 次快照里没有 timer 字段；发出的包数一直 90，收到的一直 24"（modlong-3-observe.log 里 client 的 ss 行，用 grep 数得）；再标"没写完"。
5. server 框：收到 124696 / 125042 / 124792 字节（三遍的 server_recv_bytes），一直是约 12.5 万；标"Recv-Q 0，已把收到的全读走；发出的包数一直 25"（mod-3-observe.log 第 9 行，modlong-3-observe.log）。

两栏之间画一条对比带，三行小字：询问总数 3 或 4 对 0；建文件以后约 2 到 4 秒写完，对 240 秒仍停在 524288 字节；server 收到 4194304 字节对约 12.5 万字节。

右下角小字：两台实验机有时同时在跑，时间只当量级看；询问数取自发送方内核的计数器（`TcpExtTCPWinProbe`），没有抓包；没有跑不丢包的对照。

配色同图 A：改过的内核那一栏里，被拦住的确认用红色，没有定时器的卡片用灰色虚线，定时器用橙色，数据线用蓝色，恢复用绿色。
