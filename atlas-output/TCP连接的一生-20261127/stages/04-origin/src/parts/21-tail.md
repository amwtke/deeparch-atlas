## 没有查到的

正文里写了"没有找到""没有查到"的地方，按节收在这里，一共 123 条。它们是这一篇留下的空白，不是结论。

§3 开场：Linux 出现之前，规则已经定了：

- 窗口栏为什么当初定成 16 位：RFC 675、RFC 793、IEN 2、Cerf 和 Kahn 的论文都只说栏是 16 位；RFC 1072、1323、7323 说的是后果。
- "滑动窗口"这个叫法最早出自哪份文献：RFC 793 全文没有 sliding；只有 John Day 2025 年 12 月邮件里的个人说法（他找不到 1972、1973 年以前的滑动窗口流量控制文献，动态窗口最早出现在 CYCLADES TS），三类，没有进正文。
- CYCLADES 的原始文献。
- TCP 和 IP 拆成两层的确切时间和决定的文件（只有 1977 年 IEN 2 的建议）。
- 1983 年 1 月 1 日全网切换到 IP/TCP 当天是否完成；4.2BSD 的发行日期。
- C7·进程不一定在场：协议文件里没有找到把它写下来的地方。C8·一台机器上很多程序 里"每个程序发多快要有共用的规矩"这一半，也没有找到单独写它的文件（端口那一半在 RFC 793 讲复用的一段里）。

§4 这三十年是谁在写：

1. Ross Biro 本人为什么自己写网络栈、为什么没有用 BSD 的代码：没有他本人的话。
2. Linus 本人就网络栈为什么不用 BSD 代码说过的话：没有找到（1993 年的访谈只谈了 386BSD，和网络代码无关）。1992 到 1993 年 comp.os.linux、comp.os.minix 上的原帖没有找到。
3. Ross Biro 退出的原话和确切日期：只有 NAG（三类）写 1993 年 5 月；Fred van Kempen 的访谈只说"难听的骂战"，也没有找到访谈日期。
4. Alan Cox 接手 net-2 的当事人原话（1993 年的发帖）：没有找到。HOWTO 和 NAG 对 NET-2D 指谁的说法有出入，分不清。
5. NET3 改名发生在 1.0 到 1.1.56 之间的哪一版：没有逐版查。NET4 这个名字是谁起的、指什么：没有找到当事人的说法。
6. 1.3.0 把 net/inet 改名 net/ipv4、1.3.62 把 tcp.c 拆成四个文件，各是谁做的：没有找到。
7. 2.1 开发期谁在哪一版改了什么的细目：只看了文件头和改动记录，没有逐个提交（旧版本的仓库里每个版本只有一个提交），也没有读 Miller、Kuznetsov 当时的邮件。
8. softnet 里谁写了哪一部分；NAPI 的作者：没有找到直接资料。
9. netdev 邮件列表的开设日期；Miller 把合入工作交给 Kicinski 的宣布：没有找到。
10. 2.2.0pre5 的发布日期，以及 1.1.x 各版的日期：没有找到发布邮件，kernel.org 的 v1.1 目录里也没有对应的压缩包。
11. USL 诉 BSDi 官司的起止日期和 Net/2 的内容：没有打开原始资料，正文没有写。

§5 socket 接口，和 fd 到连接记录中间的两个对象：

- 0.96a 的 net/socket.c 是谁写的、写于哪天：文件无署名，0.96a 的日期只有提交标题 "May 22, 1992 ??"。
- 0.99.13k 加指回 socket 的指针、1.1.79 到 1.1.81 的存放改动、2.1.15 到 2.1.22 的接线、2.3.15pre3 的 sock_map_fd、2.4.0-test3pre3 的 sockfs：作者和理由都没有找到（这些提交只有 Import 标题，1995 年 6 月以前没有 lkml 存档）。
- 为什么 socket 和 sock 是两个对象：源码注释、提交说明、邮件里都没有解释；2010 年 netdev 上有人问过为什么不照 BSD 的抽象做，页面里没有回答，没存档。
- Linus 本人关于 STREAMS 的话；STREAMS / TLI 进 System V 的年份（没有存下一类或二类资料）。
- 2002-02-10 拆分前后各层的 sizeof：提交说明和邮件里都没有；只有 2004-09-13 提交说明里的 slab 对象大小。
- x86-64 的独立 socket 系统调用号、Alpha 的号码和 4.2BSD 是否一致、Alpha 加独立调用的理由：只有命令输出，没有存档，正文没有写。
- 7.0 的 net/socket.c 里是否仍保留 socketcall：只有命令输出，没有单独存档，正文没有写。

§6 包怎么找到连接记录：

1. 2.1.28 重写的设计理由：提交是 Linus 的整包导入，没有说明；邮件里只有目标和一个测量，没有改前改后的表对比，128 格这个数也没有理由。
2. 2.1.90pre1 的 512 格、32 项一级缓存的理由和作者：提交说明只有 Linus 的总述，文件里没有署名。
3. 2.3.4 里表大小改成开机时按内存算的作者，和 2.3.15pre3 里每格一把读写锁、删掉一级缓存的作者和理由：导入快照，没有署名。
4. 0.98、1.0 时代 `get_sock()` 的并发保护（单 CPU 靠什么）：只确认了函数体里没有锁，没有展开。
5. Tom Herbert 2010 年第一版 SO_REUSEPORT 为什么被搁置：只有他 2010-06 自己的说法，没有找到别人的反对意见。
6. McKenney 和 Dove 论文的 SIGCOMM 版：存档的是 Computing Systems 1992 年春季刊，SIGCOMM 版没有打开。
7. 4.4BSD 是否也有散列表：只打开了 4.3BSD 的 Tahoe 和 Reno，没有存档 4.4BSD 的文件，不下结论。
8. Linux 一侧有没有说 1997 年的重写参考了 McKenney 和 Dove 的论文：没有找到。

§7 包的容器：

1. 0.98 的 sk_buff 是谁写的：历史库里没有作者信息；Cox 1996 年只说网络代码的核心结构可以追到 Ross Biro 的最初的网络实现，没有逐个结构说。
2. 1.1.20 到 1.3.6 之间，“为什么要改缓冲区格式”的邮件或说明：没有，只有 Cox 1996 年那篇文章讲结果。Cox 给的理由是连续缓冲让别的操作快得多，没有直接写“为了不拷贝”。
3. Ross Biro 当年选自己的缓冲结构而不用 BSD 的小缓冲链的原话，Fred van Kempen 接手时的想法：没有。
4. 2.1.91pre1 把容器和数据分开分配、引入 TCP 每包信息的人和理由：历史库里只有 "Import"，文件头只记了 Andi Kleen 改成 slab。
5. 2.4.4-pre3 的具体日期（到天）；Alexey Kuznetsov 在零拷贝这批改动里做了什么：没有凭据。
6. 7.0 的 sk_buff 字节数：选项太多没有算；第三篇的 256 字节是实验机上看到的。
7. David Miller 那两页 How SKBs work 的写作日期：页面不署名、没有日期。
8. 2022 年把片段数上限提到 45 的补丁最后进了哪一版：没有查到。
9. 1.1.4、1.1.20 这两版的发布日期：kernel.org 的目录页里没有对应压缩包。

§8 三个入口，加上硬件中断和成批收包：

- 0.98 到 1.0 之间，“中断里一路处理完”是谁、在哪一版改成“排队加下半部”的，没有查到；0.98 的 `dev.c` 文件头没有作者署名。
- 1.0 一开始为什么把定时器放进下半部、而不是直接在时钟中断里跑，没有查到作者的说明。
- 2.0.0 到 2.2.0 之间，下半部一轮处理“超过一个滴答就停”是哪一版、谁加的，没有查到。
- 为什么 2.3.43 把队列上限 300 拿来当一次软中断的预算，为什么每块网卡一轮是 64，为什么 7.0 的软中断限制是 2 毫秒和 10 次，没有查到理由（7.0 只有一句“通过实验定下来的”）。
- 1999 年 Mindcraft 争论里，David Miller、Alan Cox 对“是不是下半部的问题”的直接回应没有查到；Linus 在 1999 年 Usenix 的讲话里对这件事说了什么，没有取到。
- 2.4.7-pre5 的发布日期没有查到，只知道在 2.4.6（2001-07-04）与 2.4.7（2001-07-20）之间；1.1.73 的发布日期也没有查到。
- 2013 年的 busy poll 和 2021 年的 threaded NAPI，除了提交说明以外，当事人为什么要加、加了以后量到什么，没有查。
- BSD 里那个队列和软件中断的原始源码没有存，只有 Mogul 论文的描述；Linux 作者有没有参照它，没有查到说明。

§9 一把锁和待办队列：

1. 1.3.65 引入 `lock_sock()` / `release_sock()` 的作者和理由：提交没有作者和说明，只有源码注释里"到细粒度 SMP 之前是安全的"。
2. 2.1.30 把 `users` 改名 `sock_readers`、2.1.119pre1 加原子变量和 `synchronize_bh()` 的作者和理由：没有说明。
3. 2.3.4pre1 自旋锁加占用标记加等待队列的作者，以及"为什么不直接用一把普通的锁"的原话：没有。常说的"是 Alexey Kuznetsov 做的"没有凭据。
4. 2.3.41pre2 把 `__release_sock()` 改成放开自旋锁处理待办的理由：这一版没有提交说明。
5. 2.3.41pre2 加 prequeue 时的原始说明(邮件或提交说明)：没有找到，只有源码注释和 Van Jacobson 1993 年的邮件；注释只署了缩写 `--ANK`；更早的 1.1.25、1.2.0 文件头作者表里有 "A.N.Kuznetsov"，缩写和这个名字对得上，但这条注释本身没有写全名。
6. 为什么上限里加的是 64 KB：4.9 的说明里没有解释这个数。
7. Linux 为什么不选 BSD 的抬高中断优先级，以及不采用 Van Jacobson 2006 年的 netchannels：没有 Linux 作者的原话。
8. `owner` 指针在哪一版、谁改成整数 `owned`：这一节只确认 2.5.42 是指针、7.0 是整数，中间那次改动没有存档。
9. 2010 年把 TCP 接上待办上限的提交、3.14 修死锁的提交、6.7 里"清待办时也调 release_cb"的提交：只看过说明，没有存档，正文没有写它们的内容。

§10 握手时排队的两个地方，和握到一半太多时改用 cookie：

- 1996 年 9 月 Panix 自己当时发的公告原文。查到的 Rosen 的研讨会摘要是事后写的，页面上没有日期；Cypherpunks 上转载的状态通知连不上；NANOG 只取到一条邮件。
- CERT 公告 CA-96.21 里说的"两本地下杂志"是哪两本，公告没有点名；Rosen 说是 2600 和 Phrack。
- Bernstein 1996-09-16 的那封原邮件（他的邮件列表存档从 09-25 开始），和 Perry Metzger 声称更早提过的那封邮件，都没有核对。
- Eric Schenk 最早发在 Linux netdev 邮件列表上的原邮件，和他给 2.0.29 的补丁源码，都没有取到。
- 1.3.2 把 listen 的截断值从 5 改成 128 的作者和理由；2.1.53 把 `tcp_max_syn_backlog` 定成 1024、2.1.93 去掉"挤掉最老的"、2.1.112 把 1024 降到 128 的理由；2.3.41 里"256 能解决大部分问题"那次实验的做法和做实验的人。
- 0.99 为什么用一个计数管两处（tcp.c 文件头署 Ross Biro，但这个计数是不是他加的没有说明）；2.1.53 把它拆成两个数是谁写的、为什么，改动说明只有一行"加了新的 listen 语义"。
- 1.1.70 的发布日期没有查到。1.3.63 加上否掉 3/2 的注释的作者没有查到。
- `somaxconn` 从写死的常数变成可调项（listen 手册说 2.4.25）的那次提交没有存档，只有一条本地仓库里的线索（2.6.0-test10 里合入，Nickolai Zeldovich），没有写进正文。
- 4.4 把握到一半的上限改成直接比 backlog 时，为什么不再用 `tcp_max_syn_backlog` 封顶，提交说明没写；正文里的解释是从两份说明读出来的。
- 2.3.41 的文档里"cookie 严重违反 TCP 协议"那段话是谁写的。
- Zhongqiu Duan 当时是谁，没有查。

§11 重发的两条路，和超时前的试探性重发：

- 0.99.11 里往返时间估计（平均偏差、不量重发后的包）是谁写的：文件头署名的几个人没有哪一条对得上。
- 0.99.15 之前的 0.99.14 系列里翻倍封顶是谁加的：kernel.org 上没有 0.99.14x 的压缩包，存档取的是 0.99.15。
- 1.1.20 里 0.2 秒的下限是谁加的、为什么取 20 个节拍：注释里只有"BSD 的延迟确认"。
- 放弃前的次数从 25 改成 15（0.99.10）是谁改的、为什么：提交说明里没有写。
- 1.3.87 的快速重发是谁写的；2.1.8 文件头里那个只署名 Eric 的人是不是 Eric Schenk：文件里没写。
- 2.1.36 到 2.1.91 的选择确认是谁写的，2.4.0-test7 的五个状态是谁设计的：没有署名。
- Mathis 和 Mahdavi 1996 年 FACK 论文原文没有存，只有 Linux 提交说明引用它。
- Linux 一方讲为什么不照 RFC 6298 取 1 秒下限的话；F-RTO 为什么在加入的同一天改成默认关：没有找到。
- 4.3BSD 里 PR_SLOWHZ 的具体值没查，所以"64 个单位等于 64 秒"这一步没有凭据。

§12 拥塞窗口怎么加怎么减，算法可以换：

- 0.99.14x 里加入慢启动门限和 Jacobson 慢启动的具体作者；文件头只有"Charles Hedrick: TCP fixes"，对不上这一段。这几个 alpha 版的发布日期也没有。
- 2.1.8 加入 Vegas 的作者和理由、2.1.11 把默认关掉的理由、2.1.92 把它删掉的理由：提交说明只有"Import 版本号"。
- Hemminger 或 Miller 对"为什么把拥塞算法做成可替换"的原话。
- Vegas、Westwood、H-TCP、HighSpeed、Hybla 等为什么没有成为默认：没有 Linux 当事人的原话，只有配置里每个算法的简介；HighSpeed、Hybla 的配置项没有单独存档。
- HyStart 的技术报告原文没存，"为什么需要 HyStart"没有作者原话。
- 2011 年起步窗口提交之前 netdev 上的讨论没有查；提交说明只有标题。
- BBR 第二、三版是否进了主线：7.0 里只确认还是第一代，没有一手资料说别的树里的情况。
- 4.x 以后窗口减小的细节（PRR 之外）没有展开。

§13 两个缓冲区：上限自己变大，下面压太多先不交：

- 8192 和 32767（0.98）、1.1.0 改发送上限、1.3.10 的 65535 选项、发送默认 16K、发送最大 128K、接收最小 4K、"腾出一半才叫醒"，这些数和改动的作者与理由都没有找到：提交说明里没有，代码里没有注释。
- 2.4.0-test7pre1 里缓冲区这一批代码的作者没有查到：提交只有 Linus Torvalds 的导入提交；当时的发布邮件没有找到。
- `tcp_mem` 的算法为什么在 2.4.3.3 的导入里从 64、200、256 改成 768、1024、1536，以及全局按页记账的设计理由、作者本人的话，都没有找到。
- David S. Miller 2004 年加接收缓冲区自动调时，邮件列表上有没有提到 Semke 或 Fisk 和 Feng 的论文：没有找到当时的讨论；提交说明里没有引用。
- TSQ 的第一版 RFC 邮件，以及 Dave Taht、Tom Herbert 在 netdev 上的原话没有找到，只有 LWN 的文章和转存的第二版邮件。
- FreeBSD、Windows、macOS 怎么做接收自动调和发送侧限流，没有查。Apple 有没有和 `TCP_NOTSENT_LOWAT` 同类的选项也没有查，所以正文没写这个选项。
- 零窗口时发询问的做法（0.99.14u 里最早能看到）没有写进本节，留给 §14 定时器。

§14 连接身上的那几个定时器：

- 2.1.8 的 `tcp_timer.c` 是谁写的：文件头署名一串人，导入的版本没有提交说明。
- 2.3.15pre3、2.3.18pre1、2.3.41pre2、2.1.99pre2 这几个预发版的具体作者和改动理由：每个版本是一次整体导入，没有说明；2.3.41pre2 只能凭文件头 Id 行说是 davem。2.1.99pre2 的日期也没有查到。
- 2.4.0-test7pre1 把零窗口询问并入重发定时器的理由：发布说明只有一行 `networking updates - TCP retransmission and ordering logic`。
- 保活的 2 小时、75 秒、9 次，关闭后等 60 秒，握手重发 30、5、10、5 这几次变化的理由：没有找到作者的说明。0.99.14u 把保活常数改成 5 分钟、1.3.0 改成 15 分钟的理由也没有找到。
- 0.98 里那些时间常数的单位：代码里没写，百分之一秒是从 6000 对"约 60 秒"推出来的。
- 0.98 里重发、延迟确认等各种原因是不是全部共用 `sk->timeout` 这一个字段、各自在链表上占几项：只读了 `timer.c` 的一部分，没有逐项核对。
- 1.x 到 2.0 之间每个版本一条连接有几个定时器：只有 0.98、2.0、2.1.8 三个点。
- Linux 的作者当时有没有讨论过 BSD 的全机周期定时器做法：没有找到。
- 4.8 的定时器轮改成不级联，对哪个 TCP 定时器有影响：提交说明没写，也没有找到测量（`J-48-commit-timer-wheel-4-8.txt`，正文没有展开）。
- `icsk_delack_max` 的初始值：没有核对（延迟确认的内容在 §15）。

§15 小包合并和延迟确认：

- 40 毫秒（`HZ/25`）和 200 毫秒（`HZ/5`）是谁定的、为什么：只找到最早出现的版本，代码注释里只有"最短/最长延迟确认时间"，提交说明没有理由。
- 0.98 的 `TCP_ACK_TIME 35` 的来由和单位：单位是从同一头文件里 `TCP_TIMEWAIT_LEN 6000`（注释"约 60 秒"）推出来的百分之一秒，代码里没写；为什么是 35 没有找到。
- 2.3.41pre2 这次重写的作者，以及它是不是参考了 Minshall 的草稿：提交说明只有 "Import …"，注释只提到 "Minshall's modification"。
- Berkeley 加延迟确认的原始文档：4.3BSD 的代码存了，4.2BSD 等更早的没找到；Nagle 本人前后说的时间也不一样（"1985 年前后"和"1980 年代初"）。
- 0.99.14n、0.99.14t 的确切发布日期：存档里没有。
- `TCP_CORK` 的 200 毫秒上限在代码里的位置：只有手册页的说法。
- Minshall 的草稿后来有没有变成 RFC：没查。
- 第三篇实验里测到 73 毫秒这一个具体数的来由：需要实验时的包间隔数据。

§16 网卡一侧的合并和拆分，多核怎么分包：

- 2002 年以前别的系统（Windows、网卡厂商）怎么做让网卡拆包，没有打开原始资料。
- Kuznetsov 2002 年三个 TSO 提交没有说明正文，他为什么这样设计没有当事人原话；他对 Feldman 那封公告的回信没有逐封打开。
- 2.4.0 里设备特性位（分散收集、硬件校验和）是谁加的：linux-old 没有作者字段；3c59x 的 BK 导入提交对应的正式版本和日期没有对上，导入日期 2002-02-04 是假的，不能用。
- 1.3.7 到 1.3.61 之间校验和字段的作者，以及 1.3.61 里第一个设置"设备给了校验和"的驱动，没有查。
- 第一批用 RSS 的 Linux 驱动是哪个、哪一年，没有一类资料；内核核心的多队列接口（2.6.23，Peter Waskiewicz，发送方向）不是接收方向的 RSS。RSS 更早的出处（别的厂商）没有查，微软文档只有抄件。
- Van Jacobson 2006 年 netchannels 的幻灯片 PDF 和 Miller 当时的博客原文没有取到，所以这一节没有写 netchannels。
- 2006 到 2017 年之间 TOE 说明页的逐次修改记录没有取到。
- RFC 2675 原文没有打开，超大包的说法来自 LWN。
- s2io 驱动自己的 LRO 在主线里存在过一段，LWN 评论里有人这样说，没有核对。
- Herbert Xu 觉得 LRO 有缺陷的理由，一类资料只有 GRO 封面信里"要能重新切开才能转发"；"见什么合什么"和卫星链路两处在 LWN 里，是转述。
- GSO 封面信里的 17.5% 是在什么机器上测的，没有查到。
- BIG TCP 合并说明里延迟数字的单位，没有写。

## 和常见说法不一样的地方

查资料时，有些事和网上、书里常见的说法对不上，一共 84 条。每条写了常见的说法、查到的是什么、凭据在哪份存档里。动笔之前我自己记错的那几条在 §2.6。

§3 开场：Linux 出现之前，规则已经定了：

- 窗口放大选项：常见的说法是出自 RFC 1323 或 RFC 7323 / 查到的是最早在 RFC 1072（1988 年 10 月），RFC 1323 是 1992 年 5 月，RFC 7323 是 2014 年 9 月 / `Z-20-rfc1072.txt`、`Z-06-rfc1323.txt`、`Z-07-rfc7323.txt`。
- 拥塞崩溃：常见的说法是 1988 年论文提出 / 这个说法 1984 年的 RFC 896 里已经有；1988 年的论文自己写的是 1986 年 10 月起已经出现 / `Z-04-rfc896.txt`、`Z-10-jacobson-1988.txt`。

§4 这三十年是谁在写：

1. 常见的说法：因为 BSD 的代码在打官司，所以 Linux 没有搬 BSD 的代码。查到的：Alan Cox 的原话是 AT&T 的官司加许可证不兼容两个原因，强调栈是从零写的，没有提 USL 或 BSDi；也没有证据显示 Linux 曾打算搬 BSD 代码后来又放弃。另有一种说法"net-2 是拿数学模拟器换来的 BSD 栈"，被 Alan Cox 在同一封邮件里驳斥。`Y-10-lkml-9908-bsd.txt`
2. 常见的说法：第一版叫 net-1。查到的：0.98 时 Linus 叫它 tcp/ip 0.8.1，net-1 是 net-2 出现后追叫的。`Y-17-old-098.txt`
3. 常见的说法：网络代码随 0.98 第一次进内核。查到的：0.97.1（1992-08-06）已经带了 Ross Biro 的 tcp-ip 桩，0.98 才有 net/tcp/ 目录；0.98 的网络代码默认没有编进标准映像。`Y-15-old-0971.txt`、`Y-17-old-098.txt`
4. 常见的说法：Kuznetsov 和 Pedro Roque 是 2.1 开发期才来的。查到的：改动记录里 1995 年（1.1.25、1.1.38、1.3.42）就有他们。`Y-79-first-appearances.txt`
5. 常见的说法：Eric Dumazet 是 2010 年前后随 Google 的一批人出现的。查到的：他 2005-06-22 就有第一个提交（cosmosbay.com 邮箱），用 google.com 邮箱的第一个提交是 2012-04-16。`Y-53-git-dumazet-first.txt`、`Y-54-git-dumazet-google.txt`
6. 1.0 的发布日期：Linus 的发布帖是 14 日，kernel.org 压缩包日期是 13 日；1.2.0 反过来，压缩包 7 日，帖子 8 日。正文里 1.0 取 Linus 发布帖的 14 日，1.2.0 取压缩包的 7 日，两处差一天都没有再核对。`Y-24-linus-10-announce.txt`、`Y-01-kernelorg-dir-v10.txt`、`Y-02-kernelorg-dir-v12.txt`
7. softnet 的作者：常见的说法是 Kuznetsov 和 Miller 两人合做。查到的：Miller 写了 2000-02-10 的驱动接口说明，softirq.c 里有署名 ANK 的重写注释，dev.c 作者栏里有 Alexey Kuznetsov，但没有一份资料把两人和 softnet 直接写在一起。`Y-39-miller-softnet-readme.txt`、`Y-68-v2343-softirq-head.txt`、`Y-35-v2343-dev-c-head.txt`

§5 socket 接口，和 fd 到连接记录中间的两个对象：

- 常见的说法：socket 一直放在 inode 里 / 查到的：0.96a 到 1.1.80 在内核的固定数组或链表里，1.1.81（1995 年 1 月）才放进 inode，2002-02 又拿出来和 inode 并排 / `A-22-v1181-socket-in-inode.txt`、`A-33-bk-viro-socket-i-killed.txt`、`A-32-bk-v260-socket-sock-structs.txt`。
- 常见的说法：sockfs 是 2.3.99 加的 / 查到的：2.3.99pre7-2 里只有一句提到 sockfs 的注释，文件系统本身在 2.4.0-test3pre3 / `A-28-v24-test3pre3-sockfs.txt`、`A-44-old-first-appearances.txt`。
- 常见的说法：sock 的拆分是 Arnaldo 在 2004 到 2005 年做的，起因是要加 DCCP / 查到的：第一刀在 2002-02-10（David S. Miller 提交，说明写"Work done by Arnaldo Carvalho de Melo"），起因点名 DCCP 的是 2004-09 和 2005-08 两次提交说明 / `A-34-bk-split-sock-2002.txt`、`A-36-bk-slab-per-proto.txt`、`A-39-git-inet-connection-sock.txt`。
- 常见的说法：32 位 x86 的独立 socket 系统调用是 4.3（2015 年）才有 / 查到的：只限 32 位 x86，Alpha 1.3.11 等更早就有独立号 / `A-53-git-x86-32-direct-socket.txt`、`A-44-old-first-appearances.txt`。
- 常见的说法：伯克利在 Gurwitz 的实现基础上改 / 查到的：致谢只说"想法来自"Gurwitz 的 4.1BSD 实现，没有说代码在它基础上改（正文没有写这一点）/ `A-54-bsd42-netimpl-acknowledgements.txt`。

§6 包怎么找到连接记录：

1. 常见的说法：Linux 一直用按四个数散列的表。查到的：1997 年 3 月（2.1.28）以前只按本地端口一个数散列。存档 `B-01-v098-get-sock.txt`、`B-05-v2128-tcp-hash.txt`。
2. 常见的说法：early demux 是 Eric Dumazet 做的。查到的：提交作者是 David S. Miller，3.6-rc1。存档 `B-18-git-early-demux.txt`。
3. 常见的说法：散列后来换成了 siphash。查到的：已建立表 7.0 里仍是 `jhash_3words`；siphash 只用在初始序号和 syncookie 上（4.11-rc1）。存档 `B-13-v70-inet-hashtables-h.txt`、`B-37-git-siphash-and-netns-salt.txt`。
4. 常见的说法：2007 年以前的散列修补覆盖了已建立表。查到的：2003 年只修了路由缓存、连接跟踪和半连接表，已建立表到 2007 年才改。存档 `B-24-bk-2003-2005-hash-commits.txt`、`B-15-git-ehash-hash-function.txt`。
5. 常见的说法：已建立连接的散列表从 2.3 起就是"一把大锁"或"每格一把锁"一直到 RCU。查到的：2.1.28 到 2.2 查表不加锁，2.3.15pre3 起每格一把读写锁，2.6.24-rc3 改成一小组锁，2.6.29 起读的时候不加锁。存档 `B-05-v2128-tcp-hash.txt`、`B-09-v2315pre-bucket-lock.txt`、`B-16-git-ehash-layout-locks.txt`、`B-17-git-rcu-lookup.txt`。
6. 1.0 的日期：目录页上压缩包日期是 1994-03-13，Linus 发布帖是 1994-03-14，正文按 `Y-versions.tsv` 写 1994-03-14。

§7 包的容器：

1. 常见的说法：零拷贝在 2.4.4 进内核。查到的：BK 历史里是 2.4.4-pre3（2001 年 4 月中旬）；2001-03-15 Miller 已说这些在 Alan Cox 的补丁树里。存档 `C-15-v244pre3-makefile.txt`、`C-45-lwn-zerocopy-2001.txt`。
2. 常见的说法：数据放进内存页是为了 sendfile。查到的：Miller 那页说是为了把文件内容直接发到 socket；Molnar 和 Miller 的邮件、Linus 的导入说明里都没有出现 sendfile 这个词。存档 `C-19-davem-skb-data.txt`、`C-43-lkml-miller-zerocopy-0101.txt`、`L-48-v2.4.3.3-zerocopy-import.txt`。
3. 常见的说法：给各层用的私有空间一直是 48 字节。查到的：2.2.0 起 48，2004-07-29 减到 40，2006-01-06 又加回 48。存档 `C-24-bk-cb40-2004.txt`、`C-25-git-cb48-2006.txt`。
4. 常见的说法：提交说明和作者能说明零拷贝是谁做的。查到的：Linus 的导入说明只记了 David Miller；框架先出现在 Ingo Molnar 的 TUX 补丁里。存档 `L-48-v2.4.3.3-zerocopy-import.txt`、`C-44-lkml-molnar-zerocopy-0009.txt`。
5. Linux Journal 那篇文章的期号：网页只标 1996-10-01，没有期号，不写期号。存档 `C-16-lj-cox-netbuf.txt`。

§8 三个入口，加上硬件中断和成批收包：

- 常见的说法：Mindcraft 测试之后才有 softnet。查到的：Ingo Molnar 1999-06-29 的邮件已说 2.3.9 的网络代码扩展得好；Kuznetsov 说 2.3.15 起网络已是多线程；softnet 补丁系列和软中断的重写在 1999 年 8 到 9 月；NAPI 论文作者写成“Mindcraft 之后补丁开始出现”。存档 `D-07-mingo-dual-eth-9906-1143.txt`、`D-09-lwn-readme-softnet.txt`、`D-37-napi-paper-intro.txt`。
- 常见的说法：ksoftirqd 是 Ingo Molnar 写的。查到的：Ingo 发现延迟问题，Andrea Arcangeli 写补丁，Linus 改细节后合入，David Miller 当时反对。存档 `D-45-lkml-molnar-softirq-bug-0532.txt`、`D-47-lkml-andrea-ksoftirqd-0724.txt`、`D-46-lkml-miller-vs-ksoftirqd-0710.txt`、`D-42-bk-ksoftirqd-commit.txt`。
- softnet 补丁说明里补丁名写作 `softnet-980823`，但同一条说明说用在 2.3.15（1999-08-25）上，`98` 应是 `99` 的笔误；正文没有用 1998。存档 `D-09-lwn-readme-softnet.txt`、`Y-05-kernelorg-dir-v23.txt`。
- Wilcox 2003 年的文章把 NAPI 作者之一写成 Thomas Olsson，论文题名页上是 Robert Olsson；正文用 Robert Olsson。存档 `D-57-wilcox-ill-do-it-later.txt`、`D-39-napi-paper-title.txt`。
- 1.0 里网络的下半部叫 `INET_BH`，2.0 起才叫 `NET_BH`。存档 `D-16-v10-netif-rx.txt`、`D-23-v20-netif-rx.txt`。
- 预算变量名 `bugdet` 从 2.3.43 起就是这样拼，不是转抄时的笔误。存档 `Y-37-v2343-dev-c-rxaction.txt`。

§9 一把锁和待办队列：

1. 常见的说法：`sock_owned_by_user()` 是最早的名字。查到的：0.98 叫 `sk->inuse`，1.3.65 叫 `sk->users`，2.1.30 叫 `sk->sock_readers`，2.5.42 才有这个宏(`E-29-git-owned-by-user-aio-2002.txt`)。
2. 常见的说法：自旋锁加占用标记一开始就是一个东西。查到的：2.3.4pre1 之前的占用标记(`inuse`、`users`、`sock_readers`)不带自旋锁，也不能睡眠等待；2.3.4pre1 起才有(`E-06-v234pre1-spinlock-lock.txt`、`E-05-v220-sock-readers.txt`)。
3. 常见的说法：待办里合并是 2018 到 2019 年加的。查到的：提交写于 2018-11-27，进内核是 5.0(2019-03-03)，不是 4.20(`E-22-git-tcp-add-backlog-coalesce-2018.txt`)。
4. 常见的说法：锁是 Alexey Kuznetsov 做的。查到的：提交没有署名，没有凭据。
5. 常见的说法：prequeue 是 Kuznetsov 加的。查到的：只有源码注释署名 `--ANK`，提交没有作者信息(`E-10-v2341pre2-prequeue-first.txt`)；文件头作者表里的 "A.N.Kuznetsov" 见 `Y-78-v1125-afinet-head.txt`、`Y-27-v12-tcp-c-head.txt`。
6. 提交日期：`linux-old` 里 "pre-2.3.4.." 那次提交写的日期是 1999-05-14，比 2.3.3 的发布(1999-05-17)还早，是导入时填的，不可信(`E-39-old-v234pre1-announce.txt`、`E-44-lkml-9905-linus-233-hiatus.txt`)。

§10 握手时排队的两个地方，和握到一半太多时改用 cookie：

- 常见的说法：半连接队列由 `tcp_max_syn_backlog` 决定。查到的：2.3.41 到 4.3（2000 到 2015 年）大体对，上限还要取 2 的幂；4.4 起上限只看 backlog；6.13 起比较改成"大于"，实际是 backlog 加 1。存档 `F-21-commit-remove-max-qlen-log.txt`、`F-22-commit-backlog-zero-fix.txt`、`F-19-v70-is-full-helpers.txt`。
- 常见的说法：Linux 2.2 起 backlog 只管握完了的队列。查到的：源码里新做法在 2.1.53（1997-09-04）就有，开关关着；2.1.93（1998-04-07）才默认打开；手册只写"2.2 起"。存档 `F-33-v2153-tcp-ipv4-new-listen.txt`、`F-35-v2193-tcp-ipv4-new-listen-default.txt`、`F-11-man2-listen.txt`。
- 常见的说法：SYN cookie 是 Linux 的作者之一 Andi Kleen 想出来的，或者说 Linux 的实现是 Eric Schenk 写的（Bernstein 网页的说法）。查到的：主意来自 Bernstein 和 Schenk，Kleen 的文件头自己写明基于他们的想法；Schenk 的是 1997 年 2 月给 2.0.29 的外部补丁，进主线的是 Kleen 的文件（2.1.44）。存档 `F-12-bernstein-syncookies.txt`、`F-13-bernstein-syncookies-archive.txt`、`F-38-v2144-syncookies-c.txt`。
- 常见的说法：BSD 的 3/2 放宽 Linux 也有。查到的：4.2BSD 和 4.3BSD 有，Linux 1.3.63 起的注释明说不要（2.0.21 里还在）。存档 `F-02-bsd42-uipc-socket2.txt`、`F-30-v2021-conn-request.txt`。Phrack 的表里写 Linux 1.2.x 的 backlog 是 10，1.2.10 的源码是 5，没有查出 10 的来历。
- 常见的说法：backlog 就是排队的连接数。查到的：BSD 里最多排 backlog 的 3/2 倍再多一点（backlog 为 5 时最多 8 个）；Linux 0.99 起两处合计不超过 backlog；2.2.0 起握完了的队列比较用"大于"，是 backlog 加 1，2007 年撤销的是别人改成"正好 backlog"的两处改动。存档 `F-02-bsd42-uipc-socket2.txt`、`F-30-v2021-conn-request.txt`、`F-36-v220-conn-request.txt`、`F-23-commit-n-plus-1-revert.txt`。
- Phrack 第 48 期：文中署 1996 年 7 月，网站目录页写发行日期 1996-01-09，两个日期对不上，没有查哪个对。存档 `F-14-phrack48-neptune.txt` 第 17 行、第 103 行。
- 容易想到的说法：Linux 2.0 才把两处合成一个计数。查到的：0.98 没有上限，listen 的 backlog 没被用到；0.99（1992-12-13）起就是一个计数管两处。存档 `F-90-v098-listen-conn-request.txt`、`F-91-v099-listen-backlog-counter.txt`。
- 2.0.21、1.2.10、1.3.2、1.3.17、1.3.63（压缩包日期 1996-02-14，见 `Y-48-kernelorg-dir-v13.txt` 第 317 行）、2.1.53、2.1.93、2.1.112、2.3.41 的日期是 kernel.org 目录页上压缩包的日期，这些日期没有存成存档；`Y-versions.tsv` 里没有这几版。

§11 重发的两条路，和超时前的试探性重发：

- 常见的说法：快速重传出自 Jacobson 1988 年的论文。查到的：论文只说快速重发是第七个算法，"在一份即将发表的 RFC 里描述"；"连续 3 到 4 个重复确认就重发"出现在他 1990-04-30 发给 end2end-interest 的邮件里，邮件里没有"fast recovery"这个词。存档 `G-02-jacobson-1988.txt` 第 72 行、`G-11-jacobson-ee-lbl-tcp-emails.txt` 第 779 到 782 行。
- 常见的说法：TLP 的论文作者是 Dukkipati 等。查到的：论文《Reducing Web Latency: the Virtue of Gentle Aggression》第一作者是 Tobias Flach；Linux 提交和 IETF 草案的第一作者是 Nandita Dukkipati。存档 `G-15-tlp-paper-2013.txt` 第 5 到 9 行、`G-47-git-tlp-2013.txt` 第 6 行。
- 常见的说法：Linux 的 200 毫秒最小重发时间是 Google 或 Eric Dumazet 定的。查到的：最早在 1.1.20 前后加进去，理由是 BSD 的延迟确认。存档 `G-27-v1123-rto-min-20.txt`。
- 常见的说法：放弃前重发 15 次约等于 15 分钟。查到的：7.0 文档写 924.6 秒；常量旁边的注释写"至少 90 分钟"；2.3.41 的注释写约 13 到 30 分钟。存档 `G-62-v70-ipsysctl-retries.txt` 第 23 行、`G-60-v70-tcp-h-consts.txt` 第 33 到 34 行、`G-41-v2341-tcp-h-consts.txt` 第 20 到 21 行。
- 常见的说法：FACK 被 RACK 取代后直接删了。查到的：4.11 先默认关，作者特意说保留实现当后备，4.15 才删。存档 `G-51-git-fack-disable-2017.txt` 第 39 到 40 行、`G-52-git-fack-retire-2017.txt`。
- 常见的说法：Linux 一开始就有选择确认。查到的：2.1.36 只会解析选项且默认关，2.1.91 才真用且默认开。存档 `G-44-v2136-sysctl-sack-zero.txt` 第 16 行、`G-42-v2191-sacktag.txt` 第 9 行、`G-43-v2191-sysctl-sack-default.txt` 第 10 行。
- 常见的说法：Linux 一开始照抄 BSD 的"第 3 个重复确认"。查到的：1.3.87 里门槛常量写 2，触发判断是计数等于常量加 1；2.1.8 才写成"第三个重复确认"。前半句是从代码看是这样，没有找到作者的说明。存档 `G-30-v1387-max-dup-acks.txt` 第 13 行、`G-29-v1387-dupack-code.txt` 第 19 行、`G-31-v218-fast-retrans.txt` 第 33 到 36 行。

§12 拥塞窗口怎么加怎么减，算法可以换：

- 常见的说法：Linux 的拥塞控制是 2.6 才有的。查到的：0.98 就有窗口，1.0 之前的 alpha 版（0.99.14x）就有 Jacobson 的慢启动；2.1.8（1996 年）里甚至有过 Vegas 开关。存档：`H-01-v098-sock-cong-init.txt`、`H-04-v099-14x-ack-slowstart.txt`、`H-69-v218-vegas-sysctl-default1.txt`。
- 常见的说法：BIC 在 2005 年成为 Linux 默认。查到的：RFC 8312 写 2005 年；源码（2.6.7 开关默认关，2.6.8 默认开）和 CUBIC 论文都写 2.6.8（2004 年）。正文按源码和论文写，并两边都提了。存档：`H-59-rfc8312-cubic.txt`、`H-55-cubic-paper-2008.txt`、`H-44-v267-sysctl-bic.txt`、`H-43-v268-sysctl-bic.txt`。
- 常见的说法：CUBIC 是 2.6.19 加进来的。查到的：2.6.16 就有 CUBIC 模块，2.6.19 才成为默认；2.6.18 的配置里默认还是 BIC。存档：`H-25-commit-cubic-v2.txt`、`H-36-v2618-kconfig-bic.txt`、`H-23-commit-cubic-default.txt`。
- 常见的说法：Linux 的起步窗口 10 是照 RFC 6928 改的。查到的：Linux 的提交是 2011-02-02，RFC 6928 是 2013-04，提交说明里只有标题。存档：`H-27-commit-iw10.txt`、`H-50-rfc6928-iw10.txt`。
- 2004 年 Vegas 的提交说明说是"2.3.x 内核 hack 的移植"，源码里 Vegas 最早出现在 2.1.8（2.2.0 和 2.4.0 预发行版里都没有）。存档：`H-35-commit-vegas-add.txt`、`H-69-v218-vegas-sysctl-default1.txt`。
- 2.4.0 起步窗口注释写 RFC1414，RFC 3390 的文件头写它取代的是 RFC 2414。存档：`H-14-v24pre-tcp-init-cwnd.txt`、`H-53-rfc3390-iw.txt`。
- BBR 的配置说明写需要 fq，tcp_bbr.c 注释和 4.13 提交写没有 fq 时退回内部 pacing。存档：`H-40-v70-kconfig-bbr.txt`、`H-47-v70-bbr-fq-note.txt`、`H-48-commit-internal-pacing.txt`。

§13 两个缓冲区：上限自己变大，下面压太多先不交：

- 常见的说法：接收缓冲区自动调是 2.6.7 加的。查到的：代码在 2.6.7 里，开关默认关，2.6.8 才默认开。这一条的版本归属是对着内核仓库的版本标签核的，没有存页面；2.6.7 压缩包日期 2004-06-16，默认打开的提交日期 2004-06-15，两者分不清。`tcp(7)` 手册页写"自 2.4.17/2.6.7 起默认开"，2.4.17 对不上。存档 `I-76-bk-commit-rcvbuf-grow.txt`、`I-77-bk-commit-rcvbuf-sysctl-off.txt`、`I-79-bk-commit-sysctl-defaults.txt`、`I-53-man-tcp7.txt`、`Y-07-kernelorg-dir-v26.txt`。
- 常见的说法：TSQ 的限额是 128 KB。查到的：只在 3.6 到 3.12 和 3.13 到 4.1 如此；之后 256K、1 MB、4 MB，3.12 一度是动态的。存档 `I-01-commit-tsq.txt`、`I-04-commit-double-tsq.txt`、`I-15-commit-tsq-paced-flows.txt`、`I-05-commit-tsq-4mb.txt`。
- 常见的说法：TSQ 在 3.5。查到的：提交日期 2012-07-11，在 3.6。一份 netfilter 工作坊幻灯片说在 3.5，只看到搜索摘要，没有存档，正文没有写。存档 `I-01-commit-tsq.txt`。
- 线索里说 6.5 前后 Eric Dumazet 用 `scaling_ratio` 换了 `tcp_adv_win_scale` 的算法。查到的：提交 2023-07-17，进 6.6，而且是整个可调项被删掉；正文只在笔记里用到，没有展开。存档 `I-68-commit-get-rid-adv-win-scale.txt`。
- 接收缓冲区默认值 87380 不是随便的数：为了让窗口换算出 65535。存档 `I-13-t7pre1-ip-sysctl-doc.txt`。
- 第三篇实验里的起步值 131072 是 4.20 才改成的，之前二十年是 87380。存档 `I-29-commit-rmem-128k.txt`。

§14 连接身上的那几个定时器：

- 常见的说法：BSD 用全机定时器，Linux 用每条连接各自的定时器。查到的：BSD 每条连接是 4 个计数器，由两个全机函数驱动；Linux 0.98 起每个连接记录自带定时器，但 2.1.8 到 4.1 之间也有全机共用的慢定时器（保活每 75 秒扫一遍，握手重发和 TIME_WAIT 清理由它们管）。存档：`J-01-bsd42-tcp-timer-c.txt`、`J-29-v098-timer-c.txt`、`J-33-v218-tcp-timer-c.txt`、`J-64-commit-no-central-synack-timer.txt`、`J-42-commit-tw-no-central-timer.txt`。
- 常见的说法：一条连接身上有六个定时器。查到的：7.0 里一条完整的连接身上是五个定时器对象（重发定时器一个对象分时当好几种用途），握到一半的记录和关闭后的小记录各自另带一个。存档：`J-17-v70-tcp-timer-c.txt`、`J-14-v70-inet-connection-sock-h.txt`、`J-20-v70-request-sock-h.txt`、`J-24-v70-inet-timewait-sock-c.txt`。
- 常见的说法：75 秒是保活间隔，从 BSD 来的。查到的：Linux 里 75 秒最早是 2.1.8 全机扫描一遍的周期，2.3.18pre1 才作为探测间隔；BSD Tahoe 的探测间隔也是 75 秒，但没有找到 Linux 作者说照搬。存档：`J-34-v218-tcp-h.txt`、`J-66-v2318pre1-keepalive-sysctl.txt`、`J-10-bsd43tahoe-tcp-timer-h.txt`。
- 常见的说法：Linux 保活默认两小时。查到的：2.1.8 到 2.3.6pre1 之间代码是 180 分钟，注释却写两小时。存档：`J-34-v218-tcp-h.txt`、`J-72-v236pre1-tcp-h-keepalive.txt`。
- 常见的说法：TIME_WAIT 是 2MSL，即 4 分钟。查到的：RFC 793 把 MSL 任意定为 2 分钟；Linux 从 0.98 起写 60 秒，7.0 里是固定常数，不是可调项。存档：`J-13-rfc793.txt`、`J-28-v098-tcp-h-timeouts.txt`、`J-15-v70-net-tcp-h-consts.txt`。
- 常见的说法：握手重发 5 次。查到的：客户端 0.98 是 30，0.99.10 是 5，1.3.0 是 10，2.3.41pre2 是 5，3.7 起 6，6.5 起再加 4 次间隔不变的重发；服务端从 2.3.41pre2 起 5。存档：`J-28-v098-tcp-h-timeouts.txt`、`J-30-v09910-tcp-h.txt`、`J-32-v130-tcp-h.txt`、`J-36-v2341pre2-tcp-h-consts.txt`、`J-57-commit-syn-retries-6.txt`、`J-73-commit-syn-linear-backoff.txt`。

§15 小包合并和延迟确认：

- 常见的说法：Nagle 算法和延迟确认碰在一起会导致 40 毫秒的延迟。查到的：RFC 896 和 4.3BSD 的延迟确认都和 40 毫秒无关；4.3BSD 是每 200 毫秒一次的全局定时器；40 毫秒是 Linux 的 `TCP_DELACK_MIN`，最早出现在 2.4.0-test12 的预发补丁（2000 年 11 月底到 12 月），之前下限是 2 个滴答（`HZ=100` 时 20 毫秒）；Nagle 本人帖子里说的是 200 毫秒。存档：`K-26-delack-constants-history.txt`、`K-23-v2341pre2-delack-nagle-code.txt`、`K-29-hn-9048947.txt`、`K-36-minshall-nagle-draft.txt`。
- 常见的说法：延迟确认是 Linux 为了省包做的。查到的：Linux 第一份 TCP（0.98）就有，默认打开；1.3.87 的注释直接抄 RFC 1122 的规则。存档：`K-05-v098-delayed-ack-code.txt`、`K-15-v1387-delayed-ack.txt`。
- 常见的说法：Nagle 里的"小包"是不到一个 MSS 的包。查到的：RFC 1122 说的是 "full-sized"；Linux 2.1.90 的 `tcp_snd_test` 里是不到半个 MSS，2.3.41pre2 以后是不满当前 MSS。存档：`K-17-v2190-snd-test-quickack.txt`、`K-23-v2341pre2-delack-nagle-code.txt`。
- 常见的说法：Linux 的 Nagle 就是 RFC 896 的那条规则。查到的：2.3.41pre2 起是 Minshall 的改版，只看最近发出的小包有没有确认；7.0 注释里直接写 "Minshall's variant"。存档：`K-23-v2341pre2-delack-nagle-code.txt`、`K-48-v70-nagle-autocork-code.txt`。
- 常见的说法：`TCP_NODELAY` 一直是关掉 Nagle。查到的：0.99.14n 里它是空操作，0.99.14t 才有真正的 `nonagle`。存档：`K-08-v09914n-nodelay-first.txt`、`K-07-v09914t-nagle-nodelay.txt`。
- 常见的说法：`TCP_QUICKACK` 设了就一直快确认。查到的：手册页和 Nagle 本人都说它不是永久的。存档：`K-37-man-tcp7.txt`、`K-31-hn-34179999.txt`。
- 常见的说法：4.18 加的是"确认压缩"。查到的：加的是 SACK 压缩（乱序时延后发 SACK），不是普通数据确认的压缩。正文里没有展开这一条。存档：`K-20-commit-sack-compression.txt`。
- 常见的说法：`TCP_CORK` 是 2.2 加的。查到的：代码是 2.1.127（1998-11-07，开发线）加的，手册页写 "since Linux 2.2" 指稳定线。存档：`K-09-v21127-tcp-cork.txt`、`K-37-man-tcp7.txt`。

§16 网卡一侧的合并和拆分，多核怎么分包：

- 常见的说法：GRO 和 LRO 都是 Herbert Xu 做的。查到的：通用 LRO 是 IBM 的 Jan-Bernd Themann（2007 年作者日期，2.6.24），Herbert Xu 做的是 GRO（2008，2.6.29），他 2009 年的演讲认为 LRO 有缺陷。存档：`L-06-lro-themann.txt`、`L-07-gro-herbert.txt`、`L-63-lwn-gro-guess.txt`。
- 常见的说法：TSO 是 Intel 做的。查到的：三个提交的作者是 Alexey Kuznetsov；Intel 的 Chris Leech 提供 e1000 部分和一个协议栈原型，Feldman 的公告把协议栈打通的功劳给 Kuznetsov。存档：`L-01-tso-core-2002.txt`、`L-51-feldman-tso-announce-2002.txt`。
- 常见的说法：Linux 基金会网站上有一页说明为什么不支持 TOE。查到的：Jeff Garzik 2006-04-19 建在 linux-net（OSDL）维基上，Linux Foundation 是后来搬过去的；2017 年快照页尾的 2016/07/19 是维基搬迁的编辑，不是内容修改时间；2006 年版措辞比 2017 年版软。存档：`L-80-ma-toe-info-msg11054.txt`、`L-29-osdl-toe-2006.txt`、`L-26-lf-toe-wiki-archive.txt`。
- 常见的说法：RPS 的数字是"9 万到 28.5 万"。查到的：那是第一封信（tg3，700 个实例）的；合入提交说明里是另一组（e1000e，500 个实例，10.8 万到 31.1 万），不能混着写。存档：`L-64-rps-first-post-2009-04.txt`、`L-08-rps-commit.txt`。
- 常见的说法：BIG TCP 是 5.19。查到的：IPv6 是 5.19，IPv4 是 6.3（Xin Long）。存档：`L-37-bigtcp-merge.txt`、`L-87-bigtcp-ipv4.txt`。

## 资料清单

按节列出用到的资料。每一行是：资料的名字、网址、保存下来的存档文件名、类别（一类是原始资料，二类是当时的报道，三类是后来的回顾，见 §2.1）。存档文件都在 `src/pages/` 里，每个文件第一行是原来的网址。

§3 开场：Linux 出现之前，规则已经定了：

- Cerf、Kahn，1974-05，A Protocol for Packet Network Intercommunication，https://www.cs.princeton.edu/courses/archive/fall06/cos561/papers/cerf74.pdf，`Z-11-cerf-kahn-1974.txt`，一类
- Cerf、Dalal、Sunshine，1974-12，RFC 675，https://www.rfc-editor.org/rfc/rfc675.txt，`Z-01-rfc675.txt`，一类
- Postel（编），1981-09，RFC 793，https://www.rfc-editor.org/rfc/rfc793.txt，`Z-02-rfc793.txt`，一类
- Clark，1982-07，RFC 813，https://www.rfc-editor.org/rfc/rfc813.txt，`Z-12-rfc813.txt`，一类
- Nagle，1984-01-06，RFC 896，https://www.rfc-editor.org/rfc/rfc896.txt，`Z-04-rfc896.txt`，一类
- Jacobson，1988，Congestion Avoidance and Control，https://ee.lbl.gov/papers/congavoid.pdf，`Z-10-jacobson-1988.txt`，一类
- Jacobson、Braden，1988-10，RFC 1072，https://www.rfc-editor.org/rfc/rfc1072.txt，`Z-20-rfc1072.txt`，一类
- linux-old 0.96a net/socket.c，1992，`Z-18-linux096a-socket-c.txt`，一类
- linux-old 0.98 net/tcp/tcp.c，1992，`Z-19-linux098-tcp-c.txt`，一类
- 其余只在正文或时间表里提到、没有引文的：`Z-03-rfc801.txt`、`Z-05-rfc1122.txt`、`Z-06-rfc1323.txt`、`Z-07-rfc7323.txt`、`Z-08-rfc9293.txt`、`Z-09-ien2.txt`、`Z-16-bsd42-tcp-h.txt`、`Z-17-linux001-filelist.txt`，均为一类

§4 这三十年是谁在写：

- kernel.org v1.2 目录页，https://cdn.kernel.org/pub/linux/kernel/v1.2/，`Y-02-kernelorg-dir-v12.txt`，一类
- kernel.org v2.0 目录页，https://cdn.kernel.org/pub/linux/kernel/v2.0/，`Y-03-kernelorg-dir-v20.txt`，一类
- kernel.org v2.2 目录页，https://cdn.kernel.org/pub/linux/kernel/v2.2/，`Y-04-kernelorg-dir-v22.txt`，一类
- kernel.org v2.3 目录页，https://cdn.kernel.org/pub/linux/kernel/v2.3/，`Y-05-kernelorg-dir-v23.txt`，一类
- kernel.org v2.4 目录页，https://cdn.kernel.org/pub/linux/kernel/v2.4/，`Y-06-kernelorg-dir-v24.txt`，一类
- NET3-4-HOWTO 第 4 章：网络开发史，https://www.iitk.ac.in/LDP/HOWTO/NET3-4-HOWTO-4.html，`Y-08-net3-howto-history.txt`，三类
- Linux Network Administrators Guide 1.4 节，https://www.iitk.ac.in/LDP/LDP/nag2/x1312.html，`Y-09-nag-linux-networking.txt`，三类
- Alan Cox 1999-08-15 linux-kernel 邮件，https://lkml.iu.edu/hypermail/linux/kernel/9908.2/0147.html，`Y-10-lkml-9908-bsd.txt`，一类
- Linus 1993 年 Meta 访谈(转载)，https://softpanorama.org/People/Torvalds/Interviews/linus1993.shtml，`Y-11-linus-meta-1993.txt`，一类
- Fred van Kempen 的 Linux Journal 访谈，https://www.linuxjournal.com/node/2772，`Y-12-lj-fred-van-kempen.txt`，一类
- NET-2-HOWTO(Slackware 3.2 副本)，https://mirror.cs.princeton.edu/pub/mirrors/slackware/slackware-3.2/docs/NET-2-HOWTO，`Y-14-net2-howto.txt`，二类
- 0.97.1 提交说明，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=11932f7c561bc8da6c46670226c69e7e1b557c47，`Y-15-old-0971.txt`，一类
- 0.98 提交说明，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=49a5ead6f581d947f74bb0acab00edd2184f84a6，`Y-17-old-098.txt`，一类
- 0.99.5 提交说明，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=04eebd907664635393e3b66251dca726e4a561cf，`Y-18-old-0995.txt`，一类
- 0.99.10 提交说明，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=54c93c05f69ea7c50db3febcb3097b73fe58ef97，`Y-19-old-09910.txt`，一类
- 0.99.13 提交说明，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=7f2bbbe9cd7b0d23de65b969940f53bfb2dcde48，`Y-20-old-09913.txt`，一类
- 0.99.14 提交说明，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=63af886f07b23c1bd9c69534b53faacf890b1f0a，`Y-21-old-09914.txt`，一类
- 0.99.15 提交说明，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=ff3128d85f30cc6005087fa372af9c8da4c668de，`Y-22-old-09915.txt`，一类
- Linus 的 1.0 发布帖(krsaborio.net 转载 Usenet)，https://www.krsaborio.net/linux/research/1994/0314.htm，`Y-24-linus-10-announce.txt`，一类
- 1.0 net/inet/tcp.c 文件头，https://cdn.kernel.org/pub/linux/kernel/v1.0/linux-1.0.tar.gz#net/inet/tcp.c，`Y-26-v10-tcp-c-head.txt`，一类
- 1.2.0 net/inet/tcp.c 文件头，https://cdn.kernel.org/pub/linux/kernel/v1.2/linux-1.2.0.tar.gz#net/inet/tcp.c，`Y-27-v12-tcp-c-head.txt`，一类
- 2.2.0 net/ipv4/tcp_input.c 文件头，https://cdn.kernel.org/pub/linux/kernel/v2.2/linux-2.2.0.tar.gz#net/ipv4/tcp_input.c，`Y-29-v22-tcp-input-head.txt`，一类
- 本地数的各版本网络文件行数，https://cdn.kernel.org/pub/linux/kernel/v1.0/linux-1.0.tar.gz#net，`Y-30-linecounts.txt`，一类
- 2.1.8 tcp_ipv4.c 文件头，https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.8.tar.gz#net/ipv4/tcp_ipv4.c，`Y-31-v218-tcp-ipv4-head.txt`，一类
- 2.1.8 tcp_ipv6.c 文件头，https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.8.tar.gz#net/ipv6/tcp_ipv6.c，`Y-33-v218-tcp-ipv6-head.txt`，一类
- 2.3.43 net/core/dev.c 文件头，https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.43.tar.gz#net/core/dev.c，`Y-35-v2343-dev-c-head.txt`，一类
- David Miller 2000-02-10 驱动接口说明邮件，https://lkml.iu.edu/hypermail/linux/kernel/0002.1/0408.html，`Y-39-miller-softnet-readme.txt`，一类
- Linus 的 2.6.0 发布邮件(LWN 转载)，https://lwn.net/Articles/63621/，`Y-40-lwn-linus-260-mail.txt`，一类
- Linus 的 2.4.0 邮件(LWN 转载)，http://lwn.net/2001/0111/a/lt-2.4.php3，`Y-42-lwn-linus-240.txt`，一类
- LWN 1999-01-28 周报，https://lwn.net/1999/0128/，`Y-43-lwn-19990128.txt`，二类
- LWN 2002-12 周报(2.4.20)，https://lwn.net/Articles/16836/，`Y-47-lwn-2420.txt`，二类
- kernel.org v1.3 目录页，https://cdn.kernel.org/pub/linux/kernel/v1.3/，`Y-48-kernelorg-dir-v13.txt`，一类
- kernel.org v2.1 目录页，https://cdn.kernel.org/pub/linux/kernel/v2.1/，`Y-49-kernelorg-dir-v21.txt`，一类
- 0.99.10 net/socket.c 文件头，https://cdn.kernel.org/pub/linux/kernel/Historic/v0.99/linux-0.99.10.tar.z#net/socket.c，`Y-50-v09910-socket-head.txt`，一类
- 0.99.10 net/inet/tcp.c 文件头，https://cdn.kernel.org/pub/linux/kernel/Historic/v0.99/linux-0.99.10.tar.z#net/inet/tcp.c，`Y-51-v09910-tcp-head.txt`，一类
- 2.0.0 到 2.6.12-rc2 的 MAINTAINERS 网络段，https://cdn.kernel.org/pub/linux/kernel/v2.4/linux-2.4.0.tar.gz#MAINTAINERS，`Y-52-maintainers-old.txt`，一类
- Dumazet 第一个提交，https://github.com/torvalds/linux/commit/f31f5f051269746179b01017fc5e3dcf6b37c67e，`Y-53-git-dumazet-first.txt`，一类
- Dumazet 第一个 google.com 提交，https://github.com/torvalds/linux/commit/4d846f02392a710f9604892ac3329e628e60a230，`Y-54-git-dumazet-google.txt`，一类
- Tom Herbert RPS 提交，https://github.com/torvalds/linux/commit/0a9627f2649a02bea165cfd529d7bcb625c2fcad，`Y-55-git-herbert-rps.txt`，一类
- Jerry Chu TCP_USER_TIMEOUT 提交，https://github.com/torvalds/linux/commit/dca43c75e7e545694a9dd6288553f55c53e2a3a3，`Y-57-git-chu-usertimeout.txt`，一类
- Yuchung Cheng 第一个提交，https://github.com/torvalds/linux/commit/b3de7559afbb7a8a35b4be975a6adf6c5e3cdca0，`Y-58-git-cheng-first.txt`，一类
- Neal Cardwell 第一个提交，https://github.com/torvalds/linux/commit/5628adf1a0ff39b9e76e1a8e1c94dadabfd46914，`Y-59-git-cardwell-first.txt`，一类
- Nandita Dukkipati 第一个提交，https://github.com/torvalds/linux/commit/b1afde60f2b9ee8444fba4e012dc99a3b28d224d，`Y-60-git-dukkipati-first.txt`，一类
- Nandita Dukkipati 初始接收窗口提交，https://github.com/torvalds/linux/commit/356f039822b8d802138f7121c80d2a9286976dbd，`Y-61-git-dukkipati-initrwnd.txt`，一类
- git 发布标签日期表(2.6.12 到 7.0)，https://github.com/torvalds/linux/tags，`Y-62-git-tag-dates.txt`，一类
- 0.99.13 net/inet/README(Alan Cox)，https://cdn.kernel.org/pub/linux/kernel/Historic/v0.99/linux-0.99.13.tar.gz#net/inet/README，`Y-65-v09913k-net-readme.txt`，一类
- 2.3.43 kernel/softirq.c 文件头，https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.43.tar.gz#kernel/softirq.c，`Y-68-v2343-softirq-head.txt`，一类
- 2.6.12 到 7.0 的 MAINTAINERS 网络段变化，https://github.com/torvalds/linux/blob/v7.0/MAINTAINERS，`Y-70-git-maintainers-net.txt`，一类
- net/ipv4/tcp*.c 提交按作者、合入人、年份统计，https://github.com/torvalds/linux/commits/master/net/ipv4，`Y-71-git-tcp-stats.txt`，一类
- 2.2.0、2.4.0 的 CREDITS 摘录，https://cdn.kernel.org/pub/linux/kernel/v2.2/linux-2.2.0.tar.gz#CREDITS，`Y-72-credits.txt`，一类
- 各版本启动打印的 NET 名字，https://cdn.kernel.org/pub/linux/kernel/v2.2/linux-2.2.0.tar.gz#net，`Y-74-printk-names.txt`，一类
- 2.1.44 syncookies.c 文件头，https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.44.tar.gz#net/ipv4/syncookies.c，`Y-75-v2144-syncookies-head.txt`，一类
- 2.1.90pre1 提交说明，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=2e2d67a0849d48e38da4ec9be8ec699fe10a17b3，`Y-76-old-pre90.txt`，一类
- 1.1.25 af_inet.c 文件头，https://cdn.kernel.org/pub/linux/kernel/v1.1/linux-1.1.25.tar.gz#net/inet/af_inet.c，`Y-78-v1125-afinet-head.txt`，一类
- 各文件和人名第一次出现的版本(本地统计)，https://cdn.kernel.org/pub/linux/kernel/v2.4/linux-2.4.0.tar.gz#net，`Y-79-first-appearances.txt`，一类
- 0.98 net/tcp/tcp.c 文件头，https://cdn.kernel.org/pub/linux/kernel/Historic/v0.98/linux-0.98.tar.gz#net/tcp/tcp.c，`Y-80-v098-tcp-head.txt`，一类

§5 socket 接口，和 fd 到连接记录中间的两个对象：

- Leffler、Fabry、Joy，无日期（DRAFT），A 4.2BSD Interprocess Communication Primer 引言，https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/doc/ipc/1.t，`A-02-bsd42-ipc-primer-intro.txt`，一类
- Leffler、Joy、Fabry，1983-07，4.2BSD Networking Implementation Notes 标题页，https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/doc/net/0.t，`A-04-bsd42-netimpl-title.txt`，一类
- 伯克利，1983，4.2BSD socketvar.h，https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/src/sys/h/socketvar.h，`A-09-bsd42-socketvar-h.txt`，一类
- 伯克利，1983，4.2BSD in_pcb.h，https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/src/sys/netinet/in_pcb.h，`A-10-bsd42-in-pcb-h.txt`，一类
- 伯克利，1983，4.2BSD tcp_usrreq.c，https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/src/sys/netinet/tcp_usrreq.c，`A-14-bsd42-tcp-usrreq-c.txt`，一类
- Linux 0.96a net/kern_sock.h，https://cdn.kernel.org/pub/linux/kernel/Historic/old-versions/linux-0.96a.tar.gz#net/kern_sock.h，`A-15-v096a-kern-sock-h.txt`，一类
- Linux 0.96a net/socket.c，https://cdn.kernel.org/pub/linux/kernel/Historic/old-versions/linux-0.96a.tar.gz#net/socket.c，`A-16-v096a-socket-c.txt`，一类
- Ross Biro，1992-09-29，Linux 0.98 net/tcp/sock.h，https://cdn.kernel.org/pub/linux/kernel/Historic/v0.98/linux-0.98.tar.gz#net/tcp/sock.h，`A-18-v098-tcp-sock-h.txt`，一类
- Ross Biro，1992-09-29，Linux 0.98 net/tcp/sock.c，https://cdn.kernel.org/pub/linux/kernel/Historic/v0.98/linux-0.98.tar.gz#net/tcp/sock.c，`A-19-v098-tcp-sock-c.txt`，一类
- 0.99.13k net/inet/sock.h，历史提交 Import 0.99.13k，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=1378a434dd1f719f5100aa6c5f923fbc085c680b，`A-20-v09913k-sk-socket-backptr.txt`，一类
- Linux 1.0 net.h 和 socket.c，https://cdn.kernel.org/pub/linux/kernel/v1.0/linux-1.0.tar.gz#include/linux/net.h+net/socket.c，`A-21-v10-net-h-socket-c.txt`，一类
- Linux 1.1.81 net.h、fs.h、socket.c，https://cdn.kernel.org/pub/linux/kernel/v1.1/linux-1.1.81.tar.gz#include/linux/net.h+include/linux/fs.h+net/socket.c，`A-22-v1181-socket-in-inode.txt`，一类
- Linux 1.1.80 net/socket.c，https://cdn.kernel.org/pub/linux/kernel/v1.1/linux-1.1.80.tar.gz#net/socket.c，`A-23-v1180-socket-c-kmalloc-pool.txt`，一类
- Linux 2.0 net.h、sock.h、socket.c，https://cdn.kernel.org/pub/linux/kernel/v2.0/linux-2.0.tar.gz#include/linux/net.h+include/net/sock.h+net/socket.c，`A-24-v20-socket-sock-structs.txt`，一类
- Linux 2.2.0 net.h、sock.h、socket.c，https://cdn.kernel.org/pub/linux/kernel/v2.2/linux-2.2.0.tar.gz#include/linux/net.h+include/net/sock.h+net/socket.c，`A-25-v22-socket-sock-structs.txt`，一类
- Linux 2.2.0 af_inet.c 和 core/sock.c，https://cdn.kernel.org/pub/linux/kernel/v2.2/linux-2.2.0.tar.gz#net/ipv4/af_inet.c+net/core/sock.c，`A-26-v22-sock-init-data.txt`，一类
- 2.3.15pre3 net/socket.c，历史提交 Import 2.3.15pre3，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=bcbdb6214148476cb4940f249dec91ed842b5758，`A-27-v23-15pre3-sock-map-fd.txt`，一类
- 2.4.0-test3pre3 net/socket.c，历史提交 Import 2.4.0-test3pre3，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=f2f05bd04ada6b887f388505b758c9fef73caa72，`A-28-v24-test3pre3-sockfs.txt`，一类
- 2.1.8 include/net/sock.h（分层草图），https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.8.tar.gz#include/net/sock.h，`A-30-v218-sock-layer-plan.txt`，一类
- Linux 2.4.0 net.h、sock.h、fs.h、socket.c，https://cdn.kernel.org/pub/linux/kernel/v2.4/linux-2.4.0.tar.gz#include/linux/net.h+include/net/sock.h+include/linux/fs.h+net/socket.c，`A-31-v24-socket-sock-structs.txt`，一类
- Linux 2.6.0 net.h、sock.h、tcp.h、socket.c，2003-12-17，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=67e9bb60cdf60c3ead23020c96090e722895f47a，`A-32-bk-v260-socket-sock-structs.txt`，一类
- Alexander Viro，2002-02-05，[PATCH] (1/2) inode trimming，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=628561a60392ef1e0887fa1b2157004490497126，`A-33-bk-viro-socket-i-killed.txt`，一类
- David S. Miller，2002-02-10，拆 struct sock 的提交，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=e210f5c42ee46545f3b34076bc4e5f9af1f9589a，`A-34-bk-split-sock-2002.txt`，一类
- Arnaldo Carvalho de Melo，2003-06-04，create struct sock_common，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=63413da5d31d99ba8d89cf9d9ff997f93b49443d，`A-35-bk-sock-common.txt`，一类
- Arnaldo Carvalho de Melo，2004-09-13，generalise per protocol slab cache handling，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=c531454e26c39d77c721ee59d04bbe1dc0cca119，`A-36-bk-slab-per-proto.txt`，一类
- Arnaldo Carvalho de Melo，2004-12-27，move inet_sock into inet_opt and rename it to inet_sock，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=018b2fb54b77b14ed667844fded529f371de7f81，`A-37-bk-inet-sock.txt`，一类
- Arnaldo Carvalho de Melo，2004-12-28，merge tcp_sock with tcp_opt，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=ef4a8922c78eecaad68d507d084de81c82db1d2b，`A-38-bk-tcp-sock-merge.txt`，一类
- Arnaldo Carvalho de Melo，2005-08-09，Introduce inet_connection_sock，https://github.com/torvalds/linux/commit/463c84b97f24010a67cd871746d6a7e4c925a5f9，`A-39-git-inet-connection-sock.txt`，一类
- Arnaldo Carvalho de Melo，2005-08，DCCP 初版提交，https://github.com/torvalds/linux/commit/7c657876b63cb1d8a2ec06f8fc6c37bb8412e66c，`A-40-git-dccp-initial.txt`，一类
- Linux 7.0 net.h 和 net/socket.c，2026-04-12，https://github.com/torvalds/linux/blob/v7.0/include/linux/net.h+net/socket.c，`A-41-v70-net-socket-c.txt`，一类
- Linux 7.0 inet_sock.h、inet_connection_sock.h、tcp.h，https://github.com/torvalds/linux/blob/v7.0/include/net/inet_sock.h+include/net/inet_connection_sock.h+include/linux/tcp.h，`A-43-v70-sock-nesting.txt`，一类
- linux-old 命令输出：名字最早出现的版本、各架构 unistd，https://cdn.kernel.org/pub/linux/kernel/v2.4/linux-2.4.0.tar.gz#，`A-44-old-first-appearances.txt`，一类（命令输出）
- Alan Cox，1997-05-12，Re: What do you think of STREAMS?，https://lkml.iu.edu/hypermail/linux/kernel/9705.1/0426.html，`A-47-lkml-9705-streams-0426.txt`，一类
- Alan Cox，1996-06-20，Re: 2.2.0 wishlist，https://lkml.rescloud.iu.edu/9606.2/0309.html，`A-51-lkml-9606-wishlist-0309.txt`，一类（Jacobson 的话是转引，二手）
- Alan Cox，1998-06-29，Streams and Linux，https://lkml.indiana.edu/hypermail/linux/kernel/9806.3/0997.html，`A-52-lkml-9806-streams-and-linux.txt`，一类
- Andy Lutomirski，2015-07-14，x86/entry/syscalls: Wire up 32-bit direct socket calls，https://github.com/torvalds/linux/commit/9dea5dc921b5f4045a18c63eb92e84dc274d17eb，`A-53-git-x86-32-direct-socket.txt`，一类
- 版本日期查 `Y-versions.tsv`，其中 2.1.15、2.1.22 的发布日期来自 `Y-49-kernelorg-dir-v21.txt`（kernel.org 目录页压缩包日期）

§6 包怎么找到连接记录：

- Ross Biro，1992-09-29，Linux 0.98 `net/tcp/sock.c`，https://cdn.kernel.org/pub/linux/kernel/Historic/old-versions/#linux-0.98:net/tcp/sock.c，`B-01-v098-get-sock.txt`，一类
- Linux 1.0 `net/inet/sock.c`，1994-03-14，https://cdn.kernel.org/pub/linux/kernel/v1.0/linux-1.0.tar.gz，`B-02-v10-get-sock.txt`，一类
- Linux 2.0 `net/ipv4/af_inet.c`，1996-06-09，https://cdn.kernel.org/pub/linux/kernel/v2.0/linux-2.0.tar.gz，`B-03-v20-get-sock.txt`，一类
- Alan Cox，Linux 1.3.0 `net/ipv4/tcp.c`，1995-06-12，https://cdn.kernel.org/pub/linux/kernel/v1.3/linux-1.3.0.tar.gz#net/ipv4/tcp.c，`B-04-v130-last-hit-cache.txt`，一类
- David S. Miller，Linux 2.1.28 `net/ipv4/tcp_ipv4.c`，1997-03-03，https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.28.tar.gz#net/ipv4/tcp_ipv4.c，`B-05-v2128-tcp-hash.txt`，一类
- Linux 2.1.90pre1，1998-03，`net/ipv4/tcp_ipv4.c`，`B-06-v2190pre-rhash-cache.txt`，一类
- Linux 2.2.0，1999-01-25，`include/net/tcp.h`，`B-07-v22-tcp-lookup.txt`，一类
- Linus Torvalds，pre-2.3.4，1999 年 5 到 6 月，提交说明，`B-08-v234-dynamic-ehash.txt`，一类
- Linux 2.3.15pre3，1999-08，`include/net/tcp.h`，`B-09-v2315pre-bucket-lock.txt`，一类
- Linux 2.4.0，2001-01-04，`net/ipv4/tcp_ipv4.c`、`net/ipv4/tcp.c`，`B-10-v24-tcp-lookup.txt`，一类
- Linux v7.0，2026-04-12，`net/ipv4/inet_hashtables.c`、`include/net/inet_hashtables.h`、`net/ipv4/tcp.c`，https://github.com/torvalds/linux，`B-12-v70-inet-hashtables-c.txt`、`B-13-v70-inet-hashtables-h.txt`、`B-14-v70-tcp-init-early-demux.txt`，一类
- David S. Miller，2007-03-23，"[INET]: Use jhash + random secret for ehash."，https://github.com/torvalds/linux/commit/b3da2cf37c5c6e47698957a25ab43a7223dbb90f，`B-15-git-ehash-hash-function.txt`，一类
- Eric Dumazet，2005 到 2007，已建立表布局和锁的几个提交，https://github.com/torvalds/linux/commit/81c3d5470ecc，`B-16-git-ehash-layout-locks.txt`，一类
- Eric Dumazet，2008-10-29 到 11-23，RCU 的几个提交，https://github.com/torvalds/linux/commit/3ab5aee7fe840b5b1b35a8d1ac11c3de5281e611，`B-17-git-rcu-lookup.txt`，一类
- David S. Miller、Alexander Duyck，2012-06，early demux，https://github.com/torvalds/linux/commit/41063e9dd119，`B-18-git-early-demux.txt`，一类
- Tom Herbert，2013-01-22，"soreuseport: TCP/IPv4 implementation"，https://github.com/torvalds/linux/commit/da5e36308d9f，`B-19-git-soreuseport.txt`，一类
- Eric Dumazet，2015-10-02，"tcp/dccp: install syn_recv requests into ehash table"，https://github.com/torvalds/linux/commit/c3fc7ac9a0b978ee8538058743d21feef25f7b33，`B-20-git-lockless-listener.txt`，一类
- Martin KaFai Lau，2017-12-01 与 2022-05-11，监听表第二张和旧表退役，https://github.com/torvalds/linux/commit/61b7c691c7317529375f90f0a81a331990b1ec1b，`B-21-git-lhash2.txt`，一类
- Kuniyuki Iwashima，2022-09-07，"tcp: Introduce optional per-netns ehash."，https://github.com/torvalds/linux/commit/d1e5e6408b30，`B-23-git-per-netns-ehash.txt`，一类
- David S. Miller、Kenneth W. Chen 等，2003 到 2004，linux-bk 的提交，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git，`B-24-bk-2003-2005-hash-commits.txt`，一类
- 4.3BSD-Tahoe `sys/netinet/in_pcb.c`，1988，`B-25-bsd43tahoe-in-pcblookup.txt`，一类
- 4.3BSD-Reno `sys/netinet/tcp_input.c`，1990，`B-26-bsd43reno-tcp-last-inpcb.txt`，一类
- Paul E. McKenney、Ken F. Dove，1992 年春，"Efficient Demultiplexing of Incoming TCP Packets"，https://www.usenix.org/legacy/publications/compsystems/1992/spr_mckenney.pdf，`B-27-mckenney-dove-1992.txt`，一类
- Tom Herbert，2010-04-18，RFC 邮件，`B-30-netdev-2010-soreuseport-rfc.txt`；2010-06-25，`B-31-lkml-1006-reuseport.txt`，一类
- David S. Miller，1997-03-03，"Socket hashing patches, 5th and final installment"，https://lkml.iu.edu/hypermail/linux/kernel/9703.0/0068.html，`B-33-lkml-9703-sockhash-5th.txt`，一类
- Jason A. Donenfeld 等，2017，SipHash 的用处和命名空间盐，`B-37-git-siphash-and-netns-salt.txt`，一类

§7 包的容器：

- Linux 0.98 源码，1992-09-29，net/tcp/sock.h，https://cdn.kernel.org/pub/linux/kernel/Historic/linux-0.98.tar.gz#net/tcp/sock.h，`C-01-v098-skb-struct.txt`，一类
- Linux 0.98 源码，1992-09-29，net/tcp/dev.c，https://cdn.kernel.org/pub/linux/kernel/Historic/linux-0.98.tar.gz#net/tcp/dev.c，`C-02-v098-dev-alloc.txt`，一类
- Linux 1.0 源码，1994-03-14，net/inet/skbuff.h，https://cdn.kernel.org/pub/linux/kernel/v1.0/linux-1.0.tar.gz#net/inet/skbuff.h，`C-03-v10-skbuff-h.txt`，一类
- Linux 1.1.20 源码，1994 年中，net/inet/README，https://cdn.kernel.org/pub/linux/kernel/v1.1/linux-1.1.20.tar.gz#net/inet/README，`C-04-v1120-net-readme.txt`，一类
- Linux 1.3.6 源码，1995-06-30，include/linux/skbuff.h，https://cdn.kernel.org/pub/linux/kernel/v1.3/linux-1.3.6.tar.gz#include/linux/skbuff.h，`C-06-v136-skbuff-h.txt`，一类
- Linux 1.3.6 源码，1995-06-30，net/core/skbuff.c，https://cdn.kernel.org/pub/linux/kernel/v1.3/linux-1.3.6.tar.gz#net/core/skbuff.c，`C-07-v136-skbuff-c.txt`，一类
- Linux 2.0.0 源码，1996-06-09，include/linux/skbuff.h，https://cdn.kernel.org/pub/linux/kernel/v2.0/linux-2.0.tar.gz#include/linux/skbuff.h，`C-08-v200-skbuff-h.txt`，一类
- Linux 2.0.0 源码，1996-06-09，net/core/skbuff.c，https://cdn.kernel.org/pub/linux/kernel/v2.0/linux-2.0.tar.gz#net/core/skbuff.c，`C-29-v200-alloc-skb.txt`，一类
- Linux 2.1.15 源码，include/linux/skbuff.h，`C-09-v2115-skbuff-h.txt`，一类
- Linux 2.2.0 源码，1999-01-25，include/linux/skbuff.h，`C-11-v220-skbuff-h.txt`，一类
- Linux 2.2.0 源码，1999-01-25，include/net/tcp.h，https://cdn.kernel.org/pub/linux/kernel/v2.2/linux-2.2.0.tar.gz#include/net/tcp.h，`C-14-v220-tcp-skb-cb.txt`，一类
- Linux 2.2.0 源码，1999-01-25，net/core/skbuff.c，https://cdn.kernel.org/pub/linux/kernel/v2.2/linux-2.2.0.tar.gz#net/core/skbuff.c，`C-21-v220-skbuff-c-head.txt`、`C-42-v220-alloc-skb.txt`，一类
- 各名字最早出现的版本，本地版本历史查询的输出，`C-17-first-appearance.txt`，一类（工具输出）
- Linux 2.4.4-pre3（BK 导入点 v2.4.3.3），Makefile，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/tree/Makefile?id=1a0153507ffae9cf3350e76c12d441788c0191e1，`C-15-v244pre3-makefile.txt`，一类
- Linux 2.4.4-pre3，include/linux/skbuff.h，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/tree/include/linux/skbuff.h?id=1a0153507ffae9cf3350e76c12d441788c0191e1，`C-41-v244pre3-skbuff-h.txt`，一类
- Linus Torvalds，BK 导入 v2.4.3.2 到 v2.4.3.3 的提交说明，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=1a0153507ffae9cf3350e76c12d441788c0191e1，`L-48-v2.4.3.3-zerocopy-import.txt`，一类
- Alan Cox，Network Buffers and Memory Management，Linux Journal，1996-10-01（网页标注日期），https://www.linuxjournal.com/article/1312，`C-16-lj-cox-netbuf.txt`，一类
- David S. Miller，How SKBs work（数据区一页），无日期，http://vger.kernel.org/~davem/skb_data.html，`C-19-davem-skb-data.txt`，一类
- David S. Miller，How SKBs work（第一页，web.archive.org 2005-11-03 快照），http://web.archive.org/web/20051103030731/http://vger.kernel.org:80/~davem/skb.html，`C-18-davem-skb-wayback.txt`，一类
- Ingo Molnar，zero-copy TCP，2000-09-02，https://lkml.iu.edu/hypermail/linux/kernel/0009.0/0210.html，`C-44-lkml-molnar-zerocopy-0009.txt`，一类
- David S. Miller，[PLEASE-TESTME] Zerocopy networking patch, 2.4.0-1，2001-01-07，https://lkml.iu.edu/hypermail/linux/kernel/0101.0/1510.html，`C-43-lkml-miller-zerocopy-0101.txt`，一类
- David S. Miller，[UPDATE] Zerocopy against 2.4.3-pre4，2001-03-15（LWN 转载），https://static.lwn.net/2001/0322/a/zerocopy.php3，`C-45-lwn-zerocopy-2001.txt`，二类
- Alexey Kuznetsov 等，2002-08-28，skbuff.h 里加 tso_size / tso_segs，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/tree/include/linux/skbuff.h?id=fe4f70cf71ee3797a5ff723e9ffc29d9cfb15585，`L-41-skbuff-tso-size-2002.txt`，一类
- David S. Miller，[NET]: Decrease skb->cb[] to 40 bytes，2004-07-29，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=39e8d3e10cb1f0fb9402f60fe41fc0e34ab11353，`C-24-bk-cb40-2004.txt`，一类
- Harald Welte，[NETFILTER]: reduce netfilter sk_buff enlargement，2005-08-09，https://github.com/torvalds/linux/commit/6869c4d8e066e21623c812c448a05f1ed931c9c6，`C-27-git-netfilter-shrink-2005.txt`，一类
- Patrick McHardy，[NET]: Store skb->timestamp as offset to a base timestamp，2005-08-14，https://github.com/torvalds/linux/commit/a61bbcf28a8cb0ba56f8193d512f7222e711a294，`C-28-git-timestamp-shrink-2005.txt`，一类
- David S. Miller，[NET]: Implement SKB fast cloning，2005-08-17，https://github.com/torvalds/linux/commit/d179cd12928443f3ec29cfbc3567439644bd0afc，`C-26-git-fclone-2005.txt`，一类
- Patrick McHardy，[NETFILTER]: Fix xfrm lookup in ip_route_me_harder/ip6_route_me_harder，2006-01-06，https://github.com/torvalds/linux/commit/3e3850e989c5d2eb1aab6f0fd9257759f0f4cbc6，`C-25-git-cb48-2006.txt`，一类
- Arnaldo Carvalho de Melo，[SK_BUFF]: Use offsets for skb->{mac,network,transport}_header on 64bit architectures，2007-04-10，https://github.com/torvalds/linux/commit/2e07fa9cd3bac1e28cfe3131ed86b053afb02fc9，`C-31-git-sk-buff-offsets-2007.txt`，一类
- Arnaldo Carvalho de Melo，[SK_BUFF]: Convert skb->tail to sk_buff_data_t，2007-04-19，https://github.com/torvalds/linux/commit/27a884dc3cb63b93c2b3b643f5b31eed5f8a4d26，`C-32-git-tail-offset-2007.txt`，一类
- Simon Horman，net: Use 16bits for *_headers fields of struct skbuff，2013-05-23，https://github.com/torvalds/linux/commit/1a37e412a0225fcba5587f24c0dfc7636efc8b69，`C-35-git-inner-headers-16bit-2013.txt`，一类
- Linux 7.0 源码，2026-04-12，include/linux/skbuff.h，https://github.com/torvalds/linux/blob/v7.0/include/linux/skbuff.h，`C-38-v70-skbuff-h-sk-buff.txt`，一类
- Linux 7.0 源码，2026-04-12，include/net/tcp.h，https://github.com/torvalds/linux/blob/v7.0/include/net/tcp.h，`C-40-v70-tcp-skb-cb.txt`，一类
- 4.2BSD 源码 sys/h/mbuf.h，1983-07-29，https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/src/sys/h/mbuf.h，`C-22-bsd42-mbuf-h.txt`，一类
- 4.3BSD 源码 sys/h/mbuf.h，https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_3/usr/src/sys/h/mbuf.h，`C-23-bsd43-mbuf-h.txt`，一类
- 容器各版本大小的估算，用编译器按当时的结构定义算出，`C-20-size-calc.txt`，非资料（自算）
- Jonathan Corbet，Going big with TCP packets，LWN，2022-02-14，https://lwn.net/Articles/884104/，`L-62-lwn-bigtcp-2022.txt`，二类

§8 三个入口，加上硬件中断和成批收包：

- Mindcraft，Web and File Server Comparison（Windows NT Server 4.0 与 Red Hat Linux 5.2 升级到 2.2.2 内核），1999-04，https://www.krsaborio.net/linux-scalability/research/acrobat/990413.pdf，`D-01-mindcraft-report-pdf.txt`，一类（镜像）
- Ingo Molnar，Re: Dual Ethernet Slowness Causing Lousy Benchmarks?，1999-06-29，https://lkml.iu.edu/hypermail/linux/kernel/9906.3/1143.html，`D-07-mingo-dual-eth-9906-1143.txt`，一类
- Alexey Kuznetsov，README.softnet，约 1999-08 到 2000-02，https://lwn.net/2000/0217/a/README.softnet.html，`D-09-lwn-readme-softnet.txt`，一类（LWN 转载）
- Stephen Tweedie，Re: Lock granularity，2000-01-28，https://lwn.net/2000/0203/a/tweedie.html，`D-13-lwn-tweedie-scalability.txt`，一类（LWN 转载）
- Linux 0.98 `net/tcp/dev.c`，1992-09-29，https://cdn.kernel.org/pub/linux/kernel/Historic/linux-0.98.tar.gz#net/tcp/dev.c，`D-14-v098-dev-rint.txt`，一类
- Linux 0.98 `net/tcp/we.c`，同上，https://cdn.kernel.org/pub/linux/kernel/Historic/linux-0.98.tar.gz#net/tcp/we.c，`D-15-v098-we-interrupt.txt`，一类
- Linux 1.0 `net/inet/dev.c`（netif_rx），1994-03-14，https://cdn.kernel.org/pub/linux/kernel/v1.0/linux-1.0.tar.gz#net/inet/dev.c，`D-16-v10-netif-rx.txt`，一类
- Linux 1.0 `net/inet/dev.c`（inet_bh），同上，`D-17-v10-inet-bh.txt`，一类
- Linux 1.0 `kernel/sched.c`，https://cdn.kernel.org/pub/linux/kernel/v1.0/linux-1.0.tar.gz#kernel/sched.c，`D-21-v10-timer-bh.txt`，一类
- Linux 1.0 `net/inet/timer.c`，https://cdn.kernel.org/pub/linux/kernel/v1.0/linux-1.0.tar.gz#net/inet/timer.c，`D-22-v10-net-timer.txt`，一类
- Linux 2.0 `net/core/dev.c`（net_bh），1996-06-09，https://cdn.kernel.org/pub/linux/kernel/v2.0/linux-2.0.tar.gz#net/core/dev.c，`D-24-v20-net-bh.txt`，一类
- Linux 2.2.0 `net/core/dev.c`（net_bh），1999-01-25，https://cdn.kernel.org/pub/linux/kernel/v2.2/linux-2.2.0.tar.gz#net/core/dev.c，`D-27-v22-net-bh.txt`，一类
- Linux 2.2.0 `kernel/softirq.c`，https://cdn.kernel.org/pub/linux/kernel/v2.2/linux-2.2.0.tar.gz#kernel/softirq.c，`D-28-v22-softirq-c.txt`，一类
- Linux 1.0 `kernel/sys_call.S`，https://cdn.kernel.org/pub/linux/kernel/v1.0/linux-1.0.tar.gz#kernel/sys_call.S，`D-30-v10-ret-from-sys-call.txt`，一类
- Linux 2.4.0 `net/core/dev.c`（netif_rx），https://cdn.kernel.org/pub/linux/kernel/v2.4/linux-2.4.0.tar.gz#net/core/dev.c，`D-32-v240-netif-rx.txt`，一类
- Linux 2.4.0 `net/core/dev.c`（net_rx_action），同上，`D-34-v240-net-rx-action-b.txt`，一类
- Jamal Hadi Salim、Robert Olsson、Alexey Kuznetsov，Beyond Softnet，ALS 2001，https://www.usenix.org/legacy/publications/library/proceedings/als01/full_papers/jamal/jamal_html/napi2.html，`D-37-napi-paper-intro.txt`，一类（作者本人，对 1999 年事件的部分是回顾）
- Jeffrey C. Mogul、K. K. Ramakrishnan，Eliminating Receive Livelock in an Interrupt-driven Kernel，1996-01，https://static.usenix.org/publications/library/proceedings/sd96/full_papers/mogul.txt，`D-38-mogul-livelock-1996.txt`，一类
- Linux 1.1.73 `net/inet/dev.c`，https://cdn.kernel.org/pub/linux/kernel/v1.1/linux-1.1.73.tar.gz#net/inet/dev.c，`D-40-v1173-backlog-300.txt`，一类
- David S. Miller，NAPI 合入提交，2002-03-13，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=abb85ec3ab0ba0029a081cc9f5e1e92fd3137942，`D-41-bk-napi-commit.txt`，一类
- Linus Torvalds，v2.4.6.4 到 v2.4.6.5 提交，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=9582480a60d0be5ac47e3da2777ec828278abf7f，`D-42-bk-ksoftirqd-commit.txt`，一类
- Ingo Molnar，smptimers 提交，2002-09-28，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=dd140c87e84fe29e4edd40db91f6411b2c009cab，`D-43-bk-smptimers-commit.txt`，一类
- Matthew Wilcox，Run timers as softirqs，2002-11-16，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=4280435807b231e125f3bf97af66298e829925f2，`D-44-bk-timer-softirq-commit.txt`，一类
- Ingo Molnar，[patch] severe softirq handling performance bug，2001-05-26，https://lkml.iu.edu/hypermail/linux/kernel/0105.3/0532.html，`D-45-lkml-molnar-softirq-bug-0532.txt`，一类
- David S. Miller，同题回复，2001-05-27，https://lkml.iu.edu/hypermail/linux/kernel/0105.3/0710.html，`D-46-lkml-miller-vs-ksoftirqd-0710.txt`，一类
- Andrea Arcangeli，同题回复，2001-05-27，https://lkml.iu.edu/hypermail/linux/kernel/0105.3/0724.html，`D-47-lkml-andrea-ksoftirqd-0724.txt`，一类
- Alexey Kuznetsov，同题回复，2001-05-28，https://lkml.iu.edu/hypermail/linux/kernel/0105.3/0861.html，`D-48-lkml-kuznetsov-softirq-0861.txt`，一类
- Linux 2.6.12 `net/core/dev.c`，2005-06-17，https://github.com/torvalds/linux/blob/v2.6.12/net/core/dev.c，`D-49-v2612-dev-c-napi.txt`，一类
- Linux v7.0 `net/core/hotdata.c`，2026-04-12，https://github.com/torvalds/linux/blob/v7.0/net/core/hotdata.c，`D-51-v70-hotdata.txt`，一类
- Linux v7.0 `kernel/softirq.c`，https://github.com/torvalds/linux/blob/v7.0/kernel/softirq.c，`D-52-v70-softirq-c.txt`，一类
- Linux v7.0 `drivers/net/virtio_net.c`，https://github.com/torvalds/linux/blob/v7.0/drivers/net/virtio_net.c，`D-53-v70-virtio-irq.txt`，一类
- Eliezer Tamir，net: add low latency socket poll，2013-06-10，https://github.com/torvalds/linux/commit/060212928670593fb89243640bf05cf89560b023，`D-54-git-busy-poll-first.txt`，一类
- Wei Wang，net: implement threaded-able napi poll loop support，2021-02-08，https://github.com/torvalds/linux/commit/29863d41bb6e1d969c62fdb15b0961806942960e，`D-55-git-threaded-napi.txt`，一类
- Stephen Hemminger，[NET]: Separate two usages of netdev_max_backlog.，2005-06-23，https://github.com/torvalds/linux/commit/51b0bdedb8e784d0d969a6b77151911130812400，`D-56-git-netdev-budget.txt`，一类
- Matthew Wilcox，I'll Do It Later，2003，https://www.cs.columbia.edu/~nahum/w6998/papers/2003-wilcox-softirq.pdf，`D-57-wilcox-ill-do-it-later.txt`，三类（回顾，PDF 转文字）
- Linux 2.4.20 `net/core/dev.c`，2002-11-28，https://cdn.kernel.org/pub/linux/kernel/v2.4/linux-2.4.20.tar.gz#net/core/dev.c，`D-58-v2420-dev-c-napi.txt`，一类
- David S. Miller，Re: Van Jacobson's net channels and real-time，2006-04-20，https://lkml.iu.edu/hypermail/linux/kernel/0604.2/1153.html，`L-31-miller-vj-netchannels-2006.txt`，一类
- Alexey Kuznetsov，Re: Netchannles: first stage has been completed. Further ideas.，2006-07-18，https://marc.info/?l=linux-netdev&m=115326375702621&w=2，`L-33-marc-netchannels-115326375702621.txt`，一类
- kernel.org 2.3 目录页（2.3.15、2.3.43 的日期），https://cdn.kernel.org/pub/linux/kernel/v2.3/，`Y-05-kernelorg-dir-v23.txt`，一类
- kernel.org 2.4 目录页（2.4.6、2.4.7、2.4.20 的日期），https://cdn.kernel.org/pub/linux/kernel/v2.4/，`Y-06-kernelorg-dir-v24.txt`，一类
- Linux 0.98 发布提交，1992-09-29，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=49a5ead6f581d947f74bb0acab00edd2184f84a6，`Y-17-old-098.txt`，一类
- Linus Torvalds，1.0 发布帖，1994-03-14，https://www.krsaborio.net/linux/research/1994/0314.htm，`Y-24-linus-10-announce.txt`，一类
- Linux 2.3.43 `net/core/dev.c`（net_rx_action），2000-02-10，https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.43.tar.gz#net/core/dev.c，`Y-37-v2343-dev-c-rxaction.txt`，一类
- David S. Miller，New network driver interface changes, README，2000-02-10，https://lkml.iu.edu/hypermail/linux/kernel/0002.1/0408.html，`Y-39-miller-softnet-readme.txt`，一类
- Linux 2.3.43 `kernel/softirq.c`，https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.43.tar.gz#kernel/softirq.c，`Y-68-v2343-softirq-head.txt`，一类

§9 一把锁和待办队列：

- net-1 网络代码，1992-09-29，Linux 0.98 的 `net/tcp/tcp.c`，https://cdn.kernel.org/pub/linux/kernel/Historic/old-versions/#linux-0.98:net/tcp/tcp.c，`E-01-v098-inuse-backlog.txt`，一类
- Linux 1.0 的 `net/inet/tcp.c`，1994-03-14，https://cdn.kernel.org/pub/linux/kernel/v1.0/linux-1.0.tar.gz#net/inet/tcp.c，`E-02-v10-inuse-backlog.txt`，一类
- Linux 1.3.65，1996-02-17，`include/net/sock.h`，https://cdn.kernel.org/pub/linux/kernel/v1.3/linux-1.3.65.tar.gz#include/net/sock.h，`E-03-v1365-lock-sock.txt`，一类
- Linux 2.0.0，1996-06-09，`include/net/sock.h`，https://cdn.kernel.org/pub/linux/kernel/v2.0/linux-2.0.tar.gz#include/net/sock.h，`E-04-v200-users-backlog.txt`，一类
- Linux 2.2.0，1999-01-25，`include/net/sock.h`，https://cdn.kernel.org/pub/linux/kernel/v2.2/linux-2.2.0.tar.gz#include/net/sock.h，`E-05-v220-sock-readers.txt`，一类
- Linux 2.3.4pre1，1999 年 5 月 17 日到 6 月 1 日之间，`include/net/sock.h`，https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.4.tar.gz#include/net/sock.h，`E-06-v234pre1-spinlock-lock.txt`，一类
- Linus Torvalds，1999-05，提交说明 "pre-2.3.4.."，https://cdn.kernel.org/pub/linux/kernel/v2.3/testing/，`E-39-old-v234pre1-announce.txt`，一类
- Linus Torvalds，1999-05-17，2.3.3 的邮件(日期)，https://lkml.iu.edu/hypermail/linux/kernel/9905.2/0393.html，`E-44-lkml-9905-linus-233-hiatus.txt`，一类
- Linux 2.3.15pre3，1999-08-19 到 08-25 之间，`include/net/sock.h`，https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.15.tar.gz#include/net/sock.h，`E-45-v2315pre3-lock-split.txt`，一类
- Linux 2.3.41pre2，2000-01-21 到 01-28 之间，`include/net/tcp.h`，https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.41.tar.gz#include/net/tcp.h，`E-10-v2341pre2-prequeue-first.txt`，一类
- Linux 2.4.0，2001-01-04，`include/net/sock.h`，https://cdn.kernel.org/pub/linux/kernel/v2.4/linux-2.4.0.tar.gz#include/net/sock.h，`E-08-v240-socket-lock.txt`，一类
- Linux 2.4.0，2001-01-04，`include/net/tcp.h`(tcp_v4_rcv 三选一、tcp_prequeue)，https://cdn.kernel.org/pub/linux/kernel/v2.4/linux-2.4.0.tar.gz#include/net/tcp.h，`E-09-v240-prequeue-vj-comment.txt`，一类
- Linux 2.4.0，2001-01-04，`net/ipv4/tcp_timer.c`，https://cdn.kernel.org/pub/linux/kernel/v2.4/linux-2.4.0.tar.gz#net/ipv4/tcp_timer.c，`E-11-v240-timer-blocked.txt`，一类
- Benjamin LaHaise，2002-10-08，"[AIO]: First stage of AIO infrastructure for networking."，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=3525bea4ce3bcd70f8072bf67e6ac9f76e201c06，`E-29-git-owned-by-user-aio-2002.txt`，一类
- David S. Miller，2003-01-26，"[TCP]: Add tcp_low_latency sysctl."，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=3ae4c190021a0521a268a416a9e2e01d24dbe4f5，`E-12-bk-tcp-low-latency-2003.txt`，一类
- Zhu Yi，2010-03-04，"net: add limit for socket backlog"，https://github.com/torvalds/linux/commit/8eae939f1400326b06d0c9afe53d2a484a326871，`E-19-git-limit-backlog-2010.txt`，一类
- Linux 2.6.34，2010-05-16，`include/net/sock.h`，https://github.com/torvalds/linux/blob/v2.6.34/include/net/sock.h，`E-35-v2634-sk-add-backlog.txt`，一类
- Eric Dumazet，2010-04-27，"net: sk_add_backlog() take rmem_alloc into account"，https://github.com/torvalds/linux/commit/c377411f2494a931ff7facdbb3a6839b1266bcf6，`E-20-git-rmem-backlog-2010.txt`，一类
- Eric Dumazet，2012-04-22，"tcp: sk_add_backlog() is too agressive for TCP"，https://github.com/torvalds/linux/commit/da882c1f2ecadb0ed582628ec1585e36b137c0f0，`E-21-git-sk-add-backlog-too-aggressive-2012.txt`，一类
- Eric Dumazet，2012-07-11，"tcp: TCP Small Queues"，https://github.com/torvalds/linux/commit/46d3ceabd8d98ed0ad10f20c595ca784e34786c5，`E-24-git-tsq-release-cb-2012.txt`，一类
- Eric Dumazet，2012-07-20，"tcp: improve latencies of timer triggered events"，https://github.com/torvalds/linux/commit/6f458dfb409272082c9bfa412f77ff2fc21c626f，`E-25-git-timer-latency-release-cb-2012.txt`，一类
- Eric Dumazet，2016-04-27，"tcp: give prequeue mode some care"，https://github.com/torvalds/linux/commit/0cef6a4c34b56a9a6894f2dad2fad4be789990e1，`E-30-git-prequeue-care-2016.txt`，一类
- Eric Dumazet，2016-04-29，"tcp: make tcp_sendmsg() aware of socket backlog"，https://github.com/torvalds/linux/commit/d41a69f1d390fa3f2546498103cdcd78b30676ff，`E-28-git-sk-flush-backlog-tcp-sendmsg-2016.txt`，一类
- Eric Dumazet，2016-08-27，"tcp: add tcp_add_backlog()"，https://github.com/torvalds/linux/commit/c9c3321257e1b95be9b375f811fb250162af8d39，`E-34-git-add-tcp-add-backlog-2016.txt`，一类
- Florian Westphal，2017-07-30，"tcp: remove prequeue support"，https://github.com/torvalds/linux/commit/e7942d0633c47c791ece6afa038be9cf977226de，`E-23-git-remove-prequeue-2017.txt`，一类
- Florian Westphal，2017-07-30，"tcp: remove low_latency sysctl"，https://github.com/torvalds/linux/commit/b6690b14386698ce2c19309abad3f17656bdfaea，`E-32-git-remove-low-latency-sysctl-2017.txt`，一类
- Eric Dumazet，2018-11-27，"tcp: implement coalescing on backlog queue"，https://github.com/torvalds/linux/commit/4f693b55c3d2d2239b8a0094b518a1e533cf75d5，`E-22-git-tcp-add-backlog-coalesce-2018.txt`，一类
- Eric Dumazet，2023-09-11，"tcp: defer regular ACK while processing socket backlog"，https://github.com/torvalds/linux/commit/133c4c0d37175f510a10fa9bed51e223936073fc，`E-26-git-backlog-ack-defer-2023.txt`，一类
- Eric Dumazet，2023-09-11，"tcp: no longer release socket ownership in tcp_release_cb()"，https://github.com/torvalds/linux/commit/b49d252216e4f9e3030865b79d5ca16f050e4a19，`E-27-git-no-release-ownership-2023.txt`，一类
- Eric Dumazet，2024-04-23，"tcp: avoid premature drops in tcp_add_backlog()"，https://github.com/torvalds/linux/commit/ec00ed472bdb7d0af840da68c8c11bff9f4d9caa，`E-33-git-backlog-premature-drops-2024.txt`，一类
- Linux 7.0，2026-04-12，`include/net/sock.h`，https://github.com/torvalds/linux/blob/v7.0/include/net/sock.h，`E-15-v70-sock-h-lock-backlog.txt`，一类
- Linux 7.0，2026-04-12，`net/core/sock.c`，https://github.com/torvalds/linux/blob/v7.0/net/core/sock.c，`E-16-v70-sock-c-lock-release.txt`，一类
- Linux 7.0，2026-04-12，`net/ipv4/tcp_ipv4.c`，https://github.com/torvalds/linux/blob/v7.0/net/ipv4/tcp_ipv4.c，`E-17-v70-tcp-add-backlog.txt`，一类
- Linux 7.0，2026-04-12，`net/ipv4/tcp_output.c`，https://github.com/torvalds/linux/blob/v7.0/net/ipv4/tcp_output.c，`E-18-v70-tcp-release-cb.txt`，一类
- Linux 7.0，2026-04-12，`net/ipv4/tcp_input.c`、`net/ipv4/tcp.c`(各处推迟到放手时)，https://github.com/torvalds/linux/blob/v7.0/net/ipv4/tcp_input.c，`E-07-v70-defer-sites.txt`，一类
- Van Jacobson，1993-09-07，Re: query about TCP header on tcp-ip，https://web.archive.org/web/2015/ftp://ftp.ee.lbl.gov/email/vanj.93sep07.txt，`E-37-vj-1993-header-prediction-mail.txt`，一类
- Berkeley CSRG，4.3BSD，`netinet/tcp_usrreq.c`，https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_3/usr/src/sys/netinet/tcp_usrreq.c，`E-41-bsd43-tcp-usrreq-splnet.txt`，一类
- Linux 1.1.25，`net/inet/af_inet.c` 文件头，https://cdn.kernel.org/pub/linux/kernel/v1.1/linux-1.1.25.tar.gz#net/inet/af_inet.c，`Y-78-v1125-afinet-head.txt`，一类
- Linux 1.2.0，1995-03-07，`net/inet/tcp.c` 文件头，https://cdn.kernel.org/pub/linux/kernel/v1.2/linux-1.2.0.tar.gz#net/inet/tcp.c，`Y-27-v12-tcp-c-head.txt`，一类
- kernel.org 2.1 目录页(2.1.119pre1 的日期)，https://cdn.kernel.org/pub/linux/kernel/v2.1/，`E-43-kernelorg-dir-v21.txt`，二类

§10 握手时排队的两个地方，和握到一半太多时改用 cookie：

- Berkeley，1983，4.2BSD `uipc_socket2.c`，https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/src/sys/sys/uipc_socket2.c，`F-02-bsd42-uipc-socket2.txt`，一类
- Berkeley，1983，4.2BSD `socket.h`（常数 5），https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/src/sys/h/socket.h，`F-04-bsd42-socket-h.txt`，一类
- Berkeley，1986，4.3BSD `listen(2)` 手册，https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_3/usr/man/man2/listen.2，`F-10-bsd43-listen-man2.txt`，一类
- Linux 1.2.10、1.3.2、1.3.17 的 listen 片段，https://cdn.kernel.org/pub/linux/kernel/v1.2/linux-1.2.10.tar.gz#net/inet/af_inet.c，`F-34-v1210-v132-v1317-backlog.txt`，一类
- Linux 0.98，1992-09-29，listen 和处理握手第一个包的函数，https://github.com/mpe/linux-fullhistory/tree/49a5ead6f581d947f74bb0acab00edd2184f84a6/net/tcp，`F-90-v098-listen-conn-request.txt`，一类
- Linux 0.99，1992-12-13，listen、握手第一个包、accept 里的计数，https://github.com/mpe/linux-fullhistory/tree/fe6f294c8，`F-91-v099-listen-backlog-counter.txt`，一类
- Linux 1.1.70 和 1.3.63 的改动（backlog 截到 5 的注释；加上否掉 3/2 的两句），https://github.com/mpe/linux-fullhistory/commit/4336d397c5d1002f95136d325d42208b5e2cb380 和 https://github.com/mpe/linux-fullhistory/commit/02716d658c87a871c14a42e1c50e4d6511bd24b9，`F-92-v1170-v1363-backlog-diffs.txt`，一类
- Linux 2.0.21 握手第一个包的处理，https://cdn.kernel.org/pub/linux/kernel/v2.0/linux-2.0.21.tar.gz#net/ipv4/tcp_input.c，`F-30-v2021-conn-request.txt`，一类
- Linux 2.0.21 回第二个包的函数，https://cdn.kernel.org/pub/linux/kernel/v2.0/linux-2.0.21.tar.gz#net/ipv4/tcp_output.c，`F-31-v2021-send-synack.txt`，一类
- Linux 2.0.21 listen 和 `SOMAXCONN`，https://cdn.kernel.org/pub/linux/kernel/v2.0/linux-2.0.21.tar.gz#net/ipv4/af_inet.c，`F-32-v2021-inet-listen.txt`，一类
- daemon9，Phrack 第 48 期《Project Neptune》，http://phrack.org/issues/48/project-neptune.html，`F-14-phrack48-neptune.txt`，一类（目录页上的发行日期是三类）
- CERT，公告 CA-96.21（1997 年快照），https://web.archive.org/web/1997/http://www.cert.org/advisories/CA-96.21.tcp_syn_flooding.html，`F-15-cert-ca-96-21.txt`，一类
- Alexis Rosen，DIMACS 研讨会摘要，https://archive.dimacs.rutgers.edu/Workshops/Threats/Rosen.html，`F-16-rosen-panix-dimacs.txt`，一类（事后写）
- Michael Dillon，NANOG 邮件，1996-09-17，https://web.archive.org/web/2020/https://mailman.nanog.org/pipermail/nanog/1996-September/115628.html，`F-17-nanog-panix-0909.txt`，二类
- D. J. Bernstein，《SYN cookies》，https://cr.yp.to/syncookies.html，`F-12-bernstein-syncookies.txt`，一类（事后写）
- syncookies 邮件列表存档 1996-09 到 1999-02（Bernstein、Schenk、Kleen 的邮件），https://cr.yp.to/syncookies/archive，`F-13-bernstein-syncookies-archive.txt`，一类
- Andi Kleen，Linux 2.1.44 `syncookies.c`，https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.44.tar.gz#net/ipv4/syncookies.c，`F-38-v2144-syncookies-c.txt`，一类
- Andi Kleen，Linux 2.1.53 `tcp_ipv4.c`，https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.53.tar.gz#net/ipv4/tcp_ipv4.c，`F-33-v2153-tcp-ipv4-new-listen.txt`，一类
- Andi Kleen，Linux 2.1.93 `tcp_ipv4.c`，https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.93.tar.gz#net/ipv4/tcp_ipv4.c，`F-35-v2193-tcp-ipv4-new-listen-default.txt`，一类
- Linux 2.1.112 `tcp_ipv4.c`（2.1.112pre2），https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.112.tar.gz#net/ipv4/tcp_ipv4.c，`F-37-v21112pre2-max-syn-128.txt`，一类
- Linux 2.2.0 `tcp_ipv4.c`，https://cdn.kernel.org/pub/linux/kernel/v2.2/linux-2.2.0.tar.gz#net/ipv4/tcp_ipv4.c，`F-36-v220-conn-request.txt`，一类
- Linux 2.3.41 `tcp_ipv4.c`，https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.41.tar.gz#net/ipv4/tcp_ipv4.c，`F-39-v2341-conn-request.txt`，一类
- Linux 2.3.41 `tcp.c` 加提交 e994b7c901de（cookie 默认开），https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.41.tar.gz#net/ipv4/tcp.c，`F-40-v2341-listen-init-and-syncookie-default.txt`，一类
- Linux 2.3.41 `ip-sysctl.txt`，https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.41.tar.gz#Documentation/networking/ip-sysctl.txt，`F-41-v2341-ip-sysctl.txt`，一类
- Linux man-pages 项目，`listen(2)`，https://man7.org/linux/man-pages/man2/listen.2.html，`F-11-man2-listen.txt`，一类
- David S. Miller，提交 64a146513f8f，2007-03-06，https://github.com/torvalds/linux/commit/64a146513f8f12ba204b7bf5cb7e9505594ead42，`F-23-commit-n-plus-1-revert.txt`，一类
- Florian Westphal，提交 4dfc28170259，2008-04-10，https://github.com/torvalds/linux/commit/4dfc2817025965a2fc78a18c50f540736a6b5c24，`F-28-commit-syncookie-timestamps.txt`，一类
- Florian Westphal，提交 086293542b99，2013-09-20，https://github.com/torvalds/linux/commit/086293542b991fb88a2e41ae7b4f82ac65a20e1a，`F-29-commit-cookie-mss-four.txt`，一类
- Eric Dumazet，提交 ef547f2ac16b 和 079096f103fa，2015-10-02，https://github.com/torvalds/linux/commit/ef547f2ac16bd9d77a780a0e7c70857e69e8f23f，`F-21-commit-remove-max-qlen-log.txt`，一类
- Eric Dumazet，提交 5ea8ea2cb7f1，2016-10-26，https://github.com/torvalds/linux/commit/5ea8ea2cb7f1d0db15762c9b0bb9e7330425a071，`F-24-commit-drop-syn-accept-full.txt`，一类
- Eric Dumazet，提交 19f92a030ca6 和 623d0c2db020，2019-10-30，https://github.com/torvalds/linux/commit/19f92a030ca6d772ab44b22ee6a01378a8cb32d4，`F-25-commit-somaxconn-4096.txt`，一类
- Zhongqiu Duan，提交 3479c7549fb1，2025-01-02，https://github.com/torvalds/linux/commit/3479c7549fb1dfa7a1db4efb7347c7b8ef50de4b，`F-22-commit-backlog-zero-fix.txt`，一类
- Linux v7.0 的文档和默认值，https://github.com/torvalds/linux/blob/v7.0/Documentation/networking/ip-sysctl.rst，`F-20-v70-sysctl-defaults-docs.txt`，一类

§11 重发的两条路，和超时前的试探性重发：

- RFC 6298，计算 TCP 的重发定时器（2011），https://www.rfc-editor.org/rfc/rfc6298.txt，`G-01-rfc6298.txt`，一类
- Jacobson，Congestion Avoidance and Control（1988 年 11 月修订稿），http://ee.lbl.gov/papers/congavoid.pdf，`G-02-jacobson-1988.txt`，一类
- RFC 1122，主机要求，TCP 部分（1989），https://www.rfc-editor.org/rfc/rfc1122.txt，`G-03-rfc1122.txt`，一类
- RFC 2018，TCP 选择确认选项（1996），https://www.rfc-editor.org/rfc/rfc2018.txt，`G-05-rfc2018.txt`，一类
- RFC 793，TCP 规范（1981），https://www.rfc-editor.org/rfc/rfc793.txt，`G-10-rfc793.txt`，一类
- ee.lbl.gov 上 Jacobson 1990 年的几封邮件（Bob Braden 1994 年转发），含 1990-04-30 那封，https://ee.lbl.gov/tcp.html，`G-11-jacobson-ee-lbl-tcp-emails.txt`，一类
- Sarolahti、Kuznetsov，Congestion Control in Linux TCP（FREENIX 2002，两栏排版，引文只取单栏的行），https://www.usenix.org/legacy/publications/library/proceedings/usenix02/tech/freenix/full_papers/sarolahti/sarolahti.pdf，`G-13-sarolahti-kuznetsov-2002.txt`，一类
- Karn、Partridge，Improving Round-Trip Time Estimates in Reliable Transport Protocols（1987，CCR 1995 重刊），http://ccr.sigcomm.org/archive/1995/jan95/ccr-9501-partridge87.pdf，`G-14-karn-partridge-1987.txt`，一类
- 4.3BSD Tahoe 的 tcp_input.c，https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_3_Tahoe/usr/src/sys/netinet/tcp_input.c，`G-17-bsd43tahoe-tcp-input.txt`，一类
- David S. Miller 1998-03-29 的邮件 Re: SACK bug in 2.1.91，https://lkml.iu.edu/hypermail/linux/kernel/9803.3/0721.html，`G-20-lkml-9803-sack-bug.txt`，一类
- Linux 0.98 net/tcp/tcp.h 里的重发次数常量，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=49a5ead6f581d947f74bb0acab00edd2184f84a6，`G-21-v098-tcp-h-retr.txt`，一类
- Linux 0.99.1 net/tcp/tcp.h 里的重发次数常量，https://cdn.kernel.org/pub/linux/kernel/Historic/v0.99/linux-0.99.1.tar.Z#net/tcp/tcp.h，`G-23-v0991-tcp-h-retr.txt`，一类
- Linux 0.99.10 net/inet/tcp.h 头和重发次数常量，https://cdn.kernel.org/pub/linux/kernel/Historic/v0.99/linux-0.99.10.tar.z#net/inet/tcp.h，`G-24-v09910-tcp-h-retr.txt`，一类
- Linux 0.99.11 net/inet/tcp.c 里的往返时间估计，https://cdn.kernel.org/pub/linux/kernel/Historic/v0.99/linux-0.99.11.tar.gz#net/inet/tcp.c，`G-25-v09911-rtt-estimate.txt`，一类
- Linux 0.99.15 net/inet/ip.c 的 ip_retransmit 和退避注释，https://cdn.kernel.org/pub/linux/kernel/Historic/v0.99/linux-0.99.15.tar.gz#net/inet/ip.c，`G-26-v09915-ip-retransmit-backoff.txt`，一类
- Linux 1.1.23 net/inet/tcp.c 里 RTO 下限 20 节拍，https://cdn.kernel.org/pub/linux/kernel/v1.1/linux-1.1.23.tar.gz#net/inet/tcp.c，`G-27-v1123-rto-min-20.txt`，一类
- Linux 1.3.0 net/Changes 里的待做项（快速重发），https://cdn.kernel.org/pub/linux/kernel/v1.3/linux-1.3.0.tar.gz#net/Changes，`G-28-v130-changes-fast-retransmit.txt`，一类
- Linux 1.3.87 tcp_input.c 里的重复确认计数，https://cdn.kernel.org/pub/linux/kernel/v1.3/linux-1.3.87.tar.gz#net/ipv4/tcp_input.c，`G-29-v1387-dupack-code.txt`，一类
- Linux 2.1.8 tcp_input.c 里的 tcp_fast_retrans，https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.8.tar.gz#net/ipv4/tcp_input.c，`G-31-v218-fast-retrans.txt`，一类
- Linux 2.1.43 tcp_timer.c 里 tcp_retries 两个变量，https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.43.tar.gz#net/ipv4/tcp_timer.c，`G-32-v2143-retries-sysctl-vars.txt`，一类
- Linux 2.2.1 tcp_input.c 里的 RTT 估计和 tcp_bound_rto，https://cdn.kernel.org/pub/linux/kernel/v2.2/linux-2.2.1.tar.gz#net/ipv4/tcp_input.c，`G-34-v221-rto-bound-erics.txt`，一类
- Linux 2.4.0-test7pre1 的版本说明（提交说明），https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=1751896cd20cfd03ea9b507deb094f35b74e4c83，`G-35-test7pre1-commit-msg.txt`，一类
- Linux 2.4.0-test7 tcp_input.c 里的状态机注释，https://cdn.kernel.org/pub/linux/kernel/v2.4/old-test-kernels/linux-2.4.0-test7.tar.gz#net/ipv4/tcp_input.c，`G-37-test7-state-machine-comment.txt`，一类
- Linux 2.3.41 include/net/tcp.h 里的常量，https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.41.tar.gz#include/net/tcp.h，`G-41-v2341-tcp-h-consts.txt`，一类
- Linux 2.1.91 tcp_input.c 里的 tcp_sacktag_write_queue，https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.91.tar.gz#net/ipv4/tcp_input.c，`G-42-v2191-sacktag.txt`，一类
- Linux 2.1.91 tcp_input.c 里 sysctl_tcp_sack 默认值，https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.91.tar.gz#net/ipv4/tcp_input.c，`G-43-v2191-sysctl-sack-default.txt`，一类
- Linux 2.1.36 tcp_input.c 里 sysctl_tcp_sack 默认值，https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.36.tar.gz#net/ipv4/tcp_input.c，`G-44-v2136-sysctl-sack-zero.txt`，一类
- Sarolahti 的提交 [TCP]: Add F-RTO support（2002），https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=074d9880da564d09159d50649e870ac4dacf6d4f，`G-45-bk-frto-sarolahti-2002.txt`，一类
- Yuchung Cheng 的提交 tcp: early retransmit（2012），https://github.com/torvalds/linux/commit/eed530b6c67624db3f2cf477bac7c4d005d8f7ba，`G-46-git-early-retransmit-2012.txt`，一类
- Nandita Dukkipati 的提交 tcp: Tail loss probe (TLP)（2013），https://github.com/torvalds/linux/commit/6ba8a3b19e764b6a65e4030ab0999be50c291e6c，`G-47-git-tlp-2013.txt`，一类
- Yuchung Cheng 的提交 tcp: adjust tail loss probe timeout（2017），https://github.com/torvalds/linux/commit/bb4d991a28cc86a2dfbeefeff32911ca9f779c18，`G-48-git-tlp-timeout-2017.txt`，一类
- Yuchung Cheng 的提交 tcp: track the packet timings in RACK（2015），https://github.com/torvalds/linux/commit/659a8ad56f490279f0efee43a62ffa1ac914a4e0，`G-49-git-rack-part1-2015.txt`，一类
- Yuchung Cheng 的提交 tcp: use RACK to detect losses（2015），https://github.com/torvalds/linux/commit/4f41b1c58a32537542f14c1150099131613a5e8a，`G-50-git-rack-part2-2015.txt`，一类
- Yuchung Cheng 的提交 tcp: disable fack by default（2017），https://github.com/torvalds/linux/commit/94bdc9785a1136cef6a982b042719783978e8a26，`G-51-git-fack-disable-2017.txt`，一类
- Yuchung Cheng 的提交 tcp: retire FACK loss detection（2017），https://github.com/torvalds/linux/commit/713bafea92920103cd3d361657406cf04d0e22dd，`G-52-git-fack-retire-2017.txt`，一类
- Yuchung Cheng 的提交 tcp: remove early retransmit（2017），https://github.com/torvalds/linux/commit/bec41a11dd3dc8c54f766b4f494140ca92ba7c10，`G-53-git-er-remove-2017.txt`，一类
- Eric Dumazet 的提交 tcp: implement rb-tree based retransmit queue（2017），https://github.com/torvalds/linux/commit/75c119afe14f74b4dd967d75ed9f57ab6c0ef045，`G-54-git-rbtree-rtx-2017.txt`，一类
- Yuchung Cheng 的提交 tcp: implement RFC5682 F-RTO（2013），https://github.com/torvalds/linux/commit/e33099f96d99c391b3325caa9c44258de04aae86，`G-55-git-frto-rfc5682-2013.txt`，一类
- Jerry Chu 的提交 tcp: Add TCP_USER_TIMEOUT socket option（2010），https://github.com/torvalds/linux/commit/dca43c75e7e545694a9dd6288553f55c53e2a3a3，`G-56-git-tcp-user-timeout-2010.txt`，一类
- David S. Miller 的提交，最小 RTO 按路由可配（2007），https://github.com/torvalds/linux/commit/05bb1fad1cde025a864a90cfeb98dcbefe78a44a，`G-57-git-rto-min-route-2007.txt`，一类
- Kevin Yang 的提交 tcp: add sysctl_tcp_rto_min_us（2024），https://github.com/torvalds/linux/commit/f086edef71be7174a16c1ed67ac65a085cda28b1，`G-58-git-rto-min-us-sysctl-2024.txt`，一类
- Eric Dumazet 的提交 tcp: add tcp_rto_max_ms sysctl（2025），https://github.com/torvalds/linux/commit/1280c26228bd7eb14bdecd67dedbdd871f8fdda5，`G-59-git-rto-max-ms-sysctl-2025.txt`，一类
- Linux 7.0 include/net/tcp.h 里的常量，https://github.com/torvalds/linux/blob/v7.0/include/net/tcp.h，`G-60-v70-tcp-h-consts.txt`，一类
- Linux 7.0 ip-sysctl.rst 里的 tcp_retries1/2 说明，https://github.com/torvalds/linux/blob/v7.0/Documentation/networking/ip-sysctl.rst，`G-62-v70-ipsysctl-retries.txt`，一类
- Linux 2.1.8 tcp_input.c 的文件头，https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.8.tar.gz#net/ipv4/tcp_input.c，`G-63-v218-tcp-input-header.txt`，一类
- Linux 1.3.90 tcp_input.c 里的快速恢复，https://cdn.kernel.org/pub/linux/kernel/v1.3/linux-1.3.90.tar.gz#net/ipv4/tcp_input.c，`G-65-v1390-fast-recovery.txt`，一类
- kernel.org v1.1 目录页（版本日期），https://cdn.kernel.org/pub/linux/kernel/v1.1/，`G-66-kernelorg-listing-v11.txt`，一类
- Linux 0.98 的提交说明，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=49a5ead6f581d947f74bb0acab00edd2184f84a6，`G-74-v098-commit-message.txt`，一类
- Sarolahti 的提交 [TCP]: Turn F-RTO off by default（2002），https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=9c75ad3b9187f8736470f9940eb3545b5a05456a，`G-77-bk-frto-off-by-default.txt`，一类
- Linux 0.98 tcp.c 里的往返时间估计，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=49a5ead6f581d947f74bb0acab00edd2184f84a6，`G-78-v098-rtt-estimate.txt`，一类
- Yuchung Cheng 的提交 tcp: enable RACK loss detection to trigger recovery（2017），https://github.com/torvalds/linux/commit/a0370b3f3f2cfb8b424b04c0545414abaa53f5ee，`G-80-git-rack-trigger-2017.txt`，一类

§12 拥塞窗口怎么加怎么减，算法可以换：

- Ross Biro 等，1992-09-29，Linux 0.98 net/tcp/sock.c，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=49a5ead6f581d947f74bb0acab00edd2184f84a6#net/tcp/sock.c，`H-01-v098-sock-cong-init.txt`，一类
- Ross Biro 等，1992-09-29，Linux 0.98 net/tcp/tcp.c，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=49a5ead6f581d947f74bb0acab00edd2184f84a6#net/tcp/tcp.c，`H-02-v098-tcp-cong-halve.txt`，一类
- 0.99.14w 的 net/inet/tcp.c，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=cef8406fb05b72926043a46292df011c955e5195#net/inet/tcp.c，`H-05-v099-14w-retransmit-before.txt`，一类
- 0.99.14x 的 net/inet/tcp.c，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=adc5f0ec25463ac8e6b504ec01032306a236074c#net/inet/tcp.c，`H-04-v099-14x-ack-slowstart.txt`，一类
- Linux 2.1.8 net/ipv4/tcp_input.c（Vegas 开关），https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=1077027158c2c39847470412d157e95714e62bd9#net/ipv4/tcp_input.c，`H-69-v218-vegas-sysctl-default1.txt`，一类
- Linux 2.4.0 预发行版 net/ipv4/tcp_input.c（起步窗口），https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=13a80dffb74939e292b6e90e5d79dd26d577489f#net/ipv4/tcp_input.c，`H-14-v24pre-tcp-init-cwnd.txt`，一类
- Stephen Hemminger，2005-06-23，[TCP]: Add pluggable congestion control algorithm infrastructure.，https://github.com/torvalds/linux/commit/317a76f9a44b437d6301718f4e5d08bd93f98da7，`H-21-commit-pluggable-infra.txt`，一类
- Stephen Hemminger，2006-09-24，[TCP]: make cubic the default，https://github.com/torvalds/linux/commit/597811ec167fa01c926a0957a91d9e39baa30e64，`H-23-commit-cubic-default.txt`，一类
- Nandita Dukkipati 等，2010，An Argument for Increasing TCP's Initial Congestion Window，https://developers.google.com/speed/protocols/tcp_initcwnd_paper_ccr_final.pdf，`H-57-initcwnd-paper-2010.txt`，一类
- David S. Miller，2011-02-02，tcp: Increase the initial congestion window to 10.，https://github.com/torvalds/linux/commit/442b9635c569fef038d5367a7acd906db4677ae1，`H-27-commit-iw10.txt`，一类
- Nandita Dukkipati，2011-08-21，Proportional Rate Reduction for TCP，https://github.com/torvalds/linux/commit/a262f0cdf1f2916ea918dc329492abb5323d9a6c，`H-28-commit-prr.txt`，一类
- Neal Cardwell，2016-09-19，tcp_bbr: add BBR congestion control，https://github.com/torvalds/linux/commit/0f8782ea14974ce992618b55f0c041ef43ed0b78，`H-29-commit-bbr.txt`，一类

§13 两个缓冲区：上限自己变大，下面压太多先不交：

- Eric Dumazet，2012-07-11，提交 "tcp: TCP Small Queues"，https://github.com/torvalds/linux/commit/46d3ceabd8d98ed0ad10f20c595ca784e34786c5，`I-01-commit-tsq.txt`，一类
- Eric Dumazet，2013-09-27，提交 "tcp: TSQ can use a dynamic limit"，https://github.com/torvalds/linux/commit/c9eeec26e32e087359160406f96e0949b3cc6f10，`I-02-commit-tsq-dynamic.txt`，一类
- Eric Dumazet，2013-11-13，提交 "tcp: tsq: restore minimal amount of queueing"，https://github.com/torvalds/linux/commit/98e09386c0ef4dfd48af7ba60ff908f0d525cdee，`I-03-commit-tsq-minimal.txt`，一类
- Wei Liu，2015-06-03，提交 "tcp: double default TSQ output bytes limit"，https://github.com/torvalds/linux/commit/c39c4c6abb89d24454b63798ccbae12b538206a5，`I-04-commit-double-tsq.txt`，一类
- Eric Dumazet，2025-05-13，提交 "tcp: increase tcp_limit_output_bytes default value to 4MB"，https://github.com/torvalds/linux/commit/9ea3bfa61b09e5ae4802661fa9a54438c615c096，`I-05-commit-tsq-4mb.txt`，一类
- Eric Dumazet，2025-05-13，提交 "tcp: always use tcp_limit_output_bytes limitation"，https://github.com/torvalds/linux/commit/c4221a8cc3a719a3926a330c4fe15e2b15abe662，`I-06-commit-tsq-always-limit.txt`，一类
- 内核源码，v7.0 (2026-04-12)，net/ipv4/tcp_output.c 的 tcp_wfree，https://github.com/torvalds/linux/blob/v7.0/net/ipv4/tcp_output.c，`I-09-v70-tcp-wfree.txt`，一类
- 内核源码，2000-08-09，2.4.0-test7pre1 net/ipv4/tcp.c 三组数初值，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/tree/net/ipv4/tcp.c?id=1751896cd20cfd03ea9b507deb094f35b74e4c83，`I-10-t7pre1-tcp-defaults.txt`，一类
- 内核源码，2000-08-09，2.4.0-test7pre1 tcp_input.c 发送缓冲区自动加大，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/tree/net/ipv4/tcp_input.c?id=1751896cd20cfd03ea9b507deb094f35b74e4c83，`I-12-t7pre1-tcp-new-space.txt`，一类
- 内核源码，2000-08-09，2.4.0-test7pre1 ip-sysctl.txt，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/tree/Documentation/networking/ip-sysctl.txt?id=1751896cd20cfd03ea9b507deb094f35b74e4c83，`I-13-t7pre1-ip-sysctl-doc.txt`，一类
- Eric Dumazet，2017-11-11，提交 "tcp: allow drivers to tweak TSQ logic"，https://github.com/torvalds/linux/commit/3a9b76fd0db9f0d426533f96a68a62a58753a51e，`I-14-commit-drivers-tweak-tsq.txt`，一类
- Eric Dumazet，2018-11-11，提交 "tcp: tsq: no longer use limit_output_bytes for paced flows"，https://github.com/torvalds/linux/commit/c73e5807e4f6fc6d373a5db55b45f639f8bb6328，`I-15-commit-tsq-paced-flows.txt`，一类
- Eric Dumazet，2023-10-17，提交 "tcp: tsq: relax tcp_small_queue_check() when rtx queue contains a single skb"，https://github.com/torvalds/linux/commit/f921a4a5bffa8a0005b190fb9421a7fc1fd716b6，`I-16-commit-tsq-single-skb.txt`，一类
- Eric Dumazet，2014-10-13，提交 "tcp: TCP Small Queues and strange attractors"，https://github.com/torvalds/linux/commit/9b462d02d6dd671a9ebdc45caed6fe98a53c0ebe，`I-17-commit-tsq-strange-attractors.txt`，一类
- Eric Dumazet，2021-11-30，撤回 TCPSmallQueueFailure 的提交，https://github.com/torvalds/linux/commit/ce8299b6f76f28326fedce2b4da90888bd97eab2，`I-18-commit-revert-tsq-snmp.txt`，一类
- Eric Dumazet，2013-08-27，提交 "tcp: TSO packets automatic sizing"，https://github.com/torvalds/linux/commit/95bd09eb27507691520d39ee1044d6ad831c1168，`I-19-commit-tso-autosizing.txt`，一类
- Eric Dumazet，2014-12-07，提交 605ad7f184b6 的补丁，https://github.com/torvalds/linux/commit/605ad7f184b6.patch，`I-21-patch-refine-tso-autosizing.txt`，一类
- Jonathan Corbet，2012-07-17，LWN 文章 "TCP small queues"，https://lwn.net/Articles/507065/，`I-24-lwn-tcp-small-queues.txt`，二类
- John Heffner，2006-03-25，提交 "[TCP]: Set default max buffers from memory pool size"，https://github.com/torvalds/linux/commit/7b4f4b5ebceab67ce440a61081a69f0265e17c2a，`I-26-commit-heffner-max-buffers.txt`，一类
- Eric Dumazet，2012-05-02，提交 "tcp: change tcp_adv_win_scale and tcp_rmem[2]"，https://github.com/torvalds/linux/commit/b49960a05e32121d29316cfdf653894b88ac9190，`I-27-commit-adv-win-scale-rmem2.txt`，一类
- Eric Dumazet，2025-05-13，提交 "tcp: increase tcp_rmem[2] to 32 MB"，https://github.com/torvalds/linux/commit/572be9bf9d0d96242dd7977ce456009b6c690dce，`I-28-commit-rmem2-32mb.txt`，一类
- Yuchung Cheng，2018-09-27，提交 "tcp: up initial rmem to 128KB and SYN rwin to around 64KB"，https://github.com/torvalds/linux/commit/a337531b942bd8a03e7052444d7e36972aac2d92，`I-29-commit-rmem-128k.txt`，一类
- 内核源码，v7.0 (2026-04-12)，net/ipv4/tcp.c 三组数初值，https://github.com/torvalds/linux/blob/v7.0/net/ipv4/tcp.c，`I-30-v70-tcp-init-buffer-defaults.txt`，一类
- 内核源码，v7.0 (2026-04-12)，tcp_mem 的算法，https://github.com/torvalds/linux/blob/v7.0/net/ipv4/tcp.c，`I-31-v70-tcp-init-mem.txt`，一类
- Ross Biro（net-1），1992-09-29，0.98 net/tcp/sock.h，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/tree/net/tcp/sock.h?id=49a5ead6f581d947f74bb0acab00edd2184f84a6，`I-32-v098-sock-h-wmem-max.txt`，一类
- Ross Biro（net-1），1992-09-29，0.98 net/tcp/sock.c 内存记账，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/tree/net/tcp/sock.c?id=49a5ead6f581d947f74bb0acab00edd2184f84a6，`I-33-v098-sock-c-mem-accounting.txt`，一类
- 没查到，1993 年，0.99.13k net/inet/sock.c，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/tree/net/inet/sock.c?id=1378a434dd1f719f5100aa6c5f923fbc085c680b，`I-35-v09913k-sock-c-sndbuf-init.txt`，一类
- 没查到，1993 年，0.99.13k SO_SNDBUF 处理，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/tree/net/inet/sock.c?id=1378a434dd1f719f5100aa6c5f923fbc085c680b，`I-36-v09913k-so-sndbuf.txt`，一类
- 没查到，1994 年，1.1.0 net/inet/skbuff.h，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/tree/net/inet/skbuff.h?id=6ce3d26f09a30bd5466100c95f54ca14f80fa27e，`I-37-v110-skbuff-h-wmem-max.txt`，一类
- 没查到，1995-07 以前，1.3.10 include/linux/skbuff.h，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/tree/include/linux/skbuff.h?id=9f183dc8a35e1ffea5affbb9aaf0d17c42b210d5，`I-38-v1310-skbuff-h-large.txt`，一类
- 没查到，1997-05 以前，2.1.37pre3 net/core/sock.c，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/tree/net/core/sock.c?id=6f312d7289bb0898373b4619e688cc925db56cd3，`I-39-v2137-sock-c-sysctl-vars.txt`，一类
- 没查到，1998-05 以前，2.1.100pre1 tcp_ipv4.c，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/tree/net/ipv4/tcp_ipv4.c?id=2e9f51edeeace56bd6129197331e693c37ab67d9，`I-40-v21100-tcp-ipv4-3mtu.txt`，一类
- 内核源码，2000-08-09，2.4.0-test7pre1 tcp_input.c 文件头，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/tree/net/ipv4/tcp_input.c?id=1751896cd20cfd03ea9b507deb094f35b74e4c83，`I-41-t7pre1-tcp-input-header.txt`，一类
- Jeffrey Semke、Jamshid Mahdavi、Matthew Mathis，1998，论文 "Automatic TCP Buffer Tuning"，http://conferences.sigcomm.org/sigcomm/1998/tp/paper26.pdf，`I-51-semke-autotune-1998.txt`，一类
- Mike Fisk、Wu-chun Feng，（副本未写年份），论文 "Dynamic Right-Sizing in TCP"，https://www.osti.gov/servlets/purl/975768，`I-52-fisk-feng-drs-2001.txt`，一类
- man-pages，（未写日期），tcp(7) 手册页，https://man7.org/linux/man-pages/man7/tcp.7.html，`I-53-man-tcp7.txt`，三类
- Andi Kleen，2009-03-11，netdev 邮件 "Re: TCP rx window autotuning harmful at LAN context"，https://marc.info/?l=linux-netdev&m=123676602909493&w=2，`I-54-marc-2009-rx-autotuning-harmful.txt`，一类
- John Heffner，2009-03-11，netdev 邮件回信，https://marc.info/?l=linux-netdev&m=123678567506574&w=2，`I-55-marc-2009-heffner-4mb-cap.txt`，一类
- David Miller，2009-03-11，netdev 邮件回信，https://marc.info/?l=linux-netdev&m=123677828925849&w=2，`I-56-marc-2009-miller-4mb-needed.txt`，一类
- John Heffner（引 Marian Ďurkovič 的报告），2009-03-09，netdev 邮件回信，https://marc.info/?l=linux-netdev&m=123662222422517&w=2，`I-57-marc-2009-autotuning-report.txt`，一类
- 内核源码，2000-08-09，2.4.0-test7pre1 tcp.c 的 tcp_mem_schedule，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/tree/net/ipv4/tcp.c?id=1751896cd20cfd03ea9b507deb094f35b74e4c83，`I-60-t7pre1-tcp-mem-schedule.txt`，一类
- Jim Gettys，2010-12-03，博客 "The criminal mastermind: bufferbloat!"，https://gettys.wordpress.com/2010/12/03/introducing-the-criminal-mastermind-bufferbloat/，`I-63-gettys-2010-criminal-mastermind.txt`，一类
- Menglong Dong，2021-11-28，提交 "net: snmp: add statistics for tcp small queue check"，https://github.com/torvalds/linux/commit/aeeecb889165617a841e939117f9a8095d0e7d80，`I-64-commit-tsq-snmp-added.txt`，一类
- Eric Dumazet，2016-12-03，提交 "tcp: tsq: add a shortcut in tcp_small_queue_check()"，https://github.com/torvalds/linux/commit/75eefc6c59fd2c5f1ab95a3a113c217237d12a31，`I-67-commit-tsq-shortcut.txt`，一类
- Eric Dumazet，2025-11-19，提交 "tcp: add net.ipv4.tcp_rcvbuf_low_rtt"，https://github.com/torvalds/linux/commit/ecfea98b7d0d56c5bf2df3fc02c5501afa5cef6f，`I-71-commit-rcvbuf-low-rtt.txt`，一类
- 内核源码，2000-08-09，2.4.0-test7pre1 include/net/tcp.h，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/tree/include/net/tcp.h?id=1751896cd20cfd03ea9b507deb094f35b74e4c83，`I-73-t7pre1-tcp-min-write-space.txt`，一类
- 内核源码，v7.0 (2026-04-12)，include/net/sock.h，https://github.com/torvalds/linux/blob/v7.0/include/net/sock.h，`I-74-v70-sk-stream-min-wspace.txt`，一类
- David S. Miller，2004-05-27，提交 "[TCP]: Grow socket receive buffer based upon estimated sender window."，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=c5dc74915fb541ad17081eb86ce4b1cd2268943e，`I-76-bk-commit-rcvbuf-grow.txt`，一类
- David S. Miller，2004-05-28，提交 "[TCP]: More sysctl tweakings for rcvbuf stuff."，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=e8259a943068b0f08485e56a04f95b59d07215eb，`I-77-bk-commit-rcvbuf-sysctl-off.txt`，一类
- David S. Miller，2004-06-10，提交 "[TCP]: Receive buffer moderation fixes."，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=65cfd02740fa2081c27ba778ff0bfabdbebb1b89，`I-78-bk-commit-rcvbuf-fixes.txt`，一类
- David S. Miller，2004-06-15，提交 "[TCP]: Tweak some default sysctl values."，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=429b6546ca5889e7b0bb9604420efdbc4b819b78，`I-79-bk-commit-sysctl-defaults.txt`，一类
- David S. Miller，2004-05-27，tcp_input.c 里 tcp_rcv_space_adjust 的代码和注释，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/tree/net/ipv4/tcp_input.c?id=c5dc74915fb541ad17081eb86ce4b1cd2268943e，`I-80-bk-v267-tcp-rcv-space-adjust.txt`，一类
- 没查到，2.4.3.3 导入（日期不可用），tcp.c 里 tcp_mem 的 768<<order，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/tree/net/ipv4/tcp.c?id=1a0153507ffae9cf3350e76c12d441788c0191e1，`I-83-bk-v2433-tcp-mem-768.txt`，一类
- Eric Dumazet，2015-05-15，提交 "tcp: halves tcp_mem[] limits"，https://github.com/torvalds/linux/commit/b66e91ccbc34ebd5a2f90f9e1bc1597e2924a500，`I-84-commit-halve-tcp-mem.txt`，一类
- Linus Torvalds，1992-09-29，Linux-0.98 的提交说明，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=49a5ead6f581d947f74bb0acab00edd2184f84a6，`I-88-v098-commit-msg.txt`，一类
- Linus Torvalds，2000-08-09，Linux 2.4.0-test7pre1 的提交说明，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=1751896cd20cfd03ea9b507deb094f35b74e4c83，`I-89-t7pre1-commit-msg.txt`，一类
- 内核源码，v3.19 (2015-02-08)，tcp_output.c 的 tcp_write_xmit，https://github.com/torvalds/linux/blob/v3.19/net/ipv4/tcp_output.c，`I-90-v319-tcp-write-xmit-tsq.txt`，一类
- kernel.org，（目录页），v2.6 目录页，压缩包日期，https://cdn.kernel.org/pub/linux/kernel/v2.6/，`Y-07-kernelorg-dir-v26.txt`，一类

§14 连接身上的那几个定时器：

- Berkeley，1983-07-29，4.2BSD tcp_timer.c，https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/src/sys/netinet/tcp_timer.c，`J-01-bsd42-tcp-timer-c.txt`，一类
- Berkeley，4.2BSD tcp_timer.h，同目录 `tcp_timer.h`，`J-02-bsd42-tcp-timer-h.txt`，一类
- Berkeley，4.2BSD protosw.h（PR_SLOWHZ、PR_FASTHZ），BSD-4_2 分支 `sys/h/protosw.h`，`J-61-bsd42-protosw-h.txt`，一类
- Berkeley，4.2BSD uipc_domain.c（全机定时器的调度），BSD-4_2 分支 `sys/sys/uipc_domain.c`，`J-62-bsd42-uipc-domain-c.txt`，一类
- Berkeley，1988-06-29，4.3BSD Tahoe tcp_timer.h，BSD-4_3_Tahoe 分支 `tcp_timer.h`，`J-10-bsd43tahoe-tcp-timer-h.txt`，一类
- R. Braden 编，1989-10，RFC 1122，https://www.rfc-editor.org/rfc/rfc1122.txt，`J-12-rfc1122.txt`，一类（正文未直接引用，数字见时间表和默认值表）
- RFC 793，1981-09，https://www.rfc-editor.org/rfc/rfc793.txt，`J-13-rfc793.txt`，一类
- Ross Biro，Linux 0.98（1992-09-29）net/tcp/tcp.h，https://cdn.kernel.org/pub/linux/kernel/Historic/old-versions/linux-0.98.tar.gz，`J-28-v098-tcp-h-timeouts.txt`，一类
- Ross Biro，Linux 0.98 net/tcp/timer.c，同上，`J-29-v098-timer-c.txt`，一类
- Linux 0.99.10（1993-06-07）net/inet/tcp.h，kernel.org Historic/v0.99，`J-30-v09910-tcp-h.txt`，一类
- Linux 1.3.0（1995-06-12）include/net/tcp.h，kernel.org v1.3，`J-32-v130-tcp-h.txt`，一类
- Linux 2.0（1996-06-09）include/net/sock.h，kernel.org v2.0，`J-59-v20-sock-h-timers.txt`，一类
- Linux 2.1.8（1996-11-09）net/ipv4/tcp_timer.c，https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.8.tar.gz，`J-33-v218-tcp-timer-c.txt`，一类
- Linux 2.1.8 include/net/tcp.h，同上，`J-34-v218-tcp-h.txt`，一类
- Linux 2.1.99pre2 net/ipv4/tcp_timer.c，kernel.org v2.1 目录，`J-53-v2199pre2-tcp-timer-c.txt`，一类
- Linux 2.1.99pre2 include/net/tcp.h（TIME_WAIT 小桶），https://cdn.kernel.org/pub/linux/kernel/v2.1/#2.1.99pre2/include/net/tcp.h，`J-54-v2199pre2-tcp-h-twbucket.txt`，一类
- Linux 2.3.6pre1 include/net/tcp.h，kernel.org v2.3 目录，`J-72-v236pre1-tcp-h-keepalive.txt`，一类
- Linux 2.3.15pre3 net/ipv4/tcp_input.c（tcp_tw_recycle），kernel.org v2.3 目录，`J-55-v2315pre3-tcp-input-recycle.txt`，一类
- Linux 2.3.15pre3 net/ipv4/tcp_timer.c（保活），同上，`J-67-v2315pre3-keepalive-timer.txt`，一类
- Linux 2.3.18pre1 net/ipv4/tcp_timer.c（保活可调项），kernel.org v2.3 目录，`J-66-v2318pre1-keepalive-sysctl.txt`，一类
- Linux 2.3.41pre1 net/ipv4/tcp_timer.c（全机慢定时器表），kernel.org v2.3 目录，`J-65-v2341pre1-slow-timer.txt`，一类
- Linux 2.3.41pre2 net/ipv4/tcp_timer.c，https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.41.tar.gz，`J-35-v2341pre2-tcp-timer-c.txt`，一类
- Linux 2.3.41pre2 include/net/tcp.h，同上，`J-36-v2341pre2-tcp-h-consts.txt`，一类
- Linux 2.4.0-test7pre1 net/ipv4/tcp_timer.c（tcp_write_timer），kernel.org v2.4/testing，`J-39-v240test7pre1-write-timer.txt`，一类
- Linus Torvalds，2000-08-09，Linux 2.4.0-test7pre1 发布说明，同上，`J-71-v240test7pre1-commit-and-header.txt`，一类
- Linux 2.4.0-test7pre1 Documentation/networking/ip-sysctl.txt（tcp_tw_recycle），同上，`J-56-v240test7pre1-ipsysctl-recycle.txt`，一类
- Alex Bergmann，2012-08-31，tcp: Increase timeout for SYN segments，https://github.com/torvalds/linux/commit/6c9ff979d1921e9fd05d89e1383121c2503759b9，`J-57-commit-syn-retries-6.txt`，一类
- Jerry Chu，2011-06-08，tcp: RFC2988bis + taking RTT sample from 3WHS for the passive open side，https://github.com/torvalds/linux/commit/9ad7c049f0f79c418e293b1b68cf10d68f54fcdb，`J-58-commit-init-rto-1s.txt`，一类
- Eric Dumazet，2015-03-19，inet: get rid of central tcp/dccp listener timer，https://github.com/torvalds/linux/commit/fa76ce7328b289b6edd476e24eb52fd634261720，`J-64-commit-no-central-synack-timer.txt`，一类
- Eric Dumazet，2015-04-12，tcp/dccp: get rid of central timewait timer，https://github.com/torvalds/linux/commit/789f558cfb3680aeb52de137418637f6b04b7d22，`J-42-commit-tw-no-central-timer.txt`，一类
- Soheil Hassas Yeganeh，2017-03-15，tcp: remove tcp_tw_recycle，https://github.com/torvalds/linux/commit/4396e46187ca5070219b81773c4e65088dac50cc，`J-41-commit-remove-tw-recycle.txt`，一类
- Yuchung Cheng，2017-01-12，tcp: add reordering timer in RACK loss detection，https://github.com/torvalds/linux/commit/57dde7f70de34d4251f291c9eac7ad920aaf56b2，`J-44-commit-rack-reo-timer.txt`，一类
- Eric Dumazet，2017-05-16，tcp: internal implementation for pacing，https://github.com/torvalds/linux/commit/218af599fa635b107cfe10acf3249c4dfe5e4123，`J-45-commit-internal-pacing.txt`，一类
- Eric Dumazet，2018-05-10，tcp: switch pacing timer to softirq based hrtimer，https://github.com/torvalds/linux/commit/73a6bab5aa2a83cb7df85805e08bc03b4065aea7，`J-46-commit-pacing-softirq-hrtimer.txt`，一类
- Eric Dumazet，2018-05-17，tcp: add SACK compression，https://github.com/torvalds/linux/commit/5d9f4262b7ea41ca9981cc790e37cca6e37c789e，`J-47-commit-sack-compression.txt`，一类
- Eric Dumazet，2025-11-06，tcp: add net.ipv4.tcp_comp_sack_rtt_percent，https://github.com/torvalds/linux/commit/416dd649f3aa3774907c668167a29c668dbc634b，`J-69-commit-comp-sack-rtt-percent.txt`，一类
- David Morley，2023-05-09，tcp: make the first N SYN RTO backoffs linear，https://github.com/torvalds/linux/commit/ccce324dabfe2143519daf50ed8b1ef1d0c542f7，`J-73-commit-syn-linear-backoff.txt`，一类
- Linux v7.0，include/net/inet_connection_sock.h，https://github.com/torvalds/linux/blob/v7.0/include/net/inet_connection_sock.h，`J-14-v70-inet-connection-sock-h.txt`，一类
- Linux v7.0，include/net/tcp.h（时间常数），https://github.com/torvalds/linux/blob/v7.0/include/net/tcp.h，`J-15-v70-net-tcp-h-consts.txt`，一类
- Linux v7.0，net/ipv4/tcp_timer.c，https://github.com/torvalds/linux/blob/v7.0/net/ipv4/tcp_timer.c，`J-17-v70-tcp-timer-c.txt`，一类
- Linux v7.0，include/linux/tcp.h（两个高精度定时器），https://github.com/torvalds/linux/blob/v7.0/include/linux/tcp.h，`J-18-v70-linux-tcp-h-hrtimers.txt`，一类
- Linux v7.0，include/net/request_sock.h，https://github.com/torvalds/linux/blob/v7.0/include/net/request_sock.h，`J-20-v70-request-sock-h.txt`，一类
- Linux v7.0，net/ipv4/inet_timewait_sock.c，https://raw.githubusercontent.com/torvalds/linux/v7.0/net/ipv4/inet_timewait_sock.c，`J-24-v70-inet-timewait-sock-c.txt`，一类
- Linux v7.0，net/ipv4/tcp_minisocks.c，https://github.com/torvalds/linux/blob/v7.0/net/ipv4/tcp_minisocks.c，`J-25-v70-tcp-minisocks-timewait.txt`，一类
- Linux v7.0，net/ipv4/inet_connection_sock.c（半连接定时器），https://github.com/torvalds/linux/blob/v7.0/net/ipv4/inet_connection_sock.c，`J-26-v70-inet-csk-reqsk-timer.txt`，一类
- Linux v7.0，net/ipv4/tcp_input.c、tcp_output.c（确认压缩和发送节奏），https://github.com/torvalds/linux/blob/v7.0/net/ipv4/tcp_input.c，`J-68-v70-compress-ack-and-pacing.txt`，一类
- Linux v7.0，Documentation/networking/ip-sysctl.rst，https://github.com/torvalds/linux/blob/v7.0/Documentation/networking/ip-sysctl.rst，`J-51-v70-ip-sysctl-rst.txt`，一类
- Linux 版本标签日期，https://github.com/torvalds/linux/tags，`Y-62-git-tag-dates.txt`，一类
- Eric Dumazet 第一个 Google 邮箱的提交，https://github.com/torvalds/linux/commit/4d846f02392a710f9604892ac3329e628e60a230，`Y-54-git-dumazet-google.txt`，一类
- Thomas Gleixner，2016-07-04，timers: Switch to a non-cascading wheel，https://github.com/torvalds/linux/commit/500462a9de657f86edaa102f8ab6bff7f7e43fc2，`J-48-commit-timer-wheel-4-8.txt`，一类（只在没查到的里提到）

§15 小包合并和延迟确认：

- John Nagle，1984-01-06，RFC 896 Congestion Control in IP/TCP Internetworks，https://www.rfc-editor.org/rfc/rfc896.txt，`K-01-rfc896-nagle.txt`，一类
- David D. Clark，1982-07，RFC 813 Window and Acknowledgement Strategy in TCP，https://www.rfc-editor.org/rfc/rfc813.txt，`K-02-rfc813-window-ack.txt`，一类
- R. Braden 编，1989-10，RFC 1122 Requirements for Internet Hosts，https://www.rfc-editor.org/rfc/rfc1122.txt，`K-03-rfc1122.txt`，一类
- Berkeley，4.3BSD protosw.h（PR_FASTHZ），https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_3/usr/src/sys/h/protosw.h，`K-34-bsd43-protosw.txt`，一类
- Berkeley，4.3BSD tcp_timer.c（快定时器），https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_3/usr/src/sys/netinet/tcp_timer.c，`K-32-bsd43-tcp-timer.txt`，一类
- Berkeley，4.3BSD tcp_output.c（Nagle 判断），https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_3/usr/src/sys/netinet/tcp_output.c，`K-33-bsd43-tcp-output.txt`，一类
- Berkeley，4.3BSD tcp_input.c（TF_DELACK），https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_3/usr/src/sys/netinet/tcp_input.c，`K-35-bsd43-tcp-input.txt`，一类
- John Nagle（Animats），2015-11-21，Hacker News 帖子，https://news.ycombinator.com/item?id=10608356，`K-28-hn-10608356.txt`，一类
- John Nagle（Animats），2015-02-14，Hacker News 帖子，https://news.ycombinator.com/item?id=9048947，`K-29-hn-9048947.txt`，一类
- Animats（John Nagle），2024-05-15，Hacker News 帖子，https://news.ycombinator.com/item?id=40352656，`K-30-hn-40352656.txt`，一类
- Animats（John Nagle），2022-12-30，Hacker News 帖子，https://news.ycombinator.com/item?id=34179999，`K-31-hn-34179999.txt`，一类
- Greg Minshall，1999-06-17，draft-minshall-nagle-01，https://www.ietf.org/archive/id/draft-minshall-nagle-01.txt，`K-36-minshall-nagle-draft.txt`，一类
- Ross Biro，Linux 0.98（1992-09-29）延迟确认代码，https://cdn.kernel.org/pub/linux/kernel/Historic/linux-0.98.tar.gz#net/tcp/tcp.c，`K-05-v098-delayed-ack-code.txt`，一类
- Ross Biro，Linux 0.99（1992-12-13）tcp_send_partial，https://cdn.kernel.org/pub/linux/kernel/Historic/linux-0.99.tar.gz#net/tcp/tcp.c，`K-06-v099-send-partial.txt`，一类
- Ross Biro，Linux 0.99 tcp_write 结尾和 tcp_ack 发半成品包，https://cdn.kernel.org/pub/linux/kernel/Historic/v0.99/linux-0.99.tar.gz#net/tcp/tcp.c，`K-51-v099-partial-flush.txt`，一类
- Linux 0.99.14n，TCP_NODELAY（空操作），https://cdn.kernel.org/pub/linux/kernel/Historic/v0.99/linux-0.99.14n.tar.gz#net/inet/tcp.c，`K-08-v09914n-nodelay-first.txt`，一类
- Linux 0.99.14t，Nagle 判断和 TCP_NODELAY，https://cdn.kernel.org/pub/linux/kernel/Historic/v0.99/linux-0.99.14t.tar.gz#net/inet/tcp.c，`K-07-v09914t-nagle-nodelay.txt`，一类
- Linux 1.3.87（1996-04-12）tcp_send_delayed_ack，https://cdn.kernel.org/pub/linux/kernel/v1.3/linux-1.3.87.tar.gz#net/ipv4/tcp_output.c，`K-15-v1387-delayed-ack.txt`，一类
- Linux 2.1.90（1998-03-18）tcp_snd_test 和 quickack，https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.90.tar.gz#include/net/tcp.h，`K-17-v2190-snd-test-quickack.txt`，一类
- Linus Torvalds，Linux 2.1.127（1998-11-07）发布说明和 TCP_CORK，https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.127.tar.gz#net/ipv4/tcp.c，`K-09-v21127-tcp-cork.txt`，一类
- Linux 2.3.41pre2，Minshall 版 Nagle 和延迟确认常数，https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.41.tar.gz#include/net/tcp.h，`K-23-v2341pre2-delack-nagle-code.txt`，一类
- Linux 2.3.41pre2，quickack 和 pingpong，https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.41.tar.gz#net/ipv4/tcp_input.c，`K-49-v2341pre2-quickack-pingpong.txt`，一类
- Linux 2.3.41pre2，进入 pingpong，https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.41.tar.gz#net/ipv4/tcp_output.c，`K-50-v2341pre2-pingpong-enter.txt`，一类
- Linux 2.3.41pre2，tcp_input.c 文件头，https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.41.tar.gz#net/ipv4/tcp_input.c，`K-58-v2341pre2-tcp-input-header.txt`，一类
- Linux 2.3.43pre5、2.4.0-test12 预发，DELACK 常量，https://cdn.kernel.org/pub/linux/kernel/v2.4/old-test-kernels/linux-2.4.0-test12.tar.gz#include/net/tcp.h，`K-26-delack-constants-history.txt`，一类
- Linux 2.3.99pre4-1，TCP_MORE_COARSE_ACKS 和 cleanup_rbuf，https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.99-pre4.tar.gz#net/ipv4/tcp_input.c，`K-24-v2399pre4-coarse-acks.txt`，一类
- Linux 2.4.0-test7pre1，去掉 ifdef 的确认判断，https://cdn.kernel.org/pub/linux/kernel/v2.4/old-test-kernels/linux-2.4.0-test7.tar.gz#net/ipv4/tcp_input.c，`K-25-v240test7pre1-ack-code.txt`，一类
- Linux 2.4.4-pre3（2001-04-13），TCP_QUICKACK，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=1a0153507ffae9cf3350e76c12d441788c0191e1，`K-27-v244pre3-tcp-quickack.txt`，一类
- Alexey Kuznetsov，2003-03-18，Re: 2.4 delayed acks don't work, fixed，https://lkml.rescloud.iu.edu/hypermail/linux/kernel/0303.2/0543.html，`K-40-lkml-2003-kuznetsov-reply.txt`，一类
- David S. Miller，2003-03-18，Re: 2.4 delayed acks don't work, fixed，https://lkml.rescloud.iu.edu/hypermail/linux/kernel/0303.2/0624.html，`K-41-lkml-2003-davem-reply.txt`，一类
- Andrea Arcangeli，2003-03-17，2.4 delayed acks don't work, fixed，https://lkml.rescloud.iu.edu/hypermail/linux/kernel/0303.2/0166.html，`K-38-lkml-2003-delack-fix.txt`，一类
- Ben Greear，2012-06-18，[RFC] TCP: Support configurable delayed-ack parameters（LWN 转存），https://lwn.net/Articles/502585/，`K-39-lwn-configurable-delack.txt`，二类
- Cong Wang，2013-06-15，提交 bcefe17cffd0 tcp: introduce a per-route knob for quick ack，https://github.com/torvalds/linux/commit/bcefe17cffd06efdda3e7ad679ea743236e6271a，`K-44-commit-quickack-route-knob.txt`，一类
- Eric Dumazet，2013-12-05，提交 f54b311142a9 tcp: auto corking，https://github.com/torvalds/linux/commit/f54b311142a92ea2e42598e347b84e1655caf8e3，`K-18-commit-autocork-3-14.txt`，一类
- Eric Dumazet，2018-05-02，提交 114f39feab36 tcp: restore autocorking，https://github.com/torvalds/linux/commit/114f39feab360e6c7b0c4238697f223444d662a1，`K-19-commit-restore-autocorking.txt`，一类
- Wei Wang，2019-01-25，提交 4a41f453bedf tcp: change pingpong threshold to 3，https://github.com/torvalds/linux/commit/4a41f453bedfd5e9cd040bad509d9da49feb3e2c，`K-46-commit-pingpong-thresh-3.txt`，一类
- Eric Dumazet，2023-09-11，提交 133c4c0d3717 tcp: defer regular ACK while processing socket backlog，https://github.com/torvalds/linux/commit/133c4c0d37175f510a10fa9bed51e223936073fc，`K-43-commit-defer-ack-backlog.txt`，一类
- Eric Dumazet，2023-09-20，提交 bbf80d713fe7 tcp: derive delack_max from rto_min，https://github.com/torvalds/linux/commit/bbf80d713fe75cfbecda26e7c03a9a8d22af2f4f，`K-45-commit-delack-max-from-rto-min.txt`，一类
- Neal Cardwell，2023-10-01，提交 4720852ed9af tcp: fix delayed ACKs for MSS boundary condition，https://github.com/torvalds/linux/commit/4720852ed9afb1c5ab84e96135cb5b73d5afde6f，`K-42-commit-delack-mss-boundary.txt`，一类
- Jason Xing，2025-03-17，提交 9552f90835ef tcp: support TCP_DELACK_MAX_US for set/getsockopt use，https://github.com/torvalds/linux/commit/9552f90835ef3552d0af327e48dc360717777d62，`K-47-commit-delack-max-us-sockopt.txt`，一类
- Linux man-pages，tcp(7)，https://man7.org/linux/man-pages/man7/tcp.7.html，`K-37-man-tcp7.txt`，二类
- kernel.org 目录页（文件日期），https://cdn.kernel.org/pub/linux/kernel/v2.3/ 等，`K-10-kernelorg-v21-listing.txt`、`K-11-kernelorg-v23-listing.txt`、`K-12-kernelorg-v24-listing.txt`、`K-13-kernelorg-v24-testing-old.txt`、`K-14-kernelorg-v24-old-test-kernels.txt`、`K-16-kernelorg-v13-listing.txt`，二类
- Linux v7.0，tcp_output.c 的 Nagle 检查和 tcp_release_cb，https://github.com/torvalds/linux/blob/v7.0/net/ipv4/tcp_output.c，`K-48-v70-nagle-autocork-code.txt`，一类
- Linux v7.0，确认决策代码，https://github.com/torvalds/linux/blob/v7.0/net/ipv4/tcp_input.c，`K-22-v70-ack-decision-code.txt`，一类
- Linux v7.0，tcp_recvmsg 里调 tcp_cleanup_rbuf，https://github.com/torvalds/linux/blob/v7.0/net/ipv4/tcp.c，`K-52-v70-recvmsg-cleanup-call.txt`，一类
- Linux v7.0，tcp_event_data_recv（ato 估计），https://github.com/torvalds/linux/blob/v7.0/net/ipv4/tcp_input.c#tcp_event_data_recv，`K-53-v70-tcp-event-data-recv.txt`，一类
- 版本标签日期，https://github.com/torvalds/linux/tags，`K-54-tag-dates.txt`，一类
- Linux v7.0，sysctl 里相关项的 grep，https://github.com/torvalds/linux/blob/v7.0/net/ipv4/sysctl_net_ipv4.c，`K-57-v70-sysctl-grep.txt`，一类

§16 网卡一侧的合并和拆分，多核怎么分包：

- Scott Feldman（Intel），2002-09-02，TCP Segmentation Offloading (TSO)，https://lkml.iu.edu/hypermail/linux/kernel/0209.0/0265.html，`L-51-feldman-tso-announce-2002.txt`，一类
- David S. Miller，2002-09-02，Re: TCP Segmentation Offloading (TSO)，https://lkml.iu.edu/hypermail/linux/kernel/0209.0/0317.html，`L-52-miller-reply-tso-2002.txt`，一类
- Alexey Kuznetsov，2002-08-28，TSO 核心结构提交 80223d5186，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=80223d5186f73bf42a7e260c66c9cb9f7d8ec9cf，`L-01-tso-core-2002.txt`，一类
- Alexey Kuznetsov，2002-08-28，e1000 的 TSO 提交 d35cb51f90，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=d35cb51f90980a8f99964699efcef1cd6b6e2fc3，`L-02-tso-e1000-2002.txt`，一类
- Alexey Kuznetsov，2002-08-28，TCP 的分段卸载提交 fe4f70cf71，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=fe4f70cf71ee3797a5ff723e9ffc29d9cfb15585，`L-03-tso-tcp-2002.txt`，一类
- David S. Miller，2002-09-18，tg3 的 TSO 提交 8188258cca，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=8188258ccab58a99b9e4bf16e9cbfe0b704b628c，`L-04-tg3-tso-disabled-2002.txt`，一类
- Herbert Xu，2006-06-20，[0/5] GSO: Generic Segmentation Offload，https://mail-archive.com/netdev@vger.kernel.org/msg14267.html，`L-69-gso-cover-2006.txt`，一类
- Herbert Xu，2006-06-22，[NET]: Add generic segmentation offload，https://github.com/torvalds/linux/commit/f6a78bfcb141f963187464bac838d46a81c3882a，`L-05-gso-herbert.txt`，一类
- 内核文档，Segmentation Offloads（当前版本，抓取 2026-12-07），https://docs.kernel.org/networking/segmentation-offloads.html，`L-57-kernel-doc-segmentation-offloads.txt`，一类
- Jan-Bernd Themann，2007-07-11，[RFC 0/3] lro: Generic Large Receive Offload for TCP traffic，https://lkml.iu.edu/hypermail/linux/kernel/0707.1/1574.html，`L-66-lro-rfc-2007.txt`，一类
- Jan-Bernd Themann，2007-08-08，[NET]: Generic Large Receive Offload for TCP traffic，https://github.com/torvalds/linux/commit/71c87e0cedca843162206c698cfa02e5fea9e2e3，`L-06-lro-themann.txt`，一类
- Jonathan Corbet，2007-08，LWN 讲通用 LRO，https://lwn.net/Articles/243949/，`L-67-lwn-lro-2007.txt`，二类
- Leonid Grossman（Neterion），2005，Large Receive Offload implementation in Neterion 10GbE Ethernet driver（OLS 2005 摘要），https://git.gnumonks.org/cgit/laforge-slides/plain/2005/flow-accounting-ols2005/OLS2005/grossman/grossman-abstract.tex，`L-84-ols2005-grossman-abstract.txt`，一类
- Ben Hutchings，2008-06-19，net: Disable LRO on devices that are forwarding，https://github.com/torvalds/linux/commit/0187bdfb05674147774ca79a79942537f3ad54bd，`L-36-lro-disable-forwarding.txt`，一类
- Herbert Xu，2008-12-12，[0/8] net: Generic Receive Offload，https://lists.openwall.net/netdev/2008/12/12/20，`L-54-gro-cover-letter-2008.txt`，一类
- Herbert Xu，2008-12-15，net: Add Generic Receive Offload infrastructure，https://github.com/torvalds/linux/commit/d565b0a1a9b6ee7dff46e1f68b26b526ac11ae50，`L-07-gro-herbert.txt`，一类
- Herbert Xu，2009-01-21，cxgb3: Replace LRO with GRO，https://github.com/torvalds/linux/commit/7be2df451fa916f93e37763a58d33483feb0909f，`L-86-cxgb3-lro-to-gro.txt`，一类
- Jonathan Corbet，2009-10-27，JLS2009: Generic receive offload，https://lwn.net/Articles/358910/，`L-63-lwn-gro-guess.txt`，二类
- Ben Hutchings，2016-02-15，ipv4: Remove inet_lro library，https://github.com/torvalds/linux/commit/7bbf3cae65b6e438bf52033b63fdce4a86e89e17，`L-85-inet-lro-removed-2016.txt`，一类
- Tom Herbert（Google），2009-04-08，[PATCH] Software receive packet steering，https://lists.openwall.net/netdev/2009/04/08/76，`L-64-rps-first-post-2009-04.txt`，一类
- Tom Herbert，2009-11-10，[PATCH 0/2] rps: Receive packet steering（第三版），https://lists.openwall.net/netdev/2009/11/11/58，`L-65-rps-v3-2009-11.txt`，一类
- Tom Herbert，2010-03-16，rps: Receive Packet Steering，https://github.com/torvalds/linux/commit/0a9627f2649a02bea165cfd529d7bcb625c2fcad，`L-08-rps-commit.txt`，一类
- Tom Herbert，2010-04-16，rfs: Receive Flow Steering，https://github.com/torvalds/linux/commit/fec5e652e58fa6017b2c9e06466cb2a6538de5b4，`L-09-rfs-commit.txt`，一类
- Tom Herbert，2010-11-21，xps: Transmit Packet Steering，https://github.com/torvalds/linux/commit/1d24eb4815d1e0e8b451ecc546645f8ef1176d4f，`L-10-xps-commit.txt`，一类
- 内核文档，Scaling in the Linux Networking Stack（当前版本），https://www.kernel.org/doc/html/latest/networking/scaling.html，`L-25-kernel-doc-scaling.txt`，一类
- Microsoft，2004-04-14，Scalable Networking: Eliminating the Receive Processing Bottleneck—Introducing RSS（WinHEC 2004 版，抄件），https://studfile.net/preview/12334519/，`L-56-ms-rss-copy.txt`，三类
- Eric Dumazet，2013-08-27，tcp: TSO packets automatic sizing，https://github.com/torvalds/linux/commit/95bd09eb27507691520d39ee1044d6ad831c1168，`L-11-tso-autosize.txt`，一类
- Jonathan Corbet，2022-02-14，Going big with TCP packets，https://lwn.net/Articles/884104/，`L-62-lwn-bigtcp-2022.txt`，二类
- Alexander Duyck，2022-05-13，net: allow gso_max_size to exceed 65536，https://github.com/torvalds/linux/commit/7c4e983c4f3cf94fcd879730c6caa877e0768a4d，`L-12-bigtcp-gso-max.txt`，一类
- Eric Dumazet（David S. Miller 合并），2022-05-16，Merge branch 'big-tcp'，https://github.com/torvalds/linux/commit/7fa2e481ff2fee20e0338d98489eb9f513ada45f，`L-37-bigtcp-merge.txt`，一类
- Xin Long，2023-01-28，net: add support for ipv4 big tcp，https://github.com/torvalds/linux/commit/b1a78b9b98862cda167b643690e43662ea060625，`L-87-bigtcp-ipv4.txt`，一类
- Jeff Garzik（David griego 回信里的引用），2003-07-14，Re: Alan Shih: "TCP IP Offloading Interface"，https://lkml.iu.edu/hypermail/linux/kernel/0307.1/2086.html，`L-21-garzik-toe-2003.txt`，一类
- David S. Miller，2005-08-12，Re: [PATCH] TCP Offload (TOE) - Chelsio，https://www.mail-archive.com/netdev@vger.kernel.org/msg01414.html，`L-71-ma-toe-msg01414.txt`，一类
- David S. Miller，2005-08-18，Re: [PATCH] TCP Offload (TOE) - Chelsio，https://www.mail-archive.com/netdev@vger.kernel.org/msg01663.html，`L-72-ma-toe-msg01663.txt`，一类
- Jonathan Corbet，2005-08-22，Linux and TCP offload engines，https://lwn.net/Articles/148697/，`L-70-lwn-toe-2005.txt`，二类
- Jeff Garzik，2006-04-19，TOE info page，https://www.mail-archive.com/netdev@vger.kernel.org/msg11054.html，`L-80-ma-toe-info-msg11054.txt`，一类
- Jeff Garzik，2006 年版 TOE 说明页（web.archive.org 2006-06-12 快照），http://linux-net.osdl.org/index.php/TOE，`L-29-osdl-toe-2006.txt`，一类
- Linux Foundation 维基 networking:toe 页（web.archive.org 2017-07-29 快照），https://wiki.linuxfoundation.org/networking/toe，`L-26-lf-toe-wiki-archive.txt`，一类
- Linux 1.3.7 源码，1995-07-06（压缩包日期），net/ethernet/eth.c 与 include/linux/skbuff.h，https://cdn.kernel.org/pub/linux/kernel/v1.3/linux-1.3.7.tar.gz，`L-83-eth-copy-and-sum-1.3.7.txt`、`L-45-skbuff-ip-summed-1.3.7.txt`，一类
- Linux 1.3.61 源码，1996-02-09（压缩包日期），https://cdn.kernel.org/pub/linux/kernel/v1.3/linux-1.3.61.tar.gz，`L-46-skbuff-checksum-1.3.61.txt`、`L-47-tcp-rx-csum-1.3.61.txt`，一类
- Linux 2.4.0 源码，2001-01-04（压缩包日期），include/linux/netdevice.h，https://cdn.kernel.org/pub/linux/kernel/v2.4/linux-2.4.0.tar.gz，`L-43-netdevice-features-2.4.0.txt`，一类
- Andrew Morton 的 3c59x 更新，BK 导入 v2.4.2.2 到 v2.4.2.3，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=b56566c61ebe66fc5c9aa33385ba5b13bf6a8957，`L-49-v2.4.2.3-3c59x-import.txt`、`L-50-3c59x-sg-csum-flags.txt`，一类
- 版本和标签日期的命令输出（describe、标签日期、压缩包日期），https://github.com/torvalds/linux/tags，`L-89-version-proofs.txt`，一类

## 修订记录

| 日期 | 改了哪里 | 起因 |
|---|---|---|
| 2026-12-07 | 第一稿 | 按定下的方向写：以 Linux 实现为主，按第三篇的十二个零件逐个讲，每个零件讲全 |
