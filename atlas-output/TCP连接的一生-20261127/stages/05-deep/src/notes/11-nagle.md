# 11 小包合并和延迟确认：调研记录

## 一句话

7.0 里"小包合并"（Nagle）是 `net/ipv4/tcp_output.c` 里的 `tcp_nagle_check`：要发的包不满一个 MSS，并且之前发出的小包还没被确认，就先不发，留在发送队列里等 ACK 或者等更多数据。改的一处：在非初始网络命名空间里让 `tcp_nagle_check` 永远返回"不用等"，有数据就发。预计结果：client 每 100 微秒写 1 字节、往返 20 毫秒时，没改的内核大约发出几十个包（每个几百字节），改过的内核在关掉 autocorking 以后发出接近 10000 个 1 字节的包，线上字节数大约涨到五十多倍；改过的内核和没改的内核加 `TCP_NODELAY` 应该是同一个结果。接收方的延迟确认（delayed ACK）不在这一处改，但它决定了没改的内核里"等 ACK"要等多久，实验里单独量一轮。

## 结构

| 结构体 | 字段 | 位置 | 白话 |
|---|---|---|---|
| `struct tcp_sock` | `nonagle`（4 位） | `include/linux/tcp.h:291` | 发送侧的合并开关，三个位：OFF（用了 NODELAY）、CORK、PUSH（这一次不受 CORK 约束） |
| `struct tcp_sock` | `snd_sml` | `include/linux/tcp.h:266` | 最近一个"小包"的最后一个字节的序号（Minshall 的做法：只看小包有没有被确认） |
| `struct tcp_sock` | `packets_out` | `include/linux/tcp.h:308`（`tcp_nagle_check` 在 `net/ipv4/tcp_output.c:2218` 读它） | 已经发出去还没被确认的包数 |
| `struct tcp_sock` | `snd_una`、`snd_nxt` | `net/ipv4/tcp_output.c:2187-2188` 读 | 最老没确认的序号、下一个要发的序号 |
| `struct sock` | `sk_wmem_alloc` | `net/ipv4/tcp.c:747` 读 | 已经交给下面（队列、网卡）还没释放的包占的内存；autocorking 用它判断"前面还有包没走完" |
| `struct sock` | `sk_tsq_flags`（`TSQ_THROTTLED`） | `net/ipv4/tcp.c:768-770` | autocorking 压住包以后挂的标记，前一个包释放时由它触发把压住的数据发出去 |
| `struct net` | `ipv4.sysctl_tcp_autocorking` | `net/ipv4/tcp.c:745` 读，`net/ipv4/tcp_ipv4.c:3567` 默认置 1 | 每个网络命名空间一个开关，`net.ipv4.tcp_autocorking` |
| `struct inet_connection_sock` | `icsk_ack.quick` | `net/ipv4/tcp_input.c:340-341` | 还剩几个"立刻确认"的名额（接收方） |
| `struct inet_connection_sock` | `icsk_ack.ato` | `net/ipv4/tcp_output.c:4414` | 延迟确认的等待时长，初始 `TCP_ATO_MIN` |
| `struct inet_connection_sock` | `icsk_ack.rcv_mss` | `net/ipv4/tcp_input.c:6142` | 接收方估计的对方每包大小，"收到超过一个整包就马上确认"用它比 |

宏的定义（`include/net/tcp.h:263-265`）：

```
#define TCP_NAGLE_OFF		1	/* Nagle's algo is disabled */
#define TCP_NAGLE_CORK		2	/* Socket is corked	    */
#define TCP_NAGLE_PUSH		4	/* Cork is overridden for already queued data */
```

`nonagle` 字段定义（`include/linux/tcp.h:291-292`）：

```
	u8	nonagle     : 4,/* Disable Nagle algorithm?             */
		rate_app_limited:1;  /* rate_{delivered,interval_us} limited? */
```

延迟确认的两个时间常数（`include/net/tcp.h:155-157`）：

```
#if HZ >= 100
#define TCP_DELACK_MIN	((unsigned)(HZ/25))	/* minimal time to delay before sending an ACK */
#define TCP_ATO_MIN	((unsigned)(HZ/25))
```

HZ 按任务单是 1000，所以 `TCP_ATO_MIN` 是 40 个 jiffy，即 40 毫秒（算式：1000/25 = 40）。

## 主路径

调用链（write 一个字节，没改的内核）：

```
write(2) → ... → tcp_sendmsg_locked  net/ipv4/tcp.c:1425-1429（out: 标号，调 tcp_push）
  → tcp_push                       net/ipv4/tcp.c:751
      → tcp_should_autocork        net/ipv4/tcp.c:741   （内核自己的另一处合并）
      → __tcp_push_pending_frames  net/ipv4/tcp_output.c:3237
          → tcp_write_xmit         net/ipv4/tcp_output.c:2966
              → tcp_nagle_test     net/ipv4/tcp_output.c:2337（3032 行调用）
                  → tcp_nagle_check    net/ipv4/tcp_output.c:2213
                      → tcp_minshall_check  net/ipv4/tcp_output.c:2185
```

另外有三处会再次进 `tcp_write_xmit` 把压着的数据发出去：收到 ACK 后 `tcp_data_snd_check`（`net/ipv4/tcp_input.c:6125-6128`，调 `tcp_push_pending_frames`）、前一个包释放后的 TSQ 处理 `tcp_tsq_write`（`net/ipv4/tcp_output.c:1258-1274`）、设置 `TCP_NODELAY` 时 `__tcp_sock_set_nodelay`（`net/ipv4/tcp.c:3707-3715`）。它们都带着 `tp->nonagle` 进去，所以仍然受 Nagle 判断。

先看判断本身（`net/ipv4/tcp_output.c:2184-2189` 和 `2206-2219`）：

```
/* Minshall's variant of the Nagle send check. */
static bool tcp_minshall_check(const struct tcp_sock *tp)
{
	return after(tp->snd_sml, tp->snd_una) &&
		!after(tp->snd_sml, tp->snd_nxt);
}
```

```
/* Return false, if packet can be sent now without violation Nagle's rules:
 * 1. It is full sized. (provided by caller in %partial bool)
 * 2. Or it contains FIN. (already checked by caller)
 * 3. Or TCP_CORK is not set, and TCP_NODELAY is set.
 * 4. Or TCP_CORK is not set, and all sent packets are ACKed.
 *    With Minshall's modification: all sent small packets are ACKed.
 */
static bool tcp_nagle_check(bool partial, const struct tcp_sock *tp,
			    int nonagle)
{
	return partial &&
		((nonagle & TCP_NAGLE_CORK) ||
		 (!nonagle && tp->packets_out && tcp_minshall_check(tp)));
}
```

白话：返回 true 就是"要等"。要等必须同时满足：这个包不满一个 MSS（`partial`），并且（打了 CORK，或者没开 NODELAY 且有包在路上且最近的小包还没被确认）。`tcp_minshall_check` 的意思是 `snd_sml`（最近小包的末尾序号）还在 `snd_una`（已确认的位置）后面，也就是最近发的那个小包还没被确认。这就是 Minshall 对原版 Nagle 的改动：原版是"有任何包没确认就等"，这里是"有小包没确认才等"，所以大包流水中夹一个小尾巴不会被拖住。这样做是为了 C3·延迟不可预知（往返多久不知道，只能靠 ACK 回来做节拍）和 C5·路上容量没人报（用"一次只让一个小包在路上"限制小包洪水）。

三个条件分别对应：`partial`（不满 MSS）、`nonagle` 的状态（CORK 一定等；OFF 即 NODELAY 就不等）、`packets_out && tcp_minshall_check`（有没确认的小包）。

再看调用处（`net/ipv4/tcp_output.c:2337-2357` 和 `3031-3035`）：

```
static inline bool tcp_nagle_test(const struct tcp_sock *tp, const struct sk_buff *skb,
				  unsigned int cur_mss, int nonagle)
{
	/* Nagle rule does not apply to frames, which sit in the middle of the
	 * write_queue (they have no chances to get new data).
	 *
	 * This is implemented in the callers, where they modify the 'nonagle'
	 * argument based upon the location of SKB in the send queue.
	 */
	if (nonagle & TCP_NAGLE_PUSH)
		return true;

	/* Don't use the nagle rule for urgent data (or for the final FIN). */
	if (tcp_urg_mode(tp) || (TCP_SKB_CB(skb)->tcp_flags & TCPHDR_FIN))
		return true;

	if (!tcp_nagle_check(skb->len < cur_mss, tp, nonagle))
		return true;

	return false;
}
```

```
		if (tso_segs == 1) {
			if (unlikely(!tcp_nagle_test(tp, skb, mss_now,
						     (tcp_skb_is_last(sk, skb) ?
						      nonagle : TCP_NAGLE_PUSH))))
				break;
		} else {
```

白话：`tcp_nagle_test` 返回 true 表示可以发。三种直接放行：带了 PUSH 位；有紧急数据或者是 FIN；`tcp_nagle_check` 说不用等。`tcp_write_xmit` 只对 `tso_segs == 1`（这个包只含一个 MSS 以内的数据）的包调它，并且只有队列里最后一个包才带真正的 `nonagle`，中间的包一律按 PUSH 放行（因为它们后面已经有别的包了，不会再有数据并进来）。多个 MSS 的大包走 `tcp_tso_should_defer`，不走 Nagle。大包尾巴上不满一个 MSS 的那一段，是在 `tcp_mss_split_point` 里再问一次 `tcp_nagle_check`（`net/ipv4/tcp_output.c:2289-2297`）：

```
	partial = needed % mss_now;
	/* If last segment is not a full MSS, check if Nagle rules allow us
	 * to include this last segment in this skb.
	 * Otherwise, we'll split the skb at last MSS boundary
	 */
	if (tcp_nagle_check(partial != 0, tp, nonagle))
		return needed - partial;

	return needed;
```

`TCP_NODELAY` 接在哪一行：`net/ipv4/tcp.c:4006-4007` 的 `case TCP_NODELAY: __tcp_sock_set_nodelay(sk, val);`，然后 `net/ipv4/tcp.c:3710`：

```
		tcp_sk(sk)->nonagle |= TCP_NAGLE_OFF|TCP_NAGLE_PUSH;
		tcp_push_pending_frames(sk);
```

置 OFF 位以后，`tcp_nagle_check` 里的 `!nonagle` 为假，不再等；同时置 PUSH 并立即把已经压着的数据推出去。

内核自己的另一处合并（autocorking）在 `net/ipv4/tcp.c:741-749` 和 `765-778`：

```
static bool tcp_should_autocork(struct sock *sk, struct sk_buff *skb,
				int size_goal)
{
	return skb->len < size_goal &&
	       READ_ONCE(sock_net(sk)->ipv4.sysctl_tcp_autocorking) &&
	       !tcp_rtx_queue_empty(sk) &&
	       refcount_read(&sk->sk_wmem_alloc) > skb->truesize &&
	       tcp_skb_can_collapse_to(skb);
}
```

```
	if (tcp_should_autocork(sk, skb, size_goal)) {

		/* avoid atomic op if TSQ_THROTTLED bit is already set */
		if (!test_bit(TSQ_THROTTLED, &sk->sk_tsq_flags)) {
			NET_INC_STATS(sock_net(sk), LINUX_MIB_TCPAUTOCORKING);
			set_bit(TSQ_THROTTLED, &sk->sk_tsq_flags);
			smp_mb__after_atomic();
		}
		/* It is possible TX completion already happened
		 * before we set TSQ_THROTTLED.
		 */
		if (refcount_read(&sk->sk_wmem_alloc) > skb->truesize)
			return;
	}
```

白话：autocorking 在 `tcp_push` 里，比 Nagle 更靠前、先问。条件是：这个包还没满（`skb->len < size_goal`）、开关开着、有包已经发出去没确认（`!tcp_rtx_queue_empty`）、并且前面发出去的包还有没被下面释放的（`sk_wmem_alloc` 比当前包自己的 `truesize` 大，也就是前一个包还在队列或网卡那里）。满足就直接 return，连 `tcp_write_xmit` 都不进，等前一个包释放时 TSQ 把数据发出去。和 Nagle 的区别：Nagle 等的是对方的 ACK（至少一个往返），autocorking 等的是本机往下的队列把前一个包放掉（通常远短于一个往返），并且不看 `TCP_NODELAY`。所以设了 `TCP_NODELAY` 也会被 autocorking 合并（见实验设计）。它计数在 `LINUX_MIB_TCPAUTOCORKING`，也就是 `nstat` 里的 `TcpExtTCPAutoCorking`（`net/ipv4/proc.c:269` 里的名字是 `TCPAutoCorking`，加上 `TcpExt` 前缀）。

接收方这一半（延迟确认）：每次收到数据，`__tcp_ack_snd_check`（`net/ipv4/tcp_input.c:6134` 起）决定立刻确认还是等：

```
	    /* More than one full frame received... */
	if (((tp->rcv_nxt - tp->rcv_wup) > inet_csk(sk)->icsk_ack.rcv_mss &&
	     /* ... and right edge of window advances far enough.
	      * (tcp_recvmsg() will send ACK otherwise).
	      * If application uses SO_RCVLOWAT, we want send ack now if
	      * we have not received enough bytes to satisfy the condition.
	      */
	    (tp->rcv_nxt - tp->copied_seq < sk->sk_rcvlowat ||
	     __tcp_select_window(sk) >= tp->rcv_wnd)) ||
	    /* We ACK each frame or... */
	    tcp_in_quickack_mode(sk) ||
	    /* Protocol state mandates a one-time immediate ACK */
	    inet_csk(sk)->icsk_ack.pending & ICSK_ACK_NOW) {
```

三种立刻确认：自上次确认以来收到的字节超过一个 `rcv_mss`（而且窗口右沿能前进够远）；还在"快速确认"名额内（`tcp_in_quickack_mode`，`net/ipv4/tcp_input.c:336-342`）；有一次性的立刻确认标记。都不是就走 `tcp_send_delayed_ack`（`net/ipv4/tcp_input.c:6167-6168`）。快速确认的名额在收到第一个数据包时设成最多 `TCP_MAX_QUICKACKS`，即 16 个（`net/ipv4/tcp_input.c:1030-1035`；`include/net/tcp.h:99`）。名额用完以后，`tcp_send_delayed_ack`（`net/ipv4/tcp_output.c:4411-4445`）把等待时间定为 `ato`（初始就是 `TCP_ATO_MIN`，40 毫秒），再被 `tcp_delack_max` 封顶；`ato > TCP_DELACK_MIN` 的分支（4417 行）在 `ato` 刚好等于 40 毫秒时进不去：

```
	ato = min_t(u32, ato, tcp_delack_max(sk));

	/* Stay within the limit we were given */
	timeout = jiffies + ato;
```

所以这个实验里延迟确认的等待大约是 40 毫秒（预计；`ato` 在 `net/ipv4/tcp_input.c:1039-1041` 会随到包间隔调整，是否动要实测）。

## 改的那一处

文件 `net/ipv4/tcp_output.c`，函数 `tcp_nagle_check`（2213 行起）。在函数体第一行之前加：

```
	/* tcp-lab 11: 在非初始网络命名空间里不做小包合并判断，有数据就发 */
	if (!net_eq(sock_net(&tp->inet_conn.icsk_inet.sk), &init_net))
		return false;
```

原来直接 `return partial && (...)`。改成：非初始命名空间里永远返回 false（不用等），初始命名空间里行为不变。

为什么改这一行够：`tcp_nagle_check` 是"要不要等"的唯一判断。它被两处调用：`tcp_nagle_test`（2353 行，处理单包）和 `tcp_mss_split_point`（2294 行，处理大包末尾的小尾巴）。改这里两处一起生效，比只改 `tcp_nagle_test`（任务单写的位置）多覆盖一条路。`tcp_nagle_test` 没有 `sk` 参数，只有 `tp`，所以判断命名空间时用 `&tp->inet_conn.icsk_inet.sk` 取到连接记录（`tcp_sk` 宏的定义 `include/linux/tcp.h:551` 就是按这个路径做 `container_of`，所以这个反方向的取法成立）。

同一件事在别处还有没有把关：
- `tcp_nagle_test` 里的 `nonagle & TCP_NAGLE_PUSH`、紧急数据、FIN 三条直接放行：本来就是"不等"，留着。
- `tcp_push` 里的 autocorking（`net/ipv4/tcp.c:765`）：这是另一处合并，不改；实验里通过 `net.ipv4.tcp_autocorking` 在 client 的命名空间里关掉来单独看。
- `tcp_push` 在 `MSG_MORE` 时把 `nonagle` 设成 `TCP_NAGLE_CORK`（`net/ipv4/tcp.c:780-781`）：CORK 的判断也在 `tcp_nagle_check` 里，所以改过以后连 CORK 也失效（非初始命名空间）。实验不用 CORK，不影响。
- `tcp_write_xmit` 里的 `tcp_tso_should_defer`（多包大容器时的推迟）：另一处推迟发送，不改。
- 接收方延迟确认：不改。

副作用：只影响非初始命名空间里的连接，虚拟机自己的 ssh 在初始命名空间，不受影响，不会崩内核。非初始命名空间里的所有 TCP 连接都变成"小包有就发"，对实验里的 client 不会有别的影响。`snd_sml` 仍然会被更新（`tcp_minshall_update`，`net/ipv4/tcp_output.c:3073`），只是没人看它了。

编译要注意的：`tcp_nagle_check` 的参数 `tp` 是 `const struct tcp_sock *`，所以 `&tp->inet_conn.icsk_inet.sk` 的类型是 `const struct sock *`，正好是 `sock_net(const struct sock *sk)` 的参数（`include/net/sock.h:706`）；`net_eq(const struct net *, const struct net *)`（`include/net/net_namespace.h:302`；没开网络命名空间时是 332 行那个恒真版本，这台内核有没有开网络命名空间待核，实验用了 `ip netns`，应该是开着的）；`init_net` 在 `include/net/net_namespace.h:209` 声明；这些头文件 `tcp_output.c` 本来就通过 `net/tcp.h` 带进来（同一个文件里已经大量用 `sock_net`），不需要加 `#include`。`net_eq` 返回 int，前面加 `!` 没问题。

## 实验设计

拓扑沿用前几篇：三个网络命名空间 client / router / server，两对 veth；router 两个出口各加 10 毫秒延迟，往返 20 毫秒。client 程序每 100 微秒写 1 字节，写 10000 次，约 1 秒。在 server 一侧的 veth 上用 tcpdump 抓包，之后用小脚本统计 client 到 server 方向带数据的包。

为什么写要隔开：任务单已指出，紧挨着连写会先并进还没发的那个包里，看不出差别。这里每 100 微秒一次，20 毫秒内攒 200 次写，比一个包的容量小得多（MSS 约 1448，veth 默认 MTU 1500，算式：1500 - 20 - 20 - 12 = 1448，12 是时间戳选项）。

六轮，每轮重搭命名空间：

| 轮 | Nagle | autocorking | 接收方 | 初始拥塞窗口 | 看什么 |
|---|---|---|---|---|---|
| dflt | 开 | 开 | 默认 | 1000 | 默认状态 |
| noac | 开 | 关 | 默认 | 1000 | 单看 Nagle + 延迟确认 |
| nodelay | 关（`TCP_NODELAY`） | 开 | 默认 | 1000 | 单看 autocorking |
| nodelay_noac | 关 | 关 | 默认 | 1000 | 两处合并都去掉 |
| quickack | 开 | 关 | 每次 read 后设 `TCP_QUICKACK` | 1000 | 把延迟确认去掉，看 Nagle 的节拍是不是只剩一个往返 |
| iw10 | 关 | 关 | 默认 | 10（内核默认） | 对照：拥塞窗口卡住时，包数会比 10000 少 |

在没改的内核（base）上跑，`nodelay` 和 `nodelay_noac` 就是"用 NODELAY"；在改过的内核（mod）上跑，同样六轮。预期对比：mod 的 `dflt`、`noac` 应该分别和 base 的 `nodelay`、`nodelay_noac` 同结果。

量：client 到 server 方向带数据的包数、总负载字节数（应该都是 10000）、总线上字节数（以太网帧，含头）、平均包长、最大包长、server 到 client 的纯 ACK 包数、client 一侧 `TcpExtTCPAutoCorking` 计数、写到一半时的 `ss -tin`（cwnd、在途包数）、写循环用了多久。

预计的数（都是预计，没跑过）：

- 每个 1 字节的包在线上占：以太网头 14 + IP 头 20 + TCP 头 20 + 时间戳选项 12 + 负载 1 = 67 字节（时间戳选项按 Ubuntu 默认开着估）。每个带数据的包的开销 66 字节。
- mod 或 NODELAY，关 autocorking，拥塞窗口够大（`nodelay_noac`）：每次 write 发一个包，10000 个包，线上字节 10000 × 67 = 670,000。
- base 默认 `noac`：头 16 个包（快速确认名额，每个包立刻被确认）每个包大约隔一个往返 20 毫秒，约 320 毫秒里攒下 320 × 10 = 3200 字节（每毫秒写 10 个：1000/100）；之后每次要等延迟确认 40 毫秒，一轮约 20 + 40 = 60 毫秒，每包约 600 字节（60 × 10）；剩下 1000 - 320 = 680 毫秒约 11 轮。合计约 16 + 11 = 27 个包，平均 10000 / 27 ≈ 370 字节，线上字节约 27 × 66 + 10000 ≈ 11,800。这是粗算，包数很可能在 20 到 40 之间。是不是"收到字节 > rcv_mss 就立刻确认"会把 60 毫秒一轮缩成 20 毫秒，要看实测。
- `quickack` 轮：没有 40 毫秒，每包间隔约一个往返 20 毫秒，约 1000 / 20 = 50 个包，每包约 200 字节，线上字节约 50 × 66 + 10000 ≈ 13,300。
- `nodelay`（autocorking 开）：autocorking 要等前一个包被下面释放。这个包的发送端引用要等对端那边消费才放掉（router 的 netem 在途 10 毫秒），预计大约每 10 毫秒放一个包，约 100 个包，每包约 100 字节。这条是推测，包数可能差很多，要实测，也就是这一轮能不能"看出差别"取决于它。
- `iw10`：拥塞窗口开始是 10，最开始 1 毫秒内发 10 个 1 字节包，之后窗口用完，后面的数据并进同一个包，所以包数明显少于 10000。

会干扰结果的因素：
- 拥塞窗口：这里单独设 `initcwnd 1000` 避开；`iw10` 轮是故意不避开的。
- veth 上大包不拆：这里全是小包，影响不大。
- netem 排队上限：默认 1000 个包；在途最多约 10000 包/秒 × 0.01 秒 = 100 个包，每个方向，没到上限。
- autocorking 在 mod 上会让默认轮（dflt）看起来"没效果"，所以才有关掉它的轮。
- client 写循环用自旋等待，不会被 sleep 的精度拖慢；程序会打印最晚迟到了多少微秒。
- tcpdump 可能丢包（缓冲区 8 MiB，每包只抓 128 字节，一般不会），日志里记它的丢包统计。
- 延迟确认的 40 毫秒是 jiffy 粒度，实际在 40 毫秒上下几毫秒。

## 不这样做还能怎么做

1. 把合并去掉（这次实验）：有数据就发。违反的是 C3·延迟不可预知 和 C5·路上容量没人报 的折中：每个小包要带 40 多字节头（链路层加 IP 加 TCP 加选项），1 字节的数据带 66 字节开销，线上字节涨约 57 倍（670,000 / 11,800），而且网络里的包数、路由器的处理次数涨同样倍数。现实里谁这么做过：`TCP_NODELAY` 就是这个效果，很多低延迟的程序（交互式的、RPC 一类）自己设；凭记忆，待核。
2. 应用层自己攒：由应用决定什么时候一起写（把几次小写合并成一次 `write`，或者用 `writev`/`MSG_MORE`/`TCP_CORK`，写完再放开）。代价是应用要自己知道合并时机；好处是知道数据边界的是应用，比内核猜得准。违反了 C8·一台机器上很多程序 的"别指望每个程序都写得好"：内核没有 Nagle 时，没做合并的程序会把网络淹掉。现实里谁这么做过：这类程序库用 `TCP_CORK` 或自己的缓冲层，凭记忆，待核。
3. 按时间而不是按 ACK 合并：每个小包最多等固定一小段时间（例如几毫秒到几十毫秒）再发。好处是最坏延迟有明确上限，不依赖对方什么时候确认；代价是要多一个定时器，在空闲连接上每包都白等那一段。现实里谁这么做过：凭记忆，有的实现提供"最多等多久"的选项，待核，没有手头资料。

## 对上哪条硬条件

主要是 C3·延迟不可预知：不知道往返多久，所以用"等上一个小包被确认"来自适应地决定攒多久，不用事先定一个时间；其次 C5·路上容量没人报：小包洪水占包数不占字节，路上没人告诉发送方每个包的成本，发送方自己限制"同时在路上的小包只有一个"；延迟确认这一半对着 C4·对方能收多少只有对方知道：接收方也只能自己省包，把确认攒一攒（也可能捎带在回的数据里），代价是发送方要多等一段。

## 待核

1. `nstat` 里这个计数显示成 `TcpExtTCPAutoCorking`：源码里名字是 `net/ipv4/proc.c:269` 的 `TCPAutoCorking`，`TcpExt` 前缀是 `nstat` 对 `/proc/net/netstat` 里 `TcpExt:` 行的叫法，我没在源码里看到这个前缀，要在虚拟机上 `nstat -az | grep -i autocork` 确认。run.sh 取不到时这一项记为 0，不影响别的数。
2. autocorking 在 veth 加 netem 的路径上会不会真的触发（取决于包的引用什么时候被释放）：`drivers/net/veth.c` 里没有找到 `skb_orphan`，`net/core/dev.c` 的 `__dev_forward_skb2` 附近只看到 `skb_orphan_frags_rx`（不是释放发送端引用）；所以我推测包的引用一直到对端消费才放，但没有读到 `ip_forward`/netem 路径全程，要实测。`nodelay` 轮的包数就是答案。
3. `rcv_mss` 在小包时的取值，会不会让"收到超过一个整包就立刻确认"在 base 的 `dflt`/`noac` 轮里触发：我读了 `tcp_measure_rcv_mss` 的开头，没有读全；它决定 base 的包数是 27 左右还是 50 左右。要实测。
4. `icsk_ack.ato` 在 `net/ipv4/tcp_input.c:1039-1041` 的调整会不会把等待时间缩到 40 毫秒以下：算式写的是 40 毫秒，实测为准。
5. 初始拥塞窗口设成 1000 用 `ip route change default ... initcwnd 1000`，iproute2 是否接受这个值、是否被内核截断：要在虚拟机里看 `ip route show` 和 `ss -tin` 的 cwnd。
6. 以太网头在 veth 上抓包是 14 字节、TCP 时间戳选项默认开（所以每包 66 字节开销）：要看实测包长。
