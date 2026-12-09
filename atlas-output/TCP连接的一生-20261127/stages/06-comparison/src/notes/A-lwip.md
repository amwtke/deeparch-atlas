# A lwIP：调研记录

资料范围：lwIP 的 git 仓库（提交 af676ca，2026-12-04，版本号 2.2.2 开发版，`lwip/src/include/lwip/init.h:53-61`；仓库只有这一个提交，没有历史可查），Linux 一侧用第五篇和 `linux/` 下的 7.0 源码。文中"默认值"指 `lwip/src/include/lwip/opt.h` 里没被使用者的 `lwipopts.h` 覆盖时的值；真实产品通常会覆盖其中一部分，这份记录没有查到哪个产品覆盖成了什么。

## 一句话

lwIP 是为只有几十 KB 内存的设备写的 TCP/IP 协议栈，C 语言，TCP 的机制（编号、确认、重发、窗口、拥塞控制）都有，是同一个协议。它和 Linux 的 TCP 最大的三处不同：一，协议栈可以和程序在同一个线程里，包到了直接调程序登记的函数，没有系统调用、软中断和进程之分；二，所有内存是编译时定死大小的池子，同时活动的连接数、排队的段数、发送缓冲区都有写死的上限，池子用光了就杀别的连接或者丢包；三，找连接记录是沿链表从头比到尾，没有哈希表，也没有每条连接的锁和待办队列，靠"同一时刻只有一个执行环境在改协议栈"来保证不出事。

## 它是为什么做的

初衷。作者是瑞典计算机科学研究所（SICS）的 Adam Dunkels。他 2003 年在 MobiSys 会议的论文里写了动机：传统 TCP/IP 实现要几百 KB 代码和几百 KB 内存，装不进只有几 KB 内存的 8 位、16 位设备。

> Traditional TCP/IP implementations have required far [...] too much resources both in terms of code size and [...] ory usage to be useful in small 8 or 16-bit systems.

来源：存档 `A-01-dunkels-mobisys2003.txt`

（论文是两栏排版，原文这句被分行、断词，所以用 [...] 连接；"ory" 是 "memory" 被断开的后半。）同一篇论文对 lwIP 的定位，和对内存的看法：

> full-scale but simplified TCP/IP

来源：存档 `A-01-dunkels-mobisys2003.txt`

> In our target architecture, RAM is the most scarce

来源：存档 `A-01-dunkels-mobisys2003.txt`

项目 README（仓库里也有一份 `lwip/README`，内容相同）把目标写成减少内存占用、同时保留完整的 TCP：

> The focus of the lwIP TCP/IP implementation is to reduce the RAM usage
> while still having a full scale TCP. This making lwIP suitable for use
> in embedded systems with tens of kilobytes of free RAM and room for
> around 40 kilobytes of code ROM.

来源：存档 `A-02-lwip-readme-web.txt`

"为什么不直接用已有的"：论文的说法是传统实现太大（上面第一段）；论文没有点名某个已有实现，更具体的对比没有查到。

擅长。要装进内存很小的设备、可以不带操作系统的场合。证据：README 的目标；仓库文档把回调接口称为最省内存的接口（`lwip/doc/doxygen/main_page.h:21-26`）；论文量的代码大小：x86 上整个 lwIP 14588 字节，其中 TCP 9192 字节，AVR 上整个 21756 字节，其中 TCP 14230 字节（存档 `A-01-dunkels-mobisys2003.txt` 的表 4、表 5）。

不擅长。文档自己说的：回调接口难写，程序更难读（`main_page.h:22-24`）；顺序接口和 socket 接口"开销大，不适合小系统，因为它强迫程序用多线程"（`main_page.h:17-19`）。吞吐受窗口限制，默认接收窗口只有 4 个 MSS（见"做法明显不同"第四样）；论文把发送窗口从 500 字节调到 11000 字节，总内存从约 5 KB 涨到约 16 KB。几千条并发连接的场合文档没有明说不适合；从代码看找连接记录是线性扫描（第 02 节），这是从代码推的，不是文档的话。

谁在用。一手：TI 的 Stellaris 应用手册说它被移植到该系列微控制器，并"被用在很多商业产品里"：

> is being used today in many commercial products.

来源：存档 `A-04-ti-spma025.txt`

乐鑫（Espressif）的 ESP-IDF 用它做网络栈（文档说 esp-lwip 相对上游有改动）：

> ESP-IDF uses the open source lwIP lightweight TCP/IP stack.

来源：存档 `A-05-espressif-lwip.txt`

二手（维基百科，没有找到各家的一手页面）：

> lwIP is used by many manufacturers of embedded systems, including Intel/Altera, Analog Devices,[4] Xilinx,[5] TI, ST and Freescale.

来源：存档 `A-03-wikipedia-lwip.txt`

> lwIP is used as network stack in ReactOS and Genode[9]

来源：存档 `A-03-wikipedia-lwip.txt`

出货量之类的数字没有查到。

## 整体的样子

lwIP 的 TCP 只有一个核心结构体 `struct tcp_pcb`（协议控制块，下文叫连接记录），Linux 里 socket、sock、tcp_sock 三样东西的活它一个担着：地址端口、状态、收发编号、窗口、定时器计数、三条队列，以及程序登记的五个回调函数指针，都在里面。回调接口里程序手里拿的就是这个指针，没有"程序手里的东西"和"协议栈里的东西"之分。有操作系统时的 netconn 和 socket 两层是在回调接口之上封装出来的。

包从网卡驱动进来：驱动把帧装进 `struct pbuf`，调网卡的 `input`，`ip4_input` 认出是 TCP 就调 `tcp_input`（`lwip/src/core/ipv4/ip4.c:750`）。`tcp_input` 在链表里找连接记录、跑状态机、需要时直接调连接记录里的回调。推着连接往前走的有三样：包到达（`tcp_input`）、程序调用（`tcp_write`、`tcp_output`、`tcp_close`）、定时器（`tcp_tmr`，每 250 毫秒一次）。没有操作系统时三样都在程序的主循环里被调；有操作系统时都在 `tcpip_thread` 这一个线程里，别的线程发消息给它，或者拿一把全局锁。

| 结构体和字段 | 文件和行号 | 是什么 |
|---|---|---|
| `struct tcp_pcb` | `lwip/src/include/lwip/tcp.h:242` | 一条连接的全部状态，含回调函数指针 |
| `tcp_pcb.next` | `lwip/src/include/lwip/tcp.h:213`（宏 `TCP_PCB_COMMON`） | 挂在链表里的指针；没有哈希表 |
| `tcp_pcb.callback_arg` | `lwip/src/include/lwip/tcp.h:214` | 程序登记的私有指针，每次回调原样传回 |
| `recv`、`sent`、`connected`、`poll`、`errf` | `lwip/src/include/lwip/tcp.h:354-360` | 五个回调：收到数据、数据被确认、连上了、定期、出错 |
| `unsent`、`unacked`、`ooseq` | `lwip/src/include/lwip/tcp.h:338-341` | 还没发的段、发了没确认的段、乱序先存着的段 |
| `refused_data` | `lwip/src/include/lwip/tcp.h:344` | 程序的收包回调说"现在收不了"时，协议栈替它留着的一包 |
| `cwnd`、`ssthresh`、`snd_buf` | `lwip/src/include/lwip/tcp.h:312-313`、`:326` | 拥塞窗口、慢启动门槛、发送缓冲区剩余字节 |
| `tcp_pcb_listen.backlog`、`accepts_pending` | `lwip/src/include/lwip/tcp.h:234-237` | 监听记录上的握手排队上限和计数，默认编译时关闭 |
| `struct tcp_seg` | `lwip/src/include/lwip/priv/tcp_priv.h:250` | 一个待发或已发的段：指向 pbuf 的指针、长度、标志、TCP 头指针 |
| `struct pbuf` | `lwip/src/include/lwip/pbuf.h:186` | 包的容器：`next`、`payload`、`len`、`tot_len`、`ref` |
| `tcp_active_pcbs`、`tcp_listen_pcbs`、`tcp_tw_pcbs`、`tcp_bound_pcbs` | `lwip/src/core/tcp.c:171-178` | 四条全局链表 |
| `tcpip_thread`、`tcpip_mbox` | `lwip/src/api/tcpip.c:136`、`:61` | 有操作系统时执行协议栈的线程和它的消息队列 |

连接记录的定义（公共部分、三条队列、五个回调）：


lwip/src/include/lwip/tcp.h:212-219
```c
#define TCP_PCB_COMMON(type) \
  type *next; /* for the linked list */ \
  void *callback_arg; \
  TCP_PCB_EXTARGS \
  enum tcp_state state; /* TCP state */ \
  u8_t prio; \
  /* ports are in host byte order */ \
  u16_t local_port
```


lwip/src/include/lwip/tcp.h:338-344
```c
  struct tcp_seg *unsent;   /* Unsent (queued) segments. */
  struct tcp_seg *unacked;  /* Sent but unacknowledged segments. */
#if TCP_QUEUE_OOSEQ
  struct tcp_seg *ooseq;    /* Received out of sequence segments. */
#endif /* TCP_QUEUE_OOSEQ */

  struct pbuf *refused_data; /* Data previously received but not yet taken by upper layer */
```


lwip/src/include/lwip/tcp.h:354-360
```c
  tcp_recv_fn recv;
  /* Function to be called when a connection has been set up. */
  tcp_connected_fn connected;
  /* Function which is called periodically. */
  tcp_poll_fn poll;
  /* Function to be called whenever a fatal error occurs. */
  tcp_err_fn errf;
```

一个待发的段只是在 pbuf 外面包一层，自己不存数据：


lwip/src/include/lwip/priv/tcp_priv.h:250-253
```c
struct tcp_seg {
  struct tcp_seg *next;    /* used when putting segments on a queue */
  struct pbuf *p;          /* buffer containing data + TCP header */
  u16_t len;               /* the TCP length of this segment */
```

## 十二个零件逐个对

"和 Linux 比"用三种说法：一样、不一样、没有这样东西。

| 编号和零件 | 有没有 | 放在哪 | 怎么做的 | 和 Linux 比 | 硬条件 |
|---|---|---|---|---|---|
| 01 两个对象 | 只有一个对象；顺序接口里另有 `struct netconn` | `tcp_pcb`（`tcp.h:242`）；`netconn` 见 `api_msg.c:536-570` | 回调接口里程序手里就是连接记录指针；`tcp_close` 后记录由协议栈留着，状态机走完再释放（`tcp.c:340`） | 不一样：没有 fd、socket、sock 三层；close 后记录继续存在这一点一样 | C7·进程不一定在场：程序就是回调函数，和协议栈同生同死；留着记录发完数据没变 |
| 02 包找连接记录 | 有，线性链表 | `tcp_input`（`tcp_in.c:250-278`） | 逐条比两端地址和端口四个数，命中的挪到链表头 | 不一样：Linux 是全机哈希表 | C8·一台机器上很多程序：要分清包给谁没变，只是连接少，扫链表够用 |
| 03 包的容器 | 有 | `pbuf`（`pbuf.h:186`）、`tcp_seg`（`tcp_priv.h:250`） | 发的和留的是同一个 pbuf，在 `unsent`、`unacked` 两条队列间挪；pbuf 有引用计数，驱动还拿着时不重发 | 不一样：Linux 发的是 `skb_clone` 副本，底稿留在重发队列 | C1·发包带上指纹：留底稿一样，留法不同 |
| 04 三个入口 | 有，但同一时刻只有一个在跑 | 包 `tcp_input`、程序 `tcp_write` 等、定时器 `tcp_tmr`（`tcp.c:234`） | 无操作系统：主循环依次调；有操作系统：都在 `tcpip_thread`（`tcpip.c:136-160`） | 不一样：Linux 三个入口可在不同 CPU 上同时发生 | C7·进程不一定在场：包到时不用等程序，因为程序就在回调里；C8·一台机器上很多程序：没有"软中断最多收 300 个包"这类规矩，因为收包不跑在中断里 |
| 05 一把锁和待办队列 | 没有待办队列；有一把可选的全局锁 | `lock_tcpip_core`（`tcpip.c:65`，默认开，`opt.h:190`）；防重入 `tcp_input_pcb`（`tcp_out.c:1262`） | 回调接口只许在协议栈线程里调；其他线程发消息或拿全局锁；处理包时程序回调里的 `tcp_output` 直接返回 | 不一样：Linux 每条连接一把锁加待办队列 | C7·进程不一定在场：程序占着记录时包不能去改，要求还在，办法换成"轮流跑" |
| 06 握手排队 | 只有一处，且回调接口里没有 accept 队列 | 监听记录 `tcp_pcb_listen`（`tcp.h:223`）；握到一半的就是完整的 `tcp_pcb`，状态 SYN_RCVD | SYN 到就分配完整连接记录；握完立刻同步调 accept 回调；`TCP_LISTEN_BACKLOG` 默认关（`opt.h:1462`） | 不一样：没有两个队列，没有 syncookie | C8·一台机器上很多程序：防耗光资源靠池子上限和 20 秒超时（`tcp_priv.h:129`） |
| 07 重发的两条路 | 有 | 定时器 `tcp_slowtmr`（`tcp.c:1196`）；重复确认 `tcp_receive`（`tcp_in.c:1230-1254`） | 3 个重复确认只重发第一个没确认的段；超时则把整串没确认的段挪回待发队列重发 | 两条路一样；不一样：没有选择确认的处理、没有 RACK、没有超时前的试探 | C1·发包带上指纹、C3：没变（C3 的名字以第五篇的约束清单为准，这里没有逐条核对） |
| 08 拥塞窗口 | 有，不能换算法 | `cwnd`、`ssthresh`（`tcp.h:312-313`）；发之前比 `tcp_out.c:1266` | 起步 min(4 MSS, max(2 MSS, 4380 字节))；慢启动、拥塞避免、快速恢复写死在 `tcp_receive` | 一样：发前比在途和窗口；不一样：起步值、减法、不能换算法 | C5·路上容量没人报：没变 |
| 09 两个缓冲区 | 有，是编译常数 | `snd_buf`（`tcp.h:326`）初值 `TCP_SND_BUF`；接收窗口初值 `TCP_WND` | `tcp_write` 缓冲区不够直接返回 `ERR_MEM`，不睡；程序读完要自己调 `tcp_recved` 窗口才重新通告 | 不一样：Linux 的 write 会睡；全机上限由池子个数代替 | C4·对方能收多少只有对方知道：没变；C8·一台机器上很多程序：全机上限由池子大小隐含给出 |
| 10 连接身上的定时器 | 有，但共用一个全局滴答 | `tcp_tmr`（`tcp.c:234`）；连接上只有计数器 | 每 250 毫秒 `tcp_fasttmr`，每 500 毫秒 `tcp_slowtmr`，各自遍历所有连接 | 不一样：Linux 每条连接各种定时器各一个；lwIP 精度 500 毫秒 | C3、C4·对方能收多少只有对方知道：没变，精度粗得多 |
| 11 小包合并和延迟确认 | 有 | Nagle：`tcp_do_output_nagle`（`tcp_priv.h:100`）；延迟确认：`tcp_ack`（`tcp_priv.h:445`）、`tcp_fasttmr`（`tcp.c:1496`） | 经典 Nagle；延迟确认是第二个包就确认，否则最多等下一个 250 毫秒滴答 | 基本一样，细节不同：Linux 用 Minshall 版，延迟确认 40 到 200 毫秒 | C5·路上容量没人报：没变 |
| 12 网卡一侧的合并和拆分 | 没有这样东西 | 在 `lwip/src`、`lwip/doc` 按整词搜 `gso`、`tso`、`lro`、`gro` 无命中 | 每段最多一个 MSS；校验和可交给网卡（`NETIF_CHECKSUM_GEN_TCP`，`netif.h:143`） | 没有这样东西 | 不是八条硬条件，是机器变了；lwIP 的目标机器没有这个问题 |

### 01 两个对象

回调接口里程序用 `tcp_new` 拿到 `struct tcp_pcb *`，用 `tcp_arg`、`tcp_recv`、`tcp_sent`、`tcp_err`、`tcp_poll` 把自己的函数填进去（`tcp.h:411-421`）。用 netconn 或 socket 时另有 `struct netconn` 套在外面：`accept_function` 里 `netconn_alloc` 之后 `newconn->pcb.tcp = newpcb; setup_tcp(newconn)`（`api_msg.c:536-570`），它带着收包邮箱 `recvmbox` 和接受连接邮箱 `acceptmbox`；"netconn + tcp_pcb"相当于 Linux 的"socket + sock"，只存在于顺序接口里。

程序 close 以后：`tcp_close` 在 ESTABLISHED 状态发 FIN，状态改成 FIN_WAIT_1，连接记录留着。源码注释：


lwip/src/core/tcp.c:336-341
```c
 * Listening pcbs are freed and may not be referenced any more.
 * Connection pcbs are freed if not yet connected and may not be referenced
 * any more. If a connection is established (at least SYN received or in
 * a closing state), the connection is closed, and put in a closing state.
 * The pcb is then automatically freed in tcp_slowtmr(). It is therefore
 * unsafe to reference it.
```

没发完的数据不丢：`tcp_close_shutdown_fin` 里调 `tcp_output`，发不出去就置 `TF_CLOSEPEND`（`tcp.c:451`），由 `tcp_fasttmr` 稍后再试（`tcp.c:1503-1507`）。这和 Linux "close 以后连接记录留在内核里把数据发完"一样。一处不同：程序没把收到的数据读完就 close，lwIP 直接发 RST：


lwip/src/core/tcp.c:352-355
```c
  if (rst_on_unacked_data && ((pcb->state == ESTABLISHED) || (pcb->state == CLOSE_WAIT))) {
    if ((pcb->refused_data != NULL) || (pcb->rcv_wnd != TCP_WND_MAX(pcb))) {
      /* Not all data received by application, send RST to tell the remote
         side about this. */
```

"没读完"用 `rcv_wnd != TCP_WND_MAX` 判断，即程序调 `tcp_recved` 归还的窗口没凑齐。Linux 的 `__tcp_close` 里也有同类判断（`data_was_unread`，`linux/net/ipv4/tcp.c:3177`）。TIME_WAIT 时记录仍是完整的 `tcp_pcb`，挪到 `tcp_tw_pcbs`（`tcp_in.c:1033`、`:1051`、`:1061`），等 2×`TCP_MSL`（`TCP_MSL` 60000 毫秒，`tcp_priv.h:134`，共 120 秒）后在 `tcp_slowtmr` 里释放（`tcp.c:1449`）；Linux 是 `TCP_TIMEWAIT_LEN` 60 秒（`linux/include/net/tcp.h:142`）。

### 02 包找连接记录

没有哈希表：在 `tcp.c`、`tcp_in.c`、`tcp_out.c`、`tcp.h`、`tcp_priv.h`、`main_page.h` 里按整词搜 `hash`、`hashtable`、`hashed`，没有命中。找法是逐条比，比的仍是两端地址加端口四个数（外加可选的网卡编号）。命中后挪到链表头，注释写的理由是"利用 TCP 包到达的局部性"：


lwip/src/core/tcp_in.c:262-278
```c
    if (pcb->remote_port == tcphdr->src &&
        pcb->local_port == tcphdr->dest &&
        ip_addr_eq(&pcb->remote_ip, ip_current_src_addr()) &&
        ip_addr_eq(&pcb->local_ip, ip_current_dest_addr())) {
      /* Move this PCB to the front of the list so that subsequent
         lookups will be faster (we exploit locality in TCP segment
         arrivals). */
      LWIP_ASSERT("tcp_input: pcb->next != pcb (before cache)", pcb->next != pcb);
      if (prev != NULL) {
        prev->next = pcb->next;
        pcb->next = tcp_active_pcbs;
        tcp_active_pcbs = pcb;
      } else {
        TCP_STATS_INC(tcp.cachehit);
      }
      LWIP_ASSERT("tcp_input: pcb->next != pcb (after cache)", pcb->next != pcb);
      break;
```

没命中的包依次去 TIME_WAIT 链表（`tcp_in.c:286`）、监听链表（`:318`）找；都没有就回 RST（`tcp_in.c:575-582`）。连接多了会怎样：代码和文档里都没有一句话讲；从代码推，最坏要比对所有活动连接，复杂度和连接数成正比。默认 `MEMP_NUM_TCP_PCB` 只有 5（`opt.h:447`），默认配置下链表最长 5 条；调到几百几千时才会碰到，没有查到有人量过。统计里有 `tcp.cachehit`，记"命中链表头"的次数（`tcp_in.c:275`）。

Linux：全机一张哈希表，`__inet_lookup_established` 算 `slot = hash & ehash_mask`，沿 `head->chain` 找（`linux/net/ipv4/inet_hashtables.c:527`、`:541-545`），读的时候不加锁（第五篇 §6）。

### 03 包的容器

`struct pbuf` 的字段：`next`（链表）、`payload`、`tot_len`（本节加后面所有节的总长）、`len`、`type_internal`、`flags`、`ref`：


lwip/src/include/lwip/pbuf.h:186-191
```c
struct pbuf {
  /** next pbuf in singly linked pbuf chain */
  struct pbuf *next;

  /** pointer to the actual data in the buffer */
  void *payload;
```


lwip/src/include/lwip/pbuf.h:213-218
```c
  /**
   * the reference count always equals the number of pointers
   * that refer to this pbuf. This can be pointers from an application,
   * the stack itself, or pbuf->next pointers from a chain.
   */
  LWIP_PBUF_REF_T ref;
```

四种：`PBUF_RAM`（数据和头在同一块堆内存，发送用）、`PBUF_ROM`（数据在只读存储）、`PBUF_REF`（数据由程序持有）、`PBUF_POOL`（固定大小池子，收包用，可串成链）（`pbuf.h:150-167` 的注释）。注释有一句专门对 TCP 说的：发送不要用 PBUF_POOL，池子被 TCP 待发队列占满就收不到确认了（`pbuf.h:162-166`）。

重发时底稿怎么留：不另存底稿。同一个 `tcp_seg` 和它指向的同一个 pbuf，先在 `unsent`，发出去挪到 `unacked`，被确认才释放。发的时候在 pbuf 前面原地写 TCP 头（`tcp_out.c:1561`），直接交给 IP 层（`tcp_out.c:1611`），没有副本。由此多一个问题：网卡驱动若把这个 pbuf 排进自己的发送队列、还没真发走，就不能重发。lwIP 用引用计数判断：


lwip/src/core/tcp_out.c:1440-1446
```c
  /* We only need to check the first pbuf here:
     If a pbuf is queued for transmission, a driver calls pbuf_ref(),
     which only changes the ref count of the first pbuf */
  if (seg->p->ref != 1) {
    /* other reference found */
    return 1;
  }
```

规矩是驱动排队时调 `pbuf_ref` 把计数加一；重发的两个入口 `tcp_rexmit_rto_prepare`（`tcp_out.c:1635`）、`tcp_rexmit`（`tcp_out.c:1728`）都先查，忙就放弃这次重发。Linux 在 `__tcp_transmit_skb` 里发之前 `skb_clone`，底稿不动（已被克隆过的用 `pskb_copy`，`linux/net/ipv4/tcp_output.c:1536-1539`）。收方向乱序段存进 `ooseq` 用 `tcp_seg_copy`，只复制 `tcp_seg` 小结构，pbuf 加引用计数（`tcp.c:1666-1680`）。`tcp_write` 还让程序选拷贝或只引用：不给 `TCP_WRITE_FLAG_COPY` 就不拷贝，数据在被确认前必须不变（`tcp_out.c:364-368`）；Linux 的 write 总是拷进内核。

### 04 三个入口

无操作系统：文档要求程序自己在主循环里调，且中断里不许调。示例里中断函数只把帧拷进 pbuf、放进程序自己的队列，主循环再取出交给 lwIP，并周期调 `sys_check_timeouts`：


lwip/doc/doxygen/main_page.h:161-165
```c
 * 2) Run lwIP in a mainloop. There is example code here: @ref lwip_nosys.
 *    lwIP is _ONLY_ called from mainloop callstacks here. The ethernet IRQ
 *    has to put received telegrams into a queue which is polled in the
 *    mainloop. Ensure lwIP is _NEVER_ called from an interrupt, e.g.
 *    some SPI IRQ wants to forward data to udp_send() or tcp_write()!
```


lwip/doc/NO_SYS_SampleCode.c:9-17
```c
  if(p != NULL) {
    /* Copy ethernet frame into pbuf */
    pbuf_take(p, eth_data, eth_data_count);

    /* Put in a queue which is processed in main loop */
    if(!queue_try_put(&queue, p)) {
      /* queue is full -> packet loss */
      pbuf_free(p);
    }
```


lwip/doc/NO_SYS_SampleCode.c:111-117
```c
      if(netif.input(p, &netif) != ERR_OK) {
        pbuf_free(p);
      }
    }

    /* Cyclic lwIP timers check */
    sys_check_timeouts();
```

"队列满了就丢包"是示例自己的规矩，位置相当于 Linux 软中断前每 CPU 的收包队列（第五篇 §8：`max_backlog` 初值 1000）；区别是 lwIP 的队列在程序里，长度由程序定。

回调怎么调到程序：`tcp_input` 找到连接记录后，先用全局变量记下"正在处理哪条连接"，跑状态机，再依次调回调：



lwip/src/core/tcp_in.c:500-501
```c
          /* Notify application that data has been received. */
          TCP_EVENT_RECV(pcb, recv_data, ERR_OK, err);
```

宏展开就是一次函数指针调用：


lwip/src/include/lwip/priv/tcp_priv.h:200-201
```c
    if((pcb)->recv != NULL) {                                  \
      (ret) = (pcb)->recv((pcb)->callback_arg,(pcb),(p),(err));\
```

调用链：驱动调 `netif->input`，进 `ip4_input`（`ip4.c:460`），到 `tcp_input`（`ip4.c:750`），再 `tcp_process`、`tcp_receive`，最后 `TCP_EVENT_RECV`（`tcp_in.c:501`）调到程序的函数。包到达时程序的代码就在这条调用栈上。文档因此强调回调接口的程序不许阻塞（`main_page.h:37-39`）。其余回调：数据被确认 `TCP_EVENT_SENT`（`tcp_in.c:468`）；对方 FIN 用 `p == NULL` 再调一次 recv 回调（`tcp_priv.h:207-216`，`tcp_in.c:541`）；对方 RST 调 `TCP_EVENT_ERR` 且连接记录此时已释放（`tcp_in.c:442-449`；`tcp.h:113`）；周期调 `poll`（`tcp.c:1428`）。

有操作系统：`tcpip_thread` 是一个无限循环，等消息、处理消息，等的时候顺便处理定时器：


lwip/src/api/tcpip.c:148-158
```c
  while (1) {                          /* MAIN Loop */
    LWIP_TCPIP_THREAD_ALIVE();
    /* wait for a message, timeouts are processed while waiting */
    tcpip_mbox_fetch(&tcpip_mbox, (void **)&msg);
    if (msg == NULL) {
      LWIP_DEBUGF(TCPIP_DEBUG, ("tcpip_thread: invalid message: NULL\n"));
      LWIP_ASSERT("tcpip_thread: invalid message", 0);
      continue;
    }
    tcpip_thread_handle_msg(msg);
  }
```

消息有四类：收到的包（`TCPIP_MSG_INPKT`）、其他线程请求执行的 API 函数、定时器增删、要在这个线程里执行的回调（`tcpip.c:165-225`）。驱动用 `tcpip_input` 把包放进消息队列（`tcpip.c:297`、`:254`）；消息池或队列满就返回 `ERR_MEM`，包丢了（`tcpip.c:268-279`）。队列大小 `TCPIP_MBOX_SIZE` 默认 0，要使用者填（`opt.h:1864`）；消息池 `MEMP_NUM_TCPIP_MSG_INPKT` 默认 8（`opt.h:570`）。顺序接口的程序在别的线程，调用要么变成发给 `tcpip_thread` 的消息、调用者睡在信号量上，要么（`LWIP_TCPIP_CORE_LOCKING` 默认 1，`opt.h:190`）调用者自己拿全局锁、在自己的线程里直接跑协议栈函数：


lwip/src/api/tcpip.c:453-458
```c
#if LWIP_TCPIP_CORE_LOCKING
  LWIP_UNUSED_ARG(sem);
  LOCK_TCPIP_CORE();
  fn(apimsg);
  UNLOCK_TCPIP_CORE();
  return ERR_OK;
```

消息方式下协议栈代码只在 `tcpip_thread` 里跑；锁方式下可能在任何拿到锁的线程里跑，但同一时刻仍只有一个。收数据在顺序接口里：`tcpip_thread` 调到 `recv_tcp` 回调，它把 pbuf 放进 `recvmbox`，程序线程再取：


邮箱满了返回 `ERR_MEM`，pbuf 之后由 `tcp_fasttmr` 再交一次（见第 05 节）。程序读完调 `tcp_recved` 归还窗口（`lwip_netconn_do_recv`，`api_msg.c:1593-1610`）。

Linux 对照（第五篇 §8）：三个入口是系统调用、收包软中断、定时器，可在不同 CPU 上同时发生；软中断一次最多收 300 个包或 2 毫秒。

### 05 一把锁和待办队列

没有每条连接的锁，没有待办队列。保证不会两处同时改一条连接的办法有三层。

第一层，文档规定回调接口的函数只能在协议栈线程里调，别的线程只能用顺序接口或 socket 接口：


lwip/doc/doxygen/main_page.h:327-333
```c
 * approach was chosen: there is one main thread running the lwIP core
 * (also known as the "tcpip_thread"). When running in a multithreaded
 * environment, raw API functions MUST only be called from the core thread
 * since raw API functions are not protected from concurrent access (aside
 * from pbuf- and memory management functions). Application threads using
 * the sequential- or socket API communicate with this main thread through
 * message passing.
```

同一节列了其他线程能调的头文件，并说顺序接口和 socket 接口对核心线程线程安全，但对一个控制块不可重入，一个 TCP 控制块不能被多个线程共用而不自己加锁（`main_page.h:335-355`）。

第二层，全局锁。`LWIP_TCPIP_CORE_LOCKING` 默认 1，创建一个全局互斥量，协议栈线程干活时持有，使用者也可以用 `LOCK_TCPIP_CORE()` 拿它，在自己的线程里调回调接口的函数（`opt.h:182-190`，`main_page.h:183-186`）。检查靠 `LWIP_ASSERT_CORE_LOCKED()`，写在几乎每个入口的第一行（如 `tcp_output`、`tcp_alloc`）；默认是空宏，要使用者实现才能报错（`opt.h:227`）。

第三层，防重入。协议栈处理一个包时会调程序的回调，回调里程序可能调 `tcp_write` 和 `tcp_output`；这时真发包就会和刚收的包的处理交叉。办法是用全局变量 `tcp_input_pcb` 记下正在处理哪条连接，`tcp_output` 发现是这条就直接返回，等包处理完统一发：


lwip/src/core/tcp_out.c:1262-1264
```c
  if (tcp_input_pcb == pcb) {
    return ERR_OK;
  }
```

`tcp_input` 处理完自己调 `tcp_output(pcb)` 补上（`tcp_in.c:552-553`）。这和 Linux "程序占着记录时，到的包先放待办队列，放锁时补做"是同一个问题的反面：Linux 是程序占着、包等；lwIP 是包在处理、程序的发送等。

最像待办队列的是 `refused_data`，只有一个槽。程序的收包回调返回非 OK（表示现在收不了），协议栈把这包存进 `refused_data`：


lwip/src/core/tcp_in.c:511-519
```c
          /* If the upper layer can't receive this data, store it */
          if (err != ERR_OK) {
#if TCP_QUEUE_OOSEQ && LWIP_WND_SCALE
            if (rest != NULL) {
              pbuf_cat(recv_data, rest);
            }
#endif /* TCP_QUEUE_OOSEQ && LWIP_WND_SCALE */
            pcb->refused_data = recv_data;
            LWIP_DEBUGF(TCP_INPUT_DEBUG, ("tcp_input: keep incoming packet, because pcb is \"full\"\n"));
```

之后这条连接再来带数据的包直接丢掉，通告窗口为 0 时回一个确认当作对零窗口探测的回应（`tcp_in.c:422-436`）；每 250 毫秒 `tcp_fasttmr` 再把存着的这包交给程序一次（`tcp.c:1512-1520`）。上限是一包，不是 Linux 待办队列那样的字节上限（第五篇 §9：由 `sk_rcvbuf` 和 `sk_sndbuf` 算出）。

Linux：软中断里先拿连接记录的自旋锁，再看程序有没有占着，占着就进待办队列：


linux/net/ipv4/tcp_ipv4.c:2318-2324
```c
	if (!sock_owned_by_user(sk)) {
		ret = tcp_v4_do_rcv(sk, skb);
	} else {
		if (tcp_add_backlog(sk, skb, &drop_reason))
			goto discard_and_relse;
	}
	bh_unlock_sock(sk);
```

### 06 握手时排队的两个地方

监听记录是单独的、小得多的结构 `tcp_pcb_listen`（`tcp.h:223-238`：地址、端口、状态、accept 回调、backlog 两个字段）。收到 SYN 时没有"握到一半的小对象"，直接从 `MEMP_TCP_PCB` 池子里分配完整的 `tcp_pcb`，状态 SYN_RCVD，进 `tcp_active_pcbs`，发 SYN-ACK（`tcp_in.c:659-720`）。分配失败时注释写得明白：什么都不做，指望对方重发 SYN，到时也许有内存了：


lwip/src/core/tcp_in.c:659-662
```c
    npcb = tcp_alloc(pcb->prio);
    /* If a new PCB could not be created (probably due to lack of memory),
       we don't do anything, but rely on the sender will retransmit the
       SYN at a time when we have more memory available. */
```

没有 syncookie：在 `lwip/src/core`、`api`、`include` 里按整词搜 `cookie`、`syncookie`，只命中 DHCP 和 PPPoE 的 cookie 字段，与 TCP 握手无关。防假地址只剩两样：这条记录最多留 20 秒，`tcp_slowtmr` 里清掉（`TCP_SYN_RCVD_TIMEOUT 20000`，`tcp_priv.h:129`；检查 `tcp.c:1366-1372`）；池子大小本身就是上限。

握完以后：最后一个 ACK 到达，`tcp_process` 在 SYN_RCVD 状态直接调监听记录上登记的 accept 回调，没有队列：


lwip/src/core/tcp_in.c:975-977
```c
            tcp_backlog_accepted(pcb);
            /* Call the accept function. */
            TCP_EVENT_ACCEPT(pcb->listener, pcb, pcb->callback_arg, ERR_OK, err);
```

回调返回非 OK 则连接被 abort（`tcp_in.c:979-987`）。回调接口里没有"握完了等 accept 的队列"，accept 回调是同步调的。顺序接口补出了这个队列：`accept_function` 创建 `netconn` 放进监听 netconn 的 `acceptmbox`（`api_msg.c:579`），邮箱满了返回 `ERR_MEM`，清掉回调引用，`tcp_process` 把连接 abort（`api_msg.c:579-595`）。邮箱大小 `DEFAULT_ACCEPTMBOX_SIZE` 默认 0，要使用者填（`opt.h:1958`）。

backlog：`TCP_LISTEN_BACKLOG` 默认 0（关）；打开后 SYN 到达先查：


lwip/src/core/tcp_in.c:654-657
```c
    if (pcb->accepts_pending >= pcb->backlog) {
      LWIP_DEBUGF(TCP_DEBUG, ("tcp_listen_input: listen backlog exceeded for port %"U16_F"\n", tcphdr->dest));
      return;
    }
```

分配记录后计数加一并置 `TF_BACKLOGPEND`（`tcp_in.c:671-674`），accept 回调调用前减一（`tcp_in.c:975`），程序要延迟接受时用 `tcp_backlog_delayed` 加回（`tcp.c:294-305`）。所以 lwIP 的计数是"握到一半的加握完了还没被程序接受的"之和，一个数一个上限；`backlog` 是 `u8_t`，最大 255（`opt.h:1471`）。Linux（第五篇 §10）是两个队列各一个上限，都取自 listen 的参数，握到一半的太多时改用 syncookie。

### 07 重发的两条路

两条路：定时器超时、三个重复确认。没有选择确认的处理（证据见"躲不掉的几样"）。

定时器在 `tcp_slowtmr`：每个滴答给 `rtime` 加一，到 `rto` 就重发，同时算退避、减窗口：


lwip/src/core/tcp.c:1291-1293
```c
              u8_t backoff_idx = LWIP_MIN(pcb->nrtx, sizeof(tcp_backoff) - 1);
              int calc_rto = ((pcb->sa >> 3) + pcb->sv) << tcp_backoff[backoff_idx];
              pcb->rto = (s16_t)LWIP_MIN(calc_rto, 0x7FFF);
```


lwip/src/core/tcp.c:1300-1305
```c
            eff_wnd = LWIP_MIN(pcb->cwnd, pcb->snd_wnd);
            pcb->ssthresh = eff_wnd >> 1;
            if (pcb->ssthresh < (tcpwnd_size_t)(pcb->mss << 1)) {
              pcb->ssthresh = (tcpwnd_size_t)(pcb->mss << 1);
            }
            pcb->cwnd = pcb->mss;
```

调用链：`tcp_tmr`（`tcp.c:234`）每 250 毫秒调一次，每两次调一次 `tcp_slowtmr`（`tcp.c:242`）；其中 `tcp_rexmit_rto_prepare`（`tcp_out.c:1635`）把 `unacked` 整串接到 `unsent` 前面，打上 `TF_RTO`，记下 `rto_end`，并且不再取 RTT 样本：


lwip/src/core/tcp_out.c:1668-1673
```c
  pcb->unsent = pcb->unacked;
  /* unacked queue is now empty */
  pcb->unacked = NULL;

  /* Mark RTO in-progress */
  tcp_set_flags(pcb, TF_RTO);
```

然后 `tcp_rexmit_rto_commit`（`tcp_out.c:1690`）`nrtx` 加一、调 `tcp_output` 从 `unsent` 开头按窗口重发。窗口此时已是 1 个 MSS，所以先发一个，确认回来再慢启动涨。

重复确认在 `tcp_receive`：五个条件（不是新确认、没有数据、窗口没变、有没确认的数据、确认号等于最高确认号）都满足才算一个，第 3 个起触发 `tcp_rexmit_fast`：


lwip/src/core/tcp_in.c:1243-1249
```c
              if (pcb->dupacks > 3) {
                /* Inflate the congestion window */
                TCP_WND_INC(pcb->cwnd, pcb->mss);
              }
              if (pcb->dupacks >= 3) {
                /* Do fast retransmit (checked via TF_INFR, not via dupacks count) */
                tcp_rexmit_fast(pcb);
```

`tcp_rexmit_fast` 只把第一个没确认的段挪回 `unsent`，`ssthresh` 取 `min(cwnd, snd_wnd)/2`（下限 2 个 MSS），`cwnd = ssthresh + 3 个 MSS`，置 `TF_INFR`：


lwip/src/core/tcp_out.c:1799-1801
```c
      /* Set ssthresh to half of the minimum of the current
       * cwnd and the advertised window */
      pcb->ssthresh = LWIP_MIN(pcb->cwnd, pcb->snd_wnd) / 2;
```


lwip/src/core/tcp_out.c:1812-1813
```c
      pcb->cwnd = pcb->ssthresh + 3 * pcb->mss;
      tcp_set_flags(pcb, TF_INFR);
```

新数据被确认时退出快速恢复，`cwnd = ssthresh`（`tcp_in.c:1262-1265`）。重发的段序号不变，和 Linux 一样。Linux（第五篇 §11）：判丢有两把尺，按个数（`reordering` 初值 3，`linux/net/ipv4/tcp_ipv4.c:3526`）和按时间（RACK），超时前有试探（TLP）；账本是每个包上的 `TCPCB_LOST` 标记，重发被标丢的那些包，不是整串。（RACK、TLP、`TCPCB_LOST` 这几处没有在 `linux/` 里逐行核对，以第五篇正文为准。）

### 08 拥塞窗口

窗口是连接记录里的 `cwnd`、`ssthresh`，单位字节（Linux 单位是包）。发之前取 `min(snd_wnd, cwnd)` 当上限：


lwip/src/core/tcp_out.c:1266-1267
```c
  wnd = LWIP_MIN(pcb->snd_wnd, pcb->cwnd);

```

起步：握手完成时设成


lwip/src/core/tcp_in.c:68-69
```c
/** Initial CWND calculation as defined RFC 2581 */
#define LWIP_TCP_CALC_INITIAL_CWND(mss) ((tcpwnd_size_t)LWIP_MIN((4U * (mss)), LWIP_MAX((2U * (mss)), 4380U)))
```

默认 `TCP_MSS = 536`（`opt.h:1353`）时算式 min(4×536, max(2×536, 4380)) = min(2144, 4380) = 2144 字节，4 个 MSS；MSS 1460 时 min(5840, 4380) = 4380 字节，约 3 个 MSS。创建记录时 `cwnd = 1`（`tcp.c:1909`），握手期间不发数据所以无关。Linux 7.0 初值 10 个包（`linux/include/net/tcp.h:271`）。

怎么涨：窗口低于 `ssthresh` 时慢启动，每个确认最多加 2 个 MSS（RTO 之后限 1 个），依据 RFC 3465；高于时拥塞避免，累计确认字节数达到一个窗口才加 1 个 MSS：


lwip/src/core/tcp_in.c:1287-1290
```c
          u8_t num_seg = (pcb->flags & TF_RTO) ? 1 : 2;
          /* RFC 3465, section 2.2 Slow Start */
          increase = LWIP_MIN(acked, (tcpwnd_size_t)(num_seg * pcb->mss));
          TCP_WND_INC(pcb->cwnd, increase);
```


丢包怎么减：超时见第 07 节（`ssthresh` 取一半，下限 2 个 MSS，`cwnd` 设成 1 个 MSS，`tcp.c:1299-1305`）；快速重发 `ssthresh` 取一半，`cwnd = ssthresh + 3 MSS`（`tcp_out.c:1801-1812`）。不能换算法：在 `tcp*.c`、`tcp.h`、`tcp_priv.h` 里搜 `ca_ops`、`congestion_control`、`CONGESTION` 无命中。

Linux：cubic 丢包后窗口减到 `max(cwnd × 717/1024, 2)`，约 0.7（`linux/net/ipv4/tcp_cubic.c:50`、`:355`）；超时时 `tcp_enter_loss` 把窗口设成"在途包数加 1"（`linux/net/ipv4/tcp_input.c:2573`）；算法可换，具体默认哪个见待核。

### 09 两个缓冲区

发送缓冲区：`snd_buf` 创建时设成 `TCP_SND_BUF`，默认 2 个 MSS 即 1072 字节（`opt.h:1383`，`tcp.c:1896`）。`tcp_write` 写入前检查，数据比剩余空间大就返回 `ERR_MEM`，另有按 pbuf 个数的上限 `TCP_SND_QUEUELEN`（默认 8）：


lwip/src/core/tcp_out.c:324-328
```c
  if (len > pcb->snd_buf) {
    LWIP_DEBUGF(TCP_OUTPUT_DEBUG | LWIP_DBG_LEVEL_SEVERE, ("tcp_write: too much data (len=%"U16_F" > snd_buf=%"TCPWNDSIZE_F")\n",
                len, pcb->snd_buf));
    tcp_set_flags(pcb, TF_NAGLEMEMERR);
    return ERR_MEM;
```


接收窗口初值 `TCP_WND`，默认 4 个 MSS 即 2144 字节（`opt.h:1299`）；窗口缩放默认关，最大 65535（`opt.h:1538`）。程序读完数据必须自己调 `tcp_recved`，窗口才增加，增加量够大才主动发窗口更新：


门槛 `TCP_WND_UPDATE_THRESHOLD = min(TCP_WND/4, 4×MSS)`，默认 min(536, 2144) = 536 字节（`opt.h:1507`）。Linux 的接收窗口随缓冲区自动调大（第五篇 §13），lwIP 的 `TCP_WND` 是固定的编译常数。

写不下怎么办：回调接口里 `tcp_write` 返回 `ERR_MEM`，程序自己等 `sent` 回调再写。顺序接口里 `lwip_netconn_do_writemore` 替程序做：阻塞的把剩余数据挂在连接上，在 `sent_tcp` 回调里继续写（`api_msg.c:401-420`、`:1644-1700`），非阻塞的返回 `ERR_WOULDBLOCK`。Linux 的 write 睡在 `sk_stream_wait_memory` 上，回调接口做不到，因为睡了协议栈就停了。Linux 对照：`sk_sndbuf` 初值 `tcp_wmem[1] = 16384`（`linux/net/ipv4/tcp.c:5348`），接收缓冲区初值 131072（`tcp.c:5352`），另有全机 `tcp_mem`。

### 10 连接身上的定时器

连接记录里只有计数器：`rtime`、`persist_cnt`、`persist_backoff`、`persist_probe`、`keep_idle`、`tmr`、`polltmr`（`tcp.h:278-295`、`:369-380`）。全局只有一个定时器，每 250 毫秒调一次 `tcp_tmr`：


lwip/src/core/tcp.c:236-243
```c
  /* Call tcp_fasttmr() every 250 ms */
  tcp_fasttmr();

  if (++tcp_timer & 1) {
    /* Call tcp_slowtmr() every 500 ms, i.e., every other timer
       tcp_tmr() is called. */
    tcp_slowtmr();
  }
```

`tcp_fasttmr` 每 250 毫秒扫所有活动连接：发延迟的确认、补发 FIN、把被拒收的数据再交给程序（`tcp.c:1483-1520`）。`tcp_slowtmr` 每 500 毫秒扫一遍：重发、零窗口询问、保活、各状态超时清理、调程序的 poll 回调（`tcp.c:1196-1470`），再扫 TIME_WAIT 链表。间隔 `TCP_TMR_INTERVAL` 250 毫秒、`TCP_SLOW_INTERVAL` 500 毫秒（`tcp_priv.h:117-126`）；RTT 的单位也是 500 毫秒一格（`tcp.h:300` 注释）。这个全局定时器只在有连接时运行：


保活默认关（`LWIP_TCP_KEEPALIVE` 默认 0，`opt.h:2078`）；默认 7200000 毫秒空闲、75000 毫秒间隔、9 次（`tcp_priv.h:139-147`），和 Linux 的默认一样，都来自 RFC 1122。

零窗口询问：对方窗口为 0 且无在途数据时 `tcp_output` 启动 persist 计时：


`tcp_slowtmr` 按表退避，每隔 3、6、12、24、48、96、120 个慢滴答发一次 1 字节探测，即 1.5、3、6、12、24、48、60 秒（`tcp.c:166`、`:1239-1263`）；探测满 `TCP_MAXRTX`（12）次就杀连接：


探测内容是待发队列头的 1 个字节（`tcp_zero_window_probe`，`tcp_out.c:2186-2250`）。Linux：探测和重发共用一个定时器（`ICSK_TIME_PROBE0`），间隔 `max(rto, 200 毫秒)` 左移退避，上限 `TCP_RTO_MAX` 120 秒（`linux/include/net/tcp.h:1588-1603`）。

### 11 小包合并和延迟确认

Nagle：宏 `tcp_do_output_nagle`，满足一条就发：没有没确认的数据；设了 `TF_NODELAY`；唯一待发段已满一个 MSS 或待发段不止一个；处于快速重发；发送缓冲区满。


lwip/src/include/lwip/priv/tcp_priv.h:100-105
```c
#define tcp_do_output_nagle(tpcb) ((((tpcb)->unacked == NULL) || \
                            ((tpcb)->flags & (TF_NODELAY | TF_INFR)) || \
                            (((tpcb)->unsent != NULL) && (((tpcb)->unsent->next != NULL) || \
                              ((tpcb)->unsent->len >= (tpcb)->mss))) || \
                            ((tcp_sndbuf(tpcb) == 0) || (tcp_sndqueuelen(tpcb) >= TCP_SND_QUEUELEN)) \
                            ) ? 1 : 0)
```

这是经典 Nagle（只要有一个没确认的包就等）。Linux 7.0 用 Minshall 版：只有"最近发的小包还没被确认"才等（`tcp_minshall_check`，`linux/net/ipv4/tcp_output.c:2185-2189`）：


linux/net/ipv4/tcp_output.c:2213-2219
```c
static bool tcp_nagle_check(bool partial, const struct tcp_sock *tp,
			    int nonagle)
{
	return partial &&
		((nonagle & TCP_NAGLE_CORK) ||
		 (!nonagle && tp->packets_out && tcp_minshall_check(tp)));
}
```

窄的区别：先发大包再发小包，Linux 不等，lwIP 在大包没确认时要等。lwIP 的 `tcp_write` 本身"不立刻发，等更多数据一起发，要发请调 `tcp_output`"（`tcp_out.c:355` 的注释），攒的动作在 `tcp_write` 和 `tcp_output` 之间，由程序决定何时调。

延迟确认：`tcp_ack` 宏，`TF_ACK_DELAY` 已置（上一个包还没确认）就改成立刻确认，没置就先置上，等 `tcp_fasttmr` 到点发：


lwip/src/include/lwip/priv/tcp_priv.h:447-453
```c
    if((pcb)->flags & TF_ACK_DELAY) {              \
      tcp_clear_flags(pcb, TF_ACK_DELAY);          \
      tcp_ack_now(pcb);                            \
    }                                              \
    else {                                         \
      tcp_set_flags(pcb, TF_ACK_DELAY);            \
    }                                              \
```


lwip/src/core/tcp.c:1496-1502
```c
      /* send delayed ACKs */
      if (pcb->flags & TF_ACK_DELAY) {
        LWIP_DEBUGF(TCP_DEBUG, ("tcp_fasttmr: delayed ACK\n"));
        tcp_ack_now(pcb);
        tcp_output(pcb);
        tcp_clear_flags(pcb, TF_ACK_DELAY | TF_ACK_NOW);
      }
```

效果是每两个包确认一次，否则最多等下一个 250 毫秒滴答；收到按序数据后调 `tcp_ack`（`tcp_in.c:1660`）。Linux：收到超过一个满包且窗口右沿够远，或处于快速确认模式（开头 `TCP_MAX_QUICKACKS` 16 个，`tcp.h:99`）时立刻确认，否则延迟，延迟 `TCP_DELACK_MIN = HZ/25`（40 毫秒）到 `TCP_DELACK_MAX = HZ/5`（200 毫秒）（`linux/include/net/tcp.h:152-157`）。

### 12 网卡一侧的合并和拆分

没有这样东西。搜法：在 `lwip/src`、`lwip/doc` 下按整词不分大小写搜 `gso`、`tso`、`lro`、`gro`，无命中。结构证据：`tcp_write` 把数据按一个 MSS 切成段（`mss_local`，`tcp_out.c:420`），`tcp_output_segment` 每次发一个段、一次 `ip_output_if`（`tcp_out.c:1611`），往下交的单位最大一个 MSS；收时每个包单独走 `tcp_input`，没有先合并再上交的步骤。与网卡有关的只有校验和：可按网卡关掉让硬件算（`netif.h:143`）。Linux 7.0 攒几十个包成大容器往下走（第五篇 §16）。

## 做法明显不同的几样

### 一 01 两个对象和 04 三个入口：协议栈和程序在同一个线程里

做法和调用链见第 04 节：驱动调 `netif->input`，经 `ip4_input`、`tcp_input`、`tcp_process`、`tcp_receive`，最后 `TCP_EVENT_RECV`（`tcp_in.c:501`）调到程序登记的函数。程序关掉连接以后连接记录怎么办见第 01 节：`tcp_close` 发 FIN、留着记录，由状态机和定时器释放（`tcp.c:340`）；netconn 层在 `tcp_close` 之前先把五个回调清成 NULL，免得回调里再引用已经释放的记录（`api_msg.c:959-974`）。有操作系统时 `tcpip_thread` 和消息队列的关系见第 04 节：队列里放收到的包、别的线程请求执行的函数、定时器增删和要在这个线程里执行的回调，线程取一条执行一条，空闲时睡到下一个定时器到点。

为什么 Linux 不能这么做、lwIP 为什么能。Linux 里程序是用户态进程，可能被暂停、杀掉、睡着（C7·进程不一定在场），所以包到时不能等程序，连接记录也不能放在程序里。lwIP 的回调接口里 C7·进程不一定在场 这一条不成立：程序就是一组回调函数，没有"不在场的程序"，包到了就地调函数；代价是程序挂死等于整个协议栈停。C8·一台机器上很多程序 在设备上也弱得多：设备上只有一个（或几个按回调规矩写的）程序，不需要内核仲裁。有操作系统时顺序接口的程序在别的线程里，C7·进程不一定在场 回来一半：程序线程被暂停不影响协议栈线程，连接记录在协议栈那一边。

代价：回调不能阻塞，一个回调做慢事整个协议栈和所有连接都停（`main_page.h:37-39`）；不能在中断里调（`main_page.h:161-165`）；编程难（`main_page.h:22-24`）；顺序接口要多一个线程和消息队列，开销更大（`main_page.h:17-19`）。公开的测量没有查到。

### 二 05 一把锁和待办队列

做法见第 05 节：规定回调接口只在协议栈线程里调；全局一把锁（默认开）；处理包时程序回调里的发送推迟（`tcp_input_pcb`）；没有待办队列，只有一个 `refused_data` 槽。

Linux 为什么不能：收包在软中断里，可在多个 CPU 上同时发生，程序的系统调用也在多个 CPU 上同时跑；整个协议栈一把锁，连接数多时吞吐被锁限制，所以锁分到每条连接上，程序占着时包进待办队列（C8·一台机器上很多程序）。lwIP 为什么能：目标设备通常一个核，连接少（默认池子里只有 5 条活动连接，`opt.h:447`），整个协议栈串行不成为瓶颈。

代价：全局锁持有期间别的线程要用协议栈都得等；`opt.h:186-190` 的注释对系统互斥量提了要求。公开的测量没有查到。

### 三 02 包找连接记录

做法见第 02 节：链表线性扫描，命中的挪到链表头。Linux 为什么不能：Linux 服务器上连接数以万计，每个包线性扫的代价和连接数成正比，所以用哈希表（C8·一台机器上很多程序，要从很多连接里很快分出是哪一条）。lwIP 为什么能：连接少，默认最多 5 条活动连接（`opt.h:447`），扫链表比维护哈希表便宜，代码和内存都省。

代价：连接多了线性变慢；"挪到链表头"只对有局部性的负载有用，注释自己说它靠局部性（`tcp_in.c:266-268`）。代码和文档里都没有写这件事，没有查到相关测量。

### 四 09 两个缓冲区和内存：编译时定死大小的池子

lwIP 的内存分两种：固定大小的池子（`memp`）和一块堆（`mem`）。池子的种类列在 `memp_std.h`，每种有个数和元素大小，编译时就算好总大小：


lwip/src/include/lwip/priv/memp_std.h:50-52
```c
LWIP_MEMPOOL(TCP_PCB,        MEMP_NUM_TCP_PCB,         sizeof(struct tcp_pcb),        "TCP_PCB")
LWIP_MEMPOOL(TCP_PCB_LISTEN, MEMP_NUM_TCP_PCB_LISTEN,  sizeof(struct tcp_pcb_listen), "TCP_PCB_LISTEN")
LWIP_MEMPOOL(TCP_SEG,        MEMP_NUM_TCP_SEG,         sizeof(struct tcp_seg),        "TCP_SEG")
```

默认值，都来自 `lwip/src/include/lwip/opt.h`：

| 配置项 | 默认值 | 行号 | 含义 |
|---|---|---|---|
| `MEMP_NUM_TCP_PCB` | 5 | `opt.h:447` | 同时活动的 TCP 连接记录个数（不含监听） |
| `MEMP_NUM_TCP_PCB_LISTEN` | 8 | `opt.h:455` | 监听记录个数 |
| `MEMP_NUM_TCP_SEG` | 16 | `opt.h:463` | 同时排在队列里的 TCP 段个数（所有连接合计） |
| `PBUF_POOL_SIZE` | 16 | `opt.h:593` | 收包用的 pbuf 池里的个数 |
| `MEM_SIZE` | 1600 | `opt.h:308` | 堆的字节数，发送用的 `PBUF_RAM` 从这里取 |
| `TCP_MSS` | 536 | `opt.h:1353` | 最大段长 |
| `TCP_WND` | 4×TCP_MSS = 2144 | `opt.h:1299` | 接收窗口 |
| `TCP_SND_BUF` | 2×TCP_MSS = 1072 | `opt.h:1383` | 每条连接的发送缓冲区 |
| `TCP_SND_QUEUELEN` | (4×1072 + 535)/536 = 4823/536，整数除法 = 8 | `opt.h:1391` | 每条连接最多排的 pbuf 个数 |
| `TCP_SNDLOWAT` | min(max(1072/2, 2×536+1), 1072−1) = min(1073, 1071) = 1071 | `opt.h:1400` | select 认为可写所需的剩余发送空间 |
| `TCP_OOSEQ_MAX_BYTES`、`TCP_OOSEQ_MAX_PBUFS` | 0，表示不限 | `opt.h:1418`、`:1441` | 乱序队列的上限，默认没有 |
| `TCP_LISTEN_BACKLOG` | 0（关） | `opt.h:1462` | 握手排队上限 |
| `LWIP_TCP_SACK_OUT`、`LWIP_WND_SCALE`、`LWIP_TCP_TIMESTAMPS` | 都是 0（关） | `opt.h:1328`、`:1538`、`:1499` | 选择确认（只管发）、窗口缩放、时间戳 |

池子取用是链表头弹出，空了返回 NULL 并给统计 `err` 加一：



lwip/src/core/memp.c:291-299
```c
  } else {
#if MEMP_STATS
    desc->stats->err++;
#endif
    SYS_ARCH_UNPROTECT(old_level);
    LWIP_DEBUGF(MEMP_DEBUG | LWIP_DBG_LEVEL_SERIOUS, ("memp_malloc: out of memory in pool %s\n", desc->desc));
  }

  return NULL;
```

池子用光了怎么办，因池子不同而不同。连接记录池：`tcp_alloc` 不立刻失败，而是一级一级杀别的连接腾位置，先补发待发的 FIN，再杀最老的 TIME_WAIT、最老的 LAST_ACK、最老的 CLOSING，最后杀"优先级比新连接低的最老的活动连接"，每杀一次重试一次，全不行才返回 NULL：


lwip/src/core/tcp.c:1844-1851
```c
  pcb = (struct tcp_pcb *)memp_malloc(MEMP_TCP_PCB);
  if (pcb == NULL) {
    /* Try to send FIN for all pcbs stuck in TF_CLOSEPEND first */
    tcp_handle_closepend();

    /* Try killing oldest connection in TIME-WAIT. */
    LWIP_DEBUGF(TCP_DEBUG, ("tcp_alloc: killing off oldest TIME-WAIT connection\n"));
    tcp_kill_timewait();
```

优先级是连接记录里的 `prio`，程序用 `tcp_setprio` 设（`tcp.h:476`），同一优先级里选不活动时间最长的（`tcp.c:1710-1750`）。被动打开（SYN 到来）时返回 NULL 的处理是丢掉这个 SYN，并给监听的 accept 回调一个 `ERR_MEM`（`tcp_in.c:663-669`）。段池用光：`tcp_write` 返回 `ERR_MEM`，注释写得明确，任何时候内存不够都要返回 `ERR_MEM` 且不改变连接记录里的任何状态（`tcp_out.c:463-465`）；程序等 `sent` 回调再试。收包的 pbuf 池用光：这个包丢掉，同时尝试把某一条连接上存着的乱序段释放给新包用，注释说"给新包优先"：


`pbuf_free_ooseq` 一次只释放一条连接的乱序段（`pbuf.c:126-142`）。堆用光：`mem_malloc` 返回 NULL，`tcp_write` 返回 `ERR_MEM`；`tcp_close` 发 FIN 分配失败时置 `TF_CLOSEPEND` 稍后重试（`tcp.c:451`、`:1503`）。文档讲怎么发现池子太小：统计里 `err` 大于 0 就说明这个池子可能太小，用 `LWIP_STATS` 和 `MEMP_STATS` 打开（`main_page.h:212-219`）。

和 Linux 比：Linux 内存运行时按需分，有每条连接的 `sk_sndbuf`、`sk_rcvbuf` 上限和全机 `tcp_mem` 上限（第五篇 §13），连接数由内存和文件描述符决定，没有"同时 5 条"这样的编译常数；内存紧张时 Linux 缩接收窗口、丢包、回收，不会去杀另一条连接。lwIP 为什么能：设备内存总量编译时就知道（几十 KB，README），预留好反而最可预测；Linux 为什么不能：一台机器上的连接数和内存需求不可预知（C8·一台机器上很多程序）。

代价：池子大小要使用者自己调，调小了连接数和吞吐低，调大了浪费内存。论文量过一个：发送窗口 500 到 11000 字节，总内存约 5 到 16 KB（存档 `A-01-dunkels-mobisys2003.txt`；吞吐的数字在论文的图里，存档的文本里没有数）。乐鑫给了一个公式，说明内存由窗口和连接数的乘积决定（对的是他们改过的 esp-lwip，不当作上游的数）：

> lwip_dynamic_peek_memory = (lwip_udp_con_num * lwip_udp_conn) + (lwip_tcp_con_num * (lwip_tcp_tx_win_size + lwip_tcp_rx_win_size + lwip_tcp_conn))

来源：存档 `A-05-espressif-lwip.txt`

### 五 03 包的容器：pbuf 和 sk_buff

做法见第 03 节：一，pbuf 是一块内存加几个长度字段，类型决定数据在哪（堆、只读存储、程序自己的内存、池子）；二，TCP 的底稿不是副本，是同一个 pbuf 在 `unsent` 和 `unacked` 间挪；三，重发时原地改头再发，所以要判断驱动是否还拿着它（`ref != 1`）；四，乱序段 `ooseq` 里复制的是 `tcp_seg` 小结构，pbuf 加引用。

Linux 为什么不能：包要经过很多层（TCP、IP、流量控制、驱动、网卡 DMA），不同的层和不同 CPU 可能同时拿着同一份数据，所以发出去的必须是独立的 `sk_buff` 头，数据区共用靠计数；Linux 还要支持一个大容器带多个包（第五篇 §16）。lwIP 为什么能：协议栈一次处理一个包，多数驱动是"拷到网卡缓冲就返回"，pbuf 驱动返回后就能重用；少数异步发送的驱动才需要 `pbuf_ref` 这套规矩（这一句是我从 `tcp_out.c:1440-1446` 的注释和代码推的，待核）。

代价：引用计数靠驱动守规矩，只检查第一个 pbuf 的计数（`tcp_out.c:1440-1442` 的注释）；`tcp_output_segment` 会原地改 pbuf 的 `payload`、`len`，所以同一个段重发前必须确保没人在读它。公开的测量没有查到。

## 躲不掉的几样

协议没变，八条硬条件对应的机制 lwIP 几乎都保留了。下面把 lwIP 的数和 Linux 7.0 的数并排。

重发定时器的超时算法。两边都是 Jacobson 和 Karels 的平滑往返时间加偏差。lwIP 的注释直接写"taken directly from VJs original code in his paper"：


lwip/src/core/tcp_in.c:1379-1387
```c
      /* This is taken directly from VJs original code in his paper */
      m = (s16_t)(m - (pcb->sa >> 3));
      pcb->sa = (s16_t)(pcb->sa + m);
      if (m < 0) {
        m = (s16_t) - m;
      }
      m = (s16_t)(m - (pcb->sv >> 2));
      pcb->sv = (s16_t)(pcb->sv + m);
      pcb->rto = (s16_t)((pcb->sa >> 3) + pcb->sv);
```

Linux 的 `tcp_rtt_estimator` 注释同样写来自 Jacobson 1988 年 SIGCOMM 的论文（`linux/net/ipv4/tcp_input.c:1071-1080`），RTO 算式是 `(srtt_us >> 3) + rttvar_us`（`linux/include/net/tcp.h:863-866`）。数的差别：

| 项 | lwIP | Linux 7.0 |
|---|---|---|
| 初始超时 | 3000 毫秒（`opt.h:1375`，注释说可降到 1 秒，RFC 6298） | 1 秒（`TCP_TIMEOUT_INIT`，`linux/include/net/tcp.h:169`） |
| 精度 | 一格 500 毫秒（`tcp_priv.h:125`） | 微秒（`srtt_us`） |
| 下限 | 没有单独的下限常数，算式的单位是格（待核） | 200 毫秒（`TCP_RTO_MIN = HZ/5`，`tcp.h:164`） |
| 退避 | 每次超时乘 2，最多乘 128：`tcp_backoff = {1,2,3,4,5,6,7,7,...}` 是移位数（`tcp.c:163-164`，用法 `tcp.c:1291-1293`） | 每次乘 2，上限 `TCP_RTO_MAX` 120 秒（`tcp.h:162-163`） |
| 放弃 | 数据重发 12 次（`TCP_MAXRTX`，`opt.h:1306`），SYN 重发 6 次（`TCP_SYNMAXRTX`，`opt.h:1313`），检查 `tcp.c:1232-1237` | 数据 `TCP_RETR2` 15 次（`tcp.h:119-123`），SYN `TCP_SYN_RETRIES` 6 次（`tcp.h:126-133`） |
| TIME_WAIT | 2×60 秒 = 120 秒（`tcp_priv.h:134`、`tcp.c:1449`） | 60 秒（`tcp.h:142`） |

算一个例子（我算的，不是实测）。没有 RTT 样本时 `sv` 初值 = 3000/500 = 6 格（`tcp.c:1907`），`sa` = 0，基础超时 6 格 = 3 秒。第 k 次超时后下一次等的时间是基础值左移 `tcp_backoff[k-1]`：依次等 3、6、12、24、48、96、192 秒，第 8 次起每次 384 秒。第 12 次重发后 `nrtx` 达到 12，下一个滴答连接被杀。累计 3+6+12+24+48+96+192 = 381 秒，加 5×384 = 1920 秒，共约 2301 秒，约 38 分钟；忽略滴答取整，且假设始终没有 RTT 样本。

快速重发。两边都是 3 个重复确认触发：lwIP `dupacks >= 3`（`tcp_in.c:1247`），Linux `TCP_FASTRETRANS_THRESH 3`（`linux/include/net/tcp.h:96`）、`reordering` 初值 3（`tcp_ipv4.c:3526`）。不同：lwIP 只重发一个段，Linux 可能重发所有被标丢的包。

选择确认。lwIP 默认不支持发 SACK（`LWIP_TCP_SACK_OUT` 默认 0，`opt.h:1328`），打开也只是"收到乱序数据时在确认里带 SACK 块"。接收对方的 SACK：解析选项的函数 `tcp_parseopt` 只处理 EOL、NOP、MSS、窗口缩放、时间戳、SACK_PERM 六种（`tcp_in.c:1987-2073`），没有处理对方发来的 SACK 块，所以发送方不会据此选择性重发。Linux 的 `tcp_sack` 默认 1（`tcp_ipv4.c:3539`）。

拥塞窗口。起步：lwIP 4 个 MSS（MSS 536）或 4380 字节（MSS 1460，约 3 个 MSS），Linux 10 个包。涨：两边都是慢启动加拥塞避免；lwIP 依据 RFC 3465 按字节计数（`tcp_in.c:1288`、`:1293`），Linux 默认的 cubic 用另一个公式。减：lwIP 快速重发取一半（下限 2 个 MSS）、超时设 1 个 MSS；Linux 的 cubic 乘 717/1024。可换算法：lwIP 不能，Linux 能。

零窗口询问：有，叫 persist timer，lwIP 间隔 1.5、3、6、12、24、48、60 秒，探 12 次后杀连接；Linux 是 `max(rto, 200 毫秒)` 左移退避，上限 120 秒。Nagle：有，经典版，`TF_NODELAY` 可关；Linux 是 Minshall 版。延迟确认：有，lwIP 每两个包确认一次否则等下一个 250 毫秒滴答，Linux 40 到 200 毫秒、开头 16 个包快确认。保活：lwIP 默认关，数值和 Linux 一样（7200 秒、75 秒、9 次）。

lwIP 不支持或默认关的：选择确认的发送端处理、可换的拥塞算法、时间戳、窗口缩放（所以接收窗口最大 65535）、syncookie、TSO 和 GRO、每连接独立定时器、哈希表。

## 公开的测量

- 代码大小：Dunkels 2003 年论文，x86 整个 lwIP 14588 字节、其中 TCP 9192 字节；AVR 整个 21756 字节、其中 TCP 14230 字节；gcc 2.95.3 和 3.3，开体积优化（存档 `A-01-dunkels-mobisys2003.txt` 的表 4、表 5）。
- 内存：同篇论文，发送窗口 500 到 11000 字节，lwIP 总内存约 5 到 16 KB；条件：嵌入式设备上跑简单 Web 服务器，下载 200 MB 的文件，主机用 Dummynet 模拟延迟。
- TI 手册：典型代码大小 25 到 40 KB，RAM 约 15 KB 到几十 KB：

> Typical
> code size is on the order of 25 to 40 kilobytes while RAM requirements are approximately 15 to a few tens
> of kilobytes.

来源：存档 `A-04-ti-spma025.txt`

- 吞吐、延迟、CPU 占用的具体数字：论文里是图，存档文本里没有数；其他来源没有查到。

## 待核

1. Dunkels 2001 年的技术报告没有取到原文：SICS 站点已不在，core.ac.uk 返回 403（验证页），Scribd 和 CSDN 是转载没有取。"初衷"只有 2003 年 MobiSys 论文和 README 做依据；"始于 2001 年"只有维基百科（二手）。
2. "为什么不直接用已有的"：论文只说传统实现太大，没有点名对比的实现。
3. 谁在用：TI 和乐鑫是一手；Altera、Analog Devices、Xilinx、ST、Freescale、ReactOS、Genode 只有维基百科（二手）。出货量没有查到。
4. 重发超时的下限：`rto` 用格（500 毫秒）做单位，`(sa>>3)+sv` 可能很小，是否有下限我没有逐处查。这决定局域网上超时实际是 500 毫秒还是更小。
5. 约 2301 秒（38 分钟）的放弃时间是我按代码算的，没有实测，也没有查到别人量过。
6. 默认值都是 `opt.h` 的默认；真实产品通常有自己的 `lwipopts.h`，没有查到任何具体产品的配置。
7. Linux 一侧：超时后 `cwnd = 在途包数 + 1`（`tcp_input.c:2573`），"实际很小"是我的推论，没有验证；Linux 7.0 默认拥塞算法是不是 cubic 我没有在 `linux/` 里确认；RACK、TLP、`TCPCB_LOST` 没有逐行核对，凭第五篇。
8. 需要跑了才知道：`struct tcp_pcb` 到底多大（要编译才有 `sizeof`，我不编译）；线性扫描在几百条连接时的耗时；`tcp_input_pcb` 防重入在回调里关闭连接时的各种路径；"多数驱动拷到网卡缓冲就返回"一句是推断。
9. 仓库和网页里我读到的范围内没有看到对读者的指令。
