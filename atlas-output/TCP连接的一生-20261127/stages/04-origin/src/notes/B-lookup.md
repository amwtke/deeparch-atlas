# 零件 B：包怎么找到连接记录(查找表) 的来历（调研记录）

范围：收到一个包，凭"对方地址、对方端口、本机地址、本机端口"四个数找到那条连接的记录。三个内核历史仓库在下面叫 `linux-old`、`linux-bk`、`linux-git`。每个存档里的内核代码行号，都是存档文件里的行号。

先说结论(都在下面有凭据)：
- 1992 到 1997 年(0.98 到 2.0)，Linux 只按"本地端口"一个数找格子，表只有 64 个(0.98、1.0)或 256 个(2.0)格子，格子里的链表挨个比四个数。1995 年(1.3.0)起前面加了一格"上一次命中"的缓存。
- 1997 年 3 月(2.1.28)，David S. Miller 重写：已建立连接单独一张表、按四个数异或后取低位找格子；正在 listen 的记录另放一张只按本地端口找的小表；本地端口占用另放一张。表大小从 128 起步，1998 年 3 月(2.1.90pre1)到 512，1999 年 5 月到 6 月(2.3.4)起按内存大小在开机时定。
- 查表要不要加锁：2.0 以前查表本身不加锁；2.1.28 到 2.2 靠"这段代码只在网络下半部(NET_BH)里跑"这个约定，不加锁；1999 年 8 月(2.3.15pre3)起每个格子一把读写锁；2008 年 11 月(2.6.29)Eric Dumazet 改成 RCU，查表本身不再加锁。
- 散列函数：2.1.28 起一直是"四个数异或"，2.3.15pre3 起再折叠两次；2007 年 3 月(2.6.22)改成 jhash 加开机随机数；2013 年(3.9)IPv6 单独加强。v7.0 仍是 jhash_3words，没有换成 siphash(siphash 只用在初始序号和 syncookie 上)。

## 1 时间表

| 时间 | 内核版本 | 谁 | 改了什么 | 凭据 |
|---|---|---|---|---|
| 1988 | 4.3BSD-Tahoe | BSD | 链表挨个比 `in_pcblookup`，没有缓存 | `B-25-bsd43tahoe-in-pcblookup.txt` |
| 1990 | 4.3BSD-Reno | BSD | 加 `tcp_last_inpcb` 一格缓存 | `B-26-bsd43reno-tcp-last-inpcb.txt` |
| 1992 春 | (论文) | McKenney、Dove | 讲 BSD 的链表加一格缓存对大量连接很慢，提出按散列分链 | `B-27-mckenney-dove-1992.txt` |
| 1992-09-29 | 0.98 | Ross Biro(文件头署名) | `get_sock()`，按本地端口分 64 格 | `B-01-v098-get-sock.txt` |
| 1994-03-13 | 1.0 | 同上 | 同样的 `get_sock()`，仍 64 格 | `B-02-v10-get-sock.txt`、`B-35-kernel-org-tarball-dates.txt` |
| 1995-06 | 1.3.0 | Alan Cox | 加"上一次命中"缓存 | `B-04-v130-last-hit-cache.txt` |
| 1996-06-09 | 2.0 | 多人 | 仍 `get_sock()`，格子 256，缓存还在 | `B-03-v20-get-sock.txt` |
| 1997-03-03 | 2.1.28 | David S. Miller | 新查找结构：已建立表 128 格、监听表 16 格、绑定表 64 格 | `B-05-v2128-tcp-hash.txt`、`B-33-lkml-9703-sockhash-5th.txt` |
| 1998-03(2.1.89 与 2.1.90 之间) | 2.1.90pre1 | Miller 等(Linus 说"Davem 找到并修好了 TCP 性能问题") | 已建立表 512 格(一半给 TIME_WAIT)、监听表 32 格、加 32 项"第一级缓存" | `B-06-v2190pre-rhash-cache.txt` |
| 1999-01-26 | 2.2.0 | 同上 | 同 2.1.90pre1 | `B-07-v22-tcp-lookup.txt` |
| 1999-05/06 | 2.3.4 | (Linus 说"新的可扩展网络代码") | 已建立表大小改成开机时按内存算 | `B-08-v234-dynamic-ehash.txt` |
| 1999-08(2.3.15 发布于 08-25，pre3 日期未定) | 2.3.15pre3 | 未署名(导入快照) | 每格一把读写锁；一级缓存删掉；折叠两次 | `B-09-v2315pre-bucket-lock.txt` |
| 2001-01-04 | 2.4.0 | 同上 | `__tcp_v4_lookup_established`，`tcp_hashinfo` | `B-10-v24-tcp-lookup.txt` |
| 2003-05-02 | 2.5.69 | David S. Miller | 路由缓存、conntrack、TCP 半连接表改用 jhash + 随机数(已建立表那时没改) | `B-24-bk-2003-2005-hash-commits.txt` |
| 2003-06-16 | 2.5.72 | Arnaldo Carvalho de Melo | 各表的链改成 hlist | 同上 |
| 2004-02-18 | 约 2.6.3 | Ken Chen、Andrew Morton | 加 `thash_entries=` 启动参数，限制已建立表大小 | 同上 |
| 2005-03-01 | 2.6.11 | - | 取证版本，见 2.3 | `B-11-v2611-tcp-lookup.txt` |
| 2005-08-09 | 2.6.14-rc1 | Arnaldo Carvalho de Melo | 抽成通用的 `inet_hashinfo`，给 DCCP 共用 | `B-22-git-inet-hashtables-generalise.txt` |
| 2005-10-03 | 2.6.14-rc4 | Eric Dumazet | 链里每个 sock 存完整散列值，先比散列值 | `B-16-git-ehash-layout-locks.txt` |
| 2007-02-08 | 2.6.21-rc1 | Eric Dumazet | TIME_WAIT 链和主链放同一个格子 | 同上 |
| 2007-03-23 | 2.6.22-rc1 | David S. Miller | 已建立表改用 jhash + 随机数 | `B-15-git-ehash-hash-function.txt` |
| 2007-11-07 | 2.6.24-rc3 | Eric Dumazet | 去掉每格一把锁，改成一小组锁 | `B-16-git-ehash-layout-locks.txt` |
| 2008-03-04 | 2.6.25-rc4 | David S. Miller | 改进 IPv4 散列，防止地址相互抵消 | `B-15-git-ehash-hash-function.txt` |
| 2008-10-29 | 2.6.29-rc1 | Eric Dumazet | UDP 单播查找改 RCU(先做) | `B-17-git-rcu-lookup.txt` |
| 2008-11-16 | 2.6.29-rc1 | Eric Dumazet | TCP/DCCP 已建立表改 RCU | 同上 |
| 2008-11-20 | 2.6.29-rc1 | Eric Dumazet | 已建立表的读写锁换成自旋锁 | 同上 |
| 2008-11-23 | 2.6.29-rc1 | Eric Dumazet | 监听表也改 RCU | 同上 |
| 2012-06-19 | 3.6-rc1 | David S. Miller | 提前查表(early demux) | `B-18-git-early-demux.txt` |
| 2013-01-22 | 3.9-rc1 | Tom Herbert | SO_REUSEPORT | `B-19-git-soreuseport.txt` |
| 2013-02-21 | 3.9-rc1 | Eric Dumazet | IPv6 用更强的散列 | `B-15-git-ehash-hash-function.txt` |
| 2015-10-02 | 4.4-rc1 | Eric Dumazet | 握手到一半的记录放进已建立表(无锁监听) | `B-20-git-lockless-listener.txt` |
| 2017-12-01 | 4.16-rc1 | Martin KaFai Lau | 监听表加第二张(按端口加地址) | `B-21-git-lhash2.txt` |
| 2017-07-02 | 4.12 | Paul E. McKenney | `SLAB_DESTROY_BY_RCU` 改名 `SLAB_TYPESAFE_BY_RCU` | `B-17-git-rcu-lookup.txt`、`B-36-release-tag-dates.txt` |
| 2022-05-11 | 5.19-rc1 | Martin KaFai Lau | 去掉只按端口的监听表 | `B-21-git-lhash2.txt` |
| 2022-09-07 | 6.1-rc1 | Kuniyuki Iwashima | 可选的每个网络命名空间一张已建立表 | `B-23-git-per-netns-ehash.txt` |

(2017-07-02 是 4.12 的发布日期，改名提交本身是 2017-01-18。)

## 2 五个问题

### 2.1 原来是什么样

结论：Linux 最早(0.98，1992 年 9 月 29 日)用固定 64 格的数组，只按"本地端口"一个数找格子，格子里是链表，沿链表挨个比。文件头署名 Ross Biro。1.0(1994 年 3 月 13 日)同样 64 格。BSD 更早也是链表，4.3BSD-Reno 起加了一格"上一次命中"的缓存(见第 3 节)。

> Copyright (C) 1992  Ross Biro

意思是：0.98 的 `net/tcp/sock.c` 的版权署名是 Ross Biro。

来源：linux-old 0.98 `net/tcp/sock.c` 文件头，提交标题 "Linux-0.98 (September 29, 1992)"。一类。存档 `B-01-v098-get-sock.txt` 第 9 行。

> #define SOCK_ARRAY_SIZE 64

意思是：数组共 64 格。

来源：0.98 `net/tcp/sock.h`。一类。存档 `B-01-v098-get-sock.txt` 第 33 行。

> for (s=prot->sock_array[num&(SOCK_ARRAY_SIZE-1)]; s != NULL; s=s->next)

意思是：`get_sock()` 用本地端口的低 6 位找格子，再沿链表一个个看(看的是对方地址、对方端口、本机地址)。

来源：0.98 `net/tcp/sock.c`。一类。存档 `B-01-v098-get-sock.txt` 第 66 行。

`get_sock()` 函数体里没有 `cli()`、锁一类的调用(存档里有全文)。0.98 当时单 CPU、靠关中断保护的情形我没有展开查，不下结论。

> #define SOCK_ARRAY_SIZE	64

意思是：1.0 里还是 64 格，`get_sock()` 一样，只多了一句"UDP 只比本地端口"。

来源：linux-old 1.0 `net/inet/sock.h`，标签 v1.0.0，提交标题 "Linux 1.0"，发布日期 1994-03-13 见 `B-35-kernel-org-tarball-dates.txt`。一类。存档 `B-02-v10-get-sock.txt` 第 9 行。

### 2.2 出了什么事

结论：压力有五种，来得很分散。(1)1997 年想把 Linux 做成大流量服务器，原来只按端口分格，80 端口上的所有连接挤在一个格子里挨个比。(2)2003 到 2013 年间的哈希攻击和特殊地址分布，让同一格越来越长。(3)2005 年一次查表要碰两条缓存行。(4)多核争锁。(5)2022 年一台机器上有大量连接拖慢同机其他命名空间。

(1) 1997 年，David S. Miller 在重写补丁的邮件里给了一个测量，也只有这一个：

> connection latencies went down by 100usec on my 133MHZ hypersparc test

意思是：在他的 133 MHz hypersparc 测试机上，建连延迟降了 100 微秒。

来源：David S. Miller，"Socket hashing patches, 5th and final installment"，linux-kernel，1997-03-03。一类。存档 `B-33-lkml-9703-sockhash-5th.txt` 第 41 行。

1998 年 2.1.90pre1 的提交说明，Linus 写：

> seems to have found and fixed the TCP performance problem

意思是：(Davem)好像已经找到并修好了 TCP 性能问题。这条说明没说是哪个问题、有什么数字；同一个补丁里有：表扩到 512 格、加 32 项一级缓存。

来源：Linus Torvalds，linux-old 里 2.1.89 与 2.1.90 之间那个提交的说明。一类。存档 `B-06-v2190pre-rhash-cache.txt` 第 7 行。

(2) 攻击。2003 年 David S. Miller(这次改的是路由缓存、conntrack、TCP 半连接表，没有包括已建立表)：

> Remote attackers could launch attacks
> whereby, using carefully choosen forged source addresses, make
> every routing cache entry get hashed into the same hash chain.

意思是：远程攻击者可以伪造源地址，让路由缓存的所有条目落进同一条散列链。

来源：David S. Miller，"[NET]: Fix hashing exploits in ipv4 routing, IP conntrack, and TCP synq."，2003-05-02，linux-bk 提交 8b1309d93d，2.5.69。一类。存档 `B-24-bk-2003-2005-hash-commits.txt` 第 15 行。

2007 年才轮到已建立表：

> there are folks out
> there with huge bot networks that can be used to attack the
> established hash tables on remote systems.

意思是：有人手里有庞大的僵尸网络，可以拿来攻击别人机器上的已建立连接散列表。

来源：David S. Miller，"[INET]: Use jhash + random secret for ehash."，2007-03-23，2.6.22-rc1。一类。存档 `B-15-git-ehash-hash-function.txt` 第 14 行。

2008 年 Cosmin Ratiu 报告，双方各 15000 个虚拟网卡、端口都是 5060 时：

> so they all end up in the same hash chain.

意思是：地址异或后互相抵消，所有连接落进同一条链。

来源：David S. Miller 转述该报告，"[TCP]: Improve ipv4 established hash function."，2008-03-04，2.6.25-rc4。一类。存档 `B-15-git-ehash-hash-function.txt` 第 58 行。

2013 年 IPv6：

> It looks like its possible to open thousands of TCP IPv6
> sessions on a server, all landing in a single slot of TCP hash
> table.

意思是：可以开几千个 IPv6 连接，全落在散列表的同一格。

来源：Eric Dumazet，"ipv6: use a stronger hash for tcp"，2013-02-21，3.9-rc1。一类。存档 `B-15-git-ehash-hash-function.txt` 第 74 行。

(3) 2005 年的缓存行问题：

> tcp_v4_rcv() wastes a *lot* of time in __inet_lookup_established()

意思是：`tcp_v4_rcv()` 在 `__inet_lookup_established()` 里花了很多时间(同一份说明还说：每查链里一个 socket 至少读两条缓存行，链长时更慢)。

来源：Eric Dumazet，"[INET]: speedup inet (tcp/dccp) lookups"，2005-10-03，2.6.14-rc4。一类。存档 `B-16-git-ehash-layout-locks.txt` 第 23 行。

(4) 争锁：

> __inet_lookup_established() is pretty fast now we dont have to
> dirty a contended cache line (read_lock/read_unlock)

意思是：现在不用再写那条被多个 CPU 争抢的缓存行(读锁加解锁)，查找很快。

来源：Eric Dumazet，"net: Convert TCP & DCCP hash tables to use RCU / hlist_nulls"，2008-11-16，2.6.29-rc1。一类。存档 `B-17-git-rcu-lookup.txt` 第 94 行。

(5) 大量连接拖慢邻居。EC2 c5.24xlarge、524288 个格子：另一个命名空间里放 24Mi 个空闲连接(平均链长 48)，iperf3 的带宽从 50.7 降到 45.1 Gbps；格子减到 131072、放 48Mi 个连接(链长 384)时降到 25.0 Gbps。

> The more sockets we have in the hash table, the longer we spend looking
> up the socket.

意思是：表里 socket 越多，查一次越慢。

来源：Kuniyuki Iwashima，"tcp: Introduce optional per-netns ehash."，2022-09-07，6.1-rc1。一类。存档 `B-23-git-per-netns-ehash.txt` 第 14 行。

### 2.3 谁、在哪一版、怎么改的

结论：每个阶段"查一条连接"的函数、散列依据、表大小、加不加锁如下。

| 版本 | 查找函数 | 按什么散列 | 表多大 | 查的时候加锁吗 | 凭据 |
|---|---|---|---|---|---|
| 0.98(1992) | `get_sock()` | 本地端口 & 63 | 64 | 函数体里没有锁 | B-01 |
| 1.0(1994) | `get_sock()` | 同上 | 64 | 同上 | B-02 |
| 1.3.0(1995) | 先比"上一次命中"缓存，再 `get_sock()` | 同上 | 64 | 缓存清零时 `cli()` | B-04 |
| 2.0(1996) | `get_tcp_sock()` 先比缓存，再 `get_sock()`，按"绑得越具体越优先"打分 | 本地端口 & 255 | 256 | 查表无锁 | B-03 |
| 2.1.28(1997-03) | `__tcp_v4_lookup()` | (本机地址^本机端口)^(对方地址^对方端口) & 127；监听表只按本地端口 & 15 | 已建立 128；监听 16；绑定 64 | 查找不加锁(约定只在 NET_BH 里调)；增删用 `SOCKHASH_LOCK()` | B-05 |
| 2.2.0(1999-01) | `__tcp_v4_lookup()`：先 32 项缓存，再已建立，再 TIME_WAIT，最后监听 | 同上 & 255 | 512(一半 TIME_WAIT)，监听 32 | 查找不加锁 | B-07 |
| 2.4.0(2001-01) | `__tcp_v4_lookup_established()` | 异或后再 `h ^= h>>16; h ^= h>>8` | 开机按内存算，约每 8 MiB 内存一页 | 每格一把 `read_lock`，找到后 `sock_hold` | B-09、B-10 |
| 2.6.11(2005-03) | 同名，链改 hlist | 同上 | `alloc_large_system_hash`，可用 `thash_entries=` 限制 | 同上 | B-11 |
| 2.6.29 起(2009-03) | `__inet_lookup_established()` | jhash + 随机数(2.6.22 起) | 同上 | RCU，不加锁；找到后 `atomic_inc_not_zero` 再核对 | B-17 |
| 7.0(2026-04) | `__inet_lookup_established()`；前面还可 early demux | `jhash_3words` + 随机数 + 命名空间盐 | `ehash_mask+1`；每 128 KB 内存一格，上限 512K | RCU；`refcount_inc_not_zero`；链尾"空值"标记不对就重来 | B-12、B-13、B-14 |

下面按时间给凭据。

**2.0 以前。**

> Alan Cox	:	Cache last socket.

意思是：1.3.0 的 `tcp.c` 改动记录里写：Alan Cox 加了"缓存上一个 socket"。(1.0、1.2.0 里没有这个缓存：这是我用 `git grep th_cache` 在 linux-old 里查的结果，没有存档。)

来源：linux-old 1.3.0 `net/ipv4/tcp.c` 文件头；1.3.0 发布日期 1995-06-12(目录页日期)，见 `B-35-kernel-org-tarball-dates.txt`。一类。存档 `B-04-v130-last-hit-cache.txt` 第 9 行。

> #define SOCK_ARRAY_SIZE	256

意思是：2.0 里数组 256 格。

来源：linux-old 2.0 `include/net/sock.h`，发布日期 1996-06-09。一类。存档 `B-03-v20-get-sock.txt` 第 9 行。

> Find the socket, using the last hit cache if applicable. The cache is not quite

意思是：2.0 里作者在缓存前写了保留意见(下一行是 "right...")。

来源：linux-old 2.0 `net/ipv4/tcp_input.c`，`get_tcp_sock()` 前的注释。一类。存档 `B-03-v20-get-sock.txt` 第 151 行。

**2.1.28(1997 年 3 月 3 日)。** 邮件里 Miller 把补丁叫"final sockhash changes"，补丁文件名叫 fordyson，第五批发在 3 月 3 日、请 Linus 放进 2.1.28(存档 `B-33`、`B-32`)。文件头：

> David S. Miller	:	New socket lookup architecture.

意思是：David S. Miller：新的 socket 查找结构。

来源：linux-old 2.1.28 `net/ipv4/tcp_ipv4.c` 文件头；2.1.28 压缩包日期 1997-03-03。一类。存档 `B-05-v2128-tcp-hash.txt` 第 12 行。

> XXX Later on, hash on both local port _and_ local address,

意思是：作者当时留的待办：以后要同时按本地端口和本地地址散列(为了一台机器配了很多别名地址的情形)。2017 年才有人做(见下)。

来源：2.1.28 `net/ipv4/tcp_ipv4.c`，监听查找函数前的注释。一类。存档 `B-05-v2128-tcp-hash.txt` 第 78 行。

> return ((laddr ^ lport) ^ (faddr ^ fport)) & (TCP_HTABLE_SIZE - 1);

意思是：四个数异或在一起，取低位，找格子；`TCP_HTABLE_SIZE` 是 128。

来源：2.1.28 `net/ipv4/tcp_ipv4.c`，`tcp_hashfn()`。一类。存档 `B-05-v2128-tcp-hash.txt` 第 52 行。

> gets called from within NET_BH.

意思是：注释说这段代码只会从网络下半部里调用，所以查找本身不加锁。

来源：2.1.28 `net/ipv4/tcp_ipv4.c`，`__tcp_v4_lookup()` 里的注释。一类。存档 `B-05-v2128-tcp-hash.txt` 第 114 行。

> #define SOCKHASH_LOCK()		start_bh_atomic()

意思是：增删表项的人用"关掉下半部"当锁。

来源：2.1.28 `include/net/sock.h`。一类。存档 `B-05-v2128-tcp-hash.txt` 第 181 行。

2.1.28 的代码和文件头里没有性能方面的注释、没有测量；测量只有上面邮件里那一句。

**2.1.90pre1(1998 年 3 月，2.1.89 的 1998-03-07 与 2.1.90 的 1998-03-18 之间)。** 表扩到 512，监听表 32，加缓存：

> Level-1 socket-demux cache.

意思是：这是"一级 socket 分流缓存"，32 项，按对方端口算位置。

来源：linux-old 里该提交的 `include/net/tcp.h`。一类。存档 `B-06-v2190pre-rhash-cache.txt` 第 47 行。

> I'll experiment with dynamic table growth later.

意思是：2.2.0 里作者承诺以后试"表自己长大"。

来源：2.2.0 `include/net/tcp.h`。一类。存档 `B-07-v22-tcp-lookup.txt` 第 11 行。

**2.3.4(1999 年 6 月 1 日)到 2.4.0。** Linus 的说明：

> There's a pre-2.3.4-1 out there in "testing" on ftp.kernel.org, which has
> the new scalable network code (well, the first cut of it, anyway).

意思是：pre-2.3.4-1 里有新的可扩展网络代码(第一版)。表大小在这一版开始按内存算。

来源：Linus Torvalds，linux-old 里 "pre-2.3.4.." 提交的说明。一类。存档 `B-08-v234-dynamic-ehash.txt` 第 8 行。

> rwlock_t	lock;

意思是：2.3.15pre3(导入快照，无作者署名)起，每个格子自带一把读写锁；一级缓存在这一版已不在。没找到删缓存的理由。

来源：linux-old 2.3.15pre3 `include/net/tcp.h`，`struct tcp_ehash_bucket`。一类。存档 `B-09-v2315pre-bucket-lock.txt` 第 17 行。

> h ^= h>>16;

意思是：同一版起散列函数多一步折叠(下一行还有 `h ^= h>>8;`)。

来源：2.3.15pre3 `net/ipv4/tcp_ipv4.c`，`tcp_hashfn()`。一类。存档 `B-09-v2315pre-bucket-lock.txt` 第 71 行。

> read_lock(&head->lock);

意思是：2.4.0 的查找先对这个格子加读锁，找到后 `sock_hold` 再放锁。

来源：linux-old 2.4.0 `net/ipv4/tcp_ipv4.c`，`__tcp_v4_lookup_established()`。一类。存档 `B-10-v24-tcp-lookup.txt` 第 155 行。

> goal = num_physpages >> (23 - PAGE_SHIFT);

意思是：2.4.0 里表大小的起点：物理内存页数除以"8 MiB 对应的页数"。(2.3.4 那一版是 `20 - PAGE_SHIFT`，即约每 1 MiB 一页，见存档 `B-08`。)

来源：2.4.0 `net/ipv4/tcp.c`，`tcp_init()`。一类。存档 `B-10-v24-tcp-lookup.txt` 第 219 行。

**2.6 前半(2003 到 2005)。** 2003-06-16 Arnaldo Carvalho de Melo 把各表的链改成 hlist(提交标题 "o net: use hlist for struct sock hash lists"，存档 `B-24`)。2004 年表太大的问题：

> Last time I checked, the tcp ehash table is taking a whooping (insane!)
> 2GB on one of our large machine.

意思是：他上次检查时，一台大机器上 TCP 已建立表占了 2 GB；办法是加 `thash_entries=` 启动参数。

来源：Kenneth W. Chen 写、Andrew Morton 提交，"[PATCH] Limit hashtable sizes"，2004-02-18。一类。存档 `B-24-bk-2003-2005-hash-commits.txt` 第 73 行。

**2.6.14(2005 年 8 月)抽成通用的。**

> To be shared with DCCP (and others), this is the start of a series of patches

意思是：为了和 DCCP(等)共用，这是一系列补丁的开头，把 TCP 的散列表函数搬到 `inet_hashtables`。

来源：Arnaldo Carvalho de Melo，"[INET]: Move the TCP ehash functions to include/net/inet_hashtables.h"，2005-08-09，2.6.14-rc1。一类。存档 `B-22-git-inet-hashtables-generalise.txt` 第 14 行。

> Store in this 32 bits field the full hash, not masked by (ehash_size -
> 1) Using this full hash as the first comparison done in INET_MATCH
> permits us immediatly skip the element without touching a second cache
> line in case of a miss.

意思是：2005-10-03 Eric Dumazet：把完整散列值存进每个 socket，匹配先比它，不对就不用碰第二条缓存行。(这个办法到 7.0 还在，见 `sk->sk_hash != hash`。)

来源：Eric Dumazet，同上 "speedup inet lookups"，2.6.14-rc4。一类。存档 `B-16-git-ehash-layout-locks.txt` 第 67 行。

> On a typical x86_64 platform, this saves about 2MB or 4MB of ram, for
> litle performance differences.

意思是：2007-11-07 Eric Dumazet 把"每格一把锁"改成"一小组锁"，典型 x86_64 省 2 到 4 MB，性能几乎没差别。

来源：Eric Dumazet，"[INET]: Remove per bucket rwlock in tcp/dccp ehash table."，2.6.24-rc3。一类。存档 `B-16-git-ehash-layout-locks.txt` 第 180 行。

**2.6.22 到 3.9：散列函数。**

> So just like the routing cache and connection tracking
> hash, use Jenkins hash with random secret input.

意思是：2007-03-23 已建立表改用 Jenkins 散列加随机数。

来源：David S. Miller，"[INET]: Use jhash + random secret for ehash."，2.6.22-rc1。一类。存档 `B-15-git-ehash-hash-function.txt` 第 18 行。

> return jhash_3words((__force __u32) laddr,

意思是：v7.0 的 IPv4 散列还是 `jhash_3words`：三个 32 位数是两个地址和两个端口(拼成一个数)，没有换成 siphash。

来源：v7.0 `include/net/inet_sock.h`，`__inet_ehashfn()`。一类。存档 `B-13-v70-inet-hashtables-h.txt` 第 158 行。

> secure_seq: use SipHash in place of MD5

意思是：siphash 是 2017 年(4.11-rc1)Jason A. Donenfeld 加到初始序号生成上的(同批还有 syncookie)，不是已建立表。

来源：Jason A. Donenfeld，提交标题，2017-01-08。一类。存档 `B-37-git-siphash-and-netns-salt.txt` 第 12 行。

v7.0 的散列还加了命名空间盐：`inet_ehash_secret + net_hash_mix(net)`(存档 `B-12` 第 39 到 40 行附近；盐是 2008-06-16 Pavel Emelyanov 加的，存档 `B-37`)。

**2.6.29(2009 年 3 月，提交都在 2008 年 11 月)：不加锁。** UDP 先做，说明里解释为什么不用普通 `call_rcu()`：

> David did a previous patch using call_rcu() and noticed a 20%
>   impact on TCP connection rates.

意思是：David 先前用 `call_rcu()` 做过一版，TCP 建连速度降了 20%，所以改用 `SLAB_DESTROY_BY_RCU`。

来源：Eric Dumazet，"udp: RCU handling for Unicast packets."，2008-10-29，2.6.29-rc1。一类。存档 `B-17-git-rcu-lookup.txt` 第 30 行。

> Thanks to SLAB_DESTROY_BY_RCU, no slowdown for applications
> using short lived TCP connections.

意思是：TCP 的提交(2008-11-16)里说，短连接程序没有变慢。

来源：Eric Dumazet，"net: Convert TCP & DCCP hash tables to use RCU / hlist_nulls"。一类。存档 `B-17-git-rcu-lookup.txt` 第 90 行。

> so we
> must use different 'nulls' end-of-chain values for two tables.

意思是：11-23 监听表也改 RCU；socket 可能在宽限期内在已建立表和监听表之间移动，读的人靠不同的链尾标记判断自己走完的是不是对的链。

来源：Eric Dumazet，"net: Convert TCP/DCCP listening hash tables to use RCU"，2008-11-23。一类。存档 `B-17-git-rcu-lookup.txt` 第 159 行。

`SLAB_DESTROY_BY_RCU` 2017-01-18 由 Paul E. McKenney 改名 `SLAB_TYPESAFE_BY_RCU`，进了 4.12-rc1，发布日期 4.12 是 2017-07-02(存档 `B-17`、`B-36`)。

**3.6(2012 年 6 月)：early demux。**

> If a TCP socket is established then it's identity is fully specified.

意思是：已建立的 TCP socket 身份完全确定，所以握手时用过的输入路由，之后可以直接缓存在 socket 上，收包时先查 socket 就能省掉一次路由查找。

来源：David S. Miller，"ipv4: Early TCP socket demux."，2012-06-19，3.6-rc1。一类。存档 `B-18-git-early-demux.txt` 第 23 行。

> it adds an additional cost to routing that reduces overall
> throughput by up to 5%.

意思是：两天后 Alexander Duyck 加开关时说，它给不是发给本机的包多加了一次查表，最多让总吞吐降 5%(他的机器 12.1 到 11.6 Mpps)。

来源：Alexander Duyck，"ipv4: Add sysctl knob to control early socket demux"，2012-06-21，3.6-rc1。一类。存档 `B-18-git-early-demux.txt` 第 66 行。

> if (READ_ONCE(net->ipv4.sysctl_ip_early_demux) &&

意思是：v7.0 里这个开关还在；开了就在路由之前调 `tcp_v4_early_demux()`，里面调的就是同一个 `__inet_lookup_established()`。

来源：v7.0 `net/ipv4/ip_input.c`，`ip_rcv_finish_core()`。一类。存档 `B-14-v70-tcp-init-early-demux.txt` 第 135 行。

**3.9(2013 年 4 月)：SO_REUSEPORT。**

> We have seen the  disproportion to be as high
> as 3:1 ratio between thread accepting most connections and the one
> accepting the fewest.

意思是：Tom Herbert 说，多线程在同一个监听 socket 上 accept 时，接得最多的线程和最少的线程之间差到 3:1。

来源：Tom Herbert，"soreuseport: TCP/IPv4 implementation"，2013-01-22，3.9-rc1(基础提交 055dc21a1d1d 同日)。一类。存档 `B-19-git-soreuseport.txt` 第 60 行。

> If the subsequent ack in 3WHS does not match the same port
> by so_reusport, the connection state is not found (reset) and the
> request structure is orphaned.

意思是：2010-04-18 的第一版 RFC 里作者自己写的问题：三次握手最后的 ACK 被分到别的监听 socket，找不到半连接记录，连接被重置。

来源：Tom Herbert，netdev，"[PATCH RFC]: soreuseport: Bind multiple sockets to same port"，2010-04-18。一类。存档 `B-30-netdev-2010-soreuseport-rfc.txt` 第 52 行。

> The UDP implementation in the patch will
> work okay, and the TCP works as long as the number of listeners isn't
> changing.

意思是：2010-06-25 他在邮件里说，补丁 UDP 没问题，TCP 只在监听 socket 个数不变时才对；需要重整 socket 散列链。

来源：Tom Herbert，linux-kernel，"Re: SO_REUSEPORT"，2010-06-25。一类。存档 `B-31-lkml-1006-reuseport.txt` 第 30 行。

**4.4(2015 年 10 月)：握手到一半的记录放进已建立表。**

> In this patch, we insert request sockets into TCP/DCCP
> regular ehash table (where ESTABLISHED and TIMEWAIT sockets
> are) instead of using the per listener hash table.

意思是：握手到一半的 request socket 放进普通的已建立表，不再用每个监听 socket 自带的小表。

来源：Eric Dumazet，"tcp/dccp: install syn_recv requests into ehash table"，2015-10-02，4.4-rc1。一类。存档 `B-20-git-lockless-listener.txt` 第 66 行。

> ACK packets find SYN_RECV pseudo sockets without having
> to find and lock the listener.

意思是：握手的最后一个 ACK 来了，不用先找到监听 socket 并加锁，直接就能查到半连接记录。

来源：同上提交。一类。存档 `B-20-git-lockless-listener.txt` 第 70 行。

> During my tests, my server was able to process 3,500,000
> SYN packets per second on one listener and still had available
> cpu cycles.

意思是：整组补丁合并时(2015-10-03，David S. Miller 的合并提交转述 Eric Dumazet 的系列说明)给的测量：一个监听 socket 每秒处理 350 万个 SYN，还有空闲 CPU；他说这比旧内核高 2 到 3 个数量级，这件事做了两年。

来源：Eric Dumazet 的系列说明，见 David S. Miller 的合并提交 "Merge branch 'tcp-lockless-listener'"。一类。存档 `B-20-git-lockless-listener.txt` 第 32 行。

**4.16(2018 年 4 月)到 5.19：监听表按端口加地址。**

> When a process is listening at many IP addresses with the same port (e.g.
> [IP1]:443, [IP2]:443... [IPN]:443), the inet[6]_lookup_listener()
> performance is degraded to a link list.

意思是：Martin KaFai Lau：一个进程在很多 IP 上监听同一端口时，监听查找退化成链表。这正是 1997 年那条 XXX 待办。

来源：Martin KaFai Lau，"inet: Add a 2nd listener hashtable (port+addr)"，2017-12-01，4.16-rc1。一类。存档 `B-21-git-lhash2.txt` 第 15 行。

> This turns
> out to be very slow on use cases that listen on many different
> VIPs at a popular port (e.g. 443).

意思是：2022-05-11(5.19-rc1)去掉旧的只按端口的监听表，因为在很多虚拟 IP 上监听同一热门端口时，`listen()` 本身查它也很慢。

来源：Martin KaFai Lau，"net: inet: Retire port only listening_hash"。一类。存档 `B-21-git-lhash2.txt` 第 91 行。

> hash2 = ipv4_portaddr_hash(net, daddr, hnum);

意思是：v7.0 的监听查找用"端口加本机地址"散列，找不到再用"任意地址"查一次。

来源：v7.0 `net/ipv4/inet_hashtables.c`，`__inet_lookup_listener()`。一类。存档 `B-12-v70-inet-hashtables-c.txt` 第 95 行。

**v7.0 的查找和表大小。**

> if (sk->sk_hash != hash)

意思是：链里每个 socket 先比存着的完整散列值，对不上就跳过。

来源：v7.0 `net/ipv4/inet_hashtables.c`，`__inet_lookup_established()`。一类。存档 `B-12-v70-inet-hashtables-c.txt` 第 141 行。

> if (get_nulls_value(node) != slot)

意思是：走到链尾时标记不是自己的格子号，说明中途有 socket 被移到别的链，从头再来。

来源：同上。一类。存档 `B-12-v70-inet-hashtables-c.txt` 第 159 行。

> 17, /* one slot per 128 KB of memory */

意思是：已建立表按每 128 KB 内存一格定大小(上限 `512 * 1024`)。4 GiB 内存时是 32768 格，这是我算的，与第三篇 H1 的 32768 一致，不是我实测的。

来源：v7.0 `net/ipv4/tcp.c`，`tcp_init()`。一类。存档 `B-14-v70-tcp-init-early-demux.txt` 第 37 行。

### 2.4 当时放弃了哪些做法

结论：(a)BSD 的"链表加一格缓存"，McKenney 和 Dove 1992 年测出对大量连接没用，改按散列分链；(b)2.1.28 作者明说监听表先不按地址散列，留成待办，20 年后才做；(c)2.2 作者说"动态表大小以后再试"，2.3.4 做了；(d)一格缓存(2.0)到 32 项缓存(2.1.90pre1)到全删(2.3.15pre3)，没找到删的理由；(e)2010 年的第一版 SO_REUSEPORT 没被采纳，原因是半连接记录挂在监听 socket 上，三年后重来，又等两年(4.4)才真正解决；(f)2008 年 Eric 一开始的想法是普通 `call_rcu()`，David 试过，TCP 建连降 20%，改用 `SLAB_DESTROY_BY_RCU`。(b)(c)(e)(f) 的原话在 2.3。

(a) 论文：

> Heads-down data-entry applications (and benchmarks based on them)
> result in very poor performance from the BSD TCP demultiplexing
> algorithm.

意思是：大量终端录入型的程序(以及按它们做的测试)，在 BSD 的 TCP 分流算法下性能很差。

来源：Paul E. McKenney、Ken F. Dove，"Efficient Demultiplexing of Incoming TCP Packets"，Sequent，1992 年春，结论一节。一类。存档 `B-27-mckenney-dove-1992.txt` 第 705 行。

> order-of-magnitude improvements result from application of hashing

意思是：用散列能带来数量级的改进(论文里的做法是：每条散列链各带一格缓存)。

来源：同上，结论一节。一类。存档 `B-27-mckenney-dove-1992.txt` 第 709 行。

(存档是 PDF 扫描件的文字识别结果，有错字，例如 "0.05%" 被识别成 "O.05Vo"，只取识别无误的句子。)

(g) BSD 里 SO_REUSEPORT 的思想来源：

> The SO_REUSEPORT option is non-standard, but available in a similar form on a number of other UNIX systems (notably, the BSDs, where the idea originated).

意思是：SO_REUSEPORT 不是标准，别的 UNIX(特别是 BSD)里有类似的，想法是从 BSD 来的。

来源：Michael Kerrisk，LWN，"The SO_REUSEPORT socket option"，2013-03。二类。存档 `B-29-lwn-so-reuseport.txt` 第 74 行。

### 2.5 留下什么遗憾

结论：(1)名字没跟上：从 2.1.28 起叫"已建立表"，现在里面还装 TIME_WAIT 和握手到一半的记录，v7.0 的结构体注释还写"只装身份完全确定的 socket"；(2)监听表按地址散列这件事晚了 20 年(1997 到 2017)；(3)early demux 对要转发的包是纯额外开销，所以有开关；(4)RCU 做法要求读的人拿到 socket 后再核对，因为池子可能立刻重用它，作者自己提醒过；(5)表太大太小都出过事：2004 年 ia64 上 2 GB，2022 年大量连接拖慢同机别的命名空间。

> /* This is for sockets with full identity only.  Sockets here will

意思是：v7.0 里这张表的注释，仍写"只装身份完全确定的 socket"。

来源：v7.0 `include/net/inet_hashtables.h`，`struct inet_hashinfo`。一类。存档 `B-13-v70-inet-hashtables-h.txt` 第 14 行。

> Use of SLAB_DESTROY_BY_RCU is tricky too, because a socket can be freed,

意思是：用 `SLAB_DESTROY_BY_RCU` 也有麻烦，因为 socket 可能被释放、重用。

来源：Eric Dumazet，"udp: RCU handling for Unicast packets."，2008-10-29。一类。存档 `B-17-git-rcu-lookup.txt` 第 49 行。

## 3 外面的源头

BSD。4.3BSD-Tahoe(1988)只有一条链表，`in_pcblookup()` 从链头挨个比；4.3BSD-Reno(1990)加一格缓存。

> for (inp = head->inp_next; inp != head; inp = inp->inp_next) {

意思是：从链头开始，一个个往后比。

来源：4.3BSD-Tahoe `sys/netinet/in_pcb.c`，`in_pcblookup()`，unix-history-repo 的 BSD-4_3_Tahoe 标签。一类。存档 `B-25-bsd43tahoe-in-pcblookup.txt` 第 41 行。

> struct	inpcb *tcp_last_inpcb = &tcb;

意思是：Reno 加了"上一次找到的记录"这个全局指针；收包时先比它的四个数，对得上就不查链表。

来源：4.3BSD-Reno `sys/netinet/tcp_input.c`。一类。存档 `B-26-bsd43reno-tcp-last-inpcb.txt` 第 10 行。

1992 年论文见 2.4(a)。论文在 USENIX 的 Computing Systems 1992 年春季刊，存档里没有 SIGCOMM 字样；ACM 数据库有同题的 SIGCOMM '92 条目，我没打开，不确认。

## 4 线索核对

| 线索编号 | 线索说的 | 结果 | 凭据 |
|---|---|---|---|
| B1 | BSD 一条链表挨个比，外加记住上一次找到的；1992 年 SIGCOMM 有 McKenney 和 Dove 的同题论文 | BSD 部分：对，但是 Tahoe(1988)没有缓存，Reno(1990)才加。论文部分：论文是对的，作者、题目对；但存档的版本是 USENIX Computing Systems 1992 春季刊，不是 SIGCOMM；SIGCOMM 版没打开，没查到 | B-25、B-26、B-27 |
| B2 | 1.0 到 2.0 里是 `tcp_prot.sock_array[]`，只按本地端口散列，函数叫 `get_sock()` | 对。0.98、1.0、2.0 都是；大小 64、64、256；2.0 里 TCP 前面另有 `get_tcp_sock()` 缓存 | B-01、B-02、B-03 |
| B3 | 2.1 开发期 Miller 重写，出现按四个数散列的表和单独监听表、绑定表 | 对。第一版是 2.1.28(1997-03-03)；已建立 128 格、监听 16 格、绑定 64 格 | B-05、B-35、B-33 |
| B4 | 2005 年前后 Arnaldo 把它抽成通用的 inet_hashtables | 对。2005-08-09 一串提交，2.6.14-rc1；目的是和 DCCP 共用 | B-22、B-36 |
| B5 | 2008 年 Eric 把已建立连接的查找改成 RCU，2.6.29 前后 | 对。2008-11-16 提交，2.6.29-rc1；同月监听表、读写锁换自旋锁也做了 | B-17、B-36 |
| B6 | early demux 是 3.6(2012) | 对，但作者是 David S. Miller，不是 Eric Dumazet；3.6-rc1 | B-18、B-36 |
| B7 | SO_REUSEPORT 是 Tom Herbert，3.9(2013) | 对。2013-01-22，3.9-rc1；第一版 RFC 是 2010 年 4 月 | B-19、B-30、B-36 |
| B8 | 4.4(2015) Eric 的 lockless listener：握手到一半的记录直接放进已建立连接的那张表 | 对。2015-10-02 提交，2015-10-03 合并，4.4-rc1 | B-20、B-36 |
| B9 | 散列函数是 jhash 加开机随机数，后来换成 siphash | 前半对(2.6.22，2007-03-23)；后半不对：v7.0 仍是 `jhash_3words`；siphash 只用在初始序号(`secure_seq`)和 syncookie(4.11-rc1) | B-15、B-13、B-37 |

另外，2.6.29 之前 B5 里说的"不加锁"：已建立表和监听表都是 2.6.29 才不加锁，绑定表(bhash)到现在还要锁，v7.0 里 `tcp_init()` 对每个绑定格子初始化 spinlock(存档 `B-14-v70-tcp-init-early-demux.txt`，`tcp_init()` 里 bhash 初始化一段)。

## 5 回填前面文章的待核项

(附录没有点名要回填的项。第三篇 §2.2 的两句核对如下。)
- "这张表的大小在 H1 实测图的最后两行：32768 个格子，开机时定的"：开机时定，对(`tcp_init()` 用 `alloc_large_system_hash`，每 128 KB 内存一格，上限 512K，存档 `B-14`)；32768 这个数字我没有实测，只能算出 4 GiB 内存时是 32768。
- "握手的第一个包来的时候……退一步，只按目的端口找 listen 的 socket"：v7.0 实际是先用"目的地址加端口"查，再用"任意地址加端口"查，不是单纯按端口(见 2.3 的监听表)；只按端口是 2017 年 4.16 以前的做法。第三篇该处宜改。

## 6 没查到的

- 2.1.28 重写的设计理由，在 `linux-old` 提交里没有说明(2.1.28 是 Linus 的整包导入)；邮件里只有目标和测量(存档 B-33)，没有改前改后的具体表对比；也没找到 128 格这个数字的理由。
- 2.1.90pre1 的一级缓存 32 项和 512 格的理由、作者署名：没有找到(提交说明只有 Linus 的总述，文件里没署名)；2.3.15pre3 删掉缓存的理由没有找到。
- 2.3.4 动态表大小的作者：导入快照没有署名，没找到。
- 2.0 前后 `sock_array` 的"加锁"：只看了 `get_sock` 本身没有锁调用，0.98/1.0 的并发环境没有展开。
- McKenney、Dove 论文的 SIGCOMM 版没打开。
- 4.4BSD 是否也有哈希：我只打开了 Tahoe 和 Reno 的 `tcp_input.c`；4.4BSD 的 `in_pcb.c` 我 `grep hash` 没有结果，但没存档，不下结论。
- Tom Herbert 2010 年的 RFC 后来为什么被搁置：只有他 2010-06 的说法(存档 B-31)，没找到别人的反对意见。

## 7 和常见说法不一样的

- 常见说法"Linux 一直用按四个数散列的表"：1997 年 3 月(2.1.28)以前，只按本地端口一个数散列。
- 常见说法"early demux 是 Eric Dumazet 做的"：提交作者是 David S. Miller；Eric 后来修了几个问题。
- 常见说法"散列换成了 siphash"：已建立表没换，v7.0 仍是 jhash，siphash 在初始序号和 syncookie。
- 2007 年之前已建立表的散列没有随机数，所以 2003 年路由缓存的修补没有覆盖它。

## 8 给别的零件的线索

- F(握手排队)：2015-10-02 的 `tcp/dccp: install syn_recv requests into ehash table`(提交 079096f103fa)是半连接队列从监听 socket 自带的小表搬到全局表的那一步，存档 `B-20`。2003 年的 `8b1309d93d` 对半连接表加了 jhash 随机数，存档 `B-24`。
- E(锁和待办队列)：2.1.28 `SOCKHASH_LOCK()` = `start_bh_atomic()`，存档 `B-05`；2.3.15pre3 起的读写锁，存档 `B-09`。
- D(三个入口)：early demux 在 `ip_rcv_finish_core()` 里调用，存档 `B-14`。
- L(多核分包)：SO_REUSEPORT 的 Tom Herbert 动机(3:1 不均)，存档 `B-19`、`B-29`。
- C(sk_buff)：early demux 用 `skb->sk`、`skb->destructor = sock_edemux`，存档 `B-14`。

## 9 存档清单

| 存档文件名 | 网址 | 是什么 | 一类/二类/三类 |
|---|---|---|---|
| B-01-v098-get-sock | cdn.kernel.org Historic/old-versions/ (#linux-0.98)；kernel.org 上没有 0.98 压缩包，内容来自 linux-old 的 0.98 提交 | 0.98 的 `get_sock()`、`tcp_rcv()`、数组大小 | 一类 |
| B-02-v10-get-sock | linux-1.0.tar.gz#net/inet/sock.c | 1.0 的 `get_sock()` | 一类 |
| B-03-v20-get-sock | linux-2.0.tar.gz#net/ipv4/af_inet.c | 2.0 的 `get_sock()`、一格缓存 | 一类 |
| B-04-v130-last-hit-cache | linux-1.3.0.tar.gz#net/ipv4/tcp.c | 1.3.0 的"上一次命中"缓存(Alan Cox) | 一类 |
| B-05-v2128-tcp-hash | linux-2.1.28.tar.gz#net/ipv4/tcp_ipv4.c | 2.1.28 的新查找结构 | 一类 |
| B-06-v2190pre-rhash-cache | linux-2.1.90.tar.gz#net/ipv4/tcp_ipv4.c | 2.1.90pre1 的一级缓存和 Linus 说明 | 一类 |
| B-07-v22-tcp-lookup | linux-2.2.0.tar.gz#net/ipv4/tcp_ipv4.c | 2.2.0 的查找 | 一类 |
| B-08-v234-dynamic-ehash | linux-2.3.4.tar.gz#net/ipv4/tcp.c | pre-2.3.4 动态表大小 | 一类 |
| B-09-v2315pre-bucket-lock | linux-2.3.15.tar.gz#net/ipv4/tcp_ipv4.c | 2.3.15pre3 每格读写锁 | 一类 |
| B-10-v24-tcp-lookup | linux-2.4.0.tar.gz#net/ipv4/tcp_ipv4.c | 2.4.0 的查找和表大小 | 一类 |
| B-11-v2611-tcp-lookup | github torvalds/linux v2.6.11 | 2.6.x 取证版本(linux-bk) | 一类 |
| B-12-v70-inet-hashtables-c | github torvalds/linux v7.0 | 7.0 查找函数 | 一类 |
| B-13-v70-inet-hashtables-h | 同上 | 7.0 结构体、匹配、散列 | 一类 |
| B-14-v70-tcp-init-early-demux | 同上 | 7.0 表大小、early demux | 一类 |
| B-15-git-ehash-hash-function | github 提交 b3da2cf37c5c 等 | 散列函数三次改动 | 一类 |
| B-16-git-ehash-layout-locks | github 提交 81c3d5470ecc 等 | 2005 到 2007 的布局和锁 | 一类 |
| B-17-git-rcu-lookup | github 提交 3ab5aee7fe84 等 | 2008 RCU，2017 改名 | 一类 |
| B-18-git-early-demux | github 提交 41063e9dd119 等 | early demux 和开关 | 一类 |
| B-19-git-soreuseport | github 提交 da5e36308d9f 等 | SO_REUSEPORT | 一类 |
| B-20-git-lockless-listener | github 提交 c3fc7ac9a0b9 等 | 4.4 无锁监听 | 一类 |
| B-21-git-lhash2 | github 提交 61b7c691c731 等 | 监听表第二张和旧表退役 | 一类 |
| B-22-git-inet-hashtables-generalise | github 提交 304a16180fb6 等 | 2005 抽成 inet_hashtables | 一类 |
| B-23-git-per-netns-ehash | github 提交 d1e5e6408b30 | 每命名空间一张表 | 一类 |
| B-24-bk-2003-2005-hash-commits | git.kernel.org tglx/history 提交 | 2003 jhash、hlist、2004 限制表大小 | 一类 |
| B-25-bsd43tahoe-in-pcblookup | unix-history-repo BSD-4_3_Tahoe | BSD `in_pcblookup` | 一类 |
| B-26-bsd43reno-tcp-last-inpcb | unix-history-repo BSD-4_3_Reno | BSD 一格缓存 | 一类 |
| B-27-mckenney-dove-1992 | usenix.org/legacy/publications/compsystems/1992/spr_mckenney.pdf | 1992 论文(OCR 文字有错字) | 一类 |
| B-28-lkml-9703-sockhash | lkml.iu.edu 9703.0/0030 | Miller 1997-03-02 的邮件(修 hash 的 bug) | 一类 |
| B-29-lwn-so-reuseport | lwn.net/Articles/542629/ | LWN 文章(含读者评论) | 二类 |
| B-30-netdev-2010-soreuseport-rfc | lists.openwall.net netdev 2010/04/19/16 | 2010 RFC | 一类 |
| B-31-lkml-1006-reuseport | lkml.indiana.edu 1006.3/00599 | Tom Herbert 2010-06 | 一类 |
| B-32-lkml-9703-sockhash-report | lkml.iu.edu 9703.0/0031 | 2.1.27 补丁的故障报告 | 一类 |
| B-33-lkml-9703-sockhash-5th | lkml.iu.edu 9703.0/0068 | Miller 第五批补丁邮件 | 一类 |
| B-34-lkml-9703-iss-test1 | lkml.iu.edu 9703.0/0094 | 2.0 ISS 补丁发布邮件 | 一类 |
| B-35-kernel-org-tarball-dates | cdn.kernel.org 目录页 | 各版压缩包日期 | 一类 |
| B-36-release-tag-dates | github torvalds/linux tags | 标签日期、提交最早进的版本 | 一类 |
| B-37-git-siphash-and-netns-salt | github 提交 7cd23e5300c1 等 | SipHash 的用处、命名空间盐 | 一类 |
