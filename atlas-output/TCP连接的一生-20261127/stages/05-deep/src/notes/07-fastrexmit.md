# 07 fastrexmit（重发的两条路）：调研记录

## 一句话
7.0 里"从对方的确认里看出丢包"只剩两个来源：选择确认（SACK）连接用 RACK（按发送时间判断，`net/ipv4/tcp_recovery.c`），不支持 SACK 的连接用 NewReno 的"三个重复确认"（`tcp_newreno_mark_lost`）。两者都从同一个函数 `tcp_identify_packet_loss`（`net/ipv4/tcp_input.c:3297`）进去，被 `tcp_fastretrans_alert`（3328）调用。补丁在 `tcp_identify_packet_loss` 开头加一道判断：不是初始网络命名空间、并且连接不在超时后的 Loss 状态时直接返回，于是处理确认时不再把任何包标成"丢了"。预计的结果：这样的连接丢包后不会进入 Recovery，`TCPFastRetrans` 和 `TCPSackRecovery` 保持 0，每个丢包都等重发定时器（RTO，估计 220 毫秒）到点才补，用时变成没改时的几倍。

## 结构

| 结构体 | 字段 | 文件:行 | 白话 |
|---|---|---|---|
| `tcp_sock` | `reordering` | include/linux/tcp.h:210 | 当前认为的乱序程度，单位是包；默认从 `net.ipv4.tcp_reordering`（=3）来，也就是"重复确认门槛"的 3 |
| `tcp_sock` | `lost_out` | include/linux/tcp.h:227 | 已经被标成"丢了"的包数。`tcp_time_to_recover` 只看它是不是 0 |
| `tcp_sock` | `sacked_out` | include/linux/tcp.h:228 | 对方用选择确认说"已经收到"的包数（不支持 SACK 时用重复确认数估） |
| `tcp_sock` | `retrans_out` | include/linux/tcp.h:245 | 已经重发、还没确认的包数 |
| `tcp_sock` | `lost` | include/linux/tcp.h:248 | 累计被标成丢了的包数（含重发又丢的） |
| `tcp_sock` | `high_seq` | include/linux/tcp.h:443 | 进入拥塞状态那一刻的 `snd_nxt`，确认越过它就退出这个状态 |
| `tcp_sock` | `tlp_high_seq` | include/linux/tcp.h:243 | 超时前试探（TLP）发出时的 `snd_nxt` |
| `tcp_sock` | `rack`（`struct tcp_rack`） | include/linux/tcp.h:379-389 | 最近一个被确认的包的发送时间、往返时间、结束序号，以及 `advanced`（自上次标丢包以来有没有更新） |
| `tcp_sock` | `tsorted_sent_queue` | include/linux/tcp.h:276 | 按发送时间排序、还没被选择确认的包，RACK 从这条链上找"该判丢的" |
| `inet_connection_sock` | `icsk_ca_state` | include/net/inet_connection_sock.h:103 | 状态机：Open / Disorder / CWR / Recovery / Loss |
| `inet_connection_sock` | `icsk_pending` | include/net/inet_connection_sock.h:108 | 当前挂着的是哪个定时器事件：重发、乱序等待（`ICSK_TIME_REO_TIMEOUT`，定义在 include/net/inet_connection_sock.h:149-150）、超时前试探（`ICSK_TIME_LOSS_PROBE`）等 |
| `tcp_skb_cb` | `sacked`（标志位 `TCPCB_LOST` 等） | include/net/tcp.h:1042-1046 | 每个包身上的标记：被选择确认、重发过、丢了 |
| `netns_ipv4` | `sysctl_tcp_early_retrans`、`sysctl_tcp_recovery`、`sysctl_tcp_reordering` | include/net/netns/ipv4.h:63、207、86 | 三个按网络命名空间生效的开关 |

结构体定义原文：

`include/linux/tcp.h:378-389`

```c
	/* Information of the most recently (s)acked skb */
	struct tcp_rack {
		u64 mstamp; /* (Re)sent time of the skb */
		u32 rtt_us;  /* Associated RTT */
		u32 end_seq; /* Ending TCP sequence of the skb */
		u32 last_delivered; /* tp->delivered at last reo_wnd adj */
		u8 reo_wnd_steps;   /* Allowed reordering window */
#define TCP_RACK_RECOVERY_THRESH 16
		u8 reo_wnd_persist:5, /* No. of recovery since last adj */
		   dsack_seen:1, /* Whether DSACK seen after last adj */
		   advanced:1;	 /* mstamp advanced since last lost marking */
	} rack;
```

`include/net/tcp.h:1042-1046`

```c
	TCPCB_SACKED_ACKED	= (1 << 0),	/* SKB ACK'd by a SACK block	*/
	TCPCB_SACKED_RETRANS	= (1 << 1),	/* SKB retransmitted		*/
	TCPCB_LOST		= (1 << 2),	/* SKB is lost			*/
	TCPCB_TAGBITS		= (TCPCB_SACKED_ACKED | TCPCB_SACKED_RETRANS |
				   TCPCB_LOST),	/* All tag bits			*/
```

## 主路径

调用链（包进来，到"把包标成丢了"）：

`tcp_v4_rcv`（net/ipv4/tcp_ipv4.c:2147）→ `tcp_v4_do_rcv`（1859）→ `tcp_rcv_established`（net/ipv4/tcp_input.c:6519，调用 `tcp_ack` 的地方有 6608、6661、6697）→ `tcp_ack`（4246）→ `tcp_fastretrans_alert`（3328，调用处 4390）→ `tcp_identify_packet_loss`（3297）→ SACK 连接：`tcp_rack_mark_lost`（net/ipv4/tcp_recovery.c:95）→ `tcp_rack_detect_loss`（58）→ `tcp_mark_skb_lost`（net/ipv4/tcp_input.c:1329）；非 SACK 连接：`tcp_newreno_mark_lost`（net/ipv4/tcp_recovery.c:142）→ `tcp_mark_skb_lost`。

标完以后：`tcp_fastretrans_alert` 里 `tcp_time_to_recover`（2716）看到 `lost_out != 0` 就 `tcp_enter_recovery`（3177），并把 `*rexmit = REXMIT_LOST`；回到 `tcp_ack`，`tcp_xmit_recovery`（4165）调 `tcp_xmit_retransmit_queue`（net/ipv4/tcp_output.c:3727）把标了丢的包发出去。

另一个入口是定时器：`tcp_write_timer_handler`（net/ipv4/tcp_timer.c:694）按 `icsk_pending` 分派，`ICSK_TIME_REO_TIMEOUT` 走 `tcp_rack_reo_timeout`（net/ipv4/tcp_recovery.c:117），`ICSK_TIME_LOSS_PROBE` 走 `tcp_send_loss_probe`（net/ipv4/tcp_output.c:3172），`ICSK_TIME_RETRANS` 走 `tcp_retransmit_timer`（net/ipv4/tcp_timer.c:534）。

先说结论：7.0 里把包标成丢了（调用 `tcp_mark_skb_lost`）的地方一共五处，全部在 `<K>` 里用搜索核对过：

| 来源 | 位置 | 什么时候 |
|---|---|---|
| RACK 按发送时间判断（SACK 连接，包含"三个包乱序到了"的老门槛） | net/ipv4/tcp_recovery.c:86（`tcp_rack_detect_loss`） | 收到确认时（经 `tcp_identify_packet_loss`），或乱序等待定时器到点时（`tcp_rack_reo_timeout`） |
| NewReno（非 SACK 连接） | net/ipv4/tcp_recovery.c:160（`tcp_newreno_mark_lost`） | 重复确认数 `sacked_out` 达到 `reordering`，或 Recovery 里确认推进了 |
| 重发定时器超时 | net/ipv4/tcp_input.c:2546（`tcp_timeout_mark_lost`，由 `tcp_enter_loss` 调用） | RTO 到点 |
| 路径 MTU 变小，简单重发 | net/ipv4/tcp_input.c:3157（`tcp_simple_retransmit`） | 不是丢包，是包太大 |
| Fast Open 的 SYN 里的数据没被确认 | net/ipv4/tcp_input.c:6828 | 握手时 |

7.0 里没有单独的"数重复确认"的 SACK 路径：旧说法里的"三个重复确认"在 SACK 连接上是 RACK 里的一个特例（下面 `tcp_rack_reo_wnd`：没见过乱序、且 `sacked_out >= reordering` 时乱序窗口取 0，于是后发的包一被确认，早发出去、已经等过一个往返时间的包就判丢）。超时前的试探（TLP）不把任何包标成丢了：`tcp_send_loss_probe` 只是再发一个包（新数据或最后一个包的重发），在 `tcp_process_tlp_ack`（4112）里看结果。

先看进来的地方，确认在什么条件下进 `tcp_fastretrans_alert`：

`net/ipv4/tcp_input.c:4382-4391`

```c
	if (tcp_ack_is_dubious(sk, flag)) {
		if (!(flag & (FLAG_SND_UNA_ADVANCED |
			      FLAG_NOT_DUP | FLAG_DSACKING_ACK))) {
			num_dupack = 1;
			/* Consider if pure acks were aggregated in tcp_add_backlog() */
			if (!(flag & FLAG_DATA))
				num_dupack = max_t(u16, 1, skb_shinfo(skb)->gso_segs);
		}
		tcp_fastretrans_alert(sk, prior_snd_una, num_dupack, &flag,
				      &rexmit);
```

`tcp_ack_is_dubious`（3831）为真的三种情况：这个确认没有确认新数据（`!(flag & FLAG_NOT_DUP)`）、带有 `FLAG_CA_ALERT`、连接不在 Open 状态。第一种就是"重复确认或带选择确认的确认"。`num_dupack` 是这个确认算几个重复确认。

再看判丢包的总入口，也是补丁改的地方：

`net/ipv4/tcp_input.c:3297-3314`

```c
static void tcp_identify_packet_loss(struct sock *sk, int *ack_flag)
{
	struct tcp_sock *tp = tcp_sk(sk);

	if (tcp_rtx_queue_empty(sk))
		return;

	if (unlikely(tcp_is_reno(tp))) {
		tcp_newreno_mark_lost(sk, *ack_flag & FLAG_SND_UNA_ADVANCED);
	} else {
		u32 prior_retrans = tp->retrans_out;

		if (tcp_rack_mark_lost(sk))
			*ack_flag &= ~FLAG_SET_XMIT_TIMER;
		if (prior_retrans > tp->retrans_out)
			*ack_flag |= FLAG_LOST_RETRANS;
	}
}
```

这一段：发送队列空了就什么也不做；非 SACK 连接交给 NewReno；SACK 连接交给 RACK。RACK 如果要等乱序窗口（返回真），就把 `FLAG_SET_XMIT_TIMER` 去掉，让后面不要重设重发定时器，因为 RACK 自己挂了一个乱序等待定时器。后面判断 `retrans_out` 变小，是发现重发的包又丢了，记 `FLAG_LOST_RETRANS`。

状态机里，这个函数在三处被调用（3389、3403、3419），对应 Recovery 状态、Loss 状态、其余状态（Open / Disorder / CWR）：

`net/ipv4/tcp_input.c:3399-3408`

```c
	case TCP_CA_Loss:
		tcp_process_loss(sk, flag, num_dupack, rexmit);
		if (icsk->icsk_ca_state != TCP_CA_Loss)
			tcp_update_rto_time(tp);
		tcp_identify_packet_loss(sk, ack_flag);
		if (!(icsk->icsk_ca_state == TCP_CA_Open ||
		      (*ack_flag & FLAG_LOST_RETRANS)))
			return;
		/* Change state if cwnd is undone or retransmits are lost */
		fallthrough;
```

Loss 状态是重发定时器超时之后进入的状态（`tcp_enter_loss`，2553）。在这里先走 `tcp_process_loss`（3214，决定重发什么、是不是虚惊），再调 `tcp_identify_packet_loss` 看有没有"重发的包又丢了"。这是补丁要保留的：它属于超时后的恢复。

`net/ipv4/tcp_input.c:3409-3438`

```c
	default:
		if (tcp_is_reno(tp)) {
			if (flag & FLAG_SND_UNA_ADVANCED)
				tcp_reset_reno_sack(tp);
			tcp_add_reno_sack(sk, num_dupack, ece_ack);
		}

		if (icsk->icsk_ca_state <= TCP_CA_Disorder)
			tcp_try_undo_dsack(sk);

		tcp_identify_packet_loss(sk, ack_flag);
		if (!tcp_time_to_recover(tp)) {
			tcp_try_to_open(sk, flag);
			return;
		}

		/* MTU probe failure: don't reduce cwnd */
		if (icsk->icsk_ca_state < TCP_CA_CWR &&
		    icsk->icsk_mtup.probe_size &&
		    tp->snd_una == tp->mtu_probe.probe_seq_start) {
			tcp_mtup_probe_failed(sk);
			/* Restores the reduction we did in tcp_mtup_probe() */
			tcp_snd_cwnd_set(tp, tcp_snd_cwnd(tp) + 1);
			tcp_simple_retransmit(sk);
			return;
		}

		/* Otherwise enter Recovery state */
		tcp_enter_recovery(sk, ece_ack);
	}
```

其余状态下：先调 `tcp_identify_packet_loss`，然后 `tcp_time_to_recover`：

`net/ipv4/tcp_input.c:2716-2720`

```c
static bool tcp_time_to_recover(const struct tcp_sock *tp)
{
	/* Has loss detection marked at least one packet lost? */
	return tp->lost_out != 0;
}
```

这就是全部判断：只看 `lost_out` 是不是非 0。所以"进不进 Recovery"完全由有没有包被标成丢了决定。

RACK 的本体。先看乱序窗口 `tcp_rack_reo_wnd`（决定一个包"等多久才判丢"）：

`net/ipv4/tcp_recovery.c:5-30`

```c
static u32 tcp_rack_reo_wnd(const struct sock *sk)
{
	const struct tcp_sock *tp = tcp_sk(sk);

	if (!tp->reord_seen) {
		/* If reordering has not been observed, be aggressive during
		 * the recovery or starting the recovery by DUPACK threshold.
		 */
		if (inet_csk(sk)->icsk_ca_state >= TCP_CA_Recovery)
			return 0;

		if (tp->sacked_out >= tp->reordering &&
		    !(READ_ONCE(sock_net(sk)->ipv4.sysctl_tcp_recovery) &
		      TCP_RACK_NO_DUPTHRESH))
			return 0;
	}

	/* To be more reordering resilient, allow min_rtt/4 settling delay.
	 * Use min_rtt instead of the smoothed RTT because reordering is
	 * often a path property and less related to queuing or delayed ACKs.
	 * Upon receiving DSACKs, linearly increase the window up to the
	 * smoothed RTT.
	 */
	return min((tcp_min_rtt(tp) >> 2) * tp->rack.reo_wnd_steps,
		   tp->srtt_us >> 3);
}
```

三种取值：已经在 Recovery 或 Loss（`icsk_ca_state >= TCP_CA_Recovery`）且没见过乱序，取 0；没见过乱序、且 `sacked_out >= reordering`（默认 3，来自 net/ipv4/tcp_ipv4.c:3526 的 `TCP_FASTRETRANS_THRESH`，定义 include/net/tcp.h:96）、且没设 `TCP_RACK_NO_DUPTHRESH`（include/net/tcp.h:293）也取 0；其余取"最小往返时间的四分之一乘步数"，但不超过平滑往返时间。这就是老的"三个重复确认"现在的样子。

再看按时间判断的循环：

`net/ipv4/tcp_recovery.c:58-93`

```c
static void tcp_rack_detect_loss(struct sock *sk, u32 *reo_timeout)
{
	struct tcp_sock *tp = tcp_sk(sk);
	struct sk_buff *skb, *n;
	u32 reo_wnd;

	*reo_timeout = 0;
	reo_wnd = tcp_rack_reo_wnd(sk);
	list_for_each_entry_safe(skb, n, &tp->tsorted_sent_queue,
				 tcp_tsorted_anchor) {
		struct tcp_skb_cb *scb = TCP_SKB_CB(skb);
		s32 remaining;

		/* Skip ones marked lost but not yet retransmitted */
		if ((scb->sacked & TCPCB_LOST) &&
		    !(scb->sacked & TCPCB_SACKED_RETRANS))
			continue;

		if (!tcp_skb_sent_after(tp->rack.mstamp,
					tcp_skb_timestamp_us(skb),
					tp->rack.end_seq, scb->end_seq))
			break;

		/* A packet is lost if it has not been s/acked beyond
		 * the recent RTT plus the reordering window.
		 */
		remaining = tcp_rack_skb_timeout(tp, skb, reo_wnd);
		if (remaining <= 0) {
			tcp_mark_skb_lost(sk, skb);
			list_del_init(&skb->tcp_tsorted_anchor);
		} else {
			/* Record maximum wait time */
			*reo_timeout = max_t(u32, *reo_timeout, remaining);
		}
	}
}
```

它沿 `tsorted_sent_queue` 从最早发的包往后看：已经标了丢、还没重发的跳过；发送时间不早于"最近被确认的包"的就停（后发的包没被确认，说明不了什么）；其余的算剩余时间 `remaining = rack.rtt_us + reo_wnd - (现在 - 这个包的发送时间)`（`tcp_rack_skb_timeout`，tcp_recovery.c:32-36），小于等于 0 就标丢，大于 0 就记下最长要等多久，由调用者挂一个定时器。

`net/ipv4/tcp_recovery.c:95-112`

```c
bool tcp_rack_mark_lost(struct sock *sk)
{
	struct tcp_sock *tp = tcp_sk(sk);
	u32 timeout;

	if (!tp->rack.advanced)
		return false;

	/* Reset the advanced flag to avoid unnecessary queue scanning */
	tp->rack.advanced = 0;
	tcp_rack_detect_loss(sk, &timeout);
	if (timeout) {
		timeout = usecs_to_jiffies(timeout + TCP_TIMEOUT_MIN_US);
		inet_csk_reset_xmit_timer(sk, ICSK_TIME_REO_TIMEOUT,
					  timeout, inet_csk(sk)->icsk_rto);
	}
	return !!timeout;
}
```

`tcp_rack_mark_lost` 只在 `rack.advanced` 为真（有新的包被确认）时才扫队列；有"还要等"的包时，挂乱序等待定时器（`ICSK_TIME_REO_TIMEOUT`），时间是 `timeout + TCP_TIMEOUT_MIN_US`（2 毫秒，include/net/tcp.h:167）。

非 SACK 连接用的 NewReno：

`net/ipv4/tcp_recovery.c:142-162`

```c
void tcp_newreno_mark_lost(struct sock *sk, bool snd_una_advanced)
{
	const u8 state = inet_csk(sk)->icsk_ca_state;
	struct tcp_sock *tp = tcp_sk(sk);

	if ((state < TCP_CA_Recovery && tp->sacked_out >= tp->reordering) ||
	    (state == TCP_CA_Recovery && snd_una_advanced)) {
		struct sk_buff *skb = tcp_rtx_queue_head(sk);
		u32 mss;

		if (TCP_SKB_CB(skb)->sacked & TCPCB_LOST)
			return;

		mss = tcp_skb_mss(skb);
		if (tcp_skb_pcount(skb) > 1 && skb->len > mss)
			tcp_fragment(sk, TCP_FRAG_IN_RTX_QUEUE, skb,
				     mss, mss, GFP_ATOMIC);

		tcp_mark_skb_lost(sk, skb);
	}
}
```

状态在 Recovery 之前、且重复确认数 `sacked_out >= reordering`（默认 3），或者在 Recovery 里确认推进了，就把重发队列的第一个包标丢（大于一个 MSS 的先切开）。

最后，包标了丢以后是在哪里重发的、怎么计数的：

`net/ipv4/tcp_output.c:3764-3774`

```c
		} else if (!(sacked & TCPCB_LOST)) {
			if (!hole && !(sacked & (TCPCB_SACKED_RETRANS|TCPCB_SACKED_ACKED)))
				hole = skb;
			continue;

		} else {
			if (icsk->icsk_ca_state != TCP_CA_Loss)
				mib_idx = LINUX_MIB_TCPFASTRETRANS;
			else
				mib_idx = LINUX_MIB_TCPSLOWSTARTRETRANS;
		}
```

不在 Loss 状态时记 `TCPFastRetrans`（`LINUX_MIB_TCPFASTRETRANS`，include/uapi/linux/snmp.h:215，在 /proc/net/netstat 里叫 TCPFastRetrans，net/ipv4/proc.c:214），在 Loss 状态时记 `TCPSlowStartRetrans`（proc.c:215）。所以"是不是走了第二条路"可以直接读这两个计数：改过的内核里，第二条路对应的 `TCPFastRetrans` 应该是 0。

超时前的试探要不要开，看这里：

`net/ipv4/tcp_output.c:3114-3122`

```c
	early_retrans = READ_ONCE(sock_net(sk)->ipv4.sysctl_tcp_early_retrans);
	/* Schedule a loss probe in 2*RTT for SACK capable connections
	 * not in loss recovery, that are either limited by cwnd or application.
	 */
	if ((early_retrans != 3 && early_retrans != 4) ||
	    !tp->packets_out || !tcp_is_sack(tp) ||
	    (icsk->icsk_ca_state != TCP_CA_Open &&
	     icsk->icsk_ca_state != TCP_CA_CWR))
		return false;
```

`tcp_early_retrans` 取 3 或 4 才开（默认 3，net/ipv4/tcp_ipv4.c:3542；文档 Documentation/networking/ip-sysctl.rst:432），并且只在 SACK 连接、状态为 Open 或 CWR 时挂。到点的函数是 `tcp_send_loss_probe`（tcp_output.c:3172）。试探间隔：有往返时间样本时是 `srtt_us >> 2`（即两倍平滑往返时间，因为 `srtt_us` 存的是 8 倍值），只有一个包在途时再加 `tcp_rto_min_us`，否则加 `TCP_TIMEOUT_MIN_US`（net/ipv4/tcp_output.c:3128-3137）。

## 改的那一处

文件 `net/ipv4/tcp_input.c`，函数 `tcp_identify_packet_loss`，在 `if (tcp_rtx_queue_empty(sk)) return;` 之后（原 3301-3302 行）加 5 行（补丁里 3304-3308 行）：

```
	/* tcp-lab 07: outside init_net, ACKs no longer mark packets lost except in CA_Loss */
	if (!net_eq(sock_net(sk), &init_net) &&
	    inet_csk(sk)->icsk_ca_state != TCP_CA_Loss)
		return;
```

为什么改这一处就够：

- 收到确认时的丢包判断（RACK、NewReno）都从这个函数进去（net/ipv4/tcp_input.c:3305 和 3309），在这里返回，两个都不会被调用。
- RACK 的乱序等待定时器只由 `tcp_rack_mark_lost`（tcp_recovery.c:108）挂，所以它也不会被挂上，`tcp_rack_reo_timeout` 不会被触发。
- 没有包被标丢，`lost_out` 保持 0，`tcp_time_to_recover` 为假，状态机在 Open / Disorder 里走 `tcp_try_to_open`，不进 Recovery，`*rexmit` 保持初值，`tcp_xmit_recovery` 直接返回，不重发。
- 重发定时器（RTO）仍然在：`tcp_ack` 里 `FLAG_SET_XMIT_TIMER` 没被去掉（只有 RACK 挂了乱序定时器时才去掉），照常设 TLP 或 RTO。RTO 到点走 `tcp_retransmit_timer` → `tcp_enter_loss` → `tcp_timeout_mark_lost`（2523）标丢 → 进 Loss 状态。

保留 Loss 状态的例外，原因：直接让整个 `tcp_fastretrans_alert` 不执行会把超时后的恢复一起弄坏（Loss 状态的 `tcp_process_loss` 是在这个函数里的，net/ipv4/tcp_input.c:3400）。只在这一个判断里放行 Loss，超时后的恢复完全走原来的路。代价：Loss 状态里 RACK 仍然会工作（比如重发的包又丢了、或者 `tcp_timeout_mark_lost` 里"刚发的先不标"的那些，会被 RACK 在后面的确认里标丢），所以"只靠定时器"不是百分之百：同一次超时恢复里，后续的洞可以靠确认直接补，不用每个洞各等一次超时。这一点要在正文里讲明白。

同一件事在别处还有没有把关的代码：
- `tcp_rack_reo_timeout`（定时器入口）：不用改，原因见上，没人挂它。
- `tcp_newreno_mark_lost` / `tcp_rack_mark_lost`：留着不改，调用处被拦住了。
- `tcp_simple_retransmit`（3157）和 Fast Open（6828）两处标丢：和"从确认里看丢包"无关，留着。
- 超时前的试探：不改源码，用 `net.ipv4.tcp_early_retrans=0` 关（实验里按网络命名空间设）。
- 进入 Recovery 的入口一共三处：3396、3437、tcp_recovery.c:127，前两处都要 `lost_out != 0`，第三处要乱序定时器；补丁后在 Open 状态下都走不到。

副作用：
- 不会让内核崩：只是提前返回，没有新的指针或锁操作。`tcp_verify_left_out` 的检查（`left_out <= packets_out`）不受影响，因为 `lost_out` 只会变少。
- 虚拟机自己的 ssh 在初始网络命名空间，`net_eq(sock_net(sk), &init_net)` 为真，`!` 之后整个条件为假，行为和原来完全一样。
- 补丁之后"选择确认已经收到的包"仍会减少在途包数（`tcp_packets_in_flight`，include/net/tcp.h:1453-1456，等于 `packets_out - tcp_left_out(tp) + retrans_out`；`tcp_left_out`，include/net/tcp.h:1434-1437，等于 `sacked_out + lost_out`），所以发送方在洞没补上时还会继续发新数据，直到对方窗口或发送缓冲区满。

编译要注意的：`net_eq` 在 include/net/net_namespace.h:302 和 332 各有一个定义（一个开 `CONFIG_NET_NS`，一个不开），两参数都是 `const struct net *`；`sock_net(sk)` 返回 `struct net *`，`net/ipv4/tcp_input.c` 里已经在用（例如 2556 行 `tcp_enter_loss` 里的 `struct net *net = sock_net(sk);`）；`init_net` 在 include/net/net_namespace.h:209 声明为 `extern struct net init_net;`；net/ipv4/devinet.c:2780、ip_fragment.c:597 有同样写法；`TCP_CA_Loss`、`inet_csk` 在该函数所在文件里本来就在用。不需要新增头文件。

## 实验设计

拓扑：client（10.0.1.2）— router（10.0.1.1 / 10.0.2.1）— server（10.0.2.2），搭法同前几篇。两段链路各加 10 毫秒延迟，往返约 20 毫秒。router 往 server 一侧的出口 `eth-s` 在连接建好之后再加 1% 随机丢包（netem，`seed 7`），只影响 client 往 server 的数据方向，确认方向不丢。

步骤（`run.sh <标签>`）：每种情况新建一套命名空间，client 向 server 传 20 MiB（20971520 字节），server 读到对方关闭后回一个字节，client 收到才算传完；单次最长 100 秒。两种情况：`er3`（`tcp_early_retrans=3`，默认，超时前试探开着）、`er0`（设成 0，关掉）。没改的内核（`base`）和改过的内核（`mod`）各跑一遍，所以一共四组：base-er3（没改的）、mod-er3（改过的）、mod-er0（改过并关掉试探）、base-er0（对照）。

量的东西：用时（单调时钟，从放行到收到 K）、client 一侧的 `TCPFastRetrans`、`TCPSlowStartRetrans`、`TCPTimeouts`、`TCPLossProbes`、`TCPSackRecovery`、`TCPLostRetransmit`、`RetransSegs`、`OutSegs`，router 的 netem 实际丢了多少个包（`tc -s qdisc` 里的 dropped），以及每 2 秒一次的 `ss -tin`（看 `rto`、`cwnd`、`retrans`、`unacked`）。

为了让"丢一个包"就是丢一个 MSS：client 的 veth 设 `gso_max_segs 1`。原因：netem 的丢包是整个 skb 一起丢（net/sched/sch_netem.c:468 的 `loss_event(q)` 判断在 `netem_enqueue` 里，对 GSO 大包只在"损坏"分支才拆，sch_netem.c:500-501），veth 上 TCP 默认会攒大包，一次丢掉几十个包的数据；`sk_gso_max_segs` 取自设备的 `gso_max_segs`（net/core/sock.c:2651-2654），`tcp_tso_segs` 取它为上限（net/ipv4/tcp_output.c:2265），设成 1 以后每个 skb 只带一个 MSS。

预计的数（都是预计，不是测过的）：
- 包数：20971520 / 1448（MSS = 1500 − 20 − 20 − 12 个时间戳选项字节）≈ 14483 个包。1% 丢包，netem 会丢约 145 个，再加上重发的包也会被丢，所以 130 到 170 个。
- 没改的内核，用时：按 Reno 的粗公式 速率 ≈ 1.22 × MSS / (RTT × √p) = 1.22 × 1448 / (0.020 × 0.1) ≈ 883 KB/s，20971520 / 883000 ≈ 24 秒。Linux 默认用 CUBIC，数会有出入，估计在 15 到 30 秒之间。`TCPSackRecovery` 约 60 到 140（同一窗口里的几个丢包共用一次恢复），`TCPFastRetrans` 约等于丢包数，`TCPTimeouts` 很少（0 到 10 个，主要是窗口尾部丢包、重发又丢）。
- 改过的内核：`TCPSackRecovery = 0`、`TCPFastRetrans = 0`（第二条路没有了）。每次丢包后要等 RTO：`icsk_rto` = 平滑往返时间 + `rttvar_us`（`__tcp_set_rto`，include/net/tcp.h:863-866），`rttvar_us` 下限取 `tcp_rto_min_us`（net/ipv4/tcp_input.c:1130、1122），`TCP_RTO_MIN = HZ/5`（include/net/tcp.h:164）也就是 200 毫秒，所以 RTO ≈ 20 + 200 = 220 毫秒。超时次数预计在 60 到 145 之间（超时之后进入 Loss 状态，同一轮里后面的洞可以靠确认补，所以不到每个丢包一次）。只看等待时间：60 × 0.22 = 13 秒到 145 × 0.22 = 32 秒，再加上每次超时后窗口缩到很小、重新慢启动的时间，估计总用时 30 到 70 秒，是没改的几倍。有可能超过 100 秒上限，这时 `done=0`，`server_recv_bytes` 就是 100 秒里收到的量，也是结果。
- `er3` 与 `er0` 的差别：试探间隔 ≈ 2 × 20 + 2 = 42 毫秒（`srtt_us >> 2`，多个包在途时加 `TCP_TIMEOUT_MIN_US` 2 毫秒），试探发一个包之后 `tcp_rearm_rto` 把 RTO 从试探时刻重新算（`tcp_send_loss_probe` 末尾 net/ipv4/tcp_output.c:3230 调 `tcp_rearm_rto`；试探发出后 `icsk_pending` 被清零，`tcp_rearm_rto` 里"扣掉已经过去的时间"那一步只在挂着乱序等待或试探定时器时才做，net/ipv4/tcp_input.c:3540-3547）。预计改过的内核里 `er3` 的 `TCPLossProbes` 不为 0，超时前多等约 42 毫秒，用时略长于 `er0`；没改的内核里两者差别很小。这一条是推断，要看数。

会干扰结果的因素：
- 只有 1% 的随机丢包，种子固定，但两种内核发包的先后不同，丢的具体是哪些包会不同。每组只跑一次，波动大时需要重跑。
- veth 上大包不拆：已经用 `gso_max_segs 1` 压住，日志里会记 `ip -d link` 里的这个值。如果这条命令在虚拟机上不起作用，脚本只是继续跑，结果要打折扣（待核）。
- netem 排队上限：`limit 10000`，在 1% 丢包下窗口不会大到这个数。
- 接收方窗口：洞没补上时，发送方继续发新数据，直到接收窗口（初始默认值）限制，这段时间发出去的包也会按 1% 丢。
- 握手包：丢包是连接建好以后才加的（client 写标记文件，run.sh 加丢包再放行），避免第一个 SYN 被丢造成 1 秒的重试。
- 开了 TLP 时，试探包本身也是一个"重发"，也会被丢。

## 不这样做还能怎么做
1. 把它去掉，只留定时器（这次实验做的）：违反 C1·发包带上指纹 和 C3·延迟不可预知 带来的矛盾：定时器要对任何延迟都不误判，就得等得保守（下限 200 毫秒），丢一个包就白等一个超时；超时之后窗口还缩得很小。第二篇自己写的程序就是这样（第三篇 §10.3 引用的 15.36 秒对 8.39 秒）。现实里谁这么做过：最早的 Linux 0.98 只有定时器（第四篇 §11.1，来自存档）。
2. 只留"三个重复确认"的计数，不做按时间判断：对应 7.0 里的 NewReno 路径（net/ipv4/tcp_recovery.c:142）。代价：丢的是窗口尾部的包、或者一个窗口里丢了好几个包时，后面没有足够的重复确认到来，仍然只能等定时器；重发的包又丢时也只能等超时。第四篇 §11.3 记的 1996 年（1.3.87）就是这一步（来自第四篇的存档）；7.0 里这条路只给不支持 SACK 的连接用。
3. 保留按时间判断，但去掉"三个重复确认"这个特例：7.0 已经提供了开关 `net.ipv4.tcp_recovery` 的 `TCP_RACK_NO_DUPTHRESH` 位（include/net/tcp.h:293，tcp_recovery.c:16-19 判断）。代价：没见过乱序时，要多等最小往返时间的四分之一（`tcp_rack_reo_wnd` 的第三种取值）才判丢，换来对乱序更稳。现实里谁这么做过：凭记忆，待核（比如 QUIC 的丢包检测同时用"包数门槛"和"时间门槛"，我记得是 RFC 9002，手头没有资料）。
4. 另一个方向：把定时器本身调得更短（路由上可设 `rto_min`，`tcp_rto_min` 在 include/net/tcp.h:879 读取）：不改判丢包的来源，只是让"白等"变短；代价是对延迟确认、慢链路的误判变多（第四篇 §11.3 的 1994 年 BSD 延迟确认那一条）。谁在用：凭记忆，待核。

## 对上哪条硬条件
C1·发包带上指纹：丢了没人通知，发送方只能自己判断，判断的来源就是确认里的信息（选择确认、重复确认）和时间。C2·到的次序不保证：确认里"中间缺一段"既可能是丢了也可能是还没到，RACK 的乱序窗口和 `reordering`（3）就是在这两种可能之间划线。C3·延迟不可预知：定时器那条路要对任何延迟都不误判，只能等得久，所以才需要另一条不靠等的路。C5·路上容量没人报：进入 Recovery 时拥塞窗口是减半，而超时后窗口缩到几个包（`tcp_enter_loss` 里 `tcp_snd_cwnd_set(tp, tcp_packets_in_flight(tp) + 1)`，net/ipv4/tcp_input.c:2573），两条路对窗口的伤害不同。

## 待核
1. 实验在虚拟机上没有跑过：所有"预计"的数都是算出来的，包括 RTO 220 毫秒、超时次数 60 到 145、用时 30 到 70 秒。
2. `ip link set dev eth0 gso_max_segs 1` 在 veth 上是否生效、是否真的让每个包只带一个 MSS：源码里看到 `sk_gso_max_segs` 取自设备（net/core/sock.c:2651），没有看到 veth.c 里对这个值的限制，没有逐行核对 veth.c。需要在虚拟机里看日志里 `ip -d link` 的输出，和 `tcpdump` 里的包长。
3. 无新增（`tcp_packets_in_flight` 与 `tcp_left_out` 的函数体已在 include/net/tcp.h 核对）。
4. `net_eq` 在 `CONFIG_NET_NS` 关闭时的定义（net_namespace.h:332）没有细看，这台内核按有 NET_NS 编译（用到了 `ip netns`），不影响。
5. `tcp_early_retrans` 在新建的网络命名空间里默认是 3 还是从初始命名空间继承：net/ipv4/tcp_ipv4.c:3542 的 `tcp_sk_init` 里是写死 3，但没核对是否有别的地方在新建命名空间时拷贝初始命名空间的值。脚本里每个情况都显式 `sysctl -w` 设置并在日志里 `sysctl` 读回来，所以不影响结果。
6. TLP 试探之后 RTO 是否真的"从试探时刻重新算"：看了 `tcp_send_loss_probe` 末尾和 `tcp_rearm_rto`，推断是这样，要看 `er3` 与 `er0` 的数才能证实。
7. "超时之后同一轮里后面的洞靠确认补，不用再超时"是读 `tcp_timeout_mark_lost`（2523-2549）的 "Don't mark recently sent ones lost yet" 和 Loss 状态下 RACK 的 `reo_wnd = 0` 推出来的，没有实测。
8. 不在 `<K>` 里的文件：没有缺文件。`net/ipv4/tcp_timer.c`、`net/sched/sch_netem.c`（该目录里的三个文件之一）都在。
9. 第三篇 §10.2 说的"TCPFastRetrans 3、TCPTimeouts 0"在这篇的实验里用同一组计数，口径一致：都读 /proc/net/netstat 里的 TcpExt。
