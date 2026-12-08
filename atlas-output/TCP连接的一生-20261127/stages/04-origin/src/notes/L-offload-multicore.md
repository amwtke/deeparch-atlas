# 零件 L：网卡一侧的合并和拆分、多核怎么分包 的来历（调研记录）

范围：TSO / GSO / 校验和交给网卡 / LRO / GRO / BIG TCP；网卡多队列和 RSS、RPS / RFS / XPS；没走的路 TOE 和 netchannels。

说明：下面"版本"一栏写的是提交最早进入的正式版本，由 `describe --contains` 或 linux-bk 的版本标签得出，原始输出存在 `L-89-version-proofs.txt`。版本发布日期取标签日期。

## 1 时间表

| 时间 | 内核版本 | 谁 | 改了什么 | 凭据 |
|---|---|---|---|---|
| 1995-07 | 1.3.7 | 没查到(linux-old 无作者) | `sk_buff` 里第一次有 `ip_summed` 字段，用在网卡驱动一边拷贝一边算校验和的函数里。这时是 CPU 在算，不是网卡硬件在算 | L-45 第 17 行起；L-83；L-89 |
| 1996-02 | 1.3.61 | 没查到 | 出现 `CHECKSUM_NONE / CHECKSUM_HW / CHECKSUM_UNNECESSARY` 三个取值，TCP 收包时"尽量用设备给的校验和" | L-46；L-47；L-89 |
| 2.4.x 前期 | 2.4.0 的头文件已有 `NETIF_F_SG / IP_CSUM / NO_CSUM / HW_CSUM`；3c59x 驱动在 BK 导入 `v2.4.2.2 -> v2.4.2.3` 里把这些标志真正打开 | Andrew Morton 的 3c59x 更新(提交说明写的)；zerocopy 是 David Miller(提交说明写的) | 发送方向可以交给网卡算校验和、可以给网卡分散的内存块 | L-43；L-48；L-49；L-50 |
| 2002-08-28 | 2.5.33(标签日期 2002-08-31) | Alexey Kuznetsov | TSO 三个提交：核心结构、e1000 支持、TCP 支持；e1000 是第一块网卡 | L-01；L-02；L-03；L-89 |
| 2002-09-02 | 2.5.33 | Scott Feldman(Intel) | 公开宣布 TSO 可用，给出测试数字 | L-51 |
| 2002-09-18 | 2.5.37 | David Miller | tg3 的 TSO 修了但仍关着，"性能很差" | L-04 |
| 2005-08 | — | Chelsio、David Miller 等 | Chelsio 提交 TOE 补丁，被拒；Miller 说"一切有价值的都可以用无状态的卸载做到" | L-70；L-72；L-76 |
| 2005 | — | Leonid Grossman(Neterion) | OLS 2005 提出接收方向的 LRO(Neterion 硬件+软件)，没进主线 | L-84；L-67 |
| 2006-01 / 2006-07 | — | Van Jacobson / David Miller / Kuznetsov | netchannels 提出；半年后 Miller 说"别太兴奋"，Kuznetsov 公开批评 | L-23；L-24；L-31；L-33 |
| 2006-04-19 | — | Jeff Garzik | 在 linux-net 维基上建立 TOE 说明页 | L-80；L-81；L-29 |
| 2006-06-22 | 2.6.18(发布 2006-09-19) | Herbert Xu | GSO：没有硬件支持也把切分推迟到驱动入口之前 | L-05；L-69；L-89 |
| 2007-07-06 | 2.6.23 | Peter Waskiewicz(Intel) | 内核核心加入多队列网卡的接口 | L-39；L-89 |
| 2007-08-08(作者日期) | 2.6.24(发布 2008-01-24) | Jan-Bernd Themann(IBM) | 通用 LRO(`inet_lro`) | L-06；L-66；L-89 |
| 2008-06-19 | 2.6.27 | Ben Hutchings | 转发时必须关 LRO | L-36；L-89 |
| 2008-12-15 | 2.6.29(发布 2009-03-23) | Herbert Xu | GRO 取代 LRO | L-07；L-54；L-89 |
| 2009-04-08 起 | — | Tom Herbert(Google) | RPS 第一版发到 netdev，后来三版 | L-64；L-65 |
| 2010-03-16 | 2.6.35(发布 2010-08-01) | Tom Herbert | RPS 合入 | L-08；L-89 |
| 2010-04-16 | 2.6.35 | Tom Herbert | RFS 合入 | L-09；L-89 |
| 2010-11-21 | 2.6.38(发布 2011-03-14) | Tom Herbert | XPS 合入 | L-10；L-89 |
| 2013-08-27 | 3.12(发布 2013-11-03) | Eric Dumazet | TSO 自动定大小 | L-11；L-89 |
| 2016-02-15 | 4.6 | Ben Hutchings | 删除 `inet_lro` | L-85；L-89 |
| 2022-05-13 | 5.19(发布 2022-07-31) | Eric Dumazet 等 | IPv6 的 BIG TCP | L-37；L-12；L-89 |
| 2023-01-28 | 6.3(发布 2023-04-23) | Xin Long | IPv4 的 BIG TCP | L-87；L-89 |

## 2 五个问题

### 2.1 原来是什么样

结论：Linux 最早的发送路径是一个包一个包地走完整个协议栈；校验和一开始是 CPU 在拷贝数据时顺手算的。网卡硬件帮忙算校验和是 2.4 时期才有标志位；网卡帮忙切 TCP 大块是 2002 年（2.5.33）。在此之前别的系统怎么做，这次没有查到资料。

先说校验和。1995 年 7 月的 1.3.7 里，`sk_buff` 已经有一个字段叫 `ip_summed`，注释写的是"驱动给了我们一个 IP 校验和"。

> ip_summed;		/* Driver fed us an IP checksum			*/

意思是：`sk_buff` 结构里 `ip_summed` 这个字段的注释说，这是驱动已经算好交给协议栈的校验和。

来源：1.3.7 源码，include/linux/skbuff.h，1995-07-06(压缩包日期)，https://cdn.kernel.org/pub/linux/kernel/v1.3/linux-1.3.7.tar.gz#include/linux/skbuff.h 。一类。存档 `L-45-skbuff-ip-summed-1.3.7.txt` 第 18 行。

但同一版里设这个字段的函数是以太网驱动用的"从网卡内存拷到 `sk_buff` 并同时求校验和"，是 CPU 在拷贝时求和，不是网卡硬件求和。

> Copy from an ethernet device memory space to an sk_buff while checksumming if IP

意思是：这个函数把数据从以太网设备的内存拷到 `sk_buff`，如果是 IP 包就同时算校验和。

来源：1.3.7 源码，net/ethernet/eth.c，1995-07-06(压缩包日期)，https://cdn.kernel.org/pub/linux/kernel/v1.3/linux-1.3.7.tar.gz#net/ethernet/eth.c 。一类。存档 `L-83-eth-copy-and-sum-1.3.7.txt` 第 8 行。

这个函数里 `dest->csum=csum_partial_copy(...)` 和 `dest->ip_summed=1;` 两行都在，见 `L-83`。本机 `git grep ip_summed` 在 1.3.7 里只有 net/ 下的文件命中、drivers/ 下没有，这条命令输出没有存档，只算旁证。

1996 年 2 月的 1.3.61 把取值改成三个名字，并在 TCP 收包里按取值分支。

> #define CHECKSUM_NONE 0
> #define CHECKSUM_HW 1
> #define CHECKSUM_UNNECESSARY 2

意思是：从这一版起 `ip_summed` 有三个正式取值：没算、设备给了校验和、已经确认无误不用再算。

来源：1.3.61 源码，include/linux/skbuff.h，1996-02-09(压缩包日期)，https://cdn.kernel.org/pub/linux/kernel/v1.3/linux-1.3.61.tar.gz#include/linux/skbuff.h 。一类。存档 `L-46-skbuff-checksum-1.3.61.txt` 第 15 到 17 行。

> Try to use the device checksum if provided.

意思是：TCP 收包时先尝试用设备给的校验和。

来源：1.3.61 源码，net/ipv4/tcp.c，1996-02-09(压缩包日期)，https://cdn.kernel.org/pub/linux/kernel/v1.3/linux-1.3.61.tar.gz#net/ipv4/tcp.c 。一类。存档 `L-47-tcp-rx-csum-1.3.61.txt` 第 6 行。

1.3.61 里唯一设 `CHECKSUM_UNNECESSARY` 的是回环设备(`drivers/net/loopback.c`)。这是 `git diff 76086e13f^ 76086e13f` 的结果，该命令输出没有单独存档(只存了上面几个源码片段)，所以这一句只算旁证，不要在正文里单独当事实用。

真正让网卡硬件算发送校验和的标志位，在 2.4.0 的 `netdevice.h` 里已经列出。

> #define NETIF_F_SG		1	/* Scatter/gather IO. */
> #define NETIF_F_IP_CSUM		2	/* Can checksum only TCP/UDP over IPv4. */
> #define NETIF_F_NO_CSUM		4	/* Does not require checksum. F.e. loopack. */
> #define NETIF_F_HW_CSUM		8	/* Can checksum all the packets. */

意思是：设备特性位：能做分散收集、能只算 IPv4 上的 TCP/UDP 校验和、不需要校验和(例如回环)、能给所有包算校验和。

来源：2.4.0 源码，include/linux/netdevice.h，2001-01-04(压缩包日期)，https://cdn.kernel.org/pub/linux/kernel/v2.4/linux-2.4.0.tar.gz#include/linux/netdevice.h 。一类。存档 `L-43-netdevice-features-2.4.0.txt` 第 10 到 13 行。

这些标志在 linux-old 里最早出现的提交是 2.4.0-test12 系列(`EXTRAVERSION = -test12`)中的一个预发布，提交说明里写了"David Miller: Sparc and net update"，没有作者字段(linux-old 的限制)，所以"谁加的"这次只能写"提交说明归在 David Miller 的网络更新里"，不能断定是他本人写的。这个判断来自本机命令输出，没有存档，列在第 6 节没查到。

第一个真的用这些标志的网卡驱动，在 linux-bk 里是 3c59x。

> dev->features |= NETIF_F_SG;

意思是：3c59x 驱动把"能做分散收集"这个特性位打开。

来源：Linux 3c59x 驱动，BK 导入 "v2.4.2.2 -> v2.4.2.3"，导入日期 2002-02-04(假日期，见第 7 节)，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/tree/drivers/net/3c59x.c 。一类。存档 `L-50-3c59x-sg-csum-flags.txt` 第 13 行。

> dev->features |= NETIF_F_IP_CSUM;

意思是：当网卡有硬件校验和能力，3c59x 驱动把"能算 IPv4 上 TCP/UDP 校验和"打开。

来源：同上。一类。存档 `L-50-3c59x-sg-csum-flags.txt` 第 17 行。

这个导入提交的说明里写了"Andrew Morton: 3c59x update"。

> - Andrew Morton: 3c59x update

意思是：这一批改动里包含 Andrew Morton 的 3c59x 驱动更新。

来源：Linus Torvalds，BK 导入 "v2.4.2.2 -> v2.4.2.3" 的提交说明，导入日期 2002-02-04，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=b56566c61ebe66fc5c9aa33385ba5b13bf6a8957 。一类。存档 `L-49-v2.4.2.3-3c59x-import.txt` 第 15 行。

与之同批的 zerocopy 导入，提交说明写的是：

> - David Miller: network zerocopy, Sparc sync, qlogic,FC fix, etc.

意思是：这一批里有 David Miller 的网络 zerocopy。

来源：Linus Torvalds，BK 导入 "v2.4.3.2 -> v2.4.3.3" 的提交说明，导入日期 2002-02-04(假日期)，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=1a0153507ffae9cf3350e76c12d441788c0191e1 。一类。存档 `L-48-v2.4.3.3-zerocopy-import.txt` 第 16 行。

这两个"导入"提交对应的正式版本号(2.4.3 还是 2.4.4 的哪个预发布)这次没有对上，见第 6 节。

TSO 出现之前别的系统(例如 Windows 的 Large Send Offload、网卡厂商的做法)怎么做，这次没有打开原始资料，写"没查到"。

### 2.2 出了什么事

结论：网速上去、CPU 的单核速度没跟上，一个包走一遍协议栈的固定开销成了瓶颈。2002 年的数字是发送时 CPU 占用从 40% 掉到 19%；2008 到 2009 年 Herbert Xu 把问题讲成"每个 1500 字节的包都要花一遍固定开销"；2022 年 BIG TCP 的出发点是 100Gb/s 下每个包只有约 120 纳秒。

2002 年 Intel 的 Scott Feldman 在 linux-kernel 上公布了第一份 TSO 数字。

> Tx TCP file send long (Tx only) w/o TSO: 940Mbps, 40% CPU w/ TSO: 940Mbps, 19% CPU

意思是：只发送的长 TCP 文件传输，没有 TSO 和有 TSO 吞吐都是 940Mbps(已经跑满线速)，CPU 占用从 40% 降到 19%。

来源：Scott Feldman，TCP Segmentation Offloading (TSO)，2002-09-02，https://lkml.iu.edu/hypermail/linux/kernel/0209.0/0265.html 。一类。存档 `L-51-feldman-tso-announce-2002.txt` 第 35 到 37 行。

> Tx/Rx TCP file send long (bi-directional Rx/Tx) w/o TSO: 1500Mbps, 82% CPU w/ TSO: 1633Mbps, 75% CPU

意思是：收发同时的测试，没有 TSO 是 1500Mbps、CPU 82%，有 TSO 是 1633Mbps、CPU 75%。

来源：同上。一类。存档 `L-51-feldman-tso-announce-2002.txt` 第 31 到 33 行。

测试机器和工具：同一封邮件里写的是"双 P4 工作站，商业工具 Chariot"。

> I ran a quick test on a dual P4 workstation system using the commercial tool Chariot:

意思是：他在一台双 P4 的工作站上用商业工具 Chariot 跑了一个快速测试。

来源：同上。一类。存档 `L-51-feldman-tso-announce-2002.txt` 第 28 到 29 行。

2006 年 Herbert Xu 写 GSO 的出发点是：TSO 的大部分好处来自协议栈只走一遍，不需要硬件。

> Many people have observed that a lot of the savings in TSO come from traversing the networking stack once rather than many times for each super-packet.  These savings can be obtained without hardware support.

意思是：很多人发现 TSO 省下的大头来自"整个大包只走一遍协议栈，而不是每个小包走一遍"，这部分不需要硬件也能得到。

来源：Herbert Xu，[0/5] GSO: Generic Segmentation Offload，2006-06-20，https://mail-archive.com/netdev@vger.kernel.org/msg14267.html 。一类。存档 `L-69-gso-cover-2006.txt` 第 18 到 20 行。

他在同一封信里给了测试数字：通过回环设备，MTU 1500，吞吐提高 17.5%。

> There we can see that the throughput improved by 17.5% (3061.05Mb/s => 3598.17Mb/s).

意思是：MTU 为 1500 时，吞吐提高了 17.5%，从 3061.05Mb/s 到 3598.17Mb/s。

来源：同上。一类。存档 `L-69-gso-cover-2006.txt` 第 47 到 48 行。

接收方向的问题，2009 年 LWN 记录 Herbert Xu 在 2009 年日本 Linux 研讨会上的讲话。

> With packet size capped at 1500 bytes, a 10G network link running at full speed will be transferring over 800,000 packets per second.

意思是：包最大 1500 字节时，10G 链路跑满每秒要传 80 万个以上的包。

来源：Jonathan Corbet，JLS2009: Generic receive offload，2009-10-27，https://lwn.net/Articles/358910/ 。二类(转述 Herbert Xu 的演讲，不是演讲稿)。存档 `L-63-lwn-gro-guess.txt` 第 278 行。

多核方面，Tom Herbert 2009 年 4 月第一封信里的问题陈述：

> Problem statement: Protocol processing done in the NAPI context for received packets is serialized per device queue and becomes a bottleneck under high packet load.  This substantially limits pps that can be achieved on a single queue NIC and provides no scaling with multiple cores.

意思是：在 NAPI 上下文里做的协议处理，每个设备队列上是串行的，包多时成了瓶颈；单队列网卡的每秒包数被限住，多个核也用不上。

来源：Tom Herbert，[PATCH] Software receive packet steering，2009-04-08，https://lists.openwall.net/netdev/2009/04/08/76 。一类。存档 `L-64-rps-first-post-2009-04.txt` 第 26 到 29 行。

测试数字(原样)：700 个 netperf TCP_RR 实例，1 字节请求和回应：

> tg3 on 8 core Intel Without RPS: 90K tps at 34% CPU With RPS:    285K tps at 70% CPU

意思是：8 核 Intel、tg3 网卡，没有 RPS 是每秒 9 万个事务、CPU 34%，有 RPS 是 28.5 万、CPU 70%。

来源：同上。一类。存档 `L-64-rps-first-post-2009-04.txt` 第 50 到 52 行。

合入时提交说明里的数字(500 个实例)：

> e1000e on 8 core Intel Without RPS: 108K tps at 33% CPU With RPS:    311K tps at 64% CPU

意思是：8 核 Intel、e1000e，没有 RPS 是 10.8 万、CPU 33%，有 RPS 是 31.1 万、CPU 64%。

来源：Tom Herbert，rps: Receive Packet Steering，提交 0a9627f2649a，2010-03-16，https://github.com/torvalds/linux/commit/0a9627f2649a02bea165cfd529d7bcb625c2fcad 。一类。存档 `L-08-rps-commit.txt` 第 48 到 50 行。

> forcedeth on 16 core AMD Without RPS: 156K tps at 15% CPU With RPS:    404K tps at 49% CPU

意思是：16 核 AMD、forcedeth，没有 RPS 是 15.6 万、CPU 15%，有 RPS 是 40.4 万、CPU 49%。

来源：同上。一类。存档 `L-08-rps-commit.txt` 第 52 到 54 行。

> bnx2x on 16 core AMD Without RPS  567K tps at 61% CPU (4 HW RX queues) Without RPS  738K tps at 96% CPU (8 HW RX queues) With RPS:    854K tps at 76% CPU (4 HW RX queues)

意思是：16 核 AMD、bnx2x，4 个硬件接收队列不开 RPS 是 56.7 万(CPU 61%)，8 个硬件队列不开 RPS 是 73.8 万(CPU 96%)，4 个硬件队列开 RPS 是 85.4 万(CPU 76%)。提交说明里第二行也写成了 "Without RPS"，原文如此。

来源：同上。一类。存档 `L-08-rps-commit.txt` 第 56 到 59 行。

两份数字不一样(第一封信 8 核 tg3 90K→285K；合入说明 8 核 e1000e 108K→311K)，因为测试的网卡和实例数(700 对 500)都不同。LWN 2009-11 的文章转述的是第三版的数字 "tg3 90,000 到 285,000"，与第一封信一致，见 `L-60-lwn-rps-2009.txt`。

BIG TCP 的问题陈述在 LWN 2022 的文章里：

> At that rate, CPU has all of about 120ns to do whatever is required to handle each packet, which is not a lot of time; a single cache miss can ruin the entire processing-time budget.

意思是：100Gb/s 下每秒 800 多万个包，CPU 处理一个包大约只有 120 纳秒，一次缓存未命中就能用光。

来源：Jonathan Corbet，Going big with TCP packets，2022-02-14，https://lwn.net/Articles/884104/ 。二类(转述 Jesper Brouer 2015 年的算法)。存档 `L-62-lwn-bigtcp-2022.txt` 第 49 行。

### 2.3 谁、在哪一版、怎么改的

结论：七次重要改动，见下面逐条。

#### (一) TSO，2002，Kuznetsov

2002-08-28 三个提交，作者都是 Alexey Kuznetsov，提交说明只有一行标题，没有正文。

> [NET]: Add TCP segmentation offload core infrastructure.

意思是：加入 TCP 分段卸载的核心结构。

来源：Alexey Kuznetsov，提交 80223d5186，2002-08-28，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=80223d5186f73bf42a7e260c66c9cb9f7d8ec9cf 。一类。存档 `L-01-tso-core-2002.txt` 第 11 行。

这个提交的改动文件里有 `drivers/net/loopback.c` 79 行新增，见 `L-01` 第 13 行文件清单；也就是核心结构先在回环设备上做了一份假的 TSO，用来在没有网卡的情况下测试。这是我从文件清单推的，提交说明没有写，写正文时只能说"这个提交改了 loopback.c"。

> [NET]: Add TCP segmentation offload support to e1000.

意思是：给 e1000 加 TCP 分段卸载支持。

来源：Alexey Kuznetsov，提交 d35cb51f90，2002-08-28，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=d35cb51f90980a8f99964699efcef1cd6b6e2fc3 。一类。存档 `L-02-tso-e1000-2002.txt` 第 11 行。

> [NET]: Add segmentation offload support to TCP.

意思是：给 TCP 加分段卸载支持。

来源：Alexey Kuznetsov，提交 fe4f70cf71，2002-08-28，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=fe4f70cf71ee3797a5ff723e9ffc29d9cfb15585 。一类。存档 `L-03-tso-tcp-2002.txt` 第 11 行。

结构上加了什么：设备特性位 `NETIF_F_TSO`，值 2048；`skb_shared_info` 里加了 `tso_size`、`tso_segs`；TCP 取 MSS 时在设备支持 TSO 且没有紧急数据时用更大的 `mss_cache`。

> #define NETIF_F_TSO		2048	/* Can offload TCP/IP segmentation */

意思是：设备特性位 `NETIF_F_TSO`，表示网卡能自己做 TCP/IP 分段。

来源：Linux 源码，include/linux/netdevice.h，BK 提交 fe4f70cf71 时的内容，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/tree/include/linux/netdevice.h 。一类。存档 `L-40-netdevice-features-tso-2002.txt` 第 21 行。

> unsigned short	tso_size; unsigned short	tso_segs;

意思是：每个 `sk_buff` 共享信息里记着分段大小和段数。

来源：Linux 源码，include/linux/skbuff.h，BK 提交 fe4f70cf71 时的内容，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/tree/include/linux/skbuff.h 。一类。存档 `L-41-skbuff-tso-size-2002.txt` 第 14 到 15 行。

> int mss_now = large && (sk->route_caps&NETIF_F_TSO) && !tp->urg_mode ? tp->mss_cache : tp->mss_cache_std;

意思是：只有调用者要"大块"、路由给的设备能力里有 TSO、并且没有紧急数据时，才用大的 MSS 缓存值，否则用普通值。

来源：Linux 源码，include/net/tcp.h `tcp_current_mss`，BK 提交 fe4f70cf71 时的内容，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/tree/include/net/tcp.h 。一类。存档 `L-42-tcp-mss-large-2002.txt` 第 13 到 14 行。

版本：三个提交都在 linux-bk 的 v2.5.33 标签之内，不在 v2.5.32 之内(`L-89` 的 `exit=1` 一行：80223d5186 不是 v2.5.32 的祖先)。v2.5.33 标签日期 2002-08-31。

谁写了哪一块、谁最早做原型：

> [1] Kudos to Alexey Kuznetsov for enabling the stack with TSO support, to Chris Leech for providing the e1000 bits and a prototype stack, and to David Miller for consultation.

意思是：感谢 Kuznetsov 让协议栈支持 TSO，感谢 Chris Leech 提供 e1000 部分和一个协议栈原型，感谢 David Miller 做咨询。

来源：Scott Feldman，TCP Segmentation Offloading (TSO)，2002-09-02，https://lkml.iu.edu/hypermail/linux/kernel/0209.0/0265.html 。一类。存档 `L-51-feldman-tso-announce-2002.txt` 第 47 到 49 行。

> TCP Segmentation Offloading (TSO) is enabled[1] in 2.5.33, along with an enabled e1000 driver. Other capable devices can be enabled ala e1000; the driver interface (NETIF_F_TSO) is very simple.

意思是：TSO 在 2.5.33 里打开，同时有一个打开了 TSO 的 e1000 驱动；别的网卡照 e1000 的样子也能打开，驱动接口(`NETIF_F_TSO`)很简单。

来源：同上。一类。存档 `L-51-feldman-tso-announce-2002.txt` 第 7 到 25 行。

Miller 回信夸 Intel 配合：

> I would like to praise Intel for working so closely with us on this. They gave us immediately, in one email, all the information we needed to implement and test e1000 support for TSO under Linux.

意思是：他要表扬 Intel 在这件事上和他们紧密合作，一封邮件里就把实现和测试 e1000 的 TSO 需要的信息全给了。

来源：David S. Miller，Re: TCP Segmentation Offloading (TSO)，2002-09-02，https://lkml.iu.edu/hypermail/linux/kernel/0209.0/0317.html 。一类。存档 `L-52-miller-reply-tso-2002.txt` 第 17 到 19 行。

> With some other companies, doing this is like pulling teeth.

意思是：换成别的一些公司，做这件事像拔牙一样难。

来源：同上。一类。存档 `L-52-miller-reply-tso-2002.txt` 第 21 行。

2002-09-18 tg3(Broadcom)的 TSO：

> [TIGON3]: TSO fixes, but still disabled because the performance is dreadful.

意思是：tg3 的 TSO 修了几个问题，但因为性能很糟糕仍然关着。

来源：David S. Miller，提交 8188258cca，2002-09-18，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=8188258ccab58a99b9e4bf16e9cbfe0b704b628c 。一类。存档 `L-04-tg3-tso-disabled-2002.txt` 第 11 行。

#### (二) GSO，2006，Herbert Xu

2006-06-22 提交 f6a78bfcb141，说明：

> This patch adds the infrastructure for generic segmentation offload. The idea is to tap into the potential savings of TSO without hardware support by postponing the allocation of segmented skb's until just before the entry point into the NIC driver.

意思是：这个补丁加入通用分段卸载的基础设施，做法是把分段后的 `skb` 的分配推迟到进入网卡驱动之前，这样不要硬件支持也能拿到 TSO 的一部分好处。

来源：Herbert Xu，[NET]: Add generic segmentation offload，提交 f6a78bfcb141，2006-06-22，https://github.com/torvalds/linux/commit/f6a78bfcb141f963187464bac838d46a81c3882a 。一类。存档 `L-05-gso-herbert.txt` 第 13 到 16 行。

版本：v2.6.18-rc1~ 之内，2.6.18 发布 2006-09-19(`L-89`)。

没走的做法写在 0/5 封面信里：理想做法是每个网卡驱动自己拆。

> Unfortunately this requires modifying each and every NIC driver so it would take quite some time.  A much easier solution is to perform the segmentation just before the entry into the driver's xmit routine.

意思是：理想做法(在每个驱动里拆大包)需要改所有网卡驱动，要很久；容易得多的办法是在进驱动的发送函数之前拆，这个系列做的就是这个。

来源：Herbert Xu，[0/5] GSO: Generic Segmentation Offload，2006-06-20，https://mail-archive.com/netdev@vger.kernel.org/msg14267.html 。一类。存档 `L-69-gso-cover-2006.txt` 第 31 到 33 行。

默认关闭：

> For now GSO is off by default but can be enabled through ethtool.

意思是：目前 GSO 默认关，可以用 ethtool 打开。

来源：同上。一类。存档 `L-69-gso-cover-2006.txt` 第 58 行。

现在的状态：内核文档说"GSO 是纯软件卸载"，并且规定硬件分段卸载之前必须有对应的软件 GSO。

> Before enabling any hardware segmentation offload a corresponding software offload is required in GSO. Otherwise it becomes possible for a frame to be re-routed between devices and end up being unable to be transmitted.

意思是：打开任何硬件分段卸载之前，GSO 里必须有对应的软件卸载，否则包被改道到别的设备后可能发不出去。

来源：内核文档 Segmentation Offloads，抓取日期 2026-12-07 的当前版本(不是 2006 年的)，https://docs.kernel.org/networking/segmentation-offloads.html 。一类。存档 `L-57-kernel-doc-segmentation-offloads.txt` 第 191 行。

#### (三) LRO，2007，Jan-Bernd Themann(IBM)

2007 年的通用 LRO。起因是 IBM 的 eHEA 驱动自己做了一份。

> After some discussions on the mailing list concerning our LRO approach, we agreed to provide a generic LRO patch. The algorithm is based on the version we developed for eHEA.

意思是：邮件列表上讨论过他们的 LRO 做法以后，他们同意提供一个通用 LRO 补丁，算法基于为 eHEA 开发的那一版。

来源：Jan-Bernd Themann，[RFC 0/3] lro: Generic Large Receive Offload for TCP traffic，2007-07-11，https://lkml.iu.edu/hypermail/linux/kernel/0707.1/1574.html 。一类。存档 `L-66-lro-rfc-2007.txt` 第 18 到 20 行。

提交说明：

> LRO combines received tcp packets to a single larger tcp packet and passes them then to the network stack in order to increase performance (throughput).

意思是：LRO 把收到的 TCP 包合成一个更大的 TCP 包再交给协议栈，目的是提高吞吐。

来源：Jan-Bernd Themann，[NET]: Generic Large Receive Offload for TCP traffic，提交 71c87e0cedca，作者日期 2007-08-08，https://github.com/torvalds/linux/commit/71c87e0cedca843162206c698cfa02e5fea9e2e3 。一类。存档 `L-06-lro-themann.txt` 第 16 到 18 行。

版本 2.6.24(发布 2008-01-24)，作者日期 2007-08-08，提交日期 2007-10-10(`L-06` 第 9 行)。

更早的提出：OLS 2005，Leonid Grossman(Neterion)。

> On the receiver side, the Linux stack presently does not have a stateless offload similar to TSO.

意思是：接收方向上，Linux 协议栈目前没有类似 TSO 的无状态卸载(同一段摘要接着说接收方 CPU 常成为瓶颈，原文带 LaTeX 转义符，这里不引)。

来源：Leonid Grossman，Large Receive Offload implementation in Neterion 10GbE Ethernet driver，OLS 2005 摘要，https://git.gnumonks.org/cgit/laforge-slides/plain/2005/flow-accounting-ols2005/OLS2005/grossman/grossman-abstract.tex 。一类(作者自己的摘要)。存档 `L-84-ols2005-grossman-abstract.txt` 第 24 到 25 行。

LWN 2007 说这个最早的 LRO 没进主线：

> The initial LRO implementation used hardware features found in Neterion adapters; it never made it into the mainline and little has been heard from that direction since.

意思是：最初的 LRO 实现用的是 Neterion 网卡的硬件特性，没有进主线，之后很少有消息。

来源：Jonathan Corbet，LWN 2007-08 的 LRO 一文，https://lwn.net/Articles/243949/ 。二类。存档 `L-67-lwn-lro-2007.txt` 第 138 到 140 行。

(这篇 LWN 的评论里有人说 s2io 驱动自己的 LRO 在主线里存在过一段，没有核对原文，只在搜索摘要里见过，写"没查到"。)

2008 年的补丁：转发设备必须关 LRO，因为 LRO 会改包。

> Large Receive Offload (LRO) is only appropriate for packets that are destined for the host, and should be disabled if received packets may be forwarded.  It can also confuse the GSO on output.

意思是：LRO 只适合发给本机的包，包可能被转发时应该关掉；它还可能搞乱输出时的 GSO。

来源：Ben Hutchings，net: Disable LRO on devices that are forwarding，提交 0187bdfb0567，2008-06-19，https://github.com/torvalds/linux/commit/0187bdfb05674147774ca79a79942537f3ad54bd 。一类。存档 `L-36-lro-disable-forwarding.txt` 第 13 到 15 行。

#### (四) GRO，2008，Herbert Xu

封面信(2008-12-12)说为什么另起炉灶：

> Just as GSO generalised TSO, GRO does the same thing for LRO.  Most of the technical details are pulled straight out of LRO, although there is no code shared between them.

意思是：GSO 把 TSO 通用化，GRO 对 LRO 做同样的事；技术细节大多直接取自 LRO，但两者不共用代码。

来源：Herbert Xu，[0/8] net: Generic Receive Offload，2008-12-12，https://lists.openwall.net/netdev/2008/12/12/20 。一类。存档 `L-54-gro-cover-letter-2008.txt` 第 25 到 26 行。

> The reason GRO strengthened the conditions for merging is to allow the packets to be refragmented on output.  This is what stopped us from allowing LRO to be used on routers and bridges.

意思是：GRO 把合并的条件收紧，是为了让合并后的包在输出时能重新切开；这正是 LRO 不能用在路由器和网桥上的原因。

来源：同上。一类。存档 `L-54-gro-cover-letter-2008.txt` 第 35 到 37 行。

提交说明里的实现细节：

> Currently held packets are stored in a singly liked list just like LRO.  The list is limited to a maximum of 8 entries.

意思是：正被保留等待合并的包存在一个单向链表里，和 LRO 一样；链表最多 8 项。

来源：Herbert Xu，net: Add Generic Receive Offload infrastructure，提交 d565b0a1a9b6，2008-12-15，https://github.com/torvalds/linux/commit/d565b0a1a9b6ee7dff46e1f68b26b526ac11ae50 。一类。存档 `L-07-gro-herbert.txt` 第 53 到 54 行。

> Held packets will be flushed by napi_gro_flush which is called by napi_complete and napi_rx_complete.

意思是：被保留的包由 `napi_gro_flush` 放出，它在 `napi_complete` 和 `napi_rx_complete` 里被调用，也就是每轮 NAPI 轮询结束时。

来源：同上。一类。存档 `L-07-gro-herbert.txt` 第 50 到 51 行。

版本 2.6.29(发布 2009-03-23)，`L-89`。

2009 年 Herbert 的演讲，LWN 转述：

> But LRO is a bit of a flawed solution, according to Herbert; the real problem is that it "merges everything in sight."

意思是：据 Herbert 说 LRO 是个有缺陷的办法，真正的问题是它"见什么合什么"。

来源：Jonathan Corbet，JLS2009: Generic receive offload，2009-10-27，https://lwn.net/Articles/358910/ 。二类。存档 `L-63-lwn-gro-guess.txt` 第 56 行。

> One other nice thing about GRO is that, unlike LRO, it is not limited to TCP/IPv4.

意思是：GRO 的另一个好处是不像 LRO 那样只限于 TCP/IPv4。

来源：同上。二类。存档 `L-63-lwn-gro-guess.txt` 第 58 行。

> It turns out that there is no real need for any special waiting code: the NAPI API already has the driver polling for new packets occasionally and processing them in batches. GRO can simply be performed at NAPI poll time.

意思是：不需要专门的等待代码，NAPI 本来就让驱动隔一阵轮询、成批处理，GRO 在 NAPI 轮询时做就行。

来源：同上。二类(这是转述 Herbert 回答听众的问题)。存档 `L-63-lwn-gro-guess.txt` 第 60 行。

2009 年 1 月 Herbert Xu 把各驱动从 LRO 改成 GRO，例如 cxgb3：

> As GRO has a compatible external interface to LRO this is a very straightforward replacement.

意思是：GRO 对外的接口和 LRO 兼容，所以这是一个很直接的替换。

来源：Herbert Xu，cxgb3: Replace LRO with GRO，提交 7be2df451fa9，2009-01-21，https://github.com/torvalds/linux/commit/7be2df451fa916f93e37763a58d33483feb0909f 。一类。存档 `L-86-cxgb3-lro-to-gro.txt` 第 13 到 15 行。

最后一个使用者没了以后，库被删：

> There are no longer any in-tree drivers that use it.

意思是：内核树里再没有驱动使用它了。

来源：Ben Hutchings，ipv4: Remove inet_lro library，提交 7bbf3cae65b6，2016-02-15，https://github.com/torvalds/linux/commit/7bbf3cae65b6e438bf52033b63fdce4a86e89e17 。一类。存档 `L-85-inet-lro-removed-2016.txt` 第 13 行。版本 4.6(`L-89`)。

#### (五) 多队列网卡、RPS、RFS、XPS，2007 到 2010

内核核心的多队列接口：

> Add the multiqueue hardware device support API to the core network stack.  Allow drivers to allocate multiple queues and manage them at the netdev level if they choose to do so.

意思是：给内核网络核心加入多队列硬件设备的接口，驱动可以分配多个队列并在 netdev 层管理。

来源：Peter P Waskiewicz Jr，[CORE] Stack changes to add multiqueue hardware support API，提交 f25f4e44808f，作者日期 2007-07-06，https://github.com/torvalds/linux/commit/f25f4e44808f0f6c9875d94ef1c41ef86c288eb2 。一类。存档 `L-39-multiqueue-api.txt` 第 13 到 15 行。版本 2.6.23(`L-89`)。注意这一个提交里的 `queue_mapping` 字段是给发送方向用的("which tx_ring to select")，不是接收方向。

RPS 的原话在上一节的问题陈述里。做法：

> A CPU is selected on a per packet basis by hashing contents of the packet header (e.g. the TCP or UDP 4-tuple) and using the result to index into the CPU mask.  The IPI mechanism is used to raise networking receive softirqs between CPUs.  This effectively emulates in software what a multi-queue NIC can provide, but is generic requiring no device support.

意思是：逐包取包头(例如 TCP 或 UDP 四元组)算哈希，用结果去查 CPU 掩码来选 CPU；用核间中断(IPI)在 CPU 之间触发网络接收软中断；这等于用软件模拟多队列网卡的功能，但是通用的，不要设备支持。

来源：Tom Herbert，rps: Receive Packet Steering，提交 0a9627f2649a，2010-03-16，https://github.com/torvalds/linux/commit/0a9627f2649a02bea165cfd529d7bcb625c2fcad 。一类。存档 `L-08-rps-commit.txt` 第 25 到 29 行。

利用网卡算好的哈希：

> Many devices now provide a hash over the 4-tuple on a per packet basis (e.g. the Toeplitz hash).  This patch allow drivers to set the HW reported hash in an skb field, and that value in turn is used to index into the RPS maps.

意思是：很多设备现在逐包提供四元组哈希(例如 Toeplitz 哈希)；这个补丁允许驱动把硬件报告的哈希放进 `skb` 的一个字段，再用它去查 RPS 映射表。

来源：同上。一类。存档 `L-08-rps-commit.txt` 第 31 到 33 行。

提交说明里的限制(原话)：

> This patch adds overhead in the path for processing a single packet.  In a lightly loaded server this overhead may eliminate the advantages of increased parallelism, and possibly cause some relative performance degradation.

意思是：这个补丁给单个包的处理路径加了开销；服务器负载轻时，这点开销可能把并行带来的好处抵消，甚至使性能相对变差。

来源：同上。一类。存档 `L-08-rps-commit.txt` 第 64 到 66 行。

> The RPS masks can be changed dynamically, however whenever the mask is changed this introduces the possibility of generating out of order packets.

意思是：RPS 掩码可以动态改，但每次改都有可能造成包乱序。

来源：同上。一类。存档 `L-08-rps-commit.txt` 第 69 到 70 行。

RFS(2010-04-16)的目的：把包送到应用所在的 CPU。

> RFS steers received packets for layer 3 and 4 processing to the CPU where the application for the corresponding flow is running.

意思是：RFS 把收到的包交给三层、四层处理时，送到对应连接的应用正在运行的那个 CPU。

来源：Tom Herbert，rfs: Receive Flow Steering，提交 fec5e652e58f，2010-04-16，https://github.com/torvalds/linux/commit/fec5e652e58fa6017b2c9e06466cb2a6538de5b4 。一类。存档 `L-09-rfs-commit.txt` 第 13 到 14 行。

他们放弃的简单版本，原因是乱序(第 2.4 节也引用)：

> The convolution of the simple approach is that it would potentially allow OOO packets.  If threads are thrashing around CPUs or multiple threads are trying to read from the same sockets, a quickly changing CPU value in the hash table could cause rampant OOO packets-- we consider this a non-starter.

意思是：简单做法的麻烦是可能造成乱序。线程在 CPU 之间乱跳，或多个线程读同一个 socket 时，哈希表里的 CPU 值快速变化，会造成大量乱序包——他们认为这是行不通的。

来源：同上。一类。存档 `L-09-rfs-commit.txt` 第 27 到 31 行。

他们的办法：两张表，全局的 `rps_sock_flow_table` 记"想去的 CPU"，每个设备队列的 `rps_dev_flow_table` 记"现在在的 CPU"和队列计数；只有旧 CPU 的队列里这条连接的包全处理完了，才改去新 CPU。

> This guarantees that all packets queued using this entry have been dequeued, thus preserving in order delivery.

意思是：这样可以保证用这一项排进队的包都已经出队，所以保持按序交付。

来源：同上。一类。存档 `L-09-rfs-commit.txt` 第 64 到 65 行。

RFS 的数字(500 个 netperf TCP_RR 实例，e1000e，8 核 Intel)：

> No RFS or RPS                104K tps at 30% CPU No RFS (best RPS config):    290K tps at 63% CPU RFS                          303K tps at 61% CPU

意思是：既没有 RFS 也没有 RPS 是 10.4 万、CPU 30%；没有 RFS 但用最好的 RPS 配置是 29 万、CPU 63%；有 RFS 是 30.3 万、CPU 61%。

来源：同上。一类。存档 `L-09-rfs-commit.txt` 第 102 到 104 行。

作者自己写了条件：简单测试不一定看到提升，有时反而退步。

> On simple benchmarks, we don't necessarily see improvement and sometimes see degradation.

意思是：在简单的基准测试里不一定看到改进，有时看到退步。

来源：同上。一类。存档 `L-09-rfs-commit.txt` 第 90 到 91 行。

XPS(发送方向，2010-11-21)：

> This is done by mapping the CPU transmitting the packet to a queue.  This is the transmit side analogue to RPS-- where RPS is selecting a CPU based on receive queue, XPS selects a queue based on the CPU

意思是：XPS 把发包的 CPU 映射到一个发送队列；它是 RPS 在发送方向的对应物——RPS 按接收队列选 CPU，XPS 按 CPU 选队列。

来源：Tom Herbert，xps: Transmit Packet Steering，提交 1d24eb4815d1，2010-11-21，https://github.com/torvalds/linux/commit/1d24eb4815d1e0e8b451ecc546645f8ef1176d4f 。一类。存档 `L-10-xps-commit.txt` 第 15 到 18 行。

提交说明里也提到之前有 Eric Dumazet 的另一个叫 XPS 的补丁：

> (previously there was an XPS patch from Eric Dumazet, but that might more appropriately be called transmit completion steering)

意思是：以前有 Eric Dumazet 的一个叫 XPS 的补丁，但那个更应该叫"发送完成的分流"。

来源：同上。一类。存档 `L-10-xps-commit.txt` 第 18 到 20 行。

数字：

> bnx2x on 16 core AMD XPS (16 queues, 1 TX queue per CPU)  1234K at 100% CPU No XPS (16 queues)                   996K at 100% CPU

意思是：16 核 AMD、bnx2x，有 XPS(16 个队列、每个 CPU 一个发送队列)是 123.4 万、CPU 100%，没有 XPS(16 个队列)是 99.6 万、CPU 100%。

来源：同上。一类。存档 `L-10-xps-commit.txt` 第 46 到 48 行。

版本：RPS、RFS 在 2.6.35(2010-08-01)，XPS 在 2.6.38(2011-03-14)。内核文档也这样写：

> RPS and RFS were introduced in kernel 2.6.35. XPS was incorporated into 2.6.38. Original patches were submitted by Tom Herbert (therbert@google.com)

意思是：RPS 和 RFS 在内核 2.6.35 引入，XPS 在 2.6.38 并入，原始补丁由 Tom Herbert 提交。

来源：内核文档 Scaling in the Linux Networking Stack，当前版本，https://www.kernel.org/doc/html/latest/networking/scaling.html 。一类。存档 `L-25-kernel-doc-scaling.txt` 第 356 行。

RPS 的第一封信是 2009-04-08，所以从第一版到合入用了差不多 11 个月，期间发了至少三版(2009-04-08 第一版，2009-11-10 的信写明"第三版")。

> This is the third version of the the patch that implements software receive side packet steering (RPS).

意思是：这是实现软件接收端分流(RPS)的补丁的第三版。

来源：Tom Herbert，[PATCH 0/2] rps: Receive packet steering，2009-11-10，https://lists.openwall.net/netdev/2009/11/11/58 。一类。存档 `L-65-rps-v3-2009-11.txt` 第 23 到 24 行。

关于 RSS(网卡硬件分流)本身，内核文档的说法：

> The NIC distributes packets by applying a filter to each packet that assigns it to one of a small number of logical flows.

意思是：网卡对每个包应用一个过滤规则，把包分到少数几条逻辑流之一。

来源：内核文档 Scaling in the Linux Networking Stack，当前版本，https://www.kernel.org/doc/html/latest/networking/scaling.html 。一类。存档 `L-25-kernel-doc-scaling.txt` 第 129 行。

> Receive Packet Steering (RPS) is logically a software implementation of RSS.

意思是：RPS 在逻辑上是 RSS 的软件实现。

来源：同上。一类。存档 `L-25-kernel-doc-scaling.txt` 第 202 行。

RSS 的出处：微软 WinHEC 2004 版文档(下面抄件)：

> This paper provides information about a new Network Driver Interface Specification (NDIS) 6.0 technology called Receive-Side Scaling (RSS).

意思是：这篇文档介绍一种叫接收端扩展(RSS)的新的 NDIS 6.0 技术。

来源：Microsoft，Scalable Networking: Eliminating the Receive Processing Bottleneck—Introducing RSS，WinHEC 2004 版，2004-04-14，抄件网址 https://studfile.net/preview/12334519/ ，微软原文地址没有取到。三类(抄件，原文是一类)。存档 `L-56-ms-rss-copy.txt` 第 90 行。

#### (六) TSO 自动定大小，2013，Eric Dumazet

> After hearing many people over past years complaining against TSO being bursty or even buggy, we are proud to present automatic sizing of TSO packets.

意思是：听了多年的人抱怨 TSO 突发性强、甚至有 bug 之后，他们提出 TSO 包的自动定大小。

来源：Eric Dumazet，tcp: TSO packets automatic sizing，提交 95bd09eb2750，2013-08-27，https://github.com/torvalds/linux/commit/95bd09eb27507691520d39ee1044d6ad831c1168 。一类。存档 `L-11-tso-autosize.txt` 第 13 到 15 行。

> This patch introduces a per socket sk_pacing_rate, that approximates the current sending rate, and allows us to size the TSO packets so that we try to send one packet every ms.

意思是：这个补丁加一个每个 socket 一份的 `sk_pacing_rate`，近似当前发送速率，据此给 TSO 包定大小，让大约每毫秒发一个包。

来源：同上。一类。存档 `L-11-tso-autosize.txt` 第 23 到 25 行。

> sk_pacing_rate = 2 * cwnd * mss / srtt

意思是：`sk_pacing_rate` 取拥塞窗口乘 MSS 除以平滑往返时间的两倍。原因在说明里："这就是为什么设成当前速率的两倍，让慢启动能爬上去"。

来源：同上。一类。存档 `L-11-tso-autosize.txt` 第 45 行。

> A new sysctl (tcp_min_tso_segs) is added, to specify the minimal size of a TSO packet (default being 2).

意思是：新增 sysctl `tcp_min_tso_segs`，指定 TSO 包的最小大小，默认是 2。

来源：同上。一类。存档 `L-11-tso-autosize.txt` 第 36 到 37 行。

> Patch has no impact for high speed flows, where having large TSO packets makes sense to reach line rate.

意思是：高速的连接不受影响，那里大 TSO 包对跑满线速是有意义的。

来源：同上。一类。存档 `L-11-tso-autosize.txt` 第 29 到 30 行。

版本 3.12(发布 2013-11-03)。

#### (七) BIG TCP，2022 到 2023

> Standard TSO/GRO packet limit is 64KB

意思是：标准的 TSO 和 GRO 包上限是 64KB。

来源：Eric Dumazet，tcp: BIG TCP implementation(Merge branch 'big-tcp' 的说明)，提交 7fa2e481ff2f，2022-05-16，https://github.com/torvalds/linux/commit/7fa2e481ff2fee20e0338d98489eb9f513ada45f 。一类。存档 `L-37-bigtcp-merge.txt` 第 25 行。

> With BIG TCP, we allow bigger TSO/GRO packet sizes for IPv6 traffic.

意思是：BIG TCP 允许 IPv6 流量使用更大的 TSO 和 GRO 包。

来源：同上。一类。存档 `L-37-bigtcp-merge.txt` 第 27 行。

> Note that this feature is by default not enabled, because it might break some eBPF programs assuming TCP header immediately follows IPv6 header.

意思是：这个功能默认不打开，因为可能弄坏假设 TCP 头紧跟在 IPv6 头后面的 eBPF 程序。

来源：同上。一类。存档 `L-37-bigtcp-merge.txt` 第 29 到 30 行。

测试(100Gbit 网卡，4K MTU，`netperf -r80000,80000`)：开 BIG TCP 之前(现有 74KB 上限)吞吐 8115 到 9561 之间，开 `gso_max_size 185000` 之后 10877 到 14212 之间(原文是十次测量的列表，列顺序为 最小延迟、P90 延迟、P99 延迟、吞吐)。

> ip link set dev eth0 gro_max_size 185000 gso_max_size 185000

意思是：测试里在两台机器上用 `ip link` 把 GRO 和 GSO 的最大值设成 185000。

来源：同上。一类。存档 `L-37-bigtcp-merge.txt` 第 53 行。

上限为什么原来是 64KB：

> The original reason for limiting it to 64K was because that was the existing limits of IPv4 and non-jumbogram IPv6 length fields.

意思是：原来限制在 64K 是因为 IPv4 和非巨型包 IPv6 的长度字段本来就只有这么大。

来源：Alexander Duyck，net: allow gso_max_size to exceed 65536，提交 7c4e983c4f3c，2022-05-13，https://github.com/torvalds/linux/commit/7c4e983c4f3cf94fcd879730c6caa877e0768a4d 。一类。存档 `L-12-bigtcp-gso-max.txt` 第 15 到 16 行。

IPv4 的 BIG TCP 是 2023-01-28 Xin Long 的提交，6.3。

> Similar to Eric's IPv6 BIG TCP, this patch is to enable IPv4 BIG TCP.

意思是：和 Eric 的 IPv6 BIG TCP 类似，这个补丁打开 IPv4 BIG TCP。

来源：Xin Long，net: add support for ipv4 big tcp，提交 b1a78b9b9886，2023-01-28，https://github.com/torvalds/linux/commit/b1a78b9b98862cda167b643690e43662ea060625 。一类。存档 `L-87-bigtcp-ipv4.txt` 第 13 行。

IPv6 靠 RFC 2675 的超大包(jumbogram)头：LWN 的说明：

> To send a "jumbo" packet, a system must set the (16-bit) IP payload length field to zero and add a hop-by-hop header containing the real payload length.

意思是：发"超大包"时，系统要把 16 位的 IP 载荷长度字段设成 0，再加一个逐跳头，里面写真正的载荷长度。

来源：Jonathan Corbet，Going big with TCP packets，2022-02-14，https://lwn.net/Articles/884104/ 。二类。存档 `L-62-lwn-bigtcp-2022.txt` 第 53 行。

### 2.4 当时放弃了哪些做法

结论：找到六个：把整个 TCP 交给网卡(TOE)、netchannels、每个驱动自己拆大包、LRO(被 GRO 取代)、RFS 的简单版本(乱序)、不分流直接让一个 CPU 做(RPS 的前提)。其中 TOE 和 netchannels 有当事人原话。

#### (一) TOE：把整个 TCP 交给网卡

时间线：
- 2003-07-14，Jeff Garzik 在 linux-kernel 回答一封询问 TOE 接口的邮件。
- 2005-08，Chelsio 的补丁引发的 netdev 讨论，David Miller 多次回信；LWN 2005-08-22 写文章。
- 2006-04-19，Jeff Garzik 建 TOE 说明页。
- 2005 到 2017，这页内容的变化见下。

2003 年(Jeff Garzik)：

> I do not forsee there _ever_ being a TOE interface for Linux.

意思是：他不认为 Linux 会有 TOE 接口。

来源：Jeff Garzik，Re: Alan Shih: "TCP IP Offloading Interface"，2003-07-14(这一页是 David griego 回信里引用的 Garzik 原话，发信日期见页头 Mon Jul 14 2003)，https://lkml.iu.edu/hypermail/linux/kernel/0307.1/2086.html 。一类(Garzik 本人邮件，但这份存档是别人回信里的引用，没找到 Garzik 的原邮件)。存档 `L-21-garzik-toe-2003.txt` 第 41 行。

> It's not a forbidden discussion, but, the networking developers tend to ignore people who mention TOE because it's been discussed to death, and no evidence has ever been presented to prove it has advantages where it matters, and it has significant _dis_advantages from the get-go.

意思是：这不是禁止讨论的话题，但网络开发者倾向于不理会提 TOE 的人，因为已经讨论到死，没人拿出证据证明它在要紧的地方有优势，而它一开始就有明显的劣势。

来源：同上。一类(同上说明)。存档 `L-21-garzik-toe-2003.txt` 第 44 到 47 行。

2005 年 8 月(David Miller，netdev)：

> Essentially, half of the Linux networking stack's features are turned uncontrollably _OFF_ in the presence of TOE.

意思是：有了 TOE，Linux 网络协议栈一半的功能不受控制地被关掉。

来源：David S. Miller，Re: [PATCH] TCP Offload (TOE) - Chelsio，2005-08-12，https://www.mail-archive.com/netdev@vger.kernel.org/msg01414.html 。一类。存档 `L-71-ma-toe-msg01414.txt` 第 31 到 32 行。

> The point remains that TOE creates an ENORMOUS support burdon upon us, and makes bugs harder to field even if we add the "TOE Taint" thing.

意思是：问题仍然是 TOE 给他们造成巨大的支持负担，即使加了"TOE 污染"标志，bug 也更难处理。

来源：David S. Miller，Re: [PATCH] TCP Offload (TOE) - Chelsio，2005-08-18，https://www.mail-archive.com/netdev@vger.kernel.org/msg01663.html 。一类。存档 `L-72-ma-toe-msg01663.txt` 第 23 到 25 行。

> I am still very much against TOE going into the Linux networking stack.  There are ways to obtain TOE's performance without necessitating stateful support in the cards, everything that's worthwhile can be done with stateless offloads.

意思是：他仍然非常反对 TOE 进入 Linux 网络协议栈；不需要网卡保存连接状态也能得到 TOE 的性能，一切有价值的都可以用无状态的卸载做到。

来源：同上。一类。存档 `L-72-ma-toe-msg01663.txt` 第 48 到 51 行。

> If a stateless solution exists, it is preferred purely on technical merits due to maintainability, invasiveness, and network stack feature preservation (netfilter, packet classification and scheduling, etc.)

意思是：如果有无状态的方案，纯从技术角度它更受偏爱，理由是可维护性、侵入性和保住协议栈的功能(netfilter、分类和调度等)。

来源：David S. Miller，Re: [PATCH] TCP Offload (TOE) - Chelsio，2005-08-20，https://www.mail-archive.com/netdev@vger.kernel.org/msg01753.html 。一类。存档 `L-76-ma-toe-msg01753.txt` 第 21 到 24 行。

LWN 2005-08-22 把反对理由归成清单：

> The performance benefits from TOE are minimal at best.

意思是：TOE 的性能好处至多是很小。

来源：Jonathan Corbet，Linux and TCP offload engines，2005-08-22，https://lwn.net/Articles/148697/ 。二类。存档 `L-70-lwn-toe-2005.txt` 第 68 行。

> There is essentially zero chance of a networking patch being merged over David's objections, so the TOE developers have an uphill road ahead of them.

意思是：网络补丁在 David 反对的情况下基本没有被合入的可能，TOE 开发者前面是一条上坡路。

来源：同上。二类。存档 `L-70-lwn-toe-2005.txt` 第 75 行。

"Linux 为什么不支持 TOE"的那页说明，经过：

- 页面作者：Jeff Garzik，2006-04-19 创建。

> I created a TOE (TCP Offload Engine) info page for Linux, on the linux-net wiki:

意思是：他在 linux-net 维基上建了一个 Linux 的 TOE(TCP 卸载引擎)说明页。

来源：Jeff Garzik，TOE info page，2006-04-19，https://www.mail-archive.com/netdev@vger.kernel.org/msg11054.html 。一类。存档 `L-80-ma-toe-info-msg11054.txt` 第 13 行。

- 最早的快照：web.archive.org 2006-06-12 抓到，页面写着最后修改 2006-04-20 22:04。

> This page was last modified 22:04, 20 April 2006.

意思是：这页最后修改于 2006 年 4 月 20 日 22:04。

来源：linux-net.osdl.org 的 TOE 页，web.archive.org 2006-06-12 快照，原始网址 http://linux-net.osdl.org/index.php/TOE 。一类(Garzik 写的页)。存档 `L-29-osdl-toe-2006.txt` 第 177 行。

- 2006 年版和 2017 年快照(`L-26`，页尾写"Last modified: 2016/07/19 01:22 (external edit)"，那是维基搬迁的时间，不是内容修改时间)的措辞有几处不同，例如 RFC 一节：

> Linux is the most RFC-compliant network stack available. TOE can only diminish this.

意思是：Linux 是最符合 RFC 的网络协议栈，TOE 只会削弱这一点。(2006 年版)

来源：同上。一类。存档 `L-29-osdl-toe-2006.txt` 第 85 行。

> Linux is the most RFC-compliant network stack available. TOE can at best equal this, and is more likely to diminish it.

意思是：Linux 是最符合 RFC 的网络协议栈，TOE 至多和它持平，更可能削弱。(2017 年快照版)

来源：Linux Foundation 维基 networking:toe 页，web.archive.org 2017-07-29 快照，原始网址 https://wiki.linuxfoundation.org/networking/toe 。一类。存档 `L-26-lf-toe-wiki-archive.txt` 第 129 行。

两个版本中间的每一次改动、谁改的，没有拿到(页面修订记录页没抓到)，见第 6 节。

那页的开头一句(2017 年版)说明了范围：

> This page describes the reasons why Linux engineers currently feel that full network stack offload (TCP Offload Engine, TOE) has little merit.

意思是：这一页描述 Linux 工程师目前为什么觉得把整个网络协议栈卸载(TOE)没有多大价值。

来源：同上。一类。存档 `L-26-lf-toe-wiki-archive.txt` 第 69 行。

(2006 年版同一句写成 "This page describes why the reasons why Linux engineers currently feel ..."，多了一个 "why"，见 `L-29` 第 11 行。)

这页共 14 条理由，标题见 `L-26` 第 73 到 86 行起的目录。按条列出(标题原文)：Security updates / Point-in-time solution / Different network behavior / Performance / Hardware-specific limits / Resource-based denial-of-service attacks / RFC compliance / Linux features / Requires vendor-specific tools / Poor user support / Short term kernel maintenance / Long term user support / Long term kernel maintenance / Eliminates global system view。

一条值得单独记的：

> A TOE net stack is closed source firmware. Linux engineers have no way to fix security issues that arise.

意思是：TOE 的协议栈是闭源固件，Linux 工程师没有办法修补其中出现的安全问题。

来源：Linux Foundation 维基 networking:toe 页，2017-07-29 快照。一类。存档 `L-26-lf-toe-wiki-archive.txt` 第 103 行。

> Each TOE NIC has a limited lifetime of usefulness, because system hardware rapidly catches up to TOE performance levels, and eventually exceeds TOE performance levels.

意思是：每块 TOE 网卡的有用寿命有限，因为系统硬件很快追上 TOE 的性能，最终超过它。

来源：同上。一类。存档 `L-26-lf-toe-wiki-archive.txt` 第 107 行。

(这一条与 LWN 2005 引述的 Garzik "100Mb/s TOE 现在比 Linux 协议栈还慢"一致，见 `L-70` 第 68 行。)

给第 3 篇文章用的一句话：OLS 2005 上 Neterion 的 Grossman 站在 TOE 的对面，说"无状态的卸载不会破坏 Linux 协议栈，也不会带来安全和支持问题"。

> Unlike TOE, stateless offloads do not break the Linux stack and do not introduce security and support issues.

意思是：不像 TOE，无状态的卸载不破坏 Linux 协议栈，也不引入安全和支持上的问题。

来源：Leonid Grossman，OLS 2005 摘要，https://git.gnumonks.org/cgit/laforge-slides/plain/2005/flow-accounting-ols2005/OLS2005/grossman/grossman-abstract.tex 。一类。存档 `L-84-ols2005-grossman-abstract.txt` 第 17 到 18 行。

#### (二) netchannels

2006 年 1 月 Van Jacobson 在 linux.conf.au 上讲，David Miller 在场；LWN 转述。

> The tool used to make this shift happen is the "net channel," intended to be a replacement for the socket buffers and queues used in the kernel now.

意思是：实现这种转移的工具是"网络通道"，打算取代内核现在用的 socket 缓冲区和队列。

来源：Jonathan Corbet，Van Jacobson's network channels，2006-02，https://lwn.net/Articles/169269/ 。二类。存档 `L-23-lwn-netchannels.txt` 第 104 行。

> The key to better networking scalability, says Van, is to get rid of locking and shared data as much as possible, and to make sure that as much processing work as possible is done on the CPU where the application is running.

意思是：Van 说，网络扩展性的关键是尽量去掉锁和共享数据，并且让尽可能多的处理在应用所在的 CPU 上做。

来源：同上。二类。存档 `L-23-lwn-netchannels.txt` 第 103 行。

Van 的数字(LWN 转述，表格没取全)：单 CPU 50%、双 CPU 77%，最终用户态通道降到约 25% 以下：

> On a single CPU system, processor utilization was 50%, of which 16% was in the socket code, 5% in the scheduler, and 1% in the application.

意思是：单 CPU 系统上处理器利用率 50%，其中 16% 在 socket 代码里，5% 在调度器，1% 在应用。

来源：同上。二类。存档 `L-23-lwn-netchannels.txt` 第 102 行。

Van 本人的幻灯片 PDF 没取到(连接被断开)，见第 6 节。

2006-04-20，Miller：

> Van fell off the face of the planet after giving his presentation and never published his code, only his slides.

意思是：Van 讲完以后就消失了，从没发布过他的代码，只有幻灯片。

来源：David S. Miller，Re: Van Jacobson's net channels and real-time，2006-04-20，https://lkml.iu.edu/hypermail/linux/kernel/0604.2/1153.html 。一类。存档 `L-31-miller-vj-netchannels-2006.txt` 第 20 到 21 行。

> don't expect major progress and don't expect anything beyond a simple channel to softint packet processing on receive any time soon.

意思是：别指望有大进展，短期内也别指望有比"接收时从通道到软中断的包处理"更多的东西。

来源：同上。一类。存档 `L-31-miller-vj-netchannels-2006.txt` 第 28 到 29 行。

2006-07-18 Alexey Kuznetsov 给 Evgeniy Polyakov(netchannel 的另一个实现作者)的回信：

> It is an amazing toy. But I see nothing, which could promote its status to practical. Exokernels used to do this thing for ages, and all the performance gains are compensated by overcomplicated classification engine, which has to remain in kernel and essentially to do the same work which routing/firewalling/socket hash tables do.

意思是：这是个惊人的玩具，但他看不出有什么能让它变得实用；外核系统早就做这种事，所有性能收益都被过于复杂的分类引擎抵消，而这个引擎必须留在内核里，本质上做的是路由、防火墙、socket 哈希表已经在做的事。

来源：Alexey Kuznetsov，Re: Netchannles: first stage has been completed. Further ideas.，2006-07-18，https://marc.info/?l=linux-netdev&m=115326375702621&w=2 。一类。存档 `L-33-marc-netchannels-115326375702621.txt` 第 71 到 75 行。

> Honestly, I do not see how this approach could improve performance even a little.

意思是：说实话，他看不出这个做法怎么能提高哪怕一点性能(这句针对的是 Polyakov 的实现，不是 Van 的幻灯片方案)。

来源：同上。一类。存档 `L-33-marc-netchannels-115326375702621.txt` 第 64 到 65 行。

LWN 2006-07-25 的总结，里面引了 Miller 的话：

> Don't get too excited about VJ netchannels, more and more roadblocks to their practicality are being found every day.... All the original costs of route, netfilter, TCP socket lookup all reappear as we make VJ netchannels fit all the rules of real practical systems, eliminating their gains entirely.

意思是：别对 Van Jacobson 的 netchannels 太兴奋，每天都在发现新的障碍；为了让它符合真实系统的所有规则，路由、netfilter、TCP socket 查找这些原来的开销全部回来，收益被完全抵消。

来源：Jonathan Corbet，Reconsidering network channels，2006-07-25，https://lwn.net/Articles/192767/ ，转引 David Miller。二类(Miller 原话的出处这次没找到：LWN 评论说是他 2006-07 的博客，博客页面没取到)。存档 `L-24-lwn-netchannels-later.txt` 第 48 行。

LWN 紧接着说网卡硬件分类可以拿到其中的好处：

> In particular, an increasing number of devices can perform simple packet classification and (via targeted interrupts) direct packets to the CPU where the destination application is running.

意思是：特别是越来越多的设备能做简单的包分类，并通过定向中断把包送到目标应用所在的 CPU。

来源：同上。二类(LWN 作者的判断)。存档 `L-24-lwn-netchannels-later.txt` 第 55 行。

#### (三) 在每个驱动里拆大包

见 2.3(二)里 Herbert 的话：理想做法是每个驱动自己拆，因为要改所有驱动，改成在进驱动发送函数之前拆。

#### (四) LRO

见 2.3(三)(四)。LRO 被 GRO 取代，最后的库在 2016 年删除。

#### (五) RFS 的简单版本

见 2.3(五)，引文已给。LWN 2010-04 的转述 `L-61` 也写了 Herbert 说这是"non-starter"。

> For RFS, that was considered to be a "non-starter", Herbert said, so a different approach was required.

意思是：对 RFS 来说，这被认为是"行不通的"，Herbert 说，所以需要另一种办法。

来源：Jake Edge，Receive flow steering，2010-04-07，https://lwn.net/Articles/382428/ 。二类。存档 `L-61-lwn-rfs-2010.txt` 第 54 行。

#### (六) 一个 CPU 做完所有收包

这是 RPS 之前的状态，见 `L-64` 的问题陈述。

### 2.5 留下什么遗憾

结论：TSO 一开始就有突发过大的抱怨(2013 年才修)；LRO 弄坏转发、网桥、卫星链路，GRO 因此故意做得更严；RPS 增加每包开销，作者自己警告轻负载下可能变差；BIG TCP 默认关着，因为会弄坏假设 TCP 头位置的程序。

TSO 突发：

> having big TSO packets makes little sense for low rates, as it tends to create micro bursts on the network, and general consensus is to reduce the buffering amount.

意思是：低速时用大 TSO 包没有意义，会在网络上造成微突发，而大家的共识是减少缓冲。

来源：Eric Dumazet，tcp: TSO packets automatic sizing，提交 95bd09eb2750，2013-08-27，https://github.com/torvalds/linux/commit/95bd09eb27507691520d39ee1044d6ad831c1168 。一类。存档 `L-11-tso-autosize.txt` 第 18 到 19 行。

另外：

> One part of the problem is that tcp_tso_should_defer() uses an heuristic relying on upcoming ACKS instead of a timer

意思是：问题的一部分是 `tcp_tso_should_defer()` 用的启发式依赖后面会来的 ACK，而不是用定时器。

来源：同上。一类。存档 `L-11-tso-autosize.txt` 第 17 到 18 行。

LRO 破坏：

> LRO can totally break satellite-based connections, where some very strange header tricks are done by providers to make the whole thing work.

意思是：LRO 可能彻底弄坏基于卫星的连接，那里运营商用了一些很奇怪的包头手法才让整个东西工作。

来源：Jonathan Corbet，JLS2009: Generic receive offload，2009-10-27，https://lwn.net/Articles/358910/ 。二类(转述 Herbert Xu)。存档 `L-63-lwn-gro-guess.txt` 第 56 行。

GRO 的代价：合并条件比 LRO 严。

> For the moment, GRO is actually more stringent than LRO, meaning that the set of packets that it merges is strictless less than LRO.

意思是：目前 GRO 比 LRO 更严格，也就是它合并的包集合严格地比 LRO 的小(原文 "strictless less" 是笔误)。

来源：Herbert Xu，[0/8] net: Generic Receive Offload，2008-12-12，https://lists.openwall.net/netdev/2008/12/12/20 。一类。存档 `L-54-gro-cover-letter-2008.txt` 第 30 到 31 行。

RPS 开销(已在 2.3(五)引过)。

BIG TCP 默认关(已在 2.3(七)引过)。LWN 2022 还提到另一个遗憾：`sk_buff` 能装的分片数 17 个不够，要提到 45，而许多驱动里写死了分片数假设。

> Current kernels limit the number of fragments stored in an SKB to 17, which is sufficient to store a 64KB packet in single-page chunks.

意思是：当前内核把一个 SKB 里存的分片数限制为 17 个，用单页分片刚好装下 64KB 的包。

来源：Jonathan Corbet，Going big with TCP packets，2022-02-14，https://lwn.net/Articles/884104/ 。二类。存档 `L-62-lwn-bigtcp-2022.txt` 第 55 行。(这是补丁系列评审时的状况；合入说明里写 v2 "Removed the MAX_SKB_FRAGS change, this belongs to a different series"，见 `L-37` 末尾，也就是分片数那一块没有放进 BIG TCP 的系列里。)

## 3 外面的源头

- RSS：微软 WinHEC 2004 版文档，2004-04-14，标明是 NDIS 6.0 的新技术。只有抄件，一类原文的官方地址没取到。更早的出处(比如 Intel 或别的厂商更早的多队列做法)这次没有查。
- Toeplitz 哈希：该微软文档目录里有 "Toeplitz Hash Function Specification" 一节，见 `L-56` 的目录；RPS 提交说明里也提 "the Toeplitz hash"。
- LRO：OLS 2005 的 Neterion(Leonid Grossman)，一类(作者摘要)。
- TOE：Alacritech 的专利被 LWN 2005 提到(`L-70` 第 70 行)，这是 LWN 的转述，二类。
- 超大包(jumbogram)：RFC 2675(1999)，LWN 提到；RFC 原文这次没打开，写"没查到"。

## 4 线索核对

| 线索编号 | 线索说的 | 结果 | 凭据 |
|---|---|---|---|
| L1 | TSO 是 2.5.33(2002)前后进来的 | 对。三个提交作者日期 2002-08-28，作者 Alexey Kuznetsov，都在 v2.5.33 之内、不在 v2.5.32 之内；v2.5.33 标签日期 2002-08-31；Feldman 2002-09-02 的邮件写 "enabled in 2.5.33" | L-01；L-02；L-03；L-89；L-51 |
| L2 | GSO：Herbert Xu，2.6.18(2006) | 对。提交 2006-06-22，v2.6.18-rc1 之内，2.6.18 发布 2006-09-19；0/5 封面信 2006-06-20 | L-05；L-69；L-89 |
| L3a | LRO 是 2.6.24(2007) | 对，但作者不是 Herbert Xu：Jan-Bernd Themann(IBM)，作者日期 2007-08-08，提交日期 2007-10-10，v2.6.24-rc1 之内 | L-06；L-89 |
| L3b | GRO 是 Herbert Xu，2.6.29(2009) | 对。提交 2008-12-15，v2.6.29-rc1 之内，2.6.29 发布 2009-03-23 | L-07；L-89 |
| L4a | RPS / RFS：Tom Herbert(Google)，2.6.35(2010)，提交说明里有测试数字 | 对。RPS 2010-03-16、RFS 2010-04-16，都在 v2.6.35-rc1 之内；提交说明里有 e1000e / forcedeth / bnx2x 的数字，见 2.2；RPS 的第一封信是 2009-04-08(比合入早约 11 个月) | L-08；L-09；L-64；L-89 |
| L4b | XPS 是 2.6.38 | 对。提交 2010-11-21，v2.6.38-rc1 之内；作者 Tom Herbert | L-10；L-89 |
| L5 | RSS 出自微软 2004 年前后的文档 | 部分查到：微软 WinHEC 2004 版文档(2004-04-14)说 RSS 是 NDIS 6.0 的新技术。只有抄件。有没有更早的出处没查 | L-56 第 86 行起 |
| L6 | Linux 基金会网站上有过一页说明为什么不支持 TOE | 对，而且找到了作者和年份：Jeff Garzik，2006-04-19 建在 linux-net 维基(osdl)上，后来搬到 Linux Foundation。2006-06 的快照和 2017 的快照措辞有差别 | L-80；L-81；L-29；L-26 |
| L7a | TSO 自动定大小是 3.12 | 对。提交 2013-08-27，Eric Dumazet，v3.12-rc1 之内，3.12 发布 2013-11-03 | L-11；L-89 |
| L7b | BIG TCP 是 5.19 | IPv6 对：v5.19-rc1 之内，5.19 发布 2022-07-31；IPv4 的 BIG TCP 是 6.3(2023-01-28，Xin Long)。作者：Eric Dumazet 和 Coco Li(LWN 说)；`gso_max_size` 放开 64K 的提交是 Alexander Duyck | L-37；L-12；L-87；L-89；L-62 |

## 5 回填前面文章的待核项

附录没有点名 L 的待核项。第三篇 §15 的两个说法顺带核了：

- "每个包往上走一遍要查表、拿锁、过 IP 和 TCP 的检查，与包里有多少字节无关"：LWN 2022 写的是"每个包都有显著的固定开销"，`L-62` 里 "There is a significant fixed overhead associated with every packet transiting a system."，但没有逐项列"查表、拿锁"。所以那一句的具体内容(查表、拿锁)没有对应的一类资料，可以保留为作者自己的解释，不要写成"某某说"。
- "多队列网卡在硬件里做了同样的事，按四个数分到不同队列"：内核文档 `L-25` 说 RSS 的过滤规则"通常是对网络层或传输层包头的哈希，例如对 IP 地址和 TCP 端口的四元组哈希"(第 131 行)，对得上。

## 6 没查到的

1. TSO 之前别的系统(如 Windows、网卡厂商)怎么做，没有打开原始资料。
2. Kuznetsov 2002 年三个 TSO 提交没有说明正文，他为什么这样设计，没有当事人原话。Feldman 的邮件里只有功能和数字。Kuznetsov 对 Feldman 邮件的回信(目录页写有 "kuznet@ms2.inr.ac.ru: Re: TCP Segmentation Offloading (TSO)")没有逐封打开。
3. 2.4.0-test12-pre3 里 `NETIF_F_*` 标志的作者：linux-old 没有作者字段，提交说明只有"David Miller: Sparc and net update"。
4. BK 导入 `v2.4.2.2 -> v2.4.2.3` 和 `v2.4.3.2 -> v2.4.3.3` 对应的正式发布版本号和日期没有对上。这两个提交的日期(2002-02-04)是导入日期，不能用。
5. Van Jacobson 2006 年的幻灯片 PDF 没取到(连接被重置)。David Miller 当时的博客原文(LWN 里引的 "Don't get too excited ...")没取到，只有 LWN 转引。
6. 2006 到 2017 年之间 TOE 那页的逐次修改记录没取到(wayback 对修订历史页没有快照，维基修订页只显示 2016 的搬迁修改)。
7. RFC 2675 原文没打开。
8. s2io 驱动自己的 LRO 在主线里存在过一段(LWN 评论里有人这样说，没有核对)。
9. 第一批用 RSS 的 Linux 驱动(哪个驱动、哪一年)没查。内核核心的多队列接口是 2.6.23(`L-39`)，但那是发送方向的 `queue_mapping`。接收方向的多队列在 Linux 里怎么来的，没有找到一类资料。
10. 1.3.7 到 1.3.61 之间 `ip_summed` 的作者没有；linux-old 没有作者字段。1.3.61 里 `CHECKSUM_HW` 的第一个设置者(哪个驱动)没查。
11. LRO 为什么 Herbert Xu 觉得有缺陷：一类资料只有 GRO 封面信(需要重新切开才能转发)；"合并一切 / 卫星"那两句在 LWN 里，是转述。

## 7 和常见说法不一样的

1. 常见说法把 GRO、LRO 都归到 Herbert Xu。LRO 的通用实现是 IBM 的 Jan-Bernd Themann(2007)，Herbert Xu 做的是 GRO(2008)，并且他 2009 年的演讲认为 LRO 有缺陷。
2. 常见说法 TSO 是 Intel 做的。提交作者是 Kuznetsov；Intel 的 Chris Leech 提供了 e1000 部分和"一个协议栈原型"，Feldman 的邮件把 Kuznetsov 的名字放在 TSO 打通协议栈的位置上(见 2.3(一))。
3. TOE 那页：附录写"Linux 基金会的网站上有过一页"。实际是 Jeff Garzik 2006-04-19 建在 linux-net(OSDL)维基；Linux Foundation 是后来搬过去的。2017 年快照页尾的 "Last modified 2016/07/19" 是维基系统迁移时的编辑，不是内容修改时间。
4. BK 导入提交的日期 2002-02-04 是假的，不要用它当 2.4.x 的发布日期。
5. 第一版 TOE 页的措辞比后来的软：2006 年是 "TOE can only diminish this"，后来是 "can at best equal this, and is more likely to diminish it"。
6. LWN 2009-11 文章里的 RPS 数字(tg3 90K 到 285K)是第三版信里的，合入的提交说明里换成了 e1000e 108K 到 311K，两组数字不同，不能混着写。

## 8 给别的零件的线索

- 零件 D(入口、NAPI)：Herbert 说 GRO 在 NAPI 轮询时做，不需要额外等待代码，见 `L-63`；GRO 的保留链表在 `napi_struct` 里，每轮 `napi_complete` 放出，见 `L-07`。写 NAPI 时可以引。
- 零件 D：RPS 用 IPI 在 CPU 之间触发收包软中断、把包放到对方 CPU 的 backlog 队列，见 `L-08`。
- 零件 E：RFS / RPS 里"每个 CPU 的 backlog 队列"，见 `L-09` 的 "queue head counter" 说明。
- 零件 C(`sk_buff`)：`skb_shared_info` 里的 `tso_size`、`tso_segs`(2002，`L-41`)；BIG TCP 时分片数 17 提到 45 的讨论(`L-62`)；2002 年的 `frag_list`/`frags` 已经在 `skb_shared_info` 里(`L-41`)。
- 零件 H / G(拥塞与定时)：TSO 自动定大小引入 `sk_pacing_rate` 并为后来的 FQ 调度器做铺垫(`L-11` 原文 "A follow-up patch will provide a new packet scheduler (FQ), using sk_pacing_rate as an input")。
- 零件 B(找连接)：RFS 提交里用连接的 `rxhash` 存在 socket 结构里，`L-09`。

## 9 存档清单

| 存档文件名 | 网址 | 是什么 | 类 |
|---|---|---|---|
| L-01-tso-core-2002.txt | git.kernel.org tglx/history 提交 80223d5186 | TSO 核心结构提交(无正文) | 一类 |
| L-02-tso-e1000-2002.txt | 同上 d35cb51f90 | e1000 TSO 提交 | 一类 |
| L-03-tso-tcp-2002.txt | 同上 fe4f70cf71 | TCP TSO 提交 | 一类 |
| L-04-tg3-tso-disabled-2002.txt | 同上 8188258cca | tg3 TSO 仍关 | 一类 |
| L-05-gso-herbert.txt | github torvalds/linux f6a78bfcb141 | GSO 提交 | 一类 |
| L-06-lro-themann.txt | 同上 71c87e0cedca | 通用 LRO 提交 | 一类 |
| L-07-gro-herbert.txt | 同上 d565b0a1a9b6 | GRO 提交 | 一类 |
| L-08-rps-commit.txt | 同上 0a9627f2649a | RPS 提交 | 一类 |
| L-09-rfs-commit.txt | 同上 fec5e652e58f | RFS 提交 | 一类 |
| L-10-xps-commit.txt | 同上 1d24eb4815d1 | XPS 提交 | 一类 |
| L-11-tso-autosize.txt | 同上 95bd09eb2750 | TSO 自动定大小 | 一类 |
| L-12-bigtcp-gso-max.txt | 同上 7c4e983c4f3c | gso_max_size 放开 | 一类 |
| L-21-garzik-toe-2003.txt | lkml.iu.edu 0307.1/2086 | 2003 Garzik 对 TOE 的回答(被引用页) | 一类 |
| L-23-lwn-netchannels.txt | lwn.net/Articles/169269 | LWN 讲 Van Jacobson 的通道 | 二类 |
| L-24-lwn-netchannels-later.txt | lwn.net/Articles/192767 | LWN 重新考虑通道 | 二类 |
| L-25-kernel-doc-scaling.txt | kernel.org/doc 的 scaling 页 | RSS/RPS/RFS/XPS 内核文档(当前版) | 一类 |
| L-26-lf-toe-wiki-archive.txt | web.archive.org 2017 快照，原址 wiki.linuxfoundation.org/networking/toe | TOE 说明页(2017 快照) | 一类 |
| L-29-osdl-toe-2006.txt | web.archive.org 2006-06-12 快照，原址 linux-net.osdl.org/index.php/TOE | TOE 说明页(2006 快照) | 一类 |
| L-31-miller-vj-netchannels-2006.txt | lkml.iu.edu 0604.2/1153 | Miller 谈 Van 的 netchannels | 一类 |
| L-33-marc-netchannels-115326375702621.txt | marc.info linux-netdev m=115326375702621 | Kuznetsov 批评 netchannels | 一类 |
| L-36-lro-disable-forwarding.txt | github 0187bdfb0567 | 转发时禁用 LRO | 一类 |
| L-37-bigtcp-merge.txt | github 7fa2e481ff2f | BIG TCP 合并说明(含测试) | 一类 |
| L-39-multiqueue-api.txt | github f25f4e44808f | 多队列接口 | 一类 |
| L-40-netdevice-features-tso-2002.txt | tglx/history 的 netdevice.h 片段 | 2002 年设备特性位 | 一类 |
| L-41-skbuff-tso-size-2002.txt | 同上 skbuff.h 片段 | 2002 年 tso_size | 一类 |
| L-42-tcp-mss-large-2002.txt | 同上 tcp.h 片段 | 2002 年取大 MSS | 一类 |
| L-43-netdevice-features-2.4.0.txt | cdn.kernel.org 2.4.0 压缩包#include/linux/netdevice.h | 2.4.0 的设备特性位 | 一类 |
| L-44-skbuff-checksum-2.4.0.txt | 同上 skbuff.h | 2.4.0 的校验和取值 | 一类 |
| L-45-skbuff-ip-summed-1.3.7.txt | cdn.kernel.org 1.3.7 压缩包#include/linux/skbuff.h | 1.3.7 的 ip_summed | 一类 |
| L-46-skbuff-checksum-1.3.61.txt | 1.3.61 压缩包 skbuff.h | 1.3.61 的三个取值 | 一类 |
| L-47-tcp-rx-csum-1.3.61.txt | 1.3.61 压缩包 net/ipv4/tcp.c | 1.3.61 TCP 收包用设备校验和 | 一类 |
| L-48-v2.4.3.3-zerocopy-import.txt | tglx/history 1a0153507f | BK 导入含 zerocopy | 一类 |
| L-49-v2.4.2.3-3c59x-import.txt | tglx/history b56566c61e | BK 导入含 3c59x | 一类 |
| L-50-3c59x-sg-csum-flags.txt | tglx/history 的 3c59x.c 片段 | 3c59x 打开 SG 和 IP_CSUM | 一类 |
| L-51-feldman-tso-announce-2002.txt | lkml.iu.edu 0209.0/0265 | Feldman 宣布 TSO 和数字 | 一类 |
| L-52-miller-reply-tso-2002.txt | lkml.iu.edu 0209.0/0317 | Miller 的回信 | 一类 |
| L-53-lwn-tso-2002.txt | lwn.net/Articles/9129 | LWN 转载 Feldman 邮件 | 二类 |
| L-54-gro-cover-letter-2008.txt | lists.openwall.net/netdev/2008/12/12/20 | GRO 封面信 | 一类 |
| L-56-ms-rss-copy.txt | studfile.net/preview/12334519 | 微软 WinHEC 2004 RSS 文档的抄件 | 三类(抄件) |
| L-57-kernel-doc-segmentation-offloads.txt | docs.kernel.org segmentation-offloads | 分段卸载内核文档(当前版) | 一类 |
| L-60-lwn-rps-2009.txt | lwn.net/Articles/362339 | LWN 讲 RPS | 二类 |
| L-61-lwn-rfs-2010.txt | lwn.net/Articles/382428 | LWN 讲 RFS | 二类 |
| L-62-lwn-bigtcp-2022.txt | lwn.net/Articles/884104 | LWN 讲 BIG TCP | 二类 |
| L-63-lwn-gro-guess.txt | lwn.net/Articles/358910 | LWN 讲 Herbert Xu 的 GRO 演讲 | 二类 |
| L-64-rps-first-post-2009-04.txt | lists.openwall.net/netdev/2009/04/08/76 | RPS 第一封信 | 一类 |
| L-65-rps-v3-2009-11.txt | lists.openwall.net/netdev/2009/11/11/58 | RPS 第三版封面信 | 一类 |
| L-66-lro-rfc-2007.txt | lkml.iu.edu 0707.1/1574 | 通用 LRO 的 RFC 封面信 | 一类 |
| L-67-lwn-lro-2007.txt | lwn.net/Articles/243949 | LWN 讲通用 LRO | 二类 |
| L-69-gso-cover-2006.txt | mail-archive.com netdev msg14267 | GSO 封面信 | 一类 |
| L-70-lwn-toe-2005.txt | lwn.net/Articles/148697 | LWN 讲 TOE 补丁 | 二类 |
| L-71-ma-toe-msg01414.txt | mail-archive.com netdev msg01414 | Miller 谈 TOE 2005-08-12 | 一类 |
| L-72-ma-toe-msg01663.txt | 同上 msg01663 | Miller 谈 TOE 2005-08-18 | 一类 |
| L-76-ma-toe-msg01753.txt | 同上 msg01753 | Miller 谈无状态卸载优先 2005-08-20 | 一类 |
| L-80-ma-toe-info-msg11054.txt | 同上 msg11054 | Garzik 建 TOE 页 | 一类 |
| L-81-ma-toe-info-msg11063.txt | 同上 msg11063 | Hemminger 回复 | 一类 |
| L-82-ma-toe-info-msg11067.txt | 同上 msg11067 | Grossman 回复 | 一类 |
| L-83-eth-copy-and-sum-1.3.7.txt | 1.3.7 压缩包 net/ethernet/eth.c | 拷贝时求校验和 | 一类 |
| L-84-ols2005-grossman-abstract.txt | git.gnumonks.org laforge-slides | OLS 2005 Grossman 摘要 | 一类 |
| L-85-inet-lro-removed-2016.txt | github 7bbf3cae65b6 | 删除 inet_lro | 一类 |
| L-86-cxgb3-lro-to-gro.txt | github 7be2df451fa9 | cxgb3 改用 GRO | 一类 |
| L-87-bigtcp-ipv4.txt | github b1a78b9b9886 | IPv4 BIG TCP | 一类 |
| L-89-version-proofs.txt | github.com/torvalds/linux/tags | 本地仓库命令输出：describe、标签日期、压缩包日期 | 一类(命令结果) |
