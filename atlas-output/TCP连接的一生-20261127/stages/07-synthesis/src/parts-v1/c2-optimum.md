## §8 为什么是这个样子：把前提改一条，设计就跟着变

先说结论：Linux 的 TCP 不是唯一的做法。它是在一组前提下，每一样都指得到理由的做法。这组前提是：八条硬条件都要满足，TCP 的包头格式不能动，一台机器上的连接以万计。把其中一条前提放松，或者再加一条，就有别的实现做出了不同的选择，而且每一种都指得出实物。这一节把它们排在一起；再用实时音视频做一个完整的例子，看"加一条硬条件"以后，最基本的零件怎么变。

这一节的说法是从读过的几份实现和规范里看出来的，不是证明出来的。

### §8.1 五种改法，五份实物

| 前提怎么改 | 谁这样选 | 零件怎么变 | 得到什么 | 付出什么 |
|---|---|---|---|---|
| 不去满足 C7·进程不一定在场：程序不跑，连接就不动 | quiche；lwIP 的回调接口 | 锁、待办队列、两个对象、握手时的排队都没有 | 协议在程序里，改它不用动内核；库里没有锁和定时器，能嵌进任何一种事件循环 | 进程被杀以后一个包也不再发，对方等到 60 秒的空闲超时（实测） |
| C8·一台机器上很多程序 变弱：只有一个程序、几条连接 | lwIP | 沿链表找连接；连接记录来自编译时定好的池子，默认 5 条；所有连接共用一个 250 毫秒的滴答 | 几十 KB 内存的设备上也能跑完整的 TCP | 连接数和缓冲区在编译时就定死了（只读了源码，没有跑） |
| 包头可以重新设计：C6·两端只能靠包对齐状态、C8·一台机器上很多程序 换一种办法满足 | QUIC（quiche、lxin/quic） | 凭连接 ID 认连接；发送的先后和数据的位置分成两个编号；握手自带验证地址的令牌 | 换地址以后 3.0 毫秒接着用同一条连接（实测） | 要在 UDP 上面自己做全套；网卡一侧的合并和拆分还没有，内核里的那份实现，作者自己报的吞吐是 3.48 对 10.8 Gbit/s，后者是同一台机器上内核里带加密的 TCP |
| 加一条：数据过了时间就没用 | 实时音视频（RTP、WebRTC） | 重发从必须变成可选；确认从每个包都回变成隔一段报一次统计；没有接收窗口 | 延迟不会被一个丢了的包拖住 | 丢了的就丢了，画面和声音要自己想办法补（只读了规范，没有跑） |
| 加一条：对方可能是故意的 | Linux 的 TCP 自己，1997 年以后 | 握到一半太多时改用 cookie；查表加随机数；各个队列加上限 | 1996 年那种每秒 2 个包就能堵死握手的打法不管用了 | 多出一批上限和判断；cookie 模式下握手时能带的信息变少 |

五行里前三行第六篇读了源码，其中两行做了实验；第四行在 §8.2 展开；第五行在 §4.5。

最后一行"cookie 模式下握手时能带的信息变少"需要说明出处：cookie 把要记的东西编进一个 32 位的数里，放不下握手时协商的全部选项，后来又有改动专门让 cookie 能带回选项（第四篇 §10）。

### §8.2 例子：加一条"数据过了时间就没用"

实时通话的数据和文件不一样。规范里是这样说的：

规范 `rfc/rfc8836.txt:92-101`：

```
   When handling real-time interactive media, the requirements are
   different.  One needs to provide the data continuously, within a very
   limited time window (no more delay than hundreds of milliseconds end-
   to-end).  In addition, the sources of data may be able to adapt the
   amount of data that needs sending within fairly wide margins, but
   they can be rate limited by the application -- even not always having
   data to send.  They may tolerate some amount of packet loss, but
   since the data is generated in real time, sending "future" data is
   impossible, and since it's consumed in real time, data delivered late
   is commonly useless.
```

这段在说什么：交互式的实时媒体，数据要连续地送到，端到端的延迟不能超过几百毫秒。它能容忍丢一些包；因为数据是实时产生、实时消耗的，晚到的数据通常没有用。

这就是多出来的那条硬条件。网络没有变，C1·发包带上指纹 到 C5·路上容量没人报 都还成立。但对付 C1·发包带上指纹 的办法变了。TCP 的做法是"丢了一定要补，补上之前后面的数据不往上交"；在这里，等补上的时候，这段声音已经过了该播的时刻。

RTP 是实时音视频用的传输格式，通常跑在 UDP 上。它保留了什么、放弃了什么，规范写得很直接：

规范 `rfc/rfc3550.txt:189-197`：

```
   Note that RTP itself does not provide any mechanism to ensure timely
   delivery or provide other quality-of-service guarantees, but relies
   on lower-layer services to do so.  It does not guarantee delivery or
   prevent out-of-order delivery, nor does it assume that the underlying
   network is reliable and delivers packets in sequence.  The sequence
   numbers included in RTP allow the receiver to reconstruct the
   sender's packet sequence, but sequence numbers might also be used to
   determine the proper location of a packet, for example in video
   decoding, without necessarily decoding packets in sequence.
```

这段在说什么：RTP 自己不保证送到，也不阻止乱序。包里的序号让接收方能还原发送的次序，也能用来确定一个包该放在哪。

编号留下了，"一定补上"拿掉了。重发可以做，但是有条件的：

规范 `rfc/rfc4588.txt:206-209`：

```
   retransmission allows one to trade off reliability vs. delay; i.e.,
   the endpoints may give up retransmitting a lost packet after a given
   buffering time has elapsed.  Unlike TCP, there is thus no head-of-
   line blocking caused by RTP retransmissions.  The implementer should
```

这段在说什么：重发是拿可靠去换延迟的一种手段；过了一段缓冲时间，两端可以放弃重发一个丢了的包。所以和 TCP 不同，重发不会让后面的数据排在一个丢了的包后面等。

规范 `rfc/rfc8834.txt:917-924`：

```
   Receivers are REQUIRED to implement support for RTP retransmission
   packets [RFC4588] sent using SSRC multiplexing and MAY also support
   RTP retransmission packets sent using session multiplexing.  Senders
   MAY send RTP retransmission packets in response to NACKs if support
   for the RTP retransmission payload format has been negotiated and the
   sender believes it is useful to send a retransmission of the
   packet(s) referenced in the NACK.  Senders do not need to retransmit
   every NACKed packet.
```

这段在说什么：WebRTC 里，接收方必须能收重发的包；发送方收到"某个包没收到"的反馈以后，认为重发还有用才重发，不必每个都重发。

把它和 TCP 逐项对一下：

| 要解决的事 | TCP | RTP 加 WebRTC 的反馈 | 为什么不一样 |
|---|---|---|---|
| 给包编号 | 有，按字节编 | 有，16 位的包序号，另有一个时间戳表示采样的时刻 | 都要发现丢包和乱序；实时数据还要知道"该在什么时刻播" |
| 丢了补不补 | 一定补，没确认的底稿一直留着 | 可选；发送方可以不理会"没收到"的反馈 | 补上的时候可能已经过了该播的时刻 |
| 接收方怎么回话 | 每个包都确认（可以延迟一点） | 隔一段时间报一次统计：丢了多少、收到的最大序号、到达间隔的抖动；另有专门的"没收到"反馈 | 不靠确认来驱动重发，报告丢一份也不要紧 |
| 后面的数据等不等前面丢的 | 等，按编号顺序交给程序 | 不等 | 等就会晚 |
| 对方能收多少 | 每个确认里带接收窗口 | 读过的这几份规范里没有接收窗口；最接近的是接收方请求"码率别超过多少" | 接收方不是存着等程序来读，是到了时刻就播 |
| 路上能过多少 | 发送方自己试，目标是尽量用满 | 发送方也必须自己试；规范要求延迟尽量低、和 TCP 的流公平相处 | C5·路上容量没人报 没有变；目标多了一条"延迟要低" |

这张表说明：编号、量延迟、自己试容量这三样留着，因为它们对付的硬条件没有变。"一定补上""按顺序交""接收窗口"这三样变了，因为多了一条"过了时间就没用"。同一个网络，硬条件多一条，最基本的那个零件（重发）就从必须变成了可选。

没有做到的：这一小节只读了六份 RFC（3550、4585、4588、8834、8836、8888），没有跑任何实时音视频的程序。接收端攒多久再播（抖动缓冲）怎么做，这几份规范里没有。"宁可丢也不能晚"这句常见的话，规范里没有逐字的原文，上面引的是最接近的两处。

出处：调研记录 `src/notes/R-rtp.md`，其中 85 段规范摘录都和原文逐行核对过。

### §8.3 这份实现自己的局限

把上面的对照反过来读，就是 Linux 的 TCP 在今天显得受限的地方。它们都不是写错了，是当年的前提带来的。

1. 协议在内核里，改得慢。改一处要改内核，要等所有机器升级，中间的网络设备还可能不认新的包。QUIC 把协议放到程序里、跑在 UDP 上，就是冲着这一点。
2. 地址就是连接的名字。手机从无线网换到移动网，地址一变，TCP 连接只能重建。
3. 一个编号兼了两件事：发送的先后，和数据的位置。重发的包和原来的包编号相同，收到确认时分不清确认的是哪一个。QUIC 的规范专门写了这一条：

规范 `rfc/rfc9002.txt:212-216`：

```
   TCP conflates transmission order at the sender with delivery order at
   the receiver, resulting in the retransmission ambiguity problem
   [RETRANSMISSION].  QUIC separates transmission order from delivery
   order: packet numbers indicate transmission order, and delivery order
   is determined by the stream offsets in STREAM frames.
```

这段在说什么：TCP 用同一个编号既表示发送的先后、又表示数据交给程序的先后，所以有"重发歧义"；QUIC 把两件事分开，包号只表示发送的先后，数据的位置由流里的偏移表示。

4. 有些数的理由已经找不到了（§4.4）。它们还在起作用，但没有人能说清为什么是这个数。

三十年里，这份代码对这些局限的补法都是 §4.3 的那六种：拥塞算法做成可替换的；写死的数改成估出来的数；新办法进来，旧办法留一段再删。骨架没有换。

出处：第二篇 §13；第六篇 §5.6、§5.7、§7.2；第四篇 §18。
