# 05 backlog：一把锁和待办队列：调研记录

## 一句话

一条连接的记录（`struct sock`）只有一把锁；程序在占着这把锁读写这条连接时，软中断收到的属于这条连接的包不能直接处理，先挂进待办队列（`sk->sk_backlog`），等程序放手（`release_sock`）时再补着处理。这个队列从 2010 年起有一个上限（`tcp_add_backlog` 里算出来的 `limit`），超过就把包丢掉、记一次 `TCPBacklogDrop`。这次改的就是 `net/ipv4/tcp_ipv4.c` 里 `tcp_add_backlog` 算 `limit` 的那几行：算完上限后，只要连接不在初始网络命名空间，就把 `limit` 直接改成 `UINT_MAX`，等于没有上限。预计：让一个不守规矩的发送方对着一条"程序占着锁、迟迟不放手"的连接猛灌包，没改的内核在待办累计到约 328 KB（算法见下）时开始丢包、`TCPBacklogDrop` 计数往上涨；改过的内核不丢包，待办队列（连同它占的内存）一直涨，直到把机器的内存吃光或者程序最终放手为止。

## 结构

| 结构体 | 字段 | 位置 | 白话 |
|---|---|---|---|
| `struct sock` | `sk_backlog`（匿名结构：`rmem_alloc`、`len`、`head`、`tail`） | `include/net/sock.h:415-420` | 待办队列本体：`head`/`tail` 是链表指针，`len` 是已经挂进去的字节数（按 `truesize` 累计），`rmem_alloc` 是接收队列（不是待办队列）已占的内存，和待办的 `len` 放在同一个结构里只是为了填 64 位机器上的内存空洞 |
| `struct sock` | `sk_rcvbuf` | `include/net/sock.h:438` | 这条连接接收缓冲区的字节上限，算待办上限时用到 |
| `struct sock` | `sk_sndbuf` | `include/net/sock.h:521` | 这条连接发送缓冲区的字节上限，也算进待办上限 |
| `struct sock` | `sk_lock`（`socket_lock_t`：`slock`、`owned`、`wq`） | `include/net/sock.h:468`，类型定义在 `include/net/sock.h:83-93` | `slock` 是真正的自旋锁，保护"挂进待办"这几条指令；`owned` 就是"程序占着"的标记，程序在里面可以睡 |
| `struct sk_buff` | `next`、`truesize` | 本记录不展开（已在 03 skb 的记录里细讲），这里只用 `truesize` 算待办占了多少字节 | 一个包进待办队列时记的大小 |
| `struct tcphdr` | `doff` | `include/uapi/linux/tcp.h`（未在本次摘录范围内） | 算包头长度，用于待办队列里前后两个包能不能合并 |
| `inet_connection_sock` / `inet_sock` / `tcp_sock` | 套在一起 | `include/net/inet_connection_sock.h:82`、`include/net/inet_sock.h:218`、`include/linux/tcp.h:197` | `tcp_sock` 里嵌 `inet_conn`（`inet_connection_sock`），`inet_connection_sock` 里嵌 `icsk_inet`（`inet_sock`），`inet_sock` 里嵌 `sk`（`struct sock`）。`tcp_sk(sk)` 就是 `container_of_const(sk, struct tcp_sock, inet_conn.icsk_inet.sk)`，见 `include/linux/tcp.h:551`；`inet_csk(sk)` 同理是 `container_of_const(sk, struct inet_connection_sock, icsk_inet.sk)`，见 `include/net/inet_connection_sock.h:152` |

结构体定义原文摘录：

```c
	atomic_t		sk_drops;
	__s32			sk_peek_off;
	struct sk_buff_head	sk_error_queue;
	struct sk_buff_head	sk_receive_queue;
	/*
	 * The backlog queue is special, it is always used with
	 * the per-socket spinlock held and requires low latency
	 * access. Therefore we special case it's implementation.
	 * Note : rmem_alloc is in this structure to fill a hole
	 * on 64bit arches, not because its logically part of
	 * backlog.
	 */
	struct {
		atomic_t	rmem_alloc;
		int		len;
		struct sk_buff	*head;
		struct sk_buff	*tail;
	} sk_backlog;
#define sk_rmem_alloc sk_backlog.rmem_alloc
```
（`include/net/sock.h:402-421`）

```c
typedef struct {
	spinlock_t		slock;
	int			owned;
	wait_queue_head_t	wq;
	/*
	 * We express the mutex-alike socket_lock semantics
	 * to the lock validator by explicitly managing
	 * the slock as a lock variant (in addition to
	 * the slock itself):
	 */
#ifdef CONFIG_DEBUG_LOCK_ALLOC
	struct lockdep_map dep_map;
#endif
} socket_lock_t;
```
（`include/net/sock.h:83-93`）

`tcp_sk()` / `inet_csk()` 两个宏：

```c
#define tcp_sk(ptr) container_of_const(ptr, struct tcp_sock, inet_conn.icsk_inet.sk)
```
（`include/linux/tcp.h:551`）

```c
#define inet_csk(ptr) container_of_const(ptr, struct inet_connection_sock, icsk_inet.sk)
```
（`include/net/inet_connection_sock.h:152`）

## 主路径

调用链（收包方向，软中断里）：

```
tcp_v4_rcv()                       net/ipv4/tcp_ipv4.c:2308-2320（本函数更长，这里只摘到待办相关的一段）
  bh_lock_sock_nested(sk)          include/net/sock.h:1718
  sock_owned_by_user(sk)           include/net/sock.h:1807-1811
    → 没占着：tcp_v4_do_rcv(sk, skb)   直接处理
    → 占着：  tcp_add_backlog(sk, skb, &drop_reason)   net/ipv4/tcp_ipv4.c:1973
      → sk_add_backlog(sk, skb, limit)                include/net/sock.h:1156-1173
        → __sk_add_backlog(sk, skb)                   include/net/sock.h:1129-1141（真正挂链表）
  bh_unlock_sock(sk)               include/net/sock.h:1721
```

程序放手时（进程上下文）：

```
release_sock(sk)                   net/core/sock.c:3791-3799
  → __release_sock(sk)              net/core/sock.c:3196-3230（待办不空才调）
    → sk_backlog_rcv(sk, skb)       include/net/sock.h:1180-1189，逐个取出来处理
```

摘录一：`tcp_v4_rcv` 里判断占用、决定直接处理还是挂进待办（节选，接在地址/校验等检查之后）：

```c
	if (sk->sk_state == TCP_LISTEN) {
		ret = tcp_v4_do_rcv(sk, skb);
		goto put_and_return;
	}

	sk_incoming_cpu_update(sk);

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
（`net/ipv4/tcp_ipv4.c:2307-2320`）

白话：先按 `TCP_LISTEN` 单独处理（半连接、全连接队列不走这条路，那是 06 acceptq 的事）。普通已建立连接先上锁（`bh_lock_sock_nested`，本质是 `spin_lock`），再问"程序占着没有"。没占着，当场在软中断里跑完整个 TCP 输入处理（`tcp_v4_do_rcv`）；占着，就转去 `tcp_add_backlog`，它返回真（丢包）就走丢弃分支，否则正常解锁返回——包已经挂进待办队列，`tcp_v4_rcv` 这次什么都不用等。

摘录二：`tcp_add_backlog` 算上限、挂队列的主体（去掉前面"尝试合并"的那一段，只摘算上限和挂队列这部分，上面已有的合并逻辑在"改的那一处"里引用行号，不重复贴）：

```c
no_coalesce:
	/* sk->sk_backlog.len is reset only at the end of __release_sock().
	 * Both sk->sk_backlog.len and sk->sk_rmem_alloc could reach
	 * sk_rcvbuf in normal conditions.
	 */
	limit = ((u64)READ_ONCE(sk->sk_rcvbuf)) << 1;

	limit += ((u32)READ_ONCE(sk->sk_sndbuf)) >> 1;

	/* Only socket owner can try to collapse/prune rx queues
	 * to reduce memory overhead, so add a little headroom here.
	 * Few sockets backlog are possibly concurrently non empty.
	 */
	limit += 64 * 1024;

	limit = min_t(u64, limit, UINT_MAX);

	err = sk_add_backlog(sk, skb, limit);
	if (unlikely(err)) {
		bh_unlock_sock(sk);
		if (err == -ENOMEM) {
			*reason = SKB_DROP_REASON_PFMEMALLOC;
			__NET_INC_STATS(sock_net(sk), LINUX_MIB_PFMEMALLOCDROP);
		} else {
			*reason = SKB_DROP_REASON_SOCKET_BACKLOG;
			__NET_INC_STATS(sock_net(sk), LINUX_MIB_TCPBACKLOGDROP);
		}
		return true;
	}
	return false;
}
```
（`net/ipv4/tcp_ipv4.c:2082-2113`）

白话：上限 `limit` = 接收缓冲区上限的 2 倍，加发送缓冲区上限的一半，再加 64 KB 的余量（注释说这点余量是留给"程序自己偶尔会去收缩接收队列"用的）。算完调 `sk_add_backlog`，它内部先判断"待办已占的字节数 + 接收队列已占的字节数"是否超过这个 `limit`（函数 `sk_rcvqueues_full`），超了就返回 `-ENOBUFS`，`tcp_add_backlog` 把这记成一次 `TCPBacklogDrop`；没超，才把 `skb` 真正挂上链表、给 `sk_backlog.len` 加上这个包的 `truesize`。

`sk_add_backlog` / `__sk_add_backlog` 原文：

```c
static inline void __sk_add_backlog(struct sock *sk, struct sk_buff *skb)
{
	/* dont let skb dst not refcounted, we are going to leave rcu lock */
	skb_dst_force(skb);

	if (!sk->sk_backlog.tail)
		WRITE_ONCE(sk->sk_backlog.head, skb);
	else
		sk->sk_backlog.tail->next = skb;

	WRITE_ONCE(sk->sk_backlog.tail, skb);
	skb->next = NULL;
}

/*
 * Take into account size of receive queue and backlog queue
 * Do not take into account this skb truesize,
 * to allow even a single big packet to come.
 */
static inline bool sk_rcvqueues_full(const struct sock *sk, unsigned int limit)
{
	unsigned int qsize = sk->sk_backlog.len + atomic_read(&sk->sk_rmem_alloc);

	return qsize > limit;
}

/* The per-socket spinlock must be held here. */
static inline __must_check int sk_add_backlog(struct sock *sk, struct sk_buff *skb,
					      unsigned int limit)
{
	if (sk_rcvqueues_full(sk, limit))
		return -ENOBUFS;

	/*
	 * If the skb was allocated from pfmemalloc reserves, only
	 * allow SOCK_MEMALLOC sockets to use it as this socket is
	 * helping free memory
	 */
	if (skb_pfmemalloc(skb) && !sock_flag(sk, SOCK_MEMALLOC))
		return -ENOMEM;

	__sk_add_backlog(sk, skb);
	sk->sk_backlog.len += skb->truesize;
	return 0;
}
```
（`include/net/sock.h:1129-1173`）

白话：注释里特别说明"判断是否超限时不把这次要挂的这个包的 `truesize` 算进去"，这样即使单个包很大，只要队列当前没满也能先挂进去——所以 `limit` 是个软上限，不是硬顶。`sk_rcvqueues_full` 把待办的字节数和接收队列已占的字节数（`sk_rmem_alloc`，就是 `sk_backlog.rmem_alloc`）加在一起比，而不是只看待办自己。

放手时取出来处理：

```c
void __release_sock(struct sock *sk)
	__releases(&sk->sk_lock.slock)
	__acquires(&sk->sk_lock.slock)
{
	struct sk_buff *skb, *next;
	int nb = 0;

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

	/*
	 * Doing the zeroing here guarantee we can not loop forever
	 * while a wild producer attempts to flood us.
	 */
	sk->sk_backlog.len = 0;
}
```
（`net/core/sock.c:3196-3230`）

白话：把整条链表摘下来（`head`/`tail` 置空），放开自旋锁逐个处理（这样处理的时候别的 CPU 还能继续往待办里挂新包），处理完一圈再锁上检查有没有新挂进来的（因为刚才放锁的这段时间软中断可能又挂了）。最后不管链表是不是又非空，直接把 `len` 清零——注释说这是为了保证不会因为有人一直灌包而死循环（下一轮挂进来的会重新计数）。

```c
void release_sock(struct sock *sk)
{
	spin_lock_bh(&sk->sk_lock.slock);
	if (sk->sk_backlog.tail)
		__release_sock(sk);
	...
}
```
（`net/core/sock.c:3791-3796`，节选）

## 改的那一处

文件：`net/ipv4/tcp_ipv4.c`，函数 `tcp_add_backlog`（1973 行开始），具体改 2088-2100 行算 `limit` 的这一段。

原来：
```c
	limit = ((u64)READ_ONCE(sk->sk_rcvbuf)) << 1;
	limit += ((u32)READ_ONCE(sk->sk_sndbuf)) >> 1;
	limit += 64 * 1024;
	limit = min_t(u64, limit, UINT_MAX);

	err = sk_add_backlog(sk, skb, limit);
```

改成（在 `limit = min_t(...)` 之后、`sk_add_backlog` 之前插入三行）：
```c
	limit = min_t(u64, limit, UINT_MAX);

	/* tcp-lab 05: 去掉待办队列的上限（只在非初始网络命名空间里生效） */
	if (!net_eq(sock_net(sk), &init_net))
		limit = UINT_MAX;

	err = sk_add_backlog(sk, skb, limit);
```

为什么改这一行就够：`sk_add_backlog` 只用调用者传进来的 `limit` 去跟 `sk_rcvqueues_full` 比，不读别的全局状态；`tcp_add_backlog` 里这是唯一一处算、唯一一处传 `limit` 的地方（搜索过 `net/ipv4`、`net/core` 下 `sk_add_backlog(` 的调用，另外两处是 `net/ipv4/tcp_minisocks.c:1013` 的 `__sk_add_backlog`——那是握手相关的子连接，不经过这段限流逻辑，不是同一条路径——和 `net/core/sock.c:582` 的一般 socket 收包路径，传的是 `sk->sk_rcvbuf` 本身，不是 TCP 这条专用路径，本次任务单只要求改 TCP 的待办队列，这处不动）。把 `limit` 本身改成 `UINT_MAX`，`sk_rcvqueues_full` 里 `qsize > limit` 这个比较在 32 位 `unsigned int` 范围内几乎不可能为真（除非 `qsize` 自己溢出），等于放开了这条连接的待办上限，不用改 `sk_add_backlog`、`sk_rcvqueues_full`、`__release_sock` 的任何代码。

同一件事在别处还有没有把关：
- `net/core/sock.c:582`，非 TCP 协议（比如 UDP、原始套接字）的通用收包路径也会调 `sk_add_backlog(sk, skb, READ_ONCE(sk->sk_rcvbuf))`，用的是 `sk_rcvbuf` 本身当上限，和 TCP 这条不是一回事，这次不改，留着。
- `sk_rmem_alloc`（接收队列已占内存）本身在 `tcp_rcv_established` 等别处还受 `sk_rcvbuf` 控制（09 sndbuf/接收那条路径的事，这次不碰）；但 `sk_rcvqueues_full` 把 `sk_backlog.len` 和 `sk_rmem_alloc` 加在一起比，即使待办自己没有上限了，接收队列那部分理论上还会被别处的逻辑限制，不过 `sk_rcvqueues_full` 这次比较本身已经因为 `limit=UINT_MAX` 失效，这条"把关"对待办不再起作用。
- `skb_pfmemalloc` 那一道检查（`sk_add_backlog` 内）没有动，极端内存紧张、用 pfmemalloc 保留内存分配出来的包仍然可能被挡下，但这和"待办队列有没有长度上限"是两件事，不属于本次要去掉的那道限制。

可能的副作用：
- 这条连接的待办队列可以一直涨，相应的 `sk_buff` 占的内存（`truesize`）也跟着涨，极端情况下会把整台机器的内存耗光（这正是 2010 年 Zhu Yi 加这个上限时要堵住的问题，第四篇 §9 已经查过，提交说明原文见该节）。
- 因为改动限定在"不是初始网络命名空间"（`!net_eq(sock_net(sk), &init_net)`），虚拟机自己的 ssh 连接在初始命名空间里，不受影响，改坏了实验里的命名空间也还能连上机器管理。
- 不会让内核直接崩：`sk_backlog.len` 是 `int`，理论上长时间、大量灌包可能让它溢出成负数（`sk_rcvqueues_full` 里 `sk->sk_backlog.len + atomic_read(&sk->sk_rmem_alloc)` 参与的是 `unsigned int qsize` 这一步会把负的 `len` 转成一个很大的无符号数，表现是待办"突然看起来没那么满"而不是程序崩溃），但这是在极端规模下才会出现的边界情况，正常的一次实验（几十万到几百万个包）达不到 `INT_MAX` 字节（约 2 GB）的量级，实验要留意别真打到这个数量级。

## 实验设计（第一版，没有跑）

拓扑：沿用 03-lab.sh 的三段式（client 10.0.1.2 — router — server 10.0.2.2），不加 netem 延迟（要的是尽快把待办队列堆起来，延迟只会让发送方更慢，帮不上忙）。

步骤：
1. server 上起一个程序，`listen` 之后 `accept` 一条连接，拿到 `sk`（在用户态看不到，只能通过行为推断），然后在这条连接上调一次 `send`（或者等 client 发数据后调 `recv`），这次 `recv`/`send` 用的内存是通过 `mmap(MAP_PRIVATE|MAP_ANONYMOUS)` + `userfaultfd` 登记、但不注册 handler、故意不应答缺页请求的一块内存——程序在系统调用里卡住等缺页，这段时间这条连接的 `sk_lock.owned` 一直是 1（`lock_sock` 时置的，见 `include/net/sock.h` 附近 `release_sock`/`lock_sock` 配对，这次没有展开摘录，因为不是本次改的点，只在"要读清楚的"里留痕）。
2. （这一步原来是让一个程序自己造包往这条连接里灌。这个做法在动手之前被拦下，没有跑过，已经放弃，细节从这份记录里删掉了。实际做法见后面的"实验设计（第二版）"：发包的一方是一条正常建立的 TCP 连接。）
3. 量：`ss -m` 里这条连接的 `skmem` 一行（里面有 `rb`（接收缓冲区占用）等字段，待办队列的字节数不直接在 `ss` 里单独列，但可以从 `/proc/net/sockstat` 里 TCP 的内存页数、以及 `nstat` 里 `TcpExtTCPBacklogDrop` 这两个间接量出来）、`nstat -az | grep -i backlog`（对应 `TCPBacklogCoalesce`、`TCPBacklogDrop` 两个计数）、`free -m` 里机器整体内存涨了多少。

没改的内核预计：
- 上限 `limit` = `sk_rcvbuf << 1` + `sk_sndbuf >> 1` + 65536。用默认值算：`sk_rcvbuf` 初值是 `sysctl_tcp_rmem[1]` = 131072（`net/ipv4/tcp.c:5352`，`tcp_init_sock` 里 `WRITE_ONCE(sk->sk_rcvbuf, ...)` 见 `net/ipv4/tcp.c:482`），`sk_sndbuf` 初值是 `sysctl_tcp_wmem[1]` = 16384（`net/ipv4/tcp.c:5348`，赋值见 `net/ipv4/tcp.c:481`）。代入：`131072*2 + 16384/2 + 65536 = 262144 + 8192 + 65536 = 335872` 字节，约 328 KiB。
- 待办累计的字节数（含待办队列自身和接收队列 `sk_rmem_alloc` 之和）逼近、超过这个数之后，新到的包开始被 `sk_add_backlog` 判满，`tcp_add_backlog` 返回真，上层走 `discard_and_relse`，计一次 `TCPBacklogDrop`。因为一个 TCP 段大约 1400 多字节（含 `truesize` 的放大，经验上 `truesize` 常比 `len` 大一截，具体放大多少待实验核实），预计几百个包之内（328 KiB ÷ 1400 字节左右 ≈ 230 多个，`truesize` 放大后更少）就会出现第一次丢。
- 机器内存占用：这条连接的待办队列的内存被这个上限钳住，不会无限涨。

改过的内核预计：
- 同样的灌包速度和时长下，`TCPBacklogDrop` 几乎不增长（或者只在真正触发 `-ENOMEM`/pfmemalloc 的极端情况下才增长）；待办队列占的内存随着灌包时间持续上涨，`free -m` 里可用内存持续下降；如果让灌包程序按时间上限（比如 60 秒）主动停止，应该能看到"没改的内核丢了一大批包、内存平了；改过的内核基本没丢包、内存一直在涨"的对照。

会干扰结果的因素：
- `tcp_add_backlog` 开头有"尝试合并到待办队列最后一个包"的逻辑（本记录"主路径"里省略的那一段，位置是 `net/ipv4/tcp_ipv4.c` 1973 行往下到 no_coalesce 之前），如果灌的包彼此能合并（序号连续、标志位匹配），会在不增加链表项数的情况下仍然增加 `sk_backlog.len`，这不影响"字节数是否超限"的判断，但会让"丢了几个包"这种计数口径和直觉对不上，实验要同时看字节数和包数两个指标。
- 程序卡在缺页等待的时间必须足够长，覆盖整个灌包阶段；如果 `userfaultfd` 配置有误（没有真正触发缺页、或者 handler 线程意外应答了），程序会提前把待办处理掉，待办就涨不起来——这个要在实验脚本里加一个"确认程序确实还没从 recv/send 返回"的检查（比如看它的线程状态或者 `/proc/<pid>/wchan`，具体做法待跑了再定）。

## 不这样做还能怎么做

1. 把它去掉（这次实验做的）：直接去掉待办队列的字节上限，让它跟着内存一直涨。代价：一个慢读、恶意发送方组合就能耗光机器内存，这正是 2010 年加这个上限之前的真实状况（第四篇 §9，Zhu Yi 的提交说明里写的就是这个场景：接收方程序在 `release_sock` 处理积压包时软中断是开着的，几个发送方一直灌，循环几乎不结束）。
2. 不去掉上限，但把上限设得非常大（比如改成几十 MB 一个连接），让单个连接能抗住更大的瞬时积压，又不至于完全没有上限。现实里有没有人调过这个具体系数，手头没有资料核实，待核。
3. 不改内核，改用 `setsockopt(SO_RCVBUF/SO_SNDBUF)` 从用户态把 `sk_rcvbuf`/`sk_sndbuf` 调大，从而间接推高 `limit`（因为 `limit` 本身是由这两个值算出来的）。这个办法不需要改源码，上限还在，只是数值变大；代价是这两个值也会影响接收/发送缓冲区本身的行为（09 sndbuf 那一篇的事），不是只影响待办队列，混着别的效果，不够干净。

## 对上哪条硬条件

主要对上 C7·进程不一定在场：程序不是一直盯着某条连接收包的，它可能正在忙别的事（这里特指"忙着拷贝数据到用户态内存，但被缺页卡住"），这段时间网络那一侧的包还在不停地到，必须有个地方先存着——这就是待办队列存在的原因。待办队列设上限这件事则对上 C8·一台机器上很多程序：一条连接的待办不能无限制地占用全机共用的内存，否则一个连接（或者一个恶意发送方）就能把同一台机器上别的程序也拖垮。

## 待核

1. `truesize` 相对 `len`的放大系数在这台内核、这个 MTU 下具体是多少，需要跑过一次小规模实验才能核实（用来更准地预测第一次丢包发生在第几个包）。
2. 让 server 程序"长时间占着锁又不让它真正阻塞失败"的具体实现（`userfaultfd` 不注册 handler 该怎么配置、要不要起一个 handler 线程但故意不响应），这部分手上没有现成验证过的代码，`exp/05-backlog/` 里给出的是一个尽量简化的版本（用 `madvise(MADV_DONTNEED)` 配合大块只读映射延后触发缺页，没有强依赖 `userfaultfd` 的系统调用细节），实际行为要跑了才知道是否如预期卡住；如果不够理想，备选是用 `ptrace` 在 `recv` 返回前把这个线程停下来，这个做法本记录没有展开。
3. （这一条原来是关于第一版那个造包程序的，随第一版一起删掉了。）
4. `tcp_add_backlog` 开头"尝试合并"那段逻辑里引用的 `psp_skb_coalesce_diff`、`tcp_skb_can_collapse_rx` 两个函数本次没有展开读（不是改动涉及的分支），它们是否会让灌包时的合并行为比预期更激进，待核。
5. `stuck_reader.c` 用 `userfaultfd` 系统调用把 `recv()` 卡住；`SYS_userfaultfd` 这个系统调用号在 arm64 下具体是多少，不在任务单给的源码范围内（syscall 号表在 `arch/` 和 `include/uapi/asm-generic/unistd.h`，`<K>` 没有给这部分），程序里没有硬编码数字，完全依赖目标机 glibc 的 `<sys/syscall.h>` 提供这个宏；如果目标虚拟机的 glibc 版本太旧没有这个宏，编译会报错，需要跑了才知道。另外，`include/uapi/linux/userfaultfd.h` 本身在写材料用的开发机（非 Linux 环境）上不存在，`stuck_reader.c` 里按 `<K>` 的该文件手写了用到的那几个结构体、常量和 ioctl 号（按 Linux 通用的 `_IOC` 编码公式手算），只做到了"结构体字段和任务单源码一致"，没能在真正的 Linux 头文件下通过编译检验，这部分请在虚拟机上跑之前先单独 `gcc -c stuck_reader.c` 确认一遍。

## 实验设计（第二版）

第一版（用原始套接字自己造包往连接里灌）没有跑，已经放弃。第二版只用普通 TCP socket（socket / connect / accept / send / recv / setsockopt）和普通网络配置命令（ip、tc、sysctl、ethtool），发包的一方是一条正常建立的 TCP 连接的另一端，不伪造、不篡改任何包。脚本和小程序在 `exp/05-backlog/`。

### 为什么守规矩的发送方平常装不过上限

上限是 `2 × sk_rcvbuf + sk_sndbuf / 2 + 64 KiB`（`net/ipv4/tcp_ipv4.c` 2088 到 2098 行），待办队列的字节数加接收队列的字节数超过它才丢（`sk_rcvqueues_full`，`include/net/sock.h` 1148 行）。发送方只会发对方通告窗口以内的数据，窗口是按接收缓冲区算的，所以平常待办队列装不到 `2 × sk_rcvbuf`。要让发送方手里的窗口比上限大，只能让两个数不同步：窗口是以前通告的，上限是按现在的 `sk_rcvbuf` 算的。

### 最后用的做法（想法甲）

1. server 先正常读 3 秒（`stuck_reader.c`）。client 用普通 `send` 持续写（`tcp_client.py`）。router 上给 server 方向加 5 毫秒延迟并限速 400 Mbit/s，这样发送方比 server 读得慢，接收队列保持接近空，窗口按收到的速率自己长到几 MB（实测 `SO_RCVBUF` 约 9 MB），client 的拥塞窗口长到约 2000 个包。client 网卡关 `tso off gso off`，每个包一个 MSS（1448 字节），待办队列里每个包的占用约 2344 字节，上限的位置能看清。
2. server 用 `setsockopt(SO_RCVBUF, 4096)` 把接收缓冲区改小（内核翻倍并抬到下限 8192），上限随之变成 `2 × 8192 + 46080 / 2 + 65536 = 104960` 字节。已经通告出去的窗口不会收回（`tcp_shrink_window` 默认为 0），client 仍然可以合规地发几 MB。
3. 紧接着 server 用 `poll` 等到接收队列里有数据，调一次 `recv`，目标是一块 `userfaultfd` 登记过、没人应答缺页的内存。`recv` 在拷贝第一页时卡在缺页上（`/proc/<pid>/stack` 里是 `handle_userfault` 加 `__arch_copy_to_user`），这期间 `tcp_recvmsg` 一直持有这条连接的锁，软中断到的包都进待办队列。卡 8 秒后，另一个线程关掉 userfaultfd，`recv` 继续并返回。
4. 放手后 server 把 `SO_RCVBUF` 改回 4 MB 再继续读，每秒记一次读到多少字节。

想法乙（先大包定窗口，再改成小包）没有用。想法甲在没改的内核上已经稳定看到 `TcpExtTCPBacklogDrop` 上涨，所以不需要乙。乙在改过的内核上随手试过一次、没有留日志：发送方的拥塞窗口按包数算，小包的总字节不够，待办只到 450 KB。

### 每一步量什么（脚本三个步骤，各两遍）

- 第一步 `check`：不改接收缓冲区，其余同上。看 `recv` 卡住期间的包确实走进了 `tcp_add_backlog`，并且在没改的内核上也不丢（上限约 18.9 MB，待办只到约 2.9 MB，就是窗口那么大）。这一步同时是对照：不让上限和窗口脱节，守规矩的发送方装不过上限。
- 第二步 `main`：做法如上。量 `TcpExtTCPBacklogDrop`、`TcpExtTCPBacklogCoalesce`（server 命名空间 `nstat`）；`probe.bt`（bpftrace，`kprobe` 挂 `tcp_add_backlog`，只看端口 9000）读每次调用时的 `sk_backlog.len`、`sk_rmem_alloc`、`sk_rcvbuf`、`sk_sndbuf`、返回值，算出上限，记第一次丢包的位置和卡住期间待办的最大值；`__release_sock` 的耗时（放手后处理完待办用多久）；client 命名空间的 `TcpRetransSegs`、`TcpExtTCPTimeouts`；server 命名空间的 `TcpExtTCPRcvQDrop`、`TcpExtTCPOFODrop`、`TcpExtRcvPruned`（待办处理完以后，接收队列那一关丢了多少）；放手后每秒 server 读到的字节数。
- 第三步 `norto`：同第二步，但 client 去 server 的路由上设 `rto_min 20s`，卡住期间没有 ACK 不会引起超时重发，之后的重发才能算到丢包头上；放手后观察 25 秒。

### 不做的

- 不守规矩的发送方（不看窗口一直灌）没有测，改过的内核上待办最多能涨到多少内存也没有测。
- 多条连接同时卡住、看全机 TCP 内存的可选项没有做。
