# 09 sndbuf：调研记录

## 一句话

TCP 连接的发送缓冲区上限是连接记录（struct sock）里的 `sk_sndbuf`，write 进来的数据挂在发送队列里，算进 `sk_wmem_queued`。`tcp_sendmsg_locked` 每要新开一个包的容器（sk_buff）之前问一句 `sk_stream_memory_free()`：队列已占的字节数 `sk_wmem_queued` 是否已经不小于 `sk_sndbuf`；是，就让 write 等（阻塞）或者返回 EAGAIN（非阻塞）。这次改的就是 `net/ipv4/tcp.c:1261` 这一问，在非初始命名空间里不再问。
预计改过以后：server 不读时，client 的 write 不再停在几十 KB 到几百 KB，而是一直收下去，直到实验自己设的 1.5 GiB 上限。全机的 TCP 内存上限（`tcp_mem`）管不住它：内核在 `__sk_mem_raise_allocated` 里写着"只有当连接自己还没超过 sndbuf 才拒绝"，而去掉第一道以后连接几乎总是已经超过 sndbuf，所以第二道在这条路上基本不拒绝（见"主路径"第 6 段，这是读源码得到的推断，要靠实验确认）。

## 结构

| 结构体 | 字段 | 位置 | 白话 |
|---|---|---|---|
| struct sock | sk_sndbuf | include/net/sock.h:521 | 这条连接发送缓冲区的上限，单位字节。初值来自 `tcp_wmem[1]`，会被自动调大，或被 SO_SNDBUF 固定 |
| struct sock | sk_wmem_queued | include/net/sock.h:479 | 发送队列（待发的和发了没被确认的）里所有包的容器占的字节数，按 truesize 算，包括数据页和容器本身 |
| struct sock | sk_wmem_alloc | include/net/sock.h:480 | 已经交给下层（排队规则、网卡）还没释放的那部分，`ss -m` 里的 t |
| struct sock | sk_forward_alloc | include/net/sock.h:470 | 这条连接已经向全机 TCP 内存预借、还没用掉的额度，`ss -m` 里的 f |
| struct sock | sk_userlocks | include/net/sock.h:437 | 其中 SOCK_SNDBUF_LOCK 位表示程序用 SO_SNDBUF 定死了上限，不再自动调 |
| struct sock | sk_sndtimeo | include/net/sock.h:503 | write 最多等多久（SO_SNDTIMEO），阻塞套接字用 |
| struct sock | sk_write_pending | include/net/sock.h:475 | 正在等发送空间的 write 个数 |
| struct proto | memory_allocated | include/net/sock.h:1355 | 指向全机 TCP 已占内存的计数（单位页），`/proc/net/sockstat` 里 TCP 的 mem 就是它 |
| struct proto | sysctl_mem | include/net/sock.h:1367 | 指向 `tcp_mem` 三个数（单位页）：低、压力、上限 |
| struct proto | stream_memory_free | include/net/sock.h:1350 | TCP 填的回调，指向 `tcp_stream_memory_free`，管"还没发出去的字节"是否太多 |
| struct tcp_sock | write_seq | include/linux/tcp.h:269 | 写进发送队列的最后一个字节的序号加 1 |
| struct tcp_sock | snd_nxt | include/linux/tcp.h:304 | 下一个要发的序号；`write_seq - snd_nxt` 就是"写进来还没发出去"的字节数 |
| struct tcp_sock | notsent_lowat | include/linux/tcp.h:211 | TCP_NOTSENT_LOWAT 的值，0 表示用系统默认 |
| 命名空间的 sysctl | tcp_wmem[0..2] | net/ipv4/tcp.c:5347-5349 | 每条连接的发送缓冲区：最小、初值、自动调整的最大 |
| 全局数组 | sysctl_tcp_mem[0..2] | net/ipv4/tcp.c:305，赋值在 5166-5168 | 全机 TCP 内存：低、压力、上限，单位页 |

`tcp_mem` 在 `ipv4_table` 里（net/ipv4/sysctl_net_ipv4.c:530、560），这张表只登记给初始命名空间（net/ipv4/sysctl_net_ipv4.c:1716），所以是全机共用的一份；`tcp_wmem` 每个命名空间各有一份，新命名空间建立时从初始命名空间复制（net/ipv4/tcp_ipv4.c:3575-3577）。

发送队列里的字节数和上限都在连接记录里：

`include/net/sock.h:479-480`
```c
	int			sk_wmem_queued;
	refcount_t		sk_wmem_alloc;
```

`include/net/sock.h:521`
```c
	int			sk_sndbuf;
```

全机计数和三个上限是挂在 `struct proto` 上的指针，TCP 的那一份在 `net/ipv4/tcp_ipv4.c:3446-3453` 填上：

`include/net/sock.h:1366-1371`
```c
	unsigned long		*memory_pressure;
	long			*sysctl_mem;

	int			*sysctl_wmem;
	int			*sysctl_rmem;
	u32			sysctl_wmem_offset;
```

## 主路径

调用链（write 一个已建立的 TCP 连接）：

1. `SYSCALL_DEFINE3(write, ...)`：fs/read_write.c:748 → `ksys_write` fs/read_write.c:729 → `vfs_write` fs/read_write.c:668 → `new_sync_write` fs/read_write.c:585
2. `sock_write_iter`：net/socket.c:1175 → `sock_sendmsg` net/socket.c:753 → `__sock_sendmsg` net/socket.c:737
3. `inet_sendmsg`：net/ipv4/af_inet.c:858，经 `sk->sk_prot->sendmsg` 到 `tcp_sendmsg`
4. `tcp_sendmsg`：net/ipv4/tcp.c:1460，先 `lock_sock`（占着连接记录）再调
5. `tcp_sendmsg_locked`：net/ipv4/tcp.c:1130。要改的那一行在它里面的 `new_segment:` 标号后面，net/ipv4/tcp.c:1261
6. 过了这一行以后：`tcp_stream_alloc_skb` net/ipv4/tcp.c:940 → `sk_wmem_schedule` include/net/sock.h:1573 → `__sk_mem_schedule` net/core/sock.c:3404 → `__sk_mem_raise_allocated` net/core/sock.c:3286；拷数据时 `tcp_wmem_schedule` net/ipv4/tcp.c:1040、`skb_copy_to_page_nocache` include/net/sock.h:2319
7. 写不进去时：`wait_for_space:` net/ipv4/tcp.c:1411 → `sk_stream_wait_memory` net/core/stream.c:122
8. 数据被对方确认以后：`tcp_ack` 里调 `tcp_clean_rtx_queue`（net/ipv4/tcp_input.c:4366 调用，定义在 3602），它用 `tcp_rtx_queue_unlink_and_free`（net/ipv4/tcp_input.c:3698；定义 include/net/tcp.h:2265）一个个释放，释放时 `tcp_wmem_free_skb`（include/net/tcp.h:329）把 `sk_wmem_queued` 减掉，并把额度还给全机计数。释放以后 `tcp_data_snd_check`（net/ipv4/tcp_input.c:6128 在它里面调 `tcp_check_space`）→ `tcp_new_space`（net/ipv4/tcp_input.c:6094）→ 回调 `sk_stream_write_space`（net/core/stream.c:34）唤醒在等的 write。

第 1 段：`tcp_sendmsg` 先占住连接记录，再进 `tcp_sendmsg_locked`。

`net/ipv4/tcp.c:1460-1469`
```c
int tcp_sendmsg(struct sock *sk, struct msghdr *msg, size_t size)
{
	int ret;

	lock_sock(sk);
	ret = tcp_sendmsg_locked(sk, msg, size);
	release_sock(sk);

	return ret;
}
```
占着记录期间，对方来的包只能进待办队列，所以一次 write 可以放心地改发送队列，不用再加别的锁。

第 2 段：每开一个新的包的容器之前问一句"发送缓冲区还有没有空"。要改的就是这里。

`net/ipv4/tcp.c:1257-1263`
```c
		if (copy <= 0 || !tcp_skb_can_collapse_to(skb)) {
			bool first_skb;

new_segment:
			if (!sk_stream_memory_free(sk))
				goto wait_for_space;

```
进这一段的条件是：发送队列最后一个包已经装满（`copy <= 0`），或者不能再往里并。所以这一问是"每个包的容器问一次"，不是"每个字节问一次"：一个包的容器最多装一个 `size_goal`（通常是几十 KB，net/ipv4/tcp.c:971 起的 `tcp_xmit_size_goal` 算），所以连接实际占的字节数可以比 `sk_sndbuf` 多出最多一个包。tcp_fragment 里的注释写了同一件事（第 8 段）。

第 3 段：这一问的内容。两个条件，只要有一个成立就回答"没空"。

`include/net/sock.h:1409-1422`
```c
static inline bool __sk_stream_memory_free(const struct sock *sk, int wake)
{
	if (READ_ONCE(sk->sk_wmem_queued) >= READ_ONCE(sk->sk_sndbuf))
		return false;

	return sk->sk_prot->stream_memory_free ?
		INDIRECT_CALL_INET_1(sk->sk_prot->stream_memory_free,
				     tcp_stream_memory_free, sk, wake) : true;
}

static inline bool sk_stream_memory_free(const struct sock *sk)
{
	return __sk_stream_memory_free(sk, 0);
}
```
第一个条件是发送队列占的字节数不小于 `sk_sndbuf`。第二个条件是 TCP 自己填的回调：

`net/ipv4/tcp.c:519-525`
```c
bool tcp_stream_memory_free(const struct sock *sk, int wake)
{
	const struct tcp_sock *tp = tcp_sk(sk);
	u32 notsent_bytes = READ_ONCE(tp->write_seq) - READ_ONCE(tp->snd_nxt);

	return (notsent_bytes << wake) < tcp_notsent_lowat(tp);
}
```
这是"写进来还没发出去的字节"是否不小于 `tcp_notsent_lowat()`（include/net/tcp.h:2390-2398，连接上用 TCP_NOTSENT_LOWAT 设的值优先，否则用命名空间的 sysctl）。系统默认值是 `UINT_MAX`（net/ipv4/tcp_ipv4.c:3531，命名空间初始化时赋的），也就是默认不限，所以默认情况下第二个条件永远不成立。这次的补丁把两个条件一起绕过。

第 4 段：问过了以后，新的包的容器怎么向全机 TCP 内存借额度。

`net/ipv4/tcp.c:945-961`
```c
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
```
发送队列里第一个包用 `force_schedule`（net/ipv4/tcp.c:1269 `first_skb = tcp_rtx_and_write_queues_empty(sk)`），不看全机上限，保证一条连接至少能往前走一步。之后的包走 `sk_wmem_schedule`：

`include/net/sock.h:1573-1581`
```c
static inline bool sk_wmem_schedule(struct sock *sk, int size)
{
	int delta;

	if (!sk_has_account(sk))
		return true;
	delta = size - sk->sk_forward_alloc;
	return delta <= 0 || __sk_mem_schedule(sk, delta, SK_MEM_SEND);
}
```
连接手上还有预借的额度（`sk_forward_alloc`）就不用问全机；不够才调 `__sk_mem_schedule`，按页向全机计数借。数据拷进页的那一步同理，走 `tcp_wmem_schedule`（net/ipv4/tcp.c:1040-1055）：借不到时，只要这条连接占的字节还不到 `tcp_wmem[0]`（默认一页，net/ipv4/tcp.c:5347），就强行放行一点，保证有进展。

第 5 段：全机上限怎么判，前半段。

`net/core/sock.c:3304-3319`
```c
	if (!allocated)
		return 1;

	/* Under limit. */
	if (allocated <= sk_prot_mem_limits(sk, 0)) {
		sk_leave_memory_pressure(sk);
		return 1;
	}

	/* Under pressure. */
	if (allocated > sk_prot_mem_limits(sk, 1))
		sk_enter_memory_pressure(sk);

	/* Over hard limit. */
	if (allocated > sk_prot_mem_limits(sk, 2))
		goto suppress_allocation;
```
三档：全机已占不超过 `tcp_mem[0]` 就直接放行并解除压力状态；超过 `tcp_mem[1]` 进入"压力"状态（`tcp_enter_memory_pressure`，net/ipv4/tcp.c:331，并计入 nstat 的 TCPMemoryPressures）；超过 `tcp_mem[2]` 跳去 `suppress_allocation`。压力状态和上限之间还有两条放行的规则（net/core/sock.c:3329-3364）：连接占的字节没到 `tcp_wmem[0]` 放行；全机没有处在全局压力状态放行；占的比平均数少放行。

第 6 段：后半段，上面都不放行以后。这是第二道把关最要紧的一段。

`net/core/sock.c:3366-3381`
```c
suppress_allocation:

	if (kind == SK_MEM_SEND && sk->sk_type == SOCK_STREAM) {
		sk_stream_moderate_sndbuf(sk);

		/* Fail only if socket is _under_ its sndbuf.
		 * In this case we cannot block, so that we have to fail.
		 */
		if (sk->sk_wmem_queued + size >= sk->sk_sndbuf) {
			/* Force charge with __GFP_NOFAIL */
			if (memcg_enabled && !charged)
				mem_cgroup_sk_charge(sk, amt,
						     gfp_memcg_charge() | __GFP_NOFAIL);
			return 1;
		}
	}
```
读法：发送方向、流式套接字时，先 `sk_stream_moderate_sndbuf` 把 `sk_sndbuf` 压低（下面第 7 段），然后"只有当这条连接自己还没到 sndbuf 才失败"。如果 `sk_wmem_queued + size >= sk_sndbuf` 就强行记账并返回 1（放行），注释写的原因是"这种情况下不能阻塞，所以只能失败"——意思是：连接已经超了 sndbuf，说明调用方本来就应该在前面的 `sk_stream_memory_free` 那里被挡住；到这里还来了，是内核自己的路径（例如重传时拆包），不能再拒绝。原版里第一道和第二道是配对的：第一道挡住"超了 sndbuf 还要新包"的写入，第二道在全机超限时只拒绝"还没超 sndbuf"的连接。去掉第一道以后，写入的连接都超了 sndbuf，第二道对它们一律放行。

第 7 段：压低 sndbuf。

`include/net/sock.h:2592-2603`
```c
static inline void sk_stream_moderate_sndbuf(struct sock *sk)
{
	u32 val;

	if (sk->sk_userlocks & SOCK_SNDBUF_LOCK)
		return;

	val = min(sk->sk_sndbuf, sk->sk_wmem_queued >> 1);
	val = max_t(u32, val, sk_unused_reserved_mem(sk));

	WRITE_ONCE(sk->sk_sndbuf, max_t(u32, val, SOCK_MIN_SNDBUF));
}
```
没被 SO_SNDBUF 固定的连接，全机超限时 `sk_sndbuf` 被改成"当前队列的一半"（不低于 `SOCK_MIN_SNDBUF`，include/net/sock.h:2589，数值是 `TCP_SKB_MIN_TRUESIZE * 2`）。这样 `sk_wmem_queued + size >= sk_sndbuf` 对一条队列已经很长的连接几乎一定成立。

第 8 段：写不进去时怎么等。

`net/ipv4/tcp.c:1411-1423`
```c
wait_for_space:
		set_bit(SOCK_NOSPACE, &sk->sk_socket->flags);
		tcp_remove_empty_skb(sk);
		if (copied)
			tcp_push(sk, flags & ~MSG_MORE, mss_now,
				 TCP_NAGLE_PUSH, size_goal);

		err = sk_stream_wait_memory(sk, &timeo);
		if (err != 0)
			goto do_error;

		mss_now = tcp_send_mss(sk, &size_goal, flags);
	}
```
`sk_stream_wait_memory` 里的等待条件也是 `sk_stream_memory_free`：

`net/core/stream.c:139-155`
```c
		if (!*timeo_p)
			goto do_eagain;
		if (signal_pending(current))
			goto do_interrupted;
		sk_clear_bit(SOCKWQ_ASYNC_NOSPACE, sk);
		if (sk_stream_memory_free(sk) && !vm_wait)
			break;

		set_bit(SOCK_NOSPACE, &sk->sk_socket->flags);
		sk->sk_write_pending++;
		ret = sk_wait_event(sk, &current_timeo, READ_ONCE(sk->sk_err) ||
				    (READ_ONCE(sk->sk_shutdown) & SEND_SHUTDOWN) ||
				    (sk_stream_memory_free(sk) && !vm_wait),
				    &wait);
		sk->sk_write_pending--;
		if (ret < 0)
			goto do_error;
```
非阻塞（`timeo` 为 0）直接 `do_eagain`；阻塞的在 `sk_wait_event` 里睡，直到 `sk_stream_memory_free` 成立、出错或者超时（超时就是 SO_SNDTIMEO 到了，write 已经写进去一部分就返回写进去的字节数，一个都没写进去就返回 EAGAIN：net/ipv4/tcp.c:1438-1442）。这一段这次不改，所以在改过的内核里，只有"包的容器分配失败、页借不到"才会走到它。

第 9 段：上限从哪来、谁在调。

`net/ipv4/tcp_input.c:622-635`
```c
	nr_segs = max_t(u32, TCP_INIT_CWND, tcp_snd_cwnd(tp));
	nr_segs = max_t(u32, nr_segs, tp->reordering + 1);

	/* Fast Recovery (RFC 5681 3.2) :
	 * Cubic needs 1.7 factor, rounded to 2 to include
	 * extra cushion (application might react slowly to EPOLLOUT)
	 */
	sndmem = ca_ops->sndbuf_expand ? ca_ops->sndbuf_expand(sk) : 2;
	sndmem *= nr_segs * per_mss;

	if (sk->sk_sndbuf < sndmem)
		WRITE_ONCE(sk->sk_sndbuf,
			   min(sndmem, READ_ONCE(sock_net(sk)->ipv4.sysctl_tcp_wmem[2])));
}
```
`tcp_sndbuf_expand` 把 `sk_sndbuf` 调到"2 × 拥塞窗口（至少 10 个包）× 每个包占的字节"，但不超过 `tcp_wmem[2]`。它在连接建立时调一次（net/ipv4/tcp_input.c:740-747，`tcp_init_buffer_space`），之后每次 `tcp_new_space` 里再看一次，条件在 `tcp_should_expand_sndbuf`（net/ipv4/tcp_input.c:6059-6092）：没被 SO_SNDBUF 固定、全机不在压力状态、全机占用低于 `tcp_mem[0]`、拥塞窗口已经被用满。程序用 SO_SNDBUF 设上限的地方在 net/core/sock.c:1335-1352（取值先被 `sysctl_wmem_max` 截断，该变量默认 `4 << 20`，net/core/sock.c:284；乘 2 后设上，同时置 SOCK_SNDBUF_LOCK）；SO_SNDBUFFORCE 要 CAP_NET_ADMIN，不受 `sysctl_wmem_max` 限制（net/core/sock.c:1354-1365）。

默认的 `tcp_wmem` 和 `tcp_mem` 怎么算：

`net/ipv4/tcp.c:5161-5169`
```c
static void __init tcp_init_mem(void)
{
	unsigned long limit = nr_free_buffer_pages() / 16;

	limit = max(limit, 128UL);
	sysctl_tcp_mem[0] = limit / 4 * 3;		/* 4.68 % */
	sysctl_tcp_mem[1] = limit;			/* 6.25 % */
	sysctl_tcp_mem[2] = sysctl_tcp_mem[0] * 2;	/* 9.37 % */
}
```
`net/ipv4/tcp.c:5343-5349`
```c
	limit = nr_free_buffer_pages() << (PAGE_SHIFT - 7);
	max_wshare = min(4UL*1024*1024, limit);
	max_rshare = min(32UL*1024*1024, limit);

	init_net.ipv4.sysctl_tcp_wmem[0] = PAGE_SIZE;
	init_net.ipv4.sysctl_tcp_wmem[1] = 16*1024;
	init_net.ipv4.sysctl_tcp_wmem[2] = max(64*1024, max_wshare);
```
`tcp_mem[1]` = 内核能当缓冲用的页数 ÷ 16；`tcp_mem[0]` = 它的 3/4；`tcp_mem[2]` = `tcp_mem[0]` 的 2 倍，也就是内存的 9.37%（源码注释的百分数）。每条连接自动调整的最大值 `tcp_wmem[2]` = max(64 KiB, min(4 MiB, 可用页数 × 32))，4 GiB 的机器上就是 4 MiB。

## 改的那一处

改的位置：`net/ipv4/tcp.c` 的 `tcp_sendmsg_locked`，第 1261 行。原来：

`net/ipv4/tcp.c:1261-1262`
```c
			if (!sk_stream_memory_free(sk))
				goto wait_for_space;
```
改成（补丁见 `src/patches/09-sndbuf.patch`，多出一行注释，函数体多一个条件）：

```
/* tcp-lab 09: skip the per-connection send buffer check outside init_net */
if (net_eq(sock_net(sk), &init_net) && !sk_stream_memory_free(sk))
	goto wait_for_space;
```
初始命名空间里原样问；别的命名空间里整句判断为假，永远不因这一问去等。判断写成 `net_eq(...) && !free` 而不是任务单给的 `!net_eq(...)`，是因为这里要的是"只有初始命名空间才保留检查"，和任务单的写法等价（非初始命名空间里跳过）。

为什么改这一行就够：write 要往发送队列里加字节，只有两种方式：往最后一个包里并（不经过这一问），或者新开一个包（经过这一问）。新开包被放行以后，数据就一直往队列里加。

同一件事在别处还有没有把关：

- `sk_stream_wait_memory`（net/core/stream.c:129、144、151）：只有走到 `wait_for_space` 才会进，留着不改。
- `tcp_poll`（net/ipv4/tcp.c:611、623）和 `sk_stream_write_space`（net/core/stream.c:34-39 里的判断）用 `__sk_stream_is_writeable`，里面还是原来的判断。副作用：改过的内核上，用 poll / epoll 等"可写"的程序，队列一超过 sndbuf 就看不到可写，仍然会停；只有直接 write 的程序（阻塞或非阻塞）不停。实验程序不用 poll，所以不受影响。想让 poll 也放开，要改 `__sk_stream_memory_free`（include/net/sock.h:1409），但它还被 `net/ipv4/tcp_bpf.c:546` 和 mptcp 的跟踪点（include/trace/events/mptcp.h:46）用，范围太大，不改。
- `tcp_fragment`（net/ipv4/tcp_output.c:1821）里也比较 `sk_wmem_queued` 和 `sk_sndbuf`：`limit = sk->sk_sndbuf + 2 * SKB_TRUESIZE(GSO_LEGACY_MAX_SIZE)`（net/ipv4/tcp_output.c:1842），队列的一半超过 limit，并且要拆的包不是重传队列的头一个或最后一个，就返回 -ENOMEM、计入 TCPWqueueTooBig（net/ipv4/tcp_output.c:1843-1848）。写队列里的拆包不受限（`tcp_queue != TCP_FRAG_IN_WRITE_QUEUE` 这个条件）。调用 tcp_fragment 拆重传队列的有 `tcp_match_skb_to_sack`（net/ipv4/tcp_input.c:1531）、`tcp_newreno_mark_lost`（net/ipv4/tcp_recovery.c:142）、`tcp_send_loss_probe`（net/ipv4/tcp_output.c:3172）、`__tcp_retransmit_skb`（net/ipv4/tcp_output.c:3552）。这一道留着不改。副作用：改过的内核上，队列超过 sndbuf 很多倍以后，丢包恢复时中间的包拆不开，会重传失败；本实验没有丢包，不会碰到，但要把这一条写进正文，它是"发送缓冲区上限不只在 write 里把关"的例子。
- 全机的 `tcp_mem`：留着，但如上面第 6 段，对这条路上的连接基本不起作用。

改了以后可能的副作用：

- 内核不会崩：改动只是少走一个分支，别的记账都照常做。
- 虚拟机自己的 ssh：连接在初始命名空间里，判断是原样的，不受补丁影响。但实验会把全机 `tcp_mem` 顶到上限以上（A 段在改过的内核上，B 段在两种内核上），全机超过 `tcp_mem[2]` 期间，初始命名空间里的连接要新借接收缓冲时也会借不到（`__sk_mem_raise_allocated` 对接收方向在超限时走同一个 `suppress_allocation`，net/core/sock.c:3366 起，接收方向不进 `if (kind == SK_MEM_SEND ...)` 那段，直接 `return 0`），所以 ssh 收到的包可能被丢，要等重传；run.sh 在读完数以后立刻销毁连接把内存还回去，持续时间是几秒。这一条要在虚拟机里确认（待核）。
- 内存：改过的内核上 client 最多占 1.5 GiB 的内核内存，虚拟机 4 GiB，够用；run.sh 在全机 TCP 内存到 1.5 GiB 时自己停。

编译要注意的：`net_eq`（include/net/net_namespace.h:302 是多命名空间的定义，326 起是没开命名空间时恒为 1 的定义）、`sock_net`（include/net/sock.h:706）、`init_net`（include/net/net_namespace.h:209 声明）都已经在 `net/ipv4/tcp.c` 里用过（`sock_net(sk)` 到处都是，`init_net` 在 net/ipv4/tcp.c:5347），不需要加头文件，参数个数和类型对得上。

## 实验设计

拓扑：client（10.0.1.2）— router（10.0.1.1 / 10.0.2.1）— server（10.0.2.2），两对 veth，和前几篇一样；这一项不加延迟、不限速，因为问题只在"server 不读"。脚本在 `src/exp/09-sndbuf/`，`bash run.sh base` 和 `bash run.sh mod` 步骤完全一样。

A 段（任务单要的那一段）：server 接受 1 条连接，一个字节都不读。client 用阻塞套接字、SO_SNDTIMEO 设 4 秒，一次 write 256 KiB，一直写，直到：一次 write 等满 4 秒什么都没写进（`stall`）、写够 1536 MiB（`cap`）、全机 TCP 内存到 1536 MiB（`memcap`）、或者 100 秒到（`time`）。停下的那一刻（client 还没关），run.sh 抓 `ss -tnmi`（两端）、`/proc/net/sockstat`、`nstat`，抓完马上销毁连接。量：write 实际收下的字节数、最后一次卡住的 write 等了多久、`ss -m` 里 client 的 tb（sk_sndbuf）/ w（sk_wmem_queued）/ t / f，server 的 r / rb、全机 TCP 内存页数峰值，和 `tcp_mem` 三个数对照。

B 段（对照）：server 接受 8 条连接，都不读；client 每条连接先用 SO_SNDBUFFORCE 把上限设成 128 MiB（内核取 2 倍，256 MiB），非阻塞轮流写，4 秒内一个字节都写不进算停。因为每条连接自己的上限远用不到，这一段两种内核预计一样，回答"只剩全机上限的时候它管不管用"。

预计的数（都是预计，真实数以 `logs/<标签>-summary.txt` 为准）：

- 页大小 4096 字节（`summary` 里记 `page_size`，如果是 64 KiB 页的内核，下面的页数都要重算）。
- `tcp_mem`：`tcp_mem[1]` = 可用页数 ÷ 16。4 GiB 的虚拟机里可用页数大约 90 万到 100 万页（内核本身和保留占掉一部分），所以 `tcp_mem[1]` ≈ 5.6 万到 6.2 万页，`tcp_mem[0]` ≈ 4.2 万到 4.7 万页，`tcp_mem[2]` ≈ 8.4 万到 9.4 万页，约 330 到 370 MiB。
- `tcp_wmem[2]` = max(64 KiB, min(4 MiB, 可用页数 × 4096 ÷ 128)) = 4 MiB（可用页数 × 32 字节 ≈ 29 MiB，大于 4 MiB，取 4 MiB）。
- 没改的内核，A 段：停在"client 发送队列占的字节 ≥ `sk_sndbuf`"。`sk_sndbuf` 初值 16 KiB（`tcp_wmem[1]`，net/ipv4/tcp.c:5348），建立连接时 `tcp_sndbuf_expand` 调到 2 × 10 × 每包占用。每包占用 per_mss = roundup_pow_of_two(mss + MAX_TCP_HEADER + 320 左右) + sk_buff 自己，粗算 ≈ 2048 + 256 ≈ 2.3 KB（具体取决于 MAX_TCP_HEADER 和 skb_shared_info 的大小，我没有逐项核），所以初值 ≈ 2 × 10 × 2.3 KB ≈ 46 KB；连接上拥塞窗口再长大，`sk_sndbuf` 还会跟着涨，但对方窗口已经几乎没有，窗口很快顶住，所以预计 `tb` 在几十 KB 到几百 KB。收下的字节数 ≈ 对方的接收窗口（server 接收缓冲默认 `tcp_rmem[1]` = 131072，net/ipv4/tcp.c:5352，窗口预计 64 KiB 上下）+ client 发送队列里的数据（≈ `tb` 的大部分，扣掉包的容器的开销）+ 最多多出一个包（上面第 2 段）。预计总数在 0.1 到 0.6 MiB 量级；最后一次 write 等满 4 秒，`reason=stall`，`last_block≈4`。全机 TCP 内存页数基本不涨（几十到上百页）。
- 改过的内核，A 段：预计一直写到 `reason=cap` 或 `memcap`，收下 ≈ 1536 MiB（`cap`）；`ss -m` 里 client 的 w（`sk_wmem_queued`）≈ 1.5 GiB 量级，远大于 `tb`；全机 TCP 内存页数峰值 ≈ 1536 MiB ÷ 4096 ≈ 39.3 万页，约是 `tcp_mem[2]` 的 4 到 5 倍；nstat 里 TCPMemoryPressures 至少 1。写 1.5 GiB 在这台虚拟机上预计几秒（内存拷贝，每次 256 KiB），没有等待。
- B 段，两种内核：8 条连接的字节数加起来预计停在全机 TCP 内存 ≈ `tcp_mem[2]` 附近（约 330 到 370 MiB），停下时全机页数峰值 ≈ `tcp_mem[2]`，`reason=stall`。如果改过的内核的 B 段明显超过 `tcp_mem[2]`，说明第二道的把关比我读源码推出来的更松，要回头读。

会干扰结果的因素：

- 对方（server 一侧）的接收缓冲也在全机 TCP 内存里计数，每条连接最多 `tcp_rmem[1]` 左右，A 段一条、B 段 8 条，相对 `tcp_mem` 很小，但不是零。
- 虚拟机里其他进程的 TCP 连接（ssh 等）也占全机计数，实验前记一次"开始前页数"，每段结束后记一次"清理后页数"。
- veth 上大包不拆，不影响这一项（数据压根没发出去）。没有加延迟，所以 client 的 write 一路返回，没有等待。
- 字节数和页数的换算：全机计数按页借，含包的容器本身的开销，所以"收下的字节数 × 页数"不会严格相等，页数略多。
- client 用 Python，每次 write 256 KiB，达到上限的那一次 write 可能多写 256 KiB，相对 1.5 GiB 可以忽略。

## 不这样做还能怎么做

1. 把上限去掉（这次做的）。每条连接可以无限攒，只剩全机的上限；而全机上限在这条路上又被"连接已经超过 sndbuf 就放行"绕过，所以内核里没有东西能拦住一个不被读的对方（C4·对方能收多少只有对方知道）；一台机器上有很多程序（C8·一台机器上很多程序），一条连接就能占光 TCP 内存。现实里没有人这样做；我没有找到哪个系统不限制每条连接的发送队列（凭记忆，待核）。
2. 上限固定，不自动调：程序用 SO_SNDBUF 设一个数（内核里的实现是 net/core/sock.c:1335-1352，置 SOCK_SNDBUF_LOCK 以后 `tcp_should_expand_sndbuf` 直接返回 false，net/ipv4/tcp_input.c:6063-6067）。代价：这个数必须不小于"带宽 × 往返时间"才能把管子灌满，而这个值事先不知道（C3·延迟不可预知、C5·路上容量没人报）；设小了吞吐上不去，设大了每条连接都白占内存。很多服务程序会这样设；具体哪些程序这样做，凭记忆，待核。
3. 不限总字节数，只限"写进来还没发出去的字节"：TCP_NOTSENT_LOWAT（`tcp_notsent_lowat`，include/net/tcp.h:2390-2398；检查在 net/ipv4/tcp.c:519-525）。队列可以因为已发出没确认的数据很多而很长（窗口大时需要），但还没发的部分被限制在一个小数，程序的"写"和网络的"发"贴得更近，延迟小。代价：每次可写的信号更频繁，程序要多处理；它只是第一道的第二个条件，不能代替总量上限。现实里谁在用（视频、HTTP/2 之类），凭记忆，待核。

## 对上哪条硬条件

主要是 C4·对方能收多少只有对方知道：发出去的数据在被确认前必须留一份，所以发送队列的大小随"对方收得多慢"一路涨，必须有个上限。C3·延迟不可预知和 C5·路上容量没人报决定了这个上限不能写死，要随管子的"带宽 × 时延"自动调（`tcp_sndbuf_expand`）。C8·一台机器上很多程序决定了每条连接的上限之外还要有一个全机的上限（`tcp_mem`）。C7·进程不一定在场也沾边：write 返回时数据只是进了发送队列，不是到了对方，程序可以紧接着退出，队列里的数据由连接记录自己继续发。

## 待核

1. 去掉第一道以后，全机 `tcp_mem` 对这条连接是否真的不起作用：这是读 net/core/sock.c:3366-3381 推出来的，要靠 A 段在改过的内核上"全机页数峰值是否远超 `tcp_mem[2]`"确认。
2. `ss -m` 里各字母（r、rb、t、tb、f、w、o、bl、d）和内核字段的对应：我按 `sk_get_meminfo`（net/core/sock.c:4011-4026）里的顺序（接收占用、接收上限、wmem_alloc、sndbuf、forward_alloc、wmem_queued、optmem、backlog、drops）对应；ss 的源码是 iproute2 的，不在 `<K>` 里，要在虚拟机里对照确认。
3. per_mss 的具体数（MAX_TCP_HEADER 的大小、sk_buff 和 skb_shared_info 的对齐后大小）我没有逐项算，只给了量级；以 `ss` 里 `tb` 的实测为准。
4. 改过的内核上全机 TCP 内存超过 `tcp_mem[2]` 期间，初始命名空间里的 ssh 会不会掉包、持续多久，要在虚拟机里观察。
5. `tcp_mem` 是否在新命名空间里的 `/proc/sys/net/ipv4/` 下看得见：看代码是只登记给初始命名空间的（net/ipv4/sysctl_net_ipv4.c:1716），实验脚本在初始命名空间里读，不依赖这一点。
6. 页大小：脚本记录 `page_size`；如果虚拟机内核是 64 KiB 页，预计的页数都要除以 16 重算。
7. 改过的内核上，client 的 poll 行为（队列超过 sndbuf 后 poll 不报可写）只是读代码的推论，实验没有测。
