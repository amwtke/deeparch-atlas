# §13 三张图的规格

## 图 A：pics/05-09-sndbuf-path.svg

标题：§13 write 进来的数据，先过哪几道关

副标题：上半是 write 从程序走到发送队列，下半是新开包的容器时先后过的两道关；红色的是这次改的那一问。

版面：画布 1200 宽，高 680 左右。左到右一条主路在上半，下半是两道关的细节。

上半，从左到右四张卡片，每张两行字（第一行白话，第二行小字是函数名和位置）：

1. 谁在动：程序。卡片：程序 write(fd, 256 KiB)。小字：系统调用。字：数据要先拷进内核，对方确认了才释放。
2. 卡片：进到 TCP。小字：`sock_write_iter`（net/socket.c:1175）、`inet_sendmsg`（net/ipv4/af_inet.c:858）、`tcp_sendmsg`（net/ipv4/tcp.c:1460）。字：占住连接记录，一次 write 里可以放心改发送队列。
3. 卡片：循环，每装满一个包的容器就回到这里。小字：`tcp_sendmsg_locked`（net/ipv4/tcp.c:1130）。字：队列最后一个包装满了，或者不能再往里并，就要新开一个包的容器。
4. 卡片（红色，加粗边框，挂红色标签"改的判断，tcp.c:1261：非初始命名空间里不再问"）：问：发送缓冲区还有没有空。小字：`sk_stream_memory_free`（include/net/sock.h:1419）。卡片里竖着列两个条件：队列占的字节 sk_wmem_queued 不小于上限 sk_sndbuf；写进来还没发出的字节不小于 TCP_NOTSENT_LOWAT 的限额（默认 UINT_MAX，即不限，net/ipv4/tcp_ipv4.c:3531）。

箭头：1 到 2 到 3 到 4，主路用灰蓝色。

下半，从卡片 4 引出两个去处：

去处一（向左下，橙色）：没空。卡片"睡下"。小字 `wait_for_space` 到 `sk_stream_wait_memory`（net/ipv4/tcp.c:1411、net/core/stream.c:122）。字：阻塞的 write 睡到有空、出错或者 SO_SNDTIMEO 到时；非阻塞的返回 EAGAIN。旁边一个小图标：确认回来，`tcp_clean_rtx_queue`（net/ipv4/tcp_input.c:3602）释放队列，`sk_stream_write_space`（net/core/stream.c:34）叫醒；用虚线箭头指向"睡下"卡片。

去处二（向右下，绿色）：有空，往下新开包的容器，三张卡片首尾相连：
- 新开容器：`tcp_stream_alloc_skb`（net/ipv4/tcp.c:940）。
- 向全机借额度：`sk_wmem_schedule`（include/net/sock.h:1573）、`__sk_mem_schedule`（net/core/sock.c:3404）。字：连接手上有预借的额度 sk_forward_alloc 就不用问全机。
- 比三条线：`__sk_mem_raise_allocated`（net/core/sock.c:3286）。字：全机已占的页数和 tcp_mem 的低线、压力线、上限比。画一条横条，从左到右三个刻度：低线、压力线（进入压力状态，TcpExtTCPMemoryPressures 加 1）、上限（拒绝）。

右下角再接一张小卡片（紫色）：拒绝之前最后一关，`suppress_allocation` 下面（net/core/sock.c:3366）。字：先调 `sk_stream_moderate_sndbuf`（include/net/sock.h:2592）把没被定死的连接的上限压低；队列占的字节加这次要的不小于上限，就强行放行；小于上限才真的拒绝。拒绝以后的箭头回到"睡下"卡片，箭头上写"借不到，同样睡下"。

卡片 4 的红色标签旁边再画一个醒目的小框：被改以后，非初始命名空间里的连接从卡片 4 直接穿过，不进"睡下"；框里字：第一问跳过，最后一关对它一律放行（net/core/sock.c:3374）。

左下角小字：C4·对方能收多少只有对方知道：对方不读，队列只能涨，所以要有上限。
右下角小字：C8·一台机器上很多程序：所以有全机的三条线。
中下小字：C3·延迟不可预知、C5·路上容量没人报：所以上限由 `tcp_sndbuf_expand`（net/ipv4/tcp_input.c:605）按拥塞窗口算，不写死。

在卡片 4 下方标两个量（出处在日志里）：没改的 A 组停在这一问：w 389440 不小于 tb 373248（base-A.log，client 那一行 `skmem:(...tb373248...w389440...)`）；改过的 A 组一路通过：w 1641655784，远大于 tb 46080（mod-A.log，client 那一行 `skmem:(...tb46080...w1641655784...)`）。

配色沿用项目里固定的五色：程序、数据线用蓝色；被改的那一问用红色；睡下和计数用橙色；放行的路径用绿色；队列和最后一关用紫色。

## 图 B：pics/05-09-sndbuf-exp.svg

标题：§13 实验一：对方一个字节都不读，write 收下多少

副标题：上下两栏对着看，同一样东西画在同一个位置；上栏没改的内核 7.0.0-lab00，下栏改过的内核 7.0.0-lab09。

版面：画布 1200 宽，高 820 左右。左边一列是栏名；每栏里从左到右画三个命名空间：client、router、server，各一个大框。两栏里这三个框的位置、大小相同。底部另有一条"全机 TCP 内存"的横条，两栏共用。

每栏每个框里：

client 框：程序"阻塞写，每次 256 KiB，SO_SNDTIMEO 4 秒"；框下沿两块小卡片，位置两栏相同：发送队列（紫色），写着 w 和 tb 两个数；"全机 TCP 内存"小卡片（橙色）。
router 框：写"只转发，不加延迟，不限速"（run.sh 里的注释"这一项不加延迟，也不限速"）。两栏相同。
server 框：程序"accept 以后一个字节都不读"；框下沿小卡片：接收缓冲区，写 rb 131072。

连线：client 到 router，router 到 server，各一根粗线，写 10.0.1.2、10.0.2.2、端口 9000。

上栏（没改的内核）要标的东西（日志 base-A.log，最后一遍；括号里是日志里的名字）：

1. client 框内程序下方的小字：write 一共收下 509480 字节，停下原因 stall，最后一次 write 等了 4.03 秒（`END reason=stall bytes=509480 ... last_block=4.03`）。
2. client 的发送队列卡片：tb 373248、w 389440（client 那一行 `skmem:(r0,rb131072,t0,tb373248,f3776,w389440,...)`）；旁边一个红色小标"这一问挡住了：w 不小于 tb"。
3. client 到 server 的线上：一条细实线，线尾写"server 收到 127208 字节（server 那一行 `bytes_received:127208`），client 还有 382272 字节没发出去（client 那一行 `notsent:382272`）"；线上标"对方窗口限住 99.4% 的时间（client 那一行 `rwnd_limited:8104ms(99.4%)`）"。
4. 全机 TCP 内存小卡片：417 页（`peak_mem_pages=417`）；旁注"小量读数不可信"（第一遍读到 174，见 base-summary.run1.txt 的 `A_peak_mem_pages`）。
5. nstat：TcpExtTCPMemoryPressures 0（base-A.log）。

下栏（改过的内核）要标的东西（日志 mod-A.log，最后一遍）：

1. client 框内程序下方的小字：write 一共收下 1610612736 字节，停下原因 cap（脚本数到 1536 MiB 自己停，不是内核的上限），write 全程没等过，最长一次 0.00 秒；用时 0.08 秒，另一遍 0.27 秒，只说零点几秒以内（`END reason=cap bytes=1610612736 elapsed=0.08 last_block=0.00 max_send_call=0.00`；另一遍见 mod-summary.run1.txt 的 `A_elapsed_s`）。
2. client 的发送队列卡片：tb 46080、w 1641655784（client 那一行 `skmem:(r0,rb131072,t0,tb46080,f536,w1641655784,...)`）；旁边一个灰色虚线小标"这一问被跳过"，打叉。
3. client 到 server 的线上：一条很粗的实线，标"一直写，不等"；线尾写"停下时 client 一侧 `cwnd:1`、`retrans:1/1`、`lost:13`；server 一侧 `rcv_wnd:6144`，TcpExtTCPRcvQDrop 1"（mod-A.log 的 client、server 两行 ss 和 server 的 nstat）；旁注"client cwnd:1 的原因没有查"。
4. 全机 TCP 内存小卡片：400794 页（`peak_mem_pages=400794`），橙色，加粗边框；旁注"TcpExtTCPMemoryPressures 1"（mod-A.log）。
5. 右下角小字：写完时 free -m 显示 used 1981 MiB、available 1917 MiB（mod-A.log 的 `Mem:` 行）。

两栏共用的底部横条"全机 TCP 内存页数"：线性刻度，0 到 420000 页。画三个刻度线：低线 45567、压力线 60758、上限 91134（base-A.log 里 `cat /proc/sys/net/ipv4/tcp_mem` 的三个数；改过的内核是 45570、60762、91140，见 mod-A.log，画在同一位置，旁注"改过的内核三个数略有不同"）。再画两个标记：没改的 417 页（贴在最左），改过的 400794 页（很靠右，用红色箭头标"上限的约 4.4 倍"）。

横条下面再画一行小字，说明调低后的一轮（参数不同，同一张图里一行带过）：tcp_mem 调成 8192、16384、24576 页以后，没改的内核 A 组仍收下 509480 字节、stall、峰值 349 页（遍1，base-lowmem-summary.run1.txt）和 0 页（遍2，base-lowmem-summary.run2.txt）；改过的内核 A 组仍收下 1610612736 字节、cap、峰值 401210 页，约为 24576 页的 16 倍（mod-lowmem-summary.run2.txt；遍1 的汇总没有保存）。

两栏之间画一条对比带，三行小字：write 收下 509480 对 1610612736 字节；client 队列占的字节 389440 对 1641655784；全机 TCP 内存 417 页对 400794 页。

右下角小字：两遍里要紧的数一致（base-summary.run1.txt、base-summary.run2.txt、mod-summary.run1.txt、mod-summary.run2.txt 的 A_ 一组）。

配色同图 A：改过的内核那一栏里被跳过的那一问用红色，发送队列用紫色，全机 TCP 内存用橙色，数据线用蓝色。

## 图 C：pics/05-09-sndbuf-exp2.svg

标题：§13 实验二：八条连接，上限定得很大，只剩全机上限在管

副标题：搭法和图 B 不同：8 条连接，每条的 tb 先被定死在 268435456，所以那一问对它们本来就不起作用；看全机 TCP 内存停在哪。上下两栏对着看，上栏没改的 7.0.0-lab00，下栏改过的 7.0.0-lab09。

版面：画布 1200 宽，高 820 左右。左边一列是栏名；每栏里左边一个 client 框，里面画 8 个并排的小方块（八条连接），右边一个 server 框，中间 router 框，位置两栏相同。底部一条"全机 TCP 内存页数"横条，两栏共用。

每栏每个框里：

client 框：程序"8 条连接，各用 SO_SNDBUFFORCE 先定上限 134217728 字节，非阻塞轮流写，4 秒一个字节都写不进算停"。每个小方块上写 tb 268435456（日志里 `skmem:(...tb268435456...)`，base-B.log 和 mod-B.log 的 client 各 8 行）。
router 框：只转发，不加延迟，不限速。
server 框：程序"accept 8 条连接，一个字节都不读"。

上栏（没改的内核，base-B.log，最后一遍）：

1. client 框下方小字：8 条连接一共收下 242547520 字节（`END reason=stall bytes=242547520`）；每条连接收下 30159384 到 30420248 字节（`per_conn=`）；停下原因 stall。
2. 全机 TCP 内存：60792 页（`peak_mem_pages=60792`）；sockstat 一行 `alloc` 是多少，见下栏（只画下栏）。
3. 另一遍：243064256 字节、60844 页（base-summary.run1.txt 的 `B_bytes`、`B_peak_mem_pages`）。
4. nstat：TcpExtTCPMemoryPressures 1（base-B.log）。

下栏（改过的内核，mod-B.log，最后一遍）：

1. client 框下方小字：8 条连接一共收下 243819968 字节（`END reason=stall bytes=243819968`）；每条连接收下 30420248 到 30681112 字节（`per_conn=`）；停下原因 stall；client 每条的 w 在 30879744 到 31145984 字节之间（8 行 `skmem:(...w...)`，约 7400 到 7600 页）。
2. 全机 TCP 内存：60968 页（`peak_mem_pages=60968`）；sockstat 一行：`TCP: inuse 3 orphan 0 tw 0 alloc 21 mem 60968`（mod-B.log）。
3. 另一遍：243434816 字节、60819 页（mod-summary.run1.txt 的 `B_bytes`、`B_peak_mem_pages`）。
4. nstat：TcpExtTCPMemoryPressures 1（mod-B.log）。
5. 旁注（灰色小字，标明是推断）：这一组的那一问被跳过了，仍然停下，所以挡住它的是借额度那一步；读源码的推断是全机进入压力状态以后，每条连接占的页数（约 7500 到 7600）超过上限 91140 页平均到 21 个连接的 4340 页；没有用探针确认。

两栏共用的底部横条"全机 TCP 内存页数"：线性刻度，0 到 100000 页。三个刻度线：低线 45567、压力线 60758、上限 91134（base-B.log 里 tcp_mem 的三个数；改过的内核是 45570、60762、91140，见 mod-B.log，旁注略有不同）。四个标记全部落在压力线附近、离上限很远：没改 60792、60844，改过 60968、60819（上面各条的出处）。旁注"预计停在上限附近，实际停在压力线附近，原因没有查清"。

横条下面一行小字，说明调低后的一轮（参数不同）：tcp_mem 调成 8192、16384、24576 页以后，没改的 8 条连接一共收下 66515264 字节（遍2）和 64750656 字节（遍1），峰值 16584 页和 16424 页（base-lowmem-summary.run2.txt、base-lowmem-summary.run1.txt 的 `B_bytes`、`B_peak_mem_pages`）；改过的收下 64457024 字节，峰值 16531 页（mod-lowmem-summary.run2.txt；遍1 的汇总没有保存）；压力线 16384 页。

两栏之间画一条对比带，两行小字：两种内核停的位置一样，都在压力线附近；每条连接自己的 tb 没到，挡住它们的是全机上限这一头。

右下角小字：每个量两遍的数见上；要紧的结论两遍一致。

配色同图 A：全机 TCP 内存条和三个刻度用橙色，数据线用蓝色，发送队列用紫色，被跳过的那一问用红色。
