# 11 小包合并和延迟确认：实验结果

## 跑了什么

- 没改的内核 7.0.0-lab00、改过的内核 7.0.0-lab11，实验机 tcp-lab。日志开头的 `uname -r` 都核对过。
- 每种内核整套跑两遍，四遍用同一版脚本（脚本比上一位助手的多一轮 `dack_hold`，见下文）。
- 时间：2026-12-08，没改的第一遍 14:47 开始、第二遍 14:48 开始；改过的第一遍 14:49 开始、第二遍 14:51 开始。每遍 7 轮，整套约 65 秒。
- 上一位助手留下的旧日志原样挪到了 `logs-old/`，没动。旧日志只拿来对照，下面的数全部取自新跑的日志。
- `logs/` 里：`*-summary.txt` 和各轮 `.log` 是第一遍；`*-summary.run2.txt` 是第二遍的汇总（第二遍的各轮 `.log` 没有单独留，只留汇总）。
- 实验机里没有装任何额外的包。

七轮设置，各自想量什么（client 每 100 微秒写 1 字节，共 10000 次，往返 20 毫秒，client 的初始拥塞窗口设为 1000，iw10 除外）：

| 轮 | Nagle | autocorking | 接收方 | 想量什么 |
|---|---|---|---|---|
| dflt | 开 | 开 | 正常 read | 默认状态下发了多少包 |
| noac | 开 | 关 | 正常 read | 去掉 autocorking，只看 Nagle 加延迟确认 |
| nodelay | 关（TCP_NODELAY） | 开 | 正常 read | 只看 autocorking 有没有起作用 |
| nodelay_noac | 关 | 关 | 正常 read | 两处合并都去掉，每次 write 一个包的上限 |
| quickack | 开 | 关 | 每次 read 后设 TCP_QUICKACK | 去掉延迟确认，看 Nagle 的节拍 |
| dack_hold | 开 | 关 | accept 后 3 秒内不 read | 新加的一轮：应用不 read 时，确认只能靠内核的延迟确认定时器 |
| iw10 | 关 | 关 | 正常 read | 对照：初始拥塞窗口保持默认 10，发送被窗口卡住时的样子 |

## 结果表

包数、字节数这类量（每遍应该一样的，实际见右两列的两遍取值）：

| 量 | 没改 lab00（第一遍 / 第二遍） | 改过 lab11（第一遍 / 第二遍） | 出处 |
|---|---|---|---|
| dflt 带数据的包数 | 48 / 47 | 10000 / 10000 | `*-dflt.log` 及 summary，`dflt_data_pkts` |
| dflt 线上字节 | 13168 / 13102 | 670000 / 670000 | `dflt_wire_bytes` |
| dflt 最大包负载 | 249 / 250 | 1 / 1 | `dflt_max_payload` |
| noac 包数 | 46 / 46 | 10000 / 10000 | `noac_data_pkts` |
| noac 线上字节 | 13036 / 13036 | 670000 / 670000 | `noac_wire_bytes` |
| quickack 包数 | 46 / 46 | 10000 / 10000 | `quickack_data_pkts` |
| quickack 线上字节 | 13036 / 13036 | 670000 / 670000 | `quickack_wire_bytes` |
| dack_hold 包数 | 29 / 29 | 10000 / 10000 | `dack_hold_data_pkts` |
| dack_hold 线上字节 | 11914 / 11914 | 670000 / 670000 | `dack_hold_wire_bytes` |
| dack_hold 最大包负载 | 610 / 610 | 1 / 1 | `dack_hold_max_payload` |
| nodelay 包数 | 10000 / 10000 | 10000 / 10000 | `nodelay_data_pkts` |
| nodelay_noac 包数 | 10000 / 10000 | 10000 / 10000 | `nodelay_noac_data_pkts` |
| nodelay、nodelay_noac 线上字节 | 670000 | 670000 | `*_wire_bytes` |
| iw10 包数 | 9175 / 9177 | 9187 / 9206 | `iw10_data_pkts` |
| iw10 最大包负载 | 191 / 191 | 191 / 191 | `iw10_max_payload` |
| 各轮负载总字节（client 写出、server 收到） | 10000 | 10000 | `*_payload_bytes`、`*_server_bytes` |
| 各轮 `TcpExtTCPAutoCorking` 计数 | 0 | 0 | 各 log 里 `TcpExtTCPAutoCorking` 行（14 个 log 全是 0） |
| tcpdump 丢包 | 0 | 0 | 各 log 里 `packets dropped by kernel` |

延迟这类量（只看量级）：

| 量 | 没改 lab00 | 改过 lab11 | 出处 |
|---|---|---|---|
| 相邻两个数据包间隔的中位数，dflt/noac/quickack | 约 22 到 24 毫秒（略大于往返 20 毫秒） | 0.10 毫秒（等于写的间隔） | `*_gap_median_ms` |
| 相邻间隔中位数，dack_hold | 约 20 毫秒 | 0.10 毫秒 | `dack_hold_gap_median_ms` |
| 写循环用时 | 999 毫秒 | 999 毫秒 | `*_client_loop_ms` |
| 写迟到最大值（iw10 以外） | 几十到约 500 微秒，每遍不同 | 同量级 | `*_write_late_max_us` |
| 写迟到最大值（iw10） | 约 17 到 24 毫秒 | 约 17 毫秒 | `iw10_client_write_late_max_us` |
| 抓包里 server 回的纯 ACK 个数（nodelay 类） | 9893 到 10000，每遍不同 | 9987 到 10002 | `*_pure_acks` |

没改的 dflt、noac、quickack 包数在 46 到 48 之间，每遍差一两个；dack_hold 两遍都是 29。

## 和预计对一下

- 改过的内核：预计关掉 autocorking 后接近 10000 个 1 字节的包、线上约 67 万字节，对上了（670000 = 10000 × 67）。预计"mod 的 dflt、noac 和 base 的 nodelay、nodelay_noac 同结果"，对上了：包数、字节数完全相同。
- 没改的内核预计 noac 约 27 个包、quickack 约 50 个、线上约 1.2 万到 1.3 万字节。实际 noac 46、quickack 46，线上约 1.3 万字节，字节量对上，包数和 noac 的预计对不上；dflt 同样是 46 到 48。原因（见下面的追查）：server 在 read 里阻塞等数据，应用一读完，内核就立刻发确认，延迟确认的 40 毫秒基本没用上，所以 noac 和 quickack 没有差别，每包间隔约一个往返加一点处理时间。
- 追查证据：新加的 dack_hold 轮让 server 不 read，确认只能靠延迟确认定时器。结果 29 个包，包长分布是 16 个 200 字节、10 个 610 字节（另有 3 个零散的）。200 字节对应约 20 毫秒的写入量（每毫秒 10 字节），610 字节对应约 60 毫秒，也就是 20 毫秒往返加约 40 毫秒延迟确认。16 加 10 与预计的"头 16 个包一个往返一个、之后每轮约 60 毫秒"吻合，预计包数 27 左右，实际 29。这说明 noac 轮 46 个包是 server 的 read 触发了确认，不是延迟确认没有。源码依据：`net/ipv4/tcp.c` 的 `__tcp_cleanup_rbuf` 里，有"有小包在队列、且这次 read 把接收缓冲读空"就立刻确认的条件（`ICSK_ACK_PUSHED` 与 `copied > 0`）。我读了这段条件，但没有用探针确认 noac 轮里就是这个分支发的确认，所以是"解释得通、没有直接计数"。
- 预计 nodelay 轮（autocorking 开）可能每 10 毫秒放出一个包、约 100 个包。实际 10000 个包，`TcpExtTCPAutoCorking` 计数是 0，也就是 autocorking 在这套拓扑里一次都没触发。可能的原因：源码里 `net/ipv4/ip_input.c` 的 `ip_rcv_core` 对收到的包调 `skb_orphan`，包在 router 的 IP 入口就释放了发送端对 `sk_wmem_alloc` 的引用，所以 client 的 `sk_wmem_alloc` 很快回落，`tcp_should_autocork` 里"前面还有包没释放"的条件不成立。这是读源码得出的，没有用探针验证。调研记录里"要等到 netem 在途 10 毫秒才释放"的推测与实测不符。
- iw10：预计包数明显少于 10000，实际约 9200，只少了不到一成，改过和没改的内核一样。窗口卡住的时间很短：`ss` 里 cwnd 很快涨到三百多（写到一半时 cwnd 346 到 357，在途 200 个包），之后窗口不再是瓶颈。
- 预计线上每个 1 字节的包 67 字节（含时间戳选项 12 字节），对上。

## 跑的时候发现的事

- 旧日志（`logs-old/`）：没改 dflt 47、noac 50、quickack 45，改过的全部 10000，量级和新结果一致，但没有 dack_hold 轮，也没法确认出自哪一版脚本，所以没采用。
- 脚本改了两处，都是为了加 dack_hold 这一轮，别的轮的做法没动：`nl_server.c` 加了可选第 4 个参数（accept 之后先睡多少毫秒再 read）；`run.sh` 的 `round` 函数加了第 6 个参数并新增一行 `round dack_hold ...`。因此四遍都是改完以后重新跑的。
- 流程上的一处坑：`run` 会把实验机里 `logs/` 整个取回，实验机里还留着上一遍和旧助手的文件，会盖掉本地同名文件。我在每遍之后把需要的第一遍日志从备份放回了 `logs/`。`logs/` 里的 base 日志和 `base-summary.txt` 是没改内核第一遍的原件，`mod-*` 日志和 `mod-summary.txt` 是改过内核第一遍的原件；两个 `.run2.txt` 是第二遍的汇总。`base-run.out`、`mod-run.out` 也是各自第一遍的屏幕输出（开头的时间可核对）。
- 没改的内核上 quickack 和 noac 没有差别（原因见上），所以 quickack 这一轮没有量出"去掉延迟确认"的效果，要看延迟确认的作用得看 dack_hold。
- dack_hold 里 server 只 read 一次（`server_reads=1`），`server_first_to_last_ms=0`，这一轮的 server 侧时间数没有意义。
- iw10 轮里写迟到最大值有十几毫秒，是因为窗口刚开始被卡住，client 的写被延后，其他轮没有这个现象。

## 改过的内核上哪些设置变了、哪些没变

- 变了：dflt、noac、quickack、dack_hold。这四轮在没改的内核上都开着 Nagle（没设 TCP_NODELAY），被改的 `tcp_nagle_check` 起作用，改过以后永远返回"不用等"，所以都变成每次 write 一个包，10000 个。
- 没变：nodelay、nodelay_noac、iw10。这三轮 client 都设了 TCP_NODELAY，`nonagle` 字段已经是 OFF，`tcp_nagle_check` 里 `!nonagle` 这一项为假，没改的内核上这个判断本来就返回"不用等"，补丁的那个提前 return 没有改变任何结果。这是对源码条件的读法，加上包数、字节数都完全一致，我认为成立。iw10 的包数在 9175 到 9206 之间，改过和没改的两边落在同一范围，差别是波动，不是补丁造成的；包数少于 10000 是拥塞窗口的作用，和 Nagle 无关。
- dack_hold 的纯 ACK 个数在改过的内核上是 53（没改的 32）：这一轮 server 不 read，接收方对 10000 个小包只靠延迟确认定时器发 ACK，所以 ACK 很少；这和发送方的 Nagle 判断无关，是接收方行为。没改的 32 与 29 个数据包对应。

## 写稿要注意的

- 每遍基本一样的：改过内核所有轮的包数（10000）、线上字节（670000）、最大包负载（1）；没改内核 nodelay、nodelay_noac 的包数和字节；dack_hold 的包数 29、字节 11914、最大负载 610（两遍相同）；各轮负载总字节 10000。
- 每遍有差别、只能说量级的：没改内核 dflt、noac、quickack 的包数（46 到 48）和相邻间隔中位数（约 22 到 24 毫秒）；iw10 的包数（9175 到 9206，约 9200）；纯 ACK 个数（nodelay 类在 9893 到 10002 之间）；写迟到最大值。
- 日志撑不住、不能写的话：
  - "延迟确认让 Nagle 每个包多等 40 毫秒"，在正常 read 的 server 上没有观察到（noac 和 quickack 一样）；只能写"应用不 read 时（dack_hold）才看到约 60 毫秒一轮"。
  - "autocorking 在默认设置下压住了小包"：本拓扑里计数为 0，没看到。
  - "noac 轮的确认是 read 触发的"：只有源码条件和 dack_hold 的对比，没有直接计数，写作"解释得通"。
  - autocorking 没触发的原因（router 入口 `skb_orphan`）是读源码的推断，没有用探针验证。
  - 本实验只是两个命名空间加一个 router 的虚拟网络，往返 20 毫秒，不能直接说成真实网络上的数。

## 核对时发现的出入（2026-12-08）

写正文时把上面的数逐个和 `logs/` 里的日志对过，下面几处对不上。正文用的是日志里的数；上面的原文没有改。

- 没改的内核 iw10 第一遍的包数：`base-summary.txt` 和 `base-iw10.log` 是 9214；上面写的是 9175。
- 没改的内核 iw10 的最大包负载：日志是 192；上面写的是 191。
- iw10 写到一半时的拥塞窗口：日志是 369（没改的）和 357（改过的）；上面写的是 346 到 357。
- iw10 写迟到的最大值：日志是 16 到 18 毫秒；上面写的是 17 到 24 毫秒。
- iw10 以外各轮写迟到的最大值：没改的内核 nodelay 第一遍是 949 微秒；上面写的是到约 500 微秒。
- 改过的内核 nodelay 几轮里纯确认的个数：日志是 9990 到 10002；上面写的是 9987 到 10002。
