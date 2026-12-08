# 01 两个对象（socket 和连接记录）：调研记录

## 一句话

在 7.0 里，一次 `close(fd)` 只回收 fd 和 file、socket 这一头；TCP 的连接记录（`struct sock`，实际是 `struct tcp_sock`）会被"孤儿化"（`sock_orphan`）后继续留在内核里，替程序把没发完的数据发完、把 FIN 握完，最后由 `inet_csk_destroy_sock` 里的 `sock_put` 释放。要改的是 `net/ipv4/tcp.c` 的 `__tcp_close` 里一个 `else if` 的条件：在非初始网络命名空间里，让每次 close 都走"立刻 disconnect、发 RST"的那条分支（原本只有设了 SO_LINGER 且时间为 0 才走），这样连接记录当场销毁、没发出去的数据全部丢掉。预计的现象：没改的内核里 close 之后 client 一侧还有一条没有进程的 FIN-WAIT-1 连接，server 能收全；改过的内核里这条连接当场消失，server 只收到 close 之前已经发出去的那一小部分，然后读到 ECONNRESET。

## 结构

从 fd 到连接记录要经过四层对象，再加上 `tcp_sock` 自己套的三层。

| 结构体 | 字段 | 位置 | 白话 |
|---|---|---|---|
| `struct fdtable` | `fd` | `include/linux/fdtable.h:28` | 进程的 fd 数组，下标是 fd 号，元素是 `struct file *` |
| `struct file` | `f_op` | `include/linux/fs.h:1262` | 这个 file 的操作表；socket 的 file 指向 `socket_file_ops`（`net/socket.c:156`），其中 `.release = sock_close`（`net/socket.c:167`） |
| `struct file` | `private_data` | `include/linux/fs.h:1264` | 对 socket 的 file，存的是 `struct socket *`（`net/socket.c:493` 写入，`net/socket.c:533` 读出） |
| `struct socket` | `file` | `include/linux/net.h:123` | 反向指针，回到 file |
| `struct socket` | `sk` | `include/linux/net.h:124` | 指向协议层的连接记录 `struct sock` |
| `struct socket` | `ops` | `include/linux/net.h:125` | 协议族的操作表；TCP 的 `release` 是 `inet_release`（`net/ipv4/af_inet.c:1069`） |
| `struct socket_alloc` | `socket`、`vfs_inode` | `include/net/sock.h:1530-1533` | socket 和 inode 分配在同一块内存里，所以 `SOCKET_I(inode)`（`include/net/sock.h:1535`）用 `container_of` 就能从 inode 找到 socket |
| `struct sock` | `sk_socket` | `include/net/sock.h:455` | 反向指针，回到 socket；孤儿化时被置 NULL |
| `struct sock` | `sk_wq` | `include/net/sock.h:442` | 唤醒进程用的等待队列，指向 `socket->wq`；孤儿化时被置 NULL |
| `struct sock_common` | `skc_refcnt`（`sk_refcnt`） | `include/net/sock.h:225` | 引用计数；`sock_init_data_uid` 里设为 1（`net/core/sock.c:3762`） |
| `struct sock_common` | `skc_state`（`sk_state`） | `include/net/sock.h:173` | 连接的状态（ESTABLISHED、FIN_WAIT1 等） |
| `struct sock` | `sk_receive_queue` / `sk_write_queue` / `tcp_rtx_queue` | `include/net/sock.h:406` / `486` / `484` | 接收队列、还没发出去的发送队列、发出去等确认的重发队列（红黑树） |
| `struct sock` | `sk_shutdown`、`sk_lingertime` | `include/net/sock.h:534`、`535` | 两个方向关了没有；SO_LINGER 设的时间 |
| `struct tcp_sock` | `write_seq` / `snd_nxt` / `snd_una` | `include/linux/tcp.h:269` / `304` / `305` | 应用写到的末尾 / 下一个要发的序号 / 第一个没被确认的序号。`SIOCOUTQ` 是前者减后者（`net/ipv4/tcp.c:675`），`SIOCOUTQNSD` 是 `write_seq - snd_nxt`（`net/ipv4/tcp.c:684-685`） |
| `struct proto`（`tcp_prot`） | `close`、`disconnect`、`obj_size` | `net/ipv4/tcp_ipv4.c:3419`、`3422`、`3457` | `close = tcp_close`，`disconnect = tcp_disconnect`，每条连接分配 `sizeof(struct tcp_sock)` 这么大的一块 |


`struct socket` 的完整定义：

`include/linux/net.h:116-128`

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

`struct file` 开头几个字段：

`include/linux/fs.h:1259-1265`

```c
struct file {
	spinlock_t			f_lock;
	fmode_t				f_mode;
	const struct file_operations	*f_op;
	struct address_space		*f_mapping;
	void				*private_data;
	struct inode			*f_inode;
```

`tcp_sock` 一层套一层：每一层的第一个成员就是里面那一层，所以同一块内存的起始地址同时是 `tcp_sock`、`inet_connection_sock`、`inet_sock`、`sock` 的地址。

`include/linux/tcp.h:203-204`

```c
	/* inet_connection_sock has to be the first member of tcp_sock */
	struct inet_connection_sock	inet_conn;
```

`include/net/inet_connection_sock.h:83-84`

```c
	/* inet_sock has to be the first member! */
	struct inet_sock	  icsk_inet;
```

`include/net/inet_sock.h:219-220`

```c
	/* sk and pinet6 has to be the first two members of inet_sock */
	struct sock		sk;
```

`tcp_sk()` 就是 `container_of_const`，从 `sock` 的地址倒推出外层 `tcp_sock` 的地址，没有任何运行时代价：

`include/linux/tcp.h:551-551`

```c
#define tcp_sk(ptr) container_of_const(ptr, struct tcp_sock, inet_conn.icsk_inet.sk)
```

`inet_csk()` 用同一个办法取 `inet_connection_sock`（`include/net/inet_connection_sock.h:152`），`inet_sk()` 取 `inet_sock`（`include/net/inet_sock.h:362`）。


## 主路径

调用链（close 一个 TCP socket 的 fd）：

```
close(fd)
  close_fd                      fs/file.c:734        把 fd 数组里的这一格清空，拿到 file
  filp_close                    fs/file.c:745 调用（定义不在手头的源码里，见待核）
  fput / __fput                 fs/file_table.c:543 / 443   最后一个引用走了以后
    file->f_op->release         fs/file_table.c:468-469     即 sock_close
  sock_close                    net/socket.c:1453
  __sock_release                net/socket.c:653            ops->release(sock)，然后 sock->sk = NULL
  inet_release                  net/ipv4/af_inet.c:419      算 timeout，调 sk->sk_prot->close
  tcp_close                     net/ipv4/tcp.c:3347         加锁，调 __tcp_close，解锁，sock_put
  __tcp_close                   net/ipv4/tcp.c:3175         决定发 FIN 还是发 RST；孤儿化；要不要当场销毁
  inet_csk_destroy_sock         net/ipv4/inet_connection_sock.c:1259   最后一次 sock_put
  sk_free                       net/core/sock.c:2426
```

第一段：fd 到 socket。`close_fd` 只管把 fd 数组里的指针清掉并交给 `filp_close`；file 到 socket 靠 `private_data`，socket 到连接记录靠 `socket->sk`。

`fs/file.c:734-746`

```c
int close_fd(unsigned fd)
{
	struct files_struct *files = current->files;
	struct file *file;

	spin_lock(&files->file_lock);
	file = file_close_fd_locked(files, fd);
	spin_unlock(&files->file_lock);
	if (!file)
		return -EBADF;

	return filp_close(file, files);
}
```

这一段做的事：持锁把 `fdt->fd[fd]` 置空，再把 file 交出去做收尾。fd 号这一格马上可以被别的 open 复用，和连接记录还在不在没有关系。

`net/socket.c:1453-1457`

```c
static int sock_close(struct inode *inode, struct file *filp)
{
	__sock_release(SOCKET_I(inode), inode);
	return 0;
}
```

`net/socket.c:653-678`

```c
static void __sock_release(struct socket *sock, struct inode *inode)
{
	const struct proto_ops *ops = READ_ONCE(sock->ops);

	if (ops) {
		struct module *owner = ops->owner;

		if (inode)
			inode_lock(inode);
		ops->release(sock);
		sock->sk = NULL;
		if (inode)
			inode_unlock(inode);
		sock->ops = NULL;
		module_put(owner);
	}

	if (sock->wq.fasync_list)
		pr_err("%s: fasync list not empty!\n", __func__);

	if (!sock->file) {
		iput(SOCK_INODE(sock));
		return;
	}
	WRITE_ONCE(sock->file, NULL);
}
```

`sock_close` 从 inode 找到 socket，调 `__sock_release`；后者调协议族的 `release`（TCP 是 `inet_release`），然后把 `sock->sk` 置 NULL。从这一行开始，socket 这一头（`struct socket` 和 file、inode）已经和连接记录断开了：`socket` 结构随 file 释放，`struct sock` 靠自己的引用计数继续存在。

`net/ipv4/af_inet.c:439-444`

```c
		timeout = 0;
		if (sock_flag(sk, SOCK_LINGER) &&
		    !(current->flags & PF_EXITING))
			timeout = sk->sk_lingertime;
		sk->sk_prot->close(sk, timeout);
		sock->sk = NULL;
```

`inet_release` 里 `timeout` 默认 0，只有设了 SO_LINGER 且进程不在退出时才用 `sk_lingertime`。这个 `timeout` 只管 `__tcp_close` 里 `sk_stream_wait_close` 要不要等（`net/core/stream.c:100-114`：`timeout` 为 0 就什么都不等）。

第二段：`__tcp_close` 里的分支和孤儿化。按顺序有这几步：

`net/ipv4/tcp.c:3217-3229`

```c
	if (unlikely(tcp_sk(sk)->repair)) {
		sk->sk_prot->disconnect(sk, 0);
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

先看读队列里有没有没读走的数据：有就发 RST（`data_was_unread`），这是 RFC 2525 2.17 说的情形；其次才是 SO_LINGER 为 0 的情形，调 `sk->sk_prot->disconnect`，即 `tcp_disconnect`；再其次才是正常的发 FIN。本次改的就是第三个分支（SO_LINGER 为 0）的条件。

`net/ipv4/tcp.c:3262-3278`

```c
	sk_stream_wait_close(sk, timeout);

adjudge_to_death:
	state = sk->sk_state;
	sock_hold(sk);
	sock_orphan(sk);

	local_bh_disable();
	bh_lock_sock(sk);
	/* remove backlog if any, without releasing ownership. */
	__release_sock(sk);

	tcp_orphan_count_inc();

	/* Have we already been destroyed by a softirq or backlog? */
	if (state != TCP_CLOSE && sk->sk_state == TCP_CLOSE)
		goto out;
```

`sock_hold` 给连接记录加一个引用（计数从 1 变 2），然后 `sock_orphan` 把它和 socket 摘开：

`include/net/sock.h:2123-2130`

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

孤儿化做了三件事：置 `SOCK_DEAD`，`sk_socket` 置 NULL，`sk_wq` 置 NULL。从此没有进程能通过 fd 找到这条连接，也没有进程会被它唤醒。`tcp_orphan_count_inc`（`include/net/tcp.h:58-61`）给全机的孤儿计数加一，`/proc/net/sockstat` 的 `orphan` 读的就是它的总和（`net/ipv4/proc.c:57-62`）。

`net/ipv4/tcp.c:3327-3341`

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

如果走到这里时状态已经是 CLOSE，就当场销毁；否则连接记录留下（`Otherwise, socket is reprieved until protocol close.`），由后面收到的包推进状态，走到 CLOSE 时再销毁。

第三段：孤儿最后怎么被释放。`tcp_close` 的收尾先放掉自己那份引用：

`net/ipv4/tcp.c:3347-3355`

```c
void tcp_close(struct sock *sk, long timeout)
{
	lock_sock(sk);
	__tcp_close(sk, timeout);
	release_sock(sk);
	if (!sk->sk_net_refcnt)
		inet_csk_clear_xmit_timers_sync(sk);
	sock_put(sk);
}
```

此时引用计数是 1（`sock_hold` 加的 1 被这里的 `sock_put` 抵掉，剩下 `sock_init_data_uid` 设的那个 1）。这最后一个引用由销毁函数放：

`net/ipv4/inet_connection_sock.c:1270-1278`

```c
	sk->sk_prot->destroy(sk);

	sk_stream_kill_queues(sk);

	xfrm_sk_free_policy(sk);

	tcp_orphan_count_dec();

	sock_put(sk);
```

`sock_put` 把计数减到 0，调 `sk_free`（`include/net/sock.h:2004-2008`，`net/core/sock.c:2426-2434`；若还有包在发送路径上没释放，`sk_free` 只减 `sk_wmem_alloc`，真正的 `__sk_free` 推迟到最后一个包释放时）。谁来调 `inet_csk_destroy_sock`：状态走到 CLOSE 时，`tcp_done` 在对象已经是孤儿（`SOCK_DEAD`）的情况下调它：

`net/ipv4/tcp.c:5073-5083`

```c
	tcp_set_state(sk, TCP_CLOSE);
	tcp_clear_xmit_timers(sk);
	if (req)
		reqsk_fastopen_remove(sk, req, false);

	WRITE_ONCE(sk->sk_shutdown, SHUTDOWN_MASK);

	if (!sock_flag(sk, SOCK_DEAD))
		sk->sk_state_change(sk);
	else
		inet_csk_destroy_sock(sk);
```

`tcp_done` 的调用者包括收包路径（FIN 握完、收到 RST，`tcp_done_with_error`，`net/ipv4/tcp_input.c:4890-4901`）和重发超时（`tcp_write_err`，`net/ipv4/tcp_timer.c:76-80`），也就是软中断或定时器，而不是任何进程。孤儿能活多久：

- FIN-WAIT-2 状态的孤儿，由 `tcp_fin_timeout` 管（`__tcp_close` 里 `tcp_fin_time(sk)`，`net/ipv4/tcp.c:3303-3311`；文档 `Documentation/networking/ip-sysctl.rst:516-522`）；
- 全机孤儿数有上限 `sysctl_tcp_max_orphans`，初值是 `ehash_mask + 1` 的一半（`net/ipv4/tcp.c:5338-5339`），超了以后 `tcp_check_oom` 为真，`__tcp_close` 会直接发 RST 销毁（`net/ipv4/tcp.c:3314-3320`；文档 `Documentation/networking/ip-sysctl.rst:607-616`）；
- 数据没发完时，它靠重发定时器和对方窗口继续发，直到发完、握完或者重发超时放弃。

第四段：`tcp_disconnect`，本次让每次 close 都走的那条路。

`net/ipv4/tcp.c:3409-3421`

```c
	if (old_state != TCP_CLOSE)
		tcp_set_state(sk, TCP_CLOSE);

	/* ABORT function of RFC793 */
	if (old_state == TCP_LISTEN) {
		inet_csk_listen_stop(sk);
	} else if (unlikely(tp->repair)) {
		WRITE_ONCE(sk->sk_err, ECONNABORTED);
	} else if (tcp_need_reset(old_state)) {
		tcp_send_active_reset(sk, gfp_any(), SK_RST_REASON_TCP_STATE);
		WRITE_ONCE(sk->sk_err, ECONNRESET);
	} else if (tp->snd_nxt != tp->write_seq &&
		   (1 << old_state) & (TCPF_CLOSING | TCPF_LAST_ACK)) {
```

`tcp_set_state(sk, TCP_CLOSE)` 同时把连接记录从哈希表里摘掉并释放端口（`net/ipv4/tcp.c:3047-3055`）。`tcp_need_reset`（`net/ipv4/tcp.c:3360-3365`）对 ESTABLISHED、CLOSE_WAIT、FIN_WAIT1、FIN_WAIT2、SYN_RECV 为真，于是发 `tcp_send_active_reset`；接着 `tcp_write_queue_purge`（`net/ipv4/tcp.c:3436`）把发送队列和重发队列整个丢掉。所以"没发出去的数据"在这一步就没了。

## 改的那一处

文件 `net/ipv4/tcp.c`，函数 `__tcp_close`，`net/ipv4/tcp.c:3225`。原来：

```
	} else if (sock_flag(sk, SOCK_LINGER) && !sk->sk_lingertime) {
```

改成：

```
	} else if ((sock_flag(sk, SOCK_LINGER) && !sk->sk_lingertime) ||
		   /* tcp-lab 01: ... */
		   !net_eq(sock_net(sk), &init_net)) {
```

为什么改这一行就够：上面三个分支里，`repair` 和 `data_was_unread` 排在前面，原来的行为不变；本分支体内先 `disconnect`（发 RST、清队列、状态变 CLOSE），然后顺着往下走 `sk_stream_wait_close`（`timeout` 为 0 不等）、`adjudge_to_death`，`state` 是 CLOSE，走到 `net/ipv4/tcp.c:3327` 的 `inet_csk_destroy_sock`，当场销毁。不会进入 FIN 那条分支，也就不会再有孤儿。

同一件事别处有没有把关：

- `tcp_close` 只有 `tcp_prot.close` 一个入口（`net/ipv4/tcp_ipv4.c:3419`）；在手头的源码里再没有别处调用 `__tcp_close` / `tcp_close`（grep 过 `net`、`include`）。mptcp 不在手头的源码里（待核）。
- 监听 socket（`TCP_LISTEN`）在 `net/ipv4/tcp.c:3183-3190` 就直接 `goto adjudge_to_death`，不经过这个分支，行为不变。
- 已经是 CLOSE 的（比如对方先 RST 过）在 `net/ipv4/tcp.c:3207-3208` 直接跳走，不受影响。
- 孤儿数上限、`tcp_fin_timeout` 这些是孤儿存在以后才起作用的把关，本改动让孤儿根本不产生，所以留着不动。

副作用：

- 限定了 `!net_eq(sock_net(sk), &init_net)`，只在非初始网络命名空间的连接上生效；虚拟机自己的 ssh 在初始命名空间，不受影响。
- 命名空间里的所有 close 都变成 RST：server 一侧在 `read` 到 0 之后 close，状态是 CLOSE_WAIT，也会发 RST 而不是 FIN。对 client 已经走了的实验没有影响。
- `tcp_disconnect` 路径本来就被 SO_LINGER=0 的程序用，是走得通的路径，所以不会让内核崩。
- 计数：走这条分支会 `NET_INC_STATS(... LINUX_MIB_TCPABORTONDATA)`（`net/ipv4/tcp.c:3228`），`nstat` 里 `TcpExtTCPAbortOnData` 加 1。

编译要注意的：用到 `sock_flag`、`sock_net`、`net_eq`、`init_net`。`tcp.c` 已经包含 `net/tcp.h`、`net/sock.h`（`net/ipv4/tcp.c:274`、`281`），`init_net` 声明在 `include/net/net_namespace.h:209`，`net_eq` 两个参数都是 `const struct net *`（`include/net/net_namespace.h:302`、`332`，一个在开 CONFIG_NET_NS 时，一个在没开时），`sock_net(sk)` 在同一个函数 3221 行已经在用。`net/ipv4/tcp.c` 里其他地方已经直接用 `init_net`（`net/ipv4/tcp.c:5347`），不需要新的头文件。补丁里新增的注释放在条件表达式中间，C 语法允许。

## 实验设计

拓扑：client（10.0.1.2）— router（10.0.1.1 / 10.0.2.1，开转发）— server（10.0.2.2），两段 veth，router 两个出口各加 `netem delay 10ms`，往返约 20 毫秒（预计，不含处理时间）。

程序：

- `slow_server.c`：listen 9000，accept 之后每次 `read` 16 KB、`usleep(5000)`，读到 EOF 或出错就停，打印读到的字节数和结束原因。
- `bulk_client.c`：连上以后用 `SO_SNDBUFFORCE` 把发送缓冲区设到 4 MB（`net.core.wmem_max` 默认只允许 212992，不绕开的话 `write` 2 MB 会因为缓冲区满而等 server 读，就不是"写完马上 close"了），一口气 `write` 2097152 字节，用 `SIOCOUTQ`、`SIOCOUTQNSD` 量一下还有多少没确认、多少没发出去，然后 `close`，进程再活 3 秒。
- `trace.bt`：bpftrace 在 `tcp_close` 和 `inet_csk_destroy_sock` 上各挂一个 fentry，后者带内核栈，看销毁是不是从 `__tcp_close` 里调的。

步骤（`run.sh <base|mod>`）：搭拓扑 → 起 bpftrace 和 tcpdump（抓 FIN/RST）→ 起 server → 起 client → close 之后 0.2 秒看 client 一侧的 `ss -tanpoemi`、`/proc/net/sockstat`、`nstat` → 等 server 读完 → 1 秒后再看一遍 → 整个实验再跑两遍（不带跟踪）看稳定性。

预计（都是预计，没有跑过）：

| 量 | 没改的内核 | 改过的内核 |
|---|---|---|
| 线上 | 有 FIN，没有 RST | 有 RST，没有 FIN |
| close 之后 client 一侧到 9000 的连接数 | 1，状态 FIN-WAIT-1，没有 `users:` | 0 |
| `orphan`（sockstat） | 至少 1 | 0 |
| `TcpExtTCPAbortOnData` | 0 | 1 |
| server 读到的字节数 | 2097152，结束原因 eof | 小得多，结束原因 ECONNRESET |
| `destroy_sock` 的调用栈 | client 那条不是从 `__tcp_close` 里调的（是收包路径，`tcp_done`） | 是从 `__tcp_close` 里调的 |

server 读到多少的算例：client 的 `write` 在一次系统调用里把 2097152 字节拷进发送队列，几毫秒就结束；握手完成后初始拥塞窗口是 `TCP_INIT_CWND` 个包（10 个，`include/net/tcp.h:271`），往返约 20 毫秒，ACK 还没回来时最多发 10 个 MSS。MSS 按 MTU 1500 减 IP 头 20、TCP 头 20、时间戳选项 12 = 1448，所以 close 时已经发出去的约 10 x 1448 = 14480 字节（预计）；`SIOCOUTQNSD` 预计约 2097152 - 14480 = 2082672。改过的内核里，已经发出去的这些先到 server（链路按序，不丢），RST 随后到，server 的 `read` 先把接收队列里的数据读完（`tcp_recvmsg_locked` 先扫接收队列，`net/ipv4/tcp.c:2756-2773`，队列空了才看 `sk_err`，`net/ipv4/tcp.c:2797-2800`；`tcp_done_with_error` 没有清接收队列，`net/ipv4/tcp_input.c:4890-4901`），再返回 ECONNRESET。所以 `server_total` 预计约等于 close 那一刻的 `client_written - client_notsent_at_close`。没改的内核里 server 要 2097152 / (16384 B / 约 5 毫秒) 约 0.64 秒读完（只算睡眠，不含读和窗口等待），所以实际耗时会更长。

会干扰结果的因素：

- veth 上大包不拆：开了 TSO/GSO 以后 tcpdump 看到的"包"可能是几万字节，`SIOCOUTQNSD` 的数就不一定是 14480 的整倍数，窗口是按 MSS 数的。
- 初始窗口里实际能发多少还和 `tcp_sendmsg` 的推送时机、TSO 的拆分有关；所以 14480 只是量级预计，以日志里量到的 `client_notsent_at_close` 为准。
- `write` 2 MB 的拷贝时间（几毫秒）如果比往返时间长，ACK 会提前回来，窗口会增大，已发出去的比 14480 多。
- 发送缓冲区靠 `SO_SNDBUFFORCE`，需要 root；在 `bulk_client` 里 setsockopt 失败只会打印错误，`write` 会因为缓冲区满阻塞。
- 前一次实验留下的连接会干扰计数，所以每次先 `ss -K` 再删命名空间。

## 不这样做还能怎么做

1. 把它去掉（本次实验）：close 就是 abort，不留孤儿。违反 C7·进程不一定在场（进程已经走了，没人替它把没发完的数据发完、把 FIN 握完），也违反 C2·到的次序不保证 和 C6·两端只能靠包对齐状态 的一部分（没发出去的数据在对方看来就是连接突然被重置，对方分不清是"数据发完了"还是"出错了"）。
2. 让 close 阻塞到发完（`SO_LINGER` 带非零时间，`inet_release` 里 `timeout = sk->sk_lingertime`，`net/ipv4/af_inet.c:439-442`，`__tcp_close` 里 `sk_stream_wait_close(sk, timeout)`，`net/ipv4/tcp.c:3262`）。代价：进程要等，卡在 close 上；`timeout` 到了仍然要孤儿化（`adjudge_to_death`），所以只是把孤儿存在的窗口缩短、没有取消。7.0 里这是现成的选项，不是默认。
3. 把没发完的数据和状态交给别的"持有者"（比如一个独立的守护进程接管 fd）。内核里没有这条路：`__tcp_close` 的孤儿化就是把"接管者"换成内核自己。现实里谁这么做过：凭记忆，待核（有的用户态协议栈把连接状态保存在进程外，但这里没有手头的资料）。

## 对上哪条硬条件

主要是 C7·进程不一定在场：连接的生命期不能跟着进程走，所以连接记录要能脱离 fd 独立存在（孤儿）；同时 C8·一台机器上很多程序 决定了孤儿要有全机上限（`tcp_max_orphans`）和 `tcp_fin_timeout` 这些防止堆积的把关。数据要发完、FIN 要握完又牵涉 C6·两端只能靠包对齐状态。

## 待核

- `filp_close` 的定义（`fs/open.c`）、`fput` 之后到 `__fput` 的实际调度（task_work）不在手头的源码里，这条链我只核对了 `fs/file.c:745` 的调用点和 `fs/file_table.c:443-469`、`519-543` 的存在，没有读 `filp_close` 本身。
- mptcp（`net/mptcp`）不在手头的源码里，不知道它的 close 会不会调到 `tcp_close` 或 `__tcp_close`。本实验不用 mptcp。
- 14480 字节这个量级预计要在虚拟机里量过才知道；尤其是 `write` 2 MB 的拷贝耗时、TSO 是否让第一窗多发。
- `SO_SNDBUFFORCE` 开到 4 MB 以后，2 MB 数据按 `skb` 的 `truesize` 记账是否都装得下，没有算过；如果装不下，`write` 会阻塞，`client_write_ms` 会明显变大，实验步骤要改。
- 改过的内核里 server 一侧的 close（CLOSE_WAIT 状态）也会走 RST 分支；server 的 `read` 先读到 ECONNRESET，状态已是 CLOSE，不受影响，但没有跑过。
- 没有用 `ss -K`/`SO_LINGER` 做对照实验；如需验证"改的行为和 SO_LINGER=0 一致"，可以在没改的内核上加一步 `setsockopt(SO_LINGER, {1,0})`，本次没做。
