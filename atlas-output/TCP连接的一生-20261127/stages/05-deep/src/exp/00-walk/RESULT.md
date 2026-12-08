# 00 walk：echo 实验的函数跟踪

## 跑了什么

- 内核 `7.0.0-lab00`（没改的），arm64，4 核；`CONFIG_PREEMPT_DYNAMIC=y`、`CONFIG_PREEMPT_LAZY=y`、`CONFIG_HZ=1000`、不是 RT（`base-env.log`）。slab：`TCP` 2368 字节、`request_sock_TCP` 328、`tw_sock_TCP` 280（和正文一致）。
- 拓扑同第一篇：client 10.0.1.2、router 10.0.1.1 / 10.0.2.1、server 10.0.2.2，三个命名空间，veth 相连，没加延迟没加丢包。服务端端口 9000，listen(16)。
- 程序：`echo_server.c`、`echo_client.c` 原样从 `../03-how/src/` 复制，一行没改。核对过系统调用次序：服务端 socket、bind、listen(16)、accept、read、write、（read 到 0）close；客户端 socket、connect、write(6)、read、close（stdin 读到 EOF 才 close）。与正文一致。客户端的输入是 `printf 'hello\n' |` 管道。
- 次序：先开 tcpdump（client 的 eth0，`tcp port 9000`），再开 bpftrace（等它打出 READY），再起服务端，等 1 秒，再跑客户端，等 2 秒，停。整套重复 3 遍，每遍都重新搭网络。三遍各抓到 10 个包，标志和数据长度与 §3.1 的表一致（`base-tcpdump*.log`，`base-summary.txt: tcpdump_packets*`）。
- 探针：`funcs.txt` 里 71 个正文调用链里的函数 + 18 个补充函数（回答问题和给步骤分段用）。优先 fentry，返回值用 fexit；每个函数先单独试挂一次（`attach1.sh`，结果在 `base-attach.log`）。
  - 正文的 71 个函数：挂上 60 个（其中 `__inet_lookup_listener` 只能用 kprobe，fentry 没有登记，用的是同一个函数的 kprobe），挂不上 11 个；挂上的 60 个在三遍里都被调到。
  - 挂不上的 11 个（`fentry` 和 `kprobe` 都没有这个符号，在 `/proc/kallsyms` 里也没有，说明被内联进调用者，没有独立函数体）：`inet_csk_wait_for_connect`、`inet_wait_for_connect`、`tcp_transmit_skb`、`tcp_rcv_synsent_state_process`、`sock_graft`、`tcp_cwnd_test`、`tcp_nagle_test`、`tcp_eat_recv_skb`、`tcp_clean_rtx_queue`、`tcp_close_state`、`sock_orphan`。没有拿别的函数冒充。其中 `tcp_transmit_skb` 是 `__tcp_transmit_skb` 的内联外壳，我另外挂了真函数 `__tcp_transmit_skb`，在步骤表里只作为补充，不算正文那一项。
- 网络命名空间过滤：每个探针只记属于 client、router、server 三个命名空间的命中（按连接记录或 skb 的网络命名空间号，或当前任务的命名空间号）；`net_rx_action`、`process_backlog` 没有对象可查，不过滤，所以里面混有别的软中断（ksoftirqd、guest agent）。
- 是否在软中断里，用了两种办法，互相核对：（1）`net_rx_action` 的 fentry/fexit 按 CPU 置标记（日志里 `sf`）；（2）读当前任务的 `thread_info.preempt.count`，0x100 位是 in_serving_softirq（日志里 `pc`）。echo 程序的 180 个软中断里的事件，两种办法没有一处不一致（`base-summary.txt: softirq_flag_vs_preempt_count_mismatch_in_echo_events=0`）。下面"软中断里"都指两者都为真。
- 日志里的相对时间以 bpftrace 启动为 0；`base-steps.txt` 里以服务端第一次 `socket()` 为 0。bpftrace 用 ringbuf 输出，原始日志的行序是各 CPU 事件的提交先后；脚本按时间戳稳定排序后再分步。
- 整套（含装配、探针试挂、三遍）约 3 分半钟，一次跑完。在 tcp-lab2 上。调试期间整套跑过几遍，最终日志是最后一遍。

脚本：`run.sh`（流程）、`funcs.txt`（探针清单）、`gen_bt.py`（生成 bpftrace 脚本）、`attach1.sh`（试挂）、`make_steps.py`（从原始跟踪生成 `base-steps.txt` 和汇总）。分步的规则写在 `base-steps.txt` 开头和 `make_steps.py` 里：收包按 `tcp_v4_rcv` 进入的顺序编号 1~10；程序上下文里的事件按两个程序各自的系统调用序列分段。

## 16 步对照表

"谁在动"一栏写 comm 加是否在软中断里。"软中断里"的意思是 preempt_count 的 in_serving_softirq 位为 1。所有包都是在某个程序的系统调用快结束时，在同一个 CPU 上当场收的，所以软中断里的 comm 是被借了时间的那个程序。

| 步 | 正文说谁在动 | 跟踪到谁在动（comm，是否软中断） | 正文列的函数里跟踪到的 | 没跟踪到的，和原因 | 次序和正文一致吗 |
|---|---|---|---|---|---|
| 1 | 服务端的程序 | echo_server，不在软中断里 | 5/5：`__sys_socket`、`__sock_create`、`inet_create`、`sk_alloc`、`sock_init_data` | 无 | 是 |
| 2 | 服务端的程序 | echo_server，不在软中断里 | 6/6 | 无 | 是 |
| 3 | 服务端的程序 | echo_server，不在软中断里 | 4/5：`__sys_accept4`、`do_accept`、`inet_accept`、`inet_csk_accept` | `inet_csk_wait_for_connect`：被内联，挂不上 | 是 |
| 4 | 客户端的程序 | echo_client，不在软中断里 | 4/6：`__inet_stream_connect`、`tcp_v4_connect`、`inet_hash_connect`、`tcp_connect` | `tcp_transmit_skb`（`__tcp_transmit_skb` 补充挂上了，在 `tcp_connect` 之后命中）、`inet_wait_for_connect`：被内联 | 是 |
| 5 | 服务端一侧的软中断 | **echo_client**，软中断里（借的是客户端 connect 系统调用的时间，同一个 CPU） | 8/8：含 `process_backlog`、`ip_local_deliver`、`__inet_lookup_listener`（kprobe）、`tcp_v4_send_synack` | 无 | 是 |
| 6 | 客户端一侧的软中断 | `tcp_v4_rcv`：echo_client，软中断里；但这个包被挂进待办队列，`tcp_v4_do_rcv`、`tcp_ack`、`tcp_finish_connect` 是 echo_client 在 connect 系统调用里、**不在软中断里**调到的 | 4/5 | `tcp_rcv_synsent_state_process`：被内联 | 是（但谁在动不一致，见下） |
| 7 | 服务端一侧的软中断 | echo_client，软中断里（还是客户端 connect 的时间） | 5/5 | 无 | 是 |
| 8 | 服务端的程序 | echo_server，不在软中断里 | 3/6：`__inet_accept`、`tcp_recvmsg_locked`、`sk_wait_data`；`inet_accept`、`inet_csk_accept` 的入口在步骤 3，本步是它们的返回 | `sock_graft`：被内联 | 是 |
| 9 | 客户端的程序 | echo_client，不在软中断里 | 5/5 | 无 | 是 |
| 10 | 客户端的程序 | echo_client，不在软中断里（`veth_xmit` 命中时 preempt_count 是 0x200，下半部关着但不在 serving softirq） | 4/8：`__tcp_push_pending_frames`、`tcp_write_xmit`、`ip_queue_xmit`、`veth_xmit`；`tcp_push` 沿用步骤 9 的那次命中 | `tcp_cwnd_test`、`tcp_nagle_test`、`tcp_transmit_skb`：被内联 | 是 |
| 11 | 服务端一侧的软中断 | echo_client，软中断里（客户端 write 系统调用的尾巴） | 5/5 | 无 | 是 |
| 12 | 服务端的程序 | echo_server，不在软中断里 | 2/3：`tcp_recvmsg_locked`、`tcp_sendmsg_locked` | `tcp_eat_recv_skb`：被内联 | 命中次序是 sendmsg 在前、recvmsg 在后，与正文自上而下的次序相反；原因：回声前读的那一次 `tcp_recvmsg_locked` 在步骤 8 就进入了（睡在 `sk_wait_data` 里），本步里只是它返回；本步命中的 `tcp_recvmsg_locked` 是回声之后"再调 read 睡下"的第二次。按调用的先后正文是对的，只是"入口"落在步骤 8 |
| 13 | 客户端一侧的软中断，再加客户端的程序 | 包 5：echo_client 软中断里收，挂进待办队列，echo_client 在 write 系统调用里、不在软中断里处理（`tcp_rcv_established`、`tcp_ack`）；包 6：echo_server 软中断里当场处理；包 7（服务端收）：echo_server 软中断里收，挂进待办队列，echo_server 在 write 系统调用里处理 | 2/3：`tcp_rcv_established`、`tcp_ack` | `tcp_clean_rtx_queue`：被内联进 `tcp_ack` | 是 |
| 14 | 客户端的程序，服务端一侧的软中断，服务端的程序 | 客户端 close：echo_client，不在软中断里；包 8 在服务端一侧：echo_client，软中断里当场处理 | 7/9 | `tcp_close_state`、`sock_orphan`：被内联 | 是 |
| 15 | 服务端的程序，客户端一侧的软中断 | 包 9 在客户端一侧：echo_server，软中断里当场处理（服务端 close 系统调用的尾巴） | 6/7 | `tcp_close_state`：被内联 | 是 |
| 16 | 服务端一侧的软中断 | 包 10：echo_server，软中断里收，**挂进待办队列**；`tcp_rcv_state_process`、`tcp_done`、`inet_csk_destroy_sock`、`tcp_v4_destroy_sock` 是 echo_server 在 `tcp_close` 里（`release_sock`）、不在软中断里调到的 | 4/4 | 无 | 是（但谁在动不一致，见下） |

"次序一致"的判断：把正文列的函数按第一次命中的时间排，看是不是和正文自上而下的次序相同。16 步里 15 步一致，步骤 12 不一致（原因在表里）。三遍的分步结果、每步的命中函数及次序、每个包的处理方式，三遍完全相同（`base-summary.txt: run2_steps_same_as_run1=yes`、`run3_steps_same_as_run1=yes`）。会变的只有包落在哪个 CPU 上（三遍不同），不影响结论。

10 个包的情况（来自 `base-steps.txt` 开头的表，第 1 遍；三遍里 comm、软中断、当场/延后完全一致）：

| 包 | 标志 | 谁收（tcp_v4_rcv 进入时的 comm，是否软中断） | 当场处理还是挂进待办队列 | 实际处理（tcp_v4_do_rcv）的 comm，是否软中断 |
|---|---|---|---|---|
| 1 | S | echo_client，软中断里（客户端 connect 的时间，步骤 4 里） | 当场 | 同一窗口，软中断里 |
| 2 | S. | echo_client，软中断里 | 挂进待办队列（`tcp_add_backlog` 命中） | echo_client，不在软中断里（connect 系统调用，`release_sock`） |
| 3 | . | echo_client，软中断里 | 当场（在 `tcp_check_req` 里处理，没有调 `tcp_v4_do_rcv`） | 同一窗口，软中断里 |
| 4 | P. 6B | echo_client，软中断里（客户端 write 系统调用的尾巴） | 当场 | 同一窗口，软中断里 |
| 5 | . | echo_client，软中断里 | 挂进待办队列 | echo_client，不在软中断里（write 系统调用，`release_sock`） |
| 6 | P. 6B | echo_server，软中断里（服务端 write 的时间） | 当场 | 同一窗口，软中断里 |
| 7 | . | echo_server，软中断里 | 挂进待办队列 | echo_server，不在软中断里（write 系统调用） |
| 8 | F. | echo_client，软中断里（客户端 close 的时间） | 当场 | 同一窗口，软中断里 |
| 9 | F. | echo_server，软中断里（服务端 close 的时间） | 当场 | 同一窗口，软中断里 |
| 10 | . | echo_server，软中断里 | 挂进待办队列 | echo_server，不在软中断里（`tcp_close` 里） |

没有一个包的软中断是 ksoftirqd 跑的；10 个包都是借着发包的那个程序的系统调用，在 `local_bh_enable` 时当场跑的（comm 是 echo_client 或 echo_server，不是 ksoftirqd）。10 个包里 6 个当场处理，4 个（2、5、7、10）挂进待办队列后由程序自己处理。

连接记录的区分（第 1 遍，`base-trace.log`）：监听那份 st=10（LISTEN）；客户端那份 st=7→2（SYN_SENT）→1；包 3 到的时候 `tcp_v4_rcv` 里查到的是握到一半的小记录 st=12（NEW_SYN_RECV，指针和监听记录不同）；`tcp_v4_syn_recv_sock` 返回的新记录 st=3（SYN_RECV）→1，这是服务端用于这条连接的那份；`inet_csk_complete_hashdance` 的第一个参数是监听记录，第二个参数 child 是这份新记录。

## 六个问题的答案

1. 步骤 5、10：走的是 `__netif_rx` → `enqueue_to_backlog` → `process_backlog` 这条普通的收包队列，不是 veth 自己的 NAPI。`veth_poll` 在三遍里命中 0 次；四个 veth 口（client eth0、router eth-c、eth-s、server eth0）的 `ethtool -k` 里 generic-receive-offload 都是 off，tcp-segmentation-offload / generic-segmentation-offload 是 on，rx-gro-list off（`base-env.log`）。`__netif_rx` 和 `enqueue_to_backlog` 各命中 24 次：20 次是这条连接的 10 个包各经过两个 veth 对端（client→router、router→server 等），另 4 次是 IPv6 邻居发现之类（lp=58，ICMPv6，comm swapper）；`process_backlog` 有 echo 程序 comm 的命中，见 `base-trace.log` 里 `process_backlog`。证据：`base-summary.txt: q1_*`；`base-trace.log` 里 `veth_xmit` → `__netif_rx` → `enqueue_to_backlog` 三行连续出现，下一行是 `process_backlog` 所在的 `net_rx_action` 窗口。
2. 步骤 10：挂的是试探定时器（尾部丢失探测，ICSK_TIME_LOSS_PROBE，值 5），不是重发定时器。证据：客户端 write 发包 4 时，`tcp_write_xmit<`（fexit）读到 `icsk_pending=5`，三遍都是 5（`base-trace*.log` 里 `echo_client tcp_write_xmit<` 且 st=1 的那一行；`base-summary.txt: q2_icsk_pending_at_tcp_write_xmit_exit=5(LOSS_PROBE...)`）。`tcp_schedule_loss_probe` 那个独立函数在步骤 10 里没被调到（它被内联进 `tcp_write_xmit` 了），所以不能靠它的返回值，用的是 `icsk_pending`。要注意的点：`tcp_write_xmit` 返回的时候，包 5（服务端的确认）已经到了客户端、挂在待办队列里还没处理，所以这个 5 是"发完包 4 以后、确认处理以前"的状态，而且发包 4、服务端收、回包 5 全在这一次 `tcp_write_xmit` 的执行时间内。没有另做 `ss -tino`。
3. 步骤 10、11：服务端收包 4 的那次软中断，comm 是 echo_client，在客户端 write 系统调用的尾巴上、重新打开下半部时当场跑，不是 ksoftirqd。10 个包各是什么情况，见上面的表。三遍一致。
4. 步骤 11：服务端收包 4，`tcp_rcv_established` 走的是慢路：调了 `tcp_data_queue`，它里面再调 `tcp_queue_rcv`（`tcp_rcv_established` 没有直接调 `tcp_queue_rcv`）。客户端收包 6 也是慢路，同样先 `tcp_data_queue` 再 `tcp_queue_rcv`。连纯确认的包（包 5）也调了 `tcp_data_queue`。为什么走慢路，没查清。证据：`base-steps.txt` 步骤 11、13；`base-summary.txt: q4_pkt4_path=slow(...)`、`q4_pkt6_path=slow(...)`。
5. 步骤 11：包 5 是当场发的。`tcp_send_ack` 在包 4 的同一次 `tcp_rcv_established` 里被调到（`q5_ack_sent_inside_same_tcp_rcv_established=yes`），后面紧跟 `__tcp_transmit_skb`、`ip_queue_xmit`、`veth_xmit`；`__tcp_send_ack` 没被调到（0 次，`tcp_send_ack` 这条路上不经过它）；`tcp_send_delayed_ack` 没被调到（0 次）。
6. 步骤 14：是。服务端收包 8（FIN）时，同一次收包里调了 `tcp_send_delayed_ack`（1 次），没调 `tcp_send_ack` / `__tcp_send_ack`；服务端后来 `tcp_close` → `tcp_send_fin` 发出的包 9（F.）里带着确认；tcpdump 里一共 10 个包，包 8 之后没有服务端单独发的纯确认（`base-tcpdump.log`）。证据：`base-summary.txt: q6_*`。没有去读定时器本身（没读 `icsk_pending`），"确认带在自己的 FIN 里"是从 tcpdump 的 10 个包和 `tcp_send_ack` 没被调到推出来的。

## 正文要改的地方

逐条，位置是 `parts/a4-walk.md` 的 §3。

1. §3 开头那一段（"16 步里，8 步只有程序在系统调用里动，5 步只有软中断在收包，3 步……两种都有"）：按跟踪结果，收包的"谁在动"要分成两件事：收包入口 `tcp_v4_rcv` 都在软中断里，但包 2、5、7、10 因为程序正占着这份连接记录（在 connect、write、write、close 的系统调用里），被挂进待办队列，真正处理（`tcp_v4_do_rcv` 起）是程序在系统调用里、不在软中断里做的。所以只有软中断在动的步骤是 5、7、11（再加 14 的收包、15 的收包）；步骤 6、13（包 5 和包 7）、16 是"软中断收下、程序处理"。这句话的数字要重写。
2. §3.1 "这条线上谁在动只有两种" 后面补一句：两端在同一台机器上，一个包从发出到被对端收到，是在发包程序的系统调用里、同一个 CPU 上当场跑完的；软中断里的 comm 是发包的那个程序，不是 ksoftirqd；10 个包没有一个是 ksoftirqd 收的。
3. 步骤 5、7、11 的标题 "服务端一侧的软中断" 和步骤 6、15 的"客户端一侧的软中断"：可以保留，但每步第一句要写明借的是谁的时间：步骤 5、7 借的是客户端 connect 的时间，步骤 11 借的是客户端 write 的时间，步骤 6 借的是客户端 connect 的时间，步骤 15 借的是服务端 close 的时间。
4. 步骤 5 第一段 "走普通的收包队列（这一处是读源码得出的，还没有在运行里量）"：已经量了，去掉括号；改成"走普通的收包队列：`veth_xmit` → `__netif_rx` → `enqueue_to_backlog` → `process_backlog`，`veth_poll` 一次没被调到；这对 veth 的 GRO 是关的"。步骤 10 第一段同样的括号。
5. 步骤 6 "tcp_v4_rcv 第一次判断程序有没有占着这份记录，没占，当场处理"（走到的零件 §9 那一条和第 247~251 行附近的说明）：不对。包 2 到的时候客户端程序正在 connect 系统调用里、占着这份记录（SYN-ACK 在 connect 还没睡下时就到了），`tcp_v4_rcv` 调了 `tcp_add_backlog`，`tcp_v4_do_rcv`、`tcp_ack`、`tcp_finish_connect` 是客户端程序在 connect 里 `release_sock` 时调的，不在软中断里。应该写成"占着，挂进待办队列，程序放锁时处理"。
6. §3.2 之后的 `§9` 相关说法：步骤 9 的"期间到的包进待办队列"、步骤 10 的"write 结束时放锁，补做待办队列，这条线上它是空的"、步骤 12 的"这条线上它是空的"、§3.6 表里 §9 一行的"没有：收包的时候程序都没占着，没有包进待办队列"：不对。包 2、5、7、10 四个包进过待办队列（`tcp_add_backlog` 命中，`base-summary.txt: tcp_add_backlog_pkts=2,5,7,10`）。步骤 10 写成：write 的发包过程里包 5 已经到了，进待办队列，write 放锁时处理；步骤 12 同理，包 7。§3.6 的 §9 行"这条线上有没有触发它的判断"改成"有：包 2、5、7、10"。
7. 步骤 10 "实际挂着的是哪一种，这次没有量"：已经量了：试探定时器（icsk_pending=5，ICSK_TIME_LOSS_PROBE）。写成"发完包 4，连接记录上挂的是试探定时器，不是重发定时器；`tcp_schedule_loss_probe` 被内联进 `tcp_write_xmit`"。§3.6 表里 §11 行、§14 行相应补一句。另外 `tcp_cwnd_test`、`tcp_nagle_test`、`tcp_transmit_skb` 被内联，调用链里这三行是按源码画的，不是函数调用；真正有函数体可见的是 `__tcp_transmit_skb`。
8. 步骤 11 "tcp_rcv_established 里有快慢两条路，第三篇在这一步量到的是慢路，为什么走慢路没有量（这两处是读源码得出的，还没有在运行里量）"：改成"跟踪到的是慢路：`tcp_rcv_established` 调 `tcp_data_queue`，再调 `tcp_queue_rcv`；包 6 也是慢路；为什么走慢路没查清"。调用链那一块也要改：`tcp_rcv_established` 下面是 `tcp_data_queue`，`tcp_queue_rcv` 在 `tcp_data_queue` 下面，不是直接挂在 `tcp_rcv_established` 下。"确认当场发"这句对：`tcp_send_ack` 在同一次 `tcp_rcv_established` 里被调到，`tcp_send_delayed_ack` 没被调到。
9. 步骤 14 "服务端这时不单独回确认，只挂延迟确认定时器……（这一处是读源码得出的，还没有在运行里量）"：已经量到：服务端收包 8 时调了 `tcp_send_delayed_ack`，没调 `tcp_send_ack`；tcpdump 里一共 10 个包。去掉括号。步骤 14 调用链里服务端一侧写的 `tcp_data_queue` → `tcp_fin`，实际是 `tcp_v4_do_rcv` → `tcp_rcv_established` → `tcp_ack`、`tcp_data_queue` → `tcp_queue_rcv`、`tcp_fin`（这时服务端还是 ESTABLISHED，走 `tcp_rcv_established`，不是 `tcp_rcv_state_process`）。
10. 步骤 16 "服务端一侧的软中断收到包 10 ……服务端的程序已回到 accept，和这份记录没有关系"：不对。包 10 是在服务端程序的 `tcp_close` 系统调用里被处理的：包 9 发出后客户端当场回包 10，服务端的 `tcp_v4_rcv` 发现程序占着这份记录，挂进待办队列，`tcp_close` 放锁时处理（`tcp_rcv_state_process`、`tcp_done`、`inet_csk_destroy_sock`、`tcp_v4_destroy_sock` 都在 echo_server、不在软中断里），然后 `tcp_close` 才返回，程序才回到 accept。标题和 §3 开头的数字要一起改。
11. 步骤 8、12 的 read：服务端 accept 返回后调的第一次 read 在三遍里都睡在 `sk_wait_data` 里（入口在步骤 8），回声前被包 4 叫醒后直接返回 6（没有第二次进入 `tcp_recvmsg_locked`）；所以步骤 12 里的 `tcp_recvmsg_locked` 入口其实是返回前那次调用，真正新进入的是回声之后第二次 read。步骤 12 的调用链第一行写 `tcp_recvmsg_locked` 没错，但要写明"这次调用从步骤 8 起就在里面，这里是被叫醒后继续"。（调试时有一遍第一次 read 没睡就直接返回，说明这一点有竞争；那一遍的日志没留，不能写进稿。）
12. 步骤 3、8：`inet_csk_wait_for_connect` 被内联进 `inet_csk_accept`，`sock_graft` 被内联，没有独立函数体，调用链里这两行不是真正的调用（`inet_csk_wait_for_connect` 那一行加注"内联"）。同样的还有 `tcp_rcv_synsent_state_process`（步骤 6）、`tcp_eat_recv_skb`（步骤 12）、`tcp_clean_rtx_queue`（步骤 13）、`tcp_close_state`、`sock_orphan`（步骤 14）、`inet_wait_for_connect`（步骤 4）。这些行号和名字来自源码是对的，但在这个内核上跟踪不到。
13. 步骤 5 的 "`__inet_lookup_listener`"：它没有 BTF 登记，只能用 kprobe 跟踪，命中了，位置正确。

## 跑的时候发现的事

- 一开始探针语法：bpftrace 0.25 里 fentry 的参数要用 `args.名字`，不能用 `arg0`；`bpftrace -l` 要写 `fentry:vmlinux:函数名`（veth 的函数是 `fentry:veth:函数名`，veth 是模块）。
- 第一版 `gen_bt.py` 有三处过滤漏掉了正文要的函数，已修：`const struct sock *` 没当成连接记录（漏了 `tcp_v4_send_synack`）；`inet_create` 里 `sock->sk` 还是空的，被命名空间过滤掉了；`process_backlog` 没有 net_device 可查，不该过滤。以上都是我自己的脚本毛病，不是内核行为；最终日志出自修好后的同一版脚本。
- `tcp_v4_rcv` 的 fexit 在包被挂进待办队列时读不到有效的 skb（包已被转手），命名空间过滤会把这一行丢掉。所以分步脚本不靠 `tcp_v4_rcv<` 判断收包窗口结束，改用"下一个 `ip_local_deliver` / `net_rx_action<` / 这个 CPU 上出现程序上下文的事件"。这是脚本的处理，不是内核行为。
- 想在 `__tcp_transmit_skb` 里读 `tcp_skb_cb` 的 `seq`/`end_seq`，读出来是错的（flags 对，seq 不对），已去掉，只留 flags 和 len；包的编号靠 tcpdump 和 `tcp_v4_rcv` 里读出的 TCP 头。
- 三遍里包落在哪个 CPU 上每遍不同（client 的 comm 在 cpu1/0/3，server 的在 cpu0/2/1），但哪个包由谁收、当场还是延后，三遍完全一样。
- `veth_poll` 一次都没命中；说明这对 veth 没启用 NAPI（GRO 关，没有 XDP）。
- 没有机器卡死过。

## 写稿要注意的

- 每遍都一样、可以直接写的：10 个包的标志和长度；哪些包当场处理、哪些挂进待办队列（2、5、7、10）；每个包的软中断 comm（echo_client 或 echo_server，不是 ksoftirqd）；包 4、包 6 走慢路；`tcp_send_ack` 在同一次 `tcp_rcv_established` 里；包 8 调 `tcp_send_delayed_ack`；`icsk_pending=5`；`veth_poll` 0 次；GRO 关；被内联的 11 个函数。
- 每遍不同、不能写死的：包落在哪个 CPU；时间（相对时间是微秒量级，只能说量级；10 个包从 SYN 到最后一个确认总共约 0.7~0.9 毫秒（三遍 862、696、708 微秒，tcpdump 里第一个到最后一个包的时间戳差））；pointer 值。
- 日志撑不住、不能写的：为什么走慢路（没查清）；`tcp_write_xmit` 返回之后试探定时器什么时候被撤掉（只读了 `tcp_write_xmit` 返回时刻的值）；延迟确认定时器本身有没有真的挂上（只看到 `tcp_send_delayed_ack` 被调用，没读 `icsk_pending`）；"调试时有一遍 read 没睡"（日志没留）。
- 一个容易写错的点：这条线上的"软中断"和"待办队列"同时出现。写步骤 6、13、16 的时候要区分"收包入口在软中断里"和"这个包是谁处理的"。
- 日志都由脚本生成，没有手改；`base-steps.txt`、`base-summary.txt` 由 `make_steps.py` 从 `base-trace*.log`、`base-attach.log`、`base-tcpdump*.log` 生成。
