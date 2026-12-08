# 03 skb：包的容器：调研记录

## 一句话

包的容器（sk_buff）在 7.0 里是一个固定大小的头加一块数据区；TCP 发包时，发送队列里留着一份"底稿"，真正发出去的是 `skb_clone` 克隆出来的第二个容器，两个容器共用同一块数据，所以发一个包不用拷数据。这次改的是 `net/ipv4/tcp_output.c` 的 `__tcp_transmit_skb` 里那一处 `skb_clone`：在非初始网络命名空间里改成 `skb_copy`，每发一次（包括重发）都把整个包的数据再拷一遍。预计结果：数据一样能发完，但每个包多一次内存拷贝和一次大块内存分配，发送方的 CPU 时间变多，吞吐变低；`skb_clone` 的调用次数降到接近 0，`skb_copy` 的调用次数升到和原来 `skb_clone` 差不多。

## 结构

下表的行号都在 7.0 源码里核对过。

| 结构体 | 字段 | 位置 | 白话 |
|---|---|---|---|
| sk_buff | `len` | `include/linux/skbuff.h:934` | 这个包一共有多少字节数据（线性区里的加上页里的） |
| sk_buff | `data_len` | `include/linux/skbuff.h:935` | 其中放在页里（不在线性区）的字节数；非 0 就说明容器是"非线性"的（`skb_is_nonlinear`，`include/linux/skbuff.h:2526-2529`） |
| sk_buff | `head`、`data` | `include/linux/skbuff.h:1094-1095` | 线性区的起点，和当前数据的起点；各层加头就是把 `data` 往前挪（`__skb_push`） |
| sk_buff | `tail`、`end` | `include/linux/skbuff.h:1092-1093` | 当前数据的终点，和线性区的终点；7.0 里这两个在 64 位机器上是相对 `head` 的偏移（`skb_end_offset` 返回 `skb->end`，`include/linux/skbuff.h:1727-1730`） |
| sk_buff | `truesize` | `include/linux/skbuff.h:1096` | 这个容器实际占的内存，计入连接的发送内存（`refcount_add(skb->truesize, &sk->sk_wmem_alloc)`，`net/ipv4/tcp_output.c:1601`） |
| sk_buff | `users` | `include/linux/skbuff.h:1097` | 容器自己的引用计数 |
| sk_buff | `cloned` | `include/linux/skbuff.h:955` | 1 表示这块数据区可能被别的容器共用 |
| sk_buff | `fclone` | `include/linux/skbuff.h:957` | 这个容器是不是"两个一起分配"的那一对里的一个（见 `net/core/skbuff.c` 的 `skb_clone`） |
| sk_buff | `cb[48]` | `include/linux/skbuff.h:918` | 各层自己用的备注区；TCP 在里面放序号、标志、发送时间（`TCP_SKB_CB`，`include/net/tcp.h:1106`） |
| sk_buff | `sk`、`destructor` | `include/linux/skbuff.h:906`、`923` | 这个容器算在哪条连接名下，和释放时要调的函数；`skb_copy` 不复制 `sk`（`net/core/skbuff.c:1557-1560` 的 `__copy_skb_header` 里写着 "We do not copy old->sk"） |
| skb_shared_info | `nr_frags`、`frags[]` | `include/linux/skbuff.h:596`、`628` | 放在内存页里的那部分数据：一个数组，每格记页、页内偏移、长度 |
| skb_shared_info | `gso_size`、`gso_segs`、`gso_type` | `include/linux/skbuff.h:598`、`600`、`606` | 这个大容器里装了几个包的数据、每个多大（发送时由网卡或内核拆开） |
| skb_shared_info | `dataref` | `include/linux/skbuff.h:612` | 数据区被几个容器共用，克隆一次加 1 |

数据区的末尾紧跟着 skb_shared_info（`skb_shinfo()` 宏取的就是 `skb_end_pointer`，`include/linux/skbuff.h:1783`），所以"数据区"和"共用的那部分描述"是在同一块内存里；克隆出来的第二个容器自己有 sk_buff 头，但 `head`、`data`、`end` 指向同一块数据区。

`include/linux/skbuff.h:593-612`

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

共用的部分：`dataref` 在 `skb_shared_info` 里，不在 sk_buff 里。

`include/linux/skbuff.h:628-628`

```c
	skb_frag_t	frags[MAX_SKB_FRAGS];
```

`include/linux/skbuff.h:934-935`

```c
	unsigned int		len,
				data_len;
```

`include/linux/skbuff.h:1092-1097`

```c
	sk_buff_data_t		tail;
	sk_buff_data_t		end;
	unsigned char		*head,
				*data;
	unsigned int		truesize;
	refcount_t		users;
```


TCP 的数据一般放在页里，不放在线性区。发送方 `tcp_sendmsg_locked` 先用 `tcp_stream_alloc_skb` 要一个容器：

`net/ipv4/tcp.c:940-964`

```c
struct sk_buff *tcp_stream_alloc_skb(struct sock *sk, gfp_t gfp,
				     bool force_schedule)
{
	struct sk_buff *skb;

	skb = alloc_skb_fclone(MAX_TCP_HEADER, gfp);
	if (likely(skb)) {
		bool mem_scheduled;

		skb->truesize = SKB_TRUESIZE(skb_end_offset(skb));
		if (force_schedule) {
			mem_scheduled = true;
			sk_forced_mem_schedule(sk, skb->truesize);
		} else {
			mem_scheduled = sk_wmem_schedule(sk, skb->truesize);
		}
		if (likely(mem_scheduled)) {
			skb_reserve(skb, MAX_TCP_HEADER);
			skb->ip_summed = CHECKSUM_PARTIAL;
			INIT_LIST_HEAD(&skb->tcp_tsorted_anchor);
			return skb;
		}
		__kfree_skb(skb);
	} else {
		if (!sk->sk_bypass_prot_mem)
```


这个容器的线性区只有 `MAX_TCP_HEADER` 那么大（`include/net/tcp.h:72`，`L1_CACHE_ALIGN(128 + MAX_HEADER)`），并且用 `skb_reserve` 把这段全留给各层的头；用户的数据则是拷进 `sk_page_frag(sk)` 给的页，再用 `skb_fill_page_desc` 记到 `frags[]` 里：

`net/ipv4/tcp.c:1296-1301`

```c
			bool merge = true;
			int i = skb_shinfo(skb)->nr_frags;
			struct page_frag *pfrag = sk_page_frag(sk);

			if (!sk_page_frag_refill(sk, pfrag))
				goto wait_for_space;
```

`net/ipv4/tcp.c:1324-1339`

```c
			err = skb_copy_to_page_nocache(sk, &msg->msg_iter, skb,
						       pfrag->page,
						       pfrag->offset,
						       copy);
			if (err)
				goto do_error;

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


这一页的大小是 `PAGE_SIZE << SKB_FRAG_PAGE_ORDER`，`SKB_FRAG_PAGE_ORDER` 是 `get_order(32768)`（`include/net/sock.h:3053`；用法在 `net/core/sock.c:3143-3151`），也就是一页 32 KiB（分到的话）。所以一个 64 KiB 左右的大容器，线性区几乎是空的，数据在两三个页里。这一点决定了：`skb_clone` 和 `pskb_copy` 都不碰页里的数据，只有 `skb_copy` 才会把页里的数据拷一遍。

## 主路径

调用链（发送方向，数据第一次发出去）：

- `tcp_sendmsg`（`net/ipv4/tcp.c:1460`）：拿锁，调
- `tcp_sendmsg_locked`（`net/ipv4/tcp.c:1130`）：攒容器，把数据拷进页（上面两段摘录），然后 `tcp_push`（`net/ipv4/tcp.c:751`）
- `__tcp_push_pending_frames`（`net/ipv4/tcp_output.c:3237`）：调
- `tcp_write_xmit`（`net/ipv4/tcp_output.c:2966`）：逐个检查能不能发（见第 08 项），然后第 3064 行 `tcp_transmit_skb(sk, skb, 1, gfp)`，第三个参数 1 表示"克隆了再发"
- `tcp_transmit_skb`（`net/ipv4/tcp_output.c:1708`）→ `__tcp_transmit_skb`（`net/ipv4/tcp_output.c:1512`）：克隆那一处在 1532-1548 行
- 发完回到 `tcp_write_xmit`，调 `tcp_event_new_data_sent`（`net/ipv4/tcp_output.c:89`），把"底稿"从 `sk_write_queue` 摘下来插进 `tcp_rtx_queue`（第 97-98 行），等对方确认。

重发的路径：`__tcp_retransmit_skb`（`net/ipv4/tcp_output.c:3552`）在 3677 行也调 `tcp_transmit_skb(sk, skb, 1, GFP_ATOMIC)`，进的是同一个 `__tcp_transmit_skb`，所以改这一处，首发和重发一起改了。

最要紧的函数一：`__tcp_transmit_skb` 里的克隆那一段。

`net/ipv4/tcp_output.c:1532-1548`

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


这一段做的事：`clone_it` 为真时，`skb` 参数其实是"底稿"，先存进 `oskb`；然后拿一个新容器代替它。默认是 `skb_clone`：新容器是第二个 sk_buff 头，数据区共用。只有"底稿已经被别人克隆着"（`skb_cloned(oskb)`，也就是 `dataref` 不是 1）时才用 `pskb_copy`，因为后面要在新容器上往前加 TCP 头，加头要改数据区开头的内容，数据区被共用时不能直接改。`tcp_skb_tsorted_save` 这对宏（`include/net/tcp.h:2171-2177`）只是暂时把 `_skb_refdst` 清 0 再恢复，免得复制路由缓存的引用。后面所有的加头、算校验和、交给 IP 层，都在新容器上做，底稿原样留在发送队列里等确认。

这一段为什么这么写：对着 C1·发包带上指纹，包可能丢，所以发出去的那一份不能是唯一的一份，底稿要一直留到收到确认。每发一个包都留一份底稿，如果底稿和发出去的各有一份数据，就要拷两遍；用克隆让两个容器共用数据，就只拷程序交来的那一次。第四篇 §7 引的 2005 年 David Miller 的提交说明（"两个容器一次分配"）讲的是同一件事的另一半：克隆很频繁，所以把两个容器的内存一次分好（`alloc_skb_fclone`，用在 `tcp_stream_alloc_skb` 的 `net/ipv4/tcp.c:945`）。

最要紧的函数二：三个拷贝函数各拷什么。先看现在用的 `skb_clone`：

`net/core/skbuff.c:2098-2125`

```c
struct sk_buff *skb_clone(struct sk_buff *skb, gfp_t gfp_mask)
{
	struct sk_buff_fclones *fclones = container_of(skb,
						       struct sk_buff_fclones,
						       skb1);
	struct sk_buff *n;

	if (skb_orphan_frags(skb, gfp_mask))
		return NULL;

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
}
```


只分配一个 sk_buff 头（要么用事先配好的第二个，要么从 `skbuff_cache` 要），数据区一个字节不拷；`__skb_clone`（`net/core/skbuff.c:1608-1639`）把 `len`、`data_len`、`head`、`data`、`tail`、`end` 全原样抄过去，再 `atomic_inc(&(skb_shinfo(skb)->dataref))`，并且把原来那个也标上 `cloned = 1`。

再看这次要换成的 `skb_copy`：

`net/core/skbuff.c:2178-2206`

```c
struct sk_buff *skb_copy(const struct sk_buff *skb, gfp_t gfp_mask)
{
	struct sk_buff *n;
	unsigned int size;
	int headerlen;

	if (!skb_frags_readable(skb))
		return NULL;

	if (WARN_ON_ONCE(skb_shinfo(skb)->gso_type & SKB_GSO_FRAGLIST))
		return NULL;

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
}
```


这一段做的事：按"线性区加上页里的数据"的总和（`skb_end_offset(skb) + skb->data_len`，第 2191 行）新分配一块线性的数据区；`skb_put(n, skb->len)` 把新容器的 `len` 设成原来的；`skb_copy_bits(skb, -headerlen, n->head, headerlen + skb->len)` 把线性区和所有页里的数据全部拷进这一块线性区；`skb_copy_header` 把 `cb`、`gso_size` 等抄过去。结果：新容器的 `data_len` 是 0，数据全在线性区里，和原容器没有任何共用。函数的注释（`net/core/skbuff.c:2171`）自己写着"as by-product this function converts non-linear &sk_buff to linear one"。

中间那个 `pskb_copy` 在 7.0 里是 `__pskb_copy` 的包装（`include/linux/skbuff.h:3810-3814`），最后调 `__pskb_copy_fclone`：

`net/core/skbuff.c:2226-2245`

```c
struct sk_buff *__pskb_copy_fclone(struct sk_buff *skb, int headroom,
				   gfp_t gfp_mask, bool fclone)
{
	unsigned int size = skb_headlen(skb) + headroom;
	int flags = skb_alloc_rx_flag(skb) | (fclone ? SKB_ALLOC_FCLONE : 0);
	struct sk_buff *n = __alloc_skb(size, gfp_mask, flags, NUMA_NO_NODE);

	if (!n)
		goto out;

	/* Set the data pointer */
	skb_reserve(n, headroom);
	/* Set the tail pointer and length */
	skb_put(n, skb_headlen(skb));
	/* Copy the bytes */
	skb_copy_from_linear_data(skb, n->data, n->len);

	n->truesize += skb->data_len;
	n->data_len  = skb->data_len;
	n->len	     = skb->len;
```

`net/core/skbuff.c:2247-2271`

```c
	if (skb_shinfo(skb)->nr_frags) {
		int i;

		if (skb_orphan_frags(skb, gfp_mask) ||
		    skb_zerocopy_clone(n, skb, gfp_mask)) {
			kfree_skb(n);
			n = NULL;
			goto out;
		}
		for (i = 0; i < skb_shinfo(skb)->nr_frags; i++) {
			skb_shinfo(n)->frags[i] = skb_shinfo(skb)->frags[i];
			skb_frag_ref(skb, i);
		}
		skb_shinfo(n)->nr_frags = i;
	}

	if (skb_has_frag_list(skb)) {
		skb_shinfo(n)->frag_list = skb_shinfo(skb)->frag_list;
		skb_clone_fraglist(n);
	}

	skb_copy_header(n, skb);
out:
	return n;
}
```


它只拷线性区（`skb_headlen(skb) + headroom`，`skb_copy_from_linear_data`），页里的数据只是把 `frags[]` 这几格抄过来并给每个页加引用（`skb_frag_ref`），不拷页里的数据。所以三个函数的区别：

| 函数 | 新分配 | 线性区 | 页里的数据 | 和原容器共用 |
|---|---|---|---|---|
| `skb_clone` | 一个 sk_buff 头 | 不拷 | 不拷 | 整块数据区（`dataref` 加 1） |
| `pskb_copy` | 头加一块线性区 | 拷 | 不拷，只给页加引用 | 页 |
| `skb_copy` | 头加一块够装全部数据的线性区 | 拷 | 拷进线性区 | 什么也不共用 |

TCP 发送的数据在页里（见上面"结构"），线性区只有头的空地，所以 `pskb_copy` 几乎不会多拷数据（拷的只是几十字节的头和 `frags[]` 的描述），只有 `skb_copy` 才会真的多拷一遍数据。这就是为什么这次换成 `skb_copy`，不是 `pskb_copy`。

## 改的那一处

文件：`net/ipv4/tcp_output.c`，函数 `__tcp_transmit_skb`，原第 1536-1539 行。任务单写的是 1537-1539；实际 `skb_clone(oskb, ...)` 在 1539，`else` 在 1538，`if (unlikely(skb_cloned(oskb)))` 在 1536。

原来：

```
if (unlikely(skb_cloned(oskb)))
	skb = pskb_copy(oskb, gfp_mask);
else
	skb = skb_clone(oskb, gfp_mask);
```

改成：在 `else` 前面插一个 `else if (!net_eq(sock_net(sk), &init_net))`，条件成立就 `skb = skb_copy(oskb, gfp_mask);`，否则落到原来的 `skb_clone`。补丁共加 3 行（一行注释、两行代码）。

为什么改这一行就够：所有"首发"和"重发"的数据包都经过这里：`tcp_write_xmit` 的 3064 行（首发）、`__tcp_retransmit_skb` 的 3677 行（重发），另外 `tcp_mtu_probe` 的 2777 行（路径 MTU 探测）和 `tcp_write_wakeup` 的 4588 行（窗口探测）也是 `clone_it` 为 1。只有 `clone_it` 为 0 的调用（纯 ACK、`tcp_send_ack` 之类，第 3874、4503、4542 行）自己分配新容器，不经过这个分支，它们本来就不共用数据。

同一件事在别处还有没有把关的代码：

- `skb_cloned(oskb)` 那个分支（第 1536 行）：留着。它只在底稿被别人克隆着的时候走，改了以后底稿从来不被克隆，所以实验里几乎走不到。
- `__tcp_retransmit_skb` 里（`net/ipv4/tcp_output.c:3655-3677`）有一处在头部空间超过 0xFFFF 时用 `__pskb_copy` 自己拷一份再发，用不着改。
- `tcp_send_synack`（`net/ipv4/tcp_output.c:3889`）里 3899-3910 行，对"被克隆的 SYN"自己做 `skb_copy`，用不着改。
- `tcp_stream_alloc_skb` 用 `alloc_skb_fclone` 事先配一对容器（`net/ipv4/tcp.c:945`）：留着不改。改了以后这一对里的第二个容器用不上，白白占着，这是改动带来的一点额外开销，不影响对错。

改了以后可能的副作用：

- 内核崩：`skb_copy` 里有 `BUG_ON(skb_copy_bits(...))`（`net/core/skbuff.c:2202`），只在容器自己的长度和数据对不上时才会触发，正常的 TCP 发送容器不会；`WARN_ON_ONCE(... SKB_GSO_FRAGLIST)` 针对的是 fraglist 的 GSO，TCP 发送不产生。`skb_frags_readable` 为假时（页是设备内存）`skb_copy` 返回 NULL，走 `-ENOBUFS`；实验不涉及。
- 内存：`skb_copy` 要一块线性区装下全部数据，约 64 KiB 加头；`__alloc_skb` 通过 `kmalloc_reserve` 向上取整（`net/core/skbuff.c:625-629`），超过 64 KiB 就可能取到 128 KiB 的连续内存（我没有在源码里查到向上取整到多少，见"待核"）。分配失败时 `kmalloc_reserve` 会再试一次用保留内存（第 641-644 行）；还失败就返回 `-ENOBUFS`，`tcp_write_xmit` 在 3064 行 `break`，这一轮不发，之后由别的事件再触发。大块分配失败会让吞吐更差，但不会把连接弄坏。
- `truesize`：新容器的 `truesize` 比共用页的那种大，`refcount_add(skb->truesize, &sk->sk_wmem_alloc)` 加得多，会让这条连接更早碰到"本机排队太多就先别发"的判断（`tcp_small_queue_check`，定义在 `net/ipv4/tcp_output.c:2835`，调用在 3050 行；我没有逐行读它）。
- ssh：条件写成"不是初始网络命名空间"，虚拟机自己的 ssh 在初始命名空间里，走原来的 `skb_clone`，不受影响。

编译要注意的：

- `skb_copy`：`struct sk_buff *skb_copy(const struct sk_buff *skb, gfp_t priority);`，声明在 `include/linux/skbuff.h:1441`，两个参数；`oskb` 是非 const 指针传进去没问题。
- `net_eq(const struct net *, const struct net *)`：`include/net/net_namespace.h:302`（有网络命名空间时）和 :332（没有时恒真，那样 `!net_eq(...)` 恒假，补丁等于没改，实验用的内核开了网络命名空间）。
- `sock_net(sk)`：`include/net/sock.h:706`，这个文件里本来就大量使用（例如 `net/ipv4/tcp_output.c:107`）。
- `init_net`：`include/net/net_namespace.h:209` 里 `extern struct net init_net;`；`tcp_output.c` 靠 `include/net/sock.h` 间接带进 `net_namespace.h`，我没有逐层核对头文件包含链，编译时如果报 `init_net` 未声明，加 `#include <net/net_namespace.h>`。
- 注释放在 `if` 和 `else if` 之间是合法的 C。补丁已用 `patch -p1 --dry-run` 验过能打上。

## 实验设计

拓扑：client（10.0.1.2）、router（10.0.1.1 / 10.0.2.1，开转发）、server（10.0.2.2），两对 veth，搭法照抄第三篇的 `setup`，不加延迟、丢包、限速。client 的发送进程钉在 CPU 0，server 的接收进程钉在 CPU 2。

步骤（`run.sh` 里的 T、N、K 三步）：

1. T：client 向 server 传 2 GiB，每次一个连接，重复 3 次，不开任何跟踪。量：从开始发到收到对方"收完了"的回话的时间（`time.monotonic()`），换算成吞吐；整台机器在这段时间里的 CPU 忙的秒数、其中系统态和软中断的秒数（`/proc/stat` 前后相减）；发送进程自己的系统态时间（`getrusage`）；`TcpOutSegs`、`TcpRetransSegs`。取三次的中位数。
2. N：传 512 MiB，同时用 bpftrace 数 `skb_clone`、`skb_copy`、`__pskb_copy_fclone` 被调了多少次。这一步单独做是因为跟踪本身占 CPU，不能和第 1 步混在一起量。
3. K：传 128 MiB，取 `skb_copy` 的调用栈，确认调用者是 `__tcp_transmit_skb`。

预计的数（没有实测，都是预计）：

- 每个大容器带多少数据：链路 MTU 1500，TCP 选项里有时间戳（12 字节），所以一个包的数据是 1500 - 20 - 20 - 12 = 1448 字节。`tcp_xmit_size_goal`（`net/ipv4/tcp.c:971-990`）把容器大小限到 `sk_gso_max_size`（veth 默认 65536，`GSO_LEGACY_MAX_SIZE`，`include/linux/netdevice.h:2431`，我没有在虚拟机里查这台机器上的实际值），取整到整段数：65536 / 1448 = 45.3，取 45；但 `tcp_bound_to_half_wnd` 和 `MAX_TCP_HEADER` 等还会再压一点，所以按 44 段估：44 × 1448 = 63712 字节。
- 调用次数：2 GiB = 2147483648 字节，除以 63712，约 33700 次。没改的内核：`skb_clone` 约 33700 次，`skb_copy` 约 0 次。改过的：`skb_clone` 约 0 次，`skb_copy` 约 33700 次。传 512 MiB 的 N 步按同样算法预计约 8400 次。实际会比这个多一些：开头窗口小的时候容器小，之后只要有一个窗口没开满就会切出更小的容器。
- 多拷的字节：每次 `skb_copy` 拷约 63712 字节，合计 2147483648 字节，等于 2 GiB，和程序交的数据量一样。没改的内核里一份数据被拷两次（发送方从程序到内核，接收方从内核到程序；第三篇 §2.3 同一结论），改过之后三次。多拷的时间按内存拷贝速度估：5 GB/s 约 0.43 秒，10 GB/s 约 0.21 秒（2.147 / 5、2.147 / 10）。这台虚拟机的内存拷贝速度我不知道，所以这只是量级。
- 分配：每次 `skb_copy` 要约 64 KiB 的线性区，向上取整可能是 128 KiB，33700 次约 4.2 GB 的大块内存进出。这一项的 CPU 代价没法从源码算出来，要靠实验看。
- 吞吐：veth 不拆大包，收发两端的内核处理都在发送方所在 CPU 上串着跑（第三篇的已知现象），所以发送方的 CPU 是瓶颈。多出来的拷贝和分配直接加在这条线上，预计吞吐下降一成到三成，这个范围是估的，不是算的；系统态 CPU 秒数预计增加量不少于上面算的 0.2 到 0.4 秒。以实测为准。

会干扰结果的因素：

- veth 上大包不拆，所以收方没有额外开销，也没有按 1448 切开的开销；改动带来的差别基本上就是多一次拷贝加大块分配。
- 发送进程用 Python 的 `sendall`，每次 1 MiB；Python 自己的开销很小，但它占的是 CPU 0，和内核发送路径同一个 CPU，会让两种内核的绝对数偏小，对比不受影响。
- 虚拟机的 4 个 CPU 是宿主机的线程，邻居负载会让单次结果抖动，所以重复 3 次取中位数。
- 内存碎片：改过的内核分大块连续内存，机器刚启动和跑了很久的结果可能不一样；`base` 和 `mod` 应该在同样的状态下各跑一次。
- 本机的 `/proc/stat` 是整台机器的，包括 bpftrace 以外的所有背景活动（T 步里没有开 bpftrace）。

## 不这样做还能怎么做

1. 底稿和发出去的各一份，数据全拷（这次实验做的）。是什么：发送队列里的底稿和每次发出去的那一份各自带一份数据。违反哪条或付出什么代价：没有违反硬条件，C1·发包带上指纹 要求的"留底稿"满足了；代价是每次发送多一次整包拷贝、多一块大分配、多占一倍内存。现实里谁这么做过：没有资料，不知道。
2. 底稿只共用数据，头各一份（现在的做法，`skb_clone`）。是什么：两个容器头，一份数据，`dataref` 计数。代价：加头时数据区不能改，要靠预留的空地（第四篇 §7 讲的 1.3.6 的布局改动就是为了这个），并且发出去的那一份还在设备队列里时，底稿被确认删除要等到引用降到 0。现实里谁这么做过：7.0 就是；2005 年的"两个容器一次分配"是为这条路省分配次数（第四篇 §7 引了提交说明）。
3. 不留底稿，丢了让程序重新交。是什么：内核发完就释放，丢了通知用户程序重新写（UDP 就是这样）。违反：C7·进程不一定在场，进程可能已经退出或者被暂停，数据只放在进程那里重发就停了；也违反 C1·发包带上指纹 在内核里保证一串可靠字节这个目标。现实里谁这么做过：UDP 应用自己做重传（凭记忆，待核）。
4. 底稿不拷数据，只记数据在哪（页的引用）。是什么：发送队列里的容器的 `frags[]` 直接指向程序或文件的页，不拷进内核自己的页，用 `MSG_ZEROCOPY`（`net/ipv4/tcp.c:1340` 有这条分支）或 `sendfile` 这类办法。代价：页要一直保持不变到确认回来，程序不能改，要有完成通知。现实里谁这么做过：凭记忆是 Linux 的零拷贝发送，待核；源码里只确认了 `tcp_sendmsg_locked` 有 `zc == MSG_ZEROCOPY` 这个分支。

## 对上哪条硬条件

C1·发包带上指纹：发出去的包可能丢，所以底稿要留到确认回来，这是容器要被克隆（一份留、一份发）的原因；C7·进程不一定在场：底稿和重发都在内核里，进程退了也能继续，所以数据要拷进内核自己的页里（页是内核分的，不是进程的），不能只引用进程的内存。

## 待核

1. `skb_copy` 在 64 KiB 左右的大小上，`kmalloc_size_roundup` 实际取到多大（我猜是 128 KiB，源码里只看到 `kmalloc_reserve` 调了它，没有读它的实现）。要在虚拟机里用 bpftrace 看 `skb_copy` 的返回值的 `truesize`，或者看 `/proc/slabinfo`。
2. 虚拟机上 veth 的 `gso_max_size` 的实际值，以及 `tcp_xmit_size_goal` 算出来的 `size_goal`；上面的 63712 是估的。
3. 每次 `skb_copy` 的分配会不会因为碎片失败，失败的话 `tcp_write_xmit` 的行为在源码里只看到 3064 行的 `break`，没有读它后面怎么重新触发；要看实验里有没有超时或吞吐特别低的现象。
4. `tcp_small_queue_check` 在 `truesize` 变大后的具体行为没有读，实验里要看 `TcpExtTCPSmallQueueFailure` 一类的计数有没有变。
5. `include/net/net_namespace.h` 在 `tcp_output.c` 里是不是已经被包含，没有逐层核对（编译时才知道）。
6. `fentry:__pskb_copy_fclone` 在这台内核上能不能挂上（函数可能被内联或没有 BTF）；`run.sh` 里已经准备了 kprobe 版作为后备。
7. 第四篇 §7 里"克隆让数据只拷一次"这个因果，原始资料只有 2005 年的提交说明讲分配次数，没有资料直接说克隆是为了不拷数据；这里是从源码行为（`skb_clone` 不拷数据区）得出的，不是引的话。
