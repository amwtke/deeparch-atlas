# Q1 断网时杀掉进程：结果

脚本 `run.sh`，日志在 `logs/`。整套跑了两遍：第一遍的日志和汇总是 `logs/<步骤>.log`、`logs/summary.txt`，第二遍是 `logs/<步骤>.run2.log`、`logs/summary.run2.txt`。原始的 strace、tcpdump、程序自己的记录在 `logs/raw/`、`logs/raw.run2/`。
时间点：T0 是 `ip_forward=0` 的时刻；T0 之后第 10 秒客户端写 `are you there`（14 字节）；第 12 秒 kill -9（或 kill -STOP，或什么都不做）；第 30 秒恢复转发。下面的"第几秒"都是相对 T0。
实验机内核 7.0.0-38-generic。QUIC 用 quiche（提交 499e8a28），两个程序是自己写的 `../qecho/`，空闲超时 60 秒。

## 一张表

"行"指 `logs/summary.txt` 的行号（第二遍的数在 `summary.run2.txt` 同一行号附近，下面直接写两遍的数）。

| 步骤 | 看的是什么 | 第一遍 | 第二遍 | 在哪里 |
|---|---|---|---|---|
| tcp-kill | 杀进程后、恢复转发前，client 网卡发出的包数 | 3 个（第 13.31、16.57、23.48 秒） | 3 个（13.33、16.60、23.38 秒） | summary.txt 第 2 行；tcp-kill.log 第 55 到 65 行 |
| tcp-kill | 服务端读到 are you there 的字节数 | 14 | 14 | summary.txt 第 5 行 |
| tcp-kill | 从恢复转发到服务端读到的秒数 | 6.78 | 6.68 | summary.txt 第 6 行 |
| quic-kill | 杀进程后、恢复转发前，client 网卡发出的 UDP 包数 | 0 | 0 | summary.txt 第 10 行 |
| quic-kill | 恢复转发后 client 网卡发出的包数 | 0 | 0 | summary.txt 第 12 行 |
| quic-kill | client 命名空间里 UDP socket 还在不在 | 杀掉后 ss -uanp 是空的 | 同 | quic-kill.log 第 47 到 48 行 |
| quic-kill | 服务端读到 are you there 的字节数 | 0（服务端 rx_total=6，只有 hello） | 0 | summary.txt 第 15 行；quic-kill.log 第 73 行 |
| quic-kill | 服务端那条连接怎么结束的、第几秒 | 空闲超时，timed_out=true，第 59.02 秒 | 第 59.02 秒 | summary.txt 第 18、19 行 |
| quic-nokill | 杀进程那一步没动，第 12 秒到恢复转发之间 client 网卡的包数 | 8 个（4 次重发，每次 2 个包） | 6 个（3 次重发） | summary.txt 第 23 行 |
| quic-nokill | 从恢复转发到服务端读到的秒数 | 17.65 | 3.17 | summary.txt 第 29 行 |
| quic-nokill | 回声回来没有 | 回来了 | 回来了 | summary.txt 第 30 行 |
| quic-stop | 暂停期间 client 网卡的包数 | 0 | 0 | summary.txt 第 36 行 |
| quic-stop | 从恢复转发到服务端读到的秒数（第 35 秒才 kill -CONT） | 5.02 | 5.11 | summary.txt 第 42 行 |
| quic-stop | 回声回来没有 | 回来了 | 回来了 | summary.txt 第 43 行 |

两遍一致的：有没有包、读到没读到、连接怎么结束。不一致的：quic-nokill 从恢复转发到读到的秒数（17.65 对 3.17），以及断网期间重发的次数（4 对 3）。原因是两遍的重发时刻落在恢复转发时刻的哪一侧不同，见下面 quic-nokill 一节。

## tcp-kill

进程被杀以后，没有进程的那条连接还留在 client 这台机器的内核里，状态是 FIN-WAIT-1，发送队列里还有 15 个字节没送出去（14 个字节的数据加一个 FIN），`ss -p` 那一列是空的。内核接着重发，相邻两次的间隔约 0.21、0.21、0.41、0.81、1.66、3.26、6.91、13.32 秒（第 10.01 秒第一次发出，之后各次是第 10.22、10.43、10.84、11.65、13.31、16.57、23.48、36.80 秒），从第三次起每次翻倍。

来自 tcp-kill.log 第 38 到 41 行（杀进程后的 ss -tanpi；第 41 行是这条连接的内部数值，这里没贴，retrans 的数和 backoff:3 在那一行）：

```
$ ip netns exec client ss -tanpi
State      Recv-Q Send-Q Local Address:Port  Peer Address:PortProcess
FIN-WAIT-1 0      15          10.0.1.2:41820     10.0.2.2:9000       
```

来自 tcp-kill.log 第 54 到 65 行（client 网卡上从断网第 10 秒起的包；杀进程在第 12.04 秒，恢复转发在第 30 秒）：

```
1796744922.642351 IP 10.0.1.2.41820 > 10.0.2.2.9000: Flags [P.], seq 7:21, ack 7, win 126, options [nop,nop,TS val 2328862038 ecr 4031582381], length 14
1796744922.846287 IP 10.0.1.2.41820 > 10.0.2.2.9000: Flags [P.], seq 7:21, ack 7, win 126, options [nop,nop,TS val 2328862242 ecr 4031582381], length 14
1796744923.054430 IP 10.0.1.2.41820 > 10.0.2.2.9000: Flags [P.], seq 7:21, ack 7, win 126, options [nop,nop,TS val 2328862450 ecr 4031582381], length 14
1796744923.463476 IP 10.0.1.2.41820 > 10.0.2.2.9000: Flags [P.], seq 7:21, ack 7, win 126, options [nop,nop,TS val 2328862859 ecr 4031582381], length 14
1796744924.275310 IP 10.0.1.2.41820 > 10.0.2.2.9000: Flags [P.], seq 7:21, ack 7, win 126, options [nop,nop,TS val 2328863671 ecr 4031582381], length 14
1796744925.935124 IP 10.0.1.2.41820 > 10.0.2.2.9000: Flags [P.], seq 7:21, ack 7, win 126, options [nop,nop,TS val 2328865330 ecr 4031582381], length 14
1796744929.202224 IP 10.0.1.2.41820 > 10.0.2.2.9000: Flags [P.], seq 7:21, ack 7, win 126, options [nop,nop,TS val 2328868597 ecr 4031582381], length 14
1796744936.110845 IP 10.0.1.2.41820 > 10.0.2.2.9000: Flags [P.], seq 7:21, ack 7, win 126, options [nop,nop,TS val 2328875506 ecr 4031582381], length 14
1796744949.423500 IP 10.0.1.2.41820 > 10.0.2.2.9000: Flags [P.], seq 7:21, ack 7, win 126, options [nop,nop,TS val 2328888819 ecr 4031582381], length 14
1796744949.423957 IP 10.0.2.2.9000 > 10.0.1.2.41820: Flags [P.], seq 7:21, ack 21, win 128, options [nop,nop,TS val 4031620208 ecr 2328888819], length 14
1796744949.423997 IP 10.0.1.2.41820 > 10.0.2.2.9000: Flags [R], seq 68698911, win 0, length 0
```

最后两行是服务端把 14 个字节原样写回，客户端内核发现没有进程要这份回声，发了一个 RST。服务端的 read 在 tcp-kill.log 第 73 行返回 14（strace 记的是 read 开始的时刻，read 返回的时刻是开始时刻加行尾的耗时）：

```
19341 1796744911.596787 read(4, "are you there\n", 1024) = 14 <37.826936>
19341 1796744949.423854 write(4, "are you there\n", 14) = 14 <0.000151>
```

"这段时间客户端有没有进程在做系统调用"：没有。`pgrep` 找不到进程，杀掉之后 client.strace 只有杀的那一刻的收尾行，没有新的系统调用（tcp-kill.log 第 29 到 36 行）。

## quic-kill

杀掉进程以后 client 网卡上一个包也没有；那个 UDP socket 随进程一起没了（`ss -uanp` 空）；服务端什么也没收到，rx_total 一直是 6（只有 hello）；服务端那条连接到空闲超时（60 秒）自己结束，在断网后第 59.02 秒，也就是 hello 之后 60 秒左右。恢复转发后观察了 80 秒，client 网卡上没有任何包，server 网卡上也一个包都没有（断网之后 server 网卡的抓包文件里没有任何包，包括恢复转发以后）。

来自 quic-kill.log 第 36 到 48 行：

```
$ pkill -9 -x qecho_client
# 断网第 13 秒：客户端进程还在不在、它又做了哪些系统调用
$ pgrep -x qecho_client || echo '(没有叫 qecho_client 的进程了)'
run.sh: line 27: 19652 Killed                     ip netns exec client strace -f -ttt -T -e trace=socket,bind,sendto,sendmsg,recvfrom,recvmsg -o /lab/cmp/Q1-kill/logs/raw/quic-kill.client.strace /lab/cmp/quiche/target/release/examples/qecho_client 10.0.2.2:9000 10.0.1.2:0 2> /lab/cmp/Q1-kill/logs/raw/quic-kill.client.log < /lab/cmp/Q1-kill/logs/raw/quic-kill.in.fifo > /lab/cmp/Q1-kill/logs/raw/quic-kill.client.out 9>&-
(没有叫 qecho_client 的进程了)
$ ip netns exec client ps -o pid,stat,comm -C qecho_client || true
    PID STAT COMMAND
$ tail -n +27 quic-kill.client.strace   # (quic-kill.client.strace)
19656 1796744974.723326 +++ killed by SIGKILL +++
19655 1796744974.723353 +++ killed by SIGKILL +++
# client 这台机器上的 UDP socket 还在不在
$ ip netns exec client ss -uanp
State Recv-Q Send-Q Local Address:Port Peer Address:PortProcess
```

来自 quic-kill.log 第 73 行：

```
1796745021.708191 CLOSED conn#1 timed_out=true peer_error=None local_error=None rx_total=6
```

断网期间 client 网卡上的 UDP 包有 10 个，都在第 10.01 到 11.43 秒之间（写入后进程自己重发了 5 轮，每轮 2 个包，间隔大约翻倍），第 12.04 秒杀掉进程以后一个也没有。

## quic-nokill（对照）

不杀进程。断网期间客户端进程自己一次次重发，每次都是它自己调 `sendto`（quic-nokill.log 里 TIMEOUT-FIRED 之后紧跟 SENT，strace 里是 sendto，tcpdump 的包和 strace 的 sendto 一一对得上：第一遍断网期间 client 网卡 18 个包，strace 里 sendto 是 10+8=18 次）。从第 10.02 秒的第一次发送起，下一次分别在 10.06、10.14、10.29、10.59、11.18、12.36、14.72、19.43、28.84、47.66 秒，间隔 0.04、0.08、0.15、0.30、0.59、1.18、2.36、4.71、9.41、18.82 秒，每次翻倍。（来自 raw/quic-nokill.cap-client.txt 的时间戳减去 T0，T0 见 summary.txt 第 34 行。）

恢复转发在第 30 秒，下一次重发在第 47.66 秒才到，所以第一遍"从恢复转发到服务端读到"是 17.65 秒。第二遍重发的时刻是 10.01、10.06、10.16、10.34、10.71、11.44、12.89、15.79、21.60、33.19 秒，恢复转发后 3.2 秒就等到下一次重发，所以是 3.17 秒。两遍都是每次间隔翻倍，只是第二遍的起始间隔略大（0.05 对 0.04 秒），翻倍累积以后，第一遍在第 28.84 秒发了一次、下一次落到第 47.66 秒，第二遍在第 21.60 秒发了一次、下一次落到第 33.19 秒，恰好在恢复转发（第 30 秒）之后不远。起始间隔为什么差这 0.01 秒，我没有查。

来自 quic-nokill.log 第 94 行（服务端读到的时刻）：

```
1796745130.807564 RX conn#1 stream=0 bytes=14 fin=false total=20 text="are you there"
```

## quic-stop（对照）

第 12 秒 `kill -STOP`，恢复转发后第 5 秒 `kill -CONT`。暂停期间 client 网卡上没有包（暂停前最后的包是第 11.41 秒）。继续以后（第 35.03 秒）客户端立刻发出 3 个包，服务端读到，回声回来。从恢复转发到服务端读到是 5.02 秒（第二遍 5.11 秒），几乎等于暂停时间，也就是数据在进程继续运行的那一刻就送到了。

来自 quic-stop.log 第 92 行：

```
1796745179.078877 RX conn#1 stream=0 bytes=14 fin=false total=20 text="are you there"
```

## 和预计对一下

- tcp-kill：预计服务端恢复后读到 14 字节，第一篇量到 6.74 秒。实际 14 字节，6.78 秒和 6.68 秒，对得上。杀进程以后到恢复转发之前内核还发了 3 个包，是预计里没有数的，这是新量到的数。
- quic-kill：预计一个包也没有、服务端读不到、连接在空闲超时到点时自己结束。实际全部对上。结束的时刻是第 59.02 秒（从断网算），不是从最后一次收发算，因为空闲超时从 hello 的收发算起。
- quic-nokill：预计间隔越来越长、每次都是进程自己调 sendto、恢复以后送到。对上。预计里没有的是：从恢复到送到的时间取决于恢复转发落在重发间隔的哪里（留下的两遍是 17.65 秒和 3.17 秒；程序修改之前的一次试跑里还量到过 1.24 秒，那次的日志已经删掉，不作数，只在这里说一声）。
- quic-stop：预计暂停期间没有包、继续以后送到。对上。

## 没查清的

- quic-nokill 两遍的重发起始间隔是 0.04 秒和 0.05 秒，我没有读 quiche 里算探测超时的代码来解释这个差别，只看了数。
- quic-nokill 每次重发发出 2 个包（tcpdump 里同一时刻两个包），我没有解码包的内容，不知道第二个包是什么。
- QUIC 客户端被 kill -STOP 再 kill -CONT 以后，我自己写的客户端第一次试跑时 `poll` 返回 EINTR 被我的程序当成错误崩掉了。已经改成遇到 EINTR 就重新等（`qecho_client.rs`、`qecho_server.rs` 都改了），重新编译、全部重跑。留下的日志都是改过之后的。quic-stop.log 第 112 行能看到一次 `POLL-INTERRUPTED (EINTR), retry`。
