## §8 三个入口

先说结论：收包软中断一次调用有两层上限：里层 300 个包或 2 个滴答，外层 2 毫秒或 10 次，超了交给调度器管的线程。这次去掉里层的判断，并让一轮取满的收包队列在同一次调用里接着收。灌包 6 秒、队列一直不空时，同一个 CPU 上每 1 毫秒醒一次的程序最晚晚醒：没改的内核 12.3 毫秒，改过的 6002 毫秒；队列有时空下来的那一组是 2.1 到 4.8 秒。没改的内核里，300 个包的判断 11 遍一次也没触发。最接近的硬条件是 C8·一台机器上很多程序。

### §8.1 它在源码里是什么

三个入口里，收包这个入口跑在软中断里：包到了，内核找一个时刻插进来处理，这段活不算在任何程序头上（第三篇 §2.4）。在 7.0 里它落在两样东西上：每个 CPU 一份的收包数据（`softnet_data`，里面有这个 CPU 的收包队列和一条等着被轮询的链表），和全机共用的一块设置（`net_hotdata`，里面是几个上限）。

因为 C7·进程不一定在场，包到的时候不能等程序，所以收包要放进软中断；因为软中断不算在任何程序头上，调度器按程序算时间，管不到它，而 CPU 是这台机器上所有程序共用的（最接近 C8·一台机器上很多程序：要有一份大家共用的规矩），一个 CPU 一直在收包，上面的程序就一直等。要解决的是不让收包独占一个 CPU，所以有了两个上限：一次最多 300 个包，最多跑 2 个滴答（滴答是内核计时的一格，这台机器上是 1 毫秒，§2.1）。300 这个数怎么来的，第四篇 §8.3 查到的是：它最早是 1.1.73 里收包队列的长度，2.3.43 起被拿来当一次处理的上限，为什么这样用，没有找到说明。2 个滴答的理由在源码注释里，§8.2 会给出。

| 结构体 | 字段 | 文件和行号 | 是什么 |
|---|---|---|---|
| `net_hotdata` | `netdev_budget` | `include/net/hotdata.h:41`，初值 `net/core/hotdata.c:14` | 一次收包软中断最多收多少个包，初值 300 |
| `net_hotdata` | `netdev_budget_usecs` | `include/net/hotdata.h:42`，初值 `net/core/hotdata.c:16` | 最长跑多少微秒，换成滴答来比；HZ 为 1000 时是 2000 微秒 |
| `net_hotdata` | `max_backlog` | `include/net/hotdata.h:44`，初值 `net/core/hotdata.c:19` | 每个 CPU 的收包队列最多排多少个包，初值 1000，满了就丢 |
| `net_hotdata` | `dev_rx_weight` | `include/net/hotdata.h:47`，初值 `net/core/hotdata.c:22` | 收包队列这个轮询对象一轮最多取多少个包，初值 64；这一轮的额度存在轮询对象的 `weight` 里（`include/linux/netdevice.h:392`） |
| `softnet_data` | `poll_list` | `include/linux/netdevice.h:3517` | 这个 CPU 上等着被轮询的对象的链表 |
| `softnet_data` | `input_pkt_queue`、`process_queue` | `include/linux/netdevice.h:3562`、`include/linux/netdevice.h:3518` | 收包队列的两段：别的 CPU 往前一段放包，本 CPU 把包挪到后一段，逐个往上交 |
| `softnet_data` | `backlog` | `include/linux/netdevice.h:3564` | 每个 CPU 一个的轮询对象（NAPI），挂在 `poll_list` 上；它的 `poll` 是 `process_backlog`（`net/core/dev.c:13266`） |
| `softnet_data` | `time_squeeze` | `include/linux/netdevice.h:3523`，加 1 的地方 `net/core/dev.c:7938` | 因为包数或时间用完而停下的次数，`/proc/net/softnet_stat` 的第 3 列（`net/core/net-procfs.c:150`） |

收包队列在源码里也叫 backlog，和 §9 讲的连接记录上的待办队列是两样东西。下面两段摘录，一段是这个 CPU 的收包数据的开头，一段是全机那块设置里的初值。

源码 `include/linux/netdevice.h:3516-3523`：

```c
struct softnet_data {
	struct list_head	poll_list;
	struct sk_buff_head	process_queue;
	local_lock_t		process_queue_bh_lock;

	/* stats */
	unsigned int		processed;
	unsigned int		time_squeeze;
```

源码 `net/core/hotdata.c:14-22`：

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

![§8 源码里的这条路](pics/05-04-softirq-path.svg)

图从左到右是一个包的路：发包程序所在的 CPU 把包放进 CPU 2 的收包队列，CPU 2 的软中断一轮一轮轮询它；红色是这次改的两处，下面一排是原来停下以后的去处。

### §8.2 顺着一条路读下来

这个实验里包的来路是这样的：发包程序在 CPU 0、1、3 上调 send，包经过 client、router 两个命名空间的虚拟网卡，在发包程序所在的 CPU 上走完；到 server 一侧的虚拟网卡以后，RPS（把一块网卡收到的包按设置分给指定的 CPU 处理；实验里指到 CPU 2）把包放进 CPU 2 的收包队列，并发一个核间中断（IPI，一个 CPU 叫另一个 CPU）。这一段是读源码得到的，日志里没有逐跳跟踪。调用链：

```
__netif_rx                      net/core/dev.c:5704    （虚拟网卡 veth 把包交上来）
  enqueue_to_backlog            net/core/dev.c:5345    （放进 CPU 2 的收包队列）
    napi_schedule_rps           net/core/dev.c:5256    （队列从空变非空时叫 CPU 2）
rps_trigger_softirq             net/core/dev.c:5226    （CPU 2 上核间中断的处理函数）
  ____napi_schedule             net/core/dev.c:4942    （把 backlog 挂上 poll_list，置上收包软中断）
handle_softirqs                 kernel/softirq.c:579
  net_rx_action                 net/core/dev.c:7890    （被改的判断在 net/core/dev.c:7935）
    napi_poll                   net/core/dev.c:7762
      __napi_poll               net/core/dev.c:7695
        process_backlog         net/core/dev.c:6623
          __netif_receive_skb   net/core/dev.c:6274    （往上交给 IP 层、UDP 层）
```

第一站，`net_rx_action` 进来先定两个上限：

源码 `net/core/dev.c:7890-7898`：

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
```

`time_limit` 是现在的滴答数加上 `netdev_budget_usecs` 折成的滴答数，`budget` 是 300。

第二站，循环的出口。`list` 装这一次要轮询的对象；`repoll` 装轮询过一轮、额度用满、还想再轮询的对象。

源码 `net/core/dev.c:7912-7925`：

```c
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
```

`list` 空了：`repoll` 也空，就看有没有新来的，没有整个函数结束；`repoll` 不空，不管额度还剩多少，走到 7925 行的 `break` 退出循环。也就是说，一个对象这一轮用满额度，就被放进 `repoll`，要等下一次软中断才再轮询。哪样对象会用满额度？收包队列这个对象每轮最多取 64 个，取满就返回，返回值正好等于额度：

源码 `net/core/dev.c:6647-6650`：

```c
			if (++work >= quota) {
				rps_input_queue_head_add(sd, work);
				return work;
			}
```

`__napi_poll` 看到返回值等于额度，就把这个对象标成要再轮询（`*repoll = true`，`net/core/dev.c:7757`），`napi_poll` 再把它放进 `repoll`（`net/core/dev.c:7780`）。

第三站，轮询一个对象，从 `budget` 里减掉它收的包数，再判断要不要停：

源码 `net/core/dev.c:7928-7940`：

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
```

包数用完或者到了 `time_limit`，记一次 `time_squeeze`，退出。注释说让它最多跑 2 个滴答，平均延迟是 1.5/HZ。但在这条路上，一个收包队列一轮最多 64 个，用满进 `repoll`，`list` 空了，在 7925 行就退出了，300 个包和 2 个滴答的判断根本轮不到。这是读源码得到的，§8.4 的日志会验证。

退出以后，没轮询完的对象放回 `poll_list`，只要它不空就重新置上收包软中断的标记（`net/core/dev.c:7945` 到 `net/core/dev.c:7949`），等于告诉外面一层：还有活。

第四站，外面一层。`net_rx_action` 返回以后，`handle_softirqs` 看还有没有待处理的软中断，它自己也有两个上限：2 毫秒和重来 10 次（`kernel/softirq.c:543`、`kernel/softirq.c:544`）。这两个数，上面的注释只说是实验定下来的，没有写是什么实验（`kernel/softirq.c:538`）。超过以后的去向：

源码 `kernel/softirq.c:637-646`：

```c
	local_irq_disable();

	pending = local_softirq_pending();
	if (pending) {
		if (time_before(jiffies, end) && !need_resched() &&
		    --max_restart)
			goto restart;

		wakeup_softirqd();
	}
```

又有活、还没到 2 毫秒、没有别的任务要调度、重启次数没用完，就再来一轮；否则调 `wakeup_softirqd` 叫醒这个 CPU 的 ksoftirqd 线程（每个 CPU 一个、专门跑软中断的内核线程，调度器能管它，2001 年加进来的，第四篇 §8.3），自己退出。线程函数 `run_ksoftirqd` 也调 `handle_softirqs`，每次跑完调一次 `cond_resched`（都在 `kernel/softirq.c` 的 1055 到 1068 行），这时调度器才有机会把 CPU 切给别的程序。所以没改的内核有两层：里层 300 个包或 2 个滴答，对这条路碰不到；外层 10 次或 2 毫秒，超了交给调度器能管的线程。外层的作用是读源码得到的，这次没有单独量。

### §8.3 改的那一处

改了同一个函数里的两处：去掉"300 个包或 2 个滴答就停"的判断；用满额度的对象不再留到下一次软中断，在这一次调用里接着轮询。这个补丁没有"只在不是初始网络命名空间的连接上生效"的条件，对全机生效。

```diff
--- a/net/core/dev.c
+++ b/net/core/dev.c
@@ -7921,6 +7921,11 @@
 					goto start;
 				if (!sd_has_rps_ipi_waiting(sd))
 					goto end;
+			}
+			/* tcp-lab 04: 一轮用满额度的收包点不等下一次软中断，放回队列，在这一次调用里接着收 */
+			if (!list_empty(&repoll)) {
+				list_splice_init(&repoll, &list);
+				continue;
 			}
 			break;
 		}
@@ -7932,8 +7937,9 @@
 		 * Allow this to run for 2 jiffies since which will allow
 		 * an average latency of 1.5/HZ.
 		 */
-		if (unlikely(budget <= 0 ||
-			     time_after_eq(jiffies, time_limit))) {
+		/* tcp-lab 04: 300 个包 / 2 个滴答的上限永远不触发 */
+		if (0 && unlikely(budget <= 0 ||
+				  time_after_eq(jiffies, time_limit))) {
 			/* Pairs with READ_ONCE() in softnet_seq_show() */
 			WRITE_ONCE(sd->time_squeeze, sd->time_squeeze + 1);
 			break;
```

为什么带不了命名空间的条件。`net_rx_action` 是整个 CPU 的软中断：一个 CPU 同时在处理所有命名空间来的包，`budget` 是这一次调用里所有包共用的一个计数，包属于哪个命名空间，要到往下好几层才看得到。要给"只对实验的命名空间生效"写一个判断，就得先把包拆开看，而这个判断管的恰恰是拆包之前的事。这是读源码得到的结论，没有试着写过带条件的版本。所以这个补丁对全机生效，包括虚拟机自己的连接所在的 CPU；§2.2 已经说过这是十二处里唯一的例外。风险是灌包期间落在 CPU 2 上的别的程序都得等，所以灌包最长限制 10 秒（`run.sh` 里的上限），先在改过的内核上灌 2 秒、4 秒各一遍再灌 6 秒（晚醒最大 1.37 秒和 2.45 秒，`mod-nobt-s2-summary.txt`、`mod-nobt-s4-summary.txt`）。

第二处为什么非加不可。只去掉第一处的判断，对这条路没有任何变化：收包队列一轮最多 64 个，用满进 `repoll`，`list` 空了，循环在 7925 行就退出，根本没有走到那个判断。所以补丁在 `break` 前面加了一处：`repoll` 里有对象，就并回 `list`，`continue`，让它在这一次调用里接着被轮询。两处合起来，只要队列一直不空，`net_rx_action` 就不返回。

同一件事别处还有没有把关：外层 `handle_softirqs` 的 2 毫秒和 10 次不改，它在 `net_rx_action` 返回以后才数，不返回就轮不到它；一轮取 64 个的额度 `dev_rx_weight` 不改，去掉的是"一次软中断里最多轮询几轮"，不是"一轮取几个"。线程化收包（`napi_threaded_poll`，`net/core/dev.c:7863`；backlog 线程要启动参数 `thread_backlog_napi`，`net/core/dev.c:215`）这次没有开：两个内核的 `/proc/cmdline` 里都没有这个参数（`base-env.log`、`mod-env.log`），实时抢占（PREEMPT_RT）也没开（§2.1）。

### §8.4 两种内核各跑一遍

搭法：三个命名空间 client、router、server，两段虚拟网线，不加延迟、不加丢包、不限速（这一节要的是收包的 CPU 忙不忙，不是链路）。实验机 4 个 CPU：三个灌包程序 flood 钉在 CPU 0、1、3，在 client 里往 server 的 UDP 9000 端口连续发 18 字节的小包，各发 6 秒；server 一侧网卡的 RPS 指到 CPU 2；CPU 2 上另有一个 ticker，每 1 毫秒醒一次，每次记下比应醒的时刻晚了多少。server 入口链里加 60 条永远不命中的计数规则（nft，Linux 的包过滤规则），让 CPU 2 处理每个包慢一点；sink.py 占着 9000 端口但不读，包到了 UDP 层就因为接收缓冲区满而丢（nstat 里 UdpRcvbufErrors 12575373、UdpInDatagrams 0，来自 `base-flood.log`）。

步骤：

1. 搭好三个命名空间，设好 RPS，加规则；env 日志记下当时的可调项和启动参数：`netdev_budget` 300、`netdev_budget_usecs` 2000、`dev_weight` 64、`netdev_max_backlog` 1000，启动参数里没有 `thread_backlog_napi`。
2. 先不灌包，ticker 在 CPU 2 上量 3 秒，作底；再读灌包前的 `softnet_stat`（CPU 2 那一行）、`/proc/softirqs`、ksoftirqd/2 的 CPU 时间；按需起 bpftrace（内核跟踪工具），数 CPU 2 上每次 `net_rx_action` 的时长、收的包数、进来时 CPU 上正在跑的程序名。
3. 起 ticker，三个 flood 各发 6 秒。灌完再读一遍，取 dmesg 末尾查有没有 rcu、stall、lockup、hung。
4. 每个内核、每种条件跑 3 遍。不开 bpftrace 的一组用来看 ticker 晚醒（探针会拖慢 CPU 2）；另跑 300 条规则的一组，让每个包更慢；没改的内核另跑一遍把两个上限的可调项都调到 1000000 的对照。

![§8 实验：灌包 6 秒，CPU 2 上的程序晚醒多久](pics/05-04-softirq-exp.svg)

图上两栏对着画同一条路：没改的内核里 CPU 2 的软中断每次收一轮 64 个就返回，ticker 最多晚醒十几毫秒；改过的内核里 300 条规则那一组，软中断 6 秒不返回，ticker 一次醒不过来。

结果（没改的内核是 7.0.0-lab00，改过的是 7.0.0-lab04；晚醒是 ticker 在灌包那 6 秒里量到的最大值；格子里写中位数和范围，或者几遍各是多少，只有一个数的是只跑了一遍）：

| 量 | 没改的 7.0.0-lab00 | 改过的 7.0.0-lab04 |
|---|---|---|
| 300 条规则，不开 bpftrace，晚醒最大（3 遍） | 12.3 毫秒（5.4 到 33.1） | 6002 毫秒（6001 到 6003） |
| 60 条规则，不开 bpftrace，晚醒最大（3 遍） | 11.4 毫秒（11.2 到 20.6） | 4548 毫秒（2119 到 4823） |
| 60 条规则，开 bpftrace，晚醒最大（3 遍） | 11.0 毫秒（5.9 到 52.6） | 11.1 毫秒（10.2 到 12.4） |
| 没灌包时晚醒最大（所有遍） | 0.07 到 3.06 毫秒 | 0.07 到 1.53 毫秒 |
| ticker 错过的次数：60 条规则 / 300 条规则（不开 bpftrace） | 133 / 34 / 109；116 / 1895 / 2142 | 5999 / 5999 / 5989；6001 / 6003 / 6002 |
| `time_squeeze` 增量（CPU 2，所有遍） | 0（11 遍） | 0（12 遍） |
| 收包软中断（NET_RX）在 CPU 2 的次数增量（`/proc/softirqs`）：60 条规则 / 300 条规则 | 252586 到 256124；87515 到 90247 | 42 到 583；1 到 6 |
| ksoftirqd/2 的 CPU 时间增量（1/100 秒），不开 bpftrace：60 条规则 / 300 条规则 | 590 到 597；591 到 592 | 1 到 9；0 |
| 开 bpftrace，60 条规则：`net_rx_action` 的次数（3 遍） | 203423 / 210235 / 208419 | 202227 / 189058 / 243535 |
| 同上：一次最多收的包数；一次最长（微秒） | 127 / 126 / 119；217 / 184 / 222 | 18171 / 16731 / 22007；10761 / 10092 / 13068 |
| 开 bpftrace，300 条规则（1 遍）：次数；一次最多收的包数；一次最长 | 91841；64；263 微秒 | 8；5917695；6001655 微秒 |
| 收包队列满了丢的包（`softnet_stat` 第 2 列增量），不开 bpftrace：60 条规则 / 300 条规则 | 170 万 / 171 万 / 225 万；1407 万 / 1390 万 / 1380 万 | 205 万 / 186 万 / 156 万；1371 万 / 1340 万 / 1345 万 |

300 条规则、开 bpftrace 的那一遍，两个内核各取最要紧的几行（来自 `base-bt-r300-flood.log` 和 `mod-bt-r300-flood.log`，中间的直方图省略）。进来时 CPU 2 上正在跑的程序名是 `@comm`（`swapper/2` 是 CPU 2 空闲时的占位任务，`lima-guestagent` 是虚拟机自带的一个后台程序）：

```
flood_late_max_us=12207
@comm[ksoftirqd/2]: 91207
@max_pkts: 64
@max_us: 263
@runs: 91841
```

```
flood_late_max_us=6001796
@comm[ksoftirqd/2]: 1
@comm[swapper/2]: 3
@comm[lima-guestagent]: 4
@max_pkts: 5917695
@max_us: 6001655
@runs: 8
```

和预计对一下。

预计一：没改的内核里 `time_squeeze` 增量是 0，因为一个收包队列一轮最多 64 个，300 个包的判断轮不到。实际：没改的 11 遍、改过的 12 遍全是 0；把两个上限的可调项都调到 1000000 的那一遍也是 0，晚醒最大 16.8 毫秒，NET_RX 增量 256259，和没调的一样（`base-sysctl-nobt-summary.txt`、`base-sysctl-nobt-env.log`），所以只调这两个数没有用。收的包数也对得上：300 条规则那一遍，91841 次 `net_rx_action` 恰好调了 91841 次 `process_backlog`，一次最多 64 个；60 条规则那一遍，一次收 64 到 127 个的占 181815 / 203423（`base-flood.log` 的 `@pkts_per_run`）。

预计二：改过的内核里，队列一直不空时 CPU 2 不离开软中断，晚醒接近灌包时长。实际：300 条规则三遍 6001 到 6003 毫秒，开 bpftrace 的一遍 6002 毫秒，`net_rx_action` 只进来 8 次，最长一次 6001655 微秒、收了 5917695 个包。对上。晚醒等于灌包时长，是因为灌包一停，队列几毫秒内排空，函数才返回；这一点是从源码推的。软中断运行期间调度器不能把 CPU 切给别的程序，也是从源码推的，没有单独量。

预计三：60 条规则（默认）下也接近 6 秒。实际：不开 bpftrace 是 2119 到 4823 毫秒，没到 6 秒；但 ticker 错过的次数是 5989 到 5999，6 秒里几乎所有醒来的机会都丢了，只是分成几段：晚醒超过 50 毫秒的有 2 / 2 / 6 次（`flood_late_gt50ms`），最长一段是 2.1 到 4.8 秒。丢包 156 万到 205 万说明队列满过；队列有时空，是从丢包数推的，没有单独量。开 bpftrace 的那一组几乎看不出差别：晚醒 11.1 毫秒对 11.0 毫秒，丢包是 0（没改的内核是 5766 / 140 / 0），`net_rx_action` 照样返回（19 万到 24 万次，最长 10 到 13 毫秒）。探针拖慢了 CPU 2，也拖慢了灌包程序（发包速度 185 万到 190 万包每秒，不开时约 300 万），队列经常空。所以这个现象有前提：队列要一直不空。

预计四：没改的内核里 ticker 最晚晚醒 2 到 3 毫秒。对不上：实际 5.4 到 52.6 毫秒（60 条规则不开 bpftrace 是 11.2 到 20.6，开是 5.9 到 52.6，300 条规则是 5.4 到 33.1）。原因没有查清。能确认的两点：没灌包时 ticker 最大也晚醒 0.07 到 3.06 毫秒，实验机本身有噪声（两台实验机有时同时跑实验，共用一台电脑的 CPU，§2.5 第 3 条）；灌包时 ksoftirqd/2 在没改的内核里吃了约 5.9 秒的 CPU，几乎是整个灌包时长，ticker 要和它在调度器里轮流，这很可能是主要原因，但没有用调度跟踪证实。和时间有关的数只能看量级和范围。

预计五：每个包在 CPU 2 上约 3 微秒，三个灌包程序合计 37.5 到 75 万包每秒。对不上：64 个包一次 16 到 32 微秒（`base-flood.log` 的 `@dur_us`，194927 / 203423 次落在这一档），每个包约 0.25 到 0.5 微秒；灌包合计约 300 万包每秒（60 条规则不开 bpftrace，没改的 301 到 307 万，改过的 299 到 311 万，`flood_sent_pps`）。300 条规则时每个包约 1 微秒（`@total_us` 5921650 除以 `@total_pkts` 5877399）。所以默认的 60 条规则下，CPU 2 的处理速度和灌包速度接近，队列时满时空；要让队列一直满，得加到 300 条规则。

预计六：丢包数等于灌包总数减去 `processed` 增量。对上：不开 bpftrace 的 12 遍里两者的差都不超过 11 个包，没处理的包都是在收包队列满时被丢的。预计七：灌包期间机器不会卡死。对上：改过的内核灌 2、4、6 秒（含 300 条规则）都正常回来，23 份灌包日志的 dmesg 末尾都没有 rcu、stall、lockup、hung（各 `*-flood.log` 末尾）。为什么没有报警，没有查清：内核里几项卡死检测各自等多久，这次没有去核对。

软中断借谁的时间：灌包程序钉在 CPU 0、1、3，CPU 2 上的收包软中断一次也没有在 flood 名下跑过（`@comm` 里没有 flood）。没改的内核在队列一直满时（300 条规则），91207 / 91841 次（99%）的 `net_rx_action` 是在 `ksoftirqd/2` 里跑的，也就是外层上限用完以后交给了线程；60 条规则开 bpftrace 的第一遍，进来时 CPU 2 上是 `ksoftirqd/2` 103793 次、`swapper/2`（空闲）84126 次、ticker 4308 次，改过的内核是 178、180030、5309 次。改过的内核里几乎没有交给线程：灌 6 秒的各遍 ksoftirqd/2 的增量是 0 到 17（1/100 秒）；先试的灌 4 秒那一遍是 103，原因没有查清。为什么交给线程是读源码得到的，这次没有单独量。脚本中途改过一次（原先等 bpftrace 就绪的判断写错，那一遍的跟踪数据是空的，没有用），两个内核用到的日志都出自最后一版脚本（§2.4 第 1 条）。

这次量到的是什么：实验机是虚拟机，没有真网卡，也就没有硬件中断。CPU 2 上的收包软中断是发包程序所在 CPU 通过 RPS 发核间中断叫起来的，包已经走过 client、router、server 三个命名空间的虚拟网卡。量的是"同一个 CPU 上收包软中断一直不返回时，别的程序最多被拖多久"，不是真网卡的中断风暴，也不是一块网卡有多个轮询对象的情况：veth 没开 GRO（把连着到的小包合成一个大包；`ethtool` 的 `generic-receive-offload: off`，`base-env.log`），实验里没装 XDP 程序（挂在网卡驱动里、自己写的包处理程序），只有每个 CPU 一个的 backlog 这一个对象；多个对象同时在链表上时，300 个包的判断才会起作用，这次没有测。发包的 flood 是普通程序，用普通的 socket 调用 send 发合法的 UDP 包，没有自己造包、改包；所以没有测到的还有：来源地址伪造、格式不正常的包，以及 TCP 流量（TCP 的包在 UDP 之上还要查连接记录，每个包更重）。

### §8.5 不这样做，还能怎么做

| 做法 | 代价，或者违反哪条硬条件 | 谁这么做过 |
|---|---|---|
| 去掉上限，收包队列不空就一直收（这次实验做的） | 最接近的是违反 C8·一台机器上很多程序：CPU 是大家共用的，软中断不算在任何程序头上，调度器的公平管不到它。量到的：队列一直满时，同一个 CPU 上每 1 毫秒醒一次的程序最晚晚醒 6002 毫秒，没改的是 12.3 毫秒；ksoftirqd/2 的 CPU 时间增量 0，没改的是 591 到 592 | 第四篇 §8.3：2.0.0 里下半部的处理循环是"队列不空就一直处理"，没有数量和时间限制；2.2.0 才加上一个滴答的限制 |
| 收包放进内核线程，由调度器管 | 没有违反哪条硬条件，代价是多一次线程唤醒和切换；这次没有跑这一项，没有量到数。好处是收包也按公平计入，和别的程序平等竞争 | 源码里有两个开关：每个轮询对象一个线程（`napi_threaded_poll`，`net/core/dev.c:7863`，第四篇 §8.3 讲过 5.12 加入）和 backlog 线程（启动参数 `thread_backlog_napi`，`net/core/dev.c:215`）；PREEMPT_RT 的内核里它恒为真（`net/core/dev.c:224`）。各发行版默认开不开，没有核对过 |
| 不限制处理，限制进来的：队列排满就丢 | 它保护内存，不保护 CPU：量到的 300 条规则下，没改的内核也丢了 1380 万到 1407 万个包，丢是丢了，ticker 仍只晚醒约 12 毫秒。丢得起，靠 C1·发包带上指纹：TCP 的发送方会重发；这次灌的是 UDP，丢了就丢了 | 7.0 里已经有：`max_backlog`，队列超过就丢（`net/core/dev.c:5363`），记在 `softnet_stat` 第 2 列 |

7.0 选的是三样一起用：收包队列有长度上限，满了丢；里层 300 个包或 2 个滴答、外层 2 毫秒或 10 次，超了交给调度器管的线程。付出的代价是队列一直满时，CPU 2 的收包还是占满（ksoftirqd/2 吃了约 5.9 秒），包照样丢，只是其他程序能排上队；这次实验量到的是没改的内核里 ticker 晚醒约 12 毫秒，而不是 6 秒。

### §8.6 和硬条件对一下

| 硬条件 | 在这个零件上的意思 | 源码里对付它的是哪一处 |
|---|---|---|
| 最接近 C8·一台机器上很多程序 | CPU 是这台机器上所有程序共用的；收包不算在任何程序头上，一个 CPU 被收包灌满，上面的程序都得等；要有一份大家共用的上限 | 里层 `budget` 和 `time_limit`（`net/core/dev.c:7935`）；外层 `handle_softirqs` 的 2 毫秒和 10 次，超了叫醒 ksoftirqd（`kernel/softirq.c:645`） |
| C7·进程不一定在场 | 包到的时候程序可能不在，内核自己在软中断里收 | 收包软中断登记给 `net_rx_action`（`net/core/dev.c:13299`） |
| C1·发包带上指纹 | 收包队列满了丢包可以接受，TCP 的发送方会重发 | 入队时的长度判断（`net/core/dev.c:5363`） |

这里写"最接近"，是因为八条里没有一条直接说 CPU。第四篇 §8.7 按历史看，这几次加上限都不是被八条里的哪一条逼出来的，是用法变了、机器变了；这里按 7.0 的样子看，上限护着的是大家共用的 CPU，八条里最接近的是 C8·一台机器上很多程序。两处不冲突：一处说的是当年为什么改，一处说的是现在这个判断护着什么。300 个包和 2 个滴答这两个数本身，对不上八条里的哪一条。

这一节可以带走的做法：把一批活分成一轮一轮做，每轮设一个按量或按时间的上限，用不完就让出去、超了就交给外面一层去排队，不要让一批活做到队列空为止。它出现在这一节的两层上限，和 `net_rx_action` 超了以后重新置软中断标记的那几行。另一条：要放宽一个保护之前，先量它有没有真的起作用。这一节里 `time_squeeze` 在 23 遍里全是 0，把两个上限调到 1000000 结果也一样，从这些数看，真正管住收包的是 64 个一轮和外层的 ksoftirqd，不是 300 个包。

问题：三个入口都会进到同一份连接记录里，可能同时碰它，怎么不撞？这是 §9 一把锁和待办队列的事。
