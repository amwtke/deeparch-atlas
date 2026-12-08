# 零件 D：三个入口(系统调用 / 软中断 / 定时器)，加上硬件中断和成批收包(NAPI) 的来历（调研记录）

说明：下面"仓库查询"指对本地 `linux-old` / `linux-bk` / `linux-git` 的 `git log -S`、`git describe` 等命令的结果。这类结果没有存档，只在时间表和"没查到"里用来定版本，不用作引文。引文都来自 `pages/` 里的存档。

## 1 时间表

| 时间 | 内核版本 | 谁 | 改了什么 | 凭据 |
|---|---|---|---|---|
| 1992-09-29 | 0.98 | 文件里没有作者署名(见第 6 节) | 网卡驱动的中断处理函数里就把包收下、排队、并直接调用协议处理函数，没有"下半部" | `D-14-v098-dev-rint.txt`、`D-15-v098-we-interrupt.txt` |
| 1992-12-13 到 1994-03-14 | 0.99 到 1.0 | 没查到 | 出现下半部 `INET_BH`：驱动调 `netif_rx` 把包放进全机唯一的 `backlog` 队列并 `mark_bh(INET_BH)`，`inet_bh` 稍后取出处理。`INET_BH` 在 linux-old 里首次出现于 0.99(仓库查询)，`netif_rx` 首次出现于 0.99.13(仓库查询) | `D-16-v10-netif-rx.txt`、`D-17-v10-inet-bh.txt`、`D-30-v10-ret-from-sys-call.txt` |
| 1994-12-15 | 1.1.73 | Alan Cox | `backlog` 上限从 100 改成 300 | `D-40-v1173-backlog-300.txt` |
| 1996-06-09 | 2.0.0 | 没查到 | `INET_BH` 改名 `NET_BH`，结构不变，处理循环没有上限 | `D-23-v20-netif-rx.txt`、`D-24-v20-net-bh.txt` |
| 1997-11-30 | 2.1.68 | Alexey Kuznetsov(dev.c 文件头在这一版加了他的名字，仓库查询) | `net_bh` 开始限制一次运行不超过约 1 个时钟节拍，让别的下半部有机会跑；`backlog_size` 换成 `backlog.qlen` | `D-27-v22-net-bh.txt`；版本日期 `Y-49-kernelorg-dir-v21.txt` 第 285 行 |
| 1999-01-25 | 2.2.0 | 没查到 | 全机同一时刻只有一个下半部在跑，源码注释写明 | `D-28-v22-softirq-c.txt`、`D-31-v22-do-irq-tail.txt` |
| 1999-03-10 到 03-13 测试，1999-04 公布 | (2.2.2) | Mindcraft，Microsoft 出资 | 四 CPU、四块网卡，NT 比 Linux 快 2.5 倍(文件服务)和 3.7 倍(网页服务) | `D-01-mindcraft-report-pdf.txt` |
| 1999-08 到 1999-09 | 2.3.15 之后 | Kuznetsov(补丁说明)，补丁来自 David Miller 的 Ultra 版 | softnet 补丁系列：先把收发包拆开，再改成 softirq，再把老下半部改成 tasklet | `D-09-lwn-readme-softnet.txt`；2.3.15 日期 `Y-05-kernelorg-dir-v23.txt` 第 72 行 |
| 2000-02-10 | 2.3.43 | Kuznetsov、Miller | 每个 CPU 一份 `softnet_data`，一个 CPU 一个收包队列，`NET_RX_SOFTIRQ` | `Y-35`、`Y-36`、`Y-37`、`Y-39`、`Y-68`(Y 的存档) |
| 2001-05-26 | 2.4.5 | Ingo Molnar 报告 | 发现软中断被推迟最长 140 毫秒 | `D-45-lkml-molnar-softirq-bug-0532.txt` |
| 2001-07(2.4.6 与 2.4.7 之间) | 2.4.7-pre5 | Andrea Arcangeli(补丁)，Linus Torvalds 合入 | 加入每个 CPU 一个的 `ksoftirqd` 内核线程；David Miller 当时公开反对 | `D-42-bk-ksoftirqd-commit.txt`、`D-46-lkml-miller-vs-ksoftirqd-0710.txt`、`D-47-lkml-andrea-ksoftirqd-0724.txt` |
| 2002-03-13 | 2.5.7(标签日期 2002-03-17) | David Miller 合入，作者 Jamal Hadi Salim、Robert Olsson、Alexey Kuznetsov | NAPI：关网卡接收中断、软中断里轮询 | `D-41-bk-napi-commit.txt` |
| 2002-09-28 | 2.5.40(标签日期 2002-09-30) | Ingo Molnar | 删除老的下半部机制，定时器改为每个 CPU 一个 tasklet，不再和别的下半部互斥 | `D-43-bk-smptimers-commit.txt` |
| 2002-11-16 | 2.5.48(标签日期 2002-11-17) | Matthew Wilcox | 定时器从 tasklet 改成软中断 `TIMER_SOFTIRQ` | `D-44-bk-timer-softirq-commit.txt` |
| 2002-11-28 | 2.4.20 | (2.4 维护者 Marcelo，见 Y) | NAPI 出现在 2.4.20 的源码里 | `D-58-v2420-dev-c-napi.txt`；日期 `Y-06-kernelorg-dir-v24.txt` 第 32 行(ChangeLog-2.4.20 页面日期 28-Nov-2002) |
| 2005-06-23 | 2.6.13(标签日期 2005-08-28) | Stephen Hemminger | 把"一次软中断最多处理几个包"从 `netdev_max_backlog` 里分出来，起名 `netdev_budget` | `D-56-git-netdev-budget.txt` |
| 2013-06-10 | 3.11 | Eliezer Tamir | 套接字层直接轮询网卡队列(最初叫 low latency socket poll，后改名 busy poll) | `D-54-git-busy-poll-first.txt` |
| 2021-02-08 | 5.12 | Wei Wang | 允许 NAPI 轮询放进专用内核线程跑 | `D-55-git-threaded-napi.txt` |

## 2 五个问题

### 2.1 原来是什么样

结论：Linux 最早的网络收包完全在硬件中断里做完；1.0 之前改成"中断里只排队，协议处理稍后作为下半部执行"，这个结构一直用到 2.2，而且全机只有一个队列、同一时刻只有一个 CPU 能跑这段处理。

下面按版本把"网卡收到包以后，到 TCP 处理函数被调用之前"的每一步列出来。每个阶段回答五件事：硬件中断里做了什么、协议处理由谁触发、全机同时跑几个、队列在哪、一次最多处理多少个。

**0.98(1992-09-29)：全在硬件中断里**

驱动(例子是 WD8003 网卡的 `we.c`)的中断函数 `wd8003_interrupt` 在发现"收到包"后调用 `wd_rcv`，`wd_rcv` 再调用 `dev_rint`。`dev_rint` 先把包拷进一块内存挂到该网卡自己的 `dev->backlog` 链表，再取一个出来，调用协议的处理函数 `ptype->func`。整个过程都在这个中断函数里。

> sti(); /* this could take a long time, we should have interrupts on. */

意思是：(中断处理函数里的)注释，这段可能很久，应该打开中断。

来源：Linux 0.98 `net/tcp/we.c`，1992-09-29(日期取自提交标题 "Linux-0.98 (September 29, 1992)")，https://cdn.kernel.org/pub/linux/kernel/Historic/linux-0.98.tar.gz#net/tcp/we.c 。一类。存档 `D-15-v098-we-interrupt.txt` 第 82 行。

> /* this routine now just gets the data out of the card and returns.

意思是：`dev_rint` 前面的注释：这个函数现在只负责把数据从网卡里取出来然后返回。

来源：Linux 0.98 `net/tcp/dev.c`，同上。一类。存档 `D-14-v098-dev-rint.txt` 第 5 行。

> /* now add it to the dev backlog. */

意思是：把包加进这个网卡的 backlog 队列。

来源：同上。一类。存档 `D-14-v098-dev-rint.txt` 第 59 行。

> ptype->func (skb2, dev, ptype);

意思是：调用协议处理函数(这是同一个 `dev_rint` 里的代码，说明取出来以后直接处理)。

来源：同上。一类。存档 `D-14-v098-dev-rint.txt` 第 143 行。

0.98 的五项：硬件中断里做了收包、排队、协议处理全部；协议处理由中断函数自己调用；0.98 没有 SMP，同时只有一个；队列是每块网卡一个 `dev->backlog`；循环到网卡里没有包为止，没有上限(这一条是读代码得出，没有现成的原话)。

**1.0(1994-03-14)：中断里只排队，下半部处理**

> * Receive a packet from a device driver and queue it for the upper
> * (protocol) levels.  It always succeeds.

意思是：从设备驱动接收一个包，放进队列交给上层(协议层)；这个函数一定成功。

来源：Linux 1.0 `net/inet/dev.c` 的 `netif_rx` 注释，https://cdn.kernel.org/pub/linux/kernel/v1.0/linux-1.0.tar.gz#net/inet/dev.c 。一类。存档 `D-16-v10-netif-rx.txt` 第 6 到 7 行。

> /* If any packet arrived, mark it for processing. */
>   if (backlog != NULL) mark_bh(INET_BH);

意思是：只要来了包，就标记"下半部需要处理"。

来源：同上。一类。存档 `D-16-v10-netif-rx.txt` 第 20 到 21 行。

标记以后，下半部什么时候跑？1.0 的系统调用返回和中断返回的公共出口 `ret_from_sys_call` 里检查：

> ret_from_sys_call:
> 	cmpl $0,_intr_count
> 	jne 2f
> 	movl _bh_mask,%eax
> 	andl _bh_active,%eax
> 	jne handle_bottom_half

意思是：从系统调用(或中断)返回时，如果不在中断里(`_intr_count` 为 0)，并且有被标记且没被屏蔽的下半部，就去执行下半部。

来源：Linux 1.0 `kernel/sys_call.S`，https://cdn.kernel.org/pub/linux/kernel/v1.0/linux-1.0.tar.gz#kernel/sys_call.S 。一类。存档 `D-30-v10-ret-from-sys-call.txt` 第 32 到 37 行。

这说明下半部跑在"碰巧从内核出去的那个任务的时间里"，和处理的包属于谁无关。`inet_bh` 自己用一个"正在忙"标志保证同一时刻只有一个：

> /* Atomically check and mark our BUSY state. */
>   if (set_bit(1, (void*)&in_bh))
>       return;

意思是：原子地检查并标记"忙"；如果已经忙，直接返回。

来源：Linux 1.0 `net/inet/dev.c` 的 `inet_bh`，同上。一类。存档 `D-17-v10-inet-bh.txt` 第 25 到 27 行。

> while((skb=skb_dequeue(&backlog))!=NULL)

意思是：只要 `backlog` 队列里还有包就取出来处理。

来源：同上。一类。存档 `D-17-v10-inet-bh.txt` 第 33 行。

> /* Kick the protocol handler. */
> 			ptype->func(skb2, skb->dev, ptype);

意思是：调用协议处理函数(IP 层，再往下到 TCP)。

来源：同上。一类。存档 `D-17-v10-inet-bh.txt` 第 92 到 93 行。

1.0 的五项：硬件中断里只做收包、`netif_rx` 排队、标记下半部；协议处理由下半部触发，跑在中断返回或系统调用返回的那个任务的时间里；1.0 同样没有 SMP；队列是全机唯一的 `backlog`；一次没有上限，循环到队列空为止。

定时器在 1.0 里也是下半部：定时器的函数在 `timer_bh` 里一个个调用，网络定时器遇到"下半部正在忙"就让出去：

> if (sk->inuse || in_inet_bh()) {
>     sk->timer.expires = 10;
>     add_timer(&sk->timer);
>     return;

意思是：如果这条连接正被占用，或者网络下半部正在跑，就把定时器改成 10 个节拍后再来，直接返回。

来源：Linux 1.0 `net/inet/timer.c` 的 `net_timer`，https://cdn.kernel.org/pub/linux/kernel/v1.0/linux-1.0.tar.gz#net/inet/timer.c 。一类。存档 `D-22-v10-net-timer.txt` 第 15 到 18 行。

> static void timer_bh(void * unused)

意思是：1.0 的定时器处理函数本身就叫"定时器下半部"。

来源：Linux 1.0 `kernel/sched.c`，https://cdn.kernel.org/pub/linux/kernel/v1.0/linux-1.0.tar.gz#kernel/sched.c 。一类。存档 `D-21-v10-timer-bh.txt` 第 8 行。

BSD 的对应做法，Mogul 和 Ramakrishnan 的论文里描述过 4.2BSD：

> In 4.2BSD, only buffer management and data-link layer processing happens at ``device IPL.'' The device driver then places the packet on a queue, and generates a software interrupt to cause further processing of the packet.

意思是：4.2BSD 在设备中断优先级上只做缓冲区管理和数据链路层处理；驱动把包放进队列，再发一个软件中断，让后续处理稍后进行。

来源：Jeffrey C. Mogul、K. K. Ramakrishnan，Eliminating Receive Livelock in an Interrupt-driven Kernel，USENIX 1996 年会(1996-01)，https://static.usenix.org/publications/library/proceedings/sd96/full_papers/mogul.txt 。一类(论文原文，描述的是 BSD)。存档 `D-38-mogul-livelock-1996.txt` 第 268 到 271 行。

BSD 里队列名 `ipintrq`、软件中断 `netisr` 的原始源码这次没存(见第 6 节)；论文里写了队列名：

> The queue between the driver and the IP code is named ``ipintrq,'' and each output interface is buffered by a queue of its own.

意思是：驱动和 IP 代码之间的队列叫 `ipintrq`，每个输出接口各有自己的队列。

来源：同上。一类。存档 `D-38-mogul-livelock-1996.txt` 第 620 到 622 行。

**2.0(1996-06-09)和 2.2.0(1999-01-25)**

2.0 的结构和 1.0 一样，只是名字改成 `NET_BH`。队列长度限制 300 的来历见 2.3。

> else if (backlog_size > 300)
> 		dropping = 1;

意思是：队列里超过 300 个包就进入"丢弃"状态。

来源：Linux 2.0 `net/core/dev.c` 的 `netif_rx`，https://cdn.kernel.org/pub/linux/kernel/v2.0/linux-2.0.tar.gz#net/core/dev.c 。一类。存档 `D-23-v20-netif-rx.txt` 第 27 到 28 行。

> If any packet arrived, mark it for processing after the
> 	 *	hardware interrupt returns.

意思是：来了包就标记，等硬件中断返回以后再处理。

来源：同上。一类。存档 `D-23-v20-netif-rx.txt` 第 46 到 47 行。

> while (!skb_queue_empty(&backlog)) {

意思是：2.0 的 `net_bh` 处理循环：队列不空就一直处理，没有数量或时间限制。

来源：同上，`net_bh`。一类。存档 `D-24-v20-net-bh.txt` 第 43 行。

2.2.0 的 `netif_rx`、队列上限、`net_bh` 的时间限制：

> int netdev_max_backlog = 300;

意思是：2.2 里队列上限是 300，变量名叫 `netdev_max_backlog`。

来源：Linux 2.2.0 `net/core/dev.c`，https://cdn.kernel.org/pub/linux/kernel/v2.2/linux-2.2.0.tar.gz#net/core/dev.c 。一类。存档 `D-25-v22-netdev-max-backlog.txt` 第 19 行。

> This is run as a bottom half after an interrupt handler that does
>  *	mark_bh(NET_BH);

意思是：`net_bh` 是作为下半部运行的，在一个调用了 `mark_bh(NET_BH)` 的中断处理函数之后。

来源：同上，`net_bh` 注释。一类。存档 `D-27-v22-net-bh.txt` 第 13 到 14 行。

> /* Give chance to other bottom halves to run */
> 		if (jiffies - start_time > 1)
> 			goto net_bh_break;

意思是：为了让别的下半部有机会运行，这次处理超过 1 个时钟节拍就停下。

来源：同上。一类。存档 `D-27-v22-net-bh.txt` 第 61 到 63 行。

2.2 的"全机同时一个"在源码里有明确的话：

> This needs to make sure that only one bottom half handler
>  * is ever active at a time.

意思是：这里必须保证任何时候只有一个下半部处理函数在运行。

来源：Linux 2.2.0 `kernel/softirq.c`，https://cdn.kernel.org/pub/linux/kernel/v2.2/linux-2.2.0.tar.gz#kernel/softirq.c 。一类。存档 `D-28-v22-softirq-c.txt` 第 33 到 34 行。

> do_bottom_half() is atomic with respect to itself: a
>  * bottom_half handler need not be re-entrant.

意思是：`do_bottom_half()` 对它自己是原子的，下半部处理函数不需要可重入。

来源：同上。一类。存档 `D-28-v22-softirq-c.txt` 第 11 到 12 行。

硬件中断处理完以后谁来触发下半部(2.2 的 `do_IRQ` 末尾)：

> if (bh_active & bh_mask)
> 			do_bottom_half();

意思是：每次中断处理完，只要有被标记的下半部就去执行。

来源：Linux 2.2.0 `arch/i386/kernel/irq.c` 的 `do_IRQ`，https://cdn.kernel.org/pub/linux/kernel/v2.2/linux-2.2.0.tar.gz#arch/i386/kernel/irq.c 。一类。存档 `D-31-v22-do-irq-tail.txt` 第 26 到 27 行。

2.0 和 2.2 的五项：硬件中断里驱动把包拷进缓冲区调 `netif_rx`，由 `netif_rx` 排队并标记 `NET_BH`；协议处理由下半部触发，在中断返回时运行；全机同时一个(2.2 有源码原话)；队列是全机唯一的 `backlog`，上限 300，满了丢；2.0 一次没有上限，2.2 一次最多约 1 个时钟节拍。

### 2.2 出了什么事

结论：机器有了多个 CPU 以后，网络的大部分工作都落在"全机同一时刻只有一个"的下半部里，多 CPU 不起作用。1999 年 Mindcraft 的测试把这件事摆到台面上。另一条线：网卡变快以后，每个包一次硬件中断，机器把时间全花在收包上(livelock)，2001 年前后由 NAPI 解决。

**Mindcraft 测试的数字(一类，报告原文)**

这份报告是 Microsoft 出资、Mindcraft 在 1999-03-10 到 03-13 做的，机器是 4 个 400 MHz Pentium II Xeon、4 块 Intel EtherExpress Pro 100B 网卡，Linux 是 Red Hat 5.2 升级到 2.2.2 内核。

> Microsoft Windows NT Server 4.0 is 2.5 times faster than Linux as a File Server and 3.7 times faster as a Web Server

意思是：NT 4.0 做文件服务器比 Linux 快 2.5 倍，做网页服务器快 3.7 倍。

来源：Mindcraft，Web and File Server Comparison: Microsoft Windows NT Server 4.0 and Red Hat Linux 5.2 Upgraded to the Linux 2.2.2 Kernel，1999-04，http://www.mindcraft.com/whitepapers/nts4rhlinux.html 的 PDF 副本(www.krsaborio.net 镜像，文件名 990413.pdf)。一类(镜像)。存档 `D-01-mindcraft-report-pdf.txt` 第 75 到 76 行。

> Mindcraft, Inc. conducted the performance tests described in this report between March 10 and March 13, 1999. Microsoft Corporation sponsored the testing reported herein.

意思是：测试在 1999 年 3 月 10 日到 13 日做，Microsoft 出资。

来源：同上。一类(镜像)。存档 `D-01-mindcraft-report-pdf.txt` 第 783 到 784 行。

> CPU 4 x 400 MHz Pentium II Xeon

意思是：被测机器有 4 个 400 MHz 的处理器。

来源：同上，表 1。一类(镜像)。存档 `D-01-mindcraft-report-pdf.txt` 第 605 行。

> Networks 4 x Intel EtherExpress Pro 100B Network Interface Cards

意思是：4 块 100 兆网卡。

来源：同上，表 1。一类(镜像)。存档 `D-01-mindcraft-report-pdf.txt` 第 615 行。

文件服务的结果：NT 在 112 个测试客户端时到顶 286.7 Mbit/s；Linux/Samba 在 48 个客户端时到顶 114.6 Mbit/s，之后越加客户端越慢，144 个时只有 87.0。

> dm_48_clients 48 15,022,527 114.6

意思是：Linux/Samba 在 48 个客户端时总吞吐 15,022,527 字节/秒，即 114.6 Mbit/s(这行取自 Linux 那张表；数字和 NT 的 286.7 对照见同一存档)。

来源：同上，Linux/Samba 2.0.3 结果表。一类(镜像)。存档 `D-01-mindcraft-report-pdf.txt` 第 868 行。

网页服务的结果：NT 在 288 个线程时 3,771 次请求/秒；Linux/Apache 在 160 个线程时 1,000 次/秒，再加线程反而掉到 287(192 个线程)、68(224 个线程)。

> 160 1,000 5.9

意思是：Linux/Apache 在 160 个线程时每秒 1,000 个请求，吞吐 5.9 MB/s。

来源：同上，Linux/Apache 1.3.4 结果表。一类(镜像)。存档 `D-01-mindcraft-report-pdf.txt` 第 953 行。

报告本身没有分析原因，只列结果。把原因指向网络下半部的话，都来自 Linux 一侧：

1. 当时人。Stephen Tweedie(Red Hat)2000-01-28 在邮件里：

> The one place where we still have a big bottleneck on SMP is the network bottom half. There is code to deal with that (the "softnet" work), but it's not yet in the 2.3 tree.

意思是：SMP 上还剩一个大瓶颈，就是网络下半部；处理它的代码(softnet)已经有了，但还没进 2.3 的树。

来源：Stephen C. Tweedie，Re: Lock granularity...，2000-01-28，https://lwn.net/2000/0203/a/tweedie.html 。一类(LWN 页面转载的邮件)。存档 `D-13-lwn-tweedie-scalability.txt` 第 30 到 32 行。

2. 当时人。Alexey Kuznetsov 在 softnet 补丁的 README 里：

> Since 2.3.15 linux networking is multithreaded. However, it still has serious drawback: big part of processing occurs in globally serialized BH context.

意思是：从 2.3.15 起 Linux 网络代码是多线程的，但仍有严重缺点：大部分处理发生在全机串行的下半部(BH)里。

来源：Alexey Kuznetsov，README.softnet(补丁说明)，约 1999-08 到 2000-02，https://lwn.net/2000/0217/a/README.softnet.html 。一类(LWN 页面转载)。存档 `D-09-lwn-readme-softnet.txt` 第 10 到 12 行。

> networking _is_ multithreaded, but this power is not used because linux core stuck in the mud and we have no choice as to make some surgery in core including assembly parts.

意思是：网络代码确实是多线程的，但这个能力没用上，因为内核核心卡住了，只能对核心(包括汇编部分)动手术。

来源：同上。一类(LWN 页面转载)。存档 `D-09-lwn-readme-softnet.txt` 第 13 到 15 行。

3. 当时人。Ingo Molnar 1999-06-29，但注意：他回答的是 c't 杂志的另一个测试(两块网卡、一个 4KB 静态文件)，不是 Mindcraft 的报告：

> seriously, there is absolutely no 'major degradation' [i have the newest c't issue in front of me], it's just that we do not scale too well compared to 1-CPU performance (only 30-40% improvement with 4 CPUs).

意思是：说真的，没有"大幅退化"，只是和单 CPU 比，我们扩展得不太好(4 个 CPU 只好 30% 到 40%)。

来源：Ingo Molnar，Re: Dual Ethernet Slowness Causing Lousy Benchmarks?，1999-06-29，https://lkml.iu.edu/hypermail/linux/kernel/9906.3/1143.html 。一类。存档 `D-07-mingo-dual-eth-9906-1143.txt` 第 26 到 28 行。

> Such nonscaling is absolutely unacceptable to have around - so David S. Miller has SMP-scaled the networking code in 2.3 already - on my box and 2.3.9 TCP bandwith scales almost linearly on localhost - it shows almost no scaling on 2.2.10.

意思是：这样的不扩展绝对不能留着，所以 David S. Miller 已经在 2.3 里让网络代码能随 SMP 扩展：在我机器上 2.3.9 的 TCP 带宽在本机回环上几乎线性扩展，2.2.10 上几乎不扩展。

来源：同上。一类。存档 `D-07-mingo-dual-eth-9906-1143.txt` 第 30 到 33 行。

4. 后人对因果的叙述(三类)：NAPI 论文作者自己(Salim、Olsson、Kuznetsov，2001)：

> In March 1999, Microsoft recruited Mindcraft(www.mindcraft.com) to carry out a comparison between NT and Linux. The test systems included a 4 way SMP and quad network interface setup. The results[mindcraftref] revealed, what was already known in the developer community, that Linux networking did not scale in an environment as one used in the testbed.

意思是：1999 年 3 月 Microsoft 请 Mindcraft 比较 NT 和 Linux；测试系统是 4 路 SMP 加 4 块网卡；结果证实了开发者圈子里早就知道的事：在这样的环境下 Linux 网络不扩展。

来源：Jamal Hadi Salim、Robert Olsson、Alexey Kuznetsov，Beyond Softnet，ALS 2001，https://www.usenix.org/legacy/publications/library/proceedings/als01/full_papers/jamal/jamal_html/napi2.html 。一类(作者本人的论文，但是对 1999 年事件的回顾)。存档 `D-37-napi-paper-intro.txt` 第 51 行。

> By kernel 2.2, most subsystems except for the network stack were threaded. If you were to look at figure 1, only one packet at a time could enter the system, despite the number of processors or interfaces attached.

意思是：到 2.2 时，除了网络栈以外大部分子系统都已多线程；只有网络栈里，不管有多少处理器或网卡，一次只有一个包能进系统。

来源：同上。一类(回顾)。存档 `D-37-napi-paper-intro.txt` 第 57 行。

> By August of 1999, after 2.2 was deemed stable, patches started appearing to address the Mindcraft scalability problem. By September of 1999, the patch had found a name--softnet and massive upgrade of the drivers in the Linux kernel was initiated in December of 1999. In February of 2000, the softnet changes were merged into the development kernel, 2.3.43.

意思是：1999 年 8 月，2.2 被认为稳定以后，开始出现针对 Mindcraft 扩展性问题的补丁；9 月补丁有了名字 softnet；12 月开始大规模改驱动；2000 年 2 月合进开发内核 2.3.43。

来源：同上。一类(回顾)。存档 `D-37-napi-paper-intro.txt` 第 61 行。

> As a result, Alexey Kuznetsov and Dave Miller multithreaded the network stack. They soon realised that this was not enough. The problem was that although each CPU could handle an interrupt at the same time, the bottom half layer was singly-threaded, so the work being done in the NET BH was still not distributed across all the CPUs.

意思是：结果是 Kuznetsov 和 Dave Miller 把网络栈改成多线程；他们很快发现这还不够：虽然每个 CPU 能同时处理中断，下半部这一层是单线程的，所以 NET BH 里的工作仍然没有分散到所有 CPU 上。

来源：Matthew Wilcox，I'll Do It Later: Softirqs, Tasklets, Bottom Halves, Task Queues, Work Queues and Timers，2003，https://www.cs.columbia.edu/~nahum/w6998/papers/2003-wilcox-softirq.pdf 。三类(回顾；PDF 用 pdftotext 转成文字，段落顺序可能与原版略有出入)。存档 `D-57-wilcox-ill-do-it-later.txt` 第 97 到 103 行。

这三类文字之间有一处需要注意：Kuznetsov 的 README 说 2.3.15 起网络已经多线程，softnet 补丁处理的是剩下的下半部串行；Wilcox 说的"先把网络栈改成多线程，随后发现不够"和它一致。Kegel 当年整理的笔记转述过一句 "Zach" 说 Mindcraft 的四网卡四 CPU 配置让内核把大量时间花在 `synchronize_bh()` 上，原邮件(kernelnotes.org 镜像)已打不开，这句只有 Kegel 的转述(二类)：

> According to Zach, the Mindcraft benchmark's use of four Fast Ethernet cards and a quad SMP system exposes a bottleneck in Linux's interrupt processing; the kernel spent a lot of time in synchronize_bh().

意思是：据 Zach 说，Mindcraft 测试用四块快速以太网卡和四路 SMP，暴露了 Linux 中断处理里的瓶颈；内核花了很多时间在 `synchronize_bh()` 上。

来源：Dan Kegel，On Mindcraft's April 1999 Benchmark(整理页，更新到 2000)，http://kegel.com/mindcraft_redux.html 。二类。存档 `D-06-kegel-mindcraft-redux.txt` 第 190 行。

**网卡变快以后的另一个麻烦：中断风暴**

NAPI 论文的"旧问题"一节把它说清楚了。数字来自论文作者对 2.3.99 的一次转发测试(他们叫 FF)：

> Linux reaches congestion collapse with input of about 60Kpps. We will refer to this study as FF. At the collapse point, 60K packets per second were coming into the system but none were going out. That study revealed also that the Maximum Loss Free Forwarding Rate (MLFFR) was around 27Kpps, with the CPU being used 100% to process networking and therefore starving any user space processing.

意思是：输入大约每秒 6 万个包时 Linux 出现拥塞崩溃，6 万包/秒进来、一个也出不去；无丢包的最大转发速率约 2.7 万包/秒，此时 CPU 100% 用在网络处理上，用户态程序饿死。

来源：同上论文。一类(作者本人的测量)。存档 `D-37-napi-paper-intro.txt` 第 71 行。

> The main contributor to congestion collapse is interrupt livelock. Interrupt livelock was first coined and documented in [JMKKR96]. Given the interrupt rate coming in, the IP processing thread (in figure 1) never gets a chance to remove any packets off the system.

意思是：拥塞崩溃的主因是中断活锁(最早由 Mogul 和 Ramakrishnan 1996 年提出)；进来的中断太多，IP 处理线程根本没机会把包从系统里取走。

来源：同上论文。一类。存档 `D-37-napi-paper-intro.txt` 第 87 行。

Mogul 和 Ramakrishnan 自己的描述：

> These are various forms of receive livelock, in which the system spends all its time processing interrupts, to the exclusion of other necessary tasks.

意思是：这是各种形式的接收活锁：系统把全部时间花在处理中断上，别的必要任务做不了。

来源：Mogul、Ramakrishnan，USENIX 1996，https://static.usenix.org/publications/library/proceedings/sd96/full_papers/mogul.txt 。一类。存档 `D-38-mogul-livelock-1996.txt` 第 56 到 58 行。

### 2.3 谁、在哪一版、怎么改的

**(一) 1.1.73：队列上限 100 改 300(Alan Cox，1994-12-15)**

> Alan Cox : 100 backlog just doesn't cut it when you start doing multicast video 8)

意思是：Alan Cox 的改动记录：100 的 backlog 上限不够，做多播视频的时候就不行了。

来源：Linux 1.1.73 `net/inet/dev.c` 文件头改动记录，https://cdn.kernel.org/pub/linux/kernel/v1.1/linux-1.1.73.tar.gz#net/inet/dev.c 。一类。存档 `D-40-v1173-backlog-300.txt` 第 19 到 20 行。

> else if (backlog_size > 300)
> 		dropping = 1;

意思是：1.1.73 里队列超过 300 就丢。(从 100 到 300 是我用仓库里的 1.1.72 到 1.1.73 差异看到的，该差异没存档；"100 不够"这句改动记录在存档里。)

来源：同上。一类。存档 `D-40-v1173-backlog-300.txt` 第 41 到 42 行。

300 这个数一直沿用：2.0 的 `backlog_size > 300`、2.2 到 2.6.12 的 `netdev_max_backlog = 300`，2.3.43 的 `net_rx_action` 又把它拿来当"一次软中断最多处理几个包"(`bugdet = netdev_max_backlog`，变量名拼错为 bugdet)：

> int bugdet = netdev_max_backlog;

意思是：一次软中断处理的预算等于队列上限(300)。

来源：Linux 2.3.43 `net/core/dev.c` 的 `net_rx_action`，https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.43.tar.gz#net/core/dev.c 。一类。存档 `Y-37-v2343-dev-c-rxaction.txt` 第 12 行。

**(二) softnet：改动前后的代码对比(1999-08 到 2000-02-10)**

改动前(2.2.0)：全机一个队列、一个下半部。

> if (backlog.qlen <= netdev_max_backlog) {

意思是：2.2 的 `netif_rx` 检查全机唯一队列 `backlog` 有没有超限。

来源：Linux 2.2.0 `net/core/dev.c`，https://cdn.kernel.org/pub/linux/kernel/v2.2/linux-2.2.0.tar.gz#net/core/dev.c 。一类。存档 `D-26-v22-netif-rx.txt` 第 22 行。

> mark_bh(NET_BH);

意思是：2.2 的 `netif_rx` 排完队，标记全机唯一的网络下半部。

来源：同上。一类。存档 `D-26-v22-netif-rx.txt` 第 26 行。

改动后(2.4.0，2.3.43 的结构延续到 2.4)：每个 CPU 一个队列、一个软中断。

> queue = &softnet_data[this_cpu];

意思是：`netif_rx` 找到当前 CPU 自己的那份收包数据。

来源：Linux 2.4.0 `net/core/dev.c`，https://cdn.kernel.org/pub/linux/kernel/v2.4/linux-2.4.0.tar.gz#net/core/dev.c 。一类。存档 `D-32-v240-netif-rx.txt` 第 17 行。

> __skb_queue_tail(&queue->input_pkt_queue,skb);
> 			__cpu_raise_softirq(this_cpu, NET_RX_SOFTIRQ);

意思是：把包放进当前 CPU 自己的 `input_pkt_queue`，再在当前 CPU 上触发收包软中断。

来源：同上。一类。存档 `D-32-v240-netif-rx.txt` 第 29 到 30 行。

> - No shared variables, all the data are CPU local.

意思是：设计注释：没有共享变量，所有数据都属于各自的 CPU。

来源：Alexey Kuznetsov，Linux 2.3.43 `kernel/softirq.c` 文件头注释，https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.43.tar.gz#kernel/softirq.c 。一类。存档 `Y-68-v2343-softirq-head.txt` 第 22 行。

> - NET RX softirq. It is multithreaded and does not require any global serialization.

意思是：举例：网络接收软中断是多线程的，不需要任何全局串行化。

来源：同上。一类。存档 `Y-68-v2343-softirq-head.txt` 第 36 到 37 行。

> - Bottom halves: globally serialized, grr...

意思是：对比：老的下半部是全局串行的，真烦。

来源：同上。一类。存档 `Y-68-v2343-softirq-head.txt` 第 42 行。

> Rewritten. Old one was good in 2.2, but in 2.3 it was immoral. --ANK (990903)

意思是：重写了。老的在 2.2 里还行，在 2.3 里就不道德了。(ANK 是 Kuznetsov 的缩写，1999-09-03。)

来源：同上。一类。存档 `Y-68-v2343-softirq-head.txt` 第 13 行。

补丁系列的过程，Kuznetsov 的 README 里是逐条的：

> softnet -> softirq. Two softirqs are allocated: NET_RX_SOFTIRQ and NET_TX_SOFTIRQ

意思是：softnet 改成 softirq，分配两个软中断：收包和发包。

来源：Alexey Kuznetsov，README.softnet，softnet-990903 一条，https://lwn.net/2000/0217/a/README.softnet.html 。一类。存档 `D-09-lwn-readme-softnet.txt` 第 56 到 57 行。

> Old bottom halves are killed and converted to tasklets.

意思是：老的下半部被取消，改成 tasklet。

来源：同上，softnet-990918 一条。一类。存档 `D-09-lwn-readme-softnet.txt` 第 110 行。

这份 README 里补丁名里的日期写作 `softnet-980823`，但这条同时说"补丁用在 linux-2.3.15 上"，2.3.15 是 1999-08-25(`Y-05-kernelorg-dir-v23.txt` 第 72 行)，所以 `98` 应是 `99` 的笔误(见第 7 节)。

2.3.43 的发布说明，由 David Miller 当天为驱动作者写：

> A major interface change for the networking drivers just occurred in 2.3.43-7 and at the request of Linus I'm going to post here a brief description of what needs to be done to fix up the drivers which are still not fixed.

意思是：网络驱动的接口刚在 2.3.43-7 里发生大改，应 Linus 要求，我在这里发一份简短说明，讲还没改的驱动要怎么改。

来源：David S. Miller，New network driver interface changes, README，2000-02-10，https://lkml.iu.edu/hypermail/linux/kernel/0002.1/0408.html 。一类。存档 `Y-39-miller-softnet-readme.txt` 第 18 到 20 行。

softnet 带来的效果，NAPI 论文的描述：

> One of the most important changes introduced by softnet was the concept of a backlog queue per processor. This, in addition to a round robin interrupt scheduling in Linux, meant that the Linux network stack as of 2.3.43 can concurrently process as many packets as there are processors.

意思是：softnet 最重要的改动之一是每个处理器一个 backlog 队列；加上 Linux 的轮转式中断分配，2.3.43 起网络栈能同时处理和处理器数一样多的包。

来源：Salim、Olsson、Kuznetsov，Beyond Softnet，ALS 2001。一类(回顾)。存档 `D-37-napi-paper-intro.txt` 第 63 行。

softnet 之后一次最多处理多少个包：2.4.0 的 `net_rx_action` 同时受"预算 300 个包"和"1 个时钟节拍"两个限制，超了就把软中断重新挂上，下一轮再来，并记一笔 `time_squeeze`：

> if (bugdet-- < 0 || jiffies - start_time > 1)
> 			goto softnet_break;

意思是：预算用完，或者已经跑了超过 1 个时钟节拍，就跳到 `softnet_break`。

来源：Linux 2.4.0 `net/core/dev.c` 的 `net_rx_action`，https://cdn.kernel.org/pub/linux/kernel/v2.4/linux-2.4.0.tar.gz#net/core/dev.c 。一类。存档 `D-34-v240-net-rx-action-b.txt` 第 20 到 21 行。

> netdev_rx_stat[this_cpu].time_squeeze++;
> 	__cpu_raise_softirq(this_cpu, NET_RX_SOFTIRQ);

意思是：被挤掉的次数加一，然后在本 CPU 上重新触发收包软中断。

来源：同上。一类。存档 `D-34-v240-net-rx-action-b.txt` 第 53 到 54 行。

**(三) ksoftirqd：2.4.7-pre5(2001-07)，Andrea Arcangeli**

起因是 Ingo Molnar 2001-05-26 的报告：

> i've been seeing really bad average TCP latencies on certain gigabit cards (~300-400 microseconds instead of the expected 100-200 microseconds), ever since softnet went into the main kernel, and never found a real explanation for it, until today.

意思是：我一直看到某些千兆网卡上平均 TCP 延迟很差(300 到 400 微秒，应该是 100 到 200)，自从 softnet 进主线就这样，直到今天才找到原因。

来源：Ingo Molnar，[patch] severe softirq handling performance bug, fix, 2.4.5，2001-05-26，https://lkml.iu.edu/hypermail/linux/kernel/0105.3/0532.html 。一类。存档 `D-45-lkml-molnar-softirq-bug-0532.txt` 第 19 到 22 行。

> i measured as long as 140 milliseconds (!!!) latency between softirq activation and softirq execution in certain cases.

意思是：我量到某些情况下，从软中断被触发到真正执行，最长隔了 140 毫秒。

来源：同上。一类。存档 `D-45-lkml-molnar-softirq-bug-0532.txt` 第 54 到 55 行。

Andrea 的办法是给每个 CPU 配一个内核线程，专门接住"在中断出口没跑成的软中断"。David Miller 公开反对：

> Again, I am totally against ksoftirqd, I think it's a completely dumb idea. Softirqs were meant to be as light weight as possible, don't crap on them like this with this heavyweight live lock "solution".

意思是：我再说一遍，我完全反对 ksoftirqd，我认为这是个彻底愚蠢的主意；软中断本来就是要尽可能轻，别用这种沉重的活锁"解决办法"去糟蹋它。

来源：David S. Miller，Re: [patch] severe softirq handling performance bug, fix, 2.4.5，2001-05-27，https://lkml.iu.edu/hypermail/linux/kernel/0105.3/0710.html 。一类。存档 `D-46-lkml-miller-vs-ksoftirqd-0710.txt` 第 51 到 53 行。

> until we have Jamals stuff in to move ethernet hardware interrupt handling into softirqs your deferrals will be fruitless when they do actually trigger.

意思是：在 Jamal 那套把以太网硬件中断处理搬进软中断的东西(指 NAPI)进来之前，你推迟处理(的办法)真触发时也没用。

来源：同上。一类。存档 `D-46-lkml-miller-vs-ksoftirqd-0710.txt` 第 40 到 42 行。

Andrea 的回答：

> NOTE: I'm not pushing anything out of the atomic context, I'm using ksoftirqd only to cure the cases that are getting wrong by the fast-path code. It fixes the 1/HZ latency with the idle task and it gets right the case of softirq marked pending again under do_softirq.

意思是：注意，我没有把什么东西推出原子上下文，我只用 ksoftirqd 去治快路径代码处理不好的那些情况；它修好空闲任务时 1/HZ 的延迟，也处理好"软中断在 do_softirq 里又被标记"的情况。

来源：Andrea Arcangeli，Re: [patch] severe softirq handling performance bug, fix, 2.4.5，2001-05-27，https://lkml.iu.edu/hypermail/linux/kernel/0105.3/0724.html 。一类。存档 `D-47-lkml-andrea-ksoftirqd-0724.txt` 第 20 到 25 行。

Kuznetsov 的态度(2001-05-28)：

> Actually, Andrea's patch (probably improved) is the only visible direction to solve this.

意思是：实际上 Andrea 的补丁(也许要改进)是解决这件事唯一看得见的方向。

来源：Alexey Kuznetsov，Re: [patch] severe softirq handling performance bug, fix, 2.4.5，2001-05-28，https://lkml.iu.edu/hypermail/linux/kernel/0105.3/0861.html 。一类。存档 `D-48-lkml-kuznetsov-softirq-0861.txt` 第 28 到 29 行。

> the problem is old like pyramides. It was always present and it is much _lighter_ in 2.4 comparing f.e. with 2.2

意思是：这个问题和金字塔一样老，一直都在，在 2.4 里比 2.2 轻得多。

来源：同上。一类。存档 `D-48-lkml-kuznetsov-softirq-0861.txt` 第 31 到 33 行。

合入记录是 Linus 在 2.4.7-pre5 里的说明：

> Andrea Arkangeli: softirq cleanups and fixes, and everybody is happy again (ie I changed some details to make me happy ;)

意思是：Andrea Arcangeli：软中断的整理和修复，大家又高兴了(也就是我改了一些细节让自己也满意)。

来源：Linus Torvalds，v2.4.6.4 -> v2.4.6.5(即 2.4.7-pre5)的提交说明，2.4.7-pre5，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=9582480a60d0be5ac47e3da2777ec828278abf7f 。一类。存档 `D-42-bk-ksoftirqd-commit.txt` 第 14 到 15 行。

这个提交里的提交日期是 2002-02-04(BitKeeper 历史导入日期，不能用)；2.4.7-pre5 的真实日期没查到，范围是 2.4.6(2001-07-04)到 2.4.7(2001-07-20)(`Y-06-kernelorg-dir-v24.txt` 第 73、77 行)。

线程做什么、为什么不能一直循环，注释一直保留到今天，v7.0 里还是同一段：

> we cannot loop indefinitely here to avoid userspace starvation, but we also don't want to introduce a worst case 1/HZ latency to the pending events, so lets the scheduler to balance the softirq load for us.

意思是：为了不饿死用户态，这里不能无限循环；但又不想让待处理的事件最坏情况下等 1/HZ 的延迟，所以让调度器替我们平衡软中断的负载。

来源：Linux v7.0 `kernel/softirq.c`(2.4.7-pre5 里同一段注释的文字相同)，https://github.com/torvalds/linux/blob/v7.0/kernel/softirq.c 。一类。存档 `D-52-v70-softirq-c.txt` 第 5 到 8 行。

v7.0 里软中断一次最多重来多少次、跑多久：

> #define MAX_SOFTIRQ_TIME  msecs_to_jiffies(2)
> #define MAX_SOFTIRQ_RESTART 10

意思是：最多 2 毫秒、最多重来 10 次。

来源：同上。一类。存档 `D-52-v70-softirq-c.txt` 第 43 到 44 行。

> These limits have been established via experimentation.

意思是：这些上限是通过实验定下来的。(没有写具体实验。)

来源：同上。一类。存档 `D-52-v70-softirq-c.txt` 第 38 行。

**(四) NAPI：2.5.7(2002-03-13 提交)和 2.4.20**

> NAPI is a way for dealing with high packet load.  It allows the driver to disable the RX interrupts on the card and enter a polling mode.  Another way to describe NAPI would be as implicit mitigation.  Once the device enters this polling mode, it will exit back to interrupt based processing when the receive packet queue is purged.

意思是：NAPI 是应对高包量的办法，允许驱动关掉网卡的接收中断进入轮询模式，也可以说是隐式的中断合并；设备进入轮询模式后，收包队列清空时再退回中断方式。

来源：David S. Miller，"Integrate NAPI work done by Jamal Hadi Salim, Robert Olsson, and Alexey Kuznetsov" 提交说明，2002-03-13，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=abb85ec3ab0ba0029a081cc9f5e1e92fd3137942 。一类。存档 `D-41-bk-napi-commit.txt` 第 18 到 23 行。

> NAPI has been found to not only increase packet processing rates, it also gives greater fairness to the other interfaces in the system which are not experiencing high packet load.

意思是：NAPI 不只提高了包处理速率，也让系统里包量不高的其他接口得到更公平的对待。

来源：同上。一类。存档 `D-41-bk-napi-commit.txt` 第 30 到 32 行。

提交进了哪一版：提交日期 2002-03-13，改动前的 Makefile 是 2.5.6，`v2.5.7` 标签(2002-03-17)包含它，`v2.5.6`(2002-03-07)不包含(仓库查询)。2.4.20 的源码里有 NAPI：

> int weight_p = 64;            /* old backlog weight */

意思是：2.4.20 里已有"老式 backlog 的权重"变量，值 64。

来源：Linux 2.4.20 `net/core/dev.c`，https://cdn.kernel.org/pub/linux/kernel/v2.4/linux-2.4.20.tar.gz#net/core/dev.c 。一类。存档 `D-58-v2420-dev-c-napi.txt` 第 8 行。

> netif_rx_schedule(&queue->blog_dev);

意思是：2.4.20 里 `netif_rx` 给老式驱动用的"假网卡"也走 NAPI 的轮询调度。

来源：同上。一类。存档 `D-58-v2420-dev-c-napi.txt` 第 36 行。

论文里的问题描述、设计目标、"一次最多收多少个"：

> Interfaces are allowed to interrupt on the arrival of the first packet in a batch. They then register to the system that they have work. The interfaces subsequently turn off any interrupts that might be caused by receiving an incoming packet or by running out of receive buffers in a DMA ring. Any arriving packets after the DMA ring is filled will be dropped without disturbing the system.

意思是：网卡在一批包的第一个包到达时可以中断，然后向系统登记"有活"，之后关掉收包和接收缓冲区用完引起的中断；DMA 环填满以后再到的包直接丢掉，不打扰系统。

来源：Beyond Softnet，ALS 2001，4.2 节。一类。存档 `D-37-napi-paper-intro.txt` 第 147 行。

> All interfaces are given an opportunity to send up to a (configurable) number of packets known as quota. Once this quota is exceeded, the device is returned to the end of the work queue, if it still has packets to offer, else the device is taken off the work list and allowed to interrupt again. The quota concept allows for cache amortization and is inherited from the max_interupt_work concept in the case of a standard Donald Becker Linux network driver.

意思是：每个接口每轮最多送上去一个(可配置的)数量，叫 quota；超过就排到队尾，没包了就从列表里去掉、允许它再中断。quota 让缓存的好处得到摊销，这个概念来自 Donald Becker 式 Linux 网卡驱动里的 `max_interupt_work`。

来源：同上。一类。存档 `D-37-napi-paper-intro.txt` 第 149 行。

> As is observed from figure 2, the backlog queue has disappeared. Instead packets are left on the hardware's DMA ring.

意思是：从图 2 可以看出，backlog 队列没有了，包留在硬件的 DMA 环里。

来源：同上。一类。存档 `D-37-napi-paper-intro.txt` 第 155 行。

论文的测量(摘要性数字)：

> With this combination, the MLFFR was brought up to 80Kpps and remained constant

意思是：这套(HFC 加 FF)组合把无丢包转发率提到 8 万包/秒，并保持不变。(这是 NAPI 之前的做法的数字，见 2.4。)

来源：同上，旧问题一节。一类。存档 `D-37-napi-paper-intro.txt` 第 81 行。

> With the Znyx 4 port card sending on two of the interfaces and receiving on the other two, we were able to reach throughput rates of 200Kpps on the SMP system used in the testbed.

意思是：用 Znyx 四口卡，两口发两口收，在 SMP 测试机上达到每秒 20 万包。

来源：同上，5.4 节。一类。存档 `D-37-napi-paper-intro.txt` 第 223 行。

"一次最多收多少个"这个数，几个来源并排：

1. Mogul 1996 的实验结论：

> In summary, tests both with and without screend suggest that a quota of between 10 and 20 packets yields stable and near-optimum behavior, for the hardware configuration tested.

意思是：总之，有无 screend 的测试都表明，在所测硬件上，10 到 20 个包的 quota 带来稳定、接近最优的表现。

来源：Mogul、Ramakrishnan，USENIX 1996。一类。存档 `D-38-mogul-livelock-1996.txt` 第 824 到 826 行。

2. Linux 的值：`netdev_max_backlog = 300` 是整个软中断一次的预算(2.3.43 起)；`weight_p = 64` 是老式 backlog 的权重(2.4.20 和 2.6.12 里有)。没有找到有人说明"为什么是 300""为什么是 64"，也没有提到参考 Mogul 的 10 到 20(没找到理由)。

3. 2.4.20 自带的 NAPI 文档例子里写的是 `dev->weight = 16`，而 2.4.20 里唯一用 NAPI 的 tg3 驱动写的是 64；这两处都是我从 2.4.20 压缩包里直接看的，没存档，所以只作线索。

4. 2005-06-23 Hemminger 把"一次软中断的预算"改名 `netdev_budget`：

> Separate out the two uses of netdev_max_backlog. One controls the upper bound on packets processed per softirq, the new name for this is netdev_budget; the other controls the limit on packets queued via netif_rx.

意思是：把 `netdev_max_backlog` 的两种用法分开：一个管每次软中断最多处理多少个包，新名字叫 `netdev_budget`；另一个管通过 `netif_rx` 排队的上限。

来源：Stephen Hemminger，[NET]: Separate two usages of netdev_max_backlog.，2005-06-23，https://github.com/torvalds/linux/commit/51b0bdedb8e784d0d969a6b77151911130812400 。一类。存档 `D-56-git-netdev-budget.txt` 第 13 到 16 行。

> Increase the max_backlog default to account for faster processors.

意思是：把 `max_backlog` 的默认值调大，适应更快的处理器。

来源：同上。一类。存档 `D-56-git-netdev-budget.txt` 第 18 行。

5. v7.0 的值：

> .netdev_budget = 300,
> 	/* Must be at least 2 jiffes to guarantee 1 jiffy timeout */
> 	.netdev_budget_usecs = 2 * USEC_PER_SEC / HZ,

意思是：预算 300 个包；时间上限是 2 个时钟节拍(`2 * USEC_PER_SEC / HZ` 微秒)。

来源：Linux v7.0 `net/core/hotdata.c`，https://github.com/torvalds/linux/blob/v7.0/net/core/hotdata.c 。一类。存档 `D-51-v70-hotdata.txt` 第 11 到 13 行。

> .max_backlog = 1000,

意思是：v7.0 里每个 CPU 的收包队列上限是 1000(2.2 到 2.6.12 是 300)。

来源：同上。一类。存档 `D-51-v70-hotdata.txt` 第 16 行。

> .dev_rx_weight = 64,

意思是：v7.0 里老式 backlog 的权重仍是 64。

来源：同上。一类。存档 `D-51-v70-hotdata.txt` 第 19 行。

**(五) 2.6.12 和 v7.0 的收包路径，对比前面**

2.6.12(2005-06-17)：NAPI 驱动走 `netif_rx_schedule`；老驱动走 `netif_rx` 进每 CPU 的 `input_pkt_queue`，再由 `process_backlog`(一个假设备)轮询。`net_rx_action` 里预算仍是 `netdev_max_backlog`。

> int budget = netdev_max_backlog;

意思是：2.6.12 里软中断预算仍然借用 `netdev_max_backlog`(300)。

来源：Linux 2.6.12 `net/core/dev.c` 的 `net_rx_action`，https://github.com/torvalds/linux/blob/v2.6.12/net/core/dev.c 。一类。存档 `D-49-v2612-dev-c-napi.txt` 第 82 行。

> if (dev->quota <= 0 || dev->poll(dev, &budget)) {

意思是：每个设备按自己的 quota 被轮询，轮询时同时受总预算限制。

来源：同上。一类。存档 `D-49-v2612-dev-c-napi.txt` 第 99 行。

v7.0：驱动的硬件中断处理函数(以 virtio 网卡为例)只做"关这个队列的中断，把 NAPI 挂到当前 CPU 的待轮询表上"：

> static void virtqueue_napi_schedule(struct napi_struct *napi,
> 				    struct virtqueue *vq)
> {
> 	if (napi_schedule_prep(napi)) {
> 		virtqueue_disable_cb(vq);
> 		__napi_schedule(napi);
> 	}
> }

意思是：先试着把 NAPI 状态置为"已调度"，成功就关掉这个队列的中断回调，再把 NAPI 挂上去。

来源：Linux v7.0 `drivers/net/virtio_net.c`，https://github.com/torvalds/linux/blob/v7.0/drivers/net/virtio_net.c 。一类。存档 `D-53-v70-virtio-irq.txt` 第 5 到 12 行。

> rq->calls++;
> 	virtqueue_napi_schedule(&rq->napi, rvq);

意思是：接收中断的回调(`skb_recv_done`)只数一下调用次数，然后调度 NAPI。

来源：同上。一类。存档 `D-53-v70-virtio-irq.txt` 第 19 到 20 行。

> If not called from net_rx_action()
> 	 * we have to raise NET_RX_SOFTIRQ.

意思是：如果不是从 `net_rx_action` 里调用的，就要触发收包软中断。

来源：Linux v7.0 `net/core/dev.c` 的 `____napi_schedule`，https://github.com/torvalds/linux/blob/v7.0/net/core/dev.c 。一类。存档 `D-50-v70-dev-c-rx-action.txt` 第 34 到 35 行。

> weight = n->weight;

意思是：每个 NAPI 对象自己有一个 `weight`(每轮最多处理的包数)。

来源：同上，`__napi_poll`。一类。存档 `D-50-v70-dev-c-rx-action.txt` 第 48 行。

> work = n->poll(n, weight);

意思是：调驱动的轮询函数，把 `weight` 作为上限传进去。

来源：同上。一类。存档 `D-50-v70-dev-c-rx-action.txt` 第 58 行。

> budget -= napi_poll(n, &repoll);

意思是：软中断的总预算(300)减去这一次实际处理的包数。

来源：同上，`net_rx_action`。一类。存档 `D-50-v70-dev-c-rx-action.txt` 第 124 行。

> If softirq window is exhausted then punt.
> 		 * Allow this to run for 2 jiffies since which will allow
> 		 * an average latency of 1.5/HZ.

意思是：软中断的窗口用完就放弃；允许跑 2 个时钟节拍，这样平均延迟是 1.5/HZ。

来源：同上。一类。存档 `D-50-v70-dev-c-rx-action.txt` 第 126 到 128 行。

> gro_flush_normal(&n->gro, HZ >= 1000);

意思是：轮询一轮用满 `weight` 以后，在放下 NAPI 之前把 GRO 攒着的包放出去(印证线索 L：GRO 在 NAPI 轮询里做)。

来源：同上。一类。存档 `D-50-v70-dev-c-rx-action.txt` 第 153 行。

v7.0 的五项：硬件中断里只关队列中断、挂 NAPI、触发 `NET_RX_SOFTIRQ`；协议处理由 `NET_RX_SOFTIRQ` 的 `net_rx_action` 触发，在硬件中断返回时在同一个 CPU 上跑(这一点 Wilcox 2003 说"从硬件中断返回时检查有没有软中断被触发"，v7.0 这次没存对应的 `irq_exit` 代码)，被推迟时由 `ksoftirqd` 线程接手，也可以放进 NAPI 专用线程；全机同时跑的个数等于 CPU 数(每个 CPU 各有 `softnet_data`)；队列是网卡的 DMA 环(NAPI 路径)和每个 CPU 的 `input_pkt_queue`(老驱动、RPS 路径，上限 1000)；一次最多：每个 NAPI 对象 `weight`，一轮总共 300 个包或 2 个时钟节拍，软中断整体最多重来 10 次或 2 毫秒，超过则交给 `ksoftirqd`。

第三篇 §6.3 的实测里那行 "napi_poll … work 4 budget 64"：`trace_napi_poll(n, work, weight)` 里的第三个值是 `weight`(这个 NAPI 对象的每轮上限)，不是 300 的总预算(`D-50` 的 `__napi_poll`)。

**(六) 定时器为什么也在软中断里跑**

1.0 起定时器就是一个下半部(`TIMER_BH`，见 2.1)。2.4.0 仍然是：

2.4.0 的 `sched.c` 里有 `init_bh(TIMER_BH, timer_bh);` 一行(仓库查询，没存档)，说明定时器在 2.4.0 里仍是老式下半部。

2002-09-28，Ingo Molnar 的提交说明：

> Basically with the removal of TIMER_BH i think the time is right to get rid of old BHs forever, and to do a massive cleanup of all related fields.

意思是：随着 `TIMER_BH` 被去掉，我认为现在是把老下半部永远去掉、并彻底清理相关内容的时候了。

来源：Ingo Molnar，[PATCH] smptimers, old BH removal, tq-cleanup，2002-09-28，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=dd140c87e84fe29e4edd40db91f6411b2c009cab 。一类。存档 `D-43-bk-smptimers-commit.txt` 第 16 到 18 行。

> code that cares about performance should convert to tasklets - as the timer code and the serial subsystem has done already. For extreme performance softirqs should be used - the net subsystem does this.

意思是：在乎性能的代码应该改成 tasklet，定时器代码和串口子系统已经这样做了；要极致性能就该用软中断，网络子系统就是这样。

来源：同上。一类。存档 `D-43-bk-smptimers-commit.txt` 第 44 到 46 行。

> net_bh_lock: i have removed it, since it would synchronize to nothing.

意思是：`net_bh_lock` 我去掉了，因为它已经没有可以同步的对象。

来源：同上。一类。存档 `D-43-bk-smptimers-commit.txt` 第 64 行。

2002-11-16，Matthew Wilcox 把 tasklet 换成软中断：

> The timer code is attempting to replicate the softirq characteristics at the tasklet level, which is a little pointless.  This patch converts timers to be a first-class softirq citizen.

意思是：定时器代码在 tasklet 这一层模拟软中断的特性，有点多余；这个补丁让定时器成为一等的软中断。

来源：Matthew Wilcox，[PATCH] Run timers as softirqs, not tasklets，2002-11-16，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=4280435807b231e125f3bf97af66298e829925f2 。一类。存档 `D-44-bk-timer-softirq-commit.txt` 第 13 到 15 行。

Wilcox 2003 年论文的概括(三类)：

> This changed in 2.5.40 when bottom halves were removed. The exclusion with other bottom halves and old network protocols was removed, and timers could be run on multiple CPUs simultaneously. This was initially done with a per-CPU tasklet for timers, but 2.5.48 simplified this to use softirqs directly.

意思是：2.5.40 去掉老下半部时这点变了：和别的下半部及老网络协议的互斥被去掉，定时器可以在多个 CPU 上同时跑；起初用每 CPU 一个 tasklet，2.5.48 简化成直接用软中断。

来源：Wilcox，2003。三类(回顾)。存档 `D-57-wilcox-ill-do-it-later.txt` 第 235 到 240 行。

为什么 1.0 时一开始就把定时器放进下半部而不是直接在时钟中断里跑：没有找到当事人的原话(1.0 的源码里没有注释说明理由)。能说的只有结构上的事实：下半部是在中断返回、中断已重新打开的时候跑(`D-30`)，而且 1.0 的网络定时器遇到网络下半部正忙就让出去(`D-22`)。

**(七) 后来的：busy polling 和 threaded NAPI**

> Adds an ndo_ll_poll method and the code that supports it. This method can be used by low latency applications to busy-poll Ethernet device queues directly from the socket code. sysctl_net_ll_poll controls how many microseconds to poll. Default is zero (disabled).

意思是：增加 `ndo_ll_poll` 方法和相应代码；低延迟应用可以用它直接在套接字代码里忙轮询以太网设备队列；`sysctl_net_ll_poll` 控制轮询多少微秒，默认 0(关闭)。

来源：Eliezer Tamir，net: add low latency socket poll，2013-06-10，https://github.com/torvalds/linux/commit/060212928670593fb89243640bf05cf89560b023 。一类。存档 `D-54-git-busy-poll-first.txt` 第 13 到 17 行。

这个提交在 3.11 里(`describe --contains` 给出 v3.11-rc1，仓库查询；3.11 发布 2013-09-02，`Y-versions.tsv`)。"busy poll"这个名字是 2013-07 的后续提交改的(仓库提交列表，没存档)。

> net: implement threaded-able napi poll loop support

意思是：Wei Wang 2021-02-08 的提交标题：让 NAPI 轮询循环可以放进线程跑。

来源：Wei Wang，net: implement threaded-able napi poll loop support，2021-02-08，https://github.com/torvalds/linux/commit/29863d41bb6e1d969c62fdb15b0961806942960e 。一类。存档 `D-55-git-threaded-napi.txt` 第 11 行。

这个提交在 5.12(`describe --contains` 给出 v5.12-rc1，仓库查询)。

### 2.4 当时放弃了哪些做法

1. Van Jacobson 的 netchannels(2006)：想把协议处理挪到应用所在的 CPU、去掉共享数据和锁。被否定的原话(归零件 L 的存档，这里直接引用)。

> The key to better networking scalability, says Van, is to get rid of locking and shared data as much as possible, and to make sure that as much processing work as possible is done on the CPU where the application is running.

意思是：Van 说，网络扩展性的关键是尽量去掉锁和共享数据，并且让尽可能多的处理在应用所在的 CPU 上做。

来源：Jonathan Corbet，Van Jacobson's network channels，2006-02，https://lwn.net/Articles/169269/ 。二类。存档 `L-23-lwn-netchannels.txt` 第 103 行。

> don't expect major progress and don't expect anything beyond a simple channel to softint packet processing on receive any time soon.

意思是：别指望有大进展，短期内也别指望有比"接收时从通道到软中断的包处理"更多的东西。

来源：David S. Miller，Re: Van Jacobson's net channels and real-time，2006-04-20，https://lkml.iu.edu/hypermail/linux/kernel/0604.2/1153.html 。一类。存档 `L-31-miller-vj-netchannels-2006.txt` 第 28 到 29 行。

> It is an amazing toy. But I see nothing, which could promote its status to practical. Exokernels used to do this thing for ages, and all the performance gains are compensated by overcomplicated classification engine, which has to remain in kernel and essentially to do the same work which routing/firewalling/socket hash tables do.

意思是：这是个惊人的玩具，但他看不出有什么能让它变得实用；外核系统早就做这种事，所有性能收益都被过于复杂的分类引擎抵消，而这个引擎必须留在内核里，本质上做的是路由、防火墙、socket 哈希表已经在做的事。

来源：Alexey Kuznetsov，Re: Netchannles: first stage has been completed. Further ideas.，2006-07-18，https://marc.info/?l=linux-netdev&m=115326375702621&w=2 。一类。存档 `L-33-marc-netchannels-115326375702621.txt` 第 71 到 75 行。

2. 网卡硬件流控 HFC 和 FF 估计器("Random Lie")：NAPI 之前 Linux 自己的办法。HFC 在 2.2.0 的 `dev.c` 里已经有(`CONFIG_NET_HW_FLOWCONTROL`，`D-25`)。论文说它依赖硬件、不通用：

> It is very hardware specific. It depends on the ability of the system to have some mechanism for slowing down, as well as shutting off, interrupts.

意思是：它非常依赖具体硬件，要求系统有办法减慢和关闭中断。

来源：Beyond Softnet，ALS 2001，2.2 节。一类。存档 `D-37-napi-paper-intro.txt` 第 95 行。

> At the moment, the random lie code is in 2.4 but commented out because it does not solve the general case.

意思是：随机说谎(Random Lie)的代码现在在 2.4 里，但被注释掉了，因为它解决不了一般情况。

来源：同上。一类。存档 `D-37-napi-paper-intro.txt` 第 107 行。

> HFC, which has been in the Linux kernel since the 2.1 days, a driver has all its interrupts disabled as the backlog queue is totally filled.

意思是：HFC 从 2.1 时期就在内核里，backlog 队列整个满了时，驱动把它所有的中断关掉。

来源：同上。一类。存档 `D-37-napi-paper-intro.txt` 第 73 行。

3. David Miller 2001 年对 ksoftirqd 的反对，当时没被采纳，见 2.3(三)。他提的另一条路是让软中断在每次陷入内核返回时都执行，别推迟给线程；这个说法在同一封邮件里：

> Therefore I recommend that the softirqs are implemented on x86 how at least I intended the damn things to be implemented, on every return from trap, no matter what kind, call do_softirq if softirqs are pending.

意思是：因此我建议 x86 上的软中断按我至少是这样打算的方式实现：每次从陷阱返回，不管哪一种，只要有待处理的软中断就调用 `do_softirq`。

来源：David S. Miller，同上，2001-05-27。一类。存档 `D-46-lkml-miller-vs-ksoftirqd-0710.txt` 第 46 到 49 行。

4. 4.2BSD 的做法：包进队列后，软件中断跑在比硬件中断低的优先级上(2.1)，Linux 的下半部和 BSD 是同一思路。Mogul 论文建议的另一种做法是干脆去掉软件中断、用轮询线程(NAPI 的灵感来源之一)：

> by eliminating the software interrupt, polling interfaces

意思是：论文摘要性的片段，提到"去掉软件中断，轮询接口"(这是论文第 499 行附近一句话的一部分，完整句见存档)。

来源：Mogul、Ramakrishnan，USENIX 1996。一类。存档 `D-38-mogul-livelock-1996.txt` 第 499 行。

### 2.5 留下什么遗憾

1. softnet 带来的包乱序。论文自己承认：

> Softnet does, in fact, introduce packet re-ordering.

意思是：softnet 确实引入了包乱序。

来源：Beyond Softnet，ALS 2001，3 节。一类。存档 `D-37-napi-paper-intro.txt` 第 115 行。

2. ksoftirqd 是否触发得过早，到 2003 年还有争议：

> Some argue this is too eager and ksoftirqd activation should be reserved for higher overload situations.

意思是：有人认为这太积极了，ksoftirqd 应该留给更严重的过载情况。

来源：Wilcox，2003。三类。存档 `D-57-wilcox-ill-do-it-later.txt` 第 155 到 156 行。

3. 2.4.0 的 `net_rx_action` 里预算变量拼成 `bugdet`，2.3.43 就是这样(`Y-37`)，到 2.6.12 才写成 `budget`(`D-49`)。

4. 数字的"为什么"：300、64、2 毫秒、10 次，除了 `MAX_SOFTIRQ_*` 一句 "established via experimentation"，没有找到任何说明。

## 3 外面的源头

- 4.2BSD：中断里只做数据链路层，再发软件中断(2.1，`D-38`)。
- Mogul 和 Ramakrishnan，1996-01：中断活锁，提出轮询加 quota，quota 10 到 20(2.3 的(四))。NAPI 论文自己写 NAPI "inspired by [JMKKR96]"：

> NAPI offers a middle ground inspired by [JMKKR96].

意思是：NAPI 是受 Mogul 和 Ramakrishnan 论文启发的折中办法。

来源：Beyond Softnet，ALS 2001，4.2 节。一类。存档 `D-37-napi-paper-intro.txt` 第 147 行。

## 4 线索核对

| 线索编号 | 线索说的 | 结果 | 凭据 |
|---|---|---|---|
| D1 | 1999 年 Mindcraft 测试(四 CPU 四网卡)暴露多 CPU 下网络瓶颈，之后才有 2.3 的改造 | 前半对：四 CPU、四块网卡，NT 快 2.5 和 3.7 倍。"暴露了瓶颈"是 Linux 一侧(Tweedie、Kuznetsov、NAPI 论文作者、Wilcox)的说法，报告本身没分析原因。"之后才有 2.3 的改造"不准确：Ingo 1999-06-29 已说 2.3.9 网络扩展好得多，Kuznetsov 说 2.3.15 起网络已多线程；softnet 补丁系列(1999-08 起)是 Mindcraft 之后，但 2.3 的网络多线程化更早，且 Ingo 那封讲的是 c't 杂志的另一个测试 | `D-01-mindcraft-report-pdf.txt`；`D-07-mingo-dual-eth-9906-1143.txt`；`D-09-lwn-readme-softnet.txt`；`D-13-lwn-tweedie-scalability.txt`；`D-37-napi-paper-intro.txt` |
| D2 | softnet 是 Kuznetsov 和 Miller，2.3.43，2000 年初；softirq 和 tasklet 同期 | 版本时间对(压缩包 2000-02-10)。"Kuznetsov 和 Miller 做 softnet"：Kuznetsov 的 README 说补丁"是 Dave 为 Ultra 做的，我改了一点，功劳归 Dave，错归我"；NAPI 论文和 Wilcox 论文也写两人。softirq/tasklet 与 softnet 同在 2.3.43pre7 首次出现(仓库查询，`softirq_vec`、`tasklet_struct`、`NET_RX_SOFTIRQ` 都是这一版；`Y-68` 文件头列了 Tasklets) | `D-09-lwn-readme-softnet.txt`；`Y-68-v2343-softirq-head.txt`；`Y-05-kernelorg-dir-v23.txt` 第 184 行 |
| D3 | ksoftirqd 是 2.4 的某个小版本(印象 2.4.7) | 对：2.4.7-pre5，Andrea Arcangeli 的补丁，Linus 合入；起因是 Ingo Molnar 2001-05-26 发现的延迟问题 | `D-42-bk-ksoftirqd-commit.txt`；`D-45-lkml-molnar-softirq-bug-0532.txt`；`D-47-lkml-andrea-ksoftirqd-0724.txt` |
| D4 | NAPI 论文是 Salim、Olsson、Kuznetsov 的 Beyond Softnet(ALS 2001)；进 2.5.7 和 2.4.20；思路来自 Mogul 和 Ramakrishnan(1996/1997) | 论文作者和会议对(`D-39`)。2.5.7 对(提交 2002-03-13，标签 2002-03-17，仓库查询)；2.4.20 的源码里有 NAPI(`D-58`)。Mogul 和 Ramakrishnan 是 USENIX 1996-01(`D-38`)，论文自己写 NAPI 受它启发；"1997"是该论文的期刊版本，这次没查 | `D-39-napi-paper-title.txt`；`D-41-bk-napi-commit.txt`；`D-58-v2420-dev-c-napi.txt`；`D-38-mogul-livelock-1996.txt` |
| D5 | Matthew Wilcox 有一篇 "I'll Do It Later"(2003) | 论文存在，作者 Matthew Wilcox(HP)，文中提到 2.5.48，所以写于 2.5.48 之后；具体年份文本里没有，需另查。文中把 NAPI 作者之一写成 "Thomas Olsson"，应为 Robert Olsson(见第 7 节) | `D-57-wilcox-ill-do-it-later.txt` |
| D6 | Van Jacobson 2006 年 linux.conf.au 的 netchannels 没被采用 | 对(2006-01 的演讲由 LWN 2006-02 报道；Miller 2006-04-20、Kuznetsov 2006-07-18 的邮件) | `L-23`、`L-31`、`L-33`(L 的存档) |
| D7 | busy polling 是 3.11(2013，Eliezer Tamir)，threaded NAPI 是 5.12(2021) | 对。busy poll 最初叫 low latency socket poll(2013-06-10，在 3.11-rc1)，后来改名；threaded NAPI 2021-02-08，Wei Wang，在 5.12-rc1。版本由 `git describe --contains` 得出(仓库查询) | `D-54-git-busy-poll-first.txt`；`D-55-git-threaded-napi.txt` |
| L-8.1 | GRO 在 NAPI 轮询里做 | 对。当时人的话(LWN 记 Herbert Xu 的演讲)：GRO 在 NAPI 轮询时做，不需要额外的等待代码；v7.0 的 `__napi_poll` 里确有 `gro_flush_normal` | `L-63-lwn-gro-guess.txt` 第 60 行；`D-50-v70-dev-c-rx-action.txt` |
| L-8.2 | RPS 用处理器间中断触发对方 CPU 的收包软中断 | 对。RPS 提交说明：IPI 用来在 CPU 之间触发网络接收软中断 | `L-08-rps-commit.txt` 第 27 到 28 行 |

L-8.1 的 `L-63` 引文(给写正文的人)：

> It turns out that there is no real need for any special waiting code: the NAPI API already has the driver polling for new packets occasionally and processing them in batches. GRO can simply be performed at NAPI poll time.

意思是：其实不需要什么特别的等待代码：NAPI 本来就让驱动时不时轮询新包、成批处理，GRO 在 NAPI 轮询的时候做就行。

来源：Jonathan Corbet，LWN 对 Herbert Xu 演讲的报道。二类。存档 `L-63-lwn-gro-guess.txt` 第 60 行。

> The IPI mechanism is used to raise networking receive softirqs between CPUs.

意思是：IPI 机制用来在 CPU 之间触发网络接收软中断。

来源：Tom Herbert，RPS 提交说明，https://github.com/torvalds/linux/commit/0a9627f2649a02bea165cfd529d7bcb625c2fcad 。一类。存档 `L-08-rps-commit.txt` 第 27 到 28 行。

## 5 回填前面文章的待核项

第三篇 §2.4 和 §6.3：

1. "软中断里跑的时候，CPU 上原来的任务可能是 `<idle>`、`ksoftirqd/2`、不相干的程序"：和历史一致。1.0 的下半部就跑在中断或系统调用返回时当前任务的时间里(`D-30`)；`ksoftirqd` 作为兜底线程是 2.4.7-pre5 加的。
2. "为什么分成硬件中断和软中断两步"：当年的话是 Wilcox 论文里的一般说法："Low interrupt latency is extremely important ... It is important not to do too much work in the interrupt handler lest new interrupts be lost and other devices starved" 的意思(这次引的是 Mogul 的说法，见 2.1 的 BSD 一段)。写正文要原话请再取 `D-57`。
3. "一轮最多取 64 个"(§6.3 的 `napi_poll … work 4 budget 64`)：这个 64 是该 NAPI 对象的 `weight`(`D-50` 的 `trace_napi_poll(n, work, weight)`)；一次软中断总共的预算是 `netdev_budget` 300 个包或 2 个时钟节拍(`D-50`、`D-51`)。文章里的"一轮"需要说清是单个设备的一轮。
4. 第三篇说"硬件中断可以被另一次硬件中断打断(大写 H)"：这次没查来历。

## 6 没查到的

- 0.98 到 1.0 之间 `INET_BH` 是谁加的、哪天：linux-old 的提交说明里只有补丁包名，作者没有；0.98 的 `dev.c` 文件头没有作者名(Y 的记录说第一版网络代码是 Ross Biro，`timer.c` 版权行是 Ross Biro，没在 D 的存档里)。
- BSD 的 `netisr`、`schednetisr` 的原始源码没存；`ipintrq` 只有 Mogul 论文里的描述。
- 1999 年 Mindcraft 争论里 David Miller、Alan Cox 对"软中断/下半部是不是原因"的直接原话：没找到。找到的 Miller、Alan Cox 的 1999-05 邮件讲的是 Mindcraft 的商业动机，不是网络栈(已不存档，因为无关)。Linus 1999-05 的邮件讲 Mindcraft 的配置(磁盘灯很少亮、NT 用 FAT)，也不涉及网络栈。
- Linus 在 Usenix 1999 的"State of Linux"讲话里对 Mindcraft 和 SMP 的话：Kegel 页只给了链接(technetcast)，没取到。
- "Zach" 那封 `synchronize_bh()` 的原邮件(kernelnotes.org)：打不开，只有 Kegel 的转述。
- 2.4.7-pre5 的发布日期：只知道在 2001-07-04 到 07-20 之间。
- 为什么是 300、64、10 到 20 之外的数，谁定的：300 来自 Alan Cox 的 1.1.73 改动(队列上限)，没有找到把它用作"一次处理预算"的人和理由；64 同样没找到理由。
- `NAPI_POLL_WEIGHT`(v7.0 值 64)的存档没有存(存档数已满)；virtio 驱动用的是不是 64，没存档核对。
- Mogul 论文的 1997 年期刊版(TOCS)没取。
- `netdev_budget_usecs`(4.12，2017)的提交(Matthew Whitehead)只通过 `git log` 看到标题，没存档。
- 硬件中断返回时怎么触发软中断的 v7.0 代码(`irq_exit`)没存。
- 2.6 之后 `netif_rx` 路径换成"每 CPU 一个 NAPI(`sd->backlog`)"的具体提交没查。
- netchannels 以外的"没被采用的做法"：只有 netchannels、HFC/FF 的"Random Lie"(被注释掉)、Miller 对 ksoftirqd 的反对三个。其他系统(例如 Windows NT 把中断绑到 CPU，Mindcraft 争论里有人提过)没存档。

## 7 和常见说法不一样的

1. 常见说法："Mindcraft 测试之后才有 softnet"。实际：2.3 的网络多线程化(Miller)在 Mindcraft 之前或同时就开始，Ingo 1999-06-29 已说 2.3.9 扩展得好；softnet 补丁系列的名字和软中断重写是 1999-08 到 09 的事。时间的先后以补丁说明和邮件日期为准，论文作者的叙述(NAPI 论文)写成"Mindcraft 之后补丁开始出现"。
2. README.softnet 里补丁名是 `softnet-980823`，但同一条说明用在 2.3.15(1999-08-25)上，`98` 应是 `99` 的笔误；写正文时不要用 1998。
3. Wilcox 2003 论文把 NAPI 作者写成 "Thomas Olsson"，应为 Robert Olsson(`D-39`)；这是三类资料里的错。
4. 第三篇文章里 "一轮最多取 64 个"，64 是单个 NAPI 对象的 weight；一次软中断总预算是 300 个包(`netdev_budget`)。2005 年之前这个 300 叫 `netdev_max_backlog`，同时也是队列上限。
5. 2.4.0 到 2.6.12 里变量名拼成 `bugdet`(2.3.43 就如此)，不是笔误转抄。
6. ksoftirqd 常被说成 Ingo Molnar 的作品；邮件和提交里实际是 Ingo 发现问题、Andrea Arcangeli 写补丁、Linus 改细节后合入；David Miller 当时反对。
7. 1.0 下半部叫 `INET_BH`，不是 `NET_BH`；2.0 起才叫 `NET_BH`(`D-16`、`D-23`)。

## 8 给别的零件的线索

- 零件 E：1.0 的 `net_timer` 在"这条连接被占用(`sk->inuse`)或网络下半部正忙"时把自己推迟 10 个节拍，见 `D-22-v10-net-timer.txt`。
- 零件 J(定时器)：定时器的执行环境历史(1.0 `TIMER_BH`、2.5.40 每 CPU tasklet、2.5.48 `TIMER_SOFTIRQ`)，见 `D-21`、`D-43`、`D-44`、`D-57`。
- 零件 L：NAPI 论文里关于乱序的话(softnet 引入包乱序，用 IRQ affinity 固定网卡到 CPU 可以避免)，见 `D-37-napi-paper-intro.txt`；RPS/RFS 是后来对这件事的软件回答。
- 零件 B：2.4 的 `softnet_data` 每 CPU 队列和连接查找无关，但 softnet 时期 Kuznetsov README 提到的"监听 socket 不能多线程化"一段(softnet-991123)在 `D-09-lwn-readme-softnet.txt`，监听队列归零件 F。
- 零件 G：Kegel 页的 "Kernel issue #6: 2.2.x/NT TCP slowdown"、200 毫秒连接建立延迟的修补(2.2.7)，在 `D-06-kegel-mindcraft-redux.txt`。

## 9 存档清单

| 存档文件名 | 网址 | 是什么 | 类 |
|---|---|---|---|
| D-01-mindcraft-report-pdf.txt | krsaborio.net 镜像的 990413.pdf(原址 mindcraft.com/whitepapers/nts4rhlinux.html) | Mindcraft 报告全文 | 一类(镜像) |
| D-06-kegel-mindcraft-redux.txt | kegel.com/mindcraft_redux.html | Kegel 整理的 Mindcraft 后续资料 | 二类 |
| D-07-mingo-dual-eth-9906-1143.txt | lkml.iu.edu 9906.3/1143 | Ingo Molnar 1999-06-29 邮件(扩展性、Miller 已在 2.3 做) | 一类 |
| D-08-mingo-dual-eth-9906-1155.txt | lkml.iu.edu 9906.3/1155 | Ingo 同日第二封(c't 测试) | 一类 |
| D-09-lwn-readme-softnet.txt | lwn.net/2000/0217/a/README.softnet.html | Kuznetsov 的 softnet 补丁说明 | 一类 |
| D-13-lwn-tweedie-scalability.txt | lwn.net/2000/0203/a/tweedie.html | Tweedie 2000-01-28 邮件 | 一类 |
| D-14-v098-dev-rint.txt | 0.98 net/tcp/dev.c | `dev_rint` | 一类 |
| D-15-v098-we-interrupt.txt | 0.98 net/tcp/we.c | WD8003 的中断处理和 `wd_rcv` | 一类 |
| D-16-v10-netif-rx.txt | 1.0 net/inet/dev.c | `netif_rx` | 一类 |
| D-17-v10-inet-bh.txt | 1.0 net/inet/dev.c | `inet_bh` | 一类 |
| D-21-v10-timer-bh.txt | 1.0 kernel/sched.c | `timer_bh` | 一类 |
| D-22-v10-net-timer.txt | 1.0 net/inet/timer.c | `net_timer` | 一类 |
| D-23-v20-netif-rx.txt | 2.0 net/core/dev.c | `netif_rx` | 一类 |
| D-24-v20-net-bh.txt | 2.0 net/core/dev.c | `net_bh` | 一类 |
| D-25-v22-netdev-max-backlog.txt | 2.2.0 net/core/dev.c | `netdev_max_backlog` 和 HFC 声明 | 一类 |
| D-26-v22-netif-rx.txt | 2.2.0 net/core/dev.c | `netif_rx` | 一类 |
| D-27-v22-net-bh.txt | 2.2.0 net/core/dev.c | `net_bh` | 一类 |
| D-28-v22-softirq-c.txt | 2.2.0 kernel/softirq.c | 全机一个下半部的注释 | 一类 |
| D-30-v10-ret-from-sys-call.txt | 1.0 kernel/sys_call.S | 返回时执行下半部 | 一类 |
| D-31-v22-do-irq-tail.txt | 2.2.0 arch/i386/kernel/irq.c | `do_IRQ` 末尾 | 一类 |
| D-32-v240-netif-rx.txt | 2.4.0 net/core/dev.c | softnet 的 `netif_rx` | 一类 |
| D-34-v240-net-rx-action-b.txt | 2.4.0 net/core/dev.c | `net_rx_action` 后半 | 一类 |
| D-35-v240-softirq-c.txt | 2.4.0 kernel/softirq.c | 软中断设计注释和 `do_softirq` | 一类 |
| D-37-napi-paper-intro.txt | usenix.org ALS 2001 Beyond Softnet(napi2.html) | NAPI 论文正文 | 一类(回顾) |
| D-38-mogul-livelock-1996.txt | static.usenix.org sd96 mogul.txt | Mogul 论文 | 一类 |
| D-39-napi-paper-title.txt | usenix.org ALS 2001 jamal_html/index.html | NAPI 论文题名和作者 | 一类 |
| D-40-v1173-backlog-300.txt | 1.1.73 net/inet/dev.c | 上限 300 和 Alan Cox 改动记录 | 一类 |
| D-41-bk-napi-commit.txt | linux-bk 提交 abb85ec3ab | NAPI 合入提交 | 一类 |
| D-42-bk-ksoftirqd-commit.txt | linux-bk 提交 9582480a60 | 2.4.7-pre5 提交(含 ksoftirqd) | 一类 |
| D-43-bk-smptimers-commit.txt | linux-bk 提交 dd140c87e8 | 去掉老下半部、每 CPU 定时器 | 一类 |
| D-44-bk-timer-softirq-commit.txt | linux-bk 提交 4280435807 | 定时器改软中断 | 一类 |
| D-45-lkml-molnar-softirq-bug-0532.txt | lkml.iu.edu 0105.3/0532 | Ingo 2001-05-26 报告 | 一类 |
| D-46-lkml-miller-vs-ksoftirqd-0710.txt | lkml.iu.edu 0105.3/0710 | Miller 反对 ksoftirqd | 一类 |
| D-47-lkml-andrea-ksoftirqd-0724.txt | lkml.iu.edu 0105.3/0724 | Andrea 的回答 | 一类 |
| D-48-lkml-kuznetsov-softirq-0861.txt | lkml.iu.edu 0105.3/0861 | Kuznetsov 的态度 | 一类 |
| D-49-v2612-dev-c-napi.txt | 2.6.12 net/core/dev.c | `netif_rx`、`process_backlog`、`net_rx_action` | 一类 |
| D-50-v70-dev-c-rx-action.txt | v7.0 net/core/dev.c | `____napi_schedule`、`__napi_poll`、`net_rx_action` | 一类 |
| D-51-v70-hotdata.txt | v7.0 net/core/hotdata.c | 预算、队列上限、权重默认值 | 一类 |
| D-52-v70-softirq-c.txt | v7.0 kernel/softirq.c | `MAX_SOFTIRQ_*`、`wakeup_softirqd` | 一类 |
| D-53-v70-virtio-irq.txt | v7.0 drivers/net/virtio_net.c | 接收中断回调 | 一类 |
| D-54-git-busy-poll-first.txt | github 提交 060212928670 | busy poll 首个提交 | 一类 |
| D-55-git-threaded-napi.txt | github 提交 29863d41bb6e | threaded NAPI | 一类 |
| D-56-git-netdev-budget.txt | github 提交 51b0bdedb8e7 | `netdev_budget` 分出 | 一类 |
| D-57-wilcox-ill-do-it-later.txt | cs.columbia.edu 的 2003-wilcox-softirq.pdf | Wilcox 论文(pdftotext 转文字) | 三类 |
| D-58-v2420-dev-c-napi.txt | 2.4.20 net/core/dev.c | 2.4.20 的 NAPI 代码 | 一类 |
