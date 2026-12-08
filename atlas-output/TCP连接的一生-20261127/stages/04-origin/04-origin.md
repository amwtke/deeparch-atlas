# TCP 连接的一生 · 第四篇：这些东西是怎么来的

前三篇知道了：连接是两端内核各存的一份记录；记录里的每样东西是被八条硬条件逼出来的；在 Linux 7.0 里，它是一份连接记录、两个队列、三个入口。这一篇回头看：第三篇里的每一个零件，是哪一年、谁、被什么事逼着做成现在这样的。

这一篇按你定的方向写：以 Linux 内核里的实现这条线为主，协议本身的历史只留一段短开场（§3）；按第三篇的十二个零件一个一个讲（§5 到 §16），每个零件都讲全：最早是什么样、出了什么事、谁在哪一版怎么改的、当时没走哪些路、留下什么遗憾。

怎么读：

- 每一节开头有一段"先说结论"和一张图。只读这两样，也能知道这一节讲了什么。
- 十二节各讲各的来历，时间会来回跳。§1 的总览图和 §17 把十二节放回同一条时间线上。
- 文中的引文都是英文原话，后面跟着白话的意思和出处。出处里的"存档"是保存下来的原始页面，引文和它逐字比对过（§2.4）。
- 查不到的事，文中写的是"没有找到"，没有用推测去补。1992 到 2000 年的很多改动只有源码，没有作者和理由，这样的地方会比较多。

## 约束清单速查

前两篇立下的八条硬条件。这一篇每讲一次改动，都会回头问一句：这次是被八条里的哪一条逼的，还是被别的事逼的。

#### C1·发包带上指纹
包交给网络以后可能丢，丢了没人通知。所以每个包带编号，对方回确认，等不到就重发；没确认的数据要留底稿。

#### C2·到的次序不保证
包可能重复到，可能后发的先到。接收方只按编号顺序往上交，提前到的先存着。

#### C3·延迟不可预知
来回一趟多久，每条链路不一样，还在变。只能边传边量，用量出来的数定"等多久算超时"。

#### C4·对方能收多少只有对方知道
接收方存包的地方有限，它的程序取得快还是慢，发送方看不到。只能由接收方自己报。

#### C5·路上容量没人报
路是很多连接共用的，能过多少没有任何一方通知，超了只会丢包。只能由发送方自己试。

#### C6·两端只能靠包对齐状态
两台机器没有共用的内存和时钟。"开始了、结束了、是哪一次传输"都只能靠包来说，而包会丢、会迟到。

#### C7·进程不一定在场
程序会死、会被暂停、会睡着。连接的记录不能放在程序里，包到的时候也不能等程序来处理。

#### C8·一台机器上很多程序
包到了要分得清是给谁的；每个程序发多快，要有一份大家共用的规矩。

## §0 从第三篇走到这一篇：三件事记住

第三篇的结论是：一份连接记录、两个队列、三个入口。这一篇查完十二个零件的来历，结论也是三件事。后面十四节的细节，都是这三件事的证据。

### §0.1 骨架第一版就有，三十年没有换

因为八条硬条件在 Linux 动手之前就已经写在协议文件里了（§3；到 1989 年规则基本齐了），1992 年写第一版的人面对的问题，和今天是同一个：两端各记一份账，账放在内核里（C7·进程不一定在场），账上要有编号、底稿、定时器（C1·发包带上指纹、C3·延迟不可预知）。

要解决的是同一个问题，所以第一版的解法和今天是同一副骨架。Linux 第一份 TCP 是 0.98（1992-09-29）里 Ross Biro 写的。第三篇的十二个零件，它已经有了九个：

| 第三篇的零件 | 0.98 里已经有的样子 | 在哪一节 |
|---|---|---|
| 连接记录（sock） | 有，挂在 socket 对象上 | §5.1 |
| 包按四个数找记录 | 有一张表，只按本地端口分 64 格 | §6.1 |
| 包的容器（sk_buff） | 有，容器后面紧跟着数据 | §7.1 |
| 一把锁和待办队列 | 有占用标记和待办队列，靠关中断保护 | §9.1 |
| 定时器到点重发 | 有，最多重发 10 次 | §11.1 |
| 拥塞窗口 | 有，起步 1 个包 | §12.1 |
| 两个缓冲区的上限 | 有，写死的两个数 | §13.1 |
| 连接身上的定时器 | 有，一条连接一个 | §14.1 |
| 延迟确认 | 有，默认打开 | §15.1 |

没有的三个：包到了是在硬件中断里一路处理完的，还没有"稍后再处理"这一步（§8.1）；握手时排队的地方还没有上限，listen 给的那个数没有被用到，两个半月后的 0.99 才开始数（§10.1）；网卡一侧的合并和拆分要到 2002 年才有（§16.1）。

之后三十多年，这副骨架上的每一样都被改过很多次，但没有哪一样被换成另一种东西。

### §0.2 后来的改动，一多半不是被那八条逼的，是机器、网络和用法变了

因为八条硬条件说的是网络和进程的性质，这些性质 1992 年以后没有变；变的是这份代码跑在什么机器上、接的是什么网、被怎样使用。

要解决的问题于是换了：同一副骨架，要在多个 CPU 上不互相撞，要在很快的网卡下不被包淹没，要在有人恶意攻击时不被拖垮，要在一台机器几十万条连接时找得快。

所以后面十二节里，大多数改动的起因都能归到四件事上：

| 外面变了什么 | 大约哪几年 | 逼出了哪些改动 |
|---|---|---|
| 一台机器有了多个 CPU | 1996 到 2000，之后一直在继续 | 占用标记外面加一把小锁（§9）；每个 CPU 各有一份软中断（§8）；查表时不加锁（§6）；按连接把包分给各个 CPU（§16） |
| 有人攻击，或者一个程序把公用的内存耗光 | 1996 起 | 握到一半太多时改用 cookie（§10）；查表的算法加随机数（§6）；待办队列加上限（§9） |
| 网卡和线路变快 | 2001 起 | 包多时改成轮询（§8）；让网卡帮忙拆包、收的时候合并（§16）；缓冲区上限自己变大、下面压太多先不交（§13）；默认的拥塞算法换了两次（§12） |
| 程序的写法变了 | 2000 起 | 一个线程用 epoll 等很多连接以后，prequeue 用不上了，删掉（§9）；程序每次只写一小块，内核替它合并（§15） |

"被八条逼的"和"不是被八条逼的"是什么意思，举三个例子：

| | 改了什么 | 改之前坏在哪 | 是被什么逼的 |
|---|---|---|---|
| 被八条逼的 | 1996 年（1.3.87）：对方连着三次确认同一个编号，就马上重发，不等定时器（§11.3） | 丢一个包，要白等一次超时 | 包会丢，丢了没有人通知，这是 C1·发包带上指纹。是网络本身的问题 |
| 不是被八条逼的（CPU 变多了） | 2000 年（2.3.43）：收到包以后"稍后处理"的那一步，从全机一份改成每个 CPU 一份（§8.3） | 所有 CPU 共用一个队列，同一时刻只有一个 CPU 能处理收到的包，其余的等着 | 网络没有变，包还是那样丢、那样乱；变的是一台机器从一个 CPU 变成了好几个。八条里没有哪一条说到 CPU 的个数 |
| 不是被八条逼的（网卡变快了） | 2002 年（2.5.7）：包多的时候关掉网卡的接收中断，由内核一批一批去网卡取（§8.3） | 千兆网卡每秒来的包太多，每来一个包就打断 CPU 一次，CPU 被中断占满 | 网络没有变；变的是网卡快了，每秒到的包多了 |

每一节末尾都有一张"和硬条件对一下"的表，把这一节的每次改动对到八条里的某一条，或者写明"不是八条里的哪一条"。十二张表合起来一共 75 行，36 行对不上任何一条（48%）；去掉每张表里"最早的样子"那一行，后来的改动是 63 行，对不上的 34 行（54%）。越靠近协议规则的零件对得上的越多：讲重发、拥塞窗口、定时器的三节合计 20 行，只有 2 行对不上；讲对象、容器、入口、网卡的四节合计 23 行，有 19 行对不上（§19.2）。

硬条件决定了要有哪些零件，机器和用法决定了每个零件现在长什么样。

### §0.3 今天看到的每个数、每处怪地方，都能追到某一年的一件事；有的理由留下了，有的找不到了

因为这份代码是很多人在三十多年里一次一次改出来的，每次只解决眼前的一件事（上面那四类），没有人回头统一整理。

要解决的是第三篇留下的那些"为什么是这个数"。所以这一篇对每个数都去找：它是哪一版出现的、谁改的、当时写了什么理由。找下来有三种结果：

| 今天看到的 | 追到哪里 | 理由 |
|---|---|---|
| 重发最短等 200 毫秒 | 1994 年，1.1.20 前后 | 留下了：对面如果是 BSD，它的延迟确认会让确认晚到大约 200 毫秒（§11） |
| 起步 10 个包 | 2011 年，2.6.39 | 留下了：Google 的测量和论文（§12） |
| 握到一半的上限是 backlog 加 1 | 2025 年，6.13 | 留下了：一次提交把比较从"大于等于"改成"大于"（§10） |
| 延迟确认 40 到 200 毫秒 | 2000 年，两次改动 | 没有找到（§15） |
| 一次软中断最多处理 300 个包 | 1994 年（1.1.73）它是收包队列的上限，2000 年（2.3.43）又被拿来当一次处理的上限 | 留下了一半：当队列上限时，Alan Cox 写的是 100 放不下多播视频的包；为什么处理的上限也用它，没有找到（§8） |
| 每块网卡一轮最多 64 个包 | 2002 年，改成轮询收包的时候 | 没有找到（§8） |
| 最多重发 15 次，旁边的注释却写"至少 90 分钟" | 1993 年，0.99.10 | 15 没有找到理由；那句注释是更早的版本留下的，数改了注释没改（§11） |

还有一类是加进去又拿掉的：一种拥塞算法默认打开，九天后的版本里又默认关上（§12）；prequeue 存在了十七年多（§9）；一种收包时合并小包的做法在主线里待了八年多，被后来的做法取代后删掉（§16）。这些在各节的"没走的路"和"留下的遗憾"里。

### §0 结论

| 哪件事 | 是什么 | 为什么是这样 |
|---|---|---|
| 骨架第一版就有 | 1992 年的 0.98 里，十二个零件已经有九个 | 八条硬条件在 Linux 之前就定了（§3），第一版要解决的问题和今天相同（C1·发包带上指纹、C3·延迟不可预知、C7·进程不一定在场） |
| 后来的改动一多半不是被八条逼的 | 多个 CPU、攻击、网卡变快、程序的写法变了；63 行后来的改动里 34 行对不上八条 | 八条硬条件没变，变的是这份代码跑在哪、被怎么用（§19） |
| 每个数都追得到一件事 | 有的理由留在提交说明和注释里，有的已经找不到 | 代码是一次一次改出来的，每次只解决眼前的事 |

三件事的关系：第一件说哪些没变，第二件说变的那些是被什么逼的，第三件说这样改下来的结果是什么样子。

## §1 一张图

先说结论：十二个零件里有九个在 1992 年的第一版里就有。之后的改动，每一段时间外面出的事不一样：1996 到 2000 年是多个 CPU 和攻击，2001 到 2009 年是网卡和线路变快，2010 年以后是一台机器几十个核、网卡到了万兆以上。

![十二个零件，各自在哪几年被改过](pics/04-overview.svg)

从图上能读出来的五件事：

1. 最左边一列白点：除了 §16（1995 年），每一行都从 1992 年开始。
2. 蓝点（多个 CPU 逼的）有七个，分两批。1999 到 2000 年三个：§6 的每格一把锁，§8 的每个 CPU 一份软中断，§9 的自旋锁加占用标记。2008 到 2015 年四个：§6 查的时候不加锁，§16 按连接把包分给各个 CPU，§10 和 §14 把握到一半的记录从监听记录的锁下面拿出来。
3. 红点（攻击或事故逼的）有四个：§10 在 1996 年 9 月的攻击之后两年里加了 cookie 和分开的上限，这是两个；§6 在 2007 年给查表的算法加了开机随机数；§9 在 2010 年给待办队列加了上限。
4. 橙点（网卡或线路变了）从 1997 年起才有，§16 整行几乎都是：网卡帮忙拆包、收的时候合并，都是网卡到了千兆以后的事。
5. 空心红圈是删掉的东西：§9 的 prequeue（2017），§11 的 FACK（2017），§12 的 Vegas 默认开（1996），§16 旧的合并做法（2016）。

紫点最多，是其余的改动：有的是硬条件本身逼的（§11 的几次几乎都是），有的是连接多了、用法变了，有的没有找到原因。每个点为什么是这个颜色，见各节末尾"和硬条件对一下"的表。

后面各节在哪：

| 节 | 讲什么 | 第三篇对应哪里 |
|---|---|---|
| §2 | 资料从哪来，引文怎么核对，动笔前我记的 21 条和查到的对照 | 无 |
| §3 | 开场：Linux 出现之前，规则已经定了 | 第二篇的八条硬条件 |
| §4 | 这三十年是谁在写；版本和年份对照表 | 无 |
| §5 | socket 接口，和 fd 到连接记录中间的两个对象 | §2.1 |
| §6 | 包怎么找到连接记录 | §2.2 |
| §7 | 包的容器 | §2.3 |
| §8 | 三个入口，加上硬件中断和成批收包 | §2.4、§6.3 |
| §9 | 一把锁和待办队列 | §6.4、§6.8 |
| §10 | 握手时排队的两个地方，和握到一半太多时改用 cookie | §4、§9 |
| §11 | 重发的两条路，和超时前的试探性重发 | §10 |
| §12 | 拥塞窗口怎么加怎么减，算法可以换 | §11 |
| §13 | 两个缓冲区：上限自己变大，下面压太多先不交 | §12 |
| §14 | 连接身上的那几个定时器 | §13 |
| §15 | 小包合并和延迟确认 | §14 |
| §16 | 网卡一侧的合并和拆分，多核怎么分包 | §15 |
| §17 | 把十二个零件放回同一条时间线 | 无 |
| §18 | 加了又删的，和对不上的 | 无 |
| §19 | 八条硬条件，当年和今天 | §19 |
| §20 | 回到开头的问题 | §20 |

## §2 资料和做法

先说结论：这一篇的史实有三个来源：内核从 0.01 到今天的源码历史，提交说明和邮件，RFC、论文和当事人自己写的文章。保存下来的原始页面一共 784 个，正文里的引文 161 条，每一条都用脚本和保存下来的原文逐字比对过。动笔之前我凭记忆列了 21 条，查完之后完全对的 9 条，要改或要补的 7 条，没有查到的 5 条（§2.6）。

### §2.1 资料分三类

| 类别 | 是什么 | 怎么用 |
|---|---|---|
| 一类，原始资料 | 源码和源码里的注释、提交说明、作者本人的邮件、作者本人的论文和文章、RFC | 正文里的史实以它为准 |
| 二类，当时的报道 | LWN、Linux Journal 的报道，别人写的会议纪要 | 用到时写明是报道。当事人的话如果是记者转述的，写明是转述 |
| 三类，后来的回顾 | 回顾文章、博客、书里的追述 | 只当找一类资料的线索。某件事如果只有三类资料，正文里会明说 |

每一节后面的时间表有一栏"凭据"，写的是保存下来的页面的文件名。这些文件都在 `src/pages/` 里，每个文件第一行是原来的网址。

### §2.2 三个历史仓库

内核 2005 年 4 月才开始用 Git（2.6.12-rc2），之前的历史是后人整理成仓库的。这一篇用了三个，接起来覆盖 0.01 到今天：

| 仓库 | 覆盖的版本 | 特点 |
|---|---|---|
| 早期版本的整理仓库（linux-fullhistory） | 0.01 到 2.4.0 | 每个发布版一个提交，一共 1042 个。提交里没有作者，说明大多只有一行"Import 某某版"，少数带着 Linus 当时的发布说明 |
| BitKeeper 时期的历史（tglx 的 history.git） | 2.4.0 到 2.6.12-rc2 | 63428 个提交。有作者、有说明 |
| 今天的内核仓库 | 2.6.12-rc2 到现在 | 有作者、有说明、有标签 |

用法有两种。一种是找"某样东西第一次出现在哪一版"：按文件名、按字符串在提交历史里找。另一种是看"这个文件在某一版里长什么样"：直接取那一版的文件。

要说清两件事。第一，找到的是"这个名字或这段代码第一次出现"，和"这个想法第一次出现"不一定是同一天。第二，1992 到 2000 年这一段，仓库里没有作者，也基本没有说明，所以后面各节的时间表里，这一段有很多格写着"没查到"。这不是省事，是确实没有记录：1995 年 6 月以前的内核邮件列表也没有找到可查的存档。

### §2.3 版本和日期怎么读

1. 发布日期。2.4.0 以前的版本，用的是提交标题里自带的日期（例如"Linux-0.98 (September 29, 1992)"），或者 kernel.org 上压缩包的文件日期。早期整理仓库里提交本身的日期是整理的人填的，不能用。例如那个仓库里"pre-2.3.4"这次提交写的日期是 1999-05-14，比 2.3.3 的发布（1999-05-17）还早。
2. 预发版。2.3.41pre2 这样的版本没有单独的日期，文中写成"在 2.3.40 和 2.3.41 之间"或"2000 年 1 月"。
3. 提交日期和发布日期是两回事。一个 2018-11-27 写好的提交，进的是 2019-03-03 发布的 5.0。文中两个日期都给，并写清哪个是哪个。
4. 一个版本的日期在两处差一天的（例如 1.0 是 1994-03-13 还是 03-14），是时区或者文件日期和公告日期的差别，文中统一用版本对照表（§4.6）里的那个。

### §2.4 引文是怎么核对的

查资料按零件分成 14 路，每一路把打开过的页面存成文本，再写一份记录。写稿时，每条引文后面都写明存档文件名和行号。写完后用 `src/04-check-quotes.py` 把每条引文和它指的存档文件逐字比对：连续的空白合成一个空格，邮件里引用别人时行首的 `>` 和源码注释行首的 `*` 去掉，其余字符必须完全一样；引文里用 `[...]` 省略的地方，前后两段都必须在原文里按顺序出现。

结果：161 条引文全部在存档里找到。正文引用到的存档有 151 个。

脚本只能证明"这句话在这个保存下来的页面里"。它证明不了三件事：存档网站上的邮件和当年发出的一字不差；整理出来的早期源码和当年发布的一字不差；中文意思译得准。前两件没有办法核对，第三件是逐条读过的。

### §2.5 够不着的地方

1. 内核邮件列表现在的官方存档（lore.kernel.org）、kernel.org 的网页版仓库、补丁跟踪站，都拒绝程序抓取。邮件改用了几个老存档站（lkml.iu.edu、marc.info、lists.openwall.net、spinics.net），提交改用 GitHub 上的镜像。所以有些邮件找到了标题却打不开正文，文中遇到时写的是"没有找到"。
2. 1992 到 2000 年的改动大多没有作者和理由，原因见 §2.2。
3. 当事人口头讲过、没有留下文字的东西，这一篇没有。Ross Biro 为什么这样写第一版、Linus 当时怎么想，都没有找到他们自己的话。

每一节的"没有找到"汇总在文末的"没有查到的"。

### §2.6 动笔之前我记的 21 条，和查到的对照

动笔之前，我把自己记得的事列成 21 条，写在进度记录里，一条都没有查过。下面是对照。完全对的 9 条，要改或要补的 7 条，没有查到的 5 条。

| 编号 | 我记的 | 查到的 | 在哪一节 |
|---|---|---|---|
| M1 | 1974 年 Cerf 和 Kahn 的论文；当时 TCP 和后来的 IP 是一个协议 | 论文和日期对。"当时是一个协议"没有直接核对论文，只有 1977 年 Postel 批评 TCP 同时做两层事的那份文件能间接说明 | §3.1 |
| M2 | 更早的 ARPANET 用 NCP，可靠性靠网络里的节点机 | 没有查。只查到 1981 年计划从 NCP 换成 IP/TCP 的那份文件 | §3.1 |
| M3 | 1977 到 1978 年拆成 TCP 和 IP 两层 | 要改。1977-08-15 Postel 的文件是一份建议；实际哪天拆、由哪份文件决定，没有找到 | §3.1 |
| M4 | RFC 793，1981 年 9 月；三次握手出自 Tomlinson、Sunshine 和 Dalal | RFC 793 对。三次握手：RFC 675（1974 年 12 月）的致谢里写着出自 Tomlinson；后两位是 RFC 675 的作者，他们 1978 年的论文没有查 | §3.1 |
| M5 | 1983-01-01 ARPANET 切到 TCP/IP | 要改。只找到"计划在这一天之前换完"的文件，没有找到当天完成的记录 | §3.1 |
| M6 | socket 接口出自 4.2BSD（1983） | 对 | §5.1 |
| M7 | Nagle，RFC 896（1984）：小包问题和"拥塞崩溃"这个说法 | 对 | §3.2、§15.1 |
| M8 | Clark，RFC 813（1982）：窗口和确认的策略 | 对 | §3.2、§15.1 |
| M9 | 1986 年 10 月吞吐从 32 kbps 掉到 40 bps；Jacobson 1988 年的论文；4.3BSD Tahoe、Reno | 要补。慢启动最早是 1987 年 2 月讲的，当时叫 soft-start，名字是 Nagle 后来改的。快速重发不在 1988 年的论文里 | §3.2、§11、§12 |
| M10 | Karn 和 Partridge 1987：重发过的包不拿来量往返时间 | 对。Linux 0.99.11（1993 年）起这样做 | §11 |
| M11 | RFC 1122 对延迟确认的规定；窗口扩大出自 RFC 1323（1992） | 要改。窗口扩大最早在 RFC 1072（1988 年 10 月），RFC 1323 是取代它的那一份 | §3.2 |
| M12 | SACK：RFC 2018（1996） | 对。Linux 2.1.36 只会解析这个选项，2.1.91（1998 年）才真的用上 | §11 |
| M13 | 1996 年 9 月 Panix 被 SYN 洪水攻击；SYN cookie 是 Bernstein 和 Schenk 提的；Linux 1997 年前后加入 | 对。主线里的那份是 Andi Kleen 写的，在 2.1.44 | §10 |
| M14 | Clark 1988 年讲设计思想的论文；1984 年的端到端论证 | 没有查。这一篇以 Linux 实现为主，没有展开 | 无 |
| M15 | Linux 网络代码的四代：Ross Biro、Fred van Kempen、Alan Cox（做了 sk_buff）、2.2 的 NET4 | 要改。sk_buff 在 Ross Biro 的 0.98 里就有，Alan Cox 1995 年改的是它里面的布局 | §4、§7 |
| M16 | BIC 从 2.6.8 起；CUBIC 从 2.6.19 起默认 | 要补。BIC 2.6.6 就进了内核，2.6.8 才成默认；CUBIC 2.6.16 就进了，2.6.19 才成默认 | §12 |
| M17 | "下面压得太多先不交"：2012，3.6；超时前的试探性重发：2013，3.10；BBR 2016 | 对 | §13、§11、§12 |
| M18 | 起步 10 个包：2010 年的论文，Linux 2.6.39（2011），RFC 6928（2013） | 对。Linux 的改动比 RFC 早两年 | §12 |
| M19 | RFC 9293（2022）取代 RFC 793 | 对 | §3.5 |
| M20 | 分组交换的来历：Baran、Davies、Pouzin 的 CYCLADES | 没有查。只在 1974 年的论文里看到一句"类似 CYCLADES 的做法" | §3.1 |
| M21 | 待办队列、prequeue 这些内核内部结构的来历：记不清 | 都查到了。待办队列 0.98 就有；prequeue 是 2000 年 1 月加的，2017 年删的 | §9 |

十二个零件的调研线索里，我原来记错、查过以后改掉的还有这些：

- 握手到一半的记录"先按端口找监听记录"：只对 2017 年以前成立（§6）。
- "提前查表是 Eric Dumazet 做的"：提交的作者是 David S. Miller（§6）。
- "挂进待办时合并是 4.20 加的"：进的是 5.0（§9）。
- "快速重发出自 Jacobson 1988 年的论文"：论文里没有（§11）。
- "超时前试探性重发那篇论文的第一作者是 Dukkipati"：第一作者是 Tobias Flach（§11）。
- "起步 10 个包的 RFC 第一作者是 Dukkipati"：是 Chu（§12）。
- "收的时候合并小包（LRO）是 Herbert Xu 做的"：是 Jan-Bernd Themann；Herbert Xu 做的是后来取代它的 GRO（§16）。
- "连接表的散列后来换成了 siphash"：7.0 里仍然是原来那种，siphash 只用在起始编号和 cookie 上（§6）。

## §3 开场：Linux 出现之前，规则已经定了

先说结论：TCP 的规则在 1974 到 1989 年之间写完，Linux 要到 1992 年 9 月的 0.98 才第一次有 TCP 代码。1974 年的论文里已经有窗口，1981 年的 RFC 793 把 TCP 定了下来；之后三次出事（实现得很慢、小包太多、拥塞崩溃）各补了一份文件，1989 年的 RFC 1122 把它们收进主机必须遵守的要求。1983 年的 4.2BSD 是第一份被大家照着用的实现。所以后面十二节讲的是：照着已经定好的规则怎么实现，机器和用法变了以后又怎么改。

![§3 示意图：1974 到 1992 年，规则是一份一份写下来的](pics/04-evo-z.svg)

### §3.1 1974 到 1981：规则写下来

1974 年 5 月，Vinton G. Cerf 和 Robert E. Kahn 在 IEEE Trans. on Communications 上发表论文，提出主机之间端到端的协议。论文在讲重发的一节里已经有窗口：发送方没收到确认时，发的字节不超过 w 个，这 w 个字节叫窗口，论文说这个办法类似法国 CYCLADES 系统里用的。

> We assume that the sender [...] will not transmit more than w bytes without [...] receiving an acknowledgment. The w bytes serve as [...] the window (see Fig. 11).

意思是：假设发送方在没有收到确认时，发的字节不超过 w 个。这 w 个字节就是窗口。

来源：Vinton Cerf、Robert Kahn，A Protocol for Packet Network Intercommunication，IEEE Trans. on Communications 第 22 卷第 5 期，1974 年 5 月，https://www.cs.princeton.edu/courses/archive/fall06/cos561/papers/cerf74.pdf。存档 `Z-11-cerf-kahn-1974.txt` 第 425 行。

"窗口"这个词最早在哪里用，没有找到定论：论文说类似 CYCLADES 的做法，说明这个办法在 1974 年以前就有，但没有找到 CYCLADES 的原始文献。"滑动窗口"这个叫法最早出自哪份文献也没有找到；RFC 793 全文只写 window，没有 sliding。

1974 年 12 月，Cerf、Yogen Dalal、Carl Sunshine 的 RFC 675 是第一份 TCP 规格。包头里已经有一栏 16 位的窗口大小，单位是字节。

> 16 bits: Window size (in octets)

意思是：16 位：窗口大小，单位是字节（octet）。

来源：Cerf、Dalal、Sunshine，RFC 675，1974 年 12 月，https://www.rfc-editor.org/rfc/rfc675.txt。存档 `Z-01-rfc675.txt` 第 963 行。

窗口栏为什么是 16 位，RFC 675、RFC 793 和 Cerf、Kahn 的论文里都没有解释（论文里写"16 位够用"的是端口，不是窗口）；后来 RFC 1072、RFC 1323、RFC 7323 只说"栏是 16 位，所以最大 2 的 16 次方"，那是后果，不是当初的理由。RFC 675 的致谢里还写着，三次握手和起始编号的选法出自 R. Tomlinson（`Z-01-rfc675.txt` 第 32 到 33 行）。

1977 年 8 月 15 日，Jon Postel 在 IEN 2 里批评 TCP 同时做端到端和网络层的事，违反分层，建议另设一个网络间协议，TCP 只做主机之间的端到端。这是一份建议；实际拆成 IP 和 TCP 是哪一天、由哪份文件决定，没有找到。1981 年 9 月，Postel 编的 RFC 793 成为 TCP 的正式规格，一直用到 2022 年。握手为什么要三个包，它自己写了理由：

> A three way handshake is necessary because sequence numbers are not tied to a global clock in the network, and TCPs may have different mechanisms for picking the ISN's.

意思是：需要三次握手，是因为序号不和网络里的全局时钟挂钩，各家 TCP 选起始序号（ISN）的办法也可能不同。

来源：Jon Postel（编），RFC 793，1981 年 9 月，https://www.rfc-editor.org/rfc/rfc793.txt。存档 `Z-02-rfc793.txt` 第 1840 到 1841 行。

三次握手 1974 年的 RFC 675 里就有，这里是第一次把理由写出来，对应 C6·两端只能靠包对齐状态；窗口在 RFC 793 里是接收方报给发送方的数（第 792 行），对应 C4·对方能收多少只有对方知道。RFC 801（1981 年 11 月，Postel）定的目标是 1983 年 1 月 1 日前从 NCP 全部换成 IP/TCP；只找到了这个计划，没有找到切换当天完成的记录。

### §3.2 1982 到 1989：出了三次事，补了三次

第一次，规格对了，实现却很慢。1982 年 7 月，David D. Clark 的 RFC 813 讲窗口和确认怎么实现才不出毛病，它的出发点是：按规格写也可能做出很差的性能。窗口机制本身被它称为流量控制的工具。

> The window mechanism is a flow control tool.

意思是：窗口机制是一种流量控制的工具。

来源：David Clark，RFC 813，1982 年 7 月，https://www.rfc-editor.org/rfc/rfc813.txt。存档 `Z-12-rfc813.txt` 第 83 行。

确认怎么晚发、窗口怎么报，后面落在 §15 和 §13。

第二次，小包太多。1984 年 1 月 6 日，John Nagle 的 RFC 896 说 IP 和 TCP 一起用时会出现一种现象，他叫它拥塞崩溃，并把小包问题和源抑制问题当作两个要解决的问题。

> IP gateways are vulnerable to a phenomenon we call "congestion col- lapse"

意思是：IP 网关容易遇到一种现象，作者叫它拥塞崩溃。

来源：John Nagle，RFC 896，1984 年 1 月 6 日，https://www.rfc-editor.org/rfc/rfc896.txt。存档 `Z-04-rfc896.txt` 第 27 行。

小包怎么攒，详见 §15。

第三次，吞吐掉到原来的千分之一。"拥塞崩溃"这个说法 1984 年的 RFC 896 里已经有了；真的大面积撞上是 1986 年 10 月。Van Jacobson 1988 年的论文开头写的就是这件事，论文给的是对付办法。

> In October of ’86, the Internet had the first of what became a series of ‘congestion col- lapses’. During this period, the data throughput from LBL to UC Berkeley (sites separated by 400 yards and two IMP hops) dropped from 32 Kbps to 40 bps.

意思是：1986 年 10 月，互联网出现了后来成串的拥塞崩溃的第一次。这期间 LBL 到伯克利（相隔 400 码、两跳 IMP）的吞吐从 32 Kbps 掉到 40 bps。

来源：Van Jacobson，Congestion Avoidance and Control，1988 年，https://ee.lbl.gov/papers/congavoid.pdf。存档 `Z-10-jacobson-1988.txt` 第 29 到 30 行。

发送方怎么自己试出路上能过多少，详见 §12；重发的定时器怎么定，详见 §11。1989 年 10 月，Robert Braden 编的 RFC 1122 把链路层、IP 层、传输层对主机的要求收在一份文件里，TCP 的部分从此有了一份"必须这样做"的清单。

窗口栏的 16 位后来也不够用了。1988 年 10 月，Jacobson 和 Braden 的 RFC 1072 提出一个选项，给窗口值乘一个倍数。常见的说法是这个选项出自 RFC 1323；查到的是最早在 RFC 1072，RFC 1323（1992 年 5 月）取代它并定名 Window Scale，RFC 7323（2014 年 9 月）再取代 RFC 1323。

> To circumvent this problem, we propose a new TCP option to allow windows larger than 2**16. This option will define an implicit scale factor, to be used to multiply the window size value found in a TCP header to obtain the true window size.

意思是：为绕开这个限制，建议加一个新的 TCP 选项，允许大于 2 的 16 次方的窗口。选项定一个隐含的倍数，用它乘包头里的窗口值，得到真正的窗口。

来源：Van Jacobson、Robert Braden，RFC 1072，1988 年 10 月，https://www.rfc-editor.org/rfc/rfc1072.txt。存档 `Z-20-rfc1072.txt` 第 72 到 75 行。

### §3.3 1983：第一份被大家照着用的实现

加州大学伯克利的 4.2BSD 带着 TCP/IP 和 socket 接口，是第一份被大家照着用的实现。它的 netinet/tcp.h 版本行是 83/07/29，注释写明按 RFC 793 实现，包头结构里窗口栏是 16 位的 u_short。4.2BSD 哪天发行，没有找到原始公告，所以这里只写这个文件的日期。socket 接口怎么来的，详见 §5。

### §3.4 1991 到 1992：Linux 动手时手里有什么

Linux 0.01（1991 年 9 月 17 日）的文件清单里有 fs、kernel、mm、lib 等目录，没有 net 目录，也没有名字带 net、socket、tcp、inet 的文件，在全部文件里搜 socket、tcp、inet 也没有命中。第一次有 net 目录是 0.96a（提交标题写 1992 年 5 月 22 日，带问号），里面只有 5 个文件，协议表里只有一项。

> AF_UNIX, "AF_UNIX", &unix_proto_ops

意思是：0.96a 的 socket.c 里协议表只有 AF_UNIX 这一项（同一台机器内的 socket，没有 TCP）。

来源：linux-old 里 0.96a 的 net/socket.c。存档 `Z-18-linux096a-socket-c.txt` 第 28 行。

TCP 第一次出现在 0.98（1992 年 9 月 29 日）的 net/tcp/tcp.c，版权行写的是 Ross Biro。0.97.6 里还没有 tcp 的文件。

> Copyright (C) 1992  Ross Biro

意思是：0.98 的 net/tcp/tcp.c 版权行：Ross Biro，1992。

来源：linux-old 里 0.98 的 net/tcp/tcp.c。存档 `Z-19-linux098-tcp-c.txt` 第 10 行。

这时手里的参照物是已经写好的 RFC 和 BSD 的行为，代码是 Linux 自己写的；为什么不直接用 BSD 的代码，详见 §4。

### §3.5 时间表

| 时间 | 文件或事件 | 谁 | 定了什么 | 凭据 |
|---|---|---|---|---|
| 1974-05 | 论文 A Protocol for Packet Network Intercommunication | Cerf、Kahn | 端到端协议，重发那一节里有窗口办法 | `Z-11-cerf-kahn-1974.txt` |
| 1974-12 | RFC 675 | Cerf、Dalal、Sunshine | 第一份 TCP 规格，16 位窗口栏，三次握手 | `Z-01-rfc675.txt` |
| 1977-08-15 | IEN 2 | Postel | 建议 TCP 与网络间协议分成两层 | `Z-09-ien2.txt` |
| 1981-09 | RFC 793 | Postel（编） | TCP 的正式规格 | `Z-02-rfc793.txt` |
| 1981-11 | RFC 801 | Postel | 计划 1983-01-01 前从 NCP 全部换成 IP/TCP | `Z-03-rfc801.txt` |
| 1982-07 | RFC 813 | Clark | 窗口和确认的实现策略 | `Z-12-rfc813.txt` |
| 1983-07-29 | 4.2BSD 的 tcp.h | 加州大学伯克利 | 按 RFC 793 实现，16 位窗口栏 | `Z-16-bsd42-tcp-h.txt` |
| 1984-01-06 | RFC 896 | Nagle | 拥塞崩溃、小包问题 | `Z-04-rfc896.txt` |
| 1986-10 | 吞吐骤降 | Jacobson 等 | LBL 到伯克利从 32 Kbps 掉到 40 bps | `Z-10-jacobson-1988.txt` |
| 1988-10 | RFC 1072 | Jacobson、Braden | 窗口放大选项 | `Z-20-rfc1072.txt` |
| 1989-10 | RFC 1122 | Braden（编） | 主机要求 | `Z-05-rfc1122.txt` |
| 1991-09-17 | Linux 0.01 | Torvalds | 文件清单里没有网络代码 | `Z-17-linux001-filelist.txt` |
| 1992-05 | RFC 1323 | Jacobson、Braden、Borman | 取代 RFC 1072，定名 Window Scale | `Z-06-rfc1323.txt` |
| 1992-09-29 | Linux 0.98 | Biro | 第一份 net/tcp/tcp.c | `Z-19-linux098-tcp-c.txt` |
| 2014-09 | RFC 7323 | Borman 等 | 取代 RFC 1323 | `Z-07-rfc7323.txt` |
| 2022-08 | RFC 9293 | Eddy（编） | 取代 RFC 793 | `Z-08-rfc9293.txt` |

### §3.6 八条硬条件，各自最早写在哪

| 硬条件 | 最早在哪份文件里被写下来或被撞上 | 凭据 |
|---|---|---|
| C1·发包带上指纹 | 1974 年论文：发送方没收到确认就不多发 w 个字节（重发那一节） | `Z-11-cerf-kahn-1974.txt` |
| C2·到的次序不保证 | RFC 793 讲可靠性的一段：TCP 必须能从损坏、丢失、重复、乱序到达的数据里恢复过来，办法是给每个字节编号（第 440 到 444 行） | `Z-02-rfc793.txt` |
| C3·延迟不可预知 | RFC 793：组成互联网的各个网络差别很大，所以重发要等多久必须动态地定（第 2615 到 2617 行） | `Z-02-rfc793.txt` |
| C4·对方能收多少只有对方知道 | RFC 675 的窗口栏，发送窗口衡量对方缓冲区；RFC 793 里窗口由接收方报 | `Z-01-rfc675.txt`、`Z-02-rfc793.txt` |
| C5·路上容量没人报 | 1984 年 RFC 896 的拥塞崩溃；1986 年 10 月的撞上，1988 年论文写下 | `Z-04-rfc896.txt`、`Z-10-jacobson-1988.txt` |
| C6·两端只能靠包对齐状态 | RFC 675 的三次握手，RFC 793 讲了为什么需要 | `Z-01-rfc675.txt`、`Z-02-rfc793.txt` |
| C7·进程不一定在场 | 协议文件里没有找到。它管的是实现放在哪里，不是包怎么收发；4.2BSD 和 Linux 0.98 都把连接记录放在内核里（§5、§9） | 没有找到 |
| C8·一台机器上很多程序 | RFC 793 讲复用的一段：为了让一台主机里的很多进程同时用 TCP，每台主机里设一组端口（第 480 到 486 行）。"每个程序发多快要有共用的规矩"这一半，没有找到把它单独写下来的文件 | `Z-02-rfc793.txt` |

到 1989 年，协议这一边的规则基本齐了；Linux 1992 年才开始写，所以后面十二节讲的是照着已经定好的规则怎么实现，后来机器和用法变了又怎么改。这份实现是谁写的？

## §4 这三十年是谁在写

先说结论：Linux 的网络代码 1992 年随 0.98 进内核，Ross Biro 写第一版；1993 年换成 Fred van Kempen 的 net-2，Alan Cox 修了几年。1996 到 2000 年五个人分头改 TCP。2005 年起 David S. Miller 合入 TCP 文件的绝大部分提交，2024 年起换成 Jakub Kicinski。不搬 BSD 代码的原因，只查到 Alan Cox 1999 年的一封邮件。

这一节不是十二个零件之一，是后面十二节共用的背景：后面每一节出现人名和版本号时，可以回到这里看他是谁、那一年的代码是什么样。

![§4 示意图：1992 到 2026 年的版本号，和每个人主要写代码的年份](pics/04-evo-y.svg)

### §4.1 1992 到 1993：Ross Biro 的第一版，Fred van Kempen 的第二版

0.97.1（1992-08-06）带来了 Ross Biro 的 tcp-ip 桩，tcpip 子目录没有一起进来（`Y-15-old-0971.txt`）。0.98（1992-09-29）第一次有 `net/tcp/` 目录：27 个文件，其中 tcp.c 2524 行、sock.c 1661 行（`Y-30-linecounts.txt`）。tcp.c 的文件头写着 Copyright (C) 1992 Ross Biro，联系地址是他在 Stanford 的邮箱（`Y-80-v098-tcp-head.txt`）。Linus Torvalds 在 0.98 的发布说明里这样交代：

> tcp/ip (0.8.1) is in.  It's not compiled into the standard bootimage, and you'd better be on the tcpip mailing-list to use it, but it's there.

意思是：0.98 带着 tcp/ip（版本 0.8.1）；它没有编进标准映像，想用最好订阅 tcpip 邮件列表。

来源：Linus Torvalds，Linux-0.98 公告，1992-09-29，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=49a5ead6f581d947f74bb0acab00edd2184f84a6。存档 `Y-17-old-098.txt` 第 29 行。

可见当时它叫 tcp/ip 0.8.1。net-1 这个名字是 net-2 出现以后才追叫的：0.98 的提交说明后来补了一段总结，里面才写 "net-1"（`Y-17-old-098.txt` 第 13 行）。0.99.5（1993-02-09）的说明写着 net-1 的修复，发送改用下半部（软中断的前身：硬件中断里只做最少的事，剩下的留到稍后一个统一的时刻做）。同一份说明里 Fred van Kempen 第一次出现，他当时在做 tty 设备用的 SLIP 行规程（`Y-18-old-0995.txt`）。

Ross Biro 为什么退出，只查到两处说法，都是事后的。Linus 在 0.99.10（1993-06-07）的提交说明开头补了一句总结：

> People finally gave up on net-1, Ross Biro grew tired of the flames, and net-2 appears with Fred van Kempen as maintainer.

意思是：人们终于放弃了 net-1，Ross Biro 受够了骂，net-2 出现，Fred van Kempen 当维护者。

来源：Linus Torvalds，Linux-0.99.10 提交说明（后来补在原公告前面的一段总结），1993-06-07，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=54c93c05f69ea7c50db3febcb3097b73fe58ef97。存档 `Y-19-old-09910.txt` 第 13 行。

Fred van Kempen 在 Linux Journal 的访谈里自己说（访谈日期没有找到）：

> After some ugly flamish messages on the network, the original Linux NET author decided to quit the project, and I took over.

意思是：在网上一些难听的骂战之后，原来的 NET 作者决定退出，我接手了。

来源：Fred van Kempen，Linux Journal 访谈 Interview with Fred van Kempen，无日期，https://www.linuxjournal.com/node/2772。存档 `Y-12-lj-fred-van-kempen.txt` 第 77 行。

Ross 退出的月份只有一本书里有：Linux Network Administrators Guide 第 1.4 节写 1993 年 5 月（`Y-09-nag-linux-networking.txt`），没有当事人给的日期。0.99.10 的公告写网络代码主要由 Fred van Kempen 整理重写，驱动是 Donald Becker 的（`Y-19-old-09910.txt` 第 48 行）。tcp.c 从 `net/tcp/` 搬到 `net/inet/`，文件头作者栏第一个仍是 Ross Biro，第二个是 Fred（`Y-51-v09910-tcp-head.txt`）。2.2.0 的 CREDITS 里，Ross Biro 的条目写 Original author of the Linux networking code，Fred 的条目写 NET-2（`Y-72-credits.txt`）。

另外 BSD socket 接口那一层 `net/socket.c` 在 0.96a（标题日期写 1992-05-22，后面带问号）就进了内核，比网络代码早。0.99.10 里它的作者栏是 Orest Zborowski、Ross Biro、Fred N. van Kempen（`Y-50-v09910-socket-head.txt`）。这部分留给 §5。

### §4.2 1993 到 1996：Alan Cox 接手

net-2 之后接手修的是 Alan Cox。NET3-4-HOWTO（后来的文档，没有找到作者署名）说：Alan 提出拿 Fred 的 NET-2 去调试，让它稳定，Linus 裁决支持，并把 Alan 的代码放进标准内核（`Y-08-net3-howto-history.txt`）。这是三类资料，没有找到 1993 年当事人的帖子。

能直接看到的是 Linus 的发布说明。0.99.13（1993-09-19）提到困扰 net-2d 的 arp 包错误（`Y-20-old-09913.txt`）。0.99.14（1993-11-28）写网络 bug 修了很多，新网卡驱动来自 Alan Cox 和 Donald Becker 等人（`Y-21-old-09914.txt`）。0.99.15（1994-02-02）写 "Alan Cox is active in networking"（`Y-22-old-09915.txt`）。

同一时期 `net/inet/README` 的标题是 NET2Debugged 1.22，联系地址在 swan.ac.uk，也就是 Swansea 大学（`Y-65-v09913k-net-readme.txt`）。Alan 在 2.2.0 的 CREDITS 里自己写的任期是 Linux Networking (0.99.10->2.0.29)（`Y-72-credits.txt`）。

NET-2D 这个名字指谁，两份资料说得不一样：NAG 说 Net-2d 是 Fred 在 0.99.10 里的第一次公开发布，Alan 的版本叫 Net-2Debugged；HOWTO 里 NET-2D 是 Alan 的调试版（`Y-09-nag-linux-networking.txt`）。分不清，下面按源码里启动时打印的名字写。1.0（1994-03-14）打印 Swansea University Computer Society Net2Debugged [1.30]；1.1.4 起注释里有 SUCS NET3，1.1.56 起打印 TCP/IP for NET3.017。1.2.0（1995-03-07）打印 NET3.019；2.0.0（1996-06-09）打印 NET3.034（`Y-74-printk-names.txt`）。NAG 说他在 1.0 发布之后改名叫 Net-3，源码对得上：改名发生在 1.0 和 1.1.56 之间，具体哪一版没有逐版查。

这几年代码的规模：1.0 的 tcp.c 3725 行；1.2.0 的 tcp.c 5097 行，af_inet.c 1564 行，sock.c 从 1896 行变成 574 行（`Y-30-linecounts.txt`）。tcp.c 文件头的作者栏，1.0 列五个人，1.2.0 列十个人（`Y-27-v12-tcp-c-head.txt`），之后基本没再加人，改动的人记在改动记录栏里。1.3.0（1995-06-12）`net/inet` 改名 `net/ipv4`；1.3.62（1996-02-11）tcp.c 拆成 tcp.c、tcp_input.c、tcp_output.c、tcp_timer.c 四个文件，2.0.0 里四个文件共 5750 行。这两件是谁做的没有查到（`Y-79-first-appearances.txt`）。

### §4.3 为什么不直接用 BSD 的代码

常见的说法是：当时 BSD 的代码在打官司，所以没用。查到的当事人原话只有一处，Alan Cox 在 1999 年 8 月的一封邮件里，回答另一个人说 net-2 是拿数学模拟器跟 BSD 换来的栈：

> The stack is original, so stop doing down the work of Ross Biro and Don Becker.  It was done _from scratch_.  At the time it looked like *BSD was going to be killed by the AT&T lawsuit and we already knew the licenses were incompatible.

意思是：这个栈是原创的，是从零写的；当时看上去 BSD 要被 AT&T 的官司打死，而且已经知道许可证不兼容。

来源：Alan Cox，linux-kernel 邮件 Re: [offtopic] funny BSD people，1999-08-15，https://lkml.iu.edu/hypermail/linux/kernel/9908.2/0147.html。存档 `Y-10-lkml-9908-bsd.txt` 第 26 行。

这段话要这样读：它是事后七年的回忆；说的是 net-2debugged 的人的立场，不是 Ross Biro 的；他说了官司和许可证两个原因，没有提 USL 或 BSDi 的名字。同一封邮件里他还驳斥了数学模拟器交换的说法：Linus 给对方的是自己写的旧版浮点模拟代码（`Y-10-lkml-9908-bsd.txt` 第 24 行）。其余的旁证：Linus 在 0.99.10 的公告里说 net-2 "和 BSD 的发布版本无关"（`Y-19-old-09910.txt` 第 38 行）；同时期的 NET-2-HOWTO 说它是从零开发的，不是任何现有内核网络代码的移植（`Y-14-net2-howto.txt`，二类）；NAG 另提到 Matthias Urlichs 为 ISDN 驱动把一部分 BSD 网络代码放进过 Linux，这个项目后来没人维护（`Y-09-nag-linux-networking.txt`，三类）。没有找到的：Ross Biro 本人为什么选择自己写；Linus 本人就网络栈为什么不用 BSD 代码说过的话（找到的 1993 年访谈只谈了 386BSD，和网络代码无关，`Y-11-linus-meta-1993.txt`）。也没有证据显示 Linux 曾打算搬 BSD 代码后来又放弃。

### §4.4 1996 到 2005：重写的十年

2.1 开发期从 2.1.8（1996-11-09）到 2.2.0（1999-01-25）。这几年的 TCP 是几个人分头改的，下面是文件头和改动记录里能看到的署名，不是官方的模块分工。2.1.8 里 `tcp_ipv4.c` 从 tcp.c、tcp_input.c、tcp_output.c 里拆出来，IPv6 的 `tcp_ipv6.c` 也出现了，作者栏只有 Pedro Roque（`Y-33-v218-tcp-ipv6-head.txt`）。

2.2.0 的 tcp_input.c 改动记录里，Pedro Roque 一人名下有快速重传/恢复、两个接收队列、重发队列由 TCP 自己管、新的拥塞避免、首部预测。Eric Schenk 名下有慢启动、重复确认、延迟确认的修正（`Y-29-v22-tcp-input-head.txt`）。Eric Schenk 最早出现在 1.3.87 的 tcp.c（接收端糊涂窗口）。Andi Kleen 的 syncookies.c 在 2.1.44pre3 出现（2.1.44 是 1997-07-07），文件头写 Copyright (C) 1997 Andi Kleen、Based on ideas by D.J.Bernstein and Eric Schenk（`Y-75-v2144-syncookies-head.txt`）。David S. Miller 在源码里最早出现在 2.1.28（1997-03-03）的 sock.h、af_inet.c、raw.c 改动记录：New socket lookup architecture（`Y-79-first-appearances.txt`）。

Alexey Kuznetsov 和 Pedro Roque 比 2.1 开发期早得多：改动记录里 A.N.Kuznetsov 出现在 1.1.25 的 af_inet.c，Pedro Roque 出现在 1.1.38 的 ip.c。Kuznetsov 在 1.3.42（1995-11-16）重写路由，在 tcp.c 里加了路径 MTU 发现。1.1.25 和 1.2.0 的文件头里写的是缩写 A.N.Kuznetsov，和后来的 Alexey Kuznetsov 对得上，注释本身没有写全名（`Y-78-v1125-afinet-head.txt`）。Linus 在 2.1.90pre1 的公告里写了 Miller 的一件事。这一版在 2.1.89 和 2.1.90 之间，也就是 1998 年 3 月：2.1.89 的压缩包日期是 3 月 7 日，2.1.90 是 3 月 18 日（`Y-49-kernelorg-dir-v21.txt`）。

> I just put a pre-90 on ftp.kernel.org, and I'm happy to report that Davem seems to have found and fixed the TCP performance problem, which means that the code-freeze for 2.2 is going to go into effect shortly..

意思是：我刚把 pre-90 放上 ftp.kernel.org，高兴地报告 Davem 好像找到并修好了 TCP 性能问题，所以 2.2 的代码冻结很快就能开始。

来源：Linus Torvalds，2.1.90pre1 公告，1998 年 3 月（在 2.1.89 和 2.1.90 之间），https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=2e2d67a0849d48e38da4ec9be8ec699fe10a17b3。存档 `Y-76-old-pre90.txt` 第 11 行。

2.2.0 的 MAINTAINERS 里 IPv4/IPv6 一栏是 Miller、Kleen、Kuznetsov 三人（`Y-52-maintainers-old.txt`）。同一版里启动打印从 NET3 换成 NET4：2.2.0pre4 还是 TCP/IP for NET3.037，2.2.0pre5 起是 NET4: Linux TCP/IP 1.0 for NET4.0。谁改的、这个名字指什么，没有找到（`Y-74-printk-names.txt`）。

netdev 邮件列表的开设时间没有查到：2.0.0 的 MAINTAINERS 里没有，2.1.30（1997-03-26）里有，挂在 Miller 和 Eric Schenk 的条目下。地址从墨西哥 UNAM 的 nuclecu.unam.mx，到 2.3.43 时的 oss.sgi.com，再到 2.6.12 的 vger.kernel.org（`Y-70-git-maintainers-net.txt`）。

2.3.43（2000-02-10）加入 softnet。Miller 当天在 linux-kernel 发邮件，应 Linus 的要求说明驱动要怎么改：

> A major interface change for the networking drivers just occurred in 2.3.43-7 and at the request of Linus I'm going to post here a brief description of what needs to be done to fix up the drivers which are still not fixed.

意思是：网络驱动接口刚在 2.3.43-7 里发生大改，应 Linus 的要求，我发一份简短说明，讲还没改的驱动要怎么改。

来源：David S. Miller，linux-kernel 邮件 New network driver interface changes, README，2000-02-10，https://lkml.iu.edu/hypermail/linux/kernel/0002.1/0408.html。存档 `Y-39-miller-softnet-readme.txt` 第 18 行。

同一版的 `kernel/softirq.c` 文件头有一句署名为 ANK 的注释：

> Rewritten. Old one was good in 2.2, but in 2.3 it was immoral. --ANK (990903)

意思是：重写了。旧的在 2.2 里还行，在 2.3 里不合适。--ANK（1999-09-03）。

来源：署名 ANK，kernel/softirq.c 文件头注释，Linux 2.3.43，https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.43.tar.gz#kernel/softirq.c。存档 `Y-68-v2343-softirq-head.txt` 第 13 行。

ANK 和 Alexey Kuznetsov 的对应，凭据是上面说的更早文件头里的缩写；2.3.43 的 `net/core/dev.c` 作者栏里也有 Alexey Kuznetsov（`Y-35-v2343-dev-c-head.txt`）。没有找到哪份资料把 Miller、Kuznetsov 和 softnet 的分工直接写在一起。此后：2.4.0（2001-01-04）多出 tcp_minisocks.c（2.4.0-test7pre1 起）；2.4.20（2002-11-28）带进 NAPI，这是 LWN 的说法（`Y-47-lwn-2420.txt`，二类），NAPI 的作者没有查。2.6.0（2003-12-17）的 MAINTAINERS 里 IPv4/IPv6 一栏是 Miller、Kuznetsov、Pekka Savola、James Morris、Hideaki Yoshifuji，Kleen 已经不在。

### §4.5 2005 年以后：合入的人和写代码的人

内核的完整 git 历史从 2.6.12-rc2（2005 年 4 月）开始，下面的统计从这里起算（`Y-71-git-tcp-stats.txt`）。数的是 `net/ipv4/tcp*.c` 这组文件的非合并提交，按年份，按合入的人（把补丁最后放进主线的人）数。

| 年份 | 这组文件的提交数 | Miller 合入 | Kicinski 合入 |
|---|---|---|---|
| 2005 | 133 | 123 | 0 |
| 2015 | 242 | 237 | 0 |
| 2020 | 200 | 121 | 34 |
| 2023 | 187 | 82 | 69 |
| 2024 | 168 | 42 | 85 |
| 2025 | 190 | 14 | 134 |

2005 到 2018 年每年 Miller 都合入 88% 以上，2020 年起比例下降，2024 年起 Jakub Kicinski 超过 Miller。按这组文件看，交接在 2019 到 2024 年之间，没有找到宣布交接的原话。MAINTAINERS 里，Kicinski 在 5.5（2020-01-26）进通用栏，Paolo Abeni 在 5.17（2022-03-20），Eric Dumazet 在 5.18（2022-05-22），7.0 的通用栏是 Miller、Dumazet、Kicinski、Abeni 四人。IPv4/IPv6 栏里 Kuznetsov 在 5.11（2021-02-14）不见，加了 David Ahern（`Y-70-git-maintainers-net.txt`）。

按作者数，2010 到 2025 年除 2022 年外 Dumazet 每年都是这组文件作者数第一（2022 年 Kuniyuki Iwashima 60 个，Dumazet 48 个）。Dumazet 的第一个提交是 2005-06-22（2.6.13），用 cosmosbay.com 邮箱，改的是 net/socket.c 里去掉一次 strlen（`Y-53-git-dumazet-first.txt`）。他在这组文件的 1166 个提交里 1049 个用 google.com 邮箱。从 2010 年起又有几个人用 google.com 邮箱出现。下表是他们各自第一个提交的情况，Dumazet 用 google.com 邮箱的第一个提交也列在内：

| 人 | 第一个提交的日期 | 进哪一版 | 改的是什么 |
|---|---|---|---|
| Tom Herbert | 2010-03-16 | 2.6.35 | RPS，把收到的包按 CPU 分发 |
| Jerry Chu | 2010-08-27 | 2.6.37 | TCP_USER_TIMEOUT |
| Yuchung Cheng | 2010-09-24 | 2.6.36 | TSO 下丢包标记的修正 |
| Nandita Dukkipati | 2010-12-03 | 2.6.37 | 接收窗口初始化的修正（2010-12-20 的提交把默认初始接收窗口加到 10 个 MSS，进 2.6.38） |
| Neal Cardwell | 2011-11-16 | 3.3 | 用 DSACK 撤销拥塞窗口的缩减 |
| Eric Dumazet | 2012-04-16 | 3.4 | GRO 大包下的接收窗口增长 |

日期是提交的作者日期。这里的"Google 的人"只按邮箱域名判断，不代表提交时他们做的事是公司派的。Herbert 在 RPS 的提交说明里写的问题是：

> Problem statement: Protocol processing done in the NAPI context for received packets is serialized per device queue and becomes a bottleneck under high packet load.

意思是：问题是：收包在 NAPI 上下文里做的协议处理，每个设备队列内是串行的，包多时成了瓶颈。

来源：Tom Herbert，提交 rps: Receive Packet Steering，2010-03-16，https://github.com/torvalds/linux/commit/0a9627f2649a02bea165cfd529d7bcb625c2fcad。存档 `Y-55-git-herbert-rps.txt` 第 16 行。

### §4.6 版本和年份对照表

| 版本 | 发布日期 | 这一版和 TCP 有关的事 |
|---|---|---|
| 0.98 | 1992-09-29 | 第一次有 net/tcp/ 目录（后来叫 net-1），没编进标准映像 |
| 0.99.10 | 1993-06-07 | net-2：Fred van Kempen 重写，tcp.c 搬到 net/inet/ |
| 1.0 | 1994-03-14 | tcp.c 3725 行，启动打印 Net2Debugged [1.30] |
| 1.2.0 | 1995-03-07 | 打印 NET3.019，tcp.c 5097 行，af_inet.c 出现 |
| 1.3.42 | 1995-11-16 | Kuznetsov 在改动记录里：路由重写，路径 MTU 发现 |
| 1.3.62 | 1996-02-11 | tcp.c 拆成 tcp.c、tcp_input.c、tcp_output.c、tcp_timer.c |
| 2.0.0 | 1996-06-09 | 打印 NET3.034，四个 tcp 文件共 5750 行 |
| 2.1.8 | 1996-11-09 | tcp_ipv4.c 拆出，IPv6 的 tcp_ipv6.c 出现（Pedro Roque） |
| 2.1.28 | 1997-03-03 | Miller：新的 socket 查找 |
| 2.1.30 | 1997-03-26 | MAINTAINERS 里第一次有 netdev 邮件列表 |
| 2.1.44 | 1997-07-07 | 前后（2.1.44pre3）Andi Kleen 的 syncookies.c 出现 |
| 2.2.0 | 1999-01-25 | IPv4/IPv6 维护者三人；启动打印 NET4（2.2.0pre5 起） |
| 2.3.43 | 2000-02-10 | softnet：每个 CPU 一份收包数据，驱动接口大改 |
| 2.6.0 | 2003-12-17 | IPv4/IPv6 维护者五人 |
| 2.6.13 | 2005-08-28 | Dumazet 的第一个提交进这一版 |
| 2.6.34 | 2010-05-16 | 待办队列第一次有上限（Zhu Yi，Intel） |
| 2.6.35 | 2010-08-01 | RPS（Tom Herbert） |
| 2.6.37 | 2011-01-04 | TCP_USER_TIMEOUT（Jerry Chu） |
| 2.6.38 | 2011-03-14 | 默认初始接收窗口 10 个 MSS（Dukkipati） |
| 3.3 | 2012-03-18 | Neal Cardwell 的第一个提交 |
| 3.4 | 2012-05-20 | Dumazet 第一个 google.com 邮箱的提交 |
| 3.6 | 2012-09-30 | 定时器和路径 MTU 通知遇到程序占着时，改成放手时补做 |
| 4.14 | 2017-11-12 | 删除 prequeue（Florian Westphal） |
| 6.7 | 2024-01-07 | 确认推迟到程序放手时再发 |
| 7.0 | 2026-04-12 | 第三篇实验用的内核 |

日期的凭据：0.98 到 1.0 用提交标题自带的日期（`Y-17-old-098.txt`、`Y-19-old-09910.txt`、`Y-20-old-09913.txt`、`Y-24-linus-10-announce.txt`）；1.0 的日期取 Linus 发布帖的 14 日，kernel.org 压缩包是 13 日。1.2.0 到 2.4.20 用 kernel.org 目录页上压缩包的日期（`Y-02-kernelorg-dir-v12.txt`、`Y-48-kernelorg-dir-v13.txt`、`Y-03-kernelorg-dir-v20.txt`、`Y-49-kernelorg-dir-v21.txt`、`Y-04-kernelorg-dir-v22.txt`、`Y-05-kernelorg-dir-v23.txt`、`Y-06-kernelorg-dir-v24.txt`），这几版大多没有发布邮件对照；2.2.0 另有 LWN 周报（`Y-43-lwn-19990128.txt`），2.4.0 另有 Linus 的邮件（`Y-42-lwn-linus-240.txt`）；1.2.0 的压缩包是 7 日，Linus 的帖子是 8 日。2.6.0 用 Linus 的邮件（`Y-40-lwn-linus-260-mail.txt`）。2.6.12 起用 git 标签日期（`Y-62-git-tag-dates.txt`）。2.6.34 起的几行里，待办队列、3.6、4.14、6.7 的内容见 §9。

### §4.7 这些人在后面哪几节出现

下表是十二节写完以后回头数的：某个人的名字出现在哪几节时间表的"谁"一栏里。

| 人 | 主要年份 | 在后面哪几节的时间表里出现 |
|---|---|---|
| Ross Biro | 1992 到 1993 | §5、§6、§10 到 §15：这几节"最早的样子"都是他那一版 |
| Fred van Kempen | 1993 | 没有署他名的改动 |
| Alan Cox | 1993 到 1996（至 2.0.29） | §6（"上一次命中"的缓存）、§7（缓冲区格式）、§8（队列上限 100 加到 300）、§15 |
| Pedro Roque | 1.1.38 起，2.1 开发期 | §11、§12（重复确认触发的重发和恢复） |
| Eric Schenk | 1.3.87 起，2.1 开发期 | §10（第一份 cookie 补丁）、§11 |
| Andi Kleen | 1997 到 2.6.0 前 | §7（容器和数据分开分配）、§10（cookie 进主线、握到一半的单独上限） |
| Alexey Kuznetsov | 1.1.25 起，到 5.10 在 MAINTAINERS 里 | §8（软中断、轮询收包）、§9（prequeue）、§16（网卡帮忙拆包） |
| David S. Miller | 1997 到 2023 前后 | 十二节都提到他；除 §9 外，十一节的时间表里有他署名的改动 |
| Ingo Molnar | 见右边两节 | §7（文件内容不拷贝直接发）、§8（软中断交给内核线程） |
| Arnaldo Carvalho de Melo | 见右边两节 | §5（连接记录按层拆开）、§7（容器缩小） |
| Stephen Hemminger | 见右边两节 | §8（处理预算从队列上限里分出来）、§12（拥塞算法做成可替换的） |
| Herbert Xu | 见右边一节 | §16（GSO、GRO） |
| Tom Herbert | 2010 | §16（RPS、RFS、XPS） |
| Jerry Chu | 2010 起 | §11（程序自己定多久放弃）、§14（握手重发的间隔） |
| Yuchung Cheng | 2010 起 | §11（五行）、§13、§14 |
| Nandita Dukkipati | 2010 起 | §11（超时前的试探性重发）、§12（起步 10 个包） |
| Neal Cardwell | 2011 起 | §12（BBR） |
| Eric Dumazet | 2005 起，2010 年后每年作者数第一 | §6、§9 到 §16，共九节 |
| Martin KaFai Lau | 见右边两节 | §6（监听表按地址加端口）、§12（算法可以用 BPF 写） |
| Florian Westphal | 见右边两节 | §9（删 prequeue）、§10（cookie 带回选项） |
| Jakub Kicinski | 2020 起 | 没有署他名的改动；他是合入的人（§4.5） |

这些人写的，是第三篇里每一个零件的来历。从程序最先碰到的那一层讲起：它调用的 socket 接口，是从哪来的？

## §5 socket 接口，和 fd 到连接记录中间的两个对象

先说结论：接口是 1983 年 4.2BSD 定的：创建 socket 时拿到一个小整数，之后都用它。Linux 1992 年 5 月（0.96a）照着写，只有 socket 一个对象，放在 128 项的固定数组里；1992 年 9 月（0.98）Ross Biro 带来第二个对象 sock。此后 socket 换了三次存放的地方，sock 在 2002 到 2005 年从大结构拆成一层套一层。为什么要两个对象，没有找到当事人的说法。

第三篇 §2.1 讲的是它现在的样子：fd 指着 file，file 指着 socket，socket 指着 sock，三个对象各管一件事，sock 比 fd 活得久（C7·进程不一定在场）。这一节讲这条链是怎么一节一节接起来的。

![§5 示意图：从 4.2BSD 的三个对象到 Linux 7.0 的一层套一层，四个时期](pics/04-evo-a.svg)

### §5.1 最早的样子

接口的源头是 1983 年的 4.2BSD（伯克利计算机系统研究组，作者是 Samuel Leffler、Robert Fabry、William Joy）。他们为什么要新做一套，在 IPC Primer（讲进程间通信的说明文档）的引言里写了：之前把进程间通信绑在文件系统上的尝试评价不好。

> Earlier attempts at extending the ipc facilities of UNIX have met with mixed reaction. The majority of the problems have been related to the fact these facilities have been tied to the UNIX file system; either through naming, or implementation. Consequently, the ipc facilities provided in 4.2BSD have been designed as a totally independent subsystem.

意思是：以前扩展 UNIX 进程间通信的尝试评价不一，多数问题是因为这些功能在命名上或实现上和 UNIX 文件系统绑在一起，所以 4.2BSD 把 ipc 做成一个完全独立的子系统。

来源：Leffler、Fabry、Joy，A 4.2BSD Interprocess Communication Primer（文件里是 DRAFT，没有日期），https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/doc/ipc/1.t。存档 `A-02-bsd42-ipc-primer-intro.txt` 第 43 到 48 行。

内核里的实现有三层：socket 管接口，inpcb（互联网协议共用的控制块）存地址和端口，tcpcb（TCP 的控制块）存 TCP 自己的状态。从 fd 走到 TCP 的记录要经过 file、socket、inpcb、tcpcb 四步。建 TCP 的 socket 时，先给 socket 分配 inpcb，再给 inpcb 分配 tcpcb：

> error = in_pcballoc(so, &tcb);
> [...]
> tp = tcp_newtcpcb(inp);

意思是：先给 socket 分配 inpcb，再给这个 inpcb 分配 tcpcb。

来源：4.2BSD 的 tcp_usrreq.c，https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/src/sys/netinet/tcp_usrreq.c。存档 `A-14-bsd42-tcp-usrreq-c.txt` 第 318 到 322 行。

Linux 里最早的 socket 代码在 0.96a（1992 年 5 月，提交标题写的是 May 22, 1992，后面带两个问号），文件头没有署名，没有找到是谁写的。它用的是 BSD 的系统调用名字，只有 socket 这一个对象，没有 sock。所有 socket 放在一个固定大小的数组里，大小旁边留了一句话：

> #define NSOCKETS 128 /* should be dynamic, later... */

意思是：128 项，注释说以后应该改成动态的。

来源：Linux 0.96a 的 net/kern_sock.h，https://cdn.kernel.org/pub/linux/kernel/Historic/old-versions/linux-0.96a.tar.gz#net/kern_sock.h。存档 `A-15-v096a-kern-sock-h.txt` 第 8 行。

这个版本的 socket 通过一个指向 inode 的指针和文件接上，里面的 `data` 是协议私有数据的不透明指针，当时用到的只有本机进程间通信（AF_UNIX）。同一个文件里已经有 `sys_socketcall`：所有 socket 调用共用这一个系统调用入口，第一个参数选做哪一种。

第二个对象在 0.98（1992-09-29）出现。这一版第一次带上 TCP/IP 的网络代码，写这套代码的 Ross Biro 在 net/tcp/sock.h 里写了第一个 struct sock，开头就是一句自我批评：

> /* This structure really needs to be cleaned up. Most of it is for tcp, and not used by any of the other protocols. */

意思是：这个结构需要清理，里面大部分是给 TCP 用的，别的协议用不上。

来源：Ross Biro，Linux 0.98 的 net/tcp/sock.h 注释，1992-09-29，https://cdn.kernel.org/pub/linux/kernel/Historic/v0.98/linux-0.98.tar.gz#net/tcp/sock.h。存档 `A-18-v098-tcp-sock-h.txt` 第 6 到 7 行。

创建 sock 时，它被挂在 socket 的 `data` 上，等待队列借用 socket 的那一个。sock 这一边没有指回 socket 的指针。这样 Linux 一开始就是两个对象：socket 管接口，sock 管协议；BSD 的 inpcb 和 tcpcb 两个角色并成了 sock 一个结构。当时是不是有意这样选，没有找到说明。

### §5.2 出了什么事

为什么 socket 和 sock 不合成一个，没有找到：源码注释、提交说明、邮件里都没有人解释。7.0 的注释只说 sock 是"和具体网络协议无关的内部 socket 表示"，是描述，不是原因。能找到的是这套结构先后碰到的几件具体麻烦，最要紧的是 sock 里什么都往里塞。

0.98 里 Biro 自己写下"需要清理"，到 2.0 同一句话原样还在。1996-11-09（2.1.8）的 sock.h 里有一份设计草图，打算先放内存和回调，再分三个联合体：链路层专属（netrom、ax_25）、网络层专属（ipv4、ipv6、ipx）、传输层专属（tcp、udp、spx）。到 2.4.0（2001-01-04），sock 里仍然带着传输层那个联合体，TCP 的字段在里面。拆开要等到 2002 年，下面 §5.3 讲。

其余几件各有各的起因：要从 sock 找回 socket、socket 放在固定数组里不够用、要加新协议，放在 §5.3 各次改动里讲。

### §5.3 怎么一步步改成现在这样

#### 1993 年：sock 里第一次有指回 socket 的指针（0.99.13k）

改之前，只有 socket 能找到 sock，从 sock 出发找不到它所属的 socket；改之后，sock 里多了一个指回去的指针。0.99.13k 在 0.99.13（1993-09-19）和 0.99.14（1993-11-28）之间，没有确切日期，提交是后来补的导入，没有作者，也没有说明。唯一的线索是字段旁边的注释：

> /* identd */
> struct socket *socket;

意思是：注释只有一个词 identd，字段是指向 socket 的指针。

来源：Linux 0.99.13k 的 net/inet/sock.h，历史提交 Import 0.99.13k，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=1378a434dd1f719f5100aa6c5f923fbc085c680b。存档 `A-20-v09913k-sk-socket-backptr.txt` 第 10 到 11 行。

identd 是一个按连接查"这条连接属于哪个用户"的服务，从注释看，指针是给它用的，没有找到加指针的人写的说明。这个字段后来改名 sk_socket，2.6.0（2003-12-17）的注释里仍然写着"identd 和报告 IO 信号"。

#### 1995 年：socket 从固定数组搬进 inode（1.1.79 到 1.1.81）

改之前，所有 socket 放在 128 项的固定数组里，数组满了就建不出新的 socket，从文件反查 socket 时，对不上还要把整个数组扫一遍；改之后，socket 先放进按需申请的链表，再直接放进 inode 里，不再单独分配。1.0（1994-03-14）里 inode 已经有指向 socket 的指针，指针和数组对不上时内核打印 stale inode->i_socket pointer，再去扫数组。1.1.79 把数组换成向内核申请的链表，每次最多申请 16 个，总数有上限 maxnsockets；1.1.81（1995 年 1 月）把 socket 放进 inode 里联合体的 socket_i 成员，不再单独分配。

这几次提交都只有 Import 的标题，没有作者，没有说明，起因没有找到。能看到的只有 0.96a 留下的那句"应该改成动态"。1.1.81 的代码里，socket 里还保留了指回 inode 的指针：

> struct socket socket_i;
> [...]
> sock = &inode->u.socket_i;

意思是：socket 是 inode 里联合体的 socket_i 成员，从 inode 里直接取出来。

来源：Linux 1.1.81 的 include/linux/fs.h 和 net/socket.c，https://cdn.kernel.org/pub/linux/kernel/v1.1/linux-1.1.81.tar.gz#include/linux/net.h+include/linux/fs.h+net/socket.c。存档 `A-22-v1181-socket-in-inode.txt` 第 56 行、第 78 行。

#### 1996 到 2000 年：接线收进函数，socket 挂到专门的文件系统（2.1.15 到 2.4.0-test3pre3）

改之前，socket 里指向协议数据的指针是个不透明的指针，把 socket、sock、fd 接起来的几行代码写在各自创建的地方；改之后，这个指针直接指向 sock，接线分两次各收进一个函数，最后 socket 的 inode 挂在专门的文件系统 sockfs 上。

2.1.15（1996-12-12）把这个指针换成指向 sock 的类型；2.1.22（1997-01-23）把 sock 和 socket 互相指的两行放进同一个函数，创建 INET 的 sock 时调用它。2.3.15pre3（1999-08-25 之前）把给 socket 分配 file、占一个 fd、装进进程的 fd 表这几步也收进一个函数；2.4.0-test3pre3（2000-06-24 到 07-10 之间）里 socket 的 inode 挂在新的文件系统 sockfs 上。

这四次提交都只有导入标题，作者和理由没有找到。常见的说法是 sockfs 在 2.3.99 加的，查到的是：2.3.99pre7-2 里只有一句提到它的注释，文件系统本身在 2.4.0-test3pre3 才有。

#### 2002 年：socket 从 inode 里拿出来，和 inode 并排放（2.5.4 前后）

改之前，socket 是 inode 联合体里的一个成员，联合体的大小由最大的成员决定，每个 inode 都要为它留地方；改之后，socket 和 inode 并排放在同一块内存里，需要时互相换算。2002-02-05，Alexander Viro 的一次提交里写了一句：

> more inode->u trimming - socket_i is killed.

意思是：再削减一点 inode 的联合体 u：socket_i 去掉了。

来源：Alexander Viro，[PATCH] (1/2) inode trimming，2002-02-05，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=628561a60392ef1e0887fa1b2157004490497126。存档 `A-33-bk-viro-socket-i-killed.txt` 第 13 行。

提交说明只有这一句，没有写理由。从标题"inode trimming"看，目的是缩小联合体，这是从标题推的，不是原话。2.6.0（2003-12-17）里这对结构的定义是 socket_alloc，里面依次放 socket 和 inode，两者用地址换算互相找到。

#### 2002 年：协议专属的部分从 sock 里拆出去（2.5.4）

改之前，sock 里按链路层、网络层、传输层各留一个联合体，不管用哪种协议，每个 sock 都背着所有协议的字段；改之后，sock 里只留各协议共有的部分，各协议的专属字段放在自己的结构里，各自用自己的内存缓存。2002-02-10，David S. Miller 提交了这一次改动，提交说明里写明做事的人是 Arnaldo Carvalho de Melo：

> Split protocol specific information out from struct sock.
> Work done by Arnaldo Carvalho de Melo.

意思是：把协议专属的信息从 struct sock 里拆出去。这项工作是 Arnaldo Carvalho de Melo 做的。

来源：David S. Miller，提交说明，2002-02-10，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=e210f5c42ee46545f3b34076bc4e5f9af1f9589a。存档 `A-34-bk-split-sock-2002.txt` 第 11 到 12 行。

拆完以后，TCP 的记录叫 tcp_sock，里面依次放着 sock、互联网协议共有的部分、TCP 自己的部分，头上有一句警告：不要改 tcp_sock 里成员的次序。提交说明里没有写拆分前后 sock 变小了多少，也没有找到这类数字。

#### 2003 到 2005 年：各层统一成一层套一层，为 DCCP 让路（2.5.70 前后到 2.6.14）

改之前，TCP 的记录由 sock 加几个各自独立的小结构拼成，各种协议的记录布局各抄一份；改之后，每一层的第一个成员就是上一层，同一块内存可以按不同层的类型去读。Melo 前后分四次做完。

2003-06-04，他让 sock 和 TIME_WAIT 连接用的小记录共用一个头 sock_common，同时给 sock 的成员统一加上 sk_ 前缀。2004-09-13 的提交把各协议自己的内存缓存做成通用的，提交说明里点了名：

> With this patch we get two new slabcaches, for sctp socks, that previously were being allocated on the default, that was tcp[6]_sock, i.e. wasting 288 bytes per sock in the IPv4 case and 256 bytes for the IPv6 version, this is in preparation for DCCP (or any other new protocol :) ).

意思是：这个补丁给 sctp 的 sock 加了两个新的内存缓存。以前它们用默认的缓存，也就是 tcp[6]_sock 的，IPv4 下每个 sock 白占 288 字节，IPv6 下 256 字节；这是为 DCCP（或者别的新协议）做准备。

来源：Arnaldo Carvalho de Melo，[NET] generalise per protocol slab cache handling，2004-09-13，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=c531454e26c39d77c721ee59d04bbe1dc0cca119。存档 `A-36-bk-slab-per-proto.txt` 第 13 到 16 行。

2004-12-27 和 28 日，互联网协议共有的小结构改叫 inet_sock，成了每层的第一个成员；TCP 自己的小结构并进 tcp_sock，提交说明是"不需要两个结构"。2005-08-09 写成（08-29 由 David S. Miller 提交，进 2.6.14，2005-10-27 发布）的提交又拆出一层，叫 inet_connection_sock，装各种"面向连接"的协议共用的成员：

> This creates struct inet_connection_sock, moving members out of struct tcp_sock that are shareable with other INET connection oriented protocols, such as DCCP, that in my private tree already uses most of these members.

意思是：这个提交创建 struct inet_connection_sock，把 tcp_sock 里能和其它面向连接的 INET 协议（比如 DCCP）共用的成员搬出来；作者私人树里的 DCCP 已经用到其中大部分。

来源：Arnaldo Carvalho de Melo，[NET]: Introduce inet_connection_sock，2005-08-09（作者日期），https://github.com/torvalds/linux/commit/463c84b97f24010a67cd871746d6a7e4c925a5f9。存档 `A-39-git-inet-connection-sock.txt` 第 13 到 16 行。

常见的说法是 sock 的拆分是 Melo 在 2004 到 2005 年做的，起因是要加 DCCP。查到的是：第一刀在 2002-02（见上），起因在 2004-09 和 2005-08 两次提交说明里点了 DCCP。7.0（2026-04-12）里从里到外是 sock_common、sock、inet_sock、inet_connection_sock、tcp_sock，每一层的第一个成员就是上一层；fd 到 socket 这一步是 file 的 `private_data` 直接指着 socket。

#### 2015 年：32 位 x86 加上直接的 socket 系统调用（4.3）

改之前，32 位 x86 上所有 socket 调用都挤在同一个系统调用入口里，参数是用户空间的一块数组；改之后，bind、connect 这些各有自己的系统调用号。2.4.0（2001-01-04）里 i386 和 ppc 只有那个总入口 socketcall，Alpha、sparc、ia64、mips 已经有独立的号（Alpha 从 1.3.11 起）。x86-64 没有 `socketcall`，这一点提交说明里写了。Andy Lutomirski 2015-07-14 写成，07-21 提交，进 4.3（2015-11-01 发布）：

> On x86_64, there's no socketcall syscall; instead all of the socket calls are real syscalls. [...] This will enable seccomp to filter socket calls (for new userspace only, but that's fine for some applications) and it will provide a tiny performance boost.

意思是：x86_64 上没有 socketcall，所有 socket 调用都是真正的系统调用。[...] 这样 seccomp（按系统调用号过滤程序能做的事）能过滤 socket 调用（只对新的用户态程序有效，对有些应用够了），还能带来很小的性能收益。

来源：Andy Lutomirski，x86/entry/syscalls: Wire up 32-bit direct socket calls，2015-07-14（作者日期），https://github.com/torvalds/linux/commit/9dea5dc921b5f4045a18c63eb92e84dc274d17eb。存档 `A-53-git-x86-32-direct-socket.txt` 第 13 到 18 行。

那个总入口为什么留出来，0.96a 的注释里有说法，见 §5.4。

### §5.4 没走的路

- STREAMS 是 AT&T 的一套把通信做成可叠加的处理层的办法，配套的 TLI 是它的编程接口。0.96a 里最早的作者打算把 socket 重写成 streams，留了一层间接。后来没做，没有找到他为什么放弃。
- 1996-06，Alan Cox 回复一位想要 STREAMS 的人，说他认为的网络专家都说 STREAMS 慢得多，并引了 Van Jacobson 的话"我同意你的结论，STREAMS 很糟"，这是转引，不是 Jacobson 本人的帖子。
- 1997-05 有人问为什么 STREAMS 不进主线，说记得 Linus 反对过但想不起为什么。Alan Cox 回答：不会进，因为别人可能会误用，真正适合用 STREAMS 的地方很少。Linus 本人关于 STREAMS 的话，没有找到。
- BSD 的三个对象。Linux 一开始就并成两个，没有找到谁讨论过这个选择。

0.96a 里留着的那句注释，说明了为什么所有 socket 调用共用一个入口：

> * system call vectors. since i want to rewrite sockets as streams, we have
> * this level of indirection. not a lot of overhead, since more of the work is
> * done via read/write/select directly

意思是：系统调用向量。因为我想把 socket 重写成 streams，所以留出这一层间接；开销不大，因为大部分工作是通过 read、write、select 直接做的。

来源：Linux 0.96a 的 net/socket.c 注释，作者在文件里没有署名，https://cdn.kernel.org/pub/linux/kernel/Historic/old-versions/linux-0.96a.tar.gz#net/socket.c。存档 `A-16-v096a-socket-c.txt` 第 200 到 202 行。

1998-06，Alan Cox 又在邮件里给出了他的看法：

> Streams are technical very flawed and not a good thing to put in a kernel.

意思是：Streams 在技术上有严重缺陷，不适合放进内核。

来源：Alan Cox，Streams and Linux，linux-kernel 邮件，1998-06-29，https://lkml.indiana.edu/hypermail/linux/kernel/9806.3/0997.html。存档 `A-52-lkml-9806-streams-and-linux.txt` 第 36 行。

同一封邮件里他说 Alexey Kuznetsov 写了一个完整的、全在用户空间、基于 socket 的 TLI 模拟（同一存档）。2.2.0（1999-01-25）的 struct socket 里留着一个 `tli` 字段，2.4.0 里没有了。

### §5.5 留下的遗憾

- sock 肥了十年。Biro 1992 年自己写"需要清理"，2.0 里原样还在，2.4.0 里 sock 仍带着传输层的联合体，第一刀要到 2002 年。
- 为什么是两个对象，到今天没有找到当事人的解释。7.0 的注释只描述两个结构各是什么。
- socket 的位置前后换了四次：固定数组、按需申请的链表、inode 里的联合体、和 inode 并排。1.1.81 的代码里留着一句注释，说 socket 里指回 inode 的指针本来可以用指针算术代替，没有说为什么留着。
- 作者和理由。从 0.96a 到 2.4.0 的这一串改动，提交都只有导入标题，没有作者，没有说明，1995 年 6 月以前也没有邮件存档可查。

### §5.6 时间表

| 时间 | 内核版本 | 谁 | 改了什么 | 凭据 |
|---|---|---|---|---|
| 1983-07 | 无（4.2BSD） | Samuel Leffler、Robert Fabry、William Joy（伯克利） | 接口定下来；内核里三个对象：socket、inpcb、tcpcb | `A-02-bsd42-ipc-primer-intro.txt`、`A-04-bsd42-netimpl-title.txt`、`A-09-bsd42-socketvar-h.txt`、`A-10-bsd42-in-pcb-h.txt`、`A-14-bsd42-tcp-usrreq-c.txt` |
| 1992-05 | 0.96a | 没署名 | 照 BSD 的名字写 socket 接口；socket 放 128 项固定数组，用 inode 指针连到文件 | `A-15-v096a-kern-sock-h.txt`、`A-16-v096a-socket-c.txt` |
| 1992-09-29 | 0.98 | Ross Biro | 第一个 struct sock，socket 通过 `data` 指向它 | `A-18-v098-tcp-sock-h.txt`、`A-19-v098-tcp-sock-c.txt` |
| 1993 下半年 | 0.99.13k | 没查到 | sock 里第一次有指回 socket 的指针，注释 identd | `A-20-v09913k-sk-socket-backptr.txt` |
| 1994-03 到 1995-01 | 1.0 到 1.1.81 | 没查到 | inode 里有指向 socket 的指针（1.0）；链表（1.1.79）；socket 放进 inode（1.1.81） | `A-21-v10-net-h-socket-c.txt`、`A-23-v1180-socket-c-kmalloc-pool.txt`、`A-22-v1181-socket-in-inode.txt` |
| 1996-12 到 1997-01 | 2.1.15 到 2.1.22 | 没查到 | `data` 换成 `sk`；sock 和 socket 互指的接线收进一个函数 | `A-25-v22-socket-sock-structs.txt`、`A-26-v22-sock-init-data.txt`、`A-44-old-first-appearances.txt` |
| 1999-08 到 2000-07 | 2.3.15pre3 到 2.4.0-test3pre3 | 没查到 | fd 的接线收进一个函数；socket 的 inode 挂在 sockfs 上 | `A-27-v23-15pre3-sock-map-fd.txt`、`A-28-v24-test3pre3-sockfs.txt` |
| 2002-02-05 | 2.5.4 前后 | Alexander Viro | socket 从 inode 的联合体里拿出来 | `A-33-bk-viro-socket-i-killed.txt`、`A-32-bk-v260-socket-sock-structs.txt` |
| 2002-02-10 | 2.5.4 | David S. Miller 提交，Arnaldo Carvalho de Melo 做 | 协议专属部分从 sock 里拆出去，各协议用自己的内存缓存 | `A-34-bk-split-sock-2002.txt` |
| 2003-06-04 | 2.5.70 前后 | Arnaldo Carvalho de Melo | sock 和 TIME_WAIT 小记录共用头 sock_common，成员统一加 sk_ 前缀 | `A-35-bk-sock-common.txt` |
| 2004-09 到 12 | 2.6.9-rc1 前后到 2.6.10 前后 | Arnaldo Carvalho de Melo | 各协议的内存缓存通用化；inet_sock；tcp_opt 并进 tcp_sock | `A-36-bk-slab-per-proto.txt`、`A-37-bk-inet-sock.txt`、`A-38-bk-tcp-sock-merge.txt` |
| 2005-08-09 写成，08-29 提交 | 2.6.14（2005-10-27） | Arnaldo Carvalho de Melo | inet_connection_sock，和 DCCP 共用面向连接的成员 | `A-39-git-inet-connection-sock.txt`、`A-40-git-dccp-initial.txt` |
| 2015-07-14 写成，07-21 提交 | 4.3（2015-11-01） | Andy Lutomirski | 32 位 x86 加直接的 socket 系统调用 | `A-53-git-x86-32-direct-socket.txt`、`A-44-old-first-appearances.txt` |
| 2026-04-12 | 7.0 | 多人 | fd 到 file、socket、sock 的链；sock 嵌在 inet_sock、inet_connection_sock、tcp_sock 里 | `A-41-v70-net-socket-c.txt`、`A-43-v70-sock-nesting.txt` |

### §5.7 和硬条件对一下

| 哪次改动 | 当时出了什么事 | 对上哪条硬条件 |
|---|---|---|
| 0.98 的 sock | TCP 的全部状态要有个地方放，而且程序关掉 fd 后它还得在（这是第三篇 §2.1 的说法；作者有没有这样想，没找到说明） | C7·进程不一定在场 |
| 0.99.13k 的指回指针 | identd 要按连接查所属用户，从注释看是这样 | 不是八条里的哪一条，是内核里另一个服务要用 |
| 1.1.79 到 1.1.81 的存放 | 128 项数组不够，起因没找到作者的说明 | 不是八条里的哪一条，起因没查到 |
| 2002 到 2005 的拆层 | sock 带着所有协议的字段；新协议（DCCP）要加 | 不是八条里的哪一条，是用法变了：不止 TCP 一种协议 |
| 2015 的直接系统调用 | seccomp 要能按调用号过滤 socket 调用 | 不是八条里的哪一条，是新的安全用法 |

这个零件要对付的硬条件，从第一版到现在没有变：始终是连接的记录不能放在程序里，程序走了它还要在（C7·进程不一定在场）。这是从第三篇 §2.1 的实测和这一节的结构对出来的，没有找到作者这样说。变的是对象怎么放：socket 的存放换了四次，sock 从一个大结构拆成一层套一层，起因都是内核里加了新的东西，不是八条里的任何一条。

这一节可以带走的做法：先把所有字段放在一个结构里，等第二个使用者出现再按层拆。这一节里出现了一次：sock 从 1992 年堆到 2002 年才开始拆，2004 和 2005 年的提交说明里点名的起因是要加 DCCP。另一条是把分散的接线收进一个函数：sock 和 socket 互指的接线、fd 的接线，各在一次改动里收进了一个函数（见 1996 到 2000 年）。

程序从 fd 走到连接记录的路讲完了：fd 到 file，到 socket，到 sock。包从网卡上来，手里只有源地址、源端口、目的地址、目的端口四个数，靠什么找到同一份记录？

## §6 包怎么找到连接记录

先说结论：Linux 最早的网络代码（0.98，1992 年）只按本地端口一个数找格子，64 格，格子里挨个比；1997 年 3 月（2.1.28）David S. Miller 重写，改成按四个数算格子，已建立的连接和正在 listen 的记录分成两张表。之后被三类事逼着改：伪造地址把所有连接挤进同一格（2003 到 2013 年，散列加了开机随机数），多个 CPU 争同一把锁（1999 年每格一把读写锁，2008 年读的时候完全不加锁），一个进程在很多地址上 listen（2017 年监听表改按端口加地址）。今天（7.0）表按内存大小在开机时定，读的时候不加锁。

第三篇 §2.2 讲的是它现在的样子：包里只有四个数，内核拿它们算出格子号去找连接记录；握手的第一个包还没有连接，先按"目的地址加目的端口"找 listen 的记录，找不到再按"任意地址加目的端口"找。这一节讲这套做法是什么时候、被什么事逼着变成这样的。

![§6 示意图：查找表从 1992 年到 7.0 的四个时期](pics/04-evo-b.svg)

### §6.1 最早的样子

先说为什么需要这张表：因为一台机器上有很多连接，包到了要分得清是给哪一条的（C8·一台机器上很多程序）；包里没有 fd，只有四个数；要解决的是凭这四个数找到记录；所以内核维护一张全机共用的哈希表（把一组数算成一个格子号，到格子里找；格子也叫桶）。打个类比：这像数据库里对四个列建的联合哈希索引，四个数是索引的键，连接记录是那一行；格子里挂的那条链，相当于哈希冲突后的溢出链。

Linux 里最早的样子在 0.98（1992-09-29），文件头署名 Ross Biro（存档 `B-01-v098-get-sock.txt`）。数组是固定的 64 格，只用本地端口的低 6 位选格子，格子里是一条链表，沿着链表一个个比对方地址、对方端口和本机地址。注释里写着数组大小：`#define SOCK_ARRAY_SIZE 64`（`B-01-v098-get-sock.txt` 第 33 行）。查找函数里的那一行：

> for (s=prot->sock_array[num&(SOCK_ARRAY_SIZE-1)]; s != NULL; s=s->next)

意思是：用本地端口的低 6 位找到数组里的格子，再沿链表一个个看。

来源：Ross Biro，Linux 0.98 `net/tcp/sock.c`，提交 "Linux-0.98 (September 29, 1992)"，https://cdn.kernel.org/pub/linux/kernel/Historic/old-versions/#linux-0.98:net/tcp/sock.c。存档 `B-01-v098-get-sock.txt` 第 66 行。

1.0（1994-03-14）仍是 64 格，`get_sock()` 一样（`B-02-v10-get-sock.txt`）。1.3.0（1995-06-12）里文件头的改动记录多了一行：

> Alan Cox	:	Cache last socket.

意思是：Alan Cox 加了"缓存上一个 socket"，收包时先比上一次命中的那条，对上就不用查链表。

来源：Alan Cox，Linux 1.3.0 `net/ipv4/tcp.c` 文件头，https://cdn.kernel.org/pub/linux/kernel/v1.3/linux-1.3.0.tar.gz#net/ipv4/tcp.c。存档 `B-04-v130-last-hit-cache.txt` 第 9 行。

2.0（1996-06-09）把数组扩到 256 格，缓存还在（`B-03-v20-get-sock.txt`）。这个办法是从 BSD 借来的：4.3BSD-Tahoe（1988）只有一条链表，从头挨个比；4.3BSD-Reno（1990）加了一格"上一次命中"的缓存（`B-25-bsd43tahoe-in-pcblookup.txt`、`B-26-bsd43reno-tcp-last-inpcb.txt`）。0.98 的 `get_sock()` 函数体里没有锁；当时的并发情形这一节没有展开查，不下结论。

### §6.2 出了什么事

压力有五种，来得很分散，没有哪一件是一次性的大事。

第一种是连接多了。只按端口分格，80 端口上所有连接都落在同一格，挨个比。1997 年 Miller 在重写补丁的邮件里给了一个测量，这是那次改动唯一的数字：

> connection latencies went down by 100usec on my 133MHZ hypersparc test

意思是：在他那台 133 MHz 的 hypersparc 测试机上，建连延迟降了 100 微秒。

来源：David S. Miller，"Socket hashing patches, 5th and final installment"，linux-kernel，1997-03-03，https://lkml.iu.edu/hypermail/linux/kernel/9703.0/0068.html。存档 `B-33-lkml-9703-sockhash-5th.txt` 第 41 行。

第二种是有人专门造假地址，让所有连接落进同一格（2007 年的事见 §6.3，2008 和 2013 年各又出过一次）。第三种是多个 CPU 争锁（§6.3 的 1999 和 2008 年）。第四种是一个进程在很多地址上 listen，监听表退化成一条长链（§6.3 的 2017 年）。第五种是一台机器上有大量连接，拖慢同机其他网络命名空间（隔离用的独立网络环境）里的程序：2022 年 Kuniyuki Iwashima 在一台 EC2 c5.24xlarge 上，格子 524288 个，另一个命名空间里放 24Mi 个空闲连接（平均链长 48），iperf3 的带宽从 50.7 降到 45.1 Gbps；格子减到 131072、连接放到 48Mi（链长 384）时降到 25.0 Gbps（`B-23-git-per-netns-ehash.txt`）。

### §6.3 怎么一步步改成现在这样

#### 1997 年：按四个数算格子，已建立的连接和正在 listen 的记录分成两张表（2.1.28）

改之前，80 端口上所有连接挤在一个格子里挨个比；Miller 改成按对方地址、对方端口、本机地址、本机端口四个数一起算格子，并把已建立连接、正在 listen 的记录、本地端口占用各放一张表。

2.1.28 的发布日期是 1997-03-03，Miller 在同一天发了第五批补丁邮件，请 Linus 放进这一版（`B-33-lkml-9703-sockhash-5th.txt`）。文件头的改动记录写的是"新的 socket 查找结构"，函数是把四个数异或在一起取低位（`B-05-v2128-tcp-hash.txt` 第 12 行、第 52 行）。三张表的大小：已建立表 128 格，监听表 16 格（只按本地端口，不按地址），绑定表 64 格。128 这个数的理由没有找到；这一版的文件头和代码里也没有性能方面的注释，测量只有 §6.2 引的那一句。

这一版查表本身不加锁，靠的是一条约定，写在注释里：

> gets called from within NET_BH.

意思是：这段代码只会从网络下半部里被调用。（下半部是软中断的前身：硬件中断里只做最少的事，剩下的留到稍后一个统一的时刻做。）注释把不加锁的依据归给了这个约定，没有再多写。

来源：David S. Miller，Linux 2.1.28 `net/ipv4/tcp_ipv4.c`，`__tcp_v4_lookup()` 里的注释，https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.28.tar.gz#net/ipv4/tcp_ipv4.c。存档 `B-05-v2128-tcp-hash.txt` 第 114 行。

增删表项的人用"关掉下半部"当锁（`SOCKHASH_LOCK()`，存档同一文件第 181 行）。

#### 1998 到 1999 年：表扩到 512 格、加一级缓存、再按内存大小在开机时定（2.1.90pre1 到 2.3.4）

改之前表是固定 128 格；改成 512 格（一半留给已进入 TIME_WAIT 的记录），监听表 32 格，前面再加一层 32 项的缓存；一年多以后，表的大小改成开机时按物理内存算。

2.1.90pre1 在 2.1.89（1998-03-07）和 2.1.90（1998-03-18）之间，Linus 在提交说明里写的是"Davem 好像找到并修好了 TCP 性能问题"，没有说是哪个问题，也没有数字（`B-06-v2190pre-rhash-cache.txt` 第 7 行）。512 格、32 项缓存的理由没有找到，文件里也没有署名。2.2.0（1999-01-25）沿用，代码里留了一句"以后试试让表自己长大"（`B-07-v22-tcp-lookup.txt` 第 11 行）。2.3.4（1999-06-01）里表的大小改成了开机时按内存算：Linus 把这一版叫"新的可扩展网络代码"，作者没有署名（`B-08-v234-dynamic-ehash.txt` 第 8 行）。2.4.0（2001-01-04）里的算法是物理内存页数除以"8 MiB 对应的页数"，约每 8 MiB 内存一格（`B-10-v24-tcp-lookup.txt` 第 219 行）。

#### 1999 年：每个格子一把读写锁（2.3.15pre3）

改之前，查表不加锁，靠的是"只在下半部里调用"这条约定；改成每个格子自带一把读写锁（读的人可以同时进，写的人要独占）。这一版没有提交说明，没有找到作者对原因的说明；从时间和代码看，是为了多个 CPU 同时碰这张表。

2.3.15pre3 在 1999 年 8 月，2.3.15 发布于 08-25，这一版是 Linus 的整包导入，没有作者署名。查找的人先对格子加读锁，找到记录后给它加一个引用，再放锁（2.4.0 的 `__tcp_v4_lookup_established()`，`B-09-v2315pre-bucket-lock.txt` 第 17 行、`B-10-v24-tcp-lookup.txt` 第 155 行）。同一版里一级缓存已经不在了，删它的理由没有找到。这一步从代码看对不上八条里的哪一条，是机器变了。

#### 2007 年：散列加开机随机数（2.6.22）

改之前，算格子的办法是固定的四个数异或，别人知道算法，就能伪造源地址让所有连接落进同一格，每次查表都退化成沿着长链挨个比；改成 Jenkins 散列（`jhash`）再加一个开机时随机取的数，外面的人就算不出落在哪一格。

2003-05-02（2.5.69）Miller 已经对路由缓存、连接跟踪和握手到一半的半连接表做过同样的修补，那时已建立表没有改（`B-24-bk-2003-2005-hash-commits.txt` 第 15 行）。2007-03-23（2.6.22-rc1，2.6.22 发布于 2007-07-08）轮到已建立表，提交说明里的理由是：

> there are folks out
> there with huge bot networks that can be used to attack the
> established hash tables on remote systems.

意思是：有人手里有庞大的僵尸网络，可以拿来攻击别人机器上的已建立连接散列表。

来源：David S. Miller，"[INET]: Use jhash + random secret for ehash."，2007-03-23，https://github.com/torvalds/linux/commit/b3da2cf37c5c6e47698957a25ab43a7223dbb90f。存档 `B-15-git-ehash-hash-function.txt` 第 14 行。

2008 年 Cosmin Ratiu 又报告了一种情形：双方各 15000 个虚拟网卡、端口都是 5060，地址异或后互相抵消。Miller 在 2008-03-04（2.6.25-rc4）的提交里转述：

> so they all end up in the same hash chain.

意思是：（地址互相抵消，没有差别）所有连接落进同一条链。

来源：David S. Miller 转述该报告，"[TCP]: Improve ipv4 established hash function."，2008-03-04，同上提交页。存档 `B-15-git-ehash-hash-function.txt` 第 58 行。

2013 年（3.9）Eric Dumazet 给 IPv6 也换了更强的散列。7.0 里 IPv4 用的仍是 `jhash_3words`，再加开机随机数和每个命名空间一个的盐（`B-13-v70-inet-hashtables-h.txt` 第 158 行）。常见的说法是后来换成了 siphash；查到的是 siphash 2017 年（4.11-rc1）加在初始序号和 syncookie 上，这张表没有换（`B-37-git-siphash-and-netns-salt.txt`）。这类改动对不上八条里的哪一条，起因是有人攻击。

#### 2008 年：读的时候不加锁（2.6.29）

改之前，每次查表都要对格子加读锁再放锁，多个 CPU 同时查时都在写同一条缓存行（锁本身）；改成 RCU（读的时候不加锁的办法：写的人不在原处改，旧的东西等所有正在读的人都离开了才回收）。

Eric Dumazet 做的，UDP 先做（2008-10-29），TCP 和 DCCP 的已建立表在 2008-11-16，监听表在 2008-11-23，都进了 2.6.29-rc1（2.6.29 发布于 2009-03-23）。2007 年（2.6.24-rc3）他已经把"每格一把锁"换成"一小组锁"，说明里写典型 x86_64 省 2 到 4 MB 内存、性能几乎没差别（`B-16-git-ehash-layout-locks.txt` 第 180 行）。RCU 这一步 UDP 的提交说明里讲了为什么不用最普通的回收办法：

> David did a previous patch using call_rcu() and noticed a 20%
>   impact on TCP connection rates.

意思是：David 先前用 `call_rcu()` 做过一版，TCP 的建连速度降了 20%，所以改用另一种办法：记录释放以后内存立刻可以重用，只是类型不变，读的人拿到后要再核对一遍。

来源：Eric Dumazet，"udp: RCU handling for Unicast packets."，2008-10-29，https://github.com/torvalds/linux/commit/3ab5aee7fe840b5b1b35a8d1ac11c3de5281e611。存档 `B-17-git-rcu-lookup.txt` 第 30 行。

TCP 的提交说明里写了这样做的好处：

> __inet_lookup_established() is pretty fast now we dont have to
> dirty a contended cache line (read_lock/read_unlock)

意思是：现在查找很快，不用再去写那条被多个 CPU 争抢的缓存行（读锁的加和放）。

来源：Eric Dumazet，"net: Convert TCP & DCCP hash tables to use RCU / hlist_nulls"，2008-11-16，同上提交页。存档 `B-17-git-rcu-lookup.txt` 第 94 行。

这样做的代价是读的人要自己核对：拿到记录后先给它加一个引用（要是计数已经是 0 就放弃），再核对四个数是不是还对得上；走到链尾时还要核对尾巴上的标记，标记不对说明中途有记录被挪到别的链，就从头再查（7.0 的 `__inet_lookup_established()`，`B-12-v70-inet-hashtables-c.txt` 第 141 行）。这一步不对应八条硬条件，是机器变了。

#### 2015 年：握手到一半的记录也放进这张表（4.4）

改之前，握手到一半的记录（对方发了第一个包、我方回了第二个、还没等到第三个）挂在各自的监听记录下面；握手的最后一个包来了，要先找到监听记录、加锁，再到它下面找。改成把这些记录放进同一张已建立表，最后一个包直接查到。

Eric Dumazet，2015-10-02 提交，2015-10-03 合并，进 4.4-rc1（4.4 发布于 2016-01-10）。提交说明里写：

> ACK packets find SYN_RECV pseudo sockets without having
> to find and lock the listener.

意思是：握手的最后一个包来了，不用先找到监听记录再加锁，直接就能找到握手到一半的记录。

来源：Eric Dumazet，"tcp/dccp: install syn_recv requests into ehash table"，2015-10-02，https://github.com/torvalds/linux/commit/c3fc7ac9a0b978ee8538058743d21feef25f7b33。存档 `B-20-git-lockless-listener.txt` 第 70 行。

整组补丁合并时的说明给了一个数：一个监听记录每秒处理 350 万个握手的第一个包，CPU 还有空闲；他说这比旧内核高两到三个数量级，这件事做了两年（`B-20-git-lockless-listener.txt` 第 32 行）。握手时排队的两个地方在 §10 再讲。

#### 2017 到 2022 年：监听表改按端口加本机地址（4.16 到 5.19）

改之前，监听表只按端口分格；一个进程在很多地址上监听同一个端口时，这些记录都落在一格里，查找退化成沿一条链挨个比。改成再加一张按端口和本机地址分格的监听表，查的时候先用"目的地址加端口"，找不到再用"任意地址加端口"。

Martin KaFai Lau，2017-12-01 提交，进 4.16-rc1（4.16 发布于 2018-04-01）。提交说明写：

> When a process is listening at many IP addresses with the same port (e.g.
> [IP1]:443, [IP2]:443... [IPN]:443), the inet[6]_lookup_listener()
> performance is degraded to a link list.

意思是：一个进程在很多 IP 上监听同一个端口时，监听查找退化成一条链表。

来源：Martin KaFai Lau，"inet: Add a 2nd listener hashtable (port+addr)"，2017-12-01，https://github.com/torvalds/linux/commit/61b7c691c7317529375f90f0a81a331990b1ec1b。存档 `B-21-git-lhash2.txt` 第 15 行。

这正是 1997 年那条待办。2022-05-11（5.19-rc1，5.19 发布于 2022-07-31）同一个人把旧的只按端口的监听表去掉了，因为 `listen()` 自己查它也很慢（`B-21-git-lhash2.txt` 第 91 行）。7.0 里的查找就是这样的：先查"端口加目的地址"，没有再查"端口加任意地址"（`B-12-v70-inet-hashtables-c.txt` 第 95 行附近）。

### §6.4 没走的路

BSD 的"链表加一格缓存"。McKenney 和 Dove 1992 年春在 Sequent 测过，结论是对大量连接很慢：

> Heads-down data-entry applications (and benchmarks based on them)
> result in very poor performance from the BSD TCP demultiplexing
> algorithm.

意思是：大量终端录入型的程序（以及按它们做的测试），在 BSD 的 TCP 分流算法下性能很差。他们的办法是用散列，每条散列链各带一格缓存，说数量级的改进来自这里。（存档是 PDF 扫描件的文字识别结果，有错字，这一句识别无误。）

来源：Paul E. McKenney、Ken F. Dove，"Efficient Demultiplexing of Incoming TCP Packets"，Computing Systems 1992 年春季刊，https://www.usenix.org/legacy/publications/compsystems/1992/spr_mckenney.pdf。存档 `B-27-mckenney-dove-1992.txt` 第 705 行。

Linux 1.3.0 起也加了一格和 Reno 类似的缓存，1997 年重写时才改成按四个数散列；Linux 一侧有没有说是参考了这篇论文，没有找到。

- 监听表按地址散列：2.1.28 的作者在监听查找函数前留了一句待办，写的是"以后同时按本地端口和本地地址散列"（`B-05-v2128-tcp-hash.txt` 第 78 行）。这件事等了二十年，2017 年才有人做。
- 最普通的 RCU 回收办法：2008 年之前 Miller 试过，TCP 建连速度降了 20%，所以改用了另一种办法（§6.3 的 2008 年）。
- 2010 年的第一版 SO_REUSEPORT（多个进程在同一个端口上各自 listen，由内核按四个数分给它们）没被采纳：Tom Herbert 2010-06-25 自己说补丁 UDP 没问题，TCP 只在 listen 的个数不变时才对，需要重整散列链（`B-31-lkml-1006-reuseport.txt` 第 30 行）。这个补丁为什么被搁置，没有找到别人的反对意见。三年后重来的版本进了 3.9（2013-01-22，3.9 发布于 2013-04-28）；Herbert 当时给的动机是多线程在同一个监听记录上 accept 时，最多的和最少的线程之间差到 3:1（`B-19-git-soreuseport.txt` 第 60 行）。他 2010 年写的问题是：握手最后一个包被分到别的监听记录，找不到半连接记录，连接会被重置（`B-30-netdev-2010-soreuseport-rfc.txt` 第 52 行）；2015 年的改动之后，最后一个包直接查已建立表，不再经过监听记录（§6.3）。
- 一格缓存、32 项缓存、全部删掉：为什么删，没有找到理由。

### §6.5 留下的遗憾

- 名字没跟上。这张表从 2.1.28 起叫"已建立表"，现在里面还装着 TIME_WAIT 和握手到一半的记录，7.0 的结构体注释仍写"只装身份完全确定的 socket"（`B-13-v70-inet-hashtables-h.txt` 第 14 行）。
- 监听表按地址散列晚了二十年（1997 到 2017），见 §6.4。
- 提前查表（early demux）。David S. Miller 2012-06-19 提交，3.6-rc1（3.6 发布于 2012-09-30）：已建立连接的身份完全确定，所以收包时在路由之前就先查 socket，省掉一次路由查找（`B-18-git-early-demux.txt` 第 23 行）。两天后 Alexander Duyck 加了开关，理由是它给不是发给本机的包多加一次查表，最多让总吞吐降 5%，他的机器上是 12.1 到 11.6 Mpps（`B-18-git-early-demux.txt` 第 66 行）。7.0 里开关还在。
- 表太大太小都出过事。2004 年 Kenneth W. Chen 报告一台大机器上已建立表占了 2 GB，办法是加一个启动参数限制大小（`B-24-bk-2003-2005-hash-commits.txt` 第 73 行）；2022 年是 §6.2 的第五种。6.1（2022-12-11）加了一个可选的办法：每个命名空间自己一张已建立表（`B-23-git-per-netns-ehash.txt`）。
- 绑定表（本地端口占用）到现在还要锁：7.0 的 `tcp_init()` 对每个绑定格子初始化自旋锁（拿不到就原地空转着等的锁），只有已建立表和监听表是读的时候不加锁（`B-14-v70-tcp-init-early-demux.txt`）。

7.0 里表的大小是每 128 KB 内存一格，上限 512K 格（`B-14-v70-tcp-init-early-demux.txt` 第 37 行）；第三篇的实验机器上是 32768 格。

### §6.6 时间表

| 时间 | 内核版本 | 谁 | 改了什么 | 凭据 |
|---|---|---|---|---|
| 1992-09-29 | 0.98 | Ross Biro | 按本地端口分 64 格，格子里挨个比 | `B-01-v098-get-sock.txt` |
| 1995-06-12 | 1.3.0 | Alan Cox | 加"上一次命中"的缓存 | `B-04-v130-last-hit-cache.txt` |
| 1997-03-03 | 2.1.28 | David S. Miller | 按四个数算格子；已建立表 128 格，监听表 16 格，绑定表 64 格 | `B-05-v2128-tcp-hash.txt`、`B-33-lkml-9703-sockhash-5th.txt` |
| 1998-03 | 2.1.90pre1 | 没查到（Linus 的说明记 Davem） | 已建立表 512 格，监听表 32 格，加 32 项缓存 | `B-06-v2190pre-rhash-cache.txt` |
| 1999-06 | 2.3.4 | 没查到 | 表大小改成开机时按内存算 | `B-08-v234-dynamic-ehash.txt` |
| 1999-08 | 2.3.15pre3 | 没查到 | 每格一把读写锁，缓存删掉 | `B-09-v2315pre-bucket-lock.txt` |
| 2005-10-03 | 2.6.14-rc4 | Eric Dumazet | 每个记录存完整散列值，比对时先比它 | `B-16-git-ehash-layout-locks.txt` |
| 2007-03-23 | 2.6.22-rc1 | David S. Miller | 已建立表改用 jhash 加开机随机数 | `B-15-git-ehash-hash-function.txt` |
| 2007-11-07 | 2.6.24-rc3 | Eric Dumazet | 每格一把锁改成一小组锁 | `B-16-git-ehash-layout-locks.txt` |
| 2008-11-16 | 2.6.29-rc1 | Eric Dumazet | 已建立表读的时候不加锁（监听表 11-23） | `B-17-git-rcu-lookup.txt` |
| 2012-06-19 | 3.6-rc1 | David S. Miller | 收包时在路由之前先查 socket | `B-18-git-early-demux.txt` |
| 2015-10-02 | 4.4-rc1 | Eric Dumazet | 握手到一半的记录放进已建立表 | `B-20-git-lockless-listener.txt` |
| 2017-12-01 与 2022-05-11 | 4.16-rc1；5.19-rc1 | Martin KaFai Lau | 监听表加按端口加地址的第二张；去掉旧的 | `B-21-git-lhash2.txt` |
| 2022-09-07 | 6.1-rc1 | Kuniyuki Iwashima | 可选的每个命名空间一张已建立表 | `B-23-git-per-netns-ehash.txt` |

### §6.7 和硬条件对一下

| 哪次改动 | 当时出了什么事 | 对上哪条硬条件 |
|---|---|---|
| 1992 年 0.98 的端口数组 | 一台机器上很多连接，包要分得清给谁 | C8·一台机器上很多程序 |
| 1997 年按四个数算格子 | 80 端口上所有连接挤在一格 | C8·一台机器上很多程序 |
| 1999 年每格一把读写锁 | 多个 CPU 同时收包，原来的约定不成立 | 不是八条里的哪一条，是机器变了 |
| 2007 年加开机随机数 | 有人伪造地址让所有连接落进同一格 | 不是八条里的哪一条，是有人攻击 |
| 2008 年读的时候不加锁 | 多个 CPU 争读锁那条缓存行 | 不是八条里的哪一条，是机器变了 |
| 2017 年监听表按端口加地址 | 一个进程在很多地址上监听，监听表退化成链表 | C8·一台机器上很多程序 |

这张表要对付的硬条件从第一版到现在没变：包里只有四个数，要凭这四个数找到记录（C8·一台机器上很多程序）。变的是三件事：格子的个数从固定 64 变成按内存算；算格子的办法从只看端口变成四个数加随机数；保护办法从"没有锁"变成读的时候也不加锁。

这一节可以带走的做法：先用最简单的办法上线，被打爆了再加。这一节里可以看到，表大小先固定后按内存算，散列先是固定异或、被伪造地址打爆后才加随机数，监听表先只按端口、二十年后才加地址。另一条是把锁从读的路径上拿掉，只让写的人付代价：1999 年每格一把锁、2007 年一小组锁、2008 年读的时候不加锁，一步步往读的一侧减。

记录找到了；包本身在内核里装在什么里面，这个容器是怎么来的？

## §7 包的容器

先说结论：包在内核里装在一个容器里（sk_buff），容器和数据在 0.98（1992 年）就放在同一块内存里，数据紧跟在容器后面。1995 年 Alan Cox 在 1.3.6 里把格式改成“前面留空、后面留空、中间放数据”，各层加头时不用再拷数据，他给的理由是连续的缓冲让很多别的操作快得多。2001 年的 2.4.4-pre3 起，数据可以由内存页拼成，起因是要把文件内容直接发出去。此后的改动多数是在把容器自己缩小，到 2007 年 64 位机上是 256 字节。

第三篇 §2.3 讲的是它现在的样子：一个 6 字节的包连容器占 966 字节，发送队列和接收队列里各有一份，各层只改容器上“头从哪里开始”的标记。这一节讲这个容器是谁、在什么时候、为了省掉什么，改成这样的。

![§7 示意图：包的容器从 1992 年到 7.0 的四个时期](pics/04-evo-c.svg)

### §7.1 最早的样子

Linux 第一版网络代码（0.98，1992-09-29）里，包的容器已经存在，名字就叫 sk_buff。没有找到是谁写了这个结构：存档的历史库里没有作者信息。Alan Cox 1996 年的文章说，网络代码的核心结构可以追到 Ross Biro 的最初的网络实现和 Orest Zborowski 的最初的 socket 实现（存档 `C-16-lj-cox-netbuf.txt` 第 63 行），但没有逐个结构说是谁写的。

0.98 的容器是一个很小的结构，我按声明条数数大约 19 个成员：三个链表指针、所属的连接、发送时间（用来算来回一趟的时间）、网卡、一个指向各层头的联合、长度、源和目的地址、一组标志位。没有“数据起点”和“数据终点”这类成员。收一个包时，内存一次分配出来，大小是容器加数据，容器在前，数据紧跟在后：

> skb = malloc (sizeof (*skb) + len);
> skb->mem_len = sizeof (*skb) + len;
> skb->mem_addr = skb;

意思是：0.98 收一个包：一次 malloc，大小是容器本身加上数据长度；容器记下整块的大小和起点。

来源：Linux 0.98 源码 net/tcp/dev.c，1992-09-29，https://cdn.kernel.org/pub/linux/kernel/Historic/linux-0.98.tar.gz#net/tcp/dev.c 。存档 `C-02-v098-dev-alloc.txt` 第 25 到 27 行。

1.0（1994-03-14）仍是一次分配，结构的最后一个成员是长度为 0 的数组，数据就接在它后面。文件头里 Alan Cox 记了两笔：加了分片链表（想法来自 Donald Becker；这是给 IP 分片用的，不是后来的内存页分块），加了一个用到的人数计数（存档 `C-03-v10-skbuff-h.txt` 第 21 到 23 行、第 83 行）。1.1.20 附带的网络说明里，“待做”一栏写着要加进新的 sk_buff 的 skb_push 代码，还有两条：IP 转发正确处理选项、必要时重新选路重发 TCP，后面都注着“需要新的 sk_buff”（存档 `C-04-v1120-net-readme.txt` 第 65 行、第 73 到 74 行）。这说明改格式在 1994 年中就是计划好的事，但从这份清单到 1.3.6 之间，没有找到邮件或说明解释“为什么要改格式”。

Cox 后来这样描述这个东西：

> A sk_buff is a control structure with a block of memory attached.

意思是：Cox：sk_buff 是一个控制结构，后面挂着一块内存。

来源：Alan Cox，Network Buffers and Memory Management，Linux Journal，1996-10-01（网页标注日期），https://www.linuxjournal.com/article/1312 。存档 `C-16-lj-cox-netbuf.txt` 第 77 行。

### §7.2 出了什么事

逼着这个容器一再改的，主要是两件事，别的放到 §7.3 各次改动里讲。

第一件，每一层都要在包前面加自己的头。发出去时，TCP 加头、IP 加头、网卡层再加头；收进来时要一层层去掉。容器里要是没有预留位置，每加一层头就得把数据往后挪或者重新拷一遍。这不是八条硬条件里的哪一条，是机器上的实现要付的代价：包要穿过好几层代码。BSD 用的是一串小缓冲。Cox 解释 Linux 为什么选了另一条路：

> In systems such as BSD Unix, you don't need to know in advance how much space you will need, as it uses chains of small buffers (mbufs) for its network buffers. Linux chooses to use linear buffers and save space in advance (often wasting a few bytes to allow for the worst case), because linear buffers make many other operations much faster.

意思是：Cox：BSD 用一串小缓冲（mbuf），所以不必事先知道要多少空间；Linux 选择连续的缓冲，事先留出空间（常常为最坏情况浪费几个字节），因为连续的缓冲让很多别的操作快得多。

来源：Alan Cox，Network Buffers and Memory Management，Linux Journal，1996-10-01（网页标注日期），https://www.linuxjournal.com/article/1312 。存档 `C-16-lj-cox-netbuf.txt` 第 137 行。

第二件，用法变了：要把文件的内容直接发到网络上。数据如果必须全在容器后面那一整块连续内存里，就得先把文件内容从页缓存拷进来。后来的容器允许数据由“页、页内偏移、长度”这样的片段拼起来，David Miller 个人主页上一页对此的说明是：

> For the most part the ability to use [page, offset, len] tuples for SKB data came about so that file system file contents could be directly sent over a socket.

意思是：用 [页, 偏移, 长度] 描述 SKB 数据的能力，主要是为了能把文件系统里文件的内容直接发到 socket 上。

来源：David S. Miller，How SKBs work（数据区一页，页面不署名、没有日期，网址在他的个人目录下），http://vger.kernel.org/~davem/skb_data.html 。存档 `C-19-davem-skb-data.txt` 第 93 行。

### §7.3 怎么一步步改成现在这样

#### 1995 年：数据前后各留一段空，容器移到内存块末尾（1.3.6）

改之前（1.2.x），数据指针指向缓冲区起点，前面没有空位，驱动得自己留意草稿区；改之后，数据区前面先留出驱动要求的空位，后面也留着，数据放在中间，各层加头时只把“数据从哪里开始”往前挪一点。1.3.6（1995-06-30，kernel.org 目录页上的压缩包日期）是转折点，skbuff.c 文件头里 Alan Cox 记了一笔：Changed buffer format（存档 `C-07-v136-skbuff-c.txt` 第 15 行）。

这一版第一次有四个指针：缓冲区起点（head）、数据起点（data）、数据终点（tail）、缓冲区终点（end）（存档 `C-06-v136-skbuff-h.txt` 第 82 到 85 行）。网卡驱动收包时多要 16 字节留在前面（`C-07-v136-skbuff-c.txt` 第 104 行）。Cox 在 1996 年的文章里讲了 1.2.x 和 1.3.x 的差别：

> Linux 1.3.x makes life much simpler. It ensures that you have at least as much room as you requested, free at the start of the buffer.

意思是：Cox：1.3.x 简单多了，它保证缓冲区前面至少有驱动要求的那么多空位。（1.2.x 里数据指针指向缓冲区起点，驱动得自己留意草稿区。）

来源：同上，https://www.linuxjournal.com/article/1312 。存档 `C-16-lj-cox-netbuf.txt` 第 327 行。

同一版还做了一件事：容器本身挪到了内存块的末尾，不再放在最前面。Cox 在代码注释里给的理由是缓存：

> Now we play a little game with the caches. Linux kmalloc is
> a bit cache dumb, in fact its just about maximally non
> optimal for typical kernel buffers. We actually run faster
> by doing the following. Which is to deliberately put the
> skb at the _end_ not the start of the memory block.

意思是：Cox 写的注释：Linux 的 kmalloc 对缓存很不友好，所以故意把 sk_buff 放在内存块的末尾，这样跑得更快。

来源：Linux 1.3.6 源码 net/core/skbuff.c，1995-06-30，https://cdn.kernel.org/pub/linux/kernel/v1.3/linux-1.3.6.tar.gz#net/core/skbuff.c 。存档 `C-07-v136-skbuff-c.txt` 第 68 到 72 行。

Cox 给的理由是连续的缓冲让很多别的操作快得多，没有直接写“为了不拷贝”。这套布局的源头，没有找到 Cox 或别人说它借自哪里；第三篇说的“只改头从哪里开始的标记”，在这里就是挪动数据起点。到 2.0.0（1996-06-09）这套做法没有变（存档 `C-29-v200-alloc-skb.txt` 第 39 到 47 行）。

#### 1998 到 1999 年：容器和数据分开分配，各层有了私有空间（2.1.91pre1 到 2.2.0）

改之前，容器和数据在同一次分配里；改之后容器从一个专门的缓存里分，数据另外分，数据区末尾多放一个引用计数。2.1.91pre1（压缩包日期 1998-03-26）起是这样，2.2.0（1999-01-25）的分配代码里很清楚（存档 `C-42-v220-alloc-skb.txt` 第 19 到 26 行）；文件头记着是 Andi Kleen 改成用 slab（存档 `C-21-v220-skbuff-c-head.txt` 第 25 行）。没有找到这次改动的提交说明，为什么这么改的理由没有找到。

同一时期，容器里给各层放私有数据的空间也长出来：1.3.30（1995-09-27）是 16 字节，2.1.15 变成 32 字节，2.2.0 起一律 48 字节（存档 `C-17-first-appearance.txt`、`C-09-v2115-skbuff-h.txt`、`C-11-v220-skbuff-h.txt`）。TCP 用这块空间放每个包自己的序号和标志，2.2.0 的注释写着在 32 位机上这块是 36 字节、64 位机上 40 字节，变大了就要回头改容器里这块空间的大小（存档 `C-14-v220-tcp-skb-cb.txt` 第 11 到 16 行）。

#### 2000 到 2001 年：数据可以由内存页拼成，文件内容不再拷进容器（2.4.4-pre3）

改之前，数据只能是容器后面那一整块连续内存；要发文件，内核得先把文件页拷进这块内存，再交给网卡。改之后，数据可以一部分在容器后面，一部分是直接指向页缓存里的页，网卡从这些页里把数据取走。这是 2.4 开发期做的事。2000-09-02，Ingo Molnar 在邮件里说，前一天发布的 TUX 补丁里已经有一个轻量的零拷贝 TCP 实现：

> FYI, the TUX patch (released yesterday) includes a lightweight zero-copy
> TCP implementation for the 2.4 Linux kernel. The interface is not yet
> exported to user-space (simply because TUX uses it from kernel-space so
> the user-space bits were not needed), but the network driver framework and
> TCP-stack bits are there, so the hard part is done.

意思是：Molnar 2000-09-02：TUX 补丁（昨天发布）里已经有一个轻量的 2.4 零拷贝 TCP 实现，接口还没开放给用户态（TUX 在内核里用，不需要），但网卡驱动框架和 TCP 栈部分都在，难的部分做完了。

来源：Ingo Molnar，zero-copy TCP，linux-kernel 邮件，2000-09-02，https://lkml.iu.edu/hypermail/linux/kernel/0009.0/0210.html 。存档 `C-44-lkml-molnar-zerocopy-0009.txt` 第 46 到 50 行。

2001-01-07，David Miller 把这套框架做成独立补丁发出来：

> It provides a framework for zerocopy transmits and delayed
> receive fragment coalescing. TUX-1.01 uses this framework.

意思是：Miller 2001-01-07：补丁提供零拷贝发送的框架，和延迟的接收分片合并，TUX-1.01 用的就是这套框架。

来源：David S. Miller，[PLEASE-TESTME] Zerocopy networking patch, 2.4.0-1，linux-kernel 邮件，2001-01-07，https://lkml.iu.edu/hypermail/linux/kernel/0101.0/1510.html 。存档 `C-43-lkml-miller-zerocopy-0101.txt` 第 19 到 20 行。

进主线是 2.4.4-pre3（2001 年 4 月中旬，没有定到天）。凭据有三处：这一版的版本号写着 2.4.4-pre3（存档 `C-15-v244pre3-makefile.txt`），Linus 的导入说明里列了 David Miller 的网络零拷贝（存档 `L-48-v2.4.3.3-zerocopy-import.txt` 第 16 行），容器的头文件里第一次有放在数据区末尾的共享信息，里面有页片段数组、片段个数、分片链表和引用计数，一个包最多 6 个片段（存档 `C-41-v244pre3-skbuff-h.txt` 第 110 行）。2001-03-15 Miller 说过这套代码已经在 Alan Cox 的补丁树里（存档 `C-45-lwn-zerocopy-2001.txt` 第 16 到 19 行），所以它先进了 Cox 的树，再进主线。常见的说法是“零拷贝在 2.4.4”，查到的是 2.4.4-pre3；提交说明只记了 Miller 一个人，Alexey Kuznetsov 参与的说法没有找到凭据。

数据可以不再放在一整块里，带来一条限制，Miller 那页说得很明白：

> It must be understood that once paged data starts to be used on an SKB, this puts a specific restriction on all future SKB data area operations. In particular, it is no longer possible to do skb_put() operations.

意思是：一旦 SKB 用了页数据，之后所有对数据区的操作都受限制；特别是不能再往数据尾部追加数据了（skb_put 是往数据尾部追加的操作）。

来源：David S. Miller，How SKBs work（数据区一页），http://vger.kernel.org/~davem/skb_data.html 。存档 `C-19-davem-skb-data.txt` 第 95 行。

2002-08-28（2.5.33），Alexey Kuznetsov 往同一块共享信息里加了两个字段，从字段名看是记大包拆成几段、每段多大，对应 §16 讲的网卡帮忙拆包；没有找到作者对用途的说明（存档 `L-41-skbuff-tso-size-2002.txt`）。

#### 2004 到 2007 年：把容器自己缩小到 256 字节（2.6.8 到 2.6.22）

容器每个包一份，包到得越多，它自己占的内存和缓存行越多；2004 年起有人专门盯着它的大小。2004-07-29，David Miller 把给各层用的私有空间从 48 字节减到 40 字节，提交说明里说没有哪种用法需要 48 字节，这让 64 位机上的容器缩到 256 字节（存档 `C-24-bk-cb40-2004.txt` 第 13 到 17 行；进哪一版是从版本历史推出来的，没有存档，是 2.6.8）。此后 2005 年 8 月 Harald Welte 和 Patrick McHardy 又各省了 8 字节，Harald 的说明开头是：按 netconf'05 上的讨论，大家正在设法省下容器里的每一个比特（存档 `C-27-git-netfilter-shrink-2005.txt` 第 13 到 14 行、`C-28-git-timestamp-shrink-2005.txt` 第 13 行）。

2007 年 4 月，Arnaldo Carvalho de Melo 把各层头的位置改成相对缓冲区起点的偏移，再把数据终点也改成偏移，在 64 位机上每个包省 8 字节，用他提交说明里的话说：

> So that it is also an offset from skb->head, reduces its size from 8 to 4 bytes
> on 64bit architectures, allowing us to combine the 4 bytes hole left by the
> layer headers conversion, reducing struct sk_buff size to 256 bytes, i.e. 4
> 64byte cachelines, and since the sk_buff slab cache is SLAB_HWCACHE_ALIGN...

意思是：Arnaldo 2007-04-19：把数据终点也改成相对缓冲区起点的偏移，64 位上从 8 字节变 4 字节，填上前一次留下的 4 字节空洞，容器缩到 256 字节，也就是 4 个 64 字节的缓存行；容器的缓存按缓存行对齐分配。

来源：Arnaldo Carvalho de Melo，[SK_BUFF]: Convert skb->tail to sk_buff_data_t，提交 27a884dc3cb6，作者日期 2007-04-19，https://github.com/torvalds/linux/commit/27a884dc3cb63b93c2b3b643f5b31eed5f8a4d26 。存档 `C-32-git-tail-offset-2007.txt` 第 13 到 16 行。

进 2.6.22（2007-07-08）。7.0 里这两个偏移还在：数据起点和缓冲区起点仍是指针，数据终点和缓冲区终点是偏移（存档 `C-38-v70-skbuff-h-sk-buff.txt` 第 212 到 215 行）。

#### 2005 年：发一个包要两个容器，一次分配出来（2.6.14）

改之前，TCP 每发一个包至少要分配两次，提交说明把原因归到克隆容器上；克隆只复制容器，不复制数据区。改之后，两个容器一次分配出来，内核用引用计数决定什么时候释放。2005-08-17，David Miller 的提交（进 2.6.14，发布于 2005-10-27）这样写：

> Protocols that make extensive use of SKB cloning,
> for example TCP, eat at least 2 allocations per
> packet sent as a result.
>
> To cut the kmalloc() count in half, we implement
> a pre-allocation scheme wherein we allocate
> 2 sk_buff objects in advance, then use a simple
> reference count to free up the memory at the
> correct time.

意思是：Miller：大量使用 SKB 克隆的协议（比如 TCP），每发一个包至少要两次分配；为了把 kmalloc 次数减半，事先一次分配两个 sk_buff，再用简单的引用计数在合适的时候释放。

来源：David S. Miller，[NET]: Implement SKB fast cloning，提交 d179cd129284，作者日期 2005-08-17，https://github.com/torvalds/linux/commit/d179cd12928443f3ec29cfbc3567439644bd0afc 。存档 `C-26-git-fclone-2005.txt` 第 13 到 21 行。

克隆只复制容器、数据区当只读用，Cox 1996 年的文章里已经讲了（存档 `C-16-lj-cox-netbuf.txt` 第 155 行）。

### §7.4 没走的路

- 用 BSD 那样的一串小缓冲。BSD 的缓冲是 128 字节的小块，头 12 字节、尾 4 字节、数据 112 字节，数据多了再挂整簇的大块（存档 `C-22-bsd42-mbuf-h.txt` 第 10 到 14 行、`C-23-bsd43-mbuf-h.txt` 第 107 行）。Linux 没走这条路，Cox 的理由见 §7.2 那一条引文。他说的是 Linux 为什么“选了”连续缓冲，不是为什么没搬 BSD 的代码；Ross Biro 当年选择自己的缓冲结构的原话没有找到。
- 零拷贝补丁里给 eepro100 网卡的支持。Miller 2001-01-07 的邮件说写过，后来去掉了，因为不知道怎么识别哪些卡支持硬件算校验和、哪些不支持（存档 `C-43-lkml-miller-zerocopy-0101.txt` 第 25 到 28 行）。
- 容器里的 security 字段。本来是给 IP Security 留的，Miller 那页说它从没用上，大概可以安全地删掉，但下一个成员是指针要对齐，删掉也省不了空间（存档 `C-18-davem-skb-wayback.txt` 第 123 行）。

### §7.5 留下的遗憾

容器一直在变大，要靠一次次省比特压住。下面是我用编译器按当时的结构定义算出来的估算值（i386，指针按同样大小的类型代替，可选字段全部关掉，只能比较大小的趋势，存档 `C-20-size-calc.txt`）：

| 版本 | 估算大小（字节） |
|---|---|
| 0.98 | 52 |
| 1.0 | 84 |
| 1.3.6 | 88 |
| 2.0.0 | 144 |
| 2.4.0 | 140 |
| 2.6.0 | 152 |

7.0 的容器大小没有算，选项太多；第三篇在实验机上看到容器是 256 字节。2013-05-23，Simon Horman 的提交说明写的起因就是为了缓解容器持续变大，把几个头位置改成 16 位偏移，在列出的选项全关的 x86_64 上从 0xd0 降到 0xc0 字节（存档 `C-35-git-inner-headers-16bit-2013.txt` 第 13 到 17 行，进 3.11）。

- 给各层用的私有空间大小反复过：2.2.0 起 48 字节，2004 年减到 40，2006-01-06 Patrick McHardy 又加回 48（2.6.16）；理由是 IPv6 要加一个新字段，超出了 40 字节（存档 `C-25-git-cb48-2006.txt` 第 20 到 23 行）。这块空间要装下所有协议里最大的那个用法，TCP 自己的那份到 7.0 的注释还写着开了 IPv6 是 44 字节、变大要回头改容器（存档 `C-40-v70-tcp-skb-cb.txt` 第 11 到 12 行）。
- 数据由页拼成以后，一个包最多能有多少个片段是有上限的。7.0 里默认是 17，刚好够用单页片段装一个 64KB 的包。2022 年做 BIG TCP（让一个包超过 64KB）时，上限成了障碍：

> Current kernels limit the number of fragments stored in an SKB to 17, which is sufficient to store a 64KB packet in single-page chunks. That limit will clearly interfere with the creation of larger packets, so the patch set raises the maximum number of fragments (to 45).

意思是：LWN 2022-02 报道 BIG TCP：当时的内核把一个 SKB 里的片段数限制在 17，够用单页片段装下 64KB 的包；补丁把上限提到 45。

来源：Jonathan Corbet，Going big with TCP packets，LWN，2022-02-14，https://lwn.net/Articles/884104/ 。存档 `L-62-lwn-bigtcp-2022.txt` 第 55 行。

同一段还写了 Alexander Duyck 的提醒：很多网卡驱动对一个包最多有几个片段有自己的假设，上限提高了而驱动不改，可能性能倒退甚至把硬件卡死（同一存档第 55 行）。让一个包超过 64KB 这件事本身，IPv6 的在 5.19（2022 年）进了内核，IPv4 的在 6.3（§16.3）；提高片段上限的这一部分，合并说明里写的是拿出去另成一个系列，那个系列最后进了哪一版，没有查到。

### §7.6 时间表

| 时间 | 内核版本 | 谁 | 改了什么 | 凭据 |
|---|---|---|---|---|
| 1992-09-29 | 0.98 | 没查到 | 容器已存在，约 19 个成员，数据紧跟在容器后面，一次分配 | `C-01-v098-skb-struct.txt`、`C-02-v098-dev-alloc.txt` |
| 1994-03-14 | 1.0 | Alan Cox | 加分片链表（想法来自 Donald Becker）和计数；结构最后是长度为 0 的数组 | `C-03-v10-skbuff-h.txt` |
| 1995-06-30 | 1.3.6 | Alan Cox | 改缓冲区格式：缓冲区起点、数据起点、数据终点、缓冲区终点四个指针；容器移到内存块末尾；驱动前部多留 16 字节 | `C-07-v136-skbuff-c.txt`、`C-06-v136-skbuff-h.txt` |
| 1996-06-09 | 2.0.0 | 没查到 | 仍是同一次分配、容器在块末尾；有 16 字节私有空间 | `C-29-v200-alloc-skb.txt`、`C-08-v200-skbuff-h.txt` |
| 1998-03-26 | 2.1.91pre1 | 没查到；文件头记 Andi Kleen 改成 slab | 容器改从专用缓存分配，数据另外分配，引用计数放数据区末尾 | `C-42-v220-alloc-skb.txt`、`C-21-v220-skbuff-c-head.txt` |
| 1999-01-25 | 2.2.0 | 没查到 | 私有空间一律 48 字节；TCP 的每包信息写明 36 或 40 字节 | `C-11-v220-skbuff-h.txt`、`C-14-v220-tcp-skb-cb.txt` |
| 2000-09-02 到 2001-01-07 | 2.4 开发期 | Ingo Molnar、David Miller | 零拷贝框架先出现在 TUX 补丁，再有独立补丁 | `C-44-lkml-molnar-zerocopy-0009.txt`、`C-43-lkml-miller-zerocopy-0101.txt` |
| 2001 年 4 月中旬 | 2.4.4-pre3 | David Miller（Linus 的导入说明里写） | 第一次有页片段，一个包最多 6 个 | `C-41-v244pre3-skbuff-h.txt`、`L-48-v2.4.3.3-zerocopy-import.txt` |
| 2004-07-29 | 2.6.8 | David Miller | 私有空间 48 减到 40 字节，64 位上容器 256 字节 | `C-24-bk-cb40-2004.txt` |
| 2005-08-17 | 2.6.14 | David Miller | 两个容器一次分配 | `C-26-git-fclone-2005.txt` |
| 2006-01-06 | 2.6.16 | Patrick McHardy | 私有空间从 40 加回 48 字节 | `C-25-git-cb48-2006.txt` |
| 2007-04 | 2.6.22 | Arnaldo Carvalho de Melo | 头位置和数据终点改成偏移，64 位上 256 字节、4 个缓存行 | `C-31-git-sk-buff-offsets-2007.txt`、`C-32-git-tail-offset-2007.txt` |
| 2013-05-23 | 3.11 | Simon Horman | 内层头位置改 16 位偏移，选项全关时 0xd0 降到 0xc0 | `C-35-git-inner-headers-16bit-2013.txt` |
| 2022-02 | 没查到 | 没查到（LWN 报道补丁） | 片段数上限从 17 提到 45 的补丁 | `L-62-lwn-bigtcp-2022.txt` |

### §7.7 和硬条件对一下

| 哪次改动 | 当时出了什么事 | 对上哪条硬条件 |
|---|---|---|
| 1.3.6 前后留空 | 每层加头，不想重拷数据 | 不是八条里的哪一条，是机器上的实现要付的代价 |
| 2.1.91pre1 容器和数据分开分配 | 没有找到理由 | 没有找到 |
| 2.4.4-pre3 数据由页拼成 | 要把文件内容直接发到网络上，不想先拷进内核缓冲 | 不是八条里的哪一条，是用法变了 |
| 2.6.8 到 2.6.22 缩小容器 | 每个包一份，包太多，容器自己占内存和缓存行 | 不是八条里的哪一条，是机器变了 |
| 2.6.14 两个容器一次分配 | 发一个包至少两次分配 | 最接近 C1·发包带上指纹（发出去的包要留底稿，克隆让两个容器共用数据区；这是从两处材料合起来看，没有找到作者这样说） |
| 2022 年片段上限 17 到 45 | 包要超过 64KB | 不是八条里的哪一条，是网络变快了 |

这个零件要对付的问题，从第一版到现在没有变：包要穿过好几层，每层都要加头去头，又不想反复拷数据。变的是做法：1.3.6 把空位留在数据前面，2.4.4-pre3 又允许数据不在一整块里，2.6 以后的几年主要在缩小容器自己。八条硬条件里没有一条是它的起因，它是在 C1·发包带上指纹 那样的需要（发出去的包要留一份，等确认）之下，被机器和用法一步步改出来的。

这一节可以带走的做法：先留空，加头时不拷数据。这一节里出现了两次：1995 年的 1.3.6 在数据前面预留空位，让各层往前挪一个标记就能加头；2001 年的页片段让文件内容不拷进来、只记在哪一页。另一条是先留够余量，付出代价以后再回头压：Cox 1996 年说事先留空间常常为最坏情况浪费几个字节，私有空间从 16 字节一路加到 48 字节，2004 年起又有人逐字节往回省。这两条是从这一节的改动里归纳出来的，不是哪个人的主张。

容器有了；包从网卡到协议层，是谁、在什么时刻把它送上去的？

## §8 三个入口，加上硬件中断和成批收包

先说结论：最早的网络代码（0.98，1992 年）在硬件中断里把包一路处理完；1.0（1994 年）起改成中断里只排队，稍后由全机唯一的“下半部”处理。1999 年四个 CPU 的对比测试里 Linux 输给 NT，全机只有一个下半部被点名为瓶颈，2.3.43（2000 年）改成每个 CPU 一份、改叫软中断。之后又补了两样：软中断被拖太久时由内核线程接手（2001 年），包太多时关掉网卡中断、改成轮询（2002 年）。

第三篇 §2.4 讲的是现在的样子：包到了由软中断处理，系统调用和定时器各是另两个入口；§6.3 用真网卡录下了硬件中断、软中断、一轮最多取多少个包。这一节讲“硬件中断里先收下，稍后再处理”这两步是怎么分出来的，“稍后”这一步的名字和规矩前后怎么变。

![§8 示意图：收包的路径从 1992 年到 7.0 的四个时期](pics/04-evo-d.svg)

### §8.1 最早的样子

先说为什么要分步：网卡收到包是突发的事，不管 CPU 正在跑什么，都得先放下去处理（C7·进程不一定在场：包到的时候不能等程序）。这件事里有两种活：把数据从网卡里拿出来，必须马上做；查连接记录、走 TCP 的各个步骤，可以晚一点。最早的代码没有分开。

0.98（1992 年 9 月 29 日）的网卡驱动（例子是 WD8003 网卡的 `we.c`）在中断处理函数里收到包，调 `dev_rint`；`dev_rint` 先把包放进这块网卡自己的队列，再取出一个，直接调用协议的处理函数。从代码看这一串都在同一个中断函数里做完，没有找到作者对这个结构的说明。驱动里有一句注释，说明作者知道这段可能占用很久：

> sti(); /* this could take a long time, we should have interrupts on. */

意思是：注释说这段可能要很久，所以应该把中断重新打开。

来源：Linux 0.98，`net/tcp/we.c`，1992-09-29，https://cdn.kernel.org/pub/linux/kernel/Historic/linux-0.98.tar.gz#net/tcp/we.c。存档 `D-15-v098-we-interrupt.txt` 第 82 行。

这一步到 1.0（1994 年 3 月 14 日）已经改了。1.0 的写法是：驱动调 `netif_rx`，只把包放进全机唯一的一个队列，再标记“下半部有事做”。下半部（bottom half）是软中断的前身：硬件中断里只做最少的事，剩下的留到稍后一个统一的时刻做。1.0 里网络这个下半部叫 `INET_BH`，处理函数叫 `inet_bh`。`netif_rx` 前面的注释把分工写得很清楚：

> * Receive a packet from a device driver and queue it for the upper
> * (protocol) levels.  It always succeeds.

意思是：从设备驱动收下一个包，放进队列留给上面的协议层；这个函数一定成功。

来源：Linux 1.0，`net/inet/dev.c`，1994-03-14，https://cdn.kernel.org/pub/linux/kernel/v1.0/linux-1.0.tar.gz#net/inet/dev.c。存档 `D-16-v10-netif-rx.txt` 第 6 到 7 行。

“稍后”是什么时候，1.0 的答案在系统调用和中断共用的返回出口：不在中断里、并且有被标记的下半部，就先去跑它（`D-30-v10-ret-from-sys-call.txt` 第 32 到 37 行）。所以下半部跑在“碰巧从内核出去的那个任务”的时间里，和包属于谁没有关系，这就是第三篇 §2.4 说的“软中断用它的时间，但和它没有关系”的最早样子。`inet_bh` 自己用一个“正在忙”的标志保证同一时刻只有一个在跑（`D-17-v10-inet-bh.txt` 第 25 到 27 行）。定时器在 1.0 里也是一个下半部（`timer_bh`，`D-21-v10-timer-bh.txt` 第 8 行）。这样程序的系统调用、网络下半部、定时器就是三个入口，进到同一份连接记录里；§9 讲它们怎么不撞。

这个“中断里只排队、稍后处理”的想法不是 Linux 发明的。Mogul 和 Ramakrishnan（DEC 西部研究实验室）1996 年的论文描述过 4.2BSD 的做法：

> In 4.2BSD, only buffer management and data-link layer processing happens at ``device IPL.''  The device driver then places the packet on a queue, and generates a software interrupt to cause further processing of the packet.

意思是：4.2BSD 在设备中断优先级上只做缓冲区管理和数据链路层的处理；驱动把包放进队列，再发一个软件中断，让后面的处理稍后进行。

来源：Jeffrey C. Mogul、K. K. Ramakrishnan，Eliminating Receive Livelock in an Interrupt-driven Kernel，USENIX 1996 年会，1996-01，https://static.usenix.org/publications/library/proceedings/sd96/full_papers/mogul.txt。存档 `D-38-mogul-livelock-1996.txt` 第 268 到 271 行。

Linux 的作者有没有照着 BSD 学，没有找到说明。

### §8.2 出了什么事

两件事先后逼着这套东西改。

第一件，多个 CPU。1.0 到 2.2 的下半部全机只有一个：2.2.0（1999 年 1 月 25 日）的 `kernel/softirq.c` 里写明“任何时候只有一个下半部处理函数在运行”（`D-28-v22-softirq-c.txt` 第 33 到 34 行）。一台机器有四个 CPU 时，包再多，网络的处理也只能排在这一个下半部里。1999 年 3 月 10 日到 13 日，Mindcraft 公司（Microsoft 出资）测了一台 4 个 400 MHz Pentium II Xeon、4 块 100 兆网卡的机器（`D-01-mindcraft-report-pdf.txt` 第 605、615、783 到 784 行），Linux 是 Red Hat 5.2 升级到 2.2.2。报告 1999 年 4 月公布，结论是：

> Microsoft Windows NT Server 4.0 is 2.5 times faster than Linux as a File Server and 3.7 times faster as a Web Server

意思是：NT 4.0 做文件服务器比 Linux 快 2.5 倍，做网页服务器快 3.7 倍。

来源：Mindcraft，Web and File Server Comparison: Microsoft Windows NT Server 4.0 and Red Hat Linux 5.2 Upgraded to the Linux 2.2.2 Kernel，1999-04，https://www.krsaborio.net/linux-scalability/research/acrobat/990413.pdf（镜像）。存档 `D-01-mindcraft-report-pdf.txt` 第 75 到 76 行。

报告只列结果，没有分析原因（例如网页服务里 Linux 在 160 个线程时 1,000 次请求每秒，192 个线程掉到 287，224 个掉到 68，见存档第 953 行附近）。把原因指向网络下半部的话，都来自 Linux 一侧：Stephen Tweedie 2000 年 1 月 28 日写到，SMP 上剩下的一个大瓶颈是网络下半部，处理它的 softnet 代码已有、还没进 2.3 的树（`D-13-lwn-tweedie-scalability.txt` 第 30 到 32 行）。没有找到 David Miller、Alan Cox 对这份报告“是不是下半部的问题”的直接回应；找到的 1999 年 5 月邮件讲的是别的事。Alexey Kuznetsov 在 softnet 补丁的说明里写：

> Since 2.3.15 linux networking is multithreaded. However, it still has serious drawback: big part of processing occurs in globally serialized BH context.

意思是：从 2.3.15 起 Linux 网络代码是多线程的，但有个严重缺点：大部分处理发生在全机串行的下半部（BH）里。

来源：Alexey Kuznetsov，README.softnet（softnet 补丁说明），约 1999-08 到 2000-02，https://lwn.net/2000/0217/a/README.softnet.html。存档 `D-09-lwn-readme-softnet.txt` 第 10 到 12 行。

这里要对一下常见的说法。常见的说法是“Mindcraft 测试之后才有 softnet”。查到的是：Ingo Molnar 1999 年 6 月 29 日的邮件已说 David Miller 在 2.3 里让网络代码能随 SMP 扩展，他机器上 2.3.9 的本机 TCP 带宽几乎线性增长（`D-07-mingo-dual-eth-9906-1143.txt` 第 30 到 33 行；这封邮件回答的是 c’t 杂志的另一个测试，不是 Mindcraft）；Kuznetsov 说 2.3.15 起网络已经是多线程；softnet 补丁系列的名字和软中断的重写是 1999 年 8 月到 9 月的事。NAPI 论文的作者把先后写成“Mindcraft 之后补丁开始出现”（`D-37-napi-paper-intro.txt` 第 61 行）。所以准确的说法是：网络代码的多线程化比 Mindcraft 早或同时，下半部全机串行这一块是 Mindcraft 之后才动的。

第二件，网卡变快。每收一个包一次硬件中断，包来得太快时，CPU 全花在处理中断上。Mogul 和 Ramakrishnan 1996 年把这种情况叫接收活锁：系统把全部时间花在处理中断上，别的必要任务做不了（`D-38-mogul-livelock-1996.txt` 第 56 到 58 行）。NAPI 论文的作者（Jamal Hadi Salim、Robert Olsson、Alexey Kuznetsov）自己量过 2.3.99：

> Linux reaches congestion collapse with input of about 60Kpps. [...] At the collapse point, 60K packets per second were coming into the system but none were going out. [...] with the CPU being used 100% to process networking and therefore starving any user space processing.

意思是：输入大约每秒 6 万个包时 Linux 出现拥塞崩溃；崩溃时每秒 6 万个包进来、一个也出不去；CPU 百分之百花在网络处理上，用户态的程序被饿死。

来源：Jamal Hadi Salim、Robert Olsson、Alexey Kuznetsov，Beyond Softnet，ALS 2001，https://www.usenix.org/legacy/publications/library/proceedings/als01/full_papers/jamal/jamal_html/napi2.html。存档 `D-37-napi-paper-intro.txt` 第 71 行。

### §8.3 怎么一步步改成现在这样

#### 1992 到 1994 年：从“中断里一路处理完”改成“中断里排队，稍后处理”（0.98 到 1.0）

改之前，网卡的中断函数自己收包、排队、再直接交给协议处理，处理多久，中断就占多久；改之后，中断里只把包放进队列并做个标记，处理留给稍后的下半部。0.98 是 1992-09-29，1.0 是 1994-03-14（`Y-17-old-098.txt`、`Y-24-linus-10-announce.txt`）。中间哪一版改的、是谁改的、为什么改，没有找到：0.98 的 `dev.c` 文件头没有作者署名。能看到的是改完的样子，见 §8.1。

#### 1994 到 1999 年：队列上限加到 300，一轮处理加了时间限制（1.1.73 到 2.2.0）

全机唯一的队列一开始放不下多播视频的包，上限从 100 加到 300；到 2.2，下半部一轮处理超过一个时钟滴答（内核计时的一格，jiffy）就停下，让别的下半部也有机会跑。1.1.73 的文件头里 Alan Cox 记了这次的理由（1.1.73 的发布日期没有查到）：

> Alan Cox : 100 backlog just doesn't cut it when you start doing multicast video 8)

意思是：Alan Cox 的改动记录：做多播视频的时候，100 的 backlog 上限不够用。

来源：Linux 1.1.73，`net/inet/dev.c` 文件头，https://cdn.kernel.org/pub/linux/kernel/v1.1/linux-1.1.73.tar.gz#net/inet/dev.c。存档 `D-40-v1173-backlog-300.txt` 第 19 到 20 行。

2.0.0（1996 年 6 月 9 日）里 `INET_BH` 改叫 `NET_BH`，结构不变，处理循环是“队列不空就一直处理”，没有数量和时间限制（`D-24-v20-net-bh.txt` 第 43 行）。2.2.0 的循环里多了一句“给别的下半部一个机会”：跑了超过一个时钟滴答就跳出去（`D-27-v22-net-bh.txt` 第 61 到 63 行）。哪一版加的、谁加的，没有查到。300 这个数后来还会再出现（§8.3 的 2.3.43、2.6.13）。

#### 1999 到 2000 年：全机一个下半部，改成每个 CPU 一份队列和一个软中断（2.3.15 之后到 2.3.43）

改之前，所有 CPU 共用一个队列、同一时刻只有一个下半部在跑；改之后每个 CPU 各有一份队列和一个收包的软中断，互相不用等。Kuznetsov 的补丁说明写明，这个补丁是 David Miller 为 Ultra（SPARC 机器）做的，他改了一点，“功劳归 Dave，错归我”（`D-09-lwn-readme-softnet.txt` 第 20 到 21 行）。补丁系列从 2.3.15（1999 年 8 月 25 日）之后开始，按补丁名里的日期，1999 年 9 月 3 日那一版把 softnet 改成软中断，分出收包和发包两个；9 月 18 日那一版把老的下半部改成 tasklet（和软中断同期出现的另一种稍后执行的办法，这里不展开；`D-09-lwn-readme-softnet.txt` 第 56 到 57 行、第 110 行）。2.3.43（2000 年 2 月 10 日）合入：驱动接口大改，David Miller 当天为驱动作者发了改法说明（`Y-39-miller-softnet-readme.txt` 第 18 到 20 行）。从这一版起，下半部这个词让位给软中断（softirq）：Kuznetsov 在 `softirq.c` 的文件头里写“老的在 2.2 里还行，在 2.3 里就不道德了”（`Y-68-v2343-softirq-head.txt` 第 13 行），并列出“网络接收软中断是多线程的，不需要全局串行化”（第 36 到 37 行）。

到 2.4.0，`netif_rx` 找当前 CPU 自己的那份数据，把包放进它的队列，再在这个 CPU 上触发收包软中断（`D-32-v240-netif-rx.txt` 第 17 行、第 29 到 30 行）。一次软中断最多处理多少包，在 2.3.43 和 2.4.0 里都有限制：预算是 `netdev_max_backlog`，也就是 300，同时受一个时钟滴答限制；超了就记一笔“被挤掉”、把软中断重新挂上，下一轮再来（`D-34-v240-net-rx-action-b.txt` 第 20 到 21 行、第 53 到 54 行）。把队列上限拿来当一次的预算，为什么这样，没有找到说明。

#### 2001 年：软中断被触发了却没人跑，加内核线程接手（2.4.7-pre5）

改之前，软中断有时在被触发之后一直没有被执行；改之后，每个 CPU 有一个专门的内核线程（ksoftirqd），没跑完的软中断交给它，由调度器安排时间。起因是 Ingo Molnar 2001 年 5 月 26 日的报告：某些千兆网卡的 TCP 延迟是 300 到 400 微秒，应该是 100 到 200，自从 softnet 进主线就这样。原因是 x86 上两种情况下软中断被漏掉，他量到：

> i measured as long as 140 milliseconds (!!!) latency between softirq activation and softirq execution in certain cases.

意思是：我量到某些情况下，从软中断被触发到真正执行，最长隔了 140 毫秒。

来源：Ingo Molnar，[patch] severe softirq handling performance bug, fix, 2.4.5，2001-05-26，https://lkml.iu.edu/hypermail/linux/kernel/0105.3/0532.html。存档 `D-45-lkml-molnar-softirq-bug-0532.txt` 第 54 到 55 行。

Andrea Arcangeli 给出的补丁是 ksoftirqd。他的说明是：它只用来治快路径处理不好的两种情况，一是空闲任务时最长 1/HZ 的延迟，二是软中断在执行中又被标记为待处理（`D-47-lkml-andrea-ksoftirqd-0724.txt` 第 20 到 25 行）。David Miller 当时公开反对：

> Again, I am totally against ksoftirqd, I think it's a completely dumb idea. Softirqs were meant to be as light weight as possible, don't crap on them like this with this heavyweight live lock "solution".

意思是：我再说一遍，我完全反对 ksoftirqd，我认为这是个彻底愚蠢的主意；软中断本来就是要尽可能轻，别用这种沉重的活锁“解决办法”去糟蹋它。

来源：David S. Miller，Re: [patch] severe softirq handling performance bug, fix, 2.4.5，2001-05-27，https://lkml.iu.edu/hypermail/linux/kernel/0105.3/0710.html。存档 `D-46-lkml-miller-vs-ksoftirqd-0710.txt` 第 51 到 53 行。

Kuznetsov 第二天写，Andrea 的补丁（也许要改进）是解决这件事唯一看得见的方向（`D-48-lkml-kuznetsov-softirq-0861.txt` 第 28 到 29 行）。Linus Torvalds 把它合进 2.4.7-pre5（这个提交的标题是 v2.4.6.4 到 v2.4.6.5），说明里写“软中断的整理和修复，大家又高兴了”，并说他改了一些细节（`D-42-bk-ksoftirqd-commit.txt` 第 14 到 15 行）。2.4.7-pre5 的发布日期没有查到，只知道在 2.4.6（2001 年 7 月 4 日）和 2.4.7（2001 年 7 月 20 日）之间。常见的说法把 ksoftirqd 算在 Ingo Molnar 名下；邮件和提交里是 Ingo 发现问题，Andrea 写补丁，Linus 改了细节后合入，Miller 反对。

#### 2002 年：包太多时关掉网卡的接收中断，改成软中断里轮询（NAPI，2.5.7，2.4.20 已带）

改之前，每收一个包网卡中断一次，包一多 CPU 就全花在中断上；改之后，网卡来第一个包时中断一次，驱动随即关掉这块网卡的接收中断，之后由软中断反复去网卡里取包，取空了再打开中断。论文里的做法是：

> NAPI is a way for dealing with high packet load.  It allows the driver to disable the RX interrupts on the card and enter a polling mode.  Another way to describe NAPI would be as implicit mitigation.  Once the device enters this polling mode, it will exit back to interrupt based processing when the receive packet queue is purged.

意思是：NAPI 是应对高包量的办法，允许驱动关掉网卡的接收中断进入轮询模式；也可以说它是隐式的中断合并；设备进入轮询模式后，收包队列清空时再退回中断方式。

来源：David S. Miller，合入提交“Integrate NAPI work done by Jamal Hadi Salim, Robert Olsson, and Alexey Kuznetsov”的说明，2002-03-13，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=abb85ec3ab0ba0029a081cc9f5e1e92fd3137942。存档 `D-41-bk-napi-commit.txt` 第 18 到 23 行。

作者是 Jamal Hadi Salim、Robert Olsson、Alexey Kuznetsov；论文自己写，NAPI 是受 Mogul 和 Ramakrishnan 论文启发的折中办法（`D-37-napi-paper-intro.txt` 第 147 行）。提交日期是 2002 年 3 月 13 日，对应 2.5.7（这个版本号查自内核仓库的标签，没有存档页面）；2.4.20（2002 年 11 月 28 日，`Y-06-kernelorg-dir-v24.txt`）的源码里已经有 NAPI（`D-58-v2420-dev-c-napi.txt` 第 8 行、第 36 行）。包留在网卡自己的收包环上，不再先进全机队列；每块网卡每轮最多送上去一个配置好的数量（论文叫 quota，现在叫权重），超了就排到队尾（`D-37-napi-paper-intro.txt` 第 149 行、第 155 行）。到 7.0，网卡驱动的中断回调里只做两件事：关掉这个队列的中断，把轮询挂到当前 CPU 的待轮询表上（`D-53-v70-virtio-irq.txt` 第 5 到 12 行、第 19 到 20 行）。第三篇 §6.3 的实测里，硬件中断那一行就是这一步。

#### 2002 年：老下半部删除，定时器先改成每个 CPU 一个 tasklet，再改成软中断（2.5.40，2.5.48）

改之前，定时器是老下半部之一，和别的下半部互斥；改之后，定时器不再和它们互斥，能在多个 CPU 上同时跑。2002 年 9 月 28 日，Ingo Molnar 的补丁把老下半部全部删除，说明里写“随着 `TIMER_BH` 被去掉，现在是把老下半部永远去掉的时候”（`D-43-bk-smptimers-commit.txt` 第 16 到 18 行），定时器改成每个 CPU 一个 tasklet；11 月 16 日，Matthew Wilcox（HP）说定时器在 tasklet 这一层模拟软中断“有点多余”，改成直接用软中断（`D-44-bk-timer-softirq-commit.txt` 第 13 到 15 行）。版本号来自 Wilcox 2003 年的概括：2.5.40 去掉下半部，2.5.48 改用软中断（`D-57-wilcox-ill-do-it-later.txt` 第 235 到 240 行，这份是回顾文章）。1.0 一开始为什么把定时器放进下半部，没有找到作者的说明；从代码看，网络的定时器遇到网络下半部正忙就把自己推迟 10 个滴答（`D-22-v10-net-timer.txt` 第 15 到 18 行）。

#### 2005 年：一次软中断的预算有了自己的名字（2.6.13）

改之前，“队列最多放多少”和“一次软中断最多处理多少”共用同一个变量，都是 300；改之后分成两个。2005 年 6 月 23 日，Stephen Hemminger 提交，进 2.6.13（2005 年 8 月 28 日）；说明里写：

> Separate out the two uses of netdev_max_backlog. One controls the upper bound on packets processed per softirq, the new name for this is netdev_budget; the other controls the limit on packets queued via netif_rx.

意思是：把 `netdev_max_backlog` 的两种用法分开：一个管每次软中断最多处理多少包，新名字是 `netdev_budget`；另一个管通过 `netif_rx` 排队的上限。

来源：Stephen Hemminger，[NET]: Separate two usages of netdev_max_backlog.，2005-06-23，https://github.com/torvalds/linux/commit/51b0bdedb8e784d0d969a6b77151911130812400。存档 `D-56-git-netdev-budget.txt` 第 13 到 16 行。

同一条说明还写了“把默认值调大，适应更快的处理器”（第 18 行）。到 7.0，预算是 300 个包，时间上限是 2 个时钟滴答；每个 CPU 的收包队列上限是 1000；每个 NAPI 对象的权重是 64（`D-51-v70-hotdata.txt` 第 11 到 13 行、第 16 行、第 19 行）。这就是第三篇说的：64 是每块网卡一轮的上限，整个软中断一次最多 300 个包或 2 个滴答。软中断整体最多重来 10 次或 2 毫秒，用完交给 ksoftirqd（`D-52-v70-softirq-c.txt` 第 43 到 44 行；ksoftirqd 那段注释从 2.4.7-pre5 起文字没变，第 5 到 8 行）。此后还有两次扩展：2013 年 6 月 10 日 Eliezer Tamir（Intel）的补丁让套接字层直接去轮询网卡队列，默认关闭，在 3.11（`D-54-git-busy-poll-first.txt` 第 13 到 17 行）；2021 年 2 月 8 日 Wei Wang（Google）的补丁允许把轮询放进专用线程，在 5.12（`D-55-git-threaded-napi.txt` 第 11 行）。这两次的起因没有细查。

### §8.4 没走的路

- 取消软件中断、直接用轮询线程。Mogul 和 Ramakrishnan 的论文提过这一条（`D-38-mogul-livelock-1996.txt` 第 499 行）。NAPI 取的是折中：第一个包中断，之后轮询。
- 软中断不交给线程，每次从陷阱返回都执行。David Miller 在反对 ksoftirqd 的同一封邮件里提出（`D-46-lkml-miller-vs-ksoftirqd-0710.txt` 第 46 到 49 行），当时没有被采用。
- 网卡硬件流控（HFC）和“随机说谎”的估计器，是 NAPI 之前 Linux 自己的办法。论文说 HFC 非常依赖具体硬件，随机说谎的代码在 2.4 里被注释掉，因为解决不了一般情况（`D-37-napi-paper-intro.txt` 第 95 行、第 107 行）。

另一条路是 Van Jacobson 2006 年的 netchannels：想让协议处理尽量在应用所在的 CPU 上做，去掉共享数据和锁。David Miller 2006 年 4 月 20 日写，别指望有大进展，短期内别指望有超出“接收时从通道到软中断的包处理”的东西（`L-31-miller-vj-netchannels-2006.txt` 第 28 到 29 行）。Kuznetsov 2006 年 7 月 18 日的回答是：

> It is an amazing toy. But I see nothing, which could promote its status to practical. Exokernels used to do this thing for ages, and all the performance gains are compensated by overcomplicated classification engine, which has to remain in kernel and essentially to do the same work which routing/firewalling/socket hash tables do.

意思是：这是个惊人的玩具，但我看不出有什么能让它变得实用；外核系统早就做这种事，所有性能收益都被过于复杂的分类引擎抵消，这个引擎必须留在内核里，本质上做的是路由、防火墙、socket 哈希表已经在做的事。

来源：Alexey Kuznetsov，Re: Netchannles: first stage has been completed. Further ideas.，2006-07-18，https://marc.info/?l=linux-netdev&m=115326375702621&w=2。存档 `L-33-marc-netchannels-115326375702621.txt` 第 71 到 75 行。

### §8.5 留下的遗憾

- softnet 带来了包乱序：同一条连接的两个包先后到达，可能被分给两个 CPU，后一个先处理完。NAPI 论文自己承认这一点（`D-37-napi-paper-intro.txt` 第 115 行）。
- ksoftirqd 什么时候该出手，到 2003 年还有争论：Wilcox 写有人认为现在的触发太积极，应该留给更严重的过载（`D-57-wilcox-ill-do-it-later.txt` 第 155 到 156 行）。
- 数字没有说明。Mogul 的实验里每轮 10 到 20 个包最稳定（`D-38-mogul-livelock-1996.txt` 第 824 到 826 行），Linux 用的是 64 和 300，没有找到理由，也没有找到参考 Mogul 的说法。7.0 里 2 毫秒和 10 次，注释只写“通过实验定下来的”，没有写实验（`D-52-v70-softirq-c.txt` 第 38 行）。
- 0.98 里 `dev_rint` 开头的注释说它只把数据取出来就返回（`D-14-v098-dev-rint.txt` 第 5 行），可是函数后半部分仍然取出包、调协议处理函数（第 143 行）。从代码看注释和代码对不上，没有找到作者的说明。
- 2.3.43 起预算变量的名字拼成了 `bugdet`（`Y-37-v2343-dev-c-rxaction.txt` 第 12 行），到 2.6.12 已是 `budget`（`D-49-v2612-dev-c-napi.txt` 第 82 行）。

### §8.6 时间表

| 时间 | 内核版本 | 谁 | 改了什么 | 凭据 |
|---|---|---|---|---|
| 1992-09-29 | 0.98 | 没查到 | 驱动的中断函数里收包、排队、直接调协议处理 | `D-14-v098-dev-rint.txt`、`D-15-v098-we-interrupt.txt` |
| 1994-03-14 | 1.0 | 没查到 | 中断里只排队并标记，稍后由全机唯一的下半部处理 | `D-16-v10-netif-rx.txt`、`D-17-v10-inet-bh.txt`、`D-30-v10-ret-from-sys-call.txt` |
| 发布日期没查到 | 1.1.73 | Alan Cox | 队列上限从 100 加到 300 | `D-40-v1173-backlog-300.txt` |
| 1999-01-25 | 2.2.0 | 没查到 | 一轮处理超过 1 个滴答就停；全机一个下半部（2.0.0，1996-06-09，改名 NET_BH，无上限） | `D-24-v20-net-bh.txt`、`D-27-v22-net-bh.txt`、`D-28-v22-softirq-c.txt` |
| 1999-03 | 2.2.2 | Mindcraft（Microsoft 出资） | 四 CPU 四网卡，NT 快 2.5 倍和 3.7 倍 | `D-01-mindcraft-report-pdf.txt` |
| 1999-08 到 1999-09 | 2.3.15 之后 | Kuznetsov，补丁来自 Miller | softnet 补丁系列：收发拆开，改软中断，老下半部改 tasklet | `D-09-lwn-readme-softnet.txt` |
| 2000-02-10 | 2.3.43 | Kuznetsov、Miller | 每个 CPU 一份队列，收包软中断 | `Y-05-kernelorg-dir-v23.txt`、`Y-68-v2343-softirq-head.txt`、`Y-39-miller-softnet-readme.txt`、`D-32-v240-netif-rx.txt`、`D-34-v240-net-rx-action-b.txt` |
| 2001-05-26 到 2001-07 | 2.4.7-pre5 | Molnar 报告；Andrea Arcangeli 补丁；Linus 合入 | 每个 CPU 一个 ksoftirqd 线程 | `D-45-lkml-molnar-softirq-bug-0532.txt`、`D-46-lkml-miller-vs-ksoftirqd-0710.txt`、`D-47-lkml-andrea-ksoftirqd-0724.txt`、`D-42-bk-ksoftirqd-commit.txt` |
| 2002-03-13 | 2.5.7（2.4.20 已带，2002-11-28） | Miller 合入；Salim、Olsson、Kuznetsov | NAPI：关接收中断，软中断里轮询 | `D-41-bk-napi-commit.txt`、`D-37-napi-paper-intro.txt`、`D-58-v2420-dev-c-napi.txt` |
| 2002-09-28 与 2002-11-16 | 2.5.40、2.5.48 | Molnar；Wilcox | 老下半部删除，定时器先改 tasklet，再改软中断 | `D-43-bk-smptimers-commit.txt`、`D-44-bk-timer-softirq-commit.txt`、`D-57-wilcox-ill-do-it-later.txt` |
| 2005-06-23 | 2.6.13 | Stephen Hemminger | 软中断预算从队列上限里分出，叫 netdev_budget | `D-56-git-netdev-budget.txt` |
| 2013-06-10 与 2021-02-08 | 3.11、5.12 | Eliezer Tamir；Wei Wang | 套接字层忙轮询；轮询放进专用线程 | `D-54-git-busy-poll-first.txt`、`D-55-git-threaded-napi.txt` |

### §8.7 和硬条件对一下

| 哪次改动 | 当时出了什么事 | 对上哪条硬条件 |
|---|---|---|
| 0.98 到 1.0：中断里只排队，稍后处理 | 包随时到，处理太久会占住中断；0.98 的注释自己说可能很久 | C7·进程不一定在场（包到了不能等程序，由内核先收下） |
| 1.1.73 到 2.2：队列上限和一轮时间限制 | 多播视频时队列放不下；一轮处理太久，别的下半部饿着 | 不是八条里的哪一条，是用法变了 |
| 2.3.43：每个 CPU 一份 | 四个 CPU 时全机一个下半部成了瓶颈 | 不是八条里的哪一条，是机器变了 |
| 2.4.7-pre5：ksoftirqd | 软中断被触发后最长 140 毫秒没人执行 | 不是八条里的哪一条，是内核里漏了两个执行时机 |
| 2.5.7：NAPI | 网卡变快，每包一次中断把 CPU 占满 | 不是八条里的哪一条，是网卡变快了 |
| 2.5.40 到 2.5.48：定时器 | 老下半部全机互斥，定时器要能在多个 CPU 上同时跑 | 不是八条里的哪一条，是机器变了 |

这一节对付的硬条件只有一条，C7·进程不一定在场：包到的时候程序可能不在，内核得自己先收下、自己处理。从 0.98 到 7.0 这一点没变。变的是“在哪里处理”：先在硬件中断里，再在全机一个的下半部里，再在每个 CPU 的软中断里，包太多时再换成关中断轮询。逼着它变的主要是机器和用法，不是八条里的别的条件。

这一节可以带走的做法：中断里只做记账，慢的活留到稍后，这一节里出现了两次，0.98 到 1.0 把协议处理挪出中断，2002 年的 NAPI 又把“每包一次中断”换成“第一个包中断、之后轮询”。稍后做的那一步要有上限，用不完就让出去，这一节里也出现了几次：2.2 的一个滴答，2.4.0 的 300 个包，2001 年交给线程，7.0 的 2 毫秒和 10 次。

三个入口都会进到同一份连接记录里，可能同时碰它，怎么不撞？

## §9 一把锁和待办队列

先说结论：程序在读写一条连接的记录时，网络那一侧收到的包不能等，也不能动这份记录，所以 1992 年的第一版网络代码（0.98）就让包先排进待办队列，程序放手时再处理。1999 年（2.3.4pre1）为了多个 CPU，保护办法换成了现在的样子。待办队列到 2010 年（2.6.34）才有上限，起因是普通用户靠本机回环上的 UDP 就能耗光内存。2012 年起，程序占着时到点的事也改成放手时补做。

第三篇 §6.4 讲的是它现在的样子：记录上有一把小锁，加上一个"程序占着"的标记，软中断遇到占着就把包挂进待办队列，§6.8 实测了挂进待办的包在程序放手时才被处理、才被确认。这一节讲这个样子是怎么来的。

![§9 示意图：占用标记和待办队列从 1992 年到 7.0 的四个时期](pics/04-evo-e.svg)

### §9.1 最早的样子

这个办法在 Linux 第一版网络代码（0.98，1992-09-29，net-1 的网络代码）里就有了。先说为什么需要它：因为连接的记录是公用的，程序（通过系统调用）在改它的时候，收包的一侧也要改它（C7·进程不一定在场 带来的两个入口碰同一份记录）；要解决的是两边不能同时改；所以有了两样东西：一个记录"程序正占着"的标记，和一个"占着的时候到的包先放这里"的队列。

0.98 里标记叫 `sk->inuse`（1 位），队列叫 `sk->back_log`，是个环形双向链表。当时只有一个 CPU，所谓同时，是程序做到一半被中断打断，所以保护靠 `cli()` 和 `sti()`（关中断、开中断）就够了。收包的函数先关中断，再看标记：

> cli();
>
> /* we may need to add it to the backlog here. */
> if (sk->inuse)

意思是：先关中断，然后看这条连接是不是被占着；注释说"可能需要在这里把它加进 backlog"。

来源：net-1 网络代码，Linux 0.98，`net/tcp/tcp.c`，1992-09-29，https://cdn.kernel.org/pub/linux/kernel/Historic/old-versions/#linux-0.98:net/tcp/tcp.c。存档 `E-01-v098-inuse-backlog.txt` 第 30 到 33 行。

占着就把包挂到 `back_log` 队尾，开中断返回；没占着，就自己把 `inuse` 置 1（存档第 51 到 52 行），当场处理。程序放手时调 `release_sock()`：关中断，只要 `back_log` 不空，就一个一个取出来处理，处理完把标记清 0。这个队列没有任何长度判断，来多少挂多少（存档第 30 到 52 行、第 60 到 93 行里找不到长度的比较）。1.0（1994-03-14）的 `net/inet/tcp.c` 里这几段一字不差还是同一套（`E-02-v10-inuse-backlog.txt`）。

对照一下 BSD。4.3BSD 没有待办队列：程序调进 TCP 的入口 `tcp_usrreq()` 开头先抬高中断优先级（`int s = splnet();`），网络的软中断因此根本进不来，结尾再放回（`E-41-bsd43-tcp-usrreq-splnet.txt` 第 58 行、第 313 行）。BSD 的做法是"程序在里面时，不让网络那一侧进来"，Linux 的做法是"网络那一侧进来了，发现程序在里面就先存起来"。Linux 作者为什么选后者，没有找到原话。

### §9.2 出了什么事

有两件事先后逼着这套东西改。

第一件，多个 CPU。"关中断就等于独占"只在一个 CPU 上成立。1.3.65（1996-02-17）的源码注释自己写明了这个前提：

> This is only ever called from a user process context, hence (until fine grained SMP) its safe.

意思是：这个函数只会在用户进程的上下文里被调用，所以（在细粒度 SMP 出现之前）它是安全的。

来源：Linux 1.3.65 里 `__release_sock()` 前的注释，1996-02-17，https://cdn.kernel.org/pub/linux/kernel/v1.3/linux-1.3.65.tar.gz#include/net/sock.h。存档 `E-03-v1365-lock-sock.txt` 第 68 到 69 行。

这不是八条硬条件里的哪一条，是机器变了：一台机器上有了不止一个 CPU，同一份记录可以在两个 CPU 上同时被碰。

第二件，待办队列没有上限，可以被灌满内存。2010 年 Zhu Yi（Intel）提交"给 socket 待办加上限"，说明里写的起因是：

> We got system OOM while running some UDP netperf testing on the loopback device.

意思是：在本机回环网卡上跑 UDP 的 netperf 测试时，我们的系统内存耗尽了。

来源：Zhu Yi，"net: add limit for socket backlog"，2010-03-04，https://github.com/torvalds/linux/commit/8eae939f1400326b06d0c9afe53d2a484a326871。存档 `E-19-git-limit-backlog-2010.txt` 第 13 到 14 行。

他在说明里把它定性为安全漏洞：没有特权的用户可以把系统搞崩（存档第 19 到 20 行）。原因他也写了：接收方程序在 `release_sock()` 里把待办搬进接收队列时，软中断是开着的，几个发送方一直灌，这个循环几乎永远不结束，待办里的包把全部内存吃光（第 22 到 27 行）。他还指出不限于 UDP，任何用待办队列的协议都可能受影响（第 29 到 31 行）。

其余几次改动各有各的起因，放到下面各次里讲。

### §9.3 怎么一步步改成现在这样

#### 1996 到 1999 年：占用标记换成计数，再换成原子计数（1.3.65 到 2.2.0）

程序占着记录原来靠关中断保证，多个 CPU 要来了，关中断管不住别的 CPU，于是这几年先给"占用"起了名字、把 1 位标记换成计数，再把计数换成多个 CPU 同时改也不会改乱的计数（原子变量）。1.3.65（1996-02-17）第一次出现 `lock_sock()` 和 `release_sock()` 这两个名字，队列也换成标准的队列结构（`E-03-v1365-lock-sock.txt`）。这次提交没有作者和说明，没有找到是谁写的、为什么这么改，只有上面引的那句注释。

1998 年 8 月（2.1.118 与 2.1.119 之间的 2.1.119pre1），计数改成原子变量，加锁时多做一步：等下半部（软中断的前身，硬件中断里只做最少的事，剩下的留到稍后一个统一的时刻做）当前正在跑的那一轮结束（`E-05-v220-sock-readers.txt` 第 56 到 57 行；日期见 `E-43-kernelorg-dir-v21.txt`）。这是为多个 CPU 做的第一步，作者和理由没有找到。2.2.0（1999-01-25）里收包入口只看这个计数，不为 0 就挂进待办队列（第 113 到 117 行）。这三版里加锁都不会睡眠：已经有人占着时，计数只是再加 1（第 44 到 64 行）。

#### 1999 年：换成自旋锁加占用标记，程序可以睡着等（2.3.4pre1）

多个 CPU 可以同时跑软中断，只靠计数管不住；而程序在记录里干活可以很久、可以睡，不能让别的 CPU 在这段时间里一直空转着等。所以 1999 年把保护换成两层：一把很短的自旋锁（拿不到就原地空转着等的锁，只用来保护很短的几条指令）管软中断和程序之间，占用标记加等待队列管程序和程序之间，遇到占着的程序可以睡着等。2.3.4pre1（1999-05-17 到 06-01 之间）出现这个结构，Linus Torvalds 在这一版的提交说明里把它称作新的可扩展的网络代码：

> There's a pre-2.3.4-1 out there in "testing" on ftp.kernel.org, which has the new scalable network code (well, the first cut of it, anyway).

意思是：ftp.kernel.org 的 testing 目录里有 pre-2.3.4-1，它带着新的、可扩展的网络代码（不过只是第一版）。

来源：Linus Torvalds，提交说明 "pre-2.3.4.."，1999-05（2.3.3 是 1999-05-17，2.3.4 是 1999-06-01；提交里写的日期 1999-05-14 比 2.3.3 还早，是导入时填的，不可信），https://cdn.kernel.org/pub/linux/kernel/v2.3/testing/。存档 `E-39-old-v234pre1-announce.txt` 第 13 到 14 行。

这一版的源码注释写明了两样东西各管什么：

> This is the per-socket lock. The spinlock provides a synchronization between user contexts and software interrupt processing, whereas the mini-semaphore synchronizes multiple users amongst themselves.

意思是：这是每个 socket 一把的锁。自旋锁用来在用户上下文和软中断处理之间同步；"小信号量"（占用标记加等待队列）用来让多个用户（进程）之间互相同步。

来源：Linux 2.3.4pre1，`include/net/sock.h`，1999 年 5 月 17 日到 6 月 1 日之间，https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.4.tar.gz#include/net/sock.h（内容取自 "pre-2.3.4.." 这次提交，不是 2.3.4 压缩包本身）。存档 `E-06-v234pre1-spinlock-lock.txt` 第 6 到 9 行。

用户一侧的 `lock_sock()` 遇到已经被占着时，放开自旋锁、睡眠，醒来再抢。从代码看是这样：自旋锁只保护"改标记、挂队列"这几条指令，占用标记负责"程序在里面干活，可以很久，可以睡"；没有找到作者对这个分工的说明。这一版提交没有署名，作者没有找到；同一次提交里的 `sock.h` 带有 `-DaveM` 的注释，只能说明 David S. Miller 改过这个文件，不能说明锁是他写的。常见的说法是锁是 Alexey Kuznetsov 做的，没有找到凭据。这段注释一直留到 7.0：v7.0 的 `include/net/sock.h` 里同一句还在（`E-15-v70-sock-h-lock-backlog.txt` 第 7 到 9 行）。

#### 2000 到 2017 年：加上 prequeue 并放开锁处理待办，prequeue 后来又删掉（2.3.41pre2 到 4.14）

2000 年以前，包到了要么当场处理，要么挂进待办；2000 年又加了第三条路：程序已经睡在 read 里等数据时，包不由软中断处理，留给醒来的程序自己处理（这条路叫 prequeue）；十几年后用的人少了，2017 年又把它删了。这一次有两件事。

第一，2.3.41pre2（2000-01-21 到 01-28 之间）里处理待办的做法也改了：先把待办队列整个取走、放开自旋锁，再逐个处理（`E-10-v2341pre2-prequeue-first.txt` 第 127 到 145 行）。之前处理待办时一直拿着自旋锁，别的 CPU 在这段时间都进不来。这次改动没有提交说明，没有找到理由。

第二，同一版加了 prequeue。它的想法来自 Van Jacobson 1993-09-07 写给 Craig Partridge 的一封邮件，讲他的内核里 TCP 接收怎么做：包到了，就放进连接的一个队列，等接收的进程自己在自己的上下文里一边取、一边处理：

> The TCP protocol processing is done as we remove packets from the queue & copy their data to user space (and since we're in process context, it's possible to do a checksum-and-copy).

意思是：TCP 协议的处理是在我们把包从队列里取出、把数据拷给用户空间的时候做的（因为在进程上下文里，可以一边校验一边拷贝）。

来源：Van Jacobson，Re: query about TCP header on tcp-ip，1993-09-07，https://web.archive.org/web/2015/ftp://ftp.ee.lbl.gov/email/vanj.93sep07.txt（原始位置 ftp://ftp.ee.lbl.gov/email/vanj.93sep07.txt）。存档 `E-37-vj-1993-header-prediction-mail.txt` 第 55 到 58 行。

在 Linux 里，要解决的是同样的事：程序睡在 read 里等数据时，处理的开销可以算在读数据的进程头上。所以收包的入口先看占用标记，没占着再问 prequeue 收不收（条件是有任务睡在 read 里等数据），收了就返回，不收才当场处理（`E-10-v2341pre2-prequeue-first.txt` 第 27 行、第 46 到 53 行）。2.4.0（2001-01-04）里收包入口就是这三路：没占着先试 prequeue，不行再当场处理；占着就挂进待办（`E-08-v240-socket-lock.txt`、`E-09-v240-prequeue-vj-comment.txt`）。

这次加 prequeue 没有提交说明，也没有找到宣布它的邮件，唯一的原话是源码注释，只署了缩写 `--ANK`，没有写全名。更早的 1.1.25 和 1.2.0 的源码文件头作者表里有 "A.N.Kuznetsov"（存档 `Y-78-v1125-afinet-head.txt` 第 21 行、`Y-27-v12-tcp-c-head.txt` 第 122 行），缩写和这个名字对得上，但注释本身没有写全名。注释写的是：

> Packet is added to VJ-style prequeue for processing in process context, if a reader task is waiting. Apparently, this exciting idea (VJ's mail "Re: query about TCP header on tcp-ip" of 07 Sep 93) failed somewhere. Latency? Burstiness? Well, at least now we will see, why it failed. 8)8)

意思是：如果有读数据的任务在等，包就被加进 VJ 风格的 prequeue，留到进程上下文里处理。这个令人兴奋的主意（VJ 1993 年 9 月 7 日那封邮件）好像在哪里失败了。是延迟？是突发？不管怎样，现在我们至少能看看它为什么失败了。

来源：`--ANK`，`include/net/tcp.h` 里 `tcp_prequeue()` 前的注释，Linux 2.3.41pre2，2000 年 1 月 21 日到 28 日之间，https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.41.tar.gz#include/net/tcp.h。存档 `E-10-v2341pre2-prequeue-first.txt` 第 17 到 21 行。

这条注释从 2.3.41pre2 到 4.13 一直没变（2.4.0、2.6.12-rc2、4.13 的存档里都在）。2003-01-26（2.5.60），David S. Miller 在 Andi Kleen 的补丁基础上加了 `tcp_low_latency` 这个可调项（管理员能改的内核参数），作用是关掉 prequeue（`E-12-bk-tcp-low-latency-2003.txt`）。

prequeue 的结局是 2017-07-30 由 Florian Westphal 删除，进了 4.14（2017-11-12）。他写的理由全文只有一句，其中 epoll 是一个线程同时等很多条连接的办法：

> In practice, this doesn't happen anymore that often because nowadays servers tend to use an event driven (epoll) model.

意思是：实际上这种情况已经不那么常见了，因为现在的服务器倾向于用事件驱动（epoll）的模型。

来源：Florian Westphal，"tcp: remove prequeue support"，2017-07-30，https://github.com/torvalds/linux/commit/e7942d0633c47c791ece6afa038be9cf977226de。存档 `E-23-git-remove-prequeue-2017.txt` 第 19 到 20 行。

说明里还写了前提：它只在被处理的 socket 属于一个正阻塞在该 socket 上 recv 的进程时才有用；普通客户端程序（浏览器）又常常并行开很多条连接；测量上只有 netperf 从主机到本地虚拟机有约 4% 的影响，用 ixgbe 网卡的两台物理机之间没有变化（第 16 到 28 行）。同一批提交里还删了 `tcp_low_latency`（`E-32-git-remove-low-latency-sysctl-2017.txt`）。这不是八条里的哪一条，是用法变了：读数据的程序从"一个进程睡在一个 read 上"变成了 epoll。

#### 2010 到 2024 年：待办队列第一次有上限，上限的算法后来改了四次（2.6.34 到 6.10）

待办队列原来没有上限，一个程序占着记录不放，待办就可以一直长，把整台机器共用的内存耗光；2010 年起给它加了上限，之后上限的算法又改了几次。因为被灌满的是大家共用的内存（最接近 C8·一台机器上很多程序），要解决的是别让一个程序的待办耗光内存，所以 2010-03-04，Zhu Yi 的提交进了 2.6.34（2010-05-16）：待办累计的字节数记在 `sk_backlog.len`，挂进去时检查，超过就返回"没有缓冲空间"，调用者把这个包丢掉（`E-35-v2634-sk-add-backlog.txt` 第 21 到 22 行）；上限的初值是接收缓冲区的两倍（第 36 行）。丢得起，是因为这些包还没被处理，没有被确认，发送方的底稿还在，会重发（C1·发包带上指纹）。同一次提交里，程序放手处理完待办以后把 `len` 清零，注释写的是这样才不会在有人乱灌时无限循环，这句注释 7.0 里还在（`E-16-v70-sock-c-lock-release.txt` 第 56 到 59 行）。

之后这个上限的算法改了四次，起因各不相同，这里一起列出，不再按年份分开：

- 2.6.35（2010-08-01），2010-04-27，Eric Dumazet：只限待办自己不够，把接收队列已占的内存也算进去。他的说明开头是"现在的上限不足以真正挡住 DDoS"，并给了数字：8 核机器、多队列网卡下，单流 UDP 接收方每秒处理的包从约 100 个到约 200,000 个（`E-20-git-rmem-backlog-2010.txt` 第 13 到 25 行）。
- 3.5（2012-07-21），2012-04-22，Dumazet：对 TCP 太紧。发送方通常调大发送缓冲区，但接收缓冲区一直是默认的 87380，待办因此太小，10Gb 以上的链路上收到的确认被丢掉了。改成接收缓冲区加发送缓冲区；接收方关掉 GRO/LRO（收的时候内核或网卡把小包合并成大的）的单流 netperf 从 6050 提高到 7500 Mbit/s（`E-21-git-sk-add-backlog-too-aggressive-2012.txt` 第 13 到 27 行）。
- 4.9（2016-12-11），2016-08-27，Dumazet：丢包率 1% 到 10% 的网络里 SACK 块很多，忙的发送方会因为这些包要进待办而丢掉它们，所以在上限上再加 64 KB。说明里没有解释为什么是 64（`E-34-git-add-tcp-add-backlog-2016.txt` 第 34 到 36 行）。
- 6.10（2024-07-14），2024-04-23，Dumazet：公式里接收缓冲区的份量翻倍，用来吸收待办里出现的空档，很快的流里更常见（`E-33-git-backlog-premature-drops-2024.txt` 第 28 到 30 行）。

7.0 里的上限是接收缓冲区的两倍，加发送缓冲区的一半，再加 64 KB，最后不超过 32 位整数最大值（`E-17-v70-tcp-add-backlog.txt` 第 121 到 131 行）。

#### 2012 年：定时器和确认不再"过会儿再试"，改成放手时补做（3.6）

原来程序占着记录时，定时器到点只能自己重新排，过 50 毫秒再试，延迟没法预测；2012 年改成先打个标记，程序放手时顺带把这些事补做。因为程序占着记录时，定时器到点、确认要发、路径 MTU 降低的通知到了，也都不能去动记录（C7·进程不一定在场 的同一个问题）。2.4.0（2001-01-04）里重发定时器发现程序占着，就改成 `HZ/20`（50 毫秒）后再触发（`E-11-v240-timer-blocked.txt` 第 45 到 47 行）。

补做的入口 `tcp_release_cb()` 随 TSQ（TCP Small Queues）一起，由 Eric Dumazet 在 2012-07-11 的提交里加进来，进了 3.6（2012-09-30）：TSQ 的小任务发现程序占着连接时只设标志，等程序放手时发（`E-24-git-tsq-release-cb-2012.txt` 第 49 到 51 行）。2012-07-20 的提交把重发定时器和延迟确认定时器也改成这样，三天后又加了路径 MTU 降低的通知；这四个标志都在 3.6。他写的理由是：

> When a timer fires but finds the socket is owned by the user, it rearms itself for an additional delay hoping next run will be more successful.

意思是：定时器到点却发现 socket 被用户占着，就给自己再设一个延后的时间，指望下一次能成功。

来源：Eric Dumazet，"tcp: improve latencies of timer triggered events"，2012-07-20，https://github.com/torvalds/linux/commit/6f458dfb409272082c9bfa412f77ff2fc21c626f。存档 `E-25-git-timer-latency-release-cb-2012.txt` 第 17 到 19 行。

他接着举了例子：重发的定时器下一次尝试要等 50 毫秒，这让很多想让 TCP 延迟可预测的努力落空（第 21 到 23 行）。

#### 2016 到 2018 年：程序占得太久，途中清待办，挂进待办时合并（4.7 到 5.0）

原来程序占着记录的时间很长，收到的包在待办里堆着；2016 到 2018 年先让发送途中清一次待办，再让挂进待办的包和队尾的包合并，堆积就少了。2016-04-29（4.7，2016-07-24），Dumazet 让 `tcp_sendmsg()` 在发送途中清一次待办。因为很大的发送整个调用期间一直占着记录，收到的包在待办里停很久，他列的后果是快速重发的决定可能被拖延（`E-28-git-sk-flush-backlog-tcp-sendmsg-2016.txt` 第 13 到 16 行）；做法是每分配一个新的包容器前检查一次（第 28 到 31 行），并且特意保持占用不放开，不改成"放手再占"，免得破坏发送原来对应用提供的隐含原子性（第 37 到 40 行）。7.0 里是每累计 16 次检查一次（`E-07-v70-defer-sites.txt` 第 76 到 78 行）。

2018-11-27 提交、进了 5.0（2019-03-03）的另一次改动，是挂进待办时和队尾的包合并。要解决的是：没开 GRO 的接收方，程序卡在放手处理待办的循环里，软中断一直往待办里灌，灌到不得不丢。他给的数字：

> This patch brings ~60% throughput increase on a receiver without GRO, but the spectacular gain is really on 1000x release_sock() latency reduction I have measured.

意思是：这个补丁让没有 GRO 的接收方吞吐提高约 60%，但真正惊人的收益是他测到的 `release_sock()` 延迟降低到原来的千分之一。

来源：Eric Dumazet，"tcp: implement coalescing on backlog queue"，2018-11-27，https://github.com/torvalds/linux/commit/4f693b55c3d2d2239b8a0094b518a1e533cf75d5。存档 `E-22-git-tcp-add-backlog-coalesce-2018.txt` 第 24 到 26 行。

这两次都不是八条里的哪一条，是机器变了：网卡变快，包到得比程序处理得快，程序一次占着记录的时间里能堆出成千上万个包。

#### 2023 年：确认推迟到放手时发（6.7）

原来程序放手时把待办里的包逐个处理，每个包都可能当场回一个确认，确认又碎又多；2023 年改成把这些确认合成一个，推迟到放手那一步再发。2023-09-11，Dumazet 的一组提交进了 6.7（2024-01-07）。他的说明开头讲的就是原来的代价：

> Whenever the user thread releases the socket lock, it must first process all accumulated packets in the backlog, potentially adding latency spikes.

意思是：每当用户线程放开 socket 锁，它得先把待办里积压的包全部处理一遍，这可能带来延迟尖峰。

来源：Eric Dumazet，"tcp: defer regular ACK while processing socket backlog"，2023-09-11，https://github.com/torvalds/linux/commit/133c4c0d37175f510a10fa9bed51e223936073fc。存档 `E-26-git-backlog-ack-defer-2023.txt` 第 26 到 28 行。

做法是检测出现在正处在处理待办的过程中，把所有符合条件的确认合成一个，由 `tcp_release_cb()` 来发（第 37 到 39 行）。他给的数字：单条 TCP 流、200 Gbit 网卡、Intel Sapphire Rapids，吞吐从 100 Gbit/s 到 120 Gbit/s，每秒产生的确认从 240,000 降到 40,000，每秒待办丢包从 230 降到 0（第 43 到 47 行）。开关是可调项 `tcp_backlog_ack_defer`，默认开。这就是第三篇 §6.8 说的第四种发确认的时机：7.0 的源码里，处理待办的包时要当场回的确认，推迟到程序放开记录那一步再发，6.7 起有；第三篇的实验里这一种是 0 次，所以实验里的三种时机没有受影响。它同样排在包被处理、算进"已收到"之后。

同一组提交里还有一条：补做的入口不再放开占用。当年（3.14）放开它，是因为 prequeue 用到的校验和函数会打开下半部；

> __tcp_checksum_complete_user() being gone, we no longer have to release socket ownership in tcp_release_cb().

意思是：`__tcp_checksum_complete_user()` 已经没了，我们不再需要在 `tcp_release_cb()` 里放开 socket 的占用。

来源：Eric Dumazet，"tcp: no longer release socket ownership in tcp_release_cb()"，2023-09-11，https://github.com/torvalds/linux/commit/b49d252216e4f9e3030865b79d5ca16f050e4a19。存档 `E-27-git-no-release-ownership-2023.txt` 第 19 到 20 行。

这是 prequeue 删掉以后，留下的负担也跟着撤销。这次不是八条里的哪一条，是网卡变快了、一条流上待办里的包太多。7.0（2026-04-12）里放手时补做五件事：发数据的小任务、重发定时器、延迟确认定时器、路径 MTU 降低、推迟的确认（`E-18-v70-tcp-release-cb.txt` 第 6 到 10 行、第 47 到 48 行）。

### §9.4 没走的路

- BSD 的"抬高中断优先级"。Linux 没有走，没有找到 Linux 作者写"为什么不这样"的话。
- 处理待办时一直拿着自旋锁（2.3.4pre1 到 2.3.41pre2）。被 2.3.41pre2 放弃，没有找到理由，这一版没有提交说明。
- 待办上限只看接收缓冲区（2.6.34 到 3.5）。被 3.5 放弃，原话是"待办因此太小"（`E-21-git-sk-add-backlog-too-aggressive-2012.txt` 第 18 到 19 行）。
- 定时器遇到占用就 50 毫秒后重试（2.4.0 到 3.5）。被 3.6 放弃，原话见上面 2012 年那一段。
- 给 prequeue 加个数上限来救它。2016 年试过一次，加了"最多 32 个包"，理由是在他的测试机器上这相当于最长约 60 微秒的清空时间（`E-30-git-prequeue-care-2016.txt` 第 35 到 36 行），没有救回来，2017 年删除。
- Van Jacobson 2006 年在 linux.conf.au 讲稿里讲的 netchannels：把协议处理挪到收数据的进程所在的 CPU，用无锁队列。Linux 没有采用，Linux 一侧不采用的原话没有找到。

### §9.5 留下的遗憾

- 程序占着连接的这段时间，对方的包全在待办里，没人处理，也不会被确认（第三篇 §6.8 实测过）。放手时一次性处理，延迟突然变大；Dumazet 自己在 2023 年的说明里写过，待办里的包太多会增加意外丢包的机会（`E-26-git-backlog-ack-defer-2023.txt` 第 28 到 29 行）。
- 待办的上限在保护内存，同时也让正常的突发被误丢。公式在 2010、2012、2016、2024 年各改一次，这个数始终没有一个让人放心的算法。
- 占用期间发生的定时器、确认、MTU 通知、TSQ，都要靠"打标记，放手时补做"，每新增一类事就要加一个标志：3.6 起四个，6.7 起五个。
- prequeue 存在了约 17 年半（2000 年 1 月到 2017 年 11 月），注释里"这个主意好像失败了"一直写着。2016 年 Dumazet 在提交里还指出一个计数名字起错了：`LINUX_MIB_TCPPREQUEUEDROPPED` 里的包根本没有被丢，是被推给了协议栈（`E-30-git-prequeue-care-2016.txt` 第 42 到 44 行）。
- 名字重叠：这个队列叫 `back_log` / `sk_backlog`，`listen()` 的 backlog 和每个 CPU 的收包队列也都叫 backlog，三个东西各管各的。没有找到有人为此抱怨过。

### §9.6 时间表

| 时间 | 内核版本 | 谁 | 改了什么 | 凭据 |
|---|---|---|---|---|
| 1992-09-29 | 0.98 | net-1 网络代码（作者没有查） | `inuse` 标记加 `back_log` 队列，`cli()` 保护，无上限 | `E-01-v098-inuse-backlog.txt` |
| 1996-02-17 | 1.3.65 | 没查到 | 第一次有 `lock_sock()` / `release_sock()`，标记换成计数 `users` | `E-03-v1365-lock-sock.txt` |
| 1997-03-26 | 2.1.30 | 没查到 | `users` 改名 `sock_readers`，没有给理由 | `E-05-v220-sock-readers.txt` |
| 1998 年 8 月 | 2.1.119pre1 | 没查到 | 计数改成原子变量，加锁时加 `synchronize_bh()` | `E-05-v220-sock-readers.txt` |
| 1999-05-17 到 06-01 | 2.3.4pre1 | 没查到作者；Linus Torvalds 的提交说明 | 自旋锁加占用标记加等待队列，加锁可以睡眠 | `E-06-v234pre1-spinlock-lock.txt`、`E-39-old-v234pre1-announce.txt` |
| 2000-01-21 到 01-28 | 2.3.41pre2 | `--ANK`（署名缩写） | 加 prequeue；处理待办时放开自旋锁 | `E-10-v2341pre2-prequeue-first.txt` |
| 2002-10-08 | 2.5.42 | Benjamin LaHaise（异步 IO 的第一步） | `users` 换成指针 `owner`，新增 `sock_owned_by_user()` | `E-29-git-owned-by-user-aio-2002.txt` |
| 2010-03-04 | 2.6.34 | Zhu Yi（Intel） | 待办第一次有上限 | `E-19-git-limit-backlog-2010.txt`、`E-35-v2634-sk-add-backlog.txt` |
| 2012-04-22 | 3.5 | Eric Dumazet | TCP 的上限改成接收缓冲区加发送缓冲区 | `E-21-git-sk-add-backlog-too-aggressive-2012.txt` |
| 2012-07-11 到 07-23 | 3.6 | Eric Dumazet | `tcp_release_cb()` 加入，定时器和 MTU 通知改成放手时补做 | `E-24-git-tsq-release-cb-2012.txt`、`E-25-git-timer-latency-release-cb-2012.txt` |
| 2016-08-27 | 4.9 | Eric Dumazet | `tcp_add_backlog()` 成函数，上限再加 64 KB | `E-34-git-add-tcp-add-backlog-2016.txt` |
| 2017-07-30 | 4.14 | Florian Westphal | 删除 prequeue 和 `tcp_low_latency` | `E-23-git-remove-prequeue-2017.txt`、`E-32-git-remove-low-latency-sysctl-2017.txt` |
| 2018-11-27 | 5.0 | Eric Dumazet | 挂进待办时和队尾的包合并 | `E-22-git-tcp-add-backlog-coalesce-2018.txt` |
| 2023-09-11 | 6.7 | Eric Dumazet | 确认推迟到放手时发；`tcp_release_cb()` 不再放开占用 | `E-26-git-backlog-ack-defer-2023.txt`、`E-27-git-no-release-ownership-2023.txt` |

### §9.7 和硬条件对一下

| 哪次改动 | 当时出了什么事 | 对上哪条硬条件 |
|---|---|---|
| 0.98 占用标记加待办队列 | 程序在改记录时，收包一侧也要改同一份记录，又不能等 | C7·进程不一定在场 |
| 1.3.65 到 2.3.4pre1 换成自旋锁加占用标记 | 多个 CPU，关中断不再等于独占 | 不是八条里的哪一条，是机器变了 |
| 2.3.41pre2 加 prequeue、4.14 删除 | 想把处理挪到读数据的进程自己的时间里；后来服务器改用 epoll | 不是八条里的哪一条，是用法变了 |
| 2.6.34 待办加上限 | 本机用户靠回环上的 UDP 把内存灌满；丢掉的包因为没确认，发送方会重发 | 最接近 C8·一台机器上很多程序；丢得起靠 C1·发包带上指纹 |
| 3.6 放手时补做 | 定时器、确认、MTU 通知遇到程序占着，只能 50 毫秒后再试 | C7·进程不一定在场 |
| 4.7 途中清待办、5.0 合并、6.7 推迟确认 | 程序一次占着记录时堆起大量的包，网卡太快 | 不是八条里的哪一条，是机器变了 |

这个零件要对付的硬条件，从第一版到现在没有变：始终是 C7·进程不一定在场，记录要能在程序不在、或者程序占着的时候被包改动；而丢掉待办里的包是安全的，靠的是 C1·发包带上指纹。变的是保护的办法（关中断，到自旋锁加占用标记）和这个办法周围的规矩：多个 CPU 之后加了锁，被灌满之后加了上限，网卡变快之后加了合并和推迟确认。

这一节可以带走的做法：占着的时候先记下来，放手时补做。这一节里出现了两次：1992 年的待办队列把占着时到的包先记下来，2012 年的推迟标志把占着时到点的定时器、确认先记成标志。另一条是先不设上限，出了事再加：待办队列 1992 年到 2010 年都没有上限，直到有人靠它耗光内存才加，之后上限的算法又随着新的丢包问题改了几次。这两条是从这一节的改动里归纳出来的，不是哪个人的主张。

这把锁和待办队列管的是已经建好的连接；连接还没建好、握到一半的时候，对方的请求排在哪里？

## §10 握手时排队的两个地方，和握到一半太多时改用 cookie

先说结论：握到一半的和握完了等 accept 的，两处排队的上限最早是 BSD（1983 年）里 listen 给的一个数；Linux 从 0.99（1992 年）起共用一个计数，1997 到 1999 年拆成两个数。1996 年 9 月 Panix 被灌满握手包后，握到一半的太多时不存记录的 cookie，1997 年进了主线（2.1.44）。今天握到一半的上限只看 listen 给的数，6.13（2025 年）起实际是它加 1。

第三篇 §4 讲了握手期间服务端只留一个小记录，§9 实测了两处排队各自满了以后的结果，和 `tcp_max_syn_backlog` 在 7.0 里为什么不是上限。这一节讲这套规矩是怎么来的：两处的上限怎么算，前后变过几次；握到一半的太多时不存记录的办法，是谁想出来、谁写的第一个补丁、谁写进的主线。

![§10 示意图：握手时的两处排队，和满了以后的做法，从 1983 年到 7.0 的四个时期](pics/04-evo-f.svg)

### §10.1 最早的样子

先说为什么要有两处。对方发来第一个握手包时，服务端没法确认对方是谁，只能先记一笔，等第三个包回来再核对（C6·两端只能靠包对齐状态）；握完的连接要等程序来 accept，程序什么时候来不一定（C7·进程不一定在场）。要解决的是这两处各留多少位置，所以 listen 有一个参数，叫 backlog，意思是"排队的连接最多多长"。

这个参数是 BSD 的。4.2BSD（1983 年）里，listen 把它和一个全系统的常数 `SOMAXCONN` 取小，常数定义为 5。握到一半的和握完了的在监听 socket 上各是一个队列。新连接到来要建子 socket 时，看两个队列的长度加起来：

> if (head->so_qlen + head->so_q0len > 3 * head->so_qlimit / 2)
> goto bad;

意思是：已握完的长度加上没握完的长度，大于 backlog 乘 3 除 2，就放弃这个新连接。

来源：Berkeley，4.2BSD `uipc_socket2.c` 里建子 socket 的函数，1983，https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/src/sys/sys/uipc_socket2.c。存档 `F-02-bsd42-uipc-socket2.txt` 第 118 到 119 行。

算一下：整数除法，backlog 是 5 时 3 乘 5 除 2 等于 7，两处加起来大于 7 才拒绝，所以最多排 8 个。同一个文件里没有找到解释为什么取 3/2 的注释。4.3BSD（1986 年）里这一行逐字没变。4.3BSD 的 listen 手册写的是这个值"目前被悄悄限制在 5"，队列满了的时候客户端可能收到连接被拒，也可能请求被忽略、让重试有机会成功（`F-10-bsd43-listen-man2.txt` 第 42 到 46 行、第 65 行）。

Linux 的第一版网络代码（0.98，1992-09-29）里还没有上限。listen 只把状态改成监听就返回，backlog 这个参数没有用到；处理握手第一个包的函数在新建记录之前不数个数，只有分不到内存时才丢掉这个包，注释写"忽略这个 SYN，它会被重发"。新记录一建出来，状态就是握到一半的（`F-90-v098-listen-conn-request.txt` 第 6 到 18 行、第 57 到 63 行、第 71 行）。

0.99（1992-12-13）第一次有了上限，而且一开始就是一个计数管两处。listen 把 backlog 记下来；处理第一个包的函数在新建记录之前先比，计数大于等于上限就丢；计数在这个函数末尾回完第二个包时加 1，程序 accept 取走一个时减 1（`F-91-v099-listen-backlog-counter.txt` 第 26 到 28 行、第 53 到 57 行、第 70 行、第 91 行）。所以握到一半的和握完了的共用这一个数，加起来不超过 backlog。0.98 和 0.99 的 tcp.c 文件头署的是 Ross Biro；这个计数是不是他加的，改动本身没有说明。比较前的注释是：

> make sure we can accept more.  This will prevent a flurry of
> syns from eating up all our memory.

意思是：要确认还能再接受连接，这样能防止一连串 SYN 把内存吃光。

来源：Linux 0.99 `net/tcp/tcp.c` 里处理握手第一个包的函数，1992-12-13，注释没有署名，https://github.com/mpe/linux-fullhistory/tree/fe6f294c8。存档 `F-91-v099-listen-backlog-counter.txt` 第 51 到 52 行。

之后 Linux 一侧是按这个计数改上限。1.1.70（发布日期没有查到）第一次把 backlog 截到 5，源码注释写了理由：backlog 存在一个无符号字符里，总得在某处截断，不如截到别人都用的那个数，也就是 BSD 的 5（`F-92-v1170-v1363-backlog-diffs.txt` 第 10 到 16 行）。1.2.10（1995-06-12）里还是 5；1.3.2（1995-06-16）改成 128，注释写"现在截到 128，不再是 5"；1.3.17（1995-08-09）把 128 写成常数 `SOMAXCONN`（`F-34-v1210-v132-v1317-backlog.txt`）。1.3.2 和 1.3.17 谁改的、为什么改，没有找到。

1.3.63（1996-02-14）在上限检查前面那段注释里，加上两句把 BSD 的 3/2 明确否掉（`F-92-v1170-v1363-backlog-diffs.txt` 第 32 到 36 行）。这两句在 2.0.21（1996-09-20）里是同一段：

> BSD does some funnies here and allows 3/2 times the
> set backlog as a fudge factor. That's just too gross.

意思是：BSD 在这里搞了些花样，允许设定 backlog 的 3/2 倍作为缓冲系数，太难看了。

来源：Linux 2.0.21 `net/ipv4/tcp_input.c` 里处理握手第一个包的函数，注释没有署名；这两句是 1.3.63 加的，上一句"确认还能再接受连接"从 0.99 就有，https://cdn.kernel.org/pub/linux/kernel/v2.0/linux-2.0.21.tar.gz#net/ipv4/tcp_input.c。存档 `F-30-v2021-conn-request.txt` 第 40 到 41 行。

2.0.21 里检查仍是"计数大于等于 backlog 就丢"（第 44 行），计数仍在回第二个包时加 1（`F-31-v2021-send-synack.txt` 第 36 到 37 行）。队列满了，这个包直接丢，没有回包。backlog 为 0 时当成 1，超过 128 的截到 128（`F-32-v2021-inet-listen.txt` 第 23 到 26 行）。

### §10.2 出了什么事

1996 年以前，大家知道握到一半的连接占资源，但没有人拿它当攻击。1996 年中这件事变了。Phrack 杂志第 48 期（文中署 1996 年 7 月，网站目录页写的发行日期是 1996-01-09，两个日期对不上，没有查哪个对）登了一篇《Project Neptune》，作者署名 daemon9，附带一个攻击程序，讲怎么发大量带假来源地址的第一个握手包，把对方放握到一半的位置灌满。文中还写了在 Linux 1.2.13 上的实测，作者说发现了一个很怪的实现问题，并记下 1996 年 7 月 15 日他已经联系了 Alan Cox（Linux 2.0 时期网络部分的维护人）和 Eric Schenk（当时在改 Linux TCP 代码的人），打算一起解决（`F-14-phrack48-neptune.txt` 第 467 到 469 行、第 486 到 488 行）。

被灌满的是纽约的 ISP Panix。它的老板 Alexis Rosen 在事后一次研讨会的摘要里写：

> On Sept. 6, 1996, panix.com was attacked with a TCP 'SYN packet' flood.

意思是：1996 年 9 月 6 日，panix.com 受到 TCP "SYN 包"洪水攻击。

来源：Alexis Rosen，《Understanding and Defending Against SYN Attacks》摘要，DIMACS 研讨会，页面没有写日期，事后写的，https://archive.dimacs.rutgers.edu/Workshops/Threats/Rosen.html。存档 `F-16-rosen-panix-dimacs.txt` 第 13 行。

同一份摘要说攻击代码"最近刚在 2600 和 Phrack 上发表"（第 14 行）。CERT 在 1996-09-19 发了公告 CA-96.21，说这类攻击会让对方放半开连接的数据结构满掉，之后在表清空前不能再接新连接，并且按当时的 IP 技术，这个问题还没有大家认可的解决办法（`F-15-cert-ca-96-21.txt` 第 38 行、第 45 行）。Panix 自己在 1996 年 9 月当时发的公告原文没有查到；公告里也没有点名"两本地下杂志"是哪两本。

从 0.99 起的代码看，两处共用一个计数，握到一半的占多了，握完了的就进不来。后面的几次改动，一条线是想办法在握到一半的位置满了以后仍然能握手（cookie），另一条线是把两处的上限分开算。

### §10.3 怎么一步步改成现在这样

#### 1996 到 1997 年：握到一半的太多时不存记录，改用 cookie（2.1.44）

改之前，握到一半的位置满了，新来的第一个包只能丢，正常用户和攻击者一起被挡在外面；改之后，满了的时候服务端不再留记录，把要记的东西算成一个数发给对方，对方的第三个包把这个数带回来，服务端当场核对、当场建连接。因为第一个包可以伪造，而位置是整台机器共用的内存（C6·两端只能靠包对齐状态、C8·一台机器上很多程序），要解决的是位置满了以后还能握手，所以有了这个数，叫 cookie。它的来历有三件事，要分开说。

第一件，谁提的主意。D. J. Bernstein 是当时开了 syncookies 邮件列表的人，他在自己网页上写，他 1996 年 9 月 16 日指出用密码学的办法解决很容易，之后几周他和 Eric Schenk 把细节弄出来：

> SYN cookies use cryptographic techniques to solve the problem. I pointed out how easy this was on 16 September 1996; Eric Schenk and I worked out the gory details over the next few weeks.

意思是：SYN cookie 用密码学办法解决这个问题。我在 1996 年 9 月 16 日指出这有多容易；Eric Schenk 和我在接下来几周里把细节弄出来。

来源：D. J. Bernstein，《SYN cookies》，作者本人事后写的网页，https://cr.yp.to/syncookies.html。存档 `F-12-bernstein-syncookies.txt` 第 12 行。

同一页还说他认为自己是第一个指出 TCP 服务器可以不改协议就用 cookie 的人，并说 Perry Metzger 声称更早提过（第 38 行）。这件事有争议，9 月 16 日那封原邮件和 Metzger 的邮件都没有核对到：Bernstein 开的邮件列表存档从 9 月 25 日才开始。细节上两个人各有一份。Eric Schenk 的想法最早发在 Linux 的 netdev 邮件列表上，Bernstein 请他转到这个列表（`F-13-bernstein-syncookies-archive.txt` 第 40 到 42 行）。1996-10-02 Bernstein 在邮件里把想法的来历写了下来：

> History of ideas: I proposed an address/counter cookie. Eric Schenk
> proposed adding an address cookie to the client's ISN. Eric also
> proposed business as usual until the queue fills up. I proposed the
> hybrid above.

意思是：想法的来历：我提出了地址加计数器的 cookie。Eric Schenk 提出在客户端的初始序号上加一个地址 cookie，还提出队列没满之前照常处理。我提出了上面那个混合方案。

来源：D. J. Bernstein，邮件 "implementation details"，1996-10-02，https://cr.yp.to/syncookies/archive。存档 `F-13-bernstein-syncookies-archive.txt` 第 546 到 549 行。

同一封邮件还列了代价：放弃窗口扩大这类选项，所有 MSS 取值必须落在一张只有 8 个值的表里（第 477 到 481 行、第 503 行）。Schenk 自己提的反对意见里也写了"窗口扩大有麻烦，现在想不出怎么处理"（第 171 行）。

第二件，谁写的第一个补丁。1997-02-28，Eric Schenk（上面说的那位）在这个列表上宣布：

> but I have just finished a patch to linux 2.0.29
> that provides the SYN cookies protection against SYN flood attacks.

意思是：我刚做完一个给 Linux 2.0.29 的补丁，提供对 SYN 洪水的 SYN cookie 保护。

来源：Eric Schenk，邮件 "Announcing a Linux implementation of syncookies."，1997-02-28，https://cr.yp.to/syncookies/archive。存档 `F-13-bernstein-syncookies-archive.txt` 第 994 到 995 行。

他在同一封邮件里把它归为 alpha 质量（第 1003 行）。这份补丁的源码没有取到。Bernstein 的网页说 Schenk 在 1997 年 2 月放出了 Linux 实现，说的就是这一份。

第三件，谁写进主线。主线里第一份 cookie 的源文件是 Andi Kleen 的，在 2.1.44（1997-07-07；这份文件出现在它之前的预发版里，日期在 1997-06-16 到 07-07 之间）。文件头写明了它从哪来：

> Copyright (C) 1997 Andi Kleen
> Based on ideas by D.J.Bernstein and Eric Schenk.

意思是：版权 1997 年 Andi Kleen。基于 D. J. Bernstein 和 Eric Schenk 的想法。

来源：Andi Kleen，Linux 2.1.44 `net/ipv4/syncookies.c` 文件头，https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.44.tar.gz#net/ipv4/syncookies.c。存档 `F-38-v2144-syncookies-c.txt` 第 8 到 9 行。

文件头还写了缺什么：没有 IPv6，也没有计数器让管理员看出机器正在被洪水攻击（第 18 到 20 行）。从代码看，从 cookie 重建连接时，窗口扩大和时间戳都置 0（第 194 行）；没有找到 Kleen 对这一点的说明。Kleen 在 1997-02-02 的邮件里说过他的版本只在握到一半的队列满了之后才改用 Bernstein 的算法（`F-13-bernstein-syncookies-archive.txt` 第 954 到 955 行）。所以查到的是两份不同的东西：Schenk 的是给 2.0.29 的外部补丁，进主线的是 Kleen 重写的文件。

#### 1997 到 1999 年：两处共用的一个计数，拆成两个数（2.1.53 到 2.2.0）

改之前，握到一半的和握完了的共用一个上限，握到一半的占多了就挤占握完了的位置；改之后，握到一半的看一个单独的可调项，握完了等 accept 的看 backlog。2.1.53（1997-09-04）里 Andi Kleen 在改动记录里写了一行"加了新的 listen 语义（暂时用开关控制）"，同时加了管握到一半的上限的可调项 `tcp_max_syn_backlog`，默认 1024，开关当时是关的（`F-33-v2153-tcp-ipv4-new-listen.txt` 第 20 到 21 行、第 52 行）。这一版里握到一半的满了：开着 cookie 就发 cookie 并在日志里警告，没开就挤掉队列里最老的一个。没有找到取 1024 的理由。

2.1.93（1998-04-07）的改动记录写"修好新的 listen 并把它设成默认"（`F-35-v2193-tcp-ipv4-new-listen-default.txt` 第 26 行）。同一版去掉了挤掉最老的那条路，满了又没开 cookie 就直接丢这个新的第一个包，去掉的理由没有找到。2.1.112（1998-07-28）把 `tcp_max_syn_backlog` 的默认值从 1024 改成 128，旁边新加的注释说一个握到一半的记录在 32 位机器上大约占 80 字节，没有说为什么降（`F-37-v21112pre2-max-syn-128.txt` 第 9 到 10 行）。

2.2.0（1999-01-25）是拆完以后的样子：第一个包到来时比 `tcp_max_syn_backlog`（128）；第三个包到来、要建连接时比 backlog（`F-36-v220-conn-request.txt` 第 15 行、第 78 到 79 行）。这就是 listen 手册说的"2.2 起 backlog 只管握完了的队列"。

#### 2000 年：握到一半的记录放进哈希表，默认值改成按内存调（2.3.41）

改之前握到一半的默认上限是 128，每秒一百个连接就不够；改之后默认 256，开机时按内存调成 128 或 1024，握到一半的记录也改放进每个监听 socket 一张的哈希表里（2.3.41，2000-01-28）。源码注释写了理由：

> It was 128 by default. Experiments with real servers show, that
> it is absolutely not enough even at 100conn/sec. 256 cures most
> of problems. This value is adjusted to 128 for very small machines
> (<=32Mb of memory) and to 1024 on normal or better ones (>=256Mb).

意思是：原来默认是 128。拿真实服务器做的实验表明，哪怕每秒 100 个连接它也完全不够，256 能解决大部分问题。很小的机器（32MB 以下）调成 128，普通以上的（256MB 以上）调成 1024。

来源：Linux 2.3.41 `net/ipv4/tcp_ipv4.c`，注释没有署名，做实验的人和数据都没有写，https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.41.tar.gz#net/ipv4/tcp_ipv4.c。存档 `F-39-v2341-conn-request.txt` 第 11 到 14 行。

这是第三篇 §9.3 说的"`tcp_max_syn_backlog` 在 2.3.41 到 4.3 之间管事"的开始：上限取一个 2 的幂，不小于 `tcp_max_syn_backlog`，最小 64，和应用给 listen 的 backlog 无关（`F-40-v2341-listen-init-and-syncookie-default.txt` 第 8 行）。同一版加了可调项 `tcp_abort_on_overflow`，来不及 accept 时给对方发复位，默认关（`F-41-v2341-ip-sysctl.txt` 第 11 到 12 行）。这一版 cookie 的默认是关的，文档里写着 cookie "严重违反 TCP 协议，不允许使用 TCP 扩展"（`F-41-v2341-ip-sysctl.txt` 第 32 到 33 行）；这段话是谁写的没有查到。

#### 2008 到 2013 年：cookie 借时间戳带回选项，默认打开（2.6.26 到 3.13）

改之前 cookie 握成的连接用不上窗口扩大和 SACK（对方告知哪些数据已收到的选项）；改之后，只要客户端带了时间戳，这两样就能带回来。2008-04-10，Florian Westphal 的提交进了 2.6.26（2008-07-13）。做法是把选项编码进服务端回的第二个包里的时间戳，对方回第三个包时从时间戳的回显里还原（`F-28-commit-syncookie-timestamps.txt` 第 13 到 16 行）。说明里写明基于 Glenn Griffin 更早的工作，代价是第二个包之后发出的包里的时间戳会一下子增大几秒（第 18 行、第 23 到 24 行）。客户端不带时间戳就补不回来。

默认值是另一件事。David Miller 在 2009-11-21 的提交里写"顺便把默认改成开，很多人建议过，我们试试看"，进了 2.6.33（2010-02-24；`F-40-v2341-listen-init-and-syncookie-default.txt` 第 41 到 42 行）。2013-09-20，Westphal 又把 cookie 里能表示的 MSS 表从 8 个减到 4 个，说明里写理由是让盲猜 cookie 更难，进了 3.13（2014-01-19；`F-29-commit-cookie-mss-four.txt` 第 13 行）。

#### 2015 年：握到一半的记录放进全机的表，上限直接比 backlog（4.4）

改之前，从提交里的代码看，握到一半的上限是 backlog 和 `tcp_max_syn_backlog` 取小再取 2 的幂，应用中途改 backlog 它也不跟着变；改之后直接和监听 socket 上的 backlog 比。2015-10-02，Eric Dumazet（2012 年起用 Google 邮箱提交）的提交进了 4.4（2016-01-10）。他的说明写：

> This control variable was set at first listen(fd, backlog)
> call, but not updated if application tried to increase or decrease
> backlog. It made sense at the time listener had a non resizeable
> hash table.

意思是：这个控制变量在第一次 listen(fd, backlog) 时设置，应用后来想加大或减小 backlog 时它不更新。它在监听 socket 有一张不能改大小的哈希表的时候是说得通的。

来源：Eric Dumazet，提交 "tcp: remove max_qlen_log"，2015-10-02，https://github.com/torvalds/linux/commit/ef547f2ac16bd9d77a780a0e7c70857e69e8f23f。存档 `F-21-commit-remove-max-qlen-log.txt` 第 13 到 16 行。

说明里还说取 2 的幂也不太友好（第 18 行）。同一批提交把握到一半的记录挪进了和 ESTABLISHED 一起放的全机连接表，说明里写这样第三个包到来时不必先找到并锁住监听记录（第 127 到 132 行）。这不是八条里的哪一条，是机器变了：很多个 CPU 同时收包，抢同一个监听记录太慢。说明里没有解释为什么不再用 `tcp_max_syn_backlog` 封顶。从两份说明看，每个监听 socket 自己的那张表没有了，它的大小限制也就没有了，这是读出来的，没有找到作者这样写。

#### 2016 年：握完了的队列满了，第一个包就丢（4.10）

改之前，握完了等 accept 的队列满了，服务端照样回第二个包，等第三个包到了才丢；对方以为连上了，开始发数据，服务端什么也没有。改之后，满了的时候第一个包就丢，不再回第二个包。2016-10-26，Dumazet 的提交进了 4.10（2017-02-19），说明里写：按 listen 的规则，队列满了还接 SYN、回 SYN-ACK 再丢后面的 ACK 没有意义，因为应用取队列取得不够快；这会骗到客户端，它们以为连接建立了，服务端其实什么也没有（`F-24-commit-drop-syn-accept-full.txt` 第 13 到 18 行）。第三篇 §9.1 实测到的"对方以为连上了、服务端什么都没有"，就是这里说的情形。

#### 2025 年：握到一半的上限比较改成多一个（6.13）

改之前，4.4 的改动把比较写成"大于等于"，listen 给 0 时握到一半的那一处不允许留任何一个；改之后写成"大于"，上限变成 backlog 加 1，和握完了的队列一致。2025-01-02，Zhongqiu Duan 的提交进了 6.13（2025-01-19）：

> If the backlog of listen() is set to zero, sk_acceptq_is_full() allows
> one connection to be made, but inet_csk_reqsk_queue_is_full() does not.

意思是：如果 listen 的 backlog 设成 0，判断握完了的队列满没满的函数允许建一个连接，判断握到一半的队列满没满的函数却不允许。

来源：Zhongqiu Duan，提交 "tcp/dccp: allow a connection when sk_max_ack_backlog is zero"，2025-01-02，https://github.com/torvalds/linux/commit/3479c7549fb1dfa7a1db4efb7347c7b8ef50de4b。存档 `F-22-commit-backlog-zero-fix.txt` 第 13 到 14 行。

说明里还写了问题是 4.4 那次提交带来的，并说这个补丁是想和 2007 年那次撤销保持一致（第 19 到 23 行）。从 4.4 到 6.13 是 9 年。第三篇 §9.3 实测 backlog 为 2 时握到一半的留了 3 个，7.0 在 6.13 之后，所以是 backlog 加 1。

### §10.4 没走的路

- 加大握到一半的队列。Bernstein 的网页写：加大 SYN 队列、随机提前丢弃，只能让洪水攻击代价更高，不能真正解决问题（`F-12-bernstein-syncookies.txt` 第 11 行）。Phrack 的作者也说加大默认 backlog 算不上解决办法（`F-14-phrack48-neptune.txt` 第 700 行）。
- 在网络边缘做 SYN 代理，或者让 ISP 过滤伪造来源的包。NANOG 邮件列表 1996-09-17 有人提出装一台 SYN 代理，截住所有 SYN 包、等收到 ACK 才放过去（`F-17-nanog-panix-0909.txt` 第 30 到 32 行，二类）；CERT 公告强烈要求 ISP 在路由器上装过滤器（`F-15-cert-ca-96-21.txt` 第 48 行）。这两条是在内核之外做的，Linux 一侧没有找到对它们的回应。
- Bernstein 自己最早的方案。他网页写，第一个方案不符合 TCP 对初始序号递增的要求，后来采用了 Schenk 的想法，在客户端的初始序号上加东西（`F-12-bernstein-syncookies.txt` 第 39 行）。他还提过另一个方案，能避免客户端侧连接冻住，但每个连接要多发包、多等（`F-13-bernstein-syncookies-archive.txt` 第 496 到 497 行），最后定下的是上面引的混合方案，没有找到单独说明为什么不取它的话。
- 挤掉队列里最老的一个。2.1.53 加的，2.1.93 去掉，理由没有找到。
- BSD 的 3/2 放宽。1.3.63 起的注释说它"太难看了"（2.0.21 里还在），Linux 没有采用，见 §10.1 的引文。

### §10.5 留下的遗憾

- cookie 丢信息的问题没有根治。2008 年靠时间戳补回 SACK 和窗口扩大，但客户端不带时间戳就补不回；MSS 到 3.13 只剩 4 档，提交说明自己写"这很可惜"（`F-29-commit-cookie-mss-four.txt` 第 14 到 16 行）。7.0 的文档里还保留着 cookie"严重违反 TCP 协议"那段话（`F-20-v70-sysctl-defaults-docs.txt` 第 72 到 74 行）。
- 默认值长期偏小。2.3.41 的注释就说 128 完全不够，每秒 100 个连接都撑不住；第三篇没讲的 `somaxconn`（listen 给的数的全系统上限）128 用了 20 多年，2019-10-30 Dumazet 在提交里写"很多人被坑了以后只好在自己的机器上调大"，改成 4096（5.4，2019-11-24；`F-25-commit-somaxconn-4096.txt` 第 15 到 19 行）。同一天他还把 `tcp_max_syn_backlog` 默认值的算法从连接表格数除以 256 改成除以 128（第 117 到 118 行）。
- 文档和代码不同步。listen 手册说 2.2 起 backlog 只管握完了的队列，握到一半的由 `tcp_max_syn_backlog` 管（`F-11-man2-listen.txt` 第 97 到 103 行），4.4 以后这句话不再成立，但手册还是老说法。这是第三篇 §9.3 提到的"很多资料说由 `tcp_max_syn_backlog` 决定"的来源之一。
- 握到一半的上限比较"大于等于"和"大于"的来回。2.2.0 里握完了的队列比较用的就是"大于"，也就是 backlog 加 1。之前有两处改动把它改成正好 backlog，2007-03-06 David Miller（当时 net 代码的主要合入人）把这两处改动撤销，说明里写：

> A backlog value of N really does mean allow "N + 1" connections
> to queue to a listening socket.  This allows one to specify
> "0" as the backlog and still get 1 connection.

意思是：backlog 值为 N，实际就是允许 N+1 个连接排在监听 socket 上。这样应用把 backlog 指定成 0 也还能得到 1 个连接。

来源：David S. Miller，提交 "[NET]: Revert incorrect accept queue backlog changes."，2007-03-06，https://github.com/torvalds/linux/commit/64a146513f8f12ba204b7bf5cb7e9505594ead42。存档 `F-23-commit-n-plus-1-revert.txt` 第 18 到 20 行。

说明里记了发现的人是 Gerrit Renker 和 Rick Jones（第 22 行）。握到一半的那一处在 4.4 写成"大于等于"，到 6.13 才改成"大于"，两处最后一致。

### §10.6 时间表

| 时间 | 内核版本 | 谁 | 改了什么 | 凭据 |
|---|---|---|---|---|
| 1983 | 4.2BSD | Berkeley | backlog 管两个队列，两处加起来超过 3/2 倍就拒绝，常数 5 | `F-02-bsd42-uipc-socket2.txt`、`F-04-bsd42-socket-h.txt` |
| 1992-09-29 | 0.98 | Ross Biro（tcp.c 文件头署名） | 没有上限，listen 的 backlog 没被用到 | `F-90-v098-listen-conn-request.txt` |
| 1992-12-13 | 0.99 | Ross Biro（tcp.c 文件头署名） | 第一次有上限：一个计数管两处，大于等于 backlog 就丢 | `F-91-v099-listen-backlog-counter.txt` |
| 1.1.70（日期没查到）到 1995-06-16 | 1.1.70 到 1.3.2 | 没查到 | listen 的 backlog 先截到 5（注释写了理由），1.3.2 改成 128 | `F-92-v1170-v1363-backlog-diffs.txt`、`F-34-v1210-v132-v1317-backlog.txt` |
| 1996-02-14 | 1.3.63 | 没查到 | 注释里加上否掉 BSD 3/2 的两句；2.0.21 里仍是一个计数 | `F-92-v1170-v1363-backlog-diffs.txt`、`F-30-v2021-conn-request.txt` |
| 1997-02-28；1997-07-07 | （2.0.29 的补丁）；2.1.44 | Eric Schenk；Andi Kleen | 第一份 cookie 补丁（alpha 质量）；主线里第一份 cookie 源文件 | `F-13-bernstein-syncookies-archive.txt`、`F-38-v2144-syncookies-c.txt` |
| 1997-09-04 到 1998-04-07 | 2.1.53 到 2.1.93 | Andi Kleen | 握到一半的有了单独的上限，先关着后默认开 | `F-33-v2153-tcp-ipv4-new-listen.txt`、`F-35-v2193-tcp-ipv4-new-listen-default.txt` |
| 2000-01-28 | 2.3.41 | 没查到 | 默认上限 256，开机按内存调；握到一半的放进哈希表 | `F-39-v2341-conn-request.txt`、`F-40-v2341-listen-init-and-syncookie-default.txt` |
| 2007-03-06 | 2.6.21 | David Miller | 撤销把握完了的队列上限改成正好 backlog 的两处改动 | `F-23-commit-n-plus-1-revert.txt` |
| 2008-04-10；2009-11-21；2013-09-20 | 2.6.26；2.6.33；3.13 | Florian Westphal；David Miller；Florian Westphal | cookie 借时间戳带回 SACK 和窗口扩大；cookie 默认改成开；MSS 表从 8 个减到 4 个 | `F-28-commit-syncookie-timestamps.txt`、`F-40-v2341-listen-init-and-syncookie-default.txt`、`F-29-commit-cookie-mss-four.txt` |
| 2015-10-02 | 4.4 | Eric Dumazet | 握到一半的上限直接比 backlog；记录放进全机连接表 | `F-21-commit-remove-max-qlen-log.txt` |
| 2016-10-26 | 4.10 | Eric Dumazet | 握完了的队列满了，第一个包就丢 | `F-24-commit-drop-syn-accept-full.txt` |
| 2019-10-30 | 5.4 | Eric Dumazet | somaxconn 默认从 128 改成 4096 | `F-25-commit-somaxconn-4096.txt` |
| 2025-01-02 | 6.13 | Zhongqiu Duan | 握到一半的上限比较改成"大于"，变成 backlog 加 1 | `F-22-commit-backlog-zero-fix.txt` |

### §10.7 和硬条件对一下

| 哪次改动 | 当时出了什么事 | 对上哪条硬条件 |
|---|---|---|
| 4.2BSD 的两处排队，0.99 起的一个计数 | 第一个包来了只能先记一笔，握完的连接要等程序 | C6·两端只能靠包对齐状态；C7·进程不一定在场 |
| 1996 到 1997 年的 cookie | 假来源的第一个包把握到一半的位置灌满，内存也不是一个连接的 | C6·两端只能靠包对齐状态；C8·一台机器上很多程序 |
| 2.1.53 到 2.2.0 拆成两个数 | 说明里没有写理由；握到一半的由对方发来的包决定，握完了的由程序 accept 的快慢决定 | 对照得出，最接近 C7·进程不一定在场 |
| 2.3.41 默认值 | 每秒一百个连接，128 个位置不够 | 不是八条里的哪一条，是用法变了 |
| 4.4 记录放进全机的表 | 很多个 CPU 同时收包，要先锁住监听记录 | 不是八条里的哪一条，是机器变了 |
| 4.10 满了就在第一个包丢 | 服务端丢了第三个包，对方却以为连上了 | C6·两端只能靠包对齐状态 |
| 6.13 比较改成"大于" | 同一个 backlog，两处判断的结果对不上 | 不是八条里的哪一条，是改动前后写法不一致 |

这个零件要对付的硬条件，从第一版到现在没有变：握到一半的时候两端还没有对齐状态（C6·两端只能靠包对齐状态），而位置是整台机器共用的内存（C8·一台机器上很多程序）。变的是三件事：从两处加起来算，到两处各算各的；握到一半的满了以后，从丢包到不存记录；机器从一个 CPU 变成很多个，记录的放法跟着变。

这一节可以带走的做法：平时照常存记录，满了才改用别的办法。这一节里 Schenk 在 1996 年提出（Bernstein 的来历邮件里记着），Kleen 1997 年写进主线，开着 cookie 时也是满了才发；类似地，0.99 起 backlog 两处共用一个数，被灌满之后才拆成两个数。另一条是把状态放进对方回来的包里，用的时候重新算：这一节里 cookie 把地址、序号和时间编进第二个包，2008 年又借时间戳把选项也带回来，可以看到两次用的是同一个办法。这两条是从这一节的改动里归纳出来的，不是哪个人的主张。

连接建好以后，发出去的包丢了，发送方怎么知道，什么时候重发？

## §11 重发的两条路，和超时前的试探性重发

先说结论：Linux 0.98（1992 年）的 TCP 只有“等定时器到点再重发”一条路，等多久、重发几次都是写死的数。1999 年前后有了 0.2 秒到 120 秒的范围，放弃前的次数定成 15；1996 年起对方连着确认同一个序号就不等定时器，1998 年起对方还能说收到了哪几段。2013 年起超时前先试探着发一个包，2015 年起按发送时间判断丢包。“快速重发出自 Jacobson 1988 年论文”的说法，查到的不是。

第三篇 §10 讲的是现在的样子：内核重发一个包有两条路，一条是定时器到点，一条是处理对方的确认时当场重发，另外还有一次超时前的试探性重发。这一节讲这两条路是什么时候、被什么事逼着变成这样的。

![§11 示意图：重发的两条路从 1992 年到现在变了几次](pics/04-evo-g.svg)

### §11.1 最早的样子

"等多久算超时"这个数，叫 RTO（重发超时：发出去以后等多久还没有确认，就当它丢了重发）。1981 年的 RFC 793 只给了一个举例的算法：把往返时间平滑一下，乘一个系数，夹在上下限之间，上限"例如 1 分钟"，下限"例如 1 秒"，都只是举例，不是规定。1987 年 Phil Karn 和 Craig Partridge 提出：一个包发过不止一次，它的确认到了，就不用这个包量出来的往返时间，因为说不清这个确认回应的是哪一次发送。1988 年 Van Jacobson（当时在 Lawrence Berkeley 实验室）的论文把旧办法的毛病讲了出来：超时定成平均往返时间的固定倍数，建议的倍数是 2，只能适应不超过 30% 的负载；他改成再估一个平均偏差，超时取平均值加 4 倍偏差。论文脚注说，8 月在 SIGCOMM 上讲的版本是加 2 倍，后来在低速 SLIP 链路上看到连接刚开始时有不必要的重发，修订稿才改成 4 倍。

不等定时器、靠对方的确认判断丢了，这条路的源头要小心。常见的说法是"快速重传出自 Jacobson 1988 年的论文"。查到的是：这篇论文开头列了他们加进 4BSD 的七个算法，第七个就是快速重发，但论文只写了一句，说它在一份即将发表的 RFC 里描述。

> (vii) fast retransmit [...] (vii) is described in a soon-to-be-published RFC

意思是：第七条是快速重发。第七条在一份即将发表的 RFC 里描述。

来源：Van Jacobson，Congestion Avoidance and Control，1988 年 8 月在 SIGCOMM 宣读，网上是 1988 年 11 月的修订稿，http://ee.lbl.gov/papers/congavoid.pdf。存档 `G-02-jacobson-1988.txt` 第 67 行和第 72 行。

存档里和"3 个重复确认"对得上的原文是他 1990 年 4 月 30 日发给 end2end-interest 邮件列表的一封信（Bob Braden 1994 年转发，放在 ee.lbl.gov 上），见 §11.3 的 1996 年那一次。4.3BSD Tahoe（约 1988 年）的代码里已经有这个门槛，值是 3。

Linux 一侧，0.98（1992-09-29）是网络代码第一次进内核的版本，Linus Torvalds 的提交说明写它是"现在叫 net-1 的 Ross Biro 的代码"。它的往返时间估计很简单：每收到一个确认，新的估计值等于旧值加上"这次量到的减旧值"的一半。超时重发时，注释写"指数退避"，做法是把往返时间的估计值直接乘 2。放弃之前最多重发 10 次，头文件的注释说这大约要 3 到 10 分钟。0.98 的代码里没有找到重复确认触发的重发，也没有选择确认。

### §11.2 出了什么事

出的事有两类，各有各的起因。

第一类是"等多久"。定得太短，会把只是慢的包当成丢了；定得太长，真丢了又等得久。慢从哪里来，有两个当事人的说法：Jacobson 1988 年看到的是低速链路上连接刚开始时的不必要重发；Linux 这边留下的是 1994 年那条注释，说对端是 BSD 的机器，它的延迟确认会让确认晚到大约 0.2 秒（C3·延迟不可预知）。

第二类是"不等超时，怎么知道丢了"。发一窗数据，丢了中间一个，后面的包照样到对方；对方收到了，但只能说"我还在等那一个"。这时发送方如果只会等定时器，就要白等一整个超时。窗口里丢了不止一个时，对方每次只能说一个缺口，更慢。最后一个包丢了的情况更糟：后面没有别的包去触发对方说话。2013 年做超时前试探的补丁说的就是这一种，提交说明叫它尾部丢包（C1·发包带上指纹：没有确认，发送方只能自己想办法）。

### §11.3 怎么一步步改成现在这样

#### 1993 到 1994 年：往返时间有了平均偏差，重发间隔每次翻倍并封顶两分钟（0.99.11 到 0.99.15）

改之前，0.98 对每个确认都取一半平均，超时时又直接把往返时间的估计值乘 2，估计值和等待时间混在一起；改成估计值只管量，另有一个等待时间负责翻倍，重发过的包不参与量，并且有了上下限。0.99.11（1993-07-17）第一次出现平均偏差（往返时间偏离平均值多少），注释写"紧跟在重发之后的那些不算"，等待时间下限 0.1 秒，上限 2 分钟（代码里单位是百分之一秒）。0.99.15（1994-02-02）之前的 0.99.14 系列里，每次重发把等待时间翻倍，封顶 120 秒。这两版的作者没有查到，文件头署名的几个人没有哪一条对得上。注释里写了为什么这样做：

> Note that 120 sec is defined in the protocol as the maximum possible RTT. I guess we'll have to use something other than TCP to talk to the University of Mars.

意思是：注意协议里把 120 秒定为最大可能的往返时间。看来要和火星大学通信得用 TCP 之外的东西了。

来源：Linux 0.99.15 `net/inet/ip.c` 里重发处理的注释，作者没有署名，https://cdn.kernel.org/pub/linux/kernel/Historic/v0.99/linux-0.99.15.tar.gz#net/inet/ip.c。存档 `G-26-v09915-ip-retransmit-backoff.txt` 第 19 到 22 行。

同一段注释还说，Jacobson（SIGCOMM 88）认为每次翻倍是"最起码要做的"，NetBSD 翻倍只翻到 64 倍。这条注释把翻倍的做法和 Jacobson 的论文连了起来。

#### 1994 到 1999 年：等待时间的下限定成 0.2 秒，2.2 里补上理由和一个没解决的疑问（1.1.20 前后到 2.2.1）

改之前，下限是 0.1 秒；对端 BSD 机器的延迟确认会把确认拖晚，等待时间比它短，就会把没丢的包当成丢了重发；改成下限 0.2 秒。这一条最早在 1.1.20 里，kernel.org 上有的 1.1.x 里没有这一版，存档取的是 1.1.23（1994-06-27）里同一段，作者没有查到。注释的原话：

> if (sk->rto < 20) /* Was 1*HZ, then 1 - turns out we must allow about .2 of a second because of BSD delayed acks - on a 100Mb/sec link .2 of a second is going to need huge windows (SIGH) */

意思是：下限原来是 1 秒，后来是 1 个节拍；结果发现因为 BSD 的延迟确认必须留出大约 0.2 秒，而在每秒 100 兆比特的链路上 0.2 秒要很大的窗口才填得满（叹气）。

来源：Linux 1.1.23 `net/inet/tcp.c`，作者没有署名，https://cdn.kernel.org/pub/linux/kernel/v1.1/linux-1.1.23.tar.gz#net/inet/tcp.c。存档 `G-27-v1123-rto-min-20.txt` 第 19 到 21 行。

1.3.62（1996-02-11）把 20 改写成"每秒节拍数除以 5"，同一段注释留着。2.2.1（1999-01-28）里，这段算法被拆成三个函数，注释署名 erics（同一个文件的头部同期列着 Eric Schenk 的几项改动），并给上限和下限都写了理由，最后留了一个疑问：

> Keep the rto between HZ/5 and 120*HZ. 120*HZ is the upper bound on packet lifetime in the internet. We need the HZ/5 lower bound to behave correctly against BSD stacks with a fixed delayed ack. FIXME: It's not entirely clear this lower bound is the best way to avoid the problem.

意思是：把 rto 保持在 0.2 秒到 120 秒之间。120 秒是包在互联网里能活的最长时间。需要 0.2 秒的下限，才能和用固定延迟确认的 BSD 协议栈正常配合。待办：不完全清楚这个下限是不是避免这个问题的最好办法。

来源：Linux 2.2.1 `net/ipv4/tcp_input.c`，署名 erics，1999-01-28，https://cdn.kernel.org/pub/linux/kernel/v2.2/linux-2.2.1.tar.gz#net/ipv4/tcp_input.c。存档 `G-34-v221-rto-bound-erics.txt` 第 55 到 60 行。

到 2.3.41（2000-01-28），这两个数第一次有了名字，下限 0.2 秒，上限 120 秒，一直用到今天。没有找到谁在什么时候回答过那条疑问。

#### 1992 到 2000 年：放弃前最多重发几次，从 10 改到 25 又改到 15（0.98 到 2.3.41）

改之前（0.98），对方一直不回，重发 10 次就放弃；这个数在 0.99.1（1992-12-21）改成 25，注释写"至少 90 分钟"，在 0.99.10（1993-06-07）改成 15，注释一字没动。谁改的、为什么，提交说明里都没有写，没有找到理由。15 从这一版起到今天没变。

这个数不是 Linux 自己定的范围：RFC 1122（1989-10）写的是，放弃前至少要对应 3 次重发，并且至少 100 秒。2.1.43（1997-06-16）起，放弃前的重发次数成了管理员能改的可调项（`tcp_retries2`；它旁边还有一个 `tcp_retries1`，管的是重发几次之后开始怀疑网关坏了，2.3.41 里从 7 改成 3，注释里写这是 RFC 的最小值）。现在这个数怎么折算成时间，7.0 的文档写得很具体：

> The default value of 15 yields a hypothetical timeout of 924.6 seconds and is a lower bound for the effective timeout.

意思是：默认值 15 对应的假设超时是 924.6 秒，这是实际超时的下限。

来源：Linux 7.0 `Documentation/networking/ip-sysctl.rst`，https://github.com/torvalds/linux/blob/v7.0/Documentation/networking/ip-sysctl.rst。存档 `G-62-v70-ipsysctl-retries.txt` 第 23 到 24 行。

按文档的算法，初始等待 0.2 秒，每次翻倍、封顶 120 秒，一共等 16 次：前 10 次从 0.2 秒翻到 102.4 秒，合计 204.6 秒，后 6 次各 120 秒，合计 720 秒，总数正好是 924.6 秒（这是从文档算出来的，不是文档原话）。这一条要对付的是 C6·两端只能靠包对齐状态：对方死了没人通知，只能数次数、算时间。

#### 1995 到 1996 年：不等定时器，对方连着确认同一个序号就重发（1.3.87 到 2.1.8）

改之前，丢了一个包，后面的包照样到对方，发送方仍然只能等定时器；改成对方连着回几个"重复确认"（对方收到了比期待的序号更靠后的包，就把原来期待的那个序号再确认一遍）时，发送方不等定时器，把那一个包补发。

这个做法的来历要从 Jacobson 1990 年 4 月 30 日那封邮件说起（Jacobson 当时在 Lawrence Berkeley 实验室）。邮件里把丢包的两种发现办法并排写，并给出为什么阈值取 3：

> detected one of two different ways: (a) via a retransmit timeout or (b) when some small number (3-4) of consecutive duplicate acks has been received (the "fast retransmit" algorithm).

意思是：（丢包）有两种发现办法：（a）靠重发超时；（b）连续收到少量（3 到 4 个）重复确认，也就是"快速重发"算法。

来源：Van Jacobson，modified TCP congestion avoidance algorithm，发给 end2end-interest 的邮件，1990-04-30，https://ee.lbl.gov/tcp.html。存档 `G-11-jacobson-ee-lbl-tcp-emails.txt` 第 779 到 782 行。

他在同一封信里给了 3 的理由：阈值取 3 个包、LBL 到 MIT 的带宽时延积约 24KB 即 16 个包时，快速重发发现丢包时管子是 75% 满的（存档同一文件第 785 到 788 行）。邮件里没有出现"fast recovery"这个词，叫的是 fast retransmit。

Linux 这边，1.3.0（1995-06-12）的 `net/Changes` 文件把"快速重发"列成待做项，写的是"看到约 3 个连续的、确认同一个旧值的确认，就把后面那个帧重发"，没有署名。第一份代码在 1.3.87（1996-04-12）：门槛常量写的是 2，触发的那行判断是计数等于常量加 1，也就是 3（从代码看是这样，没有找到作者的说明）。1.3.90（1996-04-16）加了快速恢复，注释引的是 draft-stevens-tcpca-spec-01。2.1.8（1996-11-09）的文件头同时列着 Pedro Roque 的"快速重发/快速恢复"、一位只署名 Eric 的"快速重发"，以及 Eric Schenk 的"按 Floyd 的做法避免快速重发战争"；判断条件改成"第三个重复确认"，并按草案分三步写了注释。几处各是谁写的，文件头没有分到每一版，没有查到。

#### 1997 到 2000 年：对方在确认里说明还收到了哪几段，重发的判断整套重写（2.1.36 到 2.4.0-test7）

改之前，确认只有一个数字，"这个序号之前的都收到了"；一窗数据里丢了不止一个包时，对方每次只能说出第一个缺口，发送方要一轮一轮地补。RFC 2018（1996-10）的摘要说的就是这件事：一窗里丢了多个包时 TCP 表现很差。它的办法是选择确认（SACK）：对方在确认里附上"我另外还收到了哪几段"，发送方就知道该补哪几个。

Linux 2.1.36（1997-04-23）里能解析这个选项，但开关默认是 0，所以实际不协商。2.1.91（1998-03-26）里才真的用在重发队列上，收到选择确认就给队列上的包打标记，开关默认变成 1。作者没有署名，提交里没有对应的文件头条目；能查到的只有 David S. Miller 在 1998-03-29 给这段代码发的一封修正邮件，这只能说明他在改，不能说明他写的。到 2.4.0-test7（2000-08-24），重发和乱序的判断整体换成了一套：连接有五个状态，Open（一切正常）、Disorder（有迹象但还没确认丢了）、CWR（窗口刚被减小）、Recovery（窗口已减，正在快速重发）、Loss（因为超时或对方反悔了选择确认，窗口已减）。同一段注释里把几种"怎么估计哪些包丢了"并排列出，其中一种叫 FACK（看最靠前的那个选择确认，认定它前面所有没被选择确认的包都丢了）：

> FACK: It is the simplest heuristics. As soon as we decided that something is lost, we decide that _all_ not SACKed packets until the most forward SACK are lost.

意思是：FACK 是最简单的估计办法：一旦认定有包丢了，就认定最靠前的那个选择确认之前所有没被选择确认的包都丢了。

来源：Linux 2.4.0-test7 `net/ipv4/tcp_input.c` 里的状态机注释，作者没有署名，2000-08-24，https://cdn.kernel.org/pub/linux/kernel/v2.4/old-test-kernels/linux-2.4.0-test7.tar.gz#net/ipv4/tcp_input.c。存档 `G-37-test7-state-machine-comment.txt` 第 62 到 63 行。

这套状态机最早出现在 2.4.0-test7 的预发版里，Linus 的版本说明只写"网络更新：TCP 重发和排序逻辑"。谁设计的，没有找到署名。两个人 2002 年在 USENIX FREENIX 上发表的论文（Pasi Sarolahti 和 Alexey Kuznetsov）把它当作 Linux TCP 的"拥塞控制引擎"来讲，但没有说谁写了代码。

#### 2012 到 2013 年：包太少凑不够三个重复确认，定时器到点之前先试探着发一个（3.5 到 3.10）

改之前，外面没确认的包少于 4 个时，对方回不出 3 个重复确认，发送方只能等超时。Yuchung Cheng（Google）2012-05-02 的补丁（3.5，2012-07-21 发布）把门槛按外面的包数降低，叫 Early Retransmit（ER）：

> It reduces DUPACK threshold (dupthresh) if outstanding packets are less than 4 to recover losses by fast recovery instead of timeout.

意思是：未确认的包少于 4 个时，把重复确认的门槛调低，用快速恢复代替超时来补丢失的包。

来源：Yuchung Cheng，tcp: early retransmit，提交说明，2012-05-02，https://github.com/torvalds/linux/commit/eed530b6c67624db3f2cf477bac7c4d005d8f7ba。存档 `G-46-git-early-retransmit-2012.txt` 第 14 到 16 行。

这还是靠对方回包。最后一个包丢了、后面没有包去触发对方回话时，什么都等不到。Nandita Dukkipati（Google）2013-03-11 的补丁（3.10，2013-06-30 发布）加了超时前的试探性重发（TLP，尾部丢包探测）：

> TLP's goal is to reduce tail latency of short transactions. It achieves this by converting retransmission timeouts (RTOs) occuring due to tail losses (losses at end of transactions) into fast recovery.

意思是：TLP 的目标是缩短短事务的尾部延迟。办法是把尾部丢包（事务最后丢的包）造成的重发超时，变成快速恢复。

来源：Nandita Dukkipati，tcp: Tail loss probe (TLP)，提交说明，2013-03-11，https://github.com/torvalds/linux/commit/6ba8a3b19e764b6a65e4030ab0999be50c291e6c。存档 `G-47-git-tlp-2013.txt` 第 17 到 19 行。

做法：连接状态正常、对方支持选择确认、外面只有一个包时，定时器排在"2 倍往返时间"和"1.5 倍往返时间加 200 毫秒"里较大的那个之后，到点发一个探测包，可以是新数据，也可以是重发一个，不等真正的超时；它和 ER 共用同一个开关。提交说明自己给的测量是：对短的网页事务重发超时减少 15%，HTTP 响应时间平均快 6%，第 99 百分位快 10%。这一条对应 C1·发包带上指纹和 C3·延迟不可预知：没有确认就没有消息，只能靠自己估的时间主动试一次。

#### 2015 到 2017 年：按发送时间的先后判断丢包，ER 和 FACK 先后被关掉、删掉（4.4 到 4.15）

改之前，判断丢包靠数重复确认的个数（门槛 3）或看选择确认到了哪个序号（FACK）；提交说明列了这类办法的三个限制：查不出尾部丢包，一有乱序就关掉，只在快速恢复里用、超时恢复里不用。改成看时间：一个包比最近确认到的那个包发得早了一小段时间还没确认，就认为丢了。这就是 RACK。Yuchung Cheng 的补丁 2015-10-16 提交（4.4，2016-01-10 发布）：

> RACK loss recovery uses the notion of time instead of packet sequence (FACK) or counts (dupthresh).

意思是：RACK 的丢包恢复用"时间"的概念，不用包的序号（FACK）或个数（重复确认门槛）。

来源：Yuchung Cheng，tcp: track the packet timings in RACK，提交说明，2015-10-16，https://github.com/torvalds/linux/commit/659a8ad56f490279f0efee43a62ffa1ac914a4e0。存档 `G-49-git-rack-part1-2015.txt` 第 15 到 16 行。

那一小段时间开始是 1 毫秒，观察到乱序以后改成最小往返时间的四分之一（同一系列的第二个补丁）。2017-01-12 的补丁（4.11，2017-04-30 发布）让它也能触发恢复，Early Retransmit 因为被它包含而关掉并删掉，FACK 默认关闭；2017-11-08 的补丁（4.15，2018-01-28 发布）把 FACK 整个删掉。TLP 的定时公式也在 4.14（2017-11-12）改过一次，旧公式有 10 毫秒的下限，对数据中心里的短往返太大。这一条对应 C2·到的次序不保证：判断丢包不能假设包是按序到的。

### §11.4 没走的路

- 去掉 0.2 秒的下限，改算法去照顾对方的延迟确认：2.2.1 的注释把这件事写成待办，没有做，也没有找到后来谁回答过。
- 照 RFC 6298（2011-06）把最小值取成 1 秒：该 RFC 规定算出来小于 1 秒就应该取到 1 秒，Linux 一直是 0.2 秒；没有找到 Linux 一方讲为什么不照办的话，只有 Sarolahti 和 Kuznetsov 2002 年的论文描述了这个事实。
- 把 ER 和另一个叫 THIN_DUPACK 的功能合并：Cheng 在提交说明里说"大家觉得好我乐意合并"，没有做；后来也没有查到合并。
- ER 一开始就不敢对乱序放手：提交说明写的缓解办法是推迟四分之一往返时间再进恢复，并且第一次乱序以后整条连接不再用它。

没有找到的：Linux 有没有考虑过翻倍以外的退避办法。

### §11.5 留下的遗憾

注释和数字对不上的一处，到 7.0 还在。放弃前的次数那条常量的注释从 0.99.1 起写"至少 90 分钟"，数字早就改成 15，7.0 里原样保留：

> This should take at least 90 minutes to time out.

意思是：这应该至少要 90 分钟才超时。

来源：Linux 7.0 `include/net/tcp.h`，https://github.com/torvalds/linux/blob/v7.0/include/net/tcp.h。存档 `G-60-v70-tcp-h-consts.txt` 第 33 到 34 行。

同一个常量旁边，2.3.41 起还写着"RFC1122 说限制是 100 秒，15 次按 RTO 不同约 13 到 30 分钟"，7.0 的文档写 924.6 秒（约 15.4 分钟）。三个数各不相同，都在源码或文档里。

- 0.2 秒和 120 秒两个写死的数，很晚才可以改。最小值：2007-08-30 David S. Miller 的补丁（2.6.23，2007-10-09 发布）允许按路由设，理由是手机网络在链路层自己重发，会造成不必要的超时重发；2024-06-03 Kevin Yang 的补丁（6.11，2024-09-15 发布）才有系统级的开关。最大值：2025-02-07 Eric Dumazet 的补丁（6.15，2025-05-25 发布）才有开关，提交说明提醒把它调小的同时要把放弃前的次数调大，否则总的超时会变短。
- 对方一直不回时，放弃得太晚。2010 年 Jerry Chu 的补丁（2.6.37，2011-01-04 发布）让程序自己定多久放弃，提交说明写的原因是按系统默认值，在普通广域网环境里可能要 20 分钟。
- FACK 被关掉以后还留了十个月当后备。Cheng 2017-01-12 的提交说明：

> But we still keep the FACK implementation for backup if RACK has bugs that needs to be disabled.

意思是：但我们仍保留 FACK 的实现，作为 RACK 有 bug 需要关掉时的后备。

来源：Yuchung Cheng，tcp: disable fack by default，提交说明，2017-01-12，https://github.com/torvalds/linux/commit/94bdc9785a1136cef6a982b042719783978e8a26。存档 `G-51-git-fack-disable-2017.txt` 第 39 到 40 行。

- 超时后误判的处理，F-RTO（超时重发之后先别重发更多旧数据，看后面的确认判断刚才是不是误判）：Pasi Sarolahti 2002-10-09 加（2.5.43，2002-10-15），动机是无线网上延迟突然变大会触发超时但并没有包丢；同一天又改成默认关，提交说明只有标题，没有找到理由。2013-03-20 Yuchung Cheng 按 RFC 5682 重写（3.10）。

### §11.6 时间表

| 时间 | 内核版本 | 谁 | 改了什么 | 凭据 |
|---|---|---|---|---|
| 1992-09-29 | 0.98 | Ross Biro（提交说明写 net-1） | 第一份 TCP：每个确认取一半平均、超时把估计值乘 2、最多重发 10 次 | `G-74-v098-commit-message.txt`、`G-78-v098-rtt-estimate.txt`、`G-21-v098-tcp-h-retr.txt` |
| 1992-12-21 到 1993-06-07 | 0.99.1、0.99.10 | 没查到 | 放弃前的次数 25、再改成 15，注释都写"至少 90 分钟" | `G-23-v0991-tcp-h-retr.txt`、`G-24-v09910-tcp-h-retr.txt` |
| 1993-07-17 | 0.99.11 | 没查到 | 平均偏差；重发后的包不参与量往返时间；下限 0.1 秒、上限 2 分钟 | `G-25-v09911-rtt-estimate.txt` |
| 1994-02-02 | 0.99.15 | 没查到 | 每次重发等待时间翻倍，封顶 120 秒 | `G-26-v09915-ip-retransmit-backoff.txt` |
| 1994 年中 | 1.1.20 前后（存档取 1.1.23，1994-06-27） | 没查到 | 下限 0.2 秒，理由是 BSD 的延迟确认 | `G-27-v1123-rto-min-20.txt`、`G-66-kernelorg-listing-v11.txt` |
| 1995-06-12 | 1.3.0 | 没有署名 | `net/Changes` 把快速重发列成待做项 | `G-28-v130-changes-fast-retransmit.txt` |
| 1996-04-12 到 04-16 | 1.3.87、1.3.90 | 没查到 | 第一份快速重发的代码；快速恢复 | `G-29-v1387-dupack-code.txt`、`G-65-v1390-fast-recovery.txt` |
| 1996-11-09 | 2.1.8 | 文件头署名 Pedro Roque、Eric、Eric Schenk | 第三个重复确认触发；防快速重发战争 | `G-31-v218-fast-retrans.txt`、`G-63-v218-tcp-input-header.txt` |
| 1997-04-23 到 1998-03-26 | 2.1.36、2.1.91 | 没查到 | 选择确认先能解析但默认关，后真用在重发队列上且默认开 | `G-44-v2136-sysctl-sack-zero.txt`、`G-42-v2191-sacktag.txt`、`G-43-v2191-sysctl-sack-default.txt` |
| 1997-06-16 | 2.1.43 | 没查到 | 放弃前的两个次数成为可调项 | `G-32-v2143-retries-sysctl-vars.txt` |
| 1999-01-28 到 2000-01-28 | 2.2.1、2.3.41 | erics（2.2.1 的注释）；2.3.41 没查到 | 下限和上限的理由与 FIXME；两个数有了名字；第一个次数从 7 改成 3 | `G-34-v221-rto-bound-erics.txt`、`G-41-v2341-tcp-h-consts.txt` |
| 2000-08-24 | 2.4.0-test7 | 没查到 | 重发和乱序判断整套换成五个状态 | `G-37-test7-state-machine-comment.txt`、`G-35-test7pre1-commit-msg.txt` |
| 2002-10-15 | 2.5.43 | Pasi Sarolahti | F-RTO 加入并同一天改成默认关 | `G-45-bk-frto-sarolahti-2002.txt`、`G-77-bk-frto-off-by-default.txt` |
| 2007-10-09 | 2.6.23 | David S. Miller | 最小等待时间可以按路由设 | `G-57-git-rto-min-route-2007.txt` |
| 2011-01-04 | 2.6.37 | Jerry Chu | 程序可以自己定多久放弃 | `G-56-git-tcp-user-timeout-2010.txt` |
| 2012-07-21 | 3.5 | Yuchung Cheng | Early Retransmit | `G-46-git-early-retransmit-2012.txt` |
| 2013-06-30 | 3.10 | Nandita Dukkipati；Yuchung Cheng 另按 RFC 5682 重写 F-RTO | 超时前的试探性重发；F-RTO 重写 | `G-47-git-tlp-2013.txt`、`G-55-git-frto-rfc5682-2013.txt` |
| 2016-01-10 | 4.4 | Yuchung Cheng | 按发送时间判断丢包 | `G-49-git-rack-part1-2015.txt`、`G-50-git-rack-part2-2015.txt` |
| 2017-04-30 | 4.11 | Yuchung Cheng | 按时间判断能触发恢复；Early Retransmit 删除；FACK 默认关 | `G-80-git-rack-trigger-2017.txt`、`G-53-git-er-remove-2017.txt`、`G-51-git-fack-disable-2017.txt` |
| 2017-11-12、2018-01-28 | 4.14、4.15 | Yuchung Cheng；Eric Dumazet | 试探重发的定时公式改了；FACK 删除；重发队列从链表改成红黑树 | `G-48-git-tlp-timeout-2017.txt`、`G-52-git-fack-retire-2017.txt`、`G-54-git-rbtree-rtx-2017.txt` |
| 2024-09-15、2025-05-25 | 6.11、6.15 | Kevin Yang；Eric Dumazet | 最小等待时间、最大等待时间各有了系统级的开关 | `G-58-git-rto-min-us-sysctl-2024.txt`、`G-59-git-rto-max-ms-sysctl-2025.txt` |

### §11.7 和硬条件对一下

| 哪次改动 | 当时出了什么事 | 对上哪条硬条件 |
|---|---|---|
| 0.99.11 到 0.99.15 的平均偏差和翻倍封顶 | 往返时间每条链路不同、还在变，写死的数不够 | C3·延迟不可预知 |
| 1.1.x 的 0.2 秒下限 | 对端的延迟确认让确认晚到，等待时间太短会误判 | C3·延迟不可预知 |
| 1.3.87 到 2.1.8 的重复确认 | 丢一个包要白等一个超时 | C1·发包带上指纹；C2·到的次序不保证 |
| 2.1.91 的选择确认 | 一窗里丢多个包，每次只能说一个缺口 | C1·发包带上指纹；C2·到的次序不保证 |
| 3.5 的 ER 和 3.10 的试探性重发 | 包太少或丢的是最后一个，没有后续包触发对方回话 | C1·发包带上指纹；C3·延迟不可预知 |
| 4.4 到 4.15 的按时间判断 | 数个数的门槛一遇乱序就不准 | C2·到的次序不保证 |
| 15 次的放弃上限 | 对方一直不回，没有人通知它还在不在 | C6·两端只能靠包对齐状态 |

这个零件要对付的硬条件从第一版到现在没有变：发出去的包会丢、会乱序，往返时间每条链路不同（C1·发包带上指纹、C2·到的次序不保证、C3·延迟不可预知）。变的是"怎么判断丢了"用的信息：先是只靠等够时间，然后是数重复确认的个数，然后是对方说明收到了哪几段，最后是比较包发出的时间先后；同时，超时之前先试探一次，把原来只能等超时才能发现的尾部丢包也纳入快速的这一路。

这一节可以带走的做法：先用一个够用的简单办法，等碰到具体的丢包形态再加一层判断，这一节里从 0.98 的一半平均，到平均偏差，到重复确认，到选择确认，到按时间判断，每一层都是这样加的；新办法进来以后，旧办法先关掉、留一段时间当后备，确认没问题再删，这一节里 FACK 经过了从 4.11 的默认关到 4.15 的删除，Early Retransmit 也是在新办法能触发恢复的同一批补丁里先关后删。

重发管的是"丢了以后怎么补"；一次最多放多少个包出去才不至于把路压垮，这个数是怎么定的？

## §12 拥塞窗口怎么加怎么减，算法可以换

先说结论：Linux 第一版 TCP（0.98，1992 年）起步只发 1 个包，每收到一个确认窗口就加，超时减半；"记住出事的位置"是 1.0 之前的 alpha 版才补上的。默认算法换过两次：2.6.8（2004 年）为高速长距离线路换成 BIC，2.6.19（2006 年）换成 CUBIC，7.0 里还是它。起步窗口 2011 年（2.6.39）从 2 到 4 个包改成 10 个，依据是 Google 的测量。2.6.13（2005 年）起算法可以替换，BBR 和用 BPF 写的算法都是从这个口子进来的。

第三篇 §11 讲的是它现在的样子：窗口起步 10 个包，丢包后砍到七成，再按先慢后快的曲线长回去。这一节讲每一步是什么时候、被什么事逼着变成这样的。协议这一边的源头（1986 年 10 月吞吐骤降，1988 年 Jacobson 的论文）见 §3.2，这里只接着讲 Linux 这一边。

![§12 示意图：拥塞窗口的加减和默认算法从 1992 年到 7.0 的四个时期](pics/04-evo-h.svg)

### §12.1 最早的样子

先说为什么需要这个窗口：因为路是很多连接共用的，能过多少没有任何一方通知，超了只会丢包（C5·路上容量没人报）；发送方要解决的是一次最多放多少个没确认的包出去；所以连接记录里要有一个数，每次发之前先和它比，这个数就是拥塞窗口。

0.98（1992-09-29）是 Linux 第一次带网络代码的版本，代码是 Ross Biro 写的。连接一建立，窗口就是 1，并且按指数增长：

> sk->cong_window = 1; /* start with only sending one packet at a time. */
> sk->exp_growth = 1;  /* if set cong_window grow exponentially every time
> we get an ack. */

意思是：窗口设成 1，也就是一次只发一个包；这个标志打开时，每收到一次确认窗口就按指数增长。

来源：Ross Biro，Linux 0.98 的 net/tcp/sock.c，1992-09-29，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=49a5ead6f581d947f74bb0acab00edd2184f84a6#net/tcp/sock.c。存档 `H-01-v098-sock-cong-init.txt` 第 14 到 16 行。

重发超时的时候，同一个版本把窗口减半，并且关掉指数增长：

> if (sk->cong_window > 1) sk->cong_window = sk->cong_window / 2; sk->exp_growth = 0;

意思是：窗口大于 1 就减半，之后不再按指数增长。

来源：Ross Biro，Linux 0.98 的 net/tcp/tcp.c，同上提交，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=49a5ead6f581d947f74bb0acab00edd2184f84a6#net/tcp/tcp.c。存档 `H-02-v098-tcp-cong-halve.txt` 第 21 到 23 行。

所以第一版只有三件事：起步 1 个包，收到确认就涨，超时就减半。没有任何东西记着"上一次是在哪个位置出的事"。后面所有的改动，都是在这三件事上改：起步改多大，涨的时候怎么涨，出事之后怎么减、怎么长回去。

### §12.2 出了什么事

出的事一共三件，各在不同的年份撞上，各有当事人的话。

第一件，窗口涨得太慢。标准的做法是每个往返只加 1 个包，丢包时减半。BIC 的作者 Lisong Xu、Khaled Harfoush、Injong Rhee（北卡州立大学，INFOCOM 2004 论文的会前版本）算过一笔账：在 10Gbps、1500 字节的包的线路上，把窗口涨满需要 83,333 个往返；往返 100 毫秒时约 1.5 小时（这是论文的原数；把前两个数直接相乘是 8333 秒，约 2.3 小时，论文没有解释这个差别；存档 `H-56-bic-paper-prepub.txt` 第 24 到 27 行）。线路越快越长，减半之后越补不回来。

第二件，起步窗口太小。网页的响应多数很短，在窗口涨起来之前就发完了，起步窗口多大，就决定了要等几个往返。Google 的 Nandita Dukkipati 等人 2010 年的论文写的是：起步窗口最多 4 个包，常见是 3 个包（约 4KB），自 2002 年以来没变过。原话放在 §12.3 的 2011 年一条里。

第三件，只拿丢包当信号。路上缓冲区大的时候，靠丢包判断的算法会把它一直填满；缓冲区小的时候，一点突发的丢包就被当成拥塞。这是 BBR 作者的说法，放在 §12.3 的 2016 年一条里。

这三件对上同一条硬条件，C5·路上容量没人报：路能过多少没人告诉发送方，它只能自己试。三十年里改的是"怎么试"。

### §12.3 怎么一步步改成现在这样

#### 1993 到 1994 年：超时以后记住出事的位置，再慢慢涨回去（0.99.14w 到 1.0）

改之前，超时只把窗口减半，没有任何东西记着"在哪里出的事"；改完以后，超时窗口回到 1，同时把出事时窗口的一半记下来，涨到那个位置以前每个确认加 1 个包，过了那个位置每满一个窗口的确认数才加 1 个包。这几个版本是 1.0 之前的 alpha 版，没有找到它们的发布日期，也没有找到是谁写的。

先到的是 0.99.14w，注释里写了当时只想做最简单的：

> If we had the full V-J mechanism, this might be right.  But for the moment we want simple slow start after error.

意思是：如果有完整的 V-J（Van Jacobson）机制，上面那段减半的写法可能是对的；眼下出错之后只想做简单的慢启动，也就是窗口回到 1。

来源：Linux 0.99.14w 的 net/inet/tcp.c 注释，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=cef8406fb05b72926043a46292df011c955e5195#net/inet/tcp.c。存档 `H-05-v099-14w-retransmit-before.txt` 第 14 到 15 行。

下一个 alpha 版 0.99.14x 把窗口的一半记成"慢启动门限"（ssthresh），超时后窗口回到 1，收到确认时按 Jacobson 的办法涨，注释里直接点了论文：

> This is Jacobson's slow start and congestion avoidance. SIGCOMM '88, p. 328.  Because we keep cong_window in integral mss's, we can't do cwnd += 1 / cwnd.  Instead, maintain a counter and increment it once every cwnd times.

意思是：这是 Jacobson 的慢启动和拥塞避免（SIGCOMM 1988 论文第 328 页）。因为窗口以整数个 MSS 计，没法做"每次加 窗口分之一"，所以另外用一个计数器，每数满窗口那么多次才加 1。

来源：Linux 0.99.14x 的 net/inet/tcp.c 注释，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=adc5f0ec25463ac8e6b504ec01032306a236074c#net/inet/tcp.c。存档 `H-04-v099-14x-ack-slowstart.txt` 第 21 到 24 行。

这两个版本都在 0.99.15（1994-02-02）之前；1.0（1994-03-14）这部分的写法和 0.99.14x 相同。常见的说法是"Linux 的拥塞控制是 2.6 才有的"，查到的是 1.0 就已经带着 Jacobson 的慢启动。这一步对上 C5·路上容量没人报：那个"上次在哪里出的事"的数，是发送方自己试出来的第一份记录。

#### 2004 年：为高速长距离线路加 BIC，2.6.8 起默认（2.6.6 到 2.6.8）

改之前，窗口每个往返只加 1 个包，长而快的线路上涨不满；改完以后，窗口大的时候每次加一个较大的量，窗口小的时候用二分查找的办法往上逼近，这个算法叫 BIC，它和原来的做法一样靠丢包判断路满了，先作为一个可以开关的选项进了内核，两个版本后变成默认。

Stephen Hemminger 在 2004-05-08 把 BIC 带进 2.6.6。BIC 是北卡州立大学开发的，原来的代码是为 2.4 的一个测试补丁写的，他的提交说明里说自己没有真正的高速长距离网络可测，只在带延迟的 1G 链路上试过，结果比原来的做法更稳定、一样快。2.6.7（2004-06-15）里这个开关默认是关的；David Miller 2004-06-15 的一个提交把几个可调项的默认值一起改了，其中就有 BIC 的开关，说明里只有一个列表，没有理由；2.6.8（2004-08-13）里它默认是开。

CUBIC 论文也说，Linux 从 2.6.8 起选 BIC-TCP 作默认。RFC 8312 写的是"2005 年"，和源码、论文对不上；两个说法都在这里，按源码和论文写 2004 年。

#### 2005 年：算法做成可以替换的（2.6.13）

改之前，BIC 这类算法的代码写死在处理收包的那个大文件里，每加一个算法就要改核心代码，而同一个补丁序列里除了框架，还列了 Westwood、HighSpeed、Hybla、Vegas、H-TCP 好几个算法；改完以后，每个算法只提供一组操作函数，可以编进内核也可以做成模块，核心代码不用动。

Hemminger 2005-05-24 发出的补丁序列第三版，目标就是 2.6.13；框架的提交是 2005-06-23，合入的是 Miller，2.6.13 在 2005-08-28 发布。提交说明这样写：

> Allow TCP to have multiple pluggable congestion control algorithms. Algorithms are defined by a set of operations and can be built in or modules.  The legacy "new RENO" algorithm is used as a starting point and fallback.

意思是：让 TCP 可以有多个可插拔的拥塞控制算法；每个算法由一组操作定义，可以编进内核，也可以做成模块；原来的"new RENO"（靠丢包判断，每个往返加 1、丢包减半）当起点，也当退路。

来源：Stephen Hemminger，[TCP]: Add pluggable congestion control algorithm infrastructure.，2005-06-23，https://github.com/torvalds/linux/commit/317a76f9a44b437d6301718f4e5d08bd93f98da7。存档 `H-21-commit-pluggable-infra.txt` 第 13 到 16 行。

这次提交改了 13 个文件，新增 399 行、删除 999 行。提交说明里没有写为什么要做成可替换，没有找到 Hemminger 或 Miller 对此的原话。从那时到今天，接口一直是这个形状：算法要么提供一个"算新窗口"的函数，沿用核心的经典处理，要么自己完全接管所有拥塞控制行为（7.0 里的 `tcp_congestion_ops`）。

#### 2006 年：默认从 BIC 换成 CUBIC（2.6.16 到 2.6.19）

改之前，BIC 的窗口增长太激进，对同一条路上的标准做法不公平；改完以后，窗口的增长函数换成一条三次曲线，刚减完时涨得慢，离上次出事的位置远了涨得快，接近时又慢下来，这个算法叫 CUBIC，也是靠丢包判断。

Hemminger 2005-12-13 写好、2006-01-03 提交的补丁，用 CUBIC 取代 BIC 1.1，进了 2.6.16（2006-03-19）；同一天（2005-12-13）他还把 BIC 里一个"在某些情况下不管用"的低利用率检测删掉了。CUBIC 的作者 Ha、Rhee、Xu 等在 RFC 8312 里写它的设计目标：比 BIC 更不激进、对标准做法更公平，同时保留 BIC 的稳定、窗口可扩展和往返时间公平。

换默认是 2006-09-24 同一天的两个提交。第一个把"默认算法怎么选"改了：以前默认是"最后装的那个模块"，改成配置时指定、和装载顺序无关；第二个才把默认换掉：

> Change default congestion control used from BIC to the newer CUBIC which it the successor to BIC but has better properties over long delay links.

意思是：默认的拥塞控制从 BIC 换成更新的 CUBIC，它是 BIC 的后继，在长延迟链路上性质更好。（"it the"是原文的笔误。）

来源：Stephen Hemminger，[TCP]: make cubic the default，2006-09-24，https://github.com/torvalds/linux/commit/597811ec167fa01c926a0957a91d9e39baa30e64。存档 `H-23-commit-cubic-default.txt` 第 13 到 14 行。

2.6.18（2006-09-19）的配置说明里默认还是 BIC，2.6.19（2006-11-29）起是 CUBIC，7.0 的配置里仍是 CUBIC，BIC 反而降成默认编成模块。2008-10-29 Sangtae Ha 提交的 CUBIC v2.3（2.6.29，2009-03-23）里又加了一个新的起步办法 HyStart，文件头说出自他和 Rhee 2008 年的技术报告。BBR 的文章把它描述成遇到延迟变大就退出起步阶段的探测；第三篇 §11 实测里起步在 36 个包就收手，是同一类做法。HyStart 为什么需要，没有找到作者的说明。

#### 2011 年：起步窗口从 2 到 4 个包改成 10 个（2.6.39）

改之前，起步窗口是 2 到 4 个包，按段的大小定；改完以后固定成 10 个包。起因是网页的响应大多很短，起步太小，往返就白白多等几个。

2.4.0 的预发行版里已经有按线路决定起步窗口的做法，注释说得很保守，数字取自一份 RFC，编号写的是 1414：

> Increase initial CWND conservatively: if estimated RTT is low enough (<20msec) or if we have some preset ssthresh. Numbers are taken from RFC1414.

意思是：保守地加大起步窗口：只有估计的往返时间足够低（小于 20 毫秒），或者已经有预设的门限时才加大。数字取自 RFC1414。

来源：Linux 2.4.0 预发行版的 net/ipv4/tcp_input.c 注释，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=13a80dffb74939e292b6e90e5d79dd26d577489f#net/ipv4/tcp_input.c。存档 `H-14-v24pre-tcp-init-cwnd.txt` 第 9 到 12 行。

到 2.6.38，起步窗口按段的大小在 2、3、4 个包之间取：段不大于 1095 字节取 4，大于 2190 字节取 2，其余取 3。常见以太网的段是 1460 字节，所以起步是 3 个包，和 Google 论文说的"最多 4 个、常见 3 个"一致。

Google 的 Dukkipati 等人 2010 年的论文（ACM SIGCOMM CCR）给出了改的理由。他们说起步窗口自 2002 年以来没有变过：

> init cwnd has remained unchanged since 2002.

意思是：起步窗口自 2002 年以来一直没有变过。

来源：Nandita Dukkipati 等，An Argument for Increasing TCP's Initial Congestion Window，ACM SIGCOMM CCR，2010，https://developers.google.com/speed/protocols/tcp_initcwnd_paper_ccr_final.pdf。存档 `H-57-initcwnd-paper-2010.txt` 第 32 行。

论文接着说，网络上多数连接很短，在退出慢启动之前就结束了，所以起步窗口是决定完成时间的关键数。他们的建议是至少 10 个包（约 15KB）；大规模实验里网页响应的平均延迟约少 10%，重传率平均只多 0.5%，多出来的重传大部分来自那些靠开多条并发连接绕开慢启动的程序。

Linux 的提交是 David Miller 2011-02-02 做的，Dukkipati 签认（她当时在 Google），2.6.39 在 2011-05-18 发布。提交说明只有一个标题：

> tcp: Increase the initial congestion window to 10.

意思是：把起步拥塞窗口加到 10。

来源：David S. Miller，tcp: Increase the initial congestion window to 10.，2011-02-02，https://github.com/torvalds/linux/commit/442b9635c569fef038d5367a7acd906db4677ae1。存档 `H-27-commit-iw10.txt` 第 11 行。

"起步 10 个包"这个数就这样来：不是推出来的，是 Google 拿真实流量量出来的。说明里没有别的理由，理由在论文里。7.0 里这个常量的注释指向 RFC 6928（2013 年 4 月，作者 J. Chu、N. Dukkipati、Y. Cheng、M. Mathis，建议上限 10 个段、14600 字节）。常见的说法是 Linux 照着这份 RFC 改的；查到的是提交比 RFC 早两年多，当时的说明里没有引用它。

#### 2011 年：恢复期间不再把窗口一路压到最低（3.2）

改之前，发现丢包以后，每收到一个确认就把窗口压到"路上还有多少个包"加 1，短连接常常因此在恢复结束时没有数据在路上，又从头慢启动；改完以后，窗口按比例降下来，恢复结束时尽量落在拥塞算法算出来的那个窗口上。

Dukkipati 2011-08-21 提交，3.2 在 2012-01-04 发布，取代原来的"窗口减半"做法（按比例降速，PRR）。她在说明里写了要解决的具体麻烦：

> As an example, with the existing rate halving implementation a single loss event can cause a connection carrying short Web transactions to go into the slow start mode after the recovery. This is because during recovery Linux pulls the congestion window down to packets_in_flight+1 on every ACK.

意思是：举个例子，用现有的窗口减半做法，一次丢包就可能让一条传短网页的连接在恢复之后进入慢启动。这是因为恢复期间，Linux 每收到一个确认就把拥塞窗口拉到在途包数加 1。

来源：Nandita Dukkipati，Proportional Rate Reduction for TCP，2011-08-21，https://github.com/torvalds/linux/commit/a262f0cdf1f2916ea918dc329492abb5323d9a6c。存档 `H-28-commit-prr.txt` 第 31 到 35 行。

提交说明还给了一份 IETF 草案和 IMC 2011 的论文；RFC 6937 是 2013 年才出的 PRR 文件，Linux 的实现比它早。这是 §12.2 第二件事的另一面：短连接受不了窗口被压低。

#### 2016 到 2017 年：BBR 不再看丢包，改成测带宽（4.9 到 4.13）

改之前，默认的算法靠丢包判断路满了，窗口是主控的量；改完以后，BBR 不直接对丢包反应，而是测瓶颈的带宽和最短往返时间，主控的量是发送速率，窗口退居次要。发送速率靠一个叫 pacing 的做法实现：把包按固定的间隔发出去，不一次发一串。

Neal Cardwell（Google）2016-09-19 提交，进 4.9（2016-12-11）。提交说明里先说了为什么：

> The Internet has predominantly used loss-based congestion control (largely Reno or CUBIC) since the 1980s, relying on packet loss as the signal to slow down.

意思是：因特网从 80 年代起主要用靠丢包判断拥塞的算法（多半是 Reno 或 CUBIC），把丢包当成"该慢下来"的信号。

来源：Neal Cardwell，tcp_bbr: add BBR congestion control，2016-09-19，https://github.com/torvalds/linux/commit/0f8782ea14974ce992618b55f0c041ef43ed0b78。存档 `H-29-commit-bbr.txt` 第 26 到 28 行。

说明里还说，BBR 在 Google 内部骨干网和 google.com、YouTube 服务器上明显提高了吞吐、降低了延迟。BBR 论文（ACM Queue，2016）把 §12.2 第三件事说得更具体：缓冲区大时靠丢包的算法会把它填满，缓冲区小时又把突发的丢包当成拥塞。

最初 BBR 要靠一个专门做 pacing 的发包调度器（fq）。Eric Dumazet 在 2017-05-16 的提交里让 TCP 自己做 pacing，没有 fq 也能跑 BBR，4.13 在 2017-09-03 发布。7.0 里 BBR 的配置项默认不编，默认算法仍是 CUBIC。

### §12.4 没走的路

Vegas 是 Linux 里曾经默认打开、后来又关掉再删掉的算法。它靠估计带宽、比较预期和实际的发送速率提前发现拥塞，不等丢包。2.1.8（1996-11-09）里，它是和另一种做法并存的两种慢启动和拥塞避免之一，开关默认是开；代码注释对自己很不放心：

> Warning: This code is a scratch implementation taken from the paper only.

意思是：警告：这段代码是只照论文临时写出来的。

来源：Linux 2.1.8 的 net/ipv4/tcp_input.c 注释，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/commit/?id=1077027158c2c39847470412d157e95714e62bd9#net/ipv4/tcp_input.c。存档 `H-69-v218-vegas-sysctl-default1.txt` 第 36 到 37 行。

2.1.11（1996-11-18）把开关改名并把默认改成关，距离加入只隔了九天；2.1.92（1998-04-02）里 Vegas 的代码和开关都不在了，只剩一种做法。这几次的提交说明只有"Import 版本号"，没有找到是谁加的、为什么改默认、为什么删。Linus 的 2.1.92 发布说明提到了 Miller 把 TCP 栈从几周前的问题里整治好，没有提 Vegas。

2004-04-21 Miller 又把 Vegas 加回 2.6 内核，说明里说是"几年前一个 2.3.x 内核 hack 的移植"，但源码里 Vegas 最早出现在 2.1.8，两处对不上，没有查 2.3.x 里是否另有一份。2004-06-15 同一天，Vegas 先被设成默认，22 小时后 Miller 又把它关回去，标题写的是暂时先不默认开，没有给理由。

Vegas 为什么一直没成默认，没有找到 Linux 当事人的原话。学术上两边的说法不一样：Brakmo 和 Peterson 1995 年的论文说 Vegas 不损害 Reno 的吞吐；Mo 等人 1998 年的论文引述别人的测量，说 Vegas 和 Reno 竞争时拿不到公平份额，Reno 多拿约 50%。这两份都不是 Linux 作者写的，不能当成 Linux 不默认 Vegas 的原因。

- 同一个补丁序列里的 Westwood、HighSpeed、Hybla、H-TCP 等：到 7.0 都还在，Westwood 和 H-TCP 默认编成模块，Vegas 默认不编。没有找到它们没成默认的当事人原话，只有配置里每个算法的简介。
- 把拥塞控制搬到用户态：Martin KaFai Lau 2020-01-08 的提交（进了 5.6，2020-03-29 发布）让算法可以用 BPF 写，说明里提到以前有人想搬到用户态，理由是迭代更快、摆脱生产环境里长尾的旧内核，他认为这些都有道理；采用的办法是算法仍在内核里跑，只是用 BPF 写。
- BIC 没有被删：换了默认以后，它一直留在内核里，到 7.0 默认编成模块。

### §12.5 留下的遗憾

- 默认算法的选法本身晚了：2.6.8 靠一个开关决定，到 2006 年才有"配置时选默认"，在那之前换默认算法不是改一个常量。
- 2.4.0 起步窗口的注释写的 RFC 编号是 1414；RFC 3390 的文件头写它取代的是 RFC 2414，两处对不上，没有核对注释想指哪一份。
- Vegas 的来历有两种说法对不上：2004 年的提交说明说是 2.3.x 的移植，源码里最早是 2.1.8。
- BBR 的配置说明写它需要 fq，4.13 的提交和 7.0 里 tcp_bbr.c 的注释写没有 fq 时 TCP 自己退回内部 pacing，两处说法不一致。
- 2.1.92 里留着一个没有答案的疑问：拥塞窗口比接收方的最大窗口大很多倍时怎么办。7.0 里有没有解决，没有查。
- BBR 7.0 里仍是第一代；后续版本有没有进主线，这里没有一手资料。

### §12.6 时间表

| 时间 | 内核版本 | 谁 | 改了什么 | 凭据 |
|---|---|---|---|---|
| 1992-09-29 | 0.98 | Ross Biro | 起步 1 个包，指数增长，超时减半 | `H-01-v098-sock-cong-init.txt`、`H-02-v098-tcp-cong-halve.txt` |
| 1994-02-02 之前（alpha 版，日期没查到） | 0.99.14w、0.99.14x（1.0 带着） | 没查到 | 超时回到 1，记住窗口一半，Jacobson 的慢启动加拥塞避免 | `H-05-v099-14w-retransmit-before.txt`、`H-03-v099-14x-retransmit-ssthresh.txt`、`H-04-v099-14x-ack-slowstart.txt`、`H-06-v10-tcp-ack-slowstart.txt` |
| 1996-11-09 到 1998-04-02 | 2.1.8 到 2.1.92 | 没查到 | Vegas 开关先默认开、再默认关、最后被删 | `H-69-v218-vegas-sysctl-default1.txt`、`H-70-v2111-cong-avoid-default0.txt`、`H-72-v2192-cong-avoid-single.txt` |
| 1999-01-25 | 2.2.0 | Pedro Roque（文件头署名） | Reno 式快速重传和快速恢复，细节见 §11 | `H-11-v22-tcp-input-header.txt`、`H-12-v22-tcp-fast-retrans.txt` |
| 2001-01-04 之前 | 2.4.0 预发行版 | 没查到 | 起步窗口按往返时间和门限决定，数字取自一份 RFC | `H-14-v24pre-tcp-init-cwnd.txt` |
| 2004-05-08 到 2004-08-13 | 2.6.6 到 2.6.8 | Stephen Hemminger、David Miller | BIC 加入，先是开关默认关，2.6.8 起默认开 | `H-32-commit-bic-2-6-6.txt`、`H-33-commit-bic-default-sysctl.txt`、`H-56-bic-paper-prepub.txt` |
| 2005-06-23 | 2.6.13（2005-08-28） | Hemminger，Miller 合入 | 拥塞算法做成可替换的 | `H-21-commit-pluggable-infra.txt`、`H-61-lkml-0505-0286.txt` |
| 2006-01-03 到 2006-09-24 | 2.6.16 到 2.6.19 | Hemminger | CUBIC 加入，默认从 BIC 换成 CUBIC | `H-25-commit-cubic-v2.txt`、`H-23-commit-cubic-default.txt`、`H-59-rfc8312-cubic.txt` |
| 2008-10-29 | 2.6.29（2009-03-23） | Sangtae Ha | CUBIC 带上 HyStart，起步阶段遇到延迟变大就收手 | `H-31-commit-cubic-v23-hystart.txt`、`H-75-v2629-tcp-cubic-header.txt` |
| 2011-02-02 | 2.6.39（2011-05-18） | David Miller，Dukkipati 签认 | 起步窗口固定成 10 个包 | `H-27-commit-iw10.txt`、`H-42-v2638-rfc3390-packets.txt`、`H-57-initcwnd-paper-2010.txt` |
| 2011-08-21 | 3.2（2012-01-04） | Nandita Dukkipati | 恢复期间窗口按比例降，取代减半 | `H-28-commit-prr.txt` |
| 2016-09-19 | 4.9（2016-12-11） | Neal Cardwell | BBR 加入，主控量是发送速率 | `H-29-commit-bbr.txt`、`H-63-bbr-acmqueue-archive.txt` |
| 2017-05-16 | 4.13（2017-09-03） | Eric Dumazet | TCP 自己做 pacing，BBR 不再依赖 fq | `H-48-commit-internal-pacing.txt`、`H-40-v70-kconfig-bbr.txt` |
| 2020-01-08 | 5.6（2020-03-29） | Martin KaFai Lau | 拥塞算法可以用 BPF 写 | `H-30-commit-bpf-struct-ops.txt` |

### §12.7 和硬条件对一下

| 哪次改动 | 当时出了什么事 | 对上哪条硬条件 |
|---|---|---|
| 0.99.14x 记住出事的位置 | 超时只减半或回到 1，不知道上次是在哪里出的事 | C5·路上容量没人报：发送方自己试，要留一份试的记录 |
| 2.6.8 起默认用 BIC | 窗口每个往返加 1，10Gbps 线路涨满要 1.5 小时 | C5·路上容量没人报：线路变快变长，试得太慢 |
| 2.6.13 算法可替换 | 补丁序列里同时有 BIC、Westwood、HighSpeed、Hybla、Vegas、H-TCP 好几个算法，各自针对不同的线路 | 不是八条里的哪一条，是算法多了，改一个就要动核心代码 |
| 2.6.19 默认换成 CUBIC | BIC 过于激进，对同一条路上的标准做法不公平 | C8·一台机器上很多程序：共用一条路，要有大家都守的规矩 |
| 2.6.39 起步 10 个包 | 网页响应很短，起步 3 个包还没涨起来就发完了 | C5·路上容量没人报：起步先试多少，起因是用法和线路变了 |
| 3.2 按比例降速 | 恢复期间每个确认都压低窗口，短连接恢复后重新慢启动 | C5·路上容量没人报；C1·发包带上指纹：恢复靠确认推着走 |
| 4.9 BBR | 缓冲区大时丢包来得太晚，缓冲区小时丢包不等于拥塞 | C5·路上容量没人报：换了一种信号去试 |

这个零件要对付的硬条件从第一版到现在没变：路能过多少没人告诉发送方，只能自己试（C5·路上容量没人报）。变的是三件事：用什么信号判断路满了（丢包，到往返时间，再到测得的带宽）；起步先试多少（1 个包，2 到 4 个，10 个）；谁来换算法（改核心代码，到做成模块，再到 BPF 写的程序）。

这一节可以带走的做法：把一个没有答案的数，先定成保守的固定值，等真实线路和用法的测量出来再改。可以看到两次：2.4.0 的 2 到 4 个包，到 2011 年依据 Google 的大规模实验改成 10。另一条是把会变的那一部分做成可以替换的接口，换默认就只是换一个选择：2.6.13 做成接口以后，换默认（2.6.19）、加新算法（BBR）、改成程序来写（BPF）都没有再动核心代码。

拥塞窗口管的是路上；两端机器自己给一条连接留多少内存，这个上限是谁定的、怎么变的？

## §13 两个缓冲区：上限自己变大，下面压太多先不交

先说结论：1992 年（0.98）每条连接的发送和接收内存上限是写死的两个数，8192 和 32767 字节；1997 年前后成了管理员能改的参数，2000 年有了收、发、全机三组数，2004 年起接收这一头自己变大。发送缓冲区自己变大后，一条连接能在本机排队处堆出几兆字节，2012 年（3.6）才加了"下面压得太多先不交"，限额之后改了六七次，每次都是某类网卡吞吐掉了。87380 有理由，8192 这类数没有找到理由。

第三篇 §12 讲的是它们现在的样子：发送队列满了程序睡下，接收缓冲区 0.12 秒里从 131072 字节调到 555249 字节，每条连接压在下面的数据多了就先不交。这一节讲这些规矩是什么时候、被什么事逼着变成这样的，重点是三件：上限怎么从写死变成内核自己调，默认值里那几个看着奇怪的数哪来的，"下面压得太多先不交"的限额为什么改了又改。

![§13 示意图：两个缓冲区的上限和下面压太多先不交的限额，从 1992 年到 7.0 的变化](pics/04-evo-i.svg)

### §13.1 最早的样子

0.98（1992-09-29）是 Linux 第一次带网络代码的版本。这份代码在提交说明里被称为 net-1，作者是 Ross Biro（存档 `I-88-v098-commit-msg.txt` 第 13 到 14 行）。它在头文件里写死了两个数：

> #define SK_WMEM_MAX 8192
> #define SK_RMEM_MAX 32767

意思是：发送内存上限 8192 字节，接收内存上限 32767 字节。

来源：Ross Biro 的 net-1 网络代码，Linux 0.98 的 `net/tcp/sock.h`，1992-09-29，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/tree/net/tcp/sock.h?id=49a5ead6f581d947f74bb0acab00edd2184f84a6。存档 `I-32-v098-sock-h-wmem-max.txt` 第 36 到 37 行。

每条连接记着自己已经占了多少发送内存和接收内存，再要分配时，已占的加上这次要的达到 8192 就不给（存档 `I-33-v098-sock-c-mem-accounting.txt` 第 13 行）。这样做是因为一台机器的内存有限，连接又多（C8·一台机器上很多程序），要有个界限；接收这一头的界限同时也是对方能发多少的界限，要靠窗口告诉对方（C4·对方能收多少只有对方知道）。

8192 和 32767 为什么是这两个数，没有找到理由：0.98 和 0.99 的提交说明里没有，代码里没有注释。

### §13.2 出了什么事

最主要的是两件事。

第一件，一个写死的数对不同的连接都不合适。1998 年 Jeffrey Semke、Jamshid Mahdavi 和 Matthew Mathis（PSC）在 SIGCOMM 上发表的论文里写了这个难处：管理员可以为某一种连接调好，但对带宽时延积更大的连接就不够，对带宽时延积小的连接又浪费内存；小连接比大连接多得多，全机统一调，缓冲区内存的利用率可以差到一个数量级以上（存档 `I-51-semke-autotune-1998.txt` 第 21 到 24 行，PDF 双栏，抽出的文字有残缺，这里是转述）。线路越来越长、越来越快，是这个难处一直在变大的原因。这不是八条里的哪一条，是线路和机器变了。

第二件，发送缓冲区自己变大以后，数据堆在本机的排队里。Jim Gettys 在 2010-12-03 的博客文章里把"一条网络路径上过度的缓冲"叫作 bufferbloat，并且演示了 Linux 本机的发送队列是其中一处（存档 `I-63-gettys-2010-criminal-mastermind.txt` 第 17 行、第 49 行）。2012 年 Eric Dumazet（Google）写"下面压得太多先不交"的提交时，说明里写他测到一个 netperf 连接就在排队里堆了 4 MB（见 §13.3 的 2012 年那一段）。

其余几次改动各有各的起因，放到下面各次里讲。

### §13.3 怎么一步步改成现在这样

#### 1993 到 1998 年：从写死的两个数，到每条连接一份，再到管理员能改（0.99.13k 到 2.1.100pre1）

最早发送和接收的上限是所有连接共用的两个常量。这几年先让每条连接带着自己的上限，程序能用 `setsockopt`（程序改 socket 选项的系统调用）在一个范围里改，再把上限本身做成管理员在运行时能改的参数。这几次改动的作者和理由都没有找到，只看得到结果：

- 1993 年的 0.99.13k（该版日期没有查到）：每条连接有了自己的发送、接收缓冲区字段，初值取上面两个常量（存档 `I-35-v09913k-sock-c-sndbuf-init.txt` 第 22 到 23 行）。程序用 `SO_SNDBUF` 改发送缓冲区时，超过 32767 就按 32767，小于 256 就按 256（存档 `I-36-v09913k-so-sndbuf.txt` 第 12 到 16 行）。
- 1994 年 1.0（1994-03-14）之后的 1.1.0：发送上限从 8192 改成 32767，两个上限一样大（存档 `I-37-v110-skbuff-h-wmem-max.txt` 第 32 到 33 行）。没有提交说明。
- 1.3.10（压缩包日期 1995-07-13）：加了编译选项，打开后两个上限是 65535（存档 `I-38-v1310-skbuff-h-large.txt` 第 28 到 32 行）。
- 2.1.37pre3（2.1.37 的压缩包日期是 1997-05-14，pre3 在它之前）：上限成了运行时可改的变量，初值仍是 32767，这是管理员第一次能不重新编译内核就改它（存档 `I-39-v2137-sock-c-sysctl-vars.txt` 第 11 到 15 行）。
- 2.1.100pre1（2.1.100 的压缩包日期是 1998-05-08，pre1 在它之前）：新连接建立后，缓冲区不到 3 个 MTU 就加大到 3 个 MTU，不超过那个可改的上限（存档 `I-40-v21100-tcp-ipv4-3mtu.txt` 第 33 到 36 行）。

#### 2000 年：收、发、全机三组数一起进来，发送缓冲区开始自己变大（2.4.0-test7pre1）

改之前，所有连接共用一个上限，内核不会自己挑；这一版起，给收、发、全机各设一组"最小、默认、最大"三个数，内核在最小和最大之间按连接的情况自己挑。提交在 2000-08-09，随 2.4.0（2001-01-04）发布。提交说明里只有一行"networking updates - TCP retransmission and ordering logic"，没有署名（存档 `I-89-t7pre1-commit-msg.txt` 第 21 行）；同一次导入里 `tcp_input.c` 的文件头写着改它的人是 davem（存档 `I-41-t7pre1-tcp-input-header.txt` 第 12 行），这只能说明 David S. Miller 改过这个文件，缓冲区这一块的作者没有查到。

三组数就是后来读者在 `/proc/sys/net/ipv4/` 下见到的 `tcp_wmem`（发送缓冲区，每条连接）、`tcp_rmem`（接收缓冲区，每条连接）、`tcp_mem`（所有连接合起来能占多少页）。初值写在 `net/ipv4/tcp.c` 里：`tcp_wmem` 是 4K、16K、128K，`tcp_rmem` 是 4K、87380、87380 的两倍即 174760（存档 `I-10-t7pre1-tcp-defaults.txt` 第 8 到 10 行）。

这些数里，只有 87380 当时写了理由。同一次导入的文档这样说：

> Default: 87380 bytes. This value results in window of 65535 with default setting of tcp_adv_win_scale and tcp_app_win:0 and a bit less for default tcp_app_win.

意思是：默认值 87380 字节，在窗口换算比例的可调项和 `tcp_app_win` 取默认值时，换算出来的窗口是 65535，`tcp_app_win` 取默认值时还要略小一点。

来源：2.4.0-test7pre1 的 `Documentation/networking/ip-sysctl.txt`，随提交 1751896cd，2000-08-09，https://git.kernel.org/pub/scm/linux/kernel/git/history/history.git/tree/Documentation/networking/ip-sysctl.txt?id=1751896cd20cfd03ea9b507deb094f35b74e4c83。存档 `I-13-t7pre1-ip-sysctl-doc.txt` 第 36 到 38 行。

换算比例的默认值是 3/4：2012 年的一次提交说明写道，这个默认值意味着内核期望一个包的数据长度占它实际占内存的 75%（存档 `I-27-commit-adv-win-scale-rmem2.txt` 第 14 行）。87380 的 3/4 是 65535，也就是 16 位的窗口栏能写下的最大值（第二篇讲过窗口栏是 16 位）。所以 87380 是倒着算出来的：先要窗口刚好是 65535，再按 3/4 反推缓冲区。发送缓冲区的默认 16K、最大 128K，接收缓冲区的最小 4K，这些数没有找到理由。文档和代码还有一处对不上：文档写接收最小值默认 8K，代码里是 4K（存档 `I-13-t7pre1-ip-sysctl-doc.txt`、`I-10-t7pre1-tcp-defaults.txt`），没有查是哪一次改的文档。

发送缓冲区自己变大的代码也是这一版进来的：发送缓冲区小于"拥塞窗口和乱序程度加 1 里较大的那个，乘上每个包占的内存，再乘 2"时就加大，但不超过 `tcp_wmem` 的最大值（存档 `I-12-t7pre1-tcp-new-space.txt` 第 19 到 22 行）。程序被叫醒的条件"腾出的空间达到队列里已有数据的一半"也是同一版写下的，到 7.0 没有变（存档 `I-73-t7pre1-tcp-min-write-space.txt` 第 13 到 14 行，`I-74-v70-sk-stream-min-wspace.txt` 第 12 行），"一半"的理由没有找到。

全机这一组数的做法也在这一版：每条连接按页向一个全局计数借内存，连接名下记着借了没用的量，全局记着所有连接借走的总页数（存档 `I-60-t7pre1-tcp-mem-schedule.txt` 第 18 到 21 行）。`tcp_mem` 的三个数开机时按内存大小算，这一版是 64、200、256 各乘 2 的 order 次方（order 是内存大小的档次）；2.4.3.3 的导入里改成 768、1024、1536（存档 `I-83-bk-v2433-tcp-mem-768.txt` 第 15 到 17 行），两次都没有找到理由。2015 年 Dumazet 的一次提交说明才讲了理由（4.2，2015-08-30 发布；提交在 2015-05-15）：让 TCP 用掉物理内存的约 19% 太多了，会掩盖错误，而且有的驱动每个包占一整页，实际花费是账面的两倍，所以砍掉一半，三个数变成物理内存的 4.68%、6.25%、9.37%（存档 `I-84-commit-halve-tcp-mem.txt`；7.0 的算法在 `I-31-v70-tcp-init-mem.txt` 第 13 到 18 行）。

#### 2004 年：接收缓冲区自己变大，先关后开（2.6.7 到 2.6.8）

改之前，接收缓冲区在连接建立时按 MSS 估一个值，之后只在内存紧时调，不管这条连接实际来得多快；这一版起，内核看程序在一个往返时间里实际读走了多少，据此往上调。

思路不是 Linux 发明的。上面 1998 年那篇论文说他们的做法是"动态调整 socket 缓冲区，让每条连接不用手工配置就达到最大速率"，实现在 BSD 的栈上（存档 `I-51-semke-autotune-1998.txt` 第 18 到 23 行）；Mike Fisk 和 Wu-chun Feng（Los Alamos 国家实验室）的论文《Dynamic Right-Sizing in TCP》把调整放在接收方，说他们在 Linux 内核里做了实现（存档 `I-52-fisk-feng-drs-2001.txt` 第 94 到 95 行；这份副本没写年份，常见的说法是 2001 年，没有存档凭据）。Linux 里的代码是 David S. Miller 在 2004-05-27 提交的，提交说明只有一行"按估计出来的发送方窗口加大 socket 的接收缓冲区"，没有提这两篇论文（存档 `I-76-bk-commit-rcvbuf-grow.txt` 第 11 行）。每次数据拷给程序时算一次，量一个往返时间里读走了多少，取它的 2 倍（存档 `I-80-bk-v267-tcp-rcv-space-adjust.txt` 第 8 到 9 行）。

第二天，Miller 加了一个可调项 `tcp_moderate_rcvbuf` 来控制它，提交说明写的是：

> 1) Add sysctl to control rcvbuf moderation, off for now.

意思是：加一个可调项来控制接收缓冲区的调节，暂时关着。

来源：David S. Miller，"[TCP]: More sysctl tweakings for rcvbuf stuff."，2004-05-28，https://git.kernel.org/pub/scm/linux/kernel/git/tglx/history.git/commit/?id=e8259a943068b0f08485e56a04f95b59d07215eb。存档 `I-77-bk-commit-rcvbuf-sysctl-off.txt` 第 13 行。

2004-06-10 的一次修正点名了问题：窗口上限没有跟着缓冲区一起涨，把报出去的窗口卡住了，发现的人是 John Heffner 和 Stephen Hemminger（存档 `I-78-bk-commit-rcvbuf-fixes.txt` 第 13 行）。2004-06-15 的提交把这个开关的默认值改成 1，即默认打开（存档 `I-79-bk-commit-sysctl-defaults.txt` 第 13 行）。

常见的说法是"2.6.7 加入"。查到的是：代码在 2.6.7 里，默认关；默认打开是 2.6.8。这个版本归属是对着内核仓库的版本标签核出来的，没有存页面；有一处要说明：2.6.7 的压缩包日期是 2004-06-16，2.6.8 是 2004-08-14（存档 `Y-07-kernelorg-dir-v26.txt` 第 83、87 行），默认打开的提交日期 2004-06-15 比 2.6.7 的压缩包日期还早一天，两者分不清，以仓库核对的结果为准。`tcp(7)` 手册页写的是"默认开，从 2.4.17/2.6.7 起"（存档 `I-53-man-tcp7.txt` 第 415 行），和仓库对不上。

#### 2006 到 2025 年：自动调的最大值和起步值，一次次往上调（2.6.17 到 6.16）

自动调有了，但它能调到多大，2.4 起是写死的 128K（发送）和 174760（接收）。2006 年起改成按内存算，上限 4 MB，之后又涨了两次：

- 2006-03-25，John Heffner（提交里的邮箱属于 PSC）提交，进了 2.6.17（2006-06-17 发布）。提交说明讲的是规则，没有讲 4 MB 的理由：

> The maximum sndbuf and rcvbuf each will be up to 4 MB, but no more than 1/128 of the memory pressure threshold.

意思是：发送和接收缓冲区的最大值各自最多 4 MB，并且不超过内存压力阈值的 1/128。

来源：John Heffner，"[TCP]: Set default max buffers from memory pool size"，2006-03-25，https://github.com/torvalds/linux/commit/7b4f4b5ebceab67ce440a61081a69f0265e17c2a。存档 `I-26-commit-heffner-max-buffers.txt` 第 15 到 16 行。

4 MB 的理由要到三年后才有。2009-03，Marian Ďurkovič 在 netdev 上报告：所有较新的内核都开了接收自动调，机器内存 1 GB 时接收缓冲区最大值就是 4 MB，局域网里别的主机被挤（存档 `I-57-marc-2009-autotuning-report.txt` 第 17 行，引在 Heffner 的回信里）。Heffner 在 2009-03-11 的回信里讲了这个数的来历：

> It is of course just a number, though not exactly arbitrary -- it's approximately the required value for transcontinental 100 Mbps paths.

意思是：它当然只是个数字，但不是随便定的，大约是跨大陆 100 Mbps 线路需要的值。

来源：John Heffner，netdev 邮件，2009-03-11，https://marc.info/?l=linux-netdev&m=123678567506574&w=2。存档 `I-55-marc-2009-heffner-4mb-cap.txt` 第 31 到 32 行。

- 2012-05-02，Eric Dumazet 提交，进了 3.4（2012-05-20 发布）：接收最大值从 4 MB 改成 6 MB。原因是包的实际占内存变大了：一个满包（数据部分的长度是这条连接商定的上限 MSS）按 1460 字节算，2.6 时代内核估它占 1856 字节，修了记账以后是 2304 字节，同样的窗口需要更多缓冲区（存档 `I-27-commit-adv-win-scale-rmem2.txt` 第 17 到 22 行）。同一次提交里换算比例从 3/4 改成 1/2。提交说明这样讲 6 MB：

> increase tcp_rmem[2] limit from 4MB to 6MB to take into account better truesize tracking and to allow autotuning tcp receive window to reach same value than before.

意思是：把接收最大值从 4 MB 提到 6 MB，是为了算进更准的包占内存，并且让自动调出来的窗口能到和以前同样的值。

来源：Eric Dumazet，"tcp: change tcp_adv_win_scale and tcp_rmem[2]"，2012-05-02，https://github.com/torvalds/linux/commit/b49960a05e32121d29316cfdf653894b88ac9190。存档 `I-27-commit-adv-win-scale-rmem2.txt` 第 41 到 43 行。

- 2018-09-27，Yuchung Cheng（Google）提交，进了 4.20（2018-12-23 发布）：接收缓冲区的默认值从 87380 改成 131072，也就是第三篇里实验起步的那个数。他写的理由是：

> Previously TCP initial receive buffer is ~87KB by default and the initial receive window is ~29KB (20 MSS). This patch changes the two numbers to 128KB and ~64KB (rounding down to the multiples of MSS) respectively.

意思是：以前接收缓冲区默认约 87KB，起始窗口约 29KB（20 个 MSS）；这次改成 128KB 和约 64KB（按 MSS 的整数倍向下取）。

来源：Yuchung Cheng，"tcp: up initial rmem to 128KB and SYN rwin to around 64KB"，2018-09-27，https://github.com/torvalds/linux/commit/a337531b942bd8a03e7052444d7e36972aac2d92。存档 `I-29-commit-rmem-128k.txt` 第 13 到 15 行。

同一份说明还解释了 20 个 MSS 是怎么来的：起始拥塞窗口是 10，接收方要留两倍的空间，免得第一批包乱序到达时被窗口卡住（存档 `I-29-commit-rmem-128k.txt` 第 24 到 28 行），并说"好几个常见的协议栈在 SYN 里也是报 64KB 的窗口"。

- 2025-05-13，Eric Dumazet 提交，进了 6.16（2025-07-27 发布）：接收最大值从 6 MB 提到 32 MB，理由只有一句，"TCP 在广域网上的性能主要被接收方的 `tcp_rmem[2]` 限制"（存档 `I-28-commit-rmem2-32mb.txt` 第 16 行）。7.0 里发送最大值是 4 MB，接收最大值是 32 MB，两个都不超过一个按内存算的值，代码注释把它写成压力阈值的 1/128（存档 `I-30-v70-tcp-init-buffer-defaults.txt` 第 11 到 13 行）。第三篇实验机上接收最大值是 30545152 字节，小于 32 MB，从代码看是这台机器按内存算出来的那个值。

这几次不是八条里的哪一条，是线路变了：线路更长、网卡更快，同一个数就不够用了。

#### 2012 年：下面压得太多先不交（TSQ），每条连接约 128 KB（3.6）

改之前，发送缓冲区自己变大以后，一条连接可以把几兆字节一口气交给本机的排队处（包进网卡前的排队层和网卡自己的队列），包在里面等很久；这一版起，每条连接交下去、还没被取走的数据不能超过一个限额，超了就先不交，下面取走一个再接着交。这就是第三篇说的"下面压得太多先不交"，英文名 TSQ（TCP Small Queues）。

这是 Eric Dumazet 在 2012-07-11 提交的，进了 3.6（2012-09-30 发布）。逼出它的是 bufferbloat 这个问题：Gettys 2010 年指出本机的发送队列是其中一处；2011-11-28 Tom Herbert 的 BQL（每个发送队列限制字节数，3.3，2012-03-18 发布）已经管了网卡队列一层。LWN 的文章把缺口说得很清楚：BQL 只管设备队列这一层，而网络栈里排队的地方还有别的，比如排队规则那一层（Jonathan Corbet，"TCP small queues"，2012-07-17，存档 `I-24-lwn-tcp-small-queues.txt` 第 49 行）。

这些排队处是整台机器共用的，一条连接占满了，别的连接也要排很久（C8·一台机器上很多程序）。提交说明讲目的和测到的结果：

> TSQ goal is to reduce number of TCP packets in xmit queues (qdisc & device queues), to reduce RTT and cwnd bias, part of the bufferbloat problem. [...] I no longer have 4 MBytes backlogged in qdisc by a single netperf session, and both side socket autotuning no longer use 4 Mbytes.

意思是：目的是减少 TCP 包在发送队列（排队规则和设备队列）里的数量，降低往返时间和拥塞窗口的偏差，这是 bufferbloat 问题的一部分；改完以后，一个 netperf 连接不再在排队规则里堆 4 MB，两端的自动调也不再用到 4 MB。

来源：Eric Dumazet，"tcp: TCP Small Queues"，2012-07-11，https://github.com/torvalds/linux/commit/46d3ceabd8d98ed0ad10f20c595ca784e34786c5。存档 `I-01-commit-tsq.txt` 第 15 到 17 行、第 42 到 43 行。

他在同一份说明里给了数：每个大流发送者的缓冲，千兆网上从 50 毫秒降到不足 1 毫秒，百兆网上从 132 毫秒降到不足 8 毫秒（存档 `I-01-commit-tsq.txt` 第 39 到 40 行）。限额是每条连接约 128 KB，由新的可调项 `tcp_limit_output_bytes` 控制，说明里没有讲为什么是 128 KB（同一存档第 20 行、第 53 行）。

下面取走一个包要通知这条连接，通知发生在包的释放函数里，那里不能直接重新发（这时排队规则的锁可能已经被持有），所以交给每个 CPU 一份的后台小任务去发；如果程序正占着这条连接，就先设标志，等程序放手时补发（存档 `I-01-commit-tsq.txt` 第 45 到 51 行）。这个"占着先记下来，放手补做"的做法和 §9.3 讲的 2012 年那一段是同一次提交带进来的。

#### 2013 到 2015 年：限额改成动态，退回去，再翻倍（3.12 到 4.2）

改之前限额是固定的 128 KB，对低速太大、对高速太小；2013 年改成按这条连接的发送速度算，两个月内因为 wifi 和一种网卡吞吐掉了又退回，2015 年虚拟网卡又把默认值翻倍。

2013-08-27，Dumazet 给每条连接加了发送速度的估计（3.12），用来把大包定成约每毫秒发一个（存档 `I-19-commit-tso-autosizing.txt`）。2013-09-27 的提交（3.12-rc4，3.12 在 2013-11-03 发布）用它定限额：新限额是两个包，或者至少 1 到 2 毫秒的量，理由是固定限额对低速太大、对高速太小（存档 `I-02-commit-tsq-dynamic.txt` 第 16 到 17 行、第 23 行）。这份说明还写了计划：以后的补丁可能把 `tcp_limit_output_bytes` 去掉（同一存档第 53 行）。

计划没有实现。2013-11-13 的提交（3.13，2014-01-19 发布）把它退了回来：

> After commit c9eeec26e32e ("tcp: TSQ can use a dynamic limit"), several users reported throughput regressions, notably on mvneta and wifi adapters. [...] 802.11 AMPDU requires a fair amount of queueing to be effective.

意思是：动态限额合入以后，好几个用户报告吞吐倒退，主要是 mvneta 和 wifi 网卡；802.11 的聚合需要排不少数据才有效。

来源：Eric Dumazet，"tcp: tsq: restore minimal amount of queueing"，2013-11-13，https://github.com/torvalds/linux/commit/98e09386c0ef4dfd48af7ba60ff908f0d525cdee。存档 `I-03-commit-tsq-minimal.txt` 第 13 到 15 行、第 17 行。

退回的办法是让 `tcp_limit_output_bytes` 成为动态限额的最小值，默认仍是 131072（存档 `I-03-commit-tsq-minimal.txt` 第 19 到 20 行）。2014-12-07 的提交（3.19，2015-02-08 发布）把公式定成现在的样子：两个包占的内存和约 1 毫秒的量取大，再不超过那个可调项；这次提交说明讲的是大包怎么定大小，限额的改动是顺带的，没有单独的理由（存档 `I-21-patch-refine-tso-autosizing.txt`，`I-90-v319-tcp-write-xmit-tsq.txt`）。

2015-06-03，Wei Liu（Citrix）提交，进了 4.2（2015-08-30 发布）：默认值从 128K 改成 256K，起因是 Xen 的虚拟网卡：

> Xen virtual network driver has higher latency than a physical NIC. Having only 128K as limit for TSQ introduced 30% regression in guest throughput.

意思是：Xen 的虚拟网卡延迟比实体网卡高，TSQ 的限额只有 128K，让客户机的吞吐倒退了 30%。

来源：Wei Liu，"tcp: double default TSQ output bytes limit"，2015-06-03，https://github.com/torvalds/linux/commit/c39c4c6abb89d24454b63798ccbae12b538206a5。存档 `I-04-commit-double-tsq.txt` 第 13 到 15 行。

说明接着写，改成 256K 以后倒退降到 8%，"这给我们争取了时间去想长期的办法"（存档 `I-04-commit-double-tsq.txt` 第 17 到 18 行）。所以 256K 是一个应急的数，不是算出来的。

#### 2018 到 2025 年：限额 1 MB，再 4 MB，一度对有节奏发送的连接不设限（4.15 到 6.16）

改之前限额是固定的 256K，所有连接一样；2018 年对"按发送节奏出包的连接"不再用这个限额，默认值提到 1 MB；2025 年这些连接又重新受限额管，默认值提到 4 MB。这里的"按发送节奏出包"指配合 fq 排队规则（给每条连接各排各的队）的发送。

2017-11-11，Dumazet 先给 wifi 开了口子：他说收到很多报告，TSQ 把 wifi 的聚合弄坏了，因为聚合需要更大的预算，所以让 wifi 驱动能自己放宽每条连接的限额（4.15，2018-01-28 发布；存档 `I-14-commit-drivers-tweak-tsq.txt` 第 13 到 21 行）。2018-11-11 的提交（5.0，2019-03-03 发布）走得更远：

> FQ pacing guarantees that paced packets queued by one flow do not add head-of-line blocking for other flows. [...] After TCP GSO conversion, increasing limit_output_bytes to 1 MB is safe, since this maps to 16 skbs at most in qdisc or device queues.

意思是：fq 的节奏发送保证一条连接排进去的包不会挡住别的连接；TCP 改成按大包发送以后，把限额提到 1 MB 是安全的，因为这最多对应排队规则或设备队列里的 16 个包。

来源：Eric Dumazet，"tcp: tsq: no longer use limit_output_bytes for paced flows"，2018-11-11，https://github.com/torvalds/linux/commit/c73e5807e4f6fc6d373a5db55b45f639f8bb6328。存档 `I-15-commit-tsq-paced-flows.txt` 第 13 到 14 行、第 16 到 17 行。

这次改动测了数：40 Gbit 的网卡，10 次 netperf，改前第一次约 27711，改后第一次约 37434（存档 `I-15-commit-tsq-paced-flows.txt` 第 32 行、第 44 行；说明里没写单位，应是 Mbit/s，这是推断）。

2025-05-13，Dumazet 提交两次，进了 6.16。一次把默认值提到 4 MB，理由只有一句"网卡速度从 2018 年到现在快了 4 倍"（存档 `I-05-commit-tsq-4mb.txt` 第 16 行）。另一次撤回 2018 年那次的一半，让有节奏发送的连接也受这个限额管：

> It allows TCP to queue around 2 ms worth of data per flow, defeating tcp_rcv_rtt_update() accuracy on the receiver, forcing it to increase sk->sk_rcvbuf even if the real RTT is around 100 us.

意思是：它让 TCP 每条连接排约 2 毫秒的数据，使接收方量往返时间不准，逼它把接收缓冲区加大，哪怕真实的往返时间只有 100 微秒左右。

来源：Eric Dumazet，"tcp: always use tcp_limit_output_bytes limitation"，2025-05-13，https://github.com/torvalds/linux/commit/c4221a8cc3a719a3926a330c4fe15e2b15abe662。存档 `I-06-commit-tsq-always-limit.txt` 第 19 到 22 行。

这把发送一头和接收一头连成了一件事：发送方在本机排得多，接收方量到的往返时间就长，它就把接收缓冲区撑大。往返时间只能边传边量（C3·延迟不可预知），本机排队的时间混进去，量出来的数就偏大。

### §13.4 没走的路

- 把接收缓冲区最大值压低。2009 年 Andi Kleen 在 netdev 上给了一个补丁，想把 4 MB 的阈值降低（存档 `I-54-marc-2009-rx-autotuning-harmful.txt` 第 29 到 35 行）。Heffner 的回信见上面 2006 到 2025 年那一段，David Miller 的回答更短：没有至少 4 MB 的接收缓冲区，跨大陆的连接跑不满（存档 `I-56-marc-2009-miller-4mb-needed.txt` 第 22 到 23 行）。上限仍是 4 MB。
- 用接收窗口去挡"发送方把路上的缓冲区填满"。Heffner 在同一场争论里说，检测和应对这种情况是发送方的事，不是接收方的事（存档 `I-57-marc-2009-autotuning-report.txt` 第 32 行）。三年后的 TSQ 就是发送方自己限制。
- 让 TSQ 的限额和 BQL 挂钩。Tom Herbert 在 TSQ 的讨论里提过，LWN 记了这句（存档 `I-24-lwn-tcp-small-queues.txt` 第 62 行），3.6 没有这样做；后来限额改成跟发送速度的估计挂钩，没有跟 BQL 挂钩。
- 把可调项去掉，限额完全动态。3.12 的提交说明计划过，两个月后被 3.13 退回（见上），到今天可调项还在。
- 给 TSQ 加一个"限流失败"的计数。2021-11-28 Menglong Dong 提交了这个计数，说检查一失败吞吐就被限住，很难分清是不是拥塞控制造成的（存档 `I-64-commit-tsq-snmp-added.txt` 第 13 到 14 行）。两天后 Dumazet 撤回，理由是这个计数在正常情况下也会加，哪怕是一条 100 Gbit 的单流（存档 `I-18-commit-revert-tsq-snmp.txt` 第 15 行）。它出现在 5.17-rc1 的合并窗口里，没有进过正式版。

### §13.5 留下的遗憾

- 限额一直在改，每次都是某一类设备吞吐掉了：128K（3.6）、动态（3.12）、退回（3.13）、256K（4.2）、1 MB 加例外（5.0）、4 MB 并取消例外（6.16）。到今天没有一个让所有设备都满意的数。
- "重传队列里只有一个包时不受限额管"这条保护，4.10 加上（存档 `I-67-commit-tsq-shortcut.txt`），后来重传队列改成红黑树时被无意删掉，2023 年一位用户报告百兆网上单流吞吐倒退才发现，提交 f921a4a5bffa 修回（存档 `I-16-commit-tsq-single-skb.txt` 第 11 到 19 行）。
- 在 ksoftirqd（系统忙时处理软中断的内核线程）里被通知到时，会出现很多连接被一个性能差的发送队列"吸引"过去，处理发送完成的 CPU 在软中断里 100% 忙（存档 `I-17-commit-tsq-strange-attractors.txt` 第 21 行），2014 年（3.18）为此加了处理，7.0 里还在（存档 `I-09-v70-tcp-wfree.txt` 第 22 行起）。
- 接收缓冲区的调法 2025 年又反复：一次把增长调快，把更早修过的缓冲区超调带了回来，6.19 加了一个新的可调项，给往返时间不到 1 毫秒的连接限速（存档 `I-71-commit-rcvbuf-low-rtt.txt` 第 13 到 15 行、第 26 行）。
- 8192、32767、16K、128K、"一半"这些数从头到尾没有找到理由。

### §13.6 时间表

| 时间 | 内核版本 | 谁 | 改了什么 | 凭据 |
|---|---|---|---|---|
| 1992-09-29 | 0.98 | Ross Biro（net-1） | 发送 8192、接收 32767 写死，连接记已占内存 | `I-32-v098-sock-h-wmem-max.txt`、`I-88-v098-commit-msg.txt` |
| 1993 年 | 0.99.13k | 没查到 | 每条连接有自己的上限，程序最多改到 32767 | `I-35-v09913k-sock-c-sndbuf-init.txt`、`I-36-v09913k-so-sndbuf.txt` |
| 1997-05-14 以前 | 2.1.37pre3 | 没查到 | 上限成了运行时可改的变量 | `I-39-v2137-sock-c-sysctl-vars.txt` |
| 2000-08-09 | 2.4.0-test7pre1 | 没查到 | 收、发、全机三组数；发送缓冲区自己变大；按页向全局借内存 | `I-10-t7pre1-tcp-defaults.txt`、`I-12-t7pre1-tcp-new-space.txt`、`I-89-t7pre1-commit-msg.txt` |
| 2004-05-27 到 06-15 | 2.6.7、2.6.8 | David S. Miller | 接收缓冲区自己变大，先关后开 | `I-76-bk-commit-rcvbuf-grow.txt`、`I-77-bk-commit-rcvbuf-sysctl-off.txt`、`I-79-bk-commit-sysctl-defaults.txt` |
| 2006-03-25 | 2.6.17 | John Heffner | 最大值按内存算，最多 4 MB | `I-26-commit-heffner-max-buffers.txt` |
| 2012-05-02 | 3.4 | Eric Dumazet | 接收最大值 4 MB 改 6 MB | `I-27-commit-adv-win-scale-rmem2.txt` |
| 2012-07-11 | 3.6 | Eric Dumazet | 下面压得太多先不交，每条连接约 128 KB | `I-01-commit-tsq.txt` |
| 2013-09-27 | 3.12 | Eric Dumazet | 限额改成动态 | `I-02-commit-tsq-dynamic.txt` |
| 2013-11-13 | 3.13 | Eric Dumazet | 动态限额退回，可调项成为最小值 | `I-03-commit-tsq-minimal.txt` |
| 2015-06-03 | 4.2 | Wei Liu（Citrix） | 默认值 128K 改 256K，因为 Xen | `I-04-commit-double-tsq.txt` |
| 2018-09-27 | 4.20 | Yuchung Cheng | 接收默认值 87380 改 131072 | `I-29-commit-rmem-128k.txt` |
| 2018-11-11 | 5.0 | Eric Dumazet | 有节奏发送的连接不受限额管；默认 1 MB | `I-15-commit-tsq-paced-flows.txt` |
| 2025-05-13 | 6.16 | Eric Dumazet | 限额默认 4 MB 且对有节奏发送的连接也生效；接收最大值 32 MB | `I-05-commit-tsq-4mb.txt`、`I-06-commit-tsq-always-limit.txt`、`I-28-commit-rmem2-32mb.txt` |

### §13.7 和硬条件对一下

| 哪次改动 | 当时出了什么事 | 对上哪条硬条件 |
|---|---|---|
| 0.98 两个写死的上限 | 一台机器内存有限、连接很多；接收的上限也是告诉对方能发多少 | C8·一台机器上很多程序；C4·对方能收多少只有对方知道 |
| 2.1.37pre3 上限可改，2.4 三组数 | 一个写死的数对带宽差别很大的连接都不合适 | 不是八条里的哪一条，是线路和机器变了 |
| 2.6.7 到 2.6.8 接收缓冲区自己变大 | 事先不知道这条连接需要多大的接收缓冲区 | C4·对方能收多少只有对方知道；C8·一台机器上很多程序 |
| 2.6.17、3.4、4.20、6.16 的数一次次上调 | 跨大陆的线路、更快的网卡，同一个数不够用 | 不是八条里的哪一条，是线路变了 |
| 3.6 下面压得太多先不交 | 一条连接在本机排队处堆出几兆字节，往返时间被拉长 | C8·一台机器上很多程序（排队处共用）；提交说明里的往返时间偏差牵到 C3·延迟不可预知 |
| 3.12 到 3.13，4.2，5.0 | 动态限额、128K、1 MB 分别让 wifi、一种网卡、Xen 虚拟网卡吞吐倒退或需要例外 | 不是八条里的哪一条，是设备变了 |
| 6.16 有节奏发送的连接也受限额管 | 本机多排的时间让接收方量到的往返时间偏大，接收缓冲区被撑大 | C3·延迟不可预知 |

这个零件要对付的硬条件从第一版到现在没有变：始终是一台机器的内存有限、连接很多（C8·一台机器上很多程序），接收方要把自己还能收多少告诉对方（C4·对方能收多少只有对方知道）。变的是"有限"的算法：从两个写死的数，到管理员能改，到内核按连接的实际情况自己调；以及多出来一条新的约束，发送方不能把本机的排队处占满，免得自己量到的往返时间偏大（C3·延迟不可预知）。

这一节可以带走的做法：先写死一个数，被某类线路或机器撞到了再放开，放开之后再让内核自己调。这一节里出现了两次：0.98 的两个常量先变成可改的变量（2.1.37pre3）、再变成三组数（2.4.0-test7pre1），最后接收缓冲区自己调（2.6.7 到 2.6.8）。另一条是限额跟着当前速度算，但仍留一个管理员能改的上限，被某类设备打回来时靠这个上限退回去：3.12 把限额改成动态，3.13 因为 wifi 和一种网卡吞吐倒退，把可调项恢复成最小值，3.19 的公式里它成了上限。这两条是从这一节的改动里归纳出来的，不是哪个人的主张。

前面几节的机制里，重发、延迟确认、零窗口时的询问都要"到点做一件事"：连接身上的定时器是怎么来的？

## §14 连接身上的那几个定时器

先说结论：BSD 用两个全机共用的节拍扫所有连接，Linux 从 1992 年的 0.98 起就让每条连接自带定时器，只是 1996 到 2015 年间也有过全机扫描。一条连接身上的定时器先从一个长到四个，2000 年收成三个，2018 年起又多了两个精度更细的，7.0 里一条完整的连接身上有五个。默认时长和次数里，保活的两小时、75 秒、9 次、关闭后等 60 秒都没有找到理由，找到理由的是握手重发改成 6 次。

第三篇 §13 讲的是现在的样子：一条连接身上常见六种定时用途，按 7.0 的源码看，重发、询问、超时之前的试探性重发、乱序等待四种用途共用同一个定时器，握到一半的记录和关闭之后留下的小记录各带一个，另外还有发送节奏、确认压缩两个。这一节讲它们是什么时候、被什么事逼着变成这样的。重发定时器的时长怎么算见 §11，延迟确认的时长见 §15。

![§14 示意图：一条连接身上的定时器从 1983 年到现在变了几次](pics/04-evo-j.svg)

### §14.1 最早的样子

先看 BSD。4.2BSD（1983-07，网络部分的源文件头上写的日期是 83/07/29）里，每条连接有 4 个计数器：重发、对方窗口为 0 时的询问、保活、关闭后等两倍报文最大寿命的安静期（后来叫 TIME_WAIT：先关的一头在关完以后留着记录再等一阵）。这 4 个只是计数器，不是内核定时器。驱动它们的是两个全机共用的函数：一个每秒跑 5 次，一个每秒跑 2 次。慢的那个的注释是：

> Tcp protocol timeout routine called every 500 ms.
> Updates the timers in all active tcb's and
> causes finite state machine actions if timers expire.

意思是：这个函数每 500 毫秒调一次，更新所有活动连接的计数器，计数器到零就触发状态机的动作。

来源：4.2BSD 的 `tcp_timer.c`，文件头日期 83/07/29，https://raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/src/sys/netinet/tcp_timer.c 。存档 `J-01-bsd42-tcp-timer-c.txt` 第 53 至 55 行。

快的那个每 0.2 秒跑一次，只管一件事：看每条连接有没有"延迟确认"的标记，有就改成立刻确认并发出去（延迟确认见 §15）。两个函数都是不管有没有事，每次把所有连接走一遍；计数器按每秒 2 次递减，所以重发这类计时的最小单位是半秒。

Linux 一开始就不是这样。0.98（1992-09-29）是网络代码第一次进内核的版本，`net/tcp/` 里的文件头署名 Ross Biro。从代码看，每个连接记录（sock）里带着自己的一项定时器，所有这些项按到点时间排成一条链表，内核只给这条链表的头设一个网络定时器；到点以后，处理函数看连接记录里的"原因"字段，知道这次为什么设的。保活就是这样：处理完以后，如果这条连接开着保活，就把自己的定时器再设一次。这个函数开头的注释是：

> now we will only be called whenever we need to do something, but
> we must be sure to process all of the sockets that need it.

意思是：现在只在有事要做的时候才会被调到，但必须保证把所有需要处理的 socket 都处理到。

来源：Linux 0.98 的 `net/tcp/timer.c`，作者按文件头为 Ross Biro，linux-old 提交 "Linux-0.98 (September 29, 1992)"，https://cdn.kernel.org/pub/linux/kernel/Historic/old-versions/linux-0.98.tar.gz#net/tcp/timer.c 。存档 `J-29-v098-timer-c.txt` 第 30、31 行。

同一版的头文件里已经有两个后来一直在用的数：保活用的时长常数 `TCP_TIMEOUT_LEN` 写成 720000，注释 "should be about 2 hrs."；关闭后等待的 `TCP_TIMEWAIT_LEN` 写成 6000，注释 "about 60 seconds"（`J-28-v098-tcp-h-timeouts.txt` 第 20、21 行）。这些常数的单位代码里没写，从 6000 对"约 60 秒"看是百分之一秒，没有找到作者对单位的说明。

两种做法的差别，从各自的代码能看到的是这几点：BSD 的两个节拍不管有没有事都跑，每次走过全部连接，计时的粒度就是节拍；Linux 的写法是有事才被叫起来，每条连接各管各的。从代码看，没有定时器在走的连接不会被碰到，这是和 BSD 不同的地方。至于 Linux 的作者为什么这样选，有没有讨论过 BSD 的做法，没有找到。

要补一句常见说法不准的地方。常见的说法是"BSD 用全机定时器，Linux 用每条连接各自的定时器"。查到的是：Linux 从 0.98 起确实是每个连接自带定时器，但 1996 年的 2.1.8 起又有过一批全机共用的慢定时器，保活、握手重发、TIME_WAIT 的清理都靠它们扫，直到 2015 年的 4.1 才全部去掉，细节在 §14.3。

### §14.2 出了什么事

这一节的几次改动各有各的起因，主要的是两件，方向正相反。

第一件是内存。关闭后要留着记录等一阵，每条都占着一整个连接记录，繁忙的服务器上太浪费。2.1.99 的预发版（2.1.99pre2，日期没查到）把关闭后留下的记录从完整的连接记录换成一个小结构，代码注释里写的理由是：

> This is a TIME_WAIT bucket.  It works around the memory consumption
> problems of sockets in such a state on heavily loaded servers, but
> without violating the protocol specification.

意思是：这是一个 TIME_WAIT 小桶，用来绕开繁忙服务器上处于这种状态的 socket 占内存太多的问题，同时不违反协议规定。

来源：Linux 2.1.99pre2 的 `include/net/tcp.h`，linux-old 提交 "Import 2.1.99pre2"，https://cdn.kernel.org/pub/linux/kernel/v2.1/#2.1.99pre2/include/net/tcp.h 。存档 `J-54-v2199pre2-tcp-h-twbucket.txt` 第 9 至 11 行。

这个小结构由全机共用的定时器按"死亡队列"（8 个槽）清理（`J-53-v2199pre2-tcp-timer-c.txt`）。内存紧的时候，把这类记录合在一处统一扫，是省内存的做法。

第二件是十几年后反过来：机器有了多个 CPU，连接多到几百万，统一扫的那把锁卡住别的 CPU。2015 年 Eric Dumazet（2012 年起用 Google 邮箱提交）的两次提交讲了这个转折，见 §14.3 的 2015 年一条。这不对应八条硬条件，是机器变了。

### §14.3 怎么一步步改成现在这样

#### 1996 年：一条连接的定时器从一个变成四个，另有全机共用的慢定时器（2.0 到 2.1.8）

改之前所有原因共用一个定时器，靠一个字段记当前在等什么；改成重发、延迟确认、保活各带自己的定时器，再加一个管 TIME_WAIT 和接收超时的，同时多出一个每隔一段时间扫所有连接的全机慢定时器。

2.0（1996-06-09）的连接记录里有四个定时器：保活、重发、延迟确认，外加一个"TIME_WAIT 和接收超时"的，"为什么设"仍然记在一个字段里（`J-59-v20-sock-h-timers.txt`）。2.1.8（1996-11-09）里重发、延迟确认、零窗口询问各用一个独立的定时器，同时有了全机慢定时器：保活不再是每个连接自己管，而是每 75 秒把所有 socket 检查一遍。这些版本的提交没有署名，2.1.8 的 `tcp_timer.c` 文件头署名一串人，具体是谁写的，没有查到。注释里写了这个做法：

> Check all sockets for keepalive timer Called every 75 seconds [...]
> It might be better to maintain a count of sockets that need it using
> setsockopt/tcp_destroy_sk and only set the timer when needed.

意思是：检查所有 socket 的保活定时器，每 75 秒调一次；[……]最好用一个计数记下需要保活的 socket 有多少个，只在需要的时候才设这个定时器。

来源：Linux 2.1.8 的 `net/ipv4/tcp_timer.c`，https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.8.tar.gz#net/ipv4/tcp_timer.c 。存档 `J-33-v218-tcp-timer-c.txt` 第 338、339、343、344 行。

保活的三个数也是这一版第一次出现：探测最多 9 次（注释 "Max of 9 keepalive probes"），75 秒（这时是"全机扫描一遍的周期"，注释 "period of keepalive check"，还不是探测间隔），闲多久才开始（`TCP_KEEPALIVE_TIME`，写成 `180*60*HZ`，注释却是 "two hours"，见 §14.5）。这三个数的理由，没有找到（`J-34-v218-tcp-h.txt` 第 28 至 30 行）。

#### 1999 年：保活改成每条连接自己的定时器，三个数成了管理员能改的可调项（2.3.15pre3 到 2.3.18pre1）

改之前保活靠全机每 75 秒扫一遍；改成每个 socket 在设了保活时自己挂一个定时器，闲多久、探测几次、探测间隔也都成了可调项（管理员能改的内核参数）。

2.3.15pre3（早于 1999-08-25）里保活用上了连接记录自己的定时器，出现了闲多久、探测几次两个可调项；2.3.18pre1（早于 1999-09-10）才出现探测间隔，75 秒从此是"探测间隔"。这几个版本在 linux-old 里每个版本是一次整体导入，没有提交说明和作者，谁改的、为什么改，没有找到。2.1.8 注释里"只在需要时才设定时器"的想法，后来做成的是另一种：每个连接一个，不是全机一个带计数。

#### 2000 年：握手重发和 TIME_WAIT 的全机慢定时器拿掉，一条连接身上是四个（2.3.41pre2）

改之前，握手重发和 TIME_WAIT 清理由全机慢定时器管（TIME_WAIT 在这里指关闭后留下的记录）；改成握手重发由监听记录自己的定时器调到，TIME_WAIT 清理换成一个单独的全机定时器。

2.3.41pre2（文件头 Id 行署名 davem，日期 2000/01/18，早于 2.3.41 的 2000-01-28；提交本身没有署名）里，连接记录初始化的定时器是四个：重发、延迟确认、零窗口询问，外加保活（`J-35-v2341pre2-tcp-timer-c.txt` 第 70 行）。同一版里，"孤儿连接等对方 FIN 的时长"（程序已经关掉 socket、内核还在替它收尾的连接，停在 FIN_WAIT2 里等对方的 FIN）从 3 分钟改成 60 秒，常数注释写了理由：

> It used to be 3min, new value is 60sec,
> to combine FIN-WAIT-2 timeout with
> TIME-WAIT timer.

意思是：以前是 3 分钟，新值是 60 秒，为的是把 FIN-WAIT-2 的超时和 TIME-WAIT 的定时器合在一起。

来源：Linux 2.3.41pre2 的 `include/net/tcp.h`，linux-old 提交 "Import 2.3.41pre2"，https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.41.tar.gz#include/net/tcp.h 。存档 `J-36-v2341pre2-tcp-h-consts.txt` 第 27 至 31 行。

同一个头文件里还第一次出现被动端握手重发 `TCP_SYNACK_RETRIES 5`，主动端 `TCP_SYN_RETRIES` 回到 5，两处注释都是 `~180sec is RFC minumum`。5 次加当时 3 秒的起始值，凑不出 180 秒（见 §14.5）。

#### 2000 年：零窗口询问并入重发定时器，一条连接身上是三个（2.4.0-test7pre1）

改之前零窗口询问有自己的定时器，改成和重发共用一个，用一个字段记当前是哪种用途。

2.4.0-test7pre1（2000-08-09）里，同一个定时器到点时看那个字段，分别走重发或询问的处理（`J-39-v240test7pre1-write-timer.txt` 第 38 至 45 行；文件头 Id 行署名 davem）。Linus Torvalds 的发布说明里对这次改动的全部描述只有一行：`networking updates - TCP retransmission and ordering logic`（`J-71-v240test7pre1-commit-and-header.txt` 第 16 行）。合并的理由没有找到。从代码看，此后一条连接身上是三个：重发和询问合用的、延迟确认的、保活的；7.0 里还是这三个，另外两个是后来加的。这个"一个定时器、一个字段记用途"的做法，0.98 的"原因"字段就是。

#### 2011 到 2023 年：握手重发的间隔和次数改了三次（3.1、3.7、6.5）

改之前握手包的第一次重发等 3 秒，客户端最多重发 5 次；先把起始等待缩短到 1 秒，再把次数加到 6 次，最后让前几次的间隔不再加倍。

2011-06-08 Jerry Chu（Google）的提交把初始等待从 3 秒降到 1 秒，为的是照 RFC 2988bis（后来的 RFC 6298）；进了 3.1（2011-10-24）。副作用是最后一个 SYN 重发包发出的时间缩短了。2012-08-31 Alex Bergmann 的提交把次数从 5 加到 6，进了 3.7（2012-12-10），提交说明写：

> This reduced the time till the last SYN retransmission packet gets sent from 93secs to 31secs. [...]
> RFC1122 is stating that the retransmission should be done for at least 3 minutes, but this seems to be quite high.

意思是：这使得最后一个 SYN 重发包发出的时间从 93 秒缩短到 31 秒。[……]RFC 1122 说重发应该做至少 3 分钟，但这看起来相当长。

来源：Alex Bergmann，`tcp: Increase timeout for SYN segments`，2012-08-31，https://github.com/torvalds/linux/commit/6c9ff979d1921e9fd05d89e1383121c2503759b9 。存档 `J-57-commit-syn-retries-6.txt` 第 15、16、18、19 行。

提交说明接着说，加到 6 次后重发窗口是 63 秒。2023-05-09 David Morley（提交里用 Google 邮箱）的提交让客户端 SYN 的前 N 次间隔不变（N 默认 4），进了 6.5（2023-08-27），理由和默认值的来历是：

> Currently the SYN RTO schedule follows an exponential backoff
> scheme, which can be unnecessarily conservative in cases where
> there are link failures. [...]
> We chose a default value for this sysctl of 4, to follow
> the macOS and IOS backoff scheme of 1,1,1,1,1,2,4,8, ...

意思是：现在 SYN 的重发间隔是指数退避，在链路故障的时候可能保守得没有必要。[……]这个可调项默认取 4，是照着 macOS 和 iOS 的退避方式 1、1、1、1、1、2、4、8……来的。

来源：David Morley，`tcp: make the first N SYN RTO backoffs linear`，2023-05-09，https://github.com/torvalds/linux/commit/ccce324dabfe2143519daf50ed8b1ef1d0c542f7 。存档 `J-73-commit-syn-linear-backoff.txt` 第 13 至 15、19、20 行。

结果就是第三篇 §13 表里的数：客户端最多重发 10 次（4 次间隔固定 1 秒，其余 6 次从 1 秒起每次加倍），服务端 5 次。对上 C1·发包带上指纹、C6·两端只能靠包对齐状态：握手的包也是包，丢了没人通知，只能自己等、自己重发。

#### 2015 年：握手重发和 TIME_WAIT 各自带自己的定时器，全机共用的两个都拿掉（4.1）

改之前，握手重发由监听记录的定时器一次处理这条监听上所有半连接，TIME_WAIT 由一个全机定时器清理；改成每个握到一半的记录一个定时器，每个关闭后留下的小记录一个定时器，多个 CPU 各管各的。

2015-03-19 Eric Dumazet 的提交处理握手重发，进了 4.1（2015-06-21）：

> One of the major issue for TCP is the SYNACK rtx handling, done by inet_csk_reqsk_queue_prune(), fired by the keepalive timer of a TCP_LISTEN socket.
> This function runs for awful long times, with socket lock held, meaning that other cpus needing this lock have to spin for hundred of ms.
> [...]
> This model was OK 15 years ago when memory was very tight.

意思是：TCP 的一个主要问题是握手回复的重发，由 `inet_csk_reqsk_queue_prune()` 做，由监听 socket 的保活定时器触发。这个函数跑很久，一直占着 socket 的锁，别的 CPU 要用这把锁就得空转着等（自旋）几百毫秒。[……]这个做法在 15 年前内存很紧的时候是可以的。

来源：Eric Dumazet，`inet: get rid of central tcp/dccp listener timer`，2015-03-19，https://github.com/torvalds/linux/commit/fa76ce7328b289b6edd476e24eb52fd634261720 。存档 `J-64-commit-no-central-synack-timer.txt` 第 13 至 15、17、18、22 行。

提交说明里的测量：一个监听 socket 上有 400 多万个握到一半的记录，每秒约 20 万个 SYN 的洪水，主机每秒发出约 83 万个 SYN-ACK，是改之前能做到的约 100 倍。

2015-04-12 同一个人的提交处理 TIME_WAIT，也进了 4.1：

> Using a timer wheel for timewait sockets was nice ~15 years ago when memory was expensive and machines had a single processor.
> This does not scale, code is ugly and source of huge latencies (Typically 30 ms have been seen, cpus spinning on death_lock spinlock.)

意思是：用一个定时器轮管 TIME_WAIT 的 socket，15 年前内存贵、机器只有一个处理器的时候很好。现在这样不能扩展，代码难看，还是很大延迟的来源（通常能看到 30 毫秒，CPU 在 `death_lock` 这把自旋锁上空转）。

来源：Eric Dumazet，`tcp/dccp: get rid of central timewait timer`，2015-04-12，https://github.com/torvalds/linux/commit/789f558cfb3680aeb52de137418637f6b04b7d22 。存档 `J-42-commit-tw-no-central-timer.txt` 第 13 至 17 行。

提交说明里还说，每个 TIME_WAIT 小记录多用 64 字节，把清理分到所有 CPU 上；200 个并发的 netperf（网络测速工具）测试，改之前两次是 419594 和 437171，改之后是 810442 和 800992（提交说明没写单位），测试期间 ping 的最大延迟从 25.8 和 33.8 毫秒降到 0.36 毫秒。这不对应八条硬条件，是机器变了：CPU 多了，内存便宜了，这条路和 1998 年反过来了。

#### 2017 到 2018 年：重发定时器多借出用途，另加两个高精度定时器（4.11、4.13、4.18）

改之前一条连接身上的定时器都按内核的时钟滴答（内核每隔固定时间收到一次的时钟中断）计时；改成重发定时器再借出一种用途，另外新加两个高精度定时器（可以设到毫秒以内）。

超时之前的试探性重发（3.10，2013-03-11，Nandita Dukkipati）和乱序等待（4.11，2017-01-12，Yuchung Cheng）在 7.0 里都用重发定时器，靠同一个字段分用途。后者的提交说明写：

> It does not create a new timer but instead repurposes the existing
> RTO timer, because both are meant to retransmit packets.

意思是：它不新建定时器，而是借用现有的重发超时定时器，因为两者的目的都是重发包。

来源：Yuchung Cheng，`tcp: add reordering timer in RACK loss detection`，2017-01-12，https://github.com/torvalds/linux/commit/57dde7f70de34d4251f291c9eac7ad920aaf56b2 。存档 `J-44-commit-rack-reo-timer.txt` 第 17、18 行。

新加的两个：Eric Dumazet 2017-05-16 的提交（进了 4.13，2017-09-03 发布）让 TCP 自己做发送节奏（把包按一个速率匀开发出去；之前交给发送队列的调度器做，提交说明说 BBR 这种拥塞控制算法要用），用高精度定时器；2018-05-10 的提交（进了 4.18，2018-08-12 发布）换成软中断版的高精度定时器。同一个月（2018-05-17）的 SACK 压缩（乱序时，接收方以前每个包回一个 SACK 确认，告诉发送方哪些段已经收到）又加了一个：

> This patch adds a high resolution timer and tp->compressed_ack counter.

意思是：这个补丁加了一个高精度定时器和一个计数器 `tp->compressed_ack`。

来源：Eric Dumazet，`tcp: add SACK compression`，2018-05-17，https://github.com/torvalds/linux/commit/5d9f4262b7ea41ca9981cc790e37cca6e37c789e 。存档 `J-47-commit-sack-compression.txt` 第 22 行。

7.0（2026-04-12）里一条完整的连接身上是五个对象，另外两种各带一个：

| 对象 | 管什么 | 默认时长 | 凭据 |
|---|---|---|---|
| 重发定时器 | 重发、零窗口询问、超时之前的试探性重发、乱序等待；客户端握手包的重发也走它 | 见 §11 | `J-14-v70-inet-connection-sock-h.txt`、`J-17-v70-tcp-timer-c.txt` |
| 延迟确认定时器 | 确认晚一点再回 | 40 到 200 毫秒，见 §15 | `J-15-v70-net-tcp-h-consts.txt` |
| 保活定时器 | 保活；被程序放弃、停在 FIN_WAIT2 的连接等对方的 FIN 也用它 | 闲 7200 秒，每 75 秒一次，9 次 | `J-15-v70-net-tcp-h-consts.txt`、`J-17-v70-tcp-timer-c.txt` |
| 发送节奏定时器（高精度） | 下一个包最早什么时候可以发 | 由发送速率定 | `J-18-v70-linux-tcp-h-hrtimers.txt` |
| 确认压缩定时器（高精度） | 乱序时把 SACK 确认晚一点合着发 | 往返时间的 33%，不超过 1 毫秒 | `J-68-v70-compress-ack-and-pacing.txt` |
| 握到一半的记录各一个 | 服务端 SYN-ACK 的重发 | 1 秒起每次加倍，最多 5 次 | `J-26-v70-inet-csk-reqsk-timer.txt` |
| 关闭后留下的小记录各一个 | TIME_WAIT 的等待 | 固定 60 秒，不是可调项 | `J-25-v70-tcp-minisocks-timewait.txt` |

确认压缩那个"往返时间的 33%"原来是 5%：2025-11-06 Eric Dumazet 的提交把它做成可调项，说明里写"调整一直用的、非常保守的 5%"，进了 6.19（2026-02-08，`J-69-commit-comp-sack-rtt-percent.txt`）。

把这一节里出现过的默认时长和次数放在一起看：

| 数 | 最早在哪一版 | 当时给的理由 |
|---|---|---|
| 保活闲 2 小时 | 0.98 的 `TCP_TIMEOUT_LEN`，注释 "should be about 2 hrs."；之后 0.99.14u 是 5 分钟，1.3.0 是 15 分钟，2.1.8 写成 180 分钟，2.3.6pre1 改回 120 分钟 | 没有找到。同一个数 BSD Tahoe 有（2 小时），RFC 1122（1989-10）写"默认不得少于两小时" |
| 保活每 75 秒、最多 9 次 | 2.1.8；75 秒从 2.3.18pre1 起是探测间隔 | 没有找到。BSD Tahoe（1988）也是 75 秒，次数是 8，没有找到 Linux 的作者说是照搬，也没有找到为什么差 1 |
| 关闭后等 60 秒 | 0.98 的 `TCP_TIMEWAIT_LEN`，注释 "about 60 seconds" | 没有找到。4.2BSD 的报文最大寿命是 30 秒，两倍是 60 秒；RFC 793 把它任意定为 2 分钟 |
| 孤儿连接等 FIN 60 秒 | 1.3.0 是 3 分钟；2.3.41pre2 改成 60 秒 | 有：和 TIME_WAIT 的定时器合在一起 |
| 握手重发，客户端 | 0.98 是 30，0.99.10 是 5，1.3.0 是 10，2.3.41pre2 是 5，3.7 是 6，6.5 起前 4 次间隔不变 | 3.7 和 6.5 有；前几次改动没有找到 |
| 握手重发，服务端 | 2.3.41pre2 起 5 | 只有注释 `~180sec is RFC minumum`，数字对不上 |

### §14.4 没走的路

- 一个定时器带一张到点时刻表。2.1.8 的注释提出过，一直留到 2.3.41pre2，没有照做。没有找到不做的理由；2.4.0-test7pre1 合并的是询问和重发，用一个字段区分，没有引用这条注释。

> Using different timers for retransmit, delayed acks and probes
> We may wish use just one timer maintaining a list of expire jiffies
> to optimize.

意思是：重发、延迟确认和零窗口询问现在分别用不同的定时器；也许可以只用一个定时器，里面维护一串到点时刻来优化。

来源：Linux 2.1.8 的 `net/ipv4/tcp_timer.c`，https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.8.tar.gz#net/ipv4/tcp_timer.c 。存档 `J-33-v218-tcp-timer-c.txt` 第 46 至 48 行。

- 全机保活定时器只在需要时才设。2.1.8 的注释提出（见 §14.3 的 1996 年那一条），后来做的是每个连接一个，没有写为什么选后者。
- 保活探测一次最多发 5 个。2.1.8 的全机扫描里有这条限制，注释写"防止大服务器上突发"，末尾有 `[AC]`，没有注明是谁。全机扫描拿掉以后，这条限制也没有了。
- 照 BSD 那样用全机周期定时器。没有找到 Linux 的作者当时对这条路的讨论；0.98 一开始就是每个连接自带，不是从 BSD 那条路改过来的。

### §14.5 留下的遗憾

- 2.1.8 把保活起点写成 `180*60*HZ`，注释写 "two hours"，180 分钟是三小时。2.3.6pre1 改成 `120*60*HZ`，数字和注释才一致。导入的版本没有提交说明，没有找到谁改的、为什么。
- 握手重发的时长一直不满足 RFC 1122 的"至少 3 分钟"。2.3.41pre2 的注释写 `~180sec is RFC minumum`，但 5 次、起始 3 秒的最后一个重发在第 93 秒（Bergmann 的提交说明里的数）。3.7 加到 6 次后窗口是 63 秒，Bergmann 自己说 3 分钟看起来相当长；6.5 以后客户端最后一个重发在第 67 秒，第 131 秒放弃，仍短于 3 分钟。
- `tcp_tw_recycle`（快速回收 TIME_WAIT 的开关）加了又删。2.3.15pre3 里已经有，2.4.0-test7pre1 的文档说它默认是 1，"没有技术专家的建议或要求不应该改"。2017-03-15 Soheil Hassas Yeganeh 的提交把它删了，进了 4.12（2017-07-02），提交说明写它对 NAT（地址转换）后面的连接本来就坏了，时间戳偏移随机化之后对所有连接都坏了（`J-41-commit-remove-tw-recycle.txt` 第 13 至 23 行；`J-56-v240test7pre1-ipsysctl-recycle.txt`；`J-55-v2315pre3-tcp-input-recycle.txt`）。
- 重发总时长的注释自己对不上。7.0 的头文件里，放弃前的重发次数 15 的注释先写"至少要 90 分钟才超时"，又写"RFC 1122 说上限是 100 秒"，最后写"15 是约 13 到 30 分钟"（`J-15-v70-net-tcp-h-consts.txt` 第 19 至 23 行）；7.0 的文档给出的假想超时是 924.6 秒（`J-51-v70-ip-sysctl-rst.txt` 第 57 行）。没有看到作者对这几个数的解释。

### §14.6 时间表

| 时间 | 内核版本 | 谁 | 改了什么 | 凭据 |
|---|---|---|---|---|
| 1983-07 | 4.2BSD | BSD | 每条连接 4 个计数器；两个全机函数，慢的每秒 2 次，快的每秒 5 次 | `J-01-bsd42-tcp-timer-c.txt`、`J-02-bsd42-tcp-timer-h.txt`、`J-61-bsd42-protosw-h.txt`、`J-62-bsd42-uipc-domain-c.txt` |
| 1988-06-29（文件头日期） | 4.3BSD Tahoe | BSD | 保活 2 小时、探测间隔 75 秒、8 次 | `J-10-bsd43tahoe-tcp-timer-h.txt` |
| 1992-09-29 | 0.98 | Ross Biro（文件头署名） | 每个连接记录带一项定时器；保活时长注释约 2 小时，关闭后等待约 60 秒 | `J-28-v098-tcp-h-timeouts.txt`、`J-29-v098-timer-c.txt` |
| 1996-06-09 到 1996-11-09 | 2.0、2.1.8 | 没查到 | 2.0 四个定时器；2.1.8 重发、延迟确认、询问各一个，另有每 75 秒扫一遍的全机慢定时器 | `J-59-v20-sock-h-timers.txt`、`J-33-v218-tcp-timer-c.txt`、`J-34-v218-tcp-h.txt` |
| 2.1.99 之前 | 2.1.99pre2 | 注释署名 DaveM | TIME_WAIT 改成小结构，由全机慢定时器清理 | `J-53-v2199pre2-tcp-timer-c.txt`、`J-54-v2199pre2-tcp-h-twbucket.txt` |
| 1999-08 到 1999-09 之前 | 2.3.15pre3、2.3.18pre1 | 没查到 | 保活改成每个连接自己的定时器；出现闲多久、探测几次、探测间隔三个可调项 | `J-67-v2315pre3-keepalive-timer.txt`、`J-66-v2318pre1-keepalive-sysctl.txt` |
| 2000-01-28 之前 | 2.3.41pre2 | 文件头署名 davem | 全机慢定时器拿掉；孤儿连接等 FIN 改 60 秒；被动端握手重发 5 次 | `J-35-v2341pre2-tcp-timer-c.txt`、`J-36-v2341pre2-tcp-h-consts.txt`、`J-65-v2341pre1-slow-timer.txt` |
| 2000-08-09 | 2.4.0-test7pre1 | 文件头署名 davem | 零窗口询问并入重发定时器 | `J-39-v240test7pre1-write-timer.txt`、`J-71-v240test7pre1-commit-and-header.txt` |
| 2011-06-08、2012-08-31 | 3.1、3.7 | Jerry Chu、Alex Bergmann | 初始重发 3 秒改 1 秒；客户端握手重发 5 改 6 次 | `J-58-commit-init-rto-1s.txt`、`J-57-commit-syn-retries-6.txt` |
| 2015-03-19、2015-04-12 | 4.1 | Eric Dumazet | 握到一半的记录、TIME_WAIT 小记录各带自己的定时器 | `J-64-commit-no-central-synack-timer.txt`、`J-42-commit-tw-no-central-timer.txt` |
| 2017-01-12 | 4.11 | Yuchung Cheng | 乱序等待借用重发定时器 | `J-44-commit-rack-reo-timer.txt` |
| 2017-05-16、2018-05-10、2018-05-17 | 4.13、4.18 | Eric Dumazet | 发送节奏定时器（先高精度，后软中断版）；确认压缩定时器 | `J-45-commit-internal-pacing.txt`、`J-46-commit-pacing-softirq-hrtimer.txt`、`J-47-commit-sack-compression.txt` |
| 2023-05-09 | 6.5 | David Morley | 客户端 SYN 前 N 次间隔不变，N 默认 4 | `J-73-commit-syn-linear-backoff.txt` |
| 2026-04-12 | 7.0 | — | 一条完整的连接五个对象，另有半连接和 TIME_WAIT 各自带的两种 | `J-14-v70-inet-connection-sock-h.txt`、`J-17-v70-tcp-timer-c.txt`、`J-18-v70-linux-tcp-h-hrtimers.txt` |

### §14.7 和硬条件对一下

| 哪次改动 | 当时出了什么事 | 对上哪条硬条件 |
|---|---|---|
| 0.98 起每个连接自带定时器 | 包丢了没人通知，只能自己等一阵再重发 | C1·发包带上指纹、C3·延迟不可预知 |
| 保活（0.98 起，2.3.15pre3 改成每个连接自己管） | 对方机器没了，没有数据在发的这一头永远不知道 | C7·进程不一定在场 |
| 2.4.0-test7pre1 询问并入重发 | 合并的理由没有找到 | 询问本身对上 C4·对方能收多少只有对方知道；合并这一步对不上哪一条 |
| 3.1、3.7、6.5 握手重发的间隔和次数 | 起始等待改短后总时长缩短；链路故障时指数退避太保守 | C1·发包带上指纹、C6·两端只能靠包对齐状态 |
| 2015 年 4.1 去掉全机定时器 | 一条监听上几百万个半连接，全机扫描占着锁；TIME_WAIT 清理有 30 毫秒级的延迟 | 不是八条里的哪一条，是机器变了 |
| 2017 到 2018 年的高精度定时器 | 拥塞算法要发送节奏；乱序时每个包回一个确认 | C5·路上容量没人报（发送节奏是发送方自己试速率的手段）；确认压缩对不上八条里的哪一条，是网络负载太高 |

这个零件要对付的硬条件从第一版到现在没变：包丢了、对方不在了，没有任何一方会通知，只能自己设个时间等，到点再做。变的是三件事：谁来管这些时间（先是全机的节拍，后来各连接自带，中间又有过全机扫描，2015 年才全部拿掉）；一条连接身上有几个定时器（先后是 1、4、3、5 个）；默认的时长和次数（多数改过，理由很少留下）。

这一节可以带走的做法：一个定时器分时当几种用途，用一个字段记当前是哪种。这一节里出现了三次：0.98 的"原因"字段，2.4.0-test7pre1 并入询问，4.11 的乱序等待借用重发定时器。另一条是"先把某类事情集中到一处统一做，被打爆了再拆给每个对象自己带"：全机扫描在内存紧、机器只有一个 CPU 的时候省事，几百万个半连接和多个 CPU 出现以后，2015 年的两次改动拆成每个对象自带。

定时器里有一个专门管"确认晚一点再回"，为什么要晚回，它和发送方攒小包的做法碰在一起出过什么事？

## §15 小包合并和延迟确认

先说结论：小包合并是 John Nagle 1984 年写进 RFC 896 的，延迟确认在 1982 年的 RFC 813 里就有规则，都不是 Linux 发明的，Linux 0.98（1992 年）里两样都有。两个办法凑在一起，会让连着写两小块再等回音的程序每轮多等几十毫秒。2000 年 Linux 换成 Minshall 的改法，也定下 40 毫秒和 200 毫秒，这两个数的理由到今天没有找到。

第三篇 §14 的分支 f 讲的是它们现在的样子：小包合并只看最近发出去的那个小包确认了没有，延迟确认的时长在 40 到 200 毫秒之间，按对方发数据的间隔估出来。第三篇 §6.8 还实测到，接收方的 506 次确认里 502 次是程序的 read 把数据拷走之后发的。这一节讲这些规矩是什么时候、被什么事逼着变成这样的。

![§15 示意图：小包合并和延迟确认从 1984 年到现在变了几次](pics/04-evo-k.svg)

### §15.1 最早的样子

小包合并这一头，源头是 1984-01-06 的 RFC 896，作者是 John Nagle，当时在 Ford Aerospace。它要解决的问题是：键盘每敲一个字符，TCP 就发一个包，1 字节数据带 40 字节的头，一共 41 字节。RFC 说这在不忙的网络上让人讨厌但能忍，在很忙的网络上会造成拥塞，引起丢包和重发，严重时吞吐低到连接被放弃。在它之前，Tymnet 网络在 1960 年代末用的是限速加定时器：小包先压住 200 到 500 毫秒，指望这期间再来一两个字符。Nagle 的办法不用定时器：

> The solution is to inhibit the sending of new TCP  segments  when new  outgoing  data  arrives  from  the  user  if  any previously transmitted data on the connection remains unacknowledged.   This inhibition  is  to be unconditional; no timers, tests for size of data received, or other conditions are required.

意思是：办法是，只要连接上还有以前发出去、没确认的数据，用户新写进来的数据就先不发。这个限制是无条件的，不要定时器，不看数据多大，也不要别的条件。

来源：John Nagle，RFC 896 Congestion Control in IP/TCP Internetworks，1984-01-06，https://www.rfc-editor.org/rfc/rfc896.txt。存档 `K-01-rfc896-nagle.txt` 第 208 行。

这里的"没确认的数据"指连接上所有已发出、没确认的数据，不分大小。这是 RFC 896 的原版，后面 Minshall 改的就是这一点。

延迟确认这一头，最早的规则说明在 David Clark 1982 年 7 月的 RFC 813（当时在 MIT 计算机科学实验室）。它说每个包都立刻确认是糊涂窗口的成因之一，所以包到了如果没有 push 位、也没有新的窗口信息要带回去，就可以推迟确认。推迟多久，它的附录里这样说：

> The text suggested that when setting a timer to postpone the sending of an acknowledgement, a fixed interval of 200 to 300 milliseconds would work properly in practice. This has not been verified over a wide variety of network delays

意思是：正文建议，设一个定时器来推迟确认时，固定取 200 到 300 毫秒在实践中能用。这个值没有在各种网络延迟下验证过。

来源：David D. Clark，RFC 813 Window and Acknowledgement Strategy in TCP 附录 A，https://www.rfc-editor.org/rfc/rfc813.txt。存档 `K-02-rfc813-window-ack.txt` 第 1116 行。

BSD 里的做法，看 4.3BSD 的代码：收到数据就给连接记上"延迟确认"，一个全局的快定时器每秒跑 5 次，每次把所有记了的连接改成"马上确认"。所以一个包的确认实际要等 0 到 200 毫秒，平均 100 毫秒，Minshall 的草稿里也是这样讲的。4.3BSD 的发送代码里也有小包合并：连接空闲，或者设了关闭合并的标志（`TF_NODELAY`），并且这次能把发送缓冲区里的数据全发完，才发。

延迟确认是谁、什么时候加进 BSD 的，没有找到 Berkeley 当时的文档。能查到的是 Nagle 本人 2015 年的说法，而且他前后两次说的时间不一样：2015-02-14 说是"1985 年前后"，2015-11-21 说"都在 1980 年代初"。后一个帖子里，他讲了 Berkeley 当时为什么要这样做：

> Delayed ACKs are a win only in certain circumstances - mostly character echo for Telnet. (When Berkeley installed delayed ACKs, they were doing a lot of Telnet from terminal concentrators in student terminal rooms to host VAX machines doing the work. For that particular situation, it made sense.)

意思是：延迟确认只在某些情况下划算，主要是 Telnet 的字符回显。（Berkeley 装延迟确认的时候，他们有很多从学生机房终端集中器连到 VAX 主机的 Telnet。对那种情况，这么做有道理。）

来源：John Nagle（HN 用户 Animats，帖子署名 John Nagle），2015-11-21，https://news.ycombinator.com/item?id=10608356。存档 `K-28-hn-10608356.txt` 第 14 行。

这是 Nagle 事后的转述，不是 Berkeley 的原话。字符回显是一问一答：用户敲一个字符，主机马上回显一个字符，确认正好能夹在回显里发出去。

1989 年 10 月的 RFC 1122（R. Braden 编）把两件事都写成了主机要求：延迟确认应该实现，延迟必须小于 0.5 秒，满包流里至少每第二个包确认一次；Nagle 算法应该实现，但必须有办法让应用在单条连接上关掉它。其中满包指装满了的包，数据部分的长度是这条连接商定的上限（MSS）。

再看 Linux。0.98（1992-09-29）是网络代码第一次进内核的版本，tcp.c 开头署名 Ross Biro。套接字创建时默认就是延迟确认。收到数据后，没开延迟确认、攒着没确认的包够 2 个、窗口剩的空间不到两个 MTU、没确认的字节超过 2048、或者收到 FIN，就当场确认，否则挂一个定时器。定时器的时长是头文件里的一个常数：

> #define TCP_ACK_TIME 35 /* time to delay before sending an ack. */

意思是：发确认前要等的时间，35。

来源：Linux 0.98 net/tcp/tcp.h（Ross Biro），linux-old 提交 "Linux-0.98 (September 29, 1992)"，https://cdn.kernel.org/pub/linux/kernel/Historic/linux-0.98.tar.gz#net/tcp/tcp.c。存档 `K-05-v098-delayed-ack-code.txt` 第 27 行。

这个 35 的单位，代码里没写。同一个头文件里 `TCP_TIMEWAIT_LEN` 是 6000，注释写"约 60 秒"，所以这些常数的单位从代码看应该是百分之一秒，35 就是 350 毫秒；没有找到作者对单位的说明。也没有找到这个 35 的来由。

0.99（1992-12-13）里有了小包合并的做法：如果有包在外面没确认，并且这次要发的不到一个满包，就不立刻发，先放进一个半成品包里，后面的写继续往里补；等包都确认了再把半成品发出去。这和 RFC 896 的意思相同，但 0.99 的代码里没有提 Nagle 的名字，也没有找到 Biro 写这段时是不是参考了 RFC 896。

让应用关掉小包合并的开关 `TCP_NODELAY`，0.99.14n 里先出现，但只是空操作；0.99.14t 里才真起作用，注释署名 Alan Cox，写明是"Nagle 的规则"。这两个版本的确切发布日期没查到，只知道在 1993 年 11 月前后。1.3.87（1996-04-12）的延迟确认代码，注释把 RFC 1122 的三条规则抄了进来：延迟不超过半秒、至少每两个满包确认一次、没有窗口更新要发；确认延迟的估计值（`ato`）初始为 333 毫秒，上限半秒。

### §15.2 出了什么事

出的事是两个办法单独看都对，放在一起会互相等。Nagle 本人的说法，能查到的是他 2015 年起在 Hacker News 上用 Animats 这个账号发的帖子，其中 2015 年的两个帖子署名 John Nagle。2015-02-14 他说出他认为的根子：

> The real problem is ACK delays. The 200ms "ACK delay" timer is a bad idea that someone at Berkeley stuck into BSD around 1985 because they didn't really understand the problem. A delayed ACK is a bet that there will be a reply from the application level within 200ms. TCP continues to use delayed ACKs even if it's losing that bet every time.

意思是：真正的问题是确认延迟。200 毫秒的"确认延迟"定时器是 Berkeley 的某个人 1985 年前后塞进 BSD 的，因为他们没真正理解这个问题。延迟确认是赌应用层会在 200 毫秒内回话。就算次次都输，TCP 还是继续用延迟确认。

来源：John Nagle（HN 用户 Animats，帖子署名 John Nagle），2015-02-14，https://news.ycombinator.com/item?id=9048947。存档 `K-29-hn-9048947.txt` 第 15 行。

同一个帖子里他说得更具体：发、回、发、回不会有延迟，批量发不会有延迟，发、发、回会有延迟。这正是第三篇 §14 实验里的用法：客户端连着写两次再等服务端回话。

Greg Minshall（Siara Systems）1999-06-17 的草稿 draft-minshall-nagle-01 从另一头讲了同一件事：程序要发的数据比一个满包多、不到两个。发送方发出第一个包，按 Nagle 的原版，第二个包要等第一个确认；接收方收到第一个包，要等第二个包到，或者等 100 毫秒左右（最多 200 毫秒）。第二个包在确认之前不会到，所以两边互相等，等到接收方的定时器到点。草稿里还指出，请求-应答类的协议因此一次请求可能多等 400 毫秒（请求和应答都被拖时），每秒完成的事务数大幅下降。

延迟确认要等对方有数据可以顺路带，小包合并要等对方确认才肯发下一块，两边都在等对方先动。这和八条硬条件没有直接对应，起因是两个各为省包的办法在一起互相卡住。

### §15.3 怎么一步步改成现在这样

#### 1998 年：连接刚开始要快确认，小包合并的判断集中到一处（2.1.90）

这一版把"这个包现在能不能发"的判断集中到一处，其中包括小包合并的规则，并给"连接刚开始时接收方要尽快确认"定了固定的做法，因为慢启动时发送方等不到确认就发不出数据。2.1.90（1998-03-18）的提交说明里有一句"修延迟确认卡住（Andrea Arcangeli）"，具体改了什么没有写。新的判断里，没关合并、这一块不到半个满包、还有包在外面、不是紧急数据，就不能现在发；注意这里的小包是不到半个满包，不是 RFC 1122 说的"不到满包"。快确认模式把确认延迟设成 10 毫秒。同一版署名 -DaveM 的注释给了理由：好的 TCP 在传数据一开始要做慢启动，发送方一次只能发拥塞窗口允许的那几个没确认的包，我们发出前几个确认之前，他只能把数据排在自己这边（C5·路上容量没人报，要靠发送方自己试，试的节奏由确认带回来）。

#### 1998 年：让程序自己决定什么时候放小包（2.1.127）

在这一版之前，程序只能选默认的合并，或者完全不合并；这一版加了第三个选择：程序打开一个开关（`TCP_CORK`）后，内核一直把不满的帧攒着，程序关掉开关时一起发出去。2.1.127 的发布日期是 1998-11-07。代码注释里写的用法是：用户先写一段头，再用 `sendfile()` 发数据部分，希望发出去的帧是填满的。Linus Torvalds 在发布说明里把它叫"反 Nagle"：

> - various small but important networking fixes from Davem (thanks). One of them is the "anti-nagle" bit to allow programs that know what they are doing to avoid nagling by telling the kernel so. This is mainly things like Web servers and ftp-servers that can use this option together with "sendfile()".

意思是：Davem 的几个小但重要的网络修复。其中一个是"反 Nagle"位，让知道自己在做什么的程序告诉内核不要 Nagle。主要是网页服务器、ftp 服务器这类程序，配合 `sendfile()` 用。

来源：Linus Torvalds，Linux 2.1.127 发布说明（提交说明），https://cdn.kernel.org/pub/linux/kernel/v2.1/linux-2.1.127.tar.gz。存档 `K-09-v21127-tcp-cork.txt` 第 11 行。

说明里的 Davem 是 David Miller。代码当时规定 `TCP_NODELAY` 和 `TCP_CORK` 不能同时用，同时设会返回错误；`tcp(7)` 手册页说，从 2.5.71 起才可以一起用，并且 `TCP_CORK` 压住输出有 200 毫秒的上限。这个 200 毫秒在代码里是哪一行，没有查到。

#### 2000 年：小包合并只看最近的小包，延迟确认开始判断一问一答（2.3.41pre2）

改之前，原版规则会让"比一个满包多、不到两个"的数据卡在 §15.2 说的互相等里；改成只看最近发出去的那个小包确认了没有，同时接收方开始判断这条连接是不是一问一答。2.3.41 在 kernel.org 上的文件日期是 2000-01-28，预发补丁 2.3.41pre2 在它之前。这一版这部分是重写的，提交说明只有 "Import 2.3.41pre2"，没有作者；谁写的，没有找到直接凭据。

原版问"还有没确认的数据吗"，Minshall 的改法问"我最近发出去的那个小包确认了吗"。按这条规则，§15.2 那个例子里第一个包是满包，不算小包，第二个小包就不用等它的确认。代码里的注释是：

> /* Return 0, if packet can be sent now without violation Nagle's rules:
>    1. It is full sized.
>    2. Or it contains FIN or URG.
>    3. Or TCP_NODELAY was set.
>    4. Or TCP_CORK is not set, and all sent packets are ACKed.
>       With Minshall's modification: all sent small packets are ACKed.

意思是：（代码）返回 0 表示这个包现在发出去不违反 Nagle 的规则：1 它是满包；2 或者带 FIN 或 URG；3 或者设了 `TCP_NODELAY`；4 或者没设 `TCP_CORK`，并且发出去的包都确认了。按 Minshall 的改法：发出去的小包都确认了。

来源：Linux 2.3.41pre2 include/net/tcp.h，linux-old 提交 "Import 2.3.41pre2"，https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.41.tar.gz#include/net/tcp.h。存档 `K-23-v2341pre2-delack-nagle-code.txt` 第 115 行。

实现上只多记了最近发出的小包的最后一个字节，和 Minshall 草稿里的 `snd.sml` 同名同义，草稿比这一版早约 7 个月。2.3.41pre2 的注释提到了 "Minshall's modification"，但没有说出处是这份草稿；从时间和名字看是这样，没有找到 Linux 一侧的原话。第三篇 §14 的叫法"最近发出去的那个小包"就是这条规则。

同一版里延迟确认也重写了：每个连接记着还要快速确认几次、是不是一问一答（`pingpong`）、当前的确认延迟估计。收到第一个数据包时进入快确认模式，帮发送方尽快离开慢启动。发数据的一侧如果在上次收到包之后的估计延迟内有回应，就把连接记成一问一答，这样延迟确认才有机会和回应捎带。

#### 2000 年：延迟确认的下限和上限定成 40 毫秒和 200 毫秒（2.3.43pre5 到 2.4.0-test12）

改之前上限是半秒，下限是 2 个调度滴答（时钟每秒 100 次时是 20 毫秒）；改成上限 200 毫秒、下限 40 毫秒，提交说明没有写为什么。这两个数是分两次出现的。上限在 2.3.43pre5 里已经是 200 毫秒（2.3.42 的文件日期是 2000-02-01，2.3.43 是 2000-02-10，改动在这两个日期之间）。下限变成 40 毫秒出现在 2.4.0-test12 的预发补丁里（2.4.0-test11 文件日期 2000-11-20，2.4.0-test12 是 2000-12-12，改动在之间）。所以"40 毫秒"最早出现在 2000 年 11 月底到 12 月，不是更早。

2.3.43pre5 的提交说明只有 "Import 2.3.43pre5"，2.4.0-test12 预发那一包的说明里只有 "David Miller: Sparc and net update"，代码注释里只有"最长/最短延迟确认时间"。没有找到这两个数的理由。2012 年 Ben Greear 提议把它们做成可调项（管理员能改的内核参数）时，补丁里写的默认值就是 40 毫秒和 200 毫秒，也没有给来由。

#### 2000 年：窗口没涨够，确认留给程序 read 之后发（2.3.99pre4-1 到 2.4.0-test7pre1）

改之前，收到数据的包在收包路径上当场判断要不要确认；改成如果这个确认不能把窗口推进得足够远，就不在收包路径上发，留到程序 read 把数据拷走之后再发。2.3.99pre4-1（2.3.99-pre3 文件日期 2000-03-24，2.3.99-pre4 是 2000-04-11，改动在之间）第一次出现这样一段，还包在一个编译开关里：

> /* Avoid to send immediate ACK from input path, if it
> does not advance window far enough. tcp_recvmsg() will do this.

意思是：如果这个确认不能把窗口推进得足够远，就不要在收包路径上马上发确认，由 `tcp_recvmsg()` 去发。

来源：Linux 2.3.99pre4-1 net/ipv4/tcp_input.c `__tcp_ack_snd_check`，linux-old 提交 "Import 2.3.99pre4-1"，https://cdn.kernel.org/pub/linux/kernel/v2.3/linux-2.3.99-pre4.tar.gz#net/ipv4/tcp_input.c。存档 `K-24-v2399pre4-coarse-acks.txt` 第 28 行。

同一版里程序读完数据后补发确认的代码，写了为什么要数 8 个包：

> Linux senders allocate full-sized frame even for one byte
> packets, so that default queue for MTU=8K can hold
> only 8 packets.

意思是：Linux 发送方给一个字节的包也分配整帧，所以 MTU=8K 时默认队列只放得下 8 个包。

来源：Linux 2.3.99pre4-1 net/ipv4/tcp.c `cleanup_rbuf` 注释。存档 `K-24-v2399pre4-coarse-acks.txt` 第 77 行。

注释接着说，除了数包没有别的办法，不数的话会出现 10 到 20 毫秒的空档，对千兆以太网和回环来说几乎等于死锁。这是这一步里查到的唯一一条理由：发送方的队列有限，确认迟迟不来，它就发不出下一批（C4·对方能收多少只有对方知道，C1·发包带上指纹：没确认的数据占着发送方的底稿）。

2.4.0-test7pre1（2.4.0-test6 文件日期 2000-08-10，test7 是 2000-08-24，改动在之间）把编译开关去掉，从此这条规则一直在，7.0 里还在。留到 read 之后发的原因，注释原话只有上面那一句，写的是"窗口没涨够就不在收包路径确认"。第三篇写的"让确认里报的窗口是读走之后的新数"和它对得上，但注释没有直接这样说，这一层是第三篇的解读。作者没有署名，这几个版本的提交说明都只是 "Import …"。

第三篇 §6.8 分开统计过这几种时机：506 次确认里，包到的时候在软中断里当场发的 4 次，程序的 read 把数据拷走之后发的 502 次，程序放开记录那一步发的 0 次。这和这一步的规则对得上：数据来得密、窗口推进得不够时，收包路径不发，留给 read 之后。放开记录那一步发确认是 6.7 加的（见下面 2023 年那一次），实验里没有用上。

#### 2013 年：内核替程序合并每次只写一点的小写（3.14）

2.1.127 的攒包开关要程序自己去开关；每次只写一小块、又不会用开关的程序，每一小块都会变成一个小包。Eric Dumazet 的提交 f54b311142a9（2013-12-05，进 3.14，3.14 发布于 2014-03-30）让内核自己做：发送路径上有了更多缓冲和节奏控制之后，如果这个包比较小、并且至少有一个包还在发送队列或网卡发送队列里，就把这次发送推迟到那个包发完。提交说明里的测量是 4 条流、每次写 128 字节的 netperf：开自动 cork 是 9410.39，关掉是 6624.89（提交说明这几行没有写单位）。这不对应八条硬条件，起因是机器和网卡变了。2018 年给重发队列改成红黑树的改动无意中弄坏了它，Dumazet 在 2018-05-02 的提交 114f39feab36 里修了回来。

#### 2023 年：处理待办队列时，普通确认合成一个再发（6.7）

改之前，软中断把包挂进待办队列（backlog，程序占着连接记录时来的包先放在这里），程序放开记录时一个个处理，处理每个包都可能发一个确认；改成处理待办的过程中遇到该发的普通确认，先记一个"确认被推迟"的标志，等程序放开记录时只发一个。Dumazet 的提交 133c4c0d3717（2023-09-11，进 6.7，6.7 发布于 2024-01-07）的测试是 200Gbit 网卡上的单条 TCP 流：吞吐从 100Gbit 提高到 120Gbit，每秒产生的确认从 240,000 降到 40,000，每秒待办队列放不下丢掉的包从 230 降到 0。这也不对应八条硬条件，起因是网卡变快、一条连接的包太密。

### §15.4 没走的路

- 限速加定时器：Tymnet 在 1960 年代末的做法。Nagle 在 RFC 896 里没有采用，理由是很难定出一个让所有人都满意的时间上限：短到让 10Mbit 以太网响应快，对五秒往返的忙网就太短，压不住拥塞；长到管得住忙网，以太网上的用户又会等得不耐烦。
- 按往返时间自适应的定时器：Nagle 也没用，RFC 896 的说法是这样的机制当然能实现，但没有必要，一条"不等确认就不发"的规则就够了。
- 固定的 200 到 300 毫秒确认延迟：RFC 813 自己说没有验证过，并建议复杂的实现测量这个间隔再决定。Linux 往这个方向走了：1.3.87 起就有按到达间隔估计的确认延迟，7.0 里还在。
- 不让 `TCP_NODELAY` 和 `TCP_CORK` 同时用：2.1.127 里同时设直接返回错误，2.5.71 才放开，代码里的理由是"不能一起用，所以让用户知道"，没有更多说明。
- Ben Greear 2012-06-18 的补丁：把延迟确认的段数、最小和最大值做成可调项和套接字选项。这个补丁没有进主线，7.0 的可调项里没有这些；邮件列表上有没有人回复它，没有查到。延迟确认的上限后来以 6.15 的 `TCP_DELACK_MAX_US` 套接字选项出现，下限到 7.0 仍没有开关。
- 用启发式自动判断该不该延迟确认：2013 年 Cong Wang 按路由开关快确认的提交（3.11）说明里引了 Eric Dumazet 和 David Miller 的意见：确认也可能因为双向通信被延迟，这更多取决于应用的响应时间，TCP 栈不容易估计；Miller 说确认是检测丢包的唯一信息。提交引这两段话，是作为不自动判断、改成让管理员手动设的理由。

2003 年 Andrea Arcangeli 提过一个补丁（2003-03-17）。他在 2.4 上用 tcpdump 看到，下载流里发送方停一下、延迟确认定时器触发一次之后，接收方几乎每个包都回确认，他给了五条解释。Alexey Kuznetsov 2003-03-18 回信，说这五条都不对：

> This is not true, delack timer inflates ato. pingpong=0 is not quickack mode, it means that the session is unidirectional stream, which is correct in your case.

意思是：这不对，延迟确认定时器会把 `ato` 加大。`pingpong=0` 不是 quickack 模式，它的意思是这条连接是单向流，在你的情况里这是对的。

来源：Alexey Kuznetsov，Re: 2.4 delayed acks don't work, fixed，linux-kernel，2003-03-18，https://lkml.rescloud.iu.edu/hypermail/linux/kernel/0303.2/0543.html。存档 `K-40-lkml-2003-kuznetsov-reply.txt` 第 27 行。

Kuznetsov 同一封信里只承认一条可能对：读的时候"窗口放大一倍才补确认"这个启发没有解释，可以放宽。7.0 里这个"两倍"的判断还在，后来有没有放宽，没有查到。David Miller 在同一串里另外回复说，在单向传输的发送端人为加延迟对性能很糟。

### §15.5 留下的遗憾

Nagle 自己的话是第一条。他说两个办法都是 1980 年代初的东西，凑在一起很糟，而他发现延迟确认的时候已经换了工作、离开了网络。2015-11-21 的帖子里他写：

> The real problem is not tinygram prevention. It's ACK delays, and that stupid fixed timer. [...] I did tinygram prevention (the Nagle algorithm) and Berkeley did delayed ACKs, both in the early 1980s. The combination of the two is awful. Unfortunately by the time I found about delayed ACKs, I had changed jobs, was out of networking, and doing a product for Autodesk on non-networked PCs.

意思是：真正的问题不是防小包，而是确认延迟，和那个愚蠢的固定定时器。我做了防小包（Nagle 算法），Berkeley 做了延迟确认，都在 1980 年代初。两个凑在一起很糟。可惜我发现延迟确认的时候，已经换了工作，离开了网络，在给 Autodesk 做不联网的 PC 产品。

来源：John Nagle（HN 用户 Animats），2015-11-21，https://news.ycombinator.com/item?id=10608356。存档 `K-28-hn-10608356.txt` 第 13 行。

2024-05-15 他说的是为什么这件事到今天也难办。这一条帖子用的是 Animats 账号，没有署名；账号是 John Nagle 本人，依据是他 2015 年的署名帖，以及同一页上第三个人写的"HN user Animats is John Nagle"：

> Delayed ACKs and the Nagle algorithm should never be on at the same time. The trouble is, they're controlled at opposite ends of the connection. You can turn off the Nagle algorithm at your end, but you want to turn off delayed ACKs at the other end. That's the practical problem.

意思是：延迟确认和 Nagle 算法不应该同时开。麻烦是它们在连接的两头各管各的。你可以在自己这头关掉 Nagle，但你想关的延迟确认在对方那头。这是实际的难处。

来源：HN 用户 Animats（John Nagle），2024-05-15，https://news.ycombinator.com/item?id=40352656。存档 `K-30-hn-40352656.txt` 第 18 行。

这和第二篇的结论连起来：两台机器没有共用的状态，只能靠包对齐（C6·两端只能靠包对齐状态）；一端的发送规矩和另一端的确认规矩，对方都看不见，也没法商量。

还有这些：

- 关延迟确认的办法 `TCP_QUICKACK`（2.4.4-pre3 加入，补丁文件日期 2001-04-13，David Miller 那一包"network zerocopy"，2.4.4 发布于 2001-04-28）不是永久的。手册页说它只是让连接切换到或离开快确认模式，之后协议自己的处理还会再进出。Nagle 2022-12-30 的帖子也说，文档含糊，看起来得时不时重新打开。
- 一条从 2.6.12-rc2 就有的边界问题：读走恰好一个满包的整数倍时，确认会等 40 毫秒。Neal Cardwell 在 2023-10-01 的提交 4720852ed9af 里修了（进 6.6，6.6 发布于 2023-10-29）。提交说明里指向 2.6.12-rc2，那是 git 历史的起点，意思是至少 2005 年起就有。
- 自动 cork 被无意弄坏过，见 §15.3 的 2013 年那一条。
- 40 毫秒和 200 毫秒没有理由记录。7.0 里下限没有开关可以改；上限在 6.7 起跟着重发超时的下限走（Dumazet 2023-09-20，提交 bbf80d713fe7，提交说明只写了没有东西跟着调整最大延迟确认），6.15 起可以按套接字设（Jason Xing，2025-03-17，提交 9552f90835ef）。
- 5.1（2019-05-05）把"一问一答"的判断从一个来回改成三个来回（Wei Wang，2019-01-25，提交 4a41f453bedf），提交说明的理由是要更确信这是交互式连接。第三篇 §14 实验里连着写两次再等回话，要累计到阈值才算一问一答。

### §15.6 时间表

| 时间 | 内核版本 | 谁 | 改了什么 | 凭据 |
|---|---|---|---|---|
| 1984-01-06 | （RFC） | John Nagle，Ford Aerospace | RFC 896：有没确认的数据时，新来的小块数据不发 | `K-01-rfc896-nagle.txt` |
| 1980 年代初（Nagle 的说法） | （BSD） | Berkeley | 延迟确认；4.3BSD 里是每秒 5 次的全局快定时器 | `K-28-hn-10608356.txt`、`K-34-bsd43-protosw.txt`、`K-32-bsd43-tcp-timer.txt` |
| 1989-10 | （RFC） | R. Braden 编 | RFC 1122：延迟确认必须小于 0.5 秒；应该实现 Nagle 且能关 | `K-03-rfc1122.txt` |
| 1992-09-29 | 0.98 | Ross Biro | 第一份 TCP：默认延迟确认，`TCP_ACK_TIME 35` | `K-05-v098-delayed-ack-code.txt` |
| 1992-12-13 | 0.99 | Ross Biro | 有包没确认时，小块数据先放进 `send_tmp` | `K-06-v099-send-partial.txt`、`K-51-v099-partial-flush.txt` |
| 1993 年 11 月前后 | 0.99.14n、0.99.14t | 没查到（t 的注释署名 Alan Cox） | `TCP_NODELAY` 先是空操作，后来才真起作用 | `K-08-v09914n-nodelay-first.txt`、`K-07-v09914t-nagle-nodelay.txt` |
| 1996-04-12 | 1.3.87 | 没查到 | `tcp_send_delayed_ack`，`ato` 初始 `HZ/3` | `K-15-v1387-delayed-ack.txt` |
| 1998-03-18 | 2.1.90 | 提交说明记 Andrea Arcangeli；注释署名 -DaveM | `tcp_snd_test` 里的 Nagle 判断，`tcp_enter_quickack_mode` | `K-17-v2190-snd-test-quickack.txt` |
| 1998-11-07 | 2.1.127 | David Miller（发布说明记 Davem） | `TCP_CORK` | `K-09-v21127-tcp-cork.txt` |
| 2000-01-28 之前 | 2.3.41pre2 | 没查到 | Minshall 版 Nagle，`quick`、`pingpong` | `K-23-v2341pre2-delack-nagle-code.txt`、`K-49-v2341pre2-quickack-pingpong.txt` |
| 2000-03 到 2000-08 | 2.3.99pre4-1 到 2.4.0-test7pre1 | 没查到 | 窗口没涨够不在收包路径确认，留给 `tcp_recvmsg` | `K-24-v2399pre4-coarse-acks.txt`、`K-25-v240test7pre1-ack-code.txt` |
| 2000-02 和 2000-11 到 12 | 2.3.43pre5；2.4.0-test12 预发补丁 | 没查到（后者同一包署名 David Miller） | `TCP_DELACK_MAX` 改为 `HZ/5`（200 毫秒）；`TCP_DELACK_MIN` 改为 `HZ/25`（40 毫秒） | `K-26-delack-constants-history.txt` |
| 2001-04-13 | 2.4.4-pre3 | David Miller 那一包 | `TCP_QUICKACK` | `K-27-v244pre3-tcp-quickack.txt` |
| 2013-12-05 | 3.14 | Eric Dumazet | 自动 cork | `K-18-commit-autocork-3-14.txt` |
| 2023-09-11 | 6.7 | Eric Dumazet | 处理待办队列时普通确认合成一个 | `K-43-commit-defer-ack-backlog.txt` |

### §15.7 和硬条件对一下

| 哪次改动 | 当时出了什么事 | 对上哪条硬条件 |
|---|---|---|
| 1984 RFC 896 的小包合并 | 一字节数据带 40 字节头，忙网上小包太多造成拥塞和丢包 | C5·路上容量没人报：路是共用的，包太多只会被丢 |
| 0.98 的延迟确认、RFC 813 的规则 | 每个包单独回确认，确认也是包 | C1·发包带上指纹：确认是回给发送方的凭据，每个都要花一个包；C4·对方能收多少只有对方知道：确认里带窗口，可以和窗口更新合并 |
| 2.3.41pre2 的 Minshall 版 | 原版 Nagle 遇到延迟确认，两边互相等 | 对不上八条里的哪一条，是两个各为省包的办法碰在一起 |
| 2.3.99 到 2.4.0-test7 的"确认留给 read" | 读的一侧不补确认，发送方的队列满了会有 10 到 20 毫秒空档 | C4·对方能收多少只有对方知道；C1·发包带上指纹 |
| 3.14 的自动 cork | 程序每次只写一小块，网卡快、发送队列里常有包 | 不是八条里的哪一条，是机器和网卡变了 |
| 6.7 的合并确认 | 100Gbit 网卡上一条流每秒 24 万个确认，待办队列丢包 | 不是八条里的哪一条，是网卡变快、一条连接的包太密 |

这个零件要对付的硬条件从第一版到现在基本没变：发送方不知道路上能放多少（C5·路上容量没人报），接收方的确认和窗口要靠包带回去（C1·发包带上指纹、C4·对方能收多少只有对方知道），省包的办法都是在这两头各自做的。变的是三件事：等多久（先是固定的定时器，后来是按到达间隔估出来的，40 到 200 毫秒的范围在 2000 年定下）；Linux 从 2000 年起把"最近一个小包"和"一问一答"这两个判断放进了连接记录里；从 2013 年起，改动的起因从"协议的两头互相等"换成了"机器和网卡变快了"。

这一节可以带走的做法：两个各自都对的省事办法放在连接的两头，会互相等，而一头只能改自己这一头，这一节里从 Minshall 的改法（发送方这头少等）到快确认模式（接收方这头少等）都是这样改的。另一条是把固定的等待时间换成按观察到的间隔估出来的时间，RFC 813 建议过，1.3.87 起 Linux 就这样做，2000 年定下的 40 到 200 毫秒是估计值的上下界。

两个办法都是在连接这一层把小的攒成大的；网卡那一侧也在合并和拆分包，还要把包分给多个 CPU，那是为了对付什么？

## §16 网卡一侧的合并和拆分，多核怎么分包

先说结论：2002 年以前，内核把每个包一个一个做好交给网卡，网卡最多帮忙算校验和。2002 年的 2.5.33 第一次让网卡把大块数据拆成小包再发，2006 到 2010 年又陆续有了内核自己拆、内核在收的时候合并、按连接把包分给多个 CPU。逼着这样改的是网卡变快，每个包走一遍协议栈的花费不随包的大小变。要把整个 TCP 交给网卡的做法，2005 年起被 Linux 网络部分的维护者明确拒绝。

第三篇 §15 讲的是这一块现在的样子：发的时候让网卡把大的拆成小的，收的时候内核把小包合并成大的，按连接把包分给各个 CPU；实测关掉合并以后，接收方的 TCP 被调用的次数是原来的 8 倍多。这一节讲这三样是什么时候、被什么事逼着变成这样的，以及为什么没有走到"整个 TCP 交给网卡"。

![§16 示意图：网卡一侧的拆、合、分包从 1995 年到现在变了几次](pics/04-evo-l.svg)

### §16.1 最早的样子

这一节查到的最早的样子是 1995 年 7 月的 Linux 1.3.7（压缩包日期 1995-07-06），改动的作者没有查到。那时内核和网卡之间分工很简单：内核把每个包一个一个做好，一个一个交给网卡；收的时候每个包也各自往上走一遍。网卡能帮上忙的只有校验和。校验和是包头里的一个数，接收方用同样的算法重算一遍，对不上就说明包在路上改坏了。

在 1.3.7 里，这个数是 CPU 在把数据从网卡的内存拷进包的容器（sk_buff）时顺手算的：

> Copy from an ethernet device memory space to an sk_buff while checksumming if IP

意思是：这个函数把数据从以太网设备的内存拷到 sk_buff，如果是 IP 包就同时算校验和。

来源：1.3.7 源码 net/ethernet/eth.c，1995-07-06（压缩包日期），https://cdn.kernel.org/pub/linux/kernel/v1.3/linux-1.3.7.tar.gz#net/ethernet/eth.c。存档 `L-83-eth-copy-and-sum-1.3.7.txt` 第 8 行。

同一版里，包的容器已经有一个字段记着校验和是不是驱动给的。1996 年 2 月的 1.3.61（压缩包日期 1996-02-09）把它定成三种取值：没算、设备给了校验和、已确认无误不用再算，TCP 收包时先尝试用设备给的。哪个驱动第一个真的用上"设备给了校验和"，没有查到。

真正让网卡硬件去算发送方向的校验和，相关的标志位在 2.4.0（2001-01-04）的头文件里已经列出：网卡能不能做分散收集（一个包的数据散在内存好几处，网卡自己去取）、能不能只算 IPv4 上 TCP 和 UDP 的校验和、能不能给所有包算校验和。这些标志是谁加的没有查到。在 linux-bk 的历史里，最早打开这些标志的是 3c59x 网卡驱动，提交说明写的是 Andrew Morton 的 3c59x 更新；它对应哪个正式版本，这次没有对上。

到这一步，网卡替内核做的只有校验和一件事。第一次让网卡去拆包是 2002 年的 2.5.33，见 §16.3。在这之前有没有别的让网卡拆包的做法，以及别的操作系统在 2002 年以前怎么做，没有查到。

### §16.2 出了什么事

先后有三件事逼着内核改，三件都是机器变了，不是协议变了。

发的时候。2002 年 9 月 2 日，Intel 的 Scott Feldman 在 linux-kernel 上公布了第一份数字。机器是一台双 P4 的工作站，测试工具是商业软件 Chariot，网卡是 Intel 的 e1000。只发送的测试里，有没有让网卡拆包，吞吐都是 940Mbps，已经跑满线速，不同的是 CPU 占用：

> Tx TCP file send long (Tx only) w/o TSO: 940Mbps, 40% CPU w/ TSO: 940Mbps, 19% CPU [...] The Tx-only test was already at wire speed, so the gains are pure CPU savings.

意思是：只发送的长 TCP 文件传输，没有 TSO 和有 TSO 吞吐都是 940Mbps，CPU 占用从 40% 降到 19%。（TSO 是让网卡拆包的做法，§16.3 第一条讲。）后一句说，只发送的测试本来就已经到线速，所以好处全是省下的 CPU。

来源：Scott Feldman，TCP Segmentation Offloading (TSO)，2002-09-02，https://lkml.iu.edu/hypermail/linux/kernel/0209.0/0265.html。存档 `L-51-feldman-tso-announce-2002.txt` 第 35 到 40 行。

同一封信里收发同时的测试，没有 TSO 是 1500Mbps、CPU 82%，有 TSO 是 1633Mbps、CPU 75%。

收的时候。2009 年 Herbert Xu 在日本 Linux 研讨会上讲接收方向的问题，LWN 的记者 Jonathan Corbet 这样写：

> With packet size capped at 1500 bytes, a 10G network link running at full speed will be transferring over 800,000 packets per second.

意思是：包最大 1500 字节时，10G 链路跑满，每秒要传 80 万个以上的包。

来源：Jonathan Corbet，JLS2009: Generic receive offload，2009-10-27，https://lwn.net/Articles/358910/。存档 `L-63-lwn-gro-guess.txt` 第 49 行。

这一句是 LWN 记者的叙述，是算出来的，不是谁在哪台机器上量的。每个包走一遍协议栈的开销不随包里的字节数变，包的个数就是账。

多核。一块网卡收到的包，协议处理排在一个 CPU 上串行做，CPU 再多也用不上。这件事 Tom Herbert 2009 年的原话在 §16.3 的 2009 到 2010 年那一条里。

这三件都对不上八条硬条件里的哪一条，起因是网卡速度和 CPU 个数变了。

### §16.3 怎么一步步改成现在这样

拆、合、分三样各有"网卡做"和"内核做"两种。先放一个对照，后面按年份展开，缩写在各条里第一次出现时再解释：

| | 网卡做 | 内核做 | 谁先谁后 |
|---|---|---|---|
| 发的时候拆 | 2002 年，2.5.33 | 2006 年，2.6.18 | 网卡先。内核版没有取代它，在没有网卡支持时当后备 |
| 收的时候合 | 2005 年有人提出用 Neterion 网卡的硬件做，没进主线 | 2007 年的库，2.6.24；2008 年换成更严的做法，2.6.29 | 网卡版先提出但没进主线；内核里新做法取代了旧做法 |
| 按连接分给 CPU | 网卡里按连接分队列，微软 2004 年的文档里已有 | 2010 年，2.6.35 | 网卡先。内核版是照网卡的做法用软件再做一遍 |

#### 2002 年：发的时候让网卡把大块数据拆成小包（2.5.33）

改之前，TCP 每次往下交的都是一个不超过满包的包；改成 TCP 一次交下去一大块，由网卡自己拆成满包发出去。满包是装满了的包，数据部分的长度是这条连接商定的上限（MSS）。这个做法叫 TCP 分段卸载（TCP Segmentation Offload，缩写 TSO）。

作者是 Alexey Kuznetsov，从 1995 年起就在改 Linux 的网络代码。2002 年 8 月 28 日他提交了三次：加核心结构、给 e1000 加支持、给 TCP 加支持。三个提交的说明都只有一行标题，没有正文，他为什么这样设计，没有找到他本人的说明。三个提交都在 2.5.33（标签日期 2002-08-31）里，不在 2.5.32（2002-08-26）里。

Feldman 的公告里说，Kuznetsov 让协议栈支持了 TSO，Intel 的 Chris Leech 提供了 e1000 的部分和一个协议栈原型，David Miller 做咨询。同一天 Miller 回信称赞 Intel 的配合：一封邮件就给齐了实现和测试需要的全部信息，换成别的公司像拔牙一样难。Intel 之外的网卡没有立刻跟上：2002 年 9 月 18 日，Miller 提交的 Broadcom tg3 驱动的修正，说明里写着 TSO 仍然关着，因为性能很糟。

#### 2006 年：没有网卡帮忙，内核自己在最后一步才拆（2.6.18）

改之前，只有带 TSO 的网卡才能让协议栈走大块，别的网卡拿到的都是一个个切好的包；改成不管网卡支不支持，协议栈都先走大块，到交给网卡驱动之前的最后一步才切开。这叫通用分段卸载（Generic Segmentation Offload，缩写 GSO）。

作者是 Herbert Xu，2006 年 6 月 20 日发封面信，6 月 22 日提交，进了 2.6.18（2006-09-19）。封面信里讲了出发点：

> Many people have observed that a lot of the savings in TSO come from traversing the networking stack once rather than many times for each super-packet. These savings can be obtained without hardware support.

意思是：很多人发现 TSO 省下的大头来自整个大包只走一遍协议栈，而不是每个小包各走一遍，这部分不需要硬件也能得到。

来源：Herbert Xu，[0/5] GSO: Generic Segmentation Offload，2006-06-20，https://mail-archive.com/netdev@vger.kernel.org/msg14267.html。存档 `L-69-gso-cover-2006.txt` 第 18 到 20 行。

他在同一封信里给的数字是：通过回环设备、MTU 为 1500 时，吞吐提高 17.5%，从 3061.05Mb/s 到 3598.17Mb/s。用的是什么机器，没有查到。

他选在进驱动发送函数之前才拆，信里的理由是：理想做法是每个网卡驱动自己拆，但要改所有驱动，要很久。这一版默认关闭，管理员用 ethtool 打开。内核文档（当前版本）规定得更死：打开任何硬件拆分之前，软件的拆分必须先有，否则包被改道到另一块设备以后可能发不出去。所以 GSO 没有取代 TSO，它在 TSO 下面当后备。

#### 2007 年：收的时候把小包合成大包，先是网卡做，后来内核做（2.6.24）

改之前，收到的每个小包各自走一遍协议栈；改成收的时候先把同一条连接的小包合成一个大包再往上交。这叫大块接收卸载（Large Receive Offload，缩写 LRO）。

最早的提出是 2005 年 OLS 大会上 Neterion 公司的 Leonid Grossman，用的是 Neterion 网卡的硬件特性；LWN 2007 年写道，这个最早的实现没有进主线。2007 年 7 月 11 日，IBM 的 Jan-Bernd Themann 发出通用版本的补丁邀请评审，起因是 IBM 的 eHEA 驱动已经自己做了一份，邮件列表上讨论之后他们同意做通用的。这一版不靠网卡硬件：驱动把收到的包交给内核里的一个库去合。提交的作者日期是 2007-08-08，进了 2.6.24（2008-01-24）。提交说明写的目的是：把收到的 TCP 包合成一个更大的 TCP 包再交给协议栈，提高吞吐。

#### 2008 年：合并的条件收严，用 GRO 取代 LRO（2.6.29）

改之前，LRO 见什么包都合，合完以后没法再切回原来的包，所以转发包的机器（路由器、网桥）不能开它；2008 年 6 月 19 日 Ben Hutchings 的提交就是在转发时强制关掉 LRO（2.6.27）。改成只合包头基本相同的包，合完仍能还原。这叫通用接收卸载（Generic Receive Offload，缩写 GRO）。

作者是 Herbert Xu，封面信 2008 年 12 月 12 日，提交 12 月 15 日，进了 2.6.29（2009-03-23）。封面信里写：

> Just as GSO generalised TSO, GRO does the same thing for LRO. [...] The reason GRO strengthened the conditions for merging is to allow the packets to be refragmented on output. This is what stopped us from allowing LRO to be used on routers and bridges.

意思是：GRO 对 LRO 做的事，和 GSO 对 TSO 做的一样。GRO 把合并的条件收严，是为了让合并后的包在输出时能重新切开；LRO 当初就是因为做不到这点，才不能用在路由器和网桥上。

来源：Herbert Xu，[0/8] net: Generic Receive Offload，2008-12-12，https://lists.openwall.net/netdev/2008/12/12/20。存档 `L-54-gro-cover-letter-2008.txt` 第 25 到 26 行、第 35 到 37 行。

被留着等合并的包放在一个链表里，最多 8 项；每一轮 NAPI 轮询（驱动隔一阵成批取包的办法，见 §8）结束时放出去。Herbert 2009 年的演讲里（LWN 记录）说，不需要专门的等待代码，在轮询时顺手做就行。2009 年 1 月 21 日他把 cxgb3 驱动从 LRO 改成 GRO，提交说明说两者对外的接口兼容，替换很直接。

#### 2009 到 2010 年：内核按连接把收到的包分给各个 CPU（2.6.35）

改之前，一块网卡收到的包，协议处理在一个 CPU 上串行做；改成内核对每个包的包头里的四个数（双方的地址和端口）算一个哈希，按结果把包交给某个 CPU，同一条连接的包总是去同一个 CPU。这叫接收包分流（Receive Packet Steering，缩写 RPS）。

作者是 Google 的 Tom Herbert。第一封信 2009 年 4 月 8 日发出，之后至少改了三版，2010 年 3 月 16 日合入，进了 2.6.35（2010-08-01）。第一封信里这样陈述问题：

> Problem statement: Protocol processing done in the NAPI context for received packets is serialized per device queue and becomes a bottleneck under high packet load. This substantially limits pps that can be achieved on a single queue NIC and provides no scaling with multiple cores.

意思是：收包时在 NAPI 里做的协议处理，在每个设备队列上是串行的，包多的时候成了瓶颈；单队列网卡每秒能处理的包数被限住，多个核也用不上。

来源：Tom Herbert，[PATCH] Software receive packet steering，2009-04-08，https://lists.openwall.net/netdev/2009/04/08/76。存档 `L-64-rps-first-post-2009-04.txt` 第 26 到 29 行。

他的测量是 8 核 Intel 机器、tg3 网卡、700 个 netperf 的一问一答测试（请求和回应各 1 字节）：没有 RPS 每秒 9 万个事务、CPU 34%，有 RPS 每秒 28.5 万个、CPU 70%。合入时提交说明里换了一组：8 核 Intel、e1000e 网卡、500 个实例，从每秒 10.8 万个、CPU 33%，到 31.1 万个、CPU 64%。两组数字的网卡和实例数都不同，不能混着用。

网卡硬件里按连接把包分到不同队列的做法叫 RSS（Receive Side Scaling），比 RPS 早：微软 WinHEC 2004 版文档（2004-04-14，只找到抄件）说它是 NDIS 6.0 的新技术。内核文档（当前版本）说 RPS 在逻辑上是 RSS 的软件实现。Linux 里最早哪个驱动用上 RSS，没有查到。

#### 2010 年：分给应用所在的 CPU，发的时候也按 CPU 选队列（2.6.35、2.6.38）

改之前，RPS 只管把包分匀，不管应用在哪个 CPU 上读；改成把包送到应用正在运行的 CPU（接收流分流，Receive Flow Steering，缩写 RFS），发的时候反过来按发包的 CPU 选发送队列（发送包分流，Transmit Packet Steering，缩写 XPS）。

作者都是 Tom Herbert。RFS 2010 年 4 月 16 日合入，进 2.6.35；XPS 2010 年 11 月 21 日提交，进 2.6.38（2011-03-14）。RFS 先试过最简单的做法：在哈希表里直接记应用上次所在的 CPU，包就送过去。提交说明里写了放弃的理由：

> The convolution of the simple approach is that it would potentially allow OOO packets. If threads are thrashing around CPUs or multiple threads are trying to read from the same sockets, a quickly changing CPU value in the hash table could cause rampant OOO packets-- we consider this a non-starter.

意思是：简单做法的麻烦是可能造成乱序（OOO）。线程在 CPU 之间乱跳，或者多个线程读同一个 socket 的时候，哈希表里的 CPU 值变得很快，会造成大量乱序包，他们认为这行不通。

来源：Tom Herbert，rfs: Receive Flow Steering，提交 fec5e652e58f，2010-04-16，https://github.com/torvalds/linux/commit/fec5e652e58fa6017b2c9e06466cb2a6538de5b4。存档 `L-09-rfs-commit.txt` 第 27 到 31 行。

他们的办法是两张表：一张记应用想去的 CPU，另一张记这条连接现在在哪个 CPU、以及那个 CPU 的队列走到了哪里。只有旧 CPU 队列里这条连接的包都处理完了，才改去新的 CPU。这一条限制对上 C2·到的次序不保证：同一条连接的包分到两个 CPU 上，次序会乱。

数字也是他测的：8 核 Intel、e1000e、500 个 netperf 一问一答，既没有 RFS 也没有 RPS 是每秒 10.4 万个事务、CPU 30%；用最好的 RPS 配置是 29 万、CPU 63%；用 RFS 是 30.3 万、CPU 61%。他在同一份说明里也写了条件：简单的基准测试里不一定看到改进，有时反而退步。XPS 的数字是 16 核 AMD、bnx2x 网卡、16 个队列：没有 XPS 每秒 99.6 万个，有 XPS 123.4 万个，CPU 都是 100%。

#### 2022 到 2023 年：一个大包可以超过 64KB（5.19、6.3）

改之前，拆和合的大包最大 64KB；改成上限可以放开，IPv6 先，IPv4 后，这叫 BIG TCP。起因是网卡又快了一档。LWN 2022 年的文章引了 Jesper Brouer 2015 年的算法：

> At that rate, CPU has all of about 120ns to do whatever is required to handle each packet, which is not a lot of time; a single cache miss can ruin the entire processing-time budget.

意思是：在这个速率（100Gb/s，包最大 1538 字节）下，CPU 处理一个包只有大约 120 纳秒，一次缓存未命中就能把整个时间预算用光。

来源：Jonathan Corbet，Going big with TCP packets，2022-02-14，https://lwn.net/Articles/884104/。存档 `L-62-lwn-bigtcp-2022.txt` 第 49 行。

当初上限定在 64KB，Alexander Duyck 2022 年 5 月 13 日的提交说明说，是因为 IPv4 和普通 IPv6 的长度字段本来就只有 16 位。IPv6 放开靠 1999 年 RFC 2675 的超大包：长度字段写 0，再加一个逐跳头写真正的长度（LWN 的说明）。Eric Dumazet 的系列 2022 年 5 月 16 日合并，进了 5.19（2022-07-31）；IPv4 部分是 Xin Long 2023 年 1 月 28 日提交，进了 6.3（2023-04-23）。

Dumazet 在合并说明里给了测量：两台机器都用 100Gbit 网卡、4K MTU，netperf 一问一答，请求和回应各 80000 字节，各测 10 次。原来的 74KB 上限下每秒事务数在 8115 到 9561 之间；把两台机器的 GRO 和 GSO 上限都设到 185000 以后，在 10877 到 14212 之间。机器型号说明里没有写。

### §16.4 没走的路

把整个 TCP 交给网卡。网卡里自己保存每条连接的记录，自己做重发、窗口和拥塞控制，内核只和它交换数据。这叫 TCP 卸载引擎（TCP Offload Engine，缩写 TOE）。Linux 没有接受它，查到的最晚的凭据是 2017 年的页面快照，之后没有查。最早的一句是 2003 年 7 月 14 日 linux-kernel 上 David griego 的一封回信，里面引了 Jeff Garzik 的话；没有找到 Garzik 的原信：

> I do not forsee there _ever_ being a TOE interface for Linux. [...] no evidence has ever been presented to prove it has advantages where it matters, and it has significant _dis_advantages from the get-go.

意思是：他不认为 Linux 将来会有 TOE 接口。[...] 从来没人拿出证据证明它在要紧的地方有优势，而它一开始就有明显的劣势。

来源：Jeff Garzik（David griego 回信里的引用），Re: Alan Shih: "TCP IP Offloading Interface"，2003-07-14，https://lkml.iu.edu/hypermail/linux/kernel/0307.1/2086.html。存档 `L-21-garzik-toe-2003.txt` 第 41 行、第 44 到 47 行。

2005 年 8 月，Chelsio Communications 的 Scott Bardone 提交了给自家网卡用的 TOE 补丁（LWN 的说法），netdev 上随即有了一场讨论。David Miller 在邮件里多次反对。8 月 12 日他写，有了 TOE，Linux 网络协议栈一半的功能会不受控制地被关掉；8 月 18 日他写：

> I am still very much against TOE going into the Linux networking stack. There are ways to obtain TOE's performance without necessitating stateful support in the cards, everything that's worthwhile can be done with stateless offloads.

意思是：他仍然非常反对 TOE 进入 Linux 网络协议栈。不需要网卡保存连接状态，也能得到 TOE 的性能，一切有价值的事都可以用无状态的卸载做到。

来源：David S. Miller，Re: [PATCH] TCP Offload (TOE) - Chelsio，2005-08-18，https://www.mail-archive.com/netdev@vger.kernel.org/msg01663.html。存档 `L-72-ma-toe-msg01663.txt` 第 48 到 51 行。

这里的"无状态"是网卡里不保存连接的记录，每个包的处理各自独立。本节前面的拆、合、分都是这一类。LWN 2005 年 8 月 22 日的文章对这件事的判断是：网络补丁在 Miller 反对的情况下几乎没有被合入的可能。2006 年 4 月 19 日 Jeff Garzik 在 linux-net 的维基上建了一页，说明 Linux 工程师为什么觉得 TOE 没有多大价值，2017 年的快照上共列了 14 条理由，其中一条是 TOE 的协议栈是闭源固件，出了安全问题 Linux 工程师没有办法修。这页两个版本的措辞有出入：2006 年写 TOE 只会削弱对 RFC 的符合，2017 年写成至多持平、更可能削弱。两个版本之间每一次修改是谁做的，没有查到。

LRO 进了主线，后来又删掉。2009 年起各驱动陆续从 LRO 改成 GRO；2016 年 2 月 15 日 Ben Hutchings 提交删掉这个库（4.6，2016-05-15），从 2.6.24 到 4.6，它在树里前后有八年多。提交说明只有一句理由：

> There are no longer any in-tree drivers that use it.

意思是：内核树里再没有驱动用它了。

来源：Ben Hutchings，ipv4: Remove inet_lro library，提交 7bbf3cae65b6，2016-02-15，https://github.com/torvalds/linux/commit/7bbf3cae65b6e438bf52033b63fdce4a86e89e17。存档 `L-85-inet-lro-removed-2016.txt` 第 13 行。

另外两条没走的路，前面已经讲过：每个驱动自己拆大包（GSO 封面信里因为要改所有驱动放弃，见 2006 年那一条），RFS 里"直接记应用上次所在的 CPU"的简单做法（见 2010 年那一条）。

### §16.5 留下的遗憾

TSO 的大包太突发。2013 年 8 月 27 日，Eric Dumazet 的提交（3.12，2013-11-03）说明里写，多年来很多人抱怨 TSO 突发性强、甚至有 bug，所以按每个连接当前的发送速度来定 TSO 包的大小，大约每毫秒发一个，最小默认 2 个满包，高速连接不受影响。他说低速时用大包的坏处是：

> [...] having big TSO packets makes little sense for low rates, as it tends to create micro bursts on the network, and general consensus is to reduce the buffering amount.

意思是：低速时用大的 TSO 包没有意义，会在网络上造成微突发，而大家的共识是减少缓冲。

来源：Eric Dumazet，tcp: TSO packets automatic sizing，提交 95bd09eb2750，2013-08-27，https://github.com/torvalds/linux/commit/95bd09eb27507691520d39ee1044d6ad831c1168。存档 `L-11-tso-autosize.txt` 第 17 到 21 行。

这条改动离 TSO 第一次进内核已经过了 11 年。

- LRO 弄坏转发、网桥和卫星链路。LWN 记 Herbert Xu 2009 年的说法是，LRO "见什么合什么"，合完包头的差别就丢了；GRO 因此故意做得更严，封面信里承认它合并的包比 LRO 少。
- RPS 给每个包的处理路径加了开销。作者在提交说明里自己写了：服务器负载轻时，这点开销可能把并行的好处抵消，甚至让性能变差；改 CPU 掩码时还可能造成乱序，最好别经常改。
- BIG TCP 默认关着，因为它可能弄坏假设 TCP 头紧跟在 IPv6 头后面的 eBPF 程序（eBPF 是内核里运行的小程序）（Dumazet 在合并说明里写的）。LWN 评审时还提到，一个包最多装的分片数要从 17 提到 45，而许多驱动里写死了分片数的假设；合并说明里写这一块改动被拿出去放到别的系列了，那个系列的结果这次没有查。

### §16.6 时间表

| 时间 | 内核版本 | 谁 | 改了什么 | 凭据 |
|---|---|---|---|---|
| 1995-07 到 1996-02 | 1.3.7、1.3.61 | 没查到 | 拷贝时 CPU 顺手算校验和；出现"设备给了校验和"等三种取值 | `L-45-skbuff-ip-summed-1.3.7.txt`、`L-83-eth-copy-and-sum-1.3.7.txt`、`L-46-skbuff-checksum-1.3.61.txt` |
| 2001-01-04 | 2.4.0 | 没查到 | 设备特性位里有分散收集和硬件算校验和 | `L-43-netdevice-features-2.4.0.txt`、`L-50-3c59x-sg-csum-flags.txt` |
| 2002-08-28 | 2.5.33 | Alexey Kuznetsov；Scott Feldman（Intel）公布数字 | TSO：核心结构、e1000、TCP 三个提交；只发送 CPU 40% 到 19% | `L-01-tso-core-2002.txt`、`L-03-tso-tcp-2002.txt`、`L-51-feldman-tso-announce-2002.txt` |
| 2005-08 | 没进内核 | Chelsio；David Miller 反对 | TOE 补丁被拒 | `L-70-lwn-toe-2005.txt`、`L-71-ma-toe-msg01414.txt`、`L-72-ma-toe-msg01663.txt`、`L-80-ma-toe-info-msg11054.txt`、`L-26-lf-toe-wiki-archive.txt` |
| 2006-06-22 | 2.6.18 | Herbert Xu | GSO：没有硬件支持也在驱动入口前才拆 | `L-05-gso-herbert.txt`、`L-69-gso-cover-2006.txt` |
| 2007-08-08 | 2.6.24 | Jan-Bernd Themann（IBM）；2005 年 Leonid Grossman 先提出硬件版 | 通用 LRO 库 | `L-06-lro-themann.txt`、`L-66-lro-rfc-2007.txt`、`L-67-lwn-lro-2007.txt` |
| 2008-12-15 | 2.6.29 | Herbert Xu | GRO，条件比 LRO 严 | `L-07-gro-herbert.txt`、`L-54-gro-cover-letter-2008.txt` |
| 2010-03-16 | 2.6.35 | Tom Herbert（Google） | RPS | `L-08-rps-commit.txt`、`L-64-rps-first-post-2009-04.txt` |
| 2010-04-16、2010-11-21 | 2.6.35、2.6.38 | Tom Herbert | RFS、XPS | `L-09-rfs-commit.txt`、`L-10-xps-commit.txt` |
| 2013-08-27 | 3.12 | Eric Dumazet | TSO 包按发送速度定大小 | `L-11-tso-autosize.txt` |
| 2016-02-15 | 4.6 | Ben Hutchings | 删掉 LRO 库 | `L-85-inet-lro-removed-2016.txt` |
| 2022-05-16 | 5.19 | Eric Dumazet；Alexander Duyck | BIG TCP（IPv6），上限放开 | `L-37-bigtcp-merge.txt`、`L-12-bigtcp-gso-max.txt`、`L-62-lwn-bigtcp-2022.txt` |
| 2023-01-28 | 6.3 | Xin Long | BIG TCP（IPv4） | `L-87-bigtcp-ipv4.txt` |

### §16.7 和硬条件对一下

| 哪次改动 | 当时出了什么事 | 对上哪条硬条件 |
|---|---|---|
| 2002 年的 TSO | 网卡变快，发送方 CPU 吃紧（40% 到 19%） | 不是八条里的哪一条，是网卡变快了 |
| 2006 年的 GSO | 没有 TSO 的网卡也要少走几遍协议栈 | 不是八条里的哪一条，是机器变了 |
| 2008 年的 GRO | 10G 链路每秒 80 万个小包；合并不能让转发的机器丢掉包头 | 不是八条里的哪一条，是网卡变快了 |
| 2010 年的 RPS 和 RFS | 一块网卡的收包处理排在一个 CPU 上；分开以后同一条连接的包会乱序 | 机器变了（多核）；保序对上 C2·到的次序不保证 |
| 2005 年起拒绝 TOE | 网卡保存连接状态后，协议栈里一半的功能被绕开，出了问题 Linux 工程师修不了 | 不是八条里的哪一条，争的是协议栈放在哪一层 |
| 2022 年的 BIG TCP | 100Gb/s 下每个包只有约 120 纳秒 | 不是八条里的哪一条，是网卡变快了 |

这个零件要对付的几乎都不是八条硬条件，是机器在变：包速从 2002 年测试里的 1Gb/s 上下，到 10G 每秒 80 万个包，再到 100G 每个包 120 纳秒；CPU 从一个变成很多个。和八条沾边的只有一处：每次把包分给多个 CPU，都要先保证同一条连接的包不会乱序（C2·到的次序不保证）。

这一节可以带走的做法：先做一个不依赖硬件的软件版本，硬件版本当加速叠在上面。这一节里出现了两次：GSO 先在软件里把拆的位置挪到驱动入口，内核文档规定硬件拆之前必须先有对应的软件拆；GRO 在 NAPI 轮询时顺手合并，也不需要网卡支持。另一条是要换负责处理的一方时，先等前一方手里的活干完：RFS 在改去新 CPU 之前，要等旧 CPU 的队列里这条连接的包都处理完。

十二个零件各自讲完了，下一节把它们放回同一条时间线上看。

## §17 把十二个零件放回同一条时间线

先说结论：把十二节里要紧的改动排到一条线上，一共 74 次，其中 12 次是各节查到的最早的样子。按年份分成四段，每一段外面出的事不一样，逼出来的改动也不一样。有几个版本一次动了四五个零件，其中 2000 年的两次整包导入最大，而且都没有留下说明。

图就是 §1 那一张。下面四张表是图上的那些点，按年份排；"被什么逼的"一栏和图上点的颜色是一回事。

### §17.1 1992 到 1995：一个人写出骨架，另一个人接着修

这一段有 17 个点，其中 12 个是最早的样子。骨架是 Ross Biro 写的（0.98，1992-09-29），1993 年 6 月换成 Fred van Kempen 的那一版，之后由 Alan Cox 修（§4.1、§4.2）。机器是一个 CPU，所以这一段没有一处改动是为了多个 CPU。

| 年份 | 版本 | 哪一节 | 改了什么 | 被什么逼的 |
|---|---|---|---|---|
| 1992 | 0.98 | §5 接口和两个对象 | 第二个对象 sock | 这一节查到的最早的样子 |
| 1992 | 0.98 | §6 包找连接记录 | 按端口分 64 格 | 这一节查到的最早的样子 |
| 1992 | 0.98 | §7 包的容器 | 已有 sk_buff | 这一节查到的最早的样子 |
| 1992 | 0.98 | §8 三个入口 | 中断里一路处理完 | 这一节查到的最早的样子 |
| 1992 | 0.98 | §9 锁和待办队列 | 占用标记加待办 | 这一节查到的最早的样子 |
| 1992 | 0.99 | §10 握手的两处排队 | 一个计数管两处 | 这一节查到的最早的样子 |
| 1992 | 0.98 | §11 重发 | 定时器到点重发 | 这一节查到的最早的样子 |
| 1992 | 0.98 | §12 拥塞窗口 | 起步 1 个包 | 这一节查到的最早的样子 |
| 1992 | 0.98 | §13 两个缓冲区 | 上限写死 | 这一节查到的最早的样子 |
| 1992 | 0.98 | §14 定时器 | 一条连接一个 | 这一节查到的最早的样子 |
| 1992 | 0.98 | §15 小包合并和延迟确认 | 默认延迟确认 | 这一节查到的最早的样子 |
| 1993 | 0.99.14 | §12 拥塞窗口 | 记住出事的位置 | 硬条件本身或别的原因，见该节 |
| 1994 | 1.0 | §8 三个入口 | 中断里只排队 | 硬条件本身或别的原因，见该节 |
| 1994 | 1.1.20 | §11 重发 | 最短 200 毫秒 | 硬条件本身或别的原因，见该节 |
| 1995 | 1.1.81 | §5 接口和两个对象 | socket 搬进 inode | 硬条件本身或别的原因，见该节 |
| 1995 | 1.3.6 | §7 包的容器 | 数据前后各留一段空 | 硬条件本身或别的原因，见该节 |
| 1995 | 1.3.7 | §16 网卡一侧和多核 | 只有算校验和可以交给网卡 | 这一节查到的最早的样子 |

这一段的改动几乎都查不到作者和理由（§2.2）。留下理由的只有写在源码注释和文件头里的几句：队列上限 100 放不下多播视频的包（§8），重发最短等 0.2 秒是因为 BSD 的延迟确认（§11），backlog 存在一个字节里所以要截断（§10），连续的缓冲让很多操作更快（§7）。

### §17.2 1996 到 2000：多个 CPU，和第一次被攻击

这一段有 19 个点，是四段里最密的五年。外面出了两件事：1996 年 9 月 Panix 被握手包灌满（§10.2），1999 年四个 CPU 的对比测试里 Linux 输给 NT（§8.2）。写代码的人也从一个变成几个（§4.3）。

| 年份 | 版本 | 哪一节 | 改了什么 | 被什么逼的 |
|---|---|---|---|---|
| 1996 | 1.3.87 | §11 重发 | 对方连着确认同一个序号就重发 | 硬条件本身或别的原因，见该节 |
| 1996 | 2.1.8 | §12 拥塞窗口 | Vegas 默认打开，九天后的版本里又关上 | 删掉 |
| 1996 | 2.0 | §14 定时器 | 一条连接的定时器从一个变成四个 | 硬条件本身或别的原因，见该节 |
| 1997 | 2.1.28 | §6 包找连接记录 | 按四个数算格子 | 硬条件本身或别的原因，见该节 |
| 1997 | 2.1.44 | §10 握手的两处排队 | cookie 进主线 | 攻击或事故 |
| 1997 | 2.1.37 | §13 两个缓冲区 | 上限成了管理员能改的参数 | 网卡或线路变了 |
| 1998 | 2.1.91 | §7 包的容器 | 容器和数据分开分配 | 硬条件本身或别的原因，见该节 |
| 1998 | 2.1.93 | §10 握手的两处排队 | 握到一半的有了自己的上限 | 攻击或事故 |
| 1998 | 2.1.91 | §11 重发 | 用上对方报的"还收到了哪几段" | 硬条件本身或别的原因，见该节 |
| 1998 | 2.1.127 | §15 小包合并和延迟确认 | 程序可以自己决定什么时候放小包 | 硬条件本身或别的原因，见该节 |
| 1999 | 2.3.15 | §6 包找连接记录 | 每格一把锁 | 多个 CPU |
| 1999 | 2.3.4 | §9 锁和待办队列 | 一把小锁加一个占用标记 | 多个 CPU |
| 1999 | 2.3.15 | §14 定时器 | 保活改成每条连接自己的定时器 | 硬条件本身或别的原因，见该节 |
| 2000 | 2.3.43 | §8 三个入口 | 每个 CPU 一份队列和软中断 | 多个 CPU |
| 2000 | 2.3.41 | §9 锁和待办队列 | 加 prequeue（包留给睡着等数据的程序自己处理） | 硬条件本身或别的原因，见该节 |
| 2000 | 2.4.0 | §13 两个缓冲区 | 收、发、全机各有一组三个数 | 网卡或线路变了 |
| 2000 | 2.4.0 | §14 定时器 | 四个定时器收成三个 | 硬条件本身或别的原因，见该节 |
| 2000 | 2.3.41 | §15 小包合并和延迟确认 | 小包合并只看最近发出的那个小包 | 硬条件本身或别的原因，见该节 |
| 2000 | 2.4.0 | §15 小包合并和延迟确认 | 延迟确认定成 40 到 200 毫秒 | 硬条件本身或别的原因，见该节 |

为多个 CPU 做的三处改动集中在 1999 到 2000 年：连接记录的保护换成一把小锁加一个占用标记（§9），连接表每格一把锁（§6），收包的下半部改成每个 CPU 一份的软中断（§8）。三处都是把"全机只有一个"改成"每个对象一个"或"每个 CPU 一个"。

### §17.3 2001 到 2009：网卡到了千兆，线路又长又快

这一段有 15 个点。外面变的是硬件：千兆网卡让"每个包一次中断、每个包走一遍协议栈"撑不住（§8、§16），跨洋的高速线路让"每个往返加一个包"涨不满（§12），写死的缓冲区上限对这样的线路太小（§13）。2005 年 4 月内核开始用 Git，这以后的改动都查得到作者和说明。

| 年份 | 版本 | 哪一节 | 改了什么 | 被什么逼的 |
|---|---|---|---|---|
| 2001 | 2.4.4 | §7 包的容器 | 数据可以由内存页拼成 | 网卡或线路变了 |
| 2001 | 2.4.7 | §8 三个入口 | 软中断没跑完的交给内核线程 | 硬条件本身或别的原因，见该节 |
| 2002 | 2.5.4 | §5 接口和两个对象 | 协议专属的部分从连接记录里拆出去 | 硬条件本身或别的原因，见该节 |
| 2002 | 2.5.7 | §8 三个入口 | 包多时关掉网卡中断，改成轮询（NAPI） | 网卡或线路变了 |
| 2002 | 2.5.33 | §16 网卡一侧和多核 | 网卡帮忙拆包（TSO） | 网卡或线路变了 |
| 2004 | 2.6.8 | §7 包的容器 | 容器缩到 256 字节（64 位机器） | 硬条件本身或别的原因，见该节 |
| 2004 | 2.6.8 | §12 拥塞窗口 | BIC 成默认 | 网卡或线路变了 |
| 2004 | 2.6.8 | §13 两个缓冲区 | 接收上限自己变大 | 网卡或线路变了 |
| 2005 | 2.6.14 | §5 接口和两个对象 | 连接记录改成一层套一层 | 硬条件本身或别的原因，见该节 |
| 2005 | 2.6.14 | §7 包的容器 | 两个容器一次分配 | 硬条件本身或别的原因，见该节 |
| 2006 | 2.6.19 | §12 拥塞窗口 | CUBIC 成默认 | 硬条件本身或别的原因，见该节 |
| 2006 | 2.6.18 | §16 网卡一侧和多核 | 没有网卡帮忙，内核也到最后一步才拆（GSO） | 网卡或线路变了 |
| 2007 | 2.6.22 | §6 包找连接记录 | 算格子的办法加开机随机数 | 攻击或事故 |
| 2008 | 2.6.29 | §6 包找连接记录 | 查表的时候不加锁 | 多个 CPU |
| 2008 | 2.6.29 | §16 网卡一侧和多核 | 收的时候合并小包（GRO） | 网卡或线路变了 |

这一段还有两处是整理结构，不是外面逼的：连接记录按层拆开、一层套一层，起因是要加 DCCP 这个新协议（§5）；拥塞算法做成可以替换的接口，起因是算法多了、每加一个都要改核心代码（§12）。

### §17.4 2010 到今天：几十个核，万兆以上的网卡

这一段有 23 个点。2010 年起有一批邮箱是 Google 的人开始提交 TCP 的改动（§4.5，只按邮箱域名判断），下表里 2010 年以后的点多数出自他们；这一段的提交说明里常带着测量数字。

| 年份 | 版本 | 哪一节 | 改了什么 | 被什么逼的 |
|---|---|---|---|---|
| 2010 | 2.6.34 | §9 锁和待办队列 | 待办队列有了上限 | 攻击或事故 |
| 2010 | 2.6.35 | §16 网卡一侧和多核 | 按连接把包分给各个 CPU（RPS） | 多个 CPU |
| 2011 | 2.6.39 | §12 拥塞窗口 | 起步 10 个包 | 硬条件本身或别的原因，见该节 |
| 2012 | 3.6 | §6 包找连接记录 | 提前查表 | 硬条件本身或别的原因，见该节 |
| 2012 | 3.6 | §9 锁和待办队列 | 占着时到点的定时器和确认，放手时补做 | 硬条件本身或别的原因，见该节 |
| 2012 | 3.6 | §13 两个缓冲区 | 下面压太多先不交 | 硬条件本身或别的原因，见该节 |
| 2013 | 3.10 | §11 重发 | 定时器到点之前先试探着发一个 | 硬条件本身或别的原因，见该节 |
| 2013 | 3.14 | §15 小包合并和延迟确认 | 内核替每次只写一小块的程序合并 | 网卡或线路变了 |
| 2015 | 4.3 | §5 接口和两个对象 | 32 位 x86 有了直接的 socket 系统调用 | 硬条件本身或别的原因，见该节 |
| 2015 | 4.4 | §10 握手的两处排队 | 握到一半的记录放进全机的表 | 多个 CPU |
| 2015 | 4.4 | §11 重发 | 按时间判断丢包 | 硬条件本身或别的原因，见该节 |
| 2015 | 4.1 | §14 定时器 | 全机共用的定时器都拿掉 | 多个 CPU |
| 2016 | 4.9 | §12 拥塞窗口 | BBR | 网卡或线路变了 |
| 2016 | 4.6 | §16 网卡一侧和多核 | 删掉旧的合并做法（LRO 库） | 删掉 |
| 2017 | 4.16 | §6 包找连接记录 | 监听表改按地址加端口分格 | 硬条件本身或别的原因，见该节 |
| 2017 | 4.14 | §9 锁和待办队列 | 删 prequeue | 删掉 |
| 2017 | 4.15 | §11 重发 | 删 FACK | 删掉 |
| 2018 | 4.18 | §14 定时器 | 加两个高精度定时器 | 网卡或线路变了 |
| 2022 | 5.19 | §16 网卡一侧和多核 | 一个包可以超过 64 KB | 网卡或线路变了 |
| 2023 | 6.7 | §9 锁和待办队列 | 确认推迟到程序放开记录时发 | 网卡或线路变了 |
| 2023 | 6.7 | §15 小包合并和延迟确认 | 程序读完再发的确认合成一个 | 网卡或线路变了 |
| 2025 | 6.13 | §10 握手的两处排队 | 握到一半的上限变成 backlog 加 1 | 硬条件本身或别的原因，见该节 |
| 2025 | 6.16 | §13 两个缓冲区 | "先不交"的限额加到 4 MB | 网卡或线路变了 |

这一段有三个特点。第一，多个 CPU 逼出来的改动换了对象：1999 年是给共用的东西加锁，这一段是把共用的东西拆掉，握到一半的记录不再挂在监听记录下面，各自带定时器（§10、§14）。第二，删东西集中在 2016 到 2017 年：旧的合并做法、prequeue、FACK，还有时间表里的 `tcp_tw_recycle`（§18.1）。第三，判断的依据从"数个数"换成"看时间"：丢包看发送时间的先后（§11），限额按发送速度算（§13），拥塞算法量带宽和往返时间（§12）。

### §17.5 一个版本里动了好几个零件的几次

十二节分开讲的时候看不出来，放在一起才看得到：有些改动是同一个版本、甚至同一次导入里一起进来的。

| 版本 | 时间 | 动了哪几节 | 留下的说明 |
|---|---|---|---|
| 2.1.8 | 1996-11-09 | §11 对方连着确认同一个序号就重发（写法定型）；§12 Vegas 默认打开；§14 一个定时器变成四个，多出全机慢定时器 | 整版导入，没有说明 |
| 2.3.15pre3 | 1999 年 8 月 | §5 fd 的接线收进一个函数；§6 每格一把读写锁，一级缓存删掉；§14 保活改成每条连接自己的定时器 | 整包导入，没有署名 |
| 2.3.41pre2 | 2000 年 1 月 | §9 加 prequeue，处理待办时放开小锁；§10 握到一半的记录放进哈希表，默认上限 256；§11 等待时间的上下限有了名字；§14 握手重发和 TIME_WAIT 不再由全机慢定时器管；§15 小包合并换成只看最近的小包 | 没有提交说明；§9 那段注释署名 --ANK，§14 的文件头署名 davem |
| 2.4.0-test7pre1 | 2000-08-09 | §11 重发的判断整套重写成五个状态；§13 收、发、全机三组数，发送缓冲区开始自己变大；§14 询问并入重发定时器；§15 确认留给 read 之后发 | 只有一行："networking updates - TCP retransmission and ordering logic" |
| 2.6.8 | 2004 年 8 月 | §7 容器在 64 位机器上缩到 256 字节；§12 BIC 成默认；§13 接收缓冲区自己变大默认打开 | 各有作者和说明 |
| 3.6 | 2012-09-30 | §6 提前查表；§9 占着时到点的事放手时补做；§13 下面压太多先不交 | 各有作者和说明 |
| 4.1 到 4.4 | 2015 年提交 | §14 握到一半的记录各带定时器（4.1）；§10 握到一半的记录放进全机的表（4.4）；§11 按发送时间判断丢包（4.4） | 各有作者和说明 |
| 4.11 到 4.15 | 2017 年 | §11 Early Retransmit 删掉、FACK 先关后删；§14 删 `tcp_tw_recycle`（4.12），加发送节奏用的高精度定时器（4.13）；§9 删 prequeue（4.14） | 各有作者和说明 |
| 6.7 | 2023 年 | §9 和 §15 讲的是同一次改动：确认推迟到程序放开记录时再发 | 有作者和说明 |

2000 年的两次最要紧。2.3.41pre2 和 2.4.0-test7pre1 相隔七个月，加起来动了七节，第三篇里讲的很多东西是这两次定下的：prequeue、握到一半的哈希表、只看最近小包的合并规则、五个状态的重发判断、三组数的缓冲区上限、确认留给 read 之后发。这两次在存档仓库里都是整包导入，没有逐条的提交说明，所以这七节里"2000 年为什么这样改"大多写的是"没有找到"。

### §17.6 从这条线上能看出来的三件事

1. 最密的是 1996 到 2000 年，五年 19 个点；最稀的是 2001 到 2009 年，九年 15 个点。
2. 查得到理由的比例，2002 年前后是一条分界线：之前靠源码注释和零星的邮件，之后有逐条的提交说明（§2.2）。所以"为什么是这个数"这类问题，越早的越难回答。
3. 同一个零件隔很久才被再动一次是常事：监听表按地址分格，从留下待办到做出来隔了二十年（§6）；待办队列从有到有上限隔了十八年（§9）；握到一半的上限里那个"大于等于"写错了九年才改（§10）。

十二个零件的来历放到一条线上了。下一节看这条线上两类特别的东西：加进去又拿掉的，和到今天还对不上的。

## §18 加了又删的，和对不上的

先说结论：三十多年改下来，留下三类痕迹。第一类是加进去又拿掉的东西，这一篇里数得出十一样，待得久的三样都在十七年以上，最短的没有进过正式版。第二类是注释、文档和代码互相对不上的地方，数得出八处，有的到 7.0 还在。第三类是今天还在用的那些数：有的查得到当时的理由，有的查不到。

这一节不讲新的史实，只把前面十二节里散着的这三类东西收到一起。每一条后面写了它在哪一节。

### §18.1 加进去又拿掉的

| 加的是什么 | 哪一版加 | 哪一版拿掉 | 待了多久 | 拿掉时留下的理由 | 在哪 |
|---|---|---|---|---|---|
| Vegas 默认打开 | 2.1.8（1996-11-09） | 2.1.11（1996-11-18）改成默认关；2.1.92（1998-04-02）代码也删了 | 九天；一年五个月 | 没有找到 | §12.4 |
| 握到一半的满了就挤掉最老的一个 | 2.1.53（1997 年） | 2.1.93（1998-04-07） | 约七个月 | 没有找到 | §10.3、§10.4 |
| 查表前面的 32 项一级缓存 | 2.1.90pre1（1998 年 3 月） | 2.3.15pre3（1999 年 8 月） | 约一年五个月 | 没有找到 | §6.3 |
| 握手重发和 TIME_WAIT 归全机慢定时器管 | 2.1.8（1996 年） | 2.3.41pre2（2000 年 1 月）先挪走；4.1（2015 年）全机共用的全部拿掉 | 十八年多 | 4.1：一条监听上几百万个握到一半的记录，全机扫描时占着锁 | §14.3 |
| prequeue（包留给睡着等数据的程序自己处理） | 2.3.41pre2（2000 年 1 月） | 4.14（2017-11-12） | 十七年多 | 一句话：一个线程用 epoll 等很多连接以后，用得上它的情况很少了 | §9.3 |
| `tcp_tw_recycle`（快速回收关闭后留下的记录） | 2.3.15pre3（1999 年）时已经有 | 4.12（2017-07-02） | 十八年以上 | 对地址转换后面的连接本来就是坏的，时间戳起点随机以后对所有连接都坏了 | §14.5 |
| Vegas 再次设成默认 | 2004-06-15 | 22 小时后 | 22 小时 | 标题只说暂时先不默认开 | §12.4 |
| 收的时候合并小包的 LRO 库 | 2.6.24（2007 年） | 4.6（2016 年） | 八年多 | 一句话：内核树里再没有驱动用它了 | §16.4 |
| Early Retransmit（包太少时降低重复确认的门槛） | 3.5（2012 年） | 4.11（2017 年） | 约五年 | 被"按发送时间判断丢包"包含了 | §11.3 |
| "先不交"的限额完全按速度算，不要可调项 | 3.12（2013 年） | 3.13 退回 | 约两个月 | wifi 和一种网卡的吞吐掉了 | §13.3 |
| "先不交"检查失败的计数 | 2021-11-28 提交 | 两天后撤回 | 没有进过正式版 | 这个计数在正常情况下也会加 | §13.4 |

另外还有一样是先关后删、中间特意留了一段的：FACK（看最靠前的选择确认判断丢包）在 4.11（2017 年 4 月）默认关掉，作者写明先留着实现，万一新办法有 bug 可以退回来，到 4.15（2018 年 1 月）才删（§11.5）。

从这张表能读出两件事。第一，2000 年以前拿掉的三样都没有留下理由，2013 年以后拿掉的都有，原因还是 §2.2 说的：早期没有提交说明。第二，待得久的几样（全机扫描、prequeue、`tcp_tw_recycle`）都不是因为自己出了 bug 被拿掉，是它依赖的前提变了：机器从一个 CPU 变成很多个，程序从一个线程等一条连接变成一个线程等很多条，地址转换变得普遍。

### §18.2 注释、文档和代码对不上的

| 哪里 | 一处写的 | 另一处写的 | 现在怎样 | 在哪 |
|---|---|---|---|---|
| 放弃前最多重发几次 | 注释："至少要 90 分钟才超时"（0.99.1 写的，那时是 25 次） | 数字是 15（0.99.10 起）；同一处后来又加了一句"15 次约 13 到 30 分钟"；7.0 的文档写 924.6 秒 | 7.0 里三个说法都在 | §11.5、§14.5 |
| 保活闲多久才开始探测 | 2.1.8 的注释："two hours" | 代码写的是 180 分钟 | 2.3.6pre1 把代码改成 120 分钟，对上了 | §14.5 |
| 握手重发总共多久 | 2.3.41pre2 的注释：约 180 秒是 RFC 规定的最少时间 | 5 次、从 3 秒起，最后一次重发在第 93 秒 | 6.5 以后客户端第 131 秒放弃，仍然不到 3 分钟 | §14.5 |
| 握到一半的上限 | 握完了的那一处用"大于"比，最多 backlog 加 1 个 | 4.4 把握到一半的这一处写成"大于等于"，listen 给 0 时一个也留不下 | 6.13（2025 年）改成"大于"，隔了九年 | §10.3 |
| 起步窗口的出处 | 2.4.0 的注释写的 RFC 编号是 1414 | 取代它的 RFC 3390 写的是 RFC 2414 | 没有核对注释想指哪一份 | §12.5 |
| Vegas 的来历 | 2004 年的提交说明：从一个 2.3.x 的改动移植来 | 源码里最早是 2.1.8 | 没有查 2.3.x 里是否另有一份 | §12.5 |
| BBR 要不要配 fq | 配置说明：需要 fq | 4.13 的提交和 7.0 的源码注释：没有 fq 时 TCP 自己控制发送节奏 | 7.0 里两处说法都在 | §12.5 |
| BIC 论文里的算例 | 83,333 个往返、每个 100 毫秒 | "约 1.5 小时"（直接相乘是约 2.3 小时） | 论文没有解释 | §12.2 |

这八处里，第一处最能说明问题。那句"至少 90 分钟"是 1992 年 12 月写的，半年后数字从 25 改成 15，注释没跟着改；2000 年有人在旁边补了一句更准的，原来那句也没删。三十三年后的 7.0 里，一个常量旁边并排放着三个互相对不上的时长。

### §18.3 今天还在用的数：哪些有理由

| 今天的数 | 哪一版定的 | 当时写的理由 | 在哪 |
|---|---|---|---|
| 重发最短等 0.2 秒 | 1.1.20 前后（1994 年） | 有：对面是 BSD 时，它的延迟确认会让确认晚到约 0.2 秒。2.2.1 的注释还留了一句疑问：不确定这是不是最好的办法 | §11.3 |
| 重发最长等 120 秒 | 0.99.11 到 0.99.15（1993 到 1994 年） | 有（2.2 的注释）：120 秒是包在互联网里能活的最长时间 | §11.3 |
| 放弃前最多重发 15 次 | 0.99.10（1993 年） | 没有找到 | §11.3 |
| 3 个重复确认就重发 | 4.3BSD Tahoe 里已有；Linux 2.1.8 | 有：Jacobson 1990 年 4 月的邮件 | §11.1、§11.3 |
| 起步 10 个包 | 2.6.39（2011 年） | 有：Google 的测量和 2010 年的论文；提交说明本身只有标题 | §12.3 |
| 接收缓冲区默认 87380（4.20 以前） | 2.4.0-test7pre1（2000 年） | 有：倒推出来的，为的是换算成窗口正好是 65535 | §13.3 |
| 接收缓冲区最大 4 MB（2.6.17 到 3.3） | 2.6.17（2006 年） | 有，但晚了三年：2009 年的邮件里才说这是跨大陆 100 Mbps 的连接需要的量 | §13.3、§13.4 |
| 发送和接收上限 8192、32767；后来的 16K、128K | 0.98；2.4.0-test7pre1 | 没有找到 | §13.5 |
| "先不交"的限额 128K、256K、1 MB、4 MB | 3.6、4.2、5.0、6.16 | 每一次都有：某一类设备的吞吐掉了 | §13.3 |
| 延迟确认 40 到 200 毫秒 | 2.3.43pre5、2.4.0-test12（2000 年） | 没有找到 | §15.3 |
| 收包队列上限 300（后来又当一次处理的上限） | 1.1.73 | 当队列上限：有，100 放不下多播视频的包。当处理上限：没有找到 | §8.3 |
| 每块网卡一轮 64 个包 | 2.4.20 里已有 | 没有找到 | §8.5 |
| 软中断最多重来 10 次或 2 毫秒 | 7.0 的注释 | 注释只写"通过实验定下来的"，没有写实验 | §8.5 |
| backlog 截到 5 | 1.1.70 | 有：backlog 存在一个字节里，总要截断，就截到别人都用的那个数 | §10.1 |
| backlog 截到 128 | 1.3.2（1995 年） | 没有找到 | §10.1 |
| 截断值从 128 改成 4096 | 5.4（2019 年） | 有：很多人被坑了以后只好自己调大 | §10.5 |
| 握手最多重发 6 次 | 3.7（2012 年） | 有：起始等待改短以后总时长缩得太多 | §14.3 |
| 保活闲 2 小时、每 75 秒探一次、最多 9 次 | 0.98 到 2.1.8 | 没有找到 | §14.5 |
| 关闭后留着记录等 60 秒 | 0.98 | 没有找到 | §14.1 |
| 程序关掉以后等对方 FIN 的时间，3 分钟改成 60 秒 | 2.3.41pre2 | 有：为了和关闭后那个定时器合在一起 | §14.3 |
| 容器在 64 位机器上 256 字节 | 2.6.8、2.6.22 | 有：正好 4 个 64 字节的缓存行 | §7.3 |

二十一行里，查到理由的十二行，只查到一半的两行，没有找到的七行。没有找到的七行里，有六行是 2000 年和更早定下的。

这一节收起来的是这条时间线留下的痕迹。最后还有一件事要回头对一下：第二篇立下的八条硬条件，在这三十年里变了没有？

## §19 八条硬条件，当年和今天

先说结论：第二篇立下的八条硬条件，七条在 1989 年以前就写在协议文件里，剩下一条（C7·进程不一定在场）在协议文件里找不到，是实现自己的选择。1992 到 2026 年，这八条一条也没有失效，也没有变成别的样子。十二节末尾的表合起来 75 行，39 行对得上八条里的某一条，36 行对不上；越靠近协议规则的零件，对得上的越多，越靠近机器的零件，对不上的越多。

这一节是把各节末尾"和硬条件对一下"的表收到一起看。先说明一点："这次改动对上哪一条"是这一篇照同一个问法做的判断，不是当事人的话；当事人自己写的理由在各节的引文里。

### §19.1 每一条：谁写下的，哪些零件在对付它，这三十年变了什么

| 硬条件 | 最早写在哪（§3.6） | 主要由哪几节的零件对付 | 1992 年的做法 | 今天的做法 | 这一条自己变了吗 |
|---|---|---|---|---|---|
| C1·发包带上指纹 | 1974 年 Cerf 和 Kahn 的论文 | §11 重发、§14 定时器、§15 延迟确认 | 只有等定时器到点再重发一条路，最多 10 次 | 两条路加一次超时前的试探；按发送时间的先后判断丢了没有；最多 15 次 | 没变。变的是"怎么知道丢了"用的信息 |
| C2·到的次序不保证 | RFC 793（1981 年） | §11 重发、§16 多核分包 | 发送方只等定时器，不从对方的确认里分辨是丢了还是晚到 | 重复确认、选择确认、按时间判断都在分辨"丢了"和"只是晚到"；把包分给多个 CPU 时先保证同一条连接不乱序 | 没变。多出来一个乱序的来源：机器自己把包分给多个 CPU |
| C3·延迟不可预知 | RFC 793（1981 年） | §11 重发、§14 定时器、§13 缓冲区 | 每个确认取一半平均，超时把估计值乘 2 | 量平均值和平均偏差，等待时间夹在 0.2 秒和 120 秒之间；本机排队太长会让量出来的往返时间偏大，所以要限 | 没变 |
| C4·对方能收多少只有对方知道 | RFC 675（1974 年）、RFC 793 | §13 缓冲区、§15 延迟确认、§14 定时器 | 接收上限是写死的 32767 字节 | 接收缓冲区按程序读走的快慢自己变大，最大 32 MB | 没变。量级变了三个数量级 |
| C5·路上容量没人报 | RFC 896（1984 年）；1986 年 10 月撞上，1988 年写下 | §12 拥塞窗口、§15 小包合并、§14 定时器 | 起步 1 个包，收到确认就涨，超时减半 | 起步 10 个包；默认算法靠丢包判断，可以换成量带宽和往返时间的 | 没变，网络到今天也不报。试的办法先后用过三种信号：丢包、往返时间、量出来的带宽 |
| C6·两端只能靠包对齐状态 | RFC 675（1974 年）、RFC 793 | §10 握手的两处排队、§11 重发、§14 定时器 | 来一个握手包就建一份记录，没有上限 | 两处排队各有上限；握到一半的满了，把要记的东西编进回给对方的包里，不存记录 | 没变 |
| C7·进程不一定在场 | 协议文件里没有找到 | §5 两个对象、§8 三个入口、§9 锁和待办队列、§10 握完了等 accept 的 | 连接记录放在内核里；包在硬件中断里处理完；程序占着时包进待办队列 | 三个入口；一把小锁加占用标记加待办队列；占着时到点的事放手时补做 | 没变 |
| C8·一台机器上很多程序 | RFC 793（1981 年）讲端口的一段 | §6 查表、§13 缓冲区、§9 待办队列、§12 拥塞窗口 | 按本地端口分 64 格；每条连接发送 8192、接收 32767 字节 | 按四个数加开机随机数算格子，读的时候不加锁；每条连接、全机各有上限 | 没变。量级变了：§14 里一条监听上握到一半的记录有几百万个 |

八条都写着"没变"。这不是偷懒：十二节里没有找到哪一次改动是因为某条硬条件不成立了，或者网络、进程的性质变了。

### §19.2 十二张表合起来：对得上的和对不上的

各节末尾的表，一行是一次改动（或一组挨着的改动），最后一栏写它对上八条里的哪一条。十二张表一共 75 行。

| 节 | 行数 | 对不上任何一条的 |
|---|---|---|
| §5 接口和两个对象 | 5 | 4 |
| §6 包找连接记录 | 6 | 3 |
| §7 包的容器 | 6 | 5 |
| §8 三个入口 | 6 | 5 |
| §9 锁和待办队列 | 6 | 3 |
| §10 握手的两处排队 | 7 | 3 |
| §11 重发 | 7 | 0 |
| §12 拥塞窗口 | 7 | 1 |
| §13 两个缓冲区 | 7 | 3 |
| §14 定时器 | 6 | 1 |
| §15 小包合并和延迟确认 | 6 | 3 |
| §16 网卡一侧和多核 | 6 | 5 |
| 合计 | 75 | 36（48%） |

怎么数的：最后一栏里只要写了某一条硬条件，就算对上；有 3 行同时写了一条硬条件和一个别的原因，也算对上。每张表的第一行是这个零件最早的样子，十二个第一行里有 10 个对得上。把第一行去掉，后来的改动是 63 行，其中 34 行对不上，占 54%。

按零件分，差别很大：

| 哪几节 | 合计行数 | 对不上的 | 这几节管的是什么 |
|---|---|---|---|
| §11、§12、§14 | 20 | 2 | 什么时候重发、一次发多少、等多久：都是协议规则里的事 |
| §6、§9、§10、§13、§15 | 32 | 15 | 一半是规则，一半是这份规则在一台机器上怎么放 |
| §5、§7、§8、§16 | 23 | 19 | 对象怎么组织、包装在什么里、包从哪进来、网卡帮什么忙：都是机器上的事 |

对得上的 39 行里，各条被对上的次数（一行可以对上不止一条）：

| 硬条件 | 被对上的行数 |
|---|---|
| C1·发包带上指纹 | 10 |
| C8·一台机器上很多程序 | 9 |
| C5·路上容量没人报 | 7 |
| C7·进程不一定在场 | 7 |
| C3·延迟不可预知 | 6 |
| C4·对方能收多少只有对方知道 | 5 |
| C6·两端只能靠包对齐状态 | 5 |
| C2·到的次序不保证 | 4 |

### §19.3 对不上的 36 行，是被什么逼的

把这 36 行最后一栏写的原因归一下类：

| 原因 | 行数 | 例子 |
|---|---|---|
| 机器变了：多个 CPU，或者每个包的开销要省 | 11 | 每格一把锁（§6），每个 CPU 一份软中断（§8），握到一半的记录放进全机的表（§10），去掉全机定时器（§14），容器缩小（§7） |
| 网卡、线路、设备变了 | 10 | 包多时改成轮询（§8），网卡帮忙拆包、收的时候合并（§16），缓冲区的最大值一次次上调（§13） |
| 用法变了 | 7 | 文件内容直接发出去（§7），服务器改用 epoll 后删 prequeue（§9），不止 TCP 一种协议所以按层拆（§5），每秒一百个连接时 128 个位置不够（§10） |
| 有人攻击 | 1 | 算格子的办法加开机随机数（§6） |
| 内核自己的事：漏了的情况、写法不一致、要整理、放在哪一层的争论 | 5 | 软中断漏了两个执行时机（§8），"大于等于"和"大于"（§10），拥塞算法做成接口（§12），两个省包的办法碰在一起（§15），拒绝把整个 TCP 交给网卡（§16） |
| 起因没有查到 | 2 | socket 换存放的地方（§5），容器和数据分开分配（§7） |

"有人攻击"在这张表里只有 1 行，是因为 §10 把 cookie 那一次记在了 C6·两端只能靠包对齐状态和 C8·一台机器上很多程序名下，§9 把待办队列加上限记在了 C8 名下。把这两次算上，被攻击或事故逼出来的改动是 4 次，和 §1 图上的红点一致。

### §19.4 回头看第二篇的八条

三点。

第一，八条不用改。这一篇查下来，没有哪一条在这三十年里不成立了。

第二，C7·进程不一定在场和另外七条的来历不一样。另外七条能在 1974 到 1988 年的论文和 RFC 里找到写下它的那一段（§3.6）；C7 找不到，它说的不是包怎么收发，是这份规则在一台机器上放在哪里。4.2BSD 和 Linux 0.98 都把连接记录放在内核里，都没有留下为什么的说明（§5）。

第三，有一件事八条里没有单列：对方可能是故意的。

"故意"的意思：发包过来的那一方不是想通信，而是专门照着接收方的规则造包，让接收方白占内存、白花 CPU。八条说的都是没有人存心的事（包丢了、乱了、慢了，程序不在场），对付它们的办法是记下来、等一等、重发，这些办法都默认对方会按规矩把剩下的步骤走完。故意的人利用的就是这一点。

拿 1996 年 9 月那次攻击（§10.2）算一下。按 C6·两端只能靠包对齐状态，服务器收到握手的第一个包就要存一份记录，等第三个包。2.0.21 里这种位置最多 128 个（§10.1）。等不到第三个包，记录会留着重发，按 7.0 的数最多留 63 秒（第三篇 §13；1996 年当时留多久没有查）。128 ÷ 63 ≈ 2，所以每秒发 2 个假来源地址的握手包，就能让这 128 个位置一直是满的，正常用户的握手包全被丢掉。一个握手包最小 40 字节（IP 头 20 字节加 TCP 头 20 字节），每秒 80 字节的流量就够。

如果把它立成第九条，照第二篇那张清单的写法会是下面这样（最后没有立）：

| 候选 | 约束 | 来源 | 不可再分性 |
|---|---|---|---|
| 对方可能是故意的 | 任何人都能给这台机器发包，包里的来源地址可以是假的；发包的人可能专门造包来耗这台机器的内存和 CPU | 网络对谁都开放；包里的来源地址是发的人自己填的 | 收到一个包的那一刻，接收方分不出它是真想通信，还是造出来的 |

它逼出来的改动，这一篇查到四次，就是 §1 图上的四个红点：

| 哪一年 | 改了什么 | 在哪一节 |
|---|---|---|
| 1997 年，2.1.44 | cookie：握到一半的位置满了就不存记录，把要记的东西算成一个数放进回给对方的包里，对方真的回了第三个包再验 | §10.3 |
| 1998 年，2.1.93 | 握到一半的位置有了单独的上限，不再挤占握完了的位置 | §10.3 |
| 2007 年，2.6.22 | 查表的算法加开机随机数：之前算法是固定的，别人能造出一批全落进同一格的包，让每次查表都要挨个比很长一串 | §6.3 |
| 2010 年，2.6.34 | 待办队列加上限：之前没有上限，本机一个普通用户就能把内存灌满 | §9.3 |

更早还有一次性质不确定的：0.98 握手时没有上限，0.99 加了上限，注释写的是防止一连串握手包把内存吃光（§10.1），没有说这一连串是不是有人故意发的。

这四次不都是半连接攻击（也叫 SYN 洪水，就是上面算的那一种）。前两次是；后两次和握手无关：2007 年那次对付的是已经握完的连接，2010 年那次对付的是本机用户往一个被程序占着的 socket 上灌包。三种手法的共同点是照着内核的某条规则造输入，让这条规则多花内存或 CPU；这里说的"对方可能是故意的"指的是这个共同点，半连接攻击是它的第一个例子。

还要分清一点：资料里记着真的发生过的攻击只有半连接这一种（1996 年 9 月 Panix，§10.2）。2007 年那次，提交说明写的是有人手里有庞大的僵尸网络、可以拿来攻击这张表，没有说已经有人这么做了（§6.3）；2010 年那次是做性能测试时内存耗尽才发现的，提交的人把它定性为安全漏洞（§9.2）。后两次防的是"有人可以这么做"。别的故意造包的手法（例如猜对方的序号去断别人的连接），这一篇没有查。

为什么说它归不进前八条：2007 年那一次只靠前八条推不出来。固定的算法在八条下面没有问题，正常的连接不会全落进同一格，只有人故意造包才会。另外三次，各节的表里是按"最接近哪一条"记在 C6·两端只能靠包对齐状态和 C8·一台机器上很多程序名下的（§19.3）。

这一条是这一篇的归纳，不是从哪份资料里读来的。定下来的做法是不单列：硬条件保持八条，第二篇 §11 的表后面加了一句，说明八条都默认对方按规矩来，对方故意造包的情况看这里。

八条硬条件决定了要有哪些零件，这一点三十年没变；每个零件现在的样子，一半以上是机器、网卡和用法定的。最后回到最开头的那个问题。

## §20 回到开头的问题

先说结论：开头的问题有四半：从一个例子开始，原理，内核里怎么实现，用了什么架构思想。前三半是前三篇答的；这一篇答的是最后一半的来历：第三篇里看到的那些做法，没有一样是一开始设计好的，都是出了某件具体的事以后改出来的，改法归起来有六种。四篇合起来，开头的问题大约答了八成。

开头的问题原话是：

「站在小白的视角，我就像了解 tcp连接是怎么在内核实现的，用了什么架构思想，知道它的原理。当然必须由浅入深的理解，最好从一个实际的例子开始。」

### §20.1 十二节各自带走的做法，归成六种

每一节末尾都有一段"这一节可以带走的做法"，一共二十多条。把它们放在一起，重复出现的是下面六种。每一种后面写了它在哪几节出现、当时是哪一次改动。这六种是从改动里归纳出来的，不是哪个人的主张。

| 做法 | 在哪几节出现 | 例子 |
|---|---|---|
| 一、先用最简单的办法，出了具体的事再改 | §5、§6、§9、§10、§12、§13 | 表先只按端口分 64 格，80 端口上的连接全挤在一格以后才按四个数分（§6）；待办队列十八年没有上限，有人靠它耗光内存才加（§9）；起步窗口先定成保守的数，等有了测量再改成 10（§12） |
| 二、手上占着的时候先记下来，稍后或放手时补做；稍后做的那一步要有上限 | §8、§9、§16 | 中断里只排队，协议处理留到稍后（§8）；程序占着记录时包进待办队列，到点的定时器记成标志（§9）；软中断一次最多 300 个包、2 个滴答，用完让出去（§8） |
| 三、全机共用的一样东西，拆成每个对象一个或每个 CPU 一个；读的路上不拿锁 | §6、§8、§9、§10、§14 | 一个下半部改成每个 CPU 一份软中断（§8）；查表原来不加锁，靠的是全机同一时刻只有一个下半部在跑，后来改成每格一把读写锁，再改成读的时候不加锁（§6）；全机扫描的定时器拆成每个记录自带（§14） |
| 四、会变的部分做成可以替换的；硬件能帮的忙，先有一份不靠硬件的 | §5、§12、§16 | 拥塞算法做成接口，之后换默认、加新算法都不动核心代码（§12）；内核自己拆、自己合，网卡能做时再交给网卡（§16） |
| 五、新办法进来，旧办法先关掉、留一段、再删；改坏了要有退回去的路 | §11、§13、§16 | FACK 先默认关，留了十个月才删（§11）；限额改成动态以后某些设备吞吐掉了，靠留着的可调项退回去（§13）；先有新的合并做法，各驱动换完才删旧的（§16） |
| 六、写死的数换成按观察估出来的数，但留一个上下界 | §11、§12、§13、§15 | 重发等多久按量出来的往返时间算，夹在 0.2 秒和 120 秒之间（§11）；接收缓冲区按程序读走的快慢调（§13）；延迟确认按对方发数据的间隔估，夹在 40 和 200 毫秒之间（§15） |

另有一种只出现了一次，但值得单独记：状态没地方放时，把它编进回给对方的包里，对方带回来时重新算（§10 的 cookie）。

这六种和第三篇的结论怎么对上：第三篇说的是一份连接记录、两个队列、三个入口。两个队列里的待办队列就是第二种做法；三个入口里的软中断是第二种加第三种；连接记录一层套一层是第四种。第三篇看到的是这些做法现在的样子，这一篇看到的是它们各自是哪一年、因为哪件事才有的。

和数据库对一下（这是对话里的对照，数据库这一侧没有查资料）：问到"数据库里哪些改动是对数据的要求没变、机器变了才改的"，给了三个选项（先写日志再改数据页；buffer pool 的锁从一把拆成很多把；为固态硬盘调整刷盘的做法），用户选的是第二个。它和上表第三种做法是同一类：对数据的要求没有变，变的是 CPU 多了，一把锁成了所有线程都要等的地方。TCP 这边对应的是稍后处理从全机一份改成每个 CPU 一份（§8.3）、查表从靠全机唯一的下半部保护改成每格一把锁（§6.3）。

### §20.2 开头的问题，四篇合起来答到了哪里

| 问题里的哪一半 | 哪一篇答的 | 答到什么程度 |
|---|---|---|
| 从一个实际的例子开始 | 第一篇 | 一次 echo 实验，从建立到关闭每一步都抓了包、看了内核里的状态 |
| 知道它的原理 | 第二篇 | 八条硬条件，每一样东西是被哪一条逼出来的。这一篇补了一点：八条里七条在 1989 年以前的协议文件里找得到出处（§3.6） |
| 在内核里是怎么实现的 | 第三篇 | 讲到了对象、队列、入口和每条路径上的函数，用实验量过；没有逐行读源码 |
| 用了什么架构思想 | 第三篇和这一篇 | 第三篇给了现在的样子，这一篇给了来历和上面六种做法 |

大约答了八成。剩下的两成是三样：

1. 没有逐行读过源码，也没有自己动手改一处、看它会坏成什么样。第三篇讲到函数名和调用顺序为止。
2. 没有和别的做法比过：同样的八条硬条件，BSD 的实现、把连接搬到用户态的做法、绕过内核收发包的做法，各自选了什么。这一篇只在 §14（BSD 的全机节拍）、§10（BSD 的 3/2）、§16（把整个 TCP 交给网卡）碰到了三处。
3. 这一篇自己留下的空白：2000 年那两次整包导入的理由（§17.5），七个没有找到理由的数（§18.3），1992 到 2000 年大多数改动的作者。这些列在文末"没有查到的"里。

### §20.3 从历史这一头回看，这个问题的答案多了什么

读第三篇的时候，容易把 7.0 里的 TCP 看成一份设计：一份记录、两个队列、三个入口，每样东西都有它的道理。查完来历以后，这句话要改成两句。

第一句：要有哪些东西，是八条硬条件定的，1992 年的第一版里十二个零件已经有九个，这部分确实像一份设计，而且设计在 Linux 之前就做完了。

第二句：每样东西现在长什么样，是三十多年里一次次改成的（§1 的图上列了六十多次要紧的），后来的改动一多半不是为了那八条，是因为 CPU 多了、网卡快了、有人攻击、程序的写法变了。每次只解决眼前的一件事，所以里面留着加了又删的东西、对不上的注释、说不出理由的数（§18）。

所以"用了什么架构思想"的答案，不是某个人事先想好的一套思想，是 §20.1 那六种做法：每次出了具体的事，这份代码都是用这几种方式里的一种去改的，改得多了，就成了它现在的样子。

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
| 2026-12-08 | §19.4 第三点展开：写明"对方是故意的"是什么意思；用 1996 年那次攻击算了一笔（128 个位置、每条最多留 63 秒，每秒 2 个假包就能占满）；把候选的第九条按第二篇清单的三栏写出来；列出它逼出来的四次改动；说明为什么归不进前八条。编号没有动，立不立还没有定 | 用户问："对方是故意的 是什么意思"，接着问："第九条是什么？" |
| 2026-12-08 | §19.4 再补两段：四次改动里只有前两次是半连接攻击，后两次和握手无关，"对方可能是故意的"指的是三种手法的共同点；资料里记着真发生过的攻击只有 1996 年那一次，2007 和 2010 年两次防的是"有人可以这么做" | 用户问："就是 半连接攻击吗？" |
| 2026-12-08 | §19.4 末尾改成定下来的做法：不立第九条，硬条件保持八条，第二篇 §11 加一句指到这里 | 用户定："保持八条，第二篇加一句" |
| 2026-12-08 | §0.2 在统计数字前面加一张两行的表：被八条逼的改动和不是被八条逼的改动各举一个例子（1996 年连着三次确认就重发；2000 年稍后处理改成每个 CPU 一份） | 我问了一个关于这个结论的问题，用户答："没懂" |
| 2026-12-08 | §0.2 的例子表加第三行：2002 年包多时改成由内核去网卡取，是网卡变快逼的 | 我拿这次改动出了一道二选一的题（网络本身的问题逼的，还是机器和网卡变了逼的），用户答："B"，对 |
| 2026-12-08 | §20.1 加一段和数据库的对照：buffer pool 的锁从一把拆成很多把，和第三种做法是同一类（标明数据库这一侧没有查资料）。同一处更正：表里第三种做法的例子原来写"整张表一把锁改成每格一把"，和 §6.3 查到的不一致（1999 年以前查表不加锁，靠全机只有一个下半部在跑），已改 | 我问数据库里哪些改动是机器变了才改的，用户答："2"（buffer pool 的锁拆分）。补这段时对照 §6.3 发现表里那句写错了 |
