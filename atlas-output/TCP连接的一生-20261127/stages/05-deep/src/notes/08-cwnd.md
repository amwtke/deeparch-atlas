# 08 cwnd 拥塞窗口：调研记录

## 一句话

拥塞窗口（源码里的 `snd_cwnd`，用 `tcp_snd_cwnd()` 读）在 7.0 里是连接记录里的一个数，发送路径 `tcp_write_xmit` 每发一个大包之前先问 `tcp_cwnd_test`："在途的包数离这个数还差多少"。这次实验在不是初始网络命名空间的连接上，让这一问永远回答"想发多少发多少"（一个大包最多能带的段数），发送速度就只剩对方窗口（`snd_wnd`）和几处本机一侧的限制管。预计：对方窗口大于窄路能装下的量以后，发送方不再试探，窄路队列被灌满，丢包数、重发数、超时数都比没改的内核高很多，实际收到的速度反而下降。但有两处别的地方也用到拥塞窗口（发送缓冲区自动放大、`tcp_tso_should_defer` 里的断言），改的时候要一起处理，见"改的那一处"。

## 结构

| 结构体 | 字段 | 位置 | 白话 |
|---|---|---|---|
| `tcp_sock` | `snd_cwnd` | include/linux/tcp.h:225 | 拥塞窗口，单位是包（段）。读用 `tcp_snd_cwnd()`，写用 `tcp_snd_cwnd_set()`（include/net/tcp.h:1460、1465） |
| `tcp_sock` | `snd_ssthresh` | include/linux/tcp.h:249 | 慢启动门限，窗口小于它时是慢启动（`tcp_in_slow_start`，include/net/tcp.h:1471-1473） |
| `tcp_sock` | `snd_wnd` | include/linux/tcp.h:223 | 对方窗口：对方最近一次通告的、还能收多少字节 |
| `tcp_sock` | `packets_out` | include/linux/tcp.h:308 | 发出去、还没被确认的包数 |
| `tcp_sock` | `sacked_out`、`lost_out`、`retrans_out` | include/linux/tcp.h:228、227、245 | 被选择确认的包数、被判成丢了的包数、正在重发的包数 |
| `tcp_sock` | `snd_cwnd_clamp` | include/linux/tcp.h:423 | 窗口涨不过这个数 |
| `tcp_sock` | `snd_cwnd_used`、`snd_cwnd_stamp` | include/linux/tcp.h:424、425 | 记窗口最近有没有用满，闲了太久要缩（`tcp_cwnd_validate`） |
| `tcp_sock` | `is_cwnd_limited`、`max_packets_out` | include/linux/tcp.h:235、340 | 最近一个窗口里是不是被拥塞窗口卡住过；涨窗口的算法只在被卡住时才涨 |
| `tcp_sock` | `prior_cwnd` | include/linux/tcp.h:426 | 进入丢包恢复之前的窗口 |
| `inet_connection_sock` | `icsk_ca_ops`、`icsk_ca_state` | include/net/inet_connection_sock.h:98、103 | 当前用的算法（cubic）的一组函数；当前状态（Open、Recovery、Loss 等） |
| 函数 | `tcp_packets_in_flight` | include/net/tcp.h:1453-1456 | 在途包数 = `packets_out - (sacked_out + lost_out) + retrans_out` |

结构体和读写函数的原文：

`include/linux/tcp.h:223-228`

```c
	u32	snd_wnd;	/* The window we expect to receive	*/
	u32	mss_cache;	/* Cached effective mss, not including SACKS */
	u32	snd_cwnd;	/* Sending congestion window		*/
	u32	prr_out;	/* Total number of pkts sent during Recovery. */
	u32	lost_out;	/* Lost packets			*/
	u32	sacked_out;	/* SACK'd packets			*/
```

`include/net/tcp.h:1453-1467`

```c
static inline unsigned int tcp_packets_in_flight(const struct tcp_sock *tp)
{
	return tp->packets_out - tcp_left_out(tp) + tp->retrans_out;
}

#define TCP_INFINITE_SSTHRESH	0x7fffffff

static inline u32 tcp_snd_cwnd(const struct tcp_sock *tp)
{
	return tp->snd_cwnd;
}

static inline void tcp_snd_cwnd_set(struct tcp_sock *tp, u32 val)
{
	WARN_ON_ONCE((int)val <= 0);
```

`include/linux/tcp.h:422-427`

```c
	u32	snd_cwnd_cnt;	/* Linear increase counter		*/
	u32	snd_cwnd_clamp; /* Do not allow snd_cwnd to grow above this */
	u32	snd_cwnd_used;
	u32	snd_cwnd_stamp;
	u32	prior_cwnd;	/* cwnd right before starting loss recovery */
	u32	prr_delivered;	/* Number of newly delivered packets to
```

## 主路径

调用链（发送一侧，数据从程序到线上）：

- 程序 `send` → `tcp_sendmsg_locked`（net/ipv4/tcp.c:1130）把数据放进发送队列 → `tcp_push`（net/ipv4/tcp.c:751，在 783 行调下一个）→ `__tcp_push_pending_frames`（net/ipv4/tcp_output.c:3237）→ `tcp_write_xmit`（net/ipv4/tcp_output.c:2966）→ 循环里每个包：`tcp_pacing_check`（3008）→ `tcp_cwnd_test`（3011）→ `tcp_snd_wnd_test`（3026）→ Nagle 或 `tcp_tso_should_defer`（3031-3041）→ `tcp_mss_split_point`（3045）→ `tcp_small_queue_check`（3053）→ `tcp_transmit_skb`（3064）。
- 确认进来推动发送：`tcp_ack`（net/ipv4/tcp_input.c:4246）→ `tcp_cong_control`（tcp_input.c:3858）改拥塞窗口 → `tcp_xmit_recovery`（tcp_input.c:4165）或收尾处的 `tcp_data_snd_check`（tcp_input.c:6125）→ 回到 `tcp_write_xmit`。
- 重发走另一个函数：`tcp_xmit_retransmit_queue`（tcp_output.c:3727，要紧的是 3753-3755），它自己也拿拥塞窗口卡一次。

`tcp_sendmsg_locked` 调 `tcp_push` 的位置（tcp.c:1415、1428、1483）和 `tcp_ack` 调 `tcp_xmit_recovery` 的位置（tcp_input.c:4407、4443）只核了行号，没有读全文（见待核）。

第一段：`tcp_write_xmit` 里发一个包之前依次过的几道检查。

`net/ipv4/tcp_output.c:3008-3041`

```c
		if (tcp_pacing_check(sk))
			break;

		cwnd_quota = tcp_cwnd_test(tp);
		if (!cwnd_quota) {
			if (push_one == 2)
				/* Force out a loss probe pkt. */
				cwnd_quota = 1;
			else
				break;
		}
		cwnd_quota = min(cwnd_quota, max_segs);
		missing_bytes = cwnd_quota * mss_now - skb->len;
		if (missing_bytes > 0)
			tcp_grow_skb(sk, skb, missing_bytes);

		tso_segs = tcp_set_skb_tso_segs(skb, mss_now);

		if (unlikely(!tcp_snd_wnd_test(tp, skb, mss_now))) {
			is_rwnd_limited = true;
			break;
		}

		if (tso_segs == 1) {
			if (unlikely(!tcp_nagle_test(tp, skb, mss_now,
						     (tcp_skb_is_last(sk, skb) ?
						      nonagle : TCP_NAGLE_PUSH))))
				break;
		} else {
			if (!push_one &&
			    tcp_tso_should_defer(sk, skb, &is_cwnd_limited,
						 &is_rwnd_limited, max_segs))
				break;
		}
```

白话：循环每次取发送队列头上的一个包（可能是装着好几个包数据的大容器）。先问发送节奏（`tcp_pacing_check`，只有算法或套接字要求内核自己按速率发时才会拦）；再问拥塞窗口（3011-3018）：`tcp_cwnd_test` 返回"还能发几个段"，0 就停，`push_one == 2` 是尾部丢包探测，强制发一个；然后把配额夹到一个大包最多带的段数 `max_segs`（3019），配额不够一个整包时用 `tcp_grow_skb` 把后面的数据并进来凑满（3020-3022）；再问对方窗口（3026-3029）；再问小包合并（单段）或大包要不要再等一等（`tcp_tso_should_defer`，多段）。这里"拥塞窗口"和"对方窗口"是两道独立的检查，谁先不通过谁拦。因为 C5·路上容量没人报，窗口这个数得自己试出来，所以这道检查放在对方窗口之前，且每发一个包就重新问一遍。

第二段：拥塞窗口检查本身。

`net/ipv4/tcp_output.c:2303-2317`

```c
static u32 tcp_cwnd_test(const struct tcp_sock *tp)
{
	u32 in_flight, cwnd, halfcwnd;

	in_flight = tcp_packets_in_flight(tp);
	cwnd = tcp_snd_cwnd(tp);
	if (in_flight >= cwnd)
		return 0;

	/* For better scheduling, ensure we have at least
	 * 2 GSO packets in flight.
	 */
	halfcwnd = max(cwnd >> 1, 1U);
	return min(halfcwnd, cwnd - in_flight);
}
```

白话：`in_flight` 是在途包数；已经不小于窗口就返回 0，不让发；否则返回"窗口的一半"和"窗口剩余"里小的那个，注释里说是为了让在途至少有两个大包，调度好看一点。这个函数只有 `tcp_write_xmit` 一个调用点（3011）。

第三段：发完以后，窗口"有没有用满"的记录。

`net/ipv4/tcp_output.c:3085-3086`

```c
	is_cwnd_limited |= (tcp_packets_in_flight(tp) >= tcp_snd_cwnd(tp));
	if (likely(sent_pkts || is_cwnd_limited))
```

白话：只要这次循环里发了包，或者在途数已经到了窗口，就调 `tcp_cwnd_validate`，把"有没有被窗口卡住"记进 `is_cwnd_limited`。涨窗口的算法（cubic 的 `cubictcp_cong_avoid`，net/ipv4/tcp_cubic.c:325-338 附近）只在 `tcp_is_cwnd_limited()` 为真时才涨窗口。

第四段：窗口怎么变（不在改动里，但决定改完以后窗口是什么样）。

`net/ipv4/tcp_input.c:3858-3876`

```c
static void tcp_cong_control(struct sock *sk, u32 ack, u32 acked_sacked,
			     int flag, const struct rate_sample *rs)
{
	const struct inet_connection_sock *icsk = inet_csk(sk);

	if (icsk->icsk_ca_ops->cong_control) {
		icsk->icsk_ca_ops->cong_control(sk, ack, flag, rs);
		return;
	}

	if (tcp_in_cwnd_reduction(sk)) {
		/* Reduce cwnd if state mandates */
		tcp_cwnd_reduction(sk, acked_sacked, rs->losses, flag);
	} else if (tcp_may_raise_cwnd(sk, flag)) {
		/* Advance cwnd if state allows */
		tcp_cong_avoid(sk, ack, acked_sacked);
	}
	tcp_update_pacing_rate(sk);
}
```

白话：收到确认后，处在"收缩"状态（Recovery、CWR）就调 `tcp_cwnd_reduction` 按比例减，否则调算法的 `cong_avoid` 涨。窗口照常变，只是发送路径不再看它。

`net/ipv4/tcp_input.c:2570-2575`

```c
		tcp_ca_event(sk, CA_EVENT_LOSS);
		tcp_init_undo(tp);
	}
	tcp_snd_cwnd_set(tp, tcp_packets_in_flight(tp) + 1);
	tp->snd_cwnd_cnt   = 0;
	tp->snd_cwnd_stamp = tcp_jiffies32;
```

白话：超时进入 Loss 状态时窗口被设成"在途包数 + 1"，不是设成 1。在途包数此时已经不受窗口限制，可能很大，所以改过的内核里超时之后窗口不会掉到很小。

## 改的那一处

补丁：src/patches/08-cwnd.patch，只改 net/ipv4/tcp_output.c，两处，都只对 `!net_eq(sock_net(sk), &init_net)` 的连接生效。

第一处，`tcp_write_xmit` 里 3011 行：

- 原来：`cwnd_quota = tcp_cwnd_test(tp);`
- 改成：非初始命名空间时 `cwnd_quota = max_segs;`，否则照旧调 `tcp_cwnd_test`。
- 为什么这一行就够：这是整个函数里唯一问拥塞窗口的地方；配额等于 `max_segs` 以后，3019 行的 `min` 不变，3020-3022 行会把一个大包补满，之后只剩对方窗口、Nagle/推迟、小队列、发送节奏几道检查。

第二处，`tcp_tso_should_defer`（net/ipv4/tcp_output.c:2431 开始）开头加一句：非初始命名空间时直接 `goto send_now`（不推迟）。

- 为什么必须改：这个函数里有 `BUG_ON(tcp_snd_cwnd(tp) <= in_flight);`（2459）。原来能走到这里，是因为 3011 行已经保证窗口大于在途数。第一处改完以后，在途数可以超过窗口，走到这行就会让内核崩（oops，那一个命名空间里的连接会连带整台机器出问题）。它只在 `tso_segs > 1` 且不是 `push_one` 时被调（3037-3040）。
- 副作用：这个函数本来是"大包凑不满就等一等，少拆包"，现在不等了，发出的大包会更碎一点。不影响本实验要量的东西（丢包、重发、超时、速度）。

`net/ipv4/tcp_output.c:2456-2464`

```c
	in_flight = tcp_packets_in_flight(tp);

	BUG_ON(tcp_skb_pcount(skb) <= 1);
	BUG_ON(tcp_snd_cwnd(tp) <= in_flight);

	send_win = tcp_wnd_end(tp) - TCP_SKB_CB(skb)->seq;

	/* From in_flight test above, we know that cwnd > in_flight.  */
	cong_win = (tcp_snd_cwnd(tp) - in_flight) * tp->mss_cache;
```

同一件事在别处还有没有把关的代码：

- 重发路径 `tcp_xmit_retransmit_queue`（tcp_output.c:3753-3755）：`segs = tcp_snd_cwnd(tp) - tcp_packets_in_flight(tp); if (segs <= 0) break;`。这次留着不改，因为任务只是去掉发新数据时的这一道；重发仍然受窗口限制。后果见"待核"第 3 条（收缩状态下窗口会被设成在途数加一点，所以大概率仍能重发，但没跑过）。
- `tcp_tsq_write`（tcp_output.c:1258，比较在 1266）里调重发之前也比一次窗口，同理留着。
- `tcp_mtu_probe`（tcp_output.c:2718-2723）：在途数加 2 超过窗口就返回 0，而 `tcp_write_xmit` 里 `result == 0` 会直接 `return false`（不发）。只在 `tcp_mtu_probing` 打开时才会走到那里，默认关，实验不开。
- 发送缓冲区自动放大 `tcp_sndbuf_expand`（net/ipv4/tcp_input.c:605-635）用窗口算要多大，`tcp_should_expand_sndbuf`（tcp_input.c:6088）在"在途数不小于窗口"时拒绝放大。改完以后在途数几乎总是不小于窗口，发送缓冲区停在起始值附近，这本身会限制在途数据量。这是改了拥塞窗口以后另一个"借窗口来限速"的地方，不用改，但是实验要考虑它（步骤 B1 把它去掉）。

`net/ipv4/tcp_input.c:622-634`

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
```

- 发送节奏和小队列：`tcp_small_queue_check`（tcp_output.c:2835 起）的上限 `max(2 * skb->truesize, sk_pacing_rate >> sk_pacing_shift)`，再取 `tcp_limit_output_bytes`（默认 4 MiB，net/ipv4/tcp_ipv4.c:3559）。`sk_pacing_rate` 由 `tcp_update_pacing_rate`（tcp_input.c:1139 起）按 `max(窗口, packets_out)` 算，所以在途数涨上去它也跟着涨。veth 把包交给对端以后这个包的计数是否立刻放掉，这次没在 7.0 里核到（见待核）。

可能的副作用：

- 崩：第二处补丁就是为了避开 `BUG_ON`。`tcp_cwnd_validate` 等其他读窗口的地方只做比较，没有断言（这次查到的 `BUG_ON`/`WARN_ON` 里，涉及窗口的只有 2459 这一处，和 `tcp_snd_cwnd_set` 里的 `WARN_ON_ONCE((int)val <= 0)`，include/net/tcp.h:1467；后者在在途数为 0 时 `tcp_enter_loss` 设成 0 + 1 = 1，不会触发）。
- 虚拟机自己的 ssh 在初始命名空间里，不受影响。
- 编译要注意的：`net_eq()` 定义在 include/net/net_namespace.h:302（两个参数都是 `const struct net *`），`init_net` 在 include/net/net_namespace.h:209 声明，`sock_net(sk)` 在 tcp_output.c 里已经在用（例如 2476 行的 `sock_net(sk)->ipv4.sysctl_tcp_tso_win_divisor`），不用加头文件。`max_segs` 是 `tcp_write_xmit` 里已有的 `u32`（2994 行 `max_segs = tcp_tso_segs(sk, mss_now);`），和 `cwnd_quota`（`u32`）同类型。条件表达式两边都是 `u32`，没有类型问题。补丁已在复制出来的 tcp_output.c 上 `patch -p1 --dry-run` 通过，没有编译。

## 实验设计

拓扑：client（10.0.1.2）经 router 到 server（10.0.2.2），照第三篇的搭法。router 往 server 方向的接口 eth-s 上：先 netem 延迟 20 毫秒，再接一层 tbf 限速 10 Mbit、burst 6000 字节、队列上限 75000 字节；router 往 client 方向的接口 eth-c 只有 netem 延迟 20 毫秒。往返时间约 40 毫秒（加两次 veth 和转发的微小延迟）。

为什么 tbf 挂在 netem 下面、不是反过来：tbf 的队列上限只管它自己的内部队列；如果 netem 在下面，netem 自己的队列默认可以放 1000 个包，窄路会变成一个 1000 包的大队列，不会丢包。netem 在上面只管延迟，tbf 在下面做限速和有限的队列，丢包就发生在 tbf 的队列满的时候。

算例（预计，没有跑过）：

- 路的容量：10 Mbit/s = 1,250,000 字节/秒；往返 40 毫秒；窄路上"在路上能装的" = 1,250,000 × 0.04 = 50,000 字节，约 34 个 1448 字节的段。
- 队列 75000 字节 ≈ 51.8 个 1448 字节的段（tbf 的 limit 按包长计，含头，实际约 50 个）。
- 所以在途数据超过约 50,000 + 75,000 = 125,000 字节（约 86 个段）就开始丢包。
- 没改的：cubic 从 10 个包起步，每个往返翻一倍：10、20、40、80、160。第 4 到 5 个往返（约 0.16 到 0.2 秒）越过 86 个包，丢包，砍到七成，再慢慢长回去（第三篇 §11 里同样的路在 3,000,000 字节上看到的是"router 丢了 20 个包"，来源：第三篇的实验，不是这一次的）。20,000,000 字节在 10 Mbit/s 下理想用时 20,000,000 / 1,250,000 = 16 秒；预计 17 到 20 秒（预计），窄路丢包数个位数到几十（预计）。
- 改过的：窗口不再卡发送。发送量只受对方窗口、发送缓冲区、小队列限制。对方窗口起始约 64 KiB（`tcp_select_initial_window`，tcp_output.c:229-280，起始值取决于接收缓冲区默认大小，没有精确核），之后随接收方自动调大（`tcp_rcv_space_adjust`，tcp_input.c:961）可以涨到 `tcp_rmem` 上限；发送缓冲区起始值是 `tcp_wmem[1]` = 16 KiB（net/ipv4/tcp.c:481、5348），连接建立时 `tcp_init_buffer_space` 调 `tcp_sndbuf_expand`（tcp_input.c:605）按起始窗口 10 个包重算：每段占 `per_mss` 约 4 KiB 多（`roundup_pow_of_two(1448 + MAX_TCP_HEADER + SKB_DATA_ALIGN(sizeof(struct skb_shared_info)))` 加 `sk_buff`），乘 `10 × 2`，约 90 KiB 上下，不超过 `tcp_wmem[2]`。这两个数都小于 125,000 字节附近的丢包线时，改过的内核在 A1 里看不出区别。所以 A1 的结果不好预测，两种可能：差别不明显，或者接收窗口涨起来以后出现比没改的更密集的丢包。这要跑了才知道。
- B1 把 client 的 `tcp_wmem` 固定成 4 MiB、server 的 `tcp_rmem` 起始 4 MiB，去掉发送缓冲区和接收窗口这两个限制，这时发送方一个往返里可以送出的量远大于 125,000 字节，预计改过的内核在最初几个往返里就把 tbf 队列灌满，丢掉一大批，随后靠重发和超时恢复。没改的内核在 B1 里仍然被拥塞窗口卡住，结果和 A1 差不多。
- A4：4 条连接各 8,000,000 字节（共 32,000,000，在 10 Mbit/s 下理想 25.6 秒；不是 4 × 20 MB，免得改过的内核在重发和超时里拖过 110 秒的单步上限）。没改的：4 条连接的窗口加起来超过 86 个包时互相挤，各自丢包后让出带宽，总用时预计 27 到 32 秒（预计）；改过的预计丢包更多，用时更长。

量什么（run.sh 的汇总里）：

- `tc -s qdisc show dev eth-s` 里 tbf 那一行的 dropped：窄路上丢了多少包。
- client 的 `nstat`：`TcpRetransSegs`（重发的段数）、`TcpExtTCPTimeouts`（重发定时器超时次数）、`TcpExtTCPFastRetrans`（从确认看出丢包的快速重发）、`TcpExtTCPSlowStartRetrans`、`TcpExtTCPLossProbes`、`TcpOutSegs`。
- 程序里用 `time.monotonic()` 量的用时和 goodput。
- 每 0.5 秒采一次 `ss -tin`：最大 `cwnd`、最大在途数、在途数超过 `cwnd` 的采样次数。在途数的算法和内核一样：`unacked - sacked - lost + retrans`。直接的证据是：改过的内核里在途数会长期大于 `cwnd`，没改的内核里只会在刚进恢复时短暂出现（`unacked` 包含已被选择确认和判丢的包，所以没改的内核里也可能偶尔超过，这就是为什么用算出来的在途数而不用 `unacked`）。

会干扰结果的因素：

- veth 上大包不拆：client 一侧的包可以是几万字节，到 router 的 tbf 才被拆成段（tbf 对比自己 burst 大的包会先分段再入队；这一点在 K 里没有 sch_tbf.c，没核，见待核）。丢包计数的单位可能是被拆开后的段，也可能是整包。
- 起始窗口、cubic 的 HyStart 会在没丢包前提前收手（第三篇 §11：约 36 个包时因为往返时间变长收手），所以没改的内核里丢包可能很少。
- tbf 的 burst 只有 6000 字节，约 4 个包，第一轮的突发会被直接排进队列。
- 3 个步骤都重新搭网络，连接的 metrics 缓存不会从上一步带过来（新命名空间，在 net/ipv4/tcp_metrics.c 里按命名空间存，没单独核）。
- A1 里 Python 的发送程序每次 `send` 256 KiB，客户端受 `tcp_wmem` 控制，不会因为程序一侧慢而拖慢。

## 不这样做还能怎么做

1. 把它去掉，只看对方窗口（这次做的）。违反 C5·路上容量没人报：对方窗口只反映对方内存，不反映路。1986 年 10 月的吞吐骤降就是这个做法在共用路上撞出来的（第四篇 §3.2、§12 里的说法）。1988 年以前的 TCP 是这样做的（任务单里的说法；第四篇 §12 开头说的是协议这一边的来历）。
2. 窗口换成别的办法算，仍然是"窗口"：不用丢包当信号，改用往返时间的变化或测到的带宽（BBR 一类）。代价：要自己维护带宽和往返时间的估计，窗口之外还要有按速率发送（`tcp_pacing_check` 那一道，tcp_output.c:3008）；7.0 里算法接口 `cong_control` 就是这个口子（tcp_input.c:3863-3866）。第四篇 §12.3 里写了 2016 年 BBR 的来历。谁用：Google 的服务（凭记忆，待核；第四篇里有 BBR 的原话，可以对）。
3. 把"该发多少"交给路上的设备告诉发送方，也就是显式拥塞通知（ECN）加上窗口，或者交给网络做按流排队、按流限速。7.0 的 tcp_output.c 里已有 ECN 相关代码（`tcp_ecn_queue_cwr` 在 tcp_input.c:2589 出现）。代价：要路上每一台设备都支持，C5·路上容量没人报 变成"部分路上有人报"；现实里 ECN 开不开取决于两端和路上设备。谁用：数据中心里常见（凭记忆，待核）。

## 对上哪条硬条件

C5·路上容量没人报：路是共用的、能过多少没人通知，发送方只能自己试，试的结果就是拥塞窗口这个数；它的存在让每个连接发之前先自己限一下自己。C8·一台机器上很多程序 也沾边：很多连接共用同一条路，没有这个窗口，谁都不会让；但窗口本身是每条连接各自守的，不是机器统一管的，所以主要对上 C5。

## 待核

1. `tcp_ack` 到 `tcp_xmit_recovery` 的调用关系只核了调用点行号（tcp_input.c:4407、4443），没读 `tcp_ack` 全文。
2. `tcp_sendmsg_locked`（tcp.c:1130）到 `tcp_push` 的调用点（1415、1428、1483）只核了行号，没读全文；`tcp_push` 里调 `__tcp_push_pending_frames` 在 783 行。
3. 重发路径仍受窗口限制（tcp_output.c:3753-3755）的后果没跑过：收缩状态下 `tcp_cwnd_reduction`（tcp_input.c:2984，PRR）把窗口设成"在途数 + 本次允许发的数"，所以大概率能发，但如果在途数在改过的内核里一直远大于窗口，重发可能被拖到超时之后。如果实验里看到超时次数异常高，可以考虑把 3753-3755 也改成对非初始命名空间不卡。
4. 发送缓冲区自动放大对在途量的限制有多大，需要在虚拟机里看 `ss -tin` 里的 `unacked` 峰值和 `ss -tm` 里的 `tb`（发送缓冲区上限）才知道；这决定 A1 里改没改的差别明不明显。
5. 对方窗口的起始值（`tcp_select_initial_window` 的结果）取决于接收缓冲区默认值：`tcp_rmem[1]` 在 7.0 里初始化为 131072（net/ipv4/tcp.c:5352），从它折算成窗口的比例（`tcp_win_from_space`）这次没读，"约 64 KiB"是凭印象，待核。
6. 虚拟机里 veth 一侧的包交给对端以后，发送方的"小队列"计数（`sk_wmem_alloc`）什么时候放掉，没在 7.0 的 drivers/net/veth.c 里找到 `skb_orphan`，也没核 `skb_scrub_packet` 所在文件；如果不放，`tcp_small_queue_check` 可能成为改过的内核里的另一道限制。
7. K 里没有 net/sched/sch_tbf.c，tbf 对大包的分段、丢包计数的单位、`limit` 的含义都是凭 `tc` 手册的记忆，不算数；在虚拟机里看 `tc -s qdisc` 的实际输出。K 里有 sch_netem.c，但这次没读。
8. 脚本里 `tc qdisc add dev eth-s parent 1:1 handle 10: tbf ...` 把 tbf 挂在 netem 下面，这个写法在虚拟机上没跑过；如果报错，退而用单一 netem（`delay 20ms rate 10mbit limit 50`）也能出窄路，但 netem 的 limit 把延迟队列里的包也算进去（任务单里提到过）。
9. 脚本里 `ss -tin` 输出的字段名（`cwnd:`、`unacked:`、`sacked:`、`lost:`、`retrans:`）是凭 ss 的输出格式写的，没有对着 iproute2 源码核；字段缺了会按 0 算。
10. cubic 的 HyStart 在窄路上会不会在没丢包的情况下提前收手（第三篇 §11 里看到过），决定没改的内核丢多少包；这要跑了才知道。
