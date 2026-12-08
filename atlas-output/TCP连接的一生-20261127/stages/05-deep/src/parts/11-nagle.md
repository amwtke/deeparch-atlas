## §15 小包合并和延迟确认

先说结论：程序每次只写一两个字节时，发送方的连接记录里有一个判断：前面发出的小包还没被确认，新来的小块数据就先留在发送队列里等。这次改掉的就是这个判断，在另建的网络命名空间里让它永远说"不用等"。每 100 微秒写 1 字节、共写 10000 次，没改的内核线上只有 46 到 48 个带数据的包，改过的内核有 10000 个。对上的是 C5·路上容量没人报。

### §15.1 它在源码里是什么

程序每次 write 的数据很少时，如果每个 write 都立刻变成一个包，线上就是一堆很小的包。这次实验里一个 1 字节的包在线上占 67 字节，其中头占 66 字节。因为 C5·路上容量没人报，路是很多连接共用的，包太多只会被丢；要解决的是小包太多，所以发送方有一条规矩：最近发出去的那个小包还没被确认，新来的小块数据就先留在发送队列里，等确认回来，或者攒够一个满包再发（第四篇 §15.1 讲了它从 RFC 896 到 Linux 的来历）。这条规矩的状态放在发送方的连接记录里。接收方那头也有一条省包的规矩：确认也是包（C1·发包带上指纹），所以收到数据先不回，等一小会儿，看有没有数据可以顺路带上。两条规矩各管一头，这次的补丁只改发送方这一条。

| 结构体 | 字段 | 文件和行号 | 是什么 |
|---|---|---|---|
| `struct tcp_sock` | `nonagle` | `include/linux/tcp.h:291` | 发送方的合并开关，三个位（宏在 `include/net/tcp.h:263`）：OFF 是程序设了 TCP_NODELAY，CORK 是程序要求先攒着，PUSH 是这一次不受 CORK 约束 |
| `struct tcp_sock` | `snd_sml` | `include/linux/tcp.h:266` | 最近发出的那个小包的最后一个字节的编号 |
| `struct tcp_sock` | `snd_una`、`snd_nxt` | `include/linux/tcp.h:305`、`include/linux/tcp.h:304` | 第一个没被确认的编号；下一个要发的编号 |
| `struct tcp_sock` | `packets_out` | `include/linux/tcp.h:308` | 发出去还没被确认的包数 |
| `struct sock` | `sk_wmem_alloc` | `include/net/sock.h:480` | 已经交给本机下面的队列和网卡、还没释放的包占的内存；自动合并（autocorking，第四篇叫它自动 cork）用它判断前一个包是不是还没走完 |
| `struct net`（成员 `ipv4`） | `sysctl_tcp_autocorking` | 读在 `net/ipv4/tcp.c:745`，默认值设在 `net/ipv4/tcp_ipv4.c:3567` | 每个网络命名空间一个开关，默认是 1 |
| `struct inet_connection_sock` | `icsk_ack.quick` | `include/net/inet_connection_sock.h:115` | 接收方还剩几个"当场确认"的名额 |
| `struct inet_connection_sock` | `icsk_ack.ato` | `net/ipv4/tcp_input.c:1035` | 接收方延迟确认的等待时长，初值是 `TCP_ATO_MIN` |
| `struct inet_connection_sock` | `icsk_ack.rcv_mss` | `include/net/inet_connection_sock.h:125` | 接收方估计的对方每包大小，判断"收到的超过一个包"时拿它比 |
| `struct inet_connection_sock` | `icsk_ack.pending` | `include/net/inet_connection_sock.h:114` | 确认的待办标记；收到小包时置上 ICSK_ACK_PUSHED（`net/ipv4/tcp_input.c:307`） |

开关 `nonagle` 的三个位，和它在连接记录里的定义：

源码 `include/net/tcp.h:263-265`：

```c
#define TCP_NAGLE_OFF		1	/* Nagle's algo is disabled */
#define TCP_NAGLE_CORK		2	/* Socket is corked	    */
#define TCP_NAGLE_PUSH		4	/* Cork is overridden for already queued data */
```

源码 `include/linux/tcp.h:291-292`：

```c
	u8	nonagle     : 4,/* Disable Nagle algorithm?             */
		rate_app_limited:1;  /* rate_{delivered,interval_us} limited? */
```

![§15 源码里的这条路](pics/05-11-nagle-path.svg)

图的上半是一次 write 从程序走到"要不要现在发"的路，红色是这次改的判断；下半是接收方什么时候回确认，本节不改。

### §15.2 顺着一条路读下来

先给调用链。程序 write 进来，数据拷进发送队列以后，在 `tcp_sendmsg_locked` 的 `out:` 标号处调 `tcp_push`。echo 实验里包 4 发出时走的就是这条路，见 §3.4 步骤 10。

```
tcp_sendmsg_locked            net/ipv4/tcp.c:1130        （1428 行调 tcp_push）
  tcp_push                    net/ipv4/tcp.c:751
    tcp_should_autocork       net/ipv4/tcp.c:741         （内核自己的另一道合并，先问）
    __tcp_push_pending_frames net/ipv4/tcp_output.c:3237
      tcp_write_xmit          net/ipv4/tcp_output.c:2966
        tcp_nagle_test        net/ipv4/tcp_output.c:2337 （3032 行调用）
          tcp_nagle_check     net/ipv4/tcp_output.c:2213 （被改的判断）
            tcp_minshall_check   net/ipv4/tcp_output.c:2185
```

第一站，`tcp_push` 里有一道比 Nagle 更靠前的合并。要解决的事是：程序每次写得很少，而网卡很快、发送队列里前一个包往往马上就走了，如果每次 write 都发一个包，包数会白白涨很多。所以 3.14 起内核替程序先攒一下（第四篇 §15.3）：

源码 `net/ipv4/tcp.c:765-783`：

```c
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

	if (flags & MSG_MORE)
		nonagle = TCP_NAGLE_CORK;

	__tcp_push_pending_frames(sk, mss_now, nonagle);
```

条件在 `tcp_should_autocork` 里（`net/ipv4/tcp.c:744`）：这个包还没满，开关开着，有包发出去还没被确认，并且前面发出的包还有一部分没从本机往下放掉（`sk_wmem_alloc` 比当前这个包自己占的内存大）。四条都满足就直接 return，连发送的函数都不进，等前一个包被释放时再把攒下的数据一起发。它等的是本机往下的队列，不是对方的确认，所以通常比一个往返短得多，而且不看 TCP_NODELAY。这一道在这次实验里一次都没起作用（计数是 0，见 §15.4）。

第二站，通过了这一道，`tcp_write_xmit` 对队列里的每个包做几道检查，Nagle 在其中一道：

源码 `net/ipv4/tcp_output.c:3031-3035`：

```c
		if (tso_segs == 1) {
			if (unlikely(!tcp_nagle_test(tp, skb, mss_now,
						     (tcp_skb_is_last(sk, skb) ?
						      nonagle : TCP_NAGLE_PUSH))))
				break;
```

只有数据不超过一个包的才问 Nagle。传给它的 `nonagle` 也有讲究：队列里最后一个包用连接真正的 `nonagle`，排在前面的包一律传 `TCP_NAGLE_PUSH`，因为它们后面已经有别的包，不会再有数据并进来，没有必要再等。`tcp_nagle_test` 里先有三种直接放行：带 PUSH 位、有紧急数据、是结束包（`net/ipv4/tcp_output.c:2346`）。三种都不是，才轮到真正的判断：

源码 `net/ipv4/tcp_output.c:2185-2189`：

```c
static bool tcp_minshall_check(const struct tcp_sock *tp)
{
	return after(tp->snd_sml, tp->snd_una) &&
		!after(tp->snd_sml, tp->snd_nxt);
}
```

源码 `net/ipv4/tcp_output.c:2213-2219`：

```c
static bool tcp_nagle_check(bool partial, const struct tcp_sock *tp,
			    int nonagle)
{
	return partial &&
		((nonagle & TCP_NAGLE_CORK) ||
		 (!nonagle && tp->packets_out && tcp_minshall_check(tp)));
}
```

返回 true 就是要等。要等必须同时满足：这个包不满一个满包，并且下面两条有一条成立：打了 CORK；或者没设 TCP_NODELAY、有包在路上、最近的小包还没被确认。第三条里的"最近的小包"由 `tcp_minshall_check` 回答：`snd_sml` 在 `snd_una` 后面，说明最近发的那个小包还没被确认。这是 Minshall 对原版 Nagle 的改动（第四篇 §15.3）：原版是有任何包没确认就等，这里只看小包，所以一串满包后面跟一个小尾巴，不会被拖住。

这个判断要等多久，事先定不下来：因为 C3·延迟不可预知，来回要多久每条链路不一样，所以它不用固定的定时器，而是用确认当节拍，确认什么时候回来就等到什么时候。

同一个判断还有一个调用者：大包末尾不满一个满包的那一段，`tcp_mss_split_point` 也问一次（`net/ipv4/tcp_output.c:2294`）。另外，等的数据什么时候再被发出去：收到确认以后，软中断调 `tcp_data_snd_check`，它再进一次发送（`net/ipv4/tcp_input.c:6127`）；程序设 TCP_NODELAY 时，`__tcp_sock_set_nodelay` 把 OFF 和 PUSH 两位都置上，并立刻把攒着的数据推出去（`net/ipv4/tcp.c:3710`）。

第三站，接收方。每次收到数据，决定当场确认还是等：

源码 `net/ipv4/tcp_input.c:6141-6153`：

```c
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

三种情况当场确认：自上次确认以来收到的超过一个包，而且窗口右沿能前进够远；还在"当场确认"的名额里；协议状态要求马上确认。都不是，就挂一个延迟确认定时器（`net/ipv4/tcp_input.c:6168`）。

名额从哪来：连接收到第一个数据包时，要解决的是发送方刚开始要靠确认涨拥塞窗口（C5·路上容量没人报），确认回得慢它就发不出去，所以前几个包要当场确认，数是 `TCP_MAX_QUICKACKS` 即 16（`include/net/tcp.h:99`，设置在 `net/ipv4/tcp_input.c:1034`）。

名额用完以后，等待时长 `ato` 的初值是 `TCP_ATO_MIN`（`net/ipv4/tcp_input.c:1035`），它等于 `HZ/25`（`include/net/tcp.h:157`），这台内核 HZ 是 1000（§2.1），所以是 40 毫秒。为什么是 40 毫秒，第四篇没有找到理由；`ato` 之后会随到包的间隔调整（`net/ipv4/tcp_input.c:1039` 起），这次实验没有量它到底变成多少。

还有一条路也会发确认，在程序 read 的时候：

源码 `net/ipv4/tcp.c:1574-1587`：

```c
		if (/* Once-per-two-segments ACK was not sent by tcp_input.c */
		    tp->rcv_nxt - tp->rcv_wup > icsk->icsk_ack.rcv_mss ||
		    /*
		     * If this read emptied read buffer, we send ACK, if
		     * connection is not bidirectional, user drained
		     * receive buffer and there was a small segment
		     * in queue.
		     */
		    (copied > 0 &&
		     ((icsk->icsk_ack.pending & ICSK_ACK_PUSHED2) ||
		      ((icsk->icsk_ack.pending & ICSK_ACK_PUSHED) &&
		       !inet_csk_in_pingpong_mode(sk))) &&
		      !atomic_read(&sk->sk_rmem_alloc)))
			time_to_ack = true;
```

程序读走数据以后，如果这次读把接收缓冲读空了、而且队列里有过小包（收到不满一个包的数据时就会置上 ICSK_ACK_PUSHED，位置见 §15.1 的表），就当场发确认，不等定时器。这一条对 §15.4 的结果要紧：server 一直在 read 里等数据，每读完一点就触发一次确认。

### §15.3 改的那一处

改的是 `tcp_nagle_check` 的开头：在不是初始网络命名空间的连接上，直接说"不用等"。

```diff
--- a/net/ipv4/tcp_output.c
+++ b/net/ipv4/tcp_output.c
@@ -2213,6 +2213,10 @@
 static bool tcp_nagle_check(bool partial, const struct tcp_sock *tp,
 			    int nonagle)
 {
+	/* tcp-lab 11: 在非初始网络命名空间里不做小包合并判断，有数据就发 */
+	if (!net_eq(sock_net(&tp->inet_conn.icsk_inet.sk), &init_net))
+		return false;
+
 	return partial &&
 		((nonagle & TCP_NAGLE_CORK) ||
 		 (!nonagle && tp->packets_out && tcp_minshall_check(tp)));
```

为什么改这一处就够：`tcp_nagle_check` 是"要不要等"的唯一判断，两个调用者（`tcp_nagle_test` 和 `tcp_mss_split_point`）都问它，改在这里，单包和大包的小尾巴两条路一起生效。`tcp_nagle_test` 手里只有 `tp`，没有 `sk`，所以补丁用 `tp` 里嵌着的 `sk` 取网络命名空间。

同一件事别处还有没有把关：`tcp_nagle_test` 里那几种直接放行本来就是"不等"，不用动。自动合并在 `tcp_push` 里，不在这个判断里，补丁不动它；实验里用 `net.ipv4.tcp_autocorking` 在 client 的命名空间里把它关掉，单独看 Nagle。`tcp_push` 在程序带 MSG_MORE 时把 `nonagle` 换成 CORK（`net/ipv4/tcp.c:780`），CORK 的判断也在 `tcp_nagle_check` 里，所以补丁让命名空间里的 CORK 也失效；实验没用 CORK，没有测这一条。多个包的大容器走的是 `tcp_tso_should_defer`，是另一处推迟发送，不动。接收方的延迟确认整个不动。

补丁里"只在不是初始网络命名空间的连接上生效"这一句，是因为实验在另建的网络命名空间里跑（网络命名空间：一台机器里互相隔开的几套网络，各有各的网卡、路由和连接表），虚拟机自己的 ssh 连接在初始命名空间里，不能受影响。

### §15.4 两种内核各跑一遍

搭法（做法见 §2.4）：client、router、server 三个命名空间，router 的两个出口各加 10 毫秒延迟，来回约 20 毫秒；没加丢包，没限速。client 每 100 微秒写 1 字节，共写 10000 次，约 1 秒写完，写完再等 1.5 秒才 close；server 一直在 read 里等数据，只读不回。client 一侧的初始拥塞窗口设成 1000，免得 20 毫秒里要发的上百个小包先被拥塞窗口挡住（iw10 那一轮除外）。抓包在 server 一侧的网卡上，每个包只抓 128 字节，用小脚本数 client 到 server 方向带数据的包。同一个脚本在每个内核上整套跑两遍，只有第一遍的各轮日志留了下来，第二遍只留了汇总。

一共七轮，每轮重搭命名空间：

| 轮 | Nagle | 自动合并 | server | 想看什么 |
|---|---|---|---|---|
| dflt | 开 | 开 | 正常 read | 默认状态 |
| noac | 开 | 关 | 正常 read | 只看 Nagle 加延迟确认 |
| nodelay | 关（TCP_NODELAY） | 开 | 正常 read | 只看自动合并 |
| nodelay_noac | 关 | 关 | 正常 read | 两处合并都去掉 |
| quickack | 开 | 关 | 每次 read 后设 TCP_QUICKACK | 去掉延迟确认 |
| dack_hold | 开 | 关 | accept 后 3 秒内不 read | 确认只能靠延迟确认定时器 |
| iw10 | 关 | 关 | 正常 read | 初始拥塞窗口保持默认 10，看窗口卡住的样子 |

步骤：

1. 每一轮先重搭三个命名空间，在 client 一侧设好自动合并的开关和初始拥塞窗口，起 server，在 server 一侧起 tcpdump。
2. client 每 100 微秒写 1 字节，写 10000 次；写到约 0.6 秒时，用 `ss -tin` 看这条连接的拥塞窗口和在途包数。
3. 写完收尾，读 client 一侧的 `TcpExtTCPAutoCorking` 计数，数 pcap 里的包数、线上字节、最大包负载、相邻包的间隔。
4. 七轮跑完，换内核再跑；每个内核各跑两遍。

![§15 实验：每 100 微秒写 1 字节](pics/05-11-nagle-exp.svg)

图上下两栏对着画同一套搭法：上栏没改的内核，client 在等确认的时候攒数据；下栏改过的内核，每次 write 立刻一个包。

结果（没改的内核是 7.0.0-lab00，改过的是 7.0.0-lab11；两遍的数用 / 隔开，第一个是第一遍，只有一个数的是两遍相同）：

| 量 | 没改的 7.0.0-lab00 | 改过的 7.0.0-lab11 |
|---|---|---|
| dflt 带数据的包数 | 48 / 47 | 10000 |
| noac 带数据的包数 | 46 / 46 | 10000 |
| quickack 带数据的包数 | 46 / 46 | 10000 |
| dack_hold 带数据的包数 | 29 | 10000 |
| nodelay、nodelay_noac 带数据的包数 | 10000 | 10000 |
| iw10 带数据的包数 | 9214 / 9177 | 9187 / 9206 |
| 线上字节：dflt；noac 和 quickack；dack_hold | 13168 / 13102；13036；11914 | 都是 670000 |
| 最大包负载（字节）：dflt、noac；dack_hold | 249 到 251；610 | 1 |
| 相邻两个数据包的间隔中位数：dflt、noac、quickack；dack_hold | 约 22 到 24 毫秒；约 20 毫秒 | 0.10 毫秒 |
| dack_hold 里 server 回的纯确认个数 | 32 | 53 |
| 各轮负载总字节；`TcpExtTCPAutoCorking` 计数；tcpdump 丢包 | 10000；0；0 | 10000；0；0 |

单个包线上占 67 字节：14 字节以太网头、20 字节 IP 头、20 字节 TCP 头、12 字节时间戳选项，加 1 字节数据；670000 就是 10000 乘 67。几个量只能说范围：没改的 dflt、noac、quickack 每遍包数差一两个，间隔中位数每遍不同；iw10 的包数两遍之间、两个内核之间都在 9177 到 9214 之间，差别是波动；写迟到的最大值每轮不同，从十几微秒到约 950 微秒，iw10 一轮是 16 到 18 毫秒。和时间有关的数，两台实验机有时同时在跑（§2.5），只看量级。

没改的内核 dflt 那一轮，写到一半时 client 一侧看到的连接状态（来自 base-dflt.log）：

```
ESTAB 0      310         10.0.1.2:38842     10.0.2.2:9000
	 cubic wscale:9,9 rto:223 rtt:22.278/1.364 mss:1448 pmtu:1500 rcvmss:536 advmss:1448 cwnd:1000 bytes_sent:5718 bytes_acked:5491 segs_out:30 segs_in:28 data_segs_out:28 send 519974863bps lastsnd:8 lastrcv:580 lastack:8 pacing_rate 1039920544bps delivery_rate 579048bps delivered:28 app_limited busy:580ms unacked:1 rcv_space:14480 rcv_ssthresh:64088 notsent:82 minrtt:20.005 snd_wnd:65536 rcv_wnd:64512
```

在途的只有 1 个包（`unacked:1`），还有 82 个字节攒着没发（`notsent:82`），写到 0.6 秒时一共发了 28 个带数据的包（`data_segs_out:28`）。改过的内核同一时刻（mod-dflt.log 同一位置）在途 200 个包（`unacked:200`），已经发了 5774 个带数据的包。

延迟确认单独看，要靠 dack_hold 那一轮。server 在 3 秒内不 read，确认只能靠内核的定时器，base-dack_hold.log 里 pcap 统计的包长分布是：

```
# dack_hold 包长 200 字节的包有 16 个
# dack_hold 包长 610 字节的包有 10 个
# dack_hold 包长 1 字节的包有 1 个
# dack_hold 包长 602 字节的包有 1 个
# dack_hold 包长 97 字节的包有 1 个
```

和预计对一下。预计是这样几条：

改过的内核预计关掉自动合并以后接近 10000 个 1 字节的包、线上约 67 万字节，实际 10000 个、670000 字节，对上了；预计改过的 dflt、noac 和没改的 nodelay、nodelay_noac 结果相同，也对上了，包数、字节数完全一样。预计每个 1 字节的包线上 67 字节，对上了。

没改的内核，预计 noac 约 27 个包、quickack 约 50 个、线上约 1.2 万到 1.3 万字节。实际 noac 46、quickack 46，线上约 1.3 万字节。字节量对上了，包数对不上：noac 比预计多，quickack 和 noac 没有差别。预计的依据是"每个小包要等 40 毫秒的延迟确认"，实际没有看到这个等待：包数说明每包大约隔一个往返加一点处理时间（相邻间隔约 22 到 24 毫秒）。原因，从源码和 dack_hold 那一轮推出来：server 一直在 read 里等，每读完一点就触发一次确认（上面 `__tcp_cleanup_rbuf` 那一段），延迟确认的定时器基本没用上。dack_hold 那一轮让 server 不 read，结果是 29 个包，包长是 16 个 200 字节、10 个 610 字节，另有 3 个零散的。写入速度是每毫秒 10 字节，200 字节对应约 20 毫秒的写入量，610 字节对应约 61 毫秒，也就是一个往返加约 40 毫秒；16 这个数和上面 16 个当场确认的名额在数上对得上，没有逐个包核对。这两个时间是从包长算出来的，日志里只留了间隔的中位数，没有逐个包的间隔。"noac 的确认是 read 触发的"这一点，是读源码条件得出的，没有用探针确认那一轮里就是这个分支发的确认，所以只能说解释得通，没有直接计数。

预计 nodelay 那一轮（自动合并开着）每 10 毫秒放出一个包、约 100 个包。实际 10000 个包，`TcpExtTCPAutoCorking` 是 0，也就是自动合并在这套搭法里一次都没触发。可能的原因是：router 的 IP 入口对收到的包调 `skb_orphan`（`net/ipv4/ip_input.c:544`），包一进 router 就放掉了 client 一侧对 `sk_wmem_alloc` 的占用，所以前面的包"还没走完"这一条不成立。这是读源码得出的，没有用探针验证。事先预计包要等 netem 的 10 毫秒才释放，和实测不符。所以改过的内核 dflt 那一轮其实没有任何自动合并在起作用，它和 noac 的结果一样不奇怪；"自动合并在默认设置下压住了小包"这件事，这套搭法没有看到。

iw10 预计包数明显少于 10000，实际约 9200，只少不到一成，两个内核一样。ss 里写到一半时拥塞窗口已经涨到 369（base-iw10.log）和 357（mod-iw10.log），在途 200 个包，窗口卡住的时间很短，包数少于 10000 是拥塞窗口的作用，和 Nagle 无关。

有两处要读清楚。第一，为什么改过的内核上有三轮没变。nodelay、nodelay_noac、iw10 这三轮 client 都设了 TCP_NODELAY，`nonagle` 已经是 OFF，`tcp_nagle_check` 里的 `!nonagle` 为假，没改的内核上这个判断本来就返回"不用等"，补丁的提前 return 没有改变任何结果。这是按源码条件读出来的，包数、字节数两边也完全一致。第二，dack_hold 里纯确认只有 32 和 53 个：server 不 read，10000 个小包只靠延迟确认定时器回确认，所以很少；这是接收方的行为，和发送方的 Nagle 判断无关。没改的 32 与 29 个数据包对应；改过的为什么正好是 53，没有查。

所有实验里发包的都是正常的程序和正常的连接，没有自己造包、改包。没有测到的是：对方一直不回确认或者回得很慢（超过 40 毫秒）时，Nagle 把数据压多久；丢包时 Nagle 和重发怎么配合；真实网络上的数。这套搭法来回只有 20 毫秒，不能直接当成真实网络上的数。

### §15.5 不这样做，还能怎么做

| 做法 | 代价，或者违反哪条硬条件 | 谁这么做过 |
|---|---|---|
| 去掉合并：有数据就发（这次实验做的） | 违反 C5·路上容量没人报：量到的是带数据的包从 46 到 48 个变成 10000 个，线上字节从约 1.3 万变成 67 万，约 51 倍；1 字节的数据带 66 字节的头。得到的是每个包马上发出，相邻包间隔 0.10 毫秒，对比没改的约 22 到 24 毫秒 | 7.0 里设了 TCP_NODELAY 的程序就是这样，是它自己要的 |
| 应用自己攒：把几次小写并成一次 write，或者用 MSG_MORE、TCP_CORK | 应用要自己知道合并的时机，没做的程序会直接发小包；内核里没有保护，每个程序都得做对（C8·一台机器上很多程序）。这次实验没有跑这一项，没有量到数 | 没有核对过出处 |
| 按时间合并：每个小包最多等固定的一小段时间再发 | 要多一个定时器，空闲连接上每个包都白等那一段；固定的时间对不同链路不合适（C3·延迟不可预知）。这次实验没有跑这一项，没有量到数 | Tymnet 在 1960 年代末用的是限速加定时器，小包先压住 200 到 500 毫秒（第四篇 §15.1） |

7.0 选的是按确认合并（Minshall 的改法），再在它前面加一层自动合并。付出的代价有两个：一是小包要等上一个小包被确认，量到的是没改的内核里相邻包间隔约 22 到 24 毫秒，比来回 20 毫秒略大；二是遇到对方的延迟确认，两边会互相等，这一点第三篇 §14 的实验量过，这次 server 一直在 read，没有再现。

### §15.6 和硬条件对一下

| 硬条件 | 在这个零件上的意思 | 源码里对付它的是哪一处 |
|---|---|---|
| C5·路上容量没人报 | 路上每个包的成本没人告诉发送方，所以发送方自己限制同时在路上的小包 | `tcp_nagle_check` 里"有包在路上、最近的小包还没被确认就等"（`net/ipv4/tcp_output.c:2218`） |
| C3·延迟不可预知 | 来回多久不知道，等多久不能事先定 | 用确认当节拍，不用固定定时器（同上）；接收方的等待长度 `ato` 随到包间隔调整（`net/ipv4/tcp_input.c:1039`） |
| C1·发包带上指纹 | 确认也是包，每个都花一个包的成本 | 当场确认以外的，挂延迟确认定时器（`net/ipv4/tcp_input.c:6168`） |

这一节可以带走的做法：用"上一个小包的确认"当节拍，决定数据攒多久，不用事先定一个固定时间，等待的长短自动跟着往返时间走。它出现在这一节 `tcp_nagle_check` 的第三个条件里。另一条：两层互相叠着的合并机制，要分别开关才看得清各自的作用；这一节用 noac、nodelay、nodelay_noac 三轮把它们拆开，才看到自动合并其实没起作用。

问题：连接这一层只管小的一头，数据攒成大包以后，是一个包一个包交给网卡，还是一趟交给网卡一大块？这是 §16 网卡一侧的合并和拆分的事。
