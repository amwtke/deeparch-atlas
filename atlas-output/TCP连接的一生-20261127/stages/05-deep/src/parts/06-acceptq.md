## §10 握手时排队的两个地方

先说结论：一个正在监听的 socket 在握手期间有两个排队的地方，一个放握到一半的，一个放握完了、等程序 accept 的，两处的上限都是 listen 时给的那个数。这次改掉第二处的判断：在另建的网络命名空间里，等 accept 的队列永远不算满。listen 给 8、程序一直不 accept、client 每 25 毫秒发 8 条连接时，没改的内核里队列停在 9，client 一侧只有 16 条连上；改过的内核里 20000 条全部进了队列。对上的是 C8·一台机器上很多程序。

### §10.1 它在源码里是什么

程序调 listen 以后，内核替它做三次握手。握手分两段：对方的 SYN 到了，先记一条握到一半的记录（request_sock），回 SYN-ACK；对方最后的 ACK 到了，才建出完整的连接，挂进一条队列，等程序来 accept。因为 C7·进程不一定在场，握手不能等程序，所以内核要有地方存这些还没人接手的东西；因为 C8·一台机器上很多程序，这个地方不能没有上限，否则一个不 accept 的程序就能让内核替它收下任意多条连接。所以有了两个队列，各有一个上限，都取自 listen 的第二个参数。§3.3 步骤 5、步骤 7 讲过这两步，这里只看它们在 7.0 里长什么样。

| 结构体 | 字段 | 文件和行号 | 是什么 |
|---|---|---|---|
| `struct sock`（监听 socket） | `sk_ack_backlog` | `include/net/sock.h:538` | 握完了、还在等 accept 的连接数；`ss -l` 的 Recv-Q 显示的就是它 |
| `struct sock` | `sk_max_ack_backlog` | `include/net/sock.h:539` | listen 传进来的数，先被 somaxconn 截一刀（`net/socket.c:1923`，somaxconn 初值 4096，`net/core/net_namespace.c:391`），在 `net/ipv4/af_inet.c:207` 存下；`ss -l` 的 Send-Q；两个队列的上限都用它 |
| `struct inet_connection_sock` | `icsk_accept_queue` | `include/net/inet_connection_sock.h:85` | 监听 socket 的握手队列，类型是 `request_sock_queue` |
| `struct request_sock_queue` | `qlen` | `include/net/request_sock.h:182` | 握到一半的记录个数 |
| `struct request_sock_queue` | `rskq_accept_head`、`rskq_accept_tail` | `include/net/request_sock.h:185`、`include/net/request_sock.h:186` | 握完了等 accept 的那条链的头和尾，先进先出 |
| `struct request_sock` | `dl_next`、`sk` | `net/ipv4/inet_connection_sock.c:1393`、`net/ipv4/inet_connection_sock.c:1394` | 链上每个节点还是一个 request_sock：`sk` 指向握完手新建的连接记录，`dl_next` 指向链上的下一个 |
| `struct netns_ipv4` | `sysctl_tcp_syncookies`、`sysctl_max_syn_backlog`（可调项） | `net/ipv4/tcp_ipv4.c:3525`、`net/ipv4/tcp_ipv4.c:3503` | 前者初值 1：握到一半的队列满了，就不再记录，改发带校验信息的 SYN-ACK（syncookie）；后者是关掉 syncookie 时的第二道线，这台虚拟机上读到 256（来自 base-paced.log） |

两个队列在同一个结构体里，上限是同一个数；可是它们的计数放在两个地方：握到一半的记录数在 `qlen`，握完的连接数在监听 socket 自己的 `sk_ack_backlog`，链本身没有计数字段。

源码 `include/net/request_sock.h:177-190`：

```c
struct request_sock_queue {
	spinlock_t		rskq_lock;
	u8			rskq_defer_accept;
	u8			synflood_warned;

	atomic_t		qlen;
	atomic_t		young;

	struct request_sock	*rskq_accept_head;
	struct request_sock	*rskq_accept_tail;
	struct fastopen_queue	fastopenq;  /* Check max_qlen != 0 to determine
					     * if TFO is enabled.
					     */
};
```

两处的判断都写成"大于"，不是"大于等于"，所以 listen 给 8 时各能放 9 个；源码里在它上面特意写了一段注释，说不要改成大于等于（`include/net/sock.h:1093`）。

源码 `include/net/sock.h:1097-1100`：

```c
static inline bool sk_acceptq_is_full(const struct sock *sk)
{
	return READ_ONCE(sk->sk_ack_backlog) > READ_ONCE(sk->sk_max_ack_backlog);
}
```

握到一半的那个队列的判断在 `include/net/inet_connection_sock.h:291` 的 `inet_csk_reqsk_queue_is_full`，比较的是 `qlen` 和同一个 `sk_max_ack_backlog`，同样是大于（`include/net/inet_connection_sock.h:293`）。

![§10 源码里的这条路](pics/05-06-acceptq-path.svg)

图的上半是 SYN 和最后一个 ACK 在软中断里走的路，红色标出被改的三处判断；下半是程序 accept 把连接从链头取走的路。

### §10.2 顺着一条路读下来

先给调用链。包是软中断收的（§8 会讲），程序不在场；程序 accept 的方向在链后面说。还有一处被改的判断在 BPF 辅助函数 `tcp_get_syncookie_mss` 里，不在这条链上，§10.3 讲。

```
tcp_v4_rcv                                net/ipv4/tcp_ipv4.c:2147
  tcp_v4_do_rcv                           net/ipv4/tcp_ipv4.c:1859        （目的地是监听 socket）
    tcp_rcv_state_process                 net/ipv4/tcp_input.c:7170       （收到 SYN）
      tcp_v4_conn_request                 net/ipv4/tcp_ipv4.c:1682
        tcp_conn_request                  net/ipv4/tcp_input.c:7640       （被改的判断，在 7679）
    tcp_v4_cookie_check                   net/ipv4/tcp_ipv4.c:1823        （收到 ACK，没有记录，走 syncookie）
      cookie_v4_check                     net/ipv4/syncookies.c:405
        tcp_get_cookie_sock               net/ipv4/syncookies.c:197
  tcp_check_req                           net/ipv4/tcp_minisocks.c:690    （收到 ACK，有记录）
    tcp_v4_syn_recv_sock                  net/ipv4/tcp_ipv4.c:1702        （被改的判断，在 1722；syncookie 路径也到这里）
    inet_csk_complete_hashdance           net/ipv4/inet_connection_sock.c:1407
      inet_csk_reqsk_queue_add            net/ipv4/inet_connection_sock.c:1382
```

先看 SYN 进来。`tcp_conn_request` 先判握到一半的队列，再判等 accept 的链：

源码 `net/ipv4/tcp_input.c:7661-7682`：

```c
	isn = __this_cpu_read(tcp_tw_isn);
	if (isn) {
		/* TW buckets are converted to open requests without
		 * limitations, they conserve resources and peer is
		 * evidently real one.
		 */
		__this_cpu_write(tcp_tw_isn, 0);
	} else {
		syncookies = READ_ONCE(net->ipv4.sysctl_tcp_syncookies);

		if (syncookies == 2 || inet_csk_reqsk_queue_is_full(sk)) {
			want_cookie = tcp_syn_flood_action(sk,
							   rsk_ops->slab_name);
			if (!want_cookie)
				goto drop;
		}
	}

	if (sk_acceptq_is_full(sk)) {
		NET_INC_STATS(sock_net(sk), LINUX_MIB_LISTENOVERFLOWS);
		goto drop;
	}
```

第一段（7661 到 7678）处理握到一半的队列：它满了，开着 syncookie 就改发带校验信息的 SYN-ACK，不占记录；没开就直接丢这个 SYN，同时计一次 `TCPReqQFullDrop`（`net/ipv4/tcp_input.c:7562`）。第二段（7679 到 7682）处理等 accept 的链：满了就计一次 `ListenOverflows`，丢这个 SYN，不管 syncookie 开没开。丢掉以后不回 RST，client 隔一会儿会重发 SYN；文档对默认行为的说明是，突发造成的溢出，连接以后会自己恢复（`Documentation/networking/ip-sysctl.rst:338`）。

最后一个 ACK 到了，建连接的函数里再判一次：

源码 `net/ipv4/tcp_ipv4.c:1722-1723`：

```c
	if (sk_acceptq_is_full(sk))
		goto exit_overflow;
```

这里要再判一次，是因为 SYN 到最后一个 ACK 之间隔着一个来回，别的连接可能已经把链填满了：SYN 到的时候判过没满，不等于 ACK 到的时候还没满。满了就跳到函数末尾的 `exit_overflow`（`net/ipv4/tcp_ipv4.c:1808`），计一次 `ListenOverflows`，再经 `tcp_listendrop` 计一次 `ListenDrops`，返回空指针，一条连接也不建。调它的 `tcp_check_req` 拿到空指针（`net/ipv4/tcp_minisocks.c:929`），跳到下面这一段：

源码 `net/ipv4/tcp_minisocks.c:947-955`：

```c
listen_overflow:
	SKB_DR_SET(*drop_reason, TCP_LISTEN_OVERFLOW);
	if (sk != req->rsk_listener)
		__NET_INC_STATS(sock_net(sk), LINUX_MIB_TCPMIGRATEREQFAILURE);

	if (!READ_ONCE(sock_net(sk)->ipv4.sysctl_tcp_abort_on_overflow)) {
		inet_rsk(req)->acked = 1;
		return NULL;
	}
```

可调项 `tcp_abort_on_overflow` 默认是 0，走进这个 if：只把那条握到一半的记录标成 `acked`，返回空指针，这个 ACK 就被悄悄丢掉，不回任何包。记录还留在连接表里，靠自带的重发定时器（`net/ipv4/inet_connection_sock.c:1027` 起的 `reqsk_timer_handler`）继续重发 SYN-ACK。这时 client 早已收到 SYN-ACK，认为连接已经建立，server 一侧却没有这条连接：两端对状态的看法不一致，这是 C6·两端只能靠包对齐状态 在这里最直接的样子。可调项设成 1 时不进这个 if，往下走到发 RST 的那一段（第 957 行起）。

两道判断都过了，连接才挂进链（函数是 `inet_csk_reqsk_queue_add`，`net/ipv4/inet_connection_sock.c:1382`）：

源码 `net/ipv4/inet_connection_sock.c:1388-1402`：

```c
	spin_lock(&queue->rskq_lock);
	if (unlikely(sk->sk_state != TCP_LISTEN)) {
		inet_child_forget(sk, req, child);
		child = NULL;
	} else {
		req->sk = child;
		req->dl_next = NULL;
		if (queue->rskq_accept_head == NULL)
			WRITE_ONCE(queue->rskq_accept_head, req);
		else
			queue->rskq_accept_tail->dl_next = req;
		queue->rskq_accept_tail = req;
		sk_acceptq_added(sk);
	}
	spin_unlock(&queue->rskq_lock);
```

先拿 `rskq_lock`（自旋锁：拿不到就原地空转着等的锁，只用来保护很短的几条指令）；监听 socket 已经不在 LISTEN 状态，就把新连接扔掉；否则把新连接记在 request_sock 的 `sk` 字段里，把这个 request_sock 接在链尾，监听 socket 的 `sk_ack_backlog` 加 1（`net/ipv4/inet_connection_sock.c:1400`）。这个函数里没有任何上限判断：上限只靠它之前那两处 `sk_acceptq_is_full`。

程序 accept 时的方向相反：`inet_csk_accept` 调 `reqsk_queue_remove`（`include/net/request_sock.h:200`），拿同一把锁，从链头摘一个，把 `sk_ack_backlog` 减 1，所以 accept 取走的是最早握完的那条。链是空的时，`inet_csk_accept` 对非阻塞的 socket 直接返回 -EAGAIN，对阻塞的就睡下等；§3.3 步骤 8 里读过程序 accept 返回的那一步。

### §10.3 改的那一处

补丁一共三处，下面贴在一起，每一处各管一个时刻，贴完逐个说。

改的是这三处 `sk_acceptq_is_full` 调用：在不是初始网络命名空间的监听 socket 上，永远当作没满。

```diff
--- a/net/ipv4/tcp_input.c
+++ b/net/ipv4/tcp_input.c
@@ -7624,7 +7624,8 @@
 	if (!tcp_syn_flood_action(sk, rsk_ops->slab_name))
 		return 0;
 
-	if (sk_acceptq_is_full(sk)) {
+	/* tcp-lab 06: 在非初始网络命名空间里，永远不把等 accept 的队列当成满的 */
+	if (sk_acceptq_is_full(sk) && net_eq(sock_net(sk), &init_net)) {
 		NET_INC_STATS(sock_net(sk), LINUX_MIB_LISTENOVERFLOWS);
 		return 0;
 	}
@@ -7676,7 +7677,8 @@
 		}
 	}
 
-	if (sk_acceptq_is_full(sk)) {
+	/* tcp-lab 06: 在非初始网络命名空间里，永远不把等 accept 的队列当成满的 */
+	if (sk_acceptq_is_full(sk) && net_eq(net, &init_net)) {
 		NET_INC_STATS(sock_net(sk), LINUX_MIB_LISTENOVERFLOWS);
 		goto drop;
 	}
--- a/net/ipv4/tcp_ipv4.c
+++ b/net/ipv4/tcp_ipv4.c
@@ -1719,7 +1719,8 @@
 #endif
 	struct ip_options_rcu *inet_opt;
 
-	if (sk_acceptq_is_full(sk))
+	/* tcp-lab 06: 在非初始网络命名空间里，永远不把等 accept 的队列当成满的 */
+	if (sk_acceptq_is_full(sk) && net_eq(sock_net(sk), &init_net))
 		goto exit_overflow;
 
 	newsk = tcp_create_openreq_child(sk, req, skb);
```

三处各管一个时刻：第一处在 `tcp_get_syncookie_mss`（`net/ipv4/tcp_input.c:7627`），是 BPF 辅助函数 `tcp_v4_get_syncookie`（`net/ipv4/tcp_ipv4.c:1834`）生成 cookie 之前的判断，实验里没有跑 BPF 程序，这一处没有被走到过，为了三处一致一起改；第二处是 SYN 到的时候（`net/ipv4/tcp_input.c:7679`）；第三处是最后一个 ACK 到的时候（`net/ipv4/tcp_ipv4.c:1722`），带 cookie 的 ACK 建连接也经过这里。第二处函数里已经有局部变量 `net`，所以写 `net_eq(net, &init_net)`，另两处写 `net_eq(sock_net(sk), &init_net)`，意思相同。

为什么改这三处就够：在 7.0 这份源码的 `net` 和 `include` 里，`sk_acceptq_is_full` 一共只有这三处调用，再没有别处（另外只有 `include/net/sock.h:1097` 的定义）；链本身没有别的计数上限，`inet_csk_reqsk_queue_add` 只是接链、加 1。同一件事别处还有没有把关：握到一半的队列那道判断（`net/ipv4/tcp_input.c:7671`、`net/ipv4/tcp_input.c:7621`）留着没动，这样实验能看到"只去掉一个，另一个还在"；关掉 syncookie 时还有一条按 `tcp_max_syn_backlog` 丢 SYN 的规则（`net/ipv4/tcp_input.c:7726` 起），它要握到一半的记录超过 256 减 64 才触发，listen 给 8 时握到一半的记录最多 9 条（从上面的判断推的），用不上；`reqsk_timer_handler` 里按 `sk_max_ack_backlog` 清理旧记录（`net/ipv4/inet_connection_sock.c:1084`）用的是 `qlen`，不受这次改动影响。IPv6 的建连接函数有没有自己的判断，这份源码树里没有 `net/ipv6`，没有查；补丁没有覆盖 IPv6，实验只用 IPv4。

补丁里"只在不是初始网络命名空间的监听 socket 上生效"这一句，是因为实验用另建的网络命名空间当 client、router、server 三台机器（网络命名空间：一台机器里互相隔开的几套网络，各有各的网卡、路由和连接表），虚拟机自己的 ssh 在初始命名空间里，监听 ssh 的 sshd 不能因为这个改动失去上限。代价是命名空间里所有监听 socket 都没有上限，包括 server 一侧的；这次实验里 server 只有一个监听 socket。

没有上限以后会不会让内核出别的问题，没有从源码里逐项核：`sk_ack_backlog` 是 32 位无符号整数，20000 远没到头；关掉监听 socket 时 `inet_csk_listen_stop`（`net/ipv4/inet_connection_sock.c:1456`）要把链上的连接逐个销毁，这个函数里有没有让出 CPU 的调用没有读完。实验里每一步都先让 `acq_listen` 把队列 accept 取空、再收尾，所以"关闭监听 socket 时链上还排着两万条"这种情况没有试过；日志里没有看到卡死的迹象，没有单独核对内核日志。

### §10.4 两种内核各跑一遍

搭法：三个命名空间 client（10.0.1.2）、router、server（10.0.2.2），两段虚拟网线。router 的两个出口各加 5 毫秒延迟，没加丢包，没限速。SYN 去程只经过 router 通往 server 的那个出口，SYN-ACK 回程只经过通往 client 的那个出口，所以一个来回约 10 毫秒；日志里第一条连接建成的时间是 0.010 到 0.015 秒（各日志汇总里的 `first_ok_s`），和这个数一致。server 上的 `acq_listen` 做 `listen(fd, 8)`，之后一直不 accept。client 上的 `acq_conn` 用非阻塞的 connect 发起 20000 条连接，建成的都不关。client 的临时端口范围是 32768 到 60999（来自日志里的 `ip_local_port_range`），够 20000 条用。

一共三个步骤，每步重搭网络，区别只有三个参数：paced 关 syncookie，每 25 毫秒发 8 个 connect，最多等 100 秒；burst-cookie 开 syncookie（系统默认），每轮 500 个、不等、尽快发，最多等 30 秒；burst-nocookie 关 syncookie，发法同 burst-cookie，最多等 30 秒。

paced 的 25 毫秒是这么定的：SYN 发出后，最后的 ACK 要走去程、回程、再去程三段，约 15 毫秒到达 server；25 毫秒比这长，所以每一轮到的时候上一轮已经握完，握到一半的队列不会成为限制，只剩等 accept 的链在限制。另外两步一口气发，两个队列都会被冲到。

步骤：

1. 搭好三个命名空间，设 server 的 syncookie，起 `acq_listen`，用 `ss -ltn` 看到 Recv-Q 0、Send-Q 8。
2. 起 `acq_conn`，按上面的节奏发 20000 条，全部有结果就提前结束，否则等到时间；再等 2 秒让在路上的包落地。
3. 量：`ss -ltn` 的 Recv-Q 和 Send-Q、server 一侧各状态的连接数、`nstat` 里的 ListenOverflows、ListenDrops、TCPReqQFullDrop、SyncookiesSent、SyncookiesRecv，`/proc/slabinfo` 里 TCP 和 request_sock_TCP 的活跃对象数，整机的 MemAvailable。
4. 给 `acq_listen` 发信号，让它一次 accept 到队列空，数取走多少、用多久。两种内核各把这三步完整跑两遍，同一版脚本。

![§10 实验：不 accept 的 server 能收下多少连接](pics/05-06-acceptq-exp.svg)

图的上半画三台机器和连线，下半把三个步骤各画一条，每条里没改的内核和改过的内核上下对着，队列长度和 client 连上的条数标在图上。

结果（没改的内核是 7.0.0-lab00，改过的是 7.0.0-lab06；两遍的数用"，"隔开，先第一遍后第二遍；监听的 backlog 是 8，client 一共发起 20000 条）：

| 量 | 没改的 7.0.0-lab00 | 改过的 7.0.0-lab06 |
|---|---|---|
| paced：等 accept 队列长度 / 上限（Recv-Q / Send-Q） | 9 / 8，9 / 8 | 20000 / 8，20000 / 8 |
| paced：client 一侧连上的条数 | 16，16 | 20000，20000 |
| paced：client 发完用时（秒） | 100.023（到时间停，还有 19984 条没有结果），100.093 | 62.490，62.497 |
| paced：accept 一次取走 | 9，9 | 20000，20000 |
| paced：ListenOverflows（等于 ListenDrops） | 210889，210881 | 0，0 |
| paced：client 重发 SYN 的次数（TCPSynRetrans） | 190872，190864 | 0，0 |
| paced：slab 里 TCP 对象增加数（client、server 两边合计） | 19848，19836 | 39840，39852 |
| paced：slab 里 request_sock_TCP 活跃对象（建完时） | 84，56 | 20048，20048 |
| paced：整机 MemAvailable 变化（kB，两遍差一成多，只看量级） | -95040，-93652 | -134800，-116300 |
| burst-cookie：client 连上的条数 | 993，1952 | 20000，20000 |
| burst-cookie：等 accept 队列长度 | 9，9 | 19120，18693 |
| burst-cookie：SyncookiesSent / SyncookiesRecv | 984 / 984，1943 / 1026 | 18587 / 17702，18817 / 17510 |
| burst-cookie：ListenOverflows | 123690，110763 | 0，0 |
| burst-cookie：client 发完用时（秒，量级） | 30.081（到时间停），30.098 | 2.714，1.909 |
| burst-nocookie：client 连上的条数 | 13，9 | 942，833 |
| burst-nocookie：等 accept 队列长度 | 9，9 | 942，833 |
| burst-nocookie：TCPReqQFullDrop | 1670，601 | 114084，109934 |
| burst-nocookie：ListenOverflows | 118703，104653 | 0，0 |

burst 两步里的条数和计数两遍相差一成到几倍，取决于 client 发包多快、router 的延迟队列丢多少包、两台实验机有没有同时抢 CPU，只看量级。paced 里的 9、16、20000 两遍相同。

最能说明问题的原始行，来自 base-paced.log（没改的，建完 100 秒以后）：

```
LISTEN 9      8            0.0.0.0:9000      0.0.0.0:*
TcpExtListenOverflows           210889             0.0
```

和 mod-paced.log（改过的，62.5 秒发完以后）：

```
LISTEN 20000  8            0.0.0.0:9000      0.0.0.0:*
TcpExtListenOverflows           0                  0.0
request_sock_TCP   20048  20064    328   24    2 : tunables    0    0    0 : slabdata    836    836      0
```

和预计对一下。预计是：没改的内核里队列是 9（listen 给 8，判断用大于，所以 8 加 1）；paced 里 client 一侧连上 16 条，算法是第 1 轮 8 个都过，握完链长 8，第 2 轮的 8 个 SYN 到的时候 8 大于 8 不成立，也都过，各自收到 SYN-ACK；第 2 轮最后的 ACK 到时，第一个把链撑到 9，其余 7 个在 `tcp_v4_syn_recv_sock` 被判满、悄悄丢掉；第 3 轮起 SYN 在 `tcp_conn_request` 就被丢。改过的内核里 paced 发完 20000 条约需 20000 除以 8 乘 25 毫秒等于 62.5 秒，队列 20000，取走 20000；burst-cookie 里最后的 ACK 都能建出连接，队列 20000；burst-nocookie 里只剩握到一半的队列限制，建成几百到一两千条。实际对上的：没改的三个步骤队列都是 9，取走 9；paced 里 client 连上 16，server 一侧 9，两遍一样；改过的 paced 全部建成、队列 20000、取走 20000，两个判满的计数都是 0；发完用时 62.490 和 62.497 秒，比预计的 62.5 小 10 毫秒以内，原因没有查，可能是脚本里定时用累加的时间点、第一轮不等；burst-nocookie 建成 942 和 833 条，在预计范围里，ListenOverflows 是 0，被丢的 SYN 全记在 TCPReqQFullDrop 上（改过的内核 ListenDrops 和它相等，没改的 ListenDrops 等于 ListenOverflows 加 TCPReqQFullDrop，两遍都是）。burst-cookie 里 SyncookiesRecv 大于 0（17702 和 17510），说明带 cookie 的 ACK 在改过的内核里能建出连接，补丁对 cookie 这条路也生效。

对不上或者没有查清的有三处，另有内存的两点。第一，来回时间不是 20 毫秒。每个出口加 5 毫秒，容易算成一个来回 20 毫秒；实际 SYN 去程和 SYN-ACK 回程各只经过一个出口，来回约 10 毫秒（见上面第一条连接建成的时间）。25 毫秒的间隔仍然比握手需要的 15 毫秒长，paced 的算法不受影响；16 这个数两遍都对上了。

第二，改过的 burst-cookie 里 client 一侧 20000 条都认为连上了，server 一侧的队列只有 19120 和 18693 条，比预计的 20000 少 880 和 1307 条。SyncookiesSent 比 SyncookiesRecv 多 885 和 1307，和少掉的条数接近。同一步里 router 通往 server 的那个延迟队列丢了 2585 和 2628 个包（日志里 `tc -s qdisc` 的 dropped，limit 是 1000，被每轮 500 个的突发挤满）。这是一个推断，没有逐条抓包证实：一部分最后的 ACK 在这个队列里被丢，带 cookie 的 SYN-ACK 在 server 一侧没有记录，server 不会重发，client 又不发数据，这条连接就只存在于 client 一侧。这是延迟队列的缓冲限制造成的，不是补丁造成的；没改的内核里同一步，这个队列也丢了包（第一遍 1307 个，第二遍 10326 个）。

第三，没改的 paced 里 server 一侧 SYN-RECV 的条数，按上面的算法预计是 7，实际两遍都是 0。这 7 条记录去了哪里，没有查清；`reqsk_timer_handler` 的后半段（重发次数用完以后什么时候清掉记录）没有读完。client 连上 16 而 server 一侧只有 9，差的 7 条是"client 以为连上、server 没有"，这是从算法和数字推出来的，没有抓包逐条验证。没改的 burst-nocookie 第一遍收尾时 server 一侧有 4 条 SYN-RECV，第二遍是 0，client 连上 13 对 9，差别没有查。

内存的两点。slab 里 TCP 对象增加数是个稳定的数：改过的 paced 里 39840 和 39852，client 和 server 各约 2 万个；没改的 paced 里 19848 和 19836，是 client 一侧 20000 条 SYN-SENT 的连接各占一个对象。每条排在链上的连接在 server 一侧占一个 2368 字节的 TCP 对象，加一个 328 字节的 request_sock_TCP 对象，合起来 2696 字节；整机多占了多少没有单独量（MemAvailable 少了 116 到 135 MB 是 client 和 server 两边合计，还含别的小分配），不能除出一个确定的每条连接的数。`/proc/net/sockstat` 里的 TCP mem 也不能用来量这个：没改的 paced 是 19712 页和 19200 页，改过的是 256 页和 515 页，推测没改的那个数是 client 一侧 2 万个排着的 SYN 包，没有直接验证。

### §10.5 不这样做，还能怎么做

| 做法 | 代价，或者违反哪条硬条件 | 谁这么做过 |
|---|---|---|
| 把等 accept 的上限去掉（这次实验做的） | 违反 C8·一台机器上很多程序：一个不 accept 的程序让内核替它收下了 20000 条连接，server 一侧每条占 2368 加 328 字节，整机 MemAvailable 少了约 116 到 135 MB（client、server 两边合计）；也违反 C7·进程不一定在场的另一半：程序不在场时内核替它收多少，必须有个有限的数。一次 accept 取空 20000 条用了 96.0 毫秒和 132.3 毫秒（量级约 0.1 秒） | 没有核对过出处 |
| 满了不悄悄丢，回 RST：可调项 `tcp_abort_on_overflow` 设成 1（`net/ipv4/tcp_minisocks.c:952` 判断它） | client 马上得到连接被重置，不再重试，突发时丢连接；文档说开了会伤到 client（`Documentation/networking/ip-sysctl.rst:338`）。好处是不再让 client 以为连上了（C6·两端只能靠包对齐状态）。这次实验没有跑这一项，没有量到数 | 7.0 自带的开关，默认关；哪些部署打开了，没有核对过出处 |
| 握完手也先不建连接，等对方的第一个数据包再建：socket 选项 `TCP_DEFER_ACCEPT`（`net/ipv4/tcp_minisocks.c:914`） | 只对 client 先开口的协议有用；server 先说话的协议，client 不发数据就一直等不到。这是从源码推的，这次实验没有跑，没有量到数。没建连接的那段时间只占 request_sock 大小（文档写约 304 字节，`Documentation/networking/ip-sysctl.rst:631`） | 7.0 里现成的选项，哪些程序设它，没有核对过出处 |

7.0 选的是：保留上限，满了就丢 SYN 或者丢最后的 ACK，不回 RST，让 client 靠重发 SYN 补上。付出的两个代价是：client 可能认为已经连上而 server 没有这条连接（没改的 paced 里 16 对 9），以及 client 一直重发 SYN（没改的 paced 里 100 秒重发了约 19 万次，两遍 190872 和 190864）。这次实验量到的是没改的内核上队列停在 9，client 在 100 秒里没有建成剩下的 19984 条。

### §10.6 和硬条件对一下

| 硬条件 | 在这个零件上的意思 | 源码里对付它的是哪一处 |
|---|---|---|
| C8·一台机器上很多程序 | 内核替一个监听 socket 收下多少还没人接的连接，必须有个有限的数，否则一个慢程序能吃掉整台机器的内存 | `sk_acceptq_is_full` 的上限判断（`include/net/sock.h:1097`），三处调用（`net/ipv4/tcp_input.c:7679`、`net/ipv4/tcp_ipv4.c:1722`、`net/ipv4/tcp_input.c:7627`） |
| C7·进程不一定在场 | 三次握手由内核代办，程序可以慢、忙或者不在，所以要有一个放"握完了没人接"的地方，满了还要让对方知道 | 握完的链 `rskq_accept_head`、`rskq_accept_tail`（`include/net/request_sock.h:185`、`include/net/request_sock.h:186`）；满了丢包让对方重发（`net/ipv4/tcp_input.c:7681`） |
| C6·两端只能靠包对齐状态 | client 收到 SYN-ACK 就认为连上了，最后的 ACK 被丢时 server 没有这条连接，两端对不上 | `tcp_check_req` 里 `acked` 标志和返回空指针（`net/ipv4/tcp_minisocks.c:953`）；没改的 paced 里 client 连上 16、server 一侧 9，差的 7 条是推断，没有逐条验证 |

这一节可以带走的做法：把"收下"和"交给应用"分成两道，各自有上限，上限满了就丢弃并计数，让发起方过一会儿重试，而不是回一个错误。它出现在这一节的两个队列上：握到一半的记录有一个上限，满了关着 syncookie 就丢 SYN，开着就改发 cookie；握完的连接有一个上限，满了就丢包重发；默认没有哪一道是回 RST。第二条：在真正放进去的那一刻再判一次上限，不能只在入口判一次。它出现在这一节的 `tcp_v4_syn_recv_sock`：SYN 到的时候判过没满，到最后一个 ACK 建连接时队列可能已经被别的连接填满，所以放进链之前再判一次；放进链的函数自己不判，上限完全靠这两次判断。

问题：client 以为连上了、发出去的数据却没有回音，或者 SYN-ACK、ACK 在路上丢了，发送方是怎么知道包丢了、什么时候重发的？这是 §11 重发的两条路。
