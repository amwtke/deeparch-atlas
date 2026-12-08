## §12 拥塞窗口

先说结论：拥塞窗口是连接记录里一个由发送方自己调的数，发新数据之前先拿在途包数和它比，在途不到这个数才让发。这次改掉的是这一比：在另建的命名空间里，发新数据不再看它（重发还看）。10 Mbit、来回约 40 毫秒的窄路上传 20 MB（发送缓冲区放到 4 MiB 的那一组）：没改的内核用 16.8 秒、窄路丢 15 到 16 个包；改过的内核约 46 秒、丢约 9300 个、重发定时器超时约 50 次。对上的是 C5·路上容量没人报。

### §12.1 它在源码里是什么

因为 C5·路上容量没人报：路是很多连接共用的，能过多少没有任何一方通知，超了只会丢包。发送方要解决的是一次最多放多少个没确认的包在路上，所以连接记录里有一个数，每次发新数据之前先和在途包数比一比，这个数就是拥塞窗口（`snd_cwnd`）。它的单位是包，连接一开始是 10 个（`net/ipv4/tcp.c:457`，常量在 `include/net/tcp.h:271`；第四篇 §12.3 讲了 10 这个数的来历）。窗口怎么涨怎么减，第三篇 §11 用实测的曲线看过：起步时每个确认涨一截，丢包后砍到七成，再慢慢长回去。这一节只看发送路径怎么用这个数。

| 结构体 | 字段 | 文件和行号 | 是什么 |
|---|---|---|---|
| `struct tcp_sock` | `snd_cwnd` | `include/linux/tcp.h:225` | 拥塞窗口，单位是包；读用 `tcp_snd_cwnd`（`include/net/tcp.h:1460`） |
| `struct tcp_sock` | `snd_ssthresh` | `include/linux/tcp.h:249` | 窗口小于它时处在起步阶段，每个确认涨一截（`tcp_in_slow_start`，`include/net/tcp.h:1471`） |
| `struct tcp_sock` | `snd_wnd` | `include/linux/tcp.h:223` | 对方窗口：对方最近一次通告的、还能收多少字节 |
| `struct tcp_sock` | `packets_out` | `include/linux/tcp.h:308` | 发出去、还没被确认的包数 |
| `struct tcp_sock` | `sacked_out`、`lost_out`、`retrans_out` | `include/linux/tcp.h:228`、`include/linux/tcp.h:227`、`include/linux/tcp.h:245` | 对方说"这个我收到了"但前面还有缺口的包数；被判成丢了的包数；正在重发的包数 |
| `struct tcp_sock` | `is_cwnd_limited`、`max_packets_out` | `include/linux/tcp.h:235`、`include/linux/tcp.h:340` | 最近一个窗口里是不是被拥塞窗口卡住过；涨窗口的算法只在被卡住时才涨 |
| `struct inet_connection_sock` | `icsk_ca_ops`、`icsk_ca_state` | `include/net/inet_connection_sock.h:98`、`include/net/inet_connection_sock.h:103` | 当前用的算法（这台机器上是 cubic）的一组函数；当前状态（正常、恢复、超时之后等） |
| 函数 | `tcp_packets_in_flight` | `include/net/tcp.h:1453` | 在途包数：发出未确认的，减去"对方已收到的加判成丢了的"（`tcp_left_out`，`include/net/tcp.h:1434`），再加正在重发的 |

源码 `include/linux/tcp.h:223-228`：

```c
	u32	snd_wnd;	/* The window we expect to receive	*/
	u32	mss_cache;	/* Cached effective mss, not including SACKS */
	u32	snd_cwnd;	/* Sending congestion window		*/
	u32	prr_out;	/* Total number of pkts sent during Recovery. */
	u32	lost_out;	/* Lost packets			*/
	u32	sacked_out;	/* SACK'd packets			*/
```

源码 `include/net/tcp.h:1453-1456`：

```c
static inline unsigned int tcp_packets_in_flight(const struct tcp_sock *tp)
{
	return tp->packets_out - tcp_left_out(tp) + tp->retrans_out;
}
```

上面两段摘录，前一段是对方窗口和拥塞窗口在同一个结构体里相隔一行，后一段是在途包数的算法，只有一行。被判成丢了的包不算在途，因为发送方认为它们已经不在路上了；正在重发的包要算回来，因为它们又在路上了。这一点后面解释日志时要用。

![§12 源码里的这条路](pics/05-08-cwnd-path.svg)

图的上半是新数据从程序走到线上，每个包出门前要过的几道检查；下半是确认回来以后窗口怎么变，以及重发那条路。红色标出的是这次改的判断。

### §12.2 顺着一条路读下来

先给调用链。程序 send 以后，数据先放进发送队列，再由 `tcp_push` 往下推；确认回来时，也是在处理确认的函数里被推一次：

```
tcp_sendmsg_locked              net/ipv4/tcp.c:1130
  tcp_push                      net/ipv4/tcp.c:751
    __tcp_push_pending_frames   net/ipv4/tcp_output.c:3237
      tcp_write_xmit            net/ipv4/tcp_output.c:2966
        tcp_cwnd_test           net/ipv4/tcp_output.c:2303 （被改的判断在调用它的 3011 行）
        tcp_tso_should_defer    net/ipv4/tcp_output.c:2431 （补丁的第二处）

tcp_ack                         net/ipv4/tcp_input.c:4246
  tcp_cong_control              net/ipv4/tcp_input.c:3858 （窗口在这里变）
  tcp_xmit_recovery             net/ipv4/tcp_input.c:4165
    tcp_xmit_retransmit_queue   net/ipv4/tcp_output.c:3727 （重发，自己也比一次窗口）
```

第一站，`tcp_write_xmit` 每次从发送队列头上取一个包（一个包的容器里可能装着好几个满包的数据），发之前先问拥塞窗口：

源码 `net/ipv4/tcp_output.c:3011-3022`：

```c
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
```

`tcp_cwnd_test` 返回"还能发几个满包"，是 0 就停（`push_one == 2` 是超时之前的试探，要强制发一个，§11 讲）。余下的数不超过一个大包最多能带的满包数 `max_segs`（§16 讲），配额不够一整个容器时，把后面的数据并进来凑满。这一问放在对方窗口那一问之前（`net/ipv4/tcp_output.c:3026`），两道各管各的，谁先不过谁拦。§3 那次 echo 里只发了一个小包，额度是 10 个，这一道直接通过（§3.4 步骤 10）。

第二站，拥塞窗口那一问本身：

源码 `net/ipv4/tcp_output.c:2303-2317`：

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

在途包数已经不小于窗口就返回 0，不让发；否则返回"窗口的一半"和"窗口还剩多少"里小的那个。注释说这样是为了让路上至少有两个大包，调度好看一点。这个函数是文件内部用的，只有一个调用点，就是上面的 3011 行。

第三站，窗口怎么变。这不在这次改动里，但决定改完以后窗口是什么样。确认回来时，`tcp_cong_control` 先看状态：

源码 `net/ipv4/tcp_input.c:3868-3876`：

```c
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

在收缩状态（丢包恢复、通知过拥塞）里，按比例往下减；否则调算法的"涨"。cubic 的涨法一开头就问窗口有没有被卡住过，没有就不涨（`net/ipv4/tcp_cubic.c:329`）；"被卡住"是发送路径每次发完记下的：发出了包，或者在途数已经到了窗口（`net/ipv4/tcp_output.c:3085`）。这样就接上了 C5·路上容量没人报：窗口涨不涨，取决于发送方有没有真的把它用满，用不满说明瓶颈在别处，不该涨。

第四站，重发是另一个函数，它自己也比一次窗口：

源码 `net/ipv4/tcp_output.c:3753-3755`：

```c
		segs = tcp_snd_cwnd(tp) - tcp_packets_in_flight(tp);
		if (segs <= 0)
			break;
```

窗口减去在途包数，不到 1 就停。因为正在重发的包算在途（见 §12.1 的算法），一边重发一边在途数就涨，涨到窗口为止。这一道这次没有改。

### §12.3 改的那一处

改的是新数据发之前的那一问：在不是初始网络命名空间的连接上，额度直接等于一个大包最多能带的满包数，等于不看窗口。

```diff
--- a/net/ipv4/tcp_output.c
+++ b/net/ipv4/tcp_output.c
@@ -2440,6 +2440,10 @@
 	struct sk_buff *head;
 	int win_divisor;
 	s64 delta;
+
+	/* tcp-lab 08: 不看拥塞窗口以后在途包数可以超过 cwnd，下面的 BUG_ON 会触发，所以这里直接发、不推迟 */
+	if (!net_eq(sock_net(sk), &init_net))
+		goto send_now;
 
 	if (icsk->icsk_ca_state >= TCP_CA_Recovery)
 		goto send_now;
@@ -3008,7 +3012,9 @@
 		if (tcp_pacing_check(sk))
 			break;
 
-		cwnd_quota = tcp_cwnd_test(tp);
+		/* tcp-lab 08: 不看拥塞窗口，配额直接等于一个大包最多能带的段数 */
+		cwnd_quota = !net_eq(sock_net(sk), &init_net) ?
+			     max_segs : tcp_cwnd_test(tp);
 		if (!cwnd_quota) {
 			if (push_one == 2)
 				/* Force out a loss probe pkt. */
```

为什么改这一处就够。`tcp_cwnd_test` 是 `tcp_output.c` 里的静态函数，只有 3011 一个调用点（上一节）。额度换成 `max_segs` 以后，3019 行的取小不变，后面只剩对方窗口、小包合并、小队列这几道检查。补丁里 `!net_eq(sock_net(sk), &init_net)` 这一句是只让另建的命名空间生效：实验在三个命名空间里跑，虚拟机自己的 ssh 连接在初始命名空间里，不受影响。

同一件事别处还有没有把关的：

- 重发路径 `tcp_xmit_retransmit_queue`（`net/ipv4/tcp_output.c:3753`）和 `tcp_tsq_write` 里调重发之前的比较（`net/ipv4/tcp_output.c:1266`）都还看窗口，这次留着不改，所以改过的内核里重发仍然受窗口限制。
- 发送缓冲区自动放大的判断里，在途数不小于窗口就不放大（`net/ipv4/tcp_input.c:6088`）；`tcp_mtu_probe` 里也有一处比较（`net/ipv4/tcp_output.c:2718`）。去掉窗口以后在途数几乎总是不小于窗口，前一处会让发送缓冲区不再放大，它对在途量有多大影响，这次没有单独量；实验没有打开 MTU 探测，后一处有没有被走到，没有验证。

补丁的第二处为什么非加不可。`tcp_tso_should_defer` 是大包要不要再等一等的判断，里面有一句断言（`net/ipv4/tcp_output.c:2459`）：

源码 `net/ipv4/tcp_output.c:2444-2459`：

```c
	if (icsk->icsk_ca_state >= TCP_CA_Recovery)
		goto send_now;

	/* Avoid bursty behavior by allowing defer
	 * only if the last write was recent (1 ms).
	 * Note that tp->tcp_wstamp_ns can be in the future if we have
	 * packets waiting in a qdisc or device for EDT delivery.
	 */
	delta = tp->tcp_clock_cache - tp->tcp_wstamp_ns - NSEC_PER_MSEC;
	if (delta > 0)
		goto send_now;

	in_flight = tcp_packets_in_flight(tp);

	BUG_ON(tcp_skb_pcount(skb) <= 1);
	BUG_ON(tcp_snd_cwnd(tp) <= in_flight);
```

最后一条断言说"窗口一定大于在途数"，因为走到这里之前，3011 行已经保证了这一点。第一处补丁把这个保证拿掉以后，在途数可以超过窗口，走到这一行内核就会当场崩。`goto send_now` 加在函数开头，是让改过的连接直接放行、走不到这句断言。这一点在 §4 里列过。

走到断言之前还有两处放行：状态已经在恢复以后的直接放行（上面摘录的开头），距上次写超过 1 毫秒的也直接放行。所以没有第二处补丁时，只有"状态正常、距上次写不到 1 毫秒、一个容器里有多个满包、在途数不小于窗口"同时成立才会崩。没有做"只加第一处"的内核做对照，没有量到它会不会崩、多久崩，上面是从源码推的。第二处的副作用是大包凑不满也不再等，发出的大包会碎一些，这不影响下面量的丢包、重发、超时和速度。

### §12.4 两种内核各跑一遍

搭法：三个命名空间 client、router、server，两段虚拟网线。router 往 client 的出口只加 20 毫秒延迟；往 server 的出口先加 20 毫秒延迟，再接一层限速 10 Mbit、突发 6000 字节、队列上限 75000 字节的 tbf（队列满了就丢）。ss 里量到的最小往返时间是 40.283 毫秒（base-B1.ss），和两个 20 毫秒对得上。算例（预计，没有量）：10 Mbit 是每秒 1250000 字节，往返 40 毫秒，路上能装约 50000 字节，加上队列 75000 字节，在途超过约 125000 字节，也就是约 86 个包，就开始丢。传 20 MB 在这条路上理想用时 16 秒。发包的是正常的程序（Python 的 socket 一次 send 256 KiB）和正常的连接，没有造包、改包。

四组：A1 一条连接传 20 MB，可调项用默认值；A4 四条连接同时各传 8 MB，默认值；B1 一条连接传 20 MB，client 的发送缓冲区固定 4 MiB，server 的接收缓冲区起始 4 MiB、上限 16 MiB，目的是把另外两个会限制在途数据的东西（发送缓冲区和对方窗口）放大；B2 同 B1，发送缓冲区固定 16 MiB，server 接收缓冲区上限 32 MiB，目的是看在途量会不会随发送缓冲区变大。

步骤：

1. 搭好三个命名空间和窄路，按这一组的设置改可调项，在 server 起接收程序。
2. 在 client 一侧每 0.5 秒记一次 `ss -tin` 和 `ss -tm`。
3. client 传完，或者程序等到 100 秒放弃，记成没传完。
4. 读 client 的 `nstat` 计数和窄路上 tbf 的统计。
5. 每个内核把整套（四组）跑两遍；第 1 遍有 `ss` 采样原文，第 2 遍只保留了汇总。

![§12 实验：窄路上，不看窗口的发送方](pics/05-08-cwnd-exp.svg)

图上两栏对着画同一条路：没改的内核里在途数始终贴着窗口，窄路上几乎不丢；改过的内核里在途数远大于窗口，窄路队列被灌满，丢包、超时一大堆。

结果（没改的是 7.0.0-lab00，改过的是 7.0.0-lab08；每格写第 1 遍 / 第 2 遍，只有一个数的两遍相同）：

| 量 | 没改的 7.0.0-lab00 | 改过的 7.0.0-lab08 |
|---|---|---|
| A1 用时（秒，20 MB） | 16.857 / 16.819 | 58.801（传完）/ 100.337（没传完，done=0） |
| A1 窄路丢包数 | 18 / 13 | 10034 / 1879（第 2 遍没传完） |
| A1 超时次数 | 0 / 0 | 72 / 3 |
| A4 用时（秒，4×8 MB） | 27.016 / 27.146 | 50.061 / 45.386 |
| A4 窄路丢包数 | 136 / 120 | 9678 / 9574 |
| B1 用时（秒） | 16.821 / 16.826 | 46.188 / 46.035 |
| B1 窄路丢包数 | 15 / 16 | 9280 / 9319 |
| B1 超时次数 | 0 / 0 | 51 / 50 |
| B2 用时（秒） | 16.816 / 16.815 | 28.290 / 27.586 |
| B2 窄路丢包数 | 15 / 15 | 7001 / 7253 |
| 第 1 遍采样里 `unacked` 大于 `cwnd` 的次数（A1、A4、B1、B2） | 1/32、18/203、2/32、1/32 | 113/113、276/277、89/89、54/54 |
| 第 1 遍采样里 `unacked` 的最大值（包；A1、A4、B1、B2） | 113、37、107、113 | 445、472、2067、7133 |

`unacked` 是 `ss` 里的发出未确认包数，它含对方已收到和被判成丢了的包，所以没改的内核上偶尔也会略大于 `cwnd`（最多 113 对 81）；改过的内核上差得远（B1 最大 2067，同一遍 cwnd 最大 192）。A1 在改过的内核上两遍差得很大，只能说"一分钟到超过 100 秒"，不能写成一个数；第 2 遍没传完，它的丢包数和第 1 遍不能放在一起比。表里和时间有关的数是两台实验机有时同时在跑的情况下量的，只看量级和范围。

窄路丢包数取 tbf 那一行的 dropped；它上面 netem 那一行的 dropped 是 tbf 的丢包被计到了上层，不是 netem 自己丢的。改过的内核 B1 的原始行来自 mod-B1.log（重发 10055 段，其中 `TcpExtTCPSlowStartRetrans` 是超时以后重发的段数，`TcpExtTCPFastRetrans` 是从确认里看出丢包的快速重发）：

```
TcpRetransSegs                  10055              0.0
TcpExtTCPLostRetransmit         23                 0.0
TcpExtTCPFastRetrans            734                0.0
TcpExtTCPSlowStartRetrans       9270               0.0
TcpExtTCPTimeouts               51                 0.0
qdisc tbf 10: parent 1:1 rate 10Mbit burst 6000b lat 55.2ms 
 Sent 20912946 bytes 13831 pkt (dropped 9280, overlimits 44369 requeues 0) 
```

没改的内核同一处是重发 30 段、超时 0 次、窄路丢 15 个（base-B1.log）。再各取一行 `ss` 采样，看窗口和在途数的关系。没改的内核来自 base-B1.ss 第 10 行，窗口 80，在途 80：

```
t=68.51 	 cubic wscale:9,9 rto:297 rtt:96.83/0.583 mss:1448 pmtu:1500 rcvmss:536 advmss:1448 cwnd:80 ssthresh:57 bytes_sent:6125040 bytes_retrans:31856 bytes_acked:5977345 segs_out:4232 segs_in:1939 data_segs_out:4230 send 9570588bps lastsnd:1 lastrcv:5090 lastack:1 pacing_rate 11484624bps delivery_rate 9600128bps delivered:4129 busy:5089ms unacked:80 retrans:0/22 rcv_space:14480 rcv_ssthresh:64088 notsent:2819712 minrtt:40.283 snd_wnd:3194880 rcv_wnd:64512
```

改过的内核，来自 mod-B1.ss 第 4 行，窗口 2，发出未确认 1661，其中 284 个对方已收到、1377 个被判成丢了，正在重发 2 个：

```
t=125.67 	 cubic wscale:9,9 rto:287 rtt:86.734/10.538 mss:1448 pmtu:1500 rcvmss:536 advmss:1448 cwnd:2 ssthresh:38 bytes_sent:4289103 bytes_retrans:881832 bytes_acked:1002392 segs_out:2965 segs_in:887 data_segs_out:2963 send 267116bps lastsnd:26 lastrcv:2014 lastack:26 pacing_rate 443676368bps delivery_rate 34928bps delivered:978 busy:2013ms rwnd_limited:314ms(15.6%) unacked:1661 retrans:2/609 lost:1377 sacked:284 rcv_space:14480 rcv_ssthresh:64088 notsent:601 minrtt:40 snd_wnd:2848768 rcv_wnd:64512 rehash:2
```

这一行里 1661 减 284 减 1377 等于 0，所以按 §12.1 的算法在途包数就是正在重发的 2 个，正好等于窗口。`mod-A1.ss` 的 113 行里有 67 行 `retrans:` 的第一个数等于 `cwnd`，另外 36 行是 0；同一批行里 `lost` 在 157 到 336 之间。这说明重发被窗口卡着：丢了几百个包，一次只让重发窗口那么多个。日志是每 0.5 秒一次的采样，只能看到这一点，没法说具体哪个包被卡了多久。

改过的内核上，在途量被什么卡住，按组分开说：

- A1：看起来是发送缓冲区。`mod-A1.mem` 里 `tb`（发送缓冲区上限）是 635904，`w`（已排队字节数）最大 709040，多数采样在 50 万到 67 万字节之间；`mod-A1.ss` 里 `unacked` 大部分在 420 到 430 个上下，最大 445，同一时刻 `snd_wnd`（对方窗口）在 871424 到 951296 字节，没到顶。但 635904 字节折成包约 440 个，远大于窄路开始丢包的约 86 个，所以它拦不住超发。`tb` 为什么是 635904（没改的内核上是 456192，见 base-A1.mem），没有查清。
- B1：`unacked` 大部分采样在 1900 到 2060 个包（约 3 MB），`w` 多数在 `tb`（4194304）的 0.67 到 0.73 倍，`snd_wnd` 在 2136064 到 7122944 之间，没到顶。读源码，叫醒等着写的程序之前要先判断写空间够不够（`net/core/stream.c:39`），判断的函数要求 `tb` 减 `w` 不小于 `w` 的一半（`include/net/sock.h:1424`，一半在 `include/net/sock.h:1105`），也就是 `w` 不超过 `tb` 的三分之二上下，和观察到的比例大致相符。这是从源码推的，没有用探针证实。
- B2：发送缓冲区放大 4 倍，`unacked` 在平稳段约 6500 到 6900，最大 7133，是 B1 的 3 倍多；`snd_wnd` 最大 25410560；`w` 最大 12641449，`tb` 是 16777216。在途量随发送缓冲区变大，说明 B1 里确实是发送缓冲区在管。B2 的丢包（约 7000 到 7250）比 B1（约 9300）少、用时（约 28 秒）比 B1 短，为什么在途更大反而丢得更少，没有查清。
- 本机的小队列（限制一个连接在网卡队列里最多排多少字节）：`.mem` 里 `t` 每次采样都是 0，说明包交给虚拟网卡以后马上就放掉了，它不是限制。

和预计对一下。预计一：没改的内核上 A1 用时 17 到 20 秒，窄路丢包个位数到几十，A4 用时 27 到 32 秒。实际 A1 16.8 秒、丢 13 到 18 个，A4 27.0 到 27.1 秒、丢 120 到 136 个，没有超时。对上，A1 略快于预计，接近理想的 16 秒；cwnd 最大 81，和算例里约 86 个包的丢包线接近。预计二：改过的内核上新数据不再受窗口限制，重发仍受限制。对上：`unacked` 几乎每行都大于 `cwnd`（上表），重发数等于窗口（上面 `mod-A1.ss` 的 67 行）。预计三：丢包、重发、超时比没改的高很多，速度下降。对上，而且程度比预计大：B1 里窄路丢约 9300 个（没改的 15 到 16 个），重发 10055 段，最后一行采样里 `bytes_retrans` 14558744、`bytes_sent` 34558744，也就是发出去的数据里约 42% 是重发，用时 46 秒对 16.8 秒。另外 nstat 的 `TcpOutSegs` 在改过的内核上不能当发了多少段用：B1 里它是 13820，和没改的 13816 几乎一样，而采样最后一行的 `data_segs_out` 是 23872；源码里这个计数只在包带着新数据、或者不带数据时才加（`net/ipv4/tcp_output.c:1675`），重发的段不算。

预计四：A1 里发送缓冲区和对方窗口先限制住，改过的内核看不出明显差别。这一条没对上：A1 在改过的内核上用了 58.8 秒或者没传完，原因就是上面说的，A1 的发送缓冲区上限约 440 个包，仍然高过窄路能装的量。还有一处预计和实际不一样：按 `tcp_enter_loss` 里"窗口等于在途包数加 1"（`net/ipv4/tcp_input.c:2573`）推，改过的内核超时以后窗口不会掉得很低；实际 `cwnd` 在 1 到 192 之间跳，B1 的采样里有 4 行是 2，A4 有 53 行、A1 有 10 行。从源码看，超时时先把没确认的包都标成丢了（`net/ipv4/tcp_input.c:2561`），再设窗口，这时算出来的在途包数很小，所以窗口回到很小；这是推的，超时那一刻的值日志里没有量。

这一组实验里发包的都是正常的程序和正常的连接，没有造包、改包。有一件事没有测到：不看窗口的发送方对同一条路上别的连接的影响。A4 的四条连接都是改过的内核发的，没有"一条守规矩的连接和一条不守规矩的连接共用窄路"这一组，所以这一节量到的只是不守规矩的一方自己受的罪，没有量它挤掉别人多少。

### §12.5 不这样做，还能怎么做

| 做法 | 代价，或者违反哪条硬条件 | 谁这么做过 |
|---|---|---|
| 把窗口去掉，只看对方窗口（这次实验做的） | 违反 C5·路上容量没人报：对方窗口只反映对方的内存，不反映路。量到的：B1 窄路丢约 9300 个，重发约 10055 段，超时约 50 次，用时约 46 秒（没改的 16.8 秒） | 协议一侧的来历见第四篇 §3.2、§12；哪些实现这样做过，没有核对过出处 |
| 仍然用窗口，但不拿丢包当信号，改看往返时间的变化或测到的带宽（BBR 一类） | 要自己维护带宽和往返时间的估计，窗口之外还要按速率发送；7.0 里算法可以整个接管窗口（`net/ipv4/tcp_input.c:3863`） | 第四篇 §12.3 讲了 2016 年 BBR 的来历；谁在用，没有核对过出处 |
| 让路上的设备告诉发送方（显式拥塞通知），或者网络对每条连接分别排队、分别限速 | 路上每台设备都要支持，C5·路上容量没人报 变成"部分路上有人报"；7.0 里有对应的处理（例如 `net/ipv4/tcp_input.c:2589`） | 没有核对过出处 |

7.0 选的是第一行的反面：保留窗口，默认用丢包当信号（cubic），并且留了可换算法的口子。付出的代价是要靠丢包才知道路满了：没改的内核在 B1 里也丢了 15 到 16 个包，重发 30 到 31 段（见上面的表）。

### §12.6 和硬条件对一下

| 硬条件 | 在这个零件上的意思 | 源码里对付它的是哪一处 |
|---|---|---|
| C5·路上容量没人报 | 发送方自己试出一次最多放多少包在路上，发之前先比一下 | `tcp_write_xmit` 里的 `tcp_cwnd_test`（`net/ipv4/tcp_output.c:3011`）；窗口的涨减在 `tcp_cong_control`（`net/ipv4/tcp_input.c:3858`） |
| C4·对方能收多少只有对方知道 | 对方窗口另有一道检查，和拥塞窗口各管各 | `tcp_snd_wnd_test`（`net/ipv4/tcp_output.c:3026`） |
| C8·一台机器上很多程序 | 窗口是每条连接各存一个，机器上没有统一的额度 | `snd_cwnd` 在每个 `tcp_sock` 里（`include/linux/tcp.h:225`） |

这一节可以带走的做法：容量没人报的时候，在发送端留一个由自己调的在途上限，发之前先比，确认回来才涨，出事就压下去。它出现在这一节的 3011 行那一问和 `tcp_cong_control`。换个系统，凡是往共用的东西发请求、又没人告诉你它能承受多少的地方（远端服务、连接池、磁盘队列），都可以这样做。另一条：一个检查被拿掉时，要把所有"默认它一定通过"的后续断言一起找出来。它出现在补丁的第二处：`tcp_tso_should_defer` 里的断言靠 3011 行保证窗口大于在途数，拿掉前者不改后者，内核就可能当场崩。

问题：窗口放开以后，B1 里在途数停在约 2050 个包，看起来是发送缓冲区在限制，对方窗口没到顶；这两个缓冲区各管什么、各在什么时候让程序等？这是 §13 两个缓冲区的事。
