# Git 核心原理 · 第六篇：和 Subversion 放在一起比

> 这次我想探索git如何维护版本，分支，操作文件的，想了解git用什么技术，什么核心原理来解决这些问题的。比如，如何快速创建分支，如何快速切换分支，怎么支持切换分支的时候 文件也快速的切换。三大区域的功能是什么，如何支持git完成这些工作的。

第二篇为了找出九条硬条件，在同一棵代码树上跑过 RCS、CVS 和 Subversion，看的是这些更早的做法在哪里做不下去（第二篇 §5）。那一次 Subversion 只是三种老做法里的一种，量的是几条命令的结果。之后几篇只看 Git。只看一个系统，分不清哪些做法是这类工具都得这样做的，哪些是 Git 因为自己的处境才这样做的。这一篇拿你用过的 Subversion 专门对照一遍，这次进到它的磁盘和网络上看。

做法是你定的：不只读资料，在实验虚拟机里把 Subversion 装上，用第五篇那个小项目、逐字节相同的文件内容，在两边各做一遍同样的事：提交一个新文件、建分支、切分支、带着本地改动切分支、合并。每条命令读了什么、写了什么、存了什么，两边逐项对照。Subversion 为什么这样设计，用它自己的官方文档和开发者的原话作出处。这一篇不读 Subversion 的源码。

对比点落在你最初问的那几样：版本怎么存、版本叫什么名字、分支怎么建怎么切、有没有暂存区这一层、合并怎么记。

这一篇不评哪个好。两个系统面对的条件不一样，每一处差别我都尽量写清两件事：它从哪个条件来，各自为它付出了什么。

## 硬条件速查（C1~C9）

九条硬条件是第二篇 §7 定下的，编号不变。它们是按 Git 的处境列的。这里每条三行：内容、为什么不能再拆、这一篇里 Subversion 和 Git 在这一条上各是什么情况。

#### C1·相邻版本大多相同

一次提交只改整棵树里很少的几个文件。
不能再拆：一次改动解决一件事，这是人写代码的方式。
这一篇里：两边都利用了这一条。Subversion 的一个版本文件只装这次改动的那几个文件的差异和沿途的目录节点（§4.5）；建分支时不复制任何文件内容（§6.2）。Git 这边见第五篇。

#### C2·版本要记来源

每个版本必须记着它是从哪个或哪几个版本改来的。
不能再拆：没有这条信息，就没有「前一个版本」和「共同祖先」。
这一篇里：Subversion 记的是每个路径从哪里复制来（copyfrom），合并过哪些版本另记在一个属性里（§8.2、§8.3）。Git 记在提交对象的 parent 行里。

#### C3·一次改动跨多个文件

一次改动常常同时落在几个文件上，必须作为一个整体进入历史。
不能再拆：只进一半的状态不能用。
这一篇里：两边都做到了。Subversion 当初的设计目标里就有「提交是原子的，一次提交一个整棵树的版本号」（§3.1），这是它相对 CVS 改掉的地方。

#### C4·没有人人可写的服务器

不存在一台所有参与者都能写、都得经过的机器。
不能再拆：谁有写权限是组织问题，上千人不可能都排队等一台机器或一个人。
这一篇里：这是两边最根本的不同。Subversion 的前提正相反：有一台大家都连得上的服务器，历史只放在那里。所以它不受这一条约束，后面好几处差别都从这里来（§5、§6、§7、§9）。

#### C5·历史必然分叉

两个人各自在同一个版本上提交，历史就分成两条，之后还要合并。
不能再拆：只要允许离线提交，分叉就一定发生。
这一篇里：Subversion 不允许离线提交，两个人同时提交由服务器排出先后（§5.2）。分叉只在你主动建分支时出现，分支是服务器上的一个目录（§6）。

#### C6·版本名没人发号

没有中心就没有全局计数器，名字只能由各人手里的内容算出来。
不能再拆：两个互不联系的人协商不出不撞的编号。
这一篇里：Subversion 有中心，所以有全局计数器，版本号是服务器发的递增整数（§5）。Git 没有中心，名字按内容算。

#### C7·拿到的数据不可信

磁盘、网络、别人的机器都可能把数据弄坏或改掉，拿到手要能自己验。
不能再拆：这些环节都不在自己控制之内。
这一篇里：这一条没有做专门的对照实验。看到的只有：Subversion 的原文副本按内容的 SHA-1 命名（§4.1）。

#### C8·文件上万操作频繁

仓库有上万个文件，每天几十次提交，每次操作只能花零点几秒。
不能再拆：文件数和提交数是项目本身的规模。
这一篇里：两边建分支都和文件数无关（§6.3）。切分支时两边都有一步随文件数增长：Subversion 改写本地数据库里每个文件的那一行，Git 重写整个 index（§7.2）。

#### C9·随时会被打断

任何一步都可能被打断，打断之后仓库还得能用。
不能再拆：打断的时刻不由程序决定。
这一篇里：两边都是「先在别处写好，最后用一次改名换上」。Subversion 的服务器在提交过程里调了 7 次刷盘，Git 的跟踪里没有刷盘（§4.3）。提交到一半被杀掉之后两边各留下什么，见 §9.3。

## §0 从第五篇走到这一篇：三件事记住

结论：Subversion 和 Git 的差别，大部分能归到三件事上：版本的名字由谁定，本地存了什么，分支是什么。前两件直接从同一个前提来：Subversion 假定有一台大家都连得上的服务器，Git 假定没有。第三件除了这个前提，还要加上 Subversion 自己的两条设计：版本库是一棵带路径的目录树，建分支要花固定的时间和空间。

第五篇把 Git 的几条命令落到了代码上。看完会有一个疑问：这些做法里哪些是没得选的。对照 Subversion 之后能看到，Git 的很多做法是 C4·没有人人可写的服务器 这一条逼出来的；Subversion 不受这一条约束，同样的问题它选了别的做法。

第一件事，版本的名字由谁定。

因为 Subversion 有一台所有人都经过的服务器，它不受 C4·没有人人可写的服务器 约束，也就不受 C6·版本名没人发号 约束。要解决的问题是给每次提交一个大家都认的名字。所以它让服务器发号：一个从 0 开始、每次提交加一的整数，叫版本号，属于整棵树。Git 因为没有这台服务器，名字只能由各人按内容算出来（第三篇 §2）。

第二件事，本地存了什么。

因为 Subversion 的历史只放在服务器上，本地每次操作都问服务器就太慢（这是 C8·文件上万操作频繁 在它身上的体现）。要解决的问题是让「我改了什么」这类最常用的操作不走网络。所以它在本地给每个文件留一份上次从服务器取下时的全文，叫原文副本（pristine），再用一个数据库记下每个文件对应服务器上的哪个路径、哪个版本。除此之外的历史本地没有。Git 因为 C4·没有人人可写的服务器，本地必须有全部历史，所以有对象库；又因为 C8·文件上万操作频繁，有 index（第三篇 §3）。

第三件事，分支是什么。

因为 Subversion 的版本库是一棵带路径的目录树，版本号是整棵树的，再加上它的设计目标里要求建分支花固定的时间和空间。要解决的问题是不另造一套「分支」的概念就能有分支。所以它的分支就是树里的一个目录，用一次不复制内容的目录复制得到；这次复制本身是一次提交，发生在服务器上。Git 因为 C5·历史必然分叉 和 C4·没有人人可写的服务器，分支是本地的一个 41 字节的文件，里面写着一个提交的名字（第五篇 §5.2）。

| 哪件事 | 是什么 | 为什么存在 |
|---|---|---|
| 版本的名字 | Subversion：服务器发的递增整数，整棵树一个号。Git：按内容算出的哈希 | Subversion 有一台大家都经过的服务器，可以发号。Git 没有，只能各算各的 |
| 本地存了什么 | Subversion：每个文件一份上次取下的全文，加一个数据库；历史在服务器。Git：全部历史，加 index 和引用 | Subversion 只需要让 status、diff 不走网络。Git 的每条命令都不能指望有服务器 |
| 分支是什么 | Subversion：服务器上那棵树里的一个目录，建分支是一次提交。Git：本地的一个小文件，指着一个提交 | Subversion 的历史是「一棵树的一串版本」，分支只能是树里的一处。Git 的历史是提交连成的图，分支是图上的一个指针 |

这三件事的关系：第一件定了「历史能不能在没有服务器的地方往前走」，不能。于是第二件里本地不需要存历史，第三件里分支也不需要在本地存在。后面 §4 到 §9 的每一处对照，都能挂到这三件事中的一件下面。

## §1 一张概览图

结论：Subversion 的东西分在两处，中间隔着网络：你这边是工作文件、一个数据库、一份原文副本；服务器那边是全部历史。Git 的四样都在你这边，另一个仓库只在 push 和 fetch 时才用到。

![Subversion 和 Git 各有哪几处存东西，哪些要经过网络](pics/06-overview.svg)

从图上能读出：

1. Subversion 的客户端有三样：工作文件、工作副本数据库 `.svn/wc.db`、原文副本 `.svn/pristine/`。历史不在这里。
2. Subversion 的服务器有三样：每个版本一个的版本文件 `db/revs/0/N`、每个版本的说明和作者 `db/revprops/0/N`、记着最新版本号的 `db/current`。主干和分支都是服务器这棵树里的路径。
3. Git 的工作目录、index、对象库、引用都在本机。对象库里是全部历史。
4. 同样的状态（提交 B），Subversion 叫 r3，Git 叫 `b945320`。
5. Subversion 的提交、建分支、切分支、看历史都要过那条网络线。Git 只有 push 和 fetch 要连另一个仓库。

## §2 实验和资料是怎么做的

结论：两边用同一个小项目、逐字节相同的文件内容，做同样顺序的改动。Subversion 的客户端和服务器是两个进程，经本机的网络端口通信，两边的系统调用分开记录。我事先写了九条预测，八条对或大体对，一条有一半不对。设计上的说法出自两份资料报告，引文都逐字核对过存档的页面。

### §2.1 环境

| 项 | 值 | 出处 |
|---|---|---|
| Subversion | 1.14.5，客户端 svn、服务器 svnserve、管理工具 svnadmin 同一版本 | `C0-setup.log` 第 2–7 行 |
| 版本库的存储方式 | FSFS，`db/format` 是 8，每 1000 个版本一个分片目录 | `C0-setup.log` 第 11–32 行，`C0-layout.log` 第 52–56 行 |
| 工作副本 | `.svn/format` 是 12，`wc.db` 是 SQLite 3 | `C0-layout.log` 第 187–190 行、第 242–245 行 |
| Git | 2.53.0，和第五篇同一份调试版 | 第五篇 §2.1 |
| 怎么连服务器 | `svn://127.0.0.1:<端口>/`，客户端和服务器是两个进程 | `FACTS-cmp-setup.md` 第 2 节 |

FSFS 是 Subversion 存版本库的一种方式：每个版本存成服务器磁盘上的一个普通文件（§4.5 引它自己的设计文档）。这次新建的版本库用的就是它。

Subversion 一侧的提交时间由服务器在提交那一刻定，没有办法像 Git 那样固定，我也没有去伪造。所以同一个实验跑两遍，日志里日期那几行不同，其余相同；每组实验两遍的差别都记在各自的事实文件里。

### §2.2 两边的历史怎么对应

文件内容和改动的顺序完全照第五篇的小项目。第五篇用了两段历史，这里也是两段。

第一段（第五篇的例一和例二）：

| 做了什么 | Subversion | Git |
|---|---|---|
| 建目录 `trunk`、`branches`、`tags` | r1 | 没有这一步 |
| 四个文件的第一个版本 A | r2 | `1fc4a4e` |
| 新增 `docs/guide.md`，B | r3 | `b945320` |
| 建分支 feature | r4 | 写一个分支文件，不产生提交 |
| 在 feature 上改三处，C | r5 | `916bdbc` |

第二段（第五篇的例三，从 B 分叉）：

| 做了什么 | Subversion | Git |
|---|---|---|
| 建分支 topic | r4 | 写一个分支文件 |
| topic 上改 `src/main.c` 开头，T1 | r5 | `06dd411` |
| topic 上新增 `src/extra.c`，T2 | r6 | `8b65486` |
| 主干上改 `README.md`，M1 | r7 | `cc94b12` |
| 主干上改 `src/main.c` 末尾，M2 | r8 | `4f4995a` |

来源：`FACTS-cmp-setup.md` 第 3 节，`C0-setup.log` 第 35–118 行；Git 的名字见第五篇 §5.1、§6.1。

这张表已经能看出两处不同。Subversion 里建分支占了一个版本号（r4），Git 里建分支不产生新提交。Subversion 的两条线共用一串号码，主干自己的历史是 r1、r2、r3、r7、r8，中间缺了三个号。这两处在 §5 和 §6 展开。

两边的内容确实相同，是核对过的：把 Subversion 四个位置的文件导出来，逐个用 Git 的办法算文件对象的名字，和 Git 那边同一路径的文件对象名比，四组全部相同（`C0-setup.log` 第 210–243 行）。

### §2.3 做了哪些实验

| 编号 | 看什么 | 日志 | 在哪一节 |
|---|---|---|---|
| A1 | 一个新文件从写出来到进版本库，三个时刻各存在哪里；提交时客户端和服务器各做了什么 | `CS-A1-*.log` | §4.2、§4.3 |
| A2 | 改已有的文件，挑其中一个提交 | `CS-A2-*.log` | §4.4 |
| A3 | 一个版本文件里有什么；一个 200 KB 的文件改一行、再改回去，各占多少 | `CS-A3-*.log` | §4.5 |
| A4 | 版本号怎么发，谁定的 | `CS-A4-*.log` | §5 |
| A5 | 服务器停掉之后哪些命令还能用 | `CS-A5-*.log` | §9.1 |
| A6 | 两边各占多大 | `CS-A6-*.log` | §9.2 |
| A7 | 提交到一半被杀掉 | `CS-A7-*.log` | §9.3 |
| B1 | 建分支；项目有 100、1000、5000 个文件时各怎样 | `CB-B1-*.log` | §6 |
| B2 | 切分支；同样三种规模 | `CB-B2-*.log` | §7.1、§7.2 |
| B3 | 带着本地改动切分支，七种情形 | `CB-B3-*.log` | §7.3 |
| B4 | 合并，再合并，有冲突的合并 | `CB-B4-*.log` | §8 |
| B5 | 把版本库的根取下来看；往标签里提交 | `CB-B5-*.log` | §6.4 |

其中 A4 和 A5 看的几件事（全库一个版本号、过期的提交被拒、服务器停掉之后哪些命令能用），第二篇 §5.1、§5.3 在小仓库上已经看过结果。这一篇重做一遍，多看了服务器和客户端各自写了什么。

每个实验都是一个脚本加一份原始日志，脚本在 `src/`，日志在 `src/logs/`。看系统调用用的是 strace，客户端和服务器各记一份，再缩减成文件一级的事件（打开、读写的字节数、改名、删除、刷盘、套接字上收发的字节数）。Git 一侧能用第五篇已有的日志就直接引用，没有的才重跑。

### §2.4 预测对照

看到结果之前，我按自己对 Subversion 的印象写了九条预测（P65 到 P73）。

| 编号 | 预测的是什么 | 结果 | 出入在哪 | 在哪一节 |
|---|---|---|---|---|
| P65 | 版本库的磁盘结构；提交是先写事务区、再成为版本文件、最后更新 `db/current` | 对 | 细节没料到：版本文件先在别处写好再改名过去；作者和说明那个文件是原地写的；另有一个事务计数；服务器刷盘 7 次 | §4.3 |
| P66 | 工作副本里是一个 SQLite 数据库和按 SHA-1 命名的全文副本 | 对 | 路径多一层两位的子目录 | §4.1 |
| P67 | 没有暂存区；`svn add` 只登记新文件，不存内容 | 对 | 无 | §4.2、§4.4 |
| P68 | 建分支是服务器上的一次提交，新版本文件的大小和文件数无关 | 对 | 无。5000 个文件和 100 个文件只差 11 字节 | §6 |
| P69 | 切分支要问服务器；带着本地改动切不拒绝，合并进去或者报冲突 | 对 | 没料到：本地数据库里每个文件的那一行都被改写；有冲突时切换照样完成 | §7 |
| P70 | 合并只改工作副本，合并过什么记在属性里，提交后是普通的一个版本 | 大体对 | 没料到：没有新内容时再合并一次，属性仍然会变 | §8 |
| P71 | 版本号全库一个计数，主干的号码不连续 | 对 | 关于仓库标识的那半句要拆开说 | §5 |
| P72 | 服务器停掉后 status、diff、revert 能用，其余要服务器的都报错 | 对 | 无。17 条命令全部和预测一致 | §9.1 |
| P73 | `.svn` 的大小约等于工作文件加数据库的固定开销，不随版本数增长 | 一半不对 | 在同一个工作副本里连续提交，旧版本的原文副本会留下，要专门清理才删 | §9.2 |

### §2.5 资料是怎么查的

Subversion 设计上的说法，我没有凭印象写。两路资料分头查：一路查它的设计（版本号、工作副本、分支、切换、合并、存储），一路查它的来历、当初的目标、双方的人各自怎么说、现在谁在用、谁迁走了。

出处的先后是：Subversion 官方的书《Version Control with Subversion》、官方网站的发布说明、源码树里的设计文档、开发者本人的文章和邮件、迁移项目自己的公告。每一页都存了档，放在 `src/pages/`，一共 91 页。文中每条引文后面写着存档的文件名和行号。全文 82 条引文（初稿时 81 条，后来补的小节加了 1 条）用脚本 `src/06-check-quotes.py` 逐字核对过，结果在 `src/logs/Q6-check-quotes.log`。

资料里没有查到的事，文末「没有直接看到的」里列了，正文里遇到时也写明。

### §2.6 这些数能说明什么，不能说明什么

1. 客户端和服务器在同一台机器上，走的是本机的回环网络。真实的服务器在别的机器上，每次往返还要加上网络的时间。所以这一篇里 Subversion 的耗时是下限。
2. 例子很小。和规模有关的结论只来自 100、1000、5000 个文件这三档。
3. 只测了 Subversion 1.14.5 加 FSFS、Git 2.53.0 这一组版本。
4. 耗时是一台虚拟机上跑几遍的结果，只能比量级和趋势。
5. 没有读 Subversion 的源码。版本文件、数据库里各个字段的含义，只写资料里有出处的；没有出处的写明没有查到。

## §3 Subversion 是为什么做的，擅长什么，谁在用

结论：这一节在做任何实验之前，先把 Subversion 自己说的出发点摆出来：它是一家公司在 2000 年找人写的 CVS 替代品，设计时就有一台所有人都连得上的服务器。后面实验里看到的差别，要放在这个出发点上读，它们是另一套前提的结果，不是做错了。这一节只用 Subversion 官方书、源码树里的设计说明、开发者邮件和使用者项目自己的页面，不用我的印象。

两点先说明。第一，实验用的 svn 是 1.14.5（`C0-setup.log` 第 2–7 行），而这一节引的文档有几个版本：官方书的 nightly 页面对应 1.8，另一批页面是 1.7 版的书，设计说明是 2002 年的。每条引文的来源里都写了是哪一个。第二，引文里 Subversion 一方说的话，是它对自己的描述，不是我的评价。

### §3.1 初衷

结论：Subversion 由 CollabNet 公司在 2000 年初找人开发，目的是替换 CVS，设计团队自己说是「修好 CVS」，不是在版本控制的做法上开新路。设计说明列的目标里有三条和后面实验直接相关：整棵树一个版本号的原子提交、对目录和重命名做版本、建分支和打标签花固定的时间和空间。到 2010 年，开发者自己把定位改成「开源的集中式版本控制系统」，并写明它没有作为分布式工具的前途。

谁在什么时候为了什么开始做，官方书的原话是：

> In early 2000, CollabNet, Inc. (now known as Digital.ai, https://digital.ai) began seeking developers to write a replacement for CVS.

意思是：2000 年初，CollabNet 公司（现在叫 Digital.ai）开始找开发者，写一个替代 CVS 的系统。
来源：Subversion 官方书 Version Control with Subversion（nightly，对应 1.8），https://svnbook.red-bean.com/nightly/en/svn.intro.whatis.html；存档 `U-01-svnbook-whatis.txt` 第 170–172 行。

同一页还写了几件事，我不逐句引：CollabNet 在 2000 年 2 月联系了《Open Source Development with CVS》的作者 Karl Fogel（第 185–188 行）；它雇了 Karl Fogel 和 Ben Collins-Sussman，详细设计在 2000 年 5 月开始（第 200–201 行）；Subversion 这个名字和数据存储的基本设计来自 Jim Blandy（第 194–196 行）；写了 14 个月代码之后，2001 年 8 月 31 日 Subversion 开始管理自己的源码，页面称之为 self-hosting（第 219–220 行）。

目标是什么，同一页接着说：

> They didn't want to break new ground in version control methodology, they just wanted to fix CVS. They decided that Subversion would match CVS's features and preserve the same development model, but not duplicate CVS's most obvious flaws.

意思是：设计团队不想在版本控制方法上开新路，只想修好 CVS。他们决定 Subversion 的功能和 CVS 一样，保留同样的开发模型，但不重复 CVS 最明显的毛病。
来源：Subversion 官方书 Version Control with Subversion（nightly，对应 1.8），https://svnbook.red-bean.com/nightly/en/svn.intro.whatis.html；存档 `U-01-svnbook-whatis.txt` 第 210–214 行。

「保留同样的开发模型」这句话要记住：CVS 的模型是一台服务器、大家连上去提交。源码树里的设计说明把目标写得更具体，说项目要接管「CVS 现在和将来的用户群」（`U-08-notes-subversion-design.txt` 第 112–113 行），并且「总的来说 Subversion 的用法和 CVS 一样，除非有必须不同的理由」（第 119–120 行）。这份设计说明页首自己写着内容已过时，最后一次大更新在 2002 年 10 月（第 8–9 行），所以下面只把它当作 2002 年时的目标清单来读。清单里的几条是：

> It versions directories, file-metadata, renames, copies and removals/resurrections.
> [...] Tagging and branching are constant-time and constant-space.
> [...] Commits are atomic. Each commit results in a single revision number, which refers to the state of the entire tree. Files no longer have their own revision numbers.

意思是：它给目录、文件元数据、重命名、复制、删除和恢复都做版本。……打标签和建分支都是常数时间、常数空间。……提交是原子的。每次提交产生一个版本号，指向整棵树的状态，文件不再有各自的版本号。
来源：Subversion 源码树 notes/subversion-design.html（页首注明最后一次大更新是 2002 年 10 月），https://svn.apache.org/repos/asf/subversion/trunk/notes/subversion-design.html；存档 `U-08-notes-subversion-design.txt` 第 124–145 行。

这三条在后面的实验里各有对应。「整棵树一个版本号」对应第二篇的 C3·一次改动跨多个文件：一次改动涉及好几个文件时，历史里要有一个单位把它们放在一起。Subversion 这里的单位是仓库的一个版本，号码由服务器接着上一个往后排；所以它不受 C6·版本名没人发号 约束，因为发号的人就是那台服务器。「建分支花固定的时间和空间」对应 C1·相邻版本大多相同：分支和主干在建出来的时刻内容完全相同，不必复制；官方书说 Subversion 复制目录时不复制任何数据，只新建一个指向已有树的目录项（`S-05-svnbook-using-branches.txt` 第 27 行）。这三处对应是我的解读，不是文档里的话。

「对目录和重命名做版本」要单独说一句。设计说明的目标写的是对重命名做版本，而这份说明还写了另一句：完整的重命名支持，指既能按文件名追溯历史，也能按文件实体追溯（第 167–168 行）。到官方书的 nightly 版，书里写的是 Subversion 没有真正的重命名，这一点放在 §3.3。

时间线上还有几个节点，各自一句，来源写在括号里：2009 年 CollabNet 和 Subversion 开发者一起着手把项目并入 Apache 软件基金会（`U-01-svnbook-whatis.txt` 第 228–231 行）；2010 年初项目被正式收为 Apache 的顶级项目，改名 Apache Subversion，网站搬到 subversion.apache.org（第 235–239 行）。关于 1.0 版，源码树的 CHANGES 文件写的是「Version 1.0.0 (branching 23 February 2004, from /branches/1.0.x)」（`U-06-svn-CHANGES.txt` 第 5954–5955 行）；这是切分支的日期，不是发布日期，官方书只说第一版的书在 2004 年「Subversion 到 1.0 之后不久」出版（`U-01-svnbook-whatis.txt` 第 320–322 行）。1.0 的正式发布日我没有查到一手来源，所以这里不写。

2010 年 4 月，五位开发者联名在开发邮件列表上发了一份愿景和路线图提案，其中有两段：

> Subversion has no future as a DVCS tool. Let's just get that out there. At least two very successful such tools exist already, and to squeeze another horse into that race would be a poor investment of energy and talent.
> [...] They need centralization. They need control. They need meaningful path-based authorization. They need simplicity.

意思是：Subversion 作为 DVCS（分布式版本控制）工具没有未来。至少已有两个很成功的这类工具，再挤一匹马进去赛跑，是对精力和人才的糟糕投资。……他们需要集中，需要控制，需要有意义的路径级授权，需要简单。（后一句说的是一大类仍然反对 DVCS 基本前提的用户。）
来源：C. Michael Pilato 等五人联名，“Subversion Vision and Roadmap Proposal”，Subversion dev 邮件列表，2010-04-02，https://svn.haxx.se/dev/archive-2010-04/0047.shtml；存档 `U-18-haxx-dev-2010-04-0047.txt` 第 84–96 行。

同一份提案还建议用「Enterprise-class centralized version control for the masses」代替已经过时的「A compelling replacement for CVS」作为简短的标语（第 148–152 行）。官网首页现在的写法是：

> Subversion exists to be universally recognized and adopted as an open-source, centralized version control system characterized by its reliability as a safe haven for valuable data;

意思是：Subversion 的存在目的，是被普遍认可和采用，成为开源的、集中式的版本控制系统，特点是作为珍贵数据的安全之所的可靠性。
来源：Apache Subversion 官网首页，https://subversion.apache.org/；存档 `S-50-home.txt` 第 38 行。

所以按它自己的说法，Subversion 的起点是替换 CVS，保留集中式模型；十年后它把集中式写进了自己的定位。这个定位对应第二篇的 C4·没有人人可写的服务器 的反面：Git 的设计按「没有这样一台机器」来做，Subversion 的设计按「有这样一台机器」来做。各自付出的代价放在 §3.2 和 §3.3。

### §3.2 擅长

结论：Subversion 自己的文档列出的强项都和「有一台中心服务器」有关：按路径控制谁能读写、整棵树的线性版本号、对不能合并的文件加锁、只检出树的一部分、容易理解。书里同时写了其中一些的代价。这一节只写第一手文档里有的说法，不写别处流传的评价。

按路径控制读写。官方书第 6 章说，Apache 和 svnserve 两种服务器都能对用户按路径授予或拒绝权限：

> It's also possible, however, to define finer-grained access rules. One set of users may have permission to write to a certain directory in the repository, but not others; another directory might not even be readable by all but a few special people.

意思是：也可以定义更细的访问规则：一组用户可以写仓库里的某个目录而不能写其他目录；另一个目录可能除了少数特定的人谁也不能读。
来源：Version Control with Subversion 1.7，第 6 章 Path-Based Authorization，https://svnbook.red-bean.com/en/1.7/svn.serverconfig.pathbasedauthz.html；存档 `S-20-svnbook-pathauthz.txt` 第 8 行。

同一页接着写了代价：

> In the visible category, the server needs to do a lot more work to ensure that the user has the right to read or write each specific path; in certain situations, there's very noticeable performance loss.

意思是：看得见的代价是服务器要做多得多的工作来确认用户对每个具体路径有读写权，有些情况下性能损失很明显。
来源：Version Control with Subversion 1.7，第 6 章 Path-Based Authorization，https://svnbook.red-bean.com/en/1.7/svn.serverconfig.pathbasedauthz.html；存档 `S-20-svnbook-pathauthz.txt` 第 12 行。

官方书的另一页说，可以细到单个文件（`U-37-svnbook-pathauthz.txt` 第 31–32 行）；还说路径级授权在 1.3 版（2005 年 12 月）进入 svnserve，此前只有 Apache 服务器有（`U-01-svnbook-whatis.txt` 第 358–361 行）。这一点依赖服务器：只有所有读写都经过同一台机器，这台机器才能逐路径检查。前几篇里 Git 的做法是每份仓库副本带完整历史，没有这样一台所有读写都必经的机器；所以我的解读是，逐路径授权是有中心服务器才做得到的事，代价就是上面引的服务器工作量。

只检出树的一部分。官方书说，在这种安排下用户的工作副本通常对应仓库的一个子树（`S-03-svnbook-in-action.txt` 第 64 行）。1.5 版又加了稀疏检出（sparse directories，也叫 shallow checkouts），1.5 发行说明的新功能清单里列着「Sparse checkouts (via new --depth option)」（`U-40-relnotes-1.5.txt` 第 75 行）；官方书说它让你可以比完全递归更浅地检出工作副本，或工作副本的一部分（`U-36-svnbook-sparsedirs.txt` 第 30–32 行）。我的解读是，这和树形版本号有关：版本属于整棵树，工作副本里的某个子目录可以停在不同的版本，书里说工作副本可以含有来自多个版本的文件（`S-03-svnbook-in-action.txt` 第 98 行）。

整棵树的线性版本号。§3.1 引过设计目标：每次提交一个版本号，指向整棵树。官方书把后果写得更直白：

> Unlike most version control systems, Subversion's revision numbers apply to the entire repository tree, not individual files.

意思是：与多数版本控制系统不同，Subversion 的版本号对应整棵树，而不是单个文件。
来源：Version Control with Subversion 1.7，第 1 章 Version Control the Subversion Way，https://svnbook.red-bean.com/en/1.7/svn.basic.in-action.html；存档 `S-03-svnbook-in-action.txt` 第 17 行。

同一行还说，说「foo.c 的第 5 版」，指的是 foo.c 在版本 5 里的样子，同一个文件在两个版本里不一定有区别。设计说明说每个版本是一个自然数，比上一个大一（`U-08-notes-subversion-design.txt` 第 464–466 行）。这对应 C6·版本名没人发号 的另一面（我的解读）：有一台发号的服务器，版本名就是一个数，短、有顺序、所有人看到的一样。

对不能合并的文件加锁。官方书在第 1 章讲了为什么要锁：

> But for files with binary formats, such as artwork or sound, it's often impossible to merge conflicting changes. In these situations, it really is necessary for users to take strict turns when changing the file.

意思是：但对图片、声音这类二进制格式的文件，往往不可能合并有冲突的改动，这时用户确实需要严格轮流修改文件。
来源：Version Control with Subversion 1.7，第 1 章 Version Control Basics，https://svnbook.red-bean.com/en/1.7/svn.basic.version-control-basics.html；存档 `S-02-svnbook-vc-basics.txt` 第 41 行。

官方书还写了配套的属性 svn:needs-lock：文件上有这个属性，Subversion 就尽量用文件系统权限让它在工作副本里只读，提醒先加锁再编辑（`S-15-svnbook-locking.txt` 第 172 行）；说锁的目的是减少浪费的时间和精力（`U-35-svnbook-locking.txt` 第 102–103 行）；版本说明里写 1.2 版（2005 年 5 月）加入了服务器端文件锁，针对美术资源等无法合并的二进制文件（`U-01-svnbook-whatis.txt` 第 347–349 行）。Karl Fogel 在 2007 年的邮件里把文件锁称为「最典型的集中式功能」，并且认为 1.0 之后加的功能里它大概是最受欢迎的（`U-17-haxx-dev-2007-06-0780.txt` 第 238–242 行）。我的解读是：锁要有一个所有人都能查询的地方记着谁拿着，所以它同样依赖中心服务器；这一句文档里没有直接写。

容易理解，集中是个特性。这两句都出自 Karl Fogel 2007 年 6 月在开发邮件列表上的话：

> One of Subversion's biggest advantages, and one of the reasons it's taking over the world, is that it's really easy to understand.

意思是：Subversion 最大的优势之一，也是它占领世界的原因之一，是真的容易理解。
来源：Karl Fogel，Subversion dev 邮件列表 “Subversion, decentralized version control, and the future.”，2007-06-29，https://svn.haxx.se/dev/archive-2007-06/0780.shtml；存档 `U-17-haxx-dev-2007-06-0780.txt` 第 130–134 行。

> For many organizations, including open source projects, centralization is a feature: you want changes (and branches) to end up in the master repository sooner rather than later, so they'll be visible to everyone

意思是：对很多组织（包括开源项目）来说，集中是个特性：你希望改动（和分支）尽早进到主仓库，让所有人看得见。原文后面还列了被备份、经过中央钩子系统等理由，这里没有引。
来源：Karl Fogel，Subversion dev 邮件列表 “Subversion, decentralized version control, and the future.”，2007-06-29，https://svn.haxx.se/dev/archive-2007-06/0780.shtml；存档 `U-17-haxx-dev-2007-06-0780.txt` 第 164–170 行。

最后是 svn:externals：官方书把它定义为把本地目录映射到另一个有版本目录的 URL，最好还带具体版本号（`S-17-svnbook-externals.txt` 第 9 行），设在某个目录上之后，每个检出含该目录的工作副本的人自动得到这个定义（第 10 行）。本文的实验没有测它，所以只列出来。

### §3.3 不擅长

结论：Subversion 自己的文档承认的短处有六类：离不开服务器、1.5 之前没有合并记录而 1.5 的合并记录自己写明只是基础性的、没有真正的重命名、日常操作比 Git 慢且开发者认为追不上、工作副本体积大、客户端和服务器的功能不对称。下面每一条都是它自己的话。这些短处和 §3.2 的强项来自同一个前提，不是独立的毛病。

离不开服务器。官方书对仓库的定义是：

> At the core of the version control system is a repository, which is the central store of that system's data. [...] Any number of clients connect to the repository, and then read or write to these files.

意思是：版本控制系统的核心是仓库，它是系统数据的中央存储。……任意数量的客户端连上仓库，然后读写这些文件。
来源：Version Control with Subversion 1.7，第 1 章 Version Control Basics，https://svnbook.red-bean.com/en/1.7/svn.basic.version-control-basics.html；存档 `S-02-svnbook-vc-basics.txt` 第 11 行。

在这种定义下，不联网能做什么，书里划了界线：svn status、svn diff、svn revert 不需要任何网络访问（`S-57-svnbook-tour-cycle.txt` 第 49 行），做法是工作副本里存着每个文件未修改版本的缓存，书里叫 pristine（`S-57-svnbook-tour-cycle.txt` 第 50 行）；svn status 默认只列本地修改，加 -u 才去问服务器哪些文件已过期（`S-37-svnbook-ref-status.txt` 第 12 行）。而 svn commit 的描述是「把你的全部改动发送到仓库」（`S-57-svnbook-tour-cycle.txt` 第 365 行）。我没有看到文档里有「离线时不能提交」这一句，这是我从 commit 的定义读出来的。能直接引的是开发者的话：Karl Fogel 2007 年转述 Brian Fitzpatrick 列出的三个首要需求，其中两项是离线提交和本地分支（`U-17-haxx-dev-2007-06-0780.txt` 第 102–106 行），原文放在 §10.2。这对应 C4·没有人人可写的服务器：Subversion 不受这条约束，付出的代价是服务器不可用或不在身边时，提交做不了。

合并。1.5 之前没有合并记录。官方书说 1.5 的主要功能是分支和合并的半自动跟踪（`U-01-svnbook-whatis.txt` 第 379–381 行）。1.5 发行说明自己对这个功能的评价是：

> The merge tracking support in Subversion 1.5 is "foundational": its basic functionality is implemented, but there are still parts of our original spec that remain to be done, and merging is sometimes too slow.

意思是：1.5 的合并跟踪是「基础性的」：基本功能已实现，原定规格有些部分还没做，合并有时太慢。
来源：Apache Subversion 1.5 Release Notes，https://subversion.apache.org/docs/release-notes/1.5.html；存档 `S-44-relnotes-1.5.txt` 第 90 行。

在此之前的情况，2005 年欧洲 OSCON 的版本控制 BOF（交流会）记录里，用户对 Subversion 的第一条抱怨是缺少简单的合并：想输入 svn merge SRC DST，实际要输入 svn merge -rX:Y URL WC（`U-07-notes-EuroOSCON-2005-vc-bof.txt` 第 17–18 行）。1.5 之后合并记录写在文件和目录的 svn:mergeinfo 属性里（`S-06-svnbook-basicmerging.txt` 第 209 行）。这对应 C5·历史必然分叉 里「分叉之后必须能合起来」的那一半：Subversion 的分支在 2000 年的设计里就有，合并记录是后来补的，补上之后文档自己说还不完整。

没有真正的重命名。官方书在讲合并的一章里写：

> it lacks “true renames”—the svn move command is nothing more than an aggregation of svn copy and svn delete.

意思是：它没有「真正的重命名」，svn move 命令只是 svn copy 和 svn delete 的组合。
来源：Subversion 官方书（nightly，对应 1.8）Advanced Merging，https://svnbook.red-bean.com/nightly/en/svn.branchmerge.advanced.html；存档 `U-45-svnbook-advanced-merging.txt` 第 934–937 行。

同一页还说，先在分支上重命名重组文件、再合并回主干，这个场景「现在效果不太好，被认为是 Subversion 当前的弱点之一」（第 918–919 行）。注意这和 §3.1 引的 2002 年目标「对重命名做版本」并不矛盾：目标写的是记录重命名，官方书说的是 svn move 在底层是复制加删除。

比 Git 慢。2011 年柏林开发者聚会的议程笔记里，回答「为什么 Subversion 这么慢而 Git 这么快」的是这一段：

> We understand that our problem space is much more complex than Git's, what with mixed revision working copies, path-based authorization, etc. It's not realistic to believe that we'll ever be as fast as Git in that respect.

意思是：我们明白我们的问题空间比 Git 复杂得多，有混合版本的工作副本、路径级授权等。认为我们能在这方面和 Git 一样快并不现实。
来源：Subversion 源码树 notes/meetings/berlin-11-agenda（Berlin '11 hackathon；文件内未写年份，标题含 11），https://svn.apache.org/repos/asf/subversion/trunk/notes/meetings/berlin-11-agenda；存档 `U-15-notes-berlin-11-agenda.txt` 第 76–80 行。

这段话把两个 §3.2 的强项（混合版本的工作副本、路径级授权）列为慢的原因。

工作副本体积。官方书的附录解释了为什么工作副本里存原始副本：

> In recent years, disk space has become outrageously cheap and abundant, but network bandwidth has not. Therefore, the Subversion working copy has been optimized around the scarcer resource.

意思是：近年来磁盘空间极其便宜充裕，但网络带宽不是。所以 Subversion 的工作副本围绕更稀缺的资源做了优化。
来源：Subversion 官方书（nightly，对应 1.8）Appendix B “More Disconnected Operations”，https://svnbook.red-bean.com/nightly/en/svn.forcvs.disconnected.html；存档 `U-38-svnbook-forcvs-disconnected.txt` 第 22–25 行。

同一页第 29–30 行说，`.svn` 目录里还存着文件的只读原始副本。与体积有关的一个数字来自 Apache OpenOffice 的页面，它写，检出源码「包括 SVN 的开销在内，约需 4 GB」（`U-49-openoffice-source.txt` 第 101 行）。2010 年的路线图提案把「压缩的原始副本」列为工作副本重写之后才能做的事（`U-18-haxx-dev-2010-04-0047.txt` 第 196–200 行）。

客户端和服务器的功能不对称。Karl Fogel 2007 年写道：

> The working copy should really be a repository, even if it's not always going to store all the history available on the server side

意思是：工作副本本来就该是一个仓库，即使它不一定存下服务端有的全部历史。
来源：Karl Fogel，Subversion dev 邮件列表 “Subversion, decentralized version control, and the future.”，2007-06-29，https://svn.haxx.se/dev/archive-2007-06/0780.shtml；存档 `U-17-haxx-dev-2007-06-0780.txt` 第 202–206 行。

他把这称为 Subversion 的缺陷之一（原文 “mea culpa”，第 198–200 行）。第三篇讲的对象库放在每个人手里，每份副本都带历史，这个缺陷在 Git 一侧不存在；Subversion 的工作副本只有当前版本和它的原始副本，历史在服务器上。这对应 C4·没有人人可写的服务器 的另一面（我的解读）；官方书把「日常操作快」归因于主数据存在本地，原文放在 §10.2。

### §3.4 典型应用场景

结论：能用项目自己页面证明的使用者有四类：Apache 软件基金会、Apache OpenOffice 的网站、WordPress.org 的插件目录、TeX Live。它们里面，TeX Live 的主仓库现在仍是 Subversion；Apache 的发布区和 WordPress.org 的插件目录是发布、分发用途，开发另在别处；Apache 各项目可以自己选 Subversion 或 Git。我只列有项目自己页面做依据的，大型企业用户和游戏公司等没有查，不列。

Apache 软件基金会。基础设施团队的页面写，各项目把源码放在可从互联网访问的版本控制系统里，要么是 Subversion，要么是 Git：

> projects keep their source code in an Internet-accessible revision control system, either Subversion (SVN) or Git.

意思是：各项目把源码放在可从互联网访问的版本控制系统里，要么是 Subversion（SVN），要么是 Git。
来源：Apache 基础设施团队 “Source Code Repositories at Apache”，https://infra.apache.org/version-control.html；存档 `U-26-asf-version-control.txt` 第 52 行。

同一页说所有项目都可以用可写的 Git 仓库（第 102 行）。所以现状是二选一，由各项目自己定。具体到 Apache HTTP Server 项目：它的开发说明页说仓库以前在 Subversion，旧的 SVN 树不再用于新工作（`U-50-httpd-devnotes.txt` 第 88–89 行），即源码主仓库现在在 Git；但它的发布区仍是 Subversion：

> Both are SVN repositories, as with all ASF release areas.

意思是：两者都是 SVN 仓库，ASF 的所有发布区都是这样。（「两者」指 dist.apache.org 上存放候选版本的 dev/httpd 和存放正式发布的 release/httpd，见第 183–185 行。）
来源：Apache HTTP Server 项目 “Apache Development Notes”，https://httpd.apache.org/dev/devnotes.html；存档 `U-50-httpd-devnotes.txt` 第 186–187 行。

这一类是「发布、分发用途」：开发在 Git，Subversion 管发布区。Apache OpenOffice 的页面也是同一种分法：

> Currently, subversion is still used for the two OpenOffice web sites.

意思是：目前两个 OpenOffice 网站仍然用 subversion。
来源：Apache OpenOffice “Source Code”，https://openoffice.apache.org/source.html；存档 `U-49-openoffice-source.txt` 第 85 行。

同一页第 80 行写的是代码本身「从 2019 年 8 月起用 GIT 做版本控制」。所以 OpenOffice 的代码已经不在 Subversion，网站还在。

WordPress.org 插件目录。WordPress 的插件手册里有一页 “Using Subversion”，写明 Subversion 在插件目录里是什么用途：

> Unlike GitHub, SVN is meant to be a release system, not a development system.

意思是：和 GitHub 不同，SVN 在这里是发布系统，不是开发系统。
来源：WordPress.org Plugin Handbook “Using Subversion”，https://developer.wordpress.org/plugins/wordpress-org/how-to-use-subversion/；存档 `U-25-wordpress-plugin-svn.txt` 第 214 行。

同一行接着说，不需要把每个小改动都提交推送，那样反而有害，因为每次推送到 SVN，系统会为 SVN 里所有版本重新生成 zip 文件。手册还写了发布新版本的做法：用 svn copy 把 /trunk 复制成 /tags/1.2.3，再一次性提交（`U-25-wordpress-plugin-svn.txt` 第 232 行）。这和 §3.1 引的设计目标里「分支和标签是复制」是同一种做法。

TeX Live。TeX 用户组的页面写，TeX Live 用 Subversion 做源码控制（`U-48-tex-live-svn.txt` 第 11–12 行；页内日期 2025/11/03），页面第 94–95 行说 Git 有镜像，但明说主库不是它：

> However, the master is the Subversion repository on tug, so don't try to push changes via git.

意思是：但是主库是 tug 上的 Subversion 仓库，所以不要试着通过 git 推送改动。
来源：TeX Users Group “TeX Live and Subversion (and Git)”，页内日期 2025/11/03，https://tug.org/texlive/svn；存档 `U-48-tex-live-svn.txt` 第 97–98 行。

这四类里，只有 TeX Live 的页面明说 Subversion 仍是主仓库。把它们并排放：

| 使用者 | Subversion 的角色 | 页面怎么说 | 出处 |
|---|---|---|---|
| Apache 各项目 | 各项目二选一；Apache HTTP Server 的发布区是 Subversion，源码在 Git | 二选一；旧 SVN 树不再用于新工作 | `U-26-asf-version-control.txt` 第 52 行；`U-50-httpd-devnotes.txt` 第 88–89、186–187 行 |
| Apache OpenOffice | 只剩两个网站 | 代码 2019 年 8 月起用 Git | `U-49-openoffice-source.txt` 第 80、85 行 |
| WordPress.org 插件目录 | 发布系统，不是开发系统 | 用 svn copy 打标签 | `U-25-wordpress-plugin-svn.txt` 第 214、232 行 |
| TeX Live | 主仓库 | Git 是镜像，别往 Git 推 | `U-48-tex-live-svn.txt` 第 11–12、97–98 行 |

这些页面没有写它们为什么选 Subversion，所以这里不写原因。

### §3.5 小结表

结论：下表把 §3.1 到 §3.4 各压成几行，每格末尾的小节号指向展开的地方。

| 项 | 内容 |
|---|---|
| 初衷 | 2000 年由 CollabNet 公司找人开发，替换 CVS，「修好 CVS」，保留一台服务器的开发模型。设计目标：整棵树一个版本号的原子提交、对目录和重命名做版本、建分支和标签花固定的时间和空间。2010 年自己把定位写成开源的集中式版本控制系统。（§3.1） |
| 擅长 | 按路径控制读写（代价：服务器工作量大）；只检出树的一部分；整棵树的线性版本号。对不能合并的文件加锁；容易理解，集中是个特性；svn:externals。（§3.2） |
| 不擅长 | 离开服务器能做的事有限，开发者把离线提交列为需要加的功能。合并记录 1.5 才有，发行说明自称只是基础性的；没有真正的重命名。开发者说追不上 Git 的速度；工作副本带原始副本，体积大；客户端和服务器功能不对称。（§3.3） |
| 典型应用场景 | Apache 各项目二选一，发布区是 Subversion；OpenOffice 的网站；WordPress.org 的插件发布。TeX Live 的主仓库。其中 TeX Live 是主仓库，其余是发布、分发或二选一。（§3.4） |

## §4 存一个版本：一个新文件从你手里到版本库

结论：同一个新文件 `docs/guide.md`（44 字节），在 Subversion 里要经过 `svn add` 和 `svn commit` 两条命令才进到服务器；在 Git 里经过 `git add`、`git commit`、`git push` 三条命令才到远端。两边在 add 这一步存下的东西差别最大：Subversion 只在工作副本数据库里记两行、不存内容，Git 已经把 60 字节的文件对象写进了对象库。提交那一步，Subversion 的服务器要上两把锁、调用 7 次 `fdatasync`；Git 的提交不连网，写入过程里没有看到 fsync。

本节所有 Subversion 的运行记录来自实验虚拟机里的 Subversion 1.14.5（服务器是 `svnserve`，客户端经 `svn://127.0.0.1` 连接）；Git 一侧用第五篇已经读过的 Git 2.53.0 的记录，不重跑。

### §4.1 两边各有哪几处存东西

结论：Subversion 把东西放在三处：工作文件、工作副本（working copy）根目录下的 `.svn`（里面有工作副本数据库 `wc.db` 和存原文副本的 `pristine/`，pristine 的意思是未被改动的原文）、服务器上的版本库目录。Git 把东西放在四处：工作目录、index、对象库、引用（第三篇 §0）。起点是同样的状态：两边都已经提交了 A 和 B，B 新增了 `docs/guide.md`；两边 5 个文件的内容逐个相同（`C0-setup.log` 第 211–218 行：用 `svn export` 导出的字节算出的 Git 文件对象名，和 Git 里的完全一致）。

下表是这个状态下每一种角色放在哪里、多大。Subversion 一侧的版本（revision）写成 r3 这样：A 是 r2，B 是 r3，r1 只建了主干（trunk）、branches、tags 三个目录。

| 角色 | Subversion 放哪 | 字节 | Git 放哪 | 字节 |
|---|---|---|---|---|
| 你编辑的文件 | 工作副本里的 5 个文件 | 共 278 | 工作目录里同样 5 个文件 | 同左 |
| 记录哪些路径被跟踪、各在哪个版本 | `.svn/wc.db`（SQLite），`NODES` 表 8 行 | 122880 | `.git/index` | 514 |
| 没改动的原文 | `.svn/pristine/<前两位>/<SHA-1>.svn-base`，5 个 | 23、44、63、102、46 | 对象库里的文件对象 | 见下一行 |
| 全部历史 | 只在服务器：`db/revs/0/0` 到 `db/revs/0/3`；属性在 `db/revprops/0/0` 到 `3` | 253、725、2185、1119；50、119、107、104 | 对象库：11 个松散对象（文件对象、目录对象、提交对象） | 逐个 84、71、124、33、104、106、62、60、153、53、112 |
| 最新是哪个版本 | 服务器 `db/current`，内容是 `3` | 2 | `.git/refs/heads/main`，内容是提交 B 的名字 | 41 |
| 历史在哪台机器上 | 服务器 | | 本机 | |

证据：工作文件大小在 `C0-layout.log` 第 183–189 行（5 个数相加是 278，加法是我做的）；`wc.db` 和 `pristine` 在第 168–178 行，`NODES` 表 8 行在第 200 行；服务器上的清单在第 4–49 行，`db/current` 内容在第 50–51 行；Git 一侧的清单在第 266–286 行。11 个松散对象的字节数相加是 962（加法是我做的）。

![Subversion 服务器上的 db 目录：每个版本两个文件，另有 current、两个计数和锁文件](pics/06-shot-svn-layout.svg)

从图上看：`db/current` 是 2 字节；`db/revs/0/` 下每个版本一个文件，文件名就是版本号；`db/revprops/0/` 下每个版本另有一个同名的小文件；`write-lock` 和 `txn-current-lock` 是 0 字节的空文件，`txn-current` 是 2 字节。

这几个目录和文件的含义，资料里这样说：

> In FSFS, each committed revision is represented as an immutable file containing the new node-revisions, contents, and changed-path information for the revision, plus a second, changeable file containing the revision properties.

意思是：FSFS（Subversion 默认的存储后端）里，每个已提交的版本是一个不可变的文件，内含这个版本新增的节点记录、内容和被改路径；另有第二个可以修改的文件，存这个版本的属性。
来源：Subversion 源码树 subversion/libsvn_fs_fs/structure（trunk），https://raw.githubusercontent.com/apache/subversion/trunk/subversion/libsvn_fs_fs/structure；存档 `S-25-fsfs-structure.txt` 第 9–12 行。

对应到上面的清单：`db/revs/0/3` 是不可变的那个，`db/revprops/0/3` 是可以修改的那个，里面是 `svn:author`、`svn:date`、`svn:log` 三项（`C0-layout.log` 第 102–115 行）。

工作副本这一侧，1.7 版起每个工作副本只在根目录有一个 `.svn`（实验里 `find` 数到 1 个，`C0-layout.log` 第 180 行）。资料里这样说它的用途：

> You can use the commands svn status, svn diff, and svn revert without any network access even if your repository is across the network.

意思是：`svn status`、`svn diff`、`svn revert` 不需要任何网络访问，哪怕仓库在网络的另一端。
来源：Version Control with Subversion 1.7，第 2 章 Basic Work Cycle，https://svnbook.red-bean.com/en/1.7/svn.tour.cycle.html；存档 `S-57-svnbook-tour-cycle.txt` 第 49 行。

我原先猜 `.svn/wc.db` 是 SQLite、`.svn/pristine/` 里放完整原文且用 SHA-1 命名，这几点和实测一致：5 个 pristine 文件的文件名都等于自己内容的 SHA-1，和同 SHA-1 的工作文件 `cmp` 结果相同（`C0-layout.log` 第 247–259 行），`wc.db` 是 SQLite 3 数据库（第 190–191 行）。不同的只是路径：pristine 文件在 `pristine/` 下多一层两位十六进制的目录，文件名后缀是 `.svn-base`（第 168–176 行）。

两边的总字节数我不拿来比。`C0-layout.log` 里 Subversion 一侧的清单每个目录记 4096 字节，`du -sb repo` 是 55605、`du -sb wc/.svn` 是 123164（第 158–159、260–261 行）；Git 一侧 `du -sb .git --exclude=hooks` 是 2566，恰好等于清单里文件字节数之和（第 305–308 行，加法是我做的），也就是没有把目录项算进去。两个总数的算法不一样，直接相比没有意义。

这个差别在后面几节会反复出现：Subversion 的完整历史只在服务器上，工作副本里放的是各个文件当前所在版本的原文（提交之后旧的原文文件没有被删，见 §4.4）；Git 的完整历史就在本机的对象库里。这对应 C4·没有人人可写的服务器：Subversion 有一台所有人都连得上的服务器，不受这一条约束，所以历史可以只放在那里；Git 没有这样的机器，每份仓库都得自己存全部历史。

### §4.2 三个时刻：改完没 add、add 完没 commit、commit 完

结论：同一个新文件，在 Subversion 里三个时刻存在的位置是：只在工作文件里；仍然只在工作文件里，工作副本数据库多了两行记录；提交之后，工作副本里多了一份 44 字节的原文，服务器上多了两个版本文件。`svn add` 不存内容。Git 的 `git add` 在第二个时刻就把内容写成了对象库里的一个 60 字节的文件，所以内容在这一刻已经离开了工作目录。对已经被跟踪的文件，Subversion 没有第二个时刻。

起点是 r2（提交 A）。`svn_write_guide` 写出 `docs/guide.md`，44 字节（`CS-A1-plain.log` 第 26–29 行）。三个时刻各取一次快照，两边并排如下。

| 时刻 | Subversion：命令怎么说 | Subversion：44 字节在哪 | Git：命令怎么说 | Git：44 字节在哪 |
|---|---|---|---|---|
| 一、写完文件，没 add | `svn status` 打印 `?       docs` | 只在工作文件 `docs/guide.md` | `git status --short` 打印 `?? docs/` | 只在工作目录 |
| 二、add 之后，没 commit | `svn status` 打印 `A       docs` 和 `A       docs/guide.md` | 仍只在工作文件；`wc.db` 多两行，没有内容，没有校验和 | `git status --short` 打印 `A  docs/guide.md` | 对象库里的 `b87e30d`（60 字节）；index 里多一条记录 |
| 三、commit 之后 | `svn status` 无输出；`svn log` 有 r3 | 工作副本的 `pristine/35/351e1aa…svn-base`（44 字节）；服务器 `db/revs/0/3`（1119 字节） | 提交对象 `b945320` 等 3 个新对象；`refs/heads/main` 指向它 | 本机对象库（共多 4 个对象）；远端还没有 |
| 四、push 之后 | 不存在这一步：commit 就是发给服务器 | | `git push` 之后远端对象库 7 个变成 11 个 | 本机和远端各有一份 |

![同一个新文件在三个时刻存在哪里：Subversion 和 Git](pics/06-three-moments.svg)

从图上能读出：
1. 时刻一和时刻二，Subversion 里这 44 字节只在工作文件里；Git 在时刻二已经有对象库里的 `b87e30d`（60 字节）。
2. `svn add` 之后，`wc.db` 的 `NODES` 从 6 行变成 8 行，`.svn/pristine` 仍是 4 个文件（`CS-A1-plain.log` 第 7、69 行）。
3. `svn commit` 之后，`.svn/pristine` 多了一个 44 字节的文件，服务器上 `db/current` 是 3、`db/revs/0/3` 是 1119 字节（第 103–121 行）。
4. `git commit` 新增 3 个对象，`git push` 之后远端的对象从 7 个变成 11 个（第五篇 §4.1）。
5. 已经被跟踪的文件，`svn add` 报错、退出码 1，Subversion 没有第二个时刻（`CS-A2-plain.log` 第 136–140 行）。

证据：Subversion 一侧在 `CS-A1-plain.log` 第 31–58 行（时刻一）、第 60–94 行（时刻二）、第 96–138 行（时刻三）；Git 一侧在第五篇 §4.1 的表和 §4.2.6、§4.3.5、§4.4 的小结（`D1-a-plain-add.log` 第 2–3 行、第 79–80 行、第 157–165 行）。

Subversion 一侧每个时刻的数据库和磁盘状态更细一些，下表是实验里逐项查出来的。

| 时刻 | `NODES` 里 `docs`、`docs/guide.md` 两行 | 三张辅助表 | `.svn/pristine` | 服务器 |
|---|---|---|---|---|
| 一 | 没有这两行，`NODES` 共 6 行 | `ACTUAL_NODE`、`WORK_QUEUE`、`WC_LOCK` 都是 0 行 | 4 个文件：23、63、102、46 字节 | `db/current` 是 2；`db/revs/0` 有 0、1、2 |
| 二 | `docs`：`op_depth` 1，`kind` 为 dir；`docs/guide.md`：`op_depth` 2，`kind` 为 file；版本号、路径、校验和、大小全空；`NODES` 共 8 行 | 都是 0 行 | 仍是 4 个，没有新文件 | 和一相同 |
| 三 | `op_depth` 都是 0；版本号 3；路径 `trunk/docs`、`trunk/docs/guide.md`；`guide.md` 校验和 `$sha1$351e1aa1..`，大小 44，最后改动的版本是 3 | 都是 0 行 | 5 个：多了 44 字节的 `35/351e1aa1749a55d4d23337db60abb181947cdc4c.svn-base` | `db/current` 是 3；`db/revs/0/3` 是 1119 字节；`db/revprops/0/3` 是 104 字节 |

证据：`CS-A1-plain.log` 第 3–29 行（时刻一的状态）、第 60–87 行（时刻二）、第 96–124 行（时刻三）。时刻二里 `op_depth` 为什么是 1 和 2，我没有查到文档出处，这里只记它们是两个不同的值。提交之后根目录的版本号没有变：`svn info --show-item revision` 仍打印 1，而 `docs` 和 `guide.md` 在 `NODES` 里的版本号是 3（第 100–101、134–138 行）。书里说的是：

> The fact is, every time you run svn commit your working copy ends up with some mixture of revisions. The things you just committed are marked as having larger working revisions than everything else.

意思是：事实上，每次运行 `svn commit` 之后，工作副本里都是几种版本混在一起；刚提交的那些东西，带着比其他东西更大的工作版本号。
来源：Version Control with Subversion 1.7，第 1 章 Version Control the Subversion Way，https://svnbook.red-bean.com/en/1.7/svn.basic.in-action.html；存档 `S-03-svnbook-in-action.txt` 第 119 行。

![svn add 之后：status 输出、NODES 两行、pristine 个数不变](pics/06-shot-svn-add.svg)

从图上看：`svn add docs` 只打印两行 `A`；`svn status` 现在是 `A`；`NODES` 的两行除了路径、`op_depth`、`presence`、`kind` 之外全是 `-`；最后一行的计数里 `PRISTINE=4`，没有变。

`svn add` 的客户端系统调用也印证了这一点。它读写 `.svn/wc.db`，为每次改库先在 `wc.db-journal` 里写一份、再写 `wc.db`、最后把 journal 截成 0 字节，一共做了 4 轮（`CS-A1-strace.log` 第 147–171 行）。它读了 `docs/guide.md` 的 44 字节（第 160–161 行），但没有写 `.svn/pristine` 也没有写 `.svn/tmp`；原始跟踪里 `socket()`、`connect()` 的调用数是 0（第 378 行）。也就是说，这条命令看了文件，但没有把内容存到别处。

资料里对 `svn add` 的说法是：

> Schedule files, directories, or symbolic links in your working copy for addition to the repository. They will be uploaded and added to the repository on your next commit.

意思是：把工作副本里的文件、目录或符号链接排进「待加入仓库」的计划；它们会在下一次提交时上传并加入仓库。
来源：Version Control with Subversion 1.7，svn add 参考页，https://svnbook.red-bean.com/en/1.7/svn.ref.svn.c.add.html；存档 `S-35-svnbook-ref-add.txt` 第 12 行。

「排期」这件事在实验里的样子就是那两行 `NODES` 记录：只有路径和状态，没有内容。

Git 的 `git add` 做的是另一件事。第五篇 §4.2.3 看到：先在 `.git/objects/b8/` 下建临时文件 `tmp_obj_…`，写进 60 字节，用 `linkat` 给它起上最终名字 `7e30dfd…`，再 `unlinkat` 删掉临时名；然后把新的 index 写进 `index.lock`（446 加 20 字节）并 `renameat` 成 `index`（`D1-b-add.log` 第 24–32 行）。磁盘上多一个 60 字节的文件，index 从 405 字节变成 466 字节，引用和日志没有动（`D1-a-plain-add.log` 第 157–165 行）。所以 `git add` 之后你就算删掉工作目录里的 `guide.md`，这 44 字节在对象库里还在；`svn add` 之后，日志里除了工作文件外看不到别处有这 44 字节。这一段是对两边日志的对比，我没有做「add 之后删掉工作文件」的实验。

对已经被跟踪的文件，Subversion 没有第二个时刻。实验里把 `README.md` 改成 `M` 之后执行 `svn add README.md`，再执行 `svn add --force README.md`：

![对已经被跟踪、已经修改的文件执行 svn add：警告、退出码 1，status 仍是 M](pics/06-shot-svn-add-tracked.svg)

从图上看：第一次 `svn add` 打印 `W150002` 和两行 `E200009`，退出码是 1；加了 `--force` 之后没有输出，退出码是 0；两次之后 `svn status` 都仍然是 `M       README.md`。

这些输出在 `CS-A2-plain.log` 第 133–146 行。把两个文件改成 `M` 之后、提交之前，`wc.db` 的 `NODES` 和 `PRISTINE` 行数（8 和 5）、pristine 文件列表都和改动之前相同（第 10、52 行；列表在第 11–17 行和第 53–59 行）。对 `README.md` 再做 `svn add`、`svn rm --keep-local`、`svn revert` 之后，行数仍是 8 和 7，pristine 列表和做之前一样，`ACTUAL_NODE` 和 `WORK_QUEUE` 都是 0 行（第 121、157–172 行）。我没有观察到一个「已经选好、还没提交」的状态。

这个差别从哪来：Git 的历史就在本机的对象库里，`add` 可以直接把内容存进去，index 里攒的是下一次提交要用的内容；这对应 C3·一次改动跨多个文件，第五篇 §4.2 就是这样读的。Subversion 的历史在服务器上；实验里工作副本的 `pristine` 文件每一个都是在 `commit` 时才出现的（`CS-A1-strace.log` 第 205–214 行），`add` 只记一个「排期」。各自付出的代价是：Git 的每一步都在本机磁盘上留下东西，命令之间靠磁盘上的文件传递状态；Subversion 的 `add` 很轻，但新文件的内容在提交成功之前只有工作文件这一份。

### §4.3 `svn commit` 时客户端和服务器各做了什么

结论：`svn commit` 这一条命令里，客户端连上服务器之后，先把 44 字节写成本地的原文副本，再发数据；服务器在一个事务目录里攒好版本 r3 的各部分，加锁之后把版本文件改名到 `db/revs/0/3`，再写 `db/revprops/0/3`，最后用临时文件加改名更新 `db/current`，一共调用 7 次 `fdatasync`。Git 的 `git commit` 不连网，没有计数文件，改名的是分支文件，跟踪里没有看到 fsync。两边都是「最后改那个让新版本可见的文件」，区别在于 Subversion 的这一步在服务器上，由一把整个仓库共用的写锁保护。

做的是同一件事：把时刻二的状态推到时刻三。起点是 r2，工作副本里 `docs` 和 `docs/guide.md` 已经 `svn add`，服务器的 `db/current` 是 2、`db/txn-current` 是 2（`CS-A1-plain.log` 第 76 行）。下面两张表来自另一次独立运行：服务器放在 `strace` 下启动，客户端也被跟踪，时间都从 `svn commit` 开始算起（`CS-A1-strace.log` 第 176–373 行）。`+0.077` 这样的数是系统调用开始的秒数；跟踪本身会让每一步变慢，所以这些时间只用来看先后和各段占多少，不代表平时的耗时。

先看客户端。表里的次序就是日志里的先后。

| 第几步 | 谁 | 读写了什么 | 证据 |
|---|---|---|---|
| 1 | 客户端 | 读 `wc.db` 32916 字节；写一轮（journal 12824、`wc.db` 12288，再截断 journal）；再读 24608 字节 | 第 179–185 行 |
| 2 | 客户端 | 依次打开 `wc`、`wc/docs`、`wc/src` 三个目录 | 第 186–191 行 |
| 3 | 客户端 | `connect` 到服务器端口（+0.058）；在套接字上交替读写 11 次：读 207、写 170、读 45、写 55、读 110、写 189、读 35、写 17、读 68、写 40、读 32 字节（+0.071 结束） | 第 192–203 行 |
| 4 | 客户端 | 读 `docs/guide.md` 44 字节；在 `.svn/tmp/` 建临时文件写 44 字节；`renameat` 到 `.svn/pristine/35/351e1aa….svn-base`，第一次因为目录 `35` 不存在得 ENOENT，`mkdirat` 之后再改名成功（+0.075） | 第 205–214 行 |
| 5 | 客户端 | `wc.db` 再写一轮（journal 16928、`wc.db` 16384） | 第 215–219 行 |
| 6 | 客户端 | 往套接字写 486 字节（+0.077）；读 94 字节，这次读从 +0.077 开始，到服务器回复（约 +0.114）才返回 | 第 220–221 行 |
| 7 | 客户端 | 回复之后 `wc.db` 又改 5 轮（+0.115 到 +0.134）；退出（+0.137） | 第 222–244 行 |

从这张表看，原文副本是在往服务器发数据（+0.077）之前就写好的（+0.075），不是等服务器回复之后才写。资料里说这份副本的用途之一就是提交时只发差异：

> Also, the cached pristine files allow the Subversion client to send differences when committing, which CVS cannot do.

意思是：缓存下来的原文副本还让 Subversion 客户端在提交时发送差异，CVS 做不到这一点。
来源：Version Control with Subversion 1.7，附录 B More Disconnected Operations，https://svnbook.red-bean.com/en/1.7/svn.forcvs.disconnected.html；存档 `S-27-svnbook-forcvs-disconnected.txt` 第 16 行。

第 3 步和第 6 步的套接字内容，这一次运行的跟踪没有取（用了 `-s 0`）。另一次运行取了内容（`CS-A4-strace.log` 第 27–32 行）：客户端依次写出一行带 `commit` 的命令（含日志信息）、用户名 `lab` 加一串校验值、一串 `open-root`、`open-file`、`apply-textdelta` 开头的指令，其中 `open-file` 里出现的版本号是 `8`，也就是这个工作副本所在的版本。这些指令的含义，我没有查到文档出处，这里只记它们出现了。

再看服务器。这是 `svnserve` 为这个连接起的子进程做的事，缩减后的清单在第 247–373 行；没有缩减的完整清单在 `CS-A1-strace-server-full.log`（334 行）。

| 第几步 | 谁 | 读写了什么 | 证据 |
|---|---|---|---|
| S1 | 服务器 | 子进程出现（`clone`，+0.059）；读 `format`、`db/fs-type`、`db/format`、`db/uuid`、`db/min-unpacked-rev`、`db/fsfs.conf`、`conf/svnserve.conf`、`conf/passwd`、`db/revs/0/0` | 第 247–261 行 |
| S2 | 服务器 | 对 `db/txn-current-lock` 取 `flock LOCK_EX`；读 `db/current`、`db/txn-current`；写临时文件 `db/svn-F8uDRH`（2 字节）→ `fdatasync` → `renameat` 成 `db/txn-current` → 打开 `db` 目录做 `fdatasync` → `flock LOCK_UN` | 第 271–284 行 |
| S3 | 服务器 | 建 `db/transactions/2-2.txn/`（名字里的两个 2：一个是基础版本，一个是 S2 领到的事务号，这是我从数字对应读出来的，名字各部分的含义没有查到文档出处；S2 之后 `txn-current` 变成 3，见 `CS-A1-plain.log` 第 111 行）；读 `revs/0/2`、`revs/0/1`；在事务目录里为每个要改的节点建文件（`node.0.0`、`node.3-1.0` 等）、`changes`、`next-ids`、`props`、`index.l2p`、`index.p2l`、`itemidx`，还有一个以文件内容 SHA-1 命名的文件 `351e1aa1…`（写 91 字节）；建 `db/txn-protorevs/2-2.rev` 和 `2-2.rev-lock`，往 `2-2.rev` 写进合计 1119 字节；读写 `rep-cache.db` | 第 285–323 行 |
| S4 | 服务器 | 对 `db/write-lock` 取 `flock LOCK_EX`（+0.100） | 第 324–325 行 |
| S5 | 服务器 | `fdatasync(txn-protorevs/2-2.rev)`；`renameat txn-protorevs/2-2.rev → db/revs/0/3`；对目录 `db/revs/0` 做 `fdatasync`；`2-2.rev-lock` 解锁 | 第 332–336 行 |
| S6 | 服务器 | 打开 `db/revprops/0/3`（`O_WRONLY\|O_CREAT\|O_TRUNC`），直接写 104 字节，`fdatasync` | 第 337–339 行 |
| S7 | 服务器 | 临时文件 `db/svn-HHc9GS` 写 2 字节 → `fdatasync` → `renameat` 成 `db/current` → 对 `db` 目录做 `fdatasync` | 第 340–345 行 |
| S8 | 服务器 | `unlinkat` 事务目录里的 14 个文件和目录 `2-2.txn` 本身；`unlinkat txn-protorevs/2-2.rev` 得 ENOENT（已经被改名走了）；删 `2-2.rev-lock`；`write-lock` 解锁（+0.112） | 第 346–364 行 |
| S9 | 服务器 | 改 `rep-cache.db`（journal 写 8720、库写 8192、截断 journal）；读回 `revprops/0/3`；往套接字写 94 字节（+0.114）；`exit_group` | 第 365–373 行 |

两张表合起来的先后是：客户端写好原文副本（+0.075）→ 客户端发数据（+0.077）→ 服务器更新计数、建事务目录并写原型文件（+0.077 到 +0.099）→ 服务器取写锁（+0.100）→ 版本文件改名（+0.108）→ 属性文件（+0.109）→ `db/current` 改名（+0.111）→ 解锁（+0.112）→ 回复客户端（+0.114）→ 客户端改 `wc.db`（+0.115 到 +0.134）。写锁从取到放共约 12 毫秒（第 325 行到第 364 行）。

服务器上这些文件各是做什么的，资料里有三处说法。第一处讲事务进行时和结束时的文件：

> In-progress transactions are represented with a prototype rev file [...] these separate files are marshalled onto the end of the prototype rev file to form the immutable revision file.

意思是：进行中的事务由一个原型版本文件表示，[中间省略：原型文件里只有文件内容的新表示，每个被改或新增的节点、目录、属性各有一个单独的文件]；提交的最后阶段，这些单独的文件被整理拼接到原型版本文件的末尾，成为不可变的版本文件。
来源：Subversion 源码树 subversion/libsvn_fs_fs/structure（trunk），https://raw.githubusercontent.com/apache/subversion/trunk/subversion/libsvn_fs_fs/structure；存档 `S-25-fsfs-structure.txt` 第 22–28 行。

对应到 S3：`txn-protorevs/2-2.rev` 就是原型文件，`transactions/2-2.txn/` 里就是那些单独的文件。到 S5，`2-2.rev` 的名字直接改成了 `db/revs/0/3`，而它的大小 1119 字节和最终的版本文件相同（第 288 行与 `C0-layout.log` 第 72 行），所以从日志看，拼接发生在改名之前。资料里没有按步骤写出提交最后阶段的完整顺序，我也没有去读 FSFS 的源码，这里只写日志里看到的顺序。

第二处讲写锁：

> The "write-lock" file is an empty file which is locked before the final stage of a commit and unlocked after the new "current" file has been moved into place to indicate that a new revision is present.

意思是：`write-lock` 是一个空文件，在提交的最后阶段之前加锁，在新的 `current` 文件移到位、表示出现了新版本之后解锁。
来源：Subversion 源码树 subversion/libsvn_fs_fs/structure（trunk），https://raw.githubusercontent.com/apache/subversion/trunk/subversion/libsvn_fs_fs/structure；存档 `S-25-fsfs-structure.txt` 第 86–88 行。

日志里的写锁正是这样：S4 取锁，S7 改名 `current`，S8 末尾解锁。`flock LOCK_EX` 是独占锁，所以这 12 毫秒里别的提交拿不到它；这是我从 `flock` 的语义推出来的，我没有做两个提交同时到达的实验。

第三处讲 Subversion 想让提交做到什么：

> Subversion tries to retain this atomicity in the face of program crashes, system crashes, network problems, and other users' actions.

意思是：Subversion 努力在程序崩溃、系统崩溃、网络问题和其他用户的操作面前保持这种原子性（前一句说明原子的意思：一次提交的所有改动要么都被仓库接受，要么一个也不接受）。
来源：Version Control with Subversion 1.7，第 1 章 Version Control the Subversion Way，https://svnbook.red-bean.com/en/1.7/svn.basic.in-action.html；存档 `S-03-svnbook-in-action.txt` 第 12 行。

我原先的预测：提交时服务器写一个事务区，把它变成版本文件 `db/revs/0/N`，最后用临时文件加改名更新 `db/current`，全程在 `db/write-lock` 下；版本文件里只有这次改动的文件内容和路径上的目录节点。
实测：大轮廓对。有六处细节我没有预测到：版本文件先是 `db/txn-protorevs/2-2.rev`，`fdatasync` 之后才改名成 `db/revs/0/3`（第 332–333 行）；`db/revprops/0/3` 是原地用 `O_TRUNC` 写的，不是改名（第 337–338 行）；除 `db/current` 之外还有第二个计数文件 `db/txn-current`，在另一把锁 `db/txn-current-lock` 下用同样的临时文件加改名更新（第 271–284 行）；两把锁都是对已经存在的空文件做 `flock`（第 272、325 行）；写锁在 `db/current` 更新之后、事务目录删除之后才放（第 325–364 行）；服务器一共调用了 7 次 `fdatasync`（第 280、283、332、335、339、342、345 行）。
结论改成：提交分三段：先在 `txn-current-lock` 下领一个事务号并建事务目录；再在 `write-lock` 下依次完成版本文件改名、属性文件、`current` 改名；最后清理事务目录并放锁。

下面是服务器取锁到放锁这一段的原样记录。

![svn commit 服务器端：从取 write-lock 到 db/current 改名的系统调用](pics/06-shot-svn-commit-server.svg)

从图上看：`flock write-lock LOCK_EX` 在 +0.100，之后是 `fdatasync` 加 `renameat` 把 `2-2.rev` 变成 `revs/0/3`、对 `revs/0` 目录再做一次 `fdatasync`、属性文件的 `O_TRUNC` 写入、`db/current` 的临时文件加 `renameat`、最后对 `db` 目录做 `fdatasync`。

![svn commit 在服务器上的步骤，和 git commit 的写入顺序并排](pics/06-commit-server.svg)

从图上能读出：
1. 服务器写锁 `write-lock` 在 +0.100 取、在 +0.112 放，约 12 毫秒（`CS-A1-strace.log` 第 325、364 行）。
2. 版本文件以 `txn-protorevs/2-2.rev` 写好，`fdatasync` 之后改名成 `db/revs/0/3`；`db/current` 是最后改名的文件（第 332–333、343 行）。
3. 服务器共 7 次 `fdatasync`：计数文件的临时文件、`db` 目录、原型版本文件、`db/revs/0` 目录、`db/revprops/0/3`、`current` 的临时文件、`db` 目录（第 280、283、332、335、339、342、345 行）。
4. `git commit` 里 `refs/heads/main.lock` 改名成 `main` 排在两条日志追加之后；`HEAD.lock` 最后是被删掉的（`D1-b-commit.log` 第 63–76 行）。
5. Git 一侧 add 和 commit 的跟踪里没有 `fsync`（第五篇 §4.2.1、§4.2.3、§4.5）。

Git 一侧对应的步骤，第五篇已经读过，这里只摘和 Subversion 对得上的部分。`git commit` 只读写本机的文件：3 个对象各自先写成临时文件，再 `linkat` 成最终名、`unlinkat` 掉临时名；index 写进 `index.lock` 再改名；然后取 `HEAD.lock` 和 `refs/heads/main.lock`，往 `main.lock` 写 41 字节，往 `logs/HEAD` 和 `logs/refs/heads/main` 各追加 146 字节，最后 `main.lock` 改名成 `main`（`D1-b-commit.log` 第 30–76 行；第五篇 §4.3.4）。每个文件各有自己的 `.lock`，锁是用 `O_CREAT|O_EXCL` 建出来的（第五篇 §3.7）。跟踪里没有 `fsync` 的调用；第五篇没有去查配置项 `core.fsync` 的默认值，只记录了这三条命令的跟踪里没有它（第五篇末尾「没有直接看到的」）。

两边并排：

| 项 | Subversion | Git | 差在哪 |
|---|---|---|---|
| 谁给新版本起名 | 服务器：事务号和版本号各有一个计数文件，r3 这个号写进 `db/current`（`CS-A1-strace.log` 第 340–343 行；§5.2） | 本机：对内容算哈希（第五篇 §4.2.3；§5.3） | 一个靠服务器，一个靠内容 |
| 新版本从哪一刻对读者可见 | 版本文件改名到 `db/revs/0/3` 在 +0.108，`db/current` 改名在 +0.111；资料说 `current` 移到位「表示出现了新版本」 | `refs/heads/main.lock` 改名成 `main`（`D1-b-commit.log` 第 75 行） | 都是最后改名的那个文件 |
| 锁 | 对已存在的空文件 `flock`：`txn-current-lock`、`write-lock`；`2-2.rev-lock` 用 `O_EXCL` 建出再 `flock` | 每个要改的文件各建一个 `.lock`（`O_EXCL`），写完改名 | 一把全仓库共用的锁，对每个文件各一把 |
| 刷到磁盘 | 7 次 `fdatasync`（文件和目录都做） | 跟踪里没有 fsync；`core.fsync` 默认值没查 | 一个明确刷，一个没看到 |
| 需要网络 | 要；提交就是把改动发给服务器 | 不要；`git commit` 只读写本机，`git push` 才连对方 | 提交是否离开本机 |
| 提交被打断 | 在客户端刚开始发改动时杀掉过一次，见 §9.3；服务器这九步中间没有逐步打断 | `git add` 做过打断实验（第五篇 §3.7）；`git commit` 的各步没有 | 两边都没有逐步测 |

这个差别从哪条硬条件来：Subversion 有一台所有人都连得上的服务器，不受 C4·没有人人可写的服务器 约束，所以把「谁来给新版本排先后」交给服务器上的一把写锁，提交必须连网；Git 没有这样的机器，改引用只在本机做，每个文件各自锁。两边的写入顺序都回应 C9·随时会被打断：先写好新内容，最后才改那个决定新版本可见的文件，读的人看到的是完整的旧状态或完整的新状态。各自付出的代价是：Subversion 的每次提交要等服务器完成 7 次磁盘刷新和两次锁，客户端在读回复时阻塞了约 37 毫秒（+0.077 到 +0.114，跟踪下的数）；Git 的提交没有网络往返，但把「刷不刷到磁盘」这件事留给了配置，我没有查它的默认值。Subversion 一次提交把任意多个文件当作一个原子事务（见上面第三条引文的前一句），这对应 C3·一次改动跨多个文件：它靠事务目录和最后一步改 `current` 做到；Git 靠 index 生成目录对象、最后一步改分支文件做到。

### §4.4 没有暂存区时怎么挑哪些改动进这次提交

结论：Subversion 在 `svn status`、`svn diff` 时不连服务器，拿工作文件和工作副本里的原文副本比；两个文件都改了、只想提交一个时，办法是在 `svn commit` 后面点名路径，或者先用 `svn changelist` 给文件贴标签再按标签提交。实验里没有观察到「已经选好、还没提交」的状态。提交之后，同一个工作副本里的不同文件停在不同的版本。Git 是用 index 里放了什么来选。

做的是同一件事：`README.md` 和 `src/main.c` 都是已经被跟踪的文件，各追加一行，只想先提交其中一个。起点是 r3（Subversion）和提交 B（Git）。

先看不连服务器的部分。两个文件各追加一行之后，`svn status` 打印 `M       README.md` 和 `M       src/main.c`；`svn diff` 的头部是 `--- README.md	(revision 2)` 对 `+++ README.md	(working copy)`，也就是比较的基准是这个文件所在的 r2，不是服务器上最新的 r3（`CS-A2-plain.log` 第 22–44 行）。这两条命令的客户端跟踪里 `socket()` 和 `connect()` 的调用都是 0 个：`svn status` 打开了 `wc`、`docs`、`src` 三个目录和 `README.md`、`src/main.c` 对应的两个 pristine 文件，`svn diff` 读了 pristine 的 `README.md`（46 字节）和工作文件（77 字节）、pristine 的 `main.c`（102 字节）和工作文件（121 字节）（`CS-A2-strace.log` 第 24–34 行、第 36–63 行）。资料里说这份副本的用途：

> Subversion does this by keeping private caches of pristine, unmodified versions of each versioned file inside its working copy administrative area (or prior to version 1.7, potentially multiple administrative areas). This allows Subversion to report—and revert—local modifications to those files without network access.

意思是：Subversion 在工作副本的管理区里，为每个受版本控制的文件保存一份私有的、未修改的原文缓存（1.7 之前可能分散在多个管理区）。这让它不联网就能报告并还原本地修改。
来源：Version Control with Subversion 1.7，第 2 章 Basic Work Cycle，https://svnbook.red-bean.com/en/1.7/svn.tour.cycle.html；存档 `S-57-svnbook-tour-cycle.txt` 第 50 行。

再看怎么选。下面是实验里依次做的四件事，工作副本里 `README.md` 和 `src/main.c` 都已改成 `M`。

| 第几步 | 命令 | 结果 | 证据 |
|---|---|---|---|
| 1 | `svn commit -m 'only readme' README.md` | `Sending README.md`，`Committed revision 4.`，退出码 0；`svn status` 里只剩 `M       src/main.c`；`svn log -v -r HEAD` 的改动路径只有 `M /trunk/README.md` | 第 62–77 行 |
| 2 | 看 `wc.db` 和 pristine | `README.md`：版本 2 变 4，校验和 `c27b932e..` 变 `54ae2acc..`，大小 46 变 77；`src/main.c` 不变：版本 2，大小 102；pristine 从 5 个变 6 个，新增 `54/54ae2acc….svn-base`（77 字节），旧的 `c2/c27b932e…`（46 字节）还在；服务器 `db/current` 3 变 4 | 第 79–94 行 |
| 3 | `svn commit -m 'then main'`（不带路径） | 提交的是 `src/main.c`，`Committed revision 5.`；`svn status` 无输出；pristine 共 7 个；`main.c` 版本 5，大小 121 | 第 99–131 行 |
| 4 | 再改两个文件，`svn changelist grp1 README.md`，再 `svn commit --changelist grp1` | 打印 `A [grp1] README.md`；`svn status` 把它单列在 `--- Changelist 'grp1':` 下；`ACTUAL_NODE` 多 1 行 `README.md | grp1 | 0 | 0`；提交只带走 `README.md`（r6），`src/main.c` 仍是 `M`；提交之后 `ACTUAL_NODE` 回到 0 行，pristine 共 8 个 | 第 175–242 行 |

第 1 步之后，同一个工作副本里 `README.md` 在 r4，`src/main.c` 还在 r2（第 82–83 行）；第 3 步之后是 r4 和 r5（第 118–119 行）。这是书里说的混合版本：

> One of the fundamental rules of Subversion is that a “push” action does not cause a “pull” nor vice versa.

意思是：Subversion 的一条基本规则是，推送动作不会引起拉取，反过来也不会。
来源：Version Control with Subversion 1.7，第 1 章 Version Control the Subversion Way，https://svnbook.red-bean.com/en/1.7/svn.basic.in-action.html；存档 `S-03-svnbook-in-action.txt` 第 115 行。

所以提交不会顺带把别的文件更新到最新，书里说每次提交之后工作副本里都是几种版本混在一起（§4.2 引过这一句）。

changelist 是什么，书里这样说：

> Changelists are basically arbitrary labels (currently at most one per file) applied to working copy files for the express purpose of associating multiple files together.

意思是：changelist 基本上就是贴在工作副本文件上的任意标签（目前每个文件最多一个），目的是把多个文件关联到一起。
来源：Version Control with Subversion 1.7，Changelists 一节，https://svnbook.red-bean.com/en/1.7/svn.advanced.changelists.html；存档 `S-18-svnbook-changelists.txt` 第 10 行。

实验里看到的和这句话吻合：标签存在 `wc.db` 的 `ACTUAL_NODE` 表的一行里，提交之后这一行被清掉（第 195–197、231 行）。

Git 一侧：选择是通过 index 做的。`git add README.md` 只把 `README.md` 的内容写成文件对象、在 index 里更新它的记录；`git commit` 从 index 里的全部记录生成目录对象和提交对象（第五篇 §4.2、§4.3.2）。所以 Git 里「选了什么」存在 index 的记录和对象库里的文件对象里，在 `git commit` 之前就已经落到磁盘上；第三篇 §6.4.2 把同一件事叫作「add 过的改动在两处」：index 一处，工作目录一处。

| 项 | Subversion | Git | 差在哪 |
|---|---|---|---|
| `status`、`diff` 比什么 | 工作文件对 pristine；`diff` 的基准是该文件所在的版本（r2） | 靠 index 记录里的大小和时间判断改没改（第三篇 §3.5） | 比较用的东西不同 |
| 选哪些进这次提交 | 命令行上的路径，或 `--changelist`；都不给就是所有 `M` | index 里有什么 | 选择在命令里，还是在 index 里 |
| 选择存在哪 | 路径只在这条命令里；changelist 标签在 `wc.db` 的 `ACTUAL_NODE` 一行 | index 记录和对象库里的文件对象 | 一个不落盘，一个落盘 |
| 从 `M` 到提交之间有没有别的状态 | 没有：`wc.db` 和 pristine 在这段时间不变（第 10、52 行） | 有：`git add` 之后是另一个状态（§4.2） | 有没有中间状态 |
| 提交一部分文件之后 | 不同文件在不同版本：`README.md` r4、`src/main.c` r2 | 这次实验没有对 Git 做同样的部分提交 | 没有做对照 |
| 提交一个文件里的一部分改动 | 没有测 | 没有测 | 两边都没有实验 |

我原先的预测是：没有暂存区，已跟踪文件的改动直接进下一次提交，`svn add` 只在工作副本数据库里登记新文件，`svn commit` 就是发给服务器。这几点和实测一致。

最后一行我要明说：「只提交同一个文件里的一部分改动」这件事，两边我都没有做实验，所以我不写哪一边能做、哪一边不能。

书里有没有「没有暂存区」这样的话：我查了书 1.7 的 Basic Work Cycle、`svn commit` 和 `svn add` 的参考页、设计文档，没有找到这几个字，也没有找到把它和暂存区做对比的话。书里讲 `svn add` 的是前面引过的那句「下次提交时才上传」，讲 `svn commit` 的是：

> The svn commit command sends all of your changes to the repository.

意思是：`svn commit` 命令把你的全部改动发送到仓库。
来源：Version Control with Subversion 1.7，第 2 章 Basic Work Cycle，https://svnbook.red-bean.com/en/1.7/svn.tour.cycle.html；存档 `S-57-svnbook-tour-cycle.txt` 第 365 行。

所以「Subversion 没有暂存区」是我对实验的概括：从 `M` 到提交之间，`wc.db` 和 pristine 没有变化；不是书里的原话。

这个差别从哪条硬条件来：Git 的 index 同时存着每个文件的大小和时间，让 `status` 不用读内容，这对应 C8·文件上万操作频繁（第三篇 §3.5）；提交之前先在本机把「这次要提交什么」攒成一份，这对应 C3·一次改动跨多个文件。Subversion 的提交是直接发给服务器的，选择只需要在发送的那一刻给出，不需要在本机另存一份，所以没有这一层。各自付出的代价是：Git 的使用者要多懂一层（index 和工作目录两处都可能有改动，第三篇 §6.4.2）；Subversion 的工作副本里每个文件的版本号可以不同，提交三次之后，被跟踪的 5 个文件对应 8 个 pristine 文件，旧的没有被删（`CS-A2-plain.log` 第 10、231–241 行）。

### §4.5 一个版本文件里有什么

结论：Subversion 的一个版本文件只装这一次提交改了的东西：被改文件的数据块，加上从这个文件一路到根目录每一层的目录节点记录；没变的文件和目录只在记录里指向旧版本。一个 200000 字节的文件，第一次提交时版本文件是 21288 字节，改一行之后的版本文件是 852 字节，改回原样之后是 769 字节，而且这 769 字节里没有这个文件的数据块。Git 在 `git gc` 之前，两个不同内容的版本各存一份完整的压缩对象（10581 和 10589 字节），改回原样的那次提交只新增一个提交对象；`git gc` 之后，第二个版本在包里是一个 38 字节的差异。

做的是同一件事：提交一个 200000 字节的文本文件（4000 行，每行 50 字节），再把第 2000 行改成另一串同样长度的字符，再改回去。Subversion 一侧是 r4、r5、r6，文件放在 `trunk/big.txt`；Git 一侧是三次提交，下面叫 G1、G2、G3（日志里记作 C1、C2、C3，和硬条件的编号无关），文件放在仓库根目录。两边内容相同：第一版的 SHA-1 都是 `f6b9ce65…`，Git 里它的对象名是 `a0b798e`（`CS-A3-svn.log` 第 211–214 行，`CS-A3-git.log` 第 3–6 行）。

先看先前的 r2 和 r3。版本文件是文本加少量二进制，用 `cat -v` 就能读到文件内容。r2 的 2185 字节（`CS-A3-svn.log` 第 4 行）里有四个以 `DELTA` 开头、以 `ENDREP` 结尾的块，能读到 `# demo` 和 `#include "util.h"` 这样的原文（第 6–30 行）；每个块后面是节点记录，有 `id:`、`type:`、`count:`、`text:`、`cpath:`、`copyroot:` 几行，`cpath` 是路径（第 31–57 行）。r3 的 1119 字节（第 109 行）里能直接读到 `guide.md` 的 44 字节正文（第 111–116 行），然后是 `docs`、`trunk`、根三个目录节点，末尾是两行变更记录 `add-dir` 和 `add-file`，再后面是 `L2P-INDEX`、`P2L-INDEX` 两块二进制（第 117–174 行）。这些记录名称的含义和两块索引的含义，我没有查到文档出处，这里只记它们存在。

r3 之后用 `svnlook tree --show-ids` 看节点：`docs` 和 `guide.md` 的编号带 `r3`，而 `README.md` 是 `<1-2.0.r2/7>`、`src` 是 `<3-2.0.r2/12>`，没变的节点仍指向 r2 里的记录（`CS-A3-svn.log` 第 183–194 行）。书里这样说提交的做法：

> In fact, this feature is the basis of how commits work in Subversion: each revision is a “cheap copy” of the previous revision, with a few items lazily changed within.

意思是：这个特性实际上是 Subversion 提交的工作基础：每个版本是前一个版本的「廉价复制」，里面只有少数几项被惰性地改动。
来源：Version Control with Subversion 1.7，第 4 章 Using Branches，https://svnbook.red-bean.com/en/1.7/svn.branchmerge.using.html；存档 `S-05-svnbook-using-branches.txt` 第 28 行。

在 Git 里，提交 B 同样只新增 4 个对象，其余 7 个整个共用（第五篇 §4.1）。

再看 200 KB 的文件。下表是两边逐次提交的数字。

| 提交 | Subversion：版本文件字节 | Subversion：其中 `big.txt` 的数据块 | Git：新增的松散对象（磁盘字节） | `git gc` 之后 Git 里这份数据 |
|---|---|---|---|---|
| r4 / G1：加入 | 21288 | 20481 字节，展开后 200000 | blob `a0b798e` 10581，tree 144，commit 157 | 包里 10262 字节，不是差异 |
| r5 / G2：改一行 | 852 | 56 字节，基是 r4 的那份 | blob `f3c96eb` 10589，tree 144，commit 160 | 包里 38 字节，深度 1，基是 `a0b798e` |
| r6 / G3：改回 | 769 | 没有新的数据块，记录指向 r4 的那份 | 只新增 commit 152；tree、blob 已存在，没有再写 | blob 还是同一个 `a0b798e` |

证据：版本文件字节在 `CS-A3-svn.log` 第 223、275、336 行，汇总在第 395–402 行；r5 的数据块头是 `DELTA 4 3 20481`（以 r4 的那份为基），`text:` 记录里的大小是 56（第 277–283 行）；r6 的 `text:` 记录是 `text: 4 3 20481 200000 …`，前面没有 `DELTA` 块（第 338–344 行）；Git 一侧在 `CS-A3-git.log` 第 13–26 行，`git gc` 之后的清单在第 66–88 行。r4 的 21288 字节里，数据块占 20481，其余 807 字节是数据块之外的内容（减法是我做的），我没有逐项看。

![三个版本的版本文件大小，以及 r4 和 r6 的内容校验](pics/06-shot-svn-revsizes.svg)

从图上看：r4、r5、r6 的版本文件是 21288、852、769 字节；`svn cat` 取出的 r4 和 r6 的 SHA-1 都是 `f6b9ce65…`，r5 是 `dde6770d…`，和本地原文件相同。

![Git 的三次提交：每次新增哪些松散对象，磁盘上多大](pics/06-shot-git-loose.svg)

从图上看：G1 和 G2 各新增一个约 10.5 KB 的 blob、一个 144 字节的 tree 和一个提交对象；G3 只新增一个 152 字节的提交对象，tree 是 `f74225f`、blob 是 `a0b798e`，和 G1 的相同。

r5 的版本文件里除了 56 字节的数据块，只多了 `big.txt`、`trunk`、根三个节点记录（第 279–305 行）；r6 同样是这三个节点记录加一行变更记录 `modify-file`（第 338–366 行）。文件放在 `trunk` 下，所以多出 `trunk` 和根两层目录节点；Git 一侧文件放在仓库根，只多一个目录对象。这是两边实验布置的不同，不是两个系统的区别。我原先猜版本文件只含这次提交改的文件数据和路径上的目录节点，实测一致：r5、r6 都只多出 `big.txt`、`trunk`、根三个节点记录。

为什么差异能存成 56 字节，资料里有这样一句：

> In contrast to the BDB back end, the contents of recent revision of files are stored as deltas against earlier revisions, instead of the other way around.  This is less efficient for common-case checkouts, [...]

意思是：和 BDB 后端相反，文件较新版本的内容存成相对较早版本的差异，而不是反过来。这对常见的检出效率较低，[后面接着说它更简单、更稳健]。
来源：Subversion 源码树 subversion/libsvn_fs_fs/structure（trunk），https://raw.githubusercontent.com/apache/subversion/trunk/subversion/libsvn_fs_fs/structure；存档 `S-25-fsfs-structure.txt` 第 14–17 行。

差异的基怎么选，另一份设计说明里有一句：

> Because we flip the rightmost '1' bit each time we pick a delta base, at most lg(N) deltas are necessary to reconstruct revision N of a file.

意思是：因为每次选差异的基都翻转最右边的一个 1，所以重建文件的第 N 个版本最多需要 lg(N) 个差异。
来源：Subversion 源码树 notes/skip-deltas（trunk），https://raw.githubusercontent.com/apache/subversion/trunk/notes/skip-deltas；存档 `S-51-notes-skip-deltas.txt` 第 56–58 行。

这个选基规则我没有在实验里验证：实验里 r5 的基是 r4（`DELTA 4 3 20481`），只有两个版本，看不出规则。

r6 为什么没有数据块：它的 `text:` 记录指向 r4 的偏移 3、20481 字节，并且 `rep-cache.db` 在 r6 之后仍是 7 行，没有新增（`CS-A3-svn.log` 第 376–385 行）。资料里对这个文件的说法是：

> The database has a single table, which stores the sha1 hash text as the primary key, mapped to the representation revision, offset, size and expanded size.  This file is only consulted during writes and never during reads.

意思是：这个数据库只有一张表，以 SHA-1 文本为主键，对应到数据表示所在的版本、偏移、大小和展开后的大小；这个文件只在写入时查，读取时从不查。
来源：Subversion 源码树 subversion/libsvn_fs_fs/structure（trunk），https://raw.githubusercontent.com/apache/subversion/trunk/subversion/libsvn_fs_fs/structure；存档 `S-25-fsfs-structure.txt` 第 119–122 行。

实验里的 `rep_cache` 表每行是 `hash|revision|offset|size|expanded_size`，如 `f6b9ce65…|4|3|20481|200000`，哈希就是文件内容的 SHA-1，和 pristine 的文件名一样（第 196–203、376–385 行）。r6 的记录和 `rep_cache` 表里这一行的数对得上；「r6 是靠这张表认出内容相同」是我把 `text:` 行的数字和表里的行对照出来的解读，资料只说这张表在写入时被查。

Git 一侧，G3 为什么没有新的 blob：写对象之前先检查同名对象是否已经存在，已存在就不写（第五篇 §8 的表里 `odb_freshen_object` 一行，第五篇 §4.2.3）；名字就是内容算出的哈希，所以不需要另一张表。`git gc` 把 18 个松散对象打成一个包（`.pack` 11906 字节、`.idx` 1576 字节、`.rev` 124 字节），`.git` 从 51278 字节变成 43580 字节（`CS-A3-git.log` 第 34–65 行）；包里 `f3c96eb` 的内容长度是 61、在包里占 38 字节、深度 1、基对象是 `a0b798e`（第 83 行）。这是第三篇 §8.2 在另一个仓库里看到的同一件事：差异在打包时才产生。

Subversion 另有一种打包：把一个满了的分片里的版本文件接成一个文件。

> The packing process concatenates all the revision files in each full shard to create a pack file.  The original shard is removed, and reads are redirected to the pack file.

意思是：打包的过程把每个满分片里的所有版本文件连接成一个包文件，原来的分片被删除，读取转向包文件。
来源：Subversion 源码树 subversion/libsvn_fs_fs/structure（trunk），https://raw.githubusercontent.com/apache/subversion/trunk/subversion/libsvn_fs_fs/structure；存档 `S-25-fsfs-structure.txt` 第 319–322 行。

实验里做了两次。7 个版本（r0 到 r6）的仓库执行 `svnadmin pack`，没有输出，`db/revs/0` 里仍是 0 到 6 七个文件，前后相同。1001 个版本（r0 到 r1000）的仓库，分片大小是 1000（`db/format` 里的 `layout sharded 1000`），r0 到 r999 是一个满了的分片：打包前 `db/revs/0` 里有 1000 个文件，合计 522807 字节，最大的 6797 字节，r500 是 481 字节；`svnadmin pack` 打印 `Packing revisions in shard 0...done.`；之后 `db/revs/` 下是 `0.pack`（里面一个文件 `pack`，421052 字节）和 `1`，目录 `db/revs/0` 不存在，`db/revprops/0.pack/` 里有 `1.0`、`128.0` 等 8 个文件和一个 `manifest`，`db/min-unpacked-rev` 变成 1000，`svnadmin verify -q` 无输出，`svn log -q -r 499:501` 照常列出（`CS-A3-pack.log` 第 1–62 行）。合计从 522807 变成 421052，少了 101755 字节（减法是我做的），为什么少了，我没有查。

两边并排：

| 项 | Subversion | Git | 差在哪 |
|---|---|---|---|
| 存储单位 | 一个版本一个文件，内含这次改动的数据块、节点记录和变更记录 | 一个对象一个文件，按内容命名：文件对象、目录对象、提交对象各一个 | 按提交分，还是按对象分 |
| 没变的部分 | 记录里指向旧版本的节点和数据（r3 里 `README.md` 仍指向 r2） | 目录对象里指向已有对象的名字（第五篇 §4.1） | 都不复制 |
| 什么时候做差异 | 提交时：r5 的数据块头是 `DELTA 4 3 20481` | 打包时：`git gc` 之后 `f3c96eb` 才变成 38 字节的差异；之前是完整的 10589 字节 | 提交时，还是打包时 |
| 怎么认出相同内容 | `rep-cache.db`：按内容的 SHA-1 查，只在写入时查 | 对象的名字就是内容的哈希，写前看这个名字的文件在不在 | 多一张表，还是不需要表 |
| 打包 | `svnadmin pack`：满 1000 个版本的分片接成一个文件，不改文件内容 | `git gc`：对象打成包，同时产生差异 | 一个只合并文件，一个同时做差异 |
| 能不能直接读 | 版本文件里的原文和记录用 `cat -v` 就能读到 | 对象文件是压缩后的（磁盘字节 10581 对内容 200000）；读要解压（第五篇 §3.8） | 明文，还是压缩 |

这个差别从哪条硬条件来：两边都回应 C1·相邻版本大多相同：同一个文件改一行，不再把整份内容原样存第二遍。Subversion 把「只存改动」放在提交的时候做，所以 r5 的版本文件只有 852 字节；代价是读较新的版本要沿着差异找基，资料说这对常见的检出效率较低，并说选基的规则让重建第 N 个版本最多用 lg(N) 个差异（上面两条引文）。Git 在提交时不做差异，每个新内容各存一份完整的压缩对象，读哪个版本都是读一个对象；代价是在 `git gc` 之前，改一行的 200000 字节文件要多存 10589 字节。另外，Subversion 的版本文件按提交分，Git 的对象按内容分，所以 G3 那样「改回去」的情形，Git 只需新增一个提交对象，Subversion 仍要写一个 769 字节的版本文件，里面有三个节点记录。

## §5 版本叫什么名字：服务器发的整数和按内容算的哈希

结论：Subversion 的版本号是服务器发的整数，整个仓库一个计数器，每接受一次提交加 1，所以主干自己的历史里会有缺口。号码第一次出现在服务器写 `db/current` 的临时文件里，之后才出现在发给客户端的回复里。Git 的名字是本机对内容算出来的哈希，不问任何别的机器；两份独立的仓库只要步骤和时间相同，名字就相同。

### §5.1 Subversion 的版本号

结论：一台服务器上只有一个版本号序列，主干和分支的提交共用它。所以 `svn log` 只看主干时，号码是 r8、r7、r3、r2、r1，中间缺 r4、r5、r6；看分支时，列表从分支上最新的提交一直排到分支建出之前主干的历史。

做的是同一件事：建仓库、提交 A 和 B、从主干建一个分支 `topic`、在分支上提交两次（T1、T2）、在主干上提交两次（M1、M2）。Subversion 一侧得到的号码是：r1 建目录布局，r2 是 A，r3 是 B，r4 是建分支，r5、r6 是 T1、T2，r7、r8 是 M1、M2（`CS-A4-plain.log` 第 2–19 行）。

![svn log 看全仓库、只看主干、只看分支：三个列表的版本号](pics/06-shot-svn-log-gaps.svg)

从图上看：只看主干的列表是 r8、r7、r3、r2、r1，没有 r4、r5、r6；只看 `branches/topic` 的列表是 r6、r5、r4、r3、r2、r1，其中 r3、r2、r1 是建分支之前主干的历史。r4 的内容不在这张图里：`svn log -v -r 4 ^/` 打印 `A /branches/topic (from /trunk:3)`，日志信息是 `branch topic`（第 52–59 行）。

书里对版本号的说法有两处。第一处讲号码怎么来：

> Each time the repository accepts a commit, this creates a new state of the filesystem tree, called a revision. Each revision is assigned a unique natural number, one greater than the number assigned to the previous revision.

意思是：每次仓库接受一次提交，就产生文件系统树的一个新状态，叫做一个版本；每个版本分到一个唯一的自然数，比前一个版本的号大 1。
来源：Version Control with Subversion 1.7，第 1 章 Version Control the Subversion Way，https://svnbook.red-bean.com/en/1.7/svn.basic.in-action.html；存档 `S-03-svnbook-in-action.txt` 第 13 行。

第二处讲号码属于谁：

> Unlike most version control systems, Subversion's revision numbers apply to the entire repository tree, not individual files. Each revision number selects an entire tree, a particular state of the repository after some committed change.

意思是：和多数版本控制系统不同，Subversion 的版本号属于整棵仓库树，不属于单个文件；每个版本号选中一整棵树，也就是某次提交之后仓库的一个状态。
来源：Version Control with Subversion 1.7，第 1 章 Version Control the Subversion Way，https://svnbook.red-bean.com/en/1.7/svn.basic.in-action.html；存档 `S-03-svnbook-in-action.txt` 第 17 行。

两处合起来就能解释上面的缺口：分支上的两次提交也各领了一个号，所以主干的 r3 后面直接是 r7。我原先猜整个仓库一个递增整数、分支上的提交也占号、主干自己的历史有缺口，实测一致。

### §5.2 号码是谁定的

结论：号码由服务器定，客户端提交时只告诉服务器自己的基础版本。在服务器上写的顺序里，新号码先出现在 `db/revs/0/9` 这个文件名和 `db/current` 的临时文件里，之后才出现在发给客户端的 94 字节回复里。两个工作副本交替提交，号码就是服务器当前最大号加 1，和是哪个工作副本无关；提交的文件如果在服务器上已经被别人改过，提交被拒绝。

做的是同一件事：两个人各用一个工作副本，轮流提交。起点是 r8，两个工作副本都停在 r8（`CS-A4-plain.log` 第 137–153 行）。

| 第几步 | 谁、做什么 | 输出 | 服务器 `db/current` |
|---|---|---|---|
| 1 | wc1 改 `docs/guide.md`，提交 | `Committed revision 9.` | 9 |
| 2 | wc2（没有更新，停在 r8）改 `src/util.c`，提交 | `Committed revision 10.` | 10 |
| 3 | wc1（没有更新）改 `src/util.h`，提交；提交前 `svn status -u` 显示 `*  8  src/util.c`，对照版本是 10 | `Committed revision 11.` | 11 |
| 4 | wc2 改 `README.md`，提交 | `Committed revision 12.` | 12 |
| 5 | wc1 再改 `src/util.h`，提交 | `Committed revision 13.` | 13 |

证据：`CS-A4-plain.log` 第 141–194 行；`svn log -v -r 9:HEAD ^/` 显示 r9 到 r13 各自的改动（第 207–238 行）。

号码出现的先后，用另一次提交（r9）的服务器和客户端的系统调用来看。这次服务器放在 `strace -s 300` 下，每条写套接字的记录只保留前 300 个字符。

| 时间 | 谁 | 事件 | 证据 |
|---|---|---|---|
| +0.108 | 客户端 | 往套接字写一串指令：`( open-root … ) ( open-file ( 8:guide.md 2:d0 2:c1 ( 8 ) ) ) …`；日志取到的前 300 个字符里，只出现基础版本号 `8` | 第 32 行 |
| +0.110 | 服务器 | 写临时文件 `db/svn-xPrPkK`，内容 `"9\n"`，`fdatasync`；+0.113 改名成 `db/txn-current` | 第 11–13 行 |
| +0.141 | 服务器 | `renameat txn-protorevs/8-8.rev → db/revs/0/9` | 第 14 行 |
| +0.142 | 服务器 | 写临时文件 `db/svn-9FSjWI`，内容 `"9\n"`，`fdatasync`；+0.143 改名成 `db/current` | 第 15–17 行 |
| +0.146 | 服务器 | 往套接字写 94 字节：`( success ( ) ) ( success ( ( ) 0: ) ) ( 9 ( 27:2026-11-22T16:01:47.752733Z ) ( 3:lab ) ( ) )` | 第 21 行 |
| +0.108 起阻塞 | 客户端 | 读套接字，得到同样的 94 字节，里面是 `( 9 …` | 第 25 行 |
| +0.147 | 客户端 | 往标准输出写 `Committed revision 9.` | 第 36 行 |

![r9 这次提交里新号码 9 出现的先后：服务器的文件和套接字，客户端的输出](pics/06-shot-svn-number-order.svg)

从图上看：`revs/0/9` 的改名在 +0.141，`db/current` 的临时文件写入 `9` 在 +0.142，写给客户端的回复里的 `( 9 …` 在 +0.146。客户端打印 `Committed revision 9.` 在 +0.147，那一行不在这张图里，见上表最后一行。

第一行 `+0.110` 写进 `txn-current` 的 `9` 是事务计数，不是版本号；这一次碰巧两个数相同，我没有去查两个计数之间的关系（失败的提交是否消耗事务号，我也没有看 `txn-current`）。客户端写出的数据只有前 300 个字符在日志里，我只能说前 300 个字符里没有出现新号码，不能说全部数据里没有。

过期的工作副本提交时：wc1 没有更新，`README.md` 在服务器上已被 wc2 在 r12 改过；`svn status -u` 在这个文件前显示 `*`，wc1 也改了 `README.md` 之后提交，得到 `svn: E160028: Commit failed (details follow):` 和 `svn: E160028: File '/trunk/README.md' is out of date`，退出码 1，服务器 `db/current` 仍是 13，工作副本里 `svn status` 仍是 `M       README.md`。

![wc1 提交一个在服务器上已被别人改过的文件：被拒绝，号码不变](pics/06-shot-svn-out-of-date.svg)

从图上看：`svn status -u` 的最后一行是 `Status against revision:     13`；提交打印 `Transmitting file data .done` 之后紧跟两行 `E160028`，退出码是 1；`db/current` 仍是 13；`svn status` 里 `README.md` 还是 `M`。

对 `src/util.c` 做同样的事（服务器上 wc2 在 r10 改过它，wc1 里是旧版本），结果相同（第 261–272 行）。而第 3 步里 wc1 没有更新就提交 `src/util.h` 是成功的，因为服务器上没有别人改过这个文件。也就是说，被拒绝的条件是「这个文件在服务器上有比我手里更新的版本」，不是「我的整个工作副本不是最新」。

两台独立服务器的比较：两台各自从头做同样的步骤，去掉日期之后，`svn log -q` 的版本号和作者逐行相同，`diff` 退出码 0；完整输出只有端口一行不同（`CS-A4-plain.log` 第 125–133 行）。两台的仓库 UUID 相同，都是 `5a9b1c2d-0000-4000-8000-0000000c0de1`。这是实验的建仓脚本在每个新仓库上执行了 `svnadmin setuuid` 的结果，不是 Subversion 自己的行为；直接用 `svnadmin create` 建两个仓库，`svnlook uuid` 的结果不同（日志只写了「不同」，没有记下 UUID 的值，第 134–136 行）。我原先预测两个独立仓库号码相同、UUID 不同，号码部分和实测一致，UUID 部分对 Subversion 自己的行为成立，对这两台服务器不成立，原因在建仓脚本。

### §5.3 Git 的名字

结论：Git 的提交名是对提交对象的内容（树的名字、父提交、作者、提交者、时间、说明）算出的哈希，在本机计算，不需要服务器。在两个独立目录里各建一遍同样的历史，提交时间固定时，6 个提交的名字逐个相同。提交时间不固定时，同样的步骤得到不同的名字。

做的是同一件事：在两个独立目录里各建一遍和上一节相同的历史（A、B，topic 上 T1、T2，main 上 M1、M2）。两个仓库的 `git log --all` 完全相同，`diff` 退出码 0：T2 是 `8b654868…`，T1 是 `06dd411c…`，M2 是 `4f4995a6…`，M1 是 `cc94b12d…`，B 是 `b9453209…`，A 是 `1fc4a4e3…`；`git rev-list --count --all` 是 6，main 和 topic 各是 4（`CS-A4-git.log` 第 3–8、14–19、24–25、34–37 行）。

这些名字是在本机算出来的：对象写入前先拼出「类型 长度」的头，对头加内容算哈希，哈希就是名字（第五篇 §4.2.3）；一个 104 行的小程序不调用 Git，按同样的办法算，得到的提交名和 Git 自己提交的相同（第五篇 §4.5）。文件对象的名字只由内容决定，文件名和时间不进名字（第三篇 §12.3）；提交对象里有父提交和提交者时间，所以同样的内容换了父提交或时间，名字就变（第三篇 §12.3 的第三条证据）。实验里也看到了：另一组实验的 `git merge` 没有固定时间，两次运行的合并提交名不同，一次是 `07c9e82`，一次是 `dc0a576`（`CS-A5-git.log` 第 79 行，`CS-A5-git-run2.log` 第 79 行）。所以「两份独立仓库名字相同」要加上条件：内容、父提交、作者和时间都相同。

这对应 C6·版本名没人发号：没有中心就没有全局计数器，名字只能由各人手里的内容算出来（第五篇 §8 的表）。

### §5.4 对照

结论：Subversion 的号码告诉你「这是这台服务器接受的第几个提交」，靠服务器排先后；Git 的名字告诉你「这个提交的内容和来历是什么」，不需要任何别的机器，但看名字看不出先后。两个人各自提交时，Subversion 由服务器排先后并拒绝基于旧文件的提交，Git 两边都能在本机成功、分叉留到之后处理。

两边并排：

| 项 | Subversion | Git | 差在哪 |
|---|---|---|---|
| 谁给版本起名 | 服务器：`db/current` 加 1（`CS-A4-strace.log` 第 15–17 行） | 提交的人，在本机对内容算哈希（第五篇 §4.2.3） | 一个靠服务器，一个靠内容 |
| 名字告诉你什么 | 在这台服务器上是第几个被接受的提交；主干自己的列表有缺口（r8 r7 r3 r2 r1） | 内容和来历：换父提交或时间名字就变（第三篇 §12.3） | 顺序，还是内容 |
| 两个人不联系任何人，能不能各自建新版本 | 不能：提交要连服务器（`CS-A5-svn.log` 第 60–66 行，没有服务器时 `svn commit` 报 E170013，退出码 1） | 能：`add`、`commit`、`branch` 等命令只读写本机（第五篇 §4.2、§4.3） | 提交要不要连网 |
| 两个人「同时」提交 | 服务器排先后，各得一个号（r10、r11）；被提交的文件如果服务器上已有更新的版本，拒绝（E160028） | 两边各自在本机提交都成功；分叉之后用 merge 或 rebase 接起来（第三篇 §7，第五篇 §6）；push 被对方拒绝的情形我没有做实验 | 排序在提交时，还是在合并时 |
| 整数给你什么 | 能比大小；`r4` 能直接说出口；`svn log -r 9:HEAD` 这样按范围取 | 名字不能比先后；缩写 7 个字符（第五篇 §2.2） | 排序和短名 |
| 哈希给你什么 | 没有：号码和内容无关 | 同样内容同样名字；名字不依赖服务器，可以离线算（第五篇 §4.5） | 名字能不能脱离服务器 |
| 两份独立仓库，步骤相同，名字相同吗 | 号码相同（r1 到 r8，`diff` 退出码 0）；UUID 因建仓脚本固定而相同，自然情况下不同 | 提交时间固定时相同；不固定时不同（`CS-A5-git.log` 第 79 行与 run2 第 79 行） | 号码只取决于步骤，名字还取决于内容和时间 |

这个差别从哪条硬条件来：Subversion 有一台所有人都连得上的服务器，不受 C4·没有人人可写的服务器 约束，所以也不面对 C6·版本名没人发号：服务器一个计数器就能发号，号码短、能比大小。付出的代价是提交必须连服务器，没有服务器时 `svn commit` 直接失败（`CS-A5-svn.log` 第 60–66 行），而且分支上的提交也占主干的号，主干的列表有缺口。Git 没有这样的机器，面对 C6·版本名没人发号，只能由每个人按内容算名字；这对应 C5·历史必然分叉：两个人各自提交，名字不会撞，之后再合并。付出的代价是名字长、看不出先后，要知道先后必须沿父提交往上找。

## §6 建分支：服务器上的一次目录复制，和本地的一个 41 字节文件

结论：在 Subversion 里建分支是对服务器提交一次 `svn copy`，仓库得到一个新版本，这个版本只记录「新目录从旧目录的哪个版本复制而来」；在 Git 里建分支是在本地写一个 41 字节的分支文件。两边的开销都没有随文件数增长：Subversion 的新版本文件在 100、1000、5000 个文件时是 750、755、761 字节，Git 的系统调用在三个规模下都是 231 次。差别在分支放在哪里：Subversion 的分支在服务器的目录树里，建出来就是一个全局版本；Git 的分支在本机的引用里，不产生新的提交。

这一节对应读者最初问的「怎么快速建分支」。两边用同一个小项目、同样的文件内容（`FACTS-cmp-setup.md` 第 4 节核对过两边的内容逐字节相同），从同一个起点建一个叫 `feature` 的分支。Subversion 的起点是 r1 建好 `trunk`、`branches`、`tags` 三个目录，r2 是第一次提交，r3 是第二次提交，工作副本（working copy）在主干（trunk）上；Git 一侧是 main 上同样的两个提交。

### §6.1 Subversion 里分支是什么

结论：Subversion 里没有分支这种东西，只有 `svn copy` 复制出来的目录。书里明说内部没有分支的概念，复制是服务器上的一次廉价复制（cheap copy），设计目标是建分支花固定的时间和空间。所以后面实测的「分支」就是 `^/branches/feature` 这个目录。

先看 Subversion 自己的说法。第一条是书里对分支的定义：

> Subversion has no internal concept of a branch—it knows only how to make copies. When you copy a directory, the resultant directory is only a “branch” because you attach that meaning to it.

意思是：Subversion 内部没有分支的概念，它只知道怎么复制。复制出来的目录之所以是「分支」，是因为你给了它这个含义。
来源：Version Control with Subversion 1.7，第 4 章 Using Branches，https://svnbook.red-bean.com/en/1.7/svn.branchmerge.using.html；存档 `S-05-svnbook-using-branches.txt` 第 92 行。

第二条说复制在服务器上是怎么做的：

> Subversion doesn't actually duplicate any data. Instead, it creates a new directory entry that points to an existing tree. If you're an experienced Unix user, you'll recognize this as the same concept behind a hard link.

意思是：Subversion 实际上不复制任何数据，只新建一个指向已有树的目录项。熟悉 Unix 的人会认出这和硬链接是同一个概念。
来源：Version Control with Subversion 1.7，第 4 章 Using Branches，https://svnbook.red-bean.com/en/1.7/svn.branchmerge.using.html；存档 `S-05-svnbook-using-branches.txt` 第 27 行。

第三条是 Subversion 设计文档里写下的目标：

> Tagging and branching are constant-time and constant-space.

意思是：打标签和建分支都是常数时间、常数空间。
来源：Subversion 源码树 notes/subversion-design.html（页首写明最后一次大更新是 2002 年 10 月），https://svn.apache.org/repos/asf/subversion/trunk/notes/subversion-design.html；存档 `U-08-notes-subversion-design.txt` 第 129–130 行。

三条放在一起，设计目标在先：一开始就要求建分支的开销不随项目变大。做法是把分支做成目录，用复制来建。这对应 C5·历史必然分叉：历史会分成两条，两条都要能各自往前走，Subversion 的回答是给每条一个目录。另一方面，Subversion 有一台大家都连得上的服务器，C4·没有人人可写的服务器不约束它：分支目录建在这台服务器里，别人立刻就能读到。

### §6.2 `svn copy ^/trunk ^/branches/feature` 做了什么

结论：这条命令在客户端只读了工作副本的数据库，一个字节也没写；它通过网络发出 879 字节、收到 840 字节，服务器建一个事务，把一个 759 字节的版本文件改名放进 `db/revs/0/4`，再写 106 字节的 revprops 文件和更新 `db/current`。新版本文件里有 `copyfrom: 3 /trunk`，没有任何文件内容。工作副本前后没有任何差别。

做同一件事：从 r3 的主干建出分支。起点是仓库 r3，工作副本在主干上，`^/` 是仓库根的写法，要靠工作副本来解析。命令是 `svn copy ^/trunk ^/branches/feature -m 'branch feature'`，两边都是 URL。书里对 URL 到 URL 的复制是这样写的：

> Complete server-side copy. This is usually used to branch and tag.

意思是：完整的服务端复制，通常用于建分支和打标签。
来源：Version Control with Subversion 1.7，svn copy 参考页，https://svnbook.red-bean.com/en/1.7/svn.ref.svn.c.copy.html；存档 `S-14-svnbook-ref-copy.txt` 第 20 行。

下面是 Subversion 一侧各步的读写（普通运行见 `CB-B1-plain-run1.log`，系统调用见 `CB-B1-strace.log`，客户端和服务器同时用 strace 跟踪）。

| 步 | 谁做的 | 读写了什么 | 证据 |
|---|---|---|---|
| 1 | 客户端 | 用读写方式打开 `.svn/wc.db`，读 12 次共 32916 字节，没有任何写；连接服务器的 3713 端口 | `CB-B1-strace.log` 第 12–14 行、第 58–60 行、第 74 行 |
| 2 | 客户端和服务器之间 | TCP 上客户端发 12 次共 879 字节，收 13 次共 840 字节 | `CB-B1-strace.log` 第 52 行、第 57 行 |
| 3 | 服务器 | 读 `format`、`db/fs-type`、`db/format`、`db/uuid`、`db/fsfs.conf`（10835 字节）、`conf/svnserve.conf`、`conf/passwd`；再读 `db/current` 和 `db/revs/0/0` 到 `0/3`（读的是旧版本里目录节点的记录） | `CB-B1-strace.log` 第 83–120 行 |
| 4 | 服务器 | 建事务目录 `db/transactions/3-3.txn/`，里面写 `node.*`、`changes`、`next-ids`、`props` 等小文件 | `CB-B1-strace.log` 第 158–227 行（逐条列表只列到第 150 条事件，其余在汇总里） |
| 5 | 服务器 | 把 `db/txn-protorevs/3-3.rev`（759 字节）改名成 `db/revs/0/4`；写 `db/revprops/0/4`（106 字节）；写 `db/svn-<随机>` 再改名成 `db/current`；事务目录最后删掉 | `CB-B1-strace.log` 第 250–252 行、第 357–358 行、第 349 行 |
| 6 | 服务器 | 合计打开文件 106 次（41 个不同路径），新建 21 个文件（含临时文件），unlink 14 个，改名 7 次 | `CB-B1-strace.log` 第 280 行、第 312 行、第 334 行、第 351 行 |

命令的输出是两行：`Committing transaction...` 和 `Committed revision 4.`，退出码 0（`CB-B1-plain-run1.log` 第 33–36 行）。

![建分支的命令输出：Committed revision 4，svn log -v 显示 A /branches/feature (from /trunk:3)](pics/06-shot-branch-copy.svg)

从图上看：命令提交了 r4；`svn log -v` 对 r4 只列出一行改动 `A /branches/feature (from /trunk:3)`，后面的 `from /trunk:3` 是复制来源的路径和版本号。

新版本文件 `db/revs/0/4` 的文本部分在下图里。

![db/revs/0/4 的文本部分：copyfrom: 3 /trunk](pics/06-shot-branch-revfile.svg)

从图上看：第 8 行写着 `cpath: /branches/feature`，第 9 行写着 `copyfrom: 3 /trunk`。文件后面还有 `/branches` 和根目录的新节点、一条变更记录 `add-dir ... /branches/feature` 加 `3 /trunk`，最后是两段二进制索引（`CB-B1-plain-run1.log` 第 84–118 行）。整个文件里没有出现主干下任何文件的内容。`copyfrom: 3 /trunk` 和 `svn log -v` 里 `from /trunk:3` 是同一对数。这几个字段在文档里的说明，以及 5000 个文件时这个文件里是什么，见 §6.3.1。

客户端一侧的读写汇总在下图。

![svn copy 的客户端系统调用汇总：只读 wc.db，没有写任何文件](pics/06-shot-branch-client.svg)

从图上看：客户端写过的文件是 0 个（第 8 行），唯一打开的文件是工作副本里的 `.svn/wc.db`，成功打开 1 次。原始 strace 里对工作副本的 write、pwrite64、rename、unlink、mkdir 一共 0 条（`CB-B1-strace.log` 第 74 行）。

服务器一侧写过的文件在下图。

![svn copy 的服务器系统调用汇总：写 txn-protorevs/3-3.rev 共 759 字节、revprops/0/4 共 106 字节](pics/06-shot-branch-server-written.svg)

从图上看：服务器写了 18 个文件，其中 `db/txn-protorevs/3-3.rev` 的 12 次写共 759 字节（第 17 行），`db/revprops/0/4` 106 字节（第 19 行），其余是事务目录里的几十字节的小文件和两个 2 字节的 `db/svn-...` 文件。TCP 合计服务器发 1047 字节、收 879 字节（第 1 行）；比客户端的 840 字节多出的 207 字节是脚本等端口时探测连接收到的问候，不属于这条命令（`FACTS-cmp-branch.md` 第 7 节；`CB-B1-strace.log` 第 80 行）。

工作副本和仓库前后的对照（`CB-B1-plain-run1.log`）：工作副本里 `svn info --show-item revision` 前后都是 1，`svn status` 没有输出，前后的文件快照没有差异（第 49 行、第 147–149 行）。这个 1 是这个工作副本根目录自己的版本号，不是最新版本号：r2、r3 是在这个工作副本里提交的，提交之后根目录的版本号没有变（第 51 行的注释；`FACTS-cmp-setup.md` 第 3 节的观察）。书里对这件事的说法是：

> The fact is, every time you run svn commit your working copy ends up with some mixture of revisions.

意思是：事实上每次 svn commit 之后工作副本里都有多种版本混在一起。
来源：Version Control with Subversion 1.7，第 1 章 Version Control the Subversion Way，https://svnbook.red-bean.com/en/1.7/svn.basic.in-action.html；存档 `S-03-svnbook-in-action.txt` 第 119 行。

仓库一侧：`db/current` 从 3 变成 4；多了 `db/revs/0/4`（759 字节）和 `db/revprops/0/4`（106 字节）；`db/txn-current` 也被改写；仓库普通文件的总字节数从 55605 变成 56470，多 865 字节，正好是 759 加 106（第 30 行、第 55–56 行、第 134–144 行）。

Git 一侧（第五篇 §5.2）：`git branch topic2` 创建 `refs/heads/topic2.lock`，写 40 字节再写 1 字节，改名成分支文件，共 41 字节；再往 `logs/refs/heads/topic2` 追加一行 151 字节的日志。没有读 `.git/index`，没有写对象，对象个数前后都是 17（第五篇 §5.2；`D2-a-plain-g1-run1.log` 第 22 行、第 55 行）。本次实验在大仓库里重新测了这一条，见 §6.3。

两边并排：

| 比较的项 | Subversion `svn copy` | Git `git branch` | 差在哪 |
|---|---|---|---|
| 做的事 | 往服务器提交一次目录复制 | 往本地引用里写一个分支文件 | 一个是提交，一个是写引用 |
| 需不需要服务器 | 需要，客户端连 3713 端口，发 879 字节收 840 字节 | 不需要，没有网络调用（`CB-B1-big-git-100.log` 第 39 行，网络字节 0） | Git 没有网络开销 |
| 历史里有没有新版本 | 有，r4，`db/current` 从 3 变 4 | 没有，对象个数 17 到 17 | Subversion 的全局版本号加了 1 |
| 写了什么、多少 | 版本文件 759 字节，revprops 106 字节，`db/current` 等小文件；服务器新建 21 个文件 | 分支文件 41 字节，日志 151 字节；新建 2 个文件 | 服务器上多出一整个事务的开销 |
| 工作副本或工作目录 | 不动，客户端写 0 个文件 | 不动，不读 index | 相同 |
| 复制的内容 | 没有复制文件内容，只记 `copyfrom: 3 /trunk` | 没有新对象，分支文件只存提交名 | 相同 |

![建分支：Subversion 写一个带 copyfrom 的版本文件，Git 写一个 41 字节的分支文件](pics/06-branch.svg)

从图上能读出：

1. Subversion 这边，命令经过网络到服务器，服务器写出一个 759 字节的新版本文件 `db/revs/0/4`，`db/current` 从 3 变成 4。
2. 新版本文件里 `/branches/feature` 这个目录节点记着 `copyfrom: 3 /trunk`，指向 r3 时主干已有的那棵树，没有复制文件内容。
3. Git 这边，新文件 `refs/heads/feature` 是 41 字节，里面是已有提交 `b945320` 的名字，另有一行 151 字节的日志；没有新对象。
4. 图下面的小表：主干有 100、1000、5000 个文件时，Subversion 的新版本文件是 750、755、761 字节，Git 都是 41 加 151 字节（§6.3）。

这个差别从 C4·没有人人可写的服务器来：Subversion 有一台大家共用的服务器，分支就建在服务器的目录树里，所以必须连上它，也必须经过它分配一个新版本号。Git 没有这样一台服务器，分支只能是本机上的一个名字。各自付出的代价：Subversion 每建一个分支要走一次服务器的事务；Git 的分支在 push 之前别人看不到（第五篇 §4.4）。

### §6.3 项目变大时

结论：把主干的文件数放大到 100、1000、5000，Subversion 一侧新版本文件只在 750 到 761 字节之间，服务器每次打开文件 110 次，客户端收发字节几乎不变；Git 一侧写的还是 41 加 151 字节，系统调用是 231 次。两边的开销都不随文件数增长，只是 Subversion 的固定部分比 Git 大。

做同一件事：在同一个起点（n 个文件，每个目录 50 个，一次提交）建分支。Subversion 一侧是 r1 建目录、r2 是 n 个文件的提交；Git 一侧是 main 上同样内容的一个提交。Subversion 连续做 3 次复制（`t1`、`t2`、`t3`），再单独做一次带 strace 的复制；Git 一侧也是连续 3 次 `git branch`，再做一次带 strace 的。

Subversion：

| 量 | n = 100 | n = 1000 | n = 5000 | 证据 |
|---|---|---|---|---|
| 主干的版本文件 `db/revs/0/2`（字节） | 33780 | 338138 | 1711099 | `CB-B1-big-svn-{100,1000,5000}.log` 第 9 行 |
| 第 1 次复制的新版本文件（字节） | 750 | 755 | 761 | 同上第 14 行 |
| 第 2 次、第 3 次（字节） | 763、775 | 767、778 | 771、782 | 同上第 15–16 行 |
| 客户端用时，3 次（毫秒） | 10.1、9.2、9.8 | 15.8、15.3、11.5 | 30.2、10.3、10.0 | 同上第 14–16 行 |
| 客户端 TCP 发、收（字节） | 879、840 | 879、839 | 879、840 | 同上第 95、96、95 行 |
| 服务器打开文件次数（不同路径数） | 110（43） | 110（43） | 110（43） | 同上第 193、194、193 行 |
| 服务器读 `db/revs/0/2` 的次数、字节 | 6 次 16463 | 7 次 20561 | 9 次 28755 | 同上第 134、135、134 行 |
| 3 次复制让仓库增加的字节数 | 2588 | 2600 | 2614 | 第 11 行和第 17 行相减，我算的 |

Git：

| 量 | n = 100 | n = 1000 | n = 5000 | 证据 |
|---|---|---|---|---|
| `git branch` 用时，3 次（毫秒） | 2.7、2.6、2.6 | 2.8、2.7、2.6 | 2.9、2.7、2.7 | `CB-B1-big-git-{100,1000,5000}.log` 第 15–17 行 |
| 写下的文件 | 分支文件 41 字节，日志 151 字节 | 同左 | 同左 | 同上第 23–24 行 |
| 打开成功次数（不同路径数）、失败次数 | 16（8）、8 | 16（8）、8 | 16（8）、8 | 同上第 66 行 |
| 系统调用总数（错误数） | 231（49） | 231（49） | 231（49） | 同上第 100 行 |
| `.git/index` 字节，前后 | 8127、没变 | 80669、没变 | 403070、没变 | 同上第 35 行 |

从这两张表读出：

1. Subversion 的新版本文件大小和主干大小无关：主干的版本文件从 33780 字节长到 1711099 字节，新版本文件只从 750 字节变到 761 字节；服务器读主干的版本文件也只读开头一部分，最多 28755 字节。
2. 新版本文件的大小随已有分支数略有增加：同一个 n 下，第 1、2、3 次复制是 750、763、775 字节。原因在 §6.3.1 的图里能看到：`/branches` 目录的清单里每次多列一个分支。
3. 第一次复制慢一些：n = 5000 时 30.2 毫秒，后两次 10.3 和 10.0 毫秒；n = 1000 时前两次 15.8、15.3，第三次 11.5。原因我没有查，每个规模只有这一轮三次计时。
4. Git 的 `git branch` 在三个规模下写的是同样两个文件，系统调用同样是 231 次，`.git/index` 一个字节也没改。
5. 计时是进程级的前后时间差，含进程启动；Subversion 的数字含客户端、服务器和本机回环网络上的往返，Git 的只有本机（`FACTS-cmp-branch.md` 第 7 节）。所以 10 毫秒对 2.6 毫秒这个比例只能说明量级，不能说明网络对真实远程服务器的影响。

#### §6.3.1 那七百多字节里记的是什么

结论：新版本文件里是三个目录节点的记录、一行变更记录和两段索引。三个目录节点是：新分支这个目录、它的上一级 `/branches`、根目录。新分支的节点没有自己的内容，它的记录里写着「我的内容就是第 2 个版本里已经存着的那一份」和「我是从主干的哪个版本复制来的」。项目里有多少文件，都在主干那棵已有的树里，这三个节点不用把它们列一遍，所以不随文件数变大。

这一节是你回答提问之后补的。提问是：给一个有 5000 个文件的项目建分支，服务器上新写出来的版本文件只有 761 字节，这 761 字节里记的是什么，为什么不随文件数变大。你的回答原话：

> 记录的是文件树的头节点

方向对。新版本文件里确实只有目录树顶上的几个节点，下面的文件一个都没有出现。具体是哪几个节点、各记了什么，看 5000 个文件那次的日志。

![5000 个文件的项目建分支：新版本文件的文本部分](pics/06-shot-branch-revfile-5000.svg)

从图上看：文件里有三段以 `id:` 开头的记录，`cpath:` 分别是 `/branches/t3`、`/branches`、`/`，`type:` 都是 `dir`；最后一行是变更记录 `add-dir … /branches/t3`。没有任何一段的 `type:` 是 `file`，也没有出现主干下任何一个文件的名字。（这张图取的是这个项目里第三次建分支的版本文件，分支名是 `t3`，所以来源写的是 `/trunk` 的第 4 个版本。）

这些字段的含义，FSFS 的结构文档里有：

> text "<rev> <item_index> <length> <size> <digest>" for text rep [...] <rev> and <item_index> give location of rep [...] cpath FS pathname node was created at copyfrom "<rev> <path>" of copyfrom data

意思是：`text` 字段依次是版本号、条目序号、长度、展开后的大小、校验值，说的是这个节点的内容；其中版本号和条目序号给出内容存放的位置。`cpath` 是这个节点创建时的路径。`copyfrom` 是复制来源的版本号和路径。
来源：Subversion 源码树 subversion/libsvn_fs_fs/structure（trunk），https://raw.githubusercontent.com/apache/subversion/trunk/subversion/libsvn_fs_fs/structure；存档 `S-25-fsfs-structure.txt` 第 564–577 行。

对着这段说明读图里的三段记录（`CB-B1-big-svn-5000.log` 第 28–60 行）：

1. 新分支 `/branches/t3`：`text: 2 10203 1395 3382 …`，第一个数是 2。也就是说，这个目录的内容（它下面有哪些子目录）存放在第 2 个版本的文件里，就是当初提交 5000 个文件时主干写下的那一份，这次没有再写一遍。`copyfrom: 4 /trunk` 记着它是从主干的第 4 个版本复制来的。
2. 上一级 `/branches`：`text:` 的第一个数是 5，是这次新写的。它后面跟着一小段数据，里面能读到 `t1` 和 `dir 3-1.0-3.r3/3` 这样的条目，是 `/branches` 目录下的分支清单。多了一个分支，这份清单要重写。
3. 根目录 `/`：`text:` 的第一个数也是 5。根目录下的 `/branches` 换了新节点，所以根目录的清单也要重写。

所以三个节点里，后两个是「沿着路径一路往上，每一层目录换一个新节点」，这和 §4.5 里提交一个文件时多出 `trunk` 和根两层目录节点是同一回事；第一个节点是这次建分支真正新加的东西，它只有十来行记录，内容指向已有的数据。

为什么和文件数无关：5000 个文件分在 100 个子目录里，这些子目录和文件的节点都在第 2 个版本的文件里（1711099 字节，§6.3 的表）。新分支的节点指向那里现成的内容，不用把子目录和文件再列一遍。建分支时服务器读第 2 个版本的文件也只读了 28755 字节（§6.3 的表），没有把它读完。

同一个项目里连着建三个分支，新版本文件是 761、771、782 字节，每次多十个字节左右（§6.3 的表）。从图里能看到原因：`/branches` 的分支清单每次多一项。

和 Git 对一下。Git 的分支文件里写的是一个提交的名字，提交指向根目录对象，根目录对象再指向下面的一切，所以分支文件 41 字节就够（第五篇 §5.2）。Subversion 的新节点里写的是「内容在第几个版本的第几项」加上「从哪复制来」，指向的是服务器上已有的那棵目录树。两边都是只写一个指向已有东西的小记录。差别是 Subversion 的这个记录是版本库目录树里的一个新目录，要连带重写它上面两层目录的清单，并且成为一个新的版本；Git 的这个记录在目录树之外，单独放在引用里。

没有直接看到的：节点编号（`3-1.0-5.r5/3` 这样的写法）各部分的含义没有查；新分支的 `text` 指向第 2 个版本这一点，是我按文档里 `text` 字段的说明读日志得出的，没有另外验证。

### §6.4 分支就是目录带来的几件事

结论：分支是仓库里的目录，所以检出仓库根就同时得到主干和所有分支的文件，分支的历史沿着复制来源接上主干，标签也是同样的一次复制，而且可以往标签里提交。Git 里标签是一个 41 字节的文件，在分离的 HEAD 上提交不会移动它。

Subversion 一侧（`CB-B5-svn-run1.log`，仓库在 r5，分支 `feature` 上已有 r5 的提交）：

1. 检出仓库根：`svn checkout svn://127.0.0.1:3711` 输出 `A branches`、`A branches/feature`、……、`A trunk`、……、`Checked out revision 5.`（第 3–23 行）。工作目录里 `branches/feature/`、`tags/`、`trunk/` 并排，各有一份完整的文件（第 25–40 行）。工作文件共 10 个、557 字节；`.svn` 目录只有 1 个，在根上，共 123311 字节（第 41–42 行）。`trunk/README.md` 和 `branches/feature/README.md` 内容相同，是两个文件，inode 不同（第 44–48 行）。
2. 分支的历史：`svn log -v -l 3 ^/branches/feature` 依次列 r5（分支上的提交）、r4（`A /branches/feature (from /trunk:3)`）、r3（`A /trunk/docs`，这是复制之前主干上的提交）（第 76–100 行）。日志沿着复制来源接到了主干的历史。
3. 打标签：`svn copy ^/trunk ^/tags/v1 -m tag` 得到 r6，`svn log -v` 里是 `A /tags/v1 (from /trunk:5)`（第 131–143 行）。

书里对标签的说法是：

> In Subversion, there's no difference between a tag and a branch. Both are just ordinary directories that are created by copying. [...] as long as nobody ever commits to the directory, it forever remains a snapshot. If people start committing to it, it becomes a branch.

意思是：在 Subversion 里标签和分支没有区别，都是复制出来的普通目录。只要没人向这个目录提交，它就永远是快照；一旦有人提交，它就成了分支。
来源：Version Control with Subversion 1.7，第 4 章 Tags，https://svnbook.red-bean.com/en/1.7/svn.branchmerge.tags.html；存档 `S-09-svnbook-tags.txt` 第 17 行。

实验里照这个做：全新检出 `tags/v1`，改 `README.md`，提交。

![往标签里提交：svn commit 输出 Committed revision 7，退出码 0](pics/06-shot-branch-tag-commit.svg)

从图上看：提交 `README.md` 的改动没有被拒绝，得到 r7，退出码 0（`CB-B5-svn-run1.log` 第 159–164 行）。之后 `svn cat ^/tags/v1/README.md` 末尾有那一行 `edit inside the tag`，`svn cat ^/trunk/README.md` 没有（第 191–200 行）。服务器的 `hooks/` 目录里除了 `.tmpl` 模板没有别的文件（第 212–213 行）。有没有办法让服务器拒绝往标签里提交，我没有查到专门讲标签保护的文档出处，实验里也没有试。

Git 一侧（`CB-B5-git-run1.log`）：

1. `git tag v1` 只写一个文件 `.git/refs/tags/v1`，先写 `v1.lock` 共 41 字节再改名（第 47–48 行、第 71–75 行）。内容是 `b94532096b793414a890410382c536b0e2365421` 加换行，和 main 指向的提交相同（第 77–80 行）。没有写日志文件：打开 `logs/refs/tags/v1` 失败，错误是 ENOENT，也没有创建（第 42 行）。
2. `git checkout v1` 得到分离的 HEAD，`.git/HEAD` 的内容变成提交名；改 `README.md` 后 `git commit -a` 得到 `[detached HEAD 7ac5d0c]`（第 105–111 行）。`.git/refs/tags/v1` 提交前后都是 `b945320…`（第 108–109 行、第 114–115 行）；`git log --graph --decorate` 里 `v1` 仍然指着 b945320，新提交只有 `HEAD`（第 122–127 行）；`git status` 报 `HEAD detached from v1`（第 129 行）。
3. 同名再建一个标签 `git tag v1 feature` 失败：`fatal: tag 'v1' already exists`，退出码 128，文件没变（第 136–140 行）。

Git 的工作目录一次只对应一个分支的文件（第五篇 §5.1 的前后目录图）；要同时看两个分支的文件，Subversion 靠一次检出仓库根，Git 在这次实验里没有做对应的操作，我没有测。

### §6.5 对照

结论：两边建分支的成本都不随项目变大：Subversion 的新版本文件是 750 到 761 字节，服务器打开文件 110 次；Git 写 41 加 151 字节，系统调用 231 次。差别不在快慢，在分支存在哪里：Subversion 的分支是服务器目录树里的一个目录，建分支就是一次对所有人可见的提交；Git 的分支是本机引用里的一个文件，建分支和别人无关。

| 比较的项 | Subversion | Git |
|---|---|---|
| 分支是什么 | 仓库里 `^/branches/feature` 这个目录，内部没有分支这个概念 | `.git/refs/heads/feature` 这个文件，内容是一个提交名 |
| 在哪里创建 | 服务器的仓库里（`db/revs/0/4`） | 本机的 `.git` 里 |
| 需不需要服务器 | 需要（客户端发 879 字节，收 840 字节） | 不需要（没有网络调用） |
| 历史里有没有新版本 | 有，r4，全局版本号加 1 | 没有，对象个数不变 |
| 写了什么、多少 | 版本文件 759 字节，revprops 106 字节，服务器新建 21 个文件 | 分支文件 41 字节，日志 151 字节，新建 2 个文件 |
| 随项目大小的变化 | 新版本文件 750、755、761 字节；服务器打开 110 次；用时 9 到 16 毫秒（n = 5000 的第一次是 30.2 毫秒） | 41 加 151 字节；231 次系统调用；用时约 2.6 毫秒 |
| 名字空间 | 仓库目录树里的一条路径，位置由项目约定，Subversion 不管 | `refs/heads/` 下的一个文件名 |
| 能不能有别人看不到的分支 | 这次实验里没有看到办法：`svn copy` 两端都是 URL 时，命令直接提交到服务器（`CB-B1-plain-run1.log` 第 33–36 行）；没有试别的做法 | 能，分支文件只在本机，push 之前别人看不到 |

两边都做到了常数开销，只是手段不同。Subversion 的手段是让新版本只记录「从哪个版本复制」，不复制内容；Git 的手段是分支文件只存一个提交名，提交里已有的内容都在对象库里。Subversion 的设计目标原本就是这一条，所以「Subversion 里分支很贵」不是这次测量看到的：测到的是它的固定开销比 Git 大（要连服务器、服务器要开一个事务、多一个全局版本号），随项目大小增长的部分是没有的。

这个差别从两条硬条件来。C5·历史必然分叉：两边都要给分叉的每一条一个名字，Subversion 的名字是一条目录路径，Git 的名字是一个引用文件。C4·没有人人可写的服务器：Subversion 有这样一台服务器，所以分支可以直接建在服务器上，所有人立刻共用；Git 不假设有，所以分支先是本机的，要让别人看到还要 push。各自付出的代价：Subversion 的每个分支都是服务器上所有人可见的东西，没有「先自己试试」的分支；Git 的分支免费，但让别人看到要多一个 push 的动作。

我原先的预测 P68 是：`svn copy` 在两个 URL 之间做会产生一个新的全局版本，新版本文件的大小和文件数无关（6 个和 1000 个文件相差不到 100 字节），不复制文件内容，工作副本不变，需要服务器。实测一致：小仓库 759 字节，n = 100、1000、5000 是 750、755、761 字节（`CB-B1-plain-run1.log` 第 73 行；`CB-B1-big-svn-*.log` 第 14 行）。

## §7 切分支：问服务器要差异，和在本地比两棵树

结论：Subversion 的 `svn switch` 要连服务器，由服务器比较两个目录再把差异发回来，客户端据此改工作文件，并改写工作副本数据库里每个文件的一行；Git 的 `git checkout` 不连任何服务器，在本地拿两棵树和 index 比较，只改有差别的几个工作文件，再整份重写 index。带着本地改动切的时候，两边的处理方式不同：Subversion 把差异合并进你改过的文件，同一处有冲突就标出冲突并且仍然完成切换；Git 在动任何文件之前逐个路径判断，有一个过不了就整次拒绝。

这一节对应读者最初问的「怎么快速切分支」。两边用同一个项目：分支 `feature` 和主干相比，`docs/guide.md` 只在主干有，`src/main.c` 两边内容不同，`src/net/socket.c` 只在分支有，`README.md`、`src/util.c`、`src/util.h` 两边相同（Subversion 一侧的内容和 Git 一侧逐字节相同，见 `FACTS-cmp-setup.md` 第 4 节；Git 一侧见第五篇 §5.1）。

### §7.1 干净地切

结论：工作副本没有本地改动时，`svn switch ^/branches/feature` 向服务器发 668 字节、收 3661 字节，服务器只读不写；客户端删 1 个文件、用 `.svn/tmp` 里的临时文件加改名换掉 1 个文件、新建 1 个文件，并往 `wc.db` 写 79 页。工作副本数据库里 8 行中有 7 行的 `repos_path` 改变了，包括内容没变的文件。`docs/` 目录在 Subversion 里留下一个空目录，在 Git 里被一起删掉。

做同一件事：从主干切到分支。起点是仓库 r5，工作副本是全新检出的主干（`svn update` 输出 `At revision 5.`，`svn status` 无输出），干净；Git 一侧是 main 上干净的工作目录。书里对 `svn switch` 的说法有两句。第一句说它和 `svn update` 是一回事，只差比较的路径：

> When you run svn update, you're asking the repository to compare two trees. The repository does so, and then sends a description of the differences back to the client.

意思是：运行 svn update 时，是请求仓库比较两棵树，仓库比较后把差异的描述发回客户端。
来源：Version Control with Subversion 1.7，第 4 章 Traversing Branches，https://svnbook.red-bean.com/en/1.7/svn.branchmerge.switchwc.html；存档 `S-08-svnbook-switchwc.txt` 第 33 行。

第二句说发回来的是什么：

> The server sends only the minimal set of changes necessary to make your working copy reflect the branch directory.

意思是：服务器只发送让工作副本反映分支目录所必需的最小改动。
来源：Version Control with Subversion 1.7，第 4 章 Traversing Branches，https://svnbook.red-bean.com/en/1.7/svn.branchmerge.switchwc.html；存档 `S-08-svnbook-switchwc.txt` 第 19 行。

Subversion 一侧各步的读写（`CB-B2-plain-run1.log`、`CB-B2-strace.log`）：

| 步 | 谁做的 | 读写了什么 | 证据 |
|---|---|---|---|
| 1 | 客户端 | 用读写方式打开 `wc.db`，读 16 次共 45220 字节，写 `wc.db-journal` 和 `wc.db` 的第一批事务 | `CB-B2-strace.log` 第 21–27 行 |
| 2 | 客户端和服务器之间 | 客户端发 11 次共 668 字节，收 12 次共 3661 字节 | `CB-B2-strace.log` 第 163 行、第 166 行 |
| 3 | 服务器 | 读 `db/revs/0/0` 到 `0/5` 和配置文件，打开 47 次（16 个不同路径），写过的文件 0 个；发 3868 字节（其中 207 字节是探测连接的问候，这次切换的连接是 3661 字节）、收 668 字节 | `CB-B2-strace.log` 第 279–280 行、第 295 行、第 314 行；`FACTS-cmp-branch.md` 第 2.1 节 |
| 4 | 客户端 | 新原文副本（pristine，`.svn/pristine/` 下的文件）：读旧的 `a63bae…`（102 字节），在 `.svn/tmp` 里写 106 字节，建目录 `pristine/05`，改名成 `050c11…`；同样写出 `20b153…`（41 字节） | `CB-B2-strace.log` 第 100–108 行、第 126–130 行 |
| 5 | 客户端 | 工作文件：`unlink docs/guide.md`；`src/main.c` 先写进 `.svn/tmp` 再改名盖过去；建目录 `src/net`；`src/net/socket.c` 同样先写临时文件再改名 | `CB-B2-strace.log` 第 83 行、第 124 行、第 150 行、第 198–207 行 |
| 6 | 客户端 | 往 `wc.db` 写 79 次共 323584 字节（79 个 4096 字节页），往 `wc.db-journal` 写 256 次共 333944 字节；`wc.db` 大小前后都是 122880 字节 | `CB-B2-strace.log` 第 168–169 行；`CB-B2-plain-run1.log` 第 153 行 |

命令输出和切换后的状态在下图。

![svn switch 干净切换：输出、svn info 和 svn status](pics/06-shot-switch-clean.svg)

从图上看：输出是 `D docs/guide.md`、`U src/main.c`、`A src/net`、`A src/net/socket.c`、`Updated to revision 5.`，退出码 0（第 2–7 行）；`svn info` 里 `Relative URL` 变成 `^/branches/feature`（第 14 行），`Revision` 仍是 5（第 17 行），`Last Changed Rev` 从切换前的 3（`CB-B2-plain-run1.log` 第 17 行）变成 5（第 21 行）。

工作副本数据库里的行在下图。

![wc.db 的 NODES 表切换前后：每一行的 repos_path 从 trunk 变成 branches/feature](pics/06-shot-switch-nodes.svg)

从图上看：切换前 8 行都以 `trunk` 开头，切换后 9 行都以 `branches/feature` 开头（第 3–20 行）；`README.md` 一行只有 `repos_path` 不同，`revision` 5 和校验和 `c27b93…` 都没变（第 4 行和第 13 行）。脚本数出来的 `repos_path` 变了的行是 7，其中 `repos_path`、`revision`、校验和都没变的行是 0（第 22–23 行；这个 0 是指没有任何一行完全没有变化）。

客户端的读写汇总在下图。

![svn switch 的客户端汇总：TCP 发 668 收 3661，写 wc.db 79 次，新建 4 个临时文件](pics/06-shot-switch-client-sum.svg)

从图上看：TCP 合计发 668 字节、收 3661 字节（第 5 行）；写过 6 个文件：`wc.db-journal` 256 次、`wc.db` 79 次，加 4 个 `.svn/tmp` 里的临时文件，分别是 106、41、106、41 字节（第 7–12 行）；读过 `wc.db` 90 次共 87204 字节和 3 个原文副本（第 14–17 行）。

工作文件的前后对照：`README.md`、`src/util.c`、`src/util.h` 的 inode 和修改时间没变，`src/main.c` 换成了新 inode、106 字节，`src/net/` 和 `src/net/socket.c`（41 字节）是新建的（`CB-B2-plain-run1.log` 第 39–46 行与第 99–107 行对照，第 113–124 行的 diff）。原文副本多了 2 个，一个都没删：`guide.md` 的那份还在（第 125–128 行，第 94 行）。

`docs/guide.md` 被删了，目录 `docs/` 却留在工作副本里（第 101 行，`ls` 在第 99–107 行没有 `docs/guide.md`）。分支里的 `docs` 本来就是一个空目录：`svn ls -R ^/` 对 `branches/feature/docs/` 下面没有列任何东西（`CB-B5-svn-run1.log` 第 53–54 行），数据库里有 `docs|0|branches/feature/docs|5|dir|normal|` 这一行（`CB-B2-plain-run1.log` 第 83 行）。这对应 Subversion 把目录也纳入版本管理，设计文档里写得很明确：

> It versions directories, file-metadata, renames, copies and removals/resurrections. In other words, Subversion records the changes users make to directory trees, not just changes to file contents.

意思是：它给目录、文件元数据、重命名、复制、删除和恢复都做版本。也就是说，Subversion 记录用户对目录树做的改动，不只是文件内容的改动。
来源：Subversion 源码树 notes/subversion-design.html（页首写明最后一次大更新是 2002 年 10 月），https://svn.apache.org/repos/asf/subversion/trunk/notes/subversion-design.html；存档 `U-08-notes-subversion-design.txt` 第 124–127 行。

Git 一侧（第五篇 §5.3，`FACTS-deep-ex2.md` 第 2 节）：`git checkout feature` 先创建 `index.lock`，读入 index 并对每个路径 lstat，然后用本地对象库里的两棵树和 index 比较：读 2 个提交对象、6 个目录对象、2 个文件对象，不写对象（第五篇 §5.10）。6 个路径各判断一次，3 个被改动：删 `docs/guide.md` 和变空的 `docs/`，先 unlink 再新建 `src/main.c`（106 字节），新建 `src/net/socket.c`（41 字节）。然后把新 index 写进 `index.lock`（493 字节加 20 字节校验和）再改名，最后写 `HEAD.lock`（24 字节）、往 `logs/HEAD` 追加 163 字节、把 `HEAD.lock` 改名成 `HEAD`（第五篇 §5.3.1 第 13、15 步，§5.3.8）。没有网络。Git 一侧的 feature 提交的树里没有 `docs` 这一项（第五篇 §5.1）；Git 能不能记录一个空目录，这次实验没有测。

并排对照：

| 比较的项 | Subversion `svn switch` | Git `git checkout` | 差在哪 |
|---|---|---|---|
| 「差在哪」的信息从哪来 | 服务器比较两个目录后发回，客户端收 3661 字节 | 本机对象库里的两棵树加 index，比较在本地 | 一个来自服务器，一个来自本机 |
| 必须连得上什么 | 服务器 | 本机的对象库 | Git 切分支不需要网络 |
| 服务器上写了什么 | 没有，写过的文件 0 个 | 没有服务器 | 相同 |
| 工作文件 | 删 1 个，换 1 个（临时文件加改名），建 1 个 | 删 1 个，换 1 个（先 unlink 再新建），建 1 个 | 动的是同样三个文件 |
| 本地记录怎么改 | `wc.db` 写 79 页（323584 字节），每个文件一行的 `repos_path` 都改；新增 2 个原文副本 | 整份重写 index（493 字节加 20 字节校验和），改名；`HEAD` 最后改 | 一个改数据库的行，一个重写一个文件 |
| `docs/` 空目录 | 留下 | 删除 | Subversion 把目录也做版本 |

这个差别从 C4·没有人人可写的服务器来：Subversion 的工作副本对应服务器上的某一个目录，要换成另一个目录就得问服务器「这两个目录差什么」；Git 的两个分支都在本机的对象库里，不用问任何人。各自付出的代价：Subversion 每次切换都要有一次网络往返，并改写数据库里整棵树的行；Git 必须在本机有全部历史。

### §7.2 项目变大时

结论：把文件数放大到 100、1000、5000，Subversion 的切换用时是 19.1、24.0、46.3 毫秒，Git 是 2.4、4.2、6.0 毫秒；两边的本地记录都随文件数增长，Subversion 改写数据库里每个文件的一行，Git 整份重写 index。Subversion 从服务器收到的字节在三个规模下都是 2904，没有增长。这是在一台机器上经本机回环网络测的，真实远程服务器的网络开销不在这些数字里。

做同一件事：主干和分支差 3 个文件（改 `d000/f00000.txt`，加 `d000/new.txt`，删 `d000/f00001.txt`，Subversion 一侧见 `CB-B2-big-svn-100.log` 第 11–14 行，Git 一侧见 `CB-B2-big-git-5000.log` 第 3–6 行）。每个规模下切换计时 5 次，每次之前先切回主干，切回不计时；另外各做一次带 strace 的切换。

Subversion：

| 量 | n = 100 | n = 1000 | n = 5000 | 证据 |
|---|---|---|---|---|
| 用时最快的一次（毫秒） | 19.1 | 24.0 | 46.3 | `CB-B2-big-svn-{100,1000,5000}.log` 第 33 行 |
| 5 次用时（毫秒） | 19.4、19.1、19.1、19.3、19.5 | 24.5、27.5、25.0、24.0、24.6 | 48.6、47.0、48.5、46.5、46.3 | 同上第 32 行 |
| 客户端 TCP 发、收（字节） | 668、2904 | 668、2904 | 668、2904 | 同上第 47 行 |
| 服务器打开文件次数（不同路径数） | 41（15） | 41（15） | 41（15） | 同上第 77、79、79 行 |
| `wc.db` 的行数、`repos_path` 变了的行数 | 103、102 | 1021、1020 | 5101、5100 | 同上第 9 行；第 99–102 行（n = 100），第 101–104 行（其余） |
| 其中只因路径变了而重写的行 | 101 | 1019 | 5099 | 同上第 102、104、104 行 |
| `wc.db` 写入次数、字节 | 59、241664 | 100、409600 | 280、1146880 | 同上第 50 行 |
| `wc.db-journal` 写入次数、字节 | 190、248792 | 313、417056 | 853、1155776 | 同上第 49 行 |
| `wc.db` 文件大小（前后相同） | 172032 | 602112 | 2486272 | 同上第 9 行、第 97、99、99 行 |
| 系统调用总数 | 2012 | 2509 | 4683 | 同上第 216、220、220 行 |

Git：

| 量 | n = 100 | n = 1000 | n = 5000 | 证据 |
|---|---|---|---|---|
| 用时最快的一次（毫秒） | 2.4 | 4.2 | 6.0 | `CB-B2-big-git-{100,1000,5000}.log` 第 21 行 |
| 5 次用时（毫秒） | 2.4、2.5、2.5、2.4、2.4 | 4.3、4.2、4.2、4.3、4.2 | 6.2、6.4、6.0、6.2、6.6 | 同上第 20 行 |
| `.git/index` 写入次数、字节（整个文件） | 2、8127 | 2、80669 | 5、403070 | 同上第 98、98、90 行 |
| `.git/index` 字节，前后 | 8127、8127 | 80669、80669 | 403070、403070 | 同上第 108、108、100 行 |
| 其它写入 | `HEAD` 24 字节、`logs/HEAD` 163 字节 | 同左 | 同左 | 同上第 35–36 行 |
| 写过的工作文件 | 2 个（45 字节、15 字节），删 1 个 | 同左 | 同左 | 同上第 101–103 行（n = 100），第 93–95 行（n = 5000） |
| 系统调用总数 | 595 | 1601 | 6043 | 同上第 185、188、180 行 |

从这两张表读出：

1. 两边都做了同样的 3 件工作文件的事（改 1、加 1、删 1，写下的是同样的两个文件，45 字节和 15 字节），而且这个数在三个规模下不变。随规模增长的是本地记录。
2. Subversion 的网络数据没有增长：发 668 字节、收 2904 字节，服务器打开 41 次，三个规模完全相同。Subversion 的新原文副本在这次的 5 次计时之后已经存在，所以这次 strace 里新增的原文副本是 0 个（`CB-B2-big-svn-100.log` 第 96 行），小仓库的首次切换见 §7.1。
3. Subversion 的 `wc.db` 在三个规模下大小都是前后相同，变的是被改写的页数：59、100、280 页（`pwrite64` 写入的字节除以 4096）。每次切换里每个文件的一行都被改写：5101 行里 5100 行的 `repos_path` 变了，其中 5099 行只是路径变了。这是我的解读：每行都存着这个文件在仓库里的路径，目录换了，每行都得改；我没有查到文档里说明为什么这样存。
4. Git 每次整份重写 `.git/index`：8127、80669、403070 字节，和条目数 100、1000、5000 成正比（每条约 80 字节）；整个文件写完才改名。这个工作随文件数增长。
5. 用时：Subversion 最快的一次是 Git 的约 8 倍（n = 100，19.1 对 2.4 毫秒）、约 5.7 倍（n = 1000）、约 7.7 倍（n = 5000，46.3 对 6.0 毫秒），倍数是我用上表的数算的。两边的用时都随 n 增长。
6. 系统调用总数不能直接比快慢：n = 5000 时 Git 有 6043 次，比 Subversion 的 4683 次多；Git 的 `newfstatat` 有 5438 次，Subversion 是 585 次（`CB-B2-big-git-5000.log` 第 147 行，`CB-B2-big-svn-5000.log` 第 171 行），我读作这 5000 次左右是对每个工作文件的 lstat，没有逐条核对。Git 调用更多，用时仍然更短。

![切分支：两边各自随文件数增长的那一步](pics/06-switch.svg)

从图上能读出：

1. Subversion 一侧，服务器发回的数据在 n = 100、1000、5000 时都是 2904 字节。
2. Subversion 一侧，数据库里被改写的行数是 102、1020、5100，写入字节是 241664、409600、1146880。
3. Git 一侧，`.git/index` 整份写入的字节是 8127、80669、403070。
4. 两边实际改动的工作文件都是同样的 3 个，写下的是同样的两个文件，45 字节和 15 字节。
5. 用时是 19.1、24.0、46.3 毫秒（Subversion）对 2.4、4.2、6.0 毫秒（Git）。

有一件事我没有查原因。Git 在 n = 100 和 n = 1000 的这次 `git checkout` 里打开并读了很多工作文件：读过的文件分别是 105 个和 374 个，n = 1000 时能看到 `d012/f00633.txt` 这样的路径（`CB-B2-big-git-100.log` 第 37 行，`CB-B2-big-git-1000.log` 第 37 行、第 36–52 行）；n = 5000 时只读了 7 个，没有读工作文件（`CB-B2-big-git-5000.log` 第 37 行）。三个规模用的脚本相同，我没有分析这个差别，这里只报告看到的。

要明确的是两边的本地工作都随文件数成正比：Subversion 每个文件改写一行，Git 重写整个 index 并对每个文件做 lstat。Subversion 的网络传输没有随文件数增长。这个测量在一台机器上、经本机回环网络，真实的远程服务器的网络开销不在这些数字里。

### §7.3 带着本地改动切

结论：同样的本地改动，两边的结果有五种情形不同。Subversion 把分支上的改动合并进你改过的文件，同一处有冲突就标出冲突，不管有没有冲突，切换都完成了，退出码都是 0，工作副本已经在分支上；Git 在改动任何文件之前逐个路径判断，被改过且两个分支上内容不同的文件会让整次切换被拒绝，退出码 1，什么都不变。代价是：Subversion 可能让你停在新分支上的一个有冲突的工作副本里，要自己解决或还原；Git 要你先提交或暂存。

做同一件事：在 r5 的主干（Git 一侧是 main）上做一种本地改动，再切到 `feature`。每个用例都从全新检出开始，用 `--non-interactive`，所以冲突不会提问，直接记为冲突（`CB-B3-defg-run1.log` 第 1 行）；交互模式下会怎样，我没有测。七种情形：

| 情形 | 本地做了什么 | Subversion 的结果 | Git 的结果 |
|---|---|---|---|
| (a) | `README.md` 末尾追加一行；该文件两个分支相同 | 切换成功，`README.md` 保持 `M`，退出码 0，没有多余文件（`CB-B3-abc-run1.log` 第 12–44 行） | 切换成功，多打印一行 `M	README.md`，退出码 0（第五篇 §5.6） |
| (b) | `src/main.c` 末尾追加一行；分支改的是中间的一行 | 输出 `G    src/main.c`，状态 `M`，退出码 0，`svn diff` 里只有追加的那一行（`CB-B3-abc-run1.log` 第 46–78 行） | 被拒绝，退出码 1，什么都没变（第五篇 §5.5，T4） |
| (c) | (a) 和 (b) 同时做，都没 add | 输出 `G    src/main.c`，两个文件都是 `M`，退出码 0（`CB-B3-abc-run1.log` 第 80–125 行） | 被拒绝，退出码 1，报错只列 `src/main.c`；`README.md` 也没有被带走（第五篇 §5.5.1，T6a） |
| (d) | `src/main.c` 里分支也改了的同一行，改成别的内容 | 输出 `C    src/main.c`，留下 3 个多余文件，退出码 0，工作副本在分支上（`CB-B3-defg-run1.log` 第 33–54 行） | 被拒绝，退出码 1，index、HEAD、工作文件都不变（`CB-B3-git-run1.log` 第 12–23 行） |
| (e) | `docs/guide.md` 追加一行；分支删了这个文件 | 树冲突 `A  +  C docs/guide.md`，文件留着，退出码 0（`CB-B3-defg-run1.log` 第 152–168 行） | 被拒绝，退出码 1，文件名是 `docs/guide.md`（`CB-B3-git-run1.log` 第 50–61 行） |
| (f) | 未纳入版本管理的 `src/net/socket.c`，分支新增这个路径 | 树冲突记在目录 `src/net` 上，本地文件内容保留，退出码 0（`CB-B3-defg-run1.log` 第 245–266 行） | 被拒绝，退出码 1，报错是 untracked 文件会被覆盖（`CB-B3-git-run1.log` 第 85–95 行） |
| (g) | 新文件 `notes.txt` 已 `svn add` / `git add`，没提交 | 切换成功，`A notes.txt` 保留，退出码 0（`CB-B3-defg-run1.log` 第 352–361 行） | 切换成功，输出 `A	notes.txt`，退出码 0（`CB-B3-git-run1.log` 第 113–119 行） |

![带着本地改动切分支：七种情形两边各是什么结果](pics/06-switch-local.svg)

从图上能读出：

1. (a)、(g) 两边都切成功，本地改动都留着。
2. (b)、(c)：Subversion 切成功并合并，Git 拒绝；本地改动相同，只差分支是否也改了同一个文件。
3. (d)、(e)、(f)：Subversion 切成功但留下冲突，Git 拒绝。
4. 七种情形里 Subversion 的退出码都是 0，工作副本的 `Relative URL` 都是 `^/branches/feature`。
5. Git 拒绝的 5 种情形（(b)(c)(d)(e)(f)）退出码都是 1，状态和切换前相同。

Subversion 一侧的做法，书里是这样写的：

> Because svn switch is essentially a variant of svn update, it shares the same behaviors; any local modifications in your working copy are preserved when new data arrives from the repository.

意思是：switch 本质上是 update 的变体，行为相同：仓库新数据到达时，工作副本里的本地修改会被保留。
来源：Version Control with Subversion 1.7，第 4 章 Traversing Branches，https://svnbook.red-bean.com/en/1.7/svn.branchmerge.switchwc.html；存档 `S-08-svnbook-switchwc.txt` 第 36 行。

下面是情形 (d) 的实际输出。

![svn switch 遇到同一行的本地改动：输出 C，留下三个多余文件，退出码 0](pics/06-shot-switch-conflict.svg)

从图上看：输出里 `src/main.c` 一行是 `C`（第 3 行），末尾有 `Text conflicts: 1`（第 8 行）；退出码 0（第 9 行）；`svn status` 列出 `C src/main.c` 和三个未纳入版本管理的文件 `src/main.c.2.r5`、`src/main.c.mine`、`src/main.c.r5`（第 11–14 行）；`svn info --show-item relative-url` 是 `^/branches/feature`（第 19 行），即切换已经完成。

三个多余文件的大小：`main.c.mine` 108 字节，是本地版本；`main.c.r5` 102 字节；`main.c.2.r5` 106 字节；`main.c` 本身 220 字节，里面有 `<<<<<<< .mine`、`||||||| .r5`、`=======`、`>>>>>>> .r5` 的标记（`CB-B3-defg-run1.log` 第 74–106 行）。102 字节的和主干的 `main.c` 一样大，106 字节的和分支的 `main.c` 一样大；这是我按大小和冲突标记里的内容判断的，没有逐字节比较（`FACTS-cmp-branch.md` 第 7 节）。多出的第三个文件，我事先没有预测到。

解决的办法有几种，都在复制出来的副本里试过：

1. `svn resolve --accept working src/main.c`：输出 `Merge conflicts in 'src/main.c' marked as resolved.`，状态变成 `M src/main.c`，三个多余文件不再出现在状态里（`CB-B3-defg-run1.log` 第 109–114 行）。`--accept mine-full` 同样变成 `M`（第 117–122 行）。
2. `svn resolve --accept theirs-full src/main.c`：状态变空，内容是分支的版本（第 125–129 行）。
3. `svn revert src/main.c`：状态变空，我的改动没了（第 132–136 行）。

情形 (e) 和 (f) 是树冲突：

1. (e)：`svn resolve --accept working docs/guide.md` 后状态是 `A  +    docs/guide.md`，也就是文件被排期重新加入，带着历史（第 193–198 行）。`--accept mine-conflict` 和 `--accept theirs-conflict` 都报 `W195024: Inapplicable conflict resolution option given`，退出码 1，状态不变（第 200–222 行）。`svn revert docs/guide.md` 后状态变空（第 225–229 行）。
2. (f)：冲突记在目录 `src/net` 上，不在文件上；对 `src/net/socket.c` 做 `resolve` 没有输出，状态不变（第 285–292 行）。`svn resolve --accept working src/net` 后状态是 `D       src/net`（第 295–300 行）；`svn revert -R .` 后状态变空（第 335–340 行）。

下图是情形 (f)。

![svn switch 遇到未纳入版本管理的同名文件：树冲突记在目录 src/net 上](pics/06-shot-switch-tree-conflict.svg)

从图上看：输出里 `src/net` 是 `   C`（第 4 行），`Tree conflicts: 1`（第 10 行），退出码 0（第 11 行）；`svn status` 是 `D     C src/net`，下一行写着 `local dir unversioned, incoming dir add upon switch`（第 13–14 行）；`src/net/socket.c` 仍在，内容仍是本地版本 `local_socket`（`CB-B3-defg-run1.log` 第 278–282 行）；`svn diff` 却把它显示成相对 r5 被删（`+++ (nonexistent)`，第 267–277 行）。这些输出字母的含义我没有查到逐字的文档出处；`G` 我读作文件被合并，`C` 是冲突，这是按输出推的。

同一个文件的同一种改动，Git 的处理在下图。

![git checkout 遇到同一个文件的本地改动：error、Aborting，退出码 1，index 不变](pics/06-shot-switch-git-refuse.svg)

从图上看：报错四行（第 2–5 行），退出码 1（第 6 行）；`git status` 前后都是 `## main` 加 ` M src/main.c`（第 7–9 行），`HEAD` 还是 main（第 11 行），`.git/index` 前后相同（第 12 行）。

Git 的判断在代码里是这样的（第五篇 §5.5）：被改过没 add 的文件，`verify_uptodate_1`（unpack-trees.c:2220）发现工作文件和 index 不一致，就把它记进拒绝名单；遍历继续走完，把所有被拒绝的路径一起打印；因为 `unpack_trees` 在遍历失败时直接返回，`check_updates`、`write_locked_index`、`update_refs_for_switch` 一个都没被调用，工作目录、index、HEAD 都没被碰。已经 add 的文件，index 条目和两个提交的都不同，走 `reject_merge`（unpack-trees.c:2197），结果同样是拒绝，打印的是同一句话（第五篇 §5.5.1）。

「src/main.c 的一处改动，在三个时刻各切一次」：

| 时刻 | Subversion：改动在哪 | Subversion：切换结果 | Git：改动在哪 | Git：切换结果 |
|---|---|---|---|---|
| 改完没 add | 只在工作文件里，`svn status` 是 `M`；原文在 `.svn/pristine/` | 合并，输出 `G`，退出码 0（情形 (b)） | 只在工作目录里 | 被 `verify_uptodate_1` 拒绝，退出码 1（T6a） |
| add 完没 commit | 对已纳入版本管理的文件不存在这个时刻：`svn add` 只用于新文件，书里写的是把文件「排期」，下次提交才上传 | 不适用；新文件 `notes.txt` 排期加入后切换成功，保留（情形 (g)） | 在 index 和对象库里，`src/main.c` 的 index 条目是 `63155f1` | 被 `reject_merge` 拒绝，退出码 1，报错和上一行一字不差（T6b） |
| commit 完 | 在服务器的新版本里，提交后工作副本里没有本地改动 | 这一格我没有单独测：B3 的每个用例都从全新检出开始，没有先提交再切 | 在 main 的新提交里 | 两个文件都换成 feature 的版本，切换成功，退出码 0（T6c，改动留在 main 的新提交里） |

Subversion 没有 add 这个时刻，这是我在这次实验里看到的：`svn status` 对改过的已纳入版本管理的文件只有 `M` 一种状态，没有把改动挑到一个中间位置的命令。`svn add` 的说明是：

> Schedule files, directories, or symbolic links in your working copy for addition to the repository. They will be uploaded and added to the repository on your next commit.

意思是：把工作副本里的文件、目录或符号链接排进待加入仓库的计划，下次 commit 时才上传并加入仓库。
来源：Version Control with Subversion 1.7，svn add 参考页，https://svnbook.red-bean.com/en/1.7/svn.ref.svn.c.add.html；存档 `S-35-svnbook-ref-add.txt` 第 12 行。

书里没有一句话直接说「没有暂存区」，资料报告里也没有查到（`R-S.md` 末尾的查找说明），上面这个结论只是从实验和 `svn add` 的说明得出的。

两种做法各自的代价：Subversion 的做法让切换永远能完成，代价是新分支上的工作副本可能带着冲突，要用 `svn resolve` 或 `svn revert` 才能回到干净状态，树冲突时还有 `W195024` 这样的不适用选项要避开；Git 的做法让你不会带着冲突上新分支，代价是有改动的文件在两个分支内容不同时必须先提交或暂存，Git 的报错写的是 `Please commit your changes or stash them before you switch branches.`（`CB-B3-git-run1.log` 第 15 行）。

我原先的预测 P69 是：`svn switch` 要连服务器，服务器只发有差别的文件；本地改动的文件在分支上也不同的时候，Subversion 不拒绝，而是合并（`G`），同一处有改动则报冲突（`C`），和 Git 的拒绝不同。实测一致。我事先没有预测到的细节有四条：冲突时多出第三个文件 `.2.r5`；未纳入版本管理的文件是记在目录上的树冲突；有冲突时切换也完成、退出码是 0；数据库里每一行的 `repos_path` 都被改写。

#### §7.3.1 两种情形并排，以及 Git 加 `-m` 之后

结论：带着没提交的改动切分支，结果只取决于一件事：你改的那个文件在两个分支上内容相不相同。相同，两边都把你的改动原样带过去。不同，Git 整个拒绝，Subversion 把分支的改动合并进你的文件。Git 加上 `-m` 选项之后做的事和 Subversion 默认做的一样：切过去并合并，改到同一行就在文件里留下冲突标记。但已经 `git add` 过的改动，加 `-m` 也不行。

这一节是你回答提问之后补的。提问是：在主干上改了 `src/main.c` 的最后一行，没提交，这时切到另一个分支，那个分支改过同一个文件的中间一行，Subversion 会怎么做，Git 会怎么做。你的回答原话：

> git 会把改动也显示到目标分支的工作区。svn不知道

Git 那一半不对。这个文件在两个分支上内容不同，Git 会拒绝切换，什么都不动（§7.3 的情形 (b)；第五篇 §5.5）。「把改动带到目标分支」发生在另一种情形：你改的文件在两个分支上内容相同（情形 (a)；第五篇 §5.6）。第五篇那次提问里这两种情形也混过一次，所以这里把它们并排放。

| 你改的文件 | Git 默认 | Subversion 默认 | 出处 |
|---|---|---|---|
| 两个分支上内容相同（`README.md`） | 切过去，改动原样带着，多打印一行 `M	README.md` | 切过去，改动原样带着，状态是 `M` | §7.3 情形 (a) |
| 两个分支上内容不同，你改的和分支改的不是同一处（`src/main.c` 末尾加一行） | 拒绝，退出码 1，什么都没变 | 切过去，输出 `G    src/main.c`，两处改动都在文件里 | §7.3 情形 (b) |
| 两个分支上内容不同，你改的正是分支也改的那一行 | 拒绝，退出码 1，什么都没变 | 切过去，输出 `C    src/main.c`，文件里有冲突标记，旁边多出三个文件 | §7.3 情形 (d) |

Git 在第二行就拒绝的原因（第五篇 §5.5 读过代码）：切到目标分支要把工作目录里的 `src/main.c` 换成目标分支的版本。Git 默认不做内容合并，只逐个路径问「这个文件要被换掉，它有没有没提交的改动」，有就记进拒绝名单，整次切换不执行。第一行里 `README.md` 两边相同，切换不需要换它，所以根本不问它改没改。

Subversion 的 `svn switch` 走的是和 `svn update` 同一套做法（§7.3 引过书里的话）：服务器发来的是两个目录之间的差异，客户端把差异应用到你的工作文件上。你的文件改过，就做一次内容合并。

Git 也能做成这样，要加 `-m` 选项。下面是补跑的实验（B7），起点和 §7.3 的 Git 对照相同，本地改动也相同。我事先的预测：情形 (b) 加 `-m` 会切过去并且两处改动都在；情形 (d) 加 `-m` 也会切过去，文件里有冲突标记，index 里留下编号 1、2、3 三项，退出码没有把握。两条都对，退出码是 0。没有预测到的是已经 add 的那一种。

| 情形 | `git checkout feature` | `git checkout -m feature` | 之后的状态 |
|---|---|---|---|
| (b) 末尾加一行，没 add | 拒绝，退出码 1 | 打印 `M	src/main.c` 和 `Switched to branch 'feature'`，退出码 0 | 在 feature 上，状态 ` M src/main.c`；index 里这个文件是 feature 的版本 `ef65d13` |
| (b2) 同样的改动，已经 `git add` | 拒绝，退出码 1 | `fatal: cannot continue with staged changes in the following files:` `src/main.c`，退出码 128 | 什么都没变：仍在 main，状态 `M  src/main.c` |
| (d) 改了分支也改的那一行，没 add | 拒绝，退出码 1 | 打印 `M	src/main.c` 和 `Switched to branch 'feature'`，退出码 0 | 在 feature 上，状态 `UU src/main.c`；index 里这个文件有编号 1、2、3 三项；文件里有冲突标记 |

出处：`CB-B7-git-run1.log` 第 11–81 行（情形 b）、第 93–165 行（情形 b2）、第 175–262 行（情形 d）。两次运行的日志逐字节相同。

![git checkout -m：末尾加一行的改动被合并过去](pics/06-shot-switch-git-m-b.svg)

从图上看：加了 `-m` 之后命令没有报错，输出 `M	src/main.c`，HEAD 是 feature，index 里 `src/main.c` 是 feature 的版本。

![git checkout -m：改到同一行时切过去并留下冲突](pics/06-shot-switch-git-m-d.svg)

从图上看：命令的输出和上一张图一样，退出码也是 0，但状态是 `UU src/main.c`，index 里是编号 1、2、3 三项，文件里 `<<<<<<< feature` 和 `=======` 之间是分支的那一行，`=======` 和 `>>>>>>> local` 之间是我本地改的那一行。

![git checkout -m：已经 add 的改动，加 -m 也被拒绝](pics/06-shot-switch-git-m-b2.svg)

从图上看：报错是 `cannot continue with staged changes`，退出码 128，仍然在 main 上，index 里还是我 add 的那个版本 `63155f1`。

情形 (d) 加 `-m` 之后怎么收尾，在复制出来的副本里各试了一次（`CB-B7-git-run1.log` 第 264 行起）：

1. `git add src/main.c`：退出码 0，状态变成 `M  src/main.c`，index 里三项合成一项。文件里的冲突标记还在，要自己先改好再 add。
2. `git checkout -- src/main.c` 和 `git restore src/main.c`：都报 `error: path 'src/main.c' is unmerged`，退出码 1，什么都没变。
3. 这时想切回 main：报 `error: you need to resolve your current index first`，退出码 1，仍留在 feature 上。

所以 Git 加了 `-m` 之后，停下的地方和 Subversion 默认的一样：人已经在新分支上，手里是一个带冲突的文件，要先解决。差别是记冲突的地方：Subversion 在文件旁边放三个文件（`.mine`、`.r5`、`.2.r5`），Git 在 index 里放三项。

按三个时刻看 `src/main.c` 的这处改动（两个分支上这个文件不同）：

| 时刻 | Subversion `svn switch` | Git `git checkout` | Git `git checkout -m` |
|---|---|---|---|
| 改完没 add | 合并进去，输出 `G` | 拒绝 | 合并进去；改到同一行就留下冲突 |
| add 完没 commit | 对已经在管的文件没有这个时刻 | 拒绝（第五篇 §5.5.1） | 拒绝，`cannot continue with staged changes` |
| commit 完 | 没有单独测 | 切过去，文件换成目标分支的版本，改动留在原分支的提交里（第五篇 §5.5.1） | 没有测，按上一格不需要 `-m` |

两种默认做法各自的考虑，我没有查到双方文档里直接说明理由的话，下面是我的解读。Subversion 的工作副本本来就经常要把服务器上别人的改动合进自己没提交的改动里（`svn update` 每次都这样），切分支只是把比较的对象换成另一个目录，沿用同一套做法。Git 的提交在本地做，很便宜，所以默认要求你先把改动提交或者存起来再切，切换本身不碰你的改动；要合并就明说（`-m`）。

没有直接看到的：加 `-m` 之后对象个数从 17 变成 23，多出的 6 个对象是什么没有看；`-m` 在代码里走哪条路径没有用调试器跟；`--ours`、`--theirs`、`git reset` 这几种收尾办法没有试。

### §7.4 对照

结论：「两个分支差什么」这件事，Subversion 问服务器，Git 在本地比。因此 Subversion 切分支需要服务器可达，Git 不需要；两边的本地记录都随文件数增长，Subversion 一侧还多一个不随文件数增长的网络往返。遇到本地改动，Subversion 切完再让你处理冲突，Git 先拒绝。

| 比较的项 | Subversion `svn switch` | Git `git checkout` |
|---|---|---|
| 「差什么」的信息从哪来 | 服务器比较两个目录后发回（收 3661 字节，大仓库 2904 字节） | 本机对象库里的两棵树加 index |
| 必须连得上什么 | 服务器 | 本机对象库 |
| 本地重写什么 | `wc.db` 里每个文件一行的 `repos_path`（5101 行里 5100 行）；2 个新原文副本 | 整份 `.git/index`（403070 字节，n = 5000）；`HEAD` 最后改 |
| 本地改动怎么办 | 合并进你的文件，冲突就标出来，切换仍然完成，退出码 0 | 动文件之前逐个路径判断，有一个过不了就整次拒绝，退出码 1 |
| 失败之后剩下什么 | 工作副本已在新分支，留着冲突标记或树冲突，可能有 `.mine`、`.r5`、`.2.r5` 三个多余文件 | 什么都没变：index、HEAD、工作文件和切换前相同 |
| 随项目大小的变化 | 用时 19.1、24.0、46.3 毫秒；网络字节 2904 不变；`wc.db` 写入 241664 到 1146880 字节 | 用时 2.4、4.2、6.0 毫秒；index 写入 8127 到 403070 字节；n = 5000 时系统调用 6043 次 |
| 空目录 | 留下 | 删除 |

这个差别从两条硬条件来。C4·没有人人可写的服务器：Subversion 有一台共用的服务器，工作副本对应它的某一个目录，所以切换就是问服务器要差异；Git 没有这样的前提，两个分支的内容都在本机，比较在本地做。C8·文件上万操作频繁：两边在本地的记录都和文件数成正比，Subversion 改写每个文件的一行，Git 重写整个 index 并 lstat 每个文件；n = 5000 时 Subversion 用 46.3 毫秒，Git 用 6.0 毫秒。这个对应是文章的解读，用时的差别我没有进一步拆开原因。

各自付出的代价：Subversion 每次切换要一次网络往返，并改写数据库里整棵树的行；带着改动切时可能停在有冲突的工作副本里。Git 必须在本机有全部历史，带着改动切时必须先提交或暂存。本次测量在一台机器上、经本机回环网络，真实远程服务器的往返时间不在内。

## §8 合并：记在属性里的版本范围，和有两个父提交的提交

结论：同一段分叉的历史，合并之后两边的六个文件内容完全相同，差别在历史里怎么记「合并过」。Git 把它记成一个有两个 `parent` 行的提交；Subversion 把它记成主干上一个普通版本，加上主干目录上的 `svn:mergeinfo` 属性，属性里写着已合并的版本范围。这一节按实验顺序走：先看两边的历史（§8.1），再看第一次合并（§8.2、§8.3），再看重复合并（§8.4）和冲突（§8.5），最后看 rebase 在 Subversion 一侧的情况（§8.6），§8.7 做总对照。

### §8.1 同一段分叉的历史在两边长什么样

结论：两边用的是同一个小项目、同样的改动内容。Subversion 里是 r1 到 r8 八个版本，版本号全仓库统一编，trunk 和 topic 的改动按时间交错；Git 里是 A、B、M1、M2、T1、T2 六个提交，没有 r1 和 r4 对应的提交。合并之前，两边都是 main（trunk）上有 M1、M2，topic 上有 T1、T2，共同的起点是 B（r3）。

Subversion 一侧是 `svn_mk_diverged` 做出来的：r4 把 trunk 在 r3 的状态复制成 `/branches/topic`，r5、r6 提交在 topic 上，r7、r8 提交在 trunk 上（`C0-setup.log` 第 120 行；`CB-B4-merge-run1.log` 第 1 行）。Git 一侧用第五篇 §6.1 的同一段历史。下表把两边对在一起。

| Subversion 版本 | 提交说明 | 动了哪条路径 | 证据 | Git 提交 |
|---|---|---|---|---|
| r1 | layout | 建 trunk、branches、tags 三个目录 | `FACTS-cmp-setup.md` 第 2 节（`svn_mk_A`） | 没有对应的提交 |
| r2 | A | trunk | `CS-A4-plain.log` 第 20–31 行（trunk 的日志里有 r2） | A `1fc4a4e` |
| r3 | B | trunk（加 docs/guide.md） | 同上 | B `b945320` |
| r4 | branch topic | 新建 `/branches/topic`，来源 `/trunk:3` | `CB-B4-merge-run1.log` 第 127–132 行 | 没有提交；建分支只写一个引用文件，见第五篇 §5.2 |
| r5 | T1: include stdlib | `/branches/topic/src/main.c` | 同上第 120–125 行 | T1 `06dd411` |
| r6 | T2: add extra | `/branches/topic/src/extra.c`（新增） | 同上第 113–118 行 | T2 `8b65486` |
| r7 | M1: readme points to guide | 只在 trunk 的日志里出现 | `CS-A4-plain.log` 第 20–31 行、第 32–45 行 | M1 `cc94b12` |
| r8 | M2: print done | 只在 trunk 的日志里出现 | 同上 | M2 `4f4995a` |

从表上能看到两点。第一，r4 是一个独立的版本，它的内容是一次复制；Git 的 `git branch` 不产生提交（第五篇 §5.2）。第二，trunk 自己的日志是 r8 r7 r3 r2 r1，缺 r4 到 r6；topic 的日志是 r6 r5 r4 r3 r2 r1，其中 r3 r2 r1 是复制之前 trunk 的历史（`CS-A4-plain.log` 第 20–45 行）。r7 和 r8 改了哪个文件，这两个日志没有列，第五篇 §6.1 里同名的 M1 改 README.md、M2 在 src/main.c 里加一行 `puts("done");`，两边的文件内容在 `C0-setup.log` 第 227–243 行逐个核对过，全部相同。

![同一段分叉历史和合并之后：Subversion 的版本序列和 mergeinfo，Git 的提交图](pics/06-merge.svg)

从图上能读出：

1. 合并之前，Subversion 的 trunk 是 r1、r2、r3、r7、r8，topic 是 r1、r2、r3、r4、r5、r6，版本号 r4 到 r6 只出现在 topic 一侧。
2. 第一次合并提交成 r9，是 trunk 上的一个版本，它的 `svn:mergeinfo` 是 `/branches/topic:4-8`。
3. Git 一侧合并提交有两个父提交，一个是 M2（`4f4995a`），一个是 T2（`8b65486`）。
4. 两边合并之后的根目录对象（Git）和六个文件（Subversion 导出后按 Git 的方法算名字）相同，Git 的根目录对象是 `76926bd`。
5. r9 的版本文件里每个节点只有一个 `pred:`，没有第二个前驱字段（`CB-B4-merge-run1.log` 第 211–253 行）。

### §8.2 `svn merge ^/branches/topic` 做了什么

结论：`svn merge` 在 trunk 的工作副本里把 topic 上还没合并的改动当成本地修改做出来，并且给工作副本根目录设上 `svn:mergeinfo` 属性；提交之前，服务器上什么都没有变。执行 `svn commit` 之后才成为 r9，它是一个普通版本，改了三条路径，新增的 `src/extra.c` 记着来源。这一节没有 strace，因为 `svn merge` 没有被抓过系统调用；「提交之前服务器没动」这一点只能用版本号和服务器上的文件来证明。

起点：工作副本在 trunk，已经 update 到 r8（`CB-B4-merge-run1.log` 第 15–20 行），工作文件相当于 M2 那个提交。Git 一侧起点是 main 在 M2。

Subversion 一侧这条命令前后发生的事：

| 步 | 谁做的 | 读写了什么 | 证据 |
|---|---|---|---|
| 1 | 客户端 | 运行 `svn merge ^/branches/topic`，输出 `Merging r4 through r8`，`A src/extra.c`，`U src/main.c`，`Recording mergeinfo ... U .` | `CB-B4-merge-run1.log` 第 33–38 行 |
| 2 | 客户端 | 工作副本变成：根目录 ` M`（属性修改）、`A  + src/extra.c`（新增并带历史）、`M src/main.c` | 同上第 40–43 行 |
| 3 | 客户端 | 根目录属性：`svn:mergeinfo` = `/branches/topic:4-8` | 同上第 64–77 行 |
| 4 | 服务器 | 这一阶段没有写任何东西；证据见下 | 下面的说明 |
| 5 | 客户端和服务器 | `svn commit -m 'merge topic'` 发送 `.`、`src/extra.c`、`src/main.c`，服务器回 `Committed revision 9.` | 同上第 91–97 行 |
| 6 | 服务器 | 新增 `db/revs/0/9`（1645 字节）、`db/revprops/0/9`（103 字节），`db/current` 变成 `9` | 同上第 155–157 行 |

第 4 步的证据要说明白。第一次合并的日志里，`db/current` 只在提交之后打印过一次，值是 9（第 155–156 行），提交前没有打印。可以直接看到的是两点：提交得到的版本号是 9，也就是 r8 的下一个，说明合并命令没有自己产生版本；第三次合并（§8.4）在提交之前打印过 `db/current`，值仍是 11（`CB-B4-again-run1.log` 第 133–134 行）。合并命令要读 `^/branches/topic` 的内容，所以它一定和服务器通了信，这一点我没有用 strace 看到。我看到的只有服务器上的版本号没有因为 `svn merge` 增加。

合并之后、提交之前，三个时刻在两边各存在哪里：

| 时刻 | Subversion | Git |
|---|---|---|
| 改完没 add | 合并之前工作副本是 r8 的内容 | 合并之前 main 在 M2，工作目录是 M2 的内容 |
| add 完没 commit | 不存在这个时刻：合并的结果就是工作副本里的本地修改（` M .`、`A +`、`M`），属性也在工作副本里，没有单独的暂存区域 | 也不存在停留的时刻：无冲突时，同一条 `git merge` 里先把结果写进 index 和工作目录，随后在同一个命令里建合并提交（第五篇 §6.2.6、§6.2.7） |
| commit 完 | `svn commit` 之后是 r9 | 合并命令结束时 main 指向新的合并提交，两个父提交（第五篇 §6.2.7） |

文档怎么说。书里讲合并结果的性质：

> When the command is done, the results are no different than if you had hand-edited the files or run various svn add or svn delete commands yourself. If you like the results, you can commit them.

意思是：命令做完之后，结果和你自己手工改文件、手工 `svn add`、`svn delete` 没有区别；满意就提交。
来源：Version Control with Subversion 1.7，第 4 章 Advanced Merging，https://svnbook.red-bean.com/en/1.7/svn.branchmerge.advanced.html；存档 `S-11-svnbook-advanced-merging.txt` 第 79 行。

书里讲合并记录放在哪里：

> The basic mechanism Subversion uses to track changesets—that is, which changes have been merged to which branches—is by recording data in versioned properties. Specifically, merge data is tracked in the svn:mergeinfo property attached to files and directories.

意思是：Subversion 跟踪哪些改动已合并到哪些分支，基本办法是把数据记在有版本的属性里，具体就是附在文件和目录上的 `svn:mergeinfo` 属性。
来源：Version Control with Subversion 1.7，第 4 章 Basic Merging，https://svnbook.red-bean.com/en/1.7/svn.branchmerge.basicmerging.html；存档 `S-06-svnbook-basicmerging.txt` 第 209 行。

![svn merge 的输出和 status](pics/06-shot-merge-first.svg)

从图上看：输出里先是「Merging r4 through r8」，再是 `A src/extra.c`、`U src/main.c`，最后是 `Recording mergeinfo` 和 ` U   .`；`svn status` 的第一行是 ` M      .`，下一张图里的 `svn diff` 显示这一行对应的是根目录上的属性改动。

![合并之后、提交之前的属性变化和 propget](pics/06-shot-merge-mergeinfo.svg)

从图上看：`svn diff` 在 `.` 上显示 `Added: svn:mergeinfo`，内容是 `Merged /branches/topic:r4-8`；`svn propget svn:mergeinfo .` 打印 `/branches/topic:4-8`。

提交之后，r9 里是什么：

| 项 | 内容 | 证据 |
|---|---|---|
| 改动的路径 | `M /trunk`、`A /trunk/src/extra.c (from /branches/topic/src/extra.c:8)`、`M /trunk/src/main.c` | `CB-B4-merge-run1.log` 第 105–109 行 |
| `svnlook changed` | `_U  trunk/`、`A   trunk/src/extra.c`、`U   trunk/src/main.c`；加 `--copy-info` 后 extra.c 是 `A +`，来源 `branches/topic/src/extra.c:r8` | 第 163–171 行 |
| 属性 | `svnlook proplist -v -r 9 /trunk` 有 `svn:mergeinfo` = `/branches/topic:4-8`；r8 的 /trunk 没有属性 | 第 179–184 行 |
| 版本文件 `db/revs/0/9` | 1645 字节，文本部分里 `trunk/src/extra.c` 的节点有 `copyfrom: 8 /branches/topic/src/extra.c`；`/trunk` 的节点有 `props:`、`minfo-cnt: 1`、`minfo-here: y` 三行；根节点有 `minfo-cnt: 1` | 第 208–218 行、第 251–260 行、第 265–272 行 |
| 前驱字段 | 每个节点只有一个 `pred:`，是该路径上一个版本的节点；没有名为 parent 或第二前驱的字段 | 第 211–213 行、第 219–221 行、第 234–236 行、第 251–253 行 |
| 导出的变更记录 | `svnadmin dump --incremental -r 9`：`svn:mergeinfo` 写在 `Node-path: trunk` 上；`trunk/src/extra.c` 是 `Node-action: add` 加 `Node-copyfrom-rev: 8` 和 `Node-copyfrom-path: branches/topic/src/extra.c` | 第 310–327 行 |

![r9 在仓库里留下的变更路径和属性](pics/06-shot-merge-r9.svg)

从图上看：`svnlook changed` 的第一行是 `_U  trunk/`，下面 `/trunk` 的属性列表里只有 `svn:mergeinfo`；extra.c 一行是 `A +`，下一行写着来自 `branches/topic/src/extra.c:r8`；属性值是 `/branches/topic:4-8`。

`minfo-cnt`、`minfo-here` 这两行，资料报告里没有收，我在存档的 FSFS 结构文档里另外找到了说明：

> minfo-cnt The number of nodes under (and including) this node which have svn:mergeinfo. minfo-here Exists if this node itself has svn:mergeinfo.

意思是：`minfo-cnt` 是这个节点及其下面有 `svn:mergeinfo` 的节点个数；`minfo-here` 在这个节点自己有 `svn:mergeinfo` 时出现。
来源：Subversion 源码树 subversion/libsvn_fs_fs/structure（trunk），https://raw.githubusercontent.com/apache/subversion/trunk/subversion/libsvn_fs_fs/structure；存档 `S-25-fsfs-structure.txt` 第 579–581 行。

这和实验对得上：`/trunk` 节点有属性，所以有 `minfo-here: y`，它和根节点的 `minfo-cnt` 都是 1（`CB-B4-merge-run1.log` 第 259–260 行、第 272 行）。`pred:` 的含义，文档里有一句：

> The predecessor of a node-rev crosses both soft and true copies; together with the count field, it allows efficient determination of the base for skip-deltas.

意思是：node-rev 的前驱跨过软复制和真复制；它和 `count` 字段一起，让 skip-delta 的基准能被高效确定。
来源：Subversion 源码树 subversion/libsvn_fs_fs/structure（trunk），https://raw.githubusercontent.com/apache/subversion/trunk/subversion/libsvn_fs_fs/structure；存档 `S-25-fsfs-structure.txt` 第 593–595 行。

这句话说的是同一条路径上的前驱（node-rev 是某条路径在某个版本里的一份记录）。实验里看到的是：每个节点只有一个 `pred:`，没有第二个。我的解读是，版本文件里没有地方记「这个版本合并了另一条线」，这件事只记在属性里。

合并跟踪什么时候出现的，官方书的版本说明写：

> Release 1.5 took much longer to finish than prior releases, but the headliner feature was gigantic: semi-automated tracking of branching and merging.

意思是：1.5 版比之前的版本花了长得多的时间才完成，主打功能很大：分支和合并的半自动跟踪。
来源：Version Control with Subversion（nightly，对应 1.8），https://svnbook.red-bean.com/nightly/en/svn.intro.whatis.html；存档 `U-01-svnbook-whatis.txt` 第 379–381 行。

资料报告里有两条「没有查到」，这里照写。N4：书里没有一句话明说「merge 的结果就是普通提交、没有特殊的合并对象」；书里的说法是 merge 的结果与手工编辑无异、合并后用普通 `svn commit` 提交、合并记录放在 `svn:mergeinfo` 属性里（上面两条引文是这些说法的原文）。所以「r9 是普通版本」是我对实验结果的描述：它的版本文件结构与别的版本相同，只多了属性和 `copyfrom`。N5：书里没有一句集中说明「共同祖先怎么计算」的话；书里给的是，不带范围的 `svn merge` 合并「还没合并过的全部改动」（§8.4 引了这句），完整形式则由用户自己给出两棵树。所以 Subversion 一侧「下一次合并怎么确定起点」的内部算法，我没有文档依据，只能写实验看到的结果。

Git 一侧对应的事，第五篇已经读过源码：`git merge topic` 求出共同祖先 B，三棵树合并，写出结果树 `76926bd`，建一个两个父提交的提交，改 main 分支文件（第五篇 §6.2.1 到 §6.2.7）。同一条命令在对照实验里的输出是 `Merge made by the 'ort' strategy.`（`CB-B4-merge-run1.log` 第 353 行）。

### §8.3 内容一样，记法不同

结论：合并之后两边的六个文件内容相同，Git 的根目录对象是 `76926bd`，Subversion 的六个文件导出后算出的文件对象名与 Git 的全部相同。差别只在历史里怎么记「topic 被合并过」：Git 在合并提交里写两个 `parent`；Subversion 在 trunk 目录的属性里写版本范围，查询时由 `svn log -g` 和 `svn mergeinfo` 从属性里算出来。这一差别对应 C5·历史必然分叉 和 C2·版本要记来源。

内容比较的做法：Git 一侧在 main 上 `git merge --no-edit topic`，Subversion 一侧导出 trunk 的 r9，对每个文件做 `git hash-object`，和 Git 合并结果里同一路径的文件对象名逐个比较（`CB-B4-merge-run1.log` 第 349–393 行）。

| 路径 | 文件对象名（前 7 位） | 比较 |
|---|---|---|
| README.md | `1c42d6b` | 相同 |
| docs/guide.md | `b87e30d` | 相同 |
| src/extra.c | `184c0e1` | 相同 |
| src/main.c | `a11cb3a` | 相同 |
| src/util.c | `1d32fe6` | 相同 |
| src/util.h | `6295ab9` | 相同 |

数据来自 `CB-B4-merge-run1.log` 第 387–392 行；Git 的根目录对象是 `76926bd`（第 369–370 行），合并提交有两个 `parent` 行，是 `4f4995a` 和 `8b65486`（第 372–374 行）。合并提交的名字两次运行不同（`30ffc06` 与 `68851ed`），因为提交里带当前时间；目录对象在两次运行里都是 `76926bd`（`FACTS-cmp-branch.md` 第 0 节）。

两边对「这次合并」怎么记，并排看：

| 项 | Subversion | Git | 差在哪 |
|---|---|---|---|
| 「topic 被合并过」这个事实存在哪里 | trunk 目录节点上的 `svn:mergeinfo` 属性，值 `/branches/topic:4-8`（`CB-B4-merge-run1.log` 第 179–182 行） | 合并提交对象里的两个 `parent` 行（第 372–374 行；第五篇 §6.2.7） | Git 记在提交里，Subversion 记在目录的属性里 |
| 合并提交本身 | r9：trunk 上的普通版本，改了 `/trunk`、`src/extra.c`、`src/main.c` | 一个提交，目录对象 `76926bd` | 两边都建了一个新版本；Git 的那个版本知道自己有两个来源 |
| 版本文件或提交对象里有没有第二个前驱 | 没有：每个节点一个 `pred:`（第 211–253 行） | 有：`parent` 出现两次 | 无法从 r9 本身读出它合并过什么 |
| 新增文件记不记来源 | 记：`copyfrom: 8 /branches/topic/src/extra.c`（第 217 行） | 文件对象只按内容命名，没有来源字段 | Subversion 记的是路径的复制来源，Git 不记文件级来源 |
| 下一次合并怎么知道从哪开始 | 读 trunk 上的 `svn:mergeinfo`；文档说 `svn merge URL` 合并「还没合并过的」改动（§8.4 引文）；内部算法没有查到文档出处 | `repo_get_merge_bases` 从两个分支头顺着父提交往回走求共同祖先（第五篇 §6.2.2） | Git 靠提交图，Subversion 靠属性里的范围 |
| 工具问「X 是不是已经包含在 Y 里」 | `svn mergeinfo --show-revs merged` 列 r4 r5 r6，`eligible` 为空（第 135–141 行）；`svn log -g` 在 r4、r5、r6 下写 `Merged via: r9`（第 113–130 行） | `reduce_parents` 检查对方的头是否互相包含，条件在 builtin/merge.c:1643–1645（第五篇 §6.2.1 第 3 步、§6.2.2） | 两边都能回答；Subversion 的答案由属性算出，Git 的由父提交链算出 |
| 属性或提交放在哪次提交里 | 属性随 r9 提交，r8 的 `/trunk` 没有这个属性（第 183–184 行） | 合并提交自己 | 无 |

表里 Subversion 一栏有一处需要单独指出：`svn:mergeinfo` 的值是 `4-8`，而 `svn mergeinfo --show-revs merged` 只列 r4、r5、r6（第 71 行、第 135–139 行）。r7、r8 是 trunk 自己的版本，不在 topic 上。这两个数字不同的原因，我没有在资料报告里找到文档出处，只记录这个现象。

这个差别从哪条硬条件来。C5·历史必然分叉：两条线分叉之后迟早要合，合并之后要把「两条线合过」记下来。Git 把它记进新提交的父提交列表，代价是每个提交对象多一行，且求共同祖先要走一遍提交图。Subversion 的版本号是一条全仓库的序列（r1 到 r9，没有分叉的概念），版本文件里每个节点只有一个前驱，所以合并记录只能放在另一处，也就是目录属性；代价是它要靠一个附加的属性维护，且会出现 §8.4 里那种范围变化。C2·版本要记来源：Git 的来源记在提交里，是提交之间的关系；Subversion 的来源在 r9 里记了两种，路径的复制来源（`copyfrom`，用于新增的文件）和合并范围（属性），两者都不是「这个版本的第二个前驱」。

#### §8.3.1 把「合过」记在哪，用例子再说一遍

结论：合并做完以后，以后的命令需要能回答一个问题：topic 上的改动是不是已经进了主线。Git 把答案写在合并出来的那个提交自己身上，它的文本里有两行 `parent`。Subversion 的合并出来的那个版本自己身上没有这条信息，答案写在 `/trunk` 这个目录的一个属性里，内容是「分支的第几到第几个版本已经合进来了」。

这一节是你看了提问之后说不清楚，我补的。提问是：合并之后两边文件内容一样，那「这两条线合过」这件事，Git 记在哪里，Subversion 记在哪里。你的回答原话：

> 这个问题不清楚

原来的 §8.3 一上来就是对照表，没有先说清「为什么要记」和「记下来的东西长什么样」。这里按顺序说。

先说为什么要记。合并之前有两条线：主线上有 M1、M2，topic 上有 T1、T2。合并之后主线上的文件里已经有了 T1、T2 的改动。光看文件看不出这些改动是从 topic 来的。如果不另外记一笔，下次再合并 topic 时，工具不知道 T1、T2 已经合过，会把它们再合一遍。所以两边都要在某个地方记下「topic 的这些改动已经在主线里了」。

Git 记在哪。合并产生一个新提交。把这个提交对象打印出来，头几行是这样：

![Git 的合并提交：两行 parent](pics/06-shot-merge-git-parents.svg)

从图上看：`tree` 一行是合并结果的根目录对象；下面有两行 `parent`，第一行 `4f4995a` 是合并前主线的最新提交 M2，第二行 `8b65486` 是 topic 的最新提交 T2。

普通的提交只有一行 `parent`。这个提交有两行，意思是它从两个提交来。「合过」这件事就是这第二行。以后要问 topic 合进来没有，Git 从主线最新的提交出发，顺着 `parent` 一行一行往回走，能走到 T2，就是合过了（第五篇 §6.2.2）。

Subversion 记在哪。合并之后提交，得到 r9。r9 是主干上的一个版本，它改了三个路径，这和平常改三个文件提交一次没有区别；它的版本文件里每个节点只有一个前一版，没有「第二个来源」这样的字段（§8.2）。「合过」记在另一个地方：

![Subversion 的 r9：/trunk 目录上的 svn:mergeinfo 属性](pics/06-shot-merge-svn-prop.svg)

从图上看：r9 里 `/trunk` 这个目录有一个属性 `svn:mergeinfo`，值是 `/branches/topic:4-8`；上一个版本 r8 里 `/trunk` 没有这个属性。

属性是 Subversion 里挂在文件或目录上的一小段带版本的附加信息。`/branches/topic:4-8` 的意思是：`/branches/topic` 这条路径上第 4 到第 8 个版本的改动，已经合进这个目录了。以后要问 topic 合进来没有，`svn mergeinfo` 这条命令读这个属性来回答：它列出已经合过的是 r4、r5、r6（`CB-B4-merge-run1.log` 第 135–139 行）。

两边放在一起：

| | Git | Subversion |
|---|---|---|
| 合并产生了什么 | 一个新提交 `9d364d2` | 一个新版本 r9 |
| 「合过」写在哪 | 这个提交自己的文本里：第二行 `parent 8b65486` | `/trunk` 目录的属性里：`svn:mergeinfo` = `/branches/topic:4-8` |
| 写的是什么 | 另一条线的最新提交是谁 | 另一条线的第几到第几个版本合过了 |
| 以后怎么查 | 顺着 `parent` 往回走 | 读属性里的版本范围 |

为什么两边记法不同。Git 的提交对象里本来就有 `parent` 这一栏，写一行还是写两行都行，历史是提交连成的一张图。Subversion 的历史是一串编了号的版本，r9 的前一个就是 r8，一个版本没有地方写「我还有另一个来源」，所以只能把这条信息放到版本之外，挂在目录上。这是我的解读，依据是 §8.2 看到的版本文件内容和 §3.1 引的设计目标（每次提交一个整棵树的版本号）。

记法不同带来的一个看得见的差别在下一节：topic 没有新改动时再合并一次，Git 什么都不产生，Subversion 的属性会从 `4-8` 变成别的范围，要再提交一次。

### §8.4 再合并一次、再一次

结论：第二次合并只带来新版本的改动（新增 `src/more.c`），但输出和属性里的范围从 r9 起，属性从 `4-8` 变成 `4-10`；第三次合并 topic 上没有新提交，仍然把属性改成 `4-11`，工作副本显示 ` M .`；提交成 r12 之后，第四次合并又把属性改成 `4-12`。我原先预测第三次什么也不做，实测不是。资料报告里没有对这个现象的说明，这里只记录。

场景：r9 是第一次合并（静默提交），r10 是 topic 上新增 `src/more.c`（`CB-B4-again-run1.log` 第 1–14 行）。

| 次 | 命令输出 | 工作副本状态 | mergeinfo | 提交 | 证据 |
|---|---|---|---|---|---|
| 第二次 | `Merging r9 through r10`，`A src/more.c`，`Recording mergeinfo for merge of r9 through r10` | ` M .`、`A + src/more.c` | `4-8` → `4-10` | r11，`db/revs/0/11` 1324 字节，`svnlook changed` 为 `_U trunk/`、`A trunk/src/more.c` | 第 34–43 行、第 59–66 行、第 102–105 行 |
| 第三次（topic 没有新提交） | 只有 `Recording mergeinfo for merge of r11`，没有文件行 | ` M .` | `4-10` → `4-11` | 先不提交，`db/current` 仍是 11；之后提交为 r12，`db/revs/0/12` 698 字节，`svnlook changed` 只有 `_U trunk/` | 第 108–134 行、第 137–148 行 |
| 第四次 | 只有 `Recording mergeinfo for merge of r12` | ` M .` | `4-11` → `4-12` | 没有再提交 | 第 149–157 行 |

![第三次合并：topic 上没有新提交，属性仍然被改](pics/06-shot-merge-third.svg)

从图上看：输出里没有任何 `A`、`U` 行，只有 `Recording mergeinfo for merge of r11 into '.'`；`svn status` 是 ` M      .`；`svn diff` 只显示属性变化 `Merged /branches/topic:r11`；打印的 `db/current` 是 `11`。

几点按观察写。第二次合并的范围从 r9 开始，r9 是 trunk 上第一次合并的提交本身，不是 topic 上的版本；mergeinfo 的范围上限随每次合并跟着 trunk 的最新版本号走（10、11、12）。第二次之后 `svn mergeinfo --show-revs merged` 是 r4 r5 r6 r10，`eligible` 为空（第 76–83 行）。这些范围为什么这样算，我没有文档依据。

文档对这条命令的说法是：

> This basic syntax—svn merge URL—tells Subversion to merge all changes which have not been previously merged from the URL to the current working directory (which is typically the root of your working copy).

意思是：`svn merge URL` 这个基本写法，告诉 Subversion 把还没合并过的所有改动，从该 URL 合并到当前工作目录（通常是工作副本的根目录）。
来源：Version Control with Subversion 1.7，第 4 章 Basic Merging，https://svnbook.red-bean.com/en/1.7/svn.branchmerge.basicmerging.html；存档 `S-06-svnbook-basicmerging.txt` 第 33 行。

这句话和第三次的结果没有矛盾：没有新改动可合，文件没有变化。属性仍被改写，文档没有解释，我也没有继续查。

我原先的预测：新提交之后再合并只合并新版本的改动；topic 没有新提交时，第三次合并什么也不做。
实测：第二次对（只有 `A src/more.c`）；第三次不是什么也不做，属性变成 `4-11`，status 为 ` M .`，提交成 r12（`CB-B4-again-run1.log` 第 108–148 行），第四次又变成 `4-12`（第 149–157 行）。
结论改成：Subversion 的重复合并即使没有任何文件改动，也会改属性，并且每次改动需要提交成一个新版本，才不会留在工作副本里。

Git 一侧对应的情形是补跑的（`CB-B6-git-run1.log`）。第一次 `git merge topic` 得到合并提交 `9d364d2`（第 14–21 行）。topic 没有新提交时再执行一次 `git merge topic`：

1. 输出只有一行 `Already up to date.`，退出码 0（第 30–31 行）。
2. main 指向的提交、对象个数（30）、index 的校验值、`logs/HEAD` 的行数（9）前后都没变（第 23–27 行和第 33–37 行）。
3. 变了的只有 `.git/ORIG_HEAD`：内容从 `4f4995a` 变成 `9d364d2`。系统调用里这条命令写过的文件只有 `ORIG_HEAD.lock`，41 字节，再改名成 `ORIG_HEAD`（第 79–84 行）。这和第五篇 §6.2.2 读到的一致：`cmd_merge` 在做任何判断之前先写 `ORIG_HEAD`。
4. 没有新提交，没有新对象，历史没有变化。

之后在 topic 上再加一个提交 T4，再合并一次：输出 `Merge made by the 'ort' strategy.`，新的合并提交有两个 `parent` 行，一个是上一次的合并提交 `9d364d2`，一个是 T4（`65d2617`）（第 156–164 行）。

![Git 重复合并：没有新内容时只打印 Already up to date，只有 ORIG_HEAD 变了](pics/06-shot-merge-git-again.svg)

从图上看：第二次合并前后各打印的五行状态里，只有 `ORIG_HEAD` 那一行不同；命令输出是 `Already up to date.`。

两边并排：topic 没有新内容时再合并一次，Subversion 的工作副本里多出一处属性改动，要提交成一个新版本才消掉；Git 什么都不产生。这来自记法的不同：Git 判断「对方是不是已经包含在我这里」只要沿着父提交走一遍（第五篇 §6.2.2 的判断链，builtin/merge.c:1643–1645），不需要另外记录；Subversion 的属性里记的是版本范围，主干每多一个版本，这个范围的上限就可以往后挪一次。后半句是我按 §8.4 表里的数（`4-10`、`4-11`、`4-12`）读出来的，没有文档出处。

### §8.5 冲突时各自停在什么状态

结论：两边都是 trunk（main）和 topic 都改了 README.md 第 1 行。Subversion 把冲突的三个版本写成 README.md 旁边的三个文件，README.md 里加标记，属性和其他文件的合并结果照常放进工作副本，命令退出码是 0，提交被拒绝；Git 把三个版本放进 index 的编号 1、2、3，靠 `MERGE_HEAD` 记着合并进行到一半，命令退出码是 1。收尾和放弃的办法不同：Subversion 用 `svn resolve --accept working` 加提交、或 `svn revert -R .`；Git 用 `git add` 加提交、或 `git merge --abort`。

场景：r9 是 topic 上的 T3，r10 是 trunk 上的 M3，两边都改了 README.md 第 1 行（`CB-B4-conf-run1.log` 第 1–17 行）。命令是 `svn merge ^/branches/topic --non-interactive`。

| 项 | Subversion | Git |
|---|---|---|
| 命令输出 | `C    README.md`、`A    src/extra.c`、`U    src/main.c`，`Summary of conflicts: Text conflicts: 1`（第 20–28 行） | `CONFLICT (content): Merge conflict in README.md`（第五篇 §6.6） |
| 退出码 | 0（第 29 行） | 1（第五篇 §6.6） |
| 冲突的三个版本放在哪 | README.md 旁边三个未纳入版本控制的文件：`README.md.merge-left.r3`（46 字节，`# demo` 版）、`README.md.merge-right.r10`（54 字节，`# demo (topic)` 版）、`README.md.working`（73 字节，`# demo (main)` 版）（第 33–35 行、第 43–46 行、第 61–74 行） | index 里 README.md 三项：1 = `b303e74`（共同祖先）、2 = `e662302`（我方）、3 = `e07afc8`（对方）（第五篇 §6.6） |
| 工作目录里的 README.md | 168 字节，带 `<<<<<<< .working`、`||||||| .merge-left.r3`、`=======`、`>>>>>>> .merge-right.r10`（第 49–56 行） | 带 `<<<<<<< HEAD`、`=======`、`>>>>>>> topic`（第五篇 §6.6） |
| 记着「正在合并」的东西 | 根目录上的 `svn:mergeinfo` 已经设为 `4-10`（第 81–95 行）；没有单独的状态文件 | `MERGE_HEAD`（`5d64452`）、`MERGE_MODE`、`MERGE_MSG`、`AUTO_MERGE`（第五篇 §6.6） |
| 其他文件的合并结果 | `A + src/extra.c`、`M src/main.c` 已在工作副本里（第 36–37 行） | `src/extra.c`、`src/main.c` 在 index 里已是编号 0（第五篇 §6.6） |
| HEAD 与分支（版本） | 版本号没变，工作副本仍是 r10；服务器没有新版本（此日志在提交前没有打印 `db/current`，这一点见下） | HEAD 仍是 `ref: refs/heads/main`，main 仍是 `de8f579` |

「服务器没有新版本」这一格，冲突日志里没有直接打印 `db/current`，我能写的是：工作副本的版本号仍是 10（第 9–10 行，命令之后没有再打印），收尾办法 1 里的提交得到 r11（第 125 行），说明提交之前最新的版本是 r10。

![有冲突的 svn merge：输出、status 和旁边的文件](pics/06-shot-merge-conflict.svg)

从图上看：`svn status` 里 README.md 是 `C`，旁边三个文件前面是 `?`；`ls -l` 里 README.md 是 168 字节，旁边三个文件是 46、54、73 字节；输出结尾是 `Text conflicts: 1`。

收尾办法一，改好之后提交（在 `cp -a` 出的副本里做，`CB-B4-conf-run1.log` 第 97–150 行）：

1. 手工把 README.md 改成没有标记的内容，直接 `svn commit`，得到 `svn: E155015: Commit failed (details follow):` 和 `Aborting commit: '<RUN>/fin/README.md' remains in conflict`，退出码 1（第 100–103 行）。
2. `svn resolve --accept working README.md`，输出 `Merge conflicts in 'README.md' marked as resolved.`，退出码 0；`svn status` 变成 ` M .`、`M README.md`、`A + src/extra.c`、`M src/main.c`，三个附带文件消失（第 105–117 行）。
3. 再 `svn commit`，得到 `Committed revision 11.`，改了 `/trunk`、`/trunk/README.md`、`/trunk/src/extra.c`（带 `from /branches/topic/src/extra.c:10`）、`/trunk/src/main.c`；`svn:mergeinfo` 是 `4-10`，`eligible` 为空（第 118–149 行）。

![冲突的提交被拒、resolve 之后再提交](pics/06-shot-merge-resolve.svg)

从图上看：第一次 `svn commit` 之后是 `E155015`，退出码 1；`svn resolve` 之后 `svn status` 里 README.md 变成 `M`，不再有 `C`，旁边的文件不见了。

收尾办法二，放弃（另一个 `cp -a` 副本，第 151–182 行）：`svn revert -R .` 输出 `Reverted '.'`、`Reverted 'src/main.c'`、`Reverted 'src/extra.c'`、`Reverted 'README.md'`；`svn status` 为空；README.md 回到 `# demo (main)`；`src/extra.c` 不在；再 `svn propget svn:mergeinfo .` 得到 `W200017: Property 'svn:mergeinfo' not found`，退出码 1。

Git 一侧的收尾（第五篇 §6.6）：继续，是 `git add README.md`（编号 1、2、3 合成编号 0）再 `git commit --no-edit`，得到有两个父提交的提交 `bb3ff63`，`MERGE_HEAD`、`MERGE_MODE`、`MERGE_MSG`、`AUTO_MERGE` 被删；放弃，是 `git merge --abort`，在同一个进程里调 `cmd_reset("reset --merge")`（builtin/merge.c:1416–1445），README.md、src/main.c 恢复，src/extra.c 删除，HEAD 仍是 `de8f579`。

「冲突没解决就提交」这一点，Git 一侧是补跑的（`CB-B6-git-run1.log` 第 185–265 行）。冲突之后直接 `git commit -m 'try'`：打印 `error: Committing is not possible because you have unmerged files.` 和 `fatal: Exiting because of an unresolved conflict.`，退出码 128；状态、index 里的三项、`MERGE_HEAD` 都没变（第 202–222 行）。把 `README.md` 手工改成没有冲突标记的内容但不 `git add`，再提交，结果一样，退出码 128（第 229–249 行）。用 `git commit -a` 才提交成功，新提交有两个 `parent` 行，`MERGE_HEAD` 消失（第 250–265 行）。所以两边都不让带着没解决的冲突提交：Subversion 看的是工作副本里这个文件的冲突标志，要 `svn resolve` 才清掉；Git 看的是 index 里有没有编号 1、2、3 的条目，要 `git add`（或 `git commit -a`）才合成编号 0。

三个时刻对这一节的意思：冲突时，Subversion 的「合并结果」全在工作副本里，没有进入任何别的区域，所以放弃只需要 `svn revert -R .`，把工作副本里本地修改和属性一起还原（还原属性的证据是第 178–181 行）；Git 的合并结果已经写进 index 和工作目录，放弃要用 `git merge --abort` 同时还原两处。

### §8.6 没有对应物的那一样：rebase

结论：Subversion 的 `svn help` 命令列表里没有 rebase、replay、reintegrate 这类名字，这是我观察到的全部；文档对分支之间改动怎么搬的说法是 `svn merge`，以及 1.8 起不再需要 `--reintegrate` 选项。这个差别从两边的版本模型来：Git 的每个提交只指向自己的父提交，所以可以把一个提交的改动在别的父提交上再做一遍，建出新提交；Subversion 的版本是一条全仓库的序列，编号是上一个版本加 1，没有「在另一个前驱上重新记一次」的位置。

观察到的：`svn help` 列出的子命令是 add、auth、blame、cat、changelist、checkout、cleanup、commit、copy、delete、diff、export、help、import、info、list、lock、log、merge、mergeinfo、mkdir、move、patch、propdel、propedit、propget、proplist、propset、relocate、resolve、resolved、revert、status、switch、unlock、update、upgrade（`CB-B4-help.log` 第 16–53 行）；对这个输出做 `grep -i 'rebase\|replay\|reintegrate'`，没有匹配，grep 退出码 1（第 100–101 行）。命令列表里没有这些名字，只说明 `svn help` 的这一页没有；我没有读文档判断 Subversion 有没有别的办法达到同样结果，也没有试别的命令名。

文档里和「搬改动」有关的说法有两处。一处是 `svn merge URL` 合并还没合并过的改动（§8.4 已引）。另一处是 1.8 的发布说明：

> During merges which merge all eligible revisions from another branch, Subversion 1.8 will automatically decide whether or not the merge is reintegrating a branch. Therefore, reintegrating a branch does no longer require the --reintegrate option for correct operation.

意思是：在合并另一个分支全部可合并版本的合并中，1.8 自动判断这次合并是不是把分支合回主干，所以合回主干不再需要 `--reintegrate` 选项。
来源：Apache Subversion 1.8 Release Notes，https://subversion.apache.org/docs/release-notes/1.8.html；存档 `S-46-relnotes-1.8.txt` 第 203 行。

同一份发布说明里，自动合回主干仍然检查三件事：工作副本不能是混合版本、不能有被 switch 的子树、已合并的版本范围不能有间隙（`S-46-relnotes-1.8.txt` 第 207–209 行）。这几条是对「合并回主干」的限制，与重放提交无关，这里不展开。

Git 一侧：`git rebase main` 一次搬一个提交，搬 T1 时用 T1 的父提交 B 当共同祖先，搬 T2 时用旧 T1 当共同祖先，每个新提交只有一个父提交，作者行照抄原提交（第五篇 §6.4、§6.4.5.1、§6.5）。能这样做，是因为提交对象里每个提交都写着自己的父提交，改动的比较对象是「它和它的父提交」，换一个父提交就能再做一遍。

Subversion 一侧，版本模型是这样的：

> Each revision is assigned a unique natural number, one greater than the number assigned to the previous revision.

意思是：每个版本分到一个唯一的自然数，比上一个版本的号大 1。
来源：Version Control with Subversion 1.7，第 1 章 Version Control the Subversion Way，https://svnbook.red-bean.com/en/1.7/svn.basic.in-action.html；存档 `S-03-svnbook-in-action.txt` 第 13 行。

实验里看到的和这句一致：合并提交是 r9，不是 r4 到 r8 里的任何一个（`CB-B4-merge-run1.log` 第 97 行）。下面是我的解读，没有文档直接说：版本号由「上一个版本加 1」决定，所以一个已经提交的改动不能搬到另一个版本后面「重新成为一个版本」；要在别的线上得到同样的改动，只能在那条线上用 `svn merge` 做出新的本地修改，再提交成新的版本号。`svn merge -c` 之类摘取单个版本的用法，资料报告里没有引文，我没有写。

### §8.7 对照

结论：合并这一件事，两边在内容上给出同样的结果，在历史上记法不同。Git 的合并信息在提交对象里，Subversion 的在目录属性里；Git 有搬提交的 rebase，Subversion 的命令列表里没有。官方文档和开发者也写过合并是 Subversion 较弱的地方。这对应 C5·历史必然分叉 和 C2·版本要记来源。

| 项 | Subversion | Git | 差在哪 |
|---|---|---|---|
| 合并结果的内容 | 六个文件的对象名与 Git 全部相同（`CB-B4-merge-run1.log` 第 387–392 行） | 根目录对象 `76926bd` | 内容相同 |
| 合并之后的版本 | r9，trunk 上的普通版本，改了三条路径 | 合并提交，两个 `parent` | 记法不同 |
| 合并历史记在哪 | 目录属性 `svn:mergeinfo`，如 `/branches/topic:4-8` | 父提交列表 | 一边在属性里，一边在提交对象里 |
| 新增文件的来源 | `copyfrom: 8 /branches/topic/src/extra.c` | 不记文件级来源 | Subversion 记路径复制 |
| 再合并一次 | 范围变大，没有新改动时属性仍变（`4-10`、`4-11`、`4-12`），要再提交一个版本 | 没有新内容时打印 `Already up to date.`，不产生提交，只改写 `ORIG_HEAD` | Subversion 多出只改属性的版本，Git 的历史不变 |
| 冲突时 | 旁边三个文件，退出码 0，没解决就提交被拒（`E155015`） | index 三项、`MERGE_HEAD`，退出码 1，没解决就提交被拒（退出码 128） | 停下的状态不同，都不让带着冲突提交 |
| 收尾 / 放弃 | `svn resolve --accept working` 加提交；`svn revert -R .` | `git add` 加提交；`git merge --abort` | 命令不同 |
| rebase | `svn help` 列表里没有（第 100–101 行） | `git rebase`，逐个提交搬（第五篇 §6.4） | Git 有，Subversion 命令列表里没有 |

我的解读是：Git 的每台机器上都有完整的提交，没有一台共同的服务器可以查，所以两条线怎么分又怎么合要写在提交自己里面，这对应 C5·历史必然分叉；每个提交都记父提交，这对应 C2·版本要记来源。Subversion 一侧有一台大家都连得上的服务器，版本号由服务器写出（新号码 9 先出现在服务器写 `db/current` 的临时文件里，后出现在发给客户端的回复里，`CS-A4-strace.log` 第 15–17 行、第 21 行），历史是一条序列（C6·版本名没人发号 在这里不构成约束，因为服务器发号），分叉的两条线由路径区分，版本之间没有「第二个前驱」，所以合并过什么只能另记，记在属性里。代价各自不同：Git 的提交图要走一遍才能知道共同祖先，Subversion 的属性要在每次合并时维护，并且会出现 §8.4 里没有改动也要改属性的情形。

关于「合并是 Subversion 较弱的地方」，只引当事人和官方文档的原话，不加我的判断。2005 年欧洲 OSCON 版本控制 BOF 的记录里，用户对 Subversion 的第一条抱怨是：

> Lack of easy merging. One wants to type "svn merge SRC DST", but instead, one must type "svn merge -rX:Y URL WC".

意思是：缺少简单的合并。人想输入 `svn merge SRC DST`，实际上要输入 `svn merge -rX:Y URL WC`。
来源：Subversion 源码树 notes/EuroOSCON-2005-vc-bof.txt（Version Control BOF，EuroOSCON，2005-10-18），https://svn.apache.org/repos/asf/subversion/trunk/notes/EuroOSCON-2005-vc-bof.txt；存档 `U-07-notes-EuroOSCON-2005-vc-bof.txt` 第 17–18 行。

1.5 的发布说明自己写：

> The merge tracking support in Subversion 1.5 is "foundational": its basic functionality is implemented, but there are still parts of our original spec that remain to be done, and merging is sometimes too slow.

意思是：1.5 里的合并跟踪是「基础性的」：基本功能已实现，但原定规格里还有部分没有做，合并有时太慢。
来源：Subversion 1.5 Release Notes，https://subversion.apache.org/docs/release-notes/1.5.html；存档 `U-40-relnotes-1.5.txt` 第 321–324 行。

官方书讲合并加重命名的场景：

> Alas, this scenario doesn't work so well right now and is considered one of Subversion's current weak spots.

意思是：可惜这个场景现在效果不太好，被认为是 Subversion 当前的弱点之一。（场景是建分支、重命名重组文件、再合并回主干。）
来源：Version Control with Subversion（nightly，对应 1.8）Advanced Merging，https://svnbook.red-bean.com/nightly/en/svn.branchmerge.advanced.html；存档 `U-45-svnbook-advanced-merging.txt` 第 918–919 行。

上面三条的时间不同：第一条是 1.5 之前的 2005 年，后两条分别是 1.5 发布时和 1.8 对应的书。本篇没有测重命名加合并的场景，所以这些话我没有用实验验证。

## §9 服务器不在的时候、各占多大、提交被打断之后

结论：服务器停掉之后，Subversion 只有不需要历史、不需要服务器的命令还能用，要查历史或者要提交的命令全部失败；Git 除了和远端通信的命令，其余全部能用，因为整个历史在本机。磁盘上，Subversion 的客户端只存每个文件的一份原文副本加一个数据库，服务器另存全部版本；Git 的 `.git` 存全部历史。提交被打断时，两边都没有留下损坏的已发布状态，但都留下了「有人写到一半」的痕迹，清理的办法不同。

### §9.1 服务器停掉之后哪些命令还能用

结论：服务器停掉之后，Subversion 的 17 条命令里，`status`、`diff`（对本地基准）、`revert`、`info`、`add`、`delete`、`mkdir`、不带 `-r` 的 `cat` 能用，其余 9 条（`log`、`commit`、`update`、`copy`、`switch`、`cat -r`、`diff -r`、`blame`、`merge`）全部失败，消息统一。Git 把远端目录改名之后，`status`、`diff`、`log`、`commit`、`branch`、`switch`、`merge`、`show`、`blame` 都能用，`fetch`、`push`、`pull`、`ls-remote` 失败。这一差别来自 C4·没有人人可写的服务器：Git 的每台机器自己有完整历史，所以本地命令不需要对方；Subversion 的历史只在服务器上，客户端只有一份原文副本。

起点：Subversion 一侧是场景 1（r1 到 r5），工作副本切回 trunk，在 r5，svnserve 停掉，用 `bash` 连端口得到 `Connection refused`（`CS-A5-svn.log` 第 1–12 行）。Git 一侧是第五篇例子的仓库，推到一个 bare 仓库，克隆出一份，再把 bare 仓库目录改名成 `remote.git.gone`（`CS-A5-git.log` 第 1–17 行）；克隆里本地只有 main，feature 只有 `origin/feature`（第 2–6 行）。

Subversion 一侧，逐条结果：

| 命令 | 退出码 | 结果 | 日志行 |
|---|---|---|---|
| `svn status`（无改动） | 0 | 空 | `CS-A5-svn.log` 第 14 行 |
| `svn diff`（无改动） | 0 | 空 | 第 16 行 |
| 改 README.md 后 `svn status`、`svn diff` | 0、0 | `M README.md`；diff 对 `(revision 5)` 与 `(working copy)` | 第 18–33 行 |
| `svn revert README.md` | 0 | `Reverted 'README.md'` | 第 34–35 行 |
| `svn info` | 0 | 正常输出，URL、Revision 5、Last Changed Rev 3 | 第 39–53 行 |
| `svn log -l 3` | 1 | `E170013: Unable to connect to a repository` 加 `E000111: Can't connect to host '127.0.0.1': Connection refused` | 第 54–57 行 |
| `svn commit -m 'offline commit'` | 1 | `E170013: Commit failed`，同样的 E170013、E000111；之后 `svn status` 仍是 `M README.md` | 第 59–67 行 |
| `svn update` | 1 | `Updating '.':` 然后 E170013、E000111 | 第 68–72 行 |
| `svn copy ^/trunk ^/branches/x -m x` | 1 | E170013、E000111 | 第 73–76 行 |
| `svn switch ^/branches/feature` | 1 | E170013、E000111 | 第 77–80 行 |
| `svn cat -r 2 README.md` | 1 | E170013、E000111 | 第 81–84 行 |
| `svn cat README.md`（不带 `-r`） | 0 | 输出 3 行，是原文副本的内容 | 第 85–89 行 |
| `svn diff -r 2`、`svn diff -r 2 README.md` | 1、1 | E170013、E000111 | 第 90–97 行 |
| `svn blame README.md` | 1 | E170013、E000111 | 第 98–101 行 |
| `svn mkdir newdir` | 0 | `A         newdir` | 第 102–104 行 |
| `svn add newfile.txt` | 0 | `A         newfile.txt` | 第 105–108 行 |
| `svn delete src/util.h` | 0 | `D         src/util.h` | 第 109–111 行 |
| `svn merge ^/branches/feature` | 1 | E170013、E000111；`svn status` 不变 | 第 118–127 行 |

另外三条补充的失败：`svn list ^/trunk`、`svn log README.md`、`svn diff -c 3 README.md`，都是 E170013、E000111，退出码 1（第 129–140 行）；`svn rename README.md README2.md` 能用，`svn status` 显示 `> moved to README2.md`（第 141–153 行）；`svn revert -R .` 能用，全部还原，只剩未纳入版本控制的 `newdir` 和 `newfile.txt`（第 154–164 行）。表里的 `svn status -u`、`svn lock` 这类需要服务器的命令，我没有试。两次运行只有 `svn info` 的日期行和 `svn revert -R .` 逐行打印的先后顺序不同（`CS-A5-svn-run2.log`）。

![没有服务器时 svn log、commit、update、copy、switch 的输出](pics/06-shot-offline-svn.svg)

从图上看：每一条都是同样两行 `E170013: Unable to connect to a repository at URL ...` 和 `E000111: Can't connect to host '127.0.0.1': Connection refused`；`svn commit` 的第一行是 `E170013: Commit failed (details follow):`；`svn commit` 之后的 `svn status` 仍是 `M README.md`。

Git 一侧，逐条结果（`CS-A5-git.log`）：

| 命令 | 退出码 | 结果 | 日志行 |
|---|---|---|---|
| `git status` | 0 | `Your branch is up to date with 'origin/main'.`，working tree clean | 第 19–24 行 |
| `git diff` | 0 | 空 | 第 25–26 行 |
| `git log --oneline` | 0 | 两个提交 | 第 27–30 行 |
| 改 README.md 后 `git commit -a -m 'offline commit'` | 0 | `[main 4f5b9cd] offline commit` | 第 47–50 行 |
| `git branch x` | 0 | 无输出 | 第 53–54 行 |
| `git switch feature` | 0 | `Switched to a new branch 'feature'`，`branch 'feature' set up to track 'origin/feature'.`（用本地已有的 `origin/feature` 建分支） | 第 55–58 行 |
| `git switch main` | 0 | `Your branch is ahead of 'origin/main' by 1 commit.` | 第 64–68 行 |
| `git merge feature -m 'merge feature'` | 0 | `Merge made by the 'ort' strategy.`，3 个文件变化 | 第 69–77 行 |
| `git show HEAD~1:README.md` | 0 | 输出 4 行，含 `local-edit` | 第 87–92 行 |
| `git blame README.md` | 0 | 4 行 | 第 93–98 行 |
| `git fetch` | 128 | `fatal: '<RUN>/remote.git' does not appear to be a git repository`，`fatal: Could not read from remote repository.` | 第 99–105 行 |
| `git push`、`git push origin main` | 128、128 | 同样的 fatal | 第 106–119 行 |
| `git pull` | 1 | 同样的 fatal | 第 120–126 行 |
| `git ls-remote origin` | 128 | 同样的 fatal | 第 127–133 行 |
| `git status`（最后） | 0 | `Your branch is ahead of 'origin/main' by 3 commits.` | 第 134–140 行 |

两次运行只有合并提交的名字不同（`07c9e82` 与 `dc0a576`，`CS-A5-git.log` 第 79 行，`CS-A5-git-run2.log` 第 79 行），因为合并提交带当前时间。

![没有远端时 git fetch、push 的输出](pics/06-shot-offline-git.svg)

从图上看：`git fetch`、`git push`、`git push origin main` 都以 `fatal: '<RUN>/remote.git' does not appear to be a git repository` 开头，退出码都是 128。

Subversion 为什么 `status`、`diff`、`revert` 能用，文档说：

> You can use the commands svn status, svn diff, and svn revert without any network access even if your repository is across the network.

意思是：`svn status`、`svn diff`、`svn revert` 不需要任何网络访问，即使仓库在网络的另一端。
来源：Version Control with Subversion 1.7，第 2 章 Basic Work Cycle，https://svnbook.red-bean.com/en/1.7/svn.tour.cycle.html；存档 `S-57-svnbook-tour-cycle.txt` 第 49 行。

原因文档也写了：

> Subversion does this by keeping private caches of pristine, unmodified versions of each versioned file inside its working copy administrative area [...]. This allows Subversion to report—and revert—local modifications to those files without network access.

意思是：Subversion 在工作副本的管理区里，为每个受版本控制的文件保存一份私有的、未修改的原文缓存，因此不联网就能报告和还原这些文件的本地修改。
来源：Version Control with Subversion 1.7，第 2 章 Basic Work Cycle，https://svnbook.red-bean.com/en/1.7/svn.tour.cycle.html；存档 `S-57-svnbook-tour-cycle.txt` 第 50 行。

`svn status` 默认也不访问仓库：

> With no arguments, it prints only locally modified items (no repository access). With --show-updates (-u), it adds working revision and server out-of-date information.

意思是：不带参数时，只列出本地修改过的项（不访问仓库）；加 `--show-updates`（`-u`）才增加工作版本和服务器上是否过期的信息。
来源：Version Control with Subversion 1.7，svn status 参考页，https://svnbook.red-bean.com/en/1.7/svn.ref.svn.c.status.html；存档 `S-37-svnbook-ref-status.txt` 第 12 行。

原文副本给了什么、给不了什么，从表里可以直接读出来。给的：`svn cat README.md`（不带 `-r`，输出的是原文副本）、`svn diff`（对 `(revision 5)`）、`svn revert`。给不了的是历史：`svn cat -r 2`、`svn diff -r 2`、`svn blame`、`svn log` 都失败，因为这些命令要的版本只在服务器上。Git 一侧同样的需求都能满足：`git log` 列两个提交，`git show HEAD~1:README.md` 取到上一个提交里的文件，`git blame` 逐行列出提交（`CS-A5-git.log` 第 27–30 行、第 87–98 行），因为 `.git` 里有完整历史。

按「改完没 add、add 完没 commit、commit 完」三个时刻，看离线时一次提交：

| 时刻 | Subversion | Git |
|---|---|---|
| 改完没 add | 工作副本里 `M README.md`；`svn diff` 对原文副本，能用（第 18–33 行） | 工作目录里 ` M README.md`；`git diff` 能用（`CS-A5-git.log` 第 33–46 行） |
| add 完没 commit | 不存在独立区域：已跟踪文件的修改直接算作下次提交的内容；新文件 `svn add` 只是登记，离线能用（第 105–108 行） | 离线这一步的日志里没有单独做 `git add`，我用的是 `git commit -a`（第 47 行），所以这一时刻没有直接观察 |
| commit 完 | 失败，`E170013`，本地改动保留，`svn status` 仍是 `M README.md`（第 59–67 行） | 成功，`[main 4f5b9cd] offline commit`，随后 `git status` 报领先 `origin/main` 1 个提交（第 47–50 行、第 64–68 行） |

Subversion 一栏的第二行，「不存在独立区域」，来自本篇前面讲 add 和 commit 的那一节的实验（`FACTS-cmp-store.md` 的 E2：已跟踪的修改直接进入下次提交），这一节的日志不负责证明它。

两边并排：

| 项 | Subversion | Git | 差在哪 |
|---|---|---|---|
| 不改任何东西时 `status`、`diff` | 能用，空输出 | 能用 | 无 |
| 本地改动后 `status`、`diff`、`revert` | 能用，对原文副本 | `status`、`diff` 能用 | 两边都在本机比较 |
| 取旧版本、看历史（`log`、`cat -r`、`diff -r`、`blame`） | 全部失败 | 全部能用 | 历史只在服务器 / 历史在本机 |
| 提交 | 失败，本地改动保留 | 成功，只在本地 | Git 提交不需要远端 |
| 建分支、切分支、合并 | `copy` 失败（URL 到 URL）、`switch` 失败、`merge` 失败 | `branch`、`switch`、`merge` 成功 | Subversion 的分支在服务器上，Git 的在本机 |
| 和远端交换 | `update` 失败 | `fetch`、`push`、`pull`、`ls-remote` 失败 | 两边都要对方在线 |

这个差别从 C4·没有人人可写的服务器 来：Git 不假设有一台大家都能写的服务器，所以每台机器上存全部历史，代价是每台机器要存全部历史（§9.2）。Subversion 假设有一台大家都连得上的服务器，客户端只存原文副本，代价是 `log`、`switch`、`commit` 这些命令都要连服务器。这对应的是两边各自面对的前提，不是谁做得好。

我原先的预测：服务器停掉后，`status`、`diff`、`revert` 能用，`log`、`commit`、`copy`、`switch`、`update` 失败。
实测：17 条命令逐条与预测一致（上表）；另外 `svn rename` 离线能用，`svn list`、`svn log <路径>`、`svn diff -c` 离线失败。
结论改成：不用改，补充三条。

### §9.2 两边各占多大

结论：小例子里，Subversion 的 `.svn` 是 123164 字节，其中 `wc.db` 占 122880，原文副本只占 278；Git 的 `.git`（不含 hooks）是 2566 字节。这是因为 `wc.db` 是 SQLite 数据库，有固定的最小大小。在这个工作副本里提交 20 次之后，`.svn/pristine` 从 5 个文件涨到 65 个，n = 1000 的大项目从 1000 涨到 1060，旧版本的原文副本没有被删，要等 `svn cleanup --vacuum-pristines` 才回到 5 和 1000。我原先预测 `.svn` 不随版本数增长，在这个用法下不对。

度量方法：`du -sb --apparent-size`，在这个文件系统上和所有普通文件的字节数之和相同（`FACTS-cmp-store.md` A6 开头）。`.git` 的数字都不含 hooks 目录。每次提交改 3 个文件，各追加一行 `change k`，k 从 0 到 19，Subversion 和 Git 做同样的改动（`CS-A6-small.log` 第 22–23 行）。小例子的基础状态是 A、B 两个提交（Subversion 为 r3），大项目是 1000 个小文件一次提交（Subversion 为 r2）。

小例子：

| 项 | 基础（A+B） | 再 20 次提交之后 | 证据 |
|---|---|---|---|
| 工作文件 | 5 个，278 字节 | 5 个，848 字节 | `CS-A6-small.log` 第 4 行、第 33 行 |
| Subversion `.svn` 整体 | 9 个文件，123164 字节 | 69 个文件，141411 字节 | 第 5 行、第 34 行 |
| 其中 `wc.db` | 122880 字节 | 131072 字节 | 第 6 行、第 35 行 |
| 其中 `.svn/pristine` | 5 个文件，278 字节 | 65 个文件，10333 字节（PRISTINE 表 65 行） | 第 7–8 行、第 36–37 行 |
| `svn cleanup --vacuum-pristines` 之后 | — | `.svn` 9 个文件，123734 字节；`wc.db` 122880；pristine 5 个，848 字节 | 第 41–48 行 |
| Subversion 服务器 `repo/db` | 19 个文件，23815 字节 | 59 个文件，61698 字节（revs 40174，revprops 2370） | 第 9–10 行、第 38–39 行 |
| Subversion 服务器整个 repo | 55605 字节 | 93488 字节 | 第 11 行、第 40 行 |
| Git `.git`，松散对象 | 20 个文件，2566 字节；11 个松散对象，962 字节 | 140 个文件，22321 字节；131 个松散对象，15020 字节 | 第 14–15 行、第 55–56 行 |
| Git `.git`，`git gc` 之后 | 15 个文件，5419 字节；pack 2410 字节 | 15 个文件，24314 字节；pack 14408 字节 | 第 19–20 行、第 60–61 行 |

n = 1000 的大项目：

| 项 | 基础 | 再 20 次提交之后 | 证据 |
|---|---|---|---|
| 工作文件 | 1000 个，29780 字节 | 1000 个，30350 字节 | `CS-A6-big.log` 第 4 行、第 33 行 |
| Subversion `.svn` 整体 | 1004 个文件，627802 字节 | 1064 个文件，630032 字节 | 第 5 行、第 34 行 |
| 其中 `wc.db` | 598016 字节 | 598016 字节 | 第 6 行、第 35 行 |
| 其中 `.svn/pristine` | 1000 个文件，29780 字节 | 1060 个文件，32010 字节 | 第 7 行、第 36 行 |
| `svn cleanup --vacuum-pristines` 之后 | — | `.svn` 1004 个文件，587412 字节；`wc.db` 557056；pristine 1000 个，30350 字节 | 第 41–48 行 |
| Subversion 服务器 `repo/db` | 17 个文件，419974 字节（revs 339105，`rep-cache.db` 69632） | 57 个文件，463941 字节（revs 376985，`rep-cache.db` 73728） | 第 9–10 行、第 38–39 行 |
| Subversion 服务器整个 repo | 451764 字节 | 495731 字节 | 第 11 行、第 40 行 |
| Git `.git`，松散对象 | 1031 个文件，146696 字节；1022 个松散对象，65226 字节；index 80669 | 1152 个文件，195573 字节；1143 个松散对象，108409 字节 | 第 14–16 行、第 55–57 行 |
| Git `.git`，`git gc` 之后 | 15 个文件，176688 字节；pack 93873 字节 | 15 个文件，199132 字节；pack 109423 字节 | 第 19–20 行、第 60–61 行 |

另外两个数字。先 `git gc`、再提交 20 次、不再 gc 时，小例子的 `.git` 是 25215 字节（120 个松散对象叠在旧 pack 上），再 `git gc` 一次是 24314，与「20 次之后才第一次 gc」相同；大项目同样的做法是 225605，再 gc 一次是 198728（`CS-A6-small.log` 第 63–72 行；`CS-A6-big.log` 第 63–72 行）。磁盘块数和字节数相差很大：大项目的 `.svn` 是 627802 字节、5746688 字节的磁盘块，Git 松散对象是 146696 字节、5365760 字节的磁盘块，`git gc` 之后磁盘块降到 274432（`CS-A6-big.log` 第 5 行、第 14 行、第 19 行）。

![20 次提交之后、vacuum 前后的 .svn 大小](pics/06-shot-size-small.svg)

从图上看：`wc.db` 是 131072，`pristine` 是 65 个文件，`PRISTINE=65`；执行 `svn cleanup --vacuum-pristines` 之后 `.svn` 回到 9 个文件、`pristine` 回到 5 个文件、`PRISTINE=5`；`repo/db` 在 vacuum 前后都是 59 个文件、61698 字节。

文档对 `svn cleanup` 和原文副本的说法：

> Any files in the working copy which have the same pristine content will now share references to the pristine store, making such working copies slightly smaller. Running svn cleanup will remove any pristines which are no longer needed by the current state of the working copy.

意思是：工作副本里原文内容相同的文件现在共享原文存储里的引用，这样的工作副本略小一点；运行 `svn cleanup` 会删除当前状态下不再需要的原文副本。
来源：Apache Subversion 1.7 Release Notes，https://subversion.apache.org/docs/release-notes/1.7.html；存档 `S-45-relnotes-1.7.txt` 第 135 行。

实验用的是 `svn cleanup --vacuum-pristines`，不是不带选项的 `svn cleanup`；不带选项的 `svn cleanup` 能不能删掉这些旧原文副本，我没有试。`wc.db` 的字节数在小例子里 vacuum 之后回到 122880，大项目里从 598016 变成 557056（`CS-A6-big.log` 第 6 行、第 46 行）；为什么变，我没有查。

两边各自在本机存什么：

| 项 | Subversion 客户端 | Git |
|---|---|---|
| 当前文件的原文 | 每个文件一份，在 `.svn/pristine/`，名字是内容的 SHA-1（`FACTS-cmp-setup.md` 第 6.3 节） | 在对象库里，同一内容只存一份 |
| 旧版本的内容 | 不存；提交多次后会遗留旧的原文副本，直到 vacuum | 全部存在对象库里，gc 后进 pack |
| 元数据 | `wc.db`，小例子 122880 字节，大项目 598016 字节 | `index`，小例子 514 字节，大项目 80669 字节 |
| 历史（提交之间的关系） | 不存，在服务器的 `db/revs/` 里 | 在提交对象里，全部在本机 |
| 服务器端 | `repo/db`，小例子 23815 → 61698，大项目 419974 → 463941 | 没有这一项；对端若是 bare 仓库，是另一份 `.git` |

这个差别从两条来：C4·没有人人可写的服务器 决定了 Git 的每台机器要存全部历史，所以 `.git` 随历史增长（松散 2566 → 22321，gc 后 5419 → 24314）；C1·相邻版本大多相同 决定了大项目里 20 次提交只多出 121 个松散对象，没改的文件不产生新对象（`CS-A6-big.log` 第 15 行、第 56 行：1022 个到 1143 个松散对象）。Subversion 的客户端只存当前原文和数据库，服务器另存全部版本；服务器侧 `repo/db` 同样随版本增长。

我原先的预测：`.svn` 大小约等于工作文件加一个固定大小的 `wc.db`，不随版本数增长；`.git` 存全部历史。
实测：小例子里 `.svn` 主要是 `wc.db`（122880 字节，原文副本只有 278 字节，`CS-A6-small.log` 第 5–7 行）；在同一个工作副本里提交 20 次之后，`.svn/pristine` 文件数从 5 增到 65（大项目 1000 到 1060），PRISTINE 表同样是 65 行、1060 行，vacuum 之后回到 5 和 1000（第 34–48 行；`CS-A6-big.log` 第 34–48 行）。
结论改成：`.svn` 随这个工作副本提交过的版本数增长，直到 vacuum；我没有测在别的工作副本里提交、本工作副本只 update 的情形，所以不能说 update 会不会也遗留。

### §9.3 提交到一半被杀掉

结论：在 `svn commit` 刚开始发数据的时候发 `kill -9`，客户端的工作副本留着锁（21 个目录显示 `L`，`wc.db` 的 `WC_LOCK` 有一行），下一次提交得到 `E155004`；服务器上留着一个事务目录和一个空的原型版本文件，`db/current` 没有变，最新版本仍是 r2。`svn cleanup` 清掉了客户端的锁，服务器上遗留的事务目录没有被清掉，后来的提交成功成了 r3，遗留物仍在。Git 的对应情形是 `git add` 在写 index 时被 SIGKILL，`.git/index.lock` 留下，下一个命令以退出码 128 失败，手工删除之后恢复。两边都没有留下损坏的已发布状态。

做法：n = 1000 的大项目（r2），改 f00000 到 f00499 共 500 个文件，在 strace 下后台启动 `svn commit -m 'big edit'`；脚本每 2 毫秒检查一次 strace 的原始文件，看到往套接字写的数据里出现 `open-root`（客户端开始发编辑指令）就立刻 `kill -9` svn 进程；从看到到发出 kill 是 5 毫秒（`CS-A7-attempt1.log` 第 20–22 行）。服务器也在 strace 下。等 2 秒后检查。一共做了三次（`CS-A7-attempt1.log`、`-attempt2.log`、`-attempt3.log`），结果相同，下面写第一次的数字。

被打断的时刻：

| 项 | 值 | 证据 |
|---|---|---|
| 客户端往套接字写 | 6 次共 16829 字节，最后一次 16368 字节 | `CS-A7-attempt1.log` 第 30 行、第 43–44 行 |
| 客户端已打印的 `Sending` 行 | 331 条，`Transmitting file data` 行 0 条 | 第 27 行 |
| 客户端结尾 | `+++ killed by SIGKILL +++` | 第 30 行 |
| 服务器子进程 | 在 +0.077 读套接字得 0 字节，随后 `exit_group(0)` | 第 79–80 行 |
| kill 之后服务器的 unlink 数 | 0 | 第 82 行 |

打断之后客户端和服务器的状态：

| 项 | 结果 | 证据 |
|---|---|---|
| `svn status` | 500 行 `M`，另有 21 行第 3 列是 `L`（根目录加 d000 到 d019 共 21 个目录） | `CS-A7-attempt1.log` 第 85–88 行 |
| `wc.db` | `WC_LOCK` 1 行（`wc_id=1`，目录为空，`locked_levels=-1`）；`WORK_QUEUE` 0 行；文件行的版本号仍全是 2（1000 个）；`PRISTINE` 1000 | 第 89–95 行 |
| `.svn/tmp` 和 pristine | `.svn/tmp` 0 个文件，pristine 1000 个，没有散落的临时文件 | 第 96 行 |
| 服务器 | `db/current` = 2，`db/txn-current` = 3，`db/revs/0` 仍是 0 1 2；`db/transactions` 里有 `2-2.txn`（4 个文件，395 字节）；`db/txn-protorevs` 里有 `2-2.rev`（0 字节）和 `2-2.rev-lock`（0 字节）；`svnadmin lstxns` 输出 `2-2` | 第 97–103 行 |

之后的三步：

| 步 | 命令 | 结果 | 证据 |
|---|---|---|---|
| 1 | 在原工作副本直接 `svn commit -m 'big edit again'` | 退出码 1，`E155004: Run 'svn cleanup' to remove locks`，`Working copy '<RUN>/wc' locked.`；`L` 仍是 21 个，`WC_LOCK` 仍 1 行，服务器不变 | 第 105–132 行 |
| 2 | 在 `cp -a` 出的副本里 `svn cleanup` | 退出码 0，无输出；之后 `WC_LOCK` 0 行，`L` 0 个，500 个 `M` 仍在；服务器上的 `2-2.txn`、`2-2.rev`、`2-2.rev-lock` 仍在 | 第 133–156 行 |
| 3 | 再 `svn commit -m 'big edit after cleanup'` | `Committed revision 3.`；`db/current` = 3，`db/revs/0` 有 0 1 2 3；`PRISTINE` 1000 → 1500；遗留的 `2-2.txn`、`2-2.rev`、`2-2.rev-lock` 仍在 | 第 157–182 行 |

![kill -9 之后：status 里的 L、WC_LOCK、服务器上的事务目录、再次提交被拒](pics/06-shot-interrupt-state.svg)

从图上看：`svn status` 前三列统计里有 21 个 `L`；`WC_LOCK` 那行是 `1||-1`；服务器一侧 `db/current=2`，`db/transactions` 里有 `2-2.txn`，`db/txn-protorevs` 里有 `2-2.rev` 和 `2-2.rev-lock`，`svnadmin lstxns` 打印 `2-2`；再次提交以 `E155004` 失败，退出码 1。

![svn cleanup 之后：锁清掉了，服务器上的事务目录还在](pics/06-shot-interrupt-cleanup.svg)

从图上看：`svn cleanup` 退出码 0 且无输出；之后 `L` 的统计是 0，`WC_LOCK` 是空；服务器一侧 `2-2.txn`、`2-2.rev`、`2-2.rev-lock` 都还在，`svnadmin lstxns` 仍是 `2-2`。

这些服务器目录的含义，FSFS 结构文档说：

> In-progress transactions are represented with a prototype rev file containing only the new text representations of files (appended to as changed file contents come in) [...]. During the final stage of the commit, these separate files are marshalled onto the end of the prototype rev file to form the immutable revision file.

意思是：进行中的事务用一个原型版本文件表示，里面只有文件的新内容（改动内容到达时追加）；提交的最后阶段，这些单独的文件被拼到原型版本文件末尾，形成不可变的版本文件。
来源：Subversion 源码树 subversion/libsvn_fs_fs/structure（trunk），https://raw.githubusercontent.com/apache/subversion/trunk/subversion/libsvn_fs_fs/structure；存档 `S-25-fsfs-structure.txt` 第 22–28 行。

这和实验对得上：被打断时服务器上有事务目录 `2-2.txn` 和原型版本文件 `txn-protorevs/2-2.rev`（0 字节，因为内容还没有到达），`db/revs/0` 里没有 r3。清理遗留的事务应该用什么命令，我没有运行 `svnadmin rmtxns`，也没有在资料报告里查到文档出处，所以不写；svnserve 会不会自己清理，也没有观察。我只打断过「编辑指令刚开始」这一个时刻，没有测更早（握手时）和更晚（数据发完、服务器已在写版本文件时）的打断点。`svn cleanup` 内部做了什么、`locked_levels=-1` 的含义，同样没有文档依据。

Git 一侧，第五篇 §3.7 读过：`git add` 拿 `.git/index.lock`（用 `O_CREAT|O_EXCL` 创建），写好新 index 之后 `rename` 成 `index`。实验在 `do_write_index` 停住（锁已持有，`index.lock` 是 0 字节）后发 SIGKILL：`index.lock` 留下，再运行 `git add` 得到 `fatal: Unable to create '.../.git/index.lock': File exists.`，退出码 128，手工 `rm .git/index.lock` 之后恢复（`DS-lockfile.log` 第 56–81 行，第五篇 §3.7）。同一位置发 SIGTERM，处理函数会删掉锁（`DS-lockfile.log` 第 36–53 行）。Git 一侧没有服务器端的遗留，因为 `git add` 只在本地。

对比：

| 项 | Subversion | Git |
|---|---|---|
| 被打断的命令 | `svn commit`，500 个文件，在 `open-root` 之后 | `git add`，在写 index 之时（gdb 停点上发信号，不是 500 个文件的过程） |
| 标记「有人写到一半」的东西 | 客户端：`L`（21 个目录）、`WC_LOCK` 一行；服务器：`2-2.txn`、`2-2.rev`、`2-2.rev-lock` | `.git/index.lock`（0 字节） |
| 下一个命令 | 提交：`E155004`，退出码 1 | `git add`：`File exists`，退出码 128 |
| 谁清理 | 客户端的锁：`svn cleanup`（退出码 0）；服务器的遗留：本次没有清掉，我没有运行别的清理命令 | 手工 `rm`；SIGTERM 或正常退出会自动清掉（第五篇 §3.7） |
| 已发布的状态有没有损坏 | 没有：`db/current` = 2，`db/revs/0` 仍是 0 1 2（第 97 行）；`NODES` 文件行版本号仍全是 2（第 95 行） | 没有：手工删锁后 `git ls-files docs` 仍列出 `docs/new.md`，再加上刚加的 `docs/new2.md`（`DS-lockfile.log` 第 50–52 行、第 77–80 行） |
| 被打断的改动 | 500 个本地修改仍在（`M`），可以在 cleanup 之后再提交，成功成为 r3 | 没有 `new2.md` 的那次 add 没有生效，手工删锁后重做（同上） |

我这一节只比较了「被 SIGKILL 的客户端留下锁、再次操作被拒、要清理」这一点。两边被打断的操作不同，Git 的锁只是本机一个文件，没有服务器一侧的遗留。

### §9.4 对照

结论：断网时哪些命令能用，由本机存了什么决定；被打断之后，两边发布状态都靠最后一步的原子替换保持完整。Subversion 的服务器在追踪的那次提交里调了 7 次 `fdatasync`，Git 的 `add`、`commit` 的 strace 里没有。这对应 C4·没有人人可写的服务器 和 C9·随时会被打断。

| 项 | Subversion | Git | 差在哪 |
|---|---|---|---|
| 断网后的 `status`、`diff`、`revert` | 能用，靠原文副本 | `status`、`diff` 能用 | 无 |
| 断网后看历史 | 全部失败 | 全部能用 | 历史存在哪里 |
| 断网后提交、建分支 | 失败 | 成功 | 服务器是否是唯一的写入点 |
| 本机存什么 | 原文副本加 `wc.db`（小例子 123164 字节） | 全部历史（小例子 2566 字节，gc 后 5419） | Git 的 `.git` 随历史增长；Subversion 客户端的 `.svn` 在同一个工作副本里还会遗留旧原文副本 |
| 提交被打断后遗留 | 客户端锁；服务器事务目录和空的原型版本文件 | `index.lock` | Subversion 两处，Git 一处 |
| 最终发布的一步 | 服务器 `rename` 临时文件成 `db/current` | `rename` 临时文件成 `index`，分支文件同样 | 两边都是替换一个小文件 |
| 提交时的 `fsync` | 服务器 7 次 `fdatasync` | `add`、`commit` 的 strace 里没有 | 本次实验没有查 Git 默认值 |

C4·没有人人可写的服务器：Git 的每台机器是完整的，所以断网时除了和对方交换，什么都能做，代价是每台机器存全部历史，且本地提交要靠 push 才能到别人那里。Subversion 有一台所有人写入的服务器，所以版本号不需要本地决定，客户端只存原文副本；代价是看历史、提交、切分支都要连服务器，断网时只剩 `status`、`diff`、`revert` 这一类。这些结论来自上面的表，不是推断。

C9·随时会被打断：两边都把发布放在最后一步原子替换。Subversion 服务器的一次提交，在 `CS-A1-strace.log` 里先写 `txn-protorevs/2-2.rev`，`fdatasync` 之后 `rename` 成 `db/revs/0/3`（第 332–333 行），再写 `db/revprops/0/3` 并 `fdatasync`（第 337–339 行），最后把 2 字节写进临时文件 `db/svn-HHc9GS`、`fdatasync`、`rename` 成 `db/current`，再 `fdatasync` 目录 `db`（第 340–345 行）。这次提交的追踪里，服务器共 7 次 `fdatasync`（第 280、283、332、335、339、342、345 行）。文档对写锁的说法：

> The "write-lock" file is an empty file which is locked before the final stage of a commit and unlocked after the new "current" file has been moved into place to indicate that a new revision is present.

意思是：`write-lock` 是一个空文件，在提交最后阶段之前加锁，新的 `current` 文件移到位、表示出现了新版本之后解锁。
来源：Subversion 源码树 subversion/libsvn_fs_fs/structure（trunk），https://raw.githubusercontent.com/apache/subversion/trunk/subversion/libsvn_fs_fs/structure；存档 `S-25-fsfs-structure.txt` 第 86–88 行。

Git 一侧，第五篇看到的是：`add`、`commit` 的 strace 里没有 `fsync`、`fdatasync`（第五篇 §4.2.5、§4.3.4，`D1-b-add.log` 第 27 行），改 index 和分支文件都是先写 `.lock` 文件再 `rename`（第五篇 §3.7、§4.3.4）。Git 里控制 `fsync` 的配置默认值是多少，第五篇没有读源码确认，只记录到 strace 里没有；所以「Git 不调 `fsync`」我只能写成「这几条命令的 strace 里没有」，不能写成 Git 的默认行为。这个差别是否影响断电之后的结果，两边都没有测。

我原先的预测：`.svn` 大小约等于工作文件加固定的 `wc.db`，不随版本数增长；`.git` 存全部历史。实测的 3 行见 §9.2。

## §10 两边的人怎么说对方，哪些项目迁走了、给的理由是什么

结论：这一节只摆当事人自己说过的话，不替他们下判断。Linus Torvalds 2007 年说 Subversion 管错了问题，Subversion 的开发者当时的回应是：他在速度、合并、本地历史上的批评有用，但集中对很多组织是个特性。后来迁走的六个项目里，给出迁走理由的有三个（另有 KDE 给了关闭 Subversion 的理由），理由集中在合并、基础设施、社区分散和工具生态，没有一个项目在自己引到的页面里提离线提交。

### §10.1 Linus Torvalds 2007 年怎么说 Subversion 和 CVS

结论：Torvalds 在 2007 年 5 月的 Google 演讲里说，Subversion 的口号是「做对的 CVS」，所以他认为这个项目没有意义；他还说 Subversion 的合并是灾难，分支不是问题、合并才是；并说集中式模型是他不碰 Subversion 的原因。这段话的文字来自第三方的转录，不是官方文稿。

第四篇 §3 引过他 2002 年和 2025 年评价 CVS 和 subversion 的两句话，那两处只有评价，没有说具体哪里不行。2007 年这次演讲里他说了理由。

先说出处。下面三段引文都来自 Git wiki 旧存档里的页面 LinusTalk200705Transcript，页面本身是对演讲视频的第三方文字转录，不是 Torvalds 或 Google 发布的文稿，所以逐字细节以视频为准，我没有对照视频。他说设计 git 时的态度是「CVS 绝不会做的事」（`U-20-linus-google-talk-transcript.txt` 第 71–74 行）。接着他谈到 Subversion：

> I see Subversion as being the most pointless project ever started, because the whole slogan for the Subversion for a while was 'CVS done right' or something like that. And if you start with that kind of slogan, there is nowhere you can go.

意思是：他认为 Subversion 是有史以来最没意义的项目，因为 Subversion 有一阵的口号是「做对的 CVS」之类。以那样的口号开头，就没有路可走。
来源：Linus Torvalds，Google 技术演讲 “Tech Talk: Linus Torvalds on Git”（2007 年 5 月），Git wiki 页 LinusTalk200705Transcript（旧 wiki 存档；第三方转录），https://archive.kernel.org/oldwiki/git.wiki.kernel.org/index.php/LinusTalk200705Transcript.html；存档 `U-20-linus-google-talk-transcript.txt` 第 83–87 行。

「CVS done right」这个口号在 Subversion 一方的第一手材料里我没有找到出处；能查到的是 2010 年的提案把「A compelling replacement for CVS」称为已经过时的标语（`U-18-haxx-dev-2010-04-0047.txt` 第 148–150 行），§3.1 引过设计说明里「接管 CVS 的用户群」和官方书里「修好 CVS」的说法。

关于合并：

> Merging in subversion is a complete disaster. The subversion people kind of acknowledge this and they have a plan, and their plan sucks too. [...] Branching is not the issue, merging is. And merging they did not do squat for, five years after the fact.

意思是：Subversion 里的合并是彻底的灾难。Subversion 的人多少承认这点，也有计划，但他们的计划也很糟。……分支不是问题，合并才是。而合并这件事，他们五年来什么都没做。
来源：Linus Torvalds，Google 技术演讲 “Tech Talk: Linus Torvalds on Git”（2007 年 5 月），Git wiki 页 LinusTalk200705Transcript（旧 wiki 存档；第三方转录），https://archive.kernel.org/oldwiki/git.wiki.kernel.org/index.php/LinusTalk200705Transcript.html；存档 `U-20-linus-google-talk-transcript.txt` 第 921–927 行。

关于集中式：

> this is why I would never touch Subversion with a ten-foot pole. There is a massive subversion repository and it's where everybody has to write.

意思是：这就是他绝不会碰 Subversion 的原因：有一个巨大的 subversion 仓库，所有人都得往里写。
来源：Linus Torvalds，Google 技术演讲 “Tech Talk: Linus Torvalds on Git”（2007 年 5 月），Git wiki 页 LinusTalk200705Transcript（旧 wiki 存档；第三方转录），https://archive.kernel.org/oldwiki/git.wiki.kernel.org/index.php/LinusTalk200705Transcript.html；存档 `U-20-linus-google-talk-transcript.txt` 第 249–251 行。

转录里还有两处和实际使用有关的话，我只转述：他说有些公司的主仓库其实在 Subversion 里，许多开发者把它导入 git，因为 git 能替你合并（第 581–585 行）；他举 KDE 的 Subversion 历史导入 git 为例，说仓库在 CVS 下大约 8GB，SVN 把它放大到约 3 倍（第 803–805 行，口头给的数，不是测量）。

这三段话对应前几篇的哪几条硬条件：「所有人都得往里写」对应 C4·没有人人可写的服务器，第二篇引的 Torvalds 2005 年邮件里也有「我讨厌集中式 SCM 模型」这样的话；「合并才是问题」对应 C5·历史必然分叉。这两处对应是我的解读，Torvalds 在这段话里没有提到这两条。

### §10.2 Subversion 开发者怎么回应、怎么看分布式

结论：Subversion 一方的回应不是否认：Karl Fogel 把速度、离线提交、本地分支、更好的合并列为 Subversion 要做的事，官方书也承认 DVCS 的两个最大好处是日常操作快和合并好。分歧在第三点：开发者认为对很多组织集中是特性，而 DVCS 模型更复杂。

Karl Fogel 2007 年 6 月 29 日在开发邮件列表上发了一封回应 Torvalds 演讲的邮件。开头他说，演讲里 Torvalds 解释了为什么认为分散式系统是将来，以及为什么认为 Subversion 全做错了，「我认为这是错误分析」（`U-17-haxx-dev-2007-06-0780.txt` 第 46–52 行，原文 “misanalysis”）；同时说 Torvalds 的表达方式让人分心，但他的技术批评有用（第 52–56 行）。然后他把批评概括成几条，包括「优化合并和优化分支一样重要，甚至更重要」和「速度重要：常用操作从三十秒变成半秒，整个工作方式都会变」（第 62–68 行）。这几条是他对 Torvalds 的转述，不是他自己的主张；他自己的立场在后面：

> - Faster. Subversion does need to be faster for many ops.
> - Offline commits.
> - Local branches.
> I would add "better merging", but basically agree with Fitz

意思是：更快：Subversion 的许多操作确实需要更快。离线提交。本地分支。我会再加上「更好的合并」，但基本同意 Fitz（Brian Fitzpatrick）。（前三项是 Fogel 转述 Fitzpatrick 列出的三个首要需求。）
来源：Karl Fogel，Subversion dev 邮件列表 “Subversion, decentralized version control, and the future.”，2007-06-29，https://svn.haxx.se/dev/archive-2007-06/0780.shtml；存档 `U-17-haxx-dev-2007-06-0780.txt` 第 102–108 行。

Ben Collins-Sussman 同一天在同一个列表上写道：

> As cool as distributed version control is, it's not perfect for everyone (like large corporations), and in my opinion, not always ideal for open source projects either. [...] Some of us have even been discussing the possibility of making svn 2.0 some sort of redesigned hybrid centralized/decentralized system (at least something which allows offline commits!)

意思是：分布式版本控制再酷，也不是对每个人都完美（比如大公司），我认为对开源项目也不总是理想。……我们中有些人甚至在讨论把 svn 2.0 重新设计成某种集中式、分散式混合的系统（至少能离线提交）。
来源：Ben Collins-Sussman，Subversion dev 邮件列表 “Re: A word of thanks to the Subversion team”，2007-06-29，https://svn.haxx.se/dev/archive-2007-06/0781.shtml；存档 `U-16-haxx-dev-2007-06-0781.txt` 第 64–94 行。

他在这封邮件里还说，即使集中式在开源界消失，他觉得它在企业开发里还会存在很长时间（第 104–108 行）。2005 年他在自己的博客里写过对分布式的担心，说他听起来像反对者，其实不是（`U-19-sussman-blog-p20.txt` 第 64 行）；他担心的是一种行为：一个人躲起来几周独自做完大功能再一次性交给主代码库，Subversion 社区把这叫「扔炸弹」，认为不合作（第 56–58 行）。这是社区行为的论点，不是技术论点。

Karl Fogel 对集中的论点，§3.2 已经引过那一句「集中是个特性」。同一封邮件里他还写：

> By the same token, a decentralized system can be configured to work like a centralized one, but will never be as good at it as Subversion is.

意思是：同样地，分散式系统可以配置成像集中式系统一样工作，但永远不如 Subversion 做得好。
来源：Karl Fogel，Subversion dev 邮件列表 “Subversion, decentralized version control, and the future.”，2007-06-29，https://svn.haxx.se/dev/archive-2007-06/0780.shtml；存档 `U-17-haxx-dev-2007-06-0780.txt` 第 186–190 行。

官方书的序言把这场争论写成一个利弊说明：

> Perhaps the two biggest benefits delivered by the DVCS tools are incredible performance for day-to-day operations (because the primary data store is locally held) and vastly better support for merging between branches (because merge algorithms serve as the very core of how DVCSes work at all). The downside is that distributed version control is an inherently more complicated model,

意思是：DVCS 工具最大的两个好处也许是日常操作性能极好（因为主数据存储在本地），以及分支之间合并的支持好得多（因为合并算法是 DVCS 工作的核心）。缺点是分布式版本控制本质上是更复杂的模型。
来源：Version Control with Subversion 1.7，序言 What Is Subversion，https://svnbook.red-bean.com/en/1.7/svn.intro.whatis.html；存档 `S-41-svnbook-whatis.txt` 第 18 行。

同一行还写了集中式系统给用户的路径级访问控制，以及更新或回退单个版本项的灵活性（路径授权见 §3.2），并说 Subversion 和 Git 这样的 DVCS 可以在同一个组织里各做适合自己的事。

把两边放在三个争论点上：

| 争论点 | Torvalds（2007，第三方转录） | Subversion 一方 |
|---|---|---|
| 难的是分支还是合并 | 「Branching is not the issue, merging is.」（§10.1） | Karl Fogel：想再加「better merging」（`U-17-haxx-dev-2007-06-0780.txt` 第 108 行）；官方书：DVCS 的合并支持「vastly better」（`S-41-svnbook-whatis.txt` 第 18 行）；1.5 发行说明：合并跟踪是「基础性的」（§3.3） |
| 速度和离线重要吗 | 由 Karl Fogel 转述为「Speed matters」（第 66–68 行）；转录里的原话我没有逐条核对 | Karl Fogel：更快、离线提交、本地分支是首要需求；官方书：快是因为主数据在本地；2011 年笔记：追不上 Git（§3.3） |
| 一个中心是特性还是限制 | 「everybody has to write」是他不碰 Subversion 的原因（§10.1） | Karl Fogel：集中是个特性，配置成集中式的分散系统不如 Subversion；Ben Collins-Sussman：分布式对大公司不完美；官方书：集中式给路径授权，DVCS 模型更复杂（§3.2） |

从表上看，第一、二点两边说的事实基本一致，差别在怎么权衡：Subversion 的开发者承认合并、速度、离线是缺口，但把它们和容易理解、集中放在一起算。第三点是真正的分歧：同一台中心服务器，Torvalds 说成不能碰的原因，Fogel 说成特性。这和 §3.1、§3.3 是一回事：设计时有没有「一台所有人都连得上的服务器」这个前提，对应 C4·没有人人可写的服务器。

### §10.3 迁走的项目和它们自己给的理由

结论：资料里能找到的六个项目都从 Subversion 迁走了，其中 Python 是先到 Mercurial 再到 Git。给出了自己理由的有 FreeBSD、LLVM、MediaWiki，KDE 只给了「同时维护两套太费事」这一条关于收尾的理由，GCC 和 Python 在我查到的页面里没有写离开 Subversion 的理由。理由里出现多次的有两类：合并质量和基础设施，各自可以对上一条硬条件；离线提交没有一个项目提到。

先补一件相反的事：同一个 Python 项目在 2004 年从 CVS 迁到 Subversion 时，PEP 347 列的好处里有「原子、快速的打标签：cvs 打标签可能要几分钟，Subversion 的标签（svn cp）快速且原子地完成」，并说分支也非常高效（`U-28-pep347-svn.txt` 第 102–104 行）。这是 §3.1 的设计目标兑现的一个例子。

FreeBSD。2020 年 12 月，Git 工作组基本完成了 doc 和 src 两棵树从 Subversion 到 Git 的迁移（`U-29-freebsd-status-2020q4.txt` 第 988–989 行）；ports 树的迁移在 2021 年 4 月 6 日完成（`U-33-freebsd-status-2021q2-git.txt` 第 149–150 行）。理由我能引的只有一个人的邮件：Warner Losh 2020 年 9 月 19 日在 freebsd-current 邮件列表上回答「想要一份简明的为什么」时列出的几条。他是状态报告里该条目的联系人之一（`U-29-freebsd-status-2020q4.txt` 第 982 行），但这封信是个人邮件，不是 core 团队的正式声明，我没有查到后者（该 wiki 页被反爬挡住，没有存档）。

> Gits merging facilities are much better than subversion. You can more easily curate patches as well since git supports a rebase workflow.

意思是：Git 的合并功能比 subversion 好得多。因为 git 支持 rebase 工作流，整理补丁也更容易。
来源：Warner Losh，freebsd-current 邮件列表 “Plans for git”，2020-09-19，https://lists.freebsd.org/pipermail/freebsd-current/2020-September/077229.html；存档 `U-30-freebsd-current-plans-for-git.txt` 第 40–41 行。

同一封信里的其余理由，我转述：Git 对新的 CI 工具支持更多（第 35 行）；Git 容易且可靠地镜像，Subversion 的镜像「远不可靠」，迁移中的一个麻烦就是不同的 svn 镜像数据互不相同（第 45–47 行）；Git 能给标签和提交做加密签名，Subversion 不能（第 48 行）；Apache 已经换到 git，Subversion 前景存疑（第 32–33 行）。他也列了三个缺点：缺少 $FreeBSD$ 支持和一般的标签、Git 的提交计数比 subversion 弱、BSDL 许可的 git 客户端不如 GPL 的成熟（第 64–66 行）。

GCC。Joseph Myers 2020 年 1 月 11 日在 gcc 邮件列表上写道，GCC 的 SVN 仓库为迁移到 git 现在设为只读，旧的 git-svn 镜像也一样（`U-31-gcc-ml-2020-01-msg00151.txt` 第 35–36 行）；他提议周一让新仓库可写（第 45–46 行）。这封邮件只是提议，周一是否真的可写，我没有一手记录。GCC 迁移的理由文档我没有查到。

LLVM。LLVM 的迁移提案文档写道，计划在 2019 年 10 月 21 日前完成向 GitHub 的迁移（`U-21-llvm-githubmove.txt` 第 660 行）。这是计划日期，不是完成日期。它给的理由里，两条和 Subversion 的服务器、历史形态有关：

> Volunteers are not sysadmins themselves, but compiler engineers that happen to know a thing or two about hosting servers. We also don’t have 24/7 support, and we sometimes wake up to see that continuous integration is broken because the SVN server is either down or unresponsive.

意思是：志愿者本身不是系统管理员，只是碰巧懂一点托管服务器的编译器工程师。我们也没有 24 小时支持，有时醒来发现持续集成坏了，因为 SVN 服务器宕机或没响应。
来源：LLVM 项目 “Moving LLVM Projects to GitHub”（提案文档），https://llvm.org/docs/Proposals/GitHubMove.html；存档 `U-21-llvm-githubmove.txt` 第 691–694 行。

> In contrast to SVN, Git makes branching easy. Git’s commit history is represented as a DAG, a departure from SVN’s linear history.

意思是：和 SVN 相比，Git 让分支变容易。Git 的提交历史是 DAG（有向无环图），不同于 SVN 的线性历史。
来源：LLVM 项目 “Moving LLVM Projects to GitHub”（提案文档），https://llvm.org/docs/Proposals/GitHubMove.html；存档 `U-21-llvm-githubmove.txt` 第 783–784 行。

同一份提案还写了：现在很多新程序员从 Git 开始，很多人从没用过 SVN、CVS 或别的（第 702–703 行）；许多开发者早已通过 Git-SVN 集成在用 Git（第 707–709 行）。

Python。PEP 385 的日期是 2009 年 5 月 25 日，开头说已经决定换到 Mercurial，现在要做的是实际迁移（`U-27-pep385-hg.txt` 第 96–97 行）；它在我存的页面里没有列出离开 Subversion 的理由。CPython 的开发流程在 2017 年 2 月 10 日搬到 GitHub 上的 Git（`U-24-pep512-hg-to-git.txt` 第 154–155 行）。

KDE。KDE 社区 wiki 的页面写，KDE 在 2010 年决定从 Subversion 迁到 Git，大部分代码已迁完但 Subversion 还在（`U-46-kde-svn-infrastructure-shutdown.txt` 第 131 行）；kdelibs 和 kdebase 的转换在 2011 年 1 月 30 日宣布完成（`U-47-kde-cvs-announce-kdelibs-git.txt` 第 25–26 行）；页面里的时间表写计划在 2014 年 1 月 1 日关闭 svn.kde.org，翻译是例外，仍通过 Subversion 进行（第 177 行及页末的注）。这个页面给的是为什么要把 Subversion 彻底关掉，不是当初为什么迁：

> This very difficult to maintain organisationally, hard to debug sometimes, and causes confusion not only with sysadmin but also with the contributors.

意思是：这在组织上很难维护，有时难以调试，不仅让系统管理员困惑，也让贡献者困惑。（原文如此，缺少 is。「这」指页面前面列的：同时有 git 和 svn 两套服务器、钩子、镜像，很多事要做两遍。）
来源：KDE Community Wiki “Sysadmin/SVNInfrastructureShutdown”（页面最后编辑 2016-05-18），https://community.kde.org/Sysadmin/SVNInfrastructureShutdown；存档 `U-46-kde-svn-infrastructure-shutdown.txt` 第 143 行。KDE 2010 年当时决定迁移的理由，我没有找到当时的公告。

MediaWiki。MediaWiki.org 的 Git/Conversion 页（页面自己标为过时存档）写，2013 年 7 月 svn.wikimedia.org 被设为只读，从 Subversion 到 Git 的迁移完成（`U-51-mediawiki-git-conversion.txt` 第 213 行）。它在决定时写的理由是：

> Our community is very distributed, with many parallel efforts and needs to integrate many different feature efforts. After long consideration, we've decided to move from Subversion to Git.

意思是：我们的社区非常分散，有很多并行的工作，需要整合许多不同的功能开发。经过长时间考虑，我们决定从 Subversion 迁到 Git。
来源：MediaWiki.org “Git/Conversion”（页面标注为过时存档），https://www.mediawiki.org/wiki/Git/Conversion；存档 `U-51-mediawiki-git-conversion.txt` 第 238 行。

汇总：

| 项目 | 什么时候 | 从什么到什么 | 它自己给的理由 | 出处所在小节 |
|---|---|---|---|---|
| FreeBSD | doc 和 src 2020 年 12 月，ports 2021 年 4 月 6 日 | Subversion 到 Git | 合并和 rebase、CI 工具、可靠镜像、签名；来自一位开发者的邮件，不是 core 声明 | §10.3 FreeBSD 段 |
| GCC | 2020 年 1 月 11 日 SVN 设为只读 | Subversion 到 Git | 没有查到理由文档 | §10.3 GCC 段 |
| LLVM | 计划 2019 年 10 月 21 日前完成 | Subversion 到 GitHub（Git） | 自托管 SVN 服务器宕机拖垮 CI；新开发者多从 Git 开始；分支容易、历史是 DAG | §10.3 LLVM 段 |
| Python | 2009 年 5 月起草（Mercurial）；2017 年 2 月 10 日（Git） | Subversion 到 Mercurial，再到 Git | PEP 385 没有列出离开 Subversion 的理由 | §10.3 Python 段 |
| KDE | 2010 年决定，2011 年 1 月转换 kdelibs 和 kdebase，计划 2014 年关闭 svn 服务器 | Subversion 到 Git | 当初理由没有找到；关闭 Subversion 的理由是两套并存难维护 | §10.3 KDE 段 |
| MediaWiki | 2013 年 7 月 | Subversion 到 Git | 社区非常分散，有很多并行的工作 | §10.3 MediaWiki 段 |

反复出现的理由有三类，下面只把对得上的接到九条硬条件上。

合并质量。FreeBSD 说 Git 的合并功能好得多；LLVM 说 Git 让分支容易、历史是 DAG；MediaWiki 说有很多并行的工作要整合。这三处都和 C5·历史必然分叉 里「两个互相看不见的人各自提交，之后必须能合起来」有关。这是我的解读：三个项目都没有用这样的说法，MediaWiki 也没有直接写合并。

基础设施。LLVM 说自托管的 SVN 服务器宕机时 CI 就坏；KDE 说同时维护两套服务器和钩子难以维护；FreeBSD 说镜像不可靠。LLVM 这一条对应 C4·没有人人可写的服务器 的反面：所有人的操作都必须经过的那台机器出问题，就全部卡住。KDE 和 FreeBSD 的两条是运维成本，我不把它们接到某条硬条件上。

工具生态。FreeBSD 说 Git 对新 CI 工具支持更多，LLVM 说新程序员多从 Git 开始。这是外部环境，九条硬条件里没有对应的，我不硬对。

离线提交和本地提交，是 Subversion 开发者自己列的需要（§10.2），对应 C4·没有人人可写的服务器；但在这六个项目引到的页面里，没有一个把它当作迁移理由。所以「离线」这一点，目前只有 Subversion 一方的说法，没有迁走的一方的说法。

### §10.4 两种说法不一致的地方

结论：来源之间有七处需要留意，多数是日期口径和版本口径。每一处下面写了本文跟哪一边。

1. Python 的路径是 CVS 到 Subversion（PEP 347，2004 年），再到 Mercurial（PEP 385，2009 年起草，里面的时间表是 2011 年），再到 Git（PEP 512，2017 年 2 月 10 日完成）。PEP 385 只写「已决定换 Mercurial」，没有列离开 Subversion 的理由，本文因此在表里写「没有列出」。
2. Warner Losh 的邮件说 Apache 已经从 subversion 换到 git（`U-30-freebsd-current-plans-for-git.txt` 第 32–33 行）；Apache 基础设施团队的页面说各项目可选 Subversion 或 Git（`U-26-asf-version-control.txt` 第 52 行），Apache HTTP Server 的页面说源码在 Git、发布区仍是 Subversion（`U-50-httpd-devnotes.txt` 第 88–89、186–187 行）。本文跟 Apache 自己的页面，Warner Losh 的这句只当作他的说法。
3. 1.0 的日期：CHANGES 文件写的是 branching 日期 2004 年 2 月 23 日，不是发布日期；本文只写「切出分支」，不写「发布」。
4. Linus 的演讲是第三方转录，不是官方文稿；本文逐字引用转录，同时每处都注明这一点，不核对视频。
5. 官方书有两个版本被引用：nightly（对应 1.8）和 1.7 版。合并回主干在 1.7 版的书里必须带 `--reintegrate`，1.8 发行说明说这个选项已弃用，改为自动判断（`S-46-relnotes-1.8.txt` 第 203 行）。实验用的是 svn 1.14.5，这类版本差异以实验里直接看到的为准，本节不涉及。
6. 设计说明 notes/subversion-design.html 页首自己写着已过时、最后大更新在 2002 年 10 月（`U-08-notes-subversion-design.txt` 第 8–9 行）；本文只引它的目标清单，并注明是 2002 年的设计说明。
7. KDE 的页面只是 KDE 社区 wiki 的一句话（2010 年决定迁移），不是当时的公告；FreeBSD 的理由来自一个人的邮件，不是 core 团队的声明。本文都按这个等级写。

## §11 逐项对照总表

结论：把 §4 到 §9 的结果收在两张表里。第一张按操作逐项列两边各做了什么。第二张从四个角度概括两个系统：最核心的东西是什么，记录放在哪，没有服务器、历史分叉、版本起名这三件事各怎么处理，各自付出什么。表里的数都出自前面各节，出处在对应的小节里。

### §11.1 按操作对照

| 比较的项 | Subversion | Git | 在哪一节 |
|---|---|---|---|
| 版本叫什么 | 服务器发的递增整数，整棵树一个号，例如 r3 | 按内容算出的哈希，例如 `b945320` | §5 |
| `add` 一个新文件之后 | 本地数据库里多两行，文件内容没有存到别处 | 对象库里多一个文件对象（60 字节），index 里多一条 | §4.2 |
| 改了已有的文件之后 | 没有中间一步，下次提交直接带上 | 要先 `git add` 进 index | §4.2、§4.4 |
| 挑哪些改动进这次提交 | 提交时点名路径，或者事先给文件贴一个标签 | 看 index 里是什么 | §4.4 |
| 提交 B 写了什么 | 服务器：一个 1119 字节的版本文件、一个 104 字节的说明文件、改 `db/current`。本地：一份 44 字节的原文副本、改数据库 | 本地：两个目录对象、一个提交对象、改分支文件。别人要看到还得 push | §4.2、§4.3 |
| 新版本从哪一步起算生效 | 服务器上 `db/current` 的那次改名 | 本机分支文件的那次改名 | §4.3 |
| 写盘时刷不刷盘 | 服务器一次提交刷了 7 次 | 这次跟踪里没有 | §4.3 |
| 相邻版本怎么省空间 | 提交时就存成差异：200 KB 的文件改一行，新版本文件 852 字节 | 先存两份完整的压缩对象（各一万多字节），打包时才变成 38 字节的差异 | §4.5 |
| 改回原来的内容 | 新版本里记一个指向旧数据的位置，不再存一遍 | 文件对象的名字相同，本来就只有一份，只多一个提交对象 | §4.5 |
| 建分支 | 服务器上一次提交，占一个版本号，新版本文件 759 字节；工作副本不动 | 本机写一个 41 字节的文件和一行日志；不产生提交 | §6 |
| 建分支和文件数的关系 | 无关：100、1000、5000 个文件时是 750、755、761 字节 | 无关：都是 41 加 151 字节 | §6.3 |
| 切分支时「两边差在哪」从哪来 | 问服务器，服务器发回差异 | 本机比两棵目录树和 index | §7.1 |
| 切分支随文件数增长的那一步 | 本地数据库里每个文件的那一行都改写 | 整个 index 重写，每个文件查一次状态 | §7.2 |
| 切分支的耗时（只差 3 个文件） | 19.1、24.0、46.3 毫秒，服务器在本机 | 2.4、4.2、6.0 毫秒 | §7.2 |
| 带着本地改动切分支 | 不拒绝：把分支的改动合并进你的文件；改到同一处就留下冲突，切换照样完成 | 逐个路径先判断，有一个会被覆盖就整个拒绝，什么都不动 | §7.3 |
| 合并之后历史里留下什么 | 主干上一个普通的版本，加一个记着「合并过分支的哪些版本」的属性 | 一个有两个父提交的提交 | §8.2、§8.3 |
| 合并出来的文件内容 | 六个文件逐字节相同 | 六个文件逐字节相同 | §8.3 |
| 把分支上的提交逐个搬到新起点 | 命令列表里没有这样的命令 | `git rebase` | §8.6 |
| 标签 | 和分支一样是一次目录复制；之后还能往里提交 | 一个 41 字节的文件；之后的提交不会动它 | §6.4 |
| 目录本身 | 目录有自己的版本；例子里分支上的 `docs` 是个空目录，切过去之后它还在 | 例子里 feature 的树里没有 `docs` 这一项，切过去之后目录没了 | §7.1 |
| 服务器或远端不在时 | 能看改动、能撤销；提交、看历史、建分支、切分支都不行 | 除了 push 和 fetch，都行 | §9.1 |
| 本地多占多少（小例子） | `.svn` 123164 字节，其中数据库 122880 | `.git` 2566 字节 | §9.2 |
| 本地多占多少（1000 个文件） | `.svn` 627802 字节：数据库 598016，原文副本 29780 | `.git` 146696 字节；整理之后 176688，其中 index 80669 | §9.2 |
| 写到一半被杀掉 | 工作副本带锁，要 `svn cleanup`；服务器留下一个没做完的事务；`db/current` 没变 | 留下 `index.lock`，要手工删；index 没变 | §9.3 |

### §11.2 从四个角度概括

| 角度 | Subversion | Git |
|---|---|---|
| 最核心的东西 | 服务器上一棵带路径的目录树，和这棵树的一串编了号的版本 | 按内容命名的对象，提交对象之间用父提交连成一张图 |
| 记录放在哪 | 历史全在服务器的 `db/` 下；本地一个数据库记着每个文件对应服务器的哪个路径、哪个版本，另存一份原文 | 全在本机的 `.git/` 下：对象库、index、引用 |
| 怎么对待「没有共同的服务器」 | 不处理这种情况：前提就是有 | 每条命令都不依赖服务器；两个仓库之间只交换对象和引用 |
| 怎么对待历史分叉 | 两个人同时提交由服务器排先后；要分叉就在树里复制出一个目录 | 分叉随时在本地发生；分支是指向提交的一个小文件 |
| 怎么给版本起名 | 服务器的计数器加一 | 对内容算哈希 |
| 付出的代价 | 离开服务器只能看改动和撤销；合并的历史靠一个属性另外记；切分支要一次往返，本地数据库逐行改写 | 本地要放全部历史；名字是 40 位的哈希，看不出先后；要多理解 index 这一层和「提交不等于发出去」 |

「付出的代价」这一行是我的概括，依据是前面各节的实测；两边的人自己怎么说，见 §3 和 §10。

## §12 硬条件回扣

结论：九条硬条件里，Subversion 不受约束的是 C4·没有人人可写的服务器，由它带出来的 C6·版本名没人发号 和 C5·历史必然分叉 在它那里也换了样子。其余几条两边都要面对，做法有的相同，有的不同。下表每行一条硬条件。对应关系是我的解读。

| 硬条件 | Subversion | Git | 依据 |
|---|---|---|---|
| C1·相邻版本大多相同 | 版本文件只装改动的部分；提交时就存差异；建分支不复制内容 | 没变的目录不重写目录对象；打包时才存差异 | §4.5、§6.2；第五篇 §4.3.2 |
| C2·版本要记来源 | 每个路径记着从哪复制来；合并过什么记在属性里 | 提交对象里的 parent 行，合并的提交有两行 | §8.2、§8.3 |
| C3·一次改动跨多个文件 | 一次提交一个整棵树的版本号，要么全进要么全不进 | 一个提交对象指向一整棵树 | §3.1、§4.3 |
| C4·没有人人可写的服务器 | 不受约束：前提是有这台服务器 | 受约束：所有命令在本机完成 | §9.1 |
| C5·历史必然分叉 | 不会自己分叉：同时提交由服务器排序，文件过期的那一方被拒绝，要先更新。主动建出来的分支之后仍要用 `svn merge` 合回去（§8） | 各自提交成功，之后再合并或变基 | §5.2；第五篇 §6 |
| C6·版本名没人发号 | 不受约束：服务器发号 | 受约束：名字按内容算 | §5 |
| C7·拿到的数据不可信 | 这一篇没有专门测 | 第五篇 §4.4.4 | 无 |
| C8·文件上万操作频繁 | 看改动只比本地的原文副本；建分支和文件数无关；切分支逐行改数据库 | index 里记着大小和时间；建分支和文件数无关；切分支重写 index | §4.4、§6.3、§7.2 |
| C9·随时会被打断 | 版本文件在别处写好再改名，`db/current` 最后改，过程中刷盘；客户端被杀后留下锁 | 锁文件加改名，引用最后改；被杀后留下锁文件 | §4.3、§9.3 |

读这张表：

1. 第四行是根。Subversion 有服务器，所以第五、六行在它那里是另一种情况。
2. 第一、三、八、九行两边都要面对。其中建分支「和文件数无关」这一点，两边都做到了，办法不同：Subversion 靠服务器上不复制内容的目录复制，Git 靠一个指向提交的小文件。
3. 第二行是合并这件事两边差得最远的地方：Git 把「从哪来」写进了版本本身，Subversion 把它放在版本之外的一个属性里。

## §13 回到最初的问题

结论：对照之后，你最初问的四件事可以各补一句：Git 的做法里，哪部分是这类工具都这样做的，哪部分是因为没有服务器才这样做的。

你最初的问题是：「这次我想探索git如何维护版本，分支，操作文件的，想了解git用什么技术，什么核心原理来解决这些问题的。比如，如何快速创建分支，如何快速切换分支，怎么支持切换分支的时候 文件也快速的切换。三大区域的功能是什么，如何支持git完成这些工作的。」

| 问的是什么 | 对照之后能补上的一句 | 在哪一节 |
|---|---|---|
| 怎么维护版本 | 「只存改动的部分」两边都做，只是时机不同。「名字按内容算」是 Git 因为没有服务器才这样做的，Subversion 用服务器发的整数 | §4.5、§5 |
| 如何快速创建分支 | 两边建分支都和项目大小无关。Git 快在不用连服务器、不产生新版本；Subversion 的建分支是服务器上的一次提交 | §6 |
| 如何快速切换分支，文件怎么跟着换 | 两边都只改有差别的那几个文件。Git 快在「差在哪」是本机比出来的；Subversion 要问服务器，而且本地数据库要逐行改。有本地改动时两边的做法相反：Git 拒绝，Subversion 合并进去 | §7 |
| 三大区域的功能 | Subversion 也有和工作目录、index、对象库作用相近的三处：工作文件、本地数据库、原文副本。差别在于：它的数据库不存「下次提交的内容」，原文副本只有上一个版本，历史在服务器。Git 的 index 多出来的作用，是让你在提交前一步一步定下这次提交包含什么 | §4.1、§4.4 |

动笔之前我的待核清单里有一条「SVN 建分支是不是把整个目录拷一遍」。这次实测的结果是不拷：新版本文件里只有一个带 `copyfrom` 的目录节点，5000 个文件时也只有 761 字节（§6.2、§6.3）。

留给后面的：

1. 总结。把六篇里反复出现的做法收成几条能带到别的系统去的方法。
2. 这一篇没有做的对照：远端在另一台机器上时两边的网络往返；Subversion 的权限控制、只取一部分目录、文件加锁这几样 Git 没有直接对应物的功能，只引了文档，没有实测；Mercurial 等别的系统。

## 没有直接看到的

结论：下面按章节列出这一篇里没有直接观察到、没有查到出处、或者只看到结果没有看到过程的地方。正文里遇到时都写明了，这里汇总。

### 来历和各方的说法（§3、§10）

- Subversion 1.0 的正式发布日期：只有 CHANGES 里的切分支日期和官方书「第一版出版时刚到 1.0」，没有一手的发布公告。
- 「CVS done right」口号在 Subversion 一方的出处：没有找到。
- Linus 演讲的视频本身：只有第三方转录，没有对照视频。
- GCC 迁移的理由：没有找到理由文档；周一是否真的可写，没有一手记录。
- FreeBSD core 团队的正式迁移理由：没有找到，只有 Warner Losh 的个人邮件。
- KDE 2010 年当时决定迁移的理由和公告：没有找到，只有社区 wiki 的一句话；Python 离开 Subversion 的理由，PEP 385 没有写。
- Subversion FAQ 里没有讲 Git 的条目；Greg Stein 本人关于 Git 的公开话没有查到；2008 年 Ben Collins-Sussman 的 “Subversion's future?” 只有第三方转引，没有引。
- 「没有暂存区」的明确说法、官方书写明 svn 离线时不能提交的句子：没有找到；§3.3 里「提交需要服务器」是从 commit 的定义读出来的，已在正文标明。
- 大型企业用户（游戏公司等）：没有查，不列。
- 这一部分没有引用实验日志里的运行时数字，只有 svn 版本 1.14.5（`C0-setup.log` 第 2–7 行）。

### 存版本和版本号（§4、§5）

- 提交时套接字上传的内容含义（协议），版本文件里各记录名和 `L2P-INDEX`、`P2L-INDEX` 的含义，`wc.db` 里 `op_depth` 的含义，事务目录名两个数字的含义：没有查到文档出处。
- 提交最后阶段按步骤的完整顺序：资料只有「拼接到原型文件末尾」和「写锁在 `current` 移到位后解锁」两句，我没有读 FSFS 源码；写出的先后只是日志里的顺序。
- 两个提交同时到达服务器时写锁是否让一个等另一个：没有做实验，只从 `flock LOCK_EX` 的语义推测。
- 服务器写版本文件的这九步中间被打断后的状态：没有逐步测。只在客户端刚开始发改动时杀掉过一次（§9.3）；Git 只对 `git add` 做过（第五篇 §3.7）。
- Git 的 `core.fsync` 默认值：没有查，只看到跟踪里没有 fsync。
- 只提交同一个文件里的一部分改动：两边都没有测。Git 一侧没有做和 Subversion 对应的「只提交一个文件」实验。
- `svn add` 之后删掉工作文件会怎样：没有测。
- 事实文件里有一个数和日志差 1：提交结束时事务目录里被删的文件，事实文件写 15 个，`CS-A1-strace.log` 第 347–360 行是 14 个，第 361 行是目录本身，正文按 14 写。
- 失败的提交是否消耗事务号，被拒绝的提交之后服务器上的事务目录：没有看。
- skip-delta 选基规则：实验里只有 r4 到 r6 三个版本，没有验证。
- `svnadmin pack` 之后合计字节为什么少了 101755：没有查。
- Git 的 push 被对方拒绝的情形：没有做实验。

### 建分支和切分支（§6、§7）

- Subversion 版本文件里节点编号各部分的含义、两段二进制索引的内容：没有查。`text`、`cpath`、`copyfrom` 三个字段的含义后来在 FSFS 结构文档里找到了，见 §6.3.1。
- 输出字母 `G`、`C` 的含义，以及 `.r5`、`.2.r5` 各是哪个版本：没有查到逐字的文档出处，`.r5` 与 `.2.r5` 只按文件大小和冲突标记判断，没有逐字节比较。
- `wc.db` 为什么每行都存仓库路径：没有查到文档出处，正文标为我的解读。
- n = 5000 时第一次 `svn copy` 较慢（30.2 毫秒）的原因：没有查。
- Git 在 n = 100、1000 的 `git checkout` 里读了很多工作文件，n = 5000 没有：没有查原因。
- 先提交再带着改动切到别的分支（Subversion 一侧三个时刻里的第三个）：没有实测。
- Subversion 交互模式下的冲突提示：没有测，所有用例都带 `--non-interactive`。
- 能否让服务器拒绝往 `tags/` 里提交：没有查到专门讲标签保护的文档出处，实验里也没有试。
- Git 能不能记录空目录：这次没有测。
- Git 工作目录里同时看两个分支的办法：没有测。
- `git checkout -m` 之后多出的 6 个对象是什么、它在代码里走哪条路径：没有看（§7.3.1）。
- 事实文件里有两个数和日志差 1：`main.c.mine` 和冲突后的 `main.c` 的字节数，事实文件写 107 和 219，日志（`CB-B3-defg-run1.log` 第 76–78 行）是 108 和 220，正文用日志的数。
- 真实远程服务器上的网络开销：所有 Subversion 测量都在一台机器上经本机回环网络做，不含真实网络。

### 合并、离线、大小、被打断（§8、§9）

- 第一次 `svn merge` 提交之前的 `db/current`：日志只在提交之后打印过（`CB-B4-merge-run1.log` 第 155–156 行）。「提交之前服务器没动」靠提交得到 r9 和第三次合并提交之前 `db/current` 仍是 11（`CB-B4-again-run1.log` 第 133–134 行）。
- `svn merge` 的系统调用：没有 strace，不知道它和服务器通信的细节。
- 冲突合并提交之前的 `db/current`：日志没有打印（`CB-B4-conf-run1.log`）。
- `svn:mergeinfo` 的值是 `4-8`、而 `svn mergeinfo --show-revs merged` 只列 r4 r5 r6 的原因；第二次合并的范围从 r9 开始、第三次合并仍改属性的原因：资料报告里没有，没有解释。
- `.merge-right.r10` 里 r10 的含义（topic 上的 T3 是 r9）：没有查到文档出处。
- `svnadmin rmtxns` 或其他清理服务器上遗留事务的办法、svnserve 是否会自己清理：没有运行，没有观察。
- 只在「编辑指令刚开始」这一个时刻打断过 `svn commit`；握手时和数据发完、服务器已在写版本文件时的打断没有测。
- 不带 `--vacuum-pristines` 的 `svn cleanup` 能不能删掉遗留的旧原文副本：没有试；在别的工作副本里提交、本工作副本只 update 时 pristine 是否也遗留：没有测。
- `wc.db` 在 vacuum 之后字节数变化的原因（大项目 598016 → 557056）：没有查。
- Git 的 `core.fsync` 默认值：第五篇没有查，这里也没有查。
- `svn status -u`、`svn lock` 等其他需要服务器的命令、file:// 访问方式下的离线表现：没有试。
- 重命名加合并的场景（U112 说的弱点）：没有测。

## 和预测不一样的地方

结论：下面按章节列出实测和我事先写下的预测不一样的地方。九条预测的总表和编号在 §2.4。

### 存版本和版本号（§4、§5）

- P65（版本库存储和提交顺序）：大轮廓对；版本文件先作为 `txn-protorevs/<事务>.rev` 写好再改名，`revprops` 原地写，另有第二个计数文件 `txn-current` 和第二把锁，两把锁都是 `flock`，共 7 次 `fdatasync`（§4.3 的三行）。
- P71（一个全仓库计数器）：对；UUID 一条要分开说：两台服务器的 UUID 相同是建仓脚本固定的，直接 `svnadmin create` 的两个仓库 UUID 不同（§5.2）。

### 建分支和切分支（§6、§7）

- 没有和 P68、P69 相矛盾的结果。P69 里我没有预测到的细节：冲突时多出第三个文件 `.2.r5`；未纳入版本管理的同名文件记成目录上的树冲突；冲突时切换仍完成、退出码 0；数据库每一行的 `repos_path` 都被改写。

### 合并、离线、大小、被打断（§8、§9）

- P70：整体对，补充三点没有预测到：新增文件在 r9 里记着 `copyfrom: 8 /branches/topic/src/extra.c`；`svn:mergeinfo` 范围是 4-8 而 merged 列表是 r4 r5 r6；没有新提交的合并仍然改属性（`4-11`、`4-12`）。正文 §8.2、§8.4 已写三行。
- P73：部分错。`.svn` 主要是 `wc.db`，不是「工作文件大小」；同一个工作副本里提交 20 次之后 pristine 文件从 5 增到 65（1000 增到 1060），要 `svn cleanup --vacuum-pristines` 才回去。正文 §9.2 已写三行。

## 资料清单

结论：下面是正文引用过的资料，每条后面是存档的文件名，存档在 `src/pages/`。

- Subversion 官方书 Version Control with Subversion（nightly，对应 1.8），What Is Subversion?，https://svnbook.red-bean.com/nightly/en/svn.intro.whatis.html，`U-01-svnbook-whatis.txt`
- Subversion 源码树 notes/subversion-design.html（2002 年 10 月后无大更新），https://svn.apache.org/repos/asf/subversion/trunk/notes/subversion-design.html，`U-08-notes-subversion-design.txt`
- Subversion 源码树 CHANGES，https://svn.apache.org/repos/asf/subversion/trunk/CHANGES，`U-06-svn-CHANGES.txt`（仅按行号转述，未作为引文）
- C. Michael Pilato 等，Subversion Vision and Roadmap Proposal，2010-04-02，https://svn.haxx.se/dev/archive-2010-04/0047.shtml，`U-18-haxx-dev-2010-04-0047.txt`
- Apache Subversion 官网首页，https://subversion.apache.org/，`S-50-home.txt`
- Version Control with Subversion 1.7，Path-Based Authorization，https://svnbook.red-bean.com/en/1.7/svn.serverconfig.pathbasedauthz.html，`S-20-svnbook-pathauthz.txt`
- Version Control with Subversion 1.7，Version Control Basics，https://svnbook.red-bean.com/en/1.7/svn.basic.version-control-basics.html，`S-02-svnbook-vc-basics.txt`
- Version Control with Subversion 1.7，Version Control the Subversion Way，https://svnbook.red-bean.com/en/1.7/svn.basic.in-action.html，`S-03-svnbook-in-action.txt`
- Version Control with Subversion 1.7，序言 What Is Subversion，https://svnbook.red-bean.com/en/1.7/svn.intro.whatis.html，`S-41-svnbook-whatis.txt`
- Karl Fogel，Subversion, decentralized version control, and the future.，2007-06-29，https://svn.haxx.se/dev/archive-2007-06/0780.shtml，`U-17-haxx-dev-2007-06-0780.txt`
- Ben Collins-Sussman，Re: A word of thanks to the Subversion team，2007-06-29，https://svn.haxx.se/dev/archive-2007-06/0781.shtml，`U-16-haxx-dev-2007-06-0781.txt`
- Ben Collins-Sussman 博客 The Risks of Distributed Version Control，2005-11-10，http://blog.red-bean.com/sussman/?p=20，`U-19-sussman-blog-p20.txt`（仅按行号转述）
- Apache Subversion 1.5 Release Notes，https://subversion.apache.org/docs/release-notes/1.5.html，`S-44-relnotes-1.5.txt`
- Subversion 官方书（nightly，对应 1.8）Advanced Merging，https://svnbook.red-bean.com/nightly/en/svn.branchmerge.advanced.html，`U-45-svnbook-advanced-merging.txt`
- Subversion 源码树 notes/meetings/berlin-11-agenda，https://svn.apache.org/repos/asf/subversion/trunk/notes/meetings/berlin-11-agenda，`U-15-notes-berlin-11-agenda.txt`
- Subversion 官方书（nightly，对应 1.8）Appendix B More Disconnected Operations，https://svnbook.red-bean.com/nightly/en/svn.forcvs.disconnected.html，`U-38-svnbook-forcvs-disconnected.txt`
- Apache 基础设施团队，Source Code Repositories at Apache，https://infra.apache.org/version-control.html，`U-26-asf-version-control.txt`
- Apache HTTP Server 项目，Apache Development Notes，https://httpd.apache.org/dev/devnotes.html，`U-50-httpd-devnotes.txt`
- Apache OpenOffice，Source Code，https://openoffice.apache.org/source.html，`U-49-openoffice-source.txt`
- WordPress.org Plugin Handbook，Using Subversion，https://developer.wordpress.org/plugins/wordpress-org/how-to-use-subversion/，`U-25-wordpress-plugin-svn.txt`
- TeX Users Group，TeX Live and Subversion (and Git)，2025/11/03，https://tug.org/texlive/svn，`U-48-tex-live-svn.txt`
- Linus Torvalds，Tech Talk: Linus Torvalds on Git，2007 年 5 月，Git wiki 旧存档 LinusTalk200705Transcript（第三方转录），https://archive.kernel.org/oldwiki/git.wiki.kernel.org/index.php/LinusTalk200705Transcript.html，`U-20-linus-google-talk-transcript.txt`
- Warner Losh，Plans for git，2020-09-19，https://lists.freebsd.org/pipermail/freebsd-current/2020-September/077229.html，`U-30-freebsd-current-plans-for-git.txt`
- FreeBSD 季度状态报告 2020-10 至 2020-12，https://www.freebsd.org/status/report-2020-10-2020-12/，`U-29-freebsd-status-2020q4.txt`（仅按行号转述）
- Joseph Myers，git conversion in progress，2020-01-11，https://gcc.gnu.org/legacy-ml/gcc/2020-01/msg00151.html，`U-31-gcc-ml-2020-01-msg00151.txt`（仅按行号转述）
- LLVM 项目，Moving LLVM Projects to GitHub，https://llvm.org/docs/Proposals/GitHubMove.html，`U-21-llvm-githubmove.txt`
- PEP 385，PEP 347，PEP 512，https://peps.python.org/pep-0385/ 等，`U-27-pep385-hg.txt`、`U-28-pep347-svn.txt`、`U-24-pep512-hg-to-git.txt`（仅按行号转述）
- KDE Community Wiki，Sysadmin/SVNInfrastructureShutdown，https://community.kde.org/Sysadmin/SVNInfrastructureShutdown，`U-46-kde-svn-infrastructure-shutdown.txt`
- MediaWiki.org，Git/Conversion，https://www.mediawiki.org/wiki/Git/Conversion，`U-51-mediawiki-git-conversion.txt`
- Subversion 源码树，subversion/libsvn_fs_fs/structure（trunk），FSFS 的目录和文件说明，https://raw.githubusercontent.com/apache/subversion/trunk/subversion/libsvn_fs_fs/structure，`S-25-fsfs-structure.txt`
- Subversion 源码树，notes/skip-deltas（trunk），https://raw.githubusercontent.com/apache/subversion/trunk/notes/skip-deltas，`S-51-notes-skip-deltas.txt`
- Version Control with Subversion 1.7，第 1 章 Version Control the Subversion Way，https://svnbook.red-bean.com/en/1.7/svn.basic.in-action.html，`S-03-svnbook-in-action.txt`
- Version Control with Subversion 1.7，第 2 章 Basic Work Cycle，https://svnbook.red-bean.com/en/1.7/svn.tour.cycle.html，`S-57-svnbook-tour-cycle.txt`
- Version Control with Subversion 1.7，附录 B More Disconnected Operations，https://svnbook.red-bean.com/en/1.7/svn.forcvs.disconnected.html，`S-27-svnbook-forcvs-disconnected.txt`
- Version Control with Subversion 1.7，svn add 参考页，https://svnbook.red-bean.com/en/1.7/svn.ref.svn.c.add.html，`S-35-svnbook-ref-add.txt`
- Version Control with Subversion 1.7，Changelists 一节，https://svnbook.red-bean.com/en/1.7/svn.advanced.changelists.html，`S-18-svnbook-changelists.txt`
- Version Control with Subversion 1.7，第 4 章 Using Branches，https://svnbook.red-bean.com/en/1.7/svn.branchmerge.using.html，`S-05-svnbook-using-branches.txt`
- Subversion 源码树 notes/subversion-design.html，页首写明最后一次大更新 2002 年 10 月，https://svn.apache.org/repos/asf/subversion/trunk/notes/subversion-design.html，`U-08-notes-subversion-design.txt`
- Version Control with Subversion 1.7，svn copy 参考页，https://svnbook.red-bean.com/en/1.7/svn.ref.svn.c.copy.html，`S-14-svnbook-ref-copy.txt`
- Version Control with Subversion 1.7，第 4 章 Tags，https://svnbook.red-bean.com/en/1.7/svn.branchmerge.tags.html，`S-09-svnbook-tags.txt`
- Version Control with Subversion 1.7，第 4 章 Traversing Branches，https://svnbook.red-bean.com/en/1.7/svn.branchmerge.switchwc.html，`S-08-svnbook-switchwc.txt`
- Version Control with Subversion 1.7，第 4 章 Advanced Merging，https://svnbook.red-bean.com/en/1.7/svn.branchmerge.advanced.html，`S-11-svnbook-advanced-merging.txt`
- Version Control with Subversion 1.7，第 4 章 Basic Merging，https://svnbook.red-bean.com/en/1.7/svn.branchmerge.basicmerging.html，`S-06-svnbook-basicmerging.txt`
- Version Control with Subversion（nightly，对应 1.8），What Is Subversion，https://svnbook.red-bean.com/nightly/en/svn.intro.whatis.html，`U-01-svnbook-whatis.txt`
- Subversion 源码树 subversion/libsvn_fs_fs/structure（trunk），https://raw.githubusercontent.com/apache/subversion/trunk/subversion/libsvn_fs_fs/structure，`S-25-fsfs-structure.txt`
- Apache Subversion 1.8 Release Notes，https://subversion.apache.org/docs/release-notes/1.8.html，`S-46-relnotes-1.8.txt`
- Subversion 源码树 notes/EuroOSCON-2005-vc-bof.txt（2005-10-18），https://svn.apache.org/repos/asf/subversion/trunk/notes/EuroOSCON-2005-vc-bof.txt，`U-07-notes-EuroOSCON-2005-vc-bof.txt`
- Subversion 1.5 Release Notes，https://subversion.apache.org/docs/release-notes/1.5.html，`U-40-relnotes-1.5.txt`
- Version Control with Subversion（nightly，对应 1.8）Advanced Merging，https://svnbook.red-bean.com/nightly/en/svn.branchmerge.advanced.html，`U-45-svnbook-advanced-merging.txt`
- Version Control with Subversion 1.7，svn status 参考页，https://svnbook.red-bean.com/en/1.7/svn.ref.svn.c.status.html，`S-37-svnbook-ref-status.txt`
- Apache Subversion 1.7 Release Notes，https://subversion.apache.org/docs/release-notes/1.7.html，`S-45-relnotes-1.7.txt`

## 待核

### 前几篇待核的说法，这一篇有了结果

| 之前待核的说法 | 这一篇的结果 | 在哪一节 |
|---|---|---|
| 写作素材里的一条：SVN 建分支是不是把整个目录拷一遍 | 不拷。建分支是服务器上的一次提交，新版本文件里只有一个记着「从主干的哪个版本复制来」的目录节点，不含任何文件内容；项目有 5000 个文件时这个文件是 761 字节 | §6.2、§6.3 |
| 第四篇 §3 引过 Linus 2002 年和 2025 年评价 CVS、subversion 的两句话，并注明两处都只有评价、没有说具体哪里不行 | 这次引了他 2007 年那次讲话里说到具体理由的几段原话（分支不难、合并才难），也引了 Subversion 开发者当年的回应。讲话的文字稿是第三方整理的 | §10.1、§10.2 |
| 第二篇 §5.1、§5.3 在小仓库上看到：SVN 全库一个版本号；在过期的基础上提交被拒；服务器停掉后只有 `svn status` 和 `svn diff` 还能用。当时只看了命令的结果 | 这次看到了号码是服务器在哪一步定下的、被拒时的报错原文，并把停掉服务器之后的 17 条命令逐条列了出来 | §5.2、§9.1 |

### 这一篇里不是日志或文档直接给出的、是我推出来或没有看全的

1. 所有 Subversion 的耗时都是客户端和服务器在同一台机器上量的。真实的远程服务器会慢多少，没有测（§2.6、§7.2）。
2. 和项目规模有关的结论只来自 100、1000、5000 个文件三档，每档只量了一轮（§6.3、§7.2）。
3. 没有读 Subversion 的源码。版本文件、本地数据库里字段的含义，只写了文档里有出处的（§4.5、§8.2）。
4. 「Subversion 没有暂存区」是我对实验结果的概括。官方的书没有用这个说法，它的说法是 `svn add` 把文件排进下次提交、`svn commit` 把所有改动发出去（§4.4）。
5. 「合并之后是一个普通的版本，没有第二个前驱」：依据是版本文件和属性里没有看到这样的字段，以及文档说合并的结果和手工修改没有区别。文档里没有找到一句直接这样说的话（§8.2）。
6. Subversion 里没有和 `git rebase` 对应的命令：依据只是命令列表里没有。没有查它有没有别的办法达到同样的效果（§8.6）。
7. 没有新内容时再合并一次，属性仍然会变。只记了现象，没有查原因（§8.4）。
8. 切分支时 Git 在 100 和 1000 个文件那两档读了很多工作目录里的文件，5000 个文件那一档没有读。没有查原因（§7.2）。
9. 提交被杀掉的实验只在一个时刻打断过（客户端刚开始发改动的时候）。服务器上留下的那个事务怎么清、会不会自己清，没有测（§9.3）。
10. 各处差别对应哪条硬条件、各自付出什么代价（§11.2、§12），是我的解读。
11. 「谁在用 Subversion」只列了能从项目自己的页面上查到的几个，不代表全部。没有查到游戏公司等常被提到的用户的第一手说明（§3.4）。
12. C7·拿到的数据不可信 这一条，没有做两边的对照实验（§12）。

## 修订记录

| 时间 | 修订摘要 | 触发原因 |
|---|---|---|
| 2026-11-23 | 初稿：Subversion 的来历和定位；存一个版本；版本号；建分支；切分支；合并；服务器不在、大小、被打断；两边的人怎么说、谁迁走了；逐项对照总表；硬条件回扣。七张示意图，32 张终端图，81 条核对过原文的引文 | 按你定的做法：只比 Subversion，比细；在实验虚拟机里装上实际跑，同样的小项目同样的操作；设计上的说法用官方文档作出处 |
| 2026-11-23 | 新增 §7.3.1（带着改动切分支的两种情形并排：文件在两个分支上相同就带过去，不同时 Git 拒绝、Subversion 合并；Git 加 `-m` 之后和 Subversion 默认做法一样，改到同一行就留下冲突，已经 add 的改动加 `-m` 也被拒。实验 B7，三张终端图） | 你对提问的回答「git 会把改动也显示到目标分支的工作区。svn不知道」（Git 那一半不对：这个文件两边不同，Git 会拒绝） |
| 2026-11-23 | 新增 §6.3.1（建分支的新版本文件里是三个目录节点：新分支、`/branches`、根；新分支的节点内容指向已有的数据并记着复制来源，所以不随文件数变大；字段含义引 FSFS 结构文档；一张终端图）；§6.2、§6.3 里两处「没有查到」改成指向这一节 | 你对提问的回答「记录的是文件树的头节点」（方向对） |
| 2026-11-23 | 新增 §8.3.1（先说为什么合并之后要记一笔，再分别给出 Git 的两行 `parent` 和 Subversion 的 `svn:mergeinfo` 属性长什么样、以后怎么查，最后说为什么两边记法不同；两张终端图） | 你对提问的回应「这个问题不清楚」（原来的 §8.3 直接上对照表，没有先讲清为什么要记、记的东西长什么样） |
| 2026-11-23 | 两处说法收紧：§0 结论里「三件事都从同一个前提来」改成前两件直接来自有没有服务器、第三件还要加上两条设计；§12 的 C5·历史必然分叉 一行补上主动建的分支仍要合并；§2.5 里核对过的引文数从 81 改成现在的 82 | 写第七篇时通读前六篇，发现这两处说得太满 |
