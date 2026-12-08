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
