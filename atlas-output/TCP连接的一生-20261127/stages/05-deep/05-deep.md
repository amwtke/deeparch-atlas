# TCP 连接的一生 · 第五篇：读源码，动手改

前四篇知道了：连接是两端内核各存的一份记录；记录里的每样东西是被八条硬条件逼出来的；在 Linux 7.0 里它是一份连接记录、两个队列、三个入口；这些做法是三十多年里一次次改出来的。前四篇讲到函数名和调用顺序为止，没有逐段读过源码，也没有动手改过它。这一篇补这一块。

这一篇按你定的方向写：第三篇的十二个零件，每个都进 7.0 的源码读一遍；每个零件改一处源码，重编内核，在虚拟机里和没改的内核各跑一遍同样的实验，看它坏成什么样。

怎么读：

- 每一节开头有一段"先说结论"和两张图：一张是这个零件在源码里的那条路，一张是实验。只看这三样，也能知道这一节讲了什么。
- §3 先拿第一篇的 echo 实验当线，从 socket() 到 close() 在源码里走一遍；§5 到 §16 是十二个零件，节号和第四篇相同，可以对着看。
- 文中的源码都是 kernel.org 的 linux-7.0 原文，每一段上面写着文件和行号，和原文件逐行核对过（§2.3）。
- 实验的数都来自真实跑出来的日志。动手之前的预计和跑出来的结果不一样的地方，两个都写出来。

## 约束清单速查

前两篇立下的八条硬条件。这一篇每读到一个零件、每改掉一处，都会回头对一下：这一处是在对付八条里的哪一条。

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

## §0 从第四篇走到这一篇：三件事记住

第四篇的结论是：骨架三十年没有换，后来的改动一多半是机器和用法变了逼出来的。这一篇把 7.0 的源码打开读、动手改，要记住的也是三件事。后面每一节的源码和实验，都是这三件事的证据。

十二节都写完以后，回头把这三件事核了一遍：都站得住，第一件有两处例外，第二件有四处一行不够，写在各小节里。

### §0.1 一条连接在源码里是一个结构体，十二个零件是它身上的字段

因为 C7·进程不一定在场（程序会走，连接的状态不能放在程序里）和 C8·一台机器上很多程序（每条连接的状态要互相分得开），要解决的是：一条连接的全部状态放在哪；包到了、定时器到点了，怎么一把拿到。所以 7.0 里每条连接是内核内存里的一个结构体 `struct tcp_sock`（`include/linux/tcp.h:197`）。在这一篇自己编的内核上，一份是 2368 字节（§2.1）。

它是四层套起来的。`tcp_sock` 的第一个成员是 `inet_connection_sock`（`include/linux/tcp.h:204`），它的第一个成员是 `inet_sock`（`include/net/inet_connection_sock.h:84`），再往里第一个成员是 `sock`（`include/net/inet_sock.h:220`）。每一层都排在外面一层的最前面，所以同一个地址同时是这四层的地址：各层的代码拿到的是同一个指针，各看各的那一段。最里面两层是 UDP 这些别的协议也用的公共部分，第三层是面向连接的协议公用的，最外面一层才是 TCP 自己的。

第三篇的十二个零件，在源码里各是这个结构体上的几个字段，加上读写这几个字段的函数。举六个：

| 零件 | 字段 | 定义在哪 |
|---|---|---|
| 两个缓冲区的上限（§13） | `sk_sndbuf`、`sk_rcvbuf` | `include/net/sock.h:521`、`include/net/sock.h:438` |
| 待办队列（§9） | `sk_backlog` | `include/net/sock.h:420` |
| 握完了等 accept 的队列（§10） | `icsk_accept_queue` | `include/net/inet_connection_sock.h:85` |
| 拥塞窗口（§12） | `snd_cwnd` | `include/linux/tcp.h:225` |
| 发送队列、重发队列（§7、§11） | `sk_write_queue`、`tcp_rtx_queue` | `include/net/sock.h:486`、`include/net/sock.h:484` |
| 延迟确认的定时器（§14、§15） | `icsk_delack_timer` | `include/net/inet_connection_sock.h:88` |

十二个零件里，十个的字段都在这个结构体上。另外两个不在：§6 的查找表是全机共用的一张，连接记录身上只有把自己挂进表的节点和存着的哈希值（`sk_nulls_node`、`sk_hash`，`include/net/sock.h:367`、`include/net/sock.h:376`）；§8 的收包数据是每个 CPU 一份（`softnet_data`，`include/linux/netdevice.h:3516`），不属于哪一条连接。

读后面任何一节，都可以先问一句：这个零件是哪几个字段，谁在改它们。

### §0.2 每个零件最后都落在一两行上：一个判断，或者一个算出来的数

因为每样东西都有限：对方能收多少（C4·对方能收多少只有对方知道）、路上能过多少（C5·路上容量没人报）、一台机器的内存和 CPU 是所有连接共用的（C8·一台机器上很多程序），要解决的是：这个包现在能不能发、能不能收、能不能排进队里。所以每个零件在源码里最后都落在一两行上：一个 `if`，或者一个算出来的数（上限、格子号、一趟带几个包）。举三个：

| 零件 | 那一行 | 这一行在问什么 |
|---|---|---|
| 两个缓冲区（§13） | `if (!sk_stream_memory_free(sk))`，`net/ipv4/tcp.c:1261` | 这条连接的发送缓冲区还有没有地方；没有就让 write 睡下 |
| 拥塞窗口（§12） | `cwnd_quota = tcp_cwnd_test(tp);`，`net/ipv4/tcp_output.c:3011` | 路上还没确认的包够不够拥塞窗口那么多；够了这一轮就不发 |
| 两个对象（§5） | `} else if (sock_flag(sk, SOCK_LINGER) && !sk->sk_lingertime) {`，`net/ipv4/tcp.c:3225` | 程序是不是要求 close 时当场断开；默认不是，连接记录留下来接着发 |

这一篇的做法就建在这件事上：把那一行改掉，重编内核，同一套实验在没改的内核和改过的内核上各跑一遍，看这一行原来挡住的是什么。十二处都这样做了一遍，改动列在 §4，量到的数在 §4.1，放在一起看在 §17。比如 §5：close 时不留连接记录以后，server 本该读到的 2097152 字节，只读到 14480 字节。十二处里有四处一行不够：§8 改了两处，§10 三处，§12 和 §14 各两处，原因都写在那一节的"改的那一处"里。

### §0.3 动这个结构体的只有三种：程序、软中断、定时器

因为 C7·进程不一定在场（包到的时候不能等程序来处理）和 C3·延迟不可预知（等多久算丢，只能靠定时器），要解决的是：程序不在的时候，谁来推进这条连接。所以改连接记录的入口有三个：程序的系统调用、收包的软中断、到点的定时器。三个入口会撞在同一份记录上，所以记录上有一把锁；程序占着记录的时候，到的包先放进待办队列，等程序放手再处理（§9）。

证据有四处。§3 把 echo 实验真跑了一遍，做了函数跟踪：10 个包的收包入口全在软中断里；其中 6 个由软中断当场处理，另外 4 个到的时候程序正占着连接记录，先进了待办队列，等程序放手时由程序自己处理（§3.6）。定时器在这条线上只挂上、撤掉，没有到点。§5 的实验里，client 的程序 close 的时候只发出去 14480 字节；0.2 秒以后，这条已经没有程序的记录又发出去 1058488 字节（1072968 减 14480），是软中断和定时器在推着它发。§14 把零窗口询问的定时器去掉以后，对方那个说窗口开了的包一丢，连接停在 524288 字节，240 秒没有动：这时没有包来，程序睡在 write 里，三个入口只剩定时器能推它，去掉就没有人推了。§11 去掉从确认里判丢包以后，丢了的 123 个包都要等重发定时器到点以后才补上，超时 75 到 79 次，数据照样传完，只是慢了约三分之一。

### §0.4 三件事放在一起

| 三件事 | 是什么 | 为什么存在 |
|---|---|---|
| 一个结构体 | 每条连接一份 `struct tcp_sock`，十二个零件是它身上的字段 | C7·进程不一定在场、C8·一台机器上很多程序：状态要放在内核里，每条连接一份 |
| 一两行判断 | 每个零件落在一个 `if` 或者一个算出来的数上 | C4·对方能收多少只有对方知道、C5·路上容量没人报、C8·一台机器上很多程序：样样有限，每一步都要问能不能 |
| 三个入口 | 程序、软中断、定时器都能改这份记录，靠一把锁排先后 | C7·进程不一定在场、C3·延迟不可预知：程序不在，连接也得往前走 |

## §1 一张极简概览图

![十二个零件，各改了哪一处](pics/05-overview.svg)

图从上到下四层：程序、内核里的连接记录、包进出的路、线上。十二个红色标签是这一篇改掉的十二处，标签上的节号就是讲它的那一节。

十二处里，八处在连接记录这一层：上排四处是连接记录本身和它身上的队列（§5、§10、§13、§9），下排四处是发送方做决定用的东西（§15、§12、§11、§14）。另外四处在包进出的路上：发出去的两处（§7、§16），收进来的两处（§8、§6）。

读后面任何一节之前，可以先在这张图上找到它的位置。

## §2 做法：一份源码，十三个内核，同一套实验跑两遍

先说结论：源码用 kernel.org 的 linux-7.0，文中引的和编出来跑的是同一份。内核一共十三个：一个不改（7.0.0-lab00），十二个各改一处（7.0.0-lab01 到 7.0.0-lab12）。每个零件的实验脚本，在没改的内核和改过的内核上各跑一遍，脚本相同。文中的源码摘录由脚本和原文件逐行比对；实验的数都能在日志里找到那一行。

![§2 这一篇是怎么做出来的](pics/05-method.svg)

图从左到右是数据走的路：源码编成内核，内核装进实验机，同一个脚本跑两遍，日志进正文。最下面一行是两道核对，分别管源码摘录和实验数字。

### §2.1 源码，和没改的那个内核

源码是 kernel.org 上的 `linux-7.0.tar.xz`（7.0 是 2026 年 4 月 12 日发布的），压缩包的 sha256 是 `bb7f6d80b387c757b7d14bb93028fcb90f793c5c0d367736ee815a100b3891f0`。文中每一段摘录上面的行号，都是这份源码里的行号。

编出来的内核和前四篇用的不是同一个。前四篇的实验跑在发行版自带的内核上（Ubuntu 的 7.0.0-38）。发行版的内核带着它自己的补丁，行号不保证和 kernel.org 的一致，也不方便改了重编。所以这一篇自己编：

| 项目 | 取值 |
|---|---|
| 编译配置 | 从发行版内核的配置出发，去掉这台虚拟机用不到的模块，配置里剩 126 项编成模块 |
| 时钟滴答 | `CONFIG_HZ=1000`，一个滴答 1 毫秒 |
| 内存页 | 4 KB |
| 默认的拥塞算法 | cubic |
| 实时抢占（PREEMPT_RT） | 没开 |
| 编译器和机器 | gcc 15.2.0，arm64 |
| 版本名 | 没改的叫 7.0.0-lab00，改过的叫 7.0.0-lab01 到 7.0.0-lab12 |

要注意一件事：这一篇的数和前四篇的数不能直接比。两个内核源码版本相同，配置不同。已经看到的一个差别：一份连接记录在发行版内核上是 2432 字节（第一篇），在自己编的内核上是 2368 字节；握到一半的记录（328 字节）和 TIME_WAIT 的小记录（280 字节）两边一样。这三个数是在 7.0.0-lab00 上从 `/proc/slabinfo` 读的，日志在 `src/exp/01-objects/logs/base-limits.log`。是哪个配置项差出这 64 字节，没有查。所以这一篇里，"没改的内核"一律指 7.0.0-lab00，对照只在 lab00 和 labNN 之间做。

### §2.2 十二个改过的内核

每个改过的内核只比 lab00 多一个补丁，补丁在 `src/patches/` 里，新增和删掉的行合起来算，最短的 3 行，最长的 10 行。十二处改在哪，见 §4。

补丁里几乎都带着一个条件：只在"不是初始网络命名空间"的连接上生效。网络命名空间是一台机器里互相隔开的几套网络，各有各的网卡、路由和连接表；机器开机时自带的那一套叫初始网络命名空间。实验在另建的三个命名空间里跑，而我连进虚拟机用的 ssh 连接在初始命名空间里。加这个条件，是为了改动只落在实验的连接上，不把操作虚拟机的那条连接也弄坏。例外是 §8：它改的是收包软中断的公用代码，那里分不出包是哪个命名空间的，改动对全机生效。

编一次完整的内核用了 242 秒（8 核的虚拟机）。之后每换一个补丁，只重编改到的那几个文件，用 37 到 56 秒。

改过的内核装进实验机以后，每次只启动一回：下一次重启会回到发行版内核。这样改动把机器弄卡死的时候，强制重启就能回来。

### §2.3 源码摘录怎么核对

每一段摘录都写成固定的样子：上面一行是 `源码`、文件名和起止行号，下面是代码块。脚本 `src/05-check-excerpts.py` 把每个代码块和源码文件里那几行逐字比对，制表符也算，差一个字符就报错。

行内提到的 `文件:行号`（只有一个行号、不带范围的）脚本不管。§5 里这样的行号有 41 处，是逐个打开源码对过的。

文中引用到的源码文件，原样放在 `src/linux-7.0/` 里，不用另外去下载。

### §2.4 实验怎么搭，怎么跑

实验机是一台 Linux 虚拟机（arm64，4 核，4 GiB 内存）。每个实验在里面建三个网络命名空间，当三台机器用：

| 命名空间 | 地址 | 角色 |
|---|---|---|
| client | 10.0.1.2 | 发起连接的一端 |
| router | 10.0.1.1 和 10.0.2.1 | 中间只做转发；延迟、丢包、限速都加在它的两个出口上 |
| server | 10.0.2.2 | 监听的一端 |

三者之间用成对的虚拟网卡（veth）连起来。这和第一篇的搭法相同。

每个零件一个目录 `src/exp/NN-名字/`，里面是 `run.sh` 和它用到的小程序。同一个脚本跑两遍：`run.sh base` 在 7.0.0-lab00 上跑，`run.sh mod` 在改过的内核上跑。日志在 `logs/` 里，`base-` 开头的是没改的内核，`mod-` 开头的是改过的。日志里 `$ ` 开头的行是实际执行的命令，`# ` 开头的行是脚本加的说明，其余是命令的原始输出；每个日志开头有 `uname -r`。最要紧的数汇总在 `logs/base-summary.txt` 和 `logs/mod-summary.txt`。

四条规矩：

1. 两种内核的日志必须出自同一版脚本。脚本改过，两边都重跑。
2. 要紧的数至少跑两遍，看稳不稳。只能说量级的数，文中写明。
3. 日志取回来以后不手改。
4. 动手之前先把预计写下来，跑完和实际对。对不上的，预计和实际两个都写进正文，再写查到的原因，或者写没有查清。

### §2.5 这样做够不着的地方

1. 用的是虚拟机和虚拟网卡，不是真的网卡。影响最大的是 §8（软中断）和 §16（网卡一侧的合并和拆分）：veth 没有硬件中断，也没有真的网卡替它拆包。这两节会写明量到的到底是什么。
2. 每处改动只在一两种负载下跑过。去掉一个判断以后坏成什么样，和负载有关：换一种负载，可能看不出坏，也可能坏得更厉害。
3. 两台实验机有时同时跑两个不同的实验，共用一台电脑的 CPU。和时间有关的数，除非写明是单独跑的，只能看量级。
4. 改动只在另建的命名空间里生效（§8 除外），和整台机器都这样改不完全一样。
5. 行内的行号没有脚本核对（§2.3）。
6. 所有实验里发包的一方都是正常的程序和正常的连接，没有自己造包、改包。影响最大的是 §9：待办队列的上限防的是不看窗口一直发的对方，这种对方没有测，测的是守着窗口发的对方能把待办队列装到多满。

## §3 echo 那次实验，顺着源码走一遍

先说结论：这一节把 echo 实验拆成 16 步，每步在 7.0 源码里找到入口函数，并用函数跟踪核对：正文列的 71 个函数里 60 个跟踪到，15 步的次序和读源码得出的一致，11 个被内联跟踪不到。10 个包里 6 个由软中断当场处理，4 个因为程序占着连接记录，进了待办队列，由程序放锁时处理，全部借的是发包程序的系统调用。客户端的连接记录在步骤 4 出生、步骤 15 销毁并换成只留 60 秒的小记录，服务端的在步骤 7 出生、步骤 16 销毁。十二个零件都出现了，待办队列用到 4 次，其余十一个的判断一次也没触发，要看它们起作用，得到后面十二节去改。

### §3.1 这条线上有什么

服务端的程序依次做 socket、bind、listen、accept、read、write、close，客户端的程序做 socket、connect、write、read、close。服务端先启动，停在 accept（第一篇 §3.2）；客户端连上去，写 hello 加换行共 6 个字节，服务端原样写回（第一篇 §3.3）；最后客户端先 close，服务端读到 0 以后也 close（第一篇 §8）。线上一共 10 个包：

| 包号 | 方向 | 标志 | 数据 | 哪一步发、哪一步收 | 第一篇的哪一段 |
|---|---|---|---|---|---|
| 1 | 客户端到服务端 | S | 0 | 步骤 4 发、步骤 5 收 | §3.3 握手 |
| 2 | 服务端到客户端 | S. | 0 | 步骤 5 发、步骤 6 收 | §3.3 握手 |
| 3 | 客户端到服务端 | . | 0 | 步骤 6 发、步骤 7 收 | §3.3 握手 |
| 4 | 客户端到服务端 | P. | 6 字节 | 步骤 10 发、步骤 11 收 | §3.3 一次收发 |
| 5 | 服务端到客户端 | . | 0 | 步骤 11 发、步骤 13 收 | §3.3 一次收发 |
| 6 | 服务端到客户端 | P. | 6 字节 | 步骤 12 发、步骤 13 收 | §3.3 一次收发 |
| 7 | 客户端到服务端 | . | 0 | 步骤 13 发、步骤 13 收 | §3.3 一次收发 |
| 8 | 客户端到服务端 | F. | 0 | 步骤 14 发、步骤 14 收 | §8 关闭 |
| 9 | 服务端到客户端 | F. | 0 | 步骤 15 发、步骤 15 收 | §8 关闭 |
| 10 | 客户端到服务端 | . | 0 | 步骤 15 发、步骤 16 收 | §8 关闭 |

标志按 tcpdump 的写法：S 是 SYN，点是 ACK，P 是 PSH，F 是 FIN。

这条线上的事分两件说。第一件，收包的入口 tcp_v4_rcv 都在软中断里。第二件，这个包是谁处理的：10 个包里，包 1、3、4、6、8、9 由软中断当场处理；包 2、5、7、10 到的时候，程序正在系统调用里占着这份连接记录，软中断只能把包挂进待办队列（记录被占着时，收到的包先排在这里），由程序自己在系统调用里放锁时处理（日志 base-summary.txt 的 tcp_add_backlog_pkts 一项）。另外，这次实验两端在同一台机器上：每个包从发出到被对端收到，都在发包程序的系统调用里、同一个 CPU 上当场跑完，软中断借的是发包程序的时间，10 个包没有一个是 ksoftirqd（内核专门跑软中断的线程）收的；三次握手整个发生在客户端 connect 这一次系统调用里。换成两台机器，对端的软中断是在对端机器上、由网卡中断引出来的，不会借发包程序的时间，哪些包进待办队列也会不一样，这一点这次没有量。定时器只挂上和撤掉，没有一个到点。两端是同一个内核里的两个网络命名空间（一台机器里互相隔开的几套网络，各有各的网卡、路由和连接表），中间的 router 是第三个，只转发包，没有连接记录。

调用链里标着（内联）的函数，在这个内核里没有独立的函数体，行号来自源码，跟踪不到；这样的函数有 11 个（日志 base-attach.log）。

![§3 十六步总图](pics/05-walk-overview.svg)

从上往下是时间，分建、握手、一次收发、关闭四段；中间一道是线上的 10 个包，两边的细带是两份连接记录从出生到销毁。

十六步一览：

| 步 | 谁在动 | 从哪个函数进来 | 连接记录上最要紧的一个变化 | 走到的零件 |
|---|---|---|---|---|
| 1 | 服务端的程序 | `__sys_socket` `net/socket.c:1742` | 新连接记录出生，sk_state 是 CLOSE | §5、§12、§13 |
| 2 | 服务端的程序 | `inet_listen` `net/ipv4/af_inet.c:238` | sk_state：CLOSE → LISTEN | §5、§6、§10 |
| 3 | 服务端的程序 | `inet_csk_wait_for_connect` `net/ipv4/inet_connection_sock.c:602` | 监听记录没变，程序睡在它的等待队列上 | §5、§9、§10 |
| 4 | 客户端的程序（connect 里，包 1 到包 3 都借它的时间） | `tcp_v4_connect` `net/ipv4/tcp_ipv4.c:222` | sk_state：CLOSE → SYN_SENT | §6、§7、§8、§9、§14 |
| 5 | 服务端一侧的软中断，借客户端 connect 的时间，当场处理 | `tcp_v4_rcv` `net/ipv4/tcp_ipv4.c:2147` | 新出现一个握到一半的记录 | §6、§7、§8、§10、§14 |
| 6 | 软中断收下，客户端的程序在 connect 里处理 | `tcp_v4_rcv` `net/ipv4/tcp_ipv4.c:2147` | sk_state：SYN_SENT → ESTABLISHED | §6、§8、§9、§12、§14 |
| 7 | 服务端一侧的软中断，借客户端 connect 的时间，当场处理 | `tcp_check_req` `net/ipv4/tcp_minisocks.c:690` | 新出现完整的连接记录，状态 ESTABLISHED | §5、§6、§8、§9、§10 |
| 8 | 服务端的程序 | `inet_accept` `net/ipv4/af_inet.c:788` | 新连接记录和新 socket 互相指上 | §5、§9、§10 |
| 9 | 客户端的程序 | `tcp_sendmsg_locked` `net/ipv4/tcp.c:1130` | 发送队列多一个容器，write_seq 加 6 | §7、§9、§13、§16 |
| 10 | 客户端的程序（write 里） | `tcp_write_xmit` `net/ipv4/tcp_output.c:2966` | 容器移到重发队列，packets_out：0 → 1 | §7、§9、§11、§12、§13、§14、§15、§16 |
| 11 | 服务端一侧的软中断，借客户端 write 的时间，当场处理 | `tcp_rcv_established` `net/ipv4/tcp_input.c:6519` | 容器进接收队列，rcv_nxt 加 6 | §6、§7、§8、§9、§11、§13、§15 |
| 12 | 服务端的程序 | `tcp_recvmsg_locked` `net/ipv4/tcp.c:2687` | copied_seq 加 6，回声进发送队列 | §7、§9、§13、§15 |
| 13 | 软中断收下包 5、6、7：包 6 当场处理，包 5、7 进待办队列由程序处理；客户端的程序读走 6 字节 | `tcp_ack` `net/ipv4/tcp_input.c:4246` | 重发队列清空，packets_out 回到 0 | §6、§7、§8、§9、§11、§12、§13、§14 |
| 14 | 客户端的程序 close，服务端一侧的软中断借它的时间当场处理包 8，服务端的程序读到 0 | `tcp_close` `net/ipv4/tcp.c:3347` | sk_state：ESTABLISHED → FIN_WAIT1 | §5、§6、§7、§8、§9、§14、§15 |
| 15 | 服务端的程序 close，客户端一侧的软中断借它的时间当场处理包 9 | `tcp_fin` `net/ipv4/tcp_input.c:4947` | 客户端的连接记录销毁，换成小记录 | §5、§6、§8、§14、§15 |
| 16 | 软中断收下包 10，服务端的程序在 close 里处理 | `tcp_rcv_state_process` `net/ipv4/tcp_input.c:7170` | sk_state：LAST_ACK → CLOSE，销毁 | §5、§6、§8、§9、§14 |

### §3.2 建：服务端准备好（步骤 1 到 3）

这一段只有服务端的程序在动，没有包发出。做成的事：造出 file、socket、连接记录三个对象并互相指上，占住端口并把连接记录登记成等连接的，最后睡在 accept 里。服务端的连接记录从 CLOSE 变成 LISTEN。

![§3 建：服务端准备好](pics/05-walk-1-setup.svg)

图上三张卡片是步骤 1 到 3，紫色小卡片是这一步改的字段，右上角的标签是走到的零件。

#### 步骤 1：服务端 socket()：建出三个对象

服务端的程序在系统调用里，对应第一篇 S03 的 socket 那一行，没有包。

```
__sys_socket              net/socket.c:1742
  __sock_create           net/socket.c:1534
    inet_create           net/ipv4/af_inet.c:260
      sk_alloc            net/core/sock.c:2296
      sock_init_data      net/core/sock.c:3767
```

源码 `net/core/sock.c:3706-3715`：

```c
	sk->sk_state		=	TCP_CLOSE;
	sk->sk_use_task_frag	=	true;
	sk_set_socket(sk, sock);

	sock_set_flag(sk, SOCK_ZAPPED);

	if (sock) {
		sk->sk_type	=	sock->type;
		RCU_INIT_POINTER(sk->sk_wq, &sock->wq);
		sock->sk	=	sk;
```

这几行在 sock_init_data 里：连接记录先是 CLOSE 状态，然后和 socket 互相指上，等待队列用 socket 自带的那个。分成三个对象，是因为 C7·进程不一定在场：file 随 fd 和进程走，连接记录要在程序走了以后继续重发、接对方的结束包，所以寿命要和 file 分开，步骤 14 到 16 能看到它们各在哪里结束。

连接记录上变了：新出生的记录里，sk_state 是 CLOSE，重发超时（icsk_rto）是 1 秒，拥塞窗口的初值是 10 个包；fd、file、socket、连接记录一路互相指上。这时没有包发出，也没进任何查找表。

走到的零件：§5 两个对象（三个对象的建立和互相指向）；§12 拥塞窗口（只是设了初值 10，握手完成时还会再设一次）；§13 两个缓冲区（发送和接收缓冲区上限的初值）。

#### 步骤 2：服务端 bind() 和 listen()：占住端口，登记成等连接的

服务端的程序在系统调用里，对应 S03 的 bind、listen 两行，没有包。

```
inet_bind                 net/ipv4/af_inet.c:473
  __inet_bind             net/ipv4/af_inet.c:479
    inet_csk_get_port     net/ipv4/inet_connection_sock.c:501
inet_listen               net/ipv4/af_inet.c:238
  inet_csk_listen_start   net/ipv4/inet_connection_sock.c:1322
    inet_hash             net/ipv4/inet_hashtables.c:781
```

源码 `net/ipv4/inet_connection_sock.c:1342-1348`：

```c
	inet_sk_state_store(sk, TCP_LISTEN);
	err = sk->sk_prot->get_port(sk, inet->inet_num);
	if (!err) {
		inet->inet_sport = htons(inet->inet_num);

		sk_dst_reset(sk);
		err = sk->sk_prot->hash(sk);
```

状态先改成 LISTEN，再占端口，最后放进监听表，所以握手包找得到这份记录的时候，端口已经占好了。因为握手要排队，队列不能无限长（C8·一台机器上很多程序，内存是大家的），listen 要程序给一个数，内核再用可调项 somaxconn 封顶，存在 sk_max_ack_backlog 里，步骤 5、7 会用到它。

连接记录上变了：sk_state 从 CLOSE 变成 LISTEN；端口 9000 登记进端口表；sk_max_ack_backlog 设成 16（echo_server 传的数）；握完等 accept 的队列是空的，sk_ack_backlog 是 0；这份记录放进监听表，不放进连接表。

走到的零件：§10 握手排队（两个计数和握完等 accept 的队列在这里出生，还没有人用）；§6 包找连接记录（监听表和连接表是两张表，这份记录进了监听表）；§5 两个对象（同一份连接记录，状态从 CLOSE 变 LISTEN）。

#### 步骤 3：服务端 accept()：队列空，睡下

服务端的程序在系统调用里，对应 S03 最后一行：accept 没有返回值。

```
__sys_accept4             net/socket.c:2037
  do_accept               net/socket.c:1951
    inet_accept           net/ipv4/af_inet.c:788
      inet_csk_accept     net/ipv4/inet_connection_sock.c:650
        inet_csk_wait_for_connect  net/ipv4/inet_connection_sock.c:602
```

源码 `net/ipv4/inet_connection_sock.c:622-628`：

```c
	for (;;) {
		prepare_to_wait_exclusive(sk_sleep(sk), &wait,
					  TASK_INTERRUPTIBLE);
		release_sock(sk);
		if (reqsk_queue_empty(&icsk->icsk_accept_queue))
			timeo = schedule_timeout(timeo);
		sched_annotate_sleep();
```

循环里每一轮：把自己登记进监听记录的等待队列、放锁、队列还是空就睡、醒来再拿锁。登记用的是独占方式，一个连接来只叫醒一个等 accept 的程序。放锁很要紧：程序睡着的时候包到了，软中断要能直接处理，不能被睡着的程序挡着（步骤 7 会用到）。

连接记录上变了：监听记录上没有字段变。变的是程序：它登记进监听记录的等待队列，任务状态改成可中断的睡眠；握完等 accept 的队列还是空的。

走到的零件：§10 握手排队（判断队列是不是空）；§9 一把锁和待办队列（睡前放锁，软中断才能直接处理包）；§5 两个对象（accept 先备好新的 file 和 socket，它们这时还没有连接记录）。

### §3.3 握手：三个包（步骤 4 到 8）

这一段是包 1（SYN）、包 2（SYN-ACK）、包 3（ACK）。客户端的连接记录从 CLOSE 经 SYN_SENT 到 ESTABLISHED；服务端先有一个握到一半的记录，包 3 到了才有完整的连接记录；最后服务端的程序从 accept 返回，睡在 read 里。结束时两端都是 ESTABLISHED。三次握手整个发生在客户端 connect 这一次系统调用里，三个包的收发都借它的时间。

![§3 握手：三个包](pics/05-walk-2-handshake.svg)

图上橙色箭头是 10 个包里的前 3 个，灰色虚线是软中断叫醒睡着的程序。

#### 步骤 4：客户端 connect()：发出包 1

客户端的程序在系统调用里，对应第一篇 §3.3 的 connect 和包 1。包 1 到包 3 的收发都在这一次 connect 里完成（日志 base-steps.txt）。客户端的 socket() 同步骤 1，这里不重复。

```
__inet_stream_connect       net/ipv4/af_inet.c:632
  tcp_v4_connect            net/ipv4/tcp_ipv4.c:222
    inet_hash_connect       net/ipv4/inet_hashtables.c:1231
    tcp_connect             net/ipv4/tcp_output.c:4296
      tcp_transmit_skb      net/ipv4/tcp_output.c:1708（内联）
  inet_wait_for_connect     net/ipv4/af_inet.c:604（内联）
```

源码 `net/ipv4/tcp_ipv4.c:306-307`：

```c
	tcp_set_state(sk, TCP_SYN_SENT);
	err = inet_hash_connect(tcp_death_row, sk);
```

先把状态改成 SYN_SENT，再选本端端口并把这份记录放进连接表，然后才发 SYN。放进表在发包之前，因为对方回的包要靠这张表找到这份记录。SYN 和数据包一样：因为 C1·发包带上指纹，SYN 丢了没人通知，所以 SYN 占一个编号，包的容器留在重发队列里当底稿，并挂上重发定时器，没人回就按 icsk_rto 重发。程序随后留在 connect 里等握手完成。

连接记录上变了：sk_state 从 CLOSE 变成 SYN_SENT；本端端口是内核挑的（范围是 32768 到 60999，第一篇 §2.2；第一篇那次挑到 41728，这一篇跟踪的三遍是 48430、46304、50604）；write_seq 取随机的起始编号，SYN 占一个编号所以加 1；重发队列里多了带 SYN 的容器，packets_out 是 1，重发定时器挂上，初始时长是常量 1 秒；挂的确实是重发定时器：步骤 6 处理包 2 时读到 icsk_pending 是 1（ICSK_TIME_RETRANS），三遍都是。

走到的零件：§6 包找连接记录（这份记录在发 SYN 之前放进了连接表）；§14 连接身上的定时器（第一次挂上重发定时器）；§7 包的容器（SYN 也是一个包的容器，放进重发队列）；§8 三个入口（发 SYN 在程序自己的时间里）；§9 一把锁和待办队列（connect 里程序占着这份记录；等握手完成要放锁，放锁时才处理待办队列里的包，见步骤 6）。

#### 步骤 5：服务端一侧的软中断收到包 1，记一个握到一半的记录，回包 2

服务端一侧的软中断，对应包 1 到达、包 2 发出（第一篇 §3.3）。借的是客户端 connect 系统调用的时间，同一个 CPU，不是 ksoftirqd，包 1 当场处理。包是 router 的网卡通过 veth 交过来的，走普通的收包队列（enqueue_to_backlog 再到 process_backlog），veth 自己的收包函数 veth_poll 三遍里一次都没被调到，这对 veth 的 GRO 是关的（日志 base-summary.txt 的 q1 各项、base-env.log）。

```
net_rx_action             net/core/dev.c:7890
  process_backlog         net/core/dev.c:6623
    ip_local_deliver      net/ipv4/ip_input.c:250
      tcp_v4_rcv          net/ipv4/tcp_ipv4.c:2147
        __inet_lookup_listener  net/ipv4/inet_hashtables.c:462
        tcp_v4_do_rcv     net/ipv4/tcp_ipv4.c:1859
          tcp_conn_request  net/ipv4/tcp_input.c:7640
            tcp_v4_send_synack  net/ipv4/tcp_ipv4.c:1182
```

源码 `net/ipv4/tcp_input.c:7793-7801`：

```c
		    unlikely(!inet_csk_reqsk_queue_hash_add(sk, req))) {
			reqsk_free(req);
			dst_release(dst);
			return 0;
		}
		af_ops->send_synack(sk, dst, &fl, req, &foc,
				    !want_cookie ? TCP_SYNACK_NORMAL :
						   TCP_SYNACK_COOKIE,
				    skb);
```

查表先查连接表，没有，再按监听地址查监听表，找到步骤 2 登记的那份（跟踪查监听表那个函数只能用 kprobe，它没有 fentry 的登记，命中的位置是对的，日志 base-attach.log）。监听记录这时只建一个握到一半的记录（request_sock），先放进连接表，再回 SYN-ACK；建之前判断了两处排队，都没满。源码里没有写先放表再发包的理由，也没有写只建小记录的理由；第三篇 §4.2 对后一点的解释是：第一个包谁都能发、来源地址可以伪造，每来一个就建 2368 字节的连接记录会把内存耗光（C6·两端只能靠包对齐状态），而握到一半的记录只有 328 字节（2368 是这一篇自己编的内核上的大小，第一篇在发行版内核上读到的是 2432，见 §2.1）。

连接记录上变了：新出现的是握到一半的记录，不是完整的连接记录；它的状态是 TCP_NEW_SYN_RECV，记着客户端的起始编号和服务端自己的起始编号，自带一个给 SYN-ACK 重发用的定时器，放在连接表里。监听记录上握到一半的计数 qlen 加 1，sk_ack_backlog 不变（握完才加）。

走到的零件：§6 包找连接记录（连接表查不到、监听表查到；握到一半的记录放进连接表）；§8 三个入口（整条接收路径在软中断里，借客户端 connect 的时间）；§10 握手排队（两处上限各判断了一次，都没满；qlen 加 1）；§7 包的容器（SYN 和 SYN-ACK 各是一个容器）；§14 连接身上的定时器（握到一半的记录自带 SYN-ACK 的重发定时器）。

#### 步骤 6：客户端一侧的软中断收下包 2，客户端的程序在 connect 里处理它，变成 ESTABLISHED，回包 3

对应包 2 到达、包 3 发出。软中断借的是客户端自己 connect 系统调用的时间；包 2 到的时候，客户端的程序正在 connect 里占着这份连接记录，所以 tcp_v4_rcv 把包挂进待办队列就结束了，不当场处理（日志 base-steps.txt 的包表：包 2 的窗口里没有 tcp_v4_do_rcv，有 tcp_add_backlog）。

```
（收包的公共路径，同步骤 5，到 tcp_v4_rcv，在软中断里）
tcp_v4_rcv                  net/ipv4/tcp_ipv4.c:2147
  tcp_add_backlog           net/ipv4/tcp_ipv4.c:1973
（客户端的程序在 connect 里放锁时调到，不在软中断里）
tcp_v4_do_rcv               net/ipv4/tcp_ipv4.c:1859
  tcp_rcv_synsent_state_process  net/ipv4/tcp_input.c:6872（内联）
    tcp_ack                 net/ipv4/tcp_input.c:4246
    tcp_finish_connect      net/ipv4/tcp_input.c:6753
```

源码 `net/ipv4/tcp_ipv4.c:2318-2323`：

```c
	if (!sock_owned_by_user(sk)) {
		ret = tcp_v4_do_rcv(sk, skb);
	} else {
		if (tcp_add_backlog(sk, skb, &drop_reason))
			goto discard_and_relse;
	}
```

tcp_v4_rcv 先看程序有没有占着这份记录：占着，就走第二个分支，把包挂进待办队列，程序放锁时再处理。这次占着它的是 connect（日志没有直接记下谁占着，是从处理包 2 的 tcp_v4_do_rcv 出现在同一个 comm、不在软中断里、紧跟 __release_sock 推出来的，见 §3.6）。放锁以后依次处理：SYN-ACK 确认了 SYN，SYN 的底稿从重发队列删掉，重发定时器撤掉；状态改成 ESTABLISHED；随后回第三个包。这些都是程序在系统调用里做的，不是软中断。

连接记录上变了：sk_state 从 SYN_SENT 变成 ESTABLISHED；rcv_nxt 取服务端起始编号加 1；重发队列清空，packets_out 回到 0；拥塞窗口设成 10 个包。

走到的零件：§6 包找连接记录（步骤 4 放进表的记录在这里被查到）；§9 一把锁和待办队列（tcp_v4_rcv 判断程序占着这份记录，包 2 进待办队列，程序放锁时处理）；§12 拥塞窗口（握手完成时设成起步值 10）；§14 连接身上的定时器（SYN 的重发定时器撤掉）；§8 三个入口（收包的入口在软中断里，借客户端 connect 的时间；处理在程序的时间里）。

#### 步骤 7：服务端一侧的软中断收到包 3，建出连接记录，挂进握完等 accept 的队列，叫醒 accept

服务端一侧的软中断，对应包 3 到达，这一步不发包；借的是客户端 connect 的时间，包 3 当场处理（在 tcp_check_req 里处理，没有经过 tcp_v4_do_rcv）；服务端的程序还睡在 accept 里。

```
（收包的公共路径，同步骤 5，到 tcp_v4_rcv）
tcp_v4_rcv                   net/ipv4/tcp_ipv4.c:2147
  tcp_check_req              net/ipv4/tcp_minisocks.c:690
    tcp_v4_syn_recv_sock     net/ipv4/tcp_ipv4.c:1702
      inet_ehash_nolisten    net/ipv4/inet_hashtables.c:742
    inet_csk_complete_hashdance  net/ipv4/inet_connection_sock.c:1407
```

源码 `net/ipv4/tcp_minisocks.c:1003-1007`：

```c
	if (!sock_owned_by_user(child)) {
		reason = tcp_rcv_state_process(child, skb);
		/* Wakeup parent, send SIGIO */
		if (state == TCP_SYN_RECV && child->sk_state != state)
			READ_ONCE(parent->sk_data_ready)(parent);
```

新记录的下一个要收的编号取客户端起始编号加 1，握手在这里对齐（C6·两端只能靠包对齐状态）。同一个包再喂给新记录走一遍收包处理，状态从 SYN_RECV 变成 ESTABLISHED，才叫醒睡在监听记录上的 accept（上面几行）。新记录放进连接表、顶替握到一半的记录的，是 inet_ehash_nolisten；第三篇 §4.2 说是 inet_csk_complete_hashdance 挂进去的，这一句写得不准，以这里为准，后者做的是把握到一半的记录从统计里去掉、把新记录挂进握完等 accept 的队列。

连接记录上变了：服务端出现一份完整的连接记录，sk_state 先是 SYN_RECV，随即变成 ESTABLISHED，rcv_nxt 是客户端起始编号加 1，这时它还没有 socket 和 file。连接表里握到一半的记录的位置换成了这份新记录；监听记录上 qlen 减 1，sk_ack_backlog 加 1，新记录挂在握完等 accept 的队列尾部。

走到的零件：§5 两个对象（用 sk_clone 把监听记录复制成新的连接记录，这时还没有 socket 和 file）；§6 包找连接记录（新记录顶替连接表里的小记录）；§10 握手排队（挂进握完的队列，sk_ack_backlog 加 1；挂之前再判断了一次队列满没满，没满）；§9 一把锁和待办队列（tcp_child_process 判断程序有没有占着新记录，没占）；§8 三个入口（整条在软中断里，借客户端 connect 的时间）。

#### 步骤 8：服务端的程序 accept() 返回，随后 read() 睡下

服务端的程序被步骤 7 叫醒，在系统调用里，对应第一篇 §3.3 的 accept 返回 4 号 fd，和 read 等了 1.002640 秒。

```
inet_accept              net/ipv4/af_inet.c:788
  inet_csk_accept        net/ipv4/inet_connection_sock.c:650
  __inet_accept          net/ipv4/af_inet.c:762
    sock_graft           include/net/sock.h:2132（内联）
tcp_recvmsg_locked       net/ipv4/tcp.c:2687
  sk_wait_data           net/core/sock.c:3257
```

源码 `include/net/sock.h:2136-2138`：

```c
	rcu_assign_pointer(sk->sk_wq, &parent->wq);
	parent->sk = sk;
	sk_set_socket(sk, parent);
```

accept 醒来后先从握完等 accept 的队列头取出步骤 7 挂上的记录，sk_ack_backlog 减 1；然后把这份连接记录和事先备好的 socket 互相指上（上面三行），新 file 放进 fd 表，得到 4 号。三个对象到这里才连成一串：fd 4、file、socket、连接记录。接着服务端调 read，接收队列是空的，放掉锁睡下；三遍里这第一次 read 都睡在这里（日志 base-summary.txt 的 run1_server_first_read_slept 等三项）。睡着时到的包由软中断直接处理，步骤 11 的包 4 就是。

连接记录上变了：新连接记录的 sk_socket 指向新 socket，sk_wq 换成 socket 自带的等待队列；监听记录的 sk_ack_backlog 减 1，握完的队列回到空；服务端的程序登记进新连接记录的等待队列，睡在 read 里。

走到的零件：§5 两个对象（三个对象到这里连成一串，握到一半的小记录最后一个引用放掉）；§10 握手排队（从握完的队列取出，这条线上两处排队都没满过）；§9 一把锁和待办队列（read 睡前放锁，睡着时软中断可以直接处理包）。

### §3.4 一次收发：四个包（步骤 9 到 13）

这一段是包 4（hello，6 字节）、包 5（对它的确认）、包 6（回声，6 字节）、包 7（对回声的确认）。数据先拷进内核，排进发送队列，发出去的是副本，原件留作底稿，确认回来才删。结束时两端都是 ESTABLISHED，两端的发送队列、重发队列、接收队列都是空的，发包时挂的定时器都撤掉了。

![§3 一次收发：四个包](pics/05-walk-3-data.svg)

图上橙色箭头是包 4 到包 7，每一步的紫色小卡片是那一步改的队列和计数。

#### 步骤 9：客户端 write()：数据拷进内核，排进发送队列

客户端的程序在系统调用里，对应第一篇 §3.3 的 write 返回 6，这时还没有包发出。

```
sock_write_iter          net/socket.c:1175
  inet_sendmsg           net/ipv4/af_inet.c:858
    tcp_sendmsg          net/ipv4/tcp.c:1460
      tcp_sendmsg_locked net/ipv4/tcp.c:1130
        tcp_push         net/ipv4/tcp.c:751
```

源码 `net/ipv4/tcp.c:1261-1262`：

```c
			if (!sk_stream_memory_free(sk))
				goto wait_for_space;
```

拷贝之前先问发送缓冲区有没有地方，没有就跳到 wait_for_space 睡下，write 被挡住就是在这里；这次有地方，通过。有地方就新开一个包的容器，接到发送队列尾巴上，把 6 个字节从程序的内存拷进内核的页里。必须先拷：因为 C7·进程不一定在场，程序 write 返回后可以改掉或释放这块内存，甚至退出，内核之后要重发，得有自己的一份底稿（C1·发包带上指纹）。

连接记录上变了：发送队列（sk_write_queue）尾部多了一个容器，数据在页里，容器的序号范围是 write_seq 到 write_seq 加 6；write_seq 加 6；发送缓冲区已用的数 sk_wmem_queued 加上这个容器占的内存。还没有包发出，程序仍占着这份记录。

走到的零件：§7 包的容器（容器的线性区只给各层的头留位置，数据在页里，容器接进发送队列）；§13 两个缓冲区（发送缓冲区还有没有地方，有，通过）；§16 网卡一侧的合并和拆分（算出一个包最多装多少字节）；§9 一把锁和待办队列（这一整段程序占着这份记录，期间到的包要进待办队列；这一步里还没有包到）。

#### 步骤 10：客户端 write 的后半：过几道检查，发出包 4，挂定时器

客户端的程序还在 write 里，对应包 4（P. seq 1:7）。包经 veth 进 router 的收包队列，同步骤 5（日志 base-summary.txt 的 q1 各项）。

```
tcp_push                      net/ipv4/tcp.c:751
  __tcp_push_pending_frames   net/ipv4/tcp_output.c:3237
    tcp_write_xmit            net/ipv4/tcp_output.c:2966
      tcp_cwnd_test           net/ipv4/tcp_output.c:2303（内联）
      tcp_nagle_test          net/ipv4/tcp_output.c:2337（内联）
      tcp_transmit_skb        net/ipv4/tcp_output.c:1708（内联）
        ip_queue_xmit         net/ipv4/ip_output.c:546
          veth_xmit           drivers/net/veth.c:347
```

源码 `net/ipv4/tcp_output.c:3024-3035`：

```c
		tso_segs = tcp_set_skb_tso_segs(skb, mss_now);

		if (unlikely(!tcp_snd_wnd_test(tp, skb, mss_now))) {
			is_rwnd_limited = true;
			break;
		}

		if (tso_segs == 1) {
			if (unlikely(!tcp_nagle_test(tp, skb, mss_now,
						     (tcp_skb_is_last(sk, skb) ?
						      nonagle : TCP_NAGLE_PUSH))))
				break;
```

一个包发出之前要过几道检查：拥塞窗口还有没有额度（C5·路上容量没人报）、对方窗口放不放得下（C4·对方能收多少只有对方知道）、小包合并的判断（这一道就是上面摘录里的 nagle 那一行）。这次一个容器只带 6 字节，只算一个包，三道都通过。调用链里 tcp_cwnd_test、tcp_nagle_test、tcp_transmit_skb 三行被内联，是按源码画的；跟踪到的是它们外面的 tcp_write_xmit，和里面有函数体的 __tcp_transmit_skb（日志 base-attach.log）。发出去的不是队列里的原件，而是克隆出来的副本；副本到了网卡就释放，原件留在重发队列里当底稿，直到确认回来（C1·发包带上指纹）。发完以后 packets_out 从 0 变成 1，挂上定时器：实测挂的是试探定时器，不是重发定时器，tcp_write_xmit 返回时读到 icsk_pending 是 5（ICSK_TIME_LOSS_PROBE），三遍都是（日志 base-summary.txt 的 q2 各项）；决定它的 tcp_schedule_loss_probe 被内联进了 tcp_write_xmit。这个 5 是发完包 4、处理包 5 之前的状态。后面三次发包（包 6、包 8、包 9）tcp_write_xmit 返回时读到的也是 5，三遍都是（日志 base-trace.log 里 tcp_write_xmit< 的四行）。试探和重发用的是同一个定时器（sk->tcp_retransmit_timer），是哪一种由 icsk_pending 记着；确认回来以后它是在 tcp_rearm_rto 里撤掉的（步骤 13），撤完以后的 icsk_pending 没有读。发包 4 的这次 write 里，服务端一侧的软中断借它的时间当场收下包 4、回出包 5（步骤 11）；包 5 回到客户端时，客户端的程序还在 write 里占着这份记录，所以包 5 挂进待办队列，write 放锁时才处理（步骤 13）。

连接记录上变了：snd_nxt 前进到这个容器的末尾编号；容器从发送队列移到重发队列，发出去的是副本；packets_out 从 0 变成 1，挂上的是试探定时器。write 返回 6，这时包刚离开客户端，对方有没有收到，write 不知道。

走到的零件：§7 包的容器（克隆：发出去的是副本，原件留作底稿）；§12 拥塞窗口（额度的检查，通过）；§15 小包合并和延迟确认（小包合并的判断，通过：这时没有没确认的包在路上）；§16 网卡一侧的合并和拆分（一个容器算一个包，大容器的拆分没有走到）；§14 连接身上的定时器（发完包 4 挂的是试探定时器，不是重发定时器）；§11 重发的两条路（试探定时器是发包之后、超时之前的那一条的入口，发完包 4 挂的就是它）；§13 两个缓冲区（副本记在发送这一头的一个计数上，原件记在另一个计数上）；§9 一把锁和待办队列（write 占着这份记录，包 5 在 write 还没放锁时到了，进待办队列，放锁时处理）。

#### 步骤 11：服务端一侧的软中断收到包 4：挂进接收队列，叫醒 read，回包 5

服务端一侧的软中断，对应包 4 到达、包 5 发出；借的是客户端 write 系统调用的时间，当场处理。服务端的程序睡在 read 里，没有占着这份记录。第三篇 §6.2 量过这一段。

```
（收包的公共路径，同步骤 5，到 tcp_v4_rcv）
tcp_v4_rcv               net/ipv4/tcp_ipv4.c:2147
  tcp_v4_do_rcv          net/ipv4/tcp_ipv4.c:1859
    tcp_rcv_established  net/ipv4/tcp_input.c:6519
      tcp_data_queue     net/ipv4/tcp_input.c:5627
        tcp_queue_rcv    net/ipv4/tcp_input.c:5552
      tcp_send_ack       net/ipv4/tcp_output.c:4507
```

源码 `net/ipv4/tcp_input.c:5561-5565`：

```c
	tcp_rcv_nxt_update(tcp_sk(sk), TCP_SKB_CB(skb)->end_seq);
	if (!eaten) {
		tcp_add_receive_queue(sk, skb);
		skb_set_owner_r(skb, sk);
	}
```

tcp_v4_rcv 先看程序有没有占着这份记录（步骤 6 摘录的那个判断）：服务端的程序睡在 read 里，没占，当场处理。处理时 rcv_nxt 往前挪 6，容器挂进接收队列（上面几行），叫醒睡着的 read。确认号取的是 rcv_nxt，确认的是到了内核的接收队列，不是程序读到了。跟踪到的是慢路：tcp_rcv_established 调 tcp_data_queue，再调 tcp_queue_rcv；包 6 也是慢路，连纯确认的包 5 也调了 tcp_data_queue；为什么走慢路，没有查清（日志 base-summary.txt 的 q4 各项）。确认当场发：tcp_send_ack 在包 4 的同一次 tcp_rcv_established 里被调到，tcp_send_delayed_ack 一次也没调（q5 各项）。

连接记录上变了：rcv_nxt 加 6；接收队列多了一个容器；延迟确认的时限设成最小值，确认当场发出，包 5 的确认号是 7。

走到的零件：§6 包找连接记录（连接表里查到步骤 7 建的记录）；§8 三个入口（整条在软中断里，借客户端 write 的时间）；§9 一把锁和待办队列（判断程序有没有占着，这次没占，没走待办队列；包 5 到客户端时才占着，见步骤 13）；§7 包的容器（容器从网卡一路传到接收队列，没有再拷数据）；§13 两个缓冲区（接收内存的计数 sk_rmem_alloc 加上这个容器）；§15 小包合并和延迟确认（延迟确认没走，因为快确认当场发）；§11 重发的两条路（tcp_ack 是从确认里发现丢包的入口，这次确认里没有新东西，没进）。

#### 步骤 12：服务端 read 返回 6，把 hello 写回去，再调 read 睡下

服务端的程序被步骤 11 叫醒，在系统调用里，对应 read 返回 6 和 write 返回 6；包 6 发出。第一个 read 在步骤 8 就进了 tcp_recvmsg_locked 并睡在里面，这里是它被叫醒后继续，真正新进入的是回声之后第二次 read；所以跟踪里 tcp_sendmsg_locked 先于本步的 tcp_recvmsg_locked 出现（日志 base-steps.txt 的步骤 12）。

```
tcp_recvmsg_locked    net/ipv4/tcp.c:2687
  tcp_eat_recv_skb    net/ipv4/tcp.c:1629（内联）
tcp_sendmsg_locked    net/ipv4/tcp.c:1130
  （发数据的路径，同步骤 9、10，发出包 6）
```

源码 `net/ipv4/tcp.c:2908-2909`：

```c
		WRITE_ONCE(*seq, *seq + used);
		copied += used;
```

read 醒来后在接收队列里按 copied_seq 找到容器，把 6 个字节拷进程序的内存，copied_seq 前进 6，读完的容器从接收队列摘下释放。copied_seq 是程序读到哪了，rcv_nxt 是内核收到哪了，是两个字段，这次相等。接着服务端把 6 个字节 write 回去，路径同步骤 9、10；包 6 的确认号也是 7，所以它既带数据，又带对包 4 的确认。然后服务端再调 read，睡下。

连接记录上变了：copied_seq 加 6；接收队列空了，接收内存计数减回去；回声的 6 个字节进发送队列再进重发队列，write_seq 和 snd_nxt 各加 6，packets_out 是 1，挂上的也是试探定时器（tcp_write_xmit 返回时 icsk_pending 是 5）。

走到的零件：§7 包的容器（容器在接收这一头的结局：数据拷给程序后释放）；§9 一把锁和待办队列（write 回声时占着这份记录，包 7 在这期间到了，进待办队列，write 放锁时处理，见步骤 13）；§13 两个缓冲区（接收内存计数减回去）；§15 小包合并和延迟确认（回声是回复，确认被它捎带；一问一答的计数加 1）。

#### 步骤 13：包 5 和包 6 到客户端，删底稿，回包 7；包 7 到服务端

对应包 5、包 6、包 7 到达，包 7 发出。包 5 到客户端时，客户端的程序正在 write 里占着这份记录，所以进待办队列，由客户端的程序在 write 放锁时处理；包 6 借的是服务端 write 的时间，当场处理并当场回出包 7；包 7 到服务端时，服务端的程序正在 write 里占着记录，进待办队列，由服务端的程序在 write 放锁时处理。客户端的程序在 write 返回后调 read，读走 6 个字节：三遍里两遍是先睡下、被包 6 叫醒，一遍是进去时包 6 已经在接收队列里，没睡（三份 base-trace 日志里 echo_client 的 sk_wait_data：两份有，一份没有）。第三篇 §6.6 量过这一段。

```
（收包的公共路径，同步骤 5，到 tcp_v4_rcv）
tcp_rcv_established              net/ipv4/tcp_input.c:6519
  tcp_ack                        net/ipv4/tcp_input.c:4246
    tcp_clean_rtx_queue          net/ipv4/tcp_input.c:3602（内联）
```

源码 `net/ipv4/tcp_input.c:3694-3698`：

```c
		next = skb_rb_next(skb);
		if (unlikely(skb == tp->retransmit_skb_hint))
			tp->retransmit_skb_hint = NULL;
		tcp_highest_sack_replace(sk, skb, next);
		tcp_rtx_queue_unlink_and_free(skb, sk);
```

包 5 是纯确认，下面这些是客户端的程序在 write 里放锁时做的，不在软中断里：tcp_ack 清理重发队列，把已被确认的容器摘下释放，这就是第三篇 §6.6 里发送队列清空的那一步。摘完后 packets_out 是 0，发包 4 时挂上的定时器撤掉（跟踪里 tcp_ack 之后紧跟着 tcp_rearm_rto，按源码 packets_out 是 0 时它把定时器撤掉）；还量了一次往返时间（C3·延迟不可预知），拥塞窗口按确认到的包数涨一点。包 6 带 6 字节数据，走和步骤 11 相同的路：rcv_nxt 加 6，挂进接收队列，客户端的程序要是睡在 read 里就叫醒它，当场回包 7。服务端的程序在自己的 write 里放锁时处理包 7，同样删掉它那份回声的底稿、撤掉定时器。

连接记录上变了：客户端的 snd_una 前进到 write_seq，重发队列清空，packets_out 回到 0，定时器撤掉，往返时间的估计 srtt_us 和 icsk_rto 随样本更新；rcv_nxt 加 6，接收队列进一个出一个。服务端的 snd_una、重发队列、packets_out 和定时器同样回到空。

走到的零件：§7 包的容器（原件在确认到了以后才释放）；§11 重发的两条路（tcp_ack 里发现丢包的入口 tcp_fastretrans_alert，这次确认不可疑，没进）；§12 拥塞窗口（tcp_cong_control 在确认处理里按新确认的包数涨窗口）；§13 两个缓冲区（发送缓冲区已用的数减回去，write 如果正等缓冲区会在这里被叫醒，这次没有人在等）；§14 连接身上的定时器（发包时挂的定时器撤掉）；§6、§8（同步骤 11）；§9 一把锁和待办队列（包 5、7 到的时候程序占着记录，进待办队列，程序放锁时处理；包 6 当场处理）。

### §3.5 关闭：三个包（步骤 14 到 16）

这一段是包 8（客户端的 FIN）、包 9（服务端的 FIN，同时确认包 8）、包 10（客户端的确认）。file 和 socket 在各自那一端 close 的系统调用里就没了。客户端的连接记录在 close 以后没有程序，靠软中断收包完成收尾；服务端的连接记录在服务端程序 close 的系统调用里销毁（包 10 进待办队列，close 放锁时处理）。结束时客户端的连接记录换成一份只留 60 秒的小记录，服务端的连接记录销毁，只剩监听的那一份。

![§3 关闭：三个包](pics/05-walk-4-close.svg)

图上两份连接记录各画了一条状态线：客户端 ESTABLISHED、FIN_WAIT1、FIN_WAIT2、TIME_WAIT，服务端 ESTABLISHED、CLOSE_WAIT、LAST_ACK、CLOSE。

#### 步骤 14：客户端 close()，发出包 8；服务端一侧的软中断收到它，read 返回 0

先是客户端的程序走到发出包 8（F.），再是服务端一侧的软中断借客户端 close 的时间当场收下它，最后服务端的 read 返回 0，对应第一篇 §8 的第一个包。从 close 系统调用到 file 的 release 这一段在 VFS 里，不在这次读的源码范围内，下面从 tcp_close 开始。

```
tcp_close                  net/ipv4/tcp.c:3347
  __tcp_close              net/ipv4/tcp.c:3175
    tcp_close_state        net/ipv4/tcp.c:3092（内联）
    tcp_send_fin           net/ipv4/tcp_output.c:3803
    sock_orphan            include/net/sock.h:2123（内联）
（服务端一侧的软中断，收包的公共路径同步骤 5，到 tcp_v4_rcv）
tcp_v4_do_rcv              net/ipv4/tcp_ipv4.c:1859
  tcp_rcv_established      net/ipv4/tcp_input.c:6519
    tcp_data_queue         net/ipv4/tcp_input.c:5627
      tcp_fin              net/ipv4/tcp_input.c:4947
```

源码 `net/ipv4/tcp_input.c:4953-4961`：

```c
	WRITE_ONCE(sk->sk_shutdown, sk->sk_shutdown | RCV_SHUTDOWN);
	sock_set_flag(sk, SOCK_DONE);

	switch (sk->sk_state) {
	case TCP_SYN_RECV:
	case TCP_ESTABLISHED:
		/* Move to CLOSE_WAIT */
		tcp_set_state(sk, TCP_CLOSE_WAIT);
		inet_csk_enter_pingpong_mode(sk);
```

close 默认不等对方：先把状态从 ESTABLISHED 改成 FIN_WAIT1 并发出 FIN（包 8），随后连接记录和 socket、等待队列的联系断掉，标上 SOCK_DEAD。从这一刻起没有 fd、没有 file、没有 socket，连接记录自己留下，靠软中断收包、靠定时器重发（C7·进程不一定在场）。服务端一侧收到包 8，这时服务端还是 ESTABLISHED，所以走的是 tcp_rcv_established，再进 tcp_fin，状态改成 CLOSE_WAIT，标上对方不会再发了，服务端的 read 靠这个标记返回 0。服务端不单独回确认：收包 8 时调了 tcp_send_delayed_ack，没调 tcp_send_ack（日志 base-summary.txt 的 q6 各项），确认带在自己的 FIN 里，日志 base-tcpdump.log 里一共 10 个包，包 8 之后没有服务端单独发的确认；延迟确认定时器本身有没有挂上，这次没有读。

连接记录上变了：客户端的 sk_state 从 ESTABLISHED 变成 FIN_WAIT1，FIN 占一个编号，write_seq 加 1，FIN 的容器进重发队列，挂上的是试探定时器（tcp_write_xmit 返回时 icsk_pending 是 5）；连接记录变成没有 socket 的孤儿，SOCK_DEAD 置上。服务端的 sk_state 从 ESTABLISHED 变成 CLOSE_WAIT，rcv_nxt 加 1；延迟确认那个函数被调到了，定时器有没有挂上没有读。

走到的零件：§5 两个对象（file 和 socket 在 close 的系统调用里先没，连接记录留下）；§8 三个入口（服务端收结束包在软中断里，借客户端 close 的时间）；§14 连接身上的定时器（FIN 丢了也要重发，发完同样挂定时器，挂的是试探定时器；服务端走的是延迟确认）；§7 包的容器（FIN 的容器没有数据，占一个编号）；§15 小包合并和延迟确认（发 FIN 不过小包合并的判断，服务端的确认走延迟确认、带在 FIN 里）；§6、§9（同步骤 11）。

#### 步骤 15：服务端 close()，发出包 9；客户端一侧的软中断收到它，进入 TIME_WAIT，销毁自己

先是服务端的程序在 read 返回 0 之后调 close，发出包 9（F.，里面带着对包 8 的确认），再是客户端一侧的软中断借服务端 close 的时间当场收下它，发出包 10；对应第一篇 §8 的第二、第三个包。包 10 发出时服务端的程序还在 close 里占着这份记录，见步骤 16。

```
（服务端的程序 close：同步骤 14，tcp_close_state 查表得到 LAST_ACK）
（客户端一侧的软中断：收包的公共路径同步骤 5）
tcp_rcv_state_process        net/ipv4/tcp_input.c:7170
  tcp_data_queue             net/ipv4/tcp_input.c:5627
    tcp_fin                  net/ipv4/tcp_input.c:4947
      tcp_time_wait          net/ipv4/tcp_minisocks.c:327
        tcp_done             net/ipv4/tcp.c:5060
          inet_csk_destroy_sock  net/ipv4/inet_connection_sock.c:1259
```

源码 `net/ipv4/tcp_input.c:4982-4985`：

```c
	case TCP_FIN_WAIT2:
		/* Received a FIN -- send ACK and enter TIME_WAIT. */
		tcp_send_ack(sk);
		tcp_time_wait(sk, TCP_TIME_WAIT, 0);
```

客户端的记录这时是 FIN_WAIT1，而且已经是孤儿。包 9 里的确认盖住了自己的 FIN，状态变成 FIN_WAIT2；包里又带着对方的 FIN，于是回确认（包 10），进入 TIME_WAIT 的处理：建一个小记录（inet_timewait_sock），放进连接表并挂 60 秒的定时器，接着销毁原来的大记录。60 秒是一个常量，源码里没有写理由；第三篇 §7 给的解释是：最后的确认可能丢，对方会重发 FIN，得有人回；这四个数的迟到旧包可能还在路上，不能让新连接马上用同样的四个数（C6·两端只能靠包对齐状态）。

连接记录上变了：服务端的 sk_state 从 CLOSE_WAIT 变成 LAST_ACK，FIN 占一个编号，确认带在这个包里发出去了（按源码延迟确认到这里就不用再等，没有读它的定时器）；发完 FIN 挂上的是试探定时器（icsk_pending 是 5）。客户端的 sk_state 经 FIN_WAIT2 进入 TIME_WAIT 的处理，2368 字节的连接记录销毁，换成一个只留 60 秒、280 字节的小记录。

走到的零件：§5 两个对象（客户端的连接记录最终销毁，换成小记录）；§6 包找连接记录（小记录顶替连接表里的位置）；§14 连接身上的定时器（TIME_WAIT 的 60 秒定时器；服务端发完 FIN 挂上试探定时器）；§8 三个入口（整条在软中断里，借服务端 close 的时间）；§15 小包合并和延迟确认（tcp_fin 里的确认是直接发的，不过小包合并的判断）。

#### 步骤 16：包 10 进待办队列，服务端的程序在 close 里处理它，服务端的连接记录销毁

对应包 10 到达，这一步不发包。包 10 到服务端的时候，服务端的程序还在 close 系统调用里占着这份记录（包 9 刚发出），所以 tcp_v4_rcv（软中断里，借的是服务端 close 的时间）把包挂进待办队列；close 放锁时才处理它，销毁连接记录也在这次 close 里，之后 close 才返回，程序才回到 accept（日志 base-steps.txt 的包 10 一行）。对应第一篇 §8 的最后一个包。

```
（收包的公共路径，同步骤 5，到 tcp_v4_rcv，在软中断里）
tcp_v4_rcv                 net/ipv4/tcp_ipv4.c:2147
  tcp_add_backlog          net/ipv4/tcp_ipv4.c:1973
（服务端的程序在 close 里放锁时调到，不在软中断里）
tcp_rcv_state_process      net/ipv4/tcp_input.c:7170
  tcp_done                 net/ipv4/tcp.c:5060
    inet_csk_destroy_sock  net/ipv4/inet_connection_sock.c:1259
      tcp_v4_destroy_sock  net/ipv4/tcp_ipv4.c:2495
```

源码 `net/ipv4/tcp.c:5080-5083`：

```c
	if (!sock_flag(sk, SOCK_DEAD))
		sk->sk_state_change(sk);
	else
		inet_csk_destroy_sock(sk);
```

放锁以后处理包 10：服务端的记录状态是 LAST_ACK，收到的确认正好盖住自己的 FIN，就调 tcp_done：状态改成 CLOSE（连接表里的位置在这里放掉），定时器清掉。这份记录已经是孤儿，没有程序要叫醒，所以直接销毁。步骤 15 里客户端那份大记录用的是同一个函数。

连接记录上变了：sk_state 从 LAST_ACK 变成 CLOSE，从连接表摘掉，端口放掉，定时器清掉，内存还给内存池。这条连接在服务端没有留下任何东西，监听的那一份记录始终没变。

走到的零件：§5 两个对象（服务端的连接记录销毁）；§8 三个入口（收包的入口在软中断里，借服务端 close 的时间；处理在程序的时间里）；§9 一把锁和待办队列（包 10 到的时候程序占着记录，进待办队列，close 放锁时处理）；§6 包找连接记录（销毁时从连接表摘掉）；§14 连接身上的定时器（这份记录上的定时器全部清掉）。

### §3.6 真跑一遍：和读源码得出的差在哪

先说结论：把这 16 步用函数跟踪在运行里跑了一遍，读源码得出的函数次序基本对（16 步里 15 步一致），差的是谁在处理包：10 个包里 4 个因为程序正占着连接记录，进了待办队列，由程序在系统调用里处理，不是软中断。

怎么跑的：内核是没改的 7.0.0-lab00，三个网络命名空间照第一篇搭，不加延迟也不加丢包。用 bpftrace 在正文列的 71 个函数上挂探针，每个先单独试挂一次：60 个挂上并且三遍里都被调到，11 个被内联，挂不上（日志 base-attach.log、base-summary.txt）。是不是在软中断里，用两种办法互相核对：net_rx_action 的进入和返回按 CPU 置一个标记，同时读当前任务 preempt_count 里软中断的那一位；程序的 180 个软中断事件里，两种办法没有一处不一致。整套跑了 3 遍，每遍重新搭网络，哪个包当场处理、哪个进待办队列、由谁处理，三遍完全一致（日志 base-summary.txt）。三遍不同的有两处：包落在哪个 CPU 上；客户端的 read 有没有睡，两遍睡了，一遍进去时包 6 已经到了（步骤 13）。

![§3 实测：10 个包各是谁处理的](pics/05-walk-trace.svg)

每行是一个包；进待办队列的 4 行用醒目的颜色，最右一列是实际处理它的人。

| 包 | 标志 | 收的时候借的是谁的哪个系统调用 | 当场处理还是进待办队列 | 实际处理的是谁 |
|---|---|---|---|---|
| 1 | S | 客户端的 connect | 当场 | 软中断 |
| 2 | S. | 客户端的 connect | 进待办队列 | 客户端的程序，在 connect 里放锁时 |
| 3 | . | 客户端的 connect | 当场（在 tcp_check_req 里处理） | 软中断 |
| 4 | P. 6 字节 | 客户端的 write | 当场 | 软中断 |
| 5 | . | 客户端的 write | 进待办队列 | 客户端的程序，在 write 里放锁时 |
| 6 | P. 6 字节 | 服务端的 write | 当场 | 软中断 |
| 7 | . | 服务端的 write | 进待办队列 | 服务端的程序，在 write 里放锁时 |
| 8 | F. | 客户端的 close | 当场 | 软中断 |
| 9 | F. | 服务端的 close | 当场 | 软中断 |
| 10 | . | 服务端的 close | 进待办队列 | 服务端的程序，在 close 里放锁时 |

下面是日志 base-trace.log 里包 2 的原始输出，没有改动。每行从左到右是：相对时间（纳秒，以 bpftrace 启动为 0）、CPU、comm（正在跑的程序名）、pid、tid、sf（1 表示这个 CPU 正在跑收包软中断）、pc（preempt_count，十六进制）、函数名，再是 sk（连接记录的地址）、lp（本地端口）、dp（对端端口）、st（连接状态，2 是 SYN_SENT）；竖线后面是这个函数特有的字段。

```
1126804498 1 echo_client 21365 21365 1 101 ip_local_deliver sk=0xffff0000f0cc0940 lp=48430 dp=9000 st=2 |
1126807081 1 echo_client 21365 21365 1 101 tcp_v4_rcv sk=0xffff0000f0cc0940 lp=48430 dp=9000 st=2 | rx eth0 sport=9000 dport=48430 syn=1 fin=0 rst=0 psh=0 ack=1 plen=0 seq=3681529417 ack_seq=3734351246
1126811331 1 echo_client 21365 21365 1 102 tcp_add_backlog sk=0xffff0000f0cc0940 lp=48430 dp=9000 st=2 |
1126814248 1 echo_client 21365 21365 1 101 process_backlog< sk=0 lp=0 dp=0 st=-1 | ret=4
1126816456 1 echo_client 21365 21365 1 101 net_rx_action< sk=0 lp=0 dp=0 st=-1 |
1126825123 1 echo_client 21365 21365 0 201 __release_sock sk=0xffff0000f0cc0940 lp=48430 dp=9000 st=2 |
1126826498 1 echo_client 21365 21365 0 0 tcp_v4_do_rcv sk=0xffff0000f0cc0940 lp=48430 dp=9000 st=2 |
1126827956 1 echo_client 21365 21365 0 0 tcp_rcv_state_process sk=0xffff0000f0cc0940 lp=48430 dp=9000 st=2 |
1126831956 1 echo_client 21365 21365 0 0 tcp_ack sk=0xffff0000f0cc0940 lp=48430 dp=9000 st=2 |
1126841790 1 echo_client 21365 21365 0 0 tcp_schedule_loss_probe sk=0xffff0000f0cc0940 lp=48430 dp=9000 st=2 |
1126844040 1 echo_client 21365 21365 0 0 tcp_schedule_loss_probe< sk=0xffff0000f0cc0940 lp=48430 dp=9000 st=2 | ret=0 icsk_pending=1
1126846956 1 echo_client 21365 21365 0 0 tcp_rearm_rto sk=0xffff0000f0cc0940 lp=48430 dp=9000 st=2 |
1126850373 1 echo_client 21365 21365 0 0 tcp_finish_connect sk=0xffff0000f0cc0940 lp=48430 dp=9000 st=2 |
```


同一个 comm（echo_client）：前面几行 sf 是 1，在软中断里，tcp_v4_rcv 之后调的是 tcp_add_backlog，不是 tcp_v4_do_rcv；软中断返回以后，从 __release_sock 起 sf 变成 0，tcp_v4_do_rcv、tcp_ack、tcp_finish_connect 才依次出现。

读源码得出、实测不一样的：

| 位置 | 按源码写的 | 实测 |
|---|---|---|
| 步骤 5、7、11 | 服务端一侧的软中断收包 | 软中断确实在收，但借的是客户端 connect 或 write 的时间，不是 ksoftirqd |
| 步骤 6、13、16 | 软中断里判断程序没占着，当场处理 | 包 2、5、7、10 到的时候程序占着记录，进待办队列，程序放锁时处理（日志 base-summary.txt 的 tcp_add_backlog_pkts 一项） |
| 步骤 10 | 挂的是重发定时器，也可能换成试探定时器 | 挂的是试探定时器，icsk_pending 是 5 |
| 步骤 16 | 软中断处理包 10，程序已回到 accept | 包 10 在 close 里被程序处理，之后才回到 accept |

实测确认了的：

| 项 | 读源码得出的 | 实测 | 日志 |
|---|---|---|---|
| veth 走哪条收包路 | 普通的收包队列 | 是，veth_poll 0 次，GRO 关 | base-summary.txt 的 q1 各项、base-env.log |
| 发完包挂的定时器 | 试探定时器或重发定时器 | SYN（包 1）挂的是重发定时器，icsk_pending 是 1；包 4、6、8、9 发完挂的都是试探定时器，icsk_pending 是 5 | base-summary.txt 的 q2 各项；base-trace.log 里 tcp_write_xmit< 和 tcp_schedule_loss_probe< 的各行 |
| 服务端收包 4 走快路还是慢路 | 说不准 | 慢路，为什么没有查清 | base-summary.txt 的 q4 各项 |
| 包 5 是不是当场发 | 当场发 | 是，tcp_send_ack 在同一次 tcp_rcv_established 里 | base-summary.txt 的 q5 各项 |
| 关闭时确认是不是带在 FIN 里 | 带在 FIN 里 | 是，一共 10 个包 | base-summary.txt 的 q6 各项、base-tcpdump.log |

为什么这次有 4 个包进了待办队列，按日志里的先后说一遍。客户端在 connect 里发出 SYN；发包之后同一个 CPU 上跑起收包软中断，comm 仍是 echo_client，服务端一侧收下包 1、回出 SYN-ACK；SYN-ACK 经 veth 进了客户端一侧的收包队列，在同一个软中断里被 tcp_v4_rcv 收下，这时客户端的连接记录状态是 SYN_SENT，tcp_add_backlog 命中，包 2 挂进待办队列。软中断结束以后，程序从 __release_sock 起处理它，tcp_finish_connect 之后紧接着 __tcp_send_ack 发出包 3，包 3 又在软中断里被服务端一侧收下。日志没有直接记下是谁占着这份记录，占着它的是 connect，这是从这些事件出现在同一个 comm、同一次 connect 里推出来的。包 5、7、10 同理，占着记录的分别是客户端的 write、服务端的 write、服务端的 close。

边界：以上是同一台机器、同一个 CPU 上的次序；两台机器上没有量。

### §3.7 十二个零件各在哪一步

| 零件 | 出现在哪几步 | 在这条线上做了什么 | 这条线上有没有触发它的判断 |
|---|---|---|---|
| §5 两个对象 | 1、2、3、7、8、14、15、16 | 步骤 1 建三个对象；步骤 7 复制出新的连接记录；步骤 8 把它和 socket 连上；步骤 14 起 file 和 socket 先没；步骤 15、16 连接记录销毁 | 没有：close 时接收队列里没有没读的数据，走的是正常发结束包的分支 |
| §6 包找连接记录 | 2、4、5、6、7、11、13、14、15、16 | 每个包先查连接表，步骤 5 再查监听表；记录在步骤 4、5、7 放进表，步骤 15 小记录顶替大记录 | 没有：每个包都找到了对应的记录 |
| §7 包的容器 | 4、5、9、10、11、12、13、14 | 数据拷进容器的页里；发出去的是克隆；确认到了才释放原件 | 没有：6 字节一个容器装得下，没有拆分 |
| §8 三个入口 | 4、5、6、7、11、13、14、15、16 | 发 SYN、发数据、close 在程序的时间里；收包的入口都在软中断里，借的是发包程序的时间 | 没有：定时器这个入口一次也没到点 |
| §9 一把锁和待办队列 | 3、4、6、7、8、9、10、11、12、13、14、16 | 睡前放锁；收包时判断程序有没有占着；占着的包挂进待办队列，程序放锁时处理 | 有：包 2、5、7、10 进了待办队列 |
| §10 握手排队 | 2、3、5、7、8 | 定两个上限；握到一半的记录和握完的记录先后进队列、出队列 | 没有：两处上限都没满 |
| §11 重发的两条路 | 10、11、12、13、14、15 | 包 4、6、8、9 发完挂的都是试探定时器；确认里发现丢包的入口 | 没有：确认都不可疑，没有重发 |
| §12 拥塞窗口 | 1、6、10、13 | 设起步值 10；发包前检查额度；确认回来涨窗口 | 没有：只发 1 个包，额度是 10 个包 |
| §13 两个缓冲区 | 1、9、10、11、12、13 | 定上限的初值；发送和接收的内存计数加减 | 没有：发送缓冲区有地方，接收缓冲区没满 |
| §14 连接身上的定时器 | 4、5、6、10、13、14、15、16 | SYN 挂的是重发定时器；包 4、6、8、9 发完挂的是试探定时器；确认回来撤掉；TIME_WAIT 的 60 秒；销毁时清掉 | 没有：没有一个定时器到点 |
| §15 小包合并和延迟确认 | 10、11、12、14、15 | 小包合并的判断；快确认；步骤 14 起一问一答，确认带在 FIN 里 | 没有：包 4 发出时没有没确认的包，没有攒着不发 |
| §16 网卡一侧的合并和拆分 | 9、10 | 算一个包最多装多少字节；算出这个容器是 1 个包 | 没有：只发了 6 字节，一个包就装下了 |

这条线上三个对象各活到哪一步：file 和 socket 在各自那一端 close 的系统调用里就没了（步骤 14、15）。客户端的连接记录在步骤 4 出生，活到步骤 15 收到对方的结束包，换成一份只留 60 秒的小记录。服务端用于这条连接的记录在步骤 7 出生，在服务端程序 close 的系统调用里，处理待办队列里的包 10 时销毁（步骤 16）。客户端的连接记录在 close 以后没有程序，靠软中断收包、靠定时器重发（C7·进程不一定在场）；服务端的连接记录到最后一刻，程序还在 close 里。

这一节可以带走的做法：把连接的状态放在一个和 fd 分开、有自己引用计数的对象里（步骤 1、14）：程序走了以后，对方的包和定时器还能找到它，不需要程序在场。发出去的是副本，原件留作底稿，到确认回来才删（步骤 10、13）：重发时手里有原件，不用向程序再要一份。

这条线上每个零件的判断都通过了。要看它们各自挡住了什么，就得把判断一个一个去掉。十二处各去掉的是哪一个？这是 §4 的事。

## §4 十二处改动一览

先说结论：十二个零件各改一处。改法只有两种：把一个判断去掉，或者把一个算出来的数换成最笨的值。十二个补丁加起来新增 50 行、删掉 8 行。每一处改完都单独编成一个内核，和没改的 7.0.0-lab00 跑同一套实验。

| 节 | 零件 | 改在哪（函数，文件和行号） | 改成什么 | 改过的内核 |
|---|---|---|---|---|
| §5 | 两个对象：socket 和连接记录 | `__tcp_close`，`net/ipv4/tcp.c:3225` | close 一律当场断开，不留连接记录 | 7.0.0-lab01 |
| §6 | 包找连接记录 | `inet_ehashfn`，`net/ipv4/inet_hashtables.c:33` | 算格子只用本地端口：连到同一个服务端口的连接全进同一格 | 7.0.0-lab02 |
| §7 | 包的容器 | `__tcp_transmit_skb`，`net/ipv4/tcp_output.c:1539` | 每次发送把数据整份拷贝一遍，不和留着重发的底稿共用 | 7.0.0-lab03 |
| §8 | 三个入口 | `net_rx_action`，`net/core/dev.c:7935` | 一次软中断收多少个包、收多久，不设上限（原来是 300 个包或 2 毫秒） | 7.0.0-lab04 |
| §9 | 一把锁和待办队列 | `tcp_add_backlog`，`net/ipv4/tcp_ipv4.c:2098` | 待办队列的上限换成 32 位整数的最大值 | 7.0.0-lab05 |
| §10 | 握手时排队的两个地方 | `tcp_conn_request`（`net/ipv4/tcp_input.c:7679`）、`tcp_v4_syn_recv_sock`（`net/ipv4/tcp_ipv4.c:1722`）等三处 | 永远不把"握完了等 accept 的队列"当成满的 | 7.0.0-lab06 |
| §11 | 重发的两条路 | `tcp_identify_packet_loss`，`net/ipv4/tcp_input.c:3297` | 不再从对方的确认里判断丢包，只剩定时器超时这一条路 | 7.0.0-lab07 |
| §12 | 拥塞窗口 | `tcp_write_xmit`，`net/ipv4/tcp_output.c:3011` | 发新数据之前不看拥塞窗口 | 7.0.0-lab08 |
| §13 | 两个缓冲区 | `tcp_sendmsg_locked`，`net/ipv4/tcp.c:1261` | 不检查这条连接的发送缓冲区满没满 | 7.0.0-lab09 |
| §14 | 连接身上的定时器 | `tcp_check_probe_timer`（`include/net/tcp.h:1604`）、`tcp_ack_probe`（`net/ipv4/tcp_input.c:3807`） | 对方窗口是 0 的时候，不挂零窗口询问用的定时器 | 7.0.0-lab10 |
| §15 | 小包合并和延迟确认 | `tcp_nagle_check`，`net/ipv4/tcp_output.c:2213` | 不做小包合并的判断，有数据就发 | 7.0.0-lab11 |
| §16 | 网卡一侧的合并和拆分 | `tcp_tso_segs`，`net/ipv4/tcp_output.c:2255` | 一趟只带一个包的数据 | 7.0.0-lab12 |

三点说明。

第一，十二处里有十一处带着"不是初始网络命名空间才生效"的条件，§8 没有，原因见 §2.2。

第二，有三处比原先说的多改了一点，都是读了源码才发现非改不可：

- §6 原先说的是"所有连接放进同一格"。connect 挑本端端口的时候不重新调算格子的函数，而是拿"端口为 0 时的结果"加上端口号当格子号；算格子的函数如果直接返回一个固定的数，这两种算法就对不上了。所以改成"只用本地端口算格子"：服务端一侧，连到同一个端口的连接仍然全在一格里，要看的现象一样。
- §12 除了表里那一行，还在另一个函数（`tcp_tso_should_defer`，`net/ipv4/tcp_output.c:2431`）开头加了一句直接放行。那个函数里有一句断言，认定"路上的包数一定小于拥塞窗口"（`net/ipv4/tcp_output.c:2459`）；不看拥塞窗口以后这句断言会不成立，内核会当场崩掉。
- §8 除了表里那一处（300 个包或 2 毫秒的上限永远不触发），还在同一个函数里加了一处。实验机上的包走的是每个 CPU 一个的收包队列，一轮最多取 64 个；取满以后，这个收包队列被放到一边，等下一次软中断再收，循环在 `net/core/dev.c:7925` 就退出了，轮不到去看 300 个包和 2 毫秒那个判断。只去掉那个判断，对这条路没有任何变化。所以再加一处：取满的收包队列不等下一次，在这一次调用里接着收。

第三，每一处量到的最要紧的数先列在下面一张表里，细节在各节的"两种内核各跑一遍"；十二处放在一起怎么看，在 §17。正文里的数以 `src/exp/NN-名字/logs/` 里的日志为准；各实验目录里的 `RESULT.md` 是跑完当时记的，有几处和日志对不上，已经在那几份文件末尾注明（§17.4）。

### §4.1 十二处各量到了什么

每行左边是没改的 7.0.0-lab00，右边是改过的那个内核，跑的是同一套脚本。

| 节 | 量的是什么 | 没改的内核 | 改过的内核 |
|---|---|---|---|
| §5 两个对象 | client 写完 2097152 字节就 close，server 最后读到多少 | 2097152 字节 | 14480 字节 |
| §6 包找连接记录 | 建了 20000 条连接时，最先建的那条一来一回要多久（中位数）；服务端那一格的链长 | 25.6 微秒；抽到的格子链长 1 到 4 | 1176 微秒；链长 20000（有两遍是 20002） |
| §7 包的容器 | 传 16 GiB 用时（9 次的中位数） | 1.05 秒 | 2.26 秒 |
| §8 三个入口 | 收包队列一直满着的 6 秒里，同一个 CPU 上每 1 毫秒醒一次的程序最晚晚醒多久 | 12.3 毫秒 | 6002 毫秒 |
| §9 一把锁和待办队列 | 程序占着连接记录 8 秒，待办队列占的内存最大到多少；因为队列满丢了多少包 | 约 100 到 118 KB（上限 104960 字节）；丢 1844 到 1845 个 | 约 2.85 MB；丢 0 个 |
| §10 握手时排队的两个地方 | listen 时队列长度设 8，发起 20000 条连接，握完等 accept 的队列里排了多少条 | 9 条，client 连上 16 条 | 20000 条，client 连上 20000 条 |
| §11 重发的两条路 | 1% 丢包下传 20 MiB 用时；从确认里发现丢包的重发次数和超时次数 | 26 到 27 秒；123 次和 0 次 | 35.5 到 36.7 秒；0 次和 75 到 79 次 |
| §12 拥塞窗口 | 10 Mbit 的窄路上传 20 MB 用时；窄路上丢的包 | 16.8 秒；15 到 16 个 | 约 46 秒；约 9300 个 |
| §13 两个缓冲区 | 对方一直不读，write 一共收下多少字节 | 509480 字节，之后卡住 | 1610612736 字节，是脚本数到 1.5 GiB 自己停的 |
| §14 连接身上的定时器 | 对方不读，窗口变成 0；之后对方开始读，但它发回来说"窗口开了"的包在路上被丢掉。4 MiB 最后写完没有 | 写完了，一共询问了 3 到 4 次 | 没写完，停在 524288 字节，等了 240 秒也没动 |
| §15 小包合并和延迟确认 | 每 100 微秒写 1 字节，共 10000 次，默认设置下线上有多少个包 | 46 到 48 个 | 10000 个 |
| §16 网卡一侧的合并和拆分 | 吞吐（中位数）；线上的包长 | 113 Gbit/s；65160 字节 | 6.8 Gbit/s；1448 字节 |

读这张表要注意四点。

1. 和时间有关的数（§7、§8、§11、§12、§16 的用时和吞吐）是在两台实验机同时跑的情况下量的，只能看量级和范围（§2.5）。§16 没改的内核两遍分别是 88 到 92 和 134 到 137 Gbit/s。
2. §8 的 6002 毫秒只在收包队列一直满着的时候成立。队列时满时空的那一组，改过的内核不开跟踪工具时是 2119 到 4823 毫秒；开着跟踪工具时中位数是 11.1 毫秒，和没改的内核（11.0 毫秒）分不出来。
3. §9 测的是守规矩的发送方：发包的一方是一条正常的 TCP 连接，不超过对方通告的窗口。2.85 MB 是它手里那个窗口的大小，不是改过的内核上内存能涨到的最大值。
4. §13 的 1610612736 字节是脚本的上限，不是内核的上限。再往上会怎样没有试。

和预计对不上的地方，十二处里有八处，各节正文把预计和实际两个都写了出来，§17.4 放在一起列了一遍：§7 吞吐降了约 54%，预计是一成到三成；§8 没改的内核晚醒最大是 5.4 到 52.6 毫秒，预计是 2 到 3 毫秒；§9 改过的内核上发送方的重发数没有变少；§11 用时只多了约三分之一，预计是几倍；§12 默认参数那一组预计看不出明显差别，实际两遍里一遍用了 58.8 秒、一遍 100 秒没传完；§13 另一组实验停在压力线附近，预计停在更高的硬上限；§15 延迟确认开着和关掉包数一样；§16 改过的内核每趟发 1.4 到 3.4 个容器，不是只发一个。

## §5 两个对象：socket 和连接记录

先说结论：程序手里的 fd 通到 socket，socket 再通到连接记录；close 只收回前两样，连接记录由内核留下，替走了的程序把没发完的数据发完。这次改掉 close 里的一个判断：在另建的网络命名空间里，每次 close 都当场丢掉连接记录并发 RST。没改的内核里 server 最后读满 2097152 字节；改过的内核里只读到 14480 字节，然后读到连接被重置。对上的是 C7·进程不一定在场。

### §5.1 它在源码里是什么

程序 close 一个 TCP 的 fd 以后，内核里有三个对象的寿命不一样：file（打开了一个东西这件事）和 socket（这个东西是哪种协议）跟着 fd 走，连接记录（sock，TCP 的是 tcp_sock）记着这条连接的全部状态，比 fd 活得久。这样分的原因，是 C7·进程不一定在场：程序可以先走，没发完的数据和没握完的结束包还得有一份记录继续管。第四篇 §5 讲了这条链是怎么一节一节接起来的，这里只看 7.0 里它长什么样。

| 结构体 | 字段 | 文件和行号 | 是什么 |
|---|---|---|---|
| `struct file` | `f_op` | `include/linux/fs.h:1262` | 这个 file 的操作表；socket 的 file 指向的那一份里，`release` 是 `sock_close`（`net/socket.c:167`） |
| `struct file` | `private_data` | `include/linux/fs.h:1264` | 对 socket 的 file，存的是 socket 的地址（`net/socket.c:493` 写入） |
| `struct socket` | `file`、`sk` | `include/linux/net.h:123`、`include/linux/net.h:124` | 一个指回 file，一个指向连接记录 |
| `struct socket` | `ops` | `include/linux/net.h:125` | 协议族的操作表；TCP 用的那份里，`release` 是 `inet_release`（`net/ipv4/af_inet.c:1069`） |
| `struct sock` | `sk_socket` | `include/net/sock.h:455` | 指回 socket；连接记录变成孤儿时被清空 |
| `struct sock` | `sk_wq` | `include/net/sock.h:442` | 叫醒睡在这条连接上的程序用的等待队列；变成孤儿时被清空 |
| `struct sock_common` | `skc_refcnt` | `include/net/sock.h:225` | 引用计数，有几处还在用这份记录；初值为 1（`net/core/sock.c:3762`） |
| `struct sock_common` | `skc_state` | `include/net/sock.h:173` | 连接状态：ESTABLISHED、FIN_WAIT1 这些 |
| `struct sock` | `sk_receive_queue`、`sk_write_queue`、`tcp_rtx_queue` | `include/net/sock.h:406`、`include/net/sock.h:486`、`include/net/sock.h:484` | 接收队列；还没发出去的发送队列；发出去等确认的重发队列 |
| `struct tcp_sock` | `write_seq`、`snd_nxt`、`snd_una` | `include/linux/tcp.h:269`、`include/linux/tcp.h:304`、`include/linux/tcp.h:305` | 程序写到的末尾；下一个要发的编号；第一个没被确认的编号。tcp_sock 的第一个成员是 inet_connection_sock，再往里是 inet_sock，最里面是 sock，所以同一块内存的起始地址同时是这四层的地址（`include/linux/tcp.h:203`） |

socket 的定义很短，两个指针就是上面说的两条路：

源码 `include/linux/net.h:116-128`：

```c
struct socket {
	socket_state		state;

	short			type;

	unsigned long		flags;

	struct file		*file;
	struct sock		*sk;
	const struct proto_ops	*ops; /* Might change with IPV6_ADDRFORM or MPTCP. */

	struct socket_wq	wq;
};
```

![§5 源码里的这条路](pics/05-01-objects-path.svg)

图的上半是 close 从程序走到连接记录的路，下半是连接记录在 close 以后能走的两个去处，红色标出的是这次改的判断。

### §5.2 顺着一条路读下来

先给调用链。close 系统调用从 fd 找到 file，拿掉 fd 数组里的那一格，file 的引用走完以后调 file 操作表里的 `release`（这一段在 VFS 里，不在这次读的源码范围内，这里一句带过）。从 `sock_close` 开始是网络的部分：

```
sock_close                    net/socket.c:1453
  __sock_release              net/socket.c:653
    inet_release              net/ipv4/af_inet.c:419
      tcp_close               net/ipv4/tcp.c:3347
        __tcp_close           net/ipv4/tcp.c:3175
          tcp_disconnect      net/ipv4/tcp.c:3400    （被改的判断走到这里）
          sock_orphan         include/net/sock.h:2123 （正常路径走到这里）
          inet_csk_destroy_sock  net/ipv4/inet_connection_sock.c:1259
```

第一站，`__sock_release`（`net/socket.c:662`）先调协议族的 `release`，返回后在下一行把 socket 指向连接记录的那个指针清成空（`net/socket.c:663`；协议族的 `release` 里已经清过一次，见下面摘录的最后一行）。从这一行起，socket 这一头就和连接记录断开了：socket 随 file 一起释放，连接记录靠自己的引用计数继续活着。

第二站，`inet_release` 决定 close 要不要等：

源码 `net/ipv4/af_inet.c:439-444`：

```c
		timeout = 0;
		if (sock_flag(sk, SOCK_LINGER) &&
		    !(current->flags & PF_EXITING))
			timeout = sk->sk_lingertime;
		sk->sk_prot->close(sk, timeout);
		sock->sk = NULL;
```

因为 C7·进程不一定在场，close 默认不等：`timeout` 先置 0，只有程序设了 SO_LINGER（让 close 等一等的选项）、而且进程不是正在退出时，才取程序设的时间。这个值只决定后面要不要等发送队列排空；7.0 默认不等，close 马上返回，没发完的由连接记录接着发。

第三站，`__tcp_close` 里按顺序判断这次 close 该怎么收尾：

源码 `net/ipv4/tcp.c:3219-3229`：

```c
	} else if (data_was_unread) {
		/* Unread data was tossed, zap the connection. */
		NET_INC_STATS(sock_net(sk), LINUX_MIB_TCPABORTONCLOSE);
		tcp_set_state(sk, TCP_CLOSE);
		tcp_send_active_reset(sk, sk->sk_allocation,
				      SK_RST_REASON_TCP_ABORT_ON_CLOSE);
	} else if (sock_flag(sk, SOCK_LINGER) && !sk->sk_lingertime) {
		/* Check zero linger _after_ checking for unread data. */
		sk->sk_prot->disconnect(sk, 0);
		NET_INC_STATS(sock_net(sk), LINUX_MIB_TCPABORTONDATA);
	} else if (tcp_close_state(sk)) {
```

读队列里还有程序没读走的数据，就发 RST（因为数据丢了，注释里引了 RFC 2525 第 2.17 节）；其次，程序设了 SO_LINGER 且时间为 0，就当场断开；其余情况走最后一个分支，发 FIN。这次改的是第二个分支的条件。

第四站，不管走了哪个分支，都要把连接记录从程序手里摘出来。要解决的事是：close 以后没有进程管它，可是收包和定时器还会来找它。所以有了孤儿（orphan，指没有进程管的连接记录）：

源码 `include/net/sock.h:2123-2130`：

```c
static inline void sock_orphan(struct sock *sk)
{
	write_lock_bh(&sk->sk_callback_lock);
	sock_set_flag(sk, SOCK_DEAD);
	sk_set_socket(sk, NULL);
	sk->sk_wq  = NULL;
	write_unlock_bh(&sk->sk_callback_lock);
}
```

`__tcp_close` 在 `adjudge_to_death` 标签下先给引用计数加 1（从 1 变 2，`net/ipv4/tcp.c:3266`），再调这个函数，然后给全机的孤儿计数加 1（`net/ipv4/tcp.c:3274`）；`/proc/net/sockstat` 里的 `orphan` 读的就是这个计数（`net/ipv4/proc.c:61`）。函数本身做三件事：标上 SOCK_DEAD，把 `sk_socket` 和 `sk_wq` 清空。清空以后没有进程能从 fd 走到这条连接，这条连接收到数据也没有谁可叫醒。

接下来决定当场销毁，还是留着：

源码 `net/ipv4/tcp.c:3327-3340`：

```c
	if (sk->sk_state == TCP_CLOSE) {
		struct request_sock *req;

		req = rcu_dereference_protected(tcp_sk(sk)->fastopen_rsk,
						lockdep_sock_is_held(sk));
		/* We could get here with a non-NULL req if the socket is
		 * aborted (e.g., closed with unread data) before 3WHS
		 * finishes.
		 */
		if (req)
			reqsk_fastopen_remove(sk, req, false);
		inet_csk_destroy_sock(sk);
	}
	/* Otherwise, socket is reprieved until protocol close. */
```

状态已经是 CLOSE 就当场销毁；否则留着（注释说 socket is reprieved until protocol close），等后面的包把状态推到 CLOSE 再销毁。留着的这条记录不会无限堆下去，有两道把关，都是为了 C8·一台机器上很多程序：FIN_WAIT2 状态的孤儿由 `tcp_fin_timeout` 限时（`net/ipv4/tcp.c:3303`）；全机孤儿数有上限 `sysctl_tcp_max_orphans`，初值是哈希表大小的一半（`net/ipv4/tcp.c:5339`），超了或者内存吃紧，`tcp_check_oom` 为真，直接发 RST 销毁（`net/ipv4/tcp.c:3315`）。这台 4 GiB 的虚拟机上读到的是 60 秒和 16384 条，连接表是 32768 格，正好一半（来自 base-limits.log，在 7.0.0-lab00 上读的）。

第五站，引用计数怎么走到 0。`tcp_close` 在 `__tcp_close` 返回后放掉刚才加的那一份（`net/ipv4/tcp.c:3354`），计数回到 1，剩下的是创建时设的那一份。它在销毁函数里放掉：

源码 `net/ipv4/inet_connection_sock.c:1270-1278`：

```c
	sk->sk_prot->destroy(sk);

	sk_stream_kill_queues(sk);

	xfrm_sk_free_policy(sk);

	tcp_orphan_count_dec();

	sock_put(sk);
```

`sock_put` 把计数减到 0，就释放内存（`include/net/sock.h:2004`）。销毁函数是谁来调的？close 时状态已经是 CLOSE，是 `__tcp_close` 自己调（上面那段）；孤儿还在等的时候，是收包或者定时器把状态推到 CLOSE 以后调：

源码 `net/ipv4/tcp.c:5080-5083`：

```c
	if (!sock_flag(sk, SOCK_DEAD))
		sk->sk_state_change(sk);
	else
		inet_csk_destroy_sock(sk);
```

`tcp_done` 看到 SOCK_DEAD 已经标上，就直接销毁。它的调用者是收包路径里的状态推进（FIN 握完、收到 RST）和重发超时，也就是软中断和定时器，没有进程。这是 C7·进程不一定在场 在源码里最直接的样子：连接记录的最后一次释放，可以发生在一个没有进程的上下文里。第四篇 §5 讲了这两个对象怎么一步步分开，这是分开以后的用处。

### §5.3 改的那一处

改掉的是 `__tcp_close` 里第二个分支的条件：在不是初始网络命名空间的连接上，每次 close 都按"SO_LINGER 且时间为 0"处理。

```diff
--- a/net/ipv4/tcp.c
+++ b/net/ipv4/tcp.c
@@ -3222,7 +3222,9 @@
 		tcp_set_state(sk, TCP_CLOSE);
 		tcp_send_active_reset(sk, sk->sk_allocation,
 				      SK_RST_REASON_TCP_ABORT_ON_CLOSE);
-	} else if (sock_flag(sk, SOCK_LINGER) && !sk->sk_lingertime) {
+	} else if ((sock_flag(sk, SOCK_LINGER) && !sk->sk_lingertime) ||
+		   /* tcp-lab 01: 在非初始网络命名空间里，每次 close 都走立刻丢掉连接记录的分支，如同设了 SO_LINGER 且时间为 0 */
+		   !net_eq(sock_net(sk), &init_net)) {
 		/* Check zero linger _after_ checking for unread data. */
 		sk->sk_prot->disconnect(sk, 0);
 		NET_INC_STATS(sock_net(sk), LINUX_MIB_TCPABORTONDATA);
```

为什么改这一处就够。这个分支本来就有人用（程序设了 SO_LINGER 且时间为 0 时走它），走进去以后是 `tcp_disconnect`：状态在 ESTABLISHED、CLOSE_WAIT、FIN_WAIT1、FIN_WAIT2、SYN_RECV 时先发 RST（`net/ipv4/tcp.c:3417`），再往下清掉所有队列：

源码 `net/ipv4/tcp.c:3431-3436`：

```c
	tcp_clear_xmit_timers(sk);
	__skb_queue_purge(&sk->sk_receive_queue);
	WRITE_ONCE(tp->copied_seq, tp->rcv_nxt);
	WRITE_ONCE(tp->urg_data, 0);
	sk_set_peek_off(sk, -1);
	tcp_write_queue_purge(sk);
```

发送队列和重发队列在这里整个丢掉，没发出去的数据就没了。连接状态已经是 CLOSE，所以回到 `__tcp_close` 后面的判断时，走的是上面"状态已经是 CLOSE 就当场销毁"那条，不会再产生孤儿，也不会再发 FIN。

同一件事别处有没有把关：`tcp_close` 只通过 `tcp_prot` 里的 `close` 进来（`net/ipv4/tcp_ipv4.c:3419`），7.0 的 `net`、`include` 里再没有别处调 `__tcp_close`，所以只改这一处，close 的每条路都经过。监听 socket 在函数开头就跳走（`net/ipv4/tcp.c:3183`），已经是 CLOSE 的也跳走（`net/ipv4/tcp.c:3207`），都不进这个分支。孤儿数上限和 `tcp_fin_timeout` 只在孤儿出现以后才起作用，这次孤儿根本不出现，它们不动。

补丁里"只在不是初始网络命名空间的连接上生效"这一句，是因为实验用另建的网络命名空间当 client、router、server 三台机器（网络命名空间：一台机器里互相隔开的几套网络，各有各的网卡、路由和连接表），虚拟机自己的 ssh 连接在初始命名空间里，不能被这个改动弄断。代价是命名空间里的所有 close 都变成 RST，包括 server 一侧的；这次实验里 server 读到 reset 时状态已经是 CLOSE，所以没有多发。

### §5.4 两种内核各跑一遍

搭法：三个命名空间 client、router、server，两段虚拟网线，router 的两个出口各加 10 毫秒延迟，来回约 20 毫秒；没加丢包，没限速。client 的发送缓冲区用 SO_SNDBUFFORCE 开到 4 MB，这样 2 MB 一次 write 就能全部收下，不会因为缓冲区满而等 server。server 每次读 16 KB，读完睡 5 毫秒，是个读得慢的程序。

步骤：

1. 搭好三个命名空间，起 server，开 bpftrace（盯 `tcp_close` 和 `inet_csk_destroy_sock`）和 tcpdump（只抓 FIN 和 RST）。
2. client 连上 server，一次写 2097152 字节，用 ioctl 量一下还有多少没发出去，马上 close，进程再活 3 秒。
3. close 之后 0.2 秒，在 client 一侧看 `ss`、`/proc/net/sockstat`、`nstat`；server 读完 1 秒后再看一遍。同样的步骤共跑三遍（后两遍不开跟踪），要紧的数一致。

![§5 实验：close 之后连接记录还剩什么](pics/05-01-objects-exp.svg)

图上两栏对着画同一条路：没改的内核里 client 一侧留下一条没有进程的记录，server 读满；改过的内核里记录当场没了，server 只读到 close 前发出去的那一点。

结果（下面的数，没改的内核是 7.0.0-lab00，改过的是 7.0.0-lab01；三遍的数用 / 隔开，只有一个数的是三遍相同）：

| 量 | 没改的 7.0.0-lab00 | 改过的 7.0.0-lab01 |
|---|---|---|
| client write 2097152 字节用时 | 0.15 / 0.15 / 0.16 毫秒 | 0.63 / 0.21 / 0.21 毫秒 |
| close 时没发出去的字节 | 2082672 | 2082672 |
| close 时已经发出去的字节（2097152 减上一行） | 14480 | 14480 |
| server 读到的字节 | 2097152 | 14480 |
| server 读结束的原因 | 读到正常结束 | 读到连接被重置 |
| server 读的用时 | 0.771 / 0.762 / 0.794 秒 | 0.006 秒 |
| close 后 0.2 秒 client 一侧到 9000 端口的连接 | 1 条，FIN-WAIT-1，没有进程 | 0 条 |
| server 读完 1 秒后 client 一侧 | 1 条 TIME-WAIT | 没有连接 |
| TcpExtTCPAbortOnData / TcpOutRsts | 0 / 0 | 1 / 6 |
| 线上的 FIN 行 / RST 行 | 2 / 0 | 0 / 6 |
| `tcp_close` 被调几次 / 销毁函数从 `__tcp_close` 里被调几次 | 3 / 1 | 3 / 3 |

没改的内核里，close 之后 0.2 秒的原始输出（来自 base-close.log，只取最要紧的两行，表头省略）：

```
FIN-WAIT-1 0      1024185      10.0.1.2:34006     10.0.2.2:9000        timer:(persist,193ms,0) ino:0 sk:1004 cgroup:unreachable:19a1 ---
TCP: inuse 1 orphan 1 tw 0 alloc 7 mem 510
```

这一行里没有 `users:`，说明没有进程管它；它还握着 1024185 字节没发的数据，挂着定时器。同一份日志里，ss 的另一行写着这时已经发出去 1072968 字节（`bytes_sent:1072968`），而 close 那一刻只发出去了 14480：close 之后的发送，是这条没有进程的记录自己做的。

改过的内核里，线上的 RST（来自 mod-close.log，在 client 的网卡上抓的）：

```
13:11:14.560601 IP 10.0.1.2.32870 > 10.0.2.2.9000: Flags [R.], seq 3915753271, ack 1394553672, win 126, options [nop,nop,TS val 1195889905 ecr 4058528243], length 0
13:11:14.580820 IP 10.0.1.2.32870 > 10.0.2.2.9000: Flags [R], seq 3915741687, win 0, length 0
13:11:14.580826 IP 10.0.1.2.32870 > 10.0.2.2.9000: Flags [R], seq 3915744583, win 0, length 0
13:11:14.580827 IP 10.0.1.2.32870 > 10.0.2.2.9000: Flags [R], seq 3915747479, win 0, length 0
13:11:14.580829 IP 10.0.1.2.32870 > 10.0.2.2.9000: Flags [R], seq 3915750375, win 0, length 0
13:11:14.580830 IP 10.0.1.2.32870 > 10.0.2.2.9000: Flags [R], seq 3915753271, win 0, length 0
```

和预计对一下。预计是：close 时发出去的约 10 个满包，也就是 10 乘 1448 等于 14480 字节（初始拥塞窗口是 10 个包，`include/net/tcp.h:271`；1448 是 ss 里量到的满包长度），没发出去的约 2082672 字节；改过的内核里 server 只收到这 14480 字节，然后读到 reset。实际：没发出去的是 2082672，server 读到 14480，一字节不差。server 先读完 14480 字节再读到 reset，和 `tcp_recvmsg` 先扫接收队列、队列里没有数据了才看错误的顺序一致（`net/ipv4/tcp.c:2756`、`net/ipv4/tcp.c:2797`）。这次预计和实际没有对不上的地方。close 那一刻的拥塞窗口日志里没有量，"10 个包"是从 14480 除以 1448 算出来的，和初始窗口 10 一致，不是直接量到的。

有三处日志里要读清楚。

第一，为什么线上是 6 行 RST 不是 1 行。第一行（14.560601）带 ACK 标志，序号 3915753271，是 `tcp_disconnect` 发的那一个。后面五行（14.580820 起）晚了约 20 毫秒，正好是一个来回；它们没有 ACK 标志，序号依次是 3915741687、3915744583、3915747479、3915750375、3915753271，相邻两行相差 2896，也就是两个满包。最后一行的序号和第一行的相同。`tcp_v4_send_reset` 在收到带 ACK 的包而找不到连接时，把 RST 的序号取成来包的确认号：

源码 `net/ipv4/tcp_ipv4.c:778-784`：

```c
	if (th->ack) {
		rep.th.seq = th->ack_seq;
	} else {
		rep.th.ack = 1;
		rep.th.ack_seq = htonl(ntohl(th->seq) + th->syn + th->fin +
				       skb->len - (th->doff << 2));
	}
```

这条连接的记录已经没了，而发出去的 14480 字节，server 每收两个满包回一个确认，14480 除以 2896 正好五个，五个确认到了 client，每个换回一个 RST。上面这个解释是从序号的差和源码推出来的：抓包只过滤了 FIN 和 RST，server 回的确认没有被抓进来，日志里看不到。nstat 里的 TcpOutRsts 等于 6，和 6 行对得上。

第二，为什么 `tcp_close` 都是 3 次，销毁函数从 `__tcp_close` 里被调的次数却是 1 和 3。三次 `tcp_close` 是 client 的那条连接一次，server 进程里两次：server 先 close 它 accept 来的那条，再 close 监听的那个（slow_server.c 里的顺序）。日志里没有打印是哪个 socket，下面按调用栈、进程名和这个顺序推。没改的内核里，三次销毁是：一，进程名 swapper（CPU 空闲时被中断打断），调用栈里是 `tcp_time_wait`，在收包路径里，是 client 的记录在对方确认了结束包以后换成了很小的 TIME-WAIT 记录，这时离 close 已过约 630 毫秒；二，进程名 slow_server，从 `__tcp_close` 里调，是监听的那个（监听 socket 状态变 CLOSE 以后当场销毁），它和两次 `tcp_close` 同一毫秒；三，进程名 swapper，调用栈里是 `tcp_done`，在收包路径里，比第二次晚 21 毫秒，是 server 那条连接发出结束包以后等到最后一个确认。改过的内核里，三次销毁全在 `__tcp_close` 里：client 的记录当场没了，server 那条已经因为收到 RST 变成 CLOSE，close 时当场销毁，监听的同上。

第三，client 的 write 2 MB 只用了 0.15 毫秒（改过的内核里第一遍 0.63 毫秒，日志里没有说明这次为什么慢些）就返回，这和 write 返回不等于对方收到是同一件事（第一篇 §5.3）：write 只是把数据拷进发送队列，真正发出去的只有 14480 字节。

### §5.5 不这样做，还能怎么做

| 做法 | 代价，或者违反哪条硬条件 | 谁这么做过 |
|---|---|---|
| 把孤儿去掉：close 就是 abort（这次实验做的） | 违反 C7·进程不一定在场：没发完的数据丢了。量到的：close 时 2082672 字节没发出去，server 只收到 14480 字节，然后读到连接被重置；对方分不清是"数据发完了"还是"出错了"（C6·两端只能靠包对齐状态） | 7.0 里设了 SO_LINGER 且时间为 0 的程序就是这样，这是它自己要的 |
| 让 close 等到发完：SO_LINGER 带非零时间 | 程序卡在 close 上；`timeout` 到了仍然要变成孤儿（`net/ipv4/tcp.c:3264`），所以只是缩短孤儿存在的时间，没有取消。这次实验没有跑这一项，没有量到数 | 7.0 里现成的选项，不是默认 |
| 把连接的状态放在进程里（协议在用户态实现），进程一走状态就没了 | 违反 C7·进程不一定在场：没发完的数据没人接着发；对方要等到很久没动静，或者收到一个"这一端已经没有这条连接的状态"的通知包，才知道连接没了。这次实验没有跑这一项，没有量到数 | QUIC 的标准考虑了这种情况：RFC 9000 第 10.3 节为拿不到连接状态的一端定了一种包（Stateless Reset），举的例子是崩溃或者停机；第 10.1 节定了空闲超时，到时把状态丢掉。QUIC 的实现多数放在进程里，这一点没有核对过出处 |

7.0 选的是孤儿：close 马上返回，连接记录由内核留着继续发、继续等确认，用 `tcp_fin_timeout` 和孤儿数上限防止堆积。付出的代价是内核里要多存这些没人管的记录，以及销毁要能发生在没有进程的上下文里；这次实验量到的是没改的内核里 close 之后 0.2 秒还有 1 条这样的记录，server 读完后又被换成 1 条 TIME-WAIT。

### §5.6 和硬条件对一下

| 硬条件 | 在这个零件上的意思 | 源码里对付它的是哪一处 |
|---|---|---|
| C7·进程不一定在场 | 连接记录比 fd 活得久，程序 close 以后没发完的数据、没握完的结束包照样有人管 | `sock_orphan` 摘开记录和 socket（`include/net/sock.h:2123`）；`tcp_done` 在没有进程时销毁（`net/ipv4/tcp.c:5083`） |
| C8·一台机器上很多程序 | 没人管的记录不能无限堆在机器上 | `tcp_fin_timeout`、`sysctl_tcp_max_orphans`（`net/ipv4/tcp.c:3303`、`net/ipv4/tcp.c:5339`） |
| C6·两端只能靠包对齐状态 | 数据发完、结束包握完，两端才一致；中途丢掉只能靠 RST 告诉对方 | `__tcp_close` 里 FIN 和 RST 两条分支（`net/ipv4/tcp.c:3219`、`net/ipv4/tcp.c:3229`） |

这一节可以带走的做法：把"谁用它"和"它存不存在"分成两个对象，用引用计数连起来，谁都可以先放手，最后一个放手的才销毁。它出现在这一节的 socket 和连接记录之间：close 放掉 socket 和 fd，连接记录靠计数继续活到最后一个用它的人放手。换个系统，凡是请求方可能先走、结果还得有人收尾的地方，都可以这样做。

问题：连接记录留下来以后，对方的包到了，内核怎么知道它是给哪一条记录的？这是下一节的事。

## §6 包找连接记录

先说结论：包里没有 fd，只有对方地址、对方端口、本机地址、本机端口四个数，内核用它们算出格子号，到全机共用的一张表里沿那一格的链找连接记录。这次改掉算格子号的办法：在另建的网络命名空间里只用本机端口，连到同一个端口的连接就全进一格，链长等于连接数。20000 条连接时，最先建的那条一来一回的中位数，没改的内核是 25.6 微秒，改过的内核是 1176 微秒。对上的是 C8·一台机器上很多程序。

### §6.1 它在源码里是什么

程序 write 的时候手里有 fd，顺着 §5 的那条链就能找到连接记录。包从网线上进来时没有 fd，包头里只有四个数。因为 C8·一台机器上很多程序共用一个地址，包到了要分清是给哪一条连接的；要解决的是凭这四个数找到记录；所以内核维护一张全机共用的哈希表：把四个数算成一个格子号，到那一格里找，格子里挂一条链，挨个比。（类比：这像数据库里对四个列建的联合哈希索引，连接记录是那一行。）第四篇 §6 讲了这张表从 1992 年的 64 格长成今天这样的经过，这里只看 7.0 里它长什么样。

表里放的不只是握完手的连接记录：握到一半的记录（request_sock）和 TIME_WAIT 的记录也挂在里面，只有 LISTEN 状态的不在（注释在 `include/net/inet_hashtables.h:35`）。表只有一张：每个网络命名空间用哪张表，看它自己的 `tcp_death_row.hashinfo`，创建时默认都指到全局的 `tcp_hashinfo`（`net/ipv4/tcp_ipv4.c:3497`），除非管理员把可调项 `tcp_child_ehash_entries` 设成非 0。实验机上读到的是 0（mod-env.log），所以 client、server 两个命名空间和虚拟机自己的 ssh 连接共用同一张表。四个数里没有命名空间，靠哈希里混进去的一个随机数和比对时的一项来区分。

| 结构体 | 字段 | 文件和行号 | 是什么 |
|---|---|---|---|
| `struct inet_hashinfo` | `ehash` | `include/net/inet_hashtables.h:154` | 表本身：一个数组，一格一条链 |
| `struct inet_hashinfo` | `ehash_mask` | `include/net/inet_hashtables.h:156` | 格数减 1；格子号 = 哈希值 与上 它 |
| `struct inet_hashinfo` | `ehash_locks` | `include/net/inet_hashtables.h:155` | 一组自旋锁（拿不到就原地空转着等的锁，只用来保护很短的几条指令）；插入、删除、插入前的查重先拿这里的锁 |
| `struct inet_ehash_bucket` | `chain` | `include/net/inet_hashtables.h:40` | 一格里的链；链尾不是空指针，是带着本格格子号的标记 |
| `struct sock_common` | `skc_addrpair` | `include/net/sock.h:153` | 对方地址和本机地址合成一个 64 位数，一次比完 |
| `struct sock_common` | `skc_portpair` | `include/net/sock.h:165` | 对方端口（`skc_dport`）和本机端口（`skc_num`）合成一个 32 位数 |
| `struct sock_common` | `skc_hash` | `include/net/sock.h:160` | 记录插进表时算好并存着的哈希值（宏名 `sk_hash`，`include/net/sock.h:376`） |
| `struct sock_common` | `skc_nulls_node` | `include/net/sock.h:213` | 链上的节点，记录靠它挂进某一格 |
| `struct net` | `hash_mix` | `include/net/net_namespace.h:123` | 每个命名空间一个随机数，算格子号时混进去 |

表有多少格，开机时按内存大小定：每 128 KiB 内存一格，`tcp_hashinfo.ehash` 在 `net/ipv4/tcp.c:5302` 分配，注释在 `net/ipv4/tcp.c:5306`。实验机 4 GiB，开机日志写的是 `established 32768`（base-env.log、mod-env.log），也就是 32768 格。格数是 2 的幂，所以与上格数减 1 就是取余。每格的链头在 `net/ipv4/tcp.c:5312` 初始化，链尾的标记里存的就是这一格的格子号。

和查找有关的几个字段挨在连接记录最前面，同一个哈希值要存、地址要比、端口要比，三样各占一组：

源码 `include/net/sock.h:153-170`：

```c
		__addrpair	skc_addrpair;
		struct {
			__be32	skc_daddr;
			__be32	skc_rcv_saddr;
		};
	};
	union  {
		unsigned int	skc_hash;
		__u16		skc_u16hashes[2];
	};
	/* skc_dport && skc_num must be grouped as well */
	union {
		__portpair	skc_portpair;
		struct {
			__be16	skc_dport;
			__u16	skc_num;
		};
	};
```

两个地址合成一个 64 位数、两个端口合成一个 32 位数，是因为比的时候各一次比较就比完，不用一个一个字段比。`skc_hash` 单独存着，是因为查找、删除、挑锁都要用同一个哈希值，不想每次重算。

![§6 源码里的这条路](pics/05-02-lookup-path.svg)

图的左边是包进来以后经过的几个函数，中间是表里的格子和链，红色标出的是这次改的那个函数；右边是插入连接记录和客户端挑端口两处同样要用它的地方。

### §6.2 顺着一条路读下来

先给调用链。包到了服务端一侧的 IP 层，在两个地方查这张表，最后都落到同一个函数：

```
ip_rcv_finish_core               net/ipv4/ip_input.c:322
  tcp_v4_early_demux             net/ipv4/tcp_ipv4.c:1935
    __inet_lookup_established    net/ipv4/inet_hashtables.c:527
tcp_v4_rcv                       net/ipv4/tcp_ipv4.c:2147
  __inet_lookup_skb              include/net/inet_hashtables.h:486
    __inet_lookup_established    net/ipv4/inet_hashtables.c:527
      inet_ehashfn               net/ipv4/inet_hashtables.c:33    （被改的判断加在这里）
```

第一个地方是 `tcp_v4_early_demux`：包进 IP 层，早期查表的两个开关都开着，就先查一次，查到了把记录挂在包上（`net/ipv4/tcp_ipv4.c:1954`、`net/ipv4/tcp_ipv4.c:1958`）。第二个地方是 `tcp_v4_rcv`，它调的 `__inet_lookup_skb` 先看包上有没有挂着的记录，有就用（`include/net/inet_hashtables.h:497`），没有才真去查（`include/net/inet_hashtables.h:504`）。实验里服务端一侧每来回一趟查一次：一个窗口 2200 趟来回（200 趟热身加 2000 趟），日志里 `__inet_lookup_established` 在服务端一侧被调 2202 次（mod-L20000.log 的 `@srv_n`）。是早期查表还是 `tcp_v4_rcv` 里那一次，日志分不出来。

先看怎么算格子号。这是原来的样子，没打补丁：

源码 `net/ipv4/inet_hashtables.c:33-42`：

```c
u32 inet_ehashfn(const struct net *net, const __be32 laddr,
		 const __u16 lport, const __be32 faddr,
		 const __be16 fport)
{
	net_get_random_once(&inet_ehash_secret, sizeof(inet_ehash_secret));

	return lport + __inet_ehashfn(laddr, 0, faddr, fport,
				      inet_ehash_secret + net_hash_mix(net));
}
EXPORT_SYMBOL_GPL(inet_ehashfn);
```

因为表是所有连接共用的，而算格子的办法如果固定，外面的人知道办法就能造出一批地址让所有连接落进同一格（第四篇 §6.3 引了 2007 年和 2008 年的两次报告）；要解决的是外面的人算不出连接落在哪一格；所以 7.0 在哈希里混进两个随机数，一个是开机时取的，一个是每个命名空间自己的。本机端口没有放进哈希，而是在最后加上去；客户端挑端口时正好用到这一点，§6.3 会讲。

接着是 `__inet_lookup_established` 的开头：

源码 `net/ipv4/inet_hashtables.c:540-543`：

```c
	hashinfo = net->ipv4.tcp_death_row.hashinfo;
	hash = inet_ehashfn(net, daddr, hnum, saddr, sport);
	slot = hash & hashinfo->ehash_mask;
	head = &hashinfo->ehash[slot];
```

它先按命名空间取出表，算哈希值，再用 `ehash_mask` 取出格子，得到这一格链头的地址。到这里没有拿任何锁。沿链往后走的部分：

源码 `net/ipv4/inet_hashtables.c:545-559`：

```c
begin:
	sk_nulls_for_each_rcu(sk, node, &head->chain) {
		if (sk->sk_hash != hash)
			continue;
		if (likely(inet_match(net, sk, acookie, ports, dif, sdif))) {
			if (unlikely(!refcount_inc_not_zero(&sk->sk_refcnt)))
				goto out;
			if (unlikely(!inet_match(net, sk, acookie,
						 ports, dif, sdif))) {
				sock_gen_put(sk);
				goto begin;
			}
			goto found;
		}
	}
```

读的人不拿锁，改链的人（插入、删除）在 `ehash_locks` 的锁下面改，改法是先把新节点自己的指针设好，最后用一次指针赋值把它挂上去，所以读的人任何时候看到的链要么是改之前的、要么是改之后的（这就是第四篇 §6.3 讲的 RCU：读的时候不加锁，旧的东西等读的人都走了才回收）。沿链走时先比存着的哈希值，不等就跳过，只读这一个字段；相等才调 `inet_match` 比命名空间、端口对、地址对和绑定的网卡（`include/net/inet_hashtables.h:357`）。比上以后要给记录加一个引用，因为读的人没拿锁，这时记录可能正在被释放；TCP 的连接记录释放后内存只会被另一个 `tcp_sock` 重用，不还给系统（`net/ipv4/tcp_ipv4.c:3460` 的 `SLAB_TYPESAFE_BY_RCU`），所以加完引用要再比一遍（`net/ipv4/inet_hashtables.c:552`），对不上就放手重来。走到链尾时还要核对尾巴上的标记是不是自己这一格的格子号（`net/ipv4/inet_hashtables.c:565`）：不是，说明走的过程中碰上的某条记录被挪去了别的格子，要从头再查。

再看记录是怎么进表的。服务端收到 SYN 时建的握到一半的记录，通过 `reqsk_queue_hash_req` 插进表（`net/ipv4/inet_connection_sock.c:1148`），调的插入函数是 `inet_ehash_insert`，握到一半的记录和握完的记录都走它：

源码 `net/ipv4/inet_hashtables.c:715-720`：

```c
	sk->sk_hash = sk_ehashfn(sk);
	head = inet_ehash_bucket(hashinfo, sk->sk_hash);
	list = &head->chain;
	lock = inet_ehash_lockp(hashinfo, sk->sk_hash);

	spin_lock(lock);
```

哈希值只在这里算一次，存进记录里，之后查找、删除、挑锁都用这个存着的值。下面是插入的后半：

源码 `net/ipv4/inet_hashtables.c:727-734`：

```c
	if (found_dup_sk) {
		*found_dup_sk = inet_ehash_lookup_by_sk(sk, list);
		if (*found_dup_sk)
			ret = false;
	}

	if (ret)
		__sk_nulls_add_node_rcu(sk, list);
```

收到 SYN 时传了 `found_dup_sk`，所以要先在拿着锁的情况下沿整条链查一遍有没有同一条连接，没有才插在链头（`net/ipv4/inet_hashtables.c:734`，`include/net/sock.h:917` 是往链头插）。因此后建的连接排在链的前面，最先建的排在最后。握手的第三个包到达时走另一条路：`tcp_v4_syn_recv_sock` 带着旧记录调插入（`net/ipv4/tcp_ipv4.c:1789`），把新记录换到旧记录的位置（`net/ipv4/inet_hashtables.c:723`），不沿链走。删除也不沿链走：`inet_unhash` 用存着的哈希值找锁，把节点从链上摘下（`net/ipv4/inet_hashtables.c:842`、`net/ipv4/inet_hashtables.c:845`）。

把这几处加起来，服务端收到一个 SYN 要沿当时那一格的整条链走三次：早期查表一次，`tcp_v4_rcv` 查一次，都查不到，要走到链尾；插入前查重一次。这是从源码读出来的，三次各走多少步日志里没有分开量；这就是 §3.3 步骤 5 里服务端记下握到一半的记录那一步；握手第三个包到达时 `tcp_check_req`（`net/ipv4/tcp_minisocks.c`）里还有没有沿链走的步骤，这次没有读。

### §6.3 改的那一处

改掉的是 `inet_ehashfn` 的返回值：在不是初始网络命名空间的连接上，直接返回本机端口，不再把另外三个数和随机数混进去。

```diff
--- a/net/ipv4/inet_hashtables.c
+++ b/net/ipv4/inet_hashtables.c
@@ -35,6 +35,10 @@
 		 const __be16 fport)
 {
 	net_get_random_once(&inet_ehash_secret, sizeof(inet_ehash_secret));
+
+	/* tcp-lab 02: 非初始网络命名空间里算格子只用本地端口，不再用四个数混出的值 */
+	if (!net_eq(net, &init_net))
+		return lport;
 
 	return lport + __inet_ehashfn(laddr, 0, faddr, fport,
 				      inet_ehash_secret + net_hash_mix(net));
```

效果：服务端的记录，本机端口都是 9000，所以连到 9000 端口的所有连接哈希值都是 9000，进同一格；格数 32768，9000 与上 32767 还是 9000，日志里服务端一侧的格子号就是 9000（`CH side=srv slot=9000`，mod-L50000.log）。客户端的记录，本机端口是各自的临时端口，哈希值就是各自的端口，分散在不同的格子里。

为什么不直接返回一个固定的数、让所有连接（两侧）都进同一格。因为客户端挑端口时不是每试一个端口就把整个函数算一遍，而是先算一次端口为 0 时的哈希值，再给每个候选端口加上端口号：

源码 `net/ipv4/inet_hashtables.c:1242-1243`：

```c
	hash_port0 = inet_ehashfn(net, inet->inet_rcv_saddr, 0,
				  inet->inet_daddr, inet->inet_dport);
```

后面检查候选端口是否已被占用时，传进去的就是这个加出来的值（`net/ipv4/inet_hashtables.c:1122` 到 `net/ipv4/inet_hashtables.c:1124`）。这个值必须等于以后收包时、连接记录插进表时 `inet_ehashfn` 对真实端口算出来的值，记录才会放在以后查得到的那一格。如果函数返回固定的数 K，这里得到的是 K 加端口，和以后的 K 对不上，记录会存进一个以后永远查不到的格子，连接建不起来。返回本机端口时，端口为 0 的结果是 0，加上端口还是端口，等式成立，这是保持它成立的最小改法。代价是只有服务端一侧（同一个端口上的所有连接）挤在一格，客户端一侧仍然分散；这正是第四篇 §6.1、§6.2 讲的早年 80 端口上所有连接挤在一格的情形，也是这个实验要看的一侧。§4 一览表里这一节那一行写的就是这处改动。

为什么改这一处就够。所有算格子号的地方都经过它：查找（`net/ipv4/inet_hashtables.c:541`）、插入（经 `sk_ehashfn`，`net/ipv4/inet_hashtables.c:56`）、客户端挑端口（`net/ipv4/inet_hashtables.c:1242`）。在 7.0 的 `net`、`include` 里直接调用它的只有这三处；另有几处把它当参数传下去，用在几个监听套接字共用一个端口时挑其中哪一个，算的不是连接表的格子号，下面单独说。UDP 用自己的 `udp_ehashfn`，不经过它（`net/ipv4/udp.c:417`），IPv6 的记录走另一个函数（`net/ipv4/inet_hashtables.c:52`），不受影响，这次实验也没有用 IPv6。

同一件事别处还有没有把关：存着的哈希值只是预筛，不是把关；改了以后服务端那一格里所有记录的哈希值都相等，预筛一条也筛不掉，沿链时每一条都要走 `inet_match`。格子的锁由同一个哈希值决定，所以 9000 端口上所有连接的插入、删除、查重都用同一把锁。这两样都留着没改，它们造成的代价正是实验要量的。

补丁里"只在不是初始网络命名空间的连接上生效"这一句，是因为实验用另建的命名空间当 client、router、server，虚拟机自己的 ssh 连接在初始命名空间里，哈希照旧，不能被这个改动弄断。两个命名空间的记录和初始命名空间的记录挂在同一张表里，靠比对时的命名空间一项区分；表里 9000 端口那一格因此会被服务端的记录拉长，虚拟机自己的连接如果恰好落在那一格，查找会变慢，这次没有测。还有一处没有测：同一个函数的返回值也被选 SO_REUSEPORT 监听 socket 的地方用（`net/ipv4/inet_hashtables.c:397`），在非初始命名空间里那里也会变成只看本机端口；实验不用 SO_REUSEPORT。

### §6.4 两种内核各跑一遍

搭法：三个命名空间 client、router、server，两段虚拟网线，没加延迟、没加丢包、没限速。路由器上关掉早期查表，免得转发的包在那里也查一遍表、把路由器一侧的查找算进来。client 的本地端口范围放宽到 1024 到 65535（64512 个），才装得下 50000 条到同一个地址和端口的连接；server 的 accept 队列上限和握到一半的队列上限都调到 65535。server（`lk_server`）是单线程 epoll 程序，client（`lk_client`）负责建连接和来回发字节；server 接受所有连接，收到 1 个字节就原样回；client 和 server 的所有连接都设了 SO_LINGER 为 0、关了 Nagle。

步骤：

1. 搭好三个命名空间，起 server 和 client，client 从管道里读命令。
2. 分四档累计增长连接：1000、5000、20000、50000 条，每一档最多长 100 秒，记每档新建连接的用时，以及每长 1000 条平均每条用时（日志里的 `STEP` 行）。
3. 每一档里，不开跟踪工具，在三条连接上各来回 2000 趟（每趟发 1 个字节、收回 1 个字节，另有 200 趟热身不记）：最先建的 old、中间的 mid、最后建的 new，记一来一回的中位数。
4. 开 bpftrace，在 old 和 new 上各来回一段：`lookup.bt` 量服务端一侧每次查表的耗时（2000 趟）；`chain.bt` 每 10 次查找抽 1 次、每一侧最多抽 20 次，从链头往后数，数出被找到的记录排第几、这一格的链有多长（400 趟）。

![§6 实验：同一批连接，进表以后链有多长](pics/05-02-lookup-exp.svg)

图上两栏对着画同一套实验：没改的内核里连接散在表里各格，每格只有几条；改过的内核里服务端一侧的连接全在第 9000 格，old 排在链尾、new 排在链头。

两种内核各把整套脚本跑 3 遍，每遍 244 到 247 秒（没改）和 361 到 363 秒（改过）。结果（下面的数，没改的内核是 7.0.0-lab00，改过的是 7.0.0-lab02；三遍的数写成中位数（最小到最大），逐遍列出的数按第 1、2、3 遍排。和时间有关的数只能看量级和范围：两台实验机有时同时在跑，三遍之间的差别就包含了这种干扰，见 §2.5）：

建连接的用时：

| 量 | 没改的 7.0.0-lab00 | 改过的 7.0.0-lab02 |
|---|---|---|
| 第 1 档，建 1000 条用时（秒） | 0.008（0.007 到 0.011） | 0.026（0.026 到 0.029） |
| 第 2 档，新建 4000 条用时（秒） | 0.031（0.027 到 0.038） | 0.568（0.542 到 0.579） |
| 第 3 档，新建 15000 条用时（秒） | 0.114（0.113 到 0.119） | 23.3（22.9 到 25.7） |
| 第 4 档，100 秒上限内长到多少条 | 三遍都到了 50000，新建 30000 条用 27.1 秒（26.8 到 27.4） | 三遍都在 100 秒时停下，没到 50000：37072 / 38453 / 36652 |
| 每建一条的平均用时（毫秒，第 1 遍的 `STEP` 行） | n=1000：0.011；10000：0.007；20000：0.008；32000：0.009；33000：0.978；36000：1.272；50000：1.740 | n=1000：0.026；5000：0.224；10000：0.801；20000：2.993；30000：4.865；32000：5.432；33000：8.524；36000：10.421 |

链有多长、目标记录排第几（chain.bt 数出来的，服务端一侧，每个位置抽到的格子）：

| 量 | 没改的 7.0.0-lab00 | 改过的 7.0.0-lab02 |
|---|---|---|
| 5000 条时 old 所在格的链长 / 它排第几 | 1 / 1、2 / 2、1 / 1 | 5000 / 5000，三遍都一样 |
| 20000 条时同上 | 1 / 1、4 / 4、2 / 2 | 20002 / 20002、20000 / 20000、20002 / 20002 |
| 最后一档 old 所在格的链长 / 排第几 | 2 / 2、6 / 6、2 / 2（连接数 50000） | 37074 / 37074、38455 / 38455、36654 / 36654（连接数 37072、38453、36652） |
| 最后一档 new 所在格的链长 / 排第几 | 2 / 1、4 / 1、5 / 1 | 37074 / 1、38455 / 1、36654 / 1 |
| 客户端一侧抽到的链长（最大） | 3 到 6 | 1 到 2 |

没改的内核这一列只是抽到的那几格，不是全表的分布；全表的分布没有量（遍历全表被内核的验证器拒绝了）。服务端一侧抽到的格子，改过的内核里只有一个，格子号 9000（`CH side=srv slot=9000`）。

查一次表的耗时（lookup.bt，kprobe 到 kretprobe 之间，纳秒，服务端一侧的平均值；这个数里含 kprobe 本身的开销，没改的内核上常见的 600 到 850 就是这个开销加上正常的查找）：

| 量 | 没改的 7.0.0-lab00 | 改过的 7.0.0-lab02 |
|---|---|---|
| 1000 条，old | 685（683 到 763） | 19607（19027 到 19915） |
| 5000 条，old | 747（674 到 760） | 107315（103186 到 110430） |
| 20000 条，old | 768（751 到 775） | 1077264（1025770 到 1238950） |
| 最后一档，old | 814（787 到 856） | 2148029（2088449 到 2175470） |
| 最后一档，new | 708（622 到 799） | 738（652 到 753） |
| 最后一档，客户端一侧（old 那个窗口里） | 809（800 到 955） | 1004（996 到 1036） |

一来一回的往返时间（不开跟踪工具，中位数，微秒）：

| 量 | 没改的 7.0.0-lab00 | 改过的 7.0.0-lab02 |
|---|---|---|
| 1000 条：old / new | 27.0（23.9 到 28.0）/ 27.7（26.9 到 28.1） | 43.7（41.3 到 45.1）/ 26.1（23.9 到 27.3） |
| 5000 条：old / new | 28.2（26.6 到 29.9）/ 28.1（27.6 到 28.9） | 121.7（117.2 到 129.6）/ 24.2（23.2 到 25.8） |
| 20000 条：old / mid / new | 25.6（24.5 到 28.7）/ 27.9（26.8 到 28.8）/ 26.8（26.8 到 28.4） | 1176（1031 到 1248）/ 337（289 到 368）/ 28.1（24.8 到 29.0） |
| 最后一档：old / mid / new | 25.8（23.0 到 28.4）/ 28.0（24.8 到 28.2）/ 25.8（25.0 到 28.7） | 2135（2003 到 2256）/ 999（985 到 1003）/ 24.5（23.5 到 30.0） |

没改的内核各位置、各遍都在 23 到 30 微秒之间。内存：没改的 50000 条（两端合计）可用内存掉了 196 到 215 MB，改过的在 36652 到 38453 条时掉了 91 到 145 MB；受页缓存影响，只能说一两百 MB，不拿来算每条连接占多少。

改过的内核里，最后一档 old 那个窗口里 chain.bt 的输出（来自 mod-L50000.log；没改的内核同一位置抽到的是 `slot=23692 pos=2 len=2`，来自 base-L50000.log）：

```
CH side=srv slot=9000 pos=37074 len=37074
CH side=cli slot=15804 pos=2 len=2
CH side=srv slot=9000 pos=37074 len=37074
CH side=cli slot=15804 pos=2 len=2
```

和预计对一下。预计一，同一个端口上的所有连接落进同一格，链长等于连接数：对上，而且是直接数出来的。改过的内核里服务端一侧只有格子 9000 一格，链长在 1000 和 5000 条时恰好等于连接数，old 排在链尾，new 排在链头（新插的挂在链头）。有一处和预计差一点：20000 条时三遍里有两遍多出 2 个（20002），最后一档三遍都多出 2 个（37074 对 37072 条，38455 对 38453，36654 对 36652）。多出的两个是谁，没有查清；从补丁看，客户端自己的记录里本机端口是 9000 和 41768（9000 加格数 32768）的，哈希值也是 9000 与上 32767，会进同一格，可能就是这两个，日志里没有记下多出来的是哪两条，没有验证。没改的内核里同一批连接散在 32768 格里，抽到的格子链长 1 到 6。

预计二，查表耗时随链长线性涨：对上。同一个 old 位置，平均耗时除以链长，1000 条约 19 到 20 纳秒，5000 条约 21 到 22 纳秒，20000 条和最后一档约 51 到 62 纳秒。这是算出来的，不是逐步量的，而且耗时里含 kprobe 的开销。链长超过 5000 以后每一步变贵，这次没有查清为什么；"链太长缓存放不下"只是一个想法，没有验证。new 那条排在链头，耗时和没改的内核一样（700 纳秒上下，主要是 kprobe 的开销）。客户端一侧不受影响（链长 1 到 2），耗时 1004 纳秒，比没改的 809 略高，没有查清，可能是同一台机器上服务端那一侧走长链带来的缓存影响，没有验证。往返时间也是这个样子：old 位置在 20000 条时是没改的内核的四十多倍（1176 对 25.6 微秒），最后一档约 80 倍（2135 对 25.8 微秒），new 位置和没改的一样。往返时间每遍差约一成，开 bpftrace 前后（`rtt_old_bt_p50_us`）在改过的内核上差别不大，没改的内核上开了 bpftrace 多 5 到 10 微秒左右。

预计三，新连接的建立时间随已有连接数涨，总用时随连接数的平方涨：大体对上。从源码读出来的是每个 SYN 在服务端沿链走三次；每建一条的用时从 0.026 毫秒涨到 10 毫秒，随连接数大致线性增长，只是 5000 到 10000 条（涨 3.6 倍）、10000 到 20000 条（涨 3.7 倍）涨得比连接数翻倍还快。这里有一个很粗的核对：20000 条时 old 的一次查表约 1.08 毫秒，走三次约 3.2 毫秒，和 `STEP n=20000` 的 2.993 毫秒量级一致；这个算法把 old 的耗时当成"走完整条链"的耗时，是估算，不是测量。建连接在 50000 条之前就撞上了每档 100 秒的上限，三遍分别只到 36652、37072、38453 条，所以"建完 50000 条要多久"没有数，只能说 100 秒只建了约 37000 条，而且每条越来越慢。

有三处日志里要读清楚。第一，两种内核在 33000 条前后每建一条的用时都跳了一下：没改的从 0.009 毫秒跳到约 1 毫秒（`STEP n=32000` 到 `n=33000`），改过的从 5.4 跳到 8.5 毫秒。从源码看，客户端在程序没有用 IP_LOCAL_PORT_RANGE 这个套接字选项指定范围的情况下，先扫和范围下限同奇偶的端口（`net/ipv4/inet_hashtables.c:1067`、`net/ipv4/inet_hashtables.c:1084`），1024 到 65535 里这一类约 32256 个，用完以后要去扫另一类（`net/ipv4/inet_hashtables.c:1146` 到 `net/ipv4/inet_hashtables.c:1149`），每个新连接多试很多端口。这是客户端挑端口的行为，不是补丁引起的；改过的内核在 33000 条以后的数里也包含这一项，不能把 33000 条以后的增长全算到补丁头上。这个解释是读源码和时间点吻合得出来的，没有数每次试了多少个端口。

第二，server 是单线程 epoll 程序，accept 比 client 的 connect 慢：mod-L50000.log 里 `ACC n=37000 t=292` 秒，client 100 秒就连了 37072 条。内核握完手就算连上，所以连接数以 client 为准；这段时间里测的往返时间是正常的，new 那条测之前有 200 趟热身。

第三，这次实验里发包的都是正常的程序和正常的连接，没有自己造包。没有测到的是真实的攻击：外面的人构造地址让连接落进同一格。这次是把哈希函数改了，让正常的连接全进一格，量到的是"进了同一格以后的代价"，不是"攻击者能不能做到"。

### §6.5 不这样做，还能怎么做

| 做法 | 代价，或者违反哪条硬条件 | 谁这么做过 |
|---|---|---|
| 去掉散列：连到同一个端口的连接全进一格的链（这次实验做的，对服务端一侧） | 查找和建连接的代价随连接数涨，C8·一台机器上很多程序没有被违反，是"做到了但贵"。量到的：20000 条时 old 位置往返 1176 微秒，没改的 25.6 微秒；最后一档 2135 对 25.8 微秒；建连接时 100 秒只到约 37000 条，没改的新建最后 30000 条用了 27 秒 | Linux 0.98 只按本地端口的低 6 位选 64 格中的一格（第四篇 §6.1） |
| 按四个数算格子，但算法固定、没有随机数 | 外面的人知道算法，就能造出一批地址让所有连接落进同一格，退化成上一行。这次没有测攻击，没有量到数 | 2.1.28 到 2.6.22 的做法是把四个数异或；2007 年的提交说明讲了僵尸网络的威胁（第四篇 §6.3） |
| 不用哈希表，按四个数排序，用树存 | 最坏情况是对数级，不会被伪造地址拉成线性；代价是每次插入删除要重新平衡，查找要在多层之间跳、不利于缓存，读的时候不加锁也更难做。这是从做法本身推出来的，这次没有跑，没有量到数 | 没有核对过出处 |

7.0 选的是第二行加上随机数：四个数加两个随机数算格子，读的时候不加锁，格数按内存大小在开机时定。付出的代价是：连接多了以后链仍然有长有短，平均链长约等于记录数除以格数（实验里没改的内核 50000 条连接、两端合计约 100000 条记录、32768 格，约 3.05，是算出来的；抽到的格子链长 2 到 6）。每次查找都要先算一遍哈希，再沿链比；这笔代价这次没有单独量。

### §6.6 和硬条件对一下

| 硬条件 | 在这个零件上的意思 | 源码里对付它的是哪一处 |
|---|---|---|
| C8·一台机器上很多程序 | 包里没有 fd，只有四个数，要凭它们找到记录 | `inet_ehashfn` 算格子（`net/ipv4/inet_hashtables.c:33`）；`__inet_lookup_established` 沿链找（`net/ipv4/inet_hashtables.c:527`） |
| C7·进程不一定在场 | 表里挂的是连接记录，不是进程或 fd，进程死了以后包照样能找到记录 | 插入在软中断里做，不靠进程（`net/ipv4/inet_hashtables.c:705`，调用者 `net/ipv4/inet_connection_sock.c:1148`） |
| C6·两端只能靠包对齐状态 | 握到一半的记录也要能被握手的第三个包凭四个数找到 | 握到一半的记录和握完的记录放在同一张表，同一个哈希值，第三个包到了原位替换（`net/ipv4/tcp_ipv4.c:1789`、`net/ipv4/inet_hashtables.c:723`） |

这一节可以带走的做法：第一，算哈希时混进一个开机随机取的数，外面的人就算不出哪些连接会落进同一格，造不出冲突；它出现在这一节的 `inet_ehashfn`，混进了开机时的随机数和每个命名空间自己的随机数。第二，读的人不拿锁、拿到东西后先加引用再核对一遍、走到链尾再核对尾巴上的标记；它出现在这一节的 `__inet_lookup_established`，换个系统，凡是读远多于写的共享表，都可以这样让读的人不排队。

问题：包找到了连接记录，包本身在内核里是个什么东西？它从网卡进来、在各层之间传、还要留一份底稿等着重发，这几处用的是同一块内存吗？这是 §7 包的容器的事。

## §7 包的容器

先说结论：TCP 发包时，发送队列里留着一份底稿，真正发出去的是第二个容器，两个容器共用同一块数据，所以每发一次不用再拷数据。这次改掉这个共用：在另建的网络命名空间里，每次发送都把整包数据另拷一份。传 16 GiB，没改的内核用时 1.05 秒，改过的 2.26 秒（九次的中位数，两边的范围不重叠）。用时为什么变长，没有查清。对上的是 C1·发包带上指纹。

### §7.1 它在源码里是什么

程序交给 TCP 的数据，在内核里装在包的容器（sk_buff）里：一个头，加一块数据区。头里记着这个包多长、数据区从哪里开始、算在哪条连接名下，数据区里放数据。因为 C1·发包带上指纹：包交给网络以后可能丢，所以发出去的不能是唯一的一份，发送队列里要留一份底稿，等对方确认。要解决的是：留底稿，又不想每发一次就把数据多拷一遍。所以有了克隆（skb_clone）：新分配一个头，数据区不拷，两个头指向同一块数据，用一个计数记着有几个头在用它。底稿的来龙去脉第三篇 §2.3 讲过，容器怎么一步步变成现在的样子第四篇 §7 讲过，这里只看 7.0 里发送这一路用到的东西。

| 结构体 | 字段 | 文件和行号 | 是什么 |
|---|---|---|---|
| `struct sk_buff` | `len`、`data_len` | `include/linux/skbuff.h:934`、`include/linux/skbuff.h:935` | 这个包一共有多少字节数据；其中放在内存页里（不在容器自带的数据区里）的有多少。`data_len` 不为 0，说明有一部分数据在页里 |
| `struct sk_buff` | `head`、`data`、`tail`、`end` | `include/linux/skbuff.h:1092`、`include/linux/skbuff.h:1094` | 容器自带的数据区（线性区，地址连续的一块）的起点、当前数据的起点和终点、线性区的终点；各层加头就是把 `data` 往前挪 |
| `struct sk_buff` | `truesize` | `include/linux/skbuff.h:1096` | 这个容器实际占的内存，发送时计入连接的发送内存（`net/ipv4/tcp_output.c:1601`） |
| `struct sk_buff` | `cloned` | `include/linux/skbuff.h:955` | 为 1 表示数据区可能被别的容器共用 |
| `struct sk_buff` | `fclone` | `include/linux/skbuff.h:957` | 这个容器是不是和另一个容器一次分配出来的一对里的一个 |
| `struct skb_shared_info` | `nr_frags`、`frags[]` | `include/linux/skbuff.h:596`、`include/linux/skbuff.h:628` | 放在页里的那部分数据的清单：每格记页、页内偏移、长度 |
| `struct skb_shared_info` | `dataref` | `include/linux/skbuff.h:612` | 数据区被几个容器共用，克隆一次加 1 |
| `struct sock` | `sk_write_queue`、`tcp_rtx_queue` | `include/net/sock.h:486`、`include/net/sock.h:484` | 发送队列（还没发出去的底稿）；重发队列（发出去、等确认的底稿） |

数据区的末尾紧跟着 `skb_shared_info`（`skb_shinfo` 取的就是数据区的终点，`include/linux/skbuff.h:1783`），所以数据区和共用计数在同一块内存里。克隆出来的第二个头有自己的 sk_buff，但 `head`、`data`、`end` 指向同一块数据区。结构体原文，摘到 `dataref` 为止：

源码 `include/linux/skbuff.h:593-612`：

```c
struct skb_shared_info {
	__u8		flags;
	__u8		meta_len;
	__u8		nr_frags;
	__u8		tx_flags;
	unsigned short	gso_size;
	/* Warning: this field is not always filled in (UFO)! */
	unsigned short	gso_segs;
	struct sk_buff	*frag_list;
	union {
		struct skb_shared_hwtstamps hwtstamps;
		struct xsk_tx_metadata_compl xsk_meta;
	};
	unsigned int	gso_type;
	u32		tskey;

	/*
	 * Warning : all fields before dataref are cleared in __alloc_skb()
	 */
	atomic_t	dataref;
```

TCP 发送的数据不放在线性区里，放在内存页里，下一节第一站会看到。所以一个装六万字节的容器，线性区几乎是空的，数据在页里。

![§7 源码里的这条路](pics/05-03-skb-path.svg)

图的左边是几个会发包的入口，汇到同一个发送函数；中间红色的是这次改的判断，三条出路分别是克隆、只拷线性区、整份拷贝；右边是新容器交给下面去发，底稿留在重发队列里。

### §7.2 顺着一条路读下来

先给调用链，从程序 write 一路到克隆：

```
tcp_sendmsg                    net/ipv4/tcp.c:1460
  tcp_sendmsg_locked           net/ipv4/tcp.c:1130
    tcp_push_one               net/ipv4/tcp_output.c:3255
      tcp_write_xmit           net/ipv4/tcp_output.c:2966
        tcp_transmit_skb       net/ipv4/tcp_output.c:1708（内联）
          __tcp_transmit_skb   net/ipv4/tcp_output.c:1512（被改的判断在这个函数里）
            skb_clone          net/core/skbuff.c:2098
```

进到被改的函数、并且要求克隆的入口不止这一条。下表是它们，和改过的内核上传 128 MiB 时每条路各调了几次 `skb_copy`（调用栈来自 `mod-K.log`，下面 §7.4 里有其中次数最多的一条；次数是把各条栈后面的数加起来的）：

| 谁在动 | 入口 | `mod-K.log` 里的次数 |
|---|---|---|
| 程序 write，攒满一个容器就发；一批攒满了一起发；write 结束时收尾 | `tcp_sendmsg_locked` 里调 `tcp_push_one`（`net/ipv4/tcp.c:1408`）、调 `__tcp_push_pending_frames`（`net/ipv4/tcp.c:1406`）；`tcp_push`（`net/ipv4/tcp.c:751`）里调同一个函数 | 1502；129；14 |
| 收到对方的包，接着发 | `tcp_rcv_established`（`net/ipv4/tcp_input.c:6519`）里调 `__tcp_push_pending_frames` | 203 和 380（两个调用点） |
| 程序关连接，发结束包；发起连接，发第一个包 | `tcp_send_fin`（`net/ipv4/tcp_output.c:3803`）；`tcp_connect`（`net/ipv4/tcp_output.c:4296`） | 2；1 |
| 重发、零窗口询问、路径 MTU 探测 | `__tcp_retransmit_skb`（`net/ipv4/tcp_output.c:3677`）、`tcp_write_wakeup`（`net/ipv4/tcp_output.c:4588`）、`tcp_mtu_probe`（`net/ipv4/tcp_output.c:2777`） | 这次 128 MiB 的日志里没有出现 |

第一站，数据怎么进容器。`tcp_sendmsg_locked` 先要一个容器（`tcp_stream_alloc_skb`，用 `alloc_skb_fclone` 一次分出一对头，`net/ipv4/tcp.c:945`），线性区只有 `MAX_TCP_HEADER` 那么大（`include/net/tcp.h:72`），整段留给各层的头。然后把程序的数据拷进内存页，把页记进 `frags[]`：

源码 `net/ipv4/tcp.c:1331-1339`：

```c
			/* Update the skb. */
			if (merge) {
				skb_frag_size_add(&skb_shinfo(skb)->frags[i - 1], copy);
			} else {
				skb_fill_page_desc(skb, i, pfrag->page,
						   pfrag->offset, copy);
				page_ref_inc(pfrag->page);
			}
			pfrag->offset += copy;
```

这几行前面是 `skb_copy_to_page_nocache` 把数据从程序拷进页。`merge` 为真，就是接在上一格后面，把那一格的长度加大；否则新开一格，记下页、页内偏移、长度，并给页的引用加 1。一页是 32 KiB（`SKB_FRAG_PAGE_ORDER` 是 `get_order(32768)`，`include/net/sock.h:3053`），所以六万字节的数据在两三块页里。数据从这里起放在内核自己的页里，进程退出了页还在，这是 C7·进程不一定在场 的要求。按源码看，后面的克隆不拷数据，发送这一头程序的数据只在这里拷一次。

第二站，`__tcp_transmit_skb` 里拿新容器：

源码 `net/ipv4/tcp_output.c:1532-1548`：

```c
	if (clone_it) {
		oskb = skb;

		tcp_skb_tsorted_save(oskb) {
			if (unlikely(skb_cloned(oskb)))
				skb = pskb_copy(oskb, gfp_mask);
			else
				skb = skb_clone(oskb, gfp_mask);
		} tcp_skb_tsorted_restore(oskb);

		if (unlikely(!skb))
			return -ENOBUFS;
		/* retransmit skbs might have a non zero value in skb->dev
		 * because skb->dev is aliased with skb->rbnode.rb_left
		 */
		skb->dev = NULL;
	}
```

`clone_it` 为真时，传进来的是发送队列里的底稿，先存进 `oskb`，再换一个新容器去发。默认是克隆。底稿的数据区已经被别的容器共用着（`skb_cloned`，也就是 `dataref` 不是 1）时，改用 `pskb_copy`。为什么要改：从源码推，上一份克隆还没离开本机时，它已经在共用数据区前面的空地里写过头，第二份克隆不能写同一块地方；这是推的，注释里没有写，也没有量过。后面往新容器上加 TCP 头、算校验和、交给下面去发，都在新容器上做，底稿原样留在队列里。

发完以后，`tcp_event_new_data_sent`（`net/ipv4/tcp_output.c:89`）把底稿从发送队列摘下来，插进重发队列（`net/ipv4/tcp_output.c:97`、`net/ipv4/tcp_output.c:98`），等确认。底稿什么时候删，第三篇 §6.6 讲过：确认回来才删。

第三站，三个拷贝函数各拷什么。先看现在用的 `skb_clone`：

源码 `net/core/skbuff.c:2108-2124`：

```c
	if (skb->fclone == SKB_FCLONE_ORIG &&
	    refcount_read(&fclones->fclone_ref) == 1) {
		n = &fclones->skb2;
		refcount_set(&fclones->fclone_ref, 2);
		n->fclone = SKB_FCLONE_CLONE;
	} else {
		if (skb_pfmemalloc(skb))
			gfp_mask |= __GFP_MEMALLOC;

		n = kmem_cache_alloc(net_hotdata.skbuff_cache, gfp_mask);
		if (!n)
			return NULL;

		n->fclone = SKB_FCLONE_UNAVAILABLE;
	}

	return __skb_clone(n, skb);
```

它只分配一个头：发送路径的容器是一对头一次分配的，`fclone` 标着是原件，第二个头事先备好，克隆直接取用；否则从 `skbuff_cache` 要一个。然后 `__skb_clone`（`net/core/skbuff.c:1608`）把 `len`、`data_len`、`head`、`data`、`tail`、`end` 原样抄给新头，把 `dataref` 加 1，两个头都标上 `cloned`。数据区一个字节不拷。这对头一次分配的做法，第四篇 §7.3 讲过来历。

再看这次要换成的 `skb_copy`：

源码 `net/core/skbuff.c:2190-2205`：

```c
	headerlen = skb_headroom(skb);
	size = skb_end_offset(skb) + skb->data_len;
	n = __alloc_skb(size, gfp_mask,
			skb_alloc_rx_flag(skb), NUMA_NO_NODE);
	if (!n)
		return NULL;

	/* Set the data pointer */
	skb_reserve(n, headerlen);
	/* Set the tail pointer and length */
	skb_put(n, skb->len);

	BUG_ON(skb_copy_bits(skb, -headerlen, n->head, headerlen + skb->len));

	skb_copy_header(n, skb);
	return n;
```

它按线性区加页里数据的总和（`skb_end_offset(skb) + skb->data_len`，`net/core/skbuff.c:2191`）新分配一块线性区，用 `skb_copy_bits`（`net/core/skbuff.c:2202`）把线性区和所有页里的数据全拷进去。新容器的 `data_len` 是 0，数据全在线性区里，和原来的容器什么也不共用。函数前的注释自己写着，它会把非线性的容器变成线性的。中间还有一个 `pskb_copy`（最后调 `__pskb_copy_fclone`，`net/core/skbuff.c:2226`）：只拷线性区，页里的数据只是把 `frags[]` 的清单抄过去、给每个页的引用加 1，不拷页里的数据。三个函数的区别：

| 函数 | 新分配 | 线性区 | 页里的数据 | 和原来的容器共用什么 |
|---|---|---|---|---|
| `skb_clone` | 一个头 | 不拷 | 不拷 | 整块数据区（`dataref` 加 1） |
| `pskb_copy` | 头加一块线性区 | 拷 | 不拷，只抄清单、给页加引用 | 页 |
| `skb_copy` | 头加一块装得下全部数据的线性区 | 拷 | 拷进线性区 | 什么也不共用 |

TCP 发送的数据在页里，线性区几乎是空的，所以 `pskb_copy` 拷的只有线性区里那一点内容，只有 `skb_copy` 才会把数据整份多拷一遍。这次换成 `skb_copy`，不换成 `pskb_copy`，原因在这里。

### §7.3 改的那一处

改的是上面那个判断的第三支：在不是初始网络命名空间的连接上，克隆换成整份拷贝。

```diff
--- a/net/ipv4/tcp_output.c
+++ b/net/ipv4/tcp_output.c
@@ -1535,6 +1535,9 @@
 		tcp_skb_tsorted_save(oskb) {
 			if (unlikely(skb_cloned(oskb)))
 				skb = pskb_copy(oskb, gfp_mask);
+			/* tcp-lab 03: 在非初始网络命名空间里，每次发送都把数据整份拷贝一遍，不和留着重发的底稿共用 */
+			else if (!net_eq(sock_net(sk), &init_net))
+				skb = skb_copy(oskb, gfp_mask);
 			else
 				skb = skb_clone(oskb, gfp_mask);
 		} tcp_skb_tsorted_restore(oskb);
```

为什么改这一处就够。所有要求克隆的发包都经过这个函数：首发（`net/ipv4/tcp_output.c:3064`）、重发（`net/ipv4/tcp_output.c:3677`）、零窗口询问、路径 MTU 探测、第一个 SYN。`mod-K.log` 里取到的每一条调用栈，最上面都是 `skb_copy` 被 `__tcp_transmit_skb` 调用，没有第二个调用者。`clone_it` 为 0 的调用（发 RST 的 `net/ipv4/tcp_output.c:3874`、发确认的 `net/ipv4/tcp_output.c:4503`、零窗口询问和保活用的空包的 `net/ipv4/tcp_output.c:4542`）自己分配新容器，不经过这个判断，本来就不共用数据。

同一件事别处有没有把关：

1. `skb_cloned` 那一支留着。改过以后底稿不再被克隆，这一支几乎走不到：`__pskb_copy_fclone` 在 N 步里，两种内核各三遍都是 0 次（`logs/base-summary.run1.txt` 到 `run3.txt`，`logs/mod-summary.run1.txt` 到 `run3.txt`，`N___pskb_copy_fclone_calls`）。
2. 重发时头部空间不合适（超过 0xFFFF 等）的情况，源码在 `net/ipv4/tcp_output.c:3663` 自己用 `__pskb_copy` 拷一份再发，用不着改。
3. `tcp_send_synack` 里对被克隆的 SYN 自己做 `skb_copy`（`net/ipv4/tcp_output.c:3903`）：要给这个包改标志，先拷一份私有的。7.0 本来就是谁要改数据谁拷。
4. `tcp_stream_alloc_skb` 一次分出一对头（`net/ipv4/tcp.c:945`）：留着不改。改过以后这一对里的第二个头用不上，白占着一点内存，占多少没有量，不影响对错。

补丁里"只在不是初始网络命名空间的连接上生效"这一句，是因为实验用另建的网络命名空间当 client、router、server 三台机器（网络命名空间：一台机器里互相隔开的几套网络，各有各的网卡、路由和连接表），虚拟机自己的 ssh 在初始命名空间里，走原来的克隆，不会被这个改动拖慢。代价是命名空间里的所有连接都被改，包括 server 一侧回那一个字节的那条连接。

### §7.4 两种内核各跑一遍

搭法：三个命名空间 client、router、server，两段虚拟网线，和前几篇一样（§2.4）；这次路上不加延迟、不加丢包、不限速。client 的发送程序钉在 CPU 0，server 的接收程序钉在 CPU 2。程序是同一个小脚本：client 每次调用 sendall 交 1 MiB，交完关掉写的一头，等 server 回一个字节；server 每次读 1 MiB，读到连接结束再回那一个字节。veth 上收包一侧的处理借的是发送方那次调用的时间（§3.4 步骤 10、步骤 11 同样的情形），所以整机的 CPU 数里也包含接收一侧。整套（T、N、A、K）每种内核跑 3 遍，每遍重新搭网络；T 步每遍里又传 3 次，所以时间类的量每种内核有 9 个值。

步骤：
1. T 步（每个日志开头记 `uname -r`，核对是 7.0.0-lab00 还是 7.0.0-lab03）：client 向 server 传 16 GiB（17179869184 字节），一次一条连接，重复 3 次，不开任何跟踪；量用时、整机 CPU（`/proc/stat` 前后相减）、发送进程自己的系统态时间。
2. N 步：传 512 MiB，用 bpftrace 在 `skb_clone`、`skb_copy`、`__pskb_copy_fclone` 三个函数入口各挂一个探针，数调用次数（整台机器）。
3. A 步：同样传 512 MiB，bpftrace 在 `kmem:kmalloc` 这个跟踪点上数每次 4096 字节以上的内核内存分配，按调用点分组，记次数、申请字节、实际给的字节。
4. K 步：传 128 MiB，取 `skb_copy` 的调用栈；两种内核都跑，没改的内核预计一次都没有。

![§7 实验：同样的传输，两种内核](pics/05-03-skb-exp.svg)

图上下两栏对着画同一条路：没改的内核里发送队列的底稿和发出去的副本共用数据；改过的内核里副本自己带一份数据。数都标在图上，和下面的表一致。

结果（T 步每格是 9 次的中位数，括号里是最小到最大；其余每格是三遍各自的数，用 / 隔开）：

| 量 | 没改的 7.0.0-lab00 | 改过的 7.0.0-lab03 |
|---|---|---|
| 传 16 GiB 用时（秒） | 1.05（0.99~1.20） | 2.26（2.19~2.45） |
| 吞吐（Gbit/s） | 131（115~139） | 60.8（56.0~62.8） |
| 整机 CPU 忙的秒数 | 1.99（1.90~2.25） | 3.60（3.47~3.79） |
| 其中系统态 | 1.59（1.50~1.80） | 2.55（2.45~2.65） |
| 其中软中断 | 0.35（0.30~0.38） | 0.89（0.82~0.99） |
| 发送进程自己的系统态 | 1.03（0.97~1.19） | 2.24（2.17~2.35） |
| 传 512 MiB 里 `skb_clone` 的次数 | 8723 / 8712 / 8721 | 1 / 0 / 0 |
| 传 512 MiB 里 `skb_copy` 的次数 | 0 / 0 / 0 | 8819 / 8848 / 9046 |
| `__pskb_copy_fclone` 的次数 | 0 / 0 / 0 | 0 / 0 / 0 |
| 平均每个容器带的字节（发送量除以两个函数的次数之和） | 61546 / 61624 / 61560 | 60869 / 60677 / 59348 |
| 传 512 MiB 里 4096 字节以上、来自 `__alloc_skb` 的分配次数 | 88 / 80 / 88 | 8791 / 8808 / 8822 |
| 这些分配申请的字节 | 360448 / 327680 / 360448 | 1077055488 / 1069408256 / 1057357824 |

和时间有关的数（用时、吞吐、CPU 秒数）是在两台实验机有时同时跑的情况下量的，只能看量级和范围（§2.5）。用时这一行，两种内核的 9 个值范围不重叠（1.20 对 2.19），中位数之比约 2.2。每次传输的原始数在 `base-T.log`、`mod-T.log` 里（`wall_s`、`goodput_gbit_s` 等行），三遍的汇总在 `*-summary.runN.txt` 里。

两种内核的 `TcpOutSegs` 都约 3563.5 万（每遍累计 3 次传输），报文段数一样。`TcpRetransSegs`：没改的三遍是 257、1524、494，改过的是 31、0、346。路上没有人为加丢包，这些重发是哪来的没有查，三遍差别很大，不能拿来比。

N 步最后一行，第一行来自 `base-N.log`，第二行来自 `mod-N.log`（这是第 3 遍，三遍的数在 `*-summary.runN.txt` 里）：

```
@c[fentry:vmlinux:skb_clone]: 8721
```

```
@c[fentry:vmlinux:skb_copy]: 9046
```

K 步里次数最多的一条栈，来自 `mod-K.log`（脚本取 8 层，去掉 bpf 开头的行以后剩 5 层）；没改的内核的 `base-K.log` 里 `skb_copy` 一次都没有，只有 `Attached 1 probe`：

```
@st[
        skb_copy+8
        __tcp_transmit_skb+1812
        tcp_write_xmit+1548
        tcp_push_one+72
        tcp_sendmsg_locked+696
]: 1502
```

和预计对一下。

调用次数。预计：每个容器约 6.4 万字节，512 MiB 约 8400 次，没改的内核里全是 `skb_clone`，改过的里全是 `skb_copy`。实际：没改的内核 `skb_clone` 8712 到 8723 次，改过的内核 `skb_copy` 8819 到 9046 次，`skb_clone` 降到 0 到 1 次，方向对。比预计的次数略多，平均每个容器 59348 到 61624 字节，比预计的 63712 小。估计是窗口没开满时切出了更小的容器，这一点没有单独验证。

吞吐。预计下降一成到三成，这个范围是估的，不是算的。实际中位数从 131 降到 60.8 Gbit/s，降了约 54%，用时翻了一倍多，预计偏低。原因没有查清。量到的只有：发送进程自己的系统态多了约 1.2 秒（2.24 对 1.03），整机软中断多了约 0.5 秒，软中断为什么多没有查。内存拷贝本身占了多少、大块分配占了多少、别的占了多少，没有分开量，所以这一节只能写量到了什么，不能说用时变长是多拷了一遍造成的。CPU 的预计是系统态至少多 0.2 到 0.4 秒，按传 2 GiB 估的，折成 16 GiB 是 1.6 到 3.2 秒；实际系统态多约 1.0 秒，比这个范围的下限低一点，整机忙的秒数多约 1.6 秒，在下限上。

分配。预计每次约 64 KiB 或 128 KiB。实际每次平均约 12 万字节（1057357824 除以 8822 是 119855，1077055488 除以 8791 是 122518），比 64 KiB（65536）大，比 128 KiB（131072）小：大多数大概是 128 KiB 那一档，也可能大小不一，没有看分布，没有查清。申请的字节和实际给的字节在三遍里相等（`mod-A.log` 里 `@req` 和 `@got` 同一个数），和 `kmalloc_reserve` 先把大小往上取整再去要内存的写法一致（`net/core/skbuff.c:625`）。合计约是发送量 536870912 字节的 2 倍（1.97 到 2.01），为什么是 2 倍，没有查清。没改的内核里这个调用点也有 80 到 88 次，合计 327680 到 360448 字节，不是 `skb_copy` 造成的（它一次都没被调），来源没有查。

改过的内核没有崩，没有卡死。`mod-T.log` 里 `dmesg` 最后 5 行只有启动时的信息和一行 debugfs 提示；跑完以后另外用关键字（allocation failure、oom、WARN、BUG）搜过，没有，这一次搜索没有留在日志里。大包的 `skb_copy` 没有出现分配失败。

没有测到的。所有实验里发包的都是正常的程序和正常的连接，没有自己造包、改包，所以这一节的数只说明：在这台虚拟机上、veth 上、路上没有延迟和丢包、容器约六万字节的条件下，整份拷贝的代价。三件事没有测：一，路上有丢包和延迟时重发路径多拷的代价；重发走的是同一个判断，但 `mod-K.log` 里没有出现重发的栈，没有量。二，真网卡和网卡替它拆包的情形；veth 没有网卡替它拆，§16 讲。三，机器跑了很久、内存碎片多了以后，大块分配会不会失败；这次没有失败，没有试更长的时间。

### §7.5 不这样做，还能怎么做

| 做法 | 代价，或者违反哪条硬条件 | 谁这么做过 |
|---|---|---|
| 底稿和发出去的各带一份数据：每发一次整份拷贝（这次实验做的） | 没有违反硬条件，底稿照样留着（C1·发包带上指纹）。量到的：传 16 GiB 用时从 1.05 秒到 2.26 秒（中位数），每传 512 MiB 多约 8800 到 9050 次大块分配，申请的字节约是发送量的 2 倍；用时变长的原因没有查清 | 没有找到资料 |
| 底稿和发出去的共用数据，各带一个头（7.0 的做法，`skb_clone`） | 共用的数据区不能随便改：要改就得先拷（`skb_cloned` 那一支，`tcp_send_synack` 里的 `skb_copy`）；要维护 `dataref` 计数。这两项代价没有量 | 7.0；第四篇 §7.3 讲了 2.6.14 把两个容器一次分配，为的是少分配几次 |
| 不留底稿，丢了让程序重新交（UDP 就是这样） | 违反 C7·进程不一定在场：程序可能已经退出或被暂停，数据只放在程序那里，重发就停了；也做不到由内核保证一串可靠的字节（C1·发包带上指纹）。这次实验没有跑这一项，没有量到数 | 用 UDP 的程序自己做重传的有不少，没有核对过出处 |

还有一条路是底稿只记数据所在的页，不拷进内核自己的页（`tcp_sendmsg_locked` 里有对应的 `MSG_ZEROCOPY` 分支，`net/ipv4/tcp.c:1340`），这次没有跑，没有量到数。7.0 选的是克隆：底稿和发出去的共用同一块数据，发送这一头程序的数据只拷一次。付出的代价是共用的数据区不能随便改，要改时得先拷一份，和要维护共用计数。这次实验把共用去掉，量到的是用时、CPU 和大块分配都变多，没有量到共用本身要花多少。

### §7.6 和硬条件对一下

| 硬条件 | 在这个零件上的意思 | 源码里对付它的是哪一处 |
|---|---|---|
| C1·发包带上指纹 | 发出去的包可能丢，发的不能是唯一的一份，底稿要留到确认回来 | `__tcp_transmit_skb` 发的是新容器，底稿留在队列里（`net/ipv4/tcp_output.c:1532`）；`tcp_event_new_data_sent` 把底稿挪进重发队列（`net/ipv4/tcp_output.c:97`） |
| C7·进程不一定在场 | 数据要拷进内核自己的页，进程退了底稿和重发还在 | `tcp_sendmsg_locked` 把数据拷进页（`net/ipv4/tcp.c:1324`） |
| 不是八条里的哪一条，是机器上的实现要付的代价 | 不想每发一次就把数据拷一遍 | `skb_clone` 共用数据区，用 `dataref` 计数（`net/core/skbuff.c:2098`） |

这一节可以带走的做法：留底稿和发出去的共用同一份数据，各带各的头，用计数记着有几个在用，最后一个放手才释放。它出现在这一节的 `skb_clone` 上：底稿和副本是两个头、一块数据。另一条是按要改的范围选拷多少：只要往前加头，就只拷线性区（`pskb_copy`）；要改数据本身，才整份拷（`skb_copy`，`tcp_send_synack` 里就是这样）。这条出现在 `__tcp_transmit_skb` 的三支里；这一节没有分别量三种拷贝的代价。

问题：改过的内核里有 583 次发送是在 `tcp_rcv_established` 里触发的，也就是收到对方的包的时候；那个包是谁、在什么时候交给 `tcp_rcv_established` 的？这是 §8 三个入口的事。

## §8 三个入口

先说结论：收包软中断一次调用有两层上限：里层 300 个包或 2 个滴答，外层 2 毫秒或 10 次，超了交给调度器管的线程。这次去掉里层的判断，并让一轮取满的收包队列在同一次调用里接着收。灌包 6 秒、队列一直不空时，同一个 CPU 上每 1 毫秒醒一次的程序最晚晚醒：没改的内核 12.3 毫秒，改过的 6002 毫秒；队列有时空下来的那一组是 2.1 到 4.8 秒。没改的内核里，300 个包的判断 11 遍一次也没触发。最接近的硬条件是 C8·一台机器上很多程序。

### §8.1 它在源码里是什么

三个入口里，收包这个入口跑在软中断里：包到了，内核找一个时刻插进来处理，这段活不算在任何程序头上（第三篇 §2.4）。在 7.0 里它落在两样东西上：每个 CPU 一份的收包数据（`softnet_data`，里面有这个 CPU 的收包队列和一条等着被轮询的链表），和全机共用的一块设置（`net_hotdata`，里面是几个上限）。

因为 C7·进程不一定在场，包到的时候不能等程序，所以收包要放进软中断；因为软中断不算在任何程序头上，调度器按程序算时间，管不到它，而 CPU 是这台机器上所有程序共用的（最接近 C8·一台机器上很多程序：要有一份大家共用的规矩），一个 CPU 一直在收包，上面的程序就一直等。要解决的是不让收包独占一个 CPU，所以有了两个上限：一次最多 300 个包，最多跑 2 个滴答（滴答是内核计时的一格，这台机器上是 1 毫秒，§2.1）。300 这个数怎么来的，第四篇 §8.3 查到的是：它最早是 1.1.73 里收包队列的长度，2.3.43 起被拿来当一次处理的上限，为什么这样用，没有找到说明。2 个滴答的理由在源码注释里，§8.2 会给出。

| 结构体 | 字段 | 文件和行号 | 是什么 |
|---|---|---|---|
| `net_hotdata` | `netdev_budget` | `include/net/hotdata.h:41`，初值 `net/core/hotdata.c:14` | 一次收包软中断最多收多少个包，初值 300 |
| `net_hotdata` | `netdev_budget_usecs` | `include/net/hotdata.h:42`，初值 `net/core/hotdata.c:16` | 最长跑多少微秒，换成滴答来比；HZ 为 1000 时是 2000 微秒 |
| `net_hotdata` | `max_backlog` | `include/net/hotdata.h:44`，初值 `net/core/hotdata.c:19` | 每个 CPU 的收包队列最多排多少个包，初值 1000，满了就丢 |
| `net_hotdata` | `dev_rx_weight` | `include/net/hotdata.h:47`，初值 `net/core/hotdata.c:22` | 收包队列这个轮询对象一轮最多取多少个包，初值 64；这一轮的额度存在轮询对象的 `weight` 里（`include/linux/netdevice.h:392`） |
| `softnet_data` | `poll_list` | `include/linux/netdevice.h:3517` | 这个 CPU 上等着被轮询的对象的链表 |
| `softnet_data` | `input_pkt_queue`、`process_queue` | `include/linux/netdevice.h:3562`、`include/linux/netdevice.h:3518` | 收包队列的两段：别的 CPU 往前一段放包，本 CPU 把包挪到后一段，逐个往上交 |
| `softnet_data` | `backlog` | `include/linux/netdevice.h:3564` | 每个 CPU 一个的轮询对象（NAPI），挂在 `poll_list` 上；它的 `poll` 是 `process_backlog`（`net/core/dev.c:13266`） |
| `softnet_data` | `time_squeeze` | `include/linux/netdevice.h:3523`，加 1 的地方 `net/core/dev.c:7938` | 因为包数或时间用完而停下的次数，`/proc/net/softnet_stat` 的第 3 列（`net/core/net-procfs.c:150`） |

收包队列在源码里也叫 backlog，和 §9 讲的连接记录上的待办队列是两样东西。下面两段摘录，一段是这个 CPU 的收包数据的开头，一段是全机那块设置里的初值。

源码 `include/linux/netdevice.h:3516-3523`：

```c
struct softnet_data {
	struct list_head	poll_list;
	struct sk_buff_head	process_queue;
	local_lock_t		process_queue_bh_lock;

	/* stats */
	unsigned int		processed;
	unsigned int		time_squeeze;
```

源码 `net/core/hotdata.c:14-22`：

```c
	.netdev_budget = 300,
	/* Must be at least 2 jiffes to guarantee 1 jiffy timeout */
	.netdev_budget_usecs = 2 * USEC_PER_SEC / HZ,

	.tstamp_prequeue = 1,
	.max_backlog = 1000,
	.qdisc_max_burst = 1000,
	.dev_tx_weight = 64,
	.dev_rx_weight = 64,
```

![§8 源码里的这条路](pics/05-04-softirq-path.svg)

图从左到右是一个包的路：发包程序所在的 CPU 把包放进 CPU 2 的收包队列，CPU 2 的软中断一轮一轮轮询它；红色是这次改的两处，下面一排是原来停下以后的去处。

### §8.2 顺着一条路读下来

这个实验里包的来路是这样的：发包程序在 CPU 0、1、3 上调 send，包经过 client、router 两个命名空间的虚拟网卡，在发包程序所在的 CPU 上走完；到 server 一侧的虚拟网卡以后，RPS（把一块网卡收到的包按设置分给指定的 CPU 处理；实验里指到 CPU 2）把包放进 CPU 2 的收包队列，并发一个核间中断（IPI，一个 CPU 叫另一个 CPU）。这一段是读源码得到的，日志里没有逐跳跟踪。调用链：

```
__netif_rx                      net/core/dev.c:5704    （虚拟网卡 veth 把包交上来）
  enqueue_to_backlog            net/core/dev.c:5345    （放进 CPU 2 的收包队列）
    napi_schedule_rps           net/core/dev.c:5256    （队列从空变非空时叫 CPU 2）
rps_trigger_softirq             net/core/dev.c:5226    （CPU 2 上核间中断的处理函数）
  ____napi_schedule             net/core/dev.c:4942    （把 backlog 挂上 poll_list，置上收包软中断）
handle_softirqs                 kernel/softirq.c:579
  net_rx_action                 net/core/dev.c:7890    （被改的判断在 net/core/dev.c:7935）
    napi_poll                   net/core/dev.c:7762
      __napi_poll               net/core/dev.c:7695
        process_backlog         net/core/dev.c:6623
          __netif_receive_skb   net/core/dev.c:6274    （往上交给 IP 层、UDP 层）
```

第一站，`net_rx_action` 进来先定两个上限：

源码 `net/core/dev.c:7890-7898`：

```c
static __latent_entropy void net_rx_action(void)
{
	struct softnet_data *sd = this_cpu_ptr(&softnet_data);
	unsigned long time_limit = jiffies +
		usecs_to_jiffies(READ_ONCE(net_hotdata.netdev_budget_usecs));
	struct bpf_net_context __bpf_net_ctx, *bpf_net_ctx;
	int budget = READ_ONCE(net_hotdata.netdev_budget);
	LIST_HEAD(list);
	LIST_HEAD(repoll);
```

`time_limit` 是现在的滴答数加上 `netdev_budget_usecs` 折成的滴答数，`budget` 是 300。

第二站，循环的出口。`list` 装这一次要轮询的对象；`repoll` 装轮询过一轮、额度用满、还想再轮询的对象。

源码 `net/core/dev.c:7912-7925`：

```c
		if (list_empty(&list)) {
			if (list_empty(&repoll)) {
				sd->in_net_rx_action = false;
				barrier();
				/* We need to check if ____napi_schedule()
				 * had refilled poll_list while
				 * sd->in_net_rx_action was true.
				 */
				if (!list_empty(&sd->poll_list))
					goto start;
				if (!sd_has_rps_ipi_waiting(sd))
					goto end;
			}
			break;
```

`list` 空了：`repoll` 也空，就看有没有新来的，没有整个函数结束；`repoll` 不空，不管额度还剩多少，走到 7925 行的 `break` 退出循环。也就是说，一个对象这一轮用满额度，就被放进 `repoll`，要等下一次软中断才再轮询。哪样对象会用满额度？收包队列这个对象每轮最多取 64 个，取满就返回，返回值正好等于额度：

源码 `net/core/dev.c:6647-6650`：

```c
			if (++work >= quota) {
				rps_input_queue_head_add(sd, work);
				return work;
			}
```

`__napi_poll` 看到返回值等于额度，就把这个对象标成要再轮询（`*repoll = true`，`net/core/dev.c:7757`），`napi_poll` 再把它放进 `repoll`（`net/core/dev.c:7780`）。

第三站，轮询一个对象，从 `budget` 里减掉它收的包数，再判断要不要停：

源码 `net/core/dev.c:7928-7940`：

```c
		n = list_first_entry(&list, struct napi_struct, poll_list);
		budget -= napi_poll(n, &repoll);

		/* If softirq window is exhausted then punt.
		 * Allow this to run for 2 jiffies since which will allow
		 * an average latency of 1.5/HZ.
		 */
		if (unlikely(budget <= 0 ||
			     time_after_eq(jiffies, time_limit))) {
			/* Pairs with READ_ONCE() in softnet_seq_show() */
			WRITE_ONCE(sd->time_squeeze, sd->time_squeeze + 1);
			break;
		}
```

包数用完或者到了 `time_limit`，记一次 `time_squeeze`，退出。注释说让它最多跑 2 个滴答，平均延迟是 1.5/HZ。但在这条路上，一个收包队列一轮最多 64 个，用满进 `repoll`，`list` 空了，在 7925 行就退出了，300 个包和 2 个滴答的判断根本轮不到。这是读源码得到的，§8.4 的日志会验证。

退出以后，没轮询完的对象放回 `poll_list`，只要它不空就重新置上收包软中断的标记（`net/core/dev.c:7945` 到 `net/core/dev.c:7949`），等于告诉外面一层：还有活。

第四站，外面一层。`net_rx_action` 返回以后，`handle_softirqs` 看还有没有待处理的软中断，它自己也有两个上限：2 毫秒和重来 10 次（`kernel/softirq.c:543`、`kernel/softirq.c:544`）。这两个数，上面的注释只说是实验定下来的，没有写是什么实验（`kernel/softirq.c:538`）。超过以后的去向：

源码 `kernel/softirq.c:637-646`：

```c
	local_irq_disable();

	pending = local_softirq_pending();
	if (pending) {
		if (time_before(jiffies, end) && !need_resched() &&
		    --max_restart)
			goto restart;

		wakeup_softirqd();
	}
```

又有活、还没到 2 毫秒、没有别的任务要调度、重启次数没用完，就再来一轮；否则调 `wakeup_softirqd` 叫醒这个 CPU 的 ksoftirqd 线程（每个 CPU 一个、专门跑软中断的内核线程，调度器能管它，2001 年加进来的，第四篇 §8.3），自己退出。线程函数 `run_ksoftirqd` 也调 `handle_softirqs`，每次跑完调一次 `cond_resched`（都在 `kernel/softirq.c` 的 1055 到 1068 行），这时调度器才有机会把 CPU 切给别的程序。所以没改的内核有两层：里层 300 个包或 2 个滴答，对这条路碰不到；外层 10 次或 2 毫秒，超了交给调度器能管的线程。外层的作用是读源码得到的，这次没有单独量。

### §8.3 改的那一处

改了同一个函数里的两处：去掉"300 个包或 2 个滴答就停"的判断；用满额度的对象不再留到下一次软中断，在这一次调用里接着轮询。这个补丁没有"只在不是初始网络命名空间的连接上生效"的条件，对全机生效。

```diff
--- a/net/core/dev.c
+++ b/net/core/dev.c
@@ -7921,6 +7921,11 @@
 					goto start;
 				if (!sd_has_rps_ipi_waiting(sd))
 					goto end;
+			}
+			/* tcp-lab 04: 一轮用满额度的收包点不等下一次软中断，放回队列，在这一次调用里接着收 */
+			if (!list_empty(&repoll)) {
+				list_splice_init(&repoll, &list);
+				continue;
 			}
 			break;
 		}
@@ -7932,8 +7937,9 @@
 		 * Allow this to run for 2 jiffies since which will allow
 		 * an average latency of 1.5/HZ.
 		 */
-		if (unlikely(budget <= 0 ||
-			     time_after_eq(jiffies, time_limit))) {
+		/* tcp-lab 04: 300 个包 / 2 个滴答的上限永远不触发 */
+		if (0 && unlikely(budget <= 0 ||
+				  time_after_eq(jiffies, time_limit))) {
 			/* Pairs with READ_ONCE() in softnet_seq_show() */
 			WRITE_ONCE(sd->time_squeeze, sd->time_squeeze + 1);
 			break;
```

为什么带不了命名空间的条件。`net_rx_action` 是整个 CPU 的软中断：一个 CPU 同时在处理所有命名空间来的包，`budget` 是这一次调用里所有包共用的一个计数，包属于哪个命名空间，要到往下好几层才看得到。要给"只对实验的命名空间生效"写一个判断，就得先把包拆开看，而这个判断管的恰恰是拆包之前的事。这是读源码得到的结论，没有试着写过带条件的版本。所以这个补丁对全机生效，包括虚拟机自己的连接所在的 CPU；§2.2 已经说过这是十二处里唯一的例外。风险是灌包期间落在 CPU 2 上的别的程序都得等，所以灌包最长限制 10 秒（`run.sh` 里的上限），先在改过的内核上灌 2 秒、4 秒各一遍再灌 6 秒（晚醒最大 1.37 秒和 2.45 秒，`mod-nobt-s2-summary.txt`、`mod-nobt-s4-summary.txt`）。

第二处为什么非加不可。只去掉第一处的判断，对这条路没有任何变化：收包队列一轮最多 64 个，用满进 `repoll`，`list` 空了，循环在 7925 行就退出，根本没有走到那个判断。所以补丁在 `break` 前面加了一处：`repoll` 里有对象，就并回 `list`，`continue`，让它在这一次调用里接着被轮询。两处合起来，只要队列一直不空，`net_rx_action` 就不返回。

同一件事别处还有没有把关：外层 `handle_softirqs` 的 2 毫秒和 10 次不改，它在 `net_rx_action` 返回以后才数，不返回就轮不到它；一轮取 64 个的额度 `dev_rx_weight` 不改，去掉的是"一次软中断里最多轮询几轮"，不是"一轮取几个"。线程化收包（`napi_threaded_poll`，`net/core/dev.c:7863`；backlog 线程要启动参数 `thread_backlog_napi`，`net/core/dev.c:215`）这次没有开：两个内核的 `/proc/cmdline` 里都没有这个参数（`base-env.log`、`mod-env.log`），实时抢占（PREEMPT_RT）也没开（§2.1）。

### §8.4 两种内核各跑一遍

搭法：三个命名空间 client、router、server，两段虚拟网线，不加延迟、不加丢包、不限速（这一节要的是收包的 CPU 忙不忙，不是链路）。实验机 4 个 CPU：三个灌包程序 flood 钉在 CPU 0、1、3，在 client 里往 server 的 UDP 9000 端口连续发 18 字节的小包，各发 6 秒；server 一侧网卡的 RPS 指到 CPU 2；CPU 2 上另有一个 ticker，每 1 毫秒醒一次，每次记下比应醒的时刻晚了多少。server 入口链里加 60 条永远不命中的计数规则（nft，Linux 的包过滤规则），让 CPU 2 处理每个包慢一点；sink.py 占着 9000 端口但不读，包到了 UDP 层就因为接收缓冲区满而丢（nstat 里 UdpRcvbufErrors 12575373、UdpInDatagrams 0，来自 `base-flood.log`）。

步骤：

1. 搭好三个命名空间，设好 RPS，加规则；env 日志记下当时的可调项和启动参数：`netdev_budget` 300、`netdev_budget_usecs` 2000、`dev_weight` 64、`netdev_max_backlog` 1000，启动参数里没有 `thread_backlog_napi`。
2. 先不灌包，ticker 在 CPU 2 上量 3 秒，作底；再读灌包前的 `softnet_stat`（CPU 2 那一行）、`/proc/softirqs`、ksoftirqd/2 的 CPU 时间；按需起 bpftrace（内核跟踪工具），数 CPU 2 上每次 `net_rx_action` 的时长、收的包数、进来时 CPU 上正在跑的程序名。
3. 起 ticker，三个 flood 各发 6 秒。灌完再读一遍，取 dmesg 末尾查有没有 rcu、stall、lockup、hung。
4. 每个内核、每种条件跑 3 遍。不开 bpftrace 的一组用来看 ticker 晚醒（探针会拖慢 CPU 2）；另跑 300 条规则的一组，让每个包更慢；没改的内核另跑一遍把两个上限的可调项都调到 1000000 的对照。

![§8 实验：灌包 6 秒，CPU 2 上的程序晚醒多久](pics/05-04-softirq-exp.svg)

图上两栏对着画同一条路：没改的内核里 CPU 2 的软中断每次收一轮 64 个就返回，ticker 最多晚醒十几毫秒；改过的内核里 300 条规则那一组，软中断 6 秒不返回，ticker 一次醒不过来。

结果（没改的内核是 7.0.0-lab00，改过的是 7.0.0-lab04；晚醒是 ticker 在灌包那 6 秒里量到的最大值；格子里写中位数和范围，或者几遍各是多少，只有一个数的是只跑了一遍）：

| 量 | 没改的 7.0.0-lab00 | 改过的 7.0.0-lab04 |
|---|---|---|
| 300 条规则，不开 bpftrace，晚醒最大（3 遍） | 12.3 毫秒（5.4 到 33.1） | 6002 毫秒（6001 到 6003） |
| 60 条规则，不开 bpftrace，晚醒最大（3 遍） | 11.4 毫秒（11.2 到 20.6） | 4548 毫秒（2119 到 4823） |
| 60 条规则，开 bpftrace，晚醒最大（3 遍） | 11.0 毫秒（5.9 到 52.6） | 11.1 毫秒（10.2 到 12.4） |
| 没灌包时晚醒最大（所有遍） | 0.07 到 3.06 毫秒 | 0.07 到 1.53 毫秒 |
| ticker 错过的次数：60 条规则 / 300 条规则（不开 bpftrace） | 133 / 34 / 109；116 / 1895 / 2142 | 5999 / 5999 / 5989；6001 / 6003 / 6002 |
| `time_squeeze` 增量（CPU 2，所有遍） | 0（11 遍） | 0（12 遍） |
| 收包软中断（NET_RX）在 CPU 2 的次数增量（`/proc/softirqs`）：60 条规则 / 300 条规则 | 252586 到 256124；87515 到 90247 | 42 到 583；1 到 6 |
| ksoftirqd/2 的 CPU 时间增量（1/100 秒），不开 bpftrace：60 条规则 / 300 条规则 | 590 到 597；591 到 592 | 1 到 9；0 |
| 开 bpftrace，60 条规则：`net_rx_action` 的次数（3 遍） | 203423 / 210235 / 208419 | 202227 / 189058 / 243535 |
| 同上：一次最多收的包数；一次最长（微秒） | 127 / 126 / 119；217 / 184 / 222 | 18171 / 16731 / 22007；10761 / 10092 / 13068 |
| 开 bpftrace，300 条规则（1 遍）：次数；一次最多收的包数；一次最长 | 91841；64；263 微秒 | 8；5917695；6001655 微秒 |
| 收包队列满了丢的包（`softnet_stat` 第 2 列增量），不开 bpftrace：60 条规则 / 300 条规则 | 170 万 / 171 万 / 225 万；1407 万 / 1390 万 / 1380 万 | 205 万 / 186 万 / 156 万；1371 万 / 1340 万 / 1345 万 |

300 条规则、开 bpftrace 的那一遍，两个内核各取最要紧的几行（来自 `base-bt-r300-flood.log` 和 `mod-bt-r300-flood.log`，中间的直方图省略）。进来时 CPU 2 上正在跑的程序名是 `@comm`（`swapper/2` 是 CPU 2 空闲时的占位任务，`lima-guestagent` 是虚拟机自带的一个后台程序）：

```
flood_late_max_us=12207
@comm[ksoftirqd/2]: 91207
@max_pkts: 64
@max_us: 263
@runs: 91841
```

```
flood_late_max_us=6001796
@comm[ksoftirqd/2]: 1
@comm[swapper/2]: 3
@comm[lima-guestagent]: 4
@max_pkts: 5917695
@max_us: 6001655
@runs: 8
```

和预计对一下。

预计一：没改的内核里 `time_squeeze` 增量是 0，因为一个收包队列一轮最多 64 个，300 个包的判断轮不到。实际：没改的 11 遍、改过的 12 遍全是 0；把两个上限的可调项都调到 1000000 的那一遍也是 0，晚醒最大 16.8 毫秒，NET_RX 增量 256259，和没调的一样（`base-sysctl-nobt-summary.txt`、`base-sysctl-nobt-env.log`），所以只调这两个数没有用。收的包数也对得上：300 条规则那一遍，91841 次 `net_rx_action` 恰好调了 91841 次 `process_backlog`，一次最多 64 个；60 条规则那一遍，一次收 64 到 127 个的占 181815 / 203423（`base-flood.log` 的 `@pkts_per_run`）。

预计二：改过的内核里，队列一直不空时 CPU 2 不离开软中断，晚醒接近灌包时长。实际：300 条规则三遍 6001 到 6003 毫秒，开 bpftrace 的一遍 6002 毫秒，`net_rx_action` 只进来 8 次，最长一次 6001655 微秒、收了 5917695 个包。对上。晚醒等于灌包时长，是因为灌包一停，队列几毫秒内排空，函数才返回；这一点是从源码推的。软中断运行期间调度器不能把 CPU 切给别的程序，也是从源码推的，没有单独量。

预计三：60 条规则（默认）下也接近 6 秒。实际：不开 bpftrace 是 2119 到 4823 毫秒，没到 6 秒；但 ticker 错过的次数是 5989 到 5999，6 秒里几乎所有醒来的机会都丢了，只是分成几段：晚醒超过 50 毫秒的有 2 / 2 / 6 次（`flood_late_gt50ms`），最长一段是 2.1 到 4.8 秒。丢包 156 万到 205 万说明队列满过；队列有时空，是从丢包数推的，没有单独量。开 bpftrace 的那一组几乎看不出差别：晚醒 11.1 毫秒对 11.0 毫秒，丢包是 0（没改的内核是 5766 / 140 / 0），`net_rx_action` 照样返回（19 万到 24 万次，最长 10 到 13 毫秒）。探针拖慢了 CPU 2，也拖慢了灌包程序（发包速度 185 万到 190 万包每秒，不开时约 300 万），队列经常空。所以这个现象有前提：队列要一直不空。

预计四：没改的内核里 ticker 最晚晚醒 2 到 3 毫秒。对不上：实际 5.4 到 52.6 毫秒（60 条规则不开 bpftrace 是 11.2 到 20.6，开是 5.9 到 52.6，300 条规则是 5.4 到 33.1）。原因没有查清。能确认的两点：没灌包时 ticker 最大也晚醒 0.07 到 3.06 毫秒，实验机本身有噪声（两台实验机有时同时跑实验，共用一台电脑的 CPU，§2.5 第 3 条）；灌包时 ksoftirqd/2 在没改的内核里吃了约 5.9 秒的 CPU，几乎是整个灌包时长，ticker 要和它在调度器里轮流，这很可能是主要原因，但没有用调度跟踪证实。和时间有关的数只能看量级和范围。

预计五：每个包在 CPU 2 上约 3 微秒，三个灌包程序合计 37.5 到 75 万包每秒。对不上：64 个包一次 16 到 32 微秒（`base-flood.log` 的 `@dur_us`，194927 / 203423 次落在这一档），每个包约 0.25 到 0.5 微秒；灌包合计约 300 万包每秒（60 条规则不开 bpftrace，没改的 301 到 307 万，改过的 299 到 311 万，`flood_sent_pps`）。300 条规则时每个包约 1 微秒（`@total_us` 5921650 除以 `@total_pkts` 5877399）。所以默认的 60 条规则下，CPU 2 的处理速度和灌包速度接近，队列时满时空；要让队列一直满，得加到 300 条规则。

预计六：丢包数等于灌包总数减去 `processed` 增量。对上：不开 bpftrace 的 12 遍里两者的差都不超过 11 个包，没处理的包都是在收包队列满时被丢的。预计七：灌包期间机器不会卡死。对上：改过的内核灌 2、4、6 秒（含 300 条规则）都正常回来，23 份灌包日志的 dmesg 末尾都没有 rcu、stall、lockup、hung（各 `*-flood.log` 末尾）。为什么没有报警，没有查清：内核里几项卡死检测各自等多久，这次没有去核对。

软中断借谁的时间：灌包程序钉在 CPU 0、1、3，CPU 2 上的收包软中断一次也没有在 flood 名下跑过（`@comm` 里没有 flood）。没改的内核在队列一直满时（300 条规则），91207 / 91841 次（99%）的 `net_rx_action` 是在 `ksoftirqd/2` 里跑的，也就是外层上限用完以后交给了线程；60 条规则开 bpftrace 的第一遍，进来时 CPU 2 上是 `ksoftirqd/2` 103793 次、`swapper/2`（空闲）84126 次、ticker 4308 次，改过的内核是 178、180030、5309 次。改过的内核里几乎没有交给线程：灌 6 秒的各遍 ksoftirqd/2 的增量是 0 到 17（1/100 秒）；先试的灌 4 秒那一遍是 103，原因没有查清。为什么交给线程是读源码得到的，这次没有单独量。脚本中途改过一次（原先等 bpftrace 就绪的判断写错，那一遍的跟踪数据是空的，没有用），两个内核用到的日志都出自最后一版脚本（§2.4 第 1 条）。

这次量到的是什么：实验机是虚拟机，没有真网卡，也就没有硬件中断。CPU 2 上的收包软中断是发包程序所在 CPU 通过 RPS 发核间中断叫起来的，包已经走过 client、router、server 三个命名空间的虚拟网卡。量的是"同一个 CPU 上收包软中断一直不返回时，别的程序最多被拖多久"，不是真网卡的中断风暴，也不是一块网卡有多个轮询对象的情况：veth 没开 GRO（把连着到的小包合成一个大包；`ethtool` 的 `generic-receive-offload: off`，`base-env.log`），实验里没装 XDP 程序（挂在网卡驱动里、自己写的包处理程序），只有每个 CPU 一个的 backlog 这一个对象；多个对象同时在链表上时，300 个包的判断才会起作用，这次没有测。发包的 flood 是普通程序，用普通的 socket 调用 send 发合法的 UDP 包，没有自己造包、改包；所以没有测到的还有：来源地址伪造、格式不正常的包，以及 TCP 流量（TCP 的包在 UDP 之上还要查连接记录，每个包更重）。

### §8.5 不这样做，还能怎么做

| 做法 | 代价，或者违反哪条硬条件 | 谁这么做过 |
|---|---|---|
| 去掉上限，收包队列不空就一直收（这次实验做的） | 最接近的是违反 C8·一台机器上很多程序：CPU 是大家共用的，软中断不算在任何程序头上，调度器的公平管不到它。量到的：队列一直满时，同一个 CPU 上每 1 毫秒醒一次的程序最晚晚醒 6002 毫秒，没改的是 12.3 毫秒；ksoftirqd/2 的 CPU 时间增量 0，没改的是 591 到 592 | 第四篇 §8.3：2.0.0 里下半部的处理循环是"队列不空就一直处理"，没有数量和时间限制；2.2.0 才加上一个滴答的限制 |
| 收包放进内核线程，由调度器管 | 没有违反哪条硬条件，代价是多一次线程唤醒和切换；这次没有跑这一项，没有量到数。好处是收包也按公平计入，和别的程序平等竞争 | 源码里有两个开关：每个轮询对象一个线程（`napi_threaded_poll`，`net/core/dev.c:7863`，第四篇 §8.3 讲过 5.12 加入）和 backlog 线程（启动参数 `thread_backlog_napi`，`net/core/dev.c:215`）；PREEMPT_RT 的内核里它恒为真（`net/core/dev.c:224`）。各发行版默认开不开，没有核对过 |
| 不限制处理，限制进来的：队列排满就丢 | 它保护内存，不保护 CPU：量到的 300 条规则下，没改的内核也丢了 1380 万到 1407 万个包，丢是丢了，ticker 仍只晚醒约 12 毫秒。丢得起，靠 C1·发包带上指纹：TCP 的发送方会重发；这次灌的是 UDP，丢了就丢了 | 7.0 里已经有：`max_backlog`，队列超过就丢（`net/core/dev.c:5363`），记在 `softnet_stat` 第 2 列 |

7.0 选的是三样一起用：收包队列有长度上限，满了丢；里层 300 个包或 2 个滴答、外层 2 毫秒或 10 次，超了交给调度器管的线程。付出的代价是队列一直满时，CPU 2 的收包还是占满（ksoftirqd/2 吃了约 5.9 秒），包照样丢，只是其他程序能排上队；这次实验量到的是没改的内核里 ticker 晚醒约 12 毫秒，而不是 6 秒。

### §8.6 和硬条件对一下

| 硬条件 | 在这个零件上的意思 | 源码里对付它的是哪一处 |
|---|---|---|
| 最接近 C8·一台机器上很多程序 | CPU 是这台机器上所有程序共用的；收包不算在任何程序头上，一个 CPU 被收包灌满，上面的程序都得等；要有一份大家共用的上限 | 里层 `budget` 和 `time_limit`（`net/core/dev.c:7935`）；外层 `handle_softirqs` 的 2 毫秒和 10 次，超了叫醒 ksoftirqd（`kernel/softirq.c:645`） |
| C7·进程不一定在场 | 包到的时候程序可能不在，内核自己在软中断里收 | 收包软中断登记给 `net_rx_action`（`net/core/dev.c:13299`） |
| C1·发包带上指纹 | 收包队列满了丢包可以接受，TCP 的发送方会重发 | 入队时的长度判断（`net/core/dev.c:5363`） |

这里写"最接近"，是因为八条里没有一条直接说 CPU。第四篇 §8.7 按历史看，这几次加上限都不是被八条里的哪一条逼出来的，是用法变了、机器变了；这里按 7.0 的样子看，上限护着的是大家共用的 CPU，八条里最接近的是 C8·一台机器上很多程序。两处不冲突：一处说的是当年为什么改，一处说的是现在这个判断护着什么。300 个包和 2 个滴答这两个数本身，对不上八条里的哪一条。

这一节可以带走的做法：把一批活分成一轮一轮做，每轮设一个按量或按时间的上限，用不完就让出去、超了就交给外面一层去排队，不要让一批活做到队列空为止。它出现在这一节的两层上限，和 `net_rx_action` 超了以后重新置软中断标记的那几行。另一条：要放宽一个保护之前，先量它有没有真的起作用。这一节里 `time_squeeze` 在 23 遍里全是 0，把两个上限调到 1000000 结果也一样，从这些数看，真正管住收包的是 64 个一轮和外层的 ksoftirqd，不是 300 个包。

问题：三个入口都会进到同一份连接记录里，可能同时碰它，怎么不撞？这是 §9 一把锁和待办队列的事。

## §9 一把锁和待办队列

先说结论：一条连接的记录只有一把锁，程序占着它时，收到的包先排进记录上的待办队列，放锁时再处理，队列有字节上限。这次把算出上限之后的一步改掉：在另建的网络命名空间里，上限一律换成 32 位整数的最大值。程序占着 8 秒、上限 104960 字节时，没改的内核待办最大约 100 KB，丢 1844 到 1845 个包；改过的内核待办涨到约 2.85 MB，丢 0 个，丢包转到了接收队列，重发数没少。对上的是 C8·一台机器上很多程序。

### §9.1 它在源码里是什么

程序在 read 里把数据从内核拷给自己的时候，这条连接可能正好又收到新包。两边要改同一份连接记录，又不能同时改。因为 C7·进程不一定在场（程序可能在系统调用里睡着、被卡住，很久不放手），要解决的是：包到了不能等程序，程序占着记录的时候也不能让包直接去改。所以有了一把分两层的锁，加一个待办队列：程序占着记录时到的包先排进待办队列，程序放手时自己补做。第三篇 §6.4 讲过这个机制，第四篇 §9 讲了它怎么来的，这里看 7.0 里它长什么样。

| 结构体 | 字段 | 文件和行号 | 是什么 |
|---|---|---|---|
| `struct sock` | `sk_lock` | `include/net/sock.h:468` | 连接记录上的锁，类型是 `socket_lock_t`，分两层，见下面两个成员 |
| `socket_lock_t` | `slock` | `include/net/sock.h:84` | 第一层，自旋锁（拿不到就原地空转着等的锁，只用来保护很短的几条指令）；软中断拿着它处理或者排队一个包，程序只在改占用标记、取待办的瞬间拿它 |
| `socket_lock_t` | `owned` | `include/net/sock.h:85` | 第二层，占用标记：为 1 表示有程序占着这份记录；程序占着的时候可以睡、可以被缺页卡住 |
| `struct sock` | `sk_backlog.head`、`tail`、`len` | `include/net/sock.h:418`、`include/net/sock.h:419`、`include/net/sock.h:417` | 待办队列的链表头、链表尾，和里面的包一共占多少字节（按每个包实际占的内存 truesize 累计，比包里的数据长）；放锁处理完以后清零 |
| `struct sock` | `sk_backlog.rmem_alloc`（宏 `sk_rmem_alloc`） | `include/net/sock.h:416`、`include/net/sock.h:421` | 接收队列已经占的字节数；它住在待办队列的结构里，只是为了填满内存空洞 |
| `struct sock` | `sk_rcvbuf` | `include/net/sock.h:438` | 接收缓冲区的字节上限；待办的上限用它算 |
| `struct sock` | `sk_sndbuf` | `include/net/sock.h:521` | 发送缓冲区的字节上限；待办的上限也用它算 |
| `struct sock` | `sk_backlog_rcv` | `include/net/sock.h:578` | 放锁时处理待办里每个包用的函数；创建 socket 时从协议的操作表抄来（`net/ipv4/af_inet.c:367`），TCP 的是 `tcp_v4_do_rcv`（`net/ipv4/tcp_ipv4.c:3435`） |

待办队列和锁的定义都很短，锁只摘前三个成员（后面是调试用的）：

源码 `include/net/sock.h:415-421`：

```c
	struct {
		atomic_t	rmem_alloc;
		int		len;
		struct sk_buff	*head;
		struct sk_buff	*tail;
	} sk_backlog;
#define sk_rmem_alloc sk_backlog.rmem_alloc
```

源码 `include/net/sock.h:83-86`：

```c
typedef struct {
	spinlock_t		slock;
	int			owned;
	wait_queue_head_t	wq;
```

![§9 源码里的这条路](pics/05-05-backlog-path.svg)

图的上半是包到的时候，软中断在占用标记上分成两条路；下半是程序放锁时把待办补做完，红色标出的是这次改的那一步。

### §9.2 顺着一条路读下来

先给调用链：软中断一侧在 `tcp_v4_rcv` 里看占用标记，程序一侧占着、再放手。

```
tcp_v4_rcv                    net/ipv4/tcp_ipv4.c:2147   （软中断一侧）
  tcp_v4_do_rcv               net/ipv4/tcp_ipv4.c:1859   （没占着：当场处理）
  tcp_add_backlog             net/ipv4/tcp_ipv4.c:1973   （占着：排进待办，被改的一步在这里面）
    sk_add_backlog            include/net/sock.h:1156
      sk_rcvqueues_full       include/net/sock.h:1148
tcp_recvmsg                   net/ipv4/tcp.c:2965        （程序一侧）
  lock_sock_nested            net/core/sock.c:3777       （占着）
  release_sock                net/core/sock.c:3791       （放手）
    __release_sock            net/core/sock.c:3196
      sk_backlog_rcv          include/net/sock.h:1180
        tcp_v4_do_rcv         net/ipv4/tcp_ipv4.c:1859
```

第一站，`tcp_v4_rcv` 在软中断里决定包是当场处理还是排队：

源码 `net/ipv4/tcp_ipv4.c:2315-2324`：

```c
	bh_lock_sock_nested(sk);
	tcp_segs_in(tcp_sk(sk), skb);
	ret = 0;
	if (!sock_owned_by_user(sk)) {
		ret = tcp_v4_do_rcv(sk, skb);
	} else {
		if (tcp_add_backlog(sk, skb, &drop_reason))
			goto discard_and_relse;
	}
	bh_unlock_sock(sk);
```

`bh_lock_sock_nested` 拿的是第一层的自旋锁 `slock`；拿到以后看第二层的占用标记，没人占着就当场处理，占着就转去 `tcp_add_backlog`，排完队就解锁返回，这次软中断什么都不用等。这是 C7·进程不一定在场 在软中断一侧的做法：它不等程序。

第二站，程序怎么把占用标记置 1（`lock_sock` 是对它的一层包装，`include/net/sock.h:1707`）：

源码 `net/core/sock.c:3783-3787`：

```c
	spin_lock_bh(&sk->sk_lock.slock);
	if (sock_owned_by_user_nocheck(sk))
		__lock_sock(sk);
	sk->sk_lock.owned = 1;
	spin_unlock_bh(&sk->sk_lock.slock);
```

自旋锁只在判断和改 `owned` 的这一小会儿拿着，改完立刻放掉；已经有人占着时，先睡在 `wq` 上等。之后程序可以睡，可以在拷数据时被缺页卡住，`owned` 一直是 1，软中断一直能拿到 `slock`、看到占着。`tcp_recvmsg` 在读数据的整个过程里这样占着（`net/ipv4/tcp.c:2979`）。

第三站，`tcp_add_backlog` 里排队。它先试着把新包并到队尾那个包上，并得上就不增加链表项；注释写明这一步不看上限（`net/ipv4/tcp_ipv4.c:2008`，"even if we are above the limits"）。并不上，才走到算上限、挂队列：

源码 `net/ipv4/tcp_ipv4.c:2088-2100`：

```c
	limit = ((u64)READ_ONCE(sk->sk_rcvbuf)) << 1;

	limit += ((u32)READ_ONCE(sk->sk_sndbuf)) >> 1;

	/* Only socket owner can try to collapse/prune rx queues
	 * to reduce memory overhead, so add a little headroom here.
	 * Few sockets backlog are possibly concurrently non empty.
	 */
	limit += 64 * 1024;

	limit = min_t(u64, limit, UINT_MAX);

	err = sk_add_backlog(sk, skb, limit);
```

这一段新出现的东西是上限。因为 C8·一台机器上很多程序，内存是大家共用的，一条连接的待办不能吃光它；要解决的是给待办一个字节数的顶，所以有了 `limit`。它由三项加起来，再不超过 32 位整数的最大值：

接收缓冲区的两倍：源码注释说待办的字节数和接收队列的字节数，正常情况下都可能涨到 `sk_rcvbuf`，所以给两份（6.10 起翻倍，第四篇 §9.3）。发送缓冲区的一半：2012 年起算进来，起因是接收缓冲区一直是默认值时待办太小，10Gb 以上的链路上确认被丢（第四篇 §9.3）；为什么取一半，没有查清。64 KB：2016 年加的，源码注释的理由是只有占着记录的程序自己能收缩接收队列，所以多留余量；为什么正好是 64，第四篇 §9.3 记着提交说明里没有解释。

代入日志里量到的值：接收缓冲区 8192 字节，发送缓冲区 46080 字节（日志里读到的，没有去查它怎么来的），上限是 2 乘 8192 加 46080 的一半加 65536，等于 104960 字节。比较在 `sk_add_backlog` 里：

源码 `include/net/sock.h:1148-1153`：

```c
static inline bool sk_rcvqueues_full(const struct sock *sk, unsigned int limit)
{
	unsigned int qsize = sk->sk_backlog.len + atomic_read(&sk->sk_rmem_alloc);

	return qsize > limit;
}
```

比较的是待办字节数加接收队列字节数，大于上限才算满；注释说不把正要排进去的这个包算在内，所以上限是软的。

第四站，程序放手时的补做：

源码 `net/core/sock.c:3203-3224`：

```c
	while ((skb = sk->sk_backlog.head) != NULL) {
		sk->sk_backlog.head = sk->sk_backlog.tail = NULL;

		spin_unlock_bh(&sk->sk_lock.slock);

		while (1) {
			next = skb->next;
			prefetch(next);
			DEBUG_NET_WARN_ON_ONCE(skb_dst_is_noref(skb));
			skb_mark_not_on_list(skb);
			sk_backlog_rcv(sk, skb);

			skb = next;
			if (!skb)
				break;

			if (!(++nb & 15))
				cond_resched();
		}

		spin_lock_bh(&sk->sk_lock.slock);
	}
```

先把整条链表摘下来，放掉自旋锁，再逐个处理；处理的时候别的 CPU 还能往新的待办里排包，处理完一圈回头再看有没有新排进来的。最后把 `len` 清零（`net/core/sock.c:3230`），注释说这样才保证有人乱灌时不会无限循环。

`release_sock` 只在待办非空时才调它。每个包交给 `sk_backlog_rcv`，TCP 的就是 `tcp_v4_do_rcv`，和软中断当场处理时调的是同一个函数，所以包是软中断处理还是程序放锁时处理，结果一样，只是时间点不同。

### §9.3 改的那一处

改掉的是算出上限以后的一步：在不是初始网络命名空间的连接上，上限直接换成 32 位整数的最大值。

补丁插在 `tcp_add_backlog` 里算完 `limit` 之后、调 `sk_add_backlog` 之前，加了一行注释、一个判断、一行赋值。

```diff
--- a/net/ipv4/tcp_ipv4.c
+++ b/net/ipv4/tcp_ipv4.c
@@ -2096,6 +2096,10 @@
 	limit += 64 * 1024;
 
 	limit = min_t(u64, limit, UINT_MAX);
+
+	/* tcp-lab 05: 在非初始网络命名空间里，去掉待办队列的上限 */
+	if (!net_eq(sock_net(sk), &init_net))
+		limit = UINT_MAX;
 
 	err = sk_add_backlog(sk, skb, limit);
 	if (unlikely(err)) {
```

为什么改这一处就够。`sk_add_backlog` 只拿调用者传进来的 `limit` 去比，不读别的全局状态；在 7.0 的 `net`、`include` 里，`tcp_add_backlog` 只有 `tcp_v4_rcv` 一个调用处（`net/ipv4/tcp_ipv4.c:2321`），`limit` 也只在这一处算。`qsize > limit` 在 32 位范围内几乎不会成立，等于这条连接的待办不再有字节上限，`sk_add_backlog`、`sk_rcvqueues_full`、`__release_sock` 一行没动。IPv6 的收包函数不在这份源码树里，没有查它是不是调同一个函数；实验只用 IPv4。

同一件事别处还有没有把关，有三处。第一，接收队列这一关。待办里的包在放锁时交给 `tcp_v4_do_rcv`，之后要进接收队列；队列已占的字节数超过 `sk_rcvbuf`（`net/ipv4/tcp_input.c:5381`），就要收缩队列，收缩不够就丢包（`tcp_prune_queue`，`net/ipv4/tcp_input.c:6012`；丢包的计数在 `net/ipv4/tcp_input.c:5413` 和 `net/ipv4/tcp_input.c:6052`）。这一关补丁没有动，所以去掉待办的上限，只是把包从待办这一关放进了下一关。

第二，别的协议。`net/core/sock.c:582` 的通用收包函数也调 `sk_add_backlog`，用 `sk_rcvbuf` 本身当上限，不是这一条路，没有改。握手阶段的小连接记录用 `__sk_add_backlog`，根本没有上限（`net/ipv4/tcp_minisocks.c:1013`），那是 §10 的事。第三，`sk_add_backlog` 里对用保留内存分配的包另有一道判断（`include/net/sock.h:1167`），补丁没有动，它和待办长不长无关。

补丁里"只在不是初始网络命名空间的连接上生效"这一句，是因为实验在另建的网络命名空间里跑，虚拟机自己的 ssh 连接在初始命名空间里，不能被这个改动影响。

### §9.4 两种内核各跑一遍

搭法：三个网络命名空间（一台机器里互相隔开的几套网络，各有各的网卡、路由和连接表；实验里用三个来当三台机器）client、router、server，两段虚拟网线。router 两个方向各加 5 毫秒延迟（ss 里 client 量到的最小来回时间约 10 毫秒，日志里 minrtt:10.101），去 server 方向限速 400 Mbit/s，没加丢包。client 网卡关掉 tso 和 gso（网卡一侧把小包合成大包的功能，§16 会讲），这样每个包是一个满包 1448 字节，上限的位置才看得出来。client 用普通的 send 一直写，写多快由内核的窗口和拥塞控制决定；全程没有自己造包、改包。

步骤：

1. 搭好三个命名空间，起 bpftrace（盯 `tcp_add_backlog` 和 `__release_sock`，只看 9000 端口这条连接）和 server，client 连上去开始写。
2. server 先正常读 3 秒，接收缓冲区自己长到约 9.4 MB（main 四遍里读到 9357389 到 9455405 字节），通告出去的窗口跟着长大（check 一组里第一遍，server 的 ss 读到 rcv_wnd 是 3120640 和 2941440 字节），client 的拥塞窗口长到约 2000 个包（卡住期间 client 的 ss 读到 cwnd 是 2013 到 2020）。
3. 第 3 秒，server 用 `setsockopt` 把 `SO_RCVBUF` 改成 4096，内核翻倍成 8192；上限随之变成 104960 字节。设过 `SO_RCVBUF` 以后，这条连接的接收缓冲区不再自动长（`net/core/sock.c:980` 置了一个锁定标志），日志里卡住期间 `sk_rcvbuf` 一直是 8192。
4. 紧接着 server 调一次 `recv`，把数据收进一块用 userfaultfd（让程序自己处理缺页的机制）登记过、但故意没人应答缺页的内存。`recv` 拷第一页时卡在缺页上，这期间 `tcp_recvmsg` 一直占着这条连接的记录；`/proc/PID/stack` 里是 `handle_userfault`。
5. 卡 8 秒后，另一个线程关掉 userfaultfd，`recv` 返回。server 把 `SO_RCVBUF` 改回 4 MB，再读 10 秒，每秒报一次读到多少字节。
6. 同一套脚本跑三个场景，每个场景每种内核各跑两遍：check 不改接收缓冲区，作对照；main 是上面的主实验；norto 同 main，但 client 去 server 的路由上设 `rto_min 20s`（重发超时的下限设成 20 秒），卡住期间没有确认也不会引起超时重发，放手后观察 25 秒。

![§9 实验：程序占着连接记录，待办队列装到哪里](pics/05-05-backlog-exp.svg)

图上两栏对着画同一条路：client 一直写，server 的程序被卡住，包进待办；没改的内核待办装到上限附近就丢，改过的内核装到 2.85 MB 左右，丢包转到了接收队列那一关。

结果（没改的内核是 7.0.0-lab00，改过的是 7.0.0-lab05；两遍的数用 / 隔开，是第一遍和第二遍）。先是对照 check，不改接收缓冲区：

| 量 | 没改的 7.0.0-lab00 | 改过的 7.0.0-lab05 |
|---|---|---|
| 待办最大值（字节） | 2851344 / 2861360 | 2880880 / 2846168 |
| 当时的上限（字节） | 19066992 / 18878028 | 18570732 / 19319166 |
| `TcpExtTCPBacklogDrop` | 0 / 0 | 0 / 0 |

主实验 main：

| 量 | 没改的 7.0.0-lab00 | 改过的 7.0.0-lab05 |
|---|---|---|
| 卡住期间 server 进程栈顶（第一遍） | `handle_userfault`，往下是 `__arch_copy_to_user`、`simple_copy_to_iter` | 同左 |
| 当时 `sk_rcvbuf` / `sk_sndbuf`，按公式算的上限（字节） | 8192 / 46080，104960 | 8192 / 46080，104960 |
| 卡住期间 `tcp_add_backlog` 被调用几次 | 1911 / 1915 | 1889 / 1891 |
| `TcpExtTCPBacklogDrop` | 1845 / 1844 | 0 / 0 |
| `TcpExtTCPBacklogCoalesce`（整个过程） | 82 / 108 | 1791 / 1816 |
| 卡住期间待办最大值 `sk_backlog.len`（字节） | 100048 / 107288 | 2851832 / 2856176 |
| 第一次丢包时是卡住后的第几次调用，当时 `len` 加 `rmem`（字节） | 第 67 次，105288 / 第 72 次，113976 | 没有丢包 |
| 放手后 `__release_sock` 处理完待办的用时 | 74 / 108 微秒 | 361 / 463 微秒 |
| client `TcpRetransSegs` | 1892 / 2014 | 1939 / 1939 |
| client `TcpExtTCPFastRetrans`、`TcpExtTCPSlowStartRetrans`（第一遍） | 999、888 | 0、1934 |
| server `TcpExtTCPOFODrop` | 2 / 3 | 125 / 125 |
| server `TcpExtRcvPruned` | 3 / 4 | 126 / 126 |
| 放手后第一次读到数据在第几秒 | 第 7 秒 / 第 3 秒 | 第 1 秒 / 第 2 秒 |
| 放手后每秒读到 45 MB 以上从第几秒起 | 第 8 秒 / 第 8 秒 | 第 2 秒 / 第 3 秒 |

norto（client 的 `rto_min` 设成 20 秒）：

| 量 | 没改的 7.0.0-lab00 | 改过的 7.0.0-lab05 |
|---|---|---|
| `TcpExtTCPBacklogDrop` | 1841 / 1824 | 0 / 0 |
| 卡住期间待办最大值（字节） | 118320 / 102944 | 2882024 / 2885632 |
| client `TcpRetransSegs` | 2115 / 1876 | 1902 / 2053 |
| client `TcpExtTCPFastRetrans`、`TcpExtTCPSlowStartRetrans`（第一遍） | 1816、298 | 0、1901 |
| server `TcpExtTCPOFODrop` | 4 / 3 | 128 / 128 |
| 放手后第一次读到数据在第几秒 | 第 13 秒 / 第 13 秒 | 第 13 秒 / 第 13 秒 |

最要紧的原始行（bpftrace 的输出：前三行来自 base-02-main-r1.log，是没改的内核；后两行来自 mod-02-main-r1.log，是改过的内核）：

```
FIRSTDROP t=4289ms hold_call_no=67 len=100048 rmem=5240 len+rmem=105288 truesize=2344 rcvbuf=8192 sndbuf=46080 limit=104960
RELEASE t=12291ms backlog_len_at_entry=100048 duration_us=74
RESULT all_calls=2050 all_drops=1845 hold_calls=1911 hold_drops=1845 hold_maxlen=100048 hold_maxrmem=5240 hold_rcvbuf=8192 hold_sndbuf=46080 hold_limit=104960
RELEASE t=12298ms backlog_len_at_entry=2851832 duration_us=361
RESULT all_calls=2115 all_drops=0 hold_calls=1889 hold_drops=0 hold_maxlen=2851832 hold_maxrmem=5240 hold_rcvbuf=8192 hold_sndbuf=46080 hold_limit=104960
```

和预计对一下。预计一：没改的内核上，待办涨到上限附近就开始丢。实际：把缓冲区改成 8192 以后上限是 104960 字节，没改的内核上待办最大 100048 到 118320 字节，第一次丢包时 `len` 加 `rmem` 在 105288 到 125008 字节之间，比上限多 0.3 到 20 KB。会超出一点，一是比较时不算正要排进去的这个包（`include/net/sock.h:1143`），二是前面摘录的合并一步在比上限之前，能并到队尾的包不查上限；这是从源码推的，没有逐个包核对。另外，第一次丢包是卡住后的第 67、72（main）、79、69（norto）次调用，而 1911 减 1845 等于 66，1915 减 1844 等于 71：也就是前面全部收下，从第一次丢包起，后面的包一个也没收（算出来的，不是单独量的）。

预计二：改过的内核不丢包，待办一直涨（预计四说的待办涨到耗尽内存，没有测，见第二点）。实际：`TcpExtTCPBacklogDrop` 是 0，待办涨到约 2.85 MB，是上限 104960 字节的约 27 倍，对上。涨到哪里就停，不是内核拦的：对照 check 里没改的内核上限约 19 MB（19066992 和 18878028 字节），待办也只到 2.85 MB 左右。client 一侧 ss 的前两次采样里，没有确认的包在 main 的四份日志里是 1886 到 1916 个，约 2.73 到 2.77 MB，和 2.85 MB 同量级；待办按 truesize 记，两个数不会相等。所以停在 2.85 MB，应该是 client 已经发出去、还没收到确认的量，这是推断，没有逐包核对。待办一直涨到耗尽内存这一条预计，没有测。

预计三：没改的内核上被丢的包靠重发补，改过的内核上不重发。实际：改过的内核上 `TcpRetransSegs` 是 1902 到 2053，没改的是 1876 到 2115，差不多。这不是脚本的问题，是这个做法本身的结果。待办放行了，但放锁时这些包进接收队列，接收缓冲区只有 8192 字节，接收队列那一关把后面的包丢了：server 的 `TcpExtTCPOFODrop` 是 125 到 128，没改的内核上只有 2 到 4（待办里本来只有 100 KB 左右）。这一关不在补丁改的地方。client 的重发也不一样：改过的内核上几乎全是超时之后整窗重发（`TcpExtTCPSlowStartRetrans` 1901 到 1934，`TcpExtTCPFastRetrans` 为 0），没改的内核上快速重传占大头（999 和 1816）。为什么改过的内核上没有走快速重传，没有查清。

有三处要读清楚（第二点是没有测到的）。

第一，这个条件是人为造的。守规矩的发送方只发对方通告的窗口以内的数据，窗口按接收缓冲区算，平常待办装不到 2 倍的接收缓冲区。要让它装得过上限，只能让两个数脱节：先让缓冲区和窗口按大的长大，再把 `SO_RCVBUF` 改小，上限按小缓冲区算，已经在路上的包照样到。正常程序一般不这样做。日志里的细节也要读清楚：main 卡住期间，server 的 ss 读到的 rcv_wnd 只有 3072，client 的 snd_wnd 也是 3072，后来通告的窗口很小；待办里的包是改小缓冲区那一刻已经发出去、还没确认的，推测大部分还排在 router 的延迟和限速队列里（没有量 router 的队列）。所以这个实验造出来的是"路上已有的包比新上限大得多"，不是"发送方违反窗口"。check 一组没有改缓冲区，两种内核待办都只装到 2.85 到 2.88 MB，一个包没丢：不让两个数脱节，守规矩的发送方碰不到这个上限。

第二，没有测到的是不看窗口一直发的对方（§2.5 第 6 条）。待办的上限防的正是这种对方，这个实验里没有，所以改过的内核上待办最多能涨到多少内存，没有测到；2.85 MB 只是这个 client 手里没确认的量，不能当成补丁以后的最大值。

第三，和时间有关的数只能看量级。`__release_sock` 的用时，main 里没改的是 74 和 108 微秒，改过的是 361 和 463 微秒（处理的分别是 100 KB 左右和 2.85 MB；两台实验机有时同时在跑，只说量级，微秒级的差别不当结论）。放手后第一次读到数据的时间在第 1 到第 13 秒之间，两种内核每遍差别都很大，这个量不能用来区分两种内核，也不能写成改过的内核恢复得更快。卡住期间 client 的 ss 读到的重发超时是 9063 到 21059 毫秒（main 四遍，norto 两种内核各第一遍），放手后要等这个定时器才重发；恢复时间和它有关，是对着数推的，没有逐遍核对。

### §9.5 不这样做，还能怎么做

| 做法 | 代价，或者违反哪条硬条件 | 谁这么做过 |
|---|---|---|
| 把上限去掉（这次实验做的） | 违反 C8·一台机器上很多程序：待办可以一直涨。量到的：守规矩的 client 下，待办涨到约 2.85 MB 才停，不丢包，但丢包挪到了接收队列那一关，重发数没有变少；不看窗口的对方没有测，内存最多涨到多少没有测到 | 2.6.34 之前的 Linux 没有上限，2010 年起因是本机回环网卡上跑 UDP 的 netperf 测试把内存耗尽，才加上（第四篇 §9.2） |
| 上限只看接收缓冲区 | 对 TCP 太紧：发送方调大发送缓冲区而接收缓冲区还是默认值时，待办太小，10Gb 以上的链路上确认被丢（第四篇 §9.3）。这次实验没有跑这一项，没有量到数 | 2.6.34 到 3.5 的 Linux，3.5 起把发送缓冲区也算进去（第四篇 §9.3、§9.4） |
| 占着的时候把收包一侧挡在外面（抬高中断优先级） | 这次实验没有跑，没有量到数；第四篇 §9.4 记着 BSD 这样做，Linux 没有走这条，没有找到 Linux 作者写原因的话 | BSD，没有核对过出处 |

7.0 选的是有上限的待办队列：上限随接收缓冲区和发送缓冲区算，外加 64 KB 余量。付出的代价是正常的突发有时被误丢，上限的算法 2010 年以来改过四次（第四篇 §9.3、§9.5）；丢得起，靠的是被丢的包没有被确认，发送方的底稿还在，会重发。这次实验量到的是：把上限拿掉，包不再丢在待办这一关，但在守规矩的发送方下，重发数没有因此变少。

### §9.6 和硬条件对一下

| 硬条件 | 在这个零件上的意思 | 源码里对付它的是哪一处 |
|---|---|---|
| C7·进程不一定在场 | 程序占着记录，或者被卡住，包照样要到，要有地方先存着 | `tcp_v4_rcv` 里按占用标记分两条路（`net/ipv4/tcp_ipv4.c:2318`）；`__release_sock` 放手时补做（`net/core/sock.c:3196`） |
| C8·一台机器上很多程序 | 一条连接的待办不能吃光大家共用的内存 | `tcp_add_backlog` 里算 `limit`（`net/ipv4/tcp_ipv4.c:2088`）；`sk_rcvqueues_full` 里比较（`include/net/sock.h:1148`） |
| C4·对方能收多少只有对方知道 | 守规矩的发送方只发对方通告的窗口以内的数据；窗口是以前通告的，上限是按现在的缓冲区算的，两个可以脱节 | `limit` 用现在的 `sk_rcvbuf` 算（`net/ipv4/tcp_ipv4.c:2088`）；这次实验就是靠这一点造出了条件 |
| C1·发包带上指纹 | 待办里丢掉的包没有被处理，没有被确认，发送方的底稿还在，会重发，所以丢得起 | 发送方留底稿、收到确认才删（§3.4 步骤 13）；这次实验里 client 的 `TcpRetransSegs` 是 1876 到 2115 |

这一节可以带走的做法：前后两个排队的地方合起来只设一个字节上限。待办队列和接收队列各自都会涨，`sk_rcvqueues_full` 把两者的字节数相加再比一个上限，而不是各设各的，这样包在前一处还是后一处排队，合起来占的内存都被同一个数管住。另一条是批量补做时先把整条链表摘下来，再放锁逐个处理：它出现在 `__release_sock` 里，处理的时候别的 CPU 还能继续往新的待办里排，处理完把计数清零，保证有人一直灌包时循环会结束。

问题：待办队列管的是已经建好的连接；连接还没建好、握到一半的时候，对方的请求排在哪里？这是 §10 握手时排队的两个地方的事。

## §10 握手时排队的两个地方

先说结论：一个正在监听的 socket 在握手期间有两个排队的地方，一个放握到一半的，一个放握完了、等程序 accept 的，两处的上限都是 listen 时给的那个数。这次改掉第二处的判断：在另建的网络命名空间里，等 accept 的队列永远不算满。listen 给 8、程序一直不 accept、client 每 25 毫秒发 8 条连接时，没改的内核里队列停在 9，client 一侧只有 16 条连上；改过的内核里 20000 条全部进了队列。对上的是 C8·一台机器上很多程序。

### §10.1 它在源码里是什么

程序调 listen 以后，内核替它做三次握手。握手分两段：对方的 SYN 到了，先记一条握到一半的记录（request_sock），回 SYN-ACK；对方最后的 ACK 到了，才建出完整的连接，挂进一条队列，等程序来 accept。因为 C7·进程不一定在场，握手不能等程序，所以内核要有地方存这些还没人接手的东西；因为 C8·一台机器上很多程序，这个地方不能没有上限，否则一个不 accept 的程序就能让内核替它收下任意多条连接。所以有了两个队列，各有一个上限，都取自 listen 的第二个参数。§3.3 步骤 5、步骤 7 讲过这两步，这里只看它们在 7.0 里长什么样。

| 结构体 | 字段 | 文件和行号 | 是什么 |
|---|---|---|---|
| `struct sock`（监听 socket） | `sk_ack_backlog` | `include/net/sock.h:538` | 握完了、还在等 accept 的连接数；`ss -l` 的 Recv-Q 显示的就是它 |
| `struct sock` | `sk_max_ack_backlog` | `include/net/sock.h:539` | listen 传进来的数，先被 somaxconn 截一刀（`net/socket.c:1923`，somaxconn 初值 4096，`net/core/net_namespace.c:391`），在 `net/ipv4/af_inet.c:207` 存下；`ss -l` 的 Send-Q；两个队列的上限都用它 |
| `struct inet_connection_sock` | `icsk_accept_queue` | `include/net/inet_connection_sock.h:85` | 监听 socket 的握手队列，类型是 `request_sock_queue` |
| `struct request_sock_queue` | `qlen` | `include/net/request_sock.h:182` | 握到一半的记录个数 |
| `struct request_sock_queue` | `rskq_accept_head`、`rskq_accept_tail` | `include/net/request_sock.h:185`、`include/net/request_sock.h:186` | 握完了等 accept 的那条链的头和尾，先进先出 |
| `struct request_sock` | `dl_next`、`sk` | `net/ipv4/inet_connection_sock.c:1393`、`net/ipv4/inet_connection_sock.c:1394` | 链上每个节点还是一个 request_sock：`sk` 指向握完手新建的连接记录，`dl_next` 指向链上的下一个 |
| `struct netns_ipv4` | `sysctl_tcp_syncookies`、`sysctl_max_syn_backlog`（可调项） | `net/ipv4/tcp_ipv4.c:3525`、`net/ipv4/tcp_ipv4.c:3503` | 前者初值 1：握到一半的队列满了，就不再记录，改发带校验信息的 SYN-ACK（syncookie）；后者是关掉 syncookie 时的第二道线，这台虚拟机上读到 256（来自 base-paced.log） |

两个队列在同一个结构体里，上限是同一个数；可是它们的计数放在两个地方：握到一半的记录数在 `qlen`，握完的连接数在监听 socket 自己的 `sk_ack_backlog`，链本身没有计数字段。

源码 `include/net/request_sock.h:177-190`：

```c
struct request_sock_queue {
	spinlock_t		rskq_lock;
	u8			rskq_defer_accept;
	u8			synflood_warned;

	atomic_t		qlen;
	atomic_t		young;

	struct request_sock	*rskq_accept_head;
	struct request_sock	*rskq_accept_tail;
	struct fastopen_queue	fastopenq;  /* Check max_qlen != 0 to determine
					     * if TFO is enabled.
					     */
};
```

两处的判断都写成"大于"，不是"大于等于"，所以 listen 给 8 时各能放 9 个；源码里在它上面特意写了一段注释，说不要改成大于等于（`include/net/sock.h:1093`）。

源码 `include/net/sock.h:1097-1100`：

```c
static inline bool sk_acceptq_is_full(const struct sock *sk)
{
	return READ_ONCE(sk->sk_ack_backlog) > READ_ONCE(sk->sk_max_ack_backlog);
}
```

握到一半的那个队列的判断在 `include/net/inet_connection_sock.h:291` 的 `inet_csk_reqsk_queue_is_full`，比较的是 `qlen` 和同一个 `sk_max_ack_backlog`，同样是大于（`include/net/inet_connection_sock.h:293`）。

![§10 源码里的这条路](pics/05-06-acceptq-path.svg)

图的上半是 SYN 和最后一个 ACK 在软中断里走的路，红色标出被改的三处判断；下半是程序 accept 把连接从链头取走的路。

### §10.2 顺着一条路读下来

先给调用链。包是软中断收的（§8 会讲），程序不在场；程序 accept 的方向在链后面说。还有一处被改的判断在 BPF 辅助函数 `tcp_get_syncookie_mss` 里，不在这条链上，§10.3 讲。

```
tcp_v4_rcv                                net/ipv4/tcp_ipv4.c:2147
  tcp_v4_do_rcv                           net/ipv4/tcp_ipv4.c:1859        （目的地是监听 socket）
    tcp_rcv_state_process                 net/ipv4/tcp_input.c:7170       （收到 SYN）
      tcp_v4_conn_request                 net/ipv4/tcp_ipv4.c:1682
        tcp_conn_request                  net/ipv4/tcp_input.c:7640       （被改的判断，在 7679）
    tcp_v4_cookie_check                   net/ipv4/tcp_ipv4.c:1823        （收到 ACK，没有记录，走 syncookie）
      cookie_v4_check                     net/ipv4/syncookies.c:405
        tcp_get_cookie_sock               net/ipv4/syncookies.c:197
  tcp_check_req                           net/ipv4/tcp_minisocks.c:690    （收到 ACK，有记录）
    tcp_v4_syn_recv_sock                  net/ipv4/tcp_ipv4.c:1702        （被改的判断，在 1722；syncookie 路径也到这里）
    inet_csk_complete_hashdance           net/ipv4/inet_connection_sock.c:1407
      inet_csk_reqsk_queue_add            net/ipv4/inet_connection_sock.c:1382
```

先看 SYN 进来。`tcp_conn_request` 先判握到一半的队列，再判等 accept 的链：

源码 `net/ipv4/tcp_input.c:7661-7682`：

```c
	isn = __this_cpu_read(tcp_tw_isn);
	if (isn) {
		/* TW buckets are converted to open requests without
		 * limitations, they conserve resources and peer is
		 * evidently real one.
		 */
		__this_cpu_write(tcp_tw_isn, 0);
	} else {
		syncookies = READ_ONCE(net->ipv4.sysctl_tcp_syncookies);

		if (syncookies == 2 || inet_csk_reqsk_queue_is_full(sk)) {
			want_cookie = tcp_syn_flood_action(sk,
							   rsk_ops->slab_name);
			if (!want_cookie)
				goto drop;
		}
	}

	if (sk_acceptq_is_full(sk)) {
		NET_INC_STATS(sock_net(sk), LINUX_MIB_LISTENOVERFLOWS);
		goto drop;
	}
```

第一段（7661 到 7678）处理握到一半的队列：它满了，开着 syncookie 就改发带校验信息的 SYN-ACK，不占记录；没开就直接丢这个 SYN，同时计一次 `TCPReqQFullDrop`（`net/ipv4/tcp_input.c:7562`）。第二段（7679 到 7682）处理等 accept 的链：满了就计一次 `ListenOverflows`，丢这个 SYN，不管 syncookie 开没开。丢掉以后不回 RST，client 隔一会儿会重发 SYN；文档对默认行为的说明是，突发造成的溢出，连接以后会自己恢复（`Documentation/networking/ip-sysctl.rst:338`）。

最后一个 ACK 到了，建连接的函数里再判一次：

源码 `net/ipv4/tcp_ipv4.c:1722-1723`：

```c
	if (sk_acceptq_is_full(sk))
		goto exit_overflow;
```

这里要再判一次，是因为 SYN 到最后一个 ACK 之间隔着一个来回，别的连接可能已经把链填满了：SYN 到的时候判过没满，不等于 ACK 到的时候还没满。满了就跳到函数末尾的 `exit_overflow`（`net/ipv4/tcp_ipv4.c:1808`），计一次 `ListenOverflows`，再经 `tcp_listendrop` 计一次 `ListenDrops`，返回空指针，一条连接也不建。调它的 `tcp_check_req` 拿到空指针（`net/ipv4/tcp_minisocks.c:929`），跳到下面这一段：

源码 `net/ipv4/tcp_minisocks.c:947-955`：

```c
listen_overflow:
	SKB_DR_SET(*drop_reason, TCP_LISTEN_OVERFLOW);
	if (sk != req->rsk_listener)
		__NET_INC_STATS(sock_net(sk), LINUX_MIB_TCPMIGRATEREQFAILURE);

	if (!READ_ONCE(sock_net(sk)->ipv4.sysctl_tcp_abort_on_overflow)) {
		inet_rsk(req)->acked = 1;
		return NULL;
	}
```

可调项 `tcp_abort_on_overflow` 默认是 0，走进这个 if：只把那条握到一半的记录标成 `acked`，返回空指针，这个 ACK 就被悄悄丢掉，不回任何包。记录还留在连接表里，靠自带的重发定时器（`net/ipv4/inet_connection_sock.c:1027` 起的 `reqsk_timer_handler`）继续重发 SYN-ACK。这时 client 早已收到 SYN-ACK，认为连接已经建立，server 一侧却没有这条连接：两端对状态的看法不一致，这是 C6·两端只能靠包对齐状态 在这里最直接的样子。可调项设成 1 时不进这个 if，往下走到发 RST 的那一段（第 957 行起）。

两道判断都过了，连接才挂进链（函数是 `inet_csk_reqsk_queue_add`，`net/ipv4/inet_connection_sock.c:1382`）：

源码 `net/ipv4/inet_connection_sock.c:1388-1402`：

```c
	spin_lock(&queue->rskq_lock);
	if (unlikely(sk->sk_state != TCP_LISTEN)) {
		inet_child_forget(sk, req, child);
		child = NULL;
	} else {
		req->sk = child;
		req->dl_next = NULL;
		if (queue->rskq_accept_head == NULL)
			WRITE_ONCE(queue->rskq_accept_head, req);
		else
			queue->rskq_accept_tail->dl_next = req;
		queue->rskq_accept_tail = req;
		sk_acceptq_added(sk);
	}
	spin_unlock(&queue->rskq_lock);
```

先拿 `rskq_lock`（自旋锁：拿不到就原地空转着等的锁，只用来保护很短的几条指令）；监听 socket 已经不在 LISTEN 状态，就把新连接扔掉；否则把新连接记在 request_sock 的 `sk` 字段里，把这个 request_sock 接在链尾，监听 socket 的 `sk_ack_backlog` 加 1（`net/ipv4/inet_connection_sock.c:1400`）。这个函数里没有任何上限判断：上限只靠它之前那两处 `sk_acceptq_is_full`。

程序 accept 时的方向相反：`inet_csk_accept` 调 `reqsk_queue_remove`（`include/net/request_sock.h:200`），拿同一把锁，从链头摘一个，把 `sk_ack_backlog` 减 1，所以 accept 取走的是最早握完的那条。链是空的时，`inet_csk_accept` 对非阻塞的 socket 直接返回 -EAGAIN，对阻塞的就睡下等；§3.3 步骤 8 里读过程序 accept 返回的那一步。

### §10.3 改的那一处

补丁一共三处，下面贴在一起，每一处各管一个时刻，贴完逐个说。

改的是这三处 `sk_acceptq_is_full` 调用：在不是初始网络命名空间的监听 socket 上，永远当作没满。

```diff
--- a/net/ipv4/tcp_input.c
+++ b/net/ipv4/tcp_input.c
@@ -7624,7 +7624,8 @@
 	if (!tcp_syn_flood_action(sk, rsk_ops->slab_name))
 		return 0;
 
-	if (sk_acceptq_is_full(sk)) {
+	/* tcp-lab 06: 在非初始网络命名空间里，永远不把等 accept 的队列当成满的 */
+	if (sk_acceptq_is_full(sk) && net_eq(sock_net(sk), &init_net)) {
 		NET_INC_STATS(sock_net(sk), LINUX_MIB_LISTENOVERFLOWS);
 		return 0;
 	}
@@ -7676,7 +7677,8 @@
 		}
 	}
 
-	if (sk_acceptq_is_full(sk)) {
+	/* tcp-lab 06: 在非初始网络命名空间里，永远不把等 accept 的队列当成满的 */
+	if (sk_acceptq_is_full(sk) && net_eq(net, &init_net)) {
 		NET_INC_STATS(sock_net(sk), LINUX_MIB_LISTENOVERFLOWS);
 		goto drop;
 	}
--- a/net/ipv4/tcp_ipv4.c
+++ b/net/ipv4/tcp_ipv4.c
@@ -1719,7 +1719,8 @@
 #endif
 	struct ip_options_rcu *inet_opt;
 
-	if (sk_acceptq_is_full(sk))
+	/* tcp-lab 06: 在非初始网络命名空间里，永远不把等 accept 的队列当成满的 */
+	if (sk_acceptq_is_full(sk) && net_eq(sock_net(sk), &init_net))
 		goto exit_overflow;
 
 	newsk = tcp_create_openreq_child(sk, req, skb);
```

三处各管一个时刻：第一处在 `tcp_get_syncookie_mss`（`net/ipv4/tcp_input.c:7627`），是 BPF 辅助函数 `tcp_v4_get_syncookie`（`net/ipv4/tcp_ipv4.c:1834`）生成 cookie 之前的判断，实验里没有跑 BPF 程序，这一处没有被走到过，为了三处一致一起改；第二处是 SYN 到的时候（`net/ipv4/tcp_input.c:7679`）；第三处是最后一个 ACK 到的时候（`net/ipv4/tcp_ipv4.c:1722`），带 cookie 的 ACK 建连接也经过这里。第二处函数里已经有局部变量 `net`，所以写 `net_eq(net, &init_net)`，另两处写 `net_eq(sock_net(sk), &init_net)`，意思相同。

为什么改这三处就够：在 7.0 这份源码的 `net` 和 `include` 里，`sk_acceptq_is_full` 一共只有这三处调用，再没有别处（另外只有 `include/net/sock.h:1097` 的定义）；链本身没有别的计数上限，`inet_csk_reqsk_queue_add` 只是接链、加 1。同一件事别处还有没有把关：握到一半的队列那道判断（`net/ipv4/tcp_input.c:7671`、`net/ipv4/tcp_input.c:7621`）留着没动，这样实验能看到"只去掉一个，另一个还在"；关掉 syncookie 时还有一条按 `tcp_max_syn_backlog` 丢 SYN 的规则（`net/ipv4/tcp_input.c:7726` 起），它要握到一半的记录超过 256 减 64 才触发，listen 给 8 时握到一半的记录最多 9 条（从上面的判断推的），用不上；`reqsk_timer_handler` 里按 `sk_max_ack_backlog` 清理旧记录（`net/ipv4/inet_connection_sock.c:1084`）用的是 `qlen`，不受这次改动影响。IPv6 的建连接函数有没有自己的判断，这份源码树里没有 `net/ipv6`，没有查；补丁没有覆盖 IPv6，实验只用 IPv4。

补丁里"只在不是初始网络命名空间的监听 socket 上生效"这一句，是因为实验用另建的网络命名空间当 client、router、server 三台机器（网络命名空间：一台机器里互相隔开的几套网络，各有各的网卡、路由和连接表），虚拟机自己的 ssh 在初始命名空间里，监听 ssh 的 sshd 不能因为这个改动失去上限。代价是命名空间里所有监听 socket 都没有上限，包括 server 一侧的；这次实验里 server 只有一个监听 socket。

没有上限以后会不会让内核出别的问题，没有从源码里逐项核：`sk_ack_backlog` 是 32 位无符号整数，20000 远没到头；关掉监听 socket 时 `inet_csk_listen_stop`（`net/ipv4/inet_connection_sock.c:1456`）要把链上的连接逐个销毁，这个函数里有没有让出 CPU 的调用没有读完。实验里每一步都先让 `acq_listen` 把队列 accept 取空、再收尾，所以"关闭监听 socket 时链上还排着两万条"这种情况没有试过；日志里没有看到卡死的迹象，没有单独核对内核日志。

### §10.4 两种内核各跑一遍

搭法：三个命名空间 client（10.0.1.2）、router、server（10.0.2.2），两段虚拟网线。router 的两个出口各加 5 毫秒延迟，没加丢包，没限速。SYN 去程只经过 router 通往 server 的那个出口，SYN-ACK 回程只经过通往 client 的那个出口，所以一个来回约 10 毫秒；日志里第一条连接建成的时间是 0.010 到 0.015 秒（各日志汇总里的 `first_ok_s`），和这个数一致。server 上的 `acq_listen` 做 `listen(fd, 8)`，之后一直不 accept。client 上的 `acq_conn` 用非阻塞的 connect 发起 20000 条连接，建成的都不关。client 的临时端口范围是 32768 到 60999（来自日志里的 `ip_local_port_range`），够 20000 条用。

一共三个步骤，每步重搭网络，区别只有三个参数：paced 关 syncookie，每 25 毫秒发 8 个 connect，最多等 100 秒；burst-cookie 开 syncookie（系统默认），每轮 500 个、不等、尽快发，最多等 30 秒；burst-nocookie 关 syncookie，发法同 burst-cookie，最多等 30 秒。

paced 的 25 毫秒是这么定的：SYN 发出后，最后的 ACK 要走去程、回程、再去程三段，约 15 毫秒到达 server；25 毫秒比这长，所以每一轮到的时候上一轮已经握完，握到一半的队列不会成为限制，只剩等 accept 的链在限制。另外两步一口气发，两个队列都会被冲到。

步骤：

1. 搭好三个命名空间，设 server 的 syncookie，起 `acq_listen`，用 `ss -ltn` 看到 Recv-Q 0、Send-Q 8。
2. 起 `acq_conn`，按上面的节奏发 20000 条，全部有结果就提前结束，否则等到时间；再等 2 秒让在路上的包落地。
3. 量：`ss -ltn` 的 Recv-Q 和 Send-Q、server 一侧各状态的连接数、`nstat` 里的 ListenOverflows、ListenDrops、TCPReqQFullDrop、SyncookiesSent、SyncookiesRecv，`/proc/slabinfo` 里 TCP 和 request_sock_TCP 的活跃对象数，整机的 MemAvailable。
4. 给 `acq_listen` 发信号，让它一次 accept 到队列空，数取走多少、用多久。两种内核各把这三步完整跑两遍，同一版脚本。

![§10 实验：不 accept 的 server 能收下多少连接](pics/05-06-acceptq-exp.svg)

图的上半画三台机器和连线，下半把三个步骤各画一条，每条里没改的内核和改过的内核上下对着，队列长度和 client 连上的条数标在图上。

结果（没改的内核是 7.0.0-lab00，改过的是 7.0.0-lab06；两遍的数用"，"隔开，先第一遍后第二遍；监听的 backlog 是 8，client 一共发起 20000 条）：

| 量 | 没改的 7.0.0-lab00 | 改过的 7.0.0-lab06 |
|---|---|---|
| paced：等 accept 队列长度 / 上限（Recv-Q / Send-Q） | 9 / 8，9 / 8 | 20000 / 8，20000 / 8 |
| paced：client 一侧连上的条数 | 16，16 | 20000，20000 |
| paced：client 发完用时（秒） | 100.023（到时间停，还有 19984 条没有结果），100.093 | 62.490，62.497 |
| paced：accept 一次取走 | 9，9 | 20000，20000 |
| paced：ListenOverflows（等于 ListenDrops） | 210889，210881 | 0，0 |
| paced：client 重发 SYN 的次数（TCPSynRetrans） | 190872，190864 | 0，0 |
| paced：slab 里 TCP 对象增加数（client、server 两边合计） | 19848，19836 | 39840，39852 |
| paced：slab 里 request_sock_TCP 活跃对象（建完时） | 84，56 | 20048，20048 |
| paced：整机 MemAvailable 变化（kB，两遍差一成多，只看量级） | -95040，-93652 | -134800，-116300 |
| burst-cookie：client 连上的条数 | 993，1952 | 20000，20000 |
| burst-cookie：等 accept 队列长度 | 9，9 | 19120，18693 |
| burst-cookie：SyncookiesSent / SyncookiesRecv | 984 / 984，1943 / 1026 | 18587 / 17702，18817 / 17510 |
| burst-cookie：ListenOverflows | 123690，110763 | 0，0 |
| burst-cookie：client 发完用时（秒，量级） | 30.081（到时间停），30.098 | 2.714，1.909 |
| burst-nocookie：client 连上的条数 | 13，9 | 942，833 |
| burst-nocookie：等 accept 队列长度 | 9，9 | 942，833 |
| burst-nocookie：TCPReqQFullDrop | 1670，601 | 114084，109934 |
| burst-nocookie：ListenOverflows | 118703，104653 | 0，0 |

burst 两步里的条数和计数两遍相差一成到几倍，取决于 client 发包多快、router 的延迟队列丢多少包、两台实验机有没有同时抢 CPU，只看量级。paced 里的 9、16、20000 两遍相同。

最能说明问题的原始行，来自 base-paced.log（没改的，建完 100 秒以后）：

```
LISTEN 9      8            0.0.0.0:9000      0.0.0.0:*
TcpExtListenOverflows           210889             0.0
```

和 mod-paced.log（改过的，62.5 秒发完以后）：

```
LISTEN 20000  8            0.0.0.0:9000      0.0.0.0:*
TcpExtListenOverflows           0                  0.0
request_sock_TCP   20048  20064    328   24    2 : tunables    0    0    0 : slabdata    836    836      0
```

和预计对一下。预计是：没改的内核里队列是 9（listen 给 8，判断用大于，所以 8 加 1）；paced 里 client 一侧连上 16 条，算法是第 1 轮 8 个都过，握完链长 8，第 2 轮的 8 个 SYN 到的时候 8 大于 8 不成立，也都过，各自收到 SYN-ACK；第 2 轮最后的 ACK 到时，第一个把链撑到 9，其余 7 个在 `tcp_v4_syn_recv_sock` 被判满、悄悄丢掉；第 3 轮起 SYN 在 `tcp_conn_request` 就被丢。改过的内核里 paced 发完 20000 条约需 20000 除以 8 乘 25 毫秒等于 62.5 秒，队列 20000，取走 20000；burst-cookie 里最后的 ACK 都能建出连接，队列 20000；burst-nocookie 里只剩握到一半的队列限制，建成几百到一两千条。实际对上的：没改的三个步骤队列都是 9，取走 9；paced 里 client 连上 16，server 一侧 9，两遍一样；改过的 paced 全部建成、队列 20000、取走 20000，两个判满的计数都是 0；发完用时 62.490 和 62.497 秒，比预计的 62.5 小 10 毫秒以内，原因没有查，可能是脚本里定时用累加的时间点、第一轮不等；burst-nocookie 建成 942 和 833 条，在预计范围里，ListenOverflows 是 0，被丢的 SYN 全记在 TCPReqQFullDrop 上（改过的内核 ListenDrops 和它相等，没改的 ListenDrops 等于 ListenOverflows 加 TCPReqQFullDrop，两遍都是）。burst-cookie 里 SyncookiesRecv 大于 0（17702 和 17510），说明带 cookie 的 ACK 在改过的内核里能建出连接，补丁对 cookie 这条路也生效。

对不上或者没有查清的有三处，另有内存的两点。第一，来回时间不是 20 毫秒。每个出口加 5 毫秒，容易算成一个来回 20 毫秒；实际 SYN 去程和 SYN-ACK 回程各只经过一个出口，来回约 10 毫秒（见上面第一条连接建成的时间）。25 毫秒的间隔仍然比握手需要的 15 毫秒长，paced 的算法不受影响；16 这个数两遍都对上了。

第二，改过的 burst-cookie 里 client 一侧 20000 条都认为连上了，server 一侧的队列只有 19120 和 18693 条，比预计的 20000 少 880 和 1307 条。SyncookiesSent 比 SyncookiesRecv 多 885 和 1307，和少掉的条数接近。同一步里 router 通往 server 的那个延迟队列丢了 2585 和 2628 个包（日志里 `tc -s qdisc` 的 dropped，limit 是 1000，被每轮 500 个的突发挤满）。这是一个推断，没有逐条抓包证实：一部分最后的 ACK 在这个队列里被丢，带 cookie 的 SYN-ACK 在 server 一侧没有记录，server 不会重发，client 又不发数据，这条连接就只存在于 client 一侧。这是延迟队列的缓冲限制造成的，不是补丁造成的；没改的内核里同一步，这个队列也丢了包（第一遍 1307 个，第二遍 10326 个）。

第三，没改的 paced 里 server 一侧 SYN-RECV 的条数，按上面的算法预计是 7，实际两遍都是 0。这 7 条记录去了哪里，没有查清；`reqsk_timer_handler` 的后半段（重发次数用完以后什么时候清掉记录）没有读完。client 连上 16 而 server 一侧只有 9，差的 7 条是"client 以为连上、server 没有"，这是从算法和数字推出来的，没有抓包逐条验证。没改的 burst-nocookie 第一遍收尾时 server 一侧有 4 条 SYN-RECV，第二遍是 0，client 连上 13 对 9，差别没有查。

内存的两点。slab 里 TCP 对象增加数是个稳定的数：改过的 paced 里 39840 和 39852，client 和 server 各约 2 万个；没改的 paced 里 19848 和 19836，是 client 一侧 20000 条 SYN-SENT 的连接各占一个对象。每条排在链上的连接在 server 一侧占一个 2368 字节的 TCP 对象，加一个 328 字节的 request_sock_TCP 对象，合起来 2696 字节；整机多占了多少没有单独量（MemAvailable 少了 116 到 135 MB 是 client 和 server 两边合计，还含别的小分配），不能除出一个确定的每条连接的数。`/proc/net/sockstat` 里的 TCP mem 也不能用来量这个：没改的 paced 是 19712 页和 19200 页，改过的是 256 页和 515 页，推测没改的那个数是 client 一侧 2 万个排着的 SYN 包，没有直接验证。

### §10.5 不这样做，还能怎么做

| 做法 | 代价，或者违反哪条硬条件 | 谁这么做过 |
|---|---|---|
| 把等 accept 的上限去掉（这次实验做的） | 违反 C8·一台机器上很多程序：一个不 accept 的程序让内核替它收下了 20000 条连接，server 一侧每条占 2368 加 328 字节，整机 MemAvailable 少了约 116 到 135 MB（client、server 两边合计）；也违反 C7·进程不一定在场的另一半：程序不在场时内核替它收多少，必须有个有限的数。一次 accept 取空 20000 条用了 96.0 毫秒和 132.3 毫秒（量级约 0.1 秒） | 没有核对过出处 |
| 满了不悄悄丢，回 RST：可调项 `tcp_abort_on_overflow` 设成 1（`net/ipv4/tcp_minisocks.c:952` 判断它） | client 马上得到连接被重置，不再重试，突发时丢连接；文档说开了会伤到 client（`Documentation/networking/ip-sysctl.rst:338`）。好处是不再让 client 以为连上了（C6·两端只能靠包对齐状态）。这次实验没有跑这一项，没有量到数 | 7.0 自带的开关，默认关；哪些部署打开了，没有核对过出处 |
| 握完手也先不建连接，等对方的第一个数据包再建：socket 选项 `TCP_DEFER_ACCEPT`（`net/ipv4/tcp_minisocks.c:914`） | 只对 client 先开口的协议有用；server 先说话的协议，client 不发数据就一直等不到。这是从源码推的，这次实验没有跑，没有量到数。没建连接的那段时间只占 request_sock 大小（文档写约 304 字节，`Documentation/networking/ip-sysctl.rst:631`） | 7.0 里现成的选项，哪些程序设它，没有核对过出处 |

7.0 选的是：保留上限，满了就丢 SYN 或者丢最后的 ACK，不回 RST，让 client 靠重发 SYN 补上。付出的两个代价是：client 可能认为已经连上而 server 没有这条连接（没改的 paced 里 16 对 9），以及 client 一直重发 SYN（没改的 paced 里 100 秒重发了约 19 万次，两遍 190872 和 190864）。这次实验量到的是没改的内核上队列停在 9，client 在 100 秒里没有建成剩下的 19984 条。

### §10.6 和硬条件对一下

| 硬条件 | 在这个零件上的意思 | 源码里对付它的是哪一处 |
|---|---|---|
| C8·一台机器上很多程序 | 内核替一个监听 socket 收下多少还没人接的连接，必须有个有限的数，否则一个慢程序能吃掉整台机器的内存 | `sk_acceptq_is_full` 的上限判断（`include/net/sock.h:1097`），三处调用（`net/ipv4/tcp_input.c:7679`、`net/ipv4/tcp_ipv4.c:1722`、`net/ipv4/tcp_input.c:7627`） |
| C7·进程不一定在场 | 三次握手由内核代办，程序可以慢、忙或者不在，所以要有一个放"握完了没人接"的地方，满了还要让对方知道 | 握完的链 `rskq_accept_head`、`rskq_accept_tail`（`include/net/request_sock.h:185`、`include/net/request_sock.h:186`）；满了丢包让对方重发（`net/ipv4/tcp_input.c:7681`） |
| C6·两端只能靠包对齐状态 | client 收到 SYN-ACK 就认为连上了，最后的 ACK 被丢时 server 没有这条连接，两端对不上 | `tcp_check_req` 里 `acked` 标志和返回空指针（`net/ipv4/tcp_minisocks.c:953`）；没改的 paced 里 client 连上 16、server 一侧 9，差的 7 条是推断，没有逐条验证 |

这一节可以带走的做法：把"收下"和"交给应用"分成两道，各自有上限，上限满了就丢弃并计数，让发起方过一会儿重试，而不是回一个错误。它出现在这一节的两个队列上：握到一半的记录有一个上限，满了关着 syncookie 就丢 SYN，开着就改发 cookie；握完的连接有一个上限，满了就丢包重发；默认没有哪一道是回 RST。第二条：在真正放进去的那一刻再判一次上限，不能只在入口判一次。它出现在这一节的 `tcp_v4_syn_recv_sock`：SYN 到的时候判过没满，到最后一个 ACK 建连接时队列可能已经被别的连接填满，所以放进链之前再判一次；放进链的函数自己不判，上限完全靠这两次判断。

问题：client 以为连上了、发出去的数据却没有回音，或者 SYN-ACK、ACK 在路上丢了，发送方是怎么知道包丢了、什么时候重发的？这是 §11 重发的两条路。

## §11 重发的两条路

先说结论：发送方知道包丢了，主要靠两个来源：重发定时器到点，或者对方的确认里写着"后面的收到了，中间缺一段"。7.0 里这两个来源最后都落在每个包身上的"丢了"标记上。这次改掉的是处理确认时给包标"丢了"的那一步，在另建的命名空间里只剩定时器。1% 丢包、来回约 20 毫秒、传 20 MiB，没改的内核约 26 到 27 秒、超时 0 次，改过的约 36 秒、超时 75 到 79 次。对上的是 C1·发包带上指纹和 C3·延迟不可预知。

### §11.1 它在源码里是什么

发出去的包丢了，没有人通知（C1·发包带上指纹），发送方只能自己判断。它手里有两种信息：一种是等了够久还没有确认；另一种是对方的确认里说明已经收到了后面的哪几段，这种确认叫选择确认（SACK）。7.0 把两种信息记在同一份账里：连接记录（sock）里有几个计数，分别是对方说收到了几个包、被标成丢了几个包、已经重发几个包；每个包的容器（sk_buff）身上有一个标记位，标了"丢了"的包才会被重发。第三篇 §10 讲了两条路各自走到哪里，这里看账本长什么样。

判断"这个包该标丢了"需要两把尺。一把数个数：C2·到的次序不保证，确认里缺一段既可能是丢了，也可能只是还在路上，越过去的包越多，越可能是丢了。一把看时间：C3·延迟不可预知，等多久没有固定答案，只能拿最近量到的往返时间来比。两把尺用到的量如下：

| 结构体 | 字段 | 文件和行号 | 是什么 |
|---|---|---|---|
| `tcp_sock` | `lost_out` | `include/linux/tcp.h:227` | 已经被标成丢了的包数；是否进入恢复状态只看它是不是 0 |
| `tcp_sock` | `sacked_out` | `include/linux/tcp.h:228` | 对方用选择确认说已经收到的包数；不带选择确认的连接里，用重复确认（对方又把同一个编号确认了一遍）的个数估 |
| `tcp_sock` | `reordering` | `include/linux/tcp.h:210` | 当前认为的乱序程度，单位是包；初值 3（`net/ipv4/tcp_ipv4.c:3526`），就是老办法"三个重复确认"里的 3 |
| `tcp_sock` | `rack` | `include/linux/tcp.h:379` | 最近一个被确认的包是什么时候发的、它的往返时间、它的结束序号；定义在下面的摘录里 |
| `tcp_sock` | `tsorted_sent_queue` | `include/linux/tcp.h:276` | 按发送时间排好、还没被选择确认的包；按时间判断丢包，就沿着它从最早发的往后看 |
| `inet_connection_sock` | `icsk_ca_state` | `include/net/inet_connection_sock.h:103` | 拥塞状态：Open（正常）、Disorder（轻微乱序）、CWR（窗口刚缩过）、Recovery（确认里发现丢包后的恢复）、Loss（重发定时器超时之后） |
| `tcp_skb_cb` | `sacked` | `include/net/tcp.h:1044` | 每个包身上的标记位；`TCPCB_LOST` 是"丢了"，同一个枚举里的 `TCPCB_SACKED_ACKED` 是"对方说收到了" |
| `netns_ipv4` | `sysctl_tcp_early_retrans` | `include/net/netns/ipv4.h:63` | 超时前试探（TLP）的开关，按命名空间设；初值 3（`net/ipv4/tcp_ipv4.c:3542`） |

"按时间判断"这一把尺用到的几个数，放在连接记录里一个小结构体里。因为要拿"最近一个被确认的包"当参照，所以记下它的发送时间、它的往返时间和它的结束序号；凡是比它更早发出、却还没被确认的包，等过一个往返时间再加一小段乱序窗口，就判丢：

源码 `include/linux/tcp.h:378-389`：

```c
	/* Information of the most recently (s)acked skb */
	struct tcp_rack {
		u64 mstamp; /* (Re)sent time of the skb */
		u32 rtt_us;  /* Associated RTT */
		u32 end_seq; /* Ending TCP sequence of the skb */
		u32 last_delivered; /* tp->delivered at last reo_wnd adj */
		u8 reo_wnd_steps;   /* Allowed reordering window */
#define TCP_RACK_RECOVERY_THRESH 16
		u8 reo_wnd_persist:5, /* No. of recovery since last adj */
		   dsack_seen:1, /* Whether DSACK seen after last adj */
		   advanced:1;	 /* mstamp advanced since last lost marking */
	} rack;
```

最后一个字段 `advanced` 记着自上次标丢以来，这几个数有没有更新。没更新就不用再把整条队列扫一遍。

![§11 源码里的这条路](pics/05-07-fastrexmit-path.svg)

图的左半是处理确认时从收包走到"标丢"再到重发的那条路，右半是定时器那条路，红色标出的是这次改的判断。

### §11.2 顺着一条路读下来

先给两条路的调用链：处理确认的，从包进来到重发；和定时器的。§3.4 的步骤 13 里走过一次 `tcp_ack`，那次确认不可疑，没有进 `tcp_fastretrans_alert`；这里看可疑的确认：

```
tcp_v4_rcv                          net/ipv4/tcp_ipv4.c:2147
  tcp_v4_do_rcv                     net/ipv4/tcp_ipv4.c:1859
    tcp_rcv_established             net/ipv4/tcp_input.c:6519
      tcp_ack                       net/ipv4/tcp_input.c:4246
        tcp_fastretrans_alert       net/ipv4/tcp_input.c:3328
          tcp_identify_packet_loss  net/ipv4/tcp_input.c:3297   （被改的判断在这里）
            tcp_rack_mark_lost      net/ipv4/tcp_recovery.c:95  （带选择确认的连接）
              tcp_rack_detect_loss  net/ipv4/tcp_recovery.c:58
                tcp_mark_skb_lost   net/ipv4/tcp_input.c:1329
            tcp_newreno_mark_lost   net/ipv4/tcp_recovery.c:142 （不带选择确认的连接）
          tcp_enter_recovery        net/ipv4/tcp_input.c:3177
        tcp_xmit_recovery           net/ipv4/tcp_input.c:4165
          tcp_xmit_retransmit_queue net/ipv4/tcp_output.c:3727

（另一条路，从定时器进来）
tcp_write_timer_handler             net/ipv4/tcp_timer.c:694
  tcp_retransmit_timer              net/ipv4/tcp_timer.c:534
    tcp_enter_loss                  net/ipv4/tcp_input.c:2553
      tcp_timeout_mark_lost         net/ipv4/tcp_input.c:2523
```

第一站，`tcp_ack` 里有一个判断（`net/ipv4/tcp_input.c:4382`）：这个确认没有确认到新数据、或者带着拥塞提示、或者连接不在 Open 状态，就算"可疑"，交给 `tcp_fastretrans_alert`。重复确认和带选择确认的确认都是可疑的。`tcp_fastretrans_alert` 按拥塞状态分支，三个分支各调一次判丢包的总入口（`net/ipv4/tcp_input.c:3389`、`net/ipv4/tcp_input.c:3403`、`net/ipv4/tcp_input.c:3419`，依次是 Recovery、Loss、其余状态）。总入口就是补丁改的那个函数：

源码 `net/ipv4/tcp_input.c:3297-3314`：

```c
static void tcp_identify_packet_loss(struct sock *sk, int *ack_flag)
{
	struct tcp_sock *tp = tcp_sk(sk);

	if (tcp_rtx_queue_empty(sk))
		return;

	if (unlikely(tcp_is_reno(tp))) {
		tcp_newreno_mark_lost(sk, *ack_flag & FLAG_SND_UNA_ADVANCED);
	} else {
		u32 prior_retrans = tp->retrans_out;

		if (tcp_rack_mark_lost(sk))
			*ack_flag &= ~FLAG_SET_XMIT_TIMER;
		if (prior_retrans > tp->retrans_out)
			*ack_flag |= FLAG_LOST_RETRANS;
	}
}
```

发送队列空了就什么也不做。连接不带选择确认（Reno），交给 NewReno：重复确认数达到 `reordering` 时，把重发队列的第一个包标丢（`net/ipv4/tcp_recovery.c:147`）。带选择确认的，交给 RACK（按发送时间判断丢包的办法）。RACK 如果还要再等，会自己挂一个乱序等待定时器（`net/ipv4/tcp_recovery.c:108`），所以这里把"重设重发定时器"的标志去掉，免得两个定时器互相覆盖。

标完以后，要不要进恢复状态，只看一个数：`tcp_time_to_recover`（`net/ipv4/tcp_input.c:2716`）只检查 `lost_out` 是不是非 0。所以"进不进恢复状态"完全由有没有包被标成丢了决定。进入恢复的那一步会给 `TCPSackRecovery` 加一（`net/ipv4/tcp_input.c:3190`），然后 `tcp_xmit_recovery` 去重发。

第二站，RACK 怎么挑出该标的包。因为 C3·延迟不可预知，一个包等多久才算丢，要拿最近量到的往返时间来比；因为 C2·到的次序不保证，还要再留一段给乱序的余地，这一段叫乱序窗口。挑包的循环从最早发的包往后看：

源码 `net/ipv4/tcp_recovery.c:76-91`：

```c
		if (!tcp_skb_sent_after(tp->rack.mstamp,
					tcp_skb_timestamp_us(skb),
					tp->rack.end_seq, scb->end_seq))
			break;

		/* A packet is lost if it has not been s/acked beyond
		 * the recent RTT plus the reordering window.
		 */
		remaining = tcp_rack_skb_timeout(tp, skb, reo_wnd);
		if (remaining <= 0) {
			tcp_mark_skb_lost(sk, skb);
			list_del_init(&skb->tcp_tsorted_anchor);
		} else {
			/* Record maximum wait time */
			*reo_timeout = max_t(u32, *reo_timeout, remaining);
		}
```

前面比较发送时间：发得比"最近被确认的那个包"还晚的包，没被确认说明不了什么，循环就停。剩下的算 `remaining`（等的时间减去已经过去的时间，`net/ipv4/tcp_recovery.c:32` 的 `tcp_rack_skb_timeout`），小于等于 0 就标丢，大于 0 就记下还要等多久。乱序窗口怎么取：

源码 `net/ipv4/tcp_recovery.c:9-20`：

```c
	if (!tp->reord_seen) {
		/* If reordering has not been observed, be aggressive during
		 * the recovery or starting the recovery by DUPACK threshold.
		 */
		if (inet_csk(sk)->icsk_ca_state >= TCP_CA_Recovery)
			return 0;

		if (tp->sacked_out >= tp->reordering &&
		    !(READ_ONCE(sock_net(sk)->ipv4.sysctl_tcp_recovery) &
		      TCP_RACK_NO_DUPTHRESH))
			return 0;
	}
```

没见过乱序的连接上，有两种情况取 0：已经在恢复或超时状态里；或者对方已经说收到了不少于 `reordering` 个包。后一种就是老办法"三个重复确认"在带选择确认的连接上的样子：因为 C2·到的次序不保证，缺一段可能是乱序，所以定一个门槛；因为乱序一般不会让三个以上的包越过去，所以这个数取 3（`include/net/tcp.h:96`），超过就当丢了，不再等。取 0 的意思是：只要有包比它晚发、先被确认了，它又已经等过一个往返时间，就立刻标丢。其余情况取最小往返时间的四分之一，不超过平滑往返时间。

第三站，标了丢的包在哪里重发、怎么计数：

源码 `net/ipv4/tcp_output.c:3764-3774`：

```c
		} else if (!(sacked & TCPCB_LOST)) {
			if (!hole && !(sacked & (TCPCB_SACKED_RETRANS|TCPCB_SACKED_ACKED)))
				hole = skb;
			continue;

		} else {
			if (icsk->icsk_ca_state != TCP_CA_Loss)
				mib_idx = LINUX_MIB_TCPFASTRETRANS;
			else
				mib_idx = LINUX_MIB_TCPSLOWSTARTRETRANS;
		}
```

不在 Loss 状态时重发的包记在 `TCPFastRetrans`，在 Loss 状态时记在 `TCPSlowStartRetrans`。所以读这两个计数，就知道一个重发的包走的是第二条路还是超时之后的恢复。定时器到点时自己发的那一个包，是在 `tcp_retransmit_timer` 里发的（`net/ipv4/tcp_timer.c:630`），不经过这里，两个计数都不记；它记在 `TCPTimeouts`（`net/ipv4/tcp_timer.c:602`）。

第四站，定时器那一条路。`tcp_retransmit_timer` 到点，先进 Loss 状态：`tcp_enter_loss` 把拥塞窗口缩到在途包数加 1（`net/ipv4/tcp_input.c:2573`；C5·路上容量没人报，超时说明路上出了事，窗口要大幅缩），再把包标丢。队首的包一定标丢，其余的只标已经等够了时间的，刚发出去的先不标（`net/ipv4/tcp_input.c:2544`）。超时之后的确认再到时，Loss 状态里也先处理超时之后的恢复（`tcp_process_loss`，`net/ipv4/tcp_input.c:3214`），再调判丢包的总入口（`net/ipv4/tcp_input.c:3403`）。这是补丁要保留的：它属于超时之后的恢复。

还有一条不标丢的路，超时前的试探（TLP）。因为 C1·发包带上指纹，窗口尾部的包丢了，后面没有包能让对方说话，所以内核在超时之前先多发一个包试一试（§3.4 的步骤 10 里，echo 实验每个包发完挂上的就是这个试探定时器）。`tcp_early_retrans` 取 3 或 4 才开，并且只在带选择确认、状态是 Open 或 CWR 时才挂（`net/ipv4/tcp_output.c` 的第 3118 行）。到点的函数是 `tcp_send_loss_probe`。试探的间隔，按源码是两倍平滑往返时间再加 2 毫秒（有多个包在途时），本实验里约 40 多毫秒，这是算出来的，没有量。

### §11.3 改的那一处

改掉的是判丢包总入口的开头：在不是初始网络命名空间的连接上，只要不在超时之后的 Loss 状态，就直接返回，不从确认里标任何包。

```diff
--- a/net/ipv4/tcp_input.c
+++ b/net/ipv4/tcp_input.c
@@ -3301,6 +3301,11 @@
 	if (tcp_rtx_queue_empty(sk))
 		return;
 
+	/* tcp-lab 07: 在非初始网络命名空间里，不再从对方的确认里把包标成丢了；超时以后的恢复（CA_Loss）不受影响 */
+	if (!net_eq(sock_net(sk), &init_net) &&
+	    inet_csk(sk)->icsk_ca_state != TCP_CA_Loss)
+		return;
+
 	if (unlikely(tcp_is_reno(tp))) {
 		tcp_newreno_mark_lost(sk, *ack_flag & FLAG_SND_UNA_ADVANCED);
 	} else {
```

为什么改这一处就够。收到确认时的两种判断（NewReno 在 `net/ipv4/tcp_input.c:3305`，RACK 在 `net/ipv4/tcp_input.c:3309`）都从这个函数进去，在这里返回，两个都不会被调用。乱序等待定时器只由 `tcp_rack_mark_lost` 挂，它不会被调用，定时器也就没有人挂。没有包被标丢，`lost_out` 保持 0，`tcp_time_to_recover` 为假，连接停在 Open 或 Disorder，不进恢复状态，`tcp_xmit_recovery` 也就没有东西可重发。重发定时器还在："重设重发定时器"的标志只有 RACK 挂了乱序等待定时器时才去掉（`net/ipv4/tcp_input.c:3310`），所以丢了的包最后只能等定时器到点。

为什么放行 Loss 状态：超时之后的恢复（`tcp_process_loss`）和判丢包的总入口在同一个状态分支里（`net/ipv4/tcp_input.c:3400`），整个函数都拦掉会把超时之后的恢复一起弄坏。放行的代价是：Loss 状态里 RACK 仍然会工作。没见过乱序的连接在 Loss 状态下乱序窗口取 0（`net/ipv4/tcp_recovery.c:13`），所以只要后发的包被确认了，早发的、已经等够时间的包就会被标丢，不用每个洞各等一次超时。这是读源码推出来的，下面的数里有旁证，没有逐个洞验证。

同一件事别处有没有把关：把包标成丢了的地方还有路径 MTU 变小时的简单重发（`net/ipv4/tcp_input.c:3157`）、Fast Open 的 SYN 里的数据没被确认（`net/ipv4/tcp_input.c:6828`）、超时（`net/ipv4/tcp_input.c:2546`）。前两处和"从确认里看丢包"无关，没有改；超时本来就是要保留的那一条路。超时前的试探不标任何包，只是多发一个，不在补丁里，实验里用 `tcp_early_retrans` 这个可调项关掉它做对照。

补丁在 §4 的一览里占一行。补丁里"只在不是初始网络命名空间的连接上生效"这一句，是因为实验用另建的网络命名空间当 client、router、server 三台机器（网络命名空间：一台机器里互相隔开的几套网络，各有各的网卡、路由和连接表），虚拟机自己的 ssh 连接在初始命名空间里，不能被这个改动弄坏。补丁不会让内核出错：它只是提前返回，没有新的指针和锁，`lost_out` 只会变少不会变多。有一件事补丁没有挡住：对方用选择确认说收到的包，仍然会减少在途包数（`include/net/tcp.h:1453` 的 `tcp_packets_in_flight` 等于发出去未确认的包数减去 `sacked_out` 和 `lost_out`，再加 `retrans_out`），所以洞没补上时，发送方还会继续发新数据，直到对方窗口或发送缓冲区装满。

### §11.4 两种内核各跑一遍

搭法：三个命名空间 client、router、server，两段虚拟网线，router 的两个出口各加 10 毫秒延迟，来回约 20 毫秒。连接建好以后，router 往 server 一侧的出口再加 1% 随机丢包（netem，固定随机种子 7），只丢 client 到 server 的数据，确认不丢。client 的网卡设成每个包只带一个 MSS，这样 netem 丢一个包就是丢一个包的数据；日志里读回来是 `gso_max_segs 1`。client 向 server 传 20971520 字节，server 读到对方关闭后回一个字节，client 收到才算传完。每个内核跑两遍，每遍里有两种情况：er3 是 `tcp_early_retrans` 取默认的 3，超时前试探开着；er0 是取 0，关掉。

步骤：

1. 搭好三个命名空间，设好 `tcp_early_retrans`，起 server。
2. 起 client，连上以后它等脚本放行；脚本给 router 出口加 1% 丢包，读回 `tc qdisc show` 里有 `loss 1%`，再放行。
3. client 传完 20 MiB，脚本读 client 一侧 `/proc/net/netstat` 里的重发计数，读 router 的 `tc -s qdisc` 里丢了多少包，传的过程中每 2 秒记一次 `ss -tin`。
4. 没改的内核（7.0.0-lab00）和改过的内核（7.0.0-lab07）各跑两遍，两遍的结果在表里用 / 隔开，第 1 遍在前。

![§11 实验：丢包以后两种内核怎么补](pics/05-07-fastrexmit-exp.svg)

图上下两栏对着画同一套搭法：上栏没改的内核，丢了的包大多在确认里被发现、当场补上；下栏改过的内核，确认不再标丢，丢了的包要等重发定时器。er3 和 er0 只差一个开关，也画在这张图里。

结果（四组里数相同的只写一个）：

| 量 | 没改的 7.0.0-lab00 | 改过的 7.0.0-lab07 |
|---|---|---|
| 传完 | 四组都传完 | 四组都传完 |
| 用时 er3（秒） | 26.763 / 26.873 | 35.482 / 36.299 |
| 用时 er0（秒） | 26.140 / 26.769 | 36.660 / 36.239 |
| netem 丢的包数 | 123（四组） | 123（四组） |
| 重发的包数 `RetransSegs` | 123（四组） | 123（四组） |
| 第二条路重发的包数 `TCPFastRetrans` | 123 / 123（er0：123 / 123） | 0 / 0（er0：0 / 0） |
| 进入恢复状态的次数 `TCPSackRecovery` | er3 109 / 112；er0 110 / 110 | 0（四组） |
| 重发定时器到点的次数 `TCPTimeouts` | 0（四组） | er3 78 / 79；er0 75 / 76 |
| 超时之后重发的包数 `TCPSlowStartRetrans` | 0（四组） | er3 45 / 44；er0 48 / 47 |
| 超时前试探发出的包数 `TCPLossProbes` | 0（四组） | 0（四组） |
| 第一次超时时处于乱序状态或已有包被选择确认的次数 `TCPSackFailures` | 0（四组） | er3 78 / 79；er0 74 / 76 |
| 超时之后发现是虚惊的次数 `TCPSpuriousRTOs` | 0（四组） | er3 13 / 12；er0 7 / 8 |
| client 收到的包数 `InSegs` | 1745 到 1895（四组） | 2573 到 2636（四组） |
| `ss` 样本里最大的 rto（毫秒） | 224 到 225 | 448 到 450 |
| `ss` 样本里最大的 cwnd（个包） | 17 到 23 | 30 到 44 |

两处说明。`ss` 每 2 秒记一次，所以最大的 rto 和 cwnd 只是样本里的最大，不是全程最大；改过的内核里 cwnd 反而更大，原因没有查清，窗口的事 §12 讲。`TCPSpuriousRTOs` 在日志里和 `TCPLossUndo` 总是同一个数；它的具体机制没有查。

没改的内核第 1 遍 er3 的原始行（来自 base-er3.log：第一行是 client 的传输结果，`elapsed` 是秒，行尾的 # 是脚本加的说明；后面是 client 一侧读到的计数）：

```
{"sent": 20971520, "done": 1, "elapsed": 26.763, "send_elapsed": 26.67}# server 结果：
TCPFastRetrans=123
TCPSlowStartRetrans=0
TCPTimeouts=0
TCPLossProbes=0
TCPSackRecovery=109
RetransSegs=123
```

改过的内核第 1 遍 er3 的同样几行（来自 mod-er3.log）：

```
{"sent": 20971520, "done": 1, "elapsed": 35.482, "send_elapsed": 35.329}# server 结果：
TCPFastRetrans=0
TCPSlowStartRetrans=45
TCPTimeouts=78
TCPLossProbes=0
TCPSackRecovery=0
RetransSegs=123
```

改过的内核传到第 6 秒时，`ss` 的样本（来自 mod-er3-ss.log，`t=6s` 那一段）里有 `rto:448 backoff:1`（等待时间翻了一倍）、`cwnd:1`（窗口缩到 1）、`sacked:49`（对方已经说收到了 49 个包）、`lost:3`（被标成丢了的 3 个包）。它只是一个样本。

和预计对一下。预计一，改过的内核里 `TCPFastRetrans` 和 `TCPSackRecovery` 都是 0，没改的内核里 `TCPTimeouts` 是 0。实际全部对上，四组都一样。预计二，没改的内核用时在 15 到 30 秒之间，实际约 26 到 27 秒，对上。预计三，`TCPFastRetrans` 约等于丢包数，实际 123 对 123。预计四，netem 约丢 130 到 170 个包，实际 123，略少。四组都是 123，两种内核发出的包数几乎一样（14488 到 14491 个），种子固定，丢几个只取决于发了多少个包，所以不能把丢包数当作两种内核的差别；为什么比预计少一点，没有再查。

对不上的第一处：用时。预计改过的内核要 30 到 70 秒，是没改的几倍；实际约 36 秒（35.5 到 36.7），没改的约 26 到 27 秒，多约三分之一，不是几倍。超时次数 75 到 79，落在预计的 60 到 145 里。每次超时至少等一个重发超时，本实验里是 224 毫秒左右（用没改的内核 `ss` 样本里的 `rto:224` 代替，改过的内核里没有单独看没翻倍时的值；对得上 200 毫秒的下限（`include/net/tcp.h:164`）加约 24 毫秒的平滑往返时间；这是算出来的，没有拆开量）。78 次乘 0.22 秒约 17 秒，比实际多出的十秒左右大，所以不是每次超时都白等一整个超时。有一些旁证：超时之后还有 44 到 48 个包是靠确认补的（`TCPSlowStartRetrans`），而且 `RetransSegs` 的 123 正好等于超时次数加这个数，四组都是（78 加 45，79 加 44，75 加 48，76 加 47）；改过的内核收到的确认也多约 800 个（`InSegs`）。发送方在洞没补上时还会继续发新数据（§11.3），等定时器的时间和后面数据的传输有一部分重叠。这些是旁证，每次超时具体白等了多久没有量，没有逐个洞验证。

对不上的第二处：`TCPLossProbes`。预计改过的内核在 er3 里不为 0，实际是 0。另外在改过的内核上挂了一遍探针，同时跑同样的实验（探针只开了前 60 秒，覆盖 er3 的全程和 er0 的前一段；输出在 mod-tlp-probe.txt 里，计数名以 `@` 开头）：`@sched` 是 `tcp_schedule_loss_probe`（挂试探定时器的函数）被调用 2749 次，`@ret[1]` 是其中返回"挂上了"的 1383 次，`@ret[0]` 是没挂的 1366 次；没挂的里面包含 er0 那一段（`tcp_early_retrans` 取 0 时它一开头就返回，见 `net/ipv4/tcp_output.c:3118`）。输出里没有 `tcp_send_loss_probe` 的计数行，没被调用的计数 bpftrace 不打印，按 0 次算，和 `TCPLossProbes` 为 0 一致。也就是说试探定时器多次挂上，但一次都没有到点发包。调用次数远多于发包次数，推测是后面到的确认每次都把它重新安排掉了，这一点没有逐次验证。没改的内核里 `TCPLossProbes` 也是 0，原因没有单独探过。因此 er3 和 er0 在用时上没有可测的差别：改过的 35.5 / 36.3 对 36.7 / 36.2，差别小于两遍之间的波动。预计里"er3 多等约 42 毫秒"这一条没有证据。

还有两个预计里没有的数。改过的内核里 `TCPSackFailures` 约等于 `TCPTimeouts`（计数的条件在 `net/ipv4/tcp_timer.c:619` 一带：第一次超时，连接不在恢复和超时状态，而且处于 Disorder 状态或已有包被选择确认），和补丁的行为吻合；`TCPSpuriousRTOs` 有 7 到 13 次，原因没有查清。

这次实验没有测到的：发包的都是正常程序和正常的连接（§2.5 的第 6 条），丢包只有 netem 的随机丢包一种，没有自己造包、改包。所以真正的乱序（四组 `TCPSACKReorder` 都是 0）、只丢窗口尾部的包、不带选择确认的连接（`tcp_sack` 是默认的 1，NewReno 那条路没有走到）、别的丢包率和往返时间，都没有测过。这一套数是 1% 丢包、来回约 20 毫秒、传 20 MiB 下的结果。

### §11.5 不这样做，还能怎么做

| 做法 | 代价，或者违反哪条硬条件 | 谁这么做过 |
|---|---|---|
| 只留定时器，不从确认里看丢包（这次实验做的） | 靠定时器判断丢包，要对任何延迟都不误判，就得等得保守（C3·延迟不可预知），又没有别的信息可用（C1·发包带上指纹），于是丢一个包就白等一个超时。量到的：超时 75 到 79 次，用时约 36 秒，没改的约 26 到 27 秒；超时时窗口缩到在途包数加 1（样本里见到 cwnd:1） | Linux 0.98（1992 年）只有定时器（第四篇 §11.1） |
| 只留数重复确认的个数，不做按时间判断 | 对应 7.0 里给不带选择确认的连接用的 NewReno（`net/ipv4/tcp_recovery.c:142`）：丢的是窗口尾部的包，或者一个窗口里丢了好几个，后面没有足够的重复确认，仍然只能等定时器。这次实验没有跑这一项，没有量到数 | Linux 1.3.87（1996 年）起对方连着确认同一个序号就重发（第四篇 §11.3） |
| 保留按时间判断，去掉"三个重复确认"这个特例 | 7.0 已经有开关 `net.ipv4.tcp_recovery` 的 `TCP_RACK_NO_DUPTHRESH` 位（`include/net/tcp.h:293`）：没见过乱序时，要多等最小往返时间的四分之一才判丢，换来对乱序更稳。这次实验没有跑这一项，没有量到数 | 没有核对过出处 |

7.0 选的是两条路都留：处理确认时按发送时间判断，加上"三个重复确认"的特例，不带选择确认的连接走 NewReno；定时器作为最后一道兜底，超时前再加一次试探。付出的代价是判丢包的代码里有好几种办法要一起维护，并且按个数和按时间判断都可能判错：把只是晚到的包当成丢了，重发一次，多占一点路。这次实验里没有乱序，没有量到判错的代价（没改的内核四组里 `TCPDSACKUndo` 和 `TCPLossUndo` 都是 0）。

### §11.6 和硬条件对一下

| 硬条件 | 在这个零件上的意思 | 源码里对付它的是哪一处 |
|---|---|---|
| C1·发包带上指纹 | 丢了没人通知，发送方只能从确认和时间里自己判断 | 判丢包的总入口 `tcp_identify_packet_loss`（`net/ipv4/tcp_input.c:3297`）；包身上的"丢了"标记 `TCPCB_LOST`（`include/net/tcp.h:1044`） |
| C2·到的次序不保证 | 确认里缺一段，可能是丢了，也可能是还没到 | 乱序窗口 `tcp_rack_reo_wnd` 和门槛 `reordering`（`net/ipv4/tcp_recovery.c:5`、`net/ipv4/tcp_ipv4.c:3526`） |
| C3·延迟不可预知 | 定时器要对任何延迟都不误判，只能等得久，所以需要不靠等的第二条路 | 重发定时器的下限 `TCP_RTO_MIN`（`include/net/tcp.h:164`）；按往返时间比较的 `tcp_rack_skb_timeout`（`net/ipv4/tcp_recovery.c:32`） |
| C5·路上容量没人报 | 两条路对窗口的伤害不同：超时时窗口缩到在途包数加 1，进恢复状态时按拥塞算法的做法缩（§12 讲） | `tcp_enter_loss` 里的窗口设置（`net/ipv4/tcp_input.c:2573`） |

这一节可以带走的做法：判断"丢了"用两种互相补的信息，一种数个数，一种看时间，再留一个只靠时间的兜底。它出现在这一节的 RACK 里：乱序窗口取 0 就是数个数那一把，取最小往返时间的四分之一就是看时间那一把，重发定时器是兜底。换个系统，凡是丢了没人通知、又怕误判的地方，都可以这样叠着用。

问题：不管是标丢以后的恢复，还是超时之后的恢复，发送窗口都要缩，缩多少、之后怎么再长回来，由谁来定？这是 §12 拥塞窗口 的事。

## §12 拥塞窗口

先说结论：拥塞窗口是连接记录里一个由发送方自己调的数，发新数据之前先拿在途包数和它比，在途不到这个数才让发。这次改掉的是这一比：在另建的命名空间里，发新数据不再看它（重发还看）。10 Mbit、来回约 40 毫秒的窄路上传 20 MB（发送缓冲区放到 4 MiB 的那一组）：没改的内核用 16.8 秒、窄路丢 15 到 16 个包；改过的内核约 46 秒、丢约 9300 个、重发定时器超时约 50 次。对上的是 C5·路上容量没人报。

### §12.1 它在源码里是什么

因为 C5·路上容量没人报：路是很多连接共用的，能过多少没有任何一方通知，超了只会丢包。发送方要解决的是一次最多放多少个没确认的包在路上，所以连接记录里有一个数，每次发新数据之前先和在途包数比一比，这个数就是拥塞窗口（`snd_cwnd`）。它的单位是包，连接一开始是 10 个（`net/ipv4/tcp.c:457`，常量在 `include/net/tcp.h:271`；第四篇 §12.3 讲了 10 这个数的来历）。窗口怎么涨怎么减，第三篇 §11 用实测的曲线看过：起步时每个确认涨一截，丢包后砍到七成，再慢慢长回去。这一节只看发送路径怎么用这个数。

| 结构体 | 字段 | 文件和行号 | 是什么 |
|---|---|---|---|
| `struct tcp_sock` | `snd_cwnd` | `include/linux/tcp.h:225` | 拥塞窗口，单位是包；读用 `tcp_snd_cwnd`（`include/net/tcp.h:1460`） |
| `struct tcp_sock` | `snd_ssthresh` | `include/linux/tcp.h:249` | 窗口小于它时处在起步阶段，每个确认涨一截（`tcp_in_slow_start`，`include/net/tcp.h:1471`） |
| `struct tcp_sock` | `snd_wnd` | `include/linux/tcp.h:223` | 对方窗口：对方最近一次通告的、还能收多少字节 |
| `struct tcp_sock` | `packets_out` | `include/linux/tcp.h:308` | 发出去、还没被确认的包数 |
| `struct tcp_sock` | `sacked_out`、`lost_out`、`retrans_out` | `include/linux/tcp.h:228`、`include/linux/tcp.h:227`、`include/linux/tcp.h:245` | 对方说"这个我收到了"但前面还有缺口的包数；被判成丢了的包数；正在重发的包数 |
| `struct tcp_sock` | `is_cwnd_limited`、`max_packets_out` | `include/linux/tcp.h:235`、`include/linux/tcp.h:340` | 最近一个窗口里是不是被拥塞窗口卡住过；涨窗口的算法只在被卡住时才涨 |
| `struct inet_connection_sock` | `icsk_ca_ops`、`icsk_ca_state` | `include/net/inet_connection_sock.h:98`、`include/net/inet_connection_sock.h:103` | 当前用的算法（这台机器上是 cubic）的一组函数；当前状态（正常、恢复、超时之后等） |
| 函数 | `tcp_packets_in_flight` | `include/net/tcp.h:1453` | 在途包数：发出未确认的，减去"对方已收到的加判成丢了的"（`tcp_left_out`，`include/net/tcp.h:1434`），再加正在重发的 |

源码 `include/linux/tcp.h:223-228`：

```c
	u32	snd_wnd;	/* The window we expect to receive	*/
	u32	mss_cache;	/* Cached effective mss, not including SACKS */
	u32	snd_cwnd;	/* Sending congestion window		*/
	u32	prr_out;	/* Total number of pkts sent during Recovery. */
	u32	lost_out;	/* Lost packets			*/
	u32	sacked_out;	/* SACK'd packets			*/
```

源码 `include/net/tcp.h:1453-1456`：

```c
static inline unsigned int tcp_packets_in_flight(const struct tcp_sock *tp)
{
	return tp->packets_out - tcp_left_out(tp) + tp->retrans_out;
}
```

上面两段摘录，前一段是对方窗口和拥塞窗口在同一个结构体里相隔一行，后一段是在途包数的算法，只有一行。被判成丢了的包不算在途，因为发送方认为它们已经不在路上了；正在重发的包要算回来，因为它们又在路上了。这一点后面解释日志时要用。

![§12 源码里的这条路](pics/05-08-cwnd-path.svg)

图的上半是新数据从程序走到线上，每个包出门前要过的几道检查；下半是确认回来以后窗口怎么变，以及重发那条路。红色标出的是这次改的判断。

### §12.2 顺着一条路读下来

先给调用链。程序 send 以后，数据先放进发送队列，再由 `tcp_push` 往下推；确认回来时，也是在处理确认的函数里被推一次：

```
tcp_sendmsg_locked              net/ipv4/tcp.c:1130
  tcp_push                      net/ipv4/tcp.c:751
    __tcp_push_pending_frames   net/ipv4/tcp_output.c:3237
      tcp_write_xmit            net/ipv4/tcp_output.c:2966
        tcp_cwnd_test           net/ipv4/tcp_output.c:2303 （被改的判断在调用它的 3011 行）
        tcp_tso_should_defer    net/ipv4/tcp_output.c:2431 （补丁的第二处）

tcp_ack                         net/ipv4/tcp_input.c:4246
  tcp_cong_control              net/ipv4/tcp_input.c:3858 （窗口在这里变）
  tcp_xmit_recovery             net/ipv4/tcp_input.c:4165
    tcp_xmit_retransmit_queue   net/ipv4/tcp_output.c:3727 （重发，自己也比一次窗口）
```

第一站，`tcp_write_xmit` 每次从发送队列头上取一个包（一个包的容器里可能装着好几个满包的数据），发之前先问拥塞窗口：

源码 `net/ipv4/tcp_output.c:3011-3022`：

```c
		cwnd_quota = tcp_cwnd_test(tp);
		if (!cwnd_quota) {
			if (push_one == 2)
				/* Force out a loss probe pkt. */
				cwnd_quota = 1;
			else
				break;
		}
		cwnd_quota = min(cwnd_quota, max_segs);
		missing_bytes = cwnd_quota * mss_now - skb->len;
		if (missing_bytes > 0)
			tcp_grow_skb(sk, skb, missing_bytes);
```

`tcp_cwnd_test` 返回"还能发几个满包"，是 0 就停（`push_one == 2` 是超时之前的试探，要强制发一个，§11 讲）。余下的数不超过一个大包最多能带的满包数 `max_segs`（§16 讲），配额不够一整个容器时，把后面的数据并进来凑满。这一问放在对方窗口那一问之前（`net/ipv4/tcp_output.c:3026`），两道各管各的，谁先不过谁拦。§3 那次 echo 里只发了一个小包，额度是 10 个，这一道直接通过（§3.4 步骤 10）。

第二站，拥塞窗口那一问本身：

源码 `net/ipv4/tcp_output.c:2303-2317`：

```c
static u32 tcp_cwnd_test(const struct tcp_sock *tp)
{
	u32 in_flight, cwnd, halfcwnd;

	in_flight = tcp_packets_in_flight(tp);
	cwnd = tcp_snd_cwnd(tp);
	if (in_flight >= cwnd)
		return 0;

	/* For better scheduling, ensure we have at least
	 * 2 GSO packets in flight.
	 */
	halfcwnd = max(cwnd >> 1, 1U);
	return min(halfcwnd, cwnd - in_flight);
}
```

在途包数已经不小于窗口就返回 0，不让发；否则返回"窗口的一半"和"窗口还剩多少"里小的那个。注释说这样是为了让路上至少有两个大包，调度好看一点。这个函数是文件内部用的，只有一个调用点，就是上面的 3011 行。

第三站，窗口怎么变。这不在这次改动里，但决定改完以后窗口是什么样。确认回来时，`tcp_cong_control` 先看状态：

源码 `net/ipv4/tcp_input.c:3868-3876`：

```c
	if (tcp_in_cwnd_reduction(sk)) {
		/* Reduce cwnd if state mandates */
		tcp_cwnd_reduction(sk, acked_sacked, rs->losses, flag);
	} else if (tcp_may_raise_cwnd(sk, flag)) {
		/* Advance cwnd if state allows */
		tcp_cong_avoid(sk, ack, acked_sacked);
	}
	tcp_update_pacing_rate(sk);
}
```

在收缩状态（丢包恢复、通知过拥塞）里，按比例往下减；否则调算法的"涨"。cubic 的涨法一开头就问窗口有没有被卡住过，没有就不涨（`net/ipv4/tcp_cubic.c:329`）；"被卡住"是发送路径每次发完记下的：发出了包，或者在途数已经到了窗口（`net/ipv4/tcp_output.c:3085`）。这样就接上了 C5·路上容量没人报：窗口涨不涨，取决于发送方有没有真的把它用满，用不满说明瓶颈在别处，不该涨。

第四站，重发是另一个函数，它自己也比一次窗口：

源码 `net/ipv4/tcp_output.c:3753-3755`：

```c
		segs = tcp_snd_cwnd(tp) - tcp_packets_in_flight(tp);
		if (segs <= 0)
			break;
```

窗口减去在途包数，不到 1 就停。因为正在重发的包算在途（见 §12.1 的算法），一边重发一边在途数就涨，涨到窗口为止。这一道这次没有改。

### §12.3 改的那一处

改的是新数据发之前的那一问：在不是初始网络命名空间的连接上，额度直接等于一个大包最多能带的满包数，等于不看窗口。

```diff
--- a/net/ipv4/tcp_output.c
+++ b/net/ipv4/tcp_output.c
@@ -2440,6 +2440,10 @@
 	struct sk_buff *head;
 	int win_divisor;
 	s64 delta;
+
+	/* tcp-lab 08: 不看拥塞窗口以后在途包数可以超过 cwnd，下面的 BUG_ON 会触发，所以这里直接发、不推迟 */
+	if (!net_eq(sock_net(sk), &init_net))
+		goto send_now;
 
 	if (icsk->icsk_ca_state >= TCP_CA_Recovery)
 		goto send_now;
@@ -3008,7 +3012,9 @@
 		if (tcp_pacing_check(sk))
 			break;
 
-		cwnd_quota = tcp_cwnd_test(tp);
+		/* tcp-lab 08: 不看拥塞窗口，配额直接等于一个大包最多能带的段数 */
+		cwnd_quota = !net_eq(sock_net(sk), &init_net) ?
+			     max_segs : tcp_cwnd_test(tp);
 		if (!cwnd_quota) {
 			if (push_one == 2)
 				/* Force out a loss probe pkt. */
```

为什么改这一处就够。`tcp_cwnd_test` 是 `tcp_output.c` 里的静态函数，只有 3011 一个调用点（上一节）。额度换成 `max_segs` 以后，3019 行的取小不变，后面只剩对方窗口、小包合并、小队列这几道检查。补丁里 `!net_eq(sock_net(sk), &init_net)` 这一句是只让另建的命名空间生效：实验在三个命名空间里跑，虚拟机自己的 ssh 连接在初始命名空间里，不受影响。

同一件事别处还有没有把关的：

- 重发路径 `tcp_xmit_retransmit_queue`（`net/ipv4/tcp_output.c:3753`）和 `tcp_tsq_write` 里调重发之前的比较（`net/ipv4/tcp_output.c:1266`）都还看窗口，这次留着不改，所以改过的内核里重发仍然受窗口限制。
- 发送缓冲区自动放大的判断里，在途数不小于窗口就不放大（`net/ipv4/tcp_input.c:6088`）；`tcp_mtu_probe` 里也有一处比较（`net/ipv4/tcp_output.c:2718`）。去掉窗口以后在途数几乎总是不小于窗口，前一处会让发送缓冲区不再放大，它对在途量有多大影响，这次没有单独量；实验没有打开 MTU 探测，后一处有没有被走到，没有验证。

补丁的第二处为什么非加不可。`tcp_tso_should_defer` 是大包要不要再等一等的判断，里面有一句断言（`net/ipv4/tcp_output.c:2459`）：

源码 `net/ipv4/tcp_output.c:2444-2459`：

```c
	if (icsk->icsk_ca_state >= TCP_CA_Recovery)
		goto send_now;

	/* Avoid bursty behavior by allowing defer
	 * only if the last write was recent (1 ms).
	 * Note that tp->tcp_wstamp_ns can be in the future if we have
	 * packets waiting in a qdisc or device for EDT delivery.
	 */
	delta = tp->tcp_clock_cache - tp->tcp_wstamp_ns - NSEC_PER_MSEC;
	if (delta > 0)
		goto send_now;

	in_flight = tcp_packets_in_flight(tp);

	BUG_ON(tcp_skb_pcount(skb) <= 1);
	BUG_ON(tcp_snd_cwnd(tp) <= in_flight);
```

最后一条断言说"窗口一定大于在途数"，因为走到这里之前，3011 行已经保证了这一点。第一处补丁把这个保证拿掉以后，在途数可以超过窗口，走到这一行内核就会当场崩。`goto send_now` 加在函数开头，是让改过的连接直接放行、走不到这句断言。这一点在 §4 里列过。

走到断言之前还有两处放行：状态已经在恢复以后的直接放行（上面摘录的开头），距上次写超过 1 毫秒的也直接放行。所以没有第二处补丁时，只有"状态正常、距上次写不到 1 毫秒、一个容器里有多个满包、在途数不小于窗口"同时成立才会崩。没有做"只加第一处"的内核做对照，没有量到它会不会崩、多久崩，上面是从源码推的。第二处的副作用是大包凑不满也不再等，发出的大包会碎一些，这不影响下面量的丢包、重发、超时和速度。

### §12.4 两种内核各跑一遍

搭法：三个命名空间 client、router、server，两段虚拟网线。router 往 client 的出口只加 20 毫秒延迟；往 server 的出口先加 20 毫秒延迟，再接一层限速 10 Mbit、突发 6000 字节、队列上限 75000 字节的 tbf（队列满了就丢）。ss 里量到的最小往返时间是 40.283 毫秒（base-B1.ss），和两个 20 毫秒对得上。算例（预计，没有量）：10 Mbit 是每秒 1250000 字节，往返 40 毫秒，路上能装约 50000 字节，加上队列 75000 字节，在途超过约 125000 字节，也就是约 86 个包，就开始丢。传 20 MB 在这条路上理想用时 16 秒。发包的是正常的程序（Python 的 socket 一次 send 256 KiB）和正常的连接，没有造包、改包。

四组：A1 一条连接传 20 MB，可调项用默认值；A4 四条连接同时各传 8 MB，默认值；B1 一条连接传 20 MB，client 的发送缓冲区固定 4 MiB，server 的接收缓冲区起始 4 MiB、上限 16 MiB，目的是把另外两个会限制在途数据的东西（发送缓冲区和对方窗口）放大；B2 同 B1，发送缓冲区固定 16 MiB，server 接收缓冲区上限 32 MiB，目的是看在途量会不会随发送缓冲区变大。

步骤：

1. 搭好三个命名空间和窄路，按这一组的设置改可调项，在 server 起接收程序。
2. 在 client 一侧每 0.5 秒记一次 `ss -tin` 和 `ss -tm`。
3. client 传完，或者程序等到 100 秒放弃，记成没传完。
4. 读 client 的 `nstat` 计数和窄路上 tbf 的统计。
5. 每个内核把整套（四组）跑两遍；第 1 遍有 `ss` 采样原文，第 2 遍只保留了汇总。

![§12 实验：窄路上，不看窗口的发送方](pics/05-08-cwnd-exp.svg)

图上两栏对着画同一条路：没改的内核里在途数始终贴着窗口，窄路上几乎不丢；改过的内核里在途数远大于窗口，窄路队列被灌满，丢包、超时一大堆。

结果（没改的是 7.0.0-lab00，改过的是 7.0.0-lab08；每格写第 1 遍 / 第 2 遍，只有一个数的两遍相同）：

| 量 | 没改的 7.0.0-lab00 | 改过的 7.0.0-lab08 |
|---|---|---|
| A1 用时（秒，20 MB） | 16.857 / 16.819 | 58.801（传完）/ 100.337（没传完，done=0） |
| A1 窄路丢包数 | 18 / 13 | 10034 / 1879（第 2 遍没传完） |
| A1 超时次数 | 0 / 0 | 72 / 3 |
| A4 用时（秒，4×8 MB） | 27.016 / 27.146 | 50.061 / 45.386 |
| A4 窄路丢包数 | 136 / 120 | 9678 / 9574 |
| B1 用时（秒） | 16.821 / 16.826 | 46.188 / 46.035 |
| B1 窄路丢包数 | 15 / 16 | 9280 / 9319 |
| B1 超时次数 | 0 / 0 | 51 / 50 |
| B2 用时（秒） | 16.816 / 16.815 | 28.290 / 27.586 |
| B2 窄路丢包数 | 15 / 15 | 7001 / 7253 |
| 第 1 遍采样里 `unacked` 大于 `cwnd` 的次数（A1、A4、B1、B2） | 1/32、18/203、2/32、1/32 | 113/113、276/277、89/89、54/54 |
| 第 1 遍采样里 `unacked` 的最大值（包；A1、A4、B1、B2） | 113、37、107、113 | 445、472、2067、7133 |

`unacked` 是 `ss` 里的发出未确认包数，它含对方已收到和被判成丢了的包，所以没改的内核上偶尔也会略大于 `cwnd`（最多 113 对 81）；改过的内核上差得远（B1 最大 2067，同一遍 cwnd 最大 192）。A1 在改过的内核上两遍差得很大，只能说"一分钟到超过 100 秒"，不能写成一个数；第 2 遍没传完，它的丢包数和第 1 遍不能放在一起比。表里和时间有关的数是两台实验机有时同时在跑的情况下量的，只看量级和范围。

窄路丢包数取 tbf 那一行的 dropped；它上面 netem 那一行的 dropped 是 tbf 的丢包被计到了上层，不是 netem 自己丢的。改过的内核 B1 的原始行来自 mod-B1.log（重发 10055 段，其中 `TcpExtTCPSlowStartRetrans` 是超时以后重发的段数，`TcpExtTCPFastRetrans` 是从确认里看出丢包的快速重发）：

```
TcpRetransSegs                  10055              0.0
TcpExtTCPLostRetransmit         23                 0.0
TcpExtTCPFastRetrans            734                0.0
TcpExtTCPSlowStartRetrans       9270               0.0
TcpExtTCPTimeouts               51                 0.0
qdisc tbf 10: parent 1:1 rate 10Mbit burst 6000b lat 55.2ms 
 Sent 20912946 bytes 13831 pkt (dropped 9280, overlimits 44369 requeues 0) 
```

没改的内核同一处是重发 30 段、超时 0 次、窄路丢 15 个（base-B1.log）。再各取一行 `ss` 采样，看窗口和在途数的关系。没改的内核来自 base-B1.ss 第 10 行，窗口 80，在途 80：

```
t=68.51 	 cubic wscale:9,9 rto:297 rtt:96.83/0.583 mss:1448 pmtu:1500 rcvmss:536 advmss:1448 cwnd:80 ssthresh:57 bytes_sent:6125040 bytes_retrans:31856 bytes_acked:5977345 segs_out:4232 segs_in:1939 data_segs_out:4230 send 9570588bps lastsnd:1 lastrcv:5090 lastack:1 pacing_rate 11484624bps delivery_rate 9600128bps delivered:4129 busy:5089ms unacked:80 retrans:0/22 rcv_space:14480 rcv_ssthresh:64088 notsent:2819712 minrtt:40.283 snd_wnd:3194880 rcv_wnd:64512
```

改过的内核，来自 mod-B1.ss 第 4 行，窗口 2，发出未确认 1661，其中 284 个对方已收到、1377 个被判成丢了，正在重发 2 个：

```
t=125.67 	 cubic wscale:9,9 rto:287 rtt:86.734/10.538 mss:1448 pmtu:1500 rcvmss:536 advmss:1448 cwnd:2 ssthresh:38 bytes_sent:4289103 bytes_retrans:881832 bytes_acked:1002392 segs_out:2965 segs_in:887 data_segs_out:2963 send 267116bps lastsnd:26 lastrcv:2014 lastack:26 pacing_rate 443676368bps delivery_rate 34928bps delivered:978 busy:2013ms rwnd_limited:314ms(15.6%) unacked:1661 retrans:2/609 lost:1377 sacked:284 rcv_space:14480 rcv_ssthresh:64088 notsent:601 minrtt:40 snd_wnd:2848768 rcv_wnd:64512 rehash:2
```

这一行里 1661 减 284 减 1377 等于 0，所以按 §12.1 的算法在途包数就是正在重发的 2 个，正好等于窗口。`mod-A1.ss` 的 113 行里有 67 行 `retrans:` 的第一个数等于 `cwnd`，另外 36 行是 0；同一批行里 `lost` 在 157 到 336 之间。这说明重发被窗口卡着：丢了几百个包，一次只让重发窗口那么多个。日志是每 0.5 秒一次的采样，只能看到这一点，没法说具体哪个包被卡了多久。

改过的内核上，在途量被什么卡住，按组分开说：

- A1：看起来是发送缓冲区。`mod-A1.mem` 里 `tb`（发送缓冲区上限）是 635904，`w`（已排队字节数）最大 709040，多数采样在 50 万到 67 万字节之间；`mod-A1.ss` 里 `unacked` 大部分在 420 到 430 个上下，最大 445，同一时刻 `snd_wnd`（对方窗口）在 871424 到 951296 字节，没到顶。但 635904 字节折成包约 440 个，远大于窄路开始丢包的约 86 个，所以它拦不住超发。`tb` 为什么是 635904（没改的内核上是 456192，见 base-A1.mem），没有查清。
- B1：`unacked` 大部分采样在 1900 到 2060 个包（约 3 MB），`w` 多数在 `tb`（4194304）的 0.67 到 0.73 倍，`snd_wnd` 在 2136064 到 7122944 之间，没到顶。读源码，叫醒等着写的程序之前要先判断写空间够不够（`net/core/stream.c:39`），判断的函数要求 `tb` 减 `w` 不小于 `w` 的一半（`include/net/sock.h:1424`，一半在 `include/net/sock.h:1105`），也就是 `w` 不超过 `tb` 的三分之二上下，和观察到的比例大致相符。这是从源码推的，没有用探针证实。
- B2：发送缓冲区放大 4 倍，`unacked` 在平稳段约 6500 到 6900，最大 7133，是 B1 的 3 倍多；`snd_wnd` 最大 25410560；`w` 最大 12641449，`tb` 是 16777216。在途量随发送缓冲区变大，说明 B1 里确实是发送缓冲区在管。B2 的丢包（约 7000 到 7250）比 B1（约 9300）少、用时（约 28 秒）比 B1 短，为什么在途更大反而丢得更少，没有查清。
- 本机的小队列（限制一个连接在网卡队列里最多排多少字节）：`.mem` 里 `t` 每次采样都是 0，说明包交给虚拟网卡以后马上就放掉了，它不是限制。

和预计对一下。预计一：没改的内核上 A1 用时 17 到 20 秒，窄路丢包个位数到几十，A4 用时 27 到 32 秒。实际 A1 16.8 秒、丢 13 到 18 个，A4 27.0 到 27.1 秒、丢 120 到 136 个，没有超时。对上，A1 略快于预计，接近理想的 16 秒；cwnd 最大 81，和算例里约 86 个包的丢包线接近。预计二：改过的内核上新数据不再受窗口限制，重发仍受限制。对上：`unacked` 几乎每行都大于 `cwnd`（上表），重发数等于窗口（上面 `mod-A1.ss` 的 67 行）。预计三：丢包、重发、超时比没改的高很多，速度下降。对上，而且程度比预计大：B1 里窄路丢约 9300 个（没改的 15 到 16 个），重发 10055 段，最后一行采样里 `bytes_retrans` 14558744、`bytes_sent` 34558744，也就是发出去的数据里约 42% 是重发，用时 46 秒对 16.8 秒。另外 nstat 的 `TcpOutSegs` 在改过的内核上不能当发了多少段用：B1 里它是 13820，和没改的 13816 几乎一样，而采样最后一行的 `data_segs_out` 是 23872；源码里这个计数只在包带着新数据、或者不带数据时才加（`net/ipv4/tcp_output.c:1675`），重发的段不算。

预计四：A1 里发送缓冲区和对方窗口先限制住，改过的内核看不出明显差别。这一条没对上：A1 在改过的内核上用了 58.8 秒或者没传完，原因就是上面说的，A1 的发送缓冲区上限约 440 个包，仍然高过窄路能装的量。还有一处预计和实际不一样：按 `tcp_enter_loss` 里"窗口等于在途包数加 1"（`net/ipv4/tcp_input.c:2573`）推，改过的内核超时以后窗口不会掉得很低；实际 `cwnd` 在 1 到 192 之间跳，B1 的采样里有 4 行是 2，A4 有 53 行、A1 有 10 行。从源码看，超时时先把没确认的包都标成丢了（`net/ipv4/tcp_input.c:2561`），再设窗口，这时算出来的在途包数很小，所以窗口回到很小；这是推的，超时那一刻的值日志里没有量。

这一组实验里发包的都是正常的程序和正常的连接，没有造包、改包。有一件事没有测到：不看窗口的发送方对同一条路上别的连接的影响。A4 的四条连接都是改过的内核发的，没有"一条守规矩的连接和一条不守规矩的连接共用窄路"这一组，所以这一节量到的只是不守规矩的一方自己受的罪，没有量它挤掉别人多少。

### §12.5 不这样做，还能怎么做

| 做法 | 代价，或者违反哪条硬条件 | 谁这么做过 |
|---|---|---|
| 把窗口去掉，只看对方窗口（这次实验做的） | 违反 C5·路上容量没人报：对方窗口只反映对方的内存，不反映路。量到的：B1 窄路丢约 9300 个，重发约 10055 段，超时约 50 次，用时约 46 秒（没改的 16.8 秒） | 协议一侧的来历见第四篇 §3.2、§12；哪些实现这样做过，没有核对过出处 |
| 仍然用窗口，但不拿丢包当信号，改看往返时间的变化或测到的带宽（BBR 一类） | 要自己维护带宽和往返时间的估计，窗口之外还要按速率发送；7.0 里算法可以整个接管窗口（`net/ipv4/tcp_input.c:3863`） | 第四篇 §12.3 讲了 2016 年 BBR 的来历；谁在用，没有核对过出处 |
| 让路上的设备告诉发送方（显式拥塞通知），或者网络对每条连接分别排队、分别限速 | 路上每台设备都要支持，C5·路上容量没人报 变成"部分路上有人报"；7.0 里有对应的处理（例如 `net/ipv4/tcp_input.c:2589`） | 没有核对过出处 |

7.0 选的是第一行的反面：保留窗口，默认用丢包当信号（cubic），并且留了可换算法的口子。付出的代价是要靠丢包才知道路满了：没改的内核在 B1 里也丢了 15 到 16 个包，重发 30 到 31 段（见上面的表）。

### §12.6 和硬条件对一下

| 硬条件 | 在这个零件上的意思 | 源码里对付它的是哪一处 |
|---|---|---|
| C5·路上容量没人报 | 发送方自己试出一次最多放多少包在路上，发之前先比一下 | `tcp_write_xmit` 里的 `tcp_cwnd_test`（`net/ipv4/tcp_output.c:3011`）；窗口的涨减在 `tcp_cong_control`（`net/ipv4/tcp_input.c:3858`） |
| C4·对方能收多少只有对方知道 | 对方窗口另有一道检查，和拥塞窗口各管各 | `tcp_snd_wnd_test`（`net/ipv4/tcp_output.c:3026`） |
| C8·一台机器上很多程序 | 窗口是每条连接各存一个，机器上没有统一的额度 | `snd_cwnd` 在每个 `tcp_sock` 里（`include/linux/tcp.h:225`） |

这一节可以带走的做法：容量没人报的时候，在发送端留一个由自己调的在途上限，发之前先比，确认回来才涨，出事就压下去。它出现在这一节的 3011 行那一问和 `tcp_cong_control`。换个系统，凡是往共用的东西发请求、又没人告诉你它能承受多少的地方（远端服务、连接池、磁盘队列），都可以这样做。另一条：一个检查被拿掉时，要把所有"默认它一定通过"的后续断言一起找出来。它出现在补丁的第二处：`tcp_tso_should_defer` 里的断言靠 3011 行保证窗口大于在途数，拿掉前者不改后者，内核就可能当场崩。

问题：窗口放开以后，B1 里在途数停在约 2050 个包，看起来是发送缓冲区在限制，对方窗口没到顶；这两个缓冲区各管什么、各在什么时候让程序等？这是 §13 两个缓冲区的事。

## §13 两个缓冲区

先说结论：每条连接有一个发送缓冲区上限，程序 write 的数据排在发送队列里，每新开一个包的容器，内核先问一句队列占的字节到没到上限，到了就让 write 等。这次改掉的就是这一问：在另建的网络命名空间里不再问。对方一个字节都不读时，没改的内核里 write 只收下 509480 字节就卡住；改过的内核里一直收到脚本自己停的 1610612736 字节，全机 TCP 内存涨到全机上限的约 4.4 倍，没有东西拦它。对上的是 C4·对方能收多少只有对方知道。

### §13.1 它在源码里是什么

程序 write 的数据先拷进内核，排进这条连接的发送队列，对方确认了才释放（C1·发包带上指纹：没确认的数据要留底稿）。对方收得慢或者干脆不收，这个队列会一直变长。因为 C4·对方能收多少只有对方知道，发送方没法预知数据要留多久，要解决的是一条连接不能无限攒，所以每条连接有一个发送缓冲区上限（sk_sndbuf）。又因为 C8·一台机器上很多程序，所有连接加起来也要有个上限，所以全机另有一个 TCP 内存上限（可调项 tcp_mem，三个数，单位是页）。标题里的两个缓冲区是发送和接收各一个，这次只动发送这一头；接收这一头的上限自己变大，第三篇 §12.2 看过，第四篇 §13 讲了两头上限的来历。

| 结构体 | 字段 | 文件和行号 | 是什么 |
|---|---|---|---|
| `struct sock` | `sk_sndbuf` | `include/net/sock.h:521` | 这条连接发送缓冲区的上限，单位字节；`ss -m` 里的 tb |
| `struct sock` | `sk_wmem_queued` | `include/net/sock.h:479` | 发送队列里所有包的容器占的字节数，数据页和容器本身都算；`ss -m` 里的 w |
| `struct sock` | `sk_forward_alloc` | `include/net/sock.h:470` | 这条连接已经向全机借到、还没用掉的额度；`ss -m` 里的 f |
| `struct sock` | `sk_userlocks` | `include/net/sock.h:437` | 其中 SOCK_SNDBUF_LOCK 这一位表示程序用 SO_SNDBUF 把上限定死了，内核不再自动调 |
| `struct sock` | `sk_rcvbuf` | `include/net/sock.h:438` | 接收缓冲区的上限，这次不改；`ss -m` 里的 rb |
| `struct proto` | `memory_allocated` | `include/net/sock.h:1355` | 全机 TCP 已占的内存页数，`/proc/net/sockstat` 里 TCP 一行的 mem |
| `struct proto` | `sysctl_mem` | `include/net/sock.h:1367` | 指向 tcp_mem 的三个数：低线、压力线、上限 |
| `struct proto` | `stream_memory_free` | `include/net/sock.h:1350` | TCP 填的回调，管写进来还没发出去的字节是不是太多 |
| `struct tcp_sock` | `write_seq`、`snd_nxt` | `include/linux/tcp.h:269`、`include/linux/tcp.h:304` | 两数相减是写进来还没发出去的字节数，`ss -i` 里的 notsent |
| `struct tcp_sock` | `notsent_lowat` | `include/linux/tcp.h:211` | TCP_NOTSENT_LOWAT 的值；0 表示用命名空间的可调项，那个的默认值是 UINT_MAX，即不限（`net/ipv4/tcp_ipv4.c:3531`） |
| 命名空间的可调项 | `tcp_wmem[0..2]` | `net/ipv4/tcp.c:5347`、`net/ipv4/tcp.c:5349` | 每条连接发送缓冲区的最小值、自动调整的最大值（`[1]` 是初值，在 5348 行）；实验机上读到 4096、16384、4194304（base-A.log） |

发送队列占的字节数和上限都在连接记录里，前者紧挨着另一个计数：

源码 `include/net/sock.h:479-480`：

```c
	int			sk_wmem_queued;
	refcount_t		sk_wmem_alloc;
```

![§13 源码里的这条路](pics/05-09-sndbuf-path.svg)

图的上半是 write 从程序走到被改的那一问，下半是问过以后的两个去处：没空就睡下（非阻塞的返回 EAGAIN），有空就向全机借额度；红色标出的是这次改的判断。

### §13.2 顺着一条路读下来

先给调用链。write 系统调用先经过 VFS，到 `sock_write_iter`，这一段不在这次读的源码范围内，一句带过；从这里起是网络的部分。问发送缓冲区有没有空的那一句在 `tcp_sendmsg_locked` 里，没空和有空各往下走一条：

```
sock_write_iter                 net/socket.c:1175
  inet_sendmsg                  net/ipv4/af_inet.c:858
    tcp_sendmsg                 net/ipv4/tcp.c:1460
      tcp_sendmsg_locked        net/ipv4/tcp.c:1130
        sk_stream_memory_free   include/net/sock.h:1419   （被改的判断在调用它的那个 if 里）
          tcp_stream_memory_free  net/ipv4/tcp.c:519
        sk_stream_wait_memory   net/core/stream.c:122    （没空：阻塞的 write 睡在这里）
        tcp_stream_alloc_skb    net/ipv4/tcp.c:940       （有空：新开包的容器）
          sk_wmem_schedule      include/net/sock.h:1573
            __sk_mem_schedule   net/core/sock.c:3404
              __sk_mem_raise_allocated  net/core/sock.c:3286
```

第一站，判断本身。每次要新开一个包的容器之前问一句，下面叫第一问：

源码 `net/ipv4/tcp.c:1257-1262`：

```c
		if (copy <= 0 || !tcp_skb_can_collapse_to(skb)) {
			bool first_skb;

new_segment:
			if (!sk_stream_memory_free(sk))
				goto wait_for_space;
```

进这个 if 的条件是发送队列最后一个包已经装满（`copy <= 0`），或者不能再往里并。所以这一问是每个包的容器问一次，不是每个字节问一次，队列占的字节因此可以比上限多出最多一个包，`net/ipv4/tcp_output.c:1837` 的注释写了同一件事。没改的内核里 `ss` 看到队列占 389440 字节、上限 373248，多出 16192 字节，方向和这条注释一致；一个包最多装多少这次没有量。第三篇 §12.1 的实验里，write 睡下就睡在这一问后面的 `sk_stream_wait_memory` 里；§3.4 步骤 9 里 echo 实验的 6 个字节走到这里，有空，通过。

第二站，这一问的内容：

源码 `include/net/sock.h:1409-1422`：

```c
static inline bool __sk_stream_memory_free(const struct sock *sk, int wake)
{
	if (READ_ONCE(sk->sk_wmem_queued) >= READ_ONCE(sk->sk_sndbuf))
		return false;

	return sk->sk_prot->stream_memory_free ?
		INDIRECT_CALL_INET_1(sk->sk_prot->stream_memory_free,
				     tcp_stream_memory_free, sk, wake) : true;
}

static inline bool sk_stream_memory_free(const struct sock *sk)
{
	return __sk_stream_memory_free(sk, 0);
}
```

两个条件，任何一个成立就回答没空。第一个是队列占的字节不小于上限。第二个是 TCP 自己填的回调：

源码 `net/ipv4/tcp.c:519-525`：

```c
bool tcp_stream_memory_free(const struct sock *sk, int wake)
{
	const struct tcp_sock *tp = tcp_sk(sk);
	u32 notsent_bytes = READ_ONCE(tp->write_seq) - READ_ONCE(tp->snd_nxt);

	return (notsent_bytes << wake) < tcp_notsent_lowat(tp);
}
```

它比的是写进来还没发出去的字节和 `tcp_notsent_lowat`。后者默认是 UINT_MAX，即不限（`net/ipv4/tcp_ipv4.c:3531`），所以默认只有第一个条件起作用。补丁把两个条件一起跳过。

第三站，问过以后新开的包要向全机借额度。因为 C8·一台机器上很多程序，所有连接的发送和接收内存共用一份计数，借的时候按页往这份计数上加；连接手上还有预借没用完的额度就不用问全机，不够才问。借的时候把全机已占的页数和 tcp_mem 的三个数比：

源码 `net/core/sock.c:3304-3319`：

```c
	if (!allocated)
		return 1;

	/* Under limit. */
	if (allocated <= sk_prot_mem_limits(sk, 0)) {
		sk_leave_memory_pressure(sk);
		return 1;
	}

	/* Under pressure. */
	if (allocated > sk_prot_mem_limits(sk, 1))
		sk_enter_memory_pressure(sk);

	/* Over hard limit. */
	if (allocated > sk_prot_mem_limits(sk, 2))
		goto suppress_allocation;
```

三档：已占不超过低线，放行并解除压力状态；超过压力线，进入压力状态（nstat 里的 TcpExtTCPMemoryPressures 加 1）；超过上限，直接去 `suppress_allocation`，拒绝。压力线和上限之间还有三条放行的规矩（`net/core/sock.c:3321` 起）：这条连接占的字节还没到 tcp_wmem 的最小值；全机不在压力状态；这条连接占的比平均数少。这三个数是开机时算的：压力线取可用页数的十六分之一，低线是它的四分之三，上限是低线的两倍（`net/ipv4/tcp.c:5161`）。实验机上读到 45567、60758、91134 页（base-A.log），45567 是 60758 除以 4 取整再乘 3，91134 是 45567 的两倍；一页 4096 字节，91134 页约 356 MiB。

第四站，拒绝之前最后一关：

源码 `net/core/sock.c:3366-3381`：

```c
suppress_allocation:

	if (kind == SK_MEM_SEND && sk->sk_type == SOCK_STREAM) {
		sk_stream_moderate_sndbuf(sk);

		/* Fail only if socket is _under_ its sndbuf.
		 * In this case we cannot block, so that we have to fail.
		 */
		if (sk->sk_wmem_queued + size >= sk->sk_sndbuf) {
			/* Force charge with __GFP_NOFAIL */
			if (memcg_enabled && !charged)
				mem_cgroup_sk_charge(sk, amt,
						     gfp_memcg_charge() | __GFP_NOFAIL);
			return 1;
		}
	}
```

这一段只对发送方向的流式连接。先调 `sk_stream_moderate_sndbuf`（`include/net/sock.h:2592`），没被程序定死的连接，上限被压到不超过队列占字节的一半（不低于一个最小值）；然后只有这条连接自己还没到上限（队列占的字节加这次要的，小于上限）才真的拒绝，到了上限就强行放行。这两句是配对的：全机超限时，不是在这里拒绝，而是先把上限压低，让下一次的第一问去挡住它。去掉第一问以后，write 进来的连接队列占的字节都不小于上限，这一关对它们一律放行，全机上限就拦不住它。这是读源码得到的推断，下面第一组实验的结果和它一致。

把这一关用后面实验里的数走两遍（数在 §13.4）。

第一遍，改过的内核、一条连接一直 write 的那一组。停下时这条连接的上限 `tb` 是 46080，队列占的字节 `w` 是 1641655784，全机已占 400794 页，超过了上限 91140 页，所以走到 `suppress_allocation`。先压上限：取 46080 和 `w` 的一半里小的那个，还是 46080，没变。再比：`w` 加这次要的不小于 46080，成立，放行。这条连接每次来借额度都是这个结果，全机这一关一次也拒绝不了它。把全机上限调低到 24576 页再跑，还是一样，量到 401210 页。

第二遍，八条连接各把上限定成 268435456 的那一组。停下时每条连接的 `w` 约 3100 万字节，远小于自己的上限。走到这一关，"`w` 加这次要的不小于上限"不成立，这才真的拒绝，write 写不进去。两种内核都是这样停下的。

两遍放在一起看：同一个全机上限，对还没到自己上限的连接会拒绝，对已经超过自己上限的连接不拒绝。没改的内核里，超过自己上限的连接走不到这一关：它在第一问就睡下了。所以全机上限不是自己把每条连接拦下来，它靠的是每条连接的上限先拦，自己只管压低那个上限、拒绝还没到上限的。

放行以后是谁把它拦下来。不是全机这一关：下一次来借，结果还是放行，因为上限被压低以后，"队列占的字节不小于上限"只会更成立。拦它的是第一站的第一问。同一个比较（队列占的字节和上限比），两处都用，结果相反：在每条连接的那一问里，队列不小于上限，write 睡下；在全机这一关里，队列不小于上限，放行。

算例（照源码算的，实验里没有发生）：拿没改的内核第一组停下时的两个数，上限 373248、队列 389440，假设这时全机超过了上限。来借额度时，上限被压成 373248 和 389440 的一半里小的那个，也就是 194720；389440 不小于 194720，放行。write 最多把最后一个没装满的包填满；要再新开一个包，先过每条连接的那一问：389440 不小于 194720，睡下。之后对方的确认把队列腾出来，要腾到空位不小于队列的一半才叫醒它（`__sk_stream_is_writeable`，`include/net/sock.h:1424`），也就是队列不超过上限的三分之二，约 129813 字节。全机这一关在这里做的事只有一件：把 373248 改成了 194720。

最后，上限本身从哪来，队列又怎么变短。上限不是写死的数：因为 C3·延迟不可预知、C5·路上容量没人报，链路上该留多少没确认的数据事先不知道，要解决的是上限不能写死，所以有了 `tcp_sndbuf_expand`（`net/ipv4/tcp_input.c:605`）：上限取 2 乘拥塞窗口（不到 10 个包就按 10 个）乘每个包占的内存，不超过 tcp_wmem 的最大值（第四篇 §13.3 讲过这是 2000 年 2.4.0-test7pre1 写下的）。没被程序定死的连接，建立时算一次，之后在 `tcp_should_expand_sndbuf`（`net/ipv4/tcp_input.c:6059`）放行时再算：全机不在压力状态、占用低于低线、拥塞窗口还没用满。后面的实验里 tb 都能用这个公式对上：没改的内核 373248，等于 2 乘 81 乘 2304，81 是同一行 `ss` 里的拥塞窗口；改过的内核 46080，等于 2 乘 10 乘 2304，10 是初始窗口。每个包占 2304 字节是从这两个数倒推的，没有单独量。队列变短靠确认：对方确认到了，`tcp_clean_rtx_queue`（`net/ipv4/tcp_input.c:3602`）一个个释放，队列占的字节减掉，额度还给全机；腾出够多以后 `sk_stream_write_space`（`net/core/stream.c:34`）叫醒睡着的 write。

### §13.3 改的那一处

先看补丁，再说为什么改这一处就够。

改的是 `tcp_sendmsg_locked` 里问这一问的那个 if：在不是初始网络命名空间的连接上，不再问。

```diff
--- a/net/ipv4/tcp.c
+++ b/net/ipv4/tcp.c
@@ -1258,7 +1258,8 @@
 			bool first_skb;
 
 new_segment:
-			if (!sk_stream_memory_free(sk))
+			/* tcp-lab 09: 在非初始网络命名空间里，跳过每条连接发送缓冲区上限的检查 */
+			if (net_eq(sock_net(sk), &init_net) && !sk_stream_memory_free(sk))
 				goto wait_for_space;
 
 			if (unlikely(process_backlog >= 16)) {
```

为什么改这一处就够：write 往发送队列加字节只有两种办法，并进最后一个没装满的包（不经过这一问），或者新开一个包（经过这一问）。新开的包被放行以后，数据就一直往队列里加，直到别处拒绝。同一件事别处还有没有把关，一处一处看：

- 睡下的那一段（`net/core/stream.c:122`）只有走到 `wait_for_space` 才进，没改。改过的内核里，只有借额度失败才会走到它。
- `tcp_poll`（`net/ipv4/tcp.c:611`、`net/ipv4/tcp.c:623`）和 `sk_stream_write_space` 判断能不能写，用的是 `__sk_stream_is_writeable`（`include/net/sock.h:1424`），里面还是原来那个判断，没改。从源码推，改过的内核上靠 poll 或 epoll 等可写的程序，队列一超过上限就看不到可写，仍然会停，只有直接 write 的程序不停。实验程序不用 poll，这一条没有测。
- `tcp_fragment`（`net/ipv4/tcp_output.c:1821`）也拿队列占的字节和上限比：队列的一半超过上限加两个大包的容量，而且要拆的不是重传队列的头一个或最后一个，就返回错误、计入 TcpExtTCPWqueueTooBig（`net/ipv4/tcp_output.c:1842`）。从源码推，改过的内核上队列比上限大得多以后，丢包恢复时中间的包拆不开，重传会失败。本实验没有注入丢包，mod-A.log 里这个计数是 0，没有走到这一条，没有量。
- 全机的 tcp_mem：没改，但如第四站所读，对这条路上的连接基本不起作用。

补丁里那句只在不是初始网络命名空间的连接上生效，是因为实验在另建的三个网络命名空间（一台机器里互相隔开的几套网络，各有各的网卡、路由和连接表）里跑，虚拟机自己的 ssh 连接在初始命名空间里，判断原样，不受影响。一个副作用没有避开：第一组实验把全机 TCP 内存涨到了上限的约 4.4 倍，全机超限期间，初始命名空间里的连接要借接收内存也可能借不到，ssh 的包可能被丢、要等重传。这是读源码得到的，没有观察到：每一遍里 ssh 都能连、命令都返回；但每次高占用只持续零点几秒，抓完状态就销毁连接，所以不能说长期高占用也没事。

### §13.4 两种内核各跑一遍

搭法同 §2.4：三个命名空间 client、router、server，两段虚拟网线，这一项不加延迟、不限速，因为问题只在对方不读。server 是一个只 accept 不 read 的 Python 程序，client 也是 Python 程序，用的都是正常的套接字，没有自己造包。实验机 4 核、4 GiB，页 4096 字节。分两组，每组在默认的 tcp_mem 下跑，再在把 tcp_mem 调成 8192、16384、24576 页（32、64、96 MiB）的情况下重跑一轮，目的是让全机上限在 1.5 GiB 之前就能起作用；调低只是参数不同，数放在同一张表里。每种内核每个组合跑两遍，两遍的数用 / 隔开。

第一组，一条连接：client 用阻塞套接字，SO_SNDTIMEO 设 4 秒，每次 write 256 KiB，一直写，直到一次 write 等满 4 秒什么都写不进（stall），或者写够 1536 MiB（cap，1610612736 字节，是脚本自己停的上限，不是内核的上限），或者全机 TCP 内存到 1536 MiB，或者 100 秒到。

1. 搭好三个命名空间，起 server，记下开始前全机 TCP 内存的页数。
2. 起 client，按上面的规则一直写，不读的 server 一个字节也不收。
3. 停下的那一刻，连接还开着，抓 `/proc/net/sockstat`、tcp_mem、`free -m`、两端的 `ss -tnmi` 和 `nstat`。
4. 销毁连接、杀掉进程，2 秒后再记一次页数。

![§13 实验：对方不读，write 收下多少](pics/05-09-sndbuf-exp.svg)

图上两栏对着画同一条路：没改的内核里 write 在上限附近睡下，改过的内核里 write 不停，全机内存页数超过上限；红色标出的是被跳过的那一问。

结果（没改的是 7.0.0-lab00，改过的是 7.0.0-lab09；有两遍的写成 遍1 / 遍2，只留下一遍的注明）：

| 量 | 没改的 7.0.0-lab00 | 改过的 7.0.0-lab09 |
|---|---|---|
| write 一共收下的字节 | 509480 / 509480 | 1610612736 / 1610612736 |
| 停下的原因 | stall：最后一次 write 等满 4 秒，一个字节没写进去 | cap：脚本数到 1536 MiB 自己停 |
| 最后一次卡住的 write 等了 | 4.03 / 4.03 秒 | 没有等过，最长一次 write 0.00 秒 |
| client 的 tb（发送缓冲区上限） | 373248 / 373248 | 46080 / 46080 |
| client 的 w（发送队列占的字节） | 389440 / 389440 | 1641637352 / 1641655784（约 1.53 GiB） |
| 全机 TCP 内存峰值（页） | 174 / 417（小量读数不可信，见下） | 400918 / 400794 |
| 写这些字节用的时间 | 不适用 | 0.27 / 0.08 秒，只说零点几秒以内 |
| TcpExtTCPMemoryPressures（最后一遍） | 0 | 1 |
| tcp_mem 调低后，write 收下的字节 | 509480 / 509480，stall | 1610612736，cap（只留下遍 2） |
| tcp_mem 调低后，全机 TCP 内存峰值（页） | 349 / 0 | 401210（遍 2，约为调低后上限 24576 页的 16 倍） |

没改的内核里 write 只收下 509480 字节，和 server 一侧对得上：server 收到 127208 字节（`bytes_received`），client 队列里还有 382272 字节没发出去，加起来正好是 509480。client 的 `ss` 行里 `rwnd_limited:8104ms(99.4%)`，意思是这条连接 99.4% 的时间被对方的接收窗口限住。

下面是原始行。先是没改的内核（来自 base-A.log，最后一遍，client 停下时）：

```
END reason=stall bytes=509480 elapsed=8.09 last_block=4.03 max_send_call=4.01 mem_before=417 mem_end=417 peak_mem_pages=417 page=4096 per_conn=509480
	 skmem:(r0,rb131072,t0,tb373248,f3776,w389440,o0,bl0,d0) cubic wscale:9,9 rto:211 backoff:5 rtt:10.713/18.535 mss:1448 pmtu:1500 rcvmss:536 advmss:1448 cwnd:81 bytes_sent:128440 bytes_retrans:1232 bytes_acked:127209 segs_out:96 segs_in:12 data_segs_out:89 send 87585550bps lastsnd:8087 lastrcv:8149 lastack:1400 pacing_rate 175167008bps delivery_rate 4049104bps delivered:90 busy:8149ms rwnd_limited:8104ms(99.4%) retrans:0/1 dsack_dups:1 rcv_space:14480 rcv_ssthresh:64088 notsent:382272 minrtt:0.002 rcv_wnd:64512
TcpExtTCPMemoryPressures        0                  0.0
```

再是改过的内核（来自 mod-A.log，最后一遍）：

```
END reason=cap bytes=1610612736 elapsed=0.08 last_block=0.00 max_send_call=0.00 mem_before=373 mem_end=400794 peak_mem_pages=400794 page=4096 per_conn=1610612736
	 skmem:(r0,rb131072,t0,tb46080,f536,w1641655784,o0,bl0,d0) cubic wscale:9,9 rto:412 backoff:1 rtt:5.119/10.149 mss:1448 pmtu:1500 rcvmss:536 advmss:1448 cwnd:1 ssthresh:56 bytes_sent:122688 bytes_retrans:1448 bytes_acked:102809 segs_out:87 segs_in:8 data_segs_out:85 send 2262942bps lastsnd:239 lastrcv:495 lastack:239 pacing_rate 58826432bps delivery_rate 11709080bps delivered:72 busy:495ms rwnd_limited:215ms(43.4%) unacked:13 retrans:1/1 lost:13 rcv_space:14480 rcv_ssthresh:64088 notsent:1610491496 minrtt:0.007 snd_wnd:6144 rcv_wnd:64512
TCP: inuse 3 orphan 0 tw 0 alloc 7 mem 400794
Mem:            3899        1981        1721           1         341        1917
TcpExtTCPMemoryPressures        1                  0.0
```

第二组，八条连接，是第一组的变体，搭法和数据走的路不一样：8 条连接，每条先用 SO_SNDBUFFORCE 把发送缓冲区上限定成 134217728 字节（内核取 2 倍，`ss` 里 tb 是 268435456），这样每条连接自己的上限远远用不到；非阻塞轮流写，4 秒一个字节都写不进算停。server 同样一个字节不读。这一组问的是：只剩全机上限的时候，它管不管用。

![§13 实验：八条连接，上限定得很大](pics/05-09-sndbuf-exp2.svg)

图上两栏对着画，没改和改过的内核里 8 条连接的 tb 都被定在 268435456，所以那一问对它们本来就不起作用；看的是全机 TCP 内存停在哪。

| 量 | 没改的 7.0.0-lab00 | 改过的 7.0.0-lab09 |
|---|---|---|
| 8 条连接一共收下的字节 | 243064256 / 242547520 | 243434816 / 243819968 |
| 全机 TCP 内存峰值（页） | 60844 / 60792 | 60819 / 60968 |
| 对照：压力线 / 上限（页） | 60758 / 91134 | 60762 / 91140 |
| 每条连接的 tb | 268435456 | 268435456 |
| 停下的原因 | stall：4 秒一个字节都写不进 | stall，同左 |
| TcpExtTCPMemoryPressures（最后一遍） | 1 | 1 |
| tcp_mem 调低后，8 条连接一共收下的字节 | 64750656 / 66515264 | 64457024（只留下遍 2） |
| tcp_mem 调低后，全机 TCP 内存峰值（页） | 16424 / 16584（压力线 16384） | 16531（遍 2） |

改过的内核里，这一组的 write 还是被挡住了，而它跳过了第一问，所以挡住它的是后面借额度那一步。停下时 `sockstat` 一行里的数（来自 mod-B.log，最后一遍）：

```
END reason=stall bytes=243819968 elapsed=4.13 last_block=0.00 max_send_call=0.00 mem_before=323 mem_end=60968 peak_mem_pages=60968 page=4096 per_conn=30681112,30617368,30420248,30420248,30420248,30420248,30420248,30420248
TCP: inuse 3 orphan 0 tw 0 alloc 21 mem 60968
```

和预计对一下。第一组：预计没改的内核收下 0.1 到 0.6 MiB、最后一次 write 等满 4 秒、`tb` 在几十 KB 到几百 KB，实际 509480 字节、4.03 秒、373248，对上；预计改过的内核一直写到脚本的上限，队列占的字节远大于 tb，全机页数约 39.3 万（1536 MiB 除以页大小）、是上限的 4 到 5 倍，实际 1610612736 字节、1641655784 对 46080、400794 页（4.4 倍），对上，页数比 39.3 万多约 2%，预计里写过计数按页借、含包的容器自己的开销，数量级对得上，这 2% 没有单独查。全机上限在这条路上基本不拒绝，也得到确认：调低后的上限只有 24576 页，write 照样写满，峰值 401210 页。预计写 1.5 GiB 要几秒，实际零点几秒，比预计快，没有查原因。

第二组没对上。预计两种内核都停在 tcp_mem 上限（91134 页）附近，实际都停在压力线（60758 页）附近：默认下 60844、60792、60819、60968 页，调低后 16424 到 16584 页对压力线 16384。两种内核结果一样这一点对上，停的位置比预计低。为什么停在压力线、而不是上限，没有查清。读源码的推断是：全机进入压力状态以后，借额度的连接要满足前面说的三条放行规矩之一，而这些连接已经超过 tcp_wmem 的最小值，也高于平均数；停下时 `sockstat` 里 alloc 是 21，上限 91140 页平均到 21 个连接是约 4340 页，每条连接的 w 是 3000 万字节上下，约 7500 到 7600 页，超过了它。这个推断是拿源码里的规矩和日志里的数凑出来的，没有用探针或计数器验证。改过的内核 A 组没被挡住、B 组被挡住，对这一对区别，源码给的解释是：B 组的上限被 SO_SNDBUFFORCE 定死在很大的数上，第四站那一关里队列占的字节加这次要的小于上限，所以拒绝；A 组的上限很小，队列总是已经超过它，所以放行。这个解释和现象吻合，也没有用探针确认走了哪个分支。

跑的时候发现的事，照实写在这里：

1. 没改的内核 A 组里 `/proc/sockstat` 读到 174、417 页（调低那一轮读到 349、0），和 `ss` 里 w 的 389440 字节（约 95 页）不是一个量。源码里每个 CPU 先把借还的页数记在本地，攒到一个门槛才加到全局计数，门槛默认每个 CPU 256 页（`include/net/proto_memory.h:9`、`net/core/hotdata.c:25`），4 核最多 1024 页，读数都小于它，对得上；每个 CPU 实际攒了多少没有量。所以小量的读数不可信；大用量（第二组、改过的内核 A 组）下读数和 w 的总和大致对得上（400794 页约 1.53 GiB，w 是 1641655784 字节）。
2. 改过的内核 A 组停下时，client 一侧是 `cwnd:1`、`retrans:1/1`、`lost:13`，server 一侧 `rcv_wnd:6144`，server 的 `nstat` 里 TcpExtTCPRcvQDrop 是 1，client 的 TcpExtTCPMemoryPressures 是 1（都在 mod-A.log）。全机内存超过上限以后，接收一侧也受了影响。client 的 `cwnd:1` 的直接原因没有查。
3. 改过的内核 A 组 tb 停在 46080，没改的是 373248，差别的原因没有查清。已知的是 46080 就是建立连接时的初值，说明一直没长大；读源码，全机处在压力状态时 `tcp_should_expand_sndbuf` 不放行，这是推断，没有用探针确认。没改的内核上 tb 是自己长大的，不是定死的：开机初值 16384，停下时 373248，上限 4194304，还没长到头，怎么长到 373248 的没有逐步记录。
4. 机器没卡死过：改过的内核把全机 TCP 内存涨到上限的约 16 倍时，实验机仍然响应，ssh 在每一遍里都能连。但高占用每次只持续零点几秒，不能说长期高占用也没事。

一直涨到哪、被什么挡住：两种 tcp_mem 设置下，改过的内核 A 组都涨到脚本设的 1536 MiB 才停，停的原因是脚本的 cap。没有被全机上限挡住：默认时峰值是上限的约 4.4 倍，调低后约 16 倍，write 全程没等过。没有被内存控制组挡住：这台机器和脚本都没有给实验设内存控制组，没有专门检查过控制组的配置，只是日志里没有被拦住的迹象，这一条是没发现，不是查过没有。没有被整机内存挡住：写完 1.5 GiB 时 `free -m` 显示 used 1981 MiB、available 1917 MiB（mod-A.log）。1.5 GiB 以上会怎样没有试。所以挡住它的只有脚本的 cap，这个实验没有给出不加 cap 会涨到哪的数。

没有测到的：对方不读是一个正常程序的正常行为，发包的两端都是正常程序和正常连接，没有自己造包。所以没有测到的是：对方一边读一边很慢的情况、有丢包的情况、用 poll 或 epoll 写数据的程序、1.5 GiB 以上的情况。

### §13.5 不这样做，还能怎么做

| 做法 | 代价，或者违反哪条硬条件 | 谁这么做过 |
|---|---|---|
| 去掉每条连接的上限，只剩全机上限（这次实验做的） | 违反 C4·对方能收多少只有对方知道：对方不读，队列一直涨。量到的：write 收下 1610612736 字节才被脚本停下，全机 TCP 内存 400794 页，是上限 91140 页的约 4.4 倍；把上限调到 24576 页，仍然写满，峰值 401210 页。也违反 C8·一台机器上很多程序：一条连接就占掉远超全机上限的内存 | 没有核对过出处 |
| 上限固定，不自动调：程序用 SO_SNDBUF 定一个数 | 这个数要不小于带宽乘往返时间才能把链路用满，而这个值事先不知道（C3·延迟不可预知、C5·路上容量没人报）：设小了吞吐上不去，设大了每条连接都白占内存。这次实验没有跑定一个小数，只有第二组定了一个很大的数，结果是每条连接自己的上限用不到，只剩全机上限在管 | 7.0 里现成的选项（`net/core/sock.c:1335`）；哪些程序这样用，没有核对过出处 |
| 不限总字节数，只限写进来还没发出去的字节：TCP_NOTSENT_LOWAT | 队列可以因为发出没确认的数据多而很长（窗口大时需要），没发出去的部分被限在一个小数，程序的写和网络的发贴得更近；代价是程序要更频繁地处理可写，它也代替不了总量上限，因为它只是第一问的第二个条件。这次实验没有跑，没有量到数 | 7.0 里现成的选项，默认不限；谁在用，没有核对过出处 |

7.0 选的是自动调的上限加全机上限两道把关。付出的代价是：对方不读的连接也会占着内存，没改的内核里一条这样的连接占着 389440 字节的发送队列，直到对方读或者程序放弃；每条连接最多长到 tcp_wmem 的最大值（实验机上 4194304）。另一个代价是第二道依赖第一道：全机上限只拒绝还没到自己上限的连接，第一道一去掉，全机上限就拦不住，实验量到了这一点。

### §13.6 和硬条件对一下

| 硬条件 | 在这个零件上的意思 | 源码里对付它的是哪一处 |
|---|---|---|
| C4·对方能收多少只有对方知道 | 对方不读，发出去的数据不能丢，发送队列只能涨，所以每条连接要有上限 | 发送缓冲区上限和每个包的容器前面的那一问（`net/ipv4/tcp.c:1261`） |
| C3·延迟不可预知、C5·路上容量没人报 | 链路上该留多少没确认的数据事先不知道，上限不能写死 | 按拥塞窗口算上限（`net/ipv4/tcp_input.c:605`） |
| C8·一台机器上很多程序 | 每条连接之外，全机还要有一个共用的上限 | tcp_mem 三档的判断（`net/core/sock.c:3286`） |
| C7·进程不一定在场 | write 返回只是数据进了发送队列，程序可以紧接着退出，队列里的数据由连接记录接着发，所以队列占的内存要记在连接记录上 | `sk_wmem_queued`（`include/net/sock.h:479`） |

这一节可以带走的做法：共用的资源要有两道把关，一道管单个使用者，一道管全体，而且要看清第二道是不是靠第一道在前面挡住。它出现在这一节的 `__sk_mem_raise_allocated`：全机上限只拒绝还没到自己上限的连接，超限时是先把上限压低，让下一次的第一问去挡；第一问去掉以后，实验里全机上限调到 24576 页也没拦住 1610612736 字节。另一条是上限不写死，按当前的传输能力算，再设一个管理员能改的最大值：`tcp_sndbuf_expand` 取拥塞窗口乘每个包占的内存，不超过 tcp_wmem 的最大值。

问题：对方的窗口缩到 0 以后，发送方手里有数据、却没有新的确认回来，它靠什么知道窗口什么时候重新打开？这是 §14 连接身上的定时器要讲的。

## §14 连接身上的定时器

先说结论：一条连接身上有五个定时器，其中一个同时管重发和零窗口询问：对方说窗口是 0、自己又没有在途的包时，发送方靠它隔一段时间问一次。这次改掉装这个询问的两个地方：在另建的网络命名空间里，对方窗口为 0 时不再装它。没改的内核里，窗口打开的通知被丢掉以后，client 靠询问把 4194304 字节写完；改过的内核里 client 停在 524288 字节，观察的 240 秒里没有任何动静。对上的是 C4·对方能收多少只有对方知道。

### §14.1 它在源码里是什么

一条连接要定时去做几件事：没确认就重发，确认晚一点再发，长时间没动静就问一下，对方窗口为 0 就询问。窗口从 0 打开的通知，是对方发来的一个不带数据的确认，RFC 1122 第 4.2.2.17 节说这种确认 TCP 不保证送到（第三篇 §12.3 讲过窗口打开的确认丢了会怎样）。因为 C4·对方能收多少只有对方知道，而通知又可能丢，发送方不能干等，要自己隔一段时间去问，所以有了零窗口询问（源码里叫 probe0，`ss` 里显示成 persist；第三篇、第四篇叫它零窗口询问）。它的定时器长在连接记录（sock）和它外面的 tcp_sock 上，和重发共用同一个。第四篇 §14.3 讲了 2000 年零窗口询问并入重发定时器这件事，这里看 7.0 里它长什么样。

| 结构体 | 字段 | 文件和行号 | 是什么 |
|---|---|---|---|
| `struct sock` | `tcp_retransmit_timer` | `include/net/sock.h:490` | 重发、零窗口询问、超时之前的试探、乱序等待四件事共用的那一个定时器 |
| `struct inet_connection_sock` | `icsk_pending` | `include/net/inet_connection_sock.h:108` | 共用的定时器这次到点要做哪一件，0 是没有；零窗口询问的编号是 3（`include/net/inet_connection_sock.h:148`） |
| 同上 | `icsk_backoff` | `include/net/inet_connection_sock.h:109` | 退避次数；询问间隔是基数左移这么多位 |
| 同上 | `icsk_probes_out` | `include/net/inet_connection_sock.h:111` | 发出去还没人答的询问个数；收到任何确认就清零（`net/ipv4/tcp_input.c:4360`） |
| 同上 | `icsk_rto` | `include/net/inet_connection_sock.h:93` | 当前的重发超时；询问间隔的基数取它和 200 毫秒里较大的 |
| 同上 | `icsk_delack_timer` | `include/net/inet_connection_sock.h:88` | 延迟确认定时器，独立的一个 |
| 同上 | `icsk_keepalive_timer` | `include/net/inet_connection_sock.h:90` | 保活定时器，独立的一个 |
| `struct tcp_sock` | `pacing_timer`、`compressed_ack_timer` | `include/linux/tcp.h:431`、`include/linux/tcp.h:432` | 两个高精度定时器：控制发送节奏、合并确认 |
| `struct tcp_sock` | `packets_out` | `include/linux/tcp.h:308` | 在途（发出去还没被确认）的包数；询问只在它为 0 时装 |
| `struct tcp_sock` | `snd_una`、`snd_wnd` | `include/linux/tcp.h:305`、`include/linux/tcp.h:223` | 第一个没被确认的编号、对方通告的窗口；两个相加是对方窗口的右端（`tcp_wnd_end`，`include/net/tcp.h:1518`） |
| `struct sock` | `sk_write_queue` | `include/net/sock.h:486` | 还没发出去的数据；询问装不装，要看这里有没有东西等着发 |

重发、零窗口询问、超时之前的试探、乱序等待共用一个定时器，靠 `icsk_pending` 记这次到点做哪一件：

源码 `include/net/sock.h:488-492`：

```c
	union {
		struct timer_list	sk_timer;
		struct timer_list	tcp_retransmit_timer;
		struct timer_list	mptcp_retransmit_timer;
	};
```

源码 `include/net/inet_connection_sock.h:108-111`：

```c
	__u8			  icsk_pending;
	__u8			  icsk_backoff;
	__u8			  icsk_syn_retries;
	__u8			  icsk_probes_out;
```

装的时候，这四种走同一个分支：先把 `icsk_pending` 写成这一件的编号，再装同一个 `tcp_retransmit_timer`（`include/net/inet_connection_sock.h:243`）。所以同一时刻这个定时器只能为其中一件事服务，装新的就把旧的顶掉。延迟确认走另一个分支，装的是 `icsk_delack_timer`。五个定时器在 `tcp_init_xmit_timers` 里一起初始化（`net/ipv4/tcp_timer.c:896`）：重发那一个、延迟确认、保活、发送节奏、合并确认。保活那一个还兼着别的事：§5 里 FIN_WAIT2 的孤儿限时，装的就是它（`net/ipv4/tcp.c:3306`）。握到一半的记录和关闭以后的小记录各自另带一个定时器，不在这五个里（第四篇 §14）。

![§14 源码里的这条路](pics/05-10-probe0-path.svg)

图的上半是零窗口询问的定时器怎么装上、怎么到点；下半是收到确认时它怎么续上，红色标出的是这次改的两个地方。

### §14.2 顺着一条路读下来

调用链分三段。第一段，发不出去，装上定时器；第二段，收到确认而窗口还是 0，续装；第三段，到点处理：

```
tcp_push                          net/ipv4/tcp.c:751
  __tcp_push_pending_frames       net/ipv4/tcp_output.c:3237
    tcp_write_xmit                net/ipv4/tcp_output.c:2966    （对方窗口放不下，什么也没发出去，返回 true）
    tcp_check_probe_timer         include/net/tcp.h:1604        （被改的地方一）
      tcp_reset_xmit_timer        include/net/tcp.h:1571

tcp_ack                           net/ipv4/tcp_input.c:4246     （没有在途包的确认走 no_queue）
  tcp_ack_probe                   net/ipv4/tcp_input.c:3807     （被改的地方二）
    tcp_reset_xmit_timer          include/net/tcp.h:1571

tcp_write_timer                   net/ipv4/tcp_timer.c:729
  tcp_write_timer_handler         net/ipv4/tcp_timer.c:694
    tcp_probe_timer               net/ipv4/tcp_timer.c:388
      tcp_send_probe0             net/ipv4/tcp_output.c:4602
        tcp_write_wakeup          net/ipv4/tcp_output.c:4556
        tcp_reset_xmit_timer      include/net/tcp.h:1571        （自己续自己）
```

先看第一段，装上。`tcp_write_xmit` 返回 true，表示这一趟结束时没有在途的包，而写队列里还有数据等着发（`net/ipv4/tcp_output.c:3098`）。返回 true，调用者就去装询问的定时器：

源码 `net/ipv4/tcp_output.c:3247-3249`：

```c
	if (tcp_write_xmit(sk, cur_mss, nonagle, 0,
			   sk_gfp_mask(sk, GFP_ATOMIC)))
		tcp_check_probe_timer(sk);
```

装之前先看这个函数里的两个条件，它们说的是：没有在途的包，并且共用的定时器没有别的事排着。有在途的包时重发定时器会管，没有在途的包又发不出去，才需要询问。基数的来历是 C3·延迟不可预知：来回要多久只能边传边量，所以间隔不能写死，取当前的重发超时和 200 毫秒（`TCP_RTO_MIN`，`include/net/tcp.h:164`）里较大的，源码注释说发不出包的时候不要把定时器装得太近：

源码 `include/net/tcp.h:1588-1591`：

```c
static inline unsigned long tcp_probe0_base(const struct sock *sk)
{
	return max_t(unsigned long, inet_csk(sk)->icsk_rto, TCP_RTO_MIN);
}
```

源码 `include/net/tcp.h:1604-1609`：

```c
static inline void tcp_check_probe_timer(struct sock *sk)
{
	if (!tcp_sk(sk)->packets_out && !inet_csk(sk)->icsk_pending)
		tcp_reset_xmit_timer(sk, ICSK_TIME_PROBE0,
				     tcp_probe0_base(sk), true);
}
```

这个函数没有别的前提，只要被调用时窗口放不下就会装上。第一次装的间隔是基数；之后每询问一次，退避次数加一，间隔再左移一位，最多左移的位数由 `TCP_RTO_MAX` 和 `TCP_RTO_MIN` 的比值定，总间隔不超过 `tcp_rto_max`（默认定义是 120 秒，`include/net/tcp.h:162`；它在这些连接上实际取多少，没有读）。

再看第三段，到点。到点以后 `tcp_write_timer_handler` 按 `icsk_pending` 分派，零窗口询问这一支先把 `icsk_pending` 清成 0，再调 `tcp_probe_timer`（`net/ipv4/tcp_timer.c:722`）。`tcp_probe_timer` 先判断要不要放弃，再决定发不发。程序没设 `TCP_USER_TIMEOUT` 时，只要对方一直回应，询问可以一直继续（源码注释引的是 RFC 1122 第 4.2.2.17 节）：回应的确认会把 `icsk_probes_out` 清零，所以询问个数一直到不了上限；对方一直不回应，询问个数到了 `tcp_retries2`（默认值 `TCP_RETR2` 是 15，`include/net/tcp.h:119`）就关连接：

源码 `net/ipv4/tcp_timer.c:431-436`：

```c
	if (icsk->icsk_probes_out >= max_probes) {
abort:		tcp_write_err(sk);
	} else {
		/* Only send another probe if we didn't close things up. */
		tcp_send_probe0(sk);
	}
```

`tcp_send_probe0` 发出询问以后，自己再装下一次：个数加一，退避次数加一，按新的退避次数算间隔，再装同一个定时器。所以询问是自己续自己的，每一次到点都装下一次：

源码 `net/ipv4/tcp_output.c:4620-4633`：

```c
	WRITE_ONCE(icsk->icsk_probes_out, icsk->icsk_probes_out + 1);
	if (err <= 0) {
		if (icsk->icsk_backoff < READ_ONCE(net->ipv4.sysctl_tcp_retries2))
			icsk->icsk_backoff++;
		timeout = tcp_probe0_when(sk, tcp_rto_max(sk));
	} else {
		/* If packet was not sent due to local congestion,
		 * Let senders fight for local resources conservatively.
		 */
		timeout = TCP_RESOURCE_PROBE_INTERVAL;
	}

	timeout = tcp_clamp_probe0_to_user_timeout(sk, timeout);
	tcp_reset_xmit_timer(sk, ICSK_TIME_PROBE0, timeout, true);
```

发出去的询问是什么样，由 `tcp_write_wakeup` 定：写队列第一个包的起点还在对方窗口右端之前，说明窗口其实没关死，就发一个放得下的部分；否则发一个不带数据的询问包（`tcp_xmit_probe_skb`）。询问包的内容这次没有读到字段这一层，也没有抓包看过。到点时如果程序正占着这条连接，`tcp_write_timer` 不处理，只记一个"延后"位（`net/ipv4/tcp_timer.c:742`），等程序放手时 `tcp_release_cb` 补做（`net/ipv4/tcp_output.c:1347`），这样询问不用等程序。这是 C7·进程不一定在场的另一面：定时器在没有进程的上下文里跑。

最后看第二段，收到确认时续装。因为询问包得到的回答是一个带着窗口的确认，而这时没有在途的包，它会走到 `tcp_ack_probe`（调用在 `net/ipv4/tcp_input.c:4427`）：

源码 `net/ipv4/tcp_input.c:3807-3828`：

```c
static void tcp_ack_probe(struct sock *sk)
{
	struct inet_connection_sock *icsk = inet_csk(sk);
	struct sk_buff *head = tcp_send_head(sk);
	const struct tcp_sock *tp = tcp_sk(sk);

	/* Was it a usable window open? */
	if (!head)
		return;
	if (!after(TCP_SKB_CB(head)->end_seq, tcp_wnd_end(tp))) {
		icsk->icsk_backoff = 0;
		icsk->icsk_probes_tstamp = 0;
		inet_csk_clear_xmit_timer(sk, ICSK_TIME_PROBE0);
		/* Socket must be waked up by subsequent tcp_data_snd_check().
		 * This function is not for random using!
		 */
	} else {
		unsigned long when = tcp_probe0_when(sk, tcp_rto_max(sk));

		when = tcp_clamp_probe0_to_user_timeout(sk, when);
		tcp_reset_xmit_timer(sk, ICSK_TIME_PROBE0, when, true);
	}
```

窗口打开（写队列第一个包的结尾落在对方窗口右端之内），就把退避清零、清掉定时器，注释说随后的 `tcp_data_snd_check` 会去发；窗口还是 0，就按新的退避次数再装一次。这是第二处装询问定时器的地方。

### §14.3 改的那一处

改了两处，都是在不是初始网络命名空间的连接上，不再装零窗口询问的定时器：一处在第一次装的地方，一处在收到确认续装的地方。

```diff
--- a/include/net/tcp.h
+++ b/include/net/tcp.h
@@ -1603,6 +1603,9 @@
 
 static inline void tcp_check_probe_timer(struct sock *sk)
 {
+	/* tcp-lab 10: 在非初始网络命名空间里，不在这里上零窗口探测的定时器 */
+	if (!net_eq(sock_net(sk), &init_net))
+		return;
 	if (!tcp_sk(sk)->packets_out && !inet_csk(sk)->icsk_pending)
 		tcp_reset_xmit_timer(sk, ICSK_TIME_PROBE0,
 				     tcp_probe0_base(sk), true);
--- a/net/ipv4/tcp_input.c
+++ b/net/ipv4/tcp_input.c
@@ -3823,6 +3823,9 @@
 	} else {
 		unsigned long when = tcp_probe0_when(sk, tcp_rto_max(sk));
 
+		/* tcp-lab 10: 在非初始网络命名空间里，收到确认时也不重新上零窗口探测的定时器 */
+		if (!net_eq(sock_net(sk), &init_net))
+			return;
 		when = tcp_clamp_probe0_to_user_timeout(sk, when);
 		tcp_reset_xmit_timer(sk, ICSK_TIME_PROBE0, when, true);
 	}
```

为什么要改两处。在源码树的 `net`、`include` 里搜 `ICSK_TIME_PROBE0`，装它的地方一共三处：上面补丁里的两处，以及 `tcp_send_probe0` 里自己续自己的那一处（`net/ipv4/tcp_output.c:4633`）。第三处只有定时器到点才进得去，定时器一开始就没装，就进不去，所以留着。另外两处是读：`ss` 和 `/proc/net/tcp` 报告"现在是不是询问定时器"（`net/ipv4/tcp_ipv4.c:2868`、`net/ipv4/inet_diag.c:291`），不装，留着。

只改第一处够不够？从源码推，不够：窗口为 0 时对方发来的确认，如果这时没有在途的包，会走到 `tcp_ack_probe` 的最后一支，把定时器又装回来。这是读源码的结论，没有单独只改第一处再跑过。另一种写法是在 `tcp_reset_xmit_timer`（`include/net/tcp.h:1571`）里碰到零窗口询问就直接返回，一处就能挡住三处，但每个调用者都要多过一个判断；这次按改动最小、位置对得上选了两处。

补丁里"只在不是初始网络命名空间的连接上生效"这一句，是因为实验用另建的网络命名空间当 client、router、server 三台机器（网络命名空间：一台机器里互相隔开的几套网络，各有各的网卡、路由和连接表），虚拟机自己的 ssh 连接在初始命名空间里，不能被这个改动弄断。少装一个定时器不会让内核出错：`tcp_write_timer_handler` 看到 `icsk_pending` 是 0 就直接返回（`net/ipv4/tcp_timer.c:700`）。

### §14.4 两种内核各跑一遍

搭法：三个命名空间 client、router、server，两段虚拟网线，router 的两个出口各加 10 毫秒延迟，ss 里量到的最小往返约 20 毫秒；没加随机丢包，没限速。server 的接收缓冲区设成 64 KiB（内核会翻倍，ss 里看到 131072），accept 以后不读，等一个文件出现才开始读；client 的发送缓冲区设成 256 KiB，向 server 写 4194304 字节。丢包是在 router 上用 nft 丢掉 server 发往 client 的包，发包的都是正常的程序和正常的连接，没有自己造包、改包。

步骤：

1. 搭好三个命名空间，起 server 和 client；client 写到发送缓冲区和对方的接收缓冲区都满了，就写不动了。
2. client 一秒没有新进度，就判定停在零窗口；这时看 client 一侧 `ss` 里有没有 `persist` 定时器，读 `nstat` 里发出的零窗口询问数（`TcpExtTCPWinProbe`）。
3. 在 router 上丢掉 server 发往 client 的所有包，马上建文件让 server 把收到的数据读完。server 一读，窗口就打开了，它发出的"窗口打开"的确认全被丢掉。
4. 0.8 秒后撤掉丢包规则。
5. 最多再观察 60 秒，看 client 能不能把 4194304 字节写完；另外在改过的内核上多跑了一遍，把观察拉长到 240 秒。

![§14 实验：窗口打开的通知被丢掉以后](pics/05-10-probe0-exp.svg)

图上两栏对着画同一条路：没改的内核里，client 靠询问在丢包撤掉以后拿到新窗口，写完；改过的内核里，通知被丢掉以后没有任何东西再去问，client 停在原地。

结果（没改的是 7.0.0-lab00，整套跑了 2 遍，两遍的数用 / 隔开；改过的是 7.0.0-lab10，整套跑了 2 遍，另加一遍 240 秒的，三遍的数用 / 隔开）。两台实验机有时同时在跑别的实验，所以和时间有关的数只当量级看：

| 量 | 没改的 7.0.0-lab00 | 改过的 7.0.0-lab10 |
|---|---|---|
| client 停住时已写字节 | 524288 / 524288 | 524288 / 524288 / 524288 |
| 停住时 `ss` 里有没有 persist 定时器 | 有 / 有 | 没有 / 没有 / 没有 |
| 判定停住时已经发出的零窗口询问数 | 2 / 2 | 0 / 0 / 0 |
| 丢包期内被丢的包数（第 2 遍） | 3 | 2 |
| 判定停住以后新增的询问数 | 1 / 2 | 0 / 0 / 0 |
| 询问总数 | 3 / 4 | 0 / 0 / 0 |
| 建文件（server 开始读）以后多久第一次有新进度 | 约 0.9 秒 / 约 2.5 秒（丢包在第 0.8 秒撤掉） | 没有 / 没有 / 没有 |
| 4194304 字节写完（从建文件算起） | 写完，约 2.1 秒 / 约 3.7 秒 | 没写完 |
| 观察结束时 client 已写 | 4194304 | 524288（观察 60 / 60 / 240 秒，都没变） |
| server 收到的字节 | 4194304 / 4194304 | 124696 / 125042 / 124792 |
| 观察期内 client 一侧 `ss` 有没有 timer 字段 | 有 | 240 秒那一遍的 48 次快照里一次也没有 |

没改的内核，停住时 client 一侧的原始行，和发出的询问数（来自 base-1-stall.log，第 2 遍）：

```
ESTAB 0      399246      10.0.1.2:39788     10.0.2.2:9000 timer:(persist,593ms,1)
TcpExtTCPWinProbe               2                  0.0
```

改过的内核，同一时刻的同样两行（来自 mod-1-stall.log）：

```
ESTAB 0      399246      10.0.1.2:49192     10.0.2.2:9000
TcpExtTCPWinProbe               0                  0.0
```

丢包期内 router 上的计数（来自 mod-2-drop-and-read.log，改过的内核，第 2 遍）：

```
		ip saddr 10.0.2.2 tcp sport 9000 counter packets 2 bytes 104 drop
```

和预计对一下。改过的内核，预计是：停住时没有 persist 定时器，询问数是 0，60 秒内没有新进度，server 只收到一点。实际全部对上，server 收到约 12.5 万字节。

没改的内核，有两处和事先的推算对不上。一，事先把询问的计时从判定停住那一刻算起，实际 client 停写时询问已经在发了：判定停住之前已经有 2 个询问，第 2 遍的 `ss` 里退避次数已是 2。二，事先推算的恢复时刻和询问个数没有对上：实际询问总数是 3 或 4，第一次有新进度是在建文件以后约 0.9 秒或约 2.5 秒（丢包都是在第 0.8 秒撤掉的，也就是撤掉以后约 0.1 秒或约 1.7 秒），两遍差得很多。原因应该是丢包窗口每遍落在不同的询问之前或之后；日志里只记了窗口期内被丢的包数（第 2 遍是 3 个），没有逐包的时间，具体吞了哪几个回答没有查清。事先推算的那一组询问时刻没有对上实测，这一节不用它；询问的间隔本身也没有逐次量。没改的内核靠询问恢复这一点，两遍都成立。

改过的内核停住以后，观察的 240 秒里什么也没发生：没有恢复，也没有断开。240 秒那一遍的 48 次快照里，client 的 `ss` 一直没有 timer 字段，发出的包数一直是 90，收到的包数一直是 24，server 一侧发出的包数一直是 25。240 秒以后会怎样没有观察到；client 脚本自己给 socket 设的超时是 400 秒，没有等到。

有三处要读清楚。第一，"窗口打开的通知被丢掉"是从计数推的，不是抓到的。丢包计数是 2 个包、104 字节，每个 52 字节，大小和只带时间戳选项、不带数据的确认一致（按头部大小算的，没有抓包看）；mod-server.out 里 server 读了两次（先 65536，再到 125042 字节），和丢掉 2 个包对得上，是不是一读一个没有确认。第二，client 为什么不再发，也是推的：server 一侧 Recv-Q 是 0、已把收到的全读走（mod-3-observe.log 里 server 的行），client 一侧 `ss` 没有打印它认为的对方窗口，所以"client 认为窗口还是 0"没有直接量到，是从写不动加上读源码得出的。第三，询问数取的是发送方内核的计数器（`TcpExtTCPWinProbe`），没有抓包，所以询问包是不是真到了线上，没有独立的印证。

实验脚本中途改过几处，这里的数都出自改完以后的同一版脚本。最早几次试跑里 nft 的丢包规则没有装上（脚本里链名写错），日志已被覆盖，没有用。

没有测到的：没有跑不丢包的对照，所以窗口打开的通知正常到达时，改过的内核是不是照常续写，这次没有量；没有测通知只丢一部分的情况；没有测孤儿连接和设了 `TCP_USER_TIMEOUT` 的连接上询问的行为，这两种是从源码读的。

### §14.5 不这样做，还能怎么做

| 做法 | 代价，或者违反哪条硬条件 | 谁这么做过 |
|---|---|---|
| 去掉发送方的询问定时器，完全靠接收方通知窗口（这次实验做的） | 违反 C4·对方能收多少只有对方知道：窗口打开的通知本身会丢，丢了发送方就不知道。量到的：client 停在 524288 字节，240 秒内没有恢复也没有断开 | 没有查到谁这样做；RFC 1122 第 4.2.2.17 节要求实现零窗口询问，7.0 的源码注释里引了这一节（`net/ipv4/tcp_timer.c:401`） |
| 接收方自己重发窗口更新，直到被确认 | 接收方要给每个窗口关着的连接留一个定时器和未确认的状态，违反 C8·一台机器上很多程序（接收方的负担随连接数涨）；窗口更新本身也要有确认和重发。这次没有跑这一项，没有量到数 | 没有核对过出处 |
| 发送方用重发定时器顶替：把没发出去的第一个包当作在途，让重发去推它 | 7.0 的重发定时器里已经有零窗口的一支：窗口为 0 又不是孤儿时，重发变成询问，但不因此超时断开（`net/ipv4/tcp_timer.c:561`）；这一支只管已经发出去还没被确认的包，管不到这次实验的情况：没有在途的包，写队列里有数据。这一支后面怎么处理没有读完，这次没有跑这一项，没有量到数 | 7.0 里已经有这一支，只覆盖有在途包的情况 |

7.0 选的是第一行的反面：发送方自己装定时器询问，间隔指数拉长，对方一直回应就一直询问下去。付出的代价是每条窗口为 0 的连接上多一个定时器，隔一段时间多发一个询问包；这个代价的大小没有量，这次实验只量了没有它会怎样。

### §14.6 和硬条件对一下

| 硬条件 | 在这个零件上的意思 | 源码里对付它的是哪一处 |
|---|---|---|
| C4·对方能收多少只有对方知道 | 窗口是对方报的，报的那个确认会丢，发送方只能自己去问 | `tcp_check_probe_timer` 装询问（`include/net/tcp.h:1604`）；`tcp_ack_probe` 续装（`net/ipv4/tcp_input.c:3807`） |
| C3·延迟不可预知 | 问的间隔不能写死，按当前重发超时起步，每问一次翻倍，有上限 | `tcp_probe0_base`、`tcp_probe0_when`（`include/net/tcp.h:1588`、`include/net/tcp.h:1594`） |
| C7·进程不一定在场 | 询问由内核的定时器自己续，程序占着连接时延后做，程序不在也照做 | `tcp_send_probe0` 自己续自己（`net/ipv4/tcp_output.c:4633`）；`tcp_write_timer` 延后（`net/ipv4/tcp_timer.c:742`） |

这一节可以带走的做法：通知可能丢、通知方又不重发的地方，由等的一方按退避的间隔主动去问，不要只等对方来通知。它出现在这一节的零窗口询问：窗口打开的确认丢了，只有发送方的定时器能把连接救回来；改掉它以后，client 在 240 秒里没有任何动静。另一条：几件事共用一个定时器时，用一个字段记这次做哪一件，同一时刻只做一件，装新的就顶掉旧的；这一节是 `icsk_pending` 和共用的 `tcp_retransmit_timer`。

问题：窗口刚打开一条缝的时候，发送方是有一点数据就发，还是攒一攒再发；接收方收到数据以后，确认是马上回，还是等一等？这是 §15 小包合并和延迟确认。

## §15 小包合并和延迟确认

先说结论：程序每次只写一两个字节时，发送方的连接记录里有一个判断：前面发出的小包还没被确认，新来的小块数据就先留在发送队列里等。这次改掉的就是这个判断，在另建的网络命名空间里让它永远说"不用等"。每 100 微秒写 1 字节、共写 10000 次，没改的内核线上只有 46 到 48 个带数据的包，改过的内核有 10000 个。对上的是 C5·路上容量没人报。

### §15.1 它在源码里是什么

程序每次 write 的数据很少时，如果每个 write 都立刻变成一个包，线上就是一堆很小的包。这次实验里一个 1 字节的包在线上占 67 字节，其中头占 66 字节。因为 C5·路上容量没人报，路是很多连接共用的，包太多只会被丢；要解决的是小包太多，所以发送方有一条规矩：最近发出去的那个小包还没被确认，新来的小块数据就先留在发送队列里，等确认回来，或者攒够一个满包再发（第四篇 §15.1 讲了它从 RFC 896 到 Linux 的来历）。这条规矩的状态放在发送方的连接记录里。接收方那头也有一条省包的规矩：确认也是包（C1·发包带上指纹），所以收到数据先不回，等一小会儿，看有没有数据可以顺路带上。两条规矩各管一头，这次的补丁只改发送方这一条。

| 结构体 | 字段 | 文件和行号 | 是什么 |
|---|---|---|---|
| `struct tcp_sock` | `nonagle` | `include/linux/tcp.h:291` | 发送方的合并开关，三个位（宏在 `include/net/tcp.h:263`）：OFF 是程序设了 TCP_NODELAY，CORK 是程序要求先攒着，PUSH 是这一次不受 CORK 约束 |
| `struct tcp_sock` | `snd_sml` | `include/linux/tcp.h:266` | 最近发出的那个小包的最后一个字节的编号 |
| `struct tcp_sock` | `snd_una`、`snd_nxt` | `include/linux/tcp.h:305`、`include/linux/tcp.h:304` | 第一个没被确认的编号；下一个要发的编号 |
| `struct tcp_sock` | `packets_out` | `include/linux/tcp.h:308` | 发出去还没被确认的包数 |
| `struct sock` | `sk_wmem_alloc` | `include/net/sock.h:480` | 已经交给本机下面的队列和网卡、还没释放的包占的内存；自动合并（autocorking，第四篇叫它自动 cork）用它判断前一个包是不是还没走完 |
| `struct net`（成员 `ipv4`） | `sysctl_tcp_autocorking` | 读在 `net/ipv4/tcp.c:745`，默认值设在 `net/ipv4/tcp_ipv4.c:3567` | 每个网络命名空间一个开关，默认是 1 |
| `struct inet_connection_sock` | `icsk_ack.quick` | `include/net/inet_connection_sock.h:115` | 接收方还剩几个"当场确认"的名额 |
| `struct inet_connection_sock` | `icsk_ack.ato` | `net/ipv4/tcp_input.c:1035` | 接收方延迟确认的等待时长，初值是 `TCP_ATO_MIN` |
| `struct inet_connection_sock` | `icsk_ack.rcv_mss` | `include/net/inet_connection_sock.h:125` | 接收方估计的对方每包大小，判断"收到的超过一个包"时拿它比 |
| `struct inet_connection_sock` | `icsk_ack.pending` | `include/net/inet_connection_sock.h:114` | 确认的待办标记；收到小包时置上 ICSK_ACK_PUSHED（`net/ipv4/tcp_input.c:307`） |

开关 `nonagle` 的三个位，和它在连接记录里的定义：

源码 `include/net/tcp.h:263-265`：

```c
#define TCP_NAGLE_OFF		1	/* Nagle's algo is disabled */
#define TCP_NAGLE_CORK		2	/* Socket is corked	    */
#define TCP_NAGLE_PUSH		4	/* Cork is overridden for already queued data */
```

源码 `include/linux/tcp.h:291-292`：

```c
	u8	nonagle     : 4,/* Disable Nagle algorithm?             */
		rate_app_limited:1;  /* rate_{delivered,interval_us} limited? */
```

![§15 源码里的这条路](pics/05-11-nagle-path.svg)

图的上半是一次 write 从程序走到"要不要现在发"的路，红色是这次改的判断；下半是接收方什么时候回确认，本节不改。

### §15.2 顺着一条路读下来

先给调用链。程序 write 进来，数据拷进发送队列以后，在 `tcp_sendmsg_locked` 的 `out:` 标号处调 `tcp_push`。echo 实验里包 4 发出时走的就是这条路，见 §3.4 步骤 10。

```
tcp_sendmsg_locked            net/ipv4/tcp.c:1130        （1428 行调 tcp_push）
  tcp_push                    net/ipv4/tcp.c:751
    tcp_should_autocork       net/ipv4/tcp.c:741         （内核自己的另一道合并，先问）
    __tcp_push_pending_frames net/ipv4/tcp_output.c:3237
      tcp_write_xmit          net/ipv4/tcp_output.c:2966
        tcp_nagle_test        net/ipv4/tcp_output.c:2337 （3032 行调用）
          tcp_nagle_check     net/ipv4/tcp_output.c:2213 （被改的判断）
            tcp_minshall_check   net/ipv4/tcp_output.c:2185
```

第一站，`tcp_push` 里有一道比 Nagle 更靠前的合并。要解决的事是：程序每次写得很少，而网卡很快、发送队列里前一个包往往马上就走了，如果每次 write 都发一个包，包数会白白涨很多。所以 3.14 起内核替程序先攒一下（第四篇 §15.3）：

源码 `net/ipv4/tcp.c:765-783`：

```c
	if (tcp_should_autocork(sk, skb, size_goal)) {

		/* avoid atomic op if TSQ_THROTTLED bit is already set */
		if (!test_bit(TSQ_THROTTLED, &sk->sk_tsq_flags)) {
			NET_INC_STATS(sock_net(sk), LINUX_MIB_TCPAUTOCORKING);
			set_bit(TSQ_THROTTLED, &sk->sk_tsq_flags);
			smp_mb__after_atomic();
		}
		/* It is possible TX completion already happened
		 * before we set TSQ_THROTTLED.
		 */
		if (refcount_read(&sk->sk_wmem_alloc) > skb->truesize)
			return;
	}

	if (flags & MSG_MORE)
		nonagle = TCP_NAGLE_CORK;

	__tcp_push_pending_frames(sk, mss_now, nonagle);
```

条件在 `tcp_should_autocork` 里（`net/ipv4/tcp.c:744`）：这个包还没满，开关开着，有包发出去还没被确认，并且前面发出的包还有一部分没从本机往下放掉（`sk_wmem_alloc` 比当前这个包自己占的内存大）。四条都满足就直接 return，连发送的函数都不进，等前一个包被释放时再把攒下的数据一起发。它等的是本机往下的队列，不是对方的确认，所以通常比一个往返短得多，而且不看 TCP_NODELAY。这一道在这次实验里一次都没起作用（计数是 0，见 §15.4）。

第二站，通过了这一道，`tcp_write_xmit` 对队列里的每个包做几道检查，Nagle 在其中一道：

源码 `net/ipv4/tcp_output.c:3031-3035`：

```c
		if (tso_segs == 1) {
			if (unlikely(!tcp_nagle_test(tp, skb, mss_now,
						     (tcp_skb_is_last(sk, skb) ?
						      nonagle : TCP_NAGLE_PUSH))))
				break;
```

只有数据不超过一个包的才问 Nagle。传给它的 `nonagle` 也有讲究：队列里最后一个包用连接真正的 `nonagle`，排在前面的包一律传 `TCP_NAGLE_PUSH`，因为它们后面已经有别的包，不会再有数据并进来，没有必要再等。`tcp_nagle_test` 里先有三种直接放行：带 PUSH 位、有紧急数据、是结束包（`net/ipv4/tcp_output.c:2346`）。三种都不是，才轮到真正的判断：

源码 `net/ipv4/tcp_output.c:2185-2189`：

```c
static bool tcp_minshall_check(const struct tcp_sock *tp)
{
	return after(tp->snd_sml, tp->snd_una) &&
		!after(tp->snd_sml, tp->snd_nxt);
}
```

源码 `net/ipv4/tcp_output.c:2213-2219`：

```c
static bool tcp_nagle_check(bool partial, const struct tcp_sock *tp,
			    int nonagle)
{
	return partial &&
		((nonagle & TCP_NAGLE_CORK) ||
		 (!nonagle && tp->packets_out && tcp_minshall_check(tp)));
}
```

返回 true 就是要等。要等必须同时满足：这个包不满一个满包，并且下面两条有一条成立：打了 CORK；或者没设 TCP_NODELAY、有包在路上、最近的小包还没被确认。第三条里的"最近的小包"由 `tcp_minshall_check` 回答：`snd_sml` 在 `snd_una` 后面，说明最近发的那个小包还没被确认。这是 Minshall 对原版 Nagle 的改动（第四篇 §15.3）：原版是有任何包没确认就等，这里只看小包，所以一串满包后面跟一个小尾巴，不会被拖住。

这个判断要等多久，事先定不下来：因为 C3·延迟不可预知，来回要多久每条链路不一样，所以它不用固定的定时器，而是用确认当节拍，确认什么时候回来就等到什么时候。

同一个判断还有一个调用者：大包末尾不满一个满包的那一段，`tcp_mss_split_point` 也问一次（`net/ipv4/tcp_output.c:2294`）。另外，等的数据什么时候再被发出去：收到确认以后，软中断调 `tcp_data_snd_check`，它再进一次发送（`net/ipv4/tcp_input.c:6127`）；程序设 TCP_NODELAY 时，`__tcp_sock_set_nodelay` 把 OFF 和 PUSH 两位都置上，并立刻把攒着的数据推出去（`net/ipv4/tcp.c:3710`）。

第三站，接收方。每次收到数据，决定当场确认还是等：

源码 `net/ipv4/tcp_input.c:6141-6153`：

```c
	    /* More than one full frame received... */
	if (((tp->rcv_nxt - tp->rcv_wup) > inet_csk(sk)->icsk_ack.rcv_mss &&
	     /* ... and right edge of window advances far enough.
	      * (tcp_recvmsg() will send ACK otherwise).
	      * If application uses SO_RCVLOWAT, we want send ack now if
	      * we have not received enough bytes to satisfy the condition.
	      */
	    (tp->rcv_nxt - tp->copied_seq < sk->sk_rcvlowat ||
	     __tcp_select_window(sk) >= tp->rcv_wnd)) ||
	    /* We ACK each frame or... */
	    tcp_in_quickack_mode(sk) ||
	    /* Protocol state mandates a one-time immediate ACK */
	    inet_csk(sk)->icsk_ack.pending & ICSK_ACK_NOW) {
```

三种情况当场确认：自上次确认以来收到的超过一个包，而且窗口右沿能前进够远；还在"当场确认"的名额里；协议状态要求马上确认。都不是，就挂一个延迟确认定时器（`net/ipv4/tcp_input.c:6168`）。

名额从哪来：连接收到第一个数据包时，要解决的是发送方刚开始要靠确认涨拥塞窗口（C5·路上容量没人报），确认回得慢它就发不出去，所以前几个包要当场确认，数是 `TCP_MAX_QUICKACKS` 即 16（`include/net/tcp.h:99`，设置在 `net/ipv4/tcp_input.c:1034`）。

名额用完以后，等待时长 `ato` 的初值是 `TCP_ATO_MIN`（`net/ipv4/tcp_input.c:1035`），它等于 `HZ/25`（`include/net/tcp.h:157`），这台内核 HZ 是 1000（§2.1），所以是 40 毫秒。为什么是 40 毫秒，第四篇没有找到理由；`ato` 之后会随到包的间隔调整（`net/ipv4/tcp_input.c:1039` 起），这次实验没有量它到底变成多少。

还有一条路也会发确认，在程序 read 的时候：

源码 `net/ipv4/tcp.c:1574-1587`：

```c
		if (/* Once-per-two-segments ACK was not sent by tcp_input.c */
		    tp->rcv_nxt - tp->rcv_wup > icsk->icsk_ack.rcv_mss ||
		    /*
		     * If this read emptied read buffer, we send ACK, if
		     * connection is not bidirectional, user drained
		     * receive buffer and there was a small segment
		     * in queue.
		     */
		    (copied > 0 &&
		     ((icsk->icsk_ack.pending & ICSK_ACK_PUSHED2) ||
		      ((icsk->icsk_ack.pending & ICSK_ACK_PUSHED) &&
		       !inet_csk_in_pingpong_mode(sk))) &&
		      !atomic_read(&sk->sk_rmem_alloc)))
			time_to_ack = true;
```

程序读走数据以后，如果这次读把接收缓冲读空了、而且队列里有过小包（收到不满一个包的数据时就会置上 ICSK_ACK_PUSHED，位置见 §15.1 的表），就当场发确认，不等定时器。这一条对 §15.4 的结果要紧：server 一直在 read 里等数据，每读完一点就触发一次确认。

### §15.3 改的那一处

改的是 `tcp_nagle_check` 的开头：在不是初始网络命名空间的连接上，直接说"不用等"。

```diff
--- a/net/ipv4/tcp_output.c
+++ b/net/ipv4/tcp_output.c
@@ -2213,6 +2213,10 @@
 static bool tcp_nagle_check(bool partial, const struct tcp_sock *tp,
 			    int nonagle)
 {
+	/* tcp-lab 11: 在非初始网络命名空间里不做小包合并判断，有数据就发 */
+	if (!net_eq(sock_net(&tp->inet_conn.icsk_inet.sk), &init_net))
+		return false;
+
 	return partial &&
 		((nonagle & TCP_NAGLE_CORK) ||
 		 (!nonagle && tp->packets_out && tcp_minshall_check(tp)));
```

为什么改这一处就够：`tcp_nagle_check` 是"要不要等"的唯一判断，两个调用者（`tcp_nagle_test` 和 `tcp_mss_split_point`）都问它，改在这里，单包和大包的小尾巴两条路一起生效。`tcp_nagle_test` 手里只有 `tp`，没有 `sk`，所以补丁用 `tp` 里嵌着的 `sk` 取网络命名空间。

同一件事别处还有没有把关：`tcp_nagle_test` 里那几种直接放行本来就是"不等"，不用动。自动合并在 `tcp_push` 里，不在这个判断里，补丁不动它；实验里用 `net.ipv4.tcp_autocorking` 在 client 的命名空间里把它关掉，单独看 Nagle。`tcp_push` 在程序带 MSG_MORE 时把 `nonagle` 换成 CORK（`net/ipv4/tcp.c:780`），CORK 的判断也在 `tcp_nagle_check` 里，所以补丁让命名空间里的 CORK 也失效；实验没用 CORK，没有测这一条。多个包的大容器走的是 `tcp_tso_should_defer`，是另一处推迟发送，不动。接收方的延迟确认整个不动。

补丁里"只在不是初始网络命名空间的连接上生效"这一句，是因为实验在另建的网络命名空间里跑（网络命名空间：一台机器里互相隔开的几套网络，各有各的网卡、路由和连接表），虚拟机自己的 ssh 连接在初始命名空间里，不能受影响。

### §15.4 两种内核各跑一遍

搭法（做法见 §2.4）：client、router、server 三个命名空间，router 的两个出口各加 10 毫秒延迟，来回约 20 毫秒；没加丢包，没限速。client 每 100 微秒写 1 字节，共写 10000 次，约 1 秒写完，写完再等 1.5 秒才 close；server 一直在 read 里等数据，只读不回。client 一侧的初始拥塞窗口设成 1000，免得 20 毫秒里要发的上百个小包先被拥塞窗口挡住（iw10 那一轮除外）。抓包在 server 一侧的网卡上，每个包只抓 128 字节，用小脚本数 client 到 server 方向带数据的包。同一个脚本在每个内核上整套跑两遍，只有第一遍的各轮日志留了下来，第二遍只留了汇总。

一共七轮，每轮重搭命名空间：

| 轮 | Nagle | 自动合并 | server | 想看什么 |
|---|---|---|---|---|
| dflt | 开 | 开 | 正常 read | 默认状态 |
| noac | 开 | 关 | 正常 read | 只看 Nagle 加延迟确认 |
| nodelay | 关（TCP_NODELAY） | 开 | 正常 read | 只看自动合并 |
| nodelay_noac | 关 | 关 | 正常 read | 两处合并都去掉 |
| quickack | 开 | 关 | 每次 read 后设 TCP_QUICKACK | 去掉延迟确认 |
| dack_hold | 开 | 关 | accept 后 3 秒内不 read | 确认只能靠延迟确认定时器 |
| iw10 | 关 | 关 | 正常 read | 初始拥塞窗口保持默认 10，看窗口卡住的样子 |

步骤：

1. 每一轮先重搭三个命名空间，在 client 一侧设好自动合并的开关和初始拥塞窗口，起 server，在 server 一侧起 tcpdump。
2. client 每 100 微秒写 1 字节，写 10000 次；写到约 0.6 秒时，用 `ss -tin` 看这条连接的拥塞窗口和在途包数。
3. 写完收尾，读 client 一侧的 `TcpExtTCPAutoCorking` 计数，数 pcap 里的包数、线上字节、最大包负载、相邻包的间隔。
4. 七轮跑完，换内核再跑；每个内核各跑两遍。

![§15 实验：每 100 微秒写 1 字节](pics/05-11-nagle-exp.svg)

图上下两栏对着画同一套搭法：上栏没改的内核，client 在等确认的时候攒数据；下栏改过的内核，每次 write 立刻一个包。

结果（没改的内核是 7.0.0-lab00，改过的是 7.0.0-lab11；两遍的数用 / 隔开，第一个是第一遍，只有一个数的是两遍相同）：

| 量 | 没改的 7.0.0-lab00 | 改过的 7.0.0-lab11 |
|---|---|---|
| dflt 带数据的包数 | 48 / 47 | 10000 |
| noac 带数据的包数 | 46 / 46 | 10000 |
| quickack 带数据的包数 | 46 / 46 | 10000 |
| dack_hold 带数据的包数 | 29 | 10000 |
| nodelay、nodelay_noac 带数据的包数 | 10000 | 10000 |
| iw10 带数据的包数 | 9214 / 9177 | 9187 / 9206 |
| 线上字节：dflt；noac 和 quickack；dack_hold | 13168 / 13102；13036；11914 | 都是 670000 |
| 最大包负载（字节）：dflt、noac；dack_hold | 249 到 251；610 | 1 |
| 相邻两个数据包的间隔中位数：dflt、noac、quickack；dack_hold | 约 22 到 24 毫秒；约 20 毫秒 | 0.10 毫秒 |
| dack_hold 里 server 回的纯确认个数 | 32 | 53 |
| 各轮负载总字节；`TcpExtTCPAutoCorking` 计数；tcpdump 丢包 | 10000；0；0 | 10000；0；0 |

单个包线上占 67 字节：14 字节以太网头、20 字节 IP 头、20 字节 TCP 头、12 字节时间戳选项，加 1 字节数据；670000 就是 10000 乘 67。几个量只能说范围：没改的 dflt、noac、quickack 每遍包数差一两个，间隔中位数每遍不同；iw10 的包数两遍之间、两个内核之间都在 9177 到 9214 之间，差别是波动；写迟到的最大值每轮不同，从十几微秒到约 950 微秒，iw10 一轮是 16 到 18 毫秒。和时间有关的数，两台实验机有时同时在跑（§2.5），只看量级。

没改的内核 dflt 那一轮，写到一半时 client 一侧看到的连接状态（来自 base-dflt.log）：

```
ESTAB 0      310         10.0.1.2:38842     10.0.2.2:9000
	 cubic wscale:9,9 rto:223 rtt:22.278/1.364 mss:1448 pmtu:1500 rcvmss:536 advmss:1448 cwnd:1000 bytes_sent:5718 bytes_acked:5491 segs_out:30 segs_in:28 data_segs_out:28 send 519974863bps lastsnd:8 lastrcv:580 lastack:8 pacing_rate 1039920544bps delivery_rate 579048bps delivered:28 app_limited busy:580ms unacked:1 rcv_space:14480 rcv_ssthresh:64088 notsent:82 minrtt:20.005 snd_wnd:65536 rcv_wnd:64512
```

在途的只有 1 个包（`unacked:1`），还有 82 个字节攒着没发（`notsent:82`），写到 0.6 秒时一共发了 28 个带数据的包（`data_segs_out:28`）。改过的内核同一时刻（mod-dflt.log 同一位置）在途 200 个包（`unacked:200`），已经发了 5774 个带数据的包。

延迟确认单独看，要靠 dack_hold 那一轮。server 在 3 秒内不 read，确认只能靠内核的定时器，base-dack_hold.log 里 pcap 统计的包长分布是：

```
# dack_hold 包长 200 字节的包有 16 个
# dack_hold 包长 610 字节的包有 10 个
# dack_hold 包长 1 字节的包有 1 个
# dack_hold 包长 602 字节的包有 1 个
# dack_hold 包长 97 字节的包有 1 个
```

和预计对一下。预计是这样几条：

改过的内核预计关掉自动合并以后接近 10000 个 1 字节的包、线上约 67 万字节，实际 10000 个、670000 字节，对上了；预计改过的 dflt、noac 和没改的 nodelay、nodelay_noac 结果相同，也对上了，包数、字节数完全一样。预计每个 1 字节的包线上 67 字节，对上了。

没改的内核，预计 noac 约 27 个包、quickack 约 50 个、线上约 1.2 万到 1.3 万字节。实际 noac 46、quickack 46，线上约 1.3 万字节。字节量对上了，包数对不上：noac 比预计多，quickack 和 noac 没有差别。预计的依据是"每个小包要等 40 毫秒的延迟确认"，实际没有看到这个等待：包数说明每包大约隔一个往返加一点处理时间（相邻间隔约 22 到 24 毫秒）。原因，从源码和 dack_hold 那一轮推出来：server 一直在 read 里等，每读完一点就触发一次确认（上面 `__tcp_cleanup_rbuf` 那一段），延迟确认的定时器基本没用上。dack_hold 那一轮让 server 不 read，结果是 29 个包，包长是 16 个 200 字节、10 个 610 字节，另有 3 个零散的。写入速度是每毫秒 10 字节，200 字节对应约 20 毫秒的写入量，610 字节对应约 61 毫秒，也就是一个往返加约 40 毫秒；16 这个数和上面 16 个当场确认的名额在数上对得上，没有逐个包核对。这两个时间是从包长算出来的，日志里只留了间隔的中位数，没有逐个包的间隔。"noac 的确认是 read 触发的"这一点，是读源码条件得出的，没有用探针确认那一轮里就是这个分支发的确认，所以只能说解释得通，没有直接计数。

预计 nodelay 那一轮（自动合并开着）每 10 毫秒放出一个包、约 100 个包。实际 10000 个包，`TcpExtTCPAutoCorking` 是 0，也就是自动合并在这套搭法里一次都没触发。可能的原因是：router 的 IP 入口对收到的包调 `skb_orphan`（`net/ipv4/ip_input.c:544`），包一进 router 就放掉了 client 一侧对 `sk_wmem_alloc` 的占用，所以前面的包"还没走完"这一条不成立。这是读源码得出的，没有用探针验证。事先预计包要等 netem 的 10 毫秒才释放，和实测不符。所以改过的内核 dflt 那一轮其实没有任何自动合并在起作用，它和 noac 的结果一样不奇怪；"自动合并在默认设置下压住了小包"这件事，这套搭法没有看到。

iw10 预计包数明显少于 10000，实际约 9200，只少不到一成，两个内核一样。ss 里写到一半时拥塞窗口已经涨到 369（base-iw10.log）和 357（mod-iw10.log），在途 200 个包，窗口卡住的时间很短，包数少于 10000 是拥塞窗口的作用，和 Nagle 无关。

有两处要读清楚。第一，为什么改过的内核上有三轮没变。nodelay、nodelay_noac、iw10 这三轮 client 都设了 TCP_NODELAY，`nonagle` 已经是 OFF，`tcp_nagle_check` 里的 `!nonagle` 为假，没改的内核上这个判断本来就返回"不用等"，补丁的提前 return 没有改变任何结果。这是按源码条件读出来的，包数、字节数两边也完全一致。第二，dack_hold 里纯确认只有 32 和 53 个：server 不 read，10000 个小包只靠延迟确认定时器回确认，所以很少；这是接收方的行为，和发送方的 Nagle 判断无关。没改的 32 与 29 个数据包对应；改过的为什么正好是 53，没有查。

所有实验里发包的都是正常的程序和正常的连接，没有自己造包、改包。没有测到的是：对方一直不回确认或者回得很慢（超过 40 毫秒）时，Nagle 把数据压多久；丢包时 Nagle 和重发怎么配合；真实网络上的数。这套搭法来回只有 20 毫秒，不能直接当成真实网络上的数。

### §15.5 不这样做，还能怎么做

| 做法 | 代价，或者违反哪条硬条件 | 谁这么做过 |
|---|---|---|
| 去掉合并：有数据就发（这次实验做的） | 违反 C5·路上容量没人报：量到的是带数据的包从 46 到 48 个变成 10000 个，线上字节从约 1.3 万变成 67 万，约 51 倍；1 字节的数据带 66 字节的头。得到的是每个包马上发出，相邻包间隔 0.10 毫秒，对比没改的约 22 到 24 毫秒 | 7.0 里设了 TCP_NODELAY 的程序就是这样，是它自己要的 |
| 应用自己攒：把几次小写并成一次 write，或者用 MSG_MORE、TCP_CORK | 应用要自己知道合并的时机，没做的程序会直接发小包；内核里没有保护，每个程序都得做对（C8·一台机器上很多程序）。这次实验没有跑这一项，没有量到数 | 没有核对过出处 |
| 按时间合并：每个小包最多等固定的一小段时间再发 | 要多一个定时器，空闲连接上每个包都白等那一段；固定的时间对不同链路不合适（C3·延迟不可预知）。这次实验没有跑这一项，没有量到数 | Tymnet 在 1960 年代末用的是限速加定时器，小包先压住 200 到 500 毫秒（第四篇 §15.1） |

7.0 选的是按确认合并（Minshall 的改法），再在它前面加一层自动合并。付出的代价有两个：一是小包要等上一个小包被确认，量到的是没改的内核里相邻包间隔约 22 到 24 毫秒，比来回 20 毫秒略大；二是遇到对方的延迟确认，两边会互相等，这一点第三篇 §14 的实验量过，这次 server 一直在 read，没有再现。

### §15.6 和硬条件对一下

| 硬条件 | 在这个零件上的意思 | 源码里对付它的是哪一处 |
|---|---|---|
| C5·路上容量没人报 | 路上每个包的成本没人告诉发送方，所以发送方自己限制同时在路上的小包 | `tcp_nagle_check` 里"有包在路上、最近的小包还没被确认就等"（`net/ipv4/tcp_output.c:2218`） |
| C3·延迟不可预知 | 来回多久不知道，等多久不能事先定 | 用确认当节拍，不用固定定时器（同上）；接收方的等待长度 `ato` 随到包间隔调整（`net/ipv4/tcp_input.c:1039`） |
| C1·发包带上指纹 | 确认也是包，每个都花一个包的成本 | 当场确认以外的，挂延迟确认定时器（`net/ipv4/tcp_input.c:6168`） |

这一节可以带走的做法：用"上一个小包的确认"当节拍，决定数据攒多久，不用事先定一个固定时间，等待的长短自动跟着往返时间走。它出现在这一节 `tcp_nagle_check` 的第三个条件里。另一条：两层互相叠着的合并机制，要分别开关才看得清各自的作用；这一节用 noac、nodelay、nodelay_noac 三轮把它们拆开，才看到自动合并其实没起作用。

问题：连接这一层只管小的一头，数据攒成大包以后，是一个包一个包交给网卡，还是一趟交给网卡一大块？这是 §16 网卡一侧的合并和拆分的事。

## §16 网卡一侧的合并和拆分

先说结论：7.0 里 TCP 往下交的是一个装着几十个包数据的大容器，到最后一步才由网卡或者内核拆成 1448 字节一个；一个大容器装几个包，由连接记录里的一个算出来的数决定。这次把这个数改成 1：在另建的网络命名空间里，每个大容器发出去之前都要先被切成一个一个的包。传 16 GiB，没改的内核吞吐中位数约 113 Gbit/s，改过的约 6.8 Gbit/s。这一块不是八条硬条件里的哪一条，是机器变了；实验用的是虚拟网卡，没有真网卡来拆。

### §16.1 它在源码里是什么

网卡变快以后，每个包从上到下走一遍协议栈的花费不随包的大小变（第四篇 §16.2：不是八条里的哪一条，是机器变了）。要解决的是包太碎，所以 TCP 往下交数据时，让一个包的容器（sk_buff）里装好几个满包的数据，本节叫大容器，到交给网卡之前才拆。这件事在 7.0 里分成三步：攒大容器时定多大，发的时候定每个容器装几个包，最后一步决定谁来拆。下表是这三步用到的字段。

| 结构体 | 字段 | 文件和行号 | 是什么 |
|---|---|---|---|
| `struct sock` | `sk_gso_max_size` | `include/net/sock.h:518` | 这条连接最多造多大的容器，字节；建连接时由出口网卡口的上限减去头部预留算出（`net/core/sock.c:2649`） |
| `struct sock` | `sk_gso_max_segs` | `include/net/sock.h:517` | 出口网卡口接受的一个容器最多装几个包（`net/core/sock.c:2654` 写入） |
| `struct sock` | `sk_pacing_rate`、`sk_pacing_shift` | `include/net/sock.h:493`、`include/net/sock.h:522` | 估出来的发送速率（字节每秒）；速率右移几位当作一个容器的预算，初值 10（`net/core/sock.c:3753`） |
| `struct sock` | `sk_route_caps` | `include/net/sock.h:510` | 出口网卡口的功能位，建连接时抄来；TCP 连接再一律加上软件拆包的几位（`net/core/sock.c:2637`、`net/core/sock.c:2641`） |
| `struct tcp_sock` | `gso_segs` | `include/linux/tcp.h:212` | 攒大容器时缓存的"一个容器放几个满包" |
| `struct tcp_skb_cb` | `tcp_gso_segs`、`tcp_gso_size` | `include/net/tcp.h:1068`、`include/net/tcp.h:1069` | 写队列里这个容器装了几个包、每个包多长 |
| `struct skb_shared_info` | `gso_size`、`gso_segs` | `include/linux/skbuff.h:598`、`include/linux/skbuff.h:600` | 容器交给下层时带的标记：每段多长、一共几段（`net/ipv4/tcp_output.c:1682` 填写） |
| `struct net_device` | `gso_max_size`、`gso_ipv4_max_size`、`gso_max_segs` | `include/linux/netdevice.h:2127`、`include/linux/netdevice.h:2128`、`include/linux/netdevice.h:2129` | 网卡口声明的容器上限；日志里 `ip -d link` 报 `gso_max_size 65536`、`gso_max_segs 65535` |
| `struct netns_ipv4` | `sysctl_tcp_min_tso_segs`、`sysctl_tcp_tso_rtt_log` | `include/net/netns/ipv4.h:224`、`include/net/netns/ipv4.h:65` | 可调项：最少几个包一个容器，默认 2（`net/ipv4/tcp_ipv4.c:3564`）；往返时间右移几位，默认 9（`net/ipv4/tcp_ipv4.c:3565`） |

`struct sock` 里最直接的三个字段挨在一起，前两个是网卡口给的上限，第三个只管容器的协议类型：

源码 `include/net/sock.h:516-518`：

```c
	u16			sk_gso_type;
	u16			sk_gso_max_segs;
	unsigned int		sk_gso_max_size;
```

![§16 源码里的这条路](pics/05-12-tso-path.svg)

图从左到右：程序写数据，攒成大容器，发的时候决定每个容器装几个包（红色是这次改的数），最后一步决定谁来拆；下方是拆的两种位置。

### §16.2 顺着一条路读下来

先给调用链。write 以后数据先在 `tcp_sendmsg` 里攒成大容器，再由 `tcp_write_xmit` 一个一个发出去，经 IP 层到网卡口：

```
write(fd, buf, n)                           程序，系统调用
  tcp_sendmsg                               net/ipv4/tcp.c:1460
    tcp_sendmsg_locked                      net/ipv4/tcp.c:1130
      tcp_send_mss                          net/ipv4/tcp.c:995
        tcp_xmit_size_goal                  net/ipv4/tcp.c:971    （攒多大）
      tcp_push                              net/ipv4/tcp.c:751
        __tcp_push_pending_frames           net/ipv4/tcp_output.c:3237
          tcp_write_xmit                    net/ipv4/tcp_output.c:2966
            tcp_tso_segs                    net/ipv4/tcp_output.c:2255   （被改的数）
            tso_fragment                    net/ipv4/tcp_output.c:2379   （切开）
            __tcp_transmit_skb              net/ipv4/tcp_output.c:1512
              ip_queue_xmit                 net/ipv4/ip_output.c:546
                __dev_queue_xmit            net/core/dev.c:4760
                  validate_xmit_skb         net/core/dev.c:4019
                    tcp_gso_segment         net/ipv4/tcp_offload.c:133   （网卡口不接受大容器时才走）
                  veth_xmit                 drivers/net/veth.c:347
```

第一站，攒。每个新容器最多装多少字节，由 `tcp_xmit_size_goal` 定（`tcp_sendmsg_locked` 里 `copy = size_goal`，`net/ipv4/tcp.c:1281`）：

源码 `net/ipv4/tcp.c:980-990`：

```c
	/* Note : tcp_tso_autosize() will eventually split this later */
	new_size_goal = tcp_bound_to_half_wnd(tp, sk->sk_gso_max_size);

	/* We try hard to avoid divides here */
	size_goal = tp->gso_segs * mss_now;
	if (unlikely(new_size_goal < size_goal ||
		     new_size_goal >= size_goal + mss_now)) {
		tp->gso_segs = min_t(u16, new_size_goal / mss_now,
				     sk->sk_gso_max_segs);
		size_goal = tp->gso_segs * mss_now;
	}
```

因为每个包走一遍协议栈的花费不随大小变，要解决包太碎，所以先往大了攒：上限取网卡口给的 `sk_gso_max_size` 和对方见过的最大窗口的一半里小的那个，换成 MSS 的整数倍。注释写得直白：这里攒多大，后面由 `tcp_tso_autosize` 再切。实验里 `ip -d link` 报 `gso_max_size 65536`，线上抓到最大的包是 65160，正好是 45 乘 1448；65536 减 65160 是 376，只要头部预留（`MAX_TCP_HEADER` 加 1，`net/core/sock.c:2623`）不超过 376 字节，除以 1448 取整就是 45。`MAX_TCP_HEADER` 的确切值取决于编译配置，`sk_gso_max_size` 也没有在虚拟机里读出来，所以 45 是推算的，再拿 `tcp_tso_segs` 的返回值（平均 45）侧面核对。

第二站，发。`tcp_write_xmit` 每次进来先问 `tcp_tso_segs`：一个容器最多装几个包（`net/ipv4/tcp_output.c:2994`）。它里面调 `tcp_tso_autosize` 算大小：

源码 `net/ipv4/tcp_output.c:2241-2265`：

```c
	bytes = READ_ONCE(sk->sk_pacing_rate) >> READ_ONCE(sk->sk_pacing_shift);

	r = tcp_min_rtt(tcp_sk(sk)) >> READ_ONCE(sock_net(sk)->ipv4.sysctl_tcp_tso_rtt_log);
	if (r < BITS_PER_TYPE(sk->sk_gso_max_size))
		bytes += sk->sk_gso_max_size >> r;

	bytes = min_t(unsigned long, bytes, sk->sk_gso_max_size);

	return max_t(u32, bytes / mss_now, min_tso_segs);
}

/* Return the number of segments we want in the skb we are transmitting.
 * See if congestion control module wants to decide; otherwise, autosize.
 */
static u32 tcp_tso_segs(struct sock *sk, unsigned int mss_now)
{
	const struct tcp_congestion_ops *ca_ops = inet_csk(sk)->icsk_ca_ops;
	u32 min_tso, tso_segs;

	min_tso = ca_ops->min_tso_segs ?
			ca_ops->min_tso_segs(sk) :
			READ_ONCE(sock_net(sk)->ipv4.sysctl_tcp_min_tso_segs);

	tso_segs = tcp_tso_autosize(sk, mss_now, min_tso);
	return min_t(u32, tso_segs, sk->sk_gso_max_segs);
```

因为靠得近的对端丢了包很快能补，宁可发大块省 CPU；离得远的希望大约每毫秒来一个确认，容器就小一些（函数前的注释，`net/ipv4/tcp_output.c:2221-2233`）。要解决的是这个大小怎么随距离变，所以有了两项相加：发送速率右移 10 位，约是 1/1024 秒能发的字节数；再加最小往返时间项：往返时间的微秒数右移 9 位得 `r`，每 512 微秒 `r` 加 1，`r` 不到 32 就再加 `sk_gso_max_size >> r`。总数不超过 `sk_gso_max_size`，除以 MSS，最少 `min_tso_segs` 个。实验里 `ss` 报的最小往返时间是 0.002 到 0.005 毫秒（没改的内核），远小于 512 微秒，`r` 是 0，这一项就是整个上限，相加后被上限截断，所以每次都是 45：数到 8243 次调用，平均 45，直方图全在 32 到 64 这一档（`base-default.log`）。

`tcp_tso_segs` 再把这个数和拥塞算法、网卡口的限制合在一起：拥塞算法自己定了最少值（`min_tso_segs`）就用它，没有就用可调项；算出的个数再不超过网卡口给的 `sk_gso_max_segs`。被改的就是它的返回值。

第三站，用。`tcp_write_xmit` 在循环里每发一个容器，都先用这个数压一下本趟能发的包数：

源码 `net/ipv4/tcp_output.c:3019-3024`：

```c
		cwnd_quota = min(cwnd_quota, max_segs);
		missing_bytes = cwnd_quota * mss_now - skb->len;
		if (missing_bytes > 0)
			tcp_grow_skb(sk, skb, missing_bytes);

		tso_segs = tcp_set_skb_tso_segs(skb, mss_now);
```

`cwnd_quota` 是拥塞窗口还允许发的包数（§12）。压到不超过 `max_segs` 以后，如果这个容器比这么多个 MSS 还短，就把后面容器的数据并进来；已经更长就不动。接着按容器实际长度重算它装了几个包。再往下决定这一趟带走多长：

源码 `net/ipv4/tcp_output.c:3043-3051`：

```c
		limit = mss_now;
		if (tso_segs > 1 && !tcp_urg_mode(tp))
			limit = tcp_mss_split_point(sk, skb, mss_now,
						    cwnd_quota,
						    nonagle);

		if (skb->len > limit &&
		    unlikely(tso_fragment(sk, skb, limit, mss_now, gfp)))
			break;
```

`limit` 起初是一个 MSS；容器装的包数大于 1 时，`tcp_mss_split_point` 把它定成 `cwnd_quota` 个 MSS（`net/ipv4/tcp_output.c:2279` 把这个数乘以 MSS）。容器比 `limit` 长，就用 `tso_fragment` 从前面切下 `limit` 字节，先发这一段，剩下的留在写队列里下一圈再处理。`max_segs` 是 1 的时候，`cwnd_quota` 也被压成 1，`limit` 就是一个 MSS：每个大容器要这样一刀一刀切到只剩最后一个包。

第四站，切。`tso_fragment` 里真正动手的几行：

源码 `net/ipv4/tcp_output.c:2412-2417`：

```c
	skb_split(skb, buff, len);
	tcp_fragment_tstamp(skb, buff);

	/* Fix up tso_factor for both original and new SKB.  */
	tcp_set_skb_tso_segs(skb, mss_now);
	tcp_set_skb_tso_segs(buff, mss_now);
```

`skb_split` 在 `len` 处把容器断成两个，前一个留在原位马上发，新建的后一个插进写队列，两个都重算一遍包数（后面还有几行把新容器插进写队列）。它按页片段挪，不拷数据，但每切一次要分配一个新的容器，写队列里也多一条记录。`tso_fragment` 是静态函数，被编译器内联了，`bpftrace -l` 找不到它（两份 default 日志里列出符号的那一步只有标题行），所以实验改数 `skb_split`。`skb_split` 还有一个调用者 `tcp_fragment`（`net/ipv4/tcp_output.c:1879`），没改的内核里数到的约 100 次是两者合计，没有分开数。

第五站，最后一步。容器经 IP 层交给网卡口驱动之前，要过 `validate_xmit_skb`（调用在 `net/core/dev.c:4844`）：

源码 `net/core/dev.c:4036-4039`：

```c
	if (netif_needs_gso(skb, features)) {
		struct sk_buff *segs;

		segs = skb_gso_segment(skb, features);
```

`netif_needs_gso` 看这个网卡口的功能位接不接受这种大容器。不接受，`skb_gso_segment` 就在这里把它切成一串小包，调用的是 `tcp_gso_segment`；接受，原样交给驱动，让网卡硬件去切。这是第四篇 §16.3 讲的 2002 年 TSO 和 2006 年 GSO 在源码里的落点：真网卡上由硬件拆，没有硬件或者被 `ethtool -K` 关掉时，内核在这里拆。

关掉开关为什么不影响 TCP 这一侧：`sk_setup_caps` 在建连接时把出口网卡口的功能位抄进 `sk_route_caps`，TCP 连接再一律加上软件拆包的几位（`net/core/sock.c:2637`、`net/core/sock.c:2641`）。所以在 TCP 看来，tso 和 gso 开关关不关，容器大小的上限都照常设；关开关只改变上一段里的判断。日志对得上：off 设置里交给 `__tcp_transmit_skb` 的容器平均 60609 字节（8858 个），default 里是 61610 字节（8714 个），攒的大小没变（数来自 `base-summary.txt`）。`sk_route_caps` 里 TSO 那一位是不是真的保留，是读源码推的，没有在虚拟机里读出来。

第六站，veth 为什么不拆。实验机上的网卡口是 veth（虚拟网卡，成对出现，从一端发出的包直接进另一端的收包队列，没有硬件）。它声明自己接受软件拆包的那一组功能位：

源码 `drivers/net/veth.c:1727-1731`：

```c
#define VETH_FEATURES (NETIF_F_SG | NETIF_F_FRAGLIST | NETIF_F_HW_CSUM | \
		       NETIF_F_RXCSUM | NETIF_F_SCTP_CRC | NETIF_F_HIGHDMA | \
		       NETIF_F_GSO_SOFTWARE | NETIF_F_GSO_ENCAP_ALL | \
		       NETIF_F_HW_VLAN_CTAG_TX | NETIF_F_HW_VLAN_CTAG_RX | \
		       NETIF_F_HW_VLAN_STAG_TX | NETIF_F_HW_VLAN_STAG_RX )
```

`NETIF_F_GSO_SOFTWARE` 里有 TSO 那一位（定义在 `include/linux/netdev_features.h`）。所以 default 设置下，65160 字节的大容器原样进 `veth_xmit`，原样进对端的收包队列，接收方的 `tcp_v4_rcv` 一个大容器只处理一次。veth 创建时还把接收方向的合并（GRO）关了（`veth_disable_gro`），四个口的 `generic-receive-offload` 在日志里全是 off。也就是说，这台机器上没有任何一处在替内核拆包或者合包；下面结果里的"线上"，是在 client 的 eth0 上抓到的，是内核交给 veth 之前最后一次拆分之后的样子，不是真网线上的样子。

### §16.3 改的那一处

改掉的是 `tcp_tso_segs` 的返回值：在不是初始网络命名空间的连接上直接返回 1，不再按速率和往返时间算。

```diff
--- a/net/ipv4/tcp_output.c
+++ b/net/ipv4/tcp_output.c
@@ -2256,6 +2256,10 @@
 {
 	const struct tcp_congestion_ops *ca_ops = inet_csk(sk)->icsk_ca_ops;
 	u32 min_tso, tso_segs;
+
+	/* tcp-lab 12: 在非初始网络命名空间里，一趟只带一个包的数据 */
+	if (!net_eq(sock_net(sk), &init_net))
+		return 1;
 
 	min_tso = ca_ops->min_tso_segs ?
 			ca_ops->min_tso_segs(sk) :
```

为什么改这一处就够。`tcp_tso_segs` 的返回值只有两处在用：`tcp_write_xmit` 开头（`net/ipv4/tcp_output.c:2994`）和重发时的 `tcp_xmit_retransmit_queue`（`net/ipv4/tcp_output.c:3741`）。前者里它压 `cwnd_quota`（`net/ipv4/tcp_output.c:3019`），又传给 `tcp_tso_should_defer`；后者里它压本趟重发的包数（`net/ipv4/tcp_output.c:3760`）。三处一起变成 1。

同一件事别处有没有把关。`tcp_xmit_size_goal`（攒大容器）不看 `tcp_tso_segs`，所以没有改：这正是实验要看的，容器照样攒到 64 KB，发的时候每个都要再切一遍。要是连攒的大小也改小，就变成"一开始就攒小容器"，和关掉网卡口 tso 开关之后的路不是一回事，前面的 60609 字节就是证据。`sk_gso_max_segs` 也没有改，`tcp_tso_segs` 最后一行还要拿它取小。`tcp_tso_should_defer` 是决定要不要等一等凑大容器的，`max_segs` 为 1 时，只要窗口和拥塞窗口各放得下一个 MSS，它的判断（`net/ipv4/tcp_output.c:2469`）就直接发，不再推迟；这是读源码的结论，没有单独验证。补丁里"只在不是初始网络命名空间的连接上生效"这一句，是因为实验用另建的网络命名空间当 client、router、server 三台机器（网络命名空间：一台机器里互相隔开的几套网络，各有各的网卡、路由和连接表），虚拟机自己的 ssh 连接在初始命名空间里，不能被拖慢。代价是命名空间里的所有连接都受影响，包括 server 一侧；这次实验里 server 只收不发，没有影响。

### §16.4 两种内核各跑一遍

搭法（§2.4）：三个命名空间 client、router、server，两对 veth，没有延迟、没有丢包、没有限速，因为这次要看的是 CPU 花在哪，不是网络上的事。client 的发送进程固定在 CPU0，server 的接收进程固定在 CPU1。每种内核各跑两种网卡设置：default（四个网卡口 tso 和 gso 开、gro 关）和 off（四个口 tso、gso、gro 全关）。

步骤：

1. 搭好三个命名空间，按设置开关网卡口，用 `ethtool -k` 把四个口的开关记进日志。
2. 计时：client 的程序往 server 传 16 GiB（最多 30 秒），每种设置 3 次，记用时、全机 CPU（`/proc/stat`）、两个进程自己的内核态时间。
3. 计数：用 bpftrace 数函数被调了几次，传 512 MiB；同时读 client eth0 发出的包数和 server eth0 收到的包数。
4. 抓包：在 client 的 eth0 上用 tcpdump 抓带数据的包，取最后 1000 个看 `length`；同时每 0.1 秒用 `ss` 记一次最小往返时间。
5. 两种内核各把整套跑两遍，所以计时每格有 6 个值，次数类的量每格有 2 个值。

![§16 实验：同一份数据，在哪里被拆、被拆几次](pics/05-12-tso-exp.svg)

图上两个内核各画两条路，对着看：每条路上标出大容器在哪里被切开，以及量到的包长和次数。

结果（没改的内核是 7.0.0-lab00，改过的是 7.0.0-lab12；吞吐和 CPU 是 6 个值的中位数，括号里是最小到最大；次数类的量是 512 MiB 那一遍的值，写成第一遍 / 第二遍）：

| 量 | 没改 lab00，default | 没改 lab00，off | 改过 lab12，default | 改过 lab12，off |
|---|---|---|---|---|
| 吞吐，Gbit/s | 113（88 到 137） | 22.2（16.9 到 22.8） | 6.8（6.6 到 7.2） | 6.9（6.1 到 7.3） |
| 全机 CPU，毫秒每 GiB | 152（121 到 184） | 560（541 到 719） | 2291（2131 到 2344） | 2297（2129 到 2540） |
| 发送进程内核态，秒（传 16 GiB） | 1.25（0.99 到 1.55） | 6.18（6.01 到 8.10） | 20.2（19.0 到 20.7） | 20.0（18.8 到 22.5） |
| 线上包长，平均 / 最大，字节 | 61671 / 65160 | 1448 / 1448 | 1446 / 1448 | 1446 / 1448 |
| 交给 `__tcp_transmit_skb` 的容器数 | 8714 / 8721 | 8858 / 9014 | 371204 / 371204 | 371204 / 371204 |
| client eth0 发出的包数 | 8714 / 8721 | 371251 / 371313 | 371204 / 371204 | 371204 / 371204 |
| `tcp_tso_segs` 的返回值 | 平均 45，全在 32 到 64 一档 | 平均 45 | 全是 1 | 全是 1 |
| 每趟 `tcp_write_xmit` 发几个容器 | 1.06 / 1.06（8243 / 8249 趟） | 1.17 / 1.19（7590 / 7591 趟） | 2.7 / 3.2（136815 / 114810 趟） | 1.4 / 3.4（259184 / 107735 趟） |
| `skb_split` 调用次数 | 93 / 102 | 612 / 599 | 366025 / 365455 | 368674 / 365554 |
| `tcp_v4_rcv` 调用次数（全机） | 13543 / 15648 | 386990 / 388566 | 525307 / 502732 | 518530 / 522941 |
| server 一侧收数据的 `tcp_rcv_established` 次数 | 7322 / 8092 | 273816 / 253204 | 364517 / 350511 | 364314 / 361095 |
| client eth0 收到的包数（基本是确认） | 4829 / 6927 | 15739 / 17253 | 154103 / 131528 | 147326 / 151737 |

吞吐、CPU 和内核态时间只看量级和范围：两台实验机有时同时在跑，共用这台电脑的 CPU。没改的 default 第一遍三次吞吐是 88 到 92 Gbit/s，第二遍是 134 到 137 Gbit/s，同一版脚本，原因没有查清；没改的 off 里也有一两次掉到 17 Gbit/s，改过的内核几乎没有这种波动。计数那一遍用了 `fentry`，有开销，所以那一遍的用时不拿来比吞吐。

原始行，来自 `base-default.log`（没改的 default）：抓包的最后一行，和 bpftrace 输出里最要紧的几行：

```
15:37:29.040717 IP 10.0.1.2.49570 > 10.0.2.2.9000: Flags [P.], seq 196865632:196930792, ack 1, win 126, options [nop,nop,TS val 936948057 ecr 3136981943], length 65160
@client_xmit: 8714
@skb_split: 93
@tso_segs_stats: { .count = 8243, .average = 45, .total = 370935 }
```

来自 `mod-default.log`（改过的 default），同样的几行：

```
15:40:21.384150 IP 10.0.1.2.51088 > 10.0.2.2.9000: Flags [.], seq 4337656:4339104, ack 1, win 126, options [nop,nop,TS val 2458106398 ecr 1284911052], length 1448
@client_xmit: 371204
@skb_split: 366025
@tso_segs_stats: { .count = 136815, .average = 1, .total = 136815 }
```

量到的到底是什么。这是 veth，没有真网卡来拆包。default 设置下 tso 开着，只是 veth 声明接受大容器，65160 字节的容器原样穿过两对 veth，没有任何东西拆它；线上的 65160 是内核交给 veth 之前的样子。真网卡会把这样的容器拆成 1448 字节一个再上线，这一步这台机器上没有，所以硬件拆要多少 CPU、拆得多快，这一节没有测到。off 设置下是内核在 `validate_xmit_skb` 里用软件拆，所以没改 default 对没改 off 的 113 对 22.2 Gbit/s，是"没人拆"对"内核软件拆"的差，不是"硬件拆"对"软件拆"的差，这台机器上做不到后者。GRO 全程关着，所以接收一侧只测到了包数多少对接收方 TCP 的影响，没有测接收时的合并。发包的都是正常的程序和正常的连接，没有自己造包、改包，所以也没有测网卡或者对端收到不合规矩的大容器时怎么办。

和预计对一下。预计是事先从源码推的，没有量过。对上的：没改的 default 里 `tcp_tso_segs` 返回 45，线上是 65160 字节（45 乘 1448）的大容器，没被 veth 拆。改过的内核里返回值全是 1，线上每个包最大 1448 字节；client eth0 发出 371204 个包，预计约 370768 个（536870912 除以 1448），对得上（多出 436 个，是什么包没有查）。`skb_split` 约 36.6 万次，约等于包数，说明每个大容器被一个包一个包地切。接收方的 `tcp_v4_rcv` 比没改的 default 多 32 到 39 倍，server 一侧收数据的 `tcp_rcv_established` 多 43 到 50 倍，预计是 40 多倍。吞吐低、CPU 高的次序也对上：2291 对 560 对 152 毫秒每 GiB，改过的比没改的 off 高约 4 倍，没改的 off 比没改的 default 高约 3.7 倍。预计改过的 default 和没改的 off 线上的包一样大、切的地方不同，也对上：没改的 off 里 `tcp_gso_segment` 一次切一个容器（8759 / 8848 次，容器数是 8858 / 9014），`skb_split` 只有几百次；改过的内核里 `skb_split` 36 万次，`tcp_gso_segment` 没被调用，因为到网卡口时已经是 1448 字节的包。预计里写的"每个容器切 44 刀"没法直接核：`tso_fragment` 数不到，只能用 `skb_split` 次数约等于包数来侧面说明，没有按每个容器数过。

对不上的，或者预计里没有的。第一，改过的内核没有"一趟只发一个包"。`tcp_write_xmit` 平均每趟发 1.4 到 3.4 个容器，每个容器 1 个包，趟数是 10.8 万到 25.9 万次（off 那一组两遍差一倍多），总共仍是 37 万个包。`tcp_tso_segs` 返回 1 管的是每个容器里装几个包，不是每趟发几个容器；每趟为什么停在这几个上，没有查清。

第二，没改的 default 里 server 一侧 `tcp_rcv_established` 预计至少 8240 次，实际 7322 和 8092，比容器数（8714、8721）略少，原因没有查清。没改的 off 里这个次数（273816、253204）也少于包数（371251、371313），改过的内核略少于 37.1 万；也没有查清。

第三，client 收到的确认数。预计没改的 default 是一个容器一个确认（约 8700），其余是每两个满包一个（约 18.5 万）。实际没改的 default 只有 4829 和 6927，没改的 off 是 15739 和 17253，改过的是 13 万到 15 万，都少于预计，原因没有查清。

### §16.5 不这样做，还能怎么做

| 做法 | 代价，或者违反哪条硬条件 | 谁这么做过 |
|---|---|---|
| 把它去掉：每个容器只装一个包（这次实验做的） | 不违反八条里的任何一条，代价是每个包都要各走一遍协议栈。量到的：容器数从 8714 / 8721 变成 371204，传 16 GiB 吞吐中位数 113 变成 6.8 Gbit/s，全机 CPU 152 变成 2291 毫秒每 GiB | 2002 年 2.5.33 以前就是每个包一个容器（第四篇 §16.1、§16.3） |
| 容器照样攒大，到最后一步再拆；网卡能拆就交给网卡，不能拆内核在 `validate_xmit_skb` 里拆（7.0 的做法） | 软件拆要给每个小包分配容器、拷头部，比硬件拆贵；但整个容器只走一遍 TCP 和 IP。这台机器上量到的是内核软件拆这一档：22.2 Gbit/s，560 毫秒每 GiB；硬件拆那一档没有量到 | Linux：2002 年 2.5.33 的 TSO，2006 年 2.6.18 的 GSO（第四篇 §16.3） |
| 把包本身做大，包数就少了：提高 MTU，或者让容器超过 64 KB | 提高 MTU 要路径上每一跳都支持，而路径 MTU 没人报，违反 C5·路上容量没人报，所以只能在自己能控制的网络里用。这次实验没有跑，没有量到数 | 7.0 的源码允许 TCP 在网卡口上限大于 65536 时用更大的容器（`net/core/sock.c:2620`）；2022 年的 BIG TCP（第四篇 §16.3）；谁在用没有核对过出处 |

7.0 选的是第二种。付出的代价是：软件拆比硬件拆贵，网卡口不接受大容器时，每个包要在内核里多分配一次；以及攒的大小和发的粒度要分成两个数来管，改发的那个数，容器照样攒大，发的时候每个都要再切一遍，这就是这次实验量到的。

### §16.6 和硬条件对一下

| 硬条件 | 在这个零件上的意思 | 源码里对付它的是哪一处 |
|---|---|---|
| 不是八条里的哪一条，是机器变了 | 网卡变快，每个包走一遍协议栈的花费不随大小变，所以包要少、容器要大 | `tcp_xmit_size_goal` 攒大容器（`net/ipv4/tcp.c:971`）；`tcp_tso_segs` 定每个容器装几个包（`net/ipv4/tcp_output.c:2255`）；`validate_xmit_skb` 里最后一步拆（`net/core/dev.c:4036`） |
| C5·路上容量没人报 | 一个包最大多长（MSS）只能在建连接时由两端交换得到，路径上的 MTU 没人通知，把包本身做大这条路走不远，只好把大块留在协议栈里、最后一步才拆。这是从源码和第四篇推的，实验没有测 | 容器按 MSS 的整数倍装（`net/ipv4/tcp.c:984`），没有单独的一处 |

这一节可以带走的做法：把"攒多大"和"发的时候一个多大"分成两个数，各自由不同的限制决定，再让最后一步看下层接不接受大块，不接受就在那里拆。它出现在这一节的两处：`tcp_xmit_size_goal` 和 `tcp_tso_segs` 是两个数，所以只改后者，容器照样攒大；`validate_xmit_skb` 里的判断让网卡口能不能拆这件事不影响上面的 TCP，实验里 off 设置下 TCP 交下来的容器大小没变就是这个缘故。

问题：十二处改动各自量到的数，放在一起看，哪几处坏得最重、坏在哪一种负载上？这是 §17 的事。

## §17 十二处改动的结果放在一起看

先说结论：十二个改过的内核都能开机，都把各自的实验跑完了，没有一个当场崩。坏法分三种。两处是结果错了，或者停住不动：§5 丢了数据，§14 停住以后等了 240 秒也没恢复。五处是一条连接或者一种活占掉了大家共用的东西：§8 占 CPU，§9、§10、§13 占内存，§12 占路。另外五处结果是对的，只是多花了时间或者多发了包：§6、§7、§11、§15、§16。每一种坏法都只在一种特定的负载下才出现；§3 那一趟 echo 只有 10 个包，除了待办队列用到 4 次，其余十一处的判断一次也没触发。

![十二处改动的结果放在一起](pics/05-17-summary.svg)

这张图把十二处按位置标在数据走的那条路上。卡片的颜色是坏法，卡片里上下两个数是没改的内核和改过的内核，右上角的小标签是去掉这一道以后，后面有没有别的东西接住。

### §17.1 十二处按坏法分三组

每行的两个数取自 §4.1，倍数是拿这两个数算的。和时间有关的倍数只能看量级（§2.5）。

第一组：结果错了，或者停住不动。

| 节 | 去掉的是什么 | 在什么负载下 | 没改的内核 | 改过的内核 |
|---|---|---|---|---|
| §5 | close 以后留下连接记录，把没发完的发完 | client 写完 2097152 字节马上 close，server 读得慢 | server 读满 2097152 字节 | server 只读到 14480 字节，然后读到连接被重置；线上 0 个 FIN、6 个 RST |
| §14 | 对方窗口是 0 时的询问定时器 | 对方先不读，再开始读，但说"窗口开了"的那个包被丢 | 询问 3 到 4 次，4194304 字节写完 | 停在 524288 字节，240 秒没有动静，也没有断开 |

第二组：一条连接或者一种活，占掉了大家共用的东西。

| 节 | 去掉的是什么 | 在什么负载下 | 没改的内核 | 改过的内核 | 占掉的是什么 |
|---|---|---|---|---|---|
| §8 | 一次软中断收多少包、收多久的上限 | 往一个 CPU 的收包队列灌 6 秒，队列一直不空 | 同一个 CPU 上的程序最晚晚醒 12.3 毫秒 | 6002 毫秒，约 490 倍 | CPU |
| §9 | 待办队列的字节上限 | 程序占着连接记录 8 秒，对方一直发 | 待办最大约 100 到 118 KB，丢 1844 到 1845 个包 | 约 2.85 MB，约 27 倍上限，丢 0 个 | 内存 |
| §10 | 握完等 accept 的队列的上限 | listen 给 8，程序不 accept，对方发起 20000 条连接 | 队列里 9 条 | 20000 条 | 内存 |
| §13 | 每条连接的发送缓冲区上限 | 对方一个字节都不读，程序一直 write | 收下 509480 字节以后 write 卡住 | 收下 1610612736 字节（脚本自己停的），全机 TCP 内存 400794 页，是全机上限的 4.4 倍 | 内存 |
| §12 | 发新数据之前看拥塞窗口 | 10 Mbit 的窄路上传 20 MB | 用时 16.8 秒，窄路丢 15 到 16 个包 | 约 46 秒，丢约 9300 个，约 600 倍 | 路 |

第三组：结果是对的，多花了时间或者多发了包。

| 节 | 去掉的是什么 | 在什么负载下 | 没改的内核 | 改过的内核 | 差多少 |
|---|---|---|---|---|---|
| §6 | 用四个数一起算连接表的格子 | 20000 条连接连到同一个端口 | 一来一回 25.6 微秒，链长 1 到 4 | 1176 微秒，链长 20000 | 约 46 倍 |
| §16 | 一个大容器装几十个包 | 传 16 GiB | 113 Gbit/s | 6.8 Gbit/s | 约十六分之一 |
| §15 | 小包合并的判断 | 每 100 微秒写 1 字节，共 10000 次 | 46 到 48 个包，线上约 13000 字节 | 10000 个包，线上 670000 字节 | 包数约 210 倍，字节约 51 倍 |
| §7 | 底稿和发出去的副本共用数据 | 传 16 GiB | 1.05 秒 | 2.26 秒 | 约 2.2 倍 |
| §11 | 从确认里判断丢包 | 1% 丢包下传 20 MiB | 26 到 27 秒，超时 0 次 | 35.5 到 36.7 秒，超时 75 到 79 次 | 多约三分之一 |

三组的分法有两处要说明。§12 量到的是这条连接自己变慢、窄路上丢的包多了约 600 倍；同一条路上别的连接受多大影响，这次没有测，把它归进"占路"是从丢包数推的。§9 的 2.85 MB 是发送方手里那个窗口的大小，发送方是守规矩的普通连接；不守窗口的发送方能把它灌到多大，没有测（§2.5 第 6 条）。

### §17.2 三种坏法，各坏在哪一种负载上

第一组的两处，共同点是这个零件管的是"对错"，不是"快慢"。§5 的连接记录留下来，是为了替已经 close 的程序把数据发完；去掉以后，client 的程序 write 都成功返回、已经 close 了，对方的程序却只读到 2097152 字节里的 14480 字节。§14 的询问定时器，在窗口通知丢了以后，是这次实验里唯一会让连接再动一下的东西；去掉以后两端都在等对方，观察的 240 秒里连接没有报错，也没有断开。这两处在平常的负载下都看不出来：§5 要 close 时还有数据没发完，§14 要对方先停读、而且那一个通知包正好丢掉。

第二组的五处，共同点是去掉的都是一个上限，被占掉的是大家共用的 CPU、内存或者路。受影响的不只是这条连接自己：§8 里晚醒的是同一个 CPU 上一个和收包无关的程序；§13 里全机 TCP 内存超过上限以后，别的连接要借内存也可能借不到（读源码得出的，没有观察到，§13.3）；§12 对同一条路上别的连接的影响没有测。这五处都要有一方不配合才出现：§8 要有人一直灌包，§9 要程序占着记录不放，§10 要程序不 accept，§13 要对方不读，§12 要路比发送方窄。

第三组的五处，共同点是去掉的是一个省工的办法，或者两条路里比较快的那一条。数据都到了、都对，多花的是 CPU、包数或者时间。这一组差得最多的是 §6（约 46 倍）和 §15（包数约 210 倍），差得最少的是 §11（多约三分之一）；§11 差得少，是因为后面还有重发定时器接着，见下一小节。这一组也要到一定的量才看得出来：§6 在 1000 条连接时一来一回是 43.7 对 27.0 微秒，20000 条才到约 46 倍；§15 只在每次写得很小的时候出现；§7 和 §16 要传得多。

按"哪几处坏得最重"排：第一组最重，因为结果不对，而且程序得不到通知；第二组其次，坏在别人身上；第三组最轻。这个次序是按后果的性质排的，不是按倍数排的。

### §17.3 去掉一道以后，后面还有没有东西接住

十二处里，后面有东西完全接住的只有 §11；接住一部分的有 §9、§10、§13；没有接住的有六处（§5、§6、§8、§12、§14、§15）；另外两处（§7、§16）去掉的不是一道把关，谈不上接住。

| 节 | 去掉的那一道 | 后面还有什么 | 实验里它接住了没有 |
|---|---|---|---|
| §5 | close 时留下连接记录 | 没有。孤儿数上限和 `tcp_fin_timeout` 只在孤儿出现以后才起作用 | 没有 |
| §6 | 用四个数算格子 | 记录上存着的哈希值，沿链时先比它；它只是预筛 | 没有：一格里的哈希值全相等，20000 条每条都要比 |
| §7 | 底稿和副本共用数据 | 这一处不是把关，是省一次拷贝 | 不适用 |
| §8 | 里层 300 个包或 2 个滴答 | 外层 2 毫秒或 10 次，超了交给 ksoftirqd | 没有：外层要等 `net_rx_action` 返回才数，改过以后队列不空就不返回，队列一直满的那一组里 ksoftirqd/2 的 CPU 时间增量是 0。没改的内核里管住收包的正是外层：300 个包的判断 11 遍一次也没触发 |
| §9 | 待办队列的字节上限 | 接收队列那一关；发送方守着对方通告的窗口 | 一部分：待办涨到约 2.85 MB 停下，是发送方的窗口那么大；放锁时多出来的包在接收队列被丢（`TcpExtTCPOFODrop` 从 2 到 4 变成 125 到 128），重发数没少 |
| §10 | 握完等 accept 的队列的上限 | 握到一半的队列的上限 | 一部分：一下子全发、关掉 syncookie 时队列只到 942 和 833 条；syncookie 开着是 19120 和 18693 条；每 25 毫秒发 8 条是 20000 条 |
| §11 | 从确认里判断丢包 | 重发定时器 | 接住了：20 MiB 都传完，重发的 123 段里 75 到 79 段是定时器到点发的，44 到 48 段是超时以后靠确认补的 |
| §12 | 发新数据之前看拥塞窗口 | 发送缓冲区上限、对方窗口；重发那条路仍然看拥塞窗口 | 没有：默认参数下发送缓冲区约合 440 个包，窄路在途约 86 个包就开始丢 |
| §13 | 每条连接的发送缓冲区上限 | 全机 TCP 内存的三档 | 一部分：一条连接一直 write 的那一组没接住，全机上限调到 24576 页也一样；八条连接各把自己的上限定得很大的那一组，两种内核都停在压力线附近 |
| §14 | 零窗口询问定时器 | 这次没有找到 | 没有：观察的 240 秒里 client 没有任何动静 |
| §15 | 小包合并的判断 | 内核自己的自动合并 | 没有：自动合并的计数是 0，在这套搭法里一次也没触发 |
| §16 | 一个大容器装几十个包 | 这一处不是把关，是省工 | 不适用 |

从这张表读出来的两件事。

第一，后面那一道管不管用，要看它是不是靠前面那一道在前面挡着。§13 的全机上限只拒绝还没到自己上限的连接（§13.2 第四站后面用实验里的数走了两遍）；§8 的外层要等里层返回才轮得到；这两处都是前一道去掉，后一道就跟着不起作用。§11 的定时器不靠前一道，自己到点就做，所以接得住。

第二，接住不等于没有代价。§11 多用了约三分之一的时间；§9 的丢包只是换了地方，重发数一样；§10 接住的那两组，靠的是握到一半的队列也有上限，慢慢发的那一组照样到了 20000 条。

### §17.4 和预计对不上的八处

动手之前每个实验都先写了预计（§2.4）。十二处里八处有对不上的地方，下面列在一起；查到原因的写原因，没查到的写没查清。

| 节 | 预计 | 实际 | 原因 |
|---|---|---|---|
| §7 | 吞吐降一成到三成 | 降约 54%（131 到 60.8 Gbit/s） | 没查清。只量到发送进程的系统态多了约 1.2 秒 |
| §8 | 没改的内核晚醒最大 2 到 3 毫秒 | 5.4 到 52.6 毫秒 | 没查清。很可能是 ksoftirqd/2 和被测的程序在调度器里轮流，没有用调度跟踪证实 |
| §9 | 改过的内核不丢包，发送方不用重发 | 重发数差不多（1902 到 2053 对 1876 到 2115） | 查到了：包在放锁时进接收队列，接收缓冲区只有 8192 字节，后面的包在那一关被丢 |
| §11 | 用时是没改的几倍（30 到 70 秒） | 约 36 秒，多约三分之一 | 查到一部分：不是每次超时都白等一整个超时，44 到 48 段是超时以后靠确认补的 |
| §12 | 默认参数那一组看不出明显差别 | 两遍里一遍 58.8 秒，一遍 100 秒没传完（没改的是 16.8 秒） | 查到了：发送缓冲区上限 635904 字节，约合 440 个包，远大于窄路开始丢包的约 86 个，拦不住 |
| §13 | 八条连接那一组停在全机上限附近 | 停在压力线附近（60792 到 60968 页，压力线 60758） | 没查清。有一个从源码推的解释，没有验证（§13.4） |
| §15 | 关掉延迟确认以后包数明显变多（约 27 对约 50） | 一样，都是 46 个 | 查到一部分：server 一直在 read 里等，每读一次就回一次确认，延迟确认的定时器基本没用上；这是从源码和另一轮实验推的 |
| §16 | 改过的内核每趟只发一个包 | 每趟发 1.4 到 3.4 个容器，每个容器 1 个包 | 没查清。改的那个数管的是一个容器装几个包，不是一趟发几个容器 |

八处里，预计偏在哪一边没有规律：§7、§12 实际比预计坏，§11 实际比预计好，§9、§15 是预计漏掉了另一处在起作用。查到原因或者有线索的五处（§8、§9、§11、§12、§15）来历相同：预计是照着被改的那一处源码推的，没有把它前后还有哪几处在起作用算进去。其余三处没查清。

各实验目录里的 `RESULT.md` 是跑完当时记的。写正文时逐个和日志对过，有几处数字或说法和日志对不上，正文用的是日志里的数，那几份 `RESULT.md` 的末尾各加了一段"核对时发现的出入"，原文没有改。

### §17.5 可以带走的做法，放在一起

各节末尾各写了一两条，这里按用处归成五类。最后一栏是这次实验里量到的；没有单独量的，写没有量。

| 类 | 做法 | 出现在哪 | 这次量到了什么 |
|---|---|---|---|
| 状态放在哪，谁能碰 | "谁用它"和"它存不存在"分成两个对象，用引用计数连起来，最后一个放手的才销毁 | §5 的 socket 和连接记录；§7 的底稿和副本共用一块数据 | §5 去掉以后 2097152 字节只到 14480；§7 改成各带一份，用时 1.05 到 2.26 秒 |
| | 读的人不拿锁，拿到以后先加引用再核对一遍 | §6 的 `__inet_lookup_established` | 没有量 |
| | 程序占着的时候先排队，放手时补做；补做时先把整条链摘下来，再放锁逐个处理 | §9 的待办队列和 `__release_sock` | §3 里 10 个包有 4 个走了这条路；摘链这一步没有单独量 |
| | 算哈希时混进一个开机随机取的数，外面的人造不出冲突 | §6 的 `inet_ehashfn` | 没有量；量到的是所有连接落进同一格以后慢约 46 倍 |
| 上限怎么设 | 一批活分成一轮一轮做，每轮有按量或按时间的上限，超了交给外面一层去排队 | §8 的两层上限 | 去掉里层并让它不返回：晚醒 12.3 到 6002 毫秒 |
| | 前后两个排队的地方合起来只设一个字节上限 | §9 的 `sk_rcvqueues_full` | 上限 104960 字节；去掉以后约 2.85 MB |
| | "收下"和"交给应用"分成两道，各有上限，满了就丢并计数，让对方过一会儿重试；真正放进去的那一刻再判一次 | §10 的两个队列 | 队列停在 9；去掉以后 20000 |
| | 容量没人报的时候，发送端留一个自己调的在途上限，确认回来才涨，出事就压下去 | §12 的拥塞窗口 | 窄路丢包 15 到 16 个；去掉以后约 9300 个 |
| | 共用的资源两道把关，一道管单个，一道管全体；要看清第二道是不是靠第一道在前面挡着 | §13 的发送缓冲区上限和全机上限 | 第一道去掉，全机内存到上限的 4.4 倍 |
| | 上限不写死，按当前的传输能力算，再设一个管理员能改的最大值 | §13 的 `tcp_sndbuf_expand` | 没改的内核里上限从 16384 自己长到 373248 |
| 消息会丢，延迟不知道 | 判断"丢了"用两种互相补的信息，一种数个数，一种看时间，再留一个只靠时间的兜底 | §11 的 RACK 和重发定时器 | 两条路都在：超时 0 次；只剩兜底：超时 75 到 79 次，用时多约三分之一 |
| | 通知可能丢、通知方又不重发的地方，由等的一方按退避的间隔主动去问 | §14 的零窗口询问 | 询问 3 到 4 次写完；去掉以后 240 秒不动 |
| | 几件事共用一个定时器，用一个字段记这次做哪一件，装新的就顶掉旧的 | §14 的 `icsk_pending` | 没有量 |
| | 用"上一个小包的确认"当节拍决定攒多久，不事先定一个固定时间 | §15 的 `tcp_nagle_check` | 46 到 48 个包对 10000 个包 |
| 省工 | 按要改的范围选拷多少：只加头就只拷头，要改数据才整份拷 | §7 的 `__tcp_transmit_skb` 三支 | 三种拷贝没有分别量 |
| | "攒多大"和"发的时候一个多大"分成两个数，最后一步看下层接不接受大块，不接受就在那里拆 | §16 的 `tcp_xmit_size_goal`、`tcp_tso_segs`、`validate_xmit_skb` | 113 对 6.8 Gbit/s；关掉网卡口的开关，TCP 攒的容器大小没变（61610 对 60609 字节） |
| 动一道保护之前 | 先量它有没有真的起作用 | §8 的 300 个包 | 没改的内核里 `time_squeeze` 的增量 11 遍全是 0 |
| | 把所有"默认它一定通过"的后续断言一起找出来 | §12 补丁的第二处 | 读源码发现的；没有试过不加第二处会怎样 |
| | 两层叠着的机制，要分别开关才看得清各自的作用 | §15 的 Nagle 和自动合并 | 拆开以后看到自动合并的计数是 0 |

问题：这些做法各自对付的是八条硬条件里的哪一条，有没有哪一条硬条件在源码里找不到对应的地方？这是 §18 的事。

## §18 约束回扣

先说结论：八条硬条件在 7.0 的源码里都指得到具体的行。十二处改动里，主要对着 C8·一台机器上很多程序的有四处，对着 C4·对方能收多少只有对方知道、C5·路上容量没人报、C1·发包带上指纹的各两处，对着 C7·进程不一定在场的一处，还有一处（§16）不是八条里的哪一条。C7·进程不一定在场虽然只有一处是主要对着它改的，却在八节里都出现，是出现得最多的一条。C2·到的次序不保证和 C6·两端只能靠包对齐状态没有哪一处是专门对着改的：前一条这次没有量到任何数，后一条只在 §5 和 §10 的结果里看到了它的后果。

### §18.1 按零件看：十二处各对着哪几条

"主要对着"取自各节"先说结论"的最后一句，"也碰到"取自各节的"和硬条件对一下"。

| 节 | 零件 | 主要对着 | 也碰到 | 去掉以后量到了什么 |
|---|---|---|---|---|
| §5 | 两个对象 | C7·进程不一定在场 | C8·一台机器上很多程序、C6·两端只能靠包对齐状态 | server 只读到 2097152 字节里的 14480 字节 |
| §6 | 包找连接记录 | C8·一台机器上很多程序 | C7·进程不一定在场、C6·两端只能靠包对齐状态 | 20000 条连接时一来一回从 25.6 微秒到 1176 微秒 |
| §7 | 包的容器 | C1·发包带上指纹 | C7·进程不一定在场 | 底稿照样留着，只是不共用数据：用时从 1.05 秒到 2.26 秒 |
| §8 | 三个入口 | 最接近 C8·一台机器上很多程序 | C7·进程不一定在场、C1·发包带上指纹 | 同一个 CPU 上的程序晚醒从 12.3 毫秒到 6002 毫秒 |
| §9 | 一把锁和待办队列 | C8·一台机器上很多程序 | C7·进程不一定在场、C4·对方能收多少只有对方知道、C1·发包带上指纹 | 待办占的内存从约 100 KB 到约 2.85 MB |
| §10 | 握手时排队的两个地方 | C8·一台机器上很多程序 | C7·进程不一定在场、C6·两端只能靠包对齐状态 | 没人接的连接从 9 条到 20000 条 |
| §11 | 重发的两条路 | C1·发包带上指纹、C3·延迟不可预知 | C2·到的次序不保证、C5·路上容量没人报 | 超时从 0 次到 75 到 79 次，用时多约三分之一 |
| §12 | 拥塞窗口 | C5·路上容量没人报 | C4·对方能收多少只有对方知道、C8·一台机器上很多程序 | 窄路丢包从 15 到 16 个到约 9300 个 |
| §13 | 两个缓冲区 | C4·对方能收多少只有对方知道 | C3·延迟不可预知、C5·路上容量没人报、C8·一台机器上很多程序、C7·进程不一定在场 | write 收下的从 509480 字节到 1610612736 字节 |
| §14 | 连接身上的定时器 | C4·对方能收多少只有对方知道 | C3·延迟不可预知、C7·进程不一定在场 | 停在 524288 字节，240 秒不动 |
| §15 | 小包合并和延迟确认 | C5·路上容量没人报 | C3·延迟不可预知、C1·发包带上指纹 | 线上的包从 46 到 48 个到 10000 个 |
| §16 | 网卡一侧的合并和拆分 | 不是八条里的哪一条，是机器变了 | C5·路上容量没人报（从源码推的，没有测） | 吞吐从 113 Gbit/s 到 6.8 Gbit/s |

### §18.2 按硬条件看：八条各落在源码的哪里

每条只列最直接的一两处，其余的在各节的"和硬条件对一下"里。

| 硬条件 | 源码里对付它的地方 | 在哪几节 | 把那一处去掉以后量到了什么 |
|---|---|---|---|
| C1·发包带上指纹 | 发出去的是副本，底稿留在重发队列，确认回来才删（`tcp_clean_rtx_queue`，`net/ipv4/tcp_input.c:3602`）；从确认和时间里判断哪个包丢了（`tcp_identify_packet_loss`，`net/ipv4/tcp_input.c:3297`） | §3、§7、§11；§8、§9、§15 靠它才丢得起包 | §11 去掉判丢的那一步：123 个丢的包都要等定时器到点才开始补。留底稿这件事本身没有去掉过 |
| C2·到的次序不保证 | 判丢之前留一段乱序的余地（`tcp_rack_reo_wnd`，`net/ipv4/tcp_recovery.c:5`）；门槛 `reordering` 初值 3（`net/ipv4/tcp_ipv4.c:3526`） | §11 | 没有量。十二个实验里没有造乱序，§11 的四组里 `TCPSACKReorder` 都是 0 |
| C3·延迟不可预知 | 重发超时按量到的往返时间算，下限 `TCP_RTO_MIN`（`include/net/tcp.h:164`）；询问的间隔按重发超时起步、每次翻倍（`include/net/tcp.h:1594`）；小包等多久用确认当节拍（`net/ipv4/tcp_output.c:2218`） | §11、§13、§14、§15 | §11 只剩定时器以后，定时器到点 75 到 79 次，重发超时约 224 毫秒；§15 去掉用确认当节拍的等待，包数约 210 倍 |
| C4·对方能收多少只有对方知道 | 发之前看对方窗口（`tcp_snd_wnd_test`，`net/ipv4/tcp_output.c:3026`）；窗口是 0 时自己去问（`include/net/tcp.h:1604`）；对方不读时发送队列要有上限（`net/ipv4/tcp.c:1261`） | §12、§13、§14；§9 | §14 去掉询问：停住 240 秒；§13 去掉发送队列的上限：全机 TCP 内存到上限的 4.4 倍 |
| C5·路上容量没人报 | 发之前看拥塞窗口（`tcp_write_xmit` 里调 `tcp_cwnd_test` 的那一行，`net/ipv4/tcp_output.c:3011`）；确认回来调窗口（`tcp_cong_control`，`net/ipv4/tcp_input.c:3858`） | §12；§11、§13、§15、§16 | §12 去掉发之前的那一比：窄路丢包约 600 倍，用时从 16.8 秒到约 46 秒 |
| C6·两端只能靠包对齐状态 | close 时 FIN 和 RST 两条分支（`net/ipv4/tcp.c:3219`、`net/ipv4/tcp.c:3229`）；握到一半的记录和握完的记录在同一张表里，第三个包到了原位替换（`net/ipv4/inet_hashtables.c:723`）；最后的 ACK 被丢时的处理（`net/ipv4/tcp_minisocks.c:953`） | §3、§5、§6、§10 | 没有专门去掉哪一处。看到的后果有两个：§5 改过的内核线上 0 个 FIN、6 个 RST，对方分不清数据是不是发完了；§10 没改的内核里 client 以为连上 16 条，server 一侧只有 9 条 |
| C7·进程不一定在场 | 连接记录和 fd 分开（`sock_orphan`，`include/net/sock.h:2123`）；收包在软中断里做（`net/core/dev.c:13299`）；程序占着时包先进待办（`net/ipv4/tcp_ipv4.c:2318`）；定时器自己续（`net/ipv4/tcp_output.c:4633`） | §3、§5、§6、§7、§8、§9、§10、§13、§14 | §5 去掉"记录比 fd 活得久"：2097152 字节只到 14480；§14 去掉定时器：没有包来、程序又睡着的时候，没有人推这条连接 |
| C8·一台机器上很多程序 | 凭四个数找记录（`net/ipv4/inet_hashtables.c:527`）；一次软中断的上限（`net/core/dev.c:7935`）；待办的上限（`net/ipv4/tcp_ipv4.c:2088`）；等 accept 的队列的上限（`include/net/sock.h:1097`）；全机 TCP 内存三档（`net/core/sock.c:3286`） | §5、§6、§8、§9、§10、§12、§13 | 四处各去掉一个上限，占掉的分别是 CPU（§8）和内存（§9、§10、§13），数在 §17.1 第二组 |

### §18.3 对不上八条的三处

1. §16 的大容器。八条里没有一条要求把几十个包攒成一个容器再往下交。它是网卡变快以后才有的：每个包走一遍协议栈的花费不随包的大小变，包少一些，花费就少一些。第四篇 §16 查到的来历也是这样。
2. §7 里底稿和副本共用一块数据。C1·发包带上指纹只要求留底稿，没有要求怎么留；共用数据是不想每发一次就拷一遍，是实现上省下来的花费。
3. §8 的 300 个包和 2 个滴答这两个数。上限护着的是大家共用的 CPU，最接近 C8·一台机器上很多程序；但为什么是 300 和 2，对不上八条里的哪一条，第四篇 §8.7 查到的是当年的用法和机器。

这三处和第四篇 §20.3 的第二句话对得上：要有哪些东西是八条硬条件定的，每样东西现在长什么样，一多半是机器和用法变了以后改出来的。

问题：回到最开头的那句话，这一篇把它答到了哪里，还剩什么？这是 §19 的事。

## §19 回到开头的问题

先说结论：第四篇末尾说开头的问题答了大约八成，剩下三样：没有逐行读过源码、没有动手改过；没有和别的做法比过；第四篇自己留下的空白。这一篇补的是第一样：十二个零件各在 7.0 的源码里读了一条路，各改了一处，各在两种内核上跑了同一套实验。五篇合起来，大约答了九成，这个数是估的。剩下的一成是两样：没有和别的做法比过；这一篇自己留下的空白，也就是文末列的二十多处没查清的和六类没有测到的。

开头的问题原话是：

「站在小白的视角，我就像了解 tcp连接是怎么在内核实现的，用了什么架构思想，知道它的原理。当然必须由浅入深的理解，最好从一个实际的例子开始。」

### §19.1 这一篇给问题的四半各添了什么

| 问题里的哪一半 | 前四篇答到哪里 | 这一篇添了什么 |
|---|---|---|
| 从一个实际的例子开始 | 第一篇的 echo 实验，抓了包、看了内核里的状态 | §3 把同一次 echo 拆成 16 步，每步在源码里指到入口函数，再用函数跟踪核对：正文列的 71 个函数里 60 个跟踪到；10 个包里 6 个由软中断当场处理，4 个进了待办队列 |
| 在内核里是怎么实现的 | 第三篇讲到对象、队列、入口和函数名 | §5 到 §16 每个零件读了一条路，源码摘录和原文件逐字核对过；实现归成 §0 的三件事 |
| 用了什么架构思想 | 第三篇三条，第四篇六种改法 | §17.5 的十九条做法，分五类，其中十四条带着这次量到的数 |
| 知道它的原理 | 第二篇的八条硬条件 | §18 把八条各指到源码的行上；六条有去掉以后量到的数，C2·到的次序不保证没有量，C6·两端只能靠包对齐状态只看到后果 |

### §19.2 "怎么实现"，读完源码以后能说成三句话

1. 一条连接在内核里是一份结构体，十二个零件是它身上的字段和挂在它身上的队列（§0.1）。有两处例外：连接表是全机一张，收包队列是每个 CPU 一份。
2. 每个零件到最后都落在一两行上：一个判断，或者一个算出来的数（§0.2）。十二个补丁加起来新增 50 行、删掉 8 行，十二个零件就各自失效了。
3. 能改这份结构体的只有三种：程序的系统调用、收包的软中断、到点的定时器，靠一把锁和一个待办队列排先后（§0.3）。§14 去掉一个定时器，连接就停住 240 秒；§5 让记录跟着程序一起走，数据就只到了 14480 字节。

### §19.3 "用了什么架构思想"，和第四篇的六种对一下

第四篇 §20.1 归出来的是六种改法：这份代码三十多年里每次出事是怎么改的。这一篇 §17.5 归出来的是十九条做法：改完以后现在的样子，每一处在护着什么。两边对得上的有四处：

| 第四篇的改法 | 这一篇里对应的做法 | 这一篇量到的 |
|---|---|---|
| 二、手上占着的时候先记下来，稍后或放手时补做；稍后做的那一步要有上限 | 程序占着的时候先排队，放手时补做（§9）；一批活分成一轮一轮做，每轮有上限（§8） | 待办的上限去掉以后约 27 倍；软中断不返回以后晚醒 6002 毫秒 |
| 三、全机共用的一样东西，拆成每个对象一个或每个 CPU 一个；读的路上不拿锁 | 读的人不拿锁，拿到以后先加引用再核对（§6） | 没有量 |
| 四、会变的部分做成可以替换的；硬件能帮的忙，先有一份不靠硬件的 | "攒多大"和"发的时候一个多大"分成两个数，最后一步看下层接不接受大块（§16） | 关掉网卡口的开关，TCP 攒的容器大小没变 |
| 六、写死的数换成按观察估出来的数，但留一个上下界 | 上限按当前的传输能力算，再设一个最大值（§13）；用确认当节拍决定攒多久（§15） | 发送缓冲区上限从 16384 自己长到 373248；46 到 48 个包对 10000 个包 |

这一篇多出来、第四篇没有的，是"动一道保护之前"那三条（先量它有没有起作用；找出所有默认它一定通过的断言；两层叠着的机制分别开关）。它们不是从历史里看出来的，是这次动手改的时候碰到的。

### §19.4 还剩什么

1. 没有和别的做法比过。各节的"不这样做，还能怎么做"里每节列了两三种别的做法，只有这次实验做的那一种有数，其余的只写了它会违反哪一条硬条件。同样的八条硬条件，别的实现各自选了什么，五篇里只零星碰到过几处。
2. 没有测到的，归起来六类（细目在文末"没有查清的和没有测到的"）：不守规矩的对方，真的网卡，真实网络上的乱序和各种延迟，别的程序写法，更大的量和更长的时间，IPv6。其中第一类是有意不做的：实验里只用普通的程序和普通的连接，没有自己造包、改包（§2.5 第 6 条）。
3. 没查清的二十多处，都是"量到了一个数，说不出它为什么是这个数"。最要紧的三处：§7 用时为什么翻了一倍多；§13 八条连接那一组为什么停在压力线而不是上限；§16 改过的内核每趟为什么发 1.4 到 3.4 个容器。

问题：同样的八条硬条件，换一个实现，十二个零件里哪几样会是另一种做法，哪几样躲不掉？

## 没有查清的和没有测到的

各节正文里写了"没有查清""没有测到"的地方，收在这里。左边是量到了什么，右边是手上有的线索；线索都没有验证过。

### 没有查清的

| 节 | 没查清的是什么 | 手上有的线索 |
|---|---|---|
| §3 | 服务端收数据包时走的是慢路，连纯确认的包也调了 `tcp_data_queue` | 只有跟踪日志里的调用次数，没有往下查 |
| §6 | 20000 条连接时那一格的链上多出 2 条（20002） | 可能是客户端一侧本机端口为 9000 和 41768 的两条记录，日志里没有记下是哪两条 |
| §6 | 链长超过 5000 以后，沿链每走一步从约 20 纳秒变成 51 到 62 纳秒 | "链太长，缓存放不下"只是一个想法 |
| §6 | 客户端一侧链长只有 1 到 2，查表却从 809 纳秒变成 1004 纳秒 | 可能是同一台机器上服务端那一侧走长链带来的影响 |
| §7 | 用时翻了一倍多（1.05 到 2.26 秒），预计只降一成到三成 | 发送进程的系统态多了约 1.2 秒，整机软中断多了约 0.5 秒；拷贝、大块分配各占多少没有分开量 |
| §7 | 多出来的大块分配，字节合计约是发送量的 2 倍 | 每次平均约 12 万字节，没有看大小的分布 |
| §8 | 没改的内核里晚醒最大 5.4 到 52.6 毫秒，预计 2 到 3 毫秒 | ksoftirqd/2 在灌包期间吃了约 5.9 秒 CPU，被测的程序要和它轮流；没有用调度跟踪证实 |
| §8 | 改过的内核软中断 6 秒不返回，内核没有报任何卡死的警告 | 几项卡死检测各自等多久，没有去核对 |
| §8 | 先试的灌 4 秒那一遍，ksoftirqd/2 的 CPU 时间增量是 103，别的遍是 0 到 17 | 没有线索 |
| §9 | 改过的内核上重发几乎全是超时以后的整窗重发，快速重传是 0 | 没有线索 |
| §9 | 待办上限的算式里，发送缓冲区为什么取一半、另加的为什么是 64 KB | 64 KB 那一项，第四篇 §9.3 记着提交说明里没有解释；取一半那一项没有查 |
| §10 | 没改的内核、每 25 毫秒发 8 条那一组，握到一半的记录预计剩 7 条，实际 0 条 | `reqsk_timer_handler` 后半段没有读完 |
| §10 | 一下子全发、关掉 syncookie 那一组，两遍 client 连上的条数是 13 和 9 | 没有查 |
| §11 | 改过的内核里采样到的最大拥塞窗口反而更大（30 到 44 对 17 到 23） | 没有线索 |
| §11 | 改过的内核里 `TCPSpuriousRTOs` 有 7 到 13 次 | 它和 `TCPLossUndo` 总是同一个数，机制没有查 |
| §12 | 默认参数那一组，改过的内核发送缓冲区上限是 635904，没改的是 456192 | 没有线索 |
| §12 | 发送缓冲区放到 16 MiB 的那一组，在途更多，丢包反而比 4 MiB 那一组少（约 7000 到 7250 对约 9300） | 没有线索 |
| §13 | 八条连接那一组停在压力线（60758 页）附近，不是上限（91134 页） | 进入压力状态以后，每条连接占的页数超过了上限平均到每条连接的数；这是拿源码里的规矩和日志里的数对出来的 |
| §13 | 改过的内核一条连接那一组，发送缓冲区上限一直停在初值 46080 | 全机处在压力状态时不放大，是读源码推的 |
| §13 | 改过的内核停下时 client 的拥塞窗口是 1 | 没有查 |
| §14 | 没改的内核两遍里，撤掉丢包以后恢复的时刻差得很多（约 0.1 秒和约 1.7 秒） | 应该是丢包的那一段每遍落在不同的询问前后；日志里没有逐包的时间 |
| §15 | 内核自己的自动合并一次也没触发，计数是 0 | router 的 IP 入口对收到的包调 `skb_orphan`（`net/ipv4/ip_input.c:544`），包一进 router 就不再算在 client 头上；读源码得出的 |
| §16 | 改过的内核每趟发 1.4 到 3.4 个容器，不是 1 个 | 改的那个数管的是一个容器装几个包；每趟为什么停在这几个上没有查 |
| §16 | server 一侧 `tcp_rcv_established` 的次数比容器数或包数少；client 收到的确认数比预计少 | 没有线索 |
| §16 | 没改的内核默认设置两遍的吞吐是 88 到 92 和 134 到 137 Gbit/s | 两台实验机有时同时在跑 |

### 没有测到的

1. 不守规矩的对方。实验里发包的都是普通的程序和普通的连接，没有自己造包、改包，这是有意不做的（§2.5 第 6 条）。所以这几件没有数：外面的人能不能造出一批地址让连接落进连接表的同一格（§6）；不看窗口一直发的对方能把待办队列灌到多大（§9）；一条不看拥塞窗口的连接挤掉同一条路上别的连接多少（§12）。
2. 真的网卡。实验机是虚拟机，网卡是 veth：没有硬件中断，没有一块网卡多个收包队列的情况（§8）；没有网卡硬件来拆包，量到的是"没人拆"对"内核软件拆"（§16）；整份拷贝在真网卡上的代价（§7）。
3. 真实网络上的情况。真正的乱序（§11 的四组里 `TCPSACKReorder` 都是 0）；只丢窗口尾部的包、不带选择确认的连接、别的丢包率和往返时间（§11）；对方回确认很慢时小包被压多久，丢包时小包合并和重发怎么配合（§15）；窗口通知只丢一部分的情况（§14）。
4. 别的程序写法。用 poll 或 epoll 等可写的程序（§13）；用 CORK 的程序（§15）；几个监听 socket 共用一个端口（§6）；设了 `TCP_USER_TIMEOUT` 的连接和孤儿连接上的询问（§14）。
5. 更大的量和更长的时间。发送队列超过 1.5 GiB 以后会怎样（§13）；机器跑久了、内存碎片多了以后大块分配会不会失败（§7）；全机 TCP 内存长时间超过上限时别的连接受多大影响（§13）。
6. IPv6。十二个补丁都只改了 IPv4 的路，实验只用 IPv4；手上的源码目录里没有 `net/ipv6`，没有读。

另有一处这一篇没有读：C2·到的次序不保证在接收方一侧的那个队列（提前到的包先存着，等缺的补上再往上交）。十二个零件里没有它，§9 只在计数器里碰到了它丢包的那一项（`TcpExtTCPOFODrop`）。

## 实验备查

这一篇用到的源码、补丁、脚本和日志都在这份草稿旁边的 `src/` 目录里。正文里的数对不上的时候，以日志为准。

### 目录里有什么

| 目录或文件 | 里面是什么 |
|---|---|
| `src/linux-7.0/` | 正文引用到的源码文件，原样取自 kernel.org 的 linux-7.0（§2.1） |
| `src/patches/` | 十二个补丁，`NN-名字.patch`，每个只改一处或者相关的几处（§4） |
| `src/kernel/` | 编内核、装内核、只启动一次的四个脚本（§2.2） |
| `src/exp/NN-名字/` | 每个实验一个目录：`run.sh`、用到的小程序、`logs/`、结果记录 `RESULT.md` |
| `src/exp/00-walk/` | §3 的函数跟踪：echo 实验在没改的内核上跑三遍 |
| `src/05-check-excerpts.py` | 把正文里的源码摘录和源码文件逐字比对（§2.3） |
| `src/figs/` | 画每张图的脚本，运行后写出 `pics/` 里同名的图 |

### 每个实验跑了几遍

每个实验的 `RESULT.md` 开头写着日期、遍数、日志文件和脚本改过的地方。下面是汇总。

| 节 | 目录 | 改过的内核 | 小程序和跟踪脚本 | 两种内核各跑几遍 |
|---|---|---|---|---|
| §3 | `00-walk` | 不改，只用 7.0.0-lab00 | `echo_server.c`、`echo_client.c`、`gen_bt.py` | 3 遍 |
| §5 | `01-objects` | 7.0.0-lab01 | `bulk_client.c`、`slow_server.c`、`trace.bt` | 各 3 遍 |
| §6 | `02-lookup` | 7.0.0-lab02 | `lk_client.c`、`lk_server.c`、`lookup.bt`、`chain.bt` | 各 3 遍，每遍四档连接数 |
| §7 | `03-skb` | 7.0.0-lab03 | `xfer.py`、`count.bt`、`alloc.bt` | 各 3 遍，每遍计时 3 次 |
| §8 | `04-softirq` | 7.0.0-lab04 | `flood.c`、`sink.py`、`ticker.c`、`napi.bt` | 60 条规则：不开跟踪各 3 遍，开跟踪各 3 遍；300 条规则：不开跟踪各 3 遍，开跟踪各 1 遍 |
| §9 | `05-backlog` | 7.0.0-lab05 | `stuck_reader.c`、`tcp_client.py`、`probe.bt` | 各一套，三个场景每个 2 遍 |
| §10 | `06-acceptq` | 7.0.0-lab06 | `acq_listen.c`、`acq_conn.c` | 各 2 遍，每遍三个步骤 |
| §11 | `07-fastrexmit` | 7.0.0-lab07 | `xfer.py`、`counters.py`、`summarize.py` | 各 2 遍，每遍两种设置；改过的内核另加 1 遍带跟踪的 |
| §12 | `08-cwnd` | 7.0.0-lab08 | `xfer.py` | 各 2 遍，每遍四个步骤 |
| §13 | `09-sndbuf` | 7.0.0-lab09 | `sndbuf_client.py`、`sndbuf_server.py`、`skmem_sum.py` | 默认设置各 2 遍，调低全机上限的各 2 遍 |
| §14 | `10-probe0` | 7.0.0-lab10 | `zwclient.py`、`zwserver.py`、`drive.py` | 各 2 遍；改过的内核另加 1 遍观察 240 秒的 |
| §15 | `11-nagle` | 7.0.0-lab11 | `nl_client.c`、`nl_server.c`、`pcap_stats.py` | 各 2 遍，每遍七轮设置 |
| §16 | `12-tso` | 7.0.0-lab12 | `xfer.py` | 各 2 遍，每遍两种网卡设置，每种计时 3 次 |

### 要重跑的话

1. 准备一台能随时重装的 Linux 虚拟机，不要用有别的用处的机器：§8 的补丁对全机生效，§13 的实验会把全机的 TCP 内存冲到上限的十几倍。
2. 用 `src/kernel/` 里的脚本编出 7.0.0-lab00 和要用的 7.0.0-labNN，装进虚拟机。
3. 用 `boot-once.sh` 让虚拟机下一次启动用指定的内核。再下一次启动会回到发行版内核。
4. 在虚拟机里进 `src/exp/NN-名字/`，没改的内核上运行 `run.sh base`，改过的内核上运行 `run.sh mod`。
5. 日志写在 `logs/` 里，最要紧的数在 `logs/base-summary.txt` 和 `logs/mod-summary.txt`。

所有实验只用普通的 socket 和 `ip`、`tc`、`ethtool`、`sysctl` 这些配置命令，没有自己造包、改包的程序（§2.5 第 6 条）。

## 修订记录

| 日期 | 改了什么 | 起因 |
|---|---|---|
| 2026-12-08 | 样板：开头部分（§0 到 §4）和第一个零件（§5） | 先把写法定下来，再写其余十一节 |
| 2026-12-08 | §3 照实测改："谁在动"分成收包入口和谁处理两件事；10 个包里 4 个进了待办队列；五处原先标着没量的地方换成实测结果；新增 §3.6 真跑一遍。§0.3 和回到开头的问题那一节（现在的 §19）里引用 §3 的两句话跟着改 | 在 7.0.0-lab00 上用 bpftrace 把 16 步真跑了一遍，和读源码得出的有几处不一样 |
| 2026-12-08 | §3 再逐行对了一遍跟踪日志：包 4、6、8、9 发完挂的都是试探定时器（原先步骤 12、14、15 写的是重发定时器）；客户端的 read 三遍里两遍睡了、一遍没睡；步骤 4 的本端端口写明是哪一次的；延迟确认定时器没有读的地方不再写"挂上"。§4 最后一栏按实验进度更新 | 核对改过的 §3 时，发现正文有几句比日志多说了 |
| 2026-12-08 | §4 加 §4.1：十二处实验都跑完了，各自量到的最要紧的数列成一张表，附读表要注意的四点和八处与预计对不上的地方；§4 说明里补上 §8 多改的一处；§2.5 加第 6 条（实验里没有自己造包，§9 测的是守规矩的发送方） | 十二个实验陆续跑完；§9 原先的做法要伪造包，没有做，换成只用普通连接的做法 |
| 2026-12-08 | §6 到 §16 十一节写完，每节两张图（§13 三张）。每节的数逐个和日志对过，行号和源码摘录和原文件对过，改了十几处数和说法。新增 §17（十二处的结果放在一起看，附一张汇总图）和文末"没有查清的和没有测到的"；约束回扣和回到开头的问题重写，节号从 §17、§18 变成 §18、§19。§0 的三件事按十二节的结果核了一遍；§4 的表去掉进度一栏。十份 `RESULT.md` 的末尾加了核对说明 | §5 的写法定下来以后，其余十一节照着写完 |
| 2026-12-08 | §13.2 第四站后面加一段：把全机上限这一关用实验里两组的数各走一遍，说明它为什么拦得住八条连接那一组、拦不住一条连接那一组。§17.3 加一处指过去 | 检验时问"全机上限还在，为什么一条连接还能占到上限的 4.4 倍"，你答的是说不准，先讲 |
| 2026-12-08 | §13.2 再加一段：全机这一关放行以后是谁把连接拦下来，附一个照源码算的算例（上限从 373248 被压到 194720，write 在每条连接的那一问睡下） | 第二次检验问"放行以后谁拦它"，你选的是全机这一关下一次会拒绝；实际拦它的是每条连接的那一问 |
