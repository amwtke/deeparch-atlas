# Q2 连接中途换掉客户端的地址：结果

脚本 `run.sh`，日志在 `logs/`。整套跑了两遍：第一遍 `logs/<步骤>.log`、`logs/summary.txt`，第二遍 `logs/<步骤>.run2.log`、`logs/summary.run2.txt`，原始的 strace、tcpdump、程序记录在 `logs/raw/`、`logs/raw.run2/`。
换地址的做法：先 `sysctl net.ipv4.conf.eth0.promote_secondaries=1`（否则删掉主地址时同网段的第二个地址会一起被删），再 `ip addr add 10.0.1.3/24`，再 `ip addr del 10.0.1.2/24`，默认路由没有丢（日志里 `ip route show` 为证），所以没有补。
实验机内核 7.0.0-38-generic。QUIC 用 quiche（提交 499e8a28），两个程序是 `../qecho/` 里自己写的。

## 一张表

"行"是 `logs/summary.txt` 的行号。两遍的数一致。

| 步骤 | 看的是什么 | 量到的数（两遍相同） | 在哪里 |
|---|---|---|---|
| tcp-readdr | 换地址后 20 秒内服务端读到的字节数 | 0 | summary.txt 第 1 行 |
| tcp-readdr | 换地址之后 client 网卡上发出的包数 | 0（连源地址都谈不上） | summary.txt 第 2、3、4 行 |
| tcp-readdr | 服务端连接记录条数（换地址前 / 新连接建好后） | 1 / 2 | summary.txt 第 5、6 行 |
| tcp-readdr | 新连接的 echo | 没有（见下面"新连接"） | summary.txt 第 7 行 |
| tcp-readdr | client 的 IpOutNoRoutes（换地址前 / 20 秒后） | 0 / 7 | summary.txt 第 8、9 行 |
| quic-migrate | 回声回来没有 | 回来了 | summary.txt 第 11 行 |
| quic-migrate | 写 are you there 到回声回来 | 1.7 毫秒（第二遍 2.8） | summary.txt 第 13 行 |
| quic-migrate | 从送迁移命令到回声回来 | 1123.2 毫秒（第二遍 1135.4），其中约 1.1 秒是脚本在迁移完成后故意等的 1 秒再写第二行 | summary.txt 第 12 行 |
| quic-migrate | 从送迁移命令到 MIGRATE ok | 3.0 毫秒（两遍都是 3.0） | summary.txt 第 14 行 |
| quic-migrate | server 网卡收到的包的源地址 | 迁移前 10.0.1.2:48311，迁移后 10.0.1.3:34356 | summary.txt 第 15、16 行 |
| quic-migrate | 服务端有没有新建连接 | 没有（NEW 只有一次，始终是 conn#1） | summary.txt 第 21 行 |
| quic-migrate | 客户端发包用的目的连接 ID | 迁移前 c644b2456a1b16fcfd33483003a75a24b2180c21，迁移后 5bc918537d37cb688eb425eb70976099df042a8c | summary.txt 第 18、19 行 |
| quic-migrate | 服务端"连接 ID 到连接"表的键 | 8 个，迁移前后同一批，没有增减（迁移后的目的连接 ID 本来就在表里） | summary.txt 第 22 行；quic-migrate.log 第 7 到 20 行 |
| quic-migrate | 路径验证花了几个来回 | 1 个来回，约 1 毫秒 | quic-migrate.log 第 66 到 79 行 |

两遍的连接 ID、端口是随机的，所以具体的值不同，但结构（8 个键、迁移后换成表里的另一个、没有新连接、1 个来回、从 10.0.1.2 变成 10.0.1.3）两遍完全一样。

## tcp-readdr

换地址以后，旧连接发不出去，也不会换地址：client 的 `ss` 里这条连接的本地地址一直是 10.0.1.2（这个地址已经不在任何网卡上），发送队列里有 14 个字节，`backoff` 从 2 涨到 6，20 秒里 client 网卡上一个包也没有，服务端读到 0 个字节，服务端的连接记录一直是原来那一条，什么也没收到。

client 的计数器里 `IpOutNoRoutes` 从 0 涨到 7，`TcpOutSegs` 从 4 涨到 11，也就是每次重发（共 7 次）内核都走了发送，但在 IP 层找不到路由（源地址 10.0.1.2 已经不是本机地址），包没有出网卡。`TcpRetransSegs` 和 `TcpExtTCPTimeouts` 一直是 0，我没有查清为什么这两个没有涨，见最后"没查清的"。

来自 tcp-readdr.log 第 105 到 108 行（写完第 20 秒时 client 上的连接记录，贴到连接那一行，下面的内部数值行没有贴）：

```
# 写完第 20 秒，两边的连接记录
$ ip netns exec client ss -tani
State Recv-Q Send-Q Local Address:Port  Peer Address:Port
ESTAB 0      14          10.0.1.2:54284     10.0.2.2:9000
```

来自 tcp-readdr.log 第 130 到 133 行（换地址后 client 的计数器，只贴前四个；其余的和"换地址前"一样，换地址前的在第 20 到 27 行）：

```
IpOutRequests                   4                  0.0
IpOutNoRoutes                   7                  0.0
TcpOutSegs                      11                 0.0
TcpRetransSegs                  0                  0.0
```

client 网卡的抓包在换地址之后到新连接建立之前是空的（tcp-readdr.log 第 124 到 127 行，只有命令行，没有任何包）。

新连接：另起一个 `echo_client`，它只能从 10.0.1.3 出去，三次握手成功，服务端 `ss` 里是两条记录：旧的 10.0.1.2:端口 和新的 10.0.1.3:端口，是互不相干的两份。但新连接发的 `hello2` 没有回声：第一篇的 `echo_server` 一次只处理一个连接，它还停在旧连接的 read 里，新连接只是在内核里握好了手，数据（7 字节）放在接收队列里没人读（服务端 `ss` 里 Recv-Q 是 7，LISTEN 那一行 Recv-Q 是 1）。所以"新连接收发一次"这一步没有做成，原因在 echo_server 的写法，不在网络。我没有换程序重做。

来自 tcp-readdr.log 第 141 到 156 行（新连接建好后两边的连接记录，第 3 列是 Recv-Q，内部数值行没有贴全）：

```
# 两边的连接记录(新连接建好以后)
$ ip netns exec client ss -tani
State Recv-Q Send-Q Local Address:Port  Peer Address:Port                                           
ESTAB 0      0           10.0.1.3:33306     10.0.2.2:9000
	 cubic wscale:9,9 rto:201 rtt:0.079/0.048 mss:1448 pmtu:1500 rcvmss:536 advmss:1448 cwnd:10 bytes_s
ESTAB 0      14          10.0.1.2:54284     10.0.2.2:9000
	 cubic wscale:9,9 rto:201 backoff:6 rtt:0.139/0.07 ato:40 mss:1448 pmtu:1500 rcvmss:536 advmss:1448
$ ip netns exec server ss -tani
State  Recv-Q Send-Q Local Address:Port Peer Address:Port                                           
LISTEN 1      16           0.0.0.0:9000      0.0.0.0:*    
	 cubic cwnd:10 unacked:1                                                                           
ESTAB  7      0           10.0.2.2:9000     10.0.1.3:33306
	 cubic wscale:9,9 rto:201 rtt:0.03/0.015 ato:40 mss:1448 pmtu:1500 rcvmss:536 advmss:1448 cwnd:10 b
ESTAB  0      0           10.0.2.2:9000     10.0.1.2:54284
	 cubic wscale:9,9 rto:201 rtt:0.048/0.038 ato:40 mss:1448 pmtu:1500 rcvmss:536 advmss:1448 cwnd:10 
```

## quic-migrate

客户端新开一个 UDP socket 绑到 10.0.1.3，用服务端事先给的备用连接 ID 探测新路径，1 个来回验证通过，迁移过去，同一条连接接着用，没有重新握手，回声照常回来。

客户端的记录和服务端的记录（来自 quic-migrate.log 第 64 到 79 行；第 66 到 73 行是客户端的，第 76 到 79 行是服务端的）：

```
# 送迁移命令之后客户端的记录
$ tail -n +12 quic-migrate.client.log
1796745493.020902 CMD migrate to 10.0.1.3:0 (cur dcid=c644b2456a1b16fcfd33483003a75a24b2180c21)
1796745493.021317 NEW-SOCKET bound 10.0.1.3:34356
1796745493.021637 PROBE-PATH local=10.0.1.3:34356 peer=10.0.2.2:9000 dcid_seq=1
1796745493.022097 SENT 10.0.1.3:34356 -> 10.0.2.2:9000 bytes=1350
1796745493.022990 PATH Validated local=10.0.1.3:34356 peer=10.0.2.2:9000
1796745493.023211 MIGRATE ok local=10.0.1.3:34356 peer=10.0.2.2:9000 dcid_seq=1 new dcid=5bc918537d37cb688eb425eb70976099df042a8c
1796745493.023548 ACTIVE-DCID changed c644b2456a1b16fcfd33483003a75a24b2180c21 -> 5bc918537d37cb688eb425eb70976099df042a8c
1796745493.023843 SENT 10.0.1.3:34356 -> 10.0.2.2:9000 bytes=53
# 送迁移命令之后服务端的记录
$ tail -n +18 quic-migrate.server.log
1796745493.022132 PKT conn#1 from=10.0.1.3:34356 dcid=5bc918537d37cb688eb425eb70976099df042a8c type=Short len=1350
1796745493.022356 PATH conn#1 New local=10.0.2.2:9000 peer=10.0.1.3:34356 -> probe_path
1796745493.023975 PATH conn#1 Validated local=10.0.2.2:9000 peer=10.0.1.3:34356
1796745493.024219 PATH conn#1 PeerMigrated local=10.0.2.2:9000 peer=10.0.1.3:34356
```

服务端新建连接、往"连接 ID 到连接"表里加第一个键（来自 quic-migrate.log 第 8 到 11 行；第 12 到 20 行是之后 7 次 new_scid 又各加一个键，第 20 行是 keys=8 的汇总）：

```
1796745485.948176 LISTEN 10.0.2.2:9000 idle_timeout=60s migration=allowed
1796745488.970813 NEW conn#1 from 10.0.1.2:48311; table += c644b2456a1b16fcfd33483003a75a24b2180c21 (client's first dcid was 6ab7081c774fe8a7a959e8ac8f6f868c)
1796745488.971066 TABLE after-new conn#1 keys=1 [c644b2456a1b16fcfd33483003a75a24b2180c21]
1796745488.971332 PKT conn#1 from=10.0.1.2:48311 dcid=6ab7081c774fe8a7a959e8ac8f6f868c type=Initial len=1200
```

server 网卡上的包（来自 quic-migrate.log 第 108 到 118 行）。迁移后源地址是 10.0.1.3.34356，不再是 10.0.1.2.48311：

```
# server 网卡上的包
$ tail -n +12 quic-migrate.cap-server.txt
1796745493.022029 IP 10.0.1.3.34356 > 10.0.2.2.9000: UDP, length 1350
1796745493.022752 IP 10.0.2.2.9000 > 10.0.1.3.34356: UDP, length 1350
1796745493.022871 IP 10.0.2.2.9000 > 10.0.1.2.48311: UDP, length 43
1796745493.023821 IP 10.0.1.3.34356 > 10.0.2.2.9000: UDP, length 53
1796745493.024568 IP 10.0.2.2.9000 > 10.0.1.3.34356: UDP, length 44
1796745494.142572 IP 10.0.1.3.34356 > 10.0.2.2.9000: UDP, length 57
1796745494.143130 IP 10.0.2.2.9000 > 10.0.1.3.34356: UDP, length 62
1796745494.143856 IP 10.0.1.3.34356 > 10.0.2.2.9000: UDP, length 44
$ ip netns exec client ss -uanp
```

有一个包是服务端发往旧地址 10.0.1.2.48311 的（43 字节，quic-migrate.log 第 112 行），在服务端往新路径发出第一个回包之后 0.12 毫秒发出，之后没有任何东西再发往旧地址。我没有解码它，不知道是什么内容。

回声（来自 quic-migrate.log 第 87 到 97 行）：

```
# 最后客户端的记录
$ tail -n +20 quic-migrate.client.log
1796745494.142194 TX-LINE stream=0 bytes=14 total=20 text="are you there"
1796745494.142608 SENT 10.0.1.3:34356 -> 10.0.2.2:9000 bytes=57
1796745494.143362 RX stream=0 bytes=14 fin=false total=20 text="are you there"
1796745494.143513 (since migrate command at 1796745493.021134)
1796745494.143901 SENT 10.0.1.3:34356 -> 10.0.2.2:9000 bytes=44
# 最后服务端的记录
$ tail -n +22 quic-migrate.server.log
1796745494.142682 RX conn#1 stream=0 bytes=14 fin=false total=20 text="are you there"
1796745494.142872 TX conn#1 stream=0 echo-bytes=14
```

## 和预计对一下

- tcp-readdr：预计旧连接发不出去或者发出去也回不来、服务端读不到、新连接是另一条记录。实际：旧连接发不出去（出网卡的包是 0），服务端读到 0 字节，服务端有两条连接记录。对上。预计里没有的：包没有出网卡的原因是 IP 层找不到路由（IpOutNoRoutes 涨了 7），不是发出去了被丢；新连接上的 hello2 没有回声，是因为 echo_server 一次只服务一条连接。
- quic-migrate：预计同一条连接接着用、不重新握手、迁移以后目的连接 ID 换了一个。实际全部对上：服务端只有一个 NEW，客户端的目的连接 ID 从 c644b245... 换成 5bc91853...，后者本来就在服务端那张表里（服务端一开始给了 7 个备用 ID，加握手时用的共 8 个），表迁移前后没有变化。

## 没查清的

- tcp-readdr 里 `TcpRetransSegs`、`TcpExtTCPTimeouts` 在 20 秒里一直是 0，可是 `ss` 里 backoff 涨到了 6，`IpOutNoRoutes` 涨了 7。我没有去读内核代码，不知道重发在没有路由时这两个计数器为什么不加。
- quic-migrate 里服务端发往旧地址的那个 43 字节的包是什么内容，没有解码。
- 没有试"客户端不通知库、直接换一个 socket 发"（NAT 重新绑定）那个附加步骤，因为 quic-migrate 一次就做成了，没有必要。
- tcp-readdr 的服务端 `echo_server` 一次只处理一个连接，所以"新连接收发一次"没有做成（见上）。
