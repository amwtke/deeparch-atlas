## §7 包的容器

先说结论：TCP 发包时，发送队列里留着一份底稿，真正发出去的是第二个容器，两个容器共用同一块数据，所以每发一次不用再拷数据。这次改掉这个共用：在另建的网络命名空间里，每次发送都把整包数据另拷一份。传 16 GiB，没改的内核用时 1.05 秒，改过的 2.26 秒（九次的中位数，两边的范围不重叠）。用时为什么变长，没有查清。对上的是 C1·发包带上指纹。

### §7.1 它在源码里是什么

程序交给 TCP 的数据，在内核里装在包的容器（sk_buff）里：一个头，加一块数据区。头里记着这个包多长、数据区从哪里开始、算在哪条连接名下，数据区里放数据。因为 C1·发包带上指纹：包交给网络以后可能丢，所以发出去的不能是唯一的一份，发送队列里要留一份底稿，等对方确认。要解决的是：留底稿，又不想每发一次就把数据多拷一遍。所以有了克隆（skb_clone）：新分配一个头，数据区不拷，两个头指向同一块数据，用一个计数记着有几个头在用它。底稿的来龙去脉第三篇 §2.3 讲过，容器怎么一步步变成现在的样子第四篇 §7 讲过，这里只看 7.0 里发送这一路用到的东西。

| 结构体 | 字段 | 文件和行号 | 是什么 |
|---|---|---|---|
| `struct sk_buff` | `len`、`data_len` | `include/linux/skbuff.h:934`、`include/linux/skbuff.h:935` | 这个包一共有多少字节数据；其中放在内存页里（不在容器自带的数据区里）的有多少。`data_len` 不为 0，说明有一部分数据在页里 |
| `struct sk_buff` | `head`、`data`、`tail`、`end` | `include/linux/skbuff.h:1092`、`include/linux/skbuff.h:1094` | 容器自带的数据区（线性区，地址连续的一块）的起点、当前数据的起点和终点、线性区的终点；各层加头就是把 `data` 往前挪 |
| `struct sk_buff` | `truesize` | `include/linux/skbuff.h:1096` | 这个容器实际占的内存，发送时计入连接的发送内存（`net/ipv4/tcp_output.c:1601`） |
| `struct sk_buff` | `cloned` | `include/linux/skbuff.h:955` | 为 1 表示数据区可能被别的容器共用 |
| `struct sk_buff` | `fclone` | `include/linux/skbuff.h:957` | 这个容器是不是和另一个容器一次分配出来的一对里的一个 |
| `struct skb_shared_info` | `nr_frags`、`frags[]` | `include/linux/skbuff.h:596`、`include/linux/skbuff.h:628` | 放在页里的那部分数据的清单：每格记页、页内偏移、长度 |
| `struct skb_shared_info` | `dataref` | `include/linux/skbuff.h:612` | 数据区被几个容器共用，克隆一次加 1 |
| `struct sock` | `sk_write_queue`、`tcp_rtx_queue` | `include/net/sock.h:486`、`include/net/sock.h:484` | 发送队列（还没发出去的底稿）；重发队列（发出去、等确认的底稿） |

数据区的末尾紧跟着 `skb_shared_info`（`skb_shinfo` 取的就是数据区的终点，`include/linux/skbuff.h:1783`），所以数据区和共用计数在同一块内存里。克隆出来的第二个头有自己的 sk_buff，但 `head`、`data`、`end` 指向同一块数据区。结构体原文，摘到 `dataref` 为止：

源码 `include/linux/skbuff.h:593-612`：

```c
struct skb_shared_info {
	__u8		flags;
	__u8		meta_len;
	__u8		nr_frags;
	__u8		tx_flags;
	unsigned short	gso_size;
	/* Warning: this field is not always filled in (UFO)! */
	unsigned short	gso_segs;
	struct sk_buff	*frag_list;
	union {
		struct skb_shared_hwtstamps hwtstamps;
		struct xsk_tx_metadata_compl xsk_meta;
	};
	unsigned int	gso_type;
	u32		tskey;

	/*
	 * Warning : all fields before dataref are cleared in __alloc_skb()
	 */
	atomic_t	dataref;
```

TCP 发送的数据不放在线性区里，放在内存页里，下一节第一站会看到。所以一个装六万字节的容器，线性区几乎是空的，数据在页里。

![§7 源码里的这条路](pics/05-03-skb-path.svg)

图的左边是几个会发包的入口，汇到同一个发送函数；中间红色的是这次改的判断，三条出路分别是克隆、只拷线性区、整份拷贝；右边是新容器交给下面去发，底稿留在重发队列里。

### §7.2 顺着一条路读下来

先给调用链，从程序 write 一路到克隆：

```
tcp_sendmsg                    net/ipv4/tcp.c:1460
  tcp_sendmsg_locked           net/ipv4/tcp.c:1130
    tcp_push_one               net/ipv4/tcp_output.c:3255
      tcp_write_xmit           net/ipv4/tcp_output.c:2966
        tcp_transmit_skb       net/ipv4/tcp_output.c:1708（内联）
          __tcp_transmit_skb   net/ipv4/tcp_output.c:1512（被改的判断在这个函数里）
            skb_clone          net/core/skbuff.c:2098
```

进到被改的函数、并且要求克隆的入口不止这一条。下表是它们，和改过的内核上传 128 MiB 时每条路各调了几次 `skb_copy`（调用栈来自 `mod-K.log`，下面 §7.4 里有其中次数最多的一条；次数是把各条栈后面的数加起来的）：

| 谁在动 | 入口 | `mod-K.log` 里的次数 |
|---|---|---|
| 程序 write，攒满一个容器就发；一批攒满了一起发；write 结束时收尾 | `tcp_sendmsg_locked` 里调 `tcp_push_one`（`net/ipv4/tcp.c:1408`）、调 `__tcp_push_pending_frames`（`net/ipv4/tcp.c:1406`）；`tcp_push`（`net/ipv4/tcp.c:751`）里调同一个函数 | 1502；129；14 |
| 收到对方的包，接着发 | `tcp_rcv_established`（`net/ipv4/tcp_input.c:6519`）里调 `__tcp_push_pending_frames` | 203 和 380（两个调用点） |
| 程序关连接，发结束包；发起连接，发第一个包 | `tcp_send_fin`（`net/ipv4/tcp_output.c:3803`）；`tcp_connect`（`net/ipv4/tcp_output.c:4296`） | 2；1 |
| 重发、零窗口询问、路径 MTU 探测 | `__tcp_retransmit_skb`（`net/ipv4/tcp_output.c:3677`）、`tcp_write_wakeup`（`net/ipv4/tcp_output.c:4588`）、`tcp_mtu_probe`（`net/ipv4/tcp_output.c:2777`） | 这次 128 MiB 的日志里没有出现 |

第一站，数据怎么进容器。`tcp_sendmsg_locked` 先要一个容器（`tcp_stream_alloc_skb`，用 `alloc_skb_fclone` 一次分出一对头，`net/ipv4/tcp.c:945`），线性区只有 `MAX_TCP_HEADER` 那么大（`include/net/tcp.h:72`），整段留给各层的头。然后把程序的数据拷进内存页，把页记进 `frags[]`：

源码 `net/ipv4/tcp.c:1331-1339`：

```c
			/* Update the skb. */
			if (merge) {
				skb_frag_size_add(&skb_shinfo(skb)->frags[i - 1], copy);
			} else {
				skb_fill_page_desc(skb, i, pfrag->page,
						   pfrag->offset, copy);
				page_ref_inc(pfrag->page);
			}
			pfrag->offset += copy;
```

这几行前面是 `skb_copy_to_page_nocache` 把数据从程序拷进页。`merge` 为真，就是接在上一格后面，把那一格的长度加大；否则新开一格，记下页、页内偏移、长度，并给页的引用加 1。一页是 32 KiB（`SKB_FRAG_PAGE_ORDER` 是 `get_order(32768)`，`include/net/sock.h:3053`），所以六万字节的数据在两三块页里。数据从这里起放在内核自己的页里，进程退出了页还在，这是 C7·进程不一定在场 的要求。按源码看，后面的克隆不拷数据，发送这一头程序的数据只在这里拷一次。

第二站，`__tcp_transmit_skb` 里拿新容器：

源码 `net/ipv4/tcp_output.c:1532-1548`：

```c
	if (clone_it) {
		oskb = skb;

		tcp_skb_tsorted_save(oskb) {
			if (unlikely(skb_cloned(oskb)))
				skb = pskb_copy(oskb, gfp_mask);
			else
				skb = skb_clone(oskb, gfp_mask);
		} tcp_skb_tsorted_restore(oskb);

		if (unlikely(!skb))
			return -ENOBUFS;
		/* retransmit skbs might have a non zero value in skb->dev
		 * because skb->dev is aliased with skb->rbnode.rb_left
		 */
		skb->dev = NULL;
	}
```

`clone_it` 为真时，传进来的是发送队列里的底稿，先存进 `oskb`，再换一个新容器去发。默认是克隆。底稿的数据区已经被别的容器共用着（`skb_cloned`，也就是 `dataref` 不是 1）时，改用 `pskb_copy`。为什么要改：从源码推，上一份克隆还没离开本机时，它已经在共用数据区前面的空地里写过头，第二份克隆不能写同一块地方；这是推的，注释里没有写，也没有量过。后面往新容器上加 TCP 头、算校验和、交给下面去发，都在新容器上做，底稿原样留在队列里。

发完以后，`tcp_event_new_data_sent`（`net/ipv4/tcp_output.c:89`）把底稿从发送队列摘下来，插进重发队列（`net/ipv4/tcp_output.c:97`、`net/ipv4/tcp_output.c:98`），等确认。底稿什么时候删，第三篇 §6.6 讲过：确认回来才删。

第三站，三个拷贝函数各拷什么。先看现在用的 `skb_clone`：

源码 `net/core/skbuff.c:2108-2124`：

```c
	if (skb->fclone == SKB_FCLONE_ORIG &&
	    refcount_read(&fclones->fclone_ref) == 1) {
		n = &fclones->skb2;
		refcount_set(&fclones->fclone_ref, 2);
		n->fclone = SKB_FCLONE_CLONE;
	} else {
		if (skb_pfmemalloc(skb))
			gfp_mask |= __GFP_MEMALLOC;

		n = kmem_cache_alloc(net_hotdata.skbuff_cache, gfp_mask);
		if (!n)
			return NULL;

		n->fclone = SKB_FCLONE_UNAVAILABLE;
	}

	return __skb_clone(n, skb);
```

它只分配一个头：发送路径的容器是一对头一次分配的，`fclone` 标着是原件，第二个头事先备好，克隆直接取用；否则从 `skbuff_cache` 要一个。然后 `__skb_clone`（`net/core/skbuff.c:1608`）把 `len`、`data_len`、`head`、`data`、`tail`、`end` 原样抄给新头，把 `dataref` 加 1，两个头都标上 `cloned`。数据区一个字节不拷。这对头一次分配的做法，第四篇 §7.3 讲过来历。

再看这次要换成的 `skb_copy`：

源码 `net/core/skbuff.c:2190-2205`：

```c
	headerlen = skb_headroom(skb);
	size = skb_end_offset(skb) + skb->data_len;
	n = __alloc_skb(size, gfp_mask,
			skb_alloc_rx_flag(skb), NUMA_NO_NODE);
	if (!n)
		return NULL;

	/* Set the data pointer */
	skb_reserve(n, headerlen);
	/* Set the tail pointer and length */
	skb_put(n, skb->len);

	BUG_ON(skb_copy_bits(skb, -headerlen, n->head, headerlen + skb->len));

	skb_copy_header(n, skb);
	return n;
```

它按线性区加页里数据的总和（`skb_end_offset(skb) + skb->data_len`，`net/core/skbuff.c:2191`）新分配一块线性区，用 `skb_copy_bits`（`net/core/skbuff.c:2202`）把线性区和所有页里的数据全拷进去。新容器的 `data_len` 是 0，数据全在线性区里，和原来的容器什么也不共用。函数前的注释自己写着，它会把非线性的容器变成线性的。中间还有一个 `pskb_copy`（最后调 `__pskb_copy_fclone`，`net/core/skbuff.c:2226`）：只拷线性区，页里的数据只是把 `frags[]` 的清单抄过去、给每个页的引用加 1，不拷页里的数据。三个函数的区别：

| 函数 | 新分配 | 线性区 | 页里的数据 | 和原来的容器共用什么 |
|---|---|---|---|---|
| `skb_clone` | 一个头 | 不拷 | 不拷 | 整块数据区（`dataref` 加 1） |
| `pskb_copy` | 头加一块线性区 | 拷 | 不拷，只抄清单、给页加引用 | 页 |
| `skb_copy` | 头加一块装得下全部数据的线性区 | 拷 | 拷进线性区 | 什么也不共用 |

TCP 发送的数据在页里，线性区几乎是空的，所以 `pskb_copy` 拷的只有线性区里那一点内容，只有 `skb_copy` 才会把数据整份多拷一遍。这次换成 `skb_copy`，不换成 `pskb_copy`，原因在这里。

### §7.3 改的那一处

改的是上面那个判断的第三支：在不是初始网络命名空间的连接上，克隆换成整份拷贝。

```diff
--- a/net/ipv4/tcp_output.c
+++ b/net/ipv4/tcp_output.c
@@ -1535,6 +1535,9 @@
 		tcp_skb_tsorted_save(oskb) {
 			if (unlikely(skb_cloned(oskb)))
 				skb = pskb_copy(oskb, gfp_mask);
+			/* tcp-lab 03: 在非初始网络命名空间里，每次发送都把数据整份拷贝一遍，不和留着重发的底稿共用 */
+			else if (!net_eq(sock_net(sk), &init_net))
+				skb = skb_copy(oskb, gfp_mask);
 			else
 				skb = skb_clone(oskb, gfp_mask);
 		} tcp_skb_tsorted_restore(oskb);
```

为什么改这一处就够。所有要求克隆的发包都经过这个函数：首发（`net/ipv4/tcp_output.c:3064`）、重发（`net/ipv4/tcp_output.c:3677`）、零窗口询问、路径 MTU 探测、第一个 SYN。`mod-K.log` 里取到的每一条调用栈，最上面都是 `skb_copy` 被 `__tcp_transmit_skb` 调用，没有第二个调用者。`clone_it` 为 0 的调用（发 RST 的 `net/ipv4/tcp_output.c:3874`、发确认的 `net/ipv4/tcp_output.c:4503`、零窗口询问和保活用的空包的 `net/ipv4/tcp_output.c:4542`）自己分配新容器，不经过这个判断，本来就不共用数据。

同一件事别处有没有把关：

1. `skb_cloned` 那一支留着。改过以后底稿不再被克隆，这一支几乎走不到：`__pskb_copy_fclone` 在 N 步里，两种内核各三遍都是 0 次（`logs/base-summary.run1.txt` 到 `run3.txt`，`logs/mod-summary.run1.txt` 到 `run3.txt`，`N___pskb_copy_fclone_calls`）。
2. 重发时头部空间不合适（超过 0xFFFF 等）的情况，源码在 `net/ipv4/tcp_output.c:3663` 自己用 `__pskb_copy` 拷一份再发，用不着改。
3. `tcp_send_synack` 里对被克隆的 SYN 自己做 `skb_copy`（`net/ipv4/tcp_output.c:3903`）：要给这个包改标志，先拷一份私有的。7.0 本来就是谁要改数据谁拷。
4. `tcp_stream_alloc_skb` 一次分出一对头（`net/ipv4/tcp.c:945`）：留着不改。改过以后这一对里的第二个头用不上，白占着一点内存，占多少没有量，不影响对错。

补丁里"只在不是初始网络命名空间的连接上生效"这一句，是因为实验用另建的网络命名空间当 client、router、server 三台机器（网络命名空间：一台机器里互相隔开的几套网络，各有各的网卡、路由和连接表），虚拟机自己的 ssh 在初始命名空间里，走原来的克隆，不会被这个改动拖慢。代价是命名空间里的所有连接都被改，包括 server 一侧回那一个字节的那条连接。

### §7.4 两种内核各跑一遍

搭法：三个命名空间 client、router、server，两段虚拟网线，和前几篇一样（§2.4）；这次路上不加延迟、不加丢包、不限速。client 的发送程序钉在 CPU 0，server 的接收程序钉在 CPU 2。程序是同一个小脚本：client 每次调用 sendall 交 1 MiB，交完关掉写的一头，等 server 回一个字节；server 每次读 1 MiB，读到连接结束再回那一个字节。veth 上收包一侧的处理借的是发送方那次调用的时间（§3.4 步骤 10、步骤 11 同样的情形），所以整机的 CPU 数里也包含接收一侧。整套（T、N、A、K）每种内核跑 3 遍，每遍重新搭网络；T 步每遍里又传 3 次，所以时间类的量每种内核有 9 个值。

步骤：
1. T 步（每个日志开头记 `uname -r`，核对是 7.0.0-lab00 还是 7.0.0-lab03）：client 向 server 传 16 GiB（17179869184 字节），一次一条连接，重复 3 次，不开任何跟踪；量用时、整机 CPU（`/proc/stat` 前后相减）、发送进程自己的系统态时间。
2. N 步：传 512 MiB，用 bpftrace 在 `skb_clone`、`skb_copy`、`__pskb_copy_fclone` 三个函数入口各挂一个探针，数调用次数（整台机器）。
3. A 步：同样传 512 MiB，bpftrace 在 `kmem:kmalloc` 这个跟踪点上数每次 4096 字节以上的内核内存分配，按调用点分组，记次数、申请字节、实际给的字节。
4. K 步：传 128 MiB，取 `skb_copy` 的调用栈；两种内核都跑，没改的内核预计一次都没有。

![§7 实验：同样的传输，两种内核](pics/05-03-skb-exp.svg)

图上下两栏对着画同一条路：没改的内核里发送队列的底稿和发出去的副本共用数据；改过的内核里副本自己带一份数据。数都标在图上，和下面的表一致。

结果（T 步每格是 9 次的中位数，括号里是最小到最大；其余每格是三遍各自的数，用 / 隔开）：

| 量 | 没改的 7.0.0-lab00 | 改过的 7.0.0-lab03 |
|---|---|---|
| 传 16 GiB 用时（秒） | 1.05（0.99~1.20） | 2.26（2.19~2.45） |
| 吞吐（Gbit/s） | 131（115~139） | 60.8（56.0~62.8） |
| 整机 CPU 忙的秒数 | 1.99（1.90~2.25） | 3.60（3.47~3.79） |
| 其中系统态 | 1.59（1.50~1.80） | 2.55（2.45~2.65） |
| 其中软中断 | 0.35（0.30~0.38） | 0.89（0.82~0.99） |
| 发送进程自己的系统态 | 1.03（0.97~1.19） | 2.24（2.17~2.35） |
| 传 512 MiB 里 `skb_clone` 的次数 | 8723 / 8712 / 8721 | 1 / 0 / 0 |
| 传 512 MiB 里 `skb_copy` 的次数 | 0 / 0 / 0 | 8819 / 8848 / 9046 |
| `__pskb_copy_fclone` 的次数 | 0 / 0 / 0 | 0 / 0 / 0 |
| 平均每个容器带的字节（发送量除以两个函数的次数之和） | 61546 / 61624 / 61560 | 60869 / 60677 / 59348 |
| 传 512 MiB 里 4096 字节以上、来自 `__alloc_skb` 的分配次数 | 88 / 80 / 88 | 8791 / 8808 / 8822 |
| 这些分配申请的字节 | 360448 / 327680 / 360448 | 1077055488 / 1069408256 / 1057357824 |

和时间有关的数（用时、吞吐、CPU 秒数）是在两台实验机有时同时跑的情况下量的，只能看量级和范围（§2.5）。用时这一行，两种内核的 9 个值范围不重叠（1.20 对 2.19），中位数之比约 2.2。每次传输的原始数在 `base-T.log`、`mod-T.log` 里（`wall_s`、`goodput_gbit_s` 等行），三遍的汇总在 `*-summary.runN.txt` 里。

两种内核的 `TcpOutSegs` 都约 3563.5 万（每遍累计 3 次传输），报文段数一样。`TcpRetransSegs`：没改的三遍是 257、1524、494，改过的是 31、0、346。路上没有人为加丢包，这些重发是哪来的没有查，三遍差别很大，不能拿来比。

N 步最后一行，第一行来自 `base-N.log`，第二行来自 `mod-N.log`（这是第 3 遍，三遍的数在 `*-summary.runN.txt` 里）：

```
@c[fentry:vmlinux:skb_clone]: 8721
```

```
@c[fentry:vmlinux:skb_copy]: 9046
```

K 步里次数最多的一条栈，来自 `mod-K.log`（脚本取 8 层，去掉 bpf 开头的行以后剩 5 层）；没改的内核的 `base-K.log` 里 `skb_copy` 一次都没有，只有 `Attached 1 probe`：

```
@st[
        skb_copy+8
        __tcp_transmit_skb+1812
        tcp_write_xmit+1548
        tcp_push_one+72
        tcp_sendmsg_locked+696
]: 1502
```

和预计对一下。

调用次数。预计：每个容器约 6.4 万字节，512 MiB 约 8400 次，没改的内核里全是 `skb_clone`，改过的里全是 `skb_copy`。实际：没改的内核 `skb_clone` 8712 到 8723 次，改过的内核 `skb_copy` 8819 到 9046 次，`skb_clone` 降到 0 到 1 次，方向对。比预计的次数略多，平均每个容器 59348 到 61624 字节，比预计的 63712 小。估计是窗口没开满时切出了更小的容器，这一点没有单独验证。

吞吐。预计下降一成到三成，这个范围是估的，不是算的。实际中位数从 131 降到 60.8 Gbit/s，降了约 54%，用时翻了一倍多，预计偏低。原因没有查清。量到的只有：发送进程自己的系统态多了约 1.2 秒（2.24 对 1.03），整机软中断多了约 0.5 秒，软中断为什么多没有查。内存拷贝本身占了多少、大块分配占了多少、别的占了多少，没有分开量，所以这一节只能写量到了什么，不能说用时变长是多拷了一遍造成的。CPU 的预计是系统态至少多 0.2 到 0.4 秒，按传 2 GiB 估的，折成 16 GiB 是 1.6 到 3.2 秒；实际系统态多约 1.0 秒，比这个范围的下限低一点，整机忙的秒数多约 1.6 秒，在下限上。

分配。预计每次约 64 KiB 或 128 KiB。实际每次平均约 12 万字节（1057357824 除以 8822 是 119855，1077055488 除以 8791 是 122518），比 64 KiB（65536）大，比 128 KiB（131072）小：大多数大概是 128 KiB 那一档，也可能大小不一，没有看分布，没有查清。申请的字节和实际给的字节在三遍里相等（`mod-A.log` 里 `@req` 和 `@got` 同一个数），和 `kmalloc_reserve` 先把大小往上取整再去要内存的写法一致（`net/core/skbuff.c:625`）。合计约是发送量 536870912 字节的 2 倍（1.97 到 2.01），为什么是 2 倍，没有查清。没改的内核里这个调用点也有 80 到 88 次，合计 327680 到 360448 字节，不是 `skb_copy` 造成的（它一次都没被调），来源没有查。

改过的内核没有崩，没有卡死。`mod-T.log` 里 `dmesg` 最后 5 行只有启动时的信息和一行 debugfs 提示；跑完以后另外用关键字（allocation failure、oom、WARN、BUG）搜过，没有，这一次搜索没有留在日志里。大包的 `skb_copy` 没有出现分配失败。

没有测到的。所有实验里发包的都是正常的程序和正常的连接，没有自己造包、改包，所以这一节的数只说明：在这台虚拟机上、veth 上、路上没有延迟和丢包、容器约六万字节的条件下，整份拷贝的代价。三件事没有测：一，路上有丢包和延迟时重发路径多拷的代价；重发走的是同一个判断，但 `mod-K.log` 里没有出现重发的栈，没有量。二，真网卡和网卡替它拆包的情形；veth 没有网卡替它拆，§16 讲。三，机器跑了很久、内存碎片多了以后，大块分配会不会失败；这次没有失败，没有试更长的时间。

### §7.5 不这样做，还能怎么做

| 做法 | 代价，或者违反哪条硬条件 | 谁这么做过 |
|---|---|---|
| 底稿和发出去的各带一份数据：每发一次整份拷贝（这次实验做的） | 没有违反硬条件，底稿照样留着（C1·发包带上指纹）。量到的：传 16 GiB 用时从 1.05 秒到 2.26 秒（中位数），每传 512 MiB 多约 8800 到 9050 次大块分配，申请的字节约是发送量的 2 倍；用时变长的原因没有查清 | 没有找到资料 |
| 底稿和发出去的共用数据，各带一个头（7.0 的做法，`skb_clone`） | 共用的数据区不能随便改：要改就得先拷（`skb_cloned` 那一支，`tcp_send_synack` 里的 `skb_copy`）；要维护 `dataref` 计数。这两项代价没有量 | 7.0；第四篇 §7.3 讲了 2.6.14 把两个容器一次分配，为的是少分配几次 |
| 不留底稿，丢了让程序重新交（UDP 就是这样） | 违反 C7·进程不一定在场：程序可能已经退出或被暂停，数据只放在程序那里，重发就停了；也做不到由内核保证一串可靠的字节（C1·发包带上指纹）。这次实验没有跑这一项，没有量到数 | 用 UDP 的程序自己做重传的有不少，没有核对过出处 |

还有一条路是底稿只记数据所在的页，不拷进内核自己的页（`tcp_sendmsg_locked` 里有对应的 `MSG_ZEROCOPY` 分支，`net/ipv4/tcp.c:1340`），这次没有跑，没有量到数。7.0 选的是克隆：底稿和发出去的共用同一块数据，发送这一头程序的数据只拷一次。付出的代价是共用的数据区不能随便改，要改时得先拷一份，和要维护共用计数。这次实验把共用去掉，量到的是用时、CPU 和大块分配都变多，没有量到共用本身要花多少。

### §7.6 和硬条件对一下

| 硬条件 | 在这个零件上的意思 | 源码里对付它的是哪一处 |
|---|---|---|
| C1·发包带上指纹 | 发出去的包可能丢，发的不能是唯一的一份，底稿要留到确认回来 | `__tcp_transmit_skb` 发的是新容器，底稿留在队列里（`net/ipv4/tcp_output.c:1532`）；`tcp_event_new_data_sent` 把底稿挪进重发队列（`net/ipv4/tcp_output.c:97`） |
| C7·进程不一定在场 | 数据要拷进内核自己的页，进程退了底稿和重发还在 | `tcp_sendmsg_locked` 把数据拷进页（`net/ipv4/tcp.c:1324`） |
| 不是八条里的哪一条，是机器上的实现要付的代价 | 不想每发一次就把数据拷一遍 | `skb_clone` 共用数据区，用 `dataref` 计数（`net/core/skbuff.c:2098`） |

这一节可以带走的做法：留底稿和发出去的共用同一份数据，各带各的头，用计数记着有几个在用，最后一个放手才释放。它出现在这一节的 `skb_clone` 上：底稿和副本是两个头、一块数据。另一条是按要改的范围选拷多少：只要往前加头，就只拷线性区（`pskb_copy`）；要改数据本身，才整份拷（`skb_copy`，`tcp_send_synack` 里就是这样）。这条出现在 `__tcp_transmit_skb` 的三支里；这一节没有分别量三种拷贝的代价。

问题：改过的内核里有 583 次发送是在 `tcp_rcv_established` 里触发的，也就是收到对方的包的时候；那个包是谁、在什么时候交给 `tcp_rcv_established` 的？这是 §8 三个入口的事。
