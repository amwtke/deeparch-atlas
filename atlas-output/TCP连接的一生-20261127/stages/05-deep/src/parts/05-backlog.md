## §9 一把锁和待办队列

先说结论：一条连接的记录只有一把锁，程序占着它时，收到的包先排进记录上的待办队列，放锁时再处理，队列有字节上限。这次把算出上限之后的一步改掉：在另建的网络命名空间里，上限一律换成 32 位整数的最大值。程序占着 8 秒、上限 104960 字节时，没改的内核待办最大约 100 KB，丢 1844 到 1845 个包；改过的内核待办涨到约 2.85 MB，丢 0 个，丢包转到了接收队列，重发数没少。对上的是 C8·一台机器上很多程序。

### §9.1 它在源码里是什么

程序在 read 里把数据从内核拷给自己的时候，这条连接可能正好又收到新包。两边要改同一份连接记录，又不能同时改。因为 C7·进程不一定在场（程序可能在系统调用里睡着、被卡住，很久不放手），要解决的是：包到了不能等程序，程序占着记录的时候也不能让包直接去改。所以有了一把分两层的锁，加一个待办队列：程序占着记录时到的包先排进待办队列，程序放手时自己补做。第三篇 §6.4 讲过这个机制，第四篇 §9 讲了它怎么来的，这里看 7.0 里它长什么样。

| 结构体 | 字段 | 文件和行号 | 是什么 |
|---|---|---|---|
| `struct sock` | `sk_lock` | `include/net/sock.h:468` | 连接记录上的锁，类型是 `socket_lock_t`，分两层，见下面两个成员 |
| `socket_lock_t` | `slock` | `include/net/sock.h:84` | 第一层，自旋锁（拿不到就原地空转着等的锁，只用来保护很短的几条指令）；软中断拿着它处理或者排队一个包，程序只在改占用标记、取待办的瞬间拿它 |
| `socket_lock_t` | `owned` | `include/net/sock.h:85` | 第二层，占用标记：为 1 表示有程序占着这份记录；程序占着的时候可以睡、可以被缺页卡住 |
| `struct sock` | `sk_backlog.head`、`tail`、`len` | `include/net/sock.h:418`、`include/net/sock.h:419`、`include/net/sock.h:417` | 待办队列的链表头、链表尾，和里面的包一共占多少字节（按每个包实际占的内存 truesize 累计，比包里的数据长）；放锁处理完以后清零 |
| `struct sock` | `sk_backlog.rmem_alloc`（宏 `sk_rmem_alloc`） | `include/net/sock.h:416`、`include/net/sock.h:421` | 接收队列已经占的字节数；它住在待办队列的结构里，只是为了填满内存空洞 |
| `struct sock` | `sk_rcvbuf` | `include/net/sock.h:438` | 接收缓冲区的字节上限；待办的上限用它算 |
| `struct sock` | `sk_sndbuf` | `include/net/sock.h:521` | 发送缓冲区的字节上限；待办的上限也用它算 |
| `struct sock` | `sk_backlog_rcv` | `include/net/sock.h:578` | 放锁时处理待办里每个包用的函数；创建 socket 时从协议的操作表抄来（`net/ipv4/af_inet.c:367`），TCP 的是 `tcp_v4_do_rcv`（`net/ipv4/tcp_ipv4.c:3435`） |

待办队列和锁的定义都很短，锁只摘前三个成员（后面是调试用的）：

源码 `include/net/sock.h:415-421`：

```c
	struct {
		atomic_t	rmem_alloc;
		int		len;
		struct sk_buff	*head;
		struct sk_buff	*tail;
	} sk_backlog;
#define sk_rmem_alloc sk_backlog.rmem_alloc
```

源码 `include/net/sock.h:83-86`：

```c
typedef struct {
	spinlock_t		slock;
	int			owned;
	wait_queue_head_t	wq;
```

![§9 源码里的这条路](pics/05-05-backlog-path.svg)

图的上半是包到的时候，软中断在占用标记上分成两条路；下半是程序放锁时把待办补做完，红色标出的是这次改的那一步。

### §9.2 顺着一条路读下来

先给调用链：软中断一侧在 `tcp_v4_rcv` 里看占用标记，程序一侧占着、再放手。

```
tcp_v4_rcv                    net/ipv4/tcp_ipv4.c:2147   （软中断一侧）
  tcp_v4_do_rcv               net/ipv4/tcp_ipv4.c:1859   （没占着：当场处理）
  tcp_add_backlog             net/ipv4/tcp_ipv4.c:1973   （占着：排进待办，被改的一步在这里面）
    sk_add_backlog            include/net/sock.h:1156
      sk_rcvqueues_full       include/net/sock.h:1148
tcp_recvmsg                   net/ipv4/tcp.c:2965        （程序一侧）
  lock_sock_nested            net/core/sock.c:3777       （占着）
  release_sock                net/core/sock.c:3791       （放手）
    __release_sock            net/core/sock.c:3196
      sk_backlog_rcv          include/net/sock.h:1180
        tcp_v4_do_rcv         net/ipv4/tcp_ipv4.c:1859
```

第一站，`tcp_v4_rcv` 在软中断里决定包是当场处理还是排队：

源码 `net/ipv4/tcp_ipv4.c:2315-2324`：

```c
	bh_lock_sock_nested(sk);
	tcp_segs_in(tcp_sk(sk), skb);
	ret = 0;
	if (!sock_owned_by_user(sk)) {
		ret = tcp_v4_do_rcv(sk, skb);
	} else {
		if (tcp_add_backlog(sk, skb, &drop_reason))
			goto discard_and_relse;
	}
	bh_unlock_sock(sk);
```

`bh_lock_sock_nested` 拿的是第一层的自旋锁 `slock`；拿到以后看第二层的占用标记，没人占着就当场处理，占着就转去 `tcp_add_backlog`，排完队就解锁返回，这次软中断什么都不用等。这是 C7·进程不一定在场 在软中断一侧的做法：它不等程序。

第二站，程序怎么把占用标记置 1（`lock_sock` 是对它的一层包装，`include/net/sock.h:1707`）：

源码 `net/core/sock.c:3783-3787`：

```c
	spin_lock_bh(&sk->sk_lock.slock);
	if (sock_owned_by_user_nocheck(sk))
		__lock_sock(sk);
	sk->sk_lock.owned = 1;
	spin_unlock_bh(&sk->sk_lock.slock);
```

自旋锁只在判断和改 `owned` 的这一小会儿拿着，改完立刻放掉；已经有人占着时，先睡在 `wq` 上等。之后程序可以睡，可以在拷数据时被缺页卡住，`owned` 一直是 1，软中断一直能拿到 `slock`、看到占着。`tcp_recvmsg` 在读数据的整个过程里这样占着（`net/ipv4/tcp.c:2979`）。

第三站，`tcp_add_backlog` 里排队。它先试着把新包并到队尾那个包上，并得上就不增加链表项；注释写明这一步不看上限（`net/ipv4/tcp_ipv4.c:2008`，"even if we are above the limits"）。并不上，才走到算上限、挂队列：

源码 `net/ipv4/tcp_ipv4.c:2088-2100`：

```c
	limit = ((u64)READ_ONCE(sk->sk_rcvbuf)) << 1;

	limit += ((u32)READ_ONCE(sk->sk_sndbuf)) >> 1;

	/* Only socket owner can try to collapse/prune rx queues
	 * to reduce memory overhead, so add a little headroom here.
	 * Few sockets backlog are possibly concurrently non empty.
	 */
	limit += 64 * 1024;

	limit = min_t(u64, limit, UINT_MAX);

	err = sk_add_backlog(sk, skb, limit);
```

这一段新出现的东西是上限。因为 C8·一台机器上很多程序，内存是大家共用的，一条连接的待办不能吃光它；要解决的是给待办一个字节数的顶，所以有了 `limit`。它由三项加起来，再不超过 32 位整数的最大值：

接收缓冲区的两倍：源码注释说待办的字节数和接收队列的字节数，正常情况下都可能涨到 `sk_rcvbuf`，所以给两份（6.10 起翻倍，第四篇 §9.3）。发送缓冲区的一半：2012 年起算进来，起因是接收缓冲区一直是默认值时待办太小，10Gb 以上的链路上确认被丢（第四篇 §9.3）；为什么取一半，没有查清。64 KB：2016 年加的，源码注释的理由是只有占着记录的程序自己能收缩接收队列，所以多留余量；为什么正好是 64，第四篇 §9.3 记着提交说明里没有解释。

代入日志里量到的值：接收缓冲区 8192 字节，发送缓冲区 46080 字节（日志里读到的，没有去查它怎么来的），上限是 2 乘 8192 加 46080 的一半加 65536，等于 104960 字节。比较在 `sk_add_backlog` 里：

源码 `include/net/sock.h:1148-1153`：

```c
static inline bool sk_rcvqueues_full(const struct sock *sk, unsigned int limit)
{
	unsigned int qsize = sk->sk_backlog.len + atomic_read(&sk->sk_rmem_alloc);

	return qsize > limit;
}
```

比较的是待办字节数加接收队列字节数，大于上限才算满；注释说不把正要排进去的这个包算在内，所以上限是软的。

第四站，程序放手时的补做：

源码 `net/core/sock.c:3203-3224`：

```c
	while ((skb = sk->sk_backlog.head) != NULL) {
		sk->sk_backlog.head = sk->sk_backlog.tail = NULL;

		spin_unlock_bh(&sk->sk_lock.slock);

		while (1) {
			next = skb->next;
			prefetch(next);
			DEBUG_NET_WARN_ON_ONCE(skb_dst_is_noref(skb));
			skb_mark_not_on_list(skb);
			sk_backlog_rcv(sk, skb);

			skb = next;
			if (!skb)
				break;

			if (!(++nb & 15))
				cond_resched();
		}

		spin_lock_bh(&sk->sk_lock.slock);
	}
```

先把整条链表摘下来，放掉自旋锁，再逐个处理；处理的时候别的 CPU 还能往新的待办里排包，处理完一圈回头再看有没有新排进来的。最后把 `len` 清零（`net/core/sock.c:3230`），注释说这样才保证有人乱灌时不会无限循环。

`release_sock` 只在待办非空时才调它。每个包交给 `sk_backlog_rcv`，TCP 的就是 `tcp_v4_do_rcv`，和软中断当场处理时调的是同一个函数，所以包是软中断处理还是程序放锁时处理，结果一样，只是时间点不同。

### §9.3 改的那一处

改掉的是算出上限以后的一步：在不是初始网络命名空间的连接上，上限直接换成 32 位整数的最大值。

补丁插在 `tcp_add_backlog` 里算完 `limit` 之后、调 `sk_add_backlog` 之前，加了一行注释、一个判断、一行赋值。

```diff
--- a/net/ipv4/tcp_ipv4.c
+++ b/net/ipv4/tcp_ipv4.c
@@ -2096,6 +2096,10 @@
 	limit += 64 * 1024;
 
 	limit = min_t(u64, limit, UINT_MAX);
+
+	/* tcp-lab 05: 在非初始网络命名空间里，去掉待办队列的上限 */
+	if (!net_eq(sock_net(sk), &init_net))
+		limit = UINT_MAX;
 
 	err = sk_add_backlog(sk, skb, limit);
 	if (unlikely(err)) {
```

为什么改这一处就够。`sk_add_backlog` 只拿调用者传进来的 `limit` 去比，不读别的全局状态；在 7.0 的 `net`、`include` 里，`tcp_add_backlog` 只有 `tcp_v4_rcv` 一个调用处（`net/ipv4/tcp_ipv4.c:2321`），`limit` 也只在这一处算。`qsize > limit` 在 32 位范围内几乎不会成立，等于这条连接的待办不再有字节上限，`sk_add_backlog`、`sk_rcvqueues_full`、`__release_sock` 一行没动。IPv6 的收包函数不在这份源码树里，没有查它是不是调同一个函数；实验只用 IPv4。

同一件事别处还有没有把关，有三处。第一，接收队列这一关。待办里的包在放锁时交给 `tcp_v4_do_rcv`，之后要进接收队列；队列已占的字节数超过 `sk_rcvbuf`（`net/ipv4/tcp_input.c:5381`），就要收缩队列，收缩不够就丢包（`tcp_prune_queue`，`net/ipv4/tcp_input.c:6012`；丢包的计数在 `net/ipv4/tcp_input.c:5413` 和 `net/ipv4/tcp_input.c:6052`）。这一关补丁没有动，所以去掉待办的上限，只是把包从待办这一关放进了下一关。

第二，别的协议。`net/core/sock.c:582` 的通用收包函数也调 `sk_add_backlog`，用 `sk_rcvbuf` 本身当上限，不是这一条路，没有改。握手阶段的小连接记录用 `__sk_add_backlog`，根本没有上限（`net/ipv4/tcp_minisocks.c:1013`），那是 §10 的事。第三，`sk_add_backlog` 里对用保留内存分配的包另有一道判断（`include/net/sock.h:1167`），补丁没有动，它和待办长不长无关。

补丁里"只在不是初始网络命名空间的连接上生效"这一句，是因为实验在另建的网络命名空间里跑，虚拟机自己的 ssh 连接在初始命名空间里，不能被这个改动影响。

### §9.4 两种内核各跑一遍

搭法：三个网络命名空间（一台机器里互相隔开的几套网络，各有各的网卡、路由和连接表；实验里用三个来当三台机器）client、router、server，两段虚拟网线。router 两个方向各加 5 毫秒延迟（ss 里 client 量到的最小来回时间约 10 毫秒，日志里 minrtt:10.101），去 server 方向限速 400 Mbit/s，没加丢包。client 网卡关掉 tso 和 gso（网卡一侧把小包合成大包的功能，§16 会讲），这样每个包是一个满包 1448 字节，上限的位置才看得出来。client 用普通的 send 一直写，写多快由内核的窗口和拥塞控制决定；全程没有自己造包、改包。

步骤：

1. 搭好三个命名空间，起 bpftrace（盯 `tcp_add_backlog` 和 `__release_sock`，只看 9000 端口这条连接）和 server，client 连上去开始写。
2. server 先正常读 3 秒，接收缓冲区自己长到约 9.4 MB（main 四遍里读到 9357389 到 9455405 字节），通告出去的窗口跟着长大（check 一组里第一遍，server 的 ss 读到 rcv_wnd 是 3120640 和 2941440 字节），client 的拥塞窗口长到约 2000 个包（卡住期间 client 的 ss 读到 cwnd 是 2013 到 2020）。
3. 第 3 秒，server 用 `setsockopt` 把 `SO_RCVBUF` 改成 4096，内核翻倍成 8192；上限随之变成 104960 字节。设过 `SO_RCVBUF` 以后，这条连接的接收缓冲区不再自动长（`net/core/sock.c:980` 置了一个锁定标志），日志里卡住期间 `sk_rcvbuf` 一直是 8192。
4. 紧接着 server 调一次 `recv`，把数据收进一块用 userfaultfd（让程序自己处理缺页的机制）登记过、但故意没人应答缺页的内存。`recv` 拷第一页时卡在缺页上，这期间 `tcp_recvmsg` 一直占着这条连接的记录；`/proc/PID/stack` 里是 `handle_userfault`。
5. 卡 8 秒后，另一个线程关掉 userfaultfd，`recv` 返回。server 把 `SO_RCVBUF` 改回 4 MB，再读 10 秒，每秒报一次读到多少字节。
6. 同一套脚本跑三个场景，每个场景每种内核各跑两遍：check 不改接收缓冲区，作对照；main 是上面的主实验；norto 同 main，但 client 去 server 的路由上设 `rto_min 20s`（重发超时的下限设成 20 秒），卡住期间没有确认也不会引起超时重发，放手后观察 25 秒。

![§9 实验：程序占着连接记录，待办队列装到哪里](pics/05-05-backlog-exp.svg)

图上两栏对着画同一条路：client 一直写，server 的程序被卡住，包进待办；没改的内核待办装到上限附近就丢，改过的内核装到 2.85 MB 左右，丢包转到了接收队列那一关。

结果（没改的内核是 7.0.0-lab00，改过的是 7.0.0-lab05；两遍的数用 / 隔开，是第一遍和第二遍）。先是对照 check，不改接收缓冲区：

| 量 | 没改的 7.0.0-lab00 | 改过的 7.0.0-lab05 |
|---|---|---|
| 待办最大值（字节） | 2851344 / 2861360 | 2880880 / 2846168 |
| 当时的上限（字节） | 19066992 / 18878028 | 18570732 / 19319166 |
| `TcpExtTCPBacklogDrop` | 0 / 0 | 0 / 0 |

主实验 main：

| 量 | 没改的 7.0.0-lab00 | 改过的 7.0.0-lab05 |
|---|---|---|
| 卡住期间 server 进程栈顶（第一遍） | `handle_userfault`，往下是 `__arch_copy_to_user`、`simple_copy_to_iter` | 同左 |
| 当时 `sk_rcvbuf` / `sk_sndbuf`，按公式算的上限（字节） | 8192 / 46080，104960 | 8192 / 46080，104960 |
| 卡住期间 `tcp_add_backlog` 被调用几次 | 1911 / 1915 | 1889 / 1891 |
| `TcpExtTCPBacklogDrop` | 1845 / 1844 | 0 / 0 |
| `TcpExtTCPBacklogCoalesce`（整个过程） | 82 / 108 | 1791 / 1816 |
| 卡住期间待办最大值 `sk_backlog.len`（字节） | 100048 / 107288 | 2851832 / 2856176 |
| 第一次丢包时是卡住后的第几次调用，当时 `len` 加 `rmem`（字节） | 第 67 次，105288 / 第 72 次，113976 | 没有丢包 |
| 放手后 `__release_sock` 处理完待办的用时 | 74 / 108 微秒 | 361 / 463 微秒 |
| client `TcpRetransSegs` | 1892 / 2014 | 1939 / 1939 |
| client `TcpExtTCPFastRetrans`、`TcpExtTCPSlowStartRetrans`（第一遍） | 999、888 | 0、1934 |
| server `TcpExtTCPOFODrop` | 2 / 3 | 125 / 125 |
| server `TcpExtRcvPruned` | 3 / 4 | 126 / 126 |
| 放手后第一次读到数据在第几秒 | 第 7 秒 / 第 3 秒 | 第 1 秒 / 第 2 秒 |
| 放手后每秒读到 45 MB 以上从第几秒起 | 第 8 秒 / 第 8 秒 | 第 2 秒 / 第 3 秒 |

norto（client 的 `rto_min` 设成 20 秒）：

| 量 | 没改的 7.0.0-lab00 | 改过的 7.0.0-lab05 |
|---|---|---|
| `TcpExtTCPBacklogDrop` | 1841 / 1824 | 0 / 0 |
| 卡住期间待办最大值（字节） | 118320 / 102944 | 2882024 / 2885632 |
| client `TcpRetransSegs` | 2115 / 1876 | 1902 / 2053 |
| client `TcpExtTCPFastRetrans`、`TcpExtTCPSlowStartRetrans`（第一遍） | 1816、298 | 0、1901 |
| server `TcpExtTCPOFODrop` | 4 / 3 | 128 / 128 |
| 放手后第一次读到数据在第几秒 | 第 13 秒 / 第 13 秒 | 第 13 秒 / 第 13 秒 |

最要紧的原始行（bpftrace 的输出：前三行来自 base-02-main-r1.log，是没改的内核；后两行来自 mod-02-main-r1.log，是改过的内核）：

```
FIRSTDROP t=4289ms hold_call_no=67 len=100048 rmem=5240 len+rmem=105288 truesize=2344 rcvbuf=8192 sndbuf=46080 limit=104960
RELEASE t=12291ms backlog_len_at_entry=100048 duration_us=74
RESULT all_calls=2050 all_drops=1845 hold_calls=1911 hold_drops=1845 hold_maxlen=100048 hold_maxrmem=5240 hold_rcvbuf=8192 hold_sndbuf=46080 hold_limit=104960
RELEASE t=12298ms backlog_len_at_entry=2851832 duration_us=361
RESULT all_calls=2115 all_drops=0 hold_calls=1889 hold_drops=0 hold_maxlen=2851832 hold_maxrmem=5240 hold_rcvbuf=8192 hold_sndbuf=46080 hold_limit=104960
```

和预计对一下。预计一：没改的内核上，待办涨到上限附近就开始丢。实际：把缓冲区改成 8192 以后上限是 104960 字节，没改的内核上待办最大 100048 到 118320 字节，第一次丢包时 `len` 加 `rmem` 在 105288 到 125008 字节之间，比上限多 0.3 到 20 KB。会超出一点，一是比较时不算正要排进去的这个包（`include/net/sock.h:1143`），二是前面摘录的合并一步在比上限之前，能并到队尾的包不查上限；这是从源码推的，没有逐个包核对。另外，第一次丢包是卡住后的第 67、72（main）、79、69（norto）次调用，而 1911 减 1845 等于 66，1915 减 1844 等于 71：也就是前面全部收下，从第一次丢包起，后面的包一个也没收（算出来的，不是单独量的）。

预计二：改过的内核不丢包，待办一直涨（预计四说的待办涨到耗尽内存，没有测，见第二点）。实际：`TcpExtTCPBacklogDrop` 是 0，待办涨到约 2.85 MB，是上限 104960 字节的约 27 倍，对上。涨到哪里就停，不是内核拦的：对照 check 里没改的内核上限约 19 MB（19066992 和 18878028 字节），待办也只到 2.85 MB 左右。client 一侧 ss 的前两次采样里，没有确认的包在 main 的四份日志里是 1886 到 1916 个，约 2.73 到 2.77 MB，和 2.85 MB 同量级；待办按 truesize 记，两个数不会相等。所以停在 2.85 MB，应该是 client 已经发出去、还没收到确认的量，这是推断，没有逐包核对。待办一直涨到耗尽内存这一条预计，没有测。

预计三：没改的内核上被丢的包靠重发补，改过的内核上不重发。实际：改过的内核上 `TcpRetransSegs` 是 1902 到 2053，没改的是 1876 到 2115，差不多。这不是脚本的问题，是这个做法本身的结果。待办放行了，但放锁时这些包进接收队列，接收缓冲区只有 8192 字节，接收队列那一关把后面的包丢了：server 的 `TcpExtTCPOFODrop` 是 125 到 128，没改的内核上只有 2 到 4（待办里本来只有 100 KB 左右）。这一关不在补丁改的地方。client 的重发也不一样：改过的内核上几乎全是超时之后整窗重发（`TcpExtTCPSlowStartRetrans` 1901 到 1934，`TcpExtTCPFastRetrans` 为 0），没改的内核上快速重传占大头（999 和 1816）。为什么改过的内核上没有走快速重传，没有查清。

有三处要读清楚（第二点是没有测到的）。

第一，这个条件是人为造的。守规矩的发送方只发对方通告的窗口以内的数据，窗口按接收缓冲区算，平常待办装不到 2 倍的接收缓冲区。要让它装得过上限，只能让两个数脱节：先让缓冲区和窗口按大的长大，再把 `SO_RCVBUF` 改小，上限按小缓冲区算，已经在路上的包照样到。正常程序一般不这样做。日志里的细节也要读清楚：main 卡住期间，server 的 ss 读到的 rcv_wnd 只有 3072，client 的 snd_wnd 也是 3072，后来通告的窗口很小；待办里的包是改小缓冲区那一刻已经发出去、还没确认的，推测大部分还排在 router 的延迟和限速队列里（没有量 router 的队列）。所以这个实验造出来的是"路上已有的包比新上限大得多"，不是"发送方违反窗口"。check 一组没有改缓冲区，两种内核待办都只装到 2.85 到 2.88 MB，一个包没丢：不让两个数脱节，守规矩的发送方碰不到这个上限。

第二，没有测到的是不看窗口一直发的对方（§2.5 第 6 条）。待办的上限防的正是这种对方，这个实验里没有，所以改过的内核上待办最多能涨到多少内存，没有测到；2.85 MB 只是这个 client 手里没确认的量，不能当成补丁以后的最大值。

第三，和时间有关的数只能看量级。`__release_sock` 的用时，main 里没改的是 74 和 108 微秒，改过的是 361 和 463 微秒（处理的分别是 100 KB 左右和 2.85 MB；两台实验机有时同时在跑，只说量级，微秒级的差别不当结论）。放手后第一次读到数据的时间在第 1 到第 13 秒之间，两种内核每遍差别都很大，这个量不能用来区分两种内核，也不能写成改过的内核恢复得更快。卡住期间 client 的 ss 读到的重发超时是 9063 到 21059 毫秒（main 四遍，norto 两种内核各第一遍），放手后要等这个定时器才重发；恢复时间和它有关，是对着数推的，没有逐遍核对。

### §9.5 不这样做，还能怎么做

| 做法 | 代价，或者违反哪条硬条件 | 谁这么做过 |
|---|---|---|
| 把上限去掉（这次实验做的） | 违反 C8·一台机器上很多程序：待办可以一直涨。量到的：守规矩的 client 下，待办涨到约 2.85 MB 才停，不丢包，但丢包挪到了接收队列那一关，重发数没有变少；不看窗口的对方没有测，内存最多涨到多少没有测到 | 2.6.34 之前的 Linux 没有上限，2010 年起因是本机回环网卡上跑 UDP 的 netperf 测试把内存耗尽，才加上（第四篇 §9.2） |
| 上限只看接收缓冲区 | 对 TCP 太紧：发送方调大发送缓冲区而接收缓冲区还是默认值时，待办太小，10Gb 以上的链路上确认被丢（第四篇 §9.3）。这次实验没有跑这一项，没有量到数 | 2.6.34 到 3.5 的 Linux，3.5 起把发送缓冲区也算进去（第四篇 §9.3、§9.4） |
| 占着的时候把收包一侧挡在外面（抬高中断优先级） | 这次实验没有跑，没有量到数；第四篇 §9.4 记着 BSD 这样做，Linux 没有走这条，没有找到 Linux 作者写原因的话 | BSD，没有核对过出处 |

7.0 选的是有上限的待办队列：上限随接收缓冲区和发送缓冲区算，外加 64 KB 余量。付出的代价是正常的突发有时被误丢，上限的算法 2010 年以来改过四次（第四篇 §9.3、§9.5）；丢得起，靠的是被丢的包没有被确认，发送方的底稿还在，会重发。这次实验量到的是：把上限拿掉，包不再丢在待办这一关，但在守规矩的发送方下，重发数没有因此变少。

### §9.6 和硬条件对一下

| 硬条件 | 在这个零件上的意思 | 源码里对付它的是哪一处 |
|---|---|---|
| C7·进程不一定在场 | 程序占着记录，或者被卡住，包照样要到，要有地方先存着 | `tcp_v4_rcv` 里按占用标记分两条路（`net/ipv4/tcp_ipv4.c:2318`）；`__release_sock` 放手时补做（`net/core/sock.c:3196`） |
| C8·一台机器上很多程序 | 一条连接的待办不能吃光大家共用的内存 | `tcp_add_backlog` 里算 `limit`（`net/ipv4/tcp_ipv4.c:2088`）；`sk_rcvqueues_full` 里比较（`include/net/sock.h:1148`） |
| C4·对方能收多少只有对方知道 | 守规矩的发送方只发对方通告的窗口以内的数据；窗口是以前通告的，上限是按现在的缓冲区算的，两个可以脱节 | `limit` 用现在的 `sk_rcvbuf` 算（`net/ipv4/tcp_ipv4.c:2088`）；这次实验就是靠这一点造出了条件 |
| C1·发包带上指纹 | 待办里丢掉的包没有被处理，没有被确认，发送方的底稿还在，会重发，所以丢得起 | 发送方留底稿、收到确认才删（§3.4 步骤 13）；这次实验里 client 的 `TcpRetransSegs` 是 1876 到 2115 |

这一节可以带走的做法：前后两个排队的地方合起来只设一个字节上限。待办队列和接收队列各自都会涨，`sk_rcvqueues_full` 把两者的字节数相加再比一个上限，而不是各设各的，这样包在前一处还是后一处排队，合起来占的内存都被同一个数管住。另一条是批量补做时先把整条链表摘下来，再放锁逐个处理：它出现在 `__release_sock` 里，处理的时候别的 CPU 还能继续往新的待办里排，处理完把计数清零，保证有人一直灌包时循环会结束。

问题：待办队列管的是已经建好的连接；连接还没建好、握到一半的时候，对方的请求排在哪里？这是 §10 握手时排队的两个地方的事。
