# 10 probe0：调研记录

## 一句话

一条连接身上的定时器，在 7.0 里实际是五个：重发定时器（`tcp_retransmit_timer`）、延迟确认定时器（`icsk_delack_timer`）、保活定时器（`icsk_keepalive_timer`）、两个高精度定时器（`pacing_timer`、`compressed_ack_timer`）。其中重发、零窗口探测、尾部丢包探测、乱序等待四件事共用同一个内核定时器，靠 `icsk_pending` 记下"这次到点要做哪一件"。零窗口探测（`ICSK_TIME_PROBE0`）在两处被装上：`tcp_check_probe_timer`（发不出去又没有在途的包时）和 `tcp_ack_probe`（收到对方的确认、窗口还是 0 时），到点后由 `tcp_probe_timer` 处理，发出探测包。这次改这两处，让非初始网络命名空间里的连接不再装这个定时器。预计的坏法：对方窗口已经重新打开，但"可以继续发了"的通知丢了一次以后，发送方没有任何定时器能把它叫醒，写操作一直停在原地。

## 结构

| 结构体 | 字段 | 位置 | 白话 |
|---|---|---|---|
| `struct sock` | `tcp_retransmit_timer`（和 `sk_timer`、`mptcp_retransmit_timer` 在同一个 union 里） | `include/net/sock.h:489-491` | 重发定时器；下面这几件事共用它 |
| `struct inet_connection_sock` | `icsk_pending` | `include/net/inet_connection_sock.h:108` | 共用的那个定时器这次到点要做哪一件（`ICSK_TIME_*`），0 是没有 |
| 同上 | `icsk_backoff` | `include/net/inet_connection_sock.h:109` | 退避次数；探测间隔 = 基数左移这么多位 |
| 同上 | `icsk_probes_out` | `include/net/inet_connection_sock.h:111` | 发出去还没人答的零窗口探测个数；收到任何确认就清零（`net/ipv4/tcp_input.c:4361`） |
| 同上 | `icsk_probes_tstamp` | `include/net/inet_connection_sock.h:139` | 第一次探测的时刻，给 `TCP_USER_TIMEOUT` 用；窗口打开时清零 |
| 同上 | `icsk_user_timeout` | `include/net/inet_connection_sock.h:140` | 程序用 `TCP_USER_TIMEOUT` 设的上限 |
| 同上 | `icsk_rto` | `include/net/inet_connection_sock.h:93` | 当前的重发超时；探测间隔的基数取它和 200 毫秒里较大的 |
| 同上 | `icsk_delack_timer` | `include/net/inet_connection_sock.h:88` | 延迟确认定时器，独立的一个 |
| 同上 | `icsk_keepalive_timer` | `include/net/inet_connection_sock.h:90` | 保活定时器，独立的一个 |
| 同上 | `icsk_ack.pending` | `include/net/inet_connection_sock.h:114` | 延迟确认的状态位，`ICSK_ACK_TIMER` 位表示延迟确认定时器已装上 |
| `struct tcp_sock` | `pacing_timer`、`compressed_ack_timer` | `include/linux/tcp.h:431-432` | 两个高精度定时器：发送节奏、合并确认 |
| 同上 | `packets_out` | `include/linux/tcp.h:308` | 在途（发出还没被确认）的包数；探测只在它为 0 时装 |
| 同上 | `snd_una`、`snd_wnd` | `include/linux/tcp.h:305`、`:223` | 最早没被确认的序号、对方通告的窗口；两个相加是对方窗口的右端（`tcp_wnd_end`，`include/net/tcp.h:1518-1521`） |
| `struct sock` | `sk_write_queue` | `include/net/sock.h:486` | 还没发出去的数据（`tcp_send_head` 取它的第一个包，`include/net/tcp.h:2199-2202`） |

哪几件事共用同一个定时器，由常量说明（`include/net/inet_connection_sock.h:146-150`）：重发 1、延迟确认 2、零窗口探测 3、尾部丢包探测 5、乱序等待 6。`inet_csk_reset_xmit_timer`（`include/net/inet_connection_sock.h:228-252`）里，重发、探测、尾部丢包探测、乱序等待四种走同一个分支：先把 `icsk_pending` 写成 `what`，再装 `sk->tcp_retransmit_timer`；延迟确认走另一个分支，装 `icsk_delack_timer`。所以同一时刻，共用的那个定时器只能为其中一件事服务，装新的就把旧的顶掉。

```c
	union {
		struct timer_list	sk_timer;
		struct timer_list	tcp_retransmit_timer;
		struct timer_list	mptcp_retransmit_timer;
	};
```

来源：`include/net/sock.h:488-492`


```c
	struct timer_list	  icsk_delack_timer;
	union {
		struct timer_list icsk_keepalive_timer;
		struct timer_list mptcp_tout_timer;
	};
```

来源：`include/net/inet_connection_sock.h:88-92`


```c
	__u8			  icsk_pending;
	__u8			  icsk_backoff;
	__u8			  icsk_syn_retries;
	__u8			  icsk_probes_out;
```

来源：`include/net/inet_connection_sock.h:108-111`


初始化在 `tcp_init_xmit_timers`（`net/ipv4/tcp_timer.c:896-906`）：重发/探测共用的那个到点调 `tcp_write_timer`，延迟确认调 `tcp_delack_timer`，保活调 `tcp_keepalive_timer`，再各挂一个高精度定时器。

## 主路径

装上定时器的路径（零窗口探测第一次上）：

```
tcp_sendmsg_locked 写入数据后 → tcp_push (net/ipv4/tcp.c:783)
  → __tcp_push_pending_frames (net/ipv4/tcp_output.c:3237)
      → tcp_write_xmit (net/ipv4/tcp_output.c:2966)
           对方窗口放不下下一个包：tcp_snd_wnd_test 不过，is_rwnd_limited，break (net/ipv4/tcp_output.c:3026-3029)
           没发出任何包，且没有在途包、写队列非空：返回 true (net/ipv4/tcp_output.c:3098)
      → tcp_check_probe_timer (include/net/tcp.h:1604)
           → tcp_reset_xmit_timer(sk, ICSK_TIME_PROBE0, 200ms 基数, true) (include/net/tcp.h:1571)
```

收到对方的确认以后（窗口还是 0）续装：

```
tcp_v4_rcv → … → tcp_rcv_established (net/ipv4/tcp_input.c:6519) → tcp_ack (net/ipv4/tcp_input.c:4246)
  没有在途包时走 no_queue 标号 (net/ipv4/tcp_input.c:4362-4363, 4410)
    → tcp_ack_probe (net/ipv4/tcp_input.c:3807, 调用在 4427)
         窗口打开：清退避、清 PROBE0 定时器 (3816-3819)
         窗口还是 0：用退避后的间隔重新装 PROBE0 (3823-3828)
  有在途包的确认走另一条路，之后 tcp_rcv_established 末尾的 tcp_data_snd_check (6710)
    → tcp_push_pending_frames → __tcp_push_pending_frames → 同上 tcp_check_probe_timer
```

到点以后：

```
定时器到点 → tcp_write_timer (net/ipv4/tcp_timer.c:729)
  程序不占着记录：→ tcp_write_timer_handler (694) → switch 到 ICSK_TIME_PROBE0 → tcp_probe_timer (388)
  程序占着记录：只记一个"延后"位 TCP_WRITE_TIMER_DEFERRED，程序放手时由 tcp_release_cb 补做 (net/ipv4/tcp_output.c:1329, 调 tcp_write_timer_handler 在 1347)
tcp_probe_timer → tcp_send_probe0 (net/ipv4/tcp_output.c:4602)
  → tcp_write_wakeup (4556) → 窗口为 0 时 tcp_xmit_probe_skb 发探测包
  → 再用 tcp_probe0_when 算下一次间隔，tcp_reset_xmit_timer 重新装 PROBE0 (4633)
```

第一段，装上定时器的两个函数。`tcp_probe0_base` 取"当前重发超时"和 200 毫秒里较大的（`TCP_RTO_MIN` 是 `HZ / 5`，`include/net/tcp.h:164`），源码注释说原因：发不出包的情况下不要把定时器装得太近，免得火上浇油：

```c
static inline unsigned long tcp_probe0_base(const struct sock *sk)
{
	return max_t(unsigned long, inet_csk(sk)->icsk_rto, TCP_RTO_MIN);
}

/* Variant of inet_csk_rto_backoff() used for zero window probes */
static inline unsigned long tcp_probe0_when(const struct sock *sk,
					    unsigned long max_when)
{
	u8 backoff = min_t(u8, ilog2(TCP_RTO_MAX / TCP_RTO_MIN) + 1,
			   inet_csk(sk)->icsk_backoff);
	u64 when = (u64)tcp_probe0_base(sk) << backoff;

	return (unsigned long)min_t(u64, when, max_when);
}

static inline void tcp_check_probe_timer(struct sock *sk)
{
	if (!tcp_sk(sk)->packets_out && !inet_csk(sk)->icsk_pending)
		tcp_reset_xmit_timer(sk, ICSK_TIME_PROBE0,
				     tcp_probe0_base(sk), true);
}
```

来源：`include/net/tcp.h:1588-1609`


这一段说：探测间隔 = 基数 << 退避次数，退避次数最多到 `ilog2(TCP_RTO_MAX / TCP_RTO_MIN) + 1`，总间隔不超过 `tcp_rto_max`（`TCP_RTO_MAX` 是 120 秒，`include/net/tcp.h:162-163`）。`tcp_check_probe_timer` 的条件是"没有在途的包，并且共用的定时器没有别的事排着"（`!icsk_pending`）：有在途包时，重发定时器会负责；没在途包又发不出去，才需要探测。这个函数没有别的前提，所以只要被调用时窗口放不下，就会装上。

第二段，什么时候调用它：

```c
void __tcp_push_pending_frames(struct sock *sk, unsigned int cur_mss,
			       int nonagle)
{
	/* If we are closed, the bytes will have to remain here.
	 * In time closedown will finish, we empty the write queue and
	 * all will be happy.
	 */
	if (unlikely(sk->sk_state == TCP_CLOSE))
		return;

	if (tcp_write_xmit(sk, cur_mss, nonagle, 0,
			   sk_gfp_mask(sk, GFP_ATOMIC)))
		tcp_check_probe_timer(sk);
}
```

来源：`net/ipv4/tcp_output.c:3237-3250`


`tcp_write_xmit` 的返回值是 true 表示"没有在途的包，写队列里有数据，但这一趟什么也没发出去"（`net/ipv4/tcp_output.c:3098`，函数头上的注释 2963-2964 也这么写）。这正是对方窗口为 0 时的样子，所以此时调 `tcp_check_probe_timer`。

第三段，到点以后的处理函数（分两段摘录）：

```c
static void tcp_probe_timer(struct sock *sk)
{
	struct inet_connection_sock *icsk = inet_csk(sk);
	struct sk_buff *skb = tcp_send_head(sk);
	struct tcp_sock *tp = tcp_sk(sk);
	int max_probes;

	if (tp->packets_out || !skb) {
		WRITE_ONCE(icsk->icsk_probes_out, 0);
		icsk->icsk_probes_tstamp = 0;
		return;
	}

	/* RFC 1122 4.2.2.17 requires the sender to stay open indefinitely as
	 * long as the receiver continues to respond probes. We support this by
	 * default and reset icsk_probes_out with incoming ACKs. But if the
	 * socket is orphaned or the user specifies TCP_USER_TIMEOUT, we
	 * kill the socket when the retry count and the time exceeds the
	 * corresponding system limit. We also implement similar policy when
	 * we use RTO to probe window in tcp_retransmit_timer().
	 */
	if (!icsk->icsk_probes_tstamp) {
		icsk->icsk_probes_tstamp = tcp_jiffies32;
	} else {
```

来源：`net/ipv4/tcp_timer.c:388-411`


```c
		u32 user_timeout = READ_ONCE(icsk->icsk_user_timeout);

		if (user_timeout &&
		    (s32)(tcp_jiffies32 - icsk->icsk_probes_tstamp) >=
		     msecs_to_jiffies(user_timeout))
			goto abort;
	}
	max_probes = READ_ONCE(sock_net(sk)->ipv4.sysctl_tcp_retries2);
	if (sock_flag(sk, SOCK_DEAD)) {
		unsigned int rto_max = tcp_rto_max(sk);
		const bool alive = inet_csk_rto_backoff(icsk, rto_max) < rto_max;

		max_probes = tcp_orphan_retries(sk, alive);
		if (!alive && icsk->icsk_backoff >= max_probes)
			goto abort;
		if (tcp_out_of_resources(sk, true))
			return;
	}

	if (icsk->icsk_probes_out >= max_probes) {
abort:		tcp_write_err(sk);
	} else {
		/* Only send another probe if we didn't close things up. */
		tcp_send_probe0(sk);
	}
}
```

来源：`net/ipv4/tcp_timer.c:412-437`


白话：有在途包或者写队列空，就不用探测，直接返回。程序没设 `TCP_USER_TIMEOUT` 时，只要对方一直在回应，探测可以无限继续（注释引的是 RFC 1122 4.2.2.17）；对方一直不回应则超过 `tcp_retries2`（默认 15，`include/net/tcp.h:119`）次探测后 `tcp_write_err` 关连接。`SOCK_DEAD` 的（程序已 close 的孤儿连接）用孤儿重试次数。

第四段，发探测包并续装：

```c
void tcp_send_probe0(struct sock *sk)
{
	struct inet_connection_sock *icsk = inet_csk(sk);
	struct tcp_sock *tp = tcp_sk(sk);
	struct net *net = sock_net(sk);
	unsigned long timeout;
	int err;

	err = tcp_write_wakeup(sk, LINUX_MIB_TCPWINPROBE);

	if (tp->packets_out || tcp_write_queue_empty(sk)) {
		/* Cancel probe timer, if it is not required. */
		WRITE_ONCE(icsk->icsk_probes_out, 0);
		icsk->icsk_backoff = 0;
		icsk->icsk_probes_tstamp = 0;
		return;
	}

	WRITE_ONCE(icsk->icsk_probes_out, icsk->icsk_probes_out + 1);
	if (err <= 0) {
		if (icsk->icsk_backoff < READ_ONCE(net->ipv4.sysctl_tcp_retries2))
			icsk->icsk_backoff++;
		timeout = tcp_probe0_when(sk, tcp_rto_max(sk));
	} else {
		/* If packet was not sent due to local congestion,
		 * Let senders fight for local resources conservatively.
		 */
		timeout = TCP_RESOURCE_PROBE_INTERVAL;
	}

	timeout = tcp_clamp_probe0_to_user_timeout(sk, timeout);
	tcp_reset_xmit_timer(sk, ICSK_TIME_PROBE0, timeout, true);
}
```

来源：`net/ipv4/tcp_output.c:4602-4634`


`tcp_write_wakeup`（`net/ipv4/tcp_output.c:4556`）里：如果窗口并不是 0（写队列第一个包的起点还在对方窗口右端之前），就发一个能放得下的部分包；否则发一个不带数据的探测包（`tcp_xmit_probe_skb`）。发完以后 `icsk_probes_out` 加一，`icsk_backoff` 加一（不超过 `tcp_retries2`），并且重新装 PROBE0。所以探测是自己续自己的：每次到点都装下一次。

第五段，收到确认以后的 `tcp_ack_probe`：

```c
static void tcp_ack_probe(struct sock *sk)
{
	struct inet_connection_sock *icsk = inet_csk(sk);
	struct sk_buff *head = tcp_send_head(sk);
	const struct tcp_sock *tp = tcp_sk(sk);

	/* Was it a usable window open? */
	if (!head)
		return;
	if (!after(TCP_SKB_CB(head)->end_seq, tcp_wnd_end(tp))) {
		icsk->icsk_backoff = 0;
		icsk->icsk_probes_tstamp = 0;
		inet_csk_clear_xmit_timer(sk, ICSK_TIME_PROBE0);
		/* Socket must be waked up by subsequent tcp_data_snd_check().
		 * This function is not for random using!
		 */
	} else {
		unsigned long when = tcp_probe0_when(sk, tcp_rto_max(sk));

		when = tcp_clamp_probe0_to_user_timeout(sk, when);
		tcp_reset_xmit_timer(sk, ICSK_TIME_PROBE0, when, true);
	}
}
```

来源：`net/ipv4/tcp_input.c:3807-3829`


窗口打开（写队列第一个包的结尾在对方窗口右端之内）就把退避清零、清掉定时器，由随后的 `tcp_data_snd_check` 去发；窗口还是 0 就再装一次。注意：探测包得到的回答（带着窗口的确认）走的就是这里。

到点时程序正占着记录怎么办：

```c
static void tcp_write_timer(struct timer_list *t)
{
	struct sock *sk = timer_container_of(sk, t, tcp_retransmit_timer);

	/* Avoid locking the socket when there is no pending event. */
	if (!smp_load_acquire(&inet_csk(sk)->icsk_pending))
		goto out;

	bh_lock_sock(sk);
	if (!sock_owned_by_user(sk)) {
		tcp_write_timer_handler(sk);
	} else {
		/* delegate our work to tcp_release_cb() */
		if (!test_and_set_bit(TCP_WRITE_TIMER_DEFERRED, &sk->sk_tsq_flags))
			sock_hold(sk);
	}
	bh_unlock_sock(sk);
out:
```

来源：`net/ipv4/tcp_timer.c:729-746`


程序占着记录时不处理，只在 `sk_tsq_flags` 里置 `TCP_WRITE_TIMER_DEFERRED`，等程序放手时 `tcp_release_cb` 看到这一位，补调 `tcp_write_timer_handler`（`net/ipv4/tcp_output.c:1346-1349`）。注意：这里先看 `icsk_pending` 是否为 0，为 0 就什么也不做（`net/ipv4/tcp_timer.c:734-735`），所以没装过的探测定时器不会有任何残留动作。

## 改的那一处

改两处，都是"不是初始命名空间就不装"：

1. `include/net/tcp.h:1604` 的 `tcp_check_probe_timer`：函数开头加 `if (!net_eq(sock_net(sk), &init_net)) return;`。这是第一次装探测定时器的地方（`__tcp_push_pending_frames`，`net/ipv4/tcp_output.c:3249`，是它唯一的调用者）。
2. `net/ipv4/tcp_input.c:3824-3828` 的 `tcp_ack_probe` 的 else 分支：在 `tcp_reset_xmit_timer` 之前加同样的判断并 `return`。这是任务单没写的第二处。原因：窗口为 0 时对方发来的零窗口确认（没有在途包的那种）会走 `tcp_ack` 的 `no_queue`，再从这里把 PROBE0 装上。只改第一处，这种确认会把定时器又装回来，实验就不再是"去掉探测定时器"。

同一件事在别处还有没有装它的代码：`grep ICSK_TIME_PROBE0` 在 `net/`、`include/` 里的装的位置是三处：`net/ipv4/tcp_input.c:3827`（改了）、`net/ipv4/tcp_output.c:4633`（`tcp_send_probe0`，只在定时器到点后进入，定时器不装就进不来，留着）、`include/net/tcp.h:1607`（改了）。另外两处是读：`net/ipv4/tcp_ipv4.c:2868` 和 `net/ipv4/inet_diag.c:291`，只是给 `ss` / `/proc/net/tcp` 报告"现在是不是探测定时器"，留着。

改成"一个点拦住"的另一种写法：在 `tcp_reset_xmit_timer`（`include/net/tcp.h:1571`）里对 `what == ICSK_TIME_PROBE0` 直接返回，可以一次挡住三处，但会让每个调用者都多一个判断；这次按改动最小、位置和任务单一致选了两处。

补丁见 `src/patches/10-probe0.patch`，两个文件，共加 6 行。

改了以后可能的副作用：
- 不会让内核崩：只是少装一个定时器，`tcp_write_timer_handler` 遇到 `icsk_pending == 0` 直接返回（`net/ipv4/tcp_timer.c:699-701`）。
- 虚拟机自己的 ssh 在初始命名空间里，判断是 `net_eq(sock_net(sk), &init_net)`，不受影响。
- 命名空间里的连接：只要对方窗口关了又丢了通知，发送方就一直停着。没有别的定时器会替它处理（没有在途包，重发定时器没装；保活默认不开）。这是想看到的现象，不是副作用。

编译要注意的：`net_eq` 和 `sock_net` 都是内联函数，`init_net` 在 `include/net/net_namespace.h:209` 声明（`net_eq` 的定义在 `include/net/net_namespace.h:302` 和 `:332`，两种配置各一份）。`include/net/tcp.h` 已经通过 `net/inet_hashtables.h` 等间接包含 `net_namespace.h`（`include/net/inet_hashtables.h:361` 用了 `net_eq`），不需要新加头文件。`tcp_ack_probe` 里提前 `return` 以后，前面算出的 `when` 变量只是没用到的局部值，不会引起未使用变量警告（它在 return 之后的语句里仍有使用）。改的是 `tcp.h`，用到它的所有 `.c` 都要重编，这是正常的。（我这里没法编译，上面都是读源码的结论。）

## 实验设计

拓扑：三个命名空间 client（10.0.1.2）、router（10.0.1.1 / 10.0.2.1，开转发）、server（10.0.2.2），两段 veth，每段加 10 毫秒延迟，往返约 40 毫秒。

步骤（`src/exp/10-probe0/`）：
1. server（`zwserver.py`）把接收缓冲区设成 64 KiB（`SO_RCVBUF`，内核会翻倍），accept 以后不读，等一个 `go` 文件。
2. client（`zwclient.py`）把发送缓冲区设成 256 KiB，向 server 写 4 MiB，每 64 KiB 记一行进度。写到发送缓冲区和对方接收缓冲区都满了就停（对方窗口为 0）。
3. 指挥程序（`drive.py`）看 client 的进度，一秒不动就认为停在零窗口，在 client 一侧 `ss -tnoi` 里看有没有 `timer:(persist,...)`（`inet_diag.c:291-292` 里探测定时器的编号是 4，`ss` 显示为 persist，这一条要靠虚拟机里确认）。
4. 在 router 上用 nft 丢掉 server 发往 client 的所有包（源地址 10.0.2.2、源端口 9000），马上建 `go` 文件让 server 读完缓冲区里的数据（它会发出"窗口开了"的确认，被丢掉）；0.8 秒后撤掉丢包规则。
5. 最多再等 60 秒，看 client 能不能把 4 MiB 写完。

量什么：client 停住时有没有 persist 定时器；`nstat` 里 `TcpExtTCPWinProbe` 的增量（探测包个数）；撤掉丢包后 client 第一次有新进度的时刻（相对 `go`）；是否写完；server 收到多少字节。全部写进 `logs/<标签>-summary.txt`。

预计（没改的内核）。探测间隔 = 基数 << 退避次数，基数 = max(icsk_rto, 200 毫秒)；往返 40 毫秒时 icsk_rto 就是下限 200 毫秒，所以基数是 0.2 秒（`include/net/tcp.h:1588-1592`）。每次探测发出时 `icsk_backoff` 加一（`net/ipv4/tcp_output.c:4622-4623`），对方的回答到了 `tcp_ack_probe` 又按新的退避次数重装一次（从回答到达的时刻起算）。从装上定时器的时刻（记作 0）起：第 1 次探测在 0.2 秒；回答在 0.24 秒到，重装 0.4 秒，第 2 次在 0.64 秒；回答 0.68，重装 0.8，第 3 次在 1.48 秒；回答 1.52，重装 1.6，第 4 次在 3.12 秒。client 停住后一秒才被判定，丢包从约 1.1 秒开始、持续 0.8 秒到约 1.9 秒：第 3 次探测（约 1.48 秒）的回答落在丢包期内被丢掉，第 4 次（约 3.12 秒）的回答带着新窗口，client 恢复。所以预计：恢复的时刻在停住后约 3.1 到 3.2 秒，即 `go` 之后约 2.0 秒；探测包个数 4 到 5；`persist_timer_seen_at_stall=1`。数字是推算，推算依赖"回答在到达后重装"这一条，细节以实测为准。

预计（改过的内核）：`persist_timer_seen_at_stall=0`；`win_probes=0`；60 秒内 client 没有新进度，`recovered=0`，`server_recv_bytes` 停在 `go` 之前接收缓冲区里有的那些（约 64 到 128 KiB 量级，以实测为准）。

会干扰结果的因素：
- 判定"停住"用的是进度一秒不动，和探测时刻的相对位置有 0.05 秒左右的抖动；如果丢包撤得太早，第 3 次探测的回答会通过，恢复提前到约 1.5 秒（对结论没影响，但对时间的预计会变），所以丢包设 0.8 秒而不是更短。
- 对方窗口打开的通知不止一个（读几次就可能发几次，见 `__tcp_cleanup_rbuf`，`net/ipv4/tcp.c:1566-1617`），都在丢包期内，所以都丢了；之后 client 一侧没有新数据到 server，server 不会再发任何包。
- `SO_RCVBUF` 设的是 64 KiB，窗口是这个量级，恢复以后 4 MiB 约需要 4 MiB / (窗口 / 往返时间) 的时间，只看"第一次有新进度"，不看写完用时。
- veth 上大包不拆，对本实验没有影响（包不会被丢在中间）。
- netem 的排队上限（默认 1000 个包）在这个流量下不会碰到。

## 不这样做还能怎么做

1. 去掉探测定时器（这次实验）：发送方完全靠接收方主动通知窗口。违反 C3·延迟不可预知 和 C4·对方能收多少只有对方知道（窗口打开的通知本身也会丢，丢了就永远不知道），代价是死锁；现实里没有人这样做，因为 RFC 1122 4.2.2.17 要求实现探测零窗口（源码注释 `net/ipv4/tcp_timer.c:401-410` 里引了这一条）。
2. 接收方自己重复发窗口更新（不靠发送方探测）：窗口通知由接收方的定时器重发直到被确认。这样把负担放到接收方，要求接收方对每个零窗口连接都维护定时器，违反 C8·一台机器上很多程序（接收方要为每个关了窗口的连接都留一个定时器，而发送方本来就要为这条连接记状态）。现实里谁这么做过：凭记忆，待核。
3. 发送方用重发定时器顶替：把没发出去的第一个包当作"在途"，让重发定时器去重发它。7.0 里重发定时器到点时已经有一个零窗口分支：`tcp_retransmit_timer` 里 `!tp->snd_wnd` 且不是孤儿连接时，注释写的是"对方把窗口缩到 0，我们的重发变成了零窗口探测，但不要因此超时断开"（`net/ipv4/tcp_timer.c:561-567`）。也就是说内核在重发定时器里也留了一条路，但那只覆盖"已经发出去、还没被确认的包"（`packets_out` 非 0），不覆盖本实验的"没有在途包、写队列里有数据"。现实里谁这么做过：凭记忆，待核。

## 对上哪条硬条件

C4·对方能收多少只有对方知道：窗口是对方通告的，通告可能丢，所以发送方得自己去问；C3·延迟不可预知：问的间隔不能固定，只能指数退避，上限 `tcp_rto_max`；C7·进程不一定在场：对方的程序没在读时窗口才会是 0，而发送方的程序可能也不在（孤儿连接），探测要由内核自己续，不靠任何进程。

## 待核

1. `ss` 里探测定时器的显示名是不是 `persist`：源码里 `inet_diag.c:291-292` 给的编号是 4，显示名在 iproute2 里，不在 `<K>` 里，要在虚拟机里确认；`drive.py` 的判断依赖 `timer:(persist`。
2. 预计的探测时刻（0.2 / 0.64 / 1.48 / 3.12 秒）是按"回答到达后按退避次数重装"推算的，没有实测；`tcp_ack_probe` 之前是否还有别的路径提前重装，没有逐条追踪，实测的 `win_probes` 和恢复时刻要和这个预计对。
3. `tcp_retransmit_timer` 里零窗口分支（`net/ipv4/tcp_timer.c:561` 之后）只读了开头和注释，后面怎么处理没有读完；第三个候选里的结论只依赖它的开头。
4. 保活定时器（`tcp_keepalive_timer`，`net/ipv4/tcp_timer.c:779`）在 7.0 里除了保活还干别的事没有核；记录里只把它算作独立的一个定时器。`tcp_sock` 里是否还有别的定时器（例如 `tcp_sk` 的 TSQ 相关）没有逐字段扫描，"五个"是按已读到的数的。
5. 改过的内核里，client 停住以后 `server_recv_bytes` 的准确数要实测。
6. 每个函数"编译要注意的"都只是读源码的结论，没有编译过。
7. 第二个候选（接收方重发窗口更新）和第三个候选里"谁这么做过"都是凭记忆，没有资料。
