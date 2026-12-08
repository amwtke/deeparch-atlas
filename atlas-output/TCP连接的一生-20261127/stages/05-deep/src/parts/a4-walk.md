## §3 echo 那次实验，顺着源码走一遍

先说结论：这一节把 echo 实验拆成 16 步，每步在 7.0 源码里找到入口函数，并用函数跟踪核对：正文列的 71 个函数里 60 个跟踪到，15 步的次序和读源码得出的一致，11 个被内联跟踪不到。10 个包里 6 个由软中断当场处理，4 个因为程序占着连接记录，进了待办队列，由程序放锁时处理，全部借的是发包程序的系统调用。客户端的连接记录在步骤 4 出生、步骤 15 销毁并换成只留 60 秒的小记录，服务端的在步骤 7 出生、步骤 16 销毁。十二个零件都出现了，待办队列用到 4 次，其余十一个的判断一次也没触发，要看它们起作用，得到后面十二节去改。

### §3.1 这条线上有什么

服务端的程序依次做 socket、bind、listen、accept、read、write、close，客户端的程序做 socket、connect、write、read、close。服务端先启动，停在 accept（第一篇 §3.2）；客户端连上去，写 hello 加换行共 6 个字节，服务端原样写回（第一篇 §3.3）；最后客户端先 close，服务端读到 0 以后也 close（第一篇 §8）。线上一共 10 个包：

| 包号 | 方向 | 标志 | 数据 | 哪一步发、哪一步收 | 第一篇的哪一段 |
|---|---|---|---|---|---|
| 1 | 客户端到服务端 | S | 0 | 步骤 4 发、步骤 5 收 | §3.3 握手 |
| 2 | 服务端到客户端 | S. | 0 | 步骤 5 发、步骤 6 收 | §3.3 握手 |
| 3 | 客户端到服务端 | . | 0 | 步骤 6 发、步骤 7 收 | §3.3 握手 |
| 4 | 客户端到服务端 | P. | 6 字节 | 步骤 10 发、步骤 11 收 | §3.3 一次收发 |
| 5 | 服务端到客户端 | . | 0 | 步骤 11 发、步骤 13 收 | §3.3 一次收发 |
| 6 | 服务端到客户端 | P. | 6 字节 | 步骤 12 发、步骤 13 收 | §3.3 一次收发 |
| 7 | 客户端到服务端 | . | 0 | 步骤 13 发、步骤 13 收 | §3.3 一次收发 |
| 8 | 客户端到服务端 | F. | 0 | 步骤 14 发、步骤 14 收 | §8 关闭 |
| 9 | 服务端到客户端 | F. | 0 | 步骤 15 发、步骤 15 收 | §8 关闭 |
| 10 | 客户端到服务端 | . | 0 | 步骤 15 发、步骤 16 收 | §8 关闭 |

标志按 tcpdump 的写法：S 是 SYN，点是 ACK，P 是 PSH，F 是 FIN。

这条线上的事分两件说。第一件，收包的入口 tcp_v4_rcv 都在软中断里。第二件，这个包是谁处理的：10 个包里，包 1、3、4、6、8、9 由软中断当场处理；包 2、5、7、10 到的时候，程序正在系统调用里占着这份连接记录，软中断只能把包挂进待办队列（记录被占着时，收到的包先排在这里），由程序自己在系统调用里放锁时处理（日志 base-summary.txt 的 tcp_add_backlog_pkts 一项）。另外，这次实验两端在同一台机器上：每个包从发出到被对端收到，都在发包程序的系统调用里、同一个 CPU 上当场跑完，软中断借的是发包程序的时间，10 个包没有一个是 ksoftirqd（内核专门跑软中断的线程）收的；三次握手整个发生在客户端 connect 这一次系统调用里。换成两台机器，对端的软中断是在对端机器上、由网卡中断引出来的，不会借发包程序的时间，哪些包进待办队列也会不一样，这一点这次没有量。定时器只挂上和撤掉，没有一个到点。两端是同一个内核里的两个网络命名空间（一台机器里互相隔开的几套网络，各有各的网卡、路由和连接表），中间的 router 是第三个，只转发包，没有连接记录。

调用链里标着（内联）的函数，在这个内核里没有独立的函数体，行号来自源码，跟踪不到；这样的函数有 11 个（日志 base-attach.log）。

![§3 十六步总图](pics/05-walk-overview.svg)

从上往下是时间，分建、握手、一次收发、关闭四段；中间一道是线上的 10 个包，两边的细带是两份连接记录从出生到销毁。

十六步一览：

| 步 | 谁在动 | 从哪个函数进来 | 连接记录上最要紧的一个变化 | 走到的零件 |
|---|---|---|---|---|
| 1 | 服务端的程序 | `__sys_socket` `net/socket.c:1742` | 新连接记录出生，sk_state 是 CLOSE | §5、§12、§13 |
| 2 | 服务端的程序 | `inet_listen` `net/ipv4/af_inet.c:238` | sk_state：CLOSE → LISTEN | §5、§6、§10 |
| 3 | 服务端的程序 | `inet_csk_wait_for_connect` `net/ipv4/inet_connection_sock.c:602` | 监听记录没变，程序睡在它的等待队列上 | §5、§9、§10 |
| 4 | 客户端的程序（connect 里，包 1 到包 3 都借它的时间） | `tcp_v4_connect` `net/ipv4/tcp_ipv4.c:222` | sk_state：CLOSE → SYN_SENT | §6、§7、§8、§9、§14 |
| 5 | 服务端一侧的软中断，借客户端 connect 的时间，当场处理 | `tcp_v4_rcv` `net/ipv4/tcp_ipv4.c:2147` | 新出现一个握到一半的记录 | §6、§7、§8、§10、§14 |
| 6 | 软中断收下，客户端的程序在 connect 里处理 | `tcp_v4_rcv` `net/ipv4/tcp_ipv4.c:2147` | sk_state：SYN_SENT → ESTABLISHED | §6、§8、§9、§12、§14 |
| 7 | 服务端一侧的软中断，借客户端 connect 的时间，当场处理 | `tcp_check_req` `net/ipv4/tcp_minisocks.c:690` | 新出现完整的连接记录，状态 ESTABLISHED | §5、§6、§8、§9、§10 |
| 8 | 服务端的程序 | `inet_accept` `net/ipv4/af_inet.c:788` | 新连接记录和新 socket 互相指上 | §5、§9、§10 |
| 9 | 客户端的程序 | `tcp_sendmsg_locked` `net/ipv4/tcp.c:1130` | 发送队列多一个容器，write_seq 加 6 | §7、§9、§13、§16 |
| 10 | 客户端的程序（write 里） | `tcp_write_xmit` `net/ipv4/tcp_output.c:2966` | 容器移到重发队列，packets_out：0 → 1 | §7、§9、§11、§12、§13、§14、§15、§16 |
| 11 | 服务端一侧的软中断，借客户端 write 的时间，当场处理 | `tcp_rcv_established` `net/ipv4/tcp_input.c:6519` | 容器进接收队列，rcv_nxt 加 6 | §6、§7、§8、§9、§11、§13、§15 |
| 12 | 服务端的程序 | `tcp_recvmsg_locked` `net/ipv4/tcp.c:2687` | copied_seq 加 6，回声进发送队列 | §7、§9、§13、§15 |
| 13 | 软中断收下包 5、6、7：包 6 当场处理，包 5、7 进待办队列由程序处理；客户端的程序读走 6 字节 | `tcp_ack` `net/ipv4/tcp_input.c:4246` | 重发队列清空，packets_out 回到 0 | §6、§7、§8、§9、§11、§12、§13、§14 |
| 14 | 客户端的程序 close，服务端一侧的软中断借它的时间当场处理包 8，服务端的程序读到 0 | `tcp_close` `net/ipv4/tcp.c:3347` | sk_state：ESTABLISHED → FIN_WAIT1 | §5、§6、§7、§8、§9、§14、§15 |
| 15 | 服务端的程序 close，客户端一侧的软中断借它的时间当场处理包 9 | `tcp_fin` `net/ipv4/tcp_input.c:4947` | 客户端的连接记录销毁，换成小记录 | §5、§6、§8、§14、§15 |
| 16 | 软中断收下包 10，服务端的程序在 close 里处理 | `tcp_rcv_state_process` `net/ipv4/tcp_input.c:7170` | sk_state：LAST_ACK → CLOSE，销毁 | §5、§6、§8、§9、§14 |

### §3.2 建：服务端准备好（步骤 1 到 3）

这一段只有服务端的程序在动，没有包发出。做成的事：造出 file、socket、连接记录三个对象并互相指上，占住端口并把连接记录登记成等连接的，最后睡在 accept 里。服务端的连接记录从 CLOSE 变成 LISTEN。

![§3 建：服务端准备好](pics/05-walk-1-setup.svg)

图上三张卡片是步骤 1 到 3，紫色小卡片是这一步改的字段，右上角的标签是走到的零件。

#### 步骤 1：服务端 socket()：建出三个对象

服务端的程序在系统调用里，对应第一篇 S03 的 socket 那一行，没有包。

```
__sys_socket              net/socket.c:1742
  __sock_create           net/socket.c:1534
    inet_create           net/ipv4/af_inet.c:260
      sk_alloc            net/core/sock.c:2296
      sock_init_data      net/core/sock.c:3767
```

源码 `net/core/sock.c:3706-3715`：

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

这几行在 sock_init_data 里：连接记录先是 CLOSE 状态，然后和 socket 互相指上，等待队列用 socket 自带的那个。分成三个对象，是因为 C7·进程不一定在场：file 随 fd 和进程走，连接记录要在程序走了以后继续重发、接对方的结束包，所以寿命要和 file 分开，步骤 14 到 16 能看到它们各在哪里结束。

连接记录上变了：新出生的记录里，sk_state 是 CLOSE，重发超时（icsk_rto）是 1 秒，拥塞窗口的初值是 10 个包；fd、file、socket、连接记录一路互相指上。这时没有包发出，也没进任何查找表。

走到的零件：§5 两个对象（三个对象的建立和互相指向）；§12 拥塞窗口（只是设了初值 10，握手完成时还会再设一次）；§13 两个缓冲区（发送和接收缓冲区上限的初值）。

#### 步骤 2：服务端 bind() 和 listen()：占住端口，登记成等连接的

服务端的程序在系统调用里，对应 S03 的 bind、listen 两行，没有包。

```
inet_bind                 net/ipv4/af_inet.c:473
  __inet_bind             net/ipv4/af_inet.c:479
    inet_csk_get_port     net/ipv4/inet_connection_sock.c:501
inet_listen               net/ipv4/af_inet.c:238
  inet_csk_listen_start   net/ipv4/inet_connection_sock.c:1322
    inet_hash             net/ipv4/inet_hashtables.c:781
```

源码 `net/ipv4/inet_connection_sock.c:1342-1348`：

```c
	inet_sk_state_store(sk, TCP_LISTEN);
	err = sk->sk_prot->get_port(sk, inet->inet_num);
	if (!err) {
		inet->inet_sport = htons(inet->inet_num);

		sk_dst_reset(sk);
		err = sk->sk_prot->hash(sk);
```

状态先改成 LISTEN，再占端口，最后放进监听表，所以握手包找得到这份记录的时候，端口已经占好了。因为握手要排队，队列不能无限长（C8·一台机器上很多程序，内存是大家的），listen 要程序给一个数，内核再用可调项 somaxconn 封顶，存在 sk_max_ack_backlog 里，步骤 5、7 会用到它。

连接记录上变了：sk_state 从 CLOSE 变成 LISTEN；端口 9000 登记进端口表；sk_max_ack_backlog 设成 16（echo_server 传的数）；握完等 accept 的队列是空的，sk_ack_backlog 是 0；这份记录放进监听表，不放进连接表。

走到的零件：§10 握手排队（两个计数和握完等 accept 的队列在这里出生，还没有人用）；§6 包找连接记录（监听表和连接表是两张表，这份记录进了监听表）；§5 两个对象（同一份连接记录，状态从 CLOSE 变 LISTEN）。

#### 步骤 3：服务端 accept()：队列空，睡下

服务端的程序在系统调用里，对应 S03 最后一行：accept 没有返回值。

```
__sys_accept4             net/socket.c:2037
  do_accept               net/socket.c:1951
    inet_accept           net/ipv4/af_inet.c:788
      inet_csk_accept     net/ipv4/inet_connection_sock.c:650
        inet_csk_wait_for_connect  net/ipv4/inet_connection_sock.c:602
```

源码 `net/ipv4/inet_connection_sock.c:622-628`：

```c
	for (;;) {
		prepare_to_wait_exclusive(sk_sleep(sk), &wait,
					  TASK_INTERRUPTIBLE);
		release_sock(sk);
		if (reqsk_queue_empty(&icsk->icsk_accept_queue))
			timeo = schedule_timeout(timeo);
		sched_annotate_sleep();
```

循环里每一轮：把自己登记进监听记录的等待队列、放锁、队列还是空就睡、醒来再拿锁。登记用的是独占方式，一个连接来只叫醒一个等 accept 的程序。放锁很要紧：程序睡着的时候包到了，软中断要能直接处理，不能被睡着的程序挡着（步骤 7 会用到）。

连接记录上变了：监听记录上没有字段变。变的是程序：它登记进监听记录的等待队列，任务状态改成可中断的睡眠；握完等 accept 的队列还是空的。

走到的零件：§10 握手排队（判断队列是不是空）；§9 一把锁和待办队列（睡前放锁，软中断才能直接处理包）；§5 两个对象（accept 先备好新的 file 和 socket，它们这时还没有连接记录）。

### §3.3 握手：三个包（步骤 4 到 8）

这一段是包 1（SYN）、包 2（SYN-ACK）、包 3（ACK）。客户端的连接记录从 CLOSE 经 SYN_SENT 到 ESTABLISHED；服务端先有一个握到一半的记录，包 3 到了才有完整的连接记录；最后服务端的程序从 accept 返回，睡在 read 里。结束时两端都是 ESTABLISHED。三次握手整个发生在客户端 connect 这一次系统调用里，三个包的收发都借它的时间。

![§3 握手：三个包](pics/05-walk-2-handshake.svg)

图上橙色箭头是 10 个包里的前 3 个，灰色虚线是软中断叫醒睡着的程序。

#### 步骤 4：客户端 connect()：发出包 1

客户端的程序在系统调用里，对应第一篇 §3.3 的 connect 和包 1。包 1 到包 3 的收发都在这一次 connect 里完成（日志 base-steps.txt）。客户端的 socket() 同步骤 1，这里不重复。

```
__inet_stream_connect       net/ipv4/af_inet.c:632
  tcp_v4_connect            net/ipv4/tcp_ipv4.c:222
    inet_hash_connect       net/ipv4/inet_hashtables.c:1231
    tcp_connect             net/ipv4/tcp_output.c:4296
      tcp_transmit_skb      net/ipv4/tcp_output.c:1708（内联）
  inet_wait_for_connect     net/ipv4/af_inet.c:604（内联）
```

源码 `net/ipv4/tcp_ipv4.c:306-307`：

```c
	tcp_set_state(sk, TCP_SYN_SENT);
	err = inet_hash_connect(tcp_death_row, sk);
```

先把状态改成 SYN_SENT，再选本端端口并把这份记录放进连接表，然后才发 SYN。放进表在发包之前，因为对方回的包要靠这张表找到这份记录。SYN 和数据包一样：因为 C1·发包带上指纹，SYN 丢了没人通知，所以 SYN 占一个编号，包的容器留在重发队列里当底稿，并挂上重发定时器，没人回就按 icsk_rto 重发。程序随后留在 connect 里等握手完成。

连接记录上变了：sk_state 从 CLOSE 变成 SYN_SENT；本端端口是内核挑的（范围是 32768 到 60999，第一篇 §2.2；第一篇那次挑到 41728，这一篇跟踪的三遍是 48430、46304、50604）；write_seq 取随机的起始编号，SYN 占一个编号所以加 1；重发队列里多了带 SYN 的容器，packets_out 是 1，重发定时器挂上，初始时长是常量 1 秒；挂的确实是重发定时器：步骤 6 处理包 2 时读到 icsk_pending 是 1（ICSK_TIME_RETRANS），三遍都是。

走到的零件：§6 包找连接记录（这份记录在发 SYN 之前放进了连接表）；§14 连接身上的定时器（第一次挂上重发定时器）；§7 包的容器（SYN 也是一个包的容器，放进重发队列）；§8 三个入口（发 SYN 在程序自己的时间里）；§9 一把锁和待办队列（connect 里程序占着这份记录；等握手完成要放锁，放锁时才处理待办队列里的包，见步骤 6）。

#### 步骤 5：服务端一侧的软中断收到包 1，记一个握到一半的记录，回包 2

服务端一侧的软中断，对应包 1 到达、包 2 发出（第一篇 §3.3）。借的是客户端 connect 系统调用的时间，同一个 CPU，不是 ksoftirqd，包 1 当场处理。包是 router 的网卡通过 veth 交过来的，走普通的收包队列（enqueue_to_backlog 再到 process_backlog），veth 自己的收包函数 veth_poll 三遍里一次都没被调到，这对 veth 的 GRO 是关的（日志 base-summary.txt 的 q1 各项、base-env.log）。

```
net_rx_action             net/core/dev.c:7890
  process_backlog         net/core/dev.c:6623
    ip_local_deliver      net/ipv4/ip_input.c:250
      tcp_v4_rcv          net/ipv4/tcp_ipv4.c:2147
        __inet_lookup_listener  net/ipv4/inet_hashtables.c:462
        tcp_v4_do_rcv     net/ipv4/tcp_ipv4.c:1859
          tcp_conn_request  net/ipv4/tcp_input.c:7640
            tcp_v4_send_synack  net/ipv4/tcp_ipv4.c:1182
```

源码 `net/ipv4/tcp_input.c:7793-7801`：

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

查表先查连接表，没有，再按监听地址查监听表，找到步骤 2 登记的那份（跟踪查监听表那个函数只能用 kprobe，它没有 fentry 的登记，命中的位置是对的，日志 base-attach.log）。监听记录这时只建一个握到一半的记录（request_sock），先放进连接表，再回 SYN-ACK；建之前判断了两处排队，都没满。源码里没有写先放表再发包的理由，也没有写只建小记录的理由；第三篇 §4.2 对后一点的解释是：第一个包谁都能发、来源地址可以伪造，每来一个就建 2368 字节的连接记录会把内存耗光（C6·两端只能靠包对齐状态），而握到一半的记录只有 328 字节（2368 是这一篇自己编的内核上的大小，第一篇在发行版内核上读到的是 2432，见 §2.1）。

连接记录上变了：新出现的是握到一半的记录，不是完整的连接记录；它的状态是 TCP_NEW_SYN_RECV，记着客户端的起始编号和服务端自己的起始编号，自带一个给 SYN-ACK 重发用的定时器，放在连接表里。监听记录上握到一半的计数 qlen 加 1，sk_ack_backlog 不变（握完才加）。

走到的零件：§6 包找连接记录（连接表查不到、监听表查到；握到一半的记录放进连接表）；§8 三个入口（整条接收路径在软中断里，借客户端 connect 的时间）；§10 握手排队（两处上限各判断了一次，都没满；qlen 加 1）；§7 包的容器（SYN 和 SYN-ACK 各是一个容器）；§14 连接身上的定时器（握到一半的记录自带 SYN-ACK 的重发定时器）。

#### 步骤 6：客户端一侧的软中断收下包 2，客户端的程序在 connect 里处理它，变成 ESTABLISHED，回包 3

对应包 2 到达、包 3 发出。软中断借的是客户端自己 connect 系统调用的时间；包 2 到的时候，客户端的程序正在 connect 里占着这份连接记录，所以 tcp_v4_rcv 把包挂进待办队列就结束了，不当场处理（日志 base-steps.txt 的包表：包 2 的窗口里没有 tcp_v4_do_rcv，有 tcp_add_backlog）。

```
（收包的公共路径，同步骤 5，到 tcp_v4_rcv，在软中断里）
tcp_v4_rcv                  net/ipv4/tcp_ipv4.c:2147
  tcp_add_backlog           net/ipv4/tcp_ipv4.c:1973
（客户端的程序在 connect 里放锁时调到，不在软中断里）
tcp_v4_do_rcv               net/ipv4/tcp_ipv4.c:1859
  tcp_rcv_synsent_state_process  net/ipv4/tcp_input.c:6872（内联）
    tcp_ack                 net/ipv4/tcp_input.c:4246
    tcp_finish_connect      net/ipv4/tcp_input.c:6753
```

源码 `net/ipv4/tcp_ipv4.c:2318-2323`：

```c
	if (!sock_owned_by_user(sk)) {
		ret = tcp_v4_do_rcv(sk, skb);
	} else {
		if (tcp_add_backlog(sk, skb, &drop_reason))
			goto discard_and_relse;
	}
```

tcp_v4_rcv 先看程序有没有占着这份记录：占着，就走第二个分支，把包挂进待办队列，程序放锁时再处理。这次占着它的是 connect（日志没有直接记下谁占着，是从处理包 2 的 tcp_v4_do_rcv 出现在同一个 comm、不在软中断里、紧跟 __release_sock 推出来的，见 §3.6）。放锁以后依次处理：SYN-ACK 确认了 SYN，SYN 的底稿从重发队列删掉，重发定时器撤掉；状态改成 ESTABLISHED；随后回第三个包。这些都是程序在系统调用里做的，不是软中断。

连接记录上变了：sk_state 从 SYN_SENT 变成 ESTABLISHED；rcv_nxt 取服务端起始编号加 1；重发队列清空，packets_out 回到 0；拥塞窗口设成 10 个包。

走到的零件：§6 包找连接记录（步骤 4 放进表的记录在这里被查到）；§9 一把锁和待办队列（tcp_v4_rcv 判断程序占着这份记录，包 2 进待办队列，程序放锁时处理）；§12 拥塞窗口（握手完成时设成起步值 10）；§14 连接身上的定时器（SYN 的重发定时器撤掉）；§8 三个入口（收包的入口在软中断里，借客户端 connect 的时间；处理在程序的时间里）。

#### 步骤 7：服务端一侧的软中断收到包 3，建出连接记录，挂进握完等 accept 的队列，叫醒 accept

服务端一侧的软中断，对应包 3 到达，这一步不发包；借的是客户端 connect 的时间，包 3 当场处理（在 tcp_check_req 里处理，没有经过 tcp_v4_do_rcv）；服务端的程序还睡在 accept 里。

```
（收包的公共路径，同步骤 5，到 tcp_v4_rcv）
tcp_v4_rcv                   net/ipv4/tcp_ipv4.c:2147
  tcp_check_req              net/ipv4/tcp_minisocks.c:690
    tcp_v4_syn_recv_sock     net/ipv4/tcp_ipv4.c:1702
      inet_ehash_nolisten    net/ipv4/inet_hashtables.c:742
    inet_csk_complete_hashdance  net/ipv4/inet_connection_sock.c:1407
```

源码 `net/ipv4/tcp_minisocks.c:1003-1007`：

```c
	if (!sock_owned_by_user(child)) {
		reason = tcp_rcv_state_process(child, skb);
		/* Wakeup parent, send SIGIO */
		if (state == TCP_SYN_RECV && child->sk_state != state)
			READ_ONCE(parent->sk_data_ready)(parent);
```

新记录的下一个要收的编号取客户端起始编号加 1，握手在这里对齐（C6·两端只能靠包对齐状态）。同一个包再喂给新记录走一遍收包处理，状态从 SYN_RECV 变成 ESTABLISHED，才叫醒睡在监听记录上的 accept（上面几行）。新记录放进连接表、顶替握到一半的记录的，是 inet_ehash_nolisten；第三篇 §4.2 说是 inet_csk_complete_hashdance 挂进去的，这一句写得不准，以这里为准，后者做的是把握到一半的记录从统计里去掉、把新记录挂进握完等 accept 的队列。

连接记录上变了：服务端出现一份完整的连接记录，sk_state 先是 SYN_RECV，随即变成 ESTABLISHED，rcv_nxt 是客户端起始编号加 1，这时它还没有 socket 和 file。连接表里握到一半的记录的位置换成了这份新记录；监听记录上 qlen 减 1，sk_ack_backlog 加 1，新记录挂在握完等 accept 的队列尾部。

走到的零件：§5 两个对象（用 sk_clone 把监听记录复制成新的连接记录，这时还没有 socket 和 file）；§6 包找连接记录（新记录顶替连接表里的小记录）；§10 握手排队（挂进握完的队列，sk_ack_backlog 加 1；挂之前再判断了一次队列满没满，没满）；§9 一把锁和待办队列（tcp_child_process 判断程序有没有占着新记录，没占）；§8 三个入口（整条在软中断里，借客户端 connect 的时间）。

#### 步骤 8：服务端的程序 accept() 返回，随后 read() 睡下

服务端的程序被步骤 7 叫醒，在系统调用里，对应第一篇 §3.3 的 accept 返回 4 号 fd，和 read 等了 1.002640 秒。

```
inet_accept              net/ipv4/af_inet.c:788
  inet_csk_accept        net/ipv4/inet_connection_sock.c:650
  __inet_accept          net/ipv4/af_inet.c:762
    sock_graft           include/net/sock.h:2132（内联）
tcp_recvmsg_locked       net/ipv4/tcp.c:2687
  sk_wait_data           net/core/sock.c:3257
```

源码 `include/net/sock.h:2136-2138`：

```c
	rcu_assign_pointer(sk->sk_wq, &parent->wq);
	parent->sk = sk;
	sk_set_socket(sk, parent);
```

accept 醒来后先从握完等 accept 的队列头取出步骤 7 挂上的记录，sk_ack_backlog 减 1；然后把这份连接记录和事先备好的 socket 互相指上（上面三行），新 file 放进 fd 表，得到 4 号。三个对象到这里才连成一串：fd 4、file、socket、连接记录。接着服务端调 read，接收队列是空的，放掉锁睡下；三遍里这第一次 read 都睡在这里（日志 base-summary.txt 的 run1_server_first_read_slept 等三项）。睡着时到的包由软中断直接处理，步骤 11 的包 4 就是。

连接记录上变了：新连接记录的 sk_socket 指向新 socket，sk_wq 换成 socket 自带的等待队列；监听记录的 sk_ack_backlog 减 1，握完的队列回到空；服务端的程序登记进新连接记录的等待队列，睡在 read 里。

走到的零件：§5 两个对象（三个对象到这里连成一串，握到一半的小记录最后一个引用放掉）；§10 握手排队（从握完的队列取出，这条线上两处排队都没满过）；§9 一把锁和待办队列（read 睡前放锁，睡着时软中断可以直接处理包）。

### §3.4 一次收发：四个包（步骤 9 到 13）

这一段是包 4（hello，6 字节）、包 5（对它的确认）、包 6（回声，6 字节）、包 7（对回声的确认）。数据先拷进内核，排进发送队列，发出去的是副本，原件留作底稿，确认回来才删。结束时两端都是 ESTABLISHED，两端的发送队列、重发队列、接收队列都是空的，发包时挂的定时器都撤掉了。

![§3 一次收发：四个包](pics/05-walk-3-data.svg)

图上橙色箭头是包 4 到包 7，每一步的紫色小卡片是那一步改的队列和计数。

#### 步骤 9：客户端 write()：数据拷进内核，排进发送队列

客户端的程序在系统调用里，对应第一篇 §3.3 的 write 返回 6，这时还没有包发出。

```
sock_write_iter          net/socket.c:1175
  inet_sendmsg           net/ipv4/af_inet.c:858
    tcp_sendmsg          net/ipv4/tcp.c:1460
      tcp_sendmsg_locked net/ipv4/tcp.c:1130
        tcp_push         net/ipv4/tcp.c:751
```

源码 `net/ipv4/tcp.c:1261-1262`：

```c
			if (!sk_stream_memory_free(sk))
				goto wait_for_space;
```

拷贝之前先问发送缓冲区有没有地方，没有就跳到 wait_for_space 睡下，write 被挡住就是在这里；这次有地方，通过。有地方就新开一个包的容器，接到发送队列尾巴上，把 6 个字节从程序的内存拷进内核的页里。必须先拷：因为 C7·进程不一定在场，程序 write 返回后可以改掉或释放这块内存，甚至退出，内核之后要重发，得有自己的一份底稿（C1·发包带上指纹）。

连接记录上变了：发送队列（sk_write_queue）尾部多了一个容器，数据在页里，容器的序号范围是 write_seq 到 write_seq 加 6；write_seq 加 6；发送缓冲区已用的数 sk_wmem_queued 加上这个容器占的内存。还没有包发出，程序仍占着这份记录。

走到的零件：§7 包的容器（容器的线性区只给各层的头留位置，数据在页里，容器接进发送队列）；§13 两个缓冲区（发送缓冲区还有没有地方，有，通过）；§16 网卡一侧的合并和拆分（算出一个包最多装多少字节）；§9 一把锁和待办队列（这一整段程序占着这份记录，期间到的包要进待办队列；这一步里还没有包到）。

#### 步骤 10：客户端 write 的后半：过几道检查，发出包 4，挂定时器

客户端的程序还在 write 里，对应包 4（P. seq 1:7）。包经 veth 进 router 的收包队列，同步骤 5（日志 base-summary.txt 的 q1 各项）。

```
tcp_push                      net/ipv4/tcp.c:751
  __tcp_push_pending_frames   net/ipv4/tcp_output.c:3237
    tcp_write_xmit            net/ipv4/tcp_output.c:2966
      tcp_cwnd_test           net/ipv4/tcp_output.c:2303（内联）
      tcp_nagle_test          net/ipv4/tcp_output.c:2337（内联）
      tcp_transmit_skb        net/ipv4/tcp_output.c:1708（内联）
        ip_queue_xmit         net/ipv4/ip_output.c:546
          veth_xmit           drivers/net/veth.c:347
```

源码 `net/ipv4/tcp_output.c:3024-3035`：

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

一个包发出之前要过几道检查：拥塞窗口还有没有额度（C5·路上容量没人报）、对方窗口放不放得下（C4·对方能收多少只有对方知道）、小包合并的判断（这一道就是上面摘录里的 nagle 那一行）。这次一个容器只带 6 字节，只算一个包，三道都通过。调用链里 tcp_cwnd_test、tcp_nagle_test、tcp_transmit_skb 三行被内联，是按源码画的；跟踪到的是它们外面的 tcp_write_xmit，和里面有函数体的 __tcp_transmit_skb（日志 base-attach.log）。发出去的不是队列里的原件，而是克隆出来的副本；副本到了网卡就释放，原件留在重发队列里当底稿，直到确认回来（C1·发包带上指纹）。发完以后 packets_out 从 0 变成 1，挂上定时器：实测挂的是试探定时器，不是重发定时器，tcp_write_xmit 返回时读到 icsk_pending 是 5（ICSK_TIME_LOSS_PROBE），三遍都是（日志 base-summary.txt 的 q2 各项）；决定它的 tcp_schedule_loss_probe 被内联进了 tcp_write_xmit。这个 5 是发完包 4、处理包 5 之前的状态。后面三次发包（包 6、包 8、包 9）tcp_write_xmit 返回时读到的也是 5，三遍都是（日志 base-trace.log 里 tcp_write_xmit< 的四行）。试探和重发用的是同一个定时器（sk->tcp_retransmit_timer），是哪一种由 icsk_pending 记着；确认回来以后它是在 tcp_rearm_rto 里撤掉的（步骤 13），撤完以后的 icsk_pending 没有读。发包 4 的这次 write 里，服务端一侧的软中断借它的时间当场收下包 4、回出包 5（步骤 11）；包 5 回到客户端时，客户端的程序还在 write 里占着这份记录，所以包 5 挂进待办队列，write 放锁时才处理（步骤 13）。

连接记录上变了：snd_nxt 前进到这个容器的末尾编号；容器从发送队列移到重发队列，发出去的是副本；packets_out 从 0 变成 1，挂上的是试探定时器。write 返回 6，这时包刚离开客户端，对方有没有收到，write 不知道。

走到的零件：§7 包的容器（克隆：发出去的是副本，原件留作底稿）；§12 拥塞窗口（额度的检查，通过）；§15 小包合并和延迟确认（小包合并的判断，通过：这时没有没确认的包在路上）；§16 网卡一侧的合并和拆分（一个容器算一个包，大容器的拆分没有走到）；§14 连接身上的定时器（发完包 4 挂的是试探定时器，不是重发定时器）；§11 重发的两条路（试探定时器是发包之后、超时之前的那一条的入口，发完包 4 挂的就是它）；§13 两个缓冲区（副本记在发送这一头的一个计数上，原件记在另一个计数上）；§9 一把锁和待办队列（write 占着这份记录，包 5 在 write 还没放锁时到了，进待办队列，放锁时处理）。

#### 步骤 11：服务端一侧的软中断收到包 4：挂进接收队列，叫醒 read，回包 5

服务端一侧的软中断，对应包 4 到达、包 5 发出；借的是客户端 write 系统调用的时间，当场处理。服务端的程序睡在 read 里，没有占着这份记录。第三篇 §6.2 量过这一段。

```
（收包的公共路径，同步骤 5，到 tcp_v4_rcv）
tcp_v4_rcv               net/ipv4/tcp_ipv4.c:2147
  tcp_v4_do_rcv          net/ipv4/tcp_ipv4.c:1859
    tcp_rcv_established  net/ipv4/tcp_input.c:6519
      tcp_data_queue     net/ipv4/tcp_input.c:5627
        tcp_queue_rcv    net/ipv4/tcp_input.c:5552
      tcp_send_ack       net/ipv4/tcp_output.c:4507
```

源码 `net/ipv4/tcp_input.c:5561-5565`：

```c
	tcp_rcv_nxt_update(tcp_sk(sk), TCP_SKB_CB(skb)->end_seq);
	if (!eaten) {
		tcp_add_receive_queue(sk, skb);
		skb_set_owner_r(skb, sk);
	}
```

tcp_v4_rcv 先看程序有没有占着这份记录（步骤 6 摘录的那个判断）：服务端的程序睡在 read 里，没占，当场处理。处理时 rcv_nxt 往前挪 6，容器挂进接收队列（上面几行），叫醒睡着的 read。确认号取的是 rcv_nxt，确认的是到了内核的接收队列，不是程序读到了。跟踪到的是慢路：tcp_rcv_established 调 tcp_data_queue，再调 tcp_queue_rcv；包 6 也是慢路，连纯确认的包 5 也调了 tcp_data_queue；为什么走慢路，没有查清（日志 base-summary.txt 的 q4 各项）。确认当场发：tcp_send_ack 在包 4 的同一次 tcp_rcv_established 里被调到，tcp_send_delayed_ack 一次也没调（q5 各项）。

连接记录上变了：rcv_nxt 加 6；接收队列多了一个容器；延迟确认的时限设成最小值，确认当场发出，包 5 的确认号是 7。

走到的零件：§6 包找连接记录（连接表里查到步骤 7 建的记录）；§8 三个入口（整条在软中断里，借客户端 write 的时间）；§9 一把锁和待办队列（判断程序有没有占着，这次没占，没走待办队列；包 5 到客户端时才占着，见步骤 13）；§7 包的容器（容器从网卡一路传到接收队列，没有再拷数据）；§13 两个缓冲区（接收内存的计数 sk_rmem_alloc 加上这个容器）；§15 小包合并和延迟确认（延迟确认没走，因为快确认当场发）；§11 重发的两条路（tcp_ack 是从确认里发现丢包的入口，这次确认里没有新东西，没进）。

#### 步骤 12：服务端 read 返回 6，把 hello 写回去，再调 read 睡下

服务端的程序被步骤 11 叫醒，在系统调用里，对应 read 返回 6 和 write 返回 6；包 6 发出。第一个 read 在步骤 8 就进了 tcp_recvmsg_locked 并睡在里面，这里是它被叫醒后继续，真正新进入的是回声之后第二次 read；所以跟踪里 tcp_sendmsg_locked 先于本步的 tcp_recvmsg_locked 出现（日志 base-steps.txt 的步骤 12）。

```
tcp_recvmsg_locked    net/ipv4/tcp.c:2687
  tcp_eat_recv_skb    net/ipv4/tcp.c:1629（内联）
tcp_sendmsg_locked    net/ipv4/tcp.c:1130
  （发数据的路径，同步骤 9、10，发出包 6）
```

源码 `net/ipv4/tcp.c:2908-2909`：

```c
		WRITE_ONCE(*seq, *seq + used);
		copied += used;
```

read 醒来后在接收队列里按 copied_seq 找到容器，把 6 个字节拷进程序的内存，copied_seq 前进 6，读完的容器从接收队列摘下释放。copied_seq 是程序读到哪了，rcv_nxt 是内核收到哪了，是两个字段，这次相等。接着服务端把 6 个字节 write 回去，路径同步骤 9、10；包 6 的确认号也是 7，所以它既带数据，又带对包 4 的确认。然后服务端再调 read，睡下。

连接记录上变了：copied_seq 加 6；接收队列空了，接收内存计数减回去；回声的 6 个字节进发送队列再进重发队列，write_seq 和 snd_nxt 各加 6，packets_out 是 1，挂上的也是试探定时器（tcp_write_xmit 返回时 icsk_pending 是 5）。

走到的零件：§7 包的容器（容器在接收这一头的结局：数据拷给程序后释放）；§9 一把锁和待办队列（write 回声时占着这份记录，包 7 在这期间到了，进待办队列，write 放锁时处理，见步骤 13）；§13 两个缓冲区（接收内存计数减回去）；§15 小包合并和延迟确认（回声是回复，确认被它捎带；一问一答的计数加 1）。

#### 步骤 13：包 5 和包 6 到客户端，删底稿，回包 7；包 7 到服务端

对应包 5、包 6、包 7 到达，包 7 发出。包 5 到客户端时，客户端的程序正在 write 里占着这份记录，所以进待办队列，由客户端的程序在 write 放锁时处理；包 6 借的是服务端 write 的时间，当场处理并当场回出包 7；包 7 到服务端时，服务端的程序正在 write 里占着记录，进待办队列，由服务端的程序在 write 放锁时处理。客户端的程序在 write 返回后调 read，读走 6 个字节：三遍里两遍是先睡下、被包 6 叫醒，一遍是进去时包 6 已经在接收队列里，没睡（三份 base-trace 日志里 echo_client 的 sk_wait_data：两份有，一份没有）。第三篇 §6.6 量过这一段。

```
（收包的公共路径，同步骤 5，到 tcp_v4_rcv）
tcp_rcv_established              net/ipv4/tcp_input.c:6519
  tcp_ack                        net/ipv4/tcp_input.c:4246
    tcp_clean_rtx_queue          net/ipv4/tcp_input.c:3602（内联）
```

源码 `net/ipv4/tcp_input.c:3694-3698`：

```c
		next = skb_rb_next(skb);
		if (unlikely(skb == tp->retransmit_skb_hint))
			tp->retransmit_skb_hint = NULL;
		tcp_highest_sack_replace(sk, skb, next);
		tcp_rtx_queue_unlink_and_free(skb, sk);
```

包 5 是纯确认，下面这些是客户端的程序在 write 里放锁时做的，不在软中断里：tcp_ack 清理重发队列，把已被确认的容器摘下释放，这就是第三篇 §6.6 里发送队列清空的那一步。摘完后 packets_out 是 0，发包 4 时挂上的定时器撤掉（跟踪里 tcp_ack 之后紧跟着 tcp_rearm_rto，按源码 packets_out 是 0 时它把定时器撤掉）；还量了一次往返时间（C3·延迟不可预知），拥塞窗口按确认到的包数涨一点。包 6 带 6 字节数据，走和步骤 11 相同的路：rcv_nxt 加 6，挂进接收队列，客户端的程序要是睡在 read 里就叫醒它，当场回包 7。服务端的程序在自己的 write 里放锁时处理包 7，同样删掉它那份回声的底稿、撤掉定时器。

连接记录上变了：客户端的 snd_una 前进到 write_seq，重发队列清空，packets_out 回到 0，定时器撤掉，往返时间的估计 srtt_us 和 icsk_rto 随样本更新；rcv_nxt 加 6，接收队列进一个出一个。服务端的 snd_una、重发队列、packets_out 和定时器同样回到空。

走到的零件：§7 包的容器（原件在确认到了以后才释放）；§11 重发的两条路（tcp_ack 里发现丢包的入口 tcp_fastretrans_alert，这次确认不可疑，没进）；§12 拥塞窗口（tcp_cong_control 在确认处理里按新确认的包数涨窗口）；§13 两个缓冲区（发送缓冲区已用的数减回去，write 如果正等缓冲区会在这里被叫醒，这次没有人在等）；§14 连接身上的定时器（发包时挂的定时器撤掉）；§6、§8（同步骤 11）；§9 一把锁和待办队列（包 5、7 到的时候程序占着记录，进待办队列，程序放锁时处理；包 6 当场处理）。

### §3.5 关闭：三个包（步骤 14 到 16）

这一段是包 8（客户端的 FIN）、包 9（服务端的 FIN，同时确认包 8）、包 10（客户端的确认）。file 和 socket 在各自那一端 close 的系统调用里就没了。客户端的连接记录在 close 以后没有程序，靠软中断收包完成收尾；服务端的连接记录在服务端程序 close 的系统调用里销毁（包 10 进待办队列，close 放锁时处理）。结束时客户端的连接记录换成一份只留 60 秒的小记录，服务端的连接记录销毁，只剩监听的那一份。

![§3 关闭：三个包](pics/05-walk-4-close.svg)

图上两份连接记录各画了一条状态线：客户端 ESTABLISHED、FIN_WAIT1、FIN_WAIT2、TIME_WAIT，服务端 ESTABLISHED、CLOSE_WAIT、LAST_ACK、CLOSE。

#### 步骤 14：客户端 close()，发出包 8；服务端一侧的软中断收到它，read 返回 0

先是客户端的程序走到发出包 8（F.），再是服务端一侧的软中断借客户端 close 的时间当场收下它，最后服务端的 read 返回 0，对应第一篇 §8 的第一个包。从 close 系统调用到 file 的 release 这一段在 VFS 里，不在这次读的源码范围内，下面从 tcp_close 开始。

```
tcp_close                  net/ipv4/tcp.c:3347
  __tcp_close              net/ipv4/tcp.c:3175
    tcp_close_state        net/ipv4/tcp.c:3092（内联）
    tcp_send_fin           net/ipv4/tcp_output.c:3803
    sock_orphan            include/net/sock.h:2123（内联）
（服务端一侧的软中断，收包的公共路径同步骤 5，到 tcp_v4_rcv）
tcp_v4_do_rcv              net/ipv4/tcp_ipv4.c:1859
  tcp_rcv_established      net/ipv4/tcp_input.c:6519
    tcp_data_queue         net/ipv4/tcp_input.c:5627
      tcp_fin              net/ipv4/tcp_input.c:4947
```

源码 `net/ipv4/tcp_input.c:4953-4961`：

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

close 默认不等对方：先把状态从 ESTABLISHED 改成 FIN_WAIT1 并发出 FIN（包 8），随后连接记录和 socket、等待队列的联系断掉，标上 SOCK_DEAD。从这一刻起没有 fd、没有 file、没有 socket，连接记录自己留下，靠软中断收包、靠定时器重发（C7·进程不一定在场）。服务端一侧收到包 8，这时服务端还是 ESTABLISHED，所以走的是 tcp_rcv_established，再进 tcp_fin，状态改成 CLOSE_WAIT，标上对方不会再发了，服务端的 read 靠这个标记返回 0。服务端不单独回确认：收包 8 时调了 tcp_send_delayed_ack，没调 tcp_send_ack（日志 base-summary.txt 的 q6 各项），确认带在自己的 FIN 里，日志 base-tcpdump.log 里一共 10 个包，包 8 之后没有服务端单独发的确认；延迟确认定时器本身有没有挂上，这次没有读。

连接记录上变了：客户端的 sk_state 从 ESTABLISHED 变成 FIN_WAIT1，FIN 占一个编号，write_seq 加 1，FIN 的容器进重发队列，挂上的是试探定时器（tcp_write_xmit 返回时 icsk_pending 是 5）；连接记录变成没有 socket 的孤儿，SOCK_DEAD 置上。服务端的 sk_state 从 ESTABLISHED 变成 CLOSE_WAIT，rcv_nxt 加 1；延迟确认那个函数被调到了，定时器有没有挂上没有读。

走到的零件：§5 两个对象（file 和 socket 在 close 的系统调用里先没，连接记录留下）；§8 三个入口（服务端收结束包在软中断里，借客户端 close 的时间）；§14 连接身上的定时器（FIN 丢了也要重发，发完同样挂定时器，挂的是试探定时器；服务端走的是延迟确认）；§7 包的容器（FIN 的容器没有数据，占一个编号）；§15 小包合并和延迟确认（发 FIN 不过小包合并的判断，服务端的确认走延迟确认、带在 FIN 里）；§6、§9（同步骤 11）。

#### 步骤 15：服务端 close()，发出包 9；客户端一侧的软中断收到它，进入 TIME_WAIT，销毁自己

先是服务端的程序在 read 返回 0 之后调 close，发出包 9（F.，里面带着对包 8 的确认），再是客户端一侧的软中断借服务端 close 的时间当场收下它，发出包 10；对应第一篇 §8 的第二、第三个包。包 10 发出时服务端的程序还在 close 里占着这份记录，见步骤 16。

```
（服务端的程序 close：同步骤 14，tcp_close_state 查表得到 LAST_ACK）
（客户端一侧的软中断：收包的公共路径同步骤 5）
tcp_rcv_state_process        net/ipv4/tcp_input.c:7170
  tcp_data_queue             net/ipv4/tcp_input.c:5627
    tcp_fin                  net/ipv4/tcp_input.c:4947
      tcp_time_wait          net/ipv4/tcp_minisocks.c:327
        tcp_done             net/ipv4/tcp.c:5060
          inet_csk_destroy_sock  net/ipv4/inet_connection_sock.c:1259
```

源码 `net/ipv4/tcp_input.c:4982-4985`：

```c
	case TCP_FIN_WAIT2:
		/* Received a FIN -- send ACK and enter TIME_WAIT. */
		tcp_send_ack(sk);
		tcp_time_wait(sk, TCP_TIME_WAIT, 0);
```

客户端的记录这时是 FIN_WAIT1，而且已经是孤儿。包 9 里的确认盖住了自己的 FIN，状态变成 FIN_WAIT2；包里又带着对方的 FIN，于是回确认（包 10），进入 TIME_WAIT 的处理：建一个小记录（inet_timewait_sock），放进连接表并挂 60 秒的定时器，接着销毁原来的大记录。60 秒是一个常量，源码里没有写理由；第三篇 §7 给的解释是：最后的确认可能丢，对方会重发 FIN，得有人回；这四个数的迟到旧包可能还在路上，不能让新连接马上用同样的四个数（C6·两端只能靠包对齐状态）。

连接记录上变了：服务端的 sk_state 从 CLOSE_WAIT 变成 LAST_ACK，FIN 占一个编号，确认带在这个包里发出去了（按源码延迟确认到这里就不用再等，没有读它的定时器）；发完 FIN 挂上的是试探定时器（icsk_pending 是 5）。客户端的 sk_state 经 FIN_WAIT2 进入 TIME_WAIT 的处理，2368 字节的连接记录销毁，换成一个只留 60 秒、280 字节的小记录。

走到的零件：§5 两个对象（客户端的连接记录最终销毁，换成小记录）；§6 包找连接记录（小记录顶替连接表里的位置）；§14 连接身上的定时器（TIME_WAIT 的 60 秒定时器；服务端发完 FIN 挂上试探定时器）；§8 三个入口（整条在软中断里，借服务端 close 的时间）；§15 小包合并和延迟确认（tcp_fin 里的确认是直接发的，不过小包合并的判断）。

#### 步骤 16：包 10 进待办队列，服务端的程序在 close 里处理它，服务端的连接记录销毁

对应包 10 到达，这一步不发包。包 10 到服务端的时候，服务端的程序还在 close 系统调用里占着这份记录（包 9 刚发出），所以 tcp_v4_rcv（软中断里，借的是服务端 close 的时间）把包挂进待办队列；close 放锁时才处理它，销毁连接记录也在这次 close 里，之后 close 才返回，程序才回到 accept（日志 base-steps.txt 的包 10 一行）。对应第一篇 §8 的最后一个包。

```
（收包的公共路径，同步骤 5，到 tcp_v4_rcv，在软中断里）
tcp_v4_rcv                 net/ipv4/tcp_ipv4.c:2147
  tcp_add_backlog          net/ipv4/tcp_ipv4.c:1973
（服务端的程序在 close 里放锁时调到，不在软中断里）
tcp_rcv_state_process      net/ipv4/tcp_input.c:7170
  tcp_done                 net/ipv4/tcp.c:5060
    inet_csk_destroy_sock  net/ipv4/inet_connection_sock.c:1259
      tcp_v4_destroy_sock  net/ipv4/tcp_ipv4.c:2495
```

源码 `net/ipv4/tcp.c:5080-5083`：

```c
	if (!sock_flag(sk, SOCK_DEAD))
		sk->sk_state_change(sk);
	else
		inet_csk_destroy_sock(sk);
```

放锁以后处理包 10：服务端的记录状态是 LAST_ACK，收到的确认正好盖住自己的 FIN，就调 tcp_done：状态改成 CLOSE（连接表里的位置在这里放掉），定时器清掉。这份记录已经是孤儿，没有程序要叫醒，所以直接销毁。步骤 15 里客户端那份大记录用的是同一个函数。

连接记录上变了：sk_state 从 LAST_ACK 变成 CLOSE，从连接表摘掉，端口放掉，定时器清掉，内存还给内存池。这条连接在服务端没有留下任何东西，监听的那一份记录始终没变。

走到的零件：§5 两个对象（服务端的连接记录销毁）；§8 三个入口（收包的入口在软中断里，借服务端 close 的时间；处理在程序的时间里）；§9 一把锁和待办队列（包 10 到的时候程序占着记录，进待办队列，close 放锁时处理）；§6 包找连接记录（销毁时从连接表摘掉）；§14 连接身上的定时器（这份记录上的定时器全部清掉）。

### §3.6 真跑一遍：和读源码得出的差在哪

先说结论：把这 16 步用函数跟踪在运行里跑了一遍，读源码得出的函数次序基本对（16 步里 15 步一致），差的是谁在处理包：10 个包里 4 个因为程序正占着连接记录，进了待办队列，由程序在系统调用里处理，不是软中断。

怎么跑的：内核是没改的 7.0.0-lab00，三个网络命名空间照第一篇搭，不加延迟也不加丢包。用 bpftrace 在正文列的 71 个函数上挂探针，每个先单独试挂一次：60 个挂上并且三遍里都被调到，11 个被内联，挂不上（日志 base-attach.log、base-summary.txt）。是不是在软中断里，用两种办法互相核对：net_rx_action 的进入和返回按 CPU 置一个标记，同时读当前任务 preempt_count 里软中断的那一位；程序的 180 个软中断事件里，两种办法没有一处不一致。整套跑了 3 遍，每遍重新搭网络，哪个包当场处理、哪个进待办队列、由谁处理，三遍完全一致（日志 base-summary.txt）。三遍不同的有两处：包落在哪个 CPU 上；客户端的 read 有没有睡，两遍睡了，一遍进去时包 6 已经到了（步骤 13）。

![§3 实测：10 个包各是谁处理的](pics/05-walk-trace.svg)

每行是一个包；进待办队列的 4 行用醒目的颜色，最右一列是实际处理它的人。

| 包 | 标志 | 收的时候借的是谁的哪个系统调用 | 当场处理还是进待办队列 | 实际处理的是谁 |
|---|---|---|---|---|
| 1 | S | 客户端的 connect | 当场 | 软中断 |
| 2 | S. | 客户端的 connect | 进待办队列 | 客户端的程序，在 connect 里放锁时 |
| 3 | . | 客户端的 connect | 当场（在 tcp_check_req 里处理） | 软中断 |
| 4 | P. 6 字节 | 客户端的 write | 当场 | 软中断 |
| 5 | . | 客户端的 write | 进待办队列 | 客户端的程序，在 write 里放锁时 |
| 6 | P. 6 字节 | 服务端的 write | 当场 | 软中断 |
| 7 | . | 服务端的 write | 进待办队列 | 服务端的程序，在 write 里放锁时 |
| 8 | F. | 客户端的 close | 当场 | 软中断 |
| 9 | F. | 服务端的 close | 当场 | 软中断 |
| 10 | . | 服务端的 close | 进待办队列 | 服务端的程序，在 close 里放锁时 |

下面是日志 base-trace.log 里包 2 的原始输出，没有改动。每行从左到右是：相对时间（纳秒，以 bpftrace 启动为 0）、CPU、comm（正在跑的程序名）、pid、tid、sf（1 表示这个 CPU 正在跑收包软中断）、pc（preempt_count，十六进制）、函数名，再是 sk（连接记录的地址）、lp（本地端口）、dp（对端端口）、st（连接状态，2 是 SYN_SENT）；竖线后面是这个函数特有的字段。

```
1126804498 1 echo_client 21365 21365 1 101 ip_local_deliver sk=0xffff0000f0cc0940 lp=48430 dp=9000 st=2 |
1126807081 1 echo_client 21365 21365 1 101 tcp_v4_rcv sk=0xffff0000f0cc0940 lp=48430 dp=9000 st=2 | rx eth0 sport=9000 dport=48430 syn=1 fin=0 rst=0 psh=0 ack=1 plen=0 seq=3681529417 ack_seq=3734351246
1126811331 1 echo_client 21365 21365 1 102 tcp_add_backlog sk=0xffff0000f0cc0940 lp=48430 dp=9000 st=2 |
1126814248 1 echo_client 21365 21365 1 101 process_backlog< sk=0 lp=0 dp=0 st=-1 | ret=4
1126816456 1 echo_client 21365 21365 1 101 net_rx_action< sk=0 lp=0 dp=0 st=-1 |
1126825123 1 echo_client 21365 21365 0 201 __release_sock sk=0xffff0000f0cc0940 lp=48430 dp=9000 st=2 |
1126826498 1 echo_client 21365 21365 0 0 tcp_v4_do_rcv sk=0xffff0000f0cc0940 lp=48430 dp=9000 st=2 |
1126827956 1 echo_client 21365 21365 0 0 tcp_rcv_state_process sk=0xffff0000f0cc0940 lp=48430 dp=9000 st=2 |
1126831956 1 echo_client 21365 21365 0 0 tcp_ack sk=0xffff0000f0cc0940 lp=48430 dp=9000 st=2 |
1126841790 1 echo_client 21365 21365 0 0 tcp_schedule_loss_probe sk=0xffff0000f0cc0940 lp=48430 dp=9000 st=2 |
1126844040 1 echo_client 21365 21365 0 0 tcp_schedule_loss_probe< sk=0xffff0000f0cc0940 lp=48430 dp=9000 st=2 | ret=0 icsk_pending=1
1126846956 1 echo_client 21365 21365 0 0 tcp_rearm_rto sk=0xffff0000f0cc0940 lp=48430 dp=9000 st=2 |
1126850373 1 echo_client 21365 21365 0 0 tcp_finish_connect sk=0xffff0000f0cc0940 lp=48430 dp=9000 st=2 |
```


同一个 comm（echo_client）：前面几行 sf 是 1，在软中断里，tcp_v4_rcv 之后调的是 tcp_add_backlog，不是 tcp_v4_do_rcv；软中断返回以后，从 __release_sock 起 sf 变成 0，tcp_v4_do_rcv、tcp_ack、tcp_finish_connect 才依次出现。

读源码得出、实测不一样的：

| 位置 | 按源码写的 | 实测 |
|---|---|---|
| 步骤 5、7、11 | 服务端一侧的软中断收包 | 软中断确实在收，但借的是客户端 connect 或 write 的时间，不是 ksoftirqd |
| 步骤 6、13、16 | 软中断里判断程序没占着，当场处理 | 包 2、5、7、10 到的时候程序占着记录，进待办队列，程序放锁时处理（日志 base-summary.txt 的 tcp_add_backlog_pkts 一项） |
| 步骤 10 | 挂的是重发定时器，也可能换成试探定时器 | 挂的是试探定时器，icsk_pending 是 5 |
| 步骤 16 | 软中断处理包 10，程序已回到 accept | 包 10 在 close 里被程序处理，之后才回到 accept |

实测确认了的：

| 项 | 读源码得出的 | 实测 | 日志 |
|---|---|---|---|
| veth 走哪条收包路 | 普通的收包队列 | 是，veth_poll 0 次，GRO 关 | base-summary.txt 的 q1 各项、base-env.log |
| 发完包挂的定时器 | 试探定时器或重发定时器 | SYN（包 1）挂的是重发定时器，icsk_pending 是 1；包 4、6、8、9 发完挂的都是试探定时器，icsk_pending 是 5 | base-summary.txt 的 q2 各项；base-trace.log 里 tcp_write_xmit< 和 tcp_schedule_loss_probe< 的各行 |
| 服务端收包 4 走快路还是慢路 | 说不准 | 慢路，为什么没有查清 | base-summary.txt 的 q4 各项 |
| 包 5 是不是当场发 | 当场发 | 是，tcp_send_ack 在同一次 tcp_rcv_established 里 | base-summary.txt 的 q5 各项 |
| 关闭时确认是不是带在 FIN 里 | 带在 FIN 里 | 是，一共 10 个包 | base-summary.txt 的 q6 各项、base-tcpdump.log |

为什么这次有 4 个包进了待办队列，按日志里的先后说一遍。客户端在 connect 里发出 SYN；发包之后同一个 CPU 上跑起收包软中断，comm 仍是 echo_client，服务端一侧收下包 1、回出 SYN-ACK；SYN-ACK 经 veth 进了客户端一侧的收包队列，在同一个软中断里被 tcp_v4_rcv 收下，这时客户端的连接记录状态是 SYN_SENT，tcp_add_backlog 命中，包 2 挂进待办队列。软中断结束以后，程序从 __release_sock 起处理它，tcp_finish_connect 之后紧接着 __tcp_send_ack 发出包 3，包 3 又在软中断里被服务端一侧收下。日志没有直接记下是谁占着这份记录，占着它的是 connect，这是从这些事件出现在同一个 comm、同一次 connect 里推出来的。包 5、7、10 同理，占着记录的分别是客户端的 write、服务端的 write、服务端的 close。

边界：以上是同一台机器、同一个 CPU 上的次序；两台机器上没有量。

### §3.7 十二个零件各在哪一步

| 零件 | 出现在哪几步 | 在这条线上做了什么 | 这条线上有没有触发它的判断 |
|---|---|---|---|
| §5 两个对象 | 1、2、3、7、8、14、15、16 | 步骤 1 建三个对象；步骤 7 复制出新的连接记录；步骤 8 把它和 socket 连上；步骤 14 起 file 和 socket 先没；步骤 15、16 连接记录销毁 | 没有：close 时接收队列里没有没读的数据，走的是正常发结束包的分支 |
| §6 包找连接记录 | 2、4、5、6、7、11、13、14、15、16 | 每个包先查连接表，步骤 5 再查监听表；记录在步骤 4、5、7 放进表，步骤 15 小记录顶替大记录 | 没有：每个包都找到了对应的记录 |
| §7 包的容器 | 4、5、9、10、11、12、13、14 | 数据拷进容器的页里；发出去的是克隆；确认到了才释放原件 | 没有：6 字节一个容器装得下，没有拆分 |
| §8 三个入口 | 4、5、6、7、11、13、14、15、16 | 发 SYN、发数据、close 在程序的时间里；收包的入口都在软中断里，借的是发包程序的时间 | 没有：定时器这个入口一次也没到点 |
| §9 一把锁和待办队列 | 3、4、6、7、8、9、10、11、12、13、14、16 | 睡前放锁；收包时判断程序有没有占着；占着的包挂进待办队列，程序放锁时处理 | 有：包 2、5、7、10 进了待办队列 |
| §10 握手排队 | 2、3、5、7、8 | 定两个上限；握到一半的记录和握完的记录先后进队列、出队列 | 没有：两处上限都没满 |
| §11 重发的两条路 | 10、11、12、13、14、15 | 包 4、6、8、9 发完挂的都是试探定时器；确认里发现丢包的入口 | 没有：确认都不可疑，没有重发 |
| §12 拥塞窗口 | 1、6、10、13 | 设起步值 10；发包前检查额度；确认回来涨窗口 | 没有：只发 1 个包，额度是 10 个包 |
| §13 两个缓冲区 | 1、9、10、11、12、13 | 定上限的初值；发送和接收的内存计数加减 | 没有：发送缓冲区有地方，接收缓冲区没满 |
| §14 连接身上的定时器 | 4、5、6、10、13、14、15、16 | SYN 挂的是重发定时器；包 4、6、8、9 发完挂的是试探定时器；确认回来撤掉；TIME_WAIT 的 60 秒；销毁时清掉 | 没有：没有一个定时器到点 |
| §15 小包合并和延迟确认 | 10、11、12、14、15 | 小包合并的判断；快确认；步骤 14 起一问一答，确认带在 FIN 里 | 没有：包 4 发出时没有没确认的包，没有攒着不发 |
| §16 网卡一侧的合并和拆分 | 9、10 | 算一个包最多装多少字节；算出这个容器是 1 个包 | 没有：只发了 6 字节，一个包就装下了 |

这条线上三个对象各活到哪一步：file 和 socket 在各自那一端 close 的系统调用里就没了（步骤 14、15）。客户端的连接记录在步骤 4 出生，活到步骤 15 收到对方的结束包，换成一份只留 60 秒的小记录。服务端用于这条连接的记录在步骤 7 出生，在服务端程序 close 的系统调用里，处理待办队列里的包 10 时销毁（步骤 16）。客户端的连接记录在 close 以后没有程序，靠软中断收包、靠定时器重发（C7·进程不一定在场）；服务端的连接记录到最后一刻，程序还在 close 里。

这一节可以带走的做法：把连接的状态放在一个和 fd 分开、有自己引用计数的对象里（步骤 1、14）：程序走了以后，对方的包和定时器还能找到它，不需要程序在场。发出去的是副本，原件留作底稿，到确认回来才删（步骤 10、13）：重发时手里有原件，不用向程序再要一份。

这条线上每个零件的判断都通过了。要看它们各自挡住了什么，就得把判断一个一个去掉。十二处各去掉的是哪一个？这是 §4 的事。
