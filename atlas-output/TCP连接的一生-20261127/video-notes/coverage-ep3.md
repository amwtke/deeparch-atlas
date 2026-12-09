# 第 3 集 How 阶段 覆盖表（原文 1817~3283 行）

| 原文必讲项 | 画面载体 | 场景号 | 处理 |
|---|---|---|---|
| §0 三样东西（记录+两条路、两个队列、三个入口和锁、结论表） | text / ascii | 3、4、5、6 | 保留 |
| §1 总图 03-overview 五件事 | html_slide 03-overview | 7、8 | 保留，两场分上下半逐区讲 |
| 十二个零件名字表（编号 01~12） | ascii 两张表 | 9、10 | 保留，每个零件一句话 |
| §2.1 从 fd 到连接记录；三个对象；为什么不直接指 | html_slide 03-flow-h1-objects、03-shot-h1-objects；ascii；text | 11、12、13、14、15 | 保留 |
| §2.2 包怎么找记录（两次查表、第二集问题） | text | 16 | 保留 |
| §2.3 包的容器（H16 数据流图、实测、因为所以、第四篇核对两点） | html_slide 03-flow-h16-queues、03-shot-h16-queues；text | 17、18、19 | 保留 |
| §2.4 在谁的时间里；H2 十一次状态变化；两处说明 | text；html_slide 03-flow-h2-life、03-shot-h2-life | 20、21、22、23 | 保留 |
| §2.5 怎么读函数记录 | code_explain（实测，原文两行）；text | 24、25 | 保留；标志栏五栏表合并进口播 |
| §2.6 内核分几层 | ascii | 26 | 压缩为一表，口播一句话 |
| §3 一生总览，H2 对象在场 | html_slide 03-flow-h2-life | 27 | 保留；寄信类比回扣一句；独立的五站文字页不单列，并入此场 |
| §4 建：H3 数据流图、服务端启动、握手四阵、读法、为什么不在第一个包建大记录 | html_slide 03-flow-h3-build（两场）、03-shot-h3-build-a/b；ascii；text | 28、29、30、31、32、33、34、35 | 保留；shot-h3-build-c 不单放，内容并入四阵表 |
| §5 发：H4 发送数据流图、write 时刻表、读法、为什么是这几步、窗口不让发怎么办 | html_slide 03-flow-h4-send（两场）、03-shot-h4-roundtrip-b；ascii；text | 36、37、38、39、40、41、42 | 保留；Reactive Streams 只在此回扣一句，不再重复 |
| §6.1~6.2 收：H4 收包数据流图、五样东西、实测前后半 | html_slide 03-flow-h4-recv（两场）、03-shot-h4-roundtrip-a/c；ascii | 43、44、45、46、47、48、49、50 | 保留；乱序队列未单测，照实说 |
| §6.3 真网卡硬件中断（H14） | html_slide 03-flow-h14-nic、03-shot-h14-realnic-a；text | 51、52、53 | 保留 |
| §6.4 一把锁和待办队列（H15、伪代码） | html_slide 03-flow-h15-lock、03-shot-h15-lock；code_explain 伪代码 | 54、55、56 | 保留；定时器那段伪代码与「这套做法落在哪条硬条件」并入伪代码场的口播，不单列 |
| §6.5 几处取舍 | ascii | 57 | 压缩 |
| §6.6 确认回来底稿才删；H4 四阵图 | html_slide 03-shot-h4-roundtrip-d、03-flow-h4-roundtrip | 58、59 | 保留；第 3 阵逐行表并入口播；shot-e（第 5 阵）不放 |
| §6.7 对方回确认不等于读到；三层 | text；ascii | 60、61 | 保留 |
| §6.8 待办时确认发了没有（H19） | html_slide 03-flow-h19-backlog-ack、03-shot-h19-backlog-ack-b；ascii；text | 62、63、64、65、66、67、68 | 保留；shot-a、shot-c 不放（内容为两行统计）；第四种确认时机（6.7 起）不讲，实验为 0 次 |
| §7 关：H5 | html_slide 03-flow-h5-close、03-shot-h5-close-a；ascii；text | 69、70、71、72、73 | 保留；shot-b 不放 |
| §8 异常结束四种：H6 | html_slide 03-flow-h6-abnormal（两场）、03-shot-h6-abnormal-a；text | 74、75、76、77、78 | 保留；shot-b 不放 |
| §9 握手排队（H7、cookie、7.0 与通行说法、H17） | html_slide 03-flow-h7-queues、03-shot-h7-queues-a/b、03-flow-h17-accept-data、03-shot-h17-accept-data；ascii；text | 79、80、81、82、83、84、85、86、87、88、89、90 | 保留；2.1.53 / 2.2.0 的补充只讲了「第二处的加 1 更早」 |
| §10 重发两条路（H8） | html_slide 03-flow-h8-retransmit、03-shot-h8-retransmit-a/b；text；ascii | 91、92、93、94、95 | 保留 |
| §11 拥塞窗口（03-cwnd、H9） | html_slide 03-cwnd（两场）、03-shot-h9-cwnd-b；ascii | 96、97、98、99 | 保留；shot-a 不放（只有算法名一行） |
| §12.1~12.2 两个缓冲区（H10） | html_slide 03-flow-h10-buffers（两场）、03-shot-h10-buffers-a/b；text；ascii | 100、101、102、103、104、105、106 | 保留；Reactive Streams 对照不重复 |
| §12.3 程序一直不读（H20） | html_slide 03-flow-h20-noread（两场）、03-shot-h20-noread-d；text；ascii | 107、108、109、110、111、112、113、114、115 | 保留；shot-a/b/c 不放（数字在数据流图和表里） |
| §12.4 write 返回成功说明什么；H21 谁发的 | html_slide 03-flow-h21-who-sends（两场）、03-shot-h21-who-sends-b；ascii；text | 116、117、118、119、120、121、122、123 | 保留；shot-a、shot-c 不放 |
| §13 定时器一张表、保活（H11） | ascii 两张；html_slide 03-flow-h11-keepalive、03-shot-h11-timers；text | 124、125、126、127、128 | 保留 |
| §14 小包合并和延迟确认（H12） | text；html_slide 03-flow-h12-nagle、03-shot-h12-nagle；ascii | 129、130、131、132、133 | 保留 |
| §15 网卡一侧合并拆分（H13）、多核分包（H14-rps） | html_slide 03-flow-h13-offload、03-shot-h13-offload、03-flow-h14-rps、03-shot-h14-realnic-b；text；ascii | 134、135、136、137、138、139、140 | 保留；多队列网卡一句通行说法，照实说没测 |
| §16 数据一路上在哪排队（03-buffers、H18、十三处、三种做法、边界） | html_slide 03-buffers（三场）、03-shot-h18-buffers；ascii；text | 141、142、143、144、145、146、147、148、149、150 | 保留；原文「你列的四类」改成「常见的四类想法」 |
| §17 自己写的四百行和内核 | ascii 两张 | 151、152 | 保留 |
| §18 三个容易想错 | text | 153 | 保留 |
| §19 八条硬条件各落在哪 | ascii 两张 | 154、155 | 保留；socket 层与 TCP 的分法并入后一场口播 |
| §20 回到开头的问题；八个问题；三条架构思想 | ascii 两张；text | 156、157、158 | 保留；「答了六七成」说明是作者估计 |
| 待核表、实验备查 | 不讲 | — | 不讲：待核清单按任务书不讲；实验备查里和主线有关的几处（试跑差异、取调用栈漏一层、比例不稳）已在对应场景用一句话照实说，其余是脚本细节 |
| 导语（前两篇留给这一篇的问题；与前后集的关系） | spotlight | 1 | 保留 |
| 总结卡、预告 | html_slide；spotlight | 159、160 | 保留 |

本集 25 张手绘图（03-overview、03-buffers、03-cwnd 和 22 张 03-flow-*）全部用 html_slide 展示并逐区讲；终端留档图用了 28 张（共 41 张），未单放的见上表「处理」列，其中的数字在表格场景里引用。

## 相对原文的事实修正

- 无事实修正。两处取舍：(1) 原文 §6.2 的表写「+11.043 挂进接收队列」，示意图 03-flow-h4-recv 上写的是 +11.047，口播只用表里的 +11.043，不念图上这个时刻。(2) 原文 §16.1 里「你列的四类」「你的回答是……」几处，口播改成「一个常见的回答是……」，内容不变。

## 口播里还剩的英文词（去重）

write、read、accept、listen、connect、close、bind、fd、socket、echo、hello、TCP、UDP、IP、CPU、cookie、cubic、Reactive Streams、Python、Alan Cox（人名）；另有标志位字母 s、h、H、R（「标志栏第三个字符是 s」之类）。其中 hello、Python、s、h、H、R 不在任务书的「可以照常念」清单里，请主控试听；其余都在清单内。
