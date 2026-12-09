# TCP 连接的一生 · 第六篇：换一个实现

前五篇讲的都是 Linux 内核里的 TCP。第五篇把它拆成十二个零件，读了 7.0 的源码，每个零件改一处、跑了实验，末尾留了一个问题：同样的八条硬条件，换一个实现，十二个零件里哪几样会是另一种做法，哪几样躲不掉。这一篇答这个问题。

这一篇按你定的方向写：比两类。一类是不在内核里的 TCP，选的是 lwIP；另一类是另一个协议，选的是 QUIC，读规范和 Cloudflare 的 quiche，再加上 Linux 内核里的 QUIC（lxin/quic 这个项目里的实现）。每个对象把十二个零件逐个对一遍，再挑做法明显不同的四五样展开，讲清是哪条硬条件在它那里变了。

怎么读：

- 每个对象一节（§4、§5、§6），节的开头有一段"先说结论"和一张图。只看这两样，也能知道这一节讲了什么。
- §7 把四份实现（Linux 的 TCP、lwIP、quiche、lxin/quic）的十二个零件放在一张表里，直接答开头的问题。只想看答案，可以先读 §7。
- 文中的源码和规范都是原文，每一段上面写着文件和行号，和原文件逐行核对过（§2）。
- QUIC 做了两个实验，TCP 和 QUIC 在同一台实验机上各跑一遍，数都来自真实跑出来的日志（§5）。lwIP 和内核里的 QUIC 没有跑，只读了源码，引用的测量都是别人公开的，各处都写明了出处。

## 约束清单速查

前两篇立下的八条硬条件。这一篇每比一处，都会回头问一句：这一条硬条件在这个实现里还成立吗，是变弱了、不成立了，还是换了一个地方成立。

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

## §0 从第五篇走到这一篇：三件事记住

第五篇的结论是：7.0 里一条连接是内核里的一个结构体，十二个零件是它身上的字段，每个零件落在一两行判断上，动这个结构体的有程序、软中断、定时器三个入口。这一篇换三份别的实现来读，要记住的也是三件事。后面每一节都是这三件事的证据。

### §0.1 管"包在路上会怎样"的那几样，换什么实现都在

因为 C1·发包带上指纹、C3·延迟不可预知、C5·路上容量没人报 这几条说的是网络本身（包会丢、延迟在变、路上能过多少没人报），和实现放在哪没有关系，要解决的事在哪份实现里都一样：丢了要能发现和补上，等多久算丢要靠量，一次发多少要靠试。所以留底稿等确认、量往返时间定超时、从确认里判丢、拥塞窗口这几样，四份实现里都有，数字也相近。

三个例子。判丢的门槛：Linux 的 TCP 和 lwIP 都是 3 个重复确认，QUIC 的规范是包号差 3，并且自己写着这个数是照 TCP 的经验定的（§7.2）。超时一次，下次等的时间翻倍：四份都是。起步时一次发多少：Linux 的 TCP 和两份 QUIC 实现都是 10 个包，lwIP 是 4 个满包。

### §0.2 锁、待办队列、三个入口这几样，跟着"连接记录和程序在不在一起"变

因为 C7·进程不一定在场（程序会死、会被暂停、会睡着），要解决的是：程序不在的时候，连接还要不要往前走。要，连接记录就得放在程序外面，于是有两处会同时改它，所以引入每条连接的锁，和程序占着时放包的待办队列。不要，记录可以和程序放在一起，这一串都可以没有。

四份实现正好两两一组。lwIP 的回调接口和 quiche，连接记录和程序在一起，都没有每条连接的锁和待办队列。Linux 的 TCP 和 lxin/quic，连接记录在内核里，都有。lxin/quic 和 quiche 实现的是同一个协议，只是放的地方不同，锁和待办队列就回来了（§6.3）。

"不要"的代价这一篇量到了。断网的时候杀掉进程：TCP 的连接记录还在内核里，内核接着重发，恢复以后 6.78 秒数据送到；QUIC 的连接在进程里，进程一死一个包也没有再发，对方等到 60 秒的空闲超时才结束这条连接（§5 的实验一）。

### §0.3 凭什么认出一条连接，跟着协议变

因为 C8·一台机器上很多程序（包到了要分得清是给谁的）和 C6·两端只能靠包对齐状态，要解决的是：包头里拿什么来指明"这是哪条连接"。这两条硬条件只要求分得清，没有规定用什么分。TCP 的包头里只有地址和端口，所以凭两端的地址和端口四个数。QUIC 在包头里另放了一串字节，叫连接 ID，凭它来分，地址只是包走的路。

差别在客户端换地址的时候量到了：TCP 的旧连接 20 秒里一个包也发不出去，只能另建一条；QUIC 的程序新开一个 socket，探测新路径一个来回，3.0 毫秒以后同一条连接接着用，服务端没有新建连接（§5 的实验二）。

### §0.4 三件事放在一起

| 三件事 | 是什么 | 为什么存在 |
|---|---|---|
| 躲不掉的几样 | 留底稿等确认、量往返时间定超时、从确认里判丢、拥塞窗口、对方报窗口，四份实现都有 | C1·发包带上指纹 到 C5·路上容量没人报 说的是网络，网络没换 |
| 跟着放法变的几样 | 两个对象、三个入口、锁和待办队列、握手时的排队：记录和程序在一起就没有，分开就有 | C7·进程不一定在场：程序不在时连接要不要往前走，各份实现的回答不同 |
| 跟着协议变的一样 | 凭四个数还是凭连接 ID 认连接 | C6·两端只能靠包对齐状态、C8·一台机器上很多程序 只要求分得清，没规定用什么分 |

另外还有几样是跟着机器的大小变的（表用链表还是哈希、内存上限怎么定、网卡一侧的合并和拆分），放在 §7.3 讲，不算在这三件事里。

## §1 一张极简概览图

![四份实现，连接记录各放在哪](pics/06-overview.svg)

图里从左到右是四份实现，每一栏从上到下三层：程序、协议栈、网卡或者 UDP。紫色的卡片是连接记录，看它落在哪一层。

左边两栏的连接记录在内核里，程序在上面一层，中间隔着系统调用；这两栏都有锁和待办队列。右边两栏的连接记录和程序在同一层；这两栏都没有。每一栏最下面一行是这一篇对它做了什么：读源码，还是跑了实验。

读后面任何一节之前，可以先在这张图上找到那一份实现在哪一栏。

## §2 做法：读四份源码、三份规范，QUIC 跑两个实验

先说结论：这一篇比的是四份实现。Linux 的 TCP 用第五篇那份 7.0 源码；另外三份是 lwIP、quiche、lxin/quic，各取了一个固定的提交来读。QUIC 的规范读的是 RFC 9000、9001、9002 三份原文。文中的源码和规范摘录由脚本和原文件逐行比对；引的别人的话都存了档，由脚本逐句比对。实验只做了 QUIC 的两个，TCP 和 QUIC 在同一台实验机上各跑一遍。lwIP 和 lxin/quic 没有跑，只读了源码。

### §2.1 读的是哪几份

| 对象 | 来源 | 版本 | 文中的路径前缀 |
|---|---|---|---|
| Linux 的 TCP | kernel.org 的 `linux-7.0.tar.xz`，和第五篇是同一份 | 7.0（2026-04-12 发布） | `linux/` |
| lwIP | `github.com/lwip-tcpip/lwip` | 提交 `af676ca4`（2026-12-04），版本号是 2.2.2 的开发版 | `lwip/` |
| quiche | `github.com/cloudflare/quiche` | 提交 `499e8a28`（作者日期 2026-11-17，进主分支的日期 2026-11-27），库的版本号 0.30.1 | `quiche/` |
| lxin/quic | `github.com/lxin/quic` | 提交 `34785c90`（2026-12-07） | `kquic/` |
| QUIC 的规范 | rfc-editor.org 的纯文本版 | RFC 9000（传输）、RFC 9001（加密握手）、RFC 9002（丢包判断和拥塞控制），都是 2021 年 5 月发布 | `rfc/` |

三个仓库都取的是 2026-12-08 这一天主分支最新的提交。完整的提交号在文末的附录里。

要注意两件事。

第一，quiche 是 QUIC 的一份实现，不是 QUIC 本身。§5 里凡是规范规定的，引的是 `rfc/`；凡是 quiche 自己的做法，引的是 `quiche/`。两样分开写，是因为有些事规范只说"应该"，怎么做由实现定。

第二，lxin/quic 的代码只有一部分提交给了内核（§3.3）。§6 读的是这个项目仓库里的完整代码，不是内核主线里的代码。

### §2.2 源码摘录和引文怎么核对

源码和规范的摘录。文中每一段摘录的上面都有一行出处，写成 `路径:起始行-结束行`，路径以上表的五个前缀之一开头。脚本 `src/06-check-excerpts.py` 把正文里每一段摘录取出来，和原文件的那几行逐行比对，除了行尾的空白，其余字符必须完全一样；所以摘录都是连续的几行，中间不省略。三份调研笔记里的 106 段、正文里的每一段都过了这一道。

别人的话。引的论文、博客、邮件列表里的话，原网页先存成纯文本，放在 `src/pages/`，文件名带编号（`A-` 是 lwIP 的，`B-` 是 QUIC 和 quiche 的，`C-` 是内核 QUIC 的）。正文里每一段引文下面写着来自哪个存档；脚本 `src/06-check-quotes.py` 在存档里逐句找，找不到就算不过。双栏排版的论文存成文本以后句子会断开，这种地方正文里用的是意译，并且写明了是意译。

没有出处的不写。查不到的事，文中直接写"没有查到"；从代码推出来、但没有跑过的事，文中写"这是读代码得到的，没有跑"。

### §2.3 实验怎么搭

实验只有 §5 的两个，都是 TCP 和 QUIC 对着跑。

实验机是一台虚拟机：arm64，4 核，Ubuntu 26.04，内核是发行版自带的 7.0.0-38。这不是第五篇自己编的那个内核。这一篇不改内核，所以用发行版的；这一篇的数因此不和第五篇的数比，只在同一台机器上的 TCP 和 QUIC 之间比。

网络和前几篇一样：三个网络命名空间，client（10.0.1.2）、router、server（10.0.2.2），client 和 server 之间的包都经过 router。断网的办法也和第一篇一样：关掉 router 上的转发。

程序有两对。TCP 一对用的是第一篇的 echo 程序。QUIC 一对是这一篇新写的 `qecho_server` 和 `qecho_client`，各约 300 行 Rust，调用 quiche 这个库；源码和编译的办法在 `src/exp/qecho/`。它们只用普通的 UDP socket：QUIC 的包是库在程序里拼好、加密，再用 `sendto` 交给内核的 UDP。

每个实验的脚本跑两遍，两遍的数都在日志里。

### §2.4 这样做够不着的地方

1. lwIP 没有跑。跑它有两条路：烧到一块开发板上，或者在 Linux 上让它经过一个虚拟网卡自己收发 TCP 包。后一条路意味着一个程序自己拼 TCP 包发出去；这个系列的实验只用普通的 socket，不做自己拼包的事，所以没有走。§4 里 lwIP 的数，要么是源码里的常数，要么是它的作者 2003 年论文里量的，各处都写明了。
2. lxin/quic 没有跑。它是一个要另外编进内核的模块，握手还要配一个用户态的库。这一篇只读了它的源码；§6 里的吞吐数是它的作者在说明信里自己报的。
3. 别的用户态 TCP 实现没有比。候选里原来有它们，这一次选的是 lwIP。
4. 引用的测量条件各不相同。Google 2017 年的数是它自己早期的 QUIC，不是 RFC 9000 的版本，也不是 quiche；Cloudflare 2020 年的数是 quiche 当时的版本；lxin/quic 的数是作者自己的机器。这些数只能说明各自那一次的情况，不能互相比，也不能和这一篇的实验比。
5. 实验只看了行为，没有量性能。两个实验回答的是"连接还在不在""谁发了什么包"，不是"谁快"。虚拟机里三个命名空间之间的链路没有真实网卡，量吞吐没有意义。

## §3 三个对象各是为什么做的

先说结论：三个对象是被三种不同的麻烦逼出来的。lwIP 是因为设备太小，装不下一份普通的 TCP/IP 实现。QUIC 是因为 TCP 在内核里、在网络中间的设备里都改不动，想加东西要等很多年；quiche 是 Cloudflare 为了跟上这个协议的变化自己写的库。内核里的 QUIC 是因为内核里的使用者（文件共享这一类）用不了用户态的库，而且想要和 TCP 一样的 socket 接口。三个麻烦不一样，所以后面三节里它们放连接记录的地方也不一样：协议栈的线程里、程序的进程里、内核里。

每个对象列四件事：初衷、擅长、不擅长、谁在用。引的原话都存了档，文件在 `src/pages/`。

### §3.1 lwIP

初衷。作者是瑞典计算机科学研究所的 Adam Dunkels。他 2003 年的论文写了动机：普通的 TCP/IP 实现要的代码和内存，小的 8 位、16 位设备给不起。项目自己的说明把目标写成：

> The focus of the lwIP TCP/IP implementation is to reduce the RAM usage
> while still having a full scale TCP. This making lwIP suitable for use
> in embedded systems with tens of kilobytes of free RAM and room for
> around 40 kilobytes of code ROM.

来源：存档 `A-02-lwip-readme-web.txt`

意思是：重点是少用内存，同时还是一份完整的 TCP；适合只有几十 KB 空闲内存、约 40 KB 代码空间的设备。它为什么不直接用已有的实现，论文只说了传统实现太大，没有点名和谁比。它是哪一年开始的，只在维基百科上查到 2001 年这个说法，没有找到一手出处。

擅长。内存很小、可以不带操作系统的设备。论文量过代码大小：x86 上整个 lwIP 14588 字节，其中 TCP 9192 字节（存档 `A-01-dunkels-mobisys2003.txt` 的表 4）。

不擅长。它的文档自己说了两条：最省内存的那种接口（程序登记回调函数）难写，程序更难读；另外两种接口开销大，不适合小系统（`lwip/doc/doxygen/main_page.h:17-24`）。另有两条是读代码看出来的，文档没有明说：默认的接收窗口只有 4 个满包，吞吐上不去；找连接记录是沿链表挨个比，连接多了会慢（§4）。

谁在用。一手的两条：德州仪器的一份应用手册说它被移植到自家的微控制器上，并且"被用在很多商业产品里"（存档 `A-04-ti-spma025.txt`）；乐鑫的开发框架 ESP-IDF 用它做网络栈（存档 `A-05-espressif-lwip.txt`）。二手的一条：维基百科列了 Altera、Analog Devices、Xilinx、ST、Freescale 这些厂商，和 ReactOS、Genode 两个操作系统（存档 `A-03-wikipedia-lwip.txt`），各家自己的页面没有找到。出货量没有查到。

### §3.2 QUIC 和 quiche

初衷。QUIC 最早是 Google 做的，2013 年作为实验上线，2017 年发表论文。论文列了不接着用 TCP 加 TLS 的四条原因：网络中间的防火墙和地址转换设备不认识的传输协议一律不放行，所以新协议铺不开；TCP 在操作系统内核里，改一处要等操作系统升级；握手要来回好几趟；一个包丢了，后面所有的数据都要等它（存档 `B-05-google-quic-paper-pdf.txt`，这一段是意译，论文是双栏排版，没有逐字引）。所以 QUIC 跑在 UDP 上，实现放在程序里，包头的大部分也加密。后来它被标准化成 RFC 9000。

quiche 是 Cloudflare 2019 年 1 月公开的 QUIC 库，Rust 写的。它的作者写的目的是：

> Quiche will allow us to keep on top of changes to the QUIC protocol as the standardization process progresses and experiment with new features more easily.

来源：存档 `B-01-cloudflare-slice-of-quic.txt`

意思是：标准还在变，自己有一份实现，才跟得上变化、方便试新东西。同一篇里讲了库和程序怎么分工，有一句和 §5 直接有关：

> The application also needs to handle timers, with quiche telling it when to wake-up

来源：存档 `B-01-cloudflare-slice-of-quic.txt`

意思是：定时器也归程序管，库只告诉程序什么时候该醒。Cloudflare 为什么不用别人已有的 QUIC 库，这篇文章没有写，没有查到。

擅长。一条连接上并行发很多个请求，不想因为一个包丢了全都等着；手机这类会换网络的设备；想自己决定什么时候升级传输协议的程序。

不擅长。Google 的论文量过服务端的 CPU：一开始比 TLS 加 TCP 高约 3.5 倍，优化以后约 2 倍；带宽很高或者往返时间只有几毫秒的网络上，QUIC 可能比 TCP 差。这是 2017 年 Google 自己的 QUIC，不是 quiche，也不是 RFC 9000 的版本。Cloudflare 2020 年的一篇文章讲了原因之一：

> UDP hasn't received quite as much attention as TCP, which puts QUIC at a disadvantage.

来源：存档 `B-06-cloudflare-udp-gso.txt`

意思是：内核里 UDP 这条路得到的优化没有 TCP 多，QUIC 因此吃亏。quiche 自己的说明里还有一条：它只提供处理包和连接状态的底层接口，收发包和带定时器的事件循环要程序自己提供（`quiche/README.md:9-12`）。

谁在用。有出处的两条：Cloudflare 自己的边缘网络用它提供 HTTP/3（存档 `B-04-cloudflare-http3.txt`）；Android 的 DNS 解析器用它做 DNS over HTTP/3，Google 写的理由是它内存安全、依赖少、代码小（存档 `B-03-android-doh3.txt`）。另有一条只有 quiche 自己的说明作依据：curl 可以接它来提供 HTTP/3（`quiche/README.md:33-35`）。

### §3.3 Linux 内核里的 QUIC

先说它现在的状态，因为它和另外两个不一样，还没有做完。这份代码的作者是 Xin Long，源文件头写的版权是 Red Hat 2023 年。它向内核网络子系统的邮件列表提交的经过：

| 日期 | 事情 | 存档 |
|---|---|---|
| 2024-03-11 | 第一次征求意见，5 个补丁 | `C-17-openwall-2024-rfc-cover.txt` |
| 2024-09-09 | 正式提交，5 个补丁 | `C-11-openwall-2024-09-cover.txt` |
| 2025-07-05 | 改成拆开提交：先交"框架和子模块"这一组，15 个补丁，这是这一组的第 1 版 | `C-04-openwall-v1-cover.txt` |
| 2026-11-22 | 这一组的第 19 版，15 个补丁 | `C-14-openwall-v19-cover.txt` |
| 2026-11-30 | 第 19 版被网络子系统的 net-next 树收下 | `C-16-openwall-v19-bot.txt` |

net-next 是网络子系统给下一个版本攒补丁的树，不是主线。2026-12-08 这一天核对过两处：net-next 树里有 `net/quic` 目录，里面是连接 ID、流、路径、拥塞、包号、加密、定时器这些子模块；Linus 的主线里还没有这个目录。它什么时候进主线，没有查到一手的说法。

收下的只是一部分。第 19 版的说明信自己写了：

> Note: This implementation is organized into five parts and submitted across two patchsets for review. This patchset includes Parts 1–2, while Parts 3–5 will be submitted in a subsequent patchset.

来源：存档 `C-14-openwall-v19-cover.txt`

意思是：整份实现分五部分，这一组只含前两部分，后三部分以后再交。后三部分是收发队列、帧的处理、listen / accept / sendmsg 这些接口。所以 §6 读的是 lxin/quic 这个项目仓库里的完整代码（2026-12-07 的提交），其中一部分还没有提交给内核。§6 里凡是说到它，说的都是"这个项目里的实现"，不是"内核里已经有的"。

初衷。说明信列了四条目的（存档 `C-14-openwall-v19-cover.txt`）：内核里的使用者（SMB、NFS 这类文件共享）握完手以后能用内核里的传输接口；给程序一套标准的 socket 接口；在内核里按应用协议的名字把连接分给不同的进程；控制消息都在内核里处理，为以后少拷贝、让网卡帮忙加密留位置。LWN 的报道讲了背景：

> At this point, though, the evolution of the protocol has slowed, and minds are naturally turning toward kernel implementations, which hold the potential for better performance while making QUIC easily available to a wider range of applications.

来源：存档 `C-01-lwn-quic-for-the-kernel.txt`

意思是：协议变得慢了，大家自然想到在内核里实现，有可能更快，也让更多程序用得上。这是 LWN 的评论，不是作者的话。

擅长。内核里的使用者；想用和 TCP 一样的 socket 接口的程序。

不擅长。作者自己量的吞吐比 TCP 加内核里的 TLS 慢，他列的原因是：

> - The absence of Generic Segmentation Offload (GSO) for QUIC.
> - An additional data copy on the transmission (TX) path.
> - Extra encryption required for header protection in QUIC.
> - A longer header length for the stream data in QUIC.

来源：存档 `C-14-openwall-v19-cover.txt`

意思是：没有网卡一侧的大容器；发送路上多拷一次数据；包头要多加一次密；流数据的头更长。数在 §6。说明信里它自己标着"EXPERIMENTAL"（试验性的）。

谁在用。都是说明信自己列的（存档 `C-14-openwall-v19-cover.txt`）：Samba 的客户端和服务端接了它；curl 正在接它来做 HTTP/3；有人用它部署了一个 HTTP/3 服务器。没有查到哪个发行版、云厂商或者产品把它用在生产里。

### §3.4 三个对象放在一起

| | lwIP | QUIC 加 quiche | 内核里的 QUIC |
|---|---|---|---|
| 被什么逼出来的 | 设备太小 | TCP 在内核和中间设备里改不动 | 内核里的使用者用不了用户态的库 |
| 协议 | TCP | QUIC | QUIC |
| 连接记录放在哪 | 协议栈的线程里（可以和程序是同一个线程） | 程序的进程里 | 内核里 |
| 做完了没有 | 做完了，在用 | 做完了，在用 | 一部分进了 net-next，主线里还没有 |
| 这一篇怎么比的 | 只读源码 | 读规范和源码，跑了两个实验 | 只读源码 |

问题：先看第一个。还是 TCP，但没有内核和进程之分，十二个零件会少掉哪几样？这是 §4 的事。

## §4 lwIP

先说结论：lwIP 里一条连接就是一个 `struct tcp_pcb`，程序把自己的函数登记在上面；包到了，协议栈直接调这些函数，推着连接走的是程序的主循环，或者唯一的协议栈线程。十二个零件里，做法不同的有八样：两个对象、包找连接记录、包的容器、三个入口、锁和待办队列、握手时的排队、两个缓冲区、定时器；基本一样的三样：重发的两条路、拥塞窗口、小包合并和延迟确认；网卡一侧的合并和拆分没有。最要紧的一处是 C7·进程不一定在场：在回调接口里它不成立，程序本身就是回调函数，所以没有待办队列，包不用等谁。两个数：它的作者 2003 年量的，x86 上整个 lwIP 14588 字节，其中 TCP 9192 字节；默认只有 5 条连接记录（`MEMP_NUM_TCP_PCB`）。

### §4.1 整体的样子：连接放在哪，谁在推着它走

lwIP 是为只有几十 KB 内存的设备写的 TCP/IP 协议栈，TCP 的机制（编号、确认、重发、窗口、拥塞控制）都有，协议和 Linux 的是同一个。这一节读的是它的 2.2.2 开发版（`lwip/src/include/lwip/init.h:53-61`）。代码大小和内存的数来自 Dunkels 2003 年的论文（存档 `A-01-dunkels-mobisys2003.txt`），后面几处会用到。

一条连接只有一个结构体：连接记录（`struct tcp_pcb`）。Linux 里 socket、sock、tcp_sock 三样东西各管一部分，这里一个结构体全担着：地址端口、状态、收发编号、窗口、三条队列，还有程序登记的五个回调函数指针。程序用 `tcp_new` 拿到这个记录的指针，把自己的函数填进去；之后程序手里的就是这个指针，没有 fd，也没有"程序手里的"和"协议栈里的"两样东西。

包从网卡驱动进来：驱动把帧装进包的容器（`struct pbuf`），调网卡的 `input`，经 `ip4_input` 到 `tcp_input`（`lwip/src/core/ipv4/ip4.c:750`）。`tcp_input` 在链表里找到连接记录，跑状态机，需要的时候调记录里的回调。推着连接往前走的有三样：包到达（`tcp_input`）、程序调用（`tcp_write`、`tcp_output`、`tcp_close`）、定时器（`tcp_tmr`，每 250 毫秒一次）。没有操作系统时，三样都在程序的主循环里被调；有操作系统时，三样都在 `tcpip_thread` 这一个线程里，别的线程发消息给它，或者去拿一把全局锁。

| 结构体和字段 | 文件和行号 | 是什么 |
|---|---|---|
| `struct tcp_pcb` | `lwip/src/include/lwip/tcp.h:242` | 一条连接的全部状态，含回调函数指针 |
| `next` | `lwip/src/include/lwip/tcp.h:213` | 挂在链表里的指针，没有哈希表 |
| `recv`、`connected`、`poll`、`errf`（另有 `sent`） | `lwip/src/include/lwip/tcp.h:354-360` | 回调：收到数据、连上了、定期、出错（数据被确认用 `sent`） |
| `unsent`、`unacked`、`ooseq` | `lwip/src/include/lwip/tcp.h:338-341` | 还没发的段、发了没确认的段、乱序先存着的段 |
| `refused_data` | `lwip/src/include/lwip/tcp.h:344` | 程序的收包回调说"现在收不了"时，协议栈替它留着的一包 |
| `struct tcp_seg` | `lwip/src/include/lwip/priv/tcp_priv.h:250` | 一个待发或已发的段：指向 pbuf 的指针、长度、标志 |
| `struct pbuf` | `lwip/src/include/lwip/pbuf.h:186` | 包的容器：`next`、`payload`、`len`、`tot_len`、`ref` |
| `tcp_active_pcbs` 等四条链表 | `lwip/src/core/tcp.c:171-178` | 活动的、监听的、TIME_WAIT 的、只绑了端口的连接记录各一条 |
| `tcpip_thread`、`tcpip_mbox` | `lwip/src/api/tcpip.c:136`、`:61` | 有操作系统时执行协议栈的线程和它的消息队列 |

连接记录的定义，先是公共部分（链表指针和程序的私有指针在最前面）：

源码 `lwip/src/include/lwip/tcp.h:212-219`：

```c
#define TCP_PCB_COMMON(type) \
  type *next; /* for the linked list */ \
  void *callback_arg; \
  TCP_PCB_EXTARGS \
  enum tcp_state state; /* TCP state */ \
  u8_t prio; \
  /* ports are in host byte order */ \
  u16_t local_port
```

然后是三条队列和 `refused_data`：

源码 `lwip/src/include/lwip/tcp.h:338-344`：

```c
  struct tcp_seg *unsent;   /* Unsent (queued) segments. */
  struct tcp_seg *unacked;  /* Sent but unacknowledged segments. */
#if TCP_QUEUE_OOSEQ
  struct tcp_seg *ooseq;    /* Received out of sequence segments. */
#endif /* TCP_QUEUE_OOSEQ */

  struct pbuf *refused_data; /* Data previously received but not yet taken by upper layer */
```

最后是五个回调里的四个（`recv` 前面还有一个 `sent`，在这段之前）：

源码 `lwip/src/include/lwip/tcp.h:354-360`：

```c
  tcp_recv_fn recv;
  /* Function to be called when a connection has been set up. */
  tcp_connected_fn connected;
  /* Function which is called periodically. */
  tcp_poll_fn poll;
  /* Function to be called whenever a fatal error occurs. */
  tcp_err_fn errf;
```

![§4 lwIP 整体的样子](pics/06-a-shape.svg)

图的左边是 lwIP：程序、协议栈、连接记录在同一个线程里，包到了沿一条调用栈直接走到程序的函数；右边是 Linux 同一张图。

和 Linux 对一下。第五篇 §0 说 Linux 是一个结构体（`struct tcp_sock`）、三个入口（系统调用、收包软中断、定时器）、一把锁。lwIP 也是一个结构体，也有程序调用、包到达、定时器三样推动连接的事；不同的是三样事不会同时发生，所以没有每条连接的锁，也没有待办队列，下面 §4.3 和 §4.4 细说。

### §4.2 十二个零件逐个对

先交代一件事：这一节里 lwIP 的所有默认值，都是 `lwip/src/include/lwip/opt.h` 里没被使用者覆盖时的值。真实产品会用自己的配置文件（`lwipopts.h`）覆盖其中一部分，没有查到哪个产品覆盖成了什么，所以这些数说明的是代码本来的写法，不是某个产品的实际样子。

| 零件 | 它有没有 | 放在哪 | 怎么做的 | 和 Linux 比 |
|---|---|---|---|---|
| 01 两个对象 | 有，只有一个 | `lwip/src/include/lwip/tcp.h:242` | 程序手里就是记录指针；close 后记录留着，由状态机和定时器释放 | 不一样：没有 fd、socket 两层 |
| 02 包找连接记录 | 有，是链表 | `lwip/src/core/tcp_in.c:262` | 逐条比四个数，命中的挪到链表头 | 不一样：Linux 是全机哈希表 |
| 03 包的容器 | 有 | `lwip/src/include/lwip/pbuf.h:186` | 发出去的和留底稿的是同一个 pbuf | 不一样：Linux 发的是克隆出来的头 |
| 04 三个入口 | 有，同一时刻只有一个在跑 | `lwip/src/api/tcpip.c:148` | 包、程序、定时器都在主循环或 `tcpip_thread` 里被调 | 不一样：Linux 三个入口可在不同 CPU 上同时发生 |
| 05 一把锁和待办队列 | 没有待办队列，有可选的全局锁 | `lwip/src/core/tcp_out.c:1262` | 靠同一时刻只有一处在改；回调里的发送推迟到包处理完 | 不一样：Linux 每条连接一把锁加待办队列 |
| 06 握手排队 | 只有一处 | `lwip/src/core/tcp_in.c:659` | SYN 到就分配完整记录；ACK 到就直接调 accept 回调 | 不一样：没有两个队列，没有 syncookie |
| 07 重发的两条路 | 有 | `lwip/src/core/tcp_in.c:1243` | 超时重发整串，三个重复确认只重发一个段 | 基本一样：没有选择确认的处理 |
| 08 拥塞窗口 | 有，不能换算法 | `lwip/src/core/tcp_out.c:1266` | 发前比在途和窗口；起步 4 个 MSS（MSS 536 时） | 基本一样：起步值和减法不同 |
| 09 两个缓冲区 | 有，是编译常数 | `lwip/src/core/tcp_out.c:324` | 写不下直接返回 `ERR_MEM`，不睡；全机上限由池子个数定 | 不一样：Linux 的 write 会睡 |
| 10 连接身上的定时器 | 有，共用一个全局滴答 | `lwip/src/core/tcp.c:234` | 连接上只有计数器，每 250 毫秒扫所有连接 | 不一样：Linux 每条连接各一套定时器 |
| 11 小包合并和延迟确认 | 有 | `lwip/src/include/lwip/priv/tcp_priv.h:100` | 经典 Nagle；延迟确认最多等一个 250 毫秒滴答 | 基本一样：细节不同 |
| 12 网卡一侧的合并和拆分 | 没有 | 无 | 每段最多一个 MSS，没有合并成大容器的步骤 | 没有这样东西 |

十二样可以归成三堆。不一样的八样：01 两个对象、02 包找连接记录、03 包的容器、04 三个入口、05 一把锁和待办队列、06 握手排队、09 两个缓冲区、10 连接身上的定时器，其中 01 和 04、05、02、09、03 在后面各有一个小节。基本一样的三样：07 重发的两条路、08 拥塞窗口、11 小包合并和延迟确认，机制都在，差的是细节，放在 §4.8。没有的一样：12 网卡一侧的合并和拆分，在 `lwip/src`、`lwip/doc` 里按整词搜 `gso`、`tso`、`lro`、`gro` 没有命中，lwIP 往下交的单位最大一个 MSS。

06 和 10 不单开小节，在这里说完。06：Linux 在握手时有两个队列，握到一半的只建一个小记录，第五篇 §3.3 引的第三篇 §4.2 的理由是第一个 SYN 的来源地址可以伪造（C6·两端只能靠包对齐状态），建完整记录会耗光内存。lwIP 收到 SYN 就从池子里分配一个完整的连接记录，状态 SYN_RCVD；分配不出来就什么都不做，等对方重发 SYN（`lwip/src/core/tcp_in.c:659-662`）。最后一个 ACK 到了，直接在 `tcp_process` 里调监听记录上登记的 accept 回调，没有"握完了等 accept 的队列"（`lwip/src/core/tcp_in.c:975-977`）；用顺序接口时，另由 `lwip/src/api/api_msg.c:579` 补出一个邮箱当这个队列。lwIP 的源码里没有 syncookie（按整词搜 `syncookie` 只命中别的协议的字段），防假地址只剩两样：记录最多留 20 秒（`TCP_SYN_RCVD_TIMEOUT`，`lwip/src/include/lwip/priv/tcp_priv.h:129`），和池子的大小。这里没有写这样做的理由，是对照两边源码读出来的差别。10：Linux 每条连接身上挂着自己的定时器（第五篇 §14），到点才被叫；lwIP 的连接记录里只有计数器，全局一个定时器每 250 毫秒调一次 `tcp_tmr`，快的那一遍（每 250 毫秒）发延迟的确认，慢的那一遍（每 500 毫秒）处理重发、零窗口询问、保活和各状态超时，两遍各自扫所有连接（`lwip/src/core/tcp.c:236-243`）。往返时间也以 500 毫秒为一格量，C3·延迟不可预知 还在，只是量得粗。

### §4.3 程序和协议栈在同一个线程里，包到了直接调程序登记的函数

它怎么做：包到了，协议栈沿着一条调用栈一路走到程序登记的函数，程序的代码就在这条栈上，不经过系统调用，也不经过队列。

调用链：

```
netif->input                                   驱动调网卡的 input
  ip4_input          lwip/src/core/ipv4/ip4.c:460
    tcp_input        lwip/src/core/ipv4/ip4.c:750
      tcp_process
        tcp_receive
          TCP_EVENT_RECV   lwip/src/core/tcp_in.c:501
            (pcb)->recv    程序登记的函数
```

最后一步在 `tcp_input` 里：

源码 `lwip/src/core/tcp_in.c:500-501`：

```c
          /* Notify application that data has been received. */
          TCP_EVENT_RECV(pcb, recv_data, ERR_OK, err);
```

宏展开就是一次函数指针调用，参数里带着程序登记的私有指针：

源码 `lwip/src/include/lwip/priv/tcp_priv.h:200-201`：

```c
    if((pcb)->recv != NULL) {                                  \
      (ret) = (pcb)->recv((pcb)->callback_arg,(pcb),(p),(err));\
```

这一段在做什么：协议栈把收到的数据交给程序，用的就是普通的函数调用。回调返回以后协议栈接着往下走。所以回调里不能做慢事，也不能阻塞，否则整个协议栈和所有连接一起停（`lwip/doc/doxygen/main_page.h:37-39`）。

驱动怎么把包交进来，有两种写法。没有操作系统时，文档要求程序自己在主循环里调 lwIP，并且中断里不许调：

源码 `lwip/doc/doxygen/main_page.h:161-165`：

```c
 * 2) Run lwIP in a mainloop. There is example code here: @ref lwip_nosys.
 *    lwIP is _ONLY_ called from mainloop callstacks here. The ethernet IRQ
 *    has to put received telegrams into a queue which is polled in the
 *    mainloop. Ensure lwIP is _NEVER_ called from an interrupt, e.g.
 *    some SPI IRQ wants to forward data to udp_send() or tcp_write()!
```

示例里中断函数只把帧拷进一个队列（满了就丢），主循环再取出来交给 lwIP，并周期性调 `sys_check_timeouts`（`lwip/doc/NO_SYS_SampleCode.c:9-17`、`:111-117`）。这个队列在程序里，长度由程序定；位置相当于 Linux 软中断前每个 CPU 的收包队列（第五篇 §8，上限初值 1000 个包）。

有操作系统时，协议栈跑在一个专门的线程里，一个无限循环，等消息、处理消息，等的时候顺便处理定时器：

源码 `lwip/src/api/tcpip.c:148-158`：

```c
  while (1) {                          /* MAIN Loop */
    LWIP_TCPIP_THREAD_ALIVE();
    /* wait for a message, timeouts are processed while waiting */
    tcpip_mbox_fetch(&tcpip_mbox, (void **)&msg);
    if (msg == NULL) {
      LWIP_DEBUGF(TCPIP_DEBUG, ("tcpip_thread: invalid message: NULL\n"));
      LWIP_ASSERT("tcpip_thread: invalid message", 0);
      continue;
    }
    tcpip_thread_handle_msg(msg);
  }
```

消息有四类：收到的包、别的线程请求执行的函数、定时器的增删、要在这个线程里执行的回调（`lwip/src/api/tcpip.c:165-225`）。消息池或队列满了，包就丢了（`lwip/src/api/tcpip.c:268-279`）。

图 B 把这一样和 Linux 并排画出来：

![§4 同一个线程里直接调回调，对 Linux 的三个入口加一把锁和待办队列](pics/06-a-diff.svg)

图的左边是 Linux 的三个入口，各自要先过锁，程序占着记录时包进待办队列；右边是 lwIP，一个线程依次处理，中间标着 C7·进程不一定在场 在这里怎么变了。

Linux 为什么不这么做，它为什么能：Linux 的程序是用户态的进程，会被暂停、被杀、睡着（C7·进程不一定在场），所以包到的时候不能等程序，连接记录也不能放在程序里，包得在软中断里当场处理，程序后来用系统调用来取（第五篇 §0.3）。lwIP 的回调接口里这一条不成立：程序就是一组回调函数，和协议栈一起启动、一起结束，没有不在场的程序，包到了就地调。有操作系统时回来一半：用顺序接口的程序在别的线程里，程序线程被暂停不影响协议栈线程，记录在协议栈那一边，这时 C7·进程不一定在场 换了个地方成立。C8·一台机器上很多程序 在设备上也弱得多：设备上只有一个程序，不需要有人替各个程序分配收包的时间，所以 Linux 里软中断最多收 300 个包、最多跑 2 个滴答这类规矩（第五篇 §8），在没有操作系统的写法里没有对应物。

代价：回调不能阻塞，一个回调做慢事，整个协议栈和所有连接都停；不能在中断里调；回调接口难写，程序更难读；顺序接口要多一个线程和一套消息队列，文档说开销大，不适合小系统（`lwip/doc/doxygen/main_page.h:17-24`）。没有查到公开的测量。

### §4.4 没有每条连接的锁，也没有待办队列，靠同一时刻只有一处在改协议栈

它怎么做：Linux 里程序占着连接记录时，到的包先放进待办队列。lwIP 不让两件事同时碰记录，分三层办法。

第一层是规定：回调接口的函数只能在协议栈线程里调，别的线程只能走顺序接口或 socket 接口，用消息和协议栈线程说话：

源码 `lwip/doc/doxygen/main_page.h:327-333`：

```c
 * approach was chosen: there is one main thread running the lwIP core
 * (also known as the "tcpip_thread"). When running in a multithreaded
 * environment, raw API functions MUST only be called from the core thread
 * since raw API functions are not protected from concurrent access (aside
 * from pbuf- and memory management functions). Application threads using
 * the sequential- or socket API communicate with this main thread through
 * message passing.
```

第二层是一把全局锁。有操作系统时，`LWIP_TCPIP_CORE_LOCKING` 默认是 1（`lwip/src/include/lwip/opt.h:190`），协议栈线程干活时持有这把锁，使用者也可以自己拿它，在自己的线程里调回调接口。所以协议栈代码在任何时刻只被一个线程跑，不管是 `tcpip_thread` 还是拿到锁的别的线程。检查用 `LWIP_ASSERT_CORE_LOCKED()`，写在几乎每个入口第一行，默认是空宏，要使用者实现才会报错（`lwip/src/include/lwip/opt.h:227`）。

第三层是防重入。协议栈处理一个包的时候会调程序的回调，回调里程序可能调 `tcp_output` 发数据，这时真发包就会和刚才收的包的处理交叉。办法是用一个全局变量记下正在处理哪条连接，`tcp_output` 发现是这一条就直接返回：

源码 `lwip/src/core/tcp_out.c:1262-1264`：

```c
  if (tcp_input_pcb == pcb) {
    return ERR_OK;
  }
```

包处理完，`tcp_input` 自己调一次 `tcp_output` 补上（`lwip/src/core/tcp_in.c:552-553`）。Linux 是程序占着，包等；lwIP 是包在处理，程序的发送等。同一个问题，两个方向。

最像待办队列的是 `refused_data`，只有一个槽：程序的收包回调返回非 OK，表示现在收不了，协议栈把这一包存进去；这条连接再来带数据的包直接丢掉，每 250 毫秒再把存着的这一包交给程序一次（`lwip/src/core/tcp_in.c:511-519`、`lwip/src/core/tcp.c:1512-1520`）。上限是一包，不是 Linux 待办队列那样的字节上限。

Linux 一侧是这样：软中断里先拿连接记录的自旋锁，再看程序有没有占着，占着就进待办队列：

源码 `linux/net/ipv4/tcp_ipv4.c:2318-2324`：

```c
	if (!sock_owned_by_user(sk)) {
		ret = tcp_v4_do_rcv(sk, skb);
	} else {
		if (tcp_add_backlog(sk, skb, &drop_reason))
			goto discard_and_relse;
	}
	bh_unlock_sock(sk);
```

这段在做什么：程序没占着，包当场处理；占着，就排进待办队列，放锁时由程序自己处理。第五篇 §3.6 把 echo 实验真跑了一遍，10 个包里有 4 个走了待办队列。

Linux 为什么不这么做，它为什么能：Linux 的收包在软中断里，可以在多个 CPU 上同时发生，程序的系统调用也在多个 CPU 上同时跑；整个协议栈一把锁，连接多了锁就成了瓶颈，所以锁分到每条连接上，一条连接上两边撞车时用待办队列排先后（C8·一台机器上很多程序）。第五篇 §9 里这个队列有字节上限：程序占着 8 秒、上限 104960 字节时，约 100 KB 的包进了队列，丢了 1844 到 1845 个。lwIP 能整个协议栈串行，是因为目标设备通常一个核，连接少，默认连接记录池里只有 5 条（`lwip/src/include/lwip/opt.h:447`），串行不会成为瓶颈。C7·进程不一定在场 的要求还在：程序占着记录时包不能去改它，办法从"包排队等"换成了"轮流跑"。

代价：全局锁持有期间，别的线程要用协议栈都得等；这套规矩靠使用者遵守，违反了没有人报错（断言默认是空的）；`opt.h:186-190` 的注释对系统互斥量提了要求。没有查到公开的测量。

### §4.5 找连接记录是沿链表挨个比

它怎么做：没有哈希表（在 `tcp.c`、`tcp_in.c`、`tcp_out.c`、`tcp.h`、`tcp_priv.h`、`main_page.h` 里按整词搜 `hash`，没有命中）。一个包到了，`tcp_input` 沿活动连接的链表从头比到尾，比的仍是两端地址加端口四个数，命中的挪到链表头：

源码 `lwip/src/core/tcp_in.c:262-273`：

```c
    if (pcb->remote_port == tcphdr->src &&
        pcb->local_port == tcphdr->dest &&
        ip_addr_eq(&pcb->remote_ip, ip_current_src_addr()) &&
        ip_addr_eq(&pcb->local_ip, ip_current_dest_addr())) {
      /* Move this PCB to the front of the list so that subsequent
         lookups will be faster (we exploit locality in TCP segment
         arrivals). */
      LWIP_ASSERT("tcp_input: pcb->next != pcb (before cache)", pcb->next != pcb);
      if (prev != NULL) {
        prev->next = pcb->next;
        pcb->next = tcp_active_pcbs;
        tcp_active_pcbs = pcb;
```

这一段在做什么：四个数都对上就是这条连接；不是第一个的话，把它摘出来放到链表头，这样下一个包更快找到。注释写的理由是 TCP 包到达有局部性。没命中的包依次去 TIME_WAIT 链表、监听链表找（`lwip/src/core/tcp_in.c:286`、`:318`），都没有就回 RST（`lwip/src/core/tcp_in.c:575-582`）。

Linux 为什么不这么做，它为什么能：Linux 服务器上连接数以万计，每个包线性扫一遍的代价和连接数成正比，所以用全机一张哈希表，按四个数算出格子号再沿那一格的链找（C8·一台机器上很多程序：要从很多条连接里很快分出是哪一条；第五篇 §6）。第五篇 §6 把算格子的办法改成只用本地端口，让 20000 条连接全进一格，链长变成 20000：最先建的那条一来一回的中位数，从 25.6 微秒变成 1176 微秒。这是 Linux 上把哈希退化成一条链的实验，不是 lwIP 的测量。lwIP 默认最多 5 条活动连接（`lwip/src/include/lwip/opt.h:447`），链最长 5 条，扫链表比维护哈希表省代码、省内存。

代价：连接多了线性变慢，"挪到链表头"又只对有局部性的负载有用。代码和文档里都没有写连接多到多少会出问题，调到几百几千条时耗时多少，没有查到公开的测量，也没有跑过。

### §4.6 内存是编译时定死大小的池子，用光了会杀掉别的连接

它怎么做：因为设备内存只有几十 KB，而且总量编译时就知道（C8·一台机器上很多程序 在这里换成了"预先划好"），lwIP 把内存分成固定大小的池子，每种东西一个池子，个数在编译时写死。池子的种类列在 `lwip/src/include/lwip/priv/memp_std.h`，总大小编译时就算好：

源码 `lwip/src/include/lwip/priv/memp_std.h:50-52`：

```c
LWIP_MEMPOOL(TCP_PCB,        MEMP_NUM_TCP_PCB,         sizeof(struct tcp_pcb),        "TCP_PCB")
LWIP_MEMPOOL(TCP_PCB_LISTEN, MEMP_NUM_TCP_PCB_LISTEN,  sizeof(struct tcp_pcb_listen), "TCP_PCB_LISTEN")
LWIP_MEMPOOL(TCP_SEG,        MEMP_NUM_TCP_SEG,         sizeof(struct tcp_seg),        "TCP_SEG")
```

这些个数的默认值：

| 配置项 | 默认值 | 出处 | 含义 |
|---|---|---|---|
| `MEMP_NUM_TCP_PCB` | 5 | `lwip/src/include/lwip/opt.h:447` | 同时活动的连接记录个数（不含监听） |
| `MEMP_NUM_TCP_SEG` | 16 | `lwip/src/include/lwip/opt.h:463` | 同时排在队列里的段个数，所有连接合计 |
| `TCP_MSS` | 536 | `lwip/src/include/lwip/opt.h:1353` | 最大段长（字节） |
| `TCP_WND` | 4×MSS，即 2144 | `lwip/src/include/lwip/opt.h:1299` | 接收窗口（字节） |
| `TCP_SND_BUF` | 2×MSS，即 1072 | `lwip/src/include/lwip/opt.h:1383` | 每条连接的发送缓冲区（字节） |

池子用光了怎么办，因池子不同而不同。连接记录池最特别：`tcp_alloc` 不立刻失败，而是一级一级杀别的连接腾位置。先补发卡在待发 FIN 上的，再杀最老的 TIME_WAIT，再杀最老的 LAST_ACK、最老的 CLOSING，最后杀"优先级比新连接低的最老的活动连接"，每杀一次重试一次，全不行才返回 NULL。前一级的开头是：

源码 `lwip/src/core/tcp.c:1844-1851`：

```c
  pcb = (struct tcp_pcb *)memp_malloc(MEMP_TCP_PCB);
  if (pcb == NULL) {
    /* Try to send FIN for all pcbs stuck in TF_CLOSEPEND first */
    tcp_handle_closepend();

    /* Try killing oldest connection in TIME-WAIT. */
    LWIP_DEBUGF(TCP_DEBUG, ("tcp_alloc: killing off oldest TIME-WAIT connection\n"));
    tcp_kill_timewait();
```

最后一级是：

源码 `lwip/src/core/tcp.c:1866-1871`：

```c
        if (pcb == NULL) {
          /* Try killing oldest active connection with lower priority than the new one. */
          LWIP_DEBUGF(TCP_DEBUG, ("tcp_alloc: killing oldest connection with prio lower than %d\n", prio));
          tcp_kill_prio(prio);
          /* Try to allocate a tcp_pcb again. */
          pcb = (struct tcp_pcb *)memp_malloc(MEMP_TCP_PCB);
```

优先级是连接记录里的 `prio`，程序用 `tcp_setprio` 设，同一优先级里选不活动时间最长的（`lwip/src/core/tcp.c:1710-1750`）。其他池子用光就比较温和：段池用光，`tcp_write` 返回 `ERR_MEM`，不改记录里的任何状态，程序等 `sent` 回调再试（`lwip/src/core/tcp_out.c:463-465`）；收包的 pbuf 池用光，这个包丢掉。发送缓冲区不够时，`tcp_write` 也是直接返回 `ERR_MEM`，不睡（`lwip/src/core/tcp_out.c:324-328`）。文档说怎么发现池子太小：打开统计以后，某个池子的 `err` 计数大于 0，就说明它可能太小（`lwip/doc/doxygen/main_page.h:212-219`）。

Linux 为什么不这么做，它为什么能：Linux 的内存运行时按需分配，每条连接有发送、接收缓冲区的上限，全机还有一个 TCP 内存上限（第五篇 §13）；连接数由内存和文件描述符决定，没有"同时 5 条"这样的编译常数。Linux 的办法是给每条连接和全机各设一个内存上限；没有查到它会为了腾位置去杀另一条连接。一台机器上要跑多少连接、需要多少内存，编译时不可预知（C8·一台机器上很多程序），所以只能运行时管。第五篇 §13 把发送缓冲区的检查去掉以后，对方一个字节都不读时，write 一直收下 1610612736 字节才被脚本停住，全机 TCP 内存涨到上限的约 4.4 倍。lwIP 能预先划好，是因为设备内存总量编译时就知道，预留好反而最可预测。

代价：池子大小要使用者自己调，调小了连接数和吞吐低，调大了浪费内存。Dunkels 2003 年的论文（存档 `A-01-dunkels-mobisys2003.txt`）量过：发送窗口从 500 字节调到 11000 字节，lwIP 的总内存从约 5 KB 涨到约 16 KB（条件是嵌入式设备上跑简单的 Web 服务器，下载 200 MB 的文件）。另外，接收窗口 `TCP_WND` 是固定的编译常数，不像 Linux 那样随缓冲区自动调大（第五篇 §13），默认只有 2144 字节，程序读完数据还要自己调 `tcp_recved` 把窗口还回去。

### §4.7 底稿和发出去的是同一个 pbuf

它怎么做：Linux 为了让重发时手里还有原件（C1·发包带上指纹），发送队列里留一份底稿，真正发出去的是克隆出来的另一个头，两个头共用同一块数据（第五篇 §7）。lwIP 不另存底稿：同一个段、同一个 pbuf，先在 `unsent` 队列里，发出去就挪到 `unacked` 队列，被确认才释放。发的时候直接在 pbuf 前面原地写 TCP 头（`lwip/src/core/tcp_out.c:1561`），再直接交给 IP 层（`lwip/src/core/tcp_out.c:1611`），没有副本。

这样多出来一个问题：网卡驱动如果把这个 pbuf 排进自己的发送队列、还没真发走，这时重发就会改到驱动手里的数据。lwIP 靠引用计数（`ref`）判断：规矩是驱动排队时调 `pbuf_ref` 把计数加一，重发前检查：

源码 `lwip/src/core/tcp_out.c:1440-1446`：

```c
  /* We only need to check the first pbuf here:
     If a pbuf is queued for transmission, a driver calls pbuf_ref(),
     which only changes the ref count of the first pbuf */
  if (seg->p->ref != 1) {
    /* other reference found */
    return 1;
  }
```

这一段在做什么：只查第一个 pbuf 的计数，不是 1，说明别处还拿着，就放弃这一次重发（`lwip/src/core/tcp_out.c:1635`、`:1728` 的两个重发入口都先查）。收方向乱序的段存进乱序队列（`ooseq`）时，只复制 `tcp_seg` 这个小结构，pbuf 只加引用计数（`lwip/src/core/tcp.c:1666-1680`）。程序调 `tcp_write` 时还能选拷贝或者只引用：不给 `TCP_WRITE_FLAG_COPY` 就不拷贝，数据在被确认前必须不变（`lwip/src/core/tcp_out.c:364-368`）；Linux 的 write 总是把数据拷进内核。

Linux 为什么不这么做，它为什么能：Linux 的包要经过很多层（TCP、IP、流量控制、驱动、网卡 DMA），不同层、不同 CPU 可能同时拿着同一份数据，所以发出去的必须是独立的 `sk_buff` 头，数据区靠计数共用；Linux 还要把几十个包的数据装进一个大容器往下走（第五篇 §16）。第五篇 §7 把共用去掉，每次发送都把整份数据另拷一份：传 16 GiB，没改的内核 1.05 秒，改过的 2.26 秒（九次的中位数；用时为什么变长，第五篇没有查清）。lwIP 一次处理一个包，往下交的单位最大一个 MSS，pbuf 在 `unsent` 和 `unacked` 之间挪就够了。至于驱动那一头，这是读 `lwip/src/core/tcp_out.c:1440-1446` 的注释和代码推的，没有逐个驱动核对：多数驱动大概是把数据拷到网卡缓冲就返回，pbuf 返回后就能重用，只有异步发送的驱动才需要 `pbuf_ref` 这套规矩。

代价：引用计数要靠驱动守规矩，而且只检查第一个 pbuf 的计数；`tcp_output_segment` 会原地改 pbuf 的 `payload` 和 `len`，同一个段重发前必须确保没人在读它。没有查到公开的测量。

### §4.8 躲不掉的几样

协议没变，躲不掉的是要解决的问题，不一定是解法的每个细节：重发要有定时器，窗口要有两个，路满了只能靠发送方自己试。下面把 lwIP 的数和 Linux 7.0 的数并排。两边的超时算法都是 Jacobson 和 Karels 的平滑往返时间加偏差，lwIP 的注释直接写"taken directly from VJs original code in his paper"（`lwip/src/core/tcp_in.c:1379`）。

| 项 | lwIP（`opt.h` 默认值） | Linux 7.0 |
|---|---|---|
| 初始重发超时 | 3000 毫秒（`lwip/src/include/lwip/opt.h:1375`） | 1 秒（`linux/include/net/tcp.h:169`） |
| 往返时间的精度 | 一格 500 毫秒（`lwip/src/include/lwip/priv/tcp_priv.h:125`） | 微秒（`srtt_us`） |
| 重发超时有没有下限 | 代码里没有设；实际最短是一个 500 毫秒的滴答（`lwip/src/core/tcp.c:1275-1279`） | 200 毫秒（`linux/include/net/tcp.h:164`） |
| 退避 | 每次超时翻倍，最多翻 7 次（`lwip/src/core/tcp.c:163`） | 每次翻倍，上限 120 秒（`linux/include/net/tcp.h:162`） |
| 数据重发多少次放弃 | 12 次（`lwip/src/include/lwip/opt.h:1306`） | 15 次（`linux/include/net/tcp.h:119`） |
| 快速重发的触发 | 3 个重复确认，只重发一个段（`lwip/src/core/tcp_in.c:1247`） | 3 个重复确认，另有按时间判丢的路（第五篇 §11） |
| 选择确认 | 不处理对方发来的块（`lwip/src/core/tcp_in.c:1987-2073`） | 默认开（`linux/net/ipv4/tcp_ipv4.c:3539`） |
| 初始拥塞窗口 | 536 字节段时 4 个 MSS（`lwip/src/core/tcp_in.c:69`） | 10 个包（`linux/include/net/tcp.h:271`） |
| 超时后拥塞窗口 | 1 个 MSS（`lwip/src/core/tcp.c:1305`） | 在途包数加 1（`linux/net/ipv4/tcp_input.c:2573`） |
| 拥塞算法能不能换 | 不能（在 `tcp*.c` 里搜 `ca_ops` 无命中） | 能；第五篇 §2.1 自己编的内核默认 cubic |
| 零窗口询问 | 1.5 到 60 秒，探 12 次后杀连接（`lwip/src/core/tcp.c:166`） | 间隔翻倍，下限 200 毫秒，上限 120 秒（`linux/include/net/tcp.h:1588`） |
| 延迟确认 | 每两个包确认一次，否则最多等 250 毫秒（`lwip/src/core/tcp.c:1496`） | 40 到 200 毫秒（`linux/include/net/tcp.h:152`） |

重发超时的下限。lwIP 里给超时赋值的地方一共四处：建连接时的初值（`lwip/src/core/tcp.c:1906`），收到确认后按往返时间重算的两处（`lwip/src/core/tcp_in.c:1272`、`lwip/src/core/tcp_in.c:1387`），超时以后加倍的一处（`lwip/src/core/tcp.c:1293`）。四处都没有设下限，只有加倍那一处设了上限。但超时是按 500 毫秒一格记的，到没到点也是每 500 毫秒查一次（`lwip/src/core/tcp.c:1275-1279`），所以最短也要等到下一个滴答。局域网上算出来实际是几格，没有跑，不写。

放弃时间是按源码里的数算出来的，不是量的。没有往返时间样本时，初值是 3000 毫秒除以 500 毫秒一格，即 6 格，第一次等 3 秒；第 k 次超时之后，下一次等的时间是 6 格左移 `tcp_backoff` 数组里的数，数组前七个是 1、2、3、4、5、6、7，之后一直是 7（`lwip/src/core/tcp.c:163-164`、`:1291-1293`）。所以依次等 3、6、12、24、48、96、192 秒，之后每次 384 秒。数据重发满 12 次，下一个滴答连接被杀（`lwip/src/core/tcp.c:1232-1237`）：3+6+12+24+48+96+192 = 381 秒，加 5×384 = 1920 秒，合计约 2301 秒，约 38 分钟。这个算式忽略了滴答取整，并假设始终没有往返时间样本，没有实测，也没有查到别人量过。

两边在这几样上一点没变：要靠编号和确认判断丢包（C1·发包带上指纹），超时要靠量出来的往返时间（C3·延迟不可预知），对方的窗口只能由对方通告（C4·对方能收多少只有对方知道），路满了只能由发送方自己试，慢启动、拥塞避免、丢包后减窗都在（C5·路上容量没人报）。Nagle 也在，lwIP 是经典版（只要有一个没确认的包就等），Linux 7.0 是 Minshall 版（只有最近发的小包还没确认才等）（`lwip/src/include/lwip/priv/tcp_priv.h:100-105`、`linux/net/ipv4/tcp_output.c:2185`）。lwIP 不处理或默认关的：选择确认的发送端处理、可换的拥塞算法、时间戳、窗口缩放（接收窗口最大 65535）、syncookie、TSO 和 GRO、每条连接自己的定时器、哈希表。lwIP 的代码也小得多：x86 上整个 lwIP 14588 字节，其中 TCP 9192 字节（Dunkels 2003 年的论文，存档 `A-01-dunkels-mobisys2003.txt`）。

### §4.9 和硬条件对一下

| 硬条件 | 在 lwIP 里 | 依据 |
|---|---|---|
| C1·发包带上指纹 | 成立，留底稿的办法不同（同一个 pbuf 挪队列） | §4.7、§4.8 |
| C2·到的次序不保证 | 成立，乱序的段存进乱序队列；这一节没有单独展开 | §4.7 |
| C3·延迟不可预知 | 成立，往返时间的精度粗到 500 毫秒一格 | §4.2、§4.8 |
| C4·对方能收多少只有对方知道 | 成立，接收窗口是编译常数，程序读完要自己调 `tcp_recved` 归还 | §4.6、§4.8 |
| C5·路上容量没人报 | 成立，起步值和减窗的办法不同，不能换算法 | §4.8 |
| C6·两端只能靠包对齐状态 | 成立，握手时直接分配完整记录，没有小记录和 syncookie | §4.2 |
| C7·进程不一定在场 | 回调接口里不成立，顺序接口里换了地方成立 | §4.3、§4.4 |
| C8·一台机器上很多程序 | 变弱，连接少、程序少，全机上限由池子大小代替 | §4.5、§4.6 |

这一节可以带走的做法：一，内存预算在编译时定死的系统，要事先规定"满了牺牲谁"的次序，lwIP 在 `tcp_alloc` 里按"待发的 FIN、TIME_WAIT、LAST_ACK、CLOSING、低优先级的活动连接"一级一级来，出处在 §4.6。二，一处代码在处理事件的时候，可能被它自己调出去的回调又叫回来，这时可以记下"正在处理谁"，把回来的动作推迟到事件处理完，lwIP 的 `tcp_input_pcb` 就是这样，出处在 §4.4。

问题：lwIP 里连接记录仍是协议栈里的一个结构体；如果换成另一个协议 QUIC，连接是应用进程里的一个对象，程序死了连接就跟着没了，C7·进程不一定在场 还怎么成立（§5）。

## §5 QUIC：规范和 quiche

先说结论：quiche（Cloudflare 的 QUIC 库）把连接做成程序内存里的一个对象，库不收包、不设定时器，由程序的循环调 `recv`、`send`、`on_timeout` 推着走。十二个零件里，和 Linux 基本一样的只有拥塞窗口；包找连接记录、包的容器、三个入口、重发的两条路、两个缓冲区、定时器、小包合并和延迟确认七样做法不同；两个对象、锁和待办队列、握手时排队的两个地方、网卡一侧的合并和拆分四样在库里没有。最要紧的一处：C7·进程不一定在场 这一条它没有去满足，连接记录在程序里，进程一死就没有谁再发包。两个实验各一个数：断网时杀进程，TCP 的数据在恢复转发后 6.78 秒送到，QUIC 一个包也没再发，服务端等到第 59.02 秒空闲超时才结束连接；中途换地址，TCP 的旧连接 20 秒没发出一个包，QUIC 3.0 毫秒迁移完成，同一条连接接着用。

### §5.1 整体的样子：连接放在哪，谁在推着它走

quiche 是一个库，不是一个服务。它不开 socket，不起线程，不设系统定时器。`quiche/README.md:9-12` 写明：库只提供处理包和连接状态的低层接口，收发数据和带定时器的事件循环由程序自己提供。一条 QUIC 连接是一个结构体 `Connection`（`quiche/quiche/src/lib.rs:1381`），放在程序进程的内存里，没有 fd，内核里也没有和它对应的东西。

先说几个 QUIC 的词，后面要用。连接 ID 是包头里带的一串字节，标明这个包属于哪条连接。帧是包里装的一条条消息，数据、确认、窗口更新各是一种帧。流是一条连接里并行的多条互不相干的字节流。包号是每个包的编号，只增不重复。路径是一对本端地址和对方地址。

程序怎么把数据交给它：只能通过流。写用 `stream_send`（`lib.rs:6078`），读用 `stream_recv`（`lib.rs:5830`），没有连接一级的字节流。

包从哪进来：程序自己开一个普通的 UDP socket，读到一个数据报，自己判断它属于哪条连接，把字节和收包信息（本端地址、对方地址）交给 `recv`（`lib.rs:2916`）。包往哪出去：程序调 `send`（`lib.rs:3916`），库在程序给的缓冲区里写好一个 UDP 数据报，返回长度和目的地址，程序再自己 `sendto`；没有东西可发时返回 `Error::Done`。

谁在推着连接走：只有程序的循环。库用 `timeout()`（`lib.rs:7218`）告诉程序最多再等多久，到点程序调 `on_timeout()`（`lib.rs:7233`）。`recv`、`send`、`on_timeout` 都是 `&mut self` 的方法。在 `quiche/quiche/src/` 下搜 `thread::`、`Mutex`、`RwLock`，只在测试代码里搜到一处 `std::thread::sleep`（`quiche/quiche/src/recovery/mod.rs:3302`）。仓库里的示例程序和命令行程序都是单线程的 `mio` 事件循环。

下表里 `lib.rs` 指 `quiche/quiche/src/lib.rs`，`recovery/` 指 `quiche/quiche/src/recovery/`，`examples/` 指 `quiche/quiche/examples/`。

| 结构体（字段） | 位置 | 是什么 |
|---|---|---|
| `Connection` | `lib.rs:1381` | 一条连接的全部状态，没有 fd |
| `Connection.ids` | `lib.rs:1389`、`quiche/quiche/src/cid.rs:223` | 两张连接 ID 表：本端给对方用的、对方给本端用的 |
| `Connection.paths` | `lib.rs:1431`、`quiche/quiche/src/path.rs:646` | 已知的路径；键是（本端地址，对方地址） |
| `Path` | `quiche/quiche/src/path.rs:153` | 一条路径：是否验证过、三倍额度余额、自己的往返时间和拥塞窗口 |
| `Connection.streams` | `lib.rs:1510` | 流表；每条流有自己的收发缓冲区 |
| `ClientMap`（示例服务端） | `examples/server.rs:50` | 程序里存连接的表，键是连接 ID |

`Connection` 定义的开头（后面的字段，`paths`、`streams` 等，行号在上表里）：

源码 `quiche/quiche/src/lib.rs:1381-1398`：

```
pub struct Connection<F = DefaultBufFactory>
where
    F: BufFactory,
{
    /// QUIC wire version used for the connection.
    version: u32,

    /// Connection Identifiers.
    ids: cid::ConnectionIdentifiers,

    /// Unique opaque ID for the connection that can be used for logging.
    trace_id: String,

    /// Packet number spaces.
    pkt_num_spaces: [packet::PktNumSpace; packet::Epoch::count()],

    /// The crypto context.
    crypto_ctx: [packet::CryptoContext; packet::Epoch::count()],
```

![§5 QUIC（quiche）整体的样子](pics/06-b-shape.svg)

图的左边是 Linux 的 TCP，右边是 QUIC（quiche）；同一样东西画在同一个位置，没有的地方留空，标"没有"。

和第五篇 §0 的"一个结构体、三个入口、一把锁"对一下。结构体这一点相同：一条连接就是一个结构体。其余三处不同。结构体在程序的内存里，不在内核里。三个入口（`recv`、`send`、`on_timeout`）都是程序自己的循环在调，没有软中断，也没有别的上下文打断它。锁和待办队列在库里没有（§5.3）。

### §5.2 十二个零件逐个对

下表第三列的路径，`lib.rs` 指 `quiche/quiche/src/lib.rs`，`recovery.rs` 指 `quiche/quiche/src/recovery/congestion/recovery.rs`，`examples/` 指 `quiche/quiche/examples/`，规范的路径从 `rfc/` 写起。

| 零件 | 有没有 | 放在哪 | 怎么做的 | 和 Linux 比 |
|---|---|---|---|---|
| 01 两个对象 | 没有，只有一个 `Connection` | `lib.rs:1381`；`rfc/rfc9000.txt:3098` | 连接是程序里的结构体，没有 fd 到连接记录的两层 | 没有这样东西 |
| 02 包找连接记录 | 有，凭连接 ID | `examples/server.rs:50`；`rfc/rfc9000.txt:1274` | 程序用一张表按目的连接 ID 找；库只管连接里的路径 | 不一样 |
| 03 包的容器 | 没有包对象 | `lib.rs:3916`；`quiche/quiche/src/recovery/mod.rs:443` | 数据报只在程序给的缓冲区里；底稿是流的发送缓冲区 | 不一样 |
| 04 三个入口 | 有三个，都在程序的循环里 | `lib.rs:2916`、`3916`、`7233` | `recv`、`send`、`on_timeout`；没有软中断 | 不一样 |
| 05 一把锁和待办队列 | 没有 | `lib.rs:1541` | 方法都是 `&mut self`；没有包排队等程序 | 没有这样东西 |
| 06 握手时排队的两个地方 | 没有这两个队列 | `lib.rs:1690`、`1942` | 握手中的连接是完整的 `Connection`；Retry 加令牌 | 不一样 |
| 07 重发的两条路 | 有，换了形状 | `recovery.rs:223`、`755` | 包号不重用，重发的是帧；探测超时不降窗口 | 两条路一样，重发的东西不一样 |
| 08 拥塞窗口 | 有 | `quiche/quiche/src/recovery/congestion/cubic.rs` | 默认 CUBIC，起步 10 个包，每条路径一份 | 一样 |
| 09 两个缓冲区 | 有，分流和连接两层 | `quiche/quiche/src/flowcontrol.rs:39`；`lib.rs:9174` | 每条流一个窗口，连接另有总窗口；写不下返回 `Done` | 不一样 |
| 10 连接身上的定时器 | 有，四种 | `lib.rs:7184` | 汇总成 `timeout()` 一个值；没有零窗口询问、延迟确认、保活 | 不一样（Linux 有五个） |
| 11 小包合并和延迟确认 | 没有 Nagle，没有延迟确认定时器 | `lib.rs:4643` | 数据不攒；确认在下一次 `send` 时带上 | 不一样 |
| 12 网卡一侧的合并和拆分 | 库里没有；命令行服务端可选 | `quiche/apps/src/sendto.rs:33` | 库一次给一个数据报；命令行服务端用 `UDP_SEGMENT` | 不一样 |

十二样归成三堆。基本一样的一样：08 拥塞窗口（数并排放在 §5.10）。不一样的七样：02 包找连接记录、03 包的容器、04 三个入口、07 重发的两条路、09 两个缓冲区、10 连接身上的定时器、11 小包合并和延迟确认。没有的四样：01 两个对象、05 一把锁和待办队列、06 握手时排队的两个地方、12 网卡一侧的合并和拆分（命令行服务端可选，库里没有）。01、04、05 放 §5.3，02 放 §5.5，07、03 放 §5.7，09 放 §5.8，06 放 §5.9，08 放 §5.10。10 不单开小节，表里已经说完（空闲、丢包检测、密钥更新、关闭收尾四种，汇总在 `lib.rs:7195-7208`；在 `lib.rs` 里搜 `persist`、`keepalive`、`nagle` 都没有搜到）；11、12 不单开小节，在下面说完。

11 小包合并和延迟确认：库里没有 Nagle，数据写进流以后，下一次 `send` 就按窗口余额把能发的发出去。确认没有定时器：收到要确认的包时记一个标志（`lib.rs:3803-3804`），下一次 `send` 把 ACK 帧放进发出的包（`lib.rs:4643-4680`）。规范要求至少每收到两个要确认的包回一次确认，`max_ack_delay` 默认 25 毫秒（`rfc/rfc9000.txt:4179-4180`、`rfc/rfc9000.txt:5748-5755`）。程序读完一批包才调 `send`，所以一批包大概回一个确认；这是读代码推出来的，没有抓包验证。

12 网卡一侧的合并和拆分：库一次只写一个数据报。示例程序和命令行客户端没有批量发。命令行服务端先试着给 socket 设 `UDP_SEGMENT`，成功就一次把多个数据报交给内核；真正用它还要先设成 `SO_TXTIME`，缺一个就退回逐个 `send_to`（`quiche/apps/src/bin/quiche-server.rs:59-101`、`quiche/apps/src/sendto.rs:107-125`）。`sendmmsg` 和 GRO 只出现在仓库里另外两个 crate（`datagram-socket`、`tokio-quiche`），这次没有细读。命令行服务端的 GSO 是否真的生效，没有跑过。

### §5.3 连接是进程里的一个对象，库不收包、不设定时器（零件 01、04、05）

它怎么做：库只管状态，不管收发。程序要自己写一个循环，把包和时间交给库。

示例客户端的循环按下面的顺序调库，行末是出处，路径从 `examples/client.rs` 起：

```
connect                       lib.rs:1769   （程序调，examples/client.rs:112）
poll(conn.timeout())          examples/client.rs:140
  events 为空：on_timeout     lib.rs:7233
  否则 recv_from、conn.recv   lib.rs:2916
  stream_send                 lib.rs:6078
  stream_recv                 lib.rs:5830
conn.send 循环，直到 Done      lib.rs:3916
```

`timeout()` 只是算出"还要等多久"，没有任何定时器真的挂在库里：

源码 `quiche/quiche/src/lib.rs:7218-7228`：

```
    pub fn timeout(&self) -> Option<Duration> {
        self.timeout_instant().map(|timeout| {
            let now = Instant::now();

            if timeout <= now {
                Duration::ZERO
            } else {
                timeout.duration_since(now)
            }
        })
    }
```

程序要自己保证到点调 `on_timeout`。示例服务端把所有连接的 `timeout()` 取最小值交给 `poll`（`examples/server.rs:121`），上面还留着一条 `TODO: use event loop that properly supports timers`（`examples/server.rs:120`）。

`close` 也是同样的分工。它只记下错误码（`lib.rs:7735-7740`），要等程序接着调 `send`，关闭帧才发出去；一个包都没成功处理过时（`recv_count == 0`），连接直接标记为关闭，不发任何包（`lib.rs:7742-7745`）。

锁和待办队列：`Connection` 的方法都是 `&mut self`，同一时刻只有程序的一次调用在改连接，所以没有锁。包不会在程序占着连接的时候到达，因为包只有程序读出来、自己调 `recv` 才进连接。唯一接近待办队列的有两处：密钥还没到时先存着的包，最多 10 个（`lib.rs:1541`、`lib.rs:485`）；收到的路径探测队列，默认最长 3（`lib.rs:475`）。

#### §5.3.1 一步一步说：为什么这里不需要锁，也不需要待办队列

先说结论：锁是给"两处同时改同一份东西"用的，待办队列是给"一处占着的时候，另一处送来的东西先放哪"用的。quiche 里同一时刻只有一处在改连接，所以两样都用不上。下面分五步说。

第一步，Linux 的 TCP 为什么有两处。连接记录在内核里，会改它的有程序的系统调用，也有收包的软中断。软中断不看程序在做什么：包一到它就跑，可能在另一个 CPU 上，也可能打断程序正在跑的系统调用。所以会出现这样的时刻：程序正在 `read` 里改这份记录，一个新包到了，软中断也要改它。这就是两处。于是记录上要有一把锁；软中断又不能停下来等程序，所以它把包先放进待办队列，程序放锁时自己处理（第五篇 §9）。第五篇 §3.6 量过：echo 实验的 10 个包里，有 4 个到的时候程序正占着记录，进了待办队列。

第二步，QUIC 的包到了以后停在哪。内核不认识 QUIC，它看到的只是一个发给某个 UDP 端口的数据报。内核做的事到"把这个数据报挂到那个 UDP socket 的接收队列的队尾"为止（`linux/net/ipv4/udp.c:1700` 的 `__udp_enqueue_schedule_skb`，挂队尾在 `linux/net/ipv4/udp.c:1778`）。QUIC 的连接记录在程序的内存里，内核碰不到它，也不知道有它。

第三步，谁把包从那个队列里拿出来交给连接。只有程序自己。示例服务端的循环开头是这样的：

源码 `quiche/quiche/examples/server.rs:117-123`：

```
    loop {
        // Find the shorter timeout from all the active connections.
        //
        // TODO: use event loop that properly supports timers
        let timeout = clients.values().filter_map(|c| c.conn.timeout()).min();

        poll.poll(&mut events, timeout).unwrap();
```

这段在做什么：一个无限循环，每一圈先问所有连接"最多还能等多久"，再睡在 `poll` 上，等 UDP socket 上有包或者时间到。醒来以后，这一个线程按顺序做三件事：时间到了就调 `on_timeout`（`examples/server.rs:134`）；有包就用 `recv_from` 从 UDP socket 读一个出来（`examples/server.rs:139`），交给那条连接的 `recv`（`examples/server.rs:295`）；最后调 `send` 把要发的包发出去（`examples/server.rs:344`）。做完回到循环开头。

第四步，把"程序正忙的时候包到了"这件事在两边各走一遍。

| | Linux 的 TCP | QUIC（quiche） |
|---|---|---|
| 程序正在做什么 | 在 `read` 里，占着连接记录 | 在 `recv` 里，处理上一个包 |
| 新包到了，谁先碰到它 | 软中断，马上就要改连接记录 | 内核的 UDP，只把它挂到 UDP socket 的接收队列上 |
| 这时有没有第二处要改连接记录 | 有，软中断 | 没有，除了程序自己没有谁碰得到它 |
| 新包先放在哪 | 连接记录上的待办队列 | 内核里那个 UDP socket 的接收队列 |
| 什么时候处理 | 程序放锁的时候 | 程序这一圈做完，回到 `recv_from` 读到它的时候 |

所以不需要锁，是因为改连接记录的从头到尾只有程序的这一个循环，一次做一件事。不需要待办队列，是因为"程序忙的时候包先放哪"这件事还在，只是放的地方换了：放在内核的 UDP socket 的接收队列里，那是内核已有的东西，不用库再做一个。那个队列有上限，是 UDP socket 的接收缓冲区大小（`linux/net/ipv4/udp.c:1714`），满了内核就丢包，QUIC 靠自己的重发补回来。

库的写法也把这一点定死了：`recv`、`send`、`on_timeout` 的第一个参数都是 `&mut self`（`quiche/quiche/src/lib.rs:2916`、`3916`、`7233`）。在 Rust 里这表示调用的人独占这个对象，编译器不允许两处同时调。

第五步，另外两种说法为什么不对。

- "因为 QUIC 比 TCP 新，设计上不需要锁"：不对。lxin/quic 实现的是同一个 QUIC，把连接记录放进内核以后，锁、占用标记、待办队列全都有（§6.3）。要不要锁，看的是连接记录放在哪、有几处会改它，不看协议。
- "因为内核的 UDP 已经替它加了锁"：只对了一小半。UDP socket 的接收队列确实有一把锁（`linux/net/ipv4/udp.c:1753`），但它管的是那个队列：软中断往队尾挂包、程序从队头取包，这两处不能撞。它不管 QUIC 的连接记录，内核根本不知道有这份记录。

一个类比（只是类比）：单线程的 Redis。所有命令由一个线程一条一条执行，所以它的数据结构不用加锁；这条命令没执行完的时候，别的客户端发来的命令在各自 socket 的缓冲区里等着。quiche 的连接和它是同一种安排。Linux 的 TCP 更像多个会话同时改同一行的数据库：要有行锁，等锁的要排队。

代价在 §5.4 的对照里量到了：把客户端进程暂停（`kill -STOP`），从第 11.41 秒到第 35.03 秒 client 的网卡上一个包也没有；进程一继续，立刻发出 3 个包。程序不转，循环就不转，连接上的任何事都不会发生，包括重发和定时器。那次实验里网是断的，暂停期间没有包到 client，所以"包在 UDP 接收队列里等着"这一幕没有直接量到，是读上面两段源码得到的。

#### §5.3.2 追问：两个线程同时处理同一条连接的包，会怎样

先说结论：不行。内核的 UDP 不知道哪个数据报属于哪条 QUIC 连接，它不会替程序保证"同一条连接的包只到一个线程"。两个线程一旦同时拿到同一条连接的包，就回到了 §5.3.1 第一步的情形：两处同时改同一份记录。库里没有锁，所以程序要自己做两件事里的一件：给连接加一把锁，或者保证一条连接只归一个线程管。下面分五步说。

第一步，一个 UDP socket、两个线程都在 `recv_from`，内核怎么分。接收队列只有一条。哪个线程先走到取包的这几行，就拿走队头的那个数据报：

源码 `linux/net/ipv4/udp.c:1992-1999`：

```
			spin_lock_bh(&queue->lock);
			skb = __skb_try_recv_from_queue(queue, flags, off, err,
							&last);
			if (skb) {
				if (!(flags & MSG_PEEK))
					udp_skb_destructor(sk, skb);
				spin_unlock_bh(&queue->lock);
				return skb;
```

这段在做什么：拿队列的锁，从队头取一个数据报，放锁，返回。这里没有一行在看数据报的内容。所以每个数据报只会给一个线程，这一点有保证；给哪个线程，只看谁先来取，和它属于哪条 QUIC 连接没有关系。

第二步，于是会出现什么。连接 X 连着到了两个包。线程 A 取走第一个，线程 B 取走第二个，两个线程都去调 X 的 `recv`。这就是两处同时改同一份连接记录，和 Linux 的 TCP 里"程序在改、软中断也要改"是同一种情形。

"按顺序"也没有保证：B 可能比 A 先跑到 `recv`。不过次序乱不是要紧的问题，QUIC 本来就要应付 C2·到的次序不保证。要紧的是两处同时改。

第三步，库怎么对待这件事。§5.3.1 说过，`recv`、`send`、`on_timeout` 都是 `&mut self`。两个线程要拿着同一个 `Connection` 去调这些方法，Rust 的编译器不让通过，除非程序先把连接包进一把锁里（比如标准库的 `Mutex`），每次调用前拿锁。这把锁是程序加的，不是库里的。所以"库里没有锁"的意思是：库把"同一时刻只有一处在改"这件事交给了程序去保证；不是说它不怕两处同时改。

第四步，同一个仓库里的多线程用法是怎么做的。quiche 的仓库里另有一层 tokio-quiche，把 quiche 的连接接到 tokio 上（tokio 是 Rust 的一个异步运行时，可以用多个线程跑任务）。它选的是第二种办法：一条连接只归一个任务管。它的说明文件这样写：

源码 `quiche/tokio-quiche/README.md:12-13`：

```
A server listens on a UDP socket for QUIC connections and spawns a new tokio
task to handle each individual connection.
```

这段在说什么：服务端在一个 UDP socket 上等 QUIC 连接，每来一条连接就新起一个 tokio 任务，专门处理这一条。

具体分三块。

收包只有一个任务，每个 socket 一个（`quiche/tokio-quiche/src/quic/router/mod.rs:142-143`）。它从 UDP socket 读出数据报，然后做这件事：

源码 `quiche/tokio-quiche/src/quic/router/mod.rs:258-263`：

```
        if let Some(dcid) = short_dcid(&incoming.buf) {
            if let Some(ev_sender) = self.conns.get(&dcid) {
                let _ = ev_sender.try_send(incoming);
                return Ok(());
            }
        }
```

这段在做什么：`short_dcid` 从包头取出目的连接 ID；`conns` 是一张表，从连接 ID 查到那条连接自己的队列（`quiche/tokio-quiche/src/quic/connection/map.rs:100-101`）；`try_send` 把包放进这个队列。队列满了就放不进去，返回值没有人看（`let _ =`），这个包就丢了。

每条连接一个队列，容量是 2048 个包（`quiche/tokio-quiche/src/quic/io/worker.rs:72-73`，建队列在 `quiche/tokio-quiche/src/quic/connection/mod.rs:232`）。

每条连接一个任务。只有它调这条连接的 `on_timeout`（`quiche/tokio-quiche/src/quic/io/worker.rs:542`），只有它从队列里取包（`quiche/tokio-quiche/src/quic/io/worker.rs:548`）交给 `recv`（`quiche/tokio-quiche/src/quic/io/worker.rs:962`）。

把这三块和 Linux 的 TCP 放在一起看：

| 要做的事 | Linux 的 TCP | tokio-quiche |
|---|---|---|
| 包到了，找到它属于哪条连接 | 软中断用四元组查表，找到连接记录 | 收包任务用连接 ID 查表，找到那条连接的队列 |
| 包先放在哪 | 程序占着记录时，进这条连接的待办队列 | 一律先进这条连接的队列 |
| 放不下怎么办 | 超过上限就丢（第五篇 §9 那次的上限是 104960 字节） | 队列满就丢（上限 2048 个包） |
| 新建好的连接在哪等程序来取 | 监听 socket 上等 accept 的队列 | 一个队列，默认上限 1024 条，满了就丢掉这条新连接（`quiche/tokio-quiche/src/settings/quic.rs:272-277`、`quiche/tokio-quiche/src/quic/router/mod.rs:336-341`） |
| 怎么保证同一时刻只有一处在改连接记录 | 一把锁加占用标记 | 不用锁：只有这条连接自己的任务会改它 |

从这张表能看到：程序里一旦不止一个执行的地方，"包到了先放哪"的队列就回来了，"新连接等程序来取"的队列也回来了，连上限和满了就丢都一样。只是这一次它们在用户态，由库上面的这一层来做。锁可以不要，条件是"每条连接只有一个任务碰它"这件事由程序的结构保证。这和 §5.3.1 的结论是同一条：要不要锁和队列，看有几处会改同一份记录。

第五步，内核有没有办法"把同一条连接的包分给同一个线程"。有一个接近的：`SO_REUSEPORT`。每个线程各开一个 UDP socket，绑同一个端口；内核收到数据报时，在这几个 socket 里选一个：

源码 `linux/net/ipv4/inet_hashtables.c:396-400`：

```
	if (sk->sk_reuseport) {
		phash = INDIRECT_CALL_2(ehashfn, udp_ehashfn, inet_ehashfn,
					net, daddr, hnum, saddr, sport);
		reuse_sk = reuseport_select_sock(sk, phash, skb, doff);
	}
```

这段在做什么：用目的地址、目的端口、源地址、源端口这四样算一个哈希值，交给 `reuseport_select_sock` 去选 socket。这个函数在内核 7.0 的 `net/core/sock_reuseport.c` 里（读了，没有摘）：这组 socket 上挂了 BPF 程序，就先让 BPF 程序选；没有挂，或者它没选出来，就按这个哈希值选。socket 的个数不变时，四元组相同的数据报选到同一个 socket，也就到同一个线程。

"内核会把包分给两个线程"这个想法，离这个办法最近。但内核是按四元组分的，不是按 QUIC 的连接分的。§5.6 量过：client 的地址从 10.0.1.2 换成 10.0.1.3，连接还是同一条，四元组变了。四元组一变，哈希值就变，包可能被分到另一个线程的 socket 上，那个线程没有这条连接的记录。所以用这个办法的程序，还要自己处理地址变了以后的包：比如挂一个按连接 ID 选 socket 的 BPF 程序，或者在线程之间转交。

第五步是读源码得到的，没有跑。哪些 QUIC 服务端用 `SO_REUSEPORT` 这个办法、怎么处理换地址，这一篇没有查。

#### §5.3.3 Linux 为什么把连接记录放在内核里

Linux 为什么不这么做，它为什么能：C7·进程不一定在场 要求连接记录不能放在程序里，包到的时候也不能等程序来处理。TCP 的办法是把连接记录放在内核里（第五篇 §5：close 只收回 fd 和 socket，连接记录由内核留下接着发），包到了由软中断处理（第五篇 §8），程序占着记录时包进待办队列（第五篇 §9）。QUIC 在 UDP 之上，内核看到的只是 UDP 数据报，没有这条连接的记录。连接放在程序里，推着它走的就只有程序自己：程序死了，连接没有谁再推。这是库的分工带来的结果；quiche 这样分工的理由，没有查到库作者的说明，只有 Cloudflare 2019 年的博客写了库不处理定时器、由程序处理，库告诉它什么时候醒。

![§5.3 连接记录放在内核里，还是放在程序里](pics/06-b-diff.svg)

图的左边是 Linux 的 TCP，右边是 QUIC（quiche），上下对齐：连接记录各在哪，进程被杀以后各发生了什么；中间一栏写 C7·进程不一定在场 在两边的不同，数来自 §5.4 的实验。

代价：进程死了，对方没有谁可以接着谈，只能等空闲超时（见 §5.4）。服务端进程重启以后收到旧连接的包，示例服务端找不到连接，包又不是 Initial，就丢掉（`examples/server.rs:182-185`）；在示例程序和命令行程序里搜 `stateless_reset`（无状态重置：一端没有这条连接的状态时回一个固定格式的包，让对方早点知道）没有搜到，所以它们不会发。库里有接收一侧（`lib.rs:3027`）。CPU 方面有一个公开的测量：Google 2017 年 SIGCOMM 论文，测的是 Google 自己的 QUIC（不是 quiche，也不是 RFC 9000 的版本），服务端 CPU 开销一开始比 TLS 加 TCP 高约 3.5 倍，优化后约 2 倍，主要来自加密、UDP 收发包、维护 QUIC 内部状态。专门量"程序自己管定时器"的开销的数，没有查到。

### §5.4 实验一：断网时杀掉进程

怎么搭的（要看的是：TCP 的连接记录在内核里，QUIC 的在程序里，程序在断网时被杀，两边各会怎样）：三个网络命名空间 client、router、server，用 veth 连成 10.0.1.0/24 和 10.0.2.0/24，router 转发，client 是 10.0.1.2，server 是 10.0.2.2 的 9000 端口，没有加延迟和限速。实验机内核是发行版自带的 7.0.0-38-generic，不是第五篇自己编的内核。TCP 一对用第一篇的 echo 程序。QUIC 一对是新写的 `qecho_server`、`qecho_client`，调 quiche（提交 499e8a28），只用普通的 UDP socket，一条双向流。

两个 QUIC 程序把空闲超时设成 60 秒。这个 60 秒是实验程序自己设的，不是 quiche 的默认：库的默认是不设超时（`lib.rs:959`），示例服务端设 5000 毫秒（`examples/server.rs:97`），命令行程序默认 30000 毫秒（`quiche/apps/src/args.rs:272`）。规范规定，一端收到并成功处理对方的包时，重启空闲定时器（`rfc/rfc9000.txt:3113-3114`）；实际的超时取两端宣告值里较小的一个（`rfc/rfc9000.txt:3098-3104`），并且至少是 3 倍 PTO（探测超时：一直等不到确认时，到点发一个探测包去问，规范里叫 PTO）（`rfc/rfc9000.txt:3120-3122`；quiche 在 `lib.rs:9127`、`lib.rs:9156`，收到包以后重设定时器在 `lib.rs:3826-3827`）。

步骤：

1. 先建好连接，客户端发 `hello`，收到 `echo: hello`。
2. T0：关掉 router 的转发，client 和 server 之间不通。
3. 第 10 秒：客户端写一行 `are you there`（14 字节）。
4. 第 12 秒：`kill -9` 客户端进程。
5. 第 30 秒：恢复 router 的转发，继续观察（QUIC 杀进程的步骤观察到恢复转发后 80 秒）。

四个步骤：tcp-kill 和 quic-kill 是杀进程；quic-nokill 第 12 秒什么也不做，quic-stop 第 12 秒 `kill -STOP`、恢复转发后 5 秒 `kill -CONT`，这两个是对照。每个步骤跑两遍。

![§5.4 实验一：断网时杀掉进程](pics/06-b-exp-kill.svg)

图的上半是三个命名空间，下半左边 TCP、右边 QUIC，时间从上往下，量到的数标在发生的那一行。

结果。时间都是从 T0 算起，两遍的数都写（第一遍在前）：

| 量 | TCP（tcp-kill） | QUIC（quic-kill） |
|---|---|---|
| 第 12 秒杀进程后，client 网卡上出现的包（恢复转发前） | 3 个（第 13.31、16.57、23.48 秒；第二遍 13.33、16.60、23.38 秒） | 0 个，两遍都是 |
| client 上这条连接的记录 | 还在内核里，FIN-WAIT-1，发送队列 15 字节，`ss -p` 的进程一栏为空 | 没有；UDP socket 随进程一起没了，`ss -uanp` 空 |
| 服务端读到 `are you there` 的字节 | 14，两遍都是 | 0，两遍都是（服务端只收到 6 字节的 `hello`） |
| 从恢复转发到服务端读到 | 6.78 秒（第二遍 6.68 秒） | 没有 |
| 恢复转发以后 client 网卡上的包 | 2 个（重发一次，加一个 RST） | 0 个；观察了 80 秒，server 网卡上也一个包都没有 |
| 服务端这条连接的结果 | 读到 14 字节并写回，client 内核回 RST | 第 59.02 秒空闲超时结束，两遍都是 |

对照的两个步骤（两遍的数）：

| 量 | quic-nokill（第 12 秒不动） | quic-stop（第 12 秒暂停） |
|---|---|---|
| 第 12 秒到恢复转发之间 client 网卡上的包 | 8 个，4 次重发各 2 个包（第二遍 6 个，3 次） | 0 个，两遍都是 |
| 从恢复转发到服务端读到 | 17.65 秒（第二遍 3.17 秒） | 5.02 秒（第二遍 5.11 秒） |
| 回声回来没有 | 回来了，两遍都是 | 回来了，两遍都是 |

quic-nokill 两遍的时间不一样。原因：进程没死，它自己按探测超时重发，每次间隔翻倍，下一次重发落在哪里，决定了恢复转发以后多久能送到。第一遍的重发在第 10.02、10.06、10.14、10.29、10.59、11.18、12.36、14.72、19.43、28.84、47.66 秒，间隔 0.04、0.08、0.15、0.30、0.59、1.18、2.36、4.71、9.41、18.82 秒；恢复转发在第 30 秒，下一次重发要到第 47.66 秒，所以是 17.65 秒。第二遍是第 10.01、10.06、10.16、10.34、10.71、11.44、12.89、15.79、21.60、33.19 秒，恢复转发后 3.2 秒就等到下一次重发，所以是 3.17 秒。这些时间是用 `quic-nokill.cap-client.txt` 的时间戳减去 T0 算出来的。

下面是日志里最能说明问题的几段。先看 TCP：杀进程之后，内核接着重发，间隔每次翻倍，直到恢复转发后数据送到。tcpdump 里第 12.04 秒杀进程，恢复转发在第 30 秒：

来自 `src/exp/Q1-kill/logs/tcp-kill.log` 第 59 到 65 行：

```
1796744924.275310 IP 10.0.1.2.41820 > 10.0.2.2.9000: Flags [P.], seq 7:21, ack 7, win 126, options [nop,nop,TS val 2328863671 ecr 4031582381], length 14
1796744925.935124 IP 10.0.1.2.41820 > 10.0.2.2.9000: Flags [P.], seq 7:21, ack 7, win 126, options [nop,nop,TS val 2328865330 ecr 4031582381], length 14
1796744929.202224 IP 10.0.1.2.41820 > 10.0.2.2.9000: Flags [P.], seq 7:21, ack 7, win 126, options [nop,nop,TS val 2328868597 ecr 4031582381], length 14
1796744936.110845 IP 10.0.1.2.41820 > 10.0.2.2.9000: Flags [P.], seq 7:21, ack 7, win 126, options [nop,nop,TS val 2328875506 ecr 4031582381], length 14
1796744949.423500 IP 10.0.1.2.41820 > 10.0.2.2.9000: Flags [P.], seq 7:21, ack 7, win 126, options [nop,nop,TS val 2328888819 ecr 4031582381], length 14
1796744949.423957 IP 10.0.2.2.9000 > 10.0.1.2.41820: Flags [P.], seq 7:21, ack 21, win 128, options [nop,nop,TS val 4031620208 ecr 2328888819], length 14
1796744949.423997 IP 10.0.1.2.41820 > 10.0.2.2.9000: Flags [R], seq 68698911, win 0, length 0
```

最后两行是服务端把 14 字节原样写回，client 的内核发现已经没有进程要这份回声，回了一个 RST。

QUIC 一侧，杀掉进程以后，进程没了，UDP socket 也没了：

来自 `src/exp/Q1-kill/logs/quic-kill.log` 第 46 到 48 行：

```
# client 这台机器上的 UDP socket 还在不在
$ ip netns exec client ss -uanp
State Recv-Q Send-Q Local Address:Port Peer Address:PortProcess
```

服务端那条连接怎么结束的：

来自 `src/exp/Q1-kill/logs/quic-kill.log` 第 73 行：

```
1796745021.708191 CLOSED conn#1 timed_out=true peer_error=None local_error=None rx_total=6
```

这一行是服务端程序自己打的：`timed_out=true` 表示是空闲超时到点，`rx_total=6` 表示整条连接收到的流数据只有 `hello`。第 59.02 秒是从 T0 算起的。空闲超时从服务端最后一次收到包算起，最后一次收到包在断网以前、`hello` 收发完的时候，不是从杀进程算起，所以是第 59 秒，不是第 72 秒。

和预计对一下：tcp-kill 预计服务端读到 14 字节；第一篇 S09 量到 6.74 秒，这次是 6.78 秒和 6.68 秒，对得上；预计里没有数过的是杀进程到恢复转发之间内核还发了 3 个包，这是新量到的。quic-kill 预计一个包也没有、服务端读不到、连接在空闲超时到点时自己结束，全部对上。quic-nokill 和 quic-stop 的预计（对照里进程自己重发、暂停期间没有包、恢复后送到）也对上；预计里没有的是 quic-nokill 的送到时间取决于恢复转发落在哪两次重发之间。

没查清的：quic-nokill 每次重发发出 2 个包，没有解码，不知道第二个包是什么；两遍的起始重发间隔是 0.04 秒和 0.05 秒，这个差别没有查。

结论：TCP 的连接记录在内核里。进程死了，内核接着重发，恢复转发之后数据送到服务端，6.78 秒。QUIC 的连接在进程里。进程死了，连 UDP socket 都没有了，没有谁再发包，服务端只能等空闲超时，第 59.02 秒才结束这条连接，`are you there` 没有送到。暂停进程的对照说的是同一件事（暂停期间 client 网卡上没有包，`kill -CONT` 之后程序醒来，立刻处理已经过期的定时器）：进程不跑，连接就不动；进程一继续，连接接着走，数据 5.02 秒后送到，几乎等于暂停的时间。

### §5.5 凭连接 ID 找连接，地址变了连接接着用（零件 02）

它怎么做：因为 C8·一台机器上很多程序，包到了要分得清是给谁的，而 TCP 凭包头里的四个数（本机地址端口、对方地址端口）分，地址一变就成了另一条连接；QUIC 在包头里带连接 ID，凭连接 ID 分。规范 RFC 9000 第 5.1 节：每端自己挑对方要用的连接 ID，一条连接可以有多个，主要用途是下层地址变了以后包还能送到正确的端点（`rfc/rfc9000.txt:1274-1283`）。

quiche 自己的做法是：库不管"哪个包属于哪条连接"，这是程序的事。示例服务端用一张 `HashMap<ConnectionId, Client>`（`quiche/quiche/examples/server.rs:50`），先算目的连接 ID 的 HMAC，再用目的连接 ID 本身或这个值去查（`quiche/quiche/examples/server.rs:173-185`）。两个都要查，是因为客户端第一个 Initial 的目的连接 ID 是它自己随机编的，服务端回 Retry 时给了一个新的，客户端以后用新的。命令行服务端用两张表（`quiche/apps/src/common.rs:103-104`）：连接 ID 到连接编号，连接编号到连接，因为一条连接有多个连接 ID。连接补发新连接 ID 时往表里加，对方撤销时删（`quiche/apps/src/bin/quiche-server.rs:521-533`）。两个程序的表都没设上限。库里的两处查找发生在连接已经选定以后：按（本端地址，对方地址）找路径（`lib.rs:2923`），按目的连接 ID 在本端发出的连接 ID 里找序号（`lib.rs:3431-3437`）。

换地址以后：规范说所有迁移由客户端发起（`rfc/rfc9000.txt:2677-2682`），服务端收到来自新地址的非探测包，就要对新地址做路径验证（往新地址发一个随机数，对方原样回来才算这个地址真能收到包）（`rfc/rfc9000.txt:2722-2733`）。quiche 的服务端收到一个新的（本端地址，对方地址），就新建一条 `Path`，通知程序一个 `PathEvent::New`（`lib.rs:9227`、`lib.rs:9296`、`quiche/quiche/src/path.rs:825-838`）；这条路径上收到最高编号的非探测包时，把活动路径换成新的：

源码 `quiche/quiche/src/lib.rs:3815-3823`：

```
            // Did the peer migrated to another path?
            let active_path_id = self.paths.get_active_path_id()?;

            if self.is_server &&
                recv_pid != active_path_id &&
                self.pkt_num_spaces[epoch].largest_rx_non_probing_pkt_num == pn
            {
                self.on_peer_migrated(recv_pid, self.disable_dcid_reuse, now)?;
            }
```

路径验证发 PATH_CHALLENGE 帧，收到匹配的 PATH_RESPONSE 才算通过（`quiche/quiche/src/path.rs:455`）；验证包丢了 3 次（`lib.rs:498`），或者服务端的三倍额度不够发验证包，路径就失败（`quiche/quiche/src/path.rs:524-545`）。规范建议放弃验证的时间是"当前 PTO 和新路径 PTO 里较大者的 3 倍"（`rfc/rfc9000.txt:2612-2617`），quiche 数的是次数，不是一个计时器。

Linux 一侧（第五篇 §6）：包里没有连接标识，只有四个数，内核用它们算出格子号，到全机共用的一张表里沿链找，读的时候用 RCU，不加锁：

源码 `linux/net/ipv4/inet_hashtables.c:540-546`：

```
	hashinfo = net->ipv4.tcp_death_row.hashinfo;
	hash = inet_ehashfn(net, daddr, hnum, saddr, sport);
	slot = hash & hashinfo->ehash_mask;
	head = &hashinfo->ehash[slot];

begin:
	sk_nulls_for_each_rcu(sk, node, &head->chain) {
```

Linux 为什么不这么做，它为什么能：TCP 的包头里只有地址和端口，内核只能凭四个数找连接，本端地址是这四个数之一，地址没了就没有这条记录。QUIC 的包头里有连接 ID，连接是谁不再由地址决定，地址只是连接上的一条路径。C8·一台机器上很多程序 在这里换了地方成立：由连接 ID 分，不由地址端口分。C6·两端只能靠包对齐状态 多了一步：两端对"这条路径是不是真能收到包"也要对齐，这就是路径验证。

代价：每条新路径要做路径验证，验证前服务端发给新地址的数据受三倍额度限制（`lib.rs:9305`）；新路径的往返时间和拥塞窗口从头开始（规范要求确认新地址后重置，除非只是端口变了，`rfc/rfc9000.txt:2855-2860`；quiche 给每条新路径新建一份 `recovery`，`quiche/quiche/src/path.rs:262`；只有端口变了时保留旧值的分支没有搜到，没有验证）；服务端要给每个连接准备多个连接 ID，程序要维护"连接 ID 到连接"的表。库里有一处还没做：连接 ID 被另一条路径复用时，源码写着 `// TODO: reset congestion control.`（`lib.rs:9258`）。

### §5.6 实验二：连接中途换掉客户端的地址

怎么搭的（要看的是：连接建好以后客户端的地址变了，TCP 和 QUIC 各会怎样）：同一套三个命名空间和同一台实验机（内核 7.0.0-38-generic），TCP 一对是第一篇的 echo 程序，QUIC 一对是 `qecho_server`、`qecho_client`（quiche，提交 499e8a28）。换地址的做法：先 `sysctl net.ipv4.conf.eth0.promote_secondaries=1`（否则删掉主地址时，同网段的第二个地址会一起被删），再在 client 的网卡上加 10.0.1.3，再删 10.0.1.2。默认路由没有丢（日志里的 `ip route show` 为证）。

步骤：

1. 建好连接，收发一次 `hello`。
2. 换地址：加 10.0.1.3，删 10.0.1.2。
3. TCP：在旧连接上写 `are you there`，观察 20 秒；再从 10.0.1.3 另起一条新连接。
4. QUIC：向客户端程序送迁移命令（`!migrate 10.0.1.3:0`），迁移完成后 1 秒再写一行 `are you there`。

![§5.6 实验二：连接中途换掉客户端的地址](pics/06-b-exp-migrate.svg)

图的上半是三个命名空间，下半左边 TCP、右边 QUIC，时间从上往下，量到的数标在发生的那一行。

结果。两遍的数一致（连接 ID 和端口是随机的，具体值两遍不同，结构完全一样）：

| 量 | TCP（tcp-readdr） | QUIC（quic-migrate） |
|---|---|---|
| 服务端读到 `are you there` | 旧连接上 20 秒里读到 0 字节 | 读到，回声回来；写下去到回声回来 1.7 毫秒（第二遍 2.8 毫秒） |
| 换地址以后出网卡的包 | client 网卡上 0 个 | server 网卡收到的源地址：迁移前 10.0.1.2:48311，迁移后 10.0.1.3:34356（第一遍） |
| 服务端的连接记录条数 | 1 条；新连接建好后 2 条，互不相干 | 一直是 1 条，`NEW` 只出现一次 |
| 客户端发包用的目的连接 ID | 没有这一项 | 迁移前 c644b245…，迁移后 5bc91853…（第一遍） |
| 服务端"连接 ID 到连接"表的键 | 没有这一项 | 8 个，迁移前后同一批，没有增减 |
| 从发迁移命令到 `MIGRATE ok` | 没有这一项 | 3.0 毫秒，两遍都是；路径验证 1 个来回，约 1 毫秒 |

TCP 一侧：旧连接发不出去，也不会换地址。client 的 `ss` 里，这条连接的本地地址一直是已经不在任何网卡上的 10.0.1.2。20 秒里服务端读到 0 字节，client 网卡上一个包也没有。计数器：

来自 `src/exp/Q2-migrate/logs/tcp-readdr.log` 第 130 到 133 行：

```
IpOutRequests                   4                  0.0
IpOutNoRoutes                   7                  0.0
TcpOutSegs                      11                 0.0
TcpRetransSegs                  0                  0.0
```

`IpOutNoRoutes`（IP 层找不到路由）从 0 涨到 7，`TcpOutSegs` 从 4 涨到 11，包没有出网卡。`TcpRetransSegs` 和 `TcpExtTCPTimeouts` 一直是 0，而 `ss` 里的 `backoff` 一路涨到 6。读 7.0 的源码可以找到一个解释；这是读源码得到的解释，没有用跟踪验证。

第一次发 `are you there` 的时候，在 IP 层就找不到路由，发送失败。发送失败这个包就留在发送队列里，没有算成"已发出"：`tcp_write_xmit` 里发送失败就跳出循环（`linux/net/ipv4/tcp_output.c:3064`），在途包数为 0 而发送队列不空时返回真（`linux/net/ipv4/tcp_output.c:3098`）。返回真以后，调用方挂的是零窗口询问用的那个定时器：

源码 `linux/net/ipv4/tcp_output.c:3247-3249`：

```
	if (tcp_write_xmit(sk, cur_mss, nonagle, 0,
			   sk_gfp_mask(sk, GFP_ATOMIC)))
		tcp_check_probe_timer(sk);
```

`tcp_check_probe_timer` 的定义：

源码 `linux/include/net/tcp.h:1604-1609`：

```
static inline void tcp_check_probe_timer(struct sock *sk)
{
	if (!tcp_sk(sk)->packets_out && !inet_csk(sk)->icsk_pending)
		tcp_reset_xmit_timer(sk, ICSK_TIME_PROBE0,
				     tcp_probe0_base(sk), true);
}
```

所以后面每次再试的是这个定时器，不是重发定时器：重发的计数和超时的计数都不涨，退避次数照涨。`TcpOutSegs` 是在交给 IP 层之前就加的：

源码 `linux/net/ipv4/tcp_output.c:1675-1677`：

```
	if (after(tcb->end_seq, tp->snd_nxt) || tcb->seq == tcb->end_seq)
		TCP_ADD_STATS(sock_net(sk), TCP_MIB_OUTSEGS,
			      tcp_skb_pcount(skb));
```

所以每试一次涨 1，和 `IpOutNoRoutes` 的 7 次对得上。

新连接：另起一个 `echo_client`，它只能从 10.0.1.3 出去，三次握手成功，服务端 `ss` 里是两条记录：旧的 10.0.1.2 加端口，新的 10.0.1.3 加端口，互不相干的两份。新连接上的 `hello2` 没有回声。原因是第一篇的 `echo_server` 一次只处理一条连接，它还停在旧连接的 `read` 里，新连接在内核里握好了手，7 字节的数据放在接收队列里没有人读（服务端 `ss` 里这条连接的 Recv-Q 是 7）。所以"新连接收发一次"这一步没有做成，原因在 `echo_server` 的写法，不在网络；没有换程序重做。

QUIC 一侧，迁移是程序发起的。实验程序自己新开一个绑在 10.0.1.3 的 UDP socket，叫库去探测新路径（`probe_path`）；探测包一个来回（约 1 毫秒）通过后，再调 `migrate`。库没有自己发现地址变了。从发迁移命令到 `MIGRATE ok` 是 3.0 毫秒，两遍都是。

来自 `src/exp/Q2-migrate/logs/quic-migrate.log` 第 66 到 79 行（前 8 行是客户端的记录，后 4 行是服务端的记录）：

```
1796745493.020902 CMD migrate to 10.0.1.3:0 (cur dcid=c644b2456a1b16fcfd33483003a75a24b2180c21)
1796745493.021317 NEW-SOCKET bound 10.0.1.3:34356
1796745493.021637 PROBE-PATH local=10.0.1.3:34356 peer=10.0.2.2:9000 dcid_seq=1
1796745493.022097 SENT 10.0.1.3:34356 -> 10.0.2.2:9000 bytes=1350
1796745493.022990 PATH Validated local=10.0.1.3:34356 peer=10.0.2.2:9000
1796745493.023211 MIGRATE ok local=10.0.1.3:34356 peer=10.0.2.2:9000 dcid_seq=1 new dcid=5bc918537d37cb688eb425eb70976099df042a8c
1796745493.023548 ACTIVE-DCID changed c644b2456a1b16fcfd33483003a75a24b2180c21 -> 5bc918537d37cb688eb425eb70976099df042a8c
1796745493.023843 SENT 10.0.1.3:34356 -> 10.0.2.2:9000 bytes=53
# 送迁移命令之后服务端的记录
$ tail -n +18 quic-migrate.server.log
1796745493.022132 PKT conn#1 from=10.0.1.3:34356 dcid=5bc918537d37cb688eb425eb70976099df042a8c type=Short len=1350
1796745493.022356 PATH conn#1 New local=10.0.2.2:9000 peer=10.0.1.3:34356 -> probe_path
1796745493.023975 PATH conn#1 Validated local=10.0.2.2:9000 peer=10.0.1.3:34356
1796745493.024219 PATH conn#1 PeerMigrated local=10.0.2.2:9000 peer=10.0.1.3:34356
```

服务端只有一次 `NEW`，始终是同一条连接。客户端的目的连接 ID 从 c644b245… 换成 5bc91853…，换成的是服务端事先给的备用连接 ID 里的另一个，它本来就在服务端那张表里，表的 8 个键迁移前后没有变。server 网卡上的包，迁移前后源地址变了：

来自 `src/exp/Q2-migrate/logs/quic-migrate.log` 第 110 到 117 行（server 网卡上抓的包）：

```
1796745493.022029 IP 10.0.1.3.34356 > 10.0.2.2.9000: UDP, length 1350
1796745493.022752 IP 10.0.2.2.9000 > 10.0.1.3.34356: UDP, length 1350
1796745493.022871 IP 10.0.2.2.9000 > 10.0.1.2.48311: UDP, length 43
1796745493.023821 IP 10.0.1.3.34356 > 10.0.2.2.9000: UDP, length 53
1796745493.024568 IP 10.0.2.2.9000 > 10.0.1.3.34356: UDP, length 44
1796745494.142572 IP 10.0.1.3.34356 > 10.0.2.2.9000: UDP, length 57
1796745494.143130 IP 10.0.2.2.9000 > 10.0.1.3.34356: UDP, length 62
1796745494.143856 IP 10.0.1.3.34356 > 10.0.2.2.9000: UDP, length 44
```

第三个包是服务端发往旧地址 10.0.1.2.48311 的，43 字节，没有解码它，不知道内容。之后再没有东西发往旧地址。

和预计对一下：tcp-readdr 预计旧连接发不出去或者发出去也回不来、服务端读不到、新连接是另一条记录，实际对上；预计里没有的是包没出网卡，原因是 IP 层找不到路由（`IpOutNoRoutes` 涨了 7），不是发出去被丢了，另外新连接上的 `hello2` 没有回声，原因在 `echo_server`。quic-migrate 预计同一条连接接着用、不重新握手、迁移后目的连接 ID 换一个，全部对上。

没查清的：服务端发往旧地址的那个 43 字节的包没有解码；没有试"客户端不通知库、直接换一个 socket 发"的情形，这时库会不会自己发现，没有验证。服务端一侧"TCP 的包即使换了源地址发到，也对不上原来那条记录"，是按第五篇 §6 的查表办法读出来的；这次实验里 TCP 的包根本没出网卡，服务端没有收到任何包，没有量到。

结论：TCP 凭四个数认连接，本端地址是这四个数之一。地址没了，这条连接既发不出去，也没法改成别的地址。QUIC 凭连接 ID 认连接，地址只是路径：地址变了，程序叫库对新路径验证一下，验证通过就接着用同一条连接，没有重新握手。

### §5.7 包号不重用，重发的是帧（零件 07、03）

它怎么做：因为 C1·发包带上指纹，包要有编号，丢了要重发；TCP 的序号既表示发送顺序，又表示数据在字节流里的位置，重发时同一段序号发了两次，收到确认时分不清确认的是哪一次，这叫重发歧义。QUIC 把两件事分开：包号只表示发送顺序，每发一个包用一个新的（`lib.rs:4502`，发完加一，`lib.rs:5602`）；数据在流里的位置由流偏移表示，放在 STREAM 帧里。规范 RFC 9002 第 4.2 节：

规范 `rfc/rfc9002.txt:212-216`：

```
   TCP conflates transmission order at the sender with delivery order at
   the receiver, resulting in the retransmission ambiguity problem
   [RETRANSMISSION].  QUIC separates transmission order from delivery
   order: packet numbers indicate transmission order, and delivery order
   is determined by the stream offsets in STREAM frames.
```

所以丢了以后，重发的是包里的帧，放进一个新包。库在 `send_single_for_type` 的开头处理丢了的帧（`lib.rs:4229-4446`）：STREAM 帧只存偏移和长度，库据此去那条流的发送缓冲区里把那段范围重新标成待发（`quiche/quiche/src/stream/send_buf.rs:488`）；窗口更新一类的控制帧丢了，就重新标成"要发"（`lib.rs:4348-4356`）。这也解释了零件 03：没有包对象。发出去的数据报只存在于程序给的缓冲区里，已发出的包的记录里，STREAM 帧只是个帧头：

源码 `quiche/quiche/src/frame.rs:106-111`：

```
    StreamHeader {
        stream_id: u64,
        offset: u64,
        length: usize,
        fin: bool,
    },
```

数据留在流的发送缓冲区里，确认回来才丢（`quiche/quiche/src/stream/send_buf.rs:435`）。写入时复制一次，发的时候再复制一次进数据报缓冲区，重发时再复制一次；这个拷贝次数是读代码得出的，没有量过。

判丢有两个门槛。包号差：最大已确认包号比它大出 3（初始值，规范写明这个数参照 TCP 的做法，建议不小于 3，`rfc/rfc9002.txt:549-552`；虚假丢包以后 quiche 会提高，上限 20，`quiche/quiche/src/recovery/mod.rs:53-55`）。时间：发出时间比"现在减去损失延迟"更早，损失延迟是 9/8 倍的 `max(最近一次往返时间, 平滑往返时间)`（`quiche/quiche/src/recovery/mod.rs:60`、`recovery.rs:531-532`）。

一直没有确认时，到点发探测包。规范的 PTO 是 `平滑往返时间 + max(4 倍方差, 1 毫秒) + max_ack_delay`（`rfc/rfc9002.txt:624-629`），每次超时翻倍。quiche 到点时最多发 2 个探测包（`recovery.rs:794-795`）。探测包里放的是最老几个包的帧，这些包没有被判丢，所以拥塞窗口不降：

源码 `quiche/quiche/src/recovery/congestion/recovery.rs:820-829`：

```
        // Retransmit the frames from the oldest sent packets on PTO. However
        // the packets are not actually declared lost (so there is no effect to
        // congestion control), we just reschedule the data they carried.
        //
        // This will also trigger sending an ACK and retransmitting frames like
        // HANDSHAKE_DONE and MAX_DATA / MAX_STREAM_DATA as well, in addition
        // to CRYPTO and STREAM, if the original packet carried them.
        for unacked in unacked_iter {
            epoch.lost_frames_pto.extend_from_slice(&unacked.frames);
        }
```

Linux 一侧（第五篇 §11）：重发定时器到点，把所有在途的包标成丢，降慢启动门限，拥塞窗口直接降到在途数加 1（`linux/net/ipv4/tcp_input.c:2560-2573`）。

Linux 为什么不这么做，它为什么能：TCP 的序号同时是顺序和位置，所以重发只能重发"同一个序号范围"。QUIC 的指纹只管"这一次发送"，C1·发包带上指纹 没变：每个包仍带编号，对方仍回确认，没确认的数据仍留底稿。变的是编号和数据位置分开了。

代价：规范说 QUIC 的确认能带很多个范围，TCP 的选择确认只有三个，所以丢包多的时候恢复得快（`rfc/rfc9002.txt:255-258`）；quiche 最多记录 68 个范围，超出时丢掉最小的一段（`lib.rs:463`）。专门量重发开销的公开数没有查到。

### §5.8 窗口分流和连接两层（零件 09）

它怎么做：因为 C4·对方能收多少只有对方知道，窗口由接收方报。QUIC 的单位是流：每条流有自己的接收窗口，连接另有一个总窗口，发送方不能超过任何一层；接收方用 MAX_STREAM_DATA、MAX_DATA 两种帧给出更大的上限（`rfc/rfc9000.txt:1035-1050`）。quiche 里每条流自己带收发两个缓冲区（`quiche/quiche/src/stream/mod.rs:907`），连接一级的接收窗口是 `Connection.flow_control`（`lib.rs:1467`）。什么时候给新的上限：已消费的字节让剩余窗口降到窗口的一半以下，就发：

源码 `quiche/quiche/src/flowcontrol.rs:95-99`：

```
    pub fn should_update_max_data(&self) -> bool {
        let available_window = self.max_data - self.consumed;

        available_window < (self.window / 2)
    }
```

发送一侧，能写多少取拥塞窗口余额和对方连接窗口余额的较小者：

源码 `quiche/quiche/src/lib.rs:9174-9182`：

```
    fn update_tx_cap(&mut self) {
        let cwin_available = match self.paths.get_active() {
            Ok(p) => p.recovery.cwnd_available() as u64,
            Err(_) => 0,
        };

        let cap =
            cmp::min(cwin_available, self.max_tx_data - self.tx_data) as usize;
        self.tx_cap = (cap as f64 * self.tx_cap_factor).ceil() as usize;
```

写不下的时候 `stream_send` 不睡眠，容量是 0 就返回 `Error::Done`（`lib.rs:6197`），程序要等 `writable()` 再写。

一条流上丢包为什么不挡别的流：每条流的接收缓冲区各自按偏移排队（`quiche/quiche/src/stream/recv_buf.rs:53`），缺的那一段只影响这条流读出的字节，别的流只要偏移连续就能马上读（`quiche/quiche/src/stream/recv_buf.rs:433`）。Google 论文摘要的说法是，丢一个包只挡住这个包里有数据的流。

Linux 一侧（第五篇 §13）：一个连接一个发送缓冲区上限，发送缓冲区满了 `write` 睡下；全机 TCP 内存另有上限（`linux/include/net/sock.h:1409-1412`）。quiche 在 `quiche/quiche/src/` 里没有搜到全机共用的总内存上限；每条流、每条连接各有窗口上限，流的条数由 `initial_max_streams_*` 限制（命令行默认各 100，`quiche/apps/src/args.rs:270-271`）。

Linux 为什么不这么做，它为什么能：TCP 只有一个字节流、一个窗口，丢一个包整条流都要等，因为按序交给程序的单位是整条连接的字节。QUIC 按流分开，各自按偏移排队、各自有窗口。它能这么做的前提是程序接受"流和流之间没有顺序"；Cloudflare 2019 年的博客说，HTTP/2 的头部压缩依赖请求的顺序，所以 HTTP/3 换成了 QPACK。C4·对方能收多少只有对方知道 没变，仍然由接收方报，变的是报的粒度；C2·到的次序不保证 变成只在流内保证按序。

代价：对方窗口是 0、又没有在途包时，窗口更新帧如果一直丢，发送方这边没有定时器去问。规范要求被窗口卡住的发送方"应该定期发" DATA_BLOCKED 或 STREAM_DATA_BLOCKED（`rfc/rfc9000.txt:1089-1092`），quiche 里 `blocked_limit` 发一次就清空（`lib.rs:4882`），没有搜到周期性重发的代码，在 `lib.rs` 里搜 `persist`、`probe0` 也没有。它靠的是窗口更新帧本身是要确认的帧，丢了会被判丢并重新标成"要发"（`lib.rs:4348-4356`）。这是读代码得到的，没有跑过，也没有查到公开的测量。

### §5.9 握手和加密合在一起，用 Retry 和令牌防假地址（零件 06）

它怎么做：因为 C6·两端只能靠包对齐状态，握手要靠包来回；又因为握手里有假地址的问题，要防别人用假地址耗尽服务端的状态，服务端要先确认客户端的地址是真的。QUIC 把握手消息装在 CRYPTO 帧里，由库调 BoringSSL 做完（`lib.rs:8746-8752`、`lib.rs:8230`）。示例服务端对第一个 Initial 包的处理：不是 Initial 就丢，版本不支持就发版本协商，Initial 里没有令牌就发一个带令牌的 Retry 包，有令牌就校验，通过了才调 `quiche::accept`（`quiche/quiche/examples/server.rs:179-282`）。令牌怎么生成、怎么校验是程序的事（`examples/server.rs:398-443`），源码自己写明示例里的实现不应该用在生产系统里（`examples/server.rs:397`、`420`）。没走 Retry 时的限制，RFC 9000 第 8.1 节：

规范 `rfc/rfc9000.txt:2221-2223`：

```
   Prior to validating the client address, servers MUST NOT send more
   than three times as many bytes as the number of bytes they have
   received.  This limits the magnitude of any amplification attack that
```

实验里的 `qecho_server` 没有做 Retry，直接接受第一个 Initial（`src/exp/qecho/BUILD.md`），所以这一小节讲的 Retry 没有用实验验证过。quiche 里：服务端每收到一个数据报，就给那条路径加三倍的额度（`lib.rs:2940`、`lib.rs:458`），发的时候不超过余额（`lib.rs:4072-4075`）。服务端收到并处理成功一个 Handshake 级别的包，才把对方地址标成已验证（`lib.rs:3844-3849`）。

Linux 一侧（第五篇 §10）：监听 socket 有半连接队列和等 accept 的队列，上限是 `listen` 给的数；半连接队列满了改用 cookie，不留记录。对应关系：半连接队列要防的是假地址耗尽状态，QUIC 用 Retry 令牌，效果和 cookie 一样，都是服务端先不留状态。区别在握到一半的东西多大：QUIC 里握到一半的是一个完整的 `Connection`（里面有 TLS 握手状态，`lib.rs:1419`），TCP 握到一半的是小得多的 `request_sock`；两者具体多大没有量过。`accept` 在 quiche 里是一个普通函数（`lib.rs:1690`），程序调用时当场返回一个 `Connection`，没有等 accept 的队列，上限完全是程序的事，库里没有任何计数。

Linux 为什么不这么做，它为什么能：这几处是从结构上推的，规范没有这样写。TCP 的握手不涉及密钥，握到一半的记录小，加上 cookie 就可以不留；QUIC 的握手里有密钥协商，握到一半的东西大，所以倾向于验证地址以前不建完整的连接，Retry 把"建连接"推迟到客户端带着令牌回来以后。三倍额度是没走 Retry 时的限制，客户端的 Initial 至少 1200 字节（`rfc/rfc9000.txt:2231-2234`），让服务端在验证以前能发出的字节有个下限。

代价：用了 Retry 就多一个来回；令牌的生成和校验交给程序，示例里的实现写明不能用于生产，所以生产里要自己写。公开的 Retry 延迟测量没有查到。

### §5.10 躲不掉的几样

躲不掉的是要解决的问题，不一定是解法的每个细节。下面把 quiche 的数和 Linux 7.0 的数并排（表里 `lib.rs` 指 `quiche/quiche/src/lib.rs`，`recovery/` 指 `quiche/quiche/src/recovery/`，`cubic.rs` 指 `quiche/quiche/src/recovery/congestion/cubic.rs`）：问题一样（丢了没人通知、路上容量没人报），数大体一样，不同的地方主要是超时的下限和超时以后窗口怎么处理。

| 项 | QUIC（quiche） | Linux 7.0 |
|---|---|---|
| 拥塞窗口起步 | 10 个包乘包大小，库默认 1200 字节（`lib.rs:501`、`lib.rs:469`） | 10 个包（`linux/include/net/tcp.h:271`） |
| 丢包后减窗 | Reno 乘 0.5，CUBIC 乘 0.7（`cubic.rs:64`） | CUBIC 乘 717/1024，约 0.7（`linux/net/ipv4/tcp_cubic.c:50`） |
| 包号差判丢 | 初始 3，最大 20（`recovery/mod.rs:53-55`） | 3（`linux/include/net/tcp.h:96`） |
| 时间判丢 | 9/8 倍往返时间，虚假丢包后 5/4（`recovery/mod.rs:60`、`73`） | RACK：往返时间加重排窗口（`linux/net/ipv4/tcp_recovery.c:5-27`） |
| 超时探测或重发的下限 | 1 毫秒（定时器精度，`recovery/mod.rs:87`） | 200 毫秒（`linux/include/net/tcp.h:164`） |
| 超时后的窗口 | 不降，探测包可以超过窗口（`lib.rs:4196-4197`） | 降到在途数加 1（`linux/net/ipv4/tcp_input.c:2573`） |
| 确认频率 | 至少每两个要确认的包回一次（规范）；quiche 没有计数 | 超过一个满包就马上确认（`linux/net/ipv4/tcp_input.c:6140`） |

表外补三点。拥塞算法 quiche 可以换（`reno`、`cubic`、`bbr`，`recovery/mod.rs:399-420`），这次只读了 CUBIC 和 Reno 的默认路径；持续拥塞（规范里有，`rfc/rfc9002.txt:1060-1082`）在 `quiche/quiche/src/` 里搜 `persistent_congestion` 没有搜到，没有验证；超时的算法两边都是"测往返时间、加余量、超时翻倍"，躲不掉 C3·延迟不可预知，不同的只是下限。

一点没变的硬条件：C1·发包带上指纹（每个包带编号、对方回确认、没确认的数据留底稿）、C3·延迟不可预知（边传边量往返时间）、C4·对方能收多少只有对方知道（窗口由接收方报）、C5·路上容量没人报（发送方自己试，慢启动、丢包后减窗都在）。

公开的测量，不能和这次实验的数放在一起比，只写条件。Google 2017 年 SIGCOMM 论文：Google 自己的 QUIC（不是 quiche，也不是 RFC 9000 的版本），在 Google 的前端服务器、Chrome、YouTube 客户端上量到：平均来说，搜索响应的延迟桌面用户降低 8.0%、手机用户降低 3.6%，YouTube 的卡顿率桌面降低 18.0%、手机降低 15.3%；服务端 CPU 开销见 §5.3；带宽很高（超过 100 Mbps）或往返时间很短的网络上，QUIC 可能比 TCP 差。

Cloudflare 2020 年 1 月的博客：测的是 NGINX 加上 Cloudflare 基于 quiche 的模块，客户端是 h2load，两端在同一台笔记本上，Linux 5.3，作者自己说数不一定代表真实网络；基线吞吐约 80 到 90 MB/s；系统调用次数（bpftrace 数的）：每个数据报一次 `sendmsg` 时 904539 次，改用 `sendmmsg` 后 `sendmmsg` 15676 次加 `sendmsg` 2437 次，改用 GSO（`sendmsg` 带 `UDP_SEGMENT`）后 `sendmsg` 18824 次。`sendmmsg`、GSO 以后的具体吞吐数，没有查到。

### §5.11 和硬条件对一下

| 硬条件 | 在 quiche 里 | 依据 |
|---|---|---|
| C1·发包带上指纹 | 成立，指纹只管这一次发送，重发的是帧 | §5.7 |
| C2·到的次序不保证 | 变了粒度，只在流内保证按序 | §5.8 |
| C3·延迟不可预知 | 成立，探测超时的下限是 1 毫秒 | §5.7、§5.10 |
| C4·对方能收多少只有对方知道 | 成立，窗口分流和连接两层，没有零窗口询问 | §5.8 |
| C5·路上容量没人报 | 成立，起步值和减窗的数和 Linux 差不多 | §5.10 |
| C6·两端只能靠包对齐状态 | 成立，多了路径验证和 Retry 令牌 | §5.5、§5.9 |
| C7·进程不一定在场 | 没有去满足：连接记录放在程序里，程序死了、暂停了，连接就不动；对方靠空闲超时发现 | §5.3、§5.4 |
| C8·一台机器上很多程序 | 换了地方成立：靠连接 ID 分，不靠地址端口 | §5.5、§5.6 |

这一节可以带走的做法：一，把"这个包属于哪条连接"从地址里拆出来，用一个独立的编号，换地址时只要验证新路径，连接不用重建，出现在 §5.5 和 §5.6：QUIC 迁移 3.0 毫秒，TCP 的旧连接 20 秒发不出一个包。二，重发时把"数据在流里的位置"和"这是第几个发出的包"分开，只重发内容、给它新编号，收到确认就知道确认的是哪一次发送，出现在 §5.7。

问题：QUIC 的连接放在程序里，程序一死就没有谁再发包；同一个 QUIC 放回内核里，连接记录回到内核，哪些零件又回来了，哪些仍然不一样（§6）。

## §6 Linux 内核里的 QUIC（lxin/quic 这个项目里的实现）

先说结论：这份代码（lxin/quic 这个项目里的实现；只有框架部分的 15 个补丁进了 net-next，其余未提交，详见 §3）把 QUIC 连接放在内核里的一个连接记录中，程序、软中断里的 UDP 收包钩子、定时器推着它走。十二个零件里，三个入口、锁和待办队列、拥塞窗口、两个缓冲区、小包合并和延迟确认这五样和 TCP 基本一样；两个对象、包找连接记录、包的容器、握手时的排队、重发、定时器这六样不同；网卡一侧的合并和拆分没有。最要紧的一处：C7·进程不一定在场 靠 TCP 的同一套办法成立（收包在软中断里，程序占着时包进待办队列），只有待办队列的上限不同；但 close 以后不留连接记录把数据发完，只发一个关闭帧。一个数：作者自己量的（2026-11-22 的说明信），MTU 1500、每次写 65536 字节，QUIC 3.48 Gbit/s，kTLS（内核里的 TLS，跑在 TCP 上）10.8 Gbit/s。

### §6.1 整体的样子：连接放在哪，谁在推着它走

这一节读的是这份代码的仓库副本（提交 34785c90，2026-12-07），它不等于内核里已有的东西。它发到内核邮件列表的只是一部分：框架和子模块（socket 框架、连接 ID、流、路径、拥塞、包号空间、加密、定时器、包的组装和解析）；收发队列、帧的处理、`listen`、`accept`、`sendmsg` 这些在后面几组补丁里，还没有提交（见 §3）。所以下面读 `inqueue.c`、`outqueue.c`、`frame.c`，以及 `socket.c` 里 listen、accept、sendmsg 得到的结论，针对的是还没有提交的那部分代码。哪个文件的哪几行属于哪个补丁，只取到了补丁标题，没有取到补丁内容，是按标题推的；`packet.c` 里生成和处理包的部分，按标题看也可能在没提交的几组里。后面各小节不再重复这一句。

程序用 `socket(…, IPPROTO_QUIC)` 拿到一个 fd，和 TCP 一样用 `bind`、`listen`、`accept`、`sendmsg`、`recvmsg`；数据收发走 `sendmsg` 和 `recvmsg`，流号放在控制消息（cmsg）里带上（`kquic/libquic/handshake.c:315-342`）。连接在内核里是一个连接记录（`struct quic_sock`），它的第一个成员是 `struct inet_sock`，所以它就是普通的内核 sock，和 TCP 的 `tcp_sock` 同一类，挂在自己的 `struct proto` 上（`kquic/modules/net/quic/socket.c:3087`）。

包从 UDP 进来：内核为每个本地地址端口开一个 UDP 隧道 socket，在上面设了收包钩子；UDP 在软中断里收到包，就调到这个钩子，再去查连接记录（§6.3、§6.4）。推着连接走的有四种来源：程序在系统调用里（`sendmsg`、`recvmsg`、`accept`、`close`）；软中断里的收包钩子；五个定时器（丢包和探测、确认延迟和空闲、路径、路径 MTU 探测、发送节奏）；一个内核工作队列（做延后的解密、密钥更新、释放 UDP socket）。比 TCP 的三个入口多出工作队列和异步解密的完成回调两样。TLS 握手不在内核里做。程序（或者内核里的使用者通过 netlink 找用户态的 `tlshd`）用 `libquic` 和 GnuTLS 做握手，通过 `sendmsg` 和 `recvmsg` 的控制消息和内核交换握手消息，握手得出的密钥再用 `setsockopt(SOL_QUIC, QUIC_SOCKOPT_CRYPTO_SECRET)` 交给内核（`kquic/libquic/handshake.c:419-437`）。握手以后，包的加密解密、头保护、流、流量控制、丢包检测、拥塞控制都在内核里。

| 结构体 | 文件和行号 | 是什么 |
|---|---|---|
| `struct quic_sock` | `kquic/modules/net/quic/socket.h:88-109` | 连接记录，第一个成员是 `inet_sock` |
| `struct quic_request_sock` | `socket.h:72-86` | 监听 socket 上等 accept 的一条请求，不是 `struct sock` |
| `struct quic_outqueue` | `outqueue.h:14-76` | 发送队列：五条链表、连接级发送限额、探测次数 |
| `struct quic_inqueue` | `inqueue.h:17-47` | 接收队列：四条链表、连接级接收限额 |
| `struct quic_frame` | `frame.h:106-140` | 一个帧，重发时保留的底稿 |
| `struct quic_conn_id_set` | `connid.h`、`connid.c:119` | 一端的一组连接 ID；本端那组挂进全机哈希表 |
| `struct quic_path_group` | `path.h:70` | 当前路径和备用路径、路径验证、防放大计数 |

连接记录的定义（`reqs` 是还没有 accept 的请求组成的链表；从 `streams` 到 `packet` 依次是流表、本端和对端的连接 ID 集合、路径、拥塞状态、三个包号空间、各层级的加密状态、发送队列、接收队列、包的组装状态，最后是定时器数组）：

源码 `kquic/modules/net/quic/socket.h:88-109`：

```c
struct quic_sock {
	struct inet_sock		inet;
	struct list_head		reqs;
	struct work_struct		work;

	struct quic_data		ticket;
	struct quic_data		token;
	struct quic_data		alpn;

	struct quic_stream_table	streams;
	struct quic_conn_id_set		source;
	struct quic_conn_id_set		dest;
	struct quic_path_group		paths;
	struct quic_cong		cong;
	struct quic_pnspace		*space[QUIC_PNSPACE_MAX];
	struct quic_crypto		*crypto[QUIC_CRYPTO_MAX];

	struct quic_outqueue		outq;
	struct quic_inqueue		inq;
	struct quic_packet		packet;
	struct quic_timer		timers[QUIC_TIMER_MAX];
};
```

第一个成员 `inet` 就是 `struct inet_sock`，`quic_sk()` 的转换是直接强转（`socket.h:116-119`）。

![§6 lxin/quic 整体的样子](pics/06-c-shape.svg)

图的左边是这份代码，右边是 Linux TCP 的同一张图（一个结构体、三个入口、一把锁和待办队列），同一样东西画在同一个位置；右边没有的地方标"没有"。

和第五篇 §0 的"一个结构体、三个入口、一把锁"对一下：布局是同一种。一条连接是内核里的一个结构体，程序、软中断、定时器三处改它，一把锁加待办队列排先后（§6.3）。不同在结构体里装的东西：`tcp_sock` 装的是编号、发送队列和重发队列、窗口；这里多了流表、三个包号空间、连接 ID 集合、路径组和各层级的加密状态，这些都是 QUIC 协议里有而 TCP 里没有的东西。

### §6.2 十二个零件逐个对

先交代一点：下表里"和用户态 QUIC 比"一列，对的是 §5 写的规范（RFC 9000、9001、9002）和 quiche 库的做法。凡是读 `outqueue.c`、`frame.c`、`socket.c` 里 listen / accept 得出的格子，见 §6.1 的说明。

| 零件 | 有没有 | 放在哪 | 怎么做的 | 和 Linux TCP 比 | 和用户态 QUIC 比 |
|---|---|---|---|---|---|
| 01 两个对象 | 有 | `socket.h:88`、`socket.c:1839` | close 时发关闭帧，当场释放连接记录 | 前半一样；TCP 的 close 留孤儿记录发完数据 | 连接都结束于 close；被杀时内核替它 close（读代码推的） |
| 02 包找连接记录 | 有，四张表 | `common.c:31`、`packet.c:576` | 先按本端连接 ID 查，查不到才用监听表和四个数 | 不一样：TCP 只按四个数查 | 规范同样按连接 ID；quiche 的表在应用里，这里全机一张 |
| 03 包的容器 | 有，两层 | `frame.h:106`、`packet.c:2339` | 数据先拷进帧，装包时再拷进 `sk_buff`；重发的是帧 | 不一样：TCP 的底稿和发出去的包共用数据 | 接近：都按帧或流留底稿，不留整包 |
| 04 三个入口 | 有，三个加两个 | `path.c:20`、`timer.c:15` | 收包在 UDP 的软中断里进来；另有工作队列和异步解密回调 | 基本一样：多两个入口 | 不一样：quiche 三个入口都在应用的循环里 |
| 05 一把锁和待办队列 | 有 | `packet.c:647`、`socket.c:3022` | 占着时包进待办队列，定时器记一位，放锁时补做 | 一样；待办队列的上限不一样 | 不一样：quiche 没有锁，没有待办队列 |
| 06 握手排队 | 有，只一个队列 | `socket.h:72`、`packet.c:1127` | 先 Retry 验地址；建小请求；accept 时才建 sock | 不一样：没有半连接队列，没有 cookie | 接近：都靠 Retry 和三倍上限；TLS 一个在用户态一个在库里 |
| 07 重发的两条路 | 有 | `outqueue.c:1083`、`outqueue.c:1189` | 包号差 3 或超 9/8 个往返判丢；否则靠探测超时；重发的是帧 | 不一样：没有重复确认计数，没有 RACK 窗口 | 一样：都按 RFC 9002，常数相同 |
| 08 拥塞窗口 | 有 | `cong.c:394`、`cong.c:646` | Reno 和 CUBIC 两种，默认 Reno；起步窗口照 RFC 9002 | 基本一样：默认算法两边定法不同 | 接近：quiche 默认 CUBIC，每条路径一份 |
| 09 两个缓冲区 | 有，另加两级窗口 | `protocol.c:700`、`outqueue.h:24` | socket 缓冲上限，加连接和流两级窗口 | 基本一样；多两级窗口，没有零窗口询问 | 接近：窗口两级相同；quiche 没有全机内存上限 |
| 10 连接上的定时器 | 有，五个 | `timer.h:11`、`timer.c:15` | 丢包、确认和空闲、路径、PMTU、发送节奏 | 不一样：TCP 另有零窗口询问、保活 | 不一样：quiche 的定时器由应用到点调 `on_timeout` |
| 11 小包合并和延迟确认 | 有 | `outqueue.c:116`、`packet.c:2024` | 有 Nagle 式攒包；确认最多等 25 ms | 基本一样；确认的规则不同 | 不一样：quiche 不攒包，确认带在下次发包里 |
| 12 网卡一侧合并和拆分 | 没有 | `packet.c:2907`、`family.c:188` | 每个 UDP 数据报单独发一次，收也一包一回调 | 不一样：Linux 只给 TCP 开 GSO | 不一样：quiche 的命令行服务端可用 UDP_SEGMENT |

十二样归成三堆。基本一样的五样：04 三个入口、05 一把锁和待办队列、08 拥塞窗口、09 两个缓冲区、11 小包合并和延迟确认，各有一处细节不同，见表。不一样的六样：01 两个对象、02 包找连接记录、03 包的容器、06 握手时排队的两个地方、07 重发的两条路、10 连接身上的定时器。没有的一样：12 网卡一侧的合并和拆分。

04 和 05 放 §6.3，02 放 §6.4，01 放 §6.5，06 放 §6.6，12 放 §6.7，08、09、11 以及 07 的常数放 §6.8；03、07、10 不单开小节，在这里说完。

03：这份代码发的东西有两份。用户数据进内核时先拷进帧（`kquic/modules/net/quic/frame.c:326`），装包时再拷进新建的 `sk_buff`（`packet.c:2342-2344`），帧挂在 `transmitted_list` 上当底稿；丢了以后重发的是帧，装进新包，用新包号（`outqueue.c:1043-1081`）。TCP 不同：发出去的是底稿的副本，两份共用数据（第五篇 §7）。作者把"发送路径多一次拷贝"列为比 TCP 慢的原因之一（`kquic/README.md:414`）。这里 C1·发包带上指纹 的指纹是包号，包号不重用。

07：判丢的包号差 3 和时间 9/8 个往返，数和 RFC 9002 一样，放在 §6.8 的表里；Linux TCP 另有按时间判丢的窗口，也没有"重发的是帧"这一点。

10：这份代码没有零窗口询问和保活的专用定时器：对方的窗口用完时发 DATA_BLOCKED 一类的帧，靠探测超时重发（`outqueue.c:182`）；保活用路径定时器发 PING（`timer.c:111-118`）。

08 要把默认算法并排写出来：这份代码默认 Reno（`cong.c:646`），CUBIC 要用 socket 选项 `congestion_control_algo` 换（`socket.c:2270`），只有这两种，不是可注册的框架（`cong.c:394-409`）；Linux TCP 的默认算法由内核配置决定（`linux/Documentation/networking/ip-sysctl.rst:412-416`），第五篇 §2.1 自己编的内核默认是 cubic。

### §6.3 收包在软中断里、占着连接记录时包进待办队列、定时器到点占着就记一位：和 TCP 是同一套做法

它怎么做：QUIC 的包是 UDP 的数据报，所以收包走 UDP 的路。内核在每个 UDP 隧道 socket 上设了一个收包钩子 `quic_udp_rcv`；UDP 在软中断里收到包，先验校验和，再调这个钩子；钩子去查连接记录，然后做的判断和 TCP 完全一样：程序占着连接记录，包就进待办队列；没占着，当场处理。定时器到点也一样：占着就记一位，等程序放锁时补做。

收包这条路的调用链：

```
udp_queue_rcv_one_skb         linux/net/ipv4/udp.c:2402   （软中断里，经 encap_rcv 调下去）
  quic_udp_rcv                kquic/modules/net/quic/path.c:20
    quic_packet_rcv           kquic/modules/net/quic/packet.c:627
      sk_add_backlog          kquic/modules/net/quic/packet.c:650   （程序占着：排进待办队列）
      quic_backlog_rcv        kquic/modules/net/quic/socket.c:3082  （没占着：当场处理）
```

钩子是创建 UDP socket 时设的（`kquic/modules/net/quic/path.c:94-96`：`encap_rcv = quic_udp_rcv`）；`encap_rcv` 在 UDP 自己的收包函数里被调到（`linux/net/ipv4/udp.c:2441`），所以整条路都在软中断里。`quic_packet_rcv` 里的判断：

源码 `kquic/modules/net/quic/packet.c:647-662`：

```c
	bh_lock_sock(sk);
	if (sock_owned_by_user(sk)) {
		/* Socket is busy (owned by user context): queue to backlog. */
		err = sk_add_backlog(sk, skb, READ_ONCE(sk->sk_rcvbuf));
		if (err) {
			bh_unlock_sock(sk);
			sock_put(sk);
			goto err;
		}
		QUIC_INC_STATS(net, QUIC_MIB_PKT_RCVBACKLOGS);
	} else {
		/* Socket not busy: process immediately. */
		QUIC_INC_STATS(net, QUIC_MIB_PKT_RCVFASTPATHS);
		sk->sk_backlog_rcv(sk, skb); /* quic_backlog_rcv(). */
	}
	bh_unlock_sock(sk);
```

程序占着：包进 `sk_add_backlog`，上限是 `sk_rcvbuf`，成功时统计加一，失败就丢掉。没占着：直接调 `quic_backlog_rcv`，也就是 `quic_packet_process`。程序放锁时，`release_sock` 把待办队列里的包逐个交给同一个 `quic_backlog_rcv`，和 TCP 把待办交给 `tcp_v4_do_rcv` 是同一个位置（第五篇 §9.2）。

定时器到点、和程序放锁时补做的调用链：

```
quic_timer_timeout       kquic/modules/net/quic/timer.c:15    （定时器到点：占着记一位，没占着直接处理）
release_sock             linux/net/core/sock.c:3791           （程序放锁）
  __release_sock         linux/net/core/sock.c:3196           （先补做待办队列里的包）
    quic_backlog_rcv     kquic/modules/net/quic/socket.c:3082
  quic_release_cb        kquic/modules/net/quic/socket.c:3022 （再逐位补做记下的定时器）
```

五个定时器的回调都走同一个壳：

源码 `kquic/modules/net/quic/timer.c:15-32`：

```c
static void quic_timer_timeout(struct quic_timer *t, int type, int defer_bit,
			       void (*handler)(struct sock *sk))
{
	struct quic_sock *qs = container_of(t, struct quic_sock, timers[type]);
	struct sock *sk = &qs->inet.sk;

	bh_lock_sock(sk);
	if (sock_owned_by_user(sk)) {
		if (!test_and_set_bit(defer_bit, &sk->sk_tsq_flags))
			sock_hold(sk);
		goto out;
	}

	handler(sk);
out:
	bh_unlock_sock(sk);
	sock_put(sk);
}
```

占着就在 `sk->sk_tsq_flags` 里记一位并持有一个引用，不占着直接处理；放锁时 `quic_release_cb` 看这些位逐个补做。`quic_release_cb` 的第一行注释是 `Similar to tcp_release_cb().`（`kquic/modules/net/quic/socket.c:3024`）。

和第五篇 §8、§9 逐条对，再对一句 §5 的用户态 QUIC：

| 项 | Linux TCP（第五篇） | 这份代码 | 用户态 QUIC（§5） |
|---|---|---|---|
| 包从哪进来 | IP 层交给 `tcp_v4_rcv`，在软中断里（§8） | IP 层交给 UDP，UDP 在软中断里调收包钩子 | 应用从 UDP socket 读出来，自己调 `recv` |
| 程序占着时 | `tcp_add_backlog`：先试着并到队尾的包，再算上限，排进待办队列（§9.2） | `sk_add_backlog` 一步，没有并包这一步 | 没有这件事，没有锁 |
| 待办队列的上限 | 两倍 `sk_rcvbuf` 加一半 `sk_sndbuf` 再加 64 KB（§9.2） | `sk_rcvbuf` | 没有这个队列 |
| 放锁时 | `release_sock` 里 `__release_sock` 逐个交给 `tcp_v4_do_rcv` | 同一个 `release_sock`，逐个交给 `quic_backlog_rcv` | 没有 |
| 定时器到点而程序占着 | 记一位，`tcp_release_cb` 补做（`linux/net/ipv4/tcp_timer.c:742`、第五篇 §14） | 记一位，`quic_release_cb` 补做 | 定时器由应用到点去调 `on_timeout` |
| 放锁时能补做的事 | 五位 | 八位，其中五位是定时器，另有推迟发包和推迟处理解密完成的包 | 没有 |

上限是这两边唯一不同的地方；补做的事项多几样，是因为 QUIC 多了五个定时器和异步解密，不是做法不同。上限的算式：TCP 在 `tcp_add_backlog` 里用 `linux/net/ipv4/tcp_ipv4.c:2088-2098` 这一段算，这份代码直接把 `sk->sk_rcvbuf` 交给 `sk_add_backlog`（`packet.c:650`）。按第五篇 §9.2 日志里的接收缓冲 8192 字节、发送缓冲 46080 字节代入，TCP 的上限是 104960 字节，这份代码的算式给出 8192 字节。这只是把公式代入，这份代码没有跑过那个实验，它的 socket 缓冲默认值也不是这两个数。

![§6 同一件事三种放法：程序占着连接记录时包到了、定时器到点了](pics/06-c-diff.svg)

图从上到下是同一件事：程序占着连接记录的时候，包到了、定时器到点了。左边 Linux TCP，中间这份代码，右边用户态的 quiche；两个内核里的做法一样，只有待办队列的上限不同，quiche 没有这件事。

为什么这里和 TCP 一样：C7·进程不一定在场 对两边是同一个要求。包到了不能等程序，而程序占着连接记录的时候，它可能睡在系统调用里、被缺页卡住，软中断又不能直接去改。QUIC 把连接放在内核里以后，这件事和 TCP 一模一样，解法也就一样：占用标记加待办队列，放锁时补做。规范没有规定锁，这是实现自己的事，这份代码选了内核里现成的那套，直接用 `sk_add_backlog`。用户态 QUIC 不需要这一整套：库不自己收包、不设定时器，由应用的循环来调，同一时刻只有一处在改连接（§5）；C7·进程不一定在场 在那边是被放弃的，不是被满足的（§5）。

代价：没有查到作者对待办上限取值的说明。上限满了，包直接丢，QUIC 靠自己的丢包检测补回；第五篇 §9 里 TCP 的上限是 104960 字节，程序占着 8 秒丢了 1844 到 1845 个包，这份代码没有跑过同样的实验，没有量过。此外，包在到钩子之前已经过了 IP 层和 UDP 层，UDP 还先验了校验和（`linux/net/ipv4/udp.c:2438`），没有查到这一层额外开销的测量。

### §6.4 找连接记录：四张表，先凭连接 ID 找，四个数是后备

它怎么做：因为 C8·一台机器上很多程序，包到了要分得清是给谁的，TCP 的办法是凭包头里的四个数（本机地址端口、对方地址端口）。QUIC 的包头里带连接 ID（包头里带的一串字节，标明这个包属于哪条连接），连接是哪一条不再由地址决定，地址变了连接还是同一条；所以这份代码的主键是连接 ID，四个数只是后备。一共四张全机共用的表：

| 表 | 按什么算格子 | 用来做什么 |
|---|---|---|
| `shash` | 本端连接 ID 的 jhash 加网络命名空间（`common.c:82-88`） | 主路径：收到的包凭目的连接 ID 找连接记录 |
| `lhash` | 本端端口（`common.c:70-75`） | 后备：找监听 socket；第一个 Initial 包也靠它 |
| `chash` | 两端地址端口（`common.c:45-58`） | 后备：连接 ID 查不到时凭四个数；收对方的无状态重置 |
| `uhash` | UDP 本地端口（`common.c:91-97`） | 不用来找连接，让多条连接共用一个 UDP socket（`path.c:266-275`） |

无状态重置是一端已经没有连接状态时，对收到的包回的一个固定格式的包，让对方知道这条连接没了。调用链：

```
quic_packet_get_sock           kquic/modules/net/quic/packet.c:554
  quic_conn_id_lookup          kquic/modules/net/quic/connid.c:24    （先按连接 ID 查 shash）
  quic_listen_sock_lookup      kquic/modules/net/quic/socket.c:258   （后备：监听表）
  quic_sock_lookup             kquic/modules/net/quic/socket.c:189   （后备：四个数）
```

四张表是 `struct quic_hashinfo` 的四个成员（`kquic/modules/net/quic/common.c:31-36`）。短头包（握手完成以后发的包）的查法，源码在 `packet.c:573-596`：先按固定长度的目的连接 ID 查，长度是 8 字节（`QUIC_CONN_ID_DEF_LEN`，`common.h:22`），因为本端只发这个长度的连接 ID；查不到，先查监听表（注释说可能要从监听 socket 发无状态重置），再查四个数的表（注释说可能是在收对方的无状态重置）。长头包（握手阶段用，带着目的连接 ID 的长度）先查连接 ID，再查地址加连接 ID，最后才是监听表，用来接第一个 Initial 包（`packet.c:599-623`）。

读表只用 `rcu_read_lock`，不拿自旋锁；加入和删除才拿桶的 `spin_lock_bh`（`socket.c:742-746`）。找到以后用 `refcount_inc_not_zero` 拿一个引用（`connid.c:39`）。表是全机一张，不是每个网络命名空间一份，表项在比较时才看命名空间（`socket.c:209-210`、`connid.c:34-35`）。

表的大小按内存算（`common.c:149-183`）：内存页数不小于 128K 页（4 KB 页时是 512 MB 以上）时，取页数右移 `22 - PAGE_SHIFT` 位，向上取到 2 的幂；不到时右移 `24 - PAGE_SHIFT` 位。`shash` 上限 64K 个桶，另三张上限 16K 个桶。算例：8 GB 内存、4 KB 页，页数约 2 的 21 次方，右移 10 位得 2 的 11 次方，四张表都是 2048 个桶。这个算例是按公式代入的，页数是按 8 GB 除以 4 KB 估的，没有在机器上量过。

和 Linux TCP 比：TCP 的 `__inet_lookup_established` 凭两端地址端口算格子，读的时候同样用 RCU 不加锁（第五篇 §6，`linux/net/ipv4/inet_hashtables.c:540-543`）。同样是不加锁地读，不同在凭什么：TCP 只有按四个数查的一张表，加一张监听表；这份代码多了按连接 ID 的一张，并且它是主路径。这是 C8·一台机器上很多程序 在 QUIC 里换了一个地方成立：由连接 ID 分，不由地址端口分；C6·两端只能靠包对齐状态 也因此能在地址变了的时候继续对得上。

和用户态 QUIC 比：规范（RFC 9000 5.1）就是这么规定的，每端自己挑对方要用的连接 ID，所以是一样的。不同在表放在哪：quiche 是库外面应用里的一张 `HashMap`，键是连接 ID（`quiche/quiche/examples/server.rs:50`，§5），库只管一条连接里面连接 ID 对应哪条路径；这份代码是内核里的全机一张表。

代价：一条连接可以有多个本端连接 ID 同时在表里，上限常量是 8（`QUIC_CONN_ID_LIMIT`，`connid.h:11`），每条连接占的表项可能比 TCP 多。这是上限，实际同时在表里的个数没有逐路核对；没有查到对这一点的测量。

### §6.5 close 以后不留连接记录把数据发完，发一个关闭帧就结束

它怎么做：程序 `close` 进到 `quic_close`。因为 QUIC 的关闭是一个帧，这份代码在 close 的调用里就把它发出去，然后立刻把连接记录从全机表里摘掉、释放，没有"留着记录接着发"这一步。

调用链：

```
quic_close                      kquic/modules/net/quic/socket.c:1839   （close(fd) 经 inet_release 调到）
  quic_outq_transmit_app_close  kquic/modules/net/quic/outqueue.c:667
    quic_outq_transmit          kquic/modules/net/quic/outqueue.c:688   （先按窗口发一轮）
    quic_outq_transmit_frame    kquic/modules/net/quic/outqueue.c:691   （发关闭帧）
  quic_unhash                   kquic/modules/net/quic/socket.c:807     （从全机表里摘掉）
  quic_destroy_sock             kquic/modules/net/quic/socket.c:566     （经 sk_common_release；释放队列、定时器、流）
```

源码 `kquic/modules/net/quic/socket.c:1839-1850`：

```c
static void quic_close(struct sock *sk, long timeout)
{
	lock_sock(sk);

	quic_outq_transmit_app_close(sk);
	sk->sk_prot->unhash(sk);
	quic_set_state(sk, QUIC_SS_CLOSED);

	release_sock(sk);

	sk_common_release(sk);
}
```

`quic_outq_transmit_app_close` 对已经建立的连接，先把队列里受拥塞窗口和防放大限制允许的东西发一轮（源码注释是 `Flush before sending close frame.`，`outqueue.c:688`），再发一个应用层的关闭帧（CONNECTION_CLOSE：告诉对方这条连接结束了，带一个错误码）。握手还没完的连接发 Initial 或 Handshake 层的关闭帧（`outqueue.c:676-682`）。没发出去的数据没有"发完再关"的逻辑：`quic_outq_free` 把队列清空（`outqueue.c:1489`），已经发出去但还没被确认的帧一起释放，连接没了，丢了也没人重发。关闭帧本身不要求对方确认（`packet.c:2348-2355`：不要求确认的帧不进 `transmitted_list`），所以不会重发，只发这一次。定时器的处理函数开头都有 `if (quic_is_closed(sk)) return;`（`timer.c:41`、`74`、`95`、`131`、`145`），连接关了以后，挂着的定时器到点什么也不做。

和 TCP 比：TCP 的 `__tcp_close` 在没有未读数据时调 `tcp_send_fin`（`linux/net/ipv4/tcp.c:3259`），然后 `sock_orphan`（`tcp.c:3267`），连接记录变成孤儿，留在内核里把没发完的数据和 FIN 发完（第五篇 §5）。这份代码是反过来的：连接记录和没发完的数据一起结束。

第五篇 §5 把 TCP 的 close 改成当场断开以后，client 写了 2097152 字节就 close，server 只读到 14480 字节；这份代码的 close 在"当场没了"这一点上和那个改过的内核相近，不同在发的是关闭帧、不是重置，并且先按窗口发了一轮。这份代码没有跑过同样的实验。

为什么能这样：QUIC 里关闭是一个帧，发出去以后，发的一端马上进入关闭中的状态（RFC 9000 10.2，`rfc/rfc9000.txt:3168-3176`），不需要 TCP 那样半关闭以后继续收发。C7·进程不一定在场 在这里的做法变了：TCP 靠内核留一份孤儿记录替走了的程序发完；这里靠进程退出时内核发一个关闭帧，没发完的数据直接丢。

进程被杀的情形，这一条是读代码推出来的，没有跑过：进程被杀，内核替它关掉打开的 fd，关 fd 走到 `quic_close`（socket 的操作表里 `release` 是 `inet_release`，`protocol.c:516`，协议的 `close` 是 `quic_close`，`socket.c:3098`），一路都在内核里，不需要程序参与，所以内核会发出关闭帧，对端马上知道。前提是没有别的进程还拿着这个 fd。关闭帧只发一次，这个数据报要是丢了，对端要等空闲超时，默认值是 30 秒（`QUIC_DEF_IDLE_TIMEOUT`，`timer.h:33`；两端协商后取较小者）。

和用户态 QUIC 比：连接结束的时刻一样，程序一 close 就结束，规范也是发关闭帧（RFC 9000 10.2）。不一样的是 quiche 里 `close` 只记下错误码，要等应用接着调 `send` 才发出关闭帧；进程没了就没有谁再发包，对端靠空闲超时发现（§5）。这份代码里连接状态在内核里，进程死了也不影响这一步。

代价：没发完的数据会丢；程序在 `close` 之前要自己确认数据已经被对端读走，用别的帧或者应用协议里的确认。这是从 `quic_close` 的写法推出来的，没有跑过。说明信和 README 都没有写这是不是有意的取舍，没有查到作者对"close 不等发完"的说明。

### §6.6 握手时只有一个队列，握手的加密在用户态做，accept 的时候才建连接记录

它怎么做：因为第五篇 §10 的 TCP 在握手时有两个队列，一个放握到一半的记录，一个放握完了等 accept 的连接；这份代码只有一个，放的是一条条还没有 accept 的请求。这份代码里 TLS 的消息生成和解析不在内核里，握手的加密部分由用户态做，所以连接记录要等到 accept 才建。

调用链：

```
quic_packet_listen_process       kquic/modules/net/quic/packet.c:959      （第一个 Initial 包到监听 socket）
  quic_packet_retry_create_and_xmit  kquic/modules/net/quic/packet.c:692   （开了地址验证、没带令牌：回 Retry）
  quic_request_sock_create       kquic/modules/net/quic/socket.c:59        （验过了：建一个小请求，放进等 accept 的链表）
quic_accept                      kquic/modules/net/quic/socket.c:1780      （程序 accept：这时才建 sock）
quic_server_handshake            kquic/libquic/server.c:141                （用户态：GnuTLS 做握手）
  quic_sock_set_crypto_secret    kquic/modules/net/quic/socket.c:2397      （setsockopt 把密钥交给内核）
```

`listen` 做的事：设 `sk_max_ack_backlog` 为 backlog，把 sock 放进监听表，装好生成 Retry 和无状态重置令牌的密钥（`protocol.c:53-136`）。第一个 Initial 包到了，如果服务器选了验证对方地址，没带令牌就回 Retry（Retry 是服务器回给客户端的一个包，里面带一个令牌，要客户端带着令牌重来，借此证明它真能在自己说的地址上收到包）：

源码 `kquic/modules/net/quic/packet.c:1127-1137`：

```c
		if (!token.len) {
			/* rfc9000#section-8.1.2:
			 *
			 * Upon receiving the client's Initial packet, the
			 * server can request address validation by sending a
			 * Retry packet containing a token.
			 */
			err = quic_packet_retry_create_and_xmit(sk);
			consume_skb(skb);
			return err;
		}
```

令牌验过了，才建请求：满了（`sk_acceptq_is_full`，上限是 listen 给的数）就回一个 Initial 层的 CONNECTION_REFUSED（`packet.c:1169-1181`），不是丢包，也不是 cookie。请求（`struct quic_request_sock`，`socket.h:72-86`）里有两端地址、两端连接 ID、一个待办包队列；它不是 `struct sock`，所以 accept 之前一条请求只占这么一点内存。请求自带的待办包队列有限额：接收缓冲除以 backlog，但不小于 `QUIC_MIN_UDP_PAYLOAD * 4`，即 4800 字节（`socket.c:98-110`）。

`accept` 才建 `struct sock`：`quic_accept` 先等 `reqs` 链表非空，再 `sk_alloc` 一个新 sock，复制配置、装初始密钥、建连接 ID、放进哈希表、状态置 ESTABLISHING，最后把请求里排着的包交给新 sock（`socket.c:1700-1778`）。TLS 握手的往返发生在 accept 返回的这个 socket 上，那时已经是正式的连接记录、进了哈希表。程序用 `libquic` 在这个 socket 上做 TLS，握手得出的密钥交给内核，设好应用层密钥以后状态置 ESTABLISHED（`socket.c:2570`）。所以这份代码里没有"握到一半的记录"这一层单独的存储。

和 TCP 比（第五篇 §10）：TCP 在 SYN 到来时建 `request_sock` 进半连接队列，三次握手完成才建出子 sock 放进等 accept 的队列；半连接太多靠 syncookie，默认开（`linux/net/ipv4/tcp_ipv4.c:3525`）；等 accept 的队列满了丢包并记 `LISTENOVERFLOWS`（`linux/net/ipv4/tcp_input.c:7679-7682`）。第五篇 §10 的实验里，listen 给 8，队列停在 9 条。这份代码的 accept 之前只有请求，满了回 CONNECTION_REFUSED，防假地址用 Retry 加三倍限额，不用 cookie。

为什么能这样：C6·两端只能靠包对齐状态。在 QUIC 里这件事靠包里的令牌对齐：令牌里编码了客户端的地址，服务器不需要为没验证的地址保存任何东西；令牌有时限，Retry 令牌 3 秒，普通令牌 10 分钟（`QUIC_TOKEN_TIMEOUT_RETRY`、`QUIC_TOKEN_TIMEOUT_REGULAR`，`crypto.h:18-19`，单位是微秒）。这和 cookie 的效果是一样的，服务器先不留状态，这是对照两边源码读出来的，规范没有这样写。另一道防线是防放大的三倍限额，地址验证之前一直受它限制：

源码 `kquic/modules/net/quic/outqueue.c:43-51`：

```c
	/* rfc9000#section-21.1.1.1: Anti-amplification limit for server before
	 * path validation.
	 */
	if (quic_is_serv(sk) && !paths->validated) {
		if (paths->ampl_sndlen + len > paths->ampl_rcvlen * 3) {
			paths->blocked = 1;
			return true;
		}
	}
```

没验证地址的服务器，发出的字节数不能超过收到的三倍（`ampl_sndlen + len > ampl_rcvlen * 3`）。规范的要求在 `rfc/rfc9000.txt:2221-2223`。

和用户态 QUIC 比：规范 8.1 的做法是一样的，Retry 加三倍上限，quiche 也这样做（§5）。不同在两处：quiche 的握手和加密都在库里，调 BoringSSL 完成，`accept` 是一个普通函数，当场返回一个连接，没有监听 socket 上等 accept 的队列，上限由应用自己定（§5）；这份代码里 Retry 是内核做的，TLS 在用户态做，还有一个有上限的等 accept 的链表。

代价：握手的 TLS 部分放在用户态，要多出 `sendmsg`、`recvmsg` 来回进出内核；README 里没有这一部分的测量，没有查到。用了 Retry 多一个往返，公开的 Retry 延迟测量也没有查到。

### §6.7 没有网卡一侧的大容器：每个 UDP 数据报单独发，作者自己量的吞吐差得多

它怎么做：因为每个包从上到下走一遍协议栈的花费不随包的大小变，网卡变快以后包太碎就成了问题（第五篇 §16），TCP 往下交的是一个装着几十个包数据的大容器，到最后才由网卡或者内核拆开，这件事叫 GSO。这份代码没有这样做：在 `kquic/modules/net/quic/` 和 `kquic/libquic/` 里搜 `gso`、`segs`、`UDP_SEGMENT`、`skb_shinfo`、`gro`、`offload`，唯一碰到 `skb_shinfo` 的是 `quic_packet_bundle`（`packet.c:2907`），它把几个 QUIC 包（比如 Initial 加 Handshake）并进同一个 UDP 数据报，对应规范里的"coalescing"，不是网卡一侧的合并。每个 UDP 数据报单独走一次发送（`quic_packet_flush`，`packet.c:3022`，最后到 `udp_tunnel_xmit_skb`，`family.c:188`）；收的时候一个数据报一次钩子回调，没有 `gro_receive`，这是搜不到 `gro` 得出的结论。

Linux 为什么给 TCP 有、给它没有：`sk_setup_caps` 里只有 TCP 才被加上 `NETIF_F_GSO`：

源码 `linux/net/core/sock.c:2634-2639`：

```c
	if (sk_is_tcp(sk)) {
		struct inet_connection_sock *icsk = inet_csk(sk);

		sk->sk_route_caps |= NETIF_F_GSO;
		icsk->icsk_ack.dst_quick_ack = dst_metric(dst, RTAX_QUICKACK);
	}
```

这不是八条硬条件里的哪一条，是这份代码目前没做的一件事：v19 说明信把"QUIC 没有 GSO"列为它比 TCP 慢的第一条原因。用户态 QUIC 在这一项上可以自己做：§5 里 quiche 的命令行服务端在内核支持、并且设置了发送时间戳时，用 `UDP_SEGMENT` 一次交一批（`quiche/apps/src/sendto.rs:33-39`）。

代价：全是作者自己量的，用的是 iperf，100G 网卡，没有查到第三方的复现。下表单位是 Gbit/s，MTU 1500，列是 iperf 每次发送的字节数，每格写"QUIC 对照项"：

| 来源 | 对照 | 1024 | 4096 | 16384 | 65536 |
|---|---|---|---|---|---|
| v19 说明信 | QUIC 对 kTLS | 2.27 对 3.26 | 3.02 对 6.97 | 3.36 对 9.74 | 3.48 对 10.8 |
| README | QUIC 对 kTLS | 1.67 对 2.16 | 3.04 对 5.04 | 3.49 对 7.84 | 3.83 对 7.95 |
| README | 关掉 TCP 的 GSO 后的 kTLS | 1.73 | 3.12 | 4.05 | 4.28 |
| README | QUIC（关 1-RTT 加密）对 TCP | 2.17 对 2.49 | 3.59 对 8.36 | 6.09 对 15.1 | 6.92 对 16.2 |
| README | 关掉 TCP 的 GSO 后的 TCP | 2.50 | 4.12 | 4.86 | 5.04 |

说明信的表和 README 的表量的是同一批对照，数字却不同；README 没写测量日期、机器型号、重复几次，所以两张表不能互相验证（`kquic/README.md:361-412`）。

README 里 MTU 9000、每次 65536 字节时，kTLS 是 8.90，关掉 GSO 后是 8.82（`kquic/README.md:384-385`）；作者据此写：GSO 对 TCP 在 MTU 1500 和大消息时贡献很大（`kquic/README.md:410-411`）。README 还写明，关掉 TCP 的 GSO 的办法是改内核，去掉 `sk_setup_caps` 里的 `sk_is_tcp()` 判断（`kquic/README.md:406-408`）。按这几行读：MTU 1500、每次 65536 字节，kTLS 从 7.95 降到 4.28，和 QUIC 的 3.83 接近；TCP 从 16.2 降到 5.04，QUIC（关加密）是 6.92。作者列的另外三条原因是：发送路径多一次拷贝，QUIC 要多做一次头保护的加密，QUIC 的流数据头更长（说明信，README 里是同样三条）。

第五篇 §16 在虚拟网卡上把 TCP 每趟装的包数改成 1，吞吐从 113 降到 6.8 Gbit/s（用的是虚拟网卡，没有真网卡来拆，两台实验机同时跑，只能看量级），环境不同，数不能和上表直接比，方向是一样的。内存占用、延迟、CPU 开销的测量，没有查到。

### §6.8 躲不掉的几样

躲不掉的是要解决的问题：丢了要重发，要估计往返时间，要有探测，窗口要受限，路满了只能由发送方自己试。解法的细节不一定要一样。下表把这份代码的数和 Linux 7.0 TCP 的数并排放，Linux 一侧的数引自 `linux/` 下的源码。

| 项 | 这份代码的数和出处 | Linux 7.0 TCP 的数和出处 |
|---|---|---|
| 判丢：包号差 | 3（`cong.h:12`，用在 `outqueue.c:1121`） | 3（`linux/include/net/tcp.h:96`），另有按时间判丢的窗口 |
| 判丢：时间 | 9/8 个往返，最少 1 ms（`cong.h:13-14`） | RACK：`rack.rtt_us + reo_wnd`（`linux/net/ipv4/tcp_recovery.c:32-35`） |
| 超时探测的间隔 | 探测超时 = 平滑往返 + `max(4*往返偏差, 1 ms)`，每次翻倍，最多翻 8 次（`outqueue.c:893`、`1179`） | 重发超时最小 200 ms，最大 120 秒，初始 1 秒（`tcp.h:164`、`162-163`、`169`） |
| 起步窗口 | `min(10*mss, max(14720, 2*mss))`（`cong.h:106-113`） | 10 个包（`tcp.h:271`） |
| 丢包后减多少 | Reno 减半（`cong.c:357`），CUBIC 乘 0.7（`cong.c:262`） | CUBIC 的 beta 是 717/1024，约 0.7（`tcp_cubic.c:50`） |
| 默认拥塞算法 | Reno，用 socket 选项换成 CUBIC（`cong.c:646`、`socket.c:2270`） | 由内核配置决定（`ip-sysctl.rst:412-416`） |
| 窗口 | 连接 2097120 字节，每条流 1048560 字节，流数各 100 条（`protocol.c:505-509`、`stream.h:11`） | 一个接收窗口，来自 `sk_rcvbuf` 和自动调整（第五篇 §13） |
| 确认的频率 | 最多等 25 ms（`common.h:14`）；乱序、非流数据、带 FIN 的流帧立刻确认（`frame.c:2784-2793`） | 收到超过一个 mss 且窗口右沿够远就立刻回，否则最多等 200 ms（`tcp_input.c:6142-6153`、`tcp.h:152`） |
| 小包合并 | 有：`MSG_MORE` 或有在途数据且不足一个满包就等（`outqueue.c:116-148`） | Nagle（`tcp_output.c:2213-2218`） |
| 对方窗口是 0 | 没有定时器；发 DATA_BLOCKED，靠探测超时重发（`outqueue.c:182`） | 零窗口询问定时器（`tcp_timer.c:388-436`） |

这些数大多一样，是因为 RFC 9002 就是照着 TCP 的做法写的，它自己写着判丢的包号差是"based on best practices for TCP loss detection"（`rfc/rfc9002.txt:549-550`）。确认的频率那一行有一处要说明：规范说至少每两个要确认的包确认一次（`rfc/rfc9000.txt:4179-4181`），这份代码里没有找到这样的计数，这是搜索意义上的没找到，按 ack 加 count、cnt、every、two 的写法搜过，没有命中，不排除别处有这样的逻辑。表后面说两边一点没变的：要靠编号和确认判断丢包（C1·发包带上指纹），超时靠量出来的往返时间（C3·延迟不可预知），对方的窗口只能由对方通告（C4·对方能收多少只有对方知道），路满了只能由发送方自己试，慢启动、拥塞避免、丢包后减窗都在（C5·路上容量没人报）。

### §6.9 和硬条件对一下

| 硬条件 | 在这份代码里 | 依据 |
|---|---|---|
| C1·发包带上指纹 | 成立，指纹是包号，底稿记在帧上 | §6.2、§6.8 |
| C2·到的次序不保证 | 这一节没有读收的一侧怎么把流数据按偏移排好，不下结论 | 无 |
| C3·延迟不可预知 | 成立，用规范里的探测超时和往返时间估计 | §6.8 |
| C4·对方能收多少只有对方知道 | 成立，分成连接和流两级窗口 | §6.2、§6.8 |
| C5·路上容量没人报 | 成立，默认 Reno，可换 CUBIC | §6.2、§6.8 |
| C6·两端只能靠包对齐状态 | 换了地方成立：靠连接 ID 和令牌 | §6.4、§6.6 |
| C7·进程不一定在场 | 成立，用 TCP 的同一套办法；close 时变弱：靠关闭帧，不留连接记录 | §6.3、§6.5 |
| C8·一台机器上很多程序 | 换了地方成立：靠连接 ID 分；全机共用的规矩是内存上限 | §6.4、§6.2 |

这一节可以带走的做法：一，新协议要放进内核时，可以挂在已有协议的收包钩子上，这份代码挂在 UDP 的 `encap_rcv` 上，不另造一条收包路，于是占用标记、待办队列、放锁时补做这一整套现成的做法能原样搬来用，出处在 §6.3。二，服务器防假地址时，先不为没验证的地址存状态：先发一个带令牌的包让对方带回来，没验证之前发出的字节不超过收到的三倍，没有 accept 之前只留一个不含 sock 的小请求，出处在 §6.6。

问题：同一份十二个零件，Linux TCP、lwIP、quiche、lxin/quic 四份实现各是怎么做的，放在一张表里看，哪几样四份实现都得有、做法只有两三种，哪几样只有 Linux 才有（§7）？

## §7 四份实现放在一起

先说结论：十二个零件里，躲不掉的是管"包在路上会怎样"的那几样：留底稿等确认、量往返时间定超时、从确认里判丢、拥塞窗口、对方报的窗口。四份实现里它们都在，连数字都相近。换了做法的是管"连接记录放在哪、谁来动它"的那几样：两个对象、三个入口、锁和待办队列、握手时的排队、定时器怎么挂、包怎么找到记录。它们跟着一件事变：连接记录和程序是不是在一起。

![§7 四份实现，十二个零件](pics/06-matrix.svg)

图里一行是一个零件，一列是一份实现。和 Linux 的 TCP 做法基本一样的格子是暗的，做法不同的格子是亮的，没有这样东西的格子是虚线框。亮的格子集中在上面六行；管重发和拥塞窗口的两行，四份实现都是暗的。

### §7.1 十二个零件，四份实现

表里每一格只写做法，出处在各自那一节（lwIP 在 §4，quiche 在 §5，lxin/quic 在 §6，Linux 的 TCP 在第五篇）。最后一列是结论：四份都一样的写"躲不掉"，不一样的写"换了"。

| 零件 | Linux 的 TCP | lwIP | quiche（QUIC） | lxin/quic（QUIC） | 结论 |
|---|---|---|---|---|---|
| 01 两个对象 | fd 通到 socket，socket 通到连接记录；程序 close 以后，内核留着记录把数据发完 | 只有连接记录一个；程序手里就是它的指针 | 只有进程里的一个 `Connection`；进程没了它就没了 | socket 和连接记录都在内核里；close 时发一个关闭帧就释放，不留下来发完数据 | 换了 |
| 02 包找连接记录 | 按两端的地址和端口四个数，全机一张哈希表 | 按四个数，沿链表挨个比 | 按包头里的连接 ID；表由程序自己建 | 先按连接 ID 查，内核里四张哈希表 | 换了 |
| 03 包的容器 | `sk_buff`；发出去的是底稿的另一个头，数据共用 | pbuf；发出去的和留底稿的是同一个 | 没有包对象；底稿是流的发送缓冲，包记录里只记帧头 | 包是 `sk_buff`，底稿是帧，数据拷两次 | 换了；留底稿这件事没换 |
| 04 三个入口 | 系统调用、收包软中断、定时器，可以在不同 CPU 上同时发生 | 也是三样，但都在同一个线程里轮流跑 | 也是三样，都由程序的循环来调 | 系统调用、UDP 的收包软中断、定时器，和 TCP 一样会同时发生 | 换了 |
| 05 一把锁和待办队列 | 每条连接一把锁；程序占着时包进待办队列 | 都没有；有操作系统时有一把可选的全局锁 | 都没有；库里没有锁 | 都有，写法照着 TCP | 换了 |
| 06 握手时排队的两个地方 | 握到一半的小记录一处，握完等 accept 一处；另有 syncookie | 没有队列；SYN 到就分配完整记录，握完直接调程序的函数 | 没有队列；用 Retry 加令牌让对方先证明地址，没证明前最多回 3 倍字节 | 一个队列，等 accept；Retry 和 3 倍的限制同规范 | 换了 |
| 07 重发的两条路 | 超时重发；从确认里判丢（3 个重复确认，或者按时间） | 超时重发；3 个重复确认重发一个段 | 探测超时；包号差 3 或者时间超过 9/8 倍往返时间判丢；重发的是帧，装进新包 | 同规范，常数相同 | 躲不掉；重发的单位换了 |
| 08 拥塞窗口 | 起步 10 个包，默认 CUBIC，可换 | 起步 4 个满包，算法不能换 | 起步 10 个包，默认 CUBIC，可换；每条路径一份 | 起步约 10 个包，默认 Reno，可换成 CUBIC | 躲不掉 |
| 09 两个缓冲区 | 每条连接有发送、接收上限；写不下 write 睡下；全机另有上限 | 上限是编译时的常数；写不下返回错误，不睡 | 每条流一个窗口，连接另有总窗口；写不下返回，不睡 | socket 的缓冲上限，加流和连接两级窗口 | 对方报窗口躲不掉；窗口分几层、写不下怎么办换了 |
| 10 连接身上的定时器 | 每条连接自己的几个定时器 | 全机一个滴答，每 250 毫秒扫所有连接 | 库不设定时器，只告诉程序下次什么时候来调 | 每条连接五个定时器 | 要有定时器躲不掉；挂在哪换了 |
| 11 小包合并和延迟确认 | 有小包合并；延迟确认 40 到 200 毫秒 | 有小包合并；延迟确认最多等 250 毫秒 | 不合并小包；没有延迟确认的定时器，下一次发包时带上 | 有小包合并；延迟确认上限 25 毫秒 | 换了 |
| 12 网卡一侧的合并和拆分 | 发的时候攒大容器，收的时候合并 | 没有 | 库里没有；命令行服务端可以把多个数据报一次交给内核 | 没有 | 换了；Linux 的 TCP 独有 |

数一下最后一列：只写"躲不掉"的 1 样（08），前半句是"躲不掉"的 3 样（07、09、10），只写"换了"的 8 样（03 的后半句另说）。这 8 样里，01、04、05、06 四样是跟着"连接记录放在哪"一起变的，§7.3 讲。

### §7.2 躲不掉的几样：数字都相近

这几样在四份实现里都有，是因为八条硬条件里管网络的那五条（C1·发包带上指纹 到 C5·路上容量没人报）说的是包在路上会怎样，和实现放在哪没有关系。只要包还是经过同一个网络，这几条就原样成立。

| 要解决的事 | 硬条件 | Linux 的 TCP | lwIP | quiche（QUIC） | lxin/quic（QUIC） |
|---|---|---|---|---|---|
| 没确认的数据留着 | C1·发包带上指纹 | 重发队列，确认了才释放 | `unacked` 队列，确认了才释放 | 流的发送缓冲，确认了才丢 | 帧留着，确认了才释放 |
| 量往返时间，加余量当超时 | C3·延迟不可预知 | 平滑值加偏差，下限 200 毫秒 | 同一个算法，一格 500 毫秒 | 平滑值加 4 倍偏差，下限 1 毫秒 | 同 quiche |
| 超时一次，下次等的时间翻倍 | C3·延迟不可预知 | 翻倍，上限 120 秒 | 翻倍，最多翻 7 次 | 翻倍 | 翻倍，最多翻 8 次 |
| 后面的包被确认了、前面的还没有，算丢 | C1·发包带上指纹、C2·到的次序不保证 | 3 个重复确认，或者按时间 | 3 个重复确认 | 包号差 3，或者 9/8 倍往返时间 | 同 quiche |
| 起步时一次发多少 | C5·路上容量没人报 | 10 个包 | 4 个满包（满包 536 字节时） | 10 个包 | 10 个满包，另有字节数的上下限 |
| 判丢以后窗口减多少 | C5·路上容量没人报 | CUBIC 乘约 0.7 | 减半 | CUBIC 乘 0.7，Reno 乘 0.5 | CUBIC 乘 0.7，Reno 乘 0.5 |
| 对方能收多少，由对方报 | C4·对方能收多少只有对方知道 | 每个确认带接收窗口 | 同 | 窗口更新帧，流和连接两级 | 同 quiche |

"3"这个数在四份里都出现，不是巧合。QUIC 的规范自己写了它是照 TCP 的经验定的：

规范 `rfc/rfc9002.txt:549-553`：

```
   The RECOMMENDED initial value for the packet reordering threshold
   (kPacketThreshold) is 3, based on best practices for TCP loss
   detection [RFC5681] [RFC6675].  In order to remain similar to TCP,
   implementations SHOULD NOT use a packet threshold less than 3; see
   [RFC5681].
```

这段在说什么：判丢的包号门槛建议取 3，依据是 TCP 判丢的经验；为了和 TCP 相近，实现不应该用比 3 小的数。

lwIP 的超时算法也一样，它的注释写的是直接取自 Jacobson 论文里的代码（§4.8）。所以这一类零件的做法是跟着网络走的：网络没换，做法就换不了多少。QUIC 是一个新协议，包的格式全换了，这几样仍然照着 TCP 写。

有一处要分开说：重发的单位。TCP 重发的是同一个编号的那段数据；QUIC 的包号只增不重用，丢了的包不整包重发，里面的帧装进一个新包号的包里再发（§5）。C1·发包带上指纹 要的是"丢了能发现、能补上"，两种做法都满足；QUIC 为什么这样做，规范写了原因：

规范 `rfc/rfc9002.txt:212-216`：

```
   TCP conflates transmission order at the sender with delivery order at
   the receiver, resulting in the retransmission ambiguity problem
   [RETRANSMISSION].  QUIC separates transmission order from delivery
   order: packet numbers indicate transmission order, and delivery order
   is determined by the stream offsets in STREAM frames.
```

这段在说什么：TCP 用同一个编号既表示发送的先后、又表示数据交给程序的先后，所以收到一个确认时分不清它确认的是原来那个包还是重发的那个；QUIC 把两件事分开，包号只表示发送的先后，数据的位置由流里的偏移表示。

### §7.3 换了做法的几样：是跟着三件事变的

把换了做法的零件一样一样问"它为什么在这份实现里不一样"，原因只有三种。

第一种：连接记录和程序在不在一起。这是变得最多的一种，管着 01、04、05、06 四样。

| | Linux 的 TCP | lwIP（回调接口） | quiche（QUIC） | lxin/quic（QUIC） |
|---|---|---|---|---|
| 连接记录在哪 | 内核里 | 协议栈的线程里，程序是这个线程调的函数 | 程序的进程里 | 内核里 |
| 程序不跑的时候，谁推着连接走 | 软中断和定时器 | 没有这种情形 | 没有谁 | 软中断和定时器 |
| 每条连接的锁和待办队列 | 有 | 没有 | 没有 | 有 |
| 程序 close 或者被杀以后 | 内核留着记录，接着发 | 记录由协议栈的状态机和定时器释放 | 连接跟着进程一起没了 | 内核发一个关闭帧，记录当场释放 |
| 这一篇的依据 | §5 的实验一：进程被杀后内核又发了 3 个包，恢复转发后 6.78 秒送到 | 读源码（§4） | §5 的实验一：进程被杀后 0 个包，对方等到空闲超时才结束 | 读源码，没有跑（§6） |

四份实现正好是两两一组。连接记录和程序在一起的两份（lwIP 的回调接口、quiche），都没有每条连接的锁，都没有待办队列，都只有一个对象。连接记录和程序分开的两份（Linux 的 TCP、lxin/quic），这几样都有。lxin/quic 是最直接的证据：它实现的协议和 quiche 是同一个，只是把连接记录从进程里搬进了内核，锁、占用标记、待办队列、放锁时补做就全部回来了，它的源码注释自己写着"Similar to tcp_release_cb()"（§6.3）。

所以这四样零件不是 TCP 这个协议要的，是"连接记录在内核里、程序在用户态"这种放法要的。背后是 C7·进程不一定在场：程序会死、会睡着，如果要求程序不在的时候连接还能往前走，记录就得放在程序外面；放在外面，就有两处会同时改它，就得有锁，有锁就得有地方放程序占着时到的包。反过来，如果接受"程序不跑连接就不动"，这一串都可以不要。quiche 接受了这一条，代价在实验一里量到了：进程被杀，对方要等 60 秒的空闲超时才知道。

第二种：凭什么认出一条连接。管着 02。

Linux 的 TCP 和 lwIP 都凭两端的地址和端口四个数，因为 TCP 的包头里只有这些。QUIC 的包头里另带一个连接 ID，quiche 和 lxin/quic 都凭它找。这一样跟着协议走，不跟着放法走：四份里是按协议分成两组的。量到的差别在 §5 的实验二：客户端的地址换掉以后，TCP 的旧连接 20 秒里一个包也发不出去，服务端读到 0 字节；QUIC 的程序新开一个 socket，库探测新路径一个来回，3.0 毫秒以后同一条连接接着用，服务端没有新建连接。对应的硬条件是 C6·两端只能靠包对齐状态 和 C8·一台机器上很多程序：这两条要的只是"包到了能分清是哪条连接的"，没有要求一定用地址来分。

找到记录用的结构（哈希表还是链表、表在内核里还是程序里）是另一回事，它跟着下面第三种变。

第三种：机器有多大、连接有多少。管着 02 的表、09 的上限、10 的定时器、12。

lwIP 沿链表找连接、连接记录从编译时定好的池子里拿（默认 5 条）、所有连接共用一个 250 毫秒的滴答，都是因为它的目标设备内存只有几十 KB，连接只有几条。C8·一台机器上很多程序 在这种设备上弱得多：没有"很多"。Linux 的服务器上连接以万计，所以是哈希表、运行时分配、每条连接自己的定时器。网卡一侧的合并和拆分（12）只有 Linux 的 TCP 有，它不是八条硬条件里的哪一条，是网卡变快以后每个包的固定开销成了瓶颈才加的（第五篇 §16）；lwIP 的设备没有这个问题，两份 QUIC 实现是还没做或者只做了一部分，lxin/quic 的作者把没有它列为比 TCP 慢的第一条原因（§6.7）。

### §7.4 开头那个问题的答案

问题是：同样的八条硬条件，换一个实现，十二个零件里哪几样会是另一种做法，哪几样躲不掉。

1. 躲不掉的：管"包在路上会怎样"的那几样。留底稿等确认、量往返时间定超时、超时翻倍、从确认里判丢、拥塞窗口、对方报的窗口。对应 C1·发包带上指纹 到 C5·路上容量没人报 这五条。换实现、换协议、换到内核外面，它们都在，数字也相近。
2. 跟着放法变的：两个对象、三个入口、锁和待办队列、握手时的排队。对应 C7·进程不一定在场。连接记录和程序在一起，这几样就没有；分开，就都有。
3. 跟着协议变的：凭什么认连接。跟着机器变的：表的结构、内存的上限怎么定、定时器怎么挂、网卡一侧的合并和拆分。

有两处这一篇没有做到。一是 lwIP 和 lxin/quic 没有跑，它们那两列是读源码得到的。二是每一种放法只比了一两份实现，"放在一起就不要锁"这个结论是从四份实现里看出来的，不是证明出来的；别的实现（比如把协议栈放在用户态、又用多个线程的）可能是另一种样子；这一篇只在 §5.3.2 读了 tokio-quiche 的一段：它用多个任务，靠一条连接只归一个任务来免掉锁，同时每条连接多了一个队列。

## §8 约束回扣

先说结论：八条硬条件里，C1·发包带上指纹 到 C5·路上容量没人报 这五条在四份实现里原样成立，对付它们的零件也都在。变了的是另外三条。C7·进程不一定在场 变得最大：Linux 的 TCP 和 lxin/quic 满足它，lwIP 的回调接口里没有这件事，quiche 没有去满足它。C6·两端只能靠包对齐状态 和 C8·一台机器上很多程序 还成立，但 QUIC 换了一种办法来满足：凭连接 ID 和令牌，不凭地址和端口。

### §8.1 按硬条件看：八条在四份实现里各是什么样

每格先写结论（成立、变弱、不成立、换了办法），再写一句依据，括号里是出处。

| 硬条件 | Linux 的 TCP（第五篇） | lwIP（§4） | quiche（§5） | lxin/quic（§6） |
|---|---|---|---|---|
| C1·发包带上指纹 | 成立：序号、确认、重发队列 | 成立：同样是序号和确认，底稿在 `unacked` 队列 | 成立：指纹是包号，底稿是流的发送缓冲（§5.7） | 成立：指纹是包号，底稿是帧（§6.2） |
| C2·到的次序不保证 | 成立：乱序队列 | 成立：`ooseq` 队列 | 成立：按流里的偏移排（§7.2 引的规范） | 没有读收的一侧，不下结论 |
| C3·延迟不可预知 | 成立：量往返时间，超时翻倍 | 成立：同一个算法，精度粗到 500 毫秒一格（§4.8） | 成立：探测超时，同样是量出来的（§5.10） | 成立：同规范（§6.8） |
| C4·对方能收多少只有对方知道 | 成立：一个接收窗口 | 成立：窗口是编译时的常数 | 成立：分成流和连接两级（§5.8） | 成立：两级，另有 socket 的缓冲上限（§6.8） |
| C5·路上容量没人报 | 成立：拥塞窗口，算法可换 | 成立：拥塞窗口，算法不能换 | 成立：拥塞窗口，每条路径一份 | 成立：拥塞窗口，两种算法 |
| C6·两端只能靠包对齐状态 | 成立：三次握手对编号，凭四个数认连接 | 成立：同 TCP | 换了办法：凭连接 ID 认连接，凭令牌验地址，地址变了状态还对得上（§5.5、§5.9） | 换了办法：同规范（§6.4、§6.6） |
| C7·进程不一定在场 | 成立：记录在内核里，软中断和定时器推着走 | 回调接口里不成立：没有不在场的程序；用顺序接口时，换到协议栈线程那一边成立（§4.3） | 没有去满足：程序不跑，连接就不动；对方靠空闲超时发现（§5.3、§5.4） | 成立：和 TCP 同一套办法；close 时变弱，不留记录把数据发完（§6.3、§6.5） |
| C8·一台机器上很多程序 | 成立：全机一张哈希表，每条连接一把锁，全机的内存上限 | 变弱：设备上只有一个程序、几条连接，链表和固定的池子就够（§4.5、§4.6） | 换了办法：凭连接 ID 分连接，表在程序自己手里；一个进程里的连接由它自己的循环排先后 | 成立：全机的哈希表，凭连接 ID 分（§6.4） |

### §8.2 这张表说明的三件事

1. C1·发包带上指纹 到 C5·路上容量没人报 这五行，四列都写着"成立"。它们说的是网络，四份实现的包走的是同一种网络。§7.2 把对应的数并排列了。
2. C7·进程不一定在场 这一行四列各不相同，是全表变化最大的一行。§7.3 的第一种变化（锁、待办队列、两个对象、三个入口）都是从这一行来的。这一行也是这一篇唯一做了实验的地方之一：§5.4 量到了"没有去满足"的后果。
3. C6·两端只能靠包对齐状态 和 C8·一台机器上很多程序 这两行里，两份 QUIC 实现写的是"换了办法"，不是"不成立"。硬条件没有变，变的是满足它的手段；§5.6 量到了换办法以后多出来的能力：地址换了，连接接着用。

第五篇 §18 说过，C7·进程不一定在场 虽然只有一处改动是主要对着它的，却在八节里都出现。这一篇从另一个方向看到了同一件事：换实现的时候，别的硬条件对应的零件大多原样留着，只有这一条的回答一变，一串零件跟着有或者没有。

## §9 回到开头的问题

先说结论：第五篇末尾说五篇合起来大约答了九成，剩下两样：没有和别的做法比过；第五篇自己留下的空白。这一篇补的是第一样：拿三份别的实现把十二个零件逐个对了一遍，其中一份跑了两个实验。六篇合起来，大约答了九成五，这个数是估的。剩下的是：这一篇只读没跑的两份实现；前几篇和这一篇留下的没查清的地方；还有把六篇的东西收成一张完整的图，那是下一篇的事。

开头的问题原话是：

「站在小白的视角，我就像了解 tcp连接是怎么在内核实现的，用了什么架构思想，知道它的原理。当然必须由浅入深的理解，最好从一个实际的例子开始。」

### §9.1 这一篇给问题的四半各添了什么

| 问题里的哪一半 | 前五篇答到哪里 | 这一篇添了什么 |
|---|---|---|
| 从一个实际的例子开始 | 第一篇的 echo 实验；第五篇把它拆成 16 步 | 同一个 echo，换成 QUIC 再跑：断网时杀进程、中途换地址，TCP 和 QUIC 各一遍（§5.4、§5.6） |
| 在内核里是怎么实现的 | 第五篇：一个结构体、一两行判断、三个入口 | 知道了哪些是"在内核里"才有的：锁、待办队列、两个对象。不在内核里的两份实现没有它们；放回内核的那一份又有了（§7.3） |
| 用了什么架构思想 | 第三篇三条，第四篇六种改法，第五篇十九条做法 | 一个新的问法：状态放在谁那里。放法一定，一串零件跟着定（§9.2） |
| 知道它的原理 | 第二篇的八条硬条件，第五篇各指到源码的行上 | 八条分成了两类：五条跟着网络走，换实现不变；三条的满足办法可以换（§8） |

### §9.2 "用了什么架构思想"：这一篇可以带走的做法

每条后面是它在这一篇里的出处。换一个系统，这几条也用得上。

1. 先定状态放在谁那里。连接的状态放在使用者外面（内核里），使用者不在时它还能往前走，代价是要有锁、要有排队的地方、要有两层对象。放在使用者里面，这些都省了，代价是使用者一停它就停。四份实现正好两两各选了一边（§7.3）；量到的代价是 6.78 秒对 60 秒的空闲超时（§5.4）。
2. 库可以不拥有线程和定时器，只告诉调用方"下次什么时候来调我"。quiche 这样做，所以库里没有锁，能嵌进任何一种事件循环（§5.3）。代价同上一条。
3. 给对象起一个和位置无关的名字。TCP 用地址和端口当连接的名字，地址一换名字就没了；QUIC 另给一个连接 ID，地址只是路。量到的：换地址以后 3.0 毫秒接着用（§5.6）。
4. 把"发送的先后"和"数据的位置"分成两个编号。TCP 一个序号兼两职，重发的包和原来的包在确认里分不开；QUIC 的包号只管先后，数据的位置用流里的偏移（§7.2）。
5. 没有验证对方之前，不为它存状态，回给它的不超过它发来的三倍。QUIC 用令牌和三倍的上限做这件事，TCP 用的是 cookie，要解决的是同一件事（§5.9、§6.6）。
6. 新东西挂在旧东西已有的入口上。lxin/quic 的收包挂在 UDP 的收包钩子上，于是占用标记、待办队列、放锁时补做这一整套现成的做法原样拿来用（§6.3）。
7. 机器小的时候，资源在编译时定死，用光了按规则回收。lwIP 的连接记录来自固定大小的池子，池子空了先回收快结束的连接（§4.6）。

### §9.3 还剩什么

1. 只读没跑的两份。lwIP 的数来自源码里的常数和 2003 年的论文；lxin/quic 的"进程被杀时内核替它发关闭帧"是读代码推出来的。
2. 没有比到的做法。把协议栈放在用户态、又用多个线程或者每个 CPU 一份的实现，这一篇只在 §5.3.2 读了 tokio-quiche 收包和分包的那一段：它靠"一条连接只归一个任务"免掉了锁，同时每条连接多了一个队列。别的这类实现没有读。"连接记录和程序放在一起、只有一处在改，就不要锁"这个结论只对读过的这几份成立。
3. 没查清的，列在文末。

问题：六篇读下来，一条 TCP 连接从建立到关闭，能不能画成一张图、讲成一条线？这是下一篇的事。

## 没有查清的和没有测到的

各节正文里写了"没有查到""没有跑过""没有解码"的地方，收在这里。

### 没有查清的

| 节 | 没查清的是什么 | 手上有的线索 |
|---|---|---|
| §3.1 | lwIP 是哪一年开始的 | 只有维基百科上 2001 年的说法，没有找到一手出处 |
| §3.1 | 真实的产品把 lwIP 的默认值覆盖成了多少 | §4 的数都是 `opt.h` 里没被覆盖时的值 |
| §3.2 | Cloudflare 为什么不用别人已有的 QUIC 库 | 公开 quiche 的那篇文章没有写 |
| §3.3 | lxin/quic 什么时候进主线 | 前两部分 2026-11-30 进了 net-next；后三部分还没有提交 |
| §4.8 | lwIP 在局域网上实际的重发超时是几格 | 代码里没有设下限，按 500 毫秒一格记；没有跑 |
| §4.8 | lwIP 数据重发到放弃要多久 | 按源码里的数算出来约 2301 秒，没有实测 |
| §5.3.2 | 多线程的 QUIC 服务端用 `SO_REUSEPORT` 时，连接换了地址以后的包怎么送回原来的线程 | 内核按四元组的哈希选 socket，也可以挂 BPF 程序自己选；只读了内核这一段，没有跑，也没有查哪些服务端这样用 |
| §5.4 | 不杀进程的那个对照里，每次重发发出 2 个包，第二个是什么 | 没有解码包的内容 |
| §5.4 | 同一个对照，两遍的第一次重发间隔是 0.04 秒和 0.05 秒 | 没有读 quiche 里算探测超时的代码来解释 |
| §5.6 | TCP 换地址以后，重发的计数和超时的计数一直是 0，退避次数却涨到 6 | 读 7.0 源码得到的解释是：第一次发送就在 IP 层失败，之后再试的是零窗口询问用的定时器，不是重发定时器。没有用跟踪验证 |
| §5.6 | QUIC 迁移以后，服务端往旧地址发的那个 43 字节的包是什么 | 没有解码 |
| §5.2 | quiche 是不是一批包只回一个确认 | 读代码推出来的：程序读完一批包才调一次发送。没有抓包验证 |
| §5.5 | quiche 在只有端口变了的时候，保不保留原来的往返时间和拥塞窗口 | 规范允许保留；quiche 里没有搜到这个分支 |
| §5.8 | 对方窗口是 0、窗口更新帧又一直丢的时候，quiche 靠什么恢复 | 读代码得到的：窗口更新帧是要确认的帧，丢了会重发。没有跑 |
| §6.1 | lxin/quic 的哪几行属于已经提交的那 15 个补丁 | 只取到了补丁的标题，是按标题推的 |
| §6.3 | lxin/quic 的待办队列上限为什么直接取接收缓冲的大小 | 没有查到作者的说明 |
| §6.5 | lxin/quic 的 close 不等数据发完，是不是有意的取舍 | 说明信和仓库的说明都没有写 |
| §6.7 | 作者的两张吞吐表（说明信里的和仓库说明里的）量的是同一批对照，数却不同 | 仓库说明没写测量日期、机器、重复几次 |
| §6.9 | lxin/quic 收的一侧怎么把流数据按偏移排好 | 没有读 |

### 没有测到的

1. lwIP 没有跑。跑它要么用开发板，要么让一个程序自己收发 TCP 包；后一种这个系列的实验不做（§2.4）。
2. lxin/quic 没有跑。"进程被杀时内核替它发关闭帧""close 时没发完的数据会丢"都是读代码得到的。
3. 没有量性能。两个实验只看了连接还在不在、谁发了什么包。吞吐、CPU、内存的数都是引用别人公开的测量，条件各不相同，不能互相比。
4. QUIC 没有测到的行为：有丢包时一条流丢了包别的流受不受影响；服务端用 Retry 验地址；客户端不通知库、直接从新地址发包（中间设备换了地址映射的情形）。实验程序整个连接只用了一条流，服务端没有开 Retry。
5. TCP 换地址以后另建的那条新连接，没有做成一次收发：第一篇的 `echo_server` 一次只处理一条连接，它还停在旧连接上。握手是成功的，服务端有两条连接记录。
6. 别的用户态 TCP 实现没有读。每个 CPU 一份协议栈、轮询网卡的那一类，和用多个线程的那一类，都不在这一篇里。

## 备查

这一篇用到的源码、规范、存档、实验脚本和日志都在这份草稿旁边的 `src/` 目录里。正文里的数对不上的时候，以日志和原文件为准。

### 目录里有什么

| 目录或文件 | 里面是什么 |
|---|---|
| `src/sources/` | 正文引用到的源码和规范文件，原样取自各自的仓库，下面分 `lwip/`、`quiche/`、`kquic/`、`rfc/`、`linux/` 五个目录，各带原仓库的许可证文件 |
| `src/pages/` | 引用过的网页和论文的纯文本存档，每个文件开头是网址和抓取日期 |
| `src/notes/` | 三份调研笔记：`A-lwip.md`、`B-quic-quiche.md`、`C-kernel-quic.md` |
| `src/exp/qecho/` | QUIC 实验用的两个程序和编译办法 |
| `src/exp/Q1-kill/`、`src/exp/Q2-migrate/` | 两个实验：`run.sh`、`logs/`、结果记录 `RESULT.md` |
| `src/06-check-excerpts.py` | 把正文里的源码和规范摘录同原文件逐行比对（§2.2） |
| `src/06-check-quotes.py` | 把正文里引的话同存档逐句比对（§2.2） |
| `src/figs/` | 画每张图的脚本，运行后写出 `pics/` 里同名的图 |

### 四份源码的版本

| 对象 | 仓库 | 完整的提交号 | 日期 |
|---|---|---|---|
| lwIP | `github.com/lwip-tcpip/lwip` | `af676ca4fc19cdd4f2950a0ec3c8c2828ee7ef75` | 2026-12-04 |
| quiche | `github.com/cloudflare/quiche` | `499e8a28828880b43b9c1b4d4a8f9a85c5a98e39` | 作者日期 2026-11-17，进主分支 2026-11-27 |
| lxin/quic | `github.com/lxin/quic` | `34785c9038102ad31773e2fbfe34bfcf4b232781` | 2026-12-07 |
| Linux | kernel.org 的 `linux-7.0.tar.xz` | 和第五篇是同一份，校验值见第五篇 §2.1 | 2026-04-12 发布 |

三份规范是 rfc-editor.org 上 RFC 9000、9001、9002 的纯文本版。

### 存档的网页和论文

都是 2026-12-08 抓取的。

| 存档 | 来源 |
|---|---|
| `A-01-dunkels-mobisys2003.txt` | Adam Dunkels 2003 年的论文，USENIX MobiSys |
| `A-02-lwip-readme-web.txt` | lwIP 仓库的 README |
| `A-03-wikipedia-lwip.txt` | 维基百科的 lwIP 词条 |
| `A-04-ti-spma025.txt` | 德州仪器的应用手册 SPMA025 |
| `A-05-espressif-lwip.txt` | 乐鑫 ESP-IDF 文档里讲 lwIP 的一页 |
| `B-01-cloudflare-slice-of-quic.txt` | Cloudflare 博客：公开 quiche 的那一篇 |
| `B-02-google-quic-paper-abstract.txt`、`B-05-google-quic-paper-pdf.txt` | Google 2017 年 QUIC 论文的摘要页和全文 |
| `B-03-android-doh3.txt` | Google 安全博客：Android 的 DNS over HTTP/3 |
| `B-04-cloudflare-http3.txt` | Cloudflare 博客：HTTP/3 的过去、现在和将来 |
| `B-06-cloudflare-udp-gso.txt` | Cloudflare 博客：给 QUIC 加快 UDP 发包 |
| `C-01-lwn-quic-for-the-kernel.txt`、`C-05` 到 `C-08` | LWN 上关于内核 QUIC 的报道和补丁页 |
| `C-09-hwbusters-7-5.txt` | 一篇二手的新闻，正文没有把它当依据 |
| `C-04`、`C-11`、`C-12`、`C-14` 到 `C-17` | netdev 邮件列表存档（lists.openwall.net）：各版补丁的说明信、第 19 版的回复和收下的通知 |

### 两个实验跑了几遍

| 节 | 目录 | 步骤 | 遍数 |
|---|---|---|---|
| §5.4 | `Q1-kill` | `tcp-kill`、`quic-kill`、`quic-nokill`、`quic-stop` | 整套 2 遍；汇总在 `logs/summary.txt`、`logs/summary.run2.txt` |
| §5.6 | `Q2-migrate` | `tcp-readdr`、`quic-migrate` | 整套 2 遍；汇总同上 |

实验机是一台虚拟机：arm64，4 核，Ubuntu 26.04，内核 7.0.0-38-generic。`src/exp/qecho/BUILD.md` 里有装了哪些包、怎么取源码、怎么编。

### 要重跑的话

1. 准备一台能随时重装的 Linux 虚拟机，装第一篇的 `echo_server`、`echo_client`，照 `src/exp/qecho/BUILD.md` 编出 `qecho_server`、`qecho_client`。
2. 以 root 运行 `src/exp/Q1-kill/run.sh`、`src/exp/Q2-migrate/run.sh`，日志写到各自的 `logs/`。脚本每个步骤都会重搭三个网络命名空间。
3. 两个脚本都只用普通的 TCP 和 UDP socket，加 `ip`、`sysctl`、`tcpdump`、`strace`，没有自己拼包。
4. 核对摘录：把四份源码按上表的提交号取到一个目录下，分别叫 `lwip`、`quiche`、`kquic`、`linux`，三份 RFC 放进 `rfc`，再在 `src/` 下运行 `python3 06-check-excerpts.py <那个目录> ../06-comparison.md`。

## 修订记录

| 日期 | 改了什么 | 起因 |
|---|---|---|
| 2026-12-08 | 第一稿：三个对象（lwIP、QUIC 加 quiche、lxin/quic）各一节，四份实现的总表，QUIC 的两个实验 | 第五篇末尾留的问题：换一个实现，十二个零件里哪几样会换、哪几样躲不掉 |
| 2026-12-09 | 加 §5.3.1：分五步讲 quiche 里为什么不需要每条连接的锁和待办队列（两处同时改才要锁；包先停在内核的 UDP socket 接收队列里；程序的一个循环按顺序处理），附两边对照表、另外两种说法为什么不对、一个单线程 Redis 的类比 | 读稿时说这一块没看明白 |
| 2026-12-09 | 加 §5.3.2：两个线程同时处理同一条连接的包会怎样（内核的 UDP 只按谁先来取分数据报，不看 QUIC 连接；库的 `&mut self` 要求程序自己加锁或者一条连接只归一个线程；tokio-quiche 的做法是每条连接一个任务加一个 2048 个包的队列；`SO_REUSEPORT` 按四元组分，连接换地址以后不成立）。原来接在 §5.3.1 后面的几段加了小标题 §5.3.3 | 换了问法再问，答的是"内核的 UDP socket 会把包按顺序分给两个线程" |
| 2026-12-09 | §7.4 和 §9.3 里"用户态又用多个线程的实现没有读"改成"只在 §5.3.2 读了 tokio-quiche 的一段" | 加了 §5.3.2 以后，这两处的说法和正文对不上 |
