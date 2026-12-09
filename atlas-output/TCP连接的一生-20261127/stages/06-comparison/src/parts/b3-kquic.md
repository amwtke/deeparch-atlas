## §6 Linux 内核里的 QUIC（lxin/quic 这个项目里的实现）

先说结论：这份代码（lxin/quic 这个项目里的实现；只有框架部分的 15 个补丁进了 net-next，其余未提交，详见 §3）把 QUIC 连接放在内核里的一个连接记录中，程序、软中断里的 UDP 收包钩子、定时器推着它走。十二个零件里，三个入口、锁和待办队列、拥塞窗口、两个缓冲区、小包合并和延迟确认这五样和 TCP 基本一样；两个对象、包找连接记录、包的容器、握手时的排队、重发、定时器这六样不同；网卡一侧的合并和拆分没有。最要紧的一处：C7·进程不一定在场 靠 TCP 的同一套办法成立（收包在软中断里，程序占着时包进待办队列），只有待办队列的上限不同；但 close 以后不留连接记录把数据发完，只发一个关闭帧。一个数：作者自己量的（2026-11-22 的说明信），MTU 1500、每次写 65536 字节，QUIC 3.48 Gbit/s，kTLS（内核里的 TLS，跑在 TCP 上）10.8 Gbit/s。

### §6.1 整体的样子：连接放在哪，谁在推着它走

这一节读的是这份代码的仓库副本（提交 34785c90，2026-12-07），它不等于内核里已有的东西。它发到内核邮件列表的只是一部分：框架和子模块（socket 框架、连接 ID、流、路径、拥塞、包号空间、加密、定时器、包的组装和解析）；收发队列、帧的处理、`listen`、`accept`、`sendmsg` 这些在后面几组补丁里，还没有提交（见 §3）。所以下面读 `inqueue.c`、`outqueue.c`、`frame.c`，以及 `socket.c` 里 listen、accept、sendmsg 得到的结论，针对的是还没有提交的那部分代码。哪个文件的哪几行属于哪个补丁，只取到了补丁标题，没有取到补丁内容，是按标题推的；`packet.c` 里生成和处理包的部分，按标题看也可能在没提交的几组里。后面各小节不再重复这一句。

程序用 `socket(…, IPPROTO_QUIC)` 拿到一个 fd，和 TCP 一样用 `bind`、`listen`、`accept`、`sendmsg`、`recvmsg`；数据收发走 `sendmsg` 和 `recvmsg`，流号放在控制消息（cmsg）里带上（`kquic/libquic/handshake.c:315-342`）。连接在内核里是一个连接记录（`struct quic_sock`），它的第一个成员是 `struct inet_sock`，所以它就是普通的内核 sock，和 TCP 的 `tcp_sock` 同一类，挂在自己的 `struct proto` 上（`kquic/modules/net/quic/socket.c:3087`）。

包从 UDP 进来：内核为每个本地地址端口开一个 UDP 隧道 socket，在上面设了收包钩子；UDP 在软中断里收到包，就调到这个钩子，再去查连接记录（§6.3、§6.4）。推着连接走的有四种来源：程序在系统调用里（`sendmsg`、`recvmsg`、`accept`、`close`）；软中断里的收包钩子；五个定时器（丢包和探测、确认延迟和空闲、路径、路径 MTU 探测、发送节奏）；一个内核工作队列（做延后的解密、密钥更新、释放 UDP socket）。比 TCP 的三个入口多出工作队列和异步解密的完成回调两样。TLS 握手不在内核里做。程序（或者内核里的使用者通过 netlink 找用户态的 `tlshd`）用 `libquic` 和 GnuTLS 做握手，通过 `sendmsg` 和 `recvmsg` 的控制消息和内核交换握手消息，握手得出的密钥再用 `setsockopt(SOL_QUIC, QUIC_SOCKOPT_CRYPTO_SECRET)` 交给内核（`kquic/libquic/handshake.c:419-437`）。握手以后，包的加密解密、头保护、流、流量控制、丢包检测、拥塞控制都在内核里。

| 结构体 | 文件和行号 | 是什么 |
|---|---|---|
| `struct quic_sock` | `kquic/modules/net/quic/socket.h:88-109` | 连接记录，第一个成员是 `inet_sock` |
| `struct quic_request_sock` | `socket.h:72-86` | 监听 socket 上等 accept 的一条请求，不是 `struct sock` |
| `struct quic_outqueue` | `outqueue.h:14-76` | 发送队列：五条链表、连接级发送限额、探测次数 |
| `struct quic_inqueue` | `inqueue.h:17-47` | 接收队列：四条链表、连接级接收限额 |
| `struct quic_frame` | `frame.h:106-140` | 一个帧，重发时保留的底稿 |
| `struct quic_conn_id_set` | `connid.h`、`connid.c:119` | 一端的一组连接 ID；本端那组挂进全机哈希表 |
| `struct quic_path_group` | `path.h:70` | 当前路径和备用路径、路径验证、防放大计数 |

连接记录的定义（`reqs` 是还没有 accept 的请求组成的链表；从 `streams` 到 `packet` 依次是流表、本端和对端的连接 ID 集合、路径、拥塞状态、三个包号空间、各层级的加密状态、发送队列、接收队列、包的组装状态，最后是定时器数组）：

源码 `kquic/modules/net/quic/socket.h:88-109`：

```c
struct quic_sock {
	struct inet_sock		inet;
	struct list_head		reqs;
	struct work_struct		work;

	struct quic_data		ticket;
	struct quic_data		token;
	struct quic_data		alpn;

	struct quic_stream_table	streams;
	struct quic_conn_id_set		source;
	struct quic_conn_id_set		dest;
	struct quic_path_group		paths;
	struct quic_cong		cong;
	struct quic_pnspace		*space[QUIC_PNSPACE_MAX];
	struct quic_crypto		*crypto[QUIC_CRYPTO_MAX];

	struct quic_outqueue		outq;
	struct quic_inqueue		inq;
	struct quic_packet		packet;
	struct quic_timer		timers[QUIC_TIMER_MAX];
};
```

第一个成员 `inet` 就是 `struct inet_sock`，`quic_sk()` 的转换是直接强转（`socket.h:116-119`）。

![§6 lxin/quic 整体的样子](pics/06-c-shape.svg)

图的左边是这份代码，右边是 Linux TCP 的同一张图（一个结构体、三个入口、一把锁和待办队列），同一样东西画在同一个位置；右边没有的地方标"没有"。

和第五篇 §0 的"一个结构体、三个入口、一把锁"对一下：布局是同一种。一条连接是内核里的一个结构体，程序、软中断、定时器三处改它，一把锁加待办队列排先后（§6.3）。不同在结构体里装的东西：`tcp_sock` 装的是编号、发送队列和重发队列、窗口；这里多了流表、三个包号空间、连接 ID 集合、路径组和各层级的加密状态，这些都是 QUIC 协议里有而 TCP 里没有的东西。

### §6.2 十二个零件逐个对

先交代一点：下表里"和用户态 QUIC 比"一列，对的是 §5 写的规范（RFC 9000、9001、9002）和 quiche 库的做法。凡是读 `outqueue.c`、`frame.c`、`socket.c` 里 listen / accept 得出的格子，见 §6.1 的说明。

| 零件 | 有没有 | 放在哪 | 怎么做的 | 和 Linux TCP 比 | 和用户态 QUIC 比 |
|---|---|---|---|---|---|
| 01 两个对象 | 有 | `socket.h:88`、`socket.c:1839` | close 时发关闭帧，当场释放连接记录 | 前半一样；TCP 的 close 留孤儿记录发完数据 | 连接都结束于 close；被杀时内核替它 close（读代码推的） |
| 02 包找连接记录 | 有，四张表 | `common.c:31`、`packet.c:576` | 先按本端连接 ID 查，查不到才用监听表和四个数 | 不一样：TCP 只按四个数查 | 规范同样按连接 ID；quiche 的表在应用里，这里全机一张 |
| 03 包的容器 | 有，两层 | `frame.h:106`、`packet.c:2339` | 数据先拷进帧，装包时再拷进 `sk_buff`；重发的是帧 | 不一样：TCP 的底稿和发出去的包共用数据 | 接近：都按帧或流留底稿，不留整包 |
| 04 三个入口 | 有，三个加两个 | `path.c:20`、`timer.c:15` | 收包在 UDP 的软中断里进来；另有工作队列和异步解密回调 | 基本一样：多两个入口 | 不一样：quiche 三个入口都在应用的循环里 |
| 05 一把锁和待办队列 | 有 | `packet.c:647`、`socket.c:3022` | 占着时包进待办队列，定时器记一位，放锁时补做 | 一样；待办队列的上限不一样 | 不一样：quiche 没有锁，没有待办队列 |
| 06 握手排队 | 有，只一个队列 | `socket.h:72`、`packet.c:1127` | 先 Retry 验地址；建小请求；accept 时才建 sock | 不一样：没有半连接队列，没有 cookie | 接近：都靠 Retry 和三倍上限；TLS 一个在用户态一个在库里 |
| 07 重发的两条路 | 有 | `outqueue.c:1083`、`outqueue.c:1189` | 包号差 3 或超 9/8 个往返判丢；否则靠探测超时；重发的是帧 | 不一样：没有重复确认计数，没有 RACK 窗口 | 一样：都按 RFC 9002，常数相同 |
| 08 拥塞窗口 | 有 | `cong.c:394`、`cong.c:646` | Reno 和 CUBIC 两种，默认 Reno；起步窗口照 RFC 9002 | 基本一样：默认算法两边定法不同 | 接近：quiche 默认 CUBIC，每条路径一份 |
| 09 两个缓冲区 | 有，另加两级窗口 | `protocol.c:700`、`outqueue.h:24` | socket 缓冲上限，加连接和流两级窗口 | 基本一样；多两级窗口，没有零窗口询问 | 接近：窗口两级相同；quiche 没有全机内存上限 |
| 10 连接上的定时器 | 有，五个 | `timer.h:11`、`timer.c:15` | 丢包、确认和空闲、路径、PMTU、发送节奏 | 不一样：TCP 另有零窗口询问、保活 | 不一样：quiche 的定时器由应用到点调 `on_timeout` |
| 11 小包合并和延迟确认 | 有 | `outqueue.c:116`、`packet.c:2024` | 有 Nagle 式攒包；确认最多等 25 ms | 基本一样；确认的规则不同 | 不一样：quiche 不攒包，确认带在下次发包里 |
| 12 网卡一侧合并和拆分 | 没有 | `packet.c:2907`、`family.c:188` | 每个 UDP 数据报单独发一次，收也一包一回调 | 不一样：Linux 只给 TCP 开 GSO | 不一样：quiche 的命令行服务端可用 UDP_SEGMENT |

十二样归成三堆。基本一样的五样：04 三个入口、05 一把锁和待办队列、08 拥塞窗口、09 两个缓冲区、11 小包合并和延迟确认，各有一处细节不同，见表。不一样的六样：01 两个对象、02 包找连接记录、03 包的容器、06 握手时排队的两个地方、07 重发的两条路、10 连接身上的定时器。没有的一样：12 网卡一侧的合并和拆分。

04 和 05 放 §6.3，02 放 §6.4，01 放 §6.5，06 放 §6.6，12 放 §6.7，08、09、11 以及 07 的常数放 §6.8；03、07、10 不单开小节，在这里说完。

03：这份代码发的东西有两份。用户数据进内核时先拷进帧（`kquic/modules/net/quic/frame.c:326`），装包时再拷进新建的 `sk_buff`（`packet.c:2342-2344`），帧挂在 `transmitted_list` 上当底稿；丢了以后重发的是帧，装进新包，用新包号（`outqueue.c:1043-1081`）。TCP 不同：发出去的是底稿的副本，两份共用数据（第五篇 §7）。作者把"发送路径多一次拷贝"列为比 TCP 慢的原因之一（`kquic/README.md:414`）。这里 C1·发包带上指纹 的指纹是包号，包号不重用。

07：判丢的包号差 3 和时间 9/8 个往返，数和 RFC 9002 一样，放在 §6.8 的表里；Linux TCP 另有按时间判丢的窗口，也没有"重发的是帧"这一点。

10：这份代码没有零窗口询问和保活的专用定时器：对方的窗口用完时发 DATA_BLOCKED 一类的帧，靠探测超时重发（`outqueue.c:182`）；保活用路径定时器发 PING（`timer.c:111-118`）。

08 要把默认算法并排写出来：这份代码默认 Reno（`cong.c:646`），CUBIC 要用 socket 选项 `congestion_control_algo` 换（`socket.c:2270`），只有这两种，不是可注册的框架（`cong.c:394-409`）；Linux TCP 的默认算法由内核配置决定（`linux/Documentation/networking/ip-sysctl.rst:412-416`），第五篇 §2.1 自己编的内核默认是 cubic。

### §6.3 收包在软中断里、占着连接记录时包进待办队列、定时器到点占着就记一位：和 TCP 是同一套做法

它怎么做：QUIC 的包是 UDP 的数据报，所以收包走 UDP 的路。内核在每个 UDP 隧道 socket 上设了一个收包钩子 `quic_udp_rcv`；UDP 在软中断里收到包，先验校验和，再调这个钩子；钩子去查连接记录，然后做的判断和 TCP 完全一样：程序占着连接记录，包就进待办队列；没占着，当场处理。定时器到点也一样：占着就记一位，等程序放锁时补做。

收包这条路的调用链：

```
udp_queue_rcv_one_skb         linux/net/ipv4/udp.c:2402   （软中断里，经 encap_rcv 调下去）
  quic_udp_rcv                kquic/modules/net/quic/path.c:20
    quic_packet_rcv           kquic/modules/net/quic/packet.c:627
      sk_add_backlog          kquic/modules/net/quic/packet.c:650   （程序占着：排进待办队列）
      quic_backlog_rcv        kquic/modules/net/quic/socket.c:3082  （没占着：当场处理）
```

钩子是创建 UDP socket 时设的（`kquic/modules/net/quic/path.c:94-96`：`encap_rcv = quic_udp_rcv`）；`encap_rcv` 在 UDP 自己的收包函数里被调到（`linux/net/ipv4/udp.c:2441`），所以整条路都在软中断里。`quic_packet_rcv` 里的判断：

源码 `kquic/modules/net/quic/packet.c:647-662`：

```c
	bh_lock_sock(sk);
	if (sock_owned_by_user(sk)) {
		/* Socket is busy (owned by user context): queue to backlog. */
		err = sk_add_backlog(sk, skb, READ_ONCE(sk->sk_rcvbuf));
		if (err) {
			bh_unlock_sock(sk);
			sock_put(sk);
			goto err;
		}
		QUIC_INC_STATS(net, QUIC_MIB_PKT_RCVBACKLOGS);
	} else {
		/* Socket not busy: process immediately. */
		QUIC_INC_STATS(net, QUIC_MIB_PKT_RCVFASTPATHS);
		sk->sk_backlog_rcv(sk, skb); /* quic_backlog_rcv(). */
	}
	bh_unlock_sock(sk);
```

程序占着：包进 `sk_add_backlog`，上限是 `sk_rcvbuf`，成功时统计加一，失败就丢掉。没占着：直接调 `quic_backlog_rcv`，也就是 `quic_packet_process`。程序放锁时，`release_sock` 把待办队列里的包逐个交给同一个 `quic_backlog_rcv`，和 TCP 把待办交给 `tcp_v4_do_rcv` 是同一个位置（第五篇 §9.2）。

定时器到点、和程序放锁时补做的调用链：

```
quic_timer_timeout       kquic/modules/net/quic/timer.c:15    （定时器到点：占着记一位，没占着直接处理）
release_sock             linux/net/core/sock.c:3791           （程序放锁）
  __release_sock         linux/net/core/sock.c:3196           （先补做待办队列里的包）
    quic_backlog_rcv     kquic/modules/net/quic/socket.c:3082
  quic_release_cb        kquic/modules/net/quic/socket.c:3022 （再逐位补做记下的定时器）
```

五个定时器的回调都走同一个壳：

源码 `kquic/modules/net/quic/timer.c:15-32`：

```c
static void quic_timer_timeout(struct quic_timer *t, int type, int defer_bit,
			       void (*handler)(struct sock *sk))
{
	struct quic_sock *qs = container_of(t, struct quic_sock, timers[type]);
	struct sock *sk = &qs->inet.sk;

	bh_lock_sock(sk);
	if (sock_owned_by_user(sk)) {
		if (!test_and_set_bit(defer_bit, &sk->sk_tsq_flags))
			sock_hold(sk);
		goto out;
	}

	handler(sk);
out:
	bh_unlock_sock(sk);
	sock_put(sk);
}
```

占着就在 `sk->sk_tsq_flags` 里记一位并持有一个引用，不占着直接处理；放锁时 `quic_release_cb` 看这些位逐个补做。`quic_release_cb` 的第一行注释是 `Similar to tcp_release_cb().`（`kquic/modules/net/quic/socket.c:3024`）。

和第五篇 §8、§9 逐条对，再对一句 §5 的用户态 QUIC：

| 项 | Linux TCP（第五篇） | 这份代码 | 用户态 QUIC（§5） |
|---|---|---|---|
| 包从哪进来 | IP 层交给 `tcp_v4_rcv`，在软中断里（§8） | IP 层交给 UDP，UDP 在软中断里调收包钩子 | 应用从 UDP socket 读出来，自己调 `recv` |
| 程序占着时 | `tcp_add_backlog`：先试着并到队尾的包，再算上限，排进待办队列（§9.2） | `sk_add_backlog` 一步，没有并包这一步 | 没有这件事，没有锁 |
| 待办队列的上限 | 两倍 `sk_rcvbuf` 加一半 `sk_sndbuf` 再加 64 KB（§9.2） | `sk_rcvbuf` | 没有这个队列 |
| 放锁时 | `release_sock` 里 `__release_sock` 逐个交给 `tcp_v4_do_rcv` | 同一个 `release_sock`，逐个交给 `quic_backlog_rcv` | 没有 |
| 定时器到点而程序占着 | 记一位，`tcp_release_cb` 补做（`linux/net/ipv4/tcp_timer.c:742`、第五篇 §14） | 记一位，`quic_release_cb` 补做 | 定时器由应用到点去调 `on_timeout` |
| 放锁时能补做的事 | 五位 | 八位，其中五位是定时器，另有推迟发包和推迟处理解密完成的包 | 没有 |

上限是这两边唯一不同的地方；补做的事项多几样，是因为 QUIC 多了五个定时器和异步解密，不是做法不同。上限的算式：TCP 在 `tcp_add_backlog` 里用 `linux/net/ipv4/tcp_ipv4.c:2088-2098` 这一段算，这份代码直接把 `sk->sk_rcvbuf` 交给 `sk_add_backlog`（`packet.c:650`）。按第五篇 §9.2 日志里的接收缓冲 8192 字节、发送缓冲 46080 字节代入，TCP 的上限是 104960 字节，这份代码的算式给出 8192 字节。这只是把公式代入，这份代码没有跑过那个实验，它的 socket 缓冲默认值也不是这两个数。

![§6 同一件事三种放法：程序占着连接记录时包到了、定时器到点了](pics/06-c-diff.svg)

图从上到下是同一件事：程序占着连接记录的时候，包到了、定时器到点了。左边 Linux TCP，中间这份代码，右边用户态的 quiche；两个内核里的做法一样，只有待办队列的上限不同，quiche 没有这件事。

为什么这里和 TCP 一样：C7·进程不一定在场 对两边是同一个要求。包到了不能等程序，而程序占着连接记录的时候，它可能睡在系统调用里、被缺页卡住，软中断又不能直接去改。QUIC 把连接放在内核里以后，这件事和 TCP 一模一样，解法也就一样：占用标记加待办队列，放锁时补做。规范没有规定锁，这是实现自己的事，这份代码选了内核里现成的那套，直接用 `sk_add_backlog`。用户态 QUIC 不需要这一整套：库不自己收包、不设定时器，由应用的循环来调，同一时刻只有一处在改连接（§5）；C7·进程不一定在场 在那边是被放弃的，不是被满足的（§5）。

代价：没有查到作者对待办上限取值的说明。上限满了，包直接丢，QUIC 靠自己的丢包检测补回；第五篇 §9 里 TCP 的上限是 104960 字节，程序占着 8 秒丢了 1844 到 1845 个包，这份代码没有跑过同样的实验，没有量过。此外，包在到钩子之前已经过了 IP 层和 UDP 层，UDP 还先验了校验和（`linux/net/ipv4/udp.c:2438`），没有查到这一层额外开销的测量。

### §6.4 找连接记录：四张表，先凭连接 ID 找，四个数是后备

它怎么做：因为 C8·一台机器上很多程序，包到了要分得清是给谁的，TCP 的办法是凭包头里的四个数（本机地址端口、对方地址端口）。QUIC 的包头里带连接 ID（包头里带的一串字节，标明这个包属于哪条连接），连接是哪一条不再由地址决定，地址变了连接还是同一条；所以这份代码的主键是连接 ID，四个数只是后备。一共四张全机共用的表：

| 表 | 按什么算格子 | 用来做什么 |
|---|---|---|
| `shash` | 本端连接 ID 的 jhash 加网络命名空间（`common.c:82-88`） | 主路径：收到的包凭目的连接 ID 找连接记录 |
| `lhash` | 本端端口（`common.c:70-75`） | 后备：找监听 socket；第一个 Initial 包也靠它 |
| `chash` | 两端地址端口（`common.c:45-58`） | 后备：连接 ID 查不到时凭四个数；收对方的无状态重置 |
| `uhash` | UDP 本地端口（`common.c:91-97`） | 不用来找连接，让多条连接共用一个 UDP socket（`path.c:266-275`） |

无状态重置是一端已经没有连接状态时，对收到的包回的一个固定格式的包，让对方知道这条连接没了。调用链：

```
quic_packet_get_sock           kquic/modules/net/quic/packet.c:554
  quic_conn_id_lookup          kquic/modules/net/quic/connid.c:24    （先按连接 ID 查 shash）
  quic_listen_sock_lookup      kquic/modules/net/quic/socket.c:258   （后备：监听表）
  quic_sock_lookup             kquic/modules/net/quic/socket.c:189   （后备：四个数）
```

四张表是 `struct quic_hashinfo` 的四个成员（`kquic/modules/net/quic/common.c:31-36`）。短头包（握手完成以后发的包）的查法，源码在 `packet.c:573-596`：先按固定长度的目的连接 ID 查，长度是 8 字节（`QUIC_CONN_ID_DEF_LEN`，`common.h:22`），因为本端只发这个长度的连接 ID；查不到，先查监听表（注释说可能要从监听 socket 发无状态重置），再查四个数的表（注释说可能是在收对方的无状态重置）。长头包（握手阶段用，带着目的连接 ID 的长度）先查连接 ID，再查地址加连接 ID，最后才是监听表，用来接第一个 Initial 包（`packet.c:599-623`）。

读表只用 `rcu_read_lock`，不拿自旋锁；加入和删除才拿桶的 `spin_lock_bh`（`socket.c:742-746`）。找到以后用 `refcount_inc_not_zero` 拿一个引用（`connid.c:39`）。表是全机一张，不是每个网络命名空间一份，表项在比较时才看命名空间（`socket.c:209-210`、`connid.c:34-35`）。

表的大小按内存算（`common.c:149-183`）：内存页数不小于 128K 页（4 KB 页时是 512 MB 以上）时，取页数右移 `22 - PAGE_SHIFT` 位，向上取到 2 的幂；不到时右移 `24 - PAGE_SHIFT` 位。`shash` 上限 64K 个桶，另三张上限 16K 个桶。算例：8 GB 内存、4 KB 页，页数约 2 的 21 次方，右移 10 位得 2 的 11 次方，四张表都是 2048 个桶。这个算例是按公式代入的，页数是按 8 GB 除以 4 KB 估的，没有在机器上量过。

和 Linux TCP 比：TCP 的 `__inet_lookup_established` 凭两端地址端口算格子，读的时候同样用 RCU 不加锁（第五篇 §6，`linux/net/ipv4/inet_hashtables.c:540-543`）。同样是不加锁地读，不同在凭什么：TCP 只有按四个数查的一张表，加一张监听表；这份代码多了按连接 ID 的一张，并且它是主路径。这是 C8·一台机器上很多程序 在 QUIC 里换了一个地方成立：由连接 ID 分，不由地址端口分；C6·两端只能靠包对齐状态 也因此能在地址变了的时候继续对得上。

和用户态 QUIC 比：规范（RFC 9000 5.1）就是这么规定的，每端自己挑对方要用的连接 ID，所以是一样的。不同在表放在哪：quiche 是库外面应用里的一张 `HashMap`，键是连接 ID（`quiche/quiche/examples/server.rs:50`，§5），库只管一条连接里面连接 ID 对应哪条路径；这份代码是内核里的全机一张表。

代价：一条连接可以有多个本端连接 ID 同时在表里，上限常量是 8（`QUIC_CONN_ID_LIMIT`，`connid.h:11`），每条连接占的表项可能比 TCP 多。这是上限，实际同时在表里的个数没有逐路核对；没有查到对这一点的测量。

### §6.5 close 以后不留连接记录把数据发完，发一个关闭帧就结束

它怎么做：程序 `close` 进到 `quic_close`。因为 QUIC 的关闭是一个帧，这份代码在 close 的调用里就把它发出去，然后立刻把连接记录从全机表里摘掉、释放，没有"留着记录接着发"这一步。

调用链：

```
quic_close                      kquic/modules/net/quic/socket.c:1839   （close(fd) 经 inet_release 调到）
  quic_outq_transmit_app_close  kquic/modules/net/quic/outqueue.c:667
    quic_outq_transmit          kquic/modules/net/quic/outqueue.c:688   （先按窗口发一轮）
    quic_outq_transmit_frame    kquic/modules/net/quic/outqueue.c:691   （发关闭帧）
  quic_unhash                   kquic/modules/net/quic/socket.c:807     （从全机表里摘掉）
  quic_destroy_sock             kquic/modules/net/quic/socket.c:566     （经 sk_common_release；释放队列、定时器、流）
```

源码 `kquic/modules/net/quic/socket.c:1839-1850`：

```c
static void quic_close(struct sock *sk, long timeout)
{
	lock_sock(sk);

	quic_outq_transmit_app_close(sk);
	sk->sk_prot->unhash(sk);
	quic_set_state(sk, QUIC_SS_CLOSED);

	release_sock(sk);

	sk_common_release(sk);
}
```

`quic_outq_transmit_app_close` 对已经建立的连接，先把队列里受拥塞窗口和防放大限制允许的东西发一轮（源码注释是 `Flush before sending close frame.`，`outqueue.c:688`），再发一个应用层的关闭帧（CONNECTION_CLOSE：告诉对方这条连接结束了，带一个错误码）。握手还没完的连接发 Initial 或 Handshake 层的关闭帧（`outqueue.c:676-682`）。没发出去的数据没有"发完再关"的逻辑：`quic_outq_free` 把队列清空（`outqueue.c:1489`），已经发出去但还没被确认的帧一起释放，连接没了，丢了也没人重发。关闭帧本身不要求对方确认（`packet.c:2348-2355`：不要求确认的帧不进 `transmitted_list`），所以不会重发，只发这一次。定时器的处理函数开头都有 `if (quic_is_closed(sk)) return;`（`timer.c:41`、`74`、`95`、`131`、`145`），连接关了以后，挂着的定时器到点什么也不做。

和 TCP 比：TCP 的 `__tcp_close` 在没有未读数据时调 `tcp_send_fin`（`linux/net/ipv4/tcp.c:3259`），然后 `sock_orphan`（`tcp.c:3267`），连接记录变成孤儿，留在内核里把没发完的数据和 FIN 发完（第五篇 §5）。这份代码是反过来的：连接记录和没发完的数据一起结束。

第五篇 §5 把 TCP 的 close 改成当场断开以后，client 写了 2097152 字节就 close，server 只读到 14480 字节；这份代码的 close 在"当场没了"这一点上和那个改过的内核相近，不同在发的是关闭帧、不是重置，并且先按窗口发了一轮。这份代码没有跑过同样的实验。

为什么能这样：QUIC 里关闭是一个帧，发出去以后，发的一端马上进入关闭中的状态（RFC 9000 10.2，`rfc/rfc9000.txt:3168-3176`），不需要 TCP 那样半关闭以后继续收发。C7·进程不一定在场 在这里的做法变了：TCP 靠内核留一份孤儿记录替走了的程序发完；这里靠进程退出时内核发一个关闭帧，没发完的数据直接丢。

进程被杀的情形，这一条是读代码推出来的，没有跑过：进程被杀，内核替它关掉打开的 fd，关 fd 走到 `quic_close`（socket 的操作表里 `release` 是 `inet_release`，`protocol.c:516`，协议的 `close` 是 `quic_close`，`socket.c:3098`），一路都在内核里，不需要程序参与，所以内核会发出关闭帧，对端马上知道。前提是没有别的进程还拿着这个 fd。关闭帧只发一次，这个数据报要是丢了，对端要等空闲超时，默认值是 30 秒（`QUIC_DEF_IDLE_TIMEOUT`，`timer.h:33`；两端协商后取较小者）。

和用户态 QUIC 比：连接结束的时刻一样，程序一 close 就结束，规范也是发关闭帧（RFC 9000 10.2）。不一样的是 quiche 里 `close` 只记下错误码，要等应用接着调 `send` 才发出关闭帧；进程没了就没有谁再发包，对端靠空闲超时发现（§5）。这份代码里连接状态在内核里，进程死了也不影响这一步。

代价：没发完的数据会丢；程序在 `close` 之前要自己确认数据已经被对端读走，用别的帧或者应用协议里的确认。这是从 `quic_close` 的写法推出来的，没有跑过。说明信和 README 都没有写这是不是有意的取舍，没有查到作者对"close 不等发完"的说明。

### §6.6 握手时只有一个队列，握手的加密在用户态做，accept 的时候才建连接记录

它怎么做：因为第五篇 §10 的 TCP 在握手时有两个队列，一个放握到一半的记录，一个放握完了等 accept 的连接；这份代码只有一个，放的是一条条还没有 accept 的请求。这份代码里 TLS 的消息生成和解析不在内核里，握手的加密部分由用户态做，所以连接记录要等到 accept 才建。

调用链：

```
quic_packet_listen_process       kquic/modules/net/quic/packet.c:959      （第一个 Initial 包到监听 socket）
  quic_packet_retry_create_and_xmit  kquic/modules/net/quic/packet.c:692   （开了地址验证、没带令牌：回 Retry）
  quic_request_sock_create       kquic/modules/net/quic/socket.c:59        （验过了：建一个小请求，放进等 accept 的链表）
quic_accept                      kquic/modules/net/quic/socket.c:1780      （程序 accept：这时才建 sock）
quic_server_handshake            kquic/libquic/server.c:141                （用户态：GnuTLS 做握手）
  quic_sock_set_crypto_secret    kquic/modules/net/quic/socket.c:2397      （setsockopt 把密钥交给内核）
```

`listen` 做的事：设 `sk_max_ack_backlog` 为 backlog，把 sock 放进监听表，装好生成 Retry 和无状态重置令牌的密钥（`protocol.c:53-136`）。第一个 Initial 包到了，如果服务器选了验证对方地址，没带令牌就回 Retry（Retry 是服务器回给客户端的一个包，里面带一个令牌，要客户端带着令牌重来，借此证明它真能在自己说的地址上收到包）：

源码 `kquic/modules/net/quic/packet.c:1127-1137`：

```c
		if (!token.len) {
			/* rfc9000#section-8.1.2:
			 *
			 * Upon receiving the client's Initial packet, the
			 * server can request address validation by sending a
			 * Retry packet containing a token.
			 */
			err = quic_packet_retry_create_and_xmit(sk);
			consume_skb(skb);
			return err;
		}
```

令牌验过了，才建请求：满了（`sk_acceptq_is_full`，上限是 listen 给的数）就回一个 Initial 层的 CONNECTION_REFUSED（`packet.c:1169-1181`），不是丢包，也不是 cookie。请求（`struct quic_request_sock`，`socket.h:72-86`）里有两端地址、两端连接 ID、一个待办包队列；它不是 `struct sock`，所以 accept 之前一条请求只占这么一点内存。请求自带的待办包队列有限额：接收缓冲除以 backlog，但不小于 `QUIC_MIN_UDP_PAYLOAD * 4`，即 4800 字节（`socket.c:98-110`）。

`accept` 才建 `struct sock`：`quic_accept` 先等 `reqs` 链表非空，再 `sk_alloc` 一个新 sock，复制配置、装初始密钥、建连接 ID、放进哈希表、状态置 ESTABLISHING，最后把请求里排着的包交给新 sock（`socket.c:1700-1778`）。TLS 握手的往返发生在 accept 返回的这个 socket 上，那时已经是正式的连接记录、进了哈希表。程序用 `libquic` 在这个 socket 上做 TLS，握手得出的密钥交给内核，设好应用层密钥以后状态置 ESTABLISHED（`socket.c:2570`）。所以这份代码里没有"握到一半的记录"这一层单独的存储。

和 TCP 比（第五篇 §10）：TCP 在 SYN 到来时建 `request_sock` 进半连接队列，三次握手完成才建出子 sock 放进等 accept 的队列；半连接太多靠 syncookie，默认开（`linux/net/ipv4/tcp_ipv4.c:3525`）；等 accept 的队列满了丢包并记 `LISTENOVERFLOWS`（`linux/net/ipv4/tcp_input.c:7679-7682`）。第五篇 §10 的实验里，listen 给 8，队列停在 9 条。这份代码的 accept 之前只有请求，满了回 CONNECTION_REFUSED，防假地址用 Retry 加三倍限额，不用 cookie。

为什么能这样：C6·两端只能靠包对齐状态。在 QUIC 里这件事靠包里的令牌对齐：令牌里编码了客户端的地址，服务器不需要为没验证的地址保存任何东西；令牌有时限，Retry 令牌 3 秒，普通令牌 10 分钟（`QUIC_TOKEN_TIMEOUT_RETRY`、`QUIC_TOKEN_TIMEOUT_REGULAR`，`crypto.h:18-19`，单位是微秒）。这和 cookie 的效果是一样的，服务器先不留状态，这是对照两边源码读出来的，规范没有这样写。另一道防线是防放大的三倍限额，地址验证之前一直受它限制：

源码 `kquic/modules/net/quic/outqueue.c:43-51`：

```c
	/* rfc9000#section-21.1.1.1: Anti-amplification limit for server before
	 * path validation.
	 */
	if (quic_is_serv(sk) && !paths->validated) {
		if (paths->ampl_sndlen + len > paths->ampl_rcvlen * 3) {
			paths->blocked = 1;
			return true;
		}
	}
```

没验证地址的服务器，发出的字节数不能超过收到的三倍（`ampl_sndlen + len > ampl_rcvlen * 3`）。规范的要求在 `rfc/rfc9000.txt:2221-2223`。

和用户态 QUIC 比：规范 8.1 的做法是一样的，Retry 加三倍上限，quiche 也这样做（§5）。不同在两处：quiche 的握手和加密都在库里，调 BoringSSL 完成，`accept` 是一个普通函数，当场返回一个连接，没有监听 socket 上等 accept 的队列，上限由应用自己定（§5）；这份代码里 Retry 是内核做的，TLS 在用户态做，还有一个有上限的等 accept 的链表。

代价：握手的 TLS 部分放在用户态，要多出 `sendmsg`、`recvmsg` 来回进出内核；README 里没有这一部分的测量，没有查到。用了 Retry 多一个往返，公开的 Retry 延迟测量也没有查到。

### §6.7 没有网卡一侧的大容器：每个 UDP 数据报单独发，作者自己量的吞吐差得多

它怎么做：因为每个包从上到下走一遍协议栈的花费不随包的大小变，网卡变快以后包太碎就成了问题（第五篇 §16），TCP 往下交的是一个装着几十个包数据的大容器，到最后才由网卡或者内核拆开，这件事叫 GSO。这份代码没有这样做：在 `kquic/modules/net/quic/` 和 `kquic/libquic/` 里搜 `gso`、`segs`、`UDP_SEGMENT`、`skb_shinfo`、`gro`、`offload`，唯一碰到 `skb_shinfo` 的是 `quic_packet_bundle`（`packet.c:2907`），它把几个 QUIC 包（比如 Initial 加 Handshake）并进同一个 UDP 数据报，对应规范里的"coalescing"，不是网卡一侧的合并。每个 UDP 数据报单独走一次发送（`quic_packet_flush`，`packet.c:3022`，最后到 `udp_tunnel_xmit_skb`，`family.c:188`）；收的时候一个数据报一次钩子回调，没有 `gro_receive`，这是搜不到 `gro` 得出的结论。

Linux 为什么给 TCP 有、给它没有：`sk_setup_caps` 里只有 TCP 才被加上 `NETIF_F_GSO`：

源码 `linux/net/core/sock.c:2634-2639`：

```c
	if (sk_is_tcp(sk)) {
		struct inet_connection_sock *icsk = inet_csk(sk);

		sk->sk_route_caps |= NETIF_F_GSO;
		icsk->icsk_ack.dst_quick_ack = dst_metric(dst, RTAX_QUICKACK);
	}
```

这不是八条硬条件里的哪一条，是这份代码目前没做的一件事：v19 说明信把"QUIC 没有 GSO"列为它比 TCP 慢的第一条原因。用户态 QUIC 在这一项上可以自己做：§5 里 quiche 的命令行服务端在内核支持、并且设置了发送时间戳时，用 `UDP_SEGMENT` 一次交一批（`quiche/apps/src/sendto.rs:33-39`）。

代价：全是作者自己量的，用的是 iperf，100G 网卡，没有查到第三方的复现。下表单位是 Gbit/s，MTU 1500，列是 iperf 每次发送的字节数，每格写"QUIC 对照项"：

| 来源 | 对照 | 1024 | 4096 | 16384 | 65536 |
|---|---|---|---|---|---|
| v19 说明信 | QUIC 对 kTLS | 2.27 对 3.26 | 3.02 对 6.97 | 3.36 对 9.74 | 3.48 对 10.8 |
| README | QUIC 对 kTLS | 1.67 对 2.16 | 3.04 对 5.04 | 3.49 对 7.84 | 3.83 对 7.95 |
| README | 关掉 TCP 的 GSO 后的 kTLS | 1.73 | 3.12 | 4.05 | 4.28 |
| README | QUIC（关 1-RTT 加密）对 TCP | 2.17 对 2.49 | 3.59 对 8.36 | 6.09 对 15.1 | 6.92 对 16.2 |
| README | 关掉 TCP 的 GSO 后的 TCP | 2.50 | 4.12 | 4.86 | 5.04 |

说明信的表和 README 的表量的是同一批对照，数字却不同；README 没写测量日期、机器型号、重复几次，所以两张表不能互相验证（`kquic/README.md:361-412`）。

README 里 MTU 9000、每次 65536 字节时，kTLS 是 8.90，关掉 GSO 后是 8.82（`kquic/README.md:384-385`）；作者据此写：GSO 对 TCP 在 MTU 1500 和大消息时贡献很大（`kquic/README.md:410-411`）。README 还写明，关掉 TCP 的 GSO 的办法是改内核，去掉 `sk_setup_caps` 里的 `sk_is_tcp()` 判断（`kquic/README.md:406-408`）。按这几行读：MTU 1500、每次 65536 字节，kTLS 从 7.95 降到 4.28，和 QUIC 的 3.83 接近；TCP 从 16.2 降到 5.04，QUIC（关加密）是 6.92。作者列的另外三条原因是：发送路径多一次拷贝，QUIC 要多做一次头保护的加密，QUIC 的流数据头更长（说明信，README 里是同样三条）。

第五篇 §16 在虚拟网卡上把 TCP 每趟装的包数改成 1，吞吐从 113 降到 6.8 Gbit/s（用的是虚拟网卡，没有真网卡来拆，两台实验机同时跑，只能看量级），环境不同，数不能和上表直接比，方向是一样的。内存占用、延迟、CPU 开销的测量，没有查到。

### §6.8 躲不掉的几样

躲不掉的是要解决的问题：丢了要重发，要估计往返时间，要有探测，窗口要受限，路满了只能由发送方自己试。解法的细节不一定要一样。下表把这份代码的数和 Linux 7.0 TCP 的数并排放，Linux 一侧的数引自 `linux/` 下的源码。

| 项 | 这份代码的数和出处 | Linux 7.0 TCP 的数和出处 |
|---|---|---|
| 判丢：包号差 | 3（`cong.h:12`，用在 `outqueue.c:1121`） | 3（`linux/include/net/tcp.h:96`），另有按时间判丢的窗口 |
| 判丢：时间 | 9/8 个往返，最少 1 ms（`cong.h:13-14`） | RACK：`rack.rtt_us + reo_wnd`（`linux/net/ipv4/tcp_recovery.c:32-35`） |
| 超时探测的间隔 | 探测超时 = 平滑往返 + `max(4*往返偏差, 1 ms)`，每次翻倍，最多翻 8 次（`outqueue.c:893`、`1179`） | 重发超时最小 200 ms，最大 120 秒，初始 1 秒（`tcp.h:164`、`162-163`、`169`） |
| 起步窗口 | `min(10*mss, max(14720, 2*mss))`（`cong.h:106-113`） | 10 个包（`tcp.h:271`） |
| 丢包后减多少 | Reno 减半（`cong.c:357`），CUBIC 乘 0.7（`cong.c:262`） | CUBIC 的 beta 是 717/1024，约 0.7（`tcp_cubic.c:50`） |
| 默认拥塞算法 | Reno，用 socket 选项换成 CUBIC（`cong.c:646`、`socket.c:2270`） | 由内核配置决定（`ip-sysctl.rst:412-416`） |
| 窗口 | 连接 2097120 字节，每条流 1048560 字节，流数各 100 条（`protocol.c:505-509`、`stream.h:11`） | 一个接收窗口，来自 `sk_rcvbuf` 和自动调整（第五篇 §13） |
| 确认的频率 | 最多等 25 ms（`common.h:14`）；乱序、非流数据、带 FIN 的流帧立刻确认（`frame.c:2784-2793`） | 收到超过一个 mss 且窗口右沿够远就立刻回，否则最多等 200 ms（`tcp_input.c:6142-6153`、`tcp.h:152`） |
| 小包合并 | 有：`MSG_MORE` 或有在途数据且不足一个满包就等（`outqueue.c:116-148`） | Nagle（`tcp_output.c:2213-2218`） |
| 对方窗口是 0 | 没有定时器；发 DATA_BLOCKED，靠探测超时重发（`outqueue.c:182`） | 零窗口询问定时器（`tcp_timer.c:388-436`） |

这些数大多一样，是因为 RFC 9002 就是照着 TCP 的做法写的，它自己写着判丢的包号差是"based on best practices for TCP loss detection"（`rfc/rfc9002.txt:549-550`）。确认的频率那一行有一处要说明：规范说至少每两个要确认的包确认一次（`rfc/rfc9000.txt:4179-4181`），这份代码里没有找到这样的计数，这是搜索意义上的没找到，按 ack 加 count、cnt、every、two 的写法搜过，没有命中，不排除别处有这样的逻辑。表后面说两边一点没变的：要靠编号和确认判断丢包（C1·发包带上指纹），超时靠量出来的往返时间（C3·延迟不可预知），对方的窗口只能由对方通告（C4·对方能收多少只有对方知道），路满了只能由发送方自己试，慢启动、拥塞避免、丢包后减窗都在（C5·路上容量没人报）。

### §6.9 和硬条件对一下

| 硬条件 | 在这份代码里 | 依据 |
|---|---|---|
| C1·发包带上指纹 | 成立，指纹是包号，底稿记在帧上 | §6.2、§6.8 |
| C2·到的次序不保证 | 这一节没有读收的一侧怎么把流数据按偏移排好，不下结论 | 无 |
| C3·延迟不可预知 | 成立，用规范里的探测超时和往返时间估计 | §6.8 |
| C4·对方能收多少只有对方知道 | 成立，分成连接和流两级窗口 | §6.2、§6.8 |
| C5·路上容量没人报 | 成立，默认 Reno，可换 CUBIC | §6.2、§6.8 |
| C6·两端只能靠包对齐状态 | 换了地方成立：靠连接 ID 和令牌 | §6.4、§6.6 |
| C7·进程不一定在场 | 成立，用 TCP 的同一套办法；close 时变弱：靠关闭帧，不留连接记录 | §6.3、§6.5 |
| C8·一台机器上很多程序 | 换了地方成立：靠连接 ID 分；全机共用的规矩是内存上限 | §6.4、§6.2 |

这一节可以带走的做法：一，新协议要放进内核时，可以挂在已有协议的收包钩子上，这份代码挂在 UDP 的 `encap_rcv` 上，不另造一条收包路，于是占用标记、待办队列、放锁时补做这一整套现成的做法能原样搬来用，出处在 §6.3。二，服务器防假地址时，先不为没验证的地址存状态：先发一个带令牌的包让对方带回来，没验证之前发出的字节不超过收到的三倍，没有 accept 之前只留一个不含 sock 的小请求，出处在 §6.6。

问题：同一份十二个零件，Linux TCP、lwIP、quiche、lxin/quic 四份实现各是怎么做的，放在一张表里看，哪几样四份实现都得有、做法只有两三种，哪几样只有 Linux 才有（§7）？
