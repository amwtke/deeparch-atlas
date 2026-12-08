## §14 连接身上的定时器

先说结论：一条连接身上有五个定时器，其中一个同时管重发和零窗口询问：对方说窗口是 0、自己又没有在途的包时，发送方靠它隔一段时间问一次。这次改掉装这个询问的两个地方：在另建的网络命名空间里，对方窗口为 0 时不再装它。没改的内核里，窗口打开的通知被丢掉以后，client 靠询问把 4194304 字节写完；改过的内核里 client 停在 524288 字节，观察的 240 秒里没有任何动静。对上的是 C4·对方能收多少只有对方知道。

### §14.1 它在源码里是什么

一条连接要定时去做几件事：没确认就重发，确认晚一点再发，长时间没动静就问一下，对方窗口为 0 就询问。窗口从 0 打开的通知，是对方发来的一个不带数据的确认，RFC 1122 第 4.2.2.17 节说这种确认 TCP 不保证送到（第三篇 §12.3 讲过窗口打开的确认丢了会怎样）。因为 C4·对方能收多少只有对方知道，而通知又可能丢，发送方不能干等，要自己隔一段时间去问，所以有了零窗口询问（源码里叫 probe0，`ss` 里显示成 persist；第三篇、第四篇叫它零窗口询问）。它的定时器长在连接记录（sock）和它外面的 tcp_sock 上，和重发共用同一个。第四篇 §14.3 讲了 2000 年零窗口询问并入重发定时器这件事，这里看 7.0 里它长什么样。

| 结构体 | 字段 | 文件和行号 | 是什么 |
|---|---|---|---|
| `struct sock` | `tcp_retransmit_timer` | `include/net/sock.h:490` | 重发、零窗口询问、超时之前的试探、乱序等待四件事共用的那一个定时器 |
| `struct inet_connection_sock` | `icsk_pending` | `include/net/inet_connection_sock.h:108` | 共用的定时器这次到点要做哪一件，0 是没有；零窗口询问的编号是 3（`include/net/inet_connection_sock.h:148`） |
| 同上 | `icsk_backoff` | `include/net/inet_connection_sock.h:109` | 退避次数；询问间隔是基数左移这么多位 |
| 同上 | `icsk_probes_out` | `include/net/inet_connection_sock.h:111` | 发出去还没人答的询问个数；收到任何确认就清零（`net/ipv4/tcp_input.c:4360`） |
| 同上 | `icsk_rto` | `include/net/inet_connection_sock.h:93` | 当前的重发超时；询问间隔的基数取它和 200 毫秒里较大的 |
| 同上 | `icsk_delack_timer` | `include/net/inet_connection_sock.h:88` | 延迟确认定时器，独立的一个 |
| 同上 | `icsk_keepalive_timer` | `include/net/inet_connection_sock.h:90` | 保活定时器，独立的一个 |
| `struct tcp_sock` | `pacing_timer`、`compressed_ack_timer` | `include/linux/tcp.h:431`、`include/linux/tcp.h:432` | 两个高精度定时器：控制发送节奏、合并确认 |
| `struct tcp_sock` | `packets_out` | `include/linux/tcp.h:308` | 在途（发出去还没被确认）的包数；询问只在它为 0 时装 |
| `struct tcp_sock` | `snd_una`、`snd_wnd` | `include/linux/tcp.h:305`、`include/linux/tcp.h:223` | 第一个没被确认的编号、对方通告的窗口；两个相加是对方窗口的右端（`tcp_wnd_end`，`include/net/tcp.h:1518`） |
| `struct sock` | `sk_write_queue` | `include/net/sock.h:486` | 还没发出去的数据；询问装不装，要看这里有没有东西等着发 |

重发、零窗口询问、超时之前的试探、乱序等待共用一个定时器，靠 `icsk_pending` 记这次到点做哪一件：

源码 `include/net/sock.h:488-492`：

```c
	union {
		struct timer_list	sk_timer;
		struct timer_list	tcp_retransmit_timer;
		struct timer_list	mptcp_retransmit_timer;
	};
```

源码 `include/net/inet_connection_sock.h:108-111`：

```c
	__u8			  icsk_pending;
	__u8			  icsk_backoff;
	__u8			  icsk_syn_retries;
	__u8			  icsk_probes_out;
```

装的时候，这四种走同一个分支：先把 `icsk_pending` 写成这一件的编号，再装同一个 `tcp_retransmit_timer`（`include/net/inet_connection_sock.h:243`）。所以同一时刻这个定时器只能为其中一件事服务，装新的就把旧的顶掉。延迟确认走另一个分支，装的是 `icsk_delack_timer`。五个定时器在 `tcp_init_xmit_timers` 里一起初始化（`net/ipv4/tcp_timer.c:896`）：重发那一个、延迟确认、保活、发送节奏、合并确认。保活那一个还兼着别的事：§5 里 FIN_WAIT2 的孤儿限时，装的就是它（`net/ipv4/tcp.c:3306`）。握到一半的记录和关闭以后的小记录各自另带一个定时器，不在这五个里（第四篇 §14）。

![§14 源码里的这条路](pics/05-10-probe0-path.svg)

图的上半是零窗口询问的定时器怎么装上、怎么到点；下半是收到确认时它怎么续上，红色标出的是这次改的两个地方。

### §14.2 顺着一条路读下来

调用链分三段。第一段，发不出去，装上定时器；第二段，收到确认而窗口还是 0，续装；第三段，到点处理：

```
tcp_push                          net/ipv4/tcp.c:751
  __tcp_push_pending_frames       net/ipv4/tcp_output.c:3237
    tcp_write_xmit                net/ipv4/tcp_output.c:2966    （对方窗口放不下，什么也没发出去，返回 true）
    tcp_check_probe_timer         include/net/tcp.h:1604        （被改的地方一）
      tcp_reset_xmit_timer        include/net/tcp.h:1571

tcp_ack                           net/ipv4/tcp_input.c:4246     （没有在途包的确认走 no_queue）
  tcp_ack_probe                   net/ipv4/tcp_input.c:3807     （被改的地方二）
    tcp_reset_xmit_timer          include/net/tcp.h:1571

tcp_write_timer                   net/ipv4/tcp_timer.c:729
  tcp_write_timer_handler         net/ipv4/tcp_timer.c:694
    tcp_probe_timer               net/ipv4/tcp_timer.c:388
      tcp_send_probe0             net/ipv4/tcp_output.c:4602
        tcp_write_wakeup          net/ipv4/tcp_output.c:4556
        tcp_reset_xmit_timer      include/net/tcp.h:1571        （自己续自己）
```

先看第一段，装上。`tcp_write_xmit` 返回 true，表示这一趟结束时没有在途的包，而写队列里还有数据等着发（`net/ipv4/tcp_output.c:3098`）。返回 true，调用者就去装询问的定时器：

源码 `net/ipv4/tcp_output.c:3247-3249`：

```c
	if (tcp_write_xmit(sk, cur_mss, nonagle, 0,
			   sk_gfp_mask(sk, GFP_ATOMIC)))
		tcp_check_probe_timer(sk);
```

装之前先看这个函数里的两个条件，它们说的是：没有在途的包，并且共用的定时器没有别的事排着。有在途的包时重发定时器会管，没有在途的包又发不出去，才需要询问。基数的来历是 C3·延迟不可预知：来回要多久只能边传边量，所以间隔不能写死，取当前的重发超时和 200 毫秒（`TCP_RTO_MIN`，`include/net/tcp.h:164`）里较大的，源码注释说发不出包的时候不要把定时器装得太近：

源码 `include/net/tcp.h:1588-1591`：

```c
static inline unsigned long tcp_probe0_base(const struct sock *sk)
{
	return max_t(unsigned long, inet_csk(sk)->icsk_rto, TCP_RTO_MIN);
}
```

源码 `include/net/tcp.h:1604-1609`：

```c
static inline void tcp_check_probe_timer(struct sock *sk)
{
	if (!tcp_sk(sk)->packets_out && !inet_csk(sk)->icsk_pending)
		tcp_reset_xmit_timer(sk, ICSK_TIME_PROBE0,
				     tcp_probe0_base(sk), true);
}
```

这个函数没有别的前提，只要被调用时窗口放不下就会装上。第一次装的间隔是基数；之后每询问一次，退避次数加一，间隔再左移一位，最多左移的位数由 `TCP_RTO_MAX` 和 `TCP_RTO_MIN` 的比值定，总间隔不超过 `tcp_rto_max`（默认定义是 120 秒，`include/net/tcp.h:162`；它在这些连接上实际取多少，没有读）。

再看第三段，到点。到点以后 `tcp_write_timer_handler` 按 `icsk_pending` 分派，零窗口询问这一支先把 `icsk_pending` 清成 0，再调 `tcp_probe_timer`（`net/ipv4/tcp_timer.c:722`）。`tcp_probe_timer` 先判断要不要放弃，再决定发不发。程序没设 `TCP_USER_TIMEOUT` 时，只要对方一直回应，询问可以一直继续（源码注释引的是 RFC 1122 第 4.2.2.17 节）：回应的确认会把 `icsk_probes_out` 清零，所以询问个数一直到不了上限；对方一直不回应，询问个数到了 `tcp_retries2`（默认值 `TCP_RETR2` 是 15，`include/net/tcp.h:119`）就关连接：

源码 `net/ipv4/tcp_timer.c:431-436`：

```c
	if (icsk->icsk_probes_out >= max_probes) {
abort:		tcp_write_err(sk);
	} else {
		/* Only send another probe if we didn't close things up. */
		tcp_send_probe0(sk);
	}
```

`tcp_send_probe0` 发出询问以后，自己再装下一次：个数加一，退避次数加一，按新的退避次数算间隔，再装同一个定时器。所以询问是自己续自己的，每一次到点都装下一次：

源码 `net/ipv4/tcp_output.c:4620-4633`：

```c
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
```

发出去的询问是什么样，由 `tcp_write_wakeup` 定：写队列第一个包的起点还在对方窗口右端之前，说明窗口其实没关死，就发一个放得下的部分；否则发一个不带数据的询问包（`tcp_xmit_probe_skb`）。询问包的内容这次没有读到字段这一层，也没有抓包看过。到点时如果程序正占着这条连接，`tcp_write_timer` 不处理，只记一个"延后"位（`net/ipv4/tcp_timer.c:742`），等程序放手时 `tcp_release_cb` 补做（`net/ipv4/tcp_output.c:1347`），这样询问不用等程序。这是 C7·进程不一定在场的另一面：定时器在没有进程的上下文里跑。

最后看第二段，收到确认时续装。因为询问包得到的回答是一个带着窗口的确认，而这时没有在途的包，它会走到 `tcp_ack_probe`（调用在 `net/ipv4/tcp_input.c:4427`）：

源码 `net/ipv4/tcp_input.c:3807-3828`：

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
```

窗口打开（写队列第一个包的结尾落在对方窗口右端之内），就把退避清零、清掉定时器，注释说随后的 `tcp_data_snd_check` 会去发；窗口还是 0，就按新的退避次数再装一次。这是第二处装询问定时器的地方。

### §14.3 改的那一处

改了两处，都是在不是初始网络命名空间的连接上，不再装零窗口询问的定时器：一处在第一次装的地方，一处在收到确认续装的地方。

```diff
--- a/include/net/tcp.h
+++ b/include/net/tcp.h
@@ -1603,6 +1603,9 @@
 
 static inline void tcp_check_probe_timer(struct sock *sk)
 {
+	/* tcp-lab 10: 在非初始网络命名空间里，不在这里上零窗口探测的定时器 */
+	if (!net_eq(sock_net(sk), &init_net))
+		return;
 	if (!tcp_sk(sk)->packets_out && !inet_csk(sk)->icsk_pending)
 		tcp_reset_xmit_timer(sk, ICSK_TIME_PROBE0,
 				     tcp_probe0_base(sk), true);
--- a/net/ipv4/tcp_input.c
+++ b/net/ipv4/tcp_input.c
@@ -3823,6 +3823,9 @@
 	} else {
 		unsigned long when = tcp_probe0_when(sk, tcp_rto_max(sk));
 
+		/* tcp-lab 10: 在非初始网络命名空间里，收到确认时也不重新上零窗口探测的定时器 */
+		if (!net_eq(sock_net(sk), &init_net))
+			return;
 		when = tcp_clamp_probe0_to_user_timeout(sk, when);
 		tcp_reset_xmit_timer(sk, ICSK_TIME_PROBE0, when, true);
 	}
```

为什么要改两处。在源码树的 `net`、`include` 里搜 `ICSK_TIME_PROBE0`，装它的地方一共三处：上面补丁里的两处，以及 `tcp_send_probe0` 里自己续自己的那一处（`net/ipv4/tcp_output.c:4633`）。第三处只有定时器到点才进得去，定时器一开始就没装，就进不去，所以留着。另外两处是读：`ss` 和 `/proc/net/tcp` 报告"现在是不是询问定时器"（`net/ipv4/tcp_ipv4.c:2868`、`net/ipv4/inet_diag.c:291`），不装，留着。

只改第一处够不够？从源码推，不够：窗口为 0 时对方发来的确认，如果这时没有在途的包，会走到 `tcp_ack_probe` 的最后一支，把定时器又装回来。这是读源码的结论，没有单独只改第一处再跑过。另一种写法是在 `tcp_reset_xmit_timer`（`include/net/tcp.h:1571`）里碰到零窗口询问就直接返回，一处就能挡住三处，但每个调用者都要多过一个判断；这次按改动最小、位置对得上选了两处。

补丁里"只在不是初始网络命名空间的连接上生效"这一句，是因为实验用另建的网络命名空间当 client、router、server 三台机器（网络命名空间：一台机器里互相隔开的几套网络，各有各的网卡、路由和连接表），虚拟机自己的 ssh 连接在初始命名空间里，不能被这个改动弄断。少装一个定时器不会让内核出错：`tcp_write_timer_handler` 看到 `icsk_pending` 是 0 就直接返回（`net/ipv4/tcp_timer.c:700`）。

### §14.4 两种内核各跑一遍

搭法：三个命名空间 client、router、server，两段虚拟网线，router 的两个出口各加 10 毫秒延迟，ss 里量到的最小往返约 20 毫秒；没加随机丢包，没限速。server 的接收缓冲区设成 64 KiB（内核会翻倍，ss 里看到 131072），accept 以后不读，等一个文件出现才开始读；client 的发送缓冲区设成 256 KiB，向 server 写 4194304 字节。丢包是在 router 上用 nft 丢掉 server 发往 client 的包，发包的都是正常的程序和正常的连接，没有自己造包、改包。

步骤：

1. 搭好三个命名空间，起 server 和 client；client 写到发送缓冲区和对方的接收缓冲区都满了，就写不动了。
2. client 一秒没有新进度，就判定停在零窗口；这时看 client 一侧 `ss` 里有没有 `persist` 定时器，读 `nstat` 里发出的零窗口询问数（`TcpExtTCPWinProbe`）。
3. 在 router 上丢掉 server 发往 client 的所有包，马上建文件让 server 把收到的数据读完。server 一读，窗口就打开了，它发出的"窗口打开"的确认全被丢掉。
4. 0.8 秒后撤掉丢包规则。
5. 最多再观察 60 秒，看 client 能不能把 4194304 字节写完；另外在改过的内核上多跑了一遍，把观察拉长到 240 秒。

![§14 实验：窗口打开的通知被丢掉以后](pics/05-10-probe0-exp.svg)

图上两栏对着画同一条路：没改的内核里，client 靠询问在丢包撤掉以后拿到新窗口，写完；改过的内核里，通知被丢掉以后没有任何东西再去问，client 停在原地。

结果（没改的是 7.0.0-lab00，整套跑了 2 遍，两遍的数用 / 隔开；改过的是 7.0.0-lab10，整套跑了 2 遍，另加一遍 240 秒的，三遍的数用 / 隔开）。两台实验机有时同时在跑别的实验，所以和时间有关的数只当量级看：

| 量 | 没改的 7.0.0-lab00 | 改过的 7.0.0-lab10 |
|---|---|---|
| client 停住时已写字节 | 524288 / 524288 | 524288 / 524288 / 524288 |
| 停住时 `ss` 里有没有 persist 定时器 | 有 / 有 | 没有 / 没有 / 没有 |
| 判定停住时已经发出的零窗口询问数 | 2 / 2 | 0 / 0 / 0 |
| 丢包期内被丢的包数（第 2 遍） | 3 | 2 |
| 判定停住以后新增的询问数 | 1 / 2 | 0 / 0 / 0 |
| 询问总数 | 3 / 4 | 0 / 0 / 0 |
| 建文件（server 开始读）以后多久第一次有新进度 | 约 0.9 秒 / 约 2.5 秒（丢包在第 0.8 秒撤掉） | 没有 / 没有 / 没有 |
| 4194304 字节写完（从建文件算起） | 写完，约 2.1 秒 / 约 3.7 秒 | 没写完 |
| 观察结束时 client 已写 | 4194304 | 524288（观察 60 / 60 / 240 秒，都没变） |
| server 收到的字节 | 4194304 / 4194304 | 124696 / 125042 / 124792 |
| 观察期内 client 一侧 `ss` 有没有 timer 字段 | 有 | 240 秒那一遍的 48 次快照里一次也没有 |

没改的内核，停住时 client 一侧的原始行，和发出的询问数（来自 base-1-stall.log，第 2 遍）：

```
ESTAB 0      399246      10.0.1.2:39788     10.0.2.2:9000 timer:(persist,593ms,1)
TcpExtTCPWinProbe               2                  0.0
```

改过的内核，同一时刻的同样两行（来自 mod-1-stall.log）：

```
ESTAB 0      399246      10.0.1.2:49192     10.0.2.2:9000
TcpExtTCPWinProbe               0                  0.0
```

丢包期内 router 上的计数（来自 mod-2-drop-and-read.log，改过的内核，第 2 遍）：

```
		ip saddr 10.0.2.2 tcp sport 9000 counter packets 2 bytes 104 drop
```

和预计对一下。改过的内核，预计是：停住时没有 persist 定时器，询问数是 0，60 秒内没有新进度，server 只收到一点。实际全部对上，server 收到约 12.5 万字节。

没改的内核，有两处和事先的推算对不上。一，事先把询问的计时从判定停住那一刻算起，实际 client 停写时询问已经在发了：判定停住之前已经有 2 个询问，第 2 遍的 `ss` 里退避次数已是 2。二，事先推算的恢复时刻和询问个数没有对上：实际询问总数是 3 或 4，第一次有新进度是在建文件以后约 0.9 秒或约 2.5 秒（丢包都是在第 0.8 秒撤掉的，也就是撤掉以后约 0.1 秒或约 1.7 秒），两遍差得很多。原因应该是丢包窗口每遍落在不同的询问之前或之后；日志里只记了窗口期内被丢的包数（第 2 遍是 3 个），没有逐包的时间，具体吞了哪几个回答没有查清。事先推算的那一组询问时刻没有对上实测，这一节不用它；询问的间隔本身也没有逐次量。没改的内核靠询问恢复这一点，两遍都成立。

改过的内核停住以后，观察的 240 秒里什么也没发生：没有恢复，也没有断开。240 秒那一遍的 48 次快照里，client 的 `ss` 一直没有 timer 字段，发出的包数一直是 90，收到的包数一直是 24，server 一侧发出的包数一直是 25。240 秒以后会怎样没有观察到；client 脚本自己给 socket 设的超时是 400 秒，没有等到。

有三处要读清楚。第一，"窗口打开的通知被丢掉"是从计数推的，不是抓到的。丢包计数是 2 个包、104 字节，每个 52 字节，大小和只带时间戳选项、不带数据的确认一致（按头部大小算的，没有抓包看）；mod-server.out 里 server 读了两次（先 65536，再到 125042 字节），和丢掉 2 个包对得上，是不是一读一个没有确认。第二，client 为什么不再发，也是推的：server 一侧 Recv-Q 是 0、已把收到的全读走（mod-3-observe.log 里 server 的行），client 一侧 `ss` 没有打印它认为的对方窗口，所以"client 认为窗口还是 0"没有直接量到，是从写不动加上读源码得出的。第三，询问数取的是发送方内核的计数器（`TcpExtTCPWinProbe`），没有抓包，所以询问包是不是真到了线上，没有独立的印证。

实验脚本中途改过几处，这里的数都出自改完以后的同一版脚本。最早几次试跑里 nft 的丢包规则没有装上（脚本里链名写错），日志已被覆盖，没有用。

没有测到的：没有跑不丢包的对照，所以窗口打开的通知正常到达时，改过的内核是不是照常续写，这次没有量；没有测通知只丢一部分的情况；没有测孤儿连接和设了 `TCP_USER_TIMEOUT` 的连接上询问的行为，这两种是从源码读的。

### §14.5 不这样做，还能怎么做

| 做法 | 代价，或者违反哪条硬条件 | 谁这么做过 |
|---|---|---|
| 去掉发送方的询问定时器，完全靠接收方通知窗口（这次实验做的） | 违反 C4·对方能收多少只有对方知道：窗口打开的通知本身会丢，丢了发送方就不知道。量到的：client 停在 524288 字节，240 秒内没有恢复也没有断开 | 没有查到谁这样做；RFC 1122 第 4.2.2.17 节要求实现零窗口询问，7.0 的源码注释里引了这一节（`net/ipv4/tcp_timer.c:401`） |
| 接收方自己重发窗口更新，直到被确认 | 接收方要给每个窗口关着的连接留一个定时器和未确认的状态，违反 C8·一台机器上很多程序（接收方的负担随连接数涨）；窗口更新本身也要有确认和重发。这次没有跑这一项，没有量到数 | 没有核对过出处 |
| 发送方用重发定时器顶替：把没发出去的第一个包当作在途，让重发去推它 | 7.0 的重发定时器里已经有零窗口的一支：窗口为 0 又不是孤儿时，重发变成询问，但不因此超时断开（`net/ipv4/tcp_timer.c:561`）；这一支只管已经发出去还没被确认的包，管不到这次实验的情况：没有在途的包，写队列里有数据。这一支后面怎么处理没有读完，这次没有跑这一项，没有量到数 | 7.0 里已经有这一支，只覆盖有在途包的情况 |

7.0 选的是第一行的反面：发送方自己装定时器询问，间隔指数拉长，对方一直回应就一直询问下去。付出的代价是每条窗口为 0 的连接上多一个定时器，隔一段时间多发一个询问包；这个代价的大小没有量，这次实验只量了没有它会怎样。

### §14.6 和硬条件对一下

| 硬条件 | 在这个零件上的意思 | 源码里对付它的是哪一处 |
|---|---|---|
| C4·对方能收多少只有对方知道 | 窗口是对方报的，报的那个确认会丢，发送方只能自己去问 | `tcp_check_probe_timer` 装询问（`include/net/tcp.h:1604`）；`tcp_ack_probe` 续装（`net/ipv4/tcp_input.c:3807`） |
| C3·延迟不可预知 | 问的间隔不能写死，按当前重发超时起步，每问一次翻倍，有上限 | `tcp_probe0_base`、`tcp_probe0_when`（`include/net/tcp.h:1588`、`include/net/tcp.h:1594`） |
| C7·进程不一定在场 | 询问由内核的定时器自己续，程序占着连接时延后做，程序不在也照做 | `tcp_send_probe0` 自己续自己（`net/ipv4/tcp_output.c:4633`）；`tcp_write_timer` 延后（`net/ipv4/tcp_timer.c:742`） |

这一节可以带走的做法：通知可能丢、通知方又不重发的地方，由等的一方按退避的间隔主动去问，不要只等对方来通知。它出现在这一节的零窗口询问：窗口打开的确认丢了，只有发送方的定时器能把连接救回来；改掉它以后，client 在 240 秒里没有任何动静。另一条：几件事共用一个定时器时，用一个字段记这次做哪一件，同一时刻只做一件，装新的就顶掉旧的；这一节是 `icsk_pending` 和共用的 `tcp_retransmit_timer`。

问题：窗口刚打开一条缝的时候，发送方是有一点数据就发，还是攒一攒再发；接收方收到数据以后，确认是马上回，还是等一等？这是 §15 小包合并和延迟确认。
