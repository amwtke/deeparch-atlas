# §5 两张图的规格

## 图 A：pics/05-01-objects-path.svg

标题：§5 close 以后，连接记录走哪条路

副标题：上半是 close 从程序一路走到连接记录，下半是连接记录在 close 之后能去的两个地方；红色的是这次改的那个判断。

版面：左到右一条主路，上半。下半是两个去处，各占一格。画布 1200 宽，高 640 左右。

上半，从左到右五张卡片，每张两行字（第一行白话，第二行小字是函数名和位置）：

1. 谁在动：程序。卡片：程序 close(fd)。小字：系统调用。旁边标一句"fd 这一格马上可以被别的 open 复用"。
2. 卡片：socket 收尾。小字：`sock_close`，`__sock_release`（net/socket.c:653）。卡片里画出两个对象 file 和 socket，一根箭头从 socket 指向连接记录，箭头上写"socket 的 sk 指针，在这里被清成空（net/socket.c:663）"，画成被划掉。
3. 卡片：协议族决定要不要等。小字：`inet_release`（net/ipv4/af_inet.c:419）。字：默认不等，`timeout` 为 0；设了 SO_LINGER 才取程序设的时间（af_inet.c:439-442）。
4. 卡片：TCP 决定怎么收尾。小字：`tcp_close`、`__tcp_close`（net/ipv4/tcp.c:3347、3175）。卡片里竖着列四个判断，从上到下：读队列里有没读走的数据，发 RST；SO_LINGER 且时间为 0，当场断开（这一条用红色，加粗边框，旁边挂一块红色标签"改的判断，tcp.c:3225：非初始命名空间里每次 close 都算这一条"）；否则发 FIN（tcp.c:3229）；监听和已是 CLOSE 的直接跳到下一张卡片。
5. 卡片：摘开连接记录，变成孤儿。小字：`sock_orphan`（include/net/sock.h:2123）。字：标上 SOCK_DEAD，sk_socket 清空，sk_wq 清空；引用计数 1 变 2（tcp.c:3266）。

箭头：1 到 2 到 3 到 4 到 5，主路用灰蓝色。4 到 5 的箭头上写"FIN 那条路"。

下半，两个去处，从卡片 4 和卡片 5 引出：

去处一（红色，从被改的判断引出，向左下）：卡片"当场断开"。小字 `tcp_disconnect`（tcp.c:3400）。字：发 RST（3417），清掉发送队列和重发队列（3436）。箭头指向卡片"当场销毁"，小字 `inet_csk_destroy_sock`（net/ipv4/inet_connection_sock.c:1259），字：状态已经是 CLOSE，当场销毁，没有孤儿（tcp.c:3327）。箭头上写"没发出去的数据在这里没了"。

去处二（蓝色，从卡片 5 引出，向右下）：一块大卡片"孤儿：没有进程管的连接记录，留在内核里"，里面画三样：发送队列和重发队列（还握着没发的数据）、重发定时器、状态（FIN_WAIT1 往 CLOSE 走）。卡片外面画两个"谁来推它"的小图标：收包（软中断）、定时器，各一根箭头指向这块大卡片。再画一根箭头从这块大卡片指向最后一张卡片"销毁"，同样是 `inet_csk_destroy_sock`，箭头上写"收包或者定时器把状态推到 CLOSE，`tcp_done` 看到 SOCK_DEAD，直接销毁（tcp.c:5080）"。最后一张卡片旁边写"引用计数 1 变 0，释放"（tcp.c:3354 放掉 1，inet_connection_sock.c:1278 放掉最后 1）。

两个去处共用同一张"销毁"卡片，画在下半的正中，两个去处的箭头都指向它。

右下角小字：孤儿有两道限制：tcp_fin_timeout（tcp.c:3303），sysctl_tcp_max_orphans（tcp.c:5339）。对应 C8·一台机器上很多程序。

左下角小字：C7·进程不一定在场：图上卡片 5 往后，没有进程。

配色沿用项目里固定的五色：程序、socket 用蓝色；被改的判断和当场断开用红色；孤儿卡片用橙色；销毁卡片用绿色；队列和定时器用紫色。

## 图 B：pics/05-01-objects-exp.svg

标题：§5 实验：close 之后连接记录还剩什么

副标题：上下两栏对着看，同一样东西画在同一个位置；上栏没改的内核 7.0.0-lab00，下栏改过的内核 7.0.0-lab01。

版面：画布 1200 宽，高 760 左右。左边一列是栏名；每栏里从左到右画三个命名空间：client、router、server，各一个大框。两栏里这三个框的位置、大小相同。

每栏每个框里：

client 框：程序 bulk_client（写 2097152 字节，马上 close，进程再活 3 秒）；框下沿一块小卡片"连接记录"，两栏位置相同。
router 框：写"两个出口各加 10 毫秒延迟，来回约 20 毫秒；没加丢包，没限速"（日志：run.sh 的 netem 设置）。两栏都写，上下相同。
server 框：程序 slow_server（每次读 16 KB，睡 5 毫秒）。

连线：client 到 router，router 到 server，各一根粗线，写 10.0.1.2、10.0.2.2、端口 9000。

上栏（没改的内核）要标的东西：

1. client 框内程序下方的小字：write 用时 0.15 毫秒；close 时没发出去 2082672 字节，已经发出去 14480 字节（日志：base-summary.txt 的 a_client_write_ms、a_client_notsent_at_close；14480 是 2097152 减 2082672）。
2. client 的"连接记录"卡片：画成橙色，标"孤儿，没有进程"；字：close 后 0.2 秒还在：FIN-WAIT-1，发送队列里还有 1024185 字节，sockstat orphan 1（日志：base-close.log）。
3. client 到 server 的线上：一条很粗的实线，标"数据继续发，直到发完"，线尾写"线上 FIN 2 行，RST 0 行"。
4. server 框：写"读到 2097152 字节，正常结束，用 0.771 秒"（base-summary.txt 的 a_server_total、a_server_end、a_server_secs）。
5. client 框外右下角小字：server 读完 1 秒后，client 一侧是 1 条 TIME-WAIT，orphan 0。

下栏（改过的内核）要标的东西：

1. client 框内程序下方的小字：write 用时 0.63 毫秒；close 时没发出去 2082672 字节，已经发出去 14480 字节（mod-summary.txt 的 a_client_write_ms、a_client_notsent_at_close）。
2. client 的"连接记录"卡片：画成灰色虚线，打叉，标"当场销毁"；字：close 后 0.2 秒 0 条连接，orphan 0，TcpExtTCPAbortOnData 1（mod-close.log）。
3. client 到 server 的线上：一小段实线标"14480 字节"，接着一根红色箭头标"RST 第 1 行（带 ACK，seq 3915753271）"；再往回画一个小循环：server 回的 5 个确认（箭头从 server 指向 client，虚线，标"约 20 毫秒后到；抓包没有抓它们，这是从序号推的"），每个确认换回一个 RST（红色小箭头，标"RST 第 2 到 6 行，seq 每次加 2896"）。线尾写"线上 FIN 0 行，RST 6 行，TcpOutRsts 6"（mod-summary.txt 的 a_rst_lines_on_wire、a_TcpOutRsts）。
4. server 框：写"读到 14480 字节，然后读到连接被重置，用 0.006 秒"（mod-summary.txt 的 a_server_total、a_server_end、a_server_secs）。

两栏之间画一条对比带，三行小字：server 读到的字节 2097152 对 14480；client 一侧留下的记录 1 条对 0 条；线上 FIN 对 RST。

右下角小字：三遍里要紧的数一致（base-summary.txt、mod-summary.txt 的 a_、b_、c_ 三组）。

配色同图 A：被改的内核那一栏里的 RST 和被销毁的记录用红色，孤儿用橙色，数据线用蓝色。
