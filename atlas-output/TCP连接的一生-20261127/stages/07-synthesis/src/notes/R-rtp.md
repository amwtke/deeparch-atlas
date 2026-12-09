# 调研记录 R：实时音视频的传输（RTP，以及 WebRTC 用到的反馈和重发）

只用了 `rfc/rfc3550.txt`（RTP）、`rfc/rfc4585.txt`（基于 RTCP 的反馈）、`rfc/rfc4588.txt`（重发格式）、`rfc/rfc8834.txt`（WebRTC 的媒体传输）、`rfc/rfc8836.txt`（交互式实时媒体对拥塞控制的要求）、`rfc/rfc8888.txt`（拥塞控制用的 RTCP 反馈）。每条结论后面是规范原文摘录，摘录之后用中文说一遍意思。规范里没有的事，直接写"这几份规范里没有"。

## 1 RTP 包头：和 TCP 对得上的、TCP 没有的

结论：RTP 包头的序号是 16 位，每发一个数据包加一，用途是让接收方发现丢包、恢复次序，这一点和 TCP 的序号对得上，但 RTP 的序号只用来"看出来丢了"，不带"必须补齐"的义务。时间戳是 32 位，记的是这段数据被采样的时刻，TCP 没有这个字段。SSRC 是 32 位的来源标识，用来把包分到各自的流，同一个 SSRC 的包共用一套序号和时间戳。规范明说 RTP 自己不保证送到，也不保证次序。

规范对 RTP 本身能保证什么的说法：

规范 `rfc/rfc3550.txt:177-197`：

```
   This memorandum specifies the real-time transport protocol (RTP),
   which provides end-to-end delivery services for data with real-time
   characteristics, such as interactive audio and video.  Those services
   include payload type identification, sequence numbering, timestamping
   and delivery monitoring.  Applications typically run RTP on top of
   UDP to make use of its multiplexing and checksum services; both
   protocols contribute parts of the transport protocol functionality.
   However, RTP may be used with other suitable underlying network or
   transport protocols (see Section 11).  RTP supports data transfer to
   multiple destinations using multicast distribution if provided by the
   underlying network.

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

这段在说什么：RTP 为交互式音视频这类带实时性质的数据提供端到端的传送服务，服务包括载荷类型标识、序号、时间戳和送达情况监测。RTP 自己没有机制保证及时送到，也不提供别的服务质量保证，这些要靠下层来做。它不保证送到，也不阻止乱序，更不假设下面的网络可靠、按序。序号让接收方能还原发送方的包的次序，也可以用来判断一个包该放在哪里（比如视频解码），不一定要按序解码。

序号字段：

规范 `rfc/rfc3550.txt:756-764`：

```
   sequence number: 16 bits
      The sequence number increments by one for each RTP data packet
      sent, and may be used by the receiver to detect packet loss and to
      restore packet sequence.  The initial value of the sequence number
      SHOULD be random (unpredictable) to make known-plaintext attacks
      on encryption more difficult, even if the source itself does not
      encrypt according to the method in Section 9.1, because the
      packets may flow through a translator that does.  Techniques for
      choosing unpredictable numbers are discussed in [17].
```

这段在说什么：序号每发一个 RTP 数据包加一，接收方可以用它发现丢包、恢复次序。起始值应当随机选。单位是包：每发一个包加一。

时间戳字段：

规范 `rfc/rfc3550.txt:766-779`：

```
   timestamp: 32 bits
      The timestamp reflects the sampling instant of the first octet in
      the RTP data packet.  The sampling instant MUST be derived from a
      clock that increments monotonically and linearly in time to allow
      synchronization and jitter calculations (see Section 6.4.1).  The
      resolution of the clock MUST be sufficient for the desired
      synchronization accuracy and for measuring packet arrival jitter
      (one tick per video frame is typically not sufficient).  The clock
      frequency is dependent on the format of data carried as payload
      and is specified statically in the profile or payload format
      specification that defines the format, or MAY be specified
      dynamically for payload formats defined through non-RTP means.  If
      RTP packets are generated periodically, the nominal sampling
      instant as determined from the sampling clock is to be used, not a
```

这段在说什么：时间戳反映的是包里第一个字节被采样的时刻，必须来自一个单调、线性增长的时钟，用来做同步和抖动计算。时钟频率由载荷格式决定，不是读系统时钟。分辨率要够细，规范特别说"每个视频帧走一格通常不够"。

规范 `rfc/rfc3550.txt:791-793`：

```
      160 sampling periods from the input device, the timestamp would be
      increased by 160 for each such block, regardless of whether the
      block is transmitted in a packet or dropped as silent.
```

这段在说什么：接着上一段的例子，音频每次读 160 个采样周期，时间戳就加 160，不管这一块最后是发出去了，还是因为静音被丢掉。也就是说，被丢掉的静音块不占序号，但会让时间戳跳一格。

规范 `rfc/rfc3550.txt:795-798`：

```
      The initial value of the timestamp SHOULD be random, as for the
      sequence number.  Several consecutive RTP packets will have equal
      timestamps if they are (logically) generated at once, e.g., belong
      to the same video frame.  Consecutive RTP packets MAY contain
```

这段在说什么：同一个视频帧拆成的好几个包，时间戳相同，序号各不相同。

这几处合起来回答"序号和时间戳为什么要分开"：序号数的是发出去的包，时间戳记的是采样的时间。静音不发包时，序号连续而时间戳跳格；一帧拆成几个包时，时间戳相同而序号逐个加一。规范没有用一句话直接写"所以分开"，这是从上面两段例子读出来的。

SSRC：

规范 `rfc/rfc3550.txt:533-543`：

```
   Synchronization source (SSRC): The source of a stream of RTP
      packets, identified by a 32-bit numeric SSRC identifier carried in
      the RTP header so as not to be dependent upon the network address.
      All packets from a synchronization source form part of the same
      timing and sequence number space, so a receiver groups packets by
      synchronization source for playback.  Examples of synchronization
      sources include the sender of a stream of packets derived from a
      signal source such as a microphone or a camera, or an RTP mixer
      (see below).  A synchronization source may change its data format,
      e.g., audio encoding, over time.  The SSRC identifier is a
      randomly chosen value meant to be globally unique within a
```

这段在说什么：SSRC 是一条 RTP 包流的来源标识，32 位，放在 RTP 头里，不依赖网络地址。同一个 SSRC 的所有包共用一套时间和序号空间，接收方按 SSRC 把包分组去播放。SSRC 是随机选的，要在一个 RTP 会话里全局唯一。和 TCP 的对照：TCP 里包要分清是给哪条连接的，RTP 里这件事由 RTP 头里的 SSRC 来做，并且规范要求它不依赖网络地址。

## 2 RTP 下面用什么传输，为什么

结论：规范例子里 RTP 放在 UDP 之上，整个 RTP 头加数据装在一个 UDP 包里。"实时数据宁可丢也不能晚"这句话，这几份规范里没有逐字这样写的原话。最接近的原话在 `rfc/rfc8836.txt` 第 1 节（数据生成和消费都是实时的，晚到的数据通常没用，可以容忍一些丢包），以及 `rfc/rfc4588.txt` 第 1 节（会议类应用的端到端延迟要在几百毫秒以内，这通常排除了重发）。

规范 `rfc/rfc3550.txt:177-183`：

```
   This memorandum specifies the real-time transport protocol (RTP),
   which provides end-to-end delivery services for data with real-time
   characteristics, such as interactive audio and video.  Those services
   include payload type identification, sequence numbering, timestamping
   and delivery monitoring.  Applications typically run RTP on top of
   UDP to make use of its multiplexing and checksum services; both
   protocols contribute parts of the transport protocol functionality.
```

这段在说什么：应用通常把 RTP 放在 UDP 上，用的是 UDP 的复用和校验和两项服务。RTP 和 UDP 各提供一部分传输层功能。

规范 `rfc/rfc3550.txt:301-309`：

```
   The audio conferencing application used by each conference
   participant sends audio data in small chunks of, say, 20 ms duration.
   Each chunk of audio data is preceded by an RTP header; RTP header and
   data are in turn contained in a UDP packet.  The RTP header indicates
   what type of audio encoding (such as PCM, ADPCM or LPC) is contained
   in each packet so that senders can change the encoding during a
   conference, for example, to accommodate a new participant that is
   connected through a low-bandwidth link or react to indications of
   network congestion.
```

这段在说什么：例子里音频会议每 20 毫秒发一小块音频，每块前面加 RTP 头，RTP 头和数据一起装在一个 UDP 包里。RTP 头里有编码类型，所以发送方可以在会议中途换编码，比如为了照顾低带宽的新参会者，或者对拥塞作出反应。

规范 `rfc/rfc3550.txt:311-320`：

```
   The Internet, like other packet networks, occasionally loses and
   reorders packets and delays them by variable amounts of time.  To
   cope with these impairments, the RTP header contains timing
   information and a sequence number that allow the receivers to
   reconstruct the timing produced by the source, so that in this
   example, chunks of audio are contiguously played out the speaker
   every 20 ms.  This timing reconstruction is performed separately for
   each source of RTP packets in the conference.  The sequence number
   can also be used by the receiver to estimate how many packets are
   being lost.
```

这段在说什么：规范直接承认互联网会丢包、会乱序、会让包延迟不等。RTP 头里的时间信息和序号让接收方还原发送方的时间安排，使音频块每 20 毫秒连续播出。序号还可以用来估计丢了多少包。注意这里的做法是"还原时间安排并估计丢包"，没有写"把丢的包补回来"。

规范 `rfc/rfc8888.txt:81-90`：

```
   For interactive real-time traffic, such as video conferencing flows,
   the typical protocol choice is the Real-time Transport Protocol (RTP)
   [RFC3550] running over the User Datagram Protocol (UDP).  RTP does
   not provide any guarantee of Quality of Service (QoS), reliability,
   or timely delivery, and expects the underlying transport protocol to
   do so.  UDP alone certainly does not meet that expectation.  However,
   the RTP Control Protocol (RTCP) [RFC3550] provides a mechanism by
   which the receiver of an RTP flow can periodically send transport and
   media quality metrics to the sender of that RTP flow.  This
   information can be used by the sender to perform congestion control.
```

这段在说什么：视频会议这类交互式实时流量，通常的选择是 RTP 跑在 UDP 上。RTP 不提供服务质量、可靠性或及时送达的保证，期待下层来做，而 UDP 单独做不到。RTCP 则提供一种办法，让接收方定期向发送方报告传输和媒体质量，发送方可以据此做拥塞控制。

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

这段在说什么：和传文件、网页、非交互的流媒体不同，实时交互媒体要在很短的时间窗口内（端到端不超过几百毫秒）连续提供数据。数据源可以在较宽范围内调整发多少，但也可能受应用限制，不一定总有数据可发。它们可以容忍一些丢包，但因为数据是实时产生的，不能提前发"将来"的数据，又因为是实时消费的，晚到的数据通常没有用。这是后面"丢了的包多数不重发"的依据：多出来的那条硬条件是数据有最后期限。

规范 `rfc/rfc4588.txt:127-135`：

```
   When choosing a repair technique for a particular application, the
   tolerable latency of the application has to be taken into account.
   In the case of multimedia conferencing, the end-to-end delay has to
   be at most a few hundred milliseconds in order to guarantee
   interactivity, which usually excludes the use of retransmission.

   With sufficient latency, the efficiency of the repair scheme can be
   increased.  The sender may use the receiver feedback in order to
   react to losses before their playout time at the receiver.
```

这段在说什么：选修复手段时要考虑应用能容忍的延迟。多媒体会议的端到端延迟最多几百毫秒才能保证交互，这通常排除了重发。如果延迟允许更长，发送方可以根据接收方的反馈，在这个包的播放时刻之前就对丢包作出反应。

## 3 接收方怎么把收到的情况告诉发送方：RTCP 接收报告

结论：RTCP 的接收报告（RR，发送方发的是 SR，里面同样带这些项）里每个被报告的来源有一个报告块，里面有：丢包比例、累计丢包数、收到的最大序号（扩展到 32 位）、到达间隔抖动、上一个发送报告的时间戳和距离它多久。它是周期性的统计汇总，不是对每个包的确认。报告的间隔按 RTCP 带宽份额算，推荐 RTCP 占会话带宽的 5%，最短间隔推荐 5 秒（可以按带宽缩小）。

报告块里的各项：

规范 `rfc/rfc3550.txt:2139-2152`：

```
   fraction lost: 8 bits
      The fraction of RTP data packets from source SSRC_n lost since the
      previous SR or RR packet was sent, expressed as a fixed point
      number with the binary point at the left edge of the field.  (That
      is equivalent to taking the integer part after multiplying the
      loss fraction by 256.)  This fraction is defined to be the number
      of packets lost divided by the number of packets expected, as
      defined in the next paragraph.  An implementation is shown in
      Appendix A.3.  If the loss is negative due to duplicates, the
      fraction lost is set to zero.  Note that a receiver cannot tell
      whether any packets were lost after the last one received, and
      that there will be no reception report block issued for a source
      if all packets from that source sent during the last reporting
      interval have been lost.
```

这段在说什么：丢包比例是 8 位定点数：上一个 SR 或 RR 发出以来，丢的包数除以应当收到的包数，再乘 256 取整。如果因为重复包出现负数，就当零。规范还特别说明：接收方不可能知道最后一个收到的包之后有没有丢包；如果上一个间隔里这个来源的包全丢了，这个来源就没有报告块。

规范 `rfc/rfc3550.txt:2154-2164`：

```
   cumulative number of packets lost: 24 bits
      The total number of RTP data packets from source SSRC_n that have
      been lost since the beginning of reception.  This number is
      defined to be the number of packets expected less the number of
      packets actually received, where the number of packets received
      includes any which are late or duplicates.  Thus, packets that
      arrive late are not counted as lost, and the loss may be negative
      if there are duplicates.  The number of packets expected is
      defined to be the extended last sequence number received, as
      defined next, less the initial sequence number received.  This may
      be calculated as shown in Appendix A.3.
```

这段在说什么：累计丢包数是 24 位，是"应当收到的包数"减去"实际收到的包数"，其中实际收到的包数把晚到的和重复的也算在内。所以晚到的包不算丢，丢包数还可能是负数。应当收到的包数就是扩展后的最高序号减去起始序号。

规范 `rfc/rfc3550.txt:2166-2173`：

```
   extended highest sequence number received: 32 bits
      The low 16 bits contain the highest sequence number received in an
      RTP data packet from source SSRC_n, and the most significant 16
      bits extend that sequence number with the corresponding count of
      sequence number cycles, which may be maintained according to the
      algorithm in Appendix A.1.  Note that different receivers within
      the same session will generate different extensions to the
      sequence number if their start times differ significantly.
```

这段在说什么：收到的最大序号共 32 位，低 16 位是 RTP 头里序号的最大值，高 16 位记序号绕了几圈。不同接收方起始时间差得远的话，高 16 位的值会不同。

规范 `rfc/rfc3550.txt:2221-2231`：

```
   last SR timestamp (LSR): 32 bits
      The middle 32 bits out of 64 in the NTP timestamp (as explained in
      Section 4) received as part of the most recent RTCP sender report
      (SR) packet from source SSRC_n.  If no SR has been received yet,
      the field is set to zero.

   delay since last SR (DLSR): 32 bits
      The delay, expressed in units of 1/65536 seconds, between
      receiving the last SR packet from source SSRC_n and sending this
      reception report block.  If no SR packet has been received yet
      from SSRC_n, the DLSR field is set to zero.
```

这段在说什么：LSR 是最近一次收到的发送方报告里 NTP 时间戳的中间 32 位，DLSR 是收到那个发送方报告到发出这份接收报告之间隔了多久，单位 1/65536 秒。没收到过 SR 就都填零。

规范 `rfc/rfc3550.txt:2233-2238`：

```
      Let SSRC_r denote the receiver issuing this receiver report.
      Source SSRC_n can compute the round-trip propagation delay to
      SSRC_r by recording the time A when this reception report block is
      received.  It calculates the total round-trip time A-LSR using the
      last SR timestamp (LSR) field, and then subtracting this field to
      leave the round-trip propagation delay as (A - LSR - DLSR).  This
```

这段在说什么：发送方记下收到这个报告块的时间 A，往返时间就是 A 减 LSR 再减 DLSR。这是 RTP 这一套里测往返时间的办法，不需要每个包带时间。

和 TCP 每个包都确认比：

规范 `rfc/rfc3550.txt:2384-2393`：

```
   Cumulative counts are used in both the sender information and
   receiver report blocks so that differences may be calculated between
   any two reports to make measurements over both short and long time
   periods, and to provide resilience against the loss of a report.  The
   difference between the last two reports received can be used to
   estimate the recent quality of the distribution.  The NTP timestamp
   is included so that rates may be calculated from these differences
   over the interval between two reports.  Since that timestamp is
   independent of the clock rate for the data encoding, it is possible
   to implement encoding- and profile-independent quality monitors.
```

这段在说什么：报告里用的是累计数，所以任意两份报告相减，就能得到这段时间内的数，长短时段都行，而且某一份报告丢了也不要紧，下一份还是能和更早的那份相减。这和 TCP 不同：TCP 每个包都确认，发送方据此决定哪些数据可以丢掉底稿、哪些要重发；RTCP 报告只是统计，没有"哪个包没收到"的明细，发送方从中读不出该重发哪一个。逐包的明细要靠后面第 5、6 节的 NACK 和 `rfc/rfc8888.txt` 的反馈报告。

报告多久发一次：

规范 `rfc/rfc3550.txt:1351-1360`：

```
   The control traffic should be limited to a small and known fraction
   of the session bandwidth: small so that the primary function of the
   transport protocol to carry data is not impaired; known so that the
   control traffic can be included in the bandwidth specification given
   to a resource reservation protocol, and so that each participant can
   independently calculate its share.  The control traffic bandwidth is
   in addition to the session bandwidth for the data traffic.  It is
   RECOMMENDED that the fraction of the session bandwidth added for RTCP
   be fixed at 5%.  It is also RECOMMENDED that 1/4 of the RTCP
   bandwidth be dedicated to participants that are sending data so that
```

这段在说什么：控制流量要限制在会话带宽的一个小而已知的份额内。推荐加给 RTCP 的份额固定为会话带宽的 5%，并推荐其中四分之一给发数据的参与者。

规范 `rfc/rfc3550.txt:1631-1643`：

```
   1. If the number of senders is less than or equal to 25% of the
      membership (members), the interval depends on whether the
      participant is a sender or not (based on the value of we_sent).
      If the participant is a sender (we_sent true), the constant C is
      set to the average RTCP packet size (avg_rtcp_size) divided by 25%
      of the RTCP bandwidth (rtcp_bw), and the constant n is set to the
      number of senders.  If we_sent is not true, the constant C is set
      to the average RTCP packet size divided by 75% of the RTCP
      bandwidth.  The constant n is set to the number of receivers
      (members - senders).  If the number of senders is greater than
      25%, senders and receivers are treated together.  The constant C
      is set to the average RTCP packet size divided by the total RTCP
      bandwidth and n is set to the total number of members.  As stated
```

这段在说什么：间隔的算法第一步：发送者占成员数不超过 25% 时，发送者按 RTCP 带宽的 25% 来分，接收者按 75% 来分；常数 C 是平均 RTCP 包长除以各自份额的带宽；n 是该类参与者的人数。发送者超过 25% 时大家一起按全部带宽平分。

规范 `rfc/rfc3550.txt:1652-1659`：

```
   2. If the participant has not yet sent an RTCP packet (the variable
      initial is true), the constant Tmin is set to 2.5 seconds, else it
      is set to 5 seconds.

   3. The deterministic calculated interval Td is set to max(Tmin, n*C).

   4. The calculated interval T is set to a number uniformly distributed
      between 0.5 and 1.5 times the deterministic calculated interval.
```

这段在说什么：Tmin 在还没发过 RTCP 包时是 2.5 秒，之后是 5 秒。计算间隔 Td 取 Tmin 和 n 乘 C 中较大的那个，再在它的 0.5 到 1.5 倍之间均匀取随机数。人越多间隔越长，但不会低于 Tmin。

规范 `rfc/rfc3550.txt:1407-1420`：

```
   The calculated interval between transmissions of compound RTCP
   packets SHOULD also have a lower bound to avoid having bursts of
   packets exceed the allowed bandwidth when the number of participants
   is small and the traffic isn't smoothed according to the law of large
   numbers.  It also keeps the report interval from becoming too small
   during transient outages like a network partition such that
   adaptation is delayed when the partition heals.  At application
   startup, a delay SHOULD be imposed before the first compound RTCP
   packet is sent to allow time for RTCP packets to be received from
   other participants so the report interval will converge to the
   correct value more quickly.  This delay MAY be set to half the
   minimum interval to allow quicker notification that the new
   participant is present.  The RECOMMENDED value for a fixed minimum
   interval is 5 seconds.
```

这段在说什么：间隔要有下限，避免参与者少时包扎堆超出带宽，也避免网络分区期间间隔变得太小。推荐的固定最小间隔是 5 秒。

规范 `rfc/rfc3550.txt:1440-1442`：

```
   o  The RECOMMENDED value for the reduced minimum in seconds is 360
      divided by the session bandwidth in kilobits/second.  This minimum
      is smaller than 5 seconds for bandwidths greater than 72 kb/s.
```

这段在说什么：实现可以把最小间隔缩小，推荐的缩小值是 360 除以会话带宽（千比特每秒），带宽大于 72 kb/s 时小于 5 秒。

另外 `rfc/rfc4585.txt` 的 AVPF 配置文件把"5 秒最小间隔"取消了：

规范 `rfc/rfc4585.txt:465-472`：

```
   The modified RTCP transmission algorithm can be outlined as follows:
   As long as no FB messages have to be conveyed, compound RTCP packets
   are sent following the rules of RTP [1] -- except that the five-
   second minimum interval between RTCP reports is not enforced.  Hence,
   the interval between RTCP reports is only derived from the average
   RTCP packet size and the RTCP bandwidth share available to the
   RTP/RTCP entity.  Optionally, a minimum interval between Regular RTCP
   packets may be enforced.
```

这段在说什么：没有反馈消息要发的时候，RTCP 复合包按 RTP 规范的规则发，但不强制 5 秒的最小间隔，间隔只由平均 RTCP 包长和 RTCP 带宽份额决定，可以另外设一个常规 RTCP 包之间的最小间隔。出了事需要反馈时，接收方可以提前发。

## 4 抖动怎么量，量出来给谁用

结论：抖动按 RTP 时间戳和到达时刻之差的变化量算，每收到一个数据包更新一次，用 1/16 的系数做平滑；每次发接收报告时取当前值放进报告块。算出来的值在报告里给发送方、其他接收方和第三方监测者看，规范说它用来对比，不要当作精确的数。

规范 `rfc/rfc3550.txt:2175-2183`：

```
   interarrival jitter: 32 bits
      An estimate of the statistical variance of the RTP data packet
      interarrival time, measured in timestamp units and expressed as an
      unsigned integer.  The interarrival jitter J is defined to be the
      mean deviation (smoothed absolute value) of the difference D in
      packet spacing at the receiver compared to the sender for a pair
      of packets.  As shown in the equation below, this is equivalent to
      the difference in the "relative transit time" for the two packets;

```

这段在说什么：到达间隔抖动是 32 位，单位是时间戳单位，是数据包到达间隔的统计方差的估计，定义为包间距在接收端和发送端之间的差 D 的平均偏差（平滑后的绝对值）。它等于两个包的"相对传输时间"之差，相对传输时间是包的 RTP 时间戳和接收方到达时的时钟之差。

规范 `rfc/rfc3550.txt:2195-2209`：

```
      If Si is the RTP timestamp from packet i, and Ri is the time of
      arrival in RTP timestamp units for packet i, then for two packets
      i and j, D may be expressed as

         D(i,j) = (Rj - Ri) - (Sj - Si) = (Rj - Sj) - (Ri - Si)

      The interarrival jitter SHOULD be calculated continuously as each
      data packet i is received from source SSRC_n, using this
      difference D for that packet and the previous packet i-1 in order
      of arrival (not necessarily in sequence), according to the formula

         J(i) = J(i-1) + (|D(i-1,i)| - J(i-1))/16

      Whenever a reception report is issued, the current value of J is
      sampled.
```

这段在说什么：D(i,j) 是两个包到达时间之差减去时间戳之差。每收到一个数据包就用上一个包和这个包算 D，然后 J(i) = J(i-1) + (|D(i-1,i)| - J(i-1))/16。每次发报告时取当前的 J。这里的顺序是到达顺序，不一定是序号顺序。

规范 `rfc/rfc3550.txt:5217-5233`：

```
   The code fragments below implement the algorithm given in Section
   6.4.1 for calculating an estimate of the statistical variance of the
   RTP data interarrival time to be inserted in the interarrival jitter
   field of reception reports.  The inputs are r->ts, the timestamp from
   the incoming packet, and arrival, the current time in the same units.
   Here s points to state for the source; s->transit holds the relative
   transit time for the previous packet, and s->jitter holds the
   estimated jitter.  The jitter field of the reception report is
   measured in timestamp units and expressed as an unsigned integer, but
   the jitter estimate is kept in a floating point.  As each data packet
   arrives, the jitter estimate is updated:

      int transit = arrival - r->ts;
      int d = transit - s->transit;
      s->transit = transit;
      if (d < 0) d = -d;
      s->jitter += (1./16.) * ((double)d - s->jitter);
```

这段在说什么：附录 A.8 给出的代码：transit 是到达时刻减去包里的时间戳；d 是这次的 transit 与上次的 transit 之差；取绝对值后用 1/16 的系数更新 jitter。到达时刻要换算成和时间戳同样的单位。

规范 `rfc/rfc3550.txt:2436-2446`：

```
   The interarrival jitter field provides a second short-term measure of
   network congestion.  Packet loss tracks persistent congestion while
   the jitter measure tracks transient congestion.  The jitter measure
   may indicate congestion before it leads to packet loss.  The
   interarrival jitter field is only a snapshot of the jitter at the
   time of a report and is not intended to be taken quantitatively.
   Rather, it is intended for comparison across a number of reports from
   one receiver over time or from multiple receivers, e.g., within a
   single network, at the same time.  To allow comparison across
   receivers, it is important the the jitter be calculated according to
   the same formula by all receivers.
```

这段在说什么：抖动字段是网络拥塞的第二种短期度量。丢包反映的是持续的拥塞，抖动反映的是短暂的拥塞，并且可能在拥塞造成丢包之前就先有变化。它只是报告时刻的一个快照，不用来做精确数值，用来对比同一接收方不同时间的报告，或同一网络里多个接收方同一时间的报告。为了能对比，所有接收方必须用同一个公式。

规范 `rfc/rfc3550.txt:2375-2382`：

```
   It is expected that reception quality feedback will be useful not
   only for the sender but also for other receivers and third-party
   monitors.  The sender may modify its transmissions based on the
   feedback; receivers can determine whether problems are local,
   regional or global; network managers may use profile-independent
   monitors that receive only the RTCP packets and not the corresponding
   RTP data packets to evaluate the performance of their networks for
   multicast distribution.
```

这段在说什么：接收质量反馈不只给发送方用，也给其他接收方和第三方监测者用。发送方可以根据反馈调整发送，接收方可以判断问题在本地还是全局，网络管理员可以用只收 RTCP 的监测器评估网络。

## 5 可以重发吗：NACK 和重发格式

结论：可以，但全是可选的，而且要看赶不赶得上。RTP 自己没有及时反馈的机制，AVPF 补上了"提前发"的反馈和 NACK。NACK 只说"哪几个序号没收到"，发送方可以忽略。RTX 格式（`rfc/rfc4588.txt`）规定重发的包放在另一个流里，带上原包的序号，规范明确说这样做的好处之一是没有 TCP 那样的队头阻塞。是否值得重发，规范要求考虑"重发的包到的时候还有没有用"。

RTP 自己没有及时反馈：

规范 `rfc/rfc4585.txt:121-134`：

```
   Real-time media streams that use RTP are, to some degree, resilient
   against packet losses.  RTP [1] provides all the necessary mechanisms
   to restore ordering and timing present at the sender to properly
   reproduce a media stream at a recipient.  RTP also provides
   continuous feedback about the overall reception quality from all
   receivers -- thereby allowing the sender(s) in the mid-term (in the
   order of several seconds to minutes) to adapt their coding scheme and
   transmission behavior to the observed network quality of service
   (QoS).  However, except for a few payload-specific mechanisms [6],
   RTP makes no provision for timely feedback that would allow a sender
   to repair the media stream immediately: through retransmissions,
   retroactive Forward Error Correction (FEC) control, or media-specific
   mechanisms for some video codecs, such as reference picture
   selection.
```

这段在说什么：实时媒体在一定程度上能承受丢包。RTP 有恢复次序和时间的全部机制，也提供持续的整体接收质量反馈，发送方可以在几秒到几分钟的中期尺度上调整编码和发送方式。但除了少数和载荷相关的机制，RTP 没有提供让发送方立刻修复流的及时反馈（重发、追溯的前向纠错、某些视频编码的参考帧选择等）。

规范 `rfc/rfc4585.txt:136-145`：

```
   Current mechanisms available with RTP to improve error resilience
   include audio redundancy coding [13], video redundancy coding [14],
   RTP-level FEC [11], and general considerations on more robust media
   streams transmission [12].  These mechanisms may be applied
   proactively (thereby increasing the bandwidth of a given media
   stream).  Alternatively, in sufficiently small groups with small
   round-trip times (RTTs), the senders may perform repair on-demand,
   using the above mechanisms and/or media-encoding-specific approaches.
   Note that "small group" and "sufficiently small RTT" are both highly
   application dependent.
```

这段在说什么：现有提升抗错能力的办法有音频冗余编码、视频冗余编码、RTP 层前向纠错等，可以事先多发（占更多带宽）。另一种是在足够小的组、往返时间足够小时，发送方按需修复。"小组"和"足够小的往返时间"都取决于应用。

NACK 本身：

规范 `rfc/rfc4585.txt:1880-1886`：

```
   The Generic NACK is used to indicate the loss of one or more RTP
   packets.  The lost packet(s) are identified by the means of a packet
   identifier and a bit mask.

   Generic NACK feedback SHOULD NOT be used if the underlying transport
   protocol is capable of providing similar feedback information to the
   sender (as may be the case, e.g., with DCCP).
```

这段在说什么：通用 NACK 用来说一个或多个 RTP 包丢了，用包标识加位掩码来指出丢的包。如果下层传输本身能给出类似反馈（例如 DCCP），就不应该再用通用 NACK。

规范 `rfc/rfc4585.txt:1899-1901`：

```
   Packet ID (PID): 16 bits
      The PID field is used to specify a lost packet.  The PID field
      refers to the RTP sequence number of the lost packet.
```

这段在说什么：PID 字段指丢掉的那个包，指的是它的 RTP 序号。

规范 `rfc/rfc4585.txt:1911-1926`：

```
   bitmask of following lost packets (BLP): 16 bits
      The BLP allows for reporting losses of any of the 16 RTP packets
      immediately following the RTP packet indicated by the PID.  The
      BLP's definition is identical to that given in [6].  Denoting the
      BLP's least significant bit as bit 1, and its most significant bit
      as bit 16, then bit i of the bit mask is set to 1 if the receiver
      has not received RTP packet number (PID+i) (modulo 2^16) and
      indicates this packet is lost; bit i is set to 0 otherwise.  Note
      that the sender MUST NOT assume that a receiver has received a
      packet because its bit mask was set to 0.  For example, the least
      significant bit of the BLP would be set to 1 if the packet
      corresponding to the PID and the following packet have been lost.
      However, the sender cannot infer that packets PID+2 through PID+16
      have been received simply because bits 2 through 15 of the BLP are
      0; all the sender knows is that the receiver has not reported them
      as lost at this time.
```

这段在说什么：BLP 是 16 位位图，说明 PID 后面紧跟着的 16 个包有没有丢，位为 1 表示接收方没收到。发送方不能因为某位是 0 就认为接收方收到了，只能认为"接收方还没有把它报为丢失"。这一点说明 NACK 只给"丢了什么"，不是对"收到了什么"的确认。

反馈要在多久内到才有用：

规范 `rfc/rfc4585.txt:644-647`：

```
   h) Let T_max_fb_delay be the upper bound within which feedback to an
      event needs to be reported back to the sender to be useful at all.
      This value is application specific, and no values are defined in
      this document.
```

这段在说什么：规范定义了 T_max_fb_delay：针对某个事件的反馈，必须在这个上界之内报回发送方才有用。这个值取决于应用，这份规范里没有给具体数字。

规范 `rfc/rfc4585.txt:881-886`：

```
          1.  If tn - t0 < T_max_fb_delay, then the feedback could still
              be useful for the sender, despite the late reporting.
              Hence, R MAY create an RTCP FB message to be included in
              the Regular RTCP packet for transmission at tn.

          2.  Otherwise, R MUST discard the RTCP FB message.
```

这段在说什么：如果不能马上发提前反馈，就看下一个常规 RTCP 包的发送时刻 tn。tn 减去事件发生时刻 t0 小于 T_max_fb_delay，则反馈还有用，可以放进常规包里发；否则接收方必须丢掉这条反馈消息。

规范 `rfc/rfc4585.txt:1196-1199`：

```
   1) An application has to decide whether -- for the current ratio of
      packet rate with the associated (application-specific) maximum
      feedback delay and the currently observed round-trip time (if
      available) -- feedback mechanisms can be applied at all.
```

这段在说什么：应用首先要判断，按当前的包速率配上应用能接受的最大反馈延迟，再看目前观测到的往返时间，反馈机制到底能不能用。

发送方可以忽略：

规范 `rfc/rfc4585.txt:1298-1302`：

```
   If no "rtcp-fb" attribute is specified, the RTP receivers MAY send
   feedback using other suitable RTCP feedback packets as defined for
   the respective media type.  The RTP receivers MUST NOT rely on the
   RTP senders reacting to any of the FB messages.  The RTP sender MAY
   choose to ignore some feedback messages.
```

这段在说什么：接收方可以发反馈，但不能指望发送方一定响应，发送方可以忽略其中一些反馈消息。

规范 `rfc/rfc8834.txt:889-898`：

```
   RTP packet stream senders are REQUIRED to understand the generic NACK
   message defined in Section 6.2.1 of [RFC4585], but they MAY choose to
   ignore some or all of this feedback (following Section 4.2 of
   [RFC4585]).  Receivers MAY send NACKs for missing RTP packets.
   Guidelines on when to send NACKs are provided in [RFC4585].  It is
   not expected that a receiver will send a NACK for every lost RTP
   packet; rather, it needs to consider the cost of sending NACK
   feedback and the importance of the lost packet to make an informed
   decision on whether it is worth telling the sender about a packet-
   loss event.
```

这段在说什么：WebRTC 里，发送方必须看得懂通用 NACK，但可以选择忽略部分或全部。接收方可以对丢失的包发 NACK，规范不期望每个丢包都发 NACK，要权衡发 NACK 的代价和丢包的重要性再决定。

规范 `rfc/rfc8834.txt:900-915`：

```
   The RTP retransmission payload format [RFC4588] offers the ability to
   retransmit lost packets based on NACK feedback.  Retransmission needs
   to be used with care in interactive real-time applications to ensure
   that the retransmitted packet arrives in time to be useful, but it
   can be effective in environments with relatively low network RTT.
   (An RTP sender can estimate the RTT to the receivers using the
   information in RTCP SR and RR packets, as described at the end of
   Section 6.4.1 of [RFC3550]).  The use of retransmissions can also
   increase the forward RTP bandwidth and can potentially cause
   increased packet loss if the original packet loss was caused by
   network congestion.  Note, however, that retransmission of an
   important lost packet to repair decoder state can have lower cost
   than sending a full intra frame.  It is not appropriate to blindly
   retransmit RTP packets in response to a NACK.  The importance of lost
   packets and the likelihood of them arriving in time to be useful need
   to be considered before RTP retransmission is used.
```

这段在说什么：RTP 重发格式可以根据 NACK 重发丢包。在交互式实时应用里，重发要小心，保证重发的包到的时候还有用，在往返时间较低的环境里可以有效。重发会增加正向带宽，如果原来的丢包是拥塞造成的，还可能加重丢包。不过重发一个重要的丢包来修复解码器状态，可能比发一整个帧内帧便宜。不应当盲目地对每个 NACK 都重发，要考虑丢的包有多重要、能不能及时到。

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

这段在说什么：接收方必须支持用 SSRC 复用发来的重发包，也可以支持会话复用。发送方在协商好重发格式、并且认为重发有用时，可以发重发包，不需要对每个被 NACK 的包都重发。

重发格式：

规范 `rfc/rfc4588.txt:203-212`：

```
   The use of retransmissions in RTP as a repair method for streaming
   media is appropriate in those scenarios with relaxed delay bounds and
   where full reliability is not a requirement.  More specifically, RTP
   retransmission allows one to trade off reliability vs. delay; i.e.,
   the endpoints may give up retransmitting a lost packet after a given
   buffering time has elapsed.  Unlike TCP, there is thus no head-of-
   line blocking caused by RTP retransmissions.  The implementer should
   be aware that in cases where full reliability is required or higher
   delay and jitter can be tolerated, TCP or other transport options
   should be considered.
```

这段在说什么：重发适合延迟约束宽松、不要求完全可靠的场景。它允许在可靠性和延迟之间权衡：端点可以在过了一段缓冲时间之后放弃重发。和 TCP 不同，RTP 重发不造成队头阻塞。需要完全可靠、或能容忍更高延迟和抖动的话，应当考虑 TCP 或别的传输。

规范 `rfc/rfc4588.txt:244-252`：

```
   One approach may be to retransmit the RTP packet with its original
   sequence number and send original and retransmission packets in the
   same RTP stream.  The retransmission packet would then be identical
   to the original RTP packet, i.e., the same header (and thus same
   sequence number) and the same payload.  However, such an approach is
   not acceptable because it would corrupt the RTCP statistics.  As a
   consequence, requirement 1 would not be met.  Correct RTCP statistics
   require that for every RTP packet within the RTP stream, the sequence
   number be increased by one.
```

这段在说什么：一种做法是用原序号、在同一个流里重发，重发包和原包一模一样。规范说这样不可接受，因为会破坏 RTCP 统计：要让 RTCP 统计正确，流里每个 RTP 包的序号必须加一。

规范 `rfc/rfc4588.txt:254-262`：

```
   Another approach may be to multiplex original RTP packets and
   retransmission packets in the same RTP stream using different payload
   type values.  With such an approach, the original packets and the
   retransmission packets would share the same sequence number space.
   As a result, the RTP receiver would not be able to infer how many and
   which original packets (which sequence numbers) were lost.

   In other words, this approach does not satisfy the sequence number
   preservation requirement (requirement 6).  This in turn implies that
```

这段在说什么：另一种做法是在同一个流里用不同的载荷类型复用原包和重发包，共用序号空间。这样接收方推断不出丢了多少、哪些原包丢了，不满足"序号保留"的要求（接收方能从序号的缺口看出丢了几个包、是哪几个）。

规范 `rfc/rfc4588.txt:270-276`：

```
   Finally, the original and retransmission packets may be sent in two
   separate streams.  These two streams may be multiplexed either by
   sending them in two different sessions , i.e., session-multiplexing,
   or in the same session using different SSRC values, i.e., SSRC-
   multiplexing.  Since original and retransmission packets carry media
   of the same type, the objections in Section 5.2 of RTP [3] to RTP
   multiplexing do not apply in this case.
```

这段在说什么：最后一种做法是把原包和重发包放在两个独立的流里，用两个会话（会话复用）或同一会话里不同 SSRC（SSRC 复用）。两种流里的媒体类型相同，所以 RTP 规范第 5.2 节对复用的反对意见不适用。

规范 `rfc/rfc4588.txt:290-296`：

```
   On the other hand, sending the original and retransmission packets in
   two separate streams does not alone satisfy requirements 1 and 6.
   For this purpose, this document includes the original sequence number
   in the retransmitted packets.

   In this manner, using two separate streams satisfies all the
   requirements listed in this section.
```

这段在说什么：两个独立的流本身还不能同时满足第 1 条（不破坏 RTP 和 RTCP 机制）和第 6 条（序号保留），所以本规范在重发包里带上原包的序号，这样两条要求都满足。

规范 `rfc/rfc4588.txt:380-390`：

```
   For either multiplexing scheme, the sequence number has the standard
   definition; i.e., it MUST be one higher than the sequence number of
   the preceding packet sent in the retransmission stream.

   The retransmission packet timestamp MUST be set to the original
   timestamp, i.e., to the timestamp of the original packet.  As a
   consequence, the initial RTP timestamp for the first packet of the
   retransmission stream is not random but equal to the original
   timestamp of the first packet that is retransmitted.  See the
   Security Considerations section in this document for security
   implications.
```

这段在说什么：重发流自己的序号按标准定义，比上一个重发包加一。重发包的时间戳设为原包的时间戳，所以重发流的第一个包的起始时间戳不是随机的。

规范 `rfc/rfc4588.txt:419-427`：

```
   The payload of the RTP retransmission packet comprises the
   retransmission payload header followed by the payload of the original
   RTP packet.  The length of the retransmission payload header is 2
   octets.  This payload header contains only one field, OSN (original
   sequence number), which MUST be set to the sequence number of the
   associated original RTP packet.  The original RTP packet payload,
   including any possible payload headers specific to the original
   payload type, MUST be placed right after the retransmission payload
   header.
```

这段在说什么：重发包的载荷是 2 字节的重发载荷头，后面跟原包的载荷。头里只有一个字段 OSN（原序号），必须设成原包的序号。

什么时候值得重发：

规范 `rfc/rfc4588.txt:632-637`：

```
   The receiver should generally assess whether the retransmitted packet
   would still be useful at the time it is received.  The timestamp of
   the missing packet can be estimated from the timestamps of packets
   preceding and/or following the sequence number gap caused by the
   missing packet in the original stream.  In most cases, some form of
   linear estimate of the timestamp is good enough.
```

这段在说什么：接收方应当大致判断重发的包到达的时候还有没有用。丢的包的时间戳可以从缺口前后的包的时间戳估计，大多数情况下线性估计就够了。

规范 `rfc/rfc4588.txt:639-646`：

```
   Furthermore, a receiver should compute an estimate of the round-trip
   time (RTT) to the sender.  This can be done, for example, by
   measuring the retransmission delay to receive a retransmission packet
   after a NACK has been sent for that packet.  This estimate may also
   be obtained from past observations, RTCP report round-trip time if
   available, or any other means.  A standard mechanism for the receiver
   to estimate the RTT is specified in "RTP Control Protocol Extended
   Reports (RTCP XR)" [11].
```

这段在说什么：接收方还应当估一下到发送方的往返时间，例如量发出 NACK 到收到重发包的延迟，也可以用过去的观察或 RTCP 报告里的往返时间。规范里没有把这两步比较的公式写出来：它没有写"若估计的到达时刻晚于播放时刻就不要求"这样一条明确的规则，只要求接收方"评估"。

规范 `rfc/rfc4588.txt:648-651`：

```
   The receiver should not send a retransmission request as soon as it
   detects a missing sequence number but should add some extra delay to
   compensate for packet reordering.  This extra delay may, for example,
   be based on past observations of the experienced packet reordering.
```

这段在说什么：接收方不应一发现序号缺口就发重发请求，应当加一点额外延迟，以免把单纯的乱序当成丢失。延迟可以根据过去观察到的乱序情况来定。

规范 `rfc/rfc4588.txt:684-688`：

```
   NACKs MUST be sent only for the original RTP stream.  Otherwise, if a
   receiver wanted to perform multiple retransmissions by sending a NACK
   in the retransmission stream, it would not be able to know the
   original sequence number and a timestamp estimation of the packet it
   requests.
```

这段在说什么：NACK 只能针对原来的 RTP 流发。因为如果在重发流上发 NACK，接收方不知道原序号和估计的时间戳。

## 6 拥塞控制

结论：RTP 自己不带拥塞控制，规范要求每个配置文件（profile）自己定义。`rfc/rfc8836.txt` 对交互式实时媒体的拥塞控制提了要求：延迟尽可能低、和 TCP 流公平且不饿死对方、开始时尽快适应；WebRTC（`rfc/rfc8834.txt`）要求必须实现 RTP 熔断算法，同时必须自己实现拥塞控制，并说明当时没有标准算法。`rfc/rfc8888.txt` 规定了每个包报什么。

规范 `rfc/rfc3550.txt:3740-3749`：

```
   All transport protocols used on the Internet need to address
   congestion control in some way [31].  RTP is not an exception, but
   because the data transported over RTP is often inelastic (generated
   at a fixed or controlled rate), the means to control congestion in
   RTP may be quite different from those for other transport protocols
   such as TCP.  In one sense, inelasticity reduces the risk of
   congestion because the RTP stream will not expand to consume all
   available bandwidth as a TCP stream can.  However, inelasticity also
   means that the RTP stream cannot arbitrarily reduce its load on the
   network to eliminate congestion when it occurs.
```

这段在说什么：所有互联网上用的传输协议都要处理拥塞控制，RTP 也不例外。但因为 RTP 传的数据通常无弹性（按固定或受控的速率产生），控制办法可能和 TCP 差别很大。无弹性一方面降低了拥塞风险（不会像 TCP 那样一直扩张到占满带宽），另一方面意味着 RTP 流不能随意降低自己的负载来消除拥塞。

规范 `rfc/rfc3550.txt:3759-3766`：

```
   Since RTP may be used for a wide variety of applications in many
   different contexts, there is no single congestion control mechanism
   that will work for all.  Therefore, congestion control SHOULD be
   defined in each RTP profile as appropriate.  For some profiles, it
   may be sufficient to include an applicability statement restricting
   the use of that profile to environments where congestion is avoided
   by engineering.  For other profiles, specific methods such as data
   rate adaptation based on RTCP feedback may be required.
```

这段在说什么：没有一种拥塞控制机制适合所有场合，所以拥塞控制应当在每个 RTP 配置文件里按情况定义。有的可以只写一句"限制在通过工程手段避免拥塞的环境里使用"，有的则要求基于 RTCP 反馈做速率调整。

对交互式实时媒体拥塞控制的要求：

规范 `rfc/rfc8836.txt:137-145`：

```
   1.   The congestion control algorithm MUST attempt to provide as-low-
        as-possible-delay transit for interactive real-time traffic
        while still providing a useful amount of bandwidth.  There may
        be lower limits on the amount of bandwidth that is useful, but
        this is largely application specific, and the application may be
        able to modify or remove flows in order to allow some useful
        flows to get enough bandwidth.  For example, although there
        might not be enough bandwidth for low-latency video+audio, there
        could be enough for audio only.
```

这段在说什么：第 1 条要求：拥塞控制算法必须尽力提供尽可能低的传输延迟，同时还要给出有用的带宽。有用带宽的下限由应用决定，应用可以调整或去掉某些流，让有些流得到足够的带宽，例如带宽不够低延迟的视频加音频，但够只传音频。

规范 `rfc/rfc8836.txt:147-151`：

```
        a.  Jitter (variation in the bitrate over short timescales) is
            also relevant, though moderate amounts of jitter will be
            absorbed by jitter buffers.  Transit delay should be
            considered to track the short-term maximums of delay,
            including jitter.
```

这段在说什么：抖动也有关系，但适度的抖动会被抖动缓冲吸收；传输延迟要按短期的最大值来看，包括抖动。

规范 `rfc/rfc8836.txt:158-169`：

```
        c.  The algorithm should be resilient to the effects of events,
            such as routing changes, which may alter or remove
            bottlenecks or change the bandwidth available, especially if
            there is a reduction in available bandwidth or increase in
            observed delay.  It is expected that the mechanism reacts
            quickly to such events to avoid delay buildup.  In the
            context of this memo, a "quick" reaction is on the order of
            a few RTTs, subject to the constraints of the media codec,
            but is likely within a second.  Reaction on the next RTT is
            explicitly not required, since many codecs cannot adapt
            their sending rate that quickly, but at the same time a
            response cannot be arbitrarily delayed.
```

这段在说什么：要能应对路由改变等事件，特别是带宽减少或延迟增加时，要尽快反应以避免延迟积累。这里的"快"是几个往返时间的量级，一般在一秒之内；不要求下一个往返时间就反应，因为很多编码器调整不了那么快，但也不能无限拖延。

规范 `rfc/rfc8836.txt:210-216`：

```
   2.   The algorithm MUST be fair to other flows, both real-time flows
        (such as other instances of itself) and TCP flows, both long-
        lived flows and bursts such as the traffic generated by a
        typical web-browsing session.  Note that "fair" is a rather
        hard-to-define term.  It SHOULD be fair with itself, giving a
        fair share of the bandwidth to multiple flows with similar RTTs,
        and if possible to multiple flows with different RTTs.
```

这段在说什么：第 2 条要求：算法必须对其他流公平，包括其他实时流（比如它自己的其他实例）和 TCP 流，不论是长期的流还是网页浏览那样的突发流。"公平"本身很难定义。

规范 `rfc/rfc8836.txt:227-233`：

```
   3.   The algorithm SHOULD NOT starve competing TCP flows and SHOULD,
        as best as possible, avoid starvation by TCP flows.

        a.  The congestion control should prioritize achieving a useful
            share of the bandwidth depending on the media types and
            total available bandwidth over achieving as-low-as-possible
            transit delay, when these two requirements are in conflict.
```

这段在说什么：第 3 条要求：不应饿死竞争的 TCP 流，也应尽量避免被 TCP 流饿死。如果这条和"传输延迟尽量低"冲突，应当先保证拿到有用的带宽份额。

规范 `rfc/rfc8836.txt:235-238`：

```
   4.   The algorithm SHOULD adapt as quickly as possible to initial
        network conditions at the start of a flow.  This SHOULD occur
        whether the initial bandwidth is above or below the bottleneck
        bandwidth.
```

这段在说什么：第 4 条要求：算法应当尽快适应流开始时的网络状况，不论初始带宽比瓶颈带宽高还是低。

规范 `rfc/rfc8836.txt:240-250`：

```
        a.  The algorithm should allow different modes of adaptation;
            for example, the startup adaptation may be faster than
            adaptation later in a flow.  It should allow for both slow-
            start operation (adapt up) and history-based startup (start
            at a point expected to be at or below channel bandwidth from
            historical information, which may need to adapt down quickly
            if the initial guess is wrong).  Starting too low and/or
            adapting up too slowly can cause a critical point in a
            personal communication to be poor ("Hello!").  Starting too
            high above the available bandwidth causes other problems for
            user experience, so there's a tension here.  Alternative
```

这段在说什么：对起步快慢的细则：允许不同的适应模式，例如启动阶段可以比后期适应得快；既允许慢启动（往上调），也允许按历史信息直接从预期不超过信道带宽的点开始（猜错了要能快速往下调）。起步太低或往上调太慢，会让通话里关键的"你好"这一刻很差；起步太高超过可用带宽也会有别的问题，这里有一种权衡。

规范 `rfc/rfc8836.txt:347-350`：

```
   10.  The algorithm SHOULD sense the unexpected lack of backchannel
        information as a possible indication of a channel-overuse
        problem and react accordingly to avoid burst events causing a
        congestion collapse.
```

这段在说什么：第 10 条要求：算法应当把"意外地没收到反馈"当作可能的信道过载迹象，并作出反应，避免突发事件造成拥塞崩溃。

WebRTC 对实现的要求：

规范 `rfc/rfc8834.txt:954-956`：

```
   flows.  Since the network environment is not predictable or stable,
   WebRTC endpoints MUST ensure that the RTP traffic they generate can
   adapt to match changes in the available network capacity.
```

这段在说什么：网络环境不可预测也不稳定，所以 WebRTC 端点必须保证自己发出的 RTP 流量能随可用网络容量的变化而调整。

规范 `rfc/rfc8834.txt:969-977`：

```
   An effective media congestion control algorithm is therefore an
   essential part of the WebRTC framework.  However, at the time of this
   writing, there is no standard congestion control algorithm that can
   be used for interactive media applications such as WebRTC's flows.
   Some requirements for congestion control algorithms for
   RTCPeerConnections are discussed in [RFC8836].  If a standardized
   congestion control algorithm that satisfies these requirements is
   developed in the future, this memo will need to be updated to mandate
   its use.
```

这段在说什么：有效的媒体拥塞控制算法是 WebRTC 框架的重要部分，但在这份规范写作的时候，没有适用于交互式媒体应用的标准拥塞控制算法。`rfc/rfc8836.txt` 讨论了对它的一些要求。如果将来有了满足这些要求的标准算法，这份规范需要更新来强制使用它。

规范 `rfc/rfc8834.txt:981-991`：

```
   WebRTC endpoints MUST implement the RTP circuit breaker algorithm
   that is described in [RFC8083].  The RTP circuit breaker is designed
   to enable applications to recognize and react to situations of
   extreme network congestion.  However, since the RTP circuit breaker
   might not be triggered until congestion becomes extreme, it cannot be
   considered a substitute for congestion control, and applications MUST
   also implement congestion control to allow them to adapt to changes
   in network capacity.  The congestion control algorithm will have to
   be proprietary until a standardized congestion control algorithm is
   available.  Any future RTP congestion control algorithms are expected
   to operate within the envelope allowed by the circuit breaker.
```

这段在说什么：WebRTC 端点必须实现 `rfc/rfc8083.txt` 描述的 RTP 熔断算法（这份规范没有放进这次的目录，只能说明这里引用了它）。熔断只用来识别并应对极端的网络拥塞，可能到拥塞很严重时才触发，所以不能代替拥塞控制，应用还必须实现拥塞控制来适应网络容量变化。在标准算法出来之前拥塞控制算法只能是自己的（专有的）。

每个包报什么：

规范 `rfc/rfc8888.txt:121-135`：

```
   Based on an analysis of NADA [RFC8698], SCReAM [RFC8298], Google
   Congestion Control [Google-GCC], and Shared Bottleneck Detection
   [RFC8382], the following per-RTP packet congestion control feedback
   information has been determined to be necessary:

   RTP Sequence Number:  The receiver of an RTP flow needs to feed the
      sequence numbers of the received RTP packets back to the sender,
      so the sender can determine which packets were received and which
      were lost.  Packet loss is used as an indication of congestion by
      many congestion control algorithms.

   Packet Arrival Time:  The receiver of an RTP flow needs to feed the
      arrival time of each RTP packet back to the sender.  Packet delay
      and/or delay variation (jitter) is used as a congestion signal by
      some congestion control algorithms.
```

这段在说什么：根据对几种拥塞控制算法的分析，每个 RTP 包需要反馈的信息有：RTP 序号（让发送方知道收到了哪些、丢了哪些，丢包是很多算法的拥塞信号），每个包的到达时间（延迟和抖动是一些算法的拥塞信号），以及用了 ECN 时每个包的 2 位 ECN 标记。

规范 `rfc/rfc8888.txt:212-225`：

```
   Each report block begins with the SSRC of the received RTP stream on
   which it is reporting.  Following this, the report block contains a
   16-bit packet metric block for each RTP packet that has a sequence
   number in the range begin_seq to begin_seq+num_reports inclusive
   (calculated using arithmetic modulo 65536 to account for possible
   sequence number wrap-around).  If the number of 16-bit packet metric
   blocks included in the report block is not a multiple of two, then 16
   bits of zero padding MUST be added after the last packet metric
   block, to align the end of the packet metric blocks with the next
   32-bit boundary.  The value of num_reports MAY be 0, indicating that
   there are no packet metric blocks included for that SSRC.  Each
   report block MUST NOT include more than 16384 packet metric blocks
   (i.e., it MUST NOT report on more than one quarter of the sequence
   number space in a single report).
```

这段在说什么：报告按 SSRC 分块；每个块里，从 begin_seq 到 begin_seq 加 num_reports 之间的每个序号，各有一个 16 位的"单包记录"。一个块最多报 16384 个包，不能一次报超过序号空间的四分之一。

规范 `rfc/rfc8888.txt:227-238`：

```
   The contents of each 16-bit packet metric block comprise the R, ECN,
   and ATO fields as follows:

   Received (R, 1 bit):  A boolean that indicates whether the packet was
      received.  0 indicates that the packet was not yet received and
      the subsequent 15 bits (ECN and ATO) in this 16-bit packet metric
      block are also set to 0 and MUST be ignored.  1 indicates that the
      packet was received and the subsequent bits in the block need to
      be parsed.

   ECN (2 bits):  The echoed ECN mark of the packet.  These bits are set
      to 00 if not received or if ECN is not used.
```

规范 `rfc/rfc8888.txt:240-253`：

```
   Arrival time offset (ATO, 13 bits):  The arrival time of the RTP
      packet at the receiver, as an offset before the time represented
      by the Report Timestamp (RTS) field of this RTCP congestion
      control feedback report.  The ATO field is in units of 1/1024
      seconds (this unit is chosen to give exact offsets from the RTS
      field) so, for example, an ATO value of 512 indicates that the
      corresponding RTP packet arrived exactly half a second before the
      time instant represented by the RTS field.  If the measured value
      is greater than 8189/1024 seconds (the value that would be coded
      as 0x1FFD), the value 0x1FFE MUST be reported to indicate an over-
      range measurement.  If the measurement is unavailable or if the
      arrival time of the RTP packet is after the time represented by
      the RTS field, then an ATO value of 0x1FFF MUST be reported for
      the packet.
```

这段在说什么：单包记录的 16 位是：R（1 位，包是否收到，0 表示还没收到，后面 15 位置 0 并被忽略）、ECN（2 位，回显的 ECN 标记）、ATO（13 位，到达时刻，表示为在报告时间戳 RTS 之前多少个 1/1024 秒；超出范围填 0x1FFE，测不到或到达时刻晚于 RTS 填 0x1FFF）。

规范 `rfc/rfc8888.txt:303-307`：

```
   A report block indicating that certain RTP packets were lost is not
   to be interpreted as a request to retransmit the lost packets.  The
   receiver of such a report might choose to retransmit such packets,
   provided a retransmission payload format has been negotiated, but
   there is no requirement that it do so.
```

这段在说什么：报告里说某些包丢了，不能理解成请求重发。原文这里写的是"收到这种报告的一方可以选择重发，只要协商了重发载荷格式，但并不要求这样做"（原文用词是 receiver，按上下文指的是发送媒体的一方，这是我的判断，不是原文明说的）。

规范 `rfc/rfc8888.txt:334-348`：

```
5.  Response to Loss of Feedback Packets

   Like all RTCP packets, RTCP Congestion Control Feedback Packets might
   be lost.  All RTP congestion control algorithms MUST specify how they
   respond to the loss of feedback packets.

   RTCP packets do not contain a sequence number, so loss of feedback
   packets has to be inferred based on the time since the last feedback
   packet.  If only a single congestion control feedback packet is lost,
   an appropriate response is to assume that the level of congestion has
   remained roughly the same as the previous report.  However, if
   multiple consecutive congestion control feedback packets are lost,
   then the media sender SHOULD rapidly reduce its sending rate as this
   likely indicates a path failure.  The RTP circuit breaker
   specification [RFC8083] provides further guidance.
```

这段在说什么：反馈包本身也可能丢。RTCP 包没有序号，所以丢失只能根据距上一个反馈包过了多久来推断。只丢一个，合适的反应是假设拥塞程度和上一份报告差不多；连续丢好几个，媒体发送方应当迅速降低发送速率，因为这很可能表示路径失效。

规范 `rfc/rfc8888.txt:424-433`：

```
   The primary function of RTCP SR/RR packets is to report statistics on
   the reception of RTP packets.  The reception report blocks sent in
   these packets contain information about observed jitter, fractional
   packet loss, and cumulative packet loss.  It was intended that this
   information could be used to support congestion control algorithms,
   but experience has shown that it is not sufficient for that purpose.
   An efficient congestion control algorithm requires more fine-grained
   information on per-packet reception quality than is provided by SR/RR
   packets to react effectively.  The feedback format defined in this
   memo provides such fine-grained feedback.
```

这段在说什么：SR/RR 的接收报告块里有观察到的抖动、丢包比例和累计丢包数。本来希望这些能用于支持拥塞控制算法，但经验表明不够用，高效的拥塞控制需要比 SR/RR 更细的逐包接收质量信息，这份规范的反馈格式就是提供这个。

## 7 接收端的缓冲

结论：这几份规范里提到接收缓冲，但都是顺带一提，没有一处定义抖动缓冲怎么做、多大、怎么调。提到的几处是：RTP 的时间信息让接收方把包按原来的时间安排连续播出（3550）；抖动会被抖动缓冲吸收（8836）；接收缓冲要能容纳"从采样到发出的延迟变化"（3550）；用了冗余或前向纠错会增加播放延迟（8834）；重发是否来得及，取决于"到播放时刻还有多久"（4588）。

规范 `rfc/rfc3550.txt:2448-2458`：

```
   Because the jitter calculation is based on the RTP timestamp which
   represents the instant when the first data in the packet was sampled,
   any variation in the delay between that sampling instant and the time
   the packet is transmitted will affect the resulting jitter that is
   calculated.  Such a variation in delay would occur for audio packets
   of varying duration.  It will also occur for video encodings because
   the timestamp is the same for all the packets of one frame but those
   packets are not all transmitted at the same time.  The variation in
   delay until transmission does reduce the accuracy of the jitter
   calculation as a measure of the behavior of the network by itself,
   but it is appropriate to include considering that the receiver buffer
```

这段在说什么：抖动的计算基于 RTP 时间戳，而时间戳记的是包里第一份数据被采样的时刻，从采样到真正发出之间的延迟变化会影响算出来的抖动，比如音频包长度不同、视频一帧的多个包不同时发出。这降低了抖动值作为纯网络行为度量的精度，但把它算进去是合适的，因为接收缓冲必须容纳这个变化。

规范 `rfc/rfc3550.txt:311-320`：

```
   The Internet, like other packet networks, occasionally loses and
   reorders packets and delays them by variable amounts of time.  To
   cope with these impairments, the RTP header contains timing
   information and a sequence number that allow the receivers to
   reconstruct the timing produced by the source, so that in this
   example, chunks of audio are contiguously played out the speaker
   every 20 ms.  This timing reconstruction is performed separately for
   each source of RTP packets in the conference.  The sequence number
   can also be used by the receiver to estimate how many packets are
   being lost.
```

这段在说什么：同上文第 2 节，接收方用时间信息和序号还原发送方的时间安排，音频块每 20 毫秒连续播出，每个来源分别做。

规范 `rfc/rfc8836.txt:147-151`：

```
        a.  Jitter (variation in the bitrate over short timescales) is
            also relevant, though moderate amounts of jitter will be
            absorbed by jitter buffers.  Transit delay should be
            considered to track the short-term maximums of delay,
            including jitter.
```

这段在说什么：同上文第 6 节，适度的抖动由抖动缓冲吸收。

规范 `rfc/rfc8834.txt:933-935`：

```
   used with any payload format.  Note that using redundant encoding or
   FEC will lead to increased play-out delay, which needs to be
   considered when choosing FEC schemes and their parameters.
```

这段在说什么：用冗余编码或前向纠错会增加播放延迟（play-out delay），选方案和参数时要考虑这一点。

规范 `rfc/rfc4588.txt:133-135`：

```
   With sufficient latency, the efficiency of the repair scheme can be
   increased.  The sender may use the receiver feedback in order to
   react to losses before their playout time at the receiver.
```

这段在说什么：延迟足够时修复方案的效率可以提高：发送方可以用接收方的反馈，在包的播放时刻之前对丢失作出反应。

和 TCP 接收缓冲区的差别：TCP 的接收缓冲区放的是已经到达、按序拼好、等程序来 read 的字节，上限由接收方自己报给对方。这几份规范里，RTP 接收端缓冲的出口是"播放时刻"，数据要等到它的播放时间才被取走，晚到的数据通常没用（见第 2 节 `rfc/rfc8836.txt:99-101`）。规范没有写"缓冲满了怎么办"，也没有写接收方把缓冲大小告诉发送方的字段，这几份规范里没有。

## 8 对方能收多少：有没有接收窗口

结论：这几份规范里没有相当于 TCP 接收窗口的东西，RTP 流里没有"接收方还能收多少"的逐包字段。最接近的是接收方发给发送方的最大码率请求 TMMBR（出自 `rfc/rfc5104.txt`，这次目录里没有，只能看到 `rfc/rfc8834.txt` 和 `rfc/rfc8888.txt` 对它的转述），以及会话描述里声明的带宽上限。

规范 `rfc/rfc8834.txt:750-765`：

```
5.1.6.  Temporary Maximum Media Stream Bit Rate Request (TMMBR)

   The Temporary Maximum Media Stream Bit Rate Request (TMMBR) feedback
   message is defined in Sections 3.5.4 and 4.2.1 of Codec Control
   Messages [RFC5104].  This request and its corresponding Temporary
   Maximum Media Stream Bit Rate Notification (TMMBN) message [RFC5104]
   are used by a media receiver to inform the sending party that there
   is a current limitation on the amount of bandwidth available to this
   receiver.  There can be various reasons for this: for example, an RTP
   mixer can use this message to limit the media rate of the sender
   being forwarded by the mixer (without doing media transcoding) to fit
   the bottlenecks existing towards the other session participants.
   WebRTC endpoints that are sending media are REQUIRED to implement
   support for TMMBR messages and MUST follow bandwidth limitations set
   by a TMMBR message received for their SSRC.  The sending of TMMBR
   messages is OPTIONAL.
```

这段在说什么：TMMBR 是接收方用来告诉发送方"目前对我（这个接收方）能用的带宽有限制"的消息，原因可以有很多，比如混音器用它限制发送方被转发的码率以适应别的参会者的瓶颈。发送媒体的 WebRTC 端点必须实现 TMMBR，必须遵守收到的限制；发送 TMMBR 是可选的。

规范 `rfc/rfc8834.txt:993-1005`：

```
   The session-establishment signaling will also necessarily establish
   boundaries to which the media bitrate will conform.  The choice of
   media codecs provides upper and lower bounds on the supported
   bitrates that the application can utilize to provide useful quality,
   and the packetization choices that exist.  In addition, the signaling
   channel can establish maximum media bitrate boundaries using, for
   example, the SDP "b=AS:" or "b=CT:" lines and the RTP/AVPF TMMBR
   messages (see Section 5.1.6 of this memo).  Signaled bandwidth
   limitations, such as SDP "b=AS:" or "b=CT:" lines received from the
   peer, MUST be followed when sending RTP packet streams.  A WebRTC
   endpoint receiving media SHOULD signal its bandwidth limitations.
   These limitations have to be based on known bandwidth limitations,
   for example the capacity of the edge links.
```

这段在说什么：会话建立时的信令会划定媒体码率的边界：编码器的上下限、SDP 里的带宽行、TMMBR 消息。从对端收到的带宽限制必须遵守；接收媒体的端点应当声明自己的带宽限制，这些限制应基于已知的带宽限制，例如边缘链路的容量。

规范 `rfc/rfc8888.txt:438-457`：

```
   TMMBR:  The codec control messages for the RTP/AVPF profile [RFC5104]
      include a Temporary Maximum Media Stream Bit Rate Request (TMMBR)
      message.  This is used to convey a temporary maximum bitrate
      limitation from a receiver of RTP packets to their sender.  Even
      though it was not designed to replace congestion control, TMMBR
      has been used as a means to do receiver-based congestion control
      where the session bandwidth is high enough to send frequent TMMBR
      messages, especially when used with non-compound RTCP packets
      [RFC5506].  This approach requires the receiver of the RTP packets
      to monitor their reception, determine the level of congestion, and
      recommend a maximum bitrate suitable for current available
      bandwidth on the path; it also assumes that the RTP sender
      can/will respect that bitrate.  This is the opposite of the
      sender-based congestion control approach suggested in this memo,
      so TMMBR cannot be used to convey the information needed for
      sender-based congestion control.  TMMBR could, however, be viewed
      as a complementary mechanism that can inform the sender of the
      receiver's current view of an acceptable maximum bitrate.
      Mechanisms that convey the receiver's estimate of the maximum
      available bitrate provide similar feedback.
```

这段在说什么：TMMBR 本来不是为替代拥塞控制设计的，但有人用它做接收方主导的拥塞控制：接收方监测接收情况、判断拥塞程度、建议一个适合当前可用带宽的最大码率，并且假设发送方会遵守。这和 `rfc/rfc8888.txt` 本身的发送方主导的做法相反，所以 TMMBR 不能用来传发送方主导的拥塞控制所需要的信息，但可以看作一种补充，告诉发送方接收方眼中可接受的最大码率。

规范 `rfc/rfc3550.txt:411-419`：

```
   Multimedia applications should be able to adjust the transmission
   rate to match the capacity of the receiver or to adapt to network
   congestion.  Many implementations place the responsibility of rate-
   adaptivity at the source.  This does not work well with multicast
   transmission because of the conflicting bandwidth requirements of
   heterogeneous receivers.  The result is often a least-common
   denominator scenario, where the smallest pipe in the network mesh
   dictates the quality and fidelity of the overall live multimedia
   "broadcast".
```

这段在说什么：RTP 规范第 2.4 节提到，多媒体应用应当能够调整发送速率，以匹配接收方的容量或适应网络拥塞。把速率自适应放在源头，在多播下效果不好，因为不同接收方的带宽需求有冲突。这是 RTP 规范里最早说到"接收方容量"的地方，但它说的是码率适应，不是缓冲空间。

和 TCP 的差别：TCP 的接收窗口是每个确认里都带的、按字节计的接收缓冲空闲量，发送方不能超过它。这里的 TMMBR 是可选的、按码率计、临时性的请求，发送端点（WebRTC 里）必须遵守，但不是每个包都带。

## 9 和 TCP 的八条硬条件对一下

| 硬条件 | RTP 加 WebRTC 的反馈和重发怎么对付 | 和 TCP 一样吗 | 出处 |
|---|---|---|---|
| C1·发包带上指纹 | 每个包有 16 位序号，接收方据此发现丢包、恢复次序，也在报告里汇报丢包数。没有"没确认的数据要留底稿、等不到就重发"这条义务：重发是可选的，发送方可以忽略 NACK，不必每个被 NACK 的包都重发。重发包用另一个流或载荷类型，带原序号 | 序号一样；"丢了一定补"不一样 | `rfc/rfc3550.txt:756-759`、`rfc/rfc4585.txt:1298-1302`、`rfc/rfc8834.txt:917-924`、`rfc/rfc4588.txt:290-296` |
| C2·到的次序不保证 | RTP 不阻止乱序，序号和时间戳让接收方还原次序和时间。重发不造成队头阻塞，晚到的包不算丢 | 问题一样；做法不一样：TCP 按序往上交，不到齐就等；这里不等 | `rfc/rfc3550.txt:189-197`、`rfc/rfc3550.txt:2154-2164`、`rfc/rfc4588.txt:206-209` |
| C3·延迟不可预知 | 往返时间由发送报告的 NTP 时间戳和 DLSR 算出；到达间隔抖动随包更新，按 1/16 平滑；接收方还要自己估往返时间决定重发值不值 | 都靠边传边量；TCP 每个包量，这里靠周期性的报告 | `rfc/rfc3550.txt:2233-2238`、`rfc/rfc3550.txt:2195-2209`、`rfc/rfc4588.txt:639-646` |
| C4·对方能收多少只有对方知道 | 这几份规范里没有接收窗口。最接近的是接收方的最大码率请求 TMMBR，以及会话里声明的带宽上限 | 不一样：没有逐包带的空闲量；是可选的码率限制 | `rfc/rfc8834.txt:750-765`、`rfc/rfc8834.txt:993-1005`、`rfc/rfc8888.txt:438-457` |
| C5·路上容量没人报 | 要求发送方自己试和调整：必须实现熔断，必须实现拥塞控制；规范写作时没有标准算法。反馈用 SR/RR 太粗，另定了每个包报到达时间的反馈格式 | 一样：只能发送方自己试；不一样：目标是低延迟，不是尽量占满 | `rfc/rfc8834.txt:955-991`、`rfc/rfc8836.txt:137-145`、`rfc/rfc8888.txt:121-135`、`rfc/rfc3550.txt:3740-3749` |
| C6·两端只能靠包对齐状态 | 靠周期性的 RTCP 报告对齐：累计数加时间戳，报告丢一份不要紧；序号和时间戳的起始值随机。这几份规范里没有摘到类似握手的步骤 | 一样都靠包；这里是周期性统计，不是逐包确认 | `rfc/rfc3550.txt:2384-2393`、`rfc/rfc3550.txt:756-764`、`rfc/rfc8888.txt:340-348` |
| C7·进程不一定在场 | 这几份规范里没有这个问题的对应说明（RTP 通常集成在应用里处理，不是独立的一层）。唯一相关的是提到操作系统的进程中断会让收发时刻的记录不准，要在最后一刻记发送时刻、最早的时机记到达时刻 | 没有对应 | `rfc/rfc3550.txt:231-236`、`rfc/rfc8888.txt:150-159` |
| C8·一台机器上很多程序 | 靠 UDP 端口和 SSRC 分；RTP 和 RTCP 用相邻端口或复用同一个传输流；每个流有 SSRC。公平性有要求：和别的实时流、TCP 流公平，同一瓶颈的多个流应合并考虑 | 一样要分；这里分的办法是端口加包头里的 SSRC | `rfc/rfc3550.txt:3775-3790`、`rfc/rfc8834.txt:469-480`、`rfc/rfc8836.txt:210-216`、`rfc/rfc8836.txt:268-275` |

关于 C1，丢了不补的原因：多出来的那条要求是数据有最后期限。规范原话：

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

这段在说什么：同第 2 节，要在几百毫秒内连续提供数据，晚到的数据通常没有用，所以可以容忍一部分丢包。

规范 `rfc/rfc4588.txt:127-131`：

```
   When choosing a repair technique for a particular application, the
   tolerable latency of the application has to be taken into account.
   In the case of multimedia conferencing, the end-to-end delay has to
   be at most a few hundred milliseconds in order to guarantee
   interactivity, which usually excludes the use of retransmission.
```

这段在说什么：会议类应用的端到端延迟必须在几百毫秒之内才能保证交互，这通常排除了重发。

规范 `rfc/rfc8834.txt:900-904`：

```
   The RTP retransmission payload format [RFC4588] offers the ability to
   retransmit lost packets based on NACK feedback.  Retransmission needs
   to be used with care in interactive real-time applications to ensure
   that the retransmitted packet arrives in time to be useful, but it
   can be effective in environments with relatively low network RTT.
```

这段在说什么：在交互式实时应用里，重发要小心使用，保证重发的包到的时候还有用，在往返时间较低的环境里才有效。

所以对 C1 的处理是：序号保留（发现丢了），NACK 报告（告诉对方丢了什么），重发可选（只在赶得上的时候），不是"没确认就一定重发"。这个因果是我根据上面几段原文总结的：规范没有用一句话同时写出"因为有最后期限，所以不补"，但三份文件的这三处说的是同一件事。

补充一条 TCP 没有的东西：规范还允许不重发，用别的办法补：

规范 `rfc/rfc8834.txt:926-935`：

```
6.2.  Forward Error Correction (FEC)

   The use of Forward Error Correction (FEC) can provide an effective
   protection against some degree of packet loss, at the cost of steady
   bandwidth overhead.  There are several FEC schemes that are defined
   for use with RTP.  Some of these schemes are specific to a particular
   RTP payload format, and others operate across RTP packets and can be
   used with any payload format.  Note that using redundant encoding or
   FEC will lead to increased play-out delay, which needs to be
   considered when choosing FEC schemes and their parameters.
```

这段在说什么：前向纠错用稳定的额外带宽换对一定程度丢包的保护，会增加播放延迟，选方案时要考虑。

## 10 没查清的

1. "实时数据宁可丢也不能晚"这句话在这几份规范里没有逐字的原话，只有第 2 节摘的两处近似的说法。
2. `rfc/rfc4588.txt` 没有写"估计到达时间晚于播放时刻就不重发"的明确规则，只要求接收方评估重发是否仍有用（第 5 节）。
3. T_max_fb_delay 的具体数值，`rfc/rfc4585.txt` 说由应用决定、这份规范里没有给数。
4. RTP 接收端的抖动缓冲怎么做、多大、怎么调，这几份规范里没有。
5. RTCP 的 5 秒最小间隔在 WebRTC 里实际用多少、`rfc/rfc8834.txt` 对 RTCP 报告间隔的具体要求，我没有去读；这里只摘了 RTP 规范本身和 AVPF 的说法。
6. `rfc/rfc8083.txt`（熔断）和 `rfc/rfc5104.txt`（TMMBR 的定义）不在目录里，只能转述 `rfc/rfc8834.txt` 和 `rfc/rfc8888.txt` 里的说法，熔断具体在什么条件下触发，这里没有。
7. 规范有没有写"RTP 的包不要超过路径 MTU"之类的包大小要求，我没有查。
8. 第 6 节摘的 `rfc/rfc8888.txt:303-307` 原文把"收到报告的一方"写成了 receiver，我按上下文理解成发送媒体的一方，这是我的推断。
