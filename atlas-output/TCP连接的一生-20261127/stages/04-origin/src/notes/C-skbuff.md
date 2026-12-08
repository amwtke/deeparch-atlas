# 零件 C：sk_buff(包的容器) 的来历（调研记录）

范围：装一个包的结构 struct sk_buff。三个内核历史仓库在下面叫 linux-old、linux-bk、linux-git。版本日期用 `Y-versions.tsv`，下面标"压缩包日期"的是 kernel.org 目录页上的日期。本记录里的"字节数"如果不是引文里原有的，就是我自己用编译器算的(见第 2.1 节的方法说明和存档 `C-20-size-calc.txt`)，只是估算。

## 1 时间表

| 时间 | 内核版本 | 谁 | 改了什么 | 凭据(存档文件名 + 行号) |
|---|---|---|---|---|
| 1992-09-29 | 0.98 | 没查到(linux-old 没有作者；Cox 1996 说最初的网络实现是 Ross Biro 的) | struct sk_buff 已经存在，19 个左右成员，数据紧跟在结构后面(同一次 malloc)，没有 head/data/tail/end，没有 cb | C-01 第 9 行；C-02 第 25 行；C-16 第 63 行；C-20 第 7 行 |
| 1994-03-14 | 1.0 | Alan Cox(文件头改动记录) | 加了分片链表(想法来自 Donald Becker)、users 计数；结构最后是长度 0 的 data 数组；约 31 个成员 | C-03 第 21 行；C-03 第 83 行 |
| 1994 年中 | 1.1.4 到 1.1.20 | 没查到 | skb_clone 在 1.1.4 第一次出现；1.1.20 的待做清单里写着"加进新的 sk_buff skb_push() 代码" | C-17 第 10 行；C-04 第 65 行 |
| 1995-06-30 | 1.3.6 | Alan Cox | "改了缓冲区格式"：第一次有 head/data/tail/end 四个指针和 skb_put / skb_push / skb_pull / skb_reserve / skb_headroom；结构放到内存块末尾；dev_alloc_skb 留 16 字节前部空位 | C-07 第 15 行；C-07 第 76 行；C-07 第 104 行；C-06 第 82 行；C-17 第 14 行 |
| 1995-09-27 | 1.3.30 | 没查到 | 结构里出现 16 字节的 proto_priv，给各层放私有数据 | C-17 第 34 行；C-08 第 92 行 |
| 1996-06-09 | 2.0.0 | 没查到 | 约 41 个成员，i386 上约 144 字节；仍把结构放在内存块末尾；TCP 的 seq / end_seq / ack_seq 直接是结构成员 | C-08 第 6 行；C-29 第 47 行；C-20 第 10 行 |
| 1996-12-12 | 2.1.15 | 没查到 | proto_priv[16] 变成 cb[32] | C-09 第 80 行 |
| 1998-01-21 | 2.1.80 | 没查到 | 64 位(alpha、sparc64)加 IPv6 时 cb 是 48 字节，其余仍 32 字节 | C-10 第 63 行 |
| 1998-03-26 | 2.1.91(pre1 起) | 没查到(linux-old 无作者) | 结构头改用专用 slab 缓存分配，数据区另外 kmalloc，引用计数放数据区末尾；第一次出现 tcp_skb_cb(flags、sacked、urg_ptr)；文件头记 Andi Kleen"改成 slab" | C-17 第 49 行；C-17 第 43 行；C-13 第 16 行；C-21 第 25 行；C-42 第 19 行 |
| 1998 年上半年 | 2.1.92pre2 到 2.2.0 之间 | 没查到 | cb 不再分平台，到 2.2.0 一律 48 字节(2.1.92pre2 时 cb[32] 一行有过改动，具体哪一版去掉的这次没有存档) | C-17 第 38 行；C-11 第 82 行 |
| 1999-01-25 | 2.2.0 | 没查到 | tcp_skb_cb 加上 seq、end_seq、when 和给收包用的 header 联合；注释写明 32 位机 36 字节、64 位机 40 字节 | C-14 第 14 行 |
| 2000-09-02 到 2001-01-07 | 2.4 开发期 | Ingo Molnar(TUX)、David Miller | 零拷贝框架先出现在 TUX 补丁，再有 Miller 的独立补丁 | C-44 第 46 行；C-43 第 19 行 |
| 2001-01-04 | 2.4.0 | 没查到 | cb[48] 有了正式注释"每一层都可以用"；约 45 个成员，i386 约 140 字节；还没有 skb_shared_info | C-12 第 106 行；C-20 第 12 行；C-17 第 51 行 |
| 2001 年 4 月中旬 | 2.4.4-pre3(BK 导入 v2.4.3.3) | David Miller(Linus 的说明里写) | 第一次有 skb_shared_info：frags[6]、nr_frags、frag_list、dataref；结构加 data_len | C-41 第 110 行；C-15 第 8 行；L-48 第 16 行 |
| 2002-08-28 | 2.5.33 | Alexey Kuznetsov | skb_shared_info 加 tso_size、tso_segs | L-41 第 14 行 |
| 2003-12-17 | 2.6.0 | 没查到 | i386 约 152 字节；有 sec_path、real_dev、list；truesize、users、head/data/tail/end 放在结构最后 | C-46 第 128 行；C-20 第 14 行 |
| 2004-07-29 | 2.6.8(BK 提交，进 2.6.8) | David Miller | cb 从 48 减到 40 字节，64 位上 sk_buff 到 256 字节 | C-24 第 11 行 |
| 2005-07 到 2005-08 | 2.6.13、2.6.14 | Thomas Graf、Harald Welte、Patrick McHardy、David Miller | 一串"省空间"：删 security 字段、位域合并、netfilter 字段、时间戳、list、real_dev | C-27 第 13 行；C-28 第 13 行；其余几项只见提交标题，没有存档 |
| 2005-08-17 | 2.6.14 | David Miller | 一次分配两个 sk_buff(fclone) | C-26 第 11 行 |
| 2006-01-06 | 2.6.16 | Patrick McHardy | cb 又从 40 加回 48 字节 | C-25 第 22 行 |
| 2007-04 | 2.6.22 | Arnaldo Carvalho de Melo | mac/network/transport 头位置和 tail 改成偏移；64 位上 256 字节、4 个缓存行 | C-31 第 13 行；C-32 第 15 行 |
| 2013-05-23 | 3.11 | Simon Horman | inner_*_headers 改 16 位偏移，0xd0 到 0xc0 字节 | C-35 第 16 行 |
| 2014-09-28 | 3.18 | Eric Dumazet | 重排字段让 __copy_skb_header 能一次 memcpy，大小不变 | C-33 第 31 行 |
| 2016-09-07 | 4.9 | Yaogong Wang、Eric Dumazet | 乱序队列改红黑树 | C-36 第 11 行 |
| 2017-10-05 | 4.15 | Eric Dumazet | 重发队列改红黑树 | C-37 第 11 行 |
| 2018-12-18 | 5.0 | Florian Westphal | skb->sp 改成按需分配的扩展，sk_buff 小 8 字节 | C-34 第 14 行 |
| 2026-04-12 | 7.0 | — | 约 87 条声明，cb[48] 8 字节对齐，tail/end 是偏移；MAX_SKB_FRAGS 默认 17 | C-38 第 38 行；L-62 第 55 行 |

## 2 五个问题

### 2.1 原来是什么样

结论：0.98 的 sk_buff 是一个 19 个左右成员的小结构，数据就放在它后面同一块内存里，没有"四个指针"，没有给各层的私有空间。1.3.6(1995-06-30)由 Alan Cox 改了"缓冲区格式"，才有 head/data/tail/end 和前面预留空间的做法。

先说各版本的结构对照。字段数是我数结构定义里的声明条数(位域和逗号连起来的算一条，联合里的每个成员算一条，条件编译的全部算)，只是大致数。字节数是我自己编译算的，方法是：把各版本的结构文本放进编译器，指针类成员换成同尺寸的占位类型，所有 CONFIG 选项关闭，目标分别是 i386 和 x86_64；所以不含可选字段，只能当参考(存档 `C-20-size-calc.txt`)。

| 版本 | 字段数(大致) | i386 / x86_64 字节 | 数据放在哪 | head/data/tail/end | 给各层的私有空间 |
|---|---|---|---|---|---|
| 0.98 | 19 | 52 / 104 | 紧跟在结构后面，同一次 malloc | 没有 | 没有 |
| 1.0 | 31 | 84 / 160 | 紧跟在结构后面，同一次 kmalloc；结构最后是 data[0] | 没有 | 没有 |
| 1.3.6 | 28 | 88 / 160 | 同一块内存，结构放在块末尾 | 有，四个都是指针 | proto_priv 还没有(1.3.30 才有) |
| 2.0.0 | 41 | 144 / 232 | 同一块内存，结构放在块末尾 | 有 | proto_priv[16]，另外 TCP 序号在结构里 |
| 2.2.0 | 46 | 144 / 208 | 结构头在 slab，数据区另外 kmalloc，末尾多一个计数器 | 有 | cb[48] |
| 2.4.0 | 45 | 140 / 208 | 同 2.2.0 | 有 | cb[48]，有"每层都可以用"的注释 |
| 2.4.4-pre3 | 45 | 144 / 208 | 线性数据区加上"页数据"：frags 数组放在数据区末尾的 skb_shared_info 里 | 有 | cb[48] |
| 2.6.0 | 40 | 152 / 224 | 同上，tso_size / tso_segs 已在 skb_shared_info | 有，放在结构最后 | cb[48] |
| 7.0 | 约 87 | 没算(选项太多) | 同上；frags 默认最多 17 个 | head/data 是指针，tail/end 是偏移 | cb[48]，8 字节对齐 |

注：2.0.0 的 x86_64 数字是把 long 当 8 字节算的，当年没有这样的机器，只是为了和后面的版本放在一起比；2.6.0 的数字不含 netfilter、流量控制等选项。2.6.0 之后 David Miller 2004 年说 64 位上 sk_buff 是 256 字节(含选项)，见 2.3 节。

0.98 的结构：

> struct sk_buff
> {
>   struct sk_buff *next;
>   struct sk_buff *prev;
>   struct sk_buff *link3;
>   volatile struct sock *sk;
>   unsigned long when; /* used to compute rtt's. */
>   struct device *dev;
>   void *mem_addr;
>   union
>     {
>        struct tcp_header *th;
>        struct enet_header *eth;
>        struct ip_header *iph;
>        struct udp_header *uh;
>        struct arp *arp;
>        unsigned char *raw;
>        unsigned long seq;
>     } h;
>   unsigned long mem_len;
>   unsigned long len;
>   unsigned long saddr;
>   unsigned long daddr;
>   unsigned long acked:1,used:1,free:1,arp:1, urg_used:1, lock:1;

意思是：0.98 的 struct sk_buff 全部成员：三个链表指针、所属 socket、发送时间、网卡、一个指向内存块起点的指针 mem_addr、一个指向各层头的联合 h、内存块长度 mem_len、数据长度 len、源和目的地址、一组位标志。没有 head / data / tail / end，没有 cb。

来源：Linux 0.98 源码 net/tcp/sock.h，1992-09-29(提交标题自带日期)，https://cdn.kernel.org/pub/linux/kernel/Historic/linux-0.98.tar.gz#net/tcp/sock.h 。一类。存档 `C-01-v098-skb-struct.txt` 第 9 到 32 行。

收一个包时只分配一次内存，大小是结构加数据：

> 	skb = malloc (sizeof (*skb) + len);
> 	skb->mem_len = sizeof (*skb) + len;
> 	skb->mem_addr = skb;

意思是：0.98 里收一个包：一次 malloc，大小是结构本身加上数据长度，结构在前、数据紧跟其后；mem_len 记整块的大小，mem_addr 指向块的起点(也就是结构自己)。

来源：Linux 0.98 源码 net/tcp/dev.c，1992-09-29(提交标题自带日期)，https://cdn.kernel.org/pub/linux/kernel/Historic/linux-0.98.tar.gz#net/tcp/dev.c 。一类。存档 `C-02-v098-dev-alloc.txt` 第 25 到 27 行。

1.0 同样是一次分配(alloc_skb 里只有一次 kmalloc，`C-05 第 26 行`)，结构的最后一个成员是长度为 0 的 data 数组：

>   unsigned char			data[0];

意思是：1.0 的结构最后一个成员是长度为 0 的 data 数组：数据就在结构后面，同一块内存里。

来源：Linux 1.0 源码 net/inet/skbuff.h，1994-03-14，https://cdn.kernel.org/pub/linux/kernel/v1.0/linux-1.0.tar.gz#net/inet/skbuff.h 。一类。存档 `C-03-v10-skbuff-h.txt` 第 83 行。

1.0 里已经有"分片链表"fraglist(这是 IP 分片用的，不是后来的页分块)，文件头里 Alan Cox 的记录写着：

>  *		Alan Cox		:	Fraglist support (idea by Donald Becker)
>  *		Alan Cox		:	'users' counter. Combines with datagram changes to avoid skb_peek_copy
>  *						being used.

意思是：1.0 的 skbuff.h 文件头里 Alan Cox 的两条改动记录：加了"分片链表"(想法来自 Donald Becker)，加了 users 计数器。

来源：Linux 1.0 源码 net/inet/skbuff.h，1994-03-14(Linus 发布帖日期)，https://cdn.kernel.org/pub/linux/kernel/v1.0/linux-1.0.tar.gz#net/inet/skbuff.h 。一类。存档 `C-03-v10-skbuff-h.txt` 第 21 到 23 行。

1.1.20 的待做清单里已经写着要做 skb_push：

> o	Include new sk_buff skb_push() code and move toward using it.

意思是：1.1.20 附带的网络说明里，"待做"一栏有一条：加进新的 sk_buff skb_push() 代码，并逐步改用它。

来源：Linux 1.1.20 源码 net/inet/README(网络补丁 snapshot 015 的改动清单，文件里没有署名)，1994 年中(这一版压缩包日期没查到)，https://cdn.kernel.org/pub/linux/kernel/v1.1/linux-1.1.20.tar.gz#net/inet/README 。一类。存档 `C-04-v1120-net-readme.txt` 第 65 行。

1.3.6 是转折点。文件头改动记录：

>  *		Alan Cox	:	Changed buffer format.

意思是：1.3.6 的 skbuff.c 文件头改动记录里，Alan Cox 一行：改了缓冲区格式。

来源：Linux 1.3.6 源码 net/core/skbuff.c，1995-06-30(kernel.org 目录页上压缩包日期)，https://cdn.kernel.org/pub/linux/kernel/v1.3/linux-1.3.6.tar.gz#net/core/skbuff.c 。一类。存档 `C-07-v136-skbuff-c.txt` 第 15 行。

四个指针第一次出现：

>   unsigned char			*head;			/* Head of buffer 				*/
>   unsigned char			*data;			/* Data head pointer				*/
>   unsigned char			*tail;			/* Tail pointer					*/
>   unsigned char 		*end;			/* End pointer					*/

意思是：1.3.6 的 struct sk_buff 末尾第一次出现这四个指针：缓冲区起点、数据起点、数据终点、缓冲区终点。

来源：Linux 1.3.6 源码 include/linux/skbuff.h，1995-06-30，https://cdn.kernel.org/pub/linux/kernel/v1.3/linux-1.3.6.tar.gz#include/linux/skbuff.h 。一类。存档 `C-06-v136-skbuff-h.txt` 第 82 到 85 行。

结构放到内存块的末尾，Cox 在注释里给了理由(缓存)：

> 	 *	Now we play a little game with the caches. Linux kmalloc is
> 	 *	a bit cache dumb, in fact its just about maximally non
> 	 *	optimal for typical kernel buffers. We actually run faster
> 	 *	by doing the following. Which is to deliberately put the
> 	 *	skb at the _end_ not the start of the memory block.

意思是：Alan Cox 写的注释：Linux 的 kmalloc 对缓存很不友好，所以故意把 sk_buff 结构放在内存块的末尾而不是开头，这样跑得更快。

来源：Linux 1.3.6 源码 net/core/skbuff.c，1995-06-30，https://cdn.kernel.org/pub/linux/kernel/v1.3/linux-1.3.6.tar.gz#net/core/skbuff.c 。一类。存档 `C-07-v136-skbuff-c.txt` 第 68 到 72 行。

网卡驱动收包用的 dev_alloc_skb 多要 16 字节并用 skb_reserve 留在前面(`C-07 第 104 行`)；skb_put 和 skb_reserve 的函数体在 `C-06 第 124 行`、`C-06 第 129 行` 起；alloc_skb 里结构的地址是块尾减一个结构(`C-07 第 76 行`)。

Cox 自己在 1996 年的文章里对这个设计的描述：

> A sk_buff is a control structure with a block of memory attached.

意思是：Cox：sk_buff 是一个控制结构，后面挂着一块内存。

来源：同上，https://www.linuxjournal.com/article/1312 。一类。存档 `C-16-lj-cox-netbuf.txt` 第 77 行。

> Linux 1.3.x makes life much simpler. It ensures that you have at least as much room as you requested, free at the start of the buffer.

意思是：Cox：1.3.x 简单多了，它保证缓冲区前面至少有驱动要求的那么多空位。(1.2.x 里 data 指针指向缓冲区起点，驱动得自己留意草稿区。)

来源：同上，https://www.linuxjournal.com/article/1312 。一类。存档 `C-16-lj-cox-netbuf.txt` 第 327 行。

两点说明。一，"2.0.0 仍是这样"有存档为证：

> 	 *	Now we play a little game with the caches. Linux kmalloc is
> 	 *	a bit cache dumb, in fact its just about maximally non
> 	 *	optimal for typical kernel buffers. We actually run faster
> 	 *	by doing the following. Which is to deliberately put the
> 	 *	skb at the _end_ not the start of the memory block.
> 	 */
> 	net_allocs++;
>
> 	skb=(struct sk_buff *)(bptr+size)-1;

意思是：2.0.0 的 alloc_skb 仍是 1.3.6 的做法：注释说故意把 skb 放在内存块末尾，结构的地址是块尾减一个结构。

来源：Linux 2.0.0 源码 net/core/skbuff.c，1996-06-09，https://cdn.kernel.org/pub/linux/kernel/v2.0/linux-2.0.tar.gz#net/core/skbuff.c 。一类。存档 `C-29-v200-alloc-skb.txt` 第 39 到 47 行。

二，从 1.1.20 的待做清单到 1.3.6 之间，我没有找到邮件或说明解释"为什么要改格式"，只有 Cox 1996 年的文章讲结果(见 2.4 节)。

### 2.2 出了什么事

结论：逼着这个结构一再改的有三件事。一，早期每一层要在包前面加头，结构里没有预留空间；二，数据放在内存页里发文件，要求数据区不再是一整块连续内存；三，从 2004 年起 64 位机上这个结构自己占的空间，和它的字段数一起，一直是被盯着的成本。

1. 加头、减头的需求：1.1.20 的待做清单里同时写着"新 sk_buff"是"IP 转发正确使用 IP 选项"和"重新选路重发 TCP"的前提(见 2.1 节两条引文)；Cox 的话说明了做法：

> In systems such as BSD Unix, you don't need to know in advance how much space you will need, as it uses chains of small buffers (mbufs) for its network buffers. Linux chooses to use linear buffers and save space in advance (often wasting a few bytes to allow for the worst case), because linear buffers make many other operations much faster.

意思是：Alan Cox 的原话：BSD 用一串小缓冲(mbuf)，所以不必事先知道要多少空间；Linux 选择用连续的缓冲，事先留好空间(常常为了最坏情况浪费几个字节)，因为连续缓冲让很多别的操作快得多。

来源：Alan Cox，Network Buffers and Memory Management，Linux Journal，1996-10-01(网页标注日期)，https://www.linuxjournal.com/article/1312 。一类。存档 `C-16-lj-cox-netbuf.txt` 第 137 行。

2. 发文件不拷贝：2.4 开发期。Ingo Molnar 2000-09-02 的邮件：

> FYI, the TUX patch (released yesterday) includes a lightweight zero-copy
>  TCP implementation for the 2.4 Linux kernel. The interface is not yet
>  exported to user-space (simply because TUX uses it from kernel-space so
>  the user-space bits were not needed), but the network driver framework and
>  TCP-stack bits are there, so the hard part is done. The two most widely

意思是：Ingo Molnar 2000-09-02 的邮件：TUX 补丁(昨天发布)里已经有一个轻量的 2.4 零拷贝 TCP 实现，接口还没开放给用户态(TUX 在内核里用)，但网卡驱动框架和 TCP 栈部分都在，难的部分做完了。

来源：Ingo Molnar，zero-copy TCP，linux-kernel 邮件，2000-09-02，https://lkml.iu.edu/hypermail/linux/kernel/0009.0/0210.html 。一类。存档 `C-44-lkml-molnar-zerocopy-0009.txt` 第 46 到 50 行。

David Miller 2001-01-07 把它做成独立补丁发出来：

> It provides a framework for zerocopy transmits and delayed
>  receive fragment coalescing. TUX-1.01 uses this framework.

意思是：David Miller 2001-01-07 的邮件：补丁提供零拷贝发送的框架，和延迟的接收分片合并。

来源：David S. Miller，[PLEASE-TESTME] Zerocopy networking patch, 2.4.0-1，linux-kernel 邮件，2001-01-07，https://lkml.iu.edu/hypermail/linux/kernel/0101.0/1510.html 。一类。存档 `C-43-lkml-miller-zerocopy-0101.txt` 第 19 到 20 行。

页数据的目的，David Miller 个人主页上那页是这样说的(页面不署名，网址在他的目录下，没有日期，web.archive.org 最早的快照是 2005-11-03，见第 4 节)：

> For the most part the ability to use [page, offset, len] tuples for SKB data came about so that file system file contents could be directly sent over a socket.

意思是：这页：用 [页, 偏移, 长度] 描述 SKB 数据的能力，主要是为了能把文件系统里文件的内容直接发到 socket 上。

来源：同上，http://vger.kernel.org/~davem/skb_data.html 。一类。存档 `C-19-davem-skb-data.txt` 第 93 行。

这份代码是 2.4.4-pre3(2001 年 4 月中旬)进主线的。证据：BK 导入点 v2.4.3.3 的顶层 Makefile 写着 2.4.4-pre3，Linus 的说明里写了 David Miller 的网络 zerocopy，该点的 skbuff.h 里第一次有 skb_shared_info。

> VERSION = 2
> PATCHLEVEL = 4
> SUBLEVEL = 4
> EXTRAVERSION =-pre3

意思是：这个导入点的顶层 Makefile：版本 2.4.4，附加版本 -pre3。

来源：Linux 2.4.4-pre3 源码 Makefile，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/tree/Makefile?id=1a0153507ffae9cf3350e76c12d441788c0191e1 。一类。存档 `C-15-v244pre3-makefile.txt` 第 5 到 8 行。

>       - David Miller: network zerocopy, Sparc sync, qlogic,FC fix, etc.

意思是：Linus 在这个导入点的说明里列的一条：David Miller，网络 zerocopy。

来源：Linus Torvalds，BK 导入 v2.4.3.2 -> v2.4.3.3 的提交说明，导入日期 2002-02-04(假日期)，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=1a0153507ffae9cf3350e76c12d441788c0191e1 。一类。存档 `L-48-v2.4.3.3-zerocopy-import.txt` 第 16 行。

> #define MAX_SKB_FRAGS 6
> [...]
> 	struct page *page;
> 	__u16 page_offset;
> 	__u16 size;
> [...]
> /* This data is invariant across clones and lives at
>  * the end of the header data, ie. at skb->end.
>  */
> struct skb_shared_info {
> 	atomic_t	dataref;
> 	unsigned int	nr_frags;
> 	struct sk_buff	*frag_list;
> 	skb_frag_t	frags[MAX_SKB_FRAGS];

意思是：2.4.4-pre3 的 skbuff.h：一个包最多 6 个分块；每块由页指针、页内偏移、长度描述；skb_shared_info 放在头部数据末尾(skb->end 处)，里面有引用计数 dataref、分块数 nr_frags、分片链表 frag_list 和 frags 数组。(中间省略的是类型别名。)

来源：Linux 2.4.4-pre3 源码 include/linux/skbuff.h(2.4.4-pre3 是 BK 导入 v2.4.3.3)，2001 年 4 月中旬，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/tree/include/linux/skbuff.h?id=1a0153507ffae9cf3350e76c12d441788c0191e1 。一类。存档 `C-41-v244pre3-skbuff-h.txt` 第 110 行。

在这之前，2001-03-15 David Miller 说这套东西已经在 Alan Cox 的补丁树里了：

> This is basically identical to the networking in Alan's current
> patches.  It is only provided for people who want the zerocopy
> stuff but for some reason don't feel like getting all the other
> changes in Alan's tree :-)))

意思是：David Miller 2001-03-15 的邮件：这个补丁和 Alan 当前补丁里的网络部分基本相同，只给不想装 Alan 整棵树的人用。(说明 2.4.4 之前这套代码先进了 Alan Cox 的 -ac 树。)

来源：David S. Miller，[UPDATE] Zerocopy against 2.4.3-pre4，linux-kernel 邮件，2001-03-15(LWN 转载)，https://static.lwn.net/2001/0322/a/zerocopy.php3 。二类。存档 `C-45-lwn-zerocopy-2001.txt` 第 16 到 19 行。

注意 2.4.3 发布日期是 2001-03-30，2.4.4 是 2001-04-28(`Y-06-kernelorg-dir-v24.txt` 里 linux-2.4.3.tar.gz 和 linux-2.4.4.tar.gz 两行)，pre3 的具体日期这次没有定到天(我只看到 4 月 12 日的邮件在讨论 2.4.4-pre2，4 月 17 日的邮件在讨论 2.4.4-pre3，这两封没有存档，不作为凭据)。

3. 页数据带来的限制：一旦用了页数据，就不能再做 skb_put：

> It must be understood that once paged data starts to be used on an SKB, this puts a specific restriction on all future SKB data area operations. In particular, it is no longer possible to do skb_put() operations.

意思是：这页：一旦 SKB 用了页数据，之后所有对数据区的操作都受限制；特别是不能再做 skb_put()。

来源：同上，http://vger.kernel.org/~davem/skb_data.html 。一类。存档 `C-19-davem-skb-data.txt` 第 95 行。

4. 分块数不够：2022 年做 BIG TCP 时，一个 SKB 最多 17 个分块，装不下比 64KB 大的包，补丁把上限提到 45：

> Current kernels limit the number of fragments stored in an SKB to 17, which is sufficient to store a 64KB packet in single-page chunks. That limit will clearly interfere with the creation of larger packets, so the patch set raises the maximum number of fragments (to 45).

意思是：LWN 2022-02 报道 BIG TCP：当时的内核把一个 SKB 里的分块数限制在 17，够用单页分块装下 64KB 的包；补丁把上限提到 45。

来源：Jonathan Corbet，Going big with TCP packets，LWN，2022-02-14，https://lwn.net/Articles/884104/ 。二类。存档 `L-62-lwn-bigtcp-2022.txt` 第 55 行。

### 2.3 谁、在哪一版、怎么改的

结论：下面按"字段怎么变"和"队列怎么变"分开讲。

#### 2.3.1 私有空间 cb：proto_priv[16]、cb[32]、cb[48]、cb[40]、cb[48]

事实顺序：1.3.30(1995-09-27)出现 proto_priv[16]；2.1.15(1996-12-12)变成 cb[32]；2.1.80(1998-01-21)在 64 位加 IPv6 时是 48 字节，注释写"抱歉，64 位指针是有代价的"；到 2.2.0(1999-01-25)全平台 48；2.6 期间 David Miller 2004-07-29 减到 40；Patrick McHardy 2006-01-06 又加回 48。作者没查到的那几个，linux-old 的提交只写 "Import x.y.z"。

2.0.0 的 proto_priv 和 TCP 序号：

> 	unsigned char	proto_priv[16];	        /* Protocol private data			*/

意思是：2.0.0 的结构里有 16 字节的"协议私有数据"。

来源：Linux 2.0.0 源码 include/linux/skbuff.h，1996-06-09(kernel.org 目录页上压缩包日期)，https://cdn.kernel.org/pub/linux/kernel/v2.0/linux-2.0.tar.gz#include/linux/skbuff.h 。一类。存档 `C-08-v200-skbuff-h.txt` 第 92 行。

2.1.15 的 cb[32]，序号 seq、end_seq、ack_seq 还在结构里(`C-09 第 80 行`，前三行是序号)。

2.1.80 的"64 位有代价"：

> #if (defined(__alpha__) || defined(__sparc64__)) && (defined(CONFIG_IPV6) || defined(CONFIG_IPV6_MODULE))
> 	char		cb[48];	   /* sorry. 64bit pointers have a price */
> #else
> 	char    	cb[32];

意思是：2.1.80：在 alpha 和 sparc64 且开了 IPv6 时 cb 是 48 字节，注释写"抱歉，64 位指针是有代价的"；其余是 32 字节。

来源：Linux 2.1.80 源码 include/linux/skbuff.h，1998-01-21(kernel.org 目录页上压缩包日期)，https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.80.tar.gz#include/linux/skbuff.h 。一类。存档 `C-10-v2180-skbuff-h.txt` 第 62 到 65 行。

2.2.0 起 48 字节不分平台(`C-11 第 82 行`)。

2.4.0 给 cb 加的注释：

> 	 * This is the control buffer. It is free to use for every
> 	 * layer. Please put your private variables there. If you
> 	 * want to keep them across layers you have to do a skb_clone()
> 	 * first. This is owned by whoever has the skb queued ATM.
> 	 */
> 	char		cb[48];

意思是：2.4.0 里给 cb 加上的注释：这是控制缓冲，每一层都可以用，把私有变量放这里；要跨层保存必须先 skb_clone；归当前持有这个 skb 排队的一方所有。

来源：Linux 2.4.0 源码 include/linux/skbuff.h，2001-01-04，https://cdn.kernel.org/pub/linux/kernel/v2.4/linux-2.4.0.tar.gz#include/linux/skbuff.h 。一类。存档 `C-12-v240-skbuff-h.txt` 第 106 到 111 行。

2004 年 David Miller 减到 40 字节(进 2.6.8；这个"进哪个版本"是我用 git merge-base 判断的，没有存档)，理由和数字：

>     No control block usage, even on 64-bit, needs
>     the full current 48 bytes.  This brings sk_buff
>     size down to 256 bytes on 64-bit platforms and
>     fixes some performance regressions due to the
>     addition of the input_dev member.

意思是：David Miller 2004-07-29 的提交说明：没有哪种控制块的用法、哪怕在 64 位上，需要现在的 48 字节；这样 64 位平台上 sk_buff 缩到 256 字节，也修掉了因为加了 input_dev 成员而出现的一些性能回退。

来源：David S. Miller，[NET]: Decrease skb->cb[] to 40 bytes，提交 39e8d3e10c，2004-07-29，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=39e8d3e10cb1f0fb9402f60fe41fc0e34ab11353 。一类。存档 `C-24-bk-cb40-2004.txt` 第 13 到 17 行。

2006 年又加回 48 字节，理由：

>     Makeing sure the lookup only happens once needs a new field in the
>     IP6CB, which exceeds the size of skb->cb. The size of skb->cb is
>     increased to 48b. Apparently the IPv6 mobile extensions need some
>     more room anyway.

意思是：Patrick McHardy 2006-01-06 的提交说明：要在 IP6CB 里加一个新字段，超出了 skb->cb 的大小，所以把 skb->cb 加到 48 字节；IPv6 移动扩展大概也需要更多空间。

来源：Patrick McHardy，[NETFILTER]: Fix xfrm lookup in ip_route_me_harder/ip6_route_me_harder，提交 3e3850e989c5，2006-01-06，https://github.com/torvalds/linux/commit/3e3850e989c5d2eb1aab6f0fd9257759f0f4cbc6 。一类。存档 `C-25-git-cb48-2006.txt` 第 20 到 23 行。

7.0 里 cb 还是 48 字节，8 字节对齐(`C-38 第 38 行`)。

David Miller 那页 "How SKBs work" 里的结构定义是 cb[40](存档 `C-18-davem-skb-wayback.txt` 里 `char			cb[40];` 一行)，所以那页写在 2004-07-29 到 2006-01-06 之间(或者之后没更新)。页上对 cb 的说明，见 `C-18 第 76 行`：TCP 用它存序号和重发状态。

说明：1.3.30 是 -S 查到的 proto_priv 最早出现的版本，工具输出见 `C-17-first-appearance.txt`，不是引文。

#### 2.3.2 给 TCP 的那块私有数据 tcp_skb_cb

2.1.91(1998-03-26)第一次出现，只有三项：

> struct tcp_skb_cb {
> 	__u8	flags;			/* TCP header flags.		*/
> [...]
> 	__u8	sacked;			/* State flags for SACK/FACK.	*/
> [...]
> 	__u16	urg_ptr;		/* Valid w/URG flags is set.	*/

意思是：2.1.91 里第一次出现 tcp_skb_cb：只有三样——TCP 头标志位 flags、SACK/FACK 状态 sacked、紧急指针 urg_ptr，放进 cb 里(中间省略的是标志位的宏定义)。

来源：Linux 2.1.91 源码 include/net/tcp.h，1998-03-26(kernel.org 目录页上压缩包日期)，https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.91.tar.gz#include/net/tcp.h 。一类。存档 `C-13-v2191-tcp-skb-cb.txt` 第 16 行。

2.2.0 时：

> /* This is what the send packet queueing engine uses to pass
>  * TCP per-packet control information to the transmission
>  * code.  We also store the host-order sequence numbers in
>  * here too.  This is 36 bytes on 32-bit architectures,
>  * 40 bytes on 64-bit machines, if this grows please adjust
>  * skbuff.h:skbuff->cb[xxx] size appropriately.

意思是：2.2.0 里 tcp_skb_cb 的注释：这是发送排队引擎传给发送代码的 TCP 每包控制信息，也存主机字节序的序号；在 32 位机器上 36 字节，64 位机器上 40 字节；变大的话要相应调整 skbuff.h 里 cb 的大小。

来源：Linux 2.2.0 源码 include/net/tcp.h，1999-01-25，https://cdn.kernel.org/pub/linux/kernel/v2.2/linux-2.2.0.tar.gz#include/net/tcp.h 。一类。存档 `C-14-v220-tcp-skb-cb.txt` 第 11 到 16 行。

7.0 时：

> struct tcp_skb_cb {
> 	__u32		seq;		/* Starting sequence number	*/
> 	__u32		end_seq;	/* SEQ + FIN + SYN + datalen	*/
> [...]
> 			u16	tcp_gso_segs;
> 			u16	tcp_gso_size;
> [...]
> 	__u16		tcp_flags;	/* TCP header flags (tcp[12-13])*/
> [...]
> 	__u8		sacked;		/* State flags for SACK.	*/
> 	__u8		ip_dsfield;	/* IPv4 tos or IPv6 dsfield	*/
> [...]
> 	__u32		ack_seq;	/* Sequence number ACK'd	*/

意思是：7.0 里 tcp_skb_cb 前半(省略了注释和宏)：序号 seq、end_seq，分段数和大小 tcp_gso_segs / tcp_gso_size，TCP 头标志 tcp_flags，SACK 状态 sacked，IP 服务类型 ip_dsfield，以及确认号 ack_seq。

来源：Linux 7.0 源码 include/net/tcp.h，2026-04-12，https://github.com/torvalds/linux/blob/v7.0/include/net/tcp.h 。一类。存档 `C-40-v70-tcp-skb-cb.txt` 第 14 行。

>  * This is 44 bytes if IPV6 is enabled.
>  * If this grows please adjust skbuff.h:skbuff->cb[xxx] size appropriately.

意思是：7.0 里 tcp_skb_cb 的注释：开了 IPv6 是 44 字节；变大的话要相应调整 skbuff.h 里 cb 的大小。(2.2.0 的同一条注释写的是 36 / 40 字节。)

来源：同上，https://github.com/torvalds/linux/blob/v7.0/include/net/tcp.h 。一类。存档 `C-40-v70-tcp-skb-cb.txt` 第 11 到 12 行。

这里能看出来的是：cb 的大小是 TCP 这类协议的硬上限，注释要求"变大就要调整 skbuff.h"。

#### 2.3.3 结构和数据分开，引用计数放到数据区

1.3.6 和 2.0.0 都是"结构放在数据区末尾，同一次 kmalloc"(2.1 节引文)。从 -S 的结果看，2.1.91pre1 起(`C-17 第 49 行`)结构头改从专用 slab 缓存分配，数据区另外 kmalloc，引用计数放数据区末尾。2.2.0 的 alloc_skb：

> 	/* Get the HEAD */
> 	skb = kmem_cache_alloc(skbuff_head_cache, gfp_mask);
> 	if (skb == NULL)
> 		goto nohead;
>
> 	/* Get the DATA. Size must match skb_add_mtu(). */
> 	size = ((size + 15) & ~15);
> 	data = kmalloc(size + sizeof(atomic_t), gfp_mask);

意思是：2.2.0 的 alloc_skb：先从专用的缓存(slab)里要结构头，再另外 kmalloc 一块数据区，数据区末尾多留一个原子计数器的位置。结构和数据不再是同一块内存。

来源：Linux 2.2.0 源码 net/core/skbuff.c，1999-01-25，https://cdn.kernel.org/pub/linux/kernel/v2.2/linux-2.2.0.tar.gz#net/core/skbuff.c 。一类。存档 `C-42-v220-alloc-skb.txt` 第 19 到 26 行。

文件头记着是 Andi Kleen 改成 slab，克隆也被 Linus 改进过：

>  *		Andi Kleen	:	slabified it.

意思是：2.2.0 的 skbuff.c 文件头改动记录：Andi Kleen 把它改成用 slab。

来源：Linux 2.2.0 源码 net/core/skbuff.c，1999-01-25，https://cdn.kernel.org/pub/linux/kernel/v2.2/linux-2.2.0.tar.gz#net/core/skbuff.c 。一类。存档 `C-21-v220-skbuff-c-head.txt` 第 25 行。

2.4.0 里数据引用计数放在 end 指针处(后来 skb_shared_info 的 dataref 就是它长大的)：

> static inline atomic_t *skb_datarefp(struct sk_buff *skb)
> {
> 	return (atomic_t *)(skb->end);

意思是：2.4.0：数据块的引用计数放在数据块末尾 end 指针指向的地方，不在 sk_buff 里。

来源：同上，https://cdn.kernel.org/pub/linux/kernel/v2.4/linux-2.4.0.tar.gz#include/linux/skbuff.h 。一类。存档 `C-12-v240-skbuff-h.txt` 第 182 到 184 行。

克隆的意思，Cox 1996 年已经讲了：

> skb_clone() makes a copy of a sk_buff, but does not copy the data area, which must be considered read only.

意思是：Cox：skb_clone() 复制 sk_buff 本身，不复制数据区；数据区必须当作只读。

来源：同上，https://www.linuxjournal.com/article/1312 。一类。存档 `C-16-lj-cox-netbuf.txt` 第 155 行。

#### 2.3.4 数据放进内存页(frags)

2.4.4-pre3(2001 年 4 月中旬)：Linus 的导入说明记的作者是 David Miller；框架先出现在 Ingo Molnar 的 TUX 补丁里(2.2 节引文)；Alexey Kuznetsov 的参与这次没有存档凭据。skb_shared_info 加 frags 数组，见 2.2 节 2.4.4-pre3 的 skbuff.h 引文(`C-41 第 110 行`)。2002-08-28 又加 tso_size、tso_segs，完整结构在 `L-41 第 14 行`(L 记录引用过)。David Miller 那页里的 skb_shared_info 同样有这两个字段(`C-19 第 120 行`)，frags 数组大小写作 MAX_SKB_FRAGS = 65536/PAGE_SIZE + 2(`C-19 第 115 行`)。

7.0 里 frags 里存的是 netmem 而不是 page 指针(见 `C-39 第 7 行`)。

线索 C4 里提到的 sendfile：Linus 的导入说明和 Miller 2001-01-07 的邮件里都没有出现 sendfile 这个词；David Miller 那页明说是为了"把文件内容直接发到 socket"(2.2 节 David Miller 那页的引文)。

#### 2.3.5 一次分配两个头(fclone)

David Miller 作者日期 2005-08-17，提交日期 2005-08-29，进了 2.6.14(2005-10-27)。

>     Protocols that make extensive use of SKB cloning,
>     for example TCP, eat at least 2 allocations per
>     packet sent as a result.
>
>     To cut the kmalloc() count in half, we implement
>     a pre-allocation scheme wherein we allocate
>     2 sk_buff objects in advance, then use a simple
>     reference count to free up the memory at the
>     correct time.

意思是：David Miller 的提交说明：大量使用 SKB 克隆的协议(比如 TCP)，每发一个包至少要两次分配；为了把 kmalloc 次数减半，事先一次分配两个 sk_buff，用简单的引用计数在正确的时候释放。

来源：David S. Miller，[NET]: Implement SKB fast cloning，提交 d179cd129284，作者日期 2005-08-17，提交日期 2005-08-29，https://github.com/torvalds/linux/commit/d179cd12928443f3ec29cfbc3567439644bd0afc 。一类。存档 `C-26-git-fclone-2005.txt` 第 13 到 21 行。

#### 2.3.6 缩小这个结构的几次努力

事实按时间：

1. 2004-07-29，Miller：cb 48 改 40，目的是 64 位上到 256 字节(见 2.3.1 节引文)。
2. 2005-08，netconf'05 之后 Harald Welte 说"正在设法省下每一个比特"：

>     As discussed at netconf'05, we're trying to save every bit in sk_buff.
>     The patch below makes sk_buff 8 bytes smaller.  I did some basic

意思是：Harald Welte 2005-08-09：按 netconf'05 上的讨论，大家正在设法省下 sk_buff 里的每一个比特；这个补丁让 sk_buff 小 8 字节。

来源：Harald Welte，[NETFILTER]: reduce netfilter sk_buff enlargement，提交 6869c4d8e066，2005-08-09，https://github.com/torvalds/linux/commit/6869c4d8e066e21623c812c448a05f1ed931c9c6 。一类。存档 `C-27-git-netfilter-shrink-2005.txt` 第 13 到 14 行。

3. 同月 Patrick McHardy：

>     Reduces skb size by 8 bytes on 64-bit.

意思是：Patrick McHardy 2005-08-14：时间戳改成相对一个基准时间的偏移，64 位上 skb 小 8 字节。

来源：Patrick McHardy，[NET]: Store skb->timestamp as offset to a base timestamp，提交 a61bbcf28a8c，2005-08-14，https://github.com/torvalds/linux/commit/a61bbcf28a8cb0ba56f8193d512f7222e711a294 。一类。存档 `C-28-git-timestamp-shrink-2005.txt` 第 13 行。

4. 同期 Thomas Graf、David Miller 等还做了几次：删 security 字段、合并位域省 4 字节、删 skb->list、删 real_dev。这些我只在提交标题里见到，没有存档，不作为事实。David Miller 那页里 security 字段还在，页上说它从没用上过：

> The 'security' field was meant to be used in the implementation of IP Security, but that never materialized. It can probably be safely removed. Since the next field is a pointer, and thus needs to be aligned properly, eliminating the 'security' field would unfortunately not buy us any space savings.

意思是：这页：security 字段本来是给 IP Security 用的，但从没实现，大概可以安全地删掉；因为下一个成员是指针要对齐，删掉它也省不了空间。

来源：同上，http://web.archive.org/web/20051103030731/http://vger.kernel.org:80/~davem/skb.html 。一类。存档 `C-18-davem-skb-wayback.txt` 第 123 行。

5. 2007-04，Arnaldo Carvalho de Melo：

>     With this we save 8 bytes per network packet, leaving a 4 bytes hole to be used
>     in further shrinking work, likely with the offsetization of other pointers,
>     such as ->{data,tail,end}, at the cost of adds, that were minimized by the

意思是：Arnaldo Carvalho de Melo 2007-04-10：把 mac / network / transport 三个头位置在 64 位上改成相对 head 的偏移，每个包省 8 字节，留下 4 字节的空洞，后续打算把 data、tail、end 也改成偏移。

来源：Arnaldo Carvalho de Melo，[SK_BUFF]: Use offsets for skb->{mac,network,transport}_header on 64bit architectures，提交 2e07fa9cd3ba，作者日期 2007-04-10，https://github.com/torvalds/linux/commit/2e07fa9cd3bac1e28cfe3131ed86b053afb02fc9 。一类。存档 `C-31-git-sk-buff-offsets-2007.txt` 第 13 到 15 行。

>     So that it is also an offset from skb->head, reduces its size from 8 to 4 bytes
>     on 64bit architectures, allowing us to combine the 4 bytes hole left by the
>     layer headers conversion, reducing struct sk_buff size to 256 bytes, i.e. 4
>     64byte cachelines, and since the sk_buff slab cache is SLAB_HWCACHE_ALIGN...

意思是：Arnaldo 2007-04-19：把 tail 也改成偏移，64 位上从 8 字节变 4 字节，填上空洞，sk_buff 缩到 256 字节，也就是 4 个 64 字节的缓存行；sk_buff 的 slab 缓存是按缓存行对齐分配的。

来源：Arnaldo Carvalho de Melo，[SK_BUFF]: Convert skb->tail to sk_buff_data_t，提交 27a884dc3cb6，作者日期 2007-04-19，https://github.com/torvalds/linux/commit/27a884dc3cb63b93c2b3b643f5b31eed5f8a4d26 。一类。存档 `C-32-git-tail-offset-2007.txt` 第 13 到 16 行。

6. 2013-05，Simon Horman：

>     In order to mitigate ongoing incresase in the size of struct skbuff
>     use 16 bit integer offsets rather than pointers for inner_*_headers.
>
>     This appears to reduce the size of struct skbuff from 0xd0 to 0xc0
>     bytes on x86_64 with the following all unset.

意思是：Simon Horman 2013-05-23：为了缓解 sk_buff 持续变大，把 inner_*_headers 改成 16 位偏移；在列出的那些配置选项都关闭的 x86_64 上，大小从 0xd0 降到 0xc0 字节(208 变 192)。

来源：Simon Horman，net: Use 16bits for *_headers fields of struct skbuff，提交 1a37e412a022，作者日期 2013-05-23，https://github.com/torvalds/linux/commit/1a37e412a0225fcba5587f24c0dfc7636efc8b69 。一类。存档 `C-35-git-inner-headers-16bit-2013.txt` 第 13 到 17 行。

7. 2014-09，Eric Dumazet：

>     With proliferation of bit fields in sk_buff, __copy_skb_header() became
>     quite expensive, showing as the most expensive function in a GSO

意思是：Eric Dumazet 2014-09-28：sk_buff 里位域越来越多，__copy_skb_header() 变得很贵，在 GSO 负载里是最贵的函数。

来源：Eric Dumazet，net: reorganize sk_buff for faster __copy_skb_header()，提交 b19372273164，作者日期 2014-09-28，https://github.com/torvalds/linux/commit/b1937227316417aa7568d01e6fa1f272e98fb890 。一类。存档 `C-33-git-reorganize-2014.txt` 第 13 到 14 行。

8. 2018-12，Florian Westphal：

>     Remove skb->sp and allocate secpath storage via extension
>     infrastructure.  This also reduces sk_buff by 8 bytes on x86_64.

意思是：Florian Westphal 2018-12-18：删掉 skb->sp，改用 skb 扩展机制按需分配 secpath；sk_buff 在 x86_64 上小 8 字节。

来源：Florian Westphal，net: switch secpath to use skb extension infrastructure，提交 4165079ba328，作者日期 2018-12-18，https://github.com/torvalds/linux/commit/4165079ba328dd47262a2183049d3591f0a750b1 。一类。存档 `C-34-git-skb-ext-2018.txt` 第 13 到 14 行。

7.0 的结构末尾，tail/end 是偏移：

> 	sk_buff_data_t		tail;
> 	sk_buff_data_t		end;
> 	unsigned char		*head,
> 				*data;

意思是：7.0 的结构末尾：tail 和 end 的类型是 sk_buff_data_t(64 位上是相对 head 的 32 位偏移)，head 和 data 仍是指针。

来源：同上，https://github.com/torvalds/linux/blob/v7.0/include/linux/skbuff.h 。一类。存档 `C-38-v70-skbuff-h-sk-buff.txt` 第 212 到 215 行。

#### 2.3.7 乱序队列和重发队列改成红黑树

乱序队列：作者日期 2016-09-07，Yaogong Wang 原作，Eric Dumazet 合并，进 4.9(2016-12-11)。

>     Over the years, TCP BDP has increased by several orders of magnitude,
>     and some people are considering to reach the 2 Gbytes limit.
>
>     Even with current window scale limit of 14, ~1 Gbytes maps to ~740,000
>     MSS.
>
>     In presence of packet losses (or reorders), TCP stores incoming packets
>     into an out of order queue, and number of skbs sitting there waiting for
>     the missing packets to be received can be in the 10^5 range.

意思是：Eric Dumazet 2016-09-07 的提交说明(补丁原作者 Yaogong Wang)：这些年 TCP 的带宽时延积涨了几个数量级；有丢包或乱序时，乱序队列里等着缺失包的 skb 可以到 10 的 5 次方个。

来源：Yaogong Wang / Eric Dumazet，tcp: use an RB tree for ooo receive queue，提交 9f5afeae5152，作者日期 2016-09-07，https://github.com/torvalds/linux/commit/9f5afeae51526b3ad7b7cb21ee8b145ce6ea7a7a 。一类。存档 `C-36-git-ofo-rbtree-2016.txt` 第 13 到 21 行。

重发队列：作者 Eric Dumazet，作者日期 2017-10-05，进 4.15(2018-01-28)。

>     Using a linear list to store all skbs in write queue has been okay
>     for quite a while : O(N) is not too bad when N < 500.
>
>     Things get messy when N is the order of 100,000 : Modern TCP stacks
>     want 10Gbit+ of throughput even with 200 ms RTT flows.
>
>     40 ns per cache line miss means a full scan can use 4 ms,
>     blowing away CPU caches.

意思是：Eric Dumazet 2017-10-05：用线性链表存写队列里所有 skb，N 小于 500 时还行；N 到 10 万量级就糟了；一次缓存行未命中 40 纳秒，扫一遍要 4 毫秒，把 CPU 缓存冲没。

来源：Eric Dumazet，tcp: implement rb-tree based retransmit queue，提交 75c119afe14f，作者日期 2017-10-05，https://github.com/torvalds/linux/commit/75c119afe14f74b4dd967d75ed9f57ab6c0ef045 。一类。存档 `C-37-git-rtx-rbtree-2017.txt` 第 13 到 20 行。

>     Using an rb-tree for retransmit queue has been avoided for years
>     because it added complexity and overhead, but now is the time
>     to be more resistant and say no to quadratic behavior.

意思是：同一说明：重发队列用红黑树这件事好几年一直被避开，因为增加复杂度和开销，现在该对"平方级行为"说不了。

来源：同上，https://github.com/torvalds/linux/commit/75c119afe14f74b4dd967d75ed9f57ab6c0ef045 。一类。存档 `C-37-git-rtx-rbtree-2017.txt` 第 29 到 31 行。

数字：同一提交说明里的测试，接收方 netem 入口加 150ms 延迟、200us 抖动、1% 丢包，关 GRO 来强制出现 SACK 风暴，用 netperf 跑 BBR 十次，每次的吞吐(Mbit/s)加起来：改前 2840，改后 18053(`C-37 第 50 行` 起的 "Before patch" 和 "After patch" 两列，每列最后一行是总和)。

### 2.4 当时放弃了哪些做法

结论：找到了四个，每个都有当事人的话或提交说明。

1. 不用 BSD 的 mbuf 链。Cox 的原话：

> In systems such as BSD Unix, you don't need to know in advance how much space you will need, as it uses chains of small buffers (mbufs) for its network buffers. Linux chooses to use linear buffers and save space in advance (often wasting a few bytes to allow for the worst case), because linear buffers make many other operations much faster.

意思是：Alan Cox 的原话：BSD 用一串小缓冲(mbuf)，所以不必事先知道要多少空间；Linux 选择用连续的缓冲，事先留好空间(常常为了最坏情况浪费几个字节)，因为连续缓冲让很多别的操作快得多。

来源：Alan Cox，Network Buffers and Memory Management，Linux Journal，1996-10-01(网页标注日期)，https://www.linuxjournal.com/article/1312 。一类。存档 `C-16-lj-cox-netbuf.txt` 第 137 行。

BSD 的 mbuf 是什么样(简短)：4.2BSD 的 mbuf 是 128 字节的小块，头 12 字节、尾 4 字节、数据 112 字节；数据多了就挂 cluster(整簇)：

> #define	MSIZE		128			/* size of an mbuf */
> #define	MMINOFF		12			/* mbuf header length */
> #define	MTAIL		4
> #define	MMAXOFF		(MSIZE-MTAIL)		/* offset where data ends */
> #define	MLEN		(MSIZE-MMINOFF-MTAIL)	/* mbuf data length */

意思是：4.2BSD 的 mbuf.h：一个 mbuf 128 字节，头 12 字节，尾 4 字节，数据 MLEN = 128-12-4 = 112 字节。

来源：4.2BSD 源码 sys/h/mbuf.h(文件头 6.1 83/07/29)，1983-07-29，经 unix-history-repo，https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/src/sys/h/mbuf.h 。一类。存档 `C-22-bsd42-mbuf-h.txt` 第 10 到 14 行。

> #define	M_HASCL(m)	((m)->m_off >= MSIZE)

意思是：4.3BSD 的 mbuf.h：数据偏移 m_off 大于等于 MSIZE，就表示数据放在整簇(cluster)里，不在 mbuf 自己的 112 字节里。

来源：4.3BSD 源码 sys/h/mbuf.h，经 unix-history-repo，https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_3/usr/src/sys/h/mbuf.h 。一类。存档 `C-23-bsd43-mbuf-h.txt` 第 107 行。

注：没有找到 Ross Biro 当年选择自己的缓冲结构的原话；Cox 1996 年的话是"为什么 Linux 是线性缓冲"的当事人说明，但他说的是"选择"(chooses)的理由，不是"为什么没搬 mbuf 代码"。

2. 乱序/重发队列长期不用红黑树：Dumazet 2017 年自己写的话(见 2.3.7 节引文)，理由是"复杂度和开销"，改的理由是"N 到 10 万量级"。
3. security 字段(为 IP Security 留的)，从没用上，那页上说"大概可以安全地删，但因为对齐，删了也省不了空间"(见 2.3.6 节引文)。
4. 零拷贝补丁里去掉了 eepro100 的支持。David Miller 2001-01-07 的邮件：

>  Acenic, 3c59x, sunhme, and loopback drivers. We had eepro100
>  support coded at one point, but it was removed because we didn't know
>  how to identify the cards which support hw csum assist vs. ones
>  which could not.

意思是：David Miller 2001-01-07：sg+csum 支持目前加在 Acenic、3c59x、sunhme 和回环驱动上；eepro100 的支持曾经写过，后来去掉了，因为不知道怎么识别哪些卡支持硬件校验和、哪些不支持。

来源：同 qmiller0101 的邮件，https://lkml.iu.edu/hypermail/linux/kernel/0101.0/1510.html 。一类。存档 `C-43-lkml-miller-zerocopy-0101.txt` 第 25 到 28 行。

### 2.5 留下什么遗憾

结论：(1)这个结构一直在变大，要靠一次次"省比特"压住；(2)cb 的大小是整个协议栈的硬上限；(3)有些字段是没人用的死字段，因为对齐拿掉也省不了空间；(4)分块数上限 17 要为大包放宽。

1. 变大：Simon Horman 2013 年的提交说明就写"为了缓解 sk_buff 持续变大"(见 2.3.6 节引文)。我算的 i386 字节数是 52、84、88、144、144、140、144、152(见 2.1 节)，x86_64 上 2004 年约 256 字节、2013 年(选项全关)192 字节(见 2.3.1 节和 2.3.6 节的引文)，7.0 没算。
2. cb：2004 年减 40，2006 年因为 IPv6 的新字段又加回 48，说明 cb 的大小要看所有协议里最大的那个用法；tcp_skb_cb 的注释要求变大时同步改 cb。
3. 死字段：security(见 2.3.6 节引文)；2.4.4-pre3 的结构里有一个叫 __unused 的死字段(`C-41 第 183 行`)。
4. 分块数：2022 年 BIG TCP 要把上限从 17 提到 45，驱动里有不少对分块数的假设(LWN 的话，见 `L-62`)。

## 3 外面的源头

BSD 的 mbuf：128 字节小块串成链(m_next)，一个包的多块再用 m_act 串成包链；数据放不下就挂整簇(cluster)。证据见 2.4 节三条引文。

分层加头减头的做法在 BSD 里是靠移动 m_off(数据偏移)，Linux 里是靠移动 data 指针；这是我读两边代码得出的对照，没有当事人的话，不作为事实。

## 4 线索核对

| 线索编号 | 线索说的 | 结果(对 / 不对，正确的是… / 没查到) | 凭据 |
|---|---|---|---|
| C1 | sk_buff 这个名字在 0.98/0.99 的 net/tcp/ 里就有(Ross Biro) | 对，一半：名字在 0.98(1992-09-29)的 net/tcp/sock.h 就有，linux-old 没有作者信息；Cox 1996 年说最初的网络实现是 Ross Biro 的，但没有逐个结构说是谁写的 | C-01 第 9 行；C-17 第 6 行；C-16 第 63 行 |
| C2 | Alan Cox 在 1.3 开发期重写了 skbuff.c，引入四个函数；LJ 1996 年第 30 期 "Network Buffers and Memory Management" | 对，除期号：1.3.6(1995-06-30)文件头"Alan Cox：Changed buffer format"，四个函数在同一版出现；文章存在，网页标注日期是 1996-10-01，页面上没有期号，搜索结果的概括说是第 29 期(1996-09)，我没有在存档里找到凭据，期号没查到 | C-07 第 15 行；C-06 第 124 行；C-17 第 18 行；C-16 第 57 行 |
| C3 | BSD 的 mbuf 是一百多字节的小块串成链，大数据另挂 cluster | 对：128 字节，数据 112 字节，m_off 大于等于 MSIZE 表示数据在 cluster 里 | C-22 第 10 行；C-22 第 32 行；C-23 第 107 行 |
| C4 | 2.4.4 前后(2001 年)合入 zerocopy，数据放内存页，为了 sendfile，Miller、Kuznetsov、Molnar | 基本对：进主线是 2.4.4-pre3(2001 年 4 月中旬，没定到天)；早在 2000-09-02 Molnar 的 TUX 里有零拷贝框架(内核态使用)；2001-01-07 Miller 的独立补丁；提交说明只记了 Miller。"为了 sendfile"：Miller 那页说是为了把文件内容直接发到 socket，当时邮件没提 sendfile；Kuznetsov 参与这点，本次没有存档凭据 | C-15；L-48；C-41；C-44；C-43；C-45；C-19 第 93 行 |
| C5 | David Miller 写过一页 "How SKBs work" | 对：找到原页和 web.archive.org 快照；页面不署名，网址在 ~davem 下，没有日期；web.archive.org 最早快照是 2005-11-03(这个"最早"来自 archive.org 的查询接口，没有存档)；内容(cb[40]、有 real_dev/input_dev)和 2004-07-29 之后的结构吻合 | C-18 第 1 到 2 行；C-19 第 1 行 |
| C6 | 乱序队列改红黑树 4.9(2016，Yaogong Wang)，重发队列 4.15(2017，Eric Dumazet) | 对：乱序队列 2016-09-07 提交，Yaogong Wang 原作、Eric Dumazet 整理，进 4.9-rc1(4.9 发布 2016-12-11)；重发队列 2017-10-05 提交，Eric Dumazet，进 4.15-rc1(4.15 发布 2018-01-28)。"进哪个版本"用 describe --contains 的结果，没有存档，提交说明和作者日期有存档 | C-36 第 6 行；C-37 第 6 行 |
| C7 | fclone 2005 年前后 | 对：David Miller 提交，作者日期 2005-08-17，提交日期 2005-08-29，进 2.6.14(2005-10-27，describe 结果) | C-26 第 11 行 |
| 附加 | cb 从 40 字节到 48 字节(如果有这回事) | 有，而且是反复：48(2.2.0 时已是全平台 48)到 40(2004-07-29，Miller)再到 48(2006-01-06，McHardy，2.6.16) | C-24；C-25 |
| 附加 | 2.4.4-pre3 就是 v2.4.3.3 | 对：BK 导入点 v2.4.3.3 的顶层 Makefile 写着 EXTRAVERSION =-pre3 | C-15 |

## 5 回填前面文章的待核项

没有点名让我查的。第三篇 §2.3 的说法"每一层都要在前面加自己的头，收的时候再一层层去掉；要解决每过一层不要把数据重新拷一遍；所以用一个容器把数据装起来，各层只改容器上头从哪里开始的标记"：这个说法有当事人支持：Cox 1996 年的话(2.1 节、2.2 节的 Cox 引文)和 David Miller 那页(下面引的这一句)都说到预留头部空间。但 Cox 给的理由是"连续缓冲让很多别的操作快得多"，没有直接写"为了不拷贝"，所以写成"为了避免拷贝"要有所保留。

> Typically, when building output packets, we reserve enough bytes for the maximum amount of header space we think we'll need.

意思是：这页第二部分：造发送包时，通常按预计最大的头部空间做 skb_reserve。

来源："How SKBs work"(数据区那一页)，vger.kernel.org/~davem/skb_data.html，没有日期，http://vger.kernel.org/~davem/skb_data.html 。一类。存档 `C-19-davem-skb-data.txt` 第 25 行。
另外第三篇说容器本身 256 字节(`skbuff_head_cache`)：和 2007 年 Arnaldo 提交里的"256 字节、4 个缓存行"一致(见 2.3.6 节引文)，7.0 的实际大小我没有算。

## 6 没查到的

1. Ross Biro 当年选自己的缓冲结构而不用 BSD mbuf 的理由；Fred van Kempen 接手时的想法。
2. 1.1.20 附近"新 sk_buff"为什么要改格式的说明，1.3.6 提交时有没有邮件。(Cox 1996 年那篇文章讲的是结果，没有讲为什么要改。)
3. 2.1.91 里把结构头和数据区分开、加 tcp_skb_cb 的人是谁(linux-old 只有 "Import"；文件头里只能看到 Andi Kleen 改成 slab)。
4. 2.4.4-pre3 的具体日期(到天)。
5. 7.0 的 sk_buff 字节数。
6. Linux Journal 那篇文章是第几期。
7. David Miller 那页的写作日期。
8. 1.1.4、1.1.20 这两个版本的发布日期(kernel.org v1.1 目录页里没有对应压缩包；只知道 1.1.0 是 1994-04-06、1.1.23 是 1994-06-27，`C-17` 末尾两行)。

## 7 和常见说法不一样的

1. 线索说"cb 是 40 字节到 48 字节"，实际是 48 到 40 到 48 反复(2.1.93、2004-07-29、2006-01-06)；"48 字节"并不是一直不变。
2. 线索说"Alan Cox 引入 skb_put 等四个函数"：对，但 skb_push 的名字 1.1.20 的待做清单里就有了，还有"IP 转发需要新 sk_buff"的说法，说明改格式是计划好的，不是一次性的重写。
3. 第三篇 §2.3 说"各层只改容器上头从哪里开始的标记"；实际上是四个指针(head、data、tail、end)，7.0 里 tail、end 已经是偏移而不是指针。
4. 常见说法"zerocopy 在 2.4.4"：BK 历史里是 2.4.4-pre3；而 2.4.3(2001-03-30)发布时 Miller 已经说这些在 Alan 的树里。
5. 线索说"为了 sendfile"：存档里能支持的说法是"为了把文件内容直接发到 socket"(Miller 页)和"零拷贝发送加延迟接收分片合并"(Miller 邮件)，sendfile 这个词在这两处都没有。

## 8 给别的零件的线索

- 零件 L(多核/卸载)：skb_shared_info 的 tso_size、tso_segs 和 gso 字段(`C-19`；L-41)。
- 零件 I(缓冲区)：sock_rmalloc 等记账见 David Miller 那页的 "socket packet buffer memory accounting" 一页，我没存。
- 零件 G(重发)：重发队列红黑树的提交(`C-37`)里有 SACK 风暴和 netperf 的数字；乱序队列的提交(`C-36`)。
- 零件 B/D：1.3.6 的 dev_alloc_skb 给驱动用的前部 16 字节(`C-07`)。
- 零件 E(锁和待办队列)：2016-08-27 Dumazet 的 tcp_add_backlog(提交 c9c3321257e1)在检索时见到，没有读。

## 9 存档清单

| 存档文件名 | 网址 | 是什么 | 一类/二类/三类 |
|---|---|---|---|
| C-01-v098-skb-struct.txt | 0.98 压缩包内 net/tcp/sock.h | 0.98 的 struct sk_buff | 一类 |
| C-02-v098-dev-alloc.txt | 0.98 压缩包内 net/tcp/dev.c | 0.98 收包分配 | 一类 |
| C-03-v10-skbuff-h.txt | 1.0 压缩包内 net/inet/skbuff.h | 1.0 的结构和文件头 | 一类 |
| C-04-v1120-net-readme.txt | 1.1.20 压缩包内 net/inet/README | 1.1.20 待做清单 | 一类 |
| C-05-v10-alloc-skb.txt | 1.0 压缩包内 net/inet/skbuff.c | 1.0 alloc_skb | 一类 |
| C-06-v136-skbuff-h.txt | 1.3.6 压缩包内 include/linux/skbuff.h | 1.3.6 结构和 skb_put 等 | 一类 |
| C-07-v136-skbuff-c.txt | 1.3.6 压缩包内 net/core/skbuff.c | 1.3.6 alloc_skb 和文件头 | 一类 |
| C-08-v200-skbuff-h.txt | 2.0 压缩包内 include/linux/skbuff.h | 2.0.0 结构 | 一类 |
| C-09-v2115-skbuff-h.txt | 2.1.15 压缩包内 include/linux/skbuff.h | 2.1.15 结构(cb[32]) | 一类 |
| C-10-v2180-skbuff-h.txt | 2.1.80 压缩包内 include/linux/skbuff.h | 2.1.80 结构(cb 48/32) | 一类 |
| C-11-v220-skbuff-h.txt | 2.2.0 压缩包内 include/linux/skbuff.h | 2.2.0 结构 | 一类 |
| C-12-v240-skbuff-h.txt | 2.4.0 压缩包内 include/linux/skbuff.h | 2.4.0 结构和 cb 注释 | 一类 |
| C-13-v2191-tcp-skb-cb.txt | 2.1.91 压缩包内 include/net/tcp.h | 第一版 tcp_skb_cb | 一类 |
| C-14-v220-tcp-skb-cb.txt | 2.2.0 压缩包内 include/net/tcp.h | 2.2.0 tcp_skb_cb | 一类 |
| C-15-v244pre3-makefile.txt | BK 导入点 v2.4.3.3 的 Makefile | 版本 2.4.4-pre3 | 一类 |
| C-16-lj-cox-netbuf.txt | linuxjournal.com/article/1312 | Alan Cox 1996 年文章 | 一类 |
| C-17-first-appearance.txt | 本地 -S 查询结果 | 各名字最早出现的版本 | 一类(工具输出) |
| C-18-davem-skb-wayback.txt | web.archive.org 2005-11-03 快照 | David Miller "How SKBs work" 第一页 | 一类 |
| C-19-davem-skb-data.txt | vger.kernel.org/~davem/skb_data.html | 同上，数据区一页 | 一类 |
| C-20-size-calc.txt | 本机计算 | 各版本结构大小(自算，非资料) | 非资料 |
| C-21-v220-skbuff-c-head.txt | 2.2.0 压缩包内 net/core/skbuff.c | 文件头改动记录 | 一类 |
| C-22-bsd42-mbuf-h.txt | unix-history-repo BSD-4_2 sys/h/mbuf.h | 4.2BSD mbuf | 一类 |
| C-23-bsd43-mbuf-h.txt | unix-history-repo BSD-4_3 sys/h/mbuf.h | 4.3BSD mbuf | 一类 |
| C-24-bk-cb40-2004.txt | BK 提交 39e8d3e10c | cb 减到 40 字节 | 一类 |
| C-25-git-cb48-2006.txt | 提交 3e3850e989c5 | cb 加回 48 字节 | 一类 |
| C-26-git-fclone-2005.txt | 提交 d179cd129284 | fclone | 一类 |
| C-27-git-netfilter-shrink-2005.txt | 提交 6869c4d8e066 | 省 8 字节 | 一类 |
| C-28-git-timestamp-shrink-2005.txt | 提交 a61bbcf28a8c | 时间戳省 8 字节 | 一类 |
| C-29-v200-alloc-skb.txt | 2.0 压缩包内 net/core/skbuff.c | 2.0.0 alloc_skb | 一类 |
| C-31-git-sk-buff-offsets-2007.txt | 提交 2e07fa9cd3ba | 头位置改偏移，含 pahole 输出 | 一类 |
| C-32-git-tail-offset-2007.txt | 提交 27a884dc3cb6 | tail 改偏移，256 字节 | 一类 |
| C-33-git-reorganize-2014.txt | 提交 b19372273164 | 重排字段 | 一类 |
| C-34-git-skb-ext-2018.txt | 提交 4165079ba328 | skb 扩展，省 8 字节 | 一类 |
| C-35-git-inner-headers-16bit-2013.txt | 提交 1a37e412a022 | 16 位偏移，0xd0 到 0xc0 | 一类 |
| C-36-git-ofo-rbtree-2016.txt | 提交 9f5afeae5152 | 乱序队列红黑树 | 一类 |
| C-37-git-rtx-rbtree-2017.txt | 提交 75c119afe14f | 重发队列红黑树 | 一类 |
| C-38-v70-skbuff-h-sk-buff.txt | v7.0 include/linux/skbuff.h | 7.0 struct sk_buff | 一类 |
| C-39-v70-skb-shared-info.txt | v7.0 include/linux/skbuff.h | 7.0 skb_shared_info 和 skb_frag | 一类 |
| C-40-v70-tcp-skb-cb.txt | v7.0 include/net/tcp.h | 7.0 tcp_skb_cb | 一类 |
| C-41-v244pre3-skbuff-h.txt | BK 导入点 v2.4.3.3 skbuff.h | 第一次有 skb_shared_info | 一类 |
| C-42-v220-alloc-skb.txt | 2.2.0 压缩包内 net/core/skbuff.c | 2.2.0 alloc_skb | 一类 |
| C-43-lkml-miller-zerocopy-0101.txt | lkml.iu.edu 2001-01 | Miller 零拷贝补丁邮件 | 一类 |
| C-44-lkml-molnar-zerocopy-0009.txt | lkml.iu.edu 2000-09 | Molnar TUX 零拷贝邮件 | 一类 |
| C-45-lwn-zerocopy-2001.txt | static.lwn.net 转载 | Miller 2001-03 邮件 | 二类 |
| C-46-v260-skbuff-h.txt | BK v2.6.0 skbuff.h | 2.6.0 结构 | 一类 |
