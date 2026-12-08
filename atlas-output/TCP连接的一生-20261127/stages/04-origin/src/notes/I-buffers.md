# 零件 I：两个缓冲区(上限自己变大)和"压在下面的数据太多就先不交"的来历（调研记录）

说明：下面说"存档"都指 `stages/04-origin/src/pages/` 里的文件。linux-old 里的导入提交日期不可靠(例如 1.3.10 的提交日期是 1995-06-11，kernel.org 上压缩包是 1995-07-13)，所以 2.4.0 之前只写版本号，日期只用 kernel.org 压缩包日期或提交标题里自带的日期。2.4.0 之后的 linux-bk 提交日期里，"Import changeset"、"v2.4.x -> v2.4.y" 那几条同样是导入时填的，不可用。

## 1 时间表

| 时间 | 内核版本 | 谁 | 改了什么 | 凭据 |
|---|---|---|---|---|
| 1992-09-29(提交标题自带) | 0.98 | Ross Biro 的 net-1(提交说明) | 发送、接收各有一个写死的上限：`SK_WMEM_MAX 8192`、`SK_RMEM_MAX 32767`；每条连接记 `wmem_alloc` / `rmem_alloc`，超过就不让分配 | I-88、I-32、I-33 |
| 1993 年(0.99.13k 那版) | 0.99.13k | 没找到作者 | 第一次出现每条连接自己的 `sndbuf` / `rcvbuf` 字段，初值取上面两个常量；`setsockopt(SO_SNDBUF)` 可以改，但最大只能到 32767 | I-35、I-36 |
| 1994 年(1.0 之后) | 1.1.0 | 没找到作者 | `SK_WMEM_MAX` 从 8192 改成 32767，没有提交说明 | I-37 |
| 1995-07 以前(1.3.10 压缩包日期 1995-07-13) | 1.3.10 | 没找到作者 | 增加编译选项 `CONFIG_SKB_LARGE`，打开后两个上限是 65535 | I-38 |
| 1997-05 以前(2.1.37 压缩包日期 1997-05-14) | 2.1.37pre3 | 没找到作者(文件里的注释出自 DaveM 的版本，见 2.3) | 上限变成运行时可调：`sysctl_wmem_max` / `sysctl_rmem_max` / `sysctl_wmem_default` / `sysctl_rmem_default` | I-39 |
| 1998-05 以前(2.1.100 压缩包日期 1998-05-08) | 2.1.100pre1 | 没找到作者 | 新连接建立后，如果缓冲区小于 3 个 MTU，就加大到 3 个 MTU(不超过 sysctl 上限) | I-40 |
| 2000-08-09 提交，文件 Id 行写 2000/08/10 | 2.4.0-test7pre1，随 2.4.0 发布(压缩包日期 2001-01-04) | 提交说明只写"TCP retransmission and ordering logic"，没有署名 | 一次加进 `tcp_wmem`、`tcp_rmem`、`tcp_mem` 三组数，加上发送缓冲区跟着 cwnd 自动加大(`tcp_new_space`)、建立连接时调缓冲区(`tcp_fixup_sndbuf` / `tcp_fixup_rcvbuf`)、`forward_alloc` 记账 | I-10、I-11、I-12、I-13、I-60、I-41 |
| 2.4.3.3 那个导入(日期不可用) | 2.4 系列中期 | 没找到作者 | `tcp_mem` 的算法从 `64<<order` 等改成 `768<<order`、`1024<<order`、`1536<<order` | I-83 |
| 2004-05-27 | 2.6.7(代码进了，默认关) | David S. Miller | 加 `tcp_rcv_space_adjust()`：接收缓冲区按"每个往返时间里程序读走多少"自己加大 | I-76、I-80 |
| 2004-05-28 | 2.6.7 | David S. Miller | 加 `tcp_moderate_rcvbuf` 开关，提交说明写"off for now" | I-77 |
| 2004-06-10 | 2.6.7 | David S. Miller | 修两处：窗口上限跟着缓冲区走(John Heffner 和 Stephen Hemminger 发现)；缓冲区换算要算上 `tcp_adv_win_scale` | I-78 |
| 2004-06-15 | 2.6.8 | David S. Miller | `tcp_moderate_rcvbuf` 默认改成 1，即默认开 | I-79 |
| 2006-03-25 | 2.6.17-rc1(2.6.17 发布 2006-06-17) | John Heffner | 自动调的最大值不再写死 128K / 174760，改成按内存池大小算，最多 4 MB | I-26 |
| 2011-11-28 | 3.3 | Tom Herbert | BQL：每个发送队列限制字节数 | I-22 |
| 2012-05-02 | 3.4 | Eric Dumazet | `tcp_adv_win_scale` 默认从 2 改 1，`tcp_rmem[2]` 从 4 MB 改 6 MB | I-27 |
| 2012-05-11 | 3.5 | Eric Dumazet | fq_codel | I-23 |
| 2012-07-11 | 3.6(2012-09-30 发布) | Eric Dumazet | TSQ：每条连接在 qdisc 和设备队列里最多约 128 KB | I-01、I-24 |
| 2013-07-22 | 3.12 | Eric Dumazet | `TCP_NOTSENT_LOWAT` 选项和 `tcp_notsent_lowat` | I-58 |
| 2013-08-27 | 3.12 | Eric Dumazet | `sk_pacing_rate`，TSO 包按 1 毫秒大小自动定 | I-19 |
| 2013-09-20 | 3.13 | Eric Dumazet | 修接收自动调(他称为 DRS)：要按往返时间里读到的 4 倍来报窗口 | I-72 |
| 2013-09-27 | 3.12(rc4) | Eric Dumazet | TSQ 限额改成动态：2 个包或约 1 到 2 毫秒的量 | I-02 |
| 2013-11-13 | 3.13 | Eric Dumazet | 因为吞吐倒退，把 `tcp_limit_output_bytes` 恢复成"最小值" | I-03 |
| 2014-10-13 | 3.18 | Eric Dumazet | ksoftirqd 里叫到 `tcp_wfree` 时，等队列放空再接着交 | I-17 |
| 2014-12-07 | 3.19 | Eric Dumazet | 限额改成 `min(max(2*truesize, 速率>>10), sysctl)` | I-21 |
| 2015-05-15 | 4.2 | Eric Dumazet | `tcp_mem` 砍一半 | I-84 |
| 2015-06-03 | 4.2 | Wei Liu(Citrix) | `tcp_limit_output_bytes` 默认 128K 改 256K，原因是 Xen 虚拟网卡 | I-04 |
| 2016-09-20 / 2016-12-03 | 4.9 / 4.10 | Eric Dumazet | 重传也受 TSQ 限制；重传队列里只有 0 或 1 个包时不受限 | I-66、I-67 |
| 2017-11-11 | 4.15 | Eric Dumazet | 新增 `sk_pacing_shift`(默认 10)，让 wifi 驱动能放宽 TSQ | I-14 |
| 2017-12-10 | 4.16 | Eric Dumazet | 接收自动调改成连续函数 | I-69 |
| 2018-06-24 / 2018-06-28 | 4.19 | Yafang Shao | 加 `TCPZeroWindowDrop` 和 `TCPRcvQDrop` 两个计数 | I-42、I-43 |
| 2018-09-27 | 4.20 | Yuchung Cheng | `tcp_rmem[1]` 从 87380 改 131072；起始窗口约 64 KB | I-29 |
| 2018-11-11 | 5.0 | Eric Dumazet | 有 pacing 的连接不再受 `tcp_limit_output_bytes` 限制；默认改成 1 MB(16*65536) | I-15、I-20 |
| 2021-11-28 / 2021-11-30 | 5.17-rc1 合并窗口内加了又撤，没进过正式版 | Menglong Dong / Eric Dumazet | 加 `TCPSmallQueueFailure` 计数，两天后被撤回 | I-64、I-18 |
| 2023-07-17 | 6.6 | Eric Dumazet | 去掉 `tcp_adv_win_scale`，改成每条连接自己的 `scaling_ratio` | I-68 |
| 2023-10-17 | 6.6 | Eric Dumazet | 修回"重传队列里只有一个包时不受 TSQ 限制" | I-16 |
| 2025-05-13 | 6.16 | Eric Dumazet | `tcp_limit_output_bytes` 默认 4 MB 并对 pacing 连接也生效；`tcp_rmem[2]` 上限 32 MB；接收缓冲区按读走速度和队列里剩的量调 | I-05、I-06、I-28、I-70 |
| 2025-06-16 | 6.17 | Tejun Heo | TSQ 的后台处理从 tasklet 换成 BH workqueue | I-65 |
| 2025-11-19 | 6.19 | Eric Dumazet | 新增 `tcp_rcvbuf_low_rtt`：往返时间小于 1 毫秒的连接，接收缓冲区别涨太快 | I-71 |

## 2 五个问题

### 2.1 原来是什么样

结论：Linux 最早的网络代码里，每个 socket 能占多少发送内存和接收内存是两个写死的常量，8192 和 32767；程序可以用 `SO_SNDBUF` 在 32767 以内自己改。2.4 才第一次有"系统给三个数，内核在里面自己挑"的做法。

0.98 的提交说明说这是 Ross Biro 的 net-1 代码。

> Real networking (TCP) merged! This is the now-called "net-1" code by Ross Biro. Boy, was it ugly, but it made for a big jump from not having any at all.

意思是：这个提交把"真正的网络(TCP)"合进来，说明里称这是 Ross Biro 写的 net-1 代码。

来源：Linus Torvalds，Linux-0.98 的提交说明，标题日期 1992-09-29，linux-old 的提交 49a5ead6f。一类。存档 `I-88-v098-commit-msg.txt` 第 13 行。

0.98 里的两个上限是头文件里的常量。

> #define SK_WMEM_MAX 8192 #define SK_RMEM_MAX 32767

意思是：发送内存上限 8192 字节，接收内存上限 32767 字节。

来源：0.98 的 net/tcp/sock.h，linux-old 提交 49a5ead6f。一类。存档 `I-32-v098-sock-h-wmem-max.txt` 第 36 行。

分配时拿它当界限：

> if (sk->wmem_alloc + size >= SK_WMEM_MAX && !force)

意思是：这条连接已经占的发送内存加上这次要的，达到 8192 就不给(除非强制)。

来源：0.98 的 net/tcp/sock.c，同上提交。一类。存档 `I-33-v098-sock-c-mem-accounting.txt` 第 13 行。

这两个数的来历(为什么是 8192 和 32767)，没有找到理由：0.98、0.99 的提交里没有说明，代码里没有注释。

0.99.13k 那版里，每条连接有了自己的 `sndbuf` / `rcvbuf` 字段，初值取常量：

> sk->sndbuf = SK_WMEM_MAX; sk->rcvbuf = SK_RMEM_MAX;

意思是：新建 socket 时，把发送缓冲区和接收缓冲区设成那两个常量。

来源：0.99.13k 的 net/inet/sock.c，linux-old 提交 1378a434d(提交标题 "Import 0.99.13k")。一类。存档 `I-35-v09913k-sock-c-sndbuf-init.txt` 第 22 行。

程序用 `setsockopt` 改的时候有硬上限：`SO_SNDBUF` 超过 32767 就按 32767，小于 256 就按 256(存档 `I-36-v09913k-so-sndbuf.txt` 第 12 行起)。

1.1.0 把发送上限改成 32767，只是改了一行常量，没有提交说明(linux-old 的导入提交只有版本号)，两个上限都是 32767(存档 `I-37-v110-skbuff-h-wmem-max.txt` 第 32、33 行)。

1.3.10 加了编译选项 `CONFIG_SKB_LARGE`，打开时两个上限是 65535，否则仍是 32767(存档 `I-38-v1310-skbuff-h-large.txt` 第 28 行起)。

2.1.37pre3 把上限做成运行时变量 `sysctl_wmem_max`、`sysctl_rmem_max`、`sysctl_wmem_default`、`sysctl_rmem_default`，初值仍是那两个常量(存档 `I-39-v2137-sock-c-sysctl-vars.txt` 第 11 到 15 行)。

2.1.100pre1 加了最低保证：新连接的接收缓冲区不到 3 个 MTU 就加大到 3 个 MTU，不超过 `sysctl_rmem_max`(存档 `I-40-v21100-tcp-ipv4-3mtu.txt` 第 33 行起)。

没有找到这几次改动(8192 到 32767、3 个 MTU)的作者和理由。

### 2.2 出了什么事

分三件事，各自的凭据不同。

第一件：一台机器上有的连接带宽差六个数量级，一个固定值对哪种都不合适。这是接收自动调整的论文给出的理由(下面 2.3 第 3 小节引)。

第二件：有人真的撞到上限。2009 年有人在 netdev 上报告，机器内存一到 1 GB，接收缓冲区最大值就变成 4 MB，局域网里别的主机被挤。

> As rx window autotuning is enabled in all recent kernels and with 1 GB of RAM the maximum tcp_rmem becomes 4 MB, this problem is spreading rapidly and we believe it needs urgent attention.

意思是：报告人说所有较新的内核都开了接收窗口自动调，内存 1 GB 时最大值是 4 MB，这个问题扩散得很快，需要紧急处理。

来源：Marian Ďurkovič，netdev 邮件 "Re: TCP rx window autotuning harmful at LAN context"，2009-03-09 引用在 John Heffner 的回信里，marc.info。一类(邮件原文)。存档 `I-57-marc-2009-autotuning-report.txt` 第 17 行。

第三件：发送一侧，自动调大的发送缓冲区把数据堆在本机队列里，延迟变大。这是 TSQ 的起因，见 2.3 第 4 小节。

"bufferbloat" 这个词：Jim Gettys 在 2010-12-03 的博客文章里提出。

> I call this “bufferbloat“.

意思是：他把"一条网络路径上的过度缓冲"叫做 bufferbloat。

来源：Jim Gettys，"The criminal mastermind: bufferbloat!"，2010-12-03，gettys.wordpress.com。一类(作者本人文章)。存档 `I-63-gettys-2010-criminal-mastermind.txt` 第 17 行。

同一篇里他指出 Linux 本机的发送队列也是一个这样的地方：

> What is more, I’ve demonstrated in these experiments two cases of bufferbloat in Linux: it’s transmit queue (the txqueuelen knob we twisted), and the transmit rings in the NIC’s (sometimes adjustable as well).

意思是：他用实验在 Linux 里演示了两处 bufferbloat：发送队列(`txqueuelen`)和网卡的发送环。

来源：同上。一类。存档 `I-63-gettys-2010-criminal-mastermind.txt` 第 49 行。

### 2.3 谁、在哪一版、怎么改的

下面分七块：2.3.1 默认值和限额总表，2.3.2 2.4 的三组数，2.3.3 接收缓冲区自动加大，2.3.4 发送缓冲区自动加大和唤醒条件，2.3.5 TSQ，2.3.6 `tcp_notsent_lowat`，2.3.7 窗口为 0 与询问，2.3.8 内存记账。

#### 2.3.1 默认值和限额总表

下表每一格都来自存档里的代码或提交。"没有理由"表示提交说明和代码注释里都没找到。

| 项 | 版本 | 值 | 哪次提交 | 提交说明给的理由 |
|---|---|---|---|---|
| 发送上限 `SK_WMEM_MAX` | 0.98 | 8192 | 随 net-1 合入 | 没有找到理由 |
| 同上 | 1.1.0 | 32767 | Import 1.1.0 | 没有找到理由 |
| 同上 | 1.3.10 起，选 `CONFIG_SKB_LARGE` | 65535 | Import 1.3.10 | 没有找到理由 |
| 接收上限 `SK_RMEM_MAX` | 0.98 起 | 32767 | 随 net-1 合入 | 没有找到理由 |
| `tcp_wmem` | 2.4.0-test7pre1 起 | 最小 4K，默认 16K，最大 128K；内存很小(order<3)时最大 64K | Linux 2.4.0-test7pre1 | 文档只说"最小值是每个 TCP socket 与生俱来的权利"，没有给数字的理由 |
| `tcp_rmem` | 同上 | 最小 4K(代码)，默认 87380，最大 87380*2；内存很小时 {PAGE_SIZE, 43689, 2*43689} | 同上 | 文档给了 87380 的理由：窗口 65535(见下引文) |
| `tcp_mem`(页数) | 2.4.0 | 64<<order、200<<order、256<<order，相邻两个差不超过 512 | 同上 | "Defaults are calculated at boot time from amount of available memory" |
| 同上 | 2.4.3.3 导入起 | 768<<order、1024<<order、1536<<order | 导入 v2.4.3.2 -> v2.4.3.3 | 没有找到理由 |
| 同上 | 4.2 起 | limit=可用内存页/16，三个值是 limit 的 3/4、1、3/2，约占物理内存 4.68%、6.25%、9.37% | b66e91ccbc34，Eric Dumazet，2015-05-15 | 用 19% 内存太多，掩盖了 bug；有的驱动每个包占整页 |
| `tcp_wmem[2]`、`tcp_rmem[2]` | 2.6.17-rc1 起 | wmem 最大 max(64K, min(4MB, tcp_mem[1] 的 1/128))；rmem 最大 max(87380, 同一个数) | 7b4f4b5ebcea，John Heffner，2006-03-25 | 按 TCP 内存池大小定，最多 4 MB，不超过压力阈值的 1/128 |
| `tcp_rmem[2]` | 3.4 起 | 4 MB 改成 6 MB | b49960a05e32，Eric Dumazet，2012-05-02 | 真实 skb 占内存变大，要让自动调能到和以前同样的窗口 |
| `tcp_rmem[1]` | 4.20 起 | 87380 改成 131072 | a337531b942b，Yuchung Cheng，2018-09-27 | 现代网络里初始缓冲区太小；初始窗口约 64 KB |
| `tcp_rmem[2]` | 6.16 起 | 最大 32 MB 与可用内存 1/128 取小 | 572be9bf9d0d，Eric Dumazet，2025-05-13 | 广域网上接收方的 `tcp_rmem[2]` 是性能上限 |
| `tcp_limit_output_bytes` | 3.6 | 131072 | 46d3ceabd8d9，Eric Dumazet，2012-07-11 | 每条连接在 qdisc 和设备里最多约 128 KB |
| 同上 | 3.12 | 动态：2 个包或约 1 到 2 毫秒的量，`tcp_write_xmit` 里不再用 sysctl(构造 skb 时仍用) | c9eeec26e32e，Eric Dumazet，2013-09-27 | 固定限额对低速太大、对高速太小 |
| 同上 | 3.13 | 恢复为"最小值"，默认仍 131072 | 98e09386c0ef，Eric Dumazet，2013-11-13 | 动态限额让 mvneta 和 wifi 吞吐倒退 |
| 同上 | 3.19 | 改成上限：`min(max(2*truesize, 速率>>10), sysctl)` | 605ad7f184b6，Eric Dumazet，2014-12-07 | 提交说明是讲 TSO 自动调大小，限额改动是顺带的，没有单独理由 |
| 同上 | 4.2 | 262144 | c39c4c6abb89，Wei Liu，2015-06-03 | Xen 虚拟网卡延迟高，128K 让客户机吞吐掉 30%；改 256K 后掉 8% |
| 同上 | 5.0 | 1048576(16*65536)；有 pacing 的连接不再用它 | c73e5807e4f6，Eric Dumazet，2018-11-11 | 有 FQ pacing 时一条连接不会堵别的连接；改后 40 Gbit 网卡测得吞吐从约 27000 到约 37000 |
| 同上 | 6.16 起(v7.0 同) | 4194304(4 MB)；有 pacing 的连接也受它限制 | 9ea3bfa61b09 和 c4221a8cc3a7，Eric Dumazet，2025-05-13 | 网卡速度比 2018 年快了 4 倍；pacing 连接排 2 毫秒的量会让接收方误以为往返时间长，把接收缓冲区撑大 |
| `sk_pacing_shift` | 4.15 起 | 10 | 3a9b76fd0db9，Eric Dumazet，2017-11-11 | 初值 10 表示不改变当时行为(最多排 1 毫秒的量)；wifi 驱动可以设小 |
| 保护：重传队列只有 0 或 1 个包时不受限 | 4.10 加，4.15 起被红黑树重传队列的改动无意删掉，6.6 修回 | | 75eefc6c59fd、f921a4a5bffa | 见 2.3.5 |

#### 2.3.2 2.4 的三组数

先说结论：2.4.0-test7pre1 一次导入里加进了 `tcp_wmem`、`tcp_rmem`、`tcp_mem` 三个 sysctl，同时加了内核自己调缓冲区的代码。linux-old 里这个版本只有一个 Linus 的导入提交，作者没有署名；提交说明只有一句"networking updates - TCP retransmission and ordering logic"。

> - networking updates - TCP retransmission and ordering logic

意思是：这一版的说明里只用"网络更新：TCP 重传和乱序逻辑"一行概括。

来源：Linus Torvalds，Linux 2.4.0-test7pre1 的提交说明，linux-old 提交 1751896cd，提交日期 2000-08-09。一类。存档 `I-89-t7pre1-commit-msg.txt` 第 21 行。

文件头的 Id 行，说明改这个文件的是 DaveM：

> * Version: $Id: tcp_input.c,v 1.195 2000/08/10 01:21:14 davem Exp $

意思是：这一版 `tcp_input.c` 是 CVS 的 1.195 号，时间 2000-08-10，提交者 davem。

来源：2.4.0-test7pre1 的 net/ipv4/tcp_input.c，linux-old 提交 1751896cd。一类。存档 `I-41-t7pre1-tcp-input-header.txt` 第 12 行。

谁写了缓冲区这一块：没有直接的署名凭据。文件头"Changes"里列了 Alexey Kuznetsov，代码里有他的签名 "--ANK"，注释风格一致，这只是旁证。我没找到当时的发布邮件，所以作者写成"没查到，疑似 Kuznetsov 和 Miller，未证实"。

三组数的值：

> int sysctl_tcp_mem[3] = { 0, }; int sysctl_tcp_wmem[3] = { 4*1024, 16*1024, 128*1024 }; int sysctl_tcp_rmem[3] = { 4*1024, 87380, 87380*2 };

意思是：`tcp_mem` 起初为 0，开机时按内存大小算；`tcp_wmem` 是 4K、16K、128K；`tcp_rmem` 是 4K、87380、174760。

来源：2.4.0-test7pre1 的 net/ipv4/tcp.c，linux-old 提交 1751896cd。一类。存档 `I-10-t7pre1-tcp-defaults.txt` 第 8 行。

开机时按内存算 `tcp_mem`：三个水位是 64、200、256 乘 2 的 order 次方，单位是页，相邻两个差不超过 512(存档 `I-10-t7pre1-tcp-defaults.txt` 第 16 到 22 行)。内存很小时(order<3)把默认值收小。

文档(同一次导入里的 ip-sysctl.txt)说明三个数各是什么意思，发送最大值的说明还写了它和 `SO_SNDBUF` 的关系：

> max: Maximal amount of memory allowed for automatically selected send buffers for TCP socket. This value does not override net.core.wmem_max, "static" selection via SO_SNDBUF does not use this. Default: 128K

意思是：最大值只限制"自动选的"发送缓冲区，不覆盖 `net.core.wmem_max`，程序用 `SO_SNDBUF` 自己设的不受它管。默认 128K。

来源：2.4.0-test7pre1 的 Documentation/networking/ip-sysctl.txt，linux-old 提交 1751896cd。一类。存档 `I-13-t7pre1-ip-sysctl-doc.txt` 第 23 行。

接收默认值 87380 的理由写在文档里：在默认的 `tcp_adv_win_scale`(2)下，这个值换算出来的窗口是 65535(存档 `I-13-t7pre1-ip-sysctl-doc.txt` 第 36 行)。

这和第二篇说的"窗口栏 16 位"对上：87380 的 3/4 是 65535。

文档和代码对不上的地方：文档写接收最小值默认 8K，代码里是 4*1024。我只看到这一版，没有查是哪次改的文档。(2018 年有一次提交标题叫 "doc: Change the min default value of tcp_wmem/tcp_rmem"，a61a86f8db92，我没存档也没读内容，只记下来。)

#### 2.3.3 接收缓冲区自动加大

先说结论：思路来自 1998 年 PSC 的 Semke 等人和 2001 年 Los Alamos 的 Fisk、Feng。Linux 里的代码是 David S. Miller 在 2004-05-27 提交的，进了 2.6.7，但默认关闭；2004-06-15 改成默认开，进了 2.6.8。常见说法"2.6.7 加入"只对一半。

第一步，2.4 里就有的前身：连接一建立就按 MSS 估一个初始值，之后只在内存紧时调。

> Try to select rcvbuf so that 4 mss-sized segments will fit to window and correspoding skbs will fit to our rcvbuf. (was 3; 4 is minimum to allow fast retransmit to work.)

意思是：选接收缓冲区时，要让窗口里能放下 4 个 MSS 大小的段，对应的 skb 也放得进缓冲区；以前是 3，4 是让快速重传能工作的最小值。

来源：2.4.0-test7pre1 的 net/ipv4/tcp_input.c `tcp_fixup_rcvbuf()` 的注释，linux-old 提交 1751896cd。一类。存档 `I-11-t7pre1-buffer-tuning.txt` 第 94 行。

第二步，思路的出处。Semke 等人的论文摘要：

> adds dynamically adjusting socket bu ers to [...] achieve maximum transfer rates on each connection without [...] manual con guration.

意思是：在若干已有技术之外，加了"动态调整 socket 缓冲区"，让每条连接不用手工配置就达到最大速率。(PDF 是双栏排版，文本抽取时缺了 ff、fi 连字，所以 "bu ers"、"con guration" 里少字母；省略号处是另一栏的文字。)

来源：Jeffrey Semke、Jamshid Mahdavi、Matthew Mathis，"Automatic TCP Buffer Tuning"，PSC，SIGCOMM 1998，网址 http://conferences.sigcomm.org/sigcomm/1998/tp/paper26.pdf。一类(作者本人论文)。存档 `I-51-semke-autotune-1998.txt` 第 22 行。

他们的理由是系统里的连接带宽差别太大：低带宽时延积的连接会浪费资源；小连接比大连接多得多，全系统统一设一个值会让缓冲区内存利用率差一个数量级(存档 `I-51-semke-autotune-1998.txt` 第 21 到 24 行，双栏抽取，字有残缺)。

Fisk 和 Feng 的 Dynamic Right-Sizing 把调整放在接收方，并且说他们是在 Linux 内核里实现的(存档 `I-52-fisk-feng-drs-2001.txt` 第 94、95 行，"Finally, we present an implementation in the Linux kernel"，被行尾连字符拆开)。

他们给的接收窗口规则，和后来 Linux 的 `tcp_rcv_space_adjust` 的"2 倍"对得上：

> the advertised window [...] must be at least as large as the delay-bandwidth product and [...] with selective acknowledgements [11], the window should [...] be no less than twice the delay-bandwidth product [13].

意思是：要跑满吞吐，报的窗口至少要等于带宽时延积；有 SACK 时至少是 2 倍。

来源：同上论文第 1 节。一类。存档 `I-52-fisk-feng-drs-2001.txt` 第 121 行。

他们也讲了为什么不能只靠丢包来挡接收方(和第三篇 §12.3 的说法一致)：

> As a result, we claim that variable window advertisements [...] are still necessary to signal to the sender how much more [...] data the receiver is currently willing to buffer for that con- [...] nection. Otherwise, the receiver will have to resort to drop- [...] ping packets and unnecessary triggering of the sender’s con- [...] gestion avoidance mechanisms

意思是：窗口通告仍然必要，用来告诉发送方接收方还愿意缓冲多少；否则接收方只好丢包，白白触发发送方的拥塞控制。

来源：同上论文第 1 节。一类。存档 `I-52-fisk-feng-drs-2001.txt` 第 113 行。

第三步，Linux 的代码。提交说明只有一行标题，没有引用论文。

> [TCP]: Grow socket receive buffer based upon estimated sender window.

意思是：按估计出来的发送方窗口加大 socket 的接收缓冲区。

来源：David S. Miller，linux-bk 提交 c5dc74915f，2004-05-27。一类。存档 `I-76-bk-commit-rcvbuf-grow.txt` 第 11 行。

代码的注释和算法：每次把数据拷给程序时调用，量一个往返时间里程序读走多少，取 2 倍。

> This function should be called every time data is copied to user space. It calculates the appropriate TCP receive buffer space.

意思是：每次数据拷到用户空间时调用，算出合适的 TCP 接收缓冲区大小。

来源：同一提交后的 net/ipv4/tcp_input.c(linux-bk 提交 c5dc74915f)。一类。存档 `I-80-bk-v267-tcp-rcv-space-adjust.txt` 第 8 行。

第四步，先关后开。两天后加了开关，提交说明写"off for now"；2004-06-15 改默认。

> 1) Add sysctl to control rcvbuf moderation, off for now. 2) Set default winscale to zero.

意思是：加一个控制接收缓冲区调节的 sysctl，暂时关；默认窗口扩大因子设成 0。

来源：David S. Miller，linux-bk 提交 e8259a9430，2004-05-28。一类。存档 `I-77-bk-commit-rcvbuf-sysctl-off.txt` 第 13 行。

> tcp_default_win_scale: 7 tcp_vegas_cong_avoid: 1 tcp_moderate_rcvbuf: 1 tcp_bic: 1

意思是：把四个默认值改了，其中 `tcp_moderate_rcvbuf` 改成 1(开)，`tcp_bic` 也是 1。

来源：David S. Miller，"[TCP]: Tweak some default sysctl values."，linux-bk 提交 429b6546ca，2004-06-15。一类。存档 `I-79-bk-commit-sysctl-defaults.txt` 第 13 行。

我用 `is-ancestor` 确认：c5dc74915f 在 v2.6.7 里，429b6546ca 不在 v2.6.7、在 v2.6.8 里(命令结果见我的操作，没有存档)；v2.6.7 的 tcp_input.c 里 `int sysctl_tcp_moderate_rcvbuf;`(默认 0)，v2.6.8 里是 `= 1`。凭据是仓库本身，不是存档；写正文时说"2.6.7 带进代码，2.6.8 默认打开"，如果要引原文请再存一份。

第五步，John Heffner 在那几天做了什么：他发现了第一版的一个毛病。

> 1) Make window clamp follow receive buffer growth so it does not limit window advertisements. Noticed by John Heffner and Stephen Hemminger.

意思是：让窗口上限跟着接收缓冲区的增长走，不再限制窗口通告；这个问题是 John Heffner 和 Stephen Hemminger 发现的。

来源：David S. Miller，linux-bk 提交 65cfd02740，2004-06-10。一类。存档 `I-78-bk-commit-rcvbuf-fixes.txt` 第 13 行。

所以线索 I1 里"和 John Heffner 有关"是对的，但他是报告问题的人，代码作者是 Miller。

后来的几次重写(都是 Eric Dumazet，除注明外)：

2013 年的修正，他自己把这套叫 DRS，并说它晚一个往返时间，所以要乘 4(存档 `I-72-commit-fix-drs-313.txt` 第 29 行)：

> Dynamic Right Sizing (DRS) is supposed to open TCP receive window automatically, but suffers from two bugs, presented by order of importance.

意思是：DRS 本应自动打开接收窗口，但有两个按重要性排的毛病。

来源：Eric Dumazet，"tcp: fix dynamic right sizing"，2013-09-20，linux-git 提交 b0983d3c9b13，3.13。一类。存档 `I-72-commit-fix-drs-313.txt` 第 13 行。

2017 年改成连续函数：

> By replacing the tri-modal heuristic with a continuous function, we can offset the effects of not growing 'at the optimal time'.

意思是：把三档的启发式换成连续函数，抵消"没有在最合适的时机增长"的影响。

来源：Eric Dumazet，"tcp: smoother receiver autotuning"，2017-12-10，linux-git 提交 c3916ad9320e，4.16。一类。存档 `I-69-commit-smoother-autotune.txt` 第 24 行。

2023 年去掉 `tcp_adv_win_scale`：

> This patch makes sysctl_tcp_adv_win_scale obsolete, and instead uses a per socket scaling factor, so that we can precisely adjust the RWIN based on effective skb->len/skb->truesize ratio.

意思是：这个提交让 `tcp_adv_win_scale` 作废，改成每个 socket 一个换算系数，按实际的"包长 / 占内存"比例算窗口。

来源：Eric Dumazet，"tcp: get rid of sysctl_tcp_adv_win_scale"，2023-07-17，linux-git 提交 dfa2f0483360，进 6.6。一类。存档 `I-68-commit-get-rid-adv-win-scale.txt` 第 32 行。

2025 年(6.16)一组提交，第三篇实验里看到的 `tcp_rcvbuf_grow` 追踪点是其中之一(c1269d3d12b8，我只读了标题)。其中 ea33537d8292 说的是：程序读得不够快时，`tcp_rcv_space_adjust()` 会高估应有的空间，要把接收队列里还没读的字节数算进去(存档 `I-70-commit-rcvspace-queue-aware.txt` 第 13 行起)。

#### 2.3.4 发送缓冲区自动加大和"够多才叫醒"

结论：发送缓冲区按需要加大的代码在 2.4.0-test7pre1 的 `tcp_new_space()` 里，随三组数一起来；"腾出的地方够多才叫醒程序"的判据同一版就是 `wmem_queued/2`，到 v7.0 一个字没变。

> if (sndmem > sk->sndbuf) sk->sndbuf = min(sndmem, sysctl_tcp_wmem[2]);

意思是：算出来的需要量比现在的发送缓冲区大，就加大，但不超过 `tcp_wmem` 的最大值。

来源：2.4.0-test7pre1 的 net/ipv4/tcp_input.c `tcp_new_space()`，linux-old 提交 1751896cd。一类。存档 `I-12-t7pre1-tcp-new-space.txt` 第 21 行。

需要量的算法在同一个函数里：取拥塞窗口和"乱序度加 1"里大的那个，每个包按占内存的 2 倍算(存档 `I-12-t7pre1-tcp-new-space.txt` 第 19、20 行)。

唤醒条件：

> static inline int tcp_min_write_space(struct sock *sk) { return sk->wmem_queued/2; }

意思是：腾出的空间要达到"队列里已有数据"的一半，才算够写。

来源：2.4.0-test7pre1 的 include/net/tcp.h，linux-old 提交 1751896cd。一类。存档 `I-73-t7pre1-tcp-min-write-space.txt` 第 13 行。

v7.0 里同样：

> static inline int sk_stream_min_wspace(const struct sock *sk) { return READ_ONCE(sk->sk_wmem_queued) >> 1; }

意思是：同一个判据，右移一位就是除以 2。

来源：v7.0 的 include/net/sock.h。一类。存档 `I-74-v70-sk-stream-min-wspace.txt` 第 12 行。

这和第三篇 §12.1 的实测对上(19 次查看，1 次真叫醒)。这个"除以 2"的理由没找到：代码里没有注释，我没查到提交说明。

#### 2.3.5 TSQ

##### 前因

提交说明直接点名 bufferbloat：

> TSQ goal is to reduce number of TCP packets in xmit queues (qdisc & device queues), to reduce RTT and cwnd bias, part of the bufferbloat problem.

意思是：TSQ 的目的是减少 TCP 包在发送队列(qdisc 和设备队列)里的数量，降低往返时间和拥塞窗口的偏差，这是 bufferbloat 问题的一部分。

来源：Eric Dumazet，"tcp: TCP Small Queues"，linux-git 提交 46d3ceabd8d9，作者日期 2012-07-11，3.6。一类。存档 `I-01-commit-tsq.txt` 第 15 行。

LWN 把它放在已有三件事的缺口里：

> Byte queue limits work only at the device queue level, though, while the networking stack has other places—such as the queueing discipline level—where buffering can happen.

意思是：BQL 只管设备队列这一层，而网络栈里排队的地方还有别的，比如 qdisc 层。

来源：Jonathan Corbet，"TCP small queues"，LWN，2012-07-17，https://lwn.net/Articles/507065/。二类。存档 `I-24-lwn-tcp-small-queues.txt` 第 49 行。

三件事的时间：BQL(Tom Herbert，linux-git 提交 114cf5802165，2011-11-28，3.3；提交说明说它按发送队列各自维护，存档 `I-22-commit-bql.txt` 第 14 行)、CoDel 和 fq_codel(Eric Dumazet，4b549a2ef4be，2012-05-11，3.5)、bufferbloat 一词(Gettys，2010-12-03)。

##### 提交说明里的做法和数

> sk->sk_wmem_alloc not allowed to grow above a given limit, allowing no more than ~128KB [1] per tcp socket in qdisc/dev layers at a given time.

意思是：`sk_wmem_alloc`(已交给下面、还没释放的字节)不允许超过限额，每条连接同一时刻在 qdisc 和设备层里最多约 128 KB。

来源：同上提交。一类。存档 `I-01-commit-tsq.txt` 第 19 行。

> As skb destructor cannot restart xmit itself ( as qdisc lock might be taken at this point ), we delegate the work to a tasklet.

意思是：skb 的析构函数不能自己重新发(这时 qdisc 锁可能已经被持有)，所以把工作交给 tasklet。

来源：同上提交。一类。存档 `I-01-commit-tsq.txt` 第 45 行。

对应第三篇看到的两个调用栈：`tcp_wfree`(析构函数)、`tcp_tsq_workfn`(后台处理，3.6 时是 tasklet，6.17 起是 BH workqueue，提交 fd0406e5ca53，存档 `I-65-commit-tsq-bh-workqueue.txt`)。v7.0 的注释写的是同一个理由：skb 析构函数里不能发，所以每个 CPU 一个工作项，各有自己的连接队列(存档 `I-08-v70-tsq-comment-handler.txt` 第 16 行起)。

程序正占着这条连接时(第三篇待核 32 最后问的)：3.6 的做法是设标志，等程序放手时补发。

> If tasklet finds a socket owned by the user, it sets TSQ_OWNED flag. This flag is tested in a new protocol method called from release_sock(), to eventually send new segments.

意思是：后台处理发现程序正占着这条连接，就设 `TSQ_OWNED` 标志，在 `release_sock()` 调到的新协议方法里检查，再发新段。

来源：同上提交。一类。存档 `I-01-commit-tsq.txt` 第 49 行。

v7.0 里仍是同一个思路：

> if (!sock_owned_by_user(sk)) tcp_tsq_write(sk); else if (!test_and_set_bit(TCP_TSQ_DEFERRED, &sk->sk_tsq_flags)) sock_hold(sk);

意思是：程序没占着就直接发；占着就设"推迟"标志并多拿一个引用。

来源：v7.0 的 net/ipv4/tcp_output.c `tcp_tsq_handler()`。一类。存档 `I-08-v70-tsq-comment-handler.txt` 第 47 行。

作者的测量(开发机 tg3/ixgbe 网卡)：

> < 1ms on Gbit (instead of 50ms with TSO) < 8ms on 100Mbit (instead of 132 ms)

意思是：每个大流发送者的缓冲，千兆网上从 50 毫秒降到不足 1 毫秒，百兆网上从 132 毫秒降到不足 8 毫秒。

来源：同上提交。一类。存档 `I-01-commit-tsq.txt` 第 39 行。

提交说明里有一条对驱动的警告：有的驱动在 `start_xmit` 里就把 skb 释放了，这样的驱动至少要用 BQL，否则一条连接仍能塞满整个网卡发送环，因为 TSQ 不起作用(存档 `I-01-commit-tsq.txt` 第 56 行起)。

这条说明了第三篇说的"下面取走"在真网卡上是什么：发送完成，析构函数被调用。第三篇 §12.4 末尾说的"在这个实验环境里是同一个内核里的 router 收下这个包"，对应这里 `skb_orphan` 被调用的时机。

LWN 记录了公开讨论里的两个问题和接收情况：

> Tom also suggested that the limit could be made dynamic and tied to the lower-level byte queue limits.

意思是：Tom Herbert 还建议限额可以做成动态的，和底层的字节队列限制挂钩。

来源：Jonathan Corbet，LWN，2012-07-17。二类。存档 `I-24-lwn-tcp-small-queues.txt` 第 62 行。

(RFC v2 的发信日期是 2012-07-10，抄送里有 codel@lists.bufferbloat.net；存档 `I-25-lwn-tsq-patch-posting.txt` 是 LWN 转存的这封邮件。第一版 RFC 我没找到。)

##### 限额怎么变的(第三篇待核 32 要的)

3.6：固定值 `tcp_limit_output_bytes`，默认 131072。

3.12：动态。

> Problem is this limit is either too big for low rates, or too small for high rates.

意思是：这个固定限额对低速太大，对高速太小。

来源：Eric Dumazet，"tcp: TSQ can use a dynamic limit"，作者日期 2013-09-27，linux-git 提交 c9eeec26e32e，3.12-rc4。一类。存档 `I-02-commit-tsq-dynamic.txt` 第 16 行。

> New limit is two packets or at least 1 to 2 ms worth of packets.

意思是：新限额是两个包，或者至少 1 到 2 毫秒的数据量。

来源：同上。一类。存档 `I-02-commit-tsq-dynamic.txt` 第 23 行。

这次的前提是前面(2013-08-27，95bd09eb2750，3.12)加了 `sk_pacing_rate`：

> This patch introduces a per socket sk_pacing_rate, that approximates the current sending rate, and allows us to size the TSO packets so that we try to send one packet every ms.

意思是：新增每条连接的 `sk_pacing_rate`，近似当前发送速率，用来把 TSO 包定成"约每毫秒发一个"。

来源：Eric Dumazet，"tcp: TSO packets automatic sizing"，作者日期 2013-08-27，linux-git 提交 95bd09eb2750。一类。存档 `I-19-commit-tso-autosizing.txt` 第 23 行。

提交说明还写了计划，之后没有实现(见 2.4)：

> A future patch (for linux 3.13+) might remove tcp_limit_output_bytes

意思是：以后的补丁(3.13 以后)可能会去掉这个 sysctl。

来源：同上 c9eeec26e32e。一类。存档 `I-02-commit-tsq-dynamic.txt` 第 53 行。

3.13：恢复成最小值。

> After commit c9eeec26e32e ("tcp: TSQ can use a dynamic limit"), several users reported throughput regressions, notably on mvneta and wifi adapters.

意思是：动态限额合入后，好几个用户报告吞吐倒退，主要是 mvneta 和 wifi 网卡。

来源：Eric Dumazet，"tcp: tsq: restore minimal amount of queueing"，作者日期 2013-11-13，linux-git 提交 98e09386c0ef，3.13。一类。存档 `I-03-commit-tsq-minimal.txt` 第 13 行。

3.19：现在的公式雏形。`605ad7f184b6`(2014-12-07，进 3.19)把 3.13 的 `limit = max(sysctl, rate>>10)` 换成"先取大、再和 sysctl 取小"。提交的补丁里这两行是 +/- 行，不能直接引，下面引 3.19 发布版的文件内容。

> limit = max(2 * skb->truesize, sk->sk_pacing_rate >> 10); limit = min_t(u32, limit, sysctl_tcp_limit_output_bytes);

意思是：新限额取"两个包占的内存"和"约 1 毫秒的数据量"里大的那个，再和 sysctl 取小。

来源：Eric Dumazet 的 605ad7f184b6 合入后的 3.19 net/ipv4/tcp_output.c `tcp_write_xmit()`。一类。存档 `I-90-v319-tcp-write-xmit-tsq.txt` 第 21 行。

提交说明里没有单独讲这次限额改动的理由，只讲了 TSO 自动调大小(存档 `I-21-patch-refine-tso-autosizing.txt` 是这个提交的补丁，可对照)。

v7.0 的现状。完整的函数和注释：

> /* TCP Small Queues :
>  * Control number of packets in qdisc/devices to two packets / or ~1 ms.
>  * (These limits are doubled for retransmits)
>  * This allows for :
>  *  - better RTT estimation and ACK scheduling
>  *  - faster recovery
>  *  - high rates
>  * Alas, some drivers / subsystems require a fair amount
>  * of queued bytes to ensure line rate.
>  * One example is wifi aggregation (802.11 AMPDU)
>  */

意思是：TSQ 把 qdisc 和设备里的包控制在两个包、或约 1 毫秒的量；重传时这个限额翻倍；这样好在往返时间估计、确认安排、恢复更快、高速；可惜有的驱动要排很多字节才能跑满线速，例如 wifi 聚合。

来源：v7.0 的 net/ipv4/tcp_output.c `tcp_small_queue_check()` 前的注释。一类。存档 `I-07-v70-tcp-small-queue-check.txt` 第 14 行。

> limit = max_t(unsigned long, 2 * skb->truesize, READ_ONCE(sk->sk_pacing_rate) >> READ_ONCE(sk->sk_pacing_shift)); limit = min_t(unsigned long, limit, READ_ONCE(sock_net(sk)->ipv4.sysctl_tcp_limit_output_bytes)); limit <<= factor;

意思是：限额先取"两个包占的内存"和"当前 pacing 速率右移 `sk_pacing_shift` 位"里大的；再和 sysctl 取小；最后左移 `factor` 位(正常发送传 0，重传传 1，也就是翻倍)。

来源：同上。一类。存档 `I-07-v70-tcp-small-queue-check.txt` 第 30 行。

> /* Always send skb if rtx queue is empty or has one skb.
>  * No need to wait for TX completion to call us back,
>  * after softirq schedule.
>  * This helps when TX completions are delayed too much.
>  */

意思是：重传队列是空的或者只有一个包，就总是发，不必等发送完成再被叫回来；发送完成被拖得太久时这样有帮助。

来源：同上。一类。存档 `I-07-v70-tcp-small-queue-check.txt` 第 51 行。

> set_bit(TSQ_THROTTLED, &sk->sk_tsq_flags);
> /* It is possible TX completion already happened
>  * before we set TSQ_THROTTLED, so we must
>  * test again the condition.
>  */
> smp_mb__after_atomic();
> if (refcount_read(&sk->sk_wmem_alloc) > limit)
>         return true;

意思是：设上"被限流"标志，然后因为发送完成可能刚好在设标志之前发生，要再测一次；还超限才返回"先别交"。

来源：同上。一类。存档 `I-07-v70-tcp-small-queue-check.txt` 第 59 行。

怎么算出"约 1 毫秒"：`sk_pacing_shift` 初值 10，`sk_pacing_rate` 的单位是字节每秒，右移 10 位就是除以 1024，相当于 1/1024 秒约 1 毫秒的字节数。

> WRITE_ONCE(sk->sk_pacing_shift, 10);

意思是：每个 socket 初始化时 `sk_pacing_shift` 为 10。

来源：v7.0 的 net/core/sock.c `sock_init_data()`。一类。存档 `I-86-v70-sock-init-pacing-shift.txt` 第 22 行。

`sk_pacing_rate` 本身在 v7.0 里的算法：

> /* set sk_pacing_rate to 200 % of current rate (mss * cwnd / srtt) */

意思是：速率是当前速率(MSS 乘窗口除以平滑往返时间)的 200%(慢启动时)。

来源：v7.0 的 net/ipv4/tcp_input.c `tcp_update_pacing_rate()`。一类。存档 `I-81-v70-tcp-update-pacing-rate.txt` 第 10 行。

> * In Slow Start [1], set sk_pacing_rate to 200 % the current rate.
> * In Congestion Avoidance phase, set it to 120 % the current rate.

意思是：慢启动里取 200%，拥塞避免里取 120%。

来源：同上。一类。存档 `I-81-v70-tcp-update-pacing-rate.txt` 第 14 行。

两个比例的默认值(200、120)在 `tcp_sk_init`：`sysctl_tcp_pacing_ss_ratio = 200`、`sysctl_tcp_pacing_ca_ratio = 120`，存档 `I-87-v70-pacing-ratio-defaults.txt`。

所以第三篇待核 32 的答案：v7.0 里限额 = 先看"两个包占的内存"和"约 1 毫秒的量(pacing 速率除以 1024)"取大，再不超过 4 MB(`tcp_limit_output_bytes`)，重传时乘 2；超过限额且重传队列里不止一个包时，设 `TSQ_THROTTLED`，等下面释放 skb 时 `tcp_wfree` 把这条连接排进每个 CPU 的队列，再由后台处理接着发。

##### 其他改动

4.2 Xen：

> Xen virtual network driver has higher latency than a physical NIC. Having only 128K as limit for TSQ introduced 30% regression in guest throughput.

意思是：Xen 的虚拟网卡延迟比实体网卡高，限额只有 128K 让客户机的吞吐倒退了 30%。

来源：Wei Liu，"tcp: double default TSQ output bytes limit"，作者日期 2015-06-03，linux-git 提交 c39c4c6abb89，4.2。一类。存档 `I-04-commit-double-tsq.txt` 第 13 行。

5.0：有 pacing 的连接不受 sysctl 管，默认 1 MB。

> After TCP GSO conversion, increasing limit_output_bytes to 1 MB is safe, since this maps to 16 skbs at most in qdisc or device queues.

意思是：TCP GSO 改造以后，把限额提到 1 MB 是安全的，因为这最多对应 qdisc 或设备队列里的 16 个 skb。

来源：同上。一类。存档 `I-15-commit-tsq-paced-flows.txt` 第 16 行。

测量(40 Gbit mlx4 网卡，10 次 netperf，单位说明里没写，应是 Mbit/s)：改前第一次 27711(存档 `I-15-commit-tsq-paced-flows.txt` 第 32 行)，改后第一次 37434(同一存档第 44 行)。

4.15：wifi。提交说明说很多人报告 TSQ 让 wifi 聚合失效；当时的做法是最多允许 1 毫秒的字节排进 qdisc 和驱动队列，但 wifi 聚合需要更大的预算(存档 `I-14-commit-drivers-tweak-tsq.txt` 第 13 到 17 行)。

4.9：重传也受限。原因是大窗口加一批重传时，一次 `tcp_xmit_retransmit_queue()` 可以排几千个 skb，造成延迟尖刺(存档 `I-66-commit-tsq-retransmits.txt` 第 20 行起)。

6.16：撤回 2018 年的一半。

> It allows TCP to queue around 2 ms worth of data per flow, defeating tcp_rcv_rtt_update() accuracy on the receiver, forcing it to increase sk->sk_rcvbuf even if the real RTT is around 100 us.

意思是：对 pacing 连接放开 sysctl，让 TCP 每条连接排约 2 毫秒的数据，使接收方的往返时间估计失真，被迫把接收缓冲区加大，哪怕实际往返时间只有约 100 微秒。

来源：Eric Dumazet，"tcp: always use tcp_limit_output_bytes limitation"，作者日期 2025-05-13，linux-git 提交 c4221a8cc3a7，6.16。一类。存档 `I-06-commit-tsq-always-limit.txt` 第 19 行。

这把发送一侧(TSQ)和接收一侧(自动调)连成一个因果：发送方堆得多，接收方量到的往返时间就长，缓冲区就被调大。

#### 2.3.6 `tcp_notsent_lowat`

> Idea of this patch is to add optional limitation of number of unsent bytes in TCP sockets, to reduce usage of kernel memory.

意思是：这个补丁的想法是给 TCP 连接里"还没发出去的字节数"加一个可选的限制，减少内核内存占用。

来源：Eric Dumazet，"tcp: TCP_NOTSENT_LOWAT socket option"，作者日期 2013-07-22，linux-git 提交 c9bee3b7fdec，3.12。一类。存档 `I-58-commit-notsent-lowat.txt` 第 13 行。

> With 200 concurrent netperf -t TCP_STREAM sessions, amount of kernel memory used by TCP buffers shrinks by ~55 % (20567 pages instead of 45458)

意思是：200 个并发 netperf 连接时，TCP 缓冲占的内核内存减少约 55%，从 45458 页降到 20567 页。

来源：同上。一类。存档 `I-58-commit-notsent-lowat.txt` 第 52 行。

sysctl 的默认值是 UINT_MAX，表示没有限制(存档 `I-58-commit-notsent-lowat.txt` 第 34 行)。

2018 年(5.0)补了一个麻烦：

> Once the limit is reached, TCP stack generates an [E]POLLOUT event for every incoming ACK packet.

意思是：一旦到了限额，TCP 对每个到达的确认都产生一次可写事件。

来源：Eric Dumazet，"tcp: reduce POLLOUT events caused by TCP_NOTSENT_LOWAT"，作者日期 2018-12-04，linux-git 提交 a74f0fa082b7，5.0。一类。存档 `I-59-commit-notsent-lowat-pollout.txt` 第 18 行。

(Apple 的相同做法、IETF 或网上对它来源的说法：这次没查。)

#### 2.3.7 窗口为 0 与询问

最早的规定在 RFC 793(1981 年 9 月)第 3.7 节，RFC 1122(1989 年 10 月)把它升成"必须支持"。

RFC 793 对"收缩窗口"的态度：

> This, so called "shrinking the window," is strongly discouraged.

意思是：先报大窗口再报小很多的窗口(所谓"收缩窗口")，强烈不建议。

来源：RFC 793，Postel 编，1981-09，https://www.rfc-editor.org/rfc/rfc793.txt。一类。存档 `I-49-rfc793.txt` 第 2693 行。

对窗口为 0 的发送方：

> The sending TCP must be prepared to accept from the user and send at least one octet of new data even if the send window is zero.

意思是：发送方即使窗口是 0，也要准备好接收程序的数据，并且至少发出 1 个字节的新数据。

来源：同上。一类。存档 `I-49-rfc793.txt` 第 2698 行。

> The sending TCP must regularly retransmit to the receiving TCP even when the window is zero. Two minutes is recommended for the retransmission interval when the window is zero.

意思是：窗口为 0 时发送方也必须定期重发，建议间隔两分钟。

来源：同上。一类。存档 `I-49-rfc793.txt` 第 2700 行。

> When the receiving TCP has a zero window and a segment arrives it must still send an acknowledgment showing its next expected sequence number and current window (zero).

意思是：窗口为 0 时到了一个段，接收方仍然必须回一个确认，写明下一个期望的序号和当前窗口 0。

来源：同上。一类。存档 `I-49-rfc793.txt` 第 2706 行。

这对应第三篇 §12.3 里看到的：每次询问都回"确认号 123225、窗口 0"。

RFC 1122 把间隔改成指数增长，并讲了为什么要询问：

> It is extremely important to remember that ACK (acknowledgment) segments that contain no data are not reliably transmitted by TCP. If zero window probing is not supported, a connection may hang forever when an ACK segment that re-opens the window is lost.

意思是：不带数据的确认，TCP 不保证送到。如果不做零窗口询问，重新打开窗口的那个确认一旦丢了，连接可能永远卡住。

来源：RFC 1122 4.2.2.17，Braden 编，1989-10，https://www.rfc-editor.org/rfc/rfc1122.txt。一类。存档 `I-50-rfc1122.txt` 第 5390 行。

> The transmitting host SHOULD send the first zero-window probe when a zero window has existed for the retransmission timeout period (see Section 4.2.2.15), and SHOULD increase exponentially the interval between successive probes.

意思是：发送方应该在窗口为 0 已经持续一个重传超时时间后发第一次询问，之后间隔应该指数增长。

来源：同上。一类。存档 `I-50-rfc1122.txt` 第 5402 行。

这对应第三篇 §12.3 里看到的 0.49、1.01、2.00、3.98 秒。

Linux 里最早的实现：`TIME_PROBE0` 和 `tcp_send_probe0()` 最早出现在 0.99.14u(linux-old 里用 `-S` 查 `TIME_PROBE0`，这一版是第一个)。我没有查到更早版本里是怎么处理零窗口的。

> This routine probes a zero window. It makes a copy of the first packet in the write queue, but with just one byte of data.

意思是：这个函数负责询问零窗口：把写队列里第一个包复制一份，只带 1 字节数据。

来源：0.99.14u 的 net/inet/tcp.c，linux-old 提交 4bd143ce5(提交标题 "Import 0.99.14u")。一类。存档 `I-47-v09914u-tcp-send-probe0.txt` 第 7 行。

间隔一开始是固定的：

> #define TCP_PROBEWAIT_LEN 100	/* time to wait between probes when
> 			         * I've got something to write and
> 			         * there is no window			*/

意思是：有东西要写、对方又没窗口时，两次询问之间等 100(时钟节拍)。

来源：0.99.14u 的 net/inet/tcp.h，同提交。一类。存档 `I-48-v09914u-tcp-h-probewait.txt` 第 20 行。

(`tcp_send_probe0` 在 0.99.14u 里发完以后用 `backoff(sk->backoff) * (2 * sk->mdev + sk->rtt)` 重设定时器，也就是随询问次数拉长间隔。这行在代码里，我没有单独存档引用。)

接收方真的放不下时的两条丢包路径(第三篇待核 29)见第 5 节。

#### 2.3.8 内存记账(简短)

`wmem_alloc` / `rmem_alloc` 在 0.98 的 net-1 里就有(见 2.1)：

(代码同 2.1 引的 `sk->wmem_alloc + size >= SK_WMEM_MAX` 那一行，不重复引。)

`truesize` 这个名字最早出现在 0.99.13k(linux-old 里 `-S truesize` 的第一个版本)，之前 0.98 用的是 `mem_len`。`forward_alloc`(预先向全局 `tcp_memory_allocated` 借的页，记在连接名下)和 `wmem_queued` 都最早出现在 2.4.0-test7pre1，这一次导入里同时有 `tcp_mem`。

> sk->forward_alloc += amt*TCP_MEM_QUANTUM; atomic_add(amt, &tcp_memory_allocated);

意思是：按页向全局借，连接名下记着已经借来、还没用的量，全局记着所有连接借走的总页数。

来源：2.4.0-test7pre1 的 net/ipv4/tcp.c `tcp_mem_schedule()`，linux-old 提交 1751896cd。一类。存档 `I-60-t7pre1-tcp-mem-schedule.txt` 第 18 行。

> /* Under limit. */
> if (atomic_read(&tcp_memory_allocated) < sysctl_tcp_mem[0]) {

意思是：全局用量在 `tcp_mem` 第一个数以下，就不限制。

来源：同上。一类。存档 `I-60-t7pre1-tcp-mem-schedule.txt` 第 21 行。

`tcp_mem` 三个数的含义(同一次导入的文档)：

> pressure: when amount of memory allocated by TCP exceeds this number of pages, TCP moderates its memory consumption and enters memory pressure mode, which is exited when memory consumtion falls under "low".

意思是：压力水位：TCP 占的内存超过这个页数，就开始节制，进入"内存压力"状态，降到低水位以下才退出。

来源：2.4.0-test7pre1 的 Documentation/networking/ip-sysctl.txt。一类。存档 `I-13-t7pre1-ip-sysctl-doc.txt` 第 49 行。

这三个数的前因(为什么要有全局记账)，没找到作者本人的说法；2.4 时期的原因我没查。

### 2.4 当时放弃了哪些做法

1. 把 TSQ 限额改成完全动态，去掉 sysctl。3.12 的提交说明还计划"3.13+ 可能去掉"，结果两个月后因为 wifi 和 mvneta 倒退，反而把 sysctl 恢复成最小值(见 2.3.5，98e09386c0ef)。理由原文："several users reported throughput regressions, notably on mvneta and wifi adapters."(存档 I-03)。

2. 对有 pacing 的连接完全不用 `tcp_limit_output_bytes`(2018，5.0)。2025 年又撤回：理由是排约 2 毫秒会让接收方量到的往返时间失真，把接收缓冲区撑大(存档 I-06)。

3. 给 TSQ 加一个"限流失败"计数。Menglong Dong 在 2021-11-28 加了 `TCPSmallQueueFailure`：

> Once tcp small queue check failed in tcp_small_queue_check(), the throughput of tcp will be limited, and it's hard to distinguish whether it is out of tcp congestion control.

意思是：TSQ 检查一失败，吞吐就被限住，很难分清是不是拥塞控制造成的，所以加个计数。

来源：Menglong Dong，"net: snmp: add statistics for tcp small queue check"，作者日期 2021-11-28，linux-git 提交 aeeecb889165。一类。存档 `I-64-commit-tsq-snmp-added.txt` 第 13 行。

两天后 Eric Dumazet 撤回：

> The new SNMP variable (TCPSmallQueueFailure) can be incremented for good reasons, even on a 100Gbit single TCP_STREAM flow.

意思是：这个计数在正常情况下也会加，哪怕是一条 100 Gbit 的单流。

来源：Eric Dumazet，"Revert "net: snmp: add statistics for tcp small queue check""，作者日期 2021-11-30，linux-git 提交 ce8299b6f76f。一类。存档 `I-18-commit-revert-tsq-snmp.txt` 第 15 行。

这对第三篇很有用：TSQ 限流不是故障，所以没有计数；第三篇里数的 71、80、72 次"下面通知"是用追踪点数的，不是用计数。

4. 把接收缓冲区上限压低。2009 年 Andi Kleen 提了把 4 MB 改成 2 MB、阈值 1/128 改成 1/256 的补丁，没有被采用(v2.6.30 的代码仍是 4 MB 和 1/128，存档里没有这一版代码，凭据是仓库)。John Heffner 的理由：

> It is of course just a number, though not exactly arbitrary -- it's approximately the required value for transcontinental 100 Mbps paths.

意思是：这只是个数字，但不是随便定的，约等于跨大陆 100 Mbps 路径需要的值。

来源：John Heffner，netdev 邮件，2009-03-11，marc.info。一类。存档 `I-55-marc-2009-heffner-4mb-cap.txt` 第 31 行。

> Any cap so much lower that it would give a small bound for LAN latencies would bring us back to the bad old days where you couldn't get anything more than 10 Mbps on the wide area.

意思是：如果上限压得低到让局域网时延的情形够用，就会回到过去那种在广域网上拿不到超过 10 Mbps 的年代。

来源：同上。一类。存档 `I-55-marc-2009-heffner-4mb-cap.txt` 第 36 行。

David Miller 的回答更短：

> It's necessary Andi, you can't fill a connection on a trans- continental connection without at least a 4MB receive buffer.

意思是：这是必须的，跨大陆的连接没有至少 4 MB 的接收缓冲区就跑不满。

来源：David Miller，netdev 邮件，2009-03-11，marc.info。一类。存档 `I-56-marc-2009-miller-4mb-needed.txt` 第 22 行。

5. 用接收窗口来挡"发送方把路上的缓冲区填满"。Heffner 在同一场争论里说这不是接收窗口该干的事：

> It is really the sender's job to detect and react to this, not the receiver's.

意思是：检测并应对这种情况是发送方的事，不是接收方的事。

来源：John Heffner，netdev 邮件，2009-03-09，marc.info。一类。存档 `I-57-marc-2009-autotuning-report.txt` 第 32 行。

(两年多后 TSQ 就是"发送方自己限制"的做法。)

6. 让 TSQ 的限额跟 BQL 挂钩：Tom Herbert 提过(LWN，存档 I-24)，3.6 没做；之后改成跟 pacing 速率挂钩而不是 BQL。

没有找到的"放弃的做法"：Linux 之外的系统(FreeBSD、Windows、macOS)怎么做发送侧限流或接收自动调，这次没查。

### 2.5 留下什么遗憾

1. 2.6.7 带着接收自动调发布，但默认关；到 2.6.8 才开。`tcp(7)` 手册写的是"since Linux 2.4.17/2.6.7"，和仓库里的代码不一致(2.4.17 里没有这个开关，linux-old 里 `-S tcp_moderate_rcvbuf` 没有结果)。

> tcp_moderate_rcvbuf (Boolean; default: enabled; since Linux 2.4.17/2.6.7)

意思是：手册写"默认开，从 2.4.17/2.6.7 起"。

来源：man7.org 的 tcp(7)。三类。存档 `I-53-man-tcp7.txt` 第 415 行。

2. TSQ 的限额反复调整：3.6 的 128K、3.12 的动态、3.13 的恢复、4.2 的 256K、5.0 的 1M 加例外、6.16 的 4M 并撤回例外；每一次都是某类网卡(wifi、mvneta、Xen、40G)吞吐倒退。到 2023 年还有一次修回(f921a4a5bffa)：4.15(红黑树重传队列 75c119afe14f)起到 6.6 之间，"重传队列只有一个包时不受限"这条保护被一次改写无意中删掉了(存档 `I-16-commit-tsq-single-skb.txt` 第 18 行起：后来改成红黑树重传队列的提交无意中删掉了这个特例)。

3. 发送完成被拖太久的驱动一直是 TSQ 的麻烦：Eric Dumazet 撤回计数的说明里写，通常是驱动把发送完成拖得太久，导致 TCP 输出停顿(存档 `I-18-commit-revert-tsq-snmp.txt` 第 21 行起)。

4. `tcp_wfree` 在 ksoftirqd 里被调时会造成一个 CPU 被某个差队列"吸引"满：

> What can happen is that many flows get attracted by a low performing TX queue, and cpu servicing TX completion has to feed packets for all of them, making this cpu 100% busy in softirq mode.

意思是：很多连接会被一个性能差的发送队列"吸引"过去，处理发送完成的 CPU 要给它们全部喂包，在软中断里 100% 忙。

来源：Eric Dumazet，"tcp: TCP Small Queues and strange attractors"，作者日期 2014-10-13，linux-git 提交 9b462d02d6dd，3.18。一类。存档 `I-17-commit-tsq-strange-attractors.txt` 第 21 行。

v7.0 的 `tcp_wfree` 里留着这个处理：软中断是由 ksoftirqd 处理的，说明系统压力大，先等队列放空(存档 `I-09-v70-tcp-wfree.txt` 第 22 行起)。

5. 接收缓冲区的算法在 2025 年又出了反复：`aa251c84636c` 把增长调快后，又带回了 `65c5287892e9` 想解决的问题，Eric 于是在 6.19 加了 `tcp_rcvbuf_low_rtt`。

> This is a follow up of commit aa251c84636c ("tcp: fix too slow tcp_rcvbuf_grow() action") which brought again the issue that I tried to fix in commit 65c5287892e9 ("tcp: fix sk_rcvbuf overshoot")

意思是：这个提交是对 aa251c84636c 的补救，那个提交把 65c5287892e9 当时要修的问题又带回来了。

来源：Eric Dumazet，"tcp: add net.ipv4.tcp_rcvbuf_low_rtt"，作者日期 2025-11-19，linux-git 提交 ecfea98b7d0d，6.19。一类。存档 `I-71-commit-rcvbuf-low-rtt.txt` 第 13 行。

6. 文档和代码不一致的地方(2.4 的接收最小值 8K 对 4K)，见 2.3.2。

7. 零窗口：RFC 793 说"强烈不建议"收缩窗口，但 TCP 机制允许。Linux 在 6.x 又围绕"接收缓冲区放不下时到底能不能收缩窗口"做过改动(例如 2023 年 Cloudflare 的人提交了"允许窗口收缩"，linux-git b650d953cd39；2026 年 Simon Baatz 提交"实现 RFC 7323 窗口回缩的接收方要求"，0e24d17bd966)。这两条我只读了提交标题，没存档，写正文请不要引。

## 3 外面的源头

1. 接收缓冲区自动加大：Semke、Mahdavi、Mathis 的 SIGCOMM 1998 论文(PSC，BSD 栈上的实现)，Fisk 和 Feng 的 Dynamic Right-Sizing(LANL，Linux 内核上的实现)。原文见 2.3.3。Linux 提交说明里没有一处引用它们；Eric Dumazet 2013 年的提交说明把 `tcp_rcv_space_adjust` 叫 DRS，说明社区当时认为是这个思路。

2. TSQ：Jim Gettys 的 bufferbloat 和 Tom Herbert 的 BQL。没有外部论文。

3. 零窗口询问：RFC 793 和 RFC 1122，见 2.3.7。

4. `tcp_notsent_lowat`：提交说明没引用外部来源。我没查 Apple 或别的系统有没有同类选项。

## 4 线索核对

| 线索编号 | 线索说的 | 结果 | 凭据 |
|---|---|---|---|
| I1-a | Semke、Mahdavi、Mathis，"Automatic TCP Buffer Tuning"，SIGCOMM 1998 | 对。作者、单位 PSC、网址对；SIGCOMM 1998 这一项，PDF 在 sigcomm.org 的 1998 目录下(`conferences.sigcomm.org/sigcomm/1998/tp/paper26.pdf`)，抽出的文本里没有"SIGCOMM"字样，年份依据网址路径 | I-51 |
| I1-b | Fisk 和 Feng 的 Dynamic Right-Sizing(2001) | 对一半：论文题目、作者、LANL、"在 Linux 内核里的实现"都对；2001 年没有存档凭据(存档的 OSTI 副本没写日期)，网上搜索结果说是 2001 年 LACSI 研讨会，没存档，按"没查到"处理 | I-52 |
| I1-c | Linux 2.6.7(2004)加入 | 对一半：代码进了 2.6.7，默认关闭；默认打开是 2.6.8。`tcp(7)` 手册写 2.4.17/2.6.7，与代码不一致 | I-76、I-77、I-79、I-53 |
| I1-d | 和 John Heffner 有关 | 对，但要说清：代码作者是 David S. Miller；Heffner 是在 2004-06-10 的提交说明里被点名的问题发现人；2006-03-25 把自动调的最大值改成按内存算的提交是 Heffner 写的；2009 年他在 netdev 上解释 4 MB | I-76、I-78、I-26、I-55 |
| I2 | TSQ：Eric Dumazet，提交 46d3ceabd8d9，2012-07-11，3.6 | 对。作者日期 2012-07-11，`git describe --contains` 给 v3.6-rc1~125^2~212；3.6 发布日期 2012-09-30(标签日期)。注意：netfilter 工作坊的一份幻灯片说"实现在 Linux 3.5"，这个说法不对(我只看到搜索摘要，没存档，不能引) | I-01 |
| I3-a | "bufferbloat" 是 Jim Gettys 2010 到 2011 年提出的 | 对，更精确：2010-12-03 的博客文章里他说"I call this bufferbloat" | I-63 |
| I3-b | BQL 是 Tom Herbert，3.3 | 对。提交 114cf5802165，作者 Tom Herbert，2011-11-28，`describe` 给 v3.3-rc1 | I-22 |
| I3-c | fq_codel 是 3.5 | 对。提交 4b549a2ef4be，作者 Eric Dumazet，2012-05-11，`describe` 给 v3.5-rc1 | I-23 |
| I4 | `tcp_limit_output_bytes` 最初是 131072，后来加大过 | 对。131072(3.6)→262144(4.2)→1048576(5.0)→4194304(6.16)，中间 3.12 到 3.19 公式变过 | I-01、I-04、I-20、I-05、I-02、I-03、I-21 |
| I5 | `tcp_notsent_lowat`：3.12(2013) | 对。提交 c9bee3b7fdec，作者日期 2013-07-22，`describe` 给 v3.12-rc1~132^2~463 | I-58 |
| I6 | 6.5 前后 Eric Dumazet 用 `scaling_ratio` 换掉了 `tcp_adv_win_scale` 的算法 | 作者对；版本差一：提交 dfa2f0483360，2023-07-17，`describe` 给 v6.6-rc1，所以是 6.6(2023-10-29 发布)。"算法"也不准：不是换算法，是整个 sysctl 被删掉，改成每条连接的 `scaling_ratio` | I-68 |

## 5 回填前面文章的待核项

### 待核 32：TSQ 的道理和限额

一句话版：每条连接记着交给 qdisc 和设备、还没释放的字节数(`sk_wmem_alloc`)；超过限额就停止往下交，设"被限流"标志；下面每释放一个 skb 就调一次 `tcp_wfree`，它在标志已设的情况下把这条连接排进当前 CPU 的队列，由后台工作项(3.6 是 tasklet，6.17 起是 BH workqueue)接着调 `tcp_write_xmit`。

道理(提交说明)：见 2.3.5 的第一条和第二条引文：减少 qdisc 和设备队列里的包数，降低往返时间和拥塞窗口的偏差；为什么不能在析构函数里直接发：qdisc 锁可能已被持有。

限额怎么算(v7.0)：见 2.3.5 的 `tcp_small_queue_check` 引文。具体是 `limit = max(2 * skb->truesize, sk_pacing_rate >> sk_pacing_shift)`；再 `min` 上 `tcp_limit_output_bytes`(默认 4 MB)；再 `<<= factor`；若有 `tcp_tx_delay` 还要加上延迟对应的字节数。

如果打开了每个 socket 的人为发送延迟功能(`tcp_tx_delay`)，限额还要加上这个延迟对应的字节数(存档 `I-07-v70-tcp-small-queue-check.txt` 第 37 行起)。

第三篇实验里那几次"通知"(71、80、72)在这个公式里的含义：每一次是下面释放了一个 skb，`tcp_wfree` 发现标志已设，就排一次后台工作。"程序正占着这条连接怎么办"的答案见 2.3.5 前半。

实验里的数能不能对上我没算：第三篇没给 `sk_pacing_rate` 的值，所以我没法算出实验时的限额。

### 待核 29：`TCPRcvQDrop`、`TCPZeroWindowDrop`

这两个计数都是 Yafang Shao 加的，4.19(2018-06)：

> LINUX_MIB_TCPRCVQDROP: Number of packets meant to be queued in rcv queue but dropped because socket rcvbuf limit hit.

意思是：本来要放进接收队列、但因为 socket 的接收缓冲区上限而被丢的包数。

来源：Yafang Shao，"tcp: add new SNMP counter for drops when try to queue in rcv queue"，作者日期 2018-06-28，linux-git 提交 ea5d0c32498e。一类。存档 `I-43-commit-rcvqdrop-snmp.txt` 第 22 行。

> When sk_rmem_alloc is larger than the receive buffer and we can't schedule more memory for it, the skb will be dropped.

意思是：已占的接收内存超过接收缓冲区、又申请不到更多内存时，这个 skb 会被丢。

来源：同上。一类。存档 `I-43-commit-rcvqdrop-snmp.txt` 第 13 行。

v7.0 里的代码位置，都在 net/ipv4/tcp_input.c 的 `tcp_data_queue()`(从第 5627 行起，存档里是整个函数)。

`TCPZeroWindowDrop` 有两处。

第一处，带新数据的包恰好是下一个该收的序号(`seq == rcv_nxt`)，但接收窗口是 0。例外：一个不带数据的 FIN 仍然收(为了应付"窗口 0 还在循环发 FIN"的实现)。

> if (tcp_receive_window(tp) == 0) {
>         /* Some stacks are known to send bare FIN packets
>          * in a loop even if we send RWIN 0 in our ACK.

意思是：下一个该收的序号来了，但接收窗口是 0；有的实现在我们报了窗口 0 之后还在循环发光秃秃的 FIN。

来源：v7.0 的 net/ipv4/tcp_input.c `tcp_data_queue()`。一类。存档 `I-45-v70-tcp-data-queue.txt` 第 35 行。

> reason = SKB_DROP_REASON_TCP_ZEROWINDOW; NET_INC_STATS(sock_net(sk), LINUX_MIB_TCPZEROWINDOWDROP); goto out_of_window;

意思是：丢包原因记为"零窗口"，`TCPZeroWindowDrop` 加 1，然后走"窗口外"的处理(立即发确认，丢掉这个包)。

来源：同上。一类。存档 `I-45-v70-tcp-data-queue.txt` 第 46 行。

第二处，包的前半部分是已经收过的(`seq < rcv_nxt < end_seq`)，后半部分是新的，但窗口已经是 0：

> /* If window is closed, drop tail of packet. But after
>  * remembering D-SACK for its head made in previous line.
>  */
> if (!tcp_receive_window(tp)) {

意思是：窗口关了就丢这个包的尾巴，但先把头部那部分记成 D-SACK。

来源：同上。一类。存档 `I-45-v70-tcp-data-queue.txt` 第 122 行。

这一处同样 `NET_INC_STATS(..., LINUX_MIB_TCPZEROWINDOWDROP)`。所以第三篇 §12.3 里那个重发的 280 字节(早已收下的重复数据)没有触发它：那个包整个是旧数据，走的是"`!after(end_seq, rcv_nxt)`"那一支，记的是 `DELAYEDACKLOST`，不是零窗口丢包。

> if (!after(TCP_SKB_CB(skb)->end_seq, tp->rcv_nxt)) {
>         tcp_rcv_spurious_retrans(sk, skb);
>         /* A retransmit, 2nd most common case.  Force an immediate ack. */

意思是：整个包的数据都在已收下的范围内，是一次重传(第二常见的情形)，要立即回确认。

来源：同上。一类。存档 `I-45-v70-tcp-data-queue.txt` 第 96 行。

至于询问包(不带数据，序号是下一个序号，窗口是 0)：它的 `seq == rcv_nxt` 且 `skb->len == 0`；前面 `if (TCP_SKB_CB(skb)->seq == TCP_SKB_CB(skb)->end_seq) { __kfree_skb(skb); return; }` 先把它丢掉了(不带数据也没 FIN，直接释放，不计数)。

> if (TCP_SKB_CB(skb)->seq == TCP_SKB_CB(skb)->end_seq) { __kfree_skb(skb); return; }

意思是：不占序号的包(没有数据、没有 SYN/FIN)在这里直接释放。

来源：同上。一类。存档 `I-45-v70-tcp-data-queue.txt` 第 20 行。

(第三篇说 0 个计数、询问包"看完就扔"，和这里一致；回确认是在别的地方做的，不在这个函数里，我没查。)

`TCPRcvQDrop` 在 `tcp_data_queue()` 里一处，加上 `tcp_send_rcvq()` 一处(后者是 TCP_REPAIR 模式下往接收队列塞数据，不是网络来的包)。网络来的包走的是前一处：窗口不是 0，序号是该收的，但申请接收内存失败。

> if (tcp_try_rmem_schedule(sk, skb, skb->truesize)) {
>         /* TODO: maybe ratelimit these WIN 0 ACK ? */
>         inet_csk(sk)->icsk_ack.pending |=
>                         (ICSK_ACK_NOMEM | ICSK_ACK_NOW);
>         inet_csk_schedule_ack(sk);
>         READ_ONCE(sk->sk_data_ready)(sk);

意思是：申请接收内存失败时，先标记"没内存、要立即回确认"，并叫醒程序来读。

来源：v7.0 的 net/ipv4/tcp_input.c `tcp_data_queue()`。一类。存档 `I-45-v70-tcp-data-queue.txt` 第 53 行。

> if (skb_queue_len(&sk->sk_receive_queue) && skb->len) { reason = SKB_DROP_REASON_PROTO_MEM; NET_INC_STATS(sock_net(sk), LINUX_MIB_TCPRCVQDROP); goto drop; } sk_forced_mem_schedule(sk, skb->truesize);

意思是：接收队列里已经有数据、这个包也带数据，就丢掉并让 `TCPRcvQDrop` 加 1；否则(队列是空的，或这个包不带数据)强制给它记上内存，照收。

来源：同上。一类。存档 `I-45-v70-tcp-data-queue.txt` 第 60 行。

所以真的丢、且计数的条件是三条同时成立：包是下一个该收的序号；接收窗口大于 0；`tcp_try_rmem_schedule` 失败且接收队列里已经有数据、这个包带数据。接收队列是空的时候不丢，强制收下一个包，保证程序总能读到点东西。

什么叫"申请失败"：

> if (!tcp_can_ingest(sk, skb) || !sk_rmem_schedule(sk, skb, size)) {

意思是：已占内存超过缓冲区，或者全局内存记账不批准，就先试着整理队列(`tcp_prune_queue`)，把空洞合并、丢乱序包；还不行才返回失败。

来源：同上。一类。存档 `I-44-v70-tcp-try-rmem-schedule.txt` 第 17 行。

乱序包放不下走的是另一个计数 `TCPOFODrop`(同一个文件里 `tcp_data_queue_ofo` 里)，不是这两个之一。

为什么平时走不到：窗口是接收方按"还剩多少接收缓冲区"报的，对方守规矩就不会发超过窗口的新数据。走到的情形是：对方不守规矩，或者窗口按"净荷占一半"之类的估计报大了、实际包占的内存更大。第三篇 §12.3 之外，2012 年的提交说明讲到过这样的情形：

> This also means tcp advertises a too optimistic window for a given allocated rcvspace : When receiving frames, sk_rmem_alloc can hit sk_rcvbuf limit and we call tcp_prune_queue()/tcp_collapse() too often, especially when application is slow to drain its receive queue or in case of losses (netperf is fast, scp is slow). This is a major latency source.

意思是：窗口报得太乐观时，接收时 `sk_rmem_alloc` 会碰到 `sk_rcvbuf`，于是太频繁地整理队列；程序读得慢、或有丢包时尤其如此，是延迟的一个主要来源。

来源：Eric Dumazet，"tcp: change tcp_adv_win_scale and tcp_rmem[2]"，作者日期 2012-05-02，linux-git 提交 b49960a05e32，3.4。一类。存档 `I-27-commit-adv-win-scale-rmem2.txt` 第 28 行。

## 6 没查到的

1. 8192 和 32767(0.98 的两个上限)、1.1.0 把发送上限改成 32767、1.3.10 的 `CONFIG_SKB_LARGE` 这些改动的作者和理由：没有提交说明，代码没有注释。
2. 2.4.0-test7pre1 里缓冲区那一批代码的作者：提交只有 Linus 的导入提交；没找到当时的发布邮件(可以试 lkml.iu.edu 2000-08 的 2.4.0-test7-pre1 发布邮件或 Kernel Traffic)。
3. `tcp_mem` 在 2.4.3.3 导入里从 64<<order 变成 768<<order 的原因。
4. `wmem_queued/2` 这个唤醒判据的理由。
5. 2.6.7 里 Miller 加接收自动调时，邮件列表上有没有引用 DRS 论文：没有找到 netdev 2004 年 5 月的讨论(marc.info 能搜，但我没找对线索)。
6. 为什么 Linux 的发送自动调(2.4 的 `tcp_new_space`)是否参考了 Semke 的论文：没有凭据。两者的做法相近(都按拥塞窗口估需要多大)，但这是我的推断，不能写进正文。
7. TSQ 的第一版 RFC 邮件(v1)和 Dave Taht、Tom Herbert 在 netdev 上的原话：我只存了 LWN 转的 v2 和 LWN 的文章。
8. 其他系统(FreeBSD 的 net.inet.tcp.recvbuf_auto、Windows 的 receive window auto-tuning)怎么做：这次没查。
9. 零窗口询问之前，0.99.13k 以前的 Linux 怎么处理零窗口：只确认了 `TIME_PROBE0` 最早出现在 0.99.14u。
10. `forward_alloc` / `tcp_mem` 全局记账的设计理由，作者本人的话：没找到。


## 7 和常见说法不一样的

1. 常见说法"接收缓冲区自动调是 2.6.7 加的"：代码是 2.6.7 进的，默认关闭；默认打开是 2.6.8。(`tcp(7)` 手册也写 2.6.7，还写 2.4.17，后者与仓库不符。)
2. 一份 netfilter 工作坊幻灯片说 TSQ 在 3.5：提交在 3.6。
3. 常见说法"TSQ 限额是 128 KB"：只对 3.6 到 3.12，以及 3.13 到 4.1。之后是 256K、1M、4M；3.12 一度是动态的。
4. 线索说"Eric 在 6.5 前后用 scaling_ratio 换了算法"：版本是 6.6，且是整个 sysctl 被删。
5. `tcp_rmem` 默认值 87380 的来历：不是随便的数，是为了 `tcp_adv_win_scale=2` 时刚好得到 65535 的窗口(见 2.3.2)。
6. 第三篇里实验的"起步 131072"：这是 4.20(2018)才改成的值，之前 20 年是 87380。

## 8 给别的零件的线索

1. 窗口(零件 F 或 H，滑动窗口、窗口扩大)：`tcp_adv_win_scale` 的 2012 年提交说明(存档 I-27)和 2023 年提交说明(存档 I-68)讲清了"报出去的窗口 = 缓冲区乘一个比例"这件事。
2. 拥塞控制/pacing：`sk_pacing_rate`(提交 95bd09eb2750，2013-08-27，3.12)和 sch_fq，I-19 里 Eric 说 "A follow-up patch will provide a new packet scheduler (FQ)"。
3. 零窗口询问的定时器(`tcp_probe_timer`、`tcp_send_probe0`)：`TIME_PROBE0` 最早在 0.99.14u(linux-old 提交 4bd143ce5)，存档 I-47、I-48。写定时器那个零件的人可以用。
4. 丢包计数：`TCPOFODrop`、`TCPRcvQDrop`、`TCPZeroWindowDrop`、`TCPSmallQueueFailure`(已撤回)，见 I-42、I-43、I-64、I-18。
5. 重传队列改成红黑树的提交 75c119afe14f(2018)，I-16 提到，属于重传那个零件。
6. 2.4.0-test7pre1 这一次导入是个大批量改动(同时有 SACK、FACK、DSACK、ECN 的文档和 `tcp_reordering`)，I-13 文档里能看到，属于 2.4 时期 Kuznetsov 那批改动的共同背景。
7. `TCPSmallQueueFailure` 被撤回的说明里提到 `skb_orphan()` 在 `ndo_start_xmit` 里的老做法，属于驱动和 qdisc 那一块。

## 9 存档清单

| 存档文件名 | 网址 | 是什么 | 类 |
|---|---|---|---|
| I-01-commit-tsq.txt | github.com/torvalds/linux/commit/46d3ceabd8d9… | TSQ 提交说明 | 一类 |
| I-02-commit-tsq-dynamic.txt | …/c9eeec26e32e… | TSQ 动态限额 | 一类 |
| I-03-commit-tsq-minimal.txt | …/98e09386c0ef… | 恢复最小排队量 | 一类 |
| I-04-commit-double-tsq.txt | …/c39c4c6abb89… | 限额翻倍(Xen) | 一类 |
| I-05-commit-tsq-4mb.txt | …/9ea3bfa61b09… | 默认 4 MB | 一类 |
| I-06-commit-tsq-always-limit.txt | …/c4221a8cc3a7… | pacing 连接也受限 | 一类 |
| I-07-v70-tcp-small-queue-check.txt | v7.0 net/ipv4/tcp_output.c | `tcp_small_queue_check` 和注释 | 一类 |
| I-08-v70-tsq-comment-handler.txt | 同上 | TSQ 总注释和后台处理 | 一类 |
| I-09-v70-tcp-wfree.txt | 同上 | `tcp_wfree` | 一类 |
| I-10-t7pre1-tcp-defaults.txt | history.git 2.4.0-test7pre1 net/ipv4/tcp.c | 三组数的初值和 `tcp_mem` 算法 | 一类 |
| I-11-t7pre1-buffer-tuning.txt | 同上 tcp_input.c | 建立连接时调缓冲区 | 一类 |
| I-12-t7pre1-tcp-new-space.txt | 同上 | 发送缓冲区自动加大 | 一类 |
| I-13-t7pre1-ip-sysctl-doc.txt | 同上 ip-sysctl.txt | 三组数的文档 | 一类 |
| I-14-commit-drivers-tweak-tsq.txt | …/3a9b76fd0db9… | `sk_pacing_shift` | 一类 |
| I-15-commit-tsq-paced-flows.txt | …/c73e5807e4f6… | pacing 连接不用 sysctl | 一类 |
| I-16-commit-tsq-single-skb.txt | …/f921a4a5bffa… | 重传队列一个包的特例 | 一类 |
| I-17-commit-tsq-strange-attractors.txt | …/9b462d02d6dd… | ksoftirqd 里的处理 | 一类 |
| I-18-commit-revert-tsq-snmp.txt | …/ce8299b6f76f… | 撤回限流计数 | 一类 |
| I-19-commit-tso-autosizing.txt | …/95bd09eb2750… | `sk_pacing_rate` | 一类 |
| I-20-patch-tsq-paced-flows.txt | …/c73e5807e4f6….patch | 同提交的补丁(含默认值改动) | 一类 |
| I-21-patch-refine-tso-autosizing.txt | …/605ad7f184b6.patch | 限额改成 min(...) 的补丁 | 一类 |
| I-22-commit-bql.txt | …/114cf5802165… | BQL | 一类 |
| I-23-commit-fq-codel.txt | …/4b549a2ef4be… | fq_codel | 一类 |
| I-24-lwn-tcp-small-queues.txt | lwn.net/Articles/507065/ | LWN 对 TSQ 的报道 | 二类 |
| I-25-lwn-tsq-patch-posting.txt | lwn.net/Articles/506237/ | LWN 转存的 RFC v2 邮件 | 二类 |
| I-26-commit-heffner-max-buffers.txt | …/7b4f4b5ebcea… | 按内存池定最大缓冲 | 一类 |
| I-27-commit-adv-win-scale-rmem2.txt | …/b49960a05e32… | 3.4 改 `tcp_adv_win_scale` 和 rmem[2] | 一类 |
| I-28-commit-rmem2-32mb.txt | …/572be9bf9d0d… | rmem[2] 32 MB | 一类 |
| I-29-commit-rmem-128k.txt | …/a337531b942b… | rmem[1] 128K | 一类 |
| I-30-v70-tcp-init-buffer-defaults.txt | v7.0 net/ipv4/tcp.c | 现在的三组数初值 | 一类 |
| I-31-v70-tcp-init-mem.txt | 同上 | 现在的 `tcp_mem` 算法 | 一类 |
| I-32-v098-sock-h-wmem-max.txt | history.git 0.98 net/tcp/sock.h | 8192 / 32767 | 一类 |
| I-33-v098-sock-c-mem-accounting.txt | 同上 sock.c | 0.98 的内存记账 | 一类 |
| I-34-v099-sock-h-rmem-max.txt | 0.99 net/tcp/sock.h | 0.99 的两个上限 | 一类 |
| I-35-v09913k-sock-c-sndbuf-init.txt | 0.99.13k net/inet/sock.c | `sndbuf` 字段初值 | 一类 |
| I-36-v09913k-so-sndbuf.txt | 同上 | `SO_SNDBUF` 上限 | 一类 |
| I-37-v110-skbuff-h-wmem-max.txt | 1.1.0 net/inet/skbuff.h | 发送上限 32767 | 一类 |
| I-38-v1310-skbuff-h-large.txt | 1.3.10 include/linux/skbuff.h | `CONFIG_SKB_LARGE` | 一类 |
| I-39-v2137-sock-c-sysctl-vars.txt | 2.1.37pre3 net/core/sock.c | 运行时可调变量 | 一类 |
| I-40-v21100-tcp-ipv4-3mtu.txt | 2.1.100pre1 tcp_ipv4.c | 3 个 MTU 的下限 | 一类 |
| I-41-t7pre1-tcp-input-header.txt | 2.4.0-test7pre1 tcp_input.c | 文件头 Id 行 | 一类 |
| I-42-commit-zero-window-drop-snmp.txt | …/fb223502ec08… | `TCPZeroWindowDrop` | 一类 |
| I-43-commit-rcvqdrop-snmp.txt | …/ea5d0c32498e… | `TCPRcvQDrop` | 一类 |
| I-44-v70-tcp-try-rmem-schedule.txt | v7.0 tcp_input.c | 申请接收内存 | 一类 |
| I-45-v70-tcp-data-queue.txt | 同上 | `tcp_data_queue` 全函数 | 一类 |
| I-46-v70-tcp-send-rcvq-rcvqdrop.txt | 同上 | `tcp_send_rcvq`(修复模式) | 一类 |
| I-47-v09914u-tcp-send-probe0.txt | 0.99.14u net/inet/tcp.c | `tcp_send_probe0` | 一类 |
| I-48-v09914u-tcp-h-probewait.txt | 0.99.14u net/inet/tcp.h | `TCP_PROBEWAIT_LEN` | 一类 |
| I-49-rfc793.txt | rfc-editor.org/rfc/rfc793.txt | RFC 793 | 一类 |
| I-50-rfc1122.txt | rfc-editor.org/rfc/rfc1122.txt | RFC 1122 | 一类 |
| I-51-semke-autotune-1998.txt | sigcomm.org 1998 paper26.pdf | Semke 等人的论文 | 一类 |
| I-52-fisk-feng-drs-2001.txt | osti.gov/servlets/purl/975768 | Fisk、Feng 的论文 | 一类 |
| I-53-man-tcp7.txt | man7.org tcp(7) | 手册页 | 三类 |
| I-55-marc-2009-heffner-4mb-cap.txt | marc.info 2009-03-11 | Heffner 谈 4 MB | 一类 |
| I-56-marc-2009-miller-4mb-needed.txt | marc.info 2009-03-11 | Miller 谈 4 MB | 一类 |
| I-57-marc-2009-autotuning-report.txt | marc.info 2009-03-09 | Heffner 回复里引的报告 | 一类 |
| I-54-marc-2009-rx-autotuning-harmful.txt | marc.info 2009-03-11 | Andi Kleen 的补丁 | 一类 |
| I-58-commit-notsent-lowat.txt | …/c9bee3b7fdec… | `TCP_NOTSENT_LOWAT` | 一类 |
| I-59-commit-notsent-lowat-pollout.txt | …/a74f0fa082b7… | 减少可写事件 | 一类 |
| I-60-t7pre1-tcp-mem-schedule.txt | 2.4.0-test7pre1 tcp.c | `tcp_mem_schedule` | 一类 |
| I-61-gettys-2010-whose-house.txt | gettys.wordpress.com 2010-12-06 | Gettys 的第二篇 | 一类 |
| I-63-gettys-2010-criminal-mastermind.txt | gettys.wordpress.com 2010-12-03 | Gettys 的第一篇 | 一类 |
| I-64-commit-tsq-snmp-added.txt | …/aeeecb889165… | 加限流失败计数 | 一类 |
| I-65-commit-tsq-bh-workqueue.txt | …/fd0406e5ca53… | tasklet 换 BH workqueue | 一类 |
| I-66-commit-tsq-retransmits.txt | …/f9616c35a0d7… | 重传也受 TSQ | 一类 |
| I-67-commit-tsq-shortcut.txt | …/75eefc6c59fd… | 前两个包总能发 | 一类 |
| I-68-commit-get-rid-adv-win-scale.txt | …/dfa2f0483360… | 去掉 `tcp_adv_win_scale` | 一类 |
| I-69-commit-smoother-autotune.txt | …/c3916ad9320e… | 接收自动调连续函数 | 一类 |
| I-70-commit-rcvspace-queue-aware.txt | …/ea33537d8292… | 读不过来时别高估 | 一类 |
| I-71-commit-rcvbuf-low-rtt.txt | …/ecfea98b7d0d… | `tcp_rcvbuf_low_rtt` | 一类 |
| I-72-commit-fix-drs-313.txt | …/b0983d3c9b13… | 3.13 修 DRS | 一类 |
| I-73-t7pre1-tcp-min-write-space.txt | 2.4.0-test7pre1 include/net/tcp.h | `tcp_min_write_space` | 一类 |
| I-74-v70-sk-stream-min-wspace.txt | v7.0 include/net/sock.h | `sk_stream_min_wspace` | 一类 |
| I-75-v70-sk-stream-is-writeable.txt | 同上 | `sk_stream_is_writeable` | 一类 |
| I-76-bk-commit-rcvbuf-grow.txt | history.git c5dc74915f | 接收缓冲区自动加大 | 一类 |
| I-77-bk-commit-rcvbuf-sysctl-off.txt | history.git e8259a9430 | 开关、暂时关 | 一类 |
| I-78-bk-commit-rcvbuf-fixes.txt | history.git 65cfd02740 | Heffner 发现的问题 | 一类 |
| I-79-bk-commit-sysctl-defaults.txt | history.git 429b6546ca | 默认值改动 | 一类 |
| I-80-bk-v267-tcp-rcv-space-adjust.txt | history.git c5dc74915f 的 tcp_input.c | `tcp_rcv_space_adjust` 代码 | 一类 |
| I-81-v70-tcp-update-pacing-rate.txt | v7.0 tcp_input.c | pacing 速率算法 | 一类 |
| I-82-v70-ip-sysctl-doc-buffers.txt | v7.0 ip-sysctl.rst | 现在的文档 | 一类 |
| I-83-bk-v2433-tcp-mem-768.txt | history.git 1a0153507f tcp.c | `tcp_mem` 768<<order | 一类 |
| I-84-commit-halve-tcp-mem.txt | …/b66e91ccbc34… | `tcp_mem` 砍一半 | 一类 |
| I-85-v70-tcp-release-cb.txt | v7.0 tcp_output.c | `tcp_release_cb` | 一类 |
| I-86-v70-sock-init-pacing-shift.txt | v7.0 net/core/sock.c | `sk_pacing_shift` 初值 | 一类 |
| I-87-v70-pacing-ratio-defaults.txt | v7.0 tcp_ipv4.c | pacing 比例默认值 | 一类 |
| I-88-v098-commit-msg.txt | history.git 49a5ead6f | 0.98 提交说明 | 一类 |
