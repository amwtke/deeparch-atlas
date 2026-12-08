# 零件 Y：Linux 网络代码这三十年是谁在写（调研记录）

说明：Y 不是第三篇里的某个机制，是给十二个零件共用的背景。第 2 节没有按“五个问题”写，改成按范围里的 1 到 7 项逐项写；第 8 项(版本日期表)在 `notes/Y-versions.tsv`。三个本地仓库叫 `linux-old`(0.01 到 2.4.0)、`linux-bk`(2.4.0 到 2.6.12-rc2)、`linux-git`(2.6.12-rc2 起)。`linux-old` 里每个提交是一个发布版本，提交标题给版本号；它的提交日期不用，日期的定法见 Y-versions.tsv。

先说几句总的结论：

- 第一版网络代码是 Ross Biro 写的，随 0.98(1992-09-29)进内核，当时叫 net-1，默认没有编进标准内核映像。1993-06-07 的 0.99.10 换成 Fred van Kempen 重写的 net-2；Alan Cox 在 Swansea 大学维护的修 bug 版本叫 Net2Debugged，1.0 时已经是内核里的版本，源码里 1.1.56 起打印 NET3，2.2.0pre5 起打印 NET4。
- 2.1 开发期(1996 到 1998)的 TCP 是几个人分头改的：Pedro Roque、Eric Schenk、Alexey Kuznetsov、David S. Miller、Andi Kleen；2.3.43(2000-02)加入 softnet。
- 2005 年以后 David S. Miller 是 net/ipv4/tcp*.c 绝大多数提交的合入人(2005 到 2018 每年占 87% 以上)，2024 年起 Jakub Kicinski 合入最多。Google 的一批人从 2010 年开始出现：Tom Herbert(2010-03)、Jerry Chu(2010-08)、Yuchung Cheng(2010-09)、Nandita Dukkipati(2010-12)、Neal Cardwell(2011-11)，Eric Dumazet 2012-04 起用 Google 邮箱。
- “为什么没有搬 BSD 的代码”：当事人原话只找到 Alan Cox 1999 年的一封邮件，他说了两个原因(AT&T 官司、许可证不兼容)；Ross Biro 和 Linus 本人就网络代码这件事的话没查到。

## 1 时间表

| 时间 | 内核版本 | 谁 | 改了什么 | 凭据(存档文件名 + 行号) |
|---|---|---|---|---|
| 1992-08-06 | 0.97.1 | Ross Biro；Linus 合入 | tcp-ip 的桩(stub)先进内核，tcpip 子目录没进 | `Y-15-old-0971.txt` 第 24 行 |
| 1992-09-29 | 0.98 | Ross Biro；Linus 合入 | net/tcp/ 目录(27 个文件，tcp.c 2524 行)首次进内核；Linus 称之为后来叫 net-1 的代码；默认没有编进标准映像 | `Y-17-old-098.txt` 第 13 行；`Y-17-old-098.txt` 第 29 行；`Y-30-linecounts.txt` 第 135 行 |
| 1993-02-09 | 0.99.5 | Ross Biro；Fred van Kempen 开始出现 | net-1 的修复，发送改用下半部；Fred 开始做 SLIP 行规程 | `Y-18-old-0995.txt` 第 13 行；`Y-18-old-0995.txt` 第 22 行 |
| 1993-06-07 | 0.99.10 | Fred van Kempen(net-2)，驱动 Donald Becker | 网络代码重新组织，net-1 被放弃，tcp.c 从 net/tcp/ 搬到 net/inet/(3124 行)；文件头第一作者仍是 Ross Biro，第二是 Fred | `Y-19-old-09910.txt` 第 13 行；`Y-19-old-09910.txt` 第 48 行；`Y-51-v09910-tcp-head.txt` 第 14 行 |
| 1993-09-19 | 0.99.13 | Alan Cox(Net2Debugged) | Linus 的说明里出现“net-2d”；net/inet/README 的标题是 NET2Debugged 1.22，署名 Alan，联系地址在 swan.ac.uk | `Y-20-old-09913.txt` 第 32 行；`Y-65-v09913k-net-readme.txt` 第 6 行 |
| 1993-11-28 | 0.99.14 | Alan Cox、Donald Becker 等 | “lots of networking bugs fixed” | `Y-21-old-09914.txt` 第 18 行 |
| 1994-02-02 | 0.99.15 | Alan Cox | 提交说明：Alan Cox is active in networking | `Y-22-old-09915.txt` 第 26 行 |
| 1994-03-14 | 1.0 | Alan Cox 的 Net2Debugged | net/inet/tcp.c 3725 行、sock.c 1896 行；启动打印 Net2Debugged [1.30] | `Y-30-linecounts.txt` 第 12 行；`Y-74-printk-names.txt` 第 8 行 |
| 1.1.4 到 1.1.56 | 1.1.x | Alan Cox(Swansea) | 源码里出现 NET3 的叫法：1.1.4 起注释里有 SUCS NET3，1.1.56 起打印 TCP/IP for NET3.017 | `Y-74-printk-names.txt` 第 11 行 |
| 1995-03-07 | 1.2.0 | Alan Cox | 打印 NET3.019；tcp.c 5097 行；af_inet.c 出现(1564 行)，sock.c 从 1896 行降到 574 行 | `Y-74-printk-names.txt` 第 16 行；`Y-30-linecounts.txt` 第 25 行 |
| 1995-06-12 | 1.3.0 | (没查到谁) | net/inet 改名 net/ipv4，net/core 出现，tcp.c 进 net/ipv4/ | `Y-79-first-appearances.txt` 第 10 行 |
| 1996-02-11 | 1.3.62 | (文件头没有改作者) | tcp.c 拆成 tcp.c、tcp_input.c、tcp_output.c、tcp_timer.c 四个文件 | `Y-79-first-appearances.txt` 第 11 行 |
| 1996-06-09 | 2.0.0 | Alan Cox | 打印 NET3.034/NET3.035；tcp.c 2123 行 + tcp_input.c 2135 行 + tcp_output.c 1191 行 + tcp_timer.c 301 行 | `Y-74-printk-names.txt` 第 24 行；`Y-30-linecounts.txt` 第 42 行 |
| 1996-11-09 | 2.1.8 | Pedro Roque(IPv6)；(IPv4 部分没查到) | tcp_ipv4.c 从 tcp.c / tcp_input.c / tcp_output.c 里拆出来；net/ipv6/tcp_ipv6.c 出现，作者 Pedro Roque | `Y-31-v218-tcp-ipv4-head.txt` 第 16 行；`Y-33-v218-tcp-ipv6-head.txt` 第 10 行 |
| 1997-03-03 | 2.1.28 | David S. Miller | include/net/sock.h、af_inet.c、raw.c 的改动记录第一次出现 David S. Miller：New socket lookup architecture | `Y-79-first-appearances.txt` 第 29 行 |
| 1997-03-26 | 2.1.30 | (列表) | MAINTAINERS 里第一次出现 netdev 邮件列表(netdev@roxanne.nuclecu.unam.mx) | `Y-52-maintainers-old.txt` 第 14 行 |
| 1997-07-07 | 2.1.44 | Andi Kleen | net/ipv4/syncookies.c 出现，文件头 Copyright (C) 1997 Andi Kleen | `Y-75-v2144-syncookies-head.txt` 第 8 行 |
| 1998-02(2.1.90pre1) | 2.1.90pre1 | David S. Miller | Linus：Davem 找到并修了 TCP 性能问题，2.2 代码冻结可以开始了 | `Y-76-old-pre90.txt` 第 11 行 |
| 1999-01-02 | 2.2.0pre5 | (没查到谁) | 启动打印 NET4: Linux TCP/IP 1.0 for NET4.0；socket.c 打印 Linux NET4.0 for Linux 2.2 | `Y-74-printk-names.txt` 第 33 行 |
| 1999-01-25 | 2.2.0 | David S. Miller、Andi Kleen、Alexey Kuznetsov | MAINTAINERS：NETWORKING [IPv4/IPv6] 这三人；tcp_ipv4.c 单独成文件，tcp.c 1775 行、tcp_input.c 2318 行 | `Y-52-maintainers-old.txt` 第 38 行；`Y-30-linecounts.txt` 第 61 行 |
| 1999-02(2.2.4pre-3) | 2.2.4pre-3 | David S. Miller | 加入对 Windows 和 Apple 的 TCP 实现“特性”的兼容补丁 | `Y-77-old-224pre3.txt` 第 14 行 |
| 2000-02-10 | 2.3.43 | Alexey Kuznetsov、David S. Miller | softnet：每个 CPU 一份 softnet_data、NET_RX_SOFTIRQ / NET_TX_SOFTIRQ；网卡驱动接口大改(tbusy / start / interrupt 删掉) | `Y-39-miller-softnet-readme.txt` 第 18 行；`Y-35-v2343-dev-c-head.txt` 第 22 行；`Y-68-v2343-softirq-head.txt` 第 13 行 |
| 2001-01-04 | 2.4.0 | (多人) | net/ipv4/ 多出 tcp_minisocks.c(2.4.0-test7pre1 起)；tcp_input.c 3853 行 | `Y-79-first-appearances.txt` 第 17 行；`Y-30-linecounts.txt` 第 105 行 |
| 2003-12-17 | 2.6.0 | David S. Miller、Alexey Kuznetsov、Pekka Savola、James Morris、Hideaki Yoshifuji | MAINTAINERS：NETWORKING [IPv4/IPv6] | `Y-52-maintainers-old.txt` 第 91 行 |
| 2010-03-16 | 2.6.35 | Tom Herbert(Google) | RPS：接收包按 CPU 分发 | `Y-55-git-herbert-rps.txt` 第 11 行 |
| 2010-08-27 | 2.6.37 | Jerry Chu(Google) | TCP_USER_TIMEOUT | `Y-57-git-chu-usertimeout.txt` 第 11 行 |
| 2010-09-24 | 2.6.36 | Yuchung Cheng(Google) | 第一个提交：TSO 下 FACK 标记丢包的修正 | `Y-58-git-cheng-first.txt` 第 11 行 |
| 2010-12-03 / 12-20 | 2.6.37 / 2.6.38 | Nandita Dukkipati(Google) | 接收窗口初始化的修正；默认初始接收窗口加到 10 个 MSS | `Y-60-git-dukkipati-first.txt` 第 11 行；`Y-61-git-dukkipati-initrwnd.txt` 第 11 行 |
| 2011-11-16 | 3.3 | Neal Cardwell(Google) | 第一个提交：用 DSACK 撤销拥塞窗口的缩减 | `Y-59-git-cardwell-first.txt` 第 11 行 |
| 2012-04-16 | 3.4 | Eric Dumazet(第一个 edumazet@google.com 的提交) | tcp_grow_window 对 GRO 大包的修正 | `Y-54-git-dumazet-google.txt` 第 6 行 |
| (v5.5) | 5.5 | Jakub Kicinski | 进入 MAINTAINERS 的 NETWORKING [GENERAL] | `Y-70-git-maintainers-net.txt` 第 125 行 |
| (v5.17 / v5.18) | 5.17 / 5.18 | Paolo Abeni；Eric Dumazet | 先后进入 NETWORKING [GENERAL] | `Y-70-git-maintainers-net.txt` 第 148 行；`Y-70-git-maintainers-net.txt` 第 159 行 |

注：“时间”列的日期按 Y-versions.tsv 的办法定；版本号 2.1.8、2.1.28 等的日期是 kernel.org 目录页上压缩包的日期，没有发布邮件对照。

## 2 按范围逐项

### 2.1 第一版网络代码：谁写的、哪一版进内核、当时叫什么；为什么不搬 BSD

结论：Ross Biro 写的，先在 0.97.1(1992-08-06)进来一个桩，完整的 net/tcp/ 目录在 0.98(1992-09-29)进来；当时 Linus 叫它 tcp/ip 0.8.1，后来才叫 net-1。至于为什么自己写：Alan Cox 的话是“从零写的，那时 BSD 看上去要被 AT&T 官司打死，许可证也已知不兼容”；Ross Biro 本人的解释和 Linus 针对网络代码的解释都没查到。

**谁、哪一版**。

> Ross Biro's tcp-ip stubs are there (but not the tcpip subdirectory: alpha-testers should know where to find that)

意思是：0.97.1 里有 Ross Biro 的 tcp-ip 桩，tcpip 子目录不在里面，参加内测的人知道去哪里拿。

来源：Linus Torvalds，Linux-0.97.1 公告，1992-08-06，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=11932f7c561bc8da6c46670226c69e7e1b。一类。存档 `Y-15-old-0971.txt` 第 24 行。


> 0.98 out in about a week: this is essentially 0.97.5 + the tcp/ip directory

意思是：Linus 在 0.97.5 的公告里预告：0.98 基本上就是 0.97.5 加上 tcp/ip 目录。

来源：Linus Torvalds，Linux-0.97.5 公告，1992-09-12，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=06a6b4131133b2b5aee6363557870d728b。一类。存档 `Y-16-old-0975.txt` 第 36 行。


> tcp/ip (0.8.1) is in.  It's not compiled into the standard bootimage, and you'd better be on the tcpip mailing-list to use it, but it's there.

意思是：0.98 带着 tcp/ip(版本 0.8.1)；它没有编进标准映像，想用最好订阅 tcpip 邮件列表。

来源：Linus Torvalds，Linux-0.98 公告，1992-09-29，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=49a5ead6f581d947f74bb0acab00edd2184f84a6。一类。存档 `Y-17-old-098.txt` 第 29 行。


> Real networking (TCP) merged! This is the now-called "net-1" code by Ross Biro.  Boy, was it ugly, but it made for a big jump from not having any at all.

意思是：真正的网络(TCP)合进来了，这就是后来叫 net-1 的 Ross Biro 的代码；很难看，但比完全没有跳了一大步。注意：这一段是后来补在提交说明最前面的总结，不是 1992 年的原公告。

来源：Linus Torvalds，Linux-0.98 的提交说明(原公告前面加的一段总结)，1992-09-29 版本，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=49a5ead6f581d947f74bb0acab00edd2184f84a6。一类。存档 `Y-17-old-098.txt` 第 13 行。

文件头佐证：0.98 的 net/tcp/tcp.c 文件头写 Copyright (C) 1992 Ross Biro，联系地址是他在 Stanford 的邮箱(`Y-80-v098-tcp-head.txt` 第 7 行、`Y-80-v098-tcp-head.txt` 第 23 行)；0.98 的 sock.c、ip.c、timer.c 我在本地也看过同样的头，没有存档，不当凭据用。

**为什么没有搬 BSD 的代码**。先把找到的当事人原话摆出来：

> The stack is original, so stop doing down the work of Ross Biro and Don Becker.  It was done _from scratch_.  At the time it looked like *BSD was going to be killed by the AT&T lawsuit and we already knew the licenses were incompatible.

意思是：栈是原创的，是从零写的；当时看上去 BSD 要被 AT&T 的官司打死，而且已经知道许可证不兼容。

来源：Alan Cox，linux-kernel 邮件 Re: [offtopic] funny BSD people，1999-08-15，https://lkml.iu.edu/hypermail/linux/kernel/9908.2/0147.html。一类(当事人，但是事后七年的回忆，写的是 net-2debugged 的人，不是 Ross Biro)。存档 `Y-10-lkml-9908-bsd.txt` 第 26 行。


> Linus gave them the FPU emu code (old version he wrote).

意思是：Linus 给他们的是自己写的旧版浮点模拟代码。这是在反驳“拿我们的数学模拟换他们的栈”的说法。

来源：Alan Cox，同一封邮件，1999-08-15，https://lkml.iu.edu/hypermail/linux/kernel/9908.2/0147.html。一类。存档 `Y-10-lkml-9908-bsd.txt` 第 24 行。

被他反驳的说法是同一封邮件里引用的别人的话：

> Net-2 was based on BSD's stack. They wanted our math emulator, we wanted their stack. We traded. But we've since gone to Net-3.

意思是：有人说 net-2 是基于 BSD 栈的，用数学模拟器换来的。

来源：sinster@balltech.net(被 Alan Cox 引用并反驳)，linux-kernel 邮件，1999-08，https://lkml.iu.edu/hypermail/linux/kernel/9908.2/0147.html。三类(后人转述，已被 Alan Cox 当场驳斥)。存档 `Y-10-lkml-9908-bsd.txt` 第 18 行。

Linus 在 0.99.10 公告里的话，说明 net-2 和 BSD 的发布版本无关：

> the networking code is reorganized (generally called "net-2", although unrelated to the BSD release).

意思是：网络代码重新组织了，一般叫 net-2，虽然它和 BSD 的那个发布版本(Net/2)没有关系。

来源：Linus Torvalds，Linux-0.99.10 公告，1993-06-07，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=54c93c05f69ea7c50db3febcb3097b73fe。一类。存档 `Y-19-old-09910.txt` 第 38 行。

同时期的使用文档(不是内核作者写的)：

> The Linux networking code is a brand new implementation of kernel based tcp/ip networking.  It has been developed from scratch and is not a port of any existing kernel networking code.

意思是：Linux 的网络代码是全新实现，从零开发，不是任何现有内核网络代码的移植。

来源：NET-2-HOWTO(署名人 Terry Dawson，不是内核作者)，Slackware 3.2 附带的副本，https://mirror.cs.princeton.edu/pub/mirrors/slackware/slackware-3.2/docs/NET-2-HOWTO。二类(同时期的文档，不是 Ross Biro/Linus/Alan 本人)。存档 `Y-14-net2-howto.txt` 第 74 行。

Linus 1993 年的访谈里只谈了 386BSD，没有谈网络代码：

> Actually, I have never even checked 386BSD out; when I started on Linux it wasn't available (although Bill Jolitz' series on it in Dr. Dobbs' Journal had started and were interesting), and when 386BSD finally came out, Linux was already in a state where it was so usable that I never really thought about switching.

意思是：Linus 说自己从来没看过 386BSD；他开始写 Linux 时它还没有，等它出来时 Linux 已经够用，没想过换。这不是在回答网络代码为什么不用 BSD 的。

来源：Linus Torvalds，Meta 杂志访谈(转载页)，1993 年，https://softpanorama.org/People/Torvalds/Interviews/linus1993.shtml(转载)。一类(访谈，转载页)。存档 `Y-11-linus-meta-1993.txt` 第 54 行。

Linux Network Administrators Guide 里提到另一件事：Matthias Urlichs 为 ISDN 驱动把一部分 BSD 网络代码放进过 Linux，这个项目后来没人维护了：

> Yet another implementation of TCP/IP networking came from Matthias Urlichs, who wrote an ISDN driver for Linux and FreeBSD. For this driver, he integrated some of the BSD networking code in the Linux kernel. That project, too is no longer being worked on.

意思是：还有一个 TCP/IP 实现来自 Matthias Urlichs，他给 Linux 和 FreeBSD 写 ISDN 驱动，为此把一部分 BSD 网络代码放进了 Linux 内核，这个项目也不再有人维护。

来源：Linux Network Administrators Guide 第 1.4 节(书的作者按 Y-08 第 28 行是 Olaf Kirch)，https://www.iitk.ac.in/LDP/LDP/nag2/x1312.html。三类(书里的追述)。存档 `Y-09-nag-linux-networking.txt` 第 31 行。

没查到：Ross Biro 本人为什么选择自己写；Linus 本人就“网络栈为什么不用 BSD 代码”说的话(1992 到 1993 年的 comp.os.linux / comp.os.minix 原帖没找到)。Alan Cox 那封邮件对原因的说法是回忆，且他说的是 net-2debugged 的立场。

### 2.2 早期几次换人，NET-1 / NET-2 / NET-2D / NET-3 / NET-4 各指什么

结论：net-1 = Ross Biro(0.98 到 0.99.9)；net-2 = Fred van Kempen 重写(0.99.10 起)；Net2Debugged(NET-2D) = Alan Cox 在 Swansea 大学维护的修 bug 版本，1993 年 9 月起出现，1.0 时就是内核里的版本；NET3 = 同一份代码改名，源码里 1.1.x 起出现；NET4 = 2.2.0pre5 起启动信息里的名字。各个叫法的出处不全是当事人的话，列在下面。

| 名字 | 谁 | 对应版本 | 凭据 |
|---|---|---|---|
| net-1 | Ross Biro | 0.97.1 桩，0.98 到 0.99.9 | `Y-17-old-098.txt` 第 13 行；`Y-18-old-0995.txt` 第 44 行 |
| net-2 | Fred van Kempen(驱动 Donald Becker) | 0.99.10 起 | `Y-19-old-09910.txt` 第 48 行 |
| NET-2D / Net2Debugged / Swansea | Alan Cox(Swansea University Computer Society) | 0.99.13(README 1.22)到 1.1.x(1.0 时打印 [1.30]) | `Y-65-v09913k-net-readme.txt` 第 6 行；`Y-74-printk-names.txt` 第 8 行 |
| NET3 | Alan Cox | 1.1.4 起注释里有；1.1.56 起打印 NET3.017；1.2.0 NET3.019；2.0.0 NET3.034/035 | `Y-67-v1156-net-readme.txt` 第 5 行；`Y-74-printk-names.txt` 第 16 行；`Y-74-printk-names.txt` 第 24 行 |
| NET4 | (没查到谁起的名) | 2.2.0pre5 起打印 NET4.0 | `Y-74-printk-names.txt` 第 33 行 |

**Ross Biro 为什么退出、Fred 为什么接手**。

> People finally gave up on net-1, Ross Biro grew tired of the flames, and net-2 appears with Fred van Kempen as maintainer.  This is the big switch-over version.

意思是：人们终于放弃了 net-1，Ross Biro 受够了骂，net-2 出现，Fred van Kempen 当维护者，这是大切换的版本。这一句是后来补在提交说明最前面的总结。

来源：Linus Torvalds，Linux-0.99.10 的提交说明，1993-06-07，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=54c93c05f69ea7c50db3febcb3097b73fe。一类。存档 `Y-19-old-09910.txt` 第 13 行。


> After some ugly flamish messages on the network, the original Linux NET author decided to quit the project, and I took over.

意思是：在网上一些难听的骂战之后，原来的 NET 作者决定退出，我接手了。

来源：Fred van Kempen，Linux Journal 访谈 Interview with Fred van Kempen，https://www.linuxjournal.com/node/2772。一类(当事人访谈，没找到访谈日期)。存档 `Y-12-lj-fred-van-kempen.txt` 第 77 行。


> The networking code has been mainly organized and rewritten by Fred van Kempen, with drivers by Donald Becker.

意思是：网络代码主要是 Fred van Kempen 整理重写的，驱动是 Donald Becker 的。

来源：Linus Torvalds，Linux-0.99.10 公告，1993-06-07，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=54c93c05f69ea7c50db3febcb3097b73fe。一类。存档 `Y-19-old-09910.txt` 第 48 行。

Ross 退出的月份，只有后人的书里有：

> After Ross quit active development in May 1993, Fred van Kempen began to work on a new implementation, rewriting major parts of the code.

意思是：1993 年 5 月 Ross 停止积极开发后，Fred van Kempen 开始做新实现，重写了大部分代码。

来源：Linux Network Administrators Guide 第 1.4 节(书的作者按 Y-08 第 28 行是 Olaf Kirch)，https://www.iitk.ac.in/LDP/LDP/nag2/x1312.html。三类(书里的追述)。存档 `Y-09-nag-linux-networking.txt` 第 19 行。

**Alan Cox 接手**。HOWTO 的说法：

> Alan Cox <iialan@www.uk.linux.org> proposed a solution to the problem designed to resolve the situation.  He proposed that he would take Fred's NET-2 code and debug it, making it reliable and stable so that it would satisfy the impatient user base while relieving that pressure from Fred allowing him to continue his work.

意思是：Alan Cox 提出：他拿 Fred 的 NET-2 代码去调试，做稳定，满足等不及的用户，同时让 Fred 不再受那份压力。

来源：NET3-4-HOWTO 第 4 章(存档里没找到作者署名)，https://www.iitk.ac.in/LDP/HOWTO/NET3-4-HOWTO-4.html。三类(后来的文档)。存档 `Y-08-net3-howto-history.txt` 第 17 行。


> Linus ultimately arbitrated and offered his support to Alan's development efforts and included Alan's code in the standard kernel source distribution.

意思是：Linus 最后裁决，支持 Alan 的开发，把 Alan 的代码放进标准内核源码。

来源：同上。三类(后来的文档)。存档 `Y-08-net3-howto-history.txt` 第 17 行。

一类资料里能直接看到的：Linus 在 0.99.13、0.99.14、0.99.15 的公告里依次提到 net-2d 的 arp 问题、Alan Cox 的网络修复、Alan 的活跃：

> one kludgy way to fix the wrong arp packets that have plagued net-2d (resulting in arp packets that had the first four bytes of the ethernet address as the IP address).

意思是：用一个粗糙的办法修了困扰 net-2d 的错误 arp 包(arp 包里 IP 地址那一栏填成了以太网地址的前四个字节)。

来源：Linus Torvalds，Linux-0.99.13 公告，1993-09-19，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=7f2bbbe9cd7b0d23de65b969940f53bfb2。一类。存档 `Y-20-old-09913.txt` 第 32 行。


> The networking code has been much maligned, and is not perfect by far yet, but it's getting its act together thanks to various developers and testers.

意思是：网络代码一直挨骂，离完美还远，但在许多开发者和测试者帮助下正在成形。

来源：Linus Torvalds，Linux-0.99.15 公告，1994-02-02，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=ff3128d85f30cc6005087fa372af9c8da4。一类。存档 `Y-22-old-09915.txt` 第 73 行。

Alan 自己写的 README(0.99.13 到 1.0 都在 net/inet/ 里)：

> Bug fixes and improvements for this section of the code should be mailed to iiitac@pyr.swan.ac.uk.

意思是：这一部分代码的 bug 修复和改进请寄到 iiitac@pyr.swan.ac.uk(Swansea 的邮箱)。

来源：Alan Cox，net/inet/README，Linux 0.99.13，https://cdn.kernel.org/pub/linux/kernel/Historic/v0.99/linux-0.99.13.tar.gz#net/inet/README。一类。存档 `Y-65-v09913k-net-readme.txt` 第 28 行。

Alan 的 CREDITS 条目自己写了任期：

> D: Linux Networking (0.99.10->2.0.29)

意思是：Linux 网络：0.99.10 到 2.0.29。

来源：Alan Cox，CREDITS 文件里自己的条目，Linux 2.2.0，https://cdn.kernel.org/pub/linux/kernel/v2.2/linux-2.2.0.tar.gz#CREDITS。一类。存档 `Y-72-credits.txt` 第 25 行。


> D: Original author of the Linux networking code

意思是：Linux 网络代码的原作者。

来源：CREDITS 里 Ross Biro 的条目，Linux 2.2.0。一类。存档 `Y-72-credits.txt` 第 18 行。


> D: NET-2

意思是：NET-2。

来源：CREDITS 里 Fred N. van Kempen 的条目，Linux 2.2.0。一类。存档 `Y-72-credits.txt` 第 41 行。

**NET3 改名**。NAG 的说法是 1.0 之后：

> After heavy debugging and numerous improvements to the code, he changed its name to Net-3 after Linux 1.0 was released.

意思是：经过大量调试和改进，他在 Linux 1.0 发布之后把它改名叫 Net-3。

来源：Linux Network Administrators Guide 第 1.4 节(书的作者按 Y-08 第 28 行是 Olaf Kirch)，https://www.iitk.ac.in/LDP/LDP/nag2/x1312.html。三类(书里的追述)。存档 `Y-09-nag-linux-networking.txt` 第 19 行。

源码里：1.0 还打印 Net2Debugged [1.30]，到 1.1.56 已经是 NET3.017，所以改名发生在 1.0 到 1.1.56 之间，具体哪一版没有逐版查。NET-2-HOWTO 说 NET-3 出现在 1.1.5 及以后，和源码里 1.1.4 起有 NET3 注释大体一致(`Y-14-net2-howto.txt` 第 56 行，该文档是 Slackware 3.2 的版本；源码一侧 `Y-79-first-appearances.txt` 第 47 行)。
**NET4**：只在源码里看到名字，没有找到解释它指什么的当事人原话。2.2.0pre5 这一版的提交说明是 Linus 谈换出页的，和网络无关(`Y-81-old-220pre5.txt` 第 15 行)。NAG 另有一句三类说法：

> The 2.2 and later kernels use the Net-4 version network support, which remains the standard official offering today.

意思是：2.2 和之后的内核用 Net-4 版的网络支持。

来源：Linux Network Administrators Guide 第 1.4 节(书的作者按 Y-08 第 28 行是 Olaf Kirch)，https://www.iitk.ac.in/LDP/LDP/nag2/x1312.html。三类(书里的追述)。存档 `Y-09-nag-linux-networking.txt` 第 19 行。

### 2.3 1.0、1.2、2.0 三个正式版里网络代码的状态

数字都是我在本地 linux-old 用 `git show <版本>:<文件> | wc -l` 数出来的，汇总存档在 `Y-30-linecounts.txt`；文件头作者来自 Y-26 到 Y-29。

| 版本 | TCP 相关文件(行数) | 其他网络核心文件(行数) | tcp 文件头列出的作者 |
|---|---|---|---|
| 1.0(1994-03-14) | net/inet/tcp.c 3725 | net/inet/sock.c 1896、skbuff.c 497、dev.c 1044、udp.c 646、icmp.c 443、arp.c 977、route.c 423 | Ross Biro、Fred N. van Kempen、Mark Evans、Corey Minyard、Florian La Roche，另有 Fixes 列表里大量的 Alan Cox；版本号写 1.0.16 05/25/93(`Y-26-v10-tcp-c-head.txt` 第 14 行) |
| 1.2.0(1995-03-07) | net/inet/tcp.c 5097 | net/inet/sock.c 574、af_inet.c 1564、skbuff.c 573、dev.c 1447、udp.c 735、route.c 672、arp.c 1281 | 十个人：Ross Biro、Fred van Kempen、Mark Evans、Corey Minyard、Florian La Roche、Charles Hedrick、Linus Torvalds、Alan Cox、Matthew Dillon、Arnt Gulbrandsen(`Y-27-v12-tcp-c-head.txt` 第 14 行) |
| 2.0.0(1996-06-09) | net/ipv4/tcp.c 2123、tcp_input.c 2135、tcp_output.c 1191、tcp_timer.c 301 | net/core/sock.c 551、skbuff.c 884、dev.c 1471；net/ipv4/af_inet.c 1732、ip_input.c 737、ip_output.c 1108、udp.c 868 | tcp_input.c 的文件头是十一个人(多了 Jorge Cwik)，FIXES 列了 Pedro Roque 和 Eric Schenk(`Y-28-v20-tcp-input-head.txt` 第 14 行；`Y-28-v20-tcp-input-head.txt` 第 28 行) |
| 2.2.0(1999-01-25) | tcp.c 1775、tcp_input.c 2318、tcp_ipv4.c 1936、tcp_output.c 1106、tcp_timer.c 638 | net/core/sock.c 1040、skbuff.c 379、dev.c 2017；net/ipv4/af_inet.c 1160 | tcp_input.c 的 Changes 里 Pedro Roque 一人列了：Fast Retransmit/Recovery、两个接收队列、重发队列由 TCP 自己管、新拥塞避免、首部预测(`Y-29-v22-tcp-input-head.txt` 第 29 行) |

观察：1.0 到 1.2.0 之间 tcp.c 从 3725 行长到 5097 行；2.0.0 起 tcp.c 拆成四个文件(1.3.62，见 `Y-79-first-appearances.txt`)，所以 2.0 以后看单个文件的行数不能和 1.x 直接比。作者名单在 1.2.0 之后基本没再加人，改动者改记在 Changes / FIXES 栏里。

### 2.4 2.1 开发期的重写，2.2 的 NET4

结论：2.1 开发期(1996-09 到 1998-12)不是一个人重写的。文件头和改动记录能看到的分工：Pedro Roque 做 IPv6，并且在 TCP 里做了快速重传/恢复、两个接收队列、首部预测；Eric Schenk 修了慢启动、延迟确认、糊涂窗口；Alexey Kuznetsov 从 1.3.42(1995-11)起就在改路由和 PMTU 发现；David S. Miller 从 2.1.28(1997-03)起做新的 socket 查找；Andi Kleen 写了 syncookies(1997)。注意：这些是文件头记录，不是“谁负责哪个模块”的官方分工。

| 人 | 在源码里第一次出现的版本 | 记录的内容 | 凭据 |
|---|---|---|---|
| Alexey Kuznetsov | 1.1.25 af_inet.c；1.3.42 route.c / tcp.c | Socket death error in accept()；路由大改；Path MTU discovery | `Y-79-first-appearances.txt` 第 22 行；`Y-79-first-appearances.txt` 第 38 行；`Y-79-first-appearances.txt` 第 39 行 |
| Pedro Roque | 1.1.38 ip.c；2.1.8 tcp_ipv6.c | Fix mtu/length error in ip_forward；IPv6 的 TCP | `Y-79-first-appearances.txt` 第 24 行；`Y-33-v218-tcp-ipv6-head.txt` 第 10 行 |
| Eric Schenk | 1.3.87 tcp.c | 接收端糊涂窗口；慢启动、延迟 ACK、快速重传的修正 | `Y-79-first-appearances.txt` 第 26 行；`Y-29-v22-tcp-input-head.txt` 第 39 行 |
| Andi Kleen | 2.1.10 起；2.1.44 syncookies.c | 异常处理；syncookies | `Y-79-first-appearances.txt` 第 33 行；`Y-75-v2144-syncookies-head.txt` 第 8 行 |
| David S. Miller | 2.1.28 | New socket lookup architecture | `Y-79-first-appearances.txt` 第 29 行 |

所以线索 Y4 的名单整体对，但时间线要往前挪：Kuznetsov 和 Pedro Roque 在 2.1 之前的 1.1.x、1.3.x 就已经在网络代码里了。

2.1 到 2.2 的外部描述：

> I just put a pre-90 on ftp.kernel.org, and I'm happy to report that Davem seems to have found and fixed the TCP performance problem, which means that the code-freeze for 2.2 is going to go into effect shortly..

意思是：Linus：我刚把 pre-90 放上 ftp.kernel.org，高兴地报告 Davem 好像找到并修好了 TCP 性能问题，所以 2.2 的代码冻结很快就能开始。

来源：Linus Torvalds，2.1.90pre1 公告，1998-02，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=2e2d67a0849d48e38da4ec9be8ec699fe1。一类(提交说明里转载的公告)。存档 `Y-76-old-pre90.txt` 第 11 行。


> David worked in the compatibility patches to work around some of the Windows TCP stack "features" (and Apple too, for that matter), and we want to get this well tested.

意思是：David 加进了兼容补丁，绕开 Windows(以及 Apple)TCP 实现的一些“特性”，我们想把这个测透。

来源：Linus Torvalds，2.2.4pre-3 公告，1999-02，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=05f42711a5f929b127d809e867c10be518。一类(提交说明里转载的公告)。存档 `Y-77-old-224pre3.txt` 第 13 行。

**2.2 开机打印的 NET4**。Y-74 里能看到：2.2.0pre5 起，`net/ipv4/af_inet.c` 打印 `NET4: Linux TCP/IP 1.0 for NET4.0`，`net/socket.c` 打印 `Linux NET4.0 for Linux 2.2`；2.2.0pre4 还是 `TCP/IP for NET3.037`(`Y-74-printk-names.txt` 第 43 行)。我只能确定这是协议族整体的版本名从 NET3 改成 NET4，没有找到当事人解释这个名字的含义，也没找到是谁改的。

### 2.5 2.3.43 的 softnet 和 2.4

结论：对。softnet 在 2.3.43pre7 进来(本地 linux-old 里 `struct softnet_data` 和 `NET_RX_SOFTIRQ` 第一次出现的版本是 2.3.43pre7)，正式版 2.3.43 的压缩包日期是 2000-02-10。人：David S. Miller 当天(2000-02-10)发邮件讲驱动接口怎么改；dev.c 文件头 Additional Authors 里有 Alexey Kuznetsov；kernel/softirq.c 里有 Kuznetsov 的签名(990903，1999-09)。“两人合做 softnet”这句话，没有找到哪份资料直接这样写。


> A major interface change for the networking drivers just occurred in 2.3.43-7 and at the request of Linus I'm going to post here a brief description of what needs to be done to fix up the drivers which are still not fixed.

意思是：网络驱动接口刚在 2.3.43-7 里发生大改，应 Linus 的要求，我发一份简短说明，讲还没改的驱动要怎么改。

来源：David S. Miller，linux-kernel 邮件 New network driver interface changes, README，2000-02-10，https://lkml.iu.edu/hypermail/linux/kernel/0002.1/0408.html。一类。存档 `Y-39-miller-softnet-readme.txt` 第 18 行。


> The tbusy, start, and interrupt members are now gone.

意思是：tbusy、start、interrupt 这几个成员没有了。

来源：David S. Miller，同上。一类。存档 `Y-39-miller-softnet-readme.txt` 第 25 行。


> Rewritten. Old one was good in 2.2, but in 2.3 it was immoral. --ANK (990903)

意思是：重写了。旧的在 2.2 里还行，在 2.3 里不合适。--ANK(1999-09-03)。ANK 应该是 Alexey N. Kuznetsov 的缩写(我的推断)。

来源：Alexey Kuznetsov，kernel/softirq.c 注释，Linux 2.3.43，https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.43.tar.gz#kernel/softirq.c。一类。存档 `Y-68-v2343-softirq-head.txt` 第 13 行。


> No shared variables, all the data are CPU local.

意思是：没有共享变量，所有数据都是每个 CPU 自己的。

来源：同上。一类。存档 `Y-68-v2343-softirq-head.txt` 第 23 行。

softnet 的前兆：2.3.41pre2 的 `include/net/sock.h` 里已有注释 “NOTE: When softnet goes in replace _irq with _bh!”(`Y-79-first-appearances.txt` 里的 2.3.41pre2 一节)，说明在 2000-01 底之前计划就在了。
**2.4**：2.4.0 压缩包日期 2001-01-04(Linus 的邮件 "And oh, btw.."，见 Y-versions.tsv)。网络这一块 2.3.43 到 2.4.0 之间的明显变化：net/ipv4/ 多了 tcp_minisocks.c(2.4.0-test7pre1，2000-08)，tcp_input.c 从 3521 行到 3853 行，tcp.c 从 2329 到 2472 行(`Y-30-linecounts.txt`)。2.4.20 带进了 NAPI(LWN 的说法)：

> 2.4.20 includes new e1000 and eepro100 drivers, the JFS journaling filesystem, the new wireless API, the "block I/O from high memory" patch, the BeOS filesystem, the NAPI high-performance networking code

意思是：2.4.20 带进了新的 e1000 和 eepro100 驱动、JFS、新的无线 API、高端内存块 IO 补丁、BeOS 文件系统、NAPI 高性能网络代码。

来源：LWN，Kernel development 周报，2002-12，https://lwn.net/Articles/16836/。二类。存档 `Y-47-lwn-2420.txt` 第 70 行。

### 2.6 2002 年以后：维护者的变化；netdev 邮件列表

结论：2.0.0 的 MAINTAINERS 里网络(通用)是 Alan Cox 一个人；2.2.0 起变成 “Networking Teak”(原文如此)通用 + David S. Miller、Andi Kleen、Alexey Kuznetsov 管 IPv4/IPv6；之后几十年名单一直有 Miller，Kuznetsov 到 5.10(2020)还在，Kicinski 5.5(2020 初)起、Abeni 5.17、Dumazet 5.18 进了 NETWORKING [GENERAL]。实际合入提交的人：2005 到 2018 每年 Miller 占 87% 以上，2024 年起 Jakub Kicinski 合入最多。

各版本的 MAINTAINERS 摘录在 `Y-52-maintainers-old.txt`(2.0.0 到 2.6.12-rc2)和 `Y-70-git-maintainers-net.txt`(2.6.12 到 7.0，每个发布标签都查了，只在文字变了的标签处打印)。变化点(第一个出现新文字的标签，前一个标签是旧文字)：

| 版本 | 变化 | 凭据 |
|---|---|---|
| 2.0.0 | 通用：P: Alan Cox，M: net-patches@lxorguk.ukuu.org.uk，L: linux-net@vger.rutgers.edu | `Y-52-maintainers-old.txt` 第 21 行 |
| 2.1.30 | 第一次出现 netdev 邮件列表 netdev@roxanne.nuclecu.unam.mx(挂在 Miller 和 Eric Schenk 那一条) | `Y-52-maintainers-old.txt` 第 14 行 |
| 2.2.0 | 通用：Networking Teak，netdev@nuclecu.unam.mx；IPv4/IPv6：Miller、Andi Kleen、Alexey Kuznetsov，列表 netdev@roxanne.nuclecu.unam.mx | `Y-52-maintainers-old.txt` 第 27 行 |
| 2.3.43 | 通用：Networking Team，netdev@oss.sgi.com | `Y-52-maintainers-old.txt` 第 45 行 |
| 2.6.0 | IPv4/IPv6：Miller、Kuznetsov、Pekka Savola、James Morris、Hideaki Yoshifuji(Andi Kleen 在 2.5.0 到 2.6.0 之间不见了，没查哪一版) | `Y-52-maintainers-old.txt` 第 109 行 |
| 2.6.12 | 列表改成 netdev@vger.kernel.org(2.6.12-rc2 还是 oss.sgi.com) | `Y-70-git-maintainers-net.txt` 第 10 行 |
| 2.6.30 / 2.6.31 | 2.6.30：通用栏从 Networking Team 改成 David S. Miller 一人；2.6.31：条目写法改成姓名加邮箱 | `Y-70-git-maintainers-net.txt` 第 87 行 |
| 4.13 | IPv4/IPv6 栏里 James Morris、Patrick McHardy 不见了 | `Y-70-git-maintainers-net.txt` 第 112 行 |
| 5.5 | 通用：加 Jakub Kicinski | `Y-70-git-maintainers-net.txt` 第 122 行 |
| 5.11 | IPv4/IPv6：Kuznetsov 不见，加 David Ahern | `Y-70-git-maintainers-net.txt` 第 133 行 |
| 5.17 / 5.18 | 通用：加 Paolo Abeni / 加 Eric Dumazet | `Y-70-git-maintainers-net.txt` 第 144 行 |
| 6.2 | IPv4/IPv6：Yoshifuji 不见，剩 Miller 和 David Ahern | `Y-70-git-maintainers-net.txt` 第 169 行 |
| 6.7 | 通用栏多了一行 P: Documentation/process/maintainer-netdev.rst(到 7.0 不变) | `Y-70-git-maintainers-net.txt` 第 181 行 |

**David Miller 做了二十年左右？** MAINTAINERS 里 2005 年(2.6.12)到 7.0 都有他的名字；合入数据：
按 `Y-71-git-tcp-stats.txt`(只统计 net/ipv4/tcp*.c 的非合并提交，起点 2005-04)，合入人那张表里：2005 年 133 个提交 Miller 合入 123 个(92%)，2015 年 242 个里 237 个(98%)，2018 年 230 个里 204 个，2020 年 200 个里 121 个，2022 年 212 个里 106 个，2023 年 187 个里 82 个，2024 年 168 个里 Kicinski 85 个、Miller 42 个，2025 年 190 个里 Kicinski 134 个、Miller 14 个(见 `Y-71-git-tcp-stats.txt` 第 31 行 之后各年)。所以“Miller 二十年左右”按合入这一项是对的，大约 2005 到 2023，交接发生在 2019 到 2024。这是我从提交数据推的，没有找到宣布交接的原话。
**netdev 邮件列表哪年开的**：没查到开设时间。能确定的上下界：2.0.0(1996-06)的 MAINTAINERS 没有，2.1.30(1997-03-26)的 MAINTAINERS 有，所以开设在 1996-06 到 1997-03 之间或者更早(MAINTAINERS 文件本身 1.3.68 才有，更早的不知道)。托管地从 nuclecu.unam.mx(UNAM，墨西哥)到 oss.sgi.com(2.3.43 时)再到 vger.kernel.org(2.6.12)。在线存档：marc.info 的 linux-netdev 最早的帖子是 2000-01，openwall 的存档从 2006 年才开始，都不是开设时间。

### 2.7 2010 年前后 Google 的一批人

结论：从提交邮箱看，对。统计 `net/ipv4/tcp*.c`(2005-04 起，4129 个非合并提交)，Eric Dumazet 2010 年起每年都是作者数第一(2010 到 2025 年间只有 2022 年 Kuniyuki Iwashima 60 个压过他的 48 个)；Yuchung Cheng、Neal Cardwell 在 2012 到 2018 年常在前五。各人第一次提交：

| 人 | 第一个提交(作者日期) | 版本 | 方向 | 凭据 |
|---|---|---|---|---|
| Eric Dumazet | 2005-06-22(用 cosmosbay.com 邮箱，改 net/socket.c 里一个 strlen)；2012-04-16 起用 google.com | 2.6.13；3.4 | 第一个提交改 net/socket.c(去掉一次 strlen)；2012-04 的这个提交修 GRO 大包下的 tcp_grow_window | `Y-53-git-dumazet-first.txt` 第 11 行；`Y-54-git-dumazet-google.txt` 第 6 行 |
| Tom Herbert | 2010-03-16 | 2.6.35 | RPS、RFS(多核分包) | `Y-55-git-herbert-rps.txt` 第 11 行；`Y-56-git-herbert-rfs.txt` 第 13 行 |
| Jerry Chu | 2010-08-27 | 2.6.37 | TCP_USER_TIMEOUT | `Y-57-git-chu-usertimeout.txt` 第 11 行 |
| Yuchung Cheng | 2010-09-24 | 2.6.36 | 第一个提交是 TSO 下 FACK 标记丢包的修正(丢包恢复) | `Y-58-git-cheng-first.txt` 第 11 行 |
| Nandita Dukkipati | 2010-12-03 | 2.6.37；2.6.38 | 初始窗口 10 个 MSS | `Y-60-git-dukkipati-first.txt` 第 11 行；`Y-61-git-dukkipati-initrwnd.txt` 第 11 行 |
| Neal Cardwell | 2011-11-16 | 3.3 | DSACK 撤销拥塞窗口缩减 | `Y-59-git-cardwell-first.txt` 第 11 行 |

版本是 `git describe --contains` 的输出(见 `Y-71-git-tcp-stats.txt` 末尾；形如 v2.6.35-rc1~473，取标签里的版本号)。Nandita Dukkipati 在整个内核里只有 6 个提交(`Y-71-git-tcp-stats.txt` 最后一行)。Tom Herbert 的第一个提交是 RPS 本身(全内核，不限 TCP 文件)。
当事人原话，两条：

> Problem statement: Protocol processing done in the NAPI context for received packets is serialized per device queue and becomes a bottleneck under high packet load.

意思是：问题是：收包在 NAPI 上下文里做的协议处理，每个设备队列内是串行的，包多时成了瓶颈。

来源：Tom Herbert，提交 0a9627f2649a rps: Receive Packet Steering，2010-03-16，https://github.com/torvalds/linux/commit/0a9627f2649a02bea165cfd529d7bcb625c2fcad。一类。存档 `Y-55-git-herbert-rps.txt` 第 16 行。


> However, an initial congestion window of 10 mss is useless unless a TCP receiver advertises an initial receive window of at least 10 mss.

意思是：但是除非接收方通告至少 10 个 MSS 的初始接收窗口，否则 10 个 MSS 的初始拥塞窗口没有用。

来源：Nandita Dukkipati，提交 356f039822b8 TCP: increase default initial receive window，2010-12-20，https://github.com/torvalds/linux/commit/356f039822b8d802138f7121c80d2a9286976dbd。一类。存档 `Y-61-git-dukkipati-initrwnd.txt` 第 30 行。

“Google 的人”只按邮箱域名判断(google.com)，不代表他们在这个提交时的工作内容。Kuniyuki Iwashima 2022 年大量提交，他在 net/ipv4/tcp*.c 的 99 个提交里 amazon 邮箱 75 个(含 amazon.co.jp)、google.com 23 个，所以不属于 2010 年前后那一批(`Y-71-git-tcp-stats.txt` 末尾的邮箱分布)。此外 Laurent Chavey(chavey@google.com)2009-12-15 有一个改 tcp 文件的提交(rtnetlink 设置 TCP 初始接收窗口)，早于上表所有人，只有这一个提交。

## 3 外面的源头

Y 不借用外部协议文本。BSD 一侧的相关材料：Alan Cox 那封邮件(Y-10)是唯一当事人说法；Linus 在 0.99.10 里写 net-2 “和 BSD 的发布无关”。BSD Net/2、4.3BSD-Reno 的发布时间、USL 诉 BSDi 官司的起止时间我这次没有打开原始材料，不写。

## 4 线索核对

| 线索编号 | 线索说的 | 结果 | 凭据 |
|---|---|---|---|
| Y1 | 第一版是 Ross Biro 写的，1992 年随 0.98 进内核 | 对，细节：0.97.1(1992-08-06)先进来一个桩，0.98(1992-09-29)才有 net/tcp/ 目录；0.98 时 Linus 叫它 tcp/ip 0.8.1，net-1 是后来的叫法；默认没有编进标准映像 | `Y-15-old-0971.txt` 第 24 行；`Y-17-old-098.txt` 第 29 行；`Y-17-old-098.txt` 第 14 行 |
| Y2 | Fred van Kempen 接手做了 NET-2；Alan Cox 另维护一个修 bug 的分支 NET-2D，后来成了主线，再后来叫 NET-3 | 大体对。Fred 在 0.99.10(1993-06-07)接手，对；Alan 的版本叫 Net2Debugged、署 Swansea，到 1.0 已是内核里的版本，对；叫 NET3 的最早在源码里是 1.1.4(注释)和 1.1.56(启动打印)，对；“NET-2D”这个名字在不同资料里指 Fred 的最后一版或 Alan 的调试版，两种说法都有(NAG 说 Net-2d 是 0.99.10 里 Fred 的第一次公开发布，HOWTO 说 NET-2D 是 Alan 的调试版)，没能分清 | `Y-19-old-09910.txt` 第 48 行；`Y-09-nag-linux-networking.txt` 第 19 行；`Y-08-net3-howto-history.txt` 第 17 行；`Y-74-printk-names.txt` 第 11 行 |
| Y3 | 没有搬 BSD 代码，常见说法是当时 BSD 代码正在打官司(USL 诉 BSDi) | 半对。Alan Cox 的原话是 AT&T 官司加许可证不兼容两个原因，他没有提 USL 或 BSDi 的名字；Ross Biro 与 Linus 本人的话没查到 | `Y-10-lkml-9908-bsd.txt` 第 27 行 |
| Y4 | 2.1 重写 TCP 的主要是 Kuznetsov 和 Miller，还有 Pedro Roque(IPv6)、Eric Schenk、Andi Kleen | 人名对，分工见 2.4 节；Kuznetsov、Pedro Roque 在源码里比 2.1 早得多(1.1.x、1.3.x)；Miller 在源码里第一次是 2.1.28 | `Y-79-first-appearances.txt` 第 22 行；`Y-79-first-appearances.txt` 第 29 行 |
| Y5 | softnet 是 2.3.43，2000 年初，Kuznetsov 和 Miller | 版本和时间对(2.3.43pre7，压缩包 2000-02-10)；人名各有部分凭据，没有一份资料把两人和 softnet 直接写在一起 | `Y-39-miller-softnet-readme.txt` 第 18 行；`Y-68-v2343-softirq-head.txt` 第 13 行 |
| Y6 | Miller 做了二十年左右的网络维护者；现在 MAINTAINERS 里是 Kicinski、Abeni、Dumazet 等 | 对。MAINTAINERS 里 7.0 的通用栏是 Miller、Dumazet、Kicinski、Abeni 四人，Miller 仍在名单里；按合入提交，Miller 2005 到 2023 是主力，2024 起是 Kicinski | `Y-70-git-maintainers-net.txt` 第 181 行；`Y-71-git-tcp-stats.txt` 第 31 行 |
| Y7 | Dumazet、Cheng、Cardwell、Dukkipati、Herbert、Chu 属于 Google 这一批 | 对(按提交邮箱域名)，各人第一次提交见 2.7 节；Dumazet 比其他人早很多进入网络栈(2005)，用 Google 邮箱是 2012-04 起 | `Y-71-git-tcp-stats.txt` 第 56 行 |

## 5 回填前面文章的待核项

没有(附录里 Y 没有点名)。

## 6 没查到的

- Ross Biro 本人为什么自己写网络栈、为什么没用 BSD 代码：没有他本人的话。
- Linus 本人就网络栈不用 BSD 代码说的话：没查到(只找到他对 386BSD 的访谈，和网络栈无关)。
- Ross Biro 退出的原话和确切日期：只有 NAG(三类)写 1993 年 5 月；Fred 的访谈只说“难听的骂战”。
- Alan Cox 接手的当事人原话(1993 年的发帖)：没找到。HOWTO 和 NAG 的说法互相有出入(见线索 Y2)。
- NET3 改名发生在 1.0 到 1.1.56 之间的哪一版：没有逐版查。
- NET4 这个名字是谁起的、指什么：没查到当事人说法。
- 2.1 开发期谁在哪一版改了什么的细目：只用了文件头和改动记录，没有逐个提交(linux-old 每个版本只有一个提交)，也没读 David Miller、Kuznetsov 当时的邮件。
- softnet 的作者分工(谁写了哪部分)：没找到直接资料。
- netdev 邮件列表的开设日期；Miller 把合入工作交给 Kicinski 的宣布。
- 1.3.0 的 net/inet 改名 net/ipv4 是谁做的；1.3.62 拆 tcp.c 是谁做的。
- 2.2.0pre5 的发布日期(linux-old 提交日期不可用，没找到发布邮件)；1.1.x 各版的日期(kernel.org 的 v1.1 目录里没有找到对应的压缩包)。
- 各版本发布邮件对照：1.3.0、1.3.42、1.3.62、2.1.x、2.3.43 只有压缩包日期；2.2.0 没有正式公告(LWN 的原话)。
- USL 诉 BSDi 官司的起止日期和 Net/2 的内容：没有打开原始资料。

## 7 和常见说法不一样的

- 常见说法“因为 BSD 在打官司所以没搬 BSD 代码”：当事人 Alan Cox 的原话说了官司和许可证不兼容两条，并且强调代码是“从零写的”；没有证据显示 Linux 曾打算搬 BSD 代码再放弃。同时存在的说法 “net-2 用数学模拟器换来的 BSD 栈” 被 Alan 当场驳斥(Y-10)。
- “net-1”这个名字：0.98 时 Linus 叫它 tcp/ip 0.8.1；net-1 是 net-2 出现后追叫的。
- Ross Biro 的 tcp-ip 在 0.97.1 就有桩，并非 0.98 才第一次出现。
- 0.98 时网络代码默认没有编进标准内核映像，需要订阅 tcpip 列表才能用。
- Kuznetsov、Pedro Roque 参与 Linux 网络代码比“2.1 开发期”早：源码改动记录里 1995 年就有(1.1.25、1.1.38、1.3.42)。
- 1.0(1994-03-14)的发布日期：Linus 本人的发布帖是 14 日，kernel.org 目录里压缩包日期是 13 日。1.2.0 反过来：压缩包 7 日，Linus 帖子 8 日。
- Eric Dumazet 不是 2010 年才出现的 Google 人：他 2005 年就在提交网络代码(别的邮箱)，2012-04 起才用 google.com。

## 8 给别的零件的线索

- A(socket)：0.99.10 的 net/socket.c 文件头 Authors：Orest Zborowski、Ross Biro、Fred N. van Kempen(`Y-50-v09910-socket-head.txt` 第 10 行；net/socket.c 在 0.96a 就加进来了(本地 linux-old log)，早于网络代码。NET3-4-HOWTO 说 Orest Zborowski 做了最早的 BSD socket 编程接口(`Y-08-net3-howto-history.txt` 第 14 行，三类)。
- B(查表)：1.3.62 的 tcp_input.c 里有“Cached last hit socket”(th_cache_saddr 等)，2.1.8 的 tcp_ipv4.c 里还在(`Y-31-v218-tcp-ipv4-head.txt` 第 49 行)；David S. Miller 的 “New socket lookup architecture” 是 2.1.28(`Y-32-v22-tcp-ipv4-head.txt` 第 32 行，2.2.0 的 tcp_ipv4.c 文件头)。
- D(软中断、NAPI)：David Miller 2000-02-10 的驱动接口说明(`Y-39-miller-softnet-readme.txt`)、kernel/softirq.c 的设计注释(`Y-68-v2343-softirq-head.txt` 第 22 行起)、include/linux/interrupt.h 里 NET_TX_SOFTIRQ / NET_RX_SOFTIRQ(`Y-69-v2343-interrupt-h.txt`)、net_rx_action(`Y-37-v2343-dev-c-rxaction.txt`)。2.4.20 带进 NAPI 的 LWN 说法在 `Y-47-lwn-2420.txt`。
- F(syncookies)：`net/ipv4/syncookies.c` 在 2.1.44pre3(本地 linux-old 第一次出现)，文件头 “Copyright (C) 1997 Andi Kleen / Based on ideas by D.J.Bernstein and Eric Schenk”(`Y-75-v2144-syncookies-head.txt` 第 9 行)，印证线索 F3。
- G/H(重发、拥塞)：2.2.0 的 tcp_input.c Changes 栏把快速重传/恢复、新拥塞避免、首部预测记在 Pedro Roque 名下(`Y-29-v22-tcp-input-head.txt` 第 29 行)；2.0.0 的 tcp_input.c FIXES 里 Eric Schenk 的慢启动、延迟 ACK 修正(`Y-28-v20-tcp-input-head.txt` 第 28 行)。
- H：Nandita Dukkipati 把默认初始接收窗口加到 10 个 MSS 的提交 356f039822b8(2.6.38)，说明里有 IW10 的实验数字(平均延迟改善约 10%，重传率增加 0.5%)(`Y-61-git-dukkipati-initrwnd.txt`)；注意这是接收窗口，不是 H 零件要找的初始拥塞窗口提交。
- I：Linus 的 2.2.0-final(1999-01-20)说明里提到 TCP 重传修正(`Y-41-lkml-220-final.txt`)。
- J：TCP_USER_TIMEOUT 的提交 dca43c75e7e5(2.6.37，Jerry Chu，2010-08-27)，说明里有“可能要 20 分钟”的现状描述(`Y-57-git-chu-usertimeout.txt`)。
- L：RPS 的提交 0a9627f2649a(2.6.35)和 RFS 的提交 fec5e652e58f(`Y-55-git-herbert-rps.txt`、`Y-56-git-herbert-rfs.txt`)。

## 9 存档清单

| 存档文件名 | 网址 | 是什么 | 一类/二类/三类 |
|---|---|---|---|
| `Y-01-kernelorg-dir-v10.txt` | https://cdn.kernel.org/pub/linux/kernel/v1.0/ | kernel.org v1.0 目录页 | 一类(目录页，日期凭据) |
| `Y-02-kernelorg-dir-v12.txt` | https://cdn.kernel.org/pub/linux/kernel/v1.2/ | kernel.org v1.2 目录页 | 一类(目录页) |
| `Y-03-kernelorg-dir-v20.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.0/ | kernel.org v2.0 目录页 | 一类(目录页) |
| `Y-04-kernelorg-dir-v22.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.2/ | kernel.org v2.2 目录页 | 一类(目录页) |
| `Y-05-kernelorg-dir-v23.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.3/ | kernel.org v2.3 目录页 | 一类(目录页) |
| `Y-06-kernelorg-dir-v24.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.4/ | kernel.org v2.4 目录页 | 一类(目录页) |
| `Y-07-kernelorg-dir-v26.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.6/ | kernel.org v2.6 目录页 | 一类(目录页) |
| `Y-08-net3-howto-history.txt` | https://www.iitk.ac.in/LDP/HOWTO/NET3-4-HOWTO-4.html | NET3-4-HOWTO 第 4 章：网络开发史 | 三类 |
| `Y-09-nag-linux-networking.txt` | https://www.iitk.ac.in/LDP/LDP/nag2/x1312.html | Linux Network Administrators Guide 1.4 节 | 三类 |
| `Y-10-lkml-9908-bsd.txt` | https://lkml.iu.edu/hypermail/linux/kernel/9908.2/0147.html | Alan Cox 1999-08-15 linux-kernel 邮件 | 一类 |
| `Y-11-linus-meta-1993.txt` | https://softpanorama.org/People/Torvalds/Interviews/linus1993.shtml | Linus 1993 年 Meta 访谈(转载) | 一类(转载) |
| `Y-12-lj-fred-van-kempen.txt` | https://www.linuxjournal.com/node/2772 | Fred van Kempen 的 Linux Journal 访谈 | 一类 |
| `Y-14-net2-howto.txt` | https://mirror.cs.princeton.edu/pub/mirrors/slackware/slackware-3.2/docs/NET-2-HOWTO | NET-2-HOWTO(Slackware 3.2 副本) | 二类(同时期文档) |
| `Y-15-old-0971.txt` | https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=11932f7c561bc8da6c46670226c69e7e1b557c47 | 0.97.1 提交说明 | 一类 |
| `Y-16-old-0975.txt` | https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=06a6b4131133b2b5aee6363557870d728b2f498b | 0.97.5 提交说明 | 一类 |
| `Y-17-old-098.txt` | https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=49a5ead6f581d947f74bb0acab00edd2184f84a6 | 0.98 提交说明 | 一类 |
| `Y-18-old-0995.txt` | https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=04eebd907664635393e3b66251dca726e4a561cf | 0.99.5 提交说明 | 一类 |
| `Y-19-old-09910.txt` | https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=54c93c05f69ea7c50db3febcb3097b73fe58ef97 | 0.99.10 提交说明 | 一类 |
| `Y-20-old-09913.txt` | https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=7f2bbbe9cd7b0d23de65b969940f53bfb2dcde48 | 0.99.13 提交说明 | 一类 |
| `Y-21-old-09914.txt` | https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=63af886f07b23c1bd9c69534b53faacf890b1f0a | 0.99.14 提交说明 | 一类 |
| `Y-22-old-09915.txt` | https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=ff3128d85f30cc6005087fa372af9c8da4c668de | 0.99.15 提交说明 | 一类 |
| `Y-23-old-10.txt` | https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=a068026b4a060e822892a64d5107fb58c45743ef | 1.0 提交说明 | 一类 |
| `Y-24-linus-10-announce.txt` | https://www.krsaborio.net/linux/research/1994/0314.htm | Linus 的 1.0 发布帖(krsaborio.net 转载 Usenet) | 一类(转载) |
| `Y-26-v10-tcp-c-head.txt` | https://cdn.kernel.org/pub/linux/kernel/v1.0/linux-1.0.tar.gz#net/inet/tcp.c | 1.0 net/inet/tcp.c 文件头 | 一类 |
| `Y-27-v12-tcp-c-head.txt` | https://cdn.kernel.org/pub/linux/kernel/v1.2/linux-1.2.0.tar.gz#net/inet/tcp.c | 1.2.0 net/inet/tcp.c 文件头 | 一类 |
| `Y-28-v20-tcp-input-head.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.0/linux-2.0.tar.gz#net/ipv4/tcp_input.c | 2.0.0 net/ipv4/tcp_input.c 文件头 | 一类 |
| `Y-29-v22-tcp-input-head.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.2/linux-2.2.0.tar.gz#net/ipv4/tcp_input.c | 2.2.0 net/ipv4/tcp_input.c 文件头 | 一类 |
| `Y-30-linecounts.txt` | https://cdn.kernel.org/pub/linux/kernel/v1.0/linux-1.0.tar.gz#net | 本地数的各版本网络文件行数 | 一类(本地统计) |
| `Y-31-v218-tcp-ipv4-head.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.8.tar.gz#net/ipv4/tcp_ipv4.c | 2.1.8 tcp_ipv4.c 文件头 | 一类 |
| `Y-32-v22-tcp-ipv4-head.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.2/linux-2.2.0.tar.gz#net/ipv4/tcp_ipv4.c | 2.2.0 tcp_ipv4.c 文件头 | 一类 |
| `Y-33-v218-tcp-ipv6-head.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.8.tar.gz#net/ipv6/tcp_ipv6.c | 2.1.8 tcp_ipv6.c 文件头 | 一类 |
| `Y-34-v1342-route-head.txt` | https://cdn.kernel.org/pub/linux/kernel/v1.3/linux-1.3.42.tar.gz#net/ipv4/route.c | 1.3.42 route.c 文件头 | 一类 |
| `Y-35-v2343-dev-c-head.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.43.tar.gz#net/core/dev.c | 2.3.43 net/core/dev.c 文件头 | 一类 |
| `Y-36-v2343-dev-c-softnet.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.43.tar.gz#net/core/dev.c | 2.3.43 dev.c softnet 一段 | 一类 |
| `Y-37-v2343-dev-c-rxaction.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.43.tar.gz#net/core/dev.c | 2.3.43 dev.c net_rx_action | 一类 |
| `Y-38-lkml-0002-1-index.txt` | https://lkml.iu.edu/hypermail/linux/kernel/0002.1/index.html | lkml 2000 年 2 月上半月索引 | 二类(日期凭据) |
| `Y-39-miller-softnet-readme.txt` | https://lkml.iu.edu/hypermail/linux/kernel/0002.1/0408.html | David Miller 2000-02-10 驱动接口说明邮件 | 一类 |
| `Y-40-lwn-linus-260-mail.txt` | https://lwn.net/Articles/63621/ | Linus 的 2.6.0 发布邮件(LWN 转载) | 一类(转载) |
| `Y-41-lkml-220-final.txt` | https://lkml.iu.edu/hypermail/linux/kernel/9901.2/1084.html | Linus 的 2.2.0-final 邮件 | 一类 |
| `Y-42-lwn-linus-240.txt` | http://lwn.net/2001/0111/a/lt-2.4.php3 | Linus 的 2.4.0 邮件(LWN 转载) | 一类(转载) |
| `Y-43-lwn-19990128.txt` | https://lwn.net/1999/0128/ | LWN 1999-01-28 周报 | 二类 |
| `Y-44-lkml-9606-20out.txt` | https://lkml.iu.edu/hypermail/linux/kernel/9606.1/0085.html | 1996-06-09 lkml 邮件(引用 Linus 的 2.0 发布) | 二类 |
| `Y-46-linus-12-announce.txt` | https://www.krsaborio.net/linux/research/1995/0308.htm | Linus 的 1.2.0 发布帖(转载 Usenet) | 一类(转载) |
| `Y-47-lwn-2420.txt` | https://lwn.net/Articles/16836/ | LWN 2002-12 周报(2.4.20) | 二类 |
| `Y-48-kernelorg-dir-v13.txt` | https://cdn.kernel.org/pub/linux/kernel/v1.3/ | kernel.org v1.3 目录页 | 一类(目录页) |
| `Y-49-kernelorg-dir-v21.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.1/ | kernel.org v2.1 目录页 | 一类(目录页) |
| `Y-50-v09910-socket-head.txt` | https://cdn.kernel.org/pub/linux/kernel/Historic/v0.99/linux-0.99.10.tar.z#net/socket.c | 0.99.10 net/socket.c 文件头 | 一类 |
| `Y-51-v09910-tcp-head.txt` | https://cdn.kernel.org/pub/linux/kernel/Historic/v0.99/linux-0.99.10.tar.z#net/inet/tcp.c | 0.99.10 net/inet/tcp.c 文件头 | 一类 |
| `Y-52-maintainers-old.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.4/linux-2.4.0.tar.gz#MAINTAINERS | 2.0.0 到 2.6.12-rc2 的 MAINTAINERS 网络段 | 一类 |
| `Y-53-git-dumazet-first.txt` | https://github.com/torvalds/linux/commit/f31f5f051269746179b01017fc5e3dcf6b37c67e | Dumazet 第一个提交 | 一类 |
| `Y-54-git-dumazet-google.txt` | https://github.com/torvalds/linux/commit/4d846f02392a710f9604892ac3329e628e60a230 | Dumazet 第一个 google.com 提交 | 一类 |
| `Y-55-git-herbert-rps.txt` | https://github.com/torvalds/linux/commit/0a9627f2649a02bea165cfd529d7bcb625c2fcad | Tom Herbert RPS 提交 | 一类 |
| `Y-56-git-herbert-rfs.txt` | https://github.com/torvalds/linux/commit/fec5e652e58fa6017b2c9e06466cb2a6538de5b4 | Tom Herbert RFS 提交 | 一类 |
| `Y-57-git-chu-usertimeout.txt` | https://github.com/torvalds/linux/commit/dca43c75e7e545694a9dd6288553f55c53e2a3a3 | Jerry Chu TCP_USER_TIMEOUT 提交 | 一类 |
| `Y-58-git-cheng-first.txt` | https://github.com/torvalds/linux/commit/b3de7559afbb7a8a35b4be975a6adf6c5e3cdca0 | Yuchung Cheng 第一个提交 | 一类 |
| `Y-59-git-cardwell-first.txt` | https://github.com/torvalds/linux/commit/5628adf1a0ff39b9e76e1a8e1c94dadabfd46914 | Neal Cardwell 第一个提交 | 一类 |
| `Y-60-git-dukkipati-first.txt` | https://github.com/torvalds/linux/commit/b1afde60f2b9ee8444fba4e012dc99a3b28d224d | Nandita Dukkipati 第一个提交 | 一类 |
| `Y-61-git-dukkipati-initrwnd.txt` | https://github.com/torvalds/linux/commit/356f039822b8d802138f7121c80d2a9286976dbd | Nandita Dukkipati 初始接收窗口提交 | 一类 |
| `Y-62-git-tag-dates.txt` | https://github.com/torvalds/linux/tags | git 发布标签日期表(2.6.12 到 7.0) | 一类(本地统计) |
| `Y-63-bk-v260.txt` | https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=67e9bb60cdf60c3ead23020c96090e722895f47a | bk 里 Linux 2.6.0 提交 | 一类 |
| `Y-65-v09913k-net-readme.txt` | https://cdn.kernel.org/pub/linux/kernel/Historic/v0.99/linux-0.99.13.tar.gz#net/inet/README | 0.99.13 net/inet/README(Alan Cox) | 一类 |
| `Y-66-v10-net-readme.txt` | https://cdn.kernel.org/pub/linux/kernel/v1.0/linux-1.0.tar.gz#net/inet/README | 1.0 net/inet/README | 一类 |
| `Y-67-v1156-net-readme.txt` | https://cdn.kernel.org/pub/linux/kernel/v1.1/linux-1.1.56.tar.gz#net/inet/README | 1.1.56 net/inet/README | 一类 |
| `Y-68-v2343-softirq-head.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.43.tar.gz#kernel/softirq.c | 2.3.43 kernel/softirq.c 文件头 | 一类 |
| `Y-69-v2343-interrupt-h.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.43.tar.gz#include/linux/interrupt.h | 2.3.43 interrupt.h | 一类 |
| `Y-70-git-maintainers-net.txt` | https://github.com/torvalds/linux/blob/v7.0/MAINTAINERS | 2.6.12 到 7.0 的 MAINTAINERS 网络段变化 | 一类(本地统计) |
| `Y-71-git-tcp-stats.txt` | https://github.com/torvalds/linux/commits/master/net/ipv4 | net/ipv4/tcp*.c 提交按作者、合入人、年份统计 | 一类(本地统计) |
| `Y-72-credits.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.2/linux-2.2.0.tar.gz#CREDITS | 2.2.0、2.4.0 的 CREDITS 摘录 | 一类 |
| `Y-73-old-099.txt` | https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=fe6f294c882ea59a5a59349e54e1ccae3a8e4c23 | 0.99 提交说明 | 一类 |
| `Y-74-printk-names.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.2/linux-2.2.0.tar.gz#net | 各版本启动打印的 NET 名字 | 一类 |
| `Y-75-v2144-syncookies-head.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.44.tar.gz#net/ipv4/syncookies.c | 2.1.44 syncookies.c 文件头 | 一类 |
| `Y-76-old-pre90.txt` | https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=2e2d67a0849d48e38da4ec9be8ec699fe10a17b3 | 2.1.90pre1 提交说明 | 一类 |
| `Y-77-old-224pre3.txt` | https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=05f42711a5f929b127d809e867c10be518d35f41 | 2.2.4pre-3 提交说明 | 一类 |
| `Y-78-v1125-afinet-head.txt` | https://cdn.kernel.org/pub/linux/kernel/v1.1/linux-1.1.25.tar.gz#net/inet/af_inet.c | 1.1.25 af_inet.c 文件头 | 一类 |
| `Y-79-first-appearances.txt` | https://cdn.kernel.org/pub/linux/kernel/v2.4/linux-2.4.0.tar.gz#net | 各文件和人名第一次出现的版本(本地统计) | 一类(本地统计) |
| `Y-80-v098-tcp-head.txt` | https://cdn.kernel.org/pub/linux/kernel/Historic/v0.98/linux-0.98.tar.gz#net/tcp/tcp.c | 0.98 net/tcp/tcp.c 文件头 | 一类 |
| `Y-81-old-220pre5.txt` | https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=9fe12ccd7ecf2213d1440e8f6f2007ac061f5900 | 2.2.0pre5 提交说明 | 一类 |

(合计 77 个：一类 70、二类 5、三类 2。标“本地统计”的存档是我在本地仓库里用命令数出来的，网址写的是对应内容公开可查的地址。)
