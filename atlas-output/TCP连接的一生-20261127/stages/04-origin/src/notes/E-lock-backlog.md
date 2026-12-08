# 零件 E：连接记录上的那把锁，和待办队列(backlog)的来历（调研记录）

说明：行号都是存档文件里的行号(文件头 4 行，正文从第 5 行起)。三个本地仓库叫 `linux-old`(0.01 到 2.4.0)、`linux-bk`(2.4.0 到 2.6.12-rc2)、`linux-git`(2.6.12-rc2 起)。`linux-old` 的提交日期是导入时填的假日期，不用；发布日期用 `notes/Y-versions.tsv`，表里没有的版本用 kernel.org 目录页上压缩包的日期(存档 `E-43-kernelorg-dir-v21.txt`、`E-42-kernelorg-dir-v25.txt`、`Y-05-kernelorg-dir-v23.txt`、`Y-48-kernelorg-dir-v13.txt`、`Y-49-kernelorg-dir-v21.txt`)。预发布版(pre 版)没有压缩包，只能写成"在哪两个正式版之间"。

本篇讲的是每条连接记录(`struct sock`)上的这一套：程序(系统调用)占着记录时，收到的包先挂进记录上的待办队列(早期叫 `back_log`，现在是 `sk->sk_backlog`)，程序放手时再处理。另外两个也叫 backlog 的东西(`listen()` 的 backlog 归零件 F；每个 CPU 的收包队列 `softnet_data` 里的 `input_pkt_queue` 归零件 D)这里不查。

"最早出现在哪一版"这类结论，来自对 `linux-old` / `linux-bk` 的 `git log -S<名字>` 查询(这种查询结果不是文件，没有存档)；每一条我都另存了该版本的源码片段当凭据，凭据列写的是源码片段所在的存档。

先说几句总的结论：

- 0.98(1992-09-29)就有"占用标记 + 待办队列"：标记是 `sk->inuse`(1 位)，队列是 `sk->back_log`(环形双向链表)，当时只有一个 CPU，保护靠 `cli()` / `sti()`(关中断开中断)，数量没有上限。这套结构 0.98、1.0 一模一样。
- `lock_sock()` / `release_sock()` 这两个名字和"占用计数"`sk->users` 最早出现在 1.3.65(1996-02-17)；`sk->users` 在 2.1.30 改名叫 `sk->sock_readers`，2.1.119pre1 改成原子变量并加上 `synchronize_bh()`，这是为多 CPU 做的第一步。
- 现在这种"自旋锁 + 占用标记 + 睡眠等待"的样子，最早出现在 2.3.4pre1(1999-05-17 到 1999-06-01 之间)：Linus 在提交说明里叫它"新的可扩展网络代码(第一版)"。`bh_lock_sock` 这个名字同时出现。没有查到这一版的作者署名。
- prequeue(程序睡在 read 里时，包不处理，先排到另一个队列，等程序醒来自己处理)是 2.3.41pre2(2000-01-21 到 2000-01-28 之间)加的，源码注释署名 `--ANK`(Alexey Kuznetsov)，注释里明说这个主意来自 Van Jacobson 1993-09-07 的一封邮件，并且写着"这个主意好像在哪里失败了，现在我们来看看为什么失败"。2017 年 Florian Westphal 在 4.14 里删掉，理由是现在的程序多半用 epoll。
- 待办队列的上限是 2010-03-04 加的(2.6.34，Zhu Yi)，起因是一个普通用户用 UDP 在本机回环上就能把内存耗光。TCP 自己的上限算法之后改了三次(3.5、4.9、6.10)。挂进待办时合并小包是 Eric Dumazet 2018-11-27 提交，进了 5.0。

## 1 时间表

| 时间 | 内核版本 | 谁 | 改了什么 | 凭据(存档文件名 + 行号) |
|---|---|---|---|---|
| 1992-09-29 | 0.98 | net-1 代码(作者见 `Y-lineage.md`) | 有 `inuse` 位和 `back_log` 队列；包到的时候 `cli()` 后看 `inuse`，占着就挂进 `back_log`，没占着就把 `inuse` 置 1 当场处理；`release_sock()` 用 `cli()` 保护，逐个取出处理；没有上限 | `E-01-v098-inuse-backlog.txt` 第 9、18、30 到 52、60 到 93 行 |
| 1994-03-14 | 1.0 | 同上(文件在 net/inet/) | 结构不变 | `E-02-v10-inuse-backlog.txt` 第 8、30、39 到 55、91 到 120 行 |
| 1996-02-17 | 1.3.65 | 没查到(提交没有作者和说明) | 第一次出现 `lock_sock()` / `release_sock()`，占用标记换成计数 `sk->users`，`back_log` 变成标准的 `sk_buff_head`；注释说"到细粒度 SMP 之前这样是安全的" | `E-03-v1365-lock-sock.txt` 第 8 到 16、67 到 74、103 到 107 行；日期 `Y-48-kernelorg-dir-v13.txt` 第 325 行 |
| 1996-06-09 | 2.0.0 | 没查到 | 结构同 1.3.65；处理待办时用 `start_bh_atomic()` 挡住下半部 | `E-04-v200-users-backlog.txt` 第 10、47 到 64、79 到 88、99 到 103 行 |
| 1996-11-09 | 2.1.8 | 没查到 | `backlog_rcv`(处理待办包的回调)第一次出现在 `struct sock` / `struct proto` 里 | 本地检索 `git log -S backlog_rcv`，最早 `Import 2.1.8`，没有存档；2.2.0 里的用法见 `E-05-v220-sock-readers.txt` 第 71、79 行 |
| 1997-03-26 | 2.1.30 | 没查到 | `users` 改名 `sock_readers`，没有给理由 | 本地检索；改名后的样子见 `E-05-v220-sock-readers.txt` 第 10 行；日期 `Y-49-kernelorg-dir-v21.txt` 第 134 行 |
| 1998-08(2.1.118 与 2.1.119 之间) | 2.1.119pre1 | 没查到 | `sock_readers` 改成 `atomic_t`，`lock_sock()` 里加 `synchronize_bh()` | `E-05-v220-sock-readers.txt` 第 10、56、57 行；日期 `E-43-kernelorg-dir-v21.txt` 第 486、490 行 |
| 1999-01-25 | 2.2.0 | 没查到 | 收包入口只看 `sock_readers`，不为 0 就挂进 `back_log`；`tcp_v4_do_rcv()` 里再 `lock_sock()`，注释说是为 SMP | `E-05-v220-sock-readers.txt` 第 113 到 117、98 到 102 行 |
| 1999-05-17 到 06-01 | 2.3.4pre1 | 没查到作者；Linus 的提交说明 | 自旋锁 `slock` + `users` + 等待队列 `wq`；`bh_lock_sock()`；`sk_add_backlog`；`lock_sock()` 可以睡眠；`release_sock()` 在持有自旋锁时处理待办 | `E-06-v234pre1-spinlock-lock.txt` 第 6 到 20、34 到 44、64 到 66、70 到 107、126 到 132 行；`E-39-old-v234pre1-announce.txt` 第 13 到 16 行 |
| 1999-08-19 到 08-25 | 2.3.15pre3 | 没查到 | 把睡眠等待拆成 `__lock_sock()`，处理待办拆成 `__release_sock()` | `E-45-v2315pre3-lock-split.txt` 第 17 到 33、39 到 63 行 |
| 2000-01-21 到 01-28 | 2.3.41pre2 | Alexey Kuznetsov(注释署名 --ANK) | 加 prequeue；`__release_sock()` 改成处理待办时放开自旋锁、占用标记保持不变；`tp->ucopy` 直接拷给用户的结构 | `E-10-v2341pre2-prequeue-first.txt` 第 7 到 37、58 到 74、77 到 87、127 到 145 行；`E-31-lkml-0001-kleen-user-context-rx.txt` 第 27 行 |
| 2001-01-04 | 2.4.0 | 多人 | 收包入口分三路：没占着时先试 prequeue，不行再当场处理；占着就 `sk_add_backlog`；定时器遇到占用就过一会儿重试 | `E-08-v240-socket-lock.txt` 第 10 到 24、43 到 52、112 到 130 行；`E-09-v240-prequeue-vj-comment.txt`；`E-11-v240-timer-blocked.txt` 第 17 到 20、46 到 49 行 |
| 2002-10-08 | 2.5.42 | Benjamin LaHaise(异步 IO 的基础工作) | `users` 换成指针 `owner`；新增 `sock_owned_by_user()` | `E-29-git-owned-by-user-aio-2002.txt` 第 11 到 13 行 |
| 2003-01-26 | 2.5.60 | David S. Miller，基于 Andi Kleen 的补丁 | `tcp_low_latency` 开关，关掉 prequeue | `E-12-bk-tcp-low-latency-2003.txt` 第 11 到 14、29 到 35 行 |
| 2005-01-07 | 2.6.11-rc1 之前 | Ingo Molnar | `__release_sock()` 里处理每个包后调 `cond_resched_softirq()`，防止调度延迟太长 | `E-40-bk-release-sock-resched-2005.txt` 第 11 到 16 行；`E-13-v2612rc2-lock-backlog.txt` 第 109 到 115 行 |
| 2005-04-03 | 2.6.12-rc2 | — | 状态：有 `sock_owned_by_user`，有 prequeue，待办无上限 | `E-13-v2612rc2-lock-backlog.txt`；`E-14-v2612rc2-prequeue.txt` |
| 2010-03-04 | 2.6.34 | Zhu Yi(Intel)，Eric Dumazet 联署 | 待办第一次有上限：`sk_backlog.len` 累计，上限 `max(limit, rcvbuf << 1)` | `E-19-git-limit-backlog-2010.txt` 第 11 到 31 行；`E-35-v2634-sk-add-backlog.txt` 第 21 到 26、36 行 |
| 2010-04-27 | 2.6.35 | Eric Dumazet | 上限里把接收队列已占的内存(`rmem_alloc`)也算进去 | `E-20-git-rmem-backlog-2010.txt` 第 11 到 25 行 |
| 2012-04-22 | 3.5 | Eric Dumazet | TCP 的上限改成 `sk_rcvbuf + sk_sndbuf` | `E-21-git-sk-add-backlog-too-aggressive-2012.txt` 第 11 到 27 行 |
| 2012-07-11 | 3.6 | Eric Dumazet | 随 TSQ 加入 `tcp_release_cb()`，程序放手时顺带做"被推迟的事" | `E-24-git-tsq-release-cb-2012.txt` 第 49 到 51 行 |
| 2012-07-20 / 07-23 | 3.6 | Eric Dumazet | 重发定时器、延迟确认定时器、MTU 降低通知三类事也改成"推迟到放手时做" | `E-25-git-timer-latency-release-cb-2012.txt` 第 17 到 26 行 |
| 2016-04-27 / 04-29 | 4.7 | Eric Dumazet | prequeue 加 32 个包的上限；`tcp_sendmsg()` 每发一批就清一次待办(`sk_flush_backlog`) | `E-30-git-prequeue-care-2016.txt` 第 35 到 36 行；`E-28-git-sk-flush-backlog-tcp-sendmsg-2016.txt` 第 11 到 38 行 |
| 2016-08-27 | 4.9 | Eric Dumazet | `tcp_add_backlog()` 单独成函数，上限再加 64 KB 余量 | `E-34-git-add-tcp-add-backlog-2016.txt` 第 11 到 36 行 |
| 2017-07-30 | 4.14 | Florian Westphal | 删除 prequeue；同一批再删 `tcp_low_latency` 开关 | `E-23-git-remove-prequeue-2017.txt` 第 11 到 28 行；`E-32-git-remove-low-latency-sysctl-2017.txt` 第 11 到 13 行 |
| 2018-11-27 | 5.0 | Eric Dumazet | 挂进待办时和队尾的包合并 | `E-22-git-tcp-add-backlog-coalesce-2018.txt` 第 11 到 26 行 |
| 2023-09-11 | 6.7 | Eric Dumazet | 确认推迟到放手时发(`tcp_backlog_ack_defer`)；`tcp_release_cb()` 不再放开占用；清待办时也调 `tcp_release_cb()` | `E-26-git-backlog-ack-defer-2023.txt` 第 11 到 47 行；`E-27-git-no-release-ownership-2023.txt` 第 11 到 23 行 |
| 2024-04-23 | 6.10 | Eric Dumazet | 上限公式里 `sk_rcvbuf` 的份量翻倍 | `E-33-git-backlog-premature-drops-2024.txt` 第 11 到 32 行 |
| 2026-04-12 | 7.0 | — | 现状：`owned` 整数标记 + 自旋锁 + `sk_backlog` 带 `len`；`tcp_add_backlog()` 合并并限长；`tcp_release_cb()` 处理五个推迟标记 | `E-15-v70-sock-h-lock-backlog.txt`；`E-16-v70-sock-c-lock-release.txt`；`E-17-v70-tcp-add-backlog.txt`；`E-18-v70-tcp-release-cb.txt` |

## 2 五个问题

### 2.1 原来是什么样

结论：Linux 从第一版网络代码(0.98)起就有这个问题，也有这个办法。办法是一个占用标记加一个待办队列：程序要动这条连接的记录，先把 `inuse` 置 1；这时收到的包不处理，挂进 `back_log`；程序放手(`release_sock`)时把 `back_log` 里的包逐个处理。因为当时只有一个 CPU，"同时"只是指程序跑到一半被中断打断，所以用关中断(`cli()`)就够了。BSD 的做法不一样：它没有待办队列，程序调用协议时先把中断优先级抬高(`splnet()`)，网络软中断根本进不来。

0.98 里收包的这一段：先 `cli()`，占着就挂队尾，没占着就把标记置 1 然后继续往下处理。

> cli();
>
> /* we may need to add it to the backlog here. */
> if (sk->inuse)

意思是：收包的函数先关中断，然后看这条连接有没有被占着；注释说"可能需要在这里把它加进 backlog"。

来源：net-1 网络代码，Linux 0.98，`net/tcp/tcp.c`，1992-09-29，https://cdn.kernel.org/pub/linux/kernel/Historic/old-versions/#linux-0.98:net/tcp/tcp.c。一类。存档 `E-01-v098-inuse-backlog.txt` 第 30 到 33 行。

挂进去的代码是一个环形双向链表(`back_log` 指向其中一个包，`next` / `prev` 连成圈)，挂完 `sti()` 开中断返回；没占着的就走到后面把标记置 1：

> sk->inuse = 1;
> sti();

意思是：没有被占着，就自己把占用标记置 1，开中断，继续往下处理这个包。

来源：同上。一类。存档 `E-01-v098-inuse-backlog.txt` 第 51 到 52 行。

程序放手时的处理(`release_sock`)：

> if (sk->blog) return;
> /* see if we have any packets built up. */
>
> cli();
> sk->inuse = 1;
> while (sk->back_log != NULL)

意思是：如果正在处理待办(`blog` 标记)就直接返回，防止重入；否则关中断，把占用标记置 1，只要 `back_log` 不空就一个一个取出来，交给协议的接收函数处理。处理每个包之前先 `sti()` 开中断，处理完再 `cli()`；全部处理完把 `blog` 和 `inuse` 清 0。

来源：net-1 网络代码，Linux 0.98，`net/tcp/sock.c`，1992-09-29，https://cdn.kernel.org/pub/linux/kernel/Historic/old-versions/#linux-0.98:net/tcp/tcp.c。一类。存档 `E-01-v098-inuse-backlog.txt` 第 60 到 65 行。

0.98 里这个队列没有上限：取出和挂入都没有计数(第 30 到 52 行、第 60 到 93 行里没有任何长度判断)。程序每次要动连接记录，就直接把标记置 1，例如 `tcp_write`：

> sk->inuse = 1; /* no one else will use this socket. */

意思是：写数据的函数开头把占用标记置 1，注释说"没有别人会用这个 socket 了"。

来源：同上，`net/tcp/tcp.c`。一类。存档 `E-01-v098-inuse-backlog.txt` 第 113 行。

1.0(1994-03-14)的 `net/inet/tcp.c` 和 `net/inet/sock.c` 里这几段一字不差地是同一套(`cli()` 在 `E-02-v10-inuse-backlog.txt` 第 39、94、116 行，`back_log` 在第 40 到 55、96 到 110 行，`blog` 在第 91、99、118 行)。

BSD 的对照：4.3BSD 的 `tcp_usrreq()` 是用户调用进入 TCP 的入口，开头一行抬高中断优先级，结尾恢复。

> int s = splnet();

意思是：进入时把中断优先级抬到网络级，网络的软中断因此不会在这个函数中间插进来。

来源：Berkeley CSRG，4.3BSD，`netinet/tcp_usrreq.c`，https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_3/usr/src/sys/netinet/tcp_usrreq.c。一类。存档 `E-41-bsd43-tcp-usrreq-splnet.txt` 第 58 行(结尾 `splx(s);` 在第 313 行)。

意思再说一遍：BSD 靠"程序在里面时，不让网络那一侧进来"，Linux 靠"网络那一侧进来了，但发现程序在里面就先存起来"。我没有找到 Linux 作者说明为什么选后者；没有这样的原话。

### 2.2 出了什么事

结论：有三件事先后逼着这套东西改。

第一件，多个 CPU(1996 年到 1999 年)。"关中断就等于独占"只在一个 CPU 上成立。1.3.65 的源码注释自己写明了这个前提：

> This is only ever called from a user process context, hence (until fine grained SMP) its safe.

意思是：这个函数只会在用户进程的上下文里被调用，所以(在细粒度 SMP 出现之前)它是安全的。

来源：1.3.65 `net/core/sock.c` 里 `__release_sock()` 的注释，1996-02-17，https://cdn.kernel.org/pub/linux/kernel/v1.3/linux-1.3.65.tar.gz#include/net/sock.h。一类。存档 `E-03-v1365-lock-sock.txt` 第 68 到 69 行。

之后 2.1.119pre1 把计数改成原子变量(`E-05-v220-sock-readers.txt` 第 10、56 到 57 行)，2.3.4pre1 换成自旋锁。Linus 对 2.3.4pre1 的说明是：

> There's a pre-2.3.4-1 out there in "testing" on ftp.kernel.org, which has the new scalable network code (well, the first cut of it, anyway).

意思是：ftp.kernel.org 的 testing 目录里有 pre-2.3.4-1，它带着新的、可扩展的网络代码(不过只是第一版)。

来源：Linus Torvalds，提交说明 "pre-2.3.4.."，1999-05(2.3.3 是 1999-05-17，2.3.4 是 1999-06-01，提交里写的日期 1999-05-14 是导入时填的，不可信)，https://cdn.kernel.org/pub/linux/kernel/v2.3/testing/。一类。存档 `E-39-old-v234pre1-announce.txt` 第 13 到 14 行。

2.3.3 的日期见存档 `E-44-lkml-9905-linus-233-hiatus.txt` 第 11 行(Linus 的邮件日期)；2.3.4 压缩包的日期见 `Y-05-kernelorg-dir-v23.txt` 第 28 行。

第二件，处理待办时一直占着自旋锁，下半部和别的 CPU 都被拖住。2.3.4pre1 的 `release_sock()` 在持有自旋锁的情况下处理待办(`E-06-v234pre1-spinlock-lock.txt` 第 92 到 107 行)；2.3.41pre2 起 `__release_sock()` 先把待办队列整个取走、放开自旋锁，再处理(`E-10-v2341pre2-prequeue-first.txt` 第 127 到 145 行)。这次改动的提交没有说明，没有找到理由。2005 年 Ingo Molnar 提交里的话是第二件事的后续：处理待办的循环太长，影响调度。

> The attached patch fixes long scheduling latencies caused by backlog triggered by __release_sock().

意思是：这个补丁修的是 `__release_sock()` 处理待办时造成的、很长的调度延迟。

来源：Ingo Molnar，"[PATCH] sched: net: fix scheduling latencies in __release_sock"，2005-01-07，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=4ca0fab5343bf76841d2eb715ff0ce46f0edda02。一类。存档 `E-40-bk-release-sock-resched-2005.txt` 第 13 到 14 行。

第三件，待办队列没有上限，可以被灌满内存(2010)。提交说明里的原话：

> We got system OOM while running some UDP netperf testing on the loopback device.

意思是：在本机回环网卡上跑 UDP 的 netperf 测试时，我们的系统内存耗尽了。

来源：Zhu Yi，"net: add limit for socket backlog"，2010-03-04，https://github.com/torvalds/linux/commit/8eae939f1400326b06d0c9afe53d2a484a326871。一类。存档 `E-19-git-limit-backlog-2010.txt` 第 13 行。

> We believe this is a secure hole that a none privileged user can crash the system.

意思是：我们认为这是一个安全漏洞，没有特权的用户可以把系统搞崩。

来源：同上。一类。存档 `E-19-git-limit-backlog-2010.txt` 第 19 到 20 行。

原因他也写了：接收方程序在 `release_sock()` 里把待办搬到接收队列时，软中断是开着的，几个发送方一直灌，这个循环几乎永远不结束(第 22 到 27 行)。他还指出不限于 UDP："任何用 socket backlog 的协议都可能受影响"(第 29 到 30 行)。

### 2.3 谁、在哪一版、怎么改的

结论：按"占用标记"、"待办队列"、"放手时的善后"、"prequeue"四条线分开写。

**占用标记和锁**

1. 0.98、1.0：1 位的 `inuse`，靠 `cli()` / `sti()`(上节)。
2. 1.3.65(1996-02-17)：`lock_sock()` / `release_sock()` 两个内联函数，标记换成计数 `users`。

> sk->users++;
> barrier();

意思是：加锁就是把计数加 1，再放一个编译器屏障(不让编译器把前后的语句调换顺序)。

来源：Linux 2.0.0，`include/net/sock.h`，1996-06-09，https://cdn.kernel.org/pub/linux/kernel/v2.0/linux-2.0.tar.gz#include/net/sock.h。一类。存档 `E-04-v200-users-backlog.txt` 第 47 到 48 行(1.3.65 的同一段见 `E-03-v1365-lock-sock.txt` 第 40 到 46 行，那一版里还有打开着的调试检查 `#if 1`)。

3. 2.1.30(1997-03-26)改名 `sock_readers`；2.1.119pre1(1998-08)改 `atomic_t` 并在加锁时调 `synchronize_bh()`：

> atomic_inc(&sk->sock_readers);
> synchronize_bh();

意思是：加锁就是原子地把读者数加 1，然后等下半部(bottom half)当前正在跑的那一轮结束。

来源：Linux 2.2.0，`include/net/sock.h`，1999-01-25，https://cdn.kernel.org/pub/linux/kernel/v2.2/linux-2.2.0.tar.gz#include/net/sock.h。一类。存档 `E-05-v220-sock-readers.txt` 第 56 到 57 行。

在这三版里加锁都不会睡眠(没有等待队列)：已经有人占着时，计数只是加 2。互斥靠的是"下半部在 SMP 之前整个只会在一个 CPU 上跑"。

4. 2.3.4pre1(1999-05-17 到 06-01)：换成自旋锁加占用标记。代码注释自己说了两者各管什么：

> This is the per-socket lock. The spinlock provides a synchronization between user contexts and software interrupt processing, whereas the mini-semaphore synchronizes multiple users amongst themselves.

意思是：这是每个 socket 一把的锁。自旋锁用来在用户上下文和软中断处理之间同步；"小信号量"(就是 `users` 加等待队列)用来让多个用户(进程)之间互相同步。

来源：2.3.4pre1，`include/net/sock.h`，https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.4.tar.gz#include/net/sock.h(内容取自 `linux-old` 的 "pre-2.3.4.." 提交，不是 2.3.4 压缩包本身)。一类。存档 `E-06-v234pre1-spinlock-lock.txt` 第 6 到 9 行。

"为什么不直接用一把普通的锁"：没有找到作者的原话。能看到的分工在代码里：软中断一侧只能用 `bh_lock_sock()`(自旋)，注释写明：

> BH context may only use the following locking interface.

意思是：下半部(软中断)上下文只能用下面这套加锁接口。

来源：同上。一类。存档 `E-06-v234pre1-spinlock-lock.txt` 第 64 行。

用户一侧的 `lock_sock()` 遇到已经被占着时，放开自旋锁、让出 CPU 睡眠，醒来再抢(2.4.0 里的 `__lock_sock()`，`E-08-v240-socket-lock.txt` 第 95 到 110 行)。所以分工是：自旋锁只保护"改标记、挂队列"这几条指令，占用标记负责"程序在里面干活，可以很久，可以睡"。这是我从代码读出来的，没有作者说明。

作者：2.3.4pre1 的提交里没有署名。同一次提交里的 `include/net/sock.h` 带有 `-DaveM` 的注释(`E-06-v234pre1-spinlock-lock.txt` 第 25 到 26 行)，只能说明 David S. Miller 改过这个文件，不能说明锁是他写的。线索 E2 说"是 Alexey Kuznetsov 做的"：没有凭据，写没查到。

5. 2.3.15pre3(1999-08-19 到 08-25)：睡眠部分拆成 `__lock_sock()`，待办处理拆成 `__release_sock()`(`E-45-v2315pre3-lock-split.txt` 第 17 到 63 行)。
6. 2.5.42(2002-10-08)：Benjamin LaHaise 为异步 IO 做的第一步。

> Change socket lock users to owner which is a pointer.

意思是：把 socket 锁里的 `users` 改成 `owner`，是个指针；同时新增 `sock_owned_by_user`。

来源：Benjamin LaHaise，"[AIO]: First stage of AIO infrastructure for networking."，2002-10-08，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=3525bea4ce3bcd70f8072bf67e6ac9f76e201c06。一类。存档 `E-29-git-owned-by-user-aio-2002.txt` 第 12 行。

之后 `sock_owned_by_user()` 成了所有协议问"现在程序占着吗"的统一写法(2.6.12-rc2 里 `tcp_v4_rcv()` 用它：`E-13-v2612rc2-lock-backlog.txt` 第 157 行)。`owner` 在 2007 年又被 John Heffner 改成整数 `owned`(提交 d2e9117c7aa9，我看了说明但没有存档，写在第 8 节)；v7.0 里是 `int owned`(`E-15-v70-sock-h-lock-backlog.txt` 第 13 行)。

**待办队列**

1. 0.98：环形双向链表，无上限(2.1)。
2. 1.3.65 起：标准的 `sk_buff_head`，用 `skb_queue_tail` 挂入(`E-03-v1365-lock-sock.txt` 第 103 到 107 行)；2.1.8 起处理函数改叫 `backlog_rcv`，由协议自己填(本地检索，没有存档)。
3. 2.3.4pre1：队列简化成 `head` / `tail` 两个指针的单向链表，注释写明"特别处理"：

> The backlog queue is special, it is always used with the per-socket spinlock held and requires low latency access. Therefore we special case it's implementation.

意思是：待办队列比较特殊：它总是在持有 socket 自旋锁时使用，并且要求低延迟访问，所以它的实现做了特殊处理(不用通用的队列结构)。

来源：Linux 2.4.0，`include/net/sock.h`，2001-01-04，https://cdn.kernel.org/pub/linux/kernel/v2.4/linux-2.4.0.tar.gz#include/net/sock.h。一类。存档 `E-08-v240-socket-lock.txt` 第 31 到 38 行(2.3.4pre1 的 `sk_add_backlog` 在 `E-06-v234pre1-spinlock-lock.txt` 第 34 到 44 行)。

4. 上限：2010-03-04(2.6.34)，Zhu Yi 的提交加了 `sk_backlog.len` 和 `sk_backlog.limit`，挂入时检查：

> if (sk->sk_backlog.len >= max(sk->sk_backlog.limit, sk->sk_rcvbuf << 1))
> return -ENOBUFS;

意思是：待办里已累计的字节数达到"`limit` 和接收缓冲区大小的两倍之中较大的那个"，就返回"没有缓冲空间"，调用者把这个包丢掉。

来源：Linux 2.6.34，`include/net/sock.h`，2010-05-16，https://github.com/torvalds/linux/blob/v2.6.34/include/net/sock.h。一类。存档 `E-35-v2634-sk-add-backlog.txt` 第 21 到 22 行。

`limit` 的初值是接收缓冲区的两倍(`E-35-v2634-sk-add-backlog.txt` 第 36 行，`sk->sk_backlog.limit = sk->sk_rcvbuf << 1;`)。所以 2.6.34 的上限算出来是 `sk_rcvbuf` 的两倍。同一次提交里还有两处：`__release_sock()` 处理完以后把 `len` 清零，提交里写的理由是"在这里清零可以保证不会在有人乱灌的情况下无限循环"，v7.0 里这句注释还在(`E-16-v70-sock-c-lock-release.txt` 第 56 到 59 行)。第二个提交把 TCP 接上这个上限(6b03a53a5ab7，只有一句"让 tcp 适应有上限的 socket backlog"，没有存档)。

5. 2010-04-27(2.6.35)，Eric Dumazet：只限待办自己不够。

> Current socket backlog limit is not enough to really stop DDOS attacks, because user thread spend many time to process a full backlog each round, and user might crazy spin on socket lock.

意思是：现在的待办上限不足以真正挡住 DDoS 攻击，因为用户线程每一轮要花很长时间处理一个满的待办，而且用户线程可能在 socket 锁上疯狂空转。

来源：Eric Dumazet，"net: sk_add_backlog() take rmem_alloc into account"，2010-04-27，https://github.com/torvalds/linux/commit/c377411f2494a931ff7facdbb3a6839b1266bcf6。一类。存档 `E-20-git-rmem-backlog-2010.txt` 第 13 到 15 行。

改法：把待办字节数和接收队列已占的内存相加比较。数字：说明里写"在多队列、开 RPS 的网卡下，单流 UDP 接收方现在每秒能处理约 200,000 个包(改之前约 100 个)，8 核机器"(第 23 到 25 行)。

6. 2012-04-22(3.5)，Eric Dumazet：对 TCP 来说上限太紧。

> A sender usually tweaks sk_sndbuf, but sk_rcvbuf stays at its default value (87380), allowing a too small backlog.

意思是：发送方通常会调大 `sk_sndbuf`，但 `sk_rcvbuf` 一直是默认值 87380，待办因此太小。

来源：Eric Dumazet，"tcp: sk_add_backlog() is too agressive for TCP"，2012-04-22，https://github.com/torvalds/linux/commit/da882c1f2ecadb0ed582628ec1585e36b137c0f0。一类。存档 `E-21-git-sk-add-backlog-too-aggressive-2012.txt` 第 18 到 19 行。

前因(第 13 到 16 行)：10Gb 以上的链路上，发送方因为 `sk_rcvbuf` 的限制丢掉了很多收到的确认包(接收方不开 GRO/LRO、每两个包确认一次时更明显)。改法(第 22 到 23 行)：用 `sk_rcvbuf + sk_sndbuf` 做上限；结果(第 25 到 27 行)：接收方关掉 GRO/LRO 的单流 netperf，7500 Mbit/s，改之前 6050 Mbit/s，发送方的 `TCPBacklogDrop` 不再增加。同一天的前一个提交 f545a38f7458 把上限做成参数(没有存档，只有 `describe` 确认两个都在 3.5)。

7. 2016-08-27(4.9)，Eric Dumazet：再加 64 KB。原因是丢掉了 SACK 块：

> Let's add some room for the backlog, as only the socket owner can selectively take action to lower memory needs, like collapsing receive queues or partial ofo pruning.

意思是：给待办多留一点余地，因为只有占着 socket 的程序自己才能有选择地想办法降低内存占用，比如压缩接收队列、或者清理一部分乱序队列。

来源：Eric Dumazet，"tcp: add tcp_add_backlog()"，2016-08-27，https://github.com/torvalds/linux/commit/c9c3321257e1b95be9b375f811fb250162af8d39。一类。存档 `E-34-git-add-tcp-add-backlog-2016.txt` 第 34 到 36 行。

前因(第 13 到 20 行)：丢包率 1% 到 10% 的网络里 SACK 块很多，忙的发送方会因为这些包要进待办而丢掉它们；原因之一是 `skb->truesize`(这个包实际占用的内存)被高估了(第 22 到 29 行)。这个数 64 KB 说明里没有解释为什么是 64。

8. 2024-04-23(6.10)，Eric Dumazet：把 `sk_rcvbuf` 的份量翻倍。

> We should double sk->sk_rcvbuf contribution in the formula to absorb bubbles in the backlog, which happen more often for very fast flows.

意思是：公式里 `sk_rcvbuf` 的那一项应该翻倍，用来吸收待办里出现的"空档"，这种情况在很快的流里更常见。

来源：Eric Dumazet，"tcp: avoid premature drops in tcp_add_backlog()"，2024-04-23，https://github.com/torvalds/linux/commit/ec00ed472bdb7d0af840da68c8c11bff9f4d9caa。一类。存档 `E-33-git-backlog-premature-drops-2024.txt` 第 28 到 30 行。

前因(第 22 到 26 行)：`sk_backlog.len` 到 `__release_sock()` 结束才清零，所以 `len` 和 `sk_rmem_alloc` 在正常情况下都可能各自达到 `sk_rcvbuf`。

v7.0 的最终公式(第 121 到 131 行)：

> limit = ((u64)READ_ONCE(sk->sk_rcvbuf)) << 1;
>
> limit += ((u32)READ_ONCE(sk->sk_sndbuf)) >> 1;

意思是：上限等于接收缓冲区的两倍，加上发送缓冲区的一半，再加 64 KB(`limit += 64 * 1024;`)，最后不超过 32 位整数最大值。

来源：Linux 7.0，`net/ipv4/tcp_ipv4.c`，2026-04-12，https://github.com/torvalds/linux/blob/v7.0/net/ipv4/tcp_ipv4.c。一类。存档 `E-17-v70-tcp-add-backlog.txt` 第 121 到 123 行。

9. 合并：2018-11-27，Eric Dumazet，进 5.0(`describe` 给 v5.0-rc1，5.0 发布日 2019-03-03)：

> This patch brings ~60% throughput increase on a receiver without GRO, but the spectacular gain is really on 1000x release_sock() latency reduction I have measured.

意思是：这个补丁让没有 GRO 的接收方吞吐提高约 60%，但真正惊人的收益是他测到的 `release_sock()` 延迟降低到原来的千分之一。

来源：Eric Dumazet，"tcp: implement coalescing on backlog queue"，2018-11-27，https://github.com/torvalds/linux/commit/4f693b55c3d2d2239b8a0094b518a1e533cf75d5。一类。存档 `E-22-git-tcp-add-backlog-coalesce-2018.txt` 第 24 到 26 行。

原因(第 13 到 19 行)：GRO 没开或效果差时，程序卡在 `__release_sock()` 里，软中断一直往待办里灌，灌到不得不丢；合并让程序有更多机会在新包进来之前把活干完，也对"GRO 不会合并的纯确认包"有用(第 21 到 22 行)。v7.0 里的合并条件写在 `tcp_add_backlog()` 里：要和队尾那个包的序号首尾相接、标志位兼容、头部选项相同(`E-17-v70-tcp-add-backlog.txt` 第 41 到 70 行)，合并成功就计一次 `LINUX_MIB_TCPBACKLOGCOALESCE`(第 108 到 110 行)。合并时"超过上限也允许"：

> Attempt coalescing to last skb in backlog, even if we are above the limits.

意思是：尝试和待办队尾的包合并，即使已经超过上限。

来源：Linux 7.0，`net/ipv4/tcp_ipv4.c`，2026-04-12，https://github.com/torvalds/linux/blob/v7.0/net/ipv4/tcp_ipv4.c。一类。存档 `E-17-v70-tcp-add-backlog.txt` 第 41 到 42 行。

合并这件事给的数字：说明里没有具体合并多大(没有"最多合并多少字节"的数)；合并的上限来自单个 skb 的分片数，源码注释写 `skb capacity is limited to MAX_SKB_FRAGS`(第 43 行)。

**放手时的善后**

1. 0.98 到 2.0：放手时处理待办是 `release_sock` 自己干(上面)。
2. 2.4.0：占用标记仍是 1 个整数，处理待办的循环在 `__release_sock()` 里，循环中放开自旋锁(`E-08-v240-socket-lock.txt` 第 112 到 130 行)。定时器遇到占用时的做法是"过一会再来"：

> if (sk->lock.users) {
> /* Try again later */
> if (!mod_timer(&tp->retransmit_timer, jiffies + (HZ/20)))

意思是：重发定时器到点时发现程序占着连接，就把定时器改成 `HZ/20`(也就是 50 毫秒)后再触发，自己先不处理。

来源：Linux 2.4.0，`net/ipv4/tcp_timer.c`，2001-01-04，https://cdn.kernel.org/pub/linux/kernel/v2.4/linux-2.4.0.tar.gz#net/ipv4/tcp_timer.c。一类。存档 `E-11-v240-timer-blocked.txt` 第 45 到 47 行。

延迟确认定时器遇到占用时，在连接上记一个 `ack.blocked = 1`，再过 `TCP_DELACK_MIN` 重试(第 17 到 21 行)。

3. 2012-07-11(3.6)：`tcp_release_cb()` 随 TSQ 加入。TSQ 的 tasklet(小任务)发现程序占着连接时，只设一个标志，等程序放手时发：

> If tasklet finds a socket owned by the user, it sets TSQ_OWNED flag. This flag is tested in a new protocol method called from release_sock(), to eventually send new segments.

意思是：如果 tasklet 发现 socket 被用户占着，就设置 `TSQ_OWNED` 标志；这个标志在 `release_sock()` 里调用的一个新的协议方法里检查，必要时发新的数据段。

来源：Eric Dumazet，"tcp: TCP Small Queues"，2012-07-11，https://github.com/torvalds/linux/commit/46d3ceabd8d98ed0ad10f20c595ca784e34786c5。一类。存档 `E-24-git-tsq-release-cb-2012.txt` 第 49 到 51 行。

这次提交在 `struct proto` 里加了 `release_cb` 回调，`release_sock()` 里调它(提交里的补丁行，没有逐字引用)。

4. 2012-07-20(3.6)：重发定时器、延迟确认定时器也改成同一个办法，理由是上面那种"过 50 毫秒再试"让延迟不可预测：

> When a timer fires but finds the socket is owned by the user, it rearms itself for an additional delay hoping next run will be more successful.

意思是：定时器到点却发现 socket 被用户占着，就给自己再设一个延后的时间，指望下一次能成功。

来源：Eric Dumazet，"tcp: improve latencies of timer triggered events"，2012-07-20，https://github.com/torvalds/linux/commit/6f458dfb409272082c9bfa412f77ff2fc21c626f。一类。存档 `E-25-git-timer-latency-release-cb-2012.txt` 第 17 到 19 行。

> tcp_write_timer() for example uses a 50ms delay for next try, and it defeats many attempts to get predictable TCP behavior in term of latencies.

意思是：比如 `tcp_write_timer()` 下一次尝试要等 50 毫秒，这让很多想让 TCP 延迟可预测的努力落空。

来源：同上。一类。存档 `E-25-git-timer-latency-release-cb-2012.txt` 第 21 到 23 行。

这个提交把 `TSQ_OWNED` 改名成 `TCP_TSQ_DEFERRED`，并新增 `TCP_WRITE_TIMER_DEFERRED`、`TCP_DELACK_TIMER_DEFERRED` 两个标志(补丁行；v7.0 里的样子见下)。三天后(2012-07-23，`563d34d05786`)再加一个 `TCP_MTU_REDUCED_DEFERRED`：路径 MTU 降低的 ICMP 通知到的时候程序正占着连接，通知原来会丢掉(这次提交我看了说明，没有存档，写在第 8 节)。这四个标志都在 3.6。

v7.0 里的五个标志和善后函数：

> if ((flags & TCPF_ACK_DEFERRED) && inet_csk_ack_scheduled(sk))
> tcp_send_ack(sk);

意思是：第五个标志是"推迟的确认"，程序放手时如果还确实有确认没发，就在这里发出去。前四个标志对应的事(发数据的 tasklet、重发定时器、延迟确认定时器、MTU 降低)在同一个函数里各调一次对应的处理函数。

来源：Linux 7.0，`net/ipv4/tcp_output.c`，2026-04-12，https://github.com/torvalds/linux/blob/v7.0/net/ipv4/tcp_output.c。一类。存档 `E-18-v70-tcp-release-cb.txt` 第 47 到 48 行；五个标志的清单在第 6 到 10 行，注释说明每个标志对应什么情况在第 59 到 66 行。

5. 2014-03-10(3.14)，`c3f9b01849ef`，Eric Dumazet，标题 "tcp: tcp_release_cb() should release socket ownership"。我看了这次提交的说明，没有存档，下面是我读到的大意，不当引文用：有人报告了一个死锁，栈里是 `tcp_release_cb()` 调延迟确认处理，处理里走到 `__tcp_checksum_complete_user()`，这个函数默认自己在软中断里，会把下半部打开，结果在软中断里又进了 `tcp_v4_rcv()` 去抢同一条连接的自旋锁。说明里写，触发条件是"定时器发现 socket 被用户占着"，修法是让 `tcp_release_cb()` 调定时器处理函数时，处于"下半部已关、socket 锁已持有，但 `owned` 清 0"的状态，和从定时器里调时一样。凭据只能引用 2023 年那次提交对它的描述：

> This partially reverts c3f9b01849ef ("tcp: tcp_release_cb() should release socket ownership").

意思是：这次提交部分撤销了 c3f9b01849ef("tcp: tcp_release_cb() 应该放开 socket 的占用")。

来源：Eric Dumazet，"tcp: no longer release socket ownership in tcp_release_cb()"，2023-09-11，https://github.com/torvalds/linux/commit/b49d252216e4f9e3030865b79d5ca16f050e4a19。一类。存档 `E-27-git-no-release-ownership-2023.txt` 第 13 到 14 行。

> prequeue has been removed by Florian in commit e7942d0633c4 ("tcp: remove prequeue support")

意思是：prequeue 已经被 Florian 在提交 e7942d0633c4 里删掉了。

来源：同上。一类。存档 `E-27-git-no-release-ownership-2023.txt` 第 16 到 17 行。

整件事的说法是：当年 `tcp_release_cb()` 要放开占用，是因为 prequeue 用到的校验和函数会开下半部；prequeue 删了以后这个负担也没了，所以 6.7 里把它撤销。

6. 2023-09-11(6.7)：除了撤销占用，还有两个改动。第一，`__sk_flush_backlog()` 清待办时也调 `release_cb`。提交 4505dc2a5228 "net: call prot->release_cb() when processing backlog" 的说明里说，这样可以让 `sk_tsq_flags` 里挂着的事更平滑地被处理；这个提交我看了说明没有存档，不当引文用。v7.0 源码里这个行为能看到：`__sk_flush_backlog()` 调 `release_cb`(`E-16-v70-sock-c-lock-release.txt` 第 62 到 70 行)。

第二，确认推迟(`tcp_backlog_ack_defer`)：

> Whenever the user thread releases the socket lock, it must first process all accumulated packets in the backlog, potentially adding latency spikes.

意思是：每当用户线程放开 socket 锁，它得先把待办里积压的包全部处理一遍，这可能带来延迟尖峰。

来源：Eric Dumazet，"tcp: defer regular ACK while processing socket backlog"，2023-09-11，https://github.com/torvalds/linux/commit/133c4c0d37175f510a10fa9bed51e223936073fc。一类。存档 `E-26-git-backlog-ack-defer-2023.txt` 第 26 到 28 行。

> The idea is to detect we are in the backlog processing and defer all eligible ACK into a single one, sent from tcp_release_cb().

意思是：思路是检测出现在正处在处理待办的过程中，把所有符合条件的确认合成一个，由 `tcp_release_cb()` 来发。

来源：同上。一类。存档 `E-26-git-backlog-ack-defer-2023.txt` 第 37 到 39 行。

数字(第 43 到 47 行，单条 TCP 流，200 Gbit 网卡，Intel Sapphire Rapids)：吞吐 100 Gbit/s 提高到 120 Gbit/s(提高 20%)；每秒产生的确认从 240,000 降到 40,000；每秒待办丢包从 230 降到 0。进了 6.7(`describe` 给 v6.7-rc1，6.7 发布日 2024-01-07)。开关是 `/proc/sys/net/ipv4/tcp_backlog_ack_defer`，默认开(说明末尾，`E-26-git-backlog-ack-defer-2023.txt` 第 56 到 58 行)。v7.0 里推迟确认的判断：

> If we are running from __release_sock() in user context, Defer the ack until tcp_release_cb().

意思是：如果现在是在用户上下文里的 `__release_sock()` 中，把确认推迟到 `tcp_release_cb()` 再发。

来源：Linux 7.0，`net/ipv4/tcp_input.c`，2026-04-12，https://github.com/torvalds/linux/blob/v7.0/net/ipv4/tcp_input.c。一类。存档 `E-07-v70-defer-sites.txt` 第 20 到 21 行。

**发包途中主动清一次待办**：2016-04-29(4.7)，Eric Dumazet，`sk_flush_backlog()`。前因：

> Large sendmsg()/write() hold socket lock for the duration of the call, unless sk->sk_sndbuf limit is hit. This is bad because incoming packets are parked into socket backlog for a long time.

意思是：很大的 `sendmsg()` / `write()` 在整个调用期间一直占着 socket 锁(除非碰到发送缓冲上限)；这不好，因为收到的包会在待办里停很久。

来源：Eric Dumazet，"tcp: make tcp_sendmsg() aware of socket backlog"，2016-04-29，https://github.com/torvalds/linux/commit/d41a69f1d390fa3f2546498103cdcd78b30676ff。一类。存档 `E-28-git-sk-flush-backlog-tcp-sendmsg-2016.txt` 第 11 到 13 行。

后果他列了：快速重发的决定可能被拖延、接收方不得不维护很大的乱序队列、窗口满了以后发送也可能停滞(第 14 到 17 行)。做法是每分配一个新 skb 前检查一次待办，一个 skb 通常装 64 KB，所以大约每 64 KB 检查一次(第 25 到 29 行)；并且特意保持占用不放开，不等于 `release_sock(); lock_sock();`，是为了不破坏 `sendmsg()` 原来对(可能有 bug 的)应用提供的隐含原子性(第 33 到 36 行)。v7.0 里 `tcp_sendmsg()` 的做法是攒够 16 次检查一次：

> if (unlikely(process_backlog >= 16)) {
> process_backlog = 0;
> if (sk_flush_backlog(sk))

意思是：计数器累计到 16 就清零，并检查一次待办；如果真处理了待办，就回到循环开头重新开始。

来源：Linux 7.0，`net/ipv4/tcp.c`，2026-04-12，https://github.com/torvalds/linux/blob/v7.0/net/ipv4/tcp.c。一类。存档 `E-07-v70-defer-sites.txt` 第 76 到 78 行。

"每 16 次"这个数是后来(2019 年 `1a9914884db5` "tcp: batch calls to sk_flush_backlog()")改的，该提交我只看了标题没有存档。`tcp_recvmsg()` 里读够了数据就只清待办不睡眠：`__sk_flush_backlog(sk)`，注释 "Do not sleep, just process backlog."(`E-07-v70-defer-sites.txt` 第 91 行)。

**prequeue**

见 2.3.4 的细写，放在下面单独一节(2.3.1)。

#### 2.3.1 prequeue 的来历和删除

1. 它的来源：Van Jacobson 1993-09-07 写给 Craig Partridge 的邮件，讲他的新内核里 TCP 接收怎么做。邮件里说，包到了先放在连接的队列里，接收的进程在自己的上下文里一边取包一边处理。

> or they reach a routine that knows the rest of the processing must be done in some process's context in which case the packet is laid on some appropriate queue and the process is unblocked.

意思是：或者，包一路往上递，递到一个知道"剩下的处理必须在某个进程的上下文里做"的例程，这时就把包放进合适的队列，把那个进程唤醒。

来源：Van Jacobson，Re: query about TCP header on tcp-ip，1993-09-07，https://web.archive.org/web/2015/ftp://ftp.ee.lbl.gov/email/vanj.93sep07.txt(原始位置 ftp://ftp.ee.lbl.gov/email/vanj.93sep07.txt)。一类(作者本人邮件，取自 web.archive.org 的快照)。存档 `E-37-vj-1993-header-prediction-mail.txt` 第 36 到 39 行。

> The TCP protocol processing is done as we remove packets from the queue & copy their data to user space (and since we're in process context, it's possible to do a checksum-and-copy).

意思是：TCP 协议的处理是在我们把包从队列里取出、把数据拷给用户空间的时候做的(因为在进程上下文里，可以一边校验一边拷贝)。

来源：同上。一类。存档 `E-37-vj-1993-header-prediction-mail.txt` 第 55 到 58 行。

邮件里他还说他的内核里 `netipl` 软中断和那一层协议处理"都没有了"(第 20 到 23 行)。这就是 Kuznetsov 注释里"VJ 风格"的意思：处理挪到收数据的进程自己的时间里，并且能把校验和和拷贝合成一遍。

2. 加进 Linux：2.3.41pre2(2000-01-21 到 01-28)。没有找到提交说明(这版是 Linus 批量导入，没有说明)；唯一的原话是源码里的注释：

> Packet is added to VJ-style prequeue for processing in process context, if a reader task is waiting. Apparently, this exciting idea (VJ's mail "Re: query about TCP header on tcp-ip" of 07 Sep 93) failed somewhere. Latency? Burstiness? Well, at least now we will see, why it failed. 8)8) --ANK

意思是：如果有读数据的任务在等，包就被加进 VJ 风格的 prequeue，留到进程上下文里处理。这个令人兴奋的主意(VJ 1993 年 9 月 7 日那封 "Re: query about TCP header on tcp-ip" 邮件)好像在哪里失败了。是延迟？是突发？不管怎样，现在我们至少能看看它为什么失败了。--ANK

来源：Alexey Kuznetsov，`include/net/tcp.h` 里 `tcp_prequeue()` 前的注释，2.3.41pre2，https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.41.tar.gz#include/net/tcp.h。一类。存档 `E-10-v2341pre2-prequeue-first.txt` 第 17 到 21 行。

这条注释从 2.3.41pre2 到 4.13 一直没变(2.4.0：`E-09-v240-prequeue-vj-comment.txt` 第 39 到 43 行；2.6.12-rc2：`E-14-v2612rc2-prequeue.txt` 第 17 到 20 行；4.13：`E-36-v413-prequeue-last.txt` 第 7 到 10 行)，被 2017 年的提交连函数一起删掉。注释里 "ANK" 就是 Alexey Kuznetsov(署名缩写；这个缩写和人的对应，我没有在这些存档里找到明确写 "ANK = Alexey Kuznetsov" 的一句，只是 Y-lineage 记录里他是这一时期 TCP 的主要作者；写正文的人注意这一点)。

数据结构：`tp->ucopy`，源码注释写 `Data for direct copy to user`(直接拷给用户的数据)，里面 `prequeue` 队列、`memory`(累计占用)、`task`(正在等的任务)、`iov`、`len`(`E-10-v2341pre2-prequeue-first.txt` 第 80 到 87 行)。包什么时候进 prequeue：收包入口先看占用标记，没占着再问 prequeue，prequeue 收了就返回，不收才当场处理(`E-10-v2341pre2-prequeue-first.txt` 第 46 到 53 行；条件是有任务睡在 read 里等数据，`if (tp->ucopy.task)`，第 27 行)。

上限：2.3.41pre2 里按"累计内存不超过 `rcvbuf << 1`"(第 28 行)，超过就计 `TCPPrequeueDropped` 并丢弃(第 32 到 36 行)；2.6.12-rc2 里改成超过 `sk_rcvbuf` 就把整个 prequeue 倒进 `sk_backlog_rcv` 处理(`E-14-v2612rc2-prequeue.txt` 第 28 到 41 行)；2016-04-27 起(4.7)再加"最多 32 个包"。

> I added a fixed limit of 32 packets, as this translated to a max flush time of 60 us on my test hosts.

意思是：我加了一个固定上限 32 个包，因为在我的测试机器上，这相当于最长清空时间约 60 微秒。

来源：Eric Dumazet，"tcp: give prequeue mode some care"，2016-04-27，https://github.com/torvalds/linux/commit/0cef6a4c34b56a9a6894f2dad2fad4be789990e1。一类。存档 `E-30-git-prequeue-care-2016.txt` 第 35 到 36 行。

同一段还指出原来只比较 `sk_rcvbuf` 的缺陷("15 年前 `sk_rcvbuf` 在 64 KB 上下的时候没问题，现在有 8 MB 的值了")，和 prequeue 被灌满几千个包时清空会造成延迟尖峰(第 26 到 34 行)。

3. 同时期的反应：2000-01-30，有人报告 2.3.41 本机回环上的 TCP 很慢，Andi Kleen 回复的第一句：

> The reason is probably the new user context TCP receive code.

意思是：原因多半是新的"用户上下文里的 TCP 接收"代码。

来源：Andi Kleen，Re: 2.3.41 - tcp lo interface very slow，2000-01-30，https://lkml.iu.edu/hypermail/linux/kernel/0001.3/1225.html。一类(作者本人邮件)。存档 `E-31-lkml-0001-kleen-user-context-rx.txt` 第 27 行。

Kuznetsov 当天回信否认：

> No. I got tcpdump from him. It is very simple, but very confusing. 8)

意思是：不是。我拿到了他的 tcpdump。很简单，但很让人困惑。

来源：Alexey Kuznetsov，同一主题的回信，2000-01-30，https://lkml.iu.edu/hypermail/linux/kernel/0001.3/1269.html。一类。存档 `E-31-lkml-0001-kleen-user-context-rx.txt` 第 68 行(同一个存档里的第二封邮件，页头注明了网址)。

(这个问题后来他在另一封回信里说是糊涂窗口综合症，和 prequeue 无关；那封信我看了没有存档。这里只用来说明：prequeue 进了 2.3.41，当时的人把它叫"用户上下文的 TCP 接收代码"。)

4. 2003-01-26(2.5.60)：`tcp_low_latency`。David S. Miller 的提交说明：

> Currently it turns of prequeue processing, but more decisions may be guided by it in the future. Based upon a patch from Andi Kleen.

意思是：目前它的作用是关掉 prequeue 处理，将来可能有更多决定要参考它。基于 Andi Kleen 的一个补丁。

来源：David S. Miller，"[TCP]: Add tcp_low_latency sysctl."，2003-01-26，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=3ae4c190021a0521a268a416a9e2e01d24dbe4f5。一类。存档 `E-12-bk-tcp-low-latency-2003.txt` 第 12 到 14 行。

文档里的说法：

> If set, the TCP stack makes decisions that prefer lower latency as opposed to higher throughput.

意思是：如果设了，TCP 协议栈做决定时倾向低延迟，而不是高吞吐。

来源：同上，`Documentation/networking/ip-sysctl.txt`。一类。存档 `E-12-bk-tcp-low-latency-2003.txt` 第 30 到 31 行。

文档接着说默认不设，"需要改成设上的应用例子是 Beowulf 计算集群"(第 32 到 34 行)。2.4.0 里没有这个名字(`git log -S tcp_low_latency` 在 `linux-old` 里查不到)。

5. 2017-07-30(4.14)：Florian Westphal 删除。理由全文：

> In practice, this doesn't happen anymore that often because nowadays servers tend to use an event driven (epoll) model.

意思是：实际上这种情况已经不那么常见了，因为现在的服务器倾向于用事件驱动(epoll)的模型。

来源：Florian Westphal，"tcp: remove prequeue support"，2017-07-30，https://github.com/torvalds/linux/commit/e7942d0633c47c791ece6afa038be9cf977226de。一类。存档 `E-23-git-remove-prequeue-2017.txt` 第 19 到 20 行。

前提(第 16 到 17 行)："这只在被处理的 socket 属于一个正阻塞在该 socket 上 recv 的进程时才有用"；还有第二条理由(第 22 到 23 行)：普通客户端程序(浏览器)常常并行开很多条 TCP 连接。测量(第 25 到 28 行)：只有 netperf(用普通 `recv`，所以能用 prequeue)从主机到本地虚拟机的场景有可测量的影响(约 4%)；在用 ixgbe 网卡的两台物理机之间用 netperf，没有变化。同一批提交里还删了 `tcp_low_latency`：

> Was only checked by the removed prequeue code.

意思是：它只被已经删掉的 prequeue 代码检查过。

来源：Florian Westphal，"tcp: remove low_latency sysctl"，2017-07-30，https://github.com/torvalds/linux/commit/b6690b14386698ce2c19309abad3f17656bdfaea。一类。存档 `E-32-git-remove-low-latency-sysctl-2017.txt` 第 13 行。

这个提交的统计行里 `sysctl_net_ipv4.c` 还有 3 行改动(`E-32-git-remove-low-latency-sysctl-2017.txt` 第 10 到 20 行)，我没有核对是不是保留了一个空的 sysctl 条目(为了兼容老的脚本)，没查到。

### 2.4 当时放弃了哪些做法

结论：找到五个，各有原话的有四个。

1. BSD 的"抬高中断优先级"(`splnet`)。Linux 没有走。没有找到 Linux 作者写"为什么不这样"的话。BSD 一侧的写法见 2.1。
2. 处理待办时一直持有自旋锁(2.3.4pre1 到 2.3.15)：2.3.41pre2 改成放开自旋锁处理。没有找到理由(这一版没有提交说明)。
3. 待办按 `sk_rcvbuf` 当上限(2.6.34 到 3.5)：被 3.5 放弃，原话见 2.3 第 6 条("待办太小")。
4. 定时器遇到占用就过 50 毫秒重试(2.4.0 到 3.5)：被 3.6 放弃，原话见 2.3"放手时的善后"第 4 条。
5. prequeue：被 4.14 放弃，原话见 2.3.1 第 5 条；2016 年先试着修过一次(32 个包上限)，没有救回来。
6. 校验和在进程上下文里和拷贝合成一遍：VJ 1993 年的原始想法，Linux 的 prequeue 当初带着这个目标(`tcp_prequeue` 注释第一行 "combined with checksumming"，`E-10-v2341pre2-prequeue-first.txt` 第 7 行)，后来 `tcp_release_cb()` 里为它专门放开占用，6.7 里作为不再需要的负担撤销(见 2.3 第 5 条)。
7. Van Jacobson 2006 年的 netchannels 方案(整套处理挪到收数据的进程自己的 CPU 上，用无锁队列)：Linux 没有采用，属于零件 D / L 的范围。他在讲稿里对加锁的看法，这里只留一条：

> To go fast you want to have a single writer per line and no locks.

意思是：要快，就得一条缓存行只有一个写者，并且没有锁。

来源：Van Jacobson、Bob Felderman，"Speeding up Networking"，linux.conf.au 2006，2006-01-27，http://www.lemis.com/grog/Documentation/vj/lca06vj.pdf。一类(作者本人讲稿，转存在 Greg Lehey 的网站上)。存档 `E-38-vj-lca2006-slides.txt` 第 323 到 324 行。

同一份讲稿里，对"为什么要把协议处理挪到收数据的进程那边"的原话：

> On a uni-processor it doesn’t matter but on a multi-processor the protocol work should be done on the processor that’s going to consume the data.

意思是：单处理器上无所谓，但在多处理器上，协议处理应该放在将要消费这些数据的那个处理器上做。

来源：同上。一类。存档 `E-38-vj-lca2006-slides.txt` 第 177 到 179 行。

### 2.5 留下什么遗憾

结论：这套东西到现在还有三个没有解决的代价。

1. 程序占着连接的这段时间，对方的包全都排在待办里，没人处理，也不会被确认(第三篇 §6.8 实测过)。放手时一次性处理，延迟会突然变大。2023 年 Eric 自己写过这件事：

> Whenever the user thread releases the socket lock, it must first process all accumulated packets in the backlog, potentially adding latency spikes. Due to flood mitigation, having too many packets in the backlog increases chance of unexpected drops.

意思是：每当用户线程放开 socket 锁，它得先处理待办里积压的全部包，可能带来延迟尖峰；由于有防洪水的限制，待办里的包太多会增加意外丢包的机会。

来源：Eric Dumazet，"tcp: defer regular ACK while processing socket backlog"，2023-09-11，https://github.com/torvalds/linux/commit/133c4c0d37175f510a10fa9bed51e223936073fc。一类。存档 `E-26-git-backlog-ack-defer-2023.txt` 第 26 到 29 行。

"防洪水的限制"指 2010 年加的上限；这句说明上限和延迟之间是互相牵扯的：上限在保护内存，同时也让正常的突发被误丢。上限的公式在 2012、2016、2024 年各改一次(上面)，说明这个数始终没有一个让人放心的算法。

2. 占用期间发生的定时器、确认、MTU 通知、TSQ，都要靠"打标记，放手时补做"，每新增一类事就要加一个标志。从 3.6 的一个(TSQ)到 6.7 的五个(`E-18-v70-tcp-release-cb.txt` 第 6 到 10 行)。2012 年的版本在 2012-08-20 和 2014-03-10 出过两次 bug：

提交 144d56e91044(2012-08-20，"tcp: fix possible socket refcount problem")的说明开头说：6f458dfb40 带来了一个 bug，后面是一段锁调试的栈。这个提交只看了说明、没有存档，不当引文用；证据是 `E-25-git-timer-latency-release-cb-2012.txt`(原提交)和 `E-27-git-no-release-ownership-2023.txt` 第 13 到 14 行(3.14 那次修复的提交号)。

3. prequeue 存在了约 17.5 年(2000-01 到 2017-11)：注释里"这个主意好像失败了"一直写着没改过，直到删。2016 年 Eric 在提交里还提到一个计数名字不对：

> Note that this might increase LINUX_MIB_TCPPREQUEUEDROPPED counts, which is misnamed, as packets are not dropped at all, but rather pushed to the stack (where they can be either consumed or dropped)

意思是：注意这可能让 `LINUX_MIB_TCPPREQUEUEDROPPED` 计数增加；这个计数名字起错了，包根本没有被丢，是被推给了协议栈(在那里可能被消费，也可能被丢)。

来源：Eric Dumazet，"tcp: give prequeue mode some care"，2016-04-27，https://github.com/torvalds/linux/commit/0cef6a4c34b56a9a6894f2dad2fad4be789990e1。一类。存档 `E-30-git-prequeue-care-2016.txt` 第 42 到 44 行。

4. 名字重叠：这个队列叫 `back_log` / `sk_backlog`，和 `listen()` 的 backlog(`sk_ack_backlog` / `sk_max_ack_backlog`)、每个 CPU 的收包队列(也有叫 backlog 的)同名，三个东西各管各的。写正文时要分开。这是我对名字的观察，没有找到谁抱怨过。

## 3 外面的源头

- BSD 一侧：没有待办队列，用 `splnet()` 抬高中断优先级让网络软中断进不来(`E-41-bsd43-tcp-usrreq-splnet.txt` 第 58、313 行)。BSD 的"网络软中断"那一半(`netisr` / `ipintr`)这里没存。
- 想法的来源(prequeue)：Van Jacobson 1993-09-07 的邮件(`E-37-vj-1993-header-prediction-mail.txt`)。邮件的主题是"header prediction"(收包快速路径，把常见情况压到约 30 条指令)，邮件里的做法是：包挂在连接队列上，接收的进程在自己的上下文里取包、处理、校验和拷贝一起做。Kuznetsov 的注释是 Linux 一侧唯一直接指向这封邮件的原话。
- 2006 年的讲稿 "Speeding up Networking"(`E-38-vj-lca2006-slides.txt`)：把"协议处理放在消费数据的处理器上"和"无锁队列"讲成一套方案(netchannels)，这是后话，Linux 没有采用，归零件 D / L。

Van Jacobson 关于"把处理挪到程序自己的时间里"的原始资料：找到两份(上面的 1993 邮件、2006 讲稿)，都是本人原文，不是别人的转述。

## 4 线索核对

| 线索编号 | 线索说的 | 结果(对 / 不对，正确的是… / 没查到) | 凭据 |
|---|---|---|---|
| E1 | `back_log` 在 0.98(1992 年 9 月)就有了 | 对。0.98 里 `back_log` 和 `inuse` 都有，`linux-old` 里 `git log -S` 查这两个名字，最早都是 0.98 | `E-01-v098-inuse-backlog.txt` 第 9、18、30 到 52 行；日期 `Y-versions.tsv` 0.98 一行 |
| E2 | 现在这种锁的样子是 2.3 开发期 Alexey Kuznetsov 做的 | 样子是 2.3 开发期出现的(对)：2.3.4pre1 的自旋锁加占用标记，2.3.41pre2 的处理待办时放开自旋锁。"是 Kuznetsov 做的"：没查到。2.3.4pre1 没有作者署名，Linus 只说是"新的可扩展网络代码"；2.3.41pre2 那一批的 prequeue 注释署名 ANK，但锁部分没署名 | `E-06-v234pre1-spinlock-lock.txt` 第 6 到 9、25 到 26 行；`E-39-old-v234pre1-announce.txt` 第 13 到 14 行；`E-10-v2341pre2-prequeue-first.txt` 第 127 到 145 行 |
| E3 | prequeue 的想法来自 Van Jacobson(他 1990 年代初关于 header prediction 和快速路径的邮件)；Linux 里是 Kuznetsov 加的 | 对，细节要改：是 VJ 1993-09-07 写给 Craig Partridge 的一封邮件，Kuznetsov 注释里写了标题和日期；加进 Linux 的版本是 2.3.41pre2(2000-01 下旬)；"Kuznetsov 加的"来自注释署名 `--ANK`，提交本身没有作者信息 | `E-10-v2341pre2-prequeue-first.txt` 第 17 到 21 行；`E-37-vj-1993-header-prediction-mail.txt` 第 12 到 15 行 |
| E4 | prequeue 是 Florian Westphal 在 4.14(2017)删的，理由是现在的程序多半用 epoll | 对。2017-07-30 提交，`describe` 给 v4.14-rc1，4.14 发布 2017-11-12；理由原话是"现在的服务器倾向于用事件驱动(epoll)的模型"，另加"浏览器同时开很多连接"和"只有 netperf 到本机虚拟机有约 4% 的影响" | `E-23-git-remove-prequeue-2017.txt` 第 13 到 28 行 |
| E5 | 待办队列加上限是 2010 年(2.6.34 前后，Zhu Yi)，起因是可以用它耗光内存 | 对。2010-03-04，Zhu Yi，提交进了 2.6.34(`describe` 给 v2.6.34-rc2)；起因是 UDP netperf 在本机回环上把内存耗光，提交说明称它是"没有特权的用户可以搞崩系统"的漏洞。TCP 随后接入(`6b03a53a5ab7`) | `E-19-git-limit-backlog-2010.txt` 第 11 到 30 行 |
| E6 | 挂进待办时合并是 Eric Dumazet 2018 到 2019 年加的 | 提交是 Eric Dumazet 2018-11-27 写的(2018-11-30 合入)，但版本是 5.0(2019-03-03 发布)，不是 4.20；"2018 到 2019"可以这样理解：提交在 2018，发布在 2019 | `E-22-git-tcp-add-backlog-coalesce-2018.txt` 第 5 到 11 行 |
| E7 | `tcp_release_cb` 是 3.6(2012)随 TSQ 一起来的 | 对。TSQ 提交 46d3ceabd8d9 在 2012-07-11，`describe` 给 v3.6-rc1；它在 `struct proto` 里加 `release_cb` 回调。3.6 发布 2012-09-30 | `E-24-git-tsq-release-cb-2012.txt` 第 49 到 51 行；7 月 20 日的提交里写 "recently introduced tcp_release_cb()"：`E-25-git-timer-latency-release-cb-2012.txt` 第 25 行 |
| 范围 1 | 0.98 里已有 `sk->inuse` 和 `back_log`，那时只有一个 CPU，靠关中断 | 对 | `E-01-v098-inuse-backlog.txt` 第 30、48、63 行等(`cli()` / `sti()`) |
| 范围 2 | `lock_sock` / `bh_lock_sock` / `sock_owned_by_user` 的出现 | `lock_sock`：1.3.65；`bh_lock_sock`：2.3.4pre1；`sock_owned_by_user`：2.5.42(Benjamin LaHaise)；早期叫 `sk->users`(1.3.65)和 `sk->sock_readers`(2.1.30) | 见时间表 |
| 范围 4 | `tcp_low_latency` | 2.5.60(2003-01-26)，David S. Miller 基于 Andi Kleen 的补丁；2.4.0 里没有；4.14 删除 | `E-12-bk-tcp-low-latency-2003.txt`；`E-32-git-remove-low-latency-sysctl-2017.txt` |

## 5 回填前面文章的待核项

附录里没有给 E 点名要回填的待核项，不写。但第三篇 §6.4、§6.8 里有几句和本篇有关，核对如下(只列和我查到的有出入或需要注意的)：

- 第三篇 §6.4 说："记录上有一把锁。程序进 `tcp_recvmsg`、`tcp_sendmsg` 时先拿锁，出来时放。"v7.0 里的写法是自旋锁 `slock` 加整数 `owned`：`lock_sock()` 短暂拿自旋锁、把 `owned` 设 1，然后放掉自旋锁，程序在里面的这段时间用的是 `owned`，不是自旋锁(`E-16-v70-sock-c-lock-release.txt` 第 77 到 85 行；`E-15-v70-sock-h-lock-backlog.txt` 第 7 到 14 行)。第三篇的伪代码用了"小锁"和"占住这份记录"两个词来分，是对的；写第四篇正文时要把"锁"这个字分开用，否则读者会以为程序整段时间持着自旋锁。
- 第三篇 §6.8 说"待办队列有上限，放不下的包直接丢"：现在的上限公式见 2.3 第 8 条；放不下时丢包、计 `TCPBacklogDrop`，在 `tcp_add_backlog()` 里(`E-17-v70-tcp-add-backlog.txt` 第 133 到 145 行)。
- 第三篇 §6.8 里"确认在三个时机发出"(处理包当时、延迟确认定时器、程序 read 之后)：v7.0 里在待办处理过程中发确认，还有第四个时机——`TCP_ACK_DEFERRED` 标志，把符合条件的确认推迟到放手时由 `tcp_release_cb()` 发一次(`E-07-v70-defer-sites.txt` 第 20 到 25 行；`E-18-v70-tcp-release-cb.txt` 第 47 到 48 行)。这个标志是 6.7 起有的，默认开。第三篇的实测里没有区分哪次确认是它发的，这件事我没有查，写没查到；写正文的人如果要把"三个时机"写成"四个"，需要先问第三篇的作者。

## 6 没查到的

1. 1.3.65 引入 `lock_sock` / `release_sock` 的作者和理由：提交没有作者(导入提交)、没有说明。源码注释里只有"到细粒度 SMP 之前是安全的"(`E-03-v1365-lock-sock.txt` 第 68 到 69 行)。
2. 2.1.30 把 `users` 改名成 `sock_readers` 的理由：没有。
3. 2.1.119pre1 加原子变量和 `synchronize_bh()` 的作者和理由：没有。
4. 2.3.4pre1 自旋锁加占用标记的作者；"为什么不直接用一把普通的锁"的作者原话：没有。我只有 `E-06` 里的注释，以及我从代码读出的分工(2.3 里写明是我读出来的)。
5. 2.3.41pre2 `__release_sock()` 改成放开自旋锁处理待办的理由：没有(导入提交没有说明)。
6. 2.3.41pre2 加 prequeue 时的原始说明(邮件或提交说明)：没有。只有源码注释和 VJ 的原邮件。我翻了 2000 年 1 月 lkml 的作者索引，没有找到 Kuznetsov 宣布这个改动的邮件(索引里有他的其他帖子，没有一个标题提到 prequeue 或 header prediction；我没有逐封读)。
7. "为什么是 64 KB" "为什么 `1000x`" 之类的具体数：说明里没有给理由。64 KB 来自 4.9 提交，没有解释这个数。
8. 提交 6b03a53a5ab7(2010 TCP 接入上限)、f545a38f7458(上限变参数)、563d34d05786(MTU 通知)、c3f9b01849ef(3.14 修死锁)、144d56e91044(3.6 的引用计数 bug)、4505dc2a5228(6.7 清待办时调 release_cb)、1a9914884db5(5.4 批量清待办)：看了说明或标题，没有存档(存档数已到 45 的上限)，所以正文里不要直接引它们的原话；要用就让下一个助手补存。
9. BSD 一侧的软中断入口(`netisr` / `ipintr`)怎么处理收到的包：没存。
10. 2.1.8 `backlog_rcv` 引入的作者和理由：没有说明，没有存档。

## 7 和常见说法不一样的

1. 常见说法把 `sock_owned_by_user()` 当作最早的名字。实际上 0.98 叫 `sk->inuse`，1.3.65 叫 `sk->users`，2.1.30 叫 `sk->sock_readers`，2.5.42 才有这个宏，2007 年 `owner` 又变成整数 `owned`。
2. 常见说法把"自旋锁加占用标记"说成一开始就是一个东西。2.3.4pre1 之前的占用标记(`inuse` / `users` / `sock_readers`)不带自旋锁，也不能睡眠等待；2.3.4pre1 起才有睡眠等待。
3. 线索 E6 的"2018 到 2019"：提交日期 2018-11-27，进内核是 5.0，不是 4.20。
4. 提交日期陷阱：`linux-old` 里 "pre-2.3.4.." 提交的作者日期写 1999-05-14，比 2.3.3 的发布(1999-05-17)还早，所以不可信(`E-39-old-v234pre1-announce.txt` 第 7 行与 `E-44-lkml-9905-linus-233-hiatus.txt` 第 11 行对照)。
5. Linus 的提交说明里"scalable network code"在这一版就出现了，这和常说的"softnet 是 2.3.43"不矛盾：softnet(零件 D)是 2000-02，锁和待办的 SMP 化早了 8 个多月。
6. prequeue 注释里 VJ 邮件的日期写 "07 Sep 93"，邮件本身的 Date 行是 "Tue, 07 Sep 93 22:30:14 PDT"，收到时已经是 9 月 8 日(`E-37-vj-1993-header-prediction-mail.txt` 第 5 到 8、14 行)。两者一致。

## 8 给别的零件的线索

- 零件 D(三个入口、软中断)：2.3.4pre1(1999-05)的 "new scalable network code" 提交，改了 net/ipv4、net/core、驱动之外的很多文件(`E-39-old-v234pre1-announce.txt`)；它和 2.3.43 的 softnet 是两次改动。
- 零件 D / L：VJ 2006 讲稿 `E-38-vj-lca2006-slides.txt`(netchannels，第 14 到 26 页)，原文本记录第 2.4 节第 7 条和第 3 节已经用过两句。
- 零件 K(确认的三个时机)：6.7 的 `tcp_backlog_ack_defer`：`E-26-git-backlog-ack-defer-2023.txt`、`E-07-v70-defer-sites.txt` 第 8 到 31 行(`__tcp_ack_snd_check` 里的条件和注释)；这是附录 K 里待核 28 的一部分，那个零件的助手如果没有这两个存档可以直接用。
- 零件 J(定时器)：2.4.0 里定时器遇到占用就重新排(`E-11-v240-timer-blocked.txt`)，3.6 起改成标志(`E-25-git-timer-latency-release-cb-2012.txt`)；以及 2020 年 Eric 的 "inet: remove icsk_ack.blocked"(提交 b6b6d6533a14，v5.10-rc1，只看了 `describe`，没有读说明)。
- 零件 I(缓冲区)：待办上限用 `sk_rcvbuf`、`sk_sndbuf` 算(2.3 第 6、8 条)；`tcp_limit_output_bytes`(TSQ)的提交 `E-24-git-tsq-release-cb-2012.txt` 里有"~128KB"这个数。
- 提交 d2e9117c7aa9(John Heffner，2007-09-12，`owner` 改成整数 `owned`)：`describe` 给 v2.6.24-rc1，只看了说明没有存档。

## 9 存档清单

| 存档文件名 | 网址 | 是什么 | 一类/二类/三类 |
|---|---|---|---|
| `E-01-v098-inuse-backlog.txt` | https://cdn.kernel.org/pub/linux/kernel/Historic/old-versions/#linux-0.98:net/tcp/tcp.c | 0.98 的 inuse / back_log：struct 字段、收包入口、release_sock | 一类 |
| `E-02-v10-inuse-backlog.txt` | https://cdn.kernel.org/pub/linux/kernel/v1.0/linux-1.0.tar.gz#net/inet/tcp.c | 1.0 的同一段 | 一类 |
| `E-03-v1365-lock-sock.txt` | https://cdn.kernel.org/pub/linux/kernel/v1.3/linux-1.3.65.tar.gz#include/net/sock.h | 1.3.65 的 lock_sock / users / __release_sock | 一类 |
| `E-04-v200-users-backlog.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.0/linux-2.0.tar.gz#include/net/sock.h | 2.0.0 的 lock_sock、__release_sock、tcp_rcv | 一类 |
| `E-05-v220-sock-readers.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.2/linux-2.2.0.tar.gz#include/net/sock.h | 2.2.0 的 sock_readers、tcp_v4_rcv、tcp_v4_do_rcv | 一类 |
| `E-06-v234pre1-spinlock-lock.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.4.tar.gz#include/net/sock.h | 2.3.4pre1 的自旋锁版本(内容取自 "pre-2.3.4.." 提交) | 一类 |
| `E-07-v70-defer-sites.txt` | https://github.com/torvalds/linux/blob/v7.0/net/ipv4/tcp_input.c | v7.0 里"推迟到放手时"的各处：确认、两个定时器、sendmsg 清待办、recvmsg、sysctl 文档 | 一类 |
| `E-08-v240-socket-lock.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.4/linux-2.4.0.tar.gz#include/net/sock.h | 2.4.0 的 socket_lock_t、lock_sock、__lock_sock、__release_sock | 一类 |
| `E-09-v240-prequeue-vj-comment.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.4/linux-2.4.0.tar.gz#include/net/tcp.h | 2.4.0 的 tcp_v4_rcv 三选一、tcp_prequeue(带 VJ 注释)、tcp_recvmsg 里的使用 | 一类 |
| `E-10-v2341pre2-prequeue-first.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.41.tar.gz#include/net/tcp.h | 2.3.41pre2 的 prequeue 首次出现，及同一版的 __release_sock | 一类 |
| `E-11-v240-timer-blocked.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.4/linux-2.4.0.tar.gz#net/ipv4/tcp_timer.c | 2.4.0 定时器遇到占用就重试 | 一类 |
| `E-12-bk-tcp-low-latency-2003.txt` | https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=3ae4c190021a0521a268a416a9e2e01d24dbe4f5 | tcp_low_latency 的提交说明和文档 | 一类 |
| `E-13-v2612rc2-lock-backlog.txt` | https://github.com/torvalds/linux/blob/v2.6.12-rc2/include/net/sock.h | 2.6.12-rc2 的锁、待办、__release_sock、tcp_v4_rcv | 一类 |
| `E-14-v2612rc2-prequeue.txt` | https://github.com/torvalds/linux/blob/v2.6.12-rc2/include/net/tcp.h | 2.6.12-rc2 的 tcp_prequeue | 一类 |
| `E-15-v70-sock-h-lock-backlog.txt` | https://github.com/torvalds/linux/blob/v7.0/include/net/sock.h | v7.0 的 socket_lock_t、sk_backlog、sk_add_backlog、sock_owned_by_user | 一类 |
| `E-16-v70-sock-c-lock-release.txt` | https://github.com/torvalds/linux/blob/v7.0/net/core/sock.c | v7.0 的 __lock_sock、__release_sock、lock_sock_nested、release_sock | 一类 |
| `E-17-v70-tcp-add-backlog.txt` | https://github.com/torvalds/linux/blob/v7.0/net/ipv4/tcp_ipv4.c | v7.0 的 tcp_add_backlog(合并和上限)、tcp_v4_rcv 里的分流 | 一类 |
| `E-18-v70-tcp-release-cb.txt` | https://github.com/torvalds/linux/blob/v7.0/net/ipv4/tcp_output.c | v7.0 的 tcp_release_cb 和推迟标志 | 一类 |
| `E-19-git-limit-backlog-2010.txt` | https://github.com/torvalds/linux/commit/8eae939f1400326b06d0c9afe53d2a484a326871 | 2010 加待办上限的提交说明 | 一类 |
| `E-20-git-rmem-backlog-2010.txt` | https://github.com/torvalds/linux/commit/c377411f2494a931ff7facdbb3a6839b1266bcf6 | 上限里算上接收队列占用 | 一类 |
| `E-21-git-sk-add-backlog-too-aggressive-2012.txt` | https://github.com/torvalds/linux/commit/da882c1f2ecadb0ed582628ec1585e36b137c0f0 | TCP 上限改成 rcvbuf + sndbuf | 一类 |
| `E-22-git-tcp-add-backlog-coalesce-2018.txt` | https://github.com/torvalds/linux/commit/4f693b55c3d2d2239b8a0094b518a1e533cf75d5 | 挂进待办时合并 | 一类 |
| `E-23-git-remove-prequeue-2017.txt` | https://github.com/torvalds/linux/commit/e7942d0633c47c791ece6afa038be9cf977226de | 删 prequeue 的提交说明 | 一类 |
| `E-24-git-tsq-release-cb-2012.txt` | https://github.com/torvalds/linux/commit/46d3ceabd8d98ed0ad10f20c595ca784e34786c5 | TSQ 提交说明(release_cb 引入) | 一类 |
| `E-25-git-timer-latency-release-cb-2012.txt` | https://github.com/torvalds/linux/commit/6f458dfb409272082c9bfa412f77ff2fc21c626f | 定时器事件改用 release_cb | 一类 |
| `E-26-git-backlog-ack-defer-2023.txt` | https://github.com/torvalds/linux/commit/133c4c0d37175f510a10fa9bed51e223936073fc | 处理待办时推迟确认(6.7) | 一类 |
| `E-27-git-no-release-ownership-2023.txt` | https://github.com/torvalds/linux/commit/b49d252216e4f9e3030865b79d5ca16f050e4a19 | tcp_release_cb 不再放开占用 | 一类 |
| `E-28-git-sk-flush-backlog-tcp-sendmsg-2016.txt` | https://github.com/torvalds/linux/commit/d41a69f1d390fa3f2546498103cdcd78b30676ff | sendmsg 途中清待办 | 一类 |
| `E-29-git-owned-by-user-aio-2002.txt` | https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=3525bea4ce3bcd70f8072bf67e6ac9f76e201c06 | users 改 owner，新增 sock_owned_by_user | 一类 |
| `E-30-git-prequeue-care-2016.txt` | https://github.com/torvalds/linux/commit/0cef6a4c34b56a9a6894f2dad2fad4be789990e1 | prequeue 加 32 包上限 | 一类 |
| `E-31-lkml-0001-kleen-user-context-rx.txt` | https://lkml.iu.edu/hypermail/linux/kernel/0001.3/1225.html | 2000-01-30 Kleen 和 Kuznetsov 的两封邮件(第二封网址 .../1269.html) | 一类 |
| `E-32-git-remove-low-latency-sysctl-2017.txt` | https://github.com/torvalds/linux/commit/b6690b14386698ce2c19309abad3f17656bdfaea | 删 tcp_low_latency | 一类 |
| `E-33-git-backlog-premature-drops-2024.txt` | https://github.com/torvalds/linux/commit/ec00ed472bdb7d0af840da68c8c11bff9f4d9caa | 上限公式 rcvbuf 翻倍(6.10) | 一类 |
| `E-34-git-add-tcp-add-backlog-2016.txt` | https://github.com/torvalds/linux/commit/c9c3321257e1b95be9b375f811fb250162af8d39 | tcp_add_backlog 成函数、加 64 KB | 一类 |
| `E-35-v2634-sk-add-backlog.txt` | https://github.com/torvalds/linux/blob/v2.6.34/include/net/sock.h | 2.6.34 的 sk_add_backlog 上限 | 一类 |
| `E-36-v413-prequeue-last.txt` | https://github.com/torvalds/linux/blob/v4.13/net/ipv4/tcp_ipv4.c | 4.13(prequeue 最后一版)的 tcp_prequeue | 一类 |
| `E-37-vj-1993-header-prediction-mail.txt` | https://web.archive.org/web/2015/ftp://ftp.ee.lbl.gov/email/vanj.93sep07.txt | Van Jacobson 1993-09-07 邮件 | 一类 |
| `E-38-vj-lca2006-slides.txt` | http://www.lemis.com/grog/Documentation/vj/lca06vj.pdf | Van Jacobson 的 linux.conf.au 2006 讲稿 | 一类 |
| `E-39-old-v234pre1-announce.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.3/testing/ | "pre-2.3.4.." 提交说明(Linus) | 一类 |
| `E-40-bk-release-sock-resched-2005.txt` | https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=4ca0fab5343bf76841d2eb715ff0ce46f0edda02 | Ingo Molnar 的 cond_resched_softirq | 一类 |
| `E-41-bsd43-tcp-usrreq-splnet.txt` | https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_3/usr/src/sys/netinet/tcp_usrreq.c | 4.3BSD 的 tcp_usrreq(splnet) | 一类 |
| `E-42-kernelorg-dir-v25.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.5/ | 2.5 目录页(日期) | 二类 |
| `E-43-kernelorg-dir-v21.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.1/ | 2.1 目录页(日期) | 二类 |
| `E-44-lkml-9905-linus-233-hiatus.txt` | https://lkml.iu.edu/hypermail/linux/kernel/9905.2/0393.html | Linus 1999-05-17 的 2.3.3 邮件(日期) | 一类 |
| `E-45-v2315pre3-lock-split.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.15.tar.gz#include/net/sock.h | 2.3.15pre3 的 __lock_sock / __release_sock 拆分 | 一类 |
