# §10 两张图的规格

三个步骤用的是同一套搭法（三个命名空间、同样的两个程序），只有 syncookie 开关、发连接的节奏、等待时间三个参数不同，所以不另画图 C，三个步骤都画在图 B 里。

## 图 A：pics/05-06-acceptq-path.svg

标题：§10 握手时，连接在两个队列之间走的路

副标题：上半是 SYN 和最后一个 ACK 在软中断里走的路，红色是这次改的三处判断；下半是程序 accept 把连接从链头取走的路。

版面：画布 1200 宽，高 700 左右。上半从左到右一条主路，下半一条反向的路。

上半，谁在动：左上角一个标签"软中断：收包，程序不在场"，覆盖整个上半。

上半从左到右五张卡片，每张两行字（第一行白话，第二行小字是函数名）：

1. 卡片：包进来，找到监听 socket。小字：`tcp_v4_rcv`。
2. 卡片：收到 SYN，先判握到一半的队列。小字：`tcp_conn_request`。卡片里画两个判断，从上到下：
   判断一（灰蓝色）：握到一半的记录数 `qlen` 大于上限 `sk_max_ack_backlog`？满了：开着 syncookie 就改发 cookie，关着就丢 SYN（计 TCPReqQFullDrop）。
   判断二（红色，加粗边框，旁边挂红色标签"改的判断 2：非初始命名空间里永远当作没满"）：`sk_acceptq_is_full`，即 `sk_ack_backlog` 大于 `sk_max_ack_backlog`？满了：丢 SYN，计 ListenOverflows。
   两个判断都没满：记一条握到一半的记录（`request_sock`），`qlen` 加 1，回 SYN-ACK。
3. 中间画一个结构体卡片（紫色）：监听 socket 的握手队列。里面三格：`qlen`（握到一半的记录数）、`sk_ack_backlog`（握完等 accept 的连接数）、`sk_max_ack_backlog`（上限，listen 给的数，两个队列共用）。卡片 2 的箭头指向 `qlen`。
4. 卡片：最后的 ACK 到了，有记录。小字：`tcp_check_req`，再进 `tcp_v4_syn_recv_sock`。卡片里一个红色判断（加粗边框，红色标签"改的判断 3：同一个判断，在 ACK 到的时候再判一次"）：`sk_acceptq_is_full`？满了：计 ListenOverflows，返回空指针，ACK 被悄悄丢掉，记录标成 `acked`，留在原处（`tcp_abort_on_overflow` 为 0）。旁边画一个小分支（虚线）：没有记录、带 cookie 的 ACK，走 `cookie_v4_check`，也到这个判断。
5. 卡片：没满，连接挂进链尾。小字：`inet_csk_reqsk_queue_add`。字：`sk_ack_backlog` 加 1，没有任何上限判断。这张卡片的箭头指向结构体卡片里的 `sk_ack_backlog`。

箭头：1 到 2，2 到 3（指 `qlen`），3 到 4（"一个来回以后"），4 到 5，5 到 3（指 `sk_ack_backlog`）。判断二和判断 3 各引一根红色箭头指向右侧的红色小卡片"丢掉，client 稍后重发 SYN"。

下半：一条链，从右向左画。链上画四五个同样的小方块，每块是一个 `request_sock`，每块上有一根细线指向一个"连接记录"小图标（对应 `request_sock` 的 `sk` 字段）。链头标 `rskq_accept_head`，链尾标 `rskq_accept_tail`。上半卡片 5 的箭头向下接到链尾。

链头右边画一个卡片：程序 accept（谁在动：程序，不是软中断）。小字：`inet_csk_accept`。字：链是空的，非阻塞返回 -EAGAIN，阻塞就睡；不空就从链头摘一个，`sk_ack_backlog` 减 1。箭头从链头指向这张卡片，箭头上写"先进先出"。

左下角小字：C8·一台机器上很多程序：上限判断（`sk_acceptq_is_full`）三处。
右下角小字：C7·进程不一定在场：握手在软中断里完成，链上的连接等程序来取。

配色沿用固定的五色：软中断和程序用蓝色；被改的三处判断用红色；握到一半的记录和 `request_sock` 用橙色；结构体和队列字段用紫色；挂进链的成功路径用绿色。

## 图 B：pics/05-06-acceptq-exp.svg

标题：§10 实验：不 accept 的 server 能收下多少连接

副标题：上面是搭法，下面三条是三个步骤；每条里上行是没改的内核 7.0.0-lab00，下行是改过的内核 7.0.0-lab06，同一样东西在同一个位置。

版面：画布 1200 宽，高 900 左右。上面 200 高画搭法；下面三条各约 200 高，顺序从上到下：paced、burst-cookie、burst-nocookie。

搭法（上部）：左到右三个大框 client、router、server。
- client 框：程序 `acq_conn`：非阻塞 connect，共 20000 条，建成的不关。地址 10.0.1.2。
- router 框：写"两个出口各加 5 毫秒延迟，来回约 10 毫秒；没加丢包，没限速"（日志：每个日志里 `tc -s qdisc` 的 `limit 1000 delay 5ms`；来回约 10 毫秒的依据：各汇总里 `first_ok_s` 为 0.010 到 0.015）。
- server 框：程序 `acq_listen`：`listen(fd, 8)`，之后不 accept；收到信号才一次取空。地址 10.0.2.2，端口 9000。
- 连线：client 到 router，router 到 server，各一根粗线；线上画一个箭头方向"SYN"，反向"SYN-ACK"，再正向"ACK"。

下面三条，每条左边写步骤名和三个参数：
- paced：syncookie 关，每 25 毫秒发 8 个 connect，最多等 100 秒。
- burst-cookie：syncookie 开，每轮 500 个不等，最多等 30 秒。
- burst-nocookie：syncookie 关，每轮 500 个不等，最多等 30 秒。

每条里右边画 server 的等 accept 队列：一个横条，条上写队列长度，上行没改的、下行改过的；两行的横条左端对齐，长度不按比例（20000 画满，9 画成很短的一截）。再画 client 一侧"连上的条数"，写在横条右边。数都取"第一遍 / 第二遍"。

paced 一条（数来自 base-summary.txt、base-summary.run2.txt、mod-summary.txt、mod-summary.run2.txt 里的 `paced_` 各项）：
- 上行（没改的）：队列 9 / 9（`paced_accept_queue_len`，Send-Q 8，`paced_accept_queue_max`）；client 连上 16 / 16（`paced_client_connected`）；ListenOverflows 210889 / 210881（`paced_server_TcpExtListenOverflows`）；client 重发 SYN 190872 / 190864（`paced_client_TcpExtTCPSynRetrans`）；发完用时：100 秒到时间停，还有 19984 条没有结果（`paced_elapsed_s` 100.023，`paced_client_pending` 19984，第一遍）。画一个红色小标注："19984 条 client 还在重发 SYN"。
- 下行（改过的）：队列 20000 / 20000；client 连上 20000 / 20000；ListenOverflows 0 / 0；client 重发 SYN 0 / 0；发完用时 62.490 / 62.497 秒（`paced_elapsed_s`）。
- 横条下面各一行小字（slab 里 TCP 对象增加数，client、server 合计）：没改的 19848 / 19836，改过的 39840 / 39852（`paced_slab_TCP_delta`）。

burst-cookie 一条（`burst-cookie_` 各项）：
- 上行：队列 9 / 9（`burst-cookie_accept_queue_len`）；client 连上 993 / 1952（`burst-cookie_client_connected`）；ListenOverflows 123690 / 110763；SyncookiesSent / Recv 984 / 984，1943 / 1026（`burst-cookie_server_TcpExtSyncookiesSent`、`burst-cookie_server_TcpExtSyncookiesRecv`）；发完用时 30.081 / 30.098 秒，到时间停（`burst-cookie_elapsed_s`）。
- 下行：队列 19120 / 18693；client 连上 20000 / 20000；ListenOverflows 0 / 0；SyncookiesSent / Recv 18587 / 17702，18817 / 17510；发完用时 2.714 / 1.909 秒。
- 下行右边画一个虚线小标注："client 以为连上了、server 没有记录的少 880 / 1307 条；推断是最后的 ACK 在延迟队列里被丢，没有抓包证实"（出处：`burst-cookie_client_connected` 减 `burst-cookie_accept_queue_len`：20000 减 19120、20000 减 18693；`mod-burst-cookie.log` 和 `run2/mod-burst-cookie.log` 里 router 通往 server 的 `tc -s qdisc` 的 `dropped 2585`、`dropped 2628`）。

burst-nocookie 一条（`burst-nocookie_` 各项）：
- 上行：队列 9 / 9；client 连上 13 / 9；TCPReqQFullDrop 1670 / 601（`burst-nocookie_server_TcpExtTCPReqQFullDrop`）；ListenOverflows 118703 / 104653。
- 下行：队列 942 / 833；client 连上 942 / 833（`burst-nocookie_client_connected`）；TCPReqQFullDrop 114084 / 109934；ListenOverflows 0 / 0。
- 下行旁边一个小标注："握到一半的队列还在限制：只去掉了等 accept 的上限"。

右下角小字：burst 两条的数两遍相差一成到几倍，只看量级；paced 的 9、16、20000 两遍相同。

配色同图 A：没改的内核那一行的队列横条用蓝色，被丢的 SYN 计数用红色；改过的内核那一行的队列横条用绿色；"client 以为连上、server 没有"的标注用橙色。
