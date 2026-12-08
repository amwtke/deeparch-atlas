# 05 待办队列的上限：实验结果

## 跑了什么

- 内核：没改的 7.0.0-lab00，改过的 7.0.0-lab05（补丁：非初始网络命名空间的连接，`tcp_add_backlog` 的 `limit` 改成 `UINT_MAX`）。日志开头都有 `uname -r`。
- 同一版 `run.sh`，每个内核整套跑一遍，每套里每个场景重复两遍（r1、r2）。2026-12-08，mod 15:23:59 开始，base 15:27:29 开始，每套约 3 分 15 秒。
- 三个场景，每个场景都是新建三个网络命名空间重搭拓扑：
  - `check`（01）：不改接收缓冲区，作对照；
  - `main`（02）：主实验，server 把 `SO_RCVBUF` 改成 4096（内核翻倍成 8192），上限变成 104960 字节；
  - `norto`（03）：同 main，但 client 去 server 的路由上设 `rto_min 20s`，卡住期间没有 ACK 不引起超时重发，放手后观察 25 秒。
- 最后用的办法是想法甲：server 正常读 3 秒让窗口长大（`SO_RCVBUF` 自动长到约 9.4 MB，通告窗口约 3.1 MB，client 拥塞窗口约 2000），再改小 `SO_RCVBUF`、进入用 userfaultfd 卡住的 `recv`，卡 8 秒。想法乙没用（见调研记录第二版实验设计）。
- 全程只用普通 TCP socket 和 ip / tc / ethtool / sysctl，没有造包。网络条件：router 上两个方向各加 5 毫秒延迟，server 方向限速 400 Mbit/s（`tc netem`）；client 网卡 `tso off gso off`。
- 实验机里没有装任何额外的包。

## 结果表

"出处"列写的是日志文件名（在 `logs/` 下）和能搜到那一行的关键字。数字写 r1 / r2 两遍。

第一步：卡住是真的，卡住期间的包进了 `tcp_add_backlog`

| 量 | 没改的 7.0.0-lab00 | 改过的 7.0.0-lab05 | 出处 |
|---|---|---|---|
| 卡住时 server 进程的 `/proc/PID/stack` | `handle_userfault`，下面是 `__arch_copy_to_user`、`simple_copy_to_iter` | 同左 | `base-02-main-r1.log`、`mod-02-main-r1.log`，搜 `wchan` |
| 卡住期间 `tcp_add_backlog` 调用次数 | 1911 / 1915 | 1889 / 1891 | `*-02-main-r*.log`，搜 `RESULT`，字段 `hold_calls` |
| 对照（不改缓冲区）待办最大值（字节） | 2851344 / 2861360 | 2880880 / 2846168 | `*-01-check-r*.log`，`hold_maxlen` |
| 对照的上限（字节，当时的 `sk_rcvbuf` 算） | 19066992 / 18878028 | 18570732 / 19319166 | 同上，`hold_limit` |
| 对照里的 `TcpExtTCPBacklogDrop` | 0 / 0 | 0 / 0 | `*-01-check-r*.log`，搜 `TcpExtTCPBacklogDrop` |

第二步、第三步：主实验（`main`）

| 量 | 没改的 7.0.0-lab00 | 改过的 7.0.0-lab05 | 出处 |
|---|---|---|---|
| 当时 `sk_rcvbuf` / `sk_sndbuf` | 8192 / 46080 | 8192 / 46080 | `*-02-main-r*.log`，`RESULT` 的 `hold_rcvbuf`、`hold_sndbuf` |
| 按公式算的上限（字节） | 104960 | 104960 | `hold_limit` |
| `TcpExtTCPBacklogDrop` | 1845 / 1844 | 0 / 0 | `*-summary.txt`，`main_r*_BacklogDrop` |
| `TcpExtTCPBacklogCoalesce` | 82 / 108 | 1791 / 1816 | `main_r*_BacklogCoalesce` |
| 卡住期间待办队列最大值 `sk_backlog.len`（字节） | 100048 / 107288 | 2851832 / 2856176 | `hold_maxlen` |
| 第一次丢包时，调用前的 `len + rmem`（字节） | 105288 / 113976 | 没有丢包 | `FIRSTDROP` 行 |
| 第一次丢包是卡住期间的第几次调用 | 67、72、79、69（main r1、r2，norto r1、r2 依次） | — | `FIRSTDROP`，`hold_call_no` |
| 放手后处理完待办用的时间（`__release_sock` 耗时） | 74 / 108 微秒（处理 100 KB 和 107 KB） | 361 / 463 微秒（处理 2.85 MB） | 第一条 `RELEASE` 行，`duration_us` |
| client `TcpRetransSegs` | 1892 / 2014 | 1939 / 1939 | `main_r*_client_RetransSegs` |
| client `TcpExtTCPTimeouts` | 5 / 5 | 5 / 5 | `main_r*_client_TCPTimeouts` |
| client `TcpExtTCPFastRetrans` | 999（r1） | 0（r1） | `*-02-main-r1.log`，搜 `TcpExtTCPFastRetrans` |
| client `TcpExtTCPSlowStartRetrans` | 888（r1） | 1934（r1） | 同上 |
| server `TcpExtTCPOFODrop` / `TcpExtRcvPruned`（接收队列这一关的丢包） | 2、3 / 3、4 | 125、126 / 125、126 | `main_r*_server_TcpExtTCPOFODrop`、`..._RcvPruned` |
| 放手后第一次读到数据在第几秒 | 第 7 秒 / 第 3 秒 | 第 1 秒 / 第 2 秒 | `main_r*_after_s*_bytes` |
| 放手后读满（每秒 ≥ 45 MB）在第几秒 | 第 8 / 第 8 秒 | 第 2 / 第 3 秒 | 同上 |

第三步：`norto`（client 的 `rto_min` 设成 20 秒）

| 量 | 没改的 7.0.0-lab00 | 改过的 7.0.0-lab05 | 出处 |
|---|---|---|---|
| `TcpExtTCPBacklogDrop` | 1841 / 1824 | 0 / 0 | `norto_r*_BacklogDrop` |
| 卡住期间待办最大值（字节） | 118320 / 102944 | 2882024 / 2885632 | `norto_r*_probe_hold_maxlen` |
| client `TcpRetransSegs` | 2115 / 1876 | 1902 / 2053 | `norto_r*_client_RetransSegs` |
| client `TcpExtTCPTimeouts` | 1 / 1 | 1 / 1 | `norto_r*_client_TCPTimeouts` |
| client `TcpExtTCPFastRetrans`（r1） | 1816 | 0 | `*-03-norto-r1.log` |
| client `TcpExtTCPSlowStartRetrans`（r1） | 298 | 1901 | 同上 |
| server `TcpExtTCPOFODrop`（r1 / r2） | 4 / 3 | 128 / 128 | `norto_r*_server_TcpExtTCPOFODrop` |
| 放手后第一次读到数据在第几秒 | 第 13 / 第 13 秒 | 第 13 / 第 13 秒 | `norto_r*_after_s*_bytes` |

## 和预计对一下

- 预计：没改的内核上，待办累计到约 328 KB（默认缓冲区算的）开始丢包。实际：上限取决于当时的缓冲区，这里把缓冲区改成 8192 以后上限是 104960 字节。没改的内核上待办涨到约 100 到 118 KB 就开始丢，4 次里第一次丢包的位置是 `len + rmem` 在 105288 到 125008 字节，超出算出来的上限 0.3 到 20 KB。会超出一点的原因是源码里合并到队尾那一段（`tcp_add_backlog` 1973 行往下）在判断上限之前，能合并的包不检查上限。对上了（没改的内核上 `BacklogCoalesce` 是 72 到 242，说明确有包走了合并）。
- 预计：改过的内核不丢包，待办队列一直涨。实际：`BacklogDrop` 为 0，待办涨到约 2.85 MB，是上限 104960 字节的约 27 倍，对上。涨到哪里停，由发送方手里的窗口（约 3.1 MB）和 client 没有 ACK 就发不出新数据决定，不是由内核。
- 预计：没改的内核上被丢的包靠重发补，改过的内核上没有重发。实际：改过的内核上也有约 1900 到 2050 个重发，和没改的内核差不多。不是对不上脚本，是这个做法本身的结果：
  - 改过的内核待办放行了，但待办处理完进入接收队列时，接收缓冲区只有 8192 字节，接收队列这一关（`tcp_data_queue`、`tcp_prune_queue`）把后面的包丢了：server 的 `TcpExtTCPOFODrop` 125 到 128，没改的内核上只有 2 到 4（因为没改的内核上待办里本来就只有 100 KB 左右）。这是第二道关，不在补丁改的地方。
  - 改过的内核上 client 的重发几乎全是超时之后的整窗重发：`TcpExtTCPSlowStartRetrans` 1901 到 1934，`TcpExtTCPFastRetrans` 为 0；没改的内核上是 SACK 触发的快速重传占大头（`TcpExtTCPFastRetrans` 999 和 1816）。为什么改过的内核上没有触发快速重传、`TcpExtTCPSackRecovery` 没有出现，没查清。
  - 放手后第一次读到数据的时间，两种内核都在 1 到 13 秒之间，每遍差别很大（`main` 里没改的是第 7、第 3 秒，改过的是第 1、第 2 秒；`norto` 里两边都是第 13 秒），这个量不能用来区分两种内核。
- 预计：改过的内核待办一直涨到耗尽内存。没有测：发送方是守规矩的，涨到窗口那么大就停了。

## 跑的时候发现的事

- 原来的 `run.sh` 调用造包程序、抓包读序号那几步全部删掉，重写。`stuck_reader.c` 用系统自带的 `<linux/userfaultfd.h>` 重写（原来手写结构体），加了"改小缓冲区、关 userfaultfd 放手、放手后改回缓冲区、每秒报读到多少字节"。`tcp_client.py` 改成守规矩的持续写。新增 `probe.bt`。
- 卡住是真的：recv 往 userfaultfd 登记的内存拷贝，缺页没人应答，`/proc/PID/stack` 里是 `handle_userfault`，同时 bpftrace 数到卡住期间 `tcp_add_backlog` 被调用约 1900 次。`__release_sock` 是放手后真正处理待办的地方；一开始把耗时探针挂在 `release_sock` 上，放手后那次待办处理没有被它抓到；改挂 `__release_sock` 后抓到了（原因没有深查）。
- 直接试出来的几个影响（都是先在没改的内核上试，每次不是为了凑预计）：
  - 不限速、不加延迟时，发送方一次发出的是几万字节的大包，一个包就跨过上限，而且接收队列在卡住前已经比上限大，看不出上限的位置，所以加了 5 毫秒延迟和 400 Mbit/s 限速，client 关 tso/gso。
  - 不限速时 server 读得比 client 发得慢，接收队列在改小缓冲区前已经比上限大，第一个包就被丢，不是待办队列满。
- bpftrace 里 `fentry:tcp_add_backlog` 挂不上，换成 `kprobe` / `kretprobe`。
- 没做可选项"多条连接同时卡住看全机 TCP 内存"。
- 没有用 `$H run` 以外的办法取日志；`logs/` 里只有这一版脚本跑出来的日志。开发过程里在实验机上还试跑过几次（包括想法乙一次），日志没有保留，数字不写进结果。

## 写稿要注意的

- 必须写明：这个实验测的是守规矩的发送方；不守规矩的发送方（不看窗口一直灌）没有测，改过的内核上内存最多能涨到多少也就没有测到。本实验里改过的内核上待办最大只到约 2.85 MB，是发送方手里窗口的大小，不能当成"补丁以后内存最多涨这么多"。
- 每遍都一样的：`BacklogDrop` 在改过的内核上是 0；待办最大值在改过的内核上都在 2.85 MB 左右（2846168 到 2885632），在没改的内核上都在上限附近（100 到 118 KB）；没改的内核上 `BacklogDrop` 在 1824 到 1845 之间；对照里（不改缓冲区）没有丢包。
- 每遍差别大、只能说量级的：放手后多久恢复读数据（1 到 13 秒）；`TcpRetransSegs` 在 1876 到 2115 之间，不能用来说"改过的内核重发少了"；`RELEASE` 耗时是微秒级，处理 2.85 MB 约 0.2 到 0.5 毫秒，只能说量级。
- 不能写的：
  - "改过的内核上没有丢包、不用重发"：只有待办这一关没丢，接收队列那一关丢了，重发数和没改的内核差不多；
  - 改过的内核"处理积压更快"：恢复时间没有稳定差别；
  - 改过的内核上待办会无限涨：没测不守规矩的发送方；
  - 第一次丢包"正好在上限处"：只能说在上限附近，会超出 0.3 到 20 KB。
- 这个做法能装过上限，靠的是先通告大窗口、再把 `SO_RCVBUF` 改小，让窗口和上限脱节。正常程序一般不这样做，写稿时要说清楚这是人为造的条件。

## 核对时发现的出入（2026-12-08）

写正文时把上面的数逐个和 `logs/` 里的日志对过，下面几处对不上。正文用的是日志里的数；上面的原文没有改。

- 上面写"通告窗口约 3.1 MB"。日志里只有 check 组支持这个数（server 的 `rcv_wnd` 是 3120640 和 2941440）；main 组卡住期间 server 的 `rcv_wnd` 和 client 的 `snd_wnd` 都是 3072。正文改成：待办里的是缩小缓冲区那一刻已经在路上的包。
