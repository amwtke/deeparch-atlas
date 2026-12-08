# 00 walk：从 socket() 到 close()，echo 那次实验在源码里走一遍

这份记录是第五篇开头一节的材料。读者先沿着一条线把 7.0 的源码走通一遍，再去读后面十二节。线就是第一篇的 echo 实验：服务端 socket、bind、listen、accept、read、write、close；客户端 socket、connect、write、read、close。

## 读法和约定

1. 源码是 linux-7.0。每个函数后面的 `文件:行号` 是函数定义那一行。摘录都是原文，出处写在摘录上面一行。
2. 例子取自第一篇：服务端 S03（启动，停在 accept），一次收发 S04（客户端写 `hello\n` 共 6 个字节，服务端原样写回），关闭 S07。线上是 7 个包，再加 3 个关闭用的包。
   - 包 1：S（客户端到服务端）。包 2：S.（服务端到客户端）。包 3：.（客户端到服务端）。
   - 包 4：P. seq 1:7（客户端到服务端，6 字节）。包 5：. ack 7（服务端到客户端）。包 6：P. seq 1:7 ack 7（服务端到客户端，6 字节）。包 7：. ack 7（客户端到服务端）。
   - 关闭：F.（客户端到服务端），F.（服务端到客户端），.（客户端到服务端）。第一篇 §8 S07 和第三篇 §7 都是 3 个包。任务单写的是 4 个，这里按日志取 3 个。
3. 两端在同一个内核里，是两个网络命名空间；中间 router 是第三个命名空间，只做转发（`ip_forward`，net/ipv4/ip_forward.c:83），连接记录里没有它。所以下面说的"客户端的软中断""服务端的软中断"，是同一个内核在不同命名空间里跑同一份代码。
4. 谁在动，分四种：
   - 服务端的程序、客户端的程序：内核在替这个程序跑系统调用，算在它的时间里。
   - 服务端一侧的软中断、客户端一侧的软中断：包到了，收包软中断在跑，不是哪个程序要求的。
5. 三个对象：file（打开了一个东西）、socket（struct socket，哪种协议、等待队列）、sock（struct sock 外面套 inet_sock、inet_connection_sock、tcp_sock，就是前几篇说的连接记录）。
6. 八条硬条件的短名：C1·发包带上指纹、C2·到的次序不保证、C3·延迟不可预知、C4·对方能收多少只有对方知道、C5·路上容量没人报、C6·两端只能靠包对齐状态、C7·进程不一定在场、C8·一台机器上很多程序。
7. 十二个零件的编号和名字：01 objects、02 lookup、03 skb、04 softirq、05 backlog、06 acceptq、07 fastrexmit、08 cwnd、09 sndbuf、10 probe0、11 nagle、12 tso。

下面分 16 步。

## 步骤 1：服务端 socket()：建出三个对象

- 谁在动：服务端的程序，在它自己的时间里。对应 S03。
- 调用链：
  - `SYSCALL_DEFINE3(socket)` net/socket.c:1759 → `__sys_socket` net/socket.c:1742 → `__sys_socket_create` net/socket.c:1685 → `sock_create` net/socket.c:1661 → `__sock_create` net/socket.c:1534
  - `__sock_create` 里先 `sock_alloc` net/socket.c:632（建 struct socket，它和一个 inode 是一块），再 `pf->create`（net/socket.c:1605），对 IPv4 就是 `inet_create` net/ipv4/af_inet.c:260
  - `inet_create` 在 `inetsw` 表里找到 SOCK_STREAM、IPPROTO_TCP 那一行（net/ipv4/af_inet.c:1169-1176：`.prot = &tcp_prot`，`.ops = &inet_stream_ops`），把 `sock->ops` 设成 `inet_stream_ops`（net/ipv4/af_inet.c:326）
  - `sk_alloc` net/core/sock.c:2296 → `sk_prot_alloc` net/core/sock.c:2231：从 `tcp_prot` 的专用内存池里取一块 `struct tcp_sock` 大小的内存（`.obj_size = sizeof(struct tcp_sock)`，net/ipv4/tcp_ipv4.c:3457）
  - `sock_init_data` net/core/sock.c:3767 → `sock_init_data_uid` net/core/sock.c:3696：把 socket 和 sock 互相指上
  - `sk->sk_prot->init` 即 `tcp_v4_init_sock` net/ipv4/tcp_ipv4.c:2468 → `tcp_init_sock` net/ipv4/tcp.c:429：填 TCP 自己的初值
  - 回到 `__sys_socket`：`sock_map_fd` net/socket.c:504 → `get_unused_fd_flags` fs/file.c:620（挑 fd 号）、`sock_alloc_file` net/socket.c:476 → `alloc_file_pseudo` fs/file_table.c:372（建 file）、`fd_install` fs/file.c:680（把 file 放进 fd 表）
- 改了连接记录的哪些字段（这时 sock 刚出生）：
  - `sk_state` = TCP_CLOSE（net/core/sock.c:3706）；`sk_socket` 指向 socket、`sk_wq` 指向 `socket->wq`、`socket->sk` 指向 sock（net/core/sock.c:3708、3714、3715）。
  - 回调：`sk_state_change` = `sock_def_wakeup`、`sk_data_ready` = `sock_def_readable`（net/core/sock.c:3721-3722）。后面叫醒程序都走这两个函数指针。
  - `tcp_init_sock` 里：`icsk_rto` = `TCP_TIMEOUT_INIT`（net/ipv4/tcp.c:441，值是 1 秒，include/net/tcp.h:169）；`snd_cwnd` 设成 `TCP_INIT_CWND`（net/ipv4/tcp.c:457，值是 10，include/net/tcp.h:271）；`sk_sndbuf`、`sk_rcvbuf` 设成 `tcp_wmem[1]`、`tcp_rmem[1]`（net/ipv4/tcp.c:481-482）；`sk_write_space` = `sk_stream_write_space`（net/ipv4/tcp.c:476）；`tcp_init_xmit_timers` 把三个定时器的到点函数挂好。
  - file：`f_op` 是 `socket_file_ops`（net/socket.c:485），`private_data` 指向 socket（net/socket.c:493）。socket 的 `file` 指回 file（net/socket.c:492）。
  - 这时没有包发出，也没有进任何查找表。
- 最要紧的一小段：socket 和 sock 是在这里互相指上的；fd 到 socket 的反方向，由 `sock_from_file` 一步取出 `private_data`。

net/core/sock.c:3706-3715
```c
	sk->sk_state		=	TCP_CLOSE;
	sk->sk_use_task_frag	=	true;
	sk_set_socket(sk, sock);

	sock_set_flag(sk, SOCK_ZAPPED);

	if (sock) {
		sk->sk_type	=	sock->type;
		RCU_INIT_POINTER(sk->sk_wq, &sock->wq);
		sock->sk	=	sk;
```

net/socket.c:530-533
```c
struct socket *sock_from_file(struct file *file)
{
	if (likely(file->f_op == &socket_file_ops))
		return file->private_data;	/* set in sock_alloc_file */
```

  白话：第一段是 sock 初始化时的几行：状态先是 CLOSE，sock 记下它属于哪个 socket，socket 记下它的 sock，等待队列用的是 socket 里自带的那个（`socket->wq`）。第二段是以后每个系统调用从 fd 找到 socket 用的函数：fd 表里取到 file，看 `f_op` 是不是 `socket_file_ops`，是就把 `private_data` 当 socket。所以 fd → file → socket → sock 是四次指针跳转，每一跳在不同的结构体里（file 的 `private_data`、socket 的 `sk`）。
- 为什么是三个对象：因为 C7·进程不一定在场（fd 随进程消失，连接记录不能跟着消失）；要解决的是"程序走了以后还要重发、还要接对方的结束包"；所以 sock 单独成一个对象，寿命和 file 分开。第 15、16 步能看到这两个寿命各在哪里结束。
- 用到的零件：01 objects（三个对象怎么建、怎么互相指）。08 cwnd（初始窗口 `TCP_INIT_CWND`，这时只是 `tcp_init_sock` 里设的初值，握手完成时 `tcp_init_transfer` 还会再设一次，见步骤 6）。09 sndbuf（`sk_sndbuf` 的初值）。

## 步骤 2：服务端 bind() 和 listen()：占住端口，登记成"等连接的"

- 谁在动：服务端的程序，在它自己的时间里。对应 S03。
- 调用链：
  - bind：`SYSCALL_DEFINE3(bind)` net/socket.c:1908 → `__sys_bind` net/socket.c:1888（`sock_from_file` 取 socket）→ `__sys_bind_socket` net/socket.c:1866 → `sock->ops->bind` 即 `inet_bind` net/ipv4/af_inet.c:473 → `inet_bind_sk` net/ipv4/af_inet.c:450 → `__inet_bind` net/ipv4/af_inet.c:479 → `sk->sk_prot->get_port` 即 `inet_csk_get_port` net/ipv4/inet_connection_sock.c:501（net/ipv4/af_inet.c:544 调用）
  - listen：`SYSCALL_DEFINE2(listen)` net/socket.c:1946 → `__sys_listen` net/socket.c:1932 → `__sys_listen_socket` net/socket.c:1918（把 backlog 压到 `somaxconn` 以内，net/socket.c:1921-1925）→ `sock->ops->listen` 即 `inet_listen` net/ipv4/af_inet.c:238 → `__inet_listen_sk` net/ipv4/af_inet.c:199（`sk_max_ack_backlog` = backlog，net/ipv4/af_inet.c:207）→ `inet_csk_listen_start` net/ipv4/inet_connection_sock.c:1322 → `sk->sk_prot->hash` 即 `inet_hash` net/ipv4/inet_hashtables.c:781
- 改了连接记录的哪些字段：
  - bind：`inet_num` = 9000（`snum`，net/ipv4/af_inet.c:515）、`inet_rcv_saddr` 和 `inet_saddr` = 0.0.0.0（net/ipv4/af_inet.c:537）、`inet_sport` = 9000（net/ipv4/af_inet.c:564）；端口记进按端口找的表里（`get_port` 的工作）。
  - listen：`sk_max_ack_backlog` = 16（echo_server 传的数，再被 `somaxconn` 封顶）；`sk_ack_backlog` = 0；`icsk_accept_queue`（struct request_sock_queue，include/net/request_sock.h:177）被初始化，里面 `rskq_accept_head`、`rskq_accept_tail` 是空的，`qlen` 是 0；`sk_state` 从 CLOSE 变成 LISTEN；`inet_hash` 看到状态是 LISTEN，把它放进"监听表"（`inet_lhash2_bucket_sk`，net/ipv4/inet_hashtables.c:797），不放进"连接表"（ehash）。
- 最要紧的一小段：bind 里"能不能占这个端口"由 `get_port` 决定；listen 里状态先改成 LISTEN，再 `get_port`，再 `hash`，三步完成以后握手包才找得到它。

net/ipv4/af_inet.c:541-544
```c
	/* Make sure we are allowed to bind here. */
	if (snum || !(inet_test_bit(BIND_ADDRESS_NO_PORT, sk) ||
		      (flags & BIND_FORCE_ADDRESS_NO_PORT))) {
		err = sk->sk_prot->get_port(sk, snum);
```

net/ipv4/inet_connection_sock.c:1332-1334
```c
	reqsk_queue_alloc(&icsk->icsk_accept_queue);

	sk->sk_ack_backlog = 0;
```

net/ipv4/inet_connection_sock.c:1342-1348
```c
	inet_sk_state_store(sk, TCP_LISTEN);
	err = sk->sk_prot->get_port(sk, inet->inet_num);
	if (!err) {
		inet->inet_sport = htons(inet->inet_num);

		sk_dst_reset(sk);
		err = sk->sk_prot->hash(sk);
```

  白话：第一段是 bind 里的一句：要么指定了端口，要么没有"稍后再选端口"的标志，就去 `get_port` 申请；失败就还给调用者错误（echo 实验里两个程序抢同一个端口，是在这里被拒的）。第二、三段是 listen 的核心：给握手排队用的结构初始化；状态存成 LISTEN；再登记端口；再放进监听表。源码注释写了这个顺序的原因：监听表是最后才进的，所以别人在 `get_port` 验证完成之前看不到这个半成品。
- 为什么 listen 要一个数：因为握手要排队，队列不能无限长（C8·一台机器上很多程序，内存是大家的）；要解决的是"多少个等 accept 的连接算多"；所以 listen 时由程序给一个数，内核再用 `somaxconn` 封顶。这个数在步骤 5、7 里被用到。
- 用到的零件：06 acceptq（`sk_max_ack_backlog`、`sk_ack_backlog`、`icsk_accept_queue` 在这里出生）。02 lookup（监听表和连接表是两张表）。01 objects（同一个 sock，状态从 CLOSE 变 LISTEN）。

## 步骤 3：服务端 accept()：队列空，睡下

- 谁在动：服务端的程序，在它自己的时间里。对应 S03 最后一行（strace 里 `accept(3, NULL, NULL` 没有返回值）。
- 调用链：`SYSCALL_DEFINE3(accept)` net/socket.c:2054 → `__sys_accept4` net/socket.c:2037 → `__sys_accept4_file`（net/socket.c:2008）→ `do_accept` net/socket.c:1951 → `sock_alloc`（net/socket.c:1965，先准备好新的 socket）→ `sock_alloc_file`（net/socket.c:1979，先准备好新的 file）→ `ops->accept` 即 `inet_accept` net/ipv4/af_inet.c:788（net/socket.c:1988）→ `sk->sk_prot->accept` 即 `inet_csk_accept` net/ipv4/inet_connection_sock.c:650 → `inet_csk_wait_for_connect` net/ipv4/inet_connection_sock.c:602
- 改了连接记录的哪些字段：监听那份记录上没有字段变。变的是进程：当前任务被登记进监听 sock 的等待队列（`sk_sleep(sk)`，也就是 `sk->sk_wq->wait`，net/ipv4/inet_connection_sock.c:623），任务状态改成可中断睡眠，然后 `schedule_timeout`。这时 `icsk_accept_queue.rskq_accept_head` 是空的。
- 最要紧的一小段：睡之前先 `release_sock`（把"程序占着"的标记放掉），睡醒再 `lock_sock`；等待用的是"独占唤醒"（`prepare_to_wait_exclusive`），所以一个连接来只叫醒一个等 accept 的程序。

net/ipv4/inet_connection_sock.c:622-628
```c
	for (;;) {
		prepare_to_wait_exclusive(sk_sleep(sk), &wait,
					  TASK_INTERRUPTIBLE);
		release_sock(sk);
		if (reqsk_queue_empty(&icsk->icsk_accept_queue))
			timeo = schedule_timeout(timeo);
		sched_annotate_sleep();
```

  白话：循环里每一轮：登记自己、放锁、如果队列还是空就睡、醒来重新拿锁。放锁很要紧：睡着的时候包到了，软中断要能直接处理，不能被这个睡着的程序挡着（步骤 7、11 里看到这一点）。
- 用到的零件：06 acceptq（`reqsk_queue_empty` 判断队列空）。05 backlog（睡的时候放锁，这是软中断能直接处理包的前提）。01 objects（accept 先备好新的 file 和 socket，此时它们还没有连接记录）。

## 步骤 4：客户端 socket() 和 connect()：发出第一个包

- 谁在动：客户端的程序，在它自己的时间里。对应 S04 包 1。
- 调用链：
  - socket()：和步骤 1 同一条链（客户端的程序没有调 bind）。
  - connect：`SYSCALL_DEFINE3(connect)` net/socket.c:2111 → `__sys_connect` net/socket.c:2095 → `__sys_connect_file` net/socket.c:2072 → `sock->ops->connect` 即 `inet_stream_connect` net/ipv4/af_inet.c:750（`lock_sock`）→ `__inet_stream_connect` net/ipv4/af_inet.c:632 → `sk->sk_prot->connect` 即 `tcp_v4_connect` net/ipv4/tcp_ipv4.c:222
  - `tcp_v4_connect` 里：路由 `ip_route_connect`（net/ipv4/tcp_ipv4.c:248）→ 记下对方地址端口 → `tcp_set_state(SYN_SENT)`（net/ipv4/tcp_ipv4.c:306）→ `inet_hash_connect` net/ipv4/inet_hashtables.c:1231 → `__inet_hash_connect` net/ipv4/inet_hashtables.c:1035（挑本端端口、放进连接表）→ `secure_tcp_seq_and_ts_off` net/core/secure_seq.c:108 算起始编号（net/ipv4/tcp_ipv4.c:329-335）→ `tcp_connect` net/ipv4/tcp_output.c:4296
  - `tcp_connect` 里：`tcp_connect_init` net/ipv4/tcp_output.c:4104 → `tcp_stream_alloc_skb`（net/ipv4/tcp_output.c:4361）→ `tcp_init_nondata_skb`（打上 SYN 标志，net/ipv4/tcp_output.c:4368）→ `tcp_connect_queue_skb` net/ipv4/tcp_output.c:4179（SYN 占一个编号）→ `tcp_transmit_skb` net/ipv4/tcp_output.c:1708 → `__tcp_transmit_skb` net/ipv4/tcp_output.c:1512 → `ip_queue_xmit` ……（出包这一段在步骤 10 细看）→ `tcp_reset_xmit_timer`（重发定时器，net/ipv4/tcp_output.c:4394）
  - 回到 `__inet_stream_connect`：`sock->state` 设成 SS_CONNECTING，状态是 SYN_SENT，于是 `inet_wait_for_connect` net/ipv4/af_inet.c:604 睡下。
- 改了连接记录的哪些字段：
  - `sk_state`：CLOSE → SYN_SENT。
  - `inet_daddr`、`inet_dport` = 10.0.2.2、9000（net/ipv4/tcp_ipv4.c:285-286 一带，`sk_daddr_set` 和 `inet_dport = usin->sin_port`）；`inet_sport`、`inet_num` = 内核选的端口（S04 里是 41728，范围默认 32768 到 60999，net/ipv4/af_inet.c:1799）。
  - `write_seq` = 起始编号（net/ipv4/tcp_ipv4.c:334-335），SYN 占一个编号，所以随后 `write_seq` 加 1（`tcp_connect_queue_skb`，net/ipv4/tcp_output.c:4179-4188）；`snd_nxt` = `write_seq`（net/ipv4/tcp_output.c:4380 一带）。
  - 发送重发队列（`tcp_rtx_queue`，一棵红黑树）里多了一个带 SYN 的包的容器（`tcp_rbtree_insert`，net/ipv4/tcp_output.c:4373）；`packets_out` 加 1。
  - 重发定时器挂上，时长是 `icsk_rto`（这时是 1 秒）。
- 最要紧的一小段：状态先改成 SYN_SENT，再选端口并放进连接表，再发 SYN，最后挂重发定时器。

net/ipv4/tcp_ipv4.c:306-307
```c
	tcp_set_state(sk, TCP_SYN_SENT);
	err = inet_hash_connect(tcp_death_row, sk);
```

net/ipv4/tcp_output.c:4368-4371
```c
	tcp_init_nondata_skb(buff, sk, tp->write_seq, TCPHDR_SYN);
	tcp_mstamp_refresh(tp);
	tp->retrans_stamp = tcp_time_stamp_ts(tp);
	tcp_connect_queue_skb(sk, buff);
```

net/ipv4/tcp_output.c:4394-4395
```c
	tcp_reset_xmit_timer(sk, ICSK_TIME_RETRANS,
			     inet_csk(sk)->icsk_rto, false);
```

net/ipv4/af_inet.c:616-618
```c
	while ((1 << sk->sk_state) & (TCPF_SYN_SENT | TCPF_SYN_RECV)) {
		release_sock(sk);
		timeo = wait_woken(&wait, TASK_INTERRUPTIBLE, timeo);
```

  白话：第一段：状态改成 SYN_SENT，然后 `inet_hash_connect`：选端口，把这份记录放进连接表。放进去以后，对方回来的包才找得到它，所以必须在发 SYN 之前。第二段：SYN 也是一个"包的容器"，打上 SYN 标志，占一个编号，放进重发队列当底稿。第三段：给 SYN 上重发定时器，没人回就按 `icsk_rto` 重发。第四段：程序睡在 connect 里的那个循环：只要状态还是 SYN_SENT 或 SYN_RECV 就放锁、睡、醒来再拿锁。放锁的原因和步骤 3 一样。
- 为什么 SYN 也要留底稿：因为 C1·发包带上指纹，SYN 丢了没有人通知，只能靠定时器重发；要解决的是"握手包也可能丢"；所以 SYN 和数据包一样进重发队列、上重发定时器。
- 用到的零件：02 lookup（`inet_hash_connect` 把客户端这份记录放进连接表）。10 probe0（连接身上的定时器：这里第一次挂上重发定时器）。03 skb（SYN 也是一个 sk_buff，放在 `tcp_rtx_queue`）。04 softirq（程序在 connect 里睡着，后面的 2 个包都由软中断处理）。

## 步骤 5：服务端一侧的软中断，收到包 1（SYN）：记一个握到一半的记录，回包 2

- 谁在动：服务端一侧的软中断（包从 router 的网卡出来，进到服务端的网卡）。对应包 1 到达，包 2 发出。
- 调用链：
  - 进来：`veth_xmit` drivers/net/veth.c:347 → `veth_forward_skb` drivers/net/veth.c:320 → `__netif_rx` net/core/dev.c:5704 → `netif_rx_internal` net/core/dev.c:5664 → `enqueue_to_backlog` net/core/dev.c:5345（包放进这个 CPU 的 `input_pkt_queue`，空队列时 `napi_schedule_rps` net/core/dev.c:5256 排上收包软中断）
  - 软中断里：`net_rx_action` net/core/dev.c:7890 → `napi_poll` → `process_backlog` net/core/dev.c:6623 → `__netif_receive_skb` net/core/dev.c:6274 → `__netif_receive_skb_one_core` net/core/dev.c:6173 → `ip_rcv` net/ipv4/ip_input.c:564 → `ip_rcv_finish` net/ipv4/ip_input.c:439 → `dst_input` → `ip_local_deliver` net/ipv4/ip_input.c:250 → `ip_local_deliver_finish` net/ipv4/ip_input.c:229 → `ip_protocol_deliver_rcu` net/ipv4/ip_input.c:189 → `tcp_v4_rcv` net/ipv4/tcp_ipv4.c:2147
  - 查连接：`__inet_lookup_skb` include/net/inet_hashtables.h:486 → `__inet_lookup` include/net/inet_hashtables.h:409 → `__inet_lookup_established` net/ipv4/inet_hashtables.c:527（四个数算格子，查不到）→ `__inet_lookup_listener` net/ipv4/inet_hashtables.c:462（先按"目的地址加端口"查，查不到再按"任意地址加端口"查，net/ipv4/inet_hashtables.c:482-498；这次在第二次查到那份 LISTEN 记录）
  - 处理：状态是 LISTEN，`tcp_v4_rcv` 直接 `tcp_v4_do_rcv` net/ipv4/tcp_ipv4.c:1859（net/ipv4/tcp_ipv4.c:2308-2310，不拿 `bh_lock_sock`）→ `tcp_rcv_state_process` net/ipv4/tcp_input.c:7170（case TCP_LISTEN）→ `icsk_af_ops->conn_request` 即 `tcp_v4_conn_request` net/ipv4/tcp_ipv4.c:1682 → `tcp_conn_request` net/ipv4/tcp_input.c:7640
  - `tcp_conn_request` 里：先判断两处排队（握到一半的队列是否满：net/ipv4/tcp_input.c:7671，握完等 accept 的队列是否满：`sk_acceptq_is_full`，net/ipv4/tcp_input.c:7679）→ `inet_reqsk_alloc` net/ipv4/inet_connection_sock.c:884（net/ipv4/tcp_input.c:7684）→ `tcp_openreq_init` net/ipv4/tcp_input.c:7508（记对方的起始编号）→ 算自己的起始编号（net/ipv4/tcp_input.c:7746，`isn = st.seq`；net/ipv4/tcp_input.c:7769，`snt_isn`）→ `inet_csk_reqsk_queue_hash_add` net/ipv4/inet_connection_sock.c:1164 → `reqsk_queue_hash_req` net/ipv4/inet_connection_sock.c:1144 → `inet_ehash_insert` net/ipv4/inet_hashtables.c:705 → `tcp_v4_send_synack` net/ipv4/tcp_ipv4.c:1182 → `tcp_make_synack` net/ipv4/tcp_output.c:3933 → `ip_build_and_send_pkt` net/ipv4/ip_output.c:151 → …… → `veth_xmit`
- 改了连接记录的哪些字段：
  - 新出现的是一个 `request_sock`（握到一半的记录，include/net/request_sock.h:50；TCP 用的是外面套了一层的 `tcp_request_sock`，include/linux/tcp.h:150），不是 `tcp_sock`。里面：`rsk_listener` 指向监听记录；状态字段 `ireq_state` = TCP_NEW_SYN_RECV（net/ipv4/inet_connection_sock.c:899）；`rcv_isn` = 客户端的起始编号（net/ipv4/tcp_input.c:7515）；`snt_isn` = 服务端自己的起始编号（net/ipv4/tcp_input.c:7769）；`rsk_timer` 是给 SYN-ACK 重发用的定时器（net/ipv4/inet_connection_sock.c:1152-1154）。
  - 这个 `request_sock` 被放进连接表（ehash）里，和以后的连接记录同一张表、同一个格子算法（`inet_ehash_insert` 里 `sk->sk_hash = sk_ehashfn(sk)`，net/ipv4/inet_hashtables.c:715）。
  - 监听记录上：`icsk_accept_queue.qlen` 加 1、`young` 加 1（`reqsk_queue_added`，include/net/request_sock.h:225-229）。`sk_ack_backlog` 不变（它只在握完以后才加）。
- 最要紧的一小段：两个排队的判断，和"先放进表，再发包"的顺序。

net/ipv4/tcp_ipv4.c:2308-2311
```c
	if (sk->sk_state == TCP_LISTEN) {
		ret = tcp_v4_do_rcv(sk, skb);
		goto put_and_return;
	}
```

net/ipv4/tcp_input.c:7793-7801
```c
		    unlikely(!inet_csk_reqsk_queue_hash_add(sk, req))) {
			reqsk_free(req);
			dst_release(dst);
			return 0;
		}
		af_ops->send_synack(sk, dst, &fl, req, &foc,
				    !want_cookie ? TCP_SYNACK_NORMAL :
						   TCP_SYNACK_COOKIE,
				    skb);
```

  白话：第一段：包到了，如果查到的是 LISTEN 记录，就不用拿那把"小锁"，直接处理。因为监听记录上没有数据队列要保护，处理它只会新增握到一半的记录。第二段：握到一半的记录先放进连接表（同时给它挂 SYN-ACK 的重发定时器），放进去了再发 SYN-ACK。顺序不能反：如果先发，对方的第三个包可能比"放进表"还早到，就查不到它了。
- 为什么这时不建 2432 字节的连接记录：因为 C6·两端只能靠包对齐状态，第一个包谁都能发，对方是不是真的存在还没有对上；要解决的是"伪造的 SYN 把内存耗光"；所以只建小的 `request_sock`，等第三个包回来再建大的（步骤 7）。这一条是第三篇 §4.2 的说法，源码里能直接看到的是：这里建的是 `request_sock`，下一步才是 `tcp_sock`。"为了防伪造"这个理由源码里没有写，见待核。
- 用到的零件：02 lookup（连接表查不到、监听表查到；`request_sock` 放进连接表）。04 softirq（整条接收路径都在软中断里）。06 acceptq（两处排队的判断 `inet_csk_reqsk_queue_is_full`、`sk_acceptq_is_full`；握到一半的队列 `qlen` 在这里加 1）。03 skb（包进来的容器、SYN-ACK 的容器）。

## 步骤 6：客户端一侧的软中断，收到包 2（SYN-ACK）：变成 ESTABLISHED，回包 3

- 谁在动：客户端一侧的软中断。对应包 2 到达，包 3 发出。客户端的程序还睡在 connect 里。
- 调用链：
  - 进来：同步骤 5 的接收路径，直到 `tcp_v4_rcv` net/ipv4/tcp_ipv4.c:2147；`__inet_lookup_established` 这次查到了：客户端那份 SYN_SENT 的记录在步骤 4 里放进了连接表。
  - `tcp_v4_rcv` 取 `bh_lock_sock_nested`，看 `sock_owned_by_user(sk)`（net/ipv4/tcp_ipv4.c:2315-2318）：客户端的程序睡在 `inet_wait_for_connect`，它在睡之前 `release_sock` 了，所以"没人占着"，当场处理。
  - `tcp_v4_do_rcv` net/ipv4/tcp_ipv4.c:1859 → `tcp_rcv_state_process` net/ipv4/tcp_input.c:7170（case TCP_SYN_SENT，net/ipv4/tcp_input.c:7212）→ `tcp_rcv_synsent_state_process` net/ipv4/tcp_input.c:6872 → `tcp_ack` net/ipv4/tcp_input.c:4246（SYN 被确认，`tcp_clean_rtx_queue` net/ipv4/tcp_input.c:3602 把 SYN 的底稿从重发队列里删掉，重发定时器随之撤掉）→ `tcp_finish_connect` net/ipv4/tcp_input.c:6753 → `tcp_set_state(ESTABLISHED)` → `tcp_init_transfer` net/ipv4/tcp_input.c:6725 → `sk->sk_state_change`（`sock_def_wakeup` net/core/sock.c:3579，叫醒睡在 connect 里的程序）→ `tcp_send_ack_reflect_ect` net/ipv4/tcp_input.c:4031 → `__tcp_send_ack` net/ipv4/tcp_output.c:4464 → `__tcp_transmit_skb` → `ip_queue_xmit` …… → `veth_xmit`
- 改了连接记录的哪些字段：
  - `sk_state`：SYN_SENT → ESTABLISHED（net/ipv4/tcp_input.c:6759）。
  - `rcv_nxt` = 服务端起始编号加 1，`rcv_wup` 同值（net/ipv4/tcp_input.c:6958-6959）；`copied_seq` = `rcv_nxt`（net/ipv4/tcp_input.c:6988）；`snd_wnd` = 包里的窗口（SYN-ACK 里的窗口不做放大，net/ipv4/tcp_input.c:6961-6964）；`snd_una` 随 `tcp_ack` 前进到 SYN 之后。
  - `tcp_rtx_queue` 清空，`packets_out` 回到 0，重发定时器撤掉。
  - `tcp_init_transfer` 里：`snd_cwnd` 设成 `tcp_init_cwnd`（net/ipv4/tcp_input.c:6738-6741，默认就是 10 个包）、初始化拥塞控制、`tcp_init_buffer_space` 定接收缓冲区的初值。
  - `icsk_ack.lrcvtime` = 现在（net/ipv4/tcp_input.c:6760）。
- 最要紧的一小段：状态变 ESTABLISHED、叫醒程序、发第三个包，是这个顺序，而且在软中断里一口气做完，程序还没醒。

net/ipv4/tcp_input.c:6958-6959
```c
		WRITE_ONCE(tp->rcv_nxt, TCP_SKB_CB(skb)->seq + 1);
		tp->rcv_wup = TCP_SKB_CB(skb)->seq + 1;
```

net/ipv4/tcp_input.c:6994-7000
```c
		tcp_finish_connect(sk, skb);

		fastopen_fail = (tp->syn_fastopen || tp->syn_data) &&
				tcp_rcv_fastopen_synack(sk, skb, &foc);

		if (!sock_flag(sk, SOCK_DEAD)) {
			sk->sk_state_change(sk);
```

net/ipv4/tcp_input.c:7021-7021
```c
		tcp_send_ack_reflect_ect(sk, tcp_ecn_mode_accecn(tp));
```

  白话：第一段：对方的起始编号加 1 就是我下一个要收的编号。第二段：`tcp_finish_connect` 把状态改成 ESTABLISHED、设好窗口；然后如果这份记录的程序还在（没有被标成 SOCK_DEAD），调 `sk_state_change` 叫醒它。第三段：叫醒之后才回第三个包。叫醒只是把程序标成"可以跑"，什么时候真跑是调度器的事，所以回 ACK 不会等程序。
- 用到的零件：02 lookup（客户端这份记录在步骤 4 里放进连接表，这里被查到）。05 backlog（`tcp_v4_rcv` 在这里第一次判断"程序有没有占着这份记录"，这次没有）。08 cwnd（`tcp_init_transfer` 里把 `snd_cwnd` 设成起步值）。10 probe0（重发定时器在这里撤掉：`tcp_rearm_rto`，见步骤 13 的细节）。04 softirq（整个握手完成在软中断里）。

## 步骤 7：服务端一侧的软中断，收到包 3（ACK）：建出连接记录，放进"握完等 accept"的队列，叫醒 accept

- 谁在动：服务端一侧的软中断。服务端的程序还睡在 accept 里。
- 调用链：
  - 进来：同步骤 5 到 `tcp_v4_rcv`；`__inet_lookup_established` 这次查到的是步骤 5 放进去的 `request_sock`（`sk_state` 是 TCP_NEW_SYN_RECV）。
  - `tcp_v4_rcv` 的 `TCP_NEW_SYN_RECV` 分支（net/ipv4/tcp_ipv4.c:2203-2276）：`sk = req->rsk_listener` → `tcp_check_req` net/ipv4/tcp_minisocks.c:690 → `icsk_af_ops->syn_recv_sock` 即 `tcp_v4_syn_recv_sock` net/ipv4/tcp_ipv4.c:1702（先判断 `sk_acceptq_is_full`，net/ipv4/tcp_ipv4.c:1722）→ `tcp_create_openreq_child` net/ipv4/tcp_minisocks.c:549 → `inet_csk_clone_lock` net/ipv4/inet_connection_sock.c:1192 → `sk_clone_lock` include/net/sock.h:1843 → `sk_clone` net/core/sock.c:2473（把监听的那份 sock 复制成新的一份）
  - 回到 `tcp_v4_syn_recv_sock`：`__inet_inherit_port`（net/ipv4/tcp_ipv4.c:1787）→ `inet_ehash_nolisten` net/ipv4/inet_hashtables.c:742（net/ipv4/tcp_ipv4.c:1789）→ `inet_ehash_insert` 里用新的 sock 顶替连接表里的 `request_sock`（net/ipv4/inet_hashtables.c:721-723，`sk_nulls_replace_node_init_rcu(osk, sk)`）
  - `tcp_check_req` → `inet_csk_complete_hashdance` net/ipv4/inet_connection_sock.c:1407：把 `request_sock` 从"握到一半"的统计里去掉（`inet_csk_reqsk_queue_drop`、`reqsk_queue_removed` net/ipv4/inet_connection_sock.c:1409-1410），再 `inet_csk_reqsk_queue_add` net/ipv4/inet_connection_sock.c:1382 挂进监听记录的"握完等 accept"队列（`sk_acceptq_added` include/net/sock.h:1088）
  - 回到 `tcp_v4_rcv`：`nsk != sk`，`tcp_child_process` net/ipv4/tcp_minisocks.c:992（net/ipv4/tcp_ipv4.c:2264）→ `tcp_rcv_state_process`（对新 sock，状态是 SYN_RECV；case TCP_SYN_RECV，net/ipv4/tcp_input.c:7279 一带）→ `tcp_set_state(ESTABLISHED)`（net/ipv4/tcp_input.c:7288）→ `sk->sk_state_change`；回到 `tcp_child_process`：状态变了，`parent->sk_data_ready`（net/ipv4/tcp_minisocks.c:1006-1007）即 `sock_def_readable` net/core/sock.c:3602 → `wake_up_interruptible_sync_poll` 叫醒睡在监听记录等待队列上的服务端程序
- 改了连接记录的哪些字段：
  - 新出现了一份完整的 `tcp_sock`：`sk_state` = SYN_RECV（net/ipv4/inet_connection_sock.c:1244）后马上 ESTABLISHED；端口、地址从 `request_sock` 抄过来（net/ipv4/inet_connection_sock.c:1211-1219）；`rcv_nxt`、`rcv_wup`、`copied_seq` = 客户端起始编号加 1（net/ipv4/tcp_minisocks.c:573-576）；`snd_una`、`snd_nxt`、`write_seq` = 服务端起始编号加 1（net/ipv4/tcp_minisocks.c:579-581、597）；定时器由 `tcp_init_xmit_timers` 挂好（net/ipv4/tcp_minisocks.c:596）。这时它还没有任何 socket 和 file（`sk_socket` 为空），要等步骤 8。
  - 连接表里，这个格子里原来的 `request_sock` 被换成了新 sock。
  - 监听记录上：`icsk_accept_queue.qlen` 减 1；`rskq_accept_head`、`rskq_accept_tail` 指向这个 `request_sock`（它的 `sk` 字段指着新 sock，net/ipv4/inet_connection_sock.c:1392-1398）；`sk_ack_backlog` 加 1。
  - `tcp_rcv_state_process` 在 `TCP_SYN_RECV` 分支里还设了 `snd_una`、`snd_wnd`（net/ipv4/tcp_input.c:7298-7299），并调 `tcp_fast_path_on`（net/ipv4/tcp_input.c:7311）。
  - 这一步不发包。
- 最要紧的一小段：新记录"先在状态 SYN_RECV 生出来，被同一个包（第三个包）喂一遍，变成 ESTABLISHED，才叫醒 accept"。

net/ipv4/tcp_minisocks.c:573-576
```c
	seq = treq->rcv_isn + 1;
	newtp->rcv_wup = seq;
	WRITE_ONCE(newtp->copied_seq, seq);
	WRITE_ONCE(newtp->rcv_nxt, seq);
```

net/ipv4/inet_connection_sock.c:1441-1442
```c
		} else if (inet_csk_reqsk_queue_add(sk, req, child)) {
			return child;
```

net/ipv4/tcp_minisocks.c:1003-1007
```c
	if (!sock_owned_by_user(child)) {
		reason = tcp_rcv_state_process(child, skb);
		/* Wakeup parent, send SIGIO */
		if (state == TCP_SYN_RECV && child->sk_state != state)
			READ_ONCE(parent->sk_data_ready)(parent);
```

  白话：第一段：新记录的"我下一个要收的编号"是客户端起始编号加 1，这是握手"对上"的结果（C6·两端只能靠包对齐状态）。第二段：新记录挂进监听记录的"握完等 accept"队列（`inet_csk_reqsk_queue_add` 在这个函数里）。第三段：用同一个包让新记录走一遍收包的状态处理，状态一变，就叫醒监听记录上睡着的 accept。
- 为什么是"两张队列、两个上限"：因为握到一半的和握完的是两个阶段，占的东西不同（328 字节的小记录对 2432 字节的连接记录），满了以后的处理也不同（`tcp_conn_request` 里握到一半的满了改用 cookie，握完的满了丢包，见第三篇 §9）。源码里两处判断分别在 net/ipv4/tcp_input.c:7671、7679，和这里的 net/ipv4/tcp_ipv4.c:1722（`sk_acceptq_is_full` 判断是"大于"，include/net/sock.h:1097-1100）。
- 用到的零件：01 objects（`sk_clone` 建出新的 sock，此时它还没有 socket、file）。02 lookup（`request_sock` 被换成新 sock；连接表里同一个格子）。04 softirq（整条在软中断里）。06 acceptq（`sk_ack_backlog` 加 1，挂进 `rskq_accept_tail`）。05 backlog（`tcp_child_process` 里要看"程序占着没有"：`sock_owned_by_user(child)`，占着就 `__sk_add_backlog`，net/ipv4/tcp_minisocks.c:1003-1011）。

## 步骤 8：服务端的程序，accept() 返回，随后 read() 睡下

- 谁在动：服务端的程序，被叫醒后在它自己的时间里。对应 S04：accept 返回的 4 号 fd；read 等了 1.002640 秒。
- 调用链：
  - 回到 `inet_csk_wait_for_connect` 的循环：`reqsk_queue_empty` 不再成立，跳出（net/ipv4/inet_connection_sock.c:631-632）→ `inet_csk_accept` net/ipv4/inet_connection_sock.c:650：`reqsk_queue_remove` include/net/request_sock.h:200（取队列头，`sk_acceptq_removed`，`sk_ack_backlog` 减 1）→ `newsk = req->sk` → `release_sock` → `reqsk_put(req)`（握到一半的那个小记录的最后一个引用放掉）
  - `inet_accept` net/ipv4/af_inet.c:788 → `lock_sock(sk2)` → `__inet_accept` net/ipv4/af_inet.c:762 → `sock_graft` include/net/sock.h:2132：新 sock 和新 socket 互相指上
  - 回到 `do_accept`（net/socket.c:1951）→ `__sys_accept4_file` → `FD_ADD`（net/socket.c:2022）：新 file 放进 fd 表，得到 4 号
  - 服务端接着调 read：`SYSCALL_DEFINE3(read)` fs/read_write.c:724 → `ksys_read` fs/read_write.c:706 → `vfs_read` fs/read_write.c:554 → `new_sync_read` fs/read_write.c:483 → `sock_read_iter` net/socket.c:1153 → `sock_recvmsg` net/socket.c:1096 → `sock_recvmsg_nosec` net/socket.c:1075 → `inet_recvmsg` net/ipv4/af_inet.c:887 → `tcp_recvmsg` net/ipv4/tcp.c:2965（`lock_sock`）→ `tcp_recvmsg_locked` net/ipv4/tcp.c:2687：接收队列空 → `tcp_cleanup_rbuf`（net/ipv4/tcp.c:2828）→ `sk_wait_data` net/core/sock.c:3257 → `sk_wait_event`（include/net/sock.h:1220，放锁、睡、拿锁）
- 改了连接记录的哪些字段：
  - 新 sock：`sk_socket` = 新 socket，`sk_wq` = `&newsock->wq`，`newsock->sk` = 新 sock（include/net/sock.h:2136-2138）；`newsock->state` = SS_CONNECTED（net/ipv4/af_inet.c:779 一带）。从这一刻起三个对象才连成一串：fd 4 → file → socket → sock。
  - 监听记录：`sk_ack_backlog` 减 1，`rskq_accept_head` 回到空。监听的那份记录自己没有变状态。
  - 服务端的新 sock：任务被登记进 `sk_wq->wait`，睡在 `sk_wait_data` 里。睡的时候锁是放掉的（`release_sock`），所以下一个包可以由软中断直接处理。
- 最要紧的一小段：新 socket 和新 sock 互相指上，以及 read 睡前放锁。

net/ipv4/inet_connection_sock.c:680-682
```c
	req = reqsk_queue_remove(queue, sk);
	arg->is_empty = reqsk_queue_empty(queue);
	newsk = req->sk;
```

include/net/sock.h:2136-2138
```c
	rcu_assign_pointer(sk->sk_wq, &parent->wq);
	parent->sk = sk;
	sk_set_socket(sk, parent);
```

include/net/sock.h:1222-1228
```c
		release_sock(__sk);					\
		__rc = __condition;					\
		if (!__rc) {						\
			*(__timeo) = wait_woken(__wait,			\
						TASK_INTERRUPTIBLE,	\
						*(__timeo));		\
		}							\
```

  白话：第一段：从"握完等 accept"的队列头取出一个 `request_sock`，里面的 `sk` 就是步骤 7 建的那份连接记录。第二段：把这份记录和刚备好的 socket 互相指上，等待队列也换成 socket 里的那个。第三段：所有"睡在连接上等东西"的地方（read 等数据、connect 等握手、write 等缓冲区）用的都是这一个宏：放锁，条件不满足就睡，醒来拿锁再看条件。
- 用到的零件：01 objects（三个对象到这里才连成一串；`reqsk_put` 放掉那个小记录）。06 acceptq（`reqsk_queue_remove`：从队列里取出来，`sk_ack_backlog` 减 1）。05 backlog（`sk_wait_event` 里先 `release_sock`：睡着的时候没人占着，软中断可以直接处理包）。

## 步骤 9：客户端的程序，write("hello\n")：数据拷进内核，排进发送队列

- 谁在动：客户端的程序，在它自己的时间里。对应 S04 的 `write(3, "hello\n", 6) = 6`。
- 调用链：`SYSCALL_DEFINE3(write)` fs/read_write.c:748 → `ksys_write` fs/read_write.c:729 → `vfs_write` fs/read_write.c:668 → `new_sync_write` fs/read_write.c:585 → `sock_write_iter` net/socket.c:1175 → `__sock_sendmsg` net/socket.c:737 → `sock_sendmsg_nosec` net/socket.c:725 → `inet_sendmsg` net/ipv4/af_inet.c:858 → `tcp_sendmsg` net/ipv4/tcp.c:1460（`lock_sock`，net/ipv4/tcp.c:1465）→ `tcp_sendmsg_locked` net/ipv4/tcp.c:1130
  - `tcp_sendmsg_locked` 里：`tcp_send_mss`（net/ipv4/tcp.c:1242，算这一次一个包最多带多少字节，`size_goal`）→ 发送队列尾部没有可以接着装的容器 → `sk_stream_memory_free`（net/ipv4/tcp.c:1261，发送缓冲区还有没有地方）→ `tcp_stream_alloc_skb` net/ipv4/tcp.c:940（net/ipv4/tcp.c:1270）→ `tcp_skb_entail` net/ipv4/tcp.c:707（net/ipv4/tcp.c:1280）→ `sk_page_frag_refill`（net/ipv4/tcp.c:1300，取一块页）→ `tcp_wmem_schedule`（net/ipv4/tcp.c:1320，记账）→ `skb_copy_to_page_nocache`（net/ipv4/tcp.c:1324，把 6 个字节从程序的内存拷进这块页）→ 把页登记进容器的 frags（`skb_fill_page_desc`，net/ipv4/tcp.c:1335）→ 更新编号（net/ipv4/tcp.c:1390-1391）→ 数据拷完，`goto out`（net/ipv4/tcp.c:1398）→ `tcp_push`（net/ipv4/tcp.c:1428）进入下一步
- 改了连接记录的哪些字段：
  - `sk_write_queue`（`struct sk_buff_head`，include/net/sock.h:486）尾部多了一个容器（`tcp_add_write_queue_tail`，`tcp_skb_entail` 里，net/ipv4/tcp.c:716）。容器里：线性区只有给各层头预留的位置（`MAX_TCP_HEADER`，net/ipv4/tcp.c:957），6 个字节在页里（frags），容器的 `seq`、`end_seq` 是 `write_seq` 和 `write_seq + 6`（net/ipv4/tcp.c:712、1391）。
  - `write_seq` 加 6（net/ipv4/tcp.c:1390）；`sk_wmem_queued` 加上容器的 `truesize`（`sk_wmem_queued_add`，net/ipv4/tcp.c:717）；`sk_forward_alloc` 一带的记账（`sk_mem_charge`，net/ipv4/tcp.c:718）。
  - 还没有包发出。程序此时仍在 `lock_sock` 里（占着这份记录）。
- 最要紧的一小段：拷贝之前先问发送缓冲区有没有地方；拷进内核以后，数据才算"留了底稿"。

net/ipv4/tcp.c:1261-1262
```c
			if (!sk_stream_memory_free(sk))
				goto wait_for_space;
```

net/ipv4/tcp.c:1269-1273
```c
			first_skb = tcp_rtx_and_write_queues_empty(sk);
			skb = tcp_stream_alloc_skb(sk, sk->sk_allocation,
						   first_skb);
			if (!skb)
				goto wait_for_space;
```

net/ipv4/tcp.c:1280-1281
```c
			tcp_skb_entail(sk, skb);
			copy = size_goal;
```

  白话：第一段：容器不够了，要新开一个之前，先看发送缓冲区还有没有地方；没有就 `goto wait_for_space` 睡下（这就是 write 在发送缓冲区满时被挡住的地方）。第二段：开新容器，`first_skb` 为真时（发送队列和重发队列都空）内存记账走"强制"的那一支。第三段：把新容器接到发送队列尾巴上，一次最多装 `size_goal` 个字节。
- 为什么要先拷进内核：因为 C7·进程不一定在场，程序 write 完就可能改掉、释放这块内存甚至退出，内核之后要重发，得有自己的一份（C1·发包带上指纹，要有底稿）。第三篇 §5.2 的说法在这里对上了：`skb_copy_to_page_nocache` 这一行就是"从程序拷进内核"，数据在内核里放在页里（frags），不是容器的线性区。
- 用到的零件：03 skb（容器的线性区只给头留地方，数据在页里；`tcp_skb_entail` 把它接进发送队列）。09 sndbuf（`sk_stream_memory_free` 就是发送缓冲区上限那一道，`sk_wmem_queued` 是记的数）。12 tso（`tcp_send_mss` 算 `size_goal`，决定一个容器最多攒多大）。05 backlog（`tcp_sendmsg` 的 `lock_sock`/`release_sock`：这一整段程序占着这份记录，期间到的包进待办队列）。

## 步骤 10：客户端的程序，write 的后半：决定能不能发，发出包 4，挂定时器

- 谁在动：客户端的程序，还在 write 里。对应 S04 包 4（P. seq 1:7）。
- 调用链：
  - `tcp_push` net/ipv4/tcp.c:751 → （`tcp_should_autocork` net/ipv4/tcp.c:741：重发队列是空的，条件不成立，不合并）→ `__tcp_push_pending_frames` net/ipv4/tcp_output.c:3237 → `tcp_write_xmit` net/ipv4/tcp_output.c:2966
  - `tcp_write_xmit` 的循环里，一个包发之前依次过这几道：`tcp_pacing_check`（发送节奏，net/ipv4/tcp_output.c:3008）→ `tcp_cwnd_test` net/ipv4/tcp_output.c:2303（拥塞窗口还有几个包的额度，net/ipv4/tcp_output.c:3011）→ `tcp_set_skb_tso_segs`（这个容器算几个包，net/ipv4/tcp_output.c:3024）→ `tcp_snd_wnd_test` net/ipv4/tcp_output.c:2360（对方窗口放得下吗，net/ipv4/tcp_output.c:3026）→ 只有一个包时过 `tcp_nagle_test` net/ipv4/tcp_output.c:2337（net/ipv4/tcp_output.c:3031-3035），多个包时过 `tcp_tso_should_defer`（net/ipv4/tcp_output.c:3038）→ `tcp_small_queue_check`（本机往下压得太多吗，net/ipv4/tcp_output.c:3053）→ `tcp_transmit_skb` net/ipv4/tcp_output.c:1708（net/ipv4/tcp_output.c:3064）
  - `__tcp_transmit_skb` net/ipv4/tcp_output.c:1512：`clone_it` 为真，复制一个容器（net/ipv4/tcp_output.c:1533-1540，`skb_clone`，已经被克隆过就 `pskb_copy`）；给副本加 TCP 头（序号、确认号、窗口：`tcp_select_window`，net/ipv4/tcp_output.c:1632）；副本记在这条连接的发送内存账上（`skb->destructor`、`sk_wmem_alloc`，net/ipv4/tcp_output.c:1598-1601）；`tcp_event_ack_sent` net/ipv4/tcp_output.c:204（捎带的确认一并算发出，撤掉延迟确认定时器，net/ipv4/tcp_output.c:218-219）→ `icsk_af_ops->queue_xmit` 即 `ip_queue_xmit` net/ipv4/ip_output.c:546（net/ipv4/tcp_output.c:1693 一带）
  - IP 层：`__ip_queue_xmit` net/ipv4/ip_output.c:463（用连接缓存的路由 `sk_dst_cache`，没有才查，net/ipv4/ip_output.c:485-500；加 IP 头，net/ipv4/ip_output.c:508-518）→ `ip_local_out` net/ipv4/ip_output.c:125 → `__ip_local_out` net/ipv4/ip_output.c:102（netfilter 的 LOCAL_OUT 钩子）→ `dst_output` → `ip_output` net/ipv4/ip_output.c:428（POST_ROUTING 钩子）→ `ip_finish_output` net/ipv4/ip_output.c:318 → `__ip_finish_output` net/ipv4/ip_output.c:297 → `ip_finish_output2` net/ipv4/ip_output.c:200 → `neigh_output` include/net/neighbour.h:543
  - 网卡这一层：`__dev_queue_xmit` net/core/dev.c:4760（`rcu_read_lock_bh`，net/core/dev.c:4778；veth 没有排队的 qdisc，走直接发送的那一支，net/core/dev.c:4835-4854）→ `dev_hard_start_xmit` net/core/dev.c:3894 → `veth_xmit` drivers/net/veth.c:347 → `veth_forward_skb` drivers/net/veth.c:320 → `__netif_rx` net/core/dev.c:5704（对端网卡的队列，这里是 router 一侧）→ `enqueue_to_backlog` net/core/dev.c:5345
  - 回到 `__dev_queue_xmit` 末尾：`rcu_read_unlock_bh`（net/core/dev.c:4884）。打开软中断时，如果有软中断待处理，就当场去跑：`__local_bh_enable_ip` kernel/softirq.c:427 → `do_softirq`（kernel/softirq.c:445-450）。所以 router 把这个包转出去、甚至对端的接收处理，可能就在客户端这次 write 里面、借着客户端的时间跑完（第三篇 §5.1 的第 3 点）。这一段取决于内核没有开 PREEMPT_RT（kernel/softirq.c 里两份 `__local_bh_enable_ip`：258 行的是 RT 版，427 行的是普通版），见待核。
  - 回到 `tcp_write_xmit`：`tcp_event_new_data_sent` net/ipv4/tcp_output.c:89（net/ipv4/tcp_output.c:3071）→ `tcp_minshall_update`（net/ipv4/tcp_output.c:3073）→ 循环结束 → `tcp_cwnd_validate`（net/ipv4/tcp_output.c:3087）→ `tcp_schedule_loss_probe` net/ipv4/tcp_output.c:3101（net/ipv4/tcp_output.c:3095）→ 返回 false → `__tcp_push_pending_frames` 不调 `tcp_check_probe_timer`（net/ipv4/tcp_output.c:3247-3249）
  - 然后 `tcp_sendmsg` 的 `release_sock`（net/ipv4/tcp.c:1466；net/core/sock.c:3791：有待办队列就先处理，net/core/sock.c:3794-3795）→ write 返回 6
- 改了连接记录的哪些字段：
  - `snd_nxt` = 容器的 `end_seq`（net/ipv4/tcp_output.c:95）。
  - 这个容器从 `sk_write_queue` 摘下来，放进 `tcp_rtx_queue`（`__skb_unlink`、`tcp_rbtree_insert`，net/ipv4/tcp_output.c:97-98）：原件留作底稿。发出去的是副本，副本到了网卡以后会被释放，原件留着。
  - `packets_out` 加 1（net/ipv4/tcp_output.c:103）；原来是 0，所以调 `tcp_rearm_rto`（net/ipv4/tcp_input.c:3524，net/ipv4/tcp_output.c:104-105）：`packets_out` 非 0，挂重发定时器（`tcp_reset_xmit_timer(ICSK_TIME_RETRANS)`，net/ipv4/tcp_input.c:3548）。之后 `tcp_schedule_loss_probe` 在条件满足时把挂着的定时器换成"超时之前的试探"那一种（`ICSK_TIME_LOSS_PROBE`，net/ipv4/tcp_output.c:3146）。条件是 `tcp_early_retrans` 为 3 或 4（默认 3，net/ipv4/tcp_ipv4.c:3542）、有包没确认、用了选择确认、状态是 Open 或 CWR（net/ipv4/tcp_output.c:3118-3122）。实际挂着的是哪种，这次没有量，见待核。
  - `tcp_event_data_sent`（net/ipv4/tcp_output.c:185，`__tcp_transmit_skb` 里，net/ipv4/tcp_output.c:1612 一带）：`lsndtime` 更新；如果距离上一次收到包没超过 `ato`，一问一答的计数加 1（net/ipv4/tcp_output.c:199-200）。
  - 返回值：`copied` 是 6，write 返回 6。这时包刚离开客户端；对方是否收到、是否确认，write 都不知道（第一篇 §5.3）。
- 最要紧的一小段：发一个包之前要过的几道检查，以及发出去的是副本。

net/ipv4/tcp_output.c:3024-3035
```c
		tso_segs = tcp_set_skb_tso_segs(skb, mss_now);

		if (unlikely(!tcp_snd_wnd_test(tp, skb, mss_now))) {
			is_rwnd_limited = true;
			break;
		}

		if (tso_segs == 1) {
			if (unlikely(!tcp_nagle_test(tp, skb, mss_now,
						     (tcp_skb_is_last(sk, skb) ?
						      nonagle : TCP_NAGLE_PUSH))))
				break;
```

net/ipv4/tcp_output.c:1536-1539
```c
			if (unlikely(skb_cloned(oskb)))
				skb = pskb_copy(oskb, gfp_mask);
			else
				skb = skb_clone(oskb, gfp_mask);
```

kernel/softirq.c:445-451
```c
	if (unlikely(!in_interrupt() && local_softirq_pending())) {
		/*
		 * Run softirq if any pending. And do it in its own stack
		 * as we may be calling this deep in a task call stack already.
		 */
		do_softirq();
	}
```

  白话：第一段：一个容器只带 6 个字节，所以 `tso_segs` 是 1；先看对方窗口放不放得下（`tcp_snd_wnd_test`，不行就 `is_rwnd_limited` 然后停），再看小包合并的判断（`tcp_nagle_test`，不行就停）。拥塞窗口那道（`tcp_cwnd_test`）在这一段上面两行，已经过了。第二段：发送的是容器的克隆（`skb_clone`）；克隆只复制容器本身，数据页是共用的，原件留在队列里。第三段：关软中断的区间结束时，如果有软中断在等，就当场跑。这是 router 转发和服务端接收可能"借着客户端 write 的时间"跑的原因。
- 这一步里三道检查各对应一条硬条件：对方窗口那道 C4·对方能收多少只有对方知道；拥塞窗口那道 C5·路上容量没人报；留底稿、挂定时器 C1·发包带上指纹、C3·延迟不可预知。
- 用到的零件：03 skb（克隆：发出去的是副本、原件留作底稿）。08 cwnd（`tcp_cwnd_test` 这一道）。11 nagle（`tcp_nagle_test` 这一道；`tcp_should_autocork` 在 `tcp_push` 里是内核自己的另一处合并）。12 tso（`tcp_set_skb_tso_segs`、`tcp_tso_should_defer`、`tcp_mss_split_point` 是大容器的处理，6 字节只走 1 个包的那一支）。10 probe0（`tcp_check_probe_timer` 只在"什么都没发出去、队列里还有"时才挂零窗口探测的定时器，这次发出去了，所以没有；重发定时器 `tcp_rearm_rto` 和试探定时器 `tcp_schedule_loss_probe` 在这里挂上）。07 fastrexmit（"超时之前的试探"这条路的定时器在这里挂）。09 sndbuf（副本记在 `sk_wmem_alloc` 上，原件记在 `sk_wmem_queued` 上，是发送这一头的两个计数）。04 softirq（write 里借着打开软中断的机会跑了一段软中断）。05 backlog（`release_sock` 补做待办队列里的包）。

## 步骤 11：服务端一侧的软中断，收到包 4：挂进接收队列，叫醒 read，回包 5

- 谁在动：服务端一侧的软中断。服务端的程序睡在 read 里（步骤 8），锁是放掉的。对应 S04 包 4 到达、包 5 发出；第三篇 §6.2 的 +11.015 到 +11.066。
- 调用链：
  - 进来：同步骤 5 的接收路径到 `tcp_v4_rcv` net/ipv4/tcp_ipv4.c:2147；`__inet_lookup_established` 查到步骤 7 建的那份记录。
  - `tcp_v4_rcv` net/ipv4/tcp_ipv4.c:2315-2323：`bh_lock_sock_nested`；`sock_owned_by_user` 为假（服务端的程序睡着，没占着）→ `tcp_v4_do_rcv` net/ipv4/tcp_ipv4.c:1859（状态是 ESTABLISHED，进"快路"那一支，net/ipv4/tcp_ipv4.c:1866）→ `tcp_rcv_established` net/ipv4/tcp_input.c:6519
  - `tcp_rcv_established` 有两条路：header prediction 的快路（net/ipv4/tcp_input.c:6559 起），不符合就走慢路（net/ipv4/tcp_input.c:6678 起）。第三篇在这个位置量到的是 `tcp_ack` 之后 `tcp_data_queue`，是慢路：`tcp_ack` net/ipv4/tcp_input.c:4246（没有新的确认）→ `tcp_data_queue` net/ipv4/tcp_input.c:5627（net/ipv4/tcp_input.c:6708）→ `tcp_queue_rcv` net/ipv4/tcp_input.c:5552（net/ipv4/tcp_input.c:5690）→ `tcp_event_data_recv` net/ipv4/tcp_input.c:1016（net/ipv4/tcp_input.c:5692）→ `tcp_data_ready` net/ipv4/tcp_input.c:5621（net/ipv4/tcp_input.c:5714）→ `sk->sk_data_ready` 即 `sock_def_readable` net/core/sock.c:3602
  - 回到 `tcp_rcv_established` 的慢路末尾：`tcp_data_snd_check`（有没有等着发的数据，没有）→ `tcp_ack_snd_check` net/ipv4/tcp_input.c:6211 → `__tcp_ack_snd_check` net/ipv4/tcp_input.c:6134 → `tcp_send_ack` net/ipv4/tcp_output.c:4507 → `__tcp_send_ack` net/ipv4/tcp_output.c:4464 → `__tcp_transmit_skb`（`clone_it` 为 0，纯确认包，用 `alloc_skb` 新建，没有底稿）→ `ip_queue_xmit` …… → `veth_xmit`
- 改了连接记录的哪些字段：
  - `rcv_nxt` 加 6（`tcp_rcv_nxt_update`，net/ipv4/tcp_input.c:5561）。
  - `sk_receive_queue`（include/net/sock.h:406）多了一个容器（`tcp_add_receive_queue`，net/ipv4/tcp_input.c:5563）；`sk_rmem_alloc`（`sk_backlog.rmem_alloc`，include/net/sock.h:421）加上容器的 `truesize`（`skb_set_owner_r`，net/ipv4/tcp_input.c:5564）。
  - `icsk_ack`：第一个数据包，`ato` 为 0，所以进"第一次"那一支：`tcp_incr_quickack` 设"快确认"个数，`ato` = `TCP_ATO_MIN`（net/ipv4/tcp_input.c:1030-1035）；`icsk_ack.pending` 记"有确认要发"（`inet_csk_schedule_ack`，net/ipv4/tcp_input.c:1022）。
  - 发确认时：`tcp_event_ack_sent` 减一次"快确认"（`tcp_dec_quickack_mode`，net/ipv4/tcp_output.c:218）、撤掉延迟确认定时器（net/ipv4/tcp_output.c:219）。
  - 包 5 的确认号是 `rcv_nxt`，窗口由 `tcp_select_window` 算。
- 最要紧的一小段：为什么这个确认当场发，没有等程序读。

net/ipv4/tcp_ipv4.c:2318-2323
```c
	if (!sock_owned_by_user(sk)) {
		ret = tcp_v4_do_rcv(sk, skb);
	} else {
		if (tcp_add_backlog(sk, skb, &drop_reason))
			goto discard_and_relse;
	}
```

net/ipv4/tcp_input.c:5561-5565
```c
	tcp_rcv_nxt_update(tcp_sk(sk), TCP_SKB_CB(skb)->end_seq);
	if (!eaten) {
		tcp_add_receive_queue(sk, skb);
		skb_set_owner_r(skb, sk);
	}
```

net/ipv4/tcp_input.c:1030-1035
```c
	if (!icsk->icsk_ack.ato) {
		/* The _first_ data packet received, initialize
		 * delayed ACK engine.
		 */
		tcp_incr_quickack(sk, TCP_MAX_QUICKACKS);
		icsk->icsk_ack.ato = TCP_ATO_MIN;
```

  白话：第一段：包到了，程序没占着就当场处理，占着就挂进待办队列（`tcp_add_backlog` net/ipv4/tcp_ipv4.c:1973；这次没走到）。第二段：处理的核心：`rcv_nxt` 往前挪，把容器挂进接收队列并记到这条连接的接收内存账上；确认号取的是 `rcv_nxt`，所以确认的是"到了内核的接收队列"，不是"程序读到了"（C1·发包带上指纹，确认号的来源）。第三段：这条连接收到的第一个数据包，把"快确认"的个数设上；`__tcp_ack_snd_check`（net/ipv4/tcp_input.c:6134）里 `tcp_in_quickack_mode`（net/ipv4/tcp_input.c:336：`icsk_ack.quick` 大于 0 且没进入一问一答模式）成立，就当场 `tcp_send_ack`，所以包 5 是软中断里发的、服务端的程序还没醒。
- 用到的零件：02 lookup（`__inet_lookup_established` 查到）。04 softirq（整条）。05 backlog（`tcp_v4_rcv` 里 `sock_owned_by_user` 的判断：这次没占着，所以没走 `tcp_add_backlog`）。03 skb（容器从网卡一路传到接收队列，没有再拷数据）。09 sndbuf（`sk_rmem_alloc` 和 `sk_rcvbuf` 是接收这一头的计数）。11 nagle（延迟确认：`tcp_send_delayed_ack` net/ipv4/tcp_output.c:4411 这次没走，因为快确认）。07 fastrexmit（`tcp_ack` 是以后 `tcp_fastretrans_alert` 的入口，这次确认里没有新东西，所以没进）。

## 步骤 12：服务端的程序，read 返回 6，把 hello 写回去，再调 read 睡下

- 谁在动：服务端的程序，被步骤 11 叫醒以后在它自己的时间里。对应 S04 的 `read(4, "hello\n", 1024) = 6` 和 `write(4, "hello\n", 6) = 6`；包 6 发出。
- 调用链：
  - 醒来：`sk_wait_event`（include/net/sock.h:1220）里 `wait_woken` 返回 → `lock_sock`（net/core/sock.c:3777，从这时起"程序占着"，到的包要进待办）→ 回到 `tcp_recvmsg_locked` 的循环（net/ipv4/tcp.c:2843 `continue`）→ 在 `sk_receive_queue` 里按 `copied_seq` 找容器（net/ipv4/tcp.c:2756-2773）→ `found_ok_skb`（net/ipv4/tcp.c:2845）→ `skb_copy_datagram_msg`（net/ipv4/tcp.c:2875，把 6 个字节从页拷进程序的内存）→ `copied_seq` 加 6（net/ipv4/tcp.c:2908）→ `tcp_rcv_space_adjust`（net/ipv4/tcp.c:2915，调接收缓冲区）→ `tcp_eat_recv_skb` net/ipv4/tcp.c:1629（容器从接收队列摘下，释放，net/ipv4/tcp.c:2934）→ 读够了（`copied >= target`，net/ipv4/tcp.c:2783）→ `tcp_cleanup_rbuf` net/ipv4/tcp.c:1618（net/ipv4/tcp.c:2950）→ `__tcp_cleanup_rbuf` net/ipv4/tcp.c:1566：看要不要告诉对方"我腾出地方了"，这次不用（确认已经发了、窗口没有翻倍）→ 返回 6 → `tcp_recvmsg` 的 `release_sock`（net/ipv4/tcp.c:2981）→ read 返回 6
  - echo_server 把 6 个字节 write 回去：和步骤 9、10 同一条路，只是这个 sock 的 `snd_nxt` 等字段不同，包 6 发出时 `ack_seq` 是 `rcv_nxt`（等于 7），所以这个包既带数据又带确认。
  - 再调 read：和步骤 8 末尾一样，接收队列空，睡在 `sk_wait_data`。
- 改了连接记录的哪些字段：
  - `copied_seq` 加 6（程序"读到哪了"，和 `rcv_nxt`"内核收到哪了"是两个字段，这次相等）；`sk_receive_queue` 空了，`sk_rmem_alloc` 减回去（`sock_rfree`，net/ipv4/tcp.c:1632）。
  - 写回去的那 6 个字节：`write_seq`、`snd_nxt` 各加 6；`sk_write_queue` → `tcp_rtx_queue`；`packets_out` = 1；重发定时器挂上（同步骤 10，只是这个 sock 的）。
- 最要紧的一小段：数据从接收队列拷给程序的那一步，以及 `copied_seq` 和 `rcv_nxt` 的分工。

net/ipv4/tcp.c:2875-2876
```c
				err = skb_copy_datagram_msg(skb, offset, msg,
							    used);
```

net/ipv4/tcp.c:2908-2909
```c
		WRITE_ONCE(*seq, *seq + used);
		copied += used;
```

net/ipv4/tcp.c:2934-2934
```c
			tcp_eat_recv_skb(sk, skb);
```

  白话：第一段：把容器里 `offset` 起的 `used` 个字节拷进程序给的缓冲区。第二段：`copied_seq` 前进 `used`，这是"程序读到哪了"。第三段：这个容器里的数据读完了，从接收队列摘下来释放。所以接收队列里的东西，等程序读走才离开；确认号用的 `rcv_nxt` 在步骤 11 就已经往前挪了。
- 用到的零件：03 skb（容器在接收这一头的结局：数据拷给程序，容器释放）。05 backlog（`lock_sock` 到 `release_sock` 这一段，到的包进待办；`release_sock` 时补做）。09 sndbuf（`sk_rmem_alloc` 减回去，接收这一头的计数）。11 nagle（`tcp_event_data_sent` 里一问一答的计数加 1，见步骤 10；写回去的包 6 因为是"回复"，确认被捎带）。

## 步骤 13：客户端一侧的软中断，收到包 5 和包 6：删底稿，挂进接收队列，叫醒 read，回包 7

- 谁在动：客户端一侧的软中断。客户端的程序在 write 返回以后调了 read，接收队列是空的，睡在 `sk_wait_data`（和步骤 8 末尾同一条路）。对应 S04 包 5、包 6 到达，包 7 发出。第三篇 §6.6 的 +21.678 到 +21.704。
- 调用链：
  - 包 5（纯确认，ack 7）：同步骤 5 的接收路径 → `tcp_v4_rcv`（查到客户端的记录，没人占着）→ `tcp_v4_do_rcv` → `tcp_rcv_established` → `tcp_ack` net/ipv4/tcp_input.c:4246 → `tcp_clean_rtx_queue` net/ipv4/tcp_input.c:3602（net/ipv4/tcp_input.c:4366）：把已确认的容器从 `tcp_rtx_queue` 里摘掉并释放（`tcp_rtx_queue_unlink_and_free` include/net/tcp.h:2265，net/ipv4/tcp_input.c:3698）→ 量一次往返时间（`tcp_ack_update_rtt`，net/ipv4/tcp_input.c:3732）→ `FLAG_ACKED` 设上"要重设定时器"的标志（net/ipv4/tcp_input.c:3735-3736）→ 回到 `tcp_ack`：`tcp_set_xmit_timer` net/ipv4/tcp_input.c:3553（net/ipv4/tcp_input.c:4395-4396）→ `tcp_schedule_loss_probe` 因为 `packets_out` 为 0 返回 false → `tcp_rearm_rto` net/ipv4/tcp_input.c:3524：`packets_out` 为 0，`inet_csk_clear_xmit_timer` 撤掉定时器（net/ipv4/tcp_input.c:3535-3536）→ `tcp_cong_control`（net/ipv4/tcp_input.c:4406，拥塞窗口按确认到的包数涨）→ `tcp_xmit_recovery`（net/ipv4/tcp_input.c:4407，有没有等着发的，没有）
  - 包 6（回声，6 字节，ack 7）：`tcp_ack`（没有新确认）→ `tcp_data_queue` → `tcp_queue_rcv`（`rcv_nxt` 加 6，容器挂进 `sk_receive_queue`）→ `tcp_event_data_recv`（这条连接收到的第一个数据包，快确认）→ `tcp_data_ready` → `sock_def_readable` 叫醒客户端的程序 → `__tcp_ack_snd_check` → `tcp_send_ack` → 包 7
  - 客户端的程序醒来：`tcp_recvmsg_locked` 把 6 个字节拷走，同步骤 12 的前半 → read 返回 6 → printf
  - 服务端一侧的软中断收到包 7（ack 7）：同样的 `tcp_ack` → `tcp_clean_rtx_queue`：把服务端那份 echo 的底稿删掉，`packets_out` 回到 0，重发定时器撤掉。
- 改了连接记录的哪些字段：
  - 客户端：`snd_una` 前进到 `write_seq`（`tcp_snd_una_update`，net/ipv4/tcp_input.c:4322）；`tcp_rtx_queue` 清空；`packets_out` 0；`sk_wmem_queued` 回到 0；重发定时器撤掉（`icsk_pending` 清零，include/net/inet_connection_sock.h:205-210）；`srtt_us`、`icsk_rto` 随往返时间样本更新；`rcv_nxt` 加 6；`sk_receive_queue` 进一个出一个。
  - 服务端：`snd_una`、`tcp_rtx_queue`、`packets_out`、定时器同上。
- 最要紧的一小段：确认回来，底稿才删，并且在底稿删光时撤掉定时器。

net/ipv4/tcp_input.c:3694-3698
```c
		next = skb_rb_next(skb);
		if (unlikely(skb == tp->retransmit_skb_hint))
			tp->retransmit_skb_hint = NULL;
		tcp_highest_sack_replace(sk, skb, next);
		tcp_rtx_queue_unlink_and_free(skb, sk);
```

net/ipv4/tcp_input.c:4395-4396
```c
	if (flag & FLAG_SET_XMIT_TIMER)
		tcp_set_xmit_timer(sk);
```

net/ipv4/tcp_input.c:3535-3536
```c
	if (!tp->packets_out) {
		inet_csk_clear_xmit_timer(sk, ICSK_TIME_RETRANS);
```

  白话：第一段：处理确认时，把已被确认的容器从重发队列摘掉并释放内存（这就是第三篇 H16 里发送队列从 966 字节变成 0 的那一行）。第二段：确认确实推进了 `snd_una`，就重设定时器。第三段：重设时如果已经没有在路上的包（`packets_out` 为 0），就把定时器撤掉；有的话按 `icsk_rto` 重新计时。
- 用到的零件：03 skb（原件在这里才释放）。07 fastrexmit（`tcp_ack` 里 `tcp_ack_is_dubious` 为真才会调 `tcp_fastretrans_alert`（net/ipv4/tcp_input.c:4382-4392），这次的确认不"可疑"，没进去；这是"从确认里看出丢包"的入口，在源码里的位置）。08 cwnd（`tcp_cong_control` 在确认处理里按新确认的包数涨窗口）。09 sndbuf（`sk_wmem_queued` 减回去，write 如果正等缓冲区，由 `sk_write_space` 叫醒，net/ipv4/tcp.c:476）。10 probe0（重发定时器撤掉：`tcp_rearm_rto`）。04 softirq、02 lookup、05 backlog（同步骤 11）。

## 步骤 14：客户端的程序，close()：发结束包，状态变 FIN_WAIT1；服务端一侧的软中断收到它，read 返回 0

- 谁在动：先是客户端的程序（close 在它自己的时间里走到发出结束包），再是服务端一侧的软中断（收到结束包），最后是服务端的程序（read 返回 0）。对应 S07 的 `close(3)`、网线上第一个 F.；服务端 read 返回 0。
- 调用链（客户端的程序）：
  - `close_fd` fs/file.c:734（`SYSCALL_DEFINE1(close)` 在 fs/open.c，不在手头的源码里，见待核）→ `file_close_fd_locked` fs/file.c:715（把 fd 从 fd 表里摘掉）→ `filp_close`（fs/open.c，不在手头的源码里，见待核；fs/file.c:745 调用）→ `fput` fs/file_table.c:543 → （最后一个引用）`__fput_deferred` fs/file_table.c:519：用 `task_work_add` 排到"这次系统调用返回用户态之前"（fs/file_table.c:528-531）→ `____fput` fs/file_table.c:495 → `__fput` fs/file_table.c:443 → `file->f_op->release`（fs/file_table.c:468-469）即 `sock_close` net/socket.c:1453 → `__sock_release` net/socket.c:653 → `ops->release` 即 `inet_release` net/ipv4/af_inet.c:419（net/ipv4/af_inet.c:443：没设 SO_LINGER，`timeout` 为 0）→ `sk->sk_prot->close` 即 `tcp_close` net/ipv4/tcp.c:3347（`lock_sock`）→ `__tcp_close` net/ipv4/tcp.c:3175
  - `__tcp_close`：`sk_shutdown` = SHUTDOWN_MASK（net/ipv4/tcp.c:3181）→ 清接收队列，看有没有没读的数据（net/ipv4/tcp.c:3196-3204；这次没有，`data_was_unread` 为假）→ `tcp_close_state` net/ipv4/tcp.c:3092（查 `new_state` 表，ESTABLISHED 变 FIN_WAIT1 并要求发 FIN，net/ipv4/tcp.c:3075-3078）→ `tcp_send_fin` net/ipv4/tcp_output.c:3803（net/ipv4/tcp.c:3259）→ 发送队列是空的，新建一个只带 FIN 和 ACK 标志的容器（net/ipv4/tcp_output.c:3832-3844），`tcp_queue_skb`（`write_seq` 加 1）→ `__tcp_push_pending_frames`（net/ipv4/tcp_output.c:3846，`TCP_NAGLE_OFF`）→ `tcp_write_xmit` → …… → `veth_xmit`（同步骤 10）
  - 回到 `__tcp_close`：`sk_stream_wait_close`（`timeout` 为 0，不等，net/ipv4/tcp.c:3262）→ `adjudge_to_death`（net/ipv4/tcp.c:3264）：`sock_hold`；`sock_orphan` include/net/sock.h:2123（net/ipv4/tcp.c:3267：标 `SOCK_DEAD`，`sk_socket` 和 `sk_wq` 置空）→ `__release_sock` 处理待办 → `tcp_orphan_count_inc`（net/ipv4/tcp.c:3274）→ 状态不是 CLOSE，所以不销毁（net/ipv4/tcp.c:3340 的注释："Otherwise, socket is reprieved until protocol close"）
  - 返回上层：`tcp_close` 的 `release_sock`、`sock_put`（net/ipv4/tcp.c:3351-3354）→ `__sock_release` 里 `sock->sk = NULL`（net/socket.c:663）；`__fput` 往下 `file_free`（fs/file_table.c:482）。这时 file 和 socket 没了，sock 还在。
- 调用链（服务端一侧的软中断，收到 F.）：同步骤 11 到 `tcp_rcv_established`（包的标志里有 FIN，header prediction 对不上，走慢路）→ `tcp_ack` → `tcp_data_queue` net/ipv4/tcp_input.c:5627：FIN 占一个编号，`seq` 不等于 `end_seq`，进 `queue_and_out` → `tcp_queue_rcv`（`rcv_nxt` 加 1，没有数据的容器挂进接收队列，带 FIN 标志）→ `tcp_fin` net/ipv4/tcp_input.c:4947（net/ipv4/tcp_input.c:5693-5694）→ `tcp_data_ready`（`SOCK_DONE` 已设，所以通知，net/ipv4/tcp_input.c:5623）→ 叫醒服务端的 read
  - 然后 `tcp_ack_snd_check` → `__tcp_ack_snd_check`：这次不满足马上确认的条件（`tcp_fin` 把这条连接设成一问一答模式，快确认不适用），走 `tcp_send_delayed_ack` net/ipv4/tcp_output.c:4411：挂延迟确认定时器，不发包。第三篇 §7 实测只有 3 个关闭包，和这一步吻合：服务端没有单独回确认。
- 调用链（服务端的程序，read 返回 0）：`tcp_recvmsg_locked` 在 `sk_receive_queue` 里找到那个只带 FIN 的容器：`offset` 等于 `skb->len`（0），不是 `offset < skb->len`，但标志里有 FIN，`goto found_fin_ok`（net/ipv4/tcp.c:2772-2775）→ `copied_seq` 加 1（net/ipv4/tcp.c:2939）→ 摘掉容器 → 跳出循环 → 返回 0（`copied` 还是 0）。
- 改了连接记录的哪些字段：
  - 客户端：`sk_state` ESTABLISHED → FIN_WAIT1（`tcp_set_state` 在 `tcp_close_state` 里）；`sk_shutdown` 设满；`write_seq`、`snd_nxt` 加 1；FIN 的容器进 `tcp_rtx_queue`；`packets_out` = 1；重发定时器挂上；`SOCK_DEAD` 置上，`sk_socket`、`sk_wq` 为空（这份记录变成"孤儿"：没有 file、没有 socket、没有程序）。
  - 服务端：`sk_state` ESTABLISHED → CLOSE_WAIT（net/ipv4/tcp_input.c:4960）；`sk_shutdown` 加上 RCV_SHUTDOWN；置 `SOCK_DONE`（net/ipv4/tcp_input.c:4953-4954）；`rcv_nxt` 加 1；`icsk_ack.pingpong` 设成一问一答的阈值（`inet_csk_enter_pingpong_mode`，net/ipv4/tcp_input.c:4961）；延迟确认定时器挂上；`copied_seq` 加 1。
- 最要紧的一小段：关闭时孤儿是怎么产生的（`sock_orphan`），和对方结束包到达时状态怎么走（`tcp_fin`）。

net/ipv4/tcp.c:3259-3259
```c
		tcp_send_fin(sk);
```

net/ipv4/tcp.c:3265-3267
```c
	state = sk->sk_state;
	sock_hold(sk);
	sock_orphan(sk);
```

net/ipv4/tcp_input.c:4953-4961
```c
	WRITE_ONCE(sk->sk_shutdown, sk->sk_shutdown | RCV_SHUTDOWN);
	sock_set_flag(sk, SOCK_DONE);

	switch (sk->sk_state) {
	case TCP_SYN_RECV:
	case TCP_ESTABLISHED:
		/* Move to CLOSE_WAIT */
		tcp_set_state(sk, TCP_CLOSE_WAIT);
		inet_csk_enter_pingpong_mode(sk);
```

fs/file_table.c:468-469
```c
	if (file->f_op->release)
		file->f_op->release(inode, file);
```

  白话：第一段：状态改完了，发 FIN。第二段：`sock_orphan` 把 sock 和 socket、等待队列的联系全断掉，标上 `SOCK_DEAD`；之后这份记录自己活着，直到协议走完。这就是第三篇 §2.1 说"close 了 fd，file 和 socket 就没了，但 sock 还不能没"的那一行。第三段：对方的结束包到了，状态 ESTABLISHED 变 CLOSE_WAIT，标上"对方不会再发了"（`RCV_SHUTDOWN`、`SOCK_DONE`），这就是服务端 read 返回 0 的依据。第四段：file 被释放时调它的 `release`，对 socket 来说就是 `sock_close`。
- 用到的零件：01 objects（file、socket 在 close 时先没；sock 变孤儿，靠 `SOCK_DEAD` 标记；`tcp_close_state` 的状态表）。04 softirq（服务端收 FIN 在软中断里）。10 probe0（FIN 也要重发，所以挂重发定时器；服务端挂的是延迟确认定时器）。03 skb（FIN 的容器：没有数据，占一个编号）。11 nagle（`tcp_send_fin` 用 `TCP_NAGLE_OFF`，`tcp_nagle_test` 里对 FIN 也不拦，net/ipv4/tcp_output.c:2350）。02 lookup、05 backlog（同步骤 11）。C6·两端只能靠包对齐状态：结束包也占编号、也要确认。

## 步骤 15：服务端的程序 close()；客户端一侧的软中断收到它的结束包：进入 TIME_WAIT，销毁自己

- 谁在动：先是服务端的程序（read 返回 0，它调 close，发出自己的结束包），再是客户端一侧的软中断。对应 S07 的第二个 F.（带着对第一个 F. 的确认）。
- 调用链（服务端的程序）：和步骤 14 同一条 close 链，不同在 `tcp_close_state` 的结果：状态是 CLOSE_WAIT，查表得到 LAST_ACK 并要求发 FIN（net/ipv4/tcp.c:3085）。`tcp_send_fin` → … → `__tcp_transmit_skb`：容器带 ACK 标志，`tcp_event_ack_sent` 把挂着的延迟确认定时器撤掉（net/ipv4/tcp_output.c:219），所以对客户端结束包的确认就带在这个包里。`sock_orphan` 同样标 `SOCK_DEAD`。echo_server 随后回到 accept。
- 调用链（客户端一侧的软中断，收到 F.）：同步骤 5 的接收路径到 `tcp_v4_rcv`；查到的客户端那份记录状态是 FIN_WAIT1，且是孤儿 → `tcp_v4_do_rcv` → `tcp_rcv_state_process` net/ipv4/tcp_input.c:7170 → `tcp_ack`（确认了 FIN）→ `case TCP_FIN_WAIT1`（net/ipv4/tcp_input.c:7317）：`snd_una` 等于 `write_seq`（FIN 被确认，net/ipv4/tcp_input.c:7323）→ `tcp_set_state(FIN_WAIT2)`（net/ipv4/tcp_input.c:7326）→ 记录是 `SOCK_DEAD`，没有程序要叫醒（net/ipv4/tcp_input.c:7331）；包里带 FIN，只重设定时器（`tcp_reset_keepalive_timer`，net/ipv4/tcp_input.c:7355-7362）→ 往下处理包里的"数据"部分：`case TCP_FIN_WAIT2`（net/ipv4/tcp_input.c:7404）→ `tcp_data_queue` → `tcp_fin`（`case TCP_FIN_WAIT2`，net/ipv4/tcp_input.c:4982-4985）：`tcp_send_ack`（发出包 10，最后的确认）→ `tcp_time_wait(sk, TCP_TIME_WAIT, 0)` net/ipv4/tcp_minisocks.c:327
  - `tcp_time_wait`：`inet_twsk_alloc` net/ipv4/inet_timewait_sock.c:168（建一个 `inet_timewait_sock`）→ 抄过去几个字段：`tw_rcv_nxt`、`tw_snd_nxt`、`tw_rcv_wnd` 等（net/ipv4/tcp_minisocks.c:337-354）→ 时长设成 `TCP_TIMEWAIT_LEN`（include/net/tcp.h:142，60 秒，net/ipv4/tcp_minisocks.c:378-379）→ `inet_twsk_hashdance_schedule` net/ipv4/inet_timewait_sock.c:103（把小记录放进连接表和端口表、挂定时器，net/ipv4/tcp_minisocks.c:384）→ `tcp_done` net/ipv4/tcp.c:5060（net/ipv4/tcp_minisocks.c:394）
  - `tcp_done`：`tcp_set_state(CLOSE)`（`tcp_set_state` 里对 CLOSE 状态先 `unhash` 再改状态，net/ipv4/tcp.c:3047-3064）→ `tcp_clear_xmit_timers` → 因为 `SOCK_DEAD` 已设，直接 `inet_csk_destroy_sock` net/ipv4/inet_connection_sock.c:1259（net/ipv4/tcp.c:5080-5083）→ `sk->sk_prot->destroy` 即 `tcp_v4_destroy_sock` net/ipv4/tcp_ipv4.c:2495（清发送队列、乱序队列、放掉端口）→ `sk_stream_kill_queues` → `sock_put`
- 改了连接记录的哪些字段：
  - 服务端：`sk_state` CLOSE_WAIT → LAST_ACK；`write_seq`、`snd_nxt` 加 1；FIN 的容器进重发队列、定时器挂上；`SOCK_DEAD`。
  - 客户端：`sk_state` FIN_WAIT1 → FIN_WAIT2，然后这份 2432 字节的记录被销毁；换成一个 `inet_timewait_sock`（`tw_refcnt` 设成 3：端口表一份、连接表一份、定时器一份，net/ipv4/inet_timewait_sock.c:137-144），时长 60 秒。
- 最要紧的一小段：FIN_WAIT1 到 FIN_WAIT2，再到 TIME_WAIT 的几步，以及"销毁"和"换成小记录"在同一个函数里连着做。

net/ipv4/tcp_input.c:7323-7326
```c
		if (tp->snd_una != tp->write_seq)
			break;

		tcp_set_state(sk, TCP_FIN_WAIT2);
```

net/ipv4/tcp_input.c:4982-4985
```c
	case TCP_FIN_WAIT2:
		/* Received a FIN -- send ACK and enter TIME_WAIT. */
		tcp_send_ack(sk);
		tcp_time_wait(sk, TCP_TIME_WAIT, 0);
```

net/ipv4/tcp_minisocks.c:378-379
```c
		if (state == TCP_TIME_WAIT)
			timeo = TCP_TIMEWAIT_LEN;
```

net/ipv4/tcp_minisocks.c:384-384
```c
		inet_twsk_hashdance_schedule(tw, sk, net->ipv4.tcp_death_row.hashinfo, timeo);
```

net/ipv4/tcp_minisocks.c:394-394
```c
	tcp_done(sk);
```

  白话：第一段：自己的 FIN 被确认了，进 FIN_WAIT2。第二段：又收到对方的 FIN：回确认，进 TIME_WAIT 的处理。第三段：TIME_WAIT 的时长是一个常量，不管往返时间多少。第四段：把小记录放进查找表并挂定时器。第五段：原来的大记录销毁。小记录只记"这四个数刚用过、最后的编号是多少"，所以只要 280 字节（第三篇 §7）。
- 为什么守 60 秒：因为 C6·两端只能靠包对齐状态：最后的确认可能丢，对方会重发 FIN，得有人回；这条连接的迟到旧包可能还在路上，不能让同样的四个数马上被新连接用（第三篇 §7）。源码里 60 秒是常量 `TCP_TIMEWAIT_LEN`，没有注释说理由，见待核。
- 用到的零件：01 objects（sock 的最终命运：销毁，换成 `inet_timewait_sock`）。02 lookup（小记录顶替连接表里的位置）。10 probe0（TIME_WAIT 的定时器）。04 softirq（整条在软中断里，客户端程序早已不在，第三篇 §7 第 1 点）。11 nagle（`tcp_fin` 里的 `tcp_send_ack` 是直接发的，不过 `tcp_nagle_test`）。

## 步骤 16：服务端一侧的软中断，收到包 10（最后的 ACK）：服务端的 sock 销毁

- 谁在动：服务端一侧的软中断。服务端的程序此时已回到 accept（步骤 3 的同一个位置），和这份记录没有关系了。对应 S07 的最后一个 `.`。
- 调用链：同步骤 5 的接收路径到 `tcp_v4_rcv`；查到服务端那份记录，状态是 LAST_ACK，是孤儿（`SOCK_DEAD`）→ `tcp_v4_do_rcv` → `tcp_rcv_state_process` net/ipv4/tcp_input.c:7170 → `tcp_ack` → `case TCP_LAST_ACK`（net/ipv4/tcp_input.c:7377）：`snd_una` 等于 `write_seq`（FIN 被确认）→ `tcp_update_metrics` → `tcp_done` net/ipv4/tcp.c:5060 → `tcp_set_state(CLOSE)`、`tcp_clear_xmit_timers` → `SOCK_DEAD` 已设，`inet_csk_destroy_sock` net/ipv4/inet_connection_sock.c:1259 → `tcp_v4_destroy_sock` net/ipv4/tcp_ipv4.c:2495 → `sock_put`
- 改了连接记录的哪些字段：`sk_state` LAST_ACK → CLOSE；从连接表里摘掉（`tcp_set_state` 里的 `unhash`，net/ipv4/tcp.c:3051）；端口计数放掉；定时器清掉；内存还给内存池。这条连接在服务端一侧没有留下任何东西。监听的那份记录始终没变。
- 最要紧的一小段：LAST_ACK 收到确认，销毁。

net/ipv4/tcp_input.c:7377-7381
```c
	case TCP_LAST_ACK:
		if (tp->snd_una == tp->write_seq) {
			tcp_update_metrics(sk);
			tcp_done(sk);
			goto consume;
```

net/ipv4/tcp.c:5073-5074
```c
	tcp_set_state(sk, TCP_CLOSE);
	tcp_clear_xmit_timers(sk);
```

net/ipv4/tcp.c:5080-5083
```c
	if (!sock_flag(sk, SOCK_DEAD))
		sk->sk_state_change(sk);
	else
		inet_csk_destroy_sock(sk);
```

  白话：第一段：状态是 LAST_ACK，收到的确认正好盖住自己的 FIN，调 `tcp_done`。第二段：状态改成 CLOSE（连接表里的位置在这里放掉），定时器清掉。第三段：如果这份记录还有程序（没被标成 `SOCK_DEAD`），只叫醒它，让它自己去 close；已经是孤儿，没有程序要叫，就直接销毁。同一个 `tcp_done` 在步骤 15 里销毁了客户端的大记录，在这里销毁服务端的。
- 到这里为止，三个对象各自的寿命：file 和 socket 在 close 的系统调用里（`task_work` 在系统调用返回前）没的；sock 在 close 之后又活了一段：客户端的活到收到对方 FIN（然后换成 60 秒的小记录），服务端的活到收到最后的确认。这就是 C7·进程不一定在场 在源码里的样子：这一段时间里 sock 靠软中断收包、靠定时器重发，没有程序。
- 用到的零件：01 objects（sock 的销毁）。04 softirq。02 lookup（`tcp_set_state` 里的 `unhash`）。10 probe0（`tcp_clear_xmit_timers` 把这份记录上所有定时器清掉）。

## 十二个零件在这条线上出现的位置

表里的数字是上面的步骤号。"出现"指这一步里源码走到了这个零件的代码（有的是真正起作用，有的是检查通过没有触发，括号里写明）。

| 零件 | 出现的步骤 | 在这条线上做的事 |
|---|---|---|
| 01 objects | 1、2、7、8、14、15、16 | 步骤 1 建 sock、socket、file 并互相指上；步骤 7 `sk_clone` 建连接用的新 sock；步骤 8 `sock_graft` 把新 sock 和新 socket 连上；步骤 14 file 和 socket 先没、sock 变孤儿；步骤 15、16 sock 销毁 |
| 02 lookup | 2、4、5、6、7、11、13、14、15、16 | 步骤 4 `inet_hash_connect` 把客户端记录放进连接表；步骤 5 先查连接表（没有）再查监听表；步骤 7 新 sock 顶替连接表里的 `request_sock`；之后每个包都先 `__inet_lookup_established`；步骤 15 小记录顶替大记录 |
| 03 skb | 4、5、9、10、11、12、13、14 | 步骤 9 数据拷进容器的页里、容器进发送队列；步骤 10 发出去的是克隆、原件留作底稿；步骤 11 容器进接收队列；步骤 12 数据拷给程序、容器释放；步骤 13 原件在确认到后才释放 |
| 04 softirq | 5、6、7、10、11、13、14、15、16 | 握手、收包、收确认、收结束包都在软中断里；步骤 10 里 write 借着打开软中断的机会当场跑软中断 |
| 05 backlog | 3、6、7、8、9、11、12 | 睡之前放锁（3、4、8）；`tcp_v4_rcv` 判断"程序占着没有"（6、7、11，这条线上每次都没占着，所以没走 `tcp_add_backlog`）；程序处理时占着（9、12），`release_sock` 补做待办（10、12，这条线上待办是空的） |
| 06 acceptq | 2、5、7、8 | 步骤 2 定 `sk_max_ack_backlog`；步骤 5 判断两处排队、握到一半的 `qlen` 加 1；步骤 7 握完的挂进 `rskq_accept_tail`、`sk_ack_backlog` 加 1；步骤 8 取出（这条线上没有任何一处满） |
| 07 fastrexmit | 10、13 | 步骤 10 挂"超时之前的试探"定时器；步骤 13 `tcp_ack` 里 `tcp_fastretrans_alert` 的调用点（这条线上确认不可疑，没进） |
| 08 cwnd | 1、6、10、13 | 步骤 1、6 设起步窗口 10；步骤 10 `tcp_cwnd_test` 这一道（通过）；步骤 13 `tcp_cong_control` 按确认涨窗口 |
| 09 sndbuf | 1、9、10、11、12、13 | 步骤 1 定 `sk_sndbuf`、`sk_rcvbuf` 的初值；步骤 9 `sk_stream_memory_free`（有地方，通过）；步骤 10 副本记 `sk_wmem_alloc`、原件记 `sk_wmem_queued`；步骤 11、12 `sk_rmem_alloc` 加减；步骤 13 `sk_wmem_queued` 减回去 |
| 10 probe0 | 4、6、10、13、14、15、16 | 步骤 4 挂 SYN 的重发定时器；步骤 6 撤掉；步骤 10 挂数据的重发定时器（可能换成试探定时器），`tcp_check_probe_timer` 的判断（没发出去时才挂零窗口探测，这次没触发）；步骤 13 撤掉；步骤 14、15 FIN 的定时器、延迟确认定时器、TIME_WAIT 的 60 秒；步骤 16 清掉全部定时器 |
| 11 nagle | 10、11、12、14 | 步骤 10 `tcp_nagle_test` 这一道（通过：没有在路上的包），`tcp_should_autocork`（重发队列空，不合并），`tcp_event_data_sent` 里一问一答计数；步骤 11 快确认（延迟确认没走）；步骤 14 `tcp_fin` 进入一问一答模式，确认走 `tcp_send_delayed_ack` 并带在 FIN 里 |
| 12 tso | 9、10 | 步骤 9 `tcp_send_mss` 算 `size_goal`；步骤 10 `tcp_set_skb_tso_segs` 算出 1 个包，`tcp_tso_should_defer`、`tcp_mss_split_point` 没走（6 字节）；`max_segs = tcp_tso_segs`（net/ipv4/tcp_output.c:2994）这一行在循环前算出，这次没起作用 |

## 待核

1. fs/open.c 不在手头的源码里：`SYSCALL_DEFINE1(close)` 和 `filp_close` 的定义没看到。步骤 14 里"close_fd → filp_close → fput"这一段，只有 `close_fd`（fs/file.c:745 调用了 `filp_close`）和 `fput`（fs/file_table.c:543）看到了；`filp_close` 里是不是直接调 `fput`，没有核对。
2. 任务单写"四个关闭用的包"，第一篇 S07 日志和第三篇 §7 都是三个包（F.、F.、.）。这里按日志写三个。
3. 第三篇 §4.2 第 4 阵写"`inet_csk_complete_hashdance`：把它挂进'按四个数找'的表"。7.0 的源码里，新 sock 放进连接表的是 `tcp_v4_syn_recv_sock` 里的 `inet_ehash_nolisten`（net/ipv4/tcp_ipv4.c:1789，顶替 `request_sock`），`inet_csk_complete_hashdance` 做的是把 `request_sock` 从"握到一半"的统计里去掉并挂进"握完等 accept"的队列（net/ipv4/inet_connection_sock.c:1407-1442）。对不上，正文引用第三篇这句时要改。
4. 第三篇 §4.2 第 1 阵写"`tcp_v4_connect`：挑一个本端端口，状态变成 SYN_SENT"。源码里是先 `tcp_set_state(SYN_SENT)`（net/ipv4/tcp_ipv4.c:306），再 `inet_hash_connect` 挑端口（net/ipv4/tcp_ipv4.c:307）。顺序相反，影响不大。
5. 第三篇 §5.1 写 `tcp_event_new_data_sent → tcp_rearm_rto` 之后"上重发定时器"。7.0 里 `tcp_write_xmit` 末尾还会调 `tcp_schedule_loss_probe`（net/ipv4/tcp_output.c:3095），在默认的 `tcp_early_retrans = 3` 且连接用了选择确认时，会把定时器换成 `ICSK_TIME_LOSS_PROBE`（net/ipv4/tcp_output.c:3146）。echo 那一次实际挂着的是哪种，没有量。要在虚拟机里看 `icsk_pending`（或者 `ss -o` 的 timer 栏）才能确定。
6. 步骤 11：这次服务端收到包 4 走的是慢路（第三篇的函数序列里 `tcp_ack` 后面是 `tcp_data_queue`）。7.0 的 `tcp_rcv_established` 有 header prediction 的快路（net/ipv4/tcp_input.c:6559），快路会直接 `tcp_queue_rcv`，不经过 `tcp_data_queue`。`pred_flags` 在服务端是 `tcp_rcv_state_process` 里的 `tcp_fast_path_on` 设的（net/ipv4/tcp_input.c:7311），客户端在 `tcp_finish_connect` 里只有 `snd_wscale` 为 0 才设（net/ipv4/tcp_input.c:6778-6781）。这次为什么服务端也走了慢路，源码里的条件有：窗口字段不一样（`pred_flags` 里含窗口，include/net/tcp.h:1896-1899）、`tcp_flag_word` 对不上；哪一个成立没有量。
7. 步骤 11 的"包 5 当场发"：源码里的条件是 `tcp_in_quickack_mode`（net/ipv4/tcp_input.c:336）为真，前提是 `tcp_event_data_recv` 在第一个数据包时设了快确认（net/ipv4/tcp_input.c:1034）。这和实测吻合，但这次没有在运行里读 `icsk_ack.quick` 的值，是读源码推出来的。
8. 步骤 14 的"服务端没有单独回确认，确认带在 FIN 里"：源码里的路径是 `tcp_fin` 设一问一答模式、`__tcp_ack_snd_check` 走到 `tcp_send_delayed_ack`；之后服务端的 FIN 发出时 `tcp_event_ack_sent` 撤掉延迟确认定时器。第三篇实测是 3 个包，和这条路径一致；中间每个条件的值（`rcv_nxt - rcv_wup` 和 `rcv_mss` 的比较、`pending` 的位）没有读过运行时的值。
9. kernel/softirq.c 里 `__local_bh_enable_ip` 有两份：258 行（PREEMPT_RT）和 427 行（普通）。步骤 10 引用的是 427 行那份，前提是虚拟机内核没开 PREEMPT_RT。内核的配置文件不在手头的源码里，没有核对。
10. 步骤 5 里"先放进表、再发 SYN-ACK，是因为对方的第三个包可能比放表还早到"：这是我对顺序的解释，源码注释（net/ipv4/inet_connection_sock.c:1151、1156）只写了"定时器在插入成功后才设"和"让查找看到之前，先把字段都写好"，没有直接写这条理由。
11. 步骤 5 里"为什么先建 328 字节的小记录"：这是第三篇的通行说法（防伪造 SYN 耗光内存）。源码里能看到的事实是：`tcp_conn_request` 建的是 `request_sock`，`tcp_v4_syn_recv_sock` 才建 `tcp_sock`；"防伪造"这个理由，在 `tcp_conn_request` 的代码和注释里没有找到直接的话（有 `syncookies` 的相关逻辑，net/ipv4/tcp_input.c:7669-7676）。328、2432、280 这几个字节数是第一篇从 slabinfo 里读的，7.0 源码里只有 `sizeof(struct tcp_sock)` 这类表达式（net/ipv4/tcp_ipv4.c:3457），具体数字取决于编译配置，没有在源码里核。
12. 步骤 15 的"为什么守 60 秒"：源码里 60 秒是常量 `TCP_TIMEWAIT_LEN`（include/net/tcp.h:142），没有找到说明理由的注释；两条理由是第三篇的通行解释。
13. 步骤 9 说数据放在页里（frags）：这是从 `tcp_sendmsg_locked` 的普通路径（`zc == 0`）读出来的（net/ipv4/tcp.c:1295-1338）。第三篇 H16 里"6 字节、966 字节内存"的 966 是怎么算出来的（`SKB_TRUESIZE`、`skb_end_offset` 加上页的部分），没有核对。
14. 步骤 8、11、13 里"睡着时锁是放掉的，所以软中断可以直接处理"：`sk_wait_event` 先 `release_sock`（include/net/sock.h:1222）这一点是源码里直接看到的；这条线上 H15 说的"程序占着锁时到的包进待办"没有在这个 echo 里出现，要看后面第 05 节的实验。
15. 步骤 10 里 `veth_xmit` 走 `__netif_rx` 而不是 XDP 的环：取决于 `use_napi`（drivers/net/veth.c:373-374，有 XDP 程序或开了 GRO 才为真）。第三篇 §6.2 的函数序列里是 `__netif_rx`，和"没有 XDP、没开 GRO"一致；虚拟机里这对 veth 的 GRO 设置没有核。
