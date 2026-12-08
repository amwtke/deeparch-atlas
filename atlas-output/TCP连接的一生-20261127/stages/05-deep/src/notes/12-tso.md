# 12 tso：调研记录

## 一句话

在 7.0 里，"一个大容器里装几个包的数据"由 `tcp_tso_segs`（`net/ipv4/tcp_output.c:2255`）回答：它按发送速率和最小往返时间算一个数（`tcp_tso_autosize`），再不超过出口网卡口报的上限（`sk_gso_max_segs`）。每次 `tcp_write_xmit` 开头问一次，之后每发一个容器最多带这么多个包的数据。这次的改法是在不是初始网络命名空间的连接上让它直接返回 1。

改了以后预计：`tcp_sendmsg` 仍然攒出接近 64 KB 的大容器，但 `tcp_write_xmit` 里每个大容器都要被 `tso_fragment` 一个包一个包地切开再发，线上每个包最多 1448 字节，接收方 TCP 被调用的次数涨到原来的 40 多倍，发送方 CPU 变高、吞吐变低。网卡口的 tso / gso 开关关掉时线上看到的包一样大，但切的地方不同（在 `validate_xmit_skb` 里整个 64 KB 一次切完），所以两者线上的包数相同、发送方 CPU 不同。

## 结构

| 结构体 | 字段 | 位置 | 白话 |
|---|---|---|---|
| `struct sock` | `sk_gso_max_size` | `include/net/sock.h:518` | 这条连接最多能造多大的容器，字节。建连接时由出口网卡口的上限减去头部算出 |
| `struct sock` | `sk_gso_max_segs` | `include/net/sock.h:517` | 出口网卡口最多接受一个容器里装几个包的数据 |
| `struct sock` | `sk_gso_type` | `include/net/sock.h:516` | 容器里的包是哪种协议的（TCP 的是 IPv4 TCP 那一类） |
| `struct sock` | `sk_route_caps` | `include/net/sock.h:510` | 出口网卡口的功能位，建连接时抄下来；TCP 连接总会加上软件拆包那一位 |
| `struct sock` | `sk_pacing_rate` | `include/net/sock.h:493` | 估出来的发送速率，字节每秒 |
| `struct sock` | `sk_pacing_shift` | `include/net/sock.h:522` | 速率右移几位当作"一个容器的预算"；初始值 10（`net/core/sock.c:3753`），意思是约 1/1024 秒的量 |
| `struct tcp_sock` | `gso_segs` | `include/linux/tcp.h:212` | `tcp_xmit_size_goal` 缓存的"一个容器放几个 MSS" |
| `struct tcp_skb_cb` | `tcp_gso_segs`、`tcp_gso_size` | `include/net/tcp.h:1068`、`include/net/tcp.h:1069` | 写队列里这个容器装着几个包、每个包多长（`tcp_skb_pcount()`、`tcp_skb_mss()`） |
| `struct skb_shared_info` | `gso_size`、`gso_segs`、`gso_type` | `include/linux/skbuff.h:598`、`:600`、`:606` | 容器交给下层时带的标记：每段多长、一共几段、哪种协议 |
| `struct net_device` | `gso_max_size`、`gso_ipv4_max_size`、`gso_max_segs` | `include/linux/netdevice.h:2127`、`:2128`、`:2129` | 网卡口声明的容器上限（IPv6 用前一个，IPv4 用后一个） |
| `struct tcp_congestion_ops` | `min_tso_segs` | `include/net/tcp.h:1312` | 拥塞算法可以自己定"最少几个包一个容器"，不定就用下一行的开关 |
| `struct netns_ipv4` | `sysctl_tcp_min_tso_segs`、`sysctl_tcp_tso_rtt_log`、`sysctl_tcp_tso_win_divisor` | `include/net/netns/ipv4.h:224`、`:65`、`:64` | 三个开关；默认值在 `net/ipv4/tcp_ipv4.c:3564`（2）、`:3565`（9）、`:3557`（3） |

最小往返时间取自 `tcp_min_rtt()`（`include/net/tcp.h:900`），它读 `tp->rtt_min`。

容器上的标记（发出去的时候从写队列的 `tcp_skb_cb` 抄到 `skb_shared_info`，见 `net/ipv4/tcp_output.c:1682-1683`）：

`include/linux/skbuff.h:598-606`

```c
	unsigned short	gso_size;
	/* Warning: this field is not always filled in (UFO)! */
	unsigned short	gso_segs;
	struct sk_buff	*frag_list;
	union {
		struct skb_shared_hwtstamps hwtstamps;
		struct xsk_tx_metadata_compl xsk_meta;
	};
	unsigned int	gso_type;
```

写队列里记装了几个包的地方：

`include/net/tcp.h:1062-1071`

```c
	union {
		/* Note :
		 * 	  tcp_gso_segs/size are used in write queue only,
		 *	  cf tcp_skb_pcount()/tcp_skb_mss()
		 */
		struct {
			u16	tcp_gso_segs;
			u16	tcp_gso_size;
		};
	};
```

## 主路径

调用链（每个函数带文件:行号，都在 7.0 里核对过）：

1. `write` → `tcp_sendmsg`（`net/ipv4/tcp.c:1460`）→ `tcp_sendmsg_locked`（`net/ipv4/tcp.c:1130`）。里面 `tcp_send_mss`（`net/ipv4/tcp.c:995`）算出 `size_goal`（`tcp_xmit_size_goal`，`net/ipv4/tcp.c:971`），每个新容器最多装 `size_goal` 字节（`net/ipv4/tcp.c:1281`）。
2. `tcp_push`（`net/ipv4/tcp.c:751`）→ `__tcp_push_pending_frames`（`net/ipv4/tcp_output.c:3237`）→ `tcp_write_xmit`（`net/ipv4/tcp_output.c:2966`）。ACK 到达后的发送检查（`tcp_data_snd_check`，`net/ipv4/tcp_input.c:6125`）也会走到 `__tcp_push_pending_frames`（`net/ipv4/tcp_input.c:4173` 一带有调用，没有逐个核对调用者）。
3. `tcp_write_xmit` 开头 `max_segs = tcp_tso_segs(sk, mss_now)`（`net/ipv4/tcp_output.c:2994`）。`tcp_tso_segs`（`net/ipv4/tcp_output.c:2255`）→ `tcp_tso_autosize`（`net/ipv4/tcp_output.c:2235`）。
4. 循环里按顺序过：`tcp_pacing_check`、`tcp_cwnd_test`（`net/ipv4/tcp_output.c:3011`）、把 `cwnd_quota` 压到不超过 `max_segs`（`net/ipv4/tcp_output.c:3019`）、必要时 `tcp_grow_skb` 往里并入后面的容器、`tcp_set_skb_tso_segs`（`net/ipv4/tcp_output.c:1734`）、`tcp_snd_wnd_test`、`tcp_nagle_test` 或 `tcp_tso_should_defer`、`tcp_mss_split_point`（`net/ipv4/tcp_output.c:2269`）、`tso_fragment`（`net/ipv4/tcp_output.c:2379`）、`tcp_small_queue_check`、`tcp_transmit_skb`（`net/ipv4/tcp_output.c:1708`）→ `__tcp_transmit_skb`（`net/ipv4/tcp_output.c:1512`）。
5. `ip_queue_xmit`（`net/ipv4/ip_output.c:546`）→ ……→ `__dev_queue_xmit`（`net/core/dev.c:4760`）。网卡口没有队列的情形里先 `validate_xmit_skb`（调用在 `net/core/dev.c:4844`，定义在 `net/core/dev.c:4019`），再 `dev_hard_start_xmit`（`net/core/dev.c:3894`）→ 网卡驱动的 `ndo_start_xmit`；veth 的是 `veth_xmit`（`drivers/net/veth.c:347`）。
6. 接收一侧：`veth_xmit` → `veth_forward_skb`（`drivers/net/veth.c:320`）→ `__netif_rx`（`drivers/net/veth.c:325`），之后软中断里走到 `tcp_v4_rcv`（`net/ipv4/tcp_ipv4.c:2147`）。中间 router 一侧经过 `ip_forward`（`net/ipv4/ip_forward.c:83`）。

第一段：一个容器里装几个包，怎么算。

`net/ipv4/tcp_output.c:2235-2250`

```c
static u32 tcp_tso_autosize(const struct sock *sk, unsigned int mss_now,
			    int min_tso_segs)
{
	unsigned long bytes;
	u32 r;

	bytes = READ_ONCE(sk->sk_pacing_rate) >> READ_ONCE(sk->sk_pacing_shift);

	r = tcp_min_rtt(tcp_sk(sk)) >> READ_ONCE(sock_net(sk)->ipv4.sysctl_tcp_tso_rtt_log);
	if (r < BITS_PER_TYPE(sk->sk_gso_max_size))
		bytes += sk->sk_gso_max_size >> r;

	bytes = min_t(unsigned long, bytes, sk->sk_gso_max_size);

	return max_t(u32, bytes / mss_now, min_tso_segs);
}
```

白话：先取发送速率右移 `sk_pacing_shift` 位（默认右移 10，约是 1/1024 秒能发的字节数），这是第一部分预算。再看最小往返时间：把微秒数右移 `tcp_tso_rtt_log`（默认 9）位得到 `r`，也就是每 512 微秒 `r` 加 1；只要 `r` 小于 32，就再加上 `sk_gso_max_size >> r`。往返时间越短 `r` 越小，加得越多：不到 512 微秒时 `r` 为 0，加整个 `sk_gso_max_size`。总数不超过 `sk_gso_max_size`，再除以 MSS 得到包数，最少 `min_tso_segs` 个。这么设计的理由写在函数前面的注释里（`net/ipv4/tcp_output.c:2225-2233`）：离得近的对端，丢包很快能补，宁可发大块省 CPU；离得远的，希望大约每毫秒来一个 ACK，容器就小一些。

`net/ipv4/tcp_output.c:2255-2266`

```c
static u32 tcp_tso_segs(struct sock *sk, unsigned int mss_now)
{
	const struct tcp_congestion_ops *ca_ops = inet_csk(sk)->icsk_ca_ops;
	u32 min_tso, tso_segs;

	min_tso = ca_ops->min_tso_segs ?
			ca_ops->min_tso_segs(sk) :
			READ_ONCE(sock_net(sk)->ipv4.sysctl_tcp_min_tso_segs);

	tso_segs = tcp_tso_autosize(sk, mss_now, min_tso);
	return min_t(u32, tso_segs, sk->sk_gso_max_segs);
}
```

白话：拥塞算法有自己的最小值就用它，没有就用开关（默认 2），算出包数，最后不超过网卡口上限 `sk_gso_max_segs`。注意这个上限在 `sk_setup_caps` 里设（见第三段）。

第二段：`tcp_write_xmit` 里用这个数。

`net/ipv4/tcp_output.c:3019-3024`

```c
		cwnd_quota = min(cwnd_quota, max_segs);
		missing_bytes = cwnd_quota * mss_now - skb->len;
		if (missing_bytes > 0)
			tcp_grow_skb(sk, skb, missing_bytes);

		tso_segs = tcp_set_skb_tso_segs(skb, mss_now);
```

白话：这一趟能发的包数 `cwnd_quota` 先被压到不超过 `max_segs`。如果大小还不够这么多个 MSS，把后面容器的数据并进来（`tcp_grow_skb`，`net/ipv4/tcp_output.c:2926`）；已经比这大，`missing_bytes` 是负数，不动。接着 `tcp_set_skb_tso_segs` 按这个容器实际长度重算它装了几个包。

`net/ipv4/tcp_output.c:3043-3051`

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

白话：`limit` 是"这一趟能带走多长"。容器装的包数大于 1 时，`tcp_mss_split_point` 把 `limit` 定成 `cwnd_quota` 个 MSS（见下一段）；容器比 `limit` 长，就用 `tso_fragment` 切开，前半截马上发，后半截留在写队列里下一圈再处理。

第三段：切的两个函数。

`net/ipv4/tcp_output.c:2278-2287`

```c
	window = tcp_wnd_end(tp) - TCP_SKB_CB(skb)->seq;
	max_len = mss_now * max_segs;

	if (likely(max_len <= window && skb != tcp_write_queue_tail(sk)))
		return max_len;

	needed = min(skb->len, window);

	if (max_len <= needed)
		return max_len;
```

白话：`max_len` 是 `cwnd_quota` 个 MSS。只要窗口放得下，并且这个容器不是写队列里最后一个，就按 `max_len` 切；是最后一个（后面还可能有数据并进来）时，先看手头的数据够不够 `max_len`，够就也是 `max_len`。所以 `max_segs = 1` 时 `limit` 就是一个 MSS。

`net/ipv4/tcp_output.c:2412-2421`

```c
	skb_split(skb, buff, len);
	tcp_fragment_tstamp(skb, buff);

	/* Fix up tso_factor for both original and new SKB.  */
	tcp_set_skb_tso_segs(skb, mss_now);
	tcp_set_skb_tso_segs(buff, mss_now);

	/* Link BUFF into the send queue. */
	__skb_header_release(buff);
	tcp_insert_write_queue_after(skb, buff, sk, TCP_FRAG_IN_WRITE_QUEUE);
```

白话：`skb_split` 把容器在 `len` 处断成两个；前一个留在原位马上发，后一个新建的 `buff` 插到写队列里，两个都重算一遍包数。`skb_split`（`net/core/skbuff.c:4222`）按页片段移动，不拷数据，但每切一次要分配一个新的 `sk_buff`、挪一次页片段，并多占一条写队列记录。

第四段：`tcp_sendmsg` 攒大容器时看的是另一个数，不是 `tcp_tso_segs`。

`net/ipv4/tcp.c:980-990`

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

白话：`new_size_goal` 取网卡口上限 `sk_gso_max_size` 和"对方见过的最大窗口的一半"（`tcp_bound_to_half_wnd`，`include/net/tcp.h:811`）里小的那个，再换算成 MSS 的整数倍存在 `tp->gso_segs`。注释说得清楚：这里攒的大小，后面由 `tcp_tso_autosize` 来切。所以改 `tcp_tso_segs` 不影响这里，大容器照样攒出来，之后都要在 `tcp_write_xmit` 里再切一遍。

第五段：大容器的"最后一次切"，两处，都在 `tcp_write_xmit` 之后。

`net/core/dev.c:4036-4045`

```c
	if (netif_needs_gso(skb, features)) {
		struct sk_buff *segs;

		segs = skb_gso_segment(skb, features);
		if (IS_ERR(segs)) {
			goto out_kfree_skb;
		} else if (segs) {
			consume_skb(skb);
			skb = segs;
		}
```

白话：容器交给网卡口之前，如果网卡口不接受这种容器（功能位里没有 TSO），`skb_gso_segment` 在这里把它切成一串小包，调用的是 `tcp_gso_segment`（`net/ipv4/tcp_offload.c:133`）；网卡口接受，就原样交给驱动，让硬件切。这就是"大包最后在哪里拆"：真网卡上由硬件拆；没有硬件支持或者被 `ethtool -K` 关掉时，内核在这里拆。

`net/core/sock.c:2640-2654`

```c
	if (sk->sk_route_caps & NETIF_F_GSO)
		sk->sk_route_caps |= NETIF_F_GSO_SOFTWARE;
	if (unlikely(sk->sk_gso_disabled))
		sk->sk_route_caps &= ~NETIF_F_GSO_MASK;
	if (sk_can_gso(sk)) {
		if (dst->header_len && !xfrm_dst_offload_ok(dst)) {
			sk->sk_route_caps &= ~NETIF_F_GSO_MASK;
		} else {
			sk->sk_route_caps |= NETIF_F_SG | NETIF_F_HW_CSUM;
			sk->sk_gso_max_size = sk_dst_gso_max_size(sk, dev);
			/* pairs with the WRITE_ONCE() in netif_set_gso_max_segs() */
			max_segs = max_t(u32, READ_ONCE(dev->gso_max_segs), 1);
		}
	}
	sk->sk_gso_max_segs = max_segs;
```

白话：`sk_setup_caps` 在连接建立时把出口网卡口的功能位抄过来。TCP 连接一律加上 `NETIF_F_GSO`，进而加上 `NETIF_F_GSO_SOFTWARE`（包括 TSO 那一位，`include/linux/netdev_features.h:214`），所以在 TCP 看来，网卡口的 tso / gso 开关关不关，`sk_can_gso` 都成立，容器上限和 `sk_gso_max_segs` 都照常设。关掉开关只改变上一段 `validate_xmit_skb` 里的判断：容器会在那里被切。

第六段：veth 为什么不拆。

`drivers/net/veth.c:1727-1731`

```c
#define VETH_FEATURES (NETIF_F_SG | NETIF_F_FRAGLIST | NETIF_F_HW_CSUM | \
		       NETIF_F_RXCSUM | NETIF_F_SCTP_CRC | NETIF_F_HIGHDMA | \
		       NETIF_F_GSO_SOFTWARE | NETIF_F_GSO_ENCAP_ALL | \
		       NETIF_F_HW_VLAN_CTAG_TX | NETIF_F_HW_VLAN_CTAG_RX | \
		       NETIF_F_HW_VLAN_STAG_TX | NETIF_F_HW_VLAN_STAG_RX )
```

veth 声明自己接受 `NETIF_F_GSO_SOFTWARE`（里面有 TSO），所以 `validate_xmit_skb` 里 `netif_needs_gso` 为假，大容器原样进 `veth_xmit`，再原样被 `__netif_rx` 送进对端。对端的包进软中断后一直是大容器，到 `tcp_v4_rcv` 才被当作一个包处理（里面按 `gso_segs` 计数，`include/net/tcp.h:2699`）。veth 的 GRO 默认关着，创建时就关了：

`drivers/net/veth.c:1786-1790`

```c
static void veth_disable_gro(struct net_device *dev)
{
	dev->features &= ~NETIF_F_GRO;
	dev->wanted_features &= ~NETIF_F_GRO;
	netdev_update_features(dev);
```

（调用在 `drivers/net/veth.c:1867` 和 `:1911`。）因此在默认设置下接收方 TCP 每个大容器只调用一次；把 tso 关掉后，一个 64 KB 容器在发送方一侧被切成约 45 个小包，接收方每个小包调用一次，没有 GRO 帮忙合并。

router 一侧转发大容器时 `ip_forward` 检查长度用的是 `skb_gso_validate_network_len`（`net/ipv4/ip_forward.c:58`），按每段算，所以不会因为容器超过 MTU 被拒。

## 改的那一处

文件 `net/ipv4/tcp_output.c`，函数 `tcp_tso_segs`（`net/ipv4/tcp_output.c:2255`）。在局部变量声明之后、`min_tso = ...` 之前加三行：

```c
	/* tcp-lab 12: in non-initial netns, one packet's worth per trip (max_segs = 1) */
	if (!net_eq(sock_net(sk), &init_net))
		return 1;
```

原来：一律走 `tcp_tso_autosize`，通常是 `sk_gso_max_size / mss`，约 45。改成：在非初始网络命名空间里返回 1。为什么改这一处就够：`tcp_tso_segs` 的返回值只在两处用，一处是 `tcp_write_xmit`（`net/ipv4/tcp_output.c:2994`）的 `max_segs`，另一处是 `tcp_xmit_retransmit_queue`（`net/ipv4/tcp_output.c:3741`）。前者里 `cwnd_quota = min(cwnd_quota, max_segs)` 和传给 `tcp_tso_should_defer` 的 `max_segs`，后者里 `segs = min_t(int, segs, max_segs)`（`net/ipv4/tcp_output.c:3760`），三处都跟着变成 1。

同一件事在别处的把关：

1. `tcp_xmit_size_goal`（`net/ipv4/tcp.c:971`）：决定 `tcp_sendmsg` 攒多大的容器，用 `sk_gso_max_size` 和半个窗口，不看 `tcp_tso_segs`。留着不改。这正是实验想看的：容器照样攒大，发的时候每个都要再切。要是连这里一起改，就变成"一开始就攒小容器"，和关掉 tso 之后网卡口那条路（`sk_gso_max_segs = 1`）不是一回事，见"不这样做还能怎么做"。
2. `sk_gso_max_segs`（`net/core/sock.c:2654`）：网卡口给的上限，`tcp_tso_segs` 最后一行取了它，也留着。
3. `tcp_tso_should_defer`（`net/ipv4/tcp_output.c:2431`）：容器装的包数大于 1 才调用。里面的 `limit >= max_segs * tp->mss_cache`（`net/ipv4/tcp_output.c:2469`）在 `max_segs` 为 1 时，只要窗口和拥塞窗口各放得下一个 MSS 就成立，直接发送，不会再因为等凑大容器而推迟。
4. `tcp_mtu_probe`（`net/ipv4/tcp_output.c:2986` 调用）里造的探测容器自己定包数（`tcp_init_tso_segs`，`net/ipv4/tcp_output.c:2772`），发失败时注释说会被 `tcp_write_xmit` 重新切成 MSS 大小（`net/ipv4/tcp_output.c:2774-2775`）。不动。

没法限定范围的地方：无，判断用的是连接所属的网络命名空间，虚拟机自己的 ssh 在初始命名空间里，不受影响。

副作用：

- 不会让内核崩。切的路径（`tso_fragment`）和正常的"窗口放不下一整个容器"时是同一条路，7.0 里本来就天天走。
- 不会让 ssh 断：初始命名空间里的连接走原来的分支。
- 如果内核配置里没有 `CONFIG_NET_NS`，`net_eq` 恒返回 1（`include/net/net_namespace.h:332-335`），改动无效；这台虚拟机用着命名空间，所以有。
- 回环：命名空间里的 `lo` 上的连接也受影响，但本实验不用。

编译要注意的：

- `net_eq(const struct net *, const struct net *)` 返回 `int`，定义在 `include/net/net_namespace.h:302`（有命名空间时）；`sock_net(const struct sock *)` 在 `include/net/sock.h:706`；`init_net` 的声明在 `include/net/net_namespace.h:209`。`tcp_output.c` 已经用 `sock_net(sk)`（比如 `net/ipv4/tcp_output.c:2262`），`netdevice.h` 在 `include/linux/netdevice.h:38` 包含了 `net_namespace.h`，`net/ipv4/tcp_ipv4.c:916` 也直接用了 `&init_net`，所以不用加头文件。
- `tcp_tso_segs` 的参数 `sk` 是 `struct sock *`，传给 `sock_net` 没问题。函数返回 `u32`，返回字面值 1 没问题。

## 实验设计

拓扑：沿用前几篇，client（10.0.1.2）— router（10.0.1.1 / 10.0.2.1，开转发）— server（10.0.2.2），两对 veth，不加延迟、不加限速。

设置两种，每种重搭网络：

1. `default`：四个网卡口的 tso / gso / gro 保持默认（tso、gso 开，gro 关，因为 veth 创建时关了 gro）。
2. `off`：四个网卡口（client eth0、router eth-c、router eth-s、server eth0）的 tso、gso、gro 全关（和第三篇 H13 的第二行一样）。

每种设置里先后跑四遍：

- 计时两遍：client 向 server 传最多 2 GiB（最多 55 秒），量用时、吞吐、全机 CPU（`/proc/stat`）、client 和 server 进程自己的用户态 / 内核态时间。client 钉在 CPU0，server 钉在 CPU1。不加延迟时，对方的软中断处理在发送方的系统调用里跑完，所以大部分 CPU 时间记在 client 的内核态里。
- 计数一遍：用 bpftrace 数 `tcp_v4_rcv`、server 一侧 `tcp_rcv_established` 被调了几次（端口 9000）、client 的 `__tcp_transmit_skb` 几次、`skb_split`、`tcp_gso_segment`、`tcp_ack` 几次；同时读 client eth0 的发送包数和 server eth0 的接收包数（`/sys/class/net/<dev>/statistics`）。传最多 512 MiB。
- 抓包一遍：client eth0 上抓 3000 个带数据的包，取后 1000 个看长度；同时每 0.1 秒用 `ss -tin` 记一次 mss、minrtt、pacing_rate、cwnd。

在没改的内核上，这样跑的两种设置就是"默认"和"关 tso / gso"，在改过的内核上同样跑两种设置；一共比较四个组合：base-default、base-off、mod-default、mod-off。

预计（都是推算，没有实测）：

1. 每个容器的上限：`sk_gso_max_size = 65536 - (MAX_TCP_HEADER + 1)`（`net/core/sock.c:2623`，`gso_ipv4_max_size` 初值是 `GSO_LEGACY_MAX_SIZE` 即 65536，`net/core/dev.c:12076`，veth 的 `netif_set_tso_max_size` 只会往小调，见 `net/core/dev.c:3319-3322`）。`MAX_TCP_HEADER = L1_CACHE_ALIGN(128 + MAX_HEADER)`（`include/net/tcp.h:72`），`MAX_HEADER` 是 32 或 80（`include/linux/netdevice.h:176-180`；无线、Hyper-V 的配置下 `LL_MAX_HEADER` 更大，这台机器不是），缓存行大小在源码树里查不到（架构目录不在其中），按 64 字节算：`MAX_HEADER` 为 32 时 `MAX_TCP_HEADER` 是 192，`sk_gso_max_size` 是 65343；为 80 时是 256，得 65279。两种情况除以 1448 都得 45（`65279 / 1448 = 45.08`）。
2. 最小往返时间：veth 一跳加转发，预计几十微秒，小于 512 微秒，所以 `r = 0`，第二部分预算是整个 `sk_gso_max_size`，和第一部分相加后被 `sk_gso_max_size` 截断，`tcp_tso_segs` 返回 45（`sk_gso_max_segs` 是 65535，不起作用）。实验里用 `ss` 的 minrtt 核对。
3. base-default：2 GiB = 2147483648 字节，每个容器最多 45 × 1448 = 65160 字节，容器数至少 2147483648 / 65160 = 32957 个。实际会更多：窗口、拥塞窗口放不下整个容器时会切小。所以 server 一侧 `tcp_rcv_established` 次数预计是几万次的量级，512 MiB 那一遍至少 536870912 / 65160 = 8240 次。
4. mod-default、base-off、mod-off：线上每个包最多 1448 字节，server eth0 收包数至少 2147483648 / 1448 = 1483069 个（512 MiB：536870912 / 1448 = 370768）。server 一侧 `tcp_rcv_established` 的次数同样至少这么多，约是 base-default 的 45 倍（算式：65160 / 1448 = 45；base-default 的容器实际更小时，倍数更低）。
5. 抓包：base-default 抓到的包长预计是 6 万字节上下；其余三种是 1500 字节上下（IP 总长 1500，veth 上抓到的长度是 `length 1448`，因为 tcpdump 的 length 是 TCP 载荷）。
6. client 一侧收到的 ACK：base-default 每个容器一个 ACK 的量级（几万）；其余三种接收方每两个满包发一个 ACK（延迟确认的一般做法，推断，没有在源码里逐行核对），预计 2 GiB 约 74 万个（1483069 / 2）。
7. `skb_split`：mod 内核上预计每个容器切 44 次（45 个包切 44 刀）：2 GiB 约 32957 × 44 = 145 万；base-default 里只有窗口放不下时才切，次数小得多；base-off 里 `skb_split` 不会被 TCP 调用，改由 `tcp_gso_segment` 一次切完整个容器，次数等于大容器个数（几万）。
8. CPU 和吞吐：只有推断，没有算式：mod 比 base-off 多出 `tso_fragment` 每包一次的分配和写队列里多出来的 45 倍记录，预计 mod-default 的发送方 CPU 高于 base-off，base-off 又高于 base-default。具体数字要跑了才知道。

会干扰结果的因素：

- veth 上大包不拆：base-default 里线上看到几万字节的"包"，不是真网线上的样子。
- bpftrace 的 `fentry` 每次调用都有开销，所以计数那一遍只用来数次数，不用来比吞吐。
- 不加延迟时，对方的软中断处理在发送方的系统调用里跑完，发送方的时间里含了接收方的工作。
- 钉 CPU 之后，数据路径上的软中断都在 CPU0；若虚拟机上其他东西也在 CPU0，会有噪声。重复两遍看差别。
- `tcp_tso_autosize` 里的最小往返时间会随排队变长：发得很快时 veth 的队列里排着东西，minrtt 取的是历史最小值，一般不受影响；若 minrtt 超过 512 微秒，`r` 变大，base-default 的容器会变小。
- 发送缓冲区、接收窗口自动调大的过程每次不完全相同。

## 不这样做还能怎么做

1. 把它去掉（本次实验）：每个包一个容器，协议栈从上到下每个包各走一遍。违反哪条硬条件：不违反任何一条，代价是每个包都要走一遍 TCP 发送、IP、网卡口，每个包一次接收，CPU 开销按包数涨（见第三篇 §15.1 的实测：关掉合并后接收方的 TCP 被调用 8 倍多次）。现实里：没有查到谁刻意这样做，2002 年 2.5.33 以前就是这样（第四篇 §16.3）。
2. 容器照样攒大，等到网卡拆，网卡不行就让内核在 `validate_xmit_skb` 里拆（现在的做法，也就是本实验里 `base-default` 与 `base-off` 的两种拆的位置）。费用：软件拆要给每个小包分配 `sk_buff` 和拷头部，比硬件拆贵；但整个容器只走一遍 TCP 和 IP，比第 1 种省。现实里：Linux 就是这样；真网卡由硬件拆（网卡功能位 `NETIF_F_TSO`，`include/linux/netdev_features.h:210`）；其他系统的做法凭记忆，待核。
3. 把包本身做大，包数就少了：提高 MTU（路径上每一跳都要支持，路径 MTU 没人报，所以只能在自己能控制的网络里用）；或者让容器超过 64 KB。`sk_dst_gso_max_size` 里允许 TCP 在 `gso_ipv4_max_size` 大于 65536 时用更大的上限（`net/core/sock.c:2620-2621`），`if_link.h` 里有对应的设置项 `IFLA_GSO_IPV4_MAX_SIZE`（`include/uapi/linux/if_link.h:377`）；本源码树里没有找到它的说明文档，谁在用凭记忆，待核。

## 对上哪条硬条件

第四篇 §16.2 的结论是：这一块对不上八条里的任何一条，起因是网卡速度和 CPU 个数变了，不是协议要求变了。这里同意这个结论。唯一有关的是 C5·路上容量没人报：一个包最大多长（MSS）只能在连接建立时靠两端交换得到，路径上的 MTU 没人通知，所以"把包做大"这条路（候选 3）走不远，只好把大块留在协议栈里、最后一步才拆；这是推断，不是源码里直接写着的。

## 待核

1. 这台内核的 `CONFIG_*`（`MAX_HEADER` 是 32 还是 80、缓存行大小、`CONFIG_DEBUG_NET`）源码树里查不到，只能给出 `sk_gso_max_size` 的范围（65279 到 65343 之间，按 64 字节缓存行推算），要在虚拟机里用 `ss` 或 bpftrace 读 `sk_gso_max_size` 核对；`CONFIG_DEBUG_NET` 打开时 `tso_fragment` 里的 `DEBUG_NET_WARN_ON_ONCE(skb->len != skb->data_len)`（`net/ipv4/tcp_output.c:2387`）可能告警，要看 `dmesg`。
2. `tso_fragment` 是静态函数，可能被编译器内联进 `tcp_write_xmit`，`run.sh` 里只在 `available_filter_functions` 里能找到它时才跟踪；找不到就用 `skb_split` 的次数代替（`skb_split` 还被别处调用，见下一条）。
3. `skb_split` 除了 `tso_fragment` 还有没有别的调用者，没有逐个查；预计 base 上也有（窗口放不下时 `tcp_fragment` 之类）。要靠 base-default 的计数来判断。
4. `tcp_gso_segment` 在 router 一侧被调用的情形：`off` 设置里四个口都关了，client 的容器在 client eth0 上就被切开，router 收到的已经是小包；`default` 里 router 不会调用它。这一点按源码推断，没有跑过。
5. `ethtool -K` 在 veth 上关 `tso gso` 之后 `sk_route_caps` 里 TSO 那一位在 TCP 一侧是否真的保留（由 `sk_setup_caps` 重新加上），本记录靠读 `net/core/sock.c:2640-2641` 推出，没有在虚拟机里用工具读出来核对；第三篇 H13 的实测（发送方 TCP 往下交的平均大小在三种设置里都是一万字节上下）与这个推断一致。
6. 预计里的"几万次"没有实测；本实验正是要量它。尤其是 base-default 的容器会不会因为拥塞窗口或接收窗口频繁被切小，要看计数一遍里 `skb_split` 的次数。
7. 改过的内核在 `tcp_tso_should_defer` 里 `max_segs = 1` 的路径有没有别的副作用（比如 `limit < mss` 时的推迟判断）：读了源码没发现问题，没有运行验证。
8. `tcp_small_queue_check`（`net/ipv4/tcp_output.c:2835`）按 `skb->truesize` 的两倍和发送速率算上限；改成每次发一个 MSS 的容器之后，会不会比原来更早触发 TSQ 节流，没有核实，要看改过内核的吞吐有没有被它卡住。
9. 实验里 server 的 `recv` 次数和 client 的 `send` 次数只是程序自己的系统调用次数，不是内核里的调用次数，仅供参考。
