# 零件 G：重发的两条路，和超时前的试探性重发（调研记录）

说明：0.98 到 0.99.15 的日期取自提交标题里写的日期（G-73 第 5 到 13 行）。版本号后的日期，1.x 到 2.x 的用 kernel.org 压缩包目录页上的日期（存档 G-66、G-67、G-68、G-69、G-70、G-71），2.6 以后用标签日期（G-72）。`linux-old` 里的提交日期是导入时填的，不用。本地检索 `-S` 的结果（某个名字最早出现在哪一版）不是引文，只写在正文里当线索，凭据另外给。

## 1 时间表

| 时间 | 内核版本 | 谁 | 改了什么 | 凭据(存档文件名 + 行号) |
|---|---|---|---|---|
| 1981-09 | 无 | RFC 793 | 示例公式 RTO = min[UBOUND, max[LBOUND, BETA*SRTT]]，上限 1 分钟、下限 1 秒只是"例如" | G-10 第 2633 到 2636 行 |
| 1987 | 无 | Karn 和 Partridge | 重发过的包不拿来量往返时间；重发后的退避时间留给下一个包 | G-14 第 20 行、第 208 到 210 行 |
| 1988 年 8 月 | 无 | Jacobson | 平均值加偏差；这一版论文是 1988 年 11 月的修订稿 | G-02 第 12 行、第 36 行、第 1193 行 |
| 约 1988 | 4.3BSD Tahoe | 伯克利 | `tcprexmtthresh = 3`；最小 RTO 1 秒，最大 64 秒 | G-17 第 50 行；G-18 第 88、89 行 |
| 1990-04-30 | 无 | Jacobson | 邮件讲清楚"收到 3 到 4 个重复确认就重发，不再慢启动" | G-11 第 725 到 730 行、第 778 到 790 行 |
| 1992-09-29 | 0.98 | Ross Biro（提交说明写"net-1"） | Linux 第一份 TCP：`TCP_RETR1` 7、`TCP_RETR2` 10；往返时间用简单平均；超时就把 rtt 乘 2 | G-74 第 8 行；G-21 第 12 到 17 行；G-78 第 14 到 15 行；G-22 第 56 到 58 行 |
| 1992-12-21 | 0.99.1 | 没查到 | `TCP_RETR1` 10、`TCP_RETR2` 25，注释"至少 90 分钟" | G-23 第 11 到 16 行 |
| 1993-06-07 | 0.99.10 | 文件头署名 Biro、van Kempen | `TCP_RETR1` 7、`TCP_RETR2` 15，注释仍写"至少 90 分钟"。15 从这一版起到今天没变 | G-24 第 37 到 45 行 |
| 1993-07-17 | 0.99.11 | 没查到 | 第一次出现 `mdev`（平均偏差）；不拿重发后的包量时间；下限 0.1 秒、上限 2 分钟 | G-25 第 24 到 42 行 |
| 1993-11 到 1994-02 | 0.99.14x（kernel.org 上有的是 0.99.15） | 没查到 | 重发时间翻倍、封顶 120 秒；注释引 Jacobson、Karn、NetBSD | G-26 第 12 到 28 行 |
| 1994 年 5 月（导入）；kernel.org 上第一个有的是 1.1.23，1994-06-27 | 1.1.20 | 没查到 | RTO 最小值 20 个时钟节拍（0.2 秒），理由"BSD 对端的延迟确认" | G-27 第 19 到 22 行；G-66 第 10 行 |
| 1995-06-12 | 1.3.0 | `net/Changes` 文件，没有署名 | 把"快速重发"列为待做项：看到约 3 个相同的确认就重发 | G-28 第 6 行、第 16 到 21 行；G-67 第 19 行 |
| 1996-02-11 | 1.3.62 | 没查到 | 下限从 20 节拍改写成 `HZ/5` | G-36 第 15 到 20 行；G-67 第 80 行 |
| 1996-04-12 | 1.3.87 | 没查到 | Linux 第一次有快速重发的代码，`MAX_DUP_ACKS` 2 | G-29 第 19 行；G-30 第 13 行；G-64 第 13 到 17 行；G-67 第 105 行 |
| 1996-04-16 | 1.3.90 | 没查到 | 快速恢复：把 `cong_window` 设成 `ssthresh+MAX_DUP_ACKS+1`，注释引 draft-stevens-tcpca-spec-01 | G-65 第 11 到 24 行；G-67 第 108 行 |
| 1996-11-09 | 2.1.8 | 文件头署名 Pedro Roque、"Eric"、Eric Schenk | 重复确认的数写成 3；按 draft 的三步写；加了"Floyd 的快速重发战争"那一条 | G-31 第 7 行、第 21 行、第 33 到 38 行；G-63 第 35、43、48 行；G-68 第 13 行 |
| 1997-04-23 | 2.1.36 | 没查到 | SACK 选项会解析，但 `sysctl_tcp_sack` 默认是 0，所以实际不协商 | G-79 第 14 到 17 行；G-44 第 16 行；G-68 第 41 行 |
| 1997-06-16 | 2.1.43 | 没查到 | `tcp_retries1`、`tcp_retries2` 两个 sysctl 第一次出现 | G-32 第 13、14 行；G-33 第 14、40 行；G-68 第 48 行 |
| 1998-03-26 | 2.1.91 | 没查到 | SACK 真的用在重发队列上（`tcp_sacktag_write_queue`），默认开 | G-42 第 9、10 行；G-43 第 10 行；G-68 第 96 行 |
| 1999-01-28 | 2.2.1 | 注释署名 erics（Eric Schenk） | `tcp_bound_rto`：下限 `HZ/5`、上限 `120*HZ`，并写了理由和一条 FIXME | G-34 第 55 到 63 行；G-71 第 6 行 |
| 2000-01-28 | 2.3.41 | 没查到 | `TCP_RTO_MAX`、`TCP_RTO_MIN` 两个名字出现；`TCP_RETR1` 从 7 改成 3 | G-41 第 10 到 21 行、第 50、51 行；G-69 第 46 行 |
| 2000-08-24 | 2.4.0-test7 | 没查到署名 | 重发和乱序逻辑整体换新：Open / Disorder / CWR / Recovery / Loss 状态机、`TCP_FASTRETRANS_THRESH` 3、文档写 `tcp_retries2` | G-35 第 21 行；G-37 第 12 到 23 行；G-39 第 15 行；G-40 第 16 到 19 行；G-70 第 15 行 |
| 2002-10-09 | 2.5.43 | Pasi Sarolahti | 加 F-RTO，并在同一天改成默认关 | G-45 第 13 到 19 行；G-77 第 11 行；G-72 末行 |
| 2007-08-30 | 2.6.23 | David S. Miller | 最小 RTO 可以按路由单独设 | G-57 第 11 到 15 行 |
| 2010-08-27 | 2.6.37 | Jerry Chu | 加 `TCP_USER_TIMEOUT`，让程序自己定多久放弃 | G-56 第 13 行、第 23 到 26 行 |
| 2012-05-02 | 3.5 | Yuchung Cheng | 加 Early Retransmit（RFC 5827） | G-46 第 14 到 21 行 |
| 2013-03-11 | 3.10 | Nandita Dukkipati | 加 TLP | G-47 第 17 到 42 行 |
| 2013-03-20 | 3.10 | Yuchung Cheng | 按 RFC 5682 重写 F-RTO | G-55 第 11 到 25 行 |
| 2015-10-16 | 4.4 | Yuchung Cheng | 加 RACK | G-49 第 15 到 32 行；G-50 第 18 到 22 行 |
| 2017-01-12 | 4.11 | Yuchung Cheng | RACK 也负责触发恢复；Early Retransmit 被删；FACK 默认关 | G-80 第 15 到 22 行；G-53 第 13 到 17 行；G-51 第 13 到 29 行 |
| 2017-07-19 | 4.14 | Yuchung Cheng | TLP 的定时长度公式改了 | G-48 第 14 到 18 行 |
| 2017-10-05 | 4.15 | Eric Dumazet | 重发队列改成红黑树 | G-54 第 13 到 31 行 |
| 2017-11-08 | 4.15 | Yuchung Cheng | 删掉 FACK | G-52 第 11、15 行 |
| 2024-06-03 | 6.11 | Kevin Yang | 加 `tcp_rto_min_us`，最小 RTO 的 200 毫秒成了默认值 | G-58 第 11 到 19 行；G-76 第 15 到 20 行 |
| 2025-02-07 | 6.15 | Eric Dumazet | 加 `tcp_rto_max_ms`，最大 RTO 的 120 秒成了默认值 | G-59 第 11 到 22 行；G-76 第 26 到 31 行 |

## 2 五个问题

### 2.1 原来是什么样

先说结论：Linux 第一版 TCP 只有超时重发这一条路。往返时间的估计和重发次数的上限都是 Ross Biro 的 net-1 代码里的简单做法，快速重发、SACK、试探性重发都是后来一个一个加的。

**(a) 别处在 Linux 之前怎么做。** RFC 793 只给了一个"举例"的算法：把往返时间平滑一下，乘一个系数，夹在上下限之间。

> where UBOUND is an upper bound on the timeout (e.g., 1 minute), LBOUND is a lower bound on the timeout (e.g., 1 second),

意思是：上限（例如 1 分钟）和下限（例如 1 秒）只是举例，不是规定。

来源：RFC 793，Transmission Control Protocol，1981-09，https://www.rfc-editor.org/rfc/rfc793.txt。一类。存档 `G-10-rfc793.txt` 第 2635 到 2636 行。

Jacobson 1988 年的论文说，旧办法把超时定成平均往返时间的固定倍数，建议的倍数是 2，只能撑到 30% 的负载。

> The parameter β accounts for RTT variation (see [5], section 5). The suggested β = 2 can adapt to loads of at most 30%.

意思是：系数 β 是用来吸收往返时间的波动的。建议值 2 只能适应不超过 30% 的负载。

来源：Van Jacobson，Congestion Avoidance and Control，1988 年 8 月在 SIGCOMM 宣读，网上的是 1988 年 11 月的修订稿，https://ee.lbl.gov/papers/congavoid.pdf。一类。存档 `G-02-jacobson-1988.txt` 第 471 到 472 行。

他的办法是再估一个平均偏差，把 RTO 定成平均值加 4 倍偏差。

> Using a gain of .25 on the deviation and computing the retransmit timer, rto, as a + 4v, the final timer code looks like:

意思是：偏差的更新权重取 0.25，RTO 取平均值加 4 倍偏差，最后的代码如下。

来源：Jacobson，Congestion Avoidance and Control，附录 A，1988，https://ee.lbl.gov/papers/congavoid.pdf。一类。存档 `G-02-jacobson-1988.txt` 第 1193 到 1194 行。

同一篇的脚注说明，这个"4 倍"是后来改的，最早在 SIGCOMM 上讲的是 2 倍。

> The original SIGCOMM ’88 version of this paper suggested calculating rto as R + 2V rather than R + 4V . Since that time we have had much more experience with low speed SLIP links and observed spurious retransmissions during connection startup.

意思是：SIGCOMM 1988 的原版建议 R 加 2V，不是 R 加 4V。后来在低速 SLIP 链路上有了更多经验，连接刚开始时看到了不必要的重发。

来源：Jacobson，Congestion Avoidance and Control，脚注 21，https://ee.lbl.gov/papers/congavoid.pdf。一类。存档 `G-02-jacobson-1988.txt` 第 1285 到 1287 行。

Karn 和 Partridge 解决的是"重发之后收到的确认，说不清是回应哪一次发送"。他们的规则：

> When an acknowledgement arrives for a packet that has been sent more than once (i.e., retransmitted at least once), ignore any round-trip measurement based on this packet,

意思是：包发过不止一次，它的确认到了，就不用这个包量出来的往返时间。

来源：Phil Karn、Craig Partridge，Improving Round-Trip Time Estimates in Reliable Transport Protocols，SIGCOMM 1987（网上的是 1995 年 CCR 重刊），http://ccr.sigcomm.org/archive/1995/jan95/ccr-9501-partridge87.pdf。一类。存档 `G-14-karn-partridge-1987.txt` 第 208 到 209 行。

4.3BSD 的数：重发门槛 3 个重复确认；最小 RTO 1 秒，最大 64 秒。

> #define TCPTV_REXMTMAX ( 64*PR_SLOWHZ) /* max allowable REXMT value */

意思是：伯克利 4.3BSD Tahoe 里，重发时间的上限是 64 个"慢时钟"单位。

来源：4.3BSD Tahoe，`usr/src/sys/netinet/tcp_timer.h`，https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_3_Tahoe/usr/src/sys/netinet/tcp_timer.h。一类。存档 `G-18-bsd43tahoe-tcp-timer-h.txt` 第 89 行。

> down PR_SLOWHZ times a second.

意思是：这些定时器每秒走 `PR_SLOWHZ` 次。

来源：4.3BSD Tahoe，`usr/src/sys/netinet/tcp_timer.h`。一类。存档 `G-18-bsd43tahoe-tcp-timer-h.txt` 第 26 行。

（`PR_SLOWHZ` 的具体值在别的头文件里，这次没查，所以"64 个单位 = 64 秒"这一步没有凭据；Linux 的注释说 NetBSD "clamps at 1 to 64 sec"，见 2.3 的 0.99.15 那条。）

**(b) Linux 0.98 的样子。** 提交说明说这是 Ross Biro 的 "net-1" 代码。

> Real networking (TCP) merged! This is the now-called "net-1" code by Ross Biro. Boy, was it ugly, but it made for a big jump from not having any at all.

意思是：真正的网络（TCP）并进来了。这就是现在叫 "net-1" 的 Ross Biro 的代码，很难看，但从完全没有变成有，是一大步。

来源：Linus Torvalds，Linux-0.98 提交说明，1992-09-29，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=49a5ead6f581d947f74bb0acab00edd2184f84a6。一类。存档 `G-74-v098-commit-message.txt` 第 8 到 10 行。

它的往返时间估计是每个确认取一半：

> sk->rtt += ((jiffies - oskb->when) - sk->rtt)/2;

意思是：新的往返时间 = 旧值加上（这次量到的减旧值）的一半。

来源：Linux 0.98，`net/tcp/tcp.c`，1992-09-29。一类。存档 `G-78-v098-rtt-estimate.txt` 第 14 行。

超时处理：

> /* exponential fall back. */

意思是：注释写的是"指数退避"，下面一行把 `sk->rtt` 乘 2。

来源：Linux 0.98，`net/tcp/timer.c`，1992-09-29。一类。存档 `G-22-v098-timer-retransmit.txt` 第 56 行。

没有重复确认触发的重发，没有 SACK。0.98 的重发次数上限：

> #define TCP_RETR2 10 /* this should take between 3 and ten minutes ( 1024 * rtt). */

意思是：10 次重发，注释说应该要 3 到 10 分钟（1024 倍往返时间）。

来源：Linux 0.98，`net/tcp/tcp.h`，1992-09-29。一类。存档 `G-21-v098-tcp-h-retr.txt` 第 16 到 17 行。

### 2.2 出了什么事

先说结论：三件事逼着改。一是 RTO 太短会把只是慢的包当成丢了（对端 BSD 延迟确认）；二是整窗数据里丢一个包就要等整个超时，太慢；三是一次丢好几个包时，累计确认一次只能说一个洞。

**RTO 太短：BSD 的延迟确认。** 1994 年 5 月导入的 1.1.20 里，Linux 给 RTO 加了 0.2 秒的下限，原因写在注释里。

> if (sk->rto < 20) /* Was 1*HZ, then 1 - turns out we must allow about .2 of a second because of BSD delayed acks - on a 100Mb/sec link .2 of a second is going to need huge windows (SIGH) */

意思是：下限原来是 1 秒，后来是 1 个节拍；结果发现因为 BSD 的延迟确认必须留出大约 0.2 秒，而在 100Mb/秒的链路上 0.2 秒要很大的窗口才填得满（叹气）。

来源：Linux 1.1.x，`net/inet/tcp.c`，作者没查到；这段在本地仓库里最早出现在 1.1.20，kernel.org 上有的最早的包是 1.1.23（1994-06-27），存档取自 1.1.23。一类。存档 `G-27-v1123-rto-min-20.txt` 第 19 到 21 行。

后来 Eric Schenk 在 2.2 里把理由和疑问写得更清楚：

> We need the HZ/5 lower bound to behave correctly against BSD stacks with a fixed delayed ack.

意思是：需要 `HZ/5` 这个下限，才能和用固定延迟确认的 BSD 协议栈正常配合。

来源：Linux 2.2.1，`net/ipv4/tcp_input.c` 里 `tcp_bound_rto` 前的注释，署名 erics，1999-01-28，https://cdn.kernel.org/pub/linux/kernel/v2.2/linux-2.2.1.tar.gz。一类。存档 `G-34-v221-rto-bound-erics.txt` 第 56 到 58 行。

上限的理由，同一段注释：

> 120*HZ is the upper bound on packet lifetime in the internet.

意思是：120 秒是包在互联网里能活的最长时间。

来源：同上。一类。存档 `G-34-v221-rto-bound-erics.txt` 第 55 到 56 行。

注释最后留了一个没解决的问题：

> FIXME: It's not entirely clear this lower bound is the best way to avoid the problem. Is it possible to drop the lower bound and still avoid trouble with BSD stacks?

意思是：不完全清楚这个下限是不是避免这个问题的最好办法；能不能去掉下限，同时不和 BSD 协议栈出问题？

来源：同上。一类。存档 `G-34-v221-rto-bound-erics.txt` 第 59 到 61 行。

2002 年 Sarolahti 和 Kuznetsov 说，标准算法是为粗时钟设计的，Linux 的时钟是 10 毫秒，又每个包都取样，所以和标准不一样：

> Linux TCP has a retransmission timer granularity of

意思是：Linux 的重发定时器精度是（下一行：10 毫秒，并且每个包都取一次往返时间样本）。

来源：Pasi Sarolahti、Alexey Kuznetsov，Congestion Control in Linux TCP，USENIX FREENIX 2002，https://www.usenix.org/legacy/publications/library/proceedings/usenix02/tech/freenix/full_papers/sarolahti/sarolahti.pdf。一类。存档 `G-13-sarolahti-kuznetsov-2002.txt` 第 398 行（两栏排版，下一行接着的是"10 ms and the sender takes a round-trip time sample"）。

RFC 6298 把最小值定成 1 秒，Linux 一直不照办：

> (2.4) Whenever RTO is computed, if it is less than 1 second, then the RTO SHOULD be rounded up to 1 second.

意思是：只要算出来的 RTO 小于 1 秒，应该向上取整到 1 秒。

来源：Paxson、Allman、Chu、Sargent，RFC 6298，2011-06，https://www.rfc-editor.org/rfc/rfc6298.txt。一类。存档 `G-01-rfc6298.txt` 第 161 到 162 行。

**整窗里丢一个包，等超时太慢。** 1990 年 Jacobson 的邮件把重复确认当作丢包的信号，并说明为什么阈值取 3：

> threshhold of 3 packets and an LBL-MIT bandwidth-delay of around 24KB or 16 packets (assuming 1500 byte MTUs), the pipe is 75% full when fast-retransmit detects a loss

意思是：阈值取 3 个包，LBL 到 MIT 的带宽时延积约 24KB 即 16 个包（按 1500 字节算），快速重发发现丢包时，管子是 75% 满的。

来源：Van Jacobson，modified TCP congestion avoidance algorithm，发给 end2end-interest 的邮件，1990-04-30，https://ee.lbl.gov/tcp.html。一类。存档 `G-11-jacobson-ee-lbl-tcp-emails.txt` 第 786 到 788 行。

RFC 2001 给的是"为什么等 3 个而不是 1 个"：

> Since TCP does not know whether a duplicate ACK is caused by a lost segment or just a reordering of segments, it waits for a small number of duplicate ACKs to be received.

意思是：TCP 分不清重复确认是丢包还是乱序造成的，所以先等几个。

来源：W. Stevens，RFC 2001，1997-01，https://www.rfc-editor.org/rfc/rfc2001.txt。一类。存档 `G-09-rfc2001.txt` 第 196 到 198 行。

> If three or more duplicate ACKs are received in a row, it is a strong indication that a segment has been lost.

意思是：连续收到 3 个或更多重复确认，就很有可能是丢包了。

来源：同上。一类。存档 `G-09-rfc2001.txt` 第 201 到 203 行。

**一次丢好几个，累计确认说不清。** RFC 2018 的摘要：

> TCP may experience poor performance when multiple packets are lost from one window of data.

意思是：一窗数据里丢了多个包时，TCP 的表现会很差。

来源：Mathis、Mahdavi、Floyd、Romanow，RFC 2018，1996-10，https://www.rfc-editor.org/rfc/rfc2018.txt。一类。存档 `G-05-rfc2018.txt` 第 33 到 34 行。

**最后一个包丢了：重复确认触发不了。** 这是 Google 那批人做 TLP 的原因。RFC 8985 里描述的场景：

> Fast recovery would be preferable in such scenarios; TLP is designed to trigger the feedback RACK needed to enable that.

意思是：这种情况下更好的是走快速恢复；TLP 就是为了触发 RACK 需要的那个反馈而设计的。

来源：Cheng、Cardwell、Dukkipati、Jha，RFC 8985，2021-02，https://www.rfc-editor.org/rfc/rfc8985.txt。一类。存档 `G-06-rfc8985.txt` 第 269 到 270 行。

TLP 的提交说明给出了 Google 自己的测量：

> It is most effective for short Web trasactions, where it reduced RTOs by 15% and improved HTTP response time (average by 6%, 99th percentile by 10%).

意思是：对短的网页事务最有效，RTO 减少 15%，HTTP 响应时间平均快 6%，第 99 百分位快 10%。

来源：Nandita Dukkipati，tcp: Tail loss probe (TLP)，提交说明，2013-03-11，https://github.com/torvalds/linux/commit/6ba8a3b19e764b6a65e4030ab0999be50c291e6c。一类。存档 `G-47-git-tlp-2013.txt` 第 69 到 70 行。

**RTO 并非真丢：F-RTO。** 提交说明里的动机：

> Motivation for this modification is that especially on some wireless network technologies there are delay spikes that trigger RTO even though no packets are lost.

意思是：这个改动的动机是，尤其在一些无线网络上，延迟突然变大会触发 RTO，但其实没有包丢。

来源：Pasi Sarolahti，[TCP]: Add F-RTO support，2002-10-09，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=074d9880da。一类。存档 `G-45-bk-frto-sarolahti-2002.txt` 第 13 到 15 行。

**队列太长：红黑树。**

> Using a linear list to store all skbs in write queue has been okay for quite a while : O(N) is not too bad when N < 500.

意思是：把所有包放在一条链表里，在包数少于 500 时还行，一次扫描 O(N) 不太坏。

来源：Eric Dumazet，tcp: implement rb-tree based retransmit queue，2017-10-05，https://github.com/torvalds/linux/commit/75c119afe14f。一类。存档 `G-54-git-rbtree-rtx-2017.txt` 第 13 到 14 行。

> 40 ns per cache line miss means a full scan can use 4 ms, blowing away CPU caches.

意思是：每次缓存未命中 40 纳秒，扫一遍整个队列可能要 4 毫秒，还会把 CPU 缓存冲掉。

来源：同上。一类。存档 `G-54-git-rbtree-rtx-2017.txt` 第 19 到 20 行。

### 2.3 谁、在哪一版、怎么改的

先说结论：本地能查到作者的只有 2002 年以后的提交；2002 年以前的重发代码（RTO 估计、快速重发、SACK、状态机）在 `linux-old` 里没有作者，只能靠文件头和注释里的署名。

**1. 超时重发的算法（1993 到 2000）。**

0.99.11（1993-07-17）第一次出现平均偏差 `mdev`，并且不拿重发后的包量时间（这是 Karn 的规则；注释写的是 "Ignore the ones right after a retransmit"）。

> Estimate the RTT. Ignore the ones right after a retransmit.

意思是：估计往返时间；紧跟在重发之后的那些不算。

来源：Linux 0.99.11，`net/inet/tcp.c`，1993-07-17，https://cdn.kernel.org/pub/linux/kernel/Historic/v0.99/linux-0.99.11.tar.gz。一类。存档 `G-25-v09911-rtt-estimate.txt` 第 24 行。

> no point retransmitting faster than .1 sec

意思是：重发间隔没必要小于 0.1 秒。

来源：同上。一类。存档 `G-25-v09911-rtt-estimate.txt` 第 39 行。

> 2 minutes is max legal rtt for Internet

意思是：2 分钟是互联网上合法的最大往返时间。

来源：同上。一类。存档 `G-25-v09911-rtt-estimate.txt` 第 40 行。

（这里写的单位是 1/100 秒：`sk->rtt < 10` 是 0.1 秒，`12000` 是 120 秒。这是 120 秒这个数在 Linux 里最早的样子，我能查到的最早一处。谁写的没查到：文件头署名 Biro、van Kempen、Evans、Minyard，没有哪一条对应这段。）

0.99.14x 之后（kernel.org 上有的是 0.99.15，1994-02-02）：每次重发把 RTO 翻倍，封顶 120 秒，注释把理由讲了：

> Note that 120 sec is defined in the protocol as the maximum possible RTT. I guess we'll have to use something other than TCP to talk to the University of Mars.

意思是：注意协议里把 120 秒定为最大可能的往返时间。看来要和火星大学通信得用 TCP 之外的东西了。

来源：Linux 0.99.15，`net/inet/ip.c`，https://cdn.kernel.org/pub/linux/kernel/Historic/v0.99/linux-0.99.15.tar.gz。一类。存档 `G-26-v09915-ip-retransmit-backoff.txt` 第 19 到 22 行。

同一段注释里提到别人的做法：

> Jacobson (SIGCOMM 88) suggests that doubling rto each time is the least we can get away with.

意思是：Jacobson（SIGCOMM 88）建议每次把 rto 翻倍是最起码要做的。

来源：同上。一类。存档 `G-26-v09915-ip-retransmit-backoff.txt` 第 15 到 16 行。

> netBSD doubles, but only goes up to *64, and clamps at 1 to 64 sec afterwards.

意思是：NetBSD 也翻倍，但只翻到 64 倍，之后固定在 1 到 64 秒之间。

来源：同上。一类。存档 `G-26-v09915-ip-retransmit-backoff.txt` 第 18 到 19 行。

1.1.20（1994-05）加下限 20 节拍（见 2.2）；1.3.62（1996-02-11）把 `20` 改成 `HZ/5`，同一段注释留着：

> if (sk->rto < HZ/5) /* Was 1*HZ, then 1 - turns out we must allow about .2 of a second because of BSD delayed acks

意思是：下限变成 `HZ/5`，注释没变。

来源：Linux 1.3.62，`net/ipv4/tcp_input.c`，1996-02-11，https://cdn.kernel.org/pub/linux/kernel/v1.3/linux-1.3.62.tar.gz。一类。存档 `G-36-v1362-rto-min-hz5.txt` 第 17 到 18 行。

2.1.36（1997-04-23）把这些拆成 `tcp_rtt_estimator`、`tcp_set_rto`、`tcp_bound_rto` 三个函数（本地检索：`tcp_bound_rto` 这个名字最早出现在 2.1.36，不是引文）。2.2.1（1999-01-28）的注释署名 erics，写明算法来源：

> The algorithm is from the SIGCOMM 88 piece by Van Jacobson.

意思是：这个算法出自 Jacobson 的 SIGCOMM 88 那篇。

来源：Linux 2.2.1，`net/ipv4/tcp_input.c`，https://cdn.kernel.org/pub/linux/kernel/v2.2/linux-2.2.1.tar.gz。一类。存档 `G-34-v221-rto-bound-erics.txt` 第 8 到 9 行。

> NOTE: the next three routines used to be one big routine. To save cycles in the RFC 1323 implementation it was better to break it up into three procedures. -- erics

意思是：接下来三个函数原来是一个大函数。为了在实现 RFC 1323 时省时间，拆成了三个。

来源：同上。一类。存档 `G-34-v221-rto-bound-erics.txt` 第 10 到 12 行。

2.3.41（2000-01-28）：下限和上限第一次有了名字 `TCP_RTO_MIN`、`TCP_RTO_MAX`（本地检索：这两个名字最早出现在导入的 2.3.41pre2，不是引文）。

> #define TCP_RTO_MAX (120*HZ)

意思是：上限定义成 120 秒。

来源：Linux 2.3.41，`include/net/tcp.h`，https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.41.tar.gz。一类。存档 `G-41-v2341-tcp-h-consts.txt` 第 50 行。

> #define TCP_RTO_MIN (HZ/5)

意思是：下限定义成 0.2 秒。

来源：同上。一类。存档 `G-41-v2341-tcp-h-consts.txt` 第 51 行。

后来的变化：2007 年 David S. Miller 让最小 RTO 可以按路由单独设，理由：

> Cell phone networks do link layer retransmissions and other things that cause unnecessary timeout retransmits. So allow the minimum RTO to be inflated per-route to deal with this.

意思是：手机网络在链路层自己重发，还有别的原因，会造成不必要的超时重发，所以允许按路由把最小 RTO 调大。

来源：David S. Miller，[TCP]: Allow minimum RTO to be configurable via routing metrics，2007-08-30（2.6.23），https://github.com/torvalds/linux/commit/05bb1fad1cde。一类。存档 `G-57-git-rto-min-route-2007.txt` 第 11 到 14 行。

2024 年（6.11）Kevin Yang 加了系统级开关；2025 年（6.15）Eric Dumazet 加了上限的开关：

> Adding a sysctl knob to allow user to specify a default rto_min at socket init time, other than using the hard coded 200ms default rto_min.

意思是：加一个 sysctl 开关，让用户在 socket 初始化时指定默认的 rto_min，不再用写死的 200 毫秒。

来源：Kevin Yang，tcp: add sysctl_tcp_rto_min_us，2024-06-03，https://github.com/torvalds/linux/commit/f086edef71be。一类。存档 `G-58-git-rto-min-us-sysctl-2024.txt` 第 12 到 15 行。

> Keep in mind that a decrease of tcp_rto_max_ms means shorter overall timeouts, unless tcp_retries2 sysctl is increased.

意思是：注意把 `tcp_rto_max_ms` 调小，总的超时时间就会变短，除非同时把 `tcp_retries2` 调大。

来源：Eric Dumazet，tcp: add tcp_rto_max_ms sysctl，2025-02-07，https://github.com/torvalds/linux/commit/1280c26228bd。一类。存档 `G-59-git-rto-max-ms-sysctl-2025.txt` 第 22 到 24 行。

**2. 重复确认触发重发和快速恢复（1995 到 2000）。**

BSD 4.3 Tahoe 的门槛是 3：

> int tcprexmtthresh = 3;

意思是：伯克利代码里重发门槛的变量，值是 3。

来源：4.3BSD Tahoe，`usr/src/sys/netinet/tcp_input.c`，https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_3_Tahoe/usr/src/sys/netinet/tcp_input.c。一类。存档 `G-17-bsd43tahoe-tcp-input.txt` 第 50 行。

Reno 版本加了"每收到一个多余的重复确认，窗口加一个段"（快速恢复）：

> tp->snd_cwnd += tp->t_maxseg;

意思是：4.3BSD Reno 在第 3 个以后的每个重复确认上，把拥塞窗口加一个段。

来源：4.3BSD Reno，`usr/src/sys/netinet/tcp_input.c`，https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_3_Reno/usr/src/sys/netinet/tcp_input.c。一类。存档 `G-19-bsd43reno-tcp-input.txt` 第 844 行。

Linux 1.3.0（1995-06-12）里，快速重发还只是 `net/Changes` 里 Alan Cox 的待做项：

> 'Fast Retransmit'. This is a TCP algorithm extension BSD uses. If you see about 3 acks in a row that are for the same 'old' value. You resend the frame following the ack.

意思是："快速重发"，是 BSD 用的 TCP 算法扩展。如果看到大约 3 个连续的、确认同一个旧值的确认，就把确认后面那个帧重发。

来源：Linux 1.3.0，`net/Changes`，https://cdn.kernel.org/pub/linux/kernel/v1.3/linux-1.3.0.tar.gz。一类。存档 `G-28-v130-changes-fast-retransmit.txt` 第 16 到 18 行。

（这个文件是不是 Alan Cox 写的：文件开头只写 "Ongoing things."，没有署名，我是从内容里提到"Merged in the Jorge Cwik fast checksum"这类条目和 Alan 常见的写法猜的，没有凭据，所以不能写成事实。正文里只写"net/Changes 里列为待做项"。）

代码第一次出现在 1.3.87（1996-04-12）。`MAX_DUP_ACKS` 是 2：

> #define MAX_DUP_ACKS 2

意思是：重复确认的门槛常量取 2。

来源：Linux 1.3.87，`include/net/tcp.h`，https://cdn.kernel.org/pub/linux/kernel/v1.3/linux-1.3.87.tar.gz。一类。存档 `G-30-v1387-max-dup-acks.txt` 第 13 行。

用的地方：

> if (++sk->rcv_ack_cnt == MAX_DUP_ACKS+1)

意思是：计数加 1 后等于 3 就触发快速重发。

来源：Linux 1.3.87，`net/ipv4/tcp_input.c`。一类。存档 `G-29-v1387-dupack-code.txt` 第 19 行。

（我对这一行的读法：计数在收到第一个确认时置成 1，见 1.3.90 的 `sk->rcv_ack_cnt = 1`，存档 `G-65-v1390-fast-recovery.txt` 第 41 行，所以等于 3 的时候收到的是第 2 个重复确认，也就是第 3 个相同的确认。和 BSD 的"第 3 个重复确认"差一个，和 Changes 里"about 3 acks in a row"的说法一致。这是我读代码的结论，不是别人的话。）

同一版里有一条注释，说明为什么要这样发确认：

> 4.3reno machines look for these kind of acks so they can do fast recovery. Three identical 'old' acks lets it know that one frame has been lost and should be resent.

意思是：4.3reno 的机器会找这种确认，好做快速恢复。三个相同的旧确认让它知道丢了一个帧，要重发。

来源：Linux 1.3.87，`net/ipv4/tcp_input.c`，https://cdn.kernel.org/pub/linux/kernel/v1.3/linux-1.3.87.tar.gz。一类。存档 `G-64-v1387-reno-ack-comment.txt` 第 13 到 16 行。

1.3.90（1996-04-16）加了快速恢复，并引了一份草案：

> See draft-stevens-tcpca-spec-01 for explanation of what we are doing here.

意思是：这里做的事的说明见 draft-stevens-tcpca-spec-01。

来源：Linux 1.3.90，`net/ipv4/tcp_input.c`，https://cdn.kernel.org/pub/linux/kernel/v1.3/linux-1.3.90.tar.gz。一类。存档 `G-65-v1390-fast-recovery.txt` 第 11 到 12 行。

2.1.8（1996-11-09）改成 `dup_acks == 3`，按草案的三步写注释：

> 1. When the third duplicate ack is received, set ssthresh to one half the current congestion window, but no less than two segments. Retransmit the missing segment.

意思是：收到第三个重复确认时，把 ssthresh 设成当前窗口的一半，但不少于 2 个段；重发缺的那一段。

来源：Linux 2.1.8，`net/ipv4/tcp_input.c`，https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.8.tar.gz。一类。存档 `G-31-v218-fast-retrans.txt` 第 33 到 36 行。

同一函数还把"Floyd 的快速重发战争"的防范写进了"什么算重复确认"：

> (5) [From Floyds paper on fast retransmit wars]

意思是：第 5 条判断来自 Floyd 论文里讲的"快速重发战争"。

来源：同上。一类。存档 `G-31-v218-fast-retrans.txt` 第 21 行。

2.1.8 的文件头把功劳署给了几个人：

> Pedro Roque : Fast Retransmit/Recovery.

意思是：Pedro Roque：快速重发/快速恢复。

来源：Linux 2.1.8，`net/ipv4/tcp_input.c` 文件头，https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.8.tar.gz。一类。存档 `G-63-v218-tcp-input-header.txt` 第 35 行。

> Eric : Fast Retransmit.

意思是：Eric：快速重发。

来源：同上。一类。存档 `G-63-v218-tcp-input-header.txt` 第 43 行。

（这个 "Eric" 是不是 Eric Schenk，文件里没写，没查到。）

**3. SACK 和 Linux 自己的状态机（1997 到 2000）。**

RFC 2018（1996-10）。Linux 2.1.36（1997-04-23）有 SACK 的选项解析，但要开关打开才认：

> if (sysctl_tcp_sack) tp->sack_ok = 1;

意思是：收到 SYN 里的 SACK 许可选项时，只有 `sysctl_tcp_sack` 不为 0 才记下"对方能用 SACK"。

来源：Linux 2.1.36，`net/ipv4/tcp_input.c`，https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.36.tar.gz。一类。存档 `G-79-v2136-sack-option-parse.txt` 第 16 到 17 行。

而这个开关默认是 0：

> int sysctl_tcp_sack = 0;

意思是：SACK 的开关，值是 0。

来源：Linux 2.1.36，`net/ipv4/tcp_input.c`，https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.36.tar.gz。一类。存档 `G-44-v2136-sysctl-sack-zero.txt` 第 16 行。

2.1.91（1998-03-26）里 SACK 真的用在重发队列上，并且默认开：

> This tags the retransmission queue when SACKs arrive.

意思是：收到 SACK 时，给重发队列上的包打标记。

来源：Linux 2.1.91，`net/ipv4/tcp_input.c`，https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.91.tar.gz。一类。存档 `G-42-v2191-sacktag.txt` 第 9 行。

> int sysctl_tcp_sack = 1;

意思是：开关值变成 1。

来源：同上。一类。存档 `G-43-v2191-sysctl-sack-default.txt` 第 10 行。

本地检索：`tcp_sacktag_write_queue` 和 `tcp_xmit_retransmit_queue` 这两个名字都最早出现在导入的 2.1.91pre1（不是引文）。作者没查到：提交里没有署名，文件头也没有对应的 SACK 条目。能查到的只有 David S. Miller 在 1998-03-29（2.1.91 发布后三天）给这段代码发的修正补丁（存档 `G-20-lkml-9803-sack-bug.txt` 第 9 行日期、第 14 到 24 行补丁），这只能说明他在改，不能说明他写的。

FACK：本地检索 `fackets_out` 最早出现在导入的 2.1.92pre2（1998-03；不是引文）。2.4.0-test7 的注释把它和 NewReno 并列：

> FACK: It is the simplest heuristics. As soon as we decided that something is lost, we decide that _all_ not SACKed packets until the most forward SACK are lost.

意思是：FACK 是最简单的估计办法：一旦认定有包丢了，就认定最靠前的那个 SACK 之前所有没被 SACK 的包都丢了。

来源：Linux 2.4.0-test7，`net/ipv4/tcp_input.c`，2000-08-24，https://cdn.kernel.org/pub/linux/kernel/v2.4/old-test-kernels/linux-2.4.0-test7.tar.gz。一类。存档 `G-37-test7-state-machine-comment.txt` 第 62 到 64 行。

Linux 自己的那五个状态，由同一段注释定义：

> "Disorder" In all the respects it is "Open", but requires a bit more attention.

意思是：Disorder：各方面都和 Open 一样，只是要多留意一点。

来源：同上。一类。存档 `G-37-test7-state-machine-comment.txt` 第 16 到 17 行。

> "Recovery" CWND was reduced, we are fast-retransmitting.

意思是：Recovery：窗口已经减小，正在快速重发。

来源：同上。一类。存档 `G-37-test7-state-machine-comment.txt` 第 22 行。

> "Loss" CWND was reduced due to RTO timeout or SACK reneging.

意思是：Loss：因为 RTO 超时或接收方反悔 SACK，窗口已经减小。

来源：同上。一类。存档 `G-37-test7-state-machine-comment.txt` 第 23 行。

这套状态机第一次出现在 2.4.0-test7pre1（本地检索 `tcp_fastretrans_alert`、`TCP_CA_Disorder` 最早都在这一版，不是引文）。Linus 的版本说明里是这样写的：

> - networking updates - TCP retransmission and ordering logic

意思是：网络更新：TCP 的重发和排序逻辑。

来源：Linus Torvalds，Linux 2.4.0-test7pre1 版本说明，约 2000-08-09（本地提交日期，kernel.org 上没有 pre 包，日期没有第二个凭据），https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=（linux-old 里该版的提交号，公开仓库的对应关系未核）。一类。存档 `G-35-test7pre1-commit-msg.txt` 第 21 行。

谁设计的：没查到署名。文件头（存档 `G-38-test7-tcp-input-header.txt`）列的 Changes 里没有这一项；Sarolahti 和 Kuznetsov 2002 年的论文把它当作 "Linux TCP congestion control engine" 来讲，但论文没有说谁写了代码。线索里"Linux 自己的那套丢包状态是谁设计的"这一条，我只能写没查到。

**4. 试探性重发和相关（2010 到 2017）。**

Early Retransmit（RFC 5827，2010-04）进 Linux 是 3.5（2012-07-21），Yuchung Cheng 写：

> It reduces DUPACK threshold (dupthresh) if outstanding packets are less than 4 to recover losses by fast recovery instead of timeout.

意思是：未确认的包少于 4 个时，把重复确认的门槛调低，用快速恢复代替超时来补丢失的包。

来源：Yuchung Cheng，tcp: early retransmit，2012-05-02，https://github.com/torvalds/linux/commit/eed530b6c67624db3f2cf477bac7c4d005d8f7ba。一类。存档 `G-46-git-early-retransmit-2012.txt` 第 14 到 16 行。

TLP（3.10，2013-06-30；提交 2013-03-11）：

> TLP's goal is to reduce tail latency of short transactions.

意思是：TLP 的目标是缩短短事务的尾部延迟。

来源：Nandita Dukkipati，tcp: Tail loss probe (TLP)，2013-03-11，https://github.com/torvalds/linux/commit/6ba8a3b19e764b6a65e4030ab0999be50c291e6c。一类。存档 `G-47-git-tlp-2013.txt` 第 17 行。

> PTO stands for probe timeout. It is a timer event indicating that an ACK is overdue and triggers a loss probe packet.

意思是：PTO 是探测超时，一个表示确认迟到的定时事件，它触发一个探测包。

来源：同上。一类。存档 `G-47-git-tlp-2013.txt` 第 27 到 28 行。

> -> packets_out == 1: schedule PTO in max(2*RTT, 1.5*RTT + 200ms)

意思是：在外飞的包只有 1 个时，PTO 排在 2 倍往返时间和（1.5 倍往返时间加 200 毫秒）里较大的那个之后。

来源：同上。一类。存档 `G-47-git-tlp-2013.txt` 第 36 行。

条件：

> -> Connection is in Open state.

意思是：连接要在 Open 状态。

来源：同上。一类。存档 `G-47-git-tlp-2013.txt` 第 39 行。

> -> Connection is SACK enabled.

意思是：连接要开了 SACK。

来源：同上。一类。存档 `G-47-git-tlp-2013.txt` 第 43 行。

它和 Early Retransmit 共用一个开关：

> TLP is controlled by the same sysctl as ER, tcp_early_retrans sysctl.

意思是：TLP 由和 ER 同一个 sysctl（`tcp_early_retrans`）控制。

来源：同上。一类。存档 `G-47-git-tlp-2013.txt` 第 60 行。

F-RTO：2002 年 Sarolahti 第一次加（2.5.43），同一天改成默认关；2013 年 Yuchung Cheng 按 RFC 5682 重写（3.10）：

> The new implementation is functionally in parity with the old F-RTO implementation except the one case where it increases undo events

意思是：新实现和旧的 F-RTO 功能上相当，只有一种情况下撤销次数变多。

来源：Yuchung Cheng，tcp: implement RFC5682 F-RTO，2013-03-20，https://github.com/torvalds/linux/commit/e33099f96d99。一类。存档 `G-55-git-frto-rfc5682-2013.txt` 第 26 到 28 行。

RACK（4.4，2016-01-10；提交 2015-10-16）：

> RACK loss recovery uses the notion of time instead of packet sequence (FACK) or counts (dupthresh).

意思是：RACK 用"时间"来判断丢包，不用包的序号（FACK）或个数（重复确认门槛）。

来源：Yuchung Cheng，tcp: track the packet timings in RACK，2015-10-16，https://github.com/torvalds/linux/commit/659a8ad56f49。一类。存档 `G-49-git-rack-part1-2015.txt` 第 15 到 16 行。

它想解决的三个限制：

> 1) can't detect tail drops since it depends on limited transmit 2) is disabled upon reordering (assumes no reordering) 3) only enabled in fast recovery ut not timeout recovery

意思是：（旧办法）一，查不出尾部丢包，因为依赖 limited transmit；二，一旦有乱序就关掉；三，只在快速恢复里开，超时恢复里不开。

来源：同上。一类。存档 `G-49-git-rack-part1-2015.txt` 第 23 到 25 行。

乱序窗口的取值：

> The "reo_wnd" reordering window starts with 1msec for fast loss detection and changes to min-RTT/4 when reordering is observed.

意思是："reo_wnd" 乱序窗口开始是 1 毫秒，为的是快速发现丢包；一旦观察到乱序，改成最小往返时间的四分之一。

来源：Yuchung Cheng，tcp: use RACK to detect losses，2015-10-16，https://github.com/torvalds/linux/commit/4f41b1c58a32。一类。存档 `G-50-git-rack-part2-2015.txt` 第 21 到 22 行。

2017 年 1 月（4.11）RACK 能触发恢复，Early Retransmit 被删，FACK 默认关：

> This patch removes the support of RFC5827 early retransmit (i.e., fast recovery on small inflight with <3 dupacks) because it is subsumed by the new RACK loss detection.

意思是：这个补丁删掉 RFC 5827 的 early retransmit（小飞行量、不足 3 个重复确认时就进快速恢复），因为它已经被新的 RACK 丢包检测包含了。

来源：Yuchung Cheng，tcp: remove early retransmit，2017-01-12，https://github.com/torvalds/linux/commit/bec41a11dd3d。一类。存档 `G-53-git-er-remove-2017.txt` 第 13 到 15 行。

> This patch disables FACK by default as RACK is the successor of FACK (inspired by the insights behind FACK).

意思是：这个补丁默认关掉 FACK，因为 RACK 是 FACK 的后继（受 FACK 背后的想法启发）。

来源：Yuchung Cheng，tcp: disable fack by default，2017-01-12，https://github.com/torvalds/linux/commit/94bdc9785a11。一类。存档 `G-51-git-fack-disable-2017.txt` 第 13 到 14 行。

FACK 的缺点，作者自己的话：

> FACK is more aggressive than the IETF recommened recovery for SACK (RFC3517 A Conservative Selective Acknowledgment (SACK)-based Loss Recovery Algorithm for TCP), because a single SACK may trigger fast recovery. This obviously won't work well with reordering so FACK is dynamically disabled upon detecting reordering.

意思是：FACK 比 IETF 建议的 SACK 恢复更激进，因为一个 SACK 就能触发快速恢复。这显然不适合乱序，所以发现乱序时 FACK 会被动态关掉。

来源：同上。一类。存档 `G-51-git-fack-disable-2017.txt` 第 20 到 24 行。

2017-11-08（4.15，2018-01-28）FACK 整个删掉：

> FACK loss detection has been disabled by default and the successor RACK subsumed FACK and can handle reordering better. This patch removes FACK to simplify TCP loss recovery.

意思是：FACK 丢包检测已经默认关了，后继的 RACK 包含了 FACK，而且更能处理乱序。这个补丁删掉 FACK，让 TCP 的丢包恢复简单一些。

来源：Yuchung Cheng，tcp: retire FACK loss detection，2017-11-08，https://github.com/torvalds/linux/commit/713bafea9292。一类。存档 `G-52-git-fack-retire-2017.txt` 第 13 到 15 行。

TLP 的定时公式在 4.14（2017-07-19）改了：

> The previous formula uses 2*SRTT or 1.5*RTT + DelayACKMax if only one packet is in flight. It keeps a lower bound of 10 msec which is too large for short RTT connections (e.g. within a data-center). The new formula = 2*RTT + (inflight == 1 ? 200ms : 2ticks) which performs better for short and fast connections.

意思是：旧公式在只有一个包在飞时用 2 倍 SRTT 或 1.5 倍 RTT 加最大延迟确认时间，并且有 10 毫秒的下限，这对短往返时间的连接（比如数据中心里）太大。新公式是 2 倍 RTT 加（在飞包数为 1 时 200 毫秒，否则 2 个节拍），对短而快的连接更好。

来源：Yuchung Cheng，tcp: adjust tail loss probe timeout，2017-07-19，https://github.com/torvalds/linux/commit/bb4d991a28cc。一类。存档 `G-48-git-tlp-timeout-2017.txt` 第 14 到 18 行。

7.0 里的代码：

> timeout_us = tp->srtt_us >> 2;

意思是：`srtt_us` 里存的是 8 倍的平滑往返时间，右移 2 位就是 2 倍。

来源：Linux 7.0，`net/ipv4/tcp_output.c`，`tcp_schedule_loss_probe`，https://github.com/torvalds/linux/blob/v7.0/net/ipv4/tcp_output.c。一类。存档 `G-61-v70-schedule-loss-probe.txt` 第 39 行。

（"存 8 倍"这一句是我从 `>> 2` 和提交说明的"2*RTT"对出来的，这个文件里没有明说，不当引文。）

**5. 重发队列从链表到红黑树（2017）。** 4.15，Eric Dumazet，2017-10-05。理由和数字见 2.2。提交说明里把"以前为什么没做"写了：

> Using an rb-tree for retransmit queue has been avoided for years because it added complexity and overhead, but now is the time to be more resistant and say no to quadratic behavior.

意思是：重发队列用红黑树多年来一直没人做，因为复杂又有额外开销，但现在应该更能顶住，对平方级的行为说不。

来源：Eric Dumazet，tcp: implement rb-tree based retransmit queue，2017-10-05，https://github.com/torvalds/linux/commit/75c119afe14f。一类。存档 `G-54-git-rbtree-rtx-2017.txt` 第 29 到 31 行。

**6. `tcp_retries1` 和 `tcp_retries2`。**

0.98（1992-09-29）：7 和 10，见 2.1。0.99.1（1992-12-21）：

> #define TCP_RETR2 25 /* this should take at least 90 minutes to time out. */

意思是：25 次，注释写至少 90 分钟超时。

来源：Linux 0.99.1，`net/tcp/tcp.h`，https://cdn.kernel.org/pub/linux/kernel/Historic/v0.99/linux-0.99.1.tar.Z。一类。存档 `G-23-v0991-tcp-h-retr.txt` 第 15 到 16 行。

0.99.10（1993-06-07）改成 15，注释一字没动：

> #define TCP_RETR2 15 /* This should take at least 90 minutes to time out.

意思是：15 次，注释还是至少 90 分钟。

来源：Linux 0.99.10，`net/inet/tcp.h`（头部写 "Version: @(#)tcp.h 1.0.5 05/23/93"，作者 Ross Biro、Fred N. van Kempen），https://cdn.kernel.org/pub/linux/kernel/Historic/v0.99/linux-0.99.10.tar.z。一类。存档 `G-24-v09910-tcp-h-retr.txt` 第 43 到 46 行。

谁把 25 改成 15、为什么：没有找到理由，提交说明（Linus 的发布说明）里没有提。

RFC 1122 的原文（1989-10）：

> The value of R1 SHOULD correspond to at least 3 retransmissions, at the current RTO. The value of R2 SHOULD correspond to at least 100 seconds.

意思是：R1 应该至少对应 3 次重发（按当时的 RTO）。R2 应该至少对应 100 秒。

来源：R. Braden（编），RFC 1122，4.2.3.5，1989-10，https://www.rfc-editor.org/rfc/rfc1122.txt。一类。存档 `G-03-rfc1122.txt` 第 5918 到 5920 行。

2.1.43（1997-06-16）：这两个数第一次成了 sysctl（本地检索 `tcp_retries2` 最早出现在导入的 2.1.43pre1，不是引文；存档取 2.1.43）：

> int sysctl_tcp_retries1 = TCP_RETR1;

意思是：变量 `sysctl_tcp_retries1` 的初值是 `TCP_RETR1`。

来源：Linux 2.1.43，`net/ipv4/tcp_timer.c`，https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.43.tar.gz。一类。存档 `G-32-v2143-retries-sysctl-vars.txt` 第 13 行。

2.3.41（2000-01-28）：`TCP_RETR1` 从 7 改成 3，注释里写了 RFC 的最小值，`TCP_RETR2` 的注释加了两句：

> Minimal RFC value is 3; it corresponds to ~3sec-8min depending on RTO.

意思是：RFC 规定的最小值是 3；按 RTO 不同，对应大约 3 秒到 8 分钟。

来源：Linux 2.3.41，`include/net/tcp.h`，https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.41.tar.gz。一类。存档 `G-41-v2341-tcp-h-consts.txt` 第 13 到 14 行。

> RFC1122 says that the limit is 100 sec. 15 is ~13-30min depending on RTO.

意思是：RFC1122 说下限是 100 秒。15 次按 RTO 不同对应大约 13 到 30 分钟。

来源：同上。一类。存档 `G-41-v2341-tcp-h-consts.txt` 第 20 到 21 行。

2.4.0-test7（2000-08-24）的文档，把"15 太小"这个态度说了出来：

> RFC1122 says that the limit should be longer than 100 sec. It is too small number. Default value 15 corresponds to ~13-30min depending on RTO.

意思是：RFC1122 说限制应该比 100 秒长。这个数太小了。默认值 15 按 RTO 不同对应大约 13 到 30 分钟。

来源：Linux 2.4.0-test7，`Documentation/networking/ip-sysctl.txt`，https://cdn.kernel.org/pub/linux/kernel/v2.4/old-test-kernels/linux-2.4.0-test7.tar.gz。一类。存档 `G-40-test7-ipsysctl-retries.txt` 第 18 到 19 行。

（"It is too small number" 说的是 RFC 的 100 秒太小，不是 15 太小。文档里没署名。）

Linux 7.0 的文档给出现在的算法：

> The default value of 15 yields a hypothetical timeout of 924.6 seconds and is a lower bound for the effective timeout.

意思是：默认值 15 对应的假设超时是 924.6 秒，这是实际超时的下限。

来源：Linux 7.0，`Documentation/networking/ip-sysctl.rst`，https://github.com/torvalds/linux/blob/v7.0/Documentation/networking/ip-sysctl.rst。一类。存档 `G-62-v70-ipsysctl-retries.txt` 第 23 到 24 行。

我自己验算：初始 RTO 取 200 毫秒，每次翻倍，封顶 120 秒，一共 16 次等待：0.2 加到 102.4 是 10 项，合计 204.6 秒；之后 6 次都是 120 秒，合计 720 秒；总数 924.6 秒，和文档对得上。这是验算，不是引文。

### 2.4 当时放弃了哪些做法

找到的比较明确的有七个。每个都有原话。

1. 不照 RFC 的"窗口膨胀/收缩"写，而是直接数在飞的包。2.4.0-test7 的作者在注释里说：

> Imagine, that's all! Forget about all this shamanism about CWND inflation deflation etc.

意思是：想象一下，就这么多！忘掉那一套关于拥塞窗口膨胀收缩之类的巫术。

来源：Linux 2.4.0-test7，`net/ipv4/tcp_input.c`，https://cdn.kernel.org/pub/linux/kernel/v2.4/old-test-kernels/linux-2.4.0-test7.tar.gz。一类。存档 `G-37-test7-state-machine-comment.txt` 第 77 到 78 行。

2. 去掉 RTO 下限、或者改算法来避开 BSD 延迟确认：写了问题但没有做。见 2.2 里 `tcp_bound_rto` 的 FIXME。

3. Early Retransmit：先进来，后被 RACK 取代删掉，理由见 2.3 第 4 点。

4. 乱序造成 Early Retransmit 反复进入假恢复：作者自己采用的缓解办法，是推迟 RTT/4 再进恢复，并且在第一次乱序之后整条连接不再用：

> Therefore we implement a mitigation suggested in the appendix of the RFC that delays entering fast recovery by a small interval, i.e., RTT/4. Currently ER is conservative and is disabled for the rest of the connection after the first reordering event.

意思是：所以我们采用 RFC 附录里建议的缓解办法，推迟一小段时间（RTT/4）再进快速恢复。目前 ER 是保守的，第一次乱序之后整条连接不再使用。

来源：Yuchung Cheng，tcp: early retransmit，2012-05-02，https://github.com/torvalds/linux/commit/eed530b6c67624db3f2cf477bac7c4d005d8f7ba。一类。存档 `G-46-git-early-retransmit-2012.txt` 第 20 到 23 行。

5. 把 THIN_DUPACK 和 ER 合并：作者提了，没有做：

> I would be happy to merge THIN_DUPACK feature with ER if people think it's a good idea.

意思是：如果大家觉得好，我乐意把 THIN_DUPACK 功能和 ER 合并。

来源：同上。一类。存档 `G-46-git-early-retransmit-2012.txt` 第 31 行。

（后来的结果没查：最新的 `tcp_input.c` 里 thin dupack 是否还在，我没有检索。）

6. FACK：合并进来 15 年，被 RACK 取代，见 2.3 第 4 点。

7. 把"放弃时间"从次数改成时间：2010 年 Jerry Chu 加 `TCP_USER_TIMEOUT`，给程序一个自己定的办法，因为系统默认值太长：

> Otherwise it may take upto 20 minutes with the current system defaults in a normal WAN environment.

意思是：否则在普通广域网环境里，按系统现在的默认值，可能要 20 分钟。

来源：Jerry Chu，tcp: Add TCP_USER_TIMEOUT socket option，2010-08-27（2.6.37），https://github.com/torvalds/linux/commit/dca43c75e7e5。一类。存档 `G-56-git-tcp-user-timeout-2010.txt` 第 25 到 26 行。

没有找到的：当时有没有人提议过"RTO 用固定 1 秒下限"并被 Linux 明确拒绝的邮件原话。RFC 6298 把 1 秒写成 SHOULD，Linux 没有照办，但没有找到 Linux 方面讲"为什么不照办"的话，只有 Sarolahti 的论文描述事实（见 2.2）。

### 2.5 留下什么遗憾

先说结论：留到今天的有一条过时的注释、一个"至少 90 分钟"和实际不符的数字、一个没解决的 FIXME，和三个被删掉的做法。

1. `TCP_RETR2` 的注释"至少 90 分钟"从 0.99.1 一直留到 7.0，数字早就是 15 次，和 90 分钟对不上。

> This should take at least 90 minutes to time out.

意思是：（`TCP_RETR2` 的注释）这应该至少要 90 分钟才超时。

来源：Linux 7.0，`include/net/tcp.h`，https://github.com/torvalds/linux/blob/v7.0/include/net/tcp.h。一类。存档 `G-60-v70-tcp-h-consts.txt` 第 33 到 34 行。

2. 文档和代码常量里的数字不一样。7.0 的文档说 15 次对应 924.6 秒（约 15.4 分钟，见 2.3 第 6 点）；同一个常量旁边的注释说 90 分钟；2.3.41 的注释说约 13 到 30 分钟。三个说法。

3. RTO 下限 FIXME（"不完全清楚这个下限是不是最好办法"）没有查到后来有人回答。Linux 把 200 毫秒一直留到 2024 年才有系统级的开关，之前只有按路由的（2007 年）。

4. 本来是"一刀切 120 秒"的上限，到 2025 年才有开关，提交说明自己提醒要同时调 `tcp_retries2`。

5. FACK 和 Early Retransmit 先后进来又被删：作者自己说"FACK 遇到乱序就失灵"，并且在 2017 年 1 月只关掉没删，留了 10 个月当后备：

> But we still keep the FACK implementation for backup if RACK has bugs that needs to be disabled.

意思是：但我们仍保留 FACK 的实现，作为 RACK 有 bug 需要关掉时的后备。

来源：Yuchung Cheng，tcp: disable fack by default，2017-01-12，https://github.com/torvalds/linux/commit/94bdc9785a11。一类。存档 `G-51-git-fack-disable-2017.txt` 第 39 到 40 行。

6. TLP 的定时公式 2013 年定了一版，2017 年改，理由是数据中心里 10 毫秒下限太大（见 2.3 第 4 点）。

## 3 外面的源头

- 超时重发：RFC 793 的例子公式；Jacobson 1988 的"平均值加偏差"；Karn 和 Partridge 1987 的"重发过的不量"。原文见 2.1。
- 重复确认重发：4.3BSD Tahoe（`tcprexmtthresh = 3`，存档 G-17）；Jacobson 1990 年 4 月 30 日邮件（G-11）；RFC 2001（1997-01，G-09）；后来是 RFC 2581、RFC 5681（G-04）。Jacobson 1988 年论文的开头说快速重发要"在即将发表的 RFC 里"讲（`G-02-jacobson-1988.txt` 第 72 行）——也就是说 1988 年的论文里没有，不能把"3 个重复确认"算在这篇论文名下。

> (vii) is described in a soon-to-be-published RFC (A RPANET “Request for Comments”).

意思是：第（七）条（快速重发）在一份即将发表的 RFC 里描述。

来源：Jacobson，Congestion Avoidance and Control，1988，https://ee.lbl.gov/papers/congavoid.pdf。一类。存档 `G-02-jacobson-1988.txt` 第 72 行。

- 为什么是 3：Jacobson 邮件里说"3 到 4"，并说阈值 3 在他那条链路上管子 75% 满（见 2.2）；RFC 2001 的说法是乱序一般只造成一两个重复确认（`G-09-rfc2001.txt` 第 196 到 203 行）。RFC 5681 把 3 写进规范：

> The fast retransmit algorithm uses the arrival of 3 duplicate ACKs (as defined in section 2, without any intervening ACKs which move SND.UNA) as an indication that a segment has been lost.

意思是：快速重发算法把 3 个重复确认的到达（按第 2 节的定义，中间没有推进 SND.UNA 的确认）当作有一个段丢了的信号。

来源：Allman、Paxson、Blanton，RFC 5681，2009-09，https://www.rfc-editor.org/rfc/rfc5681.txt。一类。存档 `G-04-rfc5681.txt` 第 444 到 447 行。

- SACK：RFC 2018（1996-10，G-05）；FACK 出自 Mathis 和 Mahdavi 的论文，这次没有存论文原文，只有 Linux 提交说明里的引用（`G-51-git-fack-disable-2017.txt` 第 42 到 43 行）。
- Early Retransmit：RFC 5827（2010-04，Allman 等，G-07）。F-RTO：RFC 5682（2009-09，Sarolahti、Kojo、Yamamoto、Hata，G-08）。TLP：Google 的草案 draft-dukkipati-tcpm-tcp-loss-probe-01（2013-02-25，G-16），论文 Flach 等人 SIGCOMM 2013（G-15），后来并入 RFC 8985（G-06）。

## 4 线索核对

| 线索编号 | 线索说的 | 结果 | 凭据 |
|---|---|---|---|
| G1 前半 | Jacobson 论文 "Congestion Avoidance and Control"，SIGCOMM 1988 | 对。1988 年 8 月在斯坦福宣读；网上的是 1988 年 11 月的略改稿。顺带发现：原版是 R 加 2V，修订稿是 R 加 4V | G-02 第 12 行、第 36 行、第 1417 到 1418 行、第 1285 到 1287 行 |
| G1 后半 | fast recovery 出自他 1990 年 4 月的一封邮件 | 对，邮件日期 1990-04-30，主题 "modified TCP congestion avoidance algorithm"，发给 end2end-interest。但邮件里没有出现"fast recovery"这个词，叫"fast retransmit"和"窗口膨胀"（dupacks*mss）；"fast recovery/retransmit"是 1994 年 Bob Braden 转发时写的标题 | G-11 第 17 到 18 行、第 725 到 730 行、第 823 到 829 行；`grep` 该存档没有 "fast recovery" 出现在邮件正文 |
| G2 前半 | SACK 是 RFC 2018(1996)；Linux 在 2.1 开发期加入 | RFC 2018 是 1996-10，对。Linux：2.1.36（1997-04-23）有选项解析、默认关；2.1.91（1998-03-26）真的用起来、默认开。"2.1 开发期"对 | G-05 第 18 行；G-44 第 16 行；G-43 第 10 行；G-42 第 9 行 |
| G2 后半 | FACK 出自 Mathis 和 Mahdavi 1996 年的论文，Linux 4.15 删掉 | 删掉在 4.15 对：提交 2017-11-08，4.15 发布 2018-01-28。论文出处：Linux 提交说明里写的是 "Forward Acknowledgment: Refining TCP Congestion Control"，SIGCOMM '96，8 月；论文本身这次没存。另外：4.11 先默认关了 | G-52 第 13 到 15 行；G-72；G-51 第 42 到 43 行 |
| G3 | Sarolahti 和 Kuznetsov 2002 年 USENIX(FREENIX) 有 "Congestion Control in Linux TCP"，讲丢包状态机 | 对，USENIX 2002 年年会 FREENIX 分会，2002-06-10 到 15 日，蒙特雷。讲了 Open、Disorder、CWR、Recovery、Loss 五个状态 | G-13 第 1 到 40 行、第 301、338、361 行 |
| G4 | TLP：Nandita Dukkipati 等，Linux 3.10(2013)；论文 "Reducing Web Latency: the Virtue of Gentle Aggression"(SIGCOMM 2013) | Linux 3.10 对，提交 2013-03-11，作者 Nandita Dukkipati。论文第一作者是 Tobias Flach（南加州大学），Dukkipati 是第二作者，不是"Dukkipati 等" | G-47 第 5 到 6 行（作者行）；G-72；G-15 第 5 到 9 行 |
| G5 | RACK：Yuchung Cheng，4.4 起；RFC 8985(2021) | 对。4.4（提交 2015-10-16），作者 Yuchung Cheng；RFC 8985 是 2021-02，作者是 Cheng、Cardwell、Dukkipati、Jha | G-49；G-72；G-06 第 17 到 20 行 |
| G6 | 重发队列改成红黑树：Eric Dumazet，4.15(2017) | 对。提交 2017-10-05，4.15 | G-54；G-72 |
| G7 | Early Retransmit：RFC 5827，Linux 3.5，后来被 RACK 取代 | 对。RFC 5827 是 2010-04；Linux 3.5（提交 2012-05-02，Yuchung Cheng）；2017-01（4.11）RACK 能触发恢复，同一组补丁把它删了 | G-07 第 16 到 24 行；G-46；G-53 |

附加：范围里"最短重发时间 200 毫秒、最长 120 秒这两个数是谁定的"：没有署名。能查到的是：120 秒的上限最早的样子在 0.99.11（`sk->rtt > 12000` 单位 1/100 秒）和 0.99.15（`min(sk->rto << 1, 120*HZ)`）；0.2 秒的下限在 1.1.20；两个都在 2.1.36/2.2.1 里由 Eric Schenk 写进 `tcp_bound_rto` 的注释并保留，在 2.3.41 取了现在的名字。

## 5 回填前面文章的待核项

### 待核 30：TLP 的触发条件，和那个定时长度怎么算

草稿原文：§12.3 里 +0.22 秒那次重发是"超时之前先试探性地重发"，发它的时候发送方还没收到报 0 的那个确认。

结果：说法和 7.0 的代码对得上，但具体 +0.22 秒这一次我没有复算。

触发条件（7.0 代码，只有同时满足才排 PTO）：开关 `tcp_early_retrans` 是 3 或 4；有在飞的包；连接用了 SACK；状态是 Open 或 CWR。

> if ((early_retrans != 3 && early_retrans != 4) || !tp->packets_out || !tcp_is_sack(tp) ||

意思是：开关不是 3 或 4、没有在飞的包、没用 SACK，三者有一个成立就不排（返回 false）。

来源：Linux 7.0，`net/ipv4/tcp_output.c`，`tcp_schedule_loss_probe`，https://github.com/torvalds/linux/blob/v7.0/net/ipv4/tcp_output.c。一类。存档 `G-61-v70-schedule-loss-probe.txt` 第 28 到 29 行。

> (icsk->icsk_ca_state != TCP_CA_Open && icsk->icsk_ca_state != TCP_CA_CWR))

意思是：状态既不是 Open 也不是 CWR，也不排。

来源：同上。一类。存档 `G-61-v70-schedule-loss-probe.txt` 第 30 到 31 行。

定时长度（7.0）：

> Probe timeout is 2*rtt. Add minimum RTO to account for delayed ack when there's one outstanding packet.

意思是：探测超时是 2 倍往返时间。只有一个包在飞时，再加上最小 RTO，用来照顾延迟确认。

来源：同上。一类。存档 `G-61-v70-schedule-loss-probe.txt` 第 34 到 35 行。

> timeout_us += tcp_rto_min_us(sk);

意思是：一个包在飞：加 `tcp_rto_min_us`，默认 200 毫秒（见 `G-76-v70-ipsysctl-rto.txt` 第 20 行 "Default: 200000"）。

来源：同上。一类。存档 `G-61-v70-schedule-loss-probe.txt` 第 41 行。

> timeout_us += TCP_TIMEOUT_MIN_US;

意思是：多个包在飞：加 `TCP_TIMEOUT_MIN_US`，即 2 毫秒（`TCP_TIMEOUT_MIN_US (2*USEC_PER_MSEC)`，存档 `G-60-v70-tcp-h-consts.txt`）。

来源：同上。一类。存档 `G-61-v70-schedule-loss-probe.txt` 第 43 行。

> If the RTO formula yields an earlier time, then use that time.

意思是：如果 RTO 算出来的时间更早，就用 RTO 的时间。

来源：同上。一类。存档 `G-61-v70-schedule-loss-probe.txt` 第 49 行。

所以按 7.0：只有一个包在飞时 PTO = 2 倍平滑往返时间 + 200 毫秒（不超过 RTO）；多个包时 PTO = 2 倍平滑往返时间 + 2 毫秒。草稿 H8/H20 实验里，往返约 20 毫秒、最后只剩一个 280 字节的包没被确认，按这条算 PTO 约 0.24 秒；草稿里看到的是 0.195 秒报 0，0.22 秒重发。这里有 25 毫秒的差，我这次没有找出原因（可能是 PTO 从最后一个确认到达的时刻算起，不是从报 0 的时刻算起，没有验证），所以只说"数量级一致"，不说"算出来"。

原文（IETF 草案与 RFC）：

> FlightSize == 1: schedule PTO in max(2*SRTT, 1.5*SRTT+WCDelAckT).

意思是：在飞的量等于 1 个段时，PTO 排在 2 倍 SRTT 和（1.5 倍 SRTT 加 WCDelAckT）里较大者之后。

来源：Dukkipati、Cardwell、Cheng、Mathis，draft-dukkipati-tcpm-tcp-loss-probe-01，2013-02-25，https://datatracker.ietf.org/doc/html/draft-dukkipati-tcpm-tcp-loss-probe-01。一类。存档 `G-16-draft-tlp-01.txt` 第 341 行。

> WCDelAckT stands for worst case delayed ACK timer.

意思是：WCDelAckT 是最坏情况下的延迟确认定时器。

来源：同上。一类。存档 `G-16-draft-tlp-01.txt` 第 344 行。

> First, the default PTO interval is 2*SRTT.

意思是：首先，默认 PTO 是 2 倍 SRTT。

来源：RFC 8985，7.2 节，2021-02，https://www.rfc-editor.org/rfc/rfc8985.txt。一类。存档 `G-06-rfc8985.txt` 第 951 行。

> Third, when the FlightSize is one segment, the sender MAY inflate the PTO by TLP.max_ack_delay to accommodate a potentially delayed acknowledgment and reduce the risk of spurious retransmissions.

意思是：第三，在飞的量是一个段时，发送方可以把 PTO 加上 `TLP.max_ack_delay`，照顾可能延迟的确认，降低不必要重发的风险。

来源：同上。一类。存档 `G-06-rfc8985.txt` 第 963 到 966 行。

### 待核 31：报 0 之后如果"窗口重新打开"的那个确认丢了，靠询问定时器补救

结果：对，RFC 1122 原文就是这个原因。

> It is extremely important to remember that ACK (acknowledgment) segments that contain no data are not reliably transmitted by TCP. If zero window probing is not supported, a connection may hang forever when an ACK segment that re-opens the window is lost.

意思是：必须记住，不带数据的确认段，TCP 并不保证它可靠地送到。如果不支持零窗口探测，当重新打开窗口的那个确认丢了，连接可能永远卡住。

来源：R. Braden（编），RFC 1122，4.2.2.17，1989-10，https://www.rfc-editor.org/rfc/rfc1122.txt。一类。存档 `G-03-rfc1122.txt` 第 5390 到 5394 行。

RFC 793 早就要求发送方在窗口为 0 时定期重发：

> The sending TCP must regularly retransmit to the receiving TCP even when the window is zero. Two minutes is recommended for the retransmission interval when the window is zero.

意思是：窗口为 0 时，发送方也必须定期向接收方重发。窗口为 0 时建议的重发间隔是两分钟。

来源：RFC 793，3.7 节，1981-09，https://www.rfc-editor.org/rfc/rfc793.txt。一类。存档 `G-10-rfc793.txt` 第 2700 到 2702 行。

RFC 1122 把间隔改成了"从重发超时开始，指数增长"：

> The transmitting host SHOULD send the first zero-window probe when a zero window has existed for the retransmission timeout period (see Section 4.2.2.15), and SHOULD increase exponentially the interval between successive probes.

意思是：发送方应该在窗口为 0 已经持续了一个重发超时时间之后发第一个探测，之后探测间隔应该指数增长。

来源：同上，RFC 1122，4.2.2.17。一类。存档 `G-03-rfc1122.txt` 第 5402 到 5405 行。

Linux 里具体是哪个函数、第几版加的，这次没查（那是零件 F 或窗口那条线的事）。

## 6 没查到的

- 谁把 `TCP_RETR2` 从 25 改成 15（0.99.10）、为什么：提交说明里没有，文件头只署 Biro 和 van Kempen。
- 0.99.11 里往返时间估计（`mdev`、不量重发后的包）是谁写的：没有署名。
- 1.3.87 的快速重发是谁写的：文件头没有；2.1.8 文件头有 "Pedro Roque: Fast Retransmit/Recovery" 和 "Eric: Fast Retransmit"，但没有说哪段是哪一版。
- 1.1.20 里 `sk->rto < 20` 是谁加的、为什么是 20：注释里只有"BSD 延迟确认"，没有署名。
- 2.1.36 到 2.1.91 的 SACK 是谁写的，2.4.0-test7pre1 的状态机是谁设计的：没有署名。两者都只有"线索"没有"凭据"。
- Mathis 和 Mahdavi 的 FACK 论文原文没存（只有 Linux 提交说明引用）。
- Jacobson 1990 邮件里关于"快速恢复"一词的出处：邮件里没有这个词；`G-11-jacobson-ee-lbl-tcp-emails.txt` 只是 Bob Braden 1994 年转发时给的标题。RFC 2001 是第一份把"fast recovery"作为名字写下来的我存到的文件（第 5 行标题）。
- RACK 在 Linux 里为什么选 min-RTT/4（"借自 delayed early retransmit"，见 G-50 第 22 到 24 行）之外的理由：没找到更多。
- 4.3BSD 的 `PR_SLOWHZ` 具体值：没查。
- 重发定时器的退避从"每次翻倍"以外的做法，Linux 是否考虑过：没找到。
- 0.98 之前的 Linux 有没有重发：0.98 之前没有网络代码（Linus 说是第一次合进来），没有再查。
- `linux-old` 里 0.98、0.99.14x、1.1.20 这几版 kernel.org 上没有压缩包（见第 9 节），公开可查的地址我只能写 history.git 的提交页和邻近版本，对应关系没有核过。

## 7 和常见说法不一样的

1. "快速重发是 Jacobson 1988 年论文里的"：不对。论文开头说它"在即将发表的 RFC 里描述"（G-02 第 72 行）；真正讲的是 1990-04-30 的邮件（G-11）和 4.3BSD Reno 的代码（G-19）。
2. "TLP 的论文作者是 Dukkipati 等"：论文第一作者是 Tobias Flach；Linux 提交和 IETF 草案的第一作者是 Nandita Dukkipati。
3. "Linux 的 RTO 下限 200 毫秒是 Google 或 Eric Dumazet 定的"：不是。最早是 1994 年 5 月导入的 1.1.20，理由是 BSD 的延迟确认（G-27）。
4. "`tcp_retries2` 的 15 次对应 15 分钟左右"：文档现在写的是 924.6 秒（G-62 第 23 行）；源码里 `TCP_RETR2` 的注释写"至少 90 分钟"（G-60 第 33 到 34 行），2.3.41 的注释写"13 到 30 分钟"（G-41 第 20 到 21 行），三个数各不相同，都在源码或文档里。
5. "FACK 是被 RACK 取代后才删的，当时没有保留"：4.11 先默认关，作者特意说"保留实现做后备"（G-51 第 39 到 40 行），4.15 才删（G-52）。
6. "Linux 一开始就有 SACK"：2.1.36（1997-04）只会解析选项，默认关（G-44 第 16 行）；2.1.91（1998-03）才用在重发上、默认开（G-42、G-43）。
7. "3 个重复确认就是 BSD 的 `tcprexmtthresh`，Linux 一开始照抄"：1.3.87 里 `MAX_DUP_ACKS` 是 2，计数从 1 开始，在第 3 个相同的确认处触发（我读代码的结论，见 2.3 第 2 点）；2.1.8 才改成"第 3 个重复确认"（G-31 第 33 到 38 行）。

## 8 给别的零件的线索

- 零件 F（窗口）或 I：零窗口探测定时器在 Linux 里的实现（`tcp_probe_timer`）没有查，这里只核了 RFC 的出处。
- 零件 H（拥塞控制）：2.1.8 的 `tcp_fast_retrans`、1.3.90 的快速恢复，和 4.3BSD Reno 的窗口膨胀写法，见本零件的 `G-65`、`G-31`、`G-19`；Reno 版和 Linux 2.4 的"不膨胀窗口，直接数在飞的包"（`G-37` 第 77 到 78 行）这一对比，更适合放在拥塞控制那一篇。
- 零件 K 或 Y：`net/Changes`（1.3.0）这个文件列了很多当时的待做项，Alan Cox 的 NET-3 工作目录，见 `G-28`。
- 零件 L：本零件没有涉及。
- 零件 Y：`linux-old` 的提交日期是导入日期，不能用；kernel.org 的目录页（`G-66` 到 `G-71`）可以对日期。

## 9 存档清单

| 存档文件名 | 网址 | 是什么 | 一类/二类/三类 |
|---|---|---|---|
| `G-01-rfc6298.txt` | https://www.rfc-editor.org/rfc/rfc6298.txt | RFC 6298，计算 TCP 的重发定时器（2011） | 一类 |
| `G-02-jacobson-1988.txt` | http://ee.lbl.gov/papers/congavoid.pdf | Jacobson，Congestion Avoidance and Control（1988 年 11 月修订稿） | 一类 |
| `G-03-rfc1122.txt` | https://www.rfc-editor.org/rfc/rfc1122.txt | RFC 1122，主机要求，TCP 部分（1989） | 一类 |
| `G-04-rfc5681.txt` | https://www.rfc-editor.org/rfc/rfc5681.txt | RFC 5681，TCP 拥塞控制（2009） | 一类 |
| `G-05-rfc2018.txt` | https://www.rfc-editor.org/rfc/rfc2018.txt | RFC 2018，TCP 选择确认选项（1996） | 一类 |
| `G-06-rfc8985.txt` | https://www.rfc-editor.org/rfc/rfc8985.txt | RFC 8985，RACK-TLP（2021） | 一类 |
| `G-07-rfc5827.txt` | https://www.rfc-editor.org/rfc/rfc5827.txt | RFC 5827，Early Retransmit（2010） | 一类 |
| `G-08-rfc5682.txt` | https://www.rfc-editor.org/rfc/rfc5682.txt | RFC 5682，F-RTO（2009） | 一类 |
| `G-09-rfc2001.txt` | https://www.rfc-editor.org/rfc/rfc2001.txt | RFC 2001，慢启动、拥塞避免、快速重发、快速恢复（1997） | 一类 |
| `G-10-rfc793.txt` | https://www.rfc-editor.org/rfc/rfc793.txt | RFC 793，TCP 规范（1981） | 一类 |
| `G-11-jacobson-ee-lbl-tcp-emails.txt` | https://ee.lbl.gov/tcp.html | ee.lbl.gov 上 Jacobson 1990 年的几封邮件（Bob Braden 1994 年转发），含 1990-04-30 那封 | 一类 |
| `G-13-sarolahti-kuznetsov-2002.txt` | https://www.usenix.org/legacy/publications/library/proceedings/usenix02/tech/freenix/full_papers/sarolahti/sarolahti.pdf | Sarolahti、Kuznetsov，Congestion Control in Linux TCP（FREENIX 2002，两栏排版，引文只取单栏的行） | 一类 |
| `G-14-karn-partridge-1987.txt` | http://ccr.sigcomm.org/archive/1995/jan95/ccr-9501-partridge87.pdf | Karn、Partridge，Improving Round-Trip Time Estimates in Reliable Transport Protocols（1987，CCR 1995 重刊） | 一类 |
| `G-15-tlp-paper-2013.txt` | https://conferences.sigcomm.org/sigcomm/2013/papers/sigcomm/p159.pdf | Flach 等，Reducing Web Latency: the Virtue of Gentle Aggression（SIGCOMM 2013，两栏排版，没有用来引文） | 一类 |
| `G-16-draft-tlp-01.txt` | https://datatracker.ietf.org/doc/html/draft-dukkipati-tcpm-tcp-loss-probe-01 | draft-dukkipati-tcpm-tcp-loss-probe-01（2013-02-25） | 一类 |
| `G-17-bsd43tahoe-tcp-input.txt` | https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_3_Tahoe/usr/src/sys/netinet/tcp_input.c | 4.3BSD Tahoe 的 tcp_input.c | 一类 |
| `G-18-bsd43tahoe-tcp-timer-h.txt` | https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_3_Tahoe/usr/src/sys/netinet/tcp_timer.h | 4.3BSD Tahoe 的 tcp_timer.h | 一类 |
| `G-19-bsd43reno-tcp-input.txt` | https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_3_Reno/usr/src/sys/netinet/tcp_input.c | 4.3BSD Reno 的 tcp_input.c | 一类 |
| `G-20-lkml-9803-sack-bug.txt` | https://lkml.iu.edu/hypermail/linux/kernel/9803.3/0721.html | David S. Miller 1998-03-29 的邮件 Re: SACK bug in 2.1.91 | 一类 |
| `G-21-v098-tcp-h-retr.txt` | https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=49a5ead6f581d947f74bb0acab00edd2184f84a6 | Linux 0.98 net/tcp/tcp.h 里的重发次数常量 | 一类 |
| `G-22-v098-timer-retransmit.txt` | https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=49a5ead6f581d947f74bb0acab00edd2184f84a6 | Linux 0.98 net/tcp/timer.c 里的重发处理 | 一类 |
| `G-23-v0991-tcp-h-retr.txt` | https://cdn.kernel.org/pub/linux/kernel/Historic/v0.99/linux-0.99.1.tar.Z#net/tcp/tcp.h | Linux 0.99.1 net/tcp/tcp.h 里的重发次数常量 | 一类 |
| `G-24-v09910-tcp-h-retr.txt` | https://cdn.kernel.org/pub/linux/kernel/Historic/v0.99/linux-0.99.10.tar.z#net/inet/tcp.h | Linux 0.99.10 net/inet/tcp.h 头和重发次数常量 | 一类 |
| `G-25-v09911-rtt-estimate.txt` | https://cdn.kernel.org/pub/linux/kernel/Historic/v0.99/linux-0.99.11.tar.gz#net/inet/tcp.c | Linux 0.99.11 net/inet/tcp.c 里的往返时间估计 | 一类 |
| `G-26-v09915-ip-retransmit-backoff.txt` | https://cdn.kernel.org/pub/linux/kernel/Historic/v0.99/linux-0.99.15.tar.gz#net/inet/ip.c | Linux 0.99.15 net/inet/ip.c 的 ip_retransmit 和退避注释 | 一类 |
| `G-27-v1123-rto-min-20.txt` | https://cdn.kernel.org/pub/linux/kernel/v1.1/linux-1.1.23.tar.gz#net/inet/tcp.c | Linux 1.1.23 net/inet/tcp.c 里 RTO 下限 20 节拍 | 一类 |
| `G-28-v130-changes-fast-retransmit.txt` | https://cdn.kernel.org/pub/linux/kernel/v1.3/linux-1.3.0.tar.gz#net/Changes | Linux 1.3.0 net/Changes 里的待做项（快速重发） | 一类 |
| `G-29-v1387-dupack-code.txt` | https://cdn.kernel.org/pub/linux/kernel/v1.3/linux-1.3.87.tar.gz#net/ipv4/tcp_input.c | Linux 1.3.87 tcp_input.c 里的重复确认计数 | 一类 |
| `G-30-v1387-max-dup-acks.txt` | https://cdn.kernel.org/pub/linux/kernel/v1.3/linux-1.3.87.tar.gz#include/net/tcp.h | Linux 1.3.87 include/net/tcp.h 里的 MAX_DUP_ACKS | 一类 |
| `G-31-v218-fast-retrans.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.8.tar.gz#net/ipv4/tcp_input.c | Linux 2.1.8 tcp_input.c 里的 tcp_fast_retrans | 一类 |
| `G-32-v2143-retries-sysctl-vars.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.43.tar.gz#net/ipv4/tcp_timer.c | Linux 2.1.43 tcp_timer.c 里 tcp_retries 两个变量 | 一类 |
| `G-33-v2143-retries-use.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.43.tar.gz#net/ipv4/tcp_timer.c | Linux 2.1.43 tcp_timer.c 里这两个变量的用处 | 一类 |
| `G-34-v221-rto-bound-erics.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.2/linux-2.2.1.tar.gz#net/ipv4/tcp_input.c | Linux 2.2.1 tcp_input.c 里的 RTT 估计和 tcp_bound_rto | 一类 |
| `G-35-test7pre1-commit-msg.txt` | https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=1751896cd20cfd03ea9b507deb094f35b74e4c83 | Linux 2.4.0-test7pre1 的版本说明（提交说明） | 一类 |
| `G-36-v1362-rto-min-hz5.txt` | https://cdn.kernel.org/pub/linux/kernel/v1.3/linux-1.3.62.tar.gz#net/ipv4/tcp_input.c | Linux 1.3.62 tcp_input.c 里 RTO 下限 HZ/5 | 一类 |
| `G-37-test7-state-machine-comment.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.4/old-test-kernels/linux-2.4.0-test7.tar.gz#net/ipv4/tcp_input.c | Linux 2.4.0-test7 tcp_input.c 里的状态机注释 | 一类 |
| `G-38-test7-tcp-input-header.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.4/old-test-kernels/linux-2.4.0-test7.tar.gz#net/ipv4/tcp_input.c | Linux 2.4.0-test7 tcp_input.c 的文件头 | 一类 |
| `G-39-test7-tcp-h-consts.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.4/old-test-kernels/linux-2.4.0-test7.tar.gz#include/net/tcp.h | Linux 2.4.0-test7 include/net/tcp.h 里的常量 | 一类 |
| `G-40-test7-ipsysctl-retries.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.4/old-test-kernels/linux-2.4.0-test7.tar.gz#Documentation/networking/ip-sysctl.txt | Linux 2.4.0-test7 ip-sysctl.txt 里的 tcp_retries 说明 | 一类 |
| `G-41-v2341-tcp-h-consts.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.41.tar.gz#include/net/tcp.h | Linux 2.3.41 include/net/tcp.h 里的常量 | 一类 |
| `G-42-v2191-sacktag.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.91.tar.gz#net/ipv4/tcp_input.c | Linux 2.1.91 tcp_input.c 里的 tcp_sacktag_write_queue | 一类 |
| `G-43-v2191-sysctl-sack-default.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.91.tar.gz#net/ipv4/tcp_input.c | Linux 2.1.91 tcp_input.c 里 sysctl_tcp_sack 默认值 | 一类 |
| `G-44-v2136-sysctl-sack-zero.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.36.tar.gz#net/ipv4/tcp_input.c | Linux 2.1.36 tcp_input.c 里 sysctl_tcp_sack 默认值 | 一类 |
| `G-45-bk-frto-sarolahti-2002.txt` | https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=074d9880da564d09159d50649e870ac4dacf6d4f | Sarolahti 的提交 [TCP]: Add F-RTO support（2002） | 一类 |
| `G-46-git-early-retransmit-2012.txt` | https://github.com/torvalds/linux/commit/eed530b6c67624db3f2cf477bac7c4d005d8f7ba | Yuchung Cheng 的提交 tcp: early retransmit（2012） | 一类 |
| `G-47-git-tlp-2013.txt` | https://github.com/torvalds/linux/commit/6ba8a3b19e764b6a65e4030ab0999be50c291e6c | Nandita Dukkipati 的提交 tcp: Tail loss probe (TLP)（2013） | 一类 |
| `G-48-git-tlp-timeout-2017.txt` | https://github.com/torvalds/linux/commit/bb4d991a28cc86a2dfbeefeff32911ca9f779c18 | Yuchung Cheng 的提交 tcp: adjust tail loss probe timeout（2017） | 一类 |
| `G-49-git-rack-part1-2015.txt` | https://github.com/torvalds/linux/commit/659a8ad56f490279f0efee43a62ffa1ac914a4e0 | Yuchung Cheng 的提交 tcp: track the packet timings in RACK（2015） | 一类 |
| `G-50-git-rack-part2-2015.txt` | https://github.com/torvalds/linux/commit/4f41b1c58a32537542f14c1150099131613a5e8a | Yuchung Cheng 的提交 tcp: use RACK to detect losses（2015） | 一类 |
| `G-51-git-fack-disable-2017.txt` | https://github.com/torvalds/linux/commit/94bdc9785a1136cef6a982b042719783978e8a26 | Yuchung Cheng 的提交 tcp: disable fack by default（2017） | 一类 |
| `G-52-git-fack-retire-2017.txt` | https://github.com/torvalds/linux/commit/713bafea92920103cd3d361657406cf04d0e22dd | Yuchung Cheng 的提交 tcp: retire FACK loss detection（2017） | 一类 |
| `G-53-git-er-remove-2017.txt` | https://github.com/torvalds/linux/commit/bec41a11dd3dc8c54f766b4f494140ca92ba7c10 | Yuchung Cheng 的提交 tcp: remove early retransmit（2017） | 一类 |
| `G-54-git-rbtree-rtx-2017.txt` | https://github.com/torvalds/linux/commit/75c119afe14f74b4dd967d75ed9f57ab6c0ef045 | Eric Dumazet 的提交 tcp: implement rb-tree based retransmit queue（2017） | 一类 |
| `G-55-git-frto-rfc5682-2013.txt` | https://github.com/torvalds/linux/commit/e33099f96d99c391b3325caa9c44258de04aae86 | Yuchung Cheng 的提交 tcp: implement RFC5682 F-RTO（2013） | 一类 |
| `G-56-git-tcp-user-timeout-2010.txt` | https://github.com/torvalds/linux/commit/dca43c75e7e545694a9dd6288553f55c53e2a3a3 | Jerry Chu 的提交 tcp: Add TCP_USER_TIMEOUT socket option（2010） | 一类 |
| `G-57-git-rto-min-route-2007.txt` | https://github.com/torvalds/linux/commit/05bb1fad1cde025a864a90cfeb98dcbefe78a44a | David S. Miller 的提交，最小 RTO 按路由可配（2007） | 一类 |
| `G-58-git-rto-min-us-sysctl-2024.txt` | https://github.com/torvalds/linux/commit/f086edef71be7174a16c1ed67ac65a085cda28b1 | Kevin Yang 的提交 tcp: add sysctl_tcp_rto_min_us（2024） | 一类 |
| `G-59-git-rto-max-ms-sysctl-2025.txt` | https://github.com/torvalds/linux/commit/1280c26228bd7eb14bdecd67dedbdd871f8fdda5 | Eric Dumazet 的提交 tcp: add tcp_rto_max_ms sysctl（2025） | 一类 |
| `G-60-v70-tcp-h-consts.txt` | https://github.com/torvalds/linux/blob/v7.0/include/net/tcp.h | Linux 7.0 include/net/tcp.h 里的常量 | 一类 |
| `G-61-v70-schedule-loss-probe.txt` | https://github.com/torvalds/linux/blob/v7.0/net/ipv4/tcp_output.c | Linux 7.0 tcp_output.c 里的 tcp_schedule_loss_probe | 一类 |
| `G-62-v70-ipsysctl-retries.txt` | https://github.com/torvalds/linux/blob/v7.0/Documentation/networking/ip-sysctl.rst | Linux 7.0 ip-sysctl.rst 里的 tcp_retries1/2 说明 | 一类 |
| `G-63-v218-tcp-input-header.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.8.tar.gz#net/ipv4/tcp_input.c | Linux 2.1.8 tcp_input.c 的文件头 | 一类 |
| `G-64-v1387-reno-ack-comment.txt` | https://cdn.kernel.org/pub/linux/kernel/v1.3/linux-1.3.87.tar.gz#net/ipv4/tcp_input.c | Linux 1.3.87 tcp_input.c 里讲 4.3reno 的注释 | 一类 |
| `G-65-v1390-fast-recovery.txt` | https://cdn.kernel.org/pub/linux/kernel/v1.3/linux-1.3.90.tar.gz#net/ipv4/tcp_input.c | Linux 1.3.90 tcp_input.c 里的快速恢复 | 一类 |
| `G-66-kernelorg-listing-v11.txt` | https://cdn.kernel.org/pub/linux/kernel/v1.1/ | kernel.org v1.1 目录页（版本日期） | 一类 |
| `G-67-kernelorg-listing-v13.txt` | https://cdn.kernel.org/pub/linux/kernel/v1.3/ | kernel.org v1.3 目录页（版本日期） | 一类 |
| `G-68-kernelorg-listing-v21.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.1/ | kernel.org v2.1 目录页（版本日期） | 一类 |
| `G-69-kernelorg-listing-v23.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.3/ | kernel.org v2.3 目录页（版本日期） | 一类 |
| `G-70-kernelorg-listing-v24-test.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.4/old-test-kernels/ | kernel.org v2.4 旧测试版目录页（版本日期） | 一类 |
| `G-71-kernelorg-listing-v22.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.2/ | kernel.org v2.2 目录页（版本日期） | 一类 |
| `G-72-git-tag-dates.txt` | https://github.com/torvalds/linux/tags | linux-git/linux-bk 里用到的标签日期（本地命令输出整理） | 一类 |
| `G-73-history-commit-titles.txt` | https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/log/ | linux-old 里几个提交的标题（标题自带日期，本地命令输出整理） | 一类 |
| `G-74-v098-commit-message.txt` | https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=49a5ead6f581d947f74bb0acab00edd2184f84a6 | Linux 0.98 的提交说明 | 一类 |
| `G-75-v09915-commit-message.txt` | https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=ff3128d85f30cc6005087fa372af9c8da4c668de | Linux 0.99.15 的提交说明 | 一类 |
| `G-76-v70-ipsysctl-rto.txt` | https://github.com/torvalds/linux/blob/v7.0/Documentation/networking/ip-sysctl.rst | Linux 7.0 ip-sysctl.rst 里 tcp_rto_min_us、tcp_rto_max_ms | 一类 |
| `G-77-bk-frto-off-by-default.txt` | https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=9c75ad3b9187f8736470f9940eb3545b5a05456a | Sarolahti 的提交 [TCP]: Turn F-RTO off by default（2002） | 一类 |
| `G-78-v098-rtt-estimate.txt` | https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=49a5ead6f581d947f74bb0acab00edd2184f84a6 | Linux 0.98 tcp.c 里的往返时间估计 | 一类 |
| `G-79-v2136-sack-option-parse.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.36.tar.gz#net/ipv4/tcp_input.c | Linux 2.1.36 tcp_input.c 里解析 SACK 选项的一段 | 一类 |
| `G-80-git-rack-trigger-2017.txt` | https://github.com/torvalds/linux/commit/a0370b3f3f2cfb8b424b04c0545414abaa53f5ee | Yuchung Cheng 的提交 tcp: enable RACK loss detection to trigger recovery（2017） | 一类 |

说明：
- 共 79 个存档，全部是一类（RFC、论文、源码、提交说明、作者本人的邮件，以及 kernel.org 目录页和本地命令输出整理）。没有二类、三类。
- G-21、G-22、G-74、G-78 对应的 0.98 在 kernel.org 上没有压缩包（`Historic/` 下只有 0.97 和 0.99 以后的），网址写的是 `history.git` 的提交页，提交号是本地 `linux-old` 的号，公开仓库里是否同号没有核对。G-35（2.4.0-test7pre1）同理。
- G-27（1.1.23）：本地 `linux-old` 里这行最早出现在导入的 1.1.20，kernel.org 上有的 1.1.x 里没有 1.1.20，所以存档取 1.1.23 里的同一段。G-26（0.99.15）同理，最早出现在导入的 0.99.14x。
- G-13、G-15 是两栏排版的 PDF 转文本，左右栏的字被拼在同一行里。引文只取能在同一行里读完的一小段。
- G-11 是 Jacobson 邮件的合集页，每封邮件前有转发人的话。
- G-73、G-75：G-73 给出 0.98 到 1.1.23 几个版本的标题日期（第 5 到 13 行）；G-75 是 0.99.15 的发布说明，里面写网络部分的修复是 Alan Cox、Charles Hedrick 等人做的（第 125 到 127 行），没有说哪一项是谁。
