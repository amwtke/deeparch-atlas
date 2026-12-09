## 实验备查

### 源码和规范

| 对象 | 版本 |
|---|---|
| Linux | 7.0。§3 用到的 `mm/`、`fs/` 和文档里的十几个文件，取自 git.kernel.org 上 `v7.0` 这个标签 |
| RFC | rfc-editor.org 上的纯文本版：3550、4585、4588、8834、8836、8888 |

引用到的文件原样放在 `src/sources/` 下面。读规范时的笔记是 `src/notes/R-rtp.md`。

### §3 的实验和日志的对应

脚本和日志在 `src/exp/wb/`：测试程序 `wbwrite.c`、采样脚本 `sample.sh`、`run.sh`、`run-w5.sh`、结果记录 `RESULT.md`、`logs/`。

| 文中的叫法 | 日志文件名的开头 | 遍数 |
|---|---|---|
| 实验一 | `W1-write-exit` | 2 |
| 实验二 | `W2-write-fsync` | 2 |
| 实验三 | `W4-expire`、`W4-expire-5s` | 各 2 |
| 实验四 | `W3-throttle` | 2 |
| 实验五 | `W5b-slow-throttle` | 2 |
| 实验五的对照 | `W5a-slow-default` | 2 |

实验机是一台虚拟机：arm64，4 核，4 GiB 内存，Ubuntu 26.04，内核 7.0.0-38-generic，ext4。两个汇总文件是 `logs/summary.txt` 和 `logs/summary.run2.txt`。

实验五第一次跑的时候，脚本只看"脏"的量、没看"正在写"的量，收尾收早了。改过以后整套重跑，文中用的是重跑的数。

### 要重跑、要核对的话

1. 准备一台能随时重装的 Linux 虚拟机。把 `src/exp/wb/` 拷进去，以 root 运行 `run.sh`，再运行 `run-w5.sh`。日志写到 `logs/`。
2. 两个脚本只用普通的文件读写，加 `sysctl`、`strace` 和 cgroup 的 `io.max`。脚本结束时把改过的 sysctl 改回原值，删掉建的 cgroup。
3. 核对摘录：把 Linux 7.0 的源码放到一个目录下叫 `linux`，几份 RFC 放进 `rfc`，在 `src/` 下运行 `python3 07-check-excerpts.py <那个目录> ../07-two-systems.md`。
