# Git 核心原理 · 第三篇：Git 内部是怎么做的

> 如何快速创建分支，如何快速切换分支，怎么支持切换分支的时候 文件也快速的切换。三大区域的功能是什么，如何支持git完成这些工作的。

第一篇看了 Git 是什么，第二篇问了为什么是这样，得到九条硬条件和三个想法。这一篇看这三个想法落在磁盘上是哪几样东西，以及每条常用命令怎么读写它们。做法是跟着一次完整的操作从头走到尾，一共六站：add、commit、建分支、切分支、合并、打包清理。每到一站，讲清三件事：读写了哪些文件，文件里记了哪些字段，遇到每个路径按什么规则决定动不动。

过程用小仓库实跑，数字用内核那棵树。这一篇不读 Git 的源码，也不逐字节解文件格式，这两样留到后面。文中的手册原文都取自实验用的 git 2.53.0，逐字核对过。

## 硬条件速查（C1~C9）

九条硬条件是第二篇 §7 定下的，编号不变。这里每条只留三行：内容、为什么不能再拆、这一篇里它管着什么。

#### C1·相邻版本大多相同

一次提交只改整棵树里很少的几个文件。内核 2005 年那段历史里，改动文件数的中位数是 1，而一棵树有 17291 个文件。
不能再拆：一次改动解决一件事，这是人写代码的方式。
这一篇里：没改的内容不重存，名字相同的目录不往里看，打包文件里相似的对象存差异。

#### C2·版本要记来源

每个版本必须记着它是从哪个或哪几个版本改来的。
不能再拆：没有这条信息，就没有「前一个版本」和「共同祖先」。
这一篇里：提交对象里的 parent 行；合并先靠它找共同祖先。

#### C3·一次改动跨多个文件

一次改动常常同时落在几个文件上，必须作为一个整体进入历史。
不能再拆：只进一半的状态不能用。
这一篇里：index 是下一次提交的完整清单，一个提交对应整棵树。

#### C4·没有人人可写的服务器

不存在一台所有参与者都能写、都得经过的机器。
不能再拆：谁有写权限是组织问题，上千人不可能都排队等一台机器或一个人。
这一篇里：六站的每一步都只读写本机的文件，没有一步需要连别的机器。

#### C5·历史必然分叉

两个人各自在同一个版本上提交，历史就分成两条，之后还要合并。
不能再拆：只要允许离线提交，分叉就一定发生。
这一篇里：分支文件、HEAD、合并的规则、index 里同一路径的三项。

#### C6·版本名没人发号

没有中心就没有全局计数器，名字只能由各人手里的内容算出来。
不能再拆：两个互不联系的人协商不出不撞的编号。
这一篇里：每个对象的名字是内容的 SHA-1；手写的小程序算出的名字和 Git 的一样。

#### C7·拿到的数据不可信

磁盘、网络、别人的机器都可能把数据弄坏或改掉，拿到手要能自己验。
不能再拆：这些环节都不在自己控制之内。
这一篇里：这一条主要在第二篇 §6.2 讲过；这一篇的小程序写出的对象，能通过 Git 自己的校验。

#### C8·文件上万操作频繁

仓库有上万个文件，每天几十次提交，每次操作只能花零点几秒。
不能再拆：文件数和提交数是项目本身的规模。
这一篇里：index 记录里的大小和时间、每个目录上次算出的名字；切分支只打开路径上的对象。

#### C9·随时会被打断

任何一步都可能被打断，打断之后仓库还得能用。
不能再拆：打断的时刻不由程序决定。
这一篇里：先写锁文件再改名；HEAD 和分支文件最后才改；没人指向的对象不马上删，日志保护被丢开的提交。

## §0 从第二篇走到这一篇：三样结构记住

结论：第二篇的三个想法，落在磁盘上是三样结构：对象库、index、引用。六条命令做的事，都是读写这三样和工作目录。记住这三样各有几块、各为什么存在，后面六站的细节就都有地方挂。

### §0.1 对象库：松散对象和打包文件

因为 C6·版本名没人发号、C1·相邻版本大多相同、C7·拿到的数据不可信，要解决的是：名字不用人发，同样的内容只存一份，拿到手能自己验。所以引入对象库：每个对象存成一个文件，文件名就是内容的哈希。这种一个对象一个文件的存法叫松散对象。

因为 C9·随时会被打断，对象只增不改；又因为 C1·相邻版本大多相同，时间一长库里有大量内容相近的对象，每个各占一个文件。要解决的是文件太多、相近的内容各存一份。所以再引入打包文件：把许多对象并进一个文件，相近的对象只存差异。没人指向的对象不马上删，按年龄清。

### §0.2 index：一个文件里的三块

因为 C8·文件上万操作频繁，要解决的是：不读全部文件就知道哪些改了，不读全部文件就能生成整棵树。所以 index 里给每个路径留一条记录，记着内容的名字和文件的大小、时间；又给每个目录记着上次算出的目录对象名。

因为 C3·一次改动跨多个文件，下一次提交需要一份完整的清单，这份清单就是 index 里的全部记录。

因为 C5·历史必然分叉，合并时两边可能改了同一个路径，要有地方同时放下共同祖先的、我方的、对方的三个版本。所以每条记录带一个编号，0 表示已经定下来，1、2、3 分别是这三个版本。

### §0.3 引用：分支文件、HEAD、日志

因为 C6·版本名没人发号，对象的名字是 40 位十六进制，人记不住；因为 C5·历史必然分叉，历史有不止一个头。要解决的是：给每个头一个人能用的名字，并且知道现在站在哪个头上。所以引入分支文件和 HEAD：分支文件里是一个提交的名字，HEAD 里写着当前是哪个分支。

因为 C9·随时会被打断，再加上人会做错操作，分支被挪走以后，它原来指着的提交要能找回来，而且不能被当成没用的东西清掉。所以引入日志：分支和 HEAD 每变一次，就在日志文件里追加一行，记下旧名字、新名字、谁、什么时候、为什么。

### §0.4 三样结构对照

| 结构 | 里面有什么 | 为什么存在 |
|---|---|---|
| 对象库 | 松散对象；打包文件 | 名字由内容算出，同内容只存一份，能自己验（C6·版本名没人发号、C1·相邻版本大多相同、C7·拿到的数据不可信）；只增不改（C9·随时会被打断） |
| index | 每个路径一条记录；每个目录上次算出的名字；合并时同一路径的三项 | 不读全部文件就能判断和生成（C8·文件上万操作频繁）；下一次提交的完整清单（C3·一次改动跨多个文件）；合并时放三个版本（C5·历史必然分叉） |
| 引用 | 分支文件；HEAD；日志 | 给历史的每个头一个名字（C5·历史必然分叉、C6·版本名没人发号）；改动留痕，被丢开的提交找得回来（C9·随时会被打断） |

三样之间的关系：引用里写着提交对象的名字；提交对象里写着根目录对象的名字和父提交的名字（C2·版本要记来源）；目录对象里写着下一层目录对象和文件对象的名字。index 记着下一棵树里每个路径的对象名。工作目录不在这三样之内，它是给编辑器和编译器用的普通文件，内容从 index 和对象库检出。

## §1 一张概览图

结论：六条命令各自只读写四个地方里的几个，没有哪一条要把四个地方都重写一遍。

![六站各读哪里、写哪里](pics/03-overview.svg)

从图上能读出五件事：

1. 横向是四个地方：工作目录、index、对象库、引用。纵向是六站。实心的格子表示这一站往那里写，虚线框表示只读，短横线表示不碰。
2. `git add` 和 `git commit` 把内容从左往右送：add 把文件内容送进对象库、把名字记进 index；commit 按 index 写出目录对象和提交对象，最后改引用。这两行就是你点名的三个时刻那张表。
3. `git branch` 只碰引用一个地方。
4. `git switch` 的方向和前两条相反：从引用找到目标，从对象库读，写 index 和工作目录，最后改 HEAD。
5. `git merge` 四个地方都动，但每个地方只动两边有差别的那部分。`git gc` 只整理对象库和引用，不碰工作目录和 index。

六站在后文的位置：

| 站 | 命令 | 这一站重点看什么 | 在哪一节 |
|---|---|---|---|
| 1 | `git add` | index 里的一条记录；什么时候重读文件内容 | §3 |
| 2 | `git commit` | 分支文件、HEAD、日志 | §4 |
| 3 | `git branch` | 分支是一个文件，或者汇总文件里的一行 | §5 |
| 4 | `git switch` | 读写顺序；只读路径上的对象；每个路径的判断规则；七种情形 | §6 |
| 5 | `git merge` | 共同祖先；四种合并；九种单路径情形 | §7 |
| 6 | `git gc` | 打包文件；没人指向的对象怎么清；日志的保护 | §8 |

六站走完之后，§9 把每条命令读哪里、写哪里、耗时取决于什么合成一张表，§10 用一个 44 行的小程序把对象的格式自己写一遍。

## §2 实验是怎么做的

结论：本篇的实验在第二篇 §2.1 的同一台 Linux 虚拟机上做，用 strace 看系统调用，用解析器读 index 文件。能重复的实验在全新目录里跑两遍，逐条核对结果。我在看到结果之前写了 14 条预测（P31 到 P44），其中 9 条完全对，5 条只对了一部分，没有一条被判为全错（§2.3）。

### §2.1 环境和做法

结论：虚拟机、系统、strace 和文件系统都和第二篇相同，git 是 2.53.0。确定性实验各跑两遍，结果里只有时间、inode 号、进程号和路径不同。

| 项目 | 取值 | 来源 |
|---|---|---|
| git | 2.53.0 | H1b-index-racy.log 第 4 行 |
| 引用的存放方式 | `default-ref-format: files`，即分支以文件存放 | H1b-index-racy.log 第 16 行 |
| 对象名算法 | `SHA-1: SHA1_DC` | H1b-index-racy.log 第 14 行 |
| 虚拟机、系统、strace、文件系统 | 虚拟机 git-lab，Ubuntu 26.04，strace 6.19，家目录在 ext4 上 | FACTS-how-index.md 第 3 行；第二篇 §2.1（strace 6.19 见 W2d-cvs-tree-ops-2005.log 第 6 行） |

做法有三条。

1. 确定性实验在两个全新目录里各跑一遍，比较两份日志。留在仓库里的是第 1 次运行的日志。
2. 被 strace 跟踪的 git 命令都带 `-c gc.auto=0 -c maintenance.auto=false`，免得后台维护进程混进记录（H2a-refs.log 第 2 行，H3a-switch-trace.log 第 3 行）。
3. index 文件用 03-index-ext.py 读（H1a-index-entry.log 第 5–11 行），它和第二篇的 02-index-ext.py 是同一类解析器。

两遍运行的对比：

| 日志 | 两遍对比 | 差别 | 来源 |
|---|---|---|---|
| H1a、H1b、H1c | 不逐字节相同 | 文件时间、ctime、mtime、inode 号、以当前时间为准的时间戳；git 打印纳秒字段不补零，位数不同。把所有数字遮掉以后，H1c 相同，H1a 和 H1b 只剩纳秒字段位数的差别 | FACTS-how-index.md 第 18 行 |
| H1d | 不逐字节相同 | 时间、inode、`ls-files --debug` 的纳秒数字；遮掉数字以后相同 | FACTS-how-index.md 第 85 行 |
| H2a | 不逐字节相同 | strace 里的进程号和目录名 run1、run2，三处用当前时间写的日志时间戳；归一化之后差别为 0 | FACTS-how-refs-switch.md 第 19 行 |
| H3a | 不逐字节相同 | 进程号、目录名、`checkout: moving from main to feature` 那一行的时间戳；归一化之后差别为 0。完整 trace 的系统调用顺序和行数（192）相同，只有写进 index.lock 的字节不同，因为 index 里存着文件的时间 | FACTS-how-refs-switch.md 第 20、22 行 |
| H3b | 不逐字节相同 | 只有锁文件路径里的 run1、run2；归一化之后差别为 0 | FACTS-how-refs-switch.md 第 21 行 |
| H3c、H3d | 逐字节相同 | 无（H3c 共 482 行） | FACTS-how-switch-cases.md 第 10、11、15 行 |
| H4a 到 H4f | 逐字节相同 | 无（H4a 的第一版脚本因为合并没有固定日期而不一致，固定日期后重跑，六份全部相同） | FACTS-how-merge.md 第 15 行 |
| H5a | 不逐字节相同 | 只有 2 行：工作目录路径出现在说明行和一条命令行里 | FACTS-how-pack-gc.md 第 14 行 |
| H5b | 不逐字节相同 | 工作目录路径，以及 `date` 和 `stat` 里的当前时间 | FACTS-how-pack-gc.md 第 15 行 |
| H5c | 不逐字节相同 | 只有 1 行：`reset` 那条日志的时间戳（1795281836 对 1795281837） | FACTS-how-pack-gc.md 第 16 行 |
| H5d、H5e | 各跑 1 次 | 在大仓库上只读测量，没有做两遍对比 | FACTS-how-pack-gc.md 第 8–9 行 |
| H6 | 逐字节相同 | 无 | FACTS-how-mini-git.md 第 3 行 |

所有提交、目录对象和文件对象的哈希在两遍里完全相同；脚本每次建好仓库以后核对了 `5e79627`、`30dd457`、`db00dc5`（FACTS-how-refs-switch.md 第 23 行）。

### §2.2 脚本和日志一览

结论：下表列出每个脚本、它产生的日志、日志显示什么和在本篇哪一节用到。三个辅助脚本不单独产生日志。

| 脚本 | 日志 | 显示什么 | 用在 |
|---|---|---|---|
| 03-how-index-entry.sh | H1a-index-entry.log | 只有一次提交的小仓库里，index 文件的结构、`ls-files --debug` 和 `stat` 的对照 | §3.1 |
| 03-how-index-racy.sh | H1b-index-racy.log | 只改 index 文件自己的修改时间，`git status` 什么时候重读文件内容，共 9 种情形 | §3.3 |
| 03-how-index-mtime-restore.sh | H1c-index-mtime-restore.log | 改内容、保持大小、把修改时间放回去，Git 发现不发现 | §3.4 |
| 03-how-index-unnoticed.sh | H1d-index-unnoticed.log | 对发现不了的改动试 7 种办法，以及起点状态的影响 | §3.4 |
| 03-how-refs.sh | H2a-refs.log | HEAD、分支文件、两个日志文件，建分支的系统调用，打包引用，分离 HEAD | §4.2、§5 |
| 03-how-switch-trace.sh | H3a-switch-trace.log | 一次 `git switch` 的读写顺序（strace） | §6.1 |
| 03-how-switch-objects.sh | H3b-switch-objects.log | 100 个文件的仓库里，切换时打开哪些对象 | §6.2 |
| 03-how-twoway-table.sh | H3d-twoway-table.log（手册原文存为 H3d-manual-twoway.txt） | 手册里 `git read-tree -m` 的规则表，逐行实测 | §6.3 |
| 03-how-switch-cases.sh | H3c-switch-cases.log | 七种切换情形和三个单文件恢复命令 | §6.4 |
| 03-how-switch-two-files.sh | H3e-switch-two-files.log | 同时改了两个文件时的切换；被拒之后的两种办法 | §6.4.1 |
| 03-how-switch-undo.sh、03-how-switch-undo-order.sh | H3f-switch-undo.log、H3g-switch-undo-order.log | 切换被拒之后撤销其中一个文件的改动：四种撤法；分两步撤的两种顺序 | §6.4.2 |
| 03-how-undo-recover.sh | H3h-undo-recover.log | 撤销之后改过的内容还找不找得回来：add 过和没 add 过两种 | §6.4.3 |
| 03-how-undo-two-versions.sh | H3i-undo-two-versions.log | 第二版 add 了、第三版没 add，两处都撤之后各还在不在 | §6.4.4 |
| 03-how-merge-ff.sh、-files、-lines、-conflict、-ninecases、03-how-rebase.sh | H4a 到 H4f | 快进合并、改不同文件、改同一文件不同行、冲突、九种逐文件情形、变基 | §7 |
| 03-how-gc-small.sh、03-how-prune-age.sh、03-how-reflog-protect.sh、03-how-pack-deltas.sh、03-how-commit-graph.sh | H5a 到 H5e | gc 后没人指向的对象去哪、按时间清理、日志的保护作用、打包文件里的差异、commit-graph 文件 | §8 |
| 03-how-mini-git.sh 和 03-mini-git.py | H6-mini-git.log | 手写程序算出的 5 个名字和 Git 比较 | §10 |
| 03-index-ext.py、03-trace-events.py、03-render-shots.py | 无 | 解析 index、从 strace 记录里筛事件、把日志片段画成终端图 | 各节 |

六个 FACTS-how-*.md 文件（index、refs-switch、switch-cases、merge、pack-gc、mini-git）按行号概括了这些日志。

### §2.3 预测对照

结论：14 条预测里，9 条完全对（P31、P33、P35、P36、P37、P39、P40、P43、P44），5 条只对了一部分（P32、P34、P38、P41、P42）。错的地方在各节里用「我原先的预测」三行写出，这里只给一句话。

| 编号 | 预测针对什么 | 结果 | 一句话 | 日志 |
|---|---|---|---|---|
| P31 | `git status` 什么时候重读文件内容 | 对 | 按整秒比较，九种情形都符合 | H1b-index-racy.log（§3.3） |
| P32 | 改内容、大小不变、修改时间放回去 | 一半对 | 默认配置下 Git 仍然发现；`core.trustctime=false` 且 inode 不变时发现不了。错的一半：我以为 `update-index --really-refresh` 能让它发现，实际不能 | H1c-index-mtime-restore.log 第 140–148 行（§3.4） |
| P33 | 打包引用 | 对 | `packed-refs` 里每个分支一行 | H2a-refs.log 第 99–104 行（§5.2） |
| P34 | 一次切换的读写顺序 | 部分对 | HEAD 最后改，和预测一致；没预测到 index.lock 一开始就创建，也没预测到文件对象在工作目录文件创建之后才读 | H3a-switch-trace.log 第 189–207 行（§6.1） |
| P35 | 切换时打开哪些对象 | 对 | 只打开改动路径上的对象；离开的那一边的目录对象也被读 | H3b-switch-objects.log 第 117–121、177–181 行（§6.2） |
| P36 | 手册规则表 | 对 | 第 1 到 21 行，25 次运行，全部一致；另有两种未跟踪文件的情形不在表里 | H3d-twoway-table.log 第 1023–1054 行（§6.3） |
| P37 | 合并的结果 | 对 | 合并结果符合；没预测到冲突时对象库里会多写两个对象 | H4d-merge-conflict.log 第 88–89 行、H4e（见 §7） |
| P38 | gc 后没人指向的对象 | 说中了没把握的一半 | 它进了单独的一个打包文件，旁边有 .mtimes 文件 | H5a-gc-small.log（见 §8） |
| P39 | 按时间清理 | 对 | 见 §8 | H5b-prune-age.log（见 §8） |
| P40 | 日志的保护作用 | 对 | 见 §8 | H5c-reflog-protect.log（见 §8） |
| P41 | 打包文件里同一文件的各版本 | 部分对 | 一份整存、五份存成 53 到 510 字节的差异；我猜整存的是「几 KB」，实际 44000 字节，而且是最旧的版本 | H5d-pack-deltas-2005.log 第 26–31、35–38 行（见 §8） |
| P42 | commit-graph 的作用 | 部分对 | 数提交 0.670 秒对 8.012 秒，和预测一致；只列哈希 2.596 秒，比我估的「约一秒」慢；列提交时间完全没有变快，我没预测到 | H5e-commit-graph-now.log 第 32、41、67 行（见 §8） |
| P43 | 手写程序算的名字 | 对 | 5 个名字和 Git 的相同 | H6-mini-git.log 第 75–80 行（见 §10） |
| P44 | 发现不了的改动能不能被存进去 | 对 | `add`、`add -A`、`commit -a` 都没有存下这份改动；没预测到「发现不了」的状态要求改动之前跑过一次 `git status` | H1d-index-unnoticed.log 第 22–24、54–55 行（§3.4） |

## §3 第 1 站 add：index 里的一条记录

结论：`git add` 在 index 里给每个路径记一条记录，里面有文件对象的名字，也有文件当时的大小和各种时间。`git status` 靠比这些记录来避免读文件内容；代价是改动被刻意藏起来时，Git 有可能发现不了（§3.4）。

### §3.1 一条记录里有什么

结论：只有一次提交的小仓库里，index 文件 245 字节，有 2 条记录和 1 块 TREE 扩展；每条记录里的 ctime、mtime、dev、ino、uid、gid、size 和 `stat` 打印的一一相同。

![index 文件里的三块内容](pics/03-index-anatomy.svg)

从图上能读出：

1. index 文件由文件头、每个路径一条的记录区、扩展区三块组成。文件头这一行是 `signature: DIRC  version: 2  entries: 2  file size: 245 bytes`（H1a-index-entry.log 第 6 行）。
2. 记录区里每条记录有三类内容：大小和时间（用来判断文件改没改）、文件对象的名字、路径。名字和路径在 `git ls-files -s` 里能看到：`100644 21c95519… 0	src/main.c`（H1a-index-entry.log 第 15 行）。
3. 扩展区这一次只有 TREE 一块，size=53，里面有 2 个节点：根（2 条记录、1 个子目录，`f50ddd4`）和 `src`（1 条记录，`ad2abc3`）（H1a-index-entry.log 第 7–11 行）。第二篇 §9.4 讲过这块扩展在 add 之后失效、commit 之后重新有效。
4. 图上最后一块校验值，本篇的日志没有单独显示。能看到的只有切换时往 index.lock 先写 305 字节、再写 20 字节（H3a-switch-trace.log 第 200–201 行）。
5. 图下方三条对应：大小和时间对应 C8·文件上万操作频繁；完整的记录清单对应 C3·一次改动跨多个文件；记录里的编号 0 到 3 对应 C5·历史必然分叉（编号 1 到 3 用在合并冲突时，见 §7）。

![index 文件的头和 TREE 扩展](pics/03-shot-h1a-index-header.svg)

手册对记录里这些字段的说明，摘两条：

> 32-bit ctime seconds, the last time a file's metadata changed this is stat(2) data

意思是：32 位的 ctime 秒数，是文件元数据最后一次变动的时间，这是 stat(2) 给出的数据。
来源：git 2.53.0 的手册 gitformat-index，M-gitformat-index.txt 第 60–61 行。

> 32-bit mtime seconds, the last time a file's data changed this is stat(2) data

意思是：32 位的 mtime 秒数，是文件内容最后一次变动的时间，这是 stat(2) 给出的数据。
来源：git 2.53.0 的手册 gitformat-index，M-gitformat-index.txt 第 66–67 行。

手册随后还依次列出 ctime 和 mtime 的纳秒部分、dev、ino、模式、uid、gid、文件大小、对象名和 flags，这里不再摘录。

![git ls-files --debug 和 stat 的对照](pics/03-shot-h1a-debug-and-stat.svg)

`src/main.c` 的记录和 `stat` 逐项对照：

| index 里的字段（`git ls-files --debug`） | `stat` 里的对应 | 是否相同 |
|---|---|---|
| `ctime: 1795281629:24352205`（第 24 行） | `Change: … 01:20:29.024352205`（第 37 行） | 相同，纳秒部分 024352205 |
| `mtime: 1795281629:24352205`（第 25 行） | `Modify: … 01:20:29.024352205`（第 36 行） | 相同 |
| `dev: 64769`，`ino: 1854072`（第 26 行） | `Device: 253,1`，`Inode: 1854072`（第 33 行） | 相同（推算：253 × 256 + 1 = 64769） |
| `uid: 502`，`gid: 1000`（第 27 行） | `Uid: 502`，`Gid: 1000`（第 34 行） | 相同 |
| `size: 76`，`flags: 0`（第 28 行） | `Size: 76`（第 32 行） | 大小相同；flags 在 stat 里没有对应 |

以上行号都在 H1a-index-entry.log。`stat` 还打印了访问时间（`Access`，第 35 行），它和 mtime 不同，index 里没有记它。什么都不改时 `git status --short` 没有输出，退出码 0（第 49–50 行）。

### §3.2 add 做的四步

结论：第二篇 §9.2.2 把 `git add` 拆成四步，本节只看第 4 步写进 index 的那条记录。

1. 按内容算名字：只看内容，不看文件名、目录、时间。
2. 到对象库里找有没有这个名字的文件。
3. 没有才写；已经有了就不写。
4. 把名字，连同文件当时的大小和各种时间，记进 index。

前三步在第二篇已经用日志展示过；第 4 步的记录在 §3.1 里已经看到。接下来的问题是：记录里的大小和时间，Git 在什么时候用、怎么用。

### §3.3 什么时候重读文件内容：按整秒比

结论：9 种情形支持这样一条规则：`git status` 看到 index 文件自己的修改时间（取整到秒）不晚于文件的修改时间（取整到秒）时，会重读文件内容；晚一秒或更多时不读。比文件晚 1 纳秒、仍在同一秒里，也读；正好落在下一整秒上，不读。

做法用平实的话讲：每种情形里，先把 `README.md` 和 `src/main.c` 的修改时间都设成 F（UTC 的 00:00:04.800000000），等 2 秒，跑一次 `git update-index --refresh`，让 index 里记录的 mtime 等于 F（H1b-index-racy.log 第 34 行：`mtime: 1767225604:800000000`）。然后只改 index 文件自己的修改时间 I，再在 strace 下跑 `git status --short`，数它打开了几个工作目录里的文件。脚本标题里的时间是 UTC，`stat` 打印的是 +0800，是同一时刻（第 38–39 行）。`core.trustctime` 和 `core.checkstat` 都没有设置（第 18–21 行，两条 `exit=1`）。

![H1b 情形 B：index 时间等于文件时间，打开 2 个文件，index 被重写](pics/03-shot-h1b-case-b.svg)

![H1b 情形 F：index 时间正好落在下一整秒，打开 0 个文件](pics/03-shot-h1b-case-f.svg)

![H1b 情形 G：比文件晚 1 纳秒，仍打开 2 个文件](pics/03-shot-h1b-case-g.svg)

九种情形：

| 情形 | index 文件的时间 I | 与 F（04.800000000）的关系 | 打开的工作目录文件数 | index 是否被重写 | 日志行 |
|---|---|---|---|---|---|
| A | 06.800000000 | 晚 2.0 秒（推算：06.8 − 04.8） | 0 | 否 | 38、43、45 |
| B | 04.800000000 | 相等 | 2 | 是 | 58、63–65、67 |
| C | 04.900000000 | 晚 0.1 秒，同一秒 | 2 | 是 | 80、85–87、89 |
| D | 05.100000000 | 晚 0.3 秒，下一秒 | 0 | 否 | 102、107、109 |
| E | 03.800000000 | 早 1.0 秒 | 2 | 是 | 122、127–129、131 |
| F | 05.000000000 | 晚 0.2 秒，正好下一整秒 | 0 | 否 | 144、149、151 |
| G | 04.800000001 | 晚 1 纳秒 | 2 | 是 | 165、170–172、174 |
| H | 04.999999999 | 晚 0.199999999 秒，同一秒 | 2 | 是 | 187、192–194、196 |
| J | 04.000000000 | 早 0.8 秒，同一秒 | 2 | 是 | 209、214–216、218 |

日志行都在 H1b-index-racy.log。「是否被重写」的依据：打开了文件的情形里，`.git/index` 的修改时间都变成了运行时的 2026-11-22（第 67、89、131、174、196、218 行）；没打开的情形里它停在 I（第 45、109、151 行）。九种情形里 `git status` 都没有输出。第二遍运行的打开个数和重写情况与第一遍相同（FACTS-how-index.md 第 50 行）。

读这张表：

1. 打开 2 个文件的情形，I 的整数秒都不大于 4（B、C、E、G、H、J）；不打开的，I 的整数秒是 5 或 6（A、D、F）。
2. G 和 H 说明：比文件晚、哪怕只晚 1 纳秒，只要还在同一秒里，就读。H（04.999999999）和 F（05.000000000）只差 1 纳秒，结果相反。
3. 这和第二篇 §6.3 在 17291 个文件上看到的是同一个规律：index 修改时间和文件在同一秒、晚 0.41 秒和 0.80 秒时仍然慢（0.380、0.382 秒），晚到下一秒才快（0.013 秒）（W5a2-status-touch-2005.log 第 93–118 行）。当时没法分辨「整秒」和「某个时间差阈值」。现在两个实验合起来看：时间差 0.80 秒仍然重读（第二篇），时间差 0.2 秒却不重读（情形 F），固定的时间差阈值解释不了这两件事，整秒规则能同时解释（推断，来自这两处日志的对比，没有读源码）。
4. 读文件内容的原因，日志只显示「index 时间不晚于文件时间（按整秒）就读」；Git 为什么这样设计，日志没有说明。

没有确定的：只在一种文件系统（虚拟机里的 ext4）和一个版本的 Git（2.53.0）上做过；没有读 Git 的源码，所以「按整秒」是九种情形支持的规则，不是对实现的描述。Git 自带的一份讲这件事的技术说明在这台虚拟机里没有安装，所以没有手册原文可摘（INDEX.md 里写着 M-racy-git.txt: NOT saved）。

### §3.4 只看大小和时间的代价：一个 Git 发现不了的改动

结论：默认配置下，改内容、保持大小、把修改时间放回去，Git 仍然发现，因为 ctime 变了。设置 `core.trustctime=false` 并且原地改写（inode 不变）以后，`git status` 和 `git diff` 都没有输出，也没打开文件，而文件内容的哈希 `8446d79` 和 index 里的 `21c9551` 不同。

先看默认配置。改内容用的是长度不变的替换（`hello` 换成 `HELLO`），再 `touch -d` 把 mtime 放回原值。两种改法都试了：`sed -i` 和 python 以 `r+b` 原地改写。

1. 两种改法之后，大小仍是 76，mtime 等于改之前，ctime 变晚（原地改写：ctime 从 01:20:58.320 变成 01:21:00.342，H1c-index-mtime-restore.log 第 84、98 行）。
2. `sed -i` 还换了 inode（`ino=1854565` 变成 `1854571`，第 7、21 行）；原地改写的 inode 没变（`1854667`，第 84、98 行）。
3. 默认配置下，两种改法 `git status` 都打印 ` M src/main.c` 并打开了 `src/main.c`（`sed`：第 28、31–32 行；原地：第 105、108–109 行）。

![原地改写，core.trustctime=false：status、diff 都没有输出，打开 0 个文件，--really-refresh 也没有输出](pics/03-shot-h1c-inplace-trustctime.svg)

关掉 ctime 比较以后，原地改写的结果（上图，H1c-index-mtime-restore.log 第 118–148 行）：`git hash-object` 给 `8446d79`，index 里仍是 `21c9551`（第 134–137 行）；`git status --short` 只打印 `exit=0`（第 140 行），打开的文件数是 0（第 142 行）；`git diff --stat` 没有输出（第 143–144 行）。

手册对这个设置的说明：

> If false, the ctime differences between the index and the working tree are ignored; useful when the inode change time is regularly modified by something outside Git (file system crawlers and some backup systems). See git-update-index(1). True by default.

意思是：设为 false 时，index 和工作目录之间 ctime 的差别被忽略；适用于 inode 变更时间经常被 Git 之外的东西（文件系统扫描程序、一些备份系统）改动的情况。默认是 true。
来源：git 2.53.0 的手册 git-config，M-git-config.txt 第 2011–2015 行。

![sed -i 换了 inode：即使 trustctime=false，status 仍打印 M，--really-refresh 打印 needs update](pics/03-shot-h1c-sed-trustctime.svg)

同样关掉 ctime 比较，但用 `sed -i`（inode 变了）时 Git 发现了：` M src/main.c`（第 63 行），打开 1 个文件（第 66 行）（H1c-index-mtime-restore.log 第 41–77 行，上图）。所以「发现不了」要同时满足：关掉 ctime 比较，并且 inode 没变。

我原先的预测：`core.trustctime=false` 且原地改写时 `git status` 发现不了，但 `git update-index --really-refresh` 能让 Git 发现。  
实测：`--really-refresh` 什么也没打印，退出码 0，接着的 `git status --short` 仍然没有输出（H1c-index-mtime-restore.log 第 145–148 行）。  
结论改成：这个状态下 `--really-refresh` 发现不了。让 Git 发现的是下面表里的 touch、重建 index、换回默认配置。

接着对「发现不了」的状态试了 7 种办法。每次从头重建仓库（用 `cp -a` 复制会换 inode），都从状态 Y 出发（下面解释），除第 7 种外检查用的都是 `git -c core.trustctime=false status --short`。

| 编号 | 做了什么 | 内容被发现了吗 | 决定性的行（H1d-index-unnoticed.log） |
|---|---|---|---|
| 1 | `git add src/main.c` | 没有：index 里仍是 `21c9551`，对象数仍是 5，status 没有输出 | 91–99 |
| 2 | `git add -A` | 没有，同上 | 135–143 |
| 3 | `git commit -a` | 没有：`nothing to commit, working tree clean`，退出码 1，`git log --oneline` 仍只有 `5e79627 first commit` | 179–191 |
| 4 | `git diff --stat` | `git diff` 没有输出；把 index 里的版本另存后直接比较，显示 1 行改动 | 227–233 |
| 5 | `touch src/main.c` 再 status | 发现，` M src/main.c` | 276–286 |
| 6 | 删掉 `.git/index`，`git reset -q`，再 status | 发现，` M src/main.c`；`reset` 之后 index 里仍是 `21c9551` | 322–331 |
| 7 | 默认配置的 `git status --short` | 发现，` M src/main.c` | 367–369 |

![尝试 1：git add 之后 index 仍是 21c9551，对象数仍是 5，status 没有输出](pics/03-shot-h1d-attempt-1-add.svg)

![尝试 4：git diff 没有输出，直接比较内容能看到 1 行改动](pics/03-shot-h1d-attempt-4-diff.svg)

![尝试 5：touch 之后 status 发现改动](pics/03-shot-h1d-attempt-5-touch.svg)

![尝试 7：默认配置的 status 发现改动](pics/03-shot-h1d-attempt-7-default.svg)

我原先的预测：`add`、`add -A`、`commit -a` 都不会把这份改动存进去。  
实测：三个命令之后 index 里的名字都没变，对象数都是 5，`commit -a` 报没有东西可提交（H1d-index-unnoticed.log 第 95、97、187、189、180–182 行）。  
结论改成：预测对。这一条没有要改的，要补的是下面这个我没预测到的前提。

意外的前提：「发现不了」的状态需要在改内容之前先跑过一次 `git status`。

| 起点 | 做法 | 改内容之后的 `git -c core.trustctime=false status --short` | 日志行 |
|---|---|---|---|
| X | 提交后没有跑过 status，直接原地改写并放回 mtime | 打印 ` M src/main.c`，inode 不变（1862454），大小 76 | 14–24（inode 见第 6、17 行） |
| Y | 提交后先跑一次 `git -c core.trustctime=false status --short`，再改 | 没有输出，退出码 0；inode 不变（1862503），大小 76，ctime 变晚 | 37–55（inode 见第 29、49 行） |

![起点 X：改之前没跑过 status，改动被发现](pics/03-shot-h1d-state-x.svg)

![起点 Y：改之前跑过一次 status，改动没被发现](pics/03-shot-h1d-state-y.svg)

日志只显示 X 和 Y 的结果不同，没有显示 index 文件的修改时间。推断，没有单独验证：这与 §3.3 的整秒规则一致，X 里 index 文件和被改的文件在同一秒，Git 重读内容并发现；Y 里先跑的那次 status 重写了 index，之后 index 的时间晚于文件时间，Git 就信任大小和时间。

这是不读文件内容的代价。C8·文件上万操作频繁 要求每次操作不能读每个文件，Git 的办法是信任大小和时间；信任的结果就是：大小和修改时间都被保持原样、又在 ctime 或 inode 上留不下痕迹时，改动发现不了。

### §3.5 小结

结论：index 里每条记录的大小和时间，让 `git status` 不用读文件内容；它的边界在 §3.3 和 §3.4 里都用日志划出来了。

1. 每条记录里的 ctime、mtime、dev、ino、uid、gid、size 和 `stat` 一一相同（§3.1）。
2. `git status` 在 index 文件的时间（整秒）不晚于文件的时间时重读内容；晚一秒或更多时不读（§3.3，九种情形，一种文件系统）。
3. 默认配置下，改内容、保持大小、放回修改时间，仍会被发现，因为 ctime 变了（§3.4）。
4. 关掉 ctime 比较、inode 不变、改动之前跑过一次 status，改动就发现不了；`add`、`add -A`、`commit -a` 都不会存下它；`touch`、重建 index、换回默认配置能让 Git 发现（§3.4）。
5. 这是 C8·文件上万操作频繁 付出的代价。

## §4 第 2 站 commit：目录对象、提交对象、分支文件和日志

结论：提交先写对象，最后才改分支文件，并在两个日志文件里各追加一行。对象的部分第二篇已经用实验讲过，本节补上分支文件和日志本身的样子。

### §4.1 写对象的顺序和只重算失效的目录

结论：写对象的顺序、index 里 TREE 记录的失效和重算、一次提交新增几个对象，第二篇都有实验，这里不重复。

1. 顺序：第二篇 §6.4 用 strace 整理出提交的十步，创建 `index.lock`、写三个对象、`index.lock` 改名成 `index`、创建 `HEAD.lock` 和 `refs/heads/main.lock`、追加两个日志、`main.lock` 改名成 `main`；分支文件只在第 9 步变（W4d-strace-commit.log 第 131 行）。
2. TREE 记录：第二篇 §9.4 的表里，`git add` 之后根和 `src` 两条记录失效（W4f-index-tree-small.log 第 42–47 行），提交之后重新有效（第 55–60 行）。
3. 新增对象：第二篇 §10.1 在 17291 个文件的树上改一行再提交，新增 6 个对象（W5b-commit-2005.log 第 57 行）。
4. 这三条对应 C1·相邻版本大多相同（没改的目录对象直接沿用）、C9·随时会被打断（分支文件最后改）。

### §4.2 HEAD、分支文件和两个日志文件

结论：`.git/HEAD` 里是一行 `ref: refs/heads/main`，分支文件里是一个 40 位的提交名字；每次分支变动，`.git/logs/HEAD` 和 `.git/logs/refs/heads/<分支名>` 各追加一行，每行有旧名字、新名字、身份、时间、说明五部分。

![只有 main 时的 HEAD、分支文件和两个日志文件](pics/03-shot-h2a-main-state.svg)

上图是两次提交之后、还没建别的分支时的状态（H2a-refs.log 第 4–20 行）：

1. `.git/HEAD` 的内容是 `ref: refs/heads/main`（第 5 行）。
2. `.git/refs/heads/main` 的内容是 `30dd457270450d83b3a5e1e71daaa237cf80ac44`，40 位十六进制（第 11 行）。第二篇 §10.6 在内核仓库上量过这类文件是 41 字节（W6d-branch-switch-now.log 第 37–45 行）；41 等于 40 位名字加一个换行（推算，本篇日志没有对这个小仓库的分支文件数字节）。
3. 此时 `.git/logs` 下有两个文件：`logs/HEAD` 和 `logs/refs/heads/main`（第 6–8 行）。两个文件的内容相同，都是两行（第 12–17 行）。
4. `git reflog` 打印的是同一段历史，只是名字缩短，并加上 `HEAD@{0}` 这样的序号（第 18–20 行）。

日志里的一行，用第 14 行（第二次提交）：

```
5e79627c3727b78a3fa7acf0bb86864026214ae1 30dd457270450d83b3a5e1e71daaa237cf80ac44 Demo User <demo@example.com> 1795226700 +0800	commit: second commit
```

从左到右五部分：旧名字（这次变动之前引用指向的提交，`5e79627…`）、新名字（变动之后指向的提交，`30dd457…`）、身份（`Demo User <demo@example.com>`）、时间（`1795226700 +0800`，秒数和时区）、说明（制表符之后的 `commit: second commit`）。第一次提交那一行（第 13 行）的旧名字是 40 个 0，因为那时分支还不存在。

手册对 `logs` 目录的说明：

> Records of changes made to refs are stored in this directory.

意思是：对引用所做的改动的记录存放在这个目录里。
来源：git 2.53.0 的手册 gitrepository-layout，M-gitrepository-layout.txt 第 225 行。

> Records all changes made to the branch tip named name.

意思是：记录对名为 name 的分支末端所做的全部改动。
来源：git 2.53.0 的手册 gitrepository-layout，M-gitrepository-layout.txt 第 231 行。

日志（reflog）里的一行记一次变动，所以后面用它找回丢掉的提交（见 §6.4 和 §8）。这里的日志和实验日志不是一回事，前者在 `.git/logs` 下，后者是我记录的输出文件。

### §4.3 小结

结论：提交的最后一步只改两样很小的东西：分支文件，和两个日志文件里各一行。

1. 分支文件里是 40 位的提交名字（H2a-refs.log 第 11 行）。
2. `logs/HEAD` 和 `logs/refs/heads/main` 各有一行新的，记着旧名字、新名字、身份、时间和说明（第 12–17 行）。
3. 这两步都在对象写完之后，对应 C9·随时会被打断。

## §5 第 3 站 建分支：一个文件，或者汇总文件里的一行

结论：建一个分支，写的是一个新的分支文件和一个新的日志文件，不写任何对象。分支也可以不是单独的文件：打包以后，每个分支是 `packed-refs` 里的一行。

### §5.1 建分支写了什么

结论：strace 里建分支只有三个事件：创建 `feature.lock`，创建日志文件，把 `feature.lock` 改名成 `feature`。`.git/objects` 下没有创建任何东西。

![建分支 feature 时 strace 里的事件、之后的文件和对象数](pics/03-shot-h2a-branch-trace.svg)

读这段输出（H2a-refs.log 第 55–70 行）：

1. 第 56 行：创建 `.git/refs/heads/feature.lock`，带 `O_CREAT|O_EXCL`。
2. 第 57 行：创建并追加 `.git/logs/refs/heads/feature`。
3. 第 58 行：把 `feature.lock` 改名成 `feature`。顺序是锁文件、日志文件、改名；分支文件的名字最后才出现，和 §4.1 的顺序一致。
4. 之后 `.git` 下多出 `logs/refs/heads/feature` 和 `refs/heads/feature` 两个文件（第 59–64 行）。
5. `feature` 里的名字和 `main` 里的相同，都是 `30dd457…`（第 11、66 行）；新日志只有一行，旧名字是 40 个 0，说明是 `branch: Created from main`（第 68 行）。
6. 建分支之后 `git count-objects -v` 是 `count: 9`（第 70 行）。

没有写入对象，这个结论有一部分是推出来的：脚本没有在建分支之前单独记一次对象数，所以「建分支前后都是 9」不是日志里直接对比的。推算：两个提交共 2 个提交对象、4 个目录对象、3 个文件对象，2 + 4 + 3 = 9，和第 70 行相符。直接的证据是第 55–58 行的事件清单里没有任何 `.git/objects` 下的创建。

### §5.2 分支不一定是单独的文件

结论：`git pack-refs --all` 以后，`.git/refs/heads` 下没有文件了，`.git/packed-refs` 里每个分支一行。之后在 feature 上再提交，单独的分支文件重新出现并带新名字，`packed-refs` 里 feature 仍是旧名字，Git 回答的是单独文件里的新名字。

![pack-refs 之后：refs/heads 下没有文件，packed-refs 每个分支一行](pics/03-shot-h2a-pack-refs.svg)

读 `pack-refs` 之后的输出（H2a-refs.log 第 97–110 行）：

1. `find .git/refs -type f` 没有输出（第 99–100 行；那一行的 `exit=0` 是后面 `sort` 的退出码）。
2. `.git/packed-refs` 有三行：文件头 `# pack-refs with: peeled fully-peeled sorted `（第 102 行），`db00dc5… refs/heads/feature`（第 103 行），`30dd457… refs/heads/main`（第 104 行）。
3. `git branch -v` 和 `git rev-parse feature main` 照常给出这两个名字（第 105–110 行）。

![pack-refs 之后再提交：feature 的单独文件重新出现](pics/03-shot-h2a-after-pack-commit.svg)

再提交一次以后（第 111–124 行）：

1. `find .git/refs -type f` 只列出 `.git/refs/heads/feature`（第 115–116 行）；`main` 没动，没有重新出现。
2. 这个文件的内容是 `a268b8ff93042b2f4c9d41da0005d646ae9857b4`（第 118 行）。
3. `packed-refs` 里 feature 仍是 `db00dc5…`（第 121 行）。
4. `git rev-parse feature` 回答 `a268b8f…`（第 124 行）。

手册对 `packed-refs` 的说明：

> records the same information as refs/heads/, refs/tags/, and friends record in a more efficient way.

意思是：用更有效的方式，记录 refs/heads/、refs/tags/ 等目录所记录的同样的信息。
来源：git 2.53.0 的手册 gitrepository-layout，M-gitrepository-layout.txt 第 114–115 行。

没有验证的：Git 在两处有同一个分支时为什么取单独文件，没有读源码；日志只显示结果是单独文件里的名字。

### §5.3 HEAD 里直接写提交的名字

结论：HEAD 也可以不指向分支，而是直接写一个 40 位的提交名字；这时 `git status` 说 `HEAD (no branch)`。

1. `git switch -q --detach 5e79627…` 之后，`.git/HEAD` 的内容是 `5e79627c3727b78a3fa7acf0bb86864026214ae1`，没有 `ref:`（H2a-refs.log 第 126–128 行）。
2. `git status --short --branch` 打印 `## HEAD (no branch)`（第 129–130 行）。
3. 切回 main 之后，`.git/HEAD` 又是 `ref: refs/heads/main`（第 131–133 行）。
4. 在这种状态下提交、再离开会发生什么，见 §6.4。

## §6 第 4 站 切分支

结论：切分支只读两个提交之间不同的路径上的对象，写不同的文件，把 index 整个重写一遍，最后才改 HEAD。会覆盖未提交工作的切换被拒绝，什么都不改。

### §6.1 一次切换的读写顺序

结论：小仓库里从 main 切到 feature，strace 记录的顺序是 13 步：先读两个提交，创建 `index.lock`，读两边的目录对象，创建 `src/util.c`，读它的文件对象并写入，写新的 index 并改名，最后创建 `HEAD.lock`、追加 `logs/HEAD`、改名成 HEAD。共打开 7 个对象，没有创建任何对象。

![一次 git switch 实际的读写顺序](pics/03-switch-order.svg)

从图上能读出：

1. 横向是时间，纵向分成对象库、工作目录、index、引用四条；实心框是写，虚线框是读。
2. 前 5 步是读对象和创建 `index.lock`，第 6 到 8 步改工作目录，第 9、10 步改 index，第 11 到 13 步改引用。
3. 一共打开 7 个不同的对象：2 个提交、4 个目录对象、1 个文件对象（H3a-switch-trace.log 第 157–164 行列出 8 次打开，第 166 行统计 8，第 167–168 行 `db00dc5` 出现 2 次）。
4. 没有打开的是 `README.md` 和 `src/main.c` 的文件对象：它们在两个分支上名字相同（第 53、55、57、59 行），不在 8 次打开里（第 157–164 行）。
5. HEAD 最后才改：前 12 步里 HEAD 还指着 main。

13 步，每步给出 trace 的行号，和日志里合并清单的行（H3a-switch-trace.log 第 189–207 行）：

1. 读目标提交 `db00dc5`（feature）。trace 第 65、66 行（打开两次），日志第 189–190 行。
2. 读当前提交 `30dd457`（main）。trace 第 94 行，日志第 191 行。
3. 创建 `.git/index.lock`。trace 第 95 行，日志第 192 行。
4. 读两边的根目录对象 `8983cd7`（main）和 `2ea1a64`（feature）。trace 第 100、101 行，日志第 193–194 行。
5. 读两边的 `src` 目录对象 `83494ae` 和 `7a4a796`。trace 第 103、104 行，日志第 195–196 行。
6. 创建 `src/util.c`（`O_WRONLY|O_CREAT|O_EXCL`）。trace 第 114 行，日志第 197 行。这是工作目录里唯一的创建或写（第 171 行）。
7. 读文件对象 `59aab49`（feature 的 `src/util.c`）。trace 第 115 行，日志第 198 行。
8. 往 `src/util.c` 写 44 字节。trace 第 116 行，日志第 199 行。
9. 往 `index.lock` 写 305 字节，再写 20 字节。trace 第 125、126 行，日志第 200–201 行。
10. `index.lock` 改名成 `index`。trace 第 128 行，日志第 202 行。
11. 创建 `HEAD.lock`，写 24 字节。trace 第 133、138 行，日志第 203–204 行。
12. 打开 `logs/HEAD` 追加，写 166 字节。trace 第 141、143 行，日志第 205–206 行。
13. `HEAD.lock` 改名成 `HEAD`。trace 第 145 行，日志第 207 行。

![一次切换里的全部事件，按 trace 顺序](pics/03-shot-h3a-merged-order.svg)

切换前后：`ls src` 从只有 `main.c` 变成 `main.c`、`util.c`，HEAD 从 `ref: refs/heads/main` 变成 `ref: refs/heads/feature`，index 从 2 条变成 3 条，多出 `59aab49… src/util.c`（H3a-switch-trace.log 第 7–13、22–30 行）。工作目录路径上没有 rename、unlink、mkdir（第 170–171 行）。`.git/objects` 下没有创建（第 173–186 行）。

我原先的预测：切换先把要用的对象读完（两个提交、根目录对象、`src` 目录对象、`util.c` 的文件对象），然后在工作目录创建 `src/util.c`，再写 `index.lock` 并改名成 `index`，最后 `HEAD.lock` 改名成 HEAD 并往 `logs/HEAD` 追加一行；不创建对象。  
实测：`index.lock` 在第 95 行就创建了，早于所有目录对象的读取（第 100–104 行）；`util.c` 的文件对象在第 115 行才读，晚于 `src/util.c` 的创建（第 114 行）。HEAD 最后改、不创建对象这两点对（第 145 行，第 173–186 行）。  
结论改成：index 的锁文件在读对象之前就创建；工作目录里的文件先创建，再读文件对象写进去。

没有调查的：切换结束时 `AUTO_MERGE.lock` 和 `packed-refs.lock` 各创建又删除了两次（trace 第 156、160、164、165、174、178、182、183 行；日志第 208–215 行），从名字看像是一次引用的操作，这个原因是推断，trace 里没有直接证据；目标提交 `db00dc5` 被打开了两次，原因也没有验证。

### §6.2 只读路径上的对象

结论：在 100 个文件、26 个目录的仓库里，只改一个深层文件的两个提交之间切换，只打开两边改动路径上的 6 个目录对象、1 个文件对象和几个提交，不在路径上的目录对象和其他文件对象一个也没打开。离开的那一边的目录对象也被读了。

仓库是脚本生成的：`d1` 到 `d5` 各有 `s1` 到 `s4`，每个目录下 `f1.txt` 到 `f5.txt`，共 100 个文件，所有对象保持松散（H3b-switch-objects.log 第 1 行，`in-pack: 0` 见第 10 行）。一个提交里有 100 个文件对象和 25 个目录对象，不含根目录对象，所以共 26 个目录对象（第 32–33、36 行）。提交 A 之后对象数 127（第 8 行），推算：1 个提交 + 26 个目录对象 + 100 个文件对象 = 127。提交 B 只在 `d3/s2/f4.txt` 末尾加一行，A 到 B 新增 5 个对象：1 个提交、根目录对象、`d3`、`d3/s2` 三个目录对象、1 个文件对象（第 41–45 行）。

![切换时打开的对象，A 到 B 方向](pics/03-shot-h3b-fwd.svg)

![100 个文件的仓库：每个提交 100 个文件对象、25 个目录对象，A 到 B 新增 5 个](pics/03-shot-h3b-census.svg)

两个方向的统计：

| 项 | A 到 B | B 到 A | 日志行（H3b-switch-objects.log） |
|---|---|---|---|
| 打开的提交对象次数 | 3 | 4 | 117 / 177 |
| 打开的目录对象次数 | 6 | 6 | 117 / 177 |
| 打开的文件对象次数 | 1（B 的 `d3/s2/f4.txt`，`5bd63c3`） | 1（A 的 `d3/s2/f4.txt`，`3e7620d`） | 114 / 174 |
| 不在路径上的目录对象 | 0 | 0 | 119 / 179 |
| `f4.txt` 以外的文件对象 | 0 | 0 | 121 / 181 |
| 对象文件打开总次数，其中不同的对象 | 10，其中 9 个 | 11，其中 9 个 | 100、102 / 159、161 |
| 工作目录里被打开来写的文件 | 只有 `d3/s2/f4.txt` | 只有 `d3/s2/f4.txt` | 127 / 187 |

读这张表：

1. 6 个目录对象是两边各 3 个：A 的根目录对象 `df75dc1`、`d3`（`8b2c8c7`）、`d3/s2`（`fc4d28d`），B 的根目录对象 `9e539bb`、`d3`（`e6fddae`）、`d3/s2`（`22552ec`）（第 108–113 行）。
2. 离开的那一边的目录对象也被读了：A 到 B 时 A 的 3 个目录对象被打开，B 到 A 时 B 的 3 个被打开。离开那一边的文件对象没读：A 到 B 没有读 A 的 `f4.txt`（第 105–114、164–174 行）。
3. 目标提交总是打开两次；出发的提交，A 到 B 时打开一次，B 到 A 时打开两次（第 105–107、164–167 行）。原因 trace 里看不出来，没有验证。
4. 这一步的 trace 只记录了 `openat`，没有 rename 和 write，所以这里没有 `index.lock` 改名的记录；`index.lock`、`HEAD.lock`、`logs/HEAD` 的创建在 trace 里都出现了（第 130–136、189–196 行）。

我原先的预测：只有少数对象文件被打开（两个提交、路径上每边的目录对象、一个要写出的文件对象），另外 23 个目录对象和 99 个文件对象不打开；离开那一边的目录对象会不会读，我没有把握。  
实测：不在路径上的目录对象 0 个，其他文件对象 0 个；离开那一边的 3 个目录对象也读了（H3b-switch-objects.log 第 117–121、177–181 行）。  
结论改成：预测对，没有把握的那一点现在有了答案：两边路径上的目录对象都要读。

大仓库上的数字这里只引用。第二篇 §10.3：在内核树上切换到相邻提交用 0.010 秒，写 1 个文件，1076 个目录对象里只有 3 个不同（W5c-branch-switch-2005.log 第 89–90、102–133 行，写入 1 个文件见第 105 行）；§10.6：今天的内核上同样的切换是 0.055 秒（5 次的中位数，W6d-branch-switch-now.log 第 116–144 行），每次切换都把整个 index 重写一遍，写进 `index.lock` 的是 1,650,689 字节和 10,358,513 字节（W5e-index-rewrite-2005.log 第 66–67 行；W6g-index-rewrite-now.log 第 89 行）。100 个文件的这份日志，是那两处耗时所隐含的做法的直接证据：只读改动路径上的对象，写不同的文件。

### §6.3 每个路径怎么决定：三样东西的规则表

结论：切分支时每个路径怎么处理，由当前提交（H）、index（I）、目标提交（M）和工作目录是否和 index 一致共同决定。手册里 `git read-tree -m` 的规则表，第 1 到 21 行共 25 次运行，结果全部一致。

![切分支时每个路径怎么决定](pics/03-switch-decision.svg)

从图上能读出：

1. 输入有四样：H 里这个路径是什么、I 里记的是什么、M 里是什么、工作目录里的文件和 index 一致吗。
2. H 和 M 相同，不动（手册第 14、15 行）。
3. H 和 M 不同时，index 等于 H：工作目录和 index 一致，换成 M（第 10、20 行）；不一致，拒绝，打印 `Entry … not uptodate.`（第 11、21 行）。
4. H 和 M 不同、index 不等于 H：index 已经等于 M，保持 index 不动（第 6、7、18、19 行）；否则拒绝，打印 `Entry … would be overwritten by merge.`（第 8、9、12、13、16、17 行）。
5. 图右侧单独标出一种表里没有、实测到的情形：index 里没有这个路径，工作目录里有同名的没跟踪文件，而 M 要写或要删这个路径，拒绝。

手册这一节的开头：

> Typically, this is invoked as git read-tree -m $H $M, where $H is the head commit of the current repository, and $M is the head of a foreign tree, which is simply ahead of $H (i.e. we are in a fast-forward situation).

意思是：通常这样调用 `git read-tree -m $H $M`，$H 是当前仓库的头提交，$M 是外来树的头，它恰好在 $H 前面（也就是处在快进的情形）。
来源：git 2.53.0 的手册 git-read-tree，M-git-read-tree.txt 第 129–132 行。

手册里的规则表原文（M-git-read-tree.txt 第 148–185 行，存为 H3d-manual-twoway.txt 第 22–59 行）：

```
		   I		       H	M	 Result
		  -------------------------------------------------------
		0  nothing	       nothing	nothing	 (does not happen)
		1  nothing	       nothing	exists	 use M
		2  nothing	       exists	nothing	 remove path from index
		3  nothing	       exists	exists,	 use M if "initial checkout",
						H == M	 keep index otherwise
						exists,	 fail
						H != M

		   clean I==H  I==M
		  ------------------
		4  yes	 N/A   N/A     nothing	nothing	 keep index
		5  no	 N/A   N/A     nothing	nothing	 keep index

		6  yes	 N/A   yes     nothing	exists	 keep index
		7  no	 N/A   yes     nothing	exists	 keep index
		8  yes	 N/A   no      nothing	exists	 fail
		9  no	 N/A   no      nothing	exists	 fail

		10 yes	 yes   N/A     exists	nothing	 remove path from index
		11 no	 yes   N/A     exists	nothing	 fail
		12 yes	 no    N/A     exists	nothing	 fail
		13 no	 no    N/A     exists	nothing	 fail

		   clean (H==M)
		  ------
		14 yes		       exists	exists	 keep index
		15 no		       exists	exists	 keep index

		   clean I==H  I==M (H!=M)
		  ------------------
		16 yes	 no    no      exists	exists	 fail
		17 no	 no    no      exists	exists	 fail
		18 yes	 no    yes     exists	exists	 keep index
		19 no	 no    yes     exists	exists	 keep index
		20 yes	 yes   no      exists	exists	 use M
		21 no	 yes   no      exists	exists	 fail
```

怎么测的：每一行都在全新的空仓库里造出这种情形，H 和 M 用临时 index 加 `git write-tree` 造成树（不是提交），然后运行 `git read-tree -m -u <H树> <M树>`，检查 index 里这个路径、工作目录里这个文件和退出码（H3d-twoway-table.log 第 1–3 行）。

![汇总表：手册写的结果和实测结果逐行对照](pics/03-shot-h3d-summary.svg)

结果：汇总表在 H3d-twoway-table.log 第 1023–1054 行，共 30 行（第 1025–1054 行）。去掉第 0 行（手册写「不会发生」）和 4 个额外的未跟踪文件的运行（1u、2u、3au、3bu），剩 25 次运行，全部标 `yes`（推算：30 − 1 − 4 = 25；FACTS-how-switch-cases.md 第 103 行也写了「25 runs」；日志本身没有打印这个总数）。25 次里有 3 行手册没有明确条件，各拆成几种造法：第 3 行拆成 3a、3i、3b，第 14 行加 14b，第 15 行加 15b；3i 是 index 整个为空（手册只把「初次检出」定义为 index 的内容为空），结果是用 M（第 1032 行）。

规则，用平实的话说：这个路径在当前提交和目标提交里相同，就不动，你对它的改动留着。不同，只有在 index 和工作目录都还是当前提交的样子，或者 index 已经等于目标提交时才处理：前一种换成目标提交里的，目标里没有就删掉；后一种保持 index 不动。其他情形拒绝，什么都不改（失败的行里 index 和工作目录都没变，见汇总表中的 `nothing changed`，第 1033、1039–1040、1042–1044、1049–1050、1054 行）。这是我根据手册表和 25 次一致的结果归纳的，没有读实现。

两种失败信息，所有失败的行退出码都是 128：

| 信息 | 对应的行 | 日志行（H3d-twoway-table.log） |
|---|---|---|
| `error: Entry 'f.txt' would be overwritten by merge. Cannot merge.` | 3b、8、9、12、13、16、17（还有额外的 3bu） | 274、477、513、616、652、830、867（3bu 在 307） |
| `error: Entry 'f.txt' not uptodate. Cannot merge.` | 11、21 | 581、1010 |

表里没有、实测到的两种情形：index 里没有这个路径，工作目录里有同名的没跟踪文件 `f.txt`。

![额外情形 1u：index 里没有、工作目录有同名没跟踪文件，M 要写它，被拒绝](pics/03-shot-h3d-row-1u.svg)

1. 1u（H 和 I 里没有，M 里有）：手册写「use M」，实测退出码 128，`error: Untracked working tree file 'f.txt' would be overwritten by merge.`，index 和文件都没变（H3d-twoway-table.log 第 84–95 行）。
2. 2u（H 里有，I 和 M 里没有）：手册写「remove path from index」，实测退出码 128，`error: Untracked working tree file 'f.txt' would be removed by merge.`（第 146–157 行）。
3. 这两种是表的缺口：表里没有写没跟踪的文件，所以算表没有覆盖的情形，不算表错。另外两个额外运行 3au 和 3bu 和手册的结果一致（第 1031、1034 行）。

### §6.4 七种情形

结论：七种情形共 14 次运行，都从同一个准备好的仓库整个复制出来的新一份开始，站在 main 上。能切的切了，会覆盖未提交工作的拒绝了，拒绝时 HEAD、index、工作目录一个字都没动。

准备的仓库：main 上 `main.c` 是 `cb4f446`，feature 在 main 之上多一个提交，`main.c` 变成 `0eb0edf`，并多出 `src/util.c`；`README.md` 两边相同（H3c-switch-cases.log 第 3–10、16–18、30–33 行）。5b 用另一份，feature 上多一个 `docs/guide.md` 的提交（第 283–288 行）。表里「对应规则表」是按条件对应：用各个路径的 H、I、M 和工作目录状态去对手册的行；H3c 里没有直接调用 `git read-tree`，所以这只说明条件相同、结果一致，不说明 `git switch` 内部用了同一段代码。

| 情形 | 命令 | 退出码 | HEAD、index、工作目录各变了什么 | Git 打印的话 | 对应规则表 | 日志行 |
|---|---|---|---|---|---|---|
| 1 干净 | `git switch feature` | 0 | HEAD 变成 feature；index 里 `main.c` 换成 `0eb0edf`，多 `util.c`；工作目录同步 | `Switched to branch 'feature'` | `main.c` 第 20 行，`util.c` 第 1 行，`README.md` 第 14 行 | 24–39 |
| 2a `README.md` 改了没暂存 | `git switch feature` | 0 | HEAD 变；index 里 `README.md` 仍是 `1a1d68e`；工作目录里保留修改（`07695cd`） | `Switched to branch 'feature'`，再加一行 `M	README.md` | `README.md` 第 15 行 | 55–72 |
| 2b 同上，已暂存 | `git switch feature` | 0 | HEAD 变；index 里 `README.md` 保持暂存的 `07695cd`；工作目录保留修改 | 同 2a | `README.md` 第 14 行（I 是第三种内容） | 89–106 |
| 3a `main.c` 改了没暂存 | `git switch feature` | 1 | HEAD、index、工作目录都不变（`main.c` 仍是 `32a29cb`） | `error: Your local changes to the following files would be overwritten by checkout:` / `src/main.c` / `Please commit your changes or stash them before you switch branches.` / `Aborting` | `main.c` 第 21 行 | 122–139 |
| 3b 同上，已暂存 | `git switch feature` | 1 | 都不变（index 里是 `32a29cb`） | 同 3a | `main.c` 第 16 行 | 156–173 |
| 4a 无关的没跟踪文件 `notes.txt` | `git switch feature` | 0 | HEAD 变；`notes.txt` 不动（`f8ae8d9`），仍是 `?? notes.txt` | `Switched to branch 'feature'` | 表里没有（路径在 H、I、M 里都没有） | 190–207 |
| 4b 没跟踪的 `src/util.c`，目标分支有这条路径 | `git switch feature` | 1 | 都不变（`util.c` 仍是 `e8d33a6`） | `error: The following untracked working tree files would be overwritten by checkout:` / `src/util.c` / `Please move or remove them before you switch branches.` / `Aborting` | 额外的 1u | 224–242 |
| 5a feature 切回 main | `git switch main` | 0 | HEAD 变回 main；index 里 `util.c` 删掉，`main.c` 换回；工作目录里 `util.c` 消失，`ls -R src` 只剩 `main.c` | `Switched to branch 'main'` | `util.c` 第 10 行，`main.c` 第 20 行 | 259–280 |
| 5b feature（多 `docs/guide.md`）切回 main | `git switch main` | 0 | index 里 `docs/guide.md` 删掉；`docs` 文件和目录都没了（`ls -d docs` 退出码 2，切换前是 0） | `Switched to branch 'main'` | `docs/guide.md` 第 10 行 | 304–323 |
| 6 分离、提交、离开 | `switch --detach 5e79627`；提交；`switch main` | 0、0、0 | `.git/HEAD` 先是 `5e79627…`，提交后是 `1dd74c7…`，离开后是 `ref: refs/heads/main`；index 和工作目录回到 main 的 | 见下面的警告 | `README.md`、`main.c` 都是第 20 行 | 337–396 |
| 7a | `git restore src/main.c` | 0 | HEAD 不变；index 里 `main.c` 不变（`cb4f446`）；工作目录里 `main.c` 恢复成 `cb4f446` | 无 | 不是切换，不对应 | 412–424 |
| 7b | `git restore --source=5e79627 src/main.c` | 0 | HEAD 不变；index 不变（`cb4f446`）；工作目录里 `main.c` 是第一个提交的 `21c9551`，status 是 ` M src/main.c` | 无 | 不是切换，不对应 | 440–453 |
| 7c | `git checkout 5e79627 -- src/main.c` | 0 | HEAD 不变；index 里 `main.c` 是 `21c9551`；工作目录里也是 `21c9551`，status 是 `M  src/main.c` | 无 | 不是切换，不对应 | 469–482 |

![3a：本地修改会被覆盖，切换被拒绝，退出码 1](pics/03-shot-h3c-case-3a.svg)

![2a：没暂存的修改被带到 feature 上](pics/03-shot-h3c-case-2a.svg)

![4b：没跟踪的同名文件会被覆盖，切换被拒绝](pics/03-shot-h3c-case-4b.svg)

几点说明：

1. 带过去的改动：2a 和 2b 里，`README.md` 在两个分支上相同，切换之后你的修改还在，index 里的状态不变（2a 是未暂存 ` M README.md`，第 72 行；2b 是已暂存 `M  README.md`，第 106 行）。Git 在 `Switched to` 之后多打印一行 `M	README.md`（第 57、91 行），我事先没预测到。
2. 拒绝时什么都不动：3a、3b 之后 `.git/HEAD` 仍是 `ref: refs/heads/main`，index 和文件对象名都没变，status 与切换前相同（第 129–139、163–173 行）；4b 之后 `src/util.c` 仍是 `e8d33a6`，仍是 `?? src/util.c`（第 231–242 行）。
3. 在分离的 HEAD 上提交再离开：提交 `1dd74c7` 之后，`.git/refs` 下仍只有 feature 和 main 两个文件（第 358–360 行），`.git/HEAD` 里是 `1dd74c71469a9238c83b3a8d8526c74a7390c7be`（第 361–362 行）。离开时 Git 打印（第 364–374 行）：

```
Warning: you are leaving 1 commit behind, not connected to
any of your branches:

  1dd74c7 detached commit

If you want to keep it by creating a new branch, this may be a good time
to do so with:

 git branch <new-branch-name> 1dd74c7

Switched to branch 'main'
```

![离开时的警告，以及 log --all 看不到那个提交](pics/03-shot-h3c-case-6-warning.svg)

![fsck 和 fsck --no-reflogs：后者才报 dangling commit](pics/03-shot-h3c-case-6-fsck.svg)

离开之后，`git log --oneline --all` 没有列出 `1dd74c7`（第 387–391 行）；`git fsck --no-progress` 没有输出，退出码 0；`git fsck --no-progress --no-reflogs` 打印 `dangling commit 1dd74c71469a9238c83b3a8d8526c74a7390c7be`，退出码也是 0（第 392–396 行）。fsck 在报出悬空的提交时退出码仍是 0，我事先没预测到。手册对 `--no-reflogs` 的说明：

> Do not consider commits that are referenced only by an entry in a reflog to be reachable. This option is meant only to search for commits that used to be in a ref, but now aren’t, but are still in that corresponding reflog.

意思是：不把只被日志里的某一条引用的提交算作可达。这个选项只用来查找曾经在某个引用里、现在不在、但还在对应日志里的提交。
来源：git 2.53.0 的手册 git-fsck，M-git-fsck.txt 第 44–47 行。

两次 fsck 的差别只有 `--no-reflogs`，和手册这句话一致：这个提交现在只靠日志里的记录保住。

4. 三个单文件恢复命令写的地方不同：`git restore src/main.c` 只写工作目录，index 项不变（第 419、422 行）；`git restore --source=<提交> src/main.c` 也只写工作目录，index 项不变，所以 status 是 ` M`（第 447、450、453 行）；`git checkout <提交> -- src/main.c` 同时写 index 和工作目录，HEAD 不变，所以 status 是 `M `（第 473、476、479、482 行）。

#### §6.4.1 同时改了两个文件：整个切换被拒，一个都不动

结论：只要有一个路径会被覆盖，整个切换就被拒绝，不会只带走能带的那一部分。被拒之后 HEAD、index、工作目录和切换之前完全一样。

这一小节来自一个问题。我问：你站在 main 上，改了 `README.md`（两边内容相同）和 `src/main.c`（两边内容不同），都没提交，这时执行 `git switch feature` 会发生什么？你的回答是：「暂存区有两个文件的修改。」

实测是切换被整个拒绝，分支没有换，两个文件的改动都留在原处（H3e-switch-two-files.log，在两个新目录里各跑一遍）。先把两件事分开说。

第一件，改动在哪里。题目里两个文件只是改了，没有 `git add`。这时改动在工作目录里，不在暂存区（index）里：index 里记的还是 `1a1d68e` 和 `cb4f446`，是提交里的版本；工作目录里文件的内容算出来是 `07695cd` 和 `32a29cb`；`git status` 第二列是 `M`（第 18–27 行）。改动要 `git add` 之后才进 index，那时 index 里换成 `07695cd` 和 `32a29cb`，`git status` 变成第一列是 `M`（第 55–64 行）。这就是第一篇三个时刻那张表的前两行。

第二件，切换会怎样。两种状态都跑了：

![两个文件都改了、都没 add：切换被拒，前后状态完全相同](pics/03-shot-h3e-case-a.svg)

![两个文件都改了、都 add 了：同样被拒](pics/03-shot-h3e-case-b.svg)

![对照，只改 README.md：切换成功，改动带到了 feature 上](pics/03-shot-h3e-case-c.svg)

| 情形 | 退出码 | Git 打印的话 | HEAD | index | 工作目录 | 日志行 |
|---|---|---|---|---|---|---|
| A 两个都改了，都没 add | 1 | `error: Your local changes to the following files would be overwritten by checkout:` 下面只列了 `src/main.c` | 仍是 main | 没变 | 两个文件的改动都还在 | 28–46 |
| B 两个都改了，都 add 了 | 1 | 同上，也只列了 `src/main.c` | 仍是 main | 没变，两处改动都还在 index 里 | 没变 | 65–83 |
| C 对照：只改 `README.md`，没 add | 0 | `Switched to branch 'feature'`，再加一行 `M	README.md` | 变成 feature | `README.md` 仍是 `1a1d68e`，另两个文件换成 feature 的 | `README.md` 的改动还在 | 99–116 |
| D 对照：只改 `README.md`，已 add | 0 | 同 C | 变成 feature | `README.md` 是 add 进去的 `07695cd` | 改动还在 | 第 117–150 行 |

读这张表：

1. 报错里只点了 `src/main.c` 的名，因为只有它在两个分支上不同、会被覆盖。`README.md` 单独看是可以带过去的（情形 C、D），但这一次它也没有被带走。
2. 切换是一整件事：先把每个路径都按 §6.3 的规则判一遍，有一个要拒绝，就什么都不做。所以 A、B 之后的状态和之前逐行相同。
3. 你说的「暂存区有两个文件的修改」，只在情形 B 里成立，而且那是因为切换之前就 add 过了，切换没有成功，它们原样留在 main 上。

被拒之后怎么办，试了两种办法，都从情形 A 的状态出发：

![先 stash，切过去，再 stash pop：两处改动都回来了](pics/03-shot-h3e-stash-pop.svg)

![git switch -m：切过去的同时把改动合进去](pics/03-shot-h3e-switch-m.svg)

1. `git stash` 把两处改动收起来，工作目录变干净；`git switch feature` 成功；`git stash pop` 打印 `Auto-merging src/main.c`，之后在 feature 上两个文件都是「改了、没 add」的状态（第 168–226 行）。
2. `git switch -m feature` 一步做完：切换成功，`src/main.c` 里既有 feature 的那一行 `printf("hello, feature\n");`，也有我在末尾加的那一行（第 244–271 行）。
3. 这两种办法都能成，是因为我的改动加在文件末尾，和 feature 改的那一行不是同一处。如果改的是同一行，会出现 §7.5 那样的冲突；这种情况这次没有跑。

#### §6.4.2 撤销其中一个文件的改动：add 过的改动在两处，两处都要撤

结论：改动 `git add` 之后，同时在 index 和工作目录两处。要让切换成功，`src/main.c` 在这两处都得回到当前提交的版本。只撤一处，切换照样被拒。分两步撤的时候，顺序也有影响。

这一小节来自第二个问题。我问：两个文件都改了、都 `git add` 了，切换被拒；现在想把 `README.md` 的改动带去 feature，`src/main.c` 的改动不要了，不用 stash，最少要做什么 `git switch feature` 才能成功？你的回答是：「撤销 main.c 的修改」

方向是对的：报错里点名的只有 `src/main.c`，把它的改动去掉，`README.md` 的改动就能带过去，实测也是这样。要补上的是「撤销」具体撤哪里。

先回到三个时刻那张表（第一篇 §2.5.1）。把那张表用到这个小仓库的 `src/main.c` 上：提交里的版本是 `cb4f446`，我在末尾加了一行之后是 `32a29cb`。

| 状态 | index 里的 main.c | 工作目录里的 main.c | `git status` | 对应三个时刻那张表 |
|---|---|---|---|---|
| 没改 | `cb4f446` | `cb4f446` | 没有输出 | 时刻 3（commit 完） |
| 改完，没 add | `cb4f446` | `32a29cb` | ` M src/main.c`（第二列） | 时刻 1 |
| add 完，没 commit（题目里的状态） | `32a29cb` | `32a29cb` | `M  src/main.c`（第一列） | 时刻 2 |

题目里是第三行。「不要这个改动了」就是回到第一行，所以要改回去的有两格：index 那一格和工作目录那一格。

一共跑了六种撤法，每种都从第三行的状态出发，撤完再执行 `git switch feature`（H3f-switch-undo.log 和 H3g-switch-undo-order.log，各在两个新目录里跑一遍，两遍逐字节相同）：

![一条命令两处都撤：切换成功，README.md 的改动还在 index 里](pics/03-shot-h3f-u1.svg)

![只撤 index：工作目录里还是改过的，切换被拒](pics/03-shot-h3f-u2.svg)

![只执行 git restore src/main.c：什么都没变，切换被拒](pics/03-shot-h3f-u3.svg)

![老写法 git checkout HEAD -- src/main.c：两处都撤了](pics/03-shot-h3f-u4.svg)

| 撤法 | 撤完之后 index / 工作目录里的 main.c | 再 `git switch feature` | 日志行 |
|---|---|---|---|
| U1 `git restore --staged --worktree src/main.c` | `cb4f446` / `cb4f446` | 成功。`README.md` 的改动仍在 index 里，status 是 `M  README.md` | H3f 第 26–57 行 |
| U4 `git checkout HEAD -- src/main.c` | `cb4f446` / `cb4f446` | 成功，结果和 U1 相同 | H3f 第 182–213 行 |
| V1 先 `git restore --staged src/main.c`，再 `git restore src/main.c` | 第一步之后 `cb4f446` / `32a29cb`；第二步之后 `cb4f446` / `cb4f446` | 成功，结果和 U1 相同 | H3g 第 26–72 行 |
| U2 只 `git restore --staged src/main.c` | `cb4f446` / `32a29cb` | 被拒，退出码 1 | H3f 第 76–109 行 |
| U3 只 `git restore src/main.c`（又执行了一次 `git restore --worktree src/main.c`） | `32a29cb` / `32a29cb`，和撤之前一样 | 被拒，退出码 1 | H3f 第 128–163 行 |
| V2 先 `git restore src/main.c`，再 `git restore --staged src/main.c` | 第一步之后没变；第二步之后 `cb4f446` / `32a29cb` | 被拒，退出码 1 | H3g 第 91–139 行 |

读这张表：

1. 成功的三种（U1、U4、V1），撤完之后两处都是 `cb4f446`。被拒的三种（U2、U3、V2），撤完之后至少有一处还是 `32a29cb`。
2. U3 为什么什么都没变。`git restore <文件>` 不带 `--staged` 时，做的事是把 index 里记的那一版写到工作目录。题目的状态下 index 里记的就是改过的 `32a29cb`，和工作目录里的一样，所以写了等于没写，退出码仍是 0，也不打印任何提示（H3f 第 128–144 行）。手册的说法见下面的引文。
3. U2 为什么 index 已经改回去了还被拒。U2 之后的状态是上面那张表的第二行（改完没 add）：index 等于当前提交，工作目录和 index 不一致，而这个路径在 feature 上是另一个版本。按 §6.3 的规则，这种情形拒绝（手册规则表第 21 行）。撤之前的状态被拒，用的是另一条：index 不等于当前提交，也不等于目标（第 16 行）。两种情形 `git switch` 打印的是同一句报错，从报错上分不出来，要看 `git status` 里那个 `M` 在第一列还是第二列。
4. 分两步撤，顺序有影响。V1 和 V2 用的是同样的两条命令，只是先后相反。原因就是第 2 条：`git restore <文件>` 是从 index 取内容的，所以要先把 index 改回去，再从 index 写工作目录。反过来做，第一步取到的还是改过的版本。

![先撤 index 再撤工作目录：成功](pics/03-shot-h3g-v1.svg)

![先撤工作目录再撤 index：第一步没有效果，切换被拒](pics/03-shot-h3g-v2.svg)

5. 切换成功之后（U1，H3f 第 44–57 行）：`README.md` 在 index 和工作目录里都是 `07695cd`，就是我 add 进去的那一版，status 是 `M  README.md`；`src/main.c` 换成了 feature 上的 `0eb0edf`：index 等于当前提交，工作目录和 index 一致，按规则换成目标的版本（第 20 行）。`README.md` 没有被动，是因为它在两个分支的提交里相同，按规则保持 index 不动（第 14 行）。

手册里关于「从哪里取内容」的原文：

> By default, if --staged is given, the contents are restored from HEAD, otherwise from the index. Use --source to restore from a different commit.

意思是：默认情况下，带 `--staged` 时内容从 HEAD 恢复，否则从 index 恢复。用 `--source` 可以从别的提交恢复。
来源：git 2.53.0 的手册 git-restore，M-git-restore.txt 第 21–23 行。

把三条命令各自从哪里取、往哪里写列出来：

| 命令 | 从哪里取内容 | 写到哪里 |
|---|---|---|
| `git restore --staged <文件>` | 当前提交（HEAD） | index |
| `git restore <文件>` | index | 工作目录 |
| `git restore --staged --worktree <文件>` | 当前提交（HEAD） | index 和工作目录 |
| `git checkout HEAD -- <文件>` | 当前提交（HEAD） | index 和工作目录 |

最后一行是从实测结果归出来的（U4 和 U1 的结果相同，§6.4 的 7c 也是同时写两处），没有引手册。

#### §6.4.3 撤销之后改过的内容还在不在：看它进没进过对象库

结论：add 过的改动，撤销之后还找得回来，因为 `git add` 那一步已经把内容写进了对象库，撤销只改 index 和工作目录，不删对象。没 add 过的改动，撤销之后找不回来，因为这份内容从头到尾只在工作目录的那一个文件里，Git 没有在任何地方存过它。

这一小节来自第三个问题。我问：用 `git restore --staged --worktree src/main.c` 撤完以后，加在 `main.c` 末尾的那一行 `// local edit` 还找得回来吗；如果当初没有 `git add`，直接执行 `git restore src/main.c`，这一行还找得回来吗。你的回答是：「1.找不回。2.找的回」

实测两项都相反（H3h-undo-recover.log，在两个新目录里各跑一遍，两遍逐字节相同）。这一次我事先写的预测是对的。下面按步骤看这一行内容每一步在哪里。

##### 情形一：add 过，再两处都撤

![改文件、算名字、git add：对象是 add 这一步写进去的](pics/03-shot-h3h-r1-add.svg)

![两处都撤之后：对象 32a29cb 还在对象库里](pics/03-shot-h3h-r1-undo.svg)

| 步骤 | 工作目录里的 main.c | index 里的 main.c | 对象库里有没有 `32a29cb` | 松散对象个数 | 日志行 |
|---|---|---|---|---|---|
| 改之前 | `cb4f446` | `cb4f446` | 没有，`git cat-file -t` 报错，退出码 128 | 17 | 11–18 |
| 改完，只用 `git hash-object` 算了名字 | `32a29cb` | `cb4f446` | 没有，仍报错 | 17 | 20–30 |
| `git add src/main.c` | `32a29cb` | `32a29cb` | 有，输出 `blob`；`.git/objects/32/` 下多了一个 105 字节的文件 | 18 | 32–45 |
| `git restore --staged --worktree src/main.c` | `cb4f446` | `cb4f446` | 有，文件还在 | 18 | 47–69 |

表里 index 那一列，前三行不是这份日志直接打印的：这份日志在这三步只打印了对象库和 `git status`。第二、三行的值来自做了同样操作的 H3e 第 18–27、55–64 行；第一行的依据是这个仓库刚提交完、还没有改动。第四行是这份日志打印的（第 51–52 行）。

读这张表：

1. 第二行：`git hash-object` 算出了名字 `32a29cb`，但对象库里没有这个对象。名字是从内容算出来的（第二篇 §9.2.3），算名字不等于存进去。
2. 第三行：对象是 `git add` 这一步写进去的。这就是三个时刻那张表（第一篇 §2.5.1）里「对象库里有没有第二版的 blob」那一行：时刻 1 没有，时刻 2 有。你的回答没用上的就是这一行。
3. 第四行：撤销把 index 里记的名字改回 `cb4f446`，把工作目录里的文件改回 `cb4f446`，对象库没有动，松散对象还是 18 个。`git cat-file -p 32a29cb | tail -2` 打印出 `}` 和 `// local edit`（第 70–72 行）。
4. 撤销不删对象，和第二篇 §8.2 的想法是同一件事：对象库里的内容只增加，不修改，也不随手删（C9·随时会被打断）。

撤完之后，这个对象没有任何地方指着它：index 里不记它，没有哪个提交的目录对象里有它。所以平常用的几条命令都看不到它：

![知道名字和不知道名字时怎么找；再把内容放回去](pics/03-shot-h3h-r1-find.svg)

| 怎么找 | 结果 | 日志行 |
|---|---|---|
| `git status --short` | 没有输出 | 49–50 |
| `git reflog` | 只有之前的提交和切换，没有这次改动 | 86–91 |
| `git stash list` | 没有输出 | 92–93 |
| 知道名字：`git cat-file -p 32a29cb` | 打印出完整内容 | 70–72 |
| 不知道名字：`git fsck --unreachable` | `unreachable blob 32a29cb…` | 74–76 |
| 不知道名字：`git fsck --lost-found` | `dangling blob 32a29cb…`，并且在 `.git/lost-found/other/` 下写出一个同名文件 | 77–85 |

放回去只要一条：`git cat-file -p 32a29cb > src/main.c`。之后 `git status` 是 ` M src/main.c`，文件的名字又是 `32a29cb`，末尾是 `// local edit`（第 95–102 行）。

「找得回来」有期限。按 §8.3 的实测，没人指向的对象在对象文件的时间超过两周之后，会被 `git gc` 清掉。§8.4 的日志保护的是被丢开的提交；这里的对象只 add 过、没提交过，日志里没有它（第 86–91 行）。这个对象具体能留多久，这次没有单独量，依据是 §8.3。

##### 情形二：没 add 过，直接撤

![没 add 的改动：git restore 之后工作目录回到提交里的版本](pics/03-shot-h3h-r2-undo.svg)

![在整个仓库目录里找：对象库、fsck、日志、stash、全文搜索都没有](pics/03-shot-h3h-r2-find.svg)

| 步骤 | 工作目录里的 main.c | 对象库里有没有 `32a29cb` | 松散对象个数 | 日志行 |
|---|---|---|---|---|
| 改之前 | `cb4f446` | 没有 | 17 | 105–112 |
| 改完，没 add | `32a29cb`，status 是 ` M src/main.c` | 没有查，个数没变 | 17 | 113–122 |
| `git restore src/main.c` | `cb4f446`，末尾是 `}` | 没有，`git cat-file -t` 报错，退出码 128；`.git/objects/32/` 这个目录不存在 | 17 | 123–142 |

撤完之后把能找的地方都找了一遍（第 143–158 行）：`git fsck --unreachable` 和 `git fsck --lost-found` 都没有输出；`git reflog` 和撤之前一样；`git stash list` 是空的；在整个仓库目录里搜 `local edit` 这几个字，一个文件都没搜到（`grep -rl` 退出码 1）。

读这张表：

1. 松散对象从头到尾是 17 个。改文件不会让 Git 存任何东西，`git status` 能报出 ` M`，靠的是比较 index 里记的大小和时间（§3.3），不是因为它存了一份新内容。
2. 这一行内容只有过一个副本，就是工作目录里的 `src/main.c`。`git restore src/main.c` 把 index 里记的那一版写回这个文件，唯一的副本就被盖掉了。
3. 能不能靠 Git 之外的办法找回（编辑器的撤销记录、文件系统的快照），这次没有测。

##### 两种情形放在一起

| | add 过，再撤 | 没 add 过，直接撤 |
|---|---|---|
| 撤之前，这份内容在哪几处 | 工作目录的文件；对象库里的对象 `32a29cb`（index 里记着它的名字） | 只在工作目录的文件 |
| 撤销改了哪里 | index 里记的名字；工作目录的文件 | 工作目录的文件 |
| 撤之后，这份内容还在哪里 | 对象库里的对象 `32a29cb` | 哪里都没有 |
| 找得回来吗 | 找得回，`git gc` 清掉它之前都行 | 找不回 |

判断一份内容撤销之后还在不在，只问一件事：它有没有被 `git add`（或者 `git commit`、`git stash`，这两样这次没有跑）读进过对象库。进过，对象就还在；没进过，Git 里就没有它。`git stash` 的情况见 §6.4.1，那里收起来的改动后来能原样取回。

#### §6.4.4 第二版 add 了、第三版没 add：撤销之后只有第二版还在

结论：同一个文件连着改两次，第一次改完 add 了，第二次改完没 add，然后两处都撤。add 过的第二版还在对象库里，没 add 的第三版哪里都没有。

这一小节来自第四个问题，是把 §6.4.3 的规则直接用一次。我问：把 `main.c` 改成第二版并 `git add`，再改成第三版不 add，然后执行 `git restore --staged --worktree src/main.c`，第二版和第三版各找不找得回来。你的回答是：「第二版找得回，第三版找不回」

实测和你的回答一致（H3i-undo-two-versions.log，在两个新目录里各跑一遍，两遍逐字节相同）。

![第二版 add 了，第三版只在工作目录里：status 是 MM](pics/03-shot-h3i-edit.svg)

![两处都撤之后：第二版的对象还在，第三版的对象从来没有过](pics/03-shot-h3i-undo.svg)

| 步骤 | 工作目录里的 main.c | index 里的 main.c | 对象库里有第二版 `32a29cb` 吗 | 对象库里有第三版 `b82ae66` 吗 | 松散对象个数 | 日志行 |
|---|---|---|---|---|---|---|
| 起点 | `cb4f446` | `cb4f446` | 没有查 | 没有查 | 17 | 11–19 |
| 改成第二版，`git add` | `32a29cb` | 没有打印，status 是 `M  src/main.c` | 有，输出 `blob` | 没有查 | 18 | 21–34 |
| 再改成第三版，不 add | `b82ae66` | `32a29cb` | 没有再查，个数没变 | 没有，`git cat-file -t` 报错，退出码 128 | 18 | 36–55 |
| `git restore --staged --worktree src/main.c` | `cb4f446` | `cb4f446` | 有，`git cat-file -p` 末尾是 `// local edit` | 没有，仍报错，退出码 128 | 18 | 57–82 |

读这张表：

1. 第三行的 `git status` 是 `MM src/main.c`，两列都是 `M`。第一列说的是 index 里记的（第二版）和当前提交里的不一样；第二列说的是工作目录里的文件（第三版）和 index 里记的不一样。这一刻三个地方放着三个不同的版本：提交里是原版，index 里是第二版，工作目录里是第三版。
2. 松散对象只在 `git add` 那一步从 17 变成 18，之后一直是 18。第三版从改出来到被撤掉，对象库里一直没有它。
3. 撤完之后 `git fsck --unreachable` 只列出一个对象，就是第二版的 `32a29cb`（第 83–85 行）。
4. 在整个仓库目录里搜 `third version`，一个文件都没搜到（第 86–87 行）。搜 `local edit` 也搜不到（第 88–89 行），但第二版明明还在对象库里：对象文件是压缩过的，按原文搜不到，要用 `git cat-file -p` 才读得出来。

### §6.5 小结：切分支为什么快，为什么不会弄丢改动

结论：切换的开销跟两个提交之间不同的路径数有关，外加把 index 整个重写一遍；相同的目录不用打开；会覆盖未提交工作的切换被拒绝；HEAD 最后才改。

1. 只读不同的路径：100 个文件的仓库里，不在路径上的目录对象和其他文件对象一个也没打开（H3b-switch-objects.log 第 119、121 行）。对应 C1·相邻版本大多相同：目录对象相同就不用往下看。
2. 开销：第二篇 §10.3 里写入的文件数等于新增加修改的路径数，用时随它增加；§10.6 里每次切换还要把整个 index 重写一遍，所以耗时有一个随文件数增长的底。对应 C8·文件上万操作频繁。
3. 不弄丢改动：规则表里，只要 index 或工作目录与当前提交不一样、又会被目标覆盖，就拒绝（§6.3）；3a、3b、4b 拒绝之后什么都没变（§6.4）。
4. 被打断：HEAD 最后才改（§6.1 第 13 步，trace 第 145 行）；`index` 是写好新文件再改名换上的（第 125–128 行）。对应 C9·随时会被打断。
5. 没有被日志证明的：被打断在哪一步之后仓库是什么状态，本篇没有逐步中断实验。

## §7 第 5 站 合并

结论：合并先找出两边的共同祖先，再把每个路径在共同祖先、我方、对方三处的版本拿来比较。只有一边改了的路径取改了的那边；两边改成不同内容的路径，Git 在 index 里同时放下三项，等人来解决。合并出来的提交有两行 parent；只移动分支文件的合并（fast-forward）不新建任何对象。

这一站的实验是 H4a 到 H4f，每个脚本在两个新目录里各跑一遍，两份日志逐字节相同（FACTS-how-merge.md 的说明）。起点都是同一个小仓库：main 上一个提交 `95704bd`，三个文件 a.txt、b.txt、story.txt。

### §7.1 先找共同祖先

结论：`git merge-base main topic` 在 H4b 里输出 `95704bd`，就是两个分支分叉之前的那个提交（H4b-merge-files.log 第 21–22 行）。合并后面所有的比较，都是对每个路径取三个版本：共同祖先的、我方的、对方的。

![H4b 合并前三个文件各自在共同祖先、main、topic 里的文件对象名](pics/03-shot-h4b-three-columns.svg)

手册对 `git merge-base` 的第一句描述：

> git merge-base finds the best common ancestor(s) between two commits to use in a three-way merge.

意思是：`git merge-base` 找出两个提交之间最好的共同祖先，供三方合并使用。
来源：git 2.53.0 的手册 git-merge-base，M-git-merge-base.txt 第 15–16 行。

读这段输出：

1. 历史图里 `19d04a5 main: b` 和 `c4cc9c9 topic: a` 都在 `95704bd base` 之上（H4b-merge-files.log 第 15–19 行）；`git merge-base` 输出的正是 `95704bd`（第 22 行）。
2. 提交对象里记着自己的 parent（第二篇 §7 里的 C2·版本要记来源）。从合并提交的内容能看到两行 parent（H4b-merge-files.log 第 46–47 行）。`git merge-base` 是顺着这些 parent 行找出来的，这是从「提交里只有 parent 这一种指向历史的记录」推出的说法，没有读源码，也没有单独验证。
3. 三个版本在后面各节反复出现：共同祖先叫 base，我方是当前分支 main，对方是 topic。H4b 的三列表里 base 一列取的是 `main~1`，它和 `merge-base` 的输出是同一个提交（第 22、24 行）。

### §7.2 只移动分支文件的合并

结论：topic 比 main 多一个提交，而 main 的提交正是 topic 的祖先时，`git merge topic` 打印 `Fast-forward`，对象库里没有新对象，只有 main 分支文件里的名字换成了 topic 的提交；index 和工作目录跟着变成 topic 的版本。

![H4a 合并输出 Fast-forward，合并前后对象数都是 8，自标记以来新建的对象文件是 0 个](pics/03-shot-h4a-fast-forward.svg)

手册对这种情形的描述：

> In this case, a new commit is not needed to store the combined history; instead, the HEAD (along with the index) is updated to point at the named commit, without creating an extra merge commit.

意思是：这时不需要新提交来保存合并后的历史；HEAD（连同 index）改成指向被合并的那个提交，不另外创建合并提交。
来源：git 2.53.0 的手册 git-merge，M-git-merge.txt 第 310–313 行。

读这段输出：

1. 合并之前，`main` 文件里是 `95704bd…`，`topic` 文件里是 `c4cc9c9…`；`git merge-base` 是 `95704bd…`，也就是 main 自己（H4a-merge-ff.log 第 15–19 行）。
2. 合并输出两行：`Updating 95704bd..c4cc9c9` 和 `Fast-forward`，退出码 0（第 25–29 行）。
3. 合并之后，`main` 文件里是 `c4cc9c99748a220f598513a235181450d13d6927`，历史图里是 `c4cc9c9 topic: a` 在 `95704bd base` 之上（第 31–35 行）。
4. 对象数 `count: 8` 合并前后相同（第 21、37 行）；用标记文件数「自标记以来新建的对象文件」是 0 个（第 40 行）。
5. a.txt 的内容是 `alpha 2`，index 里 a.txt 的名字是 `e4b5094`，就是 topic 那个提交里的版本（第 41–44 行）。
6. main 的日志（reflog）最后一行以 `merge topic: Fast-forward` 结尾（第 48 行）。

没有验证的：手册说 HEAD 改成指向被合并的提交；这次的日志直接显示的是 main 分支文件的内容变了，HEAD 文件本身没有读（HEAD 仍是 `ref: refs/heads/main`，这是从第 31 行的分支文件内容推出来的，没有 `cat .git/HEAD`）。

### §7.3 两边改了不同的文件

结论：main 改了 b.txt，topic 改了 a.txt，story.txt 两边都没动。合并结果里每个文件取改了它的那一边；这个判断只靠比较三处的文件对象名字就能做出，新对象只有 1 个目录对象和 1 个提交对象，没有新的文件对象。

![H4b 三个文件在共同祖先、main、topic 里的文件对象名](pics/03-shot-h4b-three-columns.svg)

| 文件 | 共同祖先 | main | topic | 合并结果的目录对象里记的名字 |
|---|---|---|---|---|
| a.txt | `4a58007` | `4a58007` | `e4b5094` | `e4b5094`（取 topic 的） |
| b.txt | `65b2df8` | `b08c9b9` | `65b2df8` | `b08c9b9`（取 main 的） |
| story.txt | `fa2da6e` | `fa2da6e` | `fa2da6e` | `fa2da6e` |

来源：三列是 H4b-merge-files.log 第 25–28 行，结果是第 58–61 行。

读这段输出：

1. 每个文件，先看共同祖先那一列和 main、topic 两列：a.txt 里祖先和 main 相同、topic 不同，所以取 topic 的；b.txt 里祖先和 topic 相同、main 不同，所以取 main 的；story.txt 三列相同，原样保留（第 26–28 行对第 59–61 行）。
2. 合并输出是 `Merge made by the 'ort' strategy.`，退出码 0（第 32–35 行）。
3. 合并提交 `d7976f2` 有两行 parent：`19d04a5`（main）和 `c4cc9c9`（topic）（第 46–47 行）。
4. 新对象：目录对象 `b43055b`（103 字节）和提交对象 `d7976f2`（273 字节），共 2 个（第 54–57 行）。

![H4b 合并提交的内容，两行 parent；自标记以来新建的对象只有 1 个目录对象和 1 个提交对象](pics/03-shot-h4b-new-objects.svg)

要注意的一点：日志里没有新的文件对象，a.txt、b.txt 的内容在合并结果里用的是原来已有的文件对象。由此推断这一类合并没有读文件内容，只比较了名字。这是从「没有新文件对象」推出的，日志没有直接记录 Git 读了哪些文件，推断。

### §7.4 两边改了同一个文件的不同行

结论：topic 改 story.txt 的第 2 行，main 改它的第 9 行。只有这一种情形 Git 需要看文件里面：它把两处改动合在一起，写出一个名字和三个来源都不同的新文件对象，新对象共 3 个：1 个文件对象、1 个目录对象、1 个提交对象。

![H4c story.txt 在共同祖先、main、topic 里的三个名字](pics/03-shot-h4c-three-names.svg)

手册对「没有重叠的改动」的说法：

> Among the changes made to the common ancestor’s version, non-overlapping ones (that is, you changed an area of the file while the other side left that area intact, or vice versa) are incorporated in the final result verbatim.

意思是：在相对共同祖先版本所做的改动里，没有重叠的那些（即你改了文件的一块，另一边没动那一块，或者反过来）原样进入最终结果。
来源：git 2.53.0 的手册 git-merge，M-git-merge.txt 第 377–380 行。

读这段输出：

1. story.txt 在共同祖先、main、topic 里的名字是 `fa2da6e`、`ca7c343`、`fba56b3`，三个都不同（H4c-merge-lines.log 第 23–24 行）。
2. 合并输出多了一行 `Auto-merging story.txt`，然后是 `Merge made by the 'ort' strategy.`，退出码 0（第 28–32 行）。
3. 合并后 story.txt 里第 2 行是 `line 2 (topic)`，第 9 行是 `line 9 (main)`（第 36、43 行）。
4. 合并结果里 story.txt 的名字是 `f8fa8fd`，和上面三个都不同（第 46 行）。
5. 新对象有 3 个：目录对象 `4c3ecf5`（103 字节）、提交对象 `cc721a1`（273 字节）、文件对象 `f8fa8fd`（86 字节）（第 49–53 行）。a.txt、b.txt 在 index 里的名字没变（第 63–64 行）。

![H4c 合并结果：story.txt 是新的文件对象，新对象共 3 个](pics/03-shot-h4c-merge-new-objects.svg)

对比上一节：同样是两边各改一处，改的是不同文件时没有新文件对象，改的是同一个文件时多了 1 个文件对象。差别在于合并结果能不能直接用某一边已有的文件对象。

### §7.5 两边改了同一行：冲突，和三条出路

结论：两边都改 story.txt 的第 5 行时，合并停下来，退出码 1。index 里 story.txt 有三项，编号 1、2、3 分别是共同祖先、main、topic 的版本；工作目录里的文件带冲突标记；`.git/MERGE_HEAD` 记着 topic 的提交。之后有三条出路：放弃、解决后提交、选一边；选一边的命令只改工作目录，要再 `git add` 才改 index。

![H4d 冲突后 index 里 story.txt 的三项](pics/03-shot-h4d-conflict-index.svg)

| index 里的项 | 编号 | 文件对象 | 第 5 行 |
|---|---|---|---|
| story.txt | 1 | `fa2da6e` | `line 5` |
| story.txt | 2 | `ed00166` | `line 5 (main)` |
| story.txt | 3 | `379c2c3` | `line 5 (topic)` |

来源：H4d-merge-conflict.log 第 32–34 行（三项）、第 40–47 行（第 5 行）。a.txt、b.txt 仍是编号 0（第 30–31 行）。

手册对冲突怎么呈现的说法：

> When both sides made changes to the same area, however, Git cannot randomly pick one side over the other, and asks you to resolve it by leaving what both sides did to that area.

意思是：两边改了同一块时，Git 不能随便选一边，而是把两边各自的改动都留在那里，请你来解决。
来源：git 2.53.0 的手册 git-merge，M-git-merge.txt 第 380–382 行。

读这段输出：

1. 合并输出 `CONFLICT (content): Merge conflict in story.txt`，退出码 1；`git status --short` 是 `UU story.txt`（H4d-merge-conflict.log 第 22–28 行）。
2. 工作目录里的 story.txt 在第 5 行位置有 `<<<<<<< HEAD`、`line 5 (main)`、`=======`、`line 5 (topic)`、`>>>>>>> topic`（第 53–57 行）。
3. `.git/MERGE_HEAD` 的内容是 `25c7654…`，就是 topic 的提交（第 79–80 行，对照第 17 行）；`MERGE_MSG` 里写着 `Merge branch 'topic'` 和 `# Conflicts:` 下的 `story.txt`（第 81–85 行）。冲突状态下 `.git` 里出现 `AUTO_MERGE`、`MERGE_HEAD`、`MERGE_MODE`、`MERGE_MSG`、`ORIG_HEAD`（第 63–70 行）。

![H4d 工作目录里的冲突标记，MERGE_HEAD 和 MERGE_MSG](pics/03-shot-h4d-markers-merge-head.svg)

我原先的预测：这一点我没有想到。预测里只写了 index 里会有三项，没有提对象库会不会变。  
实测：冲突状态下对象库已经多了 2 个对象：目录对象 `1e4155d`（103 字节）和文件对象 `37cc9c5`（128 字节）（H4d-merge-conflict.log 第 86–91 行）。  
结论改成：冲突的那一刻 Git 已经写了对象。`37cc9c5` 是什么，日志没有打印它的内容；它的 128 字节等于带标记的 story.txt 的字节数（推算：前 4 行 28 字节，标记和第 5 行的两个版本 13 + 14 + 8 + 15 + 14 = 64 字节，后 5 行 36 字节，28 + 64 + 36 = 128），所以它很可能就是带标记的文件；`1e4155d` 是以它为 story.txt 的目录对象这一点，日志也没有直接显示，是推断。`AUTO_MERGE` 这个文件在日志里只出现在 `ls .git` 的列表里（第 64 行），里面写了什么没有读；这两个对象有什么用，没有查。

三条出路。

出路一，放弃合并：`git merge --abort`，退出码 0；`git status --short` 没有输出；index 里 story.txt 回到编号 0 的 `ed00166`（main 的版本）；`.git/MERGE_HEAD` 不存在（H4d-merge-conflict.log 第 95–105 行）。

![H4d 放弃合并之后：状态干净，story.txt 回到编号 0，MERGE_HEAD 消失](pics/03-shot-h4d-abort.svg)

出路二，自己解决后提交：把第 5 行写成 `line 5 (main and topic)`，`git add story.txt` 之后 index 里 story.txt 只剩一项，编号 0，名字 `cdd4b61`；提交后的合并提交 `c8b5707` 有两行 parent：`11bb8e1`（main）和 `25c7654`（topic）（第 111–125 行）。

![H4d 解决后 add：index 里只剩编号 0 的一项；提交有两行 parent](pics/03-shot-h4d-resolve.svg)

从第一个标记起新建的对象一共 5 个：冲突时的 2 个，加解决后的目录对象 `99159d9`、提交对象 `c8b5707`、文件对象 `cdd4b61`（第 135–141 行）。

出路三，选一边：在另一份处于冲突状态的副本里，`git checkout --theirs story.txt` 输出 `Updated 1 path from the index`；工作目录里第 5 行变成 `line 5 (topic)`，但 index 仍是三项，`git status --short` 仍是 `UU story.txt`；`git add story.txt` 之后 index 里只剩编号 0 的 `379c2c3`，状态变成 `M  story.txt`（第 143–161 行）。

![H4d checkout --theirs 之后：只改工作目录，add 之后 index 才变](pics/03-shot-h4d-theirs.svg)

把三条出路并排：

| 出路 | 命令 | 做完 index 里 story.txt | 工作目录里 story.txt 第 5 行 | 新提交 |
|---|---|---|---|---|
| 放弃 | `git merge --abort` | 编号 0，`ed00166` | 回到 main 的版本（第 100–102 行；工作目录文件没有 cat，状态干净是第 98 行） | 没有 |
| 解决后提交 | 改文件、`git add`、`git commit` | 编号 0，`cdd4b61` | `line 5 (main and topic)` | 有，两行 parent |
| 选一边 | `git checkout --theirs`，再 `git add` | add 之前三项，add 之后编号 0 的 `379c2c3` | `line 5 (topic)` | 日志里没有继续提交 |

没有验证的：放弃合并之后工作目录里文件的内容没有 cat，只有 `git status --short` 无输出这一条间接证据；选 `--ours` 没有做。

### §7.6 九种单路径情形

结论：把九个文件放进同一次合并，每个文件落在一种情形里，结果和 index 里的项都由三个版本的关系决定。只有一边改了，取那一边；两边改成一样，取它；两边改成不同，冲突，index 里三项；一边删了、另一边没动，删掉；一边删了、另一边改了，冲突，index 里两项，工作目录里留着改过的文件；一边新增或两边新增同样内容，加进来。

![合并时每个路径的九种情形](pics/03-merge-nine-cases.svg)

| 文件 | 共同祖先、我方、对方各是什么 | 结果 | index 里的项（编号：名字） | 工作目录 |
|---|---|---|---|---|
| f1 | 三处相同，`ce4717b` | 保持 | 0：`ce4717b` | 有，第一行 `f1 base` |
| f2 | 祖先 `4853330`，我方 `4d29a60`，对方 `4853330` | 只有我方改了，取我方 | 0：`4d29a60` | 有，`f2 ours` |
| f3 | 祖先 `15752f1`，我方 `15752f1`，对方 `de87c9e` | 只有对方改了，取对方 | 0：`de87c9e` | 有，`f3 theirs` |
| f4 | 祖先 `98e2275`，我方、对方都是 `81d439d` | 两边改成同样内容，取它 | 0：`81d439d` | 有，`f4 same` |
| f5 | 祖先 `574f26f`，我方 `4034f20`，对方 `10aa8d6` | 冲突 | 1：`574f26f`，2：`4034f20`，3：`10aa8d6` | 有，第一行 `<<<<<<< HEAD` |
| f6 | 祖先 `d5007c8`，我方没有，对方 `d5007c8` | 我方删了、对方没动，删掉 | 没有 | 没有 |
| f7 | 祖先 `6ea21d5`，我方没有，对方 `ec86020` | 冲突（修改与删除） | 1：`6ea21d5`，3：`ec86020`，没有编号 2 | 有，`f7 theirs` |
| f8 | 祖先没有，我方没有，对方 `b1f2488` | 只有对方新增，加进来 | 0：`b1f2488` | 有，`f8 theirs` |
| f9 | 祖先没有，我方、对方都是 `2806996` | 两边新增同样内容，加进来 | 0：`2806996` | 有，`f9 same` |

来源：三个版本是 H4e-merge-ninecases.log 第 27–36 行，index 的项是第 49–60 行，逐个文件的汇总是第 71–80 行。

![H4e 合并的输出和 index：f5、f7 有多个编号](pics/03-shot-h4e-merge-index.svg)

![H4e 逐个文件：index 里的项、工作目录里有没有、第一行](pics/03-shot-h4e-per-file.svg)

读这段输出：

1. 合并输出两条冲突信息：`CONFLICT (content): Merge conflict in f5` 和 `CONFLICT (modify/delete): f7 deleted in HEAD and modified in theirs.  Version theirs of f7 left in tree.`，总退出码 1（H4e-merge-ninecases.log 第 38–43 行）。
2. `git status --short` 只列出四个文件：`M  f3`、`UU f5`、`DU f7`、`A  f8`（第 44–48 行）。f1、f2、f4、f6、f9 不出现，是因为它们和合并前的 HEAD 相比没有变化（f6 在我方本来就已删除）。这一句里「因为」是推断，日志没有解释。
3. f6 在 `ls` 的列表里没有（第 61–69 行），index 里也没有（第 49–60 行）。f7 的编号 2 缺失，对应我方已经删除。

手册里三方合并的说明，对象是 `git read-tree`：

> When performing a merge of another branch into the current branch, we use the common ancestor tree as <tree1>, the current branch head as <tree2>, and the other branch head as <tree3>.

意思是：把另一个分支合并进当前分支时，共同祖先的树当作第一棵，当前分支的头当作第二棵，另一个分支的头当作第三棵。
来源：git 2.53.0 的手册 git-read-tree，M-git-read-tree.txt 第 222–224 行。

这一段手册讲的是 `git read-tree -m` 用三棵树时的编号 1、2、3；本节日志里 `git merge` 留在 index 里的编号和它对得上：编号 1 是共同祖先的，2 是我方的，3 是对方的（f5 的三项，f7 的编号 1 和 3）。`git merge` 内部是不是调用 `read-tree`，这里没有查，只能说结果的编号含义一致。同一段手册还写着，名字在两边相同的情形会回到编号 0，日志里 f2、f3、f4 的结果与此一致（M-git-read-tree.txt 第 226–239 行）。

### §7.7 变基只是把提交重做一遍

结论：变基把 topic 上的两个提交在 main 的新位置上各重做一遍，得到两个新名字的提交，说明和作者时间不变，提交者时间和 parent 是新的；旧的两个提交还在对象库里。变基一共新增 4 个对象：2 个提交对象和 2 个目录对象。

![H4f 变基之后：两个新提交，作者时间不变，提交者时间和 parent 变了；fsck 的结果](pics/03-shot-h4f-rebase-result.svg)

读这段输出：

1. 变基前 topic 上是 `53a1998 topic 1` 和 `16ed9ba topic 2`，目录对象分别是 `c97f15c`、`b5d932f`；变基后是 `114fc05 topic 1` 和 `ba51b3c topic 2`，在 `d1c5f97 main 1` 之上，目录对象分别是 `b43055b`、`7c20006`（H4f-rebase.log 第 17–26 行，第 35–42 行）。
2. 作者时间仍是 15:05:00 和 15:06:00，提交者时间都是 15:20:00（第 41–42 行）；`topic~1` 的 parent 是 `d1c5f97`（第 43–47 行）。
3. `.git/ORIG_HEAD` 里是旧的 `16ed9ba`（第 48–49 行）。
4. 带日志的 `git fsck` 没有输出，`git fsck --no-reflogs` 报 `dangling commit 16ed9ba…`（第 59–63 行）；旧的 `53a1998` 不在报告里，推断是因为它是 `16ed9ba` 的 parent。
5. 对象数从 `count: 14` 变成 `count: 18`，增加 4 个（第 28、58 行；推算：2 个提交 + 2 个目录对象，没有新文件对象）。

我原先的预测：旧提交只靠 `ORIG_HEAD` 和日志留在对象库里。  
实测：`ORIG_HEAD` 里确实是 `16ed9ba`（第 49 行），但 `fsck --no-reflogs` 仍把它报成没人指向的提交（第 62 行），只有把日志算进去时才不报（第 60 行）。  
结论改成：保护旧提交不被 fsck 报告的是日志（reflog），不是 `ORIG_HEAD`；`ORIG_HEAD` 会不会让 `gc` 保留它，没有测。

### §7.8 小结

结论：合并写出的东西随情形不同，从没有新对象（fast-forward）到 5 个对象（冲突后解决）；每种情形都落在「几个新对象，加上改几个已有的小文件」上，不重写旧对象。

| 情形 | 新对象 | 变的地方 | 来源 |
|---|---|---|---|
| fast-forward | 0 | main 分支文件里的名字，index，工作目录，日志 | H4a 第 31–48 行 |
| 改不同的文件 | 2：1 个目录对象、1 个提交对象 | 提交里有两行 parent | H4b 第 46–57 行 |
| 改同一文件的不同行 | 3：多 1 个文件对象 | 同上，story.txt 是新文件对象 | H4c 第 45–53 行 |
| 冲突后解决并提交 | 5：冲突时先写 2 个，解决后 3 个 | 合并过程中有 `MERGE_HEAD` 等文件，提交后有两行 parent | H4d 第 86–141 行 |
| 冲突后放弃 | 冲突时已有的 2 个，放弃之后还在不在没有单独量 | index 回到编号 0，`MERGE_HEAD` 消失 | H4d 第 95–105 行 |
| 变基 | 4 | topic 分支文件指向新提交；旧提交没有分支指着 | H4f 第 57–63 行 |

C5·历史必然分叉 决定了合并这件事一定要有：两条线分开以后，只有合并出一个有两个 parent 的提交，两条线才能接上。C2·版本要记来源 决定了它做得到：共同祖先靠提交里的 parent 行找，两行 parent 又把两边的来源都记下来。

## §8 第 6 站 打包和清理

结论：`git gc` 把松散对象收进打包文件，把分支名收进 `packed-refs`，还顺带写出 commit-graph。打包文件里相似的对象可以只存差异；没人指向的对象不会立刻删，按文件时间的年龄清，被日志指着的提交在日志过期之前一直保留。

这一站的实验是 H5a 到 H5e。H5a、H5b、H5c 在两个新目录里各跑一遍：H5a 只有工作目录路径不同，H5b 只有路径和时钟不同，H5c 只有一条日志的时间戳差 1 秒，其余相同（FACTS-how-pack-gc.md 的说明）。H5d、H5e 在只读的大仓库上跑。

### §8.1 git gc 之后对象在哪

结论：默认的 `git gc` 之后，13 个有人指向的对象进了一个打包文件，那个没人指向的文件对象没有留成松散对象，也没有被删，而是单独进了第二个打包文件，旁边还有一个 `.mtimes` 文件。分支名进了 `packed-refs`，`.git/objects/info/` 下多了 commit-graph。再跑 `git gc --prune=now`，第二个打包文件消失，那个文件对象读不出来了。

![git gc 之后对象在哪](pics/03-pack-and-cruft.svg)

| 时刻 | 松散对象（count） | 打包文件个数 | 打包的对象数 | 来源（H5a-gc-small.log） |
|---|---|---|---|---|
| gc 之前 | 14（13 个有人指向，1 个没人指向） | 0 | 0 | 第 21–29 行 |
| 默认 `git gc` 之后 | 0 | 2 | 14 | 第 51–59 行 |
| `git gc --prune=now` 之后 | 0 | 1 | 13 | 第 128–136 行 |

![H5a 默认 git gc 之后：两个打包文件和它们的文件](pics/03-shot-h5a-after-gc.svg)

读这段输出：

1. gc 之前对象库里有 13 个松散对象，再用 `git hash-object -w` 写入一个文件对象 `0d38494`，共 14 个；`git fsck` 报 `dangling blob 0d38494…`（第 9–10 行，第 19–22 行，第 45–47 行）。
2. 默认 `git gc` 之后，两个打包文件：`pack-c5bcc7d…`（`.pack` 1113 字节、`.idx` 1436、`.rev` 104）和 `pack-6265fd9…`（`.pack` 120、`.idx` 1100、`.rev` 56，另有 `.mtimes` 56）（第 63–78 行）。另外出现了 `.git/objects/info/commit-graph` 和 `.git/objects/info/packs`（第 61–62 行）。
3. `git verify-pack -v` 显示：`pack-c5bcc7d` 里是 13 个对象，3 个提交、6 个目录对象、4 个文件对象，全部 `non delta`；`pack-6265fd9` 里只有 `0d38494`（第 87–106 行）。只有第二个打包文件带 `.mtimes`（第 83–85 行）。

![H5a 带 .mtimes 的打包文件里只有没人指向的那个文件对象](pics/03-shot-h5a-cruft-verify.svg)

4. `.git/refs` 下没有任何文件，`.git/packed-refs` 里是一行文件头和 `refs/heads/feature`、`refs/heads/main` 两行（第 107–112 行）。
5. 没人指向的文件对象 `0d38494` 仍能读出来（`git cat-file -t` 输出 `blob`），松散文件所在的目录 `.git/objects/0d/` 已不存在；`git fsck` 仍然报它是 dangling（第 79–81 行，第 113–119 行）。
6. `git gc --prune=now` 之后只剩 `pack-c5bcc7d…`，同样的名字和字节数，第二个打包文件和 `.mtimes` 都没了；`git fsck` 没有输出；`git cat-file -t 0d38494…` 报 `fatal: git cat-file: could not get object info`，退出码 128（第 137–149 行，第 172–177 行）。

![H5a git gc --prune=now 之后：只剩一个打包文件，那个文件对象读不出来](pics/03-shot-h5a-prune-now.svg)

我原先的预测：没有把握。可能留在松散目录里，也可能进一个单独的打包文件并带 `.mtimes` 文件。  
实测：是后一种。它被写进了第二个打包文件，带 `.mtimes`，仍然读得出来（H5a-gc-small.log 第 63–66 行，第 114–119 行）。  
结论改成：默认 `git gc` 对没人指向的对象是单独收进一个打包文件；要删，要加 `--prune=now`。手册对 `gc.cruftPacks` 的说明是：

> Store unreachable objects in a cruft pack (see git-repack(1)) instead of as loose objects. The default is true.

意思是：把没人指向的对象存进 cruft 打包文件（手册里叫 cruft pack），而不是松散对象；默认是开的。
来源：git 2.53.0 的手册 git-config，M-git-config.txt 第 3714–3715 行。

这和实测的第二个打包文件对得上。cruft 打包文件是 Git 的叫法；本实验只看到了它的文件和带 `.mtimes`，没有读它的格式以外的实现。

三个文件各是什么，用手册的话来对照：

> The Git pack format is how Git stores most of its primary repository data.

意思是：打包文件格式是 Git 存放大部分主要仓库数据的方式。
来源：git 2.53.0 的手册 gitformat-pack，M-gitformat-pack.txt 第 14–15 行。

> The list of identifiers, and other information, of the objects in a pack, to assist in efficiently accessing the contents of a pack.

意思是：打包文件索引是这个打包文件里各个对象的名字和其他信息的清单，用来帮助高效地读取打包文件里的内容。
来源：git 2.53.0 的手册 gitglossary 里 pack index 一条，M-gitglossary.txt 第 316–317 行。

> The ith value is the modification time (mtime) of the ith object in the corresponding pack by lexicographic (index) order.

意思是：第 i 个值是对应打包文件里按名字顺序排的第 i 个对象的修改时间。
来源：git 2.53.0 的手册 gitformat-pack，M-gitformat-pack.txt 第 337–339 行。

文件大小和手册里的版本 2 索引格式对得上，这是推算：`.idx` 有 8 字节头、1024 字节的 256 项扇出表、每个对象 20 字节名字加 4 字节校验加 4 字节偏移、40 字节尾部，13 个对象是 8 + 1024 + 13 × 28 + 40 = 1436，1 个对象是 8 + 1024 + 28 + 40 = 1100（日志第 72、76 行；格式见 M-gitformat-pack.txt 第 275–307 行）。`.pack` 是 12 字节头加各对象加 20 字节尾，第二个是 12 + 88 + 20 = 120（`verify-pack` 里那个对象占 88 字节，第 88 行）。字节级的格式不在这一篇讲。

没有验证的：commit-graph 和 `.git/objects/info/packs` 是 `git gc` 默认做的，这是从它们出现在 gc 之后的文件列表里看出来的（第 60–62 行），没有读 gc 的实现；两个打包文件的名字 `6265fd9`、`c5bcc7d` 是什么算出来的，没有查。

### §8.2 包里谁整存，谁存差异

结论：在 2005 年那个内核仓库的打包文件里，`kernel/sched.c` 在 v2.6.12 之前的历史里一共有 6 个版本：1 个整份存放（最老的一个，未压缩 126896 字节，磁盘上 44000 字节），5 个存成差异（磁盘上 53 到 510 字节），差异的基都是这个文件的其他版本，这里最深的链是 2 层。整个打包文件里最长的差异链是 46。读一个差异存放的版本，用时看不出和整份存放的有区别。

仓库是第二篇用的那个：1860 个提交、31622 个对象（第二篇 §10.2）。`.pack` 是 58100639 字节（H5d-pack-deltas-2005.log 第 14–17 行），整个打包文件里 18887 个整份存放、12735 个存成差异（第二篇 §10.2，对应本日志第 56 行的 `non delta: 18887 objects`；推算：31622 − 18887 = 12735）。

| 版本（新到旧） | 未压缩字节 | 磁盘上字节 | 差异的基 | 深度 |
|---|---|---|---|---|
| `f12a0c8` | 127356 | 510 | `f69c4a5` | 1 |
| `66b2ed7` | 127329 | 53 | `f12a0c8` | 2 |
| `0dc3158` | 127343 | 448 | `f69c4a5` | 1 |
| `5dadcc6` | 127293 | 56 | `0dc3158` | 2 |
| `9bb7489` | 126902 | 145 | `0dc3158` | 2 |
| `f69c4a5` | 126896 | 44000 | 无，整份存放 | 无 |

来源：H5d-pack-deltas-2005.log 第 24–31 行（大小、基），第 47–52 行（深度）。6 个提交、6 个不同的文件对象见第 19–22 行。

![H5d kernel/sched.c 的 6 个版本在打包文件里怎么存](pics/03-shot-h5d-delta-table.svg)

读这张表：

1. 5 个差异存放的版本，它们的基全都是这 6 个版本里的某一个（第 39 行 `yes=5 no=0`）。基连成的是一棵树，不是一条线：`f69c4a5` 是 `f12a0c8` 和 `0dc3158` 的基，`0dc3158` 又是 `5dadcc6` 和 `9bb7489` 的基（第 47–52 行）。
2. 整份存放的是最老的 `f69c4a5`，不是最新的；最新的 `f12a0c8` 是它的深度 1 的差异（第 26、31、48 行）。
3. 磁盘上字节：整份 44000，差异最小 53、中位数 145、最大 510（第 36、38 行）。
4. 这 6 个版本里最深的是 2 层（第 53–54 行）。整个打包文件的链长从 1 到 46，长度 46 的有 3 个对象（第 56–102 行，第 102 行）。

![H5d 这几个版本的链深度，和整个打包文件的链长统计](pics/03-shot-h5d-depth.svg)

我原先的预测：整份存放的那个版本是几 KB。  
实测：44000 字节（H5d-pack-deltas-2005.log 第 31 行、第 41 行）。  
结论改成：整份存放的版本磁盘上占 44000 字节，因为 `sched.c` 本身有 126896 字节；差异存放的版本是 53 到 510 字节，两者相差 86 倍以上（推算：44000 ÷ 510 = 86.3）。

读的代价：

| 读哪一个 | 5 次单次 | 连读 100 次的总时间 |
|---|---|---|
| 最新版本 `f12a0c8`（深度 1） | 都是 0.001 s | 0.077 s |
| 深度最大的 `66b2ed7`（深度 2） | 都是 0.001 s | 0.074 s |
| 对照：`git rev-parse HEAD`，不读对象 | 无 | 0.044 s |

来源：H5d-pack-deltas-2005.log 第 107–130 行。文件缓存是热的（第 1 行），单次各热身 1 次、记 5 次；连读 100 次每种只跑了 1 遍。每个进程平均 0.77 ms、0.74 ms、0.44 ms（推算：总时间 ÷ 100）。

![H5d 读两个版本的用时：单次都是 0.001 s，连读 100 次约 0.075 s](pics/03-shot-h5d-read-times.svg)

这里要说清楚：整份存放的 `f69c4a5` 本身没有计时，被计时的两个都是差异存放的（深度 1 和深度 2）；整个打包文件里最深的 46 层的对象也没有计时。所以「读差异存放的版本不比整份慢」这件事，这次只能说成：深度 1 和深度 2 的两个读起来用时无法区分，且比起每次启动一个 Git 进程只多一点点（每个进程约 0.3 ms，推算：0.77 − 0.44）。

手册对差异压缩的说明：

> The objects are first internally sorted by type, size and optionally names and compared against the other objects within --window to see if using delta compression saves space. --depth limits the maximum delta depth; making it too deep affects the performance on the unpacker side, because delta data needs to be applied that many times to get to the necessary object.

意思是：对象先在内部按类型、大小和可选的名字排序，再和 `--window` 范围内的其他对象比较，看用差异压缩能不能省空间；`--depth` 限制差异的最大深度，太深会影响读的一方，因为要取到需要的对象得把差异应用那么多次。
来源：git 2.53.0 的手册 git-pack-objects，M-git-pack-objects.txt 第 126–132 行。

> The default value for --window is 10 and --depth is 50. The maximum depth is 4095.

意思是：`--window` 默认 10，`--depth` 默认 50，最大深度 4095。
来源：git 2.53.0 的手册 git-pack-objects，M-git-pack-objects.txt 第 134–135 行。

整个打包文件最长链是 46，没有超过默认的 50（推算：46 < 50）；这个打包文件是用什么参数打的，日志没有记录，所以只能说「没有超过默认深度」，不能说它就是按默认参数打的。

没有验证的：Git 具体怎么从这 6 个版本里选出某一个当基，没有查。手册说的是对象先按类型、大小排序、在窗口里比较；日志只显示选出来的基都是同一个文件的版本，选择的规则和比较的办法都没有看。

### §8.3 没人指向的对象按年龄清

结论：三个没人指向的文件对象，只有对象文件的修改时间早于两周的那一个被 `git prune --expire=2.weeks.ago` 和默认的 `git gc` 删掉；刚写的和重新 add 过的两个留下来。重新 add 同样的内容会把已有对象文件的修改时间改成现在，所以清理看的年龄是这个时间。

三个对象（H5b-prune-age.log 第 8–13 行）：`547c923`（old）、`fd7f31a`（fresh）、`f9de395`（refreshed）。

| 时刻 | old `547c923` | fresh `fd7f31a` | refreshed `f9de395` | 来源 |
|---|---|---|---|---|
| 写入、`touch -d '3 weeks ago'` 之后的修改时间 | 2026-11-01 | 2026-11-22 | 2026-11-01 | 第 24–29 行 |
| 把 refreshed 的内容重新 `git add` 再 `git rm --cached` 之后 | 2026-11-01 | 2026-11-22 | 2026-11-22 01:23:56.384 | 第 34–43 行 |
| `git prune --expire=2.weeks.ago` 之后能读出吗 | 不能，退出码 128 | 能 | 能 | 第 57–69 行 |
| 默认 `git gc`（另一份副本里）之后能读出吗 | 不能，退出码 128 | 能 | 能 | 第 91–102 行 |

![H5b 改修改时间，再 add 一次：refreshed 的修改时间变成现在，其余不变](pics/03-shot-h5b-mtime-readd.svg)

![H5b git prune --expire=2.weeks.ago 只删了 old](pics/03-shot-h5b-prune.svg)

读这段输出：

1. `touch` 只对 old 和 refreshed 做，把它们的修改时间改成三周前（第 24–25 行，第 27、29 行）。这是改时间，不是真的等了三周。
2. 把 refreshed 的内容再 `git add` 一次又撤销，`git status --short` 无输出（第 34–39 行）。refreshed 的修改时间变成现在，old 和 fresh 没变（第 41–43 行）。日志在这一步之后没有再数对象，所以「没有新对象」这一点在 H5b 里没有直接数过，对象没有新增的结论来自第二篇 §9.2.2。
3. 三个都被 `git fsck` 报成 dangling（第 45–49 行）。
4. `git prune --expire=2.weeks.ago -v` 只打印 `547c923… blob`；之后 old 读不出，其余两个读得出，对象文件列表里是 13 个有人指向的加 fresh、refreshed（第 57–85 行）。
5. 在 `cp -a` 保留了修改时间的副本里跑默认 `git gc`：old 读不出来，另两个读得出（第 51–55 行，第 91–102 行）。活下来的两个在第二个打包文件里，该文件带 `.mtimes`，`verify-pack` 里是 `f9de395` 和 `fd7f31a` 两行；old 不在任何一个打包文件里（第 103–140 行，第 136–140 行）。`git fsck` 仍报那两个是 dangling（第 131–134 行）。

![H5b 默认 git gc 之后：活下来的两个在带 .mtimes 的打包文件里](pics/03-shot-h5b-gc-survivors.svg)

这解释了第二篇 §9.2.2 里的观察：把库里已有的内容再 `git add`，不多对象，已有的那个对象文件的修改时间被更新成现在。这一节的结果是：被更新的就是清理时看的那个时间。refreshed 和 old 一开始都被改成三周前，唯一的区别是 refreshed 被重新 add 过一次，结果 old 被清掉、refreshed 留下。

手册对 `gc.pruneExpire` 的说明：

> When git gc is run, it will call prune --expire 2.weeks.ago (and repack --cruft --cruft-expiration 2.weeks.ago if using cruft packs via gc.cruftPacks or --cruft).

意思是：运行 `git gc` 时会调用 `prune --expire 2.weeks.ago`（如果用 cruft 打包文件，还会调用 `repack --cruft --cruft-expiration 2.weeks.ago`）。默认是两周。
来源：git 2.53.0 的手册 git-config，M-git-config.txt 第 3723–3725 行。

> This feature helps prevent corruption when git gc runs concurrently with another process writing to the repository; see the "NOTES" section of git-gc(1).

意思是：这个宽限期可以防止 `git gc` 和另一个正在往仓库里写东西的进程同时运行时出现损坏。
来源：git 2.53.0 的手册 git-config，M-git-config.txt 第 3728–3730 行。

没有验证的：「两周」是靠修改文件时间模拟的，没有真的等；被打进 `.mtimes` 的对象用的是不是同一个时间，只能说日志里 `fresh` 和 `refreshed` 在 gc 之后都活着，old 被清掉，一致；`.mtimes` 里实际写的数值没有解析。

### §8.4 日志保护被丢开的提交

结论：`git reset --hard HEAD~1` 之后，旧的最新提交不在任何分支上，但日志（reflog）里还记着它：`git fsck` 不报它，`git fsck --no-reflogs` 才报，`git gc --prune=now` 也留着它。把日志过期之后，`git fsck` 才报它，下一次 `git gc --prune=now` 把它删掉。

![哪些对象算有人指向，过期的怎么被清掉](pics/03-reachability.svg)

| 时刻 | `git fsck` | `git fsck --no-reflogs` | `git cat-file -t db00dc5` | 打包的对象数 | 来源（H5c-reflog-protect.log） |
|---|---|---|---|---|---|
| `reset --hard HEAD~1` 之后 | 没有输出 | `dangling commit db00dc5…` | `commit` | 松散 13 个 | 第 5–33 行 |
| 日志还在，`gc --prune=now` 之后 | 未单独跑 | `dangling commit db00dc5…` | `commit` | 13 | 第 35–61 行 |
| `reflog expire --expire=now --all` 之后 | `dangling commit db00dc5…` | 未单独跑 | 未单独跑 | 13 | 第 63–71 行 |
| 再 `gc --prune=now` 之后 | 没有输出 | 未单独跑 | 报错，退出码 128 | 9 | 第 72–93 行 |

![H5c reset --hard 之后：分支上列不出，fsck 不报，fsck --no-reflogs 报](pics/03-shot-h5c-reset-fsck.svg)

![H5c 日志还在时 gc --prune=now：提交仍在，被收进打包文件](pics/03-shot-h5c-gc-keeps.svg)

![H5c 日志过期之后：fsck 报它，gc --prune=now 删掉它](pics/03-shot-h5c-expire.svg)

读这段输出：

1. `git reset -q --hard HEAD~1` 之后，`git log --oneline --all` 只列出 `30dd457`、`5e79627`（第 5–8 行）。feature 分支的日志有 3 行，第 3 行是 `db00dc5… 30dd457… reset: moving to HEAD~1`（第 9–12 行）；`git reflog -3` 的第 2 行是 `db00dc5 HEAD@{1}: commit: add util`（第 13–16 行）。
2. `git fsck` 没有输出；`git fsck --no-reflogs` 报 `dangling commit db00dc5…`；`git cat-file -t` 说它还是 `commit`（第 17–24 行）。
3. 日志还在时 `git gc --prune=now`：提交仍读得出，`in-pack: 13`，`verify-pack` 里有 `db00dc5… commit 213 149 12`，只有一个打包文件，没有 cruft 打包文件（第 35–61 行）。`git fsck --no-reflogs` 仍报它（第 49–51 行）。
4. `git reflog expire --expire=now --all` 之后，`git reflog` 没有输出，`.git/logs/refs/heads/feature` 还在但是空的，`git fsck` 报 `dangling commit db00dc5…`（第 63–71 行）。
5. 再 `git gc --prune=now`：`git cat-file -t db00dc5…` 报 `fatal: git cat-file: could not get object info`，退出码 128；`in-pack: 9`；`git fsck` 没有输出（第 72–93 行）。
6. 13 变 9，少了 4 个：被丢的提交、它的根目录对象、`util.c` 的文件对象、`src` 的目录对象（推算：13 − 9 = 4；这 4 个是哪几个是对照 H5a 的 13 个对象列表和第三个提交的内容推出的，没有逐个核对）。

手册里的默认值：

> git reflog expire removes reflog entries older than this time; defaults to 90 days.

意思是：`git reflog expire` 删掉比这个时间老的日志记录，默认 90 天。
来源：git 2.53.0 的手册 git-config 里的 gc.reflogExpire 一条，M-git-config.txt 第 3740–3741 行。

> git reflog expire removes reflog entries older than this time and are not reachable from the current tip; defaults to 30 days.

意思是：`git reflog expire` 删掉比这个时间老、并且从当前分支尖走不到的日志记录，默认 30 天。
来源：git 2.53.0 的手册 git-config 里的 gc.reflogExpireUnreachable 一条，M-git-config.txt 第 3747–3748 行。

这两个默认值是读手册得到的，没有用等待来测试；实验里用的是 `--expire=now`。按手册的字面，被 `reset` 丢开的这个提交的记录，是「从当前分支尖走不到」的那一类，应该适用 30 天；这一句是对手册的推断，实验没有验证。

手册对「没人指向」的定义是：

> An object which is not reachable from a branch, tag, or any other reference.

意思是：没有从分支、标签或其他引用能走到的对象。
来源：git 2.53.0 的手册 gitglossary 里 unreachable object 一条，M-gitglossary.txt 第 676–677 行。

和前面的联系：第一篇 §2.5.4 里，提交写进了对象库，`git log` 列不出，`git fsck` 报 `dangling commit`；这一节说的是那样的对象之后怎么样：只要日志还记着它就保留，日志过期、年龄够了才被清理。§6.4 里在分离的 HEAD 上提交、再切回分支，留下的提交 `1dd74c7` 也是这样的情形：`git fsck` 没有输出，`git fsck --no-reflogs` 报 `dangling commit 1dd74c7…`（H3c-switch-cases.log 第 392–396 行）。

没有验证的：日志在 `--expire=now` 之前和之后，`git fsck` 没有在每个时刻都跑两种形式（表里标了「未单独跑」）。

### §8.5 commit-graph：数提交变快，列标题不变快

结论：commit-graph 是 `.git/objects/info/` 下的一个文件，给每个提交存了一些元数据。在 v7.4-rc1 的 1505200 个提交上，有它时数提交用 0.670 秒，没有它是 8.012 秒；只列提交名字有它是 2.596 秒、没有是 13.969 秒；而列提交时间和列标题，有它没有它都在 14 到 15 秒。

手册对 commit-graph 存什么的说明：

> The Git commit-graph stores a list of commit OIDs and some associated metadata, including:

意思是：commit-graph 存一份提交名字的清单和一些相关的元数据，包括下面几项。
来源：git 2.53.0 的手册 gitformat-commit-graph，M-gitformat-commit-graph.txt 第 12–13 行。第 15–25 行列出的是：提交的 generation number、根目录对象的名字、提交日期、父提交（用图文件里的位置表示）和可选的 Bloom filter。

> The next 8 bytes store the topological level (generation number v1) of the commit and the commit time in seconds since EPOCH.

意思是：接下来的 8 个字节存这个提交的拓扑层级（第一版 generation number）和以秒计的提交时间。
来源：git 2.53.0 的手册 gitformat-commit-graph，M-gitformat-commit-graph.txt 第 97–98 行。

文件在这个仓库里是 90416064 字节，`core.commitGraph` 没有设置（H5e-commit-graph-now.log 第 12–13 行，第 22–23 行）。文件不是这个实验写的，跑完以后大小和时间没变（第 92 行）；第二篇 §10.6 报告的同一个文件也是 90,416,064 字节。

计时：热身 1 次不记，之后有 commit-graph 记 5 次，不用（`-c core.commitGraph=false`）记 3 次，文件缓存是热的，输出都是 1505200。表里是中位数，单位秒：

| 命令（`v7.4-rc1`） | 有 commit-graph，5 次 | 没有，3 次 | 来源（H5e-commit-graph-now.log） |
|---|---|---|---|
| `git rev-list --count` | 0.670 | 8.012 | 第 29–33 行；第 66–68 行 |
| `git log --format=%H \| wc -l` | 2.596 | 13.969 | 第 38–42 行；第 73–75 行 |
| `git log --format=%ct \| wc -l` | 14.677 | 14.116 | 第 47–51 行；第 80–82 行 |
| `git log --oneline \| wc -l` | 14.969 | 14.720 | 第 56–60 行；第 87–89 行 |

![H5e 有 commit-graph 的 4 个命令各 5 次计时](pics/03-shot-h5e-with-graph.svg)

![H5e 不用 commit-graph 的 4 个命令各 3 次计时](pics/03-shot-h5e-without-graph.svg)

倍数（推算）：数提交 8.012 ÷ 0.670 = 11.96，约 12 倍；只列名字 13.969 ÷ 2.596 = 5.38，约 5.4 倍。

我原先的预测：有 commit-graph 时，数提交和只列名字都在 1 秒左右或更快；列标题仍是约 15 秒。  
实测：数提交 0.670 秒，对；只列名字 2.596 秒，比预测慢；列标题 14.969 秒，对；另外没有预测到的是只列提交时间也要 14.677 秒（H5e-commit-graph-now.log 第 29–60 行）。  
结论改成：commit-graph 对「数提交」帮助最大，对「只列名字」有一部分帮助，对「列提交时间」「列标题」在这次测量里没有帮助。

没查的：只列名字为什么还要 2.6 秒（那一行 user 约 1.3 秒、sys 约 1.8 秒，第 38 行），没有查；列提交时间为什么没有变快，尽管手册说提交时间就存在 commit-graph 里，没有查。这两个现象和第二篇 §10.6 看到的一致：数提交从 7.757 秒降到 0.615 秒，列标题仍是 15 秒（W6f，第二篇 §10.6）；那里留下的「为什么只对前一种有用」，这一节只回答了文件里存了什么，没有回答为什么。

### §8.6 小结

结论：打包和清理这一站做了两件事：把相似的对象存成差异（C1·相邻版本大多相同），把没人指向的对象晚一点再清（C9·随时会被打断）。

1. 打包文件里 `kernel/sched.c` 的 6 个版本只有 1 个整份存放，另外 5 个只占 53 到 510 字节（H5d 第 26–31 行）；整个打包文件 31622 个对象里 12735 个存成差异（第二篇 §10.2）。C1·相邻版本大多相同 在这里是：相邻版本的内容大部分一样，所以存差异省空间。
2. 差异只是打包时的存放方式；读一个版本，得到的还是完整内容。差异链最长 46，没有超过默认的深度 50（H5d 第 102 行）。
3. 没人指向的对象不立刻删：默认 `git gc` 把它们收进带 `.mtimes` 的打包文件，按文件时间过两周才清；被日志指着的提交，日志过期才算没人指向（H5a、H5b、H5c）。
4. 手册说这个宽限期是为了防止 `git gc` 和另一个正在写仓库的进程同时运行时损坏（M-git-config.txt 第 3728–3730 行），C9·随时会被打断 在这里是：别的进程随时可能正在写，清理不能只看「现在有没有人指着」。这是对手册那句话的解读，没有实验验证并发。

## §9 汇总：每条命令读哪里、写哪里、耗时取决于什么

结论：六站走完，可以把每条命令归成同一种形状：读少数几样，写少数几样，耗时取决于「这次改动涉及多少路径」再加上「把 index 整个重写一遍」。只有两类操作例外：要把历史走一遍的，耗时跟提交个数走；要把全部对象过一遍的，耗时跟对象总数走。

你点名的三个时刻那张表（第一篇 §2.5.1，第二篇 §9）讲的是 `git add` 和 `git commit` 在一个文件上的样子。下面这张表把它从两条命令扩到全部六站，从一个文件扩到整棵树。

| 命令 | 读哪里 | 写哪里 | 新增的对象 | 耗时取决于什么 | 在哪一节 |
|---|---|---|---|---|---|
| `git add` | 被加的文件；index | 对象库：库里没有这份内容时写 1 个文件对象；index：整个重写 | 0 或 1 个 | 这个文件的大小；index 的大小 | §3；第二篇 §9.2.2 |
| `git commit` | index | 对象库：失效路径上的目录对象、1 个提交对象；index：整个重写；引用：分支文件和两个日志文件各一行，最后改 | 路径有几层目录就有几个目录对象，再加 1 个提交对象 | 路径的深度；index 的大小 | §4；第二篇 §6.4、§10.1 |
| `git branch` | 引用 | 引用：一个 41 字节的文件和一行日志 | 0 个 | 常数 | §5 |
| `git switch` | 引用；两边路径上的目录对象和要写出的文件对象；index | 工作目录：两边不同的文件；index：整个重写；引用：HEAD 和一行日志，最后改 | 0 个 | 两边不同的路径数；index 的大小 | §6 |
| `git merge` | 三个提交（共同祖先、我方、对方）的目录对象；两边都改了的文件的内容 | 对象库：合出的文件对象、目录对象、1 个提交对象；index：冲突时同一路径三项；工作目录；引用 | 快进时 0 个；否则至少 1 个目录对象和 1 个提交对象 | 两边各自改了多少路径 | §7 |
| `git gc` | 全部引用、日志、对象 | 对象库：把松散对象并进打包文件，删掉过期且没人指向的；引用：packed-refs | 不新增内容，只换存法 | 对象总数 | §8 |
| 对照：`git status` | index；每个文件的大小和时间；信不过时间时才读文件内容 | 有时重写 index | 0 个 | 文件个数 | §3.3；第二篇 §6.3 |

实测的耗时，都出自第二篇 §10.6 的日志，除注明的以外是 5 次的中位数，文件缓存是热的：

| 命令 | 2005 年的内核（17291 个文件、index 1,650,689 字节） | 今天的内核（97348 个文件、index 10,511,656 字节） |
|---|---|---|
| 改一行后 `git add` | 0.008 秒 | 0.032 秒 |
| `git commit` | 0.013 秒，新增 6 个对象 | 0.055 秒，新增 8 个对象 |
| `git branch` | 0.001 秒 | 0.001 秒 |
| `git switch` 到只差 1 个文件的提交 | 0.010 秒，写 1 个文件 | 0.055 秒，写 1 个文件 |
| `git switch` 到差得多的版本 | 写 2201 个文件 0.257 秒 | 写 90358 个文件 6.573 秒 |
| `git status` | 0.012 秒 | 0.075 秒 |

读这两张表：

1. 「写哪里」一列里，index 出现了四次，每次都是整个重写。这就是第二篇 §10.6 量到的那个底：今天的内核上 index 是 10.5 MB，所以 add、commit、切到相邻提交都要 0.03 到 0.06 秒，哪怕只改一行。
2. 「新增的对象」一列里没有一行跟仓库的总文件数有关。提交看路径深度，add 看这份内容以前存没存过，建分支和切分支不新增对象。
3. 引用总是最后改。commit 最后改分支文件（第二篇 §6.4），switch 最后改 HEAD（§6.1）。在这之前被打断，仓库停在旧的状态。
4. `git merge` 和 `git gc` 这两行没有内核上的耗时：合并只在小仓库上做了，没有在内核那棵树上量；两份内核仓库在实验里是只读的，没有对它们跑 `git gc`。能给的只有一个数：一个 6000 个对象的仓库，`git gc` 用了 1.177 秒（第二篇 §4.2 的实验，W2b-rcs-old-revision.log，只量了一次）。
5. 表里没有出现的地方同样说明问题：`git add`、`git commit`、`git branch` 都不写工作目录；`git branch` 和 `git gc` 不碰 index；六条命令没有一条需要连别的机器（C4·没有人人可写的服务器）。

## §10 一个 44 行的小程序：自己写出三种对象，让真的 Git 来读

结论：一个 44 行的 Python 程序，只用 `hashlib` 和 `zlib`，不调用任何 Git 命令，写出了 2 个文件对象、2 个目录对象、1 个提交对象、一个分支文件和 HEAD。真的 Git 读它：五个名字和 Git 自己算的逐个相同，`git fsck --strict` 没有输出，`git log` 列出这个提交，`git checkout -f HEAD -- .` 建出两个文件，之后 `git status` 干净。

程序有多长、调用不调用 Git：`wc -l` 是 44 行；源码里匹配 `subprocess|os.system|os.popen|git ` 的只有第 3 行的注释；`import` 只有一行 `hashlib, os, sys, zlib`（H6-mini-git.log 第 1–10 行）。完整的程序如下，一个字符都没有改：

```python
#!/usr/bin/env python3
# 用法: 03-mini-git.py <空目录>
# 不调用 git 命令,只用 hashlib 和 zlib 手写 5 个对象、一个分支文件和 HEAD。
import hashlib, os, sys, zlib

root = os.path.join(sys.argv[1], ".git")

def put(kind, body):
    # 对象 = "<类型> <长度>\0<内容>";名字 = 这串字节的 SHA-1;文件内容 = 这串字节 zlib 压缩后的结果
    raw = kind.encode() + b" " + str(len(body)).encode() + b"\0" + body
    name = hashlib.sha1(raw).hexdigest()
    path = os.path.join(root, "objects", name[:2], name[2:])
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(zlib.compress(raw))
    print(name, kind)
    return name

def tree(entries):
    # 目录对象每一项 = "<模式> <名字>\0<对象名的 20 字节原始值>",按名字排序
    out = b""
    for mode, name, hexname in sorted(entries, key=lambda e: e[1]):
        out += mode + b" " + name + b"\0" + bytes.fromhex(hexname)
    return put("tree", out)

readme = b"# demo\nA tiny repo for looking inside Git.\n"
# 注意: 下面字符串里的 \\n 是两个字符(反斜杠和 n),要原样写进 C 源码
main_c = b'#include <stdio.h>\n\nint main(void) {\n    printf("hello\\n");\n    return 0;\n}\n'

b1 = put("blob", readme)
b2 = put("blob", main_c)
t_src = tree([(b"100644", b"main.c", b2)])
t_root = tree([(b"100644", b"README.md", b1), (b"40000", b"src", t_src)])

who = "Demo User <demo@example.com> 1795226400 +0800"   # 2026-11-21 10:00:00 +08:00
commit = ("tree %s\nauthor %s\ncommitter %s\n\nfirst commit\n" % (t_root, who, who)).encode()
c = put("commit", commit)

# 分支文件和 HEAD 都是普通文本文件
os.makedirs(os.path.join(root, "refs", "heads"), exist_ok=True)
with open(os.path.join(root, "refs", "heads", "main"), "w") as f:
    f.write(c + "\n")
with open(os.path.join(root, "HEAD"), "w") as f:
    f.write("ref: refs/heads/main\n")
```

程序各部分对应前面哪一节：

| 行号 | 做什么 | 在哪里讲过 |
|---|---|---|
| 1–4 | 用法说明和 `import`，只用 `hashlib`、`os`、`sys`、`zlib` | H6-mini-git.log 第 9–10 行 |
| 6 | 对象和分支都放在给定目录的 `.git` 下 | 第一篇 §2.1 |
| 8–17 `put()` | 对象的内容是「类型、空格、长度、一个零字节、正文」；名字是这串字节的 SHA-1；文件内容是这串字节压缩后的结果；路径是名字的前 2 位当目录、后 38 位当文件名 | 第二篇 §6.1、§9.2.2 |
| 19–24 `tree()` | 目录对象的每一项是「模式、空格、文件名、一个零字节、对象名的 20 个原始字节」，按文件名排序 | 第二篇 §9.2.3 |
| 26–33 | 两个文件的内容，2 个文件对象，`src` 的目录对象，根目录对象 | 第一篇 §3 |
| 35–37 | 提交的正文：`tree` 一行、`author` 一行、`committer` 一行、空行、说明；时间固定为 `1795226400 +0800` | 第二篇 §6.1 |
| 39–44 | 分支文件 `refs/heads/main` 里是提交的名字加换行，`HEAD` 里是 `ref: refs/heads/main` | 本篇 §4.2 |

目录对象这一项的格式，第二篇 §9.2.3 展示的是目录对象每行有模式、文件名和指向的对象的名字；「20 个原始字节」是这个程序写出来的格式，用大小对一下是对得上的（推算）：`src` 的目录对象只有一项，`100644 main.c` 加零字节是 6 + 1 + 6 + 1 = 14 字节，再加 20 字节是 34；根目录对象有两项，`100644 README.md` 加零字节是 17 字节，`40000 src` 加零字节是 10 字节，各加 20 字节是 37 + 30 = 67。真的 Git 对同样名字的两个对象报的大小是 34 和 67（H5a-gc-small.log 第 102–103 行，对象名 `f50ddd4`、`ad2abc3` 与本程序相同）。提交的正文是 169 字节，`5e79627` 在 Git 那边也是 169（H5a 第 94 行；推算：`tree ` 行 46 + `author` 行 53 + `committer` 行 56 + 空行 1 + `first commit` 行 13 = 169）。

程序在空目录 `repo` 里运行，打印五个名字，只创建 7 个文件：`.git/HEAD`、`.git/refs/heads/main` 和 5 个对象文件，没有 `index`，没有 `config`，没有工作目录文件（H6-mini-git.log 第 11–25 行）。

![H6 程序打印的五个名字，创建的 7 个文件，真的 Git 的检查结果](pics/03-shot-h6-run-and-checks.svg)

真的 Git 的检查：

1. 五个名字和 Git 自己的逐个比较，全部相同（H6-mini-git.log 第 75–81 行）：文件对象 `1a1d68e`（README.md）、文件对象 `21c9551`（src/main.c）、目录对象 `ad2abc3`（src）、目录对象 `f50ddd4`（根目录）、提交对象 `5e79627`。比较用的期望值来自真的 Git 在演示仓库里给出的名字（第 76 行）；这五个名字和第二篇 §6.1 里手算复现的一致，也和 H5a 里 Git 自己建的仓库的名字一致（H5a-gc-small.log 第 92–104 行）。
2. `git fsck --no-progress --strict` 没有任何输出，退出码 0（第 27–28 行）。
3. `git log --format='%H %an %ad %s' --date=iso` 列出一行：`5e79627… Demo User 2026-11-21 10:00:00 +0800 first commit`（第 29–31 行）。`git cat-file -p HEAD` 和 `HEAD^{tree}`、`HEAD:src`、`HEAD:src/main.c` 都能正常读出（第 32–49 行）。
4. 目录对象里 `src` 一项，Git 打印的模式是 `040000`（第 40 行），程序写进去的是 `40000`（程序第 33 行）。两者是同一个意思，这是从输出对出来的，没有查文档。

此时没有 index 也没有工作目录文件：`git status --short` 输出 `D  README.md` 和 `D  src/main.c`（第 50–54 行）。这是实际观察到的输出。对它的读法是推断：HEAD 里有这两个文件，index 里没有，所以显示成第一列的 D；日志没有对这个读法做别的验证。

接着让真的 Git 建出 index 和工作目录：

![H6 git checkout -f HEAD -- . 之后：两个文件建出来，status 干净，index 里两项](pics/03-shot-h6-checkout.svg)

![H6 五个名字的逐个比较](pics/03-shot-h6-compare.svg)

5. `git checkout -f HEAD -- .` 退出码 0；工作目录里出现 `./README.md` 和 `./src/main.c`，内容和程序里的字符串一致（`main.c` 里 `printf("hello\n");` 的 `\n` 是反斜杠和 n 两个字符）（第 55–69 行）。
6. 之后 `git status --short` 没有输出；`git ls-files -s` 是 `100644 1a1d68e… 0 README.md` 和 `100644 21c9551… 0 src/main.c`（第 70–74 行）。index 是真的 Git 在这一步建的，程序没有写。

这个程序省掉的东西：index、打包文件、日志（reflog）、锁文件和先写临时文件再改名的步骤；它直接往最终路径写，没有临时文件，也没有锁；第二篇 §6.4 里真的 Git 写对象用的是先写临时文件再取最终名字，这是为了 C9·随时会被打断。程序用的是 C6·版本名没人发号 的结果：名字只由内容算出，所以不需要 Git 的任何帮助就和 Git 的名字相同。

## §11 朴素做法对照真实做法

结论：前面每一节的朴素做法，在这个仓库上实测都比 Git 的做法差一到几个数量级，或者要靠额外的一台机器；Git 的做法都落在「只处理这次变了的那一小部分」上。下表每行的数字都来自日志，朴素做法没有单独实测的地方已注明。

| 要做的事 | 朴素做法 | Git 实际怎么做 | 实测 | 在哪一节 |
|---|---|---|---|---|
| 存一个新版本 | 把整个目录复制一份 | 只写改动路径上的新对象，没改的沿用 | 1860 个版本各存一份，文件内容合计 368,091,340,346 字节（W5d-storage-2005.log 第 38 行）；实际打包文件 56.25 MiB（第 16 行）；改一行再提交新增 6 个对象（W5b-commit-2005.log 第 57 行）。两个数口径不同，前者只算文件内容 | 第二篇 §3.2、§10.1；本篇 §4 |
| 判断文件改没改 | 把每个文件读一遍，算哈希 | 比较 index 里记的大小和时间 | 17291 个文件：全部重算 0.365 秒（W5a-status-2005.log 第 121–125 行），`git status` 0.012 秒（第 24–28 行）。代价：大小和时间没变的改动看不出来，在这个实验的条件下 `update-index --really-refresh` 也没发现（H1c-index-mtime-restore.log 第 138–148 行） | 第二篇 §6.3；本篇 §3.4 |
| 建分支 | 复制整个目录 | 写一个 41 字节的文件；gc 之后是 `packed-refs` 里的一行 | 复制 0.175 秒、236416 KB（W1b-copy-2005.log 第 17–21、23、25 行）；`git branch` 0.001 秒、多一个 41 字节的文件（W5c-branch-switch-2005.log 第 25–33、36–45 行）；gc 之后每个分支一行（H5a-gc-small.log 第 107–111 行） | 第二篇 §10.4；本篇 §5、§8.1 |
| 切分支 | 删掉工作目录，把目标版本整个写出来（这个做法本身没有单独实测，参照量是一棵树有 17291 个文件，W1b-copy-2005.log 第 8 行） | 只改两个版本不同的路径；只打开这些路径上的目录对象 | 100 个文件的仓库里，A 到 B 打开的 6 个目录对象都在路径上，路径外 0 个，写 1 个文件（H3b-switch-objects.log 第 117–119 行、第 127 行）；内核近的一对写 1 个文件 0.010 秒，写 585 个文件 0.097 秒（第二篇 §10.3） | 本篇 §6.1–§6.2；第二篇 §10.3 |
| 合并 | 把每个文件的内容逐个比较 | 先比文件对象的名字，只有两边都改了的文件才看里面 | 三个文件、两边各改一个：新对象 2 个，没有新文件对象（H4b 第 54–57 行）；两边改同一文件的不同行：多 1 个文件对象（H4c 第 49–53 行） | 本篇 §7.3–§7.4 |
| 删掉没用的对象 | 发现没人指向就立刻删 | 先收进带 `.mtimes` 的打包文件，按对象文件的时间过两周才清；被日志指着的提交，日志过期之前一直留着 | `--prune=now` 才立刻删（H5a 第 172–177 行）；三个对象里只有时间早于两周的那个被删（H5b 第 57–69 行）；日志还在时提交被保留（H5c 第 35–51 行） | 本篇 §8.3–§8.4 |
| 给版本起名 | 服务器发一个递增的编号 | 对内容算 SHA-1，名字由内容决定 | 两个互不相干的 SVN 仓库各有一个 r1，内容不同（W3a-svn-small.log 第 163、170、172、174 行）；两个互不相干的 Git 仓库里同样的 README.md 都是 `1a1d68e`（W4a-names.log 第 53–58 行）；44 行程序不用 Git 算出同样的五个名字（H6-mini-git.log 第 75–81 行） | 第二篇 §5.3、§6.1；本篇 §10 |

## §12 三个常见误解

结论：这三条是前两篇里你的回答和实测不一致的地方。每条写成「你可能以为 / 其实 / 证据在哪」，证据只引用日志里能查到的行。

### §12.1 提交存进对象库了，git log 就一定列得出来

结论：对象在库里不等于 `git log` 列得出来；列出来要有一个引用能走到它。

1. 你可能以为：「提交存进对象库了，git log 就一定列得出来。」第一篇 §2.5.4 里你的回答是「可以看到」。
2. 其实：`git log` 从引用出发，顺着 parent 往回走。没有引用能走到的提交，在对象库里，但列不出来。这一篇补上它之后的事：被丢开的提交只要日志还记着就一直留着，日志过期、再过了宽限期才被清掉（本篇 §8.3、§8.4）。
3. 证据在哪：
   - 第一篇 §2.5.4：停在第 4 步时 `git log --oneline` 只一行，`git fsck` 报 `dangling commit`（S05za-stop-before-ref.log，第一篇引用的行号）。
   - 本篇 §8.4：`reset --hard HEAD~1` 之后 `git log --oneline --all` 没有 `db00dc5`，`git cat-file -t` 仍是 `commit`（H5c-reflog-protect.log 第 5–8 行、第 22–24 行）；日志过期再 gc 之后读不出来（第 72–76 行）。

### §12.2 每次 git add 都会多一个对象

结论：`git add` 只在对象库里没有这个名字时才写对象；已有时只做一件事，更新那个对象文件的修改时间。

1. 你可能以为：「每次 git add 都会多一个对象。」第二篇 §9.2.2 里你的回答是「会」。
2. 其实：先按内容算名字，库里已有同名对象就不写，只把已有文件的修改时间改成现在（第二篇 §9.2.2）。
3. 证据在哪：
   - 第二篇 §9.2.2：改回第三版再 `git add`，对象数 18 不变，strace 里没有临时文件和 `linkat`，只有一次 `utimensat`（W7a-add-twice.log 第 104–121 行，W7b-readd-strace.log 第 51–59 行）。
   - 本篇 §8.3：重新 add 同样内容，对象文件的修改时间从三周前变成现在（H5b-prune-age.log 第 29 行、第 43 行），并且正是这个时间决定它在 gc 里活下来（第 57–69 行）。

### §12.3 对象的名字和文件名、时间或者第几次 add 有关

结论：文件对象的名字只由内容决定。文件名和模式在目录对象里，时间和作者在提交对象里。

1. 你可能以为：「对象的名字和文件名、时间或者第几次 add 有关。」第二篇 §9.2.3 里，你指出「按内容算名字，只看内容」这一步和你原来想的不一样。
2. 其实：名字只取决于内容；同一份内容换文件名、换目录、改时间、加可执行权限，名字都不变（第二篇 §9.2.3）。
3. 证据在哪：
   - 第二篇 §9.2.3：同一份内容写成 4 个文件，index 里 4 行是同一个名字（W7c-blob-name.log 第 14–17 行、第 48–51 行）。
   - 本篇 §10：44 行的程序只拿内容、不调用 Git，算出的五个名字和 Git 的相同（H6-mini-git.log 第 75–81 行）；程序里目录对象的内容才有文件名和模式（程序第 19–24 行）。
   - 本篇 §7.7：变基后同样的文件内容、同样的说明，提交的名字变了，因为提交对象里有提交者时间和 parent（H4f-rebase.log 第 41–47 行）。

## §13 硬条件回扣

结论：九条硬条件在这一篇里至少各出现一次；C4·没有人人可写的服务器 这一篇没有新东西，它在第二篇 §5.3、§5.4 里已经讲完，这一篇所有实验都在一份本地仓库里跑。

| 这一篇里的结构或做法 | 回应哪条硬条件 | 怎么回应的 | 在哪一节 |
|---|---|---|---|
| index 记录里的大小和时间 | C8·文件上万操作频繁 | 判断文件改没改只 stat、不读内容：0.012 秒对 0.365 秒（W5a-status-2005.log 第 24–28、121–125 行）。代价是大小和时间没变的改动看不出来 | 本篇 §3；第二篇 §6.3 |
| TREE 里每个目录上次的名字 | C8·文件上万操作频繁 | 提交时没改的目录直接沿用记着的名字，不用重新算：小仓库的 index 里有 2 个节点（H1a-index-entry.log 第 7–11 行）；内核上 add 之后 1076 条里 4 条失效（第二篇 §9.4） | 本篇 §3；第二篇 §9.4 |
| index 里同一路径的三项 | C5·历史必然分叉 | 冲突时同时放共同祖先、我方、对方三个版本，编号 1、2、3（H4d-merge-conflict.log 第 32–34 行） | 本篇 §7.5、§7.6 |
| 松散对象先写临时文件再取最终名字 | C9·随时会被打断 | 第二篇 §6.4 里按 strace 整理的写入顺序：临时文件、`linkat` 成最终名字、删临时名；被打断时留下的是临时文件，这一点是从顺序推出的，没有逐步中断实测 | 第二篇 §6.4 |
| 打包文件里存差异 | C1·相邻版本大多相同 | `kernel/sched.c` 的 6 个版本只有 1 个整份存放，另外 5 个磁盘上 53 到 510 字节（H5d-pack-deltas-2005.log 第 24–31、36–38 行） | 本篇 §8.2 |
| 没人指向的对象按年龄清、日志保护 | C9·随时会被打断 | 默认 gc 不立刻删，按时间过两周才清；日志指着的提交一直留（H5b 第 57–69 行，H5c 第 35–51 行）。手册说宽限期是为防止 gc 和写仓库的进程同时运行时损坏（M-git-config.txt 第 3728–3730 行），这是对手册的解读，没有实验验证并发 | 本篇 §8.3、§8.4 |
| 分支文件和 `packed-refs` | C5·历史必然分叉 | 分支文件是指向历史一端的名字（第二篇 §10.4 里 41 字节）；gc 之后 `.git/refs` 下没有文件，分支各占 `packed-refs` 里一行（H5a 第 107–112 行）。`packed-refs` 这个做法在九条里没有直接对应的条件，手册只说它「more efficient」（M-gitrepository-layout.txt 第 114–115 行），多少个分支起差别没有测 | 本篇 §5、§8.1 |
| HEAD 最后才改 | C9·随时会被打断 | 切分支时：先读对象、写工作目录文件（trace 第 114 行），再 index.lock 改名成 index（第 128 行），最后 HEAD.lock 改名成 HEAD（第 145 行）（H3a-switch-trace.log 第 171–178 行） | 本篇 §6 |
| 切分支时只读路径上的目录对象 | C8·文件上万操作频繁 | 不在路径上的目录对象 0 个被打开（H3b 第 119 行、第 179 行） | 本篇 §6.1–§6.2 |
| 切分支的规则表宁可拒绝也不覆盖 | 九条里没有直接对应的条件，最接近 C9·随时会被打断 | 本地改动会被覆盖时，`git switch` 退出码 1，HEAD、index、工作目录都没变（H3c-switch-cases.log 第 122–127 行）；`read-tree` 手册表的 21 行里实测 21 行与手册一致，失败的行 index 和工作目录都没变（FACTS-how-switch-cases.md）。把这个归到 C9·随时会被打断 是我的解读 | 本篇 §6 |
| 合并先比名字 | C1·相邻版本大多相同、C8·文件上万操作频繁 | 两边相对共同祖先大多数文件没变，比名字就够；只有两边都改了的文件才看内容（H4b 第 54–57 行没有新文件对象，H4c 第 49–53 行多 1 个） | 本篇 §7.3、§7.4 |
| 合并提交里一次记下多个文件的结果 | C3·一次改动跨多个文件 | 一个目录对象同时记下 a.txt 取 topic、b.txt 取 main、story.txt 不变（H4b 第 58–61 行） | 本篇 §7.3 |
| 提交对象里的 parent | C2·版本要记来源 | 共同祖先靠 parent 行找到，合并提交有两行 parent（H4b 第 21–22 行、第 46–47 行） | 本篇 §7.1、§7.3 |
| 手写的对象交给 `git fsck --strict` | C7·拿到的数据不可信 | 名字是内容的哈希，所以 Git 能检查别人写的对象：`fsck --strict` 没有输出（H6-mini-git.log 第 27–28 行）。传输时的检查在第二篇 §6.2 | 本篇 §10；第二篇 §6.2 |
| 44 行程序自己算名字 | C6·版本名没人发号 | 程序不需要任何发号的人，名字和 Git 的相同（H6-mini-git.log 第 75–81 行） | 本篇 §10 |

## §14 回到最初的问题

结论：四个子问题都有了决定性的数字；还没答到的是怎么选差异的基、index 和打包文件的字节级格式，以及 commit-graph 为什么对两个列表命令没有帮助。

你最初的问题是：「这次我想探索git如何维护版本，分支，操作文件的，想了解git用什么技术，什么核心原理来解决这些问题的。比如，如何快速创建分支，如何快速切换分支，怎么支持切换分支的时候 文件也快速的切换。三大区域的功能是什么，如何支持git完成这些工作的。」

| 问的是什么 | 到这一篇答到哪 | 还剩什么 |
|---|---|---|
| 怎么维护版本 | 名字由内容算出、对象只新增（第二篇 §10.1，改一行再提交新增 6 个对象，W5b-commit-2005.log 第 57 行）；这一篇补上合并写 0 到 5 个对象（本篇 §7.8）、打包文件里 `kernel/sched.c` 的 6 个版本有 5 个只占 53 到 510 字节（H5d-pack-deltas-2005.log 第 36–38 行，本篇 §8.2）、没人指向的对象按年龄清（本篇 §8.3） | 怎么选差异的基；打包文件的字节级格式 |
| 如何快速创建分支 | 一个 41 字节的文件，0.001 秒，不新增对象（W5c-branch-switch-2005.log 第 25–33 行，第二篇 §10.4；本篇 §5）；gc 之后是 `packed-refs` 里的一行（H5a 第 107–111 行） | 分支多了以后 `packed-refs` 的差别没有测 |
| 如何快速切换分支、文件怎么跟着换 | 只打开路径上的目录对象、只写不同的文件：100 个文件的仓库里写 1 个文件，路径外的目录对象 0 个被打开（H3b-switch-objects.log 第 119 行、第 127 行）；顺序是对象、工作目录、index、HEAD（H3a-switch-trace.log 第 171–178 行，本篇 §6） | 目标提交被打开两次的原因没有验证；内部实现没有读源码 |
| 三大区域的功能和怎么配合 | 工作目录放能编辑的文件；index 放每个路径的大小、时间、名字和 TREE，冲突时放三项（本篇 §3、§7.5）；对象库放对象，gc 后进打包文件（本篇 §8）；引用最后才改（本篇 §6） | index 文件的字节级格式；同一秒的规则只在 9 个情形里观察过 |

第二篇 §12 留给这一篇的六个问题：

| 问题 | 这一篇的结果 | 在哪一节 | 还没答到的 |
|---|---|---|---|
| 1. index 文件的格式和同一秒的规则 | 文件头 `DIRC`、版本 2、条目数、一个 TREE 扩展，每个条目的字段和 `stat` 对得上（H1a-index-entry.log 第 6–28 行）；同一秒的规则：9 个情形里与「index 文件时间的整秒不晚于文件时间的整秒就重读」一致（FACTS-how-index.md） | 本篇 §3 | 字节级布局；整秒还是纳秒的比较没有读源码；`--really-refresh` 没发现原地改动的原因没查（H1c-index-mtime-restore.log 第 145–148 行） |
| 2. 切换分支的具体过程 | 先读两个提交和两边的路径目录，写 `src/util.c`，index 改名，HEAD 改名，对象数不变（H3a-switch-trace.log 第 155–178 行） | 本篇 §6 | `AUTO_MERGE.lock` 和 `packed-refs.lock` 为什么创建又删除，是从名字推的；目标提交为什么打开两次 |
| 3. 打包文件怎么挑选相似的对象、怎么把差异串成链 | 差异的基都是同一个文件的其他版本，基连成树，这里深度 2，整个打包文件最长 46（H5d 第 39、54、102 行） | 本篇 §8.2 | 基是怎么选出来的；字节级格式 |
| 4. 三方合并怎么用 index 里同一路径的三项 | 编号 1、2、3 是共同祖先、我方、对方；九种情形各自的结果和 index 里的项（H4e 第 49–60 行） | 本篇 §7.5、§7.6 | `git merge` 内部是不是用 `read-tree`；冲突时写的两个对象有什么用（H4d 第 88–89 行） |
| 5. 没有任何引用指向的对象会怎么样 | 默认 gc 收进带 `.mtimes` 的打包文件，按时间过两周才清；被日志指着的提交一直留（H5a、H5b、H5c） | 本篇 §8.1、§8.3、§8.4 | 真的等两周、30 天、90 天没有测；`ORIG_HEAD` 会不会让 gc 保留旧提交没有测 |
| 6. commit-graph 里存了什么 | 提交的 generation number、根目录对象、提交日期、父提交（M-gitformat-commit-graph.txt 第 12–25 行）；数提交 8.012 秒变 0.670 秒（H5e 第 29–33、66–68 行） | 本篇 §8.5 | 只列名字为什么仍要 2.596 秒；列提交时间为什么没有变快；没有查 |

留给后面的：

1. 谁设计了这些，什么时候、为什么那样设计（历史）。
2. 字节级的格式和源码：index、打包文件、commit-graph 里每个字节是什么，`git merge`、`git switch` 的实现。
3. 和别的系统的比较。

## 待核

### 前两篇待核的几条，这一篇有了结果

| 之前待核的说法 | 这一篇的结果 | 在哪一节 |
|---|---|---|
| 第一篇第 5 条：切分支的过程只看到结果，没看到过程 | 用 strace 看到了 13 步的顺序；在 100 个文件的仓库上看到只打开路径上的对象 | §6.1、§6.2 |
| 第一篇第 13 条、第二篇第 29 条：没人指向的对象以后会不会被清掉、什么时候清 | 按对象文件的时间，超过两周由 `git gc` 清掉；日志还记着的提交不清。两周是靠改文件时间模拟的 | §8.3、§8.4 |
| 第二篇第 7 条：「同一秒就重读」比的是整秒还是更细 | 九种情形支持按整秒比；没有读源码 | §3.3 |
| 第二篇第 14 条：commit-graph 里存了什么 | 手册原文：每个提交的根目录对象名、父提交、层级编号、提交时间。为什么只对数提交有明显帮助，仍然没有查 | §8.5 |
| 第二篇第 20 条：合并时 index 里的三项怎么用 | 九种单路径情形逐项实测；编号 1、2、3 的含义和手册一致 | §7.5、§7.6 |
| 第二篇第 28 条：为什么要更新已有对象文件的修改时间 | 清理时看的就是这个时间：重新 add 过的对象留下，没 add 过的同龄对象被清 | §8.3 |

### 这一篇里没有被实验直接验证的说法

1. 「按整秒比」只在一种文件系统（ext4）和一个 Git 版本（2.53.0）上、用九种情形测过；没有读源码；Git 自带的讲这件事的技术说明这台机器上没有装（§3.3）。
2. 「改动之前跑过一次 `git status` 才发现不了」这个前提，原因是推断的，日志没有记录当时 index 文件的修改时间（§3.4）。
3. 发现不了的改动，只试了七种办法；`git add -f`、`--renormalize` 没有试；`git update-index --really-refresh` 为什么也发现不了，没有查（§3.4）。
4. 同一个分支同时在 packed-refs 和单独文件里时，Git 取单独文件：只看到结果，没有读源码（§5.2）。
5. 切换结束前 `AUTO_MERGE.lock` 和 `packed-refs.lock` 各被创建又删除两次，用途没有查；目标提交被打开两次的原因没有查（§6.1、§6.2）。第五篇 §5.3.7 查到了前半句：切换的最后一步清理上次合并留下的状态，其中两处各删一次 `AUTO_MERGE` 这个引用，删引用也走引用事务，所以各建一次这两个锁文件；这次它本来不存在，两次都是空删。目标提交被打开两次的原因仍然没有查。
6. index 的锁文件为什么一开始就创建、文件对象为什么在工作目录文件创建之后才读：只看到顺序，没有查原因（§6.1）。第五篇 §5.3.3、§5.3.6 找到了代码位置：拿 index 的锁是 `merge_working_tree` 的第一条语句；普通文件走流式写，先建文件再把文件对象的内容流进去。前者为什么这样排，源码没有注释；后者是从源码和系统调用次序推出来的。
7. 手册规则表第 3 行的「初次检出」，只按「index 为空」这一种读法测了（§6.3）。
8. 七种情形和规则表的对应，是按条件对出来的；`git switch` 内部是不是用同一套规则，没有读源码（§6.4）。第五篇 §5.3.5、§5.8 读了源码并用调试器跟了：`git switch` 和 `git checkout` 汇到同一个函数，逐路径判断的函数是 `twoway_merge`，它的分支旁边用注释标着规则表的行号。
9. 切换、提交、合并在每一步分别被打断之后仓库是什么状态，没有逐步实测（§6.5）。第五篇 §3.7 测了一处：`git add` 拿着 index 的锁时被三种方式打断各留下什么。提交、切换、合并的中间各步仍然没有逐个打断。
10. `git merge-base` 怎么找共同祖先，没有读源码（§7.1）。第五篇 §6.2.2 找到了函数 `repo_get_merge_bases`，算法本身没有展开。
11. 「两边改不同文件的合并不读文件内容」是从「没有新的文件对象」推出来的（§7.3）。
12. 冲突那一刻写出的两个对象是什么、有什么用，`.git/AUTO_MERGE` 里写了什么，都没有读（§7.5）。第五篇 §6.6 看到了：写出的是带冲突标记的文件对象和包含它的根目录对象，`AUTO_MERGE` 里写的是这个根目录对象的名字。
13. `git merge --abort` 之后工作目录里文件的内容没有打印，只有 `git status` 无输出这一条依据；`--ours` 没有做（§7.5）。
14. `git merge` 内部是不是用手册里 `git read-tree` 的那套编号，只看到结果一致（§7.6）。第五篇 §6.2.4、§6.6 查了：不是同一段代码，`git merge` 默认走 merge-ort.c，自己同时遍历三棵树；index 里的 1、2、3 号是有冲突时它最后写进去的，写进去的那一步没有用调试器跟。
15. `ORIG_HEAD` 会不会让 `git gc` 保留变基之前的旧提交，没有测（§7.7）。
16. 打包文件怎么选差异的基准、这个打包文件是用什么参数打的，没有查（§8.2）。
17. 整存的版本和差异链最深（46 层）的对象，读取耗时都没有量；量的两个只有 1 层和 2 层（§8.2）。
18. 两周、30 天、90 天这三个期限都没有靠等时间来验证；`.mtimes` 文件里的数值没有解析（§8.3、§8.4）。
19. `git gc` 默认还会写 commit-graph 和 `objects/info/packs`，只看到文件出现（§8.1）。
20. 有 commit-graph 时只列哈希为什么仍要 2.6 秒、列提交时间为什么没有变快，没有查（§8.5）。
21. `git merge` 和 `git gc` 没有在内核那棵树上量耗时（§9）。
22. 手写的小程序里目录项按文件名排序；目录名和同前缀的文件名并存时 Git 的排序规则没有测。模式 `40000` 和 Git 打印的 `040000` 是同一个意思，是从输出对出来的（§10）。
23. 「宁可拒绝也不覆盖」和 packed-refs 这两样，九条硬条件里没有直接对应的一条，归类是解读（§13）。
24. 撤销之前和只撤 index 之后，切换被拒各对应规则表的哪一行，是按条件对出来的；`git switch` 两次打印的是同一句报错，没有读源码确认（§6.4.2）。第五篇 §5.5.1 用调试器跟了：没 add 时是 `verify_uptodate_1` 拒绝（规则表第 21 行），add 之后是 `reject_merge` 拒绝（第 16/17 行），两种错误类型在 unpack-trees.c:143–144 共用同一句报错。
25. 撤销单个文件的改动只试了 `git restore` 的三种用法和 `git checkout HEAD -- <文件>`；`git reset`、`git reset --hard`、`git rm --cached` 没有试（§6.4.2）。
26. add 过又撤销的那个对象能留多久，这次没有单独量，依据是 §8.3 对别的对象的实测；`git commit`、`git stash` 之后再撤销的情况这次没有跑（§6.4.3）。
27. 没 add 的改动被 `git restore` 盖掉之后，能不能靠 Git 之外的办法找回（编辑器的撤销记录、文件系统的快照），没有测（§6.4.3）。
28. 「对象文件是压缩过的，所以按原文搜不到」是按对象的存法说的，这次没有把对象文件解压出来对照（§6.4.4）。

## 修订记录

| 时间 | 修订摘要 | 触发原因 |
|---|---|---|
| 2026-11-22 | 初稿：三样结构（对象库、index、引用）；六站（add、commit、建分支、切分支、合并、打包清理）；每条命令读哪里写哪里的汇总表；44 行的手写小程序；朴素做法对照；三个常见误解；硬条件回扣。七张图、57 张终端图 | 按对齐结果写成：跟着一次操作从头走到尾，讲到文件、字段和判断规则，切分支和合并的各种情形都做 |
| 2026-11-22 08:46 | 新增 §6.4.1（同时改了两边相同和两边不同的两个文件：切换被整个拒绝，什么都不动；对照只改一个文件的情形；被拒之后 stash 和 switch -m 两种办法；实验 H3e，五张终端图）；§2.2 脚本表加一行 | 你对提问的回答「暂存区有两个文件的修改。」（实测是整个切换被拒；另外题目里的改动没有 add，在工作目录里，不在暂存区） |
| 2026-11-22 08:54 | 新增 §6.4.2（切换被拒之后撤销 `src/main.c` 的改动：add 过的改动在 index 和工作目录两处，两处都撤才切得过去；六种撤法的结果；`git restore <文件>` 从 index 取内容，所以分两步撤要先撤 index；实验 H3f、H3g，六张终端图）；§2.2 脚本表加一行；待核加两条 | 你对提问的回答「撤销 main.c 的修改」（方向对；补上的是要撤两处，以及三条命令各自从哪里取、往哪里写） |
| 2026-11-22 11:33 | 新增 §6.4.3（撤销之后改过的内容还在不在：add 过的还在对象库里，能用 `git cat-file -p` 或 `git fsck` 找回；没 add 过的只在工作目录那一个文件里，撤销之后找不回；每一步内容在哪里的对照表；实验 H3h，五张终端图）；§2.2 脚本表加一行；待核加两条 | 你对提问的回答「1.找不回。2.找的回」（实测两项都相反；用上的是三个时刻那张表里「对象库里有没有第二版的 blob」那一行） |
| 2026-11-22 11:46 | 新增 §6.4.4（第二版 add 了、第三版没 add，两处都撤：第二版的对象还在，第三版从来没进过对象库；status 两列 `MM` 各指什么；实验 H3i，两张终端图）；§2.2 脚本表加一行；待核加一条 | 你对提问的回答「第二版找得回，第三版找不回」（和实测一致） |
| 2026-11-22 22:32 | 待核第 5、6、8、9、10、12、14 条各补一句第五篇的结果 | 第五篇读源码、用调试器跟了这几处 |
| 2026-11-22 22:58 | 待核第 24 条补一句第五篇 §5.5.1 的结果 | 第五篇补跑了两个文件都改、三个时刻各切一次的实验 |
