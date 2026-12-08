# 零件 A：socket 接口，和 fd 到连接记录中间的两个对象 的来历（调研记录）

范围：socket / bind / listen / accept / connect 这套接口和“用 fd 当把手”的做法从哪来；Linux 里 fd → struct file → struct socket → struct sock 这条链每一版长什么样；struct sock 后来怎么拆成几层；系统调用入口(socketcall 与独立系统调用)；socket 怎么挂到文件系统。库名约定：`linux-old`(0.01 到 2.4.0)、`linux-bk`(2.4.0 到 2.6.12-rc2)、`linux-git`(2.6.12-rc2 以后)。linux-old 里的提交日期是导入时填的，不用；发布日期按 `Y-versions.tsv` 和 kernel.org 目录页。

## 1 时间表

| 时间 | 内核版本 | 谁 | 改了什么 | 凭据 |
|---|---|---|---|---|
| 1981-01 | 无(4.1BSD) | Rob Gurwitz(BBN) | 给 VAX 上的 4.1BSD 写了一版 TCP/IP，IEN 168；伯克利的网络内部结构说自己在协议模块化、内存管理、网络接口上的想法来自它 | 存档 `A-54-bsd42-netimpl-acknowledgements.txt` 第 19 行 |
| 1983-07 | 无(4.2BSD) | Leffler、Joy、Fabry(伯克利 CSRG) | 《4.2BSD Networking Implementation Notes》，Revised July, 1983；socket / inpcb / tcpcb 三个结构的头文件版本行都是 83/07/29 | 存档 `A-04-bsd42-netimpl-title.txt` 第 9 行；存档 `A-09-bsd42-socketvar-h.txt` 第 5 行 |
| 1992-05-22(标题带 ??) | 0.96a | 文件里没有署名 | net/socket.c 第一次出现：socket 放在静态数组 sockets[128] 里，靠 inode 指针(`dummy`)连到文件；已有 sys_socketcall；只有 AF_UNIX | 存档 `A-15-v096a-kern-sock-h.txt` 第 8 行；存档 `A-16-v096a-socket-c.txt` 第 13 行 |
| 1992-09-29 | 0.98 | Ross Biro | 第一个 struct sock(net/tcp/sock.h)，里面有 `prot` 指针；`sock->data = sk` 把它挂在 socket 上，sk 里没有指回 socket 的指针 | 存档 `A-18-v098-tcp-sock-h.txt` 第 9 行；存档 `A-19-v098-tcp-sock-c.txt` 第 39 行 |
| 1993 下半年(0.99.13 和 0.99.14 之间，没有确切日期) | 0.99.13k | 不详 | struct sock 里第一次有 `struct socket *socket`，注释写 identd | 存档 `A-20-v09913k-sk-socket-backptr.txt` 第 10 行 |
| 1994-03-14 | 1.0 | 不详 | inode 里有 i_socket 指针(0.99.14b 起)；socket 仍在静态数组里；socki_lookup 靠 inode->i_socket，找不到再扫数组 | 存档 `A-21-v10-net-h-socket-c.txt` 第 72 行；存档 `A-44-old-first-appearances.txt` 第 26 行 |
| 1.1.79(日期没查) | 1.1.79 | 不详 | 静态数组换成 kmalloc 出来的 free/used 链表，上限 maxnsockets | 存档 `A-23-v1180-socket-c-kmalloc-pool.txt` 第 38 行；存档 `A-44-old-first-appearances.txt` 第 32 行 |
| 1995-01-13 | 1.1.81 | 不详 | struct socket 直接放进 inode 的联合体(`u.socket_i`)，inode 里加 i_sock 标志，不再单独分配 | 存档 `A-22-v1181-socket-in-inode.txt` 第 56 行 |
| 1996-02-27 | 1.3.69 | 不详 | struct tcp_opt 第一次出现，作为 struct sock 里 protinfo 联合体的一员，包在 CONFIG_NUTCP 下 | 存档 `A-29-v1369-tcp-opt-first.txt` 第 22 行 |
| 1996-11-09 | 2.1.8 | 不详 | sock.h 里写下分层计划：ll_pinfo / net_pinfo / tp_pinfo 三个联合体；tp_pinfo.af_tcp 开始用 | 存档 `A-30-v218-sock-layer-plan.txt` 第 24 行 |
| 1996-12-12 | 2.1.15 | 不详 | struct socket 重写：`void *data` 换成 `struct sock *sk`，去掉 conn / iconn / next，加 passcred、tli | 存档 `A-44-old-first-appearances.txt` 第 45 行；存档 `A-25-v22-socket-sock-structs.txt` 第 14 行 |
| 1997-01-23 | 2.1.22 | 不详 | sock_init_data()：把 sk->socket = sock 和 sock->sk = sk 的接线放进一个函数 | 存档 `A-44-old-first-appearances.txt` 第 35 行；存档 `A-26-v22-sock-init-data.txt` 第 37 行 |
| 1999-08-25 之前(2.3.15pre3) | 2.3.15 | 不详 | sock_map_fd()：fd、file、dentry、inode 的接线集中到一个函数 | 存档 `A-27-v23-15pre3-sock-map-fd.txt` 第 21 行 |
| 2000-06-24 到 2000-07-10 之间(2.4.0-test3pre3) | 2.4.0-test3 | 不详 | sockfs：socket 的 inode 挂在一个真的文件系统 sockfs 上，sock_mnt | 存档 `A-28-v24-test3pre3-sockfs.txt` 第 53 行 |
| 2002-02-05 | 2.5.4 前后(Makefile 写 2.5.4-pre1) | Alexander Viro | “inode trimming”：socket_i 从 inode 联合体里去掉，socket 和 inode 并排放进 struct socket_alloc | 存档 `A-33-bk-viro-socket-i-killed.txt` 第 13 行 |
| 2002-02-10 | 2.5.4 | David S. Miller，Arnaldo Carvalho de Melo 做的 | 把协议专属部分从 struct sock 拆出去：去掉 net_pinfo / tp_pinfo，protinfo 变成 void 指针，各协议用自己的 slab；struct tcp_sock = sock + inet_opt + tcp_opt | 存档 `A-34-bk-split-sock-2002.txt` 第 28 行 |
| 2003-06-04 | 2.5.70 前后 | Arnaldo Carvalho de Melo | struct sock_common：sock 和 tcp_tw_bucket 共用的头；sock 的成员统一加 sk_ 前缀 | 存档 `A-35-bk-sock-common.txt` 第 11 行 |
| 2004-09-13 | 2.6.9-rc1 前后 | Arnaldo Carvalho de Melo | 各协议自己的 slab 通用化，为 DCCP 做准备；提交说明里给了 slabinfo 里各 sock 的字节数 | 存档 `A-36-bk-slab-per-proto.txt` 第 38 行 |
| 2004-12-27 / 12-28 | 2.6.10 前后 | Arnaldo Carvalho de Melo | inet_opt 改名 inet_sock；tcp_opt 并进 tcp_sock | 存档 `A-37-bk-inet-sock.txt` 第 11 行；存档 `A-38-bk-tcp-sock-merge.txt` 第 11 行 |
| 2005-08-09 写成，2005-08-29 提交 | 2.6.14 | Arnaldo Carvalho de Melo | struct inet_connection_sock，从 tcp_sock 里搬出可以和 DCCP 共用的成员；同一天写成的 DCCP 初版 | 存档 `A-39-git-inet-connection-sock.txt` 第 11 行；存档 `A-40-git-dccp-initial.txt` 第 11 行 |
| 2015-07-14 写成，2015-07-21 提交 | 4.3 | Andy Lutomirski | 32 位 x86 加上直接的 socket 系统调用(原来只有 socketcall) | 存档 `A-53-git-x86-32-direct-socket.txt` 第 11 行 |
| 2026-04-12 | 7.0 | 多人 | 链条：fd → file(private_data) → socket(嵌在 socket_alloc 里，和 inode 并排) → sock；sock 嵌在 inet_sock → inet_connection_sock → tcp_sock 里 | 存档 `A-41-v70-net-socket-c.txt` 第 67 行；存档 `A-43-v70-sock-nesting.txt` 第 15 行 |

## 2 五个问题

### 2.1 原来是什么样

结论：接口是 4.2BSD 定的，Linux 在 0.96a(1992-05)照着 BSD 的 socket 系统调用名字写了 net/socket.c。BSD 里内核对象有三层(socket、inpcb、tcpcb)；Linux 最早只有两层：socket(接口层)和 sock(协议层，0.98 才有，Ross Biro 写)。0.96a 的 socket 放在内核里一张 128 项的静态数组里，通过 inode 指针和 fd 对应的 file 连起来。

**BSD 那边。**接口的设计目的，原文是这样说的：

> Earlier attempts at extending the ipc facilities of UNIX have
> met with mixed reaction. The majority of the problems have
> been related to the fact these facilities have been tied to
> the UNIX file system; either through naming, or implementation.
> Consequently, the ipc facilities provided in 4.2BSD have been
> designed as a totally independent subsystem. The 4.2BSD ipc

意思是：以前扩展 UNIX 进程间通信的尝试评价不一，多数问题是因为这些功能和 UNIX 文件系统绑在一起(命名上或者实现上)，所以 4.2BSD 把 ipc 做成一个完全独立的子系统。

来源：Leffler、Fabry、Joy，A 4.2BSD Interprocess Communication Primer(文件里是 DRAFT，没有日期)，https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/doc/ipc/1.t。一类。存档 `A-02-bsd42-ipc-primer-intro.txt` 第 43 行。

> The basic building block for communication is the \fIsocket\fP.
> A socket is an endpoint of communication to which a name may
> be \fIbound\fP. Each socket in use has a \fItype\fP
> [...]
> may be used to support the requested socket type. The user is
> returned a descriptor (a small integer number) which may be used
> in later system calls which operate on sockets. The domain is specified as

意思是：通信的基本构件是 socket，它是一个可以绑定名字的通信端点；socket 创建时返回一个描述符，是个小整数，之后的系统调用都用它。

来源：同上，https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/doc/ipc/2.t。一类。存档 `A-03-bsd42-ipc-primer-basics.txt` 第 18 行。

作者、日期：三位作者 Samuel J. Leffler、Robert S. Fabry、William N. Joy，伯克利计算机系统研究组(存档 `A-01-bsd42-ipc-primer-title.txt` 第 18 行)。这份 Primer 的文件里只有 `DRAFT of \*(DY`(troff 的当天日期宏)，没有写死的日期。内核实现说明那份写的是 Revised July, 1983(存档 `A-04-bsd42-netimpl-title.txt` 第 9 行)。

**BSD 的三个结构。**4.2BSD 里 fd 到 TCP 连接记录要走四步：u_ofile 里的 file，file 的 f_data 指向 socket，socket 的 so_pcb 指向 inpcb，inpcb 的 inp_ppcb 指向 tcpcb。socket() 系统调用里分配 file、挂上 socket 的代码：

> fp->f_flag = FREAD|FWRITE;
> fp->f_type = DTYPE_SOCKET;
> fp->f_ops = &socketops;
> u.u_error = socreate(uap->domain, &so, uap->type, uap->protocol);
> if (u.u_error)
> goto bad;
> fp->f_data = (caddr_t)so;

意思是：socket() 先分配 file，标成 DTYPE_SOCKET，再调 socreate 建 socket，最后把 socket 放进 file 的 f_data。

来源：4.2BSD sys/sys/uipc_syscalls.c，https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/src/sys/sys/uipc_syscalls.c。一类。存档 `A-12-bsd42-uipc-syscalls-c.txt` 第 40 行。

struct socket 的头文件注释，和它里面指向协议私有数据的 so_pcb：

> * Kernel structure per socket.
> * Contains send and receive buffer queues,
> * handle on protocol and pointer to protocol
> * private data and error information.
> */
> [...]
> caddr_t so_pcb; /* protocol control block */

意思是：每个 socket 一个内核结构，里面有收发缓冲队列、协议的句柄、指向协议私有数据的指针和错误信息；so_pcb 就是那个协议控制块指针。

来源：加州大学伯克利，4.2BSD sys/h/socketvar.h(版本行 6.1 83/07/29)，https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/src/sys/h/socketvar.h。一类。存档 `A-09-bsd42-socketvar-h.txt` 第 8 行。

> * Common structure pcb for internet protocol implementation.
> * Here are stored pointers to local and foreign host table
> * entries, local and foreign socket numbers, and pointers
> * up (to a socket structure) and down (to a protocol-specific)
> * control block.
> [...]
> struct socket *inp_socket; /* back pointer to socket */
> [...]
> caddr_t inp_ppcb; /* pointer to per-protocol pcb */

意思是：互联网协议共用的控制块 inpcb：存本地和远端的地址、端口，向上指向 socket，向下指向协议专属的控制块。

来源：加州大学伯克利，4.2BSD sys/netinet/in_pcb.h，https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/src/sys/netinet/in_pcb.h。一类。存档 `A-10-bsd42-in-pcb-h.txt` 第 8 行。

> error = in_pcballoc(so, &tcb);
> [...]
> tp = tcp_newtcpcb(inp);

意思是：tcp_attach 先给 socket 分配 inpcb，再给这个 inpcb 分配 tcpcb。这条链就是 BSD 的三个对象。

来源：加州大学伯克利，4.2BSD sys/netinet/tcp_usrreq.c，https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/src/sys/netinet/tcp_usrreq.c。一类。存档 `A-14-bsd42-tcp-usrreq-c.txt` 第 318 行。

socket 本身是在 socreate 里从一个 mbuf 里切出来的，然后马上调协议的 PRU_ATTACH 让协议去分配自己的控制块：

> m = m_getclr(M_WAIT, MT_SOCKET);
> [...]
> (*prp->pr_usrreq)(so, PRU_ATTACH,

意思是：socreate 先拿一块清零的 mbuf(类型 MT_SOCKET)当 socket，再调协议的用户请求函数发 PRU_ATTACH，让协议建自己的控制块。

来源：加州大学伯克利，4.2BSD sys/sys/uipc_socket.c，https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/src/sys/sys/uipc_socket.c。一类。存档 `A-13-bsd42-uipc-socket-c.txt` 第 60 行。

**Linux 0.96a。**net/socket.c 里创建 socket 并和 fd 连起来的代码(sock_socket)：从静态数组里取一个 socket，让协议族的 create 函数初始化它，最后 get_fd 拿 fd：

> #define SOCK_INODE(S) ((struct inode *)(S)->dummy)
> [...]
> static struct socket sockets[NSOCKETS];

意思是：socket 对应的 inode 存在 socket 的 dummy 字段里；所有 socket 放在一个固定大小的静态数组里。

来源：0.96a net/socket.c，linux-old，kernel.org 上 linux-0.96a.tar.gz 里的 net/socket.c。一类。存档 `A-16-v096a-socket-c.txt` 第 11 行。

> if (!(sock = sock_alloc(1))) {
> [...]
> if ((i = sock->ops->create(sock, protocol)) < 0) {
> [...]
> if ((fd = get_fd(SOCK_INODE(sock))) < 0) {

意思是：sock_socket 先从数组取一个 socket，再让协议族的 create 函数去初始化，最后用 get_fd 给它的 inode 找一个文件描述符。

来源：同上。一类。存档 `A-16-v096a-socket-c.txt` 第 178 行。

0.96a 的 struct socket 定义(kern_sock.h)：

> struct socket {
> short type; /* SOCK_STREAM, ... */
> socket_state state;
> long flags;
> struct proto_ops *ops; /* protocols do most everything */
> char *data; /* protocol data */
> struct socket *conn; /* server socket connected to */
> struct socket *iconn; /* incomplete client connections */
> struct socket *next;
> struct task_struct **wait; /* ptr to place to wait on */
> void *dummy;

意思是：struct socket 有类型、状态、标志、协议操作表 ops、协议数据 data、连接队列指针 conn / iconn / next、等待队列 wait 和 inode 指针 dummy。注意此时还没有 struct sock，data 是个不透明指针。

来源：0.96a net/kern_sock.h，linux-old。一类。存档 `A-15-v096a-kern-sock-h.txt` 第 31 行。

同一个文件里有一句注释，说明为什么 socket 的各个调用都挤在一个入口 sys_socketcall 里：

> * system call vectors. since i want to rewrite sockets as streams, we have
> * this level of indirection. not a lot of overhead, since more of the work is
> * done via read/write/select directly

意思是：系统调用向量。因为我想把 socket 重写成 streams，所以留出这一层间接；开销不大，因为大部分工作是通过 read/write/select 直接做的。

来源：0.96a net/socket.c 注释，作者在文件里没有署名，linux-old。一类。存档 `A-16-v096a-socket-c.txt` 第 200 行。

这句注释的作者在这个版本里没有署名。0.99.10 的 net/socket.c 文件头 Authors 列了 Orest Zborowski、Ross Biro、Fred N. van Kempen(存档 `Y-50-v09910-socket-head.txt` 第 10 行)。0.96a 的 socket.c 是不是 Zborowski 写的，我没有找到当事人的话；`Y-lineage.md` 里引了 NET3-4-HOWTO(三类)说他做了最早的 BSD socket 接口。

**Linux 0.98：struct sock 出现。**Ross Biro 的 net/tcp/sock.h 里第一个 struct sock，开头有这句注释：

> /* This structure really needs to be cleaned up. Most of it is
> for tcp, and not used by any of the other protocols. */

意思是：这个结构需要清理，里面大部分是给 TCP 用的，别的协议用不上。

来源：Ross Biro，0.98 net/tcp/sock.h 注释，1992-09-29(标题日期)，linux-old。一类。存档 `A-18-v098-tcp-sock-h.txt` 第 6 行。

> struct proto *prot;
> [...]
> struct wait_queue **sleep;

意思是：sock 里有一个指向协议函数表的指针 prot，和一个等待队列指针 sleep。

来源：同上。一类。存档 `A-18-v098-tcp-sock-h.txt` 第 32 行。

sock 是在 ip_proto_create 里分配、初始化、再挂到 socket 上的。挂接的两行：

> sk->sleep = sock->wait;
> [...]
> sock->data =(void *) sk;

意思是：sk 借用 socket 的等待队列；socket 的 data 指向 sk。sk 这边没有指回 socket 的指针。

来源：0.98 net/tcp/sock.c(Ross Biro)，linux-old。一类。存档 `A-19-v098-tcp-sock-c.txt` 第 31 行。

0.98 的 struct socket 仍是 `data` 加 `dummy`(存档 `A-17-v098-kern-sock-h.txt` 第 21 行)，fd 靠 get_fd 找 file。

### 2.2 出了什么事

结论：我没有找到当事人说“为什么要从两个对象里拆”的话。能找到的是四次具体的麻烦，每次都在源码注释或提交说明里有一句话：(1)sock 里堆了所有协议的字段；(2)内核需要从 sock 找回 socket(identd 要查连接属于哪个用户)；(3)socket 放在固定数组里不够用，同时还要占 inode；(4)要加 DCCP 这种新协议，sock 就得按协议各自分配。

**(1) 字段全堆在一个 struct sock 里。**Ross Biro 自己在 0.98 就写了上面“需要清理”那句；到 2.0 这句话还在，文件原样保留：

> * This structure really needs to be cleaned up.
> * Most of it is for TCP, and not used by any of
> * the other protocols.

意思是：2.0 里还是这句话：这个结构需要清理，大部分是给 TCP 用的，别的协议用不上。

来源：2.0 include/net/sock.h 注释，linux-old，kernel.org 上 linux-2.0.tar.gz。一类。存档 `A-24-v20-socket-sock-structs.txt` 第 21 行。

2.1.8 的 sock.h 里有一段设计草图，说明准备怎么拆：

> * struct sock {
> [...]
> * } ll_pinfo;
> [...]
> * } net_pinfo;
> [...]
> * } tp_pinfo;

意思是：草图：struct sock 里先放 socket 内存和回调，再分三个联合体：链路层专属(netrom、ax_25)、网络层专属(ipv4、ipv6、ipx)、传输层专属(tcp、udp、spx)。

来源：2.1.8 include/net/sock.h 注释，1996-11-09，linux-old。一类。存档 `A-30-v218-sock-layer-plan.txt` 第 6 行。

> * TCP will start to use the new protinfo while *still using the old* fields

意思是：TCP 会开始用新的 protinfo，但同时仍然用旧字段。

来源：同上。一类。存档 `A-30-v218-sock-layer-plan.txt` 第 30 行。

**(2) sk->socket 为什么加。**0.99.13k 加这个指针时旁边的注释只有一个词：

> /* identd */
> struct socket *socket;

意思是：注释是 identd；字段是指向 socket 的指针。identd 是按连接查用户的服务，要从连接找到所属 socket 和 inode。这是我从注释推的用途，加指针的人没有写更多的话。

来源：0.99.13k net/inet/sock.h，linux-old，history.git 上的 Import 0.99.13k 提交。一类。存档 `A-20-v09913k-sk-socket-backptr.txt` 第 10 行。

到 2.6.0 这个字段改名 sk_socket，kernel-doc 里写的用途仍是同一个：

> * @sk_socket - Identd and reporting IO signals

意思是：sk_socket：identd 和报告 IO 信号。

来源：2.6.0 include/net/sock.h 注释，linux-bk 里 Linux 2.6.0 提交，2003-12-17。一类。存档 `A-32-bk-v260-socket-sock-structs.txt` 第 29 行。

**(3) socket 的存放。**0.96a 到 1.1.78 之间 socket 本身怎么放，是这样一步步变的(每步的代码见 2.3)：128 项静态数组(0.96a) → 加 inode->i_socket 快速反查(0.99.14b) → kmalloc 的链表(1.1.79) → 嵌进 inode 联合体(1.1.81)。1.1.81 的 `sock_alloc` 里有一句注释，说 inode 里的 socket 要保留一个反向指针("backlink"：本来可以用指针算术代替，存档 `A-22-v1181-socket-in-inode.txt` 第 87 行)，没有说原因。

**(4) 加新协议。**2004-09-13 的提交说明：

> With this patch we get two new slabcaches, for sctp socks, that previously
> were being allocated on the default, that was tcp[6]_sock, i.e. wasting 288
> bytes per sock in the IPv4 case and 256 bytes for the IPv6 version, this is in
> preparation for DCCP (or any other new protocol :) ).

意思是：这个补丁给 sctp 的 sock 加了两个新的 slab 缓存。以前它们用默认的缓存(也就是 tcp[6]_sock 的)，IPv4 下每个 sock 白占 288 字节，IPv6 下 256 字节；这是为 DCCP(或者别的新协议)做准备。

来源：Arnaldo Carvalho de Melo，[NET] generalise per protocol slab cache handling，2004-09-13，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=c531454e26c39d77c721ee59d04bbe1dc0cca119。一类。存档 `A-36-bk-slab-per-proto.txt` 第 13 行。

2005-08-09 写成的 inet_connection_sock 的提交说明直接点了 DCCP：

> This creates struct inet_connection_sock, moving members out of struct
> tcp_sock that are shareable with other INET connection oriented
> protocols, such as DCCP, that in my private tree already uses most of
> these members.

意思是：这个提交创建 struct inet_connection_sock，把 tcp_sock 里能和其它面向连接的 INET 协议(比如 DCCP)共用的成员搬出来；作者私人树里的 DCCP 已经用到其中大部分。

来源：Arnaldo Carvalho de Melo，[NET]: Introduce inet_connection_sock，2005-08-09(作者日期)，2005-08-29(提交日期)，https://github.com/torvalds/linux/commit/463c84b97f24010a67cd871746d6a7e4c925a5f9。一类。存档 `A-39-git-inet-connection-sock.txt` 第 13 行。

所以附录线索 A7(“拆分是 Arnaldo 2004 到 2005 年做的，起因是要加 DCCP”)：人对；DCCP 是 2004-09 和 2005-08 两次提交说明里点名的原因；但拆 struct sock 这件事 2002-02 就开始了，不是 2004 年才开始(见 2.3)。

### 2.3 谁、在哪一版、怎么改的

下面按链条的三条线写：(a) fd 怎么得到，(b) struct socket 放哪、和 sock 怎么互相指，(c) struct sock 怎么拆层。(a) 和 (b) 每个阶段都给了 net/socket.c 创建代码、struct socket 定义、struct sock 开头的存档。

#### (a)(b) 各版的对照表

| 版本(发布日期) | struct socket 放在哪 | socket → sock | sock → socket | fd 怎么得到 | 存档 |
|---|---|---|---|---|---|
| 0.96a(1992-05，标题带 ??) | 内核静态数组 sockets[128]，inode 另外从 get_empty_inode 取，用 `dummy` 指针连 | 还没有 sock，`data` 不透明 | 无 | get_fd：自己在 current->filp[] 里找空位、在 file_table 里找空 file，f_inode 指向 inode | A-15、A-16 |
| 0.98(1992-09-29) | 同上 | `sock->data = sk` | 无(sk->sleep 借 sock->wait) | 同上 | A-17、A-18、A-19 |
| 0.99.13k(1993 下半年) | 同上 | 同上 | `sk->socket = sock`，注释 identd | 同上 | A-20 |
| 1.0(1994-03-14) | 静态数组 + inode->i_socket 反查 | data | sk->socket | get_fd，改用 get_empty_filp() | A-21 |
| 1.1.80(1995-01-12) | kmalloc 出来的链表(每次最多 16 个，上限 maxnsockets) | data | sk->socket | get_fd | A-23 |
| 1.1.81(1995-01-13) | 嵌在 inode 联合体里 `inode->u.socket_i`，i_sock=1 | data | sk->socket | get_fd | A-22 |
| 2.0(1996-06-09) | 同上；socket 里加了 `file` 指针 | data | sk->socket | get_fd | A-24 |
| 2.2.0(1999-01-25) | 同上；`data` 换成 `sk`，另有 `tli` 字段 | `sock->sk`，sock_init_data 里设 | `sk->socket`，注释 Identd | get_fd，sys_socket 里 `sock->file = fcheck(retval)` | A-25、A-26 |
| 2.3.15(1999-08-25) | 同上 | sk | socket | sock_map_fd()：get_unused_fd + get_empty_filp + d_alloc_root(sock->inode) + fd_install | A-27 |
| 2.4.0(2001-01-04) | 同上，但 inode 挂在 sockfs 上(sock_mnt) | sk | socket | sock_map_fd：在 sock_mnt 的根下 d_alloc 一个 dentry，f_vfsmnt = sock_mnt | A-28、A-31 |
| 2.6.0(2003-12-17) | struct socket_alloc { socket; vfs_inode }，并排放；SOCKET_I()/SOCK_INODE() 用 container_of 互转；struct socket 里不再有 inode 指针 | sk | sk_socket | sock_map_fd，dentry 名字是 [i_ino] | A-32 |
| 7.0(2026-04-12) | 同上，struct socket 里只剩 state/type/flags/file/sk/ops/wq | sk | sk_socket(sock_init_data_uid 里 sk_set_socket) | sock_map_fd → sock_alloc_file：alloc_file_pseudo，`file->private_data = sock` | A-41、A-42 |

几处关键代码。1.0 的 socki_lookup 靠 inode->i_socket 找 socket，对不上或没有就打印“stale inode->i_socket pointer”，再扫数组(存档 `A-21-v10-net-h-socket-c.txt` 第 72 行)。

**1.1.80 的 kmalloc 链表：**

> /* Lets see if we can allocate some more */
> [...]
> sock = (struct socket*)kmalloc(sizeof(struct socket),GFP_KERNEL);

意思是：没有空闲 socket 时，一次最多 kmalloc 16 个新的(不超过 maxnsockets)挂到空闲链表。

来源：1.1.80 net/socket.c，1995-01-12，linux-old，kernel.org 上 linux-1.1.80.tar.gz。一类。存档 `A-23-v1180-socket-c-kmalloc-pool.txt` 第 31 行。

**1.1.81：socket 嵌进 inode。**sock_alloc 里取到的 inode，socket 就是 inode 联合体里那一块：

> struct socket socket_i;
> [...]
> sock = &inode->u.socket_i;

意思是：socket 是 inode 联合体里的 socket_i 成员；联合体里别的成员是各文件系统的私有 inode 信息。

来源：1.1.81 net/socket.c 和 include/linux/fs.h，linux-old，kernel.org 上 linux-1.1.81.tar.gz。一类。存档 `A-22-v1181-socket-in-inode.txt` 第 56 行。

1.1.81 的提交只有一个标题 Import 1.1.81，没有说明，作者栏是导入时填的 linus1；是谁做的这次改动，我没有找到当事人的话。1.1.81 的日期是 kernel.org 目录页上压缩包日期 13-Jan-1995(`Y` 表里没有这一版，我加了一行在第 7 节)。

**2.0：**struct socket 里加了 file 指针(注释：给垃圾回收用，存档 `A-24-v20-socket-sock-structs.txt` 第 17 行)；sock 里的 socket 指针和 sys_socket 里 get_fd 的用法：

> struct socket *socket;
> [...]
> if ((fd = get_fd(SOCK_INODE(sock))) < 0)

意思是：sock 里有 socket 指针；sys_socket 里仍用 get_fd 拿 fd。

来源：2.0 include/net/sock.h 和 net/socket.c，linux-old。一类。存档 `A-24-v20-socket-sock-structs.txt` 第 39 行。

**2.2.0：**sys_socket 里 `sock_create` 做分配和协议初始化，然后 get_fd，最后把 file 写回 sock->file：

> retval = sock_create(family, type, protocol, &sock);
> [...]
> retval = get_fd(sock->inode);
> [...]
> sock->file = fcheck(retval);

意思是：sock_create → get_fd → sock->file = fcheck(fd)。

来源：2.2.0 net/socket.c，linux-old，kernel.org 上 linux-2.2.0.tar.gz。一类。存档 `A-25-v22-socket-sock-structs.txt` 第 146 行。

sock_create 里调的协议族 create(inet_create)是怎么接线的：

> sk = sk_alloc(PF_INET, GFP_KERNEL, 1);
> [...]
> sock_init_data(sock,sk);

意思是：inet_create 先 sk_alloc 分配 sock，最后调 sock_init_data 把 sock 和 sk 互相挂上。

来源：2.2.0 net/ipv4/af_inet.c，linux-old。一类。存档 `A-26-v22-sock-init-data.txt` 第 10 行。

**2.3.15pre3：sock_map_fd。**函数上方的注释先说了它做什么：

> * This functions creates file structure and maps it to fd space
> [...]
> * In any case returned fd MAY BE not valid!
> * This race condition is inavoidable
> * with shared fd spaces, we cannot solve is inside kernel,

意思是：这个函数创建 file 结构并把它映射到 fd 空间；返回的 fd 不一定还有效，共享 fd 空间时这个竞争在内核里解决不了，但内部一致性有保证。

来源：2.3.15pre3 net/socket.c，linux-old，history.git 上的 Import 2.3.15pre3 提交(2.3.15 发布日期 1999-08-25，pre3 日期没查到)。一类。存档 `A-27-v23-15pre3-sock-map-fd.txt` 第 7 行。

**2.4.0-test3pre3：sockfs。**

> static struct vfsmount *sock_mnt;
> static DECLARE_FSTYPE(sock_fs_type, "sockfs", sockfs_read_super,

意思是：sock_mnt 是 sockfs 的挂载点，文件系统类型名是 sockfs。

来源：2.4.0-test3pre3 net/socket.c，linux-old，history.git 上的 Import 2.4.0-test3pre3 提交(test2 发布 2000-06-24，test3 发布 2000-07-10，kernel.org 旧测试内核目录页)。一类。存档 `A-28-v24-test3pre3-sockfs.txt` 第 53 行。

sockfs 的作者和理由，这个提交没有说明，我没有找到当事人的话。注意：-S 搜 sockfs 最早在 2.3.99pre7-2 里命中，但那是 net/socket.c 里一句注释“MOUNT_REWRITE: set to sockfs internal vfsmnt”(存档 `A-44-old-first-appearances.txt` 第 14 行)，真正的 sockfs 文件系统是 2.4.0-test3pre3 才有。附录线索 A6 “2.3 到 2.4 时期加的”：对。

**2.4.0：**sock_alloc 里 inode 挂到 sockfs 的 super_block 上，socket 取自联合体：

> inode->i_sb = sock_mnt->mnt_sb;
> sock = socki_lookup(inode);

意思是：inode 挂到 sock_mnt 的超级块上，再从 inode 里取出 socket。

来源：2.4.0 net/socket.c，linux-old，kernel.org 上 linux-2.4.0.tar.gz。一类。存档 `A-31-v24-socket-sock-structs.txt` 第 185 行。

**2002-02-05：Viro 把 socket 从 inode 联合体里拿出来。**

> more inode->u trimming - socket_i is killed.

意思是：再削一点 inode->u：socket_i 去掉了。

来源：Alexander Viro，[PATCH] (1/2) inode trimming，2002-02-05，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=628561a603。一类。存档 `A-33-bk-viro-socket-i-killed.txt` 第 13 行。

提交说明只有这一句，没有写理由。标题是 inode trimming(削减 inode)，所以目的大概是缩小 inode 结构里的联合体 u；这是我从标题推的，不是原话。socket 和 inode 之后成对分配。2.6.0 里这对结构的定义：

> struct socket_alloc {
> struct socket socket;
> struct inode vfs_inode;
> };

意思是：socket_alloc 把 socket 和 vfs_inode 并排放在一起；SOCKET_I 和 SOCK_INODE 用 container_of 在两者之间转换。

来源：2.6.0 include/net/sock.h，linux-bk 里 Linux 2.6.0 提交，2003-12-17。一类。存档 `A-32-bk-v260-socket-sock-structs.txt` 第 52 行。

2.6.0 的 struct socket(inode 指针已经没有)：

> socket_state state;
> unsigned long flags;
> struct proto_ops *ops;
> struct fasync_struct *fasync_list;
> struct file *file;
> struct sock *sk;
> wait_queue_head_t wait;
> short type;
> unsigned char passcred;

意思是：struct socket：状态、标志、协议操作表、异步通知链表、file、sk、等待队列、类型、passcred。

来源：2.6.0 include/linux/net.h，linux-bk。一类。存档 `A-32-bk-v260-socket-sock-structs.txt` 第 6 行。

**7.0：**fd → file → socket 这一步变成 `file->private_data = sock`；sock_map_fd 先拿一个空 fd，再 sock_alloc_file，再 fd_install：

> file->private_data = sock;
> [...]
> fd_install(fd, newfile);

意思是：sock_alloc_file 把 socket 记在 file 的 private_data 里(同时 sock->file = file)；sock_map_fd 先 get_unused_fd_flags，成功就 fd_install。

来源：Linux 7.0 net/socket.c，2026-04-12，https://github.com/torvalds/linux/blob/v7.0/net/socket.c。一类。存档 `A-41-v70-net-socket-c.txt` 第 67 行。

> struct socket *sock_alloc(void)
> [...]
> sock = SOCKET_I(inode);

意思是：sock_alloc 新建一个 inode(挂在 sockfs 的超级块上)，从中取出和它并排的 socket。

来源：同上。一类。存档 `A-41-v70-net-socket-c.txt` 第 103 行。

#### 独立的 socket 系统调用

0.96a 起 Linux 所有 socket 调用走一个入口 sys_socketcall(call, args)，args 是用户空间的一块参数数组。独立的系统调用各架构不一样：

- Alpha：1.3.11(1995-07-18，kernel.org 目录页的命令输出，没存档)的 include/asm-alpha/unistd.h 已经有 `__NR_socket 97`，上一版没有(存档 `A-44-old-first-appearances.txt` 第 48 行)；理由：提交没有说明；号码 97 和 4.2BSD 的一致这一点我没有存档，不写。(Alpha 端口自己的文件头注释没有讲 socket。)
- x86-64：2002-02-12 Andi Kleen 的“x86_64 merge: arch + asm”提交里的 unistd.h 就是 `__NR_socket 41`、`__NR_accept 43`、`__NR_bind 49` 独立编号，没有 socketcall(没有存这次提交的 unistd.h，只存了 2.4.0 以前的情况；这一条我只有命令输出，没有存档，写在“没查到”里)。
- 2.4.0 时 sparc、ia64、mips 有独立的 `__NR_socket`；i386 和 ppc 只有 `__NR_socketcall`(同一存档的 asm 对照)：

> --- include/asm-i386/unistd.h in 2.4.0:
> 109:#define __NR_socketcall 102

意思是：i386 在 2.4.0 里只有 __NR_socketcall，号码 102。

来源：linux-old 里 2.4.0 的 include/asm-i386/unistd.h 命令输出，kernel.org 上 linux-2.4.0.tar.gz。一类。存档 `A-44-old-first-appearances.txt` 第 57 行。

- 32 位 x86：4.3 才加直接的 socket 系统调用。提交说明里的理由：

> On x86_64, there's no socketcall syscall; instead all of the
> socket calls are real syscalls. For 32-bit programs, we're
> stuck offering the socketcall syscall, but it would be nice to
> expose the direct calls as well. This will enable seccomp to
> filter socket calls (for new userspace only, but that's fine for
> some applications) and it will provide a tiny performance boost.

意思是：x86_64 上没有 socketcall，所有 socket 调用都是真正的系统调用。32 位程序只能继续提供 socketcall，但最好也暴露直接调用：这样 seccomp 能过滤 socket 调用(只对新的用户态程序有效，对有些应用够了)，还能带来很小的性能收益。

来源：Andy Lutomirski，x86/entry/syscalls: Wire up 32-bit direct socket calls，2015-07-14(作者日期)，2015-07-21(提交日期)，https://github.com/torvalds/linux/commit/9dea5dc921b5f4045a18c63eb92e84dc274d17eb。一类。存档 `A-53-git-x86-32-direct-socket.txt` 第 13 行。

这个提交进了 4.3(`git describe --contains` 给出 v4.3-rc1~133^2~29)，4.3 发布日期 2015-11-01(`Y-versions.tsv`)。附录线索 A5 “印象是 4.3，2015 年”：对，但只限 32 位 x86；其他架构更早(见上)。7.0 里 net/socket.c 仍保留 `SYSCALL_DEFINE2(socketcall` (`grep` 命令输出，没有单独存档)。

#### (c) struct sock 拆层

| 日期 | 版本 | 作者 | 提交 | 做了什么 | 理由(原话见下) |
|---|---|---|---|---|---|
| 1996-02-27 | 1.3.69 | 不详 | Import 1.3.69 | tcp_opt 出现，作为 protinfo 联合体里的一员 | 没有说明 |
| 1996-11-09 | 2.1.8 | 不详 | Import 2.1.8 | 三个联合体的草图 | 草图本身 |
| 2002-02-10 | 2.5.4 | David S. Miller / Arnaldo C. Melo | e210f5c42e | 去掉 net_pinfo、tp_pinfo，protinfo 变 void 指针，各协议用私有 slab | 注释里 |
| 2003-06-04 | 2.5.70 前后 | Arnaldo C. Melo | 63413da5d3 | sock_common | 减少 sock 和 tcp_tw_bucket 的数据依赖 |
| 2004-09-13 | 2.6.9-rc1 前后 | Arnaldo C. Melo | c531454e26 | 各协议 slab 通用化 | DCCP 和新协议，省 sizeof(void*)/每 sock |
| 2004-12-27 | 2.6.10 前后 | Arnaldo C. Melo | 018b2fb54b | inet_opt → inet_sock | 去掉各子类里复制粘贴的布局 |
| 2004-12-28 | 2.6.10 前后 | Arnaldo C. Melo | ef4a8922c7 | tcp_opt 并进 tcp_sock | “不需要两个结构” |
| 2005-08-09/29 | 2.6.14 | Arnaldo C. Melo | 463c84b97f24 | inet_connection_sock | DCCP 共用 |

拆之前拆之后各层多大(只给我能从源码或提交说明里直接得到的)：2002-02-10 那次提交前后 struct sock 的定义行数是 193 行和 132 行(`git show` 数的，没有存档；提交说明没有字节数)；2004-09-13 提交说明给了 slabinfo 里的对象大小(见 2.2)；提交说明和当时能查到的邮件里都没有“sizeof(struct sock) 从 X 变到 Y”的数字，没查到。

**2002-02-10 的源码注释和提交说明：**

> Split protocol specific information out from struct sock.
> Work done by Arnaldo Carvalho de Melo.

意思是：把协议专属信息从 struct sock 里拆出去。这项工作是 Arnaldo Carvalho de Melo 做的。

来源：David S. Miller，提交说明，2002-02-10，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=e210f5c42ee46545f3b34076bc4e5f9af1f9589a。一类。存档 `A-34-bk-split-sock-2002.txt` 第 11 行。

> * Arnaldo C. Melo : removed net_pinfo, tp_pinfo and made
> * protinfo be just a void pointer, as the
> * protocol specific parts were moved to
> * respective headers and ipv4/v6, etc now
> * use private slabcaches for its socks

意思是：Arnaldo C. Melo：去掉了 net_pinfo 和 tp_pinfo，protinfo 变成一个 void 指针，因为协议专属的部分已经搬到各自的头文件里，ipv4/v6 等现在为自己的 sock 用私有的 slab 缓存。

来源：sock.h 里这次提交加的注释，同上。一类。存档 `A-34-bk-split-sock-2002.txt` 第 28 行。

拆完后 TCP 的布局是 struct tcp_sock 里依次放 sock、IPv6 指针、inet_opt、tcp_opt，头上有一句警告 WARNING: don't change the layout of the members in tcp_sock(存档 `A-34-bk-split-sock-2002.txt` 第 54 行)。

**2003-06-04 sock_common 的提交说明：**

> With this the data dependency is reduced to just making sure that the first
> member of both struct sock and struct tcp_tw_bucket are a struct sock_common.
> Also makes it easier to grep for struct sock and struct tcp_tw_bucket usage in
> the tree as all the members in those structs are prefixed, respectively, with

意思是：这样数据依赖就缩到只要保证 struct sock 和 struct tcp_tw_bucket 的第一个成员都是 struct sock_common；而且更好 grep，因为两个结构的成员分别带 sk_ 和 tw_ 前缀，和 struct inode(i_)、struct block_device(bd_)一样。

来源：Arnaldo Carvalho de Melo，o net: create struct sock_common and use in struct sock & tcp_tw_bucket，2003-06-04，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=63413da5d31d99ba8d89cf9d9ff997f93b49443d。一类。存档 `A-35-bk-sock-common.txt` 第 13 行。

sk_prot 这个名字就是这次加前缀时有的：2.6.0 的 struct sock 里是普通成员 `struct proto *sk_prot;`(存档 `A-32-bk-v260-socket-sock-structs.txt` 第 41 行)，7.0 里是 __sk_common.skc_prot 的别名(存档 `A-42-v70-sock-h.txt` 第 20 行)。此前叫 prot(0.98 到 2.4.0)。

**2004-12-27 / 28：**

> With this we can remove all the cut'n'pasted layouts in all inet_sock
> derived classes, such as tcp_sock, udp_sock, sctp_sock, etc.

意思是：这样可以去掉所有 inet_sock 派生类(tcp_sock、udp_sock、sctp_sock 等)里复制粘贴的布局。

来源：Arnaldo Carvalho de Melo，[INET] move inet_sock into inet_opt and rename it to inet_sock，2004-12-27，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=018b2fb54b77b14ed667844fded529f371de7f81。一类。存档 `A-37-bk-inet-sock.txt` 第 13 行。

> No need for two structs, follow the new inet_sock layout
> style.

意思是：不需要两个结构，照新的 inet_sock 布局风格来。

来源：Arnaldo Carvalho de Melo，[TCP] merge tcp_sock with tcp_opt，2004-12-28，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=ef4a8922c78eecaad68d507d084de81c82db1d2b。一类。存档 `A-38-bk-tcp-sock-merge.txt` 第 13 行。

**2005-08：**inet_connection_sock 的提交说明见 2.2。这次提交新建了 include/net/inet_connection_sock.h(存档 `A-39-git-inet-connection-sock.txt` 第 28 行)。DCCP 初版在同一天写成，提交说明只说开发在一个 subversion 仓库里做(存档 `A-40-git-dccp-initial.txt` 第 13 行)，没有写别的理由。

**7.0 里的嵌套关系**(每层第一个成员就是上一层，所以同一块内存可以按不同层的类型去读)：

> struct inet_sock {
> /* sk and pinet6 has to be the first two members of inet_sock */
> struct sock sk;
> [...]
> struct inet_connection_sock {
> /* inet_sock has to be the first member! */
> struct inet_sock icsk_inet;
> [...]
> struct tcp_sock {
> [...]
> /* inet_connection_sock has to be the first member of tcp_sock */
> struct inet_connection_sock inet_conn;

意思是：inet_sock 的第一个成员是 struct sock sk(而且 sk 和 pinet6 必须是前两个成员)；inet_connection_sock 的第一个成员是 struct inet_sock icsk_inet；tcp_sock 的第一个成员是 struct inet_connection_sock inet_conn。

来源：Linux 7.0 include/net/inet_sock.h、include/net/inet_connection_sock.h、include/linux/tcp.h，https://github.com/torvalds/linux/blob/v7.0/include/net/inet_connection_sock.h 等。一类。存档 `A-43-v70-sock-nesting.txt` 第 7 行。

于是 7.0 里从里到外是：sock_common ⊂ sock ⊂ inet_sock ⊂ inet_connection_sock ⊂ tcp_sock。sock_common 的注释说它是 sock 和 inet_timewait_sock 共用的头(存档 `A-42-v70-sock-h.txt` 第 5 行)。

### 2.4 当时放弃了哪些做法

结论：两条找到了。(1)AT&T 的 STREAMS / TLI：Linux 没走，Linux 这边当事人 Alan Cox 的原话是性能和技术上的缺陷，Linus 自己的表态没有直接找到；(2)BSD 那种三个对象(socket / inpcb / tcpcb)：Linux 把后两个合成一个 sock，我没有找到谁讨论过这个选择。

**STREAMS 是什么、哪年。**线索说 AT&T 的 STREAMS / TLI 在 SVR3(1986 到 1987)。我没有存下 STREAMS 的一类原始资料。Ritchie 的论文《A Stream Input-Output System》(AT&T Bell Laboratories Technical Journal，1984 年 10 月)我只试着抓过，抓到的是另一篇 Ritchie 的论文，没有存。下面 Alan Cox 的邮件里转引了 Ritchie 对 STREAMS 被怎么用的评价(1996 年那封)。

STREAMS / TLI 进 System V(附录线索说 SVR3，1986 到 1987)的年份：没有找到一类或二类的凭据，不写(维基百科抓取被拒，Ritchie 论文的存档没抓到)。

**Linux 为什么没走：**

0.96a 的注释说明最早作者原本打算把 socket 重写成 streams(上面引过)。后来没做，但我没有找到他为什么放弃。

1996-06 Alan Cox 回复一位想要 STREAMS 的人，引了 Van Jacobson 的话：

> All the people who I count as networking experts say streams are much too
> [...]
> "I agree with your conclusion that STREAMS stink. Anyone who's

意思是：Alan Cox 说他认为的网络专家都说 streams 慢得多，并引了 Van Jacobson 给 Mike Neumann 的话：我同意你的结论，STREAMS 很糟，凡是测过代码的人都得出同样结论。

来源：Alan Cox，Re: 2.2.0 wishlist，linux-kernel 邮件，1996-06-20，https://lkml.rescloud.iu.edu/9606.2/0309.html。一类(Alan Cox 本人的邮件；Jacobson 的话是他转引的，二手)。存档 `A-51-lkml-9606-wishlist-0309.txt` 第 45 行。

1997-05 有人问为什么 STREAMS 没进主线，Alan Cox 的回答，以及他转述的 Linus 态度：

> > be integrated into the base system? I seem to remember Linus objecting
> [...]
> Not really. People might use it by mistake.
> [...]
> There are very very few uses where streams makes sense. The GPL'd streams

意思是：提问的人说记得 Linus 反对过，但想不起为什么(这是提问者的话，被 Alan 引用)。Alan 回答：不会，别人可能会误用；很少有用得上 streams 的地方。

来源：Alan Cox，Re: What do you think of STREAMS?，1997-05-12，https://lkml.iu.edu/hypermail/linux/kernel/9705.1/0426.html。一类。存档 `A-47-lkml-9705-streams-0426.txt` 第 17 行。

1998-06 Alan Cox 解释 streams 和 TLI 的区别：

> Streams are technical very flawed and not a good thing to put in
> [...]
> Alexey Kuznetsov wrote a complete TLI emulation over sockets layer
> for Linux. Entirely in user space. Its free, it exists it addresses

意思是：Streams 在技术上有严重缺陷，不适合放进内核。TLI 是大多数人实际用的接口；Alexey Kuznetsov 写了一个完整的、全在用户空间的、基于 socket 的 TLI 模拟。

来源：Alan Cox，Streams and Linux，1998-06-29，https://lkml.indiana.edu/hypermail/linux/kernel/9806.3/0997.html。一类。存档 `A-52-lkml-9806-streams-and-linux.txt` 第 36 行。

Linus 自己关于 STREAMS 的话：我搜了 linux-kernel 1996 到 1998 的几个 STREAMS 讨论串，没有找到他本人的帖子；只有 Alan Cox 1997 年的转述(上面)。另外 2.2.0 的 struct socket 里留着一个 `tli` 字段(存档 `A-25-v22-socket-sock-structs.txt` 第 19 行)，2.4.0 里没有了。

**BSD 的三个对象：**见 2.1。Linux 0.98 一开始就把 inpcb 和 tcpcb 的角色并进 struct sock(`Y-lineage.md` 的结论是栈是 Ross Biro 从零写的，没有搬 BSD 的代码)：

> The stack is original, so stop doing down the work of Ross Biro and Don
> Becker. It was done _from scratch_. At the time it looked like *BSD was going
> to be killed by the AT&T lawsuit and we already knew the licenses were

意思是：栈是原创的，是从零写的；当时看上去 BSD 要被 AT&T 官司打死，而且已经知道许可证不兼容。

来源：Alan Cox，Re: [offtopic] funny BSD people，1999-08-15，https://lkml.iu.edu/hypermail/linux/kernel/9908.2/0147.html。一类(事后七年的回忆；这个存档是 Y 部分存的)。存档 `Y-10-lkml-9908-bsd.txt` 第 26 行。

### 2.5 留下什么遗憾

结论：能找到凭据的遗憾有两个。

1. struct sock 肥了十年：Ross Biro 1992 年自己写“需要清理”，到 2.0 还留着，2.4.0 里 sock 还带 tp_pinfo 联合体(其中有 tcp_opt、raw_opt、spx_opt……)，到 2002-02 才开始拆。2.4.0 的联合体：

> struct tcp_opt af_tcp;
> [...]
> } tp_pinfo;

意思是：2.4.0 的 struct sock 里仍然有 tp_pinfo 联合体，TCP 的 tcp_opt 是其中一员。

来源：2.4.0 include/net/sock.h，linux-old。一类。存档 `A-31-v24-socket-sock-structs.txt` 第 42 行。

2. 为什么是两个对象的问题到现在没有找到当事人的解释(见 2.6)。

### 2.6 “为什么是两个对象”——没有找到解释，下面只列事实

**没有找到**源码注释、提交说明或当事人邮件里有人解释“为什么 struct socket 和 struct sock 不合成一个”。7.0 的 kernel-doc 只是描述两个结构各自是什么，不是解释原因：

> * @sk: internal networking protocol agnostic socket representation

意思是：struct socket 的 sk 字段：和具体网络协议无关的内部 socket 表示。

来源：Linux 7.0 include/linux/net.h。一类。存档 `A-41-v70-net-socket-c.txt` 第 13 行。

可以从各版源码里直接看到的事实(不下结论)：

- 0.96a：只有 struct socket(在 net/socket.c 和 kern_sock.h 里，AF_UNIX 的 unix.c 用)，没有 struct sock；`data` 是协议私有数据的不透明指针。
- 0.98：INET 协议带来 struct sock(net/tcp/sock.h，Ross Biro 版权)，通过 `sock->data` 挂在 socket 上；struct sock 里有 prot 指针和等待队列指针。socket 里有 ops(协议族操作表)，sock 里有 prot(协议函数表)，两张表同时存在，两层都做分发。
- 同一时期 AF_UNIX 没有 struct sock，用自己的 unix_proto_data(我读过 0.96a 的 net/unix.c，没有存档，不引)。
- 2.1.8 的草图把 netrom、ax_25、ipx 等协议的专属数据也放进 struct sock 的联合体里(A-30)。
- BSD(4.2BSD)：三个对象；socket 在 so_pcb 里放协议私有数据；inpcb 有 inp_socket 指回 socket，tcpcb 通过 inp_ppcb 被 inpcb 指着(A-09、A-10)。
- 创建的先后：socket 先于 sock 出现(0.96a 对 0.98)；sk->socket 反向指针 0.99.13k 才加；sock->sk 取代 sock->data 在 2.1.15。

## 3 外面的源头

**接口。**socket / bind / listen / accept / connect 是 4.2BSD 的接口。文档作者 Samuel J. Leffler、Robert S. Fabry、William N. Joy(伯克利 CSRG)，实现说明 Revised July, 1983；两份文档 troff 源码在 dspinellis/unix-history-repo 的 BSD-4_2 标签里。

**为什么这样设计(原文)：**

> UNIX has previously been very weak in the area of interprocess
> communication. Prior to the 4.2BSD facilities, the only
> standard mechanism which allowed two processes to communicate were
> pipes (the mpx files which were part of Version 7 were
> experimental). Unfortunately, pipes are very restrictive

意思是：UNIX 过去在进程间通信上很弱。4.2BSD 之前唯一的标准机制是管道(V7 里的 mpx 文件是实验性的)；管道要求通信双方有共同祖先，而且它的语义几乎没法在分布式环境里维持。

来源：Leffler、Fabry、Joy，A 4.2BSD Interprocess Communication Primer，https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/doc/ipc/1.t。一类。存档 `A-02-bsd42-ipc-primer-intro.txt` 第 32 行。

listen 的 backlog 上限 5 的原文，以及队列满时忽略报文而不是拒绝的理由，在 存档 `A-03-bsd42-ipc-primer-basics.txt` 第 271 行 附近，这两条属于 E、F 部分。管道在 4.2BSD 里是一对连接好的 UNIX 域流 socket，原文在 存档 `A-03-bsd42-ipc-primer-basics.txt` 第 64 行。

内部结构的来源，原文致谢：

> The internal structure of the system is patterned
> after the Xerox PUP architecture [Boggs79], while in certain
> [...]
> ideas related to protocol modularity, memory management, and network
> interfaces are based on Rob Gurwitz's TCP/IP implementation for the
> 4.1BSD version of UNIX on the VAX [Gurwitz81].

意思是：内部结构仿照 Xerox PUP 体系；协议模块化、内存管理、网络接口方面的很多想法来自 Rob Gurwitz 给 VAX 上 4.1BSD 写的 TCP/IP 实现。

来源：Leffler、Joy、Fabry，4.2BSD Networking Implementation Notes 致谢一节，https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/doc/net/f.t。一类。存档 `A-54-bsd42-netimpl-acknowledgements.txt` 第 10 行。

附录线索 A1 “BBN 的 Rob Gurwitz 之前给 VAX Unix 写过一版 TCP/IP，伯克利在它基础上改”：致谢里只说想法(ideas)来自 Gurwitz 的实现，没有说代码在它基础上改；参考文献里 Gurwitz81 是 IEN 168，1981 年 1 月，题为 VAX-UNIX Networking Support Project - Implementation Description(`A-54` 第 29 行附近)。他在 BBN，这一点文档里没写，我没有查。

**STREAMS / TLI(另一条路)：**见 2.4。

## 4 线索核对

| 线索编号 | 线索说的 | 结果 | 凭据 |
|---|---|---|---|
| A1 | 接口出自 4.2BSD(1983)；文档有 Leffler、Joy、Fabry 的 Implementation Notes 和 IPC Primer；BBN 的 Gurwitz 之前给 VAX Unix 写过 TCP/IP，伯克利在它基础上改 | 前半对：Implementation Notes 是 Revised July, 1983，作者 Leffler、Joy、Fabry；Primer 作者 Leffler、Fabry、Joy，没有日期(DRAFT)。后半部分改：致谢说“想法来自”Gurwitz 的 4.1BSD 实现；说“在它基础上改”代码，没有找到凭据；说他在 BBN，没有存档 | 存档 `A-04-bsd42-netimpl-title.txt` 第 9 行；存档 `A-54-bsd42-netimpl-acknowledgements.txt` 第 19 行 |
| A2 | 另一条路是 AT&T 的 STREAMS / TLI(SVR3，1986 到 1987)，Linux 没走 | 年份没查到(没有存下一类或二类凭据)；Linux 没走：对，Alan Cox 的邮件说它技术上有缺陷，Linus 本人的话没找到 | 存档 `A-52-lkml-9806-streams-and-linux.txt` 第 36 行 |
| A3 | net/socket.c 最早的文件头写着 Orest Zborowski；INET 部分是 Ross Biro | 不对，要分开说：0.96a 的 net/socket.c 没有文件头署名(从 `#include` 直接开始)；0.99.10 的文件头 Authors 才有 Orest Zborowski、Ross Biro、Fred N. van Kempen；INET 的 net/tcp/sock.h 是 Ross Biro 的(0.98) | 存档 `A-16-v096a-socket-c.txt` 第 11 行；存档 `Y-50-v09910-socket-head.txt` 第 10 行；存档 `A-18-v098-tcp-sock-h.txt` 第 9 行 |
| A4 | BSD 是三个对象(socket、inpcb、tcpcb)，Linux 是两个 | 对：BSD 三个对象见 A-09、A-10、A-11、A-14；Linux 0.98 起 socket + sock 两个，sock 里同时放 IP 层和 TCP 层的字段 | 存档 `A-14-bsd42-tcp-usrreq-c.txt` 第 318 行；存档 `A-18-v098-tcp-sock-h.txt` 第 9 行 |
| A5 | i386 上所有 socket 调用最早走 sys_socketcall，独立的系统调用很晚才加(印象是 4.3，2015 年) | 对，限于 32 位 x86：sys_socketcall 0.96a 就有，直接的 socket 系统调用 Andy Lutomirski 2015-07-14 写成、进 4.3；Alpha 1.3.11、x86-64 2002-02 等更早就有独立号码 | 存档 `A-44-old-first-appearances.txt` 第 7 行；存档 `A-53-git-x86-32-direct-socket.txt` 第 11 行 |
| A6 | sockfs 是 2.3 到 2.4 时期加的 | 对：2.4.0-test3pre3(2000-06-24 到 2000-07-10 之间)；2.3.99pre7-2 里只有一句注释提到 sockfs | 存档 `A-28-v24-test3pre3-sockfs.txt` 第 53 行；存档 `A-44-old-first-appearances.txt` 第 14 行 |
| A7 | struct sock 的拆分是 Arnaldo 2004 到 2005 年做的，起因是要加 DCCP | 半对：拆分的第一步是 2002-02-10 David Miller 提交(说明写“Work done by Arnaldo Carvalho de Melo”)；sock_common 2003-06；2004-09、2005-08 两次提交说明里明说为 DCCP | 存档 `A-34-bk-split-sock-2002.txt` 第 11 行；存档 `A-36-bk-slab-per-proto.txt` 第 16 行；存档 `A-39-git-inet-connection-sock.txt` 第 15 行 |

## 5 回填前面文章的待核项

附录没有点名让 A 回填。第三篇 §2.1 的三个对象大小(file 192、socket 832 含 inode、sock 2432)我没有核对(是 7.0 上的实测，不是历史材料)。

## 6 没查到的

- 0.96a net/socket.c 是谁写的、写于哪天：文件无署名；0.96a 的日期只有提交标题 “May 22, 1992 ??”。
- sockfs(2.4.0-test3pre3)、sock_map_fd(2.3.15pre3)、socket 嵌进 inode(1.1.81)、kmalloc 链表(1.1.79)、sk->socket(0.99.13k)、sock->sk 取代 data(2.1.15)这些改动的作者和理由：linux-old 的提交只有 Import 标题，当时邮件(1995 年 6 月以前没有 lkml 存档)没有找到。
- “为什么是两个对象”：没有找到当事人的解释；2010 年 netdev 上有人问为什么不照 BSD 的抽象做(openwall 存档)，页面里没有回答，没存档。
- Linus 本人关于 STREAMS 的话；SVR3 的 STREAMS / TLI 发布年份(一类/二类凭据)；Wikipedia 因为机器人限制没有存下来。
- struct sock 拆层前后各层的 sizeof：提交说明、能找到的邮件里都没有；只有 2004-09-13 的 slabinfo(tcp_sock 1024、udp_sock 512、raw_sock 480、unix_sock 384)。
- x86-64 的 `__NR_socket 41`：我只在命令里看到了 2002-02-12 的 x86_64 merge 提交里的 unistd.h，没存档，不当凭据。Alpha 号码 97 和 4.2BSD 一致的说法没查。
- Alpha 加独立 socket 系统调用的理由、做的人：提交只有 Import 标题。
- 7.0 的 sock_release 里 `sock->sk = NULL` 的细节没有存档。

## 7 和常见说法不一样的

- `linux-old` 的第一个含 sys_socketcall 的提交按 -S 排序是 “Linux-0.96-pre (April 21, 1992)”，但那个提交的文件树是空的(只是补丁导入)，真正含 net/socket.c 的第一个完整版本是 0.96a。
- 版本表补充(Y-versions.tsv 里没有)：1.1.81 = 1995-01-13，1.1.80 = 1995-01-12(kernel.org 目录页压缩包日期，`A-` 里没存目录页，来自命令输出，不当凭据)；1.3.11 = 1995-07-18；1.3.69 = 1996-02-27(`Y-48-kernelorg-dir-v13.txt` 第 341 行)；2.1.15 = 1996-12-12、2.1.22 = 1997-01-23(`Y-49-kernelorg-dir-v21.txt` 第 74、102 行)；2.3.15 = 1999-08-25；2.4.0-test2 = 2000-06-24、test3 = 2000-07-10。
- 常见说法“sockfs 在 2.3.99 加”：2.3.99pre7-2 只有一句注释，文件系统本身是 2.4.0-test3pre3。
- “struct sock 拆层是 2004 到 2005 年的事”：第一刀在 2002-02(2.5.4)。
- 2005-08 的 inet_connection_sock 提交，作者日期 2005-08-09，提交日期 2005-08-29，进的是 2.6.14(2005-10-27)。
- struct socket 在 inode 里的时间：很多资料说 socket 一直在 inode 里；实际是 0.96a 到 1.1.80 在内核静态数组或链表里，1.1.81(1995-01)才嵌进 inode，2002-02 又拆出来变成 socket_alloc。

## 8 给别的零件的线索

- E / F(backlog、握手队列)：4.2BSD IPC Primer 里 listen backlog 上限 5 的原文和“队列满时忽略报文而不是拒绝”的理由(存档 A-03)。
- B(查找)：struct sock 的 sock_common 头里放 daddr/rcv_saddr/hash/dport/num(7.0 sock_common，存档 A-42)；0.99.13k 之前没有 sk->socket。
- J / I：2.2.0 sock_init_data 里设 rcvbuf/sndbuf 默认值 sysctl_rmem_default / sysctl_wmem_default(A-26)。
- L：struct sock 的 per-protocol slab 是 2002-02-10 提交、2004-09-13 通用化(A-34、A-36)。

## 9 存档清单

| 存档文件名 | 网址 | 是什么 | 一类/二类/三类 |
|---|---|---|---|
| `A-01-bsd42-ipc-primer-title.txt` | https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/doc/ipc/0.t | 4.2BSD IPC Primer 标题页(作者) | 一类 |
| `A-02-bsd42-ipc-primer-intro.txt` | https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/doc/ipc/1.t | 4.2BSD IPC Primer 第 1 节 引言 | 一类 |
| `A-03-bsd42-ipc-primer-basics.txt` | https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/doc/ipc/2.t | 4.2BSD IPC Primer 第 2 节 基础(socket/bind/listen/accept) | 一类 |
| `A-04-bsd42-netimpl-title.txt` | https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/doc/net/0.t | 4.2BSD Networking Implementation Notes 标题页(Revised July, 1983) | 一类 |
| `A-09-bsd42-socketvar-h.txt` | https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/src/sys/h/socketvar.h | 4.2BSD socketvar.h | 一类 |
| `A-10-bsd42-in-pcb-h.txt` | https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/src/sys/netinet/in_pcb.h | 4.2BSD in_pcb.h | 一类 |
| `A-11-bsd42-tcp-var-h.txt` | https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/src/sys/netinet/tcp_var.h | 4.2BSD tcp_var.h | 一类 |
| `A-12-bsd42-uipc-syscalls-c.txt` | https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/src/sys/sys/uipc_syscalls.c | 4.2BSD uipc_syscalls.c | 一类 |
| `A-13-bsd42-uipc-socket-c.txt` | https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/src/sys/sys/uipc_socket.c | 4.2BSD uipc_socket.c | 一类 |
| `A-14-bsd42-tcp-usrreq-c.txt` | https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/src/sys/netinet/tcp_usrreq.c | 4.2BSD tcp_usrreq.c | 一类 |
| `A-15-v096a-kern-sock-h.txt` | https://cdn.kernel.org/pub/linux/kernel/Historic/old-versions/linux-0.96a.tar.gz#net/kern_sock.h | 0.96a net/kern_sock.h | 一类 |
| `A-16-v096a-socket-c.txt` | https://cdn.kernel.org/pub/linux/kernel/Historic/old-versions/linux-0.96a.tar.gz#net/socket.c | 0.96a net/socket.c 片段 | 一类 |
| `A-17-v098-kern-sock-h.txt` | https://cdn.kernel.org/pub/linux/kernel/Historic/v0.98/linux-0.98.tar.gz#net/kern_sock.h | 0.98 net/kern_sock.h 片段 | 一类 |
| `A-18-v098-tcp-sock-h.txt` | https://cdn.kernel.org/pub/linux/kernel/Historic/v0.98/linux-0.98.tar.gz#net/tcp/sock.h | 0.98 net/tcp/sock.h(struct sock) | 一类 |
| `A-19-v098-tcp-sock-c.txt` | https://cdn.kernel.org/pub/linux/kernel/Historic/v0.98/linux-0.98.tar.gz#net/tcp/sock.c | 0.98 net/tcp/sock.c(ip_proto_create) | 一类 |
| `A-20-v09913k-sk-socket-backptr.txt` | https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=1378a434dd1f719f5100aa6c5f923fbc085c680b | 0.99.13k net/inet/sock.h + sock.c(sk->socket) | 一类 |
| `A-21-v10-net-h-socket-c.txt` | https://cdn.kernel.org/pub/linux/kernel/v1.0/linux-1.0.tar.gz#include/linux/net.h+net/socket.c | 1.0 include/linux/net.h + net/socket.c | 一类 |
| `A-22-v1181-socket-in-inode.txt` | https://cdn.kernel.org/pub/linux/kernel/v1.1/linux-1.1.81.tar.gz#include/linux/net.h+include/linux/fs.h+net/socket.c | 1.1.81 net.h/fs.h/socket.c(socket 嵌进 inode) | 一类 |
| `A-23-v1180-socket-c-kmalloc-pool.txt` | https://cdn.kernel.org/pub/linux/kernel/v1.1/linux-1.1.80.tar.gz#net/socket.c | 1.1.80 net/socket.c(kmalloc 链表) | 一类 |
| `A-24-v20-socket-sock-structs.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.0/linux-2.0.tar.gz#include/linux/net.h+include/net/sock.h+net/socket.c | 2.0 net.h + sock.h + socket.c | 一类 |
| `A-25-v22-socket-sock-structs.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.2/linux-2.2.0.tar.gz#include/linux/net.h+include/net/sock.h+net/socket.c | 2.2.0 net.h + sock.h + socket.c | 一类 |
| `A-26-v22-sock-init-data.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.2/linux-2.2.0.tar.gz#net/ipv4/af_inet.c+net/core/sock.c | 2.2.0 af_inet.c + core/sock.c(sock_init_data) | 一类 |
| `A-27-v23-15pre3-sock-map-fd.txt` | https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=bcbdb6214148476cb4940f249dec91ed842b5758 | 2.3.15pre3 net/socket.c(sock_map_fd) | 一类 |
| `A-28-v24-test3pre3-sockfs.txt` | https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=f2f05bd04ada6b887f388505b758c9fef73caa72 | 2.4.0-test3pre3 net/socket.c(sockfs) | 一类 |
| `A-29-v1369-tcp-opt-first.txt` | https://cdn.kernel.org/pub/linux/kernel/v1.3/linux-1.3.69.tar.gz#include/net/sock.h | 1.3.69 include/net/sock.h(tcp_opt 第一次出现) | 一类 |
| `A-30-v218-sock-layer-plan.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.8.tar.gz#include/net/sock.h | 2.1.8 include/net/sock.h(分层计划注释) | 一类 |
| `A-31-v24-socket-sock-structs.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.4/linux-2.4.0.tar.gz#include/linux/net.h+include/net/sock.h+include/linux/fs.h+net/socket.c | 2.4.0 net.h + sock.h + fs.h + socket.c | 一类 |
| `A-32-bk-v260-socket-sock-structs.txt` | https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=67e9bb60cdf60c3ead23020c96090e722895f47a | 2.6.0 net.h + sock.h + tcp.h + socket.c(linux-bk) | 一类 |
| `A-33-bk-viro-socket-i-killed.txt` | https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=628561a60392ef1e0887fa1b2157004490497126 | Viro 2002-02-05 inode trimming 提交 | 一类 |
| `A-34-bk-split-sock-2002.txt` | https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=e210f5c42ee46545f3b34076bc4e5f9af1f9589a | David Miller/Arnaldo 2002-02-10 拆 struct sock 提交 + 源码 | 一类 |
| `A-35-bk-sock-common.txt` | https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=63413da5d31d99ba8d89cf9d9ff997f93b49443d | 2003-06-04 sock_common 提交 | 一类 |
| `A-36-bk-slab-per-proto.txt` | https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=c531454e26c39d77c721ee59d04bbe1dc0cca119 | 2004-09-13 per protocol slab 提交 | 一类 |
| `A-37-bk-inet-sock.txt` | https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=018b2fb54b77b14ed667844fded529f371de7f81 | 2004-12-27 inet_sock 提交 | 一类 |
| `A-38-bk-tcp-sock-merge.txt` | https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=ef4a8922c78eecaad68d507d084de81c82db1d2b | 2004-12-28 tcp_sock 并 tcp_opt 提交 | 一类 |
| `A-39-git-inet-connection-sock.txt` | https://github.com/torvalds/linux/commit/463c84b97f24010a67cd871746d6a7e4c925a5f9 | 2005-08 inet_connection_sock 提交 | 一类 |
| `A-40-git-dccp-initial.txt` | https://github.com/torvalds/linux/commit/7c657876b63cb1d8a2ec06f8fc6c37bb8412e66c | 2005-08 DCCP 初版提交 | 一类 |
| `A-41-v70-net-socket-c.txt` | https://github.com/torvalds/linux/blob/v7.0/include/linux/net.h+net/socket.c | 7.0 net.h + net/socket.c | 一类 |
| `A-42-v70-sock-h.txt` | https://github.com/torvalds/linux/blob/v7.0/include/net/sock.h+net/core/sock.c | 7.0 sock.h + core/sock.c | 一类 |
| `A-43-v70-sock-nesting.txt` | https://github.com/torvalds/linux/blob/v7.0/include/net/inet_sock.h+include/net/inet_connection_sock.h+include/linux/tcp.h | 7.0 inet_sock / inet_connection_sock / tcp_sock 开头 | 一类 |
| `A-44-old-first-appearances.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.4/linux-2.4.0.tar.gz# | linux-old 命令输出：名字最早出现的版本、各架构 unistd | 一类(命令输出) |
| `A-47-lkml-9705-streams-0426.txt` | https://lkml.iu.edu/hypermail/linux/kernel/9705.1/0426.html | Alan Cox 1997-05-12 What do you think of STREAMS? | 一类 |
| `A-51-lkml-9606-wishlist-0309.txt` | https://lkml.rescloud.iu.edu/9606.2/0309.html | Alan Cox 1996-06-20 Re: 2.2.0 wishlist | 一类 |
| `A-52-lkml-9806-streams-and-linux.txt` | https://lkml.indiana.edu/hypermail/linux/kernel/9806.3/0997.html | Alan Cox 1998-06-29 Streams and Linux | 一类 |
| `A-53-git-x86-32-direct-socket.txt` | https://github.com/torvalds/linux/commit/9dea5dc921b5f4045a18c63eb92e84dc274d17eb | 2015 x86-32 直接 socket 系统调用提交 | 一类 |
| `A-54-bsd42-netimpl-acknowledgements.txt` | https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/doc/net/f.t | 4.2BSD Networking Implementation Notes 致谢和参考文献 | 一类 |
