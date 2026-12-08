# 06 acceptq：调研记录
## 一句话

一条 TCP 监听 socket（listen 的那个）在握手期间有两个地方放还没交给程序的东西：握到一半的记录（request_sock，放在 ehash 里，用 `icsk_accept_queue.qlen` 计数）和握完了等 accept 的连接（同样是挂在 `icsk_accept_queue.rskq_accept_head` 这条链上，用监听 socket 的 `sk_ack_backlog` 计数）。两处的上限都是 `listen(fd, backlog)` 的那个 backlog（存在 `sk_max_ack_backlog`），判断都用"大于"，所以各能放 backlog+1 个。这次改的是第二处：`sk_acceptq_is_full()` 的三处调用，在不是初始网络命名空间里一律当作"没满"。预计：程序不 accept 时，握完手的连接一直往等 accept 的链上挂，数目不再停在 9（listen(8) 时），直到 client 发完 20000 条；内存跟着连接数涨。

## 结构

| 结构体 | 字段 | 位置 | 白话 |
|---|---|---|---|
| struct sock（监听 socket） | `sk_ack_backlog` | `include/net/sock.h:538` | 握完了、还在等 accept 的连接数（当前值）；`ss -l` 的 Recv-Q 显示的就是它 |
| struct sock | `sk_max_ack_backlog` | `include/net/sock.h:539` | listen() 传进来的 backlog（已被 somaxconn 截过）；`ss -l` 的 Send-Q |
| struct inet_connection_sock | `icsk_accept_queue` | `include/net/inet_connection_sock.h:85` | 这条监听 socket 的握手队列，类型是 request_sock_queue |
| struct request_sock_queue | `qlen` | `include/net/request_sock.h:182` | 握到一半的记录个数（SYN 收到、最后一个 ACK 还没到的） |
| struct request_sock_queue | `young` | `include/net/request_sock.h:183` | qlen 里还没重发过 SYN-ACK 的个数，只在清理旧记录时用 |
| struct request_sock_queue | `rskq_accept_head` / `rskq_accept_tail` | `include/net/request_sock.h:185-186` | 握完了等 accept 的那条链的头和尾；链上每个节点还是一个 request_sock，它的 `sk` 字段指向已建好的子连接 |
| struct request_sock_queue | `rskq_lock` | `include/net/request_sock.h:178` | 保护这条链的自旋锁 |
| struct request_sock | `dl_next`、`sk` | 用法见 `net/ipv4/inet_connection_sock.c:1393-1399` | 链上下一个节点；子连接（握完手新建的 struct sock） |
| struct request_sock_queue | `rskq_defer_accept` | `include/net/request_sock.h:179` | TCP_DEFER_ACCEPT 的设置，对应"光有 ACK 先不建子连接" |
| net->ipv4 | `sysctl_tcp_syncookies` | 初值 `net/ipv4/tcp_ipv4.c:3525` | 默认 1；握到一半的队列满了就发 syncookie，不再占记录 |
| net->ipv4 | `sysctl_max_syn_backlog` | 初值 `net/ipv4/tcp_ipv4.c:3503` | `max(128U, ehash_entries / 128)`，关掉 syncookie 时才会用到的第二道线 |
| net->core | `sysctl_somaxconn` | 初值 `net/core/net_namespace.c:391`，常量 `include/linux/socket.h:313` | `SOMAXCONN` = 4096，listen 的 backlog 先被它截一刀 |

两个队列是同一个结构体里的两样东西，上限是同一个数。

`include/net/request_sock.h:177-190`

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
`qlen` 数握到一半的，`rskq_accept_head/tail` 串握完的。注意握完的那条链没有自己的计数字段，计数放在监听 socket 的 `sk_ack_backlog` 里。

`include/net/sock.h:538-539`

```c
	u32			sk_ack_backlog;
	u32			sk_max_ack_backlog;
```
`include/net/sock.h:1083-1100`

```c
static inline void sk_acceptq_removed(struct sock *sk)
{
	WRITE_ONCE(sk->sk_ack_backlog, sk->sk_ack_backlog - 1);
}

static inline void sk_acceptq_added(struct sock *sk)
{
	WRITE_ONCE(sk->sk_ack_backlog, sk->sk_ack_backlog + 1);
}

/* Note: If you think the test should be:
 *	return READ_ONCE(sk->sk_ack_backlog) >= READ_ONCE(sk->sk_max_ack_backlog);
 * Then please take a look at commit 64a146513f8f ("[NET]: Revert incorrect accept queue backlog changes.")
 */
static inline bool sk_acceptq_is_full(const struct sock *sk)
{
	return READ_ONCE(sk->sk_ack_backlog) > READ_ONCE(sk->sk_max_ack_backlog);
}
```
`sk_acceptq_is_full()` 用的是 `>`：backlog 为 8 时，`sk_ack_backlog` 到 9 才算满，所以等 accept 的链最多 9 条（源码里有一段注释特意说不要改成 `>=`）。握到一半那一处的判断写在 `include/net/inet_connection_sock.h:291-294`，同样是 `>`：

`include/net/inet_connection_sock.h:291-294`

```c
static inline int inet_csk_reqsk_queue_is_full(const struct sock *sk)
{
	return inet_csk_reqsk_queue_len(sk) > READ_ONCE(sk->sk_max_ack_backlog);
}
```
## 主路径

调用链（握手，包进来的方向）：

```
tcp_v4_rcv                              net/ipv4/tcp_ipv4.c:2147
  目的是监听 socket 时                  net/ipv4/tcp_ipv4.c:2308-2309
  tcp_v4_do_rcv                         net/ipv4/tcp_ipv4.c:1859（函数内 LISTEN 分支 1891）
    ├─ 收到 SYN：tcp_rcv_state_process  net/ipv4/tcp_input.c:7170（case TCP_LISTEN 7184，调用 conn_request 在 7202）
    │    └ tcp_v4_conn_request          net/ipv4/tcp_ipv4.c:1682
    │        └ tcp_conn_request         net/ipv4/tcp_input.c:7640   ← 改的地方 1（7679）
    │             ├ inet_csk_reqsk_queue_is_full 判断握到一半的队列  7671
    │             ├ sk_acceptq_is_full 判断等 accept 的链
    │             └ inet_csk_reqsk_queue_hash_add（记录入 ehash、qlen+1）  net/ipv4/inet_connection_sock.c:1164
    └─ 收到最后的 ACK（没开 syncookie 或记录还在）：
         tcp_v4_rcv 里 TCP_NEW_SYN_RECV 分支调 tcp_check_req   net/ipv4/tcp_ipv4.c:2242
           tcp_check_req                net/ipv4/tcp_minisocks.c:690
             └ tcp_v4_syn_recv_sock     net/ipv4/tcp_ipv4.c:1702   ← 改的地方 3（1722）
             └ inet_csk_complete_hashdance  net/ipv4/inet_connection_sock.c:1407
                  └ inet_csk_reqsk_queue_add  net/ipv4/inet_connection_sock.c:1382（sk_acceptq_added，挂到链尾）
  收到最后的 ACK（syncookie 路径，没有记录）：
    tcp_v4_cookie_check                 net/ipv4/tcp_ipv4.c:1823（被 1892 调用）
      cookie_v4_check                   net/ipv4/syncookies.c:405
        tcp_get_cookie_sock             net/ipv4/syncookies.c:197，调 syn_recv_sock 在 205
          └ tcp_v4_syn_recv_sock        同上（同一处改动 1722）
程序取走的方向：
  accept4 → __sys_accept4 net/socket.c:2037 → do_accept → ops->accept net/socket.c:1988
    → inet_accept net/ipv4/af_inet.c:788 → inet_csk_accept net/ipv4/inet_connection_sock.c:650
      └ reqsk_queue_remove include/net/request_sock.h:200（sk_acceptq_removed，从链头摘）
另有一处在 tcp_get_syncookie_mss（给 BPF 辅助函数用的，net/ipv4/tcp_input.c:7613，判断在 7627）← 改的地方 2
```

先看进来的 SYN。`tcp_conn_request` 里先判握到一半的队列，再判等 accept 的链：

`net/ipv4/tcp_input.c:7661-7682`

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
这一段做了两件事。第一件（7661-7678）：握到一半的队列满了（`qlen > backlog`）就看 syncookie：开着就置 `want_cookie`，后面发的 SYN-ACK 不占记录；没开就直接 `goto drop`。第二件（7679-7682）：等 accept 的链满了就计一次 `ListenOverflows` 然后丢掉这个 SYN，不管 syncookie 开没开。顺序是先判握到一半的，再判等 accept 的。丢 SYN 而不回 RST，是为了让 client 隔一会儿重发 SYN，等程序腾出位置（对应 `tcp_abort_on_overflow` 默认 0，见 `Documentation/networking/ip-sysctl.rst:338-344` 的说明）。

最后一个 ACK 到了，建子连接时在 `tcp_v4_syn_recv_sock` 里再判一次，原因是从 SYN 到 ACK 之间别的连接可能已经把链填满了：

`net/ipv4/tcp_ipv4.c:1722-1723`

```c
	if (sk_acceptq_is_full(sk))
		goto exit_overflow;
```
`net/ipv4/tcp_ipv4.c:1808-1814`

```c
exit_overflow:
	NET_INC_STATS(sock_net(sk), LINUX_MIB_LISTENOVERFLOWS);
exit_nonewsk:
	dst_release(dst);
exit:
	tcp_listendrop(sk);
	return NULL;
```
满了就跳到 `exit_overflow`，计 `ListenOverflows`，再走 `tcp_listendrop`（计 `ListenDrops`），返回 NULL，一个子连接也不建。返回 NULL 之后 `tcp_check_req` 怎么处理：

`net/ipv4/tcp_minisocks.c:927-930`

```c
	child = inet_csk(sk)->icsk_af_ops->syn_recv_sock(sk, skb, req, NULL,
							 req, &own_req, NULL);
	if (!child)
		goto listen_overflow;
```
`net/ipv4/tcp_minisocks.c:947-955`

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
`tcp_abort_on_overflow` 是 0（默认）时，只把这条握到一半的记录标成 `acked = 1`，返回 NULL，这个 ACK 就被悄悄丢掉。记录还留在 ehash 里，靠它自己的重发定时器（`reqsk_timer_handler`，`net/ipv4/inet_connection_sock.c:1027`）再发 SYN-ACK。这时 client 已经收到 SYN-ACK 并认为连接建立了，server 这边却没有子连接：两端状态不一致，靠后面 client 发数据、server 再回 SYN-ACK 来重新对上（C6·两端只能靠包对齐状态）。`tcp_abort_on_overflow` 是 1 时不 return，往下走到 `embryonic_reset` 发 RST。

握完手的子连接怎么挂到链上，以及程序 accept 时怎么摘：

`net/ipv4/inet_connection_sock.c:1382-1404`

```c
struct sock *inet_csk_reqsk_queue_add(struct sock *sk,
				      struct request_sock *req,
				      struct sock *child)
{
	struct request_sock_queue *queue = &inet_csk(sk)->icsk_accept_queue;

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
	return child;
}
```
先拿 `rskq_lock`；监听 socket 已经不在 LISTEN 状态就把子连接扔掉；否则把子连接记在 request_sock 的 `sk` 字段里，把 request_sock 接在链尾，`sk_acceptq_added` 把 `sk_ack_backlog` 加 1。这里没有任何上限判断，上限只靠进来之前的 `sk_acceptq_is_full`。

`net/ipv4/inet_connection_sock.c:668-682`

```c
	if (reqsk_queue_empty(queue)) {
		long timeo = sock_rcvtimeo(sk, arg->flags & O_NONBLOCK);

		/* If this is a non blocking socket don't sleep */
		error = -EAGAIN;
		if (!timeo)
			goto out_err;

		error = inet_csk_wait_for_connect(sk, timeo);
		if (error)
			goto out_err;
	}
	req = reqsk_queue_remove(queue, sk);
	arg->is_empty = reqsk_queue_empty(queue);
	newsk = req->sk;
```
`include/net/request_sock.h:200-215`

```c
static inline struct request_sock *reqsk_queue_remove(struct request_sock_queue *queue,
						      struct sock *parent)
{
	struct request_sock *req;

	spin_lock_bh(&queue->rskq_lock);
	req = queue->rskq_accept_head;
	if (req) {
		sk_acceptq_removed(parent);
		WRITE_ONCE(queue->rskq_accept_head, req->dl_next);
		if (queue->rskq_accept_head == NULL)
			queue->rskq_accept_tail = NULL;
	}
	spin_unlock_bh(&queue->rskq_lock);
	return req;
}
```
`inet_csk_accept` 先看链是不是空的（`rskq_accept_head == NULL`）；空的话，非阻塞直接返回 -EAGAIN，阻塞就睡在 `inet_csk_wait_for_connect`。不空就 `reqsk_queue_remove`：从链头摘一个，`sk_acceptq_removed` 把 `sk_ack_backlog` 减 1。所以 accept 取的是最早握完的那条（先进先出）。

listen() 时 backlog 被截和存下来的地方：

`net/socket.c:1918-1926`

```c
int __sys_listen_socket(struct socket *sock, int backlog)
{
	int somaxconn, err;

	somaxconn = READ_ONCE(sock_net(sock->sk)->core.sysctl_somaxconn);
	if ((unsigned int)backlog > somaxconn)
		backlog = somaxconn;

	err = security_socket_listen(sock, backlog);
```
`net/ipv4/af_inet.c:207-207`

```c
	WRITE_ONCE(sk->sk_max_ack_backlog, backlog);
```
`ss -l` 的两个数从哪来：

`net/ipv4/tcp_diag.c:26-28`

```c
	if (inet_sk_state_load(sk) == TCP_LISTEN) {
		r->idiag_rqueue = READ_ONCE(sk->sk_ack_backlog);
		r->idiag_wqueue = READ_ONCE(sk->sk_max_ack_backlog);
```
## 改的那一处

补丁：`src/patches/06-acceptq.patch`，在 `net/ipv4/tcp_input.c`（两处）和 `net/ipv4/tcp_ipv4.c`（一处）把 `sk_acceptq_is_full(sk)` 改成 `sk_acceptq_is_full(sk) && net_eq(sock_net(sk), &init_net)`（`tcp_conn_request` 里手上有 `net`，写 `net_eq(net, &init_net)`）。等于说：只有初始命名空间里的监听 socket 还有这道上限，别的命名空间里这道判断永远是"没满"。写法和任务单里的 `!net_eq(...)` 是同一个意思，只是把"限定范围"放在 `&&` 的右边。

改的三处：

1. `net/ipv4/tcp_input.c:7627`（`tcp_get_syncookie_mss`，BPF 辅助函数才会走到，本实验用不上，为了三处一致一起改）。
2. `net/ipv4/tcp_input.c:7679`（`tcp_conn_request`，SYN 来时判断）。
3. `net/ipv4/tcp_ipv4.c:1722`（`tcp_v4_syn_recv_sock`，最后一个 ACK 来时判断；syncookie 路径也经过这里）。

为什么改这三处就够：`sk_acceptq_is_full` 在 7.0 这份树里（`net/`、`include/`）一共只有这三处调用（用 grep 查过，另外只有 `include/net/sock.h:1097` 的定义）。握完的链本身没有任何别的计数上限：`inet_csk_reqsk_queue_add`（`net/ipv4/inet_connection_sock.c:1382-1404`）只是接链、加 1。

别处还有没有把关：
- 握到一半的队列：`inet_csk_reqsk_queue_is_full`（`include/net/inet_connection_sock.h:291-294`），在 `tcp_conn_request`（`net/ipv4/tcp_input.c:7671`）和 `tcp_get_syncookie_mss`（7621）里用。留着不动，这样实验能看到"只去掉一个、另一个还在"。syncookie 打开时它满了会改发 cookie，不丢包；关掉时丢 SYN。
- 关掉 syncookie 时的 `tcp_max_syn_backlog` 那一条（`net/ipv4/tcp_input.c:7726-7744`）：握到一半的数目离 `sysctl_max_syn_backlog` 不到 1/4 时，对没见过的对端丢 SYN；listen(8) 时握到一半的数目不会超过 9，用不上。
- `reqsk_timer_handler` 里按 `sk_max_ack_backlog` 清理旧记录（`net/ipv4/inet_connection_sock.c:1084`）：用的是握到一半的 qlen，不受这次改动影响。
- IPv6（`tcp_v6_syn_recv_sock`）：这份源码里没有 `net/ipv6`，不知道它有没有自己的判断（见待核）；实验只用 IPv4。
- `TCP_FASTOPEN` 的 `fastopenq.max_qlen`（`include/linux/tcp.h:593-595` 按 backlog 和 somaxconn 取小）：另一条队列，这次不碰，实验也没开 fastopen。

副作用：
- 不会让内核崩：`sk_ack_backlog` 是 u32（`include/net/sock.h:538`），20000 远没到头；链是普通链表，加到多长都行。
- 不影响虚拟机自己的 ssh：判断只对不是 `init_net` 的监听 socket 生效，sshd 在初始命名空间里。
- 内存会涨：每个握完手没 accept 的连接是一整个 struct tcp_sock（还有它的 request_sock），比握到一半的记录大得多。文档里写握到一半的记录大约 304 字节（`Documentation/networking/ip-sysctl.rst:631`），完整连接的大小要在虚拟机里看 `/proc/slabinfo` 里 TCP 那一行的 objsize，这里没有源码里的数可引。
- 关掉监听 socket 时，`inet_csk_listen_stop`（`net/ipv4/inet_connection_sock.c:1456` 起，用 `reqsk_queue_remove` 一个个摘着销毁）要把链上所有子连接逐个销毁。20000 条一次销毁会占一会儿 CPU，这份源码我没读到里面有没有让出 CPU 的调用（见待核）。

编译要注意的：`net_eq(const struct net *, const struct net *)` 定义在 `include/net/net_namespace.h:302-305`（开了 CONFIG_NET_NS）和 `:332-335`（没开，恒为 1），`init_net` 在 `include/net/net_namespace.h:209` 声明；`tcp_ipv4.c` 里已经在用 `net_eq(net, &init_net)`（3482、3597 行），`tcp_input.c` 里读 `net->ipv4.sysctl_*`，说明 `net_namespace.h` 已经在包含链里（`include/net/netns/ipv4.h` 只被它包含），不用新加头文件。`sock_net(sk)` 在 `tcp_v4_syn_recv_sock` 和 `tcp_get_syncookie_mss` 里本来就在用；`tcp_conn_request` 里的局部变量 `net`（7647 行附近 `struct net *net = sock_net(sk);`）可以直接用。没有新增变量。

## 实验设计

拓扑：client（10.0.1.2）— router — server（10.0.2.2），搭法照抄 `03-lab.sh` 的 `setup`，两段 veth 各加 netem 延迟 5 ms，一个来回约 20 ms（20 ms 是为了让"SYN 发出到最后一个 ACK 到"之间有一段能被别的连接插进来的时间）。server 上 `acq_listen` 做 `listen(fd, 8)`，之后不 accept；client 上 `acq_conn` 用非阻塞 connect 建 20000 条连接，建成的一直开着。三个步骤，每步重搭网络：

1. `burst-cookie`：一轮发 500 个 connect、不等，syncookie 开着（系统默认 1）。最多等 30 s。
2. `paced`：每 25 ms 发 8 个 connect，syncookie 关掉。最多等 100 s。25 ms 大于一个来回 20 ms，每一轮发出去的 8 个 SYN 到来时，上一轮的已经握完，所以握到一半的队列（上限 9）不会成为限制，只剩等 accept 的链在限制。
3. `burst-nocookie`：一轮发 500 个、不等，syncookie 关掉。看握到一半的那个队列单独限制到什么程度。最多等 30 s。

每步结束后量：`ss -ltn` 的 Recv-Q/Send-Q（等 accept 的链长度/上限）、server 一侧 ESTABLISHED 和 SYN-RECV 的条数、client 一侧 ESTABLISHED 和 SYN-SENT 的条数、`nstat` 的 ListenOverflows/ListenDrops/TCPReqQFullDoCookies/TCPReqQFullDrop/SyncookiesSent/SyncookiesRecv/TCPSynRetrans、`/proc/net/sockstat` 的 TCP inuse 和 mem、`/proc/slabinfo` 里 TCP 和 request_sock_TCP 两行的活跃对象数、MemAvailable 的变化。最后给监听程序发 SIGUSR1，让它一次 accept 到空，数它取走了多少。日志在 `logs/<标签>-<步骤>.log`，汇总在 `logs/<标签>-summary.txt`（`步骤名_指标=数值`）。

预计（都是预计，没跑过）：

没改的内核：
- 等 accept 的链：backlog=8，`sk_acceptq_is_full` 用 `>`（`include/net/sock.h:1099`），所以链最长 8+1 = 9，`ss` 里 Recv-Q 9、Send-Q 8；`acq_listen` 取走 9 条。三个步骤都是 9。
- `paced` 步骤 client 一侧成功的条数预计 16：第 1 轮 8 个 SYN 都过（链长 0），握完后链长 8；第 2 轮 8 个 SYN 到来时链长 8，`8 > 8` 不满，也都过，并且各自发回 SYN-ACK，client 这边都进入 ESTABLISHED；第 2 轮的 8 个最后 ACK 到时，第一个把链撑到 9，其余 7 个在 `tcp_v4_syn_recv_sock` 被判满（1722）、悄悄丢掉；第 3 轮起 SYN 在 7679 就被丢掉。算式：8（第 1 轮）+ 8（第 2 轮）= 16；server 一侧子连接 9，SYN-RECV 的记录 7。这个 16 取决于每轮之间真的隔了一个来回，是预计。
- `burst-cookie`：一轮发 500 个，握到一半的队列很快超过 9，开始发 cookie；第一批 ACK 回来之前（约 20 ms）发出的 SYN 都会收到 SYN-ACK，client 认为已连上，数目约等于 client 在 20 ms 里能发出的 connect 数，跟 client 发得多快有关，没法在不跑的情况下给数。之后的 SYN 在 7679 被丢；ACK 在 1722 被丢。`ListenOverflows` 预计很大（每个被丢的 SYN 和 ACK 各计一次），`ListenDrops` 同量级。
- `burst-nocookie`：握到一半的队列满了就丢 SYN（`TCPReqQFullDrop` 涨），client 成功条数预计在十几到几十。

改过的内核：
- `paced`：每一轮 8 个都过，没有任何一处判满。client 发完 20000 条需要 20000 ÷ 8 × 25 ms = 62.5 s，再加一个来回，所以 `elapsed_s` 预计约 62.5–64 s；链长 20000，Recv-Q 20000，取走 20000。
- `burst-cookie`：握到一半的队列照样满、照样发 cookie（这一处没改），但最后的 ACK 都能建出子连接。预计 20000 条几秒内都建成，链长 20000。（cookie 的 ACK 校验通过是前提，这个没在源码里逐行核对过，见待核。）
- `burst-nocookie`：只剩握到一半的队列在限制，每个来回过 9 条左右，client 靠 SYN 重发补上。预计 30 s 里只建成几百到一两千条，算式：每一轮 SYN（一轮约 0.4 s，没依据，是猜的）÷ 20 ms × 9 ≈ 180，再乘 SYN 重发的轮数（约 1 s、3 s、7 s、15 s 各一轮，加首轮共 5 轮；这些间隔是凭记忆，待核）≈ 900。这一步的数跟 client 发 SYN 的速度强相关，只用来看"第二道限制还在"，不作定量结论。
- 内存：每步比较 `slab_TCP_delta`、`sockstat_tcp_mem_pages`、`memavail_delta_kB`。注意 slab 的 TCP 对象是 client 和 server 两边的总和（同一台机器的内核里），所以 `slab_TCP_delta` 约等于 `client_connected + server 一侧子连接数 + 若干`。改过的内核上每步大约 40000 个对象；按每个 10 KB 往大里估也只有 400 MB，不会碰到 1.5 GB 的线，所以脚本没有额外的内存保护，但步骤有时间上限（`acq_conn` 最多等 window 秒）。

会干扰结果的因素：
- netem 的排队上限：tc netem 的 limit 默认值我记得是 1000 个包（凭记忆，待核，源码树里没有 tc）；`burst` 步骤 500 个 SYN 一轮，5 ms 延迟内 router 上排队不会超过这个数，但如果 client 发得特别快，netem 可能自己丢包，这会让 client 成功数偏低，要看 `tc -s qdisc` 的 dropped（脚本没抓这个，见待核）。
- client 的临时端口：20000 条连接需要 20000 个源端口，默认范围我记得约 28000 个（凭记忆，待核；脚本日志里没有抓 `ip_local_port_range`，建议复核时看一下）。
- veth 上 SYN 包很小，大包不拆的问题在这个实验里不出现。
- `ss` 列 20000 条连接要几百毫秒，期间状态还在变，`server_established` 和 `accept_queue_len` 之间可能差几条。
- 没改的内核上 `paced` 的 16 取决于 25 ms 的间隔是否比一个来回加处理时间长；如果机器忙，可能略多。
- 步骤 1、3 跟 client 发 SYN 的速度有关，不是确定值。

## 不这样做还能怎么做

1. 把等 accept 的链的上限去掉（这次实验）。违反 C8·一台机器上很多程序：一个不 accept 的程序可以让内核替它收下任意多条连接，每条都是一整个 struct tcp_sock，占用的内存由整台机器出。也违反 C7·进程不一定在场 的另一半：握手是内核代办的，所以内核必须自己决定"程序不在场时最多替它收多少条"，这个数不能是无穷。现实里没有哪个常用系统这么做（凭记忆，待核）。

2. 队列满了不静悄悄丢，直接回 RST（`tcp_abort_on_overflow=1`）。源码里有：`net/ipv4/tcp_minisocks.c:947-955` 在该开关为 0 时返回，为 1 时往下走到 `embryonic_reset`（957 行起）发 RST；文档说明在 `Documentation/networking/ip-sysctl.rst:338-344`，里面写"会伤到 client"。代价：client 立刻得到连接被重置，不再重试，突发时丢连接；好处是不再让 client 以为连上了（比较 C6·两端只能靠包对齐状态，默认的丢 ACK 会造成 client 认为已连接、server 没有子连接的不一致）。谁在用：这是内核自带的开关，默认关；具体哪些部署打开了，我手上没资料（凭记忆，待核）。

3. 不让握完的连接占完整的 struct tcp_sock：握完手也不建子连接，等对方的第一个数据包到了再建（`TCP_DEFER_ACCEPT`）。源码里：`net/ipv4/tcp_minisocks.c:913-919`，在 `rskq_defer_accept` 次数内，如果收到的只是一个没带数据的 ACK，就把记录标成 `acked`、计 `TCPDEFERACCEPTDROP` 并丢掉，不建子连接。握手没有数据的那些连接只占 request_sock 大小（文档里写约 304 字节，`Documentation/networking/ip-sysctl.rst:631`）。代价：只对"client 先开口"的协议有效；server 先说话的协议（比如 SMTP 的问候）client 不发数据就永远等不到。谁在用：开关在源码里；具体哪些服务器程序默认设它，凭记忆，待核。

## 对上哪条硬条件

主要是 C8·一台机器上很多程序：每条监听 socket 能让内核替它收多少条还没人接的连接，必须有个有限的数，否则一个慢程序能吃掉整台机器的内存。其次是 C7·进程不一定在场：三次握手由内核完成，程序可以不在场、慢、或者忙，所以内核才需要这个放"握完但没人接"的地方，而且要能在满了的时候让对方知道（丢 SYN 让对方重发，或者回 RST）。丢最后的 ACK 造成的两端状态不一致，则对应 C6·两端只能靠包对齐状态。

## 待核

1. `net/ipv6` 不在这份源码里，`tcp_v6_syn_recv_sock` 有没有自己的 `sk_acceptq_is_full` 判断没法核；实验只用 IPv4，不影响，但补丁没覆盖 IPv6。
2. syncookie 路径的 ACK 能不能建出子连接：`tcp_get_cookie_sock`（`net/ipv4/syncookies.c:197` 起）调的是同一个 `syn_recv_sock`，从调用关系看改完应该能建；`cookie_v4_check`（405 行起）里 cookie 校验本身没逐行读，要靠 `burst-cookie` 步骤在 mod 内核上跑出来验证（看 `SyncookiesRecv` 是否大于 0 且 server 一侧连接数是否达到 20000）。
3. 没改的内核上每一步 client 一侧"成功"的条数（尤其 `burst-cookie`）完全取决于发包速度，没法预计，要跑出来才知道。
4. `inet_csk_listen_stop`（`net/ipv4/inet_connection_sock.c:1456`）在 20000 条子连接要销毁时有没有让出 CPU 的调用：没读完这个函数，脚本在最后 `ss -K` 并杀进程时才会触发，需要看虚拟机上有没有 softlockup 日志（`dmesg`）。
5. SYN 重发的间隔（初值 1 s 起翻倍）是凭记忆，这份源码里没去核 `tcp_timeout_init` 和 `TCP_TIMEOUT_INIT`。
6. netem 默认 limit 是否为 1000、client 的 `ip_local_port_range` 默认值：凭记忆，脚本没有把它们记到日志里，实际运行时建议加上（`tc -s qdisc show`、`sysctl net.ipv4.ip_local_port_range`）。
7. `/proc/slabinfo` 里 TCP 对象的 objsize、"TCP" 和 "request_sock_TCP" 这两个名字：源码里 `net/ipv4/tcp_ipv4.c:3417` 的 `.name = "TCP"` 和 `net/core/sock.c:4165` 的 `"request_sock_%s"` 拼出来是这两个名字，但内核可能把相近大小的 slab 合并，合并后 `/proc/slabinfo` 里可能找不到。找不到时脚本输出 NA，要用别的办法量内存（`ss -tmn`、`MemAvailable`）。
8. 没改的内核上 `paced` 步骤预计的 16 和 7（server SYN-RECV 条数）依赖"25 ms 间隔里上一轮握手已完成"；SYN-RECV 的记录在重发 SYN-ACK 次数用尽后会不会被清掉、什么时候清掉，没读 `reqsk_timer_handler` 的后半段。
