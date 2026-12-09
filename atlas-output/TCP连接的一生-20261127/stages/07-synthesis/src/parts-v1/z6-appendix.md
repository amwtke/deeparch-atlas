## 出处和备查

这篇文章的每个结论，后面要么跟着前六篇的节号，要么跟着源码或规范的行号。这里说明它们在哪、怎么核对。

### 六篇在哪

这一篇在 `stages/07-synthesis/` 下面。前六篇在它旁边的六个目录里，每个目录自带正文、图、脚本和日志。

| 篇 | 目录 | 正文 |
|---|---|---|
| 第一篇 | `stages/01-what/` | `01-what.md` |
| 第二篇 | `stages/02-why/` | `02-why.md`，附篇《三个窗口》 |
| 第三篇 | `stages/03-how/` | `03-how.md` |
| 第四篇 | `stages/04-origin/` | `04-origin.md` |
| 第五篇 | `stages/05-deep/` | `05-deep.md` |
| 第六篇 | `stages/06-comparison/` | `06-comparison.md` |

文中引的数和前六篇对不上的时候，以前六篇和它们的日志为准。

### 这一篇自己的目录

| 目录或文件 | 里面是什么 |
|---|---|
| `src/parts/` | 正文的各个部分；`src/07-assemble.py` 把它们拼成 `07-synthesis.md` |
| `src/sources/` | 正文引用到的源码和规范文件，原样取自各自的仓库，下面分 `linux/`、`rfc/` 等目录 |
| `src/notes/R-rtp.md` | 读实时音视频那几份规范时的笔记（§8.2） |
| `src/exp/wb/` | 脏页回写的五组实验（§9）：测试程序 `wbwrite.c`、采样脚本 `sample.sh`、`run.sh`、`run-w5.sh`、结果记录 `RESULT.md`、`logs/` |
| `src/figs/` | 画每张图的脚本，运行后写出 `pics/` 里同名的图 |
| `src/07-check-excerpts.py` | 把正文里的源码和规范摘录同原文件逐行比对 |

### 源码和规范的版本

| 对象 | 版本 |
|---|---|
| Linux | 7.0。讲 TCP 的部分和第五篇是同一份（kernel.org 的 `linux-7.0.tar.xz`）；§9 用到的 `mm/`、`fs/` 和文档里的十几个文件，取自 git.kernel.org 上 `v7.0` 这个标签 |
| lwIP、quiche、lxin/quic | 和第六篇是同一份，提交号见第六篇文末 |
| RFC | rfc-editor.org 上的纯文本版：3550、4585、4588、8834、8836、8888、9000、9001、9002 |

### §9 的实验和日志的对应

| 正文里的叫法 | 日志文件名的开头 | 遍数 |
|---|---|---|
| 实验一 | `W1-write-exit` | 2 |
| 实验二 | `W2-write-fsync` | 2 |
| 实验三 | `W4-expire`、`W4-expire-5s` | 各 2 |
| 实验四 | `W3-throttle` | 2 |
| 实验五 | `W5b-slow-throttle` | 2 |
| 实验五的对照 | `W5a-slow-default` | 2 |

实验机是一台虚拟机：arm64，4 核，4 GiB 内存，Ubuntu 26.04，内核 7.0.0-38-generic，ext4。两个汇总文件是 `logs/summary.txt` 和 `logs/summary.run2.txt`。

### 要重跑、要核对的话

1. 准备一台能随时重装的 Linux 虚拟机。把 `src/exp/wb/` 拷进去，以 root 运行 `run.sh`，再运行 `run-w5.sh`。日志写到 `logs/`。
2. 两个脚本只用普通的文件读写，加 `sysctl`、`strace` 和 cgroup 的 `io.max`。脚本结束时把改过的 sysctl 改回原值，删掉建的 cgroup。
3. 核对摘录：把 Linux 7.0 的源码放到一个目录下叫 `linux`，几份 RFC 放进 `rfc`，在 `src/` 下运行 `python3 07-check-excerpts.py <那个目录> ../07-synthesis.md`。
