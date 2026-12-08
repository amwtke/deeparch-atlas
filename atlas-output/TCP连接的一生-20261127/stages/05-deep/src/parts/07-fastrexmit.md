## §11 重发的两条路

先说结论：发送方知道包丢了，主要靠两个来源：重发定时器到点，或者对方的确认里写着"后面的收到了，中间缺一段"。7.0 里这两个来源最后都落在每个包身上的"丢了"标记上。这次改掉的是处理确认时给包标"丢了"的那一步，在另建的命名空间里只剩定时器。1% 丢包、来回约 20 毫秒、传 20 MiB，没改的内核约 26 到 27 秒、超时 0 次，改过的约 36 秒、超时 75 到 79 次。对上的是 C1·发包带上指纹和 C3·延迟不可预知。

### §11.1 它在源码里是什么

发出去的包丢了，没有人通知（C1·发包带上指纹），发送方只能自己判断。它手里有两种信息：一种是等了够久还没有确认；另一种是对方的确认里说明已经收到了后面的哪几段，这种确认叫选择确认（SACK）。7.0 把两种信息记在同一份账里：连接记录（sock）里有几个计数，分别是对方说收到了几个包、被标成丢了几个包、已经重发几个包；每个包的容器（sk_buff）身上有一个标记位，标了"丢了"的包才会被重发。第三篇 §10 讲了两条路各自走到哪里，这里看账本长什么样。

判断"这个包该标丢了"需要两把尺。一把数个数：C2·到的次序不保证，确认里缺一段既可能是丢了，也可能只是还在路上，越过去的包越多，越可能是丢了。一把看时间：C3·延迟不可预知，等多久没有固定答案，只能拿最近量到的往返时间来比。两把尺用到的量如下：

| 结构体 | 字段 | 文件和行号 | 是什么 |
|---|---|---|---|
| `tcp_sock` | `lost_out` | `include/linux/tcp.h:227` | 已经被标成丢了的包数；是否进入恢复状态只看它是不是 0 |
| `tcp_sock` | `sacked_out` | `include/linux/tcp.h:228` | 对方用选择确认说已经收到的包数；不带选择确认的连接里，用重复确认（对方又把同一个编号确认了一遍）的个数估 |
| `tcp_sock` | `reordering` | `include/linux/tcp.h:210` | 当前认为的乱序程度，单位是包；初值 3（`net/ipv4/tcp_ipv4.c:3526`），就是老办法"三个重复确认"里的 3 |
| `tcp_sock` | `rack` | `include/linux/tcp.h:379` | 最近一个被确认的包是什么时候发的、它的往返时间、它的结束序号；定义在下面的摘录里 |
| `tcp_sock` | `tsorted_sent_queue` | `include/linux/tcp.h:276` | 按发送时间排好、还没被选择确认的包；按时间判断丢包，就沿着它从最早发的往后看 |
| `inet_connection_sock` | `icsk_ca_state` | `include/net/inet_connection_sock.h:103` | 拥塞状态：Open（正常）、Disorder（轻微乱序）、CWR（窗口刚缩过）、Recovery（确认里发现丢包后的恢复）、Loss（重发定时器超时之后） |
| `tcp_skb_cb` | `sacked` | `include/net/tcp.h:1044` | 每个包身上的标记位；`TCPCB_LOST` 是"丢了"，同一个枚举里的 `TCPCB_SACKED_ACKED` 是"对方说收到了" |
| `netns_ipv4` | `sysctl_tcp_early_retrans` | `include/net/netns/ipv4.h:63` | 超时前试探（TLP）的开关，按命名空间设；初值 3（`net/ipv4/tcp_ipv4.c:3542`） |

"按时间判断"这一把尺用到的几个数，放在连接记录里一个小结构体里。因为要拿"最近一个被确认的包"当参照，所以记下它的发送时间、它的往返时间和它的结束序号；凡是比它更早发出、却还没被确认的包，等过一个往返时间再加一小段乱序窗口，就判丢：

源码 `include/linux/tcp.h:378-389`：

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

最后一个字段 `advanced` 记着自上次标丢以来，这几个数有没有更新。没更新就不用再把整条队列扫一遍。

![§11 源码里的这条路](pics/05-07-fastrexmit-path.svg)

图的左半是处理确认时从收包走到"标丢"再到重发的那条路，右半是定时器那条路，红色标出的是这次改的判断。

### §11.2 顺着一条路读下来

先给两条路的调用链：处理确认的，从包进来到重发；和定时器的。§3.4 的步骤 13 里走过一次 `tcp_ack`，那次确认不可疑，没有进 `tcp_fastretrans_alert`；这里看可疑的确认：

```
tcp_v4_rcv                          net/ipv4/tcp_ipv4.c:2147
  tcp_v4_do_rcv                     net/ipv4/tcp_ipv4.c:1859
    tcp_rcv_established             net/ipv4/tcp_input.c:6519
      tcp_ack                       net/ipv4/tcp_input.c:4246
        tcp_fastretrans_alert       net/ipv4/tcp_input.c:3328
          tcp_identify_packet_loss  net/ipv4/tcp_input.c:3297   （被改的判断在这里）
            tcp_rack_mark_lost      net/ipv4/tcp_recovery.c:95  （带选择确认的连接）
              tcp_rack_detect_loss  net/ipv4/tcp_recovery.c:58
                tcp_mark_skb_lost   net/ipv4/tcp_input.c:1329
            tcp_newreno_mark_lost   net/ipv4/tcp_recovery.c:142 （不带选择确认的连接）
          tcp_enter_recovery        net/ipv4/tcp_input.c:3177
        tcp_xmit_recovery           net/ipv4/tcp_input.c:4165
          tcp_xmit_retransmit_queue net/ipv4/tcp_output.c:3727

（另一条路，从定时器进来）
tcp_write_timer_handler             net/ipv4/tcp_timer.c:694
  tcp_retransmit_timer              net/ipv4/tcp_timer.c:534
    tcp_enter_loss                  net/ipv4/tcp_input.c:2553
      tcp_timeout_mark_lost         net/ipv4/tcp_input.c:2523
```

第一站，`tcp_ack` 里有一个判断（`net/ipv4/tcp_input.c:4382`）：这个确认没有确认到新数据、或者带着拥塞提示、或者连接不在 Open 状态，就算"可疑"，交给 `tcp_fastretrans_alert`。重复确认和带选择确认的确认都是可疑的。`tcp_fastretrans_alert` 按拥塞状态分支，三个分支各调一次判丢包的总入口（`net/ipv4/tcp_input.c:3389`、`net/ipv4/tcp_input.c:3403`、`net/ipv4/tcp_input.c:3419`，依次是 Recovery、Loss、其余状态）。总入口就是补丁改的那个函数：

源码 `net/ipv4/tcp_input.c:3297-3314`：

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

发送队列空了就什么也不做。连接不带选择确认（Reno），交给 NewReno：重复确认数达到 `reordering` 时，把重发队列的第一个包标丢（`net/ipv4/tcp_recovery.c:147`）。带选择确认的，交给 RACK（按发送时间判断丢包的办法）。RACK 如果还要再等，会自己挂一个乱序等待定时器（`net/ipv4/tcp_recovery.c:108`），所以这里把"重设重发定时器"的标志去掉，免得两个定时器互相覆盖。

标完以后，要不要进恢复状态，只看一个数：`tcp_time_to_recover`（`net/ipv4/tcp_input.c:2716`）只检查 `lost_out` 是不是非 0。所以"进不进恢复状态"完全由有没有包被标成丢了决定。进入恢复的那一步会给 `TCPSackRecovery` 加一（`net/ipv4/tcp_input.c:3190`），然后 `tcp_xmit_recovery` 去重发。

第二站，RACK 怎么挑出该标的包。因为 C3·延迟不可预知，一个包等多久才算丢，要拿最近量到的往返时间来比；因为 C2·到的次序不保证，还要再留一段给乱序的余地，这一段叫乱序窗口。挑包的循环从最早发的包往后看：

源码 `net/ipv4/tcp_recovery.c:76-91`：

```c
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
```

前面比较发送时间：发得比"最近被确认的那个包"还晚的包，没被确认说明不了什么，循环就停。剩下的算 `remaining`（等的时间减去已经过去的时间，`net/ipv4/tcp_recovery.c:32` 的 `tcp_rack_skb_timeout`），小于等于 0 就标丢，大于 0 就记下还要等多久。乱序窗口怎么取：

源码 `net/ipv4/tcp_recovery.c:9-20`：

```c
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
```

没见过乱序的连接上，有两种情况取 0：已经在恢复或超时状态里；或者对方已经说收到了不少于 `reordering` 个包。后一种就是老办法"三个重复确认"在带选择确认的连接上的样子：因为 C2·到的次序不保证，缺一段可能是乱序，所以定一个门槛；因为乱序一般不会让三个以上的包越过去，所以这个数取 3（`include/net/tcp.h:96`），超过就当丢了，不再等。取 0 的意思是：只要有包比它晚发、先被确认了，它又已经等过一个往返时间，就立刻标丢。其余情况取最小往返时间的四分之一，不超过平滑往返时间。

第三站，标了丢的包在哪里重发、怎么计数：

源码 `net/ipv4/tcp_output.c:3764-3774`：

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

不在 Loss 状态时重发的包记在 `TCPFastRetrans`，在 Loss 状态时记在 `TCPSlowStartRetrans`。所以读这两个计数，就知道一个重发的包走的是第二条路还是超时之后的恢复。定时器到点时自己发的那一个包，是在 `tcp_retransmit_timer` 里发的（`net/ipv4/tcp_timer.c:630`），不经过这里，两个计数都不记；它记在 `TCPTimeouts`（`net/ipv4/tcp_timer.c:602`）。

第四站，定时器那一条路。`tcp_retransmit_timer` 到点，先进 Loss 状态：`tcp_enter_loss` 把拥塞窗口缩到在途包数加 1（`net/ipv4/tcp_input.c:2573`；C5·路上容量没人报，超时说明路上出了事，窗口要大幅缩），再把包标丢。队首的包一定标丢，其余的只标已经等够了时间的，刚发出去的先不标（`net/ipv4/tcp_input.c:2544`）。超时之后的确认再到时，Loss 状态里也先处理超时之后的恢复（`tcp_process_loss`，`net/ipv4/tcp_input.c:3214`），再调判丢包的总入口（`net/ipv4/tcp_input.c:3403`）。这是补丁要保留的：它属于超时之后的恢复。

还有一条不标丢的路，超时前的试探（TLP）。因为 C1·发包带上指纹，窗口尾部的包丢了，后面没有包能让对方说话，所以内核在超时之前先多发一个包试一试（§3.4 的步骤 10 里，echo 实验每个包发完挂上的就是这个试探定时器）。`tcp_early_retrans` 取 3 或 4 才开，并且只在带选择确认、状态是 Open 或 CWR 时才挂（`net/ipv4/tcp_output.c` 的第 3118 行）。到点的函数是 `tcp_send_loss_probe`。试探的间隔，按源码是两倍平滑往返时间再加 2 毫秒（有多个包在途时），本实验里约 40 多毫秒，这是算出来的，没有量。

### §11.3 改的那一处

改掉的是判丢包总入口的开头：在不是初始网络命名空间的连接上，只要不在超时之后的 Loss 状态，就直接返回，不从确认里标任何包。

```diff
--- a/net/ipv4/tcp_input.c
+++ b/net/ipv4/tcp_input.c
@@ -3301,6 +3301,11 @@
 	if (tcp_rtx_queue_empty(sk))
 		return;
 
+	/* tcp-lab 07: 在非初始网络命名空间里，不再从对方的确认里把包标成丢了；超时以后的恢复（CA_Loss）不受影响 */
+	if (!net_eq(sock_net(sk), &init_net) &&
+	    inet_csk(sk)->icsk_ca_state != TCP_CA_Loss)
+		return;
+
 	if (unlikely(tcp_is_reno(tp))) {
 		tcp_newreno_mark_lost(sk, *ack_flag & FLAG_SND_UNA_ADVANCED);
 	} else {
```

为什么改这一处就够。收到确认时的两种判断（NewReno 在 `net/ipv4/tcp_input.c:3305`，RACK 在 `net/ipv4/tcp_input.c:3309`）都从这个函数进去，在这里返回，两个都不会被调用。乱序等待定时器只由 `tcp_rack_mark_lost` 挂，它不会被调用，定时器也就没有人挂。没有包被标丢，`lost_out` 保持 0，`tcp_time_to_recover` 为假，连接停在 Open 或 Disorder，不进恢复状态，`tcp_xmit_recovery` 也就没有东西可重发。重发定时器还在："重设重发定时器"的标志只有 RACK 挂了乱序等待定时器时才去掉（`net/ipv4/tcp_input.c:3310`），所以丢了的包最后只能等定时器到点。

为什么放行 Loss 状态：超时之后的恢复（`tcp_process_loss`）和判丢包的总入口在同一个状态分支里（`net/ipv4/tcp_input.c:3400`），整个函数都拦掉会把超时之后的恢复一起弄坏。放行的代价是：Loss 状态里 RACK 仍然会工作。没见过乱序的连接在 Loss 状态下乱序窗口取 0（`net/ipv4/tcp_recovery.c:13`），所以只要后发的包被确认了，早发的、已经等够时间的包就会被标丢，不用每个洞各等一次超时。这是读源码推出来的，下面的数里有旁证，没有逐个洞验证。

同一件事别处有没有把关：把包标成丢了的地方还有路径 MTU 变小时的简单重发（`net/ipv4/tcp_input.c:3157`）、Fast Open 的 SYN 里的数据没被确认（`net/ipv4/tcp_input.c:6828`）、超时（`net/ipv4/tcp_input.c:2546`）。前两处和"从确认里看丢包"无关，没有改；超时本来就是要保留的那一条路。超时前的试探不标任何包，只是多发一个，不在补丁里，实验里用 `tcp_early_retrans` 这个可调项关掉它做对照。

补丁在 §4 的一览里占一行。补丁里"只在不是初始网络命名空间的连接上生效"这一句，是因为实验用另建的网络命名空间当 client、router、server 三台机器（网络命名空间：一台机器里互相隔开的几套网络，各有各的网卡、路由和连接表），虚拟机自己的 ssh 连接在初始命名空间里，不能被这个改动弄坏。补丁不会让内核出错：它只是提前返回，没有新的指针和锁，`lost_out` 只会变少不会变多。有一件事补丁没有挡住：对方用选择确认说收到的包，仍然会减少在途包数（`include/net/tcp.h:1453` 的 `tcp_packets_in_flight` 等于发出去未确认的包数减去 `sacked_out` 和 `lost_out`，再加 `retrans_out`），所以洞没补上时，发送方还会继续发新数据，直到对方窗口或发送缓冲区装满。

### §11.4 两种内核各跑一遍

搭法：三个命名空间 client、router、server，两段虚拟网线，router 的两个出口各加 10 毫秒延迟，来回约 20 毫秒。连接建好以后，router 往 server 一侧的出口再加 1% 随机丢包（netem，固定随机种子 7），只丢 client 到 server 的数据，确认不丢。client 的网卡设成每个包只带一个 MSS，这样 netem 丢一个包就是丢一个包的数据；日志里读回来是 `gso_max_segs 1`。client 向 server 传 20971520 字节，server 读到对方关闭后回一个字节，client 收到才算传完。每个内核跑两遍，每遍里有两种情况：er3 是 `tcp_early_retrans` 取默认的 3，超时前试探开着；er0 是取 0，关掉。

步骤：

1. 搭好三个命名空间，设好 `tcp_early_retrans`，起 server。
2. 起 client，连上以后它等脚本放行；脚本给 router 出口加 1% 丢包，读回 `tc qdisc show` 里有 `loss 1%`，再放行。
3. client 传完 20 MiB，脚本读 client 一侧 `/proc/net/netstat` 里的重发计数，读 router 的 `tc -s qdisc` 里丢了多少包，传的过程中每 2 秒记一次 `ss -tin`。
4. 没改的内核（7.0.0-lab00）和改过的内核（7.0.0-lab07）各跑两遍，两遍的结果在表里用 / 隔开，第 1 遍在前。

![§11 实验：丢包以后两种内核怎么补](pics/05-07-fastrexmit-exp.svg)

图上下两栏对着画同一套搭法：上栏没改的内核，丢了的包大多在确认里被发现、当场补上；下栏改过的内核，确认不再标丢，丢了的包要等重发定时器。er3 和 er0 只差一个开关，也画在这张图里。

结果（四组里数相同的只写一个）：

| 量 | 没改的 7.0.0-lab00 | 改过的 7.0.0-lab07 |
|---|---|---|
| 传完 | 四组都传完 | 四组都传完 |
| 用时 er3（秒） | 26.763 / 26.873 | 35.482 / 36.299 |
| 用时 er0（秒） | 26.140 / 26.769 | 36.660 / 36.239 |
| netem 丢的包数 | 123（四组） | 123（四组） |
| 重发的包数 `RetransSegs` | 123（四组） | 123（四组） |
| 第二条路重发的包数 `TCPFastRetrans` | 123 / 123（er0：123 / 123） | 0 / 0（er0：0 / 0） |
| 进入恢复状态的次数 `TCPSackRecovery` | er3 109 / 112；er0 110 / 110 | 0（四组） |
| 重发定时器到点的次数 `TCPTimeouts` | 0（四组） | er3 78 / 79；er0 75 / 76 |
| 超时之后重发的包数 `TCPSlowStartRetrans` | 0（四组） | er3 45 / 44；er0 48 / 47 |
| 超时前试探发出的包数 `TCPLossProbes` | 0（四组） | 0（四组） |
| 第一次超时时处于乱序状态或已有包被选择确认的次数 `TCPSackFailures` | 0（四组） | er3 78 / 79；er0 74 / 76 |
| 超时之后发现是虚惊的次数 `TCPSpuriousRTOs` | 0（四组） | er3 13 / 12；er0 7 / 8 |
| client 收到的包数 `InSegs` | 1745 到 1895（四组） | 2573 到 2636（四组） |
| `ss` 样本里最大的 rto（毫秒） | 224 到 225 | 448 到 450 |
| `ss` 样本里最大的 cwnd（个包） | 17 到 23 | 30 到 44 |

两处说明。`ss` 每 2 秒记一次，所以最大的 rto 和 cwnd 只是样本里的最大，不是全程最大；改过的内核里 cwnd 反而更大，原因没有查清，窗口的事 §12 讲。`TCPSpuriousRTOs` 在日志里和 `TCPLossUndo` 总是同一个数；它的具体机制没有查。

没改的内核第 1 遍 er3 的原始行（来自 base-er3.log：第一行是 client 的传输结果，`elapsed` 是秒，行尾的 # 是脚本加的说明；后面是 client 一侧读到的计数）：

```
{"sent": 20971520, "done": 1, "elapsed": 26.763, "send_elapsed": 26.67}# server 结果：
TCPFastRetrans=123
TCPSlowStartRetrans=0
TCPTimeouts=0
TCPLossProbes=0
TCPSackRecovery=109
RetransSegs=123
```

改过的内核第 1 遍 er3 的同样几行（来自 mod-er3.log）：

```
{"sent": 20971520, "done": 1, "elapsed": 35.482, "send_elapsed": 35.329}# server 结果：
TCPFastRetrans=0
TCPSlowStartRetrans=45
TCPTimeouts=78
TCPLossProbes=0
TCPSackRecovery=0
RetransSegs=123
```

改过的内核传到第 6 秒时，`ss` 的样本（来自 mod-er3-ss.log，`t=6s` 那一段）里有 `rto:448 backoff:1`（等待时间翻了一倍）、`cwnd:1`（窗口缩到 1）、`sacked:49`（对方已经说收到了 49 个包）、`lost:3`（被标成丢了的 3 个包）。它只是一个样本。

和预计对一下。预计一，改过的内核里 `TCPFastRetrans` 和 `TCPSackRecovery` 都是 0，没改的内核里 `TCPTimeouts` 是 0。实际全部对上，四组都一样。预计二，没改的内核用时在 15 到 30 秒之间，实际约 26 到 27 秒，对上。预计三，`TCPFastRetrans` 约等于丢包数，实际 123 对 123。预计四，netem 约丢 130 到 170 个包，实际 123，略少。四组都是 123，两种内核发出的包数几乎一样（14488 到 14491 个），种子固定，丢几个只取决于发了多少个包，所以不能把丢包数当作两种内核的差别；为什么比预计少一点，没有再查。

对不上的第一处：用时。预计改过的内核要 30 到 70 秒，是没改的几倍；实际约 36 秒（35.5 到 36.7），没改的约 26 到 27 秒，多约三分之一，不是几倍。超时次数 75 到 79，落在预计的 60 到 145 里。每次超时至少等一个重发超时，本实验里是 224 毫秒左右（用没改的内核 `ss` 样本里的 `rto:224` 代替，改过的内核里没有单独看没翻倍时的值；对得上 200 毫秒的下限（`include/net/tcp.h:164`）加约 24 毫秒的平滑往返时间；这是算出来的，没有拆开量）。78 次乘 0.22 秒约 17 秒，比实际多出的十秒左右大，所以不是每次超时都白等一整个超时。有一些旁证：超时之后还有 44 到 48 个包是靠确认补的（`TCPSlowStartRetrans`），而且 `RetransSegs` 的 123 正好等于超时次数加这个数，四组都是（78 加 45，79 加 44，75 加 48，76 加 47）；改过的内核收到的确认也多约 800 个（`InSegs`）。发送方在洞没补上时还会继续发新数据（§11.3），等定时器的时间和后面数据的传输有一部分重叠。这些是旁证，每次超时具体白等了多久没有量，没有逐个洞验证。

对不上的第二处：`TCPLossProbes`。预计改过的内核在 er3 里不为 0，实际是 0。另外在改过的内核上挂了一遍探针，同时跑同样的实验（探针只开了前 60 秒，覆盖 er3 的全程和 er0 的前一段；输出在 mod-tlp-probe.txt 里，计数名以 `@` 开头）：`@sched` 是 `tcp_schedule_loss_probe`（挂试探定时器的函数）被调用 2749 次，`@ret[1]` 是其中返回"挂上了"的 1383 次，`@ret[0]` 是没挂的 1366 次；没挂的里面包含 er0 那一段（`tcp_early_retrans` 取 0 时它一开头就返回，见 `net/ipv4/tcp_output.c:3118`）。输出里没有 `tcp_send_loss_probe` 的计数行，没被调用的计数 bpftrace 不打印，按 0 次算，和 `TCPLossProbes` 为 0 一致。也就是说试探定时器多次挂上，但一次都没有到点发包。调用次数远多于发包次数，推测是后面到的确认每次都把它重新安排掉了，这一点没有逐次验证。没改的内核里 `TCPLossProbes` 也是 0，原因没有单独探过。因此 er3 和 er0 在用时上没有可测的差别：改过的 35.5 / 36.3 对 36.7 / 36.2，差别小于两遍之间的波动。预计里"er3 多等约 42 毫秒"这一条没有证据。

还有两个预计里没有的数。改过的内核里 `TCPSackFailures` 约等于 `TCPTimeouts`（计数的条件在 `net/ipv4/tcp_timer.c:619` 一带：第一次超时，连接不在恢复和超时状态，而且处于 Disorder 状态或已有包被选择确认），和补丁的行为吻合；`TCPSpuriousRTOs` 有 7 到 13 次，原因没有查清。

这次实验没有测到的：发包的都是正常程序和正常的连接（§2.5 的第 6 条），丢包只有 netem 的随机丢包一种，没有自己造包、改包。所以真正的乱序（四组 `TCPSACKReorder` 都是 0）、只丢窗口尾部的包、不带选择确认的连接（`tcp_sack` 是默认的 1，NewReno 那条路没有走到）、别的丢包率和往返时间，都没有测过。这一套数是 1% 丢包、来回约 20 毫秒、传 20 MiB 下的结果。

### §11.5 不这样做，还能怎么做

| 做法 | 代价，或者违反哪条硬条件 | 谁这么做过 |
|---|---|---|
| 只留定时器，不从确认里看丢包（这次实验做的） | 靠定时器判断丢包，要对任何延迟都不误判，就得等得保守（C3·延迟不可预知），又没有别的信息可用（C1·发包带上指纹），于是丢一个包就白等一个超时。量到的：超时 75 到 79 次，用时约 36 秒，没改的约 26 到 27 秒；超时时窗口缩到在途包数加 1（样本里见到 cwnd:1） | Linux 0.98（1992 年）只有定时器（第四篇 §11.1） |
| 只留数重复确认的个数，不做按时间判断 | 对应 7.0 里给不带选择确认的连接用的 NewReno（`net/ipv4/tcp_recovery.c:142`）：丢的是窗口尾部的包，或者一个窗口里丢了好几个，后面没有足够的重复确认，仍然只能等定时器。这次实验没有跑这一项，没有量到数 | Linux 1.3.87（1996 年）起对方连着确认同一个序号就重发（第四篇 §11.3） |
| 保留按时间判断，去掉"三个重复确认"这个特例 | 7.0 已经有开关 `net.ipv4.tcp_recovery` 的 `TCP_RACK_NO_DUPTHRESH` 位（`include/net/tcp.h:293`）：没见过乱序时，要多等最小往返时间的四分之一才判丢，换来对乱序更稳。这次实验没有跑这一项，没有量到数 | 没有核对过出处 |

7.0 选的是两条路都留：处理确认时按发送时间判断，加上"三个重复确认"的特例，不带选择确认的连接走 NewReno；定时器作为最后一道兜底，超时前再加一次试探。付出的代价是判丢包的代码里有好几种办法要一起维护，并且按个数和按时间判断都可能判错：把只是晚到的包当成丢了，重发一次，多占一点路。这次实验里没有乱序，没有量到判错的代价（没改的内核四组里 `TCPDSACKUndo` 和 `TCPLossUndo` 都是 0）。

### §11.6 和硬条件对一下

| 硬条件 | 在这个零件上的意思 | 源码里对付它的是哪一处 |
|---|---|---|
| C1·发包带上指纹 | 丢了没人通知，发送方只能从确认和时间里自己判断 | 判丢包的总入口 `tcp_identify_packet_loss`（`net/ipv4/tcp_input.c:3297`）；包身上的"丢了"标记 `TCPCB_LOST`（`include/net/tcp.h:1044`） |
| C2·到的次序不保证 | 确认里缺一段，可能是丢了，也可能是还没到 | 乱序窗口 `tcp_rack_reo_wnd` 和门槛 `reordering`（`net/ipv4/tcp_recovery.c:5`、`net/ipv4/tcp_ipv4.c:3526`） |
| C3·延迟不可预知 | 定时器要对任何延迟都不误判，只能等得久，所以需要不靠等的第二条路 | 重发定时器的下限 `TCP_RTO_MIN`（`include/net/tcp.h:164`）；按往返时间比较的 `tcp_rack_skb_timeout`（`net/ipv4/tcp_recovery.c:32`） |
| C5·路上容量没人报 | 两条路对窗口的伤害不同：超时时窗口缩到在途包数加 1，进恢复状态时按拥塞算法的做法缩（§12 讲） | `tcp_enter_loss` 里的窗口设置（`net/ipv4/tcp_input.c:2573`） |

这一节可以带走的做法：判断"丢了"用两种互相补的信息，一种数个数，一种看时间，再留一个只靠时间的兜底。它出现在这一节的 RACK 里：乱序窗口取 0 就是数个数那一把，取最小往返时间的四分之一就是看时间那一把，重发定时器是兜底。换个系统，凡是丢了没人通知、又怕误判的地方，都可以这样叠着用。

问题：不管是标丢以后的恢复，还是超时之后的恢复，发送窗口都要缩，缩多少、之后怎么再长回来，由谁来定？这是 §12 拥塞窗口 的事。
