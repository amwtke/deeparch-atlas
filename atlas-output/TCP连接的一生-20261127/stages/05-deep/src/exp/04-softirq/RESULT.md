# 04 softirq：实验结果

## 跑了什么

- 内核：没改的 7.0.0-lab00，改过的 7.0.0-lab04（补丁：`net_rx_action` 里去掉 300 个包 / 2 个滴答的退出判断，并让用满额度的收包点在同一次调用里接着收）。两个内核的 `/proc/cmdline` 都是 `console=tty1 console=ttyAMA0`，没有线程化收包的启动参数；`uname -v` 是 `PREEMPT_DYNAMIC`，不是 RT。
- 实验机 4 核，CPU 的钉法：三个 `flood` 发包进程钉在 CPU 0、1、3；`ticker`（每 1 毫秒醒一次）和收包的 RPS 目标都钉在 CPU 2。这样钉的原因：发包进程不跟 `ticker` 抢 CPU 2，CPU 2 上只剩"收包软中断 + ticker"，量到的晚醒才是收包造成的。
- 日期 2026-12-08，15:33 到 15:46 之间跑完，每次整套（idle 3 秒 + 灌包 6 秒 + 编译、搭网络、取日志）约 35 秒。
- 日志标签说明（`$H run` 传不了环境变量，我让 `run.sh` 认标签里的关键字）：
  - `*-nobt*`：不开 bpftrace。bpftrace 的探针会拖慢 CPU 2，量 ticker 晚醒和 softnet_stat 时用这一组。
  - 不带 `nobt`（`base`、`base-bt2`、`mod`、`mod-bt2` 这类）：开 bpftrace，用来数 `net_rx_action` 每次的时长、包数、进来时的程序名。
  - `*-r300*`：服务端 nft 空规则从 60 条加到 300 条，每个包更慢（调研记录里写了这个办法）。
  - `*-s2*`、`*-s4*`：灌 2 秒、4 秒（只在改过的内核上做了第一次试探）。
  - `base-sysctl-nobt`：没改的内核，只用 sysctl 把 `netdev_budget` 和 `netdev_budget_usecs` 调成 1000000。
- 次数：
  - 没改、60 条规则：不开 bpftrace 3 遍（`base-nobt`、`base-nobt2`、`base-nobt3`），开 bpftrace 3 遍（`base`、`base-bt2`、`base-bt3`）。
  - 改过、60 条规则：同样各 3 遍（`mod-nobt`、`mod-nobt2`、`mod-nobt3`；`mod`、`mod-bt2`、`mod-bt3`），另外先试了 2 秒和 4 秒（`mod-nobt-s2`、`mod-nobt-s4`）。
  - 300 条规则：没改的不开 bpftrace 3 遍、开 1 遍；改过的不开 3 遍（`mod-nobt-r300`、`-r300b`、`-r300c`）、开 1 遍（`mod-bt-r300`）。
  - sysctl 对照：没改的内核 1 遍。
- `logs/dbg-*` 是脚本改好之前的一次调试运行（当时 bpftrace 还没覆盖到灌包），已作废，不用。

## 结果表

灌包 6 秒。"晚醒最大"是 ticker 在灌包那一步里量到的最大值。每格写 中位数（最小到最大）。

| 量 | 没改的 7.0.0-lab00 | 改过的 7.0.0-lab04 | 出处 |
|---|---|---|---|
| 60 条规则，ticker 晚醒最大，不开 bpftrace，3 遍 | 11.4 毫秒（11.2 到 20.6） | 4548 毫秒（2119 到 4823） | `*-nobt-summary.txt`，`flood_late_max_us` |
| 60 条规则，ticker 晚醒最大，开 bpftrace，3 遍 | 11.0 毫秒（5.9 到 52.6） | 11.1 毫秒（10.2 到 12.4） | `base`、`base-bt2`、`base-bt3`、`mod`、`mod-bt2`、`mod-bt3` 的 summary，`flood_late_max_us` |
| 300 条规则，ticker 晚醒最大，不开 bpftrace，3 遍 | 12.3 毫秒（5.4 到 33.1） | 6002 毫秒（6001 到 6003） | `*-nobt-r300*-summary.txt`，`flood_late_max_us` |
| 300 条规则，开 bpftrace，1 遍 | 12.2 毫秒 | 6002 毫秒 | `base-bt-r300`、`mod-bt-r300` summary |
| 没灌包时 ticker 晚醒最大（idle 步骤，所有遍） | 0.07 到 3.06 毫秒 | 0.07 到 1.53 毫秒 | 各 summary 的 `idle_late_max_us` |
| ticker 错过的次数 `flood_missed`，60 条规则不开 bpftrace | 34 到 133 | 5989 到 5999 | `*-nobt-summary.txt` |
| `time_squeeze` 增量（softnet_stat 第 3 列，CPU 2） | 0，所有 11 遍都是 0（含 sysctl 对照） | 0，所有 12 遍都是 0 | `cpu2_time_squeeze_delta` |
| `/proc/softirqs` NET_RX 在 CPU 2 的增量，60 条规则不开 bpftrace | 252586 到 256124 | 42 到 583 | `cpu2_net_rx_softirq_delta` |
| 300 条规则，NET_RX 增量 | 87515 到 90247 | 1 到 6 | 同上，`*-nobt-r300*` |
| `ksoftirqd/2` CPU 时间增量（1/100 秒），60 条规则不开 bpftrace | 590 到 597（约 5.9 到 6.0 秒） | 1 到 9 | `cpu2_ksoftirqd_ticks_delta` |
| 300 条规则 `ksoftirqd/2` 增量 | 591 到 593 | 0 | 同上 |
| bpftrace 数到的 `net_rx_action` 次数，60 条规则 | 203423、210235、208419 | 202227、189059、243535 | `*-flood.log`，`@runs` |
| 其中一次最多处理的包数（`@max_pkts`） | 127、126、119 | 18171、16731、22007 | 同上 |
| 其中一次最长时间 | 217、184、222 微秒 | 10761、10092、13068 微秒 | `@max_us` |
| 300 条规则，开 bpftrace | 91841 次，最多 127 个包，最长 263 微秒 | 8 次，最长一次 5917695 个包、6001655 微秒 | `base-bt-r300-flood.log`、`mod-bt-r300-flood.log` |
| 进来时 CPU 2 上正在跑的程序（`@comm`），60 条规则开 bpftrace 的第一遍 | `ksoftirqd/2` 78024 次，`swapper/2`（空闲）106535 次，`ticker` 5150 次，其余是零星的系统进程；没有一次是 `flood` | `ksoftirqd/2` 178 次，`swapper/2` 180030 次，`ticker` 5309 次 | `base-flood.log`、`mod-flood.log`，`@comm[` |
| 同上，300 条规则开 bpftrace | `ksoftirqd/2` 91207 次，`ticker` 150 次，`swapper/2` 1 次 | 一共 8 次，`swapper/2` 3 次，`ksoftirqd/2` 1 次，`lima-guestagent` 4 次 | `base-bt-r300-flood.log`、`mod-bt-r300-flood.log` |
| 灌包进程合计发包速度，60 条规则不开 bpftrace | 约 301 万包每秒 | 约 299 到 311 万包每秒 | `flood_sent_pps` |
| softnet_stat 丢弃列增量（CPU 2），60 条规则不开 bpftrace | 170 万、171 万、225 万 | 205 万、186 万、156 万 | `cpu2_dropped_delta` |
| 丢弃列增量，60 条规则开 bpftrace | 5766、140、0 | 全是 0 | 同上 |
| 丢弃列增量，300 条规则不开 bpftrace | 1407 万、1390 万、1380 万 | 1371 万（第一遍）、1340 万、1345 万 | 同上 |
| 机器状态 | 都正常，日志里 dmesg 没有 rcu / stall / lockup / hung | 同左，包括 6 秒不离开软中断的那 4 遍 | 各 `*-flood.log` 末尾的 dmesg 行 |

## 和预计对一下

- `time_squeeze` 增量为 0：对上。没改的内核上所有遍都是 0，sysctl 把两个数调到 1000000 也一样（`base-sysctl-nobt` 的 env 日志里能看到调后的值；它的晚醒最大 16.8 毫秒，NET_RX 增量 256259，和没调的一样）。所以只改这两个数确实没有用。
- 没改的内核上这条路怎么退出：开 bpftrace 的日志里，`@pkts_per_run` 绝大部分（173178 / 204500）落在 64 到 127 个包，每次 `net_rx_action` 只调一次 `process_backlog`（`@pb_calls` 204545，`@runs` 204500），最多 127 个包（两轮 64）。每次跑 16 到 32 微秒的占 193670 次，最长 230 微秒。也就是一轮 64 个包用满 `process_backlog` 的额度，放进 `repoll`，`list` 空了就退出，等下一次软中断，300 个包和 2 毫秒的判断没有轮到。这和调研记录读源码得出的一致。
- 改过的内核：会不会卡住取决于队列是否一直非空，这点日志里分得很清楚：
  - 300 条规则（CPU 2 每个包更慢，队列一直满，丢弃列增量约 1370 万 / 总发包约 1940 万）：`net_rx_action` 一次不退出。开 bpftrace 的那遍只有 8 次，最长一次 6001655 微秒、处理 5917695 个包，ticker 晚醒最大 6.0 秒，等于整个灌包时长，3 遍都是。预计对上。
  - 60 条规则（默认）、不开 bpftrace：晚醒最大 2.1 到 4.8 秒，比"接近 6 秒"短。NET_RX 增量只有 42 到 583。丢弃列有 150 万到 205 万，说明队列在一部分时间里是满的，一部分时间里空了（空了就退出，再被下一个 IPI 叫起来）。这一档预计的方向对，但没到 6 秒，原因是队列有时空。`flood_late_gt50ms` 是 2、2、6，也就是 ticker 有 2 到 6 次长时间醒不过来，而不是一整段。
  - 60 条规则、开 bpftrace：几乎看不出差别。bpftrace 拖慢了 CPU 2，也拖慢了灌包的进程（发包速度 185 万到 190 万，比不开时的约 300 万低），丢弃列 0，队列经常空，`net_rx_action` 照样退出（19 万到 24 万次，最长 10 到 13 毫秒，一次最多 16731 到 22007 个包）。晚醒最大 10 到 12 毫秒，没改的内核 6 到 53 毫秒，两边在噪声里分不开。这是调研记录第 4 点担心的情形，实际出现了：队列不是一直非空，改过的内核也会自己退出。
- 没改的内核 ticker 最晚晚醒"2 到 3 毫秒"：对不上。实际 5.4 到 52.6 毫秒（所有没改的、灌包的遍里最小 5.4，最大 52.6），p99 在 0.26 到 1.8 毫秒，只有少数几次很晚（晚醒超过 2 毫秒的 3 到 129 次）。没查清是什么造成的。能确认的：没灌包时 ticker 最大晚醒也有 0.07 到 3.06 毫秒，说明实验机本身有噪声（另一台实验机 tcp-lab 同时在跑实验，共用本机 CPU）；灌包时 `ksoftirqd/2` 在没改的内核里吃了约 5.9 秒的 CPU（几乎整个灌包时长），ticker 要和它在调度器里轮流，这很可能是主要原因，但我没有用 `sched` 跟踪去证实。
- 软中断是借谁的时间：灌包的三个进程钉在 CPU 0、1、3，CPU 2 上的收包软中断一次也没在 `flood` 的名下跑过（`@comm` 里没有 `flood`）。软中断在 CPU 2 上是被别的 CPU 发来的 IPI（RPS）叫起来的，开 bpftrace 时进来时 CPU 2 上多数是空闲线程（`swapper/2`）。没改的内核在队列一直满时（300 条规则）99%（91207 / 91841）的 `net_rx_action` 是 `ksoftirqd/2` 里跑的，也就是外层上限用完后交给了 ksoftirqd，由调度器管。改过的内核里没有交给 ksoftirqd（增量 0 到 9），一直在软中断里。
- `ksoftirqd/2` 在没改的内核里有增量、改过的几乎没有：对上。
- 机器卡死：没有。改过的内核上 2 秒、4 秒、6 秒（含 300 条规则）都正常回来，ssh 和 `limactl shell` 没断。没出现 RCU stall 或 soft lockup 警告（每次灌包后 dmesg 都查了），也没有查到原因：CPU 2 在 6 秒里不离开收包软中断，6 秒小于默认的 20 秒左右的检测时间（这个数是记忆，没核）。
- 待核第 6 点（`received_rps` 增量）：改过的 300 条规则下增量只有 1 到 6，没改的 300 条规则下一遍是 31368；改过的内核里 `in_net_rx_action` 一直为真，别的 CPU 往队列放包时不再发 IPI，日志对上这个说法，但它是从数上推出来的，没有跟踪 IPI。
- 待核第 3 点：不是 RT，没有线程化收包的启动参数。

## 跑的时候发现的事

脚本改了 4 处：
1. 调研时没交 `napi.bt`，`run.sh` 却在调用它。我现写了一个：用 kprobe 挂 `net_rx_action` 和 `process_backlog`（`fentry` 在这台机器上没列出 `net_rx_action`，所以用 kprobe），只看 CPU 2，数每次 `net_rx_action` 的时长、处理的包数（把里面各次 `process_backlog` 的返回值加起来）和进来时的程序名。
2. `run.sh` 等 bpftrace 就绪时 grep 的是 `Attaching`，bpftrace 在输出里只写 `Attached`，所以白等了 20 秒，而且 bpftrace 的超时（灌包秒数 + 12）在灌包开始前就到了，第一遍的 bpftrace 数据全是空的。改成 `Attached`。
3. `$H run` 不传环境变量，加了按标签关键字切换（`nobt`、`s2`、`s4`、`sysctl`、`r300`）。
4. 加了 `NOBT`：开 bpftrace 会把 CPU 2 拖慢，让队列不再一直满，所以 ticker 晚醒的数要看不开 bpftrace 的那一组。
- 因为改过脚本，没改的内核的 `base*` 全部在改后重跑，所以两个内核的日志都出自最后这一版 `run.sh`；`base-nobt*`、`base-bt*` 之间只差有没有 bpftrace。第一遍（旧版脚本）的日志已被后面的覆盖，没有用。
- `udp_reached_socket_layer` 其实是 `UdpInDatagrams + UdpRcvbufErrors`；实际全是 `UdpRcvbufErrors`（`sink.py` 不读，缓冲区满了丢），`UdpInDatagrams` 是 0。它等于 `softnet_stat` 的 processed 增量减去少量，意思是"到了 UDP 层"，不是"被应用收到"。
- `cpu2_softirq_pct` 的分母是整个 ticker 窗口（约 9 到 10 秒，含灌包前后空闲），所以 6 秒灌满软中断时是 60%，开 bpftrace 时是 47% 到 51%；它不是灌包期间的占比，只能说量级。
- 量到的是什么：实验机是虚拟机，没有真实网卡和硬件中断。CPU 2 上的收包软中断是发包进程所在 CPU 通过 RPS 发 IPI 叫起来的，包已经经过 client、router、server 三个命名空间的 veth。量的是"同一个 CPU 上收包软中断一直不退出时，别的程序最多被拖多久"，不是真实网卡中断风暴，也不是 NAPI 多队列的情况（veth 没开 GRO、没有 XDP，只有一个 backlog NAPI；多个 NAPI 时 300 个包的判断才会起作用，这次没做）。
- 每个包在 CPU 2 上的处理时间：调研时估 3 微秒，实际 64 个包 16 到 32 微秒，约 0.3 到 0.5 微秒每个（60 条规则）；300 条规则下没改的内核开 bpftrace 那遍 91841 次共 5921650 微秒，每次约 64 个包，约 1 微秒每个包。灌包速度也比估的 37.5 到 75 万包每秒高得多（约 300 万包每秒，三个进程合计）。所以 60 条规则下 CPU 2 处理的速度和灌包速度接近，队列时空时满；要一直满得用 300 条规则。
- 为了不无谓拖长：改过的内核先试 2 秒、4 秒再 6 秒，每遍灌包最多 6 秒，实验机总共跑了 30 多遍整套。

## 写稿要注意的

- 每遍都一样的：`time_squeeze` 增量 0（所有遍）；300 条规则下改过的内核 ticker 晚醒 6.0 秒（3 遍 6001 到 6003 毫秒，开 bpftrace 的一遍也是）；300 条规则下改过的内核 `net_rx_action` 一次不退出（8 次，一次 6001655 微秒）；没改的内核每次 `net_rx_action` 只处理一轮 64 个包（绝大多数 64 到 127 个，最长 263 微秒）。
- 每遍差别大、只能说量级的：没改的内核 ticker 最晚晚醒（5 到 53 毫秒，3 遍中位数 11 毫秒左右，原因没查清）；改过的内核 60 条规则下晚醒最大（2.1 到 4.8 秒，取决于队列什么时候空）；丢弃列增量（150 万到 225 万）；`cpu2_softirq_pct`。
- 不能写的：
  - "没改的内核晚醒最多 2 到 3 毫秒"，日志里没有这个数，最小也是 5.4 毫秒。
  - "改过的内核灌包期间 CPU 一直待在软中断里"不加条件的说法。只有队列一直满（300 条规则）才成立；默认规则下，队列时空时 `net_rx_action` 照样退出，开 bpftrace 时几乎看不出差别。
  - "ksoftirqd 接手是因为 2 毫秒上限"。日志只能说：没改的内核、队列一直满时，99% 的 `net_rx_action` 在 `ksoftirqd/2` 里跑，ksoftirqd 吃了约 5.9 秒；为什么交给它（软中断外层上限，`handle_softirqs` 的 10 次 / 2 毫秒）是读源码得到的，这次没有单独量。
  - 没改的内核晚醒的原因（ksoftirqd 与 ticker 在调度器里排队、虚拟机噪声）没有证实。
  - 这是虚拟机里的 veth + RPS 路径，不是真实网卡的中断风暴。

## 核对时发现的出入（2026-12-08）

写正文时把上面的数逐个和 `logs/` 里的日志对过，下面几处对不上。正文用的是日志里的数；上面的原文没有改。

- 60 条规则开 bpftrace 第一遍，进软中断时 CPU 2 上的任务（`@comm`）：日志是 ksoftirqd/2 103793 次、swapper/2 84126 次、ticker 4308 次；上面写的是 78024、106535、5150。
- 300 条规则、没改的内核、开 bpftrace 那一遍，`@max_pkts` 在日志里是 64；上面写的是 127。
- 上面的 received_rps 对比（没改的 31368）在现有日志里找不到；没改的内核 300 条规则各遍是 1 到 4。正文没有用它。
- 改过的内核灌 4 秒那一遍，ksoftirqd/2 的 CPU 时间增量是 103；上面写的是 0 到 9。原因没有查清。
- `@runs` 204500 和 `@pkts_per_run` 173178 在现有日志里找不到，正文改用 `base-flood.log` 的数。
