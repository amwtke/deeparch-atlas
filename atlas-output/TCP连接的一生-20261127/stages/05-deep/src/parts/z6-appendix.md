## 实验备查

这一篇用到的源码、补丁、脚本和日志都在这份草稿旁边的 `src/` 目录里。正文里的数对不上的时候，以日志为准。

### 目录里有什么

| 目录或文件 | 里面是什么 |
|---|---|
| `src/linux-7.0/` | 正文引用到的源码文件，原样取自 kernel.org 的 linux-7.0（§2.1） |
| `src/patches/` | 十二个补丁，`NN-名字.patch`，每个只改一处或者相关的几处（§4） |
| `src/kernel/` | 编内核、装内核、只启动一次的四个脚本（§2.2） |
| `src/exp/NN-名字/` | 每个实验一个目录：`run.sh`、用到的小程序、`logs/`、结果记录 `RESULT.md` |
| `src/exp/00-walk/` | §3 的函数跟踪：echo 实验在没改的内核上跑三遍 |
| `src/05-check-excerpts.py` | 把正文里的源码摘录和源码文件逐字比对（§2.3） |
| `src/figs/` | 画每张图的脚本，运行后写出 `pics/` 里同名的图 |

### 每个实验跑了几遍

每个实验的 `RESULT.md` 开头写着日期、遍数、日志文件和脚本改过的地方。下面是汇总。

| 节 | 目录 | 改过的内核 | 小程序和跟踪脚本 | 两种内核各跑几遍 |
|---|---|---|---|---|
| §3 | `00-walk` | 不改，只用 7.0.0-lab00 | `echo_server.c`、`echo_client.c`、`gen_bt.py` | 3 遍 |
| §5 | `01-objects` | 7.0.0-lab01 | `bulk_client.c`、`slow_server.c`、`trace.bt` | 各 3 遍 |
| §6 | `02-lookup` | 7.0.0-lab02 | `lk_client.c`、`lk_server.c`、`lookup.bt`、`chain.bt` | 各 3 遍，每遍四档连接数 |
| §7 | `03-skb` | 7.0.0-lab03 | `xfer.py`、`count.bt`、`alloc.bt` | 各 3 遍，每遍计时 3 次 |
| §8 | `04-softirq` | 7.0.0-lab04 | `flood.c`、`sink.py`、`ticker.c`、`napi.bt` | 60 条规则：不开跟踪各 3 遍，开跟踪各 3 遍；300 条规则：不开跟踪各 3 遍，开跟踪各 1 遍 |
| §9 | `05-backlog` | 7.0.0-lab05 | `stuck_reader.c`、`tcp_client.py`、`probe.bt` | 各一套，三个场景每个 2 遍 |
| §10 | `06-acceptq` | 7.0.0-lab06 | `acq_listen.c`、`acq_conn.c` | 各 2 遍，每遍三个步骤 |
| §11 | `07-fastrexmit` | 7.0.0-lab07 | `xfer.py`、`counters.py`、`summarize.py` | 各 2 遍，每遍两种设置；改过的内核另加 1 遍带跟踪的 |
| §12 | `08-cwnd` | 7.0.0-lab08 | `xfer.py` | 各 2 遍，每遍四个步骤 |
| §13 | `09-sndbuf` | 7.0.0-lab09 | `sndbuf_client.py`、`sndbuf_server.py`、`skmem_sum.py` | 默认设置各 2 遍，调低全机上限的各 2 遍 |
| §14 | `10-probe0` | 7.0.0-lab10 | `zwclient.py`、`zwserver.py`、`drive.py` | 各 2 遍；改过的内核另加 1 遍观察 240 秒的 |
| §15 | `11-nagle` | 7.0.0-lab11 | `nl_client.c`、`nl_server.c`、`pcap_stats.py` | 各 2 遍，每遍七轮设置 |
| §16 | `12-tso` | 7.0.0-lab12 | `xfer.py` | 各 2 遍，每遍两种网卡设置，每种计时 3 次 |

### 要重跑的话

1. 准备一台能随时重装的 Linux 虚拟机，不要用有别的用处的机器：§8 的补丁对全机生效，§13 的实验会把全机的 TCP 内存冲到上限的十几倍。
2. 用 `src/kernel/` 里的脚本编出 7.0.0-lab00 和要用的 7.0.0-labNN，装进虚拟机。
3. 用 `boot-once.sh` 让虚拟机下一次启动用指定的内核。再下一次启动会回到发行版内核。
4. 在虚拟机里进 `src/exp/NN-名字/`，没改的内核上运行 `run.sh base`，改过的内核上运行 `run.sh mod`。
5. 日志写在 `logs/` 里，最要紧的数在 `logs/base-summary.txt` 和 `logs/mod-summary.txt`。

所有实验只用普通的 socket 和 `ip`、`tc`、`ethtool`、`sysctl` 这些配置命令，没有自己造包、改包的程序（§2.5 第 6 条）。
