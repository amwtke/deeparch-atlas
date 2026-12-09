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
