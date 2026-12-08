# 10 probe0：实验结果

## 跑了什么
- 没改的 7.0.0-lab00：整套跑 2 遍（`logs/base-summary.run1.txt`、`logs/base-summary.run2.txt`；`base-*.log` 和 `base-summary.txt` 是第 2 遍）。
- 改过的 7.0.0-lab10：整套跑 2 遍（`logs/mod-summary.run1.txt`、`logs/mod-summary.run2.txt`；`mod-*.log` 是第 2 遍），另加 1 遍把恢复网络后的观察拉长到 240 秒（标签 `modlong`，`logs/modlong-*`）。
- 2026-12-08 13:25 到 13:38 之间跑的。每遍（60 秒观察）约 1.5 分钟，modlong 约 5 分钟。
- 以上都是修完脚本以后的同一版脚本。修脚本之前的几次试跑日志已被覆盖删除。
- 没有往实验机里装任何工具。

## 结果表
| 量 | 没改的 7.0.0-lab00（第1遍 / 第2遍） | 改过的 7.0.0-lab10（第1遍 / 第2遍 / 240秒那遍） | 出处 |
|---|---|---|---|
| client 停住时已写字节 | 524288 / 524288 | 524288 / 524288 / 524288 | `*-summary*.txt` `stall_sent_bytes` |
| 停住时 `ss` 有 persist 定时器 | 1 / 1 | 0 / 0 / 0 | `*-1-stall.log` `timer:(persist` |
| 停住时 `ss` 里 persist 的样子 | `timer:(persist,593ms,1)` 等（第 2 遍） | 没有 timer 字段 | `base-1-stall.log`、`mod-1-stall.log` |
| 停住（判定）前已发的零窗口探测数 | 2 / 2 | 0 / 0 / 0 | `*-1-stall.log` `TcpExtTCPWinProbe` |
| 丢包期内被丢的包数 | 第2遍 3 | 2（第2遍） | `*-2-drop-and-read.log` nft `counter packets` |
| 丢包撤掉后新增探测数（`win_probes`） | 1 / 2 | 0 / 0 / 0 | `*-summary*.txt` `win_probes` |
| 探测总数 | 3 / 4 | 0 / 0 / 0 | `win_probes_total`；`*-3-observe.log` `TcpExtTCPWinProbe` |
| 撤掉丢包后第一次有新进度（相对 go） | 0.922 s / 2.536 s | 无 / 无 / 无 | `first_progress_secs_after_go` |
| 4 MiB 写完 | 是 / 是（相对 go 2.099 s / 3.697 s） | 否 / 否 / 否 | `recovered`、`recover_secs_after_go` |
| 观察时长内 client 已写 | 4194304 | 524288（60 s、60 s、240 s 都没变） | `final_sent_bytes`、`observed_secs` |
| server 收到字节 | 4194304 / 4194304 | 124696 / 125042 / 124792 | `server_recv_bytes` |
| 240 秒内 client 的 `ss` 有没有 timer 字段 | 不适用 | 全程没有（`grep -c timer: modlong-3-observe.log` = 0） | `modlong-3-observe.log` |
| 卡住期间 server 一侧 | 不适用 | Recv-Q 0，已把收到的全读走 | `modlong-3-observe.log` 末尾 server `ss` |
| 停住到 go 的间隔 | 1.14 / 1.10 s | 1.09 / 1.05 s | `stall_to_go_secs` |

## 和预计对一下
- 改过的内核：预计 `persist_timer_seen_at_stall=0`、`win_probes=0`、60 秒内没有新进度、server 只收到一点。全部对上。server 收到 12.5 万字节左右（预计 6.4 到 12.8 万量级）。
- 没改的内核，探测时刻对不上调研记录里的算法：
  - 记录里假设从"判定停住"才开始算，实际 client 停写时探测已经在发了（停住判定之前已有 2 个探测，`ss` 里已是 backoff 1 到 2）。所以丢包期落在哪一次探测的前后，每遍不同。
  - 预计"恢复在 go 后约 2.0 秒、探测 4 到 5 个"：实测探测总数 3 或 4，恢复在 go 后 0.92 s 或 2.54 s，两遍不同。差别来自丢包窗口恰好吞掉哪一个回答；日志里只记了窗口期内被丢的包数（3 个，包含窗口更新和探测回答），没有逐包时间，具体吞了哪几个没查清。
  - 但"没改的内核靠探测恢复"这一点成立：两遍都靠探测拿到新窗口后写完。
- 改过的内核卡住以后"最后是什么让它恢复或断掉"：在观察的 240 秒内什么也没发生，没有恢复、没有断开，client 的 `ss` 里没有 timer 字段（没有任何定时器）。240 秒以后的事没有观察（client 脚本自己的 socket 超时设为 400 秒，没等到）。

## 跑的时候发现的事
脚本修了几处（都在 `drive.py` / `zwserver.py` / `run.sh`）：
1. 时间解析错：`tval` 用的正则 `t=([0-9.]+)` 会匹配到 `sent=524288` 的结尾 `t=`，把已写字节数当成时刻，造成 `first_progress_secs_after_go=589810.789` 和负的 `stall_to_go_secs`。不是两头用了不同的时钟（都是 `time.monotonic()`），是字符串解析错。改成 `\bt=`。
2. 丢包规则一直没生效：nft 里链名 `fwd` 是关键字，`add chain ip lab fwd` 语法错误，所以旧版（以及我修时间解析后的第一遍）根本没丢包，6 个 nft 命令都报错但脚本照常往下走。链名改成 `dropc`，并把大括号参数单独加引号。这是旧版 `win_probes=0` 的主要原因之一，也让"丢包"这一步空跑。修好以后 `nft list ruleset` 里能看到 `counter packets 2/3 drop`。
3. 数探测包：旧版 `win_probes` 只算停住判定以后的增量，而此时 client 已经发了 2 个探测。现在汇总里同时写 `win_probes`（判定后）、`win_probes_before_drop`、`win_probes_total`。数的是 `nstat` 的 `TcpExtTCPWinProbe`，每个数都能在日志里搜到那一行。
4. `zwserver.py` 原来每收 1 MiB 才记一行，改过的内核上 server 只收 12 万字节，汇总里是 0。改成每次读都记一行。
5. 观察阶段每 5 秒的快照里加了 server 一侧的 `ss`，最后加了 server 的 `ss -tnmi`；加了 `modlong` 标签（标签以 long 结尾时观察 240 秒，client/server 自身上限 400 秒）；`run.sh` 里整套上限从 300 秒改到 480 秒。

影响怎么解读：
- 脚本的"停住"是 client 一秒没有新进度，此时没改的内核探测定时器已经转了 2 圈，所以量到的"第一次有新进度"取决于丢包窗口和探测时刻的相对位置，每遍可以差一倍以上。
- 没改的内核里 client 恢复后很快写完 4 MiB（约 0.3 到 1.2 秒内），因为 veth 上带宽大。
- 本实验只量了发送方 `TcpExtTCPWinProbe`，没有抓包，所以"探测包是否真的到了线上"没有独立抓包印证，只有 `ss` 的 persist 和这个计数器。

## 写稿要注意的
- 每遍都一样、可以写死的：改过的内核停住时没有 persist 定时器；探测数一直是 0；client 停在 524288 字节；server 只收到 12.5 万字节左右（三遍在 124696 到 125042 之间，具体数不要写死，只能说约 12.5 万）；240 秒内没有恢复也没有断开，`ss` 全程没有 timer 字段。
- 每遍差别大、只能说量级的：没改的内核的恢复时刻（0.9 到 2.5 秒 after go）和探测总数（3 或 4）。
- 日志撑不住、不能写的：240 秒以后会怎样；探测间隔的具体数（0.2 / 0.64 / 1.48 / 3.12 秒这组推算没有实测对上）；丢包窗口具体吞了哪几个包；"没有任何东西会唤醒它"只能写成"观察的 240 秒内没有"。
