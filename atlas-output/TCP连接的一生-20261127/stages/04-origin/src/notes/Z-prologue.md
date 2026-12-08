# 开场：Linux 出现之前，TCP 的规则已经定了（调研记录）

## 1 时间表
| 时间 | 内核版本 | 谁 | 改了什么 | 凭据 |
|---|---|---|---|---|
| 1974-05 | 无 | Cerf、Kahn | 论文提出主机之间端到端的协议，里面有"窗口"流量控制 | Z-11 |
| 1974-12 | 无 | Cerf、Dalal、Sunshine | RFC 675，第一份 TCP 规格，包头有 16 位窗口大小 | Z-01 |
| 1977-08-15 | 无 | Postel | IEN 2 批评 TCP 同时做端到端和网络层的事，建议拆开 | Z-09 |
| 1981-09 | 无 | Postel（编） | RFC 793，TCP 的正式规格 | Z-02 |
| 1981-11 / 1983-01-01 | 无 | Postel | RFC 801：计划到 1983-01-01 全部从 NCP 换成 IP/TCP | Z-03 |
| 1982-07 | 无 | Clark | RFC 813：窗口和确认的实现策略 | Z-12 |
| 1983-07-29 | 无 | 加州大学伯克利 | 4.2BSD 的 tcp.h，注明"Per RFC 793" | Z-16 |
| 1984-01-06 | 无 | Nagle | RFC 896：拥塞崩溃、小包问题 | Z-04 |
| 1986-10 | 无 | Jacobson 等 | LBL 到伯克利吞吐从 32 Kbps 掉到 40 bps | Z-10 |
| 1988-10 / 1988-11 | 无 | Jacobson、Braden | RFC 1072 窗口放大选项；Jacobson 拥塞避免论文 | Z-20、Z-10 |
| 1989-10 | 无 | Braden（编） | RFC 1122 主机要求 | Z-05 |
| 1991-09-17 | Linux 0.01 | Torvalds | 文件清单里没有网络代码 | Z-17 |
| 1992-05 / 1992-09-29 | 0.96a / 0.98 | Biro 等 | 0.96a 只有 AF_UNIX；0.98 才出现 net/tcp/tcp.c | Z-18、Z-19 |
| 1992-05 | 无 | Jacobson、Braden、Borman | RFC 1323 取代 1072 | Z-06 |
| 2014-09 / 2022-08 | 无 | Borman 等 / Eddy 编 | RFC 7323、RFC 9293 | Z-07、Z-08 |

## 2 按时间列事实

### 2.1 1974-05：论文里已经有窗口，说是借自 CYCLADES

结论：Cerf 和 Kahn 的论文（IEEE Trans. on Communications 第 22 卷第 5 期，1974 年 5 月）在重发那一节里就写了一个窗口办法：发送方不会在没收到确认时多发过 w 个字节，这 w 个字节叫窗口。论文说这个办法类似法国 CYCLADES 系统的做法。

> A window strategy, similar to that used by the [...] French CYCLADES system (voie virtuelle transmission [...] is proposed here (see Fig. 10).

意思是：这里提出一种窗口办法，类似法国 CYCLADES 系统里用的那种。

来源：Cerf、Kahn，A Protocol for Packet Network Intercommunication，IEEE Trans. on Communications 第 22 卷第 5 期，1974 年 5 月，https://www.cs.princeton.edu/courses/archive/fall06/cos561/papers/cerf74.pdf。一类。存档 `Z-11-cerf-kahn-1974.txt` 第 419 行。

这份存档是两栏排版转成的文本，左右两栏的字会交错在一行里，所以引文用 [...] 隔开，各段按顺序取自同一栏。

> We assume that the sender [...] will not transmit more than w bytes without [...] receiving an acknowledgment. The w bytes serve as [...] the window (see Fig. 11).

意思是：假设发送方在没有收到确认时，发的字节不超过 w 个。这 w 个字节就是窗口。

来源：同上。一类。存档 `Z-11-cerf-kahn-1974.txt` 第 425 行。

### 2.2 1974-12：RFC 675，包头里有 16 位的窗口大小

结论：第一份 TCP 规格 RFC 675（1974 年 12 月，Cerf、Dalal、Sunshine）里，连接记录里有发送窗口和接收窗口，包头里有一栏 16 位的窗口大小，单位是字节。文里没有解释为什么是 16 位。

> 16 bits: Window size (in octets)

意思是：16 位：窗口大小，单位是字节（octet）。

来源：Cerf、Dalal、Sunshine，RFC 675，1974 年 12 月，https://www.rfc-editor.org/rfc/rfc675.txt。一类。存档 `Z-01-rfc675.txt` 第 963 行。

> Send window [measures buffer space at foreign TCP]

意思是：发送窗口，用来衡量对方 TCP 那边的缓冲区空间。

来源：同上。一类。存档 `Z-01-rfc675.txt` 第 664 行。

### 2.3 1977-08：IEN 2，Postel 说应该拆成两层

结论：Postel 在 1977 年 8 月 15 日的 IEN 2 里写，TCP 同时当主机之间的端到端协议和网络间的打包与选路协议，违反了分层，应当另设一个网络间协议，TCP 只做主机之间的端到端。这是一份建议。实际拆成 IP 和 TCP 是哪一天，我没有在存档里找到，所以不写具体年月。

> We are screwing up in our design of internet protocols by violating the principle of layering.

意思是：我们设计网络间协议时在搞砸事情，因为违反了分层原则。

来源：Postel，IEN 2，1977 年 8 月 15 日，https://www.rfc-editor.org/ien/ien2.txt。一类。存档 `Z-09-ien2.txt` 第 32 行。

> I suggest that a new distinct internetwork protocol is needed, and that TCP be used strictly as a host level end to end protocol.

意思是：他建议另设一个网络间协议，TCP 只做主机一级的端到端协议。

来源：同上。一类。存档 `Z-09-ien2.txt` 第 36 行。

### 2.4 1981-09：RFC 793

结论：RFC 793（1981 年 9 月）是 TCP 的正式规格，一直用到 2022 年被 RFC 9293 取代。窗口在里面是接收方报给发送方的数，从确认号算起，单位是字节，包头里 16 位。同样没有解释为什么是 16 位。

> The receiving TCP reports a "window" to the sending TCP. This window specifies the number of octets, starting with the acknowledgment number, that the receiving TCP is currently prepared to receive.

意思是：接收方 TCP 向发送方 TCP 报一个窗口，说的是从确认号起，它现在准备好接收的字节数。

来源：Postel（编），RFC 793，1981 年 9 月，https://www.rfc-editor.org/rfc/rfc793.txt。一类。存档 `Z-02-rfc793.txt` 第 792 行。

> Window: 16 bits

意思是：窗口栏占 16 位。

来源：同上。一类。存档 `Z-02-rfc793.txt` 第 1160 行。

### 2.5 1981-11 到 1983-01：全网换成 IP/TCP

结论：RFC 801（1981 年 11 月，Postel）给的目标是 1983 年 1 月 1 日前从 NCP 全部换成 IP/TCP。我只核到了计划，没有存到"1983-01-01 那天确实切换完成"的记录。

> The goal is to make a complete switch over from the NCP to IP/TCP by 1 January 1983.

意思是：目标是在 1983 年 1 月 1 日前，从 NCP 完全换成 IP/TCP。

来源：Postel，RFC 801，1981 年 11 月，https://www.rfc-editor.org/rfc/rfc801.txt。一类。存档 `Z-03-rfc801.txt` 第 107 行。

### 2.6 1982-07：RFC 813，Clark 讲窗口和确认怎么实现

结论：Clark 的 RFC 813（1982 年 7 月）说规格里写了窗口和确认两个机制，但按规格实现也可能做出很差的性能。

> The window mechanism is a flow control tool.

意思是：窗口机制是一种流量控制的工具。

来源：Clark，RFC 813，1982 年 7 月，https://www.rfc-editor.org/rfc/rfc813.txt。一类。存档 `Z-12-rfc813.txt` 第 83 行。

### 2.7 1983-07-29：4.2BSD 带着 TCP/IP 发行

结论：伯克利 4.2BSD 里 netinet/tcp.h 的版本行是 83/07/29，文件注释写明按 RFC 793 实现，包头结构里有 16 位的窗口栏 th_win。我只核到了这个文件的日期，没有存到"4.2BSD 哪天发行"的原始公告，所以发行日期不写。

> Per RFC 793, September, 1981.

意思是：按 RFC 793（1981 年 9 月）。

来源：BSD 4.2 源码 sys/netinet/tcp.h（版本行 83/07/29），https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/src/sys/netinet/tcp.h。一类。存档 `Z-16-bsd42-tcp-h.txt` 第 10 行。

> u_short th_win; /* window */

意思是：th_win 是 u_short（16 位无符号），注释写 window。

来源：同上。一类。存档 `Z-16-bsd42-tcp-h.txt` 第 28 行。

### 2.8 1984-01：RFC 896，拥塞崩溃第一次有名字

结论：Nagle 的 RFC 896（1984 年 1 月 6 日）说 IP 和 TCP 一起用时会出现拥塞崩溃，并把小包问题和源抑制问题当作两个要解决的问题。

> IP gateways are vulnerable to a phenomenon we call "congestion col- lapse"

意思是：IP 网关容易遇到一种现象，作者叫它拥塞崩溃。

来源：Nagle，RFC 896，1984 年 1 月 6 日，https://www.rfc-editor.org/rfc/rfc896.txt。一类。存档 `Z-04-rfc896.txt` 第 27 行。

### 2.9 1986-10：吞吐掉到千分之一

结论：Jacobson 论文说，1986 年 10 月起互联网出现了一连串拥塞崩溃，LBL 到伯克利的吞吐从 32 Kbps 掉到 40 bps，差一千倍。论文版本日期是 1988 年 11 月（存档第 12 行），会议是 1988 年 8 月的 SIGCOMM（参考文献里出现 Stanford, CA, Aug. 1988）。

> In October of ’86, the Internet had the first of what became a series of ‘congestion col- lapses’. During this period, the data throughput from LBL to UC Berkeley (sites separated by 400 yards and two IMP hops) dropped from 32 Kbps to 40 bps.

意思是：1986 年 10 月，互联网出现了后来成串的拥塞崩溃的第一次。这期间 LBL 到伯克利（相隔 400 码、两跳 IMP）的吞吐从 32 Kbps 掉到 40 bps。

来源：Jacobson，Congestion Avoidance and Control，1988 年，https://ee.lbl.gov/papers/congavoid.pdf。一类。存档 `Z-10-jacobson-1988.txt` 第 29 行。

### 2.10 1988-10 到 1992-05：窗口那一栏不够大，加了倍数

结论：窗口放大选项最早出现在 RFC 1072（1988 年 10 月，Jacobson、Braden），不是 RFC 1323。RFC 1323（1992 年 5 月）取代了它，RFC 7323（2014 年 9 月）再取代 RFC 1323。三份讲窗口栏限制时都只说了"栏是 16 位，所以最大 65K"，没有说当初为什么定成 16 位。

> The TCP header uses a 16 bit field to report the receive window size to the sender. Therefore, the largest window that can be used is 2**16 = 65K bytes.

意思是：TCP 包头用 16 位的栏向发送方报接收窗口大小，所以最大窗口是 2 的 16 次方，约 65K 字节。

来源：Jacobson、Braden，RFC 1072，1988 年 10 月，https://www.rfc-editor.org/rfc/rfc1072.txt。一类。存档 `Z-20-rfc1072.txt` 第 66 行。

> To circumvent this problem, we propose a new TCP option to allow windows larger than 2**16. This option will define an implicit scale factor, to be used to multiply the window size value found in a TCP header to obtain the true window size.

意思是：为绕开这个限制，建议加一个新的 TCP 选项，允许大于 2 的 16 次方的窗口。选项定一个隐含的倍数，用它乘包头里的窗口值，得到真正的窗口。

来源：同上。一类。存档 `Z-20-rfc1072.txt` 第 72 行。

> To circumvent this problem, Section 2 of this memo defines a new TCP option, "Window Scale", to allow windows larger than 2**16.

意思是：RFC 1323 把这个选项正式定名为 Window Scale。

来源：Jacobson、Braden、Borman，RFC 1323，1992 年 5 月，https://www.rfc-editor.org/rfc/rfc1323.txt。一类。存档 `Z-06-rfc1323.txt` 第 129 行。

### 2.11 1989-10：RFC 1122

结论：RFC 1122（1989 年 10 月，Braden 编）是主机要求，覆盖链路层、IP 层和传输层，规定实现 TCP 的主机必须怎么做。

> This RFC covers the communications protocol layers: link layer, IP layer, and transport layer;

意思是：这份 RFC 覆盖通信协议的各层：链路层、IP 层、传输层。

来源：Braden（编），RFC 1122，1989 年 10 月，https://www.rfc-editor.org/rfc/rfc1122.txt。一类。存档 `Z-05-rfc1122.txt` 第 29 行。

### 2.12 1991-09-17：Linux 0.01 里没有网络

结论：在 linux-old 里，0.01 的文件清单中有 fs、kernel、mm、lib 等，没有 net 目录，也没有名字带 net、socket、tcp、inet 的文件；在 0.01 的全部文件里搜 socket、tcp、inet 也没有命中。0.01 的日期来自提交标题 Linux-0.01 (September 17, 1991)。

> Linux-0.01 (September 17, 1991)

意思是：0.01 的提交标题，日期 1991 年 9 月 17 日。

来源：linux-old 里 0.01 的提交标题与文件清单（公开的 0.01 压缩包是 https://cdn.kernel.org/pub/linux/kernel/Historic/linux-0.01.tar.gz）。一类。存档 `Z-17-linux001-filelist.txt` 第 5 行。

### 2.13 1992-05 到 1992-09：网络代码最早出现

结论：0.96a（提交标题 1992-05-22，后面带问号）第一次有 net 目录，只有 socket.c、unix.c 等 5 个文件，socket.c 里的协议表只有 AF_UNIX 一项。0.98（1992-09-29）第一次有 net/tcp/tcp.c，版权行是 Ross Biro 1992。0.97.6 里还没有 tcp 的文件。

> AF_UNIX, "AF_UNIX", &unix_proto_ops

意思是：0.96a 的 socket.c 里协议表只有 AF_UNIX 这一项。

来源：linux-old 里 0.96a 的 net/socket.c。一类。存档 `Z-18-linux096a-socket-c.txt` 第 28 行。

> Copyright (C) 1992 Ross Biro

意思是：0.98 的 net/tcp/tcp.c 版权行：Ross Biro，1992。

来源：linux-old 里 0.98 的 net/tcp/tcp.c。一类。存档 `Z-19-linux098-tcp-c.txt` 第 10 行。

### 2.14 RFC 9293 和 RFC 7323

结论：RFC 9293（2022 年 8 月，Eddy 编）取代 RFC 793。RFC 7323 的日期是 2014 年 9 月，不是 1992 年。

> This document obsoletes RFC 793, as well as RFCs 879, 2873, 6093, 6429, 6528, and 6691 that updated parts of RFC 793.

意思是：这份文档取代 RFC 793，以及 879、2873、6093、6429、6528、6691 这几份修改过 793 的文档。

来源：Eddy（编），RFC 9293，2022 年 8 月，https://www.rfc-editor.org/rfc/rfc9293.txt。一类。存档 `Z-08-rfc9293.txt` 第 30 行。


## 3 省略

## 4 线索核对
| 线索 | 线索说的 | 结果 | 凭据 |
|---|---|---|---|
| Z1 | 论文 A Protocol for Packet Network Intercommunication，IEEE Trans. on Communications，1974 年 5 月 | 对（第 22 卷第 5 期） | Z-11 第 73 行"IEEE Trans on Comms, Vol Com-22, No 5 May 1974" |
| Z2 | 拆成两层是 1977 到 1978 年，Postel 在 IEN 2 里批评违反分层 | 一半对：IEN 2 是 1977-08-15，批评原话找到了；"什么时候真的拆成 IP 和 TCP"没查到 | Z-09 第 14 行、第 32 行 |
| Z3 | RFC 793 是 1981 年 9 月 | 对 | Z-02 第 24 行 |
| Z4 | 1983-01-01 切换，计划在 RFC 801 | 对，但只核到计划；RFC 801 的日期是 1981 年 11 月；切换当天实际完成没有查到 | Z-03 第 108 行 |
| Z5 | 1986 年 10 月 LBL 到伯克利吞吐从 32 kbps 掉到 40 bps | 对 | Z-10 第 31 行 |
| Z6 | 窗口扩大选项最早在 RFC 1323（1992），后来是 RFC 7323（2014） | 不对：最早是 RFC 1072（1988 年 10 月）；1323 是 1992 年 5 月，7323 是 2014 年 9 月 | Z-20 第 5 到 10 行、第 66 到 76 行；Z-06 第 13、85 行；Z-07 第 19 行 |
| Z7 | RFC 9293 是 2022 年 | 对（2022 年 8 月） | Z-08 第 11 行 |

## 5 回填待核项

### 5.1 "滑动窗口"这个名字的来历（02-why 待核 19，02-windows 待核 1）

最早找到的用 window 讲这件事的原始文献是 Cerf 和 Kahn 1974 年 5 月的论文（见 2.1），随后是 1974 年 12 月的 RFC 675。论文里写的是"窗口办法类似 CYCLADES 的做法"，说明这个说法在 1974 年以前就有，是不是第一次用这个词不能确定：我没有找到 CYCLADES 的原始文献。
论文里的字面意思和 02-why §8.3 的讲法一致：窗口是发送方在没有收到确认时最多能发的 w 个字节，序号区间的左端点随确认往前移（存档里有 left window edge 的说法）。
"滑动"二字：论文和 RFC 675、RFC 793 里我只查到 window 一词；sliding window 这个叫法最早出自哪份文献，没有查到（RFC 793 全文没有 sliding）。

另一条线索，只是二类以外的邮件讨论：John Day 在 2025 年 12 月的 Internet-history 邮件里写，他找不到 72、73 年以前的滑动窗口流量控制文献，动态窗口最早出现在 CYCLADES TS（1972 年末或 1973 年初）。这是个人说法，不是原始文献。

> I have not been able to find anything about a sliding window flow control protocol prior to 72 or 73.

意思是：他没有找到 72、73 年以前关于滑动窗口流量控制协议的任何东西。

来源：John Day，Internet-history 邮件列表，2025-12-29，https://elists.isoc.org/pipermail/internet-history/2025-December/011386.html。三类（邮件转引，个人说法）。存档 `Z-13-ih-flowcontrol-1.txt` 第 49 行。

### 5.2 窗口那一栏为什么是 16 位

没有找到解释。RFC 675、RFC 793、IEN 2、Cerf-Kahn 论文里只说栏是 16 位；RFC 1072、1323、7323 只说"栏是 16 位，所以最大 2 的 16 次方"，是后果不是原因。Cerf-Kahn 论文里出现 16 bits 的地方说的是端口（"We assume that 16 bits are sufficient"，Z-11 第 282 行附近），不是窗口。

### 5.3 窗口扩大选项出自哪份 RFC

最早是 RFC 1072（1988 年 10 月），RFC 1323（1992 年 5 月）取代它并定名 Window Scale，RFC 7323（2014 年 9 月）再取代 1323。02-why 里写的"凭记忆出处是 RFC 7323"应改成：选项最早在 RFC 1072，现行规格在 RFC 7323。原文见 2.10 的三条引文。选项为什么放在 SYN 里，RFC 1072 第 2 节有一段理由：确认里的选项不一定可靠送到，SYN 一定可靠。

> However, SYN segments are always sent reliably, suggesting that each side may communicate its window scale factor in an initial TCP option.

意思是：SYN 包总是可靠送达的，所以可以让两端在最初的 SYN 里用选项互报倍数。

来源：Jacobson、Braden，RFC 1072，1988 年 10 月。一类。存档 `Z-20-rfc1072.txt` 第 190 行。

## 6 没查到的
- 滑动窗口这个叫法的第一次出现；CYCLADES 的原始文献。
- 窗口栏为什么当初定成 16 位。
- TCP/IP 拆成两层的确切时间和决定的文件。
- 1983-01-01 切换当天完成的记录；4.2BSD 的发行日期。

## 7 和常见说法不一样的
- 窗口放大选项的出处常说是 RFC 1323，实际最早是 RFC 1072（1988）。
- 常说拥塞崩溃是 1988 年论文里提出的，论文本身写的是 1986 年 10 月起已经出现。

## 8 给别的零件的线索
- H（拥塞）：Jacobson 论文 Z-10、RFC 896 Z-04，内容属于 H。
- K（小包合并）：RFC 896 讲小包问题，Z-04。
- G（重发）：RFC 1122 Z-05 也与重发定时器有关。

## 9 存档清单

| 存档 | 网址 | 是什么 | 类 |
|---|---|---|---|
| `Z-01-rfc675.txt` | https://www.rfc-editor.org/rfc/rfc675.txt | RFC 675 | 一类 |
| `Z-02-rfc793.txt` | https://www.rfc-editor.org/rfc/rfc793.txt | RFC 793 | 一类 |
| `Z-03-rfc801.txt` | https://www.rfc-editor.org/rfc/rfc801.txt | RFC 801 | 一类 |
| `Z-04-rfc896.txt` | https://www.rfc-editor.org/rfc/rfc896.txt | RFC 896 | 一类 |
| `Z-05-rfc1122.txt` | https://www.rfc-editor.org/rfc/rfc1122.txt | RFC 1122 | 一类 |
| `Z-06-rfc1323.txt` | https://www.rfc-editor.org/rfc/rfc1323.txt | RFC 1323 | 一类 |
| `Z-07-rfc7323.txt` | https://www.rfc-editor.org/rfc/rfc7323.txt | RFC 7323 | 一类 |
| `Z-08-rfc9293.txt` | https://www.rfc-editor.org/rfc/rfc9293.txt | RFC 9293 | 一类 |
| `Z-09-ien2.txt` | https://www.rfc-editor.org/ien/ien2.txt | IEN 2 | 一类 |
| `Z-10-jacobson-1988.txt` | https://ee.lbl.gov/papers/congavoid.pdf | Jacobson 1988 论文 | 一类 |
| `Z-11-cerf-kahn-1974.txt` | https://www.cs.princeton.edu/courses/archive/fall06/cos561/papers/cerf74.pdf | Cerf-Kahn 1974 论文（两栏文本） | 一类 |
| `Z-12-rfc813.txt` | https://www.rfc-editor.org/rfc/rfc813.txt | RFC 813 | 一类 |
| `Z-13-ih-flowcontrol-1.txt` | https://elists.isoc.org/pipermail/internet-history/2025-December/011386.html | Internet-history 邮件 | 三类 |
| `Z-14-bsd42-tcp-input.txt` | https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/src/sys/netinet/tcp_input.c | 4.2BSD tcp_input.c（只取了文件开头，没有引用） | 一类 |
| `Z-16-bsd42-tcp-h.txt` | https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/src/sys/netinet/tcp.h | 4.2BSD tcp.h | 一类 |
| `Z-17-linux001-filelist.txt` | https://cdn.kernel.org/pub/linux/kernel/Historic/linux-0.01.tar.gz | linux-old 0.01 文件清单 | 一类 |
| `Z-18-linux096a-socket-c.txt` | （linux-old 里 0.96a 的 net/socket.c；没有确认公开压缩包地址） | 0.96a socket.c 开头 | 一类 |
| `Z-19-linux098-tcp-c.txt` | （linux-old 里 0.98 的 net/tcp/tcp.c；没有确认公开压缩包地址） | 0.98 tcp.c 开头 | 一类 |
| `Z-20-rfc1072.txt` | https://www.rfc-editor.org/rfc/rfc1072.txt | RFC 1072 | 一类 |
