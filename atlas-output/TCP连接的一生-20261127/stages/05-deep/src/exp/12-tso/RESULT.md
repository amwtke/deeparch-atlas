# 12 tso：实验结果

## 跑了什么

- 两个内核：没改的 `7.0.0-lab00`，改过的 `7.0.0-lab12`（补丁：非初始网络命名空间里 `tcp_tso_segs` 直接返回 1）。每个日志开头的 `uname -r` 已核对。
- 每种内核整套脚本跑了 2 遍（第一遍的日志是 `logs/<标签>-*.log` 和 `logs/<标签>-summary.txt`，第二遍的是 `logs/run2/` 里的日志和 `logs/<标签>-summary.run2.txt`）。两遍用的是同一版脚本。
- 每遍里 `default`（四个网卡口 tso / gso 默认开，gro 关）和 `off`（四个网卡口 tso / gso / gro 全关）各一轮；每轮 3 次计时（每次 16 GiB，上限 30 秒，全部传完没有被掐）、1 次计数（bpftrace，512 MiB）、1 次抓包（client eth0，取后 1000 个带数据的包）。所以吞吐、CPU 每种内核每种设置有 6 个值，次数类的量有 2 个值。
- 日期 2026-12-08。没改的内核两遍约 15:34 到 15:38；改过的内核约 15:39 到 15:44。每遍整套用时：没改的约 1 分钟，改过的约 2.5 分钟。
- 拓扑：client(10.0.1.2) 到 router 到 server(10.0.2.2)，两对 veth，没有延迟和限速。client 发送进程钉 CPU0，server 接收进程钉 CPU1。
- 没有装任何工具。

## 结果表

各量的含义：
- 线上包长：在 client 的 eth0（veth，发送方一侧）上用 tcpdump 抓的，tcpdump 的 `length` 是 TCP 载荷字节数。veth 上这个位置抓到的是"这台机器的内核在交给 veth 之前最后一次拆分之后"的样子：tso / gso 开着时没有拆过（大容器原样），关着时已经被 `tcp_gso_segment` 拆成 1448 字节一个。
- `tcp_write_xmit` 调用次数、每趟发几个容器：bpftrace 在 client 的连接（对端端口 9000）上数 `tcp_write_xmit` 的进入次数；每趟发的容器数 = 这一趟里 `__tcp_transmit_skb` 被调用的次数（`tcp_write_xmit` 的进入和退出之间），用总数除以趟数。这里"容器"指交给 `__tcp_transmit_skb` 的一个 sk_buff。
- `tcp_v4_rcv` 次数：全机所有命名空间合计（含 server 收数据和 client 收 ACK）。
- 吞吐、CPU：计时 3 次 × 2 遍共 6 个值，写中位数（最小到最大）。CPU 一行是全机 `/proc/stat` 里 user+nice+system+irq+softirq 的总和（四个核加在一起）换算到每 GiB；发送、接收进程的内核态时间是各自 `getrusage` 的 stime，传 16 GiB 的总数。不加延迟时对方的软中断在发送方的系统调用里跑完，所以发送进程的 stime 里含了一部分接收方的工作。
- 次数类的量是 512 MiB 那一遍的值，写"第一遍 / 第二遍"。

| 量 | 没改的 7.0.0-lab00 default | 没改的 lab00 off（tso/gso/gro 关） | 改过的 7.0.0-lab12 default | 改过的 lab12 off | 出处 |
|---|---|---|---|---|---|
| 吞吐 Gbit/s（中位数，范围） | 113（88 到 137） | 22.2（16.9 到 22.8） | 6.8（6.6 到 7.2） | 6.9（6.1 到 7.3） | `*-summary.txt`、`*-summary.run2.txt`，关键字 `mbit_per_s`（数值是 Mbit/s） |
| 全机 CPU，毫秒每 GiB | 152（121 到 184） | 560（541 到 719） | 2291（2131 到 2344） | 2297（2129 到 2540） | `cpu_ms_per_GiB` |
| 发送进程内核态秒（16 GiB） | 1.25（0.99 到 1.55） | 6.18（6.01 到 8.10） | 20.2（19.0 到 20.7） | 20.0（18.8 到 22.5） | `snd.stime` |
| 接收进程内核态秒（16 GiB） | 1.05（0.86 到 1.25） | 2.29（2.22 到 3.06） | 13.9（12.6 到 14.3） | 14.1（12.7 到 15.5） | `srv.stime` |
| 线上包长（client eth0 抓包最后 1000 个）平均 / 最大 | 61671 / 65160（两遍相同） | 1448 / 1448 | 1446 / 1448 | 1446 / 1448 | `dump.avg_len`、`dump.max_len`，日志里 `length` |
| client eth0 发出的包数（512 MiB） | 8714 / 8721 | 371251 / 371313 | 371204 / 371204 | 371204 / 371204 | `client_eth0_tx_packets` |
| server eth0 收到的包数（512 MiB） | 同上（与发出数相同） | 同上 | 同上 | 同上 | `server_eth0_rx_packets` |
| 交给 `__tcp_transmit_skb` 的容器数（512 MiB） | 8714 / 8721 | 8858 / 9014 | 371204 / 371204 | 371204 / 371204 | `client_xmit` |
| `tcp_write_xmit` 调用次数 | 8243 / 8249 | 7590 / 7591 | 136815 / 114810 | 259184 / 107735 | `write_xmit` |
| 每趟 `tcp_write_xmit` 发几个容器（总数除以趟数） | 1.06 / 1.06 | 1.17 / 1.19 | 2.71 / 3.23 | 1.43 / 3.45 | `trip_stats_total`、`trip_stats_count` |
| `tcp_tso_segs` 返回值（client 连接） | 平均 45（直方图全在 32 到 64） | 平均 45 | 全是 1 | 全是 1 | `tso_segs_stats_*`、日志里 `@tso_segs_hist` |
| `skb_split` 调用次数 | 93 / 102 | 612 / 599 | 366025 / 365455 | 368674 / 365554 | `skb_split` |
| `tcp_gso_segment` 调用次数 | 0（日志里没有这一项） | 8759 / 8848 | 0（日志里没有这一项） | 0（日志里没有这一项） | `tcp_gso_segment` |
| server 一侧 `tcp_rcv_established` 次数（数据，端口 9000） | 7322 / 8092 | 273816 / 253204 | 364517 / 350511 | 364314 / 361095 | `server_data_rcv` |
| `tcp_v4_rcv` 次数（全机） | 13543 / 15648 | 386990 / 388566 | 525307 / 502732 | 518530 / 522941 | `tcp_v4_rcv` |
| client eth0 收到的包数（基本是 ACK） | 4829 / 6927 | 15739 / 17253 | 154103 / 131528 | 147326 / 151737 | `client_eth0_rx_packets` |
| `ss` 里 minrtt（毫秒） | 0.002 | 0.003 到 0.005 | 0.009 | 0.010 | `ss_minrtt_ms`，日志里最后一次 `ss -tin` |
| 四个网卡口 GRO | 关 | 关 | 关 | 关 | 日志开头 `ethtool -k` 的输出，`generic-receive-offload: off` |

网卡口开关：default 设置下 client eth0、router eth-c、router eth-s、server eth0 的 `tcp-segmentation-offload` 和 `generic-segmentation-offload` 都是 on，`generic-receive-offload` 都是 off；off 设置下三项全是 off。两种内核的日志里都有（`*-default.log`、`*-off.log` 开头）。`ip -d link` 报的 `gso_max_size 65536 gso_max_segs 65535`，同一份日志里。

## 和预计对一下

对上的：
- 没改的内核 default：每趟 `tcp_tso_segs` 返回 45，线上（client eth0）是 65160 字节（45 × 1448）的大容器，没有被 veth 拆。server 数据一侧 `tcp_rcv_established` 约 7 千到 8 千次，和"至少 8240 次"的推算同量级（实际容器数 8700 左右，server 一侧次数略少，原因没查清）。
- 改过的内核：`tcp_tso_segs` 返回值确实全是 1；线上每个包 1448 字节；包数 371204 = 512 MiB / 1448 向上取整附近，和推算的 370768 对得上（多出来的几十个是控制包和尾巴）；`skb_split` 次数约等于包数（约 36.6 万），说明每个大容器被一个包一个包地切；`tcp_v4_rcv` 约 50 万次，比没改的 default 多约 35 倍；server 一侧数据 `tcp_rcv_established` 约 35 万到 36 万次，比没改的 default 多约 45 到 50 倍，和预计"40 多倍"一致。
- 吞吐低、CPU 高：改过的内核 6.8 Gbit/s，没改的 default 约 113 Gbit/s；全机 CPU 每 GiB 约 2.3 秒对约 0.15 秒。
- 预计 3：改过的 default 和没改的 off 线上的包一样大（1446 到 1448 字节），切的地方不同：没改的 off 里是 `tcp_gso_segment` 一次切（8759 / 8848 次，约等于容器数），`skb_split` 只有几百次；改过的内核里 `skb_split` 36 万次、`tcp_gso_segment` 一次都没有（因为到网卡口时已经是 1448 字节的包）。发送方 CPU 不同：没改的 off 发送进程 stime 约 6.2 秒，改过的约 20 秒。

对不上或预计里没有的：
- 预计里写的"改过的 default 发送方 CPU 高于没改的 off，没改的 off 又高于没改的 default"，次序对上了：2291 对 560 对 152 毫秒每 GiB。差得多少是实测：改过的比没改的 off 高约 4 倍，没改的 off 比没改的 default 高约 3.7 倍。
- 预计 6：client 收到的 ACK 数。没改的 default 的 client eth0 收到约 4800 到 6900 个包，比预计"一个容器一个 ACK 的量级"（约 8700）少；没改的 off 约 1.6 万到 1.7 万，远少于预计的"每两个满包一个 ACK"（约 18.5 万）；改过的约 13 万到 15 万，也少于约 18.5 万。没查清，只能说 ACK 数比"每两个包一个"少得多；可能和接收端收了一批以后才发 ACK 有关，日志里没有证据。
- 预计 7 里"tso_fragment 切 44 刀"：`tso_fragment` 被内联，`bpftrace -l` 和 `available_filter_functions` 里都找不到（两个 `*-default.log` 里 `bpftrace -l` 那一步输出里只有标题行），所以换成数 `skb_split`：改过的内核约 36.6 万次对约 37.1 万个包，约每包一次；没有用"44 刀每容器"的说法去核，因为这次每趟发的容器数不是 1。
- 每趟 `tcp_write_xmit` 的容器数：预计里没明确写。没改的内核每趟约 1.06 到 1.19 个；改过的内核每趟 1.4 到 3.5 个，两遍差别大（见下面"写稿要注意的"）。也就是说改过的内核没有"一趟只发一个包"，而是调用次数变成约 11 万到 26 万次、每趟发几个包，总共仍是 37 万个包。`tcp_tso_segs` 返回 1 管的是每个容器里装几个包的数据，不是每趟发几个容器。

## 跑的时候发现的事

脚本改了的地方：
1. `setup` 里 `off` 设置从来没生效：函数里前面一个 `for ... set -- $pair` 把 `$1` 覆盖了，后面 `if [ "$1" = off ]` 永远为假。第一次跑出来 `off` 日志里 `ethtool -k` 全是 on、抓包里看到 65160 字节的包才发现。修法：函数开头把 `$1` 存进 `MODE`；关开关的 `ethtool -K` 也改成走 `cmd`，进日志。
2. 计时从"传 2 GiB，3 次"改成"传 16 GiB（上限 30 秒），3 次"：没改的 default 传 2 GiB 只要 0.13 秒，全机 CPU 的 1/100 秒计数太粗；同时原来每种设置只有 2 次计时，改成 3 次。
3. `ethtool -k` 现在四个网卡口（client eth0、router 两个口、server eth0）都记，加了 `rx-gro-list` 和 `large-receive-offload` 两行。
4. bpftrace 加了：`tcp_write_xmit` 调用次数、每趟里 `__tcp_transmit_skb` 的次数（`trip_stats`、`trip_hist`）、`tcp_tso_segs` 的返回值（`tso_segs_stats`、`tso_segs_hist`）。进了汇总：`trip_stats_*`、`tso_segs_stats_*`。bpftrace 对 `delete(...)` 打两行 "Return value discarded" 警告，不影响结果。
5. 汇总里提取 `@名字: 数` 的正则原来不认带数字的名字，`tcp_v4_rcv` 没进汇总；改成 `[a-z0-9_]`。
6. 加了一步在日志里记 `bpftrace -l 'kprobe:tso_fragment'` 等的输出。注意：这一步在这台机器上对 fentry 用 `bpftrace -l` 什么也不列（但 `fentry:` 挂载是成功的，日志里 "Attached 10 probes"），所以我用 kprobe 形式列；`tso_fragment` 两种都找不到。

会影响怎么解读的因素：
- 这是 veth，没有真网卡。线上"包"的长度是 client eth0 抓到的，没改的 default 里 65160 字节是内核交给 veth 的容器原样，不是真网线上的样子。"合并和拆分"全在内核软件里。
- 没改的 default 第一遍计时（`run1`）三次吞吐只有 88 到 92 Gbit/s，第二遍是 134 到 137 Gbit/s，同一版脚本。同时实验机上 tcp-lab2 有别人在跑，共用本机 CPU，没法确认原因；表里把两遍的 6 个值一起取中位数，范围写出来了。没改的 off 里也有一两次掉到 17 Gbit/s。改过的内核几乎没有这种波动。
- 计数那一遍用 `fentry`，有开销：改过的内核 512 MiB 用了 0.67 到 0.95 秒，没改的 default 约 0.05 秒。计数那一遍的用时不能拿来比吞吐，吞吐只用计时那 6 次。
- `client_ack_rcv`（client 一侧 `tcp_rcv_established` 次数）比 client eth0 收到的包数少很多（比如改过的 default 约 3 千对约 15 万），没查清为什么（可能这一条路径上有的包不经过它），所以表里没用它，用 `client_eth0_rx_packets`。
- 没改的 off 里 server 一侧数据 `tcp_rcv_established` 约 25 万到 27 万次，少于包数 37 万；改过的也略少于 37 万。猜测是接收端有一部分包在待办队列里被合并后才处理，没有证据，不能写成结论。
- 日志里的 `sk_gso_max_size` 没有读（`ss` 不报，也没去读内核结构）。预计里写的 45 是从 `tcp_tso_segs` 返回值（平均 45）侧面核对的，不是直接读到的 `sk_gso_max_size`。
- 改过的内核 dmesg 里没有告警（只看了 warn / bug / oops / trace 关键字）。

## 写稿要注意的

- 每遍都一样、可以写具体数的：线上包长（没改的 default 平均 61671、最大 65160；其余三种平均 1446 到 1448、最大 1448）；`tcp_tso_segs` 返回值（没改的 45，改过的 1）；包数（没改的 default 约 8.7 千，其余三种约 37.1 万）；GRO 全程是关的；`skb_split` 的量级（没改的 default 约 100，没改的 off 约 600，改过的约 36.6 万）；`tcp_gso_segment` 只在没改的 off 里有（约 8800 次）。
- 次数类的量两遍差别在几个百分点以内的：`client_xmit`、`client_eth0_tx_packets`、`skb_split`、`tcp_v4_rcv`（改过的 default 约 50.3 万到 52.5 万，差 4%）。
- 只能说量级的：吞吐和 CPU（有邻居干扰，范围见表）；`tcp_write_xmit` 调用次数和每趟容器数，改过的内核两遍和两种设置之间差一倍多（11 万到 26 万次，每趟 1.4 到 3.5 个），只能写"每趟约 1 到 4 个、总共约 10 万到 30 万次"，不能写具体的平均数；client 收到的 ACK 数（改过的 13 万到 15 万、没改的 off 约 1.6 万）。
- 日志撑不住、不能写的话：不能写"线上拆成 1448 字节是网卡硬件做的"（这是 veth，全是软件）；不能写"改过的内核每趟只发一个包"（实测每趟 1 到 4 个容器，每个容器 1 个包）；不能写 ACK 为什么这么少；不能写 server 一侧 `tcp_rcv_established` 次数少于包数的原因；不能写具体的 `sk_gso_max_size`；`tso_fragment` 被内联后没法直接数，写"切开的次数用 `skb_split` 代替"。
- 改过的 default 和 off 两个设置的吞吐、CPU 在误差内一样（6.8 对 6.9 Gbit/s），线上包也一样；两者的区别只在 `tcp_gso_segment` 有没有被调用（都是 0，因为到网卡口前已经切完）。想说"软件拆和硬件拆差多少"，这台机器上做不到。

## 核对时发现的出入（2026-12-08）

写正文时把上面的数逐个和 `logs/` 里的日志对过，下面几处对不上。正文用的是日志里的数；上面的原文没有改。

- 上面写改过的内核发出的包比预计"多出来的几十个"。日志里是 371204 对预计的 370768，多 436 个。
- 上面写 dmesg 没有告警，`logs/` 里没有留 dmesg，正文没有写这一条。
