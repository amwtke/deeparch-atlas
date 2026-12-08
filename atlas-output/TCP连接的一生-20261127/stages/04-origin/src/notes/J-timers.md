# 零件 J：连接身上的定时器 的来历（调研记录）

范围：一条 TCP 连接身上的定时器。分四条线：(a) BSD 的做法和 Linux 最早的做法；(b) Linux 内核里"一条连接有几个定时器对象"怎么变到现在的样子；(c) 各个默认值(7200 秒、75 秒、9 次、60 秒、握手重发次数、40 毫秒和 200 毫秒)最早是哪一版、什么注释；(d) 内核自己的定时器机制变过两次，对 TCP 的影响。

先说结论：
1. BSD 的"两个全机周期定时器"线索基本对：200 毫秒那个只处理延迟确认，500 毫秒那个每次把所有连接的 4 个计数器各减 1。但要补一句：BSD 每条连接只有 4 个"计数器"，不是 4 个内核定时器。
2. Linux 一开始(0.98，1992)是每个 socket 一个定时器，靠 `sk->timeout` 记"为什么设的"，和后来的"一个定时器分时当几种用"是同一个想法。1.x 到 2.0 逐渐变成每个 socket 好几个。2.1.8 到 2.3.41pre1 之间，Linux 自己也有过一批"全机慢定时器"(保活每 75 秒扫一遍所有 socket，握手重发和 TIME_WAIT 清理也各有全机扫描)。2.3.41pre2 到 2.4.0-test7pre1 之间才收成现在的样子：重发和零窗口询问合用一个。
3. 到 v7.0，一条连接身上不是"六个定时器"，而是 7 种定时器对象：其中"重发定时器"这一个对象分时当 4 种用途(重发、零窗口询问、尾部丢包探测、乱序等待)。详见第 5 节的表。

## 1 时间表

日期里，Linux 2002 年以前的版本日期用 kernel.org 目录页上压缩包的日期，或提交标题里自带的日期；没有压缩包的预发布版(pre)只能写"早于某个正式版"。2005 年以后用 `linux-git` 提交的作者日期，版本用 `git describe --contains`。

| 时间 | 内核版本 | 谁 | 改了什么 | 凭据 |
|---|---|---|---|---|
| 1983-07 | 4.2BSD | BSD | `tcp_timer.c` 里一个每秒 5 次的"快"函数只管延迟确认，一个每秒 2 次的"慢"函数把所有连接的 4 个计数器各减 1 | J-01 第 32、53 行；J-61 第 48、49 行；J-62 第 107、119 行 |
| 1988-06-29 | 4.3BSD Tahoe | BSD | 保活有了 `KEEP_IDLE` 2 小时、`KEEPINTVL` 75 秒、`KEEPCNT` 8 | J-10 第 21、83 至 86 行 |
| 1989-10 | RFC 1122 | Braden 编 | 要求保活默认不少于两小时；延迟确认不得超过 0.5 秒；SYN 的重发至少 3 分钟 | J-12 第 5659、5932、5952 行 |
| 1992-09-29 | Linux 0.98 | Ross Biro(文件头署名) | `net/tcp/` 第一次出现，一个 socket 一个定时器，靠 `sk->timeout` 区分原因；`TCP_TIMEOUT_LEN 720000`(注释"about 2 hrs")；`TCP_TIMEWAIT_LEN 6000`(注释"about 60 seconds") | J-28 第 20、21 行；J-29 |
| 1993-06-07 | Linux 0.99.10 | 无署名 | 目录改名 `net/inet/`；`TCP_SYN_RETRIES` 从 30 改成 5；`TCP_TIMEWAIT_LEN` 写成 1000 | J-30 第 10、18 行 |
| 0.99.14u(无压缩包) | | 无署名 | `TCP_TIMEWAIT_LEN` 写成 `60*HZ`，`TCP_TIMEOUT_LEN` 写成 `5*60*HZ`；到 0.99.14y 才是 15 分钟(这一步只在本地仓库里看到，没另存) | J-31 第 9、10 行 |
| 1995-06-12 | Linux 1.3.0 | 无署名 | `TCP_FIN_TIMEOUT` 3 分钟(最早在 1.1.83)；`TCP_SYN_RETRIES` 10 | J-32 第 12、19 行 |
| 1996-06-09 | Linux 2.0 | 无署名 | 一个 socket 身上有 `keepalive_timer`、`retransmit_timer`、`delack_timer`，外加 `timer`(TIME_WAIT 和其他原因) | J-59 第 12 至 14、30 行 |
| 1996-11-09 | Linux 2.1.8 | 文件头署名一串人，具体谁没查到 | 重发、延迟确认、零窗口询问三个独立定时器；另有 `tcp_slow_timer`：保活每 75 秒扫描所有 socket；`TCP_KEEPALIVE_TIME` 写成 `180*60*HZ` 却注释"two hours" | J-33 第 33 至 47、338 至 344 行；J-34 第 28 至 30 行 |
| 2.1.99pre2(早于 2.1.99) | | 提交里能看到注释署名 DaveM | TIME_WAIT 改成小结构 `tcp_tw_bucket`，8 个槽的"死亡队列"，由全机慢定时器清理 | J-53 第 281、320 行；J-54 第 9、16 行 |
| 2.3.6pre1(早于 2.3.6) | | 无署名 | `TCP_KEEPALIVE_TIME` 改成 `120*60*HZ` | J-72 第 10 行 |
| 2.3.15pre3(早于 1999-08-25) | | 无署名 | 保活改成每个 socket 自己的定时器(`sk->timer`)；出现 `tcp_keepalive_time`、`tcp_keepalive_probes` 两个可调项；出现 `tcp_tw_recycle` | J-67 第 11、33、40 行；J-55 第 15 至 18 行 |
| 2.3.18pre1(早于 1999-09-10) | | 无署名 | 出现 `TCP_KEEPALIVE_INTVL (75*HZ)` 和 `tcp_keepalive_intvl` | J-66 第 11、23、91 行 |
| 2.3.41pre2(早于 2000-01-28) | | 文件头 Id 行署名 davem，提交本身无署名 | `tcp_slow_timer` 这套机制整个去掉：握手重发改成由监听 socket 自己的定时器处理(`tcp_synack_timer`)，TIME_WAIT 清理改用单独的全机定时器 `tcp_tw_timer`；`TCP_SYNACK_RETRIES 5`；`TCP_FIN_TIMEOUT` 改成等于 `TCP_TIMEWAIT_LEN`；`TCP_DELACK_MAX (HZ/2)`、`TCP_DELACK_MIN (2)` | J-35 第 66、70、277、580 行；J-36 第 12、15、28、33、34 行 |
| 2.3.43pre5(早于 2000-02-10) | | 无署名 | `TCP_DELACK_MAX` 从 `HZ/2` 改成 `HZ/5` | J-37 第 11 行 |
| 2.4.0 测试期(`linux-old` 提交 91e5f6a05，Makefile 写 test12，提交日期 2000-10-03 不可信) | | 无署名 | `TCP_DELACK_MIN` 和 `TCP_ATO_MIN` 从 2 改成 `HZ/25` | J-38 第 15、16 行 |
| 2000-08-09 | 2.4.0-test7pre1 | davem(文件头 Id 行) | 零窗口询问定时器去掉，并入重发定时器，用 `tp->pending` 记当前是哪种用途 | J-39 第 15、29、45 行；J-71 |
| 2002-09-28 | 2.5.41 | Ingo Molnar | 每 CPU 一套定时器向量("smptimers")并入 2.5 | J-49 第 68 至 74 行 |
| 2002-10-29 | 2.5.45 | Andrew Morton(转 Dipankar Sarma 的补丁) | 每 CPU 的 `tvec_bases` 改用 per_cpu 数据区 | J-50 第 16 行 |
| 2010-08-27 | 2.6.37 | Jerry Chu | `TCP_USER_TIMEOUT` | J-40 |
| 2011-06-08 | 3.1 | Jerry Chu | 初始重发时间从 3 秒降到 1 秒 | J-58 第 13 行 |
| 2012-08-31 | 3.7 | Alex Bergmann | `TCP_SYN_RETRIES` 5 改 6 | J-57 第 28 行 |
| 2013-03-11 | 3.10 | Nandita Dukkipati | 尾部丢包探测(TLP) | J-43 |
| 2015-03-19 | 4.1 | Eric Dumazet | 握手重发的"全监听 socket 一个定时器"改成每个半连接一个定时器 | J-64 |
| 2015-04-12 | 4.1 | Eric Dumazet | TIME_WAIT 不再有全机定时器，每个 TIME_WAIT 小结构自带定时器 | J-42 |
| 2016-07-04 | 4.8 | Thomas Gleixner | 内核定时器轮改成不级联 | J-48 |
| 2017-01-12 | 4.11 | Yuchung Cheng | RACK 的乱序等待定时器，借用重发定时器 | J-44 |
| 2017-03-15 | 4.12 | Soheil Hassas Yeganeh | 删掉 `tcp_tw_recycle` | J-41 |
| 2017-05-16 | 4.13 | Eric Dumazet | TCP 自己的发送节奏(pacing)，用高精度定时器 | J-45 |
| 2018-05-10、05-17 | 4.18 | Eric Dumazet | 发送节奏定时器换成软中断版高精度定时器；SACK 压缩(确认压缩)定时器 | J-46、J-47 |
| 2023-05-09 | 6.5 | David Morley | 主动端 SYN 的前 N 次重发改成间隔不变(线性)，N 默认 4 | J-73 第 13、19、20 行 |
| 2025-02-07 | 6.15 | Eric Dumazet | 重发时间上限变成可调(`TCP_RTO_MAX_MS`) | J-70 |
| 2025-11-06 | 6.19 | Eric Dumazet | 确认压缩的延迟占 RTT 的比例变成可调，默认 33% | J-69 |

## 2 五个问题

### 2.1 原来是什么样

结论：BSD 的做法是每条连接 4 个计数器，由两个全机周期函数驱动：快的每 200 毫秒一次只处理延迟确认，慢的每 500 毫秒一次把所有连接的计数器各减 1。Linux 0.98 一开始就不一样：每个 socket 一个定时器，一个字段记原因。这个设计在 2.1.8 前后被拆成多个，之后又在 2.4 收回。

事实一：BSD 的快、慢两个函数和它们的频率。

> timeout(pfslowtimo, (caddr_t)0, hz/2);

意思是：内核每过 `hz/2` 个时钟节拍(半秒)调一次 `pfslowtimo`，它再去调各协议的慢函数。

来源：4.2BSD，`uipc_domain.c`。一类。存档 `J-62-bsd42-uipc-domain-c.txt` 第 107 行。

> timeout(pffasttimo, (caddr_t)0, hz/5);

意思是：内核每过 `hz/5` 个节拍(0.2 秒)调一次 `pffasttimo`。

来源：4.2BSD，`uipc_domain.c`。一类。存档 `J-62-bsd42-uipc-domain-c.txt` 第 119 行。

事实二：快函数只管延迟确认，慢函数每次把所有连接的 4 个计数器减 1。(所以线索 J1 是对的。)

> * Fast timeout routine for processing delayed acks

意思是：快函数是用来处理延迟确认的。

来源：4.2BSD，`tcp_timer.c`，1983-07-29。一类。存档 `J-01-bsd42-tcp-timer-c.txt` 第 32 行。

> (tp->t_flags & TF_DELACK)) {

意思是：快函数遍历所有 TCP 连接，只看有没有"延迟确认"标志；有就把它改成"立刻确认"并调 `tcp_output` 发出去。

来源：4.2BSD，`tcp_timer.c`。一类。存档 `J-01-bsd42-tcp-timer-c.txt` 第 44 行。

> * Tcp protocol timeout routine called every 500 ms.
> * Updates the timers in all active tcb's and
> * causes finite state machine actions if timers expire.

意思是：慢函数每 500 毫秒调一次，更新所有活动连接的计数器，计数器到零就触发状态机动作。

来源：4.2BSD，`tcp_timer.c`。一类。存档 `J-01-bsd42-tcp-timer-c.txt` 第 53 至 55 行。

> if (tp->t_timer[i] && --tp->t_timer[i] == 0) {

意思是：对每条连接的每个计数器，非零就减 1，减到 0 就处理。

来源：4.2BSD，`tcp_timer.c`。一类。存档 `J-01-bsd42-tcp-timer-c.txt` 第 78 行。

事实三：BSD 每条连接 4 个计数器，对应重发、持续询问(窗口为 0)、保活、2MSL。

> #define TCPT_NTIMERS 4

意思是：每条连接有 4 个计数器。

来源：4.2BSD，`tcp_timer.h`。一类。存档 `J-02-bsd42-tcp-timer-h.txt` 第 11 行。

> #define TCPT_2MSL 3 /* 2*msl quiet time timer */

意思是：第 4 个计数器是"2 倍报文最大寿命的安静期"，也就是后来所说的 TIME_WAIT 的等待。

来源：4.2BSD，`tcp_timer.h`。一类。存档 `J-02-bsd42-tcp-timer-h.txt` 第 16 行。

事实四：Linux 0.98 一个 socket 一个定时器，用 `sk->timeout` 记原因；有保活时到点后再设一次，长度 `TCP_TIMEOUT_LEN`。

> if (sk->keepopen)

意思是：处理完某个 socket 的到点事件时，如果这个 socket 开了保活……

来源：Linux 0.98(提交标题 "[PATCH] Linux-0.98 (September 29, 1992)")，`net/tcp/timer.c`，作者按文件头为 Ross Biro。一类。存档 `J-29-v098-timer-c.txt` 第 48 行。

> sk->time_wait.len = TCP_TIMEOUT_LEN;

意思是：……就把这个 socket 的定时器再设成 `TCP_TIMEOUT_LEN`，原因记成 `TIME_KEEPOPEN`。

来源：同上。一类。存档 `J-29-v098-timer-c.txt` 第 50 行。

> #define TCP_TIMEOUT_LEN 720000 /* should be about 2 hrs. */

意思是：`TCP_TIMEOUT_LEN` 是 720000，注释写"大约两小时"(单位是百分之一秒，所以是 7200 秒)。

来源：Linux 0.98，`net/tcp/tcp.h`。一类。存档 `J-28-v098-tcp-h-timeouts.txt` 第 20 行。

事实五：2.0 的 socket 身上已经有多个定时器。

> struct timer_list timer; /* This is the TIME_WAIT/receive timer

意思是：另一个 `timer` 用来做 TIME_WAIT 和接收超时(原因仍记在 `timeout` 字段里)。

来源：同上。一类。存档 `J-59-v20-sock-h-timers.txt` 第 30 行。

事实六：2.1.8 把重发、延迟确认、零窗口询问各用一个定时器，同时有一批"全机慢定时器"。代码里自己留了两条"也许应该改"的注释，见 2.4。

> *	Check all sockets for keepalive timer
> *	Called every 75 seconds

意思是：保活检查的做法是每 75 秒把所有 socket 检查一遍。

来源：同上。一类。存档 `J-33-v218-tcp-timer-c.txt` 第 338、339 行。

这一点修正了凭记忆的说法：Linux 自己在 2.1.8 到 2.3.41pre1 之间也有过类似 BSD 的"全机周期扫描"，用在保活、握手重发和 TIME_WAIT 清理上。

### 2.2 出了什么事

结论：几次改动，当事人写下的原因都很具体：
- 全机扫描在 socket 很多时，一次扫描占锁很久(握手重发、TIME_WAIT 清理)。
- 每个 TIME_WAIT 占一个完整 socket 太费内存(2.1.99pre2)，后来内存便宜了，反过来改成每个自带定时器(4.1)。
- 网络变了：初始重发时间 3 秒太长，改 1 秒后握手重发的总时长缩短，又不得不把次数加 1。
- 内核自己的定时器：绝大多数"超时"定时器到点前就会被取消，所以内核换了更省的轮子。

事实一：握手重发的全机定时器的问题。

> One of the major issue for TCP is the SYNACK rtx handling, done by inet_csk_reqsk_queue_prune(), fired by the keepalive timer of a TCP_LISTEN socket.

意思是：TCP 的一个主要问题是握手回复(SYN-ACK)的重发：它由 `inet_csk_reqsk_queue_prune()` 做，由监听 socket 的保活定时器触发。

来源：Eric Dumazet，`inet: get rid of central tcp/dccp listener timer`，2015-03-19，https://github.com/torvalds/linux/commit/fa76ce7328b289b6edd476e24eb52fd634261720 。一类。存档 `J-64-commit-no-central-synack-timer.txt` 第 13 至 15 行。

> meaning that other cpus needing this lock have to spin for hundred of ms.

意思是：这个函数跑很久而且一直占着监听 socket 的锁，别的 CPU 要用这把锁就得空转几百毫秒。

来源：同上。一类。存档 `J-64-commit-no-central-synack-timer.txt` 第 18 行。

事实二：TIME_WAIT 的全机定时器的问题。

> This does not scale, code is ugly and source of huge latencies

意思是：这个做法不能扩展，代码难看，而且是很大延迟的来源。

来源：Eric Dumazet，`tcp/dccp: get rid of central timewait timer`，2015-04-12，https://github.com/torvalds/linux/commit/789f558cfb3680aeb52de137418637f6b04b7d22 。一类。存档 `J-42-commit-tw-no-central-timer.txt` 第 16 行。

事实三：当初为什么把 TIME_WAIT 改成小结构(2.1.99pre2)，原话在代码注释里。

> /* This is a TIME_WAIT bucket.  It works around the memory consumption
>  * problems of sockets in such a state on heavily loaded servers, but

意思是：这是一个 TIME_WAIT 小桶，用来绕开繁忙服务器上这种状态的 socket 占内存太多的问题……

来源：Linux 2.1.99pre2 提交，`include/net/tcp.h`。一类。存档 `J-54-v2199pre2-tcp-h-twbucket.txt` 第 9、10 行。

事实四：初始重发时间降到 1 秒，让握手重发总时长缩短。

> This reduced the time till the last SYN retransmission packet gets sent from 93secs to 31secs.

意思是：初始重发时间从 3 秒改成 1 秒之后，最后一个 SYN 重发包发出的时间从 93 秒缩短到 31 秒。

来源：Alex Bergmann，`tcp: Increase timeout for SYN segments`，2012-08-31，https://github.com/torvalds/linux/commit/6c9ff979d1921e9fd05d89e1383121c2503759b9 。一类。存档 `J-57-commit-syn-retries-6.txt` 第 15、16 行。

事实五：内核定时器轮为什么对网络超时不精确也行(2016)。

> nature of timeouts is to catch the exception from normal operation (TCP ack timed out, disk does not respond, etc.).

意思是：超时的本质是捕捉正常运行里的例外情况(TCP 的确认超时、磁盘不响应等等)。

来源：Thomas Gleixner，`timers: Switch to a non-cascading wheel`，2016-07-04，https://github.com/torvalds/linux/commit/500462a9de657f86edaa102f8ab6bff7f7e43fc2 。一类。存档 `J-48-commit-timer-wheel-4-8.txt` 第 38、39 行。

> expiry. Most of them are timeouts for networking and other I/O tasks. The

意思是：绝大多数定时器轮里的定时器到点前就取消或重设了，它们大多是网络和其他 I/O 的超时。

来源：同上。一类。存档 `J-48-commit-timer-wheel-4-8.txt` 第 37 行。

对 TCP 的影响：提交说明里没有写具体对哪个 TCP 定时器有影响，只说网络超时(举的例子就是 TCP 的确认超时)的精度不是问题。没有找到把 4.8 的改动和某个具体 TCP 定时器的行为联系起来的测量。

### 2.3 谁、在哪一版、怎么改的

结论：一条连接上的定时器对象数量的变化是 1 → 4(0.98 到 2.0) → 4 个加几个全机扫描(2.1.8 到 2.3.41pre1) → 4 个(2.3.41pre2) → 3 个再加每个 TIME_WAIT 和每个半连接各一个(2.4.0-test7pre1、4.1) → 再加两个高精度定时器(4.13、4.18)。

第一次改动：2.3.15pre3 把保活从全机扫描改成每个 socket 一个定时器，并给出可调项。

> mod_timer(&sk->timer, jiffies+len);

意思是：保活用 socket 自己的 `sk->timer`，到点前 `len` 个节拍后触发。

来源：Linux 2.3.15pre3(早于 2.3.15 压缩包日期 1999-08-25)，`net/ipv4/tcp_timer.c`。一类。存档 `J-67-v2315pre3-keepalive-timer.txt` 第 33 行。

> int sysctl_tcp_keepalive_intvl = TCP_KEEPALIVE_INTVL;

意思是：2.3.18pre1 才加了 `tcp_keepalive_intvl`(探测间隔)，默认 `TCP_KEEPALIVE_INTVL`。

来源：Linux 2.3.18pre1(早于 2.3.18 压缩包日期 1999-09-10)，`net/ipv4/tcp_timer.c`。一类。存档 `J-66-v2318pre1-keepalive-sysctl.txt` 第 23 行。

这三次提交都没有提交说明和作者(`linux-old` 的每个版本是一个导入的提交)。谁写的：没查到。

第二次改动：2.3.41pre2 去掉 `tcp_slow_timer` 这套全机慢定时器(2.3.15pre3 时保活已先挪出去，到 2.3.41pre1 它只剩握手重发和 TIME_WAIT 清理两项)。握手重发之后由监听 socket 自己的保活定时器去调 `tcp_synack_timer`(`J-35` 第 580、711 行，所以 2015 年的提交说它是"由监听 socket 的保活定时器触发")；TIME_WAIT 清理仍然是一个全机共用的 `tcp_tw_timer`(`J-35` 第 277 行)，到 4.1 才改成每个 TIME_WAIT 各一个。

> {ATOMIC_INIT(0), TCP_SYNACK_PERIOD, 0, tcp_syn_recv_timer},/* SYNACK */

意思是：2.3.41pre1 里全机慢定时器数组的第一项：握手重发。

来源：Linux 2.3.41pre1，`net/ipv4/tcp_timer.c`。一类。存档 `J-65-v2341pre1-slow-timer.txt` 第 14 行。

> {ATOMIC_INIT(0), TCP_TWKILL_PERIOD, 0, tcp_twkill} /* TWKILL */

意思是：第二项：清理 TIME_WAIT。

来源：同上。一类。存档 `J-65-v2341pre1-slow-timer.txt` 第 15 行。

> init_timer(&sk->timer);

意思是：2.3.41pre2 每个 socket 初始化了 4 个定时器，这是第 4 个，处理函数是保活。

来源：Linux 2.3.41pre2(早于 2.3.41 压缩包日期 2000-01-28)，`net/ipv4/tcp_timer.c`，文件头 Id 行署名 davem(2000/01/18)。一类。存档 `J-35-v2341pre2-tcp-timer-c.txt` 第 70 行。

第三次改动：2.4.0-test7pre1，零窗口询问并入重发定时器。提交说明只有一行"networking updates - TCP retransmission and ordering logic"，没有说为什么要合并。

> case TCP_TIME_RETRANS: tcp_retransmit_timer(sk); break; case TCP_TIME_PROBE0: tcp_probe_timer(sk); break;

意思是：同一个处理函数 `tcp_write_timer` 看 `tp->pending` 的值，分别调重发的处理或零窗口询问的处理。

来源：Linus 2.4.0-test7pre1 的发布说明里提到 "networking updates - TCP retransmission and ordering logic"，代码是 `net/ipv4/tcp_timer.c`，文件头 Id 行署名 davem(1.78，2000/08/09)。一类。存档 `J-39-v240test7pre1-write-timer.txt` 第 38 至 43 行。

(引文里 `case`、`break` 在存档里是分行的，已经是同一段连续的行。)

> * networking updates - TCP retransmission and ordering logic

意思是：Linus 在这一版的发布说明里对这次改动的全部描述。

来源：Linus Torvalds，`Linux 2.4.0-test7pre1` 提交说明，提交日期 2000-08-09(与 tcp_timer.c 文件头 Id 行一致)。一类。存档 `J-71-v240test7pre1-commit-and-header.txt` 第 13 行。

第四次改动：后来的"分时当几种用途"的第三、第四种用途(TLP、乱序等待)都是直接借用重发定时器，没有新开对象。

> It does not create a new timer but instead repurposes the existing RTO timer, because both are meant to retransmit packets.

意思是：RACK 的乱序等待不新建定时器，而是借用现有的重发超时(RTO)定时器，因为两者的目的都是重发包。

来源：Yuchung Cheng，`tcp: add reordering timer in RACK loss detection`，2017-01-12，4.11，https://github.com/torvalds/linux/commit/57dde7f70de34d4251f291c9eac7ad920aaf56b2 。一类。存档 `J-44-commit-rack-reo-timer.txt` 第 17、18 行。

第五次：TIME_WAIT 和握手重发的全机定时器在 4.1 去掉，见 2.2 事实一、二。

第六次：高精度定时器的两个新用途。

> This patch implements an automatic fallback to internal pacing.

意思是：这个补丁实现了"自动退回到 TCP 自己做发送节奏"。

来源：Eric Dumazet，`tcp: internal implementation for pacing`，2017-05-16，4.13，https://github.com/torvalds/linux/commit/218af599fa635b107cfe10acf3249c4dfe5e4123 。一类。存档 `J-45-commit-internal-pacing.txt` 第 25 行。

> This patch adds a high resolution timer and tp->compressed_ack counter.

意思是：SACK 压缩补丁加了一个高精度定时器和一个计数器 `tp->compressed_ack`。

来源：Eric Dumazet，`tcp: add SACK compression`，2018-05-17，4.18，https://github.com/torvalds/linux/commit/5d9f4262b7ea41ca9981cc790e37cca6e37c789e 。一类。存档 `J-47-commit-sack-compression.txt` 第 22 行。

第七次：主动端 SYN 的间隔不变段。

> We chose a default value for this sysctl of 4, to follow
> the macOS and IOS backoff scheme of 1,1,1,1,1,2,4,8, ...

意思是：这个可调项默认取 4，是照着 macOS 和 iOS 的退避方式 1、1、1、1、1、2、4、8……来的。

来源：David Morley，`tcp: make the first N SYN RTO backoffs linear`，2023-05-09，6.5，https://github.com/torvalds/linux/commit/ccce324dabfe2143519daf50ed8b1ef1d0c542f7 。一类。存档 `J-73-commit-syn-linear-backoff.txt` 第 19、20 行。

关于线索 J5(发送节奏用高精度定时器是 4.13 到 4.20 之间)：第一版内部发送节奏在 4.13，当时就用高精度定时器(`hrtimer_start`)；换成软中断版在 4.18；4.20 里的 `tcp_wstamp_ns` 改用"最早发送时间"，没有换定时器种类。(4.13 的提交里有 `hrtimer`，这条我是在本地仓库里 `git show 218af599fa63:net/ipv4/tcp_output.c | grep hrtimer` 看到的，没有另存存档；存档只有提交说明。)

### 2.4 当时放弃了哪些做法

结论：找到了 5 个，每个都有"为什么"。

(1) 单一定时器 + 到点列表：2.1.8 代码注释里提出"也许该用一个定时器，里面维护一个到点时刻的列表"，一直留到 2.3.41pre2，没有照这个做。

> * Using different timers for retransmit, delayed acks and probes
> * We may wish use just one timer maintaining a list of expire jiffies
> * to optimize.

意思是：重发、延迟确认、零窗口询问现在分别用不同的定时器；也许可以只用一个定时器，里面维护一串到点时刻来优化。

来源：Linux 2.1.8，`net/ipv4/tcp_timer.c`。一类。存档 `J-33-v218-tcp-timer-c.txt` 第 46 至 48 行。

同一句注释在 2.3.41pre2 里还在，说明直到 2.3.41pre2 都没有照做：

> * Using different timers for retransmit, delayed acks and probes

意思是：同一句注释原样保留。

来源：Linux 2.3.41pre2，`net/ipv4/tcp_timer.c`。一类。存档 `J-35-v2341pre2-tcp-timer-c.txt` 第 47 行。

为什么没有这样做：没有找到理由。2.4.0-test7pre1 合并的是零窗口询问和重发(用一个 `tp->pending` 字段区分)，没有引用这条注释。

(2) 只在需要时才开全机保活定时器：2.1.8 代码注释里提出"也许该数一数有多少 socket 需要保活，只在需要时设定时器"，之后做的是另一种(2.3.15pre3 改成每个 socket 一个)。

> *	It might be better to maintain a count of sockets that need it using
> *	setsockopt/tcp_destroy_sk and only set the timer when needed.

意思是：最好用 setsockopt 和 `tcp_destroy_sk` 记下需要保活的 socket 数量，只在需要的时候才设这个定时器。

来源：Linux 2.1.8，`net/ipv4/tcp_timer.c`。一类。存档 `J-33-v218-tcp-timer-c.txt` 第 343、344 行。

(3) 保活探测不要一次发太多：2.1.8 的全机保活扫描限制一次最多发 5 个探测，防止"大服务器上突发"。这条做法随着全机扫描一起消失。(出处：Linux 2.1.8 `tcp_timer.c` 的注释，`J-33-v218-tcp-timer-c.txt` 第 348 行，一类。)

(4) 定时器轮的级联：4.8 放弃，见 2.2 事实五。

(5) 确认压缩一开始用"RTT 的 5%"：6.19 改成可调，默认 33%。

> Add a new sysctl so that we can tune the very conservative 5 % value

意思是：加一个新的可调项，用来调整一直用的、非常保守的 5% 这个值。

来源：Eric Dumazet，`tcp: add net.ipv4.tcp_comp_sack_rtt_percent`，2025-11-06，6.19，https://github.com/torvalds/linux/commit/416dd649f3aa3774907c668167a29c668dbc634b 。一类。存档 `J-69-commit-comp-sack-rtt-percent.txt` 第 17 行。

另：找过"Linux 是否考虑过 BSD 的两个全机周期定时器的做法"：没有查到 Linux 作者当时的讨论。0.98 一开始就是每个 socket 一个定时器(存档 J-29)，不是从 BSD 那条路改过来的。

### 2.5 留下什么遗憾

(1) 2.1.8 的 `TCP_KEEPALIVE_TIME` 写成 `180*60*HZ`，注释却是"two hours"(180 分钟是三小时)。2.3.6pre1 改成 `120*60*HZ`。没有查到提交说明(导入的版本没有说明)。

> #define TCP_KEEPALIVE_TIME (180*60*HZ) /* two hours */

意思是：2.1.8 的写法，注释和数字对不上。

来源：Linux 2.1.8，`include/net/tcp.h`。一类。存档 `J-34-v218-tcp-h.txt` 第 28 行。

> #define TCP_KEEPALIVE_TIME (120*60*HZ) /* two hours */

意思是：2.3.6pre1 的写法，数字和注释一致。

来源：Linux 2.3.6pre1，`include/net/tcp.h`。一类。存档 `J-72-v236pre1-tcp-h-keepalive.txt` 第 10 行。

(2) 握手重发的时长一直不满足 RFC 1122。RFC 要求 SYN 的重发至少 3 分钟；Linux 2.3.41pre2 的注释还写 "~180sec is RFC minumum"(`J-36-v2341pre2-tcp-h-consts.txt` 第 12、13 行)，初始重发改成 1 秒之后只剩 31 秒，加到 6 次之后 63 秒，当事人说 3 分钟的要求看起来相当长。

> RFC1122 is stating that the retransmission should be done for at least 3 minutes, but this seems to be quite high.

意思是：RFC 1122 说重发应该做至少 3 分钟，但这看起来相当长。

来源：Alex Bergmann，`tcp: Increase timeout for SYN segments`，2012-08-31，3.7，https://github.com/torvalds/linux/commit/6c9ff979d1921e9fd05d89e1383121c2503759b9 。一类。存档 `J-57-commit-syn-retries-6.txt` 第 18、19 行。

(3) `tcp_tw_recycle` 加了又删：2.4.0-test7pre1 的文档说"默认值是 1，不要随便改"，2017 年删除，原因是它在 NAT 后面不能用，时间戳随机化之后对所有连接都不能用。

> Enable fast recycling TIME-WAIT sockets. Default value is 1.

意思是：启用 TIME-WAIT socket 的快速回收，默认值是 1。

来源：Linux 2.4.0-test7pre1，`Documentation/networking/ip-sysctl.txt`。一类。存档 `J-56-v240test7pre1-ipsysctl-recycle.txt` 第 14 行。

> The tcp_tw_recycle was already broken for connections behind NAT,

意思是：`tcp_tw_recycle` 对 NAT 后面的连接本来就是坏的……

来源：Soheil Hassas Yeganeh，`tcp: remove tcp_tw_recycle`，2017-03-15，4.12，https://github.com/torvalds/linux/commit/4396e46187ca5070219b81773c4e65088dac50cc 。一类。存档 `J-41-commit-remove-tw-recycle.txt` 第 13 行。

线索 J3(4.12，2017，和 NAT 冲突)：对，补充：提交说明里还有第二个原因——2017 年先做了时间戳偏移随机化，之后对所有连接都不能用。

(4) 重发总时长远超 RFC 1122 的 100 秒。`tcp_retries2` 默认 15，`TCP_RETR2` 的代码注释先说"至少要 90 分钟才超时"，又写"RFC1122 说上限是 100 秒"(`J-15-v70-net-tcp-h-consts.txt` 第 19 至 22 行)；v7.0 文档给出的假想超时是 924.6 秒(`J-51-v70-ip-sysctl-rst.txt` 第 57、58 行)。两处数字不一致，没有看到作者对这个差别的解释。

## 3 外面的源头

### 3.1 BSD 的两个全机周期定时器

见 2.1 事实一到三。补充三个 BSD 里的数：

> #define TCPTV_MSL ( 30*PR_SLOWHZ) /* max seg lifetime */

意思是：4.2BSD 里"报文最大寿命"是 30 秒。2MSL 等待就是 60 秒，和 Linux 0.98 注释的"about 60 seconds"一致。(4.3BSD 初版把这个数改成 15 秒，见 `J-04-bsd43-tcp-timer-h.txt` 第 62 行；Tahoe 又改回 30 秒，注释还加了一句"(hah!)"，见 `J-10-bsd43tahoe-tcp-timer-h.txt` 第 75 行。)

来源：4.2BSD，`tcp_timer.h`。一类。存档 `J-02-bsd42-tcp-timer-h.txt` 第 54 行。

> #define TCPTV_KEEP ( 45*PR_SLOWHZ) /* keep alive - 45 secs */

意思是：4.3BSD 初版保活是 45 秒一次，没有"闲两个小时才开始"这一说。

来源：4.3BSD，`tcp_timer.h`。一类。存档 `J-04-bsd43-tcp-timer-h.txt` 第 67 行。

> #define TCPTV_KEEP_IDLE (120*60*PR_SLOWHZ) /* dflt time before probing */

意思是：开始探测之前闲 2 小时。

来源：同上。一类。存档 `J-10-bsd43tahoe-tcp-timer-h.txt` 第 84 行。

> #define TCPTV_KEEPINTVL ( 75*PR_SLOWHZ) /* default probe interval */

意思是：探测间隔 75 秒。

来源：同上。一类。存档 `J-10-bsd43tahoe-tcp-timer-h.txt` 第 85 行。

> #define TCPTV_KEEPCNT 8 /* max probes before drop */

意思是：最多探测 8 次就断开(Linux 是 9 次)。

来源：同上。一类。存档 `J-10-bsd43tahoe-tcp-timer-h.txt` 第 86 行。

### 3.2 RFC

> configurable and MUST default to no less than two hours.

意思是：保活的间隔必须可配置，默认不得少于两小时。

来源：RFC 1122，4.2.3.6。一类。存档 `J-12-rfc1122.txt` 第 5952 行。

> less than 0.5 seconds, and in a stream of full-sized

意思是：延迟确认的延迟必须小于 0.5 秒，成批的满大小报文至少每两个确认一次。

来源：RFC 1122，4.2.3.2。一类。存档 `J-12-rfc1122.txt` 第 5659 行。

> the internetwork system. Arbitrarily defined to be 2 minutes.

意思是：RFC 793 把报文最大寿命(MSL)任意定为 2 分钟，所以 TIME_WAIT 按协议是 2MSL = 4 分钟；BSD 和 Linux 都用得更短(60 秒)。

来源：RFC 793，1981-09，https://www.rfc-editor.org/rfc/rfc793.txt 。一类。存档 `J-13-rfc793.txt` 第 4979 行。

## 4 线索核对

| 线索编号 | 线索说的 | 结果 | 凭据 |
|---|---|---|---|
| J1 | BSD 的 fast timer 200 毫秒只管延迟确认，slow timer 500 毫秒管其余 | 对。快：每秒 5 次(`hz/5`)，函数只看 `TF_DELACK` 标志；慢：每秒 2 次(`hz/2`)，把每条连接 4 个计数器各减 1，到零触发重发、窗口询问、保活、2MSL。补充：BSD 每条连接是 4 个计数器，不是 4 个内核定时器 | J-01 第 32、44、53 至 55、78 行；J-61 第 48、49 行；J-62 第 107、119 行 |
| J2 | 2016 年 Thomas Gleixner 重写了定时器轮(4.8) | 对：2016-07-04 提交，进 4.8-rc1。(`git describe` 给出 v4.8-rc1；4.8 正式版日期 2016-10-02) | J-48 |
| J3 | `tcp_tw_recycle` 在 4.12(2017)删掉，原因是和 NAT 冲突 | 对。提交 2017-03-15，4.12-rc1，4.12 正式版 2017-07-02。原因有两条：NAT 之后时间戳不单调；时间戳随机化之后对所有连接都不单调 | J-41 第 13 至 22 行 |
| J4 | `TCP_USER_TIMEOUT`：2.6.37(2010)，Jerry Chu，RFC 5482 | 对：提交 2010-08-27，作者 Jerry Chu，提交说明里写"also needed for the local half of RFC5482"，进 2.6.37-rc1，2.6.37 正式版 2011-01-04。RFC 5482 的作者是 Eggert 和 Gont，2009 年发的 RFC | J-40 第 13 至 16 行；J-52 |
| J5 | 发送节奏用高精度定时器是 4.13 到 4.20 之间 | 大致对但要拆开：内部发送节奏 4.13(2017-05-16)；换成软中断版高精度定时器 4.18(2018-05-10)；`tcp_wstamp_ns` 是 4.20(2018-09-21)，改的是发送时间的记法，不是定时器种类。凭据只到提交说明，4.13 提交里用的是 `hrtimer`，我在本地仓库里看到了，没另存存档 | J-45、J-46；`git describe` 结果 |
| 范围 1 | "全机两个周期性定时器(200 毫秒、500 毫秒)" | 见 J1 | 同上 |
| 范围 2 | "Linux 1.x 到 2.0 每条连接有几个定时器；2.3 到 2.4 整理成现在的样子(一个定时器分时当重发和询问用)" | 基本对，补充：0.98 是一个；2.0 是 4 个(keepalive、retransmit、delack、timer)；2.1.8 重发、延迟确认、询问各一个，外加全机慢定时器；2.3.41pre2 是 4 个对象；2.4.0-test7pre1 合并询问和重发 | J-29、J-59、J-33、J-35、J-39 |
| 范围 5 | "TIME_WAIT：换成一个小结构单独存；`tcp_tw_recycle` 加了又删；等 60 秒这个数" | 对。小结构：最迟 2.1.99pre2 已有 `tcp_tw_bucket`(`git log -S` 在 2.1.99pre2 第一次出现)；`tcp_tw_recycle` 最迟 2.3.15pre3 有(`CONFIG_TCP_TW_RECYCLE`)，4.12 删；60 秒 0.98 就有 | J-54、J-55、J-41、J-28 |
| 范围 6 | 保活的 7200 秒 / 75 秒 / 9 次 | 见第 5 节表后"最早出现的版本" | 见下 |
| 范围 7 | 握手包重发次数的默认值 | 见第 5 节 | 见下 |

### 4.1 默认值最早出现的版本

下面每一行都是"最早出现在 `linux-old`、`linux-bk`、`linux-git` 哪一版(`git log --reverse -S` 的结果)，以及当时的注释"。

| 数 | 最早的 Linux 版本 | 当时的写法和注释 | 之前的来源 |
|---|---|---|---|
| 7200 秒(保活起点) | 0.98(1992-09-29)：`TCP_TIMEOUT_LEN 720000`，注释 "should be about 2 hrs." | J-28 第 20 行；后来改过：0.99.14u 5 分钟，0.99.14y 起 15 分钟(J-31 第 9 行，J-32 第 9 行)，2.1.8 `180*60*HZ`(注释仍写两小时)，2.3.6pre1 `120*60*HZ`(J-72 第 10 行)，2.3.15pre3 变成 `tcp_keepalive_time` 可调项(J-67 第 11 行) | BSD Tahoe `KEEP_IDLE` 2 小时(J-10 第 84 行)；RFC 1122"不得少于两小时" |
| 75 秒 | 2.1.8：`TCP_KEEPALIVE_PERIOD (75*HZ)`，注释 "period of keepalive check"，这时它是"全机扫描一遍的周期"，不是探测间隔(J-34 第 30 行；J-33 第 338、339 行)。2.1.43pre1 改成 `(75*HZ)>>2`(`linux-old` 的 `git show e30521d1e:include/net/tcp.h` 看到，没另存)；2.3.18pre1 出现 `TCP_KEEPALIVE_INTVL (75*HZ)`，开始是"探测间隔"(J-66 第 11 行) | 没有找到 Linux 作者给这个数的理由 | BSD Tahoe `KEEPINTVL` 75 秒(J-10 第 85 行)——数字相同，但没有找到 Linux 作者说是照搬 BSD |
| 9 次 | 2.1.8：`TCP_KEEPALIVE_PROBES 9`，注释 "Max of 9 keepalive probes"(J-34 第 29 行) | 没有找到理由 | BSD Tahoe 是 8(J-10 第 86 行)，Linux 是 9，没找到为什么差 1 |
| 60 秒(TIME_WAIT) | 0.98：`TCP_TIMEWAIT_LEN 6000`，注释 "about 60 seconds"(J-28 第 21 行)；0.99.10 写成 `1000`(J-30 第 10 行)；0.99.14u 起写成 `60*HZ`(J-31 第 10 行) | 没有找到理由 | 4.2BSD `2*TCPTV_MSL`(MSL 30 秒)= 60 秒(J-02 第 54 行)；RFC 793 的 MSL 是 2 分钟(J-13 第 4979 行) |
| 握手重发(主动，`tcp_syn_retries`) | 0.98：`TCP_SYN_RETRIES 30`(J-28 第 29 行)；0.99.10 起 5(J-30 第 18 行)；1.3.0 起 10(J-32 第 19 行)；2.3.41pre2 回到 5，注释 "~180sec is RFC minumum"(J-36 第 12 行)；3.7 起 6(J-57 第 28 行) | 3.7 的理由：初始重发时间降到 1 秒后，最后一个 SYN 重发从 93 秒缩到 31 秒，加 1 次到 63 秒(J-57 第 15、16、28 行) | RFC 1122 至少 3 分钟 |
| 握手重发(被动，`tcp_synack_retries`) | 2.3.41pre2：`TCP_SYNACK_RETRIES 5`(J-36 第 15 行)，注释 "~180sec is RFC minumum"。之前的 2.1.8 有 `TCP_SYNACK_PERIOD (HZ/2)`，是全机扫描的周期，不是次数(J-34 第 34 行) | 当时的注释只有"~180sec is RFC minumum"，数字和注释对不上(5 次、初始重发 3 秒是 93 秒)；没有找到作者对这一点的说明 | — |
| 200 毫秒(延迟确认上限) | 2.3.41pre2：`TCP_DELACK_MAX (HZ/2)`，也就是 500 毫秒(J-36 第 33 行)；2.3.43pre5(早于 2000-02-10)改 `HZ/5` = 200 毫秒(J-37 第 11 行) | 注释 "maximal time to delay before sending an ACK"，没有理由 | BSD 快定时器就是每 200 毫秒一次(`hz/5`，J-62 第 119 行)；RFC 1122 要求小于 0.5 秒 |
| 40 毫秒(延迟确认下限) | 2.4.0 测试期：`TCP_DELACK_MIN (HZ/25)`，`TCP_ATO_MIN (HZ/25)`(J-38 第 15、16 行)；在这之前是 2 个节拍(J-36 第 34 行；J-37 第 13 行："2 scheduler ticks, not depending on HZ") | HZ/25 的注释只有 "minimal time to delay before sending an ACK"，没有理由；HZ=100 时是 4 个节拍(40 毫秒)，HZ=1000 时是 40 个节拍 | BSD 的下限就是快定时器的一个节拍(200 毫秒)，不同 |

## 5 回填前面文章的待核项

待核 19：六个定时器的清单是否齐全；延迟确认的时长；握手包重发的次数含义。

结论：
- 清单不齐。v7.0 一条连接身上是 7 种定时器对象(下面的表)，第三篇的"六个"里"重发"和"询问"其实是同一个对象，另外多出了 TLP、乱序等待、发送节奏、确认压缩 4 种用途和握手半连接定时器。
- 延迟确认不是固定的"几十毫秒"：值在 40 毫秒到 200 毫秒之间，由对方发数据的节奏(`ato`)、测到的往返时间、`tcp_rto_min_us` 一起决定。
- 握手包重发次数的含义：v7.0 里主动端不是"最多重发 6 次"。代码里 SYN_SENT 状态的上限是 `tcp_syn_retries` 加 `tcp_syn_linear_timeouts`(6 + 4 = 10 次重发，`J-17-v70-tcp-timer-c.txt` 第 263、265 行)；间隔 1、1、1、1、1、2、4、8、16、32 秒，最后一次重发在第 67 秒，最终超时在第 131 秒(`J-51-v70-ip-sysctl-rst.txt` 第 83 至 86 行)。线性段是 6.5 加的(`J-73`)。被动端 `tcp_synack_retries = 5` 是 SYN-ACK 之后再重发 5 次，间隔 1、2、4、8、16 秒，最后一次重发在第 31 秒，最终超时在第 63 秒(`J-51-v70-ip-sysctl-rst.txt` 第 76 至 78 行)。第三篇写"客户端最多重发 6 次"是取自 `sysctl` 的值，和 v7.0 的实际行为差了线性的 4 次，需要改。

### 5.1 v7.0 里一条连接身上的定时器对象

字段名都是 v7.0 源码里的。"对象"指一个 `struct timer_list` 或 `struct hrtimer`。

| 对象(字段名，所在结构) | 用途(怎么区分) | 时长由什么决定，默认值 |
|---|---|---|
| `tcp_retransmit_timer`(`struct sock`，和 `sk_timer`、`mptcp_retransmit_timer` 在一个 union 里)，处理函数 `tcp_write_timer`；`icsk_pending`(`struct inet_connection_sock`)记当前用途 | 重发 `ICSK_TIME_RETRANS`(1) | `icsk_rto`：由测到的往返时间算；下限 `TCP_RTO_MIN` = `HZ/5` = 200 毫秒(可调项 `tcp_rto_min_us`，默认 200000)；上限 `TCP_RTO_MAX` = 120 秒(可调项 `tcp_rto_max_ms`，默认 120000)；初始值 `TCP_TIMEOUT_INIT` = 1 秒；每次超时翻倍。放弃的次数：`tcp_retries2` 默认 15(`TCP_RETR2`)；开始怀疑路由的次数：`tcp_retries1` 默认 3(`TCP_RETR1`)；握手阶段改用 `tcp_syn_retries` 默认 6(`TCP_SYN_RETRIES`) |
| 同上 | 零窗口询问 `ICSK_TIME_PROBE0`(3) | `tcp_probe0_base` = `max(icsk_rto, TCP_RTO_MIN)`，左移 `icsk_backoff`，最大不超过 `TCP_RTO_MAX`；放弃用 `tcp_retries2` |
| 同上 | 尾部丢包探测 `ICSK_TIME_LOSS_PROBE`(5) | 约 `2*srtt`，只有 1 个包在外时再加 `tcp_rto_min_us`(默认 200 毫秒)，否则加 `TCP_TIMEOUT_MIN_US`(2 毫秒)；取它和 RTO 剩余时间的较小值；没有往返时间样本时用 `TCP_TIMEOUT_INIT`(1 秒)；开关 `tcp_early_retrans` 默认 3 |
| 同上 | 乱序等待 `ICSK_TIME_REO_TIMEOUT`(6) | RACK 算出来的剩余时间，加 `TCP_TIMEOUT_MIN_US`(2 毫秒)，上限 `icsk_rto`；`tcp_recovery` 开关 |
| 同上 | 握手阶段的 SYN 重发、快速打开(Fast Open)时的 SYN-ACK 重发 | `TCP_TIMEOUT_INIT` 起，翻倍；次数见上；SYN_SENT 状态在翻倍之前先线性 `tcp_syn_linear_timeouts` 次，默认 4 |
| `icsk_delack_timer`(`struct inet_connection_sock`)，处理函数 `tcp_delack_timer` | 延迟确认 `ICSK_TIME_DACK`(2，写在 `icsk_ack.pending`，不在 `icsk_pending`) | `icsk_ack.ato`(平均确认间隔)，上限是 `HZ/2`，在"对话模式"(pingpong)或带 PUSH 时上限 `TCP_DELACK_MAX` = `HZ/5` = 200 毫秒，再受往返时间限制(下限 `TCP_DELACK_MIN` = `HZ/25` = 40 毫秒)，最后取 `tcp_delack_max(sk)` = `min(icsk_delack_max, max(tcp_rto_min,2)-1)`。(`icsk_delack_max` 的初始值没有查)。这个对象在 `compressed_ack` 不为 0 时也负责补发压缩掉的确认 |
| `icsk_keepalive_timer`(`struct inet_connection_sock`，和 `mptcp_tout_timer` 在一个 union 里)，处理函数 `tcp_keepalive_timer` | 保活 | `tp->keepalive_time`，没设就用 `tcp_keepalive_time` 默认 `TCP_KEEPALIVE_TIME` = 120*60*HZ = 7200 秒；之后每 `tcp_keepalive_intvl` 默认 `TCP_KEEPALIVE_INTVL` = 75 秒一次，次数 `tcp_keepalive_probes` 默认 `TCP_KEEPALIVE_PROBES` = 9；如果设了 `TCP_USER_TIMEOUT`，用它判断何时断开 |
| 同上 | 已被程序关掉(孤儿)、处于 FIN_WAIT2 的完整 socket 的等待 | `tcp_fin_time(sk)`：`tcp_fin_timeout` 默认 `TCP_FIN_TIMEOUT` = `TCP_TIMEWAIT_LEN` = 60 秒，且不小于 `(rto<<2)-(rto>>1)`；超出 `TCP_TIMEWAIT_LEN` 的部分在这里等，剩下的转给 TIME_WAIT 小结构 |
| `tw_timer`(`struct inet_timewait_sock`，每个 TIME_WAIT 小结构自带)，处理函数 `tw_timer_handler` | 关闭后等 2MSL(TIME_WAIT)，以及已转入小结构的 FIN_WAIT2 剩余等待 | TIME_WAIT 固定 `TCP_TIMEWAIT_LEN` = 60 秒(不是可调项)；`timeo < rto` 时用 `rto`，其中 `rto = (icsk_rto<<2) - (icsk_rto>>1)`(`state == TCP_TIME_WAIT` 时无论如何都是 60 秒，这一条只对转入小结构的 FIN_WAIT2 有意义) |
| `rsk_timer`(`struct request_sock`，每个半连接一个)，处理函数 `reqsk_timer_handler` | 服务端 SYN-ACK 的重发 | `req->timeout` = `tcp_timeout_init`(默认 1 秒)左移 `num_timeout`，上限 `tcp_rto_max`；次数 `tcp_synack_retries` 默认 5(`TCP_SYNACK_RETRIES`)；半连接队列快满时会压低次数(下限 2) |
| `pacing_timer`(`struct hrtimer`，`struct tcp_sock`)，处理函数 `tcp_pace_kick` | 发送节奏 | 由 `tcp_wstamp_ns`(下一个包最早可发的时刻)决定，不是常量；发送速率由拥塞算法或 `SO_MAX_PACING_RATE` 给；慢启动、拥塞避免时分别乘 `tcp_pacing_ss_ratio` 默认 200、`tcp_pacing_ca_ratio` 默认 120 |
| `compressed_ack_timer`(`struct hrtimer`，`struct tcp_sock`)，处理函数 `tcp_compressed_ack_kick` | 确认压缩(SACK 压缩) | 往返时间的 `tcp_comp_sack_rtt_percent` 默认 33%，上限 `tcp_comp_sack_delay_ns` 默认 1 毫秒(1,000,000 纳秒)；松弛 `tcp_comp_sack_slack_ns` 默认 10 微秒；最多压缩 `tcp_comp_sack_nr` 默认 44 个 |

下面是这张表每一项的证据位置(存档文件名 + 行号)。全部来自 v7.0，一类。

| 表里的说法 | 存档 + 行号 |
|---|---|
| `icsk_delack_timer`、`icsk_keepalive_timer`(与 `mptcp_tout_timer` 同 union)、`icsk_pending` 在 `struct inet_connection_sock` | `J-14-v70-inet-connection-sock-h.txt` 第 92、94、95、112 行 |
| `tcp_retransmit_timer` 在 `struct sock`，与 `sk_timer` 同 union | `J-19-v70-sock-h-timer-union.txt` 第 14、15 行 |
| `rsk_timer` 在 `struct request_sock` | `J-20-v70-request-sock-h.txt` 第 18 行 |
| `tw_timer` 创建 | `J-24-v70-inet-timewait-sock-c.txt` 第 208 行 |
| `pacing_timer`、`compressed_ack_timer` 是 `struct hrtimer`，在 `struct tcp_sock` | `J-18-v70-linux-tcp-h-hrtimers.txt` 第 16、17 行 |
| 五个对象的处理函数登记 | `J-17-v70-tcp-timer-c.txt` 第 902 至 907 行 |
| 到点后按 `icsk_pending` 分流 | `J-17-v70-tcp-timer-c.txt` 第 716、719、722、726 行 |
| 孤儿 FIN_WAIT2 用保活对象 | `J-17-v70-tcp-timer-c.txt` 第 805 行 |
| `tcp_retries1`/`2` 默认 3、15；`TCP_SYN_RETRIES` 6；`TCP_SYNACK_RETRIES` 5 | `J-15-v70-net-tcp-h-consts.txt` 第 12、19、26、35 行 |
| `TCP_TIMEWAIT_LEN` 60 秒；`TCP_FIN_TIMEOUT` 注释"以前是 3 分钟" | `J-15-v70-net-tcp-h-consts.txt` 第 42、46 行 |
| `TCP_DELACK_MAX` `HZ/5`、`TCP_DELACK_MIN` `HZ/25` | `J-15-v70-net-tcp-h-consts.txt` 第 52、56 行 |
| `TCP_RTO_MAX_SEC` 120、`TCP_RTO_MIN` `HZ/5`、`TCP_TIMEOUT_INIT` 1 秒 | `J-15-v70-net-tcp-h-consts.txt` 第 62、64、69 行 |
| 零窗口询问的基准和翻倍 | `J-15-v70-net-tcp-h-consts.txt` 第 136、145 行 |
| 保活三个默认值 | `J-15-v70-net-tcp-h-consts.txt` 第 80 至 82 行 |
| 默认值装进每个网络命名空间 | `J-23-v70-tcp-sk-init-defaults.txt` 第 9、13、14、18、20、32、59、71、72、94、98、99 行 |
| 文档里的默认值(2 小时、9、75 秒、60 秒、131 秒、63 秒、200000、120000) | `J-51-v70-ip-sysctl-rst.txt` 第 30、34、39、26、86、76、109、120 行 |
| 尾部丢包探测的算法 | `J-21-v70-tcp-output-delack-tlp.txt` 第 96、98、100、103、113 行 |
| 延迟确认的算法 | `J-21-v70-tcp-output-delack-tlp.txt` 第 11、13、28、32、51 行 |
| 乱序等待的算法 | `J-22-v70-tcp-recovery-c.txt` 第 111、112 行 |
| 半连接的起点、次数、翻倍 | `J-26-v70-inet-csk-reqsk-timer.txt` 第 41、56、97 行；`J-27-v70-net-tcp-h-reqsk-fin-time.txt` 第 15 行 |
| TIME_WAIT 固定 60 秒 | `J-25-v70-tcp-minisocks-timewait.txt` 第 60 行 |
| 确认压缩的算法、发送节奏的启动 | `J-68-v70-compress-ack-and-pacing.txt` 第 28、43、68、69 行 |

几条关键证据的原文。

> #define ICSK_TIME_RETRANS 1 /* Retransmit timer */
> #define ICSK_TIME_DACK 2 /* Delayed ack timer */
> #define ICSK_TIME_PROBE0 3 /* Zero window probe timer */
> #define ICSK_TIME_LOSS_PROBE 5 /* Tail loss probe timer */
> #define ICSK_TIME_REO_TIMEOUT 6 /* Reordering timer */

意思是：五种用途编号。其中 `ICSK_TIME_DACK` 记在 `icsk_ack.pending`，其余四种记在 `icsk_pending`，共用同一个 `tcp_retransmit_timer`(编号 4 没有定义)。

来源：Linux 7.0，`include/net/inet_connection_sock.h`，https://github.com/torvalds/linux/blob/v7.0/include/net/inet_connection_sock.h 。一类。存档 `J-14-v70-inet-connection-sock-h.txt` 第 150 至 154 行。

> sk_reset_timer(sk, &sk->tcp_retransmit_timer, when);

意思是：重发、零窗口询问、尾部丢包探测、乱序等待四种用途设定时器时，落在同一个 `tcp_retransmit_timer` 上。

来源：同上。一类。存档 `J-14-v70-inet-connection-sock-h.txt` 第 248 行。

> #define TCP_KEEPALIVE_TIME (120*60*HZ) /* two hours */
> #define TCP_KEEPALIVE_PROBES 9 /* Max of 9 keepalive probes */
> #define TCP_KEEPALIVE_INTVL (75*HZ)

意思是：保活的三个默认值：7200 秒、9 次、75 秒。

来源：Linux 7.0，`include/net/tcp.h`。一类。存档 `J-15-v70-net-tcp-h-consts.txt` 第 80 至 82 行。

> #define TCP_TIMEWAIT_LEN (60*HZ) /* how long to wait to destroy TIME-WAIT

意思是：TIME_WAIT 固定等 60 秒。

来源：同上。一类。存档 `J-15-v70-net-tcp-h-consts.txt` 第 42 行。

> #define TCP_DELACK_MAX ((unsigned)(HZ/5)) /* maximal time to delay before sending an ACK */

意思是：延迟确认上限 HZ/5，即 200 毫秒。

来源：同上。一类。存档 `J-15-v70-net-tcp-h-consts.txt` 第 52 行。

> #define TCP_DELACK_MIN ((unsigned)(HZ/25)) /* minimal time to delay before sending an ACK */

意思是：延迟确认下限 HZ/25(HZ 不小于 100 时)，即 40 毫秒。

来源：同上。一类。存档 `J-15-v70-net-tcp-h-consts.txt` 第 56 行。

> is 6, which corresponds to 67seconds (with tcp_syn_linear_timeouts = 4)

意思是：文档：`tcp_syn_retries` 默认 6，对应 67 秒，最终超时在 131 秒。

来源：Linux 7.0，`Documentation/networking/ip-sysctl.rst`。一类。存档 `J-51-v70-ip-sysctl-rst.txt` 第 83 行。

> is 5, which corresponds to 31seconds till the last retransmission

意思是：文档：`tcp_synack_retries` 默认 5，最后一次重发在第 31 秒，最终超时在 63 秒。

来源：同上。一类。存档 `J-51-v70-ip-sysctl-rst.txt` 第 76 行。

> /* compress ack timer : comp_sack_rtt_percent of rtt,

意思是：确认压缩定时器：往返时间的 `comp_sack_rtt_percent`(默认 33)，但不超过 `tcp_comp_sack_delay_ns`(默认 1 毫秒)。

来源：Linux 7.0，`net/ipv4/tcp_input.c`。一类。存档 `J-68-v70-compress-ack-and-pacing.txt` 第 28 行。

> * Essentially, we reserve half of room for young

意思是：半连接队列快满时，SYN-ACK 重发次数会被压低(下限 2)，为新来的半连接留一半位置。

来源：Linux 7.0，`net/ipv4/inet_connection_sock.c`。一类。存档 `J-26-v70-inet-csk-reqsk-timer.txt` 第 56 行。


## 6 没查到的

- 2.1.8 `tcp_timer.c` 是谁写的(文件头署名一串人，导入的版本没有提交说明)。
- 2.3.15pre3、2.3.18pre1、2.3.41pre2、2.3.43pre5、2.1.99pre2 这些版本的具体作者，和为什么这样改，`linux-old` 的导入提交没有说明。2.3.41pre2 只能凭文件头 Id 行说是 davem。
- 2.4.0-test7pre1 合并零窗口询问和重发的理由：提交说明只有一行，没有找到别的说明。
- 75 秒、9 次、40 毫秒、200 毫秒、60 秒这几个数的作者给出的理由：没有找到。(0.98 的 60 秒注释只说"about 60 seconds"。)
- 2.4.0 测试期把 `TCP_DELACK_MIN` 改成 `HZ/25` 的具体版本号：`linux-old` 里的提交(91e5f6a05)的日期被导入时改写，Makefile 写的是 test12，所以只能说"2.4.0 测试期"。
- 0.99.x 到 2.0 的延迟确认时长：只看到了 `TCP_ACK_TIME` 的数值(0.99.14u 起是 3000 或 `3*HZ`)，没有核对它在代码里的实际用法，也没有找到 0.98 的 35 在代码里怎么用(0.98 有 `TCP_ACK_TIME 35`，J-28 第 23 行)。
- `icsk_delack_max` 的初始值(v7.0)：没有核对。
- 提交 218af599fa63 里 `hrtimer` 的用法：本地仓库里看到了，没有另存存档。
- 2.1.43pre1 把 `TCP_KEEPALIVE_PERIOD` 改成 `(75*HZ)>>2` 的事实：本地仓库里看到了，没有另存存档(2.3.6pre1 的存档 J-72 里同一个定义还在)。
- `TCP_FIN_TIMEOUT` 最早出现在 1.1.83：`git log -S` 看到，没另存存档；1.3.0 的值 3 分钟有存档 J-32。
- Linux 作者是否讨论过 BSD 的两个全机周期定时器：没有找到。

## 7 和常见说法不一样的

- 常见说法："BSD 用两个全机定时器，Linux 用每条连接各自的定时器"。更准确的是：BSD 每条连接是 4 个计数器，由两个全机函数驱动；Linux 0.98 一开始就是每个 socket 一个定时器，之后也有过类似 BSD 的全机扫描(保活每 75 秒扫一遍，握手重发和 TIME_WAIT 清理由全机慢定时器管)，直到 2.3.41pre2 才大部分去掉，TIME_WAIT 和握手重发的全机定时器到 4.1(2015)才去掉。
- 常见说法："75 秒是保活的间隔，从 BSD 来的"。在 Linux 里 75 秒最早是 2.1.8 的"全机扫描周期"，作为探测间隔是 2.3.18pre1 才有。BSD Tahoe 的 `KEEPINTVL` 也是 75 秒，数字相同，但没有找到 Linux 作者说是照搬 BSD。BSD 4.3 初版的保活是 45 秒一次。
- 常见说法："Linux 保活默认两小时"。2.1.8 到 2.3.6pre1 之间代码里实际是三小时(`180*60*HZ`)，注释却写两小时。
- 常见说法："延迟确认 40 毫秒"。v7.0 里 40 毫秒是下限(`TCP_DELACK_MIN`)，上限 200 毫秒；40 毫秒这个下限是 2.4.0 测试期才有的，更早是 2 个节拍。200 毫秒上限最早是 2.3.43pre5，之前(2.3.41pre2)是 500 毫秒。
- 常见说法："握手重发 5 次"。主动端 2.3.41pre2 到 3.6 是 5，3.7 起是 6，6.5 起再加 4 次间隔不变的重发(实际 10 次)；被动端从 2.3.41pre2 起一直是 5。
- 常见说法："TIME_WAIT 是 2MSL = 4 分钟"。Linux 一直是 60 秒，而且是写死的常量，不是可调项。

## 8 给别的零件的线索

- 零件 F(握手排队与 SYN cookie)：`fa76ce7328b2`(2015-03-19，每个半连接一个定时器，4.1)的提交说明里有 SYN 洪水下"每秒约 20 万个 SYN，83 万个 SYN-ACK"的测量(存档 J-64)。
- 零件 G(重发)：`6c9ff979d192`(SYN 重发 5 改 6，3.7)和 `9ad7c049f0f7`(初始重发 3 秒改 1 秒，3.1)的提交说明(J-57、J-58)；v7.0 的 `tcp_rto_max_ms`(6.15，提交 54a378f43425，J-70)。
- 零件 G：尾部丢包探测的提交 `6ba8a3b19e76`(J-43)、RACK 乱序等待提交 `57dde7f70de3`(J-44)。
- 零件 K(小包合并和延迟确认)：本零件里延迟确认的时长演变(2.3.41pre2 到 2.4.0 测试期)和 `tcp_send_delayed_ack` 在 v7.0 的写法(J-21)。
- 零件 L(网卡一侧的合并与多核)：发送节奏的提交 `218af599fa63`(J-45)里有 800 条流的测量(用 `sch_fq` 与不用的对比)；SACK 压缩提交 `5d9f4262b7ea`(J-47)。
- 零件 E(一把锁和待办队列)：定时器到点时如果 socket 被用户态占着，会设 `TCP_WRITE_TIMER_DEFERRED`、`TCP_DELACK_TIMER_DEFERRED` 标志，留给 `tcp_release_cb` 处理(v7.0 `tcp_timer.c`，J-17 里的 `tcp_write_timer`)。

## 9 存档清单

| 存档文件名 | 网址 | 是什么 | 类 |
|---|---|---|---|
| J-01-bsd42-tcp-timer-c | raw.githubusercontent.com/dspinellis/unix-history-repo/BSD-4_2/usr/src/sys/netinet/tcp_timer.c | 4.2BSD 的 `tcp_timer.c` | 一类 |
| J-02-bsd42-tcp-timer-h | 同上目录 `tcp_timer.h` | 4.2BSD 的 `tcp_timer.h` | 一类 |
| J-04-bsd43-tcp-timer-h | BSD-4_3 `tcp_timer.h` | 4.3BSD 初版 | 一类 |
| J-10-bsd43tahoe-tcp-timer-h | BSD-4_3_Tahoe `tcp_timer.h` | Tahoe | 一类 |
| J-61-bsd42-protosw-h | BSD-4_2 `sys/h/protosw.h` | `PR_SLOWHZ`、`PR_FASTHZ` | 一类 |
| J-62-bsd42-uipc-domain-c | BSD-4_2 `sys/sys/uipc_domain.c` | 全机定时器的调度 | 一类 |
| J-12-rfc1122 | rfc-editor.org/rfc/rfc1122.txt | RFC 1122 | 一类 |
| J-13-rfc793 | rfc-editor.org/rfc/rfc793.txt | RFC 793 | 一类 |
| J-52-rfc5482 | rfc-editor.org/rfc/rfc5482.txt | RFC 5482 | 一类 |
| J-28-v098-tcp-h-timeouts | kernel.org Historic/old-versions/linux-0.98(该目录里没有 0.98 压缩包，内容取自 `linux-old` 提交标题 "Linux-0.98 (September 29, 1992)") `net/tcp/tcp.h` | 0.98 的常量 | 一类 |
| J-29-v098-timer-c | 同上 `net/tcp/timer.c` | 0.98 的定时器 | 一类 |
| J-30-v09910-tcp-h | Historic/v0.99/linux-0.99.10.tar.z `net/inet/tcp.h` | 0.99.10 | 一类 |
| J-31-v09914u-tcp-h | Historic/v0.99/ 目录(没有 0.99.14u 压缩包，内容取自 `linux-old` 的 "Import 0.99.14u") | 0.99.14u | 一类 |
| J-32-v130-tcp-h | v1.3/linux-1.3.0.tar.gz `include/net/tcp.h` | 1.3.0 | 一类 |
| J-59-v20-sock-h-timers | v2.0/linux-2.0.tar.gz `include/net/sock.h`、`tcp.h` | 2.0 | 一类 |
| J-33-v218-tcp-timer-c | v2.1/linux-2.1.8.tar.gz `net/ipv4/tcp_timer.c` | 2.1.8 | 一类 |
| J-34-v218-tcp-h | 同上 `include/net/tcp.h` | 2.1.8 | 一类 |
| J-53-v2199pre2-tcp-timer-c | v2.1/ 目录(预发布，无压缩包；`linux-old` 的 "Import 2.1.99pre2") | 2.1.99pre2 | 一类 |
| J-54-v2199pre2-tcp-h-twbucket | 同上 `include/net/tcp.h` | 同上 | 一类 |
| J-72-v236pre1-tcp-h-keepalive | v2.3/ 目录(预发布；"Import 2.3.6pre1") | 2.3.6pre1 | 一类 |
| J-55-v2315pre3-tcp-input-recycle | v2.3/ 目录(预发布；"Import 2.3.15pre3") | 2.3.15pre3 | 一类 |
| J-67-v2315pre3-keepalive-timer | 同上 | 2.3.15pre3 | 一类 |
| J-66-v2318pre1-keepalive-sysctl | v2.3/ 目录(预发布；"Import 2.3.18pre1") | 2.3.18pre1 | 一类 |
| J-65-v2341pre1-slow-timer | v2.3/ 目录(预发布；"Import 2.3.41pre1") | 2.3.41pre1 | 一类 |
| J-35-v2341pre2-tcp-timer-c | v2.3/ 目录(预发布；"Import 2.3.41pre2") | 2.3.41pre2 | 一类 |
| J-36-v2341pre2-tcp-h-consts | 同上 | 2.3.41pre2 | 一类 |
| J-37-v2343pre5-tcp-h-consts | v2.3/ 目录(预发布；"Import 2.3.43pre5") | 2.3.43pre5 | 一类 |
| J-38-v240test-tcp-h-delack-min | v2.4/testing/ 目录(`linux-old` 提交 91e5f6a05) | 2.4.0 测试期 | 一类 |
| J-39-v240test7pre1-write-timer | v2.4/testing/ 目录("Linux 2.4.0-test7pre1") `net/ipv4/tcp_timer.c` | 2.4.0-test7pre1 | 一类 |
| J-71-v240test7pre1-commit-and-header | 同上 | 提交说明和文件头 | 一类 |
| J-56-v240test7pre1-ipsysctl-recycle | 同上 `Documentation/networking/ip-sysctl.txt` | 文档 | 一类 |
| J-49-commit-smptimers-2002 | git.kernel.org/.../tglx/history.git/commit/?id=dd140c87e84f… | Ingo Molnar 的 smptimers | 一类 |
| J-50-commit-percpu-timers-2002 | 同上 id=cf228cdc908e… | 每 CPU 定时器 | 一类 |
| J-40-commit-tcp-user-timeout | github.com/torvalds/linux/commit/dca43c75e7e5… | `TCP_USER_TIMEOUT` | 一类 |
| J-58-commit-init-rto-1s | …/9ad7c049f0f7… | 初始重发 1 秒 | 一类 |
| J-57-commit-syn-retries-6 | …/6c9ff979d192… | SYN 重发 6 次 | 一类 |
| J-43-commit-tlp | …/6ba8a3b19e76… | TLP | 一类 |
| J-64-commit-no-central-synack-timer | …/fa76ce7328b2… | 半连接各一个定时器 | 一类 |
| J-42-commit-tw-no-central-timer | …/789f558cfb36… | TIME_WAIT 各一个定时器 | 一类 |
| J-48-commit-timer-wheel-4-8 | …/500462a9de65… | 非级联定时器轮 | 一类 |
| J-44-commit-rack-reo-timer | …/57dde7f70de3… | RACK 乱序定时器 | 一类 |
| J-41-commit-remove-tw-recycle | …/4396e46187ca… | 删 `tcp_tw_recycle` | 一类 |
| J-45-commit-internal-pacing | …/218af599fa63… | TCP 内部发送节奏 | 一类 |
| J-46-commit-pacing-softirq-hrtimer | …/73a6bab5aa2a… | 软中断版高精度定时器 | 一类 |
| J-47-commit-sack-compression | …/5d9f4262b7ea… | SACK 压缩 | 一类 |
| J-70-commit-rto-max-control | …/54a378f43425… | 重发上限可调 | 一类 |
| J-73-commit-syn-linear-backoff | …/ccce324dabfe… | SYN 前 N 次间隔不变 | 一类 |
| J-69-commit-comp-sack-rtt-percent | …/416dd649f3aa… | 压缩比例可调 | 一类 |
| J-14-v70-inet-connection-sock-h | github.com/torvalds/linux/blob/v7.0/include/net/inet_connection_sock.h | v7.0 | 一类 |
| J-15-v70-net-tcp-h-consts | …/include/net/tcp.h | v7.0 常量 | 一类 |
| J-17-v70-tcp-timer-c | …/net/ipv4/tcp_timer.c | v7.0 | 一类 |
| J-18-v70-linux-tcp-h-hrtimers | …/include/linux/tcp.h | v7.0 | 一类 |
| J-19-v70-sock-h-timer-union | …/include/net/sock.h | v7.0 | 一类 |
| J-20-v70-request-sock-h | …/include/net/request_sock.h | v7.0 | 一类 |
| J-21-v70-tcp-output-delack-tlp | …/net/ipv4/tcp_output.c | v7.0 | 一类 |
| J-22-v70-tcp-recovery-c | …/net/ipv4/tcp_recovery.c | v7.0 | 一类 |
| J-23-v70-tcp-sk-init-defaults | …/net/ipv4/tcp_ipv4.c | v7.0 默认值 | 一类 |
| J-24-v70-inet-timewait-sock-c | raw.githubusercontent.com/torvalds/linux/v7.0/net/ipv4/inet_timewait_sock.c | v7.0 | 一类 |
| J-25-v70-tcp-minisocks-timewait | …/net/ipv4/tcp_minisocks.c | v7.0 | 一类 |
| J-26-v70-inet-csk-reqsk-timer | …/net/ipv4/inet_connection_sock.c | v7.0 | 一类 |
| J-27-v70-net-tcp-h-reqsk-fin-time | …/include/net/tcp.h | v7.0 | 一类 |
| J-68-v70-compress-ack-and-pacing | …/net/ipv4/tcp_input.c、tcp_output.c | v7.0 | 一类 |
| J-51-v70-ip-sysctl-rst | …/Documentation/networking/ip-sysctl.rst | v7.0 文档 | 一类 |
