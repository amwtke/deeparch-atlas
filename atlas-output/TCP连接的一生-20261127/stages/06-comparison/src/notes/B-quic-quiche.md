# B QUIC：规范加 quiche：调研记录

读的东西：RFC 9000、9001、9002（`rfc/` 下三份纯文本）；Cloudflare 的 quiche，提交 499e8a28（`quiche/`）；Linux 一侧用第五篇 `05-deep.md` 和 `linux/` 里的 7.0 源码。没有编译、没有运行任何代码，下面的"怎么做"都是读出来的，哪些要实验验证放在"待核"里。

范围说明：RFC 9001（QUIC 里的 TLS）只读了和握手排队有关的部分。quiche 的 `recovery/gcongestion/`（BBR2）只核对了它用的丢包常量，没有读拥塞算法；拥塞部分写的是默认的 `cubic` 和 `reno` 那条路（`recovery/congestion/`）。路径简写：`lib.rs` 指 `quiche/quiche/src/lib.rs`，`recovery/mod.rs` 指 `quiche/quiche/src/recovery/mod.rs`，`examples/` 指 `quiche/quiche/examples/`，`apps/` 指 `quiche/apps/`，其余同理。

## 一句话

QUIC 是跑在 UDP 上的另一个传输协议；quiche 是 Cloudflare 用 Rust 写的 QUIC 库。它把一条连接做成应用进程内存里的一个结构体（`Connection`），库自己不开 socket、不收发包、不设定时器，由应用的循环调 `recv`、`send`、`on_timeout` 推着走。和 Linux 的 TCP 最大的三处不同是：第一，连接记录在进程里，没有"程序走了内核替它发完"这回事；第二，包凭连接 ID 找连接，不凭四个数，客户端换了地址连接还能接着用；第三，包号不重复使用，丢了重发的是包里的帧，不是原来那个包，一条连接里有很多条流，每条流有自己的窗口，连接另有总窗口，一条流上丢包不挡别的流。握手和加密合在一起做（握手消息装在 CRYPTO 帧里），服务端靠 Retry 加地址验证令牌防假地址。

## 它是为什么做的

初衷（谁、什么时候、什么麻烦）。QUIC 最早是 Google 做的，2013 年作为实验上线，2017 年在 SIGCOMM 发表论文（`B-05-google-quic-paper-pdf.txt` 第 63 行附近，"We launched an early version of QUIC as an experiment in 2013"，双栏排版，行号只是大概位置）。论文摘要原话：

> We present our experience with QUIC, an encrypted, multiplexed, and low-latency transport protocol designed from the ground up to improve transport performance for HTTPS traffic and to enable rapid deployment and continued evolution of transport mechanisms.
来源：存档 `B-02-google-quic-paper-abstract.txt`

论文第 1 节（`B-05-google-quic-paper-pdf.txt` 第 118 到 130 行，左右两栏的字交错在同一行）列出不直接用 TCP 加 TLS 的原因，原文叫"TLS/TCP 生态的限制"：协议僵化（防火墙和 NAT 对不认识的传输协议一律不放行）、实现僵化（TCP 在操作系统内核里，改了要等操作系统升级）、握手延迟、队头阻塞。论文说 QUIC 把传输头加密、把传输功能放在 UDP 之上，避免依赖厂商和网络运营商，把传输协议部署的控制权交给直接受益的应用（意译，同一段）。后来 IETF 标准化出 RFC 9000，它概述里的头几句：

rfc/rfc9000.txt:259-264
```
   QUIC is a secure general-purpose transport protocol.  This document
   defines version 1 of QUIC, which conforms to the version-independent
   properties of QUIC defined in [QUIC-INVARIANTS].

   QUIC is a connection-oriented protocol that creates a stateful
   interaction between a client and server.
```

quiche 的初衷。Cloudflare 2019 年 1 月的博客（作者 Alessandro Ghedini）：

> Quiche will allow us to keep on top of changes to the QUIC protocol as the standardization process progresses and experiment with new features more easily.
来源：存档 `B-01-cloudflare-slice-of-quic.txt`

同一篇讲设计原则和库、应用的分工：

> The main design principle that guided quiche’s initial development was exposing most of the QUIC complexity to applications through a minimal and intuitive API, but without making too many assumptions about the application itself
来源：存档 `B-01-cloudflare-slice-of-quic.txt`

> The application also needs to handle timers, with quiche telling it when to wake-up
来源：存档 `B-01-cloudflare-slice-of-quic.txt`

为什么不直接用已有的 QUIC 实现，这篇博客里没有写；只写了它之前把整个 HTTPS 栈迁到了 BoringSSL，所以 QUIC 里的 TLS 也用 BoringSSL（第 1696 到 1700 行）。"为什么不用别的 QUIC 库"没有查到。

擅长。一条连接上并行很多个请求（HTTP/3），不想被队头阻塞；移动网络上换网络；传输协议想自己控制升级节奏。Cloudflare 2019 年 10 月的博客：

> QUIC streams share the same QUIC connection, so no additional handshakes and slow starts are required to create new ones, but QUIC streams are delivered independently such that in most cases packet loss affecting one stream doesn't affect others.
来源：存档 `B-04-cloudflare-http3.txt`

Android 做 DNS-over-HTTP/3 的理由：

> HTTP/3 uses QUIC, a transport that efficiently multiplexes multiple streams over UDP using a single TLS session with session resumption. All of these features are crucial to efficient operation on mobile devices.
来源：存档 `B-03-android-doh3.txt`

不擅长。Google 论文第 6.7、6.8 节（`B-05-google-quic-paper-pdf.txt` 第 651 到 668 行、第 700 到 712 行，双栏）：服务端 CPU 开销一开始比 TLS/TCP 高约 3.5 倍，优化以后约 2 倍，作者认为 QUIC 仍会比 TLS/TCP 费 CPU；带宽很高（超过 100 Mbps）或往返时间很短（几毫秒）的网络上，QUIC 可能比 TCP 更差，作者认为原因在客户端 CPU 或调度。Cloudflare 2020 年 1 月的博客讲 UDP 一侧：

> UDP hasn't received quite as much attention as TCP, which puts QUIC at a disadvantage.
来源：存档 `B-06-cloudflare-udp-gso.txt`

quiche 自己的说明：库只提供处理包和连接状态的低层接口，I/O 和带定时器的事件循环由应用提供（`quiche/README.md:9-12`），README 里还说命令行程序不适合生产环境（`quiche/README.md:46-49`）。

谁在用。`quiche/README.md` 自己列的（仓库里的文字，不是第三方说法）：

quiche/README.md:23-31
```
### Cloudflare

quiche powers Cloudflare edge network's [HTTP/3 support][cloudflare-http3]. The
[cloudflare-quic.com](https://cloudflare-quic.com) website can be used for
testing and experimentation.

### Android

Android's DNS resolver uses quiche to [implement DNS over HTTP/3][android-http3].
```

curl 能接 quiche 提供 HTTP/3 的说法在同一个 README 的 33 到 35 行，指向 curl 仓库的 `docs/HTTP3.md`，这页没有抓。三条里两条有网页出处：Cloudflare 边缘网络的 HTTP/3 由 quiche 提供，

> Cloudflare's QUIC and HTTP/3 support is powered by quiche, our own open-source implementation written in Rust.
来源：存档 `B-04-cloudflare-http3.txt`

Android 的 DNS 解析器用 quiche，Google 安全博客 2022 年 7 月写的选它的理由：

> Cloudflare maintains an HTTP/3 library called quiche, which fits our use case well, as it has a memory-safe implementation, few dependencies, and a small code size.
来源：存档 `B-03-android-doh3.txt`

Cloudflare 的博客还说它自己的 NGINX 分支接了 quiche（`B-01-cloudflare-slice-of-quic.txt` 第 1692 行）。

## 整体的样子

先用十句话说清结构。

1. quiche 是一个库，不开 socket、不起线程、不设系统定时器；应用自己开 UDP socket 和事件循环（`quiche/README.md:9-12`）。在 `quiche/quiche/src/` 下搜 `thread::`、`Mutex`、`RwLock`，只在测试代码里搜到一处 `std::thread::sleep`（`recovery/mod.rs:3302`）。
2. 一条 QUIC 连接是一个结构体 `Connection`（`lib.rs:1381`），在应用进程的内存里。里面有连接 ID 表（`ids`）、路径表（`paths`）、流表（`streams`）、连接级接收窗口（`flow_control`）、TLS 握手状态（`handshake`）。
3. 应用从 UDP socket 读到一个数据报，自己判断它属于哪条 `Connection`，把字节和 `RecvInfo { from, to }` 交给 `Connection::recv`（`lib.rs:2916`）。
4. 应用要发包时调 `Connection::send`（`lib.rs:3916`）或 `send_on_path`（`lib.rs:4003`）：库往应用给的缓冲区里写一个 UDP 数据报的内容，返回长度和 `SendInfo`（含目的地址），应用自己 `sendto`；没有东西要发时返回 `Error::Done`。
5. 应用读写数据只能通过流：`stream_send`（`lib.rs:6078`）写，`stream_recv`（`lib.rs:5830`）读；没有连接级的字节流。
6. 时间由应用的循环推进：`timeout()`（`lib.rs:7218`）告诉应用多久以后要调 `on_timeout()`（`lib.rs:7233`）。
7. 推着连接往前走的只有应用的循环；`recv`、`send`、`on_timeout` 都是 `&mut self` 的方法。
8. 创建连接：客户端 `connect`（`lib.rs:1769`），服务端 `accept`（`lib.rs:1690`）；服务端是应用看过第一个 Initial 包、做完版本和令牌检查以后才调 `accept`。
9. 示例和命令行程序都是单线程的 `mio` 事件循环；仓库里另有 `tokio-quiche`（异步封装）和 `datagram-socket`（`sendmmsg`、`recvmmsg`），这次只读了它们里和批量收发有关的几处。
10. TLS 握手用 BoringSSL，握手消息装在 CRYPTO 帧里由库自己收发（`lib.rs:8746-8752` 收 CRYPTO 帧，`lib.rs:8230` 调 `do_handshake`；博客说明在 `B-01-cloudflare-slice-of-quic.txt` 第 1696 到 1702 行）。

主要的结构体和字段：

| 结构体（字段） | 位置 | 白话说它是什么 |
|---|---|---|
| `Connection` | `lib.rs:1381` | 一条连接的全部状态；没有 fd，没有内核里的对应物 |
| `Connection.ids`（`ConnectionIdentifiers`） | `lib.rs:1389`；`cid.rs:223` | 两张连接 ID 表：本端发给对方用的（`scids`）和对方发给本端用的（`dcids`），各带序号和重置令牌 |
| `Connection.paths`（`PathMap`） | `lib.rs:1431`；`path.rs:646` | 这条连接已知的路径，键是（本端地址，对方地址），值是 `Path` |
| `Path`（含 `recovery`） | `path.rs:153`、`path.rs:173` | 一条路径的状态：两端地址、是否验证过、三倍上限的余额（`max_send_bytes`，`path.rs:235`）、这条路径自己的往返时间估计和拥塞窗口（`recovery`） |
| `Connection.pkt_num_spaces`（`PktNumSpace`） | `lib.rs:1395`；`packet.rs:864` | 三个加密级别各一份：收到过哪些包号（要回确认的范围）、有没有要回确认的包 |
| `Recovery` / `LegacyRecovery` | `recovery/mod.rs:180`；`recovery/congestion/recovery.rs:356` | 丢包检测、重发定时器、拥塞窗口；`sent_packets`（`recovery/congestion/recovery.rs:85`）是已发未确认的包记录 |
| `Sent` | `recovery/mod.rs:443` | 一个已发出的包的记录：包号、发送时间、大小、里面的帧（`frames`） |
| `Connection.streams`（`StreamMap`）、`Stream` | `lib.rs:1510`；`stream/mod.rs:145`、`stream/mod.rs:907` | 流表；每条流有自己的收发缓冲区 |
| `RecvBuf`、`SendBuf` | `stream/recv_buf.rs:50`；`stream/send_buf.rs:179` | 接收一侧按偏移存数据，发送一侧存没发的和已发没确认的数据 |
| `Connection.flow_control`（`FlowControl`） | `lib.rs:1467`；`flowcontrol.rs:39` | 连接级接收窗口：已消费字节、当前上限、窗口大小、窗口上限 |
| `Connection.handshake`（`tls::Handshake`） | `lib.rs:1419`；`tls/mod.rs:554`（`do_handshake`） | TLS 握手状态 |
| 示例服务端的 `ClientMap` | `examples/server.rs:50` | 示例服务端里存连接的表，键是连接 ID |
| 命令行服务端的 `ClientIdMap`、`ClientMap` | `apps/src/common.rs:103-104` | 两张表：连接 ID 到连接编号，连接编号到连接 |

`Connection` 的字段见上表（`lib.rs:1381` 起）。

### 示例程序和命令行程序的主循环在哪几行

后面做实验的人要找的位置。四个程序形状相同：`poll` 等事件（超时设成 `timeout()`），超时就 `on_timeout()`，否则读 UDP 包交给 `recv`，读写流，最后一个 `send` 循环把要发的包取完。

| 程序 | 文件 | 主循环 | 等事件 | 超时 `on_timeout()` | 读包 `recv_from`、`recv` | 取包 `send`、`send_to` |
|---|---|---|---|---|---|---|
| 示例客户端 | `examples/client.rs` | 139-274 | 140（`conn.timeout()`） | 151 | 155、178 | 241-264（`conn.send` 在 242） |
| 示例服务端 | `examples/server.rs` | 117-387 | 121 取所有连接里最短的 `timeout()`，123 等事件 | 134 | 139、295 | 343-366（`client.conn.send` 在 344） |
| 命令行客户端 | `apps/src/client.rs`（函数 `connect`，47 行起） | 257-584 | 259 | 268 | 284、320 | 495-547（`send_on_path` 在 508，按路径发） |
| 命令行服务端 | `apps/src/bin/quiche-server.rs` | 181-644 | 188、191 | 210 | 215、428 | 553-612（`send` 在 564，`send_to` 在 596） |

补充：命令行客户端的入口 `apps/src/bin/quiche-client.rs` 只有 50 行，调 `apps/src/client.rs` 里的 `connect`。建连接的位置：示例客户端 `examples/client.rs:112`，示例服务端 `examples/server.rs:264`，命令行客户端 `apps/src/client.rs:189`，命令行服务端 `apps/src/bin/quiche-server.rs:362`。

示例客户端的循环，等事件、超时、读包：

quiche/quiche/examples/client.rs:139-152
```
    loop {
        poll.poll(&mut events, conn.timeout()).unwrap();

        // Read incoming UDP packets from the socket and feed them to quiche,
        // until there are no more packets to read.
        'read: loop {
            // If the event loop reported no events, it means that the timeout
            // has expired, so handle it without attempting to read packets. We
            // will then proceed with the send loop.
            if events.is_empty() {
                debug!("timed out");

                conn.on_timeout();
                break 'read;
```

同一个循环的 241 到 264 行把库要发的包取完。

### quiche/apps 的命令行参数里和连接迁移（换地址）有关的开关

在 `apps/src/args.rs` 里搜 `migration`：有两个和迁移直接有关的参数，另有两个相关参数。

| 参数 | 谁用 | 行 | 作用 |
|---|---|---|---|
| `--enable-active-migration` | 客户端和服务端 | 帮助文字 `args.rs:290`（客户端）、`args.rs:470`（服务端）；字段 `args.rs:53`；解析 `args.rs:157` | 打开"主动迁移"。代码是 `config.set_disable_active_migration(!conn_args.enable_active_migration)`：客户端 `apps/src/client.rs:124`，服务端 `apps/src/bin/quiche-server.rs:122`。不给这个参数，就在传输参数里声明 `disable_active_migration`（`transport_params.rs:523-525` 编码它） |
| `--perform-migration` | 只有客户端 | 帮助文字 `args.rs:291`；字段 `args.rs:320`；解析 `args.rs:395` | 客户端另开第二个 UDP socket，绑定到同一个 IP、另一个源端口（`apps/src/client.rs:87-97`），握手完成并拿到对方的连接 ID 以后在第二个 socket 上探测新路径，探测通过后迁移 |
| `--source-port PORT` | 客户端 | 帮助文字 `args.rs:299`；解析 `args.rs:392` | 指定客户端 socket 的源端口，默认 0（系统分配）。第二个 socket 用同一个 `bind_addr`（`apps/src/client.rs:88`），给了非零端口时第二次绑定会不会冲突没有验证，见"待核" |
| `--max-active-cids NUM` | 客户端和服务端 | 默认 2，`args.rs:289`、`args.rs:469` | 迁移要用新连接 ID，两端都得有空余的 |

命令行客户端的迁移流程（`apps/src/client.rs`）：

- 第 87 到 97 行：开第二个 socket，用 `mio::Token(1)` 登记。
- 第 474 到 482 行：库提供的连接 ID 有剩余就不断补发（`conn.new_scid(...)`）。
- 第 484 到 493 行：条件齐了就探测新路径，条件是 `args.perform_migration && !new_path_probed && scid_sent && conn.available_dcids() > 0`，调 `conn.probe_path(additional_local_addr, peer_addr)`。
- 第 429 到 437 行：收到路径验证通过的事件 `PathEvent::Validated` 就调 `conn.migrate(local_addr, peer_addr)`。
- 第 495 到 547 行：对每个 socket、每个路径各调 `send_on_path`。

命令行服务端对新路径的处理在 `handle_path_events`（`apps/src/bin/quiche-server.rs:703-785`）：收到 `PathEvent::New` 就直接 `probe_path`（714-718 行），`PeerMigrated`（758-766 行）只打日志。

做实验的人要注意三点：

1. 这个迁移只是同一个 IP 上换源端口：两个 socket 都绑 `0.0.0.0` 或 `[::]`（`apps/src/client.rs:75-78`），换 IP 的情形它没有覆盖。
2. 库里没有搜到在收包时因为本端声明了 `disable_active_migration` 就拒绝新地址的代码：在 `quiche/quiche/src/` 里搜这个词，只出现在配置（`lib.rs:1128`）、传输参数编解码（`transport_params.rs:181`、`340`、`523`、`587`）和 C 接口（`ffi.rs:340`、`1405`、`1465`）。所以不给 `--enable-active-migration` 时迁移会不会被拒，要靠实验确认（RFC 9000 第 9 节要求对端遵守这个参数，`rfc/rfc9000.txt:2653-2660`）。
3. 示例程序里没有任何迁移相关的代码，只有 `apps/` 有。

## 十二个零件逐个对

总表。"放在哪"两层都写：规范的哪一节，quiche 的哪个结构体或函数。

| 编号和零件 | 有没有 | 放在哪 | 怎么做的 | 和 Linux 比 | 硬条件 |
|---|---|---|---|---|---|
| 01 两个对象 | 没有这两个对象，只有一个 `Connection` | 规范：RFC 9000 第 10.1 节（`rfc/rfc9000.txt:3098`）；quiche：`lib.rs:1381`、`close`（`lib.rs:7715`） | 连接是进程里的结构体；`close` 只记下错误码，要等应用接着调 `send` 才发出 CONNECTION_CLOSE；应用进程没了就没有东西再发 | 没有这样东西（没有 fd 通到 socket 再通到连接记录的两层，也没有内核替走了的程序发完数据） | C7·进程不一定在场：不再由内核兜底，换成对方靠空闲超时发现 |
| 02 包找连接记录 | 有，换了凭据 | 规范：RFC 9000 第 5.1、5.2 节（`rfc/rfc9000.txt:1274`、`1452`）；quiche：应用里的 `HashMap`（`examples/server.rs:50`），库里是 `ConnectionIdentifiers::find_scid_seq`（`cid.rs:678`）和 `PathMap::path_id_from_addrs`（`path.rs:784`） | 凭包头里的目的连接 ID 找连接；找哪一条连接是应用的事，库只管连接里面连接 ID 对应哪条路径；一条连接有多个连接 ID | 不一样（Linux 凭四个数算格子，全机一张表，读时不加锁） | C8·一台机器上很多程序：分辨靠连接 ID 不靠地址端口；C6·两端只能靠包对齐状态：地址变了状态还在 |
| 03 包的容器 | 没有包对象 | 规范：RFC 9002 第 4.2 节（`rfc/rfc9002.txt:210`）；quiche：`send`（`lib.rs:3916`）、`Sent`（`recovery/mod.rs:443`）、`SendBuf`（`stream/send_buf.rs:179`） | 发出去的数据报只存在于应用给的缓冲区里；留底稿的是 `SendBuf` 里的数据，包记录里只存帧头（流号、偏移、长度） | 不一样（Linux 发的是底稿的副本，两份共用数据） | C1·发包带上指纹：包号不重复，重发时数据放进新包 |
| 04 三个入口 | 有三个，都在应用的同一个循环里 | quiche：`recv`（`lib.rs:2916`）、`send`（`lib.rs:3916`）、`on_timeout`（`lib.rs:7233`），加应用对流的调用 | 没有软中断；包什么时候交给连接、定时器什么时候处理，由应用的循环决定；库不限制一次处理多少个包 | 不一样（Linux 软中断一次最多 300 个包或 2 毫秒） | C7·进程不一定在场：入口全靠进程 |
| 05 一把锁和待办队列 | 没有锁，没有待办队列 | quiche：`Connection` 的方法都是 `&mut self`；`undecryptable_pkts`（`lib.rs:1541`，上限 `MAX_UNDECRYPTABLE_PACKETS = 10`，`lib.rs:485`） | 同一时刻只有应用的一个调用在改连接；没有"程序占着时包先排队"这件事；唯一接近的是密钥还没到时先存着的最多 10 个包 | 没有这样东西 | C8·一台机器上很多程序：并发由应用自己的结构规定 |
| 06 握手时排队的两个地方 | 没有这两个队列 | 规范：RFC 9000 第 8.1 节（`rfc/rfc9000.txt:2200`）、第 17.2.5 节（`rfc/rfc9000.txt:5345`）；quiche：`accept`（`lib.rs:1690`）、`retry`（`lib.rs:1942`）、`Path.max_send_bytes`（`path.rs:235`）、`lib.rs:4073-4075` | 握手没完成的连接就是一个完整的 `Connection`；服务端用 Retry 加令牌让客户端先证明地址，再建连接；没验证地址之前最多发收到字节数的 3 倍；`accept` 是函数，没有等 accept 的队列 | 不一样（Linux 有半连接队列、全连接队列、cookie） | C6·两端只能靠包对齐状态；C8 |
| 07 重发的两条路 | 有，换了形状 | 规范：RFC 9002 第 6 节（`rfc/rfc9002.txt:500`）；quiche：`detect_lost_packets`（`recovery/congestion/recovery.rs:223`）、`on_loss_detection_timeout`（`recovery/congestion/recovery.rs:755`） | 包号只增不重复；包号差 3 或时间超过 9/8 倍往返时间就判丢；丢了就把帧重新排队、放进新包；一直没有确认时用探测超时（PTO）发最多 2 个探测包，不判丢、不降窗口 | 两条路一样；重发的是帧不是包、PTO 不降窗口不一样 | C1·发包带上指纹；C3·延迟不可预知 |
| 08 拥塞窗口 | 有 | 规范：RFC 9002 第 7 节（`rfc/rfc9002.txt:869`）；quiche：`recovery/congestion/reno.rs`、`cubic.rs` | 发之前看窗口余额；确认时调窗口；默认 CUBIC；起步 10 个包，丢包后 CUBIC 乘 0.7、Reno 乘 0.5，最小 2 个包；每条路径各一份 | 一样（Linux 起步也是 10，CUBIC 也是 717/1024） | C5·路上容量没人报：没变 |
| 09 两个缓冲区 | 有，分成流和连接两层 | 规范：RFC 9000 第 4 节（`rfc/rfc9000.txt:1013`）；quiche：`FlowControl`（`flowcontrol.rs:39`）、`RecvBuf`、`SendBuf`、`update_tx_cap`（`lib.rs:9174`） | 每条流有自己的窗口，连接另有总窗口；写入容量取拥塞窗口余额和对方连接窗口余额的较小者；写不下返回 `Done`，不睡眠；没有搜到全机总内存上限 | 不一样（Linux 发送缓冲区有上限，write 睡下；全机 TCP 内存另有上限） | C4·对方能收多少只有对方知道：没变，分了两层 |
| 10 连接身上的定时器 | 有，少了几个 | quiche：`timeout_instant`（`lib.rs:7184` 起）；`set_loss_detection_timer`（`recovery/congestion/recovery.rs:501`） | 每条路径一个丢包检测定时器（时间判丢和 PTO 共用）、一个空闲定时器、一个密钥更新定时器、关闭时的收尾定时器；没有零窗口询问、延迟确认、保活这三个 | 不一样（Linux 有五个） | C3·延迟不可预知：变成靠 PTO；C4：靠窗口更新帧可靠重发 |
| 11 小包合并和延迟确认 | 没有 Nagle；有确认，没有延迟确认定时器 | 规范：RFC 9000 第 13.2 节（`rfc/rfc9000.txt:4075`）、`max_ack_delay`（`rfc/rfc9000.txt:5748`）；quiche：`lib.rs:4643-4645` | 数据写进流以后下一次 `send` 就发，不攒；收到要确认的包以后，下一次 `send` 把确认带上，库没有计数和定时器，快慢取决于应用的循环；规范要求至少每收到两个要确认的包回一次，`max_ack_delay` 默认 25 毫秒 | 不一样 | C5·路上容量没人报：靠拥塞窗口，不靠 Nagle |
| 12 网卡一侧的合并和拆分 | 库里没有；命令行服务端有可选的发送侧合并 | quiche：`apps/src/sendto.rs:33-39`、`64-66`；`apps/src/bin/quiche-server.rs:95-101`、`553-612`；`datagram-socket/src/mmsg.rs` | 库一次只给一个数据报；命令行服务端把多个数据报攒进一个大缓冲区，用 UDP_SEGMENT 一次交给内核；`sendmmsg` 和 GRO 只在 `datagram-socket`、`tokio-quiche` 里 | 不一样（Linux 的 TCP 在协议栈里原生攒大容器） | 不是八条硬条件，是机器 |

### 01 两个对象

结论：只有一个 `Connection`，在应用进程的内存里。第五篇 §5 的结论是 close 只收回 fd 和 socket，连接记录由内核留下来替走了的程序发完数据；这里没有内核这一层。`close`（`lib.rs:7715`）只设置 `local_error`，要等应用继续调 `send` 才发 CONNECTION_CLOSE；一个包都没成功处理过时（`recv_count == 0`，`lib.rs:7743`）立刻标记关闭，不发任何包。库自己写的说明：

进程没了对方怎么知道，见下面"做法明显不同的几样"一。

### 02 包找连接记录

结论：规范规定每端挑给对方用的连接 ID，一条连接可以有多个；quiche 库不负责"哪个包属于哪条连接"，应用用 `HashMap` 做；库内部只在连接选定以后按（本端地址，对方地址）找路径（`path.rs:784`）、按连接 ID 找本端连接 ID 的序号（`cid.rs:678`）。详见下面"做法明显不同的几样"二。

### 03 包的容器

结论：没有包对象。`send` 把一个 UDP 数据报的字节写进应用给的缓冲区（`lib.rs:3916`）；已发出的包的记录是 `Sent`（`recovery/mod.rs:443`），其中 `frames: SmallVec<[frame::Frame; 1]>`，STREAM 帧在记录里只是帧头：

quiche/quiche/src/frame.rs:106-111
```
    StreamHeader {
        stream_id: u64,
        offset: u64,
        length: usize,
        fin: bool,
    },
```

数据留在 `SendBuf`（`stream/send_buf.rs:179`）里，发的时候由 `emit` 复制进 `out`（`stream/send_buf.rs:368`），确认回来才丢（`ack_and_drop`，`stream/send_buf.rs:435`）；丢了重发时 `retransmit`（`stream/send_buf.rs:488`）把那段范围重新标成待发。应用写数据时 `stream_send` 把字节放进 `SendBuf`，默认的缓冲区工厂用 `Arc::from(buf)` 建一块新缓冲（`buffers.rs:80-82`，会复制一份）；另有 `stream_send_zc`（`lib.rs:6102`）可以不复制。这样设计的理由，RFC 9002 第 4.2 节：

rfc/rfc9002.txt:212-216
```
   TCP conflates transmission order at the sender with delivery order at
   the receiver, resulting in the retransmission ambiguity problem
   [RETRANSMISSION].  QUIC separates transmission order from delivery
   order: packet numbers indicate transmission order, and delivery order
   is determined by the stream offsets in STREAM frames.
```

Linux 一侧（第五篇 §7）：发送队列里留一个 sk_buff 当底稿，发出去的是 `skb_clone` 出来的第二个，两个共用同一块数据，每发一次不用再拷数据：

linux/net/ipv4/tcp_output.c:1534-1540
```

		tcp_skb_tsorted_save(oskb) {
			if (unlikely(skb_cloned(oskb)))
				skb = pskb_copy(oskb, gfp_mask);
			else
				skb = skb_clone(oskb, gfp_mask);
		} tcp_skb_tsorted_restore(oskb);
```

quiche 这边：写入时复制一次，发的时候再复制一次进数据报缓冲区，重发时再复制一次。这个拷贝次数是读代码得出的，没有量过。

### 04 三个入口

结论：入口是应用调用的三个函数：`recv`、`send`、`on_timeout`，加应用对流的读写调用，全部在应用的循环里依次进行。库不限制一次处理多少个包：示例里读循环一直读到 `WouldBlock` 才去发（`examples/client.rs:144-181`）。命令行服务端有应用自己的限速：`continue_write` 为真时下一轮 `poll` 的超时设为 0（`apps/src/bin/quiche-server.rs:185-189`），每条连接一次发出的字节不超过 `send_quantum()` 和 `max_send_burst` 的较小者（`apps/src/bin/quiche-server.rs:554-557`）。`timeout_instant` 取空闲定时器、各路径丢包检测定时器、密钥更新定时器里最早的一个：

quiche/quiche/src/lib.rs:7195-7208
```
            let path_timer = self
                .paths
                .iter()
                .filter_map(|(_, p)| p.recovery.loss_detection_timer())
                .min();

            let key_update_timer = self.crypto_ctx[packet::Epoch::Application]
                .key_update
                .as_ref()
                .map(|key_update| key_update.timer);

            let timers = [self.idle_timer, path_timer, key_update_timer];

            timers.iter().filter_map(|&x| x).min()
```

Linux 一侧（第五篇 §8）：能改连接记录的有三种，系统调用、收包的软中断、到点的定时器，软中断一次最多收 300 个包或 2 毫秒。quiche 里三种都是应用的一个线程里按顺序做的，没有"别的上下文打断程序"，也没有内核给的"一次最多多少个包"。

### 05 一把锁和待办队列

结论：没有锁，没有待办队列。靠 Rust 的 `&mut self` 保证同一时刻只有一处在改连接；是否多线程用由应用决定。`quiche/quiche/src/` 下搜 `Mutex`、`RwLock` 没有搜到（见"整体的样子"第 1 条）。接近"待办队列"的有两处：`undecryptable_pkts`（`lib.rs:1541`）存密钥还没到时收到的包，最多 10 个（`lib.rs:485`），密钥到了重新处理（`lib.rs:2998-3014`）；收到的 PATH_CHALLENGE 队列，默认最长 3（`lib.rs:475`）。Linux（第五篇 §9）的程序占着连接记录时包先排进待办队列，放锁时补做，队列有字节上限，超了就丢包；quiche 里没有"程序占着时包到了"的情形。

### 06 握手时排队的两个地方

结论：没有"握到一半的队列"和"握完了等 accept 的队列"；握到一半的连接就是一个完整的 `Connection`，所以服务端用 Retry 加令牌，让客户端先证明地址，再去建连接。详见下面"做法明显不同的几样"五。

### 07 重发的两条路

结论：两条路都有——按确认判丢、按计时判丢——但包号永不重复，丢了重发的是里面的帧；一直没有确认时有 PTO 探测，PTO 不判丢、不降窗口。详见下面"做法明显不同的几样"三，数的并排表在那里。

### 08 拥塞窗口

结论：基本一样，数的并排表在"躲不掉的几样"。

### 09 两个缓冲区

结论：窗口分两层，每条流一个，连接一个总的；窗口更新靠帧，丢了重发那个帧，没有零窗口询问定时器；一条流上丢包不挡别的流。详见下面"做法明显不同的几样"四。

### 10 连接身上的定时器

结论：quiche 有四种定时器，全部汇总进 `timeout()` 一个值交给应用；没有零窗口询问、延迟确认、保活这三个。依据：`timeout_instant`（见 04 的摘录）取空闲定时器（`lib.rs:1535`）、各路径丢包检测定时器（`set_loss_detection_timer`，`recovery/congestion/recovery.rs:501`，时间判丢和 PTO 共用一个）、密钥更新定时器三者的最早；关闭中的连接只看 `draining_timer`（`lib.rs:1538`）。保活要应用自己调 `send_ack_eliciting`（`lib.rs:6886`）。在 `lib.rs` 里搜 `persist`、`keepalive`、`keep_alive`、`nagle` 都没有搜到。Linux 一条连接身上五个定时器，其中一个同时管重发和零窗口询问（第五篇 §14）。

### 11 小包合并和延迟确认

结论：没有 Nagle；库里没有延迟确认定时器，也没有"每两个包回一次"的计数。规范（RFC 9000 第 13.2.2 节）：

rfc/rfc9000.txt:4179-4182
```
   A receiver SHOULD send an ACK frame after receiving at least two ack-
   eliciting packets.  This recommendation is general in nature and
   consistent with recommendations for TCP endpoint behavior [RFC5681].
   Knowledge of network conditions, knowledge of the peer's congestion
```

`max_ack_delay` 默认 25 毫秒（`rfc/rfc9000.txt:5748-5755`），quiche 的传输参数默认值同样是 25（`transport_params.rs:211`）。quiche 里确认怎么发：收到要确认的包时把 `ack_elicited` 设成真（`lib.rs:3803-3804`）；下一次 `send` 时，有要回的范围且 `ack_elicited` 为真，就把 ACK 帧放进发出的包（`lib.rs:4643-4680`）。

`timeout_instant` 里没有确认定时器（见 04 的摘录），所以确认是应用下一次调 `send` 时发出，应用的循环读完一批包才调 `send`，所以一批包通常回一个 ACK；这是从代码推出来的，节奏要实验确认。数据不攒：`stream_send` 把数据放进 `SendBuf`，下一次 `send` 就按拥塞窗口和流窗口余额把能发的发出去；在 `lib.rs` 里搜 `nagle` 没有搜到。

Linux 一侧（第五篇 §15）：`tcp_nagle_check` 的意思是，有没确认的包、而且这次是小块，就先不发：

确认一侧，超过一个满包就马上确认，否则走延迟确认，上限 `TCP_DELACK_MAX = HZ/5`，即 200 毫秒（`linux/include/net/tcp.h:152`）：

linux/net/ipv4/tcp_input.c:6140-6146
```

	    /* More than one full frame received... */
	if (((tp->rcv_nxt - tp->rcv_wup) > inet_csk(sk)->icsk_ack.rcv_mss &&
	     /* ... and right edge of window advances far enough.
	      * (tcp_recvmsg() will send ACK otherwise).
	      * If application uses SO_RCVLOWAT, we want send ack now if
	      * we have not received enough bytes to satisfy the condition.
```

### 12 网卡一侧的合并和拆分

结论：库一次只产生一个 UDP 数据报；批量发是应用的事。示例程序没有；命令行服务端有一个只在 Linux 上、内核支持时才开的 UDP 分段发送（GSO）；`sendmmsg`、GRO 在仓库里另外两个 crate 里。

搜索：在 `quiche/quiche/src/`、`quiche/quiche/examples/`、`quiche/apps/` 里搜 `sendmmsg`、`recvmmsg`、`UDP_SEGMENT`、`UDP_GRO`、`UdpGroSegment`、`UdpGsoSegment`，只在 `apps/src/sendto.rs` 里搜到 `UdpGsoSegment`（35、38 行）和 `UdpGsoSegments`（66 行）；示例程序和命令行客户端没有。仓库里别的 crate：`datagram-socket/src/mmsg.rs` 有 `recvmmsg`（38、83 行）和 `sendmmsg`（118、186 行），`tokio-quiche/src/socket/capabilities.rs:216-225` 有 `gro()`（打开 `UDP_GRO`）。这两个 crate 这次没有细读。

命令行服务端的做法。先试着给监听 socket 设 `UDP_SEGMENT`，成功就当内核支持 GSO：

quiche/apps/src/sendto.rs:33-39
```
pub fn detect_gso(socket: &mio::net::UdpSocket, segment_size: usize) -> bool {
    use nix::sys::socket::setsockopt;
    use nix::sys::socket::sockopt::UdpGsoSegment;
    use std::os::unix::io::AsFd;

    setsockopt(&socket.as_fd(), UdpGsoSegment, &(segment_size as i32)).is_ok()
}
```

然后：

quiche/apps/src/bin/quiche-server.rs:95-101
```
    let enable_gso = if args.disable_gso {
        false
    } else {
        detect_gso(&socket, max_datagram_size)
    };

    trace!("GSO detected: {enable_gso}");
```

真正用 GSO 的条件是 `pacing && enable_gso`：`pacing` 要先成功设置 `SO_TXTIME`（`apps/src/bin/quiche-server.rs:59-84`），缺一个就退回逐个数据报 `send_to`（`apps/src/sendto.rs:107-125`）。发包循环里，在 `send_quantum()` 和 `max_send_burst` 的较小者以内，一个一个调 `send` 把数据报接在同一个大缓冲区后面（`apps/src/bin/quiche-server.rs:553-571`），然后一次交给 `send_to`；GSO 时用 `sendmsg` 带 `UdpGsoSegments` 控制消息，每段长度是 `max_datagram_size`（`apps/src/sendto.rs:64-76`）。库这一侧对此的支持是 `send_quantum()` 的文档注释（`lib.rs:5762-5769`），建议配合分段发送使用。

收的一侧：命令行服务端和客户端都是一次 `recv_from` 一个数据报，没有 GRO。公开的测量在"公开的测量"一节。Linux 一侧（第五篇 §16）：TCP 往下交的是装着几十个包数据的大容器，到网卡前才拆，大小由连接记录里算出来的数决定。

## 做法明显不同的几样

### 一、01 两个对象和 04 三个入口：连接是进程里的对象，库不收发包、不设定时器

它的做法。库只管状态，不管 I/O。应用要做的循环（以示例客户端 `examples/client.rs` 为例）：

1. 建连接：`quiche::connect(...)`（112 行），先调一次 `conn.send` 把第一个 Initial 包发出去（122-134 行）。
2. 进循环（139 行）：`poll.poll(&mut events, conn.timeout())`（140 行）。`timeout()` 是库告诉应用"最多等多久"。
3. `events` 为空说明超时，调 `conn.on_timeout()`（148-152 行）；否则 `recv_from` 读 UDP 包，交给 `conn.recv(&mut buf[..len], recv_info)`（155-178 行），读到 `WouldBlock` 为止。
4. 连接建立后调 `conn.stream_send` 写请求（198-206 行）；对 `conn.readable()` 里每条流 `stream_recv`（209-237 行）。
5. 取包：循环调 `conn.send(&mut out)`，每次拿到一个数据报就 `send_to`，直到返回 `Error::Done`（241-264 行）。

库里的调用链：`recv`（`lib.rs:2916`）先按（本端地址，对方地址）找路径（`lib.rs:2923`，`path.rs:784`），给服务端累加三倍额度（`lib.rs:2940`），再对合并在一个数据报里的每个包调 `recv_single`（`lib.rs:3056`）；`recv_single` 解密、按连接 ID 确定路径（`lib.rs:3431-3437`）、逐帧 `process_frame`（`lib.rs:3555`，`lib.rs:8503`）、记录要回确认的包号（`lib.rs:3803`），收到新地址的非探测包时迁移（`lib.rs:3815-3823`）。`send`（`lib.rs:3916`）转给 `send_on_path`（`lib.rs:4003`）选路径，每个包 `send_single`（`lib.rs:4148`）→`send_single_for_type`（`lib.rs:4209`），先把丢了的帧重新排队（`lib.rs:4229` 起），再放 ACK 帧、控制帧、流数据，记录进 `Sent`（`lib.rs:5602` 附近）。`on_timeout`（`lib.rs:7233`）依次处理收尾、空闲、密钥更新、各路径丢包检测定时器（`lib.rs:7236-7290`），最后通知应用路径验证失败的事件。

要紧的一点：`timeout()` 只是算出"还要等多久"：

quiche/quiche/src/lib.rs:7218-7228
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

没有任何定时器真的挂在库里；应用要自己保证到点调 `on_timeout`。示例服务端把所有连接的 `timeout()` 取最小值交给 `poll`（`examples/server.rs:121`），源码里还留着一条 `TODO: use event loop that properly supports timers`（`examples/server.rs:120`）。

进程死了、被暂停了，这条连接会怎样（从代码推，另有人做实验验证）：

- 进程死了：连接状态跟着进程没了，库里没有"替它发完"的机制。对方收不到确认，按 PTO 一次比一次久地重发（见三），直到空闲超时关闭连接。RFC 9000 第 10.1 节：

rfc/rfc9000.txt:3098-3103
```
10.1.  Idle Timeout

   If a max_idle_timeout is specified by either endpoint in its
   transport parameters (Section 18.2), the connection is silently
   closed and its state is discarded when it remains idle for longer
   than the minimum of the max_idle_timeout value advertised by both
```

quiche 的 `idle_timeout`（`lib.rs:9127`）取两端宣告值里较小的，并且至少是 3 倍 PTO（`lib.rs:9156`）。库里 `Config::set_max_idle_timeout` 的默认值是"无限，不设超时"（`lib.rs:959`）；示例服务端设 5000 毫秒（`examples/server.rs:97`），命令行程序默认 30000 毫秒（`args.rs:272`、`args.rs:458`）。服务端进程重启后收到旧连接的包：示例服务端找不到连接，包又不是 Initial，就丢弃（`examples/server.rs:182-185`）；在示例和命令行程序里搜 `stateless_reset` 没有搜到，所以它们不发无状态重置。库里有接收一侧：解不开的包会检查是不是对方的重置令牌（`lib.rs:3027`）。规范说无状态重置的作用是让对方更快发现连接不可用（`rfc/rfc9000.txt:1472-1475`）。
- 进程被暂停：连接状态保持，但没人调 `recv`、`send`、`on_timeout`，什么也不会发；`timeout()` 已经过期时返回 0（`lib.rs:7222-7223`），暂停结束后应用的循环会立刻处理。暂停期间对方怎么样取决于对方的 PTO 和空闲超时。

Linux 为什么不能这么做、它为什么能。第二篇的 C7·进程不一定在场要求连接记录不能放在程序里，包到的时候也不能等程序来处理。TCP 的办法是把连接记录放在内核里，包到了由软中断处理。QUIC 在 UDP 之上，内核看到的只是 UDP 数据报，连接状态本来就不在内核里，所以这条硬条件在 quiche 里不是被满足，而是被放弃：程序死了连接就没了，对方靠空闲超时发现。这是库的分工带来的：连接状态由应用管，需要连接的应用也就是自己重新握手的应用（这一句是推断，没有找到出处）。

代价。Cloudflare 博客讲这个分工时的原话（引文见"它是为什么做的"）是应用还要处理定时器、库告诉它什么时候醒。Google 论文测得的服务端 CPU：初始实现比 TLS/TCP 高约 3.5 倍，优化后约 2 倍（`B-05-google-quic-paper-pdf.txt` 第 651 到 668 行）；Cloudflare 2020 年的测量见"公开的测量"。专门量"应用自己管定时器"的代价的数没有查到。

### 二、02 包找连接记录：用连接 ID 找，客户端换地址后连接接着用

规范。RFC 9000 第 5.1 节说每端自己选给对方用的连接 ID，它的主要用途是让下层地址变化时包还能送到正确的端点：

rfc/rfc9000.txt:1274-1283
```
5.1.  Connection ID

   Each connection possesses a set of connection identifiers, or
   connection IDs, each of which can identify the connection.
   Connection IDs are independently selected by endpoints; each endpoint
   selects the connection IDs that its peer uses.

   The primary function of a connection ID is to ensure that changes in
   addressing at lower protocol layers (UDP, IP) do not cause packets
   for a QUIC connection to be delivered to the wrong endpoint.  Each
```

第 5.2 节说怎么匹配：

rfc/rfc9000.txt:1458-1466
```
   Endpoints try to associate a packet with an existing connection.  If
   the packet has a non-zero-length Destination Connection ID
   corresponding to an existing connection, QUIC processes that packet
   accordingly.  Note that more than one connection ID can be associated
   with a connection; see Section 5.1.

   If the Destination Connection ID is zero length and the addressing
   information in the packet matches the addressing information the
   endpoint uses to identify a connection with a zero-length connection
```

示例服务端怎么找：表是 `HashMap<quiche::ConnectionId<'static>, Client>`（`examples/server.rs:50`）。每个包先算一个由密钥和目的连接 ID 做 HMAC 得出的值（173-175 行），再用目的连接 ID 本身或这个值去查表：

quiche/quiche/examples/server.rs:173-185
```
            let conn_id = ring::hmac::sign(&conn_id_seed, &hdr.dcid);
            let conn_id = &conn_id.as_ref()[..quiche::MAX_CONN_ID_LEN];
            let conn_id = conn_id.to_vec().into();

            // Lookup a connection based on the packet's connection ID. If there
            // is no connection matching, create a new one.
            let client = if !clients.contains_key(&hdr.dcid) &&
                !clients.contains_key(&conn_id)
            {
                if hdr.ty != quiche::Type::Initial {
                    error!("Packet is not Initial");
                    continue 'read;
                }
```

两个都要查的原因：客户端第一个 Initial 的目的连接 ID 是它自己随机编的；服务端回 Retry 时给了一个新连接 ID（用的是这个 HMAC 值的截断，`examples/server.rs:246-262` 附近），客户端以后用新的。命令行服务端用两张表（`apps/src/common.rs:103-104`）：`ClientIdMap` 把连接 ID 映射到连接编号，`ClientMap` 把连接编号映射到连接，因为一条连接有多个连接 ID。连接补发新连接 ID 时往 `ClientIdMap` 里加（`apps/src/bin/quiche-server.rs:528-533`），对方撤销连接 ID 时删（`quiche-server.rs:521-526`），连接被收掉时删全部（`quiche-server.rs:624-641`）。两个程序的表都没设上限。

库里的两处查找都发生在连接已选定以后：`recv` 先按（本端地址，对方地址）找路径（`lib.rs:2923`，表是 `path.rs:656` 的 `addrs_to_paths: BTreeMap<(SocketAddr, SocketAddr), usize>`），包解密后再按包里的目的连接 ID 在本端发出的连接 ID 里线性找序号（`lib.rs:3431-3437`、`cid.rs:678`），条数受 `active_connection_id_limit` 限制。

连接 ID 谁定的、可以换：规范说每端各自选（上面摘录）。quiche 里本端要发给对方的连接 ID 由应用通过 `new_scid`（`lib.rs:7486`）补充，对方发来的存在 `ids` 里，两边数量受 `active_connection_id_limit` 限制（命令行默认 2，`args.rs:289`）。换连接 ID 的一个目的是让旁观者无法把同一条连接的包关联起来（RFC 9000 第 5.1 节，`rfc/rfc9000.txt:1289-1292`）。

换地址以后：RFC 9000 第 9 节规定客户端负责发起所有迁移（`rfc/rfc9000.txt:2677-2682`），收到来自新地址的非探测包就说明对方迁移了，要对新地址做路径验证（`rfc/rfc9000.txt:2722-2733`）。quiche：服务端收到新的（本端地址，对方地址）的包，在 `get_or_create_recv_path_id`（`lib.rs:9227`）里新建一条 `Path`（`lib.rs:9296`），设 `request_validation()`，登记进路径表时通知应用 `PathEvent::New`（`path.rs:825-838`）；该路径上收到最高编号的非探测包时调 `on_peer_migrated`（`lib.rs:9401`），把活动路径换成新的：

quiche/quiche/src/lib.rs:3815-3823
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

路径验证在 `path.rs`：发 PATH_CHALLENGE，收到匹配的 PATH_RESPONSE 才算对方地址验证通过（`path.rs:455`）；路径还要能装下 1200 字节才算完全验证通过（`path.rs:476`，`MIN_CLIENT_INITIAL_LEN = 1200`，`lib.rs:448`）；验证包丢了 3 次（`MAX_PROBING_TIMEOUTS = 3`，`lib.rs:498`），或者服务端的三倍额度不够发验证包，路径就失败（`path.rs:524-545`）。RFC 9000 对放弃验证的建议是"当前 PTO 和新路径 PTO 里较大者的 3 倍"（`rfc/rfc9000.txt:2612-2617`），quiche 是数次数，不是一个计时器。

迁移以后的拥塞控制，RFC 9000 第 9.4 节：

rfc/rfc9000.txt:2855-2860
```
   On confirming a peer's ownership of its new address, an endpoint MUST
   immediately reset the congestion controller and round-trip time
   estimator for the new path to initial values (see Appendices A.3 and
   B.3 of [QUIC-RECOVERY]) unless the only change in the peer's address
   is its port number.  Because port-only changes are commonly the
   result of NAT rebinding or other middlebox activity, the endpoint MAY
```

quiche 里每条路径各有一份 `recovery`（`path.rs:173`），`Path::new` 给新路径新建一份（`path.rs:262` 起，`recovery: recovery::Recovery::new_with_config(...)`），所以新路径从初始的往返时间估计和拥塞窗口开始；切换活动路径时，只对旧路径调一次 `on_path_change`，它做的是一次按时间的丢包检测（`lib.rs:9373-9387`，`recovery/congestion/recovery.rs:872-876`）。对"只有端口变了"这种规范允许保留旧值的情形，没有搜到保留的分支（见"待核"）。

Linux 一侧（第五篇 §6）：包里没有 fd，只有四个数，内核算出格子号，到全机共用的一张表里沿链找；`__inet_lookup_established` 里先算 `inet_ehashfn` 再取模得到格子，读的时候用 RCU，不加锁：

linux/net/ipv4/inet_hashtables.c:540-546
```
	hashinfo = net->ipv4.tcp_death_row.hashinfo;
	hash = inet_ehashfn(net, daddr, hnum, saddr, sport);
	slot = hash & hashinfo->ehash_mask;
	head = &hashinfo->ehash[slot];

begin:
	sk_nulls_for_each_rcu(sk, node, &head->chain) {
```

Linux 为什么不能这么做、它为什么能：TCP 的包头里没有连接标识，只有地址和端口，内核只能凭四个数找连接，地址一变对内核就是另一条连接。QUIC 在包头里带连接 ID，所以连接是谁不再由地址决定，地址只是连接上一条路径的属性。C8·一台机器上很多程序（包到了要分得清给谁）在 QUIC 里换了一个地方成立：由连接 ID 分，不由地址端口分；C6·两端只能靠包对齐状态也由此多了一个"两端对路径是否可达也要对齐"的步骤，就是路径验证。

代价：每条新路径要做路径验证，验证前服务端发给新地址的数据受三倍额度限制（`lib.rs:9305`）；新路径的往返时间和拥塞窗口从头开始；服务端要给每个连接准备多个连接 ID，应用要维护"连接 ID 到连接"的表。源码里有一处还没实现：连接 ID 被另一条路径复用时，`// TODO: reset congestion control.`（`lib.rs:9258`）。

### 三、07 重发的两条路：包号永不重复，重发的是帧，PTO 不降窗口

做法。包号每次发都是新的：`let pn = self.next_pkt_num;`（`lib.rs:4502`），发完 `self.next_pkt_num += 1`（`lib.rs:5602`）。丢了以后重发的是帧：`send_single_for_type` 开头循环处理各路径丢了的帧（`lib.rs:4229-4446`）：STREAM 帧只存偏移和长度，库据此去那条流的 `SendBuf` 里 `retransmit`，只要这条流还没被重置；MAX_DATA、MAX_STREAM_DATA 一类控制帧丢了，就重新标成"要发"（`lib.rs:4348-4356`）。

判丢的两个门槛，规范（RFC 9002）：

rfc/rfc9002.txt:549-552
```
   The RECOMMENDED initial value for the packet reordering threshold
   (kPacketThreshold) is 3, based on best practices for TCP loss
   detection [RFC5681] [RFC6675].  In order to remain similar to TCP,
   implementations SHOULD NOT use a packet threshold less than 3; see
```

rfc/rfc9002.txt:566-573
```
   Once a later packet within the same packet number space has been
   acknowledged, an endpoint SHOULD declare an earlier packet lost if it
   was sent a threshold amount of time in the past.  To avoid declaring
   packets as lost too early, this time threshold MUST be set to at
   least the local timer granularity, as indicated by the kGranularity
   constant.  The time threshold is:

   max(kTimeThreshold * max(smoothed_rtt, latest_rtt), kGranularity)
```

quiche 的常量：

quiche/quiche/src/recovery/mod.rs:53-60
```
const INITIAL_PACKET_THRESHOLD: u64 = 3;

const MAX_PACKET_THRESHOLD: u64 = 20;

// Time threshold used to calculate the loss time.
//
// https://www.rfc-editor.org/rfc/rfc9002.html#section-6.1.2
const INITIAL_TIME_THRESHOLD: f64 = 9.0 / 8.0;
```

另有 `MAX_PACKET_THRESHOLD = 20`（`recovery/mod.rs:55`）、`GRANULARITY` 1 毫秒（`recovery/mod.rs:87`）、`MAX_PTO_PROBES_COUNT = 2`（`recovery/mod.rs:89`）。判丢的位置在 `detect_lost_packets`（`recovery/congestion/recovery.rs:223-304`）：

quiche/quiche/src/recovery/congestion/recovery.rs:250-255
```
        for unacked in unacked_iter {
            // Mark packet as lost, or set time when it should be marked.
            if unacked.time_sent <= lost_send_time ||
                largest_acked >= unacked.pkt_num + pkt_thresh
            {
                self.lost_frames_ack.extend(unacked.frames.drain(..));
```

白话：包号不大于已确认最大包号、没被确认也没被判丢的包里，发出时间早于"现在减去损失延迟"，或者最大确认包号已经比它大出 3（初始阈值）以上，就判丢，把它的帧挪进 `lost_frames_ack`（255 行）。损失延迟是 `max(最近一次往返时间, 平滑往返时间) × time_thresh`（`recovery/congestion/recovery.rs:531-532`），`time_thresh` 初始 9/8。判丢按路径、按加密级别各自的包号空间进行（`RecoveryEpoch`，`recovery/congestion/recovery.rs:71`）。和规范不同的一点：虚假丢包（判丢后又被确认）以后，quiche 把包号阈值提到刚才的差（上限 20），并把时间阈值改成 5/4：

quiche/quiche/src/recovery/congestion/recovery.rs:686-692
```

        self.lost_spurious_count += spurious_losses;
        if let Some(thresh) = spurious_pkt_thresh {
            self.pkt_thresh =
                self.pkt_thresh.max(thresh.min(MAX_PACKET_THRESHOLD));
            self.time_thresh = PACKET_REORDER_TIME_THRESHOLD;
        }
```

PTO。规范：

rfc/rfc9002.txt:624-629
```
6.2.1.  Computing PTO

   When an ack-eliciting packet is transmitted, the sender schedules a
   timer for the PTO period as follows:

   PTO = smoothed_rtt + max(4*rttvar, kGranularity) + max_ack_delay
```

quiche 的 PTO 基础值，和应用数据级别另加的 `max_ack_delay`（跟着退避次数一起翻倍）：

quiche/quiche/src/recovery/congestion/recovery.rs:909-911
```
    fn pto(&self) -> Duration {
        self.rtt() + cmp::max(self.rtt_stats.rttvar * 4, GRANULARITY)
    }
```

quiche/quiche/src/recovery/congestion/recovery.rs:483-485
```
                // Include max_ack_delay and backoff for Application Data.
                duration += self.rtt_stats.max_ack_delay *
                    2_u32.saturating_pow(self.pto_count);
```

PTO 到点时：有在途包就发探测包，每次最多 2 个（`epoch.loss_probes = cmp::min(self.pto_count as usize, MAX_PTO_PROBES_COUNT)`，`recovery/congestion/recovery.rs:794-795`），探测包可以超过拥塞窗口（`lib.rs:4196-4197` 的 `bypass_cwnd`）。探测包里放的是最老几个包的帧，那些包没有被判丢，所以拥塞控制不受影响：

quiche/quiche/src/recovery/congestion/recovery.rs:820-829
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

收到确认以后 `pto_count` 归零（`recovery/congestion/recovery.rs:740`）。

Linux 一侧（第五篇 §11）：重发定时器到点调 `tcp_enter_loss`，把所有在途的包标成丢、降慢启动门限，拥塞窗口直接降到在途数加 1：

linux/net/ipv4/tcp_input.c:2560-2573
```

	tcp_timeout_mark_lost(sk);

	/* Reduce ssthresh if it has not yet been made inside this window. */
	if (icsk->icsk_ca_state <= TCP_CA_Disorder ||
	    !after(tp->high_seq, tp->snd_una) ||
	    (icsk->icsk_ca_state == TCP_CA_Loss && !icsk->icsk_retransmits)) {
		tp->prior_ssthresh = tcp_current_ssthresh(sk);
		tp->prior_cwnd = tcp_snd_cwnd(tp);
		tp->snd_ssthresh = icsk->icsk_ca_ops->ssthresh(sk);
		tcp_ca_event(sk, CA_EVENT_LOSS);
		tcp_init_undo(tp);
	}
	tcp_snd_cwnd_set(tp, tcp_packets_in_flight(tp) + 1);
```

按确认判丢的一侧用 RACK：重排窗口 `reo_wnd` 在没见过乱序时为 0，见过以后是 `min_rtt/4` 的若干倍、不超过平滑往返时间的 1/8：

linux/net/ipv4/tcp_recovery.c:20-27
```
	}

	/* To be more reordering resilient, allow min_rtt/4 settling delay.
	 * Use min_rtt instead of the smoothed RTT because reordering is
	 * often a path property and less related to queuing or delayed ACKs.
	 * Upon receiving DSACKs, linearly increase the window up to the
	 * smoothed RTT.
	 */
```

数并排：

| 项 | QUIC（RFC 9002） | quiche | Linux 7.0 |
|---|---|---|---|
| 包号阈值 | 3（`rfc/rfc9002.txt:549-551`） | 初始 3，最大 20（`recovery/mod.rs:53-55`） | 3（`linux/include/net/tcp.h:96`；`linux/net/ipv4/tcp_ipv4.c:3526`） |
| 时间阈值 | 9/8 倍 `max(平滑往返时间, 最近往返时间)`，不小于 1 毫秒（`rfc/rfc9002.txt:566-573`） | 初始 9/8，虚假丢包后 5/4（`recovery/mod.rs:60`、`73`） | RACK：往返时间加 `reo_wnd`（`linux/net/ipv4/tcp_recovery.c:5-27`） |
| 超时探测 | PTO = 平滑往返时间 + max(4 倍方差, 1 毫秒) + 最大确认延迟，每次翻倍（`rfc/rfc9002.txt:624-629`） | 同，应用数据级别才加 `max_ack_delay`（`recovery/congestion/recovery.rs:909-910`、`483-485`） | RTO = 平滑往返时间 + 方差项，方差项不小于 `TCP_RTO_MIN`，即 200 毫秒（`linux/include/net/tcp.h:164`；`linux/include/net/tcp.h:863-866`；`linux/net/ipv4/tcp_input.c:1130`），每次翻倍（`linux/net/ipv4/tcp_timer.c:681`） |
| 超时后的窗口 | 不降（`rfc/rfc9002.txt:275-279`），探测包可以超窗口 | 不降，探测包绕过拥塞窗口 | 降到在途数加 1 |
| 超时后重发什么 | 帧放进新包 | 同 | 重发队列头那个包（同一个序号范围） |

Linux 为什么不能这么做，它为什么能：TCP 的序号既表示发送顺序又表示数据位置，重发时同一个序号范围被发了两次，收到确认时分不清是哪一次发的（重发歧义）。RFC 9002 写的就是这一点：

rfc/rfc9002.txt:212-216
```
   TCP conflates transmission order at the sender with delivery order at
   the receiver, resulting in the retransmission ambiguity problem
   [RETRANSMISSION].  QUIC separates transmission order from delivery
   order: packet numbers indicate transmission order, and delivery order
   is determined by the stream offsets in STREAM frames.
```

QUIC 把"数据在流里的位置"（流偏移）和"这是第几个发出的包"（包号）分开，所以重发时只要新包里带上同样的偏移和长度。C1·发包带上指纹没变：每个包仍带编号、对方仍回确认、没确认的数据仍留底稿；变的是指纹只管"这一次发送"。

代价：RFC 9002 第 4.5 节说 QUIC 的 ACK 能带很多范围（TCP 的 SACK 只有 3 个），高丢包时恢复更快。quiche 限制最多记录 68 个范围（`MAX_ACK_RANGES = 68`，`lib.rs:463`），超出时丢掉最小的一段（`ranges.rs:65-67` 的注释）。专门量重发开销的公开数没有查到。

### 四、09 两个缓冲区：流窗口加连接窗口，一条流丢包不挡别的流，窗口更新靠帧

规范，RFC 9000 第 4.1 节（`rfc/rfc9000.txt:1035-1050`）：两层窗口——流上的、连接上的，发送方不得超过任何一层，接收方用 MAX_STREAM_DATA、MAX_DATA 帧给出更大的上限。quiche 里每条流自己带收发两个结构：`Stream`（`stream/mod.rs:907`）里 `recv: RecvBuf`（自带 `FlowControl`，`stream/recv_buf.rs:50-70`）和 `send: SendBuf`（自带 `max_data`，`stream/send_buf.rs:179-230`）。连接一层的接收窗口是 `Connection.flow_control`（`lib.rs:1467`），发送一层对方给的总上限是 `max_tx_data`（`lib.rs:1488`），已发总量 `tx_data`。

接收窗口怎么给（`flowcontrol.rs`）：

quiche/quiche/src/flowcontrol.rs:95-99
```
    pub fn should_update_max_data(&self) -> bool {
        let available_window = self.max_data - self.consumed;

        available_window < (self.window / 2)
    }
```

白话：已消费的字节让剩余窗口降到窗口的一半以下，就发新的上限（`消费量 + 窗口`）。另有自动调大：这次更新离上次更新不到 2 个往返时间，窗口翻倍，不超过 `max_window`（`flowcontrol.rs:30-36`、`flowcontrol.rs:118-130`）。连接窗口总是保持比流窗口大 1.5 倍（`CONNECTION_WINDOW_FACTOR`，`lib.rs:494`；`lib.rs:4970-4975`）；连接窗口上限默认 24 MiB（`lib.rs:490`），命令行程序默认连接窗口上限 25165824、每条流 16777216（`args.rs:267`、`args.rs:269`）。

发送一侧的容量（`update_tx_cap`）：

quiche/quiche/src/lib.rs:9174-9182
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

白话：能写多少 = min(拥塞窗口余额, 对方连接窗口余额)，再乘 `tx_cap_factor`（默认 1.0，`lib.rs:517`）。`stream_send` 写不下的部分不睡眠，容量是 0 就返回 `Error::Done`（`lib.rs:6197`），应用要等 `writable()` 再写。写的时候发现连接窗口不够，就记下 `blocked_limit`（`lib.rs:6143-6145`）。

下一次 `send` 会发 DATA_BLOCKED 帧（`lib.rs:4878-4884`），流一级的是 STREAM_DATA_BLOCKED（`lib.rs:5043-5060`）。收到这两种帧时，库只计数，不触发任何窗口变化（`lib.rs:8917-8924`）。RFC 要求被窗口卡住的发送方"应该定期发"（`rfc/rfc9000.txt:1089-1092`）：

rfc/rfc9000.txt:1089-1092
```
   sender has data that is available for transmission.  To keep the
   connection from closing, a sender that is flow control limited SHOULD
   periodically send a STREAM_DATA_BLOCKED or DATA_BLOCKED frame when it
   has no ack-eliciting packets in flight.
```

quiche 里 `blocked_limit` 发一次就清空（`lib.rs:4882`），没有搜到周期性重发的代码。它靠的是：窗口更新帧（MAX_DATA、MAX_STREAM_DATA）是要确认的帧，丢了会被判丢并重新标成"要发"（`lib.rs:4348-4356`），PTO 到点时也会重发这类帧（`recovery/congestion/recovery.rs:824-826`）。在 `lib.rs` 里搜 `persist`、`probe0` 没有搜到零窗口询问定时器。

一条流上丢包为什么不挡别的流：每条流的接收缓冲区 `RecvBuf` 是各自的 `BTreeMap<u64, RangeBuf>`，按偏移排（`stream/recv_buf.rs:53`）；缺一段只影响这条流读出的字节，别的流的缓冲区只要偏移连续（`ready()`，`stream/recv_buf.rs:433`）就能马上读。Google 论文摘要的说法是丢一个包只挡住在这个包里有数据的流（`B-02-google-quic-paper-abstract.txt` 摘要第 294 行，"loss of a single packet blocks only streams with data in that packet"）。

Linux 一侧（第五篇 §13）：一个连接一个发送缓冲区上限，一个接收缓冲区决定通告的窗口，发送缓冲区满了 `write` 睡下：

linux/include/net/sock.h:1409-1412
```
static inline bool __sk_stream_memory_free(const struct sock *sk, int wake)
{
	if (READ_ONCE(sk->sk_wmem_queued) >= READ_ONCE(sk->sk_sndbuf))
		return false;
```

全机 TCP 内存另有上限。quiche 在 `quiche/quiche/src/` 里没有搜到全机共用的总内存上限；每条流、每条连接各有窗口上限，条数由 `initial_max_streams_*` 限制（命令行默认各 100，`args.rs:270-271`）。

Linux 为什么不能这么做，它为什么能：TCP 只有一个字节流，一个窗口，丢一个包整个流都要等，因为按序交付的单位是整条连接的字节。QUIC 的单位是流，各自按偏移排队、各自有窗口。它能这么做的前提是应用接受"流之间没有顺序"；Cloudflare 的博客也说 HTTP/2 的 HPACK 依赖请求顺序，所以 HTTP/3 要换成 QPACK（`B-04-cloudflare-http3.txt` 第 1742 到 1746 行）。C4·对方能收多少只有对方知道没变，仍然由接收方报，变的是报的粒度；C2·到的次序不保证则变成"只在流内保证按序"。

代价：对方窗口是 0 又没有在途包时，quiche 发送方这边没有定时器去问（见上面和"待核"）。RFC 要求受限的发送方"应该定期发"，这里没有找到对应实现，也没有查到公开的测量。

### 五、06 握手时排队的两个地方：握手和加密合一，Retry 和令牌代替 cookie

做法。示例服务端对第一个 Initial 包的处理（`examples/server.rs:179-282`）：不是 Initial 就丢；版本不支持就发版本协商（188-206 行）；Initial 里没有令牌就调 `quiche::retry` 发 Retry 包带上一个令牌（213-238 行）；有令牌就校验，通过了才调 `quiche::accept`（244-270 行）。Retry 这一段：

quiche/quiche/examples/server.rs:215-219
```
                // Do stateless retry if the client didn't send a token.
                if token.is_empty() {
                    warn!("Doing stateless retry");

                    let new_token = mint_token(&hdr, &from);
```

令牌怎么做是应用的事：`mint_token`、`validate_token`（`examples/server.rs:398-443`），源码自己写明"不应该用在生产系统里"（`examples/server.rs:397`、`420`）。命令行服务端有 `--no-retry` 关掉 Retry（`args.rs:461`；`apps/src/bin/quiche-server.rs:304`）。三倍限制，RFC 9000 第 8.1 节：

rfc/rfc9000.txt:2221-2223
```
   Prior to validating the client address, servers MUST NOT send more
   than three times as many bytes as the number of bytes they have
   received.  This limits the magnitude of any amplification attack that
```

quiche 里：服务端每收到一个数据报，就给那条路径加 `len * max_amplification_factor` 的额度（`lib.rs:2940`，`MAX_AMPLIFICATION_FACTOR = 3`，`lib.rs:458`）；发的时候不超过余额（`lib.rs:4072-4075`）。

余额在发出后扣掉（`lib.rs:5632-5634`），归零时给统计加一次（`amplification_limited_count`）。握手和加密合在一起：握手消息放在 CRYPTO 帧里（`lib.rs:8746-8752`），库调 BoringSSL 完成握手（`do_handshake`，`lib.rs:8198-8230`）。服务端收到并处理成功一个 Handshake 级别的包，才把对方地址标成已验证（`lib.rs:3844-3849`）。等 accept 的队列：`accept` 是普通函数（`lib.rs:1690`），应用调用时当场返回一个 `Connection`，没有监听 socket 上的待取队列，也没有上限；两个服务端程序存连接的表都没设上限。

Linux 一侧（第五篇 §10）：监听 socket 有两个队列，上限都是 `listen` 给的数；半连接队列满了改用 cookie，不留记录。对应关系：半连接队列要防的是假地址耗尽状态，QUIC 用 Retry 令牌，效果和 cookie 一样，都是服务端先不留状态；区别是 QUIC 里握到一半的是一个完整的 `Connection`（里面有 TLS 握手状态，`lib.rs:1419`，加密上下文，`lib.rs:1398`），而 TCP 握到一半的是小得多的 `request_sock`（`linux/include/net/request_sock.h`）；两者具体大小没有量过。上限在不在，完全是应用的事，库里没有任何计数。

Linux 为什么不能这么做，它为什么能：这几项是从结构上推的，规范没有这样写。TCP 的握手不涉及密钥，半连接记录小，加 cookie 就可以不留；QUIC 的握手里包含密钥协商，所以更倾向于验证地址以前不建完整连接，Retry 把"建连接"推迟到客户端带着令牌回来以后。三倍额度是没走 Retry 时的兜底，客户端的 Initial 至少 1200 字节（`rfc/rfc9000.txt:2231-2234`），让服务端在验证前能发出的字节有个下限。

代价：用了 Retry 就多一个往返；令牌的生成和校验交给应用，示例里的实现写明不能用于生产，所以生产里要自己写，这是库的分工带来的代价。公开的 Retry 延迟测量没有查到。

## 躲不掉的几样

十二个里基本一样的：08 拥塞窗口，07 里的判丢门槛和探测的两条路，03 里"留底稿到确认为止"，10 里重发定时器的倍增退避，11 里规范要求的确认频率。

拥塞窗口（08）：

| 项 | QUIC（RFC 9002） | quiche | Linux 7.0 |
|---|---|---|---|
| 起步 | 10 个最大数据报，限制在 14720 字节和两倍最大数据报里较大者以内（`rfc/rfc9002.txt:911-919`） | 10 个包（`lib.rs:501`）乘包大小：库默认 1200 字节（`lib.rs:469`），命令行程序用 1350（`apps/src/bin/quiche-server.rs:54`），即 12000 或 13500 字节（`recovery/congestion/mod.rs:129-131`） | 10 个包（`linux/include/net/tcp.h:271`） |
| 慢启动 | 每确认一个字节窗口加一个字节（`rfc/rfc9002.txt:970-973`） | 同（`recovery/congestion/reno.rs:73` 起，默认 CUBIC，`recovery/congestion/cubic.rs:212` 起） | 慢启动同；默认 CUBIC |
| 丢包后减 | NewReno：减一半（`rfc/rfc9002.txt:993-996`） | Reno 乘 0.5（`recovery/mod.rs:93`；`recovery/congestion/reno.rs:121-122`）；CUBIC 乘 0.7（`recovery/congestion/cubic.rs:64`、`376`） | CUBIC 乘 717/1024，约 0.7（`linux/net/ipv4/tcp_cubic.c:50`、`355`） |
| 最小窗口 | 2 个包（`rfc/rfc9002.txt:934-937`） | 2 个包（`recovery/mod.rs:91`） | CUBIC 减窗时下限 2 个包（`linux/net/ipv4/tcp_cubic.c:355`）；RTO 时降到在途数加 1（见三） |
| 每条路径各一份 | 是（`rfc/rfc9000.txt:2849-2853`） | 是（`path.rs:173`） | 每个连接一份 |
| 持续拥塞 | 有（`rfc/rfc9002.txt:1060-1082`） | 在 `quiche/quiche/src/` 里搜 `persistent_congestion`、`persistent congestion`、`kPersistent` 没有搜到 | 超时时降到在途数加 1 |
| 可换算法 | 不规定 | `reno`、`cubic`、`bbr`（等于 `bbr2_gcongestion`）（`recovery/mod.rs:399-420`） | 可换（模块） |

重发定时器的超时算法（07、10）：quiche 的 PTO = 平滑往返时间 + max(4 倍方差, 1 毫秒)，应用数据级别再加 `max_ack_delay`（默认 25 毫秒），每次超时翻倍（`recovery/congestion/recovery.rs:456`、`483-485`）；Linux 的 RTO = 平滑往返时间 + 方差项，方差项下限是 `TCP_RTO_MIN` 即 200 毫秒（`linux/net/ipv4/tcp_input.c:1130`），每次翻倍（`linux/net/ipv4/tcp_timer.c:681`）。两者都是"测往返时间、加余量、超时翻倍"，躲不掉 C3·延迟不可预知。不同的是下限：QUIC 的下限是 1 毫秒（定时器精度），Linux 是 200 毫秒。

判丢的两个门槛（07）：包号差 3 是 TCP 重复确认门槛的同一个数，RFC 9002 自己写"based on best practices for TCP loss detection"（`rfc/rfc9002.txt:550`）。时间门槛 QUIC 用 9/8，RFC 里一条注说 RACK 规定的是稍大的、等价于 5/4，QUIC 的经验是 9/8 好用（`rfc/rfc9002.txt:592-594`）；quiche 在虚假丢包后用 5/4（`recovery/mod.rs:73`）。

留底稿到确认为止（03）：数据放在 `SendBuf`，确认才丢（`stream/send_buf.rs:435`）；Linux 放在重发队列，确认才丢。躲不掉 C1·发包带上指纹：包丢了没人通知，只能留着数据等确认。

确认频率（11）：规范要求至少每收到两个要确认的包回一次（`rfc/rfc9000.txt:4179-4180`），并说这和 TCP 的建议一致（`rfc/rfc9000.txt:4181-4182`）。Linux 是收到超过一个满包就马上确认（`linux/net/ipv4/tcp_input.c:6140-6146`）。quiche 没有计数，下一次 `send` 就带上（见 11）。

## 公开的测量

1. Google 论文（SIGCOMM 2017，`B-05-google-quic-paper-pdf.txt`，双栏排版，下面是意译）：
   - 平均来说，QUIC 把 Google 搜索响应的延迟降低 8.0%（桌面用户）和 3.6%（手机用户），把 YouTube 播放的卡顿率降低 18.0%（桌面）和 15.3%（手机）（第 50 到 54 行）。
   - QUIC 占 Google 出口字节数的 30% 以上，估计占全球互联网流量的 7%（第 55 到 58 行；摘要第 21 行也有 7%）。
   - 服务端 CPU：初始实现比 TLS/TCP 高约 3.5 倍，优化后约 2 倍；三个主要来源是加密、UDP 收发包、维护 QUIC 内部状态（第 651 到 668 行）。
   - 带宽很高（超过 100 Mbps）或往返时间很短（几毫秒）的网络上，QUIC 可能比 TCP 差，作者认为原因是客户端 CPU 或调度（第 700 到 712 行）。
   - 条件：Google 自己的前端服务器、Chrome、YouTube 应用、Google 搜索 App，是当时 Google 自己的 QUIC，不是 quiche，也不是 RFC 9000 的版本。
2. Cloudflare 博客 2020 年 1 月（`B-06-cloudflare-udp-gso.txt`）：测的是吞吐。条件原话：

> The client used in the measurements is h2load, built with QUIC and HTTP/3 support, while the server is NGINX, built with the open-source QUIC and HTTP/3 module provided by Cloudflare which is based on quiche (github.com/cloudflare/quiche)
来源：存档 `B-06-cloudflare-udp-gso.txt`

> The client and server are run on the same host (my laptop) running Linux 5.3, so the numbers don’t necessarily reflect what one would see in a production environment over a real network
来源：存档 `B-06-cloudflare-udp-gso.txt`

   基线：

> The throughput of this particular implementation tops out at around 80-90 MB/s, as measured by h2load when performing 10 sequential requests for a 100 MB resource.
来源：存档 `B-06-cloudflare-udp-gso.txt`

   同一篇里的系统调用次数（bpftrace 数的）：每个数据报一次 `sendmsg` 时 904539 次；改用 `sendmmsg` 后 `sendmmsg` 15676 次加 `sendmsg` 2437 次；改用 GSO（`sendmsg` 带 `UDP_SEGMENT`）后 `sendmsg` 18824 次。吞吐提升在页面里是图，存档里没有数字，所以没有查到 `sendmmsg`、GSO 以后的具体吞吐数。
3. quiche 仓库里没有搜到自带的性能数字（`README.md` 里没有）。Android 那篇博客说选 quiche 的理由是内存安全、依赖少、代码小，没有性能数字。

## 待核

1. `--perform-migration` 不带 `--enable-active-migration` 时会不会成功。读代码：库里没有搜到按本端声明的 `disable_active_migration` 拒绝新路径的分支，也没有搜到客户端在 `probe_path` 前检查对方这个参数的代码。要跑一遍。
2. `--perform-migration` 同时给非零 `--source-port` 时，第二个 socket 是否绑定失败（两个 socket 用同一个 `bind_addr`，`apps/src/client.rs:87-97`）；`mio` 的 UDP socket 是否设置地址复用，没有读。
3. 路径变化只有端口时，quiche 是否保留旧的往返时间和拥塞窗口：读到的是每条新路径新建一份 `recovery`（`path.rs:262` 起），没有搜到按"只有端口变化"保留旧值的分支。要实验。
4. 零窗口一类的卡死情形：发送方因窗口为 0 没有在途包，接收方的窗口更新帧如果一直丢，quiche 发送方没有定时器去问。这是从代码推的，要实验（并排对照第五篇 §14 的实验）。
5. ACK 的节奏：库里没有计数和定时器，"一批包回一个 ACK"是从示例循环推的，需要抓包或日志确认；quiche 有 qlog 功能，可能能直接看。
6. 命令行服务端的 GSO 是否真的生效：条件是 `SO_TXTIME` 和 `UDP_SEGMENT` 都设置成功（`apps/src/bin/quiche-server.rs:59-101`），要看日志里的 `GSO detected`（`apps/src/bin/quiche-server.rs:101`）。
7. 暂停、杀进程后连接怎么样，只是从代码推，没有实验。
8. `lib.rs` 里有一个 `pkt_num_manager.should_skip_pn`（`lib.rs:4498`），偶尔跳过一个包号；它的目的没有在读过的 RFC 里核对，这里不写（凭记忆有一个说法，没有出处，不采用）。
9. 示例服务端里 HMAC 值的用法（`examples/server.rs:173-175`、`246-262` 附近）读懂了大意（Retry 后客户端换用新连接 ID），没有逐行追。
10. Google 论文的数字出自双栏 PDF 的纯文本，只有意译和行号，没有逐字引文；论文的图表数字没有取。curl 的 `docs/HTTP3.md` 没有抓，curl 用 quiche 这条只有 README 一句话作依据。
11. RFC 9001 只读了和握手相关的部分，没有读 Initial 密钥推导的细节。五里"QUIC 的握手含密钥协商所以更倾向先验证地址"是从结构推的，没有 RFC 句子支撑。
12. 仓库里 `AGENTS.md` 写的提交是 89d1850f、生成日期 2026-02-20，和实际检出的提交 499e8a28 不一致；以实际检出的为准，`AGENTS.md` 只当资料，里面没有给我的指令。
13. 没有读 `tokio-quiche` 是否一个连接一个任务，也没有读它的 GRO 路径；只看了 `capabilities.rs` 里 `gro()` 的定义。
14. `recovery/gcongestion/`（BBR2）没有读算法；"持续拥塞没有搜到"的搜索覆盖了整个 `quiche/quiche/src/` 目录。
