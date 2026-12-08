## §5 两个对象：socket 和连接记录

先说结论：程序手里的 fd 通到 socket，socket 再通到连接记录；close 只收回前两样，连接记录由内核留下，替走了的程序把没发完的数据发完。这次改掉 close 里的一个判断：在另建的网络命名空间里，每次 close 都当场丢掉连接记录并发 RST。没改的内核里 server 最后读满 2097152 字节；改过的内核里只读到 14480 字节，然后读到连接被重置。对上的是 C7·进程不一定在场。

### §5.1 它在源码里是什么

程序 close 一个 TCP 的 fd 以后，内核里有三个对象的寿命不一样：file（打开了一个东西这件事）和 socket（这个东西是哪种协议）跟着 fd 走，连接记录（sock，TCP 的是 tcp_sock）记着这条连接的全部状态，比 fd 活得久。这样分的原因，是 C7·进程不一定在场：程序可以先走，没发完的数据和没握完的结束包还得有一份记录继续管。第四篇 §5 讲了这条链是怎么一节一节接起来的，这里只看 7.0 里它长什么样。

| 结构体 | 字段 | 文件和行号 | 是什么 |
|---|---|---|---|
| `struct file` | `f_op` | `include/linux/fs.h:1262` | 这个 file 的操作表；socket 的 file 指向的那一份里，`release` 是 `sock_close`（`net/socket.c:167`） |
| `struct file` | `private_data` | `include/linux/fs.h:1264` | 对 socket 的 file，存的是 socket 的地址（`net/socket.c:493` 写入） |
| `struct socket` | `file`、`sk` | `include/linux/net.h:123`、`include/linux/net.h:124` | 一个指回 file，一个指向连接记录 |
| `struct socket` | `ops` | `include/linux/net.h:125` | 协议族的操作表；TCP 用的那份里，`release` 是 `inet_release`（`net/ipv4/af_inet.c:1069`） |
| `struct sock` | `sk_socket` | `include/net/sock.h:455` | 指回 socket；连接记录变成孤儿时被清空 |
| `struct sock` | `sk_wq` | `include/net/sock.h:442` | 叫醒睡在这条连接上的程序用的等待队列；变成孤儿时被清空 |
| `struct sock_common` | `skc_refcnt` | `include/net/sock.h:225` | 引用计数，有几处还在用这份记录；初值为 1（`net/core/sock.c:3762`） |
| `struct sock_common` | `skc_state` | `include/net/sock.h:173` | 连接状态：ESTABLISHED、FIN_WAIT1 这些 |
| `struct sock` | `sk_receive_queue`、`sk_write_queue`、`tcp_rtx_queue` | `include/net/sock.h:406`、`include/net/sock.h:486`、`include/net/sock.h:484` | 接收队列；还没发出去的发送队列；发出去等确认的重发队列 |
| `struct tcp_sock` | `write_seq`、`snd_nxt`、`snd_una` | `include/linux/tcp.h:269`、`include/linux/tcp.h:304`、`include/linux/tcp.h:305` | 程序写到的末尾；下一个要发的编号；第一个没被确认的编号。tcp_sock 的第一个成员是 inet_connection_sock，再往里是 inet_sock，最里面是 sock，所以同一块内存的起始地址同时是这四层的地址（`include/linux/tcp.h:203`） |

socket 的定义很短，两个指针就是上面说的两条路：

源码 `include/linux/net.h:116-128`：

```c
struct socket {
	socket_state		state;

	short			type;

	unsigned long		flags;

	struct file		*file;
	struct sock		*sk;
	const struct proto_ops	*ops; /* Might change with IPV6_ADDRFORM or MPTCP. */

	struct socket_wq	wq;
};
```

![§5 源码里的这条路](pics/05-01-objects-path.svg)

图的上半是 close 从程序走到连接记录的路，下半是连接记录在 close 以后能走的两个去处，红色标出的是这次改的判断。

### §5.2 顺着一条路读下来

先给调用链。close 系统调用从 fd 找到 file，拿掉 fd 数组里的那一格，file 的引用走完以后调 file 操作表里的 `release`（这一段在 VFS 里，不在这次读的源码范围内，这里一句带过）。从 `sock_close` 开始是网络的部分：

```
sock_close                    net/socket.c:1453
  __sock_release              net/socket.c:653
    inet_release              net/ipv4/af_inet.c:419
      tcp_close               net/ipv4/tcp.c:3347
        __tcp_close           net/ipv4/tcp.c:3175
          tcp_disconnect      net/ipv4/tcp.c:3400    （被改的判断走到这里）
          sock_orphan         include/net/sock.h:2123 （正常路径走到这里）
          inet_csk_destroy_sock  net/ipv4/inet_connection_sock.c:1259
```

第一站，`__sock_release`（`net/socket.c:662`）先调协议族的 `release`，返回后在下一行把 socket 指向连接记录的那个指针清成空（`net/socket.c:663`；协议族的 `release` 里已经清过一次，见下面摘录的最后一行）。从这一行起，socket 这一头就和连接记录断开了：socket 随 file 一起释放，连接记录靠自己的引用计数继续活着。

第二站，`inet_release` 决定 close 要不要等：

源码 `net/ipv4/af_inet.c:439-444`：

```c
		timeout = 0;
		if (sock_flag(sk, SOCK_LINGER) &&
		    !(current->flags & PF_EXITING))
			timeout = sk->sk_lingertime;
		sk->sk_prot->close(sk, timeout);
		sock->sk = NULL;
```

因为 C7·进程不一定在场，close 默认不等：`timeout` 先置 0，只有程序设了 SO_LINGER（让 close 等一等的选项）、而且进程不是正在退出时，才取程序设的时间。这个值只决定后面要不要等发送队列排空；7.0 默认不等，close 马上返回，没发完的由连接记录接着发。

第三站，`__tcp_close` 里按顺序判断这次 close 该怎么收尾：

源码 `net/ipv4/tcp.c:3219-3229`：

```c
	} else if (data_was_unread) {
		/* Unread data was tossed, zap the connection. */
		NET_INC_STATS(sock_net(sk), LINUX_MIB_TCPABORTONCLOSE);
		tcp_set_state(sk, TCP_CLOSE);
		tcp_send_active_reset(sk, sk->sk_allocation,
				      SK_RST_REASON_TCP_ABORT_ON_CLOSE);
	} else if (sock_flag(sk, SOCK_LINGER) && !sk->sk_lingertime) {
		/* Check zero linger _after_ checking for unread data. */
		sk->sk_prot->disconnect(sk, 0);
		NET_INC_STATS(sock_net(sk), LINUX_MIB_TCPABORTONDATA);
	} else if (tcp_close_state(sk)) {
```

读队列里还有程序没读走的数据，就发 RST（因为数据丢了，注释里引了 RFC 2525 第 2.17 节）；其次，程序设了 SO_LINGER 且时间为 0，就当场断开；其余情况走最后一个分支，发 FIN。这次改的是第二个分支的条件。

第四站，不管走了哪个分支，都要把连接记录从程序手里摘出来。要解决的事是：close 以后没有进程管它，可是收包和定时器还会来找它。所以有了孤儿（orphan，指没有进程管的连接记录）：

源码 `include/net/sock.h:2123-2130`：

```c
static inline void sock_orphan(struct sock *sk)
{
	write_lock_bh(&sk->sk_callback_lock);
	sock_set_flag(sk, SOCK_DEAD);
	sk_set_socket(sk, NULL);
	sk->sk_wq  = NULL;
	write_unlock_bh(&sk->sk_callback_lock);
}
```

`__tcp_close` 在 `adjudge_to_death` 标签下先给引用计数加 1（从 1 变 2，`net/ipv4/tcp.c:3266`），再调这个函数，然后给全机的孤儿计数加 1（`net/ipv4/tcp.c:3274`）；`/proc/net/sockstat` 里的 `orphan` 读的就是这个计数（`net/ipv4/proc.c:61`）。函数本身做三件事：标上 SOCK_DEAD，把 `sk_socket` 和 `sk_wq` 清空。清空以后没有进程能从 fd 走到这条连接，这条连接收到数据也没有谁可叫醒。

接下来决定当场销毁，还是留着：

源码 `net/ipv4/tcp.c:3327-3340`：

```c
	if (sk->sk_state == TCP_CLOSE) {
		struct request_sock *req;

		req = rcu_dereference_protected(tcp_sk(sk)->fastopen_rsk,
						lockdep_sock_is_held(sk));
		/* We could get here with a non-NULL req if the socket is
		 * aborted (e.g., closed with unread data) before 3WHS
		 * finishes.
		 */
		if (req)
			reqsk_fastopen_remove(sk, req, false);
		inet_csk_destroy_sock(sk);
	}
	/* Otherwise, socket is reprieved until protocol close. */
```

状态已经是 CLOSE 就当场销毁；否则留着（注释说 socket is reprieved until protocol close），等后面的包把状态推到 CLOSE 再销毁。留着的这条记录不会无限堆下去，有两道把关，都是为了 C8·一台机器上很多程序：FIN_WAIT2 状态的孤儿由 `tcp_fin_timeout` 限时（`net/ipv4/tcp.c:3303`）；全机孤儿数有上限 `sysctl_tcp_max_orphans`，初值是哈希表大小的一半（`net/ipv4/tcp.c:5339`），超了或者内存吃紧，`tcp_check_oom` 为真，直接发 RST 销毁（`net/ipv4/tcp.c:3315`）。这台 4 GiB 的虚拟机上读到的是 60 秒和 16384 条，连接表是 32768 格，正好一半（来自 base-limits.log，在 7.0.0-lab00 上读的）。

第五站，引用计数怎么走到 0。`tcp_close` 在 `__tcp_close` 返回后放掉刚才加的那一份（`net/ipv4/tcp.c:3354`），计数回到 1，剩下的是创建时设的那一份。它在销毁函数里放掉：

源码 `net/ipv4/inet_connection_sock.c:1270-1278`：

```c
	sk->sk_prot->destroy(sk);

	sk_stream_kill_queues(sk);

	xfrm_sk_free_policy(sk);

	tcp_orphan_count_dec();

	sock_put(sk);
```

`sock_put` 把计数减到 0，就释放内存（`include/net/sock.h:2004`）。销毁函数是谁来调的？close 时状态已经是 CLOSE，是 `__tcp_close` 自己调（上面那段）；孤儿还在等的时候，是收包或者定时器把状态推到 CLOSE 以后调：

源码 `net/ipv4/tcp.c:5080-5083`：

```c
	if (!sock_flag(sk, SOCK_DEAD))
		sk->sk_state_change(sk);
	else
		inet_csk_destroy_sock(sk);
```

`tcp_done` 看到 SOCK_DEAD 已经标上，就直接销毁。它的调用者是收包路径里的状态推进（FIN 握完、收到 RST）和重发超时，也就是软中断和定时器，没有进程。这是 C7·进程不一定在场 在源码里最直接的样子：连接记录的最后一次释放，可以发生在一个没有进程的上下文里。第四篇 §5 讲了这两个对象怎么一步步分开，这是分开以后的用处。

### §5.3 改的那一处

改掉的是 `__tcp_close` 里第二个分支的条件：在不是初始网络命名空间的连接上，每次 close 都按"SO_LINGER 且时间为 0"处理。

```diff
--- a/net/ipv4/tcp.c
+++ b/net/ipv4/tcp.c
@@ -3222,7 +3222,9 @@
 		tcp_set_state(sk, TCP_CLOSE);
 		tcp_send_active_reset(sk, sk->sk_allocation,
 				      SK_RST_REASON_TCP_ABORT_ON_CLOSE);
-	} else if (sock_flag(sk, SOCK_LINGER) && !sk->sk_lingertime) {
+	} else if ((sock_flag(sk, SOCK_LINGER) && !sk->sk_lingertime) ||
+		   /* tcp-lab 01: 在非初始网络命名空间里，每次 close 都走立刻丢掉连接记录的分支，如同设了 SO_LINGER 且时间为 0 */
+		   !net_eq(sock_net(sk), &init_net)) {
 		/* Check zero linger _after_ checking for unread data. */
 		sk->sk_prot->disconnect(sk, 0);
 		NET_INC_STATS(sock_net(sk), LINUX_MIB_TCPABORTONDATA);
```

为什么改这一处就够。这个分支本来就有人用（程序设了 SO_LINGER 且时间为 0 时走它），走进去以后是 `tcp_disconnect`：状态在 ESTABLISHED、CLOSE_WAIT、FIN_WAIT1、FIN_WAIT2、SYN_RECV 时先发 RST（`net/ipv4/tcp.c:3417`），再往下清掉所有队列：

源码 `net/ipv4/tcp.c:3431-3436`：

```c
	tcp_clear_xmit_timers(sk);
	__skb_queue_purge(&sk->sk_receive_queue);
	WRITE_ONCE(tp->copied_seq, tp->rcv_nxt);
	WRITE_ONCE(tp->urg_data, 0);
	sk_set_peek_off(sk, -1);
	tcp_write_queue_purge(sk);
```

发送队列和重发队列在这里整个丢掉，没发出去的数据就没了。连接状态已经是 CLOSE，所以回到 `__tcp_close` 后面的判断时，走的是上面"状态已经是 CLOSE 就当场销毁"那条，不会再产生孤儿，也不会再发 FIN。

同一件事别处有没有把关：`tcp_close` 只通过 `tcp_prot` 里的 `close` 进来（`net/ipv4/tcp_ipv4.c:3419`），7.0 的 `net`、`include` 里再没有别处调 `__tcp_close`，所以只改这一处，close 的每条路都经过。监听 socket 在函数开头就跳走（`net/ipv4/tcp.c:3183`），已经是 CLOSE 的也跳走（`net/ipv4/tcp.c:3207`），都不进这个分支。孤儿数上限和 `tcp_fin_timeout` 只在孤儿出现以后才起作用，这次孤儿根本不出现，它们不动。

补丁里"只在不是初始网络命名空间的连接上生效"这一句，是因为实验用另建的网络命名空间当 client、router、server 三台机器（网络命名空间：一台机器里互相隔开的几套网络，各有各的网卡、路由和连接表），虚拟机自己的 ssh 连接在初始命名空间里，不能被这个改动弄断。代价是命名空间里的所有 close 都变成 RST，包括 server 一侧的；这次实验里 server 读到 reset 时状态已经是 CLOSE，所以没有多发。

### §5.4 两种内核各跑一遍

搭法：三个命名空间 client、router、server，两段虚拟网线，router 的两个出口各加 10 毫秒延迟，来回约 20 毫秒；没加丢包，没限速。client 的发送缓冲区用 SO_SNDBUFFORCE 开到 4 MB，这样 2 MB 一次 write 就能全部收下，不会因为缓冲区满而等 server。server 每次读 16 KB，读完睡 5 毫秒，是个读得慢的程序。

步骤：

1. 搭好三个命名空间，起 server，开 bpftrace（盯 `tcp_close` 和 `inet_csk_destroy_sock`）和 tcpdump（只抓 FIN 和 RST）。
2. client 连上 server，一次写 2097152 字节，用 ioctl 量一下还有多少没发出去，马上 close，进程再活 3 秒。
3. close 之后 0.2 秒，在 client 一侧看 `ss`、`/proc/net/sockstat`、`nstat`；server 读完 1 秒后再看一遍。同样的步骤共跑三遍（后两遍不开跟踪），要紧的数一致。

![§5 实验：close 之后连接记录还剩什么](pics/05-01-objects-exp.svg)

图上两栏对着画同一条路：没改的内核里 client 一侧留下一条没有进程的记录，server 读满；改过的内核里记录当场没了，server 只读到 close 前发出去的那一点。

结果（下面的数，没改的内核是 7.0.0-lab00，改过的是 7.0.0-lab01；三遍的数用 / 隔开，只有一个数的是三遍相同）：

| 量 | 没改的 7.0.0-lab00 | 改过的 7.0.0-lab01 |
|---|---|---|
| client write 2097152 字节用时 | 0.15 / 0.15 / 0.16 毫秒 | 0.63 / 0.21 / 0.21 毫秒 |
| close 时没发出去的字节 | 2082672 | 2082672 |
| close 时已经发出去的字节（2097152 减上一行） | 14480 | 14480 |
| server 读到的字节 | 2097152 | 14480 |
| server 读结束的原因 | 读到正常结束 | 读到连接被重置 |
| server 读的用时 | 0.771 / 0.762 / 0.794 秒 | 0.006 秒 |
| close 后 0.2 秒 client 一侧到 9000 端口的连接 | 1 条，FIN-WAIT-1，没有进程 | 0 条 |
| server 读完 1 秒后 client 一侧 | 1 条 TIME-WAIT | 没有连接 |
| TcpExtTCPAbortOnData / TcpOutRsts | 0 / 0 | 1 / 6 |
| 线上的 FIN 行 / RST 行 | 2 / 0 | 0 / 6 |
| `tcp_close` 被调几次 / 销毁函数从 `__tcp_close` 里被调几次 | 3 / 1 | 3 / 3 |

没改的内核里，close 之后 0.2 秒的原始输出（来自 base-close.log，只取最要紧的两行，表头省略）：

```
FIN-WAIT-1 0      1024185      10.0.1.2:34006     10.0.2.2:9000        timer:(persist,193ms,0) ino:0 sk:1004 cgroup:unreachable:19a1 ---
TCP: inuse 1 orphan 1 tw 0 alloc 7 mem 510
```

这一行里没有 `users:`，说明没有进程管它；它还握着 1024185 字节没发的数据，挂着定时器。同一份日志里，ss 的另一行写着这时已经发出去 1072968 字节（`bytes_sent:1072968`），而 close 那一刻只发出去了 14480：close 之后的发送，是这条没有进程的记录自己做的。

改过的内核里，线上的 RST（来自 mod-close.log，在 client 的网卡上抓的）：

```
13:11:14.560601 IP 10.0.1.2.32870 > 10.0.2.2.9000: Flags [R.], seq 3915753271, ack 1394553672, win 126, options [nop,nop,TS val 1195889905 ecr 4058528243], length 0
13:11:14.580820 IP 10.0.1.2.32870 > 10.0.2.2.9000: Flags [R], seq 3915741687, win 0, length 0
13:11:14.580826 IP 10.0.1.2.32870 > 10.0.2.2.9000: Flags [R], seq 3915744583, win 0, length 0
13:11:14.580827 IP 10.0.1.2.32870 > 10.0.2.2.9000: Flags [R], seq 3915747479, win 0, length 0
13:11:14.580829 IP 10.0.1.2.32870 > 10.0.2.2.9000: Flags [R], seq 3915750375, win 0, length 0
13:11:14.580830 IP 10.0.1.2.32870 > 10.0.2.2.9000: Flags [R], seq 3915753271, win 0, length 0
```

和预计对一下。预计是：close 时发出去的约 10 个满包，也就是 10 乘 1448 等于 14480 字节（初始拥塞窗口是 10 个包，`include/net/tcp.h:271`；1448 是 ss 里量到的满包长度），没发出去的约 2082672 字节；改过的内核里 server 只收到这 14480 字节，然后读到 reset。实际：没发出去的是 2082672，server 读到 14480，一字节不差。server 先读完 14480 字节再读到 reset，和 `tcp_recvmsg` 先扫接收队列、队列里没有数据了才看错误的顺序一致（`net/ipv4/tcp.c:2756`、`net/ipv4/tcp.c:2797`）。这次预计和实际没有对不上的地方。close 那一刻的拥塞窗口日志里没有量，"10 个包"是从 14480 除以 1448 算出来的，和初始窗口 10 一致，不是直接量到的。

有三处日志里要读清楚。

第一，为什么线上是 6 行 RST 不是 1 行。第一行（14.560601）带 ACK 标志，序号 3915753271，是 `tcp_disconnect` 发的那一个。后面五行（14.580820 起）晚了约 20 毫秒，正好是一个来回；它们没有 ACK 标志，序号依次是 3915741687、3915744583、3915747479、3915750375、3915753271，相邻两行相差 2896，也就是两个满包。最后一行的序号和第一行的相同。`tcp_v4_send_reset` 在收到带 ACK 的包而找不到连接时，把 RST 的序号取成来包的确认号：

源码 `net/ipv4/tcp_ipv4.c:778-784`：

```c
	if (th->ack) {
		rep.th.seq = th->ack_seq;
	} else {
		rep.th.ack = 1;
		rep.th.ack_seq = htonl(ntohl(th->seq) + th->syn + th->fin +
				       skb->len - (th->doff << 2));
	}
```

这条连接的记录已经没了，而发出去的 14480 字节，server 每收两个满包回一个确认，14480 除以 2896 正好五个，五个确认到了 client，每个换回一个 RST。上面这个解释是从序号的差和源码推出来的：抓包只过滤了 FIN 和 RST，server 回的确认没有被抓进来，日志里看不到。nstat 里的 TcpOutRsts 等于 6，和 6 行对得上。

第二，为什么 `tcp_close` 都是 3 次，销毁函数从 `__tcp_close` 里被调的次数却是 1 和 3。三次 `tcp_close` 是 client 的那条连接一次，server 进程里两次：server 先 close 它 accept 来的那条，再 close 监听的那个（slow_server.c 里的顺序）。日志里没有打印是哪个 socket，下面按调用栈、进程名和这个顺序推。没改的内核里，三次销毁是：一，进程名 swapper（CPU 空闲时被中断打断），调用栈里是 `tcp_time_wait`，在收包路径里，是 client 的记录在对方确认了结束包以后换成了很小的 TIME-WAIT 记录，这时离 close 已过约 630 毫秒；二，进程名 slow_server，从 `__tcp_close` 里调，是监听的那个（监听 socket 状态变 CLOSE 以后当场销毁），它和两次 `tcp_close` 同一毫秒；三，进程名 swapper，调用栈里是 `tcp_done`，在收包路径里，比第二次晚 21 毫秒，是 server 那条连接发出结束包以后等到最后一个确认。改过的内核里，三次销毁全在 `__tcp_close` 里：client 的记录当场没了，server 那条已经因为收到 RST 变成 CLOSE，close 时当场销毁，监听的同上。

第三，client 的 write 2 MB 只用了 0.15 毫秒（改过的内核里第一遍 0.63 毫秒，日志里没有说明这次为什么慢些）就返回，这和 write 返回不等于对方收到是同一件事（第一篇 §5.3）：write 只是把数据拷进发送队列，真正发出去的只有 14480 字节。

### §5.5 不这样做，还能怎么做

| 做法 | 代价，或者违反哪条硬条件 | 谁这么做过 |
|---|---|---|
| 把孤儿去掉：close 就是 abort（这次实验做的） | 违反 C7·进程不一定在场：没发完的数据丢了。量到的：close 时 2082672 字节没发出去，server 只收到 14480 字节，然后读到连接被重置；对方分不清是"数据发完了"还是"出错了"（C6·两端只能靠包对齐状态） | 7.0 里设了 SO_LINGER 且时间为 0 的程序就是这样，这是它自己要的 |
| 让 close 等到发完：SO_LINGER 带非零时间 | 程序卡在 close 上；`timeout` 到了仍然要变成孤儿（`net/ipv4/tcp.c:3264`），所以只是缩短孤儿存在的时间，没有取消。这次实验没有跑这一项，没有量到数 | 7.0 里现成的选项，不是默认 |
| 把连接的状态放在进程里（协议在用户态实现），进程一走状态就没了 | 违反 C7·进程不一定在场：没发完的数据没人接着发；对方要等到很久没动静，或者收到一个"这一端已经没有这条连接的状态"的通知包，才知道连接没了。这次实验没有跑这一项，没有量到数 | QUIC 的标准考虑了这种情况：RFC 9000 第 10.3 节为拿不到连接状态的一端定了一种包（Stateless Reset），举的例子是崩溃或者停机；第 10.1 节定了空闲超时，到时把状态丢掉。QUIC 的实现多数放在进程里，这一点没有核对过出处 |

7.0 选的是孤儿：close 马上返回，连接记录由内核留着继续发、继续等确认，用 `tcp_fin_timeout` 和孤儿数上限防止堆积。付出的代价是内核里要多存这些没人管的记录，以及销毁要能发生在没有进程的上下文里；这次实验量到的是没改的内核里 close 之后 0.2 秒还有 1 条这样的记录，server 读完后又被换成 1 条 TIME-WAIT。

### §5.6 和硬条件对一下

| 硬条件 | 在这个零件上的意思 | 源码里对付它的是哪一处 |
|---|---|---|
| C7·进程不一定在场 | 连接记录比 fd 活得久，程序 close 以后没发完的数据、没握完的结束包照样有人管 | `sock_orphan` 摘开记录和 socket（`include/net/sock.h:2123`）；`tcp_done` 在没有进程时销毁（`net/ipv4/tcp.c:5083`） |
| C8·一台机器上很多程序 | 没人管的记录不能无限堆在机器上 | `tcp_fin_timeout`、`sysctl_tcp_max_orphans`（`net/ipv4/tcp.c:3303`、`net/ipv4/tcp.c:5339`） |
| C6·两端只能靠包对齐状态 | 数据发完、结束包握完，两端才一致；中途丢掉只能靠 RST 告诉对方 | `__tcp_close` 里 FIN 和 RST 两条分支（`net/ipv4/tcp.c:3219`、`net/ipv4/tcp.c:3229`） |

这一节可以带走的做法：把"谁用它"和"它存不存在"分成两个对象，用引用计数连起来，谁都可以先放手，最后一个放手的才销毁。它出现在这一节的 socket 和连接记录之间：close 放掉 socket 和 fd，连接记录靠计数继续活到最后一个用它的人放手。换个系统，凡是请求方可能先走、结果还得有人收尾的地方，都可以这样做。

问题：连接记录留下来以后，对方的包到了，内核怎么知道它是给哪一条记录的？这是下一节的事。
