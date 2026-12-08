# 02 包找连接记录：调研记录

## 一句话

7.0 里包找连接记录靠一张全机共用的哈希表（`tcp_hashinfo.ehash`，一格一条链）。包到了，用四个数（对方地址、对方端口、本机地址、本机端口）算出格子号，沿着那一格的链一条条比。这次改的是算格子号的函数 `inet_ehashfn`（`net/ipv4/inet_hashtables.c:33`）：在不是初始网络命名空间的连接上，只用本机端口当格子号，不再混入另外三个数和随机数。预计结果：服务端同一个端口上的所有连接落进同一格，格子里的链和连接数一样长，查找时间随链长线性涨，新连接的建立时间随已有连接数平方涨。

## 结构

| 结构体 | 字段 | 位置 | 白话 |
|---|---|---|---|
| `struct inet_hashinfo` | `ehash` | `include/net/inet_hashtables.h:154` | 表本身：一个数组，每格是一个 `inet_ehash_bucket` |
| `struct inet_hashinfo` | `ehash_mask` | `include/net/inet_hashtables.h:156` | 格数减 1。格数是 2 的幂，格子号 = 哈希值 & 这个数 |
| `struct inet_hashinfo` | `ehash_locks` | `include/net/inet_hashtables.h:155` | 一组自旋锁。插入、删除、握手时查重都先拿这里的锁 |
| `struct inet_hashinfo` | `ehash_locks_mask` | `include/net/inet_hashtables.h:157` | 锁的个数减 1。锁比格子少，多个格子共用一把 |
| `struct inet_ehash_bucket` | `chain` | `include/net/inet_hashtables.h:40` | 一格里的链：`hlist_nulls_head`，链尾不是空指针，是一个带格子号的标记 |
| `struct sock_common` | `skc_addrpair` / `skc_daddr` / `skc_rcv_saddr` | `include/net/sock.h:153-157` | 对方地址、本机地址，合成一个 64 位数，比的时候一次比完 |
| `struct sock_common` | `skc_portpair` / `skc_dport` / `skc_num` | `include/net/sock.h:165-169` | 对方端口、本机端口，合成一个 32 位数 |
| `struct sock_common` | `skc_hash`（宏名 `sk_hash`） | `include/net/sock.h:160`，宏在 `include/net/sock.h:376` | 这条记录插进表时算好的哈希值，存着，比的时候先比它 |
| `struct sock_common` | `skc_nulls_node` | `include/net/sock.h:213` | 链上的节点，记录靠它挂进某一格 |
| `struct sock_common` | `skc_net` | `include/net/sock.h:185` | 记录属于哪个网络命名空间，`inet_match` 里要比 |
| `struct net` | `hash_mix` | `include/net/net_namespace.h:123` | 每个网络命名空间一个随机数，`net_hash_mix(net)` 返回它 |
| `struct inet_timewait_death_row` | `hashinfo` | `include/net/netns/ipv4.h:37` | 这个命名空间用哪张表：默认指向全局的 `tcp_hashinfo`，所有命名空间共用同一张 |
| `struct net`（ipv4 部分） | `sysctl_tcp_child_ehash_entries` | `include/net/netns/ipv4.h:229` | 新建命名空间时，如果不是 0，就给它单独分一张表；默认 0，共用全局表 |
| `struct request_sock` | `rsk_hash`（宏，别名 `skc_hash`） | `include/net/request_sock.h:53` | 握到一半的记录也挂在同一张表里，同样存哈希值 |
| `struct inet_timewait_sock` | `tw_hash` | `net/ipv4/inet_timewait_sock.c:197` | TIME_WAIT 的记录沿用原记录的哈希值 |

表里挂的不只是连接记录（`struct sock`）：握到一半的记录（`request_sock`）和 TIME_WAIT 的记录也挂在同一张表里。`include/net/inet_hashtables.h:35-38` 的注释写了：e 是 Establish 的意思，但实际上除了 LISTEN 状态的都放这里。

一格的定义，和表的几个字段：

`include/net/inet_hashtables.h:39-41`

```c
struct inet_ehash_bucket {
	struct hlist_nulls_head chain;
};
```

`include/net/inet_hashtables.h:154-157`

```c
	struct inet_ehash_bucket	*ehash;
	spinlock_t			*ehash_locks;
	unsigned int			ehash_mask;
	unsigned int			ehash_locks_mask;
```

连接记录里和查找有关的字段（`struct sock_common` 的前一部分）：

`include/net/sock.h:153-170`

```c
		__addrpair	skc_addrpair;
		struct {
			__be32	skc_daddr;
			__be32	skc_rcv_saddr;
		};
	};
	union  {
		unsigned int	skc_hash;
		__u16		skc_u16hashes[2];
	};
	/* skc_dport && skc_num must be grouped as well */
	union {
		__portpair	skc_portpair;
		struct {
			__be16	skc_dport;
			__u16	skc_num;
		};
	};
```

格子号和锁号怎么从哈希值得到：

`include/net/inet_hashtables.h:191-203`

```c
static inline struct inet_ehash_bucket *inet_ehash_bucket(
	struct inet_hashinfo *hashinfo,
	unsigned int hash)
{
	return &hashinfo->ehash[hash & hashinfo->ehash_mask];
}

static inline spinlock_t *inet_ehash_lockp(
	struct inet_hashinfo *hashinfo,
	unsigned int hash)
{
	return &hashinfo->ehash_locks[hash & hashinfo->ehash_locks_mask];
}
```

两张都是按位与：格子号 = `hash & ehash_mask`，锁号 = `hash & ehash_locks_mask`。同一个哈希值同时决定格子和锁，所以同一格的所有操作用同一把锁。

表有多少格：`net/ipv4/tcp.c:5301-5311` 调 `alloc_large_system_hash("TCP established", ..., 17, ...)`，注释写"one slot per 128 KB of memory"，也就是每 128 KiB 内存一格，上限 `512 * 1024`（`thash_entries` 没设时）。`alloc_large_system_hash` 的实现在 `mm/` 里，不在手头这份源码里，所以具体格数只能按算式估：4 GiB / 128 KiB = 32768，第三篇 §2.2 引的 H1 实测也是 32768 格。这台虚拟机上开机时内核会打印一行 `Hash tables configured (established N ...)`，实验脚本会把它记下来，以那一行为准。

每个命名空间是否用自己的表：`net/ipv4/tcp_ipv4.c:3479-3490` 的 `tcp_set_hashinfo`，初始命名空间、或者 `tcp_child_ehash_entries` 为 0 时，都用全局表（`fallback` 分支，`net/ipv4/tcp_ipv4.c:3496-3498`）。这台虚拟机上这个 sysctl 没有动，所以 client、server 两个命名空间和虚拟机自己的 ssh 共用同一张表。四个数里没有"命名空间"，命名空间靠哈希值里混进的 `net_hash_mix(net)` 和 `inet_match` 里的 `net_eq` 区分。

每格的锁有多少把：`net/ipv4/inet_hashtables.c:1299-1334` 的 `inet_ehash_locks_alloc`。算式是 `max(2 * L1_CACHE_BYTES / sizeof(spinlock_t), 1) * 可能的 CPU 数`，再和 `num_online_nodes() * PAGE_SIZE / sizeof(spinlock_t)` 取大，向上取 2 的幂，不超过格数。这台虚拟机是 4 核；`L1_CACHE_BYTES`、`PAGE_SIZE`、`spinlock_t` 的大小这份源码里没有（在 `arch/` 里），所以锁的个数写不出确切数字，只能说"不多于格数、比格数少很多"，见待核。

## 主路径

调用链（收包方向，包到服务端）：

1. 包进 IP 层，`net/ipv4/ip_input.c:337-346`：`ip_rcv_finish_core` 里，如果 `ip_early_demux` 和 `tcp_early_demux` 都开着，调 `tcp_v4_early_demux`。
2. `tcp_v4_early_demux`（`net/ipv4/tcp_ipv4.c:1935`）在 1954 行调 `__inet_lookup_established`；找到了就把记录挂到包上（`skb->sk = sk`）。
3. `tcp_v4_rcv`（`net/ipv4/tcp_ipv4.c:2147`）在 2191 行调 `__inet_lookup_skb`（`include/net/inet_hashtables.h:486`）。包上已经挂着记录就直接用（`inet_steal_sock`，`include/net/inet_hashtables.h:447`）；没挂就调 `__inet_lookup`（`include/net/inet_hashtables.h:409`），里面先调 `__inet_lookup_established`，查不到再调 `__inet_lookup_listener`。
4. `__inet_lookup_established`（`net/ipv4/inet_hashtables.c:527`）里 541 行调 `inet_ehashfn`（`net/ipv4/inet_hashtables.c:33`），它里面又调 `__inet_ehashfn`（`include/net/inet_sock.h:391`）和 `jhash_3words`（`include/linux/jhash.h:161`）。

建连接方向（谁插表、谁用同一个哈希值）：

- 服务端收到 SYN：`tcp_conn_request` 之后到 `reqsk_queue_hash_req`（`net/ipv4/inet_connection_sock.c:1144`），调 `inet_ehash_insert(req_to_sk(req), NULL, &found_dup_sk)`（1148 行）。`inet_ehash_insert`（`net/ipv4/inet_hashtables.c:705`）里 `sk->sk_hash = sk_ehashfn(sk)`，`sk_ehashfn` 在 `net/ipv4/inet_hashtables.c:47`，IPv4 记录走 `inet_ehashfn`（56 行）。
- 服务端收到第三个包（握手的最后一个）：`tcp_v4_syn_recv_sock` 在 `net/ipv4/tcp_ipv4.c:1789` 调 `inet_ehash_nolisten(newsk, req_to_sk(req_unhash), &found_dup_sk)`，带着旧记录 `osk`，走 `inet_ehash_insert` 里的替换分支，不查重。
- 客户端 `connect`：`inet_hash_connect`（`net/ipv4/inet_hashtables.c:1231`）在 1242 行先算 `hash_port0 = inet_ehashfn(net, 本机地址, 0, 对方地址, 对方端口)`（本地端口填 0），挑端口时每试一个端口 `port` 就用 `hash_port0 + port` 当哈希值（`net/ipv4/inet_hashtables.c:1058`、1103-1104、1122-1124），传给 `__inet_check_established`。这里能这样加，是因为 `inet_ehashfn` 的返回值就是 `lport + 别的三个数的哈希`（见下面第一段摘录），本地端口是加上去的最后一项。

`inet_ehashfn` 的原文：

`net/ipv4/inet_hashtables.c:33-42`

```c
u32 inet_ehashfn(const struct net *net, const __be32 laddr,
		 const __u16 lport, const __be32 faddr,
		 const __be16 fport)
{
	net_get_random_once(&inet_ehash_secret, sizeof(inet_ehash_secret));

	return lport + __inet_ehashfn(laddr, 0, faddr, fport,
				      inet_ehash_secret + net_hash_mix(net));
}
EXPORT_SYMBOL_GPL(inet_ehashfn);
```

返回值是"本机端口 + jhash(四个数的前三项，另加开机随机数和命名空间的随机数)"。注意 `__inet_ehashfn` 的第二个参数传的是 0（本机端口不进 jhash，单独加在外面）。

`include/net/inet_sock.h:391-399`

```c
static inline unsigned int __inet_ehashfn(const __be32 laddr,
					  const __u16 lport,
					  const __be32 faddr,
					  const __be16 fport,
					  u32 initval)
{
	return jhash_3words((__force __u32) laddr,
			    (__force __u32) faddr,
			    ((__u32) lport) << 16 | (__force __u32)fport,
```

查找函数 `__inet_lookup_established`，分两段贴。第一段：算格子，取链头。

`net/ipv4/inet_hashtables.c:527-543`

```c
struct sock *__inet_lookup_established(const struct net *net,
				       const __be32 saddr, const __be16 sport,
				       const __be32 daddr, const u16 hnum,
				       const int dif, const int sdif)
{
	const __portpair ports = INET_COMBINED_PORTS(sport, hnum);
	INET_ADDR_COOKIE(acookie, saddr, daddr);
	const struct hlist_nulls_node *node;
	struct inet_ehash_bucket *head;
	struct inet_hashinfo *hashinfo;
	unsigned int hash, slot;
	struct sock *sk;

	hashinfo = net->ipv4.tcp_death_row.hashinfo;
	hash = inet_ehashfn(net, daddr, hnum, saddr, sport);
	slot = hash & hashinfo->ehash_mask;
	head = &hashinfo->ehash[slot];
```

这一段做的事：用 `net->ipv4.tcp_death_row.hashinfo` 取表（所以每个命名空间可以有自己的表），算哈希值，用 `ehash_mask` 取格子。没有任何加锁。

第二段：沿链走，逐个比。

`net/ipv4/inet_hashtables.c:545-572`

```c
begin:
	sk_nulls_for_each_rcu(sk, node, &head->chain) {
		if (sk->sk_hash != hash)
			continue;
		if (likely(inet_match(net, sk, acookie, ports, dif, sdif))) {
			if (unlikely(!refcount_inc_not_zero(&sk->sk_refcnt)))
				goto out;
			if (unlikely(!inet_match(net, sk, acookie,
						 ports, dif, sdif))) {
				sock_gen_put(sk);
				goto begin;
			}
			goto found;
		}
	}
	/*
	 * if the nulls value we got at the end of this lookup is
	 * not the expected one, we must restart lookup.
	 * We probably met an item that was moved to another chain.
	 */
	if (get_nulls_value(node) != slot)
		goto begin;
out:
	sk = NULL;
found:
	return sk;
}
EXPORT_SYMBOL_GPL(__inet_lookup_established);
```

这一段做的事，和"为什么不用加锁"：

- 沿链走的宏 `sk_nulls_for_each_rcu`（`include/net/sock.h:948`）是 RCU 读的遍历：读的人不拿锁，写的人（插入、删除）在 `ehash_locks` 里的锁下面改链，改的方式是单次指针赋值（`hlist_nulls_add_head_rcu`，`include/linux/rculist_nulls.h:106`），读的人任何时刻看到的链要么是改之前的、要么是改之后的。
- 先比 `sk->sk_hash != hash`：存着的哈希值不等就跳过，不去比地址和端口。这一步让大多数不相干的记录只读一个字段就跳过（前提是哈希值把不同连接分开，改了以后就不成立，见"改的那一处"）。
- 哈希值相等再调 `inet_match`（`include/net/inet_hashtables.h:357-369`）比命名空间、端口对、地址对、绑定的网卡。
- 比上了以后 `refcount_inc_not_zero(&sk->sk_refcnt)` 给记录加一个引用，加之前记录可能已经被释放：TCP 的连接记录是"类型安全"的 RCU 内存（`net/ipv4/tcp_ipv4.c:3457-3460` 的 `.slab_flags = SLAB_TYPESAFE_BY_RCU`），释放后这块内存只会被重新用作另一个 `tcp_sock`，不会还给系统。所以加完引用要再比一次 `inet_match`（552-553 行），不对就放掉引用、从头再来（`goto begin`）。
- 走到链尾时，`get_nulls_value(node) != slot`（`net/ipv4/inet_hashtables.c:565`，见上面摘录）：链尾的标记里存的是这一格的格子号（`INIT_HLIST_NULLS_HEAD(&...chain, i)`，`net/ipv4/tcp.c:5312-5313`）。如果走到的链尾标记不是自己这一格，说明走的过程中碰上的某条记录被挪到了别的格子的链上，要重来。

`inet_match` 的原文：

`include/net/inet_hashtables.h:357-369`

```c
static inline bool inet_match(const struct net *net, const struct sock *sk,
			      const __addrpair cookie, const __portpair ports,
			      int dif, int sdif)
{
	if (!net_eq(sock_net(sk), net) ||
	    READ_ONCE(sk->sk_portpair) != ports ||
	    sk->sk_addrpair != cookie)
	        return false;

	/* READ_ONCE() paired with WRITE_ONCE() in sock_bindtoindex_locked() */
	return inet_sk_bound_dev_eq(net, READ_ONCE(sk->sk_bound_dev_if), dif,
				    sdif);
}
```

插入：`inet_ehash_insert`。

`net/ipv4/inet_hashtables.c:705-740`

```c
bool inet_ehash_insert(struct sock *sk, struct sock *osk, bool *found_dup_sk)
{
	struct inet_hashinfo *hashinfo = tcp_get_hashinfo(sk);
	struct inet_ehash_bucket *head;
	struct hlist_nulls_head *list;
	spinlock_t *lock;
	bool ret = true;

	WARN_ON_ONCE(!sk_unhashed(sk));

	sk->sk_hash = sk_ehashfn(sk);
	head = inet_ehash_bucket(hashinfo, sk->sk_hash);
	list = &head->chain;
	lock = inet_ehash_lockp(hashinfo, sk->sk_hash);

	spin_lock(lock);
	if (osk) {
		WARN_ON_ONCE(sk->sk_hash != osk->sk_hash);
		ret = sk_nulls_replace_node_init_rcu(osk, sk);
		goto unlock;
	}

	if (found_dup_sk) {
		*found_dup_sk = inet_ehash_lookup_by_sk(sk, list);
		if (*found_dup_sk)
			ret = false;
	}

	if (ret)
		__sk_nulls_add_node_rcu(sk, list);

unlock:
	spin_unlock(lock);

	return ret;
}
```

这一段做的事：

- 哈希值只算一次，存进 `sk->sk_hash`（715 行），之后查找、删除、锁都用这个存着的值，不再重算。
- 格子和锁都由这个值决定（716、718 行）。拿锁（720 行）以后才改链。
- 有旧记录 `osk`（握到一半的记录被换成握完的记录）：直接把新的换到旧的位置（`sk_nulls_replace_node_init_rcu`），不用沿链找，所以握手最后一步不会因为链长而变慢。
- 没有 `osk` 而且传了 `found_dup_sk`（服务端收到 SYN 时就是这种）：先沿整条链查有没有同一条连接（`inet_ehash_lookup_by_sk`），没有才插在链头（`__sk_nulls_add_node_rcu` 是 `hlist_nulls_add_head_rcu`，`include/net/sock.h:915-918`）。链头插入，所以后建的连接排在链的前面，最先建的排在最后。

查重函数的前半：

`net/ipv4/inet_hashtables.c:665-685`

```c
static bool inet_ehash_lookup_by_sk(struct sock *sk,
				    struct hlist_nulls_head *list)
{
	const __portpair ports = INET_COMBINED_PORTS(sk->sk_dport, sk->sk_num);
	const int sdif = sk->sk_bound_dev_if;
	const int dif = sk->sk_bound_dev_if;
	const struct hlist_nulls_node *node;
	struct net *net = sock_net(sk);
	struct sock *esk;

	INET_ADDR_COOKIE(acookie, sk->sk_daddr, sk->sk_rcv_saddr);

	sk_nulls_for_each_rcu(esk, node, list) {
		if (esk->sk_hash != sk->sk_hash)
			continue;
		if (sk->sk_family == AF_INET) {
			if (unlikely(inet_match(net, esk, acookie,
						ports, dif, sdif))) {
				return true;
			}
		}
```

查重的做法和查找一样：先比存着的哈希值，相等再比四个数；区别是查重要走完整条链（找不到才算没有重复），并且在拿着链的锁、关着软中断的时候走。

同一个哈希值还被这些地方用：

- 删除：`inet_unhash`（`net/ipv4/inet_hashtables.c:842-847`）用 `sk->sk_hash` 找锁，再把节点从链上摘下，摘节点只动前后指针，不沿链找，所以和链长无关。握到一半的记录的删除（`net/ipv4/inet_connection_sock.c:989`）一样，用 `req->rsk_hash`。
- TIME_WAIT：`inet_twsk_hashdance_schedule`（`net/ipv4/inet_timewait_sock.c:110`）用原记录的 `sk_hash` 找锁，把 TIME_WAIT 记录挂到同一格。
- 挑本地端口：`hash_port0 + port`（见上），要求"客户端算出来的哈希值"和"以后收包时 `__inet_lookup_established` 算出来的"一致。这一条在改的那一处里要特别注意。
- 同一个函数还被 `inet_lookup_reuseport`（`net/ipv4/inet_hashtables.c:387-398`，`phash = INDIRECT_CALL_2(ehashfn, udp_ehashfn, inet_ehashfn, ...)`）拿去在同一个端口的多个 `SO_REUSEPORT` 监听 socket 里选一个。这次实验不用 `SO_REUSEPORT`，改了以后它在非初始命名空间里会让同一端口的所有对方都选到同一个监听 socket。

## 改的那一处

改的是 `net/ipv4/inet_hashtables.c:33` 的 `inet_ehashfn`：在 `net_get_random_once` 之后，加一个判断，不是初始网络命名空间时直接返回 `lport`：

    /* tcp-lab 02: 非初始网络命名空间里算格子只用本地端口，不再用四个数混出的值 */
    if (!net_eq(net, &init_net))
        return lport;

这里的 `lport` 是"这条记录所在那台机器的本地端口"。服务端的记录，本地端口是 9000，所以服务端所有到 9000 端口的连接哈希值都是 9000，落进同一格（9000 & ehash_mask，ehash_mask 是 32767 时是第 9000 格）；格子里的存着的哈希值也都相等，`sk_hash` 的预筛选一条也筛不掉。客户端的记录，本地端口是各自的临时端口，哈希值就是各自的端口，分散在不同格。

和任务单写的不一样：任务单写"让所有连接落进同一格"。这一处没法做到真正全部落进一格，原因是客户端挑端口时依赖 `hash_port0 + port == inet_ehashfn(..., port, ...)`（见上，`net/ipv4/inet_hashtables.c:1242`、1058、1103-1104、1122-1124）。如果让 `inet_ehashfn` 对所有输入都返回同一个常数，客户端 `connect` 时传给 `__inet_check_established` 的哈希值（`0 + port`）和以后收包时算出来的常数对不上，记录会被存在一个以后永远查不到的格子里，连接建不起来。返回 `lport` 是保持这条等式（`hash_port0 + port`，其中 `hash_port0` 此时是 0）成立的最小改法。代价是客户端一侧的记录按各自端口分散，只有服务端一侧（同一个端口上的所有连接）挤在一格，这和第四篇 §6.1、§6.2 讲的"80 端口上所有连接落在同一格"的情形一致，也正是这个实验要看的那一侧。

为什么改这一行就够：所有算格子号的地方都经过 `inet_ehashfn`（IPv4 的 TCP）：

- 查找：`__inet_lookup_established`（`net/ipv4/inet_hashtables.c:541`）。
- 插入：`inet_ehash_insert` 通过 `sk_ehashfn`（`net/ipv4/inet_hashtables.c:56`）。
- 客户端挑端口：`inet_hash_connect`（`net/ipv4/inet_hashtables.c:1242`）。
- 在这份源码里 `grep inet_ehashfn(` 在 `net/`、`include/` 下只有这几处；UDP 用的是自己的 `udp_ehashfn`（`net/ipv4/udp.c:417`，它调 `__inet_ehashfn`，不经过 `inet_ehashfn`），不受影响。
- IPv6 的 `inet6_ehashfn` 在 `net/ipv6/` 里，不在手头这份源码里；这次实验全用 IPv4，不碰它。AF_INET6 且不是 v4 映射地址的记录在 `sk_ehashfn` 里走 `inet6_ehashfn`（`net/ipv4/inet_hashtables.c:49-54`），不受这处改动影响。

同一件事在别处还有没有把关的代码：

- 存着的 `sk_hash` 是预筛选，不是把关；改了以后它对同一格里的记录全部相等，起不到筛选作用，沿链时每一条都要走 `inet_match`。留着，不改。
- 格子里的锁：同一个值决定锁号，所以服务端 9000 端口所有连接的插入、删除、查重都用同一把锁。留着，这是这次实验要观察的一部分（建连接时 `inet_ehash_insert` 的查重在这把锁下面走整条链）。
- 表的大小、`ehash_mask`：不改。

改了以后可能的副作用：

- 不会让内核崩：返回值只是格子号的来源，`inet_ehash_insert` 里 `WARN_ON_ONCE(sk->sk_hash != osk->sk_hash)`（`net/ipv4/inet_hashtables.c:722`）比的是同一个函数前后两次的结果，一致。
- 不会让虚拟机自己的 ssh 连不上：判断是 `!net_eq(net, &init_net)`，ssh 在初始命名空间，哈希值照旧。两个命名空间的记录挂在同一张全局表里，但进了不同的格子或同一格里按 `net_eq` 区分，查找互不影响，只是 9000 端口那一格的链会被服务端命名空间的记录拉长；虚拟机自己的连接如果恰好哈希到 9000 & 掩码 那一格，查找会变慢（只在实验期间，并且只影响恰好落在那一格的连接）。
- 在非初始命名空间里，`SO_REUSEPORT` 选监听 socket 的哈希值也变成只看本地端口（见上），这次实验不用。
- `net_eq` 在没开 `CONFIG_NET_NS` 的内核里恒返回 1（`include/net/net_namespace.h:332-334`），那样整个判断恒成立，初始命名空间也受影响；这台虚拟机的内核是开着的（实验里要用命名空间），所以不会发生，见待核。

编译要注意的：

- `net_eq(const struct net *, const struct net *)`：`include/net/net_namespace.h:301-304`，两个参数都是 `const struct net *`，`net` 就是 `inet_ehashfn` 的第一个参数，类型一致。
- `init_net`：`include/net/net_namespace.h:209` 的 `extern struct net init_net;`，同一个文件里别处已经用到（`net/ipv4/tcp_ipv4.c:3482` 的 `net_eq(net, &init_net)`）。`net/ipv4/inet_hashtables.c` 已经包含 `<net/inet_hashtables.h>` 和 `<net/tcp.h>`，`inet_match` 里用了 `net_eq`，所以不需要新的头文件。
- 返回值类型：函数返回 `u32`，`lport` 是 `const __u16`，自动提升，没有告警。
- `net_get_random_once` 仍然在判断之前执行，初始命名空间的行为不变。

补丁：`src/patches/02-lookup.patch`，改 `net/ipv4/inet_hashtables.c` 的 `inet_ehashfn`，加 4 行（一行注释、两行判断、一个空行），在一份 7.0 源码的副本上 `patch -p1 --dry-run` 通过。

## 实验设计

拓扑：沿用前几篇（client 10.0.1.2，router 10.0.1.1 / 10.0.2.1 开转发，server 10.0.2.2，两对 veth），两段链路都不加延迟。几处额外设置：

- client 的 `net.ipv4.ip_local_port_range` 放宽到 `1024 65535`。默认范围是 32768 到 60999，一共 28232 个端口，到同一个 地址:端口 的连接，每条要一个不同的本地端口，装不下 50000 条。放宽以后有 64512 个。
- server 的 `net.core.somaxconn` 和 `net.ipv4.tcp_max_syn_backlog` 调到 65535，免得握手排队的上限干扰。服务端程序一直在 accept，队列本来不会满，调大是保险。
- router 上 `net.ipv4.ip_early_demux=0`。转发的包在路由器上也会进 `tcp_v4_early_demux` 查一次表（路由器的命名空间里没有这条连接，查不到，但要走完整条链）。关掉以后表里的查找只发生在 client 和 server 两端。

程序：`lk_server.c`（接受所有连接，收到字节原样回，所有连接设 `SO_LINGER` 为 0）；`lk_client.c`（从标准输入读命令：`grow` 长到 N 条，`pingpong` 在某一条连接上来回发 1 个字节量往返时间）；`lookup.bt`（bpftrace，量 `__inet_lookup_established` 每次调用的耗时，按 `hnum` 是不是 9000 分成"服务端那一侧"和"客户端那一侧"）。

步骤（`run.sh` 里每档一个日志 `L1000`、`L10000`、`L50000`，累计增长，不重建）：

1. 长到 N 条连接（1000、10000、50000 三档，每次最长 55 秒），记总用时、每 1000 条的平均每条用时、`/proc/net/sockstat`、内存用量。
2. 不开 bpftrace，在三个位置的连接上各来回 2000 趟，量往返时间：`old` 是最先建的那条（在链尾，要走完整条链），`new` 是最后建的那条（在链头，只走一步），`mid` 是中间那条。
3. 开 bpftrace，在 `old` 和 `new` 上各来回 2000 趟，量服务端一侧 `__inet_lookup_established` 的耗时（平均、最大、次数、没找到的次数）。

位置的含义：服务端收到 SYN 时把握到一半的记录插在链头（`__sk_nulls_add_node_rcu`），握完后原位替换，所以服务端链上的次序是后建的在前，最先建的在最后；客户端是顺序 `connect` 的，第 0 条最先建，所以 `old` 对应服务端链尾。

量什么：往返时间的中位数、第 99 百分位；服务端一侧每次查找的平均耗时和最大耗时；建连接的每条平均用时；总用时。

预计的数（"预计"，没跑过）：

没改的内核。表 32768 格（按上面的算式，实际以开机那一行为准）。表里同时有 client 一侧和 server 一侧两份记录，N 条连接共 2N 条记录。装载因子 α = 2N / 32768：N = 1000 时 0.06，N = 10000 时 0.61，N = 50000 时 3.05。命中一次平均要看的记录数大约是 1 + α/2：1.03、1.3、2.5。所以三个位置的往返时间差不多，随 N 变化很小，建连接的每条用时也基本不随 N 变。每次查找的耗时没有可靠的先验数，要看跑出来的数。

改过的内核。服务端 N 条记录全在第 9000 格，链长 = N。命中一次要看的记录数：`new` 约 1，`mid` 约 N/2，`old` 约 N。每看一条记录，要读它的 `sk_hash`（`include/net/sock.h:160`，在 `struct sock_common` 的开头一带）和下一条的指针 `skc_nulls_node`（`include/net/sock.h:213`，在 `skc_dontcopy_begin` 之后，`struct sock_common` 的靠后位置，注释写 `sk_refcnt` 的偏移是 128）。两个字段多半不在同一个缓存行里，所以一步大约要碰两个缓存行；每个缓存行是随机的、前一步读出来才知道下一步地址，没法预取。如果每步 10 到 30 纳秒（假设，数据在 L2 或 L3 里），`old` 的一次查找：N = 1000 约 10 到 30 微秒，N = 10000 约 0.1 到 0.3 毫秒，N = 50000 约 0.5 到 1.5 毫秒。`new` 基本不变。往返时间里每趟有一次服务端一侧的查找（客户端的包到服务端，`tcp_v4_early_demux` 查一次，`tcp_v4_rcv` 用挂在包上的记录不再查），所以 `old` 的往返时间比没改的内核多出大约这个数，`mid` 多出一半，`new` 不多。

建连接：服务端每收到一个 SYN，要走整条链三次：`tcp_v4_early_demux` 查一次（`net/ipv4/tcp_ipv4.c:1954`，没有这条连接，走到链尾）；`tcp_v4_rcv` 再查一次（2191 行，同样走到链尾）；`reqsk_queue_hash_req` 插入时的查重走一次（`net/ipv4/inet_connection_sock.c:1148`）。三次都是走完当前链，长度是已有的连接数 n。握手的第三个包（`tcp_v4_syn_recv_sock`，替换，不查重）和之后的包都在链头附近，代价小。所以第 n 条连接多走约 3n 步，长到 N 条一共约 3 × N² / 2 步：N = 1000：1.5 × 10^6 步；N = 10000：1.5 × 10^8 步；N = 50000：3.75 × 10^9 步。按每步 10 纳秒算（假设，是上面区间 10 到 30 的低端）：15 毫秒、1.5 秒、37 秒；按每步 20 纳秒算翻倍，50000 那一档会到 75 秒，超过每次 `grow` 的 55 秒上限，这时脚本会在中途停下，日志里 `grow_reached` 记下实际长到多少条，下一档不再往上走。`STEP` 行（每 1000 条一行）给出每条连接的平均用时随连接数变化的曲线：按上面的算式，n 在 1000、10000、50000 附近，每条分别约 30 微秒、0.3 毫秒、1.5 毫秒，加上没改的内核里本来每条的几十微秒。

会干扰结果的因素：

- bpftrace 自己的开销：每次调用要挂 fentry 和 fexit 各一次，要多花一点时间（没有可靠的数，见待核），这个开销在 `base` 和 `mod` 里都有。看每次查找的耗时时，要比较的是两种内核之间、`old` 和 `new` 之间的差，不是绝对数。
- `ss` 或 `/proc/net/tcp` 导出连接表：会在每一格的锁下面（`net/ipv4/tcp_ipv4.c:2642`、2650）走过整格；脚本里不跑它们，除了清理时的 `ss -K`，那时已经没有几条连接了。
- 客户端临时端口里有两个会落到第 9000 格：本地端口 9000 和 41768（9000 + 32768），前提是格数是 32768；这两个端口上的客户端记录会和服务端的 N 条挤在一格，包含它们的连接，客户端一侧的查找也会变长。N = 50000 时，这两个端口被用到的概率不低。这只影响个别连接，不影响 `old` / `new` 的位置结论，因为 `old` 是第 0 条、`new` 是最后一条，碰到这两个端口的概率很低，真碰上了日志里的往返时间会异常高，要在待核里排除。
- 虚拟机的 CPU 个数（4 个）：收包和软中断在哪个 CPU 上跑，会影响缓存命中。三档、两种内核的步骤完全相同，这个因素是共同的。
- 内存：N = 50000 时，两侧共 10 万个连接记录，按第三篇 H1 实测的大小（sock 2432 字节、socket 832 字节、file 192 字节）每条连接两端合计约 2 × 3456 = 6.9 KB，50000 条约 345 MB，加上其他开销，客户端程序在涨到 1.5 GB 时自己停。
- veth 上大包不拆、不加延迟时对方的软中断在发送方的系统调用里跑完：这个实验每趟只发 1 个字节，影响不大，往返时间里包含了两边的软中断处理时间，这在 `base` 和 `mod` 里一样。

## 不这样做还能怎么做

1. 去掉散列，所有连接用一个格子的链（这次实验做的）。违反的不是哪一条的"能不能做到"，而是"做到的代价"：C8·一台机器上很多程序 要求每个包都能找到自己那条记录，一格一链时找到的代价和连接数成正比，建连接的代价和连接数的平方成正比（上面的算式）。现实里：Linux 最早的网络代码（0.98）只按本地端口的低 6 位选 64 格中的一格，80 端口上的连接全挤在一格里（第四篇 §6.1、§6.2）；1997 年 3 月 2.1.28 改成按四个数算格子（第四篇 §6.3）。
2. 按四个数算格子，但算法固定、没有随机数（2.1.28 到 2.6.22 一类的做法，四个数异或）。代价：别人知道算法就能造出一批地址，让所有连接落进同一格，退化成第 1 种。第四篇 §6.3 引了 2007 年的提交说明（有人手里有庞大的僵尸网络，可以拿来攻击已建立表）和 2008 年 Cosmin Ratiu 报告的情形（双方各 15000 个虚拟网卡、端口都是 5060，地址异或后互相抵消）；7.0 里用 `jhash_3words` 加开机随机数和命名空间的盐（`net/ipv4/inet_hashtables.c:33-42`）。
3. 不用哈希表，按四个数排序，用平衡树或基数树存。最坏情况是对数级，不会被伪造地址拉成线性。代价：每次插入、删除要重新平衡，查的时候要在树的多层之间跳（缓存不友好），并且要让"读的时候不加锁"（RCU）也成立得费更多功夫；哈希表在大小合适的时候，一次查找平均只看一两条记录。谁这么做过：凭记忆，待核（我记得有的系统用树管连接表，但没有手头资料，不写具体哪个）。

## 对上哪条硬条件

主要是 C8·一台机器上很多程序：很多互不相识的程序共用一个地址，包里没有 fd，只有四个数，所以要有一张全机共用的表，凭这四个数找到记录。次要是 C7·进程不一定在场：这张表指向的是连接记录，不是进程或 fd，进程被杀以后记录还在，包照样能找到它（第三篇 §2.1）。

## 待核

1. 表的格数：`alloc_large_system_hash` 在 `mm/` 里，手头源码里没有。按 `tcp.c:5301-5311` 的参数（每 128 KiB 内存一格）估是 32768，第三篇 H1 实测也是 32768；以实验时 `dmesg` 里 `Hash tables configured (established N ...)` 那一行为准。如果不是 32768，上面"端口 41768"那一条要改。
2. 锁的个数：算式里要用的 `L1_CACHE_BYTES`、`PAGE_SIZE`、`sizeof(spinlock_t)` 在 `arch/` 里，手头没有，写不出确切数字。
3. `sk_hash`（`sock_common` 偏移 8 一带）和 `skc_nulls_node`（注释写 `sk_refcnt` 在 128，`skc_nulls_node` 在它前面的 `skc_dontcopy_begin` 之后）是否在同一个缓存行：要在虚拟机上用 `pahole` 或看 `/sys/kernel/btf/vmlinux` 确认。这决定每步碰几个缓存行，也决定上面每步 10 到 30 纳秒的假设合不合理。
4. 每步沿链的耗时、bpftrace 的 fentry / fexit 开销：都要跑了才知道。
5. `lookup.bt` 的语法（`fexit` 里用 `args->hnum` 和 `retval`，`delete(@t[tid])`）没有在真机上跑过；`__inet_lookup_established` 是外部函数，调用者在别的文件里，应该能挂 fentry，但要看虚拟机上 `bpftrace -l 'fentry:__inet_lookup_established'` 是否有。
6. N = 50000 在 55 秒内能不能长到：按每步 10 到 20 纳秒算，需要 37 到 75 秒，超出上限的话只会长到某个更小的数，脚本照常往下量。
7. 内核有没有开 `CONFIG_NET_NS`：开着才有命名空间，这台虚拟机前几篇都在用命名空间，应该开着；没开的话 `net_eq` 恒为真（`include/net/net_namespace.h:332-334`）。
8. 握手的第三个包到达时，`tcp_check_req` 里是否还有沿链走的步骤：这份记录里只读到 `tcp_v4_syn_recv_sock` 走替换分支（`net/ipv4/tcp_ipv4.c:1789`、`net/ipv4/inet_hashtables.c:722-725`），`tcp_check_req` 在 `net/ipv4/tcp_minisocks.c`，这次没有读；如果那里还有一次沿链的查找，建连接的步数要多算一次。
9. 客户端临时端口 9000 和 41768 恰好被用到时的影响，见"会干扰结果的因素"。
10. 清理时服务端先退出、发 RST 的顺序是否真的让客户端一侧的查找很短：这个只影响清理用多久，不影响结果。
