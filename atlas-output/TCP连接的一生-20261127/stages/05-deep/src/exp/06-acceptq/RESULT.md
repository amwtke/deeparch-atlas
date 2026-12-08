# 06 acceptq：实验结果

## 跑了什么

- 没改的 `7.0.0-lab00`、改过的 `7.0.0-lab06`，各跑 2 遍，同一版 `run.sh`（见下面"脚本改了两处"）。2026-12-08：base 第 1 遍 13:24 起，mod 第 1 遍 13:27 起，mod 第 2 遍 13:30 起，base 第 2 遍 13:32 起。
- 每遍三个步骤，整套用时：base 约 3 分钟（paced 步骤等满 100 s，burst 步骤各等满 30 s），mod 约 2 分半（paced 62.5 s 跑完，burst-cookie 几秒跑完，burst-nocookie 等满 30 s）。
- 日志：`logs/` 顶层是第 1 遍（`base-*.log`、`mod-*.log`、`base-summary.txt`、`mod-summary.txt`）；第 2 遍的完整日志在 `logs/run2/`，汇总另存为 `logs/base-summary.run2.txt`、`logs/mod-summary.run2.txt`；`logs/run1/` 是第 1 遍的备份副本。
- 实验机里没有装任何额外软件。
- 内存保护：脚本每 0.5 秒看 MemAvailable，比起点少 1.5 GB 就停。实际最多少了约 135 MB，没有触发（汇总里没有 `mem_guard_hit`）。

## 结果表

数字是第 1 遍 / 第 2 遍。三个步骤的名字前缀写在量的前面。listen 的 backlog 是 8，client 一共发起 20000 条连接。

| 量 | 没改的 7.0.0-lab00 | 改过的 7.0.0-lab06 | 出处（日志文件，关键字） |
|---|---|---|---|
| paced：等 accept 队列长度（Recv-Q）/ 上限（Send-Q） | 9 / 8，9 / 8 | 20000 / 8，20000 / 8 | `paced-summary` 里 `paced_accept_queue_len`、`paced_accept_queue_max`；`*-paced.log` 里 `LISTEN` 行 |
| paced：client 一侧连上的条数 | 16，16 | 20000，20000 | `paced_client_connected` |
| paced：发完用时 `elapsed_s`（秒） | 100.0（到时间停，没发完），100.1 | 62.490，62.497 | `paced_elapsed_s` |
| paced：accept 一次取走 | 9，9 | 20000，20000 | `paced_drained`，`*-paced.log` 里 `drained=` |
| paced：取走用时（毫秒） | 0.1，0.1 | 96.0，132.3 | `paced_drain_ms` |
| paced：ListenOverflows = ListenDrops | 210889，210881 | 0，0 | `paced_server_TcpExtListenOverflows`、`TcpExtListenDrops` |
| paced：server 一侧 ESTABLISHED / SYN-RECV | 9 / 0，9 / 0 | 20000 / 0，20000 / 0 | `paced_server_established`、`paced_server_synrecv` |
| paced：slab 里 TCP 对象增加数（client、server 两边合计） | 19848，19836 | 39840，39852 | `paced_slab_TCP_delta` |
| paced：slab 里 request_sock_TCP 活跃对象（建完时） | 84 | 20048（第 1 遍） | `*-paced.log` 里 `request_sock_TCP` 那行 |
| paced：MemAvailable 变化（kB，整机） | -95040，-93652 | -134800，-116300 | `paced_memavail_delta_kB` |
| paced：`/proc/net/sockstat` TCP mem（页） | 19712 | 256 | `*-paced.log` 里 `TCP: inuse` 行 |
| burst-cookie：client 连上 | 993，1952 | 20000，20000 | `burst-cookie_client_connected` |
| burst-cookie：等 accept 队列长度 | 9，9 | 19120，18693 | `burst-cookie_accept_queue_len` |
| burst-cookie：ListenOverflows | 123690，110763 | 0，0 | `burst-cookie_server_TcpExtListenOverflows` |
| burst-cookie：SyncookiesSent / Recv | 984 / 984，1943 / 1026 | 18587 / 17702，18817 / 17510 | `TcpExtSyncookiesSent`、`TcpExtSyncookiesRecv` |
| burst-cookie：发完用时（秒） | 30.08（到时间停），30.10 | 2.714，1.909 | `burst-cookie_elapsed_s` |
| burst-cookie：MemAvailable 变化（kB） | -16572，-2912 | -121084，-114876 | `burst-cookie_memavail_delta_kB` |
| burst-nocookie：client 连上 | 13，9 | 942，833 | `burst-nocookie_client_connected` |
| burst-nocookie：等 accept 队列长度 | 9，9 | 942，833 | `burst-nocookie_accept_queue_len` |
| burst-nocookie：TCPReqQFullDrop | 1670，601 | 114084，109934 | `burst-nocookie_server_TcpExtTCPReqQFullDrop` |
| burst-nocookie：ListenOverflows | 118703，104653 | 0，0 | `burst-nocookie_server_TcpExtListenOverflows` |

## 和预计对一下

对上的：
- base 三个步骤的等 accept 队列都是 9（Recv-Q 9、Send-Q 8），`acq_listen` 取走 9 条。
- base `paced` client 连上 16 条，两遍一样；ListenOverflows 约 21 万，也是两遍接近。
- mod `paced`：20000 条全建成，队列 20000，取走 20000；`elapsed_s` 62.49 / 62.50，落在预计的 62.5 到 64 秒里（比预计下限稍小，是 25 ms 间隔本身的累计；预计下限是 20000÷8×25ms=62.5 s，实测 62.490 比它小 10 毫秒，原因没查，可能是定时用累加的 `next_issue`，第一轮不等）。
- mod `paced` 的 ListenOverflows、ListenDrops 都是 0，补丁让三处判满都不再触发。
- mod `burst-cookie`：SyncookiesRecv 大于 0（17702 / 17510），带 cookie 的 ACK 能建出子连接。这就是调研记录"待核 2"里要验证的那一点，验证通过。
- mod `burst-nocookie`：只剩握到一半的队列在限制，TCPReqQFullDrop 约 11 万，30 秒里建成 942 / 833 条，预计"几百到一两千"，对上。

对不上的：
1. mod `burst-cookie`：client 一侧 20000 条都认为连上了，server 一侧的队列只有 19120 / 18693 条，少了 880 / 1307 条。预计是 20000。证据：SyncookiesSent 18587 比 SyncookiesRecv 17702 多 885（第 1 遍），和少掉的 880 接近；同一个步骤里 router 到 server 方向的 netem 丢了 2585 / 2628 个包（`tc -s qdisc` 的 dropped，limit 1000，被 500 个一轮的 burst 挤满）。我的判断是：一部分最后的 ACK 在 netem 里被丢，用 cookie 发出去的 SYN-ACK 没有记录，server 不会重发，client 又不发数据，这条连接永远只有 client 一侧。这个解释和数字吻合，但没有用抓包逐条证实，所以是"推断，没有证实"。第 2 遍 Sent−Recv=1307，少掉 1307，同样吻合。这是 netem 的缓冲限制造成的，不是补丁的问题；做 base 对照时 `burst-cookie` 的 netem 也丢了包（1307）。
2. base `paced` 的 server 一侧 SYN-RECV 预计 7，实际 0（两遍都是）。调研记录"待核 8"已说明这条没读过源码；这里只记下实际值，原因没查清。
3. base `burst-nocookie` 第 1 遍 SYN-RECV 是 4，第 2 遍是 0，client 连上 13 比 9。差别来自抓取时刻上还有几条在路上，没查。
4. 调研记录预计 mod 的 `slab_TCP_delta` 约 4 万，实际 39840 / 39852，对上；预计 base paced 是 client 一侧的 2 万（20000 条 SYN-SENT 也各占一个 TCP 对象），实际 19848，对上。

## 跑的时候发现的事

脚本改了两处（都只加测量，不改步骤）：
- 加了内存保护：等待循环里每 0.5 秒比较 MemAvailable，少 1.5 GB 就停 `acq_conn` 并在汇总里写 `mem_guard_hit=1`。没有触发过。
- 日志里新增三组记录：client 的 `ip_local_port_range`（32768–60999，约 2.8 万个端口，够 2 万条连接）、router 两块网卡的 `tc -s qdisc`（netem limit 确实是 1000，burst 步骤里 eth-s 方向有 dropped）、server 一侧 nstat 的相关计数（Overflows / Drops / ReqQFull / Syncookies）。
- 两种内核都改过的脚本重跑，日志出自同一版脚本。

其他：
- 一条等 accept 的连接占两样东西：一个 TCP 对象（slab 里每个 2368 字节）和一个 request_sock_TCP 对象（328 字节）。mod 的 `paced` 里 request_sock_TCP 活跃数 20048，和队列长度 20000 对应，说明挂在队列上的每个节点就是一个 request_sock（和调研记录"结构"里写的一致）。cookie 路径建出来的子连接同样占一个。
- 整机内存：mod `paced` 里 40000 个 TCP 对象（client、server 各 2 万）合计 slab 约 95 MB，加 request_sock 约 6.6 MB，MemAvailable 少了 116 到 135 MB。要把它拆成 server 一侧单条连接的大小，只能说 slab 对象大小是 2368 + 328 = 2696 字节，加上别的小分配后整机估计是这个数的 2 倍以内；没有单独量 server 一侧的整机内存，不能写成一个确定数。
- `/proc/net/sockstat` 的 TCP mem：base `paced` 是 19712 页，mod 是 256 页。base 里 2 万条 SYN-SENT 的 client 各有一个排着的 SYN 包，我猜这就是那 19712 页；mod 里建好的连接没有排队的数据，所以几乎为零。这是推断，没有直接验证。因此不能用 sockstat 的 mem 去说"挂在队列里的连接占多少内存"，它量不到。
- mod 内核全程没有卡死，没有看到 softlockup 或 BUG（日志里搜过）。`acq_listen` 一次 accept 光 2 万条用时 96 毫秒（第 1 遍），最后 `ss -K` 和杀进程的销毁也没出问题（调研记录"待核 4"，在这个量级上没有看到问题；没有单独核 `dmesg`）。
- 两台实验机共用一台电脑的 CPU：burst 步骤的数受这个影响明显（见下一节）。

## 写稿要注意的

每遍都一样、可以写死的：
- base 的等 accept 队列：9（backlog 8 + 1），三个步骤、两遍都是。
- base `paced` client 连上 16 条，两遍一样。
- mod `paced`：队列 20000、取走 20000、client 连上 20000、ListenOverflows=0、`elapsed_s` 约 62.5 秒（两遍 62.490 / 62.497）。
- mod 的 `paced` TCP 对象增加数约 39840 / 39852，两遍稳定。

每遍差别大、只能说量级的：
- 所有 burst 步骤里 client 连上的条数（base `burst-cookie` 993 对 1952；base `burst-nocookie` 13 对 9；mod `burst-nocookie` 942 对 833）。取决于 client 发包速度、netem 丢包和两台实验机抢 CPU。
- ListenOverflows 等计数（base 10 万到 12 万，两遍差一成）。
- mod `burst-cookie` 的队列长度 19120 对 18693，差来自 netem 丢包，不能写成"20000 条都在队列里"；只能写"几乎都建出来了，少的那部分是 client 以为连上、server 没有记录的"，而且这个原因是推断。
- MemAvailable 变化两遍差到一成多到几倍（base `burst-cookie` -16572 对 -2912，mod `paced` -134800 对 -116300），不要引用到个位数；slab 对象数比它稳定得多，用对象数乘对象大小更靠谱。

日志撑不住、不能写的：
- "每条挂在队列上的连接占 X KB 整机内存"：只有 slab 对象大小（2368 + 328 字节）有直接出处，整机数没有单独量。
- "丢掉的最后一个 ACK 造成 client 以为连上、server 没有"在 base 默认行为里的数：base 的 client 连上数多于队列长度（例如 `paced` 16 对 9）是事实，但 7 条是丢 ACK 还是别的路径，没有逐条抓包验证。
- "SYN 重发的间隔 1、3、7、15 秒"：日志没有量，不要写。

## 核对时发现的出入（2026-12-08）

写正文时把上面的数逐个和 `logs/` 里的日志对过，下面几处对不上。正文用的是日志里的数；上面的原文没有改。

- `run.sh` 的注释写来回约 20 毫秒。netem 只加在 router 的两个出口上，SYN 和 SYN-ACK 各只经过一个，实际来回约 10 毫秒（日志里 `first_ok_s` 是 0.010 到 0.015 秒）。paced 的 25 毫秒间隔仍然够。
- 没改的内核 burst-cookie 那一步，router 上延迟队列丢的包两遍是 1307 和 10326 个；上面只写了第 1 遍。
- `/proc/net/sockstat` 的 TCP mem：没改的两遍是 19712 和 19200 页，改过的是 256 和 515 页；上面只写了第 1 遍。
