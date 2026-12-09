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
