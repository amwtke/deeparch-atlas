# §15 两张图的规格

## 图 A：pics/05-11-nagle-path.svg

标题：§15 一次 write 要不要现在发，接收方什么时候回确认

副标题：上半是发送方，一次 write 从程序一路走到"要不要现在发"，红色是这次改的判断；下半是接收方什么时候回确认，本节不改。

版面：画布 1200 宽，高 700 左右。上半高约 400，下半高约 240，中间一条细分隔线，左上角写"发送方（client）"，左下角写"接收方（server）"。

上半，从左到右六张卡片，每张两行字（第一行白话，第二行小字是函数名和位置）。最左上角用一个小图标标出"谁在动：程序，在 write 系统调用里"。

1. 卡片：数据拷进发送队列。小字：`tcp_sendmsg_locked`（net/ipv4/tcp.c:1130）。字：拷完以后在 out: 标号处调 `tcp_push`（tcp.c:1428）。
2. 卡片：先问"能不能先攒着"。小字：`tcp_push`（net/ipv4/tcp.c:751）和 `tcp_should_autocork`（tcp.c:741）。字：包没满、开关开着、有包没确认、前一个包还没从本机放掉，四条都满足就攒着，不往下走。卡片下方挂一个分支箭头向下，指向橙色小卡片"攒着，等前一个包被释放时再发（tcp.c:776）"，小卡片旁写"这次实验里计数一直是 0"。主路箭头继续向右。
3. 卡片：开始发送。小字：`__tcp_push_pending_frames`（net/ipv4/tcp_output.c:3237）。
4. 卡片：对队列里的包逐个检查。小字：`tcp_write_xmit`（net/ipv4/tcp_output.c:2966）。字：只含一个包数据的才问 Nagle（tcp_output.c:3031）；排在前面的包传 TCP_NAGLE_PUSH，只有队列里最后一个包传连接真正的 nonagle（tcp_output.c:3032）。
5. 卡片：三种直接放行。小字：`tcp_nagle_test`（net/ipv4/tcp_output.c:2337）。字：带 PUSH 位；有紧急数据；是结束包。三种都不是，才往下问。箭头从这张卡片指向"直接放行"，进入后面绿色的"发出一个包"卡片。
6. 红色卡片，加粗边框，卡片外挂红色标签"改的判断：非初始命名空间里永远返回'不用等'（tcp_output.c:2213 起，补丁加在函数开头）"。小字：`tcp_nagle_check`（net/ipv4/tcp_output.c:2213）。卡片里竖着列三行：不满一个满包；并且 打了 CORK；或者 没设 TCP_NODELAY、packets_out 不为 0、最近的小包还没被确认（snd_sml 在 snd_una 之后，tcp_output.c:2187）。这三行都为真才"要等"。卡片内画出三个字段小条，紫色：`nonagle`（tcp.h:291）、`packets_out`（tcp.h:308）、`snd_sml`（tcp.h:266）。

出口：卡片 6 之后两个出口。
- 过了（不用等）：绿色箭头指向最右边绿色卡片"发出一个包"。
- 没过（要等）：橙色箭头向下，指向橙色卡片"数据留在发送队列里"。卡片下面两条细箭头指回主路，标"收到确认以后，软中断再进一次发送（net/ipv4/tcp_input.c:6127）"和"程序设了 TCP_NODELAY，当场推出去（net/ipv4/tcp.c:3710）"。

另一个调用者：从 `tcp_mss_split_point`（tcp_output.c:2294）画一根虚线箭头指向卡片 6，标"大包末尾不满一个满包的那一段，也问同一个判断"。

下半，接收方，从左到右四张小卡片，每张一行白话加一行小字（字段名和位置）：

1. 每次收到数据，三种情况当场确认：自上次确认以来收到的超过一个包（tcp_input.c:6142）；还在当场确认的名额里（`icsk_ack.quick`，tcp_input.c:341）；协议状态要求马上确认（tcp_input.c:6153）。
2. 当场确认的名额：连接收到第一个数据包时设成最多 16 个（tcp.h:99、tcp_input.c:1034）。
3. 名额用完又不满足别的条件：挂延迟确认定时器，等待时长 `ato` 初值 40 毫秒（HZ/25，include/net/tcp.h:157；设置在 tcp_input.c:1035；挂定时器在 tcp_input.c:6168）。
4. 程序 read 的时候：这次读把接收缓冲读空了、而且之前收到过小包（`icsk_ack.pending` 的 ICSK_ACK_PUSHED 位，tcp_input.c:307），就当场发确认，不等定时器（net/ipv4/tcp.c:1582）。

接收方这一排的确认，用虚线箭头从右向左指回发送方的卡片 6 上方，标"确认回来，`snd_una` 前进，下一次判断才会放行"。

右下角小字：对应 C5·路上容量没人报（发送方限制同时在路上的小包）、C3·延迟不可预知（用确认当节拍）、C1·发包带上指纹（确认也是包）。

配色沿用项目里固定的五色：程序、`tcp_sendmsg_locked` 这类入口用蓝色；被改的判断用红色；"发出一个包"用绿色；"攒着"和接收方的定时器用橙色；字段小条用紫色。

## 图 B：pics/05-11-nagle-exp.svg

标题：§15 实验：每 100 微秒写 1 字节，线上有多少个包

副标题：上下两栏对着看，同一样东西画在同一个位置；上栏没改的内核 7.0.0-lab00，下栏改过的内核 7.0.0-lab11。图画的是 dflt 那一轮，右侧的小条形图是七轮的包数对照。

版面：画布 1200 宽，高 820 左右。左边一列是栏名；每栏从左到右画三个命名空间：client、router、server，各一个大框，两栏里这三个框的位置、大小相同。每栏右端留一块 300 宽的区域画七轮的小条形图。

每栏每个框里：

- client 框：程序"每 100 微秒写 1 字节，共写 10000 次，约 1 秒写完"（日志：base-dflt.log 开头一行 `# 本轮` 的说明，和 client 程序输出里写循环用时 999 毫秒）。框内写"初始拥塞窗口 1000"（日志：base-dflt.log 里 `ip route show` 的输出）。
- router 框：写"两个出口各加 10 毫秒延迟，来回约 20 毫秒；没加丢包，没限速"（脚本 run.sh 的 setup 部分）。两栏相同。
- server 框：程序"一直在 read 里等，只读不回"；框内沿网卡画一个小图标"tcpdump 在这里抓包（server 一侧网卡）"。
- 连线：client 到 router，router 到 server，各一根粗线，写 10.0.1.2、10.0.2.2、端口 9000。

上栏（没改的内核）要标的东西：

1. client 到 server 的线上：很稀的一排小方块，标"带数据的包 48 个（第二遍 47 个）"（日志：base-summary.txt 的 dflt_data_pkts=48；base-summary.run2.txt 的 dflt_data_pkts=47）。线尾写"线上共 13168 字节，最大包 249 字节"（base-summary.txt 的 dflt_wire_bytes、dflt_max_payload）。
2. client 框下沿一块橙色小卡片"攒着的数据"，字：写到 0.6 秒时在途 1 个包（unacked:1），攒着 82 字节（notsent:82）（日志：base-dflt.log 第 16 行）。
3. 线上标"相邻两个包间隔的中位数约 22 毫秒"（base-summary.txt 的 dflt_gap_median_ms=21.69；run2 的 22.57；noac、quickack 两轮是 22.60 到 24.02，写"约 22 到 24 毫秒"）。
4. 小字：自动合并计数 TcpExtTCPAutoCorking 0（base-dflt.log 第 22 行）。

下栏（改过的内核）要标的东西：

1. client 到 server 的线上：一排很密的小方块，标"带数据的包 10000 个"（mod-summary.txt 的 dflt_data_pkts=10000）。线尾写"线上共 670000 字节，每包 1 字节数据，最大包 1 字节"（mod-summary.txt 的 dflt_wire_bytes、dflt_max_payload）。
2. client 框下沿的小卡片画成灰色，字：写到 0.6 秒时在途 200 个包（unacked:200），发出去 5774 个包（data_segs_out:5774）（日志：mod-dflt.log 第 16 行）。
3. 线上标"相邻两个包间隔的中位数 0.10 毫秒，等于写的间隔"（mod-summary.txt 的 dflt_gap_median_ms=0.10）。
4. 小字：自动合并计数 TcpExtTCPAutoCorking 0（mod-dflt.log 第 22 行）。
5. server 回的纯确认约一个包一个（mod-summary.txt 的 dflt_pure_acks=10000）。

两栏之间画一条对比带，三行小字：带数据的包 46 到 48 对 10000；线上字节约 1.3 万对 67 万（13168 / 13102 对 670000）；相邻包间隔约 22 到 24 毫秒对 0.10 毫秒。

每栏右端的小条形图，七轮各一对条（没改的 / 改过的，数取第一遍，括号里是第二遍），条旁写数字；包数轴用对数刻度，因为 46 和 10000 差得太多：

- dflt 48（47） / 10000：base-summary.txt、base-summary.run2.txt、mod-summary.txt 的 dflt_data_pkts
- noac 46（46） / 10000：noac_data_pkts
- nodelay 10000（10000） / 10000：nodelay_data_pkts
- nodelay_noac 10000（10000） / 10000：nodelay_noac_data_pkts
- quickack 46（46） / 10000：quickack_data_pkts
- dack_hold 29（29） / 10000：dack_hold_data_pkts
- iw10 9214（9177） / 9187（9206）：iw10_data_pkts

条形图下面一行小字：nodelay、nodelay_noac、iw10 三轮 client 设了 TCP_NODELAY，没改的内核上这个判断本来就是"不用等"，所以两边一样；iw10 的包数少于 10000 是拥塞窗口的作用（写到一半时拥塞窗口 369 和 357，来自 base-iw10.log 和 mod-iw10.log 的 `ss` 行）。

右下角小字：dack_hold 一轮里 server 不 read，没改的内核包长是 16 个 200 字节、10 个 610 字节、另有 3 个零散的（base-dack_hold.log 的包长分布）；改过的内核全是 1 字节（mod-dack_hold.log）。写"610 字节对应的约 60 毫秒是从包长算的，日志里没有逐个包的间隔"。

右下角另一行小字：搭法是三个命名空间加虚拟网卡，来回 20 毫秒，不是真实网络；发包的都是正常程序，没有自己造包。

配色同图 A：改过的内核那一栏线上的小方块用蓝色；没改的内核上攒着的数据用橙色；数字标签用紫色。

## 图 C

不画。这一节七轮实验的搭法和数据走的路相同，只有参数不同（自动合并开关、TCP_NODELAY、server 是否 read、初始拥塞窗口），都放进图 B 的条形图里。
