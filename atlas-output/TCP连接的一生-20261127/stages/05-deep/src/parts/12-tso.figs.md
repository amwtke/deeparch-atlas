# §16 两张图的规格

## 图 A：pics/05-12-tso-path.svg

标题：§16 一个大容器从攒出来到被拆开，走哪条路

副标题：上半从左到右是 TCP 一侧的三步（攒、发、切）和交给网卡口；下半是最后一步的两个分叉，红色的是这次改的那个数。

版面：画布 1200 宽，高 720 左右。上半一条主路，六张卡片从左到右；下半是两个分叉，各占一格，靠左和靠右。

上半，从左到右六张卡片，每张两行字（第一行白话，第二行小字是函数名和位置）：

1. 谁在动：程序。卡片：程序写数据。小字：`write(fd, buf, n)`，系统调用。蓝色。
2. 卡片：攒大容器。小字：`tcp_sendmsg`、`tcp_xmit_size_goal`（net/ipv4/tcp.c:971）。字：每个容器最多装 `sk_gso_max_size` 字节（`include/net/sock.h:518`）；实验里线上最大的一个是 65160 字节，等于 45 乘 1448（base-default.log，抓包最后一行，`length 65160`）。蓝色。卡片下沿挂一条紫色字段条：`sk_gso_max_size`、`sk_gso_max_segs`（`include/net/sock.h:517`）。
3. 卡片：发的时候，问一次"一个容器最多装几个包"。小字：`tcp_write_xmit`（net/ipv4/tcp_output.c:2966）里调 `tcp_tso_segs`（net/ipv4/tcp_output.c:2255）。卡片里竖着画四步：发送速率 `sk_pacing_rate` 右移 `sk_pacing_shift`（初值 10，`net/core/sock.c:3753`）；加上最小往返时间项（小于 512 微秒时整个 `sk_gso_max_size` 都加上，由 `tcp_tso_autosize` 算）；不超过 `sk_gso_max_size`、`sk_gso_max_segs`；除以 MSS。这一张用红色粗框，旁边挂红色标签：改的数，非初始网络命名空间里一律返回 1（补丁，net/ipv4/tcp_output.c:2255 起）。卡片里并排标两个数：没改的内核，调用 8243 次，平均 45（base-default.log，`@tso_segs_stats: { .count = 8243, .average = 45, .total = 370935 }`）；改过的内核，调用 136815 次，平均 1（mod-default.log，`@tso_segs_stats: { .count = 136815, .average = 1, .total = 136815 }`）。
4. 卡片：容器比这一趟能带的长，就切下前面一段先发，剩下的留在写队列等下一圈。小字：`tso_fragment`（net/ipv4/tcp_output.c:2379），里面调 `skb_split`。卡片里标两个数：没改的内核 `skb_split` 93 次，改过的 366025 次（base-default.log 的 `@skb_split: 93`，mod-default.log 的 `@skb_split: 366025`）。再加一行灰字：`tso_fragment` 被内联，数不到，用 `skb_split` 代替。
5. 卡片：交给 IP 层，往网卡口走。小字：`__tcp_transmit_skb`（net/ipv4/tcp_output.c:1512）。标两个数：交下去的容器，没改的内核 8714 个，改过的 371204 个（base-default.log 的 `@client_xmit: 8714`，mod-default.log 的 `@client_xmit: 371204`；512 MiB 那一遍）。
6. 卡片：网卡口接不接受大容器。小字：`validate_xmit_skb`（net/core/dev.c:4019）。绿色。

箭头：1 到 2 到 3 到 4 到 5 到 6，主路用灰蓝色。3 到 4 的箭头上写"容器比这一趟能带的长才切"。

下半，从卡片 6 引出两个分叉：

分叉一（左下，标"接受：原样交给驱动"）：卡片"网卡口接受大容器"，小字 `veth_xmit`（drivers/net/veth.c:347）。字：真网卡上由网卡硬件拆成 1448 字节一个再上线，这台机器上没有真网卡，这一步没有测到；veth 直接把大容器送进对端的收包队列，client eth0 上抓到的是 65160 字节（没改的内核，default 设置）。再标：这条路上没有任何东西拆它。

分叉二（右下，标"不接受：内核在这里拆"）：卡片"内核用软件拆"，小字 `tcp_gso_segment`（net/ipv4/tcp_offload.c:133），由 `skb_gso_segment` 调到。字：一次切完整个容器；`ethtool -K` 把 tso、gso 关掉就走这条；没改的内核 off 设置里调用 8759 次（base-off.log 的 `@tcp_gso_segment: 8759`）。线上变成 1448 字节一个（base-off.log，抓包行 `length 1448`）。

两个分叉之间，正中画一块灰字说明：改过的内核两种设置都在 `tso_fragment` 里切完，到这一步时已经是 1448 字节的包，`tcp_gso_segment` 没有被调用（mod-default.log、mod-off.log 的 bpftrace 输出里没有这一项）。

左下角小字：不是八条硬条件里的哪一条，是机器变了（第四篇 §16.2）。

右下角小字：C5·路上容量没人报：包做不大，只好把大块留到最后一步才拆。这是推断，实验没有测。

配色沿用项目里固定的五色：程序、大容器用蓝色；被改的数、被改内核里的 `skb_split` 次数用红色；网卡口和最后一步用绿色；字段条用紫色；功能位、开关用橙色。

## 图 B：pics/05-12-tso-exp.svg

标题：§16 实验：同一份数据，在哪里被拆、被拆几次

副标题：四条路对着看，上面两条是没改的内核 7.0.0-lab00，下面两条是改过的 7.0.0-lab12；每个内核各有 default 和 off 两种网卡设置，同一样东西画在同一个位置。

版面：画布 1200 宽，高 900 左右。最上面一条窄带画共用的拓扑，下面四条路（泳道）上下排开，左边一列是泳道名。

最上面的窄带：三个命名空间 client、router、server 各一个框，client 到 router、router 到 server 各一根粗线，写 10.0.1.2、10.0.2.2、端口 9000；两对 veth，没有延迟、没有丢包、没有限速（run.sh 里没有加延迟的一步）。client 框里写：发送程序固定在 CPU0；server 框里写：接收程序固定在 CPU1。client eth0 上画一个放大镜图标，标"tcpdump 抓包点，在 veth 之前"。窄带下面一行灰字：这是 veth，没有真网卡，下面的"线上"都是这个抓包点看到的。

四条泳道，每条从左到右画同样的五个位置：client 的 `tcp_write_xmit`、拆的位置、client eth0（抓包点）、server 的 `tcp_v4_rcv`、结果。每条泳道的左端写泳道名：

泳道 1：没改的内核，default（四个口 tso、gso 开，gro 关）。
- 拆的位置：写"没有拆：veth 接受大容器，原样送到对端"。
- 位置一下方标：`tcp_tso_segs` 平均 45；交给 `__tcp_transmit_skb` 的容器 8714 / 8721 个（base-summary.txt、base-summary.run2.txt 的 `default.trace.client_xmit`）；`skb_split` 93 / 102 次（`default.trace.skb_split`）。
- client eth0：包长平均 61671、最大 65160（`default.dump.avg_len`、`default.dump.max_len`）；发出 8714 / 8721 个包（`default.trace.client_eth0_tx_packets`）。
- server：`tcp_rcv_established` 数据一侧 7322 / 8092 次（`default.trace.server_data_rcv`）；全机 `tcp_v4_rcv` 13543 / 15648 次（`default.trace.tcp_v4_rcv`）。
- 结果：吞吐 113 Gbit/s（88 到 137），全机 CPU 152 毫秒每 GiB（121 到 184）（base-summary.txt 和 base-summary.run2.txt 里 `default.r1`、`r2`、`r3` 的 `mbit_per_s`、`cpu_ms_per_GiB`，6 个值的中位数和范围）。

泳道 2：没改的内核，off（四个口 tso、gso、gro 全关）。
- 拆的位置：写"`validate_xmit_skb` 里 `tcp_gso_segment` 一次切整个容器"，`tcp_gso_segment` 8759 / 8848 次（`off.trace.tcp_gso_segment`）。
- 位置一下方标：容器 8858 / 9014 个（`off.trace.client_xmit`）；`skb_split` 612 / 599 次（`off.trace.skb_split`）。
- client eth0：包长平均 1448、最大 1448（`off.dump.avg_len`、`off.dump.max_len`）；发出 371251 / 371313 个包（`off.trace.client_eth0_tx_packets`）。
- server：`tcp_rcv_established` 273816 / 253204 次（`off.trace.server_data_rcv`）；`tcp_v4_rcv` 386990 / 388566 次（`off.trace.tcp_v4_rcv`）。
- 结果：吞吐 22.2 Gbit/s（16.9 到 22.8），全机 CPU 560 毫秒每 GiB（541 到 719）。

泳道 3：改过的内核，default。
- 位置一：`tcp_tso_segs` 全是 1（mod-summary.txt 的 `default.trace.tso_segs_stats_avg=1`）；红色标出。
- 拆的位置：写"`tcp_write_xmit` 里 `tso_fragment` 一个包一个包地切"，`skb_split` 366025 / 365455 次（mod-summary.txt、mod-summary.run2.txt 的 `default.trace.skb_split`）；`tcp_gso_segment` 没被调用。
- 位置一下方标：交给 `__tcp_transmit_skb` 的容器 371204 / 371204 个（`default.trace.client_xmit`）；每趟 `tcp_write_xmit` 平均发 2.7 / 3.2 个容器（default；371201 除以趟数），off 那一组是 1.4 / 3.4，趟数 10.8 万到 25.9 万（`default.trace.write_xmit` 为 136815 和 114810，`off.trace.write_xmit` 为 259184 和 107735，只写量级）。
- client eth0：包长平均 1446、最大 1448（`default.dump.avg_len`、`default.dump.max_len`）；发出 371204 / 371204 个包。
- server：`tcp_rcv_established` 364517 / 350511 次；`tcp_v4_rcv` 525307 / 502732 次。
- 结果：吞吐 6.8 Gbit/s（6.6 到 7.2），全机 CPU 2291 毫秒每 GiB（2131 到 2344）。

泳道 4：改过的内核，off。
- 位置一：同泳道 3，`tcp_tso_segs` 全是 1。
- 拆的位置：同泳道 3：到 client eth0 时已经是 1448 字节的包，开关关不关没有区别；`skb_split` 368674 / 365554 次（`off.trace.skb_split`）；`tcp_gso_segment` 没被调用。
- 位置一下方：容器 371204 / 371204 个；平均每趟 1.4 / 3.4 个容器（371201 除以 `off.trace.write_xmit` 的 259184 和 107735）。
- client eth0：包长平均 1446、最大 1448；发出 371204 / 371204 个包。
- server：`tcp_rcv_established` 364314 / 361095 次；`tcp_v4_rcv` 518530 / 522941 次。
- 结果：吞吐 6.9 Gbit/s（6.1 到 7.3），全机 CPU 2297 毫秒每 GiB（2129 到 2540）。

泳道之间的箭头：泳道 1 到泳道 3 画一根红色竖箭头，标"容器数 8714 变成 371204"；泳道 2 到泳道 4 画一根红色竖箭头，标"拆的位置从 `validate_xmit_skb` 里的一次，变成 `tso_fragment` 里的每个包一次"。

右侧画一条对比带，三行小字：吞吐 113、22.2、6.8、6.9 Gbit/s；全机 CPU 152、560、2291、2297 毫秒每 GiB；交给 `__tcp_transmit_skb` 的容器数 8714、8858、371204、371204。

右下角小字（三条，灰色）：
1. 吞吐和 CPU 只看量级和范围：两台实验机有时同时在跑；没改的 default 第一遍三次是 88 到 92 Gbit/s，第二遍是 134 到 137 Gbit/s（base-summary.txt、base-summary.run2.txt，`default.r1` 到 `r3` 的 `mbit_per_s`）。
2. 次数类的量是 512 MiB 那一遍，写成第一遍 / 第二遍；吞吐和 CPU 是 16 GiB 的 6 个值。
3. 四个口的 `generic-receive-offload` 全程是 off（各 default、off 日志开头的 `ethtool -k` 输出），接收时的合并没有测。

配色同图 A：改过的内核里的 `skb_split` 次数和"返回 1"用红色；没改的内核里的 `tcp_gso_segment` 用橙色；大容器的数据线用蓝色（越粗越大）；抓包点用绿色。

没有图 C：default 和 off 两种设置的拓扑、程序和数据走的路相同，只有网卡口的开关不同，已经画在图 B 的四条泳道里。
