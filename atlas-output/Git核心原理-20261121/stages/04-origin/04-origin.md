# Git 核心原理 · 第四篇：Git 是怎么来的

> 这次我想探索git如何维护版本，分支，操作文件的，想了解git用什么技术，什么核心原理来解决这些问题的。比如，如何快速创建分支，如何快速切换分支，怎么支持切换分支的时候 文件也快速的切换。三大区域的功能是什么，如何支持git完成这些工作的。

前三篇看的是今天的 Git：它是什么，为什么是这样，内部怎么做。这一篇回到 2005 年，看这些做法是谁、在哪一天、因为什么定下来的，中间试过又放弃了什么。范围是你定的：更早的工具一小段带过，重点是内核用 BitKeeper 的那几年到 Git 最初几个月，之后到今天只列一张时间表。

这一篇和前三篇有一处不同：大部分内容不是实验，是读当年的邮件、提交记录和当事人的访谈。所以每句引文都带出处，逐字核对过；查不到的写明没查到。能实验的地方照旧实验：Git 的第一个提交（2005-04-07）被检出来编译、运行了一遍。

## 硬条件速查（C1~C9）

九条硬条件是第二篇 §7 定下的，编号不变。这里每条三行：内容、为什么不能再拆、这一篇里当年的人是怎么碰到它的。

#### C1·相邻版本大多相同

一次提交只改整棵树里很少的几个文件。
不能再拆：一次改动解决一件事，这是人写代码的方式。
这一篇里：Linus 在 2005-04-08 的邮件里说，Git 是为「改动不多」的情形优化的，各种操作的开销跟改动的大小走，不跟仓库的大小走（§7.6）。两个月后的打包文件也是靠这一条省空间（§11）。

#### C2·版本要记来源

每个版本必须记着它是从哪个或哪几个版本改来的。
不能再拆：没有这条信息，就没有「前一个版本」和「共同祖先」。
这一篇里：第一版的说明文档里，提交对象的定义就是「结果是哪棵树、父提交是哪几个、一段说明」（§7.1）。2005-04-26 Linus 说合并里要紧的是把父提交记下来（§10.8）。

#### C3·一次改动跨多个文件

一次改动常常同时落在几个文件上，必须作为一个整体进入历史。
不能再拆：只进一半的状态不能用。
这一篇里：Linus 说 BitKeeper 给内核带来的变化之一是按整份改动来跟踪（§4.2）。Git 的提交从第一版起指向的就是整棵树。

#### C4·没有人人可写的服务器

不存在一台所有参与者都能写、都得经过的机器。
不能再拆：谁有写权限是组织问题，上千人不可能都排队等一台机器或一个人。
这一篇里：内核从 2002 年起就按「每人一份完整仓库、互相拉取」的方式工作。2005-04-07 Linus 写明他不要集中式的做法（§5.2）。

#### C5·历史必然分叉

两个人各自在同一个版本上提交，历史就分成两条，之后还要合并。
不能再拆：只要允许离线提交，分叉就一定发生。
这一篇里：内核仓库建好的第二天（2005-04-17）就有了第一次合并，到 v2.6.12 一共 132 次，出自 8 个人（§10.3）。合并的做法在 2005 年改了好几轮（§10）。

#### C6·版本名没人发号

没有中心就没有全局计数器，名字只能由各人手里的内容算出来。
不能再拆：两个互不联系的人协商不出不撞的编号。
这一篇里：用内容的 SHA-1 做名字这个做法，Linus 自己说是从 Monotone 那里看到的（§6）。不记录文件改名的决定也建立在这一条上（§9）。

#### C7·拿到的数据不可信

磁盘、网络、别人的机器都可能把数据弄坏或改掉，拿到手要能自己验。
不能再拆：这些环节都不在自己控制之内。
这一篇里：第一版的说明文档用一整节讲这件事：哈希保证内容没被动过，信不信得过这个版本要靠另外的签名（§6.6）。

#### C8·文件上万操作频繁

仓库有上万个文件，每天几十次提交，每次操作只能花零点几秒。
不能再拆：文件数和提交数是项目本身的规模。
这一篇里：Linus 2005-04-07 给的数是 250 封补丁邮件，每封半分钟就要两小时，要做到每封 3 秒（§5.2）。index 最初的用途之一就是省掉重读文件（§8）。

#### C9·随时会被打断

任何一步都可能被打断，打断之后仓库还得能用。
不能再拆：打断的时刻不由程序决定。
这一篇里：这次查到的 2005 年原话里，没有一句直接讲「被打断」。相近的一句是 Linus 转述的「历史只增加、不修改」，但那句讲的是仓库之间复制，不是被打断（§4.2）。这一条在这一篇里没有新的出处。

## §0 从第三篇走到这一篇：三件事记住

结论：Git 的来历可以分成三段。动手之前，三样东西已经在 Linus 手上；2005 年 4 月的两周里定下了对象库和 index 两样结构；之后几个月的改动都是在这两样上面补的，对象名字的算法没有再动。

### §0.1 动手之前已经有的三样

因为 C4·没有人人可写的服务器，内核从 2002 年起用 BitKeeper，三年里已经习惯了每人一份完整仓库、互相拉取和合并；因为 C8·文件上万操作频繁，Linus 给出的要求是每封补丁 3 秒。要解决的问题是：2005 年 4 月 BitKeeper 不能再用，他看过的现成工具里没有一个同时满足这两条。所以他自己写，并且用的是手上已有的三样：BitKeeper 的工作方式，补丁序列加一份「上一次状态的缓存」，Monotone 的「每样东西是一个用 SHA-1 命名的对象」。这三样是他 2006 年自己列的（§6.1）。

### §0.2 两周内定下的两样结构

因为 C6·版本名没人发号、C7·拿到的数据不可信、C8·文件上万操作频繁，要解决的是：名字不用人发，拿到的内容能自己验，一万七千个文件的树上每次操作不到一秒。所以第一个提交（2005-04-07）里就有两样结构：对象库，和一个叫 cache 的文件（文件名从第一天起就是 index）。

这个提交我们编译出来跑过（§7.2 到 §7.4）。它写出的对象，解压之后和今天的格式一样；index 里每个文件一条记录，字段和今天基本一样。不一样的有三处：对象的名字当时是压缩之后内容的哈希，2005-04-20 改成压缩之前的；目录对象不分层；没有分支，没有 HEAD。

### §0.3 之后补上的东西

因为 C5·历史必然分叉，内核仓库建好第二天就要合并；因为 C1·相邻版本大多相同 而每个对象各占一个文件，两个月后 kernel.org 的镜像同步被大量小文件拖慢；再加上一个人维护不过来。要解决的是合并、存储、维护三件事。所以 2005 年接下来补了：index 里合并用的 1、2、3 号和后来的合并策略（§10），事后从内容里找改名（§9），打包文件（§11），分支和切换的命令（§16），以及把维护交给 Junio Hamano（§12）。

这些改动有一个共同点：2005-04-20 之后，对象名字的算法没有再改。打包文件换的是字节怎么存，合并策略换的是合并结果怎么算，引用换的是名字怎么指到提交。这一句是我对这段历史的归纳，依据是今天的 Git 克隆 2005 年的历史时照样逐个核对得出这些名字（§2.4）；改用 SHA-256 的计划见 §13，到今天仍标为试验性质。

### §0.4 三件事对照

| 哪一段 | 是什么 | 为什么是这样 |
|---|---|---|
| 动手之前（2002 到 2005-04） | BitKeeper 的工作方式；补丁序列加缓存；Monotone 的 SHA-1 命名 | 内核已经离不开分布式的做法（C4·没有人人可写的服务器），现成的工具又不够快（C8·文件上万操作频繁），所以把已有的三样合起来自己写 |
| 最初两周（2005-04-07 到 04-20） | 对象库和 index 两样结构 | 名字由内容算出（C6·版本名没人发号）、内容能自己验（C7·拿到的数据不可信）、不重读全部文件（C8·文件上万操作频繁） |
| 之后几个月（2005-04 到 2005-12） | 合并的做法、事后找改名、打包文件、分支命令、换维护者 | 历史一建好就要合并（C5·历史必然分叉）；每个对象一个文件存不下去（C1·相邻版本大多相同） |

三段之间的关系：第一段给了第二段材料；第二段定下的两样结构，第三段没有换，只在上面加。所以前三篇里看到的今天的 Git，对象库和 index 的样子在 2005 年 4 月的那两周里已经基本定了，分支、打包文件、合并策略是之后加的。

## §1 一张概览图

结论：从 BitMover 宣布到第一个提交隔了两天，到内核源码放进 Git 隔了十一天，到第一次合并隔了十二天；打包文件、分支命令、换维护者都在这之后的三个半月里。

![Git 是怎么来的：三段](pics/04-overview.svg)

从图上能读出五件事：

1. 最上面一段是动手之前就有的三样。BitKeeper 从 2002 年 2 月用到 2005 年 4 月；Monotone 2003 年 4 月首次发布，比 Git 早两年。
2. 中间一段是 2005 年 4 月。04-05 BitMover 宣布，04-06 Linus 说内核在找替代工具，04-07 就有了第一个提交。04-11 目录改名 `.git`，04-16 内核源码放进去，04-17 第一次合并，04-20 改了名字的算法。
3. 第一个提交下面的两个小框就是那两样结构：紫色的对象库，橙色的 cache（文件名 index）。前三篇用的颜色在这里含义不变。
4. 最下面一段是之后补的。橙色的两项都落在 index 上：04-16 合并用的 1、2、3 号，09-07 命令名里的 cache 改成 index。紫色的两项落在对象库上：05-19 事后找改名，06-26 打包文件。绿色的一项是 07-11 的 `git branch` 脚本。
5. 07-27 换维护者，12-21 发布 1.0.0。再往后的事在 §13 的时间表里。

七处转折和两节来历在后文的位置：

| 内容 | 讲什么 | 在哪一节 |
|---|---|---|
| 序 | Git 之前的工具 | §3 |
| 转折一 | 内核用 BitKeeper 的三年，免费版的结束 | §4 |
| 转折二 | Linus 决定自己写 | §5 |
| 来历一 | 「用内容的哈希做名字」从哪来 | §6 |
| 转折三 | 最初几天定下对象库和 index；把第一个提交编译出来跑 | §7 |
| 来历二 | index 是怎么来的 | §8 |
| 转折四 | 不记录文件改名 | §9 |
| 转折五 | 合并从脚本变成内置做法 | §10 |
| 转折六 | 打包文件 | §11 |
| 转折七 | Junio Hamano 接手 | §12 |
| 之后 | 到今天的时间表 | §13 |

## §2 资料和做法

结论：这一篇的事实有三个来源：当年的邮件和文档，Git 自己仓库里的提交记录，以及把第一个提交编译出来运行的日志。引文一共 264 条，每条都用脚本和保存下来的原文逐字比对过。我动笔之前凭记忆列了十三条，查完之后有九条要改（§2.5）。

### §2.1 资料从哪来

1. 邮件。2005 年 4 月上旬的讨论在内核邮件列表（LKML）上，4 月 13 日之后转到 Git 自己的邮件列表。用了三个存档：`lkml.iu.edu` 的 hypermail 存档，`marc.info`，`public-inbox.org`。`lore.kernel.org` 拒绝程序抓取，没有用上。
2. 文档。Git 第一个提交里的 README；Git 仓库里的技术文档和各版本的发布说明；Monotone 2004 年 12 月的手册（网页存档）；Venti 的论文；Merkle 的论文；BitKeeper 现在的手册。
3. 当事人后来的讲述。Linus 2006-05-05 在 Git 邮件列表上的一封回顾；2007 年 5 月他在 Google 的演讲（用的是别人整理的文字稿，不是他本人写的）；2015 年 Linux 基金会的访谈；2025 年 GitHub 的访谈。
4. 当时的新闻。LWN、NewsForge、The Register。这些报道里当事人的话是记者转述的，文中用到时都注明是转述，只当作「某人这样说过」的依据。
5. 提交记录。2026-11-22 把 Git 自己的仓库完整克隆到实验虚拟机里（83079 个提交），用 `git log` 查 2005 年的提交；内核仓库用的是第二篇里那一份。

保存下来的页面一共 354 个，正文里引用到的 227 个，后者复制了一份放在 `src/pages/` 里，文件名就是引文后面写的「存档」名。

### §2.2 引文是怎么核对的

查资料分成五路，各由一个子任务去做，每一路把打开过的页面存成文本。之后写作时，每条引文后面都写明存档文件名和行号。全文写完后，我用 `src/04-check-quotes.py` 把每条引文和它指的存档文件逐字比对：把连续的空白合成一个空格，把邮件里引用别人时行首的 `>` 和源码注释行首的 `*` 去掉，其余字符必须完全一样；引文里用 `[...]` 省略的地方，前后两段都必须在原文里按顺序出现。

结果：264 条引文全部在存档里找到。脚本的输出在 `src/logs/Q1-check-quotes.log`。

脚本只能证明「这句话在这个保存下来的页面里」。它证明不了三件事：存档网站上的邮件和当年发出的邮件一字不差；页面上的日期没有被存档程序改过时区；中文意思译得准。前两件我没有办法核对，第三件是我逐条读过的。

### §2.3 日期怎么读

1. `lkml.iu.edu` 把每封邮件标成 EST。`marc.info` 显示的时间比发信人当地时间晚几个小时，看起来是 UTC，所以美国西海岸晚上发的信在那里会显示成第二天。`public-inbox.org` 的原始邮件带完整的邮件头，日期带时区。
2. 文中的邮件日期用存档页面上显示的那个。同一封信在两个存档上差一天的，写明用的是哪个。
3. 提交的日期用提交记录里的作者日期，带时区。例如第一个提交是 `2005-04-07T15:13:13-07:00`。
4. 一处要先说清：2005-04-20 Linus 把哈希改成对压缩之前的内容算，并且把 Git 和内核两个仓库都转换了一遍（§7.5）。所以今天在这两个仓库里看到的 4 月 20 日之前的提交，名字都是转换之后的，不是当天的原名。有一处能印证：2005-04-17 宣布内核第一次合并的那封邮件里，贴出来的提交名是 `5fa17ec1c5`，今天仓库里同一个提交（说明和时间都相同）叫 `a4e884a311`（§10.3）。其余提交当天的原名这次没有查。

### §2.4 仓库历史和实跑

1. 克隆：`git clone https://github.com/git/git.git`，25 秒，83079 个提交（`O0b-clone-full.log`）。克隆时今天的 Git 会把收到的每个对象重新算一遍名字，对不上就失败。克隆成功，说明 2005 年以来这些对象的名字按今天的算法都对得上。
2. 查历史：用 `git log --reverse -S<字符串>`、`--diff-filter=A -- <路径>` 找某样东西第一次出现的提交。找到的是「这个字符串或文件第一次出现」，和「这个想法第一次出现」不一定是同一天，文中遇到时会说明。
3. 实跑：把第一个提交 `e83c5163` 的文件导出来，编译，在空目录里把七个程序都跑一遍，跑两遍，再和今天的 Git 2.53.0 对同样的内容比（§7.2 到 §7.4）。

| 脚本 | 日志 | 做了什么 | 用在哪一节 |
|---|---|---|---|
| 04-origin-clone-full.sh | O0b-clone-full.log | 克隆 Git 自己的仓库 | §2.4 |
| 04-origin-history-root.sh | O1a-root.log；O1-first-README.txt | 第一个提交的内容、文件、行数、README 全文 | §7.1 |
| 04-origin-history-first60.sh | O1b-first60.log | 最早的 60 个提交 | §7.5 |
| 04-origin-history-stats.sh | O1c-stats.log | 2005 年每月的提交数、作者数、提交者 | §12.1 |
| 04-origin-history-events1.sh、-events1b.sh | O1d1-events-1.log、O1d2-events-1b.log | 目录改名、changeset 改叫 commit、哈希算法改动；合并相关的提交 | §7.5、§10 |
| 04-origin-history-events2a.sh、-events2b.sh | O1d3-events-6.log、O1d4-events-7to9.log | 差异对象和打包文件；cache 改名 index；改名检测；最早的几个脚本命令 | §8.5、§9.4、§11、§16 |
| 04-origin-history-events3.sh、-events4.sh | O1d5-events-10to12.log、O1d6-events-13to15.log | HEAD、refs/heads、日志、packed-refs；标签；之后的几个里程碑 | §12、§13、§16 |
| 04-origin-history-kernel.sh | O1e-kernel.log | 内核仓库的第一个提交 | §7.5 |
| 04-origin-history-followup.sh、-followup-b.sh | O1f-followup.log、O1g-followup-b.log | 内核最早的 8 次合并；2005 年的分支脚本和切换脚本全文；第一版的 `cache.h` | §7.3、§10.3、§16 |
| 04-origin-first-commit-build.sh | O2-first-commit-build.log | 编译第一个提交 | §7.2 |
| 04-origin-first-commit-run.sh | O3-first-commit-run.log、O3b-first-commit-run-2.log | 运行第一个提交的七个程序，两遍 | §7.3、§7.4 |
| 04-origin-first-commit-compare.sh | O4-compare-runs.log | 两遍运行的差别 | §7.3 |
| 04-check-quotes.py | Q1-check-quotes.log | 引文逐字核对 | §2.2 |
| 04-render-shots.py | 无 | 把日志的一段画成终端图 | §7 |

一处更正：`O1e-kernel.log` 里「内核最早的三次合并」是沿着今天的主线往回按第一父提交找的，那样找出来的顺序不是合并发生的顺序。`O1f-followup.log` 改成按提交时间排，文中用的是后者。

### §2.5 动笔之前我记的十三条，和查到的对照

动笔之前我把自己记得的事列成十三条，写在进度记录里，一条都没有查过。下面是对照。十三条里完全对的四条，其余九条要改或要补。

| 编号 | 我记的 | 查到的 | 在哪一节 |
|---|---|---|---|
| M1 | 内核 2002 年 2 月开始用 BitKeeper；2005 年 4 月免费许可被收回，起因是 Andrew Tridgell 反向分析了协议 | 要改两处。2002 年 2 月 Linus 写的是自己试用一两个月，没有宣布内核改用。2005 年 4 月 5 日 BitMover 的新闻稿说的是用只读的开源客户端取代免费版，免费版到 2005-07-01 才终止；Linus 4 月 6 日写的是他决定不再用 | §4 |
| M2 | 2005-04-06 Linus 发「Kernel SCM saga..」说要换工具；之后说 Monotone 想法对但太慢；每个补丁只能花 3 秒 | 要补一处。04-06 那封信推荐了 Monotone，说它是最可行的替代，没有提 Git，也没有说要自己写。说它太慢是 04-07 夜里。3 秒的原话对 | §5 |
| M3 | 第一个提交 e83c5163，2005-04-07；约一千行 C；七个程序；目录叫 .dircache；对象有 blob、tree、changeset；最初哈希算的是压缩后的内容 | 要改一处。对象类型在代码里从第一天起就写成 commit，叫 changeset 的只是 README。其余都对：C 代码 1036 行 | §7 |
| M4 | 内核 2.6.12-rc2 在 2005-04-16 放进 Git；.dircache 在 4 月中旬改名 .git | 对。改名是 2005-04-11，提交 4bb04f2190 | §7.5 |
| M5 | 不记录改名是 Linus 2005 年 4 月中旬定的，主张跟踪内容，改名事后推出来 | 对。争论在 2005-04-14；另外第一版 README 里已经写了不记 | §9 |
| M6 | 合并先是 read-tree -m 加脚本，秋天 Junio 做了可换策略的 git-merge；recursive 是 Fredrik Kuivinen 用 Python 写的，2006 年改成 C | 要改两处。recursive 最初要解决的是两条分支有不止一个共同祖先的情形，不是改名，改名是 2005-10-02 才补的。改写成 C 的是 Alex Riesen 起头、Johannes Schindelin 接着做，不是原作者 | §10 |
| M7 | 打包文件是 Linus 2005 年 6 月底加的；之前 Nicolas Pitre 做过差异对象 | 要补起因。起因是 kernel.org 的镜像同步被大量小文件拖慢，不是省磁盘；4 月有人提过把对象合并存放，Linus 当时反对。日期是 06-25 提出、06-26 给出实现 | §11 |
| M8 | Junio Hamano 2005-07-26 接手；1.0 在 2005-12-21 | 要改一处。交接的两封邮件在存档上是 2005-07-27。1.0.0 的日期对 | §12 |
| M9 | 用内容的哈希做名字，Monotone 已经这么做，Linus 承认受它影响；更早有 Venti 和 Merkle 的哈希树；BitKeeper 不是这么做的 | 要改两处。Monotone 那句对，出处是 Linus 2006-05-05 的邮件。Venti 和 Merkle 确实更早，但这次没有查到任何一位当事人把 Git 和它们连起来的话。BitKeeper 有一种 MD5 形式的键，Linus 说它用 MD5，所以「不是这么做的」说得太满 | §6 |
| M10 | index 最初叫 cache，文件是 .dircache/index；用途是省掉重读和给 write-tree 提供清单；「staging area」是 2008 年前后才有的叫法 | 要改两处。「staging area」在 2005 年 4 月 Linus、Junio、Petr Baudis 的邮件里就有，2008 年加的是 `--staged` 和 `git stage`。另外按 Linus 2006 年的说法，cache 在他的计划里比对象库还早 | §8 |
| M11 | Petr Baudis 2005 年 4 月做了套在 Git 外面的 git-pasky，后来叫 Cogito | 对。git-pasky-0.1 是 2005-04-10 | §7.6 |
| M12 | Mercurial 也在 2005 年 4 月公布，起因相同 | 日期对：Matt Mackall 的「Mercurial v0.1」发在 2005-04-20（存档显示的日期）。要改的是「起因相同」：他自己没有写起因，这半句没有出处 | §5.7 |
| M13 | 之后的时间点：GitHub 2008；2017 年 SHA-1 碰撞；commit-graph 2018；switch 和 restore 2019；cruft pack 2022 | 对。逐条的日期和出处在 §13 | §13 |

另有一处是查资料的过程中才发现的，不在十三条里：2025 年的访谈里 Linus 说交接是在 8 月，和 2005 年两封邮件的日期对不上，文中以邮件为准（§12.5）。

## §3 序：Git 之前的工具

结论：第二篇已经在 2005 年的内核树上实际运行过 RCS、CVS 和 SVN，这一篇不重复实验，只指出它们在第二篇的哪一节、量了什么。这次研究里没有找到 SCCS、RCS、CVS、SVN 的历史资料，所以这里不写它们的来历。补充的只有两处 Linus 自己说到 CVS 和 subversion 的原话，一处在 2002 年，一处在 2025 年。

三样工具在第二篇的位置：

1. RCS：§4.1 用小仓库看 `,v` 文件里存什么，最新版本存全文，旧版本存编辑脚本，每个文件的版本号各数各的。§4.2 在有 2000 个版本的文件上量取旧版本的耗时，取 5 个版本都是 0.002–0.003 s，没有因为版本旧而变慢；`,v` 文件 395,102 字节，2000 份完整拷贝 282,096,388 字节。
2. CVS：§4.3 把 2005 年的内核树（17291 个文件）导入 CVS。建一个分支要重写 17291 个历史文件，耗时 5.784 s；比较只差一个文件的两个版本，要打开全部 17291 个历史文件，耗时 0.231 s。
3. SVN：§5.1 看到整个仓库只有一个版本号，在过期的基础上提交会被拒绝。§5.3 把服务器停掉以后，`svn log`、`svn commit`、`svn update` 和建分支都失败，只有 `svn status` 和 `svn diff` 还能用；两个互不相干的仓库各有一个内容不同的版本 1。§5.2 量到服务器上建一个分支 0.008 s。

下面这段是 Linus 在 2002 年对 CVS 和 subversion 的评价。它是对一份请愿的回复，请愿反对内核维护者公开认可 BitKeeper。BitKeeper（下面简称 BK）是 BitMover 公司的商业版本管理工具，§4 讲内核怎么用它。

> I use CVS at work, and I could never use it for Linux. I took a look at subversion, and it doesn't even come close to what I wanted.

意思是：我在工作中用 CVS，但我绝不可能用它来管 Linux。我看过 subversion，它连我想要的东西的边都没碰到。
来源：Linus Torvalds，2002-03-07（页面日期 Thu Mar 07 2002 - 14:18:15 EST），LKML，Re: Petition Against Official Endorsement of BitKeeper by Linux Maintainers，https://lkml.iu.edu/hypermail/linux/kernel/0203.0/1646.html；存档 `A-07-lkml-0203-petition.txt` 第 74–78 行。

下面这段是 2025 年 Linus 回答 GitHub 的访谈，提到他为什么不用 CVS 和 SVN。

> SVN came around, but it’s just CVS in another guise, right?—for many, many decades. [...] I can’t use CVS because I hate it with a passion, so I’ll do my own thing.

意思是：SVN 后来也出现了，但它不过是换了个样子的 CVS，不是吗？——这样持续了很多很多年。[...] 我没法用 CVS，因为我恨它恨得要命，所以我自己来做。
来源：Linus Torvalds，访谈（采访人 Taylor Blau），GitHub Blog，页面标注发布 April 7, 2025、更新 June 12, 2025，https://github.blog/open-source/git/git-turns-20-a-qa-with-linus-torvalds/；存档 `B-42-github-git-turns-20.txt` 第 161 行。

两处话都只给了评价，没有说具体哪里不行；2002 年那句只说 subversion 没有达到他想要的东西，没有展开。具体哪里不行，由第二篇的实验回答。2005-04-06 他写「别跟我说 subversion」的那封邮件，也没有写理由（见 §4.5）。

## §4 转折一：内核用 BitKeeper 的三年，和免费版的结束

结论：内核从 2002 年 2 月起用 BK，到 2005 年 4 月不再用，前后三年。BK 给内核开发的是每人一份完整的库、互相拉取、历史只增不改，其中几样和第二篇的硬条件对得上。2005 年 2 月到 4 月，Tridgell 写了能和 BK 服务器对话的工具，几方谈了没有结果，BitMover 把免费版替换掉，Linus 停用 BK。三方对经过的说法大体一致，只在「这算不算违反授权」上不一致。

这一节只写当事人自己说过的话和当时的新闻报道，新闻里的引语一律标出是转述。BK 免费版的完整授权文本这次没有找到（§4.3 细说）。

### §4.1 2002 年 2 月：Linus 开始试用

结论：内核用 BK 是从 Linus 一个人的试用开始的。2002-02-01 他说打算试一两个月，2002-02-05 他说头一个星期反而变慢了。两封邮件都没有宣布整个内核改用 BK。

2002-02-01 的这封邮件是 Linus 在一个讨论串里的回复。

> Anyway, I'm actually personally willing to make small trials, and right now I'm trying to see if it makes any difference if I try to use BK for a month or two.

意思是：不管怎样，我个人愿意做小的尝试，现在我正在看，如果我用 BK 一两个月，会不会有什么不同。
来源：Linus Torvalds，2002-02-01（页面日期 Fri Feb 01 2002 - 00:31:21 EST），LKML，https://lkml.iu.edu/hypermail/linux/kernel/0202.0/0006.html；存档 `A-36-linus-2002-02-01-patch-penguin.txt` 第 76–80 行。

同一封邮件后面他又写：到目前为止试用 BK 只意味着他没有花任何时间合并补丁和读邮件，而是把大部分时间花在写辅助脚本、写信给 Larry（BitMover 的创始人 Larry McVoy），好让 BK 能按他的方式用起来；他不指望短期内看到生产率提高（同一存档第 86–94 行）。

四天后，2002-02-05 的邮件说明他花了什么、结果如何。

> Quite frankly, so far it has definitely made me slower - it took me basically a week to get about 50 patches applied, but most of that time by far was writing scripts and just getting used to the thing.

意思是：老实说，到目前为止它确实让我变慢了：我基本上花了一个星期才应用了大约 50 个补丁，但其中绝大部分时间是在写脚本和熟悉这个东西。
来源：Linus Torvalds，2002-02-05（页面日期 Tue Feb 05 2002 - 22:37:41 EST），LKML，linux-2.5.4-pre1 - bitkeeper testing，https://lkml.iu.edu/hypermail/linux/kernel/0202.0/0989.html；存档 `A-05-linus-2.5.4-pre1-bk-testing.txt` 第 37–41 行。

这封邮件开头写明，他花了大约一个星期改工作习惯、写脚本，把 2.4.x 和 2.5.x 的补丁归档导入 BK，并试着把补丁直接收进 BK（第 29–35 行）。他对长期的打算是：

> The long-range plan, and the real payoff, comes if main developers start using bk too, which should make syncing a lot easier.

意思是：长期的打算和真正的回报，在于主要的开发者也开始用 bk，这样同步会容易得多。
来源：同一封邮件；存档 `A-05-linus-2.5.4-pre1-bk-testing.txt` 第 61–63 行。

LWN（一家报道 Linux 的新闻网站）2005-04-06 的文章对这一段的叙述是：2.4 在发布后花了将近一年才稳定，2.5 开局不顺，补丁被丢掉，开发者抱怨，Linus 在确信这个工具已经能做到他需要的事之后决定试用（存档 `A-04-lwn-130746.txt` 第 52–58 行）。这是 LWN 三年后的叙述，不是 2002 年当时的记录。

### §4.2 BitKeeper 给了内核开发什么

结论：Linus 在不同时间说到的好处有这几项：别人能自己生成变更列表；开发者可以直接把 BK 的合并发过来；在 BK 之间直接拉取比收邮件补丁方便，但需要更多信任；细粒度的变更记录；他因此敢把更大的事交给子维护者。他在 2005-04-07 转述 McVoy 的论点「历史不可变」，并说 BK 同时做到了「抛弃式开发树」。对应第二篇的硬条件：互相拉取、没有中心对应 C4·没有人人可写的服务器；一个变更集包含多个文件对应 C3·一次改动跨多个文件；历史只增不改和 C9·随时会被打断 有一个共同的做法，但 Linus 给的理由是复制，不是被打断。

下面按时间列出原话。

2002-02-06，有人问这个变更列表有什么特别，Linus 回答：

> The advantage is mainly that (a) you can generate this changeset listing yourself [...] when the developers I work with start sending me their bitkeeper merges _as_ bitkeeper merges and we start having the advantage of various tools to help resolve conflicts.

意思是：好处主要是：(a) 你可以自己生成这个变更集列表 [...] 当和我一起工作的开发者开始把他们的 bitkeeper 合并「作为」bitkeeper 合并发给我，我们就开始能用各种工具来帮助解决冲突。
来源：Linus Torvalds，2002-02-06（页面日期 Wed Feb 06 2002 - 12:33:26 EST），LKML，Re: linux-2.5.4-pre1 - bitkeeper testing，https://lkml.iu.edu/hypermail/linux/kernel/0202.0/1142.html；存档 `A-08-linus-bk-testing-reply-1.txt` 第 48–56 行。

同一天稍晚，他说明直接从 BK 库拉取和邮件补丁的区别：

> That will be very convenient for multiple patches, but at the same time that will require more trust in the source, so I'll probably keep the "patches as diffs in emails" for the occasional work, and the direct BK link for the people I work closest with.

意思是：那对多个补丁会很方便，但同时那需要对来源有更多的信任，所以我大概会把「邮件里的 diff 补丁」留给偶尔的工作，把直接的 BK 连接留给和我最密切合作的人。
来源：Linus Torvalds，2002-02-06（页面日期 Wed Feb 06 2002 - 18:36:01 EST），LKML，Re: linux-2.5.4-pre1 - bitkeeper testing，https://lkml.iu.edu/hypermail/linux/kernel/0202.0/1229.html；存档 `A-09-linus-bk-testing-reply-2.txt` 第 66–72 行。

2002-02-08，Jeff Garzik（内核的网卡驱动维护者之一）写信说他把待合并的改动拆成几个 BK 克隆，每个克隆一个主题，「这样你有更细的粒度来 bk pull」。Linus 回复：

> This sounds very good, exactly how I want to work.

意思是：这听起来很好，正是我想要的工作方式。
来源：Linus Torvalds，2002-02-08（页面日期 Fri Feb 08 2002 - 19:49:32 EST），LKML，Re: Submitting BK patches...，https://lkml.iu.edu/hypermail/linux/kernel/0202.1/0259.html；存档 `A-06-linus-submitting-bk-patches.txt` 第 41 行（Garzik 的话在第 27–39 行，Linus 引用）。

2005-04-06，Linus 回顾 BK 改变了什么：

> That ranges from the fine-grained changeset tracking to just how I ended up trusting submaintainers with much bigger things, and not having to work on a patch-by-patch basis any more.

意思是：从细粒度的变更集记录，到我最后怎样信任子维护者去做大得多的事，以及不必再逐个补丁地工作。
来源：Linus Torvalds，2005-04-06（页面日期 Wed Apr 06 2005 - 10:41:57 EST），LKML，Kernel SCM saga..，https://lkml.iu.edu/hypermail/linux/kernel/0504.0/1540.html；存档 `A-01-kernel-scm-saga.txt` 第 109–115 行。（这句话前面一句，原文把 impact 写成了 ha shad，是 Linus 的笔误，我在这里没有引。）

2015 年 Linux Foundation 的访谈里，他把好处和「谁能改」这个争论连起来：

> The big thing about distributed source control is that it makes one of the main issues with SCM’s go away – the politics around “who can make changes.” BK showed that you can avoid that by just giving everybody their own source repository.

意思是：分布式版本管理的大好处，是它让版本管理的一个主要问题消失了：围绕「谁能做改动」的政治。BK 表明，只要给每个人各自的源码库，就能避免这个问题。
来源：Linus Torvalds，2015-04-06（页面标注 06 April 2015），Linux Foundation 的「10 Years of Git」访谈，Linux Foundation Blog，https://www.linuxfoundation.org/blog/blog/10-years-of-git-an-interview-with-git-creator-linus-torvalds；存档 `A-26-lf-2015-10-years-of-git.txt` 第 144 行。

2005-04-07，Linus 回答有人问为什么不支持改变补丁顺序和挑选补丁（cherry-pick）。他说他原来也不喜欢 BK 没有这个功能，和 Larry 争论过，Larry 的论点是：

> efficient and reliable distribution really requires the concept of "history is immutable". It makes replication much easier when you know that the known subset _never_ shrinks or changes - you only add on top of it.

意思是：高效而可靠的分发，真正需要「历史不可变」这个概念。当你知道已知的那一部分「永远」不会缩小或改变、你只往上面加东西时，复制就容易得多。
来源：Linus Torvalds，2005-04-07（页面日期 Thu Apr 07 2005 - 10:33:36 EST），LKML，Re: Kernel SCM saga..（回复 David Woodhouse），https://lkml.iu.edu/hypermail/linux/kernel/0504.0/1831.html；存档 `B-05-lkml-0504-0-1831.txt` 第 27–30 行。

同一封邮件末尾他说，不做 cherry-pick 的做法要求另一样东西：

> The "no cherry-picking" model absolutely also requires a model of "throw-away development trees". The two go together. BK did both, and an SCM that does one but not the other would be horribly broken.

意思是：「不做 cherry-pick」的模型绝对也要求「用完即弃的开发树」这个模型。这两样是配套的。BK 两样都做到了，只做到其中一样的版本管理会糟糕透顶。
来源：同一封邮件；存档 `B-05-lkml-0504-0-1831.txt` 第 76–78 行。

和第二篇九条硬条件对一下：

1. 每人一份完整的库、互相拉取：因为没有一台所有贡献者都能写的服务器（C4·没有人人可写的服务器），要解决「谁来提交、谁来排队」的问题，所以 BK 给每个人一份完整的库。LWN 对 BK 的描述也是这样：没有中心仓库，每个开发者可以有一个或多个完全独立的树，需要时把感兴趣的补丁从一棵树「拉」到另一棵，并带着完整的修订历史（存档 `A-04-lwn-130746.txt` 第 60–68 行；这是 LWN 的概括，不是 BK 文档）。
2. 变更集：BK 手册把 changeset 定义为「对仓库的一次改动，由对一个或多个文件的一个或多个改动组成」（`B-56-bitkeeper-terms-man.txt` 第 75–77 行；这是现行手册 bk terms(7.3ce)，不是 2005 年的文字）。这和 C3·一次改动跨多个文件 是同一个单位。Linus 说的「细粒度的变更集记录」指的就是它。
3. 历史只增不改：Linus 给的理由是复制变容易（上面第二段 B-05 的引文）。第二篇 §6.4 测的是另一件事，进程被打断时仓库还能不能用（C9·随时会被打断），解决办法是对象只新增、不改写。两件事用的是同一个做法，但对应关系是我对出来的，Linus 没有这样说过。
4. 抛弃式开发树：九条里没有直接对应的一条。

### §4.3 免费版的条件和争议

结论：BK 免费版的完整授权文本这次没有找到，只找到三处零散的内容：2002 年 LWN 引的授权 1.38 版里的一条「竞争者不得使用」条款、2005 年 LWN 对免费版条件的概括、BitMover 自己的 FAQ 里的一句话。争议方面找到 2002-10-13 Stallman 的批评，和 2002-03-07 Linus 对一份反对 BK 的请愿的回复。这两处发生在不同的时间，后者比前者早七个月，不是互相的回应。

下面是 LWN 2002-10-09 引的授权 1.38 版里的一条：

> Notwithstanding any other terms in this License, this License is not available to You if You and/or your employer develop, produce, sell, and/or resell a product which contains substantially similar capabilities of the BitKeeper Software, or, in the reasonable opinion of BitMover, competes with the BitKeeper Software.

意思是：不管本许可证的其他条款怎么写，如果你和/或你的雇主开发、生产、销售和/或转售的产品含有与 BitKeeper 软件实质相似的功能，或者按 BitMover 的合理意见与 BitKeeper 软件竞争，则本许可证不对你开放。
来源：LWN，Posted October 9, 2002 by corbet，The BitKeeper non-compete clause（引授权 1.38 版），https://lwn.net/Articles/12120/；存档 `A-10-lwn-12120-noncompete.txt` 第 45–49 行。

同一篇文章引了 McVoy 公开写给 Ben Collins（一位内核 FireWire 驱动的开发者，同时参与 Subversion）的话，说明这一条是会被执行的。这是 LWN 引的 McVoy 邮件，不是 McVoy 邮件原件。

> I am explicitly stating that it is our view that your use of BK is violation of our license.

意思是：我明确地表示：我们的看法是，你使用 BK 违反了我们的许可证。
来源：Larry McVoy，写给 Ben Collins 的邮件，日期未见，LWN 2002-10-09 转引，https://lwn.net/Articles/12120/；存档 `A-10-lwn-12120-noncompete.txt` 第 84–89 行。

2005 年 LWN 的文章把免费版的条件概括成一串。下面这句是它概括里的最后一项，是 LWN 的概括，不是授权原文：

> And users were not only prohibited from reverse engineering the software, but they were prohibited from working on any sort of source code management system at all.

意思是：用户不但被禁止对软件做逆向工程，而且被禁止做任何种类的源码管理系统的工作。
来源：LWN，Posted April 6, 2005 by corbet，The kernel and BitKeeper part ways，https://lwn.net/Articles/130746/；存档 `A-04-lwn-130746.txt` 第 90–92 行。

同一段里 LWN 概括的其余几项（存档第 86–90 行）：免费版只能用于开源项目；用户可能被要求按需公开自己的仓库；免费版把全部变更记录发到 openlogging.org，不能关闭这个记录；用户必须升级，新版本可能带不同的授权。BitMover 自己的 FAQ（2005-04-11 的 Wayback 存档）只有一句：

> The Free Use license was designed for developers who are working exclusively on Open Source projects.

意思是：免费使用许可证是为只做开源项目的开发者设计的。
来源：BitMover，BitKeeper FAQ，Wayback Machine 2005-04-11 存档，http://web.archive.org/web/20050411013059/http://www.bitkeeper.com/Products.BK_Pro.FAQ.html；存档 `A-25-wayback-bk-faq-20050411.txt` 第 127–128 行。

没有找到的：免费版授权本身的全文。Wayback 上取到的只有商业版的最终用户许可协议（`A-20-wayback-bitmover-license-cgi.txt`），它不是免费版的条款，这里没有用。

反对的一方。2002-10-13，Richard Stallman 在 LKML 发信，起因是上面这条新条款：

> The spirit of the Bitkeeper license is the spirit of the whip hand.

意思是：Bitkeeper 许可证的精神，是握着鞭子的那只手的精神。
来源：Richard Stallman，2002-10-13（页面日期 2002-10-13 22:48:22），LKML，Bitkeeper outragem, old and new，https://marc.info/?l=linux-kernel&m=103454948625224&w=2；存档 `A-16-marc-103454948625224.txt` 第 21 行。

Linus 的回应更早，是 2002-03-07 对那份请愿的回复，那时 1.38 版的条款还没有被议论。他在回复里说：

> And I personally refuse to use inferior tools because of ideology.

意思是：而且我个人拒绝因为意识形态而使用较差的工具。
来源：Linus Torvalds，2002-03-07（页面日期 Thu Mar 07 2002 - 14:18:15 EST），LKML，https://lkml.iu.edu/hypermail/linux/kernel/0203.0/1646.html；存档 `A-07-lkml-0203-petition.txt` 第 80–82 行。

同一封邮件里他还写了三点（存档第 42–68 行）：他不要求任何人用 BK，许多开发者不用也没有被拖慢；如果 Larry 变坏，数据还在，可以导出成新格式；如果最糟的情况发生，他甚至可以回到以前的工作方式，没有损失。三年后，2005-04-06 的邮件里他回头说自己选 BK 并不是没有引起争吵，原话在 §4.5。

### §4.4 2005 年 2 月到 4 月：三个当事人各自的说法

结论：2005 年 2 月到 4 月之间的事，有三个当事人说过话：BitMover 的 McVoy、Samba 的开发者 Andrew Tridgell、Linus。三方对经过的描述大体一致：Tridgell 在 2 月下旬写了能和 BK 服务器对话的工具，几方谈了一阵没有结果，Linus 停用 BK，免费版被替换。分歧在一点：这算不算违反 BK 的授权。下面三个人的话分开写，不混在一起。

三人的说法里有两份主要来源。一份是 NewsForge（Linux.com 上的存档）2005-04-11 的文章，作者 Joe Barr：McVoy 写邮件回答记者，并抄送了 Linus，文章说这样做是为了不让记者误引（`A-33-newsforge-20050411-end-of-road.txt` 第 298 行）；Linus 回答了三个问题；Tridgell 给了两点声明。这些都经过记者，是转述。另一份是三个人各自在别处说的话。

#### §4.4.1 McVoy 的说法

McVoy 说他是 2 月 23 日从 Linus 那里知道 Tridgell 的事的。下面这段是他给记者的邮件，NewsForge 转载。

> Back on February 23 I learned from Linus that Tridge was reverse-engineering BK so that he could pull stuff out of BK trees without agreeing to the BK license. As you might expect, we were less than thrilled and began having talks with Linus, Tridge, and Stuart Cohen, the CEO of OSDL. These talks didn’t go anywhere.

意思是：2 月 23 日，我从 Linus 那里得知 Tridge 在逆向 BK，目的是不同意 BK 许可证就能把东西从 BK 的树里拉出来。你可以想到，我们很不高兴，开始和 Linus、Tridge、以及 OSDL 的 CEO Stuart Cohen 谈。这些谈话没有任何结果。
来源：Larry McVoy，写给 NewsForge 记者的邮件，Joe Barr 2005-04-11 转载，https://www.linux.com/news/bitkeeper-and-linux-end-road/；存档 `A-33-newsforge-20050411-end-of-road.txt` 第 168 行。

他说 OSDL 口头答应过 Tridgell 会停手，但事实不是这样：

> We did get a verbal promise from OSDL that Tridge had discontinued his work and would not begin again as long as we were trying to work things out. We believed we had an uneasy truce, but it ends up Tridge was still working.

意思是：我们确实从 OSDL 得到过口头承诺，说 Tridge 已经停止他的工作，在我们努力解决问题期间不会重新开始。我们以为有了一个不稳定的休战，结果 Tridge 仍在做。
来源：同上；存档 `A-33-newsforge-20050411-end-of-road.txt` 第 206–212 行。

他说担心的第一件事是数据被改坏。这一条和第二篇的 C7·拿到的数据不可信 是同一类问题：

> BK is a complicated system, there are >10,000 replicas of the BK database holding Linux floating around. [...] This happened once before, a user tweaked the ChangeSet file, and it costs $35,000 plus a custom release to fix it.

意思是：BK 是个复杂的系统，有一万多份装着 Linux 的 BK 数据库副本在外面。[...] 以前发生过一次，有用户改动了 ChangeSet 文件，花了 35,000 美元外加一个定制版本来修。
来源：同上；存档 `A-33-newsforge-20050411-end-of-road.txt` 第 222–230 行。

这次改动 ChangeSet 的日期，页面没有写；我没有查到它是不是第二篇 §6.2 讲的 2003 年 11 月那次（那次被改的是 kernel.bkbits.net 上的 CVS 树），不把两件事当成一件。他说的另一件事是知识产权：不管 Tridgell 就等于默许逆向（同一存档第 236–238 行）。

最后是他说的费用和 Linus 的角色：

> We’re already up to about $500K/year for the free version and continuing to ratchet that up wouldn’t be prudent. [...] Linus strongly encouraged us to do this once he came to the conclusion that the costs of the free version to BitMover outweighed the benefits to BitMover.

意思是：免费版我们已经花到大约每年 50 万美元，再继续往上加不明智。[...] 一旦 Linus 得出结论，认为免费版给 BitMover 的成本超过了给 BitMover 的好处，他就强烈鼓励我们这样做（指停掉免费版）。
来源：同上；存档 `A-33-newsforge-20050411-end-of-road.txt` 第 255–266 行。

McVoy 还说他们给了 Linus 和使用 BK 的内核开发者三个月换工具（同一存档第 166 行）。「Linus 鼓励停掉免费版」这一条只有 McVoy 一方的说法；在保存下来的 Linus 的话里没有看到他确认或否认。

#### §4.4.2 Tridgell 的说法

Tridgell 给记者的两点声明：

> In late February I wrote a tool that is interoperable with BitKeeper. [...] I did not use BitKeeper at all in writing this tool and thus was never subject to the BitKeeper license.

意思是：2 月下旬我写了一个能和 BitKeeper 互通的工具。[...] 写这个工具时我完全没有用过 BitKeeper，因此从来没有受 BitKeeper 许可证的约束。
来源：Andrew Tridgell，给 NewsForge 记者的声明，Joe Barr 2005-04-11 转载，https://www.linux.com/news/bitkeeper-and-linux-end-road/；存档 `A-33-newsforge-20050411-end-of-road.txt` 第 398–406 行。

2005-04-21，Tridgell 在 linux.conf.au 开幕演讲末尾说了他做了什么。下面不是他的原话，是 LWN 记者 corbet 对演讲的转述：他连到 BK 服务器的端口、输入 help 看到命令列表，再发 clone 命令。

> Even better, that output was a simple series of SCCS files. At that point, the "reverse engineering" task is essentially complete.

意思是：更妙的是，那些输出就是一连串简单的 SCCS 文件。到那一步，「逆向工程」的任务基本完成了。
来源：corbet 转述 Tridgell 的演讲，LWN，Posted April 21, 2005，How Tridge reverse engineered BitKeeper，https://lwn.net/Articles/132938/；存档 `A-03-lwn-132938.txt` 第 78–80 行。（SCCS 是一种版本管理工具，Linus 对它的说法见 §4.4.3。）

2005-04-22，The Register 登出了 Tridgell 发布的 SourcePuller 工具的 README。下面是 The Register 转引的 README 里的一段，没有取到 README 原件：

> As I have stated previously, my code was written without using bk. Some people expressed some skepticism over that, perhaps because they haven't noticed that bk servers have online protocol help (just type 'help' into a telnet session).

意思是：正如我以前说过的，我的代码是不用 bk 写的。有些人对此表示怀疑，也许是因为他们没注意到 bk 服务器有在线的协议帮助（在 telnet 会话里输入 help 即可）。
来源：Andrew Tridgell 的 README，The Register 转引，2005-04-22，https://www.theregister.com/software/2005/04/22/tridgell-drops-bitkeeper-bombshell/1445822；存档 `A-13-register-20050422-tridgell-bombshell.txt` 第 227 行。

#### §4.4.3 Linus 的说法

Linus 对这件事前后说过好几次。第一次是 NewsForge 2005-04-11 文章里，McVoy 邮件引用了 Linus 的一段话，所以这是 McVoy 转述的 Linus：

> What Larry is _not_ fine with, is somebody writing a free replacement by just reverse-engineering what _he_ did.

意思是：Larry 不能接受的，是有人只靠逆向工程「他」做的东西，来写一个自由的替代品。
来源：Linus Torvalds，经 Larry McVoy 的邮件引用，Joe Barr 2005-04-11 转载，https://www.linux.com/news/bitkeeper-and-linux-end-road/；存档 `A-33-newsforge-20050411-end-of-road.txt` 第 178–180 行。

2006-05-05 他在 git 邮件列表里回忆调解的经过。他说他试着调解 Larry 和 Tridge 大约两个月（`B-55-linus-2006-05-05-git-list.txt` 第 16–19 行），并提过一个折中办法：做一个通用的 BK 仓库导出格式。这个办法没有成：

> But Tridge didn't believe that it would actually have exported all the information in a BK tree, even if both I and Larry told him it would. [...] Whatever. It didn't work.

意思是：但 Tridge 不相信它真的能导出 BK 树里的全部信息，即使我和 Larry 都告诉他能。[...] 算了，没成。
来源：Linus Torvalds，2006-05-05（页面日期 Fri, 5 May 2006 10:48:38 -0700），git 邮件列表，Re: [ANNOUNCE] Git wiki，https://public-inbox.org/git/Pine.LNX.4.64.0605050944200.3622@g5.osdl.org/；存档 `B-55-linus-2006-05-05-git-list.txt` 第 42–46 行。

2015 年：

> That then came to a head when Tridge (Andrew Tridgell) started reverse-engineering the (fairly simply) BK protocol, which was against the usage rules for BK. I spent a few weeks (months? It felt that way) trying to mediate between Tridge and Larry McVoy, but in the end it clearly wasn’t working.

意思是：后来矛盾激化，因为 Tridge（Andrew Tridgell）开始逆向（相当简单的）BK 协议，这违反了 BK 的使用规则。我花了几个星期（也许是几个月？感觉像是几个月）在 Tridge 和 Larry McVoy 之间调解，但最后很明显行不通。
来源：Linus Torvalds，2015-04-06，Linux Foundation 的「10 Years of Git」访谈，https://www.linuxfoundation.org/blog/blog/10-years-of-git-an-interview-with-git-creator-linus-torvalds；存档 `A-26-lf-2015-10-years-of-git.txt` 第 146 行。

2025 年，他先说 BK 和 SCCS 的关系，再说这件事违反了授权：

> BitKeeper internally was basically a good wrapper around SCCS, which goes back to the 60s. [...] But that was explicitly against the license rules for BitKeeper. BitKeeper was like, you can use this for open source, but you can’t reverse engineer it.

意思是：BitKeeper 内部基本上是对 SCCS 的一个不错的封装，SCCS 可以追溯到 60 年代。[...] 但那明确违反了 BitKeeper 的许可规则。BitKeeper 的意思是，你可以把它用于开源，但你不能逆向它。
来源：Linus Torvalds，访谈（采访人 Taylor Blau），GitHub Blog，页面标注发布 April 7, 2025、更新 June 12, 2025，https://github.blog/open-source/git/git-turns-20-a-qa-with-linus-torvalds/；存档 `B-42-github-git-turns-20.txt` 第 170–171 行。

同一次访谈里还有这一段：

> And this was all in private, so I was talking to Larry and I was emailing with Tridge and we were trying to come up with a solution, but Tridge and Larry were really on completely opposite ends of the spectrum and there was no solution coming up.

意思是：这一切都是私下进行的，我和 Larry 谈，也和 Tridge 通邮件，我们想找出一个办法，但 Tridge 和 Larry 完全站在两个极端，找不出办法。
来源：Linus Torvalds，访谈（采访人 Taylor Blau），GitHub Blog，页面标注发布 April 7, 2025、更新 June 12, 2025，https://github.blog/open-source/git/git-turns-20-a-qa-with-linus-torvalds/；存档 `B-42-github-git-turns-20.txt` 第 171 行。

#### §4.4.4 按日期排的事件

下表的日期，凡是邮件、新闻稿、文章，都用存档页面上标的日期；McVoy 和 Tridgell 在 NewsForge 里说的日期，是他们自己的说法。

| 日期 | 事件 | 谁说的 | 存档 |
|---|---|---|---|
| 2005-02-23 | McVoy 说这天他从 Linus 那里得知 Tridgell 在逆向 BK | McVoy（NewsForge 转载的邮件） | `A-33-newsforge-20050411-end-of-road.txt` 第 168 行 |
| 2005 年 2 月下旬 | Tridgell 说他写了一个能和 BK 互通的工具 | Tridgell（NewsForge 转载的声明） | `A-33-newsforge-20050411-end-of-road.txt` 第 398 行 |
| 2005-03-17 | BitMover 新闻稿：发布开源的 BK 客户端，功能相当于 CVS 的 update 命令 | BitMover 自己 | `A-19-wayback-bitmover-press-20050317.txt` 第 7–13 行 |
| 2005-04-05 | BitMover 新闻稿：用开源客户端替换免费版 BK，内核仍托管在 bkbits.net | BitMover 自己 | `A-18-wayback-bitmover-press-20050405.txt` 第 9、45–53 行 |
| 2005-04-06 | Linus 发 Kernel SCM saga..；LWN 同日发文 | Linus 本人；LWN | `A-01-kernel-scm-saga.txt` 第 13 行；`A-04-lwn-130746.txt` 第 35 行 |
| 2005-04-11 | NewsForge 刊出三人的说法 | NewsForge | `A-33-newsforge-20050411-end-of-road.txt` 第 146 行 |
| 2005-04-21 | Tridgell 在 linux.conf.au 演讲末尾演示；LWN 同日发文 | LWN 转述 | `A-03-lwn-132938.txt` 第 35–49 行 |
| 2005-04-22 | The Register 刊出 SourcePuller 的 README | The Register 转引 | `A-13-register-20050422-tridgell-bombshell.txt` 第 193、213 行 |
| 2005-07-01 | BitMover FAQ 给出的免费版终止日期 | BitMover 自己 | `A-25-wayback-bk-faq-20050411.txt` 第 144、204 行 |

表里有一处两份材料对不上。The Register 2005-04-22 的文章里有这样一句：

> A week ago last Monday, Torvalds' licensor and close friend Larry McVoy, yanked Linus' license to use Bitkeeper, throwing kernel developers for six.

意思是：上上个星期一，Torvalds 的许可方和密友 Larry McVoy，撤销了 Linus 使用 Bitkeeper 的许可，让内核开发者措手不及。
来源：Andrew Orlowski，The Register，2005-04-22，Tridgell drops Bitkeeper bombshell，https://www.theregister.com/software/2005/04/22/tridgell-drops-bitkeeper-bombshell/1445822；存档 `A-13-register-20050422-tridgell-bombshell.txt` 第 201 行。

按字面推算，这指的是 4 月 11 日那一周；BitMover 新闻稿的日期是 4 月 5 日，Linus 的邮件是 4 月 6 日。没有找到能裁定的材料，表里和正文都以 BitMover 新闻稿和 Linus 邮件的日期为准，因为它们是当事方自己发布的，The Register 是事后几天的转述。

McVoy 的 2 月 23 日到 BitMover 新闻稿的 4 月 5 日，共 41 天（推算）；McVoy 说的「三个月」，和 FAQ 的终止日 7 月 1 日距 4 月 5 日的 87 天（推算）大致相当，但 McVoy 的邮件里没有说明三个月是从哪天算起。

#### §4.4.5 一致的地方和不一致的地方

三方一致的有四点：

1. Tridgell 在 2005 年 2 月下旬前后做了一个能和 BK 服务器对话的工具。McVoy 说 2 月 23 日知道（`A-33-newsforge-20050411-end-of-road.txt` 第 168 行），Tridgell 说 2 月下旬写出（`A-33-newsforge-20050411-end-of-road.txt` 第 398 行），Linus 2015 年说他逆向了 BK 协议（`A-26-lf-2015-10-years-of-git.txt` 第 146 行）。
2. 几方谈过，没有结果。McVoy 说谈话没有任何结果（§4.4.1），Linus 2015 年说最后很明显行不通，Linus 2025 年说找不出办法（§4.4.3）。
3. 工具是怎么做出来的，说法也能对上。Tridgell 说是看服务器自己的 help 输出和 clone 命令（`A-03-lwn-132938.txt` 第 71–80 行）；Linus 2015 年说这个协议相当简单（`A-26-lf-2015-10-years-of-git.txt` 第 146 行），2025 年说 BK 内部基本上是对 SCCS 的封装（`B-42-github-git-turns-20.txt` 第 170 行）。
4. 结果：Linus 不再用 BK（`A-01-kernel-scm-saga.txt` 第 77–81 行），BitMover 把免费版替换成开源的只读客户端（`A-18-wayback-bitmover-press-20050405.txt` 第 45–48 行）。

不一致的一点：这算不算违反授权。McVoy 说 Tridgell 逆向 BK，是为了不同意 BK 许可证就能把东西拉出来；Tridgell 说他没用过 BK，所以从来没有受 BK 许可证约束；Linus 在 2015 年说这违反了 BK 的使用规则，2025 年说这明确违反了 BK 的许可规则。LWN 对免费版条件的概括里有一条禁止逆向工程（§4.3）。我没有核对授权原文，所以不判断谁对。

### §4.5 2005-04-06 那封邮件说了什么、没说什么

结论：2005-04-06 Linus 在 LKML 发的 Kernel SCM saga.. 说了四件事：他和 BitMover 的矛盾一两个月没有解决，内核团队在找替代品；不要怪 BitMover；BK 本身没有消失，是他决定不再用；他会离线一周，请继续用 BK 的人同时能发单个补丁。这封邮件没有提 Tridgell，没有提 git，也没有说要自己写一个；它推荐的是 Monotone。免费版的终止日期不在这封邮件里，在 BitMover 的 FAQ 里：2005-07-01。

邮件的开头说明了矛盾的情况：

> we've been trying to work out a conflict over BK usage over the last month or two (and it feels like longer ;). That hasn't been working out, and as a result, the kernel team is looking at alternatives.

意思是：我们一直在试着解决一个关于 BK 使用的冲突，已经有一两个月了（感觉更长）。这没有解决，结果是内核团队在看替代品。
来源：Linus Torvalds，2005-04-06（页面日期 Wed Apr 06 2005 - 10:41:57 EST），LKML，Kernel SCM saga..，https://lkml.iu.edu/hypermail/linux/kernel/0504.0/1540.html；存档 `A-01-kernel-scm-saga.txt` 第 25–33 行。

接着他说自己选 BK 并不是没有引起过争吵，这是 §4.3 提到的那一句：

> It's not like my choice of BK has been entirely conflict-free ("No, really? Do tell! Oh, you mean the gigabytes upon gigabytes of flames we had?"), so in some sense this was inevitable

意思是：我选 BK 并不是完全没有冲突的（「真的吗？说来听听！哦，你是说我们有过的成 GB 成 GB 的骂战？」），所以从某种意义上说这是难免的
来源：同一封邮件；存档 `A-01-kernel-scm-saga.txt` 第 37–41 行。

对 BitMover 的态度：

> Btw, don't blame BitMover, even if that's probably going to be a very common reaction. Larry in particular really did try to make things work out, but it got to the point where I decided that I don't want to be in the position of trying to hold two pieces together that would need as much glue as it seemed to require.

意思是：顺便说，不要怪 BitMover，即使这大概会是很常见的反应。尤其是 Larry 确实努力过让事情行得通，但到了这个地步，我决定我不想处在这样的位置：要把两块东西撑在一起，而这看起来需要那么多的胶水。
来源：同一封邮件；存档 `A-01-kernel-scm-saga.txt` 第 47–55 行。

BK 是不是没有了：

> NOTE! BitKeeper isn't going away per se. Right now, the only real thing that has happened is that I've decided to not use BK mainly because I need to figure out the alternatives [...] So far it's a gray and bleak world ;)

意思是：注意！BitKeeper 本身并没有消失。现在真正发生的只有一件事：我决定不用 BK，主要因为我需要弄清楚有哪些替代品 [...] 到目前为止这是一个灰暗凄凉的世界 ;)
来源：同一封邮件；存档 `A-01-kernel-scm-saga.txt` 第 77–81、85 行。

他还说他会离线大约一周，请继续维护 BK 树的人同时也能把结果作为单个补丁发给他（同一存档第 87–97 行）。最后的附言是：

> PS. Don't bother telling me about subversion. If you must, start reading up on "monotone". That seems to be the most viable alternative, but don't pester the developers so much that they don't get any work done.

意思是：附言：不要费事告诉我 subversion。如果你非要说，去读一读「monotone」。那看起来是最可行的替代品，但不要缠着开发者缠到他们没法干活。
来源：同一封邮件；存档 `A-01-kernel-scm-saga.txt` 第 135–139 行。

信里没有给不要 subversion 的理由。

免费版什么时候结束，要看 BitMover 自己的文件。2005-04-05 的新闻稿说：

> As part of this focus, BitMover has replaced the free version of BitKeeper with the recently released open source BitKeeper client.

意思是：作为这一重点调整的一部分，BitMover 已经用最近发布的开源 BitKeeper 客户端取代了免费版 BitKeeper。
来源：BitMover，新闻稿（PRNewswire），2005-04-05，Wayback Machine 存档，http://web.archive.org/web/20050411013059/http://www.bitkeeper.com/press/2005-04-05.html；存档 `A-18-wayback-bitmover-press-20050405.txt` 第 45–48 行。

新闻稿没有提 Tridgell 或 Linus，说的是商业策略（同一存档第 9–43 行）。FAQ 给了日期：

> We will be ending support for our free use product beginning on July 1, 2005 and migrating users to either commercial BitKeeper or CVS.

意思是：我们将从 2005 年 7 月 1 日起停止对我们免费使用产品的支持，并把用户迁移到商业版 BitKeeper 或 CVS。
来源：BitMover，BitKeeper FAQ，Wayback Machine 2005-04-11 存档，http://web.archive.org/web/20050411013059/http://www.bitkeeper.com/Products.BK_Pro.FAQ.html；存档 `A-25-wayback-bk-faq-20050411.txt` 第 144–145 行。

这个转折的四件事：

1. 之前：2002 年起用 BK，免费版有 §4.3 的条件；2005-02-23 起（McVoy 的说法）几方谈 Tridgell 的事。
2. 谁在哪天提出了什么：2005-04-05 BitMover 新闻稿，免费版被替换；2005-04-06 Linus 邮件，他不再用 BK，团队找替代品。原话见上。
3. 试过又放弃的：Linus 提过一个通用的 BK 导出格式作为折中，Tridgell 不接受（§4.4.3，2006 年的回忆）；谈判没有结果。
4. 定成什么：免费版 2005-07-01 终止（`A-25-wayback-bk-faq-20050411.txt` 第 144、204 行）；Linus 停用 BK。进代码的事不在这一节，见 §5。

### §4.6 后来的回顾

结论：事发当周，Linus 说后悔的只是时间点，三年里 BK 是好的；2015 年他说 BK 改变了他对版本管理的看法，但它不是开源的，这是内核里许多人不愿用它的原因；2025 年他说 BK 对他一直相当好用。McVoy 2016 年的话是在把 BK 开源时说的：Git 占了全部市场份额。

2005-04-11，NewsForge 采访里 Linus 的回答（记者问这次分手是否不可避免）：

> But I think it could have been a lot less painful if it happened a year or two down the road, and that’s my only real regret. That said, we did get three very productive years out of it, [...] BK did good.

意思是：但我认为，如果它发生在一两年之后，会少痛苦得多，这是我唯一真正的遗憾。话虽如此，我们确实从中得到了三个非常有成果的年头，[...] BK 做得好。
来源：Linus Torvalds，NewsForge 采访，Joe Barr 2005-04-11，https://www.linux.com/news/bitkeeper-and-linux-end-road/；存档 `A-33-newsforge-20050411-end-of-road.txt` 第 376–386 行。

2015-04-06，Linux Foundation 的访谈：

> I really never wanted to do source control management at all and felt that it was just about the least interesting thing in the computing world (with the possible exception of databases ;^), and I hated all SCM’s with a passion. But then BitKeeper came along and really changed the way I viewed source control.

意思是：我从来都不想做版本管理，觉得它是计算机世界里最没意思的事（也许数据库除外 ;^），我恨所有的 SCM 恨得要命。但后来 BitKeeper 出现了，真的改变了我看版本管理的方式。
来源：Linus Torvalds，2015-04-06，Linux Foundation 的「10 Years of Git」访谈，https://www.linuxfoundation.org/blog/blog/10-years-of-git-an-interview-with-git-creator-linus-torvalds；存档 `A-26-lf-2015-10-years-of-git.txt` 第 144 行。

同一段里他还说 BK 有自己的问题：有些技术选择造成问题（重命名很痛苦），最大的缺点是它不是开源的，所以有许多人不愿意用（同一存档第 144 行）。

2025 年：

> BitKeeper had always worked fairly well for me. It wasn’t perfect, but it was light years ahead of anything else I’ve tried.

意思是：BitKeeper 对我一直相当好用。它不完美，但比我试过的其他任何东西都先进得多。
来源：Linus Torvalds，访谈（采访人 Taylor Blau），GitHub Blog，页面标注发布 April 7, 2025、更新 June 12, 2025，https://github.blog/open-source/git/git-turns-20-a-qa-with-linus-torvalds/；存档 `B-42-github-git-turns-20.txt` 第 167 行。

McVoy 的回顾，是 2016 年 BK 以 Apache 2.0 许可开源时，在 Hacker News 上回答问题说的，由 LWN 转引。LWN 在同一篇里写 BitKeeper 是 Git 和 Mercurial 的「inspiration」（LWN 的说法，不是 McVoy 的）。

> Git/Github has all the market share. Trying to compete with that just proved to be too hard. So rather than wait until we were about to turn out the lights, we decided to open source it while we still had money in the bank and see what happens.

意思是：Git/Github 占了全部市场份额。要和它竞争，事实证明太难了。所以我们不等到快要关门的时候，决定趁手里还有钱把它开源，看看会怎样。
来源：Larry McVoy（Hacker News，账号 luckydude），LWN 转引，Posted May 10, 2016 by ris，BitKeeper's open source release，https://lwn.net/Articles/686896/；存档 `A-34-lwn-686896-bk-open-source.txt` 第 42–45 行。

McVoy 的 Hacker News 原帖这次没有取到，只有 LWN 的转引。

## §5 转折二：Linus 决定自己写

结论：2005-04-06 Linus 推荐 Monotone；04-07 白天他还在说用邮件补丁加自己的脚本过渡，必要时把 SVN 放在可信的站点上；04-07 夜里他说 Monotone 太慢，并公开了自己写的东西。第一个提交 e83c516331 的时间是 2005-04-07T15:13:13-07:00。他的要求几乎都能对上第二篇的硬条件，但第二篇的九条是我从实验里归纳的，他当时没有列过这样一张清单。

### §5.1 04-06：先推荐 Monotone

结论：04-06 的邮件里 Linus 推荐的是 Monotone，没有说要自己写（原话见 §4.5）。04-07 上午他在回复里谈了对 Monotone 的看法：喜欢它的模型，不满意它的「每个开发者一个数据库」，另外它现在太慢。

Monotone 是一个分布式版本管理工具，作者署名 graydon hoare，2003-04-06 首次发布（§6.2 细说出处）。04-07 的这封回复，是回答 David Woodhouse 提的「想要能重排补丁、能挑选补丁的版本管理工具」（Woodhouse 在信里引用了 04-06 的附言）。

> (This is my only real conceptual gripe with "monotone". I like the model, but they make it much harder than it should be to have throw-away trees due to the fact that they seem to be working on the assumption of "one database per developer" rather than "one database per tree". [...] The other problem with monotone is just performance right now, but that's hopefully not _too_ fundamental).

意思是：（这是我对 monotone 唯一真正的概念上的不满。我喜欢它的模型，但它让「用完即弃的树」比应有的难得多，因为它们看起来是按「每个开发者一个数据库」而不是「每棵树一个数据库」来设计的。[...] monotone 的另一个问题，只是它现在的性能，不过希望那不是太根本的问题。）
来源：Linus Torvalds，2005-04-07（页面日期 Thu Apr 07 2005 - 10:33:36 EST），LKML，Re: Kernel SCM saga..，https://lkml.iu.edu/hypermail/linux/kernel/0504.0/1831.html；存档 `B-05-lkml-0504-0-1831.txt` 第 79–86 行。

「用完即弃的树」是 §4.2 里引过的那一条：BK 做到的两样东西之一。

### §5.2 04-07 白天：他要的是什么

结论：04-07 上午，Linus 在回复 Paul Mackerras 的邮件里说了他对替代品的要求，给出了几个具体数字：逐封邮件打补丁并记账，每个补丁半分钟，250 封邮件要两个小时；BK 是 10 到 15 秒；一个补丁三秒就不成问题。他要的模型是「Linus 来拉」，不是「大家都推给 Linus」；实在做不出，退一步用放在可信站点上的 SVN。这一天他自己写的只是一组脚本，他说那不是版本管理。

这封邮件是 Linus 对 Paul Mackerras 的回复（页面日期 Thu Apr 07 2005 - 10:14:35 EST）。Paul Mackerras 问他是否满意于一封邮件一个补丁地处理。Linus 先说这是过渡办法，问题在于邮件会堆积，BK 的做法是堆在 BK 库里的东西一次 bk pull 就取走。

> And that's a big thing. It comes from the "Linus pulls" model where people just told me that they were ready, instead of the "everybody pushes to Linus" model, where the destination gets congested at times.

意思是：这很重要。它来自「Linus 来拉」的模型，人们只需告诉我他们准备好了；而不是「所有人都推给 Linus」的模型，那种模型里接收的一端有时会堵塞。
来源：Linus Torvalds，2005-04-07，LKML，Re: Kernel SCM saga..，https://lkml.iu.edu/hypermail/linux/kernel/0504.0/1826.html；存档 `B-04-lkml-0504-0-1826.txt` 第 25–27 行。

接着他说他看过的版本管理工具，让这种处理变得很慢：

> If it takes half a minute to apply a patch and remember the changeset boundary etc (and quite frankly, that's _fast_ for most SCM's around for a project the size of Linux), then a series of 250 emails (which is not unheard of at all when I sync with Andrew, for example) takes two hours.

意思是：如果应用一个补丁并记住变更集边界等等要半分钟（而且老实说，对一个 Linux 这么大的项目，这对大多数现有的 SCM 已经算「快」了），那么一连串 250 封邮件（比如我和 Andrew 同步时，这完全不稀奇）就要两个小时。
来源：同一封邮件；存档 `B-04-lkml-0504-0-1826.txt` 第 43–47 行。

BK 的数字和对替代品的要求：

> [...] and took about 10-15 seconds per email when I merged with Andrew. HOWEVER, with BK that wasn't as big of an issue, since the BK<->BK merges were so easy, so I never had the slow email merges with any of the other main developers.

意思是：[...] 我和 Andrew 合并时，BK 每封邮件大约要 10 到 15 秒。不过，用 BK 时这不是大问题，因为 BK 对 BK 的合并非常容易，所以我和其他主要开发者之间从来没有过慢的邮件合并。
来源：同一封邮件；存档 `B-04-lkml-0504-0-1826.txt` 第 51–54 行。

他接着说，所以基于补丁的版本管理工具要比 BK 更快，「这真的真的真的很难」（同一存档第 54–55 行）。他当天在写的东西是：

> So I'm writing some scripts to try to track things a whole lot faster. [...] my scripts will _not_ be an SCM, they'll be a very specific "log Linus' state" kind of thing.

意思是：所以我在写一些脚本，想把记录做得快得多。[...] 我的脚本「不会」是一个 SCM，它们只是一种很具体的「记录 Linus 的状态」的东西。
来源：同一封邮件；存档 `B-04-lkml-0504-0-1826.txt` 第 56–61 行。

速度的目标：

> (If a patch apply takes three seconds, even a big series of patches is not a problem: if I get notified within a minute or two that it failed half-way, that's fine, I can then just fix it up manually.

意思是：（如果应用一个补丁要三秒，即使一大串补丁也不成问题：如果我在一两分钟内被通知它在中途失败了，那没关系，我可以手动修好它。
来源：同一封邮件；存档 `B-04-lkml-0504-0-1826.txt` 第 63–66 行。

最后是退路：

> NOTE! I detest the centralized SCM model, but if push comes to shove, and we just _can't_ get a reasonable parallell merge thing going in the short timeframe (ie month or two), I'll use something like SVN on a trusted site with just a few committers

意思是：注意！我讨厌集中式的版本管理模型，但如果实在没办法，在一两个月的短时间内做不出像样的并行合并，我会用类似 SVN 的东西，放在一个可信的站点上，只有少数几个人能提交。
来源：同一封邮件；存档 `B-04-lkml-0504-0-1826.txt` 第 74–77 行。（这三句在第二篇 §5.4 里引过，那里引了完整的一段。）

他后面还说：「我认为这是一个坏的模型」，不想走这条路，因为一旦开始这样做，会很难停下来（同一存档第 79–83 行）。

同一天 18:32（页面日期 Thu Apr 07 2005 - 18:32:11 EST），Martin Pool（bzr 的开发者）回复里报了 bzr 导入内核树的耗时，Linus 回答的只是请他给出一个可以构建、有文档的系统，让他有个初步的印象（`B-08-lkml-0504-0-1954.txt` 第 22–24 行），没有对 bzr 做评价。

下面把这几条要求和第二篇的硬条件对一下。第二篇 C8·文件上万操作频繁 一节也引了其中的数字，那里说明：邮件里给的是 30 秒和 3 秒两个量级，「每个操作零点几秒」是第二篇自己取的目标，不是原文。

| 他的要求（原话片段） | 出处 | 对应的硬条件 | 说明 |
|---|---|---|---|
| "Linus pulls"，不要 "everybody pushes to Linus" | `B-04-lkml-0504-0-1826.txt` 第 25–27 行 | C4·没有人人可写的服务器 | 接收的一端不能成为排队的瓶颈 |
| "half a minute to apply a patch"，"250 emails"，"two hours" | `B-04-lkml-0504-0-1826.txt` 第 43–47 行 | C8·文件上万操作频繁 | 现有工具处理一个补丁要半分钟 |
| "takes three seconds" | `B-04-lkml-0504-0-1826.txt` 第 63–66 行 | C8·文件上万操作频繁 | 他给出的可接受的量级 |
| "the BK<->BK merges were so easy" | `B-04-lkml-0504-0-1826.txt` 第 51–54 行 | C5·历史必然分叉 | 平行的历史要能合到一起 |
| "I detest the centralized SCM model" | `B-04-lkml-0504-0-1826.txt` 第 74–77 行 | C4·没有人人可写的服务器 | 退路是 SVN，但他不想走 |
| "history is immutable" | `B-05-lkml-0504-0-1831.txt` 第 27–30 行（§4.2 引过） | C9·随时会被打断 | 他给的理由是复制；对应关系见 §4.2 |
| "throw-away development trees" | `B-05-lkml-0504-0-1831.txt` 第 76–78 行（§4.2 引过） | 九条里没有直接对应 | 最接近 C4·没有人人可写的服务器，但那一条说的是不依赖服务器 |

### §5.3 04-07 夜里：Monotone 太慢，并第一次公开 git

结论：2005-04-07 23:41（页面日期），Linus 回复 Chris Wedgwood 时说 Monotone 在他本地的测试里慢得不对劲，基本想法没错；然后公开了自己的东西，邀请别人去看，并说他在上面花了两天，几乎没做别的。第一个提交 e83c516331 的作者日期是 2005-04-07T15:13:13-07:00。

Chris Wedgwood 写道 monotone 慢得「agonizingly」，Linus 回答：

> Yes. The silly thing is, at least in my local tests it doesn't actually seem to be _doing_ anything while it's slow (there are no system calls except for a few memory allocations and de-allocations). It seems to have some exponential function on the number of pathnames involved etc.

意思是：是的。可笑的是，至少在我本地的测试里，它慢的时候似乎并没有在「做」任何事（除了几次内存分配和释放，没有系统调用）。它似乎有某种关于涉及的路径名数量的指数函数之类的东西。
来源：Linus Torvalds，2005-04-07（页面日期 Thu Apr 07 2005 - 23:41:58 EST），LKML，Re: Kernel SCM saga..（回复 Chris Wedgwood），https://lkml.iu.edu/hypermail/linux/kernel/0504.0/2022.html；存档 `B-09-lkml-0504-0-2022.txt` 第 20–23 行。同一封邮件另存为 `C-02-lkml-linus-0407-sparse-git-challenge.txt`。

接着他说基本想法没错，然后：

> In the meantime (and because monotone really _is_ that slow), here's a quick challenge for you, and any crazy hacker out there: if you want to play with something _really_ nasty (but also very _very_ fast), take a look at kernel.org:/pub/linux/kernel/people/torvalds/.

意思是：在此期间（也因为 monotone「真的」那么慢），给你和任何疯狂的黑客一个小挑战：如果你想玩玩「真的」很糟糕（但也非常「非常」快）的东西，去看看 kernel.org:/pub/linux/kernel/people/torvalds/。
来源：同一封邮件；存档 `B-09-lkml-0504-0-2022.txt` 第 25–28 行。

他让人去做的是给 sparse-git 生成变更日志树，并写一个提交和推拉的工具（第 29–31 行）。然后：

> I've worked on it (and little else) for the last two days. Time for somebody else to tell me I'm crazy.

意思是：我在这上面（几乎没做别的）已经干了两天。是时候让别人来告诉我我疯了。
来源：同一封邮件；存档 `B-09-lkml-0504-0-2022.txt` 第 32–33 行。

第二天 01:43（页面日期 Fri Apr 08 2005 - 01:43:36 EST），他对 Martin Pool 说明这两天在做的是什么：

> I've been spending the last two days writing my own fallback system so that I don't get screwed if nothing out there works right now.

意思是：我这两天一直在写自己的后备系统，这样万一现在没有任何现成的东西能用，我也不会吃亏。
来源：Linus Torvalds，2005-04-08，LKML，Re: Kernel SCM saga..（回复 Martin Pool），https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0020.html；存档 `B-10-lkml-0504-1-0020.txt` 第 24–27 行（引文前面还有半句，见该页第 24–26 行）。

Monotone 慢到什么程度，Linus 在 2006 年自己说了数字：

> Monotone was so _horrendously_ slow that I had to do special hacks just to import _one_ version of Linux into it in less than two hours. It was something stupid like an O(N**3) algorithm in the number of filenames

意思是：Monotone「慢得可怕」，我得用特殊的办法，才能在不到两个小时内把「一个」版本的 Linux 导入它。它像是对文件名数量用了个 O(N**3) 的蠢算法
来源：Linus Torvalds，2006-05-05，git 邮件列表，Re: [ANNOUNCE] Git wiki，https://public-inbox.org/git/Pine.LNX.4.64.0605050944200.3622@g5.osdl.org/；存档 `B-55-linus-2006-05-05-git-list.txt` 第 75–78 行。

同一句后面他写到那时内核有 17,291 个文件（v2.6.12-rc2，第 78–79 行）。这个数字和第二篇用的那棵树的文件数一样（17291），对应 C8·文件上万操作频繁。

第一个提交：

- 提交 `e83c5163316f89bfbde7d9ab23ca2e25604af290`，主题 Initial revision of "git", the information manager from hell，作者和提交者都是 Linus Torvalds，日期 Thu Apr 7 2005 15:13:13 -0700；11 个文件，1244 行（`O1a-root.log` 第 14、17–36 行）。网址 https://github.com/git/git/commit/e83c516331。
- 页面日期的时区标注（EST）和提交里的 -0700 不一样，我没有换算，只按各自的标注写：邮件和提交是同一个日历日 04-07。

内核仓库的第一个 git 提交 1da177e4c3（Linux-2.6.12-rc2）作者日期是 2005-04-16T15:20:36-07:00（`O1e-kernel.log` 第 2–17 行），比 04-07 晚 9 天（推算）。

这个转折的四件事：

1. 之前：04-06 起 Linus 不再用 BK；04-07 白天他还在说用邮件补丁加脚本过渡，SVN 是最后的退路。
2. 谁在哪天提出了什么：2005-04-07 23:41，Linus 公开了 sparse-git，说这是他两天的工作，不是 SCM，是分发和归档的机制（§5.4）。
3. 试过又放弃的：Monotone（太慢，一个开发者一个数据库）；邮件补丁加脚本是过渡办法；SVN 是不想走的退路；bzr 他没有评价。
4. 定成什么：自己的东西。第一个提交 e83c516331，2005-04-07T15:13:13-07:00；内核的第一个 git 提交 1da177e4c3，2005-04-16T15:20:36-07:00。

### §5.4 04-08 到 04-10：他怎么描述这个东西

结论：04-07 夜里到 04-10，Linus 在邮件里把自己写的东西描述成：不是版本管理工具（SCM），而是分发和归档的机制；一个按内容寻址的文件系统；不用 SQL 这类数据库；找出一个目录树的改动要 0.15 秒。他说他是从文件系统的角度来做的，对做一个传统的 SCM「零兴趣」。GNU arch 和 darcs 这两个工具，在保存下来的他的帖子里没有出现，没有查到他的评价。

04-07 夜里那封邮件里已经有一句：

> Never mind merging. It's not an SCM, it's a distribution and archival mechanism. I bet you could make a reasonable SCM on top of it, though.

意思是：合并先别管。它不是 SCM，它是一种分发和归档的机制。不过我敢说，在它上面你可以做出一个像样的 SCM。
来源：Linus Torvalds，2005-04-07（页面日期 Thu Apr 07 2005 - 23:41:58 EST），LKML，Re: Kernel SCM saga..，https://lkml.iu.edu/hypermail/linux/kernel/0504.0/2022.html；存档 `B-09-lkml-0504-0-2022.txt` 第 39–40 行。

04-08，有人问为什么不用 SQL 数据库作后端。他的回答只有一句，同一天他又说明了数字和理由：

> Because it sucks? I can come up with millions of ways to slow things down on my own. Please come up with ways to speed things up instead.

意思是：因为它很烂？我自己就能想出上百万种办法把东西弄慢。请你想办法把东西弄快。
来源：Linus Torvalds，2005-04-08（页面日期 Fri Apr 08 2005 - 09:25:27 EST），LKML，Re: Kernel SCM saga..（回复 Andrea Arcangeli），https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0140.html；存档 `B-11-lkml-0504-1-0140.txt` 第 17–19 行。

> After applying a patch, I can do a complete "show-diff" on the kernel tree to see the effect of it in about 0.15 seconds.

意思是：应用一个补丁之后，我可以对内核树做一次完整的 show-diff，看它的效果，大约 0.15 秒。
来源：Linus Torvalds，2005-04-08（页面日期 Fri Apr 08 2005 - 12:15:19 EST），LKML，Re: Kernel SCM saga..（回复 Matthias-Christian Ott），https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0175.html；存档 `B-13-lkml-0504-1-0175.txt` 第 17–18 行。

这个数字对应 C8·文件上万操作频繁：每次操作要在零点几秒内完成。13:15（页面日期），他说明他的做法为什么不是数据库：

> I have my own content-addressable filesystem, and I guarantee you that it's faster than mysql, because it depends on the kernel doing the right thing (which it does).

意思是：我有我自己的按内容寻址的文件系统，我保证它比 mysql 快，因为它依赖内核把事情做对（内核确实做到了）。
来源：Linus Torvalds，2005-04-08（页面日期 Fri Apr 08 2005 - 13:15:41 EST），LKML，Re: Kernel SCM saga..（回复 Matthias-Christian Ott），https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0200.html；存档 `B-15-lkml-0504-1-0200.txt` 第 18–21 行。

同一封邮件里他列了数据库的两个缺点（数据库文件内部状态多，要整个复制；要花时间建立和预热，第 39–60 行），并说 git 里的数据是不会变的文件，复制时只看文件名，新的就拷过来（第 43–47 行）。这几处的哈希和校验，放在 §6.6。

04-10，Junio C Hamano 写信问 git 打算怎么处理重命名。Linus 的回答里有这样一段：

> [...] I really really designed it coming at the problem from the viewpoint of a _filesystem_ person (hey, kernels is what I do), and I actually have absolutely _zero_ interest in creating a traditional SCM system.

意思是：[...] 我设计它时，实实在在是站在一个「文件系统」人的角度来看这个问题的（嘿，内核就是我干的活），而我对创建一个传统的 SCM 系统，实际上是绝对「零」兴趣。
来源：Linus Torvalds，2005-04-10（页面日期 Sun Apr 10 2005 - 10:44:22 EST），LKML，Re: more git updates..，https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0563.html；存档 `B-29-lkml-0504-1-0563.txt` 第 19–23 行。省略的前半句是，在很多方面可以把 git 看成一个文件系统，它按内容寻址，并且有版本的概念（第 19–21 行）。

其他工具：04-07 对 bzr 他只请对方给出可构建的系统（§5.2）；04-08 他对 Martin Pool 说，他收到很多「某某工具很好，你该试试」这样的邮件，但没有人说「我用它跟踪过内核，它的表现是……」（`B-10-lkml-0504-1-0020.txt` 第 30–32 行）。GNU arch 和 darcs：对保存下来的他在 04-06 到 04-10 的帖子做过搜索，没有出现这两个名字，没有查到他的评价。

### §5.5 写了几天：他自己前后的几种说法

结论：Linus 自己说过的写 git 用了多久，前后有四个说法：2005-04-08 说「四天」，2007 年说「两周」，2015 年说「大约十天，到第一次内核提交」，2025 年说「大约十天，到能用于内核」。这几个数字问的不是同一个起点和终点，我没有硬把它们对成一个数。2025 年他还说动手前已经想了四个月。

| 什么时候说的 | 他的原话 | 出处 |
|---|---|---|
| 2005-04-08 12:48（页面日期） | "git" is really trivial, written in four days. Most of that was not actually spent coding, but thinking about the data structures. | `B-14-lkml-0504-1-0190.txt` 第 32–33 行 |
| 2007-05（Google 演讲，git wiki 上的第三方转录） | The end result was that I decided I can write something better than anything out there in two weeks, and I was right. | `B-45-wikikernel-linustalk.txt` 第 185–186 行 |
| 2015-04-06（Linux Foundation 访谈） | it really came together in just about ten days or so (at which point I did my first *kernel* commit using git) | `B-43-lf-10-years-of-git.txt` 第 81 行 |
| 2025（GitHub 访谈，发布 2025-04-07） | it was about 10 days until I could use it for the kernel, yes. | `B-42-github-git-turns-20.txt` 第 166 行 |

三点说明。第一，2007 年那一行出自 git wiki 上的演讲转录页，页面里有 `[shows ... slide]` 这样的注记，是第三方整理的文字，不是 Linus 本人写的；我没有看视频。第二，04-07 夜里他说「两天」（`B-09-lkml-0504-0-2022.txt` 第 32 行，§5.3），04-08 说「四天」，两个数字往前推，起点都在 04-07 之前（推算），这和 04-07 的第一个提交不矛盾，因为他说其中大部分时间是在想数据结构，不是写代码；没有查到 04-06 之前他动手的记录。第三，「十天」的终点，仓库里对得上的是内核仓库的第一个提交 1da177e4c3，2005-04-16，比 04-07 晚 9 天（§5.3）。

2025 年，他说动手前已经想了四个月：

> So by the time I started writing Git, I had actually been thinking about the issue for four months and thinking about what worked for me and thinking about “How do I do something that does even better than BitKeeper does but doesn’t do it the way BitKeeper does it?”

意思是：所以到我开始写 Git 的时候，我其实已经想这个问题想了四个月了，想什么对我管用，想「我怎样做出一个比 BitKeeper 做得还好、但又不照 BitKeeper 的方式做的东西？」
来源：Linus Torvalds，访谈（采访人 Taylor Blau），GitHub Blog，页面标注发布 April 7, 2025、更新 June 12, 2025，https://github.blog/open-source/git/git-turns-20-a-qa-with-linus-torvalds/；存档 `B-42-github-git-turns-20.txt` 第 172 行。

同一次访谈里他说整个过程是前一年 11 月或 12 月开始的，也就是 2004 年（`B-42-github-git-turns-20.txt` 第 166 行）。四个月往前推 04-07，是 2004 年 12 月初（推算），和这句说法对得上。但这是二十年后的回忆，在保存下来的 2004 年的材料里，我没有找到可以印证或反驳的记录。

同一时期他对记者的话也值得放在一起。NewsForge 2005-04-11 的文章里，记者问他用什么替代 BitKeeper：

> I don’t even know yet. I’m playing around with my own scripts and tools right now, and talking to various open-source source code management (SCM) people.

意思是：我自己都还不知道。我现在在摆弄我自己的脚本和工具，也在和各种开源的源码管理（SCM）的人谈。
来源：Linus Torvalds，NewsForge 采访，Joe Barr 2005-04-11，https://www.linux.com/news/bitkeeper-and-linux-end-road/；存档 `A-33-newsforge-20050411-end-of-road.txt` 第 302–304 行。

采访的具体日期页面没有写，只知道文章是 04-11 刊出的。04-07 的邮件已经公开了他写的东西（§5.3），采访里他说的是自己还不知道用什么替代，并说在摆弄自己的脚本和工具。采访在 04-07 之前还是之后，我没有查到，也没有查到能解释这个差别的话。

### §5.6 这一步和硬条件的关系

结论：2005 年 4 月他自己的话里，能找到和 C2·版本要记来源、C4·没有人人可写的服务器、C7·拿到的数据不可信、C8·文件上万操作频繁 直接对上的原话；C1·相邻版本大多相同、C3·一次改动跨多个文件、C5·历史必然分叉、C6·版本名没人发号 只有接近的话；C9·随时会被打断 没有找到。九条是第二篇从实验里归纳的，不是他当时说过的清单。

下表只收 2005-04-06 到 04-10 的话，2007 年以后的话不算。

| 硬条件 | 他在 04 月自己说了没有 | 出处 |
|---|---|---|
| C1·相邻版本大多相同 | 接近：内容相同的对象，因为按内容命名，可以当成「hardlinked」 | `B-22-lkml-0504-1-0291.txt` 第 43–46 行（04-08 19:14） |
| C2·版本要记来源 | 有：commit 就是「我现在有这个目录状态，我是从这些先前的目录状态来的，原因是……」 | `B-12-lkml-0504-1-0157.txt` 第 54–56 行（04-08 10:50） |
| C3·一次改动跨多个文件 | 接近：他说 git 记录的是目录的状态，没有说「一次改动多个文件」这个理由 | `B-12-lkml-0504-1-0157.txt` 第 63–66 行 |
| C4·没有人人可写的服务器 | 有：「Linus pulls」，讨厌集中式模型 | `B-04-lkml-0504-0-1826.txt` 第 25–27、74–77 行 |
| C5·历史必然分叉 | 接近：BK 之间的合并很容易（要的）；同时说 git 本身「不关心合并」 | `B-04-lkml-0504-0-1826.txt` 第 51–54 行；`B-12-lkml-0504-1-0157.txt` 第 63–66 行 |
| C6·版本名没人发号 | 接近：他说对象按内容命名，新文件只看文件名就能同步；没有找到他说「没人发号」 | `B-15-lkml-0504-1-0200.txt` 第 43–47 行；`B-22-lkml-0504-1-0291.txt` 第 56–60 行 |
| C7·拿到的数据不可信 | 有：「or you can tell immediately that a file is corrupt」 | `B-15-lkml-0504-1-0200.txt` 第 46–47 行（04-08 13:15） |
| C8·文件上万操作频繁 | 有：半分钟 / 三秒 / 0.15 秒 | `B-04-lkml-0504-0-1826.txt`、`B-13-lkml-0504-1-0175.txt` |
| C9·随时会被打断 | 没有找到；他说历史不可变，理由是复制 | `B-05-lkml-0504-0-1831.txt` 第 27–30 行 |

C3·一次改动跨多个文件 和 C5·历史必然分叉 两行用的 `B-12-lkml-0504-1-0157.txt` 第 63–66 行，Linus 的意思是：git 不管合并，它记录的只是目录的状态，以及怎样到达这个状态，别的什么都不管。

2007 年以后，他把其中一条说得更明白：

> And if you cannot guarantee that the stuff I put into an SCM comes out exactly the same, you are not worth using.

意思是：如果你不能保证我放进 SCM 的东西取出来完全一样，你就不值得用。
来源：Linus Torvalds，2007-05（Google 演讲，git wiki 上的第三方转录），https://git.wiki.kernel.org/index.php/LinusTalk200705Transcript；存档 `B-45-wikikernel-linustalk.txt` 第 168–170 行。

这句和 C7·拿到的数据不可信 对得上，但出处是第三方转录，我没有看视频。

### §5.7 同一个月的另一个工具：Mercurial

结论：2005-04-20，Matt Mackall 在 LKML 公布了另一个分布式版本管理工具 Mercurial v0.1，比 git 的第一个提交晚 13 天（推算）。v0.1 的邮件没有提 git、BitKeeper 和 Linus 的需求，目标写的是简单、可扩展、省内存磁盘和带宽、能做「克隆分支加拉取同步」；存法是每个文件一份只追加的存储，里面存差异。04-25 Linus 回复了它和 git 的对比数据，说了他自己的工作负载是什么。这一小节只写这几封邮件，Mercurial 后来的设计这次没有查到。

v0.1 的邮件日期是 Wed Apr 20 2005 - 05:12:23 EST，正文自己标的日期是 April 19, 2005。

> I've spent the past couple weeks working on a completely new proof-of-concept SCM. The goals: - to initially be as simple (and thereby hackable) as possible - to be as scalable as possible

意思是：过去几个星期我一直在做一个全新的概念验证性的 SCM。目标是：一开始要尽可能简单（因此也就容易改动）；要尽可能可扩展
来源：Matt Mackall，2005-04-20，LKML，Mercurial v0.1 - a minimal scalable distributed SCM，https://lkml.iu.edu/hypermail/linux/kernel/0504.2/0670.html；存档 `B-61-lkml-0504-2-0670-mercurial-v01.txt` 第 15–18 行。

这封邮件里的原文是分行的列表，上面是把列表项接成一行。邮件里没有出现 git、BitKeeper、BK 这几个词（我在保存的页面里搜过）。邮件里还给了他在笔记本上量到的数字，例如提交 Linux 2.6.10 要 27 秒，对整棵树统计文件的增改删不到 1 秒（同一存档第 41–47 行）。v0.1 之后的 v0.2（Thu Apr 21 2005 - 12:19:17 EST）有一句说明目的：

> This is my continuing attempt to make an SCM suitable for kernel hacking. It supports a distribution model similar to BK and Monotone but is orders of magnitude simpler than both (about 1k lines of code).

意思是：这是我继续做一个适合内核开发的 SCM 的尝试。它支持类似 BK 和 Monotone 的分发模型，但比两者都简单几个数量级（大约 1000 行代码）。
来源：Matt Mackall，2005-04-21，LKML，Mercurial distributed SCM v0.2，https://lkml.iu.edu/hypermail/linux/kernel/0504.2/0963.html；存档 `B-62-lkml-0504-2-0963-mercurial-v02.txt` 第 12–14 行。

04-25，Mackall 发了 Mercurial 0.3 和 git-pasky-0.7 在提交 Linux 2.6.0 到 2.6.11 十二个发布版本时的耗时对比（`B-64-lkml-0504-3-0407-mercurial-03-bench.txt`，Mon Apr 25 2005 - 19:45:12 EST）。Linus 在同一天（Mon Apr 25 2005 - 21:08:10 EST）回复：

> To make an interesting benchmark, try applying the first 200 patches in the current git kernel archive. Can you do them three per second? THAT is the thing you should optimize for, not checking in huge changes.

意思是：要做一个有意思的基准测试，试试应用当前 git 内核仓库里的头 200 个补丁。你能做到每秒三个吗？那才是你应该优化的东西，而不是提交巨大的改动。
来源：Linus Torvalds，2005-04-25，LKML，Re: Mercurial 0.3 vs git benchmarks，https://lkml.iu.edu/hypermail/linux/kernel/0504.3/0418.html；存档 `B-65-lkml-0504-3-0418-linus-reply.txt` 第 44–46 行。

同一封回复里他还说，git 的耗时基本上和补丁的大小成线性关系，这正是他要的，因为他手上的补丁最多就是几个文件（第 36–40 行）。这是他对 C8·文件上万操作频繁 的又一次具体表述：每个操作的耗时跟改动的大小成比例。他同一个线程里还有另外几封回复（以及 04-29 的另一个线程），我没有打开，没有写。

关于存法，v0.1 的邮件在「目前已经有的」那张清单里写了两条：

> O(1) file revision storage and retrieval with efficient delta compression [...] efficient append-only layout for rsync and http range protocols

意思是：文件各个版本的存和取是 O(1) 的，带高效的差异压缩；采用只追加的布局，适合 rsync 和 http 的按范围传输。
来源：Matt Mackall，2005-04-20，LKML，Mercurial v0.1 - a minimal scalable distributed SCM，https://lkml.iu.edu/hypermail/linux/kernel/0504.2/0670.html；存档 `B-61-lkml-0504-2-0670-mercurial-v01.txt` 第 25–26 行（原文是列表里相邻的两项，`[...]` 处只隔着列表符号）。

04-25 的对比邮件里他还写，hg 给每个提交进来的文件单独配一个索引文件，并且做一种差异压缩（`B-64-lkml-0504-3-0407-mercurial-03-bench.txt` 第 53、58 行）。所以按作者自己的话，Mercurial 当时是每个文件一份只追加的存储，里面存差异。Git 当时是每个版本存一个完整的对象，两个月后才有打包文件（§11）。两种存法的比较这一篇不做。

没有查到的：Mackall 写 Mercurial 的动机原话（v0.1 里没有）、Mercurial 早期设计说明的内容、它早期用什么哈希函数给版本命名。

## §6 来历一：「用内容的哈希做名字」从哪来

结论：Linus 自己写下的来源只有一份：2006-05-05 他在 git 邮件列表里说，Git 有三个来源，BitKeeper、一串补丁的做法、Monotone；用 SHA1 给对象命名这一条，他说来自 Monotone，同时说他本来就打算用一串哈希来记历史，因为他在 BK 的争端里提过的导出格式就是那样。Venti 和 Merkle 的论文各自早就讲过用内容的哈希当名字和哈希树，但这次查到的当事人原话里，没有人把 Git 和它们连起来。第一版 README 讲哈希的用处是内容的一致性和可信，不是 C6·版本名没人发号 这个理由。

### §6.1 Linus 2006-05-05 自己的说法：Git 有三个来源

结论：Linus 说 Git 有三个「父亲」。BK 给了他的工作方式；「一串补丁」的做法促成了 index；Monotone 给了「一切都是按 SHA1 命名的对象」这个模型。他说对象库当初只是 index 的后备存储，没有那么重要。这是这次查到的唯一一份 Linus 自己写下 Monotone 的 SHA1 命名影响了 git 的材料。

这封邮件是回复 Petr Baudis 的。Baudis 在信里说，他认为 Git 比任何别的版本管理系统都更接近 Monotone，说这是个哲学问题；这是 Linus 引用的 Baudis 的话（`B-55-linus-2006-05-05-git-list.txt` 第 13–14 行）。

Linus 的回复（页面日期 Fri, 5 May 2006 10:48:38 -0700）先讲了他在看到 Monotone 之前的想法。他说他在 BK 的争端里提过一个导出格式，里面用哈希描述历史（该处的原话放在 §6.4），所以：

> So in many ways, when I started looking around for distributed SCM's, I came into the game with the background of keeping the history around as chains of hashes describing it, and then just having patches to describe the differences between versions.

意思是：所以在很多方面，当我开始四处找分布式 SCM 的时候，我带着的背景是：用一串哈希来描述历史、把历史保存下来，然后只用补丁来描述版本之间的差别。
来源：Linus Torvalds，2006-05-05，git 邮件列表，Re: [ANNOUNCE] Git wiki，https://public-inbox.org/git/Pine.LNX.4.64.0605050944200.3622@g5.osdl.org/；存档 `B-55-linus-2006-05-05-git-list.txt` 第 51–54 行。

接着他说他当时打算做的是「带历史和 index 的 quilt」（第 65–67 行；quilt 是原文里的一个名字，邮件里没有解释它是什么），然后：

> But at the same time, I immediately liked the SHA1 object naming concept of Monotone. It also already matched how I had conceptually planned on doing on the history anyway, and had some ideas for, but it took that whole "history hashing" all the way.

意思是：但与此同时，我马上就喜欢上了 Monotone 的 SHA1 对象命名这个概念。它也已经符合我原本在概念上打算怎么记历史的想法，我也有一些主意，但它把整个「历史哈希」一路做到了底。
来源：同一封邮件；存档 `B-55-linus-2006-05-05-git-list.txt` 第 83–87 行。

三个来源的总结，在邮件的最后：

> And finally, Monotone for the "everything is an object named by its SHA1" model, which to some degree is perhaps the central - or at least the most obvious - part of git. It largely was designed really just to be the "backing store" for the "cache", and to not be _that_ important.

意思是：最后是 Monotone，给了「一切都是按 SHA1 命名的对象」这个模型，它在某种程度上也许是 git 的核心，或者至少是最明显的部分。它在很大程度上，其实只是被设计成「cache」的「后备存储」，而且不用太重要。
来源：同一封邮件；存档 `B-55-linus-2006-05-05-git-list.txt` 第 118–121 行。

他接着说，这也解释了为什么他一开始不太在意磁盘用量：对象库当时不是最重要的部分，他设想把用不着的旧对象挪到某种「备份存储」里（第 121–125 行）。

三个来源和各自给了什么，按他邮件里的话整理：

| 来源 | 他说它给了 Git 什么 | 邮件里的位置 |
|---|---|---|
| BitKeeper | 他想要的工作流；他用 BK 的方式带来的大部分心智模型；他提出的导出格式用哈希描述历史 | 第 29–34、89–94 行 |
| 一串补丁的做法 | index（当时叫 cache，目录叫 .dircache），后来也影响了合并怎么做 | 第 101–117 行 |
| Monotone | 「一切都是按 SHA1 命名的对象」的模型 | 第 83–87、118–121 行 |

![Linus 2006 年说的三个来源，各自给了 Git 什么](pics/04-three-sources.svg)

图按上表画：左边三个来源，右边是它们各自给了 Git 的哪一部分；从对象库指向 index 的虚线，是他说的「对象库最初是给 cache 做后备存储的」。最下面一行红色的是他没有拿的三样，前两样见 §6.3，第三样见 §9.5。

### §6.2 Monotone 2004 年的手册怎么写

结论：Monotone 的手册（2004-12-21 的存档）说，它给文件的每个版本算 SHA1 当作文件 ID，把一棵树记成一个清单文件（manifest），清单里每行是文件 ID 和路径，清单的 SHA1 就是这棵树的 ID；再有一种 revision 文件，里面写着文件 ID、清单 ID 和上一个 revision 的 ID，它的 SHA1 就是 revision ID。Git 第一版 README 里的 blob、tree、changeset 三种对象，可以和这三层并排对应。差别主要有：tree 的形式、先压缩还是先哈希、有没有签名。

Monotone 是什么，手册的开头说：

> Monotone is a distributed version control tool. It can help automate many tedious and error-prone tasks in group software development.

意思是：Monotone 是一个分布式版本控制工具。它能帮助自动完成多人软件开发中许多繁琐又容易出错的任务。
来源：Monotone Documentation，Wayback Machine 2004-12-21 存档（页面网址里的时间戳 20041221124136），http://web.archive.org/web/20041221124136/http://venge.net/monotone/monotone.html；存档 `B-46-monotone-manual-2004-12.txt` 第 8–9 行。

手册的末尾 man page 署名 graydon hoare（同一存档第 2843–2844 行）。Monotone 自己的 NEWS 里，最早一条的日期和内容是：

> Sun Apr 6 20:20:42 EDT 2003 initial release

意思是：2003 年 4 月 6 日，周日，20:20:42 EDT，首次发布。
来源：Monotone NEWS，Wayback Machine 2005-12-18 存档，http://web.archive.org/web/20051218110623/http://www.venge.net/monotone/NEWS；存档 `B-48-monotone-NEWS-2005-12.txt` 第 755–757 行。

下表把手册里的三层和 Git 第一版 README 里的三种对象并排放。手册的来源是上面的 `B-46-monotone-manual-2004-12.txt`，README 是随第一个提交 e83c516331（作者日期 2005-04-07T15:13:13-07:00）提交的文件，网址 https://github.com/git/git/commit/e83c516331，存档 `O1-first-README.txt`。README 里这一层叫 changeset，后来的文档把它改叫 commit（提交 7096a645cd，2005-05-22，`O1d1-events-1.log`）。

| 层 | Monotone 手册（2004-12） | Git 第一版 README（2005-04-07） |
|---|---|---|
| 文件的一个版本 | "identify versions purely by their SHA1 value, which we will also refer to as their file ID"（只用它们的 SHA1 值来标识版本，这个值也叫文件 ID）`B-46-monotone-manual-2004-12.txt` 第 105–107 行 | "All objects are named by their content, which is approximated by the SHA1 hash of the object itself."（所有对象都以它们的内容命名，内容由对象本身的 SHA1 哈希来近似。）`O1-first-README.txt` 第 25–26 行；blob 一类：第 42–43 行 |
| 一棵树 | "In the first column we write the ID of a file in your tree, and in the second column we write the path to the file"（第一列写你的树里一个文件的 ID，第二列写这个文件的路径）；"every manifest has an ID of its own"（每个 manifest 都有它自己的 ID）`B-46-monotone-manual-2004-12.txt` 第 141–143、146–147 行 | "A tree object is a list of permission/name/blob data, sorted by name."（tree 对象是按名字排序的 权限/名字/blob 数据的列表。）`O1-first-README.txt` 第 49–50 行 |
| 一次改动和它的历史 | "revisions include the IDs of other revisions"（revision 包含别的 revision 的 ID）`B-46-monotone-manual-2004-12.txt` 第 173–174 行 | "defined by the tree-object that it results in, the parent changesets (zero, one or more) that led up to that point, and a comment on what happened"（由它产生的 tree 对象、通向这一点的父 changeset（零个、一个或多个）、以及对发生了什么的说明来定义）`O1-first-README.txt` 第 80–82 行 |

读表可以看到四点。

1. 清单和 tree：Monotone 的 manifest 是一个文件，一棵树的所有路径都在里面。Git 第一版 README 说 tree 是一个列表，04-09 Linus 改成一个 tree 一个目录：

> NOTE! This means that each "tree" file basically tracks just a single directory. The old style of "every file in one tree file" still works, but fsck-cache will warn about it.

意思是：注意！这意味着每个「tree」文件基本上只记录一个目录。「每个文件放在一个 tree 文件里」的旧风格仍然能用，但 fsck-cache 会对它发警告。
来源：Linus Torvalds，2005-04-09（页面日期 Sat Apr 09 2005 - 18:33:40 EST），LKML，Re: more git updates..，https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0467.html；存档 `C-100-lkml-linus-0409-tree-recursion.txt` 第 39–43 行。

2. 先压缩还是先哈希：第一版 README 写的是 SHA1 永远是对压缩后的对象算的，不是对原始内容算的（`O1-first-README.txt` 第 32–33 行）。2005-04-20T01:10:46-07:00 的提交 d98b46f8d9 把它改成先哈希、后压缩，提交说明是 Do SHA1 hash _before_ compression.（`O1d1-events-1.log` 第 124、132 行；网址 https://github.com/git/git/commit/d98b46f8d9）。我读到的 Monotone 手册里，没有说压缩。
3. 类型和长度：README 说对象以类型标签和数据长度开头（第 30–32 行）。我读到的手册里，文件 ID 是对文件版本的 SHA1，没有说有类型和长度的前缀。
4. 签名：Monotone 把「更改日志、日期时间、分支归属、作者、测试结果」等额外信息，放在带 RSA 签名的 cert 里（`B-46-monotone-manual-2004-12.txt` 第 208–212 行）。Git 第一版 README 说信任在 git 之外（见 §6.3）。

### §6.3 Linus 没有拿 Monotone 的哪些部分，为什么

结论：他没拿三样：每个开发者一个数据库、签名、慢。他说的理由，2005 年是数据库让用完即弃的树变难、性能；2006 年是他认为签名浪费时间、设计得不对，以及他不喜欢数据库。信任这件事，第一版 README 写明放在 git 之外，git 只管内容的完整。

前两样的原话已经在前面引过：「一个开发者一个数据库」和性能，见 §5.1（`B-05-lkml-0504-0-1831.txt` 第 79–86 行）；慢到什么程度，见 §5.3（`B-09-lkml-0504-0-2022.txt` 第 20–24 行、`B-55-linus-2006-05-05-git-list.txt` 第 75–78 行）。2006 年他又加了一条：

> I also thought (and still think) that the whole signing thing was a waste of time and misdesigned, and I obviously am not a huge fan of databases.

意思是：我也认为（现在仍然认为）整个签名的事是浪费时间，而且设计得不对，而且我显然不是数据库的大粉丝。
来源：Linus Torvalds，2006-05-05，git 邮件列表，Re: [ANNOUNCE] Git wiki，https://public-inbox.org/git/Pine.LNX.4.64.0605050944200.3622@g5.osdl.org/；存档 `B-55-linus-2006-05-05-git-list.txt` 第 80–82 行。

2005-04-08 他对数据库的回答是 §5.4 引过的那一句，大意是「因为它很烂」（`B-11-lkml-0504-1-0140.txt`）。2007 年的演讲转录里，他对 Monotone 的说法是性能太差，试了一天就知道没法用（`B-45-wikikernel-linustalk.txt` 第 179–184 行；第三方转录，我没有看视频）。

签名的位置，第一版 README 写在「TRUST」一节的最后：

> Another way of saying the same thing: "git" itself only handles content integrity, the trust has to come from outside.

意思是：换个说法：「git」本身只管内容的完整性，信任必须来自外部。
来源：Linus Torvalds，README，随提交 e83c516331，2005-04-07T15:13:13-07:00，https://github.com/git/git/commit/e83c516331；存档 `O1-first-README.txt` 第 122–123 行。

2005-04-08 19:14（页面日期）他又说，「信任」是第四层视图，还没有实现，因为他觉得放在更高的层次做就行（`B-22-lkml-0504-1-0291.txt` 第 53–55 行）。这条和 C7·拿到的数据不可信 的关系，在 §6.6 讲。

### §6.4 BitKeeper 怎么给版本起名

结论：BK 用「key」标识一个版本，key 的主体是 用户@主机、文件路径、时间和一个数字，不是内容的哈希；另外有一个较短的 MD5 形式的 key。Linus 自己说过 BK 用 MD5 和 CRC，但不是所有东西都有哈希保护。这里读到的 BK 文档是 2016 年前后的文字，不是 2005 年的。

先说文档的来历：`B-56-bitkeeper-terms-man.txt` 是 BitKeeper 手册的 bk terms 一页，页脚写 bk terms(7.3ce)，没有日期；`B-59-bitkeeper-sortkeys.txt` 和 `B-57-bitkeeper-src-notes-changeset.txt` 是同一网站的源码笔记，页脚分别写着 Last updated 2016-06-07 和 2016-11-29。所以这三页都是 BK 开源（2016 年）前后的文字。2005 年当时的 BK 文档，这次没有找到。

手册对 key 的定义：

> A unique, unchanging identifier for a version of a file which may be used anywhere a normal revision number and/or symbolic tag is used.

意思是：一个文件的某个版本的唯一的、不变的标识符，可以用在任何用普通修订号和/或符号标签的地方。
来源：BitKeeper Documentation，bk terms(7.3ce)，https://bitkeeper.org/man/terms.html；存档 `B-56-bitkeeper-terms-man.txt` 第 82–84 行。

手册里给的 key 写法的一个例子：

> -r'amy@bitkeeper.com|man/man1/bk-terms.1|20020714011327|59990'

意思是：这是一个 key：用户@主机，文件路径，时间（20020714011327，按年月日时分秒读，是推算），最后一个数字。
来源：同上；存档 `B-56-bitkeeper-terms-man.txt` 第 69 行。

最后一个数字是什么，要看 SORTKEYS 笔记：

> Problem: we order the deltas in the table based on keys. If we have the same user/host/path/date then all that is left is the checksum for changesets. When we prune, the checksum can change and that can change the order we store things.

意思是：问题：我们根据 key 给表里的 delta 排序。如果 user/host/path/date 都相同，那么对 changeset 来说剩下的就只有校验和。当我们做裁剪（prune）时，校验和可能改变，这可能改变我们存放东西的顺序。
来源：BitKeeper 源码笔记 SORTKEYS，https://www.bitkeeper.org/src-notes/SORTKEYS.html；存档 `B-59-bitkeeper-sortkeys.txt` 第 12–15 行。

所以最后的数字是校验和，key 的前面是谁、在哪台机器、哪个路径、什么时候。这样的名字不需要一个中心来发号，只要每个人的用户名和主机名在世界上不重复，这是 BK 对 C6·版本名没人发号 的解法（这个对应是我做的，文档里没有这样说）。手册还写了 changeset 的修订号（形如 1.233）「会波动，但随时间稳定」，要不可变、唯一的引用就用 changeset key（`B-56-bitkeeper-terms-man.txt` 第 78–81 行，该处有断词连字符，没有整段引）。另有一种 `bk -R log -hr<rev> -nd:MD5KEY: ChangeSet` 写法，得到较短的 key（`B-56-bitkeeper-terms-man.txt` 第 84–88 行，手册说第二种较短、人读不了）。

Linus 自己对 BK 用哈希的说法有两处。2006 年，他说他提过的导出格式：

> My example export format was really a strange mixture of patches with parenthood information, where the history information was described with hashes (MD5 rather than SHA1, but that was just an implementation thing, and mostly because BK used MD5 sums).

意思是：我举的那个导出格式，其实是补丁加上亲子关系信息的一种奇怪的混合，其中历史信息是用哈希来描述的（用 MD5 而不是 SHA1，但那只是实现上的事，主要因为 BK 用 MD5 校验和）。
来源：Linus Torvalds，2006-05-05，git 邮件列表，Re: [ANNOUNCE] Git wiki，https://public-inbox.org/git/Pine.LNX.4.64.0605050944200.3622@g5.osdl.org/；存档 `B-55-linus-2006-05-05-git-list.txt` 第 29–32 行。

2025 年的说法在 §6.6（BK 用了 CRC 和 MD5，但没有用在所有东西上）。

### §6.5 更早的同类做法：Venti 和 Merkle 的论文

结论：用内容的哈希当块的名字、用哈希树把块组织起来，在 Git 之前已经有人写过：Venti（Bell Labs，FAST 2002）和 Merkle 的论文（1979 年投稿，1980 年也有一篇）。这次查到的当事人原话里，没有人把 Git 和它们连起来。唯一一条是 2005-04-10 一位列表读者给 Linus 指出 Venti，我没有找到 Linus 的回应。这里写的是「没有查到」，不是「没有影响」。

Venti 的摘要：

> In this system, a unique hash of a block's contents acts as the block identifier for read and write operations. This approach enforces a write-once policy, preventing accidental or malicious destruction of data.

意思是：在这个系统里，一个块的内容的唯一哈希，就充当读写操作所用的块标识符。这种做法强制执行「只写一次」的策略，防止数据被意外或恶意破坏。
来源：Sean Quinlan，Sean Dorward，Venti: a new approach to archival storage，FAST 2002（Proceedings pp. 89–102，Bell Labs, Lucent Technologies），https://www.usenix.org/legacy/publications/library/proceedings/fast02/quinlan/quinlan_html/index.html；存档 `B-49-venti-paper-html.txt` 第 12–15 行。

论文里对完整性的说明：

> When a block is retrieved, both the client and the server can compute the fingerprint of the data and compare it to the requested fingerprint.

意思是：取出一个块时，客户端和服务器都可以计算数据的指纹，并和被请求的指纹比较。
来源：同上；存档 `B-49-venti-paper-html.txt` 第 162–164 行。

论文对哈希树的来历，自己写了出处：

> On Venti, blocks are organized into more complex data structures by creating hash-trees, an idea originally proposed by Merkle [11] for an efficient digital signature scheme.

意思是：在 Venti 里，块通过建立哈希树被组织成更复杂的数据结构，这个想法最初是 Merkle 为一种高效的数字签名方案提出的。
来源：同上；存档 `B-49-venti-paper-html.txt` 第 703–705 行。

参考文献 [11] 是 Merkle 的 Protocols for public-key cryptosystems（IEEE Symposium on Security and Privacy，pp. 122–133，1980 年 4 月，同一存档第 841–843 行）。这篇 1980 年的文章我只有质量很差的 OCR 文本（`B-52-merkle-protocols1980-pdf.txt`），没有引。我打开读过的是 Merkle 的 A Certified Digital Signature，作者 2012 年在页首写明：1979 年投稿 CACM，修订稿 1979 年 11 月重投，最终在 Crypto 89 上发表，第 218 页（`B-51-merkle-certified1979-pdf.txt` 第 4–9 行）。它的摘要之后写着新方法叫 tree signature（第 105 行），第 6 节 Tree Authentication 里用一个函数的递归计算构成一棵二叉树，并写道：

> H(l,n,Y) will be referred to as the root of the authentication tree, or R.

意思是：H(l,n,Y) 将被称为认证树的根，记作 R。
来源：Ralph C. Merkle，A Certified Digital Signature（1979 年 12 月的修订稿，页脚日期 12/14/79），https://www.ralphmerkle.com/papers/Certified1979.pdf；存档 `B-51-merkle-certified1979-pdf.txt` 第 735–736 行（这一节标题是 Tree Authentication，第 626 行）。

先后次序是：Merkle 1979—1980，Venti 2002，Monotone 2003-04-06 首次发布，Git 2005-04-07 第一个提交。Monotone 自己的发布说明里出现过 merkle 这个词：0.15 版（2004-11-07）的说明里有一条是修复 merkle trie 同步代码里的错误（`B-48-monotone-NEWS-2005-12.txt` 第 565 行），0.17 版（2005-03-18）有一条是在内存里构建 merkle trie，让 netsync 启动快许多倍（`B-48-monotone-NEWS-2005-12.txt` 第 529–530 行）。从上下文看，它们讲的是同步（netsync）的代码，不是版本的命名；我没有查它们具体怎么用。

唯一指向 Venti 的是列表读者 Ralph Corderoy，他回复的是一封讨论 git 的邮件，那封邮件里 Christopher Li 说：git 像一个用户空间的版本文件系统，tree 对应目录，blob 对应文件，commit 描述版本历史。

> See the Venti filesystem in Bell Labs's Plan 9 OS. It too uses SHA-1.

意思是：参见 Bell Labs 的 Plan 9 操作系统里的 Venti 文件系统。它也用 SHA-1。
来源：Ralph Corderoy，2005-04-10（页面日期 Sun Apr 10 2005 - 06:50:27 EST），LKML，Re: more git updates..，https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0534.html；存档 `B-53-lkml-0504-1-0534-corderoy-venti.txt` 第 26 行。

其余查过的：Linus 在 2005-04-06 到 04-10 的帖子、2007 年的演讲转录、2015 年和 2025 年的访谈（`B-42-github-git-turns-20.txt`、`B-43-lf-10-years-of-git.txt`、`B-45-wikikernel-linustalk.txt`、`A-26-lf-2015-10-years-of-git.txt`），搜索 Venti、Merkle、Plan 9，保存的页面里都没有出现。Linus 2006 年列的三个来源里也没有它们（`B-55-linus-2006-05-05-git-list.txt` 第 89–125 行）。2005-04-20 git 邮件列表里，C. Scott Ananian 用过 merkle-tree 这个词，但那是在讨论他自己提议的分块哈希方案，不是在说 git 当时的命名：

> A merkle-tree (which I think you initially pointed me at) makes the hash of the internal nodes be a hash of the chunk's hashes; ie not a straight content hash.

意思是：merkle 树（我想是你最早给我指的这个）让内部节点的哈希，是各个块的哈希的哈希；也就是说，不是直接的内容哈希。
来源：C. Scott Ananian，2005-04-20（页面日期 2005-04-20 15:28:20），git 邮件列表，Re: WARNING! Object DB conversion，https://marc.info/?l=git&m=111401093118366&w=2；存档 `E-18-object-db-conversion.txt` 第 27–29 行。

结论只能这样写：当事人原话里把 Git 和 Venti、Merkle 连起来的，没有查到；Merkle 和 Venti 里的做法在时间上早于 Git，这是事实；Git 的设计者有没有受到它们的影响，这次的材料不能回答。

### §6.6 第一版 README 怎么讲对象库，哈希是为了什么

结论：第一版 README 讲哈希的用处有两个：任何一个对象都可以独立检查自己是否完整，以及有了一个 changeset 的名字就等于固定了整段历史。README 说信任不在 git 的范围内，git 只管内容的完整。2025 年 Linus 说 SHA-1 从来不是为了安全，而是为了发现损坏。这对应 C7·拿到的数据不可信。C6·版本名没人发号 这个理由，这几份材料里没有人说过；那是第二篇从没有服务器这个条件推出来的。

README 在介绍对象库时写：

> In particular, the consistency of an object can always be tested independently of the contents or the type of the object: all objects can be validated by verifying that (a) their hashes match the content of the file and (b) the object successfully inflates to a stream of bytes that forms a sequence of <ascii tag without space> + <space> + <ascii decimal size> + <byte\0> + <binary object data>.

意思是：特别是，一个对象的一致性总是可以独立于对象的内容和类型来检验：所有对象都可以通过验证来确认：(a) 它们的哈希与文件内容相符，(b) 这个对象能成功解压成一串字节，这串字节构成 <没有空格的 ascii 类型标签> + <空格> + <ascii 十进制长度> + <字节\0> + <二进制对象数据> 这样的序列。
来源：Linus Torvalds，README，随提交 e83c516331，2005-04-07T15:13:13-07:00，https://github.com/git/git/commit/e83c516331；存档 `O1-first-README.txt` 第 35–40 行。

「TRUST」一节写了哈希能保证什么、不能保证什么：

> First off, since everything is hashed with SHA1, you _can_ trust that an object is intact and has not been messed with by external sources. So the name of an object uniquely identifies a known state - just not a state that you may want to trust.

意思是：首先，因为一切都用 SHA1 做了哈希，你「可以」相信一个对象是完整的，没有被外部来源动过。所以一个对象的名字唯一地标识一个已知的状态，只是不一定是你想信任的那个状态。
来源：同上；存档 `O1-first-README.txt` 第 96–99 行。

关于一个 changeset 的名字：

> a single named changeset specifies uniquely a whole set of history, with full contents. You can't later fake any step of the way once you have the name of a changeset.

意思是：一个有名字的 changeset 唯一地确定一整段历史，连带全部内容。一旦你有了某个 changeset 的名字，之后就没法伪造这一路上的任何一步。
来源：同上；存档 `O1-first-README.txt` 第 102–105 行。

这两点对应 C7·拿到的数据不可信（接收的人自己重新算一遍就能核对）和 C2·版本要记来源 加上哈希的组合（父的名字写在里面，所以父不能被换掉）。第二篇 §6.2 的实验测的是这个能力：把一个对象文件改坏以后，`git fsck` 和走传输协议的克隆、拉取能发现；那一节也写明 README 的这两段话没有被逐句验证。

2005-04-08 19:14 的邮件里，Linus 说明这个格式为什么适合只按文件名取：

> [...] you can just grab files purely by filename (and verify that you got them right by running sha1sum on the resulting local copy). So think "wget".

意思是：[...] 你可以纯粹按文件名取文件（并在取下来的本地副本上跑 sha1sum 验证取对了没有）。所以想想「wget」。
来源：Linus Torvalds，2005-04-08（页面日期 Fri Apr 08 2005 - 19:14:25 EST），LKML，Re: Kernel SCM saga..，https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0291.html；存档 `B-22-lkml-0504-1-0291.txt` 第 58–60 行。

这里名字既是文件名，又是校验的依据，不需要服务器发号，也不需要服务器证明数据没被改，这和 C4·没有人人可写的服务器、C6·版本名没人发号 的要求是一致的（这个对应是我做的）；但他这里讲的用处是复制和校验，没有讲为什么不用递增的编号。

2005-04-09，他又说，他自己只依赖「SHA 相同则对象相同」这一个方向：

> while I depend on the fact that if the SHA of an object matches, the objects are the same, I generally try to avoid the reverse dependency. Why? Because if I end up changing the way I pack objects, and still want to work with old objects, I may end up in the situation that two identical objects could get different object names.

意思是：我依赖「如果一个对象的 SHA 相同，那这些对象就相同」这个事实，但我一般会尽量避免反过来的依赖。为什么？因为如果我最后改变了打包对象的方式，又还想用旧的对象，我可能会遇到这样的情况：两个相同的对象得到了不同的对象名。
来源：Linus Torvalds，2005-04-09（页面日期 Sat Apr 09 2005 - 11:16:01 EST），LKML，Re: Kernel SCM saga..（回复 Paul Jackson），https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0402.html；存档 `B-25-lkml-0504-1-0402.txt` 第 30–35 行。

这里他把「名字等于内容」只当成单向的：名字相同则内容相同，是 C7·拿到的数据不可信 要的；内容相同则名字相同，他不想锁死，因为他想到过将来换打包方式、甚至换成 SHA256（同一存档第 36–46 行）。第二篇 §8.1 的核心想法是把名字变成由内容算出来的哈希；Linus 这里只讲了一个方向，并写他不知道另一个方向的这一点有多大价值（第 36 行）。

2025 年，他回头说这个哈希的用处：

> SHA-1 hashes were never about the security. It was about finding corruption. Because we’d actually had some of that during the BitKeeper things, where BitKeeper used CRCs and MD5s, right, but didn’t use it for everything.

意思是：SHA-1 哈希从来不是为了安全。它是为了发现损坏。因为在 BitKeeper 的时候我们真遇到过一些这样的事，BitKeeper 用了 CRC 和 MD5，对，但没有把它们用在所有东西上。
来源：Linus Torvalds，访谈（采访人 Taylor Blau），GitHub Blog，页面标注发布 April 7, 2025、更新 June 12, 2025，https://github.blog/open-source/git/git-turns-20-a-qa-with-linus-torvalds/；存档 `B-42-github-git-turns-20.txt` 第 186–187 行。

接下来他说，所以他早期的设计之一，是一切都用一个很好的哈希保护（同一存档第 187 行）。这和 §4.4 里 McVoy 说的「有用户改动了 ChangeSet 文件」（C7·拿到的数据不可信），以及第二篇 §6.2 的 2003 年 11 月事件，是同一类问题；Linus 这里说的「BitKeeper 的时候真遇到过一些」具体指什么，他没有说，我没有查到。

## §7 转折三：最初几天定下对象库和 index

结论：Git 的第一个提交在 2005-04-07，有 11 个文件、1036 行 C 代码，已经有对象库和 index 两样东西，但还没有 HEAD、分支、标签和配置。我把这个提交编译出来跑了一遍，对象的存放格式和今天的 Git 一样，名字的算法不一样：2005 年按压缩后的字节算，今天按压缩前的内容算。两周之内，目录改名、HEAD 出现、合并用的编号放进 index、哈希改成压缩前算，这些都发生了。

这一节用到的日志都在 `logs/` 下，缩写 O1a、O2、O3 等对应的文件名在文末「用到的资料」里。日期按提交的作者日期和时区写；邮件日期按存档页面上显示的写。

### §7.1 2005-04-07：第一个提交里有什么

结论：第一个提交是 `e83c5163316f89bfbde7d9ab23ca2e25604af290`，作者和提交者都是 Linus Torvalds，时间 2005-04-07 15:13:13 -0700，说明是 `Initial revision of "git", the information manager from hell`。它有 11 个文件，共 1244 行，其中 C 源码和头文件 1036 行，编出 7 个程序。

数字和出处：

1. 提交信息：哈希、两个日期（都是 Thu Apr 7 15:13:13 2005 -0700）和说明在 `O1a-root.log` 第 14–23 行。
2. 11 个文件：Makefile 40 行、README 168 行、cache.h 93 行、cat-file.c 23 行、commit-tree.c 172 行、init-db.c 51 行、read-cache.c 259 行、read-tree.c 43 行、show-diff.c 81 行、update-cache.c 248 行、write-tree.c 66 行；合计 1244 行，其中 `.c` 和 `.h` 合计 1036 行（`O1a-root.log` 第 25–36 行、第 73–76 行；`O2-first-commit-build.log` 第 16–26 行的 `wc -l` 也是 1036）。
3. Makefile 里的程序清单是七个：update-cache、show-diff、init-db、write-tree、read-tree、commit-tree、cat-file（`O2-first-commit-build.log` 第 32 行）。
4. 这个仓库有 7 个没有父提交的根提交，其余 6 个是后来合进来的别的项目（gitk、apply 工具、git-gui 等），这个是其中日期最早的（`O1a-root.log` 第 6–14 行）。
5. 第二个提交 `8bc9a0c769` 在三分钟后（15:16:10），说明是 `Add copyright notices.`（`O1b-first60.log` 第 3 行）。

![第一个提交里的文件和行数](pics/04-shot-o2-files.svg)

从图上能看到解出来的 11 个文件和 `wc -l` 的合计 1036（`O2-first-commit-build.log` 第 3–25 行）。文件的修改时间都是 Apr 7 2005，这是 `git archive` 按提交时间写的。

第一个提交里的 README 对两样东西是这样说的：

> There are two object abstractions: the "object database", and the "current directory cache".

意思是：有两种对象抽象：「对象数据库」和「当前目录缓存」。
来源：Linus Torvalds，2005-04-07，第一个提交的 README，https://github.com/git/git/commit/e83c5163316f89bfbde7d9ab23ca2e25604af290；存档 `O1-first-README.txt` 第 19–20 行。

这两样就是第三篇里的对象库和 index（第三篇的第三样结构「引用」，第一个提交里没有，见 §7.3）。对象库对应 C7·拿到的数据不可信 和 C1·相邻版本大多相同，index 对应 C8·文件上万操作频繁；这些对应关系在 §7.4、§8 里分别展开。

### §7.2 把第一个提交编译出来

结论：第一个提交的源码在 2026 年的编译器下不能直接编译，要在 `make` 命令行上加四处设置才能通过；源码和 Makefile 一个字都没有改。我在实验虚拟机里编出来，以 root 账号运行，因为这个程序会把 Unix 账号的名字写进提交。

做法：从 Git 仓库里用 `git archive e83c5163…` 取出这一个提交的文件，放进空目录，再 `make`。环境是第二篇用的那台实验虚拟机（Ubuntu，aarch64，gcc 15，OpenSSL 3）（`O2-first-commit-build.log` 第 1–2、171、415 行；虚拟机和 gcc 版本的描述见该日志第 171 行的注释）。

四次尝试：

1. 原样 `make`，失败，退出码 2。update-cache.c 里调用 memcmp、strlen、memmove、memset、memcpy，但没有包含 `<string.h>`。gcc 15 默认按 gnu23 标准，把没有声明的函数调用当作错误（`O2-first-commit-build.log` 第 73、85、91、103、138、169–170 行）。2005 年的 C 语言默认允许这种写法，所以当时没问题。
2. 加 `-std=gnu89`（允许没有声明的函数），仍失败，两个原因：Makefile 里写的是 `LIBS= -lssl`，链接时找不到 `SHA1_Init`、`deflate`、`inflate`（新版 OpenSSL 把 SHA1 放在 libcrypto 里，zlib 要另加 `-lz`）；另外 `multiple definition of sha1_file_directory` 等四个变量（`O2-first-commit-build.log` 第 171–215 行）。
3. 把 `LIBS` 换成 `-lcrypto -lz`，链接符号都找到了，只剩 multiple definition（第 216–225 行）。原因：第一版 cache.h 在头文件里直接定义了 `sha1_file_directory`、`active_cache`、`active_nr`、`active_alloc` 四个全局变量（`O1g-followup-b.log` 第 136–138 行），每个 .c 文件包含它，就各有一份；gcc 10 起默认不再合并这种重复定义。
4. 再加 `-fcommon`（恢复合并），编译通过，退出码 0（第 226–405 行）。

最后用的命令：

```
make CFLAGS='-g -std=gnu89 -fcommon -Wno-deprecated-declarations' LIBS='-lcrypto -lz'
```

`-Wno-deprecated-declarations` 只是关掉 OpenSSL 3 对 `SHA1_*` 函数的弃用警告，不影响结果（第 151 行是这类警告）。编完把解出来的原文件和现在的目录做 `diff -r`（排除 `.o` 和七个程序），输出 `source-unchanged`（第 416–417 行）。

![四次尝试：前三次失败的原因](pics/04-shot-o2-attempts.svg)

从图上能看到第 2、3 次失败的链接信息和 `multiple definition`（`O2-first-commit-build.log` 第 216–225 行）。

![第四次编译通过，七个程序和源码未改的检查](pics/04-shot-o2-build-ok.svg)

从图上能看到七个可执行文件和 `source-unchanged`（`O2-first-commit-build.log` 第 405–417 行）。

下面的运行都用 root 账号，原因是：commit-tree 会去读当前 Unix 账号的信息填进提交里的作者（编译日志里能看到它读 `pw->pw_name`，第 387、391 行）。虚拟机里普通账号 lima 的账号信息里是一个真实姓名，不想写进文章，所以改用 root；提交里的身份因此是 `root <root@lima-git-lab>`（`O3-first-commit-run.log` 第 141 行；这一选择的记录在 `FACTS-origin-history.md` 第 56 行）。

### §7.3 跑一遍 2005 年 4 月 7 日的 Git

结论：用这七个程序，可以做出 blob、tree、commit 三种对象和一个 index，能做第二个提交，也能比较和读取 tree。程序之间靠你手动传名字：没有 HEAD，第二个提交的父提交要用 `-p` 手写。这一遍在虚拟机里 2026-11-22 05:37 UTC 跑，用的文件是 `hello.txt`（内容 `hello world`）和 `src/main.c`（49 字节）。

第 1 步 `init-db`：

![init-db 之后的目录](pics/04-shot-o3-init.svg)

`init-db` 打印 `defaulting to private storage area`，建出 `.dircache`，里面是 `objects` 目录和它下面 256 个两位十六进制名的子目录，一个文件也没有；`find .dircache -type d` 数出 258 个目录（`O3-first-commit-run.log` 第 9–42 行）。再运行一次，报 `unable to create .dircache: File exists`（第 43–45 行）。那句 `defaulting to private storage area` 是没有设环境变量 `SHA1_FILE_DIRECTORY` 时打印的：init-db.c 先读这个环境变量，没有设就用默认的 `.dircache/objects`，并打印这一句（`O1g-followup-b.log` 第 140–141 行、第 174–200 行）。源码里这一段前面有一句注释，说对象库可以由任意多个「分支」共用，这句注释在 §16.2 里引。

第 2 步 `update-cache hello.txt src/main.c`：

![update-cache 之后：两个对象文件和 index](pics/04-shot-o3-update-cache.svg)

执行前对象库里没有文件。执行后多出三个文件：`.dircache/index`（184 字节），两个对象文件，`bcaf36bf…`（28 字节，是 hello.txt）和 `73bbadfc…`（65 字节，是 src/main.c）（`O3-first-commit-run.log` 第 47–80 行）。此时还没有 tree，也没有 commit。这一刻对象库里已经有两个文件对象，目录对象和提交对象都还没有；index 里有两条记录。它对应第一篇 §2.5.1 那张表的时刻 2（add 完、没 commit）：内容已经进了对象库，index 记着它的名字，但还没有任何目录对象或提交指到它。今天的 `git add` 做完之后也是这个状态。

![index 文件的十六进制](pics/04-shot-o3-index-xxd.svg)

index 文件的前 4 个字节是 `43 52 49 44`，按字符读是 `CRID`；cache.h 里的签名是 `0x44495243`，注释写 `"DIRC"`，在小端机器上写进文件就成了 `CRID`（`O3-first-commit-run.log` 第 82 行；`O1g-followup-b.log` 第 99 行）。后面依次是版本 `01 00 00 00`、记录数 `02 00 00 00`、一个 20 字节的哈希。184 字节可以这样算：文件头 12 字节，加 20 字节哈希，加两条记录；每条记录按 `cache_entry_size` 的公式取 8 的整数倍，`hello.txt` 一条 72 字节，`src/main.c` 一条 80 字节，12 + 20 + 72 + 80 = 184（推算：公式在 `O1g-followup-b.log` 第 143 行，字段大小来自第 122–134 行）。

第 3、4 步 `write-tree` 和 `commit-tree`：

![write-tree 和 commit-tree](pics/04-shot-o3-write-commit.svg)

`write-tree` 打印 `6cd4b23f…`，对象库里多一个 88 字节的文件；`echo 'first commit' | commit-tree 6cd4b23f…` 在标准错误上打印 `Committing initial tree 6cd4b23f…`，打印 `e7d059f2…`，对象库里再多一个 130 字节的文件（`O3-first-commit-run.log` 第 95–119 行）。

第 5 步 `cat-file`（以及 `read-tree`）：

![cat-file 读 blob、tree、commit](pics/04-shot-o3-cat-file.svg)

第一版的 `cat-file` 把对象内容写进一个叫 `temp_git_file_XXXXXX` 的临时文件，再打印「文件名: 类型」，类型分别是 blob、tree、commit（`O3-first-commit-run.log` 第 126、131、138 行）；它改成直接写到标准输出，是第二天的提交 `bf0c6e839c`（2005-04-08 09:16:38 -0700，说明 `Make "cat-file" output the file contents to stdout.`，`O1b-first60.log` 第 5 行）。tree 的内容是两个条目接在一起：`100644 hello.txt`、一个空字节、20 个字节的名字，再是 `100644 src/main.c`、空字节、20 个字节（第 133–137 行）。commit 的内容是 `tree` 一行、`author` 一行、`committer` 一行、空行、说明；第一个提交没有 `parent` 行；日期写成 `Sun Nov 22 05:37:37 2026`，没有时区（第 140–145 行）。

第 6 步，改 hello.txt，再做第二个提交：

![第二个提交：show-diff、update-cache、write-tree、commit-tree -p](pics/04-shot-o3-second.svg)

`show-diff` 打印 hello.txt 的差异（`-hello world`、`+hello world, second line`），再列出 `hello.txt:  bcaf36bf…` 和 `src/main.c: ok`；之后 `update-cache hello.txt`，`write-tree` 得 `5ba68b77…`，`echo 'second commit' | commit-tree 5ba68b77… -p e7d059f2…` 得 `966bf523…`，它的内容里多了一行 `parent e7d059f2…`（`O3-first-commit-run.log` 第 180–216 行）。父提交 `e7d059f2…` 是我从上一步的输出里抄下来手写的。

第 7 步 `read-tree`：给它第一个 tree 或第二个 tree 的名字，它打印 tree 里的条目（`100644 hello.txt (bcaf36bf…)` 一类）；给它 commit 的名字，它报 `read-tree: expected a 'tree' node`，退出码 1（第 227–236 行）。这时的 `read-tree` 只打印，不改 index。它改成把 tree 读进 index，是 2005-04-09 12:11:25 -0700 的提交 `83adac3c57`，说明是 `Make "read-tree" read the tree into the current directory cache.`（`O1d2-events-1b.log` 第 22 行）。

我在另一个目录里把整套步骤又跑了一遍（`O3b-first-commit-run-2.log`）。两遍里 blob 和 tree 的名字完全相同（`bcaf36bf…`、`73bbadfc…`、`6cd4b23f…`、`5ba68b77…`），commit 的名字不同：第一遍是 `e7d059f2…`，第二遍是 `c6bee331…`，因为 commit 里写了时间，一遍是 05:37:37，另一遍是 05:37:56；index 文件也不同，因为里面有 ctime、mtime 和 inode（`O4-compare-runs.log` 第 82–89 行、第 108 行、第 141–142 行）。这说明 blob 和 tree 的名字只取决于内容，commit 的名字还取决于时间。

2005 年的七个程序，对应今天的哪条命令：

| 2005 年的程序 | 它做什么 | 今天对应的命令 |
|---|---|---|
| init-db | 建 `.dircache` 和 256 个子目录 | `git init` |
| update-cache | 把文件内容写成 blob，在 index 里更新这个路径的记录 | `git add`（底层是 `git update-index`） |
| show-diff | 比较 index 和工作目录，打印差异 | `git diff` |
| write-tree | 把 index 写成 tree 对象，打印名字 | `git write-tree` |
| commit-tree | 写 commit 对象，父提交用 `-p` 指定 | `git commit-tree`；`git commit` 在它前后做了更多步，见第一篇 §2.5.3 |
| read-tree | 第一版：打印 tree 的条目；04-09 起：读进 index | `git read-tree`；`git checkout` 在内部也会读 tree |
| cat-file | 取出对象内容并给出类型 | `git cat-file` |

表中「今天对应」一列是我对命令作用的对应，不是 Git 文档里的对照表；`git commit` 和 `git checkout` 那两句是第一篇、第三篇里已经展示过的行为，这里只指回去。

第一个提交里不存在的东西：

![没有 HEAD、refs、分支、标签、配置](pics/04-shot-o3-absent.svg)

1. 没有 HEAD，没有 refs，没有分支，没有标签，没有配置文件：`find` 找 `HEAD`、`refs`、`heads`、`tags`、`branches`、`config`，一个也没有（`O3-first-commit-run.log` 第 238–250 行）。仓库里 `git grep HEAD e83c5163` 也没有任何命中（`O1f-followup.log` 第 109–110 行）。
2. tree 是平的：两个条目里有一个叫 `src/main.c`，名字里带斜杠，没有 `src` 这个子目录对象（第 133–137 行）。
3. 父提交要手写：程序不会自己记住最新提交（第 251 行的说明）。

这几处缺口之后怎么补，见 §7.5 的表：HEAD 04-12 出现在脚本里，分支文件和子目录对象的细节不在这一篇。

第一版的 `struct cache_entry` 和第三篇里今天的 index 记录并排：

| 2005 年的字段（`O1g-followup-b.log` 第 122–134 行） | 今天第三篇里看到的字段（第三篇 §3.1） |
|---|---|
| `ctime`：`sec`、`nsec` 两个 32 位数 | `ctime: 秒:纳秒` |
| `mtime`：`sec`、`nsec` | `mtime: 秒:纳秒` |
| `st_dev`、`st_ino` | `dev`、`ino` |
| `st_mode` | 模式，如 `100644` |
| `st_uid`、`st_gid` | `uid`、`gid` |
| `st_size` | `size` |
| `sha1[20]` | 对象名 |
| `namelen`（16 位）加 `name` | 路径；另有 `flags`（第三篇输出里是 0） |
| 没有编号，04-15 才加（见 §8.5） | 记录里的编号 0 到 3 |
| 文件头 `signature`（`DIRC`）、`version`（1）、`entries`、20 字节 `sha1` | 文件头 `DIRC`、版本 2、记录数；校验值那一块第三篇的日志没有单独打印 |
| 没有扩展区 | TREE 扩展 |

左列「没有扩展区」的依据是 cache.h 里只有 `cache_header` 和 `cache_entry` 两种结构（`O1g-followup-b.log` 第 99–134 行）；文件头里的 `sha1` 是怎么算的：update-cache.c 先把头（到 `sha1` 字段之前）和每条记录依次放进 SHA1，最后把结果写回头里（编译警告里引出了这几行，`O2-first-commit-build.log` 第 151–165 行）。

从这张表能看到：大小和各种时间那几项（ctime、mtime、dev、ino、mode、uid、gid、size）在 2005 年的第一版里就都有了，今天的记录里还是这些。后来多出来的是编号、扩展区和版本号。

### §7.4 和今天的 Git 比：对象的格式一样，名字的算法不一样

结论：2005 年的对象文件，和今天的 Git 一样，是 zlib 压缩后的 `类型 大小\0 内容`；今天的 `git cat-file` 能读它们。名字不一样：2005 年的名字是压缩后文件的 SHA-1，今天的名字是压缩前 `类型 大小\0 内容` 的 SHA-1，所以今天的 `git fsck` 对每个 2005 年的对象都报 hash-path mismatch。这个差别 2005-04-20 被改掉了（§7.5）。

README 里写得很明白：

> The SHA1 hash is always the hash of the _compressed_ object, not the original one.

意思是：SHA1 哈希永远是压缩后的对象的哈希，不是原始对象的哈希。
来源：Linus Torvalds，2005-04-07，第一个提交的 README，https://github.com/git/git/commit/e83c5163316f89bfbde7d9ab23ca2e25604af290；存档 `O1-first-README.txt` 第 32–33 行。

实测：

![名字等于存放的文件的 SHA-1](pics/04-shot-o3-hash.svg)

hello.txt 的对象文件占 28 字节，对它整个文件做 `sha1sum`，结果是 `bcaf36bf…`，正好是文件名；解压后是 20 字节，内容是 `blob 12\0hello world\n`，对这 20 字节算 SHA-1，得 `3b18e512…`；今天的 Git 2.53.0 里 `printf 'hello world\n' | git hash-object --stdin` 也是 `3b18e512…`（`O3-first-commit-run.log` 第 253–272 行）。也就是说今天的名字就是对解压后的字节算出来的。这个解压后的头 `blob 12\0` 和 README 里写的格式一致：标签、空格、十进制大小、一个空字节、数据（`O1-first-README.txt` 第 39–40 行）。

![让今天的 git 读 2005 年的对象库](pics/04-shot-o3-modern.svg)

直接让今天的 git 把 `.dircache` 当仓库，不行：`GIT_DIR=.dircache git status` 报 `not a git repository`（`O3-first-commit-run.log` 第 276–281 行）。在一个新的空仓库里，把对象目录指向 2005 年的 `.dircache/objects`，今天的 `git cat-file -t` 能读出 `bcaf36bf…` 是 blob、`6cd4b23f…` 是 tree、`e7d059f2…` 是 commit（第 282–291 行）。再跑 `git fsck --full`，七个对象都报 `hash-path mismatch`：按内容重新算出的名字（如 `3b18e512…`）和它所在的路径（`bc/af36bf…`）对不上（第 292–299 行）。我的理解是，按文件路径取对象时今天的 git 不重算名字，所以能读出类型，`fsck` 重算，所以报错；这是从两条输出推出来的，我没有读它的源码。

![2005 年的对象库里的全部对象](pics/04-shot-o3-objects.svg)

最后把 2005 年的 tree 和 commit 解压看：tree 是 `tree 75\0` 加两个条目；commit 是 `commit 177\0` 加文本；它们的头也是 `类型 大小\0`（`O3-first-commit-run.log` 第 303–325 行）。

![第一个提交和今天的 Git：哪些一样，哪些不一样](pics/04-first-vs-today.svg)

从图上能看到左边一样的部分和右边不一样的部分。文字版如下：

| 一样的 | 不一样的 |
|---|---|
| 对象存成 `objects/前两位/后 38 位` 一个文件，文件名是名字 | 名字的算法：2005 年算压缩后的文件，今天算压缩前的内容 |
| 文件内容经 zlib 压缩，解开是 `类型 大小\0 内容` | 2005 年的 commit 日期写成 `Sun Nov 22 05:37:37 2026` 这样，没有时区 |
| 三种对象：blob、tree、commit | index 的文件头、版本号、有没有扩展区（§7.3 的表） |
| 同样的内容得到同样的名字（blob 和 tree 在两遍运行里一样） | 没有 HEAD、引用、分支、标签、配置；tree 是平的；父提交手写 |
| 今天的 `git cat-file -t` 读得出 2005 年的对象类型 | 今天的 `git fsck` 认为每个 2005 年的对象名字不对 |

### §7.5 之后两周改了什么

结论：2005-04-07 到 04-20 这两周里，目录名改成 `.git`，脚本里开始写 `.git/HEAD`，合并用的编号进了 index，内核仓库开始用 git，Linus 自己做出第一次真合并，哈希改成对压缩前的内容算。2005-04-20 的 Linux 2.6.12-rc3 是第一个完全用 git 做出来的内核发布版。

下表每一行后面是出处；提交日期是作者日期，邮件日期是存档页面上的日期。

| 日期 | 发生了什么 | 出处 |
|---|---|---|
| 04-07 | 第一个提交 `e83c516331`，15:13:13 -0700 | `O1a-root.log` 第 14–23 行 |
| 04-08 | 在列表上看到第一批 tarball：02:36:26 有人发针对 `git-0.02/Makefile` 的补丁；19:28:21 Linus 写 `I'll make a tar-file (git-0.03)` | `C-121-lkml-holtmann-0408-git-0.02-patch.txt` 第 27 行；`C-108-lkml-linus-0408-git-0.03-tarfile.txt` 第 55 行 |
| 04-11 | `.dircache` 改名 `.git`，提交 `4bb04f2190`，15:47:57 -0700；04-10 18:35 Petr Baudis 先提议 | `O1d1-events-1.log` 第 32–40 行；`C-103-lkml-baudis-0410-dircache-name-awful.txt` 第 81–83 行 |
| 04-12 | 脚本开始写 `.git/HEAD`：提交 `853916ff7f`，01:40:20 -0700 | `O1f-followup.log` 第 117–135 行 |
| 04-13 | git 的话题改去自己的邮件列表，13:22:40 | `C-107-lkml-linus-0413-git-mailing-list.txt` 第 49–55 行 |
| 04-15 | index 记录里加合并用的编号：`95fd5bf82a`（22:51:44 -0700）、`d99082e0e3`（22:53:45） | `O1d2-events-1b.log` 第 38–66 行；细节见 §8.5 |
| 04-16 | 内核仓库的第一个提交 `1da177e4c3`，15:20:36 -0700 | `O1e-kernel.log` 第 2–16 行 |
| 04-17 | 内核仓库第一次真合并 `a4e884a311`，14:47:24 -0700；详情在 §10 | `O1f-followup.log` 第 3–15 行 |
| 04-18 | git 自己仓库里第一个有两个父提交的提交 `b51ad43140`，12:12:00 -0700，说明 `Merge the new object model thing from Daniel Barkalow` | `O1f-followup.log` 第 138–146 行 |
| 04-20 | 哈希改成对压缩前的内容算：`d98b46f8d9`，01:10:46 -0700 | `O1d1-events-1.log` 第 124–134 行 |
| 04-20 | Linux 2.6.12-rc3 发布，页面时间 19:59:15 | `C-112-lkml-linus-0420-2.6.12-rc3.txt` 第 27–31 行 |
| 04-29 | 所有命令加 `git-` 前缀（Linus 的原话由 Nicolas Pitre 在 04-30 14:24:45 的邮件里引用，提到「周五 04-29」） | `C-22-marc-pitre-big-git-command-renaming-0430.txt` 第 16–20 行 |

四件事的原话和出处：

1. 04-11 改名。提交 `4bb04f2190` 的说明：

> I started out calling the tool "dircache". That's clearly moronic.

意思是：我一开始把这个工具叫 "dircache"。这显然很蠢。
来源：Linus Torvalds，2005-04-11，提交说明，https://github.com/git/git/commit/4bb04f2190d526f8917663f0be62d8026e1ed100；存档 `O1d1-events-1.log` 第 38–40 行。

这次改了 6 个文件，12 行增、12 行删（`O1d1-events-1.log` 第 42–48 行的统计）。Petr Baudis 04-10 的提议只写了一句「我觉得目录名很难听，.git 怎么样」（`C-103…` 第 81–83 行）；Linus 对这个提议的回复，我没有查到，只知道名字在 04-10 到 04-12 之间变了。

2. 04-12 HEAD。第一个提交里没有任何地方存「最新提交的名字」。04-08 的邮件里 Linus 自己的做法是把它放在一个文件里：`cat-file -t `cat .dircache/HEAD `` （`C-90-lkml-linus-0408-cat-file-commit-dircache.txt` 第 59 行）。04-12 的提交 `853916ff7f` 说明是 `Add "applypatch" and "dotest" scripts to tie it all together.`，脚本里这两行：

```
commit=$(commit-tree $tree -p $(cat .git/HEAD) < .dotest/final-commit) || exit 1
echo $commit > .git/HEAD
```

第一行用 `.git/HEAD` 里的名字当父提交做新提交，第二行把新提交的名字写回 `.git/HEAD`。出处：Linus Torvalds，2005-04-12，脚本 applypatch，提交 `853916ff7f`，https://github.com/git/git/commit/853916ff7f1a5b34bd2728fe81059e6270bac134 ；`O1f-followup.log` 第 134–135 行（日志里每行开头的行号和 `+` 是 `grep -n` 加的）。

这两行就是 HEAD 的最早形态：一个文件，里面是一个提交的名字，脚本读它、写它。

3. 04-16 内核仓库。第一个提交 `1da177e4c3`，说明里说不导入完整的 BitKeeper 历史：

> Initial git repository build. I'm not bothering with the full history, even though we have it.

意思是：这是最初的 git 仓库。我不去管完整的历史，虽然我们有这份历史。
来源：Linus Torvalds，2005-04-16，内核仓库的提交说明（Linux-2.6.12-rc2），https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/commit/?id=1da177e4c3f41524e886b7f1b8a0c1fc7321cac2 ；存档 `O1e-kernel.log` 第 10–11 行。

这个提交是从虚拟机里那份内核仓库取的，说明里还写了完整历史「放进 git 大约 3.2GB」（第 12–13 行）。同一天 Thomas Gleixner 在列表上说他把完整内核历史导出来了，约 50 万个对象、3.2 GiB（`C-04-marc-gleixner-bk-git-export-0416.txt` 第 18–20 行，页面日期 2005-04-16 14:57:45）。

4. 04-20 哈希。提交说明只有两句，一句是标题 `Do SHA1 hash _before_ compression.`，另一句说同时加了一个 `convert-cache` 程序把旧格式转成新格式（`O1d1-events-1.log` 第 132–135 行）。Linus 同一天（页面 `Wed, 20 Apr 2005 02:08:26 -0700`）在列表上写：

> I converted my git archives (kernel and git itself) to do the SHA1 hash _before_ the compression phase.

意思是：我把我的 git 仓库（内核和 git 自己的）转成了在压缩之前算 SHA1 哈希。
来源：Linus Torvalds，2005-04-20，git 邮件列表，https://public-inbox.org/git/Pine.LNX.4.58.0504200144260.6467@ppc970.osdl.org/raw；存档 `C-60-pi-linus-object-db-conversion-0420.txt` 第 49–50 行。

> So I'll just have to publically admit that everybody who complained about that particular design decision was right. Oh, well.

意思是：所以我只好公开承认，所有抱怨这个设计决定的人都是对的。唉，算了。
来源：Linus Torvalds，2005-04-20，git 邮件列表，https://public-inbox.org/git/Pine.LNX.4.58.0504200144260.6467@ppc970.osdl.org/raw；存档 `C-60-pi-linus-object-db-conversion-0420.txt` 第 52–53 行。

抱怨的人是谁、他们是哪封邮件抱怨的，我没有查到；Linus 为什么改，除了这句话，没有查到更多原话。04-09 他有一封邮件说自己希望只依赖「名字相同则内容相同」，尽量避免反过来依赖（`C-97-lkml-linus-0409-sha-reverse-dependency.txt` 第 57–67 行；他自己在第 69 行说不知道这一点有多站得住），这是改之前他自己的想法，不是改的理由。

规模变化（取 2005-04-20、07-27、12-21 当日 00:00 UTC 之前最近的提交，沿 HEAD；文件数是那个提交里所有文件，行数只数 `.c` 和 `.h`）：

| 日期 | 取的提交 | 提交数 | 文件数 | C 代码行数 |
|---|---|---|---|---|
| 2005-04-07 | `e83c516331`（第一个提交） | 1 | 11 | 1036 |
| 2005-04-20 | `b96afa59eb`（04-19） | 154 | 37 | 3973 |
| 2005-07-27 | `2bbcddee87`（07-26） | 1227 | 281 | 22185 |
| 2005-12-21 | `4b3511b0f8`（12-20，不是 1.0.0 那个提交） | 2863 | 433 | 34033 |

来源：`O1f-followup.log` 第 164–189 行；第一行来自 `O1a-root.log`。

### §7.6 他当时怎么说这个东西

结论：Linus 在头几天的邮件里把 git 说成一个「内容寻址的文件系统」，不是 SCM（版本管理系统），说它「不合并」。他强调的性能是：改动小的操作，耗时只和改动的大小有关，和仓库有多大无关。这对应 C1·相邻版本大多相同 和 C8·文件上万操作频繁。Petr Baudis 在这之上做了一套给人用的脚本，后来叫 Cogito。

2005-04-07 的第一封公开邮件（页面时间 Thu Apr 07 2005 23:41:58）：

> Never mind merging. It's not an SCM, it's a distribution and archival mechanism. I bet you could make a reasonable SCM on top of it, though.

意思是：先别管合并。它不是 SCM，是一种分发和存档的机制。不过我敢说你可以在它上面做一个像样的 SCM。
来源：Linus Torvalds，2005-04-07，LKML，https://lkml.iu.edu/hypermail/linux/kernel/0504.0/2022.html；存档 `C-02-lkml-linus-0407-sparse-git-challenge.txt` 第 75–77 行。

> Another way of looking at it is to say that it's really a content- addressable filesystem, used to track directory trees.

意思是：另一种看法是，它其实是一个内容寻址的文件系统，用来跟踪目录树。
来源：Linus Torvalds，2005-04-07，LKML，https://lkml.iu.edu/hypermail/linux/kernel/0504.0/2022.html；存档 `C-02-lkml-linus-0407-sparse-git-challenge.txt` 第 79–81 行。

04-08 他又说了一次：

> That, btw, is kind of the design. "git" really doesn't care about things like merges. You can use _any_ SCM to do a merge. What "git" does is track directory state (and how you got to that state), and nothing else. It doesn't merge, it doesn't really do a whole lot of _anything_.

意思是：顺便说，这就是设计。git 真的不关心合并之类的事。你可以用任何 SCM 来合并。git 做的是跟踪目录的状态（以及怎么走到这个状态的），别的都不做。它不合并，也没做多少事。
来源：Linus Torvalds，2005-04-08，LKML，https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0157.html；存档 `C-90-lkml-linus-0408-cat-file-commit-dircache.txt` 第 123–129 行。

这句话和 §8.5、§10 要说的事放在一起读：两周后 index 和合并就连在一起了。

写了多久（同日 04-08）：

> "git" is really trivial, written in four days. Most of that was not actually spent coding, but thinking about the data structures.

意思是：git 其实很简单，写了四天。大部分时间不是在写代码，而是在想数据结构。
来源：Linus Torvalds，2005-04-08，LKML，https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0190.html；存档 `C-95-lkml-linus-0408-four-days.txt` 第 61–63 行。

他这几天公布的数字（都是在内核源码树上，当时约 17000 个文件）：

1. show-diff 约 0.15 秒（04-08 `C-117-lkml-linus-0408-show-diff-015s.txt` 第 31–33 行；04-09 又测，`C-99-lkml-linus-0409-kernel-numbers.txt` 第 73 行，他说这是那些 `stat` 调用的时间）。
2. 第一次入库（压缩和算哈希都包括在内）约 1 分 35 秒；两次提交之间 tree 的比较 0.05 秒（04-09，`C-99…` 第 61–69 行）。
3. 「打补丁加提交」在内核上不到一秒，其中 0.75 秒花在 tree 文件比较大上（`C-99…` 第 99–103 行）。
4. 199 个内核版本（一个 2.6.12-rc2 加 198 个补丁）整个 `.git` 目录 111MB，198 个完整的新内核只让仓库多了 9MB（04-12，`C-105-lkml-linus-0412-commit-401-bytes.txt` 第 133–137 行）。

他用来概括的话：

> THAT is what git is good at. It optimized for the "not a lot of changes" things, and pretty much all the operations are O(n) in the "size of change", not in "size of repo".

意思是：这就是 git 擅长的事。它为「改动不多」的情形做了优化，几乎所有操作的耗时都和「改动的大小」成正比，不和「仓库的大小」成正比。
来源：Linus Torvalds，2005-04-08，LKML，https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0212.html；存档 `C-92-lkml-linus-0408-index-file-stat.txt` 第 123–127 行。

对应第二篇的硬条件：「改动不多」就是 C1·相邻版本大多相同，199 个版本只多 9MB 是它的直接结果；「内核 17000 个文件仍然 0.15 秒」就是 C8·文件上万操作频繁，这一点在 §8.3 讲 index 为什么快时展开。同一封 04-09 邮件里他自己指出了一个代价：每个提交几乎都要写一个全新的 tree 文件，内核的 tree 解压后 950,874 字节，压缩后 462,546 字节，「每个提交半兆开销」，他写「我大概得改格式」（`C-99…` 第 105–119 行）。这就是第一版平的 tree 的代价；README 在 2005-04-17 的提交 `6ad6d3d36c` 里改成讲「分层的 tree 对象」（`O1f-followup.log` 第 113 行的标题）。2005-04-09 Linus 在邮件里说已经改成每个 tree 文件只记一个目录（原话在 §6.2）；对应的是哪个提交，没有查。

Petr Baudis 和 git-pasky：

1. 04-10 11:28:34 他发出 git-pasky-0.1，自己的描述是：

> so I "released" git-pasky-0.1, my set of patches and scripts upon Linus' git, aimed at human usability and to an extent a SCM-like usage.

意思是：我「发布」了 git-pasky-0.1，是我在 Linus 的 git 之上的一套补丁和脚本，目标是让人好用，并在一定程度上像 SCM 那样用。
来源：Petr Baudis，2005-04-10，LKML，https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0565.html；存档 `C-101-lkml-baudis-0410-git-pasky-0.1.txt` 第 27–29 行。

2. 同一天 21:00:16 是 0.2，04-11 08:59:36 是 0.3（`C-119-lkml-index-0504.1.txt` 第 1322、1378、1388 行，只看了列表索引的标题和时间，没有打开 0.2 和 0.3 的正文）。
3. 他在 0.1 的邮件里自己测了内核：把 patch-2.6.7 提交到 2.6.6 内核上再 diff，`real 5m37.434s`，他说「看起来相当糟」（原文 `pretty horrible`，`C-101…` 第 71–81 行）。
4. 04-14 有人在列表上提议给建在 git 之上的 SCM 起名叫 Cogito（`C-10-marc-naming-the-scm-0414.txt` 第 34 行，提议者 Steven Cole，被 Peter Williams 引用）；04-16 Petr 问是否改名，Linus 答「我很乐意它继续叫 git」（`C-43-marc-write-tree-pasky-0.4-cogito-0416.txt` 第 22–29 行，这是 Petr 引用 Linus 的话）。
5. 04-24 Petr 写，改名的理由之一是把「git 命名空间」让给 git 自己的程序（`C-42-marc-baudis-humble-request-cogito-0424.txt` 第 23–24 行）。Cogito 正式改名的公告邮件，我没有找到。

所以 2005 年 4 月的 Git 有两层：Linus 的底层程序（对象库、index），和 Petr 的脚本（给人用）。第一层就是 §7.3 跑过的那七个程序。

## §8 来历二：index 是怎么来的

结论：index 这个文件在第一个提交里就有，路径是 `.dircache/index`，文档里叫「current directory cache」。按 Linus 2006 年自己的说法，他的计划里先有这个缓存，对象库是为它做后备存储设计的。它从第一天起就不只是缓存：第一版 README 就说它可以放真实信息，是「向一个提交推进的工作」。2005 年 4 月它又被用来放合并要用的编号，Linus 本人在 04-19 把它的三个用途说全了：暂存区、合并区、缓存。「index」这个词作为命令名和文档用语，2005 年 9 月才取代「cache」；「staging area」这个叫法 2005 年 4 月就有人用，2008 年才出了对应的命令。

### §8.1 Linus 2006 年自己的说法：先有 index，对象库是给它做后备的

结论：2006-05-05，Linus 在 git 邮件列表上回顾 git 的来源，说他在发现 Monotone 之前，打算用「补丁加父子关系」的列表做后备方案，其中有一个「cache」单独记着树的当前状态，「我当时已经在做 git 的 index 文件」。他说 index 来自「一系列补丁」这个模型，后来成了合并的中心，而对象库「在很大程度上只是给这个 cache 做后备存储」。这是他一年后的回忆，不是 2005 年的文字，下面逐条列出。

这封邮件是回复 Petr Baudis 在「Git wiki」线程里说「Git 和 Monotone 比和别的版本管理系统都近」的那一句（页面日期 Fri, 5 May 2006 10:48:38 -0700）。他先讲背景：BitKeeper 之前，他在帮 Larry McVoy 和 Andrew Tridgell 找折中办法，试过提出一个「补丁加父子信息」的通用导出格式，没成（`B-55-linus-2006-05-05-git-list.txt` 第 16–50 行）。BitKeeper 不能用了之后，他想用这种「补丁加父子关系」的表示来维护自己的树，同时去看别的方案，「所以那是我的后备方案：要是没有现成的东西能用，我宁可回到补丁列表，也不用 CVS」（第 47–56 行，意思是我概括的）。

接着讲 cache 的由来。只记补丁的话，不能每次从头把补丁走一遍来重建树，所以他计划再放一个「cache」，把树的当前状态和工作目录分开记，这样随时有「工作目录」和「到目前为止补丁的结果」两份，他就能做习惯的 `bk diff`，看上一个状态和现在工作目录的差别（第 57–64 行）。然后：

> In other words, I was already working on the git "index" file. And I was planning to just have a patch-based system behind it, with a hashed history. Kind of "quilt with history and an index to speed things up".

意思是：换句话说，我当时已经在做 git 的 "index" 文件。我打算在它后面只放一个基于补丁的系统，带哈希的历史。有点像「带历史、再加一个 index 来提速的 quilt」。
来源：Linus Torvalds，2006-05-05，git 邮件列表，https://public-inbox.org/git/Pine.LNX.4.64.0605050944200.3622@g5.osdl.org/；存档 `B-55-linus-2006-05-05-git-list.txt` 第 65–67 行。

他还写了那时 index 后面是什么：index 由整份文件备份（都藏在 `.dircache` 目录里），补丁序列平时根本不会被用到；`commit` 是拿当前工作目录和上一个「影子树」生成一个新补丁，更新影子树，再往历史列表里加一项（第 68–73 行）。然后他发现了 Monotone（第 74 行），Monotone 太慢，但他喜欢它「用 SHA1 给对象命名」的做法（第 75–87 行）。

谈 git 的「三个来源」时，他把 index 单独算在「一系列补丁」这个来源上：

> The other parent was the stupid "series of patches" model, which was what really resulted in the "index" thing. [...]

意思是：另一个来源是那个愚蠢的「一系列补丁」模型，它真正导致了 "index" 这个东西。[...]
来源：Linus Torvalds，2006-05-05，git 邮件列表，https://public-inbox.org/git/Pine.LNX.4.64.0605050944200.3622@g5.osdl.org/；存档 `B-55-linus-2006-05-05-git-list.txt` 第 101–102 行。

后面他承认「大家不一定喜欢 index」，但它是 git 历史里相当核心的一部分（第 102–107 行）。关于合并：

> The index also ended up being central to how we did merges - even if some day we may end up doing more of that on a pure tree level (ie the current git-merge-tree model), I think the way we ended up doing merges owes a lot to the index as a staging area.

意思是：index 最后也成了我们做合并的中心——即使将来我们可能更多地在纯 tree 的层面上做合并（也就是现在的 git-merge-tree 模型），我认为我们最终做合并的方式很大程度上要归功于作为暂存区的 index。
来源：Linus Torvalds，2006-05-05，git 邮件列表，https://public-inbox.org/git/Pine.LNX.4.64.0605050944200.3622@g5.osdl.org/；存档 `B-55-linus-2006-05-05-git-list.txt` 第 108–111 行。

关于名字，他在括号里补了一句：index 历史上叫 cache，因为它来自「缓存」补丁序列最上面那个提交的状态；目录也不叫 `.git`，叫 `.dircache`，也是因为整件事都是缓存上一个提交的目录布局（第 112–117 行）。对象库的位置，他是这样说的：

> It largely was designed really just to be the "backing store" for the "cache", and to not be _that_ important. [...]

意思是：它（对象库）在很大程度上只是被设计成给那个 "cache" 做 "后备存储" 的，并且没有打算让它那么重要。[...]
来源：Linus Torvalds，2006-05-05，git 邮件列表，https://public-inbox.org/git/Pine.LNX.4.64.0605050944200.3622@g5.osdl.org/；存档 `B-55-linus-2006-05-05-git-list.txt` 第 120–121 行。

这句话的前一句（第 118–120 行）说的是 Monotone 提供的「一切都是按 SHA1 命名的对象」这个模型，「它」指这个对象库。他接着说，这也解释了为什么一开始没怎么担心磁盘占用：对象库当时不是最重要的部分，他设想把旧对象挪到某种「备份存储」里（第 121–125 行）。

两点说明：

1. 这是 2006 年写的回忆。2005-04-07 的 README 把「对象库」写在前面，cache 写在后面，并且有一段专讲对象库的格式（`O1-first-README.txt` 第 19–23 行）；它没有说哪个先设计。两份材料说的顺序不同，我没有 2005 年的材料能判断设计时谁先谁后。
2. 04-08 的邮件里他提到自己用了两天写「后备系统」，以免没有别的方案时「被坑」（`C-115-lkml-linus-0408-bk-tree-ask.txt` 第 47–49 行），和这里的「后备方案」是同一个词，但邮件没有说后备方案是什么样子。

关于 Monotone 和对象命名，这封邮件还有很多内容，那部分在 §6，这里只取和 index 有关的。

### §8.2 第一版 README：它叫 current directory cache，文件名从第一天就是 index

结论：第一版 README 说「current directory cache」是一个二进制文件，按名字排序的数组，存名字、日期、权限和 blob 对象；它只做两件事（能还原状态、能快速找出不一致），但括号里又说它可以放真实信息，是向一个提交推进的「工作进度」。文件名写成 `.dircache/index`。

README 第 125–168 行的内容：

1. 标题行是 `Current Directory Cache (".dircache/index")`（第 125 行）。
2. 它是一个简单的二进制文件，里面是一个按名字排序的数组，把名字、日期、权限、内容（blob 对象）放在一起；名字在任何时刻都是唯一的（第 127–133 行）。
3. 它不需要和当前目录一致，但有两个重要性质（第 135–137 行）：
   - (a) 能重新生成它缓存的完整状态；并且从 cache 到 tree 对象有一个明确的、一对一的映射，不看别的数据就能生成这个 tree（第 139–148 行）；
   - (b) 有高效的办法找出缓存的状态（「等着被实体化的 tree 对象」）和当前状态之间的不一致（第 153–155 行）。

> Those are the two ONLY things that the directory cache does.  It's a cache, and the normal operation is to re-generate it completely from a [...]

意思是：这就是目录缓存做的仅有的两件事。它是一个缓存，正常的操作是从一个已知的 tree 对象把它完整地重新生成，[...]
来源：Linus Torvalds，2005-04-07，第一个提交的 README，https://github.com/git/git/commit/e83c5163316f89bfbde7d9ab23ca2e25604af290；存档 `O1-first-README.txt` 第 157–158 行。

然后是括号里的一段：

> that has not yet been instantiated.  So they do have meaning and usage outside of caching - in one sense you can think of the current directory cache as being the "work in progress" towards a tree commit).

意思是：那个还没有被实体化的 tree。所以它们在缓存之外也有意义和用途——从某种意义上，可以把当前目录缓存看成是向一个 tree 提交推进的「工作进度」。
来源：Linus Torvalds，2005-04-07，第一个提交的 README，https://github.com/git/git/commit/e83c5163316f89bfbde7d9ab23ca2e25604af290；存档 `O1-first-README.txt` 第 166–168 行。

这段的前半句在第 164–165 行：目录缓存也可以放真实信息，特别是一个还没有实体化的中间 tree 的表示。所以第一版 README 里，index 有两面：一面是缓存（两件事），另一面是下一个提交的草稿。这两面各对应一个后来的用途：缓存对应 §8.3 的提速，草稿对应 §8.4 的「暂存区」。名字上，`.dircache/index` 这个路径从第一天就有（§7.3 里 `update-cache` 产生的文件就是它）。

### §8.3 2005-04-08：它为什么让操作快

结论：Linus 在 04-08 到 04-09 的邮件里解释，index 让没有改动的文件完全不用碰：没有改动时，`show-diff` 只读 index 文件，再对被跟踪的文件各做一次 `stat`，别的什么都不读。这样操作的耗时只取决于改动的大小。这一点对应 C8·文件上万操作频繁。

背景：04-08 有人拿数据库（SQLite）和文件系统来比，质疑 git 的做法；Linus 一连几封邮件解释（存档 `C-117-lkml-linus-0408-show-diff-015s.txt`、`C-91-lkml-linus-0408-content-addressable-fs.txt`、`C-92-lkml-linus-0408-index-file-stat.txt`、`C-93-lkml-linus-0408-index-stat-info.txt`、`C-94-lkml-linus-0408-inode-in-index-file.txt`）。其中 13:46:53 的这封讲得最直接：

> For example, if you don't have any changes in your tree, there is exactly _one_ file that a "show-diff" will read: the .dircache/index file. That's it. After that, it will "stat()" exactly the files you are tracking, and nothing more. [...]

意思是：比如，如果你的树里没有任何改动，`show-diff` 会读的文件正好是一个：`.dircache/index` 文件。仅此而已。之后它只对你跟踪的那些文件做 `stat()`，别的什么都不做。[...]
来源：Linus Torvalds，2005-04-08，LKML，https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0212.html；存档 `C-92-lkml-linus-0408-index-file-stat.txt` 第 77–83 行。

> The fact is, when tracking the 17,000 files in the kernel directory, most of them are never actually changed. They literally are "free". [...]

意思是：事实是，跟踪内核目录里这 17000 个文件时，其中大部分从来没有改过。它们字面上就是「免费」的。[...]
来源：Linus Torvalds，2005-04-08，LKML，https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0212.html；存档 `C-92-lkml-linus-0408-index-file-stat.txt` 第 107–109 行。

下面说 index 里为什么存那么多 `stat` 信息。第一版的结构 `cache_entry` 里有 ctime、mtime（各是秒和纳秒）、dev、ino、mode、uid、gid、size，再加 20 字节名字和名字长度（`O1g-followup-b.log` 第 122–134 行）。头文件里的注释说，这些字段只记低 32 位：

> dev/ino/uid/gid/size are also just tracked to the low 32 bits Again - this is just a (very strong in practice) heuristic that the inode hasn't changed.

意思是：dev、ino、uid、gid、size 也只记低 32 位。再说一次——这只是一个在实践中很强的启发式，用来判断 inode 没有变。
来源：Linus Torvalds，2005-04-07，第一个提交的 cache.h 注释，https://github.com/git/git/commit/e83c5163316f89bfbde7d9ab23ca2e25604af290；存档 `O1g-followup-b.log` 第 118–120 行（每行开头的注释符号 `*` 引文没有带）。

04-08 14:03 他又解释了「为什么存这么多」：

> And "git" is actually fairly anal in this respect: it not only stats all files, but the index file contains a lot more of the stat info than you'd expect. So for example, it checks both ctime and mtime to the nanosecond [...]

意思是：git 在这一点上其实相当较真：它不光对所有文件做 stat，而且 index 文件里存的 stat 信息比你想的多得多。比如，它同时检查 ctime 和 mtime，精确到纳秒 [...]
来源：Linus Torvalds，2005-04-08，LKML，https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0217.html；存档 `C-93-lkml-linus-0408-index-stat-info.txt` 第 61–65 行。

04-08 14:39 他解释存 inode 号的另一个原因：

> One of the reasons I do inode numbers in the "index" file (apart from checking that the inode hasn't changed) is in fact that "stat()" is damn slow if it causes seeks. [...]

意思是：我在 "index" 文件里存 inode 号的原因之一（除了检查 inode 没变）其实是：如果 `stat()` 引起磁盘寻道，它就慢得要命。[...]
来源：Linus Torvalds，2005-04-08，LKML，https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0225.html；存档 `C-94-lkml-linus-0408-inode-in-index-file.txt` 第 39–43 行。

他的意思（同一封邮件后面，第 45–47 行）是：按 inode 号排序再 `stat`，可以减少寻道。这是他对「别人怎么优化 stat 循环」的建议，我只读了这几行，没有读全信。

这几段合起来，因为（C8·文件上万操作频繁）内核有一万七千个文件，大部分文件不改，要解决的问题是判断「哪些文件改了」时不去读文件内容，所以在 index 里记下每个文件上一次的 `stat` 信息，下一次只比 `stat`。和第三篇的对照：

1. 第三篇 §3.1 里，index 记录的 ctime、mtime、dev、ino、uid、gid、size 和 `stat` 打印的一一相同，也就是这里说的这几项；
2. 第三篇 §3.3 实测，今天的 `git status` 什么时候重读文件内容：按整秒比，index 文件自己的时间不晚于文件的修改时间（取整到秒）才读；2005 年的这几封邮件没有讲这条规则，我也没有在这些邮件里找到它；
3. 第三篇 §3.4 展示了只比大小和时间的代价：一个 Git 发现不了的改动。Linus 在 04-08 的邮件里也说了边界：他说这样「能抓住所有改动，除了主动的恶意手段」（`C-93…` 第 65–69 行，我只引了前半句，后半句在第 67–69 行）。

### §8.4 2005-04-11 到 04-19：一个文件三个用途

结论：04-11 Linus 已经把 index 叫「staging area aka current directory cache」，说所有和 git 的交互都是更新这个暂存区。04-19 他回复 Junio 时，把 index 的三个用途说全了：暂存区（也是工作文件）、合并区、缓存。他同时说 git-pasky 的做法是错的：git-pasky 在用户说「提交」之前不碰 index。

04-11 的原邮件（Message-ID `Pine.LNX.4.58.0504110928360.1267@ppc970.osdl.org`），我没有找到。我只找到 Junio 在 04-15 03:22:26 -0700 对它的整段引用，他说自己重读了那封邮件里「讲 dircache 的这一节」：

> In other words: the staging area aka "current directory cache" is really how all interaction takes place. The object database never interacts directly with your working directory contents. ALL interactions go through the current directory cache.

意思是：换句话说：暂存区，也就是「当前目录缓存」，实际上是所有交互发生的地方。对象库从来不直接和你的工作目录的内容交互。所有交互都经过当前目录缓存。
来源：Linus Torvalds（原邮件 2005-04-11，没有找到；这是 Junio C Hamano 2005-04-15 在 git 邮件列表上的引用），https://public-inbox.org/git/7vwtr4ibkt.fsf@assigned-by-dhcp.cox.net/raw；存档 `C-51-pi-junio-quoting-linus-staging-area-0415.txt` 第 68–71 行。

引用的前面几行说得更具体：它不绑定在任何特定基准上；可以把状态从它检出到工作区（部分或全部），也可以把工作区推进它（部分或全部）；它代表的东西可以写成一个 tree 放进对象库，也可以把对象库里的 tree 合并进它（第 53–66 行）。

04-19 的邮件是 Junio 提的一个方案（主题 `[RFC] Possible strategy cleanup for git add/remove/diff etc.`），Linus 在 18:51:06 -0700 回复，先评价了 git-pasky 的做法，再说 index 的位置：

> I think git-pasky is wrong. [...] At the same time, I very much worked with a model where you do _not_ have a traditional "work file", but the index really _is_ the "work file".

意思是：我认为 git-pasky 是错的。[...] 同时，我一直是按这样一个模型在工作：你并没有一个传统的「工作文件」，而 index 本身就是那个「工作文件」。
来源：Linus Torvalds，2005-04-19，git 邮件列表，https://public-inbox.org/git/Pine.LNX.4.58.0504191846290.6467@ppc970.osdl.org/raw；存档 `C-70-pi-linus-strategy-cleanup-add-remove-0419.txt` 第 51、58–59 行。

被他回复的那段 Junio 的话（第 47–49 行）是：「先忘掉 git-pasky 现在做什么，也就是在用户说『好，提交吧』之前不碰 `.git/index`」。Linus 说这是错的。后面 Junio 提出的前提是 index 记的不是上一次提交的状态，只是 Cogito 用来加速访问工作树的 cache、「从用户看来它甚至不存在」（第 61–66 行，这是 Junio 的话，Linus 在引用），Linus 回答「Yes. Yes. YES.」，接着：

> That is indeed the whole point of the index file. In my world-view, the index file does _everything_. It's the staging area ("work file"), it's the merging area ("merge directory") and it's the cache file ("stat cache").

意思是：这确实是 index 文件的全部意义。在我的世界观里，index 文件什么都做。它是暂存区（「工作文件」），是合并区（「合并目录」），也是缓存文件（「stat 缓存」）。
来源：Linus Torvalds，2005-04-19，git 邮件列表，https://public-inbox.org/git/Pine.LNX.4.58.0504191846290.6467@ppc970.osdl.org/raw；存档 `C-70-pi-linus-strategy-cleanup-add-remove-0419.txt` 第 70–73 行。

同一个讨论里，Junio 在 04-19 23:07:13 -0700 的回信（存档 `C-53-pi-junio-staging-area-dircache-0415.txt`，文件名里的日期是 0415，邮件头里是 19 日）描述了他自己的用法：

> update-cache when happy.  Working tree is in sync with dircache which is the "staging area" for my half-baked but still good stuff.  Makes the dircache different from the committed.

意思是：满意了就 `update-cache`。工作树和 dircache 一致，dircache 是我那些半成品但还不错的东西的「暂存区」。这使 dircache 和已提交的不一样。
来源：Junio C Hamano，2005-04-19，git 邮件列表，https://public-inbox.org/git/7voecakmlq.fsf@assigned-by-dhcp.cox.net/raw；存档 `C-53-pi-junio-staging-area-dircache-0415.txt` 第 81–84 行。

回到第一篇 §2.5.1 的三个时刻表。那张表的中间一列「时刻 2：add 完，没 commit」，工作目录和 index 里的 main.c 都是第二版，提交里还是第一版。Junio 这句话描述的就是这个状态：工作树和 dircache 一致，dircache 和已提交的不一样。Linus 说的「暂存区」也是这个位置：index 夹在对象库（已提交的）和工作目录之间。

三个用途，对应前几篇里已经见过的东西：

| 用途（2005 年的原话） | 前几篇里在哪看到过 |
|---|---|
| staging area（暂存区，也是 "work file"） | 第一篇 §2.5.1 的时刻 2：add 完没 commit，index 和工作目录一致、和提交不一致 |
| merging area（合并区，"merge directory"） | 第三篇 §7.5：冲突时 index 里同一个路径有编号 1、2、3 三项 |
| cache file（"stat cache"） | 第三篇 §3.3：index 记着大小和时间，`git status` 按整秒比，决定要不要读文件 |

一个文件承担三个用途，对应 C8·文件上万操作频繁（缓存）、C3·一次改动跨多个文件（暂存区：多个文件的改动先攒在 index 里，再一起成为一个提交）和 C5·历史必然分叉（合并区）。这三条对应是我按用途对出来的，Linus 的原话里没有出现这些硬条件。

### §8.5 2005-04-16：合并用的编号放进了 index

结论：2005-04-15 晚上，Linus 用两个提交让 index 里同一个路径可以有多项：第一个让记录的比较把一个新加的「state」标志考虑在内，第二个让 `read-tree` 把读入的几棵树依次放进不同的 state 里。Junio 在 04-16 到 04-17 给周围的程序补了对应的改动并写了总结。合并本身是怎么走通的，在 §10 讲。

两个提交（作者日期，-0700）：

1. `95fd5bf82a`，2005-04-15 22:51:44，`Make cache entry comparison take the new "state" flag into account.`。说明正文：

> This is what allows us to have multiple states of the same file in the index, and what makes it always sort correctly.

意思是：这就是让我们在 index 里同一个文件可以有多个状态的东西，也是让它始终能正确排序的东西。
来源：Linus Torvalds，2005-04-15，提交说明，https://github.com/git/git/commit/95fd5bf82ae28da47dcbf8e6e4570e64d71dc532；存档 `O1d2-events-1b.log` 第 65–66 行。

2. `d99082e0e3`，2005-04-15 22:53:45，`Make "read-tree" merge the trees it reads by giving them consecutive states.`。正文说：通常用 state 0 表示「已合并」，state 1 是 origin，state 2 是第一棵树，state 3 是第二棵树；所有 index 项都回到 state 0 时合并成功，可以把结果 tree 写回去（`O1d2-events-1b.log` 第 45–52 行）。

提交说明里写的是「state」，同一个提交里新加的常量名是 `CE_STAGEMASK`（`O1d2-events-1b.log` 的 `-SCE_STAGEMASK` 查询里 `95fd5bf82a` 是第一个出现它的提交）；04-16 08:33:23 Junio 的提交 `aee461985f` 加了 `--stage` 选项和 `ce_stage`（同一处查询结果）。从这里起，「stage」这个词在代码里指的是合并用的编号。

Junio 在列表上的两封邮件（marc 页面时间）：04-17 6:01:49 `Re: Issues with higher-order stages in dircache`（`C-08-marc-junio-higher-order-stages-0417.txt` 第 10–12 行），04-17 10:00:22 `Summary of "read-tree -m O A B" mechanism`，开头说他之前写了一份「你最近的 merge stage 改动给其余底层程序带来的问题清单」，他认为都已解决（`C-09-marc-junio-read-tree-m-summary-0417.txt` 第 10–19 行）。

对应关系：这个编号就是第三篇 §7.5、§7.6 里 index 记录的编号 0 到 3。编号 1、2、3 分别是共同祖先、我方、对方的版本，编号 0 是已经合并好的。第一版（04-07）里这个字段不存在（§7.3 的表）。对应 C5·历史必然分叉：两边改了同一个路径时，要同时留着三个版本。

### §8.6 名字怎么从 cache 变成 index

结论：文件名 `index` 从第一天就有；文档里叫 cache；邮件里 04-09 前后两个词混着用。2005-08-17 Daniel Barkalow 指出它「根本不是缓存」，2005-09-02 到 09-03 Junio 起草术语规则，2005-09-07 的提交 `215a7ad1ef` 把命令名里的 cache 改成 index，随 0.99.7（2005-09-18）发布。cache.h、`struct cache_entry` 和 `--cached` 选项没有改。

时间线：

| 日期 | 发生了什么 | 出处 |
|---|---|---|
| 04-07 | 文件路径 `.dircache/index`；README 叫它「current directory cache」 | `O1-first-README.txt` 第 125 行 |
| 04-09 | Linus：`index file (aka "current directory cache" file ...)`，read-tree 只更新它 | `C-98-lkml-linus-0409-more-git-updates-index.txt` 第 35–41 行 |
| 04-16 | Linus 谈 sha1 和 sha256 时已经写「"index" file」 | `C-71-pi-linus-merge-pasky-II-0416.txt` 第 75 行 |
| 04-19 | Linus 写「index-cache」 | `C-111-lkml-linus-0419-index-cache.txt` 第 47 行 |
| 04-29 | 命令加 `git-` 前缀，名字里仍是 cache：`git-update-cache` | `C-22-marc-pitre-big-git-command-renaming-0430.txt` 第 18–20 行 |
| 08-17 | Barkalow 说它根本不是缓存 | `C-34-marc-schindelin-first-stab-glossary-0817.txt` 第 34–36 行 |
| 09-02 | Junio 起初觉得改命令名不现实 | `C-36-marc-junio-cache-index-0902.txt` 第 21–24 行 |
| 09-03 | Junio 给出术语草案，第 1 条就是「想说 cache 时说 index」 | `C-37-marc-junio-say-index-for-cache-0903.txt` 第 21–28 行 |
| 09-07 | 提交 `215a7ad1ef` "Big tool rename."，17:26:23 -0700 | `O1d4-events-7to9.log` 第 3–25 行 |
| 09-08 | 0.99.6 公告写出改名计划 | `C-31-marc-junio-git-0.99.6-0908.txt` 第 59–62、72–76 行 |
| 09-18 | 0.99.7 公告：操作 index 文件的命令名里 cache 改成 index | `C-80-pi-junio-announce-git-0.99.7-0918.txt` 第 56–61 行 |
| 11-11 至 11-16 | 文档里还有「cache」的说法；有人提议弃用 `--cache` 一类选项，Junio 的回应是「没有那么热衷」 | `C-81-pi-ericsson-cache-to-index-docs-1111.txt`；`C-30-marc-weidendorfer-deprecate-cache-1116.txt` 第 19–25 行 |

![同一个文件，名字和说法的变化](pics/04-index-names.svg)

从图上能看到同一个 index 文件在不同时间的文件名、文档用语和命令名。

改名的理由，Barkalow 2005-08-17 的原话（邮件里被 Johannes Schindelin 引用，行首有 `>`）：

> Well, it often contains information not present anywhere else (the status of a merge; the set of files being committed, added, or removed), so it isn't really a cache at all.

意思是：嗯，它里面常常有别处没有的信息（合并的状态；正在被提交、添加或删除的文件的集合），所以它根本不是一个缓存。
来源：Daniel Barkalow，2005-08-17，git 邮件列表（Johannes Schindelin 引用），https://marc.info/?l=git&m=112431715617891&w=2；存档 `C-34-marc-schindelin-first-stab-glossary-0817.txt` 第 34–36 行。

Junio 09-02 对一位用户（Tim Ottinger，问 `git-update-cache` 要不要改）的第一反应：

> Logically you are right, but I suspect that may not fly well in practice.  Too many of us have already got our fingers wired to type cache, and the glossary is there to describe both cache and index.

意思是：从逻辑上说你是对的，但我怀疑在实践中行不通。我们很多人已经习惯手指敲 cache，而且术语表就是用来同时说明 cache 和 index 的。
来源：Junio C Hamano，2005-09-02，git 邮件列表，https://marc.info/?l=git&m=112562154032642&w=2；存档 `C-36-marc-junio-cache-index-0902.txt` 第 21–24 行。

第二天 09-03 6:05:16 他给了草案，第 1 条：`Say 'index' when you are tempted to say 'cache'.`，后面是一张对照（`git-update-cache` 改 `git-update-index` 等六行，`C-37…` 第 21–28 行）。同一天 6:54:58 Barkalow 回复说 `git-convert-cache` 和 `git-fsck-cache` 其实和 index 没有关系（`C-38-marc-barkalow-reply-0903.txt` 第 32–33 行）；后来 0.99.6 公告里这两个的 cache 改成 objects（`C-31…` 第 60–62 行）。

提交 `215a7ad1ef`：作者和提交者 Junio C Hamano，作者日期 2005-09-07 17:26:23 -0700，提交日期 17:45:20。说明第一句：`As promised, this is the "big tool rename" patch.`，说明了两点变化：

> (2) Many command names with 'cache' in them are renamed with 'index' if that is what they mean.

意思是：(2) 很多名字里带 cache 的命令，如果它们指的是 index，就改名叫 index。
来源：Junio C Hamano，2005-09-07，提交说明，https://github.com/git/git/commit/215a7ad1ef790467a4cd3f0dcffbd6e5f04c38f7；存档 `O1d4-events-7to9.log` 第 20–21 行。

同一个提交里 `update-cache` 改成 `update-index`，`diff-cache` 改成 `diff-index`，`checkout-cache` 改成 `checkout-index`，`fsck-cache` 改成 `fsck-objects`，`merge-cache` 改成 `merge-index`，同时去掉 `git-*-script` 的后缀；说明还写了旧名字留符号链接作兼容，「预计不久就会去掉」（`O1d4-events-7to9.log` 第 3–25 行、第 207–216 行；`FACTS-origin-history.md` 第 40 行）。同一晚 22:14:52（marc 页面时间）Junio 说 0.99.6 之后的 master 上已经有改了名的工具和兼容符号链接（`C-27-marc-junio-tool-renames-ls-files-0908.txt` 第 16–17 行）。

刻意没有改的：0.99.6 公告里写得很清楚：

> At this moment, I am not planning to rename the symbols used in programs, nor any library sources.  "cache.h" will stay "cache.h", so does "read-cache.c". "struct cache_entry"  and "ce_match_stat()" will keep their names.

意思是：目前我不打算改程序里的符号，也不改任何库源码。`cache.h` 还叫 `cache.h`，`read-cache.c` 也一样。`struct cache_entry` 和 `ce_match_stat()` 保持原名。
来源：Junio C Hamano，2005-09-08，git 邮件列表（GIT 0.99.6 公告），https://marc.info/?l=git&m=112613813122640&w=2；存档 `C-31-marc-junio-git-0.99.6-0908.txt` 第 72–75 行。

他在这段后面还说「以后几轮也许想改，但现在不改」（第 75–76 行）。`cache.h` 一直留到 2023 年：2023-03-21 的提交 `32a8f51061` 说明是 `environment.h: move declarations for environment.c functions from cache.h`，2023-05-16 的 `08c46a499a` 是 `read-cache*.h: move declarations for read-cache.c functions from cache.h`（`O1d1-events-1.log` 第 8 行；`O1d2-events-1b.log` 第 31 行）；也就是说这两次提交的时候 `cache.h` 还在。`--cached` 选项也保留到了今天：Git 1.6.1 的发行说明把 `--staged` 说成 `--cached` 的「更好记的同义词」（`C-45-git-relnotes-1.6.1.txt` 第 140–142 行）。

### §8.7 「staging area」这个叫法

结论：「staging area」2005 年 4 月就有人用，Linus、Junio、Petr Baudis 都用过。那时「stage」这个词在代码里指合并的编号 1、2、3，2006-10 有用户把两种意思弄混，Linus 回答「应该叫 file stages」。作为命令的 `git stage` 和 `--staged` 是 2008 年才有的。仓库里最早出现在 2005-04-17 的 README，`Documentation/` 下最早是 2006-05-21。

2005 年的几次用法：

1. 04-11 Linus（原邮件没找到，见 §8.4）；
2. 04-14 22:20:16 +0200 Petr Baudis 谈合并脚本时写：

> them etc, and doing a set of merge-tree invocations, possibly preparing the staging area for them etc.

意思是：（在两个提交之间走一遍图）等等，再做一组 merge-tree 的调用，可能还要给它们准备好暂存区等等。
来源：Petr Baudis，2005-04-14，git 邮件列表，https://public-inbox.org/git/20050414202016.GC22699@pasky.ji.cz/raw；存档 `C-52-pi-baudis-staging-area-0414.txt` 第 103–104 行。

3. 04-19 Junio（§8.4）和 Linus（§8.4）。

「stage」在 2005 年的意思：合并编号（§8.5）。2006-10-19 一位用户（Jerome Lovy）写，他以为 `index ~ directory cache ~ staging area` 是同义词，但发现 `--cache` 和 `--staged` 是两回事（`C-55-pi-linus-stage-vs-cached-1019.txt` 第 49–53 行，用户的话被 Linus 引用，行首有 `>`）。Linus 08:58:27 -0700 回答：

> It shouldn't be "stage files". It should be "file stages". The "stage" of a file is something that is meaningful on merges.

意思是：不应该叫 "stage files"，应该叫 "file stages"。一个文件的 "stage" 是在合并时才有意义的东西。
来源：Linus Torvalds，2006-10-19，git 邮件列表，https://public-inbox.org/git/Pine.LNX.4.64.0610190853180.3962@g5.osdl.org/raw；存档 `C-55-pi-linus-stage-vs-cached-1019.txt` 第 61–63 行。

2006-12-01 Carl Worth 提议把 index 当作暂存区来命名：

> If we're going to start describing the index as a "staging area" let's make the command set reflect that as well. I propose a new "git stage" command that is intended for human use when wanting to do a staged commit.

意思是：如果我们要开始把 index 说成「暂存区」，那就让命令集也体现这一点。我提议新增一个 `git stage` 命令，给想做暂存式提交的人用。
来源：Carl Worth，2006-12-01，git 邮件列表，https://public-inbox.org/git/87slfzfri7.wl%25cworth@cworth.org/raw；存档 `C-57-pi-worth-introduce-git-stage-1201.txt` 第 55–58 行。

文档里最早出现的时间，两份材料不一样，要说明：

1. 我用 Git 仓库本身查，查的是「提交里这个字符串的出现次数发生变化」的第一个提交。查 `Documentation/` 下所有文件，最早是 `e31952da5c`，J. Bruce Fields，2006-05-21 19:49:34 -0400，说明 `tutorial: add discussion of index file, object database`（`O1d6-events-13to15.log` 第 126–140 行）。查整个仓库，更早的是 `6ad6d3d36c`，Linus，2005-04-17 21:52:23 -0700，改的是根目录的 README，说明 `Update README to reflect the hierarchical tree objects, and other newfangled things like merging.`（`O1d6-events-13to15.log` 第 152–153 行）。
2. 查邮件的那一路只检查了 `git-commit.txt`、`core-tutorial.txt`、`user-manual.txt`、`git-add.txt` 几个版本，找到的最早是 2006-12-08 Junio 重写 `git-commit` 文档的提交 `6c96753df9`，里面有一句「your working tree are temporarily stored to a staging area called the "index"」（`C-44-git-commit-6c96753df9-git-commit-rewrite-20061208.txt` 第 169–171 行）。

两边看的文件范围不同：查邮件的那一路看了四个文件，仓库查询看了全部。所以以仓库查询为准：文档里最早是 2006-05-21，README 里是 2005-04-17。那一路找到的 2006-12-08 不矛盾，只是它在那几个文件里的第一次。我没有逐个打开仓库查询命中的 README 和教程的内容，只用了提交标题和日期。

2008 年：

1. `--staged`：提交 `2baf1850ce`，David Symonds，作者日期 2008-10-29 09:15:36 -0700，Junio 2008-11-11 提交；说明标题 `git-diff: Add --staged as a synonym for --cached.`（`O1d6-events-13to15.log` 第 192 行及其后；`C-48-git-commit-diff-staged-2baf1850ce-20081029.txt` 第 7 行）。Symonds 的邮件说这和 GitTogether '08 上的讨论有关（`C-62-pi-symonds-git-staged-alias-1028.txt` 第 42–43 行）。
2. `git stage`：提交 `11920d28da`，Scott Chacon，作者日期 2008-12-01 22:14:55 -0800，Junio 2008-12-02 16:13:16 -0800 提交（`O1d6-events-13to15.log` 第 164–188 行）。说明里写：

> This continues the movement to start referring to the index as a staging area (eg: the --staged alias to 'git diff').

意思是：这延续了开始把 index 称为暂存区的做法（例如 `git diff` 的 `--staged` 别名）。
来源：Scott Chacon，2008-12-01，提交说明，https://github.com/git/git/commit/11920d28da1ac1b65eb4041c1b7355924e5d1366；存档 `C-21-git-commit-stage-alias-20081201.txt` 第 13–14 行。

3. 这两个都进了 Git 1.6.1 的发行说明。其中 `git add` 的一条：

> "git add" gained a built-in synonym for people who want to say "stage changes" instead of "add contents to the staging area" which amounts to the same thing.

意思是：「git add」增加了一个内置的同义词，给想说「stage changes」而不是「add contents to the staging area」的人用，两者是一回事。
来源：Git 1.6.1 发行说明，Documentation/RelNotes-1.6.1.txt，https://api.github.com/repos/git/git/contents/Documentation/RelNotes-1.6.1.txt?ref=v1.6.1；存档 `C-45-git-relnotes-1.6.1.txt` 第 74–76 行。

2019 年：`git switch` 是提交 `d787d311db`（Nguyễn Thái Ngọc Duy，2019-03-29），`git restore` 是 `46e91b663b`（同一作者，2019-04-25 16:45:45 +0700）（`O1d6-events-13to15.log` 第 212、254 行）。它们和暂存区叫法的关系，我这一篇没有查，只记提交和日期。

### §8.8 当事人后来怎么说 index

结论：Linus 在 2006 年两次为 index 辩护，说它不可怕、不让人困惑；Junio 在 2008 年两次回应质疑，一次说 index 是「暂存要提交的东西的最底层设施」，一次反对用别名模糊「暂存、工作树、已提交」的区别。我没有找到他们说后悔这个设计的话，也没有为这一点去搜访谈。

Linus，2006-11-29 09:29:52 -0800，在「git and bzr」线程里：

> The thing is, the staging area is needed for a lot more than just merges. Every single SCM has one, because even something as _trivial_ as "commit all files" actually needs it.

意思是：问题是，暂存区的用处远不止合并。每个 SCM 都有一个，因为连「提交所有文件」这么简单的事都需要它。
来源：Linus Torvalds，2006-11-29，git 邮件列表，https://public-inbox.org/git/Pine.LNX.4.64.0611290922410.3513@woody.osdl.org/raw；存档 `C-74-pi-linus-git-and-bzr-1129.txt` 第 78–80 行。

他接着说 git 的暂存区「更完整」：里面不只是文件名列表，还有权限、内容，合并冲突时还有基础版本和两个分支的内容（第 88–92 行）。

Linus，2006-11-30 07:58:09 -0800，有人说 index 和 HEAD 不一致会让人糊涂时：

> In other words, the fact that the index _normally_ matches the HEAD may be obvious, but it's also important - it's important to allay fears from non-index users about it being somehow scary and confusing. It's not.

意思是：换句话说，index 通常和 HEAD 一致这件事也许显而易见，但它也很重要——重要在于消除不用 index 的人的担心，他们怕它有点吓人又让人困惑。其实不是。
来源：Linus Torvalds，2006-11-30，git 邮件列表，https://public-inbox.org/git/Pine.LNX.4.64.0611300749560.3513@woody.osdl.org/raw；存档 `C-58-pi-linus-commit-a-1130.txt` 第 110–112 行。

Junio，2008-06-27 18:15:44（marc 页面时间），回应 Robert Anderson 说 index 是「half-baked」：

> But I agree with you that calling the index half-baked is missing the point.  The index is merely the lowest level of facility to stage what is to be committed, and there is no half nor full bakedness to it.

意思是：不过我同意你的看法，把 index 叫做半成品是没抓住要点。index 只是用来暂存要提交的东西的最底层设施，它没有半成品或成品之分。
来源：Junio C Hamano，2008-06-27，git 邮件列表，https://marc.info/?l=git&m=121459073215377&w=2；存档 `C-19-marc-junio-reply-partial-commits-0806.txt` 第 40–43 行。

这句开头的 `But I agree with you` 同意的是对方的哪一点，要看上一段（`C-19…` 第 38–40 行），我没有展开读，所以这里只取后半句。

Junio，2008-11-12 11:29:35 -0800，反对给 `--cached` 起 STAGED、WORKTREE 这类别名：

> The staged state, the work tree state and the committed states are three conceptually different things.  Making them stand out as distinct entities at the UI level is a _good thing_.

意思是：暂存的状态、工作树的状态和已提交的状态是三个概念上不同的东西。让它们在用户界面上作为不同的实体显露出来，是一件好事。
来源：Junio C Hamano，2008-11-12，git 邮件列表，https://public-inbox.org/git/7vljvooi8w.fsf@gitster.siamese.dyndns.org/raw；存档 `C-64-pi-junio-staged-synonym-1112.txt` 第 81–83 行。

这三个状态，对应第一篇 §2.5.1 那张表里的三行：工作目录里的、index 登记的、提交里的。那张表的三列是三个时刻，每个时刻这三行各是哪一版。

没有查到的：他们直接说「index 对新手太难」的话，或说后悔这个设计的话；Linus 或 Junio 的访谈和文章里对 index 的回顾（这一篇没有打开任何访谈页面）。

## §9 转折四：不记录文件改名

结论：Git 的提交里没有「这个文件改了名」的记录。2005-04-14 David Woodhouse 提议在提交对象里加一行改名记录，Linus Torvalds 当天回了三封信，没有同意把它放进 git 自己管的头部；他给的做法是先单独提交改名，再提交内容的改动。五周后（2005-05-19）Junio C Hamano 做出了事后比较前后两棵树的内容、从中找出改名的 `-M`。2005 年 10 月和 2006 年 3 月又有人提出要记录改名，Linus 两次都拒绝，给的理由和 4 月不完全一样。这个决定带来的代价，当事人自己也说过。

本节邮件的时间用存档页面显示的时间。marc.info 显示的是 UTC：Woodhouse 在 `D-05-dwmw-0414-1909-merge-cost.txt` 第 16 行引用 Linus 的信，写的是 `11:11 -0700`，对应 `D-02-linus-0414-1811.txt` 页面上的 `18:11:53`。

### §9.1 之前：第一版 README 已经写了不记

结论：第一版 README（2005-04-07）里有两处直接说了改名的事：文件对象的名字只由内容决定，所以简单的改名看文件对象没变就能看出来；变更集里不放改名信息。三天后 Junio C Hamano 第一次在邮件里问 Linus，打算怎么处理改名。

第一处在讲树对象的附注里：

> [...] you can see trivial renames or permission changes by noticing that the blob stayed the same.  However, renames with data changes need a smarter "diff" implementation.

意思是：[...] 简单的改名或者改权限，看文件对象（blob）没变就能看出来。但是改名同时改了内容的情形，需要更聪明的 diff。
来源：Linus Torvalds，2005-04-07，Git 第一个提交 `e83c516331` 的 README，https://github.com/git/git/commit/e83c516331；存档 `O1-first-README.txt` 第 71–73 行。

第二处在讲变更集（后来叫提交）的附注里：

> Note on changesets: unlike real SCM's, changesets do not contain rename information or file mode chane information.  All of that is implicit in the trees involved [...]

意思是：关于变更集的说明：和真正的版本管理系统不同，变更集里不含改名信息，也不含文件权限变化的信息。这些都隐含在涉及的几棵树里 [...]
来源：Linus Torvalds，2005-04-07，同一个 README，https://github.com/git/git/commit/e83c516331；存档 `O1-first-README.txt` 第 89–91 行（`chane` 是原文的拼写）。

这两处合起来是：提交里没有改名这一项，要知道改没改名，拿前后两棵树比。第一处还留了一个没做的部分：改名同时改了内容时，需要比「看名字有没有变」更聪明的比较。这个部分后来由 `-M` 做出来（§9.4）。

2005-04-10，Junio C Hamano 在 LKML 上回复一封讨论 git 的信（主题「Re: more git updates..」）时问：

> But I am wondering what your plans are to handle renames---or does git already represent them?

意思是：但是我想知道你打算怎么处理改名，或者 git 已经能表示改名了？
来源：Junio C Hamano，2005-04-10（存档页面显示 Sun Apr 10 2005 - 02:53:22 EST），LKML「Re: more git updates..」，https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0501.html；存档 `C-116-lkml-hamano-0410-first-post.txt` 第 31–33 行。

我没有查到 Linus 对这一封的回复。材料里下一次讨论改名是 04-14 的「Handling renames.」线程（§9.2）。

### §9.2 2005-04-14：有人提议把改名记进提交，Linus 当天回了三封

结论：Woodhouse 提议在提交对象里加一行 `rename foo.c bar.c`。Linus 当天回了三封信，分别针对 Woodhouse、Ingo Molnar 和 H. Peter Anvin，给出三条理由：Git 只管数据，不管数据是怎么来的；Git 是放版本管理系统的文件系统，改名是上层的事；往对象里加历史，会破坏「同样的内容同一个名字」，合并反而更难。他的替代做法是把纯改名单独提交一次，内容改动放在第二个提交里。

起因。Woodhouse 当时在做「查看单个文件的历史」。他先提到另一种方案：给每个文件一条单独的历史，加一种指向文件对象的 `filecommit` 对象。他认为这会带来大量重复，因为 99% 的时候单个文件的历史可以从整棵树的历史推出来，只有改名时推不出来。他的办法是：

> By storing rename information in the commit object, the script (or a reimplementation of a similar algorithm) could know when to change the filename it's looking for, as it goes back through the tree.

意思是：把改名信息存在提交对象里，脚本（或者类似算法的重新实现）在沿着树往回走时，就知道什么时候该换它要找的文件名。
来源：David Woodhouse，2005-04-14 17:54:20，git 邮件列表「Handling renames.」，https://marc.info/?l=git&m=111350128515079&w=2；存档 `D-01-dwmw-handling-renames-0414.txt` 第 34–36 行。

他给的示例是在 `parent` 行后面加一行 `rename foo.c bar.c`（同一封信第 41–46 行）。Linus 的三封回信如下。

| 时间（存档，UTC） | 回给谁 | 存档 |
|---|---|---|
| 2005-04-14 18:11:53 | David Woodhouse | `D-02-linus-0414-1811.txt` |
| 2005-04-14 18:32:34 | Ingo Molnar | `D-03-linus-0414-1832-bzzt.txt` |
| 2005-04-14 18:48:44 | H. Peter Anvin | `D-04-linus-0414-1848-not-an-scm.txt` |

第一封回的是 Woodhouse。Linus 先拒绝 `filecommit` 对象，再说第二种写法（提交里记改名）只能写在提交说明的自由格式部分，不能成为 git 头部的一行（第 48–50 行）。

理由一：Git 跟踪数据，不跟踪数据怎么来的。

> It also has no relevance. A "rename" really doesn't exist in the git model. The git model really is about tracking data, not about tracking what happened to _create_ that data.

意思是：它也没有意义。「改名」在 git 的模型里并不存在。git 的模型确实是跟踪数据，不是跟踪数据是怎么产生的。
来源：Linus Torvalds，2005-04-14 18:11:53，git 邮件列表「Re: Handling renames.」，https://marc.info/?l=git&m=111350225713964&w=2；存档 `D-02-linus-0414-1811.txt` 第 27–29 行。

这一条和 C6·版本名没人发号 逼出的做法连着：同一封信第 24–25 行，他对 `filecommit` 对象的回答是「请不要」，理由是 git 的基本想法「内容决定对象」。

理由二：Git 是文件系统，版本管理系统建在它上面。这一条是回 Anvin 的。Anvin 在信里说，Linus 说版本管理系统不必处理改名没错，但他觉得这像是满足于平庸，不如一开始就设计好（第 18–20 行）。Linus 回答：

> No. git is not an SCM. it's a filesystem designed to _host_ an SCM, and that _is_ doing it right from the beginning.

意思是：不。git 不是版本管理系统。它是设计来托管版本管理系统的文件系统，这样做就是从一开始把事情做对。
来源：Linus Torvalds，2005-04-14 18:48:44，git 邮件列表「Re: Handling renames.」，https://marc.info/?l=git&m=111350453017266&w=2；存档 `D-04-linus-0414-1848-not-an-scm.txt` 第 22–23 行。

同一封信里他还说，在文件系统这一层「改名」已经存在，就是把一个对象挪到树里的新名字下面，git 做得很好；但文件系统的改名和版本管理系统的改名不是一回事（第 29–35 行）。

理由三：往对象里加历史，合并会更难。这一条是回 Ingo Molnar 的。Ingo 提议加一种 `rename_commit` 对象，只有改名（他认为很少）才走这个转接（Linus 的信里引了他的话，第 18–21 行）。Linus 回答：

> Any time you break that model, you break the whole point of git. [...] I guarantee you that your merges will become _harder_ rather than easier.

意思是：只要破坏这个模型，就破坏了 git 的全部意义。[...] 我保证你的合并会变得更难，而不是更容易。
来源：Linus Torvalds，2005-04-14 18:32:34，git 邮件列表「Re: Handling renames.」，https://marc.info/?l=git&m=111350348816088&w=2；存档 `D-03-linus-0414-1832-bzzt.txt` 第 32–35 行。

被省略的部分是：别这样做，你会非常后悔，因为它破坏了「时间」和「空间」之间干净的分离（同一封信第 32–34 行）。这封信前面几行有一句说明他为什么这么说：

> Git doesn't do that. There fundamentally is no history in objects, _except_ for the commit object. Two objects with the same name are identical, and that means that they are easy to share.

意思是：git 不这样做。对象里从根本上没有历史，只有提交对象有。两个名字相同的对象就是完全相同的，所以它们容易共用。
来源：同一封信；存档 `D-03-linus-0414-1832-bzzt.txt` 第 28–30 行。

替代做法，同一封信接着写：

> Ie if you notice a rename, you first commit the rename [...] and then you create the "this is the data that changed" as a _second_ commit.

意思是：也就是说，如果你注意到有改名，就先把改名提交了 [...]，然后把「这是改了的数据」作为第二个提交。
来源：Linus Torvalds，2005-04-14 18:32:34，同上；存档 `D-03-linus-0414-1832-bzzt.txt` 第 38–43 行。

省略的括号里写的是：改名时对象没变、SHA-1 没变，在 git 的说法里就是同一个对象，所以对 git 来说那就是改名（第 39–41 行）。也就是第一版 README 里「看文件对象没变」那句话，在这里变成了做法。

### §9.3 反对的人和他们的理由

结论：回信里有人接受 Linus 的结论，但认为需要显式的改名操作；有人认为合并时需要知道改名；有人觉得这样做不对。同一个提议在 2005-10 又被 Petr Baudis 提了一遍。Junio C Hamano 在 2005-10 给出一个中间位置：显式的改名信息可以放在上层，不放进提交的 parent 行。

| 谁 | 日期（存档） | 主张 | 存档 |
|---|---|---|---|
| David Woodhouse | 2005-04-14、04-15 | 合并时要靠改名记录把新名字和对方的旧名字对上 | `D-05-dwmw-0414-1909-merge-cost.txt`、`D-08-dwmw-0415-annotate-moves.txt` |
| Ingo Molnar | 2005-04-14 | 接受不放进对象，但要有显式的改名操作 | `D-07-ingo-0414-rename-in-commit.txt` |
| Bram Cohen | 2005-04-26 | 一边改名、一边改内容，合并时改动应当落到新文件上 | `D-11-bram-0426-renames-merge.txt` |
| Tom Lord | 2005-04-26 | 一句话评论 Linus | `D-13-tomlord-0426.txt` |
| Petr Baudis | 2005-10-22 | 用户愿意告诉，猜测又慢又不可靠 | `D-22-pasky-1022-handling-renames.txt`、`D-24-pasky-1022-0151.txt` |
| Junio C Hamano | 2005-10-22 | 放在上层，不放进 parent 行 | `D-25-junio-1022-edges.txt` |

Woodhouse 在回 Linus 时同意放弃「放在提交对象里能省一点效率」这个理由，但问了一个合并的问题（`D-05-dwmw-0414-1909-merge-cost.txt` 第 42–44 行）：

> We can't just take 'bar.c' as a new file -- we have to track it all the way back to its inception, and notice that it actually shares a common ancestor with 'foo.c' in the other parent of the merge.

意思是：我们不能把 bar.c 当成一个新文件，而是要一路追到它的起点，发现它和合并的另一个 parent 里的 foo.c 有共同的祖先。
来源：David Woodhouse，2005-04-14 19:09:36，git 邮件列表「Re: Handling renames.」，https://marc.info/?l=git&m=111350581116429&w=2；存档 `D-05-dwmw-0414-1909-merge-cost.txt` 第 54–56 行。

次日他还提到，记录的不应当只是改名，文件拆开、合并也算（`D-08-dwmw-0415-annotate-moves.txt` 第 27–30 行）。

Ingo Molnar 的回信接受了 Linus 的一半：

> ok, i accept your point of not putting this into such a low level as the object abstraction. Was a bad idea.

意思是：好，我接受你的看法，不把它放在对象这么低的一层。那是个坏主意。
来源：Ingo Molnar，2005-04-14 18:58:41，git 邮件列表「Re: Handling renames.」，https://marc.info/?l=git&m=111350514017055&w=2；存档 `D-07-ingo-0414-rename-in-commit.txt` 第 24–25 行。

另一半他不接受：他认为光靠「文件对象没变」不够，因为同一棵树里可能有内容相同的另一个文件，开发者想跟踪的是具体哪一个文件（同一封信第 27–32 行）。所以他仍然主张要有一个显式的改名操作，例如记在提交对象里。

Bram Cohen 在 2005-04-26 的「Merge with git-pasky II.」线程里提了合并的情形：

> If one person renames a file and another person modifies it then the changes should be applied to the moved file.

意思是：如果一个人给文件改了名，另一个人改了这个文件，那么这些改动应当应用到改了名的文件上。
来源：Bram Cohen，2005-04-26 18:55:50，git 邮件列表「Re: Merge with git-pasky II.」，https://marc.info/?l=git&m=111454179311023&w=2；存档 `D-11-bram-0426-renames-merge.txt` 第 53–54 行。

Linus 当天的回答在 §9.5。Tom Lord 看到 Linus 回的第一句「Bzzt. Wrong answer.」后，发了一句：

> You're a little bit nuts, guy.

意思是：你有点疯了，老兄。
来源：Tom Lord，2005-04-26 20:30:04，git 邮件列表「Re: Merge with git-pasky II.」，https://marc.info/?l=git&m=111454750313393&w=2；存档 `D-13-tomlord-0426.txt` 第 25 行。

Petr Baudis（Pasky）在 2005-10-22 重新提这件事，理由是情况变了半年：

> diff -M is only a heuristic and it can go wrong, while it was empirically found out in other SCMs that people actually don't mind telling their SCM about renames explicitly [...]

意思是：`diff -M` 只是启发式的，会出错；而其他版本管理系统的经验是，人们并不介意把改名明确告诉系统 [...]
来源：Petr Baudis，2005-10-22 00:47:43，git 邮件列表「Handling renames.」，https://marc.info/?l=git&m=112994208900736&w=2；存档 `D-22-pasky-1022-handling-renames.txt` 第 40–43 行。

他提议加一种描述两棵树之间「边」的对象，里面写 `rename`、`copy`、`rewrite` 行，再在 `parent` 行里把它的名字作为第二项（同一封信第 51–70 行）。

Junio C Hamano 同一天（存档 2005-10-22 02:10:59）回了一个中间的意见：

> I think it is OK for the higher level layer (like your single-file-history follower) to use what you outlined with "edges", as either a hint/request from the user and/or a cache of what the expensive and unreliable thing figured out.

意思是：我觉得上层（比如你那个跟踪单个文件历史的程序）使用你说的「边」是可以的，当作用户给的提示或要求，或者当作那个又贵又不可靠的办法算出来的结果的缓存。
来源：Junio C Hamano，2005-10-22 02:10:59，git 邮件列表「Re: Handling renames.」，https://marc.info/?l=git&m=112994707411513&w=2；存档 `D-25-junio-1022-edges.txt` 第 27–30 行。

他不同意的部分是把它放进提交的 parent 行；他建议像对待 grafts 一样，放在 `.git/info/edges` 里（同一封信第 32–36 行）。

### §9.4 2005-05-19：事后从内容里找出改名

结论：2005-05-19，Junio C Hamano 发了一个预览，随后发了补丁，把「比较前后两棵树、从内容里找改名」放进 diff 的核心代码，选项叫 `-M`。改名的判断借用了 Nicolas Pitre 的差异（delta）代码，用它估计两个文件差了多少。五天前，Junio 自己还在邮件里说，他不需要改名跟踪。

铺垫。2005-05-14，Petr Baudis 在「Rename tracking」线程里问 Junio 的意见，Junio 回答：

> Since I have not been particularly interested in rename tracking (because I myself personally have not felt the need for it), I do not offhand have much idea worth to offer.

意思是：我自己对改名跟踪没有特别的兴趣（因为我个人没有感到需要），所以一时拿不出什么有价值的想法。
来源：Junio C Hamano，2005-05-14 16:05:30，git 邮件列表「Re: Rename tracking」，https://marc.info/?l=git&m=111608679016342&w=2；存档 `D-16-junio-0514-no-need.txt` 第 30–32 行。

同日稍后他又说，他做的事是帮助对改名跟踪有兴趣的其他人（`D-17-junio-0514-blame.txt` 第 21–23 行）。

预览。存档上这封「[preview] diff-helper rename detection.」的时间是 2005-05-19 02:05:28（UTC，美国西部时间是 5 月 18 日晚上）。Junio 说明了做法：

> I stole diff-delta part from the delta support patch (but I dropped the part that actually touches sha1_file part, hence this does not introduce the deltified object store), and used it as an "extent-of-damage estimator".

意思是：我从差异支持补丁里拿来了 diff-delta 的部分（去掉了真正改动 sha1_file 的部分，所以这个补丁不引入差异存储的对象库），把它当作「改动程度的估计器」用。
来源：Junio C Hamano，2005-05-19 02:05:28，git 邮件列表「[preview] diff-helper rename detection.」，https://marc.info/?l=git&m=111646842828254&w=2；存档 `D-18-junio-0519-preview.txt` 第 33–36 行。

差异（delta）代码是 Nicolas Pitre 在做的，他的补丁 `a310d43494`（作者日期 2005-05-19T10:27:14-04:00，题为 Deltification library work by Nicolas Pitre）把 `diff-delta.c` 第一次放进仓库（`O1d3-events-6.log` 第 30–37 行）。Junio 在信里点名请 Linus 和 Nico（Nicolas Pitre）看，Nico 是为了确认他有没有误用 diff-delta 的接口（同一封信第 27–31 行）。

首版的判断规则，翻译自同一封信第 42–51 行的四个条目：

1. SHA-1 完全相同，或者逐字节比较相同：是改名，不用再算。
2. 文件大小变了超过 20%：不可能是改名。
3. 用差异代码算出来的差异超过原文件的 20%：不可能是改名。
4. 其余的，在「被删除的文件」和「新建的文件」两边配对，取差异最小的一对。

这封信自己也说这是「interim heuristics」（临时的启发式，第 40 行）。上一版只检测完全相同的改名，也不看文件系统，这一版开始看内容（第 36–40 行）。

补丁。同一天 10:32:35（UTC）Junio 发了「[PATCH] Detect renames in diff family.」。补丁说明里解释了为什么选项字母是 M：

> [...] I've changed the earlier diff-helper '-r' option to '-M' (stands for Move; sorry but the natural abbreviation 'r' for 'rename' is already taken for 'recursive').

意思是：[...] 我把 diff-helper 以前的 `-r` 选项改成了 `-M`（M 代表 Move；抱歉，「改名」（rename）的自然缩写 `r` 已经被「递归」（recursive）占了）。
来源：Junio C Hamano，2005-05-19 10:32:35，git 邮件列表「[PATCH] Detect renames in diff family.」，https://marc.info/?l=git&m=111649902329997&w=2；存档 `D-19-junio-0519-detect-renames-M.txt` 第 20–22 行。

补丁把检测引擎从 diff-helper 挪进 diff 核心，让 diff-tree 一族和 diff-helper 用同一个选项名（第 16–22 行）。它进了仓库的提交是 `5c97558c9a`，作者 Junio C Hamano，作者日期 2005-05-19T03:32:35-07:00，题为 `[PATCH] Detect renames in diff family.`（`O1d4-events-7to9.log` 第 282 行）；这个时刻和邮件的 10:32:35 UTC 是同一时刻。两天后，`diffcore-rename.c` 作为单独的文件出现，在提交 `427dcb4bca`（作者日期 2005-05-21T02:39:09-07:00）里：

> The recently introduced rename detection code has been rewritten to use the diff-core facility.

意思是：最近引入的改名检测代码已经改写成使用 diff-core 这一层。
来源：Junio C Hamano，2005-05-21，提交 `427dcb4bca` 的说明，https://github.com/git/git/commit/427dcb4bca；存档 `O1d4-events-7to9.log` 第 238–239 行。

Linus 的反应有两次。预览发出后（存档 2005-05-19 03:01:03）：

> I think this is great, although I also bet that we'll tweak the heuristics later.

意思是：我觉得这很好，不过我也敢说我们以后会调整这些启发式规则。
来源：Linus Torvalds，2005-05-19 03:01:03，git 邮件列表「Re: [preview] diff-helper rename detection.」，https://marc.info/?l=git&m=111647162629099&w=2；存档 `D-20-linus-0519-0301.txt` 第 24–25 行。

补丁发出后（存档 2005-05-19 16:19:28），他已经合入并推了出去，并且在内核仓库上用 `git-whatchanged -M` 找到了改名（第 24–28 行）：

> I notice that you left some debugging output in there ("**score **" stuff), and I'll remove it, but it's merged and pushed out and passed my trivial tests.

意思是：我注意到你在里面留了一些调试输出（带 score 字样的那些，原文用星号括起），我会去掉，不过它已经合入并推出去了，通过了我简单的测试。
来源：Linus Torvalds，2005-05-19 16:19:28，git 邮件列表「Re: [PATCH] Detect renames in diff family.」，https://marc.info/?l=git&m=111651952608363&w=2；存档 `D-21-linus-0519-1619-whatchanged-M.txt` 第 50–52 行。

同一封信里他还想到：同一个旧文件可以被多个新文件当作来源，那样「rename」这个名字就不准了；但他也说这样做每个新文件都要和所有旧文件比，太贵，不建议现在做（第 56–90 行）。两天后的 `427dcb4bca` 题目里写着「adding half of copy detection」（`O1d4-events-7to9.log` 第 220 行）。

### §9.5 2005-10 和 2006-03：又争了两次

结论：Linus 在 2005-10-22 和 2006-03 两次重申不记录改名，结论没变，理由在变。2005 年 4 月他说的是模型要干净、移动函数比改文件名更常见；2005 年 10 月加上了「用户并不知道什么时候发生了改名」；2006 年 3 月加上了「跟踪文件身份这件事本身就有问题」。

| 日期（存档） | Linus 说的理由 | 存档 |
|---|---|---|
| 2005-04-14 | 模型只管数据；文件系统和版本管理系统分层；对象里不放历史（§9.2） | `D-02-linus-0414-1811.txt`、`D-03-linus-0414-1832-bzzt.txt`、`D-04-linus-0414-1848-not-an-scm.txt` |
| 2005-04-26 | 移动函数比改文件名更常见，能处理前者就不需要特别处理后者 | `D-12-linus-0426-1958.txt`、`D-14-linus-0426-2058.txt` |
| 2005-10-22 | 能事后从内容里找；用户不知道什么时候发生了改名 | `D-23-linus-1022-0128.txt`、`D-26-linus-1022-0323.txt` |
| 2006-03-01、03-04 | 跟踪文件身份会出错；很多时候是一个文件的一部分被拆走 | `D-27-linus-0301-2006-identity.txt`、`D-30-linus-0304-2006-reply.txt` |

2005-04-26，回答 Bram Cohen（§9.3）：

> The _right_ answer is "if one person moves a function, and another person modifies the function, the changes should be applied to the moved function".

意思是：正确的答案是「如果一个人移动了一个函数，另一个人修改了这个函数，改动应当应用到被移动的函数上」。
来源：Linus Torvalds，2005-04-26 19:58:18，git 邮件列表「Re: Merge with git-pasky II.」，https://marc.info/?l=git&m=111454540821607&w=2；存档 `D-12-linus-0426-1958.txt` 第 23–25 行。

他接着说：如果算法能处理移动函数，就没有必要特别处理文件改名；如果不能，处理改名也没有意义（第 29–34 行）。同一天稍后他又说，跟着改名走会让人以为自己有了代码的历史，其实没有，因为它不跟随代码的合并和拆分（`D-14-linus-0426-2058.txt` 第 52–54 行）。

2005-10-22，回答 Petr Baudis（§9.3）。先是结论和他认为已经有的做法：

> Git tracks contents. And I think we've proven that figuring out renames after-the-fact from those contents is not only doable, but very well supported already.

意思是：git 跟踪内容。我认为我们已经证明了，事后从内容里找出改名不但做得到，而且已经支持得很好。
来源：Linus Torvalds，2005-10-22 01:28:54，git 邮件列表「Re: Handling renames.」，https://marc.info/?l=git&m=112994455400038&w=2；存档 `D-23-linus-1022-0128.txt` 第 33–35 行。

Pasky 回信说，用户愿意把改名告诉系统，Linus 的回答是新的一条理由：

> The fact is, users have not a frigging clue when a rename happens. [...] if you depend on users telling you about renames, you'll get it wrong.

意思是：事实是，用户根本不清楚什么时候发生了改名。[...] 如果你依赖用户告诉你改名，你会弄错。
来源：Linus Torvalds，2005-10-22 03:23:36，git 邮件列表「Re: Handling renames.」，https://marc.info/?l=git&m=112995143828529&w=2；存档 `D-26-linus-1022-0323.txt` 第 25–28 行。

同一封信的最后他说，这件事他不打算再讨论，让 Pasky 回去看六个月前的所有同样的论据（第 31–32 行）。

2006-03-01，Paul Jakma 在「impure renames / history tracking」线程里说，Git 的改名处理是启发式的，对「很不纯」的改名未必可靠。Linus 回答，跟踪文件身份本身有问题：

> It doesn't even need renames to be a problem. JUST THE FACT THAT YOU TRY TO TRACK FILE "IDENTITY" HISTORY IS BROKEN.

意思是：问题甚至不需要改名才会出现。只要你试图跟踪文件的「身份」历史，这件事本身就是坏的。
来源：Linus Torvalds，2006-03-01 17:13:53，git 邮件列表「Re: impure renames / history tracking」，https://marc.info/?l=git&m=114123702826251&w=2；存档 `D-27-linus-0301-2006-identity.txt` 第 34–35 行。

他举的例子是 BitKeeper：一个分支新建了一个文件，另一个分支把另一个文件改名成同一个名字，两边合并，BitKeeper 的办法是保留两个身份，其中一个进了「deleted」目录；进了 deleted 的那一边之后再改这个文件，改动再也不会出现在真正的树里（同一封信第 50–59 行）。他认为 BitKeeper 已经做到了这类做法能做到的最好。

2006-03-04，在 Junio 的「On recording renames」之后，Linus 补充了一个更常见的情形：

> Now, I think this is actually more common than renames in many ways. It's not a "complete" rename, but as far as _part_ of your changes were concerned, it was one.

意思是：我觉得这在很多方面其实比改名更常见。它不是「完整」的改名，但就你的改动中的一部分来说，它就是改名。
来源：Linus Torvalds，2006-03-04 17:36:09，git 邮件列表「Re: On recording renames」，https://marc.info/?l=git&m=114149406000306&w=2；存档 `D-30-linus-0304-2006-reply.txt` 第 38–40 行。

他的例子是 `rev-list.c`：他把约 50% 的内容拆到新文件里，而 Junio 那边同时改了原文件，合并时需要把改动合进另一个文件；后来约 85% 的 `rev-list.c` 分两步挪进了 `revision.c`（同一封信第 28–36 行、第 42–44 行）。

### §9.6 代价：当事人自己说过的

结论：不记录改名的代价是，合并和看历史时，改名要靠事后猜。Junio 在 2006-03 承认，现有的 recursive 合并只看三棵树，分叉很久且面目全非的文件认不出来；Petr Baudis 认为猜既慢又不可靠；recursive 合并最初完全不处理改名，到 2005-10-02 才加上。

2006-03-01，Junio 在同一线程里说明 recursive 合并怎样用改名检测：

> The way recursive merge strategy uses the rename detection, unlike what whatchanged shows you, does not use chains of commits down to the common merge base in order to detect renames [...]

意思是：recursive 合并策略使用改名检测的方式，和 whatchanged 给你看的不同，它不沿着提交链一直走到共同祖先去检测改名 [...]
来源：Junio C Hamano，2006-03-01 19:56:52，git 邮件列表「Re: impure renames / history tracking」，https://marc.info/?l=git&m=114124304803070&w=2；存档 `D-28-junio-0301-2006-impure.txt` 第 47–49 行。

他自己加了一句「我的记忆可能不对」（第 50–51 行）。三天后他在「On recording renames」里把这件事说清楚：

> About merge.  Currently recursive merge strategy claims to handle renames and I've seen it handle renames well in some cases.  However, it only uses three trees.

意思是：说到合并。目前 recursive 合并策略声称能处理改名，我也见过它在某些情形下处理得很好。但是它只用三棵树。
来源：Junio C Hamano，2006-03-04 04:03:32，git 邮件列表「On recording renames」，https://marc.info/?l=git&m=114144503318380&w=2；存档 `D-29-junio-0304-2006-on-recording-renames.txt` 第 53–55 行。

接着他写出了认不出来的情形：

> [...] and corresponding files deviated from each other beyond recognition, there is no way for any heuristics to figure out one is a rename-edit of the other only by looking at these three trees:

意思是：[...] 对应的文件彼此改得面目全非，任何启发式规则都没法只看这三棵树就判断出其中一个是另一个的改名加编辑：
来源：同一封信；存档 `D-29-junio-0304-2006-on-recording-renames.txt` 第 61–64 行。

他建议的办法是先写一个沿着提交链往回走、每一步都做 `diff-tree -M` 的合并策略；在有人试过这条路以前，他不愿意考虑把改名记进提交（同一封信第 78–89 行）：

> I do not want to even think about recording renames in commit objects before anybody explores that avenue.

意思是：在有人探索那条路以前，我连把改名记进提交对象都不想考虑。
来源：同一封信；存档 `D-29-junio-0304-2006-on-recording-renames.txt` 第 87–89 行（原句从 `That is the first thing I'd like to see.` 开始，这里取了后半）。

Petr Baudis 讲的是速度和可靠性。2005-10-22 他写道：

> Besides, guessing (and even doing that everytime we go through the history) is fundamentally slow, orders of magnitude more than just a tree diff.

意思是：此外，猜（而且每次走历史都要猜一遍）从根本上就慢，比只做一次树比较慢几个数量级。
来源：Petr Baudis，2005-10-22 00:47:43，git 邮件列表「Handling renames.」，https://marc.info/?l=git&m=112994208900736&w=2；存档 `D-22-pasky-1022-handling-renames.txt` 第 46–48 行。

后来他在回信里承认没有数据：

> It's unreliable and it's slow (well, perhaps I should get some numbers to back that out, but given how it is done I take it for granted).

意思是：它不可靠，而且慢（好吧，也许我该找些数字来支持这个说法，但从它的做法看，我认为这是理所当然的）。
来源：Petr Baudis，2005-10-22 01:51:09，git 邮件列表「Re: Handling renames.」，https://marc.info/?l=git&m=112994592731184&w=2；存档 `D-24-pasky-1022-0151.txt` 第 34–35 行。

所以「慢」和「不可靠」这两条，在当时是 Pasky 的判断，信里没有给出测量。本文没有测，也没有查到别处的测量。

合并里的代价有具体的事件。Fredrik Kuivinen 写的 recursive 合并一开始就不处理改名（原话在 §10.6）。他在 2005-10-02 补了一个补丁：

> It will now merge cases where a file was renamed in one branch and modified in the other branch cleanly.

意思是：现在它能干净地合并「一个分支里文件改了名、另一个分支里这个文件被修改」的情形了。
来源：Fredrik Kuivinen，2005-10-02 15:43:07，git 邮件列表「[PATCH] Teach the recursive merge strategy about renames.」，https://marc.info/?l=git&m=112826783030832&w=2；存档 `D-47-fredrik-1002-recursive-renames.txt` 第 16–17 行。

2006-07-08，Johannes Schindelin 在用 C 重写 recursive 合并（§10.7）时说，现成的更快的 `git-merge-tree` 还不能直接换上，原因是：

> BTW we cannot just plug in git-merge-tree yet, because git-merge-tree does not handle renames at all.

意思是：顺便说一句，我们还不能直接换成 git-merge-tree，因为 git-merge-tree 完全不处理改名。
来源：Johannes Schindelin，2006-07-08 16:42:41，git 邮件列表「[WIP] Status update on merge-recursive in C」，https://marc.info/?l=git&m=115237699628676&w=2；存档 `D-57-johannes-0708-status.txt` 第 30–31 行。

### §9.7 这个决定和前面几篇的关系

结论：这一节是本文的读法，不是 Linus 或 Junio 说的话：纯改名不产生新的文件对象，要把改名记进对象，对象里就得带上不属于内容的东西。第二篇 §9.2.3 量过：文件对象的名字只由内容决定，`git mv a.c renamed.c` 之后对象数不变，提交后多出来的只有一个新的根目录对象和一个新的提交对象，文件对象还是原来那一个。所以纯改名在对象库里没有产生新的文件对象，改名只留在目录对象里的一行文件名上。如果要把「这是同一个文件」记进文件对象或目录对象，对象就得带上不属于内容的东西，名字就不再只由内容算出来（C6·版本名没人发号），内容相同的东西也不能再共用一个对象（C1·相邻版本大多相同）。Linus 在 2005-04-14 说的「两个名字相同的对象就是完全相同的，所以它们容易共用」（§9.2）说的就是这个后果。

## §10 转折五：合并从脚本变成内置做法

结论：2005-04-08 Linus 的说法是 Git 不做合并，合并要用别的工具。8 天后（04-16）他把三方合并放进了 index：index 的每一项带一个 stage，`read-tree -m` 读三棵树，三份完全一样的路径自动收拢。04-17 他在内核仓库里做了第一次合并，04-18 内容冲突交给外面的程序处理。之后在 2005-08 到 2005-10 出现了多个共同祖先的合并算法（recursive），在 2005-09 出现了可以换策略的 `git merge`；2006 年 recursive 用 C 重写，2021 年默认策略换成 ort。合并在历史里只留下一个有两个 parent 的提交。

本节邮件的时间同样用存档页面显示的时间（UTC，见 §9 开头）。美国西部时间比它早 7 个小时，所以有些邮件在存档上是后一天。

### §10.1 2005-04-08：最初的说法是 Git 不管合并

结论：Git 出现的第二天（2005-04-08），Linus 在 LKML 上回复 ross 的一封信时说，git 不做合并，合并要用别的版本管理工具；拉取别人的 HEAD 文件会盖掉自己的，自己的提交会留在另一个 HEAD 上。

那封回信里，他先写了「提交」大致是哪几条命令（`update-cache`、`write-tree`、`commit-tree`），又写了用 rsync 推送和拉取。说到拉取时他提醒要先保存自己的 HEAD 文件，因为拉下来的会盖掉它，自己的提交还在，但在另一个 HEAD 上（`C-90-lkml-linus-0408-cat-file-commit-dircache.txt` 第 115–121 行）。接着他说：

> That, btw, is kind of the design. "git" really doesn't care about things like merges. You can use _any_ SCM to do a merge. What "git" does is track directory state (and how you got to that state), and nothing else. It doesn't merge, it doesn't really do a whole lot of _anything_.

意思是：顺便说，这就是设计。「git」确实不在乎合并这类事。你可以用任何版本管理系统去做合并。「git」做的是跟踪目录的状态（以及你是怎么到达那个状态的），除此之外没有别的。它不合并，它真的没做多少事。
来源：Linus Torvalds，2005-04-08（存档页面显示 Fri Apr 08 2005 - 10:50:53 EST），LKML「Re: Kernel SCM saga..」，https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0157.html；存档 `C-90-lkml-linus-0408-cat-file-commit-dircache.txt` 第 123–129 行。

他描述的情形是 C5·历史必然分叉：自己和别人在同一个版本上各自提交，拉取之后历史有两条。当时 Git 的回答是不管，合并交给别的工具。信里的目录名还是 `.dircache`（第 59、65 行）。

### §10.2 2005-04-16：把三方合并放进 index

结论：因为 C5·历史必然分叉 要求两边的改动能合起来，C8·文件上万操作频繁 要求合并不能每次读写几 MB 的数据，要解决的是怎样把共同祖先、我方、对方三个版本放到一处比较，又不付出很大的读写。2005-04-15 晚到 04-16，Linus 的做法是让 index 的每一项带一个 stage（两个二进制位），用 `read-tree -m` 把三棵树读进同一个 index，三份完全一样的路径自动收拢回 stage 0，其余的保留下来，等上层的程序处理。`write-tree` 在还有非 0 stage 的项时拒绝写出树。

起点是 Junio C Hamano 发的一个 Perl 写的 merge-trees 脚本（主题「[PATCH 3/2] merge-trees script for Linus git」，Linus 的回信第 16–20 行引到了它）。Linus 在存档 2005-04-16 05:02:36 的回信里说：

> I'm full of cunning plans, in fact. It turns out that I can do merges even more simply, if I just allow the notion of "state" into an index entry, and allow multiple index entries with the same name as long as they differ in "state".

意思是：其实我满脑子都是主意。我发现，只要允许 index 的一项带有「状态」，并允许同名的多项只要「状态」不同就可以同时存在，合并可以做得更简单。
来源：Linus Torvalds，2005-04-16 05:02:36，git 邮件列表「Re: [PATCH 3/2] merge-trees script for Linus git」，https://marc.info/?l=git&m=111362766931476&w=2；存档 `D-31-linus-0416-0502-cunning-plan.txt` 第 24–27 行。

存档上这封信是 04-16，美国西部时间是 04-15 晚上 10 点左右。他同一封里说「我正在写代码」（第 32 行），两个提交随后在同一个晚上写成：

| 提交 | 作者日期 | 题目 |
|---|---|---|
| `95fd5bf82a` | 2005-04-15T22:51:44-07:00 | Make cache entry comparison take the new "state" flag into account. |
| `d99082e0e3` | 2005-04-15T22:53:45-07:00 | Make "read-tree" merge the trees it reads by giving them consecutive states. |

两个提交的作者都是 Linus Torvalds，日志在 `O1d2-events-1b.log` 第 56–70 行（`95fd5bf82a`）和第 38–55 行（`d99082e0e3`）。第一个提交的说明是：

> This is what allows us to have multiple states of the same file in the index, and what makes it always sort correctly.

意思是：这就是让同一个文件能在 index 里同时有多个状态的东西，也是让它总能正确排序的东西。
来源：Linus Torvalds，2005-04-15T22:51:44-07:00，提交 `95fd5bf82a` 的说明，https://github.com/git/git/commit/95fd5bf82a；存档 `O1d2-events-1b.log` 第 65–66 行。

第二个提交的说明是：

> Normally you'd use state 0 for the "merged" state, and start out with state 1 being "origin", state 2 being "first tree" and state 3 being "second tree".

意思是：通常你用状态 0 表示「已合并」，从状态 1 开始：1 是「原始版」，2 是「第一棵树」，3 是「第二棵树」。
来源：Linus Torvalds，2005-04-15T22:53:45-07:00，提交 `d99082e0e3` 的说明，https://github.com/git/git/commit/d99082e0e3；存档 `O1d2-events-1b.log` 第 47–49 行。

在存档 2005-04-16 06:26:17（美国西部时间 04-15 晚上 11:26，信里自己说「Friday evening at 11PM」）的下一封信里，他把规则写全了。几条规则分开说：index 每一项有两个二进制位的 stage，0 是平常的那个；`read-tree` 读多棵树时，stage 从 0 开始，每读一棵加一，`-m` 的含义变成「从 stage 1 开始」；于是 `read-tree -m <tree1> <tree2> <tree3>` 之后，三棵树的项分别在 stage 1、2、3（以上第 28–42 行）。接着：

> furthermore, "read-tree" has this special-case logic that says: if you see a file that matches in all respects in all three states, it "collapses" back to "stage0".

意思是：此外，`read-tree` 有一条特殊情形的逻辑：如果看到一个文件在三个状态里完全一样，它就「收拢」回 stage 0。
来源：Linus Torvalds，2005-04-16 06:26:17，git 邮件列表「Re: [PATCH 3/2] merge-trees script for Linus git」，https://marc.info/?l=git&m=111363270608902&w=2；存档 `D-32-linus-0416-0626-stages.txt` 第 44–46 行。

还有一条：`write-tree` 看到有不是 stage 0 的项，就不写树，报「unmerged entries」（第 48–50 行）。三个 stage 各是什么：

> differnt stages represent the "result tree" (stage 0, aka "merged"), the original tree (stage 1, aka "orig"), and the two trees you are trying to merge (stage 2 and 3 respectively).

意思是：不同的 stage 分别代表「结果树」（stage 0，叫做已合并）、原来的树（stage 1，叫做原始版）和你要合并的两棵树（分别是 stage 2 和 stage 3）。
来源：同一封信；存档 `D-32-linus-0416-0626-stages.txt` 第 54–56 行（`differnt` 是原文的拼写）。

放在 index 里的理由有两条。第一条是所有合并信息在同一个地方：

> And it's dead _simple_, thanks to having all the merge information in just one place, the same index we always use anyway.

意思是：而且它简单得不能再简单，因为所有合并信息都在同一个地方，就是我们本来每次都在用的那个 index。
来源：同一封信；存档 `D-32-linus-0416-0626-stages.txt` 第 105–107 行。

他同一封信后面还说，这样连单独放合并信息的子目录都不需要，所有信息都在 index 文件里（第 109–111 行）。

第二条是速度。这一天里，他先放宽了「平凡的合并」的范围。06:26 那封信里，他决定只有三处完全相同才收拢（第 92–100 行）。存档 15:28:50 的信里他说睡了一觉之后改了主意：三棵树里只要两棵相同、而且文件在三棵树里都存在，就直接取结果；有文件被增加或删除的情形不动（`D-33-linus-0416-1528.txt` 第 24–29 行）。对应的提交是 `43f91266a4`，作者 Linus Torvalds，作者日期 2005-04-16T09:11:49-07:00，题为 Make 'read-tree' do a few more of the trivial merge cases.（`O1d2-events-1b.log` 第 99 行）。存档 16:36:25 他推出修改版 `read-tree` 时写了为什么要在 `read-tree` 里就合并：

> The reason I do want to merge at all in "read-tree" is that I want to avoid having to write out a huge index-file (it's 1.6MB on the kernel, so if you don't do _any_ trivial merges, it would be 4.8MB after reading three trees) [...]

意思是：我之所以要在 `read-tree` 里就做合并，是因为我不想写出一个巨大的 index 文件（在内核上它是 1.6MB，所以如果一个平凡的合并都不做，读三棵树之后会是 4.8MB）[...]
来源：Linus Torvalds，2005-04-16 16:36:25，git 邮件列表「Re: [PATCH 3/2] merge-trees script for Linus git」，https://marc.info/?l=git&m=111366936614591&w=2；存档 `D-34-linus-0416-1636.txt` 第 33–36 行。

这一封里他还说，修改版仍然比他原来的 tree-diff 算法保守：名字在三个版本里不一样的路径，它不碰（第 22–26 行）。

2005-04-17，Junio 把这套机制写成一份总结，其中讲 stage 1、2、3 各存什么：

> For an unmerged path, instead of recording a single mode/SHA1 pair, the dircache records up to three such pairs; one from tree O in stage 1, A in stage 2, and B in stage 3.

意思是：对一个未合并的路径，dircache 不是记一对模式和 SHA-1，而是最多记三对：来自树 O 的在 stage 1，来自 A 的在 stage 2，来自 B 的在 stage 3。
来源：Junio C Hamano，2005-04-17 10:00:22，git 邮件列表「Summary of "read-tree -m O A B" mechanism」，https://marc.info/?l=git&m=111373206222847&w=2；存档 `D-35-junio-0417-read-tree-summary.txt` 第 55–58 行。

这三项就是第三篇 §7.5 里冲突之后 `git ls-files -s` 打出的编号 1、2、3 的三项（共同祖先、main、topic；表和输出在 §7.5），第三篇 §7.6 引的手册 `git read-tree` 说明里，三棵树的次序和这里一致（共同祖先、当前分支、另一个分支）。第二篇、第三篇里叫「编号」的，就是 2005 年的 stage，含义没变。第三篇 §6.3 里切分支用的是同一个命令的两棵树写法，两棵树的写法什么时候加的，我没有查到。

### §10.3 2005-04-17：内核仓库里的第一次合并

结论：2005-04-17 Linus 手工做了内核仓库里的第一次合并：把 Russell King 的 ARM 树合进来。今天的内核仓库里它是提交 `a4e884a311`，作者日期 2005-04-17T14:47:24-07:00。从 v2.6.12-rc2 到 v2.6.12，一共有 132 个合并提交，由 8 个提交者名字做出，Linus 做了 92 个。

邮件是「First ever real kernel git merge!」。Linus 把每一步命令贴了出来：用 rsync 把 rmk 的仓库的对象拿过来，`merge-base` 找共同祖先，`read-tree -m` 读三棵树，`write-tree` 写出树，`commit-tree` 带两个 `-p` 写出提交，最后把提交名写进 `.git/HEAD`（`D-36-linus-0417-first-merge.txt` 第 21–32 行）。他说明了这次没有冲突：

> NOTE! As expected, this merge had absolutely zero file-level clashes, which is why I could just do the "read-tree -m" followed by a write-tree. But it's a real merge: I had some extra commits in my tree that were not in Russell's tree, and obviously vice versa.

意思是：注意！和预期一样，这次合并没有任何文件级别的冲突，所以我可以只做 `read-tree -m`，然后 `write-tree`。但它是一次真正的合并：我的树里有一些提交不在 Russell 的树里，反过来当然也一样。
来源：Linus Torvalds，2005-04-17 22:10:25，git 邮件列表「First ever real kernel git merge!」，https://marc.info/?l=git&m=111377572329534&w=2；存档 `D-36-linus-0417-first-merge.txt` 第 39–42 行。

同一封信另存了一份 `C-06-marc-linus-first-kernel-merge-0417.txt`，我核对过两份内容相同。他贴出的提交说明是：

> Merge with master.kernel.org:/home/rmk/linux-2.6-rmk.git - ARM changes First ever true git merge. Let's see if it actually works.

意思是：和 master.kernel.org:/home/rmk/linux-2.6-rmk.git 合并：ARM 的改动。第一次真正的 git 合并。看看它是否真的管用。
来源：Linus Torvalds，2005-04-17，同一封信里贴出的提交说明（提交说明是两行，中间隔一个空行），存档 `D-36-linus-0417-first-merge.txt` 第 73–75 行。

今天的内核仓库里能找到这个提交（`O1f-followup.log` 第 3–16 行）：

| 项 | 内容 |
|---|---|
| 提交 | `a4e884a311893b476893739901bed382cd62b4fe` |
| 作者、提交者 | Linus Torvalds，作者日期和提交日期都是 2005-04-17T14:47:24-07:00 |
| 两个 parent | `ce1dc02f76432a46db149241e015a4f782974623` 和 `cc56449f53ba45646c6f0a2edf77c4acb342caed` |
| 题目和说明 | 与邮件里贴的相同 |
| 共同祖先 | `a757e64cfa400391041ed7953f0290c34a820c93`（`git merge-base` 的输出，第 106–107 行） |
| 合并结果和第一个 parent 的差别 | 14 个文件，41 行增加，88 行删除（第 102–103 行） |
| 合并结果和第二个 parent 的差别 | 1 个文件，1 行增加，2 行删除（第 104–105 行） |

来源：这是内核仓库里的提交，我在本地的内核仓库里查的，没有网址；存档 `O1f-followup.log` 第 3–16 行、第 102–107 行。

邮件里贴的提交名和今天仓库里的不一样：邮件里是提交 `5fa17ec1c5`，两个 parent 是 `8173055926` 和 `df4449813c`（`D-36-linus-0417-first-merge.txt` 第 32、68–69 行）；今天仓库里是 `a4e884a311`，parent 是 `ce1dc02f76` 和 `cc56449f53`。题目、说明、时间戳（邮件里是 `1113774444 -0700`，与 14:47:24-07:00 对得上）都一致。名字不同，和 §7.5 里 2005-04-20 的那件事对得上：那天 Linus 把哈希改成对压缩之前的内容算，并把内核和 git 两个仓库都转换了一遍，所有对象的名字都换了。这封邮件写于 04-17，贴的是转换之前的名字。这是把两处材料对起来得出的，转换前后的名字我没有逐个验证。所以表里的 parent 没法和邮件里的逐个对上；按邮件里的写法，第一个 `-p` 是 Linus 自己的 HEAD，第二个是 rmk 的（第 30–31 行），今天仓库里的次序我没有核对。

仓库里最早的 8 个合并提交，按提交者时间升序排（`O1f-followup.log` 第 76–84 行；用 `--date-order` 排得到同样的次序，第 19–26 行）：

| 序号 | 提交 | 谁 | 日期 | 说明（提交题目） |
|---|---|---|---|---|
| 1 | `a4e884a311` | Linus Torvalds | 2005-04-17T14:47:24-07:00 | Merge with master.kernel.org:/home/rmk/linux-2.6-rmk.git - ARM changes |
| 2 | `c46f2ffb9e` | James Bottomley | 2005-04-18T13:45:00-05:00 | merge by hand (scsi_device.h) |
| 3 | `0b2cad2f30` | Linus Torvalds | 2005-04-18T14:25:40-07:00 | Merge SCSI tree from James Bottomley. |
| 4 | `7f907d7486` | Linus Torvalds | 2005-04-18T16:25:10-07:00 | Merge with master.kernel.org:/home/rmk/linux-2.6-rmk.git |
| 5 | `c0698f2f6e` | James Bottomley | 2005-04-18T20:55:09-05:00 | fully merge up to scsi-misc-2.6 |
| 6 | `a9e4820c4c` | Linus Torvalds | 2005-04-19T07:28:57-07:00 | Merge with Greg's USB tree at kernel.org:/pub/scm/linux/kernel/git/gregkh/usb-2.6.git/ |
| 7 | `c79bea07ec` | Linus Torvalds | 2005-04-19T07:31:40-07:00 | Merge master.kernel.org:/pub/scm/linux/kernel/git/gregkh/i2c-2.6.git/ |
| 8 | `c3c661932c` | Linus Torvalds | 2005-04-19T13:12:03-07:00 | Merge with kernel.org:/pub/scm/linux/kernel/git/gregkh/aoe-2.6.git/ |

第一次合并的第二天，James Bottomley（不是 Linus）就做了第 2 个合并，题目里写着「merge by hand」，也就是手工合并。这说明那时已经有 Linus 以外的人在自己的仓库里做合并；他用的是什么命令，日志里没有。

从第一个提交 `1da177e4c3f4`（v2.6.12-rc2）到 v2.6.12，合并提交一共 132 个，提交者名字有 8 个（带邮箱是 9 个）：Linus Torvalds 92，Jeff Garzik 21，Steve French 6，Tony Luck 5，David S. Miller 3，James Bottomley 2，David Woodhouse 2，Christoph Hellwig 1（`O1f-followup.log` 第 85–99 行）。这个 132 就是第二篇 §2.3 的表里「合并提交 132」，同一个数在第二篇 §5.5、§6.5 和 §7 的 C5·历史必然分叉 里被用到（范围同样是从 `1da177e` 之后到 v2.6.12，共 1859 个提交）。

Git 自己的仓库里，最早的有两个 parent 的提交是 `b51ad43140`，作者 Linus Torvalds，2005-04-18T12:12:00-07:00，题为 Merge the new object model thing from Daniel Barkalow；之后是 `54c26fb9d0`（2005-05-03）和 `d0d0d0bd3c`（2005-05-04）（`O1f-followup.log` 第 138–162 行）。它比内核仓库里的第一个合并晚一天。

### §10.4 2005-04-18：内容冲突交给外面的程序

结论：`read-tree -m` 只会收拢三处相同的路径，其余路径要人或程序来判断。2005-04-17 晚（存档 04-18）Linus 提出 `merge-cache <program> <filename>`：对 index 里还没合并的路径，把最多三个版本各写成临时文件，再用这些文件作参数运行指定的程序。04-18 的提交 `839a7a06f3` 加入了第一个这样的脚本 `git-merge-one-file-script`，05-05 的 `67cc5c4ef8` 加入了把它们串起来的 `git-resolve-script`。

起因是 Junio 当时提了一个补丁，让 `checkout-cache -m` 把未合并路径的三个版本写成工作目录里的 `path~1~`、`path~2~`、`path~3~`。Linus 觉得不对：写进工作目录会让上次合并留下的文件被误当成这次的（`D-37-linus-0418-merge-cache-proposal.txt` 第 38–43 行）。他想到的接口是（同一封信第 45–48 行）：

> [...] has any merge entries, unpack all of them (which may be just one file, of course) into up to three separate files (mkstemp()), and then execve the supplied program name with those three files as arguments 1,2,3 (empty argument if no file), and "filename" as argument 4.

意思是：[...] 如果它有任何合并项，就把它们全部解开（可能只有一个文件）成最多三个单独的文件（用 `mkstemp()`），然后用这三个文件作为第 1、2、3 个参数（没有文件就给空参数）、文件名作为第 4 个参数，运行指定的程序。
来源：Linus Torvalds，2005-04-18 02:05:53，git 邮件列表「Re: [PATCH] "checkout-cache -m" writes unmerged contents for each」，https://marc.info/?l=git&m=111378985715781&w=2；存档 `D-37-linus-0418-merge-cache-proposal.txt` 第 51–54 行。

调用的写法是 `merge-cache <program> <filename>`（第 48 行）。所以程序收到的是三个文件加一个路径，共 4 个参数。他当时在信里写了一个很短的 shell 脚本作示例，处理「两边都删了」「只有一边有」「三个版本都在」三种情形（第 58–90 行）。一小时后（存档 03:05:16）他说已经推出去了：

> In all cases you have $1 being "original", $2 being "branch 1", $3 being "branch 2", and $4 being "name in cache".

意思是：所有情形下，$1 是「原始版」，$2 是「分支 1」，$3 是「分支 2」，$4 是「缓存里的名字」。
来源：Linus Torvalds，2005-04-18 03:05:16，同一线程，https://marc.info/?l=git&m=111379341810509&w=2；存档 `D-38-linus-0418-merge-cache-pushed.txt` 第 55–56 行。

同一封信第 25 行说「I pushed the thing out. It was indeed pretty trivial.」（我把它推出去了，确实很简单）。`merge-cache` 本身是哪一个提交加入的，我没有在日志里查到；它后来在 2005-09-07 的 `215a7ad1ef`（Big tool rename.）里改名叫 `merge-index`（`O1d4-events-7to9.log` 第 213–214 行）。

脚本在当天的提交里：

> Add the simple scripts I used to do a merge with content conflicts.

意思是：加入我用来做有内容冲突的合并的那几个简单脚本。
来源：Linus Torvalds，2005-04-18T12:15:10-07:00，提交 `839a7a06f3` 的说明（整条说明只有这一行），https://github.com/git/git/commit/839a7a06f3；存档 `O1d2-events-1b.log` 第 171–177 行。

它加入的是 `git-merge-one-file-script`（第 251–255 行）。提交的脚本内容我没有读，所以不知道和 `D-37` 里的示例脚本有多接近。`git-resolve-script` 在 2005-05-05 加入，提交说明的第一句是：

> Separate out the merge resolve from the actual getting of the data.

意思是：把合并解决的部分，从真正取数据的部分里分出来。
来源：Linus Torvalds，2005-05-05T11:43:30-07:00，提交 `67cc5c4ef8`（题目 Split "git-pull-script" into two parts）的说明，https://github.com/git/git/commit/67cc5c4ef8；存档 `O1d2-events-1b.log` 第 389–390 行。

2005-05-27，Jeff Garzik 问有没有文档说明怎么解决合并冲突。Linus 的回答是：

> Dang. Not really. I've always done them just by hand.

意思是：糟糕。没有。我一直都是手工做的。
来源：Linus Torvalds，2005-05-27 05:15:43，git 邮件列表「Re: resolving merge conflicts?」，https://marc.info/?l=git&m=111717083330162&w=2；存档 `D-39-linus-0527-resolving-conflicts.txt` 第 21 行。

接着他写了怎么继续：改好文件后 `git-update-cache`，再重新跑 `git-merge-cache git-merge-one-file-script -a`（第 27–30 行）。他还说一个更友好的 `git-resolve-script` 可以用 `-o`，让它尽量多合并，不在第一个失败处就退出（第 38–43 行）。`git-resolve-script` 里写了什么，我没有读。

### §10.5 2005-04-26 到 04-27：一个共同祖先不够的情形

结论：Bram Cohen 在 2005-04-27 发了「The criss-cross merge case」，指出只取一个共同祖先做三方合并，在两个分支互相合并过的情形下会产生不必要的冲突，甚至合错。Linus 在前一天已经说过，他和 git 取的是整个项目一个共同祖先的做法；Daniel Barkalow 的回复是：Git 核心能给出所有共同祖先，缺的是合并工具。

Linus 的立场在 2005-04-26 的「Merge with git-pasky II.」线程里（比 Bram 的 criss-cross 帖早一天）。他说：

> I think the only original source that makes sense is the least common parent for the whole _project_, exactly because other files have done things that may or may not depend on the history of the file you're merging.

意思是：我认为唯一合理的原始版本，是整个项目的最近公共祖先，因为别的文件做过的事，可能依赖也可能不依赖你要合并的这个文件的历史。
来源：Linus Torvalds，2005-04-26 20:58:44，git 邮件列表「Re: Merge with git-pasky II.」，https://marc.info/?l=git&m=111454901913661&w=2；存档 `D-14-linus-0426-2058.txt` 第 72–75 行。

他接着说「I (and thus git) really takes a "whole project" approach.」（我（也就是 git）取的是整个项目的做法，第 77 行）。同一线程里 21:25:02 的另一封信，他说了对合并的看法，合并里重要的是什么：

> In other words, the important part is the _trivial_ part: the naming of the parents, and keeping track of their relationship. Not the clashes.

意思是：换句话说，重要的是平凡的那部分：给 parent 命名，并记住它们的关系。不是冲突。
来源：Linus Torvalds，2005-04-26 21:25:02，git 邮件列表「Re: Merge with git-pasky II.」，https://marc.info/?l=git&m=111455060110955&w=2；存档 `D-15-linus-0426-2125-trivial-part.txt` 第 42–43 行。

第二天（存档 2005-04-27 20:25:18）Bram 发帖，用一张图说明问题：A 是起点；B 和 C 从 A 分出去，B 改了第 8 行，C 改了第 3 行；D 和 E 都是 B 与 C 合并出来的，D 又改了第 8 行，E 又改了第 3 行；现在要合并 D 和 E。他写道：

> The problem is that there's no single ancestor for the three-way merge which does the right thing.

意思是：问题在于，没有哪一个单独的祖先能让三方合并做出正确的结果。
来源：Bram Cohen，2005-04-27 20:25:18，git 邮件列表「The criss-cross merge case」，https://marc.info/?l=git&m=111463358500362&w=2；存档 `D-41-bram-0427-criss-cross.txt` 第 52–53 行。

选 B 会在 C 改的那一行产生不必要的冲突；选 C 会在 B 改的那一行产生不必要的冲突；选 A 两行都冲突（第 53–58 行）。他还说，如果后来的修改是对更早修改的撤销，选 B 或 C 会合出错的结果（第 60–64 行）。他批评 git：

> The way Git handles this currently is very bad, because it forces the common ancestor to be from the same snapshot across all files, so this problem will happen if the modifications are made even in different files, [...]

意思是：Git 目前的处理方式很糟，因为它强制所有文件的共同祖先来自同一个快照，所以即使修改发生在不同的文件里，这个问题也会出现，[...]
来源：同一封信；存档 `D-41-bram-0427-criss-cross.txt` 第 72–74 行。

他建议为每个文件单独找最近公共祖先（Monotone 的做法），或者用不需要单一祖先的算法（第 75–78 行）。同一天 23:32:08 Daniel Barkalow 回复：

> The git core is perfectly sufficient for getting all LCAs or per-file best LCAs; merge-base doesn't bother, currently, because the deficiencies of "merge" (a.k.a. diff3) are worse than the issues with chosing a suboptimal LCA.

意思是：git 核心完全能够给出所有的最近公共祖先，或者每个文件的最优最近公共祖先；`merge-base` 目前没有做，是因为「merge」（也就是 diff3）的缺陷比选了一个不是最优的最近公共祖先带来的问题更大。
来源：Daniel Barkalow，2005-04-27 23:32:08，git 邮件列表「Re: The criss-cross merge case」，https://marc.info/?l=git&m=111464483019654&w=2；存档 `D-42-barkalow-0427-criss-cross.txt` 第 25–28 行。

他还说，现有的合并对 Linux 内核够用，因为两边的补丁通常要么无关，要么相同，否则就是真冲突（第 34–38 行）。

### §10.6 2005-08 到 2005-10：章鱼合并、可以换的策略、recursive

结论：2005 年 8 月到 10 月，合并从一个脚本变成了可以换策略的框架。Junio 先做了合并三个以上 parent 的 octopus（08-20）；Barkalow 和 Fredrik Kuivinen 分别提出处理多个共同祖先的做法（08-25、08-26）；Junio 在 09-09 到 09-11 做出 `git merge` 和 `-s` 选项；Fredrik 的算法起初叫 `fredrik`，09-13 改名叫 `recursive`；10-02 补上了对改名的处理。

先是 octopus。2005-08-20，Junio 发了「[PATCH] Infamous 'octopus merge'」：

> This script uses the list of heads and their origin multi-head "git fetch" left in the $GIT_DIR/FETCH_HEAD file, and makes an octopus merge on top of the current HEAD using them.

意思是：这个脚本用多头的 `git fetch` 留在 `$GIT_DIR/FETCH_HEAD` 文件里的头和它们的来源列表，在当前 HEAD 之上做一次 octopus 合并。
来源：Junio C Hamano，2005-08-20 18:25:28，git 邮件列表「[PATCH] Infamous 'octopus merge'」，https://marc.info/?l=git&m=112456233432261&w=2；存档 `D-51-junio-0820-octopus.txt` 第 16–18 行。

octopus 合并是一次合并多于两个头，提交里就有多于两行 parent。后来 `git merge` 的说明里写：给多于一个 `<remote>`，就是在做 octopus（`D-52-junio-0909-merge-driver.txt` 第 77–78 行）。

2005-08-25，Daniel Barkalow 发「[RFC] Looking at multiple ancestors in merge」，要解决的是他描述的「撤销被丢掉」的问题：有两个候选共同祖先时，取一个能看到撤销，取另一个看不到（第 22–37 行）。

> My theory is that we should handle merges by passing all of the ancestors to read-tree, and having it use the following additions to the rules for trivial merges:

意思是：我的想法是，处理合并时把所有祖先都传给 `read-tree`，并在平凡合并的规则里加上下面几条：
来源：Daniel Barkalow，2005-08-25 03:32:19，git 邮件列表「[RFC] Looking at multiple ancestors in merge」，https://marc.info/?l=git&m=112494054924323&w=2；存档 `D-43-barkalow-0825-multi-ancestors.txt` 第 46–48 行。

两条规则是：任何一个祖先和某一边相同，就不用那一边；两边都被排除了，就不做平凡合并（第 50–51 行）。2005-08-26，Fredrik Kuivinen 发了另一种做法，「[RFC, PATCH] A new merge algorithm (EXPERIMENTAL)」：

> What this algorithm does is to _merge_ the common ancestors, in this case B and C, into a temporary tree lets call it T.

意思是：这个算法做的是把共同祖先（这里是 B 和 C）先合并成一棵临时的树，叫它 T。
来源：Fredrik Kuivinen，2005-08-26 18:47:31，git 邮件列表「[RFC, PATCH] A new merge algorithm (EXPERIMENTAL)」，https://marc.info/?l=git&m=112508217017427&w=2；存档 `D-44-fredrik-0826-new-merge-algorithm.txt` 第 48–50 行。

然后用 T 当共同祖先去合并 D 和 E（第 50–52 行）。他用 Python 写（第 30–31 行：`Its all written in Python, at least version 2.4 is required.`）。他统计了这种情形有多少：

> In real numbers it is as follows: In Linus' kernel tree there are 5996 commits. 400 of those have more than one parent. Of those 400 merge commits 4 have more than one shared head.

意思是：用实际的数字说：在 Linus 的内核树里有 5996 个提交，其中 400 个有多于一个 parent，这 400 个合并提交里有 4 个有多于一个共同的头。
来源：同一封信；存档 `D-44-fredrik-0826-new-merge-algorithm.txt` 第 95–97 行。

这个数是 2005-08 的统计，和 §10.3 数到 v2.6.12 为止的 132 个不是同一个范围。他还写明这个算法起初对树的变化一点也不处理：

> It does _not_ do anything smart with respect to tree changes. So with respect to file renames, directory renames etc it wont be any better than the current git-resolve-script.

意思是：对于树本身的变化，它没有做任何聪明的处理。所以说到文件改名、目录改名等等，它不会比现在的 git-resolve-script 更好。
来源：同一封信；存档 `D-44-fredrik-0826-new-merge-algorithm.txt` 第 24–26 行。

所以 recursive 一开始并不是为改名设计的，它要处理的是共同祖先不唯一。他自己的疑问是「复杂度增加值得吗」（第 111–113 行）。Linus 在 2005-08-27 回复：

> I am of two minds on this. I hate the notion of a more complex merge. But at the same time, it clearly is a very interesting case when we do have multiple possible shared parents, and I think that at the very least we should warn the user.

意思是：对这件事我有两种想法。我讨厌更复杂的合并这个想法。但同时，当有多个可能的共同 parent 时，这显然是个很有意思的情形，我认为至少应该警告用户。
来源：Linus Torvalds，2005-08-27 00:38:21，git 邮件列表「Re: [RFC, PATCH] A new merge algorithm (EXPERIMENTAL)」，https://marc.info/?l=git&m=112510311625218&w=2；存档 `D-45-linus-0827-reply.txt` 第 31–34 行。

同一封信后面他还说，用人们不太熟的 Python 是一个麻烦（第 45–46 行）。

2005-09-09，Junio 发「[RFH] Merge driver」，宣布 `git-merge`：

> A proposed merge driver 'git-merge' is in the proposed updates branch.  This is intended to be the top-level user interface to the merge machinery which drives multiple merge strategy scripts, [...]

意思是：一个合并驱动程序「git-merge」已经在待定更新分支里。它是合并机制的最上层用户接口，驱动多个合并策略脚本，[...]
来源：Junio C Hamano，2005-09-09 07:44:40，git 邮件列表「[RFH] Merge driver」，https://marc.info/?l=git&m=112625189717552&w=2；存档 `D-52-junio-0909-merge-driver.txt` 第 35–38 行。

选哪个策略用 `-s`：

> use that merge strategy; can be given more than once to specify them in the order they should be tried.

意思是：用这个合并策略；可以给多次，按应该尝试的次序指定。
来源：同一封信里 `git-merge` 的用法说明；存档 `D-52-junio-0909-merge-driver.txt` 第 67–68 行。

2005-09-11，他在「Unified merge driver pushed out to "master" branch」里说：

> I've pushed out the 'git merge' along with Daniel's read-tree updates and your 'base on merge of bases' merge strategy driver in the "master" branch.

意思是：我把「git merge」连同 Daniel 对 `read-tree` 的更新，以及你那个「以共同祖先合并结果为基础」的合并策略驱动，推到了「master」分支。
来源：Junio C Hamano，2005-09-11 02:54:19，git 邮件列表「Unified merge driver pushed out to "master" branch」，https://marc.info/?l=git&m=112643062132072&w=2；存档 `D-53-junio-0911-unified-merge.txt` 第 16–18 行。

这一版加入仓库的提交是 `91063bbc6c`，作者 Junio C Hamano，作者日期 2005-09-08T13:47:12-07:00，提交日期 2005-09-10T18:30:41-07:00，题为 Multi-backend merge driver.，一次加入了 `git-merge.sh`、`git-merge-resolve.sh`、`git-merge-octopus.sh`（`O1d2-events-1b.log` 第 314–378 行）。说明里写：

> If the heads being merged are simple fast-forwards, it acts the same way as the current 'git resolve'.  Otherwise, it tries different merge strategies and takes the result from the one that succeeded auto-merging, if there is any.

意思是：如果被合并的头只是简单的快进，它的行为和现在的 `git resolve` 相同。否则，它会尝试不同的合并策略，从自动合并成功的那一个里取结果，如果有的话。
来源：Junio C Hamano，2005-09-08（提交日期 09-10），提交 `91063bbc6c` 的说明，https://github.com/git/git/commit/91063bbc6c；存档 `O1d2-events-1b.log` 第 325–328 行。

说明里还规定了策略程序的写法（第 336–366 行）：程序叫 `git-merge-<strategy>`，参数是若干共同祖先、`--`、当前头和若干要合并的头；成功自动合并就以 0 退出，留下冲突就以 1 退出，别的退出码表示它处理不了这种合并。

Fredrik 的算法在这个框架里先叫 `fredrik`：提交 `720d150c48`，作者 Junio C Hamano，2005-09-10T17:46:27-07:00，题为 Add a new merge strategy by Fredrik Kuivinen.（`O1d2-events-1b.log` 第 283 行）。Junio 要求在 0.99.7 发布前换个好名字，Fredrik 在 2005-09-13 的补丁里引用了这句话并回答：

> One request before we hit 0.99.7 (this Saturday) when the name will be cast in stone is to christen it better than 'fredrik' which was what I did as a tentative measure.

意思是：有一个请求：在 0.99.7（这个星期六）发布、名字定下来之前，给它起个比「fredrik」更好的名字，「fredrik」是我临时起的。
来源：Junio C Hamano，2005-09-12（14:58:31 -0700），由 Fredrik Kuivinen 在 2005-09-13 06:22:26 的邮件里引用，git 邮件列表「[PATCH] Rename the 'fredrik' merge strategy to 'recursive'.」，https://marc.info/?l=git&m=112659260017502&w=2；存档 `D-46-fredrik-0913-rename-recursive.txt` 第 19–21 行。

Fredrik 的回答是「I have thought about that too. Is 'git-merge-recursive.py' a good enough name?」（我也想过这个。『git-merge-recursive.py』这个名字够好吗？第 25–26 行）。改名的提交是 `e4cf17ce0d`，作者 Fredrik Kuivinen，作者日期 2005-09-13T08:22:26+02:00，Junio 的提交日期 2005-09-13T00:20:54-07:00，题为 [PATCH] Rename the 'fredrik' merge strategy to 'recursive'.（`O1d2-events-1b.log` 第 203–209 行）。他为什么选「recursive」这个名字，我没有找到他的解释；10-02 的补丁里的 `merge` 函数在合并共同祖先时会调用自己（`D-47-fredrik-1002-recursive-renames.txt` 第 111–123 行的代码），这可能就是名字的来由，这一句是我的推测。

2005-10-02，Fredrik 的补丁让 recursive 处理改名（原话见 §9.6）。他说在内核的历史仓库里，有 409 个合并提交有多于一个共同祖先；用 recursive，其中 26 个合并得不干净，其余合并得干净且结果对；用 `resolve` 有 73 个不干净，另有 5 个合并得干净但结果和实际提交的不一样（第 48–55 行）。

### §10.7 成为默认，改写成 C，再被换掉

结论：2005-11 Linus 第一次遇到真正的改名冲突，试了 recursive 之后建议把它设成默认，Junio 发了一个把两个头的默认策略从 `resolve` 改成 `recursive` 的 RFC 补丁；这个补丁有没有合入、什么时候合入，我没有查到。2006 年 recursive 被用 C 重写，GIT 1.4.3（2006-10-18）里换成了 C 版本，Python 版留作 `recursive-old`。2021-11-15 的 Git 2.34.0 把默认策略从 recursive 换成了 ort。

2005-11-07，Linus 遇到了第一个真正的改名冲突，试了 recursive，结果合得很好（`D-48-junio-1108-0013-recursive-default.txt` 第 22–26 行引他的话）。他接着建议：

> I'd almost suggest making "recursive" the default. I'm a bit nervous about it, but knowing how it works would probably put most of that to rest.

意思是：我几乎要建议把「recursive」设成默认。我对此有点紧张，不过了解它是怎么工作的，大概能消除大部分担心。
来源：Linus Torvalds，2005-11-07（原信 08:48:06 -0800，我没有存这封原信），由 Fredrik Kuivinen 引用，再由 Junio C Hamano 在 2005-11-08 00:13:38 的信里二次引用，git 邮件列表「Re: Comments on recursive merge..」，https://marc.info/?l=git&m=113140883307188&w=2；存档 `D-48-junio-1108-0013-recursive-default.txt` 第 36–38 行。

Junio 回答，要看它对日常的平凡合并是不是够快（第 40–41 行）。Linus 回信（存档 2005-11-08 00:33:56）说：

> The _really_ trivial in-index case triggers for me pretty often, but I haven't done any statistics. It might be only 50% of the time.

意思是：真正平凡的、在 index 里就能完成的情形，对我来说触发得相当频繁，不过我没有做过统计。可能只有 50% 的时候。
来源：Linus Torvalds，2005-11-08 00:33:56，git 邮件列表「Re: Comments on recursive merge..」，https://marc.info/?l=git&m=113141014610269&w=2；存档 `D-49-linus-1108-0033.txt` 第 27–29 行。

我的理解是，他说的「在 index 里就能完成的情形」就是 §10.2 里 `read-tree` 收拢的那部分；这一句是我的理解，他没有这样解释。Junio 当天（存档 16:21:28）发了「[RFC/PATCH] Make git-recursive the default strategy for git-pull.」：

> It changes the hardcoded default merge strategy for two-head git-pull from resolve to recursive.

意思是：它把两个头的 `git-pull` 写死的默认合并策略，从 resolve 改成 recursive。
来源：Junio C Hamano，2005-11-08 16:21:28，git 邮件列表「[RFC/PATCH] Make git-recursive the default strategy for git-pull.」，https://marc.info/?l=git&m=113146690403928&w=2；存档 `D-50-junio-1108-pull-default-recursive.txt` 第 18–19 行。

补丁同时加了两个配置项 `pull.twohead` 和 `pull.octopus`，让人可以改回 `resolve`，或者先试 `resolve`、失败再试 `recursive`（第 21–39 行）。这是 RFC，也就是征求意见的补丁。我在材料里没有查到它是否合入、哪一个版本开始生效。

C 重写。2006-06-26，Alex Riesen 发「CFT: merge-recursive in C」：

> [...] to start the effort of converting Fredriks git-merge-recursive to C. At the moment it is the only one annoyingly slow thing there.

意思是：[...] 开始把 Fredrik 的 git-merge-recursive 转成 C 的工作。目前它是那里唯一一个慢得让人烦的东西。
来源：Alex Riesen，2006-06-26 23:38:38，git 邮件列表「CFT: merge-recursive in C」，https://marc.info/?l=git&m=115136631915071&w=2；存档 `D-54-alex-0626-merge-recursive-C.txt` 第 19–20 行。

2006-07-08，Johannes Schindelin 接着做，署名「Brought to you by Alex Riesen and Dscho」（`D-57-johannes-0708-status.txt` 第 42 行）。这一版进仓库的提交是 `6d297f8137`，作者 Johannes Schindelin，作者日期 2006-07-08T18:42:41+02:00，Junio 的提交日期 2006-07-13T23:10:19-07:00，题为 Status update on merge-recursive in C（`O1d2-events-1b.log` 第 213–219 行）。他说：

> For impatient people: yes, it passes all the tests, and yes, according to the evil test Alex did, it is faster than the Python script.

意思是：给没耐心的人：是的，它通过了所有测试；是的，按 Alex 做的那个恶意测试，它比 Python 脚本快。
来源：Johannes Schindelin，2006-07-08 16:42:41，git 邮件列表「[WIP] Status update on merge-recursive in C」，https://marc.info/?l=git&m=115237699628676&w=2；存档 `D-57-johannes-0708-status.txt` 第 20–21 行。

2006-08-09，他在 `next` 分支上做了对比：C 版本（叫 `-recur`）和 Python 版本（`-recursive`）在 1017 个只有两个 parent 的合并上，除了 9 个以外 index 都相同，这 9 个不同是因为共同祖先的次序不同（`D-58-johannes-0809-merge-recur-status.txt` 第 21–28 行）。速度：

> Now, on average, -recur takes 0.1 seconds on average, spending only 9.9% of what -recursive takes (on average).

意思是：现在平均来看，`-recur` 平均用 0.1 秒，只花 `-recursive` 平均用时的 9.9%。
来源：Johannes Schindelin，2006-08-09 21:02:51，git 邮件列表「merge-recur status」，https://marc.info/?l=git&m=115515739020533&w=2；存档 `D-58-johannes-0809-merge-recur-status.txt` 第 60–61 行。

2006-08-10，Junio 的公告里说它在 `next` 分支：

> A new merge strategy, merge-recur, which is a rewrite of merge-recursive in C, by Johannes and Alex.

意思是：一个新的合并策略 merge-recur，是 merge-recursive 的 C 重写，作者是 Johannes 和 Alex。
来源：Junio C Hamano，2006-08-10 01:29:30，LKML「What's in git.git, and announcing GIT 1.4.2-rc4」，https://marc.info/?l=git&m=115517361312444&w=2；存档 `D-59-junio-0810-whats-in-git.txt` 第 66–67 行。

过渡期里愿意试的人要自己加 `-s recur`（2006-10-02 的说明，`D-60-junio-1002-recur-plan.txt` 第 23–26 行：想站在最前沿的人可以在命令行加 `-s recur`，或者在配置里写 `merge.twohead = recur`，这就是当时鼓励大家做的）。2006-10-18 的 GIT 1.4.3 公告：

> git-merge-recursive was replaced by a rewritten implemention in C.  The original Python implementation is available as "recursive-old" strategy for now, but hopefully we can remove it in the next cycle.

意思是：git-merge-recursive 被一个用 C 重写的实现替换了。原来的 Python 实现暂时作为「recursive-old」策略保留，但希望下个周期能删掉。
来源：Junio C Hamano，2006-10-18 23:53:22，LKML「[ANNOUNCE] GIT 1.4.3」，https://marc.info/?l=git&m=116121562819473&w=2；存档 `D-61-junio-1018-git-1.4.3.txt` 第 45–48 行。

Python 版什么时候真的删掉的，我没有查。

ort。2021-11-15 的 Git 2.34.0 发布公告里写：

> The `ort` strategy is used instead of `recursive` as the default merge strategy.

意思是：默认的合并策略从 `recursive` 换成了 `ort` 策略。
来源：Junio C Hamano，2021-11-15 17:25:49，git 邮件列表「[ANNOUNCE] Git v2.34.0」，https://marc.info/?l=git&m=163699727001492&w=2；存档 `D-62-junio-2021-git-2.34.0.txt` 第 91–92 行。

同样的句子也在 Git 仓库里的 2.34.0 发行说明里（`D-64-relnotes-2.34.0.txt` 第 20–21 行）。ort 是什么、谁写的，这一部分没有查；第三篇 §7.3 里今天的 Git 合并时打印的 `Merge made by the 'ort' strategy.` 就是这一个。

### §10.8 合并在历史里只留下什么

结论：这一节是本文的读法，不是当事人说的话，依据是 Linus 在 2005-04-26 说的几句。合并在历史里只留下一样东西：一个有两个 parent 的提交。用哪个策略算出的内容、有没有人手工改过，提交里都没有记。第三篇 §7.3 用 `git cat-file -p HEAD` 打印了合并提交（`H4b-merge-files.log` 第 44–51 行）：一行 `tree`、两行 `parent`、`author`、`committer` 和一行说明，没有哪一行写策略；§7.5 里手工解决冲突后提交的 `c8b5707` 同样有两行 parent。Linus 那天写的是：

> The important part of a merge is not how it handles conflicts (which need to be verified by a human anyway if they are at all interesting), but that it should meld the history together right so that you have a new solid base for future merges.

意思是：合并重要的部分不是它怎么处理冲突（有意思的冲突本来就需要人来核对），而是它应该把历史接起来接对，让你对以后的合并有一个新的稳固的基础。
来源：Linus Torvalds，2005-04-26 21:25:02，git 邮件列表「Re: Merge with git-pasky II.」，https://marc.info/?l=git&m=111455060110955&w=2；存档 `D-15-linus-0426-2125-trivial-part.txt` 第 37–40 行。

另一句，谈的是用什么策略：

> And I'd like to point out (again) that git doesn't actually care what merge strategy the user uses.

意思是：我想（再次）指出，git 实际上不在乎用户用什么合并策略。
来源：Linus Torvalds，2005-04-26 20:58:44，git 邮件列表「Re: Merge with git-pasky II.」，https://marc.info/?l=git&m=111454901913661&w=2；存档 `D-14-linus-0426-2058.txt` 第 63–64 行。

对应第二篇的硬条件：提交里的 parent 行是 C2·版本要记来源 的内容，它记着一个版本是从哪几个版本来的；C5·历史必然分叉 要求分叉的历史以后能合起来，而合起来之后的下一次合并，要靠这两行 parent 找共同祖先（第三篇 §7.1）。内容怎么合是上层的事，所以 recursive、ort、手工解决，在历史里看起来是同一种提交；§10.6、§10.7 里换的是产生合并结果的程序，我读到的材料里没有提到提交的格式因此改变。

### §10.9 这一节的时间表

结论：下表按日期列出本节的事，提交的日期是作者日期，邮件的日期是存档显示的日期（UTC）。

| 日期 | 事 | 谁 | 提交或邮件存档 |
|---|---|---|---|
| 2005-04-08 | 说 git 不做合并 | Linus Torvalds | `C-90-lkml-linus-0408-cat-file-commit-dircache.txt` |
| 2005-04-15 | index 项加 stage 的两个提交 | Linus Torvalds | `95fd5bf82a`、`d99082e0e3` |
| 2005-04-16 | 提出把合并放进 index；写出规则；平凡情形扩大 | Linus Torvalds | `D-31-linus-0416-0502-cunning-plan.txt`、`D-32-linus-0416-0626-stages.txt`、`D-33-linus-0416-1528.txt`、`D-34-linus-0416-1636.txt`；提交 `43f91266a4` |
| 2005-04-17 | 总结 `read-tree -m O A B` | Junio C Hamano | `D-35-junio-0417-read-tree-summary.txt` |
| 2005-04-17 | 内核仓库第一次合并 | Linus Torvalds | `D-36-linus-0417-first-merge.txt`；提交 `a4e884a311` |
| 2005-04-18 | 提出并推出 `merge-cache`；加入 `git-merge-one-file-script`；git 自己第一个两个 parent 的提交 | Linus Torvalds | `D-37-linus-0418-merge-cache-proposal.txt`、`D-38-linus-0418-merge-cache-pushed.txt`；提交 `839a7a06f3`、`b51ad43140` |
| 2005-04-26、04-27 | 整个项目取同一个共同祖先；criss-cross 问题；回复 | Linus Torvalds、Bram Cohen、Daniel Barkalow | `D-14-linus-0426-2058.txt`、`D-15-linus-0426-2125-trivial-part.txt`、`D-41-bram-0427-criss-cross.txt`、`D-42-barkalow-0427-criss-cross.txt` |
| 2005-05-05 | 加入 `git-resolve-script` | Linus Torvalds | 提交 `67cc5c4ef8` |
| 2005-05-27 | 描述怎么解决冲突 | Linus Torvalds | `D-39-linus-0527-resolving-conflicts.txt` |
| 2005-08-20 | octopus 合并脚本 | Junio C Hamano | `D-51-junio-0820-octopus.txt` |
| 2005-08-25 | 让 `read-tree` 看多个祖先 | Daniel Barkalow | `D-43-barkalow-0825-multi-ancestors.txt` |
| 2005-08-26、08-27 | 新的合并算法（Python）；回复 | Fredrik Kuivinen、Linus Torvalds | `D-44-fredrik-0826-new-merge-algorithm.txt`、`D-45-linus-0827-reply.txt` |
| 2005-09-08 到 09-11 | `git merge` 和 `-s` 策略；加入 `fredrik` 策略 | Junio C Hamano | `D-52-junio-0909-merge-driver.txt`、`D-53-junio-0911-unified-merge.txt`；提交 `91063bbc6c`、`720d150c48` |
| 2005-09-13 | `fredrik` 改名 `recursive` | Fredrik Kuivinen | `D-46-fredrik-0913-rename-recursive.txt`；提交 `e4cf17ce0d` |
| 2005-10-02 | recursive 处理改名 | Fredrik Kuivinen | `D-47-fredrik-1002-recursive-renames.txt` |
| 2005-11-07、11-08 | 建议默认用 recursive；RFC 补丁 | Linus Torvalds、Junio C Hamano | `D-48-junio-1108-0013-recursive-default.txt`、`D-49-linus-1108-0033.txt`、`D-50-junio-1108-pull-default-recursive.txt` |
| 2006-06-26 | 开始用 C 重写 | Alex Riesen | `D-54-alex-0626-merge-recursive-C.txt` |
| 2006-07-08 | C 版本的进度；进仓库 | Johannes Schindelin | `D-57-johannes-0708-status.txt`；提交 `6d297f8137` |
| 2006-08-09、08-10 | 速度和结果对比；merge-recur 进 `next` | Johannes Schindelin、Junio C Hamano | `D-58-johannes-0809-merge-recur-status.txt`、`D-59-junio-0810-whats-in-git.txt` |
| 2006-10-18 | GIT 1.4.3：C 版本替换 Python 版，旧版叫 recursive-old | Junio C Hamano | `D-61-junio-1018-git-1.4.3.txt` |
| 2021-11-15 | Git 2.34.0：默认策略换成 ort | Junio C Hamano | `D-62-junio-2021-git-2.34.0.txt`、`D-64-relnotes-2.34.0.txt` |

## §11 转折六：打包文件

结论：打包文件不是为了省磁盘空间做的。2005 年 4 月，Linus 还说磁盘是最便宜的资源，并反对 Chris Mason 把对象合并存放的补丁；邮件里的直接起因是 2005-06-25 kernel.org 用 rsync 同步大量小文件，同步变得很慢，Linus 当天说要做一对 pack / unpack 命令，次日给出能用的实现和数字。差异压缩是在做打包文件时一并做进去的。对象的名字在这件事里没有变。

### §11.1 之前：每个对象一个文件

结论：打包文件出现之前，每个对象存成一个文件，文件名就是对象的名字（第三篇 §0.1）。这种存法在 2005 年 4 月已经有人量过占多少地方，但几组数字量的东西不一样：有的是单个对象的字节数，有的是文件系统占用，有的没有说明。下面先列出来，再往下读。

因为 C1·相邻版本大多相同，相邻两个提交的树对象内容几乎一样，但每个提交都要写一个完整的新树对象。Linus 在 2005-04-09 量过这个开销，那时树对象还不是分层的（一个树对象列出整棵树的所有文件）：

> In other words, each "commit" file is very small and cheap, but since almost every commit will also imply a totally new tree-file, "git" is going to have an overhead of half a megabyte per commit. Oops.

意思是：也就是说，每个「提交」文件很小、很便宜，但几乎每个提交都意味着一个全新的树文件，所以 git 每个提交要多出半兆字节的开销。糟糕。
来源：Linus Torvalds，2005-04-09，LKML「Re: more git updates..」，https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0440.html；存档 `C-99-lkml-linus-0409-kernel-numbers.txt` 第 113–117 行。

这封邮件里他随后提出把树对象改成两层（第 161–173 行）。分层树对象的来历本文不在这里展开。三天后（2005-04-12）他给出的是树已经分层之后的数字：

> [...] and a test-run of 198 patches from Andrew) is 111MB. In other words, adding 198 "full" new kernels only grew the archive by 9MB (that's all "actual disk usage" btw - the files themselves are smaller, but since they all end up taking up a full disk block..)

意思是：[……] 和 Andrew 的 198 个补丁的试跑）一共 111MB。也就是说，加进 198 个「完整」的新内核，只让库多了 9MB（这都是「实际磁盘占用」，顺便说一句：文件本身更小，但它们每个都要占一整个磁盘块）。
来源：Linus Torvalds，2005-04-12，LKML「Re: Re: more git updates..」，https://lkml.iu.edu/hypermail/linux/kernel/0504.1/1430.html；存档 `C-105-lkml-linus-0412-commit-401-bytes.txt` 第 135–141 行。（句子开头在第 133 行：199 个版本的完整 .git 目录，其中一个是 2.6.12-rc2，另 198 个是 Andrew 的补丁试跑。引文从第 135 行起。）

这里的 111MB 他自己写明是磁盘实际占用，即文件系统占用，含每个文件取整到整块的部分。同一封邮件第 127–131 行说，只放一个版本（2.6.12-rc2）的 .git 是 102MB。

2005-04-16，内核仓库的第一个提交没有导入完整历史，提交说明里写了原因：

> [...] archive of that later if we want to, and in the meantime it's about 3.2GB when imported into git - space that would just make the early git days unnecessarily complicated, when we don't have a lot of good [...]

意思是：[……] 以后想要的话可以另建一个「历史」的 git 库，眼下导入 git 之后它大约有 3.2GB —— 这些空间会让早期的 git 日子没必要地复杂，而我们还没有太多好的基础设施 [……]
来源：Linus Torvalds，2005-04-16T15:20:36-07:00，提交说明（Linux 内核仓库，提交 1da177e4c3），https://github.com/torvalds/linux/commit/1da177e4c3f41524e886b7f1b8a0c1fc7321cac2；存档 `O1e-kernel.log` 第 12–14 行（另一份存档 `C-11-kernel-initial-commit-1da177e4-message.txt` 第 10–12 行）。

这个 3.2GB 是 Linus 的估计，提交说明没有写怎么量的、量的是内容还是磁盘占用。我没有查到别的来源能确认这个数字。

同一时期，Chris Mason（git 邮件列表上的一位贡献者，邮件地址在 suse.com 域名下）给 git 写过一个把多个对象合并存放的补丁（见 §11.2），他也量过两组数字。下表把这些数字放在一起：

| 日期 | 谁 | 数字 | 量的是什么 | 出处 |
|---|---|---|---|---|
| 2005-04-09 | Linus | 一个树对象未压缩 950,874 字节，压缩后 462,546 字节 | 单个对象的字节数，不是文件系统占用 | `C-99-lkml-linus-0409-kernel-numbers.txt` 第 103–111 行 |
| 2005-04-12 | Linus | 一个版本 102MB；199 个版本 111MB | 他写明是实际磁盘占用 | `C-105-lkml-linus-0412-commit-401-bytes.txt` 第 127–141 行 |
| 2005-04-16 | Linus | 完整历史约 3.2GB | 没有说明 | `O1e-kernel.log` 第 12–14 行 |
| 2005-04-21 | Mason | 2.6.11 树加 100 个补丁，不打包 99MB，打包 62MB | 邮件没有说明怎么量 | `E-44-mason-multi-item-packed-root.txt` 第 32–33 行 |
| 2005-04-22 写，04-25 邮件引用 | Mason | 他标为「28k commits」的内核历史，FS size 2,675,408k，打包后 1,723,820k；04-25 又改到 1,614,376k | 他标的是 FS size，即文件系统占用 | `E-03-multi-item-packed-files.txt` 第 24–25、36 行 |

表里没有一个数字是「内核历史所有对象内容的总字节数」。我没有查到这样的数字（Mason 的是文件系统占用，Linus 的 3.2GB 来源不明）。后面说「占多少」的地方，都按上表的口径。

### §11.2 2005 年 4 月：有人提出把对象合并存放，Linus 反对

结论：2005-04-21，Chris Mason 发了一个补丁，把多个对象合并存放进一个文件。Linus 当天回信反对，理由有四条：合并存放会连带让文件更频繁地换新；要针对某一种文件系统的块大小优化；磁盘空间是最便宜的资源，真正的代价是磁盘寻道；而且不用差异存储很难再改善，现在的做法很简单。他反对的是 Mason 这种按空间合并的做法，没有说过永远不要打包，也没有反对差异存储。

Mason 的补丁提出时，对象文件已经是「先算名字、再压缩」的（见 §11.7）。他在邮件里写了动机：

> eventually someone mentions tiny files and space fragmentation.  Now that git object names are decoupled from their compression, it's easier to consider a a variety of compression algorithms.  [...]

意思是：到最后总有人提到小文件和空间碎片。现在 git 的对象名已经和它们的压缩方式脱钩，所以更容易考虑各种压缩算法了。[……]
来源：Chris Mason，2005-04-21，git 邮件列表「[PATCH] multi item packed files」，https://marc.info/?l=git&m=111409654625966&w=2；存档 `E-44-mason-multi-item-packed-root.txt` 第 14–16 行。（原文第 14 行以 eventually 开头，上一句在第 13 行；原文里 `a a` 是重复的，保留。）

他的做法在同一封邮件第 26–31 行：新增一种叫 packed 的对象类型；新对象先攒在缓冲里，到大约 32k 就写成一个 packed 对象；再为里面每个对象的 sha1 文件名各建一个指向它的硬链接；读文件时，`read_sha1_file` 认得 packed 对象并在里面查找。他的测试结果在第 32–33 行：2.6.11 树加 100 个补丁，不打包时 .git 是 99MB，打包后 62MB。邮件没有说这两个数字怎么量的。

Linus 在 28 分钟后回了第一封（存档时间 2005-04-21 15:41:12，Mason 的是 15:13:13）。他先说这样合并看不出能省多少：

> See? Your "packing in space" ends up also resulting in "packing in time", and you didn't actually win anything.

意思是：看见了吗？你的「按空间打包」最后也变成了「按时间打包」，你其实什么也没赢到。
来源：Linus Torvalds，2005-04-21，git 邮件列表「Re: [PATCH] multi item packed files」，https://marc.info/?l=git&m=111409804300337&w=2；存档 `E-45-linus-careful-0421.txt` 第 26–27 行。

这句话前面的论证（第 20–25 行）是：打包文件里有的对象改了、有的没改，这个文件就得整个换成新的，所以这个打包文件换新的次数，比其中任何一个对象都多。接着他说这个做法不是只赚不亏：

> Wrong. You most definitely _can_ lose: you end up having to optimize for one particular filesystem blocking size, and you'll lose on any other filesystem. And you'll lose on the special filesystem of "network traffic", which is byte-granular.

意思是：错。你完全可能吃亏：你最后得针对某一种文件系统的块大小去优化，换一种文件系统就吃亏。而且在「网络传输」这种特殊的文件系统上也吃亏，因为它是按字节算的。
来源：Linus Torvalds，2005-04-21，git 邮件列表「Re: [PATCH] multi item packed files」，https://marc.info/?l=git&m=111409804300337&w=2；存档 `E-45-linus-careful-0421.txt` 第 35–38 行。

邮件最后一段说了他的整体态度：

> I don't want to pee on peoples parades, and I'm all for gathering numbers, but the thing is, the current git isn't actually all that bad, and I guarantee that it's hard to make it better without using delta representation. And the current thing is really really simple.

意思是：我不想扫大家的兴，我也赞成多收集数字，但问题是，现在的 git 其实没那么糟，而且我保证不用差异表示的话很难做得更好。何况现在这个做法非常非常简单。
来源：Linus Torvalds，2005-04-21，git 邮件列表「Re: [PATCH] multi item packed files」，https://marc.info/?l=git&m=111409804300337&w=2；存档 `E-45-linus-careful-0421.txt` 第 39–42 行。

同一天 22:47（存档时间），Mason 说 git 对几乎所有文件系统都是最坏情形（E-46 第 14–21 行引的 Mason 的话里列了三条：目录里文件多、小文件浪费空间、常一起读的文件散在整个磁盘上）。Linus 的回答是：

> [...] fact I really do believe that the biggest downside _by_far_ in diskspace utilization is the _seek_ costs, not the space itself. Let's face it, anybody who wants three years of kernel archives and thinks that 3GB of disk is too much, has some serious problems.

意思是：[……] 事实上，我真的相信，在磁盘空间使用上最大的坏处，远远超过其他的，是寻道的代价，不是空间本身。说实话，想要三年的内核存档、却觉得 3GB 磁盘太多的人，自己有很严重的问题。
来源：Linus Torvalds，2005-04-21，git 邮件列表「Re: [PATCH] multi item packed files」，https://marc.info/?l=git&m=111412354009673&w=2；存档 `E-46-linus-disk-cheap-0421.txt` 第 43–46 行（第一个词 fact 前面的 `in` 在第 42 行末尾）。（前一句在第 41–42 行：「所以是的，有点浪费，但浪费的是周围最便宜的资源：磁盘空间」，原文是 `So yes, it's a bit wasteful. But it's wasteful of what is absolutely the cheapest resource around: disk space.`）

第二天 2005-04-22 16:22（存档时间），Mason 又说把文件按顺序读也会让 IO 摊得太散，Linus 回答可以把仓库按「离当前 HEAD 多远」排序后复制一遍，让最近的对象挨在一起（第 17–25 行），并说这种办法行得通的原因：

> we don't do no steenking delta's, and don't have deep "chains" of data to follow. The longest chain we ever have is just a few deep, and it's trivial to just encourage the filesystem to have recent things together.

意思是：我们不做什么该死的差异，也没有很深的数据「链」要跟着读。我们有过的最长的链也就几层深，让文件系统把最近的东西放在一起很容易。
来源：Linus Torvalds，2005-04-22，git 邮件列表「Re: [PATCH] multi item packed files」，https://marc.info/?l=git&m=111418684225347&w=2；存档 `E-47-linus-no-deltas-0422.txt` 第 27–29 行。

他在这句话里说的「链」指什么，邮件没有展开；能确定的是，这一天 git 还没有差异对象。

这一节要分清的几点：

1. 他反对的是 Mason 的具体做法：把一次 update-cache 放进去的对象合并成一个新对象，并用硬链接指回。理由是换新次数和块大小两条（E-45），不是说「不应该打包」。
2. 他同时说，不用差异表示很难再改善（E-45 第 40–42 行）。Mason 的补丁只做合并，不做差异。
3. 他认为空间不是主要问题，寻道才是（E-46 第 43–46 行）；他给的对策是复制时按距 HEAD 的远近排序（E-47 第 17–25 行），不是打包。
4. 常见的说法是「Linus 一开始反对打包」，这不准确：他反对的是这个补丁的做法，并且说要做得更好得靠差异表示。

4 月 25 日 Mason 回信给了前面表里的数字，并说他把补丁改了：头部列出每个子文件的 sha1 和偏移，每个子文件单独压缩，提交也放进去（E-03 第 30–34 行）。他在信末说，自己不建议把它用在除了跑分以外的任何事上（第 58–60 行）。我没有查到这个补丁被合并进 git 的记录，也没有查到 Linus 对这封邮件的回信。

### §11.3 2005 年 5 月：差异对象

结论：2005-05-12，Nicolas Pitre 发补丁，让对象库里能放「差异对象」：一个对象只存它和另一个对象的差，用时再还原。Linus 在 5 月 18 日对相关讨论的评价是：他最喜欢这套补丁的一点，是它和历史无关，一个对象可以拿任何别的对象当基。代码在 5 月 19 日和 20 日进了仓库（a310d43494、e002a16ba5）。这种放在文件系统里的差异对象，6 月 28 日被打包文件取代（§11.6）。

因为 C1·相邻版本大多相同，库里有大量内容几乎一样的对象，每个整份存放；要解决的是这些重复的内容占地方，所以 Pitre 引入了差异对象。这是邮件里他的做法，不是本文的推断。邮件第 12–19 行说：补丁加了 `git-mkdelta` 命令，给它一串对象，它就建出差异链；`-d` 参数限制链的最大深度，深度为 0 时把给定对象全部还原成原样。第 20–23 行说，另有一个 `git-deltafy-script` 脚本，对整个仓库把每个文件和它之前的各个版本做差异。他提醒第 24–27 行：`fsck-cache` 还不认差异对象，检查前要先还原。

他的数字是这样的：

> [...] I tested a tar of the .git/objects directory from git's git repository.  This is to estimate the real data size without the filesystem block round up. The undeltafied repository created a 1708kb tar file while the deltafied repository created a 1173kb tar file.  [...]

意思是：[……] 我测的是 git 自己的 git 仓库的 .git/objects 目录打成的 tar。这是为了估出不含文件系统块取整的真实数据大小。没做差异的仓库打出 1708kb 的 tar 文件，做了差异的仓库打出 1173kb 的 tar 文件。[……]
来源：Nicolas Pitre，2005-05-12，git 邮件列表「[PATCH] improved delta support for git」，https://marc.info/?l=git&m=111587004902021&w=2；存档 `E-13-pitre-improved-delta-support.txt` 第 32–35 行。

这组数字量的是 git 自己的仓库，不是内核；而且按他自己的话，是 tar 文件大小，不含文件系统的块取整，所以和 §11.1 表里的文件系统占用不能直接比。他在第 30–32 行请有整个内核历史的人量一下空间和速度。邮件标题里是「improved」，说明在这之前已经有过差异相关的讨论；更早的补丁我没有查到。

5 月 17 日，Dan Holmsand 在列表上试了几种选基的办法（E-48 第 14–28 行是 Linus 回信里引的他的话）：差异大小不超过新版本的 10%，对已是差异的对象就用它的基再做差异，树对象也一样处理。Linus 5 月 18 日回信：

> One of the things I liked best about the delta patches was that it is history-neutral, and can happily delta an object against any other random object, in the same tree, in a future tree, or in a past tree.

意思是：我最喜欢这些差异补丁的一点是它和历史无关，可以乐意地拿任何别的随便一个对象来做差异的基，不管在同一棵树里、将来的树里还是过去的树里。
来源：Linus Torvalds，2005-05-18，git 邮件列表「Re: [PATCH] improved delta support for git」，https://marc.info/?l=git&m=111643072228305&w=2；存档 `E-48-linus-re-improved-delta-0518.txt` 第 31–33 行。

他同时写了这样做的代价：

> Now, that's a very expensive thing to do, since it changes the question of "which object should I delta against" from O(1) to O(n) (where "n" is tyhe total number of objects), and thus the whole deltafication from O(n) to O(n**2), [...]

意思是：这样做很贵，因为它把「该拿哪个对象当基」这个问题从 O(1) 变成了 O(n)（n 是对象总数），于是整个做差异的过程从 O(n) 变成 O(n**2)，[……]
来源：Linus Torvalds，2005-05-18，git 邮件列表「Re: [PATCH] improved delta support for git」，https://marc.info/?l=git&m=111643072228305&w=2；存档 `E-48-linus-re-improved-delta-0518.txt` 第 37–40 行。

这封信第 58–62 行接着说，长期来看可以增量地做，代价是一个对象一旦找到了过去的差异，就不再拿将来的对象重做。这里的「选哪个对象当基」，就是 §11.8 末尾要说的 pack-heuristics 文档讲的问题。

代码进仓库的两个提交（作者日期是 Pitre 的时区，提交日期是 Linus 的）：

| 提交 | 作者日期 | 提交日期 | 主题 | 加的文件 |
|---|---|---|---|---|
| a310d43494 | 2005-05-19 10:27:14 -0400 | 2005-05-19 08:56:22 -0700 | [PATCH] Deltification library work by Nicolas Pitre. | `diff-delta.c`、`patch-delta.c`、`delta.h`、`test-delta.c` |
| e002a16ba5 | 2005-05-20 17:00:23 -0400 | 2005-05-20 15:41:45 -0700 | [PATCH] delta creation | `mkdelta.c`、`git-deltafy-script` |

来源：`O1d3-events-6.log` 第 3–27、30–54 行。`diff-delta.c` 和 `patch-delta.c` 在 `a310d43494` 里同时加入（日志第 171–178 行）。

> This patch adds the basic library functions to create and replay delta information.  Also included is a test-delta utility to validate the code.

意思是：这个补丁加入创建和重放差异信息的基本库函数。另外带了一个 test-delta 工具来验证代码。
来源：Nicolas Pitre，2005-05-19T10:27:14-04:00，提交说明，https://github.com/git/git/commit/a310d43494；存档 `O1d3-events-6.log` 第 39–41 行。

> This adds the ability to actually create delta objects using a new tool: git-mkdelta.  It uses an ordered list of potential objects to deltafy against earlier objects in the list.  [...]

意思是：这个提交加入真正创建差异对象的能力，用一个新工具：git-mkdelta。它用一份有序的候选对象列表，让后面的对象对列表里更早的对象做差异。[……]
来源：Nicolas Pitre，2005-05-20T17:00:23-04:00，提交说明，https://github.com/git/git/commit/e002a16ba5；存档 `O1d3-events-6.log` 第 12–14 行。

`diff-delta.c` 的文件头说它的很多部分取自 LibXDiff 0.10（E-13 第 47–56 行，a310d43494 的提交说明第 43 行也说 diff-delta 基于 Davide Libenzi 写的 LibXDiff）。

### §11.4 2005-06-25：镜像同步因为小文件变慢

结论：2005-06-25，David S. Miller 和 Jeff Garzik 在 git 列表上说，kernel.org 用 rsync 把各人的 git 目录同步到镜像，要扫描的文件和目录项太多，同步要一个多小时。Linus 当天回答：rsync 用来做原型很好，但它不能随规模扩大；他想做一对 pack / unpack 命令，只打包两个提交之间需要的对象。这是打包文件的直接起因，起因里没有磁盘空间。

因为 C8·文件上万操作频繁，一个仓库里的对象文件数随提交数一直增长，而每个对象一个文件，同步时文件系统要一个个看过去。本文的读法是：这一条在 2005 年已经从「一次操作要多快」变成了「同步一整个目录要多久」。邮件里的话如下。

Miller 问怎么才能对 kernel.org 友好一些，他说他常常删掉自己的目录重新建：

> That mostly works fine here on my local systems, but I know this brings the master.org mirroring system to it's knees.  So what is the [...]

意思是：这在我本地的机器上大体没问题，但我知道这会让 master.org 镜像系统不堪重负。那么 [……]
来源：David S. Miller，2005-06-25，git 邮件列表「kernel.org and GIT tree rebuilding」，https://marc.info/?l=git&m=111967328611632&w=2；存档 `E-49-davem-kernelorg-rebuilding.txt` 第 15–16 行。

他在第 25–27 行说，他在 master.kernel.org 上的树更新，有时要一个小时才传到 rsync.kernel.org，之后他才能请 Linus 来拉。Garzik 当天回信，说这不是改变做法能解决的：

> This is all due to the rsync sweeps, which have to scan metric tons of inodes and dentries.  Orders of magnitude over the pre-git days.

意思是：这全是 rsync 扫描造成的，它得扫过海量的 inode 和目录项。比没有 git 的时候多了几个数量级。
来源：Jeff Garzik，2005-06-25，git 邮件列表「Re: kernel.org and GIT tree rebuilding」，https://marc.info/?l=git&m=111967453517496&w=2；存档 `E-50-garzik-rsync-sweeps.txt` 第 32–33 行。

前面第 28–31 行他说，这是 kernel.org 上所有 git 内核树的累计效果，他自己的非 git 改动从 master 传到镜像也要一个多小时。第 36–37 行他还说，冷缓存时 git 对他的磁盘负担很重。

Linus 的回信（存档时间 2005-06-25 5:23:05）：

> Well, the real solution is to use a git-aware protocol, not rsync. rsync is wonderful for prototyping, and I wanted to make the database rsync'able for that reason, but it clearly doesn't scale.

意思是：嗯，真正的办法是用懂 git 的协议，而不是 rsync。rsync 做原型很好，我就是为此才想让这个数据库能被 rsync 同步，但它显然不能随规模扩大。
来源：Linus Torvalds，2005-06-25，git 邮件列表「Re: kernel.org and GIT tree rebuilding」，https://marc.info/?l=git&m=111967720228172&w=2；存档 `E-51-linus-pack-unpack-0625.txt` 第 16–18 行。

> I think I'll make a "pack"/"unpack" pair that just packs all the necessary objects between two commits. [...]

意思是：我想我会做一对「pack」/「unpack」，只把两个提交之间所有必要的对象打成一包。[……]
来源：Linus Torvalds，2005-06-25，git 邮件列表「Re: kernel.org and GIT tree rebuilding」，https://marc.info/?l=git&m=111967720228172&w=2；存档 `E-51-linus-pack-unpack-0625.txt` 第 19–20 行。

后面一句（第 20–23 行）是：这样同步对象文件，只要 `git-pack OLD..NEW | ssh other-end git-unpack` 就够了，看起来很容易做。

Garzik 接着问，这对同步一批 git 树是不是最好的办法。Linus 的回信（存档时间 6:16:12）给了一个大概的方案：他刚提交了一个让 `git-rev-list` 加上 `--objects` 参数的小改动，这样除了提交，树和文件内容的差别也能列出来。然后他说：

> Now, the secondary advantage of this is that once you don't use rsync as the mirroring method, you can now change the filesystem object database layout. In particular, the packing thing that Chris Mason was working on at some point suddenly becomes a lot more viable.

意思是：这样做的第二个好处是，一旦不再用 rsync 做镜像，你就可以改文件系统上对象库的布局。特别是 Chris Mason 之前做过的那个打包的东西，一下子可行多了。
来源：Linus Torvalds，2005-06-25，git 邮件列表「Re: kernel.org and GIT tree rebuilding」，https://marc.info/?l=git&m=111968031816936&w=2；存档 `E-52-linus-rough-plan-0625.txt` 第 41–44 行。

括号里他还写（第 45–50 行）：可以把所有「历史」对象做成一个打包的块，这也是一种有效的归档格式；每周左右打包一次，平时只保留最近一周的「一个对象一个文件」。

日期说明：存档页面上这三封信都是 2005-06-25。Linus 那几封信的 Message-ID 里嵌着 `0506242208`、`0506242257` 这样的数字，看上去是发信时的本地时间，那样的话他是 24 日晚上写的。这一点是我的推测；正文按存档页面的日期。

这一节能确定的是：Linus 是在回答镜像问题时提出 pack / unpack 的，Mason 的合并存放是他在说「不用 rsync 就可以改磁盘布局」时重新提到的。把镜像问题归到 C8·文件上万操作频繁，是本文的读法。

### §11.5 2005-06-26：打包文件的设计和数字

结论：2005-06-26，Linus 在列表上公布了 `git-pack-objects` 和 `git-unpack-objects` 的用法，并给了数字。设计上有三点：一个打包文件不依赖包外的任何对象；差异压缩只在包内做；索引按对象名可以随机访问，所以也能当归档格式用。对 git 自己的仓库，17MB 的 `.git/objects` 打成 1.3 到 2.0MB 的包；对内核，选不同的窗口大小，包在 59 到 77MB 之间，耗时从 2 分多钟到近 21 分钟。

因为要解决镜像的小文件问题（§11.4），而库里又有 C1·相邻版本大多相同 带来的重复内容，Linus 把对象打成一个文件，并在文件内部做差异。他在 2005-06-26 的邮件里这样解释为什么不用简单的 tar：

> [...] I wanted these pack-files to be independent (ie they do _not_ depend on any objects outside of the pack-file), but within the objects described in the pack I cna do delta-compression.

意思是：[……] 我想让这些打包文件是独立的（也就是说它们不依赖打包文件之外的任何对象），但在包里描述的这些对象之间，我可以做差异压缩。
来源：Linus Torvalds，2005-06-26，git 邮件列表「Re: kernel.org and GIT tree rebuilding」，https://marc.info/?l=git&m=111980398608991&w=2；存档 `E-53-linus-pack-announce-0626.txt` 第 32–34 行。（原文 `cna` 是笔误，保留。）

他把它和 Pitre 的、Mason 的做法比较：

> I actually like this approach better than having delta-objects in the filesystem. Partly because the pack-file is self-contained, partly because it also solves the fs blocking issue, yet is still efficient to look up the results without having hardlinks etc to duplicate objects virtually.

意思是：我其实更喜欢这个办法，胜过在文件系统里放差异对象。一部分原因是打包文件是自成一体的，一部分原因是它也解决了文件系统块的问题，同时查起结果来依然高效，不用靠硬链接之类的办法把对象虚拟地复制。
来源：Linus Torvalds，2005-06-26，git 邮件列表「Re: kernel.org and GIT tree rebuilding」，https://marc.info/?l=git&m=111980398608991&w=2；存档 `E-53-linus-pack-announce-0626.txt` 第 89–92 行。

后两行（第 93–94 行）说，按「归档」手工打包的话，也没有 Chris 的打包做法的那些缺点。他还把这个格式设计成可以当「历史」格式用，不只是搬对象的方式（第 80–84 行），并说明了索引为什么要这样设计：

> [...] to be "random-access" by object name. So the index is in fact a binary tree (well, sorted array, so the lookup degenerates into a binary search) with a top-level index splitting up the contents based on the first byte (the same way the filesystem layout does).

意思是：[……] 要能按对象名「随机访问」。所以索引其实是一棵二叉树（准确说是排好序的数组，所以查找退化成二分查找），顶层再有一个索引，按第一个字节把内容分段（和文件系统的目录布局是同一个办法）。
来源：Linus Torvalds，2005-06-26，git 邮件列表「Re: kernel.org and GIT tree rebuilding」，https://marc.info/?l=git&m=111980398608991&w=2；存档 `E-53-linus-pack-announce-0626.txt` 第 101–104 行。（句子在第 100 行开头：`because I wanted to be able to use it as an archival format, I needed it`。）

第三篇 §8.1 里 `.idx` 文件有一个 256 项的扇出表，那就是这里说的按第一个字节分段的顶层索引；这是把两处对上，本文的读法，邮件里没有这样写。

他当时的数字，先是 git 自己的仓库（3656 个对象；原邮件里 `du -sh .git/objects` 是 17M，这是 du 量的磁盘占用；`out.pack` 和 `out.idx` 的大小是 `ls -lh` 列的文件大小）：

| 窗口 | 深度 | `out.pack` | `out.idx` | 用时（real） |
|---|---|---|---|---|
| 默认（10，见 E-54 第 44 行） | 默认（10，见 E-53 第 63–64 行） | 2.0M | 87K | 3.779s |
| 100 | 默认 | 1.6M | 87K | 11.953s |
| 100 | 100 | 1.3M | 87K | 12.374s |

来源：`E-53-linus-pack-announce-0626.txt` 第 38–72 行。窗口是每个对象和排在它前面多少个对象比较差异，深度是差异链最长几层（定义见 pack-heuristics 文档，存档 `E-01-pack-heuristics.txt` 第 261–263、277 行）。三个命令的输入都是 `git-rev-list --objects HEAD`。

再是内核。数字分散在 6 月 26 日的三封信里：

| 窗口 | 深度 | 包大小 | 用时 | 出处 |
|---|---|---|---|---|
| 100 | 没有写 | 「70MB or so」 | 「about fifteen minutes」 | `E-53-linus-pack-announce-0626.txt` 第 74–77 行 |
| 10（默认） | 没有写 | 77MB | 2m21s | `E-54-linus-pack-numbers-0626.txt` 第 44–45 行 |
| 20 | 没有写 | 71MB | 3m36s | `E-54-linus-pack-numbers-0626.txt` 第 45–46 行 |
| 100 | 没有写 | 62M | 11m54s | `E-54-linus-pack-numbers-0626.txt` 第 47 行 |
| 200 | 200 | 59M | 20m59s | `E-54-linus-pack-numbers-0626.txt` 第 48–49 行 |
| 10，加了按名字排序（见下） | 没有写 | 59M | 没有写 | `E-55-linus-name-hash-0626.txt` 第 23–25 行 |

同一个窗口 100，两封信的数字不一样（70MB 对 62M，约 15 分钟对 11 分 54 秒）。两封信都没说测的是不是同一个 HEAD、同一台机器的同一次运行，我无法判断差在哪，两个都写出来。

打包前的对照，在 E-54 里：

> This is all for the current HEAD, which takes up 264M the "traditional" git way and takes 141M without any deltas, just packed tightly with no filesystem blocking.

意思是：这都是对当前 HEAD 说的，它按「传统」的 git 办法占 264M，不做任何差异、只是紧紧地打包而不受文件系统块影响，是 141M。
来源：Linus Torvalds，2005-06-26，git 邮件列表「Re: kernel.org and GIT tree rebuilding」，https://marc.info/?l=git&m=111982207502412&w=2；存档 `E-54-linus-pack-numbers-0626.txt` 第 51–53 行。

按他的话，264M 是文件系统上一个对象一个文件的占用，141M 是不含文件系统块取整、不做差异的大小，所以 264M 到 141M 是块取整的部分，141M 到 59–77M 才是差异压缩省下的。这个拆分是我把他这句话和上面的表合起来算的，邮件里没有这样分过。

他在 21:40 的这封信（E-54 第 20–24 行）说，找「拿哪个对象去做差异」是最难的地方，现在的办法很笨：按大小排序，和「相近」的对象比。22:34 的信（E-55）加了一个办法，办法是这样的：

> [...] and you just pick some random one, namely the first one that was used to reach the entry. Then, you might sort the objects on a hash based on the name, and get tons of cheap deltas close-by.

意思是：[……] 随便挑一个名字，就是第一个用来走到这个条目的名字。然后按这个名字的哈希给对象排序，就能让一大批便宜的差异挨在一起。
来源：Linus Torvalds，2005-06-26，git 邮件列表「Re: kernel.org and GIT tree rebuilding」，https://marc.info/?l=git&m=111982515723532&w=2；存档 `E-55-linus-name-hash-0626.txt` 第 19–22 行。（前面第 18–20 行是：「嘿。如果你别把『名字』看得太认真，这其实很容易」。）

关于包的性质，E-54 第 74–77 行说包是完全不可变的：包不能追加，要再多打就要重做一个或新建一个；第 59–64 行说不必打一个巨大的包，每隔几个月新打一个增量包就行；第 65–69 行说包是 fsck 的天然边界，在包里找到的对象不必再往下查可达性。

代码在 2005-06-25 就进了仓库，早于 6 月 26 日的邮件：

> This is kind of like a tar-ball for a set of objects, ready to be shipped off to another end.  Alternatively, you could use is as a packed representation of the object database directly, if you changed "read_sha1_file()" to read these kinds of packs.

意思是：这有点像一组对象的 tar 包，可以直接送到另一头去。另外，如果你把 `read_sha1_file()` 改成能读这种包，也可以直接把它当对象库的打包表示来用。
来源：Linus Torvalds，2005-06-25T14:42:43-07:00，提交说明（提交 c323ac7d9c，加入 `pack-objects.c`），https://github.com/git/git/commit/c323ac7d9c；存档 `O1d3-events-6.log` 第 93–96 行。（原文 `use is` 是笔误，保留。）

> The latter is partiularly useful to generate a "packed history", ie you could pack up your old history efficiently, but still have it available (at a performance hit, of course).

意思是：后一种做法对生成「打包的历史」特别有用，也就是你可以高效地把旧历史打包起来，同时仍然能读它（当然会慢一点）。
来源：Linus Torvalds，2005-06-25T14:42:43-07:00，提交说明（提交 c323ac7d9c），https://github.com/git/git/commit/c323ac7d9c；存档 `O1d3-events-6.log` 第 98–100 行。（原文 `partiularly` 是笔误，保留。）

> I haven't actually written an unpacker yet, so the end result has not been verified in any way yet.  I obviously always write bug-free code, so it just has to work, no?

意思是：我其实还没写解包的程序，所以结果还没有以任何方式验证过。我当然总是写没有 bug 的代码，所以它肯定能用，不是吗？
来源：Linus Torvalds，2005-06-25T14:42:43-07:00，提交说明（提交 c323ac7d9c），https://github.com/git/git/commit/c323ac7d9c；存档 `O1d3-events-6.log` 第 102–104 行。

同一天 15:27:14 -0700，加入 `unpack-objects.c` 的第一个提交（bad50dc80f），主题「First cut at git-unpack-objects」：

> So far it just reads the header and generates the list of objects. It also sorts them by the order they are written in the pack file, since that ends up being the same order we got them originally, and is thus "most recent first".

意思是：目前它只读头部，生成对象列表。它还按对象在打包文件里写入的顺序给它们排序，因为那最终就是我们最初拿到它们的顺序，所以是「最近的在前」。
来源：Linus Torvalds，2005-06-25T15:27:14-07:00，提交说明（提交 bad50dc80f，加入 `unpack-objects.c`），https://github.com/git/git/commit/bad50dc80f；存档 `O1d3-events-6.log` 第 120–124 行。

那时候读包的代码还没写（E-53 第 85–88 行：他说还不要把原来的对象删掉，因为还没写「在对象目录里找不到就去包里读」的代码）。包文件格式的说明文档 `Documentation/technical/pack-format.txt`，是 Junio 在 2006-04-07T02:07:40-07:00 加的（提交 9760662f1a，`O1d3-events-6.log` 第 149–164 行），提交说明说是「按大家的要求」同 pack-heuristics 一起加的。

### §11.6 之后一周：差异对象被拿掉，增量打包

结论：2005-06-28，Linus 在列表上宣布 git 不再支持放在对象目录里的差异对象，因为 git 已经能直接读打包文件；用了差异对象的人要先把仓库还原再升级。2005-07-03，他又改了 `git-pack-objects`，让包的文件名带上它包含的所有对象名的 SHA-1，并加了 `git repack` 和只打包还没打包的对象的参数，这样可以每周增量打一次包。这一周之内，§11.3 的差异对象被打包文件取代，打包文件也从「搬对象的格式」变成了对象库自己的存放方式。

因为差异对象放在对象目录里，要靠读对象的代码一层层还原，而 §11.5 的打包文件已经把差异放在包内、自成一体，Linus 就不再维护两套。6 月 28 日的信里：

> In other words, if you have delta objects, you need to un-deltify your repository _before_ you upgrade your git binaries, or they won't be able to read your objects any more.

意思是：也就是说，如果你有差异对象，就得在升级 git 程序之前把你的仓库还原成没有差异的，否则新程序就读不了你的对象了。
来源：Linus Torvalds，2005-06-28，git 邮件列表「CAREFUL! No more delta object support!」，https://marc.info/?l=git&m=111992118625101&w=2；存档 `E-06-linus-careful-no-more-delta.txt` 第 15–17 行。

（原文里 `_before_` 带下划线强调，引文保留。）

> The reason? The new git understands packed files natively, which ends up being a much bigger win in many many ways.

意思是：原因？新的 git 能直接读打包文件，这最后在很多很多方面是大得多的好处。
来源：Linus Torvalds，2005-06-28，git 邮件列表「CAREFUL! No more delta object support!」，https://marc.info/?l=git&m=111992118625101&w=2；存档 `E-06-linus-careful-no-more-delta.txt` 第 18–19 行。

这封信（第 20–22 行）还提醒，打包文件是很新的东西，要小心用，可以在另一个仓库里试。试法在第 28–47 行：对 git 自己的仓库跑 `git-rev-list --objects HEAD | git-pack-objects --window=50 --depth=50 out`，得到 89K 的 `out.idx` 和 1.3M 的 `out.pack`，再把它们放到一个新建仓库的 `.git/objects/pack` 下。第 56–58 行他对比：原来的 `.git/objects/` 是 17MB，现在是 1.3MB 的包加 90kB 的索引。第 59–63、68–70 行列了当时的限制：`git-fsck-cache` 还不认包，包只装提交和它能到达的东西（标签和 `refs` 要另外复制），用 rsync 和 `git-local-pull` 同步不再合适。

日期说明：存档页面是 2005-06-28 1:14:40；邮件里 `ls` 的时间戳是「Jun 27 17:59」，所以发信的本地时间看上去是 6 月 27 日傍晚。正文用存档页面的日期。我没有查到「git 能直接读打包文件」是哪个提交加的；邮件第 25–27 行只提到更新到有「csum-file: fix missing buf pointer update」这个提交之后的版本才能用。

7 月 3 日的信，标题是「"Incremental packs"」，说明为什么包的名字要变：

> One big user-visible change: in order to allow multiple packs, where the pack-name itself does not cause clashes when you rsync them between repositories, I changed git-pack-objects to add the SHA1 of all the objects added to the pack to the name.

意思是：一个用户看得见的大改动：为了允许有多个包，并且在仓库之间用 rsync 同步时包名本身不会冲突，我改了 git-pack-objects，把加进这个包的所有对象的 SHA1 加到名字里。
来源：Linus Torvalds，2005-07-03，git 邮件列表「"Incremental packs"」，https://marc.info/?l=git&m=112043168020684&w=2；存档 `E-11-incremental-packs.txt` 第 17–20 行。

> Look at "git repack" for all the small details if you care, but basically it's designed so that you can run "git repack" on a git archive every week, and it will create pack-files of any new data.

意思是：想看细节就去看「git repack」，但基本的设计是：你可以每周在一个 git 库上跑一次「git repack」，它会为新的数据创建打包文件。
来源：Linus Torvalds，2005-07-03，git 邮件列表「"Incremental packs"」，https://marc.info/?l=git&m=112043168020684&w=2；存档 `E-11-incremental-packs.txt` 第 41–43 行。

包名由对象名的 SHA-1 算出（第 23–25 行：`pack-xyz.idx` 和 `pack-xyz.pack`），`git-rev-list --unpacked` 和 `git-pack-objects --incremental` 只处理还没进包的东西（第 29–33 行），`git-prune-packed` 删掉已经在包里的松散对象（第 44–48 行，信里说确认包可靠之后才能用）。他在第 49–54 行写，包按内容命名，所以可以像普通对象文件一样分发，这样就能去掉「一百万个小文件」的现象。

两天后 2005-07-05T17:08:02 -0700，他加了一个 `git-show-index` 小工具，用来看包的索引（提交 0271611e39，`O1d3-events-6.log` 第 131–146 行），提交说明说它「在调试零大小压缩问题时非常有用」。

### §11.7 这件事里对象的名字没有变

结论：从 2005 年 4 月到 7 月，对象的存放方式变了好几次（松散文件、合并存放、差异对象、打包文件），对象的名字一直是它内容的 SHA-1，没有因为存放方式而变。这一节是本文对上面材料的解读，不是引文。

先看名字是怎么算的。最初的 README 写的是：

> The SHA1 hash is always the hash of the _compressed_ object, not the original one.

意思是：SHA1 哈希永远是压缩后的对象的哈希，不是原始对象的哈希。
来源：Linus Torvalds，2005-04-07，第一个提交里的 README，https://raw.githubusercontent.com/git/git/e83c5163316f89bfbde7d9ab23ca2e25604af290/README；存档 `O1-first-README.txt` 第 32–33 行。

按这个规则，换一种压缩办法，名字就会变。2005-04-20T01:10:46 -0700，提交 d98b46f8d9「Do SHA1 hash _before_ compression.」改成先算哈希再压缩，并加了一个把旧格式转成新格式的 `convert-cache` 程序（`O1d1-events-1.log` 第 124–142 行）。Mason 在第二天的邮件里写「现在 git 的对象名已经和它们的压缩方式脱钩」（§11.2 的引文，E-44 第 14–16 行）。他没有写他指的是哪个提交；两件事的先后是各自日期给出的。

在这之后：

1. Mason 的合并存放，是在一个 packed 对象里放多个对象，再用对象名的文件名建硬链接（E-44 第 29–31 行），读的时候按对象名找。
2. 打包文件的索引，是按对象名排序的（E-53 第 100–104 行），查一个对象就是按名字查。
3. 第三篇 §8.2 里，同一个文件的 6 个版本，1 个整份存放，5 个存成差异；第三篇 §8.6 第 2 条的结论是，差异只是打包时的存放方式，读一个版本得到的还是完整内容。

所以按本文的读法：存放方式是对象库内部的事，名字只由内容决定。这两条硬条件在这里起作用。因为 C6·版本名没人发号，名字只能由内容算出来，不能由「第几个」「存在哪」决定；因为 C1·相邻版本大多相同，相近的内容可以在包里只存差异。两件事互不影响：打包决定字节怎么存，名字决定对象叫什么。

这个读法也解释了 Linus 在 2005-06-26 说包「自成一体」的好处（§11.5）：包里的对象名和松散对象的名字是同一套，所以包可以直接搬到另一个仓库，不用改名。邮件里没有这样写，是本文把两处合起来读的。

### §11.8 之后几年对打包文件的改动

结论：打包文件的格式和用法在 2005-07 之后又改过几次：增量打包（2005-07）、引用打包（2006-09）、差异的基用偏移（2006-09）、索引文件第 2 版（2007）、bitmap（2014）、multi-pack-index（2018）、cruft pack（2022）。下表只列有出处的，每一行说明第三篇有没有量过同一件事。

| 日期 | 改了什么 | 谁 | 第三篇对应 | 出处 |
|---|---|---|---|---|
| 2005-07-03 | 包名带对象名的 SHA-1；`git repack`；只打包没进包的对象；`git-prune-packed` | Linus | §8.1 | `E-11-incremental-packs.txt` 第 17–48 行 |
| 2006-09-14 | 启用 packed refs：引用也可以打包进一个文件。`pack-refs` 命令的代码在 2006-09-11 加入（e1e22e37f4）；v1.4.4（2006-11-15）发布 | Linus | §5.2、§8.1 | `E-34-linus-enable-packed-refs.txt` 第 12 行；`O1d5-events-10to12.log` 第 284–285 行；`E-RN-1.5.0.txt` 第 48 行；`E-A-v1.4.4.txt` 第 9 行 |
| 2006-09-21 | 差异的基可以写成包内偏移，不写 20 字节的 sha1；他说在历史内核库上包小约 5%；v1.4.4 发布，v1.6.0（2008-08-17）起默认 | Nicolas Pitre | 第三篇没有单独量这一点 | `E-33-pitre-ofs-delta-cover.txt` 第 12–23 行；`E-RN-1.6.0.txt` 第 26–27 行；`E-A-v1.6.0.txt` 第 9 行 |
| 2007-04-09 | 索引文件新格式（第 2 版）：支持更大的偏移，并为包里每个原始对象存校验和；v1.5.2（2007-05-20）起支持，v1.6.0 起默认 | Nicolas Pitre | §8.1（`.idx` 字节数和第 2 版对得上） | `E-35-pitre-large-packs-idx-v2.txt` 第 12–14 行；`E-RN-1.5.2.txt` 第 43 行；`E-RN-1.6.0.txt` 第 27–29 行 |
| 2014-05-28 | v2.0.0：从 JGit 移植 bitmap-index，加快从用了它的仓库往外发对象 | 说明里没有写人名 | 第三篇没有量 | `E-RN-2.0.0.txt` 第 165–167 行；`E-A-v2.0.0.txt` 第 9 行 |
| 2018-12-09 | v2.20.0 的说明里最早出现 multi-pack-index（「学会检测它用的 .midx 文件的损坏」）。首次引入的版本没有查到 | 说明里没有写人名 | 第三篇没有量 | `E-RN-2.20.0.txt` 第 75–76 行；`E-A-v2.20.0.txt` 第 9 行 |
| 2022-06-27 | v2.37.0：把没人指向的对象打成 cruft pack，不再散成松散对象。代码提交在 2022-05-20：`pack-mtimes: support reading .mtimes files`（94cd775a6c，19:17:35 -0400）和 `builtin/repack.c: support generating a cruft pack`（f9825d1cf7，19:18:03 -0400） | Taylor Blau（提交作者） | §8.1、§8.3 | `E-RN-2.37.0.txt` 第 53–55 行；`O1d6-events-13to15.log` 第 329、335 行 |

表里「v1.6.0 起默认」说的是发行说明第 26–29 行的写法：由那个版本创建的包默认用偏移编码，索引文件用第 2 版。v1.6.0 的说明同时给了关掉它们的配置项 `repack.useDeltaBaseOffset` 和 `pack.indexVersion`（`E-RN-1.6.0.txt` 第 29–31 行）。

差异的基怎么选，pack-heuristics 文档（`Documentation/technical/pack-heuristics.adoc`，存档的是 git 仓库 master 上的版本）记录了一段 IRC 对话，开头写明是 2006 年 2 月 10 日 Linus 和 Nathaniel Smith 的对话（`E-01-pack-heuristics.txt` 第 14–19 行）。对话是 2006 年的，不是 2005 年的。Linus 当时这样说排序：

> - first sort by the "basename" of the object, as defined by the name the object was _first_ reached through when generating the object list - within the same basename, sort by size of the object

意思是：先按对象的「基本名」排序，基本名指生成对象列表时第一次走到这个对象所用的名字；基本名相同的，按对象大小排序。
来源：Linus Torvalds，2006-02-10，IRC 对话，记录在 git 的 `Documentation/technical/pack-heuristics.adoc`，https://raw.githubusercontent.com/git/git/master/Documentation/technical/pack-heuristics.adoc；存档 `E-01-pack-heuristics.txt` 第 125–128 行。（原文这两条在列表里分行，用 `-` 开头，这里连成一段；第 129 行还有第三条「不同类型分开排序（提交在前）」。）

这和 §11.5 里 2005-06-26 的「按名字的哈希排序」是同一个办法的后来样子。文档里还有 Junio 的改写：先按类型排，再按文件名和目录名排，做 thin pack 时已知但不打包的对象排在前面，最后按大小从大到小（第 150–160 行；这条记录的日期文档里只写「March 1」，没写年份，第 145–148 行）。窗口和深度的默认值，Linus 在那段对话里说：

> - We limit the delta depth to another magic value (right now both the window and delta depth magic values are just "10")

意思是：我们把差异深度限制在另一个魔数上（目前窗口和差异深度这两个魔数都是「10」）。
来源：Linus Torvalds，2006-02-10，IRC 对话，记录在 git 的 `Documentation/technical/pack-heuristics.adoc`，https://raw.githubusercontent.com/git/git/master/Documentation/technical/pack-heuristics.adoc；存档 `E-01-pack-heuristics.txt` 第 277–278 行。

2006-02 窗口、深度都是 10（和 2005-06-26 邮件里说的默认深度 10 一致，E-53 第 63–64 行）。第三篇 §8.2 引的 git 2.53.0 手册写的是默认窗口 10、深度 50，所以深度的默认值后来从 10 改成了 50；什么时候改的，我没有查到。同一段对话第 248–251 行里，Linus 说打包「大概一个月做一次」，可以在夜里做，所以 CPU 浪费没人在乎；第三篇 §8.1 里，只要运行默认的 `git gc`，对象就会被收进打包文件。两处对照，打包从「大约一个月手工做一次」变成了 `git gc` 的一部分。这最后一句是本文的读法。

## §12 转折七：Junio Hamano 接手

结论：2005-07-27，Linus 在列表上写信说，kernel.org 上 git 主仓库的 owner 已经是 Junio C Hamano；同一天 Junio 写信说官方仓库现在归他。从提交记录看，Junio 在 2005-05-01 就开始以提交者的身份提交，2005-07-23 是 Linus 在 2005 年最后一次以提交者身份提交，之后到年底提交者里再没有 Linus，8 到 12 月每月有 254 到 389 个提交的提交者是 Junio。2005-12-21，Junio 发布 1.0.0，并写明这个版本号并不代表什么里程碑。

### §12.1 交接之前的三个半月：谁在提交

结论：从第一个提交（2005-04-07）到交接（2005-07-27）大约三个半月，git 自己的仓库里作者日期在这段时间的提交共 1241 个，53 个不同的作者姓名。Linus 作为作者 572 个，Junio 336 个，其余是 Paul Mackerras、Petr Baudis 等。提交者一栏更能看出交接：Linus 到 7 月一直是主要提交者，Junio 在 5 月和 7 月已经有提交者记录，8 月起提交者里没有 Linus，主要是 Junio。

下面的数字都是我在 git 自己的仓库（2026-11-22 克隆）里用 `git log` 数出来的，脚本输出在 `O1c-stats.log`。第一张表是 2005 年每月的情况。「提交数」和「不同作者数」按作者日期算，「提交者」两列按提交者日期算，最后一列是按提交者日期的当月总数。

| 月 | 提交数（作者日期） | 不同作者数 | 提交者是 Linus | 提交者是 Junio | 当月总数（提交者日期） |
|---|---|---|---|---|---|
| 04 | 300 | 23 | 277 | 0 | 289 |
| 05 | 343 | 21 | 238 | 50 | 353 |
| 06 | 334 | 25 | 303 | 0 | 335 |
| 07 | 322 | 26 | 218 | 59 | 309 |
| 08 | 439 | 41 | 0 | 344 | 452 |
| 09 | 334 | 44 | 0 | 284 | 322 |
| 10 | 354 | 37 | 0 | 331 | 365 |
| 11 | 439 | 50 | 0 | 389 | 428 |
| 12 | 272 | 32 | 0 | 254 | 279 |

来源：`O1c-stats.log` 第 7–15 行（提交数）、第 29–37 行（不同作者数，按姓名加邮箱区分）、第 104–114 行（提交者）、第 18–26 行（当月总数）。「0」是日志的筛选结果里没有那一行：该月没有提交者是这个人的提交。2005 年全年提交者总数 Junio 1711、Linus 1036（第 117–118 行），和表里各月相加一致（Junio：50+59+344+284+331+389+254；Linus：277+238+303+218）。04 月从 2005-04-07 开始。

每月不同作者数用的是姓名加邮箱；只按姓名数，各月是 21、21、23、20、38、40、35、49、30（第 40–48 行）。2005 年全年有多少个不同的作者姓名：日志里是 132（第 68 行），整理材料的 `FACTS-origin-history.md` 里写成了 131；以日志为准。

第二张表是 2005-01-01 到 2005-07-26 作者日期的提交数，按作者姓名，前几名：

| 作者 | 提交数 |
|---|---|
| Linus Torvalds | 572 |
| Junio C Hamano | 336 |
| Paul Mackerras | 46 |
| Petr Baudis | 37 |
| Jon Seymour | 28 |
| Daniel Barkalow | 28 |
| Sven Verdoolaege | 24 |
| Matthias Urlichs | 17 |
| Rene Scharfe | 16 |
| Nicolas Pitre | 14 |

来源：`O1c-stats.log` 第 69–90 行。这段共 1241 个提交，53 个不同的作者姓名（第 70–73 行）。

几个单独的记录：

1. 第一个提交者是 Junio 的提交是 285bf834be，提交日期 2005-05-01T23:17:28 -0700，主题 Make git-apply-patch-script executable.（`O1c-stats.log` 第 129 行）。04 月的 289 个提交里 277 个提交者是 Linus（上表），其余 12 个我没有逐个查。
2. 06 月没有提交者是 Junio 的提交（上表）。邮件里 Linus 的话（§12.3）和这个数字都没有解释原因，我没有查到。
3. 2005 年内最后一个提交者是 Linus 的提交是 154d3d2dd2，提交日期 2005-07-23T20:28:34 -0700，主题 Fix up applymbox script for the addition of "git-" prefix（`O1c-stats.log` 第 134 行）。
4. 2005-07-26 为止的主线末端是 2bbcddee87，提交者是 Junio，提交日期 2005-07-26T00:22:43 -0700；到它为止有 1227 个提交、281 个文件、`.c` 和 `.h` 共 22185 行（`O1f-followup.log` 第 173–181 行）。
5. 在 5 月的提交里，有两个合并是把 Junio 自己的树并进来：2005-05-03 的「Automatic merge of /home/torvalds/junkio/.git/」和 2005-05-04 的「Merge http://members.cox.net/junkio/git-jc.git/」，日志里记的名字都是 Linus Torvalds（`O1f-followup.log` 第 161–162 行）。

### §12.2 2005-07-11：v0.99

结论：2005-07-11，Linus 在列表上说他打了一个 v0.99 标签并推了出去，同时做了试用的 RPM 包。这发生在交接之前 16 天（推算：07-11 到 07-27）。标签对象本身没有 tagger 行，所以日期要靠邮件。

打这个标签的理由，Linus 在信和标签说明里都写了：要做第一批公开的 RPM 包，需要一个可以引用的标签。

> Ok, I tagged a "v0.99" thing, and pushed it out. I've also made trial RPM's of it: src, ppc64 and x86. [...]

意思是：好，我打了一个「v0.99」，并且推出去了。我还做了它的试用 RPM：源码、ppc64 和 x86。[……]
来源：Linus Torvalds，2005-07-11，git 邮件列表「Trial git RPM's..」，https://marc.info/?l=git&m=112104471808807&w=2；存档 `E-32-trial-git-rpms-root.txt` 第 12–13 行。

> Test-release for wider distribution. I'll make the first public RPM's etc, thus the tag.

意思是：给更多人用的试用版本。我会做第一批公开的 RPM 等等，所以有了这个标签。
来源：Linus Torvalds，标签 v0.99 的说明，https://github.com/git/git（标签 v0.99）；存档 `O1d6-events-13to15.log` 第 10–12 行。

标签的事实在 `O1d6-events-13to15.log` 第 2–27 行：v0.99 是一个带 PGP 签名的注释标签，没有 tagger 行（第 5–9、19 行，`taggername` 为空）；它指向的提交是 a3eb250f99，主题「[PATCH] alternate object store and fsck」，作者是 Junio，作者日期 2005-07-10T15:40:43 -0700，提交者是 Linus，提交日期 2005-07-10T16:16:34 -0700（第 20–27 行）。

日期说明：存档页面上这封信是 2005-07-11 1:18:25，信的 Message-ID 里嵌着 `0507101814`，被打标签的提交的提交日期是 07-10 16:16 -0700，三者合起来看，信是 7 月 10 日傍晚（美国西部时间）写的，存档页面显示的是换算后的 7 月 11 日。正文用存档页面的 2005-07-11。

### §12.3 2005-07-27：两封邮件

结论：2005-07-27，Linus 和 Junio 各发了一封邮件。Linus 说的是：他一直说不想长期维护 git，Junio 是显然的人选，他自己继续以贡献者的身份发补丁；Junio 说的是：官方仓库归他，他的公司允许他每周花 8 到 12 小时，他会放慢速度、多听别人意见，并开一个 `pu` 分支放待定的补丁。两封信都没有说 Linus 为什么觉得 Junio 合适，只说「显然的人选」。

交接在邮件里的具体做法，是改 kernel.org 上那个官方仓库的 owner 字段。按 C4·没有人人可写的服务器，所谓官方仓库，也只是一个只有一个人有写权限的目录，这是本文的读法。Linus 的信（存档时间 2005-07-27 3:24:07）说：

> I always said I didn't really want to maintain it in the long run, and maybe some of you thought I was just saying that, especially as the weeks dragged out to over three months, [...]

意思是：我一直说我并不想长期维护它，也许你们有些人觉得我只是说说，尤其是几个星期拖成了三个多月，[……]
来源：Linus Torvalds，2005-07-27，git 邮件列表「Meet the new maintainer..」，https://marc.info/?l=git&m=112243466603239&w=2；存档 `E-22-linus-meet-new-maintainer.txt` 第 20–22 行。

> Junio was the obvious choice, and since he accepted the maintainership position, it means that I don't have to track the git details as closely, and can go back to reading the linux kernel mailing list more actively.

意思是：Junio 是显然的人选，既然他接受了维护者的位置，我就不用再那么紧地跟踪 git 的细节，可以回去更积极地读 linux 内核邮件列表了。
来源：Linus Torvalds，2005-07-27，git 邮件列表「Meet the new maintainer..」，https://marc.info/?l=git&m=112243466603239&w=2；存档 `E-22-linus-meet-new-maintainer.txt` 第 25–27 行。

> [...] In other words, I'm not "dropping" git, I just prefer working on it as a contributor rather than trying to keep track of everything that happens.

意思是：[……] 也就是说，我不是在「放弃」git，我只是更愿意作为贡献者来做，而不是去跟踪发生的每一件事。
来源：Linus Torvalds，2005-07-27，git 邮件列表「Meet the new maintainer..」，https://marc.info/?l=git&m=112243466603239&w=2；存档 `E-22-linus-meet-new-maintainer.txt` 第 30–32 行。

这封信的开头（第 12–15 行）说，过去 24 小时 kernel.org 上主 git 项目的「owner」字段已经不是他，而是「Junio C Hamano」。第 33–34 行他说他预计 Junio 会漏掉更少的补丁，要求重发的次数更少。

Junio 的信（存档时间 2005-07-27 6:04:18）：

> I would also like to thank Twin Sun Inc (my employer) and NEC for promising to support me working on GIT on a part time basis from now on.  I expect to be spending 8 to 12 day-job hours per week; [...]

意思是：我还要感谢 Twin Sun Inc（我的雇主）和 NEC，答应从现在起支持我以兼职方式做 GIT。我预计每周花 8 到 12 个工作时间；[……]
来源：Junio C Hamano，2005-07-27，git 邮件列表「A note from the new GIT maintainer」，https://marc.info/?l=git&m=112244429724787&w=2；存档 `E-23-junio-note-new-maintainer.txt` 第 21–24 行。

他接着（第 24–26 行）说，晚上和周末仍是自己的时间，他暂定星期三和星期六是主要的 GIT 日。他说明为什么要放慢：

> Earlier, I was producing as many patches as ideas cross my mind, throwing all of them at the list to see which ones stick, relying on somebody with a good taste upstream to drop all the bad ones.  Although it has been fun working that way with Linus, [...]

意思是：以前，我是想到多少点子就做多少补丁，全都扔到列表上看哪些能被留下，靠上游一个品味好的人把坏的都丢掉。虽然那样和 Linus 一起做很有意思，[……]
来源：Junio C Hamano，2005-07-27，git 邮件列表「A note from the new GIT maintainer」，https://marc.info/?l=git&m=112244429724787&w=2；存档 `E-23-junio-note-new-maintainer.txt` 第 27–30 行。

> regrettably, I ended up wasting a lot of his time. I will slow down and be more careful as the "shepherd of the main repository" from now on. [...]

意思是：遗憾的是，我最后浪费了他很多时间。从现在起我会放慢速度、更小心，做「主仓库的牧羊人」。[……]
来源：Junio C Hamano，2005-07-27，git 邮件列表「A note from the new GIT maintainer」，https://marc.info/?l=git&m=112244429724787&w=2；存档 `E-23-junio-note-new-maintainer.txt` 第 31–33 行。

他还在第 36–38 行请大家做他的「adult supervision」，在第 39–47 行说主仓库多了一个分支 `pu`（proposed updates），他自己的和他收集的补丁先放那里再进 master，这个分支会经常重写。关于版本，他写：

> interface to the core GIT part must be reasonably stable.  We operated without even having any formal version numbers for quite some time, which I am sure made Pasky's life more miserable then it should have been.  This must be rectified.

意思是：到核心 GIT 部分的接口必须相当稳定。我们很长时间连正式的版本号都没有，我相信这让 Pasky 的日子比本来要痛苦。这必须纠正。
来源：Junio C Hamano，2005-07-27，git 邮件列表「A note from the new GIT maintainer」，https://marc.info/?l=git&m=112244429724787&w=2；存档 `E-23-junio-note-new-maintainer.txt` 第 61–64 行。（前面第 58–61 行说，RPM 支持的用意是逼 Pasky 把核心部分从 Cogito 包里拆出去，拆分的前提就是核心部分的接口稳定。Pasky 是 Petr Baudis 的昵称，见存档 `C-101-lkml-baudis-0410-git-pasky-0.1.txt` 第 97 行；Cogito 在这里指 Pasky 那套包含 git 核心部分的软件包，这是按这几行的上下文读的。）

第 48–50 行说他本来打算在这封信里讲 1.0 剩下的工作，直到「几个星期前」Linus 问他愿不愿意接手；第 56–67 行说 1.0 发布后他打算开一个 1.0 维护分支，还没决定是用像内核以前那样的奇偶版本号，还是保持 master 随时可能变、偶尔打标签。

日期说明：两封信在存档页面上都是 2005-07-27。Linus 那封信的 Message-ID 里是 `0507262004`，看上去是 7 月 26 日晚上（美国西部时间）写的；这一点是我的推测，正文按存档页面的 2005-07-27，和下面 §12.5 里的讲法对照。

### §12.4 之后：到 1.0.0

结论：交接之后，提交者一栏里没有 Linus 了，8 月到 12 月每个月有 254 到 389 个提交的提交者是 Junio，作者数从 7 月的 26 个涨到 11 月的 50 个。Linus 继续作为作者发补丁，下面的例子里提交的是 Junio。2005-12-21，Junio 发布 1.0.0，并写明这个名字「本应意味着重要的里程碑，但其实不是」。

提交者数和作者数见 §12.1 的第一张表。作者的数字：2005 年全年，作者 Junio 1285 个、Linus 680 个、Kay Sievers 139 个、Johannes Schindelin 80 个、Paul Mackerras 75 个、Petr Baudis 72 个（`O1c-stats.log` 第 51–56 行）。用 §12.1 第二张表的 336 和 572 相减，Junio 在 07-27 之后作为作者有 949 个提交，Linus 有 108 个（推算：1285−336、680−572）。Linus 后来仍是作者的例子：908e5310b9「Add a "git-describe" command」，作者日期 2005-12-24T13:50:45 -0800，提交者是 Junio，提交日期 2005-12-27T17:57:27 -0800；41f93a2c90 和 112d0bafd6 也一样（`O1c-stats.log` 第 139–141 行）。

规模：到 2005-12-20 为止的主线末端 4b3511b0f8（Junio 提交，2005-12-20T14:18:47 -0800）有 2863 个提交、433 个文件、`.c` 和 `.h` 共 34033 行（`O1f-followup.log` 第 182–190 行）；交接时是 1227 个提交、281 个文件、22185 行（见 §12.1）。

1.0.0 的标签是 Junio 打的，标签日期 2005-12-21T00:01:00 -0800，指向提交 c2f3bf071e，主题「GIT 1.0.0」，是一个合并提交，提交者也是 Junio（`O1d6-events-13to15.log` 第 33–61 行）。公告的存档时间是 2005-12-21 8:00:10；标签时间 00:01:00 -0800 折成 UTC 是 08:01:00，两者只差不到一分钟，前提是存档页面用的是 UTC，这一点我没有核实。公告里他写：

> The name "1.0.0" ought to mean a significant milestone, but actually it is not.  Pre 1.0 version has been in production use by the kernel folks for quite some time, and the changes since 1.0rc are pretty small and primarily consist of documenation [...]

意思是：「1.0.0」这个名字本应意味着一个重要的里程碑，但其实不是。1.0 之前的版本已经被内核的人在实际工作中用了相当长时间，1.0rc 以来的改动很小，主要是文档 [……]
来源：Junio C Hamano，2005-12-21，git 邮件列表「[ANNOUNCE] GIT 1.0.0」，https://marc.info/?l=git&m=113515203321888&w=2；存档 `E-28-announce-git-1.0.0.txt` 第 17–20 行。（第 20–21 行接着写「文档更新、clone/fetch 的增强和各种 bug 修复」。）

### §12.5 Linus 后来怎么说这次交接

结论：2025 年 GitHub 的访谈里，Linus 说他维护了 git 大约三四个月，「我想我是 8 月交出去的」；邮件日期是 7 月 27 日，本文以邮件为准。他说交接时他是真的交出去了，他挑 Junio 是因为看了他三个月的工作。2015 年 Linux Foundation 的访谈里没有提到交接。

访谈的提问者问他怎么看 Junio 接手之后这些年的样子。Linus 答：

> I mean, to be honest, I maintained Git for like three or four months. I think I handed it off in August [of 2005] or something like that.

意思是：说实话，我维护 Git 大概三四个月。我想我是在（2005 年）8 月前后交出去的。
来源：Linus Torvalds，2025（页面标注发表 2025-04-07，更新 2025-06-12），GitHub Blog「Git turns 20: A Q&A with Linus Torvalds」，https://github.blog/open-source/git/git-turns-20-a-qa-with-linus-torvalds/；存档 `E-26-github-git-turns-20.txt` 第 227 行（页面日期在第 147–150 行）。（引文里 `[of 2005]` 方括号是页面原有的。）

和邮件对照：他说「8 月」，邮件是 2005-07-27；他说「三四个月」，2005 年那封信里他写的是「三个多月」（§12.3 的引文），从第一个提交 2005-04-07 到 07-27 是三个月零 20 天（推算）。本文的日期用邮件的，因为邮件是当时写的。

他接着说交接是怎么决定的：

> [...] It was more like okay, I have now seen this person work for three months and I don’t want to maintain this project. I will ask him if he wants to be the maintainer.

意思是：[……] 更像是：好，我已经看这个人工作了三个月，而我不想再维护这个项目。我去问问他愿不愿意当维护者。
来源：Linus Torvalds，2025，GitHub Blog「Git turns 20: A Q&A with Linus Torvalds」，https://github.blog/open-source/git/git-turns-20-a-qa-with-linus-torvalds/；存档 `E-26-github-git-turns-20.txt` 第 234 行。

同一段回答里还有：他说「交出去的时候我是真的交出去了」（第 228 行），他当时还在读 git 邮件列表；他说 Junio 不是项目里的第一个人，但是从他公开 git 之后「差不多第一周」就在的早期的人之一（第 233 行）；他说「我维护 Git 的这四个月里，我很会看出谁有好的品味、适合做维护者」（第 230 行，原话 `I was pretty good at picking up who has got the good taste to be a good maintainer`）。他没有列举 Junio 具体做过什么，我没有查到这样的话。

2015 年 Linux Foundation 的访谈（「10 Years of Git: An Interview with Git Creator Linus Torvalds」，https://www.linuxfoundation.org/blog/blog/10-years-of-git-an-interview-with-git-creator-linus-torvalds，存档 `E-27-lf-10-years-of-git.txt`）的页面里没有 Junio、Hamano，也没有交接的内容，所以 2015 年他有没有说过这件事，这份材料里没有。

## §13 之后到今天：一张时间表

结论：下表按日期列出 2006 年以后和前三篇有关的几件事，共 22 行。日期的取法：有发布公告邮件的，用公告存档页面上的日期；只有提交的，用提交的作者日期，带时区并给出哈希。凡是材料里没有找到首次出现的版本或人名的，表里直接写「没有查到」。

| 日期 | 加了什么或改了什么 | 谁 | 出处 | 对应前几篇 |
|---|---|---|---|---|
| 2006-05-17 | reflog：每次引用更新写进 `logs/refs/<ref>`（提交 6de08ae688）。v1.5.0 的说明称 reflog 是 v1.4.0 的东西；`git reflog` 的 expire 在 2006-12-19（4264dc15e1） | Shawn Pearce；expire 是 Junio | `O1d5-events-10to12.log` 第 189–195、279 行；`E-RN-1.5.0.txt` 第 71 行 | 第三篇 §4.2、§8.4 |
| 2006-05-21 | Documentation 里最早出现「staging area」的提交 e31952da5c（教程里加了 index 和对象库的讨论）。仓库里更早的是 Linus 2005-04-17 的 README 提交 6ad6d3d36c | J. Bruce Fields；Linus | `O1d6-events-13to15.log` 第 127–134、153–154 行 | 第三篇 §0.2、§3 |
| 2006-09-14 | packed refs 启用；`pack-refs` 的代码 2006-09-11 加入（e1e22e37f4）；`git pack-refs` 随 v1.4.4（2006-11-15）发布 | Linus | `E-34-linus-enable-packed-refs.txt` 第 12 行；`O1d5-events-10to12.log` 第 284–285 行；`E-RN-1.5.0.txt` 第 48 行；`E-A-v1.4.4.txt` 第 9 行 | 第三篇 §5.2、§8.1 |
| 2007-02-14 | v1.5.0：说明里把 index 叫作「staging area」，写了 reflog 保护的提交不被清理、detached HEAD | Junio（发布） | `E-A-v1.5.0.txt` 第 9 行；`E-RN-1.5.0.txt` 第 82–83、242–244、276–299 行；标签见 `O1d6-events-13to15.log` 第 62–87 行 | 第三篇 §5.3、§8.4 |
| 2008-04-10 | GitHub 公告「GitHub is officially live.」 | Chris Wanstrath（博客署名） | `E-42-github-we-launched.txt` 第 146–148 行 | 第一篇 §6、§7（只讲 GitHub 是托管网站，不是 Git） |
| 2008-10-29 | `git diff --staged`，`--cached` 的同义词（提交 2baf1850ce；Junio 2008-11-11 提交） | David Symonds | `O1d6-events-13to15.log` 第 192、195 行；`C-48-git-commit-diff-staged-2baf1850ce-20081029.txt` | 第三篇 §6.4.2（用到 `--staged`） |
| 2008-12-01 | `git stage`：`add` 的内置别名，提交说明说这是「继续把 index 称作暂存区」（提交 11920d28da，作者日期 2008-12-01T22:14:55 -0800） | Scott Chacon | `O1d6-events-13to15.log` 第 164–190 行；`C-21-git-commit-stage-alias-20081201.txt` 第 13–14 行 | 第三篇没有用到 |
| 2014-05-28 | v2.0.0：从 JGit 移植 bitmap-index | 说明里没有写人名；Junio 发布 | `E-RN-2.0.0.txt` 第 165–167 行；`E-A-v2.0.0.txt` 第 9 行；标签 `O1d6-events-13to15.log` 第 88–113 行 | 第三篇没有量 |
| 2017-02-23 | SHAttered：第一个实用的 SHA-1 碰撞（git 自己文档的说法） | 研究者，文档没有写人名 | `E-38-hash-function-transition.txt` 第 33–35 行；`E-39-shattered-io-archive.txt` 第 5 行 | 第二篇 §6.2（讲用哈希验数据，没有讲碰撞） |
| 2017-03-04 | RFC「Another proposed hash function transition plan」，文档头写「Last Updated: 2017-03-03」 | Jonathan Nieder | `E-43-rfc-hash-transition-plan.txt` 第 7–9、30 行 | 第二篇 §6.2 |
| 2017-05-10 | v2.13.0 起默认用 hardened SHA-1，不受 SHAttered 攻击影响，但「SHA-1 仍然弱」 | Junio（发布） | `E-38-hash-function-transition.txt` 第 37–39 行；`E-A-v2.13.0.txt` 第 9 行 | 第二篇 §6.2 |
| 2017-09-27 | 哈希转换的设计文档加进 git 仓库（提交 752414ae43，作者日期 2017-09-27T21:43:21 -0700） | Jonathan Nieder | `O1d6-events-13to15.log` 第 325 行 | 第二篇 §6.2 |
| 2018-06-21 | v2.18.0 说明里「把遍历祖先所需的信息预先算好、存在单独的文件里」；这一条没有用 commit-graph 这个名字，同一份说明第 250 行有「in the commit-graph file」。写出这个文件的函数的提交是 08fd81c9b6，作者日期 2018-04-02T16:34:19 -0400 | Derrick Stolee（提交作者）；Junio（发布） | `E-RN-2.18.0.txt` 第 231–232、250 行；`E-A-v2.18.0.txt` 第 9 行；`O1d6-events-13to15.log` 第 323 行 | 第三篇 §8.5 |
| 2018 年末 | git 项目选定 SHA-256 作为后继哈希（文档只写「late 2018」，没有日期） | 文档没有写人名 | `E-38-hash-function-transition.txt` 第 80 行 | 第二篇 §6.2 |
| 2018-12-09 | v2.20.0 的说明里最早出现 multi-pack-index（学会检测 `.midx` 文件的损坏）。首次引入的版本没有查到 | 说明里没有写人名 | `E-RN-2.20.0.txt` 第 75–76 行；`E-A-v2.20.0.txt` 第 9 行 | 第三篇没有量 |
| 2019-08-16 | v2.23.0：新命令 `git switch` 和 `git restore`，把 `git checkout` 的两种用途分开。提交 d787d311db（switch，作者日期 2019-03-29T17:39:05 +0700）和 46e91b663b（restore，2019-04-25T16:45:45 +0700） | Nguyễn Thái Ngọc Duy（提交作者）；Junio（发布） | `E-RN-2.23.0.txt` 第 63–67 行；`E-A-v2.23.0.txt` 第 9 行；`O1d6-events-13to15.log` 第 317、319 行 | 第三篇 §6、§6.4 |
| 2020-01-13 | v2.25.0：稀疏检出有了专门的 `sparse-checkout` 命令。cone 模式是不是在这一版首次出现，没有查到 | 说明里没有写人名 | `E-RN-2.25.0.txt` 第 70–71、75 行；`E-A-v2.25.0.txt` 第 9 行 | 第三篇没有量 |
| 2020-07-27 | v2.28.0：新仓库里第一个分支的名字可以配置。说明里没有写配置项名；`init.defaultBranch` 这个字样最早在 v2.30.0 的说明里出现（`git p4` 那一条），配置项和版本怎么对应，没有查到 | 说明里没有写人名 | `E-RN-2.28.0.txt` 第 109–112 行；`E-RN-2.30.0.txt` 第 243 行；`E-A-v2.28.0.txt` 第 9 行 | 第一篇 §2.1（新仓库的 HEAD 是 `ref: refs/heads/main`） |
| 2020-10-19 | v2.29.0：SHA-256 支持在文档里标为 experimental；说明写明 SHA-1 和 SHA-256 的仓库之间还不能互通 | 说明里没有写人名 | `E-RN-2.29.0.txt` 第 46–47、160–162 行；`E-A-v2.29.0.txt` 第 9 行 | 第二篇 §6.2 |
| 2021-11-15 | v2.34.0：合并默认策略从 recursive 换成 ort。v2.32.0 的说明里已称 `-s ort` 可以选用，那一版的公告日期这份材料里没有保存 | 说明里没有写人名 | `E-RN-2.34.0.txt` 第 20–21 行；`E-RN-2.32.0.txt` 第 181–182 行；`E-A-v2.34.0.txt` 第 9 行 | 第三篇 §7.3、§7.4（合并输出是 `Merge made by the 'ort' strategy.`） |
| 2022-06-27 | v2.37.0：把没人指向的对象打成 cruft pack，不再散成松散对象。提交 94cd775a6c 和 f9825d1cf7，作者日期 2022-05-20T19:17:35 -0400 和 19:18:03 -0400 | Taylor Blau（提交作者）；Junio（发布） | `E-RN-2.37.0.txt` 第 53–55 行；`E-A-v2.37.0.txt` 第 9 行；`O1d6-events-13to15.log` 第 329、335 行 | 第三篇 §8.1、§8.3 |
| 2024-04-29 | v2.45.0：reftable 作为引用的存放后端，`git init --ref-format=reftable`。`reftable/` 目录的第一个提交是 ef8a6c6268，作者日期 2021-10-07T20:25:00Z | Han-Wen Nienhuys（提交作者）；Junio（发布） | `E-RN-2.45.0.txt` 第 10–12 行；`E-A-v2.45.0.txt` 第 9 行；`O1d6-events-13to15.log` 第 331、343 行 | 第三篇没有用（第三篇 §5 看的是文件形式的分支） |

表里「谁」一栏写「Junio（发布）」的，是公告邮件的发件人。发行说明里每一条没有写作者，所以写不出「谁做的」；有提交的行，作者来自提交记录。

前三篇里真的跑过的：第三篇 §8.5 和 H5e 的实验用了 commit-graph，§8.1 和 §8.3 跑了 cruft pack，§4.2 和 §8.4 跑了 reflog，§5.2 和 §8.1 跑了 packed-refs，§6 和 §6.4 跑了 `git switch` 和 `git restore`，§7.3 和 §7.4 的合并用的是 ort。没有跑过的：bitmap、multi-pack-index、sparse-checkout、reftable、SHA-256，以及 GitHub 和哈希转换的计划，这些在表里只列了出处。

## §14 遗憾和代价

结论：这段历史里有几处是当事人自己说过做错了或者有代价的：名字最初算在压缩之后，两周后改掉并把仓库整个转换；每个对象一个文件，两个月后加了打包文件；命令对普通用户太难；index 的几个叫法混在一起；不记改名在分叉很久的合并里认不出改名；SHA-1 当初是为了发现损坏选的，2017 年之后要换。没有查到的是：Linus 或 Junio Hamano 说后悔设计了 index 的话。

### §14.1 名字算在压缩之后：两周后改掉

第一版的名字是压缩之后内容的哈希（§7.4 实测）。2005-04-20 改成压缩之前的，Git 和内核两个仓库都转换了一遍。Linus 当天的话：

> I converted my git archives (kernel and git itself) to do the SHA1 hash _before_ the compression phase. So I'll just have to publically admit that everybody who complained about that particular design decision was right. Oh, well.

意思是：我把我的 git 仓库（内核的和 git 自己的）都转成了在压缩之前算 SHA1 哈希。所以我只能公开承认，每一个抱怨过这个设计的人都是对的。唉。
来源：Linus Torvalds，2005-04-20，git 邮件列表，https://public-inbox.org/git/Pine.LNX.4.58.0504200144260.6467@ppc970.osdl.org/raw ；存档 `C-60-pi-linus-object-db-conversion-0420.txt` 第 49–53 行。

代价是所有对象的名字都换了一遍。那时仓库才建了两周，换得起。为什么压缩之后算不好，他在这封信里没有展开；当初抱怨的是谁、怎么说的，这次没有查到。

### §14.2 每个对象一个文件：两个月后撑不住

2005 年 4 月有人提出把对象合并存放，Linus 反对，理由是磁盘便宜、现在的做法简单（§11.2）。6 月 25 日 kernel.org 的镜像同步被大量小文件拖慢，他第二天就拿出了打包文件（§11.4、§11.5）。他 2006 年回头解释过为什么一开始没在意：

> That also explains why I didn't worry too much about disk usage etc initially: the object store wasn't even the most important part, and I envisioned just moving old objects that weren't needed into some "backup storage" kind of thing.

意思是：这也解释了为什么我一开始不太担心磁盘占用之类的事：对象库甚至不是最要紧的部分，我设想的是把用不着的旧对象挪到某种「后备存储」里去。
来源：Linus Torvalds，2006-05-05，git 邮件列表，https://public-inbox.org/git/Pine.LNX.4.64.0605050944200.3622@g5.osdl.org/ ；存档 `B-55-linus-2006-05-05-git-list.txt` 第 121–125 行。

### §14.3 命令对普通用户太难

最初的七个程序要自己传目录对象的名字、父提交的名字（§7.3）。内核改用 Git 的那几天，Linus 自己说过：

> Hold off for one more day. I'm very comfortable with how well git has worked out so far, and yes, mentally I consider this "the tree", but the fact is, git isn't exactly easy on "normal users".

意思是：再等一天。到目前为止 git 的表现我很放心，心里我也把它当成「正式的那棵树」了，但事实是，git 对「普通用户」算不上好用。
来源：Linus Torvalds，2005-04-19，LKML，https://lkml.iu.edu/hypermail/linux/kernel/0504.2/0556.html ；存档 `C-110-lkml-linus-0419-greg-not-ready.txt` 第 59–63 行。

一个多月后他加了第一个提交用的脚本，提交说明里写的是：

> This is meant to make raw git not hugely less usable than something like raw CVS. I want to make a 1.0 release of the plumbing, and the actual commit part was just too intimidating.

意思是：这是为了让直接用 git 不至于比直接用 CVS 难用太多。我想给底层这套东西发一个 1.0 版，而提交这一步实在太吓人了。
来源：Linus Torvalds，2005-05-30，提交说明，https://github.com/git/git/commit/a3e870f2e2 ；存档 `O1d4-events-7to9.log` 第 400–402 行。

`git add`、`git commit`、`git checkout`、`git branch` 这些今天常用的命令，都是 2005 年 5 月到 7 月才以脚本的形式加进来的（§16.2），比对象库和 index 晚一到三个月。

### §14.4 index 的几个叫法混在一起

同一个文件，文档里叫过 current directory cache、index、staging area；选项里既有 `--cached` 又有 `--staged`；「stage」这个词 2005 年指合并时的 1、2、3 号，后来又被用来指「暂存」（§8.6、§8.7）。2006 年有用户问这几个词是不是一回事，Linus 的回答开头是：

> That is indeed confusing. It shouldn't be "stage files". It should be "file stages".

意思是：这确实让人糊涂。不应该叫「stage files」，应该叫「file stages」。
来源：Linus Torvalds，2006-10-19，git 邮件列表，https://public-inbox.org/git/Pine.LNX.4.64.0610190853180.3962@g5.osdl.org/raw ；存档 `C-55-pi-linus-stage-vs-cached-1019.txt` 第 59–61 行。

他承认的是名字乱。对 index 这个设计本身，他 2006 年的说法是有人不喜欢它，但它是 Git 的来历里很要紧的一部分（§8.1）；说后悔的话这次没有查到。

你在第三篇的提问里把「改了但没 add」的内容说成在暂存区，这和这段历史对得上：这个文件的名字和说法前后换过几次，三个用途又叠在一起，从名字上很难看出它到底放着什么。分清的办法还是第一篇那张三个时刻的表：看这份内容此刻在工作目录、index、对象库三处中的哪几处。

### §14.5 不记改名：分叉很久之后认不出来

不记改名、事后从内容里找，代价是两边差得太远时找不出来。Junio Hamano 2006 年的话：

> two development tracks forked long time ago are being merged, and corresponding files deviated from each other beyond recognition, there is no way for any heuristics to figure out one is a rename-edit of the other only by looking at these three trees:

意思是：两条很久以前分开的开发线要合并，对应的文件已经差到认不出来，这时只看这三棵树，任何估算办法都看不出其中一个是另一个改名再修改的结果。
来源：Junio C Hamano，2006-03-04，git 邮件列表，https://marc.info/?l=git&m=114144503318380&w=2 ；存档 `D-29-junio-0304-2006-on-recording-renames.txt` 第 60–64 行。

这个代价到今天还在：事后找改名靠的是内容相似，差得多了就找不到。第三篇没有做改名的实验，这一点没有实测。

### §14.6 SHA-1：当初为了发现损坏，后来要换

Linus 2025 年的说法：

> But to me, SHA-1 hashes were never about the security. It was about finding corruption.

意思是：但对我来说，SHA-1 哈希从来不是为了安全，是为了发现损坏。
来源：Linus Torvalds，2025-04-07 发布的访谈，GitHub，https://github.blog/open-source/git/git-turns-20-a-qa-with-linus-torvalds/ ；存档 `B-42-github-git-turns-20.txt` 第 186 行。

2017-02-23 有人公布了一次实际做出来的 SHA-1 碰撞，也就是内容不同而 SHA-1 相同。Git 随后写了换哈希函数的设计文档，2020-10-19 的 2.29.0 里可以建 SHA-256 的仓库，发布说明把它标为试验性质，并写明 SHA-1 仓库和 SHA-256 仓库之间还不能互通（§13）。也就是说，2005 年定下的「名字 = 内容的 SHA-1」里，「内容的哈希」这一半没有变，「SHA-1」这一半要换，而且换了几年还没有换完。

这里要对上第二篇的 C7·拿到的数据不可信。那一条说的是数据可能被弄坏，也可能被改掉。2005 年的做法对「弄坏」一直有效；对「有人故意造一份哈希相同的内容」，2017 年之后要靠换哈希函数来补。

### §14.7 没有查到的

1. Linus 或 Junio Hamano 说后悔设计了 index 的话，或者直接说 index 对新手太难的话。只查了邮件，没有为这一点专门查访谈。
2. 把合并策略先用 Python 写、后来又改写成 C 这件事，当事人有没有说过是走了弯路。查到的只有改写的理由是慢（§10.7）。

## §15 硬条件回扣

结论：九条硬条件里，八条能在 2005 年的邮件、文档或提交里找到当事人自己的话，或者找到当天就在用的做法；C9·随时会被打断 这一条，这次没有查到当年的出处。

| 当年定下的做法 | 回应哪条硬条件 | 当年的出处 | 今天的样子在前几篇哪里 |
|---|---|---|---|
| 每人一份完整仓库，互相拉取（从 BitKeeper 的用法延续下来） | C4·没有人人可写的服务器 | Linus 2005-04-07 的邮件（§5.2） | 第二篇 §5 |
| 名字是内容的 SHA-1（从 Monotone 看来的） | C6·版本名没人发号、C7·拿到的数据不可信 | 第一版 README；Linus 2006-05-05 的邮件（§6.1、§6.6） | 第二篇 §8.1；第三篇 §10 |
| 提交指向整棵树 | C3·一次改动跨多个文件 | 第一版 README 对提交对象的定义（§7.1） | 第三篇 §4 |
| 提交里写父提交的名字；合并只留下一个有两个父提交的提交 | C2·版本要记来源、C5·历史必然分叉 | 第一版 README；Linus 2005-04-26 的邮件（§10.8） | 第三篇 §7 |
| cache（index）里记每个文件的大小和时间 | C8·文件上万操作频繁 | Linus 2005-04-08 的三封邮件；第一版的 `cache.h`（§8.3、§7.3） | 第三篇 §3 |
| 合并时同一路径在 index 里放 1、2、3 三项 | C5·历史必然分叉 | Linus 2005-04-16 的邮件和当天的两个提交（§10.2） | 第三篇 §7.5、§7.6 |
| 不记改名，事后从内容里找 | C6·版本名没人发号 | Linus 2005-04-14 的三封邮件；2005-05-19 的 `-M`（§9） | 第二篇 §9.2.3 |
| 打包文件里存差异 | C1·相邻版本大多相同 | Linus 2005-06-26 的邮件（§11.5） | 第三篇 §8.2 |
| 分支是 refs/heads 下的一个文件 | C5·历史必然分叉 | 2005-07-11 的两个提交（§16.2） | 第三篇 §5 |
| 先写临时文件再改名；引用最后才改 | C9·随时会被打断 | 没有查到。这两样做法是哪一天进代码的、当时怎么说的，这次都没有查 | 第二篇 §6.4；第三篇 §6.1 |

当年的条件和今天的条件，有两处已经不一样：

1. 规模。Linus 2006 年的邮件里说，2005 年 4 月内核有 17,291 个文件（存档 `B-55-linus-2006-05-05-git-list.txt` 第 78 行），和第二篇在 v2.6.12-rc2 上数出来的 17291 一致。今天是 97348 个。index 每次操作整个重写这个做法是 2005 年定的，当时 index 是 1.65 MB，今天是 10.5 MB，改一行再 `git add` 的时间从 0.008 秒变成 0.032 秒（第三篇 §9）。§13 的时间表里，commit-graph、multi-pack-index、sparse-checkout 这几样都是 2018 年以后为更大的仓库加的。
2. 对手。2005 年选 SHA-1 要防的是数据坏掉，2017 年之后还要防有人故意造出哈希相同的内容（§14.6）。

## §16 回到最初的问题

结论：从来历上看，你问的四件事出现的先后是：对象库和 index 在第一个提交里就有（2005-04-07）；合并用的那套「两三棵树在 index 里合」是 04-16 加的；`git checkout` 这个命令是 06-21 加的，用的就是合并那一套，当时它只能把当前分支挪到另一个提交，07-11 才能在分支之间切换（§16.3）；建分支的命令是 07-11 加的，从第一天起就是往一个文件里写一个提交名。

你最初的问题是：「这次我想探索git如何维护版本，分支，操作文件的，想了解git用什么技术，什么核心原理来解决这些问题的。比如，如何快速创建分支，如何快速切换分支，怎么支持切换分支的时候 文件也快速的切换。三大区域的功能是什么，如何支持git完成这些工作的。」

### §16.1 四个问题各自的来历

| 问的是什么 | 从来历上看 | 出处在哪一节 |
|---|---|---|
| 用什么技术维护版本 | 名字是内容的哈希，这是 Linus 从 Monotone 看来的；文件、目录、提交三种对象在第一个提交里就有，解压后的格式和今天一样；名字的算法 2005-04-20 改过一次，之后没再改 | §6、§7.4、§7.5 |
| 如何快速创建分支 | 第一版没有分支文件，注释里说的分支是另一个共用对象库的目录。04-12 起脚本把最新提交的名字写进 `.git/HEAD`；05-30 起有了 `refs/heads`；07-11 有了 `git branch`，做的事就是往 `refs/heads/<名字>` 里写一个提交名 | §16.2 |
| 如何快速切换分支，文件怎么跟着换 | 06-21 的第一个 `git checkout` 脚本，核心是一条 `git-read-tree -m -u <旧> <新>`：把两棵树在 index 里合一遍，只动两边不同的路径，成功之后才改 HEAD。这条命令本来是 04-16 为合并做的 | §16.3、§10.2 |
| 三大区域的功能和怎么配合 | 对象库和 cache 两样在第一版的说明文档里就并列写着。按 Linus 2006 年的说法，他先想到的是 cache，对象库最初是给它做后备存储的。04-19 他说 index 一个文件有三个用途：放下一次提交的内容、合并、缓存文件的大小和时间 | §8.1、§8.4 |

### §16.2 建分支的命令是怎么一步步有的

第一版里出现过「分支」这个词，只有一处，在 init-db.c 的一句注释里：

> If you want to, you can share the DB area with any number of branches. That has advantages: you can save space by sharing all the SHA1 objects.

意思是：如果你愿意，可以让任意多个分支共用这块存对象的地方。这样有好处：所有 SHA1 对象只存一份，省空间。
来源：Linus Torvalds，2005-04-07，第一个提交里 init-db.c 的注释，https://github.com/git/git/commit/e83c5163316f89bfbde7d9ab23ca2e25604af290 ；存档 `O1g-followup-b.log` 第 183–184 行。

这句注释下面的代码是：读环境变量 `SHA1_FILE_DIRECTORY`，设了就用它指的目录当对象库，没设就在当前目录下建 `.dircache/objects`（`O1g-followup-b.log` 第 188–200 行）。所以这里的「分支」指的是另一个工作目录：每个目录有自己的 `.dircache/index`，对象库可以指到同一处。也就是说，按第一版的设想，要开一条新的开发线，办法是再建一个目录。这和内核开发者用 BitKeeper 时的习惯一样，一条开发线就是一份单独的仓库（§4.2）。我没有用第一版实际跑过两个目录共用一个对象库。

在同一个目录里用一个小文件来表示一条分支，是之后三个月里一步步有的：

| 日期 | 发生了什么 | 提交 | 日志 |
|---|---|---|---|
| 2005-04-07 | 第一个提交。没有 HEAD，没有 refs，父提交的名字要手工传给 `commit-tree -p` | e83c5163 | O3-first-commit-run.log 第 238–251 行 |
| 2005-04-12 | 打补丁的脚本开始用 `.git/HEAD`：从里面读出父提交的名字，提交完把新名字写回去 | 853916ff7f | O1f-followup.log 第 134–135 行 |
| 2005-05-01 | 代码里第一次出现 `refs/heads` 这个路径 | 35ad33823e | O1d5-events-10to12.log 第 3 行 |
| 2005-05-30 | `git-init-db` 建好 `.git/refs/heads` 和 `.git/refs/tags`，并把 `.git/HEAD` 做成指向 `refs/heads/master` 的符号链接 | cad88fdf8d | O1d5-events-10to12.log 第 156–157 行 |
| 2005-06-21 | 第一个 `git checkout` 脚本 | 303e5f4c32 | O1g-followup-b.log 第 44–74 行 |
| 2005-07-11 | `git checkout -b`；一个小时之后是 `git branch` 脚本 | 91dcdfd3b5、37f1a519f2 | O1g-followup-b.log 第 1–43 行 |
| 2005-09-30 | HEAD 可以不用符号链接，改成一个写着分支名的普通文件 | 8098a178b2 | O1d5-events-10to12.log 第 35 行 |
| 2006-05-17 | 分支每次变动记一行日志 | 6de08ae688 | FACTS-origin-history.md 第 44 行 |
| 2006-09-11 | 开始做把多个分支合写进一个文件的 packed-refs（09-14 启用，见 §11.8） | e1e22e37f4 | FACTS-origin-history.md 第 45 行 |

04-12 那个脚本里的两行是这样的：

```
commit=$(commit-tree $tree -p $(cat .git/HEAD) < .dotest/final-commit) || exit 1
echo $commit > .git/HEAD
```

第一行从 `.git/HEAD` 里读出上一个提交的名字，当作父提交传进去；第二行把新提交的名字写回 `.git/HEAD`。这时的 HEAD 就是一个写着提交名的文件，和今天的分支文件是一回事，只是只有这一个。

07-11 加 `git checkout -b` 的那个提交，说明的最后一段是：

> Of course, if you want to create a new branch "my-branch" and _not_ check it out, you could have done so with just [...] git-rev-parse v2.6.12^0 > .git/refs/heads/my-branch [...] which I think I will codify as "git branch".

意思是：当然，如果你想建一个叫 my-branch 的新分支而又不切过去，本来只要执行 `git-rev-parse v2.6.12^0 > .git/refs/heads/my-branch` 就行，我想我会把这一条固定成「git branch」。
来源：Linus Torvalds，2005-07-11，提交说明，https://github.com/git/git/commit/91dcdfd3b5 ；存档 `O1g-followup-b.log` 第 23–28 行。

四十六分钟后他提交了 `git branch` 脚本，全文 11 行，最后一行就是那条命令：

```
echo $rev > "$GIT_DIR/refs/heads/$branchname"
```

所以「建分支为什么快」，从来历上的回答是：第一版里开一条分支要另建一个目录；三个月后有了 `git branch`，这条命令从出现的那一天起，做的就只有往一个文件里写一个提交的名字。它之所以够用，是因为名字由内容算出（§6），有了一个提交的名字，整棵树和全部历史就都定了；这一点第一版的说明文档里已经写了（§6.6）。第三篇 §5 在今天的 Git 上量到的是同一件事：一个 41 字节的文件，0.001 秒，不新增对象。

### §16.3 切换分支的命令是怎么来的

06-21 的第一个 `git checkout` 脚本一共 30 行，不带 `-f` 时做事的只有一行：

```
git-read-tree -m -u $old $new && echo $new > "$GIT_DIR/HEAD"
```

这一行里有三样东西，都能在前几篇里对上：

1. `git-read-tree -m` 加两棵树。这就是第三篇 §6.3 那张规则表所在的手册小节讲的命令：按当前提交、index、目标提交三样，逐个路径决定动不动。带三棵树的 `read-tree -m` 是 2005-04-16 为合并做的（§10.2）。切换分支用的是同一套办法，只是拿两棵树来合。
2. `-u`。读完之后把工作目录里对应的文件也更新掉。只有两边不同的路径才会被动到。这和 Linus 2005-04-08 说的「开销跟改动的大小走」是一个意思（§7.6）。
3. `&&` 后面才写 HEAD。前面那一步失败，HEAD 就不动。第三篇 §6.1 用 strace 看到今天的 `git switch` 也是最后才改 HEAD。

有一处我只是从代码上读出来的，没有实际跑 2005 年 6 月的版本验证：这个脚本把新提交的名字直接写进 `.git/HEAD`，而当时 `.git/HEAD` 是指向 `refs/heads/master` 的符号链接（上表 05-30 那一行），所以这一行实际改的是 master 这个文件。也就是说 06-21 的 `git checkout` 还不能「换到另一个分支上」，是把当前分支挪到另一个提交。07-11 的提交 91dcdfd3b5 才让它能在分支之间切换，这一点它的说明里写了（「git checkout master will just switch back to the master branch」，存档 `O1g-followup-b.log` 第 19–21 行）。

2019 年加的 `git switch` 和 `git restore`（§13）是把 `git checkout` 的两种用法拆成两条命令。第三篇 §6 实测的是 `git switch`。

### §16.4 三个区域是怎么来的

1. 对象库和 cache 是一起出现的。第一版的说明文档开头就写：有两样东西，对象库和「当前目录缓存」（§7.1）。工作目录不在这两样里，它就是你放文件的那个普通目录。
2. 按 Linus 2006 年自己的说法，先有的是 cache：他原本打算用一串补丁来记历史，另外存一份「上一次提交时的状态」，这样随时能拿工作目录和它比。这份状态就是 cache。后来看到 Monotone 的做法，才有了今天这样的对象库，最初是给 cache 做后备存储的（§8.1）。
3. cache 从第一版起就不只是缓存。说明文档里写它还能放「还没有变成目录对象的中间状态」。这就是三个时刻那张表的中间一列：add 完、没 commit（§8.2、§8.4）。
4. 04-16 它又多了一个用途：合并时同一个路径放三项（§10.2）。到 04-19，Linus 的原话是这个文件什么都管：放下一次提交的内容，合并，缓存（§8.4）。

所以三个区域不是先画好一张图再照着做的。先有一个要它快的缓存文件，为了让它有地方取内容有了对象库，为了合并又往这个缓存文件里加了编号。今天教材里的「工作区、暂存区、版本库」三分法，是对这个结果的描述。这最后一句是我的归纳，不是哪位当事人的话。

### §16.5 还没答到的

1. 源码和字节一级的细节：index 文件、打包文件每个字节是什么，`read-tree -m` 的规则在代码里怎么写。第三篇 §14 留下的这几项，这一篇没有碰。
2. 先写临时文件再改名、引用最后才改，这两样做法是哪天进的代码（§15 表的最后一行）。
3. 和别的系统比。同一个月公布的 Mercurial，按它作者的说法是每个文件一份只追加的存储，里面存差异（§5.7）。这和 Git「每个版本一个完整对象，以后再打包」正好是两种做法，可以放到后面专门比。

## 没有查到的

结论：下面按章节列出这次查了但没有查到的事。正文里遇到这些地方时都写了「没有查到」，这里汇总。§14.7、§16.5 里另有几条。

### §3 到 §6

- BK 免费版授权的完整文本。只有三处零散内容：授权 1.38 版里的一条（LWN 2002-10-09 引用）、LWN 2005-04-06 的概括、BitMover FAQ 的一句。Wayback 上取到的商业版最终用户许可协议（`A-20-wayback-bitmover-license-cgi.txt`）不是免费版的条款，没有用。
- McVoy 2005 年 4 月自己在 LKML 的帖子原文；McVoy 写给 Ben Collins 的邮件原件和日期（只有 LWN 引用）；McVoy 2016 年 Hacker News 的原帖（只有 LWN 转引）。
- Tridgell 的 SourcePuller README 原件（只有 The Register 转引）。
- NewsForge 采访 Linus 的具体日期（页面只有文章的 2005-04-11）；McVoy 给记者的邮件的日期；McVoy 说的「三个月」从哪天算起。
- McVoy 说的「用户改动 ChangeSet 文件，花了 35,000 美元」那次的日期，以及它是不是第二篇 §6.2 讲的 2003 年 11 月那次。
- OSDL 对 McVoy 说法的回应。
- 「Linus 鼓励 BitMover 停掉免费版」这一说法，Linus 一方的确认或否认。
- Linus 在 2005-04-06 之前动手写东西的记录；Linus 在 04-06 到 04-10 对 GNU arch、darcs 的评价；Linus 在这几天对 CVS 作为工具的评价。
- Linus 对 Corderoy 2005-04-10 提到 Venti 的回应；Linus 对 Venti、Merkle、Plan 9 的任何自述；早期 git 参与者把 git 的命名和 Venti 或 Merkle 连起来的自述（只查到 C. Scott Ananian 2005-04-20 用 merkle-tree 讨论他自己提议的分块方案）。git 列表 2005-04-23、24 日「Hash collision count」线程里 Jeff Garzik 提到 Plan 9 的 venti，R-B 说只在 marc 页面上核对过、没有存档，这里没有用。
- 2005 年当时的 BK 文档（key 怎么命名）。读到的是 bk terms(7.3ce) 和 2016 年的源码笔记。
- Mackall 写 Mercurial 的动机原话；Mercurial 早期设计说明 notes.txt 的内容；Mercurial 早期用什么哈希函数命名。
- 2007 年 Google 演讲的原视频：没有看，只用了 git wiki 上的第三方转录。
- 「git 十天」这几个数字（两天、四天、两周、十天）的统一口径：没有查到 Linus 自己对它们之间关系的说明。
- 邮件页面（EST 标注）和提交（-0700）的时区没有换算，各按自己的标注写。

### §7、§8

- git-0.01 tarball 的发布邮件和下载地址（只看到 04-08 有人在给 git-0.02 打补丁、Linus 说要做 git-0.03）。
- Linus 对 Petr Baudis 04-10 提议把 `.dircache` 改成 `.git` 的回复。
- 04-20 之前抱怨「先压缩后哈希」这个设计的人的具体邮件；Linus 为什么改，除「everybody who complained ... was right」外的更多原话。
- Linus 2005-04-11 讲「staging area aka current directory cache」的原邮件（Message-ID `Pine.LNX.4.58.0504110928360.1267@ppc970.osdl.org`），只找到 Junio 04-15 的引用。
- 第一版 tree 是平的，改成分层的 tree 对象是哪个提交（Linus 2005-04-09 的邮件说已经改了，见 §6.2；04-17 的 README 提交 `6ad6d3d36c` 的标题提到「分层的 tree 对象」）。
- Cogito 正式改名的公告邮件；git-pasky-0.2 和 0.3 的邮件正文（只看了列表索引里的标题和时间）。
- `commit-tree` 读取账号信息的细节只看到编译日志里的 `pw->pw_name` 两行，没有读 commit-tree.c 全文。
- Linus 或 Junio 说后悔 index 这个设计的话；他们说「index 对新手太难」的话；访谈和文章里对 index 的回顾（这一部分没有搜访谈）。
- 今天的 `git fsck` 为什么对 2005 年的对象报 hash-path mismatch，没有读 Git 源码，只是从输出推断。
- `git restore`、`git switch` 和暂存区叫法之间的关系。
- 仓库查询里 `staging area` 命中的各个文件的具体内容（只用了提交标题和日期）。

### §9、§10

- Linus 对 Junio 2005-04-10 那封「怎么处理改名」的回复：没有查到（§9.1）。
- Ingo Molnar 提议 `rename_commit` 对象的那封原信：没有存，只能从 Linus 回信里的引文看到（§9.2）。
- Junio 在 2005-05-19 以后调整 `-M` 的阈值和规则的过程：没有查（§9.4）。提交 `5c97558c9a` 我只有作者日期，没有提交日期。
- Petr Baudis 说改名检测又慢又不可靠，当时没有给测量；本文也没有测，也没有查到别处的测量（§9.6）。
- `merge-cache` 本身是哪一个提交加入的：日志里只有后来改名成 `merge-index` 的提交（§10.4）。
- `git-merge-one-file-script` 和 `git-resolve-script` 的脚本内容：没有读，所以不知道提交的脚本和 Linus 在 2005-04-18 邮件里的示例脚本有多接近（§10.4）。
- 内核第一次合并的提交，邮件里贴的名字 `5fa17ec1c5` 和今天的 `a4e884a311` 之间的对应没有逐个验证（原因见 §10.3：2005-04-20 仓库整个转换过）；今天仓库里两个 parent 的次序和邮件里是否一致也没有核对。
- `read-tree -m` 的两棵树写法（第三篇 §6.3 切分支用的）是哪天加入的（§10.2）。
- Junio 在 2005-09-09 邮件里提到的更早的 `git-merge` 提案信，和 2005-09-05 起的「Multi-ancestor read-tree notes」线程正文：没有读（§10.6）。
- 「recursive」这个名字 Fredrik 为什么选它：没有找到他的解释；正文里的说法是推测（§10.6）。
- Linus 2005-11-07 的原信（只在 Fredrik 和 Junio 的引用里见到）；Junio 2005-11-08 的 RFC 补丁是否合入、从哪个版本起 recursive 成为默认：没有查到（§10.7）。
- ort 是什么、谁写的、哪个提交加入；Python 版 `recursive-old` 是哪天删除的：没有查（§10.7）。
- 当事人事后的访谈或演讲里对这两个决定的回顾：没有检索。

### §11 到 §13

- 2005-05-12 之前的、更早的差异补丁：Pitre 的邮件标题是「improved delta support」，说明之前有过差异相关的讨论，没有找到更早的补丁（§11.3）。
- 内核历史所有对象内容的总字节数：只有 Mason 的文件系统占用数字和 Linus 的「3.2GB」，3.2GB 是怎么量的没有写（§11.1）。
- Mason 2005-04-25 邮件之后，Linus 有没有回信；Mason 的合并存放补丁有没有被合并进 git（§11.2）。
- 「git 能直接读打包文件」是哪个提交加的（邮件只提到「csum-file: fix missing buf pointer update」这个提交的名字，没有哈希）；`mkdelta.c` 等差异对象的代码什么时候删掉的（§11.6）。
- 打包的默认深度从 10（2005、2006 年的邮件和 IRC 记录）变成 50（今天手册）是哪个版本（§11.8）。
- multi-pack-index 首次引入的版本；sparse-checkout 的 cone 模式首次出现的版本；`init.defaultBranch` 这个配置项和 v2.28.0 的对应关系；v2.32.0 公告的日期；bitmap-index、multi-pack-index、sparse-checkout、ort、SHAttered 的具体作者或发现者的人名（发行说明和文档没有写）（§11.8、§13）。
- 2005 年 6 月 Junio 为什么没有以提交者身份提交的记录；2005 年 4 月 289 个提交里 277 个以外的 12 个提交者是谁（§12.1，没有逐个查）。
- Linus 在 2015 年 Linux Foundation 访谈里对交接的说法：页面里没有这部分内容；Linus 对 Junio 之前具体做过什么的列举：没有找到（§12.5）。
- 存档页面（marc 等）的时间是不是 UTC：我只根据 Message-ID 和提交时间做了推测，没有核实，正文一律用存档页面显示的日期（§11.4、§11.6、§12.2、§12.3、§12.4）。

## 和常见说法不一样的地方

结论：下面按章节列出查到的材料和常见说法对不上的地方。「常见说法」指我动笔之前记得的和查资料时在二手文章里反复见到的说法，没有逐条给二手文章的出处。

### §3 到 §6

1. 常见说法：BitKeeper 撤销免费授权，Linus 被迫写 git。材料里是双向的：McVoy 说 Linus 先认为免费版的成本大于好处并「强烈鼓励」停掉；Linus 4 月 6 日的邮件写的是「我决定不用 BK」，并且 BK 本身没有消失；BitMover 新闻稿只说「用开源客户端替换免费版」，终止日期是 2005-07-01（§4.4、§4.5）。
2. 常见说法：Linus 4 月 6 日宣布要写 git。那天的邮件里没有 git，推荐的是 Monotone，并说别告诉他 subversion（§4.5、§5.1）。
3. 常见说法：看了一圈工具都不行，于是动手。04-07 白天他还在说用邮件补丁加脚本过渡，并说实在做不出就把 SVN 放在可信站点上；对 Monotone 的「太慢」是 04-07 夜里才说的；对 bzr 他没有评价（§5.2、§5.3）。
4. 常见说法：他拒绝 Monotone 只是因为慢。2005 年他同时不满意「一个开发者一个数据库」，2006 年又说签名是浪费时间且设计不对（§5.1、§6.3）。
5. 常见说法：十天写出 git，事发突然。他自己的说法有四个口径（四天、两周、十天到第一次内核提交、十天到能用于内核），2025 年还说动手前想了四个月、前一年 11 或 12 月就开始了（§5.5）。
6. 常见说法：git 来自 Merkle 树或 Venti。Linus 自己点名的命名来源是 Monotone；Venti 是列表读者 04-10 指出的；Venti 论文自己把哈希树归到 Merkle；Monotone 的发布说明里有 merkle 这个词，是在同步的代码上。当事人原话里把 Git 和 Venti、Merkle 连起来的，没有查到（§6.5）。
7. 常见说法：SHA-1 是为了安全。Linus 2025 年说它从来不是为了安全，是为了发现损坏；第一版 README 说信任在 git 之外；2005-04-09 他还说不想把「内容相同则名字相同」锁死（§6.6）。
8. 常见说法：git 一开始就是版本管理系统。04-07 他写「不是 SCM，是分发和归档的机制」，04-10 写对做传统 SCM「零兴趣」（§5.4）。
9. 常见说法：Tridgell 逆向破解了 BK 的软件或协议。三方对他做了什么的描述其实接近：看服务器的 help 输出和 clone 的输出；分歧在这算不算违反授权（§4.4）。
10. 第一版 README 里 Git 的第三种对象叫 changeset，不叫 commit；SHA1 是对压缩后的对象算的，2005-04-20 的提交 d98b46f8d9 才改成先哈希后压缩（§6.2）。
11. The Register 2005-04-22 的「A week ago last Monday」和 BitMover 新闻稿的 4 月 5 日对不上，材料里没有能裁定的，本文以当事方自己发布的日期为准（§4.4）。
12. Mercurial v0.1（2005-04-20）的邮件里没有 git、BitKeeper、Linus 这些词；提到 BK 和 Monotone 的是 v0.2（§5.7）。

### §7、§8

1. 常见说法是 index 先叫 cache，后来才发现它不只是缓存。实际上第一版 README 就说它「可以放真实信息」，是向一个提交推进的「工作进度」；改名的理由（「根本不是缓存」）是 2005-08-17 Barkalow 提出的。
2. 常见说法是 index 这个词是后来才有的。文件路径 `.dircache/index` 在第一个提交里就有；改的是命令名和文档用语，时间是 2005-09（0.99.7）。
3. 常见说法是「staging area」是 2008 年前后为新手发明的叫法。2005-04-11 到 04-19 Linus、Petr Baudis、Junio 都用它；2008 年新增的是 `--staged` 和 `git stage` 两个命令层面的写法。
4. 「stage」这个词在 2005 年指合并时的编号 1、2、3，不是「暂存」；2006-10-19 有用户把两种意思弄混，Linus 回答「应该叫 file stages」。
5. 第一个提交里的哈希是对压缩后的文件算的，不是今天的算法；2005-04-20 才改，Linus 公开承认抱怨的人是对的。今天的 `git fsck` 会把 2005 年的每个对象都判成名字不对。
6. 第一个提交没有 HEAD、引用、分支、标签、配置，tree 是平的；HEAD 最早出现在 04-12 的脚本里。
7. 按 Linus 2006-05-05 自己的说法，计划里是 cache（index）先有，对象库是给它做后备存储的；2005-04-07 的 README 则把对象库写在前面。两份材料顺序不同，我没有 2005 年的材料判断设计时谁先谁后。
8. 04-11 的「staging area」原邮件没有找到，只有 Junio 的引用；常见说法里的日期是从这个引用来的。
9. 文档里「staging area」最早出现的时间，查邮件的那一路看了四个文件，得 2006-12-08；仓库全文查询得 2006-05-21（`Documentation/`）和 2005-04-17（README），以后者为准。
10. `cache.h`、`struct cache_entry`、`--cached` 当时明确说不改，之后长期保留；`cache.h` 到 2023 年的提交说明里还在。

### §9、§10

1. `-M` 的 M 在原帖里是 Move（移动），因为 `r` 已经被 recursive 占用；检测引擎起初在 diff-helper 里，2005-05-19 当天才并入 diff 核心；判断相似度借用了 Nicolas Pitre 的差异（delta）代码（`D-18`、`D-19`）。
2. Linus 对 Woodhouse 的第一封回信不是一口回绝：他允许改名信息写在提交说明的自由格式部分，不允许成为 git 头部的一行（`D-02-linus-0414-1811.txt` 第 35–50 行）；他给的做法是先单独提交改名、再提交内容改动（`D-03`）。他反对的是把改名放进 git 的核心模型。
3. Linus 的立场没变，理由在变：2005-04 是模型要干净和移动函数更常见，2005-10 加上用户不知道什么时候改了名，2006-03 加上跟踪文件身份本身有问题（§9.5）。
4. Junio 2005-05-14 说自己不需要改名跟踪，五天后他发出了 `-M`；他说是在帮对改名跟踪有兴趣的人（`D-16`、`D-17`）。2006-03-04 他又说，有人试过沿提交链的合并策略之前，他不想考虑把改名记进提交（`D-29`）。
5. recursive 起初不是为改名设计的，它要处理的是共同祖先不唯一；改名处理是 2005-10-02 才补上的（`D-44` 第 24–26 行，`D-47`）。
6. recursive 的名字：Junio 先临时叫 `fredrik`，要求在 0.99.7 前改；Fredrik 在 2005-09-13 提了 recursive（`D-46`）。
7. octopus 合并（2005-08-20）早于 `git merge` 驱动（2005-09-09 起）；`git merge` 把 resolve 和 octopus 都变成了策略（`D-51`、`D-52`）。
8. C 版本的 recursive 不是 Fredrik 写的，是 Alex Riesen 起头、Johannes Schindelin 接着做；过渡期里叫 merge-recur；GIT 1.4.3 里替换了 Python 版（`D-54`、`D-57`、`D-59`、`D-61`）。
9. `merge-cache` 的调用约定是 4 个参数（最多三个临时文件，加仓库里的路径），不是 3 个（`D-37` 第 51–54 行，`D-38` 第 55–56 行）。
10. 内核仓库里最早的合并是 `a4e884a311`，不是按 first-parent 链取到的前几个；最早 8 个合并里有 2 个是 James Bottomley 做的，不是 Linus（`O1f-followup.log` 第 76–84 行）。
11. 邮件里贴的第一次合并的提交名和 parent 与今天内核仓库里的不同，题目、说明、时间戳相同；原因是 2005-04-20 仓库整个转换过，所有对象的名字都换了（§10.3、§7.5）。
12. 2005-04-16 的 stage 规则当天改了一次：早上只有三处完全相同才收拢，下午改成两棵相同也收拢（`D-32`、`D-33`）。
13. Fredrik 2005-08-26 统计的 400 个合并（5996 个提交）和本文用的 132 个合并（到 v2.6.12 为止），统计范围不同，不矛盾（`D-44`，`O1f-followup.log`）。
14. 存档 2005-05-19 02:05:28 的预览邮件，按美国西部时间是 5 月 18 日晚上。

### §11 到 §13

- 常见说法是 Linus 为了省磁盘空间做了打包文件。邮件里 4 月他说磁盘是最便宜的资源（`E-46-linus-disk-cheap-0421.txt` 第 41–46 行），起因是 6 月 25 日 kernel.org 的 rsync 镜像被大量小文件拖慢（E-49、E-50、E-51）；差异压缩是做打包文件时一并做进去的。
- 常见说法是 Linus 4 月反对打包。他反对的是 Mason 的具体做法，理由是换新次数和文件系统块大小；同一封邮件里他说不用差异表示很难做得更好（`E-45-linus-careful-0421.txt` 第 26–42 行）。
- 打包文件不是「6 月底某天发布格式」：6 月 25 日提出，当天提交了 `pack-objects.c`（c323ac7d9c）和 `unpack-objects.c`（bad50dc80f），6 月 26 日邮件给出用法和数字。
- pack-heuristics 文档记录的是 2006-02-10 的 IRC，不是 2005 年；文档里窗口、深度默认都是 10，和 2005-06-28 邮件里示例的 `--window=50 --depth=50` 不同，也和今天手册的默认深度 50 不同。
- 交接日期：邮件是 2005-07-27，2025 年访谈里 Linus 说「大概 8 月」；Linus 邮件说「三个多月」，访谈说「三四个月」。本文用邮件。
- v0.99 是 Linus 打的标签（2005-07-11，标签对象没有 tagger 行），1.0.0 是 Junio 打的（2005-12-21）；Junio 自己说「1.0.0」这个名字不代表重要的里程碑。
- 同一个窗口 100，Linus 当天两封信给的内核打包大小和用时不同（70MB、约 15 分钟对 62M、11 分 54 秒），材料没有说明原因（§11.5）。
- 整理材料 `FACTS-origin-history.md` 里「2005 年不同作者姓名总数 131」，日志 `O1c-stats.log` 第 68 行是 132；FACTS 里 2005-09 仅按姓名数 39，日志第 45 行是 40。本文以日志为准。

## 资料清单

结论：下面是正文引用过的资料，按章节分组。每条最后是存档文件名，对应 `src/pages/` 或 `src/logs/` 里的文件。

### §3 到 §6

- Linus Torvalds，2002-02-01，LKML 回复，https://lkml.iu.edu/hypermail/linux/kernel/0202.0/0006.html，`A-36-linus-2002-02-01-patch-penguin.txt`
- Linus Torvalds，2002-02-05，linux-2.5.4-pre1 - bitkeeper testing，https://lkml.iu.edu/hypermail/linux/kernel/0202.0/0989.html，`A-05-linus-2.5.4-pre1-bk-testing.txt`
- Linus Torvalds，2002-02-06，Re: linux-2.5.4-pre1 - bitkeeper testing，https://lkml.iu.edu/hypermail/linux/kernel/0202.0/1142.html，`A-08-linus-bk-testing-reply-1.txt`
- Linus Torvalds，2002-02-06，Re: linux-2.5.4-pre1 - bitkeeper testing，https://lkml.iu.edu/hypermail/linux/kernel/0202.0/1229.html，`A-09-linus-bk-testing-reply-2.txt`
- Linus Torvalds（含 Jeff Garzik 的引文），2002-02-08，Re: Submitting BK patches...，https://lkml.iu.edu/hypermail/linux/kernel/0202.1/0259.html，`A-06-linus-submitting-bk-patches.txt`
- Linus Torvalds，2002-03-07，Re: Petition Against Official Endorsement of BitKeeper by Linux Maintainers，https://lkml.iu.edu/hypermail/linux/kernel/0203.0/1646.html，`A-07-lkml-0203-petition.txt`
- corbet（LWN），2002-10-09，The BitKeeper non-compete clause，https://lwn.net/Articles/12120/，`A-10-lwn-12120-noncompete.txt`
- Richard Stallman，2002-10-13，Bitkeeper outragem, old and new，https://marc.info/?l=linux-kernel&m=103454948625224&w=2，`A-16-marc-103454948625224.txt`
- BitMover，2005-03-17，新闻稿（Wayback 存档），http://web.archive.org/web/20050411013059/http://www.bitkeeper.com/press/2005-03-17.html，`A-19-wayback-bitmover-press-20050317.txt`
- BitMover，2005-04-05，新闻稿（Wayback 存档），http://web.archive.org/web/20050411013059/http://www.bitkeeper.com/press/2005-04-05.html，`A-18-wayback-bitmover-press-20050405.txt`
- BitMover，BitKeeper FAQ（Wayback 2005-04-11 存档），http://web.archive.org/web/20050411013059/http://www.bitkeeper.com/Products.BK_Pro.FAQ.html，`A-25-wayback-bk-faq-20050411.txt`
- Linus Torvalds，2005-04-06，Kernel SCM saga..，https://lkml.iu.edu/hypermail/linux/kernel/0504.0/1540.html，`A-01-kernel-scm-saga.txt`
- corbet（LWN），2005-04-06，The kernel and BitKeeper part ways，https://lwn.net/Articles/130746/，`A-04-lwn-130746.txt`
- Joe Barr（NewsForge），2005-04-11，BitKeeper and Linux: The end of the road?，https://www.linux.com/news/bitkeeper-and-linux-end-road/，`A-33-newsforge-20050411-end-of-road.txt`
- corbet（LWN），2005-04-21，How Tridge reverse engineered BitKeeper，https://lwn.net/Articles/132938/，`A-03-lwn-132938.txt`
- Andrew Orlowski（The Register），2005-04-22，Tridgell drops Bitkeeper bombshell，https://www.theregister.com/software/2005/04/22/tridgell-drops-bitkeeper-bombshell/1445822，`A-13-register-20050422-tridgell-bombshell.txt`
- Linus Torvalds，2005-04-07，Re: Kernel SCM saga..（回复 Paul Mackerras），https://lkml.iu.edu/hypermail/linux/kernel/0504.0/1826.html，`B-04-lkml-0504-0-1826.txt`
- Linus Torvalds，2005-04-07，Re: Kernel SCM saga..（回复 David Woodhouse），https://lkml.iu.edu/hypermail/linux/kernel/0504.0/1831.html，`B-05-lkml-0504-0-1831.txt`
- Linus Torvalds，2005-04-07，Re: Kernel SCM saga..（回复 Martin Pool），https://lkml.iu.edu/hypermail/linux/kernel/0504.0/1954.html，`B-08-lkml-0504-0-1954.txt`
- Linus Torvalds，2005-04-07，Re: Kernel SCM saga..（回复 Chris Wedgwood），https://lkml.iu.edu/hypermail/linux/kernel/0504.0/2022.html，`B-09-lkml-0504-0-2022.txt`（同一封另存为 `C-02-lkml-linus-0407-sparse-git-challenge.txt`）
- Linus Torvalds，2005-04-08，Re: Kernel SCM saga..（回复 Martin Pool），https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0020.html，`B-10-lkml-0504-1-0020.txt`
- Linus Torvalds，2005-04-08，Re: Kernel SCM saga..（回复 Andrea Arcangeli），https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0140.html，`B-11-lkml-0504-1-0140.txt`
- Linus Torvalds，2005-04-08，Re: Kernel SCM saga..（回复 ross），https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0157.html，`B-12-lkml-0504-1-0157.txt`
- Linus Torvalds，2005-04-08，Re: Kernel SCM saga..（回复 Matthias-Christian Ott），https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0175.html，`B-13-lkml-0504-1-0175.txt`
- Linus Torvalds，2005-04-08，Re: Kernel SCM saga..（回复 Chris Wedgwood），https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0190.html，`B-14-lkml-0504-1-0190.txt`
- Linus Torvalds，2005-04-08，Re: Kernel SCM saga..（回复 Matthias-Christian Ott），https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0200.html，`B-15-lkml-0504-1-0200.txt`
- Linus Torvalds，2005-04-08，Re: Kernel SCM saga..（回复 Andrea Arcangeli），https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0291.html，`B-22-lkml-0504-1-0291.txt`
- Linus Torvalds，2005-04-09，Re: Kernel SCM saga..（回复 Paul Jackson），https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0402.html，`B-25-lkml-0504-1-0402.txt`
- Linus Torvalds，2005-04-09，Re: more git updates..，https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0467.html，`C-100-lkml-linus-0409-tree-recursion.txt`
- Ralph Corderoy，2005-04-10，Re: more git updates..，https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0534.html，`B-53-lkml-0504-1-0534-corderoy-venti.txt`
- Linus Torvalds，2005-04-10，Re: more git updates..（回复 Junio C Hamano 的重命名问题），https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0563.html，`B-29-lkml-0504-1-0563.txt`
- C. Scott Ananian，2005-04-20，Re: WARNING! Object DB conversion，https://marc.info/?l=git&m=111401093118366&w=2，`E-18-object-db-conversion.txt`
- Matt Mackall，2005-04-20，Mercurial v0.1 - a minimal scalable distributed SCM，https://lkml.iu.edu/hypermail/linux/kernel/0504.2/0670.html，`B-61-lkml-0504-2-0670-mercurial-v01.txt`
- Matt Mackall，2005-04-21，Mercurial distributed SCM v0.2，https://lkml.iu.edu/hypermail/linux/kernel/0504.2/0963.html，`B-62-lkml-0504-2-0963-mercurial-v02.txt`
- Matt Mackall，2005-04-25，Mercurial 0.3 vs git benchmarks，https://lkml.iu.edu/hypermail/linux/kernel/0504.3/0407.html，`B-64-lkml-0504-3-0407-mercurial-03-bench.txt`
- Linus Torvalds，2005-04-25，Re: Mercurial 0.3 vs git benchmarks，https://lkml.iu.edu/hypermail/linux/kernel/0504.3/0418.html，`B-65-lkml-0504-3-0418-linus-reply.txt`
- Linus Torvalds，2006-05-05，Re: [ANNOUNCE] Git wiki，https://public-inbox.org/git/Pine.LNX.4.64.0605050944200.3622@g5.osdl.org/，`B-55-linus-2006-05-05-git-list.txt`
- Linus Torvalds，2007-05，Google 演讲（git wiki 第三方转录），https://git.wiki.kernel.org/index.php/LinusTalk200705Transcript，`B-45-wikikernel-linustalk.txt`
- Linus Torvalds，2015-04-06，10 Years of Git: An Interview with Git Creator Linus Torvalds，https://www.linuxfoundation.org/blog/blog/10-years-of-git-an-interview-with-git-creator-linus-torvalds，`A-26-lf-2015-10-years-of-git.txt`（同一页另存为 `B-43-lf-10-years-of-git.txt`）
- Linus Torvalds（采访人 Taylor Blau），2025-04-07 发布，Git turns 20: A Q&A with Linus Torvalds，https://github.blog/open-source/git/git-turns-20-a-qa-with-linus-torvalds/，`B-42-github-git-turns-20.txt`
- ris（LWN），2016-05-10，BitKeeper's open source release（引 McVoy 在 Hacker News 的话），https://lwn.net/Articles/686896/，`A-34-lwn-686896-bk-open-source.txt`
- graydon hoare（署名），Monotone Documentation，Wayback 2004-12-21 存档，http://web.archive.org/web/20041221124136/http://venge.net/monotone/monotone.html，`B-46-monotone-manual-2004-12.txt`
- Monotone NEWS，Wayback 2005-12-18 存档，http://web.archive.org/web/20051218110623/http://www.venge.net/monotone/NEWS，`B-48-monotone-NEWS-2005-12.txt`
- Sean Quinlan，Sean Dorward，Venti: a new approach to archival storage，FAST 2002，https://www.usenix.org/legacy/publications/library/proceedings/fast02/quinlan/quinlan_html/index.html，`B-49-venti-paper-html.txt`
- Ralph C. Merkle，A Certified Digital Signature（1979 年修订稿），https://www.ralphmerkle.com/papers/Certified1979.pdf，`B-51-merkle-certified1979-pdf.txt`
- BitKeeper Documentation，bk terms(7.3ce)，https://bitkeeper.org/man/terms.html，`B-56-bitkeeper-terms-man.txt`
- BitKeeper 源码笔记 SORTKEYS（页脚 2016-06-07），https://www.bitkeeper.org/src-notes/SORTKEYS.html，`B-59-bitkeeper-sortkeys.txt`
- BitKeeper 源码笔记 CHANGESET（页脚 2016-11-29，只用了页脚日期），https://www.bitkeeper.org/src-notes/CHANGESET.html，`B-57-bitkeeper-src-notes-changeset.txt`
- Linus Torvalds，Git 第一版 README，随提交 e83c5163316f89bfbde7d9ab23ca2e25604af290（2005-04-07T15:13:13-07:00），https://github.com/git/git/commit/e83c516331，`O1-first-README.txt`
- Git 仓库根提交和统计，https://github.com/git/git/commit/e83c516331，`O1a-root.log`
- Git 仓库提交 d98b46f8d9（2005-04-20T01:10:46-07:00）和 7096a645cd（2005-05-22），https://github.com/git/git/commit/d98b46f8d9，`O1d1-events-1.log`
- Linux 内核仓库第一个 git 提交 1da177e4c3（2005-04-16T15:20:36-07:00），网址：日志里没有记录，`O1e-kernel.log`

### §7、§8

- Linus Torvalds，2005-04-07，第一个提交 `e83c5163316f` 的 README，https://github.com/git/git/commit/e83c5163316f89bfbde7d9ab23ca2e25604af290，`O1-first-README.txt`
- Linus Torvalds，2005-04-07，第一个提交的 cache.h 和提交信息、根提交列表，https://github.com/git/git/commit/e83c5163316f89bfbde7d9ab23ca2e25604af290，`O1a-root.log`、`O1g-followup-b.log`
- 作者（我）在虚拟机里编译第一个提交，2026-11-22，无网址，`O2-first-commit-build.log`
- 作者（我）在虚拟机里运行第一个提交（两遍）和对照，2026-11-22，无网址，`O3-first-commit-run.log`、`O3b-first-commit-run-2.log`、`O4-compare-runs.log`
- git 仓库提交记录查询，2026-11-22，无网址（本地克隆 https://github.com/git/git.git），`O1b-first60.log`、`O1d1-events-1.log`、`O1d2-events-1b.log`、`O1d4-events-7to9.log`、`O1d6-events-13to15.log`、`O1e-kernel.log`、`O1f-followup.log`、`FACTS-origin-history.md`
- Linus Torvalds，2005-04-07，Re: Kernel SCM saga..，https://lkml.iu.edu/hypermail/linux/kernel/0504.0/2022.html，`C-02-lkml-linus-0407-sparse-git-challenge.txt`
- Marcel Lanz，2005-04-08，git on sarge（针对 git-0.02 的补丁），https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0034.html，`C-121-lkml-holtmann-0408-git-0.02-patch.txt`
- Linus Torvalds，2005-04-08，git-0.03 tar-file，https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0295.html，`C-108-lkml-linus-0408-git-0.03-tarfile.txt`
- Linus Torvalds，2005-04-08，cat-file、commit、.dircache，https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0157.html，`C-90-lkml-linus-0408-cat-file-commit-dircache.txt`
- Linus Torvalds，2005-04-08，git 写了四天，https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0190.html，`C-95-lkml-linus-0408-four-days.txt`
- Linus Torvalds，2005-04-08，show-diff 0.15 秒，https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0175.html，`C-117-lkml-linus-0408-show-diff-015s.txt`
- Linus Torvalds，2005-04-08，index 文件和 stat，https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0212.html，`C-92-lkml-linus-0408-index-file-stat.txt`
- Linus Torvalds，2005-04-08，index 里的 stat 信息，https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0217.html，`C-93-lkml-linus-0408-index-stat-info.txt`
- Linus Torvalds，2005-04-08，index 文件里的 inode，https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0225.html，`C-94-lkml-linus-0408-inode-in-index-file.txt`
- Linus Torvalds，2005-04-08，后备系统（bk 树的请求），https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0020.html，`C-115-lkml-linus-0408-bk-tree-ask.txt`
- Linus Torvalds，2005-04-09，哈希的反向依赖，https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0402.html，`C-97-lkml-linus-0409-sha-reverse-dependency.txt`
- Linus Torvalds，2005-04-09，内核树的数字，https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0440.html，`C-99-lkml-linus-0409-kernel-numbers.txt`
- Linus Torvalds，2005-04-09，read-tree 只更新 index，https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0434.html，`C-98-lkml-linus-0409-more-git-updates-index.txt`
- Petr Baudis，2005-04-10，git-pasky-0.1 发布，https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0565.html，`C-101-lkml-baudis-0410-git-pasky-0.1.txt`
- Petr Baudis，2005-04-10，目录名建议 .git，https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0671.html，`C-103-lkml-baudis-0410-dircache-name-awful.txt`
- LKML 0504.1 列表索引，2005-04，https://lkml.iu.edu/hypermail/linux/kernel/0504.1/index.html，`C-119-lkml-index-0504.1.txt`
- Linus Torvalds，2005-04-12，commit 401 字节（199 个版本 111MB），https://lkml.iu.edu/hypermail/linux/kernel/0504.1/1430.html，`C-105-lkml-linus-0412-commit-401-bytes.txt`
- Linus Torvalds，2005-04-13，git 话题改去 git 邮件列表，https://lkml.iu.edu/hypermail/linux/kernel/0504.1/1803.html，`C-107-lkml-linus-0413-git-mailing-list.txt`
- Steven Cole（Peter Williams 引用），2005-04-14，给 SCM 起名，https://marc.info/?l=git&m=111352071400401&w=2，`C-10-marc-naming-the-scm-0414.txt`
- Petr Baudis，2005-04-14，Re: Merge with git-pasky II.，https://public-inbox.org/git/20050414202016.GC22699@pasky.ji.cz/raw，`C-52-pi-baudis-staging-area-0414.txt`
- Junio C Hamano（引用 Linus 2005-04-11），2005-04-15，Re: Merge with git-pasky II.，https://public-inbox.org/git/7vwtr4ibkt.fsf@assigned-by-dhcp.cox.net/raw，`C-51-pi-junio-quoting-linus-staging-area-0415.txt`
- Petr Baudis（引用 Linus），2005-04-16，write-tree、git-pasky 0.4、Cogito，https://marc.info/?l=git&m=111366566224779&w=2，`C-43-marc-write-tree-pasky-0.4-cogito-0416.txt`
- Thomas Gleixner，2005-04-16，完整内核历史导出，https://marc.info/?l=git&m=111366346505977&w=2，`C-04-marc-gleixner-bk-git-export-0416.txt`
- Linus Torvalds，2005-04-16，Merge with git-pasky II（sha1 与 sha256），https://public-inbox.org/git/Pine.LNX.4.58.0504160913180.7211@ppc970.osdl.org/raw，`C-71-pi-linus-merge-pasky-II-0416.txt`
- Junio C Hamano，2005-04-17，Issues with higher-order stages in dircache，https://marc.info/?l=git&m=111371771610298&w=2，`C-08-marc-junio-higher-order-stages-0417.txt`
- Junio C Hamano，2005-04-17，Summary of "read-tree -m O A B" mechanism，https://marc.info/?l=git&m=111373206222847&w=2，`C-09-marc-junio-read-tree-m-summary-0417.txt`
- Linus Torvalds，2005-04-19，[RFC] Possible strategy cleanup 的回复，https://public-inbox.org/git/Pine.LNX.4.58.0504191846290.6467@ppc970.osdl.org/raw，`C-70-pi-linus-strategy-cleanup-add-remove-0419.txt`
- Junio C Hamano，2005-04-19，同一线程的回复，https://public-inbox.org/git/7voecakmlq.fsf@assigned-by-dhcp.cox.net/raw，`C-53-pi-junio-staging-area-dircache-0415.txt`
- Linus Torvalds，2005-04-19，index-cache，https://lkml.iu.edu/hypermail/linux/kernel/0504.2/0564.html，`C-111-lkml-linus-0419-index-cache.txt`
- Linus Torvalds，2005-04-20，object db conversion，https://public-inbox.org/git/Pine.LNX.4.58.0504200144260.6467@ppc970.osdl.org/raw，`C-60-pi-linus-object-db-conversion-0420.txt`
- Linus Torvalds，2005-04-20，Linux 2.6.12-rc3，https://lkml.iu.edu/hypermail/linux/kernel/0504.2/0784.html，`C-112-lkml-linus-0420-2.6.12-rc3.txt`
- Petr Baudis，2005-04-24，Cogito 改名的理由，https://marc.info/?l=git&m=111437551927840&w=2，`C-42-marc-baudis-humble-request-cogito-0424.txt`
- Nicolas Pitre（引用 Linus 2005-04-29），2005-04-30，git- 前缀改名，https://marc.info/?l=git&m=111487113729318&w=2，`C-22-marc-pitre-big-git-command-renaming-0430.txt`
- Daniel Barkalow（Johannes Schindelin 引用），2005-08-17，First stab at glossary，https://marc.info/?l=git&m=112431715617891&w=2，`C-34-marc-schindelin-first-stab-glossary-0817.txt`
- Junio C Hamano，2005-09-02，Tool renames?，https://marc.info/?l=git&m=112562154032642&w=2，`C-36-marc-junio-cache-index-0902.txt`
- Junio C Hamano，2005-09-03，术语草案，https://marc.info/?l=git&m=112572754330173&w=2，`C-37-marc-junio-say-index-for-cache-0903.txt`
- Daniel Barkalow，2005-09-03，对草案的回复，https://marc.info/?l=git&m=112573028405289&w=2，`C-38-marc-barkalow-reply-0903.txt`
- Junio C Hamano，2005-09-08，GIT 0.99.6 公告，https://marc.info/?l=git&m=112613813122640&w=2，`C-31-marc-junio-git-0.99.6-0908.txt`
- Junio C Hamano，2005-09-08，改名后的 master，https://marc.info/?l=git&m=112621771225597&w=2，`C-27-marc-junio-tool-renames-ls-files-0908.txt`
- Junio C Hamano，2005-09-18，GIT 0.99.7 公告，https://public-inbox.org/git/7vwtleyml5.fsf@assigned-by-dhcp.cox.net/raw，`C-80-pi-junio-announce-git-0.99.7-0918.txt`
- Junio C Hamano（Andreas Ericsson 引用），2005-11-11，文档里 cache 改 index，https://public-inbox.org/git/43748566.2070204@op5.se/raw，`C-81-pi-ericsson-cache-to-index-docs-1111.txt`
- Lukas Sandstrom、Junio C Hamano（Josef Weidendorfer 引用），2005-11-16，弃用 cache 选项，https://marc.info/?l=git&m=113213284124752&w=2，`C-30-marc-weidendorfer-deprecate-cache-1116.txt`
- Linus Torvalds，2006-05-05，Re: [ANNOUNCE] Git wiki，https://public-inbox.org/git/Pine.LNX.4.64.0605050944200.3622@g5.osdl.org/，`B-55-linus-2006-05-05-git-list.txt`
- Linus Torvalds，2006-10-19，stage 与 cached，https://public-inbox.org/git/Pine.LNX.4.64.0610190853180.3962@g5.osdl.org/raw，`C-55-pi-linus-stage-vs-cached-1019.txt`
- Linus Torvalds，2006-11-29，Re: git and bzr，https://public-inbox.org/git/Pine.LNX.4.64.0611290922410.3513@woody.osdl.org/raw，`C-74-pi-linus-git-and-bzr-1129.txt`
- Linus Torvalds，2006-11-30，commit -a 与 index，https://public-inbox.org/git/Pine.LNX.4.64.0611300749560.3513@woody.osdl.org/raw，`C-58-pi-linus-commit-a-1130.txt`
- Carl Worth，2006-12-01，introduce git stage，https://public-inbox.org/git/87slfzfri7.wl%25cworth@cworth.org/raw，`C-57-pi-worth-introduce-git-stage-1201.txt`
- Junio C Hamano，2006-12-08，提交 6c96753df9（git-commit 文档重写），https://api.github.com/repos/git/git/commits/6c96753df9，`C-44-git-commit-6c96753df9-git-commit-rewrite-20061208.txt`
- Junio C Hamano，2008-06-27，Re: partial commits，https://marc.info/?l=git&m=121459073215377&w=2，`C-19-marc-junio-reply-partial-commits-0806.txt`
- David Symonds，2008-10-28，git-diff --staged 的补丁邮件，https://public-inbox.org/git/1225237145-95435-1-git-send-email-dsymonds@gmail.com/raw，`C-62-pi-symonds-git-staged-alias-1028.txt`
- David Symonds，2008-10-29，提交 2baf1850ce，https://api.github.com/repos/git/git/commits/2baf1850ceb01dfbee862e30f2a69cf6064e13eb，`C-48-git-commit-diff-staged-2baf1850ce-20081029.txt`
- Junio C Hamano，2008-11-12，staged 同义词，https://public-inbox.org/git/7vljvooi8w.fsf@gitster.siamese.dyndns.org/raw，`C-64-pi-junio-staged-synonym-1112.txt`
- Scott Chacon，2008-12-01，提交 11920d28da（git stage 别名），https://api.github.com/repos/git/git/commits/11920d28da1ac1b65eb4041c1b7355924e5d1366，`C-21-git-commit-stage-alias-20081201.txt`
- Git 1.6.1 发行说明（Documentation/RelNotes-1.6.1.txt，页面无日期），https://api.github.com/repos/git/git/contents/Documentation/RelNotes-1.6.1.txt?ref=v1.6.1，`C-45-git-relnotes-1.6.1.txt`

### §9、§10

- Junio C Hamano，2005-04-10（Sun Apr 10 2005 - 02:53:22 EST），Re: more git updates..，https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0501.html，`C-116-lkml-hamano-0410-first-post.txt`
- Linus Torvalds，2005-04-08（Fri Apr 08 2005 - 10:50:53 EST），Re: Kernel SCM saga..，https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0157.html，`C-90-lkml-linus-0408-cat-file-commit-dircache.txt`
- David Woodhouse，2005-04-14 17:54:20，Handling renames.，https://marc.info/?l=git&m=111350128515079&w=2，`D-01-dwmw-handling-renames-0414.txt`
- Linus Torvalds，2005-04-14 18:11:53，Re: Handling renames.，https://marc.info/?l=git&m=111350225713964&w=2，`D-02-linus-0414-1811.txt`
- Linus Torvalds，2005-04-14 18:32:34，Re: Handling renames.，https://marc.info/?l=git&m=111350348816088&w=2，`D-03-linus-0414-1832-bzzt.txt`
- Linus Torvalds，2005-04-14 18:48:44，Re: Handling renames.，https://marc.info/?l=git&m=111350453017266&w=2，`D-04-linus-0414-1848-not-an-scm.txt`
- David Woodhouse，2005-04-14 19:09:36，Re: Handling renames.，https://marc.info/?l=git&m=111350581116429&w=2，`D-05-dwmw-0414-1909-merge-cost.txt`
- Ingo Molnar，2005-04-14 18:58:41，Re: Handling renames.，https://marc.info/?l=git&m=111350514017055&w=2，`D-07-ingo-0414-rename-in-commit.txt`
- David Woodhouse，2005-04-15 13:53:12，Re: Handling renames.，https://marc.info/?l=git&m=111357321328265&w=2，`D-08-dwmw-0415-annotate-moves.txt`
- Bram Cohen，2005-04-26 18:55:50，Re: Merge with git-pasky II.，https://marc.info/?l=git&m=111454179311023&w=2，`D-11-bram-0426-renames-merge.txt`
- Linus Torvalds，2005-04-26 19:58:18，Re: Merge with git-pasky II.，https://marc.info/?l=git&m=111454540821607&w=2，`D-12-linus-0426-1958.txt`
- Tom Lord，2005-04-26 20:30:04，Re: Merge with git-pasky II.，https://marc.info/?l=git&m=111454750313393&w=2，`D-13-tomlord-0426.txt`
- Linus Torvalds，2005-04-26 20:58:44，Re: Merge with git-pasky II.，https://marc.info/?l=git&m=111454901913661&w=2，`D-14-linus-0426-2058.txt`
- Linus Torvalds，2005-04-26 21:25:02，Re: Merge with git-pasky II.，https://marc.info/?l=git&m=111455060110955&w=2，`D-15-linus-0426-2125-trivial-part.txt`
- Junio C Hamano，2005-05-14 16:05:30，Re: Rename tracking，https://marc.info/?l=git&m=111608679016342&w=2，`D-16-junio-0514-no-need.txt`
- Junio C Hamano，2005-05-14 16:36:22，Re: Rename tracking，https://marc.info/?l=git&m=111608865124028&w=2，`D-17-junio-0514-blame.txt`
- Junio C Hamano，2005-05-19 02:05:28，[preview] diff-helper rename detection.，https://marc.info/?l=git&m=111646842828254&w=2，`D-18-junio-0519-preview.txt`
- Junio C Hamano，2005-05-19 10:32:35，[PATCH] Detect renames in diff family.，https://marc.info/?l=git&m=111649902329997&w=2，`D-19-junio-0519-detect-renames-M.txt`
- Linus Torvalds，2005-05-19 03:01:03，Re: [preview] diff-helper rename detection.，https://marc.info/?l=git&m=111647162629099&w=2，`D-20-linus-0519-0301.txt`
- Linus Torvalds，2005-05-19 16:19:28，Re: [PATCH] Detect renames in diff family.，https://marc.info/?l=git&m=111651952608363&w=2，`D-21-linus-0519-1619-whatchanged-M.txt`
- Petr Baudis，2005-10-22 00:47:43，Handling renames.，https://marc.info/?l=git&m=112994208900736&w=2，`D-22-pasky-1022-handling-renames.txt`
- Linus Torvalds，2005-10-22 01:28:54，Re: Handling renames.，https://marc.info/?l=git&m=112994455400038&w=2，`D-23-linus-1022-0128.txt`
- Petr Baudis，2005-10-22 01:51:09，Re: Handling renames.，https://marc.info/?l=git&m=112994592731184&w=2，`D-24-pasky-1022-0151.txt`
- Junio C Hamano，2005-10-22 02:10:59，Re: Handling renames.，https://marc.info/?l=git&m=112994707411513&w=2，`D-25-junio-1022-edges.txt`
- Linus Torvalds，2005-10-22 03:23:36，Re: Handling renames.，https://marc.info/?l=git&m=112995143828529&w=2，`D-26-linus-1022-0323.txt`
- Linus Torvalds，2006-03-01 17:13:53，Re: impure renames / history tracking，https://marc.info/?l=git&m=114123702826251&w=2，`D-27-linus-0301-2006-identity.txt`
- Junio C Hamano，2006-03-01 19:56:52，Re: impure renames / history tracking，https://marc.info/?l=git&m=114124304803070&w=2，`D-28-junio-0301-2006-impure.txt`
- Junio C Hamano，2006-03-04 04:03:32，On recording renames，https://marc.info/?l=git&m=114144503318380&w=2，`D-29-junio-0304-2006-on-recording-renames.txt`
- Linus Torvalds，2006-03-04 17:36:09，Re: On recording renames，https://marc.info/?l=git&m=114149406000306&w=2，`D-30-linus-0304-2006-reply.txt`
- Linus Torvalds，2005-04-16 05:02:36，Re: [PATCH 3/2] merge-trees script for Linus git，https://marc.info/?l=git&m=111362766931476&w=2，`D-31-linus-0416-0502-cunning-plan.txt`
- Linus Torvalds，2005-04-16 06:26:17，Re: [PATCH 3/2] merge-trees script for Linus git，https://marc.info/?l=git&m=111363270608902&w=2，`D-32-linus-0416-0626-stages.txt`
- Linus Torvalds，2005-04-16 15:28:50，Re: [PATCH 3/2] merge-trees script for Linus git，https://marc.info/?l=git&m=111366524603009&w=2，`D-33-linus-0416-1528.txt`
- Linus Torvalds，2005-04-16 16:36:25，Re: [PATCH 3/2] merge-trees script for Linus git，https://marc.info/?l=git&m=111366936614591&w=2，`D-34-linus-0416-1636.txt`
- Junio C Hamano，2005-04-17 10:00:22，Summary of "read-tree -m O A B" mechanism，https://marc.info/?l=git&m=111373206222847&w=2，`D-35-junio-0417-read-tree-summary.txt`
- Linus Torvalds，2005-04-17 22:10:25，First ever real kernel git merge!，https://marc.info/?l=git&m=111377572329534&w=2，`D-36-linus-0417-first-merge.txt`（同一封另存为 `C-06-marc-linus-first-kernel-merge-0417.txt`）
- Linus Torvalds，2005-04-18 02:05:53，Re: [PATCH] "checkout-cache -m" writes unmerged contents for each，https://marc.info/?l=git&m=111378985715781&w=2，`D-37-linus-0418-merge-cache-proposal.txt`
- Linus Torvalds，2005-04-18 03:05:16，Re: [PATCH] "checkout-cache -m" writes unmerged contents for each，https://marc.info/?l=git&m=111379341810509&w=2，`D-38-linus-0418-merge-cache-pushed.txt`
- Linus Torvalds，2005-05-27 05:15:43，Re: resolving merge conflicts?，https://marc.info/?l=git&m=111717083330162&w=2，`D-39-linus-0527-resolving-conflicts.txt`
- Bram Cohen，2005-04-27 20:25:18，The criss-cross merge case，https://marc.info/?l=git&m=111463358500362&w=2，`D-41-bram-0427-criss-cross.txt`
- Daniel Barkalow，2005-04-27 23:32:08，Re: The criss-cross merge case，https://marc.info/?l=git&m=111464483019654&w=2，`D-42-barkalow-0427-criss-cross.txt`
- Daniel Barkalow，2005-08-25 03:32:19，[RFC] Looking at multiple ancestors in merge，https://marc.info/?l=git&m=112494054924323&w=2，`D-43-barkalow-0825-multi-ancestors.txt`
- Fredrik Kuivinen，2005-08-26 18:47:31，[RFC, PATCH] A new merge algorithm (EXPERIMENTAL)，https://marc.info/?l=git&m=112508217017427&w=2，`D-44-fredrik-0826-new-merge-algorithm.txt`
- Linus Torvalds，2005-08-27 00:38:21，Re: [RFC, PATCH] A new merge algorithm (EXPERIMENTAL)，https://marc.info/?l=git&m=112510311625218&w=2，`D-45-linus-0827-reply.txt`
- Fredrik Kuivinen，2005-09-13 06:22:26，[PATCH] Rename the 'fredrik' merge strategy to 'recursive'.，https://marc.info/?l=git&m=112659260017502&w=2，`D-46-fredrik-0913-rename-recursive.txt`
- Fredrik Kuivinen，2005-10-02 15:43:07，[PATCH] Teach the recursive merge strategy about renames.，https://marc.info/?l=git&m=112826783030832&w=2，`D-47-fredrik-1002-recursive-renames.txt`
- Junio C Hamano，2005-11-08 00:13:38，Re: Comments on recursive merge..，https://marc.info/?l=git&m=113140883307188&w=2，`D-48-junio-1108-0013-recursive-default.txt`
- Linus Torvalds，2005-11-08 00:33:56，Re: Comments on recursive merge..，https://marc.info/?l=git&m=113141014610269&w=2，`D-49-linus-1108-0033.txt`
- Junio C Hamano，2005-11-08 16:21:28，[RFC/PATCH] Make git-recursive the default strategy for git-pull.，https://marc.info/?l=git&m=113146690403928&w=2，`D-50-junio-1108-pull-default-recursive.txt`
- Junio C Hamano，2005-08-20 18:25:28，[PATCH] Infamous 'octopus merge'，https://marc.info/?l=git&m=112456233432261&w=2，`D-51-junio-0820-octopus.txt`
- Junio C Hamano，2005-09-09 07:44:40，[RFH] Merge driver，https://marc.info/?l=git&m=112625189717552&w=2，`D-52-junio-0909-merge-driver.txt`
- Junio C Hamano，2005-09-11 02:54:19，Unified merge driver pushed out to "master" branch，https://marc.info/?l=git&m=112643062132072&w=2，`D-53-junio-0911-unified-merge.txt`
- Alex Riesen，2006-06-26 23:38:38，CFT: merge-recursive in C，https://marc.info/?l=git&m=115136631915071&w=2，`D-54-alex-0626-merge-recursive-C.txt`
- Johannes Schindelin，2006-07-08 16:42:41，[WIP] Status update on merge-recursive in C，https://marc.info/?l=git&m=115237699628676&w=2，`D-57-johannes-0708-status.txt`
- Johannes Schindelin，2006-08-09 21:02:51，merge-recur status，https://marc.info/?l=git&m=115515739020533&w=2，`D-58-johannes-0809-merge-recur-status.txt`
- Junio C Hamano，2006-08-10 01:29:30，What's in git.git, and announcing GIT 1.4.2-rc4，https://marc.info/?l=git&m=115517361312444&w=2，`D-59-junio-0810-whats-in-git.txt`
- Junio C Hamano，2006-10-02 04:41:13，Re: [PATCH] Stop making git-merge-recur，https://marc.info/?l=git&m=115976411005946&w=2，`D-60-junio-1002-recur-plan.txt`
- Junio C Hamano，2006-10-18 23:53:22，[ANNOUNCE] GIT 1.4.3，https://marc.info/?l=git&m=116121562819473&w=2，`D-61-junio-1018-git-1.4.3.txt`
- Junio C Hamano，2021-11-15 17:25:49，[ANNOUNCE] Git v2.34.0，https://marc.info/?l=git&m=163699727001492&w=2，`D-62-junio-2021-git-2.34.0.txt`
- Git 项目，2026-11-22 抓取，Git 2.34 Release Notes，https://raw.githubusercontent.com/git/git/master/Documentation/RelNotes/2.34.0.adoc，`D-64-relnotes-2.34.0.txt`
- Linus Torvalds，2005-04-07，Git 第一个提交 e83c516331 的 README，https://github.com/git/git/commit/e83c516331，`O1-first-README.txt`
- Linus Torvalds、Junio C Hamano、Fredrik Kuivinen、Johannes Schindelin，2005-04 到 2006-07，合并相关提交的作者日期和说明：95fd5bf82a、d99082e0e3、43f91266a4、839a7a06f3、67cc5c4ef8、91063bbc6c、720d150c48、e4cf17ce0d、6d297f8137，https://github.com/git/git/commit/<各提交哈希>，`O1d2-events-1b.log`
- Nicolas Pitre，2005-05-19，提交 a310d43494 Deltification library work by Nicolas Pitre，https://github.com/git/git/commit/a310d43494，`O1d3-events-6.log`
- Junio C Hamano，2005-05-19、2005-05-21、2005-09-07，提交 5c97558c9a、427dcb4bca、215a7ad1ef，https://github.com/git/git/commit/<各提交哈希>，`O1d4-events-7to9.log`
- Linus Torvalds 等，2005-04-17 到 2005-05-04，内核第一次合并 a4e884a311、最早 8 个合并和 132 个合并的统计、git 自己最早的合并 b51ad43140，内核仓库本地查询，git 自己的提交见 https://github.com/git/git/commit/b51ad43140，`O1f-followup.log`

### §11 到 §13

- Linus Torvalds，2005-04-09，LKML「Re: more git updates..」，https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0440.html，`C-99-lkml-linus-0409-kernel-numbers.txt`
- Linus Torvalds，2005-04-12，LKML「Re: Re: more git updates..」，https://lkml.iu.edu/hypermail/linux/kernel/0504.1/1430.html，`C-105-lkml-linus-0412-commit-401-bytes.txt`
- Linus Torvalds，2005-04-16，Linux 内核仓库提交 1da177e4c3「Linux-2.6.12-rc2」，https://github.com/torvalds/linux/commit/1da177e4c3f41524e886b7f1b8a0c1fc7321cac2，`O1e-kernel.log`、`C-11-kernel-initial-commit-1da177e4-message.txt`
- Chris Mason，2005-04-21，git 邮件列表「[PATCH] multi item packed files」，https://marc.info/?l=git&m=111409654625966&w=2，`E-44-mason-multi-item-packed-root.txt`
- Linus Torvalds，2005-04-21，git 邮件列表「Re: [PATCH] multi item packed files」（15:41），https://marc.info/?l=git&m=111409804300337&w=2，`E-45-linus-careful-0421.txt`
- Linus Torvalds，2005-04-21，同一主题（22:47），https://marc.info/?l=git&m=111412354009673&w=2，`E-46-linus-disk-cheap-0421.txt`
- Linus Torvalds，2005-04-22，同一主题，https://marc.info/?l=git&m=111418684225347&w=2，`E-47-linus-no-deltas-0422.txt`
- Chris Mason，2005-04-25，git 邮件列表「Re: [PATCH] multi item packed files」，https://marc.info/?l=git&m=111446780307423&w=2，`E-03-multi-item-packed-files.txt`
- Nicolas Pitre，2005-05-12，git 邮件列表「[PATCH] improved delta support for git」，https://marc.info/?l=git&m=111587004902021&w=2，`E-13-pitre-improved-delta-support.txt`
- Linus Torvalds，2005-05-18，git 邮件列表「Re: [PATCH] improved delta support for git」，https://marc.info/?l=git&m=111643072228305&w=2，`E-48-linus-re-improved-delta-0518.txt`
- Nicolas Pitre，2005-05-19 和 2005-05-20，git 仓库提交 a310d43494、e002a16ba5，https://github.com/git/git/commit/a310d43494 、https://github.com/git/git/commit/e002a16ba5，`O1d3-events-6.log`
- David S. Miller，2005-06-25，git 邮件列表「kernel.org and GIT tree rebuilding」，https://marc.info/?l=git&m=111967328611632&w=2，`E-49-davem-kernelorg-rebuilding.txt`
- Jeff Garzik，2005-06-25，同一主题，https://marc.info/?l=git&m=111967453517496&w=2，`E-50-garzik-rsync-sweeps.txt`
- Linus Torvalds，2005-06-25，同一主题（5:23），https://marc.info/?l=git&m=111967720228172&w=2，`E-51-linus-pack-unpack-0625.txt`
- Linus Torvalds，2005-06-25，同一主题（6:16），https://marc.info/?l=git&m=111968031816936&w=2，`E-52-linus-rough-plan-0625.txt`
- Linus Torvalds，2005-06-26，同一主题（16:41），https://marc.info/?l=git&m=111980398608991&w=2，`E-53-linus-pack-announce-0626.txt`
- Linus Torvalds，2005-06-26，同一主题（21:40），https://marc.info/?l=git&m=111982207502412&w=2，`E-54-linus-pack-numbers-0626.txt`
- Linus Torvalds，2005-06-26，同一主题（22:34），https://marc.info/?l=git&m=111982515723532&w=2，`E-55-linus-name-hash-0626.txt`
- Linus Torvalds，2005-06-25，git 仓库提交 c323ac7d9c、bad50dc80f，https://github.com/git/git/commit/c323ac7d9c 、https://github.com/git/git/commit/bad50dc80f，`O1d3-events-6.log`
- Linus Torvalds，2005-06-28，git 邮件列表「CAREFUL! No more delta object support!」，https://marc.info/?l=git&m=111992118625101&w=2，`E-06-linus-careful-no-more-delta.txt`
- Linus Torvalds，2005-07-03，git 邮件列表「"Incremental packs"」，https://marc.info/?l=git&m=112043168020684&w=2，`E-11-incremental-packs.txt`
- Linus Torvalds，2005-04-07，git 第一个提交的 README，https://raw.githubusercontent.com/git/git/e83c5163316f89bfbde7d9ab23ca2e25604af290/README，`O1-first-README.txt`、`C-01-first-README.txt`
- Linus Torvalds，2005-04-20，git 仓库提交 d98b46f8d9「Do SHA1 hash _before_ compression.」，https://github.com/git/git/commit/d98b46f8d9，`O1d1-events-1.log`
- Linus Torvalds、Nathaniel Smith、Junio C Hamano，2006-02-10（IRC 记录），git 文档 `Documentation/technical/pack-heuristics.adoc`，https://raw.githubusercontent.com/git/git/master/Documentation/technical/pack-heuristics.adoc，`E-01-pack-heuristics.txt`
- Linus Torvalds，2006-09-14，git 邮件列表「Enable the packed refs file format」，https://marc.info/?l=git&m=115825412813418&w=2，`E-34-linus-enable-packed-refs.txt`
- Nicolas Pitre，2006-09-21，git 邮件列表「[PATCH 0/6] packed deltas with offset to base instead of sha1」，https://marc.info/?l=git&m=115881147401337&w=2，`E-33-pitre-ofs-delta-cover.txt`
- Nicolas Pitre，2007-04-09，git 邮件列表「support for large packs and 64-bit offsets」，https://marc.info/?l=git&m=117609492916292&w=2，`E-35-pitre-large-packs-idx-v2.txt`
- Junio C Hamano，2006-04-07，git 仓库提交 9760662f1a，https://github.com/git/git/commit/9760662f1a，`O1d3-events-6.log`
- Linus Torvalds，2005-07-11，git 邮件列表「Trial git RPM's..」，https://marc.info/?l=git&m=112104471808807&w=2，`E-32-trial-git-rpms-root.txt`
- Linus Torvalds，标签 v0.99，https://github.com/git/git（标签 v0.99），`O1d6-events-13to15.log`（标签 v0.99、v1.0.0、v1.5.0、v2.0.0）
- Linus Torvalds，2005-07-27，git 邮件列表「Meet the new maintainer..」，https://marc.info/?l=git&m=112243466603239&w=2，`E-22-linus-meet-new-maintainer.txt`
- Junio C Hamano，2005-07-27，git 邮件列表「A note from the new GIT maintainer」，https://marc.info/?l=git&m=112244429724787&w=2，`E-23-junio-note-new-maintainer.txt`
- Petr Baudis，2005-04-10，LKML「[ANNOUNCE] git-pasky-0.1」，https://lkml.iu.edu/hypermail/linux/kernel/0504.1/0565.html，`C-101-lkml-baudis-0410-git-pasky-0.1.txt`（只用来确认 Pasky 是 Petr Baudis 的昵称）
- Junio C Hamano，2005-12-21，git 邮件列表「[ANNOUNCE] GIT 1.0.0」，https://marc.info/?l=git&m=113515203321888&w=2，`E-28-announce-git-1.0.0.txt`
- Linus Torvalds（访谈），2025-04-07，GitHub Blog「Git turns 20: A Q&A with Linus Torvalds」，https://github.blog/open-source/git/git-turns-20-a-qa-with-linus-torvalds/，`E-26-github-git-turns-20.txt`
- Linus Torvalds（访谈），2015，Linux Foundation「10 Years of Git: An Interview with Git Creator Linus Torvalds」，https://www.linuxfoundation.org/blog/blog/10-years-of-git-an-interview-with-git-creator-linus-torvalds，`E-27-lf-10-years-of-git.txt`
- 本文作者，2026-11-22，在 git 仓库克隆上数出的 2005 年提交统计、事件和历史规模，`O1c-stats.log`、`O1d5-events-10to12.log`、`O1d6-events-13to15.log`、`O1f-followup.log`；整理说明 `FACTS-origin-history.md`
- Junio C Hamano，各版本公告：v1.4.4（2006-11-15）https://marc.info/?l=git&m=116357668602999&w=2 `E-A-v1.4.4.txt`；v1.5.0（2007-02-14）https://marc.info/?l=git&m=117142288529748&w=2 `E-A-v1.5.0.txt`；v1.5.2（2007-05-20）https://marc.info/?l=git&m=117965215504177&w=2 `E-A-v1.5.2.txt`；v1.6.0（2008-08-17）https://marc.info/?l=git&m=121900786124524&w=2 `E-A-v1.6.0.txt`；v2.0.0（2014-05-28）https://marc.info/?l=git&m=140131629715088&w=2 `E-A-v2.0.0.txt`；v2.13.0（2017-05-10）https://marc.info/?l=git&m=149437467323946&w=2 `E-A-v2.13.0.txt`；v2.18.0（2018-06-21）https://marc.info/?l=git&m=152964663729264&w=2 `E-A-v2.18.0.txt`；v2.20.0（2018-12-09）https://marc.info/?l=git&m=154434501131980&w=2 `E-A-v2.20.0.txt`；v2.23.0（2019-08-16）https://marc.info/?l=git&m=156598941006660&w=2 `E-A-v2.23.0.txt`；v2.25.0（2020-01-13）https://marc.info/?l=git&m=157894372720413&w=2 `E-A-v2.25.0.txt`；v2.28.0（2020-07-27）https://marc.info/?l=git&m=159586857316131&w=2 `E-A-v2.28.0.txt`；v2.29.0（2020-10-19）https://marc.info/?l=git&m=160313122013375&w=2 `E-A-v2.29.0.txt`；v2.34.0（2021-11-15）https://marc.info/?l=git&m=163699727001492&w=2 `E-A-v2.34.0.txt`；v2.37.0（2022-06-27）https://marc.info/?l=git&m=165635412706614&w=2 `E-A-v2.37.0.txt`；v2.45.0（2024-04-29）https://marc.info/?l=git&m=171441059402991&w=2 `E-A-v2.45.0.txt`
- git 项目，各版本发行说明 `Documentation/RelNotes/<版本>.adoc`，网址形如 https://raw.githubusercontent.com/git/git/master/Documentation/RelNotes/2.37.0.adoc，存档 `E-RN-1.5.0.txt`、`E-RN-1.5.2.txt`、`E-RN-1.6.0.txt`、`E-RN-2.0.0.txt`、`E-RN-2.18.0.txt`、`E-RN-2.20.0.txt`、`E-RN-2.23.0.txt`、`E-RN-2.25.0.txt`、`E-RN-2.28.0.txt`、`E-RN-2.29.0.txt`、`E-RN-2.30.0.txt`、`E-RN-2.32.0.txt`、`E-RN-2.34.0.txt`、`E-RN-2.37.0.txt`、`E-RN-2.45.0.txt`
- git 项目，「Git hash function transition」，https://raw.githubusercontent.com/git/git/master/Documentation/technical/hash-function-transition.adoc，`E-38-hash-function-transition.txt`；SHAttered 页面的存档副本 https://web.archive.org/web/20170224000000/https://shattered.io/，`E-39-shattered-io-archive.txt`
- Jonathan Nieder，2017-03-04，git 邮件列表「RFC: Another proposed hash function transition plan」，https://marc.info/?l=git&m=148859180304170&w=2，`E-43-rfc-hash-transition-plan.txt`
- Chris Wanstrath，2008-04-10，GitHub 博客「We Launched」，https://blog.github.com/2008-04-10-we-launched，`E-42-github-we-launched.txt`
- David Symonds，2008-10-29，git 仓库提交 2baf1850ce，https://github.com/git/git/commit/2baf1850ceb01dfbee862e30f2a69cf6064e13eb，`C-48-git-commit-diff-staged-2baf1850ce-20081029.txt`；Scott Chacon，2008-12-01，提交 11920d28da，https://github.com/git/git/commit/11920d28da1ac1b65eb4041c1b7355924e5d1366，`C-21-git-commit-stage-alias-20081201.txt`

### §0 到 §2、§14 到 §16

这几节用到的存档都已经在上面各组里出现过，另外用到 `O1g-followup-b.log`、`O1f-followup.log`、`O1d4-events-7to9.log`、`O1d5-events-10to12.log`（Git 仓库的提交记录）和 `O3-first-commit-run.log`（实跑日志）。

## 待核

### 前几篇待核的两条，这一篇有了结果

| 之前待核的说法 | 这一篇的结果 | 在哪一节 |
|---|---|---|
| 第二篇第 6 条：第一个提交的 README 说哈希是对压缩后的对象算的，今天是对压缩前的算，什么时候改的没有查 | 2005-04-20，提交 `d98b46f8d9`。Linus 当天在邮件里说抱怨这个设计的人是对的，并把内核和 Git 两个仓库都转换了一遍。第一版的算法这次实际跑出来了：对象文件的 SHA-1 等于它的文件名 | §7.4、§7.5、§14.1 |
| 第二篇第 24 条：没有找到 Linus 把「防止数据损坏」明说成设计目标的原文 | 找到两处。2005-04-07 的第一版 README 有一节讲对象的一致性可以单独检验；2025 年的访谈里他说 SHA-1 从来不是为了安全，是为了发现损坏 | §6.6、§14.6 |

### 这一篇里不是材料直接说的、是我推出来或归纳的

1. 「2005-04-20 之后对象名字的算法没有再改」（§0.3）。依据是今天的 Git 克隆 2005 年以来的历史时能逐个核对出这些名字。我没有逐个查这二十年里碰过算名字那段代码的提交。
2. 「今天看到的 4 月 20 日之前的提交名都是转换之后的」（§2.3、§10.3）。有一封邮件能印证一个提交，其余的没有查。
3. 2005-06-21 的 `git checkout` 脚本实际改的是 master 这个文件，还不能在分支之间切换（§16.3）。这是把脚本和 05-30 的提交说明对起来读的，没有把 2005 年 6 月的版本编译出来跑。
4. 第一版里「分支」指另一个共用对象库的工作目录（§16.2）。依据是 init-db.c 的一句注释和它下面的代码，没有实际跑过两个目录共用一个对象库。
5. 「先有 cache，对象库是给它做后备的」（§8.1、§16.4）。出处只有 Linus 2006 年的一封回顾，是事后一年的回忆；2005-04-07 的 README 把对象库写在前面，没有说谁先谁后。
6. 「三个区域不是先画好图再照着做的」（§16.4）。这是我对 §8 那些材料的归纳。
7. 今天的 `git cat-file` 能读第一版写的对象而 `git fsck` 报名字不对（§7.4）。原因是从两条输出推的，没有读源码。
8. 打包前后的 264M、141M、59 到 77M 之间，哪一段是块取整、哪一段是差异压缩省下的（§11.5）。这个拆分是把 Linus 的一句话和几组数字合起来算的。
9. `marc.info` 显示的时间是 UTC（§2.3、§9 开头）。依据是几封邮件里引用别人时带的时区和页面时间对得上，没有找到这个网站自己的说明。
10. 2005 年的各项做法分别对应哪条硬条件（§15 的表，以及各节里写明「我的读法」的地方）。九条硬条件是第二篇从实验里归纳的，当事人没有用过这套说法。
11. C9·随时会被打断 在这一篇里没有出处（§15）。先写临时文件再改名、引用最后才改，这两样是哪天进代码的没有查。
12. 引文核对脚本只能证明这句话在保存下来的页面里（§2.2）。存档网站上的文字和当年发出的邮件是否一字不差，没有办法核对。
13. 新闻报道里转述的当事人的话（§4 里标明转述的几处），没有找到当事人自己发的原文。
14. 第 §13 节的时间表里，有几行只查到「发布说明里最早提到它的版本」，没有查到它真正第一次出现的版本，表里已逐行写明。

## 修订记录

| 时间 | 修订摘要 | 触发原因 |
|---|---|---|
| 2026-11-22 | 初稿：三段来历；七处转折（BitKeeper、决定自己写、最初几天、不记改名、合并、打包文件、换维护者）和两节来历（哈希做名字、index）；把第一个提交编译出来实际运行；之后到今天的时间表；遗憾和代价；硬条件回扣；回到最初的问题。四张图、十三张终端图 | 按对齐结果写成：按时间线讲技术怎么接上来、关键转折处讲人；重点放在 BitKeeper 到 Git 最初几个月；七处转折都展开，另写两节来历；只用原始资料，并把 2005 年最初的 Git 编译出来实际跑 |
| 2026-11-22 14:52 | §7.3 第 2 步补一段：`update-cache` 做完、`write-tree` 之前，对象库里有什么、没有什么，对应三个时刻表的哪一列 | 交稿时我提的问题（第一版做完 update-cache、没做 write-tree 时对象库里有什么）；你选了往下走，答案直接写进草稿 |
| 2026-11-23 | §16 开头的结论里，把「切换分支的命令是 06-21 加的」改成和 §16.3 一致（06-21 加了命令，07-11 才能在分支之间切换） | 写第七篇时通读前六篇，发现这一句和 §16.3 不一致 |
