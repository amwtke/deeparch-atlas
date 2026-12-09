## 备查

这一篇用到的源码、规范、存档、实验脚本和日志都在这份草稿旁边的 `src/` 目录里。正文里的数对不上的时候，以日志和原文件为准。

### 目录里有什么

| 目录或文件 | 里面是什么 |
|---|---|
| `src/sources/` | 正文引用到的源码和规范文件，原样取自各自的仓库，下面分 `lwip/`、`quiche/`、`kquic/`、`rfc/`、`linux/` 五个目录，各带原仓库的许可证文件 |
| `src/pages/` | 引用过的网页和论文的纯文本存档，每个文件开头是网址和抓取日期 |
| `src/notes/` | 三份调研笔记：`A-lwip.md`、`B-quic-quiche.md`、`C-kernel-quic.md` |
| `src/exp/qecho/` | QUIC 实验用的两个程序和编译办法 |
| `src/exp/Q1-kill/`、`src/exp/Q2-migrate/` | 两个实验：`run.sh`、`logs/`、结果记录 `RESULT.md` |
| `src/06-check-excerpts.py` | 把正文里的源码和规范摘录同原文件逐行比对（§2.2） |
| `src/06-check-quotes.py` | 把正文里引的话同存档逐句比对（§2.2） |
| `src/figs/` | 画每张图的脚本，运行后写出 `pics/` 里同名的图 |

### 四份源码的版本

| 对象 | 仓库 | 完整的提交号 | 日期 |
|---|---|---|---|
| lwIP | `github.com/lwip-tcpip/lwip` | `af676ca4fc19cdd4f2950a0ec3c8c2828ee7ef75` | 2026-12-04 |
| quiche | `github.com/cloudflare/quiche` | `499e8a28828880b43b9c1b4d4a8f9a85c5a98e39` | 作者日期 2026-11-17，进主分支 2026-11-27 |
| lxin/quic | `github.com/lxin/quic` | `34785c9038102ad31773e2fbfe34bfcf4b232781` | 2026-12-07 |
| Linux | kernel.org 的 `linux-7.0.tar.xz` | 和第五篇是同一份，校验值见第五篇 §2.1 | 2026-04-12 发布 |

三份规范是 rfc-editor.org 上 RFC 9000、9001、9002 的纯文本版。

### 存档的网页和论文

都是 2026-12-08 抓取的。

| 存档 | 来源 |
|---|---|
| `A-01-dunkels-mobisys2003.txt` | Adam Dunkels 2003 年的论文，USENIX MobiSys |
| `A-02-lwip-readme-web.txt` | lwIP 仓库的 README |
| `A-03-wikipedia-lwip.txt` | 维基百科的 lwIP 词条 |
| `A-04-ti-spma025.txt` | 德州仪器的应用手册 SPMA025 |
| `A-05-espressif-lwip.txt` | 乐鑫 ESP-IDF 文档里讲 lwIP 的一页 |
| `B-01-cloudflare-slice-of-quic.txt` | Cloudflare 博客：公开 quiche 的那一篇 |
| `B-02-google-quic-paper-abstract.txt`、`B-05-google-quic-paper-pdf.txt` | Google 2017 年 QUIC 论文的摘要页和全文 |
| `B-03-android-doh3.txt` | Google 安全博客：Android 的 DNS over HTTP/3 |
| `B-04-cloudflare-http3.txt` | Cloudflare 博客：HTTP/3 的过去、现在和将来 |
| `B-06-cloudflare-udp-gso.txt` | Cloudflare 博客：给 QUIC 加快 UDP 发包 |
| `C-01-lwn-quic-for-the-kernel.txt`、`C-05` 到 `C-08` | LWN 上关于内核 QUIC 的报道和补丁页 |
| `C-09-hwbusters-7-5.txt` | 一篇二手的新闻，正文没有把它当依据 |
| `C-04`、`C-11`、`C-12`、`C-14` 到 `C-17` | netdev 邮件列表存档（lists.openwall.net）：各版补丁的说明信、第 19 版的回复和收下的通知 |

### 两个实验跑了几遍

| 节 | 目录 | 步骤 | 遍数 |
|---|---|---|---|
| §5.4 | `Q1-kill` | `tcp-kill`、`quic-kill`、`quic-nokill`、`quic-stop` | 整套 2 遍；汇总在 `logs/summary.txt`、`logs/summary.run2.txt` |
| §5.6 | `Q2-migrate` | `tcp-readdr`、`quic-migrate` | 整套 2 遍；汇总同上 |

实验机是一台虚拟机：arm64，4 核，Ubuntu 26.04，内核 7.0.0-38-generic。`src/exp/qecho/BUILD.md` 里有装了哪些包、怎么取源码、怎么编。

### 要重跑的话

1. 准备一台能随时重装的 Linux 虚拟机，装第一篇的 `echo_server`、`echo_client`，照 `src/exp/qecho/BUILD.md` 编出 `qecho_server`、`qecho_client`。
2. 以 root 运行 `src/exp/Q1-kill/run.sh`、`src/exp/Q2-migrate/run.sh`，日志写到各自的 `logs/`。脚本每个步骤都会重搭三个网络命名空间。
3. 两个脚本都只用普通的 TCP 和 UDP socket，加 `ip`、`sysctl`、`tcpdump`、`strace`，没有自己拼包。
4. 核对摘录：把四份源码按上表的提交号取到一个目录下，分别叫 `lwip`、`quiche`、`kquic`、`linux`，三份 RFC 放进 `rfc`，再在 `src/` 下运行 `python3 06-check-excerpts.py <那个目录> ../06-comparison.md`。
