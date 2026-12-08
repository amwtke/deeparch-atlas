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
