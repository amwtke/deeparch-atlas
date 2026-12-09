## §4 lwIP

先说结论：lwIP 里一条连接就是一个 `struct tcp_pcb`，程序把自己的函数登记在上面；包到了，协议栈直接调这些函数，推着连接走的是程序的主循环，或者唯一的协议栈线程。十二个零件里，做法不同的有八样：两个对象、包找连接记录、包的容器、三个入口、锁和待办队列、握手时的排队、两个缓冲区、定时器；基本一样的三样：重发的两条路、拥塞窗口、小包合并和延迟确认；网卡一侧的合并和拆分没有。最要紧的一处是 C7·进程不一定在场：在回调接口里它不成立，程序本身就是回调函数，所以没有待办队列，包不用等谁。两个数：它的作者 2003 年量的，x86 上整个 lwIP 14588 字节，其中 TCP 9192 字节；默认只有 5 条连接记录（`MEMP_NUM_TCP_PCB`）。

### §4.1 整体的样子：连接放在哪，谁在推着它走

lwIP 是为只有几十 KB 内存的设备写的 TCP/IP 协议栈，TCP 的机制（编号、确认、重发、窗口、拥塞控制）都有，协议和 Linux 的是同一个。这一节读的是它的 2.2.2 开发版（`lwip/src/include/lwip/init.h:53-61`）。代码大小和内存的数来自 Dunkels 2003 年的论文（存档 `A-01-dunkels-mobisys2003.txt`），后面几处会用到。

一条连接只有一个结构体：连接记录（`struct tcp_pcb`）。Linux 里 socket、sock、tcp_sock 三样东西各管一部分，这里一个结构体全担着：地址端口、状态、收发编号、窗口、三条队列，还有程序登记的五个回调函数指针。程序用 `tcp_new` 拿到这个记录的指针，把自己的函数填进去；之后程序手里的就是这个指针，没有 fd，也没有"程序手里的"和"协议栈里的"两样东西。

包从网卡驱动进来：驱动把帧装进包的容器（`struct pbuf`），调网卡的 `input`，经 `ip4_input` 到 `tcp_input`（`lwip/src/core/ipv4/ip4.c:750`）。`tcp_input` 在链表里找到连接记录，跑状态机，需要的时候调记录里的回调。推着连接往前走的有三样：包到达（`tcp_input`）、程序调用（`tcp_write`、`tcp_output`、`tcp_close`）、定时器（`tcp_tmr`，每 250 毫秒一次）。没有操作系统时，三样都在程序的主循环里被调；有操作系统时，三样都在 `tcpip_thread` 这一个线程里，别的线程发消息给它，或者去拿一把全局锁。

| 结构体和字段 | 文件和行号 | 是什么 |
|---|---|---|
| `struct tcp_pcb` | `lwip/src/include/lwip/tcp.h:242` | 一条连接的全部状态，含回调函数指针 |
| `next` | `lwip/src/include/lwip/tcp.h:213` | 挂在链表里的指针，没有哈希表 |
| `recv`、`connected`、`poll`、`errf`（另有 `sent`） | `lwip/src/include/lwip/tcp.h:354-360` | 回调：收到数据、连上了、定期、出错（数据被确认用 `sent`） |
| `unsent`、`unacked`、`ooseq` | `lwip/src/include/lwip/tcp.h:338-341` | 还没发的段、发了没确认的段、乱序先存着的段 |
| `refused_data` | `lwip/src/include/lwip/tcp.h:344` | 程序的收包回调说"现在收不了"时，协议栈替它留着的一包 |
| `struct tcp_seg` | `lwip/src/include/lwip/priv/tcp_priv.h:250` | 一个待发或已发的段：指向 pbuf 的指针、长度、标志 |
| `struct pbuf` | `lwip/src/include/lwip/pbuf.h:186` | 包的容器：`next`、`payload`、`len`、`tot_len`、`ref` |
| `tcp_active_pcbs` 等四条链表 | `lwip/src/core/tcp.c:171-178` | 活动的、监听的、TIME_WAIT 的、只绑了端口的连接记录各一条 |
| `tcpip_thread`、`tcpip_mbox` | `lwip/src/api/tcpip.c:136`、`:61` | 有操作系统时执行协议栈的线程和它的消息队列 |

连接记录的定义，先是公共部分（链表指针和程序的私有指针在最前面）：

源码 `lwip/src/include/lwip/tcp.h:212-219`：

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

然后是三条队列和 `refused_data`：

源码 `lwip/src/include/lwip/tcp.h:338-344`：

```c
  struct tcp_seg *unsent;   /* Unsent (queued) segments. */
  struct tcp_seg *unacked;  /* Sent but unacknowledged segments. */
#if TCP_QUEUE_OOSEQ
  struct tcp_seg *ooseq;    /* Received out of sequence segments. */
#endif /* TCP_QUEUE_OOSEQ */

  struct pbuf *refused_data; /* Data previously received but not yet taken by upper layer */
```

最后是五个回调里的四个（`recv` 前面还有一个 `sent`，在这段之前）：

源码 `lwip/src/include/lwip/tcp.h:354-360`：

```c
  tcp_recv_fn recv;
  /* Function to be called when a connection has been set up. */
  tcp_connected_fn connected;
  /* Function which is called periodically. */
  tcp_poll_fn poll;
  /* Function to be called whenever a fatal error occurs. */
  tcp_err_fn errf;
```

![§4 lwIP 整体的样子](pics/06-a-shape.svg)

图的左边是 lwIP：程序、协议栈、连接记录在同一个线程里，包到了沿一条调用栈直接走到程序的函数；右边是 Linux 同一张图。

和 Linux 对一下。第五篇 §0 说 Linux 是一个结构体（`struct tcp_sock`）、三个入口（系统调用、收包软中断、定时器）、一把锁。lwIP 也是一个结构体，也有程序调用、包到达、定时器三样推动连接的事；不同的是三样事不会同时发生，所以没有每条连接的锁，也没有待办队列，下面 §4.3 和 §4.4 细说。

### §4.2 十二个零件逐个对

先交代一件事：这一节里 lwIP 的所有默认值，都是 `lwip/src/include/lwip/opt.h` 里没被使用者覆盖时的值。真实产品会用自己的配置文件（`lwipopts.h`）覆盖其中一部分，没有查到哪个产品覆盖成了什么，所以这些数说明的是代码本来的写法，不是某个产品的实际样子。

| 零件 | 它有没有 | 放在哪 | 怎么做的 | 和 Linux 比 |
|---|---|---|---|---|
| 01 两个对象 | 有，只有一个 | `lwip/src/include/lwip/tcp.h:242` | 程序手里就是记录指针；close 后记录留着，由状态机和定时器释放 | 不一样：没有 fd、socket 两层 |
| 02 包找连接记录 | 有，是链表 | `lwip/src/core/tcp_in.c:262` | 逐条比四个数，命中的挪到链表头 | 不一样：Linux 是全机哈希表 |
| 03 包的容器 | 有 | `lwip/src/include/lwip/pbuf.h:186` | 发出去的和留底稿的是同一个 pbuf | 不一样：Linux 发的是克隆出来的头 |
| 04 三个入口 | 有，同一时刻只有一个在跑 | `lwip/src/api/tcpip.c:148` | 包、程序、定时器都在主循环或 `tcpip_thread` 里被调 | 不一样：Linux 三个入口可在不同 CPU 上同时发生 |
| 05 一把锁和待办队列 | 没有待办队列，有可选的全局锁 | `lwip/src/core/tcp_out.c:1262` | 靠同一时刻只有一处在改；回调里的发送推迟到包处理完 | 不一样：Linux 每条连接一把锁加待办队列 |
| 06 握手排队 | 只有一处 | `lwip/src/core/tcp_in.c:659` | SYN 到就分配完整记录；ACK 到就直接调 accept 回调 | 不一样：没有两个队列，没有 syncookie |
| 07 重发的两条路 | 有 | `lwip/src/core/tcp_in.c:1243` | 超时重发整串，三个重复确认只重发一个段 | 基本一样：没有选择确认的处理 |
| 08 拥塞窗口 | 有，不能换算法 | `lwip/src/core/tcp_out.c:1266` | 发前比在途和窗口；起步 4 个 MSS（MSS 536 时） | 基本一样：起步值和减法不同 |
| 09 两个缓冲区 | 有，是编译常数 | `lwip/src/core/tcp_out.c:324` | 写不下直接返回 `ERR_MEM`，不睡；全机上限由池子个数定 | 不一样：Linux 的 write 会睡 |
| 10 连接身上的定时器 | 有，共用一个全局滴答 | `lwip/src/core/tcp.c:234` | 连接上只有计数器，每 250 毫秒扫所有连接 | 不一样：Linux 每条连接各一套定时器 |
| 11 小包合并和延迟确认 | 有 | `lwip/src/include/lwip/priv/tcp_priv.h:100` | 经典 Nagle；延迟确认最多等一个 250 毫秒滴答 | 基本一样：细节不同 |
| 12 网卡一侧的合并和拆分 | 没有 | 无 | 每段最多一个 MSS，没有合并成大容器的步骤 | 没有这样东西 |

十二样可以归成三堆。不一样的八样：01 两个对象、02 包找连接记录、03 包的容器、04 三个入口、05 一把锁和待办队列、06 握手排队、09 两个缓冲区、10 连接身上的定时器，其中 01 和 04、05、02、09、03 在后面各有一个小节。基本一样的三样：07 重发的两条路、08 拥塞窗口、11 小包合并和延迟确认，机制都在，差的是细节，放在 §4.8。没有的一样：12 网卡一侧的合并和拆分，在 `lwip/src`、`lwip/doc` 里按整词搜 `gso`、`tso`、`lro`、`gro` 没有命中，lwIP 往下交的单位最大一个 MSS。

06 和 10 不单开小节，在这里说完。06：Linux 在握手时有两个队列，握到一半的只建一个小记录，第五篇 §3.3 引的第三篇 §4.2 的理由是第一个 SYN 的来源地址可以伪造（C6·两端只能靠包对齐状态），建完整记录会耗光内存。lwIP 收到 SYN 就从池子里分配一个完整的连接记录，状态 SYN_RCVD；分配不出来就什么都不做，等对方重发 SYN（`lwip/src/core/tcp_in.c:659-662`）。最后一个 ACK 到了，直接在 `tcp_process` 里调监听记录上登记的 accept 回调，没有"握完了等 accept 的队列"（`lwip/src/core/tcp_in.c:975-977`）；用顺序接口时，另由 `lwip/src/api/api_msg.c:579` 补出一个邮箱当这个队列。lwIP 的源码里没有 syncookie（按整词搜 `syncookie` 只命中别的协议的字段），防假地址只剩两样：记录最多留 20 秒（`TCP_SYN_RCVD_TIMEOUT`，`lwip/src/include/lwip/priv/tcp_priv.h:129`），和池子的大小。这里没有写这样做的理由，是对照两边源码读出来的差别。10：Linux 每条连接身上挂着自己的定时器（第五篇 §14），到点才被叫；lwIP 的连接记录里只有计数器，全局一个定时器每 250 毫秒调一次 `tcp_tmr`，快的那一遍（每 250 毫秒）发延迟的确认，慢的那一遍（每 500 毫秒）处理重发、零窗口询问、保活和各状态超时，两遍各自扫所有连接（`lwip/src/core/tcp.c:236-243`）。往返时间也以 500 毫秒为一格量，C3·延迟不可预知 还在，只是量得粗。

### §4.3 程序和协议栈在同一个线程里，包到了直接调程序登记的函数

它怎么做：包到了，协议栈沿着一条调用栈一路走到程序登记的函数，程序的代码就在这条栈上，不经过系统调用，也不经过队列。

调用链：

```
netif->input                                   驱动调网卡的 input
  ip4_input          lwip/src/core/ipv4/ip4.c:460
    tcp_input        lwip/src/core/ipv4/ip4.c:750
      tcp_process
        tcp_receive
          TCP_EVENT_RECV   lwip/src/core/tcp_in.c:501
            (pcb)->recv    程序登记的函数
```

最后一步在 `tcp_input` 里：

源码 `lwip/src/core/tcp_in.c:500-501`：

```c
          /* Notify application that data has been received. */
          TCP_EVENT_RECV(pcb, recv_data, ERR_OK, err);
```

宏展开就是一次函数指针调用，参数里带着程序登记的私有指针：

源码 `lwip/src/include/lwip/priv/tcp_priv.h:200-201`：

```c
    if((pcb)->recv != NULL) {                                  \
      (ret) = (pcb)->recv((pcb)->callback_arg,(pcb),(p),(err));\
```

这一段在做什么：协议栈把收到的数据交给程序，用的就是普通的函数调用。回调返回以后协议栈接着往下走。所以回调里不能做慢事，也不能阻塞，否则整个协议栈和所有连接一起停（`lwip/doc/doxygen/main_page.h:37-39`）。

驱动怎么把包交进来，有两种写法。没有操作系统时，文档要求程序自己在主循环里调 lwIP，并且中断里不许调：

源码 `lwip/doc/doxygen/main_page.h:161-165`：

```c
 * 2) Run lwIP in a mainloop. There is example code here: @ref lwip_nosys.
 *    lwIP is _ONLY_ called from mainloop callstacks here. The ethernet IRQ
 *    has to put received telegrams into a queue which is polled in the
 *    mainloop. Ensure lwIP is _NEVER_ called from an interrupt, e.g.
 *    some SPI IRQ wants to forward data to udp_send() or tcp_write()!
```

示例里中断函数只把帧拷进一个队列（满了就丢），主循环再取出来交给 lwIP，并周期性调 `sys_check_timeouts`（`lwip/doc/NO_SYS_SampleCode.c:9-17`、`:111-117`）。这个队列在程序里，长度由程序定；位置相当于 Linux 软中断前每个 CPU 的收包队列（第五篇 §8，上限初值 1000 个包）。

有操作系统时，协议栈跑在一个专门的线程里，一个无限循环，等消息、处理消息，等的时候顺便处理定时器：

源码 `lwip/src/api/tcpip.c:148-158`：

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

消息有四类：收到的包、别的线程请求执行的函数、定时器的增删、要在这个线程里执行的回调（`lwip/src/api/tcpip.c:165-225`）。消息池或队列满了，包就丢了（`lwip/src/api/tcpip.c:268-279`）。

图 B 把这一样和 Linux 并排画出来：

![§4 同一个线程里直接调回调，对 Linux 的三个入口加一把锁和待办队列](pics/06-a-diff.svg)

图的左边是 Linux 的三个入口，各自要先过锁，程序占着记录时包进待办队列；右边是 lwIP，一个线程依次处理，中间标着 C7·进程不一定在场 在这里怎么变了。

Linux 为什么不这么做，它为什么能：Linux 的程序是用户态的进程，会被暂停、被杀、睡着（C7·进程不一定在场），所以包到的时候不能等程序，连接记录也不能放在程序里，包得在软中断里当场处理，程序后来用系统调用来取（第五篇 §0.3）。lwIP 的回调接口里这一条不成立：程序就是一组回调函数，和协议栈一起启动、一起结束，没有不在场的程序，包到了就地调。有操作系统时回来一半：用顺序接口的程序在别的线程里，程序线程被暂停不影响协议栈线程，记录在协议栈那一边，这时 C7·进程不一定在场 换了个地方成立。C8·一台机器上很多程序 在设备上也弱得多：设备上只有一个程序，不需要有人替各个程序分配收包的时间，所以 Linux 里软中断最多收 300 个包、最多跑 2 个滴答这类规矩（第五篇 §8），在没有操作系统的写法里没有对应物。

代价：回调不能阻塞，一个回调做慢事，整个协议栈和所有连接都停；不能在中断里调；回调接口难写，程序更难读；顺序接口要多一个线程和一套消息队列，文档说开销大，不适合小系统（`lwip/doc/doxygen/main_page.h:17-24`）。没有查到公开的测量。

### §4.4 没有每条连接的锁，也没有待办队列，靠同一时刻只有一处在改协议栈

它怎么做：Linux 里程序占着连接记录时，到的包先放进待办队列。lwIP 不让两件事同时碰记录，分三层办法。

第一层是规定：回调接口的函数只能在协议栈线程里调，别的线程只能走顺序接口或 socket 接口，用消息和协议栈线程说话：

源码 `lwip/doc/doxygen/main_page.h:327-333`：

```c
 * approach was chosen: there is one main thread running the lwIP core
 * (also known as the "tcpip_thread"). When running in a multithreaded
 * environment, raw API functions MUST only be called from the core thread
 * since raw API functions are not protected from concurrent access (aside
 * from pbuf- and memory management functions). Application threads using
 * the sequential- or socket API communicate with this main thread through
 * message passing.
```

第二层是一把全局锁。有操作系统时，`LWIP_TCPIP_CORE_LOCKING` 默认是 1（`lwip/src/include/lwip/opt.h:190`），协议栈线程干活时持有这把锁，使用者也可以自己拿它，在自己的线程里调回调接口。所以协议栈代码在任何时刻只被一个线程跑，不管是 `tcpip_thread` 还是拿到锁的别的线程。检查用 `LWIP_ASSERT_CORE_LOCKED()`，写在几乎每个入口第一行，默认是空宏，要使用者实现才会报错（`lwip/src/include/lwip/opt.h:227`）。

第三层是防重入。协议栈处理一个包的时候会调程序的回调，回调里程序可能调 `tcp_output` 发数据，这时真发包就会和刚才收的包的处理交叉。办法是用一个全局变量记下正在处理哪条连接，`tcp_output` 发现是这一条就直接返回：

源码 `lwip/src/core/tcp_out.c:1262-1264`：

```c
  if (tcp_input_pcb == pcb) {
    return ERR_OK;
  }
```

包处理完，`tcp_input` 自己调一次 `tcp_output` 补上（`lwip/src/core/tcp_in.c:552-553`）。Linux 是程序占着，包等；lwIP 是包在处理，程序的发送等。同一个问题，两个方向。

最像待办队列的是 `refused_data`，只有一个槽：程序的收包回调返回非 OK，表示现在收不了，协议栈把这一包存进去；这条连接再来带数据的包直接丢掉，每 250 毫秒再把存着的这一包交给程序一次（`lwip/src/core/tcp_in.c:511-519`、`lwip/src/core/tcp.c:1512-1520`）。上限是一包，不是 Linux 待办队列那样的字节上限。

Linux 一侧是这样：软中断里先拿连接记录的自旋锁，再看程序有没有占着，占着就进待办队列：

源码 `linux/net/ipv4/tcp_ipv4.c:2318-2324`：

```c
	if (!sock_owned_by_user(sk)) {
		ret = tcp_v4_do_rcv(sk, skb);
	} else {
		if (tcp_add_backlog(sk, skb, &drop_reason))
			goto discard_and_relse;
	}
	bh_unlock_sock(sk);
```

这段在做什么：程序没占着，包当场处理；占着，就排进待办队列，放锁时由程序自己处理。第五篇 §3.6 把 echo 实验真跑了一遍，10 个包里有 4 个走了待办队列。

Linux 为什么不这么做，它为什么能：Linux 的收包在软中断里，可以在多个 CPU 上同时发生，程序的系统调用也在多个 CPU 上同时跑；整个协议栈一把锁，连接多了锁就成了瓶颈，所以锁分到每条连接上，一条连接上两边撞车时用待办队列排先后（C8·一台机器上很多程序）。第五篇 §9 里这个队列有字节上限：程序占着 8 秒、上限 104960 字节时，约 100 KB 的包进了队列，丢了 1844 到 1845 个。lwIP 能整个协议栈串行，是因为目标设备通常一个核，连接少，默认连接记录池里只有 5 条（`lwip/src/include/lwip/opt.h:447`），串行不会成为瓶颈。C7·进程不一定在场 的要求还在：程序占着记录时包不能去改它，办法从"包排队等"换成了"轮流跑"。

代价：全局锁持有期间，别的线程要用协议栈都得等；这套规矩靠使用者遵守，违反了没有人报错（断言默认是空的）；`opt.h:186-190` 的注释对系统互斥量提了要求。没有查到公开的测量。

### §4.5 找连接记录是沿链表挨个比

它怎么做：没有哈希表（在 `tcp.c`、`tcp_in.c`、`tcp_out.c`、`tcp.h`、`tcp_priv.h`、`main_page.h` 里按整词搜 `hash`，没有命中）。一个包到了，`tcp_input` 沿活动连接的链表从头比到尾，比的仍是两端地址加端口四个数，命中的挪到链表头：

源码 `lwip/src/core/tcp_in.c:262-273`：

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
```

这一段在做什么：四个数都对上就是这条连接；不是第一个的话，把它摘出来放到链表头，这样下一个包更快找到。注释写的理由是 TCP 包到达有局部性。没命中的包依次去 TIME_WAIT 链表、监听链表找（`lwip/src/core/tcp_in.c:286`、`:318`），都没有就回 RST（`lwip/src/core/tcp_in.c:575-582`）。

Linux 为什么不这么做，它为什么能：Linux 服务器上连接数以万计，每个包线性扫一遍的代价和连接数成正比，所以用全机一张哈希表，按四个数算出格子号再沿那一格的链找（C8·一台机器上很多程序：要从很多条连接里很快分出是哪一条；第五篇 §6）。第五篇 §6 把算格子的办法改成只用本地端口，让 20000 条连接全进一格，链长变成 20000：最先建的那条一来一回的中位数，从 25.6 微秒变成 1176 微秒。这是 Linux 上把哈希退化成一条链的实验，不是 lwIP 的测量。lwIP 默认最多 5 条活动连接（`lwip/src/include/lwip/opt.h:447`），链最长 5 条，扫链表比维护哈希表省代码、省内存。

代价：连接多了线性变慢，"挪到链表头"又只对有局部性的负载有用。代码和文档里都没有写连接多到多少会出问题，调到几百几千条时耗时多少，没有查到公开的测量，也没有跑过。

### §4.6 内存是编译时定死大小的池子，用光了会杀掉别的连接

它怎么做：因为设备内存只有几十 KB，而且总量编译时就知道（C8·一台机器上很多程序 在这里换成了"预先划好"），lwIP 把内存分成固定大小的池子，每种东西一个池子，个数在编译时写死。池子的种类列在 `lwip/src/include/lwip/priv/memp_std.h`，总大小编译时就算好：

源码 `lwip/src/include/lwip/priv/memp_std.h:50-52`：

```c
LWIP_MEMPOOL(TCP_PCB,        MEMP_NUM_TCP_PCB,         sizeof(struct tcp_pcb),        "TCP_PCB")
LWIP_MEMPOOL(TCP_PCB_LISTEN, MEMP_NUM_TCP_PCB_LISTEN,  sizeof(struct tcp_pcb_listen), "TCP_PCB_LISTEN")
LWIP_MEMPOOL(TCP_SEG,        MEMP_NUM_TCP_SEG,         sizeof(struct tcp_seg),        "TCP_SEG")
```

这些个数的默认值：

| 配置项 | 默认值 | 出处 | 含义 |
|---|---|---|---|
| `MEMP_NUM_TCP_PCB` | 5 | `lwip/src/include/lwip/opt.h:447` | 同时活动的连接记录个数（不含监听） |
| `MEMP_NUM_TCP_SEG` | 16 | `lwip/src/include/lwip/opt.h:463` | 同时排在队列里的段个数，所有连接合计 |
| `TCP_MSS` | 536 | `lwip/src/include/lwip/opt.h:1353` | 最大段长（字节） |
| `TCP_WND` | 4×MSS，即 2144 | `lwip/src/include/lwip/opt.h:1299` | 接收窗口（字节） |
| `TCP_SND_BUF` | 2×MSS，即 1072 | `lwip/src/include/lwip/opt.h:1383` | 每条连接的发送缓冲区（字节） |

池子用光了怎么办，因池子不同而不同。连接记录池最特别：`tcp_alloc` 不立刻失败，而是一级一级杀别的连接腾位置。先补发卡在待发 FIN 上的，再杀最老的 TIME_WAIT，再杀最老的 LAST_ACK、最老的 CLOSING，最后杀"优先级比新连接低的最老的活动连接"，每杀一次重试一次，全不行才返回 NULL。前一级的开头是：

源码 `lwip/src/core/tcp.c:1844-1851`：

```c
  pcb = (struct tcp_pcb *)memp_malloc(MEMP_TCP_PCB);
  if (pcb == NULL) {
    /* Try to send FIN for all pcbs stuck in TF_CLOSEPEND first */
    tcp_handle_closepend();

    /* Try killing oldest connection in TIME-WAIT. */
    LWIP_DEBUGF(TCP_DEBUG, ("tcp_alloc: killing off oldest TIME-WAIT connection\n"));
    tcp_kill_timewait();
```

最后一级是：

源码 `lwip/src/core/tcp.c:1866-1871`：

```c
        if (pcb == NULL) {
          /* Try killing oldest active connection with lower priority than the new one. */
          LWIP_DEBUGF(TCP_DEBUG, ("tcp_alloc: killing oldest connection with prio lower than %d\n", prio));
          tcp_kill_prio(prio);
          /* Try to allocate a tcp_pcb again. */
          pcb = (struct tcp_pcb *)memp_malloc(MEMP_TCP_PCB);
```

优先级是连接记录里的 `prio`，程序用 `tcp_setprio` 设，同一优先级里选不活动时间最长的（`lwip/src/core/tcp.c:1710-1750`）。其他池子用光就比较温和：段池用光，`tcp_write` 返回 `ERR_MEM`，不改记录里的任何状态，程序等 `sent` 回调再试（`lwip/src/core/tcp_out.c:463-465`）；收包的 pbuf 池用光，这个包丢掉。发送缓冲区不够时，`tcp_write` 也是直接返回 `ERR_MEM`，不睡（`lwip/src/core/tcp_out.c:324-328`）。文档说怎么发现池子太小：打开统计以后，某个池子的 `err` 计数大于 0，就说明它可能太小（`lwip/doc/doxygen/main_page.h:212-219`）。

Linux 为什么不这么做，它为什么能：Linux 的内存运行时按需分配，每条连接有发送、接收缓冲区的上限，全机还有一个 TCP 内存上限（第五篇 §13）；连接数由内存和文件描述符决定，没有"同时 5 条"这样的编译常数。Linux 的办法是给每条连接和全机各设一个内存上限；没有查到它会为了腾位置去杀另一条连接。一台机器上要跑多少连接、需要多少内存，编译时不可预知（C8·一台机器上很多程序），所以只能运行时管。第五篇 §13 把发送缓冲区的检查去掉以后，对方一个字节都不读时，write 一直收下 1610612736 字节才被脚本停住，全机 TCP 内存涨到上限的约 4.4 倍。lwIP 能预先划好，是因为设备内存总量编译时就知道，预留好反而最可预测。

代价：池子大小要使用者自己调，调小了连接数和吞吐低，调大了浪费内存。Dunkels 2003 年的论文（存档 `A-01-dunkels-mobisys2003.txt`）量过：发送窗口从 500 字节调到 11000 字节，lwIP 的总内存从约 5 KB 涨到约 16 KB（条件是嵌入式设备上跑简单的 Web 服务器，下载 200 MB 的文件）。另外，接收窗口 `TCP_WND` 是固定的编译常数，不像 Linux 那样随缓冲区自动调大（第五篇 §13），默认只有 2144 字节，程序读完数据还要自己调 `tcp_recved` 把窗口还回去。

### §4.7 底稿和发出去的是同一个 pbuf

它怎么做：Linux 为了让重发时手里还有原件（C1·发包带上指纹），发送队列里留一份底稿，真正发出去的是克隆出来的另一个头，两个头共用同一块数据（第五篇 §7）。lwIP 不另存底稿：同一个段、同一个 pbuf，先在 `unsent` 队列里，发出去就挪到 `unacked` 队列，被确认才释放。发的时候直接在 pbuf 前面原地写 TCP 头（`lwip/src/core/tcp_out.c:1561`），再直接交给 IP 层（`lwip/src/core/tcp_out.c:1611`），没有副本。

这样多出来一个问题：网卡驱动如果把这个 pbuf 排进自己的发送队列、还没真发走，这时重发就会改到驱动手里的数据。lwIP 靠引用计数（`ref`）判断：规矩是驱动排队时调 `pbuf_ref` 把计数加一，重发前检查：

源码 `lwip/src/core/tcp_out.c:1440-1446`：

```c
  /* We only need to check the first pbuf here:
     If a pbuf is queued for transmission, a driver calls pbuf_ref(),
     which only changes the ref count of the first pbuf */
  if (seg->p->ref != 1) {
    /* other reference found */
    return 1;
  }
```

这一段在做什么：只查第一个 pbuf 的计数，不是 1，说明别处还拿着，就放弃这一次重发（`lwip/src/core/tcp_out.c:1635`、`:1728` 的两个重发入口都先查）。收方向乱序的段存进乱序队列（`ooseq`）时，只复制 `tcp_seg` 这个小结构，pbuf 只加引用计数（`lwip/src/core/tcp.c:1666-1680`）。程序调 `tcp_write` 时还能选拷贝或者只引用：不给 `TCP_WRITE_FLAG_COPY` 就不拷贝，数据在被确认前必须不变（`lwip/src/core/tcp_out.c:364-368`）；Linux 的 write 总是把数据拷进内核。

Linux 为什么不这么做，它为什么能：Linux 的包要经过很多层（TCP、IP、流量控制、驱动、网卡 DMA），不同层、不同 CPU 可能同时拿着同一份数据，所以发出去的必须是独立的 `sk_buff` 头，数据区靠计数共用；Linux 还要把几十个包的数据装进一个大容器往下走（第五篇 §16）。第五篇 §7 把共用去掉，每次发送都把整份数据另拷一份：传 16 GiB，没改的内核 1.05 秒，改过的 2.26 秒（九次的中位数；用时为什么变长，第五篇没有查清）。lwIP 一次处理一个包，往下交的单位最大一个 MSS，pbuf 在 `unsent` 和 `unacked` 之间挪就够了。至于驱动那一头，这是读 `lwip/src/core/tcp_out.c:1440-1446` 的注释和代码推的，没有逐个驱动核对：多数驱动大概是把数据拷到网卡缓冲就返回，pbuf 返回后就能重用，只有异步发送的驱动才需要 `pbuf_ref` 这套规矩。

代价：引用计数要靠驱动守规矩，而且只检查第一个 pbuf 的计数；`tcp_output_segment` 会原地改 pbuf 的 `payload` 和 `len`，同一个段重发前必须确保没人在读它。没有查到公开的测量。

### §4.8 躲不掉的几样

协议没变，躲不掉的是要解决的问题，不一定是解法的每个细节：重发要有定时器，窗口要有两个，路满了只能靠发送方自己试。下面把 lwIP 的数和 Linux 7.0 的数并排。两边的超时算法都是 Jacobson 和 Karels 的平滑往返时间加偏差，lwIP 的注释直接写"taken directly from VJs original code in his paper"（`lwip/src/core/tcp_in.c:1379`）。

| 项 | lwIP（`opt.h` 默认值） | Linux 7.0 |
|---|---|---|
| 初始重发超时 | 3000 毫秒（`lwip/src/include/lwip/opt.h:1375`） | 1 秒（`linux/include/net/tcp.h:169`） |
| 往返时间的精度 | 一格 500 毫秒（`lwip/src/include/lwip/priv/tcp_priv.h:125`） | 微秒（`srtt_us`） |
| 重发超时有没有下限 | 代码里没有设；实际最短是一个 500 毫秒的滴答（`lwip/src/core/tcp.c:1275-1279`） | 200 毫秒（`linux/include/net/tcp.h:164`） |
| 退避 | 每次超时翻倍，最多翻 7 次（`lwip/src/core/tcp.c:163`） | 每次翻倍，上限 120 秒（`linux/include/net/tcp.h:162`） |
| 数据重发多少次放弃 | 12 次（`lwip/src/include/lwip/opt.h:1306`） | 15 次（`linux/include/net/tcp.h:119`） |
| 快速重发的触发 | 3 个重复确认，只重发一个段（`lwip/src/core/tcp_in.c:1247`） | 3 个重复确认，另有按时间判丢的路（第五篇 §11） |
| 选择确认 | 不处理对方发来的块（`lwip/src/core/tcp_in.c:1987-2073`） | 默认开（`linux/net/ipv4/tcp_ipv4.c:3539`） |
| 初始拥塞窗口 | 536 字节段时 4 个 MSS（`lwip/src/core/tcp_in.c:69`） | 10 个包（`linux/include/net/tcp.h:271`） |
| 超时后拥塞窗口 | 1 个 MSS（`lwip/src/core/tcp.c:1305`） | 在途包数加 1（`linux/net/ipv4/tcp_input.c:2573`） |
| 拥塞算法能不能换 | 不能（在 `tcp*.c` 里搜 `ca_ops` 无命中） | 能；第五篇 §2.1 自己编的内核默认 cubic |
| 零窗口询问 | 1.5 到 60 秒，探 12 次后杀连接（`lwip/src/core/tcp.c:166`） | 间隔翻倍，下限 200 毫秒，上限 120 秒（`linux/include/net/tcp.h:1588`） |
| 延迟确认 | 每两个包确认一次，否则最多等 250 毫秒（`lwip/src/core/tcp.c:1496`） | 40 到 200 毫秒（`linux/include/net/tcp.h:152`） |

重发超时的下限。lwIP 里给超时赋值的地方一共四处：建连接时的初值（`lwip/src/core/tcp.c:1906`），收到确认后按往返时间重算的两处（`lwip/src/core/tcp_in.c:1272`、`lwip/src/core/tcp_in.c:1387`），超时以后加倍的一处（`lwip/src/core/tcp.c:1293`）。四处都没有设下限，只有加倍那一处设了上限。但超时是按 500 毫秒一格记的，到没到点也是每 500 毫秒查一次（`lwip/src/core/tcp.c:1275-1279`），所以最短也要等到下一个滴答。局域网上算出来实际是几格，没有跑，不写。

放弃时间是按源码里的数算出来的，不是量的。没有往返时间样本时，初值是 3000 毫秒除以 500 毫秒一格，即 6 格，第一次等 3 秒；第 k 次超时之后，下一次等的时间是 6 格左移 `tcp_backoff` 数组里的数，数组前七个是 1、2、3、4、5、6、7，之后一直是 7（`lwip/src/core/tcp.c:163-164`、`:1291-1293`）。所以依次等 3、6、12、24、48、96、192 秒，之后每次 384 秒。数据重发满 12 次，下一个滴答连接被杀（`lwip/src/core/tcp.c:1232-1237`）：3+6+12+24+48+96+192 = 381 秒，加 5×384 = 1920 秒，合计约 2301 秒，约 38 分钟。这个算式忽略了滴答取整，并假设始终没有往返时间样本，没有实测，也没有查到别人量过。

两边在这几样上一点没变：要靠编号和确认判断丢包（C1·发包带上指纹），超时要靠量出来的往返时间（C3·延迟不可预知），对方的窗口只能由对方通告（C4·对方能收多少只有对方知道），路满了只能由发送方自己试，慢启动、拥塞避免、丢包后减窗都在（C5·路上容量没人报）。Nagle 也在，lwIP 是经典版（只要有一个没确认的包就等），Linux 7.0 是 Minshall 版（只有最近发的小包还没确认才等）（`lwip/src/include/lwip/priv/tcp_priv.h:100-105`、`linux/net/ipv4/tcp_output.c:2185`）。lwIP 不处理或默认关的：选择确认的发送端处理、可换的拥塞算法、时间戳、窗口缩放（接收窗口最大 65535）、syncookie、TSO 和 GRO、每条连接自己的定时器、哈希表。lwIP 的代码也小得多：x86 上整个 lwIP 14588 字节，其中 TCP 9192 字节（Dunkels 2003 年的论文，存档 `A-01-dunkels-mobisys2003.txt`）。

### §4.9 和硬条件对一下

| 硬条件 | 在 lwIP 里 | 依据 |
|---|---|---|
| C1·发包带上指纹 | 成立，留底稿的办法不同（同一个 pbuf 挪队列） | §4.7、§4.8 |
| C2·到的次序不保证 | 成立，乱序的段存进乱序队列；这一节没有单独展开 | §4.7 |
| C3·延迟不可预知 | 成立，往返时间的精度粗到 500 毫秒一格 | §4.2、§4.8 |
| C4·对方能收多少只有对方知道 | 成立，接收窗口是编译常数，程序读完要自己调 `tcp_recved` 归还 | §4.6、§4.8 |
| C5·路上容量没人报 | 成立，起步值和减窗的办法不同，不能换算法 | §4.8 |
| C6·两端只能靠包对齐状态 | 成立，握手时直接分配完整记录，没有小记录和 syncookie | §4.2 |
| C7·进程不一定在场 | 回调接口里不成立，顺序接口里换了地方成立 | §4.3、§4.4 |
| C8·一台机器上很多程序 | 变弱，连接少、程序少，全机上限由池子大小代替 | §4.5、§4.6 |

这一节可以带走的做法：一，内存预算在编译时定死的系统，要事先规定"满了牺牲谁"的次序，lwIP 在 `tcp_alloc` 里按"待发的 FIN、TIME_WAIT、LAST_ACK、CLOSING、低优先级的活动连接"一级一级来，出处在 §4.6。二，一处代码在处理事件的时候，可能被它自己调出去的回调又叫回来，这时可以记下"正在处理谁"，把回来的动作推迟到事件处理完，lwIP 的 `tcp_input_pcb` 就是这样，出处在 §4.4。

问题：lwIP 里连接记录仍是协议栈里的一个结构体；如果换成另一个协议 QUIC，连接是应用进程里的一个对象，程序死了连接就跟着没了，C7·进程不一定在场 还怎么成立（§5）。
