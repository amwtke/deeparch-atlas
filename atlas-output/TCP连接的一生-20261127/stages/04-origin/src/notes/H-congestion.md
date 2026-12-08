# 零件 H：拥塞窗口怎么加怎么减，算法可以换 的来历（调研记录）

说明：版本发布日期，2005 年以后用 linux-git、2002 到 2005 年用 linux-bk 里的标签日期，2002 年以前用 kernel.org 目录页上压缩包的日期。标签日期是本地命令取得的，没有存成存档，下面凡写"标签日期"的都是这一类。提交作者、提交日期、提交说明都存了档。`git describe --contains` 对合并过来的提交会给出偏后的版本，所以"哪一版起"用那一版的源码核对，不只看 describe（下面 2.6.8 的例子就是这样）。

## 1 时间表

| 时间 | 内核版本 | 谁 | 改了什么 | 凭据(存档 + 行号) |
|---|---|---|---|---|
| 1987 年 2 月 | 无(BSD) | Van Jacobson、Mike Karels | 慢启动最早在 IETF 会议上讲，当时叫 soft-start；3 月 John Nagle 改叫 slow-start | H-49-jacobson-1988-congavoid.txt |
| 1988 | 无(BSD) | Jacobson | 论文《Congestion avoidance and control》，慢启动加拥塞避免 | H-49-jacobson-1988-congavoid.txt |
| 1992-09-29 | 0.98 | Ross Biro(代码)、Linus 合并 | 第一份能用的 TCP 合进来；已有 cong_window，起步 1 个包，指数增长 | H-76-v098-commit-title.txt，H-01-v098-sock-cong-init.txt |
| 1993 年末到 1994-02 之间 | 0.99.14x(alpha 版 pl14x) | 没查到具体作者；文件头"Fixes"里有 Charles Hedrick: TCP fixes | 超时重传时记下 ssthresh(窗口一半)，窗口回 1；ACK 里实现 Jacobson 慢启动加拥塞避免 | H-05，H-03，H-04，H-68-linus-freeze-announce-0915.txt |
| 1994-02-02 | 0.99.15 | Linus | 1.0 前的功能冻结版 | H-77-v09915-commit-title.txt，H-68 |
| 1994-03-13 | 1.0 | | 1.0 的 tcp.c 与 0.99.14x 的这部分相同 | H-06，H-07，H-20-kernelorg-dir-v10.txt |
| 1996-06-09 | 2.0 | Eric Schenk 等 | 快速重传(3 个重复 ACK)，参照 Floyd 的"快速重传战争"论文避免重复重传 | H-17-kernelorg-dir-v20.txt，H-08，H-10 |
| 1996-11-09 | 2.1.8 | 没查到 | 加进 Vegas 式拥塞避免，用 sysctl 开关，默认开(值 1) | H-69，H-74-kernelorg-dir-v21.txt |
| 1996-11-18 | 2.1.11 | 没查到 | Vegas 开关的默认值改成 0，即默认走 Jacobson 那套 | H-70，H-74 |
| 1998-04-02 | 2.1.92 | David Miller 等 | 功能冻结；Vegas 代码和开关不在了，cwnd 改成定点数 | H-72，H-73，H-74 |
| 1999-01-26 | 2.2.0 | Pedro Roque、Eric Schenk | 快速重传/快速恢复，Reno 风格；已有 fackets_out | H-11，H-12，H-13，H-18-kernelorg-dir-v22.txt |
| 2001-01-04 | 2.4.0 | | 起步窗口按 MSS 取 2、3、4 个包(tcp_init_cwnd，注释说数字来自 RFC1414) | H-14，H-15，H-19-kernelorg-dir-v24.txt |
| 2004-04-21 | 2.6.6-rc3 之前合并 | David Miller 初移植、Stephen Hemminger 整理 | 内核里重新加入 Vegas(sysctl 开关) | H-35-commit-vegas-add.txt |
| 2004-05-08 | 2.6.6 | Hemminger | BIC TCP 加入，写死在 tcp_input.c 里，sysctl 开关 | H-32-commit-bic-2-6-6.txt |
| 2004-06-15 | 2.6.8(源码核对) | David Miller | tcp_bic 默认值改 1；同一天 Vegas 的默认先开后关 | H-33，H-34，H-43，H-44 |
| 2005-06-23 | 2.6.13 | Hemminger，合入者 Miller | 可替换的拥塞控制框架 tcp_congestion_ops；BIC、Westwood、Vegas、HighSpeed、Hybla、H-TCP、Scalable 同日以模块加入 | H-21，H-22 |
| 2005-12-13(提交日期 2006-01-03) | 2.6.16 | Hemminger | CUBIC 作为新模块加入，替换 BIC 1.1 的窗口增长函数 | H-25-commit-cubic-v2.txt |
| 2006-09-24 | 2.6.19 | Hemminger | 先做"默认算法"配置菜单，再把默认从 BIC 改成 CUBIC | H-24，H-23，H-36，H-37 |
| 2008-10-29 | 2.6.29 | Sangtae Ha | CUBIC v2.3，带 HyStart 新慢启动 | H-31，H-75 |
| 2010-08-29 | 2.6.37 | Gerrit Renker | 起步窗口改用 RFC 5681 的算法 | H-42 |
| 2011-02-02 | 2.6.39 | David Miller，Nandita Dukkipati 签认 | 起步窗口固定成 10 个包(TCP_INIT_CWND) | H-27，H-41，H-67 |
| 2011-08-21 | 3.2 | Nandita Dukkipati | PRR 取代"窗口减半"的恢复方式 | H-28-commit-prr.txt |
| 2016-09-19 | 4.9 | Neal Cardwell | BBR 加入 | H-29-commit-bbr.txt |
| 2017-05-16 | 4.13 | Eric Dumazet | TCP 自己实现发送节奏(pacing)，没有 fq 也能跑 BBR | H-48-commit-internal-pacing.txt |
| 2020-01-08 | 5.6 | Martin KaFai Lau | 用 BPF 写 tcp_congestion_ops | H-30-commit-bpf-struct-ops.txt |

## 2 五个问题

### 2.1 原来是什么样

结论：Linux 最早的 TCP(0.98，1992 年)就有拥塞窗口，但只有"起步 1 个包、每个确认翻倍、超时砍半"这一点点；真正的慢启动加拥塞避免(带 ssthresh)是 1993 年末到 1994 年初的 0.99.14 的 alpha 版里加的，1.0 就带着它。这个时间没查到具体日子，也没查到是谁写的。

事实 1：0.98 的连接初始化。

> sk->cong_window = 1; /* start with only sending one packet at a time. */

意思是：新连接的拥塞窗口设成 1，也就是一次只发一个包。

来源：Ross Biro 等，Linux 0.98 的 net/tcp/sock.c，1992-09-29(提交标题自带日期)，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=49a5ead6f581d947f74bb0acab00edd2184f84a6#net/tcp/sock.c。一类。存档 `H-01-v098-sock-cong-init.txt` 第 14 行。

这一段紧接着还有 `exp_growth = 1`，注释是"每次窗口翻倍"(存档同一文件第 15 行附近)。0.98 的代码作者署名是 Ross Biro。

> Real networking (TCP) merged! This is the now-called "net-1" code by Ross Biro.  Boy, was it ugly, but it made for a big jump from not having any at all.

意思是：Linus 在 0.98 的提交说明里说，这次合进来的是后来叫 net-1 的、Ross Biro 写的 TCP，写得很难看，但比一点网络都没有强多了。

来源：Linus Torvalds，Linux 0.98 发布说明，1992-09-29，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=49a5ead6f581d947f74bb0acab00edd2184f84a6。一类。存档 `H-76-v098-commit-title.txt` 第 7 行。

事实 2：0.98 遇到丢包时的处理是把窗口减半，不是砍到 1。

> if (sk->cong_window > 1) sk->cong_window = sk->cong_window / 2; sk->exp_growth = 0;

意思是：超时重传时，窗口大于 1 就减半，并且关掉指数增长。

来源：Ross Biro，Linux 0.98 的 net/tcp/tcp.c，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=49a5ead6f581d947f74bb0acab00edd2184f84a6#net/tcp/tcp.c。一类。存档 `H-02-v098-tcp-cong-halve.txt` 第 21 行。

事实 3：到 0.99.14w，作者写了一段注释说明当时没有完整的 Van Jacobson 办法，只想要超时后简单的慢启动。

> If we had the full V-J mechanism, this might be right.  But for the moment we want simple slow start after error.

意思是：如果有完整的 V-J(Van Jacobson)机制，减半这样写可能是对的；但眼下我们只要出错之后做简单的慢启动(窗口回到 1)。

来源：0.99.14w 的 net/inet/tcp.c 注释(被注释掉的减半代码就在它下面)，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=cef8406fb05b72926043a46292df011c955e5195#net/inet/tcp.c。一类。存档 `H-05-v099-14w-retransmit-before.txt` 第 14 行。

事实 4：下一个 alpha 版 0.99.14x 把这段换成了 ssthresh。

> sk->ssthresh = sk->cong_window >> 1; /* remember window where we lost */

意思是：出事时把当前窗口的一半记成 ssthresh(慢启动门限)，也就是"记住在哪里丢的包"，然后窗口回 1。

来源：0.99.14x 的 net/inet/tcp.c，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=adc5f0ec25463ac8e6b504ec01032306a236074c#net/inet/tcp.c。一类。存档 `H-03-v099-14x-retransmit-ssthresh.txt` 第 22 行。

事实 5：同一个版本里，收到确认时按 Jacobson 的办法加窗口。

> This is Jacobson's slow start and congestion avoidance. SIGCOMM '88, p. 328. Because we keep cong_window in integral mss's, we can't do cwnd += 1 / cwnd.  Instead, maintain a counter and increment it once every cwnd times.

意思是：这是 Jacobson 的慢启动和拥塞避免(SIGCOMM 1988 论文第 328 页)。因为窗口以整数个 MSS 计，没法做"每次加 1/窗口"，所以另外用一个计数器，每数满窗口那么多次才加 1。

来源：0.99.14x 的 net/inet/tcp.c 注释，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=adc5f0ec25463ac8e6b504ec01032306a236074c#net/inet/tcp.c。一类。存档 `H-04-v099-14x-ack-slowstart.txt` 第 21 行。代码是：窗口小于 ssthresh 每个确认加 1，否则数满 cong_window 次加 1(同一存档)。

事实 6：0.99.14x 是 alpha 版，在 0.99.15(1994-02-02)之前。

> As to where we are now: as of this moment, the latest release is the 'r' version of pl14 (aka "ALPHA-pl14r").

意思是：Linus 在宣布 1.0 前功能冻结的邮件里说，现在最新的是 pl14 的 r 版(alpha 版)，几乎每天都放新的 alpha 版。

来源：Linus Torvalds，1.0 前的冻结公告，日期邮件头没有存下来，位置在 0.99.15 之前，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=9e605c34cde19c361ff237b1307c4077b4235df5。一类。存档 `H-68-linus-freeze-announce-0915.txt` 第 30 行。

这里只能说"0.99.14 的 alpha 版 x 之后到 0.99.15 之前"；alpha 版的发布日期在 kernel.org 上没有压缩包，没查到。linux-old 里 "Import 0.99.14x" 的提交日期是导入时填的，不能用。

Jacobson 的论文说的"先慢后快"出处：

> To start the ‘clock’, we developed a slow-start algorithm to gradually increase the amount of data in-transit.

意思是：为了让 ACK 的"时钟"转起来，他们设计了慢启动，让在途的数据慢慢变多。

来源：Van Jacobson，《Congestion avoidance and control》，1988，https://ee.lbl.gov/papers/congavoid.pdf。一类。存档 `H-49-jacobson-1988-congavoid.txt` 第 150 行。

### 2.2 出了什么事

结论：这一条要分三个阶段。(a) 慢启动本身，是 1986 年因特网出现"拥塞崩溃"后补的，Linux 是在 1993 年末照着论文补上的。(b) 高速长距离线路上窗口每个往返只加 1，涨得太慢，才有 BIC 这类算法。(c) 起步窗口 2 到 4 个包对网页这类短连接太小，才有 10 个包。这三个阶段各有当事人的原话。

事实 1：BIC 作者说的问题(高速长距离网络里标准 TCP 窗口涨得太慢，以及已有的改法有 RTT 不公平问题)。

> have a severe RTT unfairness problem because the window

意思是：(接在"已有的方案"之后)有严重的"往返时间不公平"问题，因为窗口增长率随窗口变大而变大(摘要里这一句的后半；前半"Existing schemes"在上一行，被另一栏隔开，不能连着引)。

来源：Lisong Xu、Khaled Harfoush、Injong Rhee，Binary Increase Congestion Control for Fast, Long Distance Networks，INFOCOM 2004，https://www.cs.emory.edu/~cheung/Courses/558/Syllabus/Papers/bitcp.pdf。一类(作者的论文，这份是会前版本，用的是 Emory 课程页上的副本)。存档 `H-56-bic-paper-prepub.txt` 第 24 行。

这份 PDF 是两栏排版，抽成文本后整句跨行会被另一栏打断，所以只能引单行。同一段摘要的其余意思写在这里：新协议把"加性增加"和"二分查找式增加"合在一起；窗口大时用加性增加，窗口小时用二分查找(存档第 15 到 19 行附近)。论文里给的算账：10Gbps、1500 字节的包，标准 TCP 要 83,333 个往返才涨满，往返 100ms 时约 1.5 小时(同一存档，导言)。

事实 2：CUBIC 论文把同一个数算了一遍。

> CUBIC [27] is the next version of BIC-TCP.

意思是：CUBIC 是 BIC-TCP 的下一版。

来源：Sangtae Ha、Injong Rhee、Lisong Xu，CUBIC: A New TCP-Friendly High-Speed TCP Variant，ACM SIGOPS OSR，2008，https://www.cs.princeton.edu/courses/archive/fall14/cos561/papers/Cubic08.pdf。一类。存档 `H-55-cubic-paper-2008.txt` 第 107 行。

事实 3：起步窗口的问题，来自 Google 的测量。

> init cwnd has remained unchanged since 2002.

意思是：起步窗口自 2002 年以来一直没有变过。

来源：Nandita Dukkipati 等，An Argument for Increasing TCP's Initial Congestion Window，ACM SIGCOMM CCR 2010，https://developers.google.com/speed/protocols/tcp_initcwnd_paper_ccr_final.pdf。一类。存档 `H-57-initcwnd-paper-2010.txt` 第 32 行。

这篇论文也是两栏。摘要的意思(存档第 20 到 40 行)：他们建议起步窗口至少 10 个包(约 15KB)；大规模实验里网页响应的平均延迟约少 10%，重传率平均只多 0.5%；起步窗口之前最多 4 个包，常见是 3 个包(约 4KB)。

事实 4：BBR 作者对"拿丢包当拥塞信号"的批评。

> When bottleneck buffers are large, loss-based congestion control keeps them full, causing bufferbloat.

意思是：瓶颈处缓冲区很大时，靠丢包判断拥塞的算法会一直把缓冲区填满，造成 bufferbloat(缓冲区膨胀，排队延迟很大)。

来源：Neal Cardwell 等，BBR: Congestion-Based Congestion Control，ACM Queue 2016，https://web.archive.org/web/2017/https://queue.acm.org/detail.cfm?id=3022184。一类。存档 `H-63-bbr-acmqueue-archive.txt` 第 26 行。

> When bottleneck buffers are small, loss-based congestion control misinterprets loss as a signal of congestion, leading to low throughput.

意思是：缓冲区很小时，靠丢包判断拥塞的算法会把丢包(可能只是短时突发)当成拥塞，吞吐就上不去。

来源：同上，https://web.archive.org/web/2017/https://queue.acm.org/detail.cfm?id=3022184。一类。存档 `H-63-bbr-acmqueue-archive.txt` 第 26 行。

提交说明里的版本：

> The Internet has predominantly used loss-based congestion control (largely Reno or CUBIC) since the 1980s, relying on packet loss as the signal to slow down.

意思是：因特网从 80 年代起主要用靠丢包判断拥塞的算法(多半是 Reno 或 CUBIC)，把丢包当成"该慢下来"的信号。

来源：Neal Cardwell，tcp_bbr: add BBR congestion control，2016-09-19，https://github.com/torvalds/linux/commit/0f8782ea14974ce992618b55f0c041ef43ed0b78。一类。存档 `H-29-commit-bbr.txt` 第 26 行。

事实 5：PRR 要解决的具体麻烦(作者在提交说明里写了)。

> This is because during recovery Linux pulls the congestion window down to packets_in_flight+1 on every ACK.

意思是：以前的"窗口减半"恢复方式，在恢复期间每收到一个确认就把窗口拉到"在途包数加 1"，短连接常常因此在恢复后重新慢启动。

来源：Nandita Dukkipati，Proportional Rate Reduction for TCP，2011-08-21，https://github.com/torvalds/linux/commit/a262f0cdf1f2916ea918dc329492abb5323d9a6c。一类。存档 `H-28-commit-prr.txt` 第 33 行。

### 2.3 谁、在哪一版、怎么改的

结论：重要改动大致是这几次：1993 到 94 年补上 ssthresh 和慢启动(1.0 带着)；2.0、2.2 补快速重传和快速恢复；2004 年 BIC 以开关形式进来、2.6.8 起默认；2005 年 2.6.13 做成可替换的模块框架；2.6.16 加 CUBIC、2.6.19 起默认；2.6.29 加 HyStart；2.6.39 起步窗口 10；3.2 PRR；4.9 BBR；4.13 内部 pacing；5.6 BPF。

#### 2.3.1 2.0 和 2.2：快速重传和快速恢复

2.0 的 tcp_input.c 文件头署名：

> Eric Schenk	:	Floyd style fast retrans war avoidance.

意思是：Eric Schenk 做了 Floyd 风格的"快速重传战争"避免(避免对同一个丢包反复触发重传)。

来源：Linux 2.0 的 net/ipv4/tcp_input.c 文件头，1996-06-09 发布(目录页日期)，https://cdn.kernel.org/pub/linux/kernel/v2.0/linux-2.0.tar.gz#net/ipv4/tcp_input.c。一类。存档 `H-08-v20-tcp-input-header.txt` 第 31 行。

2.0 里数重复确认的注释：

> See draft-stevens-tcpca-spec-01 for explanation of what we are doing here.

意思是：这里做的事，说明见 Stevens 的草案 draft-stevens-tcpca-spec-01。

来源：Linux 2.0 的 net/ipv4/tcp_input.c，https://cdn.kernel.org/pub/linux/kernel/v2.0/linux-2.0.tar.gz#net/ipv4/tcp_input.c。一类。存档 `H-10-v20-tcp-input-fastretrans.txt` 第 46 行。

2.2 的文件头：

> Pedro Roque	:	Fast Retransmit/Recovery.

意思是：Pedro Roque 做了快速重传/快速恢复。

来源：Linux 2.2.0 的 net/ipv4/tcp_input.c 文件头，1999-01-26 发布(目录页日期)，https://cdn.kernel.org/pub/linux/kernel/v2.2/linux-2.2.0.tar.gz#net/ipv4/tcp_input.c。一类。存档 `H-11-v22-tcp-input-header.txt` 第 29 行。

> This is the standard reno style fast retransmit branch.

意思是：这是标准的 Reno 风格的快速重传分支。

来源：Linux 2.2.0 的 net/ipv4/tcp_input.c，https://cdn.kernel.org/pub/linux/kernel/v2.2/linux-2.2.0.tar.gz#net/ipv4/tcp_input.c。一类。存档 `H-12-v22-tcp-fast-retrans.txt` 第 36 行。

这个存档里还有：第三个重复确认到来时 ssthresh 设成窗口一半(最少 2)，窗口设成 ssthresh+3(同一存档)。2.2.0 的窗口单位仍是整数个包，窗口小于等于 ssthresh 时每个确认加 1(H-13-v22-tcp-cong-avoid.txt)。

2.4 前的版本里 tcp_cong_avoid 还是同一份 Jacobson 的写法(H-16-v24pre-tcp-cong-avoid.txt)，这一点见 2.5。

#### 2.3.2 2.6.6 到 2.6.8：BIC 作为内核里的开关进来，2.6.8 起默认

BIC 初次进来(2.6.6，2004-05-08)：

> This is a version of Binary Increase Control (BIC) TCP developed by NCSU.   It is yet another TCP congestion control algorithm for handling big fat pipes.

意思是：这是 NCSU(北卡州立大学)开发的 BIC TCP 的一个版本，又一个为"大粗管子"(带宽高、往返长的线路)设计的拥塞控制算法。

来源：Stephen Hemminger，[TCP]: BIC TCP for Linux 2.6.6，2004-05-08，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=54d05783ee595b109c209b1febabd9337bf3e0b6。一类。存档 `H-32-commit-bic-2-6-6.txt` 第 13 行。

> I don't have a real high speed long haul network to test, but when running over 1G links with delays, the performance is more stable (ie tests are repeatable) and as fast as existing Reno.

意思是：作者自己没有真正的高速长距离网络可测，只在带延迟的 1G 链路上试过，结果更稳定(测试可重复)，速度和原来的 Reno 一样快。

来源：同上，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=54d05783ee595b109c209b1febabd9337bf3e0b6。一类。存档 `H-32-commit-bic-2-6-6.txt` 第 27 行。

这条提交说明里没写"为什么要加 BIC"以外的理由；当时 BIC 在 2.6.6 的 sysctl 里默认是关的。核对：

> int sysctl_tcp_bic;

意思是：2.6.7 的 tcp_input.c 里，tcp_bic 的开关没有初值，也就是 0，关。

来源：Linux 2.6.7 的 net/ipv4/tcp_input.c(标签日期 2004-06-15)，https://github.com/torvalds/linux/blob/v2.6.7/net/ipv4/tcp_input.c。一类。存档 `H-44-v267-sysctl-bic.txt` 第 21 行。

> int sysctl_tcp_bic = 1;

意思是：2.6.8 里同一行写成了默认 1，开。

来源：Linux 2.6.8 的 net/ipv4/tcp_input.c(标签日期 2004-08-13)，https://github.com/torvalds/linux/blob/v2.6.8/net/ipv4/tcp_input.c。一类。存档 `H-43-v268-sysctl-bic.txt` 第 21 行。

改默认值的提交是 David Miller 2004-06-15 的一次改多个默认值，说明只有一个列表：

> tcp_bic: 1

意思是：把 tcp_bic 默认改成 1。(同一个提交里还有 tcp_vegas_cong_avoid: 1、tcp_moderate_rcvbuf: 1、tcp_default_win_scale: 7。)

来源：David S. Miller，[TCP]: Tweak some default sysctl values.，2004-06-15，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=429b6546ca5889e7b0bb9604420efdbc4b819b78。一类。存档 `H-33-commit-bic-default-sysctl.txt` 第 16 行。

注意：`git describe --contains` 对这次提交给出 2.6.9-rc1，那是合并顺序造成的；2.6.7 的源码没有这个默认、2.6.8 的源码有，所以是 2.6.8。同一天 22 小时后 Miller 又把 Vegas 默认关回去：

> [TCP]: No vegas by default just yet.

意思是：标题就是"Vegas 暂时先不默认开"。提交说明里只有标题，没有理由。

来源：David S. Miller，2004-06-15，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=f141ec10dae12804b629cf77085253ade8a4ea08。一类。存档 `H-34-commit-vegas-off.txt` 第 11 行。

CUBIC 论文对这件事的说法与上面一致：

> from version 2.6.8, it selected BIC-TCP as the default TCP

意思是：论文说，Linux 从 2.6.8 版起选 BIC-TCP 作默认。

来源：Ha、Rhee、Xu，CUBIC，2008，https://www.cs.princeton.edu/courses/archive/fall14/cos561/papers/Cubic08.pdf。一类。存档 `H-55-cubic-paper-2008.txt` 第 24 行。

(RFC 8312 说的是"2005 年"，两个说法不一致，见第 7 节。)

#### 2.3.3 2.6.13：拥塞算法做成可以替换的模块

> Allow TCP to have multiple pluggable congestion control algorithms. Algorithms are defined by a set of operations and can be built in or modules. The legacy "new RENO" algorithm is used as a starting point and fallback.

意思是：让 TCP 可以有多个可插拔的拥塞控制算法。每个算法由一组操作函数定义，可以编进内核或做成模块。原来的"new RENO"当起点，也当退路。

来源：Stephen Hemminger，[TCP]: Add pluggable congestion control algorithm infrastructure.，2005-06-23，https://github.com/torvalds/linux/commit/317a76f9a44b437d6301718f4e5d08bd93f98da7。一类。存档 `H-21-commit-pluggable-infra.txt` 第 13 行。

这次提交改了 13 个文件，共 399 行新增、999 行删除，新增了 net/ipv4/tcp_cong.c(同一存档的文件清单)。发布时间：2.6.13，标签日期 2005-08-28。

在框架之前，同年 3 月 Hemminger 发的补丁已经是这个思路：

> This patch adds TCP BIC back in as a pluggable TCP congestion mechanism.

意思是：这个补丁把 BIC 作为可插拔的拥塞机制"加回来"(2.6.11 的内核里 BIC 已经硬编码过一次)。

来源：Stephen Hemminger，[PATCH 2/5] TCP BIC 1.1 support，2005-03-18，发到 netdev，https://lwn.net/Articles/128627/。一类(作者本人邮件的转载页)。存档 `H-64-lwn-bic11-pluggable-0503.txt` 第 63 行。

5 月的第三版邮件把整个补丁序列列了出来，目标是 2.6.13：

> This is the third revision of the TCP pluggable congestion framework with other network changes (targeted for 2.6.13)

意思是：这是可插拔拥塞框架的第三版，连同其他网络改动一起，目标是 2.6.13。

来源：Stephen Hemminger，2.6.12-rc4-tcp3，2005-05-24，linux-kernel 邮件，https://lkml.indiana.edu/0505.3/0286.html。一类。存档 `H-61-lkml-0505-0286.txt` 第 18 行。

序列里列的补丁名依次是 tcp_infra、tcp_bic、tcp_westwood、hstcp、hybla、vegas、h-tcp(同一存档)。提交说明里没有写"为什么要做成可替换"，我没有查到 Hemminger 或 Miller 对此的原话。可以确认的是当时已经同时有 BIC、Westwood、Vegas、HighSpeed、Hybla、H-TCP、Scalable 七八个候选，且各自的代码写死在 tcp_input.c 里(见 2.4)。

今天的接口(7.0)：

> (b) a cong_control function, if the CC wants custom behavior and complete control of all congestion control behaviors.

意思是：算法要么提供 cong_avoid 函数，沿用核心 TCP 的"经典"处理；要么提供 cong_control 函数，自己完全接管所有拥塞控制行为。

来源：include/net/tcp.h，Linux 7.0，https://github.com/torvalds/linux/blob/v7.0/include/net/tcp.h。一类。存档 `H-45-v70-congestion-ops.txt` 第 20 行。

#### 2.3.4 2.6.16 到 2.6.19：CUBIC，以及默认从 BIC 换成 CUBIC

CUBIC 加入(2.6.16，提交日期 2006-01-03，作者日期 2005-12-13)：

> Replace existing BIC version 1.1 with new version 2.0. The main change is to replace the window growth function with a cubic function as described in:

意思是：用新的 2.0 版取代现有的 BIC 1.1。主要改动是把窗口增长函数换成三次函数。

来源：Stephen Hemminger，[TCP] BIC: CUBIC window growth (2.0)，https://github.com/torvalds/linux/commit/df3271f3361b61ce02da0026b4a53e63bc2720cb。一类。存档 `H-25-commit-cubic-v2.txt` 第 13 行。

2.6.16 之前一个星期，同一个人把 BIC 的"低利用率检测"删掉，原话：

> disables the low_utilization feature of BICTCP because it doesn't work in some cases. This patch removes it.

意思是：BIC 作者最新的版本把 low_utilization 这个功能关掉了，因为在一些情况下不管用，这个补丁把它删掉。

来源：Stephen Hemminger，[TCP] BIC: remove low utilization code.，2005-12-13，https://github.com/torvalds/linux/commit/018da8f44c066d5fc390011b8c953135f973b3a9。一类。存档 `H-26-commit-bic-low-util-removed.txt` 第 16 行。

换默认(2.6.19，2006-09-24)：

> Change default congestion control used from BIC to the newer CUBIC which it the successor to BIC but has better properties over long delay links.

意思是：默认的拥塞控制从 BIC 换成更新的 CUBIC。CUBIC 是 BIC 的后继，在长延迟链路上性质更好。("it the"是原文的笔误。)

来源：Stephen Hemminger，[TCP]: make cubic the default，2006-09-24，https://github.com/torvalds/linux/commit/597811ec167fa01c926a0957a91d9e39baa30e64。一类。存档 `H-23-commit-cubic-default.txt` 第 13 行。

用源码核对 2.6.18 和 2.6.19：2.6.18 的 Kconfig 说默认是 BIC：

> Nearly all users can safely say no here, and a safe default selection will be made (BIC-TCP with new Reno as a fallback).

意思是：几乎所有用户都可以回答"否"，系统会自动选一个安全的默认(BIC-TCP，以 new Reno 当退路)。

来源：Linux 2.6.18 的 net/ipv4/Kconfig(标签日期 2006-09-19)，https://github.com/torvalds/linux/blob/v2.6.18/net/ipv4/Kconfig。一类。存档 `H-36-v2618-kconfig-bic.txt` 第 20 行。

2.6.19(标签日期 2006-11-29)的 Kconfig 里已有"默认拥塞控制"选择菜单，缺省是 `default DEFAULT_CUBIC`(H-37-v2619-kconfig-default.txt，第 586 行附近的 `default DEFAULT_CUBIC` 和第 626 行 `default "cubic"`)。菜单本身是前一个提交加的：

> Change how default TCP congestion control is chosen. Don't just use last installed module, instead allow selection during configuration, and make sure and use the default regardless of load order.

意思是：改默认算法的选法：不再是"最后装的那个模块"，而是配置时选，并且不管模块装载顺序都用选定的默认。

来源：Stephen Hemminger，[TCP]: default congestion control menu，2006-09-24，https://github.com/torvalds/linux/commit/3d2573f7ebe507e372a23cdd3c8b03305d6e90aa。一类。存档 `H-24-commit-default-menu.txt` 第 13 行。

这条说明了一件细节：在这个菜单之前，默认是"最后装的模块"；所以换默认算法不是改一个常量，而是先把选法改了。

7.0 的 Kconfig 仍是 CUBIC 为默认，BIC 反而降成 `default m`(H-38-v70-kconfig-cubic-default.txt)，tcp_bic.c 到 7.0 没有被删。

#### 2.3.5 2.6.29：HyStart

> CUBIC integrates a new slow start algorithm, called HyStart.

意思是：CUBIC 里带了一个新的慢启动算法，叫 HyStart。

来源：tcp_cubic.c 文件头(CUBIC v2.3)，Linux 2.6.29，https://github.com/torvalds/linux/blob/v2.6.29/net/ipv4/tcp_cubic.c。一类。存档 `H-75-v2629-tcp-cubic-header.txt` 第 16 行。

文件头还引了出处：Sangtae Ha 和 Injong Rhee，"Taming the Elephants: New TCP Slow Start"，NCSU 技术报告 2008(同一存档)。提交是 Sangtae Ha 本人 2008-10-29 提交的，说明只有标题"[TCP] CUBIC v2.3"(H-31-commit-cubic-v23-hystart.txt)，2.6.29。没有存 HyStart 技术报告原文，所以"为什么需要 HyStart"这一条没有作者原话(只有 BBR 文章里提到 HyStart 靠"延迟增长"退出慢启动，见 H-63)。

#### 2.3.6 2.6.39：起步窗口 10 个包

> tcp: Increase the initial congestion window to 10.

意思是：提交标题，把起步拥塞窗口加到 10。提交说明里没有别的话；只有 Nandita Dukkipati 的 Acked-by(Google)。

来源：David S. Miller，2011-02-02，https://github.com/torvalds/linux/commit/442b9635c569fef038d5367a7acd906db4677ae1。一类。存档 `H-27-commit-iw10.txt` 第 11 行。

常量(7.0)：

> TCP initial congestion window as per rfc6928

意思是：7.0 的注释写明这个常量依据 RFC 6928。

来源：include/net/tcp.h，Linux 7.0，https://github.com/torvalds/linux/blob/v7.0/include/net/tcp.h。一类。存档 `H-41-v70-tcp-init-cwnd.txt` 第 13 行。下一行是 `#define TCP_INIT_CWND 10`(同一存档)。

之前的算法(2.6.38)按 MSS 在 2、3、4 个包之间选：

> return smss <= 1095 ? 4 : (smss > 2190 ? 2 : 3);

意思是：MSS 不大于 1095 取 4 个包，大于 2190 取 2 个包，其余取 3 个包。

来源：include/net/tcp.h，Linux 2.6.38，https://github.com/torvalds/linux/blob/v2.6.38/include/net/tcp.h。一类。存档 `H-42-v2638-rfc3390-packets.txt` 第 13 行。所以常见以太网 MSS 1460 时起步是 3 个包，这与 Google 论文说的"最多 4 个、常见 3 个"一致。

RFC 6928 的建议：

> This document proposes to raise the upper bound on TCP's initial window (IW) to 10 segments (maximum 14600 B).

意思是：这份文件建议把起步窗口的上限提到 10 个段(最多 14600 字节)。

来源：J. Chu、N. Dukkipati、Y. Cheng、M. Mathis，RFC 6928，2013-04，https://www.rfc-editor.org/rfc/rfc6928.txt。一类。存档 `H-50-rfc6928-iw10.txt` 第 125 行。

先后顺序：Linux 的提交(2011-02)早于 RFC(2013-04)，内核常量的注释后来才指向 RFC 6928；2011-02-05 的提交"tcp: Add reference to initial CWND ietf draft."先指向的是 IETF 草案(标题，说明里写"Suggested by Alexander Zimmermann")，我没有单独存这个提交。

起步窗口在 2.4 里的样子(2.4.0 预发行版)：

> Increase initial CWND conservatively: if estimated RTT is low enough (<20msec) or if we have some preset ssthresh. Numbers are taken from RFC1414.

意思是：保守地加大起步窗口：只有估计的往返时间足够低(小于 20 毫秒)或者已经有预设的 ssthresh 时才加大。数字取自 RFC1414(注释原文写的 1414，RFC 3390 的文件头写"Obsoletes: 2414"，所以应该是 RFC 2414，注释里是笔误，这一点没有另外核)。

来源：net/ipv4/tcp_input.c，Linux 2.4.0 预发行版(提交说明"add prerelease patch to get a 2.4.0")，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=13a80dffb74939e292b6e90e5d79dd26d577489f#net/ipv4/tcp_input.c。一类。存档 `H-14-v24pre-tcp-init-cwnd.txt` 第 9 行。

#### 2.3.7 3.2：PRR

> PRR avoids excessive window reductions and aims for the actual congestion window size at the end of recovery to be as close as possible to the window determined by the congestion control algorithm.

意思是：PRR(按比例降速)避免窗口减得过头，让恢复结束时实际的窗口尽量贴近拥塞算法算出来的窗口。

来源：Nandita Dukkipati，Proportional Rate Reduction for TCP，2011-08-21，3.2，https://github.com/torvalds/linux/commit/a262f0cdf1f2916ea918dc329492abb5323d9a6c。一类。存档 `H-28-commit-prr.txt` 第 15 行。

提交说明还说，这次"取代现有的 rate halving(窗口减半)算法"，并给出 IETF 草案和 IMC 2011 的论文《Improving TCP Loss Recovery》(同一存档)。RFC 6937 是 2013 年的 PRR 文件。

#### 2.3.8 4.9：BBR；4.13：内部 pacing

> BBR has significantly increased throughput and reduced latency for connections on Google's internal backbone networks and google.com and YouTube Web servers.

意思是：作者说 BBR 明显提高了 Google 内部骨干网以及 google.com、YouTube 服务器上连接的吞吐、降低了延迟。

来源：Neal Cardwell，tcp_bbr: add BBR congestion control，2016-09-19，4.9，https://github.com/torvalds/linux/commit/0f8782ea14974ce992618b55f0c041ef43ed0b78。一类。存档 `H-29-commit-bbr.txt` 第 18 行。

BBR 的发送节奏要靠 pacing：

> The primary control is the pacing rate: BBR applies a gain multiplier to transmit faster or slower than the observed bottleneck bandwidth.

意思是：BBR 的主要控制量是发送速率(pacing rate)，在测得的瓶颈带宽上乘一个增益，比它更快或更慢地发；拥塞窗口退居次要。

来源：同上，https://github.com/torvalds/linux/commit/0f8782ea14974ce992618b55f0c041ef43ed0b78。一类。存档 `H-29-commit-bbr.txt` 第 63 行。

BBR 论文的话：

> BBR must match the bottleneck rate, which means pacing is integral to the design and fundamental to operation—pacing_rate is BBR's primary control parameter.

意思是：BBR 必须和瓶颈的速率对齐，所以 pacing 是设计的一部分、运行的根本，pacing_rate 是 BBR 的主要控制参数。

来源：Cardwell 等，ACM Queue 2016，https://web.archive.org/web/2017/https://queue.acm.org/detail.cfm?id=3022184。一类。存档 `H-63-bbr-acmqueue-archive.txt` 第 93 行。

Kconfig 里的说明：

> It requires the fq ("Fair Queue") pacing packet scheduler.

意思是：BBR 需要 fq 这个做 pacing 的发包调度器。

来源：net/ipv4/Kconfig，Linux 7.0，https://github.com/torvalds/linux/blob/v7.0/net/ipv4/Kconfig。一类。存档 `H-40-v70-kconfig-bbr.txt` 第 20 行。

但 4.13 起 TCP 自己也能做 pacing：

> BBR congestion control depends on pacing, and pacing is currently handled by sch_fq packet scheduler for performance reasons,

意思是：BBR 依赖 pacing，而目前 pacing 因为性能原因由 sch_fq 调度器来做，

来源：Eric Dumazet，tcp: internal implementation for pacing，2017-05-16，4.13，https://github.com/torvalds/linux/commit/218af599fa635b107cfe10acf3249c4dfe5e4123。一类。存档 `H-48-commit-internal-pacing.txt` 第 13 行。

> This patch implements an automatic fallback to internal pacing.

意思是：这个补丁实现了自动退回到 TCP 内部 pacing。

来源：同上，https://github.com/torvalds/linux/commit/218af599fa635b107cfe10acf3249c4dfe5e4123。一类。存档 `H-48-commit-internal-pacing.txt` 第 25 行。

所以 Kconfig 里"需要 fq"的说法和 tcp_bbr.c 里的注释并不一致：

> NOTE: BBR might be used with the fq qdisc ("man tc-fq") with pacing enabled, otherwise TCP stack falls back to an internal pacing using one high

意思是：BBR 可以配 fq 调度器并打开 pacing 使用，否则 TCP 协议栈退回内部 pacing(这一句后面一行被截断，下一行没有存全)。

来源：net/ipv4/tcp_bbr.c，Linux 7.0，https://github.com/torvalds/linux/blob/v7.0/net/ipv4/tcp_bbr.c。一类。存档 `H-47-v70-bbr-fq-note.txt` 第 10 行。

BBR 还说自己不直接对丢包和延迟反应：

> The core algorithm does not react directly to packet losses or delays, although BBR may adjust the size of next send per ACK when loss is observed,

意思是：核心算法不直接对丢包或延迟反应，不过看到丢包时可能调整每个确认之后下一次发送的量，

来源：net/ipv4/tcp_bbr.c 文件头，Linux 7.0，https://github.com/torvalds/linux/blob/v7.0/net/ipv4/tcp_bbr.c。一类。存档 `H-46-v70-bbr-header.txt` 第 16 行。

"后续版本进没进主线"：7.0 的 tcp_bbr.c 里搜不到 bbr2、bbr3、bbrv 这几个字样，模块描述仍是 "TCP BBR (Bottleneck Bandwidth and RTT)"(本地命令查得，没有存档)。linux-git 里该文件 2016 到 2026 的提交标题都是 BBR 一代的修补和适配(没有"BBRv2/v3"的提交标题)。能确认的只有"7.0 里还是 BBR 一代"。BBR 的第二、三版是否在别的树里，这次没有去查，也没有一类资料。

#### 2.3.9 5.6：用 BPF 写拥塞算法

> This patch makes "struct tcp_congestion_ops" to be the first user of BPF STRUCT_OPS.  It allows implementing a tcp_congestion_ops in bpf.

意思是：这个补丁让 tcp_congestion_ops 成为 BPF STRUCT_OPS 的第一个使用者，可以用 BPF 实现一个拥塞算法。

来源：Martin KaFai Lau，bpf: tcp: Support tcp_congestion_ops in bpf，2020-01-08，5.6，https://github.com/torvalds/linux/commit/0baf26b0fcd74bbfcef53c5d5e8bad2b99c8d0d2。一类。存档 `H-30-commit-bpf-struct-ops.txt` 第 13 行。

作者讲了动机：

> There has been attempt to move the TCP CC to the user space (e.g. CCP in TCP).   The common arguments are faster turn around, get away from long-tail kernel versions in production...etc, which are legit points.

意思是：以前有人尝试把 TCP 拥塞控制搬到用户态(例如 CCP)，常见理由是迭代更快、摆脱生产环境里长尾的旧内核版本，这些都是有道理的。

来源：同上，https://github.com/torvalds/linux/commit/0baf26b0fcd74bbfcef53c5d5e8bad2b99c8d0d2。一类。存档 `H-30-commit-bpf-struct-ops.txt` 第 24 行。

### 2.4 当时放弃了哪些做法

结论：找到的有这几个：(1) 2.0 前后的"窗口减半"和 2.1.x 里的 Vegas 开关，都在 2.2 前被改掉；(2) 2.1.x 的"两种算法用一个 sysctl 切换"，是更早的可替换尝试，2.1.92 前被删成只剩一种；(3) 2004 年 BIC 写死在 tcp_input.c 里用 sysctl 开关，一年后改成模块；(4) Vegas 在 2.6.8 前被一度默认开又当天关回；(5) BIC 的 low_utilization 部分被删；(6) 把拥塞算法搬去用户态(CCP)，被 BPF 的办法取代，但只有提交说明里一句话。Vegas 这类看延迟的算法为什么一直没成默认，没有找到 Linux 当事人的原话。

事实 1：2.1.8 的 Vegas 开关(Linux 里最早的"两种算法选一种")。

> TCP slow start and congestion avoidance in two flavors: RFC 1122 and TCP Vegas.

意思是：慢启动和拥塞避免有两种做法：RFC 1122 的和 TCP Vegas 的。

来源：net/ipv4/tcp_input.c，Linux 2.1.8(1996-11-09)，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=1077027158c2c39847470412d157e95714e62bd9#net/ipv4/tcp_input.c。一类。存档 `H-69-v218-vegas-sysctl-default1.txt` 第 19 行。

同一段还写着开关的初值是 1：

> int sysctl_tcp_vegas_cong_avoidance = 1;

意思是：2.1.8 里 Vegas 开关默认是开。

来源：同上，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=1077027158c2c39847470412d157e95714e62bd9#net/ipv4/tcp_input.c。一类。存档 `H-69-v218-vegas-sysctl-default1.txt` 第 16 行。

作者对自己的实现很不放心：

> Warning: This code is a scratch implementation taken from the paper only.

意思是：警告：这段代码是只照论文临时写出来的。(下一行："他们发布的代码似乎比最初的规范改进了好几处"。)

来源：同上，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=1077027158c2c39847470412d157e95714e62bd9#net/ipv4/tcp_input.c。一类。存档 `H-69-v218-vegas-sysctl-default1.txt` 第 36 行。

2.1.11(1996-11-18)把默认关掉：

> int sysctl_tcp_cong_avoidance = 0;

意思是：开关改名叫 tcp_cong_avoidance，默认 0，也就是走 Jacobson 那种(代码里叫 vanj)。

来源：net/ipv4/tcp_input.c，Linux 2.1.11，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=e96fe19345bd313812be8ebc7a5a157782d0a558#net/ipv4/tcp_input.c。一类。存档 `H-70-v2111-cong-avoid-default0.txt` 第 13 行。

2.1.8 和 2.1.11 的提交说明只是"Import 版本号"，没有作者和理由，没查到是谁加的 Vegas、为什么 3 天后改默认。2.1.92 之前的 2.1.92pre2 里还有一张函数表，用开关选 `tcp_cong_avoid_vanj` 或 `tcp_cong_avoid_vegas`(H-71-v2192pre2-sysctl-switch.txt)；2.1.92 里只剩单个 `tcp_cong_avoid` 函数(H-72-v2192-cong-avoid-single.txt)。Linus 的 2.1.92 说明里只提到：

> Thanks especially to David Miller who has been doing a great job of getting the TCP stack from its problems just a few weeks ago to really shining new heights.

意思是：特别感谢 David Miller，他把 TCP 协议栈从几周前的问题状态弄到了很好的状态。

来源：Linus Torvalds，Linux 2.1.92 - Feature Freeze，1998-04-02(目录页日期)，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=9a707a5aeccd676801a0ebce0d8e11b2c6f04634。一类。存档 `H-73-v2192-freeze-message.txt` 第 15 行。

这段话没提 Vegas；Vegas 被删是我用源码对比得出的，删的理由没查到。

事实 2：2004 年 Miller 在提交说明里说 Vegas 是"十几年前 2.3.x 内核里的一个老 hack 的移植"，但按 linux-old 的源码，Vegas 最早出现在 2.1.8，不是 2.3.x：

> A forward port of an old 2.3.x kernel hack done years ago.

意思是：把几年前做的一个老的 2.3.x 内核 hack 往前移植过来。

来源：David S. Miller，[TCP]: Add vegas congestion avoidance support.，2004-04-21，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=16a76bdbafd6c681dd15419183308bba1dd58063。一类。存档 `H-35-commit-vegas-add.txt` 第 13 行。

这条和源码不一致，写在第 7 节。

事实 3：Vegas 默认开又关回(2004-06-15，同一天)。提交说明没有理由(见 2.3.2)。7.0 的 Kconfig 对 Vegas 的描述：

> TCP Vegas should provide less packet loss, but it is not as aggressive as TCP Reno.

意思是：Vegas 应该丢包更少，但没有 TCP Reno 那么"激进"(抢带宽的力度小)。

来源：net/ipv4/Kconfig，Linux 7.0，https://github.com/torvalds/linux/blob/v7.0/net/ipv4/Kconfig。一类。存档 `H-39-v70-kconfig-vegas.txt` 第 14 行。这一句是 Linux 里唯一的、对 Vegas 不够"激进"的说法，但没有说"所以不做默认"。

学术上的说法，来自 Berkeley 的 Mo 等人 1998 年的论文，他们引述了另一组人的测量：

> does not receive a fair share of bandwidth, i.e., TCP Reno connections receive about 50 percent higher bandwidth.

意思是：Vegas 和 Reno 连接竞争时拿不到公平的份额，Reno 连接多拿约 50% 的带宽。(这是论文引述 Ahn 等人的观察，原话在这句之前，是"他们观察到 TCP Vegas 与其他 TCP Reno 连接竞争时"。)

来源：Jeonghoon Mo、Richard La、Venkat Anantharam、Jean Walrand，Analysis and Comparison of TCP Reno and Vegas，1998-07，https://www.sfu.ca/~ljilja/ENSC835/Spring02/Assignments/papers/vegas.pdf。一类(论文作者本人写的，但不是 Linux 当事人)。存档 `H-66-mo-vegas-reno-1998.txt` 第 32 行。

对照 Vegas 论文自己的结论(作者 Brakmo、Peterson，1995)：

> that Vegas does not adversely affect Reno’s throughput.

意思是：Vegas 不会损害 Reno 的吞吐。

来源：Lawrence Brakmo、Larry Peterson，TCP Vegas: End to End Congestion Avoidance on a Global Internet，IEEE JSAC 1995，https://cs.princeton.edu/courses/archive/fall06/cos561/papers/vegas.pdf。一类。存档 `H-62-vegas-paper-1995.txt` 第 984 行。

所以两边的说法不一样：Vegas 作者说它不亏待 Reno(他们的模拟)，Mo 等人和他们引的 Ahn 等人的测量说 Vegas 吃亏。这两条都不是 Linux 内核作者写的，不能说成 Linux 不默认 Vegas 的原因。

BBR 文章里对延迟类算法的说法：

> BBR is more robust in discovering available bandwidth, since it does not exit the search upon packet loss or (as in CUBIC's Hystart10) delay increases.

意思是：BBR 找可用带宽更稳，因为它不会因为丢包、或者(像 CUBIC 的 HyStart 那样)因为延迟变大就退出探测。

来源：Cardwell 等，ACM Queue 2016，https://web.archive.org/web/2017/https://queue.acm.org/detail.cfm?id=3022184。一类。存档 `H-63-bbr-acmqueue-archive.txt` 第 217 行。

事实 4：Westwood、H-TCP、Scalable、HighSpeed、Hybla 等一批：同日(2005-06-23)和 Vegas、BIC 一起以模块加入(H-22 存了 BIC 的提交，其余几个提交只在时间表里列了作者和日期，说明没有逐个存档)。它们到 7.0 都还在，只是 Kconfig 里 `default n` 或 `default m`：Westwood、H-TCP 是 `default m`；HighSpeed、Hybla、Vegas 是 `default n`(H-38，H-39；HighSpeed、Hybla 的 Kconfig 在 H-38 之外，没有单独存档，值得补查)。没有找到"为什么没成默认"的当事人原话，只有 Kconfig 里每个算法的简介。BIC 本身没被删，到 7.0 还在。

事实 5：Hemminger 对 BIC 的 low_utilization 的处理(见 2.3.4)，原话是"在某些情况下不管用"。

### 2.5 留下什么遗憾

结论：(1) cwnd 的单位在 2.1.92 就改成了定点数，但 2.2/2.4 的代码里仍有"窗口涨到超过接收窗口很多倍怎么办"这类没解决的 FIXME；(2) 2004 年默认算法的选择是靠 sysctl，2006 年才有"配置时选默认"的菜单；(3) 起步窗口的数字注释写错 RFC 编号；(4) BBR 要求 fq 的说明和代码不一致；(5) CUBIC 的"默认"和 BIC 的"默认"在不同文章里写的年份不一样。

事实 1：2.1.92 里留着的 FIXME。

> FIXME: What happens when the congestion window gets larger than the maximum receiver window by some large factor

意思是：FIXME：拥塞窗口比接收方最大窗口大很多倍的时候会怎样？

来源：net/ipv4/tcp_input.c，Linux 2.1.92，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=9a707a5aeccd676801a0ebce0d8e11b2c6f04634#net/ipv4/tcp_input.c。一类。存档 `H-72-v2192-cong-avoid-single.txt` 第 7 行。

事实 2：默认算法的选法(2.3.4 里那句"不是最后装的模块")在 2006-09 才改。

事实 3：2.4 的起步窗口注释写 RFC1414(2.3.6)。

## 3 外面的源头

- 慢启动：Jacobson 1988。引文见 2.1 事实 6 之后一条；脚注里说 1987 年 2 月在 IETF 会议上讲时叫 soft-start，1987 年 3 月由 John Nagle 改称 slow-start：

> The name slow-start was coined by John Nagle in a message to the IETF mailing list in March, ’87.

意思是：slow-start 这个名字是 John Nagle 1987 年 3 月在 IETF 邮件列表里的一封邮件里起的。

来源：Van Jacobson，Congestion avoidance and control，1988，脚注 2，https://ee.lbl.gov/papers/congavoid.pdf。一类。存档 `H-49-jacobson-1988-congavoid.txt` 第 158 行。

- 起步窗口 2 到 4 个包：RFC 3390(2002)，RFC 5681 重述；RFC 6928 把上限提到 10 个包。RFC 6928 摘要：

> This document proposes an experiment to increase the permitted TCP initial window (IW) from between 2 and 4 segments, as specified in RFC 3390, to 10 segments

意思是：这份文件建议做一个实验，把允许的 TCP 起步窗口从 RFC 3390 规定的 2 到 4 个段提高到 10 个段。

来源：RFC 6928，2013-04，https://www.rfc-editor.org/rfc/rfc6928.txt。一类。存档 `H-50-rfc6928-iw10.txt` 第 23 行。

- BIC、CUBIC：NCSU 的 Injong Rhee 组；Hemminger 把代码从 Web100(2.4 的补丁)移植到 2.6(H-32 提交说明："The original code was for web100 (2.4)")。
- HyStart：Ha、Rhee，NCSU 技术报告 2008，没存档。
- Vegas：Brakmo、Peterson，1994 年技术报告、1995 年 JSAC 论文。
- BBR：Cardwell、Cheng、Gunn、Yeganeh、Jacobson，ACM Queue 2016(H-63)。
- PRR：RFC 6937(2013-05)，Linux 的实现早于 RFC(提交说明里引的是 IETF 草案)。

## 4 线索核对

| 线索编号 | 线索说的 | 结果 | 凭据 |
|---|---|---|---|
| H1 | BIC：Xu、Harfoush、Rhee，INFOCOM 2004；Linux 2.6.8 起默认 | 对。论文作者、INFOCOM 2004 对(论文页头)；2.6.8 起默认对：2.6.7 的源码里 tcp_bic 无初值，2.6.8 里 `= 1`；作者自己的论文也写 2.6.8。提醒：RFC 8312 写"2005 年"，与源码不符。另外 2.6.6 起 BIC 就有了，只是 2.6.8 前默认是关的 | H-56 开头，H-44，H-43，H-33，H-55，H-59 |
| H2 | 可替换框架：Stephen Hemminger，2.6.13(2005) | 对。作者 Hemminger，提交日期 2005-06-23，进 2.6.13(目标 2.6.13 的邮件；标签日期 2005-08-28) | H-21，H-61 |
| H3 | CUBIC 2.6.19(2006)起默认；论文 Ha、Rhee、Xu，2008；HyStart 2.6.29 | 对。2.6.19 的 Kconfig 默认 CUBIC，2.6.18 默认 BIC；提交日期 2006-09-24。论文作者和年份对(SIGOPS OSR 2008-07)。HyStart 在 CUBIC v2.3 里，2.6.29，提交 2008-10-29。补充：CUBIC 模块在 2.6.16 就加进来了(提交日期 2006-01-03)，2.6.19 才成默认 | H-36，H-37，H-23，H-55，H-75，H-31，H-25 |
| H4 | 起步 10 个包：Dukkipati 等 2010 年论文；Linux 2.6.39(2011)；RFC 6928(2013) | 对。论文 CCR 2010，作者含 Dukkipati 等 8 人；提交 2011-02-02，进 2.6.39(describe)；RFC 6928 是 2013-04，作者是 Chu、Dukkipati、Cheng、Mathis，第一作者是 Chu 不是 Dukkipati | H-57，H-27，H-50 |
| H5 | BBR：Cardwell、Cheng、Gunn、Yeganeh、Jacobson，ACM Queue 2016；Linux 4.9 | 对。ACM Queue 2016 的作者列表有这五人(没单独核作者行，BBR 文章致谢里写了 Jacobson 的名字)；提交 2016-09-19，进 4.9(describe：v4.9-rc1) | H-29，H-63 |
| H6 | BPF 拥塞算法：5.6(2020)，Martin KaFai Lau | 对。提交 2020-01-08，describe：v5.6-rc1 | H-30 |
| H7 | PRR：RFC 6937，Linux 3.2 | 对。提交 2011-08-21，describe：v3.2-rc1；RFC 6937 存了档但没逐条核 | H-28，H-52-rfc6937-prr.txt |

范围里的另外几条：

1. "1.0 的 tcp.c 有没有拥塞控制"：有。1.0 里已经有 ssthresh、慢启动和拥塞避免(H-06，H-07)；最早的窗口(没有 ssthresh)在 0.98，带 ssthresh 的在 0.99.14 的 alpha 版 x 里，慢启动是谁加的没查到。
2. "2.2 到 2.4 的状态"：2.2.0 有 Reno 风格的快速重传/快速恢复和 fackets_out(H-12)；2.4.0 预发行版有起步窗口函数 tcp_init_cwnd(H-14)。2.4 里 SACK、FACK 的细节这次没有展开。
3. "BIC 换成 CUBIC：为什么换"：当事人原话见 2.3.4(Hemminger 提交说明)和 RFC 8312(作者 Ha、Rhee、Xu 等)：

> CUBIC uses a similar window increase function as BIC-TCP and is designed to be less aggressive and fairer to Standard TCP in bandwidth usage than BIC-TCP while maintaining the strengths of BIC-TCP such as stability, window scalability, and RTT fairness.

意思是：CUBIC 用和 BIC-TCP 相似的窗口增长函数，设计得比 BIC-TCP 更不激进、对标准 TCP 更公平，同时保留 BIC-TCP 的稳定、窗口可扩展、往返时间公平这些优点。

来源：L. Xu、S. Ha、I. Rhee、V. Goel、L. Eggert，RFC 8312，CUBIC for Fast Long-Distance Networks，2018-02，https://www.rfc-editor.org/rfc/rfc8312.txt。一类(作者本人写的 RFC)。存档 `H-59-rfc8312-cubic.txt` 第 147 行。

## 5 回填前面文章的待核项

待核 33：前两遍 write 当场发的 14480 字节，就是拥塞窗口起步的 10 个包。

- 内核常量：Linux 7.0 里 `TCP_INIT_CWND` 是 10(H-41 第 2 行起)，取起步窗口的函数 `tcp_init_cwnd` 在没有路由上设置的 initcwnd 时就用这个常量：

> if (!cwnd) cwnd = TCP_INIT_CWND;

意思是：没有设置 initcwnd 时，起步窗口取 TCP_INIT_CWND(10)。

来源：net/ipv4/tcp_input.c，Linux 7.0，https://github.com/torvalds/linux/blob/v7.0/net/ipv4/tcp_input.c。一类。存档 `H-67-v70-tcp-init-cwnd-func.txt` 第 22 行。

- 常量是哪次提交定的：2011-02-02，David Miller，"tcp: Increase the initial congestion window to 10."，Nandita Dukkipati 签认(H-27)；2.6.39(标签日期 2011-05-18)。提交说明只有标题，没有理由；理由在 Google 的论文和 RFC 6928(H-57，H-50)。
- 14480 = 10 × 1448：RFC 6928 写的上限是 14600 字节(10 × 1460，H-50)，1448 是 MSS 1460 减去 12 字节的时间戳选项，这个算法的出处我没有单独存档。能确认的只有：起步 10 个包这个常量存在；这一遍 write 当场发 14480 字节与"10 个 1448 字节的包"数字吻合；"当场发的量就是由起步窗口限制的"这一点，这些存档证明不了，仍然只是吻合。

## 6 没查到的

- 0.99.14x 里加 ssthresh 和 Jacobson 慢启动的具体作者；文件头只有"Charles Hedrick: TCP fixes"，无法对应到这一段。alpha 版的发布日期。
- 2.1.8 加入 Vegas 的作者、理由；2.1.11 改默认的理由；2.1.92 删掉 Vegas 的理由。
- Hemminger 或 Miller 对"为什么做成可替换框架"的原话。
- Vegas、Westwood、H-TCP、Scalable 等为什么没成默认：没有 Linux 当事人的原话。
- HyStart 的技术报告原文(没存)，因此"为什么要 HyStart"没有作者原话。
- BBR 的后续版本(v2、v3)是否进了主线的一类资料；只确认 7.0 里还是一代。
- 4.x 以后 ssthresh、窗口减小的细节(PRR 之外)没有展开；BBR 的 RFC 草案、BBR 的第二篇论文没查。
- ACM Queue 的 BBR 文章是从 web.archive.org 的快照存的，作者行没有逐条核。
- 起步窗口 2011 年提交之前的邮件讨论(netdev)没有查。

## 7 和常见说法不一样的

1. 常说 BIC 在 2.6.8 之后默认。查证的结果和这句话一致(2.6.8 的源码和论文都写 2.6.8)；但 RFC 8312 写的是"2005 年"。两边都记在这里：RFC 8312 说 BIC 在 2005 年被 Linux 选作默认，源码和 CUBIC 论文说 2004 年的 2.6.8。
2. 常见"Linux 1.0 没有拥塞控制/Linux 的拥塞控制是 2.6 才有"。实际 1.0 就有 Jacobson 慢启动；2.1.8(1996)里甚至有过 Vegas 开关。
3. 2004 年 Miller 提交 Vegas 时说"移植自 2.3.x 的老 hack"，但 2.1.8 就已有 Vegas，2.1.92 删掉了，2.2.0 和 2.4.0 都没有，所以不是"2.3.x"。(我没有查 2.3.x 里是否有第二份 Vegas 代码，只是 2.2.0 和 2.4.0 预发行版的 grep 都没有。)
4. 常说"CUBIC 2.6.19 起成为默认"，没错，但 CUBIC 在 2.6.16 就进了内核；2.6.18 的 Kconfig 里 CUBIC 是 `default m`，BIC 是 `default y`。
5. 常见把 RFC 6928 当成 Linux 改起步窗口的依据。时间上 Linux 的改动(2011-02)早于 RFC 6928(2013-04)，当时引的是 IETF 草案(2011-02-05 提交)。
6. 2.4 起步窗口的注释写 RFC1414，应为 RFC 2414(RFC 3390 的文件头写 Obsoletes: 2414)。

## 8 给别的零件的线索

- 零件 L(网卡一侧合并、多核分包)：BBR 的 pacing 与 TSO 大小：提交 218af599fa63(2017-05-16，内部 pacing)、tcp_bbr.c 里 `bbr->tso_segs_goal` 的删除提交 71abf467bb63(2018-02-28)。
- 零件 K(小包合并)：提交 `2b4636a5f8ca`、`b5ccd0733748`(2011 年 tcp_cubic 对 HyStart 的修补)是 2011 年对 tcp_cubic 的修补(只看了标题，没读内容)。
- 零件 G(重传)：RACK、early retransmit：提交 eed530b6c676(2012-05-02，early retransmit)；2.2.0 的 tcp_fast_retrans 与 fackets_out(H-12)。
- 零件 I(缓冲区)：2010-12-20 提交 356f039822b8 "TCP: increase default initial receive window."(Dukkipati)，与起步窗口 10 配套，起步接收窗口的来历。
- 零件 B/C：2.1.x 的 sock 结构里 cong_window、basertt 字段(include/net/sock.h)，历史上这些字段后来搬到 tcp_opt/tcp_sock 里。

## 9 存档清单

| 存档文件名 | 网址 | 是什么 | 一类/二类/三类 |
|---|---|---|---|
| H-01-v098-sock-cong-init.txt | linux-old 0.98 net/tcp/sock.c | 0.98 连接初始化(cong_window=1) | 一类 |
| H-02-v098-tcp-cong-halve.txt | linux-old 0.98 net/tcp/tcp.c | 0.98 超时重传(窗口减半) | 一类 |
| H-03-v099-14x-retransmit-ssthresh.txt | linux-old 0.99.14x tcp.c | 加 ssthresh | 一类 |
| H-04-v099-14x-ack-slowstart.txt | linux-old 0.99.14x tcp.c | 慢启动、拥塞避免 | 一类 |
| H-05-v099-14w-retransmit-before.txt | linux-old 0.99.14w tcp.c | 加之前的状态(V-J 注释) | 一类 |
| H-06-v10-tcp-ack-slowstart.txt | linux-1.0 tcp.c | 1.0 的慢启动 | 一类 |
| H-07-v10-tcp-retransmit.txt | linux-1.0 tcp.c | 1.0 的重传处理 | 一类 |
| H-08-v20-tcp-input-header.txt | linux-2.0 tcp_input.c 文件头 | 作者列表 | 一类 |
| H-09-v20-tcp-input-slowstart.txt | linux-2.0 tcp_input.c | 2.0 的慢启动 | 一类 |
| H-10-v20-tcp-input-fastretrans.txt | linux-2.0 tcp_input.c | 2.0 的快速重传 | 一类 |
| H-11-v22-tcp-input-header.txt | linux-2.2.0 tcp_input.c 文件头 | 作者列表 | 一类 |
| H-12-v22-tcp-fast-retrans.txt | linux-2.2.0 tcp_input.c | 快速重传/恢复 | 一类 |
| H-13-v22-tcp-cong-avoid.txt | linux-2.2.0 tcp_input.c | 拥塞避免 | 一类 |
| H-14-v24pre-tcp-init-cwnd.txt | linux-old 2.4.0 预发行 | 起步窗口函数 | 一类 |
| H-15-v24pre-tcp-input-header.txt | linux-old 2.4.0 预发行 | 文件头 | 一类 |
| H-16-v24pre-tcp-cong-avoid.txt | linux-old 2.4.0 预发行 | 拥塞避免 | 一类 |
| H-17 到 H-20, H-74 | cdn.kernel.org 各系列目录页 | 发布日期 | 二类(目录页日期) |
| H-21 到 H-35 | GitHub 提交页 / 历史仓库提交 | 各次提交说明和改动清单 | 一类 |
| H-36 到 H-45, H-67 | GitHub 各版本文件 | Kconfig、tcp.h、tcp_input.c 片段 | 一类 |
| H-46, H-47 | GitHub tcp_bbr.c 7.0 | BBR 文件头和 fq 说明 | 一类 |
| H-48 | GitHub 提交页 | 内部 pacing | 一类 |
| H-49 | ee.lbl.gov congavoid.pdf | Jacobson 1988 | 一类 |
| H-50, H-51, H-52, H-53, H-54, H-59 | rfc-editor.org | RFC 6928、5681、6937、3390、2581、8312 | 一类 |
| H-55 | 普林斯顿课程页副本 | CUBIC 论文 2008 | 一类 |
| H-56 | Emory 课程页副本 | BIC 论文(会前版本) | 一类 |
| H-57 | developers.google.com | 起步窗口论文 2010 | 一类 |
| H-58 | rfc-editor.org | RFC 9438(没引用) | 一类 |
| H-60, H-61, H-64, H-65 | lwn.net、lkml 存档 | Hemminger 2005 年的邮件转载 | 二类(邮件原文，转载页) |
| H-62 | 普林斯顿课程页副本 | Vegas 论文 1995 | 一类 |
| H-63 | web.archive.org 的 ACM Queue 快照 | BBR 文章 2016 | 一类 |
| H-66 | sfu.ca 课程页副本 | Mo 等 Reno/Vegas 论文 1998 | 一类 |
| H-68, H-73, H-76, H-77 | 历史仓库提交 | Linus 的发布说明 | 一类 |
| H-69 到 H-72 | 历史仓库 | 2.1.x 的 Vegas 开关 | 一类 |
| H-75 | GitHub tcp_cubic.c 2.6.29 | HyStart 文件头 | 一类 |
