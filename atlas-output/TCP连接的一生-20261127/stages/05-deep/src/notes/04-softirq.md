# 04 softirq：调研记录

## 一句话

收包的软中断（NET_RX_SOFTIRQ，处理函数 `net_rx_action`）每次进来最多处理 `netdev_budget` = 300 个包，并且最多跑 `netdev_budget_usecs` = 2000 微秒（`CONFIG_HZ`=1000 时是 2 个时钟节拍）。这次改的是 `net/core/dev.c` 的 `net_rx_action`：让这条"用完就退出"的判断永远不成立。

读源码发现一件任务单没料到的事：veth 的包走的是每个 CPU 一个的 backlog 队列（`process_backlog`），它一次最多取 64 个包（`dev_rx_weight`），用满以后会被放进 `repoll` 链表，而 `list` 空了、`repoll` 非空时循环在 `net/core/dev.c:7925` 直接 `break`。所以对这条路径，300 个包和 2 毫秒的判断根本轮不到起作用，只去掉它不会有任何变化。补丁因此多改一处：用满配额的 NAPI 放回 `list` 接着轮询。两处合起来，`net_rx_action` 在队列不空的时候不再自己退出。

预计：没改的内核里，CPU 2 上每 1 毫秒醒一次的程序最晚晚醒 2 到 3 毫秒左右；改过的内核里，灌包期间 CPU 2 一直待在这个软中断里，晚醒的时间接近整个灌包时长（6 秒）。

## 结构

| 结构体 | 字段 | 位置 | 白话说它是什么 |
|---|---|---|---|
| `net_hotdata` | `netdev_budget` | `include/net/hotdata.h:41`，初值 `net/core/hotdata.c:14` = 300 | 一次收包软中断最多处理的包数 |
| `net_hotdata` | `netdev_budget_usecs` | `include/net/hotdata.h:42`，初值 `net/core/hotdata.c:16` = `2 * USEC_PER_SEC / HZ` | 一次收包软中断最长跑多少微秒；HZ=1000 时是 2000 |
| `net_hotdata` | `max_backlog` | `include/net/hotdata.h:44`，初值 `net/core/hotdata.c:19` = 1000 | 每个 CPU 的 backlog 队列最多排多少个包，满了就丢 |
| `net_hotdata` | `dev_rx_weight` | `include/net/hotdata.h:47`，初值 `net/core/hotdata.c:22` = 64 | backlog 这个 NAPI 一轮最多取多少个包 |
| `softnet_data` | `poll_list` | `include/linux/netdevice.h:3517` | 这个 CPU 上等着被轮询的 NAPI 链表 |
| `softnet_data` | `process_queue` / `input_pkt_queue` | `include/linux/netdevice.h:3518` / `3562` | backlog 的两段队列：别的 CPU 往 `input_pkt_queue` 放，本 CPU 取出来挪到 `process_queue` 再处理 |
| `softnet_data` | `processed` | `include/linux/netdevice.h:3522`，加一处 `net/core/dev.c:5985` | 进到 `__netif_receive_skb_core` 的包数；`softnet_stat` 第 1 列 |
| `softnet_data` | `time_squeeze` | `include/linux/netdevice.h:3523`，加一处 `net/core/dev.c:7938` | `net_rx_action` 因为用完包数或时间而退出的次数；`softnet_stat` 第 3 列 |
| `softnet_data` | `received_rps` | `include/linux/netdevice.h:3528` | 被别的 CPU 通过 RPS 用 IPI 叫起来的次数；`softnet_stat` 第 10 列 |
| `softnet_data` | `in_net_rx_action` | `include/linux/netdevice.h:3529` | 这个 CPU 正在 `net_rx_action` 里的标记 |
| `softnet_data` | `backlog` | `include/linux/netdevice.h:3564` | 每个 CPU 一个的 NAPI，`poll` 是 `process_backlog`（`net/core/dev.c:13266`），`weight` 初值 `weight_p`（`net/core/dev.c:13267`） |
| `napi_struct` | `weight` | `include/linux/netdevice.h:392` | 这个 NAPI 一轮的配额，`__napi_poll` 拿它当 `poll` 的第二个参数 |

`/proc/net/softnet_stat` 每行的列：`net/core/net-procfs.c:145-155` 里依次是 `processed`、丢包数、`time_squeeze`，第 4 到 9 列固定写 0，然后是 `received_rps`（第 10 列）、`flow_limit_count`、队列长度、CPU 编号（第 13 列）、`input_qlen`、`process_qlen`。所以第 3 列是 `time_squeeze`（"用完上限"的次数）。


`include/linux/netdevice.h:3516-3530`

```c
struct softnet_data {
	struct list_head	poll_list;
	struct sk_buff_head	process_queue;
	local_lock_t		process_queue_bh_lock;

	/* stats */
	unsigned int		processed;
	unsigned int		time_squeeze;
#ifdef CONFIG_RPS
	struct softnet_data	*rps_ipi_list;
#endif

	unsigned int		received_rps;
	bool			in_net_rx_action;
	bool			in_napi_threaded_poll;
```

`net/core/hotdata.c:14-22`

```c
	.netdev_budget = 300,
	/* Must be at least 2 jiffes to guarantee 1 jiffy timeout */
	.netdev_budget_usecs = 2 * USEC_PER_SEC / HZ,

	.tstamp_prequeue = 1,
	.max_backlog = 1000,
	.qdisc_max_burst = 1000,
	.dev_tx_weight = 64,
	.dev_rx_weight = 64,
```


## 主路径

包怎么进到 CPU 2 的收包软中断（server 一侧 eth0 配了 RPS，指到 CPU 2）：

```
灌包进程(CPU 0/1/3)：send → ... → veth_xmit                          drivers/net/veth.c:347
  → veth_forward_skb                                                  drivers/net/veth.c:320
     (没有 XDP、没开 GRO 时 use_napi 为假，走 __netif_rx)             drivers/net/veth.c:373-379
  → __dev_forward_skb；__netif_rx → netif_rx_internal                 net/core/dev.c:2450；5704；5664
  → get_rps_cpu：按 rps_cpus 位图挑出 CPU 2                           net/core/dev.c:5089，挑 CPU 在 5174-5179
  → enqueue_to_backlog：放进 CPU 2 的 input_pkt_queue，队列从空变非空时
     napi_schedule_rps                                                net/core/dev.c:5345；5256
  → 目标不是本 CPU：挂进本 CPU 的 rps_ipi_list，等本 CPU 的
     net_rx_action 结束时 net_rps_action_and_irq_enable 发 IPI         net/core/dev.c:5266-5275；6597；6580
CPU 2：IPI 的处理函数 rps_trigger_softirq → ____napi_schedule         net/core/dev.c:5226；4942
  把 backlog 挂到 CPU 2 的 poll_list，置上 NET_RX 软中断标记
  → irq_exit → invoke_softirq → __do_softirq → handle_softirqs         kernel/softirq.c:713-723；487-504；654-656；579
  → h->action() 即 net_rx_action（open_softirq 登记）                  net/core/dev.c:7890；13299
  → napi_poll → __napi_poll → process_backlog(quota = 64)              net/core/dev.c:7762；7695；6623
  → __netif_receive_skb → ... → ip_rcv → udp_rcv                       net/core/dev.c:6274
```

其中"灌包进程所在 CPU 上先把 router 那一跳走完"这一步，也是这个结构：灌包进程的 `send` 把包交给 client 的 veth，包在本 CPU 的 backlog 里排队，`local_bh_enable` 时在本 CPU 的软中断里走 router 转发，再交给 server 一侧的 veth，这一步才通过 RPS 去了 CPU 2（`net/core/dev.c:5664-5694`）。

第一段：`net_rx_action` 的开头（配额和时间上限是在这里定的）。


`net/core/dev.c:7890-7926`

```c
static __latent_entropy void net_rx_action(void)
{
	struct softnet_data *sd = this_cpu_ptr(&softnet_data);
	unsigned long time_limit = jiffies +
		usecs_to_jiffies(READ_ONCE(net_hotdata.netdev_budget_usecs));
	struct bpf_net_context __bpf_net_ctx, *bpf_net_ctx;
	int budget = READ_ONCE(net_hotdata.netdev_budget);
	LIST_HEAD(list);
	LIST_HEAD(repoll);

	bpf_net_ctx = bpf_net_ctx_set(&__bpf_net_ctx);
start:
	sd->in_net_rx_action = true;
	local_irq_disable();
	list_splice_init(&sd->poll_list, &list);
	local_irq_enable();

	for (;;) {
		struct napi_struct *n;

		skb_defer_free_flush();

		if (list_empty(&list)) {
			if (list_empty(&repoll)) {
				sd->in_net_rx_action = false;
				barrier();
				/* We need to check if ____napi_schedule()
				 * had refilled poll_list while
				 * sd->in_net_rx_action was true.
				 */
				if (!list_empty(&sd->poll_list))
					goto start;
				if (!sd_has_rps_ipi_waiting(sd))
					goto end;
			}
			break;
		}
```


这一段在做什么：进来时记下"现在 + 2000 微秒折成的节拍数"和 300 这个包数（7893-7896）。`poll_list` 整个挪到局部的 `list`（7904）。循环里每次取 `list` 的第一个 NAPI。当 `list` 空了（7912）：若 `repoll` 也空，就看 `poll_list` 有没有新来的，没有就结束（7913-7923）；若 `repoll` 不空，也走到 7925 的 `break`。

第二段：轮询一个 NAPI，然后判断要不要退出，以及退出之后怎么办。


`net/core/dev.c:7927-7956`

```c

		n = list_first_entry(&list, struct napi_struct, poll_list);
		budget -= napi_poll(n, &repoll);

		/* If softirq window is exhausted then punt.
		 * Allow this to run for 2 jiffies since which will allow
		 * an average latency of 1.5/HZ.
		 */
		if (unlikely(budget <= 0 ||
			     time_after_eq(jiffies, time_limit))) {
			/* Pairs with READ_ONCE() in softnet_seq_show() */
			WRITE_ONCE(sd->time_squeeze, sd->time_squeeze + 1);
			break;
		}
	}

	local_irq_disable();

	list_splice_tail_init(&sd->poll_list, &list);
	list_splice_tail(&repoll, &list);
	list_splice(&list, &sd->poll_list);
	if (!list_empty(&sd->poll_list))
		__raise_softirq_irqoff(NET_RX_SOFTIRQ);
	else
		sd->in_net_rx_action = false;

	net_rps_action_and_irq_enable(sd);
end:
	bpf_net_ctx_clear(bpf_net_ctx);
}
```


这一段在做什么：`napi_poll` 返回这个 NAPI 实际处理的包数，从 `budget` 里减掉（7929）。包数用完或者时间到了，记一次 `time_squeeze` 并退出（7935-7940）。退出后，没轮询完的 NAPI（`list`、`poll_list`、`repoll` 三处）都放回 `sd->poll_list`，只要它不空就重新置上 NET_RX 软中断标记（7945-7949），等下一次软中断再来。为什么这么做：配额用完不能就这么丢下，所以放回去重来；但"重来"是通过再次置标记，不是在这个函数里接着跑，这就给外面一层（`handle_softirqs`、ksoftirqd）留出了决定要不要继续的机会。

第三段：为什么 backlog 一次只处理 64 个，以及用满以后的去向。


`net/core/dev.c:6623-6660`

```c
static int process_backlog(struct napi_struct *napi, int quota)
{
	struct softnet_data *sd = container_of(napi, struct softnet_data, backlog);
	bool again = true;
	int work = 0;

	/* Check if we have pending ipi, its better to send them now,
	 * not waiting net_rx_action() end.
	 */
	if (sd_has_rps_ipi_waiting(sd)) {
		local_irq_disable();
		net_rps_action_and_irq_enable(sd);
	}

	napi->weight = READ_ONCE(net_hotdata.dev_rx_weight);
	while (again) {
		struct sk_buff *skb;

		local_lock_nested_bh(&softnet_data.process_queue_bh_lock);
		while ((skb = __skb_dequeue(&sd->process_queue))) {
			local_unlock_nested_bh(&softnet_data.process_queue_bh_lock);
			rcu_read_lock();
			__netif_receive_skb(skb);
			rcu_read_unlock();
			if (++work >= quota) {
				rps_input_queue_head_add(sd, work);
				return work;
			}

			local_lock_nested_bh(&softnet_data.process_queue_bh_lock);
		}
		local_unlock_nested_bh(&softnet_data.process_queue_bh_lock);

		backlog_lock_irq_disable(sd);
		if (skb_queue_empty(&sd->input_pkt_queue)) {
			/*
			 * Inline a custom version of __napi_complete().
			 * only current cpu owns and manipulates this napi,
```


这一段在做什么：从 `process_queue` 里一个个取包交给 `__netif_receive_skb`，每处理一个 `work` 加一，到了 `quota`（就是 `weight` = 64）立即返回（6642-6651）。所以 `process_backlog` 一次返回的包数不会超过 64。返回值等于 `weight` 时，`__napi_poll` 认为这个 NAPI 还有活，把 `*repoll` 置为真（`net/core/dev.c:7695-7760`，具体在 7757），`napi_poll` 把它放进 `repoll`（7780）。这就是前面"单个 NAPI 时 300 个包的判断轮不到"的原因：一个 backlog 一轮最多 64，进 `repoll` 后 `list` 空，循环 7925 退出，用不到 300。

第四段：外面一层的上限（`kernel/softirq.c`），它在 `net_rx_action` 返回以后才起作用。


`kernel/softirq.c:579-584`

```c
static void handle_softirqs(bool ksirqd)
{
	unsigned long end = jiffies + MAX_SOFTIRQ_TIME;
	unsigned long old_flags = current->flags;
	int max_restart = MAX_SOFTIRQ_RESTART;
	struct softirq_action *h;
```

`kernel/softirq.c:634-652`

```c
	if (!IS_ENABLED(CONFIG_PREEMPT_RT) && ksirqd)
		rcu_softirq_qs();

	local_irq_disable();

	pending = local_softirq_pending();
	if (pending) {
		if (time_before(jiffies, end) && !need_resched() &&
		    --max_restart)
			goto restart;

		wakeup_softirqd();
	}

	account_softirq_exit(current);
	lockdep_softirq_end(in_hardirq);
	softirq_handle_end();
	current_restore_flags(old_flags, PF_MEMALLOC);
}
```


这一段在做什么：`handle_softirqs` 进来时算好 2 毫秒的截止时间，最多重启 10 次（579-584；常量在 `kernel/softirq.c:543-544`）。跑完一轮所有待处理的软中断后，如果又有新的待处理，且还没到 2 毫秒、没有需要调度出去的任务、重启次数没用完，就再来一轮；否则调 `wakeup_softirqd()` 叫醒这个 CPU 的 ksoftirqd 线程，自己退出（637-646）。ksoftirqd 的线程函数 `run_ksoftirqd`（1055-1068）再调 `handle_softirqs(true)`，每次跑完调 `cond_resched()`，这时 CPU 2 上别的任务才有机会被调度。

所以没改的内核里一共有两层：里层 `net_rx_action` 一次最多 300 个包 / 2 毫秒（对单个 backlog 实际是 64 个），外层 `handle_softirqs` 最多重启 10 次 / 2 毫秒。外层不认识网络，它只认"软中断标记又被置上了"。这就是两层限制都要看的原因：补丁改的是里层，外层没动，所以改过的内核里外层的限制也起不了作用——里层一直不返回，外层根本没机会数。

## 改的那一处

文件 `net/core/dev.c`，函数 `net_rx_action`，两处，共加 6 行、改 2 行：

1. 7935-7936 行，原来是
   `if (unlikely(budget <= 0 || time_after_eq(jiffies, time_limit))) {`
   改成
   `if (0 && unlikely(budget <= 0 || time_after_eq(jiffies, time_limit))) {`
   判断永远不成立。保留 `budget`、`time_limit` 两个变量的使用，编译不会出"变量设了没用"的警告。
2. 7925 行 `break;` 前面加：`list` 空了但 `repoll` 里还有用满配额的 NAPI 时，把 `repoll` 并回 `list`，`continue`。这样用满配额的 NAPI 接着被轮询。

为什么改这一行就够、为什么一处不够：只改第 1 处，对一个 backlog 的情况没有任何效果（见"主路径"第三段）。第 1 处去掉"包数 / 时间到了就退"，第 2 处去掉"每个 NAPI 一次调用里只轮询一次"，两处合起来，只要队列一直不空，`net_rx_action` 就不返回。

同一件事在别处还有没有把关：

- `kernel/softirq.c:543-544` 的 `MAX_SOFTIRQ_TIME`（2 毫秒）和 `MAX_SOFTIRQ_RESTART`（10 次）：不改。它在 `net_rx_action` 返回之后才数，`net_rx_action` 不返回，它就不起作用，没有必要一起改。
- `process_backlog` 的 64（`dev_rx_weight`，`net/core/hotdata.c:22`）：不改。去掉的是"一次软中断里最多轮询几轮"，不是"一轮取几个"。
- `net/core/dev.c:7811` 的 `napi_threaded_poll_loop` 和 `backlog` 线程（`thread_backlog_napi` 启动参数，`net/core/dev.c:208-215`）：线程化的收包，调度器能管，不在这次改动范围内。虚拟机默认不带这个启动参数（要在日志里核对 `/proc/cmdline`）；`CONFIG_PREEMPT_RT` 开着时 `use_backlog_threads()` 恒为真（`net/core/dev.c:224-227`），那样整个实验不成立，要核对。
- 该处没法限定在"非初始网络命名空间"：`net_rx_action` 是整个 CPU 的软中断，一个 CPU 上同时在处理所有命名空间的包，里面没有"这个包属于哪个连接"可判断。限定不了，说明如下。

改了以后的副作用：

- 只要某个 CPU 的收包队列一直不空，这个 CPU 就一直待在软中断里，上面的任务（包括虚拟机的 ssh、定时器软中断、RCU 回调）都得等。队列的上限是 `max_backlog` = 1000，灌包停了以后最多再处理 1000 个包，几毫秒内就会空，所以灌包必须有时间上限（脚本限制最长 10 秒；RCU 的 stall 警告默认是 21 秒一级，没有量过，见待核）。
- 对虚拟机自己的 ssh：ssh 的包走 virtio 网卡的 NAPI，处理它的 CPU 要是正好就是 CPU 2，灌包期间会卡住；结束以后恢复。RPS 只对 server 一侧的 veth 生效，不会把 ssh 的包指到 CPU 2。
- 其它 CPU（0、1、3）上的 `net_rx_action` 也被改了，但它们的队列很短（灌包进程自己的出包），每次很快就空，不受影响。

编译要注意的：`list_empty`（7912）、`list_splice_init`（7904）在这个函数里已经用过，不需要新头文件；`repoll`、`list` 都是 `net_rx_action` 里的局部链表（7897-7898）；`0 && unlikely(...)` 里 `unlikely` 仍然有定义，条件还是 `int`，不会有类型问题。

## 实验设计

拓扑：三个命名空间 client（10.0.1.2）、router（10.0.1.1 / 10.0.2.1，开转发）、server（10.0.2.2），两对 veth，不加延迟、不限速。server 的 eth0 上 `rps_cpus` 写成 `4`（CPU 2），`rps_needed` 开关随之打开（`net/core/net-sysfs.c:1010-1011`）。server 的 nft 入口链加 60 条永远不命中的计数规则，让 CPU 2 处理每个包更慢。server 里起一个只绑定 9000 端口、不读数据的 UDP 程序，免得每个包都引出一个"端口不可达"的回包。

步骤（`exp/04-softirq/run.sh`）：

1. `idle`：不灌包，CPU 2 上的 `ticker` 每 1 毫秒醒一次，量 3 秒，记晚醒的 p50 / p99 / 最大。
2. `flood`：三个 `flood` 进程钉在 CPU 0、1、3，各往 server 的 UDP 9000 发 18 字节的小包，6 秒。同时 `ticker` 钉在 CPU 2，bpftrace 量 CPU 2 上每次 NET_RX 软中断的时长。前后各读一次 `softnet_stat`（CPU 2 那一行）、`/proc/softirqs`、`ksoftirqd/2` 的 CPU 时间、`/proc/stat` 的 cpu2 行、`nstat` 的 UDP 计数。
3. 另一次对照：`BIGBUDGET=1 bash run.sh base-sysctl`，在没改的内核上用 sysctl 把 `netdev_budget` 和 `netdev_budget_usecs` 调到很大，看只放开这两个数够不够。

没改的内核预计：

- `time_squeeze` 增量 = 0。因为 CPU 2 上只有一个 backlog NAPI：一轮 64 个，`budget` 从 300 减到 236，没到 0；一轮 64 个包要花 64 × 3 微秒 ≈ 0.2 毫秒，到不了 2 个节拍。
- CPU 2 软中断占比接近 100%。
- `ticker` 晚醒：`ticker` 被定时器叫醒时 CPU 2 正在软中断里，等当次 `handle_softirqs` 退出：最多 10 轮 × 64 个包 × 每个包约 3 微秒 ≈ 1.9 毫秒，或者 2 毫秒的上限，取先到的。预计最大 2 到 3 毫秒，p50 在 1 毫秒上下。"每个包约 3 微秒"是估的：收包到 UDP 约 1.5 微秒 + 60 条 nft 规则 × 约 0.03 微秒；见待核。
- `ksoftirqd/2` 的 CPU 时间有增量（外层上限用完后线程接手）。
- bpftrace 量到的 NET_RX 软中断最长一次 ≈ 64 个包的时间 ≈ 0.2 毫秒。

改过的内核预计：

- `ticker` 晚醒的最大值接近灌包时长，约 5000 到 6000 毫秒；错过的次数 `flood_missed` 约 5000 以上。
- bpftrace 量到的 NET_RX 软中断最长一次也在秒的量级，次数很少。
- `time_squeeze` 增量 = 0（判断被关了）。
- `ksoftirqd/2` 几乎没有增量。
- 丢包：队列一直是满的，`softnet_stat` 第 2 列的增量约等于 灌包总数 − `processed` 增量。

"改过的内核会卡住"的前提是：三个灌包进程合起来的发包速度大于 CPU 2 的处理速度。算例（预计）：每个灌包进程一次 `send` 要走 client 的 UDP / IP / veth，再在本 CPU 软中断里走完 router 的转发，约 4 到 8 微秒，所以每个进程约 125 到 250 千包每秒，三个合起来约 375 到 750 千包每秒；CPU 2 每个包约 3 微秒，只能处理约 330 千包每秒。前者大于后者，队列就一直满。如果实测灌包速度低于处理速度，队列会时不时空掉，`net_rx_action` 随之返回，改前改后看不出差别：这时把 `NRULES` 调大（环境变量），让每个包更慢。

会干扰结果的因素：

- veth 上大包不拆，这里用 18 字节的包，所以每个包就是一个 skb，包数和 skb 数一致。
- 灌包进程在自己的 CPU 上还要处理 router 那一跳，所以灌包速度比单纯 `send` 慢；这是预计里已经算进去的。
- bpftrace 的 tracepoint 本身给 CPU 2 增加一点开销（每次软中断两次），不影响结论。
- 如果 virtio 网卡的中断落在 CPU 2 上，ssh 会在改过的内核里卡几秒。
- `ticker` 本身睡眠的精度：脚本把定时器松弛量设成 1 纳秒（`PR_SET_TIMERSLACK`），空闲时晚醒预计在几十微秒内；`idle` 步骤量的就是这个底。

## 不这样做还能怎么做

1. 去掉上限（这次做的）。违反 C8·一台机器上很多程序：软中断不属于任何程序，调度器的公平管不到它，一个 CPU 的收包被灌满，这个 CPU 上其余的程序和同一个软中断里排在后面的定时器（TIMER_SOFTIRQ，重发定时器就在里面，见第三篇 §2.4）都得等。C7·进程不一定在场 要求收包不靠进程，但没说它可以不让别人跑。现实里谁这么做：没有哪个正式的内核这么做，凭记忆，待核；早期（2.4 时代）软中断没有 ksoftirqd，凭记忆，待核。
2. 把收包挪到内核线程里，由调度器管。是什么：每个 NAPI 一个线程（`napi_threaded_poll`，`net/core/dev.c:7863`），或者 backlog 一个线程（`thread_backlog_napi`，`net/core/dev.c:208-215`）。代价：多一次线程唤醒和切换，延迟高一点、吞吐可能低一点；好处是收包也按 CFS 公平计入，和用户进程平等竞争。现实里谁这么做：源码里这两个开关都在；`CONFIG_PREEMPT_RT` 下 backlog 恒用线程（`net/core/dev.c:224-227`）。手头源码只能确认开关存在，各发行版默认开不开，待核。
3. 不限制处理，限制进来的：队列有上限，满了就丢。7.0 里已经有：`max_backlog`（`net/core/dev.c:5363-5365`），队列超过就丢，记进 `softnet_stat` 第 2 列。它和"限制处理"是两件事：它保护内存，不保护 CPU，也不保证别的任务能跑。能这么做依赖 C1·发包带上指纹：丢掉的包发送方会重发，所以丢得起。

## 对上哪条硬条件

主要是 C8·一台机器上很多程序：收包软中断占着 CPU 时，同一台机器上的所有程序都得等，所以得有一个对所有程序公平的上限。其次是 C7·进程不一定在场：收包的活不归任何进程，调度器按进程算时间，管不到它，只能由软中断自己设上限（里层 300 个包 / 2 毫秒，外层 10 次 / 2 毫秒，之后交给 ksoftirqd 让调度器管）。再次是 C1·发包带上指纹：软中断处理不过来、队列满了的时候丢包是可以接受的，发送方会补。

## 待核

1. 单个 backlog NAPI 时"里层 300 个包的判断用不上"这一结论是读源码得来的，要实测：没改的内核里 `time_squeeze` 增量是否真为 0。
2. 每个包在 CPU 2 上的处理时间（我估 3 微秒）和三个灌包进程的实际发包速度（估 375 到 750 千包每秒），都没有量过；它们决定改过的内核里队列是否一直不空。不行就调 `NRULES`。
3. 虚拟机内核是否 `CONFIG_PREEMPT_RT`、是否带 `thread_backlog_napi` 启动参数（实验开头 `env` 日志里会记 `/proc/cmdline`；RT 要另查 `uname -v`）。
4. `kernel/softirq.c` 的 `invoke_softirq` 在 arm64 上走 `__do_softirq` 还是 `do_softirq_own_stack`（取决于 `CONFIG_HAVE_IRQ_EXIT_ON_IRQ_STACK`，该配置的定义在 `<K>` 里没有 `arch/`，查不到）。两条路最后都进 `handle_softirqs`，不影响结论。
5. 改过的内核里 CPU 2 连续 6 秒不离开软中断，会不会触发 RCU stall 或 soft lockup 警告（默认超时 21 秒和 20 秒，来自记忆，待核；`<K>` 里没有 `kernel/rcu`、`kernel/watchdog.c`）。脚本在日志末尾用 `dmesg` 查有没有。
6. 在改过的内核里，用满配额的 NAPI 放回 `list` 之后，`sd->in_net_rx_action` 一直为真，别的 CPU 往这个 CPU 的队列放包时不会再发 IPI 去置标记（`net/core/dev.c:4974`、`5270-5273`）：本实验里队列一直非空所以没影响，但这个行为要在日志里（`received_rps` 增量）核对。
7. 多个 NAPI 同时在 `poll_list` 里时（例如 veth 开了 GRO、有 XDP，每个队列各一个 `xdp_napi`，见 `drivers/net/veth.c:373-379`、`1120`），300 个包的判断才会起作用。这次没有设计这一种实验；若要演示"300 个包到顶"（`time_squeeze` 增长），需要多队列、多个 NAPI 落在同一个 CPU 上，是下一步的事。
8. "只用 sysctl 把两个数调大够不够"的对照（`BIGBUDGET=1`）：预计和没改的内核一样（因为 7925 行的退出不看这两个数），要实测。
9. `netdev_budget` 的 sysctl 用 `proc_dointvec`、`netdev_budget_usecs` 用 `proc_dointvec_minmax`，只设了下限（`net/core/sysctl_net_core.c:568-597`）；`net/core/sysctl_net_core.c:39` 的下限是 2 个节拍对应的微秒数。
