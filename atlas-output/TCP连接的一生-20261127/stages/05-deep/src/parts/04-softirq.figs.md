# §8 两张图的规格

这一节只有一组搭法：三个命名空间、同一条数据路，60 条规则和 300 条规则只是 server 入口链上规则条数不同，没有第二组搭法不同的实验，所以不加图 C，两种条数都放进图 B。

## 图 A：pics/05-04-softirq-path.svg

标题：§8 一个包怎么走到 CPU 2 的软中断，在哪里被停下

副标题：上排是包从发包程序走到 CPU 2 的收包队列；中间一框是 CPU 2 上软中断一轮一轮轮询；红色是这次改的两处；最下一排是原来停下以后的去处。

版面：画布 1200 宽，高 760 左右。分三排，每排左上角写一句"谁在动"。

第一排（谁在动：发包程序所在的 CPU 0、1、3，借的是发包程序的时间）：三张卡片从左到右，灰蓝色箭头连起来。

1. 卡片"灌包程序 flood 调 send"。小字：CPU 0、1、3。字：包先经过 client、router 两个命名空间的虚拟网卡，在发包程序所在的 CPU 上走完（读源码得到的，日志里没有逐跳跟踪）。
2. 卡片"放进 CPU 2 的收包队列"。小字：`enqueue_to_backlog`（net/core/dev.c:5345）。卡片里画一条队列，标 `input_pkt_queue`，旁边小字"满 1000 个就丢，`max_backlog`（net/core/hotdata.c:19，判断在 net/core/dev.c:5363）"。
3. 卡片"队列从空变非空，叫 CPU 2"。小字：`napi_schedule_rps`（net/core/dev.c:5256），箭头上写"RPS 指到 CPU 2，发核间中断（IPI）"。

第二排：一个大框，框左上角写"谁在动：CPU 2 的收包软中断（借当时正在 CPU 2 上的任务的时间）"。框里从左到右：

4. 卡片"CPU 2 被叫起来，把收包队列的轮询对象挂上链表"。小字：`rps_trigger_softirq`（net/core/dev.c:5226）。字：`backlog` 挂上 `poll_list`，置上收包软中断。
5. 卡片"软中断一次进来"。小字：`handle_softirqs`（kernel/softirq.c:579）调 `net_rx_action`（net/core/dev.c:7890）。字：进来先定 `budget` = 300（net/core/hotdata.c:14，`netdev_budget`）、`time_limit` = 现在 + 2 个滴答（net/core/hotdata.c:16，`netdev_budget_usecs` = 2000 微秒，HZ 为 1000）。
6. 一个回环框，标题"循环：每次取 `list` 里的第一个对象"，里面两张小卡片：
   - 小卡片"轮询一个对象"。小字：`__napi_poll`（net/core/dev.c:7695）调 `process_backlog`（net/core/dev.c:6623）。字：一轮最多取 64 个（`dev_rx_weight`，net/core/hotdata.c:22；`weight`），每个包交给 `__netif_receive_skb`（net/core/dev.c:6274），往上是 IP 层、UDP 层。
   - 小卡片"从 `budget` 里减掉这次收的包数"。
7. 回环框右边两个菱形判断，竖着排：
   - 上面的菱形"`list` 空了，`repoll` 里还有用满额度的对象？"（net/core/dev.c:7912 到 7925）。用满 64 个的对象进 `repoll`。红色加粗边框，红色标签"改的第二处：`repoll` 并回 `list`，`continue`，在这一次调用里接着轮询"。标签右边灰色小字"原来：走到 7925 行 `break`，退出循环"。
   - 下面的菱形"`budget` 用完了，或者到了 `time_limit`？"（net/core/dev.c:7935）。红色加粗边框，红色标签"改的第一处：`0 &&`，永远不成立"。标签右边灰色小字"原来：记一次 `time_squeeze`（net/core/dev.c:7938），退出循环"。

箭头：4 到 5 到 6 的小卡片；上面菱形"是"（原来）向下指到第三排左边的卡片 8；上面菱形"是"（改过）和下面菱形"不成立"都用红色箭头回到回环框入口，箭头上写"改过的内核：不返回，队列不空就一直在这里"；下面菱形"成立"（原来）也指到卡片 8。

第三排：两个去处。

8. 左边卡片（灰蓝色，标"没改的内核"）"退出，放回链表，重新置软中断标记"。小字：net/core/dev.c:7945 到 7949。再画一根箭头指向卡片"外面一层 `handle_softirqs`：又有活、没到 2 毫秒、没有别的任务要调度、重启不到 10 次，就再来一轮；否则叫醒 ksoftirqd"（kernel/softirq.c:543、544，637 到 646，`wakeup_softirqd` 在 645）。再指向卡片"ksoftirqd/2 线程里接着收"，小字"每次跑完 `cond_resched`，调度器才能把 CPU 切给别的程序"（kernel/softirq.c:1055 到 1068）。线程卡片旁边写"没改的内核，300 条规则：`net_rx_action` 91207 / 91841 次在 ksoftirqd/2 里跑（base-bt-r300-flood.log 的 `@comm[ksoftirqd/2]`、`@runs`）"。
9. 右边卡片（红色，标"改过的内核"）"不返回：CPU 2 上的程序都等着"。字：软中断运行期间调度器不能把 CPU 切走（读源码得到的，没有单独量）。旁边写"300 条规则：`net_rx_action` 只进来 8 次，一次 6001655 微秒、收了 5917695 个包（mod-bt-r300-flood.log 的 `@runs`、`@max_us`、`@max_pkts`）"。

右下角小字：最接近 C8·一台机器上很多程序：CPU 是大家共用的，收包不算在任何程序头上，调度器管不到它，所以要有上限。
左下角小字：外层的 2 毫秒、10 次对这条路一直在起作用；里层的 300 个包、2 个滴答没有轮到（`time_squeeze` 增量所有 23 遍都是 0，来自各遍 summary 的 `cpu2_time_squeeze_delta`）。

配色沿用项目里固定的五色：程序和软中断的卡片用蓝色；被改的两处和"不返回"用红色；队列用紫色；ksoftirqd 线程卡片用绿色；`budget`、`time_limit`、64 这些数字标签用橙色。

## 图 B：pics/05-04-softirq-exp.svg

标题：§8 实验：灌包 6 秒，CPU 2 上每 1 毫秒醒一次的程序晚醒多久

副标题：上下两栏对着看，同一样东西画在同一个位置；上栏没改的内核 7.0.0-lab00，下栏改过的内核 7.0.0-lab04；每栏里先写 300 条规则（队列一直满），再写 60 条规则。

版面：画布 1200 宽，高 900 左右。左边一列是栏名；每栏从左到右画四块：client 框、router 框、server 框、右边的 ticker 时间条。两栏里这些框的位置、大小相同。

每栏里：

- client 框：画三个小方块，写"flood"，下面各标 CPU 0、CPU 1、CPU 3；字：往 server 的 UDP 9000 发 18 字节的小包，各发 6 秒（run.sh 的 flood 参数）。
- router 框：字"转发；不加延迟、不加丢包、不限速"。
- server 框：画网卡 eth0（虚拟网卡），一根箭头标"RPS 指到 CPU 2"，指向一根竖条"CPU 2"；竖条里从上到下：收包队列（`input_pkt_queue`，上限 1000）、收包软中断、入口链 nft 规则（300 条，或 60 条）、UDP 9000（sink.py 占着不读，包因为接收缓冲区满而丢）。竖条旁边画一个小方块"ticker"，标"钉在 CPU 2，每 1 毫秒醒一次"。
- client 到 router、router 到 server 各一根粗线，写 10.0.1.2、10.0.2.2、端口 9000。
- 右边 ticker 时间条：一根横条，总长表示 9 秒（ticker 跑 FLOOD_SECS + 3 秒，灌包在中间 6 秒，示意，不按比例）。灌包那一段下面标"灌包 6 秒"。

上栏（没改的内核）要标的东西：

1. ticker 时间条：灌包那一段画成密密的一排细竖线，没有空缺；条上方标"最晚晚醒 12.3 毫秒（5.4 到 33.1），300 条规则，3 遍"（base-nobt-r300、base-nobt-r300b、base-nobt-r300c 的 summary，`flood_late_max_us`）；下面小字"60 条规则：11.4 毫秒（11.2 到 20.6）"（base-nobt、base-nobt2、base-nobt3 的 summary，`flood_late_max_us`）。
2. CPU 2 竖条旁小字：软中断每次收一轮 64 个就返回；300 条规则、开 bpftrace 一遍：`net_rx_action` 91841 次，一次最多 64 个包，最长 263 微秒（base-bt-r300-flood.log 的 `@runs`、`@max_pkts`、`@max_us`）。
3. CPU 2 竖条旁再画一个绿色小方块"ksoftirqd/2"：字"接手收包：91207 / 91841 次在它里面跑（`@comm`）；CPU 时间增量 591 到 592（1/100 秒）"（base-nobt-r300、-r300b、-r300c 的 summary，`cpu2_ksoftirqd_ticks_delta`）。
4. server 框下沿小字：收包队列满了丢的包 1407 万 / 1390 万 / 1380 万（300 条规则，三遍）；170 万 / 171 万 / 225 万（60 条规则，三遍）（同上三个文件和 base-nobt、base-nobt2、base-nobt3 的 summary，`cpu2_dropped_delta`）。
5. 栏右下小字：`time_squeeze` 增量 0（11 遍）；NET_RX 次数增量 87515 到 90247（300 条规则）、252586 到 256124（60 条规则）（summary 的 `cpu2_time_squeeze_delta`、`cpu2_net_rx_softirq_delta`）。

下栏（改过的内核）要标的东西：

1. ticker 时间条：灌包那一段画成一整条红色粗块，没有细竖线；条上方标"最晚晚醒 6002 毫秒（6001 到 6003），300 条规则，3 遍"（mod-nobt-r300、-r300b、-r300c 的 summary，`flood_late_max_us`）；条下方小字"60 条规则：4548 毫秒（2119 到 4823），晚醒超过 50 毫秒的 2 / 2 / 6 次"（mod-nobt、mod-nobt2、mod-nobt3 的 summary，`flood_late_max_us`、`flood_late_gt50ms`）；再一行"开 bpftrace、60 条规则：11.1 毫秒（10.2 到 12.4），和没改的分不出来"（mod、mod-bt2、mod-bt3 的 summary）。
2. CPU 2 竖条旁小字：300 条规则、开 bpftrace 一遍：`net_rx_action` 只进来 8 次，一次 6001655 微秒、收了 5917695 个包（mod-bt-r300-flood.log 的 `@runs`、`@max_us`、`@max_pkts`）。竖条里的收包软中断画成红色，标"不返回"。
3. 绿色小方块"ksoftirqd/2"画成灰色虚线：字"几乎没有接手：CPU 时间增量 0（300 条规则）"（mod-nobt-r300、-r300b、-r300c 的 summary，`cpu2_ksoftirqd_ticks_delta`）。
4. server 框下沿小字：收包队列满了丢的包 1371 万 / 1340 万 / 1345 万（300 条规则）；205 万 / 186 万 / 156 万（60 条规则）（mod-nobt-r300、-r300b、-r300c 和 mod-nobt、mod-nobt2、mod-nobt3 的 summary，`cpu2_dropped_delta`）。
5. 栏右下小字：`time_squeeze` 增量 0（12 遍）；NET_RX 次数增量 1 到 6（300 条规则）、42 到 583（60 条规则）。

两栏之间画一条对比带，三行小字：晚醒最大（300 条规则）12.3 毫秒对 6002 毫秒；ksoftirqd/2 CPU 时间增量 591 到 592 对 0；`net_rx_action` 一次最长（开 bpftrace，300 条规则）263 微秒对 6001655 微秒。

右下角小字：实验机是虚拟机，用虚拟网卡 veth，没有硬件中断；灌包的是普通程序发的普通 UDP 包，没有自己造包、改包。没有测：真网卡的中断风暴、一块网卡有多个轮询对象、TCP 流量。

配色同图 A：改过的内核里不返回的软中断和红色晚醒条用红色，没改的内核里的晚醒细线用蓝色，ksoftirqd 用绿色，队列用紫色，规则条数和 budget 这类数字标签用橙色。
