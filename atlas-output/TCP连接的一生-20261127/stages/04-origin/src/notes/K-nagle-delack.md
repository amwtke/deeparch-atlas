# 零件 K：小包合并(Nagle 算法)和延迟确认 的来历(调研记录)

说明：行号都是存档文件里的行号(文件头 4 行，正文从第 5 行起)。linux-old 里 "Import x.y.z" 提交的日期是导入时填的假日期，本记录里发布日期一律用 kernel.org 目录页上的文件日期(存档 K-10、K-11、K-12、K-13、K-14、K-16)，或提交标题自带的日期。kernel.org 现在已经没有 0.98、0.99.14n/t、0.99 的压缩包，这几个存档的网址是按目录规则拟的，内容来自本地 `linux-old` 的对应提交(提交号写在存档清单里)。

## 1 时间表

| 时间 | 内核版本 | 谁 | 改了什么 | 凭据 |
|---|---|---|---|---|
| 1984-01-06 | (RFC，不是内核) | John Nagle，Ford Aerospace | RFC 896：发送方有没确认的数据时，新来的小块数据不发，等确认 | K-01 |
| 1980 年代初(Nagle 的说法，没有 Berkeley 当时的原文) | (BSD) | Berkeley | 接收方延迟确认；4.3BSD 里是每秒 5 次的全局快定时器 | K-28(Nagle 的说法)；K-34、K-32、K-35 是 4.3BSD 的代码 |
| (RFC 813 的日期没有存档) | (RFC) | David Clark | RFC 813 讲糊涂窗口和确认策略，其中有"收到包可以推迟确认"的规则 | K-02 |
| 1989-10 | (RFC) | Braden 编 | RFC 1122：延迟确认必须小于 0.5 秒，满包流里至少每两个包确认一次；应该实现 Nagle，且必须能让应用关掉 | K-03 |
| 1992-09-29 | 0.98 | Ross Biro(tcp.c 开头的作者署名) | 第一份 TCP：接收方默认延迟确认(`delay_acks = 1`)，延迟常数 `TCP_ACK_TIME 35` | K-05 |
| 1992-12-13 | 0.99 | Ross Biro | 写数据时，如果还有包没确认，小块数据先放进 `send_tmp`，等包全确认后再发 | K-06、K-51 |
| 1993 年 11 月前后(没查到确切发布日) | 0.99.14n | 不详 | `TCP_NODELAY` 常量和 setsockopt 出现，但只是空操作 | K-08 |
| 同上 | 0.99.14t | Alan Cox(注释署名) | 真正的 `nonagle` 开关；注释写明 "Nagles rule" | K-07 |
| 1996-04-12 | 1.3.87 | 不详 | 有了 `tcp_send_delayed_ack`，注释里写明三条规则，初始 `ato = HZ/3` | K-15、K-16 |
| 1998-03-18 | 2.1.90 | 提交说明记 Andrea Arcangeli 的 "Fix TCP delayed ACK stall"；延迟确认估计器的注释署名 -DaveM | `tcp_snd_test` 里的 Nagle 判断、`tcp_enter_quickack_mode` | K-17、K-10 |
| 1998-11-07 | 2.1.127(稳定后叫 2.2) | David Miller(Linus 的发布说明里写 "Davem") | 加 `TCP_CORK` | K-09、K-10 |
| 2000-01-28 之前 | 2.3.41pre2 | 提交里没署名(见 2.3) | 重写：Minshall 版 Nagle、`ack.quick` 计数、`pingpong`、`TCP_DELACK_MIN/MAX` | K-23、K-49、K-50 |
| 2000-02-01 到 02-10 | 2.3.43pre5 | 不详 | `TCP_DELACK_MAX` 从 `HZ/2` 改成 `HZ/5`(200 毫秒) | K-26、K-11 |
| 2000-03-24 到 04-11 | 2.3.99pre4-1 | 不详 | 第一次出现"窗口没涨够就不在收包路径上当场确认，留给 tcp_recvmsg"(放在 `#ifdef TCP_MORE_COARSE_ACKS` 里) | K-24、K-11 |
| 2000-08-10 到 08-24 | 2.4.0-test7pre1 | 不详 | 上面那段去掉 `#ifdef`，注释变成 "tcp_recvmsg() will send ACK otherwise" | K-25、K-14 |
| 2000-11-20 到 12-12 | 2.4.0-test12 的预发补丁 | 不详(David Miller 的 "Sparc and net update" 那一包) | `TCP_DELACK_MIN` 从 2 个时钟滴答改成 `HZ/25`(HZ 不小于 100 时) | K-26、K-14 |
| 2001-04-13 | 2.4.4-pre3(2.4.4 在 2001-04-28) | David Miller 那一包("network zerocopy") | 加 `TCP_QUICKACK` | K-27、K-13、K-12 |
| 2013-12-05 | 3.14 | Eric Dumazet | 自动 cork(`tcp_autocorking`) | K-18、K-54 |
| 2013 年 | 3.11 | Cong Wang | 按路由开关 quickack | K-44 |
| 2018-05-17 | 4.18 | Eric Dumazet | SACK 压缩(乱序时延后发 SACK) | K-20、K-54 |
| 2019-01-25 | 5.1 | Wei Wang | `pingpong` 阈值从 1 个来回改成 3 个来回 | K-46 |
| 2023-09-11 | 6.7 | Eric Dumazet | 处理 socket 待办队列时，普通确认合并成一个，推到 `tcp_release_cb` 发 | K-43 |
| 2023-10-01 | 6.6 | Neal Cardwell | 修一个从 2.6.12-rc2 就有的边界问题：读走恰好一个 MSS 时确认要等 40 毫秒 | K-42 |
| 2023-09-20 | 6.7 | Eric Dumazet | 延迟确认的最大值跟着 `rto_min` 走 | K-45 |
| 2025-03-17 | 6.15 | Jason Xing | `TCP_DELACK_MAX_US` 套接字选项 | K-47 |

## 2 五个问题

### 2.1 原来是什么样

结论：两个办法都不是 Linux 发明的。Nagle 的办法是 1984 年 RFC 896 里的；延迟确认的想法最晚在 RFC 813(1982)里就有，BSD 把它做成了每秒 5 次的全局快定时器。Linux 第一份 TCP(0.98，1992 年)里这两样就都有了，只是没有 `TCP_NODELAY` 这类开关，写法也和 RFC 不一样。

小包合并，RFC 896 说的问题是：键盘一次打一个字符，TCP 每个字符发一个包，一个字节的数据带 40 字节的头。

> When TCP is used for the transmission of single-character messages originating at a keyboard, the typical result is that 41 byte packets (one byte of data, 40 bytes of header) are transmitted for each byte of useful data. This 4000% overhead is annoying but tolerable on lightly loaded networks.

意思是：TCP 用来传键盘敲的单个字符时，通常每个字节的有用数据要发一个 41 字节的包(1 字节数据，40 字节头)。这 4000% 的开销在不忙的网络上让人讨厌但能忍。

来源：John Nagle，RFC 896 Congestion Control in IP/TCP Internetworks，1984-01-06，https://www.rfc-editor.org/rfc/rfc896.txt。一类。存档 `K-01-rfc896-nagle.txt` 第 163 行。

RFC 896 说，在它之前别的网络(Tymnet)用的是"限速加定时器"：

> This classic problem is well-known and was first addressed in the Tymnet network in the late 1960s. The solution used there was to impose a limit on the count of datagrams generated per unit time. This limit was enforced by delaying transmission of small packets

意思是：这个老问题很有名，1960 年代末 Tymnet 网络最先处理过。办法是限制单位时间内产生的数据报个数，做法是把小包先压着。

来源：John Nagle，RFC 896，1984-01-06，https://www.rfc-editor.org/rfc/rfc896.txt。一类。存档 `K-01-rfc896-nagle.txt` 第 175 行。

> until a short (200-500ms) time had elapsed, in hope that another character or two would become available for addition to the same packet before the timer ran out.

意思是：压到一小段时间(200 到 500 毫秒)过去，希望在定时器到点前再来一两个字符，能一起装进同一个包。

来源：John Nagle，RFC 896，1984-01-06，https://www.rfc-editor.org/rfc/rfc896.txt。一类。存档 `K-01-rfc896-nagle.txt` 第 184 行。

Nagle 自己的办法是不用定时器：

> The solution is to inhibit the sending of new TCP segments when new outgoing data arrives from the user if any previously transmitted data on the connection remains unacknowledged. This inhibition is to be unconditional; no timers, tests for size of data received, or other conditions are required.

意思是：办法是，只要连接上还有以前发出去、没确认的数据，用户新写进来的数据就先不发。这个限制是无条件的，不要定时器，不看数据多大，也不要别的条件。

来源：John Nagle，RFC 896，1984-01-06，https://www.rfc-editor.org/rfc/rfc896.txt。一类。存档 `K-01-rfc896-nagle.txt` 第 208 行。

延迟确认这一头，最早的规范性说明在 RFC 813。它先说"每个包都立刻确认"是糊涂窗口的成因之一，还会浪费发送方的处理时间，然后给出"收到包不一定马上确认"的规则：

> So, if a segment arrives, postpone sending an acknowledgement if both of the following conditions hold. First, the push bit is not set in the segment, since it is a reasonable assumption that there is more data coming in a subsequent segment. Second, there is no revised window information to be sent back.

意思是：所以一个包到了，如果下面两个条件都成立，就推迟确认。第一，这个包没有 push 位，因为可以合理地认为后面还有数据。第二，没有新的窗口信息要带回去。

来源：David D. Clark，RFC 813 Window and Acknowledgement Strategy in TCP，https://www.rfc-editor.org/rfc/rfc813.txt。一类。存档 `K-02-rfc813-window-ack.txt` 第 565 行。

RFC 813 自己也担心定时器的代价，并且说定时器的值没有在各种网络上验证过：

> The peril of this approach is that on many large operating systems it is extremely costly to respond to a timer event, almost as costly as to respond to an incoming segment.

意思是：这样做的风险是，在很多大型操作系统上，响应一次定时器事件的代价极高，几乎和响应一个收到的包一样贵。

来源：David D. Clark，RFC 813，https://www.rfc-editor.org/rfc/rfc813.txt。一类。存档 `K-02-rfc813-window-ack.txt` 第 533 行。

> The text suggested that when setting a timer to postpone the sending of an acknowledgement, a fixed interval of 200 to 300 milliseconds would work properly in practice. This has not been verified over a wide variety of network delays

意思是：正文建议，设一个定时器来推迟确认时，固定取 200 到 300 毫秒在实践中能用。这个值没有在各种网络延迟下验证过。

来源：David D. Clark，RFC 813 附录 A，https://www.rfc-editor.org/rfc/rfc813.txt。一类。存档 `K-02-rfc813-window-ack.txt` 第 1116 行。

RFC 813 的日期没有在存档里(存档文件头没有日期行)，上面时间表里写的 "1982 年 8 月" 是凭记忆，不能当凭据，正文里要用请先去掉月份，或另查。

在 BSD 里的样子(4.3BSD，存档用的是 unix-history-repo 的 BSD-4_3 标签；发布年份 4.3BSD 是 1986 年，这条是三类知识，存档里没有)：收到数据时，只要没关掉 `tcpnodelack`，就给连接打上"延迟确认"标记；一个全局的快定时器每 200 毫秒扫一遍所有连接，把带标记的都变成"马上确认"。

> if (tcpnodelack == 0) tp->t_flags |= TF_DELACK; else tp->t_flags |= TF_ACKNOW;

意思是：`tcpnodelack` 是 0 的时候，给连接记"延迟确认"；否则记"马上确认"。

来源：Berkeley，4.3BSD tcp_input.c，https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_3/usr/src/sys/netinet/tcp_input.c。一类。存档 `K-35-bsd43-tcp-input.txt` 第 822 行。

> Fast timeout routine for processing delayed acks

意思是：处理延迟确认的快超时例程。

来源：Berkeley，4.3BSD tcp_timer.c，https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_3/usr/src/sys/netinet/tcp_timer.c。一类。存档 `K-32-bsd43-tcp-timer.txt` 第 38 行。

> #define PR_FASTHZ 5 /* 5 fast timeouts per second */

意思是：每秒 5 次快超时。

来源：Berkeley，4.3BSD protosw.h，https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_3/usr/src/sys/h/protosw.h。一类。存档 `K-34-bsd43-protosw.txt` 第 55 行。

这个"200 毫秒"是全局定时器的周期，所以同一个包的实际延迟是 0 到 200 毫秒之间随机落点，平均 100 毫秒。Minshall 的草稿里也这么讲(见第 3 节)。4.3BSD 的 Nagle 判断在 `tcp_output`：连接空闲(没有没确认的数据)或者开了 `TF_NODELAY`，并且这次能把发送缓冲区里的数据全发完，才发小包：

> if ((idle || tp->t_flags & TF_NODELAY) && len + off >= so->so_snd.sb_cc) goto send;

意思是：连接空闲，或者设了 NODELAY，并且这次发的内容加上偏移已经覆盖发送缓冲区里的全部数据，就发。

来源：Berkeley，4.3BSD tcp_output.c，https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_3/usr/src/sys/netinet/tcp_output.c。一类。存档 `K-33-bsd43-tcp-output.txt` 第 157 行。

Linux 0.98(1992-09-29)的延迟确认。套接字创建时默认就是延迟确认：

> sk->delay_acks = 1; /* default to waiting a while before sending acks. */

意思是：默认等一会儿再发确认。

来源：Linux 0.98 net/tcp/sock.c(Ross Biro)，提交标题 "Linux-0.98 (September 29, 1992)"。一类。存档 `K-05-v098-delayed-ack-code.txt` 第 46 行。

收到数据后，下面这些情况当场确认，否则挂一个定时器：

> if (!sk->delay_acks || sk->ack_backlog >= sk->max_ack_backlog || sk->window < 2*sk->mtu + sk->bytes_rcv || sk->bytes_rcv > sk->max_unacked || th->fin) { tcp_send_ack (sk->send_seq, sk->acked_seq,sk,th, saddr); }

意思是：没开延迟确认、攒着没确认的包达到上限、窗口剩的空间不到两个 MTU、没确认的字节超过 `max_unacked`、或者收到 FIN，就当场发确认。

来源：Linux 0.98 net/tcp/tcp.c，Ross Biro。一类。存档 `K-05-v098-delayed-ack-code.txt` 第 78 行。

其中 `max_unacked` 初始是 2048，注释写 "at most 2 full packets"；`MAX_ACK_BACKLOG` 是 2：

> sk->max_unacked = 2048; /* needs to be at most 2 full packets. */

意思是：`max_unacked` 最多是两个满包。

来源：Linux 0.98 net/tcp/sock.c。一类。存档 `K-05-v098-delayed-ack-code.txt` 第 39 行。

延迟的时间常数：

> #define TCP_ACK_TIME 35 /* time to delay before sending an ack. */

意思是：发确认前要等的时间，35。

来源：Linux 0.98 net/tcp/tcp.h。一类。存档 `K-05-v098-delayed-ack-code.txt` 第 27 行。

单位的推断：同一个头文件里写着

> #define TCP_TIMEWAIT_LEN 6000 /* How long to wait to sucessfully close the socket, about 60 seconds. */

意思是：TIME_WAIT 的长度 6000，约 60 秒。

来源：Linux 0.98 net/tcp/tcp.h。一类。存档 `K-05-v098-delayed-ack-code.txt` 第 25 行。

6000 对应 60 秒，说明这些常数的单位是百分之一秒(0.98 的 `HZ` 是 100)，所以 35 就是 350 毫秒。这是我从注释推出来的，头文件里没有直接写"毫秒"。

0.98 在读数据的路径上也会补发确认。`tcp_read` 释放接收缓冲后，如果窗口比对方以为的大了 `TCP_WINDOW_DIFF`(2048)，或者窗口小于两个 MTU，就记一次待发确认并起定时器：

> at this point we should send an ack if the difference in the window, and the amount of space is bigger than TCP_WINDOW_DIFF

意思是：到这里，如果(缓冲区)窗口和剩余空间的差大于 `TCP_WINDOW_DIFF`，就该发确认了。

来源：Linux 0.98 net/tcp/tcp.c。一类。存档 `K-05-v098-delayed-ack-code.txt` 第 99 行。

Linux 0.99(1992-12-13)的小包合并：写数据时，如果还有包没确认，并且这次要发的数据不满一个 MSS，就不立刻发，先放进 `send_tmp` 这个"半成品包"里，后面的写继续往里补：

> /* we should really check the window here also. */ if (sk->packets_out && copy < sk->mss && !(flags & MSG_OOB))

意思是：(代码)有包在外面没确认(`packets_out`)，并且要发的小于一个 MSS，并且不是紧急数据，就走"攒半成品"这条路。

来源：Linux 0.99 net/tcp/tcp.c，Copyright 1992 Ross Biro。一类。存档 `K-06-v099-send-partial.txt` 第 93 行。

半成品包什么时候发出去：收到确认、在外的包为 0 时：

> if (sk->packets_out == 0 && sk->send_tmp != NULL && sk->wfront == NULL && sk->send_head == NULL) { tcp_send_partial (sk); }

意思是：没有包在外面、有半成品、写队列和重发队列都空，就把半成品发出去。

来源：Linux 0.99 net/tcp/tcp.c `tcp_ack`。一类。存档 `K-51-v099-partial-flush.txt` 第 29 行。

这和 RFC 896 的"有没确认数据就不发小包"是同一个意思；0.99 的代码里没有提到 Nagle 的名字，我没有找到 Biro 写这段时是不是参考了 RFC 896。

### 2.2 出了什么事

结论：这件事要分成三层看。第一层是 Nagle 本人说的"两个算法各自合理，凑一起坏"，他的说法来自他本人的 Hacker News 帖子。第二层是 Linux 自己撞到的几类问题：2003 年有人报告 2.4 的延迟确认失灵(作者回信说他给的五条解释都不对)、网页服务器要用 sendfile 所以有了 `TCP_CORK`、2013 年内核里自己长出"自动 cork"。第三层是 Linux 实现里的边界错误，一放就是二十年(2.6.12-rc2 到 6.6)。

Nagle 本人对"两个算法凑一起"的说法。2015 年 2 月 14 日，用户名 Animats 的帖子，署名 John Nagle，同一个串里有别人问 "Are you John Nagle"，另一个人回答 "He is"：

> The real problem is ACK delays. The 200ms "ACK delay" timer is a bad idea that someone at Berkeley stuck into BSD around 1985 because they didn't really understand the problem. A delayed ACK is a bet that there will be a reply from the application level within 200ms. TCP continues to use delayed ACKs even if it's losing that bet every time.

意思是：真正的问题是确认延迟。200 毫秒的"确认延迟"定时器是 Berkeley 的某个人 1985 年前后塞进 BSD 的，因为他们没真正理解这个问题。延迟确认是赌应用层会在 200 毫秒内回话。就算次次都输，TCP 还是继续用延迟确认。

来源：John Nagle(HN 用户 Animats，帖子署名 John Nagle)，2015-02-14，https://news.ycombinator.com/item?id=9048947。一类(本人发的原帖)。存档 `K-29-hn-9048947.txt` 第 15 行。

同一个帖子里他说明了哪种用法会碰上：

> If you do send, reply, send, reply, there's no delay. If you do bulk sends, there's no delay. If you do send, send, reply, there's a delay.

意思是：发、回、发、回，没有延迟。批量发，没有延迟。发、发、回，有延迟。

来源：John Nagle，2015-02-14，https://news.ycombinator.com/item?id=9048947。一类。存档 `K-29-hn-9048947.txt` 第 14 行。

这三句正好描述第三篇 §14 的实验(连着写两次再等回音)。

2015 年 11 月 21 日，另一个帖子(用户 Animats，署名 John Nagle；下面有人回复"我希望你没署名，这样就能等别人来纠正你，然后出现 'I am John Nagle' 的时刻"，他回答了自己的经历)：

> I did tinygram prevention (the Nagle algorithm) and Berkeley did delayed ACKs, both in the early 1980s. The combination of the two is awful. Unfortunately by the time I found about delayed ACKs, I had changed jobs, was out of networking, and doing a product for Autodesk on non-networked PCs.

意思是：我做了防小包(Nagle 算法)，Berkeley 做了延迟确认，都在 1980 年代初。两个凑在一起很糟。可惜我发现延迟确认的时候，已经换了工作，离开了网络，在给 Autodesk 做不联网的 PC 产品。

来源：John Nagle(HN 用户 Animats)，2015-11-21，https://news.ycombinator.com/item?id=10608356。一类。存档 `K-28-hn-10608356.txt` 第 13 行。

> When Berkeley installed delayed ACKs, they were doing a lot of Telnet from terminal concentrators in student terminal rooms to host VAX machines doing the work. For that particular situation, it made sense.

意思是：Berkeley 装延迟确认的时候，他们有很多从学生机房终端集中器连到 VAX 主机的 Telnet。对那种情况，这么做有道理。(同一段后面还说：延迟确认的定时器是按人的反应时间定的。)

来源：John Nagle，2015-11-21，https://news.ycombinator.com/item?id=10608356。一类。存档 `K-28-hn-10608356.txt` 第 14 行。

> However, Linux (and I think Windows) now have a TCP_QUICKACK socket option. Turn that on unless you have a very unusual application.

意思是：不过 Linux(我想 Windows 也有)现在有 `TCP_QUICKACK` 套接字选项。除非应用很特殊，把它打开。

来源：John Nagle，2015-11-21，https://news.ycombinator.com/item?id=10608356。一类。存档 `K-28-hn-10608356.txt` 第 14 行。

2022 年 12 月 30 日，同一个账号(Animats)再发。这一条没有署名；账号是 John Nagle 本人，依据是上面两个署名帖，以及 2024 年那页里第三人的说明：

> Both of those algorithms should never be on at the same time. But they usually are. Linux has a socket option, TCP_QUICKACK, to turn off delayed ACKs. But it's very strange. The documentation is kind of vague, but apparently you have to re-enable it regularly.

意思是：这两个算法不应该同时开，但通常是同时开着的。Linux 有个套接字选项 `TCP_QUICKACK` 用来关延迟确认，但它很奇怪。文档有点含糊，看起来得时不时重新打开。

来源：HN 用户 Animats(同一账号)，2022-12-30，https://news.ycombinator.com/item?id=34179999。一类(账号同一，帖子没有署名)。存档 `K-31-hn-34179999.txt` 第 20 行。

2024 年 5 月 15 日：

> Delayed ACKs and the Nagle algorithm should never be on at the same time. The trouble is, they're controlled at opposite ends of the connection. You can turn off the Nagle algorithm at your end, but you want to turn off delayed ACKs at the other end. That's the practical problem.

意思是：延迟确认和 Nagle 算法不应该同时开。麻烦是它们在连接的两头各管各的。你可以在自己这头关掉 Nagle，但你想关的延迟确认在对方那头。这是实际的难处。

来源：HN 用户 Animats，2024-05-15，https://news.ycombinator.com/item?id=40352656。一类(账号同一；同一页有第三人写 "HN user Animats is John Nagle"，见存档 K-30 第 52 行)。存档 `K-30-hn-40352656.txt` 第 18 行。

Greg Minshall 在 1999 年的草稿里，从另一头讲同一件事，并且点出"请求-应答协议"受影响，且一次请求可能被拖 400 毫秒：

> Note two (related) bad results of the interaction of delayed ACKs and the Nagle algorithm in this case: the request-response time may be increased by up to 400ms (if both the request and the response are delayed); and, consequently, the number of transactions per second is substantially reduced.

意思是：注意延迟确认和 Nagle 相互作用在这种情况下的两个(相关的)坏结果：请求-应答的时间可能增加多达 400 毫秒(请求和应答都被延迟时)；因此每秒完成的事务数大幅下降。

来源：Greg Minshall(Siara Systems)，draft-minshall-nagle-01，1999-06-17，https://www.ietf.org/archive/id/draft-minshall-nagle-01.txt。一类。存档 `K-36-minshall-nagle-draft.txt` 第 115 行。

Linux 自己撞到的问题：2003 年 3 月，Andrea Arcangeli 在 2.4 上用 tcpdump 看到，一个下载流里有时发送方停一下，延迟确认定时器触发一次之后，接收方就几乎每个包都回确认。他当时给出五条解释，并附了补丁。Alexey Kuznetsov 回复说这五条都不对：

> This is not true, delack timer inflates ato. pingpong=0 is not quickack mode, it means that the session is unidirectional stream, which is correct in your case.

意思是：这不对，延迟确认定时器会把 `ato` 加大。`pingpong=0` 不是 quickack 模式，它的意思是这条连接是单向流，在你的情况里这是对的。

来源：Alexey Kuznetsov，Re: 2.4 delayed acks don't work, fixed，linux-kernel，2003-03-18，https://lkml.rescloud.iu.edu/hypermail/linux/kernel/0303.2/0543.html。一类。存档 `K-40-lkml-2003-kuznetsov-reply.txt` 第 27 行。

> It MUST NOT. It is activated on transactional sessions only.

意思是：不该重新激活。它只在"一问一答"的会话里才激活。

来源：Alexey Kuznetsov，同上，2003-03-18。一类。存档 `K-40-lkml-2003-kuznetsov-reply.txt` 第 33 行。

这里的 `pingpong` 就是 Linux 里"这条连接是一问一答，所以延迟确认有机会和回应捎带"的判断。它是什么时候建立的，见 2.3。


### 2.3 谁、在哪一版、怎么改的

结论：七次改动。(1)2.1.90 把 Nagle 判断集中到 `tcp_snd_test`；(2)2.1.127 加 `TCP_CORK`；(3)2.3.41pre2 大改：Minshall 版 Nagle、`quick` 计数和 `pingpong`；(4)2.3.43 到 2.4.0-test12 调延迟的上下限(200 毫秒、40 毫秒)；(5)2.3.99 到 2.4.0-test7 的"收包路径上不当场确认，留给 read"；(6)2.4.4 的 `TCP_QUICKACK`；(7)2013 到 2025 年 Eric Dumazet 等人的一串改动(自动 cork、SACK 压缩、待办队列里合并确认等)。

改动(1)，2.1.90(kernel.org 目录页文件日期 1998-03-18)。提交说明：

> - Fix TCP delayed ACK stall (Andrea Arcangeli) - the first cut of my spinlock changes wrt the task lists (Linus)

意思是：修延迟确认卡住(Andrea Arcangeli)；Linus 的任务链表自旋锁改动第一版。

来源：Linus Torvalds，Import 2.1.90 提交说明(linux-old)，kernel.org 文件日期 1998-03-18，https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.90.tar.gz。一类。存档 `K-17-v2190-snd-test-quickack.txt` 第 5 行。

同一个版本里 `tcp.h` 新增了 `tcp_snd_test`，并把 Nagle 的判断写出来："有包在外面、且这个包小于半个 MSS"就不发：

> if (!sk->nonagle && len < (sk->mss >> 1) && tp->packets_out && !skb->h.th->urg) nagle_check = 0;

意思是：没关 Nagle、这一块不到半个 MSS、还有包在外面、而且不是紧急数据，就不能现在发。

来源：Linux 2.1.90 include/net/tcp.h。一类。存档 `K-17-v2190-snd-test-quickack.txt` 第 37 行。

这里"小包"是不到半个 MSS，不是 RFC 1122 说的"不到满包"。同一个函数的注释引用 RFC 1122 §4.2.3.4。

> a) The right edge of this frame exceeds the window b) There are packets in flight and we have a small segment [SWS avoidance and Nagle algorithm] (part of SWS is done on packetization) c) We are retransmiting [Nagle] d) We have too many packets 'in flight'

意思是：(这几种情况必须排队)a 这一帧的右边界超出窗口；b 有包在外面，而且这个段小(糊涂窗口避免和 Nagle 算法)；c 正在重发(Nagle)；d 在外面的包太多。

来源：Linux 2.1.90 include/net/tcp.h 的 `tcp_snd_test` 注释。一类。存档 `K-17-v2190-snd-test-quickack.txt` 第 27 行。

同一个提交里的 quickack 宏：

> #define tcp_enter_quickack_mode(__tp) ((__tp)->ato = (HZ/100))

意思是：进入"快确认模式"就是把 `ato`(确认延迟)设成 `HZ/100`，即 10 毫秒。

来源：Linux 2.1.90 include/net/tcp.h。一类。存档 `K-17-v2190-snd-test-quickack.txt` 第 49 行。

同一版 `tcp_input.c` 里，David Miller 给"为什么连接刚开始要快确认"留了理由：

> When a connection starts up, we want to ack as quickly as possible. The problem is that "good" TCP's do slow start at the beginning of data transmission. The means that until we send the first few ACK's the sender will sit on his end and only queue most of his data, because he can only send snd_cwnd unacked packets at any given time.

意思是：连接刚起来时，我们要尽快确认。问题是"好的"TCP 在传数据一开始要慢启动。这意味着在我们发出前几个确认之前，发送方只能把大部分数据排在自己这边，因为他同一时刻只能发 `snd_cwnd` 个没确认的包。

来源：Linux 2.1.90 net/ipv4/tcp_input.c 注释，署名 -DaveM。一类。存档 `K-17-v2190-snd-test-quickack.txt` 第 57 行。

这条注释到 7.0 还在原位(见改动(7)的 K-53)。

延迟确认的第一份"带估计的"实现在 1.3.87(1996-04-12)。注释抄的是 RFC 1122：

> rules for delaying an ack: - delay time <= 0.5 HZ - must send at least every 2 full sized packets - we don't have a window update to send

意思是：延迟确认的规则：延迟不超过半秒；至少每两个满包确认一次；没有窗口更新要发。

来源：Linux 1.3.87 net/ipv4/tcp_output.c `tcp_send_delayed_ack` 的注释，kernel.org 文件日期 1996-04-12。一类。存档 `K-15-v1387-delayed-ack.txt` 第 12 行。

这一版 `tcp_input.c` 里 `ato` 的初始值：

> sk->ato = HZ/3;

意思是：第一个数据包到时，把确认延迟估计值设成 `HZ/3`，约 333 毫秒。

来源：Linux 1.3.87 net/ipv4/tcp_input.c `tcp_delack_estimator`。一类。存档 `K-15-v1387-delayed-ack.txt` 第 52 行。

改动(2)，`TCP_CORK`，2.1.127(kernel.org 文件日期 1998-11-07)。Linus 的发布说明用的是 "anti-nagle"：

> - various small but important networking fixes from Davem (thanks). One of them is the "anti-nagle" bit to allow programs that know what they are doing to avoid nagling by telling the kernel so. This is mainly things like Web servers and ftp-servers that can use this option together with "sendfile()".

意思是：Davem 的几个小但重要的网络修复。其中一个是"反 Nagle"位，让知道自己在做什么的程序告诉内核不要 Nagle。主要是网页服务器、ftp 服务器这类程序，配合 `sendfile()` 用。

来源：Linus Torvalds，Linux 2.1.127 发布说明(提交说明)，https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.127.tar.gz。一类。存档 `K-09-v21127-tcp-cork.txt` 第 11 行。

代码里的注释：

> When set indicates to always queue non-full frames. Later the user clears this option and we transmit any pending partial frames in the queue. This is meant to be used alongside sendfile() to get properly filled frames when the user (for example) must write out headers with a write() call first and then use sendfile to send out the data parts.

意思是：打开后表示一直把不满的帧排着。后来用户关掉这个选项时，把队列里攒着的半满帧发出去。这是配合 `sendfile()` 用的：用户先 `write()` 写一段头，再用 `sendfile` 发数据部分，这样发出去的帧是填满的。

来源：Linux 2.1.127 net/ipv4/tcp.c `tcp_setsockopt`。一类。存档 `K-09-v21127-tcp-cork.txt` 第 36 行。

同一段代码当时规定 `TCP_NODELAY` 和 `TCP_CORK` 不能同时用：

> You cannot try to use this and TCP_CORK in tandem, so let the user know.

意思是：不能同时用这个和 `TCP_CORK`，所以要让用户知道(返回错误)。

来源：Linux 2.1.127 net/ipv4/tcp.c。一类。存档 `K-09-v21127-tcp-cork.txt` 第 27 行。

`tcp(7)` 手册页写的是：`TCP_CORK` 从 Linux 2.2 起，"能和 `TCP_NODELAY` 一起用"是 2.5.71 起，并且有 200 毫秒的上限：

> As currently implemented, there is a 200 millisecond ceiling on the time for which output is corked by TCP_CORK. If this ceiling is reached, then queued data is automatically transmitted. This option can be combined with TCP_NODELAY only since Linux 2.5.71.

意思是：按目前的实现，`TCP_CORK` 把输出压住的时间有 200 毫秒的上限。到了上限，排着的数据自动发出去。这个选项只有从 Linux 2.5.71 起才能和 `TCP_NODELAY` 合用。

来源：Linux man-pages，tcp(7)，https://man7.org/linux/man-pages/man7/tcp.7.html。二类(手册页)。存档 `K-37-man-tcp7.txt` 第 744 行。

那个 200 毫秒上限在代码里的位置，我没有查。

改动(3)，2.3.41pre2(发布在 kernel.org 的 2.3.41 文件日期是 2000-01-28；预发补丁在这之前)。这一版 `tcp.h`、`tcp_input.c`、`tcp_output.c` 重写，提交说明只有 "Import 2.3.41pre2"，没有作者。同一版 `tcp_input.c` 开头的作者表里有 Andi Kleen 的 "Add tcp_measure_rcv_mss ... work without delayed acks"(存档 `K-58-v2341pre2-tcp-input-header.txt` 第 58 行)，没有 Kuznetsov。我没找到这次重写是谁写的的直接凭据；2003 年 Alexey Kuznetsov 在 lkml 上以作者口吻答辩这套逻辑(见 2.2)，只能算旁证。

Minshall 的改法(2.3.41pre2 的 `tcp.h`)：

> /* Return 0, if packet can be sent now without violation Nagle's rules: 1. It is full sized. 2. Or it contains FIN or URG. 3. Or TCP_NODELAY was set. 4. Or TCP_CORK is not set, and all sent packets are ACKed. With Minshall's modification: all sent small packets are ACKed.

意思是：(代码)返回 0 表示这个包现在发出去不违反 Nagle 的规则：1 它是满包；2 或者带 FIN 或 URG；3 或者设了 `TCP_NODELAY`；4 或者没设 `TCP_CORK`，并且发出去的包都确认了。按 Minshall 的改法：发出去的小包都确认了。

来源：Linux 2.3.41pre2 include/net/tcp.h `tcp_nagle_check` 前的注释。一类。存档 `K-23-v2341pre2-delack-nagle-code.txt` 第 115 行。

对应的判断函数只看"最近一个小包有没有被确认"：

> return after(tp->snd_sml,tp->snd_una) && !after(tp->snd_sml, tp->snd_nxt);

意思是：最近发出的小包的末尾，在"已确认位置"之后，并且没超过"下一个要发的位置"，就算还有小包没确认。

来源：Linux 2.3.41pre2 include/net/tcp.h `tcp_minshall_check`。一类。存档 `K-23-v2341pre2-delack-nagle-code.txt` 第 105 行。

Minshall 草稿(1999-06-17)里的原话和伪代码，Linux 的 `snd_sml` 和草稿里的 `snd.sml` 同名同义：

> "If a TCP has less than a full-sized packet to transmit, and if any previously transmitted less than full-sized packet has not yet been acknowledged, do not transmit a packet."

意思是：如果 TCP 要发的不到一个满包，并且之前发出的任何一个不满的包还没被确认，就不发。

来源：Greg Minshall，draft-minshall-nagle-01，1999-06-17，https://www.ietf.org/archive/id/draft-minshall-nagle-01.txt。一类。存档 `K-36-minshall-nagle-draft.txt` 第 142 行。

所以 Linux 2.3.41pre2(2000 年 1 月)比这份草稿晚约 7 个月。2.3.41pre2 的代码注释里提到了 "Minshall's modification"，但没有说出处是这份草稿；"出处就是这份草稿"是我的推断，没有 Linux 一侧的原话。

同一版里延迟确认的上下限(单位是时钟滴答 `HZ`)：

> #define TCP_DELACK_MAX (HZ/2) /* maximal time to delay before sending an ACK */ #define TCP_DELACK_MIN (2) /* minimal time to delay before sending an ACK, 2 scheduler ticks, not depending on HZ */

意思是：确认最多延迟半秒；最少延迟 2 个调度滴答，和 `HZ` 无关。

来源：Linux 2.3.41pre2 include/net/tcp.h。一类。存档 `K-23-v2341pre2-delack-nagle-code.txt` 第 185 行。

同一版开始，每个连接有 `ack.quick`(还要快速确认几次)、`ack.pingpong`(是不是一问一答)、`ack.ato`(当前的确认延迟估计)。刚收到第一个数据包时的处理：

> The _first_ data packet received, initialize delayed ACK engine. [...] Help sender leave slow start quickly. [...] tcp_enter_quickack_mode(tp);

意思是：收到第一个数据包时，初始化延迟确认机制。帮发送方尽快离开慢启动，进入快确认模式。

来源：Linux 2.3.41pre2 net/ipv4/tcp_input.c `tcp_event_data_recv`。一类。存档 `K-49-v2341pre2-quickack-pingpong.txt` 第 124 行。

`quick` 的初值是窗口能装多少个"两个满包"，最多 127，没有时间戳时最多 2：

> tp->ack.quick = max(min(quickacks, 127), 1);

意思是：`quick` 取 `quickacks` 和 127 中小的，再保证不小于 1。

来源：Linux 2.3.41pre2 net/ipv4/tcp_input.c `tcp_enter_quickack_mode`，`quickacks` 的算法是 `tcp_receive_window(tp)/(2*tp->ack.rcv_mss)`。一类。存档 `K-49-v2341pre2-quickack-pingpong.txt` 第 82 行。

> Quick ACKs are _dangerous_, if RTTM is not used.

意思是：不用 RTTM(时间戳测往返时间)时，快确认是危险的。

来源：Linux 2.3.41pre2 net/ipv4/tcp_input.c 注释。一类。存档 `K-49-v2341pre2-quickack-pingpong.txt` 第 85 行。

`pingpong` 是怎么变成 1 的(发数据的一侧)：

> If we had a reply for ato after last received packet, enter pingpong mode.

意思是：如果在上次收到包之后的 `ato` 时间以内，我们发了回应，就进入 pingpong 模式。

来源：Linux 2.3.41pre2 net/ipv4/tcp_output.c `tcp_event_data_sent`。一类。存档 `K-50-v2341pre2-pingpong-enter.txt` 第 8 行。

`__tcp_ack_snd_check` 的规则：

> Rules for delaying an ack: - delay time <= 0.5 HZ - we don't have a window update to send - must send at least every 2 full sized packets - must send an ACK if we have any out of order data

意思是：延迟确认的规则：延迟不超过半秒；没有窗口更新要发；至少每两个满包确认一次；有乱序数据就必须确认。

来源：Linux 2.3.41pre2 net/ipv4/tcp_input.c `__tcp_ack_snd_check`。一类。存档 `K-23-v2341pre2-delack-nagle-code.txt` 第 17 行。

改动(4)，调上下限。`TCP_DELACK_MAX` 在 2.3.43pre5 里已经是 `HZ/5`(2.3.42 的文件日期 2000-02-01，2.3.43 是 2000-02-10)：

> #define TCP_DELACK_MAX (HZ/5) /* maximal time to delay before sending an ACK */

意思是：确认最多延迟 `HZ/5`，也就是 200 毫秒。

来源：Linux 2.3.43pre5 include/net/tcp.h，提交标题 "Import 2.3.43pre5"。一类。存档 `K-26-delack-constants-history.txt` 第 21 行。

`TCP_DELACK_MIN` 变成 `HZ/25`(HZ 不小于 100 时)出现在 2.4.0-test12 的预发补丁里；2.4.0-test11 的文件日期是 2000-11-20，2.4.0-test12 是 2000-12-12，2.4.0 是 2001-01-04：

> #if HZ >= 100 #define TCP_DELACK_MIN (HZ/25) /* minimal time to delay before sending an ACK */ #define TCP_ATO_MIN (HZ/25) #else #define TCP_DELACK_MIN 4 #define TCP_ATO_MIN 4 #endif

意思是：`HZ` 不小于 100 时，最短延迟和最小 `ato` 都是 `HZ/25`；`HZ` 更小时取 4 个滴答。

来源：Linux 2.4.0-test12 预发补丁(linux-old 提交，提交说明是 "Linus: more PageDirty / swapcache handling … David Miller: Sparc and net update …")，include/net/tcp.h。一类。存档 `K-26-delack-constants-history.txt` 第 22 行。

`HZ/25` 在 `HZ=100`、250、1000 时都是 40 毫秒(100 时 4 个滴答)；之前的"2 个滴答，不管 HZ"在 `HZ=100` 时是 20 毫秒。所以"40 毫秒"这个数出现的最早版本是 2.4.0-test12 的预发补丁(2000 年 11 月底到 12 月)，不是更早；在它之前下限是 20 毫秒。改动者和理由：提交说明只写了 "David Miller: Sparc and net update"，代码注释里没有理由。没有找到理由。

这个值的作者没有查到。2012 年 Ben Greear 提议把它做成可调时，补丁文档里写的默认值就是 40 毫秒(存档 `K-39-lwn-configurable-delack.txt` 第 137 行，`tcp_default_delack_min`)和 200 毫秒(同一存档第 141 行，`tcp_default_delack_max`)，没有给出来由。这是补丁邮件(二类，LWN 转存)，不是 Linux 当年的凭据。

改动(5)，"收包路径上不当场确认，留给 read"。第一次出现在 2.3.99pre4-1(kernel.org 上 2.3.99-pre3 的文件日期是 2000-03-24，2.3.99-pre4 是 2000-04-11)，还包在 `#ifdef TCP_MORE_COARSE_ACKS` 里，注释写明意图：

> /* Avoid to send immediate ACK from input path, if it does not advance window far enough. tcp_recvmsg() will do this.

意思是：如果这个确认不能把窗口推进得足够远，就不要在收包路径上马上发确认，由 `tcp_recvmsg()` 去发。

来源：Linux 2.3.99pre4-1 net/ipv4/tcp_input.c `__tcp_ack_snd_check`。一类。存档 `K-24-v2399pre4-coarse-acks.txt` 第 28 行。

同一版的 `cleanup_rbuf`(读完数据后调的)里写了为什么要数 8 个包：

> The second condition is triggered when we did not ACK 8 segments not depending of their size. Linux senders allocate full-sized frame even for one byte packets, so that default queue for MTU=8K can hold only 8 packets. Note, that no other workarounds but counting packets are possible. If sender selected a small sndbuf or have larger mtu lockup will still occur. Well, not lockup, but 10-20msec gap. It is essentially dead lockup for 1Gib ethernet and loopback :-).

意思是：第二个条件在我们没确认满 8 个段时触发，不管段多大。Linux 发送方给一个字节的包也分配整帧，所以 MTU=8K 时默认队列只放得下 8 个包。除了数包没有别的办法。如果发送方选了小的 sndbuf，或者 MTU 更大，卡住还会发生。其实不是死锁，是 10 到 20 毫秒的空档。对千兆以太网和回环来说，几乎就是死锁。

来源：Linux 2.3.99pre4-1 net/ipv4/tcp.c `cleanup_rbuf` 注释。一类。存档 `K-24-v2399pre4-coarse-acks.txt` 第 75 行。

2.4.0-test7pre1(2.4.0-test6 文件日期 2000-08-10，test7 是 2000-08-24)去掉 `#ifdef`，注释变成：

> /* More than one full frame received... */ if (((tp->rcv_nxt - tp->rcv_wup) > tp->ack.rcv_mss /* ... and right edge of window advances far enough. (tcp_recvmsg() will send ACK otherwise). Or... [...] && __tcp_select_window(sk) >= tp->rcv_wnd) ||

意思是：收到的超过一个满帧……并且窗口右边界推进得足够远(否则由 `tcp_recvmsg()` 发确认)。

来源：Linux 2.4.0-test7pre1 net/ipv4/tcp_input.c `__tcp_ack_snd_check`，提交说明为 "Linux 2.4.0-test7pre1 … networking updates - TCP retransmission and ordering logic"。一类。存档 `K-25-v240test7pre1-ack-code.txt` 第 23 行。

这几行到 v7.0 还在，见第 5 节。

改动(6)，`TCP_QUICKACK`，2.4.4-pre3(patch 文件日期 2001-04-13)：

> #define TCP_QUICKACK 12 /* Block/reenable quick acks */

意思是：阻止或重新允许快确认。

来源：Linux 2.4.4-pre3 include/linux/tcp.h，linux-bk 提交 "v2.4.3.2 -> v2.4.3.3"，说明里有 "David Miller: network zerocopy, Sparc sync …"。一类。存档 `K-27-v244pre3-tcp-quickack.txt` 第 24 行。

`tcp(7)` 对它的描述写着这个选项"不是永久的"：

> This flag is not permanent, it only enables a switch to or from quickack mode. Subsequent operation of the TCP protocol will once again enter/leave quickack mode depending on internal protocol processing and factors such as delayed ack timeouts occurring and data transfer.

意思是：这个标志不是永久的，它只是让连接切换到或离开快确认模式。之后 TCP 协议的运行又会根据内部处理，以及延迟确认超时、数据传输等因素，重新进入或离开快确认模式。

来源：Linux man-pages，tcp(7)。二类。存档 `K-37-man-tcp7.txt` 第 821 行。

改动(7)，2013 年起的一串。

自动 cork，3.14(提交 2013-12-05，3.14 发布 2014-03-30)。提交说明：

> With the introduction of TCP Small Queues, TSO auto sizing, and TCP pacing, we can implement Automatic Corking in the kernel, to help applications doing small write()/sendmsg() to TCP sockets.

意思是：有了 TCP 小队列、TSO 自动定大小、TCP 节奏发送之后，可以在内核里实现自动 cork，帮助那些每次只 `write()` 或 `sendmsg()` 一小块的应用。

来源：Eric Dumazet，提交 f54b311142a9 "tcp: auto corking"，2013-12-05，https://github.com/torvalds/linux/commit/f54b311142a92ea2e42598e347b84e1655caf8e3。一类。存档 `K-18-commit-autocork-3-14.txt` 第 13 行。

> If under 'size_goal', and at least one packet is still in Qdisc or NIC TX queues, set the TCP Small Queue Throttled bit, so that the push will be delayed up to TX completion time.

意思是：如果小于 `size_goal`，并且至少有一个包还在 Qdisc 或网卡发送队列里，就设上"TCP 小队列限流"位，让这次推送最多延迟到发送完成的时候。

来源：Eric Dumazet，提交 f54b311142a9，2013-12-05。一类。存档 `K-18-commit-autocork-3-14.txt` 第 20 行。

测量：同一个提交里，每次 write 128 字节、4 条流的 netperf：开自动 cork 吞吐 9410.39，关掉是 6624.89(提交说明里的数；单位没有在这几行里写，netperf TCP_STREAM 的单位是 10^6 比特每秒)。

> lpq83:~# echo 1 >/proc/sys/net/ipv4/tcp_autocorking lpq83:~# perf stat ./super_netperf 4 -t TCP_STREAM -H lpq84 -- -m 128 9410.39

意思是：开自动 cork，4 条流、每次写 128 字节，结果 9410.39。

来源：Eric Dumazet，提交 f54b311142a9，2013-12-05。一类。存档 `K-18-commit-autocork-3-14.txt` 第 47 行。

> lpq83:~# echo 0 >/proc/sys/net/ipv4/tcp_autocorking lpq83:~# perf stat ./super_netperf 4 -t TCP_STREAM -H lpq84 -- -m 128 6624.89

意思是：关自动 cork，同样的测试，结果 6624.89。

来源：Eric Dumazet，提交 f54b311142a9，2013-12-05。一类。存档 `K-18-commit-autocork-3-14.txt` 第 67 行。

后来这个功能被另一个改动无意中弄坏过，2018 年修回来(提交说明直接写了原因)：

> When adding rb-tree for TCP retransmit queue, we inadvertently broke TCP autocorking. tcp_should_autocork() should really check if the rtx queue is not empty.

意思是：给 TCP 重发队列改成红黑树的时候，我们无意中弄坏了 TCP 自动 cork。`tcp_should_autocork()` 本该检查重发队列是否非空。

来源：Eric Dumazet，提交 114f39feab36 "tcp: restore autocorking"，2018-05-02，https://github.com/torvalds/linux/commit/114f39feab360e6c7b0c4238697f223444d662a1。一类。存档 `K-19-commit-restore-autocorking.txt` 第 13 行。

按路由开关 quickack，3.11(Cong Wang，2013)。提交说明里引了 Eric 和 David 为什么不能自动判断：

> ACKS might also be delayed because of bidirectional traffic, and is more controlled by the application response time. TCP stack can not easily estimate it.

意思是：确认被延迟也可能是因为双向通信，这更多由应用的响应时间决定。TCP 栈不容易估计它。

来源：Eric Dumazet(被 Cong Wang 在提交说明里引用)，提交 bcefe17cffd0 "tcp: introduce a per-route knob for quick ack"，2013-06-15，https://github.com/torvalds/linux/commit/bcefe17cffd06efdda3e7ad679ea743236e6271a。一类(提交说明)；被引用的原话属于转引。存档 `K-44-commit-quickack-route-knob.txt` 第 16 行。

SACK 压缩，4.18(提交 2018-05-17，4.18 发布 2018-08-12)：

> When TCP receives an out-of-order packet, it immediately sends a SACK packet, generating network load but also forcing the receiver to send 1-MSS pathological packets, increasing its RTX queue length/depth, and thus processing time.

意思是：TCP 收到乱序包时，马上发一个 SACK 包，既增加网络负载，也迫使(对方)发出 1 个 MSS 的病态小包，让它的重发队列变长变深，处理时间随之增加。

来源：Eric Dumazet，提交 5d9f4262b7ea "tcp: add SACK compression"，2018-05-17，https://github.com/torvalds/linux/commit/5d9f4262b7ea41ca9981cc790e37cca6e37c789e。一类。存档 `K-20-commit-sack-compression.txt` 第 13 行。

> Instead of sending a SACK, we program this timer with a small delay, based on RTT and capped to 1 ms : delay = min ( 5 % of RTT, 1 ms)

意思是：不立刻发 SACK，而是设一个定时器，延迟很短，按往返时间算，最多 1 毫秒：延迟 = min(往返时间的 5%，1 毫秒)。

来源：Eric Dumazet，提交 5d9f4262b7ea，2018-05-17。一类。存档 `K-20-commit-sack-compression.txt` 第 24 行。

这个改动压缩的是乱序时的 SACK，不是普通数据确认。所以线索 K4 里"确认压缩"要写成"SACK 压缩"。

`pingpong` 阈值，5.1(Wei Wang，2019-01-25)：

> In order to be more confident about an on-going interactive session, we increment pingpong count by 1 for every interactive transaction and we adjust TCP_PINGPONG_THRESH to 3. This means, we only consider a session in pingpong mode after we see 3 interactive transactions, and start to activate delayed acks in quick ack mode.

意思是：为了更确信一条连接真的是交互式的，我们每见到一次交互式的来回就把 pingpong 计数加 1，并把 `TCP_PINGPONG_THRESH` 调成 3。也就是见到 3 次交互式来回之后才认为连接处在 pingpong 模式，并开始在快确认模式里启用延迟确认。

来源：Wei Wang，提交 4a41f453bedf "tcp: change pingpong threshold to 3"，2019-01-25，https://github.com/torvalds/linux/commit/4a41f453bedfd5e9cd040bad509d9da49feb3e2c。一类。存档 `K-46-commit-pingpong-thresh-3.txt` 第 13 行。

这和第三篇 §14 的实验有关：实验里客户端两次 write 加服务端一次回话是"一问一答"，但只有这样的来回累计到阈值才会进 pingpong 模式；在 5.1 以前一次来回就够。实验用 7.0，7.0 里这个阈值是 sysctl `tcp_pingpong_thresh`(7.0 的 sysctl 表里有 `tcp_pingpong_thresh`，存档 `K-57-v70-sysctl-grep.txt` 第 18 行)。

待办队列里合并确认，6.7(提交 2023-09-11)：

> The idea is to detect we are in the backlog processing and defer all eligible ACK into a single one, sent from tcp_release_cb().

意思是：思路是发现正处在处理待办队列的过程中，就把所有该发的确认合成一个，从 `tcp_release_cb()` 里发。

来源：Eric Dumazet，提交 133c4c0d3717 "tcp: defer regular ACK while processing socket backlog"，2023-09-11，https://github.com/torvalds/linux/commit/133c4c0d37175f510a10fa9bed51e223936073fc。一类。存档 `K-43-commit-defer-ack-backlog.txt` 第 37 行。

> - Throughput is increased by 20% (100Gbit -> 120Gbit). - Number of generated ACK per second shrinks from 240,000 to 40,000. - Number of backlog drops per second shrinks from 230 to 0.

意思是：吞吐提高 20%(100Gbit 到 120Gbit)；每秒产生的确认数从 240,000 降到 40,000；每秒待办队列丢包数从 230 降到 0。

来源：Eric Dumazet，提交 133c4c0d3717，2023-09-11(测试环境：200Gbit 网卡单条 TCP 流)。一类。存档 `K-43-commit-defer-ack-backlog.txt` 第 45 行。

和第三篇 §6.8 的关系见第 5 节。

读走一个 MSS 之后的边界问题，6.6(Neal Cardwell，2023-10-01)：

> Thus if the app is not ping-pong, we have this painful case where [...] but a write whose last skb is an exact multiple of 1*MSS can get a 40ms delayed ACK.

意思是：所以如果应用不是一问一答，就会有这个别扭的情形：超过 1 个 MSS 的数据立刻确认，不到 1 个 MSS 的也立刻确认，但最后一个包恰好是 1 个 MSS 整数倍的一次写，却可能拿到 40 毫秒的延迟确认。

来源：Neal Cardwell，提交 4720852ed9af "tcp: fix delayed ACKs for MSS boundary condition"，2023-10-01，https://github.com/torvalds/linux/commit/4720852ed9afb1c5ab84e96135cb5b73d5afde6f。一类。存档 `K-42-commit-delack-mss-boundary.txt` 第 41 行。

> Fixes: 1da177e4c3f4 ("Linux-2.6.12-rc2")

意思是：这个提交说明里标的"引入问题的提交"是 Linux 2.6.12-rc2，也就是 git 历史的起点。

来源：Neal Cardwell，提交 4720852ed9af，2023-10-01。一类。存档 `K-42-commit-delack-mss-boundary.txt` 第 64 行。

`Fixes:` 指向的是 git 历史起点，意思是"至少 2005 年起就有"，不是说问题恰好是 2.6.12-rc2 引入的。

延迟确认上限跟着 `rto_min` 走，6.7(提交 2023-09-20)：

> While BPF allows to set icsk->->icsk_delack_max and/or icsk->icsk_rto_min, we have an ip route attribute (RTAX_RTO_MIN) to be able to tune rto_min, but nothing to consequently adjust max delayed ack, which vary from 40ms to 200 ms (TCP_DELACK_{MIN|MAX}).

意思是：BPF 可以设 `icsk_delack_max` 和 `icsk_rto_min`，路由属性 `RTAX_RTO_MIN` 也能调 `rto_min`，但没有东西跟着调整最大延迟确认，而它在 40 毫秒到 200 毫秒之间变化(`TCP_DELACK_{MIN|MAX}`)。

来源：Eric Dumazet，提交 bbf80d713fe7 "tcp: derive delack_max from rto_min"，2023-09-20，https://github.com/torvalds/linux/commit/bbf80d713fe75cfbecda26e7c03a9a8d22af2f4f。一类。存档 `K-45-commit-delack-max-from-rto-min.txt` 第 13 行。

`TCP_DELACK_MAX_US`，6.15(Jason Xing，2025-03-17)：

> Support adjusting/reading delayed ack max for socket level by using set/getsockopt().

意思是：支持用 `setsockopt`/`getsockopt` 在套接字级别调整和读取最大延迟确认。

来源：Jason Xing，提交 9552f90835ef "tcp: support TCP_DELACK_MAX_US for set/getsockopt use"，2025-03-17，https://github.com/torvalds/linux/commit/9552f90835ef3552d0af327e48dc360717777d62。一类。存档 `K-47-commit-delack-max-us-sockopt.txt` 第 13 行。

### 2.4 当时放弃了哪些做法

结论：找到 7 个。

(a) Tymnet 的"限速加定时器"，Nagle 自己放弃：

> Its flaw is that it is hard to come up with a time limit that will satisfy everyone.

意思是：它的毛病是很难定出一个让所有人都满意的时间上限。

来源：John Nagle，RFC 896，1984-01-06。一类。存档 `K-01-rfc896-nagle.txt` 第 192 行。

(b) "按往返时间自适应定时器"，Nagle 也没用：

> Clearly an adaptive approach is desirable. One would expect a proposal for an adaptive inter-packet time limit based on the round-trip delay observed by TCP. While such a mechanism could certainly be implemented, it is unnecessary.

意思是：显然自适应的办法更好。会有人提议按 TCP 观察到的往返延迟定一个自适应的包间时间上限。这样的机制当然能实现，但没有必要。

来源：John Nagle，RFC 896，1984-01-06。一类。存档 `K-01-rfc896-nagle.txt` 第 202 行。

(c) 固定 200 到 300 毫秒的确认延迟：RFC 813 自己说没验证过(见 2.1 引文)，并且建议在复杂的实现里动态测这个间隔：

> In a sophisticated TCP, which is expected to adjust dynamically (rather than manually) to changing network conditions, it would be appropriate to measure this interval and respond

意思是：在预期会随网络变化动态(而不是手动)调整的复杂 TCP 里，测量这个间隔并作出响应是合适的。

来源：David D. Clark，RFC 813 附录 A。一类。存档 `K-02-rfc813-window-ack.txt` 第 1126 行。

Linux 采用了这个方向：1.3.87 起就有 `ato` 估计(见 2.3)，7.0 里还在(存档 K-53 第 45 行 `tcp_event_data_recv`)。

(d) 不让 `TCP_NODELAY` 和 `TCP_CORK` 一起用：2.1.127 直接返回错误(见 2.3 的引文)，2.5.71 才放开(手册页)。

(e) Andrea Arcangeli 2003 年的补丁(改 `ato` 下限处理、把 srtt 上限换成 rto、改"且"为"或"、读时不轻易补窗口确认)，Kuznetsov 回信逐条驳回。其中一条的理由：

> It is necessary to provide more or less sane behaviour on interactive session when ato > 100msec. Clamping by rto just does not make any sense.

意思是：在 `ato` 大于 100 毫秒的交互会话里，要让行为大致合理，这是必须的。用 rto 来限定毫无道理。

来源：Alexey Kuznetsov，Re: 2.4 delayed acks don't work, fixed，linux-kernel，2003-03-18，https://lkml.rescloud.iu.edu/hypermail/linux/kernel/0303.2/0543.html。一类。存档 `K-40-lkml-2003-kuznetsov-reply.txt` 第 47 行。

他同一封信里承认一条可能对："第 6 条，读的时候'窗口放大一倍才补确认'这个启发没有道理，可以放得更宽"：

> Unnumbered 6th one may be right, the heuristic with expansion twice have no explanation, I think it can be relaxed even more.

意思是：没编号的第 6 条可能是对的：窗口扩大一倍这个启发没有解释，我想可以放得更宽。

来源：Alexey Kuznetsov，同上，2003-03-18。一类。存档 `K-40-lkml-2003-kuznetsov-reply.txt` 第 61 行。

7.0 里 `__tcp_cleanup_rbuf` 里还有 `2*rcv_window_now <= tp->window_clamp` 和 `new_window >= 2 * rcv_window_now` 的"两倍"判断(存档 K-22)，所以我没有查到这条后来有没有被放宽。

David Miller 同一串里对 Andrea 说的另一件事(发送方应用故意慢发，是应用的问题)：

> Introducing artificial delays on the sending side of a unidirectional TCP transfer is really bad for performance and I can assure you that more than just "weird delayed ACK" behavior will result.

意思是：在单向 TCP 传输的发送端人为加延迟对性能很糟，我可以保证不会只是出现"奇怪的延迟确认"行为。

来源：David S. Miller，Re: 2.4 delayed acks don't work, fixed，linux-kernel，2003-03-18，https://lkml.rescloud.iu.edu/hypermail/linux/kernel/0303.2/0624.html。一类。存档 `K-41-lkml-2003-davem-reply.txt` 第 30 行。

(f) Ben Greear 2012 年的 RFC 补丁：把延迟确认的段数、最小、最大值做成 sysctl 和套接字选项：

> We export the number of segments and the timeout limits specified above, so that a user can tune them according to their needs.

意思是：我们把上面规定的段数和超时上限导出来，让用户按自己的需要调。

来源：Ben Greear，[RFC] TCP: Support configurable delayed-ack parameters，2012-06-18(LWN 转存)，https://lwn.net/Articles/502585/。二类。存档 `K-39-lwn-configurable-delack.txt` 第 80 行。

这个补丁没有进主线：7.0 的 sysctl 表里没有 `tcp_default_delack_*`，延迟确认的上限最后是以 `TCP_DELACK_MAX_US` 套接字选项和 BPF 选项的形式出现(6.15)，下限没有可调的开关。"没进主线"的依据是 7.0 的 sysctl 文件里没有 `tcp_default_delack_*`，只有 `TCP_DELACK_MAX_US`(存档 `K-57-v70-sysctl-grep.txt` 第 24 行)；邮件列表上有没有对这个补丁的回复，没查到。

(g) 用启发式自动判断"该不该延迟确认"，提交说明里记了 David Miller 和 Eric Dumazet 不赞成：

> ACKs are the only information we have to detect loss.

意思是：确认是我们检测丢包的唯一信息。

来源：David Miller(被 Cong Wang 在提交说明里引用)，提交 bcefe17cffd0，2013-06-15。一类(提交说明)，原话是转引。存档 `K-44-commit-quickack-route-knob.txt` 第 30 行。

还有 Minshall 的改法：Linux 采用了(2.3.41pre2)。我没有找到 Minshall 草稿后来有没有变成 RFC。

### 2.5 留下什么遗憾

结论：(1)Nagle 本人一直说延迟确认才是问题，且两端各管一头，没法协调；(2)`TCP_QUICKACK` 不持久，要反复设；(3)Linux 里延迟确认的边界问题长期存在(2.6.12-rc2 到 6.6)；(4)自动 cork 曾被无意弄坏；(5)延迟确认的下限和上限(40、200 毫秒)没有理由记录，只能靠后来的补丁改成可调。

(1) Nagle 本人 2024 年的话见 2.2(存档 K-30 第 18 行)，另一句：

> It is not, in general, a net win. It is a preventative measure against things getting really bad.

意思是：它总的来说不是净赚的。它是防止事情变得很糟的预防措施。

来源：HN 用户 Animats，2024-05-16，https://news.ycombinator.com/item?id=40352656。一类(账号同一)。存档 `K-30-hn-40352656.txt` 第 35 行。

(2) `TCP_QUICKACK` 不持久，见 2.3 的手册页引文；Nagle 本人 2022 年也说了 "you have to re-enable it regularly"(2.2)。

(3) 边界问题，见 2.3 的 K-42。7.0 里 `__tcp_cleanup_rbuf` 里多了 `ICSK_ACK_PUSHED2`，就是这次修复的一部分(存档 K-22)。

(4) 见 2.3 K-19。

(5) 见 2.3。`TCP_DELACK_MIN` 到 7.0 仍然是 `HZ/25`，没有任何开关可以改最小值(7.0 的 tcp.h，存档 K-22 第 14 行)。

## 3 外面的源头

- Nagle 算法：RFC 896，John Nagle，1984-01-06(K-01)。
- 延迟确认：RFC 813，David Clark(K-02)；RFC 1122 §4.2.3.2(1989-10，K-03)；RFC 5681 §4.2 重申"至少每两个满包确认一次，最晚 500 毫秒"(K-04)。
- BSD 的做法：4.3BSD 的全局 200 毫秒快定时器(K-32、K-34)和 `TF_DELACK`(K-35)。
- Minshall 的改法：draft-minshall-nagle-01，1999-06-17(K-36)。

RFC 1122 对 Nagle 和延迟确认的规定：

> A TCP SHOULD implement a delayed ACK, but an ACK should not be excessively delayed; in particular, the delay MUST be less than 0.5 seconds, and in a stream of full-sized segments there SHOULD be an ACK for at least every second segment.

意思是：TCP 应该实现延迟确认，但确认不应过度延迟；具体说，延迟必须小于 0.5 秒，并且在满包流里至少应该每第二个包确认一次。

来源：R. Braden 编，RFC 1122 §4.2.3.2，1989-10，https://www.rfc-editor.org/rfc/rfc1122.txt。一类。存档 `K-03-rfc1122.txt` 第 5657 行。

> A TCP SHOULD implement the Nagle Algorithm [TCP:9] to coalesce short segments. However, there MUST be a way for an application to disable the Nagle algorithm on an individual connection.

意思是：TCP 应该实现 Nagle 算法来合并短段。但是必须有办法让应用在单条连接上关掉 Nagle 算法。

来源：RFC 1122 §4.2.3.4。一类。存档 `K-03-rfc1122.txt` 第 5770 行。

> A delayed ACK gives the application an opportunity to update the window and perhaps to send an immediate response.

意思是：延迟确认给应用一个机会去更新窗口，并且可能马上发出回应。

来源：RFC 1122 §4.2.3.2 的讨论。一类。存档 `K-03-rfc1122.txt` 第 5675 行。

RFC 5681 的版本：

> an ACK SHOULD be generated for at least every second full-sized segment, and MUST be generated within 500 ms of the arrival of the first unacknowledged packet.

意思是：至少每第二个满包应该产生一个确认，并且必须在第一个未确认的包到达后 500 毫秒内产生。

来源：M. Allman、V. Paxson、E. Blanton，RFC 5681 §4.2，https://www.rfc-editor.org/rfc/rfc5681.txt。一类。存档 `K-04-rfc5681.txt` 第 597 行。

Minshall 草稿对"延迟确认到底多久"的说法(和 BSD 的快定时器对得上)：

> the actual maximum time the acknowledgement can be delayed is 500ms [RFC1122], but most systems implement a maximum of 200ms, and we shall assume that number in this document). The way delayed ACKs are implemented in some systems causes the delayed ACK to be generated anytime between 0ms and 200ms; in this case, the average amount of time before the delayed ACK is generated is 100ms.

意思是：确认实际能被延迟的最大时间是 500 毫秒(RFC 1122)，但大多数系统实现的最大值是 200 毫秒，本文按这个数算。有些系统里延迟确认的实现使得确认会在 0 到 200 毫秒之间的任何时刻产生；这种情况下，延迟确认产生之前的平均时间是 100 毫秒。

来源：Greg Minshall，draft-minshall-nagle-01，1999-06-17。一类。存档 `K-36-minshall-nagle-draft.txt` 第 89 行。

## 4 线索核对

| 线索编号 | 线索说的 | 结果 | 凭据 |
|---|---|---|---|
| K1 | RFC 896 是 1984 年 1 月，John Nagle | 对。文件头：John Nagle，1984 年 1 月 6 日，Ford Aerospace | K-01 第 5 到 7 行 |
| K2 | RFC 1122(1989) 4.2.3.2：延迟不超过 500 毫秒，至少每两个满包确认一次 | 对，但措辞要改：延迟是"必须小于 0.5 秒"(MUST)，"每第二个包确认"是 SHOULD(RFC 5681 §4.2 写明 RFC 1122 里这一条一处写 SHOULD 一处写 MUST，5681 统一成 SHOULD) | K-03 第 5657 行；K-04 第 598 行和第 603 行 |
| K3 | Nagle 在 Hacker News 上多次发帖说问题在延迟确认 | 对。至少找到 2015-02-14(K-29)、2015-11-21(K-28)的署名原帖，以及 2022-12-30(K-31)、2024-05-15/16(K-30)用户名 Animats 的帖子；2022、2024 两处没有署名，账号同一性靠 2015 年署名帖加第三人说明 | K-29、K-28、K-31、K-30 |
| K4 | `TCP_CORK` 是 2.2 | 对但要说清：加进代码的是 2.1.127(开发线，kernel.org 文件日期 1998-11-07)，手册页写 "since Linux 2.2"，稳定的 2.2 系列里才第一次有 | K-09、K-10、K-37 第 740 行 |
| K4 | `TCP_QUICKACK` 是 2.4.4 | 对。2.4.4-pre3(patch 文件日期 2001-04-13)里加入，2.4.4 发布于 2001-04-28；手册页写 "since Linux 2.4.4" | K-27、K-13、K-12、K-37 |
| K4 | 自动 cork 是 3.14(2013，Eric Dumazet) | 对。提交 2013-12-05，进 3.14，3.14 发布 2014-03-30 | K-18、K-54 |
| K4 | 确认压缩是 4.18(2018，Eric Dumazet) | 版本年份对，名称不对：加的是 SACK 压缩(乱序时延后发 SACK)，不是普通数据确认的压缩。提交 2018-05-17，4.18 发布 2018-08-12 | K-20、K-54 |
| K5 | Linux 的 40 毫秒是 `TCP_DELACK_MIN = HZ/25` | 对，但这个写法不是一开始就有：2.3.41pre2 里是 "2 个滴答，不管 HZ"(HZ=100 时 20 毫秒)；`HZ/25` 在 2.4.0-test12 的预发补丁里出现 | K-23、K-26 |
| (线索里没写，但相关) | 200 毫秒 | 上限 `HZ/5` 在 2.3.43pre5 出现；之前(2.3.41pre2)上限是 `HZ/2`(500 毫秒)；1.3.87 的 `tcp_send_delayed_ack(sk, HZ/2)` 也是半秒 | K-23、K-26、K-15 |

## 5 回填前面文章的待核项

### 待核 20：小包合并和延迟确认各自的准确规则

第三篇 §14 写的是"通行说法的简化"。按 7.0 的代码，准确规则如下。

小包合并(7.0)。`tcp_nagle_check` 为真时就压住这个包：它不满一个 MSS，并且(设了 `TCP_CORK`，或没关 Nagle 且有包在外面且 `tcp_minshall_check` 为真)；`tcp_minshall_check` 只看"最近发出的小包"有没有被确认，而不是"所有包"。所以 7.0 里的 Nagle 是 Minshall 版，不是 RFC 896 的原版。

7.0 里的注释直接写了"Minshall 版"，并且把判断条件列出来：

> /* Minshall's variant of the Nagle send check. */

意思是：这是 Nagle 发送检查的 Minshall 版。

来源：Linux 内核，net/ipv4/tcp_output.c `tcp_minshall_check` 前的注释，v7.0(2026-04-12)，https://github.com/torvalds/linux/blob/v7.0/net/ipv4/tcp_output.c。一类。存档 `K-48-v70-nagle-autocork-code.txt` 第 59 行。

> Return false, if packet can be sent now without violation Nagle's rules: 1. It is full sized. (provided by caller in %partial bool) 2. Or it contains FIN. (already checked by caller) 3. Or TCP_CORK is not set, and TCP_NODELAY is set. 4. Or TCP_CORK is not set, and all sent packets are ACKed. With Minshall's modification: all sent small packets are ACKed.

意思是：返回 false 表示这个包现在发出去不违反 Nagle 的规则：1 它是满包(由调用者通过 `partial` 传进来)；2 或者带 FIN(调用者已检查)；3 或者没设 `TCP_CORK`、且设了 `TCP_NODELAY`；4 或者没设 `TCP_CORK`，并且发出去的包都确认了。按 Minshall 的改法：发出去的小包都确认了。

来源：Linux 内核，net/ipv4/tcp_output.c `tcp_nagle_check` 前的注释，v7.0。一类。存档 `K-48-v70-nagle-autocork-code.txt` 第 81 行。

> return partial && ((nonagle & TCP_NAGLE_CORK) || (!nonagle && tp->packets_out && tcp_minshall_check(tp)));

意思是：(代码)这是"不满一个满包"，并且(设了 cork，或者没关 Nagle 且有包在外面且最近发的小包还没确认)时，压住这个包。

来源：Linux 内核，net/ipv4/tcp_output.c `tcp_nagle_check`，v7.0。一类。存档 `K-48-v70-nagle-autocork-code.txt` 第 91 行。

第三篇实验的现象(第二个 write 被压住)符合这条规则吗：第一个 10 字节的小包发出后还没被确认，`snd_sml` 指在它的末尾，在"已确认位置"之后，所以第二个 10 字节的小包被压住。是的。

延迟确认(7.0)。收到数据后 `__tcp_ack_snd_check` 决定是当场确认还是挂定时器，条件见下面第 28 项；挂定时器时 `tcp_send_delayed_ack` 把延迟取成：确认延迟估计 `ato`，如果 `ato` 大于 `TCP_DELACK_MIN`(40 毫秒)，再限制在 `HZ/2`(如果是 pingpong 或有 PUSHED 标志则限制在 `TCP_DELACK_MAX`，200 毫秒)之内，如果已有往返时间估计就再限制在 `max(srtt, 40毫秒)` 之内，最后再限制在 `tcp_delack_max(sk)`(由 `icsk_delack_max` 和 `rto_min - 1` 两者取小)之内。

> if (ato > TCP_DELACK_MIN) { const struct tcp_sock *tp = tcp_sk(sk); int max_ato = HZ / 2; if (inet_csk_in_pingpong_mode(sk) || (icsk->icsk_ack.pending & ICSK_ACK_PUSHED)) max_ato = TCP_DELACK_MAX;

意思是：如果 `ato` 比 40 毫秒大，上限取半秒；是 pingpong 模式或有 PUSHED 标志时上限取 200 毫秒。

来源：Linux 内核，net/ipv4/tcp_output.c `tcp_send_delayed_ack`，v7.0。一类。存档 `K-22-v70-ack-decision-code.txt` 第 242 行。

`ato` 本身是估计出来的，不是常数：每来一个数据包按两次到达的间隔更新(见存档 K-53)：

> } else if (m < icsk->icsk_ack.ato) { icsk->icsk_ack.ato = (icsk->icsk_ack.ato >> 1) + m;

意思是：这次与上一个包的间隔 `m` 小于当前 `ato` 时，新的 `ato` 是旧的一半加 `m`。

来源：Linux 内核，net/ipv4/tcp_input.c `tcp_event_data_recv`，v7.0。一类。存档 `K-53-v70-tcp-event-data-recv.txt` 第 44 行。

所以第三篇实验里测到的 73 毫秒，介于 40 毫秒下限和 200 毫秒上限之间，符合"定时器值是估计出来的"这一点；具体为什么是 73 毫秒，我没有去算(需要实验的包间隔数据)。

还有两个"规则"在第三篇里没有提：(1)连接刚开始，前面若干个包按"快确认"处理(次数上限是 `TCP_MAX_QUICKACKS`)，不延迟；(2)一问一答的连接(`pingpong`)才让延迟确认有机会和回应捎带。引用：

> /* Send ACKs quickly, if "quick" count is not exhausted and the session is not interactive.

意思是：如果"快确认"次数没用完，并且会话不是交互式的，就快速发确认。

来源：Linux 内核，net/ipv4/tcp_input.c `tcp_in_quickack_mode` 前的注释，v7.0。一类。存档 `K-22-v70-ack-decision-code.txt` 第 117 行。

这和第三篇实验里"第 10 轮"的现象的关系：实验是 20 轮，延迟确认定时器到点 35 次(第三篇的数)；与 `quick` 计数、`pingpong` 阈值的关系，我没有逐轮核对。

### 待核 28：数据来得密时，确认留到程序 read 之后再发

条件在 7.0 的 `__tcp_ack_snd_check`(收包路径上)。注释和代码：

> /* More than one full frame received... */ if (((tp->rcv_nxt - tp->rcv_wup) > inet_csk(sk)->icsk_ack.rcv_mss && /* ... and right edge of window advances far enough. (tcp_recvmsg() will send ACK otherwise). If application uses SO_RCVLOWAT, we want send ack now if we have not received enough bytes to satisfy the condition. [...] (tp->rcv_nxt - tp->copied_seq < sk->sk_rcvlowat || __tcp_select_window(sk) >= tp->rcv_wnd)) ||

意思是：收到的超过一个满帧，并且窗口右边界能推进得足够远(否则由 `tcp_recvmsg()` 发确认)；如果应用用了 `SO_RCVLOWAT`，在还没收够它要的字节数时就当场发。

来源：Linux 内核，net/ipv4/tcp_input.c `__tcp_ack_snd_check`，v7.0。一类。存档 `K-22-v70-ack-decision-code.txt` 第 139 行。

读一边的代码(`__tcp_cleanup_rbuf`，程序 read 数据之后调)：

> /* Once-per-two-segments ACK was not sent by tcp_input.c */ tp->rcv_nxt - tp->rcv_wup > icsk->icsk_ack.rcv_mss ||

意思是：这是"每两个包确认一次"这一条没有在 `tcp_input.c`(收包路径)里发的时候，由读的这一侧补发。

来源：Linux 内核，net/ipv4/tcp.c `__tcp_cleanup_rbuf`，v7.0。一类。存档 `K-22-v70-ack-decision-code.txt` 第 40 行。

> /* Clean up data we have read: This will do ACK frames. */ tcp_cleanup_rbuf(sk, copied);

意思是：清理我们已经读走的数据：这会发确认帧。

来源：Linux 内核，net/ipv4/tcp.c `tcp_recvmsg_locked`，v7.0。一类。存档 `K-52-v70-recvmsg-cleanup-call.txt` 第 43 行。

条件整理(都出自上面 K-22，不是我另外实验)：
1. 收包路径当场确认：(超过一个满帧 且 [没用 SO_RCVLOWAT 要的数没收够 或 窗口能推进到不小于当前通告窗口])，或者在快确认模式(`quick` 没用完且不是 pingpong，或路由开了 quickack)，或者协议状态要求马上确认(`ICSK_ACK_NOW`)。
2. 否则：如果没有乱序数据，挂延迟确认定时器；有乱序数据则按 SACK 压缩的规则(`tcp_comp_sack_nr` 等)发或延后。
3. 留给 read：超过一个满帧但窗口推进得不够时，收包路径不发，等程序 read 之后在 `__tcp_cleanup_rbuf` 里发(同一函数里还有：读走后窗口至少翻倍就发)。
4. 另外 6.7 起，如果这时程序占着 socket(`sock_owned_by_user_nocheck`)且 sysctl `tcp_backlog_ack_defer` 打开(默认打开)，收包路径把确认记成 `TCP_ACK_DEFERRED`，等程序放开 socket 时在 `tcp_release_cb` 里发：

> if ((flags & TCPF_ACK_DEFERRED) && inet_csk_ack_scheduled(sk)) tcp_send_ack(sk);

意思是：放开 socket 时，如果有"确认被推迟"标志，并且还有确认待发，就发出去。

来源：Linux 内核，net/ipv4/tcp_output.c `tcp_release_cb`，v7.0。一类。存档 `K-48-v70-nagle-autocork-code.txt` 第 44 行。

这条和第三篇 §6.8 实测的关系：实测里 502 次确认出现在程序的 read 之后，调用链是 `tcp_recvmsg` 往下到 `tcp_send_ack`。按 7.0 代码，`tcp_recvmsg` 先 `lock_sock`、`tcp_recvmsg_locked` 里调 `tcp_cleanup_rbuf`、再 `release_sock`(存档 K-52)；确认可能是 `__tcp_cleanup_rbuf` 发的，也可能是 `release_sock` 里 `tcp_release_cb` 发的(6.7 起，推迟的确认)。第三篇的调用链如果只截到 `tcp_recvmsg` 往下，两种都说得通，要区分得看链上有没有 `tcp_release_cb`。我没有看第三篇的原始 trace，所以这个区分没有核对。

这段逻辑最早是哪一版就有，要分开讲：

- "程序读走数据后补发确认(为了更新窗口)"最早在 0.98(1992-09-29)：`tcp_read` 在释放缓冲后判断窗口差(存档 K-05 第 99 行，"at this point we should send an ack if the difference in the window ...")。到 0.99.10 这一段变成 FIXME(`cleanup_rbuf` 只释放缓冲区，不发确认；存档 `K-55-cleanup-rbuf-early.txt` 第 40 行)，到 1.3.87 变成 "Tell the world if we raised the window" 加 `tcp_raise_window` 判断(同一存档第 105 到 107 行)。
- "收包路径上收到超过一个满帧就当场确认"最早在 2.3.41pre2(2000-01-28 之前)：`(tp->rcv_nxt - tp->rcv_wup) > tp->ack.rcv_mss`，同一版的 `cleanup_rbuf` 里也有同样的阈值，用来补发(存档 K-23 第 28 行)。
- "窗口推进得不够就不在收包路径上确认，留给 `tcp_recvmsg()`"这个判断第一次出现是 2.3.99pre4-1(2000-03-24 到 04-11 之间)，当时放在 `#ifdef TCP_MORE_COARSE_ACKS` 里(存档 K-24 第 28 行)；2.4.0-test7pre1(2000-08-10 到 08-24 之间)去掉 `#ifdef`、注释改成现在的样子(存档 K-25 第 26 行)。`__tcp_select_window(sk) >= tp->rcv_wnd` 这个条件在 2.6.13、v3.0、v4.0 里都一样(存档 `K-56-ack-snd-check-2613-30-40.txt` 第 8、26、44 行)。
- "程序占着 socket 时，确认推到 `tcp_release_cb` 发"：6.7，提交 133c4c0d3717，2023-09-11(存档 K-43)。
- 两条规则的理由：2.3.99pre4-1 的 `cleanup_rbuf` 里有一大段注释讲"为什么要在读完时补确认，并且为什么数 8 个包"(见 2.3 的引文，存档 K-24)。留到 read 之后发的理由，源码注释的原话只有 "Avoid to send immediate ACK from input path, if it does not advance window far enough. tcp_recvmsg() will do this."(窗口没涨够就不在收包路径确认)；第三篇写的"让确认里报的窗口是读走之后的新数"与这句话对得上，但这句话没有直接说"为了报新窗口"，这一层是我的解读。

作者：这几处注释和提交说明里都没有署名(2.3.x 到 2.4.0-test 这几批 `linux-old` 提交都只有 "Import …")。`tcp_recvmsg_locked` 里有一句 "I was just happy when found this 8) --ANK"(存档 K-52 第 40 行)，署名 ANK 即 Alexey N. Kuznetsov，说明 `tcp_recvmsg` 这段至少有他动过手，但不能据此说是他加的"留给 read"这条规则。

## 6 没查到的

- 40 毫秒(`HZ/25`)和 200 毫秒(`HZ/5`)是谁定的、为什么：只找到最早出现的版本和代码注释(注释里只有 "minimal/maximal time to delay before sending an ACK")，没有当事人的解释。
- 2.3.41pre2 这次重写的作者：`linux-old` 的提交只写 "Import …"。
- 0.99.14n 和 0.99.14t 的确切发布日期：`linux-old` 的日期是导入时填的假日期，kernel.org 现在没有这两个版本的压缩包。
- Berkeley 加延迟确认的原始文档(1984 到 1986)：4.3BSD 的代码存了，4.2BSD 的 `tcp_input.c` 等在 unix-history-repo 里按我试的路径是 404，没有再找别的路径。
- `TCP_CORK` 的 200 毫秒上限在代码里的位置：只有手册页的话，没找到对应的代码。
- RFC 813 的日期没有存档。
- Minshall 草稿后来有没有变成 RFC：没查。
- 第三篇实验里 73 毫秒的具体来由：需要实验的包间隔数据。

## 7 和常见说法不一样的

- 常见说法："Nagle 算法和延迟确认碰在一起导致 40 毫秒延迟"。查到的是：RFC 896 和 4.3BSD 的延迟确认都和 40 毫秒无关；40 毫秒是 Linux 的 `TCP_DELACK_MIN`，来自 2.4.0-test12 预发补丁；4.3BSD 是每 200 毫秒的全局定时器；Minshall 的草稿里按 "200 毫秒，平均 100 毫秒" 讲。Nagle 本人的帖子里说的也是 200 毫秒。
- 常见说法："延迟确认是 Linux 为了省包做的"。查到的是：Linux 第一份 TCP(0.98)就有，且默认打开；1.3.87 的注释直接抄 RFC 1122 的规则。
- 常见说法："Nagle 的小包是指不到 MSS 的包"。查到的是：RFC 1122 是 "full-sized"；Linux 2.1.90 的 `tcp_snd_test` 里是 "不到半个 MSS"(`len < (sk->mss >> 1)`)，2.3.41pre2 以后是"不满当前 MSS"(`skb->len < mss_now`)。
- 常见说法："`TCP_NODELAY` 一直是关掉 Nagle"。查到的是：0.99.14n 里它是个空操作(注释 "Ready for Johannes delayed ACK code")，0.99.14t 才有真正的 `nonagle`。
- 常见说法："`TCP_QUICKACK` 是一个开关，设了就一直快确认"。查到的是：手册页和 Nagle 本人都说它不是永久的。
- 线索 K4 的"确认压缩"：是 SACK 压缩。
- Linux 的 Nagle 是 Minshall 的改版，不是 RFC 896 的原版(2.3.41pre2 起)。

## 8 给别的零件的线索

- 零件 E(一把锁和待办队列)：6.7 的 133c4c0d3717 "tcp: defer regular ACK while processing socket backlog"，提交说明里讲了待办队列处理时 CPU 的分工，存档 `K-43-commit-defer-ack-backlog.txt`；同一提交把确认推迟到 `tcp_release_cb`。
- 零件 E：`tcp_release_cb` 的完整函数在存档 `K-48-v70-nagle-autocork-code.txt`。
- 零件 G(重发)：RFC 5681 §4.2 和 `tcp_delack_max` 跟着 `rto_min - 1` 走(提交 bbf80d713fe7，存档 `K-45`)，说明延迟确认上限不能超过重发超时，否则对方误重发。
- 零件 J(定时器)：`tcp_delack_timer` 在 6.x 加了快速路径(提交 81df4fa94ee8 "tcp: add a fast path in tcp_delack_timer()"，2024-10-02，我没存档)；延迟确认定时器 `icsk_delack_timer`。
- 零件 L(网卡一侧合并)：autocork 的提交说明里提到 TSO 自动定大小、TCP 小队列、pacing(存档 `K-18`)，是 Nagle 在新环境里的替代。
- 零件 I(缓冲区)：`__tcp_select_window` 和"读走后窗口翻倍才补确认"的判断(存档 K-22)。
- 零件 H(拥塞)：提交 a3893637e1eb "tcp: do not force quickack when receiving out-of-order packets"(存档 `K-21`)，说明 GRO、确认压缩、丢包都使一个确认对应多个包，拥塞算法要考虑。

## 9 存档清单

说明：kernel.org 目录页是文件日期的凭据(日期是镜像上的文件时间，不是发布邮件)。本地仓库取出的存档，网址是按 3.2 节规则写的"公开可查的地址"；其中 0.98、0.99、0.99.14n/t、2.3.41pre2 等预发版在 kernel.org 现在已经没有对应压缩包，网址只用来标明是哪一版，内容来自 `linux-old` 的对应提交(提交号写在"是什么"一列)。

| 存档文件名 | 网址 | 是什么 | 一类/二类/三类 |
|---|---|---|---|
| `K-01-rfc896-nagle.txt` | https://www.rfc-editor.org/rfc/rfc896.txt | RFC 896(Nagle，1984-01-06) | 一类 |
| `K-02-rfc813-window-ack.txt` | https://www.rfc-editor.org/rfc/rfc813.txt | RFC 813(Clark)窗口和确认策略 | 一类 |
| `K-03-rfc1122.txt` | https://www.rfc-editor.org/rfc/rfc1122.txt | RFC 1122 主机需求(1989-10) | 一类 |
| `K-04-rfc5681.txt` | https://www.rfc-editor.org/rfc/rfc5681.txt | RFC 5681 TCP 拥塞控制(§4.2 确认规则) | 一类 |
| `K-05-v098-delayed-ack-code.txt` | https://cdn.kernel.org/pub/linux/kernel/Historic/linux-0.98.tar.gz#net/tcp/tcp.c | Linux 0.98 的延迟确认代码(tcp.h、sock.c、tcp.c 片段)；来自 linux-old 提交 49a5ead6f | 一类 |
| `K-06-v099-send-partial.txt` | https://cdn.kernel.org/pub/linux/kernel/Historic/linux-0.99.tar.gz#net/tcp/tcp.c | Linux 0.99 的 tcp_send_partial 和 tcp_write 片段；linux-old 提交 fe6f294c8 | 一类 |
| `K-07-v09914t-nagle-nodelay.txt` | https://cdn.kernel.org/pub/linux/kernel/Historic/v0.99/linux-0.99.14t.tar.gz#net/inet/tcp.c | Linux 0.99.14t 的 Nagle 判断和 TCP_NODELAY；linux-old 提交 b09578fd6 | 一类 |
| `K-08-v09914n-nodelay-first.txt` | https://cdn.kernel.org/pub/linux/kernel/Historic/v0.99/linux-0.99.14n.tar.gz#net/inet/tcp.c | Linux 0.99.14n 的 TCP_NODELAY(空操作)；linux-old 提交 4c09a612f | 一类 |
| `K-09-v21127-tcp-cork.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.127.tar.gz#net/ipv4/tcp.c | Linux 2.1.127 发布说明和 TCP_CORK 代码；linux-old 提交 c10fbfad6 | 一类 |
| `K-10-kernelorg-v21-listing.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.1/ | kernel.org v2.1 目录页(文件日期) | 二类 |
| `K-11-kernelorg-v23-listing.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.3/ | kernel.org v2.3 目录页(文件日期) | 二类 |
| `K-12-kernelorg-v24-listing.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.4/ | kernel.org v2.4 目录页(文件日期) | 二类 |
| `K-13-kernelorg-v24-testing-old.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.4/testing/old/ | kernel.org v2.4/testing/old 目录页(文件日期) | 二类 |
| `K-14-kernelorg-v24-old-test-kernels.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.4/old-test-kernels/ | kernel.org v2.4/old-test-kernels 目录页(文件日期) | 二类 |
| `K-15-v1387-delayed-ack.txt` | https://cdn.kernel.org/pub/linux/kernel/v1.3/linux-1.3.87.tar.gz#net/ipv4/tcp_output.c | Linux 1.3.87 的 tcp_send_delayed_ack、tcp_delack_estimator；linux-old 提交 9e3b4359a | 一类 |
| `K-16-kernelorg-v13-listing.txt` | https://cdn.kernel.org/pub/linux/kernel/v1.3/ | kernel.org v1.3 目录页(文件日期) | 二类 |
| `K-17-v2190-snd-test-quickack.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.90.tar.gz#include/net/tcp.h | Linux 2.1.90：提交说明、tcp_snd_test、quickack 宏、tcp_delack_estimator 注释；linux-old 提交 a9fd21753 | 一类 |
| `K-18-commit-autocork-3-14.txt` | https://github.com/torvalds/linux/commit/f54b311142a92ea2e42598e347b84e1655caf8e3 | 提交 f54b311142a9 tcp: auto corking(3.14) | 一类 |
| `K-19-commit-restore-autocorking.txt` | https://github.com/torvalds/linux/commit/114f39feab360e6c7b0c4238697f223444d662a1 | 提交 114f39feab36 tcp: restore autocorking | 一类 |
| `K-20-commit-sack-compression.txt` | https://github.com/torvalds/linux/commit/5d9f4262b7ea41ca9981cc790e37cca6e37c789e | 提交 5d9f4262b7ea tcp: add SACK compression(4.18) | 一类 |
| `K-21-commit-no-force-quickack-ofo.txt` | https://github.com/torvalds/linux/commit/a3893637e1eb0ef5eb1bbc52b3a8d2dfa317a35d | 提交 a3893637e1eb 乱序时不强制 quickack | 一类 |
| `K-22-v70-ack-decision-code.txt` | https://github.com/torvalds/linux/blob/v7.0/net/ipv4/tcp_input.c | Linux v7.0 的确认决策代码：tcp.h 常量、__tcp_cleanup_rbuf、quickack、__tcp_ack_snd_check、tcp_send_delayed_ack | 一类 |
| `K-23-v2341pre2-delack-nagle-code.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.41.tar.gz#include/net/tcp.h | Linux 2.3.41pre2：__tcp_ack_snd_check、cleanup_rbuf、Minshall/Nagle、DELACK 常量；linux-old 提交 2ed9217d5 | 一类 |
| `K-24-v2399pre4-coarse-acks.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.99-pre4.tar.gz#net/ipv4/tcp_input.c | Linux 2.3.99pre4-1：TCP_MORE_COARSE_ACKS 版 __tcp_ack_snd_check 和 cleanup_rbuf；linux-old 提交 acbe57766 | 一类 |
| `K-25-v240test7pre1-ack-code.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.4/old-test-kernels/linux-2.4.0-test7.tar.gz#net/ipv4/tcp_input.c | Linux 2.4.0-test7pre1：去掉 ifdef 的 __tcp_ack_snd_check 和 cleanup_rbuf；linux-old 提交 1751896cd | 一类 |
| `K-26-delack-constants-history.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.4/old-test-kernels/linux-2.4.0-test12.tar.gz#include/net/tcp.h | DELACK 常量的变化：2.3.43pre5(HZ/5)、2.4.0-test12 预发(HZ/25)；linux-old 提交 db9bd60b5、91e5f6a05 | 一类 |
| `K-27-v244pre3-tcp-quickack.txt` | https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=1a0153507ffae9cf3350e76c12d441788c0191e1 | Linux 2.4.4-pre3：TCP_QUICKACK、TCP_CORK/NODELAY 代码；linux-bk 提交 1a0153507f | 一类 |
| `K-28-hn-10608356.txt` | https://news.ycombinator.com/item?id=10608356 | Hacker News，2015-11-21，John Nagle(Animats)署名帖 | 一类 |
| `K-29-hn-9048947.txt` | https://news.ycombinator.com/item?id=9048947 | Hacker News，2015-02-14，John Nagle(Animats)署名帖 | 一类 |
| `K-30-hn-40352656.txt` | https://news.ycombinator.com/item?id=40352656 | Hacker News，2024-05-15/16，Animats(John Nagle)的帖子 | 一类 |
| `K-31-hn-34179999.txt` | https://news.ycombinator.com/item?id=34179999 | Hacker News，2022-12-30，Animats(John Nagle)的帖子 | 一类 |
| `K-32-bsd43-tcp-timer.txt` | https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_3/usr/src/sys/netinet/tcp_timer.c | 4.3BSD tcp_timer.c(tcp_fasttimo) | 一类 |
| `K-33-bsd43-tcp-output.txt` | https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_3/usr/src/sys/netinet/tcp_output.c | 4.3BSD tcp_output.c(Nagle 判断) | 一类 |
| `K-34-bsd43-protosw.txt` | https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_3/usr/src/sys/h/protosw.h | 4.3BSD protosw.h(PR_FASTHZ) | 一类 |
| `K-35-bsd43-tcp-input.txt` | https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_3/usr/src/sys/netinet/tcp_input.c | 4.3BSD tcp_input.c(TF_DELACK) | 一类 |
| `K-36-minshall-nagle-draft.txt` | https://www.ietf.org/archive/id/draft-minshall-nagle-01.txt | Minshall，draft-minshall-nagle-01(1999-06-17) | 一类 |
| `K-37-man-tcp7.txt` | https://man7.org/linux/man-pages/man7/tcp.7.html | Linux man-pages tcp(7) | 二类 |
| `K-38-lkml-2003-delack-fix.txt` | https://lkml.rescloud.iu.edu/hypermail/linux/kernel/0303.2/0166.html | Andrea Arcangeli，2.4 delayed acks don't work, fixed，2003-03-17 | 一类 |
| `K-39-lwn-configurable-delack.txt` | https://lwn.net/Articles/502585/ | Ben Greear 的 RFC 补丁邮件(LWN 转存)，2012-06-18 | 二类 |
| `K-40-lkml-2003-kuznetsov-reply.txt` | https://lkml.rescloud.iu.edu/hypermail/linux/kernel/0303.2/0543.html | Alexey Kuznetsov 的回信，2003-03-18 | 一类 |
| `K-41-lkml-2003-davem-reply.txt` | https://lkml.rescloud.iu.edu/hypermail/linux/kernel/0303.2/0624.html | David S. Miller 的回信，2003-03-18 | 一类 |
| `K-42-commit-delack-mss-boundary.txt` | https://github.com/torvalds/linux/commit/4720852ed9afb1c5ab84e96135cb5b73d5afde6f | 提交 4720852ed9af 延迟确认的 MSS 边界(6.6) | 一类 |
| `K-43-commit-defer-ack-backlog.txt` | https://github.com/torvalds/linux/commit/133c4c0d37175f510a10fa9bed51e223936073fc | 提交 133c4c0d3717 处理待办队列时合并确认(6.7) | 一类 |
| `K-44-commit-quickack-route-knob.txt` | https://github.com/torvalds/linux/commit/bcefe17cffd06efdda3e7ad679ea743236e6271a | 提交 bcefe17cffd0 按路由开关 quickack(3.11) | 一类 |
| `K-45-commit-delack-max-from-rto-min.txt` | https://github.com/torvalds/linux/commit/bbf80d713fe75cfbecda26e7c03a9a8d22af2f4f | 提交 bbf80d713fe7 delack_max 跟 rto_min(6.7) | 一类 |
| `K-46-commit-pingpong-thresh-3.txt` | https://github.com/torvalds/linux/commit/4a41f453bedfd5e9cd040bad509d9da49feb3e2c | 提交 4a41f453bedf pingpong 阈值 3(5.1) | 一类 |
| `K-47-commit-delack-max-us-sockopt.txt` | https://github.com/torvalds/linux/commit/9552f90835ef3552d0af327e48dc360717777d62 | 提交 9552f90835ef TCP_DELACK_MAX_US(6.15) | 一类 |
| `K-48-v70-nagle-autocork-code.txt` | https://github.com/torvalds/linux/blob/v7.0/net/ipv4/tcp_output.c | Linux v7.0：tcp_release_cb、Minshall/Nagle 检查、autocork 和 tcp_push | 一类 |
| `K-49-v2341pre2-quickack-pingpong.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.41.tar.gz#net/ipv4/tcp_input.c | Linux 2.3.41pre2：quickack、pingpong、tcp_event_data_recv；linux-old 提交 2ed9217d5 | 一类 |
| `K-50-v2341pre2-pingpong-enter.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.41.tar.gz#net/ipv4/tcp_output.c | Linux 2.3.41pre2：tcp_event_data_sent(进入 pingpong) | 一类 |
| `K-51-v099-partial-flush.txt` | https://cdn.kernel.org/pub/linux/kernel/Historic/v0.99/linux-0.99.tar.gz#net/tcp/tcp.c | Linux 0.99：tcp_write 结尾和 tcp_ack 里发半成品包 | 一类 |
| `K-52-v70-recvmsg-cleanup-call.txt` | https://github.com/torvalds/linux/blob/v7.0/net/ipv4/tcp.c | Linux v7.0：tcp_recvmsg 和 tcp_recvmsg_locked 里调 tcp_cleanup_rbuf 的位置 | 一类 |
| `K-53-v70-tcp-event-data-recv.txt` | https://github.com/torvalds/linux/blob/v7.0/net/ipv4/tcp_input.c#tcp_event_data_recv | Linux v7.0：tcp_event_data_recv(ato 估计) | 一类 |
| `K-54-tag-dates.txt` | https://github.com/torvalds/linux/tags | 版本标签日期，和提交首次进入的版本(本地 linux-git 的输出) | 一类 |
| `K-55-cleanup-rbuf-early.txt` | https://cdn.kernel.org/pub/linux/kernel/Historic/v0.99/linux-0.99.10.tar.gz#net/inet/tcp.c | Linux 0.99.10 和 1.3.87 的 cleanup_rbuf | 一类 |
| `K-56-ack-snd-check-2613-30-40.txt` | https://github.com/torvalds/linux/blob/v4.0/net/ipv4/tcp_input.c | Linux 2.6.13、3.0、4.0 的 __tcp_ack_snd_check 片段 | 一类 |
| `K-57-v70-sysctl-grep.txt` | https://github.com/torvalds/linux/blob/v7.0/net/ipv4/sysctl_net_ipv4.c | Linux v7.0 sysctl、uapi tcp.h、ip-sysctl 文档里相关项的 grep | 一类 |
| `K-58-v2341pre2-tcp-input-header.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.41.tar.gz#net/ipv4/tcp_input.c | Linux 2.3.41pre2 tcp_input.c 文件头(作者和改动记录) | 一类 |

