# 零件 F：握手时排队的两个地方，和握到一半太多时改用 SYN cookie 的来历（调研记录）

说明：
- 行号都是存档文件里的行号(文件头 4 行，正文从第 5 行起)。
- linux-old 里 "Import x.y.z" 提交的日期是导入时填的假日期，本记录里的发布日期一律用 kernel.org 目录页上压缩包的日期(我打开看过这些目录页，但没有存成存档，所以这些日期没有存档行号)。
- 2.1.44pre3、2.1.96pre1、2.1.112pre2、2.3.41pre2 是 linux-old 里的 pre 版，kernel.org 上没有它们自己的压缩包。存档里的内容取自 `linux-old` 的对应提交，存档第 1 行的网址写的是随后那个正式版的压缩包。其中 2.1.44pre3 的 syncookies.c 和 2.1.44 正式版逐字相同(两个提交之间对这个文件的 diff 为空)。
- 用到的"第三篇"指 `stages/03-how/03-how.md`。第三篇 §4、§9 讲的是 7.0 里的样子，本记录讲它怎么变成这样。
- 本记录里的"队列"沿用第三篇的叫法：握到一半的(第一处，7.0 里叫 request sock，SYN_RECV 状态)，握完了等 accept 的(第二处，accept queue)。

## 1 时间表

| 时间 | 内核版本 | 谁 | 改了什么 | 凭据 |
|---|---|---|---|---|
| 1983(文件头的版本日期 83/07/29、83/09/29) | 4.2BSD | Berkeley | listen 的 backlog 管两个队列：握到一半的 `so_q0`、握完了的 `so_q`；两个队列加起来超过 backlog 的 3/2 就拒绝；backlog 最大 `SOMAXCONN = 5` | F-01、F-02、F-03、F-04 |
| 1986(文件头 6/5/86) | 4.3BSD | Berkeley | 同上，没有变 | F-05、F-06、F-10 |
| 1995-06-12 之前 | Linux 1.2.10 | 不详 | `inet_listen` 把 backlog 截到 5 | F-34 第 17 到 19 行 |
| 1995-06-16(1.3.2 压缩包日期) | 1.3.2 | 不详 | 截断值从 5 改成 128，注释 "Now truncate to 128 not 5." | F-34 |
| 1995-08-09(1.3.17 压缩包日期) | 1.3.17 | 不详 | 128 写成常量 `SOMAXCONN` | F-34 |
| 1996-07(文中署名月份；网站上标的发行日期是 1996-01-09，两者对不上) | (不是内核) | daemon9 / route / infinity | Phrack 第 48 期《Project Neptune》，讲 SYN 洪水和攻击程序；里面有 Linux 1.2.13 上的实测 | F-14 |
| 1996-09-06 | (不是内核) | 攻击者不详 | Panix 被 SYN 洪水攻击 | F-16、F-12 |
| 1996-09-19 | (不是内核) | CERT | 公告 CA-96.21《TCP SYN Flooding and IP Spoofing Attacks》 | F-15 |
| 1996-09-16 到 10-02 | (不是内核) | D. J. Bernstein、Eric Schenk | SYN cookie 的想法和细节 | F-12、F-13 |
| 1996-09-20 | Linux 2.0.21 | 不详 | 2.0 的做法：一个计数 `ack_backlog` 同时管握到一半的和握完了的，上限就是 backlog，没有 3/2 | F-30、F-31、F-32 |
| 1997-02-28 | (Linux 2.0.29 的补丁) | Eric Schenk | 发布一份给 2.0.29 的 SYN cookie 补丁(alpha 质量) | F-13 第 994 到 1003 行 |
| 1997-06-16 到 07-07 | 2.1.44pre3(同一个文件在 2.1.44 里) | Andi Kleen | 主线里第一个 `net/ipv4/syncookies.c` | F-38 |
| 1997-09-04 | 2.1.53 | Andi Kleen | 新增 `syn_backlog` 和 `tcp_max_syn_backlog`(默认 1024)，放在 `NEW_LISTEN` 开关后面，当时没打开 | F-33 |
| 1998-04-07 | 2.1.93 | Andi Kleen | `TCP_NEW_LISTEN` 变成默认。两个数分开：握到一半的看 `tcp_max_syn_backlog`，握完了的看 backlog | F-35 |
| 1998-07-28 | 2.1.112(改动在 2.1.112pre2) | 不详 | `tcp_max_syn_backlog` 默认从 1024 改成 128 | F-37 |
| 1999-01-26 | 2.2.0 | 不详 | 2.2 的样子：SYN 到来时比 `tcp_max_syn_backlog`(128)；第三个包到来时比 backlog | F-36 |
| 2000-01-28 | 2.3.41(改动在 2.3.41pre2) | 不详(注释里没有署名) | 默认值 256，开机时按内存调成 128 或 1024；握到一半的记录放进哈希表；加 `tcp_abort_on_overflow`、`tcp_synack_retries` | F-39、F-40、F-41 |
| 2003-10-28 | 2.6.0-test10 里合入(man 页说 2.4.25 起) | Nickolai Zeldovich | `SOMAXCONN` 可以通过 sysctl 调 | 仓库检索结果，没有存档，只能当线索 |
| 2006-11-16 | 2.6.20 | Eric Dumazet | 握到一半的哈希表大小按 backlog、somaxconn、`tcp_max_syn_backlog` 三者取小再取 2 的幂 | F-27 |
| 2007-03-06 | 2.6.21 | David Miller | 撤销"握完了的队列上限改成 backlog"的两处改动：backlog 为 N 就是允许 N+1 个 | F-23 |
| 2008-04-10 | 2.6.26 | Florian Westphal | SYN cookie 借时间戳选项带回 SACK 和窗口扩大 | F-28 |
| 2009-11-21 | 2.6.33 | David Miller | `tcp_syncookies` 默认改成开 | F-40 |
| 2010-08-25 | 2.6.36 | Eric Dumazet | `tcp_max_syn_backlog` 默认值改成按连接表大小算：`max(128, 表大小/256)` | F-26 |
| 2012-07-19 / 2012-08-31 | 3.6 / 3.7 | Yuchung Cheng / Jerry Chu | TCP Fast Open 的公共部分 / 服务端 | F-08 |
| 2013-09-20 | 3.13 | Florian Westphal | cookie 里的 MSS 表从 8 个减到 4 个 | F-29 |
| 2015-10-02 | 4.4 | Eric Dumazet | 握到一半的记录放进全机的连接表；去掉 `max_qlen_log`，上限直接比 backlog | F-21 |
| 2016-10-26 | 4.10 | Eric Dumazet | 握完了的队列满了，SYN 阶段就丢，不再回 SYN-ACK 等第三个包 | F-24 |
| 2019-10-30 | 5.4 | Eric Dumazet | `somaxconn` 默认 128 改 4096；`tcp_max_syn_backlog` 的算法改成 `max(128, 表大小/128)` | F-25 |
| 2025-01-02 | 6.13 | Zhongqiu Duan | 握到一半的上限比较从 `>=` 改成 `>`，变成 backlog + 1 | F-22 |

## 2 五个问题

### 2.1 原来是什么样

结论：listen 的 backlog 是 BSD 的东西。4.2BSD(1983)里它是"排队的连接数"，管两个队列，并且放宽到 3/2 倍。Linux 一开始只有一个计数，到 2.2 才分成两个。

BSD 的做法。listen 把 backlog 和 `SOMAXCONN` 取小，存进 `so_qlimit`：

> if (backlog < 0)
> backlog = 0;
> so->so_qlimit = MIN(backlog, SOMAXCONN);

意思是：backlog 小于 0 当成 0，然后和 `SOMAXCONN` 取小，存成 `so_qlimit`。

来源：Berkeley，4.2BSD `uipc_socket.c` 的 `solisten`，1983，https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/src/sys/sys/uipc_socket.c 。一类。存档 `F-01-bsd42-uipc-socket.txt` 第 114 到 116 行。

`SOMAXCONN` 的值：

> * Maximum queue length specifiable by listen.
> */
> #define SOMAXCONN 5

意思是：listen 能指定的最大队列长度，定义为 5。

来源：Berkeley，4.2BSD `socket.h`，1983，https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/src/sys/h/socket.h 。一类。存档 `F-04-bsd42-socket-h.txt` 第 93 到 95 行。

两个队列在结构体里的说明。握到一半的放在 `so_q0`，握完了等 accept 的放在 `so_q`：

> For head socket so_q0 queues partially completed connections,
> while so_q is a queue of connections ready to be accepted.

意思是：监听 socket 上，`so_q0` 排着没握完的连接，`so_q` 排着已经握完、等着被 accept 的连接。

来源：Berkeley，4.2BSD `socketvar.h`，1983，https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/src/sys/h/socketvar.h 。一类。存档 `F-03-bsd42-socketvar-h.txt` 第 24 到 25 行。

3/2 的系数，在新连接到来、要建子 socket 时检查(`sonewconn`)。两个队列的长度加起来，超过 `so_qlimit` 的 3/2 倍就不建了：

> if (head->so_qlen + head->so_q0len > 3 * head->so_qlimit / 2)
> goto bad;

意思是：已握完的长度加上没握完的长度，大于 backlog 乘 3 除 2，就走 `bad`(放弃这个新连接)。

来源：Berkeley，4.2BSD `uipc_socket2.c` 的 `sonewconn`，1983，https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/src/sys/sys/uipc_socket2.c 。一类。存档 `F-02-bsd42-uipc-socket2.txt` 第 118 到 119 行。

4.3BSD(1986)里同一行逐字没变(存档 `F-06-bsd43-uipc-socket2.txt` 第 124 行，`F-05-bsd43-uipc-socket.txt` 第 119 行的 `MIN(backlog, SOMAXCONN)`；4.3BSD 的 `socket.h` 我没有存档，`SOMAXCONN` 仍为 5 的依据是 4.3BSD 的 listen 手册 `F-10` 第 65 行)。算一下：整数除法，backlog = 5 时 3 * 5 / 2 = 7，长度大于 7 才拒绝，所以最多排 8 个。Phrack 的表也写 5 对应 8：

> Under BSD style networking code, there is also 'grace' margin
> of 3/2.  That is, TCP will allow up to backlog*3/2+1 connections.

意思是：BSD 风格的网络代码还有一个 3/2 的"宽限"，也就是最多允许 backlog 乘 3 除 2 再加 1 个连接。

来源：daemon9，Phrack 第 48 期第 13 篇《Project Neptune》，文中署 1996 年 7 月，http://phrack.org/issues/48/project-neptune.html 。一类(作者本人的文章；关于 BSD 的说法是转述，BSD 的代码本身见上面 F-02)。存档 `F-14-phrack48-neptune.txt` 第 341 到 342 行。

BSD 的手册对 backlog 的说明(4.3BSD 的 `listen(2)`)：

> The
> .I backlog
> parameter defines the maximum length the queue of
> pending connections may grow to.

意思是：backlog 参数规定待处理连接的队列最长能长到多少。

来源：Berkeley，4.3BSD `listen.2` 手册，https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_3/usr/man/man2/listen.2 。一类。存档 `F-10-bsd43-listen-man2.txt` 第 38 到 41 行。

> is currently limited (silently) to 5.

意思是：这个值目前被(悄悄地)限制在 5。

来源：同上。一类。存档 `F-10-bsd43-listen-man2.txt` 第 65 行。

连接请求在队列满了的时候怎么办，手册也写了：

> If a connection
> request arrives with the queue full the client may
> receive an error with an indication of ECONNREFUSED,
> or, if the underlying protocol supports retransmission,
> the request may be ignored so that retries may succeed.

意思是：队列满时来了连接请求，客户端可能收到 ECONNREFUSED 错误；如果底层协议支持重传，请求也可能被忽略，让重试有机会成功。

来源：Berkeley，4.3BSD `listen.2` 手册。一类。存档 `F-10-bsd43-listen-man2.txt` 第 42 到 46 行。

BSD 的 TCP 在 `sonewconn` 返回 0 时直接丢包(4.3BSD `tcp_input.c` 的 `if (so == 0) goto drop;`)，这一行当时没存档，不引。

Linux 一开始的样子，有三个阶段：

1. 1.2.10(1995-06)：`inet_listen` 把 backlog 截到 5，和 BSD 的 `SOMAXCONN` 一样。存档 F-34 第 17 到 19 行。

> if (backlog > 5)
> backlog = 5;

意思是：backlog 大于 5 就当成 5。

来源：Linux 1.2.10 `net/inet/af_inet.c`，kernel.org 压缩包日期 1995-06-12，https://cdn.kernel.org/pub/linux/kernel/v1.2/linux-1.2.10.tar.gz#net/inet/af_inet.c 。一类。存档 `F-34-v1210-v132-v1317-backlog.txt` 第 18 到 19 行。

2. 1.3.2(1995-06-16)：改成 128，同一处注释写"Now truncate to 128 not 5."。1.3.17(1995-08-09)把 128 写成 `SOMAXCONN`，并加到 `include/linux/socket.h`。

> * Now truncate to 128 not 5.

意思是：现在截到 128，不再是 5。

来源：Linux 1.3.2 `net/ipv4/af_inet.c`，压缩包日期 1995-06-16。一类。存档 `F-34-v1210-v132-v1317-backlog.txt` 第 40 行。

没有找到谁改的、为什么改(linux-old 里每个版本是一个导入提交，没有作者和说明)。

3. 2.0(以 2.0.21 为准，压缩包日期 1996-09-20)：一个计数 `ack_backlog` 管所有，上限就是 backlog。SYN 到来时就检查：

> Make sure we can accept more.  This will prevent a
> flurry of syns from eating up all our memory.
> *
> BSD does some funnies here and allows 3/2 times the
> set backlog as a fudge factor. That's just too gross.

意思是：要确认还能再接受连接，这样能防止一连串 SYN 把内存吃光。BSD 在这里搞了些花样，允许设定 backlog 的 3/2 倍作为缓冲系数，太难看了(所以这里不这么做)。

来源：Linux 2.0.21 `net/ipv4/tcp_input.c` 的 `tcp_conn_request`，https://cdn.kernel.org/pub/linux/kernel/v2.0/linux-2.0.21.tar.gz#net/ipv4/tcp_input.c 。一类。存档 `F-30-v2021-conn-request.txt` 第 37 到 41 行。

下面一行是检查本身，比的是 `>=`：

> if (sk->ack_backlog >= sk->max_ack_backlog)

意思是：已排的数量大于等于上限就拒绝。

来源：同上。一类。存档 `F-30-v2021-conn-request.txt` 第 44 行。

这个计数是在回 SYN-ACK 的时候加 1：`tcp_send_synack` 把新建的子 socket 的那个包放进监听 socket 的接收队列，同时给监听 socket 的 `ack_backlog` 加 1。所以在 2.0 里，握到一半的和握完了的共用一个数，加起来不超过 backlog。

> skb_queue_tail(&sk->receive_queue,skb);
> sk->ack_backlog++;

意思是：把包挂进监听 socket 的接收队列，监听 socket 的计数加 1。

来源：Linux 2.0.21 `net/ipv4/tcp_output.c` 的 `tcp_send_synack` 末尾。一类。存档 `F-31-v2021-send-synack.txt` 第 36 到 37 行。

`accept` 取走一个时减 1(`tcp_accept` 里的 `sk->ack_backlog--;`，行号在 F-30 之外，没存档，不引；2.0.21 的 `grep` 结果在 `tcp.c` 第 1886 行)。

2.0 的 `inet_listen`：

> if ((unsigned) backlog == 0)	/* BSDism */
> backlog = 1;
> if ((unsigned) backlog > SOMAXCONN)
> backlog = SOMAXCONN;

意思是：backlog 为 0(BSD 的习惯)当成 1，超过 `SOMAXCONN` 的截到 `SOMAXCONN`。

来源：Linux 2.0.21 `net/ipv4/af_inet.c` 的 `inet_listen`。一类。存档 `F-32-v2021-inet-listen.txt` 第 23 到 26 行。同一存档第 37 行 `#define SOMAXCONN	128`。

Linux 2.0 里队列满了，包被直接丢掉(`kfree_skb`，没有回包，F-30 第 45 到 48 行)。

### 2.2 出了什么事

结论：1996 年 9 月以前，大家知道握到一半的连接会占资源，但没有人拿它当攻击。1996 年中公开了攻击程序，9 月 6 日纽约的 ISP Panix 被打，这件事把 SYN 洪水变成必须解决的问题。Linux 一边加 SYN cookie，一边把"握到一半的"从 backlog 里拆出来单独限制。

时间线上的原始材料：

Phrack 第 48 期，文中署 1996 年 7 月，附带的攻击程序 Neptune 署 6 月。网站目录页写这期的发行日期是 1996-01-09，和文中署的月份对不上，这里两个都记下，没有查哪个对。

> Release date : 1996-01-09

意思是：网站目录页上这一期的发行日期。

来源：phrack.org 的目录页。三类(网站整理的信息，不是当时的原文)。存档 `F-14-phrack48-neptune.txt` 第 17 行。

> July 1996 Guild Productions, kid

意思是：文章开头的署名行，写的是 1996 年 7 月。

来源：daemon9，Phrack 第 48 期第 13 篇。一类。存档 `F-14-phrack48-neptune.txt` 第 103 行。

文章讲到队列限制时的说法：

> This limit is the backlog and it is the length of the queue
> where incoming (as yet incomplete) connections are kept.  This queue limit
> applies to both the number of imcomplete connections (the 3-way handshake has
> not been completed) and the number of completed connections that have not
> been pulled from the queue by the application by way of the accept() call.

意思是：这个上限就是 backlog，是放还没握完的连接的队列的长度。这个上限同时管没握完的连接数，和已经握完但应用还没用 accept 取走的连接数。

来源：daemon9，Phrack 第 48 期第 13 篇。一类。存档 `F-14-phrack48-neptune.txt` 第 328 到 332 行。

他对"加大 backlog"这个办法的看法：

> Increasing the default backlog is not much of a solution.

意思是：加大默认 backlog 算不上解决办法。

来源：同上。一类。存档 `F-14-phrack48-neptune.txt` 第 700 行。

他在 Linux 1.2.13 上做的实测，作者说发现了"很怪的实现错误"：被淹的端口一直停在 SYN_RCVD 大约 23 分钟，之后进入 CLOSE，并且要等另一个端口来了连接请求才释放。

> The 10 spoofed
> connection-requests keep the sockets in the SYN_RCVD state for just
> over 20 minutes

意思是：10 个伪造的连接请求让 socket 在 SYN_RCVD 状态停了 20 多分钟。

来源：daemon9，Phrack 第 48 期第 13 篇。一类。存档 `F-14-phrack48-neptune.txt` 第 467 到 469 行。

> [Note: as of 7.15.96 this is a conundrum.  I have contacted Alan
> Cox and Eric Schenk and plan to work with them on a solution to this
> problem.

意思是：截至 7 月 15 日(1996)这还是个谜。他已经联系了 Alan Cox 和 Eric Schenk，打算和他们一起解决。

来源：同上。一类。存档 `F-14-phrack48-neptune.txt` 第 486 到 488 行。

> Linux 1.2.x: 	10	    10   Linux does not have this grace margin.

意思是：他表里写 Linux 1.2.x 的 backlog 是 10，没有 3/2 的宽限。

来源：同上。一类。存档 `F-14-phrack48-neptune.txt` 第 352 行。这和 1.2.10 的源码(截到 5，见 2.1)对不上，我没有查出 10 是怎么来的。

CERT 公告。发布日期 1996-09-19；存档的是 1997-09-24 最后修订的版本(开头写明 Last Revised)。

> Original issue date: September 19, 1996

意思是：最初发布日期是 1996 年 9 月 19 日。

来源：CERT，公告 CA-96.21，通过 web.archive.org 的 1997 年快照取得，原网址 http://www.cert.org/advisories/CA-96.21.tcp_syn_flooding.html 。一类。存档 `F-15-cert-ca-96-21.txt` 第 8 行。

> Two "underground magazines" have recently published code to conduct denial-of-service attacks by creating TCP "half-open" connections.

意思是：两本"地下杂志"最近发表了通过制造 TCP "半开"连接来做拒绝服务攻击的代码。

来源：同上。一类。存档 `F-15-cert-ca-96-21.txt` 第 16 行。

(这两本杂志是哪两本，公告里没有点名；Panix 的人说是 2600 和 Phrack，见下。)

> The half-open connections data structure on the victim server system will eventually fill; then the system will be unable to accept any new incoming connections until the table is emptied out.

意思是：受害服务器上放半开连接的数据结构最终会满，到时候系统在表清空之前不能再接收新的连接。

来源：同上。一类。存档 `F-15-cert-ca-96-21.txt` 第 38 行。

公告里没有给出内核层面的办法，只让 ISP 过滤伪造来源的包：

> There is, as yet, no generally accepted solution to this problem with the current IP protocol technology.

意思是：按现有 IP 协议技术，这个问题还没有大家都认可的解决办法。

来源：同上。一类。存档 `F-15-cert-ca-96-21.txt` 第 45 行。

被攻击方自己的说法。Panix 的老板 Alexis Rosen 在一次研讨会(DIMACS)的摘要里写，攻击从 9 月 6 日开始：

> On Sept. 6, 1996, panix.com was attacked with a TCP 'SYN packet' flood.

意思是：1996 年 9 月 6 日，panix.com 受到 TCP "SYN 包"洪水攻击。

来源：Alexis Rosen(PANIX 老板)，《Understanding and Defending Against SYN Attacks》摘要，DIMACS 研讨会，https://archive.dimacs.rutgers.edu/Workshops/Threats/Rosen.html 。一类(被攻击方本人写的)，但页面上没有写摘要的日期，只能确定是事后写的。存档 `F-16-rosen-panix-dimacs.txt` 第 13 行。

> code for these attacks had recently been published in 2600 and also in Phrack

意思是：这种攻击的代码最近刚在 2600 杂志和 Phrack 上发表过。

来源：同上。一类。存档 `F-16-rosen-panix-dimacs.txt` 第 14 行。

我没有找到 Panix 在 1996 年 9 月当时自己发的公告原文(搜到过 Cypherpunks 上转载的状态通知，那个站点从这台机器上连不上)。当时的二类材料有 NANOG 邮件列表 9 月 16、17 日关于 Panix 的讨论(存了一条，存档 F-17)：

> One is to patch your UNIX/BSD kernel to allow much higher numbers
> of incomplete socket connections.

意思是：办法之一是修改 UNIX/BSD 内核，让它允许多得多的半开 socket 连接。

来源：Michael Dillon，NANOG 邮件列表，"New Denial of Service Attack on Panix"，1996-09-17 00:31 UTC，通过 web.archive.org 取得，原网址 https://mailman.nanog.org/pipermail/nanog/1996-September/115628.html 。二类(邮件本身是当时的原件，但我取到的是 2020 年的网页快照)。存档 `F-17-nanog-panix-0909.txt` 第 27 到 28 行。

> And one is to install a SYN proxy machine between your net and the
> Internet which catches all SYN packets and holds them until an ACK is
> received

意思是：另一个办法是在你的网络和因特网之间放一台 SYN 代理机器，它截住所有 SYN 包，等到收到 ACK 才放过去。

来源：同上。二类。存档 `F-17-nanog-panix-0909.txt` 第 30 到 32 行。

Bernstein 的网站也写了这件事和当时的看法(后来的回顾，三类，只当线索)：

> Mail service for Panix, an ISP in New York, was shut down by a SYN flood starting on 6 September 1996.

意思是：纽约的 ISP Panix 的邮件服务被从 1996 年 9 月 6 日开始的 SYN 洪水打停了。

来源：D. J. Bernstein，《SYN cookies》，https://cr.yp.to/syncookies.html 。作者本人写的文章，一类；但写作时间不详，是事后回顾。存档 `F-12-bernstein-syncookies.txt` 第 8 行。

> Large SYN queues and random early drops make SYN flooding more expensive but don't actually solve the problem.

意思是：加大 SYN 队列、随机提前丢弃，只能让洪水攻击代价更高，不能真正解决问题。

来源：同上。一类。存档 `F-12-bernstein-syncookies.txt` 第 11 行。

内核这边后来的麻烦(不是攻击，是正常用法)：

- 2.3.41 的注释：握到一半的上限原来是 128，"哪怕每秒 100 个连接也不够"，所以默认改 256(见 2.3)。
- 2.6.36 之前按内存调的默认值，在 512GB 的机器上结果不合理(见 2.3，F-26)。
- 2019 年 `somaxconn` 128 已经 20 多年没动，成了一个"很多人要自己调"的值(见 2.3，F-25)。

### 2.3 谁、在哪一版、怎么改的

结论：七次重要改动。1) 2.0 到 2.2：从"一个计数"拆成"两个数"(Andi Kleen，2.1.53 引入、2.1.93 默认)；2) 1997 年 SYN cookie 进主线(Andi Kleen，2.1.44pre3)；3) 2.3.41 把握到一半的做成哈希表，默认值调大；4) 2.6.33 cookie 默认开；5) 2.6.26 起 cookie 能带回 SACK 和窗口扩大；6) 4.4 握到一半的记录放进全机连接表，上限直接比 backlog；7) 5.4 `somaxconn` 128 变 4096。

#### 2.3.1 SYN cookie：谁先想到的

两边的说法都记在这里。

(甲) Bernstein 网站上的说法：

> SYN cookies use cryptographic techniques to solve the problem. I pointed out how easy this was on 16 September 1996; Eric Schenk and I worked out the gory details over the next few weeks. Jeff Weisberg released a SunOS implementation in October 1996, and Eric Schenk released a Linux implementation in February 1997.

意思是：SYN cookie 用密码学办法解决这个问题。Bernstein 说他 1996 年 9 月 16 日指出这件事很容易做，之后几周他和 Eric Schenk 一起把细节弄出来。Jeff Weisberg 1996 年 10 月放出 SunOS 实现，Eric Schenk 1997 年 2 月放出 Linux 实现。

来源：D. J. Bernstein，《SYN cookies》。一类(作者本人写的网页；日期是他事后写的)。存档 `F-12-bernstein-syncookies.txt` 第 12 行。

> I think I was the first to point out that TCP servers can use cookies without any changes to the TCP protocol.

意思是：他认为自己是第一个指出 TCP 服务器可以不改协议就使用 cookie 的人。

来源：同上。一类。存档 `F-12-bernstein-syncookies.txt` 第 38 行。同一行接着写 Perry Metzger 声称更早说过，Bernstein 要邮件没有得到回应，并引 NANOG 档案说 Metzger 9 月 9 日说 cookie 需要新协议"TCP++"。这一说法有争议，我没有去查 NANOG 原邮件。

> My first proposal didn't comply with the TCP requirement to use increasing initial sequence numbers. Eric Schenk had the idea of adding something to the client's initial sequence number.

意思是：他最初的方案不符合 TCP 要求初始序号递增的规定。Eric Schenk 想到的是在客户端的初始序号上加点东西。

来源：同上。一类。存档 `F-12-bernstein-syncookies.txt` 第 39 行。

(乙) 当时邮件列表原件(Bernstein 开的 syncookies 邮件列表，存档由他的网站保存，第一封 1996-09-25)：

> The syncookies mailing list is dedicated to discussions of this idea: a
> TCP implementation can respond to a SYN with a cookie.

意思是：这个邮件列表专门讨论一个想法：TCP 实现可以用一个 cookie 来回应 SYN。

来源：D. J. Bernstein，邮件 "welcome to syncookies"，1996-09-25 02:26:56 -0000，https://cr.yp.to/syncookies/archive 。一类(作者本人的邮件)。存档 `F-13-bernstein-syncookies-archive.txt` 第 17 到 18 行。

Eric Schenk 在 1996-09-25 的邮件里说明，他的想法最早发在 Linux 的 netdev 邮件列表上，Bernstein 请他转到这个列表：

> The following is a revised version of a message I originally sent
> out to the linux netdev mailing list. Dan Bernstein asked me
> to forward the idea to this list.

意思是：下面是他原来发到 Linux netdev 邮件列表的一封信的修订版，Bernstein 请他把想法转发到这个列表。

来源：Eric Schenk，邮件 "A new thought on TCP SYN attacks"，1996-09-25 18:09 -0400，https://cr.yp.to/syncookies/archive 。一类。存档 `F-13-bernstein-syncookies-archive.txt` 第 40 到 42 行。

他列出了对 Bernstein 原方案的五条反对意见，其中和"cookie 丢了什么信息"直接有关的：

> 3. The incoming MSS is not stored anywhere, which we need to
> know once we actually create the connection.
> 4. TCP options such as RFC1323, SACK and T/TCP options cannot be used.

意思是：第 3 条，对方的 MSS 没有存下来，而建连接时要用；第 4 条，RFC 1323、SACK、T/TCP 这些选项用不了。

来源：Eric Schenk，同上邮件。一类。存档 `F-13-bernstein-syncookies-archive.txt` 第 71 到 74 行。

他提出的补救：只在被攻击时才用 cookie，平时照常保存记录；MSS 用表里的 3 位下标存，窗口扩大没办法：

> Window scaling is problematic. I don't see how to deal with it at this time.

意思是：窗口扩大有麻烦，他现在想不出怎么处理。

来源：同上。一类。存档 `F-13-bernstein-syncookies-archive.txt` 第 171 行。

1996-10-02，Bernstein 的"实现细节"邮件把方案定下来，并列出一次洪水会让服务器付出什么代价：

> (1) We give up fancy TCP options, such as large windows. This may
> lose a little efficiency.

意思是：第 1 条代价：放弃窗口扩大这类花哨选项，可能损失一点效率。

来源：D. J. Bernstein，邮件 "implementation details"，1996-10-02 05:21:44 -0000。一类。存档 `F-13-bernstein-syncookies-archive.txt` 第 477 到 478 行。

> (2) We insist that all MSS values be on a short list of common
> values.

意思是：第 2 条代价：要求所有 MSS 取值都在一张常见值的短表里。

来源：同上。一类。存档 `F-13-bernstein-syncookies-archive.txt` 第 480 到 481 行。

> Maintain a (constant) sorted table of 8 common MSS values, msstab[8].

意思是：实现要维护一张排好序、固定的表，放 8 个常见 MSS，叫 `msstab[8]`。

来源：同上。一类。存档 `F-13-bernstein-syncookies-archive.txt` 第 503 行。

> History of ideas: I proposed an address/counter cookie. Eric Schenk
> proposed adding an address cookie to the client's ISN. Eric also
> proposed business as usual until the queue fills up. I proposed the
> hybrid above.

意思是：想法的来历：Bernstein 提出了地址加计数器的 cookie；Eric Schenk 提出在客户端的初始序号上加一个地址 cookie；Eric 还提出队列没满之前照常处理；Bernstein 提出了上面这个混合方案。

来源：同上。一类。存档 `F-13-bernstein-syncookies-archive.txt` 第 546 到 549 行。

Linux 方面，两份记录：

(丙) Eric Schenk 的补丁。1997-02-28 他在同一个列表上宣布：

> but I have just finished a patch to linux 2.0.29
> that provides the SYN cookies protection against SYN flood attacks.

意思是：他刚做完一个给 Linux 2.0.29 的补丁，提供对 SYN 洪水的 SYN cookie 保护。

来源：Eric Schenk，邮件 "Announcing a Linux implementation of syncookies."，1997-02-28 17:05 +0100，https://cr.yp.to/syncookies/archive 。一类。存档 `F-13-bernstein-syncookies-archive.txt` 第 994 到 995 行。

> I would classify this is an alpha quality patch.

意思是：他把这个补丁归为 alpha 质量。

来源：同上。一类。存档 `F-13-bernstein-syncookies-archive.txt` 第 1003 行。

(丁) Andi Kleen 的主线实现。1997-02-02(比 Schenk 的宣布早二十多天)他在这个列表上问：

> I'm thinking about doing an syncookies implementation on Linux 2.1

意思是：他在考虑在 Linux 2.1 上做一个 syncookies 实现。

来源：Andi Kleen，邮件 "Status of a Linux implementation."，1997-02-02 14:41 +0100。一类。存档 `F-13-bernstein-syncookies-archive.txt` 第 947 行(这行以 "I'm thinking about doing an syncookies implementation on Linux 2.1" 开头，原文如此，"an"是原文的拼写)。

> My implemenation
> would only switch to Dan's algorithm when the open request queue fills up.

意思是：他的实现只在握到一半的队列满了之后才改用 Dan(Bernstein)的算法。

来源：同上。一类。存档 `F-13-bernstein-syncookies-archive.txt` 第 954 到 955 行。

主线里的第一版 `net/ipv4/syncookies.c` 出现在 linux-old 的 "Import 2.1.44pre3"(用 `--diff-filter=A` 查到，没有更早的)，kernel.org 上 2.1.44 的压缩包日期是 1997-07-07，2.1.43 是 1997-06-16。文件头：

> Copyright (C) 1997 Andi Kleen
> Based on ideas by D.J.Bernstein and Eric Schenk.

意思是：版权 1997 年 Andi Kleen，基于 Bernstein 和 Eric Schenk 的想法。

来源：Andi Kleen，Linux 2.1.44 `net/ipv4/syncookies.c` 文件头，https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.44.tar.gz#net/ipv4/syncookies.c 。一类。存档 `F-38-v2144-syncookies-c.txt` 第 8 到 9 行。

> $Id: syncookies.c,v 1.1 1997/06/06 20:37:56 freitag Exp $

意思是：版本标识，第 1.1 版，1997 年 6 月 6 日，提交者 freitag(Linus 的树里 Andi 的补丁是由这个账号提交的，我没有查证这个名字的来历)。

来源：同上。一类。存档 `F-38-v2144-syncookies-c.txt` 第 16 行。

所以：(甲)说 Linux 实现是 Eric Schenk 1997 年 2 月放出的(一份 2.0.29 的外部补丁)；(丁)说主线的 `syncookies.c` 是 Andi Kleen 写的、文件头注明基于两人的想法，进主线的版本是 2.1.44pre3(1997 年 6 月 16 日到 7 月 7 日之间)。两件事不矛盾，是两份不同的实现。Schenk 的补丁的源码我没有取到(他主页的链接 `http://www.dna.lth.se/~erics/software/tcp-syncookies-patch-1.gz` 我没有试，也没有存档)。

文件头还写了第一版缺什么：

> Missing: IPv6 support.
> Some counter so that the Administrator can see when the machine
> is under a syn flood attack.

意思是：缺的东西：IPv6 支持；还缺一个计数器，让管理员能看出机器在被 SYN 洪水攻击。

来源：同上。一类。存档 `F-38-v2144-syncookies-c.txt` 第 18 到 20 行。

第一版里 cookie 的做法和 Bernstein 的 8 项表一致，注释说"只有 8 项，最后一项要重复"：

> This table has to be sorted. Only 8 entries are allowed and the
> last entry has to be duplicated.

意思是：这张表必须排好序，只允许 8 项，最后一项要重复一次。

来源：同上。一类。存档 `F-38-v2144-syncookies-c.txt` 第 35 到 36 行。

从 cookie 重建连接时，SYN 里带的选项已经没有了，窗口扩大、时间戳全部置 0：

> We throwed the options of the initial SYN away, so we hope
> the ACK carries the same options again (see RFC1122 4.2.3.8)

意思是：第一个 SYN 里的选项已经丢掉了，只好指望那个 ACK 再带一次同样的选项(参见 RFC 1122 4.2.3.8)。

来源：同上。一类。存档 `F-38-v2144-syncookies-c.txt` 第 178 到 179 行。这里讲的是 IP 选项(`ip_options`)，TCP 选项那一行是：

> req->snd_wscale = req->rcv_wscale = req->tstamp_ok = 0;

意思是：窗口扩大倍数和时间戳都置 0。

来源：同上。一类。存档 `F-38-v2144-syncookies-c.txt` 第 194 行。

#### 2.3.2 listen 队列从一个计数变成两个数

2.0.21(1996-09-20)：一个计数(见 2.1)。

2.1.53(1997-09-04)：`tcp_ipv4.c` 的改动记录里 Andi Kleen 写了一行：

> Added new listen sematics (ifdefed by
> NEW_LISTEN for now)

意思是：加了新的 listen 语义(暂时用 `NEW_LISTEN` 开关控制)。

来源：Andi Kleen，Linux 2.1.53 `net/ipv4/tcp_ipv4.c` 文件头改动记录，https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.53.tar.gz#net/ipv4/tcp_ipv4.c 。一类。存档 `F-33-v2153-tcp-ipv4-new-listen.txt` 第 20 到 21 行。

> int sysctl_max_syn_backlog = 1024;

意思是：新的全局上限，默认 1024。

来源：同上。一类。存档 `F-33-v2153-tcp-ipv4-new-listen.txt` 第 52 行。没有找到取 1024 的理由。

`NEW_LISTEN` 打开时，握到一半的用 `syn_backlog` 对比 `sysctl_max_syn_backlog`；没打开时(当时的默认)还是原来一个计数：

> #define BACKLOG(sk) ((sk)->tp_pinfo.af_tcp.syn_backlog) /* lvalue! */

意思是：新语义下，"排队数"取监听 socket 上的 `syn_backlog` 字段。

来源：同上。一类。存档 `F-33-v2153-tcp-ipv4-new-listen.txt` 第 61 行。第 64 行是旧语义的 `#define BACKLOG(sk) ((sk)->ack_backlog)`。

同一个版本还有两处和 cookie 相关：满了之后若 `tcp_syncookies` 打开就发 cookie 并警告；若没打开，默认"尾部丢弃"(`sysctl_tcp_syn_taildrop = 1`，把队列里最老的一个挤掉)。第 53 行、第 95 行。警告的文字在第 47 行：

> "possible SYN flooding on port %d. Sending cookies.\n",

意思是：日志里打印"可能有 SYN 洪水，正在发 cookie"。7.0 的日志是 `Possible SYN flooding on port ...`(第三篇 §9.2)，这句是它的源头。

来源：同上。一类。存档 `F-33-v2153-tcp-ipv4-new-listen.txt` 第 47 行。

2.1.93(1998-04-07)：

> Andi Kleen		:	Fix TCP_NEW_LISTEN and make it the default.

意思是：Andi Kleen：修好 `TCP_NEW_LISTEN`，并把它设成默认。

来源：Andi Kleen，Linux 2.1.93 `net/ipv4/tcp_ipv4.c` 文件头改动记录，https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.93.tar.gz#net/ipv4/tcp_ipv4.c 。一类。存档 `F-35-v2193-tcp-ipv4-new-listen-default.txt` 第 26 行。

> /* Do new listen semantics */
> #define TCP_NEW_LISTEN

意思是：`tcp.h` 里新加了一行定义，把新语义打开。

来源：同上，`include/net/tcp.h`。一类。存档 `F-35-v2193-tcp-ipv4-new-listen-default.txt` 第 104 到 105 行。

2.1.92(1998-04-02)的同一个文件里只有 `#ifdef NEW_LISTEN`，没有这个定义(用 `git grep` 在 linux-old 的 2.1.92 提交里查的，没有存档)。所以改动落在 2.1.93。同一个版本把 `sysctl_tcp_syn_taildrop` 去掉了，SYN 到来时队列满且没开 cookie 就直接丢这个新 SYN(`goto drop`，F-35 第 78 行)。没有找到去掉尾部丢弃的理由(linux-old 里没有提交说明)。

2.2.0(1999-01-26)里的样子，也就是 man 页说的 "Linux 2.2 起 backlog 只管握完的队列"：

> int sysctl_max_syn_backlog = 128;

意思是：握到一半的上限是 `tcp_max_syn_backlog`，默认 128。

来源：Linux 2.2.0 `net/ipv4/tcp_ipv4.c`，https://cdn.kernel.org/pub/linux/kernel/v2.2/linux-2.2.0.tar.gz#net/ipv4/tcp_ipv4.c 。一类。存档 `F-36-v220-conn-request.txt` 第 15 行。

SYN 到来时比的是它(第 49 行 `if (BACKLOG(sk) > BACKLOGMAX(sk))`，其中 `BACKLOGMAX` 就是 `sysctl_max_syn_backlog`)。第三个包到来、要建子 socket 时比的是 backlog：

> if (sk->ack_backlog > sk->max_ack_backlog)
> goto exit; /* head drop */

意思是：等 accept 的已经超过 backlog，就放弃这次建连接("head drop"，丢掉队头那个第三个包)。

来源：同上，`tcp_v4_syn_recv_sock`。一类。存档 `F-36-v220-conn-request.txt` 第 78 到 79 行。

man 页对这个变化的说法：

> The behavior of the backlog argument on TCP sockets changed with
> Linux 2.2.  Now it specifies the queue length for completely
> established sockets waiting to be accepted, instead of the number
> of incomplete connection requests.

意思是：backlog 参数在 TCP socket 上的行为在 Linux 2.2 起变了。现在它规定的是已完全建立、等着被 accept 的 socket 的队列长度，不再是未完成的连接请求的个数。

来源：Linux man-pages 项目，`listen(2)`，https://man7.org/linux/man-pages/man2/listen.2.html 。一类(手册由内核文档维护者写，不是内核源码；对得上上面的源码)。存档 `F-11-man2-listen.txt` 第 97 到 100 行。

所以"改动落在哪个开发版"：引入在 2.1.53(1997-09-04，关着)，打开在 2.1.93(1998-04-07)。2.2.0 是 1999-01-26。

2.1.112pre2(1998-07-28 之前)把默认从 1024 改成 128，注释里写了成本：

> Maximum number of SYN_RECV sockets in queue per LISTEN socket.
> One SYN_RECV socket costs about 80bytes on a 32bit machine.

意思是：每个监听 socket 上 SYN_RECV 状态 socket 的最大数量。一个 SYN_RECV socket 在 32 位机器上大约占 80 字节。

来源：Linux 2.1.112 `net/ipv4/tcp_ipv4.c`(取自 2.1.112pre2 提交)，https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.112.tar.gz#net/ipv4/tcp_ipv4.c 。一类。存档 `F-37-v21112pre2-max-syn-128.txt` 第 9 到 10 行。

这段注释是新加的，没有说为什么把 1024 降到 128。

#### 2.3.3 2.3.41：握到一半的变成哈希表，默认值第一次有人写理由

2.3.41pre2(压缩包 2.3.41 的日期是 2000-01-28)。注释里写了 128 不够用的原因：

> It was 128 by default. Experiments with real servers show, that
> it is absolutely not enough even at 100conn/sec. 256 cures most
> of problems. This value is adjusted to 128 for very small machines
> (<=32Mb of memory) and to 1024 on normal or better ones (>=256Mb).

意思是：原来默认是 128。拿真实服务器做的实验表明，哪怕每秒 100 个连接它也完全不够，256 能解决大部分问题。很小的机器(32MB 以下)调成 128，普通以上的(256MB 以上)调成 1024。

来源：Linux 2.3.41 `net/ipv4/tcp_ipv4.c`，https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.41.tar.gz#net/ipv4/tcp_ipv4.c 。一类(注释没有署名，实验的人和数据没有写)。存档 `F-39-v2341-conn-request.txt` 第 11 到 14 行。

开机时按内存调整的代码(`order` 是连接表占的页数的对数，越大内存越多)：

> sysctl_max_syn_backlog = 1024;

意思是：内存大时设成 1024；内存小时(`order < 3`)设成 128，见同一存档第 20 行。

来源：Linux 2.3.41 `net/ipv4/tcp.c` 的 `tcp_init`。一类。存档 `F-40-v2341-listen-init-and-syncookie-default.txt` 第 15 行。

监听时握到一半的"上限"这样算：不是直接比 `tcp_max_syn_backlog`，而是取一个 2 的幂 `max_qlen_log`，使 2 的 `max_qlen_log` 次方不小于 `tcp_max_syn_backlog`(最小 64)：

> for (lopt->max_qlen_log = 6; ; lopt->max_qlen_log++)

意思是：从 6 开始往上找，直到 2 的这个次方不小于 `sysctl_max_syn_backlog`。

来源：同上。一类。存档 `F-40-v2341-listen-init-and-syncookie-default.txt` 第 8 行。

这个数和应用给 listen 的 backlog 无关。检查的地方：

> if (tcp_synq_is_full(sk) && !isn) {

意思是：握到一半的队列满了，并且这个 SYN 不是从 TIME_WAIT 转来的(`isn` 为 0)，才走 cookie 或丢弃的分支。

来源：同上，`tcp_v4_conn_request`。一类。存档 `F-39-v2341-conn-request.txt` 第 38 行。

另外加了一条规则：握完的队列满了，并且握到一半的队列里"新鲜"的记录多于 1 个，就丢新 SYN：

> Accept backlog is full. If we have already queued enough
> of warm entries in syn queue, drop request. It is better than
> clogging syn queue with openreqs with exponentially increasing
> timeout.

意思是：等 accept 的队列满了。如果握到一半的队列里已经有足够多"热"的记录，就丢请求。这比让握到一半的队列被超时越来越长的请求堵住要好。

来源：同上。一类。存档 `F-39-v2341-conn-request.txt` 第 47 到 50 行。

这些都是 4.4(2015)以前的样子。握到一半的上限因此一直是"`tcp_max_syn_backlog` 取 2 的幂"(2.3.41 起)，到 2006 年才加上 backlog 的影响(见 2.3.5)。

2.3.41 的文档把 `tcp_synack_retries` 默认值写成 5：

> is 5, which corresponds to ~180seconds.

意思是：默认值是 5，相当于大约 180 秒。

来源：Linux 2.3.41 `Documentation/networking/ip-sysctl.txt`。一类。存档 `F-41-v2341-ip-sysctl.txt` 第 8 行。7.0 的文档说 5 次对应最后一次重传在 31 秒后、总超时 63 秒(F-20 第 54 到 56 行)，两处说法不同，我没有找到文档是哪一次改的，也没有存下哪个说法在哪个初始 RTO 下算出来。

`tcp_abort_on_overflow` 也是 2.3.41pre2 第一次出现(用 `-S` 查 linux-old，没有存档)。文档：

> If listening service is too slow to accept new connections,
> reset them. Default state is FALSE.

意思是：监听的服务来不及 accept 新连接时，给它们发复位。默认关。

来源：Linux 2.3.41 `Documentation/networking/ip-sysctl.txt`。一类。存档 `F-41-v2341-ip-sysctl.txt` 第 11 到 12 行。

#### 2.3.4 cookie 默认关，到 2.6.33 才改成开

2.3.41 里 `tcp_syncookies` 默认是 0，注释写"让用户自己去开"(只有在编译进了 sysctl 支持时)：

> #define SYNC_INIT 0 /* let the user enable it */

意思是：默认 0，让用户自己打开。

来源：Linux 2.3.41 `net/ipv4/tcp_input.c`。一类。存档 `F-40-v2341-listen-init-and-syncookie-default.txt` 第 25 行。

文档同一版里还有一段不推荐的话(Kuznetsov 的口气；这一段是谁写的没有查)：

> syncookies seriously violate TCP protocol, do not allow
> to use TCP extensions

意思是：syncookie 严重违反 TCP 协议，不允许使用 TCP 扩展。

来源：同上，`ip-sysctl.txt`。一类。存档 `F-41-v2341-ip-sysctl.txt` 第 32 到 33 行。Bernstein 的网页反驳了这类说法，并点了名：

> A few people (notably Alexey Kuznetsov, Wichert Akkerman, and Perry Metzger) have been spreading misinformation about SYN cookies.

意思是：有几个人(尤其是 Alexey Kuznetsov、Wichert Akkerman、Perry Metzger)一直在传关于 SYN cookie 的错误信息。

来源：D. J. Bernstein，《SYN cookies》。一类(一方的说法，不是双方的)。存档 `F-12-bernstein-syncookies.txt` 第 42 行。

Bernstein 网页写这些的时候，Linux 上默认没开：

> They are, unfortunately, not enabled by default under Linux.

意思是：遗憾的是，在 Linux 下默认没有打开。

来源：同上。一类。存档 `F-12-bernstein-syncookies.txt` 第 13 行。

改默认值的提交：David Miller，2009-11-21，进了 2.6.33(2010-02-24 发布)：

> And let's make the default be on, it's been suggested by a lot of
> people so we'll give it a try.

意思是：顺便把默认改成开，很多人建议过，我们试试看。

来源：David S. Miller，提交 e994b7c901de "tcp: Don't make syn cookies initial setting depend on CONFIG_SYSCTL"，2009-11-21，https://github.com/torvalds/linux/commit/e994b7c901ded7200b525a707c6da71f2cf6d4bb 。一类。存档 `F-40-v2341-listen-init-and-syncookie-default.txt` 第 41 到 42 行。

(同一存档第 39 行：之前默认值取决于编译时有没有 sysctl 支持，"extremely non-intuitive, noticed by William Allen Simpson"。)

7.0 的默认是 1，见 F-20 第 16 行 `net->ipv4.sysctl_tcp_syncookies = 1;`。

#### 2.3.5 2006 年起，backlog 影响握到一半的上限

提交 72a3effaf633，Eric Dumazet，2006-11-16，进 2.6.20(2007-02-04)。说明：

> We currently allocate a fixed size (TCP_SYNQ_HSIZE=512) slots hash table for
> each LISTEN socket, regardless of various parameters (listen backlog for
> example)

意思是：现在给每个监听 socket 分配一张固定大小(`TCP_SYNQ_HSIZE=512` 格)的哈希表，不管各种参数(比如 listen 的 backlog)。

来源：Eric Dumazet，提交 72a3effaf633 "[NET]: Size listen hash tables using backlog hint"，2006-11-16，https://github.com/torvalds/linux/commit/72a3effaf633bcae9034b7e176bdbd78d64a71db 。一类。存档 `F-27-commit-size-listen-hash-2006.txt` 第 13 到 15 行。

> - net.ipv4.tcp_max_syn_backlog tunable (default : 256, 1024 or 128)

意思是：表的大小取决于三样，其中一样是 `tcp_max_syn_backlog`，默认 256、1024 或 128(按内存)。

来源：同上。一类。存档 `F-27-commit-size-listen-hash-2006.txt` 第 24 行。同一提交的代码第 120 行是 `nr_table_entries = min_t(u32, nr_table_entries, sysctl_max_syn_backlog);`(diff 里的加行)：backlog 和 `tcp_max_syn_backlog` 取小，再取 2 的幂。

#### 2.3.6 2007：握完了的队列，N 就是 N+1

撤销提交 64a146513f8f，David Miller，2007-03-06，进 2.6.21(2007-04-25)：

> A backlog value of N really does mean allow "N + 1" connections
> to queue to a listening socket.  This allows one to specify
> "0" as the backlog and still get 1 connection.

意思是：backlog 值为 N，实际就是允许 N+1 个连接排在监听 socket 上。这样应用把 backlog 指定成 0 也还能得到 1 个连接。

来源：David S. Miller，提交 64a146513f8f "[NET]: Revert incorrect accept queue backlog changes."，2007-03-06，https://github.com/torvalds/linux/commit/64a146513f8f12ba204b7bf5cb7e9505594ead42 。一类。存档 `F-23-commit-n-plus-1-revert.txt` 第 18 到 20 行。

> Noticed by Gerrit Renker and Rick Jones.

意思是：是 Gerrit Renker 和 Rick Jones 发现的(那两处被撤销的改动把上限改成了正好 N)。

来源：同上。一类。存档 `F-23-commit-n-plus-1-revert.txt` 第 22 行。被撤销的两个提交是 8488df894d05 和 248f06726e86(第 13 到 16 行)，我没有取它们的说明。

7.0 里这个判断就是：

> return READ_ONCE(sk->sk_ack_backlog) > READ_ONCE(sk->sk_max_ack_backlog);

意思是：已排的数量大于 backlog 才算满，所以能排 backlog + 1 个。

来源：Linux v7.0 `include/net/sock.h` 的 `sk_acceptq_is_full`，https://github.com/torvalds/linux/blob/v7.0/include/net/sock.h 。一类。存档 `F-19-v70-is-full-helpers.txt` 第 31 行。注释(第 25 到 27 行)直接指向这次撤销：

> Then please take a look at commit 64a146513f8f ("[NET]: Revert incorrect accept queue backlog changes.")

意思是：如果你觉得这里应该用 `>=`，请去看那个提交。

来源：同上。一类。存档 `F-19-v70-is-full-helpers.txt` 第 27 行。

2.2.0 里就是 `>`(F-36 第 78 行)，所以"握完了的队列 N+1"从 2.2 起就是这样，2007 年那次是把别人改错的改回来。

#### 2.3.7 2008 年起：cookie 借时间戳带回选项

Florian Westphal，2008-04-10，进 2.6.26(2008-07-13 发布)：

> Allow the use of SACK and window scaling when syncookies are used
> and the client supports tcp timestamps. Options are encoded into
> the timestamp sent in the syn-ack and restored from the timestamp
> echo when the ack is received.

意思是：使用 syncookie 时，如果客户端支持时间戳，就允许使用 SACK 和窗口扩大。选项编码进 SYN-ACK 里发出去的时间戳，等 ACK 回来时从时间戳回显里还原。

来源：Florian Westphal，提交 4dfc28170259 "[Syncookies]: Add support for TCP options via timestamps."，2008-04-10，https://github.com/torvalds/linux/commit/4dfc2817025965a2fc78a18c50f540736a6b5c24 。一类。存档 `F-28-commit-syncookie-timestamps.txt` 第 13 到 16 行。

> Based on earlier work by Glenn Griffin.

意思是：基于 Glenn Griffin 更早的工作。

来源：同上。一类。存档 `F-28-commit-syncookie-timestamps.txt` 第 18 行。(Glenn Griffin 的 IPv6 cookie 提交 c6aefafb7ec6 日期是 2008-02-07，我只在 `git log` 标题里看到，没有存档。)

> The downside is that the timestamp sent in the packet after the synack
> will increase by several seconds.

意思是：代价是 SYN-ACK 之后发出去的包里的时间戳会一下子增大几秒。

来源：同上。一类。存档 `F-28-commit-syncookie-timestamps.txt` 第 23 到 24 行。

这就是"cookie 丢掉的信息后来怎么补回来"：只有客户端自己带了时间戳，才能补回 SACK 和窗口扩大。客户端不带时间戳，窗口扩大这些仍然没有。

2013 年 cookie 里能表示的 MSS 又被收窄：

> Halve mss table size to make blind cookie guessing more difficult.

意思是：把 MSS 表缩小一半，让盲猜 cookie 更难。

来源：Florian Westphal，提交 086293542b99 "tcp: syncookies: reduce mss table to four values"，2013-09-20，进 3.13(2014-01-19 发布)，https://github.com/torvalds/linux/commit/086293542b991fb88a2e41ae7b4f82ac65a20e1a 。一类。存档 `F-29-commit-cookie-mss-four.txt` 第 13 行。同一提交说明第 20 行记：报告人是 Jakob Lell(Reported-by)。

> This is sad since the tables were already small, but there
> is little alternative except perhaps adding more precise mss information
> in the tcp timestamp.

意思是：这很可惜，因为表本来就小，但除了在时间戳里放更精确的 MSS 信息外没有别的办法。

来源：同上。一类。存档 `F-29-commit-cookie-mss-four.txt` 第 14 到 16 行。

#### 2.3.8 2010 和 2019：`tcp_max_syn_backlog` 默认值的算法

2010-08-25 Eric Dumazet(2.6.36)：

> As discovered by Anton Blanchard, current code to autotune
> tcp_death_row.sysctl_max_tw_buckets, sysctl_tcp_max_orphans and
> sysctl_max_syn_backlog makes little sense.

意思是：Anton Blanchard 发现，现在自动调 `sysctl_max_tw_buckets`、`sysctl_tcp_max_orphans` 和 `sysctl_max_syn_backlog` 的代码没什么道理。

来源：Eric Dumazet，提交 c5ed63d66f24 "tcp: fix three tcp sysctls tuning"，2010-08-25，https://github.com/torvalds/linux/commit/c5ed63d66f24fd4f7089b5a6e087b0ce7202aa8e 。一类。存档 `F-26-commit-tune-syn-backlog-2010.txt` 第 13 到 15 行。

> A better ground is to use size of ehash table, this also makes code
> shorter and more obvious.

意思是：更好的依据是连接表(ehash)的大小，这样代码也更短、更清楚。

来源：同上。一类。存档 `F-26-commit-tune-syn-backlog-2010.txt` 第 26 到 27 行。新算法在同一提交里(diff 加行第 73 行)：`sysctl_max_syn_backlog = max(128, cnt / 256);`，`cnt` 是连接表的格数。

2019-10-30 Eric Dumazet(5.4，2019-11-24 发布)：

> tcp_max_syn_backlog default value depends on memory size
> and TCP ehash size. Before this patch, the max value
> was 2048 [1], which is considered too small nowadays.

意思是：`tcp_max_syn_backlog` 的默认值取决于内存大小和 TCP 连接表的大小。这个补丁之前，最大值是 2048，现在认为太小了。

来源：Eric Dumazet，提交 623d0c2db020 "tcp: increase tcp_max_syn_backlog max value"，2019-10-30，https://github.com/torvalds/linux/commit/623d0c2db02043e43b698fdd8de1bd398b8e7b37 。一类。存档 `F-25-commit-somaxconn-4096.txt` 第 75 到 77 行。

> Increase it to 4096 to match the recent SOMAXCONN change.

意思是：提到 4096，和刚改的 `SOMAXCONN` 配套。

来源：同上。一类。存档 `F-25-commit-somaxconn-4096.txt` 第 79 行。代码改动在第 117 到 118 行：`cnt / 256` 改成 `cnt / 128`(diff 行)。

7.0 的算法：

> net->ipv4.sysctl_max_syn_backlog = max(128U, ehash_entries / 128);

意思是：至少 128，否则取连接表格数的 128 分之一。

来源：Linux v7.0 `net/ipv4/tcp_ipv4.c`，https://github.com/torvalds/linux/blob/v7.0/Documentation/networking/ip-sysctl.rst (存档里把 `tcp_ipv4.c` 和文档放在同一个文件里，第 1 行网址是文档的)。一类。存档 `F-20-v70-sysctl-defaults-docs.txt` 第 13 行。

7.0 文档对 `tcp_max_syn_backlog` 的描述(F-20 第 40 到 49 行)：

> This is a per-listener limit.

意思是：这是每个监听 socket 各自的上限。

来源：Linux v7.0 `Documentation/networking/ip-sysctl.rst`。一类。存档 `F-20-v70-sysctl-defaults-docs.txt` 第 41 行。

#### 2.3.9 somaxconn：128 到 4096

2019-10-30 Eric Dumazet，进 5.4-rc6：

> It has been defined as 128 more than 20 years ago.

意思是：它在 20 多年前就定成了 128。

来源：Eric Dumazet，提交 19f92a030ca6 "net: increase SOMAXCONN to 4096"，2019-10-30，https://github.com/torvalds/linux/commit/19f92a030ca6d772ab44b22ee6a01378a8cb32d4 。一类。存档 `F-25-commit-somaxconn-4096.txt` 第 15 行。

> Since it caps the listen() backlog values, the very small value has
> caused numerous problems over the years, and many people had
> to raise it on their hosts after beeing hit by problems.

意思是：它限制 listen 的 backlog，这个很小的值这些年带来过很多问题，很多人被坑了以后只好在自己的机器上调大。

来源：同上。一类。存档 `F-25-commit-somaxconn-4096.txt` 第 17 到 19 行。

> Google has been using 1024 for at least 15 years, and we increased
> this to 4096 after TCP listener rework has been completed, more than
> 4 years ago.

意思是：Google 至少 15 年来一直用 1024，在 TCP listener 重写完成后(4 年多以前)又调到 4096。

来源：同上。一类。存档 `F-25-commit-somaxconn-4096.txt` 第 21 到 23 行。

> Many applications indeed setup a TCP listener with listen(fd, -1);
> meaning they let the system select the backlog.

意思是：很多应用确实用 `listen(fd, -1)` 建监听，意思是让系统选 backlog。

来源：同上。一类。存档 `F-25-commit-somaxconn-4096.txt` 第 26 到 27 行。

> Raising SOMAXCONN lowers chance of the port being unavailable under
> even small SYNFLOOD attack, and reduces possibilities of side channel
> vulnerabilities.

意思是：调大 `SOMAXCONN`，哪怕遇到很小的 SYN 洪水，端口不可用的机会也降低，并且减少旁路漏洞的可能。

来源：同上。一类。存档 `F-25-commit-somaxconn-4096.txt` 第 29 到 31 行。

7.0 的文档：

> Defaults to 4096. (Was 128 before linux-5.4)

意思是：默认 4096(5.4 之前是 128)。

来源：Linux v7.0 `Documentation/networking/ip-sysctl.rst`。一类。存档 `F-20-v70-sysctl-defaults-docs.txt` 第 27 行。

`somaxconn` 在 2.4.25 / 2.6.0-test10 以前是编译时写死的常量。man 页：

> Before Linux 2.4.25,
> this limit was a hard coded value, SOMAXCONN, with the value 128.

意思是：Linux 2.4.25 以前，这个上限是写死的常量 `SOMAXCONN`，值是 128。

来源：Linux man-pages 项目，`listen(2)`。一类。存档 `F-11-man2-listen.txt` 第 109 到 110 行。本地 linux-bk 里"SOMAXCONN 可以通过 sysctl 调"的提交是 217e86f8ee(Nickolai Zeldovich，2003-10-28，`git describe` 给出 2.6.0-test10)，我没有存档这个提交，也没有查 2.4.25 的对应提交。

#### 2.3.10 4.4：握到一半的记录放进全机连接表，上限直接比 backlog

这是第三篇待核 14 的答案，在第 5 节写。这里只记两次提交。

2015-10-02(2015-10-03 合入)，Eric Dumazet，进 4.4-rc1：

> In this patch, we insert request sockets into TCP/DCCP
> regular ehash table (where ESTABLISHED and TIMEWAIT sockets
> are) instead of using the per listener hash table.

意思是：这个补丁把 request socket 插进 TCP/DCCP 通常的连接表(ESTABLISHED 和 TIMEWAIT 的 socket 也放在那里)，不再用每个监听 socket 自己的哈希表。

来源：Eric Dumazet，提交 079096f103fa "tcp/dccp: install syn_recv requests into ehash table"，2015-10-02，https://github.com/torvalds/linux/commit/079096f103faca2dd87342cca6f23d4b34da8871 。一类。存档 `F-21-commit-remove-max-qlen-log.txt` 第 127 到 129 行。

> ACK packets find SYN_RECV pseudo sockets without having
> to find and lock the listener.

意思是：ACK 包找到 SYN_RECV 的假 socket，不需要先找到并锁住监听 socket。

来源：同上。一类。存档 `F-21-commit-remove-max-qlen-log.txt` 第 131 到 132 行。

#### 2.3.11 4.10：握完了的队列满了，SYN 阶段就丢

2016-10-26 Eric Dumazet，进 4.10-rc1(4.10 发布日 2017-02-19)：

> Per listen(fd, backlog) rules, there is really no point accepting a SYN,
> sending a SYNACK, and dropping the following ACK packet if accept queue
> is full, because application is not draining accept queue fast enough.

意思是：按 listen(fd, backlog) 的规则，如果 accept 队列满了，接收 SYN、发 SYNACK，然后把接下来的 ACK 丢掉，其实没有意义，因为应用取队列取得不够快。

来源：Eric Dumazet，提交 5ea8ea2cb7f1 "tcp/dccp: drop SYN packets if accept queue is full"，2016-10-26，https://github.com/torvalds/linux/commit/5ea8ea2cb7f1d0db15762c9b0bb9e7330425a071 。一类。存档 `F-24-commit-drop-syn-accept-full.txt` 第 13 到 15 行。

> This behavior is fooling TCP clients that believe they established a
> flow, while there is nothing at server side.

意思是：这种行为会骗到 TCP 客户端，它们以为连接建立了，其实服务端什么也没有。

来源：同上。一类。存档 `F-24-commit-drop-syn-accept-full.txt` 第 17 到 18 行。

第三篇 §9.1 的实测(backlog=2，客户端同时发 6 个，服务端只建成 3 条、`ListenOverflows 18`、`TCPReqQFullDoCookies 3`)，我对照 7.0 的代码做的推断，没有另外验证：6 个 SYN 几乎同时到，这时等 accept 的队列还是空的，`sk_acceptq_is_full` 为假(F-18 第 84 行)，所以 SYN-ACK 都发了；握到一半的队列留到 backlog + 1 = 3 个就满，其余 3 个走 cookie(对上 `TCPReqQFullDoCookies 3`)；之后各个第三个包到来，等 accept 的队列只放得下 3 个，其余的在建子 socket 时被丢掉，不回复位(对上 `ListenOverflows` 和 `TcpOutRsts 0`)。丢第三个包那一段的代码我没有存档。

### 2.4 当时放弃了哪些做法

至少找到五个，每个有原话。

1. BSD 的 3/2 放宽。Linux 2.0 的注释明说不要(见 2.1，F-30 第 40 到 41 行："That's just too gross.")。

> That's just too gross.

意思是：这太难看了。

来源：Linux 2.0.21 `net/ipv4/tcp_input.c` 注释。一类。存档 `F-30-v2021-conn-request.txt` 第 41 行。(注释没署名。)

2. 加大握到一半的队列。Phrack、Bernstein 都说不解决问题(见 2.2，F-14 第 700 行；F-12 第 11 行)。Phrack 给的理由：

> In
> comparision with the difficulty of an attacker simply sending more packets,
> the memory requirements of the additional connection-establishment structures
> is prohibitively expensive.

意思是：和攻击者多发一些包的难度比，多加的建立连接用的数据结构要花的内存贵得吓人。

来源：daemon9，Phrack 第 48 期第 13 篇。一类。存档 `F-14-phrack48-neptune.txt` 第 700 到 703 行。

3. 在网络边缘做 SYN 代理，或让 ISP 过滤伪造来源。NANOG 上有人提 SYN 代理(F-17 第 30 到 32 行)；CERT 公告要求 ISP 装过滤器：

> We STRONGLY urge you to install these filters in your routers to protect your customers against this type of an attack.

意思是：强烈要求你们在路由器上装这些过滤器，保护你们的客户免受这类攻击。

来源：CERT，公告 CA-96.21。一类。存档 `F-15-cert-ca-96-21.txt` 第 48 行。

4. Bernstein 自己最早的方案。他的第一个方案不满足"初始序号要递增"的要求(F-12 第 39 行)，被 Schenk 改成在客户端初始序号上加数；他还提过另一个方案：能避免"客户端发完第三个包就以为连上了、服务端却没记录"的冻结问题，但每个连接要多发包、多延迟：

> (An alternate proposal eliminates #3
> but adds extra packets and latency to each connection.)

意思是：另一个方案能消除第 3 项代价(跨不可靠链路时客户端侧连接冻住的可能)，但每个连接要多发包、多延迟。

来源：D. J. Bernstein，邮件 "implementation details"，1996-10-02。一类。存档 `F-13-bernstein-syncookies-archive.txt` 第 496 到 497 行。

5. Schenk 提出的"平时照常保存，只有被攻击时才用 cookie"后来成了 Linux 的做法(F-13 第 546 到 549 行；F-38 里也是 `tcp_lastsynq_overflow` 之后才接受 cookie)。

6. Linux 把默认关 cookie，理由在文档里，是 cookie 违反协议、不能用扩展(见 2.3.4)。到 2009 年才试着改成开。

7. 尾部丢弃：2.1.53 加的 `sysctl_tcp_syn_taildrop`，2.1.93 去掉(F-33 第 53、95 行；F-35 里不再有)。没有找到理由。

### 2.5 留下什么遗憾

1. cookie 丢信息的问题没有根治。2008 年靠时间戳补回 SACK 和窗口扩大，但客户端没有时间戳选项就补不回(F-28)；MSS 只剩 4 档(F-29)。文档到 7.0 还保留"syncookies seriously violate TCP protocol"这段话(F-20 第 72 到 77 行，原文和 2.3.41 一致，见下)。

> syncookies seriously violate TCP protocol, do not allow
> to use TCP extensions, can result in serious degradation
> of some services (f.e. SMTP relaying)

意思是：syncookie 严重违反 TCP 协议，不允许使用 TCP 扩展，可能让某些服务严重变差(比如 SMTP 中继)。

来源：Linux v7.0 `Documentation/networking/ip-sysctl.rst`，`tcp_syncookies` 一节。一类。存档 `F-20-v70-sysctl-defaults-docs.txt` 第 72 到 74 行。

2. backlog 的含义一直在变，文档和代码不同步。man 页说 2.2 起 backlog 管握完的队列，"握到一半的由 `tcp_max_syn_backlog` 管"，但 4.4 以后这句话不再成立(F-21)，man 页(F-11 第 97 到 103 行)还是老说法。这是 7.0 实测上限等于 backlog + 1 而不是 `tcp_max_syn_backlog` 的原因(第 5 节)。

3. 握到一半的上限比较写成 `>=`(4.4)，让 `listen(fd, 0)` 在没开 cookie 的情况下一个连接都建不起来；2025 年才有人报：

> If the backlog of listen() is set to zero, sk_acceptq_is_full() allows
> one connection to be made, but inet_csk_reqsk_queue_is_full() does not.

意思是：如果 listen 的 backlog 设成 0，`sk_acceptq_is_full()` 允许建一个连接，但 `inet_csk_reqsk_queue_is_full()` 不允许。

来源：Zhongqiu Duan，提交 3479c7549fb1 "tcp/dccp: allow a connection when sk_max_ack_backlog is zero"，2025-01-02，https://github.com/torvalds/linux/commit/3479c7549fb1dfa7a1db4efb7347c7b8ef50de4b 。一类。存档 `F-22-commit-backlog-zero-fix.txt` 第 13 到 14 行。

> Fixes: ef547f2ac16b ("tcp: remove max_qlen_log")

意思是：说明这个问题是 4.4 那次提交带来的。

来源：同上。一类。存档 `F-22-commit-backlog-zero-fix.txt` 第 23 行。从 4.4(2016-01-10)到 6.13(2025-01-19)约 9 年。

4. 4.4 以前，握到一半的上限被 2 的幂取整，作者自己说"不友好"：

> Also rounding to powers of two was not very friendly.

意思是：取成 2 的幂也不太友好。

来源：Eric Dumazet，提交 ef547f2ac16b "tcp: remove max_qlen_log"，2015-10-02。一类。存档 `F-21-commit-remove-max-qlen-log.txt` 第 18 行。

5. 握完了队列满了，早期是第三个包悄悄丢，客户端以为连上了(4.10 才改成 SYN 阶段就丢，F-24)；但 `listen` 的 backlog 为 0、`tcp_abort_on_overflow` 文档里"如果打开会伤害你的客户"的警告至今还在(F-41 第 13 到 15 行；v7.0 文档 F-20 第 36 到 38 行没有存，F-41 里有)。

6. 默认值长期偏小：`somaxconn` 128 用了 20 多年(F-25)；`tcp_max_syn_backlog` 在 2.3.41 的注释里就说 128 "完全不够"(F-39)。

## 3 外面的源头

backlog 和两个队列：Berkeley 的 socket 实现(4.2BSD，1983)，见 2.1 的 F-01 到 F-06、F-10。

3/2 的系数：同样来自 4.2BSD 的 `sonewconn`(F-02 第 118 行)。4.2BSD 的源码里没有注释解释为什么是 3/2(我只在存档里看了这一个函数的前后，没有看到理由)。Linux 2.0 的注释说它是"fudge factor"(F-30 第 40 到 41 行)。

SYN 洪水：1996 年的两份原始来源(Phrack 第 48 期，CERT CA-96.21)，被攻击方的说法(Rosen，F-16)。

SYN cookie：Bernstein、Schenk 1996 年 9 月到 10 月，邮件原件在 cr.yp.to 上(F-13)。

TCP Fast Open：RFC 7413，2014 年 12 月，作者 Cheng、Chu、Radhakrishnan、Jain(都在 Google)，Experimental：

> This document describes an experimental TCP mechanism called TCP Fast
> Open (TFO).

意思是：这份文档描述一个叫 TCP Fast Open(TFO)的实验性 TCP 机制。

来源：Y. Cheng 等，RFC 7413，2014-12，https://www.rfc-editor.org/rfc/rfc7413.txt 。一类。存档 `F-42-rfc7413-tfo.txt` 第 23 到 24 行。

它和这个零件的关系：TFO 让 SYN 里带数据，服务端要在握手完成前就建子 socket，所以也要限制数量：

> In additon to the use of TFO cookie, a simple max_qlen based scheme
> is put in place to fend off spoofed TFO attack.

意思是：除了用 TFO cookie，还加了一个简单的、基于 `max_qlen` 的办法来挡伪造的 TFO 攻击。

来源：Jerry Chu，提交 168a8f58059a "tcp: TCP Fast Open Server - main code path"，2012-08-31，进 3.7-rc1，https://github.com/torvalds/linux/commit/168a8f58059a22feb9e9a2dcc1b8053dbbbc12ef 。一类。存档 `F-08-commit-tfo-base-and-server.txt` 第 64 到 65 行。

TFO 的公共部分：Yuchung Cheng，提交 2100c8d2d9db，2012-07-19，进 3.6-rc1(`git describe --contains`)，说明里写明"这个补丁实现客户端和服务端共用的代码"：

> This patch impelements the common code for both the client and server.

意思是：这个补丁实现客户端和服务端共用的代码。

来源：Yuchung Cheng，提交 2100c8d2d9db "net-tcp: Fast Open base"，2012-07-19，https://github.com/torvalds/linux/commit/2100c8d2d9db23c0a09901a782bb4e3b21bee298 。一类。存档 `F-08-commit-tfo-base-and-server.txt` 第 13 行。客户端的提交我没有存档。

## 4 线索核对

| 线索编号 | 线索说的 | 结果 | 凭据 |
|---|---|---|---|
| F1 | 1996 年 9 月纽约的 ISP Panix 被 SYN 洪水攻击 | 对。开始于 9 月 6 日，Panix 的老板 Rosen 和 Bernstein 的网页都这么写 | F-16 第 13 行；F-12 第 8 行 |
| F1 | Phrack 第 48 期有一篇讲这种攻击的文章 | 对，第 13 篇《Project Neptune》，作者 daemon9 / route / infinity。但日期有出入：文中署 1996 年 7 月，网站标这期发行日期 1996-01-09，没有查哪个对 | F-14 第 17、103 行 |
| F1 | CERT 发过公告 CA-96.21 | 对。最初发布 1996-09-19，标题 TCP SYN Flooding and IP Spoofing Attacks。我取到的是 1997-09-24 修订过的版本，公告里没有点名"两本地下杂志"是哪两本(Rosen 说是 2600 和 Phrack) | F-15 第 8、16 行；F-16 第 14 行 |
| F2 | SYN cookie 是 Bernstein 和 Eric Schenk 1996 年提出的 | 对，有补充。Bernstein 说他 9 月 16 日指出；Schenk 的想法有两点(在客户端序号上加东西、平时照常保存只在被攻击时用 cookie)；Metzger 也声称更早提过，有争议。"最早"在 Bernstein 自己的网页上有他自己的说法，我没有取到 9 月 16 日那封原邮件(邮件列表存档从 9 月 25 日开始) | F-12 第 12、37 到 39 行；F-13 第 546 到 549 行 |
| F2 | Bernstein 的网站 cr.yp.to/syncookies.html 上有当时邮件的存档 | 对，在 cr.yp.to/syncookies/archive，共 1022 行，起于 1996-09-25，止于 1999-02-15 | F-13 |
| F3 | Linux 的 `net/ipv4/syncookies.c` 是 Andi Kleen 1997 年写的 | 对。文件头 "Copyright (C) 1997 Andi Kleen"，基于 Bernstein 和 Schenk 的想法。主线里最早在 2.1.44pre3(2.1.44 正式版日期 1997-07-07)。另有说法(Bernstein 网页)：Linux 的实现是 Eric Schenk 1997 年 2 月放出的，那是一份 2.0.29 的外部补丁。两份记录都留 | F-38 第 8 到 9、16 行；F-12 第 12 行；F-13 第 994 行 |
| F4 | 2008 年 Florian Westphal 用时间戳选项把窗口倍数和 SACK 这些信息塞回 cookie | 对。提交 4dfc28170259，2008-04-10，进 2.6.26。说明里写"基于 Glenn Griffin 更早的工作"。只在客户端支持时间戳时才有用。ECN 是 2010 年另一个提交(172d69e63c7f，标题里写"add support for ECN"，我没有存档) | F-28 第 13 到 24 行 |
| F5 | 4.4(2015)Eric Dumazet 的 lockless listener 之后，握到一半的记录放进了全机的连接表 | 对。提交 079096f103fa，2015-10-02，进 4.4-rc1，4.4 发布日 2016-01-10。"全机的连接表"原文是"TCP/DCCP regular ehash table (where ESTABLISHED and TIMEWAIT sockets are)" | F-21 第 128 到 132 行 |
| F6 | somaxconn 默认从 128 改到 4096 是 5.4(2019) | 对。提交 19f92a030ca6，2019-10-30，进 5.4-rc6，5.4 发布日 2019-11-24 | F-25 第 7 行起 |
| F7 | TCP Fast Open 是 Yuchung Cheng 等，3.6 到 3.7(2012)，RFC 7413 | 对。公共部分 Yuchung Cheng，2012-07-19，3.6；服务端 Jerry Chu，2012-08-31，3.7。RFC 7413 是 2014 年 12 月，作者 Cheng、Chu、Radhakrishnan、Jain。客户端的提交没有存档 | F-08；F-42 第 11 到 16 行 |
| 范围 1 | BSD 里一个数管几个队列、3/2 的系数 | 对。一个数 `so_qlimit` 管两个队列合起来，两个队列长度之和大于 3/2 倍就拒绝 | F-02 第 118 行；F-03 |
| 范围 2 | Linux 2.2 把 backlog 改成只管"握完了"的队列(man 页有一句) | 对。man 页 `listen(2)` 有这句；源码里引入在 2.1.53(关着)，打开在 2.1.93；2.2.0 里 SYN 阶段比 `tcp_max_syn_backlog`，第三个包阶段比 backlog | F-11 第 97 到 100 行；F-33、F-35、F-36 |

## 5 回填前面文章的待核项

### 待核 14：握到一半的上限实测是 backlog + 1，而不是 `tcp_max_syn_backlog`

结论：v7.0 里判断"握到一半的太多了"的函数是 `inet_csk_reqsk_queue_is_full`，它比的是监听 socket 上的 `sk_max_ack_backlog`，也就是 listen 传进来的 backlog(被 `somaxconn` 封顶后的值)。比较写成 `>`，所以握到一半的记录最多能留 backlog + 1 个，再来就走 cookie。`tcp_max_syn_backlog` 在 7.0 里只剩一个用处：没开 cookie 时，限制"最后四分之一"只留给已经证明活着的目的地。

代码，v7.0：

> static inline int inet_csk_reqsk_queue_is_full(const struct sock *sk)
> {
> return inet_csk_reqsk_queue_len(sk) > READ_ONCE(sk->sk_max_ack_backlog);
> }

意思是：握到一半的记录数大于监听 socket 上的 backlog，就算"满"。

来源：Linux v7.0 `include/net/inet_connection_sock.h`，https://github.com/torvalds/linux/blob/v7.0/include/net/inet_connection_sock.h 。一类。存档 `F-19-v70-is-full-helpers.txt` 第 16 到 19 行。

`tcp_conn_request` 里用它：

> if (syncookies == 2 || inet_csk_reqsk_queue_is_full(sk)) {
> want_cookie = tcp_syn_flood_action(sk,
> rsk_ops->slab_name);
> if (!want_cookie)
> goto drop;
> }

意思是：`tcp_syncookies` 为 2(无条件发)，或者握到一半的队列满了，就进 `tcp_syn_flood_action`，它在开了 cookie 时返回 true(用 cookie)，否则丢掉这个 SYN。

来源：Linux v7.0 `net/ipv4/tcp_input.c` 的 `tcp_conn_request`，https://github.com/torvalds/linux/blob/v7.0/net/ipv4/tcp_input.c 。一类。存档 `F-18-v70-tcp-conn-request.txt` 第 76 到 81 行。

`tcp_syn_flood_action` 里打印第三篇 §9.2 看到的那行日志(`Possible SYN flooding on port ...`，F-18 第 35 行)，并在开 cookie 时给 `TCPReqQFullDoCookies` 加 1(第 21 行起)，没开时给 `TCPReqQFullDrop` 加 1。

`tcp_max_syn_backlog` 在 7.0 的唯一用处：

> /* Kill the following clause, if you dislike this way. */
> if (!syncookies &&
> (max_syn_backlog - inet_csk_reqsk_queue_len(sk) <
> (max_syn_backlog >> 2)) &&
> !tcp_peer_is_proven(req, dst)) {
> /* Without syncookies last quarter of
> * backlog is filled with destinations,
> * proven to be alive.

意思是：没开 cookie 时，如果 `tcp_max_syn_backlog` 减去当前队列长度，小于 `tcp_max_syn_backlog` 的四分之一(也就是队列用到了最后四分之一)，并且这个对端没有被证明过是活的，就丢掉。这一条的注释也说，没有 cookie 时最后四分之一只留给已证明活着的目的地。

来源：Linux v7.0 `net/ipv4/tcp_input.c` 的 `tcp_conn_request`。一类。存档 `F-18-v70-tcp-conn-request.txt` 第 134 到 141 行。

第三篇实测的 backlog 是 2 和 4 时握到一半的分别是 3 和 5，说明 `sk_max_ack_backlog` 就是 listen 给的数：`qlen > backlog` 在 qlen 等于 backlog + 1 时才为真，所以此时队列里已经有 backlog + 1 个。这台机器的 `tcp_max_syn_backlog` 是 256，和实测无关；也就是说，上限不是它。

握完了的队列在同一个函数里也有判断：

> if (sk_acceptq_is_full(sk)) {
> NET_INC_STATS(sock_net(sk), LINUX_MIB_LISTENOVERFLOWS);
> goto drop;
> }

意思是：等 accept 的队列满了，给 `ListenOverflows` 加 1，丢掉这个 SYN。

来源：Linux v7.0 `net/ipv4/tcp_input.c` 的 `tcp_conn_request`。一类。存档 `F-18-v70-tcp-conn-request.txt` 第 84 到 87 行。

#### 改成这样的提交

提交 ef547f2ac16b "tcp: remove max_qlen_log"，作者 Eric Dumazet，2015-10-02，进 4.4-rc1(4.4 发布日 2016-01-10)。说明：

> This control variable was set at first listen(fd, backlog)
> call, but not updated if application tried to increase or decrease
> backlog. It made sense at the time listener had a non resizeable
> hash table.

意思是：这个控制变量在第一次 listen(fd, backlog) 时设置，应用后来想加大或减小 backlog 时它不更新。它在监听 socket 有一张不能改大小的哈希表的时候是说得通的。

来源：Eric Dumazet，提交 ef547f2ac16b，2015-10-02，https://github.com/torvalds/linux/commit/ef547f2ac16bd9d77a780a0e7c70857e69e8f23f 。一类。存档 `F-21-commit-remove-max-qlen-log.txt` 第 13 到 16 行。

> Also rounding to powers of two was not very friendly.

意思是：取成 2 的幂也不太友好。

来源：同上。一类。存档 `F-21-commit-remove-max-qlen-log.txt` 第 18 行。

改动前后的代码在同一存档的 diff 里(行首带 `-`、`+`，不引用)：

- 之前(第 65 行起)：`reqsk_queue_is_full` 返回 `reqsk_queue_len(queue) >> queue->max_qlen_log`，也就是队列长度达到 2 的 `max_qlen_log` 次方就算满；`max_qlen_log` 在 `reqsk_queue_alloc` 里(第 81 到 85 行)这样算：backlog 和 `sysctl_max_syn_backlog` 取小，至少 8，加 1 后取 2 的幂的对数。所以 4.4 以前，`tcp_max_syn_backlog` 是上限的一部分(取小)，而且结果被取整成 2 的幂。
- 之后(第 32 行)：`inet_csk_reqsk_queue_is_full` 返回 `inet_csk_reqsk_queue_len(sk) >= sk->sk_max_ack_backlog`。`tcp_max_syn_backlog` 不再参与。

这次提交说明里没有说"为什么不再用 `tcp_max_syn_backlog` 封顶"，只说了 `max_qlen_log` 的两个毛病(不随 backlog 变、取 2 的幂)。同一批 4.4 的提交(079096f103fa)把握到一半的记录挪进全机连接表，原来每个监听 socket 一张的哈希表(这张表的大小才是 `tcp_max_syn_backlog` 要对应的东西，2.3.41 的文档里写着 "TCP_SYNQ_HSIZE*16<=tcp_max_syn_backlog" 这样的限制，F-41 第 43 到 47 行)不存在了，所以也就没有再用它来封顶的理由——这是我从两次提交说明和 2.3.41 文档推出来的，提交说明里没有这样写。

之后的两次小改：

- 4.4 的修补，提交 acb4a6bfc80d(2015-10-06)："Some applications use a listen() backlog of 1."，因为旧内核"悄悄用至少 4 的 `qlen_log`"(原文：`Prior kernels were silently enforcing a qlen_log of 4`)，补一个 `max(8U, ...)`，只影响 SYN-ACK 重传次数(7.0 的 `reqsk_timer_handler` 里仍有 `max(8U, ...)`)。这个提交我没有存档，只有 `git show` 的读数，不引原文。
- 比较号 `>=` 改 `>`：提交 3479c7549fb1，Zhongqiu Duan，2025-01-02，进 6.13(6.13 发布日 2025-01-19)，说明见 2.5 第 3 条。这就是"backlog + 1"的来历。4.4 到 6.12 的内核上，握到一半的上限正好是 backlog；6.13 起是 backlog + 1。第三篇实测用的 7.0 在 6.13 之后，所以是 backlog + 1。

> This patch tries to keep consistent with 64a146513f8f ("[NET]: Revert
> incorrect accept queue backlog changes.").

意思是：这个补丁想和 2007 年那个提交保持一致(也就是 backlog 为 N 就允许 N+1 个)。

来源：Zhongqiu Duan，提交 3479c7549fb1。一类。存档 `F-22-commit-backlog-zero-fix.txt` 第 19 到 21 行。

对第三篇正文的建议，只写事实：

- "由 `tcp_max_syn_backlog` 决定"在 2.3.41(2000)到 4.3(2015)是对的，而且还要取 2 的幂，同时受 backlog 限制(2006 年起)。
- 4.4(2016-01 发布)以后不对了：上限是 backlog。6.13 以后是 backlog + 1。
- man 页(F-11 第 99 到 103 行)仍写"握到一半的由 `tcp_max_syn_backlog` 管；开了 cookie 就没有上限"，我取到的是当前的 man 页，没有查它改没改。

## 6 没查到的

- 1996 年 9 月 Panix 自己当时发的公告原文。Rosen 的会议摘要是事后写的(没有写日期)。Cypherpunks 上转载的 Panix 状态通知(diswww.mit.edu/menelaus/cpunks/65294)这台机器连不上(超时)。NANOG 邮件我只取到了两条(存了一条)，没有 Panix 本人发的那一条。
- Bernstein 1996-09-16 的那封原邮件(列表存档从 09-25 开始)。
- Eric Schenk 1997 年的补丁源码(他主页上的 `tcp-syncookies-patch-1.gz`)，没试。
- Eric Schenk 当时在 Linux netdev 列表上发的原邮件，没有取到。
- 1.3.2 把 backlog 上限从 5 改成 128 的作者和理由。linux-old 里是导入提交，没有说明。Phrack 表里 Linux 1.2.x 的 backlog 写 10，我没查出这个数的来历(1.2.10 的源码是 5)。
- 2.1.53 把 `tcp_max_syn_backlog` 定成 1024 的理由；2.1.93 去掉 `sysctl_tcp_syn_taildrop` 的理由。linux-old 的提交没有说明。
- 2.3.41 里 "256 cures most of problems" 那条实验的做法和做实验的人。
- `TCP_DEFER_ACCEPT` 的来历。只用 `-S` 查到 linux-old 的 "Import 2.3.38pre1" 里第一次出现这个名字(没有存档)，没有读上下文，没有作者。
- `tcp_abort_on_overflow` 的作者和理由：2.3.41pre2 第一次出现(只有文档存档 F-41)。
- `tcp_synack_retries` 默认 5 的由来，以及文档"~180 秒"改成"31 秒"是哪次改的。2.3.41 以前的 2.2 里没有这个 sysctl，我没有去看 2.2 用的是什么常量。
- TCP Fast Open 客户端那次提交和 `tcp_fastopen` 的默认值历史。
- Glenn Griffin 更早的 SYN cookie 工作(IPv6 和 TCP 选项的版本)：只在 `git log` 标题里看到 c6aefafb7ec6 "[TCP]: Add IPv6 support to TCP SYN cookies"，2008-02-07。
- 2.4.25 里 `somaxconn` 可调的那个提交(man 页说 2.4.25)。本地 linux-bk 里的是 2.6.0-test10 的 217e86f8ee，没有存档。
- 第三篇 §9.1 里 `ListenOverflows 18` 这个数是怎么凑出来的(每条连接每次重发各丢一次)，我没有对照代码核对；丢第三个包的那段代码(`tcp_check_req`、`tcp_v4_syn_recv_sock` 一带)没有存档。

## 7 和常见说法不一样的

- "半连接队列由 `tcp_max_syn_backlog` 决定"：2000 年到 2015 年的内核里大体对，但 4.4 以后不对，6.13 以后上限是 backlog + 1(见第 5 节)。
- "Linux 2.2 起 backlog 只管全连接队列"：源码里 2.1.53(1997-09)就有新语义的代码，但直到 2.1.93(1998-04)才打开；man 页只说"2.2 起"。
- "SYN cookie 是 Linux 的实现者 Andi Kleen 发明的"：不是。想法来自 Bernstein 和 Schenk，Kleen 的文件头自己写明"基于他们的想法"。
- "SYN cookie 的 Linux 实现是 Eric Schenk 写的"(Bernstein 网页的说法)：Schenk 有一份 2.0.29 的外部补丁(1997-02)，但进主线的 `syncookies.c` 文件头署的是 Andi Kleen。
- 3/2 的系数：BSD 的 4.2 和 4.3 都有，Linux 没有(2.0 注释明说不要)。Phrack 的表还写 Linux 1.2.x 没有这个宽限。
- "backlog 就是排队的连接数"：在 BSD 里最多能排 backlog 的 3/2 再加 1；Linux 2.0 里等于 backlog(两类连接合计)；Linux 2.2 起握完了的队列是 backlog + 1(2.2.0 的代码就是 `>`，2007 年撤销的是别人改错的)。
- Bernstein 网页说 cookie 编码里有 "top 5 bits: t mod 32, next 3 bits: MSS, bottom 24 bits: 秘密函数"；Linux 第一版的代码里：`isn |= i`，`i` 是 MSS 表下标(F-38 第 95 行)，计数器是 `jiffies/HZ >> 6`(第 84 行)，对得上"每 64 秒一个计数"。但 Linux 这一版和 Bernstein 的 5+3+24 不完全一样(Bernstein 是把客户端的初始序号加上去，Linux 的 `make_syncookie` 把客户端序号放进哈希)，我没有逐位对照。

## 8 给别的零件的线索

- 零件 J(定时器，SYN-ACK 重传)：`tcp_synack_retries` 默认 5，文档 2.3.41 写 "~180seconds"、7.0 写 "31 秒 / 63 秒"(F-41 第 8 行；F-20 第 54 到 56 行)。2.3.41 的 `tcp_v4_conn_request` 里握到一半的记录有独立的超时(`tcp_synq_young` 等)。
- 零件 B/C(握手，ISN)：Andi Kleen 1997-02-02 邮件说 Linux 当时的初始序号是 "SHA(16byte secret,saddr,daddr,sport,dport)+1Mhz counter"(F-13 第 953 到 955 行)。
- 零件 B/C(TIME_WAIT)：7.0 的 `tcp_conn_request` 里 "TW buckets are converted to open requests without limitations"(F-18 第 68 到 72 行)，对应 2.3.41 的 `!isn`(F-39 第 38 行)。
- 零件 K 或其他(TCP 选项协商)：2008 年 cookie 靠时间戳带回 SACK 和窗口扩大，这决定了这些选项在被洪水攻击时是否能用。
- 第三篇 §4.2：`tcp_conn_request`、`tcp_v4_syn_recv_sock` 是 2.0 时代 `tcp_conn_request`(`tcp_input.c`)和 2.1.53 以后 `tcp_v4_conn_request`(`tcp_ipv4.c`)的后代。
- Y(版本表)：本记录用到的压缩包日期：1.2.10 = 1995-06-12；1.3.2 = 1995-06-16；1.3.16 = 1995-08-08；1.3.17 = 1995-08-09；2.0.21 = 1996-09-20；2.1.43 = 1997-06-16；2.1.44 = 1997-07-07；2.1.53 = 1997-09-04；2.1.92 = 1998-04-02；2.1.93 = 1998-04-07；2.1.112 = 1998-07-28；2.2.0 = 1999-01-26；2.3.41 = 2000-01-28。(来自 kernel.org 目录页，没有存档。)

## 9 存档清单

| 存档文件名 | 网址 | 是什么 | 一类/二类/三类 |
|---|---|---|---|
| F-01-bsd42-uipc-socket.txt | https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/src/sys/sys/uipc_socket.c | 4.2BSD `uipc_socket.c`(`solisten`) | 一类 |
| F-02-bsd42-uipc-socket2.txt | https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/src/sys/sys/uipc_socket2.c | 4.2BSD `uipc_socket2.c`(`sonewconn`，3/2) | 一类 |
| F-03-bsd42-socketvar-h.txt | https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/src/sys/h/socketvar.h | 4.2BSD `socketvar.h`(`so_q0`、`so_q`、`so_qlimit`) | 一类 |
| F-04-bsd42-socket-h.txt | https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/src/sys/h/socket.h | 4.2BSD `socket.h`(`SOMAXCONN` 5) | 一类 |
| F-05-bsd43-uipc-socket.txt | https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_3/usr/src/sys/sys/uipc_socket.c | 4.3BSD `uipc_socket.c` | 一类 |
| F-06-bsd43-uipc-socket2.txt | https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_3/usr/src/sys/sys/uipc_socket2.c | 4.3BSD `uipc_socket2.c` | 一类 |
| F-08-commit-tfo-base-and-server.txt | https://github.com/torvalds/linux/commit/2100c8d2d9db23c0a09901a782bb4e3b21bee298 | TFO 公共部分提交说明 + 服务端主路径提交说明(168a8f58059a) | 一类 |
| F-10-bsd43-listen-man2.txt | https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_3/usr/man/man2/listen.2 | 4.3BSD `listen(2)` 手册 | 一类 |
| F-11-man2-listen.txt | https://man7.org/linux/man-pages/man2/listen.2.html | Linux `listen(2)` 手册(当前版) | 一类 |
| F-12-bernstein-syncookies.txt | https://cr.yp.to/syncookies.html | Bernstein 的 SYN cookies 页面 | 一类(作者本人事后写的) |
| F-13-bernstein-syncookies-archive.txt | https://cr.yp.to/syncookies/archive | syncookies 邮件列表存档 1996-09 到 1999-02 | 一类 |
| F-14-phrack48-neptune.txt | http://phrack.org/issues/48/project-neptune.html | Phrack 48 期第 13 篇 Project Neptune | 一类(目录页上的发行日期是三类) |
| F-15-cert-ca-96-21.txt | https://web.archive.org/web/1997/http://www.cert.org/advisories/CA-96.21.tcp_syn_flooding.html | CERT 公告 CA-96.21(1997 年快照) | 一类 |
| F-16-rosen-panix-dimacs.txt | https://archive.dimacs.rutgers.edu/Workshops/Threats/Rosen.html | Panix 老板 Rosen 的研讨会摘要 | 一类(被攻击方自己，事后写) |
| F-17-nanog-panix-0909.txt | https://web.archive.org/web/2020/https://mailman.nanog.org/pipermail/nanog/1996-September/115628.html | NANOG 邮件 1996-09-17(Dillon) | 二类 |
| F-18-v70-tcp-conn-request.txt | https://github.com/torvalds/linux/blob/v7.0/net/ipv4/tcp_input.c | v7.0 `tcp_syn_flood_action` 和 `tcp_conn_request` | 一类 |
| F-19-v70-is-full-helpers.txt | https://github.com/torvalds/linux/blob/v7.0/include/net/inet_connection_sock.h | v7.0 `inet_csk_reqsk_queue_is_full`、`sk_acceptq_is_full` | 一类 |
| F-20-v70-sysctl-defaults-docs.txt | https://github.com/torvalds/linux/blob/v7.0/Documentation/networking/ip-sysctl.rst | v7.0 默认值：`tcp_ipv4.c` 片段、`tcp.h` 的 `TCP_SYNACK_RETRIES`、sysctl 文档 | 一类 |
| F-21-commit-remove-max-qlen-log.txt | https://github.com/torvalds/linux/commit/ef547f2ac16bd9d77a780a0e7c70857e69e8f23f | 提交 ef547f2ac16b(含 diff)+ 079096f103fa 的说明 | 一类 |
| F-22-commit-backlog-zero-fix.txt | https://github.com/torvalds/linux/commit/3479c7549fb1dfa7a1db4efb7347c7b8ef50de4b | 提交 3479c7549fb1 | 一类 |
| F-23-commit-n-plus-1-revert.txt | https://github.com/torvalds/linux/commit/64a146513f8f12ba204b7bf5cb7e9505594ead42 | 提交 64a146513f8f | 一类 |
| F-24-commit-drop-syn-accept-full.txt | https://github.com/torvalds/linux/commit/5ea8ea2cb7f1d0db15762c9b0bb9e7330425a071 | 提交 5ea8ea2cb7f1 | 一类 |
| F-25-commit-somaxconn-4096.txt | https://github.com/torvalds/linux/commit/19f92a030ca6d772ab44b22ee6a01378a8cb32d4 | 提交 19f92a030ca6 + 623d0c2db020 | 一类 |
| F-26-commit-tune-syn-backlog-2010.txt | https://github.com/torvalds/linux/commit/c5ed63d66f24fd4f7089b5a6e087b0ce7202aa8e | 提交 c5ed63d66f24 | 一类 |
| F-27-commit-size-listen-hash-2006.txt | https://github.com/torvalds/linux/commit/72a3effaf633bcae9034b7e176bdbd78d64a71db | 提交 72a3effaf633 | 一类 |
| F-28-commit-syncookie-timestamps.txt | https://github.com/torvalds/linux/commit/4dfc2817025965a2fc78a18c50f540736a6b5c24 | 提交 4dfc28170259 | 一类 |
| F-29-commit-cookie-mss-four.txt | https://github.com/torvalds/linux/commit/086293542b991fb88a2e41ae7b4f82ac65a20e1a | 提交 086293542b99 | 一类 |
| F-30-v2021-conn-request.txt | https://cdn.kernel.org/pub/linux/kernel/v2.0/linux-2.0.21.tar.gz#net/ipv4/tcp_input.c | 2.0.21 `tcp_conn_request` 片段 | 一类 |
| F-31-v2021-send-synack.txt | https://cdn.kernel.org/pub/linux/kernel/v2.0/linux-2.0.21.tar.gz#net/ipv4/tcp_output.c | 2.0.21 `tcp_send_synack` 末尾 | 一类 |
| F-32-v2021-inet-listen.txt | https://cdn.kernel.org/pub/linux/kernel/v2.0/linux-2.0.21.tar.gz#net/ipv4/af_inet.c | 2.0.21 `inet_listen` + `socket.h` 的 `SOMAXCONN` | 一类 |
| F-33-v2153-tcp-ipv4-new-listen.txt | https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.53.tar.gz#net/ipv4/tcp_ipv4.c | 2.1.53 `tcp_ipv4.c` 文件头和 `tcp_v4_conn_request` | 一类 |
| F-34-v1210-v132-v1317-backlog.txt | https://cdn.kernel.org/pub/linux/kernel/v1.2/linux-1.2.10.tar.gz#net/inet/af_inet.c | 1.2.10、1.3.2、1.3.17 的 `inet_listen` 片段和 1.3.17 的 diff | 一类 |
| F-35-v2193-tcp-ipv4-new-listen-default.txt | https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.93.tar.gz#net/ipv4/tcp_ipv4.c | 2.1.93 `tcp_ipv4.c` 片段和 `tcp.h` 的 `TCP_NEW_LISTEN` | 一类 |
| F-36-v220-conn-request.txt | https://cdn.kernel.org/pub/linux/kernel/v2.2/linux-2.2.0.tar.gz#net/ipv4/tcp_ipv4.c | 2.2.0 `tcp_v4_conn_request`、`tcp_v4_syn_recv_sock` 片段 | 一类 |
| F-37-v21112pre2-max-syn-128.txt | https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.112.tar.gz#net/ipv4/tcp_ipv4.c | 2.1.112pre2 的 `sysctl_max_syn_backlog = 128` 及注释 | 一类 |
| F-38-v2144-syncookies-c.txt | https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.44.tar.gz#net/ipv4/syncookies.c | 主线第一版 `syncookies.c`(2.1.44pre3) | 一类 |
| F-39-v2341-conn-request.txt | https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.41.tar.gz#net/ipv4/tcp_ipv4.c | 2.3.41 `tcp_v4_conn_request` 片段和 `sysctl_max_syn_backlog` 注释 | 一类 |
| F-40-v2341-listen-init-and-syncookie-default.txt | https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.41.tar.gz#net/ipv4/tcp.c | 2.3.41 `tcp_listen_start`、`tcp_init`、`SYNC_INIT` + 提交 e994b7c901de(2009 年 cookie 默认开) | 一类 |
| F-41-v2341-ip-sysctl.txt | https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.41.tar.gz#Documentation/networking/ip-sysctl.txt | 2.3.41 sysctl 文档片段 | 一类 |
| F-42-rfc7413-tfo.txt | https://www.rfc-editor.org/rfc/rfc7413.txt | RFC 7413 TCP Fast Open | 一类 |
