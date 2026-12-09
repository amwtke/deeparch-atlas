# 页缓存与脏页回写：四个小实验的结果

实验机：Linux 7.0.0-38-generic，4 核 4 GiB，ext4。虚拟机的磁盘是宿主机上的一个文件，写盘快慢只能看量级。每个实验跑两遍。日志在 logs/ 下，文中的行号都是日志文件里的行号。时间和 Dirty 来自 wbwrite（单调时钟）和 sample.sh（每 200 毫秒一行，时间取自 /proc/uptime），所以 Dirty 的数最多差 0.2 秒；整个实验短于 0.2 秒时采样看不到中间状态（见 W2）。

## 一、总表

两遍的数写成「第一遍 / 第二遍」。

| 实验 | 看的是什么 | 量到的数 | 日志行 |
| --- | --- | --- | --- |
| W1 write-exit，256 MiB，默认设置 | 最后一次 write 返回用时 | 44.4 ms / 41.6 ms | run1 第 356 行；run2 第 241 行 |
| | 进程退出时 Dirty | 262236 kB / 262224 kB（约 256 MiB，一点没被写掉） | run1 第 362 行；run2 第 247 行 |
| | 退出后 Dirty 开始降（比峰值低 1 MB 以上） | 14.8 s / 30.5 s | run1 第 367 行；run2 第 252 行 |
| | 退出后 Dirty 降到 1 MB 以下 | 50.8 s / 30.5 s | run1 第 366 行；run2 第 251 行 |
| | 退出后 nr_written 涨了 | 256.2 MiB / 256.1 MiB | run1 第 365 行；run2 第 250 行 |
| W2 write-fsync，256 MiB，默认设置 | 最后一次 write 返回，到 fsync 返回 | 43.7 到 143.5 ms，差 99.8 ms / 37.2 到 67.8 ms，差 30.6 ms | run1 第 71、73 行；run2 第 71、73 行 |
| | fsync 返回时 Dirty | 116 kB / 140 kB | run1 第 86 行；run2 第 86 行 |
| W3 throttle，background 8 MiB，上限 16 MiB，写 256 MiB | write 全部返回用时 | 203.2 ms / 136.0 ms | run1 第 100 行；run2 第 99 行 |
| | 单次 write 最长 | 7.953 ms / 7.281 ms | run1 第 102 行；run2 第 101 行 |
| | 超过 10 ms 的 write | 0 次 / 0 次 | run1 第 103 行；run2 第 102 行 |
| | 写的过程中 Dirty 最高 | 8264 kB / 5060 kB | run1 第 105 行；run2 第 104 行 |
| | strace 那一遍：超过 10 ms 的 write | 0 次 / 0 次（4096 次里） | W3-throttle.run1.strace.log 第 55 行；run2.strace.log 第 55 行 |
| W4 expire，8 MiB，默认 expire 30 s | 退出后 Dirty 开始降 | 30.5 s / 30.4 s | run1 第 339 行；run2 第 339 行 |
| W4 expire-5s，expire 设成 500 | 退出后 Dirty 开始降 | 10.0 s / 9.9 s | W4-expire-5s.run1 第 339 行；run2 第 343 行 |

W4 两个文件名是 W4-expire.run?.log 和 W4-expire-5s.run?.log。

## 二、各实验最能说明问题的原始日志行

W1，来自 W1-write-exit.run2.log。256 MiB 用 41.6 毫秒写完，进程退出；退出后 Dirty 一直是 262 MB 左右，到约 30 秒时一下子写光。

```
LAST_WRITE_RETURN t_ms=41.6 boot_s=55566.122
EXIT t_ms=41.6 boot_s=55566.122
t_after_exit=28.8s Dirty=262228 kB Writeback=0 kB nr_written=1558403
t_after_exit=29.9s Dirty=262268 kB Writeback=0 kB nr_written=1558403
t_after_exit=30.9s Dirty=4 kB Writeback=0 kB nr_written=1623970
```

W1 第一遍，来自 W1-write-exit.run1.log。同样的设置，这一遍不是一次写光：Dirty 在 14.8 秒左右开始一块一块往下掉，50 秒多才降到 1 MB 以下。

```
t_after_exit=4.3s Dirty=262236 kB Writeback=0 kB nr_written=1293719
t_after_exit=16.1s Dirty=250000 kB Writeback=0 kB nr_written=1296794
t_after_exit=22.4s Dirty=237716 kB Writeback=0 kB nr_written=1299866
t_after_exit=47.8s Dirty=212996 kB Writeback=0 kB nr_written=1306062
t_after_exit=51.0s Dirty=4 kB Writeback=0 kB nr_written=1359310
```

W2，来自 W2-write-fsync.run1.log。write 全部返回之后 fsync 又用了 99.8 毫秒；fsync 返回后第一个采样点 Dirty 只有 116 kB。

```
LAST_WRITE_RETURN t_ms=43.7 boot_s=55455.489
FSYNC_START t_ms=43.7
FSYNC_RETURN t_ms=143.5 boot_s=55455.588
t_after_exit=0.2s Dirty=116 kB Writeback=0 kB nr_written=1424869
```

W3，来自 W3-throttle.run1.log。阈值确实被压低了（nr_dirty_threshold 4096 页 = 16 MiB，background 2048 页 = 8 MiB），Dirty 没超过 8.3 MB，但 write 没有被明显卡住：256 MiB 用了 203 毫秒，最长一次 7.953 毫秒。

```
55456.88 72 0 1570890 1424909 4096 2048
55457.31 7556 4028 1617238 1469947 4096 2048
55457.53 8264 0 1636445 1488416 4096 2048
STATS writes=4096 max_write_ms=7.953 slow_over_10ms_count=0 slow_over_10ms_total_ms=0.0
```

（列：时间 Dirty kB Writeback kB nr_dirtied nr_written nr_dirty_threshold nr_dirty_background_threshold。）

W4，来自 W4-expire.run1.log 和 W4-expire-5s.run1.log。

```
W4-expire.run1.log   : 8 MiB 写完后 30.5 秒 Dirty 才开始降（见该文件 summary 第 339 行）
W4-expire-5s.run1.log: t_after_exit=9.8s Dirty=8200 kB Writeback=0 kB nr_written=1556273
                       t_after_exit=10.8s Dirty=140 kB Writeback=0 kB nr_written=1558323
```

（W4-expire-5s.run2.log 的 summary 是 9.9 秒，W4-expire.run2.log 是 30.4 秒；第二遍的原始每秒点也在各自日志的「退出之后每秒一个点」段里。）

## 三、和预计对一下

- W1：write 全部返回零点几秒，对（约 0.04 秒）。退出时 Dirty 接近 256 MiB，对，后台一点没写。退出以后降到 0 的时间预计几秒到几十秒：第二遍 30.5 秒对得上；第一遍 14.8 秒才开始降、50.8 秒才降完，比预计的上限还长一些。
- W2：fsync 比 write 全部返回晚，对，但只晚 31 到 100 毫秒，不是「晚得多」；fsync 返回时 Dirty 接近 0，对。
- W3：和预计不符。预计 write 明显变慢、有很多次超过 10 毫秒；实际一次都没有，只比 W1 慢到 136 到 203 毫秒（W1 是约 42 到 44 毫秒）。Dirty 峰值 8 MB 上下，没超过 16 MiB，这条对。
- W4：默认设置 30.4 到 30.5 秒开始降，和预计 30 秒上下一致。expire 改成 5 秒后是 9.9 到 10.0 秒，比预计的「5 到 10 秒」落在上沿；退出前后差一个 writeback 唤醒周期（5 秒）的量级，这个解释是推测，没有单独验证。

## 四、没查清的

- W1 第一遍为什么在 14.8 秒就开始降、而且是分几块降、50 秒才降完，第二遍却在 30.5 秒一次写光。两遍设置相同。不知道原因。
- W3 为什么没有被卡住。可以看到的是：写的过程中 nr_written 在涨，Dirty 被压在 8 MB 上下，而 256 MiB 只用了 0.14 到 0.2 秒，也就是虚拟磁盘吃得下这个写入速度（约 1 GB/s 以上），所以内核没有让 write 睡下去。这是从数字推出来的，没有用 tracepoint 验证。换成更慢的盘，结论可能不同。
- W2 里 fsync 为什么一遍用 100 毫秒、一遍只用 31 毫秒。不知道原因，可能和宿主机缓存有关，没有验证。
- W2、W3 的采样间隔是 200 毫秒，W2 整个过程不到 200 毫秒，所以 W2 表里「写的过程中 Dirty 最高」只有 116 到 140 kB，那不是真实峰值，只是采样漏掉了。W3 的 Dirty 峰值也只是 200 毫秒采样下看到的最高值。
- nr_written 是整个系统的计数，里面混着日志、元数据等别的写入，W1 里涨了 256.1 到 256.2 MiB，比 256 MiB 多出来的 0.1 到 0.2 MiB 应该是这些，没有核对。
- 「Dirty 开始降」的判据是比峰值低 1 MB 以上，用别的判据数会稍有不同。

## 五、W5：把写盘限到每秒 10 MiB

做法：在 /sys/fs/cgroup/wb-lab 建一个 cgroup（上一级的 subtree_control 里本来就有 io 和 memory，io 控制器能用），往 io.max 写 "253:0 wbps=10485760"（253:0 是 /dev/vda）。wbwrite 在这个 cgroup 里跑，写 256 MiB、每次 64 KiB、写完直接退出。W5a 用默认的脏页线（ratio 20 / 10），W5b 用 background 8 MiB、上限 16 MiB。每步两遍，脚本是 run-w5.sh，日志是 W5a-slow-default.run?.log、W5b-slow-throttle.run?.log、W5b-slow-throttle.run?.strace.log，建 cgroup 的过程在 W5-cgroup-setup.log，恢复和删除的结果在 W5-cleanup.log。

这一节的数里，退出后「降到 1 MB 以下」看的是 Dirty 加 Writeback 之和。限速写盘时脏页先从 Dirty 挪到 Writeback，再慢慢写出去，只看 Dirty 会误以为写完了（我第一次跑的时候就犯了这个错，那一版日志已经删掉重跑；W1 到 W4 里 Writeback 在相应时刻都是 0，不受影响）。

两遍的数写成「第一遍 / 第二遍」。

| 步骤 | 看的是什么 | 量到的数 | 日志行 |
| --- | --- | --- | --- |
| W5a slow-default | write 全部返回用时 | 43.4 ms / 45.6 ms | run1 第 249 行；run2 第 387 行 |
| | 单次 write 最长 | 0.073 ms / 0.094 ms | run1 第 251 行；run2 第 389 行 |
| | 超过 10 ms / 超过 150 ms 的 write | 0 次 / 0 次 | run1 第 252、254 行；run2 第 390、392 行 |
| | 写的过程中 Dirty 最高 | 262280 kB / 262224 kB | run1 第 255 行；run2 第 393 行 |
| | 退出后 Dirty 加 Writeback 降到 1 MB 以下 | 31.1 s / 55.6 s | run1 第 260 行；run2 第 398 行 |
| W5b slow-throttle | write 全部返回用时 | 24789 ms / 24444 ms | run1 第 396 行；run2 第 218 行 |
| | 单次 write 最长 | 419.5 ms / 62.9 ms | run1 第 398 行；run2 第 220 行 |
| | 超过 10 ms 的 write | 788 次，合计 19074 ms / 1681 次，合计 22612 ms | run1 第 399、400 行；run2 第 221、222 行 |
| | 超过 150 ms 的 write | 24 次 / 0 次 | run1 第 401 行；run2 第 223 行 |
| | 写的过程中 Dirty 最高 | 8268 kB / 8308 kB | run1 第 402 行；run2 第 224 行 |
| | 退出后 Dirty 加 Writeback 降到 1 MB 以下 | 36.3 s / 5.5 s | run1 第 407 行；run2 第 229 行 |
| W5b 带 strace 的一遍 | 最慢的 write；超过 150 ms 的次数 | 0.2109 s，2 次 / 0.0518 s，0 次 | W5b-slow-throttle.run1.strace.log 第 43、49 行；run2.strace.log 第 43、49 行 |

io.max 对回写起作用：cgroup 的 io.stat 里 253:0 的 wbytes 一直在涨（同一个 cgroup 在 W5a、W5b 的两遍里连续用，数是累计的）。例如 W5a 第一遍从 0 涨到 268439552（256 MiB），写下来用了约 31 秒，W5b 第一遍从 268439552 涨到 536944640，同样 256 MiB。

### 原始日志行

W5a，来自 W5a-slow-default.run1.log。write 43 毫秒就全部返回，Dirty 是 256 MiB；退出后脏页整批从 Dirty 挪到 Writeback，再按每秒约 10 MiB 往下降。

```
LAST_WRITE_RETURN t_ms=43.4 ...
t_after_exit=4.3s Dirty=262304 kB Writeback=0 kB nr_written=2279934
t_after_exit=9.7s Dirty=192 kB Writeback=221184 kB nr_written=2290175
t_after_exit=20.3s Dirty=196 kB Writeback=114688 kB nr_written=2316799
t_after_exit=30.9s Dirty=12 kB Writeback=8192 kB nr_written=2343486
```

W5a 第二遍，来自 W5a-slow-default.run2.log。同样的设置，这一遍 Dirty 一直压到 32 秒才开始往下走，之后又用了约 24 秒写完，合计 55.6 秒。

```
t_after_exit=25.6s Dirty=262228 kB Writeback=0 kB nr_written=2474880
t_after_exit=32.0s Dirty=73732 kB Writeback=172032 kB nr_written=2479005
t_after_exit=44.8s Dirty=8 kB Writeback=114688 kB nr_written=2511773
t_after_exit=51.1s Dirty=8 kB Writeback=49152 kB nr_written=2528157
```

W5b，来自 W5b-slow-throttle.run1.log。write 全部返回用了 24.8 秒，约 10.3 MiB 每秒，正好是 io.max 的速度；Dirty 压在 8 MB 上下。

```
STATS writes=4096 max_write_ms=419.543 slow_over_10ms_count=788 slow_over_10ms_total_ms=19074.3 slow_over_150ms_count=24
```

W5b 带 strace 的第一遍，来自 W5b-slow-throttle.run1.strace.log，最慢的五行：

```
write(3, "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"..., 65536) = 65536 <0.210878>
write(3, "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"..., 65536) = 65536 <0.206471>
write(3, "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"..., 65536) = 65536 <0.093794>
write(3, "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"..., 65536) = 65536 <0.077942>
write(3, "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"..., 65536) = 65536 <0.061996>
```

### 和预计对一下

- W5a：write 仍然很快返回（约 44 毫秒），对；退出以后慢慢写完，对，但用时是 31 秒和 55.6 秒，比预计的「二十多秒」长，因为写盘要等脏页满 30 秒才开始（第二遍明显，Dirty 到 32 秒才降），然后才是约 25 秒的限速写出。
- W5b：write 全部返回约 24.5 秒，对；很多次 write 被卡住，对（788 到 1681 次超过 10 毫秒，合计约 19 到 23 秒，几乎等于全部耗时）；Dirty 不超过 16 MiB，对（只到 8.3 MB）。单次最长接近 200 毫秒，只有第一遍对得上（419.5 毫秒，超过 150 毫秒 24 次；带 strace 那遍 211 毫秒，2 次）；第二遍最长只有 62.9 毫秒，一次也没超过 150 毫秒（带 strace 的第二遍 51.9 毫秒）。两遍不一致。

### 没查清的

- W5b 单次最长为什么第一遍有 400 多毫秒、第二遍只有 60 毫秒。两遍设置相同，不知道原因。
- W5a 两遍里 Dirty 开始往下的时间不同（第一遍约 5 秒就开始挪，第二遍约 30 秒）。W5a 第一遍和 W1 第一遍类似，不知道什么决定了这个时间。
- W5b 退出时还剩约 8 MB Dirty，第一遍等了约 36 秒才写完（要等脏页过期），第二遍 5.5 秒就写完了。没有查为什么。
- io.stat 的 wbytes 是整个 cgroup 的累计数，我没有逐步清零，每一步的增量是用开始前和结束后两行相减得到的，没有另外核对 W5a 第二遍和 W5b 第二遍的差。
- W5 的采样仍然是每 200 毫秒，单次 write 的耗时统计来自 wbwrite 自己，不受采样影响。
