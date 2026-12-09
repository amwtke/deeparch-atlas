# C Linux 内核里的 QUIC：调研记录

资料范围：源码是 lxin/quic 仓库提交 34785c90（2026-12-07）里的 `kquic/modules/net/quic/`、`kquic/libquic/`、`kquic/README.md`；规范是 `rfc/` 下的 RFC 9000、9001、9002；Linux TCP 一侧是第五篇和 `linux/` 下的 7.0 源码；现状部分用的是 `src/pages/` 下以 `C-` 开头的网页存档（邮件列表、LWN 转载的邮件、一篇二手报道）。

先说三件会影响正文怎么写的事：

- 这份代码有两种身份。一种是 GitHub 上的 lxin/quic 仓库（本记录读的就是它），另一种是发到 netdev 邮件列表的补丁。补丁只发了其中的一部分：2026-11-22 发出的第 19 版共 15 个补丁，只含框架和子模块（socket 框架、连接 ID、流、路径、拥塞、包号空间、加密、定时器、包的组装和解析），收发包队列、帧的处理、`listen/accept/sendmsg` 这些 socket 接口在后面几组补丁里，邮件里说还没有发。2026-11-30 这 15 个补丁被 netdev 的 net-next 树收下，Linus 的主线里到 2026-12-08 还没有 `net/quic`。
- 因此下面凡是读 `inqueue.c`、`outqueue.c`、`frame.c`、`socket.c` 里 listen、accept、sendmsg 部分得到的结论，针对的是仓库里的代码，不是 net-next 里已经有的代码。正文里要写成「lxin/quic 仓库里的实现」，不要写成「Linux 内核已经有的」。
- 它的拥塞算法默认是 Reno（`kquic/modules/net/quic/cong.c:646`），CUBIC 要用 socket 选项换；Linux TCP 的默认算法由内核配置决定（`linux/Documentation/networking/ip-sysctl.rst:412-416`），两边不能直接说成一样或不一样。

## 一句话

Linux 内核里的 QUIC（lxin/quic，Xin Long 写，内核模块，C 语言）是把 QUIC 协议放回内核：程序用 `socket(…, IPPROTO_QUIC)` 得到一个和 TCP 一样的 socket，内核里有连接记录（`struct quic_sock`，第一个成员是 `struct inet_sock`），包走 UDP 的隧道收包钩子进来，只有 TLS 握手消息的生成和解析留在用户态（`libquic` 加 GnuTLS，或者内核里的使用者通过 netlink 找 `tlshd`）。

它和 Linux 的 TCP 最大的三处不同：一是查连接记录先用本端的连接 ID（SCID，全机一张哈希表），四个数和监听表只是后备；二是 `close` 以后连接记录不留着发完数据，立刻发一个 CONNECTION_CLOSE 就结束；三是没有网卡一侧的合并和拆分（没有 GSO，没有 GRO），每个 QUIC 包单独走一次 UDP 发送。和用户态的 QUIC（按规范）相比，最大的不同是：包的收发、定时器、锁和待办队列、哈希表、内存上限这些，全部又回到了内核里 TCP 的那一套做法上（同样的占用标记加 `sk_add_backlog`，同样的 `release_cb` 补做），而规范里的连接 ID、帧、流、包号、PTO、流量控制仍然保留。

## 它是为什么做的

### 现状（谁写的、什么时候开始、几版、最近一版、合进没有）

作者。仓库里每个源文件头写的是 `(C) Copyright Red Hat Corp. 2023` 和 `Written or modified by: Xin Long <lucien.xin@gmail.com>`（例如 `kquic/modules/net/quic/timer.c:1-11`）。邮件列表里发信人是 `Xin Long <lucien.xin@...il.com>`（存档 `C-04-openwall-v1-cover.txt`）。仓库提交作者也是 Xin Long（本地只有一个提交 34785c90，日期 2026-12-07，标题是 `packet: perform the confidentiality-limit key update in process context`；这个本地副本是浅克隆，看不到更早的历史）。

向 netdev 提交的时间线（每一条都有存档的原帖或原帖转载；没有存档的版本单独列在后面）：

| 日期 | 标题 | 版本 | 存档 |
|---|---|---|---|
| 2024-03-11 | `[RFC PATCH net-next 0/5] net: In-kernel QUIC implementation with Userspace handshake` | RFC，5 个补丁 | `C-17-openwall-2024-rfc-cover.txt` |
| 2024-09-09 | `[PATCH net-next 0/5] net: implement the QUIC protocol in linux kernel` | 5 个补丁 | `C-11-openwall-2024-09-cover.txt` |
| 2025-07-05 | `[PATCH net-next 00/15] net: introduce QUIC infrastructure and core subcomponents` | 第 1 版，15 个补丁 | `C-04-openwall-v1-cover.txt` |
| 2025-08-18 | 同上 `v2 00/15` | v2 | `C-05-lwn-1034269.txt` |
| 2025-10-29 | 同上 `v4 00/15` | v4 | `C-08-lwn-1044274.txt` |
| 2026-01-05 | 同上 `v6 00/16` | v6，16 个补丁 | `C-06-lwn-1053004.txt` |
| 2026-03-24 | 同上 `v11 00/15` | v11 | `C-07-lwn-1064665.txt` |
| 2026-11-22（邮件头时间 `Sun, 22 Nov 2026 19:27:56 -0500`） | 同上 `v19 00/15` | v19，15 个补丁 | `C-14-openwall-v19-cover.txt`，当天的列表页是 `C-12-openwall-20261123-day.txt` |
| 2026-11-30 | 对 v19 的回复：net-next 的维护者之一 Paolo Abeni 回帖，补丁机器人宣布已收下 | 同上 | `C-15-openwall-v19-abeni.txt`、`C-16-openwall-v19-bot.txt` |

几点说明：

- 第 1 版（2025-07-05）的标题没有写版本号；之后每一版的标题带 `vN`，到 v19 为止，所以「15 个补丁的这组」共发了 19 版。这是从标题上数的：v19 的邮件头 `Changes in v2-v19: See individual patch changelogs for details.` 说明前面有 v2 到 v18（存档 `C-14-openwall-v19-cover.txt`）。我只存档了 v1、v2、v4、v6、v11、v19 的封面信。
- v3、v5、v10、v12、v13、v14 等版本，我只在搜索结果的标题里看到过，没有取到原帖，所以不写它们的日期（已列入待核）。v2 的收信人只有 netdev，v4 起多了 `quic@lists.linux.dev`（存档 `C-05` 和 `C-08` 的 To 行）。
- 2024 年的两次提交（2024-03-11 的 RFC 和 2024-09-09 的 5 个补丁）是另一个标题、另一组编号；2025-07-05 起把内容拆成「框架和子模块」先发，剩下的以后发。
- 第 19 版封面信里自己写明只发了五部分里的前两部分：

> Note: This implementation is organized into five parts and submitted across two patchsets for review. This patchset includes Parts 1–2, while Parts 3–5 will be submitted in a subsequent patchset.

来源：存档 `C-14-openwall-v19-cover.txt`

- 封面信里同一处还有这句：

> Notice: The QUIC module is currently labeled as "EXPERIMENTAL".

来源：存档 `C-14-openwall-v19-cover.txt`

- 第 19 版的补丁清单（15 个）是：define IPPROTO_QUIC and SOL_QUIC constants；build socket infrastructure for QUIC protocol；common utilities and data structures；family ops for address and protocol；quic.h header files；stream management；connection id management；path management；congestion control；packet number space；crypto key derivation and installation；crypto packet encryption and decryption；timer management；packet builder base；packet parser base（存档 `C-16-openwall-v19-bot.txt` 里机器人回帖的清单）。第 3 到第 5 部分（共 17 个补丁）是：帧的编码解码、outqueue 发送与流量控制、outqueue 的 sack 与重发、inqueue 接收与流量控制、帧的生成和处理、包的生成和处理、`bind/listen/connect/accept/close`、`sendmsg/recvmsg`、各种 socket 选项、ioctl 和 procfs、文档、样例、selftests（存档 `C-14-openwall-v19-cover.txt` 的 Patches 一节）。按补丁标题推断，仓库里的 `frame.c`、`inqueue.c`、`outqueue.c` 和 `socket.c` 里的 listen、accept、sendmsg、recvmsg 属于还没有发的部分（这是按标题推断的，我没有取到补丁内容）。

合进主线了没有：

> This series was applied to netdev/net-next.git (main)

来源：存档 `C-16-openwall-v19-bot.txt`

这条回帖的邮件头日期是 `Mon, 30 Nov 2026 11:30:08 +0000`，发信人是 `patchwork-bot+netdev` 开头的地址；列表里的补丁清单给出了 15 个提交的链接，每个是 `git.kernel.org/netdev/net-next/c/…`。同一天 Paolo Abeni 也回了帖（`C-15-openwall-v19-abeni.txt`，邮件头 `Mon, 30 Nov 2026 12:18:17 +0100`），内容是引用封面信，我没有读到他自己写的话（存档里只有引用）。net-next 是网络子系统给下一个版本积累补丁的树，不是主线。任务说明里已经核对过：2026-12-08 这一天，GitHub 上 torvalds/linux 主线里没有 `net/quic` 目录（这条没有存档，是派活时给的）。

二手报道说它排进了 Linux 7.5 的合并窗口：

> The version that landed is v19 of the series, posted on November 23. It spans 15 patches and roughly 8,600 lines of new code.

来源：存档 `C-09-hwbusters-7-5.txt`

这是二手报道（Hardware Busters，2026-12-01）。它说的发帖日期是 11 月 23 日，邮件头是美国东部时间 22 日 19:27，换成 UTC 是 23 日 00:27，两者不矛盾。这篇报道还说「第一个公开的 RFC 是 2024 年 3 月」，与一手存档（`C-17`，2024-03-11）一致。它说的合并窗口时间和 7.5 的目标，我没有找到一手出处（Phoronix 的页面抓取被拦截，没有存档）。

### 初衷

它的发信人自己写的目的有四条（v19 的封面信，存档 `C-14-openwall-v19-cover.txt`；README 里是同样四条，`kquic/README.md:11-28`）：内核里的使用者（SMB、NFS）握手完成以后用内核里现成的传输接口收发；标准的 socket 接口；在内核里按 ALPN 把连接分给不同进程；在内核里处理所有控制消息、用 sendfile 一类的零拷贝减少数据搬运，为以后的网卡加密卸载留位置。

2024 年的 RFC 封面信还写了为什么不能直接用已有的用户态 QUIC 的加密卸载：

> Note that In-Kernel QUIC implementation does NOT target Crypto Offload support for existing Userland QUICs, and Crypto Offload intended for Userland QUICs can NOT be utilized for Kernel consumers, such as SMB.

来源：存档 `C-17-openwall-2024-rfc-cover.txt`

LWN 的 Corbet 写的背景是：

> This approach was taken to speed the development and distribution of QUIC; the people at Google who were pushing it did not want to have to wait until operating-system kernels with QUIC support were widely distributed. At this point, though, the evolution of the protocol has slowed, and minds are naturally turning toward kernel implementations, which hold the potential for better performance while making QUIC easily available to a wider range of applications.

来源：存档 `C-01-lwn-quic-for-the-kernel.txt`

这是 LWN 的评论（2025-07-22，对象是第 1 版），不是作者的话。

### 擅长

封面信列的用法是：内核里的 SMB、NFS 通过 `net/handshake` 的 netlink 让用户态的 `tlshd` 做握手，握完以后走内核里的传输接口（v19 封面信的 Handshake 一节，存档 `C-14`）。仓库 README 另外写了 HTTP/3（curl 的一个分支）、多个用户态 QUIC 之间的互通测试（`kquic/README.md` 里 quic-interop-runner 的表）。

### 不擅长

作者自己的测量显示它比 TCP 加 kTLS 慢，v19 封面信列出的原因是：

> - The absence of Generic Segmentation Offload (GSO) for QUIC.
> - An additional data copy on the transmission (TX) path.
> - Extra encryption required for header protection in QUIC.
> - A longer header length for the stream data in QUIC.

来源：存档 `C-14-openwall-v19-cover.txt`

LWN 对第 1 版数据的概括是：

> A comparison of in-kernel QUIC with in-kernel TLS shows the latter achieving nearly three times the throughput in some tests. A comparison between QUIC with encryption disabled and plain TCP is even worse, with TCP winning by more than a factor of four in some cases.

来源：存档 `C-01-lwn-quic-for-the-kernel.txt`

数字见「公开的测量」一节。`Kconfig` 里它写成 `QUIC: A UDP-Based Multiplexed Secure Transport (Experimental)`，默认 `default n`（`kquic/modules/net/quic/Kconfig:6-21`）。

### 谁在用

都是列在 v19 封面信「Use Cases」一节里的，来源是存档 `C-14-openwall-v19-cover.txt`：

> Stefan Metzmacher has integrated Linux QUIC into Samba for both client and server roles [4].

来源：存档 `C-14-openwall-v19-cover.txt`

> Linux QUIC is being integrated into curl [5] for HTTP/3.

来源：存档 `C-14-openwall-v19-cover.txt`

> Moritz Buhl has deployed an HTTP/3 server over Linux QUIC [6]

来源：存档 `C-14-openwall-v19-cover.txt`

另有 tlshd（ktls-utils）和 NetPerfMeter（封面信同一节，两者各一条）。LWN 补充了 Samba 一条：

> There is an outstanding pull request [update: pulled on July 17] adding QUIC support to the Samba server and client implementations, and interest in adding that support for the in-kernel SMB and NFS filesystems.

来源：存档 `C-01-lwn-quic-for-the-kernel.txt`

这些都是项目自己的说法加 LWN 的转述；我没有查到任何发行版、云厂商或产品把它用在生产里的出处。

## 整体的样子

结构：一条 QUIC 连接在内核里是一个 `struct quic_sock`，它的第一个成员是 `struct inet_sock`，所以它就是一个普通的内核 sock，同样挂在 `struct proto`（`quic_prot`、`quicv6_prot`，`socket.c:3087` 起）上；IPv6 的 `quic6_sock` 在它后面加一个 `ipv6_pinfo`。程序用 `sendmsg`、`recvmsg` 交接数据，流号放在控制消息（cmsg）里（`kquic/libquic/handshake.c:315-342` 的 `quic_sendmsg` 就是这么封装的）。包从 UDP 进来：内核为每个本地地址端口建一个 UDP 隧道 socket，设了 `encap_rcv`，UDP 收到包以后在软中断里直接调到 QUIC 的 `quic_udp_rcv`，再进 `quic_packet_rcv` 查连接记录。推着连接往前走的有四种来源：程序在系统调用里（`sendmsg`、`recvmsg`、`accept`、`close`）、软中断里的收包钩子、五个定时器（重发和探测、确认延迟与空闲、路径、PMTU 探测、发送节奏）、一个内核工作队列（做延后的解密、密钥更新、释放 UDP socket）。程序占着连接记录时，到的包和到点的定时器都不直接处理，包进 `sk_add_backlog`，定时器在 `sk->sk_tsq_flags` 里记一位，放锁时 `release_cb` 补做，做法和 `tcp_release_cb` 一样（`socket.c:3022` 的注释写着 `Similar to tcp_release_cb().`）。TLS 握手消息不在内核里生成：程序（或 `tlshd`）用 `libquic` 通过 `sendmsg/recvmsg` 的控制消息和内核交换握手消息，再用 `setsockopt(SOL_QUIC, QUIC_SOCKOPT_CRYPTO_SECRET)` 把握手得到的密钥交给内核（`kquic/libquic/handshake.c:419-437`）。之后包的加密解密、头保护、流、流量控制、丢包检测、拥塞控制都在内核里。

| 结构体 | 字段或作用 | 文件和行号 | 白话 |
|---|---|---|---|
| `struct quic_sock` | 整条连接的记录，第一个成员 `inet` 是 `struct inet_sock` | `kquic/modules/net/quic/socket.h:88-109` | 连接记录；字段分成流表、连接 ID 集合、路径、拥塞、包号空间、加密、发送队列、接收队列、包构造、定时器 |
| `struct quic_request_sock` | 监听 socket 上等着被 accept 的一条连接请求，带着自己的待办包 | `socket.h:72-86` | 第一个 Initial 包到了、还没有 accept 时存在的东西，没有 `struct sock` |
| `struct quic_outqueue` | 五条链表（`packet_sent_list`、`transmitted_list`、`datagram_list`、`control_list`、`stream_list`）、连接级发送限额、PTO 次数、窗口 | `outqueue.h:14-76` | 发送队列加没确认的记录 |
| `struct quic_inqueue` | 四条链表、连接级接收限额、未读字节数、事件位 | `inqueue.h:17-47` | 接收队列 |
| `struct quic_frame` | 一个帧：数据缓冲、所属流、层级、类型、是否已发出 | `frame.h:106-140` | 重发时保留的底稿，是帧而不是包 |
| `struct quic_packet_sent` | 一个发出去的包的记录：包号、发送时间、长度、它带着的帧的指针数组 | `packet.h:41-53` | 判丢包用的账 |
| `struct quic_stream`、`quic_stream_table` | 每条流的收发限额，表里按流号找流 | `stream.h:34-64`、`stream.h:94-101` | 流和流表 |
| `struct quic_cong` | 平滑 RTT、PTO、拥塞窗口、ssthresh、pacing 速率、算法操作表 | `cong.h:48-84` | 拥塞和 RTT 的状态 |
| `struct quic_pnspace` | 三个包号空间（Initial、Handshake、App）各一份：下一个包号、最大确认的包号、待回的确认 | `pnspace.h`（`socket.c:511-540` 里分配） | 包号空间 |
| `struct quic_conn_id_set` | 一端的一组连接 ID；本端的那组（`source`）挂进全机哈希表 | `connid.h`、`connid.c:119-` | 连接 ID |
| `struct quic_path_group` | 当前路径和备用路径各一个、路径验证、防放大计数、PMTU | `path.h:70-` | 路径 |
| `struct quic_crypto` | 各层级的加解密句柄、密钥、IV、已加密包数 | `crypto.h:33-67` | 内核里做的包保护 |
| `struct quic_timer` | 联合体：普通定时器或高精度定时器 | `timer.h:21-26` | 五个定时器的外壳 |

结构体原文摘录两段：连接记录和握手前的连接请求。

出处 `kquic/modules/net/quic/socket.h:72-86`

```c
struct quic_request_sock {
	struct list_head	list;

	struct quic_conn_id	dcid;
	struct quic_conn_id	scid;
	union quic_addr		daddr;
	union quic_addr		saddr;

	struct quic_conn_id	orig_dcid;
	u32			version;
	u8			retry;

	struct sk_buff_head	backlog_list;
	u32			blen;
};
```

这是监听 socket 上的一个请求：它记着对方和己方的地址、两端的连接 ID、对方的 Initial 到达后收到的包（`backlog_list`，`blen` 是字节数）。它不是 `struct sock`，所以 accept 之前一条请求只占这么一点内存（见「做法明显不同的几样」里 06 一节）。

出处 `kquic/modules/net/quic/socket.h:88-109`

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

连接记录的第一个成员是 `struct inet_sock inet`，`quic_sk()` 的转换就是直接强转（`socket.h:116-119`）。`reqs` 是上面那些请求组成的链表，`work` 是工作队列的节点，`timers` 数组大小是 `QUIC_TIMER_MAX`。

## 十二个零件逐个对

「和 Linux 比」一栏的 Linux 一侧引第五篇的节号，C 一侧读的是 `kquic/` 的源码。「和用户态 QUIC 比」写的是规范（`rfc/`）规定的做法和用户态库的一般形态；用户态库 quiche 的具体做法由另一份记录（B）写，这里只拿规范对。

| 编号和零件 | 有没有 | 放在哪 | 怎么做的 | 和 Linux TCP 比 | 和用户态 QUIC 比 | 哪条硬条件变了 |
|---|---|---|---|---|---|---|
| 01 两个对象 | 有 | `struct quic_sock` 套 `struct inet_sock`（`socket.h:88-91`）；`quic_close`（`socket.c:1839`） | socket 和 sock 两个对象都在；`close` 时发 CONNECTION_CLOSE、取消哈希、状态置 CLOSED、`sk_common_release` 释放，不留连接记录发完数据 | 前半一样；后半不一样：TCP 的 close 留下孤儿 sock 把数据发完 | 连接结束的时刻和用户态一样：程序一 close 就结束；不一样的是连接状态在内核里，进程一死 fd 被关，内核会替它发 CONNECTION_CLOSE | C7·进程不一定在场：TCP 靠留孤儿 sock，QUIC 靠进程退出时内核发关闭帧；没发完的数据直接丢 |
| 02 包找连接记录 | 有，四张表 | `quic_hashinfo`（`common.c:31-36`）：`shash` 按本端连接 ID、`lhash` 监听、`chash` 按两端地址端口、`uhash` 按 UDP socket | 先按连接 ID 查（`packet.c:576`、`604`），查不到才按监听表、四个数、连接 ID 加地址 | 不一样：TCP 只有按四个数查的一张表和监听表；QUIC 主键是连接 ID | 一样：规范 5.1 说连接 ID 标识连接；不一样的是用户态的表在进程里，这里是全机表 | C6·两端只能靠包对齐状态、C8·一台机器上很多程序：连接 ID 是对端挑给我们的名字，地址可以变 |
| 03 包的容器 | 有，两层 | 包是 `sk_buff`；底稿是 `struct quic_frame`（`frame.h:106-140`）和 `struct quic_packet_sent`（`packet.h:41-53`） | 发之前用户数据先拷进帧缓冲（`frame.c:326`），发包时再拷进新建的 `sk_buff`（`packet.c:2342-2344`）；重发的是帧，不是包 | 不一样：TCP 发出去的是副本，两份共用数据；这里发出去的包和底稿不共用数据，多拷一次 | 一样：规范 13.3 说丢了的包不整包重发，里面的信息放进新帧再发（`rfc/rfc9000.txt:4313-4318`），包号不重用（`rfc/rfc9000.txt:3827-3828`） | C1·发包带上指纹：指纹是包号，底稿记在帧上 |
| 04 三个入口 | 有，三个加两个 | 程序：`quic_sendmsg` 等；收包：`quic_udp_rcv`（`path.c:20`）；定时器：`quic_timer_timeout`（`timer.c:15`）；另有工作队列 `quic_wq`、异步解密完成回调（`packet.c:2866`、`1442`） | 收包在 UDP 的软中断里直接进来，没有自己的软中断 | 基本一样：三个入口一样；多了工作队列和异步加解密回调 | 不一样：用户态库不收包也不设定时器，由程序来调 | C7·进程不一定在场：包到时不等程序 |
| 05 锁和待办队列 | 有，同 TCP 的做法 | `bh_lock_sock` / `sock_owned_by_user` / `sk_add_backlog`（`packet.c:647-662`）；定时器推迟到 `quic_release_cb`（`socket.c:3022`） | 程序占着连接记录时，包进待办队列，定时器记一位；放锁时补做 | 一样；待办队列上限不一样：TCP 是 `2 * rcvbuf + sndbuf / 2 + 64 KB`，这里直接是 `sk_rcvbuf` | 不一样：用户态库没有占用标记，调用方自己保证同一时间只调一处 | C7·进程不一定在场、C8·一台机器上很多程序 |
| 06 握手排队 | 有，但只有一个队列 | `quic_request_sock`（`socket.h:72-86`）挂在监听 socket 的 `reqs` 链表；上限 `sk_max_ack_backlog`（`socket.c:59-66`） | 第一个 Initial 包到，要么回 Retry 要求验证地址，要么建一个请求放进等 accept 的链表；满了回 CONNECTION_REFUSED；`accept` 时才建 `struct sock` | 不一样：没有半连接队列和 cookie，只有这一个队列加 Retry | 一样：规范 8.1 的防放大三倍，Retry；不一样的是这里是内核里的监听 socket 在做 | C6·两端只能靠包对齐状态、C8·一台机器上很多程序 |
| 07 重发的两条路 | 有 | 判丢：`quic_outq_retransmit_mark`（`outqueue.c:1083`）；PTO：`quic_outq_transmit_pto`（`outqueue.c:1189`） | 比这个包后面发的有一个被确认了，并且包号差够 3 或者时间超过 9/8 个 RTT，就算丢；否则靠 PTO 定时器去探测；每次发都用新包号，重发的是帧 | 不一样：没有重复确认计数，没有 RACK 的 reorder 窗口 | 一样（规范 RFC 9002 6.1、6.2 的做法，常数相同） | C1·发包带上指纹、C2·到的次序不保证、C3·延迟不可预知 |
| 08 拥塞窗口 | 有 | `quic_cong`（`cong.h:48-84`）、`cong.c` | Reno 或者 CUBIC（带 HyStart++），默认 Reno；初始窗口 `min(10*mss, max(14720, 2*mss))` | 基本一样，数字略有差别（TCP 起步 10 个包，CUBIC 默认；QUIC 默认 Reno，可用 sockopt 换成 CUBIC） | 一样（RFC 9002 第 7 节） | C5·路上容量没人报 |
| 09 两个缓冲区 | 有，另加两级窗口 | `sk_sndbuf`/`sk_rcvbuf` 加 `sysctl_quic_mem/rmem/wmem`（`protocol.c:700-726`）；连接级 `max_bytes`（`outqueue.h:24-26`）、流级 `send.max_bytes`（`stream.h:40`） | 缓冲上限是 socket 的，窗口是流和连接两级限额；对方窗口耗尽时发 DATA_BLOCKED，不设零窗口探测定时器 | 基本一样（缓冲、内存上限），另加两级窗口；零窗口探测不一样 | 流和窗口一样（规范第 4 节）；内存上限是内核的，用户态没有 | C4·对方能收多少只有对方知道 |
| 10 连接上的定时器 | 有，五个 | `timer.h:11-19`：`LOSS`、`SACK`（兼空闲）、`PATH`、`PMTU`、`PACE` | 没有零窗口探测定时器，没有保活的专用定时器（用 PATH 定时器发 PING） | 不一样：TCP 的零窗口询问、保活、延迟确认各有，这里合并成五个 | 一样：规范里的 PTO、空闲、路径验证、确认延迟 | C3·延迟不可预知 |
| 11 小包合并和延迟确认 | 有 | `quic_outq_delay_check`（`outqueue.c:116-148`）；确认频率在 `packet.c:2024-2038`、`frame.c:2784-2793` | 有 Nagle 式的攒包：`MSG_MORE` 或有在途数据且不足一个满包就等；确认延迟 25 ms，乱序、非流数据、带 FIN 的流帧立刻确认；没有「每两个包确认一次」的计数 | 基本一样（有 Nagle 式攒包）；确认的规则不一样：TCP 是收到超过一个 mss 就回，上限 200 ms | 规范说至少每两个确认一次、最多延迟 `max_ack_delay`；这里比规范更偏向延迟 | C3·延迟不可预知、C4·对方能收多少只有对方知道 |
| 12 网卡一侧合并和拆分 | 没有 | 搜 `gso`、`segs`、`UDP_SEGMENT`、`skb_shinfo`、`gro`、`offload`：`kquic/modules/net/quic/` 里只有一处 `skb_shinfo(p)->frag_list`（`packet.c:2907`），是把不同层级的 QUIC 包并进一个 UDP 数据报，不是 GSO | 每个 UDP 数据报单独走 `udp_tunnel_xmit_skb`（`family.c:188`）；收的时候一个包一次回调 | 不一样：Linux 在 `sk_setup_caps` 里只给 TCP 设 `NETIF_F_GSO`（`linux/net/core/sock.c:2634-2639`） | 用户态库可以自己用 `sendmmsg`、`UDP_SEGMENT`，quiche 用没用由 B 记录查 | 不是硬条件，是 Linux 的实现缺口 |

### 01 两个对象

`struct quic_sock` 的第一个成员是 `struct inet_sock`（`socket.h:88-90`），`quic_sk(sk)` 就是强转（`socket.h:116-119`），所以连接记录就是内核通用的 `struct sock`，和 TCP 的 `tcp_sock` 同一类。程序手里的 fd 对应的 `struct socket` 用的是 `quic_proto_ops`（`protocol.c:513-`，一部分直接用 `inet_release`、`inet_bind`），连接的状态放在 `quic_sock` 里：这一点和 TCP 一样，两个对象。`quic_close` 的行为单独写在「做法明显不同的几样」。

### 02 包找连接记录

规范（RFC 9000 5.1）说每个连接有一组连接 ID，每端挑自己要对端用的那组：

出处 `rfc/rfc9000.txt:1276-1279`

```
   Each connection possesses a set of connection identifiers, or
   connection IDs, each of which can identify the connection.
   Connection IDs are independently selected by endpoints; each endpoint
   selects the connection IDs that its peer uses.
```

内核实现里本端的连接 ID 放进全机的 `shash` 表（`common.c:82-88`，按连接 ID 的 jhash 加网络命名空间算格子），收包先查它。读表时只用 `rcu_read_lock`，不加自旋锁；加入和删除才拿桶的 `spin_lock_bh`（`socket.c:742-746`）。详细见「做法明显不同的几样」。

### 03 包的容器

包是 `sk_buff`，但「底稿」不是 `sk_buff`：每个帧是一个 `struct quic_frame`（`frame.h:106-140`），发包时把帧里的数据写进一个新的 `sk_buff`（`packet.c:2339-2344`），再把帧挂到 `transmitted_list`，把包的记录 `quic_packet_sent` 里放上指向帧的指针（`packet.c:2363-2366`）。丢了以后重发的是帧：`quic_outq_psent_retransmit_frames`（`outqueue.c:1043-1081`）把帧从 `transmitted_list` 摘下，清掉 `transmitted` 位，再挂回 `stream_list` 或 `control_list`，下次发的时候装进新包、用新包号。用户数据进内核时先拷一次进帧（`frame.c:326` 的 `copy_from_iter_full`），装包时再拷一次进包（`packet.c:2342-2344` 的 `quic_put_data`），README 里把「发送路径多一次拷贝」列为比 TCP 慢的原因之一（`kquic/README.md:414`）。

### 04 三个入口

收包入口见「做法明显不同的几样」的 04 一节。定时器有五个：`LOSS`、`SACK`（空闲定时器是它的别名，`timer.h:18`）、`PATH`、`PMTU`、`PACE`（`timer.h:11-19`）。工作队列 `quic_wq` 在 `quic_init` 里建（`protocol.c:747`）；解密完成回调 `quic_packet_decrypt_done`（`packet.c:1442-1459`）里先拿占用标记，占着就把 `QUIC_RXQ_DEFERRED` 记一位。

### 05 一把锁和待办队列

和第五篇 §9 对：TCP 的 `tcp_v4_rcv` 在 `bh_lock_sock` 之后看 `sock_owned_by_user`，占着就走 `tcp_add_backlog`（`linux/net/ipv4/tcp_ipv4.c:2318-2321`）；QUIC 的 `quic_packet_rcv` 完全同样（`packet.c:647-662`）。差别在上限：

出处 `linux/net/ipv4/tcp_ipv4.c:2088-2098`

```c
	limit = ((u64)READ_ONCE(sk->sk_rcvbuf)) << 1;

	limit += ((u32)READ_ONCE(sk->sk_sndbuf)) >> 1;

	/* Only socket owner can try to collapse/prune rx queues
	 * to reduce memory overhead, so add a little headroom here.
	 * Few sockets backlog are possibly concurrently non empty.
	 */
	limit += 64 * 1024;

	limit = min_t(u64, limit, UINT_MAX);
```

TCP 是接收缓冲的两倍加发送缓冲的一半再加 64 KB；QUIC 把 `sk->sk_rcvbuf` 原样当作 `sk_add_backlog` 的上限（`packet.c:650`、`socket.c:158`）。

### 06 握手时排队的两个地方

只有一个队列，没有 TCP 那样的「握到一半的记录」和「握完了等 accept 的队列」两个。详见 06 一节。

### 07 重发的两条路

QUIC 在内核里有判丢（包号差够 3 或者时间超过 loss_delay）和 PTO 探测两条路，数字和 RFC 9002 一样（`cong.h:11-14`），和 Linux TCP 的数并排放在「躲不掉的几样」。

### 08 拥塞窗口

`quic_cong_ops` 里有 Reno 和 CUBIC 两项（`cong.c:394-409`），默认是 Reno（`cong.c:646`），通过 socket 选项里的 `congestion_control_algo` 改（`socket.c:2270`，枚举在 `kquic/modules/include/uapi/linux/quic.h:138-140`）。拥塞算法是内核里写死的两项，不是可注册的框架。

### 09 两个缓冲区

发送缓冲和接收缓冲是 `sk_sndbuf` 和 `sk_rcvbuf`，默认值来自 `protocol.c:712-726`。全机的内存上限是 `quic_memory_allocated`、`sysctl_quic_mem`（`protocol.c:709-715`），超限的处理和 TCP 同一类：`quic_sk_rmem_schedule`（`socket.c:31-38`）的注释写着 `Equivalent to sk_rmem_schedule()`，`quic_prot` 里填了 `memory_allocated`、`sysctl_mem` 等字段（`socket.c:3087-3117`）。窗口分两级：连接级的 `outq->max_bytes`/`inq->max_bytes` 和流级的 `stream->send.max_bytes`/`stream->recv.max_bytes`（见 09 的对比，放在「躲不掉」里的窗口一行和下面的专节）。

### 10 连接身上的定时器

见 04 一节里的五个。没有零窗口询问定时器：`quic_outq_flow_control`（`outqueue.c:182-`）在对方的窗口用完时发 DATA_BLOCKED 或 STREAM_DATA_BLOCKED 帧，收到 MAX_DATA 才改 `max_bytes`；这些帧是 ack-eliciting 的，丢了由 PTO 去重发。规范（RFC 9000 4.1）只说发送方被流量控制挡住并且没有在途的 ack-eliciting 包时，应该定期发 BLOCKED 帧：

出处 `rfc/rfc9000.txt:1085-1092`

```
   STREAM_DATA_BLOCKED or DATA_BLOCKED frame to indicate to the receiver
   that it has data to write but is blocked by flow control limits.  If
   a sender is blocked for a period longer than the idle timeout
   (Section 10.1), the receiver might close the connection even when the
   sender has data that is available for transmission.  To keep the
   connection from closing, a sender that is flow control limited SHOULD
   periodically send a STREAM_DATA_BLOCKED or DATA_BLOCKED frame when it
   has no ack-eliciting packets in flight.
```

### 11 小包合并和延迟确认

见 11 一节（下面「躲不掉」里的确认一行）。

### 12 网卡一侧的合并和拆分

没有这样东西，见「做法明显不同的几样」的 12 一节。

## 做法明显不同的几样

### 一、01 两个对象：close 以后不留连接记录

做法。程序 `close` 进到 `quic_close`：

出处 `kquic/modules/net/quic/socket.c:1839-1850`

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

顺着走：`quic_outq_transmit_app_close`（`outqueue.c:667`）先判断状态：

出处 `kquic/modules/net/quic/outqueue.c:685-691`

```c
	level = QUIC_CRYPTO_APP;
	type = QUIC_FRAME_CONNECTION_CLOSE_APP;
	outq->close_pending = 1;
	quic_outq_transmit(sk, gfp); /* Flush before sending close frame. */

out:
	quic_outq_transmit_frame(sk, type, &level, 0, false, gfp);
```

已建立的连接：置 `close_pending`，调一次 `quic_outq_transmit` 把队列里受拥塞窗口和防放大限制允许发的东西发出去，然后发一个应用层的 CONNECTION_CLOSE（`QUIC_FRAME_CONNECTION_CLOSE_APP`）。握手还没完的连接，发 Initial 或 Handshake 层的 CONNECTION_CLOSE，错误码是 `QUIC_TRANSPORT_ERROR_APPLICATION`（`outqueue.c:676-682`）。然后 `unhash`（`socket.c:808-840`，从全机表里摘掉）、状态置 CLOSED、`sk_common_release` 调到 `quic_destroy_sock`（`socket.c:566-598`）：释放发送队列、接收队列、定时器、包构造、包号空间、路径、连接 ID、流。`quic_outq_delay_check` 里有 `outq->close_pending` 时不再延迟（`outqueue.c:122`）。

没发出去的数据怎么办：`quic_outq_free`（`outqueue.c:1489`）清空队列，没有「发完再关」的逻辑；已经发出去但还没被确认的帧也一起被释放，连接没了，丢了也没人重发。CONNECTION_CLOSE 本身不是 ack-eliciting（`packet.c:2348-2355`：非 ack-eliciting 的帧不进 `transmitted_list`），所以不会被重发，只发这一次。定时器处理函数开头都有 `if (quic_is_closed(sk)) return;`（`timer.c:41`、`74`、`95`、`131`、`145`），已经关了的连接，定时器到点什么也不做。定时器挂着的时候持有对 sock 的引用（`quic_timer_reset` 和 `quic_timer_start` 里的 `sock_hold`，`timer.c:165-167`、`186-188`）；`quic_destroy_sock` 里的 `quic_timer_free` 把它们取消（`timer.c:233-240`），已经在跑的处理函数照上面的判断什么也不做。

和 TCP 比：TCP 的 `__tcp_close` 在还有数据没读时发 RST，否则 `tcp_send_fin`（`linux/net/ipv4/tcp.c:3259`），然后 `sock_orphan`（`tcp.c:3267`）把 sock 变成孤儿，连接记录留在内核里把没发完的数据和 FIN 发完（第五篇 §5）。QUIC 是反过来的：连接记录和数据一起结束。为什么能这样：规范里关闭是一个帧，发出以后连接立刻进入 closing 状态（RFC 9000 10.2，`rfc/rfc9000.txt:3168-3176`），不需要像 TCP 那样半关闭后继续收发；代价是程序 `close` 前要自己确认数据已经被对端读走（用别的帧、或者应用协议里的确认）。

和用户态 QUIC 比：规范一样，关闭时发 CONNECTION_CLOSE（RFC 9000 10.2）。不一样在于进程死掉的情形：进程被杀时内核替它 `close` 这个 fd，内核会发 CONNECTION_CLOSE（`quic_close` 一路都在内核里，不需要用户态参与），对端马上知道；用户态库在进程里，进程一死没有谁再发包，对端要等空闲超时（默认值见 `timer.h:33`，30 秒）。这一条是我从代码推出来的，用户态一侧的行为由 B 记录和实验验证，这里标作待核。

代价：封面信和 README 都没有写这一点是不是设计取舍，我没有查到作者对「close 不等发完」的说明（待核）。

### 二、04 三个入口和 05 一把锁和待办队列

包从哪进来：`quic_udp_rcv` 是挂在 UDP 隧道 socket 上的收包钩子：

出处 `kquic/modules/net/quic/path.c:20-33`

```c
static int quic_udp_rcv(struct sock *sk, struct sk_buff *skb)
{
	quic_set_skb_iif(skb);

	memset(skb->cb, 0, sizeof(skb->cb));
	QUIC_SKB_CB(skb)->seqno = -1;
	QUIC_SKB_CB(skb)->time = quic_ktime_get_us();

	skb_pull(skb, sizeof(struct udphdr));
	skb_dst_force(skb);
	quic_packet_rcv(sk, skb, false);
	/* .encap_rcv must return 0 if skb was either consumed or dropped. */
	return 0;
}
```

钩子在创建 UDP socket 时设置：

出处 `kquic/modules/net/quic/path.c:94-96`

```c
	tuncfg.encap_type = 1;
	tuncfg.encap_rcv = quic_udp_rcv;
	tuncfg.encap_err_lookup = quic_udp_err;
```

`encap_rcv` 的调用在 UDP 自己的收包函数里（`linux/net/ipv4/udp.c:2433-2441`），所以整个调用发生在软中断里。`quic_udp_rcv` 记下时间戳、剥掉 UDP 头，调 `quic_packet_rcv`（`packet.c:627`）。`quic_packet_rcv` 先 `quic_packet_get_sock` 查到连接记录（见下一节），然后：

出处 `kquic/modules/net/quic/packet.c:647-662`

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

程序占着：包进 `sk_add_backlog`，上限 `sk_rcvbuf`，成功时统计 `QUIC_MIB_PKT_RCVBACKLOGS`，失败直接丢（`packet.c:650-655`）。没占着：直接调 `sk->sk_backlog_rcv`，也就是：

出处 `kquic/modules/net/quic/socket.c:3082-3085`

```c
static int quic_backlog_rcv(struct sock *sk, struct sk_buff *skb)
{
	return quic_packet_process(sk, skb, GFP_ATOMIC);
}
```

程序放锁时，`release_sock` 把待办队列里的包逐个交给同一个函数 `quic_backlog_rcv`，和 TCP 的 `tcp_v4_do_rcv` 同一个位置。

定时器到点怎么办：五个定时器的回调都走同一个壳：

出处 `kquic/modules/net/quic/timer.c:15-32`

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

占着就在 `sk->sk_tsq_flags` 里记一位并持有引用，不占着直接处理。放锁时 `quic_release_cb` 看这些位逐个补做：

出处 `kquic/modules/net/quic/socket.c:3032-3039`

```c

	if (flags & QUIC_F_MTU_REDUCED_DEFERRED) {
		quic_packet_rcv_err_pmtu(sk);
		__sock_put(sk);
	}
	if (flags & QUIC_F_LOSS_DEFERRED) {
		quic_timer_loss_handler(sk);
		__sock_put(sk);
```

`quic_tsq_flags` 一共八位（`socket.h:41-50`）：`MTU_REDUCED`、`LOSS`、`SACK`、`PATH`、`PMTU`、`PACE`、`TXQ`、`RXQ`，前六个里 `MTU_REDUCED` 对应 ICMP 带来的 PMTU 事件，`LOSS`、`SACK`、`PATH`、`PMTU`、`PACE` 对应五个定时器，后两个是加解密完成以后推迟处理的包。Linux TCP 的 `tcp_release_cb`（`linux/net/ipv4/tcp_output.c:1329-1360`）只有五位（`TSQ`、`WRITE_TIMER`、`DELACK_TIMER`、`MTU_REDUCED`、`ACK_DEFERRED`）。

和第五篇 §8、§9 逐条对：入口还是程序、软中断、定时器三个，QUIC 多出的是异步加解密完成回调和工作队列；占用标记、待办队列、`release_cb` 补做的结构一样；待办上限不一样（TCP 约两倍接收缓冲加半个发送缓冲再加 64 KB，QUIC 只是接收缓冲）。为什么能这样：C7·进程不一定在场对两者的影响是一样的，所以解法也一样；规范没有规定锁，这是实现自己的事，这里选了内核里已有的那套。用户态库不需要这一整套，因为它不自己收包也不自己设定时器，是程序来调它，调用方自己保证同一时刻只调一处。

代价：没有查到作者对待办上限取值的说明。

### 三、02 包找连接记录

四张表（`common.c:31-36`）：

出处 `kquic/modules/net/quic/common.c:31-36`

```c
struct quic_hashinfo {
	struct quic_shash_table shash; /* Source connection ID hashtable */
	struct quic_shash_table lhash; /* Listening sock hashtable */
	struct quic_shash_table chash; /* Connection sock hashtable */
	struct quic_uhash_table uhash; /* UDP sock hashtable */
};
```

- `shash`：按本端的连接 ID（SCID）查，`quic_source_conn_id_head`（`common.c:82-88`）用连接 ID 的 jhash 加 `net_hash_mix(net)` 算格子。
- `chash`：连接 socket 按两端地址端口，`quic_sock_hash`（`common.c:45-58`）：

出处 `kquic/modules/net/quic/common.c:45-58`

```c
u32 quic_sock_hash(struct net *net, union quic_addr *s, union quic_addr *d)
{
	u32 ports = ((__force u32)s->v4.sin_port) << 16 |
		    (__force u32)d->v4.sin_port;
	u32 saddr = (s->sa.sa_family == AF_INET6) ?
		    jhash(&s->v6.sin6_addr, 16, 0) :
		    (__force u32)s->v4.sin_addr.s_addr;
	u32 daddr = (d->sa.sa_family == AF_INET6) ?
		    jhash(&d->v6.sin6_addr, 16, 0) :
		    (__force u32)d->v4.sin_addr.s_addr;
	u32 hash = jhash_3words(saddr, daddr, ports, net_hash_mix(net));

	return hash & (quic_sock_hash_size() - 1);
}
```

- `lhash`：监听 socket 按本端端口，`quic_listen_sock_hash`（`common.c:70-75`）；同一个端口上可以有多个监听 socket，用地址和 ALPN 区分（`quic_hash`，`socket.c:727-805`；SO_REUSEPORT 走 `reuseport_add_sock`）。
- `uhash`：UDP 隧道 socket 按本地端口（`quic_udp_sock_head`，`common.c:91-97`），不是用来查连接的，是用来让多条连接共用一个 UDP socket（`quic_path_share_usock`，`path.c:266-275`）。

表的大小按内存算，`quic_hash_tables_init`（`common.c:149-183`，算大小的是 `common.c:156-173`）：

内存页数不小于 128K 页（512 MB 以上）时取页数右移 `22 - PAGE_SHIFT` 位，向上取到 2 的幂；`shash` 上限 64K 个桶，`lhash`、`chash` 上限 16K 个桶。算例：8 GB 内存、页大小 4096，页数约 2^21，右移 10 位得 2048 个桶，三张表都是 2048（算式：2^21 / 2^10 = 2^11；页数是我按 8 GB 除以 4 KB 估的，没有在机器上量）。

表是全机共用的，不是每个网络命名空间一份：表是 `static struct quic_hashinfo quic_hashinfo`（`common.c:31-37`），表项按命名空间比较：`socket.c:204-206` 的 `if (net != sock_net(tmp)) continue;`，`connid.c:34-35` 同样。读的时候不加自旋锁：`quic_conn_id_lookup`：

出处 `kquic/modules/net/quic/connid.c:24-47`

```c
struct quic_conn_id *quic_conn_id_lookup(struct net *net, u8 *scid, u32 len)
{
	struct quic_shash_head *head = quic_source_conn_id_head(net, scid, len);
	struct quic_source_conn_id *s_conn_id;
	struct quic_conn_id *conn_id = NULL;
	struct hlist_nulls_node *node;

	WARN_ON_ONCE(!rcu_read_lock_held());

	hlist_nulls_for_each_entry_rcu(s_conn_id, node, &head->head, node) {
		if (net != sock_net(s_conn_id->sk))
			continue;
		if (s_conn_id->common.id.len != len ||
		    memcmp(scid, &s_conn_id->common.id.data, len))
			continue;
		if (likely(refcount_inc_not_zero(&s_conn_id->sk->sk_refcnt)))
			conn_id = &s_conn_id->common.id;
		break;
	}
	/* No need to check get_nulls_value(node) != hash for !conn_id, as
	 * hashtable size is fixed and a conn_id can not rehashed.
	 */
	return conn_id;
}
```

函数头注释写明要在 `rcu_read_lock` 下调（`connid.c:20-23`），表是 nulls 链表；找到以后用 `refcount_inc_not_zero` 拿引用。`quic_sock_lookup` 读路径信息时还用了 `path_seq` 序列计数器（`socket.c:206-233`），因为迁移（`quic_path_swap`，`path.c:285`）会改 `path[0]` 并重新挂哈希；读的人发现 nulls 值变了就重新查（`socket.c:234-239`）。

收包的查找顺序（`quic_packet_get_sock`，`packet.c:554-624`）：

出处 `kquic/modules/net/quic/packet.c:576-581`

```c
		conn_id = quic_conn_id_lookup(net, skb->data + QUIC_HLEN,
					      QUIC_CONN_ID_DEF_LEN);
		if (conn_id) {
			cb->seqno = quic_conn_id_number(conn_id);
			return quic_conn_id_sk(conn_id);
		}
```

再看长头包的查法（长头包在握手阶段用，带着目的连接 ID 的长度字段）：

出处 `kquic/modules/net/quic/packet.c:603-608`

```c
	/* Fast path: look up QUIC connection by parsed DCID. */
	conn_id = quic_conn_id_lookup(net, dcid.data, dcid.len);
	if (conn_id) {
		cb->seqno = quic_conn_id_number(conn_id);
		return quic_conn_id_sk(conn_id);
	}
```

短头包：先查连接 ID（长度固定 8，`QUIC_CONN_ID_DEF_LEN`，`common.h:22`，因为本端只发 8 字节的连接 ID），查不到查监听表（为了发无状态重置），再查四个数表（为了收对方的无状态重置）。长头包：先查连接 ID，再查「地址加连接 ID」，最后才是监听表，用来接第一个 Initial（`packet.c:599-623`）。

和 TCP 比：Linux 的 `__inet_lookup_established` 凭两端地址端口算格子，读时不加锁（第五篇 §6；`linux/net/ipv4/inet_hashtables.c:540-543`）：

出处 `linux/net/ipv4/inet_hashtables.c:540-543`

```c
	hashinfo = net->ipv4.tcp_death_row.hashinfo;
	hash = inet_ehashfn(net, daddr, hnum, saddr, sport);
	slot = hash & hashinfo->ehash_mask;
	head = &hashinfo->ehash[slot];
```

QUIC 多了一张按连接 ID 的表，并且它是主路径；因为 C8·一台机器上很多程序 里「包到了要分得清是给谁的」在 QUIC 里答案是连接 ID，地址变了也不影响。和用户态 QUIC 比：规范（RFC 9000 5.1）就是这么规定的，一样。代价：一个连接可以有多个本端连接 ID 同时在表里（上限常量 `QUIC_CONN_ID_LIMIT 8`，`connid.h:11`），每个连接占的表项可能比 TCP 多；没有查到对这一点的测量。（`QUIC_CONN_ID_LIMIT 8` 是上限常量，实际同时在表里的个数我没有逐路核对。）

### 四、06 握手时排队的两个地方

握手的加密部分在哪：内核里不做 TLS。程序（`libquic` 的 `quic_client_handshake`、`quic_server_handshake`）在 `accept` 返回的 socket 上用 GnuTLS 做握手，往返靠 `quic_sendmsg`/`quic_recvmsg` 的控制消息 `handshake_info`；GnuTLS 算出每一层的密钥后，通过 `setsockopt(SOL_QUIC, QUIC_SOCKOPT_CRYPTO_SECRET)` 交给内核（`kquic/libquic/handshake.c:419-437`，内核一侧的处理函数 `quic_sock_set_crypto_secret`，`socket.c:2397`；设置完应用层密钥后 `quic_set_state(sk, QUIC_SS_ESTABLISHED)`，`socket.c:2570`）。内核里的使用者走 `net/handshake` 的 netlink（`kquic/README.md:44-48`）。

`listen`：`quic_inet_listen`（`protocol.c:53-136`）设 `sk->sk_max_ack_backlog = backlog`、把 sock 放进 `lhash`、生成一个用于拒绝连接的连接 ID、装好生成 Retry 和无状态重置令牌的密钥。

第一个 Initial 包到监听 socket：`quic_packet_listen_process`（`packet.c:959`）。如果开了 `validate_peer_address`（服务器选择验证客户端地址）：没带令牌就回 Retry，令牌验不过再回 Retry 或者发 INVALID_TOKEN 关闭：

出处 `kquic/modules/net/quic/packet.c:1127-1137`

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

通过以后建请求：

出处 `kquic/modules/net/quic/socket.c:59-67`

```c
struct quic_request_sock *quic_request_sock_create(struct sock *sk,
						   struct quic_conn_id *odcid,
						   u8 retry, gfp_t gfp)
{
	struct quic_packet *packet = quic_packet(sk);
	struct quic_request_sock *req;

	if (sk_acceptq_is_full(sk)) /* Refuse if accept queue full. */
		return ERR_PTR(-ENOBUFS);
```

`sk_acceptq_is_full` 满了就返回 `-ENOBUFS`，监听 socket 回一个 Initial 层的 CONNECTION_REFUSED（`packet.c:1169-1181`），不是丢包也不是 cookie。请求里自带一个待办包队列，限额是接收缓冲除以 backlog，但不小于 `QUIC_MIN_UDP_PAYLOAD * 4`（4800 字节）：

出处 `kquic/modules/net/quic/socket.c:98-110`

```c
	u32 limit = sk->sk_rcvbuf / sk->sk_max_ack_backlog;
	int len = skb->truesize;

	/* Orphan skb to avoid double accounting for skbs already charged by
	 * deferred scheduling.
	 */
	skb_orphan(skb);
	limit =  max_t(u32, limit, QUIC_MIN_UDP_PAYLOAD * 4);
	if (req->blen + len > limit || !quic_sk_rmem_schedule(sk, len)) {
		QUIC_INC_STATS(sock_net(sk), QUIC_MIB_PKT_RCVDROP);
		kfree_skb(skb);
		return -ENOBUFS;
	}
```

`accept` 时才建 `struct sock`：`quic_accept`（`socket.c:1780-1838`）先 `quic_wait_for_accept` 等 `reqs` 链表非空，然后 `sk_alloc` 新 sock、`quic_accept_sock_init` 复制配置、`quic_accept_sock_setup` 装初始密钥、建连接 ID、把新 sock 放进哈希表、状态置 ESTABLISHING，再把请求里排着的包交给新 sock 处理（`socket.c:1700-1778`）。源码注释说明：accept 出来的 sock 可能是在某个包已经进了监听 socket 的待办队列以后才建好的，所以 `quic_accept_sock_exists`（`socket.c:132-186`）会再按地址和目的连接 ID 查一遍，找到就把包转给新 sock。

没被 accept 的请求放在哪、有没有上限：放在 `quic_reqs(sk)` 链表里；条数上限是 `sk_max_ack_backlog`（`listen` 的 backlog 参数，`protocol.c:122`），每个请求待办包的字节上限见上。「半连接」这一阶段在 QUIC 里没有单独的存储：握手消息的往返发生在 `accept` 之后的 sock 上，那时已经是正式的连接记录，进了哈希表。

和 TCP 比：按第五篇 §10：TCP 在 SYN 到来时建 `request_sock` 进半连接，三次握手完成时才建出子 sock 放进等 accept 的队列；半连接太多靠 syncookie，默认开（`linux/net/ipv4/tcp_ipv4.c:3525`，`sysctl_tcp_syncookies = 1`）；等 accept 的队列满了丢包并记 `LISTENOVERFLOWS`（`linux/net/ipv4/tcp_input.c:7679-7682`）。QUIC 的 accept 前只有请求，TLS 在 accept 之后做；防假地址的办法是 Retry 加三倍限额，不是 cookie。为什么能这样：C6·两端只能靠包对齐状态 在 QUIC 里是靠包里的令牌对齐的，服务器不需要为未验证的地址保存任何东西（令牌里编码了地址，`quic_crypto_verify_token`，`crypto.h:16-19` 的有效期：Retry 令牌 `QUIC_TOKEN_TIMEOUT_RETRY` 3000000 微秒即 3 秒，普通令牌 `QUIC_TOKEN_TIMEOUT_REGULAR` 600000000 微秒即 10 分钟）。防放大的三倍限额：

出处 `kquic/modules/net/quic/outqueue.c:43-51`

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

没有验证地址的服务器，发出的字节数不能超过收到的三倍（`ampl_sndlen + len > ampl_rcvlen * 3`），规范原文：

出处 `rfc/rfc9000.txt:2189-2195`

```
   The primary defense against amplification attacks is verifying that a
   peer is able to receive packets at the transport address that it
   claims.  Therefore, after receiving packets from an address that is
   not yet validated, an endpoint MUST limit the amount of data it sends
   to the unvalidated address to three times the amount of data received
   from that address.  This limit on the size of responses is known as
   the anti-amplification limit.
```

代价：握手的 TLS 部分放在用户态，要多一次进出内核（`sendmsg`/`recvmsg` 往返）；README 里没有这一部分的测量，我没有查到。

### 五、12 网卡一侧的合并和拆分：发的和收的都没有

搜 `gso`、`segs`、`UDP_SEGMENT`、`skb_shinfo`、`gro`、`offload`、`sendmmsg`，在 `kquic/modules/net/quic/` 和 `kquic/libquic/` 里没有任何发送侧的 GSO 或接收侧的 GRO（`cong.c:46`、`pnspace.c:47` 的 `grow` 和 `GROWTH` 是不相干的命中；`libquic` 里 `GROUP` 也是不相干的）。唯一碰到 `skb_shinfo` 的地方是 `quic_packet_bundle`：

出处 `kquic/modules/net/quic/packet.c:2904-2914`

```c
	p = packet->head;
	head_cb = QUIC_SKB_CB(p);
	if (head_cb->last == p)
		skb_shinfo(p)->frag_list = skb;
	else
		head_cb->last->next = skb;
	p->data_len += skb->len;
	p->truesize += skb->truesize;
	p->len += skb->len;
	head_cb->last = skb;
	head_cb->ecn |= cb->ecn;  /* Merge ECN flags. */
```

这是把几个 QUIC 包（比如 Initial 加 Handshake）并进同一个 UDP 数据报，总长不超过 `packet->mss`，用 `frag_list` 串起来；对应规范 RFC 9000 12.2 的「coalescing」，不是网卡一侧的合并。短头包（1-RTT）不带长度字段，不能后面再接别的包，所以马上 flush（`packet.c:2917-2923` 的注释和返回值）。`quic_packet_flush` 把这一个数据报交给 `quic_lower_xmit`（`packet.c:3022-3033`），最后到 `udp_tunnel_xmit_skb`（`family.c:188`）。所以每个 UDP 数据报一次调用，每次一个 MSS 以内的包。

收：UDP 隧道 socket 收到的每个数据报，调一次 `encap_rcv`（`path.c:95`），没有 `gro_receive`；这是搜索不到 `gro` 得出的结论。

和 Linux TCP 比：`sk_setup_caps` 里只有 TCP 才加 `NETIF_F_GSO`：

出处 `linux/net/core/sock.c:2634-2639`

```c
	if (sk_is_tcp(sk)) {
		struct inet_connection_sock *icsk = inet_csk(sk);

		sk->sk_route_caps |= NETIF_F_GSO;
		icsk->icsk_ack.dst_quick_ack = dst_metric(dst, RTAX_QUICKACK);
	}
```

所以内核给 TCP 打开的合并和拆分，QUIC 拿不到；README 做了一个对照实验，把 TCP 的 GSO 关掉后 TCP 和 kTLS 的吞吐掉到和 QUIC 同一个量级（数字见「公开的测量」）。和用户态 QUIC 比：用户态 QUIC 可以自己用 `sendmmsg` 或 `UDP_SEGMENT` 一次发多个包（B 记录里查 quiche 的做法），所以内核里的 QUIC 在这一项上反而比一些用户态实现少。为什么：这不是硬条件决定的；是 UDP 的 GSO 要由发送方自己设 `gso_size`，这份代码没做。README 说明这一项是它比 TCP 慢的原因之一（`C-14` 的列表第一条）。代价：见「公开的测量」。

## 躲不掉的几样

下表把 QUIC 内核实现的数、RFC 9002 的数和 Linux 7.0 TCP 的数并排放。Linux 一侧的数字引自 `linux/` 下的源码。

| 项 | 内核 QUIC（lxin/quic） | RFC 9002 / RFC 9000 | Linux 7.0 TCP |
|---|---|---|---|
| 判丢：包号差 | `QUIC_KPACKET_THRESHOLD` 3（`cong.h:12`，用在 `outqueue.c:1121`） | kPacketThreshold 3（`rfc/rfc9002.txt:546-551`） | `TCP_FASTRETRANS_THRESH` 3（`linux/include/net/tcp.h:96`）；另有 RACK 的 reorder 窗口 `min_rtt/4` 起，最多到 `srtt/8`（`linux/net/ipv4/tcp_recovery.c:28-29`） |
| 判丢：时间 | `loss_delay = max(9/8 * max(smoothed_rtt, latest_rtt), 1 ms)`（`cong.h:13-14`，`cong.c:490-492`） | kTimeThreshold 9/8，kGranularity 1 ms（`rfc9002.txt:586-590`） | RACK：`rack.rtt_us + reo_wnd`（`tcp_recovery.c:32-35`） |
| 超时探测的间隔 | `PTO = smoothed_rtt + max(4*rttvar, 1 ms)`，App 层再加 `max_ack_delay`，每次探测翻倍（`BIT(pto_count)`，`outqueue.c:893`），最多翻 8 次（`outqueue.c:1179`） | 同（`rfc9002.txt:626-629`） | 重发定时器 RTO，最小 200 ms（`TCP_RTO_MIN`，`tcp.h:164`），最大 120 秒（`tcp.h:162-163`），每次翻倍（`tcp_timer.c:680-681`），初始 1 秒（`tcp.h:169`） |
| 超时探测后的动作 | 发 1 个 ack-eliciting 探测包（`quic_outq_transmit_single`，发不出就发 PING，`outqueue.c:1189-1239`）；这条路本身不改拥塞窗口，只有先判出丢包（`loss_time` 已设）才走 `quic_outq_retransmit_mark` 进拥塞回退 | 同：PTO 不是丢包 | RTO：重发队首，`tcp_enter_loss` 里 `cwnd = 在途包数 + 1`（`tcp_input.c:2573`） |
| 起步窗口 | `min(10*mss, max(14720, 2*mss))`（`cong.h:106-113`） | 同（`rfc9002.txt:911-916`） | `TCP_INIT_CWND` 10 个包（`tcp.h:271`） |
| 窗口最小值 | `2*mss`（`cong.h:108`） | 推荐 2 * max_datagram_size（`rfc9002.txt:936-937`） | CUBIC 回退时不低于 2（`tcp_cubic.c:355`） |
| 丢包后减多少 | Reno：减半（`cong.c:357`）；CUBIC：乘 0.7（`cong.c:262`） | kLossReductionFactor 0.5（`rfc9002.txt:1860-1862`）；CUBIC 的 0.7 来自 RFC 9438 | CUBIC：`beta` 717/1024，约 0.7（`tcp_cubic.c:50`） |
| 持续拥塞 | `(srtt + max(4*rttvar, 1 ms) + max_ack_delay) * 3`，超过就把窗口压到最小值（`cong.c:422-427`、`441`） | kPersistentCongestionThreshold 3（`rfc9002.txt:1082`） | 没有核对 |
| 拥塞算法有几种 | 两种：Reno、CUBIC（带 HyStart++，参数 4 ms 到 16 ms，`cong.c:40-47`），默认 Reno（`cong.c:646`） | 规范只写了 NewReno 类的例子 | 可注册的框架，默认算法由内核配置决定（`ip-sysctl.rst:412-416`）；`HYSTART_DELAY_MIN` 4 ms、`MAX` 16 ms（`tcp_cubic.c:45-46`），和 QUIC 的 `QUIC_HS_MIN_ETA`、`MAX_ETA` 同数 |
| 初始 RTT | 333 ms（`QUIC_RTT_INIT 333000`，`cong.h:16`） | kInitialRtt 333 ms（`rfc9002.txt:1473-1475`） | 初始 RTO 1 秒（`tcp.h:169`） |
| 流的窗口和连接的窗口 | 连接 `max_data` 默认 `65535*32` = 2097120 字节，每条流 `65535*16` = 1048560 字节，流数各 100 条（`protocol.c:505-509`、`stream.h:11`）；窗口推进的阈值是窗口的 1/16（`inqueue.c:49`，`QUIC_INQ_RWND_SHIFT 4`） | 规范规定两级窗口，不规定数（RFC 9000 第 4 节） | 一个接收窗口，来自 `sk_rcvbuf` 和自动调整（第五篇 §13） |
| 确认频率 | 延迟确认的上限 `QUIC_DEF_ACK_DELAY` 25000 微秒，即 25 ms（`common.h:14`）；乱序、非流数据帧、带 FIN 的流帧立刻确认（`frame.c:2784-2793`、`packet.c:2024-2029`）；没有计数器 | 至少每两个 ack-eliciting 包确认一次（`rfc9000.txt:4179-4181`），默认 `max_ack_delay` 25 ms（`rfc9000.txt:5754`） | 收到超过一个 mss 且窗口右沿够远就立刻回（`tcp_input.c:6142-6153`），否则延迟，上限 200 ms（`TCP_DELACK_MAX`，`tcp.h:152`） |
| 小包合并 | 有（`outqueue.c:116-148`）：`MSG_MORE` 或者有在途数据且数据不到一个满包就等；`stream_data_nodelay` 关掉 | 规范没有规定 | Nagle：`tcp_nagle_check`（`tcp_output.c:2213-2218`） |
| 对方窗口是 0 | 没有定时器；发 DATA_BLOCKED / STREAM_DATA_BLOCKED（`outqueue.c:182-`），靠 PTO 重发 | 规范说被挡住且没有在途 ack-eliciting 包时应定期发 BLOCKED 帧（`rfc9000.txt:1085-1092`） | 零窗口询问 `tcp_probe_timer`（`tcp_timer.c:388-436`） |
| 保活和空闲 | 空闲超时默认 30 秒，最小 1 秒（`timer.h:32-33`）；路径保活用 PING（`timer.c:111-118`） | 规范规定 `max_idle_timeout` | 保活默认 2 小时（`TCP_KEEPALIVE_TIME`，`tcp.h:180`） |

读这张表要注意：「躲不掉」指的是需要解决的问题躲不掉：丢了要重发、要估计 RTT、要有探测、窗口要限制；解法的细节（包号差 3、时间 9/8、起步 10 个包）在 QUIC 和 TCP 上相同，是因为 RFC 9002 就是照着 TCP 的 RFC 5681、6675 写的（`rfc9002.txt:550-551` 的原话是「based on best practices for TCP loss detection」）。

## 公开的测量

全部是作者自己量的，用的是 iperf，100G 网卡，没有查到第三方的测量（有 NetPerfMeter 的支持，但我没有查到它的结果）。

v19 封面信里的表（存档 `C-14-openwall-v19-cover.txt`，单位 Gbit/s，每格是 QUIC 和对照项；列是 iperf 每次发送的字节数）：

| MTU | 对照 | 1024 | 4096 | 16384 | 65536 |
|---|---|---|---|---|---|
| 1500 | QUIC vs kTLS | 2.27 vs 3.26 | 3.02 vs 6.97 | 3.36 vs 9.74 | 3.48 vs 10.8 |
| 9000 | QUIC vs kTLS | 3.66 vs 3.72 | 5.87 vs 8.92 | 7.03 vs 11.2 | 8.04 vs 11.4 |
| 1500 | QUIC（关 1-RTT 加密）vs TCP | 3.09 vs 4.59 | 4.46 vs 14.2 | 5.07 vs 21.3 | 5.18 vs 23.9 |
| 9000 | QUIC（关 1-RTT 加密）vs TCP | 4.60 vs 4.65 | 8.41 vs 14.0 | 11.3 vs 28.9 | 13.5 vs 39.2 |

仓库 README 里的另一组（`kquic/README.md:361-412`，量的是同一批对照，但数字和上表不同；README 没写测量日期和机器，两张表不能互相验证），多了「关掉 TCP 的 GSO」一行：

| MTU | 项 | 1024 | 4096 | 16384 | 65536 |
|---|---|---|---|---|---|
| 1500 | QUIC vs kTLS | 1.67 vs 2.16 | 3.04 vs 5.04 | 3.49 vs 7.84 | 3.83 vs 7.95 |
| 1500 | 关掉 TCP GSO 后的 kTLS | 1.73 | 3.12 | 4.05 | 4.28 |
| 9000 | QUIC vs kTLS | 2.17 vs 2.41 | 5.47 vs 6.19 | 6.45 vs 8.66 | 7.48 vs 8.90 |
| 9000 | 关掉 TCP GSO 后的 kTLS | 2.30 | 5.69 | 8.66 | 8.82 |

这组数说明：关掉 GSO 以后，MTU 1500、每次 65536 字节时 kTLS 从 7.95 降到 4.28，和 QUIC 的 3.83 接近，作者在 README 里据此说 GSO 对 TCP 贡献很大（`kquic/README.md:410-411`）。内存占用、延迟、CPU 开销的测量，没有查到。

互通测试：`kquic/README.md` 里贴了 quic-interop-runner 的结果表，列出 linuxquic、ngtcp2、quiche、msquic 之间的互通（`README.md:271-367`）；表里没有写测量日期，我没有逐项核对每个缩写的含义，只是记下它存在。

## 待核

1. v3、v5、v10、v12、v13、v14 以及 v15 到 v18 这些中间版本的发帖日期：我没有取到原帖。lore.kernel.org 和 patchwork.kernel.org 的页面对自动抓取返回「Making sure you're not a bot」拦截页，没有存档。
2. 「第 19 版是被收下的那一版」：这有一手证据（`C-16`、`C-14` 都写 v19）；「收下以后会不会又出 v20，或者被撤下」，我没有查到。
3. net-next 之后是否进了 Linux 7.5 的合并窗口、什么时候进主线：没有一手资料。二手报道说目标是 7.5（`C-09`），Phoronix 页面抓取被拦（403），没有存档；任务说明里说 2026-12-08 主线上没有 `net/quic`。
4. 仓库里的代码和 net-next 里已有的 15 个补丁的对应关系：我只有补丁标题，没有补丁内容，所以哪个文件的哪几行属于哪个补丁是推断的。
5. 作者所在公司：源文件头有 Red Hat 的版权声明，我没有查到作者的任职，不写。
6. 「进程被杀以后，内核里的 QUIC 马上发 CONNECTION_CLOSE，用户态 QUIC 对端要等空闲超时」：前半从代码推（`quic_close` 路径），需要另有人做实验确认；后半由 B 记录和实验确认。
7. 确认频率：没有找到「每两个包确认一次」的计数器，但不能排除 `quic_packet_process` 以外的位置还有逻辑，我搜了 `ack.*(count|cnt|every|two)` 没有命中，只是搜索意义上的没找到。
8. 表大小的算例用的是 8 GB 内存、4 KB 页，是我按公式代入的，没有在机器上量。
9. `README.md` 里的互通表和性能表没有测量日期、机器型号；正文引用时要写「作者自己的测量，没有第三方复现」。
10. 做法明显不同的几样里「用户态 QUIC」的对照只对到规范，没有对 quiche 的具体做法（由 B 记录写）；正文合并时要和 B 记录核一遍。
11. 仓库里的文件（README、注释）里没有发现给读者的指令式文字；没有需要提的。
