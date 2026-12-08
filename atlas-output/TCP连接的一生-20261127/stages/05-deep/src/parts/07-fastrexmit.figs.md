# §11 两张图的规格

这一节只有一组实验：er3 和 er0 搭法相同，只差 `tcp_early_retrans` 一个可调项，两遍之间也只是重跑；挂探针那一遍也是同一套搭法，只多了一个在 client 内核里数函数调用的探针。所以没有图 C，这些都画在图 B 里。

## 图 A：pics/05-07-fastrexmit-path.svg

标题：§11 丢了的包，是怎么被发现的

副标题：左半是处理确认时从收包走到标丢再到重发，右半是重发定时器到点；红色的是这次改的那个判断，过了它的包才会被标成"丢了"。

版面：画布 1200 宽，高 640 左右。左半约占 2/3，从上到下一条主路；右半约占 1/3，也是从上到下一条短路。两半之间留一条竖的空隙，不连线。图上的函数卡片最多 7 张（下面列的 7 张）；`tcp_ack`、`tcp_newreno_mark_lost` 只作为箭头或分支上的小字出现，不画成卡片。

左半的上方，一个小图标加一行字："谁在动：收包的软中断（程序占着连接记录时，是程序放锁时）"。从它出发的第一根箭头，箭头上写"确认可疑：没确认新数据、带拥塞提示、或连接不在 Open 状态（`tcp_ack` 里，net/ipv4/tcp_input.c:4382）"。

左半的卡片，每张两行字（第一行白话，第二行小字是函数名和位置）：

1. 卡片：按拥塞状态分支。小字：`tcp_fastretrans_alert`（net/ipv4/tcp_input.c:3328）。字：Recovery、Loss、其余状态，三个分支各调一次判丢包。
2. 卡片：判丢包的总入口，红色，加粗边框。小字：`tcp_identify_packet_loss`（net/ipv4/tcp_input.c:3297）。卡片旁挂一块红色标签："改的判断：不是初始命名空间，并且 `icsk_ca_state` 不是 Loss，就直接返回，不标任何包（补丁）"。标签里的两个条件分成两行，第二行旁边画一个小绿勾，字"Loss 状态放行：超时之后的恢复照旧"。
3. 过了判断（没被拦住）的箭头向下，到卡片：按发送时间判丢包。小字：`tcp_rack_mark_lost`（net/ipv4/tcp_recovery.c:95）。字：沿 `tsorted_sent_queue` 从最早发的包往后看；等过"往返时间加乱序窗口"的包，标上 `TCPCB_LOST`。卡片旁有一行小字："不带选择确认的连接走 `tcp_newreno_mark_lost`（net/ipv4/tcp_recovery.c:142）：`sacked_out` 达到 `reordering`（3）就把队首的包标丢"。
4. 卡片：有包被标丢，进恢复状态。小字：`tcp_enter_recovery`（net/ipv4/tcp_input.c:3177）。字：`lost_out` 不是 0（`tcp_time_to_recover`，net/ipv4/tcp_input.c:2716）；`TCPSackRecovery` 加一。
5. 卡片：把标了丢的包重发。小字：`tcp_xmit_retransmit_queue`（net/ipv4/tcp_output.c:3727）。字：不在 Loss 状态，重发的包记进 `TCPFastRetrans`；在 Loss 状态，记进 `TCPSlowStartRetrans`（net/ipv4/tcp_output.c:3770-3773）。

左半的箭头：1 到 2 灰蓝；2 到 3 灰蓝，箭头上写"没被拦住（原来的内核都走这里）"；3 到 4 到 5 灰蓝。2 的红色标签处再引一根红色箭头，向右拐出，指向一个灰色虚线框，框里写"被拦住：确认里的信息不再标丢，`lost_out` 保持 0，连接停在 Open 或 Disorder，不重发"，这个框的箭头指向图的右半的卡片 6 的上沿，箭头上写"丢了的包只能等定时器"。

右半的卡片：

6. 谁在动：定时器。卡片：重发定时器到点。小字：`tcp_retransmit_timer`（net/ipv4/tcp_timer.c:534），由 `tcp_write_timer_handler`（net/ipv4/tcp_timer.c:694）分派。字：发出队首的包，记进 `TCPTimeouts`（net/ipv4/tcp_timer.c:602）；这一个包不记进上面两个重发计数。
7. 卡片：进 Loss 状态。小字：`tcp_enter_loss`（net/ipv4/tcp_input.c:2553）。字：窗口缩到在途包数加 1（net/ipv4/tcp_input.c:2573）；队首和已等够时间的包标丢（`tcp_timeout_mark_lost`，net/ipv4/tcp_input.c:2523）。

右半的箭头：6 到 7 灰蓝。7 再引一根箭头，回指到左半卡片 1，虚线，箭头上写"之后的确认仍走左边这条路，在 Loss 状态里放行（net/ipv4/tcp_input.c:3403）"。

右半下方，一块小卡片，紫色：超时前的试探。字：`tcp_early_retrans` 取 3 或 4，带选择确认、状态是 Open 或 CWR 时才挂试探定时器；到点调 `tcp_send_loss_probe`（net/ipv4/tcp_output.c:3172）。卡片上写"本实验里一次也没有到点（TCPLossProbes 0）"。

左下角小字：C1·发包带上指纹：丢了没人通知，只能自己判断；C2·到的次序不保证：个数的门槛 `reordering` 和乱序窗口；C3·延迟不可预知：按往返时间比较，定时器下限 200 毫秒。

配色沿用项目里固定的五色：卡片 1、3、4、5 用蓝色；被改的判断卡片 2 和红色标签用红色；定时器卡片 6、7 用橙色；试探卡片和 `tsorted_sent_queue`、`TCPCB_LOST` 这类队列和标记用紫色；没被拦住后正常结束的终点（卡片 5 之后）用绿色小圆点。

## 图 B：pics/05-07-fastrexmit-exp.svg

标题：§11 实验：丢了包以后，两种内核怎么补

副标题：上栏没改的内核 7.0.0-lab00，下栏改过的内核 7.0.0-lab07，同一样东西画在同一个位置；数是两遍的值，用 / 隔开，第 1 遍在前。

版面：画布 1200 宽，高 820 左右。左边一列是栏名；每栏里从左到右画三个命名空间 client、router、server，各一个大框，两栏里三个框的位置、大小相同。两栏之间一条对比带；最下面一条统计带。

每栏每个框里：

client 框：传文件的小程序（发送端，传 20971520 字节，传完等 server 回一个字节）。框里一块小卡片"client 一侧的计数"，位置两栏相同。
router 框：写"两个出口各加 10 毫秒延迟，来回约 20 毫秒；连接建好后，往 server 一侧的出口加 1% 随机丢包（netem，seed 7）；丢包数 123"（日志：每个 *-er3.log 的 `tc qdisc show`、`dropped 123`；run.sh 的 netem 设置）。两栏相同。
server 框：传文件的小程序（接收端，读到对方关闭，回一个字节）。

连线：client 到 router，router 到 server，各一根粗线，写 10.0.1.2、10.0.2.2、端口 9000。线上加一个小图标写"client 的网卡每个包只带一个 MSS（`gso_max_segs 1`，日志：*-er3.log 里 `ip -d link` 读回）"。router 到 server 那一段上，画一个小叉，字"丢 123 个"。

上栏（没改的内核）要标的东西：

1. client 卡片：`TCPFastRetrans` 123 / 123（er0：123 / 123）；`TCPSackRecovery` 109 / 112（er0：110 / 110）；`TCPTimeouts` 0；`TCPSlowStartRetrans` 0；`TCPLossProbes` 0。出处：base-summary.txt、base2-summary.txt 里 er3_ 和 er0_ 开头的同名行。
2. 数据线：一条蓝色实线，client 到 server，标"丢了的包大多在确认里被发现，当场补上"；线旁一个小弧形箭头，从 server 回 client，标"确认里写着：后面的收到了，中间缺一段"。
3. 用时：er3 26.763 / 26.873 秒，er0 26.140 / 26.769 秒（base-summary.txt 的 er3_elapsed_s、er0_elapsed_s；base2-summary.txt 同名行）。写在 client 卡片下面。
4. 小字：`RetransSegs` 123（四组，*-summary.txt）；`ss` 样本里最大的 rto 224 到 225 毫秒，最大的 cwnd 17 到 23（四组的 er3_ss_max_rto_ms、er3_ss_max_cwnd 和 er0_ 同名行，范围取四组的最小到最大）。

下栏（改过的内核）要标的东西：

1. client 卡片：`TCPFastRetrans` 0 / 0（er0：0 / 0）；`TCPSackRecovery` 0；`TCPTimeouts` 78 / 79（er0：75 / 76）；`TCPSlowStartRetrans` 45 / 44（er0：48 / 47）；`TCPLossProbes` 0。出处：mod-summary.txt、mod2-summary.txt 里同名行。
2. 数据线：一条蓝色实线，client 到 server；线上画一个红色的横杠，标"确认里的信息不再标丢（补丁）"；线旁一个橙色的小钟表，标"丢了的包等重发定时器到点，约 224 毫秒（用没改的内核的 rto 代替，没有单独量）"。
3. 用时：er3 35.482 / 36.299 秒，er0 36.660 / 36.239 秒（mod-summary.txt、mod2-summary.txt 的 er3_elapsed_s、er0_elapsed_s）。
4. 小字：`RetransSegs` 123（四组）；超时次数加超时之后重发的包数 = 123（78 加 45，79 加 44，75 加 48，76 加 47，由上面两个数相加得来，不是日志里直接有的一行）；`ss` 样本里最大的 rto 448 到 450 毫秒，最大的 cwnd 30 到 44（mod-summary.txt、mod2-summary.txt 的 ss_max_rto_ms、ss_max_cwnd，范围取四组的最小到最大）；`TCPSpuriousRTOs` er3 13 / 12，er0 7 / 8；`TCPSackFailures` er3 78 / 79，er0 74 / 76。
5. 一个样本小卡片（灰色）："传到第 6 秒的 ss 样本：rto:448 backoff:1，cwnd:1，sacked:49，lost:3"（mod-er3-ss.log，`== t=6s` 那一段）。

两栏之间的对比带，三行小字：用时约 26 到 27 秒对约 36 秒，多约三分之一；`TCPFastRetrans` 123 对 0，`TCPTimeouts` 0 对 75 到 79；`TCPSackRecovery` 109 到 112 对 0。

最下面的统计带，一块紫色小卡片：超时前的试探。字：改过的内核上另挂一遍探针（只开前 60 秒），`tcp_schedule_loss_probe` 被调用 2749 次，其中返回"挂上了"的 1383 次（mod-tlp-probe.txt 的 @sched、@ret[1]）；没有 `tcp_send_loss_probe` 的计数行，按 0 次算；`TCPLossProbes` 四组都是 0。卡片下面写"试探定时器挂上了，一次也没到点"。

右下角小字：只有 netem 的随机丢包一种丢法；发包的是正常程序和正常连接，没有自己造包、改包；这套数是 1% 丢包、来回约 20 毫秒、传 20 MiB 下的结果。

配色同图 A：被改的内核那一栏里，被拦住的确认信息和红色横杠用红色；重发定时器用橙色；数据线用蓝色；试探卡片用紫色；传完的终点用绿色。
