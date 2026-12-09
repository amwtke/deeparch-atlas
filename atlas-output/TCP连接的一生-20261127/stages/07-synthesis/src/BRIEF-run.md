# 跑实验说明：《TCP 连接的一生 · 第七篇：收尾》

路径都相对于 `stages/07-synthesis/`。

## 1 你在做什么

第七篇里有一段，拿讲 TCP 用的问法去看 Linux 的页缓存和脏页回写。要在实验机上做四个小实验，量到的数会原样写进文章。两条底线：日志不许手改；不知道原因就写不知道。预计和实际不一样不是毛病，是结果，照实记。

TCP 一侧已经量过的、这里想找对应的四件事：

- write 返回只表示数据进了内核，不表示到了对方那里。
- 程序退出以后，内核接着把数据发完。
- 发送缓冲区有上限，满了 write 被卡住。
- 想确定对方收到了，要等确认。

## 2 硬规则

- 只做普通的文件读写：`open/write/fsync/close`，观察用 `/proc/meminfo`、`/proc/vmstat`、`/proc/<pid>/io`、`strace`、`iostat`（没有就 `apt-get install sysstat`）、`sysctl`。不写内核模块，不改内核，不直接读写块设备，不动分区和文件系统。
- 实验机是一台 Linux 虚拟机，名字是 `tcp-lab2`（arm64，4 核，4 GiB 内存，Ubuntu 26.04，内核 7.0.0-38-generic，根文件系统 ext4 在 `/dev/vda1`，空闲约 12 GB，已经开着）。进去执行命令的写法（在本机终端里）：

  ```
  cd /tmp && limactl shell tcp-lab2 sudo bash -c '<命令>' 2>&1 | grep -v level=warning
  ```

  往里送文件用 `limactl copy <本机文件> tcp-lab2:/tmp/…` 再在里面 `sudo cp`；取回文件反过来。
- 只许对 `tcp-lab2` 用 `limactl shell` 和 `limactl copy`。不许执行 `limactl` 的 stop、start、delete、edit、create、clone、disk 这些子命令。本机上还有别的虚拟机（`cg`、`tcp-lab`、`tcp-build`），一律不许碰。
- 实验机里所有东西放在 `/lab/wb/` 下，以 root 运行。测试文件写在 `/lab/wb/data/`，每一步做完删掉。全程占用的磁盘不超过 3 GB。
- 可以临时改的 sysctl 只有这几个：`vm.dirty_bytes`、`vm.dirty_background_bytes`、`vm.dirty_ratio`、`vm.dirty_background_ratio`、`vm.dirty_expire_centisecs`、`vm.dirty_writeback_centisecs`，以及 `vm.drop_caches`。脚本开头记下原来的值，结尾改回去（原来是 ratio 20 / 10，bytes 都是 0，expire 3000，writeback 500），并且用 `trap` 保证中途出错也改回去。结尾把改回以后的值打进日志。
- 不执行 git 的 add、commit、push。
- 交的文件（脚本、程序、RESULT.md）里不写本机的绝对路径和用户名，也不写实验机里带用户名的路径。日志里如果出现了这种路径，告诉我在哪个文件的哪一行，不要自己改日志。
- 已知的坑：这台机器的 `date +%6N` 会丢前导零，要用 `%N`；量时间用不会跳的时钟（`clock_gettime(CLOCK_MONOTONIC)`）；虚拟机的磁盘是宿主机上的一个文件，写盘的快慢只能看量级，不能当成真磁盘的数。

## 3 要写的程序

一个小的 C 程序 `src/exp/wb/wbwrite.c`（在实验机里用 `gcc -O2` 编）。参数：文件名、总字节数、每次 write 的字节数、结束方式（`exit`：写完直接退出；`fsync`：写完调一次 fsync 再退出）。每次 write 前后取单调时钟；往标准错误打带时间的记录：开始、每写满 16 MiB 一行（累计字节、离开始多少毫秒）、最后一次 write 返回的时刻、fsync 开始和返回的时刻（如果有）、退出的时刻。另外统计并打出：单次 write 用时的最大值、用时超过 10 毫秒的 write 有多少次、它们合计多少毫秒。

一个采样脚本（shell 就行），每 200 毫秒打一行：单调时间、`/proc/meminfo` 里的 `Dirty` 和 `Writeback`（kB）、`/proc/vmstat` 里的 `nr_dirtied`、`nr_written`、`nr_dirty_threshold`、`nr_dirty_background_threshold`。

## 4 四个实验

脚本 `src/exp/wb/run.sh`，日志写到 `src/exp/wb/logs/`。日志里 `$ ` 开头是实际执行的命令，`# ` 开头是脚本加的说明，其余是命令的原始输出；每个日志开头记一行 `uname -r` 和当时的六个 sysctl。每个实验开始前 `sync` 一次、`echo 3 > /proc/sys/vm/drop_caches` 一次，等 `Dirty` 降到 1 MB 以下再开始。

- W1 `write-exit`：默认设置。写 256 MiB（每次 write 64 KiB），写完直接退出。看：从开始到最后一次 write 返回用了多久；进程退出那一刻 `Dirty` 是多少；进程退出以后 `Dirty` 是怎么降下去的，每秒一个点，一直采到 `Dirty` 低于 1 MB 或者满 60 秒；这段时间里 `nr_written` 涨了多少页（合多少 MiB）。要回答的是：进程已经没有了，这些数据是不是还在被写到盘上，多久写完。
- W2 `write-fsync`：默认设置。同样写 256 MiB，写完调 fsync 再退出。看：最后一次 write 返回的时刻、fsync 返回的时刻，两者差多少；fsync 返回那一刻 `Dirty` 是多少。和 W1 的"write 全部返回用时"放在一起。
- W3 `throttle`：把 `vm.dirty_background_bytes` 设成 8388608（8 MiB）、`vm.dirty_bytes` 设成 16777216（16 MiB）。写 256 MiB，写完直接退出。看：write 全部返回用了多久（和 W1 比）；单次 write 最长多久、超过 10 毫秒的有多少次、合计多少；写的过程中 `Dirty` 最高到多少（和 16 MiB 比）；`strace -T -e trace=write` 抽几行最慢的 write（另跑一遍带 strace 的，数以不带 strace 的那一遍为准）。要回答的是：上限压低以后，write 是不是被内核卡住了，卡在哪个量级。
- W4 `expire`：默认的两个线，写一小块（8 MiB），写完直接退出，什么都不做，只采样。看：`Dirty` 在多少秒以后开始降（预计和 `dirty_expire_centisecs` 30 秒、`dirty_writeback_centisecs` 5 秒有关）。采 50 秒。再做一个对照：把 `vm.dirty_expire_centisecs` 设成 500（5 秒），同样写 8 MiB，看多少秒以后开始降。

每个实验跑两遍，两遍的数都留着（`logs/W1-write-exit.run1.log`、`.run2.log` 这样）。最后汇总 `logs/summary.txt`，一行一个 `名字=数值`，两遍各一份（`summary.run2.txt`）。

## 5 交什么

- `src/exp/wb/`：`wbwrite.c`、采样脚本、`run.sh`、`logs/`、`RESULT.md`。
- `RESULT.md` 的写法：先一张表（实验、看的是什么、量到的数（两遍）、数在哪个日志的哪一行）；然后每个实验贴最能说明问题的原始日志行（代码块，上面写来自哪个日志文件）；然后"和预计对一下"；最后"没查清的"。用中文白话写，不用加粗和斜体。

预计（写在这里是让你知道每一步想看什么，不是要你凑出来）：

- W1：write 全部返回只要零点几秒；退出时 `Dirty` 接近 256 MiB 或者已经被后台写掉一部分；退出以后 `Dirty` 在几秒到几十秒里降到 0。
- W2：fsync 比 write 全部返回晚得多；fsync 返回时 `Dirty` 接近 0。
- W3：write 全部返回明显变慢，有很多次 write 用时超过 10 毫秒；`Dirty` 不会比 16 MiB 高出很多。
- W4：默认设置下 30 秒上下开始降；改成 5 秒以后，5 到 10 秒开始降。

## 6 回话格式

不超过 14 行：

```
程序和脚本：src/exp/wb/（哪几个文件，各多少行；编译通过 / 没通过）
W1：三个最要紧的数（带日志文件名）；两遍一致 / 不一致
W2：……
W3：……
W4：……
和预计对不上的地方：……
做不成或者换了做法的地方：……
没查清的：……
sysctl 有没有改回原值（贴最后那几行）：……
日志里有没有出现带用户名的路径：……
```
