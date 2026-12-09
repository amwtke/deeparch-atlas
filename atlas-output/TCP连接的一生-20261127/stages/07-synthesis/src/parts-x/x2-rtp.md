## §2 实时音视频：多一条硬条件，重发就从必须变成可选

先说结论：实时通话跑在和 TCP 同一种网络上，C1·发包带上指纹 到 C5·路上容量没人报 都还成立。它多了一条：数据过了该播的时刻就没用了。多这一条以后，编号、量延迟、自己试容量这三样留着；"丢了一定补""按顺序交给程序""接收窗口"这三样变了。这一节只读了六份规范，没有跑任何程序。

这是五步里的第五步：把前提改一条，找一份真的这样做了的实物来看。

### §2.1 多出来的一条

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

这就是多出来的那条硬条件。网络没有变，但对付 C1·发包带上指纹 的办法变了。TCP 的做法是"丢了一定要补，补上之前后面的数据不往上交"；在这里，等补上的时候，这段声音已经过了该播的时刻。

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

### §2.2 重发从必须变成可选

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

![丢了一个包以后，TCP 和实时音视频各怎么办](pics/07-rtp.svg)

图上左边是 TCP，右边是实时音视频，两边都是 6 个包里丢了第 3 个。左边后面三个包到了也不往上交，等第 3 个补上；右边到了时刻就播，第 3 个补得上就补，补不上就跳过去。这张图是照规范画的，没有量过数。

### §2.3 和 TCP 逐项对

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

### §2.4 没有做到的

这一节只读了六份 RFC（3550、4585、4588、8834、8836、8888），没有跑任何实时音视频的程序。接收端攒多久再播（抖动缓冲）怎么做，这几份规范里没有。"宁可丢也不能晚"这句常见的话，规范里没有逐字的原文，上面引的是最接近的两处。

出处：调研记录 `src/notes/R-rtp.md`，其中 85 段规范摘录都和原文逐行核对过。
