# 07 重发的两条路：实验结果

## 跑了什么
- 没改的内核 `7.0.0-lab00`：2 遍（标签 `base`、`base2`）；改过的内核 `7.0.0-lab07`：2 遍（`mod`、`mod2`）。每遍里有两种情况：er3（`tcp_early_retrans=3`，超时前试探开着）、er0（设成 0）。
- 都是 2026-12-08 在实验机上跑的（实验机时钟 14:11 到 14:17）。每遍整套约 67 到 75 秒（20 MiB 传两次）。四遍用的是同一版脚本。
- 额外：改过的内核上手动跑了一遍 `probe`（同一套脚本），同时挂 bpftrace 看超时前试探（TLP）的调用（`logs/mod-tlp-probe.txt`，探针只跑了前 60 秒）。
- 拓扑：client、router、server 三个命名空间，两段链路各 10 毫秒延迟，连接建好后 router 往 server 一侧加 1% 随机丢包（netem，seed 7）；client 向 server 传 20971520 字节。

## 结果表
每格写两遍的值（第 1 遍 / 第 2 遍）。第 1 遍来自 `<标签>-summary.txt`，第 2 遍来自 `base2-summary.txt`、`mod2-summary.txt`（内容也复制在 `base-summary.run2.txt`、`mod-summary.run2.txt`）。

| 量 | 没改的 7.0.0-lab00 | 改过的 7.0.0-lab07 | 出处（日志文件名，关键字） |
|---|---|---|---|
| 用时 er3（秒） | 26.763 / 26.873 | 35.482 / 36.299 | `*-summary.txt` `er3_elapsed_s` |
| 用时 er0（秒） | 26.140 / 26.769 | 36.660 / 36.239 | `er0_elapsed_s` |
| 传完（done） | 四组全是 1 | 四组全是 1 | `done=` |
| netem 丢包数 | 123 / 123（er0 也是 123） | 123 / 123 | `netem_drops`，`base-er3.log` 里 `dropped 123` |
| TCPFastRetrans | 123 / 123（er0：123 / 123） | 0 / 0（er0：0 / 0） | `TCPFastRetrans` |
| TCPSackRecovery | er3 109 / 112；er0 110 / 110 | 0 / 0 | `TCPSackRecovery` |
| TCPTimeouts | 0 / 0（er0 也是 0） | er3 78 / 79；er0 75 / 76 | `TCPTimeouts` |
| TCPSlowStartRetrans | 0 | er3 45 / 44；er0 48 / 47 | `TCPSlowStartRetrans` |
| TCPLossProbes | 0（四组） | 0（四组） | `TCPLossProbes` |
| TcpRetransSegs | 123（四组都是 123） | 123（四组都是 123） | `RetransSegs` |
| TCPSackFailures | 0 | er3 78 / 79；er0 74 / 76 | `TCPSackFailures` |
| TCPSpuriousRTOs（= TCPLossUndo） | 0 | er3 13 / 12；er0 7 / 8 | `TCPSpuriousRTOs` |
| TCPLostRetransmit | 0 到 2 | 0 到 1 | `TCPLostRetransmit` |
| client 收到的确认数 InSegs | 1717 到 1895 | 2573 到 2636 | `InSegs` |
| `ss -ti` 里最大的 rto（毫秒） | 224 到 225 | 448 到 450 | `ss_max_rto_ms`（每 2 秒一个样本，约 18 个） |
| `ss -ti` 里最大的 cwnd | 17 到 23 | 30 到 44 | `ss_max_cwnd` |

## 和预计对一下
- 对上的：改过的内核 `TCPFastRetrans` 和 `TCPSackRecovery` 都是 0；没改的内核 `TCPTimeouts` 是 0；没改的内核用时 26 到 27 秒，在预计的 15 到 30 秒里；`TCPFastRetrans` 约等于丢包数（123）；netem 丢包数 123，在预计的 130 到 170 之外（略少），因为丢的个数只取决于发出的包数和 seed，见下。
- 对不上的一：用时。预计改过的内核 30 到 70 秒、是没改的几倍；实际 35.5 到 36.7 秒，约是没改的 1.35 倍（多了约 9.5 秒）。超时次数 75 到 79，落在预计的 60 到 145 里。原因（有证据的部分）：改过的内核里洞没补上时，被选择确认的包会让在途包数下降，发送方继续发新数据（调研记录"副作用"那条），而且超时发生在 Loss 状态，之后的洞靠确认补（`TCPSlowStartRetrans` 约 45，`InSegs` 比没改的多约 800）；等 RTO 的时间被和后续数据的传输重叠了一部分。没有做更细的拆分，每次超时具体"白等"多久没有量。
- 对不上的二：`TCPLossProbes` 在改过的内核 er3 里也是 0，预计是不为 0。查到的：探针显示 `tcp_schedule_loss_probe` 被调用 2749 次，其中返回 1（试探定时器挂上了）1383 次，`tcp_send_loss_probe` 调用 0 次。所以试探定时器一直挂上了，但每次都在到点（约 42 毫秒）前被后面到的确认重新安排掉，没有一次触发。为什么在没改的内核里也是 0 同理（没单独探没改的内核）。因此 er3 和 er0 在用时上没有可测的差别（改过的：35.5 / 36.3 对 36.7 / 36.2，差别小于两遍之间的波动）。预计里"er3 多等约 42 毫秒"这条没有证据，不能写。
- 预计里"超时后后面的洞靠确认补"：有旁证（见上），没有逐个洞验证。
- `TCPSackFailures` 约等于 `TCPTimeouts`、`TCPSpuriousRTOs` 7 到 13 次：这两个是调研记录没预计到的。`TCPSackFailures` 是在 Open / Disorder 状态下超时时加一，和这个补丁的行为吻合；`TCPSpuriousRTOs` 是超时重发后马上发现原包其实到了（被选择确认的包让定时器误触发），没查具体机制。

## 跑的时候发现的事
- 没有出现 nft 规则；tc 用的是 netem。脚本现在在加丢包之后核对 `tc qdisc show` 里有 `loss 1%`，结束时核对 `dropped` 不为 0，否则写进 `out/*.err` 并在汇总里 `errors=` 显示；四遍都是 `errors=none`。`tc -s qdisc` 里的 `dropped` 用 `grep -o 'dropped [0-9]*' | head -1`，该行里只有这一个匹配，取的是对的。
- gso_max_segs 1 核实：日志里 `ip -d link` 读回 `gso_max_segs 1`，设置生效。效果证据：client 的 `OutSegs`（14488 到 14491）几乎等于 router 一侧 netem 的 `Sent ... 14497 pkt`，也就是 router 看到的每个包带一个 MSS，netem 没有一次丢大包；丢 123 个包对应重发 123 个包（`RetransSegs` = 123）。结论：对结果没有放大丢包的影响。
- netem 丢包数在所有组都是 123：seed 固定，丢包只由"第几个包"决定，两种内核发出的包数几乎一样，所以丢的数一样；`RetransSegs` 也都是 123（重发的包没有再被丢到的话每个丢包一次重发），所以不能用丢包数的差别当作内核之间的差别。
- 脚本修了几处：（1）`cleanup` 里的 `pkill -f "xfer.py"` 改成 `pkill -x python3`；（2）加了 tc 规则和丢包数的检查；（3）`summarize.py` 加了从 `ss -ti` 日志里取最大 rto、cwnd（正则 `(?<![\w_])rto:(\d+)` 只匹配 `rto:` 字段）和 errors。首次读的旧日志（改之前的 base）已删，现在所有日志都出自同一版脚本。原脚本没有发现数据上的错误：没改的内核第一遍的数（用时 30 秒、123 丢包、0 超时）合理。
- 实验机开始时留有三个旧的网络命名空间（client、router、server），脚本开头的 `cleanup` 会清掉，没有影响结果。
- `ss` 日志样本只有每 2 秒一个，`rto` 最大值只是样本里的最大，不是全程最大。

## 写稿要注意的
- 每遍都一样的：改过的内核 `TCPFastRetrans`、`TCPSackRecovery` 是 0，没改的内核 `TCPTimeouts` 是 0；netem 丢包数 123；`RetransSegs` 123；`TCPLossProbes` 0。
- 每遍差别大、只能说量级的：改过的内核超时次数 75 到 79；`TCPSpuriousRTOs` 7 到 13；`TCPSackRecovery`（没改）109 到 112；`ss` 里的 cwnd。用时差只能说"改过的约 36 秒、没改的约 26 到 27 秒，多约三分之一"，每种两遍的波动在 1 秒以内。
- rto：没改的约 224 到 225 毫秒（和调研记录的 220 毫秒估计一致）；改过的最大约 450 毫秒，是超时后翻倍（退避一次）的值。
- 不能写：（1）"超时前试探在这个实验里起了作用"；日志里它一次都没发出。（2）"超时次数 = 丢包数"：只有约 78 次超时对 123 个丢包。（3）"补丁让用时变成几倍"：实测约 1.35 倍。（4）每次超时白等多久：没量。（5）这套数是 1% 丢包、20 毫秒往返、20 MiB 下的结果，别的条件下没有测过。

## 核对时发现的出入（2026-12-08）

写正文时把上面的数逐个和 `logs/` 里的日志对过，下面几处对不上。正文用的是日志里的数；上面的原文没有改。

- 没改的内核 client 的 `InSegs`：四份日志是 1745、1829、1867、1895；上面写的"1717 到 1895"应为 1745 到 1895。
