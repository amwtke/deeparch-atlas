# Git 核心原理 · 第五篇：顺着三个例子读源码

> 这次我想探索git如何维护版本，分支，操作文件的，想了解git用什么技术，什么核心原理来解决这些问题的。比如，如何快速创建分支，如何快速切换分支，怎么支持切换分支的时候 文件也快速的切换。三大区域的功能是什么，如何支持git完成这些工作的。

前四篇是从外面看 Git：它是什么，为什么是这样，磁盘上有哪几样结构，当年是怎么来的。这一篇进到代码里面。写法是你定的：顺着 add、commit、push、checkout、merge、rebase 这几条命令讲源码，用三个例子，讲关键的数据结构和关键的架构代码，多用例子，多用图。

源码是 Git 2.53.0，和前几篇实验用的是同一个版本。每个结论有两样依据：源码里的文件和行号；把这个版本编成带调试信息的程序之后，用调试器在关键函数上停下来打印出的调用链和变量值。每个例子另有一个手写的小程序，把这条命令的核心规则重做一遍，再让 Git 来判对不对。

有一处先说清。你最初说的「三大对象」「三个数据结构」，这一篇按代码里实际的结构来讲，不凑「三」这个数：

1. 对象库里的对象有四种：文件对象（blob）、目录对象（tree）、提交对象（commit）、标签对象（tag）。三个例子用到前三种。
2. 一个仓库在磁盘上有三样结构：对象库、index、引用。这是第三篇定下的说法，这一篇沿用。再加上工作目录，一共四处。
3. 这四处在代码里各对应哪个结构体，放在 §3 源码地图里。

## 硬条件速查（C1~C9）

九条硬条件是第二篇 §7 定下的，编号不变。这里每条三行：内容、为什么不能再拆、这一篇里它落在哪段代码上。

#### C1·相邻版本大多相同

一次提交只改整棵树里很少的几个文件。
不能再拆：一次改动解决一件事，这是人写代码的方式。
这一篇里：提交时没变的子目录不重写目录对象（§4.3.2）；push 只发新提交的树里有、对方那个旧提交的树里没有的 4 个对象（§4.4.3、§4.4.3.1）；合并时三边名字相同的路径和整棵子目录当场定下，不读内容（§6.2.4）。

#### C2·版本要记来源

每个版本必须记着它是从哪个或哪几个版本改来的。
不能再拆：没有这条信息，就没有「前一个版本」和「共同祖先」。
这一篇里：提交对象的文本里有 parent 行（§4.3.3）；merge 靠它找共同祖先（§6.2.2）；rebase 直接拿被搬提交的父提交当共同祖先（§6.4.4）。

#### C3·一次改动跨多个文件

一次改动常常同时落在几个文件上，必须作为一个整体进入历史。
不能再拆：只进一半的状态不能用。
这一篇里：提交对象指向一个根目录对象，根目录对象由 index 里的全部记录生成（§4.3.2）。

#### C4·没有人人可写的服务器

不存在一台所有参与者都能写、都得经过的机器。
不能再拆：谁有写权限是组织问题，上千人不可能都排队等一台机器或一个人。
这一篇里：add、commit、branch、checkout、merge、rebase 六条命令都只读写本机的文件。只有 push 连另一个仓库，而且对方只是另一份同样结构的仓库（§4.4）。

#### C5·历史必然分叉

两个人各自在同一个版本上提交，历史就分成两条，之后还要合并。
不能再拆：只要允许离线提交，分叉就一定发生。
这一篇里：分支是一个 41 字节的文件（§5.2）；merge 和 rebase 是把分开的两条线接起来的两种做法（§6）。

#### C6·版本名没人发号

没有中心就没有全局计数器，名字只能由各人手里的内容算出来。
不能再拆：两个互不联系的人协商不出不撞的编号。
这一篇里：写对象之前先拼出「类型 长度」的头，对头加内容算哈希，哈希就是名字（§3.3、§4.2.3）。手写程序按同样的办法算，名字和 Git 的相同（§4.5、§6.7）。

#### C7·拿到的数据不可信

磁盘、网络、别人的机器都可能把数据弄坏或改掉，拿到手要能自己验。
不能再拆：这些环节都不在自己控制之内。
这一篇里：push 的接收端先把收到的对象放进隔离目录，检查能从引用连通之后才搬进正式的对象库（§4.4.4）。

#### C8·文件上万操作频繁

仓库有上万个文件，每天几十次提交，每次操作只能花零点几秒。
不能再拆：文件数和提交数是项目本身的规模。
这一篇里：index 记录里存着文件的大小和时间（§3.4）；切分支写完一个文件，立刻把它的大小和时间抄回 index 记录（§5.3.6）；两边相同的子目录不去对象库里读（§5.7）。

#### C9·随时会被打断

任何一步都可能被打断，打断之后仓库还得能用。
不能再拆：打断的时刻不由程序决定。
这一篇里：写任何一个会被覆盖的文件，都是先写 `.lock` 再改名（§3.7）；对象先写临时文件再取最终的名字（§4.2.3）；引用总是最后改（§4.3.4、§5.3.7）。§3.7 实际打断了三次，看各留下什么。

## §0 从第四篇走到这一篇：三件事记住

结论：三个例子各留下一句话。例一：一个文件从工作目录到远端，经过的是「写对象、改 index、改引用」这三步，push 只是把这三步的结果搬到另一份仓库。例二：切分支是把两棵树和 index 逐个路径比一遍，先删后写工作目录，最后才改 HEAD。例三：merge 和 rebase 进的是同一段三方合并的代码，区别在喂进去的三棵树、结果提交有几个父提交、最后动哪个引用。

### §0.1 例一：add、commit、push

因为 C6·版本名没人发号 和 C3·一次改动跨多个文件，一份改动要进历史，得先把内容变成按哈希命名的对象，再有一份完整的清单说明这一次提交包含哪些路径。要解决的是：这两件事怎么分步做，每一步被打断了也不坏（C9·随时会被打断）。所以代码里是三步：

1. `git add` 把文件内容写成一个文件对象，在 index 里加一条记录。
2. `git commit` 按 index 写出目录对象，再写一个提交对象，最后改分支文件。
3. `git push` 按对方报出的分支位置算出要发哪些对象，打成一个包发过去；对方收下、检查，再改它自己的分支文件。

例子里新增的是 `docs/guide.md` 一个文件。三步下来本机新增 4 个对象：1 个文件对象、2 个目录对象、1 个提交对象。push 发过去的也正是这 4 个。

### §0.2 例二：建分支和切分支

因为 C5·历史必然分叉，要有办法给历史的每个头起名字，并且能在几个头之间来回换。要解决的是：换的时候工作目录里上万个文件不能全部重写（C8·文件上万操作频繁），还不能把没提交的改动盖掉。所以代码里：

1. 建分支只走引用：写一个 41 字节的文件，追加一行日志。不碰对象库、index、工作目录。
2. 切分支用到全部四处：从引用找到目标提交；从对象库同时读当前提交和目标提交的两棵树；拿 index 里的记录逐个路径判断是保留、删除还是换成目标版本；按判断结果先删后写工作目录；写回 index；最后改 HEAD。

例子里从 main 切到 feature，6 个路径里 3 个保留、1 个删除、2 个写入；`docs` 目录消失，`src/net` 目录出现；没有新增任何对象。

### §0.3 例三：merge 和 rebase

因为 C5·历史必然分叉，分开的两条线要能接起来；因为 C2·版本要记来源，接的时候要知道两条线是从哪里分开的。要解决的是：怎么把两边的改动合到一起，以及合完之后历史记成什么样。所以有两种做法，代码里它们共用同一段三方合并：

1. merge 做一次三方合并：共同祖先是两条线的分叉点，我方是当前分支的末端，对方是另一条线的末端。结果是一个有两个父提交的提交，当前分支挪到它上面。
2. rebase 对要搬的每个提交各做一次三方合并：共同祖先是被搬的那个提交的父提交，我方是当前的 HEAD，对方是被搬的提交。每次的结果是一个只有一个父提交的新提交。全部搬完，被 rebase 的那个分支挪到最后一个新提交上。

例子里同一段分叉历史两种各做一遍。merge 进合并代码 1 次，rebase 进 2 次。没有冲突时，两边最后的根目录对象是同一个，名字都是 `76926bd`。

### §0.4 三件事对照

| 例子 | 是什么 | 为什么是这样 |
|---|---|---|
| 例一 add → commit → push | 写对象、改 index、改引用，三步分开做；push 把结果搬到另一份仓库 | 名字由内容算出（C6·版本名没人发号），一次提交是一份完整清单（C3·一次改动跨多个文件），每一步都能被打断（C9·随时会被打断） |
| 例二 建分支、切分支 | 建分支只写引用；切分支是两棵树加 index 逐路径判断，先删后写，HEAD 最后改 | 历史有多个头（C5·历史必然分叉），换头时只能动有差别的路径（C8·文件上万操作频繁） |
| 例三 merge、rebase | 同一段三方合并代码；喂进去的三棵树不同，结果提交的父提交个数不同，最后动的引用不同 | 分叉之后要合（C5·历史必然分叉），合要靠记下来的来源找共同祖先（C2·版本要记来源） |

三个例子之间的关系：例一里写对象、写 index、改引用的那几个函数，例二、例三都会再用到。例二里「两棵树加 index 逐路径判断」那一套（`unpack_trees`），例三里又出现了三次：merge 把合并结果换进工作目录时用它，rebase 开头把 HEAD 挪到目标上时用它，快进时也用它。§7 把这些反复出现的代码列成一张表。

## §1 一张概览图

结论：七条命令里，只有 `git branch` 只动一处；`git add` 动两处，`git commit` 动三处；`git checkout`、`git merge`、`git rebase` 四处都动；`git push` 本机只动一个引用，其余都发生在远端。

![七条命令各动哪里](pics/05-overview.svg)

从图上能读出五件事：

1. 横向是五列：工作目录、index、对象库、引用、远端仓库。格子里写的是这条命令在例子里往那里写了什么，短横线表示没有往那里写。颜色和前几篇一致：蓝是工作目录，橙是 index，紫是对象库，绿是引用。
2. 例一的三行从左往右推进：add 写对象库和 index，commit 写 index、对象库和引用，push 写远端和本机的一个引用。
3. 例二的两行差别最大：`git branch` 只有引用一列有内容；`git checkout` 除了对象库以外都有内容；对象库那一格是短横线，因为它只从对象库里读，不往里写。
4. 例三的两行动的地方相同，写的东西不同：merge 新增 4 个对象，rebase 新增 7 个；merge 动的是当前分支，rebase 动的是被搬的那个分支。
5. 每个格子里灰色的小字是干这件事的函数名。同一个函数名在不同的行里重复出现，§7 汇总。

各部分在后文的位置：

| 内容 | 讲什么 | 在哪一节 |
|---|---|---|
| 实验怎么做的 | 调试版、调试器、共用的小仓库、预测对照 | §2 |
| 源码地图 | 命令怎么进到代码；对象、index、引用、仓库、锁文件在代码里是什么 | §3 |
| 例一 | `git add`、`git commit`、`git push` | §4 |
| 例二 | `git branch`、`git checkout` | §5 |
| 例三 | `git merge`、`git rebase` | §6 |
| 合起来看 | 三个例子里反复出现的几段代码 | §7 |

## §2 实验是怎么做的

结论：全部实验都在第二篇起用的那台 Linux 实验虚拟机里做。Git 2.53.0 的源码编成不优化、带调试信息的程序，用调试器在函数入口停下，打印调用链和变量。三个例子共用一个小仓库，提交时间固定，所以提交名每次都一样。我事先写了九条预测，四条对，五条有出入（§2.4）。

### §2.1 环境

1. 源码：Git 的标签 `v2.53.0`，对应提交 `67ad42147a`。622 个 `.c` 文件，333 个 `.h` 文件，共 426710 行（`D0-setup.log`）。
2. 编译：`make CFLAGS='-O0 -g3 -fno-omit-frame-pointer'`，关掉了网络传输、图形界面、Perl、Python 等用不到的部分，9 秒编完（`D0-build.log`）。编出来的 `git --version` 是 2.53.0。
3. 调试器：系统自带的 gdb 17.1 在这台虚拟机上一运行程序就报错（虚拟机的处理器有一种扩展指令而没有另一种，调试器读不到它要的寄存器，`D0-smoke-gdb17-fail.log`）。换成自己编译的 gdb 16.3，再打一个让它跳过这种扩展的本地补丁之后能用（`D0-gdbbuild.log`、`D0-gdbpatch.log`）。这个补丁只影响调试器，不影响被调试的 Git。
4. 身份：实验里的提交者固定写成 `lab <lab@example.invalid>`，不读任何全局配置。
5. 做法：每跑一种跟踪，都从准备好的仓库整个复制出一份新的再跑，互不影响。不带调试器的结果记录各跑两遍并比较；带调试器的日志里有内存地址，每次不同，只跑一遍。

调试器是这样用的：写一个命令文件，在几个函数上设断点，每次停下就打印调用链和几个变量，然后继续。下面是第一次试用时 `git add` 停在写对象那个函数上的输出：

![调试器停在 write_loose_object：从 cmd_add 到这里的十二层调用](pics/05-shot-d0-smoke.svg)

从图上看：最下面一行是 `cmd_add`，最上面一行是 `write_loose_object`，中间每一行是一层调用，右边是源码的文件名和行号。`hdr="blob 6"` 是这个对象的头。后面各节的调用链都是这样得到的。

### §2.2 三个例子共用的小仓库

小仓库由一个脚本建出来（`src/05-deep-base.sh`）。提交的时间写死在脚本里，所以在任何目录里建，得到的提交名都相同。

| 记号 | 提交名 | 在哪个分支 | 这个提交做了什么 |
|---|---|---|---|
| A | `1fc4a4e` | main | 第一个提交：`README.md`、`src/main.c`、`src/util.c`、`src/util.h` |
| B | `b945320` | main | 新增 `docs/guide.md`。例一跟踪的就是这个提交怎么做出来 |
| C | `916bdbc` | feature | 改 `src/main.c` 一行，新增 `src/net/socket.c`，删掉 `docs/guide.md`。例二用 |
| M1 | `cc94b12` | main | 改 `README.md`，末尾加一行。例三用 |
| M2 | `4f4995a` | main | 改 `src/main.c` 的末尾 |
| T1 | `06dd411` | topic | 改 `src/main.c` 的开头 |
| T2 | `8b65486` | topic | 新增 `src/extra.c` |

例一从 A 出发做出 B。例二在 B 和 C 之间来回切。例三的历史是 main：B、M1、M2，topic：B、T1、T2；M2 和 T1 改的是同一个文件的不同位置。

### §2.3 脚本、日志和手写的小程序

| 部分 | 日志 | 内容 | 用在哪一节 |
|---|---|---|---|
| 环境 | `D0-*.log` | 取源码、编译、调试器、第一次试用 | §2.1 |
| 源码地图 | `DS-*.log` | 命令分发、对象、index、引用、锁文件的调试器输出；三种打断实验 | §3 |
| 例一 | `D1-a-*`（前后记录）、`D1-b-*`（系统调用）、`D1-c-*`（调试器）、`D1-d-*`（push 两头的往来和包的内容）、`D1-e-mini.log` | add、commit、push | §4 |
| 例二 | `D2-a-*`、`D2-b-*`、`D2-c-*`、`D2-d-timeline.log`、`D2-e-mini.log` | branch、checkout 的五种情形 | §5 |
| 例三 | `D3-a-*`、`D3-b-*`、`D3-c-*`、`D3-d-ff.log`、`D3-f-conflict-*`、`D3-e-mini.log` | merge、rebase、快进、冲突 | §6 |

每一部分的事实汇总在 `src/logs/FACTS-deep-*.md` 里，带日志行号。脚本是 `src/05-deep-*.sh`，调试器的命令文件是 `src/*.gdb`。

四个手写的小程序，都只用 Python 标准库。前两个不调用 Git 的任何命令，自己读对象、自己算名字、自己写对象；后两个读树和写对象时调用 Git 的几条底层命令：

| 程序 | 行数 | 做什么 | 让 Git 判的结果 | 在哪一节 |
|---|---|---|---|---|
| `05-mini-objects.py` | 53 | 解压并打印一个对象 | 和 `git cat-file -p` 一致 | §3.8 |
| `05-mini-add-commit.py` | 104 | 自己写文件对象、写 index、写目录对象和提交对象、改分支文件 | `git status` 为空，`git fsck --strict` 没有报错，提交名等于 `b945320` | §4.5 |
| `05-mini-switch.py` | 98 | 按规则预测一次切换会保留、删除、写入哪些路径 | 四种情形的预测和 Git 实际做的一致，有一处差别 | §5.9 |
| `05-mini-merge-rebase.py` | 115 | 用同一个三方合并函数把 merge 和 rebase 各做一遍 | 目录对象名和提交名和 Git 的完全相同 | §6.7 |

文中引用的源码段，我用脚本 `src/05-check-src.py` 逐行和 2.53.0 的源文件比对过，结果在 `src/logs/Q5-check-src.log`：88 段全部对上（初稿时是 84 段，后来补的三个小节又加了 4 段）。被引用到的源文件复制了一份放在 `src/git-2.53.0/` 下，行号以它为准。

### §2.4 预测对照

看到结果之前，我按自己对 Git 源码的印象写了九条预测（P50 到 P58）。下表是对照。对的四条：P51、P54、P57、P58。有出入的五条：P50、P52、P53、P55、P56，出入的地方在各节里用「我原先的预测」三行写出。

| 编号 | 预测的是什么 | 结果 | 出入在哪 | 在哪一节 |
|---|---|---|---|---|
| P50 | `git add` 的调用链；对象先写临时文件再改名 | 大体对 | 2.53.0 里已经没有 `write_object_file` 这个函数；临时文件变成最终名字用的是先建硬链接再删临时名，不是改名 | §4.2 |
| P51 | `git commit` 只给失效的目录写目录对象；引用事务的顺序 | 对 | 细节：事务的对象是 HEAD，日志先写 HEAD 的再写分支的；之后还有一个事务删 AUTO_MERGE | §4.3 |
| P52 | `git push` 两头的进程、发 4 个对象、对端隔离后入库 | 大体对 | 喂给打包进程的两行，顺序是先「^旧」后「新」，我写反了 | §4.4 |
| P53 | `git checkout` 的调用链；两边相同的子目录整个跳过 | 部分对 | 相同的子目录省掉的只是读目录对象，里面每个路径仍各判断一次；index.lock 是一开始就建的；被替换的文件是先删再建 | §5.3、§5.7 |
| P54 | `git branch` 只走引用 | 对 | 无 | §5.2 |
| P55 | `git merge` 进一次合并代码，三棵树是哪三棵，新增哪些对象 | 大体对 | 入口多绕了一层；只在一边新增的文件不是在遍历三棵树时当场定的 | §6.2 |
| P56 | `git rebase` 逐个搬，每次的三棵树，新提交一个父提交 | 大体对 | 待办清单每行的写法不同；`ORIG_HEAD` 是开头写的，不是结尾 | §6.4 |
| P57 | 两者在代码上的区别 | 对 | 无 | §6.5 |
| P58 | 没有冲突时两边最后的根目录对象相同 | 对 | 都是 `76926bd` | §6.5 |

## §3 源码地图：命令怎么进到代码，四样东西在代码里是什么

结论：任何一条 Git 命令进到代码，走的都是同一条路：`main` → `cmd_main` → `run_argv` → `handle_builtin` → `run_builtin` → `cmd_xxx`，三个例子的十三个命令都是这样。进了命令函数之后，内存里的东西围绕一个 `struct repository` 展开：对象库里的对象、index、引用各有自己的结构，写盘时共用同一个办法，就是先写 `.lock` 文件再改名。这一节按这个顺序把地图画出来，后面三个例子都在这张图上找位置。

### §3.1 一条命令怎么走到 cmd_xxx

结论：`git commit` 在 `main` 之后经过五个函数才到 `cmd_commit`，中间只做三件事：按名字查 `commands[]` 表，按表项里的选项位找仓库、找工作目录，然后调表项里的函数指针。13 个命令都在这张表里，`git-add` 这类文件名只是同一个可执行文件的硬链接。

先看设置：仓库里已有提交 A（`1fc4a4e`），`docs/guide.md` 已经 add 进 index；在 gdb 下执行 `git commit -q -m 'B: add guide'`；之后 `git log --oneline` 是 `b945320 B: add guide` 和 `1fc4a4e A: first commit`（`DS-dispatch.log` 第 135–137 行）。

调用链全貌（断点都在 `DS-dispatch.log`）：

| 步 | 函数（文件:行） | 做什么 | 证据 |
|---|---|---|---|
| 1 | `main`（common-main.c:4） | 调 `init_git`，再调 `cmd_main`，最后 `exit` | 第 53–55 行 |
| 2 | `init_git`（common-init.c:34） | 进程启动初始化；第 53 行调 `initialize_repository` | 第 53–55 行 |
| 3 | `initialize_repository`（repository.c:53） | 给全局仓库建内存对象池和空 index，此时 `gitdir` 还是空 | 第 56–60 行 |
| 4 | `cmd_main`（git.c:916） | 取程序名，吃掉 `-C`、`-c` 这类全局选项，把剩下的参数交给 `run_argv` | 第 61–63 行 |
| 5 | `run_argv`（git.c:835） | 先试内建命令，没命中才去找独立程序 | 第 64–67 行 |
| 6 | `handle_builtin`（git.c:747） | 用 `get_builtin`（git.c:684）查表，命中后调 `run_builtin`，返回值直接 `exit` | 第 68–72 行 |
| 7 | `run_builtin`（git.c:466） | 按选项位做准备，再调 `p->fn` | 第 73–81 行 |
| 8 | `setup_git_directory`（setup.c:2061） | 向上找 `.git` | 第 82–87 行 |
| 9 | `repo_set_worktree`（repository.c:235） | 记下工作目录路径 | 第 88–96 行 |
| 10 | `repo_set_gitdir`（repository.c:155） | 填 `gitdir`、`commondir`，建对象库，算出 `index_file` | 第 97–105 行 |
| 11 | `setup_work_tree`（setup.c:488） | 因为有 `NEED_WORK_TREE`，切到工作目录根 | 第 106–110 行 |
| 12 | `cmd_commit`（builtin/commit.c:1698） | 命令函数本体 | 第 111–117 行 |

![一条命令从 main 到 cmd_commit 的路径](pics/05-dispatch.svg)

从图上能读出：

1. 第 1 到第 7 步在所有命令里都一样，从第 8 步起由表项的选项位决定做不做。
2. `git commit` 的表项选项值是 9，即 `RUN_SETUP`（1）加 `NEED_WORK_TREE`（8），所以第 8 到第 11 步都走了。
3. 第 3 步在第 10 步之前：仓库的内存结构先建好，路径等第 8 到第 10 步再填进去。

第一处，`main` 只有两件事，看不到任何命令的名字：

```c
/* common-main.c:4-13 */
int main(int argc, const char **argv)
{
	int result;

	init_git(argv);
	result = cmd_main(argc, argv);

	/* Not exit(3), but a wrapper calling our common_exit() */
	exit(result);
}
```

`init_git(argv)` 只在进程启动时调一次，它的 common-init.c:53 把全局的 `the_repository` 建起来（`DS-dispatch.log` 第 56–60 行：此刻 `->parsed_objects=(nil) ->index=(nil) ->gitdir=(nil)`，断点在函数入口，赋值还没发生）。

第二处，命令表的一项是三个成员：

```c
/* git.c:33-37 */
struct cmd_struct {
	const char *cmd;
	int (*fn)(int, const char **, const char *, struct repository *);
	unsigned int option;
};
```

`cmd` 是命令名，`fn` 是命令函数，`option` 是选项位（git.c:21-31 定义了七个，值由 gdb 确认：`RUN_SETUP=1`、`NEED_WORK_TREE=8`，`DS-dispatch.log` 第 123 行）。表 `commands[]` 在 git.c:529-682，按字母序，一共 146 项（第 81 行；`git --list-cmds=builtins` 也是 146 行，第 19–20 行）。commit 的表项是 git.c:556 的 `{ "commit", cmd_commit, RUN_SETUP | NEED_WORK_TREE }`，gdb 里看到 `{cmd = "commit", fn = <cmd_commit>, option = 9}`（第 121 行），地址是 `commands+576`，每项 24 字节（`DS-dispatch.log` 第 74 行；`DS-objects.log` 第 30 行），所以它在表里排第 25 个。`get_builtin` 对这张表做的是顺序比较名字（git.c:686-690）。

第三处，`run_builtin` 在调函数前做准备，核心是下面两块：先按选项位找仓库，再切工作目录并调函数指针。

```c
/* git.c:479-481 */
	if (run_setup & RUN_SETUP) {
		prefix = setup_git_directory();
		no_repo = 0;
```

```c
/* git.c:499-506 */
	if (!help && p->option & NEED_WORK_TREE)
		setup_work_tree();

	trace_argv_printf(argv, "trace: built-in: git");
	trace2_cmd_name(p->cmd);

	validate_cache_entries(repo->index);
	status = p->fn(argc, argv, prefix, no_repo ? NULL : repo);
```

`RUN_SETUP` 找不到仓库就直接报错退出；`RUN_SETUP_GENTLY` 找不到也继续（git.c:482-484），`index-pack` 用的是后一种。`receive-pack` 的选项是 0（git.c:632），它在自己的函数里找仓库。进入 `cmd_commit` 时 gdb 里 `prefix` 是空，因为命令在工作目录根下执行（`DS-dispatch.log` 第 124 行）。命令函数有四个参数，最后一个 `struct repository *` 是 2.53.0 里带的。

第四处，硬链接。`cmd_main` 里如果程序名以 `git-` 开头，就去掉前缀直接调 `handle_builtin`（git.c:943-949）。实验虚拟机里 `git-add`、`git-commit`、`git-receive-pack` 等 13 个文件和 `git` 是同一个 inode `1878927`（`DS-dispatch.log` 第 2–14 行），硬链接数 147（第 16–17 行）。不是硬链接的是 `git-daemon`、`git-filter-branch`、`git-merge-octopus` 这类（第 22–39 行），三个例子都没用到。三个例子里的 13 个命令都是内建：

| 命令 | 命令函数 | 选项位 |
|---|---|---|
| add / commit / checkout / switch / merge / rebase | `cmd_add`（builtin/add.c:379）、`cmd_commit`（commit.c:1698）、`cmd_checkout`（checkout.c:1988）、`cmd_switch`（checkout.c:2038）、`cmd_merge`（merge.c:1362）、`cmd_rebase`（rebase.c:1087） | `RUN_SETUP \| NEED_WORK_TREE` |
| branch | `cmd_branch`（builtin/branch.c:709） | `RUN_SETUP \| DELAY_PAGER_CONFIG` |
| push / pack-objects | `cmd_push`（push.c:546）、`cmd_pack_objects`（pack-objects.c:4867） | `RUN_SETUP` |
| rev-list / unpack-objects | `cmd_rev_list`（rev-list.c:626）、`cmd_unpack_objects`（unpack-objects.c:613） | `RUN_SETUP \| NO_PARSEOPT` |
| index-pack | `cmd_index_pack`（index-pack.c:1878） | `RUN_SETUP_GENTLY \| NO_PARSEOPT` |
| receive-pack | `cmd_receive_pack`（receive-pack.c:2578） | 0 |

push 起的子进程也是同一个二进制：本端起 `git pack-objects`，对端由 `/bin/sh -c "git-receive-pack '<路径>'"` 启动，再起 `git unpack-objects` 和 `git rev-list`（`DS-modules-ex1.log` 第 177–199 行）。对端这些子进程没有放进 gdb，函数名来自源码和 `GIT_TRACE`，没有断点证据。

这一段分发代码没有碰对象库、index、引用文件。它只填 `the_repository` 里的路径（第 126–132 行：`gitdir=.git`、`index_file=.git/index`、`refs_private=(nil)`、`index->cache_nr=0 index->initialized=0`），index 还没读，引用库还没建。

![commit 入口处的调用栈和命令表项](pics/05-shot-dispatch-stack.svg)

从图上看：栈从下往上是 `main`、`cmd_main`、`run_argv`、`handle_builtin`、`run_builtin`、`cmd_commit`，`$1` 那行就是被选中的表项。

### §3.2 源码目录一览

结论：Git 2.53.0 的源码平铺在根目录，命令函数在 `builtin/` 下，其余按「一个结构一个文件」放。下面 30 个文件覆盖三个例子要读的全部代码，行数是 `wc -l` 数出来的（`.c` 和 `.h` 分开数的用斜线隔开）。

| 文件 | 行数 | 管什么 | 哪个例子用到 |
|---|---|---|---|
| common-main.c / common-init.c | 13 / 63 | `main`、进程启动初始化 | 三个都用 |
| git.c | 1010 | `commands[]` 表、`run_builtin` | 三个都用 |
| setup.c | 2747 | 找仓库、设工作目录 | 三个都用 |
| repository.c / .h | 452 / 254 | `struct repository`、`the_repository` | 三个都用 |
| builtin/add.c | 609 | `cmd_add` | 例一 add |
| builtin/commit.c | 1989 | `cmd_commit`，准备 index、写提交 | 例一 commit |
| builtin/push.c | 672 | `cmd_push` | 例一 push |
| builtin/receive-pack.c | 2717 | 对端接收 | 例一 push |
| builtin/pack-objects.c | 5294 | 把对象打成 pack | 例一 push |
| builtin/checkout.c | 2111 | checkout、switch、restore 共用 | 例二 |
| builtin/merge.c | 1892 | `cmd_merge` | 例三 merge |
| builtin/rebase.c | 1904 | `cmd_rebase` | 例三 rebase |
| sequencer.c | 6814 | 逐个提交重放，`update_head_with_reflog` | 例三 rebase；例一 commit |
| merge-ort.c | 5594 | 内存里合并、一次性写树 | 例三 |
| object.c / .h | 596 / 356 | `struct object`、对象哈希表、`parse_object` | 读对象的命令都经过（本节用 `git log` 看到） |
| commit.c / .h | 2011 / 396 | `struct commit`、`parse_commit_buffer`、写提交 | 例一 commit；例三 merge |
| tree.c / .h | 220 / 61 | `struct tree`、`parse_tree_buffer` | 例二、例三 |
| odb.c / .h | 1162 / 513 | 对象库统一入口 `odb_write_object_ext` | 三个都用 |
| object-file.c | 2156 | 松散对象的头、压缩、写文件 | 三个都用 |
| read-cache.c / read-cache-ll.h | 3991 / 489 | index 的结构、读、写 | 三个都用 |
| cache-tree.c / .h | 1057 / 55 | index 里的 TREE 扩展，由 index 生成目录对象 | 例一 commit |
| unpack-trees.c | 3070 | 把目录对象展开到 index 和工作目录 | 例二；例三 |
| entry.c | 613 | 把 index 一条记录写成工作目录文件 | 例二；例三 |
| refs.c | 3404 | 引用的通用接口、事务 | 三个都用 |
| refs/files-backend.c | 4056 | 引用存成文件的后端 | 三个都用 |
| lockfile.c / tempfile.c | 218 / 375 | `.lock` 文件、退出时清理 | 三个都用 |
| transport.c | 1698 | 传输层 `transport_push` | 例一 push |
| send-pack.c | 791 | push 发送端，起 `pack-objects` | 例一 push |
| revision.c | 4558 | 遍历历史、选出要发的对象 | 例一 push |
| hash.h / alloc.c | 484 / 129 | `struct object_id`、对象节点分配器 | 三个都用 |

「三个都用」是我从 `DS-modules-ex1.log`、`DS-modules-ex2.log`、`DS-modules-ex3m.log`、`DS-modules-ex3r.log` 的调用栈里读出来的：例子里每条改动命令都写 index 或引用，都经过 `odb_write_object_ext`、`write_locked_index` 或 `ref_transaction_commit` 之一。`refs/refs-internal.h`（669 行）放引用的内部结构，下面 §3.5 会用到。

### §3.3 对象在内存里

结论：对象库里有四种对象：文件对象（blob）、目录对象（tree）、提交对象（commit）和标签对象（tag），三个例子只用到前三种，没有出现标签对象。内存里每个对象是一个以 `struct object` 开头的小结构，由对象名查哈希表找到；读进来的字节只拆开最少的部分，目录对象的条目、提交的树和父提交都不立刻解析。

四种结构的大小是 gdb 里 `sizeof` 算出来的（`DS-objects.log` 第 20–25 行）：

| 结构 | 定义 | 大小（字节） | 里面有什么 |
|---|---|---|---|
| `struct object_id` | hash.h:212 | 36 | 32 字节哈希位置（为 sha256 留的）加一个 `int algo` |
| `struct object` | object.h:158 | 40 | 三个位域加 `oid` |
| `struct blob` | blob.h:8 | 40 | 只有 `struct object` |
| `struct tree` | tree.h:10 | 56 | `struct object` 加 `buffer`、`size` |
| `struct commit` | commit.h:27 | 72 | `struct object` 加 `date`、`parents`、`maybe_tree`、`index` |
| `struct tag` | tag.h:8 | 64 | 只读了源码，例子里没有运行到 |

```c
/* object.h:158-163 */
struct object {
	unsigned parsed : 1;
	unsigned type : TYPE_BITS;
	unsigned flags : FLAG_BITS;
	struct object_id oid;
};
```

`parsed` 一位表示字节读过了；`type` 占 3 位，取值是 `OBJ_COMMIT=1`、`OBJ_TREE=2`、`OBJ_BLOB=3`、`OBJ_TAG=4`（object.h:97-109）；`flags` 28 位是遍历历史时各处打的标记。blob 的结构里没有内容：`blob.h:14-21` 的注释说，blob 的 `parsed` 位只表示确认过它存在。`git rev-list --objects HEAD` 里每个 blob 只走到 `lookup_blob`（blob.c:9），没有走到解析（`DS-objects.log` 第 148–227 行里没有 `parse_blob_buffer` 的停点）。

```c
/* commit.h:27-38 */
struct commit {
	struct object object;
	timestamp_t date;
	struct commit_list *parents;

	/*
	 * If the commit is loaded from the commit-graph file, then this
	 * member may be NULL. Only access it through repo_get_commit_tree()
	 * or get_commit_tree_oid().
	 */
	struct tree *maybe_tree;
	unsigned int index;
```

我原先的预测：`struct commit` 里直接放一个树指针。
实测：字段叫 `maybe_tree`，可能是 NULL（从 commit-graph 文件加载的提交不填），外面的代码要经 `repo_get_commit_tree()`（commit.c:416）或 `get_commit_tree_oid()`（commit.c:428）去取（commit.h:32-36 的注释）。
结论改成：树指针存在，但读它要走辅助函数；提交里不放作者和提交说明的字段（`DS-objects.log` 第 39–45 行的结构定义）。

创建和找回一个内存对象，三个 `lookup_xxx` 做的是同一件事：`lookup_commit`（commit.c:80）先 `lookup_object`（object.c:91）查哈希表；查不到就 `create_object`（object.c:147），节点来自 `alloc_commit_node`（alloc.c:124）；查到了就用 `object_as_type`（object.c:164）确认类型。`lookup_tree`（tree.c:167）、`lookup_blob`（blob.c:7）、`lookup_tag`（tag.c:97）同样。哈希表是开放寻址：`hash_obj`（object.c:65）取对象名前 4 字节与表长减一相与，冲突就往后找空位（`insert_obj_hash`，object.c:75）；查到的对象不在首选位置时换回首选位置（object.c:107-115）；`create_object` 在 `obj_hash_size - 1 <= nr_objs * 2` 时扩容，最小 32 项（object.c:155、`grow_object_hash` object.c:124）。分配器每种对象一块 1024 个节点（`BLOCKING`），用完再要一块，节点只增不减，进程结束才释放（`alloc_node` alloc.c:60）。gdb 里第一个对象创建前 `nr_objs=0 obj_hash_size=0`，第二个创建时 `nr_objs=1 obj_hash_size=32`（`DS-objects.log` 第 60、66 行）。

![commit B 的内存对象和它指向的两个未解析节点](pics/05-structs.svg)

从图上能读出：

1. 提交 B 的 `parents` 指向一个链表节点，节点的 `item` 指向父提交 A 的 `struct commit`，`next` 为空。
2. `maybe_tree` 指向根目录对象 `f6490b8d…` 的节点，但这个节点只有对象名，`buffer` 是空，`size` 是 0。
3. 父提交 A 的节点这时 `parsed=0`，要等遍历到它时才填。

从字节填出一个提交，是 `parse_commit_buffer`（commit.c:464）。它读 `tree <hex>` 那一行，调 `lookup_tree` 建一个未解析的树节点，再读每个 `parent <hex>` 行，调 `lookup_commit` 建未解析的提交节点，最后只从 committer 行取出时间：

```c
/* commit.c:493-498 */
	tree = lookup_tree(r, &parent);
	if (!tree)
		return error("bad tree pointer %s in commit %s",
			     oid_to_hex(&parent),
			     oid_to_hex(&item->object.oid));
	set_commit_tree(item, tree);
```

```c
/* commit.c:539-544 */
	item->date = parse_commit_date(bufptr, tail);

	if (check_graph)
		load_commit_graph_info(r, item);

	item->object.parsed = 1;
```

作者名和提交说明没有放进结构。目录对象更省：

```c
/* tree.c:175-184 */
int parse_tree_buffer(struct tree *item, void *buffer, unsigned long size)
{
	if (item->object.parsed)
		return 0;
	item->object.parsed = 1;
	item->buffer = buffer;
	item->size = size;

	return 0;
}
```

只记 `parsed`、`buffer` 指针和 `size`，条目不拆；要看条目时用 `tree-walk.c` 的迭代器按 `"<模式> <名字>\0" + 20 字节` 的格式逐条取。gdb 里根目录对象 `f6490b8d…` 的 `size=98`，`buffer` 的头几个字节是 `31 30 30 36 34 34 20 52 45 41 44 4d 45 2e 6d 64 00`，即 `"100644 README.md\0"`（`DS-objects.log` 第 141–143 行）。

提交 B 在 `parse_commit_buffer` 返回前的值（`DS-objects.log` 第 88–96 行）：`parsed=1 type=1 flags=0`，`date=1795312860`，`parents` 指向的节点是 `{item = 父提交 A, next = 0}`，`maybe_tree` 的 `oid=f6490b8d…`、`parsed=0 buffer=0x0 size=0`，`index=0`。随后遍历到父提交时，A 才被解析（第 112–119 行）：`date=1795312800`，`parents` 为空，`maybe_tree` 的 `oid=01155240…`，`index=1`。

![gdb 里提交 B 和父提交 A 的结构值](pics/05-shot-commit-values.svg)

从图上看：B 的 `maybe_tree` 一行显示树节点 `parsed = 0`，父提交那一行显示 `parsed=0`。两者都是「建了节点，没读内容」。

写对象时有一个头：`format_object_header`（object-file.c:108）：

```c
/* object-file.c:116-116 */
	return xsnprintf(str, size, "%s %"PRIuMAX, name, (uintmax_t)objsize) + 1;
```

格式是 `"<类型名> <长度>"` 加一个 NUL，末尾的 `+ 1` 把 NUL 算进头的长度。算对象名时调用它的是 `write_object_file_prepare`（object-file.c:547），写盘由 `write_loose_object`（object-file.c:961）接着做。写一个 12 字节的新文件对象时，gdb 停在 `write_loose_object` 看到 `hdrlen=8`，头的字节是 `62 6c 6f 62 20 31 32 00`，即 `"blob 12"` 加 NUL（`DS-objects.log` 第 240–243 行）。对象名是对「头加正文」整体做哈希得到的；读对象时 `parse_object_with_flags`（object.c:308）会校验哈希，这一边我只读了源码，日志里没有看到。这对应 C7·拿到的数据不可信。

### §3.4 index 在内存里和在磁盘上

结论：index 在内存里是一个按路径排好序的 `struct cache_entry` 指针数组，外面套一个 `struct index_state`；在磁盘上是「12 字节头 + 逐条记录 + 扩展 + 20 字节校验」。两种形式是两个结构，盘上的 `struct ondisk_cache_entry` 定义在 `read-cache.c` 里，不在 `cache_entry` 所在的头文件里。

```c
/* read-cache-ll.h:22-32 */
struct cache_entry {
	struct hashmap_entry ent;
	struct stat_data ce_stat_data;
	unsigned int ce_mode;
	unsigned int ce_flags;
	unsigned int mem_pool_allocated;
	unsigned int ce_namelen;
	unsigned int index;	/* for link extension */
	struct object_id oid;
	char name[FLEX_ARRAY]; /* more */
};
```

`ce_stat_data`（statinfo.h:16）放文件的大小和时间（第三篇 §3.1 逐项对过 `stat`；这对应 C8·文件上万操作频繁）；`oid` 是文件对象的名字；阶段号没有单独字段，取法是 `ce_flags` 的 `CE_STAGEMASK`（0x3000）再右移 12 位（read-cache-ll.h:120）。外层 `struct index_state`（read-cache-ll.h:166）的主要成员：`cache`（指针数组）、`version`、`cache_nr`、`cache_alloc`、`cache_changed`、`cache_tree`、`timestamp`、`name_hash` 和 `dir_hash`（惰性建，读完 index 时还是空）。TREE 扩展读进来是 `struct cache_tree`：

```c
/* cache-tree.h:16-22 */
struct cache_tree {
	int entry_count; /* negative means "invalid" */
	struct object_id oid;
	int subtree_nr;
	int subtree_alloc;
	struct cache_tree_sub **down;
};
```

`entry_count` 为负表示这一项失效，要重新算；这是我的解读：它对应 C1·相邻版本大多相同，没改的子目录不用重新生成目录对象。

读 index 的路径是 `repo_read_index`（repository.c:417）→ `read_index_from`（read-cache.c:2348）→ `do_read_index`（read-cache.c:2194）：打开文件、`mmap`、`verify_hdr`（read-cache.c:1696）检查头，按条目数 `CALLOC_ARRAY` 分配 `cache`，再逐条还原，最后读扩展，TREE 由 `cache_tree_read`（cache-tree.c:660）收下。gdb 在读完处停下（`DS-index.log` 第 113–139 行）：`version=2 cache_nr=5 cache_alloc=31`（`alloc_nr(5)` 即 `(5+16)*3/2`，git-compat-util.h:804），`name_hash_initialized=0`，`cache_tree` 非空，`resolve_undo`、`split_index`、`untracked` 都是空。`cache[0]` 是 `README.md`：`ce_mode=33188`（八进制 0100644）、`ce_namelen=9`、`sd_size=46`、阶段 0（第 127–128 行）。5 条按字节序排：`README.md` 在 `docs/guide.md` 之前，因为大写字母的字节值小（第 130–134 行）。`cache_tree` 根是 `entry_count=5 subtree_nr=2 oid=f6490b8d…`，正好是 HEAD 的根目录对象；子项 `src`（3 条）排在 `docs`（1 条）前面，因为这个数组先比名字长度再比内容（`subtree_name_cmp`，cache-tree.c:48）（第 135–139 行）。

盘上的 README.md 那一条，从偏移 0x0c 开始，共 72 字节（`DS-index.log` 第 6–11 行）：

| 偏移 | 字节数 | 字段 | 实际字节 |
|---|---|---|---|
| 0x00 | 12 | 头：签名、版本、条目数 | `44495243 00000002 00000005`（"DIRC"、2、5） |
| 0x0c | 8 + 8 | ctime、mtime（秒+纳秒） | `6b02f29c 016fb147` 两次 |
| 0x1c | 4 × 6 | dev、ino、mode、uid、gid、size | `0000fd01`（64769）、`001d08de`（1902814）、`000081a4`（33188）、`000001f6`（502）、`000003e8`（1000）、`0000002e`（46） |
| 0x34 | 20 | 文件对象名 | `b303e744…ce02` |
| 0x48 | 2 | flags，低 12 位是名字长度 | `0009` |
| 0x4a | 9 + 1 | 名字加补零 | `README.md` 加一个 NUL，下一条从 0x54 起 |

补零是为了凑 8 字节对齐，算法在宏里：`ondisk_cache_entry_size(len)` 即 `(offsetof(data) + len + 8) & ~7`（read-cache.c:1684），这里 `offsetof(data)=40`，`len=20+2+9=31`，得 72。

我原先的预测：盘上条目的结构和 `cache_entry` 一起定义在同一个头文件里。
实测：`struct ondisk_cache_entry` 在 read-cache.c:1663-1680，`cache_entry` 在 read-cache-ll.h:22（都是读源码得到的）。
结论改成：内存形式在头文件里给别的文件用，盘上形式只在 `read-cache.c` 内部用，只有读写 index 的那个文件需要知道字节怎么排。

文件尾部是 TREE 扩展：`54 52 45 45`（"TREE"）、`00 00 00 52`（长度 82）、`"5 2\n"` 加根目录对象名，接着 `"src\0" "3 0\n"` 加 20 字节，`"docs\0" "1 0\n"` 加 20 字节，最后 20 字节是整个文件的校验，值 `5745adbb…`，和 gdb 里 `istate->oid` 一致（`DS-index.log` 第 81–88、124 行）。写出的一边是 `write_locked_index`（read-cache.c:3321）→ `do_write_index`（read-cache.c:2810），第 2858–2862 行写头，扩展 `cache_tree_write`（cache-tree.c:544）。第三篇 §3.1 用 `git ls-files --debug` 对着 `stat` 打印过同样的字段；这里是同一批字段在源码和字节里的样子。

![index 文件 514 字节的分段和各自对应的结构](pics/05-index-bytes.svg)

从图上能读出：

1. 头 12 字节是 `struct cache_header`（read-cache-ll.h:13），后面 5 条记录各自 8 字节对齐。
2. 每条记录的前 40 字节就是 `ondisk_cache_entry` 的定长部分，和第三篇 §3.1 里 `stat` 的数值一一对应。
3. TREE 扩展从 0x194 开始，占 8 + 82 字节，之后就是 20 字节的校验，文件总长 514 字节（第 3 行）。

### §3.5 引用在代码里

结论：引用在代码里是一个 `struct ref_store`，后端不同函数表不同；2.53.0 默认的 files 后端里还包着一个 packed 后端，读时先查单独的文件、查不到再查 `packed-refs`。改一个引用是一次事务：prepare 阶段建 `.lock` 并写内容，finish 阶段先追加 reflog、最后改名。

`struct ref_store`（refs/refs-internal.h:590）只有三个成员：`be`（后端的函数表）、`repo`、`gitdir`。函数表 `struct ref_storage_be`（refs-internal.h:545）里有 `read_raw_ref`、`transaction_prepare`、`transaction_finish`、reflog 的一组函数等。files 后端的结构把 `ref_store` 放在第一位，后面带着 packed 后端：

```c
/* refs/files-backend.c:83-93 */
struct files_ref_store {
	struct ref_store base;
	unsigned int store_flags;
...
	struct ref_cache *loose;

	struct ref_store *packed_ref_store;
```

`get_main_ref_store`（refs.c:2237）第一次用到引用时才建这个结构，存进 `the_repository->refs_private`。在另一个新仓库里 `git branch y` 停在 `ref_transaction_commit` 时看到（`DS-refs.log` 第 171–178 行）：`base.be` 就是 `refs_be_files`，名字 `files`，`log_all_ref_updates=1`，`loose` 非空，`packed_ref_store` 非空且后端名 `packed`，`refs_private` 指向同一个对象。`packed-refs` 文件在实验仓库里不存在（第 17–19 行），packed 后端只有结构，读写没有运行到。

HEAD 要读两次。`refs_resolve_ref_unsafe`（refs.c:2077）循环里每次调 `refs_read_raw_ref`（refs.c:2115）读一层，读到带 `REF_ISSYMREF` 的就换名字再读，否则返回。files 后端的 `files_read_raw_ref`（files-backend.c:588）→ `read_ref_internal`（files-backend.c:454）读文件，`parse_loose_ref_contents`（files-backend.c:608）按内容分两种：以 `ref:` 开头的记下指向的名字并置符号引用位，否则按十六进制解析。`git rev-parse HEAD` 下，第一次文件内容是 `ref: refs/heads/main`，第二次是 `refs/heads/main` 文件，内容 `b94532096b79…`（`DS-refs.log` 第 153、162 行）。

![HEAD 解析时 files 后端读了两次文件](pics/05-shot-head-two-reads.svg)

从图上看：两个停点的函数都是 `parse_loose_ref_contents`，括号里分别是 read #1 和 read #2，内容是 `ref: refs/heads/main` 和一个 40 位十六进制。

写一个分支文件，例子是 `git branch x`。调用链：`cmd_branch`（builtin/branch.c:709）→ `create_branch`（branch.c:596）→ `ref_transaction_commit`（refs.c:2604）。后者先 `ref_transaction_prepare`（refs.c:2533）再 `be->transaction_finish`（refs.c:2628）：

| 步 | 函数（文件:行） | 做什么 | 证据 |
|---|---|---|---|
| 1 | `lock_raw_ref`（files-backend.c:699） | 建 `refs/heads/x.lock`，标志 `O_CREAT\|O_EXCL`；再读当前值确认 x 不存在 | `DS-refs.log` 第 72–78、28 行 |
| 2 | `write_ref_to_lockfile`（files-backend.c:1990） | 检查新值是提交，往 `x.lock` 写 41 字节 | 第 79–88 行 |
| 3 | `parse_and_write_reflog`（files-backend.c:3090）→ `log_ref_write_fd`（files-backend.c:1918） | 在 `logs/refs/heads/x` 末尾追加一行，`O_APPEND`，不走锁 | 第 95–112、29 行 |
| 4 | `commit_ref`（files-backend.c:1795）→ `commit_lock_file`（lockfile.c:206）→ `rename_tempfile`（tempfile.c:336） | `x.lock` 改名为 `x` | 第 113–127、30 行 |

事务结构在第 1 步之前看过：`nr=1 state=0（OPEN）`，`updates[0]` 的 `refname=refs/heads/x`、`flags=0xc`（`REF_HAVE_NEW|REF_HAVE_OLD`）、`old_oid` 全零，意思是「旧值必须不存在」（第 55–57 行）。reflog 那一行由 `strbuf_addf(&sb, "%s %s %s", …)` 拼出（files-backend.c:1928），文件里是 `0000…0000 b94532096b79… lab <lab@example.invalid> 1795355097 +0800<TAB>branch: Created from main`（第 133 行）。结果文件 `refs/heads/x` 内容是 `b945320…`（第 129–130 行）。

![git branch x 的 strace：锁文件、reflog、改名的顺序](pics/05-shot-branch-strace.svg)

从图上看：`x.lock` 的 `openat` 带 `O_EXCL`，然后是 reflog 的 `openat` 带 `O_APPEND`，最后是 `renameat`，没有任何一步碰 `packed-refs`（它只在检查旧值时出现一次 `ENOENT`，第 36 行）。

这条命令动了：引用（新增 `refs/heads/x` 和它的 reflog）。没动：对象库、index、工作目录、HEAD。

### §3.6 repository：把上面几样串起来的结构

结论：`struct repository` 把对象库、内存对象池、index、引用库、配置都挂在一起，整个进程只有一个全局实例 `the_repository`。它分两步填：进程一启动先建空的内部结构，命令找到仓库之后再填路径和对象库。

```c
/* repository.c:28-29 */
static struct repository the_repo;
struct repository *the_repository = &the_repo;
```

`struct repository`（repository.h:39）大小 504 字节（`DS-objects.log` 第 31 行）。成员分三类：路径（`gitdir`、`commondir`、`index_file`、`worktree`）；子系统（`objects` 对象库、`parsed_objects` 内存对象池、`refs_private` 主引用库、`config`、`index`）；格式（`hash_algo`、`ref_storage_format`）。第一步在 §3.1 的第 3 步，`initialize_repository`（repository.c:53）建 `parsed_objects` 和一个空 `index`：

```c
/* repository.c:55-58 */
	repo->remote_state = remote_state_new();
	repo->parsed_objects = parsed_object_pool_new(repo);
	ALLOC_ARRAY(repo->index, 1);
	index_state_init(repo->index, repo);
```

第二步在第 8 到第 10 步，`repo_set_gitdir`（repository.c:155）设 `gitdir`、`commondir`，调 `odb_new` 建对象库（repository.c:169），`index_file` 默认是 `<gitdir>/index`（repository.c:177）。`cmd_commit` 入口处的值（`DS-dispatch.log` 第 126–132 行）：`gitdir=.git`、`commondir=.git`、`index_file=.git/index`、`hash_algo=sha1`、`ref_storage_format=1`（files）、`objects->sources->path=.git/objects`；`refs_private=(nil)`（引用库第一次用才建，§3.5）；`index->cache_nr=0 index->initialized=0`（index 已分配，还没读，要等 `repo_read_index`，repository.c:417）。三样结构因此是三种不同的启动方式：对象库在第二步就建好，index 先空着，引用库用到才建。

### §3.7 锁文件：先写 .lock 再改名

结论：改 index 和改引用用的是同一个办法：用 `O_CREAT|O_EXCL` 创建 `<文件>.lock`，把新内容全写进去，最后 `rename` 成正式文件名。进程被 SIGTERM 杀掉或正常退出时，`.lock` 会被清掉；被 SIGKILL 杀掉时清不掉，要手工删。这对应 C9·随时会被打断：读的人看到的永远是完整的旧文件或完整的新文件。

`struct lock_file`（lockfile.h:120）只有一个成员，指向 `struct tempfile`（tempfile.h:78，含 `fd`、`owner` 即创建它的 pid、`filename`）。拿锁的路径：`hold_lock_file_for_update`（lockfile.h:188）→ `lock_file`（lockfile.c:75，在路径后加 `LOCK_SUFFIX`）→ `create_tempfile_mode`（tempfile.c:137）：

```c
/* tempfile.c:142-143 */
	tempfile->fd = open(tempfile->filename.buf,
			    O_RDWR | O_CREAT | O_EXCL | O_CLOEXEC, mode);
```

`O_EXCL` 让「文件已存在」成为失败：两个进程同时拿锁，只有一个成功，不需要额外的锁服务。`git add` 拿 index 锁的调用栈是 `cmd_add`（builtin/add.c:449）→ `repo_hold_locked_index`（repository.c:451）→ … → `create_tempfile_mode`，路径 `.git/index.lock`（`DS-lockfile.log` 第 15–22 行）。创建成功后 `activate_tempfile` 做清理登记：

```c
/* tempfile.c:118-125 */
	if (!initialized) {
		sigchain_push_common(remove_tempfiles_on_signal);
		atexit(remove_tempfiles_on_exit);
		initialized = 1;
	}

	volatile_list_add(&tempfile->list, &tempfile_list);
	tempfile->owner = getpid();
```

登记只做一次：给 SIGINT、SIGHUP、SIGTERM、SIGQUIT、SIGPIPE 五个信号挂处理函数（sigchain.c:45-52），再挂一个 `atexit` 函数。我原先的预测只有后者。

我原先的预测：锁文件由 atexit 处理函数删除。
实测：除了 `atexit`（tempfile.c:120），还有五个信号的处理函数（sigchain.c:45-52）；SIGTERM 实测会删锁（`DS-lockfile.log` 第 36–47 行）。
结论改成：正常退出走 `atexit`，被这五个信号杀死走信号处理函数，两条路都能清；`atexit` 那一条我没有看到处理函数被调用，只看到退出之后锁没了（第 83–94 行）。

提交的一步是 `commit_lock_file`（lockfile.c:206）→ `rename_tempfile`（tempfile.c:336）：先关文件，再 `rename(".lock" 路径, 正式路径)`（tempfile.c:348），失败就删掉 `.lock`。`rename` 在同一个目录内是原子的。index 写完的现场（`git add`，strace）：先 `openat(".git/index.lock", O_EXCL)`，读 `.git/index`，最后 `renameat(index.lock, index)`，结束后没有 `.lock`（`DS-lockfile.log` 第 3、4、7、9–10 行）。

三个中断实验，都是在 `do_write_index` 停住（锁已持有、`.git/index.lock` 是 0 字节）之后做的，每次做完看磁盘：

| 做法 | 处理函数跑了吗 | 磁盘上剩下什么 | 证据 |
|---|---|---|---|
| `signal SIGTERM` | 跑了：停在 `remove_tempfiles_on_signal (signo=15)` | 没有 `index.lock`；`index` 没变，新文件没进 index | `DS-lockfile.log` 第 36–53 行 |
| `SIGKILL` | 不会跑 | `index.lock` 留下 0 字节；再 `git add` 报 `File exists`，退出码 128；手工 `rm` 后恢复 | 第 56–81 行 |
| 持锁时 `exit(3)` | 没直接看到 | 没有 `index.lock` | 第 83–94 行 |

![SIGKILL 之后锁文件留下、下一次 git add 被拒](pics/05-shot-lock-kill.svg)

从图上看：`index.lock` 在 SIGKILL 之后还在，再运行 `git add` 得到 `fatal: Unable to create '…/.git/index.lock': File exists.` 并提示手工删除。

第三篇的「待核」第 9 条写的是：切换、提交、合并在每一步分别被打断之后仓库是什么状态，没有逐步实测。这一节补上了其中一个位置：`git add` 在写 index 的这一步被打断，得到的是上面三种结果。切换、提交、合并其他步骤被打断的情形，这一节没有测。

### §3.8 用 53 行程序读一个对象

结论：一个松散对象就是一个 zlib 压缩的文件，解压后是「类型 空格 长度 NUL 正文」。用 53 行 Python 只靠标准库就能读出提交、目录对象和文件对象，输出和 `git cat-file -p` 一致，差别只有目录模式的显示：程序打印原始的 `40000`，Git 打印补零的 `040000`。

程序是 `05-mini-objects.py`，用法是给它仓库路径和对象名（完整十六进制、不少于 4 位的缩写、`HEAD` 或分支名）。它只读 `.git/HEAD`、`refs/` 下的文件和松散对象，不调 git；对象在 pack 里的会报错说明。核心是两处。先解压并拆头：

```python
# 05-mini-objects.py:27-29
    raw = zlib.decompress(open(path, "rb").read())
    header, _, body = raw.partition(b"\0")            # header is "<type> <size>"
    typ, size = header.decode().split(" ")
```

这就是 §3.3 里 `format_object_header` 写下去的头。目录对象的正文是一串 `"<模式> <名字>\0" + 20 字节原始哈希`，程序逐条切开：

```python
# 05-mini-objects.py:40-48
    elif typ == "tree":
        i = 0
        while i < len(body):                            # entry = "<mode> <name>\0" + 20 raw bytes
            sp = body.index(b" ", i)
            nul = body.index(b"\0", sp)
            mode, ename = body[i:sp].decode(), body[sp + 1:nul].decode()
            oid = body[nul + 1:nul + 21].hex()
            print("  %6s %s  %s" % (mode, oid, ename))
            i = nul + 21
```

在有两个提交的仓库里运行（`DS-mini-objects.log`）：`HEAD` 提交的头是 `'commit 211'`，`size` 与正文长度一致，`tree`、`parent`、`author`、`committer` 四行和 `git cat-file -p HEAD` 逐行相同（第 3–21 行）；根目录对象头 `'tree 98'`，三个条目的模式、名字、哈希与 `git cat-file -p` 相同，只有 `40000` 对 `040000`（第 25–38 行）；`src` 子目录对象用 7 位缩写 `9e24f9d` 找到（第 41–53 行）；文件对象 `'blob 44'` 的正文与 `cat-file` 相同（第 56–73 行）。脚本自动把条目和提交头逐行比对，输出 `SAME-TREE-ENTRIES` 和 `SAME-COMMIT-HEADER-LINES`（第 86–91 行）。在新目录重跑一次，两份日志没有差别（`DS-mini-objects-run2.log`）。

![小程序和 git cat-file 对同一个根目录对象的输出](pics/05-shot-mini-vs-cat.svg)

从图上看：上半部分是程序的输出，下半部分是 `git cat-file -p`，三行条目的名字和哈希相同，模式一边是 `40000`，一边是 `040000`。

## §4 例一：一个新文件从工作目录到远端（add → commit → push）

结论：一个新文件走到远端，要经过三条命令，写三批东西。git add 写 1 个文件对象并改 index；git commit 写 2 个目录对象和 1 个提交对象，再改分支文件；git push 把这 4 个对象发给对方，对方放进自己的对象库后改它的分支文件。三条命令之间没有共享的内存，每一步都靠磁盘上的文件接力。本节用调试器、系统调用跟踪和一个手写的 104 行程序，把这三步逐个看一遍。

### §4.1 例子：做了什么，磁盘上前后各是什么样

结论：起点是提交 A（1fc4a4e），远端的 bare 仓库已经有 A，工作目录里多了一个没有被跟踪的文件 docs/guide.md。三条命令做完，本地和远端的 main 都指向提交 B（b945320），中间一共新建 4 个对象，没有一个是改写旧对象。

起点的状态是这样的。提交 A 里有 README.md、src/main.c、src/util.c、src/util.h 四个文件；本地对象库里有 7 个松散对象（1 个提交、2 个目录对象、4 个文件对象，`git count-objects -v` 报 count 7，`D1-a-plain-add.log` 第 11–20 行）；index 有 4 条记录，文件 405 字节（`D1-a-plain-add.log` 第 21–23 行）；远端 remote.git 是 bare 仓库，同样有这 7 个对象，refs/heads/main 指向 A。新文件 docs/guide.md 只有 44 字节：

```
# Guide

1. Build with make.
2. Run ./demo.
```

提交和推送都用固定的时间 2026-11-22T10:01:00+08:00（epoch 1795312860），这样每次重做得到同样的对象名（`FACTS-deep-ex1.md` 的约定一节）。每次跟踪都从模板目录复制出一份新副本，所以日志里的 pid、地址和随机的临时文件名每次不同，对象名和字节数每次相同。三组纯结果日志各跑两次，用 `cmp` 比较，逐字节相同（`FACTS-deep-ex1.md` 第 18 行记录）。

下面的表是三条命令各自改了什么。

| 命令 | 新增的对象 | index | 引用和日志 | 远端 |
|---|---|---|---|---|
| git add docs/guide.md | 1 个：文件对象 b87e30d | 405 → 466 字节，4 条变 5 条，TREE 扩展里根被作废 | 都不变 | 不变 |
| git commit -m 'B: add guide' | 3 个：docs 目录对象 dcd15e9、根目录对象 f6490b8、提交对象 b945320 | 466 → 514 字节，TREE 扩展重写，根和 docs 都有效 | refs/heads/main 改成 b945320；logs/HEAD、logs/refs/heads/main 各追加 1 行 | 不变 |
| git push origin main | 本地不新增；远端收到上面 4 个 | 不变 | 本地 refs/remotes/origin/main 改成 b945320，追加 1 行日志；远端 refs/heads/main 改成 b945320 | 对象 7 → 11 个，main 前进一步 |

证据：add 的前后对比在 `D1-a-plain-add.log` 第 157–165 行；commit 的前后对比在 `D1-a-plain-commit.log` 第 172–192 行；push 的前后对比在 `D1-a-plain-push.log` 第 134–300 行。

这 4 个新对象各是什么，先按名字说清，后面各节会逐个看到它们怎么被写出来。

| 对象名 | 类型 | 内容 | 内容字节数 | 磁盘字节数（zlib 之后） |
|---|---|---|---|---|
| b87e30d | 文件对象 | docs/guide.md 的 44 字节原文 | 44 | 60 |
| dcd15e9 | 目录对象（docs） | 一条记录：100644 guide.md，指向 b87e30d | 36 | 53 |
| f6490b8 | 目录对象（根） | 三条记录：README.md（旧文件对象）、docs（dcd15e9）、src（旧目录对象 9e24f9d） | 98 | 112 |
| b945320 | 提交对象 | 指向 f6490b8，父提交 1fc4a4e，作者和提交者都是 lab，信息 B: add guide | 211 | 153 |

字节数来自 `FACTS-deep-ex1.md` 第 127 行和 `D1-a-plain-commit.log` 第 137–148 行。根目录对象里 README.md 和 src 两条仍然指向 A 里已有的对象，这就是 C1·相邻版本大多相同 在这个例子里的样子：新版本比旧版本只多 4 个对象，其余 7 个对象整个共用。这 4 个对象当中，只有 docs 和根两个目录对象是因为路径上的目录变了才重写；src 目录对象没有变，所以没有重写（§4.3.2 看到它是在哪一行被跳过的）。

我事先的预测里，add 加 commit 会创建 1 个文件对象、2 个目录对象和 1 个提交对象。实测一致：`count-objects -v` 的 count 在 add 后是 8，commit 后是 11（`D1-a-plain-add.log` 第 90 行，`D1-a-plain-commit.log` 第 95–104 行），一共多 4 个。

### §4.2 git add：文件内容变成文件对象，index 多一条记录

结论：git add 是单个进程，没有子进程。它先拿 index.lock，再把文件内容压缩写成对象库里的一个松散文件，最后把带新记录的 index 写进 index.lock 并改名成 index。对象库里多 1 个文件，index 多 1 条记录，引用和日志都不动。这对应 C3·一次改动跨多个文件 的第一步：index 把「这次要提交什么」先攒起来，提交时才一次生成目录对象。

#### §4.2.1 调用链

结论：从 cmd_add 到最后改名，共 21 步，可以分成三段：加锁并读旧 index（第 1–4 步），为这个文件造一条记录并写对象（第 5–15 步），把记录放进内存里的 index 再写回磁盘（第 16–21 步）。下表把相邻的小步骤合并成 14 行。

![git add 的调用链：从 cmd_add 到 index 改名](pics/05-ex1-add.svg)

从图上能读出：
1. 整条链只在一个进程里，函数调用从 cmd_add 一路向下到 write_loose_object，再回到 add_to_index 往 index 里放记录。
2. 对象库的写入发生在 index 改变之前：先有对象，后有指向它的记录。
3. index.lock 在读旧 index 之前就已经创建，锁一直持有到最后的改名。
4. 写对象的这一段用到 link 和 unlink，写 index 的这一段用到 rename，两者的收尾方式不同。

| 第几步 | 函数（文件:行） | 做什么 | 证据 |
|---|---|---|---|
| 1 | cmd_add（builtin/add.c:383） | 入口，参数只有 docs/guide.md | `D1-c-add.log` 第 31–37 行 |
| 2 | repo_hold_locked_index（repository.c:445） | 创建 .git/index.lock，O_CREAT 加 O_EXCL | `D1-c-add.log` 第 38–43 行；`D1-b-add.log` 第 10 行 |
| 3 | repo_read_index_preload（builtin/add.c:490） | 读旧 index，cache_nr=4 | `D1-b-add.log` 第 11 行；`D1-c-add.log` 第 50 行 |
| 4 | add_files（builtin/add.c:339） | 只有 1 个路径；之前为判断忽略规则读了 info/exclude 和 .gitignore | `D1-c-add.log` 第 44–49 行；`D1-b-add.log` 第 12–15 行 |
| 5 | add_file_to_index（read-cache.c:806） | 对路径做 lstat，交给 add_to_index | `D1-c-add.log` 第 50–56 行 |
| 6 | add_to_index（read-cache.c:708） | 新建 cache_entry，复制路径，取 mode | `D1-c-add.log` 第 57–61 行 |
| 7 | fill_stat_cache_info（read-cache.c:189） | 把 stat 数据抄进记录，置 CE_UPTODATE | `D1-c-add.log` 第 62–67 行 |
| 8 | index_path → index_fd → index_core → index_mem（object-file.c:1646、1611、1314、1229） | 44 字节小于 big_file_threshold，整个读进内存再写 | `D1-c-add.log` 第 68–105 行 |
| 9 | odb_write_object → odb_write_object_ext → odb_source_loose_write_object（odb.h:495、odb.c:1009、object-file.c:1137） | 三层转接，到松散对象的写入函数 | `D1-c-add.log` 第 106–117 行 |
| 10 | write_object_file_prepare（object-file.c:547）、odb_freshen_object（odb.c:986） | 拼头 blob 44，算对象名，看是否已存在 | `D1-c-add.log` 第 118–119 行 |
| 11 | write_loose_object（object-file.c:961）、create_tmpfile（object-file.c:825） | 建临时文件；目录 b8 不存在，先失败再 mkdir | `D1-c-add.log` 第 120–131 行；`D1-b-add.log` 第 24–26 行 |
| 12 | close_loose_object（object-file.c:790）、finalize_object_file_flags（object-file.c:626） | 写 60 字节，link 到最终名，再 unlink 临时名 | `D1-c-add.log` 第 132–144 行；`D1-b-add.log` 第 27–29 行 |
| 13 | add_index_entry（read-cache.c:1297）、cache_tree_invalidate_path（cache-tree.c:158） | 插入记录，cache_nr 变 5；作废 TREE 的根 | `D1-c-add.log` 第 145–160 行 |
| 14 | write_locked_index（read-cache.c:3321）→ do_write_index（read-cache.c:2810）→ commit_lock_file（lockfile.c:208） | 写 5 条记录和 TREE 扩展，index.lock 改名成 index | `D1-c-add.log` 第 161–193 行；`D1-b-add.log` 第 30–32 行 |

下面的终端图是同一次 git add 的系统调用，按时间顺序，可以和上表对着看。

![git add 的系统调用：锁、对象文件、index 改名](pics/05-shot-ex1-add-strace.svg)

从图上看：index.lock 的 openat（第 10 行）排在读旧 index（第 11 行）之前；对象文件的 linkat 和 unlinkat 之后才有 index.lock 的两次 write（446 字节和 20 字节），最后是 renameat。整段没有 fsync。

#### §4.2.2 建一条 index 记录：add_to_index

结论：add_to_index（read-cache.c:708）为路径新建一个 cache_entry，把 lstat 得到的数据抄进去，再决定 mode。此时记录的对象名还是全 0，要等第 8 步写完对象才填上。这样做是因为 C8·文件上万操作频繁：index 里存的 stat 数据让以后的 git status 只比较 stat，不必重新读文件。

```c
/* read-cache.c:727-742 */
	namelen = strlen(path);
	if (S_ISDIR(st_mode)) {
		while (namelen && path[namelen-1] == '/')
			namelen--;
	}
	ce = make_empty_cache_entry(istate, namelen);
	memcpy(ce->name, path, namelen);
	ce->ce_namelen = namelen;
	if (!intent_only)
		fill_stat_cache_info(istate, ce, st);
	else
		ce->ce_flags |= CE_INTENT_TO_ADD;

	if (trust_executable_bit && has_symlinks) {
		ce->ce_mode = create_ce_mode(st_mode);
```

这一段在 add_to_index 里、对象还没写的时候执行：

- 第 732–734 行：make_empty_cache_entry（read-cache.c 内的辅助函数）按路径长度分配一条记录，路径存在结构末尾的柔性数组 name 里，长度记在 ce_namelen。调试器看到 name 是 docs/guide.md，namelen 是 13（`D1-c-add.log` 第 145–153 行）。
- 第 735–736 行：不是 intent-to-add，所以调用 fill_stat_cache_info（read-cache.c:189）。
- 第 741–752 行：mode 要么由 create_ce_mode 从 st_mode 规整出来，要么由 ce_mode_from_stat 参考旧记录得出，日志没有记录走了哪个分支。能确认的是结果：st_mode 是磁盘上的 0100664，进入 index 的 ce_mode 是 0100644（`D1-c-add.log` 第 57–61 行和第 145–153 行）。

stat 数据的复制在下面这个函数里：

```c
/* read-cache.c:189-199 */
void fill_stat_cache_info(struct index_state *istate, struct cache_entry *ce, struct stat *st)
{
	fill_stat_data(&ce->ce_stat_data, st);

	if (assume_unchanged)
		ce->ce_flags |= CE_VALID;

	if (S_ISREG(st->st_mode)) {
		ce_mark_uptodate(ce);
		mark_fsmonitor_valid(istate, ce);
	}
```

- 第 191 行：fill_stat_data（read-cache.c:191 处的调用）把 struct stat 的 ctime、mtime、dev、ino、uid、gid、size 抄进 ce->ce_stat_data。struct stat_data 定义在 statinfo.h:16，每个字段都是 32 位。
- 第 196–197 行：普通文件置 CE_UPTODATE（read-cache-ll.h:50），表示这条记录和磁盘文件刚核对过。调试器里 fill_stat 之后 ce_flags 是 0x40000，之后 add_index_entry 时变成 0xc0000，多出的是 CE_ADDED（`D1-c-add.log` 第 62–67 行和第 145–153 行）。
- 调试器看到的 stat 值：size 44、dev 64769、uid 502、gid 1000；ctime、mtime、ino 每个副本不同（`D1-c-add.log` 第 145–153 行）。

在抄完 stat、选好 mode 之后，add_to_index 先查有没有同名旧记录，再写对象：

```c
/* read-cache.c:762-783 */
	if (!(flags & ADD_CACHE_RENORMALIZE)) {
		alias = index_file_exists(istate, ce->name,
					  ce_namelen(ce), ignore_case);
		if (alias &&
		    !ce_stage(alias) &&
		    !ie_match_stat(istate, alias, st, ce_option)) {
			/* Nothing changed, really */
			if (!S_ISGITLINK(alias->ce_mode))
				ce_mark_uptodate(alias);
			alias->ce_flags |= CE_ADDED;

			discard_cache_entry(ce);
			return 0;
		}
	}
	if (!intent_only) {
		if (index_path(istate, &ce->oid, path, st, hash_flags)) {
			discard_cache_entry(ce);
			return error(_("unable to index file '%s'"), path);
		}
	} else
		set_object_name_for_intent_to_add_entry(ce);
```

- 第 763–775 行：如果 index 里已经有同名记录并且 stat 没变，就什么也不写，直接返回。这次 docs/guide.md 是新文件，index_file_exists 找不到旧记录，往下走。
- 第 778 行：index_path（object-file.c:1646）负责读文件内容、写对象，并把对象名写进 ce->oid。调试器看到 oid 在这一行之前全 0，之后是 b87e30d（`D1-c-add.log` 第 68–97 行和第 145–153 行）。
- 第 797 行（上面没有抄到）：add_index_entry 把这条记录放进内存里的 index，见 §4.2.4。

#### §4.2.3 算名字、写文件对象：index_mem 到 write_loose_object

结论：从 index_mem 到 write_loose_object，一共经过 odb_write_object、odb_write_object_ext、odb_source_loose_write_object 三层转接，才到写松散对象的函数。名字是对「blob 44」加上一个 NUL 字节再加上 44 字节内容整体做 SHA-1 得到的。文件先写成同一个目录下的临时文件，再用 link 加 unlink 变成最终名。

我原先的预测：写对象的函数叫 write_object_file。
实测：2.53.0 里没有这个名字，等价的路径是 odb_write_object（odb.h:495 的内联函数，调试器报 odb.h:500）→ odb_write_object_ext（odb.c:1009）→ odb_source_loose_write_object（object-file.c:1137）→ write_loose_object（object-file.c:961）（`D1-c-add.log` 第 106–129 行）。
结论改成：写松散对象的最后一个函数是 write_loose_object，前面有三层转接；以后看 Git 2.53 的源码不要再找 write_object_file。

先看 index_mem：

```c
/* object-file.c:1229-1251 */
static int index_mem(struct index_state *istate,
		     struct object_id *oid,
		     const void *buf, size_t size,
		     enum object_type type,
		     const char *path, unsigned flags)
{
	struct strbuf nbuf = STRBUF_INIT;
	int ret = 0;
	int write_object = flags & INDEX_WRITE_OBJECT;

	if (!type)
		type = OBJ_BLOB;

	/*
	 * Convert blobs to git internal format
	 */
	if ((type == OBJ_BLOB) && path) {
		if (convert_to_git(istate, path, buf, size, &nbuf,
				   get_conv_flags(flags))) {
			buf = nbuf.buf;
			size = nbuf.len;
		}
	}
```

- 这一段在 index_core（object-file.c:1314）读完整个文件之后执行。44 字节小于 big_file_threshold，所以走把整个文件读进内存的 index_core，而不是流式的路径（`D1-c-add.log` 第 98–105 行）。
- 第 1245–1251 行：convert_to_git 做换行符和过滤器的转换。docs/guide.md 没有 .gitattributes（`D1-b-add.log` 第 17–19 行里三个 attributes 文件的 openat 都是 ENOENT），所以不变，buf 仍是原文 44 字节。调试器在 index_mem 看到的内容正是 `# Guide\n\n1. Build with make.\n2. Run ./demo.\n`（`D1-c-add.log` 第 98–105 行）。
- 第 1262–1263 行（下面接着的部分）：flags 里有 INDEX_WRITE_OBJECT，所以调用 odb_write_object，真正写入。

然后是 odb_source_loose_write_object 的末尾：

```c
/* object-file.c:1164-1174 */
	/* Normally if we have it in the pack then we do not bother writing
	 * it out into .git/objects/??/?{38} file.
	 */
	write_object_file_prepare(algo, buf, len, type, oid, hdr, &hdrlen);
	if (odb_freshen_object(source->odb, oid))
		return 0;
	if (write_loose_object(source, oid, hdr, hdrlen, buf, len, 0, flags))
		return -1;
	if (compat)
		return repo_add_loose_object_map(source, oid, &compat_oid);
	return 0;
```

- 第 1167 行：write_object_file_prepare（object-file.c:547）先用 format_object_header 拼出头，再对「头加内容」算 SHA-1。调试器里 hdr 是 `blob 44`，hdrlen 是 8（7 个字符加结尾的 NUL），len 是 44，对象名是 b87e30dfd04be7970a7434deab6536d91f0eb16a（`D1-c-add.log` 第 120–129 行）。
- 第 1168 行：odb_freshen_object（odb.c:986）检查同名对象是否已经存在；存在就只更新它的时间，不再写。调试器在这里停过，对象名正是 b87e30d（`D1-c-add.log` 第 118–119 行）；这个文件是新的，所以继续往下走。
- 第 1170 行：write_loose_object 写文件。

写文件的开头几行是：

```c
/* object-file.c:961-985 */
static int write_loose_object(struct odb_source *source,
			      const struct object_id *oid, char *hdr,
			      int hdrlen, const void *buf, unsigned long len,
			      time_t mtime, unsigned flags)
{
	int fd, ret;
	unsigned char compressed[4096];
	git_zstream stream;
	struct git_hash_ctx c;
	struct object_id parano_oid;
	static struct strbuf tmp_file = STRBUF_INIT;
	static struct strbuf filename = STRBUF_INIT;

	if (batch_fsync_enabled(FSYNC_COMPONENT_LOOSE_OBJECT))
		prepare_loose_object_transaction(source->odb->transaction);

	odb_loose_path(source, &filename, oid);

	fd = start_loose_object_common(source, &tmp_file, filename.buf, flags,
				       &stream, compressed, sizeof(compressed),
				       &c, NULL, hdr, hdrlen);
	if (fd < 0)
		return -1;

	/* Then the data itself.. */
```

- 第 977 行：odb_loose_path 由对象名算出最终路径：前两位十六进制做目录，后 38 位做文件名，即 .git/objects/b8/7e30dfd04be7970a7434deab6536d91f0eb16a。
- 第 979 行：start_loose_object_common 建临时文件并初始化 zlib 流；它里面调用的 create_tmpfile 就是下一段。
- 本次 source->path 是 .git/objects（`D1-c-add.log` 第 120–129 行）。

临时文件名里的目录是最终文件的目录，所以必须先有 b8 这个目录：

```c
/* object-file.c:825-853 */
static int create_tmpfile(struct repository *repo,
			  struct strbuf *tmp, const char *filename)
{
	int fd, dirlen = directory_size(filename);

	strbuf_reset(tmp);
	strbuf_add(tmp, filename, dirlen);
	strbuf_addstr(tmp, "tmp_obj_XXXXXX");
	fd = git_mkstemp_mode(tmp->buf, 0444);
	if (fd < 0 && dirlen && errno == ENOENT) {
		/*
		 * Make sure the directory exists; note that the contents
		 * of the buffer are undefined after mkstemp returns an
		 * error, so we have to rewrite the whole buffer from
		 * scratch.
		 */
		strbuf_reset(tmp);
		strbuf_add(tmp, filename, dirlen - 1);
		if (mkdir(tmp->buf, 0777) && errno != EEXIST)
			return -1;
		if (adjust_shared_perm(repo, tmp->buf))
			return -1;

		/* Try again */
		strbuf_addstr(tmp, "/tmp_obj_XXXXXX");
		fd = git_mkstemp_mode(tmp->buf, 0444);
	}
	return fd;
}
```

- 第 831–833 行：直接在最终目录下试建 tmp_obj_XXXXXX，权限 0444（对象文件只读）。目录已经存在时，这一次系统调用就够了。
- 第 834 行：本次 b8 目录不存在，git_mkstemp_mode 返回 ENOENT，进入补救分支。strace 里这一对动作很清楚：先是 openat 报 ENOENT，紧接着 mkdirat b8，再 openat 一个新的临时名成功（`D1-b-add.log` 第 24–26 行）。第一次和第二次的临时文件名不同（WhteL9 和 4yy7jC），因为 mkstemp 失败后缓冲区内容未定义，代码把整个名字重新拼了一遍（第 841–849 行的注释就是这个意思）。
- 压缩数据写完以后，close_loose_object（object-file.c:790）关闭文件；strace 看到的是一次 write，60 字节，没有 fsync（`D1-c-add.log` 第 132–133 行；`D1-b-add.log` 第 27 行）。

最后一步是让临时文件变成最终名：

```c
/* object-file.c:626-650 */
int finalize_object_file_flags(struct repository *repo,
			       const char *tmpfile, const char *filename,
			       enum finalize_object_file_flags flags)
{
	unsigned retries = 0;
	int ret;

retry:
	ret = 0;

	if (object_creation_mode == OBJECT_CREATION_USES_RENAMES)
		goto try_rename;
	else if (link(tmpfile, filename))
		ret = errno;
	else
		unlink_or_warn(tmpfile);

	/*
	 * Coda hack - coda doesn't like cross-directory links,
	 * so we fall back to a rename, which will mean that it
	 * won't be able to check collisions, but that's not a
	 * big deal.
	 *
	 * The same holds for FAT formatted media.
	 *
```

我原先的预测：临时对象文件靠 rename 变成最终名，或者靠 link。
实测：走的是 link 加 unlink。调试器里 object_creation_mode 是 0，对应 link 的分支；strace 里是 linkat 成功后 unlinkat 临时名，没有 renameat（`D1-c-add.log` 第 134–144 行；`D1-b-add.log` 第 28–29 行）。
结论改成：松散对象默认用 link 加 unlink；rename 是 object_creation_mode 选了 OBJECT_CREATION_USES_RENAMES，或 link 失败后的退路。

- 第 638 行：link 在同一个目录下给临时文件再建一个名字，名字就是最终名。最终名只在内容写完之后才出现，写到一半被打断，留下的只有 tmp_obj 开头的临时名，这对应 C9·随时会被打断。
- 第 641 行：link 成功后，unlink_or_warn 删掉临时名。
- 本次调用的 flags 是 FOF_SKIP_COLLISION_CHECK（`D1-c-add.log` 第 134–144 行的栈），所以不去逐字节比较同名文件。

#### §4.2.4 放进内存里的 index 并让 TREE 失效：add_index_entry、cache_tree_invalidate_path

结论：index 在内存里是一个按路径排序的数组 istate->cache[]。新记录按路径排序插进去，位置在 README.md 之后、src/main.c 之前，条数从 4 变 5。同时 index 里记着的上一次目录对象信息（TREE 扩展）要把这条路径所在的链作废，否则下次提交会拿一个过期的根目录对象。

```c
/* read-cache.c:1233-1262 */
static int add_index_entry_with_check(struct index_state *istate, struct cache_entry *ce, int option)
{
	int pos;
	int ok_to_add = option & ADD_CACHE_OK_TO_ADD;
	int ok_to_replace = option & ADD_CACHE_OK_TO_REPLACE;
	int skip_df_check = option & ADD_CACHE_SKIP_DFCHECK;
	int new_only = option & ADD_CACHE_NEW_ONLY;

	/*
	 * If this entry's path sorts after the last entry in the index,
	 * we can avoid searching for it.
	 */
	if (istate->cache_nr > 0 &&
		strcmp(ce->name, istate->cache[istate->cache_nr - 1]->name) > 0)
		pos = index_pos_to_insert_pos(istate->cache_nr);
	else
		pos = index_name_stage_pos(istate, ce->name, ce_namelen(ce), ce_stage(ce), EXPAND_SPARSE);

	/*
	 * Cache tree path should be invalidated only after index_name_stage_pos,
	 * in case it expands a sparse index.
	 */
	if (!(option & ADD_CACHE_KEEP_CACHE_TREE))
		cache_tree_invalidate_path(istate, ce->name);

	/* existing match? Just replace it. */
	if (pos >= 0) {
		if (!new_only)
			replace_index_entry(istate, pos, ce);
		return 0;
```

- 这一段在 add_index_entry（read-cache.c:1297）里，由 add_to_index 的第 797 行调用。
- 第 1245–1249 行：如果新路径排在最后一条之后，直接取末尾位置；否则用 index_name_stage_pos 做二分查找。docs/guide.md 排在 README.md 之后、src/main.c 之前，所以走二分。
- 第 1255–1256 行：没有带 ADD_CACHE_KEEP_CACHE_TREE，所以调用 cache_tree_invalidate_path。
- 调试器在 add_index_entry 停下时 cache_nr 是 4，option 是 0x3，插完以后 cache_nr 是 5；cache_changed 有 CE_ENTRY_ADDED（`D1-c-add.log` 第 145–153 行；后面 `write_locked_index` 处报 0x28，在第 161 行）。

cache_tree_invalidate_path（cache-tree.c:158）把工作交给 do_invalidate_path（cache-tree.c:112）：

```c
/* cache-tree.c:112-133 */
static int do_invalidate_path(struct cache_tree *it, const char *path)
{
	/* a/b/c
	 * ==> invalidate self
	 * ==> find "a", have it invalidate "b/c"
	 * a
	 * ==> invalidate self
	 * ==> if "a" exists as a subtree, remove it.
	 */
	const char *slash;
	int namelen;
	struct cache_tree_sub *down;

#if DEBUG_CACHE_TREE
	fprintf(stderr, "cache-tree invalidate <%s>\n", path);
#endif

	if (!it)
		return 0;
	slash = strchrnul(path, '/');
	namelen = slash - path;
	it->entry_count = -1;
```

- 第 133 行：先把当前这一层的 entry_count 设成 -1，负数表示这一层的目录对象名已经不可信。路径 docs/guide.md 先在根这一层执行这一行，所以根的 entry_count 从 4 变成 -1（`D1-c-add.log` 第 154–160 行显示调用前根的 entry_count 是 4，subtree_nr 是 1；后面 `do_write_index` 处根是 -1，第 167–181 行）。
- 第 152–154 行（上面没抄到）：如果路径里有斜杠，就去找名为 docs 的子树，让它继续作废后面的部分。TREE 扩展在 add 之前只记了根和 src 两层，没有 docs（`D1-a-plain-add.log` 第 66–74 行），所以这一步没有子树可作废。
- src 子树完全不受影响：调试器看到它仍是 entry_count 3、名字 9e24f9d（`D1-c-add.log` 第 167–181 行）。

#### §4.2.5 写回磁盘：do_write_index 和 index.lock 改名

结论：write_locked_index 把内存里的 5 条记录加上 TREE 扩展一起写进 index.lock，再用 commit_lock_file 改名成 index。因为 index.lock 在第 2 步就由本进程独占，别的 git 进程在这期间想改 index 会因为 O_EXCL 失败；读 index 的进程要么读到旧的整份，要么读到新的整份，不会读到一半。这对应 C9·随时会被打断。锁文件的通用机制见 §3.7。

```c
/* read-cache.c:3129-3162 */
static int do_write_locked_index(struct index_state *istate,
				 struct lock_file *lock,
				 unsigned flags,
				 enum write_extensions write_extensions)
{
	int ret;
	int was_full = istate->sparse_index == INDEX_EXPANDED;

...
	/*
	 * TODO trace2: replace "the_repository" with the actual repo instance
	 * that is associated with the given "istate".
	 */
	trace2_region_enter_printf("index", "do_write_index", the_repository,
				   "%s", get_lock_file_path(lock));
	ret = do_write_index(istate, lock->tempfile, write_extensions, flags);
	trace2_region_leave_printf("index", "do_write_index", the_repository,
				   "%s", get_lock_file_path(lock));

	if (was_full)
		ensure_full_index(istate);

	if (ret)
		return ret;
	if (flags & COMMIT_LOCK)
		ret = commit_locked_index(lock);
	else
		ret = close_lock_file_gently(lock);
```

- 这个函数由 write_locked_index（read-cache.c:3321）调用，cmd_add 在 builtin/add.c:601 传入 flags 3，即带 COMMIT_LOCK。调试器在进入时报 flags=0x3、cache_nr=5（`D1-c-add.log` 第 161–166 行）。
- 第 3150 行：do_write_index（read-cache.c:2810）把 12 字节头、5 条记录、扩展和 20 字节的 SHA-1 校验和依次写进锁文件。write_extensions 是 0xfffffffe，其中包含 WRITE_CACHE_TREE_EXTENSION；drop_cache_tree 是 0（`D1-c-add.log` 第 167–181 行）。
- 第 3159–3160 行：带 COMMIT_LOCK 就调用 commit_locked_index（read-cache.c:3126），后者进入 commit_lock_file（lockfile.c:208）做 rename。strace 里就是一个 renameat，把 index.lock 换成 index（`D1-b-add.log` 第 32 行；`D1-c-add.log` 第 188–193 行）。

TREE 扩展由下面这几行写出：

```c
/* read-cache.c:3001-3011 */
	if (write_extensions & WRITE_CACHE_TREE_EXTENSION &&
	    !drop_cache_tree && istate->cache_tree) {
		strbuf_reset(&sb);

		cache_tree_write(&sb, istate->cache_tree);
		err = write_index_ext_header(f, eoie_c, CACHE_EXT_TREE, sb.len) < 0;
		hashwrite(f, sb.buf, sb.len);
		if (err) {
			ret = -1;
			goto out;
		}
```

- 第 3005 行：cache_tree_write（cache-tree.c:544）调用 write_one（cache-tree.c:504），把整棵 cache_tree 递归写进缓冲。根是无效的，只写条数 -1，没有对象名；src 子树仍然有效，写出 3 条和名字 9e24f9d（`D1-c-add.log` 第 182–187 行）。
- 日志里对这个 index 的解析显示，add 之后的 TREE 扩展 34 字节，之前是 53 字节：之前有根（entry_count 4、对象名 0115524）和 src（entry_count 3、对象名 9e24f9d），之后根没有对象名了（`D1-a-plain-add.log` 第 66–74 行和第 146–156 行）。
- strace 里 index.lock 的两次 write：446 字节加 20 字节。446 = 12 字节头 + 72（README.md 一条）+ 80 × 4（其余四条）+ 42（TREE 扩展，8 字节扩展头加 34 字节内容），20 是 SHA-1 校验和（`D1-b-add.log` 第 30–31 行）。

#### §4.2.6 这条命令动了什么、没动什么

结论：git add 只改了对象库和 index 两样，引用和日志一个字节没动，工作目录里的文件也没动。

| 位置 | 变没变 | 具体 |
|---|---|---|
| 对象库 | 变 | 多 1 个松散对象 .git/objects/b8/7e30dfd…（60 字节），count 7 → 8 |
| index | 变 | .git/index 405 → 466 字节，5 条记录；TREE 扩展 53 → 34 字节，根作废 |
| 引用和日志 | 不变 | HEAD、refs/heads/main、logs/*、refs/remotes/origin/main 都没动，main 仍是 1fc4a4e |
| COMMIT_EDITMSG | 不变 | 没动 |
| 工作目录 | 不变 | docs/guide.md 只被读取 |

证据是 `D1-a-plain-add.log` 第 157–165 行的文件列表前后对比；`git status --short` 从 `?? docs/` 变成 `A  docs/guide.md`（`D1-a-plain-add.log` 第 79–81 行）。

### §4.3 git commit：从 index 生成目录对象和提交对象，再改分支

结论：git commit 也在一个进程里完成。它先从 index 自底向上生成目录对象（docs 和根两个，src 不重写），再把根目录对象的名字、父提交和作者信息拼成提交文本写成对象，最后用一个引用事务把 main 从 A 改到 B，并在 logs/HEAD 和 logs/refs/heads/main 各追加一行。提交之后还有一个删除 AUTO_MERGE 的小事务和一个后台维护进程，它们不改变提交的内容。

#### §4.3.1 调用链

结论：全链共 24 步，可以分成四段：整理 index 并生成目录对象（第 1–11 步）、写提交信息文件（第 12–13 步）、生成提交对象（第 14–16 步）、改引用并收尾（第 17–24 步）。下表合并成 14 行。

![git commit 的调用链：目录对象、提交对象、引用事务](pics/05-ex1-commit.svg)

从图上能读出：
1. 目录对象在 prepare_index 里就写完了，早于提交信息文件和提交对象。
2. 提交对象写完之前，main 没有动；main 改变发生在事务的最后一步。
3. 引用事务的对象是 HEAD，不是 refs/heads/main；main 是跟着 HEAD 一起被锁的。
4. 事务提交之后还有第二个事务和一个子进程，它们和这次提交的内容无关。

| 第几步 | 函数（文件:行） | 做什么 | 证据 |
|---|---|---|---|
| 1–3 | cmd_commit（builtin/commit.c:1698）→ prepare_index（builtin/commit.c:351）→ repo_hold_locked_index | 没有 -a 和路径，走按 index 原样提交的分支；拿 index.lock | `D1-c-commit.log` 第 39–54 行；`D1-b-commit.log` 第 30 行 |
| 4 | refresh_cache_or_die（builtin/commit.c:341） | 刷新 stat，stat 全部匹配，没有读文件 | `D1-c-commit.log` 第 55–56 行 |
| 5 | cache_tree_update（cache-tree.c:474） | 开始时 index 5 条，根 entry_count=-1，只有子树 src | `D1-c-commit.log` 第 57–64 行 |
| 6–7 | update_one（cache-tree.c:256）：根，再递归进 docs | docs 这层 entries=4，entry_count=-1 | `D1-c-commit.log` 第 65–72 行 |
| 8 | odb_write_object_ext → write_loose_object → finalize_object_file_flags | 写 docs 目录对象 dcd15e9，内容 36 字节 | `D1-c-commit.log` 第 73–91 行 |
| 9 | update_one：src，在 cache-tree.c:293-296 提前返回 | entry_count=3，对象存在，不写 | `D1-c-commit.log` 第 92–97 行 |
| 10 | 同上：写根目录对象 | 内容 98 字节，名字 f6490b8 | `D1-c-commit.log` 第 98–116 行 |
| 11 | write_locked_index → do_write_index | 写 index（含新 TREE 扩展），改名；514 字节 | `D1-c-commit.log` 第 117–124 行；`D1-b-commit.log` 第 43–45 行 |
| 12–13 | prepare_to_commit（builtin/commit.c:762）；第二次 cache_tree_update | 写 COMMIT_EDITMSG；第二次什么也不写 | `D1-c-commit.log` 第 125–144 行 |
| 14–16 | commit_tree_extended（commit.c:1713）→ odb_write_object_ext | 拼 211 字节文本，写成提交对象 b945320 | `D1-c-commit.log` 第 145–175 行 |
| 17–18 | update_head_with_reflog（sequencer.c:1257）→ ref_transaction_update、ref_transaction_commit | 开事务，对象是 HEAD | `D1-c-commit.log` 第 176–189 行 |
| 19 | files_transaction_prepare（refs/files-backend.c:2903）→ lock_ref_for_update（:2640） | 取 HEAD.lock、refs/heads/main.lock，把新名字写进 main.lock | `D1-c-commit.log` 第 190–210 行；`D1-b-commit.log` 第 63–70 行 |
| 20–21 | files_transaction_finish（refs/files-backend.c:3270）→ 追加 reflog → commit_ref（:1795） | 先 logs/HEAD，再 logs/refs/heads/main，最后 rename | `D1-c-commit.log` 第 211–249 行；`D1-b-commit.log` 第 71–76 行 |
| 22–24 | sequencer_post_commit_cleanup（sequencer.c:2972）、commit_index_files、run_auto_maintenance | 删除 AUTO_MERGE；index 已写完不再动；启 maintenance 子进程 | `D1-c-commit.log` 第 250–273 行；`D1-b-commit.log` 第 78–110 行 |

#### §4.3.2 目录对象从哪来：cache_tree_update 和 update_one

结论：目录对象不是从工作目录扫出来的，而是从 index 的记录按路径前缀切出来的。update_one 对每一层目录做一次：如果这一层的缓存还有效并且对象存在，就直接返回；否则把这一层的记录排成一段文本写成目录对象。这次 docs 和根两层写了，src 一层在第 293–296 行直接返回。这对应 C1·相邻版本大多相同：没变的 src 目录整棵不碰；也对应 C8·文件上万操作频繁：提交的代价和变化的路径有关，和仓库里的文件总数无关。

```c
/* cache-tree.c:293-296 */
	if (0 <= it->entry_count &&
	    odb_has_object(the_repository->objects, &it->oid,
			   HAS_OBJECT_RECHECK_PACKED | HAS_OBJECT_FETCH_PROMISOR))
		return it->entry_count;
```

- 条件是两个：entry_count 不是负数，并且这个名字的对象在对象库里。src 层满足：调试器停在这一行，base 是 src/main.c，baselen 是 4，entry_count 是 3，对象名 9e24f9d（`D1-c-commit.log` 第 92–97 行）。停靠点之后没有任何 odb_write_object_ext 调用，也就是 src 没有重写。
- 根和 docs 的 entry_count 都是 -1，不满足，所以往下执行。因为 add 把根作废了（§4.2.4），根必须重算；docs 在 TREE 里本来没有缓存。
- docs 这一层是被递归调用进去的：cache-tree.c:332 `find_subtree(it, path + baselen, sublen, 1)` 新建子树，335–340 行再调 update_one。进入时 base 是 docs/guide.md，baselen 是 5，即目录是前 5 个字符 `docs/`，entries 是 4（从这条记录起算），subtree_nr 是 0（`D1-c-commit.log` 第 69–72 行）。
- 每条记录被排进 buffer 的格式在第 438–439 行：`%o %.*s%c`（mode、名字、NUL），再接对象名的 20 个原始字节。docs 层只有 `100644 guide.md\0` 加 20 字节，共 36 字节；根层三条：README.md（37 字节）、docs（31 字节）、src（30 字节），共 98 字节。
- 第 458 行把 buffer 交给 odb_write_object_ext 写成目录对象。docs 的头是 `tree 36`，名字 dcd15e9；根的头是 `tree 98`，名字 f6490b8（`D1-c-commit.log` 第 73–91 行和第 98–116 行）。

下面的终端图是调试器在这一段停下的值，依次是 docs 层、src 层、根层。

![调试器：update_one 写 docs 和根，src 提前返回](pics/05-shot-ex1-commit-tree-gdb.svg)

从图上看：src 那一段停靠点（第 96 行）说的是「直接复用缓存，不重写」，没有对应的 write_loose_object；而 docs 和根各有一次 write_loose_object 和一次 finalize_object_file_flags。

两个目录对象的写入都经过 §4.2.3 里的 write_loose_object，所以 strace 里每个都是同一套动作：临时文件 ENOENT、mkdirat、再建、write（docs 是 53 字节，根是 112 字节）、linkat、unlinkat（`D1-b-commit.log` 第 31–42 行）。

#### §4.3.3 提交对象：commit_tree_extended

结论：commit_tree_extended（commit.c:1713）把提交文本拼好，再用 §4.2.3 的同一条路径写成对象。文本只有六类内容：tree、parent、author、committer、一个空行、提交信息。它的名字 b945320 由这 211 字节加头 `commit 211` 算出。提交对象里写着父提交的名字，这对应 C2·版本要记来源。

```c
/* commit.c:1683-1699 */
	strbuf_addf(buffer, "tree %s\n", oid_to_hex(tree));

	/*
	 * NOTE! This ordering means that the same exact tree merged with a
	 * different order of parents will be a _different_ changeset even
	 * if everything else stays the same.
	 */
	for (i = 0; i < parents_len; i++)
		strbuf_addf(buffer, "parent %s\n", oid_to_hex(&parents[i]));

	/* Person/date information */
	if (!author)
		author = git_author_info(IDENT_STRICT);
	strbuf_addf(buffer, "author %s\n", author);
	if (!committer)
		committer = git_committer_info(IDENT_STRICT);
	strbuf_addf(buffer, "committer %s\n", committer);
```

- 这是 write_commit_tree（commit.c:1670）的中间部分，调用处在 commit.c:1743。参数是调试器里看到的：tree 是 f6490b8，parents 只有 1fc4a4e，author 是 `lab <lab@example.invalid> 1795312860 +0800`，committer 是 NULL，msg 是 `B: add guide\n`（13 字节）（`D1-c-commit.log` 第 145–154 行）。
- 第 1697–1699 行：committer 为 NULL，所以由 git_committer_info 取环境变量和配置，得到和 author 同样的字符串。
- 第 1690–1691 行：每个父提交一行 parent。这次一个父提交；有两个父提交的合并提交会有两行。
- 缓冲区里的完整文本在调试器里停在 commit.c:1822 时是 211 字节（`D1-c-commit.log` 第 155–163 行）：

```
tree f6490b8d72546f4f2792cab39876870c4a4ae936
parent 1fc4a4e32386d3937054bba8e65ef5792036c83e
author lab <lab@example.invalid> 1795312860 +0800
committer lab <lab@example.invalid> 1795312860 +0800

B: add guide
```

- commit.c:1822 把这段文本交给 odb_write_object_ext（type 为 1），头是 `commit 211`，名字 b94532096b793414a890410382c536b0e2365421；commit.c:1824 处 *ret 就是这个名字（`D1-c-commit.log` 第 164–175 行）。磁盘上这个对象是 153 字节（`D1-b-commit.log` 第 56–61 行）。

#### §4.3.4 改分支：update_head_with_reflog 和引用事务

结论：提交对象写完后，main 才改。改的方式是一个引用事务：先对 HEAD 和它指向的 refs/heads/main 各取一个 .lock 文件，把新名字写进 main.lock，再给 logs/HEAD 和 logs/refs/heads/main 各追加一行，最后把 main.lock 改名成 main。事务进行到任何一步被打断，main 要么还是旧值，要么已经是新值，不会是半个名字。这对应 C9·随时会被打断。锁文件的机制见 §3.7，引用的结构见 §3.5。

```c
/* sequencer.c:1280-1288 */
	transaction = ref_store_transaction_begin(get_main_ref_store(the_repository),
						  0, err);
	if (!transaction ||
	    ref_transaction_update(transaction, "HEAD", new_head,
				   old_head ? &old_head->object.oid : null_oid(the_hash_algo),
				   NULL, NULL, 0, sb.buf, err) ||
	    ref_transaction_commit(transaction, err)) {
		ret = -1;
	}
```

- 这段在 update_head_with_reflog 里，由 builtin/commit.c:1941 调用。事务里只登记了一个更新，对象是 HEAD，新值 b945320，旧值 1fc4a4e，信息是 `commit: B: add guide`（`D1-c-commit.log` 第 185–189 行，transaction->nr 是 1）。
- HEAD 是符号引用，指向 refs/heads/main。files 后端在 files_transaction_prepare 里先处理 HEAD，再处理它指向的 refs/heads/main，所以两个锁都取到：strace 里 HEAD.lock 先建（第 63 行），main.lock 后建（第 65 行）（`D1-b-commit.log` 第 63–65 行）。
- 新名字由 write_ref_to_lockfile（refs/files-backend.c:1990）写进 main.lock：40 个十六进制字符加一个换行，两次 write，共 41 字节（refs/files-backend.c:2020–2021；`D1-c-commit.log` 第 201–210 行；`D1-b-commit.log` 第 69–70 行）。

提交阶段的收尾是 files_transaction_finish：

```c
/* refs/files-backend.c:3303-3309 */
		if (update->flags & REF_NEEDS_COMMIT ||
		    update->flags & REF_LOG_ONLY) {
			if (parse_and_write_reflog(refs, update, lock, err)) {
				ret = REF_TRANSACTION_ERROR_GENERIC;
				goto cleanup;
			}
		}
```

- 先写 reflog：对每个更新调用 parse_and_write_reflog（refs/files-backend.c:3090）→ files_log_ref_write（refs/files-backend.c:1940）。调试器里先停在 refname=HEAD，再停在 refname=refs/heads/main，每次都进入 log_ref_write_fd，追加一行（`D1-c-commit.log` 第 211–241 行）。strace 里是 logs/HEAD 先 O_APPEND 写 146 字节，logs/refs/heads/main 后写 146 字节（`D1-b-commit.log` 第 71–74 行）。
- 然后 commit_ref（refs/files-backend.c:1795）通过 commit_lock_file 把 main.lock 改名成 main（`D1-c-commit.log` 第 242–249 行；`D1-b-commit.log` 第 75 行）。HEAD 没有新值要写，HEAD.lock 最后只被 unlink（`D1-b-commit.log` 第 76 行）。

我原先的预测：事务锁 refs/heads/main.lock，追加 logs/HEAD 和 logs/refs/heads/main，再改名。
实测：事务的名字是 HEAD；先取 HEAD.lock 再取 refs/heads/main.lock；reflog 的顺序是先 HEAD 后 main；HEAD.lock 最后是被 unlink 而不是改名；提交之后还有第二个事务（`D1-c-commit.log` 第 185–269 行；`D1-b-commit.log` 第 63–76 行）。
结论改成：提交一次 main 改一次，涉及两个 .lock 和两个 reflog 文件；改名的只有 main.lock。

第二个事务来自 sequencer_post_commit_cleanup（sequencer.c:2972，builtin/commit.c:1947 调用）：它调用 refs_delete_ref 删除 AUTO_MERGE，登记的是 refname=AUTO_MERGE、新值全 0。它取 AUTO_MERGE.lock 和 packed-refs.lock，尝试删除 logs/AUTO_MERGE 和 AUTO_MERGE，都是 ENOENT（`D1-c-commit.log` 第 250–269 行；`D1-b-commit.log` 第 78–88 行）。这个文件是合并冲突后才会出现的，没有出现就什么也不删。

下面的终端图是这次事务在系统调用层的顺序。

![系统调用：HEAD.lock、main.lock、两个 reflog、改名](pics/05-shot-ex1-commit-strace.svg)

从图上看：两个 .lock 都在写 reflog 之前建好，main.lock 的改名排在两条 reflog 追加之后。

#### §4.3.5 这条命令动了什么、没动什么

结论：git commit 动了三样结构：对象库多 3 个对象，index 的 TREE 扩展重写，main 分支文件和两个 reflog 变了。远端和 refs/remotes/origin/main 都没有动。

| 位置 | 变没变 | 具体 |
|---|---|---|
| 对象库 | 变 | 新增 dcd15e9（磁盘 53 字节）、f6490b8（112）、b945320（153）；blob b87e30d 在 add 时已存在，这里不再写；count 8 → 11 |
| index | 变 | 466 → 514 字节；TREE 扩展 34 → 82 字节，根 entry_count=5，子树 src 和 docs |
| 引用 | 变 | refs/heads/main 的内容由 1fc4a4e 换成 b945320（大小不变，41 字节）；HEAD 不变 |
| 日志 | 变 | logs/HEAD 159 → 305；logs/refs/heads/main 159 → 305；COMMIT_EDITMSG 16 → 13 字节 |
| 不变 | 不变 | refs/remotes/origin/main 仍是 1fc4a4e；工作目录不动 |

证据是 `D1-a-plain-commit.log` 第 172–192 行的前后对比。

### §4.4 git push：算出要发的对象发过去，对方收下再改它的分支

结论：git push 涉及 git push、shell、receive-pack、pack-objects、unpack-objects、rev-list、for-each-ref 和 maintenance 八个进程。本地的 git push 通过 shell 启动对方的 git receive-pack，读到对方的分支表，发一条更新命令，再启动 git pack-objects 把要发的 4 个对象打成包送过去（哪 4 个、怎么算出来的，见 §4.4.3 和 §4.4.3.1）。对方的 receive-pack 把包拆进一个隔离目录，检查连通性，通过之后才把对象搬进正式对象库，最后改它的分支文件并回报。本地最后更新 refs/remotes/origin/main。重要的一点是证据来源：本地一侧是调试器直接跟踪原进程；对端各进程的函数级细节，是用录下的输入在另一个单独启动的进程里重放得到的（§4.4.4 说明）。

#### §4.4.1 两头各有哪些进程

结论：进程关系是：git push 启动 /bin/sh，shell 再启动 git-receive-pack；git push 另外直接启动 git pack-objects；receive-pack 再启动 unpack-objects、rev-list（rev-list 再启动 for-each-ref）和 maintenance。两头通过管道交换数据（strace 里在 fork 之前建了 3 个 pipe2，`D1-b-push.log` 第 25–27 行）。这对应 C4·没有人人可写的服务器：对方只是一个普通目录，每次 push 临时起一个程序去改它。

![git push 的进程树：本地一侧、对端一侧、管道上的数据](pics/05-ex1-push.svg)

从图上能读出：
1. git push 有两个直接子进程：shell（里面是 receive-pack）和 pack-objects；pack-objects 不经过 shell。
2. pack-objects 的标准输出接到 receive-pack 的标准输入，对象数据只在这条管道上走，没有落成 .pack 文件。
3. receive-pack 的三个子进程各管一件事：拆包、检查连通性、后台维护。
4. 启动顺序和图上从上到下一致：receive-pack 先起、先通告，pack-objects 最后才起。

证据：启动顺序在 `D1-d-push-trace.log` 第 9–43 行；strace 里 shell 的 execve 在 `D1-b-push.log` 第 29–31 行，pack-objects 在第 59–60 行，unpack-objects 在第 107 行，rev-list 在第 150 行，maintenance 在第 255 行。trace2 的层级编号也一致（`D1-d-push-trace.log` 第 58–120 行）。

![GIT_TRACE 和 GIT_TRACE_PACKET：进程启动顺序和两头收发的行](pics/05-shot-ex1-push-trace.svg)

从图上看：receive-pack 一侧（标 receive-pack）先通告 ref，本地（标 push）再发更新命令，之后才出现 pack-objects 的启动行；unpack ok 和 ok refs/heads/main 排在 unpack-objects、rev-list 的启动行之后。两头的 stderr 是同一个，所以行混在一起，按行里的名字区分。

#### §4.4.2 本端：cmd_push 到 send_pack

结论：本地一侧从 cmd_push（builtin/push.c:546）进入，经 transport_push 连接对方、读到分支表，再进入 send_pack 发更新命令并启动 pack-objects。本地路径形式的地址不走 ssh，直接用 shell 执行 `git-receive-pack '<路径>'`。

- 第 1–2 步：cmd_push → do_push（builtin/push.c:418）→ push_with_options（builtin/push.c:362）→ transport_push（transport.c:1382）。remote 是 origin，地址是 remote.git 的路径（`D1-c-push.log` 第 26–44 行）。
- 第 3 步：get_refs_via_connect（transport.c:395）→ handshake（transport.c:338）→ git_connect（connect.c:1428）。地址是本地路径，connect.c:1507 的 transport_check_allowed("file") 之后，命令串由 connect.c:1515 压进 conn->args，connect.c:1517 的 start_command 以 use_shell=1 启动。调试器看到 args[0] 是 `git-receive-pack '<remote.git 路径>'`（`D1-c-push.log` 第 45–62 行）。

本地路径走的分支如下，最后两行把命令串压进参数并以 shell 启动：

```c
/* connect.c:1505-1519 */
			fill_ssh_args(conn, ssh_host, port, version, flags);
		} else {
			transport_check_allowed("file");
			conn->trace2_child_class = "transport/file";
			if (version > 0) {
				strvec_pushf(&conn->env,
					     GIT_PROTOCOL_ENVIRONMENT "=version=%d",
					     version);
			}
		}
		strvec_push(&conn->args, cmd.buf);

		if (start_command(conn))
			die(_("unable to fork"));

```

- 第 1507 行：地址不是 ssh 形式，只做 file 传输是否允许的检查。第 1515 行：cmd.buf 是 `git-receive-pack '<路径>'`，作为 conn->args 的唯一一项。第 1517 行：start_command 启动它；connect.c:1479 把 conn->use_shell 设成 1，所以 sh 去解释这个字符串（调试器里 use_shell=1，`D1-c-push.log` 第 53–54 行）。
- 第 4 步：transport.c:1417 处 get_refs_list 返回，对方通告只有一个 ref：refs/heads/main，旧值 1fc4a4e（`D1-c-push.log` 第 63–65 行）。对方通告的能力串是 `report-status report-status-v2 delete-refs side-band-64k quiet atomic ofs-delta object-format=sha1 agent=git/2.53.0-Linux`（`D1-d-push-trace.log` 第 11 行）。
- 第 5–6 步：git_transport_push（transport.c:898）→ send_pack（send-pack.c:489）。进入时 use_thin_pack=1、use_ofs_delta=0、quiet=0、progress=0；配对后的更新是 refs/heads/main，old 1fc4a4e，new b945320（`D1-c-push.log` 第 66–87 行）。
- 第 7 步：send-pack.c:670–704 拼更新命令，格式是 `<旧> <新> <ref 名>`，第一个 NUL 之后接能力串。调试器看到能力串是 ` report-status-v2 side-band-64k quiet object-format=sha1 agent=git/2.53.0-Linux`，只是对方通告的子集，是本地挑出自己要用的；整个命令包 181 字节，长度头 `00b5`，write_or_die 写出后另发一个 `0000` 结束包（`D1-c-push.log` 第 88–97 行；strace 录到 write 181 字节和 write 4 字节，`D1-d-record.log` 第 1–39 行）。

更新命令的拼法：

```c
/* send-pack.c:673-704 */
			old_hex = oid_to_hex(&ref->old_oid);
			new_hex = oid_to_hex(&ref->new_oid);
			if (!cmds_sent) {
				packet_buf_write(&req_buf,
						 "%s %s %s%c%s",
						 old_hex, new_hex, ref->name, 0,
						 cap_buf.buf);
				cmds_sent = 1;
			} else {
				packet_buf_write(&req_buf, "%s %s %s",
						 old_hex, new_hex, ref->name);
			}
		}
...
	} else {
		write_or_die(out, req_buf.buf, req_buf.len);
		packet_flush(out);
	}
```

- 第 676–679 行：第一条命令的格式是 `<旧> <新> <ref 名>`，ref 名之后写一个 NUL（`%c` 配 0），再接 cap_buf 里的能力串；之后的命令不再带能力串（第 682–683 行）。本次只有一条，所以只走第一个分支（`D1-c-push.log` 第 88–93 行）。
- 第 702–703 行：非 stateless 的路径，write_or_die 一次写出整个命令包，packet_flush 另发 `0000`；这与调试器里 req_buf 不含结尾 flush 的观察一致（`D1-c-push.log` 第 94–95 行）。
- 第 8 步：pack_objects（send-pack.c:60）在 send-pack.c:75–86 拼参数并启动 pack-objects，stdin 是新建的管道，stdout 就是连对方的那个 fd（`D1-c-push.log` 第 98–119 行）。

pack-objects 的参数是逐条按条件压进去的：

```c
/* send-pack.c:75-86 */
	strvec_push(&po.args, "pack-objects");
	strvec_push(&po.args, "--all-progress-implied");
	strvec_push(&po.args, "--revs");
	strvec_push(&po.args, "--stdout");
	if (args->use_thin_pack)
		strvec_push(&po.args, "--thin");
	if (args->use_ofs_delta)
		strvec_push(&po.args, "--delta-base-offset");
	if (args->quiet || !args->progress)
		strvec_push(&po.args, "-q");
	if (args->progress)
		strvec_push(&po.args, "--progress");
```

- 第 75–78 行四个参数无条件加入：`--all-progress-implied`、`--revs`（从 stdin 读修订）、`--stdout`（包写到标准输出）。第 79–82 行：`--thin` 取决于 use_thin_pack（本次 1），`--delta-base-offset` 取决于 use_ofs_delta（对方通告了 ofs-delta，所以为真）。第 83–84 行：quiet 或没有 progress 就加 `-q`，这就是实测参数末尾多出来的那一项（`D1-c-push.log` 第 104–111 行）。
- 第 9 步：feed_object（send-pack.c:45）往 pack-objects 的 stdin 写两行。

```c
/* send-pack.c:45-55 */
static void feed_object(struct repository *r,
			const struct object_id *oid, FILE *fh, int negative)
{
	if (negative && !odb_has_object(r->objects, oid, 0))
		return;

	if (negative)
		putc('^', fh);
	fputs(oid_to_hex(oid), fh);
	putc('\n', fh);
}
```

- 带 negative 的是对方已有的旧值：先要本地也有这个对象，才写成 `^<旧>`；没有就不写。本次调试器依次停在 oid 1fc4a4e（negative=1）和 oid b945320（negative=0）（`D1-c-push.log` 第 120–123 行）；录下的 stdin 是 83 字节，`^1fc4a4e…` 一行（42 字节）加 `b945320…` 一行（41 字节）（`D1-d-record.log` 第 1–39 行）。
- 第 10 步：receive_status（send-pack.c:164）读回 `unpack ok` 和 `ok refs/heads/main`（`D1-c-push.log` 第 124–133 行）。

我原先的预测：push 通过 shell 启动 `git receive-pack`，发一条命令行，启动 `git pack-objects --all-progress-implied --revs --stdout --thin --delta-base-offset`，先喂新值再喂 `^旧`。
实测：shell、一条命令行都对；pack-objects 的参数末尾还多一个 `-q`；喂的顺序是先 `^1fc4a4e…`（旧）后 `b945320…`（新）；pack-objects 是 git push 的直接子进程，不经 shell（`D1-c-push.log` 第 104–123 行；`D1-d-record.log` 第 1–39 行）。
结论改成：喂给 pack-objects 的是先排除后包含；pack-objects 不经过 shell，只有 receive-pack 经过 shell。

#### §4.4.3 发哪些对象：pack-objects 怎么选出这 4 个

结论：pack-objects 的算法是：把 `^旧` 标成对方已有，沿着新提交往下走，只收没被标记的提交、目录对象和文件对象。结果恰好是 `git rev-list --objects b945320 ^1fc4a4e` 列出的 4 个对象，打成 388 字节的包。这对应 C1·相邻版本大多相同：新提交可达 11 个对象，其中 7 个对方已有，所以只发 4 个；也对应 C4·没有人人可写的服务器：发送方并不问对方有什么，只靠对方通告的旧值就能算出缺什么。「缺什么」在代码里是怎么算的、它和「对方真的没有」差在哪，见 §4.4.3.1。

![push 发送哪些对象：新提交可达的 11 个对象，对方已有 7 个，发送 4 个](pics/05-ex1-objects.svg)

从图上能读出：
1. b945320 可达 11 个对象，1fc4a4e 可达 7 个，两者相减得 4 个。
2. 新的根目录对象里仍然引用 README.md 的文件对象和 src 目录对象，这两个不在发送集合里，因为对方 push 之前就有。
3. 4 个对象在包里的顺序是提交、根目录对象、docs 目录对象、文件对象。
4. 所有对象都是整份存放，没有 delta。

pack-objects 是在重放里用调试器跟的（证据来源见 §4.4.4 开头的说明；输入是 strace 录下的 83 字节，输出的包与原 push 里的包逐字节相同，`D1-c-push-packobj.log` 第 97–99 行）。它的路径：

- get_object_list（builtin/pack-objects.c:4660）读 stdin 的两行，handle_revision_arg 先收到 `^1fc4a4e…`，再收到 `b945320…`（`D1-c-push-packobj.log` 第 31–38 行）。
- mark_edges_uninteresting 把旧提交的树标成对方已有；show_edge（builtin/pack-objects.c:4315）因为 --thin 记下边界提交 1fc4a4e，add_preferred_base（builtin/pack-objects.c:2084）把 A 的根目录对象 0115524 作为 exclude=1 的条目加入，只能当 delta 基，不会写出（`D1-c-push-packobj.log` 第 40–56 行）。
- show_commit（builtin/pack-objects.c:4223）收 b945320，show_object（builtin/pack-objects.c:4234）依次收根目录对象 f6490b8（路径空）、docs 目录对象 dcd15e9、文件对象 b87e30d（路径 docs/guide.md），都是 exclude=0（`D1-c-push-packobj.log` 第 46–72 行）。
- prepare_pack（builtin/pack-objects.c:3561）：to_pack.nr_objects 是 5（含那个只当 delta 基的），nr_result 是 4，window 是 10，depth 是 50；try_delta 被调用两次，都没有产出 delta（`D1-c-push-packobj.log` 第 74–81 行）。
- write_pack_file（builtin/pack-objects.c:1315）→ write_object（builtin/pack-objects.c:709）依次写提交 @12、根目录对象 @161、docs 目录对象 @267、文件对象 @314（`D1-c-push-packobj.log` 第 84–95 行）。每个对象在包里占 149、106、47、54 字节，加 12 字节包头和 20 字节校验和，共 388 字节。

两处独立的核对：在一个空仓库里对这个包做 index-pack 和 verify-pack，得到 4 个对象，non delta 4 个（`D1-d-objects.log` 第 17–25 行）；`git rev-list --objects b945320 ^1fc4a4e` 输出同样 4 个，排序后和包里的集合逐行 diff 没有差别（`D1-d-objects.log` 第 27–38 行）。没有发送的 7 个正是 1fc4a4e 可达的全部对象（`D1-d-objects.log` 第 39–54 行）。

#### §4.4.3.1 「变化了的」还是「对方没有的」：连 push 两次来分清

结论：pack-objects 算的不是「对方没有哪些对象」，是「新提交的树里有、旧提交的树里没有的对象」，再加上新提交本身。它只拿对方报出的那一个旧提交的树来做减法，不去翻更早的提交。大多数时候这两种算法结果一样；把一个文件改掉再改回原样时就不一样了：第二次 push 发了 4 个对象，其中 3 个对方本来就有。

这一节是你回答提问之后补的。提问是：push 的时候新提交 B 能走到 11 个对象，实际只发了 4 个，为什么只发 4 个，是哪 4 个。你的回答原话：

> 变化了的4个

方向对。具体是这 4 个：提交 `b945320`、根目录对象 `f6490b8`、`docs` 的目录对象 `dcd15e9`、`docs/guide.md` 的文件对象 `b87e30d`。没发的 7 个是提交 A、A 的根目录对象、`src` 的目录对象 `9e24f9d` 和四个没动过的文件对象。

你说的是「变化了的」，我原先在 §4.4 的标题和 §8 里写的是「对方缺的」（那几处后来已经改掉）。这两种说法在例一里分不出来：那 4 个对象既是相对上一个提交变了的，也是对方没有的。为了分清代码算的是哪一种，做了这个实验（T8）。

做法：从例一 push 完的状态开始，本地和远端的 main 都在 B，两边各 11 个对象。

1. 提交 N1（`2fe1a83`）：在 `src/util.c` 末尾加一行。push，这是第一次。
2. 提交 N2（`8fac276`）：把 `src/util.c` 改回 B 里的原样。push，这是第二次。

N2 的内容和 B 完全一样，所以它的根目录对象、`src` 的目录对象、`src/util.c` 的文件对象，和 B 的是同一批名字（`D1-h-T8-plain.log` 第 137–146 行）。这三个对象在例一那次 push 时就已经到了远端。

我事先写的预测：第二次 push 发 4 个对象，后 3 个对方本来就有，把握六成半；另一种可能是只发 1 个提交对象。结果是前一种。

第一次 push（远端的 main 是 B）：包 382 字节，4 个对象，远端对象数 11 → 15。

| 对象 | 是什么 | push 之前远端有没有 |
|---|---|---|
| `2fe1a83` | 提交 N1 | 没有 |
| `aa8a521` | N1 的根目录对象 | 没有 |
| `2eb0d85` | N1 的 `src` 目录对象 | 没有 |
| `27d85a2` | 改过的 `src/util.c` | 没有 |

第二次 push（远端的 main 是 N1）：包 373 字节，4 个对象，远端对象数 15 → 16。

| 对象 | 是什么 | push 之前远端有没有 | 接收端怎么处理 |
|---|---|---|---|
| `8fac276` | 提交 N2 | 没有 | 写进隔离目录，再搬进正式的对象库 |
| `f6490b8` | N2 的根目录对象，也是 B 的 | 已有 | 没有写文件，只把已有的那个对象文件的修改时间更新了一下 |
| `9e24f9d` | N2 的 `src` 目录对象，也是 B 的 | 已有 | 同上 |
| `1d32fe6` | 原样的 `src/util.c`，也是 B 的 | 已有 | 同上 |

出处：`D1-h-T8-pack1.log` 第 34–37 行、`D1-h-T8-pack2.log` 第 34–37 行；远端对象数见 `D1-h-T8-plain.log`；接收端的处理见 `D1-h-T8-push2-trace.log` 第 206–207 行、第 284 行、第 343–345 行。

![第二次 push 之前：N2 和 B 的根目录对象、src 目录对象、src/util.c 是同一批名字；要发的对象清单有 4 行](pics/05-shot-ex1-t8-before.svg)

从图上看：上面两组 `git rev-parse` 的后三行完全相同（`f6490b8`、`9e24f9d`、`1d32fe6`）；下面 `git rev-list --objects 8fac276 ^2fe1a83` 列出 4 行，后三行就是这三个名字。

![第二次 push 发出的包：4 个对象，其中 3 个标着远端已有](pics/05-shot-ex1-t8-pack2.svg)

从图上看：标着 SENT 的 4 行是真正发出去的，后 3 行的最后一栏是「远端已有」。标着 APPENDED 的 2 行不在发出去的包里，是我为了能列出包的内容让工具补上的基对象，下面会说。

为什么会多发。两次喂给 `git pack-objects` 的输入都是两行，第二次是 `^2fe1a83` 和 `8fac276`（`D1-h-T8-push2-trace.log`）。`^2fe1a83` 的意思是「这个提交对方有」。pack-objects 在列对象之前先调一个函数，把不用发的对象打上标记：

```c
/* builtin/pack-objects.c:4723-4724 */
		mark_edges_uninteresting(revs, show_edge, sparse);
		traverse_commit_list(revs,
```

`mark_edges_uninteresting`（list-objects.c:283）对每个要发的提交，看它的父提交里哪些是「对方有」的，把那个父提交的整棵树标成不用发：

```c
/* list-objects.c:242-247 */
	for (parents = commit->parents; parents; parents = parents->next) {
		struct commit *parent = parents->item;
		if (!(parent->object.flags & UNINTERESTING))
			continue;
		mark_tree_uninteresting(revs->repo,
					repo_get_commit_tree(the_repository, parent));
```

1. 246–247 行标的是「父提交的树」，也就是 N1 的根目录对象 `aa8a521` 和它下面的全部目录对象、文件对象。
2. N1 的树里有 `README.md`、`docs`、`docs/guide.md`、`src/main.c`、`src/util.h`，这些被标上了。
3. N1 的树里没有 `f6490b8`、`9e24f9d`、`1d32fe6` 这三个名字：N1 的根目录对象是 `aa8a521`，`src` 是 `2eb0d85`，`src/util.c` 是 `27d85a2`。所以这三个没被标上。
4. 这三个名字在更早的提交 B 的树里。B 也是「对方有」的提交，但这段代码只标紧挨着的那个父提交的树，没有往回去标 B 的树。
5. 接着 `traverse_commit_list` 从 N2 的树往下走，没被标记的就收进包：`f6490b8`、`9e24f9d`、`1d32fe6`，加上提交 N2 本身，一共 4 个。

这段解释是读源码得到的，没有用调试器在这两个函数上停下来看。`mark_edges_uninteresting` 里按 `sparse` 参数还分两条分支，上面摘的是它调用的辅助函数，这次实际走的是哪一条分支我没有看。

所以准确的说法是：push 发的是「新提交本身，加上新提交的树里有、对方那个旧提交的树里没有的对象」。这更接近你说的「变化了的」，不是严格的「对方没有的」。在例一里（B 相对 A），两种说法给出同样的 4 个对象。

多发了会怎样。接收端 `git unpack-objects` 拆包时，对每个对象先看对象库里有没有。已经有的就不再写文件，只调一次更新修改时间的系统调用（`D1-h-T8-push2-trace.log` 第 343–345 行的三次 `utimensat`，返回 0）；对应的源码是 object-file.c:72–74 的 `freshen_file`，里面是 `utime(fn, NULL)`。隔离目录里只创建过提交 N2 这一个对象文件。结果正确，代价是多传了几十到一百多字节。更新修改时间的用处见第三篇 §8.3：清理时按这个时间判断对象是不是最近还在用。

实验里另外看到的一件事：这两次的包里各有 2 个对象存的是差异，不是全文，而且差异的基准对象不在包里。第二次包里 `f6490b8` 存的是相对 `aa8a521` 的差异，`1d32fe6` 存的是相对 `27d85a2` 的差异，这两个基准是第一次 push 刚送到远端的。发送方的参数里有 `--thin`，意思是允许拿对方已有的对象当基准。例一那次 push 的 4 个对象都是全文（§4.4.3），因为那次新增的文件在对方那边没有相近的版本可以当基准。差异怎么算、基准怎么选，这一篇没有进代码。

这对应 C1·相邻版本大多相同：发送方假设「新提交和对方那个旧提交大部分相同」，只做一次树和树的减法，不去核对对方的全部历史。这样算得快，偶尔多发几个对方已有的对象。也对应 C7·拿到的数据不可信 的另一面：接收端不假设发来的都是新的，每个对象都先查自己有没有。这两处对应是我的解读。

没有直接看到的：`mark_edges_uninteresting` 和 `mark_tree_uninteresting` 没有用调试器跟；远端同时有多个分支时，发送方会不会把别的分支指向的提交也当成「对方有」，没有测；走 ssh 或 http 时双方会先交换更多信息，那种情形下会不会少发，没有测。

#### §4.4.4 对端：receive-pack 收下、隔离、检查、搬入、改引用

结论：receive-pack 的顺序是：通告分支、读更新命令、建隔离目录、拆包写进隔离目录、做连通性检查、把对象搬进正式对象库、改分支文件、回报。对象先于引用，并且检查先于搬入，所以别的进程不会看到一个指向缺失对象的分支。这对应 C7·拿到的数据不可信：收到的数据先放在隔离的地方，验证通过才算数；也对应 C9·随时会被打断：任何一步失败，正式对象库和分支都还是原样。

这一节的证据要分清。strace 是在原来的 push 进程树上录的，所以对端的系统调用顺序（建隔离目录、拆包、搬入、锁文件、改名）是直接看到的原进程行为。函数级的值（函数名、变量、环境变量）我没有在原进程里看到：调试器只跟了 git push 本身，receive-pack 和它的子进程（pack-objects、unpack-objects、rev-list）是把 strace 录下的真实输入字节喂给一个单独启动的进程，再在调试器里重放得到的（573 字节的请求；重放出的 pack 与原 pack 逐字节相同，重放的对端最终也得到 b945320，`D1-c-push-recv.log` 第 168–190 行）。这是同样的输入，不等于看到了原进程。for-each-ref 和 maintenance 的内部我没有单独跟。

![调试器重放 receive-pack：包头、对象数、隔离目录的环境变量](pics/05-shot-ex1-recv-replay.svg)

从图上看：包头里对象数是 4，unpack_limit 是 100；传给子进程的三个环境变量都指向 objects 下的 tmp_objdir-incoming-… 目录，只有 GIT_ALTERNATE_OBJECT_DIRECTORIES 指向正式对象目录。

- R1–R2：cmd_receive_pack（builtin/receive-pack.c:2578）→ write_head_info（builtin/receive-pack.c:344）→ show_ref（builtin/receive-pack.c:281）通告 `refs/heads/main 1fc4a4e…`；read_head_info（builtin/receive-pack.c:2164）→ queue_command（builtin/receive-pack.c:2105）读到那条命令，linelen 是 97，NUL 之后是能力串（`D1-c-push-recv.log` 第 28–45 行）。
- R3：unpack（builtin/receive-pack.c:2292）读包头：签名 PACK、版本 2、对象数 4；unpack_limit 是 100，receive_unpack_limit 和 transfer_unpack_limit 都是 -1，即没有配置（`D1-c-push-recv.log` 第 46–52 行）。
- R4–R5：建隔离目录并选拆包程序。

```c
/* builtin/receive-pack.c:2317-2332 */
	tmp_objdir = tmp_objdir_create(the_repository, "incoming");
	if (!tmp_objdir) {
		if (err_fd > 0)
			close(err_fd);
		return "unable to create temporary object directory";
	}
	strvec_pushv(&child.env, tmp_objdir_env(tmp_objdir));

	/*
	 * Normally we just pass the tmp_objdir environment to the child
	 * processes that do the heavy lifting, but we may need to see these
	 * objects ourselves to set up shallow information.
	 */
	tmp_objdir_add_as_alternate(tmp_objdir);

	if (ntohl(hdr.hdr_entries) < unpack_limit) {
```

- 第 2317 行：tmp_objdir_create（tmp-objdir.c:118）在 objects 下建 tmp_objdir-incoming-XXXXXX（strace 里是 mkdirat 加 pack 子目录，`D1-b-push.log` 第 103–104 行）。第 2323 行把隔离目录的三个环境变量交给子进程：GIT_OBJECT_DIRECTORY 和 GIT_QUARANTINE_PATH 指向隔离目录，GIT_ALTERNATE_OBJECT_DIRECTORIES 指向正式对象目录，所以子进程写进隔离目录、读时两处都能找到（`D1-c-push-recv.log` 第 53–64 行）。
- 第 2332 行：对象数 4 小于 unpack_limit 100，走 unpack-objects 分支（builtin/receive-pack.c:2333–2349），参数是 `--pack_header=2,4 -q`；不然会走 index-pack 分支（builtin/receive-pack.c:2350 起）。阈值 100 来自 builtin/receive-pack.c:72，可以被 receive.unpackLimit 和 transfer.unpackLimit 覆盖（`D1-c-push-recv.log` 第 58–79 行；`D1-b-push.log` 第 107 行）。
- unpack-objects 对每个对象调用 unpack_one（builtin/unpack-objects.c:532）→ unpack_non_delta_entry（builtin/unpack-objects.c:351）→ write_object（builtin/unpack-objects.c:270）→ odb_write_object_ext，最后落到 §4.2.3 看过的 write_loose_object 和 finalize_object_file_flags，只是目录是隔离目录；顺序是提交 211、根目录对象 98、docs 目录对象 36、文件对象 44。跑完后正式 objects 里仍是 7 个对象，4 个新对象只在隔离目录里（`D1-c-push-unpack.log` 第 23–104 行）。strace 在原进程里同样看到 b9、f6、dc、b8 的顺序和 write 153、112、53、60 字节（`D1-b-push.log` 第 121–143 行）。
- R6：execute_commands（builtin/receive-pack.c:1991）→ check_connected（connected.c:25，调用处 builtin/receive-pack.c:2026）启动 `git rev-list --objects --stdin --not --exclude-hidden=receive --all --quiet --alternate-refs`，把隔离目录的环境传给它（`D1-c-push-recv.log` 第 80–110 行）。rev-list 从新提交出发，检查根目录对象、docs 目录对象和文件对象都存在；没有访问 src 树，因为它能从 `--not --all` 里的 refs/heads/main（1fc4a4e）到达，被当作已有（`D1-c-push-revlist.log` 第 23–38 行）。

连通性检查的调用处：

```c
/* builtin/receive-pack.c:2019-2027 */
		data.cmds = commands;
		data.si = si;
		opt.err_fd = err_fd;
		opt.progress = err_fd && !quiet;
		opt.env = tmp_objdir_env(tmp_objdir);
		opt.exclude_hidden_refs_section = "receive";

		if (check_connected(iterate_receive_command_list, &data, &opt))
			set_connectivity_errors(commands, si);
```

- 第 2023 行：opt.env 取的是隔离目录的环境，所以 rev-list 能看到刚拆出来的对象；第 2024 行：exclude_hidden_refs_section 设成 receive，check_connected 把它转成 rev-list 的 `--exclude-hidden=receive` 参数（connected.c:109–111）；第 2026–2027 行：检查失败时调用 set_connectivity_errors，给命令记上错误（`D1-c-push-recv.log` 第 83–86 行）。
- R7–R8：没有安装 pre-receive hook；tmp_objdir_migrate（tmp-objdir.c:271，调用处 builtin/receive-pack.c:2072）把隔离目录里的对象搬进正式对象库。strace 里对每个对象 mkdirat、linkat 到 objects/<xx>/ 下、unlinkat 隔离目录里的文件，顺序是 b9、b8、f6、dc，然后删空的隔离子目录和隔离目录本身（`D1-b-push.log` 第 205–234 行）。

搬入的调用处：

```c
/* builtin/receive-pack.c:2068-2076 */
	/*
	 * Now we'll start writing out refs, which means the objects need
	 * to be in their final positions so that other processes can see them.
	 */
	if (tmp_objdir_migrate(tmp_objdir) < 0) {
		for (cmd = commands; cmd; cmd = cmd->next) {
			if (!cmd->error_string)
				cmd->error_string = "unable to migrate objects to permanent storage";
		}
```

- 注释说明了顺序的理由：开始写 ref 之前，对象必须已在最终位置，别的进程才看得见。第 2072 行 tmp_objdir_migrate 失败时，每条还没有错误的命令都被标上 unable to migrate objects to permanent storage，随后函数返回（第 2077 行），不再往下走到写 ref 的部分（`D1-c-push-recv.log` 第 113–117 行）。
- R9–R10：execute_commands_non_atomic（builtin/receive-pack.c:1863）→ update（builtin/receive-pack.c:1464）→ ref_transaction_update 和 ref_transaction_commit，信息是 push。同样先 write_ref_to_lockfile，再 files_log_ref_write，最后 commit_ref 改名。bare 仓库默认不写 reflog，所以 remote.git 里没有 logs 目录（`D1-c-push-recv.log` 第 118–148 行；`D1-a-plain-push.log` 第 222–272 行）。strace 里的顺序：refs/heads/main.lock 建出，写 41 字节，HEAD.lock 建出，main.lock 改名成 main，HEAD.lock 删掉（`D1-b-push.log` 第 242–251 行）。
- R11：report_v2（builtin/receive-pack.c:2523）经 sideband 发回 `unpack ok` 和 `ok refs/heads/main`（`D1-c-push-recv.log` 第 149–150 行）。

我原先的预测：因为对象数小于 100，接收方用 unpack-objects，先放隔离目录，再改引用，回报 `unpack ok` 和 `ok refs/heads/main`。
实测：一致。补充两点：连通性检查是一个独立的 rev-list 子进程，它还会再起 for-each-ref；改 main 时还会取 HEAD.lock，用完删除（`D1-b-push.log` 第 145–203 行和第 242–251 行）。
结论改成：没有需要改的结论；多出的是连通性检查的具体做法。

#### §4.4.5 本端收尾：更新 refs/remotes/origin/main

结论：对方回报成功之后，本地 transport_push 才更新 refs/remotes/origin/main，记下对方现在在哪里。这一步完全在本地，不通知对方。

- transport.c:1518–1522 对每个 ref 调用 transport_update_tracking_ref（transport.c:595）→ update_one_tracking_ref（transport.c:571）→ refs_update_ref，信息是 update by push。调试器里 write_ref_to_lockfile 写的是 refs/remotes/origin/main.lock，新值 b945320，旧值 1fc4a4e，接着 files_log_ref_write 追加一行（`D1-c-push.log` 第 134–149 行）。
- strace：lock 建出，写 41 字节，logs/refs/remotes/origin/main O_APPEND 写 140 字节，改名（`D1-b-push.log` 第 273–279 行）。

#### §4.4.6 这条命令动了什么、没动什么

结论：git push 没有改本地的对象库、index、本地分支；它改的是远端的对象库和分支，以及本地的远端跟踪分支。

| 位置 | 变没变 | 具体 |
|---|---|---|
| 本地对象库、index、HEAD、refs/heads/main | 不变 | 只读 |
| 本地 refs/remotes/origin/main | 变 | 1fc4a4e → b945320，41 字节不变；其 reflog 140 → 280 字节 |
| 远端对象库 | 变 | 新增 4 个松散对象 b9/4532096…、f6/490b8d7…、dc/d15e936…、b8/7e30dfd…，count 7 → 11；objects/pack 仍空 |
| 远端 refs/heads/main | 变 | 1fc4a4e → b945320；没有 logs 目录 |
| 隔离目录 | 临时 | 建出又删除 |

证据：`D1-a-plain-push.log` 第 134–300 行。包没有落成 .pack 文件，因为接收端用了 unpack-objects（`D1-a-plain-push.log` 第 134–272 行）。

### §4.5 用 104 行程序自己做一遍 add 和 commit

结论：按前面看到的格式，用 104 行 Python 只用标准库手工做 add 和 commit：写 4 个对象、重写 index、改 main。git 对结果全部接受：status 为空，fsck 通过，HEAD 的名字和 git 自己提交的一样，4 个对象文件和 git 写的逐字节相同。差别只在 index 少了 TREE 扩展，以及没写 reflog 和 COMMIT_EDITMSG。这说明前面看到的对象格式和写入顺序，已经足够重做出 git 能用的仓库。

起点是复制出来的提交 A 仓库，docs/guide.md 只在工作目录里（`D1-e-mini.log` 第 1–9 行）。程序 05-mini-add-commit.py 做五件事（`D1-e-mini.log` 第 11–26 行）。

第一个片段是写松散对象，对应 §4.2.3：

```python
# 05-mini-add-commit.py:13-28
    raw = b'%s %d\0' % (kind, len(body)) + body
    sha = hashlib.sha1(raw).digest()
    hexname = sha.hex()
    d = f'{GIT}/objects/{hexname[:2]}'
    path = f'{d}/{hexname[2:]}'
    if os.path.exists(path):
        print(f'  已有 {kind.decode()} {hexname}')
        return sha
    os.makedirs(d, exist_ok=True)
    tmp = f'{d}/tmp_obj_mini'
    with open(tmp, 'wb') as f:
        f.write(zlib.compress(raw, 1))          # git 写松散对象用 Z_BEST_SPEED = 1
    os.chmod(tmp, 0o444)
    os.rename(tmp, path)
    print(f'  写入 {kind.decode()} {hexname} ({len(raw)} 字节未压缩头+内容)')
    return sha
```

- 第 13–15 行：头是类型、空格、长度、NUL，整体做 SHA-1，这就是对象名；和 §4.2.3 的 `blob 44` 加 NUL 加内容一致。
- 第 18–20 行：目标已存在就不写，对应 odb_freshen_object 的作用。
- 第 22–26 行：压缩级别 1，只读权限 0444，先写临时文件再 rename。这里用的是 rename，git 用的是 link 加 unlink；结果在目录里看不出区别。压缩级别与 git 一致，所以 4 个对象文件压缩后的字节数和 git 的完全相同：60、53、112、153（`D1-e-mini.log` 第 61–65 行）。

第二个片段是 index 的一条记录，对应 §4.2.2 和 §4.2.5：

```python
# 05-mini-add-commit.py:49-56
        fixed = struct.pack('>10I20sH',
            st.st_ctime_ns // 10**9 & 0xffffffff, st.st_ctime_ns % 10**9,
            st.st_mtime_ns // 10**9 & 0xffffffff, st.st_mtime_ns % 10**9,
            st.st_dev & 0xffffffff, st.st_ino & 0xffffffff, mode, st.st_uid, st.st_gid,
            st.st_size & 0xffffffff, sha, min(len(name), 0xfff))
        entry = fixed + name
        body += entry + b'\0' * (8 - len(entry) % 8)      # 补 1~8 个 NUL, 总长是 8 的倍数
    return body + hashlib.sha1(body).digest()
```

- 第 49–53 行：10 个 32 位整数（ctime 和 mtime 各两个，dev、ino、mode、uid、gid、size）、20 字节对象名、16 位的 flags，其中低 12 位是路径长度。docs/guide.md 的 flags 是 0x000d，即 13（`D1-e-mini.log` 第 71 行）。
- 第 54–55 行：每条记录补 NUL，总长是 8 的倍数。记录 README.md 是 72 字节，其余四条各 80 字节（`D1-e-mini.log` 第 69–78 行）。
- 第 56 行：末尾 20 字节是前面全部内容的 SHA-1。程序写完先写 index.lock 再 rename，与 git 一样（程序第 84–86 行）。

第三个片段是目录对象的一条记录，对应 §4.3.2：

```python
# 05-mini-add-commit.py:70-74
            items[rest] = ('%o' % mode, sha)
    # git 的 tree 排序: 目录当作名字后面带 '/'
    key = lambda n: (n + '/' if items[n][0] == '40000' else n).encode()
    body = b''.join(b'%s %s\0%s' % (items[n][0].encode(), n.encode(), items[n][1]) for n in sorted(items, key=key))
    return write_object(b'tree', body)
```

- 第 73 行的格式串 `%s %s\0%s` 就是 cache-tree.c:438–439 的 `%o %.*s%c` 加 20 字节：mode、空格、名字、NUL、原始对象名。目录的 mode 写成 40000，没有前导 0。
- 子目录在上层的 write_trees 里先于自己写出（程序第 68 行的递归）。运行时先看到 src：`已有 tree 9e24f9d`，然后写 docs（dcd15e9），最后写根（f6490b8）（`D1-e-mini.log` 第 16–22 行）；已有的 src 不重写，和 §4.3.2 里 git 的做法一样。

第四个片段是提交对象和分支，对应 §4.3.3 和 §4.3.4：

```python
# 05-mini-add-commit.py:93-104
print('4) commit')
parent = open(f'{GIT}/refs/heads/main').read().strip()
ts = int(datetime.fromisoformat('2026-11-22T10:01:00+08:00').timestamp())
who = f'lab <lab@example.invalid> {ts} +0800'
text = f'tree {root.hex()}\nparent {parent}\nauthor {who}\ncommitter {who}\n\nB: add guide\n'
commit = write_object(b'commit', text.encode())

print('5) refs/heads/main')
with open(f'{GIT}/refs/heads/main.lock', 'w') as f:
    f.write(commit.hex() + '\n')
os.rename(f'{GIT}/refs/heads/main.lock', f'{GIT}/refs/heads/main')
print(f'  main -> {commit.hex()}  (没写 reflog)')
```

- 第 97 行就是 211 字节的提交文本；程序打印的未压缩大小是 222，等于 211 加头 `commit 211` 和 NUL 共 11 字节（`D1-e-mini.log` 第 24 行）。
- 第 101–103 行：main.lock、一行 41 字节、rename，没有 HEAD.lock，也不写 reflog。

让 git 来判断结果（`D1-e-mini.log` 第 29–65 行）：

![让 git 判断手写程序的结果：status、fsck、HEAD、对象文件比较](pics/05-shot-ex1-mini-result.svg)

从图上看：git status 没有输出；git fsck --strict 退出码 0；HEAD 是 b94532096b793414a890410382c536b0e2365421，缩写是 b945320，与 git 自己提交的名字相同；4 个对象文件与 git 写的逐字节相同。另外 git update-index --refresh、git diff --cached --stat、git diff --stat 都没有输出（`D1-e-mini.log` 第 94–102 行）。

不一致的地方，照实记录（`D1-e-mini.log` 第 66–126 行）：

| 项目 | 小程序 | git 自己 | 原因 |
|---|---|---|---|
| .git/index | 424 字节 | 514 字节 | 小程序没写 TREE 扩展，少 90 字节；424 = 12 + 72 + 80 × 4 + 20，514 比它多 8 字节扩展头和 82 字节内容 |
| logs/HEAD、logs/refs/heads/main | 159 字节（只有 A 一行） | 305 字节 | 小程序没写 reflog；git reflog 只有 A 一条 |
| COMMIT_EDITMSG | 16 字节（A 的内容） | 13 字节 | 小程序不写它 |
| .git/config | 213 字节 | 206 字节 | 只是副本里 origin 路径的长度不同，和实验无关 |

没有 TREE 扩展的后果是：git 下一次提交要重新计算各层目录对象的名字；这些对象已经存在，所以只是多算一遍，不会多写文件。程序没有做的事还有：不检查别的进程是否同时在改 index（没有用 O_EXCL 取锁），不取 HEAD.lock，不处理文件模式、符号链接、换行转换和 .gitignore，不做 fsync（git 在这次实验里也没有）。

## §5 例二：建分支和切分支（git branch、git checkout）

结论：建分支只在引用这一样结构里写两个新文件，不碰对象库、index 和工作目录。切分支要三样结构配合：先用引用把分支名变成提交和两棵树，再用 index 对每个路径做判断，最后改工作目录、写 index、改 HEAD。判断有任何一个路径过不了，整次切换在改动工作目录之前就结束，三样结构和工作目录都不变。

这一例用五次实验，每次都在实验虚拟机里从同一个原版仓库用 `cp -a` 复制出一份全新的副本，先执行一次 `git update-index -q --refresh`（复制会让每个文件的 inode 和 ctime 变化，不刷新的话 Git 会把每个文件的内容都读一遍来比较，干扰观察）。Git 是 2.53.0 的调试构建（`-O0 -g3`）。每个实验做三件事：不挂调试器直接运行，记下前后的文件；用 strace 记系统调用的顺序；挂 gdb 在关键函数上停下来看参数和字段。plain 日志每组跑了两次，我用 diff 比较两次的日志，只有 reflog 里新增那一行的秒数不同（`D2-a-plain-g1-run1.log`、`D2-a-plain-g1-run2.log`、`D2-a-plain-g2-run1.log`、`D2-a-plain-g2-run2.log`）。

| 编号 | 命令 | 开始时的状态 | 结果 | 本章哪一节 |
|---|---|---|---|---|
| T1 | `git branch topic2` | 在 main 上，干净 | 多一个分支，退出码 0，没有输出 | §5.2 |
| T2 | `git checkout feature` | 在 main 上，干净 | 切到 feature，`docs/` 消失，`src/net/` 出现 | §5.3 |
| T3 | `git checkout main` | 在 feature 上，干净 | 切回 main，方向相反 | §5.4 |
| T4 | `git checkout feature` | 在 main 上，`src/main.c` 改了没 add | 被拒绝，退出码 1，什么都没变 | §5.5 |
| T5 | `git checkout feature` | 在 main 上，`README.md` 改了没 add | 切过去，改动留着，多打印一行 `M	README.md` | §5.6 |

另外 §5.7 用了一个补充仓库：在 main 上多提交一个 `lib/` 目录，使 `lib/` 在两个分支上完全相同，用来看「整棵子目录相同」时 Git 少做了什么。

### §5.1 例子：两个分支差在哪

结论：main 指向提交 B，feature 指向提交 C，C 的父提交是 B。两个分支一共 6 个文件路径，其中 3 个两边相同，`src/main.c` 两边内容不同，`docs/guide.md` 只在 main 有，`src/net/socket.c` 只在 feature 有。所以从 main 切到 feature，目录 `docs/` 要消失，目录 `src/net/` 要出现。

提交的关系（`D2-prep.log` 第 4–7 行）：A（1fc4a4e）是第一个提交，B（b945320）在它之上，是 main；C（916bdbc）在 B 之上，是 feature。main 的根目录对象是 f6490b8，feature 的根目录对象是 8064ba4（第 32–44 行）。

6 个文件路径在两边的文件对象名（`D2-prep.log` 第 60–72 行，名字取前 7 位）：

| 路径 | main（提交 B） | feature（提交 C） | 两边关系 | 切到 feature 要做的 |
|---|---|---|---|---|
| `README.md` | b303e74 | b303e74 | 相同 | 不动 |
| `docs/guide.md` | b87e30d | 没有 | 只在 main | 删掉 |
| `src/main.c` | 703de1c | ef65d13 | 内容不同 | 换成 ef65d13 |
| `src/net/socket.c` | 没有 | 21db187 | 只在 feature | 新建 |
| `src/util.c` | 1d32fe6 | 1d32fe6 | 相同 | 不动 |
| `src/util.h` | 6295ab9 | 6295ab9 | 相同 | 不动 |

目录对象（第 14–30 行）：main 的 `docs` 是 dcd15e9，`src` 是 9e24f9d；feature 的 `src` 是 4ae5f50，`src/net` 是 da6def2；feature 没有 `docs`，main 没有 `src/net`。两边的 `src` 目录对象不同（9e24f9d 和 4ae5f50），所以 `src` 下面必须逐项比较。

工作目录在切到 feature 前后（第 92–100 行和第 126–134 行）：

```text
切换前（在 main 上）        切换后（在 feature 上）
.                           .
├── README.md               ├── README.md
├── docs                    └── src
│   └── guide.md                ├── main.c      （内容换成 ef65d13，106 字节）
└── src                         ├── net         （新目录）
    ├── main.c                  │   └── socket.c（新文件，41 字节）
    ├── util.c                  ├── util.c
    └── util.h                  └── util.h
```

这张图里 `README.md`、`src/util.c`、`src/util.h` 三个文件在切换前后是同一个文件，它们的磁盘文件在实验里都没有被写或删，index 里它们的条目内容也没变（§5.3.5、§5.3.6 里有逐项证据）。

这个例子对应 C5·历史必然分叉：两个人（或者同一个人在两个时刻）在 B 之上各做了一步，B 之后的历史就有了两条，两条都要能随时回到。分支就是给每一条起的名字。

### §5.2 git branch：只走引用这一样

结论：`git branch topic2` 只在引用这一样结构里写两个新文件：`.git/refs/heads/topic2`（41 字节）和它的日志 `.git/logs/refs/heads/topic2`（151 字节），写完用改名让分支生效。它没有创建 index.lock，没有读 index，没有写任何对象，HEAD 和工作目录都没动。从调用链看，它读写的个数和仓库里的文件数无关；这一点我只在这个 6 个文件的仓库里实测，没有在大仓库上测。

调用链全貌（T1，在 main 上执行 `git branch topic2`）：

| 步 | 函数（文件:行） | 做什么 | 证据 |
|---|---|---|---|
| 1 | `cmd_branch`（builtin/branch.c:709） | 解析参数，argc=2，argv[1]=topic2；在 builtin/branch.c:1013 调 `create_branch`（branch.c:596） | `D2-c-T1.log` 第 25–35 行 |
| 2 | `create_branch`（branch.c:596） | 参数 name=topic2，start_name=main，force=0，reflog=0 | `D2-c-T1.log` 第 30–31 行 |
| 3 | `validate_new_branchname`（branch.c:471）→ `validate_branchname`（branch.c:373）→ `check_branch_ref`（refs.c:777） | 名字合法，并且 `refs/heads/topic2` 还不存在；已存在就 `die` | `D2-c-T1.log` 第 36–46 行 |
| 4 | `dwim_branch_start`（branch.c:539） | 把起点 `main` 解析成提交名 b945320，展开成 `refs/heads/main` | `D2-c-T1.log` 第 47–52 行 |
| 5 | `ref_store_transaction_begin`（refs.c:1227）、`ref_transaction_update`（refs.c:1399） | 把一次更新记进事务：引用 `refs/heads/topic2`，新值 b945320，旧值全零，说明 `branch: Created from main` | `D2-c-T1.log` 第 53–61 行 |
| 6 | `ref_transaction_commit`（refs.c:2604）→ `ref_transaction_prepare`（refs.c:2533）→ `files_transaction_prepare`（refs/files-backend.c:2903） | 事务状态是 0（`REF_TRANSACTION_OPEN`），先 prepare 再 finish | `D2-c-T1.log` 第 62–73 行 |
| 7 | `lock_ref_for_update`（refs/files-backend.c:2640）→ `lock_raw_ref`（refs/files-backend.c:699）→ `lock_file_timeout`（lockfile.c:104） | 创建 `topic2.lock`，`openat(O_RDWR\|O_CREAT\|O_EXCL)` | `D2-c-T1.log` 第 74–90 行；`D2-b-T1.log` 第 53 行 |
| 8 | `write_ref_to_lockfile`（refs/files-backend.c:1990） | 确认对象存在且是提交；写 40 个字符，再写一个换行 | `D2-c-T1.log` 第 91–98 行；`D2-b-T1.log` 第 54–55 行 |
| 9 | `files_transaction_finish`（refs/files-backend.c:3270）→ `parse_and_write_reflog`（refs/files-backend.c:3090）→ `files_log_ref_write`（refs/files-backend.c:1940） | finish 阶段先写日志：旧值全零，新值 b945320 | `D2-c-T1.log` 第 99–118 行 |
| 10 | `log_ref_setup`（refs/files-backend.c:1844）→ `log_ref_write_fd`（refs/files-backend.c:1918）→ `commit_ref`（refs/files-backend.c:1795）→ `commit_lock_file`（lockfile.c:206） | 创建并写日志文件；把 `topic2.lock` 改名成 `topic2` | `D2-c-T1.log` 第 119–144 行；`D2-b-T1.log` 第 56–58 行 |

![git branch topic2 在 strace 里的完整顺序：读提交、建锁文件、写 40 和 1 字节、写日志 151 字节、改名](pics/05-shot-ex2-t1-strace.svg)

从图上看：只有读提交对象（两次）、锁文件的创建和两次写、日志文件的创建和一次写、一次改名；没有 `.git/index`，没有 `.git/objects` 下的创建。

先看 `create_branch` 里和事务有关的几行：

```c
/* branch.c:628-640 */
	if (forcing)
		msg = xstrfmt("branch: Reset to %s", start_name);
	else
		msg = xstrfmt("branch: Created from %s", start_name);
	transaction = ref_store_transaction_begin(get_main_ref_store(the_repository),
						  0, &err);
	if (!transaction ||
		ref_transaction_update(transaction, ref.buf,
					&oid, forcing ? NULL : null_oid(the_hash_algo),
					NULL, NULL, flags, msg, &err) ||
		ref_transaction_commit(transaction, &err))
		die("%s", err.buf);
	ref_transaction_free(transaction);
```

逐行说明：

1. 摘录之前：615–619 行调 `validate_new_branchname`，它在 branch.c:474 调 `validate_branchname`，后者在 branch.c:382 返回 `refs_ref_exists`（refs.c:466） 的结果；分支已存在而又没有 `--force`，branch.c:478 就 `die`。T1 里分支不存在，`forcing` 保持 0。621 行 `dwim_branch_start` 把 `main` 变成提交名（`D2-c-T1.log` 第 47–49 行）。
2. 628–631 行：`forcing` 是 0，说明文字是 `branch: Created from main`，同一个字符串后来出现在日志里（`D2-c-T1.log` 第 54 行、第 105 行）。
3. 636 行：传给 `ref_transaction_update` 的旧值是 `forcing ? NULL : null_oid(...)`，不带 `--force` 时是全零的对象名。gdb 在 `ref_transaction_update` 停下来时打印 `old_oid=0000…0000`（`D2-c-T1.log` 第 56 行，后面括号里的说明是我写在调试器命令里的）。
4. 638 行：`ref_transaction_commit` 一次完成准备和完成两个阶段。

旧值全零在后端里怎么变成「必须不存在」：`ref_update_expects_existing_old_ref`（refs.c:3375–3382）只有旧值非零时才返回真，`lock_ref_for_update` 在 refs/files-backend.c:2649 用它算出 `mustexist`，T1 里是 0（`D2-c-T1.log` 第 86 行 `lock_raw_ref` 的参数 `mustexist=0`）。`lock_raw_ref` 持锁后读引用，得到 ENOENT，`mustexist` 为 0 就不报错（refs/files-backend.c:831–838）。随后 `check_old_oid`（refs/files-backend.c:2568）比较读到的旧值和事务里的旧值：读到的是全零（gdb 在 `parse_and_write_reflog` 看到 `lock->old_oid` 全零，`D2-c-T1.log` 第 105 行），和事务里的全零相等，refs/files-backend.c:2577 成立，返回 0。如果 `topic2` 已经存在，两个值不等，走到 2601–2605 行，报 `cannot lock ref ...: reference already exists`。这条错误路径是读源码得出的，T1 没有走到，我没有直接看到这条信息。

锁文件是 `lock_raw_ref` 在 refs/files-backend.c:786 创建的。调试器里 `lock_file_timeout` 的参数是 path=`.git/refs/heads/topic2`，flags=2（`LOCK_NO_DEREF`），timeout_ms=100，mode=438（八进制 0666）（`D2-c-T1.log` 第 83 行）。strace 里对应的系统调用是 `openat(".git/refs/heads/topic2.lock", O_RDWR|O_CREAT|O_EXCL|O_CLOEXEC)`（`D2-b-T1.log` 第 53 行）。锁文件的作用、被打断时留下什么，见 §3.7，这里不重复。

分支文件的内容由 `write_ref_to_lockfile` 写：

```c
/* refs/files-backend.c:2019-2023 */
	fd = get_lock_file_fd(&lock->lk);
	if (write_in_full(fd, oid_to_hex(oid), refs->base.repo->hash_algo->hexsz) < 0 ||
	    write_in_full(fd, &term, 1) < 0 ||
	    fsync_component(FSYNC_COMPONENT_REFERENCE, get_lock_file_fd(&lock->lk)) < 0 ||
	    close_ref_gently(lock) < 0) {
```

这段之前，refs/files-backend.c:2001 用 `parse_object`（object.c:372）确认对象存在，2010 行确认这个对象是提交（`is_branch` 为真时），不是提交就拒绝写，所以分支文件里只会是提交的名字。gdb 在函数入口看到 oid=b94532096b79…，hexsz=40（`D2-c-T1.log` 第 92 行）。strace 里是两次 `write`：40 字节，再 1 字节（`D2-b-T1.log` 第 54–55 行），合起来 41 字节：40 个十六进制字符加一个换行。第 2022 行会调 `fsync_component`（write-or-die.c:78），但 `D2-b-T1.log` 的清单里没有 fsync 一类的调用。

日志文件是 `files_transaction_finish` 先写的，写完才改名。日志的一行由 `log_ref_write_fd`（refs/files-backend.c:1918–1933）拼出：旧名字、新名字、提交者信息，有说明文字时再加一个制表符和说明，最后换行。T1 的这一行是 151 字节（`D2-b-T1.log` 第 57 行）：82 字节是两个 40 位名字加两个空格，`lab <lab@example.invalid>` 25 字节，空格、时间戳 10 位、空格、`+0800` 共 17 字节，制表符 1 字节，`branch: Created from main` 25 字节，换行 1 字节。82 + 25 + 17 + 1 + 25 + 1 = 151。旧名字是全零（`D2-a-plain-g1-run1.log` 第 77 行）。这个日志文件原来不存在，`log_ref_setup`（refs/files-backend.c:1844）在 1858 行因为 `should_autocreate_reflog`（refs.c:1071） 对 `refs/heads/*` 为真，用 `O_CREAT` 创建它（`D2-c-T1.log` 第 119 行，`D2-b-T1.log` 第 56 行）。

最后 `commit_ref` 调 `commit_lock_file`（lockfile.c:206），后者把 `topic2.lock` 改名成 `topic2`（`D2-b-T1.log` 第 58 行）。改名之前别的进程读 `refs/heads/topic2` 得到的是「不存在」，改名之后得到的是完整的 41 字节，没有写了一半的状态。这对应 C9·随时会被打断：写在临时文件里，最后一步改名。

![git branch topic2 之后：.git 里只多两个文件，index 没变，对象数 17 到 17](pics/05-shot-ex2-t1-after.svg)

从图上看：`diff -rq` 只列出两个 `Only in`（`D2-a-plain-g1-run1.log` 第 68–70 行）；`topic2` 文件是 41 字节、内容和 main 的相同（第 74–76 行）；日志文件 1 行（第 66 行）；对象库前后都是 `loose=17 packs=0`（第 22 行和第 55 行）；HEAD 仍是 `ref: refs/heads/main`（第 37 行）。`.git/logs/HEAD` 仍是 5 行（第 63 行），所以建分支不往 HEAD 的日志里写。

第三篇 §5.1 里「建分支前后对象数都是 9」是用提交、目录、文件对象的个数推算出来的，不是前后各记一次。这里的 `D2-a-plain-g1-run1.log` 第 22 行和第 55 行前后各记了一次，直接看到 17 到 17。

这一条命令读的只有一个提交对象（`D2-b-T1.log` 第 46、47 行，两次打开同一个 b945320），写的是两个几十到一百多字节的文件，个数和仓库里有多少文件无关。strace 下从第一次读提交到改名隔 2683 微秒（`D2-b-T1.log` 第 63 行是 8891，第 70 行是 11574），只能说明量级，我没有在不开 strace 时测 T1。这对应 C5·历史必然分叉：分叉的代价只是多一个名字，分支两边以后各自往前走，原来的提交不动。

我事先的预测是：`cmd_branch` → `create_branch` → 引用事务写分支文件和它的日志，不碰对象库、index、工作目录。实测一致。

### §5.3 git checkout feature：三样结构怎么配合

结论：`git checkout feature` 在代码里按顺序做六件事：用引用把名字 `feature` 变成提交和两棵树（§5.3.2）；用 index 上锁、读入、刷新，并配好遍历的选项（§5.3.3）；同时走两棵树并对每个条目找到 index 里对应的那一项（§5.3.4）；对每个路径判断怎么处理（§5.3.5）；改工作目录，先删后写（§5.3.6）；写 index，最后才改 HEAD（§5.3.7）。这六步的次序和第三篇 §6.1 用 strace 看到的 13 步一致，这里补上了每一步在哪个函数里、判断依据是什么。

#### §5.3.1 调用链全貌

结论：从 `cmd_checkout`（builtin/checkout.c:1988） 到 HEAD 改名完成，一共 16 组调用。前 7 组只读，只创建一个 `index.lock`；第 8 到 11 组改工作目录；第 12 到 13 组写 index；第 14 到 16 组改引用并打印结果。

| 步 | 函数（文件:行） | 做什么 | 证据 |
|---|---|---|---|
| 1 | `cmd_checkout`（builtin/checkout.c:1988）→ `checkout_main`（builtin/checkout.c:1768） | 填 `struct checkout_opts` 里 checkout 专有的选项，在 2034 行调 `checkout_main`；后者读配置、解析参数 | `D2-c-T2a.log` 第 26–36 行 |
| 2 | `parse_branchname_arg`（builtin/checkout.c:1328）→ `setup_new_branch_info_and_source_tree`（builtin/checkout.c:1259）→ `setup_branch_path`（builtin/checkout.c:747） | 把参数 `feature` 当分支名，读 `refs/heads/feature` 得到 916bdbc，取提交，再取它的树 | `D2-c-T2a.log` 第 37–47 行 |
| 3 | `checkout_branch`（builtin/checkout.c:1590）→ `switch_branches`（builtin/checkout.c:1173） | 读 HEAD，得到当前分支 main 和提交 b945320；`do_merge` 为 1，在 1219 行调 `merge_working_tree`（builtin/checkout.c:789） | `D2-c-T2a.log` 第 48–62 行 |
| 4 | `merge_working_tree`（builtin/checkout.c:789） | 创建 `index.lock`；读 index；`refresh_index`（read-cache.c:1478） 对每个路径 lstat；检查没有 unmerged 项 | `D2-c-T2b.log` 第 34–42 行；`D2-b-T2.log` 第 61–69 行 |
| 5 | `init_topts`（builtin/checkout.c:769） | 填 `struct unpack_trees_options`：两树合并，要更新工作目录，`fn` 是 `twoway_merge`（unpack-trees.c:2910） | `D2-c-T2a.log` 第 70–81 行 |
| 6 | `unpack_trees`（unpack-trees.c:1883）→ `traverse_trees`（tree-walk.c:434） | 建新 index 的内存结构；同时走两棵树；每个条目调 `unpack_callback`（unpack-trees.c:1501） | `D2-c-T2a.log` 第 71–96 行 |
| 7 | `unpack_callback`（unpack-trees.c:1501）→ `unpack_single_entry`（unpack-trees.c:1163）→ `call_unpack_fn`（unpack-trees.c:604）→ `twoway_merge`（unpack-trees.c:2910） | 9 个条目里 3 个是目录，只递归；6 个文件各调一次 `twoway_merge`，结果记进内存里的新 index | `D2-c-T2a.log` 第 97–187 行 |
| 8 | `check_updates`（unpack-trees.c:424） | 看标记：1 项带删除标记，2 项带更新标记（其中 1 项同时是新增），其余不动 | `D2-c-T2b.log` 第 43–50 行 |
| 9 | `unlink_entry`（entry.c:595）→ `remove_scheduled_dirs`（symlinks.c:332） | 删 `docs/guide.md`，再删变空的 `docs` | `D2-c-T2b.log` 第 56–68 行；`D2-b-T2.log` 第 84–85 行 |
| 10 | `checkout_entry_ca`（entry.c:482）→ `create_directories`（entry.c:19）→ `write_entry`（entry.c:285） | 对两个带 `UPDATE` 标记的路径：已存在的先 unlink，缺的目录先 mkdir，再新建并写入 | `D2-c-T2b.log` 第 69–115 行；`D2-b-T2.log` 第 88–101 行 |
| 11 | `update_ce_after_write`（entry.c:272） | 把刚写出的文件的大小、时间、inode 抄进 index 条目 | `D2-c-T2b.log` 第 90–93 行 |
| 12 | 回到 `unpack_trees`（unpack-trees.c:2074–2095）；`merge_working_tree`（builtin/checkout.c:940） | 两次 `cache_tree_update`（cache-tree.c:474）；新 index 替换旧的 | `D2-c-T2b.log` 第 116–129 行 |
| 13 | `write_locked_index`（read-cache.c:3321） | 把新 index 写进 `index.lock`（493 字节加 20 字节校验和），改名成 `index` | `D2-c-T2b.log` 第 130–142 行；`D2-b-T2.log` 第 102–104 行 |
| 14 | `show_local_changes`（builtin/checkout.c:672） | 列出切换后仍有改动的路径；T2 里没有 | `D2-c-T2a.log` 第 194–212 行 |
| 15 | `update_refs_for_switch`（builtin/checkout.c:963）→ `refs_update_symref`（refs.c:2383） | 建 `HEAD.lock`，写 `ref: refs/heads/feature`，往 `logs/HEAD` 追加一行，改名成 `HEAD` | `D2-c-T2b.log` 第 144–190 行；`D2-b-T2.log` 第 107–114 行 |
| 16 | `update_refs_for_switch` 的 1050 行；`remove_branch_state`（branch.c:840） | 打印 `Switched to branch 'feature'`；清理合并遗留的文件和引用，这次一个都不存在 | `D2-b-T2.log` 第 115–140 行 |

第 16 步之后还有 `post_checkout_hook`（builtin/checkout.c:1231）。实验仓库里没有装 hook，strace 里只有一个进程（`D2-b-T2.log` 第 26 行），所以 hook 的路径我没有观察。

![git checkout feature 的调用链：引用、index、两棵树、判断、工作目录、写 index、改 HEAD](pics/05-ex2-flow.svg)

从图上能读出：

1. 横向是时间顺序：先引用（名字到提交到两棵树），再 index（上锁、读入、刷新），再遍历两棵树并逐路径判断，再改工作目录，最后写 index、改 HEAD。
2. 遍历结束之前，工作目录里的文件一个都没动，被创建的只有 `index.lock`。判断的结果先记在内存里的新 index 中，每个条目带一个标记（删除、更新、不动）。
3. 工作目录的改动都在 `check_updates` 里，它在写 index 之前运行。
4. HEAD 是最后一个被写的结构。判断阶段只要有一个路径被拒绝，调用链就在 `unpack_trees` 里提前返回，不经过 `check_updates`、`write_locked_index` 和 `update_refs_for_switch`（§5.5）。

![git checkout feature 在 strace 里的读写顺序，从读提交到 HEAD.lock 改名](pics/05-shot-ex2-t2-order.svg)

从图上看：第 4 行是 `index.lock` 的创建，早于第 5 到 10 行的六个目录对象；删除在第 11–13 行，新建 `src/main.c` 在第 14 行，读文件对象 ef65d13 在第 15 行，也就是创建文件在读内容之前（原因见 §5.3.6）；`index.lock` 改名在第 23 行，`HEAD.lock` 在第 24 行才创建，HEAD 改名在第 28 行（`D2-b-T2.log` 第 143–170 行）。

#### §5.3.2 第一步用引用：把名字变成提交，再变成两棵树

结论：这一步用引用和对象库，不碰 index。名字 `feature` 经过 `refs/heads/feature` 变成提交 916bdbc；HEAD 经过 `refs/heads/main` 变成提交 b945320；两个提交各自带一个根目录对象，就是后面要同时走的两棵树。

`checkout_main`（builtin/checkout.c:1768）在 1896 行调 `parse_branchname_arg`（builtin/checkout.c:1328），后者在 1461 行调 `setup_new_branch_info_and_source_tree`：

```c
/* builtin/checkout.c:1269-1289 */
	new_branch_info->name = !strcmp(arg, "@") ? xstrdup("HEAD") :
						    xstrdup(arg);
	setup_branch_path(new_branch_info);

	if (!check_refname_format(new_branch_info->path, 0) &&
	    !refs_read_ref(get_main_ref_store(the_repository), new_branch_info->path, &branch_rev))
		oidcpy(rev, &branch_rev);
...
	new_branch_info->commit = lookup_commit_reference_gently(the_repository, rev, 1);
	if (!new_branch_info->commit) {
		/* not a commit */
		*source_tree = repo_parse_tree_indirect(the_repository, rev);
		if (!*source_tree)
			die(_("unable to read tree (%s)"), oid_to_hex(rev));
	} else {
		parse_commit_or_die(new_branch_info->commit);
		*source_tree = repo_get_commit_tree(the_repository,
						    new_branch_info->commit);
```

逐行说明：

1. 1269–1271 行：`new_branch_info->name` 记下参数 `feature`；`setup_branch_path`（builtin/checkout.c:747）在 755 行调 `repo_dwim_ref`（refs.c:810）按名字查引用，在 764–766 行把 `path` 拼成 `refs/heads/feature`。
2. 1273–1275 行：名字格式合法就用 `refs_read_ref`（refs.c:461）读这个分支文件，得到的提交名存进 `rev`。strace 里对 `.git/refs/heads/feature` 有三次 `openat`（`D2-b-T2.log` 第 39–41 行），先于任何对象文件；三次各来自哪一行，我没有逐个对应。
3. 1280 行：`lookup_commit_reference_gently`（commit.c:43）取提交。gdb 看到 oid=916bdbc590e2…（`D2-c-T2a.log` 第 44–47 行）；strace 里这个提交对象被打开两次（`D2-b-T2.log` 第 47–48 行）。第三篇 §6.1 也看到目标提交被打开两次，原因没有验证，这里同样没有验证。
4. 1287–1289 行：解析提交，取出它的根目录对象，存进 `opts->source_tree`。

这一步结束后 gdb 在 `checkout_branch`（builtin/checkout.c:1590）入口打印的 `struct branch_info`（builtin/checkout.c:116）是：name=feature，path=refs/heads/feature，refname=refs/heads/feature，commit=916bdbc…（`D2-c-T2a.log` 第 49 行）。同一处打印的选项：merge=0，force=0，discard_changes=0，quiet=0，show_progress=0，overwrite_ignore=1，没有新分支名，没有路径参数（第 50 行）。`merge` 的初值是 -1（builtin/checkout.c:111），`checkout_main` 在 1816–1817 行把它改成 `conflict_style >= 0` 的结果，没有给 `--merge` 或 `--conflict` 时是 0。

下一步 `switch_branches`（builtin/checkout.c:1173）读 HEAD，得到「现在在哪个分支」。它在 1185–1188 行用 `refs_resolve_refdup`（refs.c:433） 解析 HEAD，得到引用名和提交名；gdb 看到 old_branch_info 是 name=main，path=refs/heads/main，commit=b945320（`D2-c-T2a.log` 第 59–61 行、第 64 行）。HEAD 不是符号引用时（1189–1190 行）`path` 会被清掉，那是分离头指针的情形（第三篇 §5.3），这次没有走到。1218–1224 行：`do_merge` 为 1，调 `merge_working_tree`；它返回非零（被拒绝）就直接返回，1229 行的 `update_refs_for_switch` 不会被调用，这一点在 §5.5 用到。反过来说，`update_refs_for_switch` 在 `merge_working_tree` 成功之后才调用，改 HEAD 一定在改工作目录之后。

#### §5.3.3 第二步用 index：上锁、读入、刷新，再配好 unpack_trees 的选项

结论：`merge_working_tree`（builtin/checkout.c:789）一开头就创建 `index.lock`，早于读 index、早于读任何目录对象，也早于任何对工作目录的改动；随后读入 index，用 `refresh_index` 逐个 lstat 把没变的条目标成 up to date，最后用 `init_topts` 填好 `unpack_trees` 的选项。

我原先的预测：index.lock 在写 index 之前才创建。
实测：`index.lock` 在 `merge_working_tree` 的第一条语句里创建（builtin/checkout.c:798），strace 里它是第 32 个保留调用，读 `.git/index` 和读目录对象都在它之后（`D2-b-T2.log` 第 61–62 行、第 70–71 行；gdb 的调用栈见 `D2-c-T2b.log` 第 34–42 行）。
结论改成：index 的锁在整个切换开始处拿到，一直持有到 `write_locked_index` 把它改名成 `index`（或者进程退出时被删掉，见 §5.5）。第三篇 §6.1 已经在 strace 里看到 `index.lock` 早于目录对象，这里补上它是哪一行创建的。

```c
/* builtin/checkout.c:798-859 */
	repo_hold_locked_index(the_repository, &lock_file, LOCK_DIE_ON_ERROR);
	if (repo_read_index_preload(the_repository, NULL, 0) < 0)
		return error(_("index file corrupt"));
...
		refresh_index(the_repository->index, REFRESH_QUIET, NULL, NULL, NULL);

		if (unmerged_index(the_repository->index)) {
			error(_("you need to resolve your current index first"));
			return 1;
		}

		/* 2-way merge to the new branch */
		init_topts(&topts, opts->merge, opts->show_progress,
			   opts->overwrite_ignore, old_branch_info->commit);
...
		ret = unpack_trees(2, trees, &topts);
```

逐行说明：

1. 798 行：`repo_hold_locked_index`（repository.c:451）创建 `.git/index.lock`。gdb 看到 `lock_file_timeout`（lockfile.c:104）的参数是 path=`.git/index`，flags=1（`LOCK_DIE_ON_ERROR`），timeout_ms=0（`D2-c-T2b.log` 第 35 行）。lockfile.c:100–103 的注释写：`timeout_ms` 为 0 时只试一次，大于 0 时按退避重试至少这么多毫秒。所以 index 的锁只试一次；§5.2 里引用的锁是 100 毫秒。
2. 799 行：`repo_read_index_preload`（preload-index.c:181）读入 index，结果放在 `the_repository->index`。T2 里这个 index 有 5 项（`D2-c-T2a.log` 第 77 行 `cache_nr=5`）。
3. 827 行：`refresh_index`（read-cache.c:1478）。strace 里是对 7 个路径的 `lstat`：`README.md`、`docs`、`docs/guide.md`、`src`、`src/main.c`、`src/util.c`、`src/util.h`（`D2-b-T2.log` 第 63–69 行）。lstat 只取大小和时间，不读文件内容，和 index 里存的比；一致就给条目置 `CE_UPTODATE`。gdb 在第一次 `twoway_merge` 里看到 index 条目 README.md 的 flags=0x40000，就是这个标志（`D2-c-T2a.log` 第 106 行）。比较的规则见第三篇 §3.3。这一步对应 C8·文件上万操作频繁：判断「这个文件改过没有」靠 lstat，不读内容。
4. 829–832 行：有 unmerged 项就报错返回。T2 没有。
5. 835 行：`init_topts` 填选项。
6. 845–857 行：`repo_parse_tree_indirect`（tree.c:215） 读当前提交的根目录对象，`repo_parse_tree`（tree.h:26） 读目标提交的根目录对象，各用 `init_tree_desc`（tree-walk.c:65） 放进 `trees[0]` 和 `trees[1]`。strace 里是先 f6490b8（main 的根）后 8064ba4（feature 的根）（`D2-b-T2.log` 第 70–71 行）。gdb 里 `trees[0]` 是 f6490b8，`trees[1]` 是 8064ba4（`D2-c-T2a.log` 第 81 行），树的字节数分别是 98 和 67（第 78 行）。
7. 859 行：`unpack_trees(2, trees, &topts)`，进入 §5.3.4。

`init_topts`（builtin/checkout.c:769）配的选项：

```c
/* builtin/checkout.c:773-786 */
	memset(topts, 0, sizeof(*topts));
	topts->head_idx = -1;
	topts->src_index = the_repository->index;
	topts->dst_index = the_repository->index;

	setup_unpack_trees_porcelain(topts, "checkout");

	topts->initial_checkout = is_index_unborn(the_repository->index);
	topts->update = 1;
	topts->merge = 1;
	topts->quiet = merge && old_commit;
	topts->verbose_update = show_progress;
	topts->fn = twoway_merge;
	topts->preserve_ignored = !overwrite_ignore;
```

`init_topts` 是一串赋值，没有分支。每个选项为什么是这个值，以及 gdb 在 `unpack_trees` 入口看到的实际值（`D2-c-T2a.log` 第 70–79 行）：

| 选项 | 值 | 为什么 |
|---|---|---|
| `head_idx` | -1 | `unpack_single_entry`（unpack-trees.c:1222–1227）按它给树里的临时条目定 stage；值为 -1 时两棵树的临时条目都是 stage 3，gdb 里它们的 flags 都是 0x3000（`D2-c-T2a.log` 第 107–108 行）。`head_idx` 的其他用途我没有查 |
| `src_index`、`dst_index` | 同一个对象（日志里 `same object: 1`） | 读哪个 index，结果就写回哪个 index |
| `fn` | `twoway_merge` | 对每个路径调的判断函数，§5.3.5 |
| `update` | 1 | 要改工作目录；`check_updates` 看到 `update` 为 0 时，只把带删除标记的条目从内存 index 里丢掉就返回（unpack-trees.c:441–445） |
| `merge` | 1 | 同时看 index：`unpack_callback` 在 1516 行 `if (o->merge)` 才去找对应的 index 条目 |
| `initial_checkout` | 0 | `is_index_unborn`（read-cache.c:2419）为假：index 里有条目，不是刚 clone 出来的空 index |
| `quiet` | 0 | `merge && old_commit`：`merge` 参数是 0（`D2-c-T2a.log` 第 70 行），所以不是静默的，被拒绝时会打印 |
| `preserve_ignored` | 0 | `!overwrite_ignore`，而 `overwrite_ignore` 是 1 |
| `internal.show_all_errors` | 1 | `setup_unpack_trees_porcelain`（unpack-trees.c:119）在 204 行置 1；出错的路径先收集，遍历完再一起打印（§5.5） |

#### §5.3.4 第三步同时走两棵树：traverse_trees 和 unpack_callback

结论：`traverse_trees` 把两棵树按名字顺序一起往前走，对每个名字调一次 `unpack_callback`。T2 里 `traverse_trees` 共进入 4 次（根、`docs`、`src`、`src/net`），`unpack_callback` 共调 9 次，其中 3 次是目录，目录只用来决定要不要往下进，不会走到逐路径的判断函数；6 次是文件，各调一次 `twoway_merge`。遍历期间对象库里只读了 4 个目录对象，一个文件对象也没读。

`unpack_trees`（unpack-trees.c:1883）把回调函数挂在 `struct traverse_info` 上，再调 `traverse_trees`：

```c
/* unpack-trees.c:1985-2014 */
		setup_traverse_info(&info, prefix);
		info.fn = unpack_callback;
		info.data = o;
		info.show_all_errors = o->internal.show_all_errors;
...
		trace_performance_enter();
		trace2_region_enter("unpack_trees", "traverse_trees", the_repository);
		ret = traverse_trees(o->src_index, len, t, &info);
		trace2_region_leave("unpack_trees", "traverse_trees", the_repository);
		trace_performance_leave("traverse_trees");
		if (ret < 0)
			goto return_failed;
```

`traverse_trees`（tree-walk.c:434）的循环里，每一轮在两棵树当前位置里取名字最小的那个，算出两个位掩码，然后调回调：

```c
/* tree-walk.c:534-545 */
		interesting = prune_traversal(istate, e, info, &base, interesting);
		if (interesting < 0)
			break;
		if (interesting) {
			trees_used = info->fn(n, mask, dirmask, entry, info);
			if (trees_used < 0) {
				ret = trees_used;
				if (!info->show_all_errors)
					break;
			}
			mask &= trees_used;
		}
```

1. `mask` 的第 i 位为 1，表示第 i 棵树有这个名字；`dirmask` 的第 i 位为 1，表示它在第 i 棵树里是目录（tree-walk.c:522–531）。
2. 538 行调 `info->fn`，也就是 `unpack_callback`。返回负数时，`info->show_all_errors` 为真就不 `break`（541–542 行），遍历继续。§5.5 的拒绝就靠这一点。
3. 第 0 棵树是当前提交 main，第 1 棵是目标 feature，所以 mask=1 表示「只在 main 有」，mask=2 表示「只在 feature 有」。

9 次 `unpack_callback` 的实际顺序（`D2-c-T2a.log`）：

| 次 | 名字 | mask | dirmask | 接着发生什么 | 日志行 |
|---|---|---|---|---|---|
| 1 | `README.md` | 3 | 0 | 调 `twoway_merge` | 97–118 |
| 2 | `docs` | 1 | 1 | 目录，进入 `docs`（`traverse_trees` 第 2 次） | 119–130 |
| 3 | `docs/guide.md` | 1 | 0 | 调 `twoway_merge` | 131–139 |
| 4 | `src` | 3 | 3 | 目录，进入 `src`（第 3 次） | 140–145 |
| 5 | `src/main.c` | 3 | 0 | 调 `twoway_merge` | 146–154 |
| 6 | `src/net` | 2 | 2 | 目录，进入 `src/net`（第 4 次） | 155–160 |
| 7 | `src/net/socket.c` | 2 | 0 | 调 `twoway_merge` | 161–169 |
| 8 | `src/util.c` | 3 | 0 | 调 `twoway_merge` | 170–178 |
| 9 | `src/util.h` | 3 | 0 | 调 `twoway_merge` | 179–187 |

`unpack_callback`（unpack-trees.c:1501）对每个名字先在 index 里找同名的条目放进 `src[0]`（`find_cache_entry`，unpack-trees.c:1367，1524 行），再调 `unpack_single_entry`（unpack-trees.c:1163）把两棵树里的条目造成临时的 `struct cache_entry`（`create_ce_entry`，unpack-trees.c:1066）放进 `src[1]` 和 `src[2]`，gdb 里它们的 flags 是 0x3000（`D2-c-T2a.log` 第 107–108 行）。目录在 `unpack_single_entry` 里就返回了：

```c
/* unpack-trees.c:1176-1182 */
	if (mask == dirmask && !src[0]) {
		/*
		 * If we're not in a sparse index, we can't unpack a directory
		 * without recursing into it, so we return.
		 */
		if (!o->src_index->sparse_index)
			return 0;
```

目录条目的 mask 等于 dirmask，index 里又没有叫 `docs`、`src` 的条目（index 里只有文件路径），所以 1176 行成立；不是稀疏 index 就在 1182 行返回 0，不调判断函数。回到 `unpack_callback`，1592 行调 `traverse_trees_recursive`（unpack-trees.c:866），它在 945 行再调一次 `traverse_trees`，gdb 的调用栈上能看到这层关系（`D2-c-T2a.log` 第 124–128 行）。

读对象库的顺序和这个遍历一致。两个根目录对象在 `merge_working_tree` 里已经读了；`docs` 的目录对象 dcd15e9 在进入 `docs` 时读，`src` 的两个目录对象 9e24f9d、4ae5f50 在进入 `src` 时读，`src/net` 的 da6def2 在进入 `src/net` 时读（`D2-b-T2.log` 第 73、78、79、80 行）。整个遍历期间没有任何文件对象被打开：被打开的文件对象只有 ef65d13 和 21db187，都在写工作目录时（第 93、100 行）。`README.md`、`src/util.c`、`src/util.h` 的文件对象在整次命令里一次都没有被打开。这对应 C1·相邻版本大多相同：两边相同的文件，不读内容，也不写。

#### §5.3.5 第四步逐个路径判断：twoway_merge

结论：6 个文件路径各调一次 `twoway_merge`，它看三样东西：index 里的条目（`current`）、当前提交里的条目（`oldtree`）、目标提交里的条目（`newtree`），按相等关系选一个结果函数。本例用到 `keep_entry`（unpack-trees.c:2694）（3 个）、`deleted_entry`（unpack-trees.c:2674）（1 个）、`merged_entry`（unpack-trees.c:2558）（2 个，其中一个没有 index 条目）。这些分支就是第三篇 §6.3 里 `git read-tree -m` 规则表的各行。

`twoway_merge`（unpack-trees.c:2910）里和 index 有条目的路径相关的分支：

```c
/* unpack-trees.c:2926-2950 */
	if (current) {
		if (current->ce_flags & CE_CONFLICTED) {
			if (same(oldtree, newtree) || o->reset) {
				if (!newtree)
					return deleted_entry(current, current, o);
				else
					return merged_entry(newtree, current, o);
			}
			return reject_merge(current, o);
		} else if ((!oldtree && !newtree) || /* 4 and 5 */
			 (!oldtree && newtree &&
			  same(current, newtree)) || /* 6 and 7 */
			 (oldtree && newtree &&
			  same(oldtree, newtree)) || /* 14 and 15 */
			 (oldtree && newtree &&
			  !same(oldtree, newtree) && /* 18 and 19 */
			  same(current, newtree))) {
			return keep_entry(current, o);
		} else if (oldtree && !newtree && same(current, oldtree)) {
			/* 10 or 11 */
			return deleted_entry(oldtree, current, o);
		} else if (oldtree && newtree &&
			 same(current, oldtree) && !same(current, newtree)) {
			/* 20 or 21 */
			return merged_entry(newtree, current, o);
```

index 里没有条目的路径走另一组分支：

```c
/* unpack-trees.c:2973-2984 */
	else if (newtree) {
		if (oldtree && !o->initial_checkout) {
			/*
			 * deletion of the path was staged;
			 */
			if (same(oldtree, newtree))
				return 1;
			return reject_merge(oldtree, o);
		}
		return merged_entry(newtree, current, o);
	}
	return deleted_entry(oldtree, current, o);
```

对应 2973–2984 行：`newtree` 存在时，如果 `oldtree` 也存在而且不是初次检出，两个提交相同就返回 1（保持「已暂存的删除」），不同就拒绝（手册第 3 行）；否则调 `merged_entry`（手册第 1 行）。两个都没有时调 `deleted_entry`（2984 行，手册第 2 行）。

分支的来源：`twoway_merge` 上面的注释（unpack-trees.c:2901–2909）只写了一句「carry forward」的规则并指向手册 `Documentation/git-read-tree.adoc`。规则表本身在那份手册的 172–211 行，第三篇 §6.3 引过它。代码里只在条件旁边用注释标出表的行号：`4 and 5`、`6 and 7`、`14 and 15`、`18 and 19`、`10 or 11`、`20 or 21`（2935–2949 行）。手册里的 H 是代码里的 `oldtree`，M 是 `newtree`，I 是 `current`。`same()`（unpack-trees.c:2203）比较的是文件类型加权限（`ce_mode`）和对象名。

T2 里 6 个路径（`D2-c-T2a.log`；每个路径的三个条目的 mode 都是 100644）：

| 路径 | index 条目 | 当前提交 | 目标提交 | 结果函数（手册行） | 日志行 |
|---|---|---|---|---|---|
| `README.md` | b303e74 | b303e74 | b303e74 | `keep_entry`（14/15） | 105–118 |
| `docs/guide.md` | b87e30d | b87e30d | 没有 | `deleted_entry`（10） | 134–139 |
| `src/main.c` | 703de1c | 703de1c | ef65d13 | `merged_entry`（20） | 149–154 |
| `src/net/socket.c` | 没有 | 没有 | 21db187 | `merged_entry`，旧条目为空（1） | 164–169 |
| `src/util.c` | 1d32fe6 | 1d32fe6 | 1d32fe6 | `keep_entry`（14/15） | 173–178 |
| `src/util.h` | 6295ab9 | 6295ab9 | 6295ab9 | `keep_entry`（14/15） | 182–187 |

![T2 里 docs/guide.md 和 src/main.c 两个路径在 gdb 里的三个条目和走到的函数](pics/05-shot-ex2-t2-twoway.svg)

从图上看：`docs/guide.md` 的新树一栏是 NULL，走 `deleted_entry`；`src/main.c` 的三个对象名是 703de1c、703de1c、ef65d13，`same(cur,old)=1`、`same(old,new)=0`，走 `merged_entry`（`D2-c-T2a.log` 第 134–154 行）。

![T2 的六个路径：三个对象名一比，落到哪个结果函数，index 条目之后带什么标记](pics/05-ex2-paths.svg)

从图上能读出：

1. 每个路径只有三个输入：index 条目、当前提交的条目、目标提交的条目；三个对象名相同的路径（`README.md`、`src/util.c`、`src/util.h`）走 `keep_entry`。
2. 目标里没有而 index 等于当前提交的路径（`docs/guide.md`）走 `deleted_entry`，新 index 里它带「删除」标记。
3. 目标和当前提交不同、index 等于当前提交的路径（`src/main.c`）走 `merged_entry`，带「更新」标记；index 里原来没有的路径（`src/net/socket.c`）也走 `merged_entry`，带「更新」和「新增」两个标记。
4. 结果不是立刻去改磁盘，而是先记在内存里的新 index 上；磁盘要等到 §5.3.6 的 `check_updates`。

这三个结果函数各做什么：

1. `keep_entry`（unpack-trees.c:2694）调 `add_entry`（unpack-trees.c:230），把 index 里现有的条目原样复制一份加进新 index，标记不变。所以这些路径在新 index 里保留着原来的大小和时间（C8·文件上万操作频繁：不用再 lstat 一遍）。gdb 打印的 flags 是 0x40000，即 `CE_UPTODATE`（`D2-c-T2a.log` 第 106 行）。
2. `deleted_entry`（unpack-trees.c:2674）先在 2687 行调 `verify_uptodate`（unpack-trees.c:2268）确认这个文件没有本地修改，再用 `add_entry(o, ce, CE_REMOVE, 0)` 记下删除；`do_add_entry`（unpack-trees.c:217）在 222–223 行遇到 `CE_REMOVE` 就同时置 `CE_WT_REMOVE`，表示磁盘上的文件也要删。gdb 在 `check_updates` 入口看到 `docs/guide.md` 的 flags=0x423000，标注 `REMOVE WT_REMOVE`（`D2-c-T2b.log` 第 46 行）。
3. `merged_entry`（unpack-trees.c:2558）用目标条目的副本；旧条目为空时（2565 行）先 `verify_absent`（unpack-trees.c:2533）确认工作目录里没有同名的没跟踪文件，并置 `CE_ADDED`；旧条目存在时在 2608 行调 `verify_uptodate`。最后在 2638 行加进新 index，带 `CE_UPDATE`。gdb 里 `src/main.c` 的 flags=0x10000（`UPDATE`），`src/net/socket.c` 的 flags=0x2090000（`UPDATE ADDED`）（`D2-c-T2b.log` 第 47–48 行）。

这个表和第三篇 §6.3 的规则表的关系：本例走到的是第 14/15、10、20、1 行，没有走到第 2、3、4–9、11–13、16–19 行，这些行没有用例触发，我没有在代码里单独验证它们。第 21 行在 §5.5 走到。表里的「clean」不是在 `twoway_merge` 里判断的，而是它调用的 `verify_uptodate` 判断的（§5.5）。

#### §5.3.6 第五步改工作目录：check_updates 先删后写

结论：`check_updates`（unpack-trees.c:424）按新 index 里的标记改工作目录：先对带删除标记的条目 unlink，再对带更新标记的条目写文件。T2 里 6 个路径只有 3 个被碰：删 `docs/guide.md` 和空目录 `docs`，换掉 `src/main.c`，新建 `src/net/socket.c`。被替换的文件是先 unlink 再新建，不是原地改写。

入口处 gdb 看到新 index 有 6 项（被删的还没丢掉）：`docs/guide.md` 是 `REMOVE WT_REMOVE`，`src/main.c` 是 `UPDATE`，`src/net/socket.c` 是 `UPDATE ADDED`，其余三项只有 `UPTODATE`（`D2-c-T2b.log` 第 43–50 行）。`check_updates` 先设 `state.force=1`、`quiet=1`、`refresh_cache=1`（unpack-trees.c:435–437，`D2-c-T2b.log` 第 69 行），然后两个循环：

```c
/* unpack-trees.c:463-497 */
		if (ce->ce_flags & CE_WT_REMOVE) {
			display_progress(progress, ++cnt);
			unlink_entry(ce, o->super_prefix);
		}
...
	remove_marked_cache_entries(index, 0);
	remove_scheduled_dirs();
...
		if (must_checkout(ce)) {
			size_t last_pc_queue_size = pc_queue_size();

			if (ce->ce_flags & CE_WT_REMOVE)
				BUG("both update and delete flags are set on %s",
				    ce->name);
			ce->ce_flags &= ~CE_UPDATE;
			errs |= checkout_entry(ce, &state, NULL, NULL);
```

删除阶段：

1. 465 行 `unlink_entry`（entry.c:595）→ `remove_or_warn`（entry.c:610）→ `unlink_or_warn`（wrapper.c:626）删 `docs/guide.md`，再调 `schedule_dir_for_removal`（symlinks.c:299）把上级目录 `docs` 记下来（`D2-c-T2b.log` 第 56–62 行；`D2-b-T2.log` 第 84 行）。
2. 469 行 `remove_marked_cache_entries`（read-cache.c:600）把带 `REMOVE` 的条目从内存 index 里丢掉（`D2-c-T2b.log` 第 63 行）。
3. 470 行 `remove_scheduled_dirs`（symlinks.c:332）对记下的 `docs` 执行 `rmdir`（`D2-c-T2b.log` 第 64 行，`D2-b-T2.log` 第 85 行）。

写入阶段：490 行 `must_checkout`（unpack-trees.c:419）只认带 `CE_UPDATE` 的条目，所以只有 `src/main.c` 和 `src/net/socket.c` 进入 `checkout_entry`（entry.h:41）（`D2-c-T2b.log` 第 69、98 行）。`checkout_entry_ca`（entry.c:482）里决定怎么写：

```c
/* entry.c:552-592 */
		/*
		 * We unlink the old file, to get the new one with the
		 * right permissions (including umask, which is nasty
		 * to emulate by hand - much easier to let the system
		 * just do the right thing)
		 */
...
		} else if (unlink(path.buf))
			return error_errno("unable to unlink old '%s'", path.buf);
	} else if (state->not_new)
		return 0;

	create_directories(path.buf, path.len, state);
...
	return write_entry(ce, path.buf, ca, state, 0, nr_checkouts);
```

1. 新 index 里这两项刚由 `merged_entry` 造出来，统计信息全是 0（gdb：`index stat data before: size=0 mtime=0 ino=0`，`D2-c-T2b.log` 第 70、99 行）。`src/main.c` 在磁盘上已存在（`D2-b-T2.log` 第 87 行 lstat 成功），和全 0 的条目比，`ie_match_stat`（read-cache.c:381，entry.c:515 调用）应该认为变了；我没有打印它的返回值，但 `state->force` 是 1，而 577 行的 `unlink(path)` 确实发生了（`D2-b-T2.log` 第 88 行），说明走到了这个分支。源码注释（552–557 行）写的理由是：先 unlink 再新建，才能让系统按 umask 给出正确权限。
2. 582 行 `create_directories`（entry.c:19）从路径的最前面逐级检查：目录已存在就跳过（41–42 行），不存在就 `mkdir(buf, 0777)`（50 行）。`src/main.c` 的 `src` 已存在；`src/net/socket.c` 的 `src/net` 不存在，strace 里是两次 lstat 都 ENOENT 后一次 `mkdirat("src/net", 0777)`（`D2-b-T2.log` 第 95–97 行）。
3. 592 行 `write_entry`（entry.c:285）写文件。

`write_entry` 对没有转换属性的普通文件走流式写：

```c
/* entry.c:304-311 */
	if (ce_mode_s_ifmt == S_IFREG) {
		struct stream_filter *filter = get_stream_filter_ca(ca, &ce->oid);
		if (filter &&
		    !streaming_write_entry(ce, path, filter,
					   state, to_tempfile,
					   &fstat_done, &st))
			goto finish;
	}
```

`get_stream_filter_ca`（convert.c:1982）对没有换行转换、没有过滤器的文件返回一个什么都不改的过滤器，所以 `streaming_write_entry`（entry.c:130）被调用：先 `open_output_fd`（entry.c:108） 创建文件（`create_file`，entry.c:86–90，`open(path, O_WRONLY|O_CREAT|O_EXCL, 0666 或 0777)`），再用 `odb_stream_blob_to_fd`（odb/streaming.c:238）把文件对象的内容流到这个文件描述符。这就解释了 strace 里先 `openat("src/main.c", O_WRONLY|O_CREAT|O_EXCL)` 后读文件对象 ef65d13、再 `write` 106 字节的次序（`D2-b-T2.log` 第 92–94 行），第三篇 §6.1 第 6、7 步看到的「先创建文件、后读文件对象」也是这个原因。这是我从源码和系统调用的次序推出来的：我没有在 `streaming_write_entry` 上设断点；`.gitattributes` 的查找都是 ENOENT（`D2-b-T2.log` 第 89–91 行），支持「没有转换属性」。

写完以后 `update_ce_after_write`（entry.c:272）调 `fill_stat_cache_info`（read-cache.c:189），把刚写出的文件的大小、时间、inode 抄进 index 条目并置 `CE_UPTODATE`。gdb 看到 `src/main.c` 的条目是 size=106，mtime 和 ino 与刚写的文件的 `lstat` 完全相同（`D2-c-T2b.log` 第 90–92 行）；`src/net/socket.c` 是 size=41（第 109–110 行）。这样下一次 `git status` 用 lstat 就能认出它们没变，不必读内容。这对应 C8·文件上万操作频繁。

我原先的预测：`check_updates` 先删后写，要替换的文件在删除阶段被删掉。
实测：删除阶段只删带 `REMOVE` 标记的条目（`docs/guide.md`）和变空的目录；被替换的 `src/main.c` 是在写入阶段由 `checkout_entry_ca` 在重新创建它之前 unlink 的（`D2-b-T2.log` 第 88 行，紧接着第 92 行重新创建）。`rmdir` 在整个删除阶段结束后统一做。
结论改成：先删的是「目标里没有」的路径和空目录；「目标里有但内容不同」的路径，由写入阶段逐个先 unlink 再新建。

#### §5.3.7 第六步写 index，最后改 HEAD

结论：工作目录改完以后，`merge_working_tree` 把内存里的新 index 写进已经持有的 `index.lock` 再改名成 `index`；然后才由 `update_refs_for_switch` 建 `HEAD.lock`，写 `ref: refs/heads/feature`，往 `logs/HEAD` 追加一行，改名成 `HEAD`。HEAD 是整次切换里最后被改的一样，改名成 `HEAD` 的时候 `index` 早已写好。

先是 index（`merge_working_tree`，builtin/checkout.c:940–947）：

```c
/* builtin/checkout.c:940-947 */
	if (!cache_tree_fully_valid(the_repository->index->cache_tree))
		cache_tree_update(the_repository->index, WRITE_TREE_SILENT | WRITE_TREE_REPAIR);

	if (write_locked_index(the_repository->index, &lock_file, COMMIT_LOCK))
		die(_("unable to write new index file"));

	if (!opts->discard_changes && !opts->quiet && new_branch_info->commit)
		show_local_changes(&new_branch_info->commit->object, &opts->diff_options);
```

1. 940–941 行：`cache_tree_fully_valid`（cache-tree.c:235）为假就调 `cache_tree_update`（cache-tree.c:474）补算目录对象名。T2 里 `unpack_trees` 里已经调过一次（unpack-trees.c:2085–2089；此时根的 `entry_count=-1`，`D2-c-T2b.log` 第 116–118 行），算完根的 `entry_count=5`、对象名是 8064ba4（和 feature 的根目录对象同名，对象早已存在，没有写新对象）；这里 940 行又判一次，仍是假，再更新一次（第 123–125 行）。原因在 cache-tree.c:240–243：条件里有 `odb_has_object`，根对象已经存在时函数返回 0；而 `entry_count` 是 5（第 123 行），返回值是 0（第 124 行）。这是 v2.53.0 的写法，我没有对比别的版本。后果只是多算一次，结果没错。
2. 943 行 `write_locked_index`（read-cache.c:3321）→ `do_write_locked_index`（read-cache.c:3129）→ `do_write_index`（read-cache.c:2810）写 `index.lock`，再 `commit_locked_index`（read-cache.c:3121）→ `commit_lock_file` 改名。strace 里是两次 `write`（493 字节和 20 字节校验和）和一次 `renameat`（`D2-b-T2.log` 第 102–104 行）。
3. 947 行 `show_local_changes`（builtin/checkout.c:672）用 `diff-index` 把目标提交和新 index、工作目录比一遍，列出仍有改动的路径。T2 没有，什么也不打印（`D2-c-T2a.log` 第 194–212 行）；T5 里它打印 `M	README.md`（§5.6）。

然后是 HEAD。`update_refs_for_switch`（builtin/checkout.c:963）拼好日志里的说明，目标是真分支就调 `refs_update_symref`：

```c
/* builtin/checkout.c:1013-1035 */
	reflog_msg = getenv("GIT_REFLOG_ACTION");
	if (!reflog_msg)
		strbuf_addf(&msg, "checkout: moving from %s to %s",
			old_desc ? old_desc : "(invalid)", new_branch_info->name);
...
	} else if (new_branch_info->path) {	/* Switch branches. */
		if (refs_update_symref(get_main_ref_store(the_repository), "HEAD", new_branch_info->path, msg.buf) < 0)
			die(_("unable to update HEAD"));
```

`refs_update_symref`（refs.c:2383）→ `refs_update_symref_extended`（refs.c:2389）在 2411 行用 `ref_transaction_update` 记一次对 `HEAD` 的更新，`new_target` 是 `refs/heads/feature`，flags=0x1（`REF_NO_DEREF`），说明是 `checkout: moving from main to feature`（`D2-c-T2b.log` 第 154 行）。事务走的还是 §5.2 的那一套：`lock_ref_for_update` 建 `HEAD.lock`（`lock_file_timeout` 的 path 是 `.git/HEAD`，timeout_ms=100，`D2-c-T2b.log` 第 162–163 行），`create_symref_lock`（refs/files-backend.c:2130）写 `ref: refs/heads/feature\n`，24 字节（`D2-c-T2b.log` 第 171 行；`D2-b-T2.log` 第 110 行）。finish 阶段仍然是先写日志后改名：

```c
/* refs/files-backend.c:3303-3327 */
		if (update->flags & REF_NEEDS_COMMIT ||
		    update->flags & REF_LOG_ONLY) {
			if (parse_and_write_reflog(refs, update, lock, err)) {
				ret = REF_TRANSACTION_ERROR_GENERIC;
				goto cleanup;
			}
		}
...
		if (update->flags & REF_NEEDS_COMMIT) {
			clear_loose_ref_cache(refs);
			if (commit_ref(lock)) {
```

`parse_and_write_reflog`（refs/files-backend.c:3090）对符号引用先把 `new_target` 解析成提交名 916bdbc（3109–3116 行），再往 `.git/logs/HEAD` 追加一行：旧名字 b945320，新名字 916bdbc，说明 `checkout: moving from main to feature`，163 字节（`D2-c-T2b.log` 第 177 行；`D2-b-T2.log` 第 112–113 行；`D2-a-plain-g1-run1.log` 第 154 行）。`.git/logs/refs/heads/` 下没有写（`D2-a-plain-g1-run1.log` 第 143–146 行，两个分支的日志行数不变）。最后 `commit_ref` 把 `HEAD.lock` 改名成 `HEAD`（`D2-b-T2.log` 第 114 行）；命令随后往 stderr 写 `Switched to branch 'feature'`，29 字节（第 115 行）。

这个次序对应 C9·随时会被打断：index 写好以后 HEAD 才改，所以如果在两者之间被打断，磁盘上是新工作目录加新 index，HEAD 还指着 main；每个文件都是整份改名替换的，没有哪一个处在写了一半的状态。这是我的解读，我没有在这两步之间真的打断过一次，之后 `git status` 会怎么显示也没有试；锁文件的实验见 §3.7。第三篇 §6.1 的 strace 同样是 HEAD 最后改（第 13 步）。

HEAD 改名之后还有一段清理。第三篇 §6.1 里看到的「`AUTO_MERGE.lock` 和 `packed-refs.lock` 各被创建又删除两次」就出在这里。`update_refs_for_switch` 在 builtin/checkout.c:1060 调 `remove_branch_state`：

```c
/* branch.c:829-845 */
void remove_merge_branch_state(struct repository *r)
{
	unlink(git_path_merge_head(r));
	unlink(git_path_merge_rr(r));
	unlink(git_path_merge_msg(r));
	unlink(git_path_merge_mode(r));
	refs_delete_ref(get_main_ref_store(r), "", "AUTO_MERGE",
			NULL, REF_NO_DEREF);
	save_autostash_ref(r, "MERGE_AUTOSTASH");
}

void remove_branch_state(struct repository *r, int verbose)
{
	sequencer_post_commit_cleanup(r, verbose);
	unlink(git_path_squash_msg(r));
	remove_merge_branch_state(r);
}
```

1. 842 行 `sequencer_post_commit_cleanup` 在 sequencer.c:2995 调 `refs_delete_ref`，删引用 `AUTO_MERGE`。这是第一次。
2. 844 行 `remove_merge_branch_state` 先 unlink `MERGE_HEAD`、`MERGE_RR`、`MERGE_MSG`、`MERGE_MODE`（831–834 行），再在 835 行又调一次 `refs_delete_ref` 删 `AUTO_MERGE`。这是第二次。
3. 删引用也走 §5.2 的引用事务。gdb 里两次的调用栈都是 `refs_delete_ref` → `ref_transaction_commit` → `lock_ref_for_update`，每次各建一个 `.git/AUTO_MERGE.lock` 和一个 `.git/packed-refs.lock`（`D2-c-T2b.log` 第 191–212 行）。删一个引用为什么还要锁 packed-refs，我的理解是被删的引用也可能记在那个文件里，这一点没有读源码确认。
4. 这些文件都是上一次合并或摘取提交留下的状态。这次一个都不存在：strace 里对 `AUTO_MERGE`、它的日志和那几个 `MERGE_*` 文件的 unlink 全是 ENOENT，两个锁文件建了又删（`D2-b-T2.log` 第 118–137 行）。所以这两轮都是空删。

#### §5.3.8 时间线

结论：T2 在 strace 下从 `execve` 到退出共 45.5 毫秒，其中 index 加锁到 index 改名在 23.5 毫秒到 37.0 毫秒之间，改 HEAD 在 39.3 毫秒到 40.8 毫秒之间。三样结构的写入次序是 index 在先、引用在后，工作目录的改动在这两样之前。不开 strace 时整条命令是 0.708 毫秒，所以这张表只用来看次序，不用来看快慢。

下表是同一次运行（A 次）里 strace 的时间戳和 trace2 区域事件合并后的结果，时间从 `execve` 起算（`D2-d-timeline.log` 第 8–29 行；「函数」一列是我按 gdb 日志里的调用栈人工对应的）：

| 微秒 | 发生了什么 | 函数 | 日志行 |
|---|---|---|---|
| 0 | 进程启动 | `execve` | 8 |
| 16042 | 读 `refs/heads/feature` 取得提交名 | `setup_branch_path`（builtin/checkout.c:747）| 9 |
| 23457 | 创建 `index.lock` | `merge_working_tree`（builtin/checkout.c:798） | 10 |
| 23906 | 读入 index | `do_read_index`（read-cache.c:2194，区域事件在 2364 行） | 11 |
| 27666 | 进入 `unpack_trees` | `unpack_trees`（unpack-trees.c:1905） | 13 |
| 30574 | 遍历结束，6 个路径都判完 | `traverse_trees` 返回 | 14 |
| 30914 | 删除 `docs/guide.md` | `unlink_entry`（entry.c:595） | 16 |
| 31007 | 删除空目录 `docs` | `do_remove_scheduled_dirs`（symlinks.c:283） | 17 |
| 31639 | 新建 `src/main.c` | `create_file`（entry.c:86） | 18 |
| 32402 | 创建目录 `src/net` | `create_directories`（entry.c:19） | 20 |
| 35371 | 开始写新 index | `do_write_locked_index`（read-cache.c:3129，区域事件在 3148 行） | 23 |
| 37049 | `index.lock` 改名成 `index` | `commit_lock_file`（lockfile.c:206） | 24 |
| 39253 | 创建 `HEAD.lock` | `lock_raw_ref`（refs/files-backend.c:786） | 25 |
| 40597 | 往 `logs/HEAD` 追加 163 字节 | `log_ref_write_fd`（refs/files-backend.c:1918） | 26 |
| 40763 | `HEAD.lock` 改名成 `HEAD` | `commit_ref`（refs/files-backend.c:1795） | 27 |
| 40912 | 向 stderr 打印 `Switched to branch 'feature'` | `update_refs_for_switch`（builtin/checkout.c:1050） | 28 |
| 45492 | 命令退出 | `handle_builtin`（git.c:747，`exit` 在 782 行） | 29 |

![T2 的时间线：index 加锁、遍历、改工作目录、写 index、改 HEAD](pics/05-ex2-timeline.svg)

从图上能读出：

1. `index.lock` 在 23.5 毫秒创建，到 37.0 毫秒才改名，期间 index 一直被锁着；改 HEAD 发生在锁释放之后。
2. 工作目录的改动集中在 30.8 毫秒到 33.2 毫秒（`check_updates` 的起止，第 15、22 行）。
3. 遍历结束（30.6 毫秒）到开始写 index（35.4 毫秒）之间，除了工作目录的改动，还有两次 `cache_tree_update` 和更新统计信息；`index` 改名到 `HEAD.lock` 创建之间的 2.2 毫秒里包括 `show_local_changes`（A 次里 `diff-index` 区域是 1.28 毫秒，第 67 行），它里面又做了一次 `unpack_trees`（§5.3.7）。
4. 两个锁文件的创建次序是 `index.lock` 在先、`HEAD.lock` 在后；`HEAD` 改名（40.8 毫秒）比 `index` 改名（37.0 毫秒）晚 3.7 毫秒。

不开 strace 的 B 次（`D2-d-timeline.log` 第 71–109 行）：整条命令 0.000708 秒（第 109 行）；其中 `unpack_trees` 0.000180 秒（第 102 行），`check_updates` 0.0000879 秒（第 100 行），写 index 0.0000213 秒（第 104 行），`diff-index` 0.0000220 秒（第 108 行）。strace 让每个系统调用慢几十微秒，A 次的 `git command` 是 34.85 毫秒（第 68 行）。`check_updates` 和 `diff-index` 的耗时要靠 `GIT_TRACE_PERFORMANCE` 才有，`GIT_TRACE2_PERF` 里没有（我没有查原因）。

### §5.4 反方向 git checkout main：docs 出现，src/net 消失

结论：从 feature 切回 main，走的是同一条调用链，只是两棵树的位置对调：`docs/guide.md` 变成「只在目标里有」，`src/net/socket.c` 变成「只在当前提交里有」。目录 `docs` 被 mkdir 创建，目录 `src/net` 被 rmdir 删掉；`src` 不能删，因为里面还有别的文件，`rmdir` 失败，这是正常的，而且是代码里预期的。

T3 的 6 个路径（`D2-c-T3.log`，index 条目、当前提交（feature）、目标（main））：

| 路径 | index 条目 | 当前提交 | 目标提交 | 结果函数（手册行） | 日志行 |
|---|---|---|---|---|---|
| `README.md` | b303e74 | b303e74 | b303e74 | `keep_entry`（14/15） | 32–37 |
| `docs/guide.md` | 没有 | 没有 | b87e30d | `merged_entry`，旧条目为空（1） | 40–45 |
| `src/main.c` | ef65d13 | ef65d13 | 703de1c | `merged_entry`（20） | 48–53 |
| `src/net/socket.c` | 21db187 | 21db187 | 没有 | `deleted_entry`（10） | 56–61 |
| `src/util.c` | 1d32fe6 | 1d32fe6 | 1d32fe6 | `keep_entry`（14/15） | 63–68 |
| `src/util.h` | 6295ab9 | 6295ab9 | 6295ab9 | `keep_entry`（14/15） | 70–75 |

`docs` 在遍历里是 mask=2、dirmask=2（只在 main 一侧），`src/net` 是 mask=1、dirmask=1（只在 feature 一侧），和 T2 对调（`D2-c-T3.log` 第 38、54 行）。`check_updates` 入口：`docs/guide.md` 是 `UPDATE ADDED`，`src/main.c` 是 `UPDATE`，`src/net/socket.c` 是 `REMOVE WT_REMOVE`（第 77–82 行）。

删除阶段：`unlink_entry` 删 `src/net/socket.c`，`schedule_dir_for_removal` 记下 `src/net`（`D2-c-T3.log` 第 83–85 行）。strace 里：`unlinkat("src/net/socket.c")`，`unlinkat("src/net", AT_REMOVEDIR)` 成功，`unlinkat("src", AT_REMOVEDIR)` 失败，错误是 ENOTEMPTY（`D2-b-T3.log` 第 93–95 行）。对应的函数：

```c
/* symlinks.c:283-297 */
static void do_remove_scheduled_dirs(int new_len)
{
	while (removal.len > new_len) {
		removal.buf[removal.len] = '\0';
		if ((startup_info->original_cwd &&
		     !strcmp(removal.buf, startup_info->original_cwd)) ||
		    rmdir(removal.buf))
			break;
		do {
			removal.len--;
		} while (removal.len > new_len &&
			 removal.buf[removal.len] != '/');
	}
	removal.len = new_len;
}
```

1. `removal` 里记的是 `src/net`。285 行循环开始，289 行 `rmdir("src/net")` 成功。
2. 291–294 行把 `removal.len` 缩到上一个 `/`，也就是变成 `src`；循环条件 `removal.len > new_len`（`new_len` 是 0）仍成立，下一轮 `rmdir("src")`。
3. `src` 里还有 `main.c`、`util.c`、`util.h`，`rmdir` 返回 ENOTEMPTY，289 行 `break`。所以 `src` 保留。这个循环只是「沿着被删文件的上级目录往上试，试到第一个删不掉的就停」，不需要先检查目录是不是空的。

写入阶段：`create_directories` 对 `docs/guide.md` 先 `mkdirat("docs", 0777)`（`D2-b-T3.log` 第 98 行），再创建文件并写 44 字节（第 104 行）；`src/main.c` 先 unlink 再新建，写 102 字节（第 107、111 行）。index 写 494 字节加 20 字节（第 112–113 行），比 T2 的 493 多 1 字节，我没有解析 index 内部格式，没有查原因。`HEAD.lock` 写 `ref: refs/heads/main\n`，21 字节；`logs/HEAD` 追加 163 字节；stderr 是 `Switched to branch 'main'`，26 字节（第 120、123、125 行）。

### §5.5 被拒绝的切换：在哪一行决定，在哪一行打印

结论：T4 里 `src/main.c` 在 main 上被改过但没 add，`git checkout feature` 被拒绝。拒绝是在遍历第 3 个路径时由 `verify_uptodate_1`（unpack-trees.c:2220） 决定的（unpack-trees.c:2265），错误信息先记下来，遍历继续走完，再由 `display_error_msgs`（unpack-trees.c:264）统一打印。因为 `unpack_trees` 在遍历失败时直接返回，`check_updates`、`write_locked_index`、`update_refs_for_switch` 一个都没被调用：工作目录、index、HEAD 都没被碰，唯一创建的 `index.lock` 在进程退出时被删掉。第三篇 §6.4.1 里你问的那个情形，决定点就在这里。

T4 的 6 个路径里前 2 个和 T2 一样（`README.md` 是 `keep_entry`，`docs/guide.md` 是 `deleted_entry`，因为带 `CE_UPTODATE`，`verify_uptodate` 直接放行，`D2-c-T4.log` 第 34–53 行）。第 3 个路径 `src/main.c` 到 `twoway_merge`（unpack-trees.c:2950）选了 `merged_entry` 的分支，和 T2 的区别只有一处：它在 index 里的 flags 是 0x0 而不是 0x40000（`D2-c-T4.log` 第 55 行）。`refresh_index` 发现工作目录文件和 index 不一致，没有给它置 `CE_UPTODATE`。`merged_entry`（unpack-trees.c:2558）里，旧条目和目标条目的 `same()` 为假，走 2608 行 `verify_uptodate`，它非零就丢弃新条目并返回 -1（unpack-trees.c:2608–2611；`D2-c-T4.log` 第 60–67 行的调用栈）。`verify_uptodate_1`（unpack-trees.c:2220）的判断：

```c
/* unpack-trees.c:2236-2265 */
	else if (o->reset || ce_uptodate(ce))
		return 0;

	if (!lstat(ce->name, &st)) {
		int flags = CE_MATCH_IGNORE_VALID|CE_MATCH_IGNORE_SKIP_WORKTREE;
		unsigned changed = ie_match_stat(o->src_index, ce, &st, flags);
...
		if (!changed)
			return 0;
...
	if (errno == ENOENT)
		return 0;
	return add_rejected_path(o, error_type, ce->name);
```

1. 2236 行：条目带 `CE_UPTODATE` 就直接返回 0；这个条目没有，往下做。
2. 2239–2241 行：`lstat` 工作目录文件，再用 `ie_match_stat` 和 index 条目比。gdb 在 2251 行看到 `changed=0x21`，即 `MTIME_CHANGED`（0x01）加 `DATA_CHANGED`（0x20）；工作目录文件 size=119，index 条目 size=102（`D2-c-T4.log` 第 68–70 行）。
3. 2263–2265 行：不是文件不存在，就 `add_rejected_path(o, ERROR_NOT_UPTODATE_FILE, "src/main.c")`。

![T4：verify_uptodate_1 里 changed=0x21，工作目录文件 119 字节，index 条目 102 字节](pics/05-shot-ex2-t4-verify.svg)

从图上看：`changed=0x21`，两个 size 不同，`error_type=1`（`ERROR_NOT_UPTODATE_FILE`）（`D2-c-T4.log` 第 68–70 行）。

`add_rejected_path`（unpack-trees.c:242）不立刻打印：

```c
/* unpack-trees.c:246-258 */
	if (o->quiet)
		return -1;

	if (!o->internal.show_all_errors)
		return error(ERRORMSG(o, e), super_prefixed(path,
							    o->super_prefix));

	/*
	 * Otherwise, insert in a list for future display by
	 * display_(error|warning)_msgs()
	 */
	string_list_append(&o->internal.unpack_rejects[e], path);
	return -1;
```

`o->quiet` 是 0（`init_topts` 里 `merge` 参数为 0，§5.3.3），所以不在 246 行返回；`show_all_errors` 是 1（`setup_unpack_trees_porcelain`，unpack-trees.c:204），所以走 257 行，把路径追加到 `unpack_rejects[1]`，返回 -1（`D2-c-T4.log` 第 71–79 行）。回调返回 -1，`traverse_trees` 在 tree-walk.c:541 因为 `show_all_errors` 为真不 `break`，继续处理剩下的路径：第 4 个 `src/net/socket.c` 是 `merged_entry`（旧条目为空），第 5、6 个是 `keep_entry`（`D2-c-T4.log` 第 80–97 行）。所以同一次遍历里所有被拒绝的路径都会被收集到，一起打印。拒绝发生在遍历中间也能从 strace 看出来：`D2-b-T4.log` 第 78、79 行读 `src` 的两个目录对象，第 80 行是对 `src/main.c` 的 lstat（`verify_uptodate_1` 里的那一次），第 81 行才读 `src/net` 的目录对象。

遍历返回负数后，`unpack_trees` 在 2013–2014 行 `goto return_failed`，2112–2114 行在 `show_all_errors` 为真时调 `display_error_msgs`，2116 行调 `unpack_failed`（unpack-trees.c:1260）。`display_error_msgs`（unpack-trees.c:264）把每个被拒绝的路径拼成 `\t路径\n`，用模板调 `error()`（275–279 行），最后在 285 行打印 `Aborting`。模板是 `setup_unpack_trees_porcelain`（unpack-trees.c:119）在 143–144 行生成的 `Your local changes to the following files would be overwritten by checkout:\n%sPlease commit your changes or stash them before you switch branches.`（`D2-c-T4.log` 第 98–100 行）。stderr 上实际是四行：`error: Your local changes ...`、`<制表符>src/main.c`、`Please commit ...`、`Aborting`（`D2-a-plain-g2-run1.log` 第 38–41 行）。第 111–120 行的调用栈和输出对应这一次 `error()`。

然后一路返回：`unpack_failed`（unpack-trees.c:1260）丢掉内存里的新 index，返回 -1（`D2-c-T4.log` 第 121–126 行）；`merge_working_tree` 在 builtin/checkout.c:861–874 看到 `ret == -1` 而且 `opts->merge` 是 0（没给 `-m`），返回 1；`switch_branches` 在 1218–1223 行看到非零直接 `return ret`，没有走到 1229 行；进程退出码是 1（`D2-c-T4.log` 第 132–133 行）。退出时 `remove_tempfiles_on_exit`（tempfile.c:90）作为 `atexit` 处理函数删掉还占着的 `index.lock`（第 127–131 行；`D2-b-T4.log` 第 89 行）。

没发生的事有证据：gdb 在 `check_updates`、`write_locked_index`、`update_refs_for_switch`、`unlink_entry`、`write_entry` 上都设了断点，`D2-c-T4.log` 里一次都没停下（`$_exitcode = 1`，第 133 行）；strace 全程 104 行里没有对工作目录路径的 `unlinkat`、`mkdirat`、带 `O_CREAT` 的 `openat`，只有读 6 个目录对象、创建又删除 `index.lock`、两次写 stderr（164 字节和 9 字节）。前后 `diff -rq`（对象库除外）没有输出，`git status --short --branch` 前后都是 `## main` 加 ` M src/main.c`（`D2-a-plain-g2-run1.log` 第 61–63 行、第 74–75 行）。

对照第三篇 §6.4.1 的问题（改了 `README.md` 和 `src/main.c`，都没提交）：按这一节的代码，`README.md` 两边相同，走 `keep_entry`，不会进 `verify_uptodate`，所以报错只点 `src/main.c`；一个被拒绝的路径就让整次切换在 `check_updates` 之前结束，所以 `README.md` 也没有被带走。T5（§5.6）单独验证了 `README.md` 改了而 `src/main.c` 没改时可以带走。两个文件都改、已经 add、已经 commit 这三种情形，后来补跑了一组，见 §5.5.1。

#### §5.5.1 两个文件都改了：三个时刻各切一次

结论：在 main 上同时改 `README.md`（两个分支上相同）和 `src/main.c`（两个分支上不同），能不能切到 feature 只看 `src/main.c`。`README.md` 在没 add、add 了没 commit 这两个时刻都走 `keep_entry`，代码不去问它改没改。`src/main.c` 没 add 时被 `verify_uptodate_1` 拦下，add 了没 commit 时被 `reject_merge` 拦下，两处打印的是同一句话。commit 之后两个文件都被换成 feature 的版本，切换成功，改动留在 main 的新提交里。

这一节是你回答提问之后补的。提问是：在 main 上改了 `README.md` 和 `src/main.c`，都没 add，执行 `git checkout feature`，Git 会去检查哪一个文件在工作目录里改没改过，另一个为什么不检查。你的回答原话：

> main.c会检查，readme应该不检查把 因为没改过

前半句对，理由要改一处。题目里 `README.md` 是改过的。不检查它，是因为它在 main 和 feature 两个提交里是同一个文件对象 `b303e74`，切换不需要动它，`twoway_merge` 对它走的是「保持 index 里的条目」这个分支，这个分支里没有检查工作目录的调用。它改没改过，对这个分支没有影响。

还有一处是我题目里没说准的。`git checkout` 一开始的 `refresh_index` 会对 index 里每个路径各做一次 lstat，`README.md` 也在内（`D2-f-T6a-strace.log` 第 47 行）。所以严格说它被「看」过一次，结果是 index 条目上没有被打上 `CE_UPTODATE` 这个标记。但后面决定拦不拦的那一步（`verify_uptodate_1`）没有为它调用，这个标记没有被用到。

§5.5 的 T4 和 §5.6 的 T5 是两个文件各改一个、分开跑的。这次补的 T6 把两个文件一起改，在三个时刻各执行一次 `git checkout feature`。改法和 T4、T5 相同：`README.md` 末尾加一行，46 字节变 57 字节；`src/main.c` 末尾加一行，102 字节变 119 字节。

我事先写的三条预测，结果都对：

1. 没 add：`README.md` 走 `keep_entry`，不为它调 `verify_uptodate`；`src/main.c` 走 `merged_entry`，在 `verify_uptodate_1` 里被记进拒绝名单；退出码 1，报错只列 `src/main.c`。
2. add 了没 commit：`README.md` 仍走 `keep_entry`；`src/main.c` 不进 `verify_uptodate`，直接走 `reject_merge`，错误类型和上一条不同，打印的话相同；退出码 1。
3. commit 之后：两个文件都走 `merged_entry`，检查通过，切换成功，两个文件都换成 feature 的版本。

三个时刻的对照。前三行是改动此刻在哪里，后面是调试器里看到的：

| | 改完没 add（T6a） | add 完没 commit（T6b） | commit 完（T6c） |
|---|---|---|---|
| 改动在工作目录 | 在 | 在 | 在 |
| 改动在 index | 不在 | 在 | 在 |
| 改动在提交里 | 不在 | 不在 | 在（main 的新提交 `08d5bb8`） |
| `README.md`：index / 当前提交 / 目标 | `b303e74` / `b303e74` / `b303e74` | `98c3977` / `b303e74` / `b303e74` | `98c3977` / `98c3977` / `b303e74` |
| `README.md` 落到的函数 | `keep_entry`，没调 `verify_uptodate_1` | `keep_entry`，没调 `verify_uptodate_1` | `merged_entry`，调了 `verify_uptodate_1`，条目带 `CE_UPTODATE`，放行 |
| `src/main.c`：index / 当前提交 / 目标 | `703de1c` / `703de1c` / `ef65d13` | `63155f1` / `703de1c` / `ef65d13` | `63155f1` / `63155f1` / `ef65d13` |
| `src/main.c` 落到的函数 | `merged_entry` → `verify_uptodate_1`：`changed=0x21`，文件 119 字节，条目 102 字节 → 拒绝，类型 `ERROR_NOT_UPTODATE_FILE` | `reject_merge` → 拒绝，类型 `ERROR_WOULD_OVERWRITE`；没调 `verify_uptodate_1` | `merged_entry`，调了 `verify_uptodate_1`，条目带 `CE_UPTODATE`，放行 |
| 手册规则表的行 | `README.md` 14/15，`src/main.c` 21 | `README.md` 14/15，`src/main.c` 16/17 | 两个都是 20 |
| 退出码和输出 | 1；四行报错，只列 `src/main.c` | 1；和左边一字不差的四行 | 0；`Switched to branch 'feature'` |
| 切换之后 | 什么都没变，status 仍是 ` M README.md`、` M src/main.c` | 什么都没变，status 仍是 `M  README.md`、`M  src/main.c` | 在 feature 上；`README.md` 46 字节，`src/main.c` 106 字节，都是 feature 的版本 |
| 对象个数 | 17 → 17 | 19 → 19 | 22 → 22 |

出处：T6a 见 `D2-f-T6a-gdb.log` 第 23–44 行、`D2-f-T6a-plain.log` 第 40–45 行；T6b 见 `D2-f-T6b-gdb.log` 第 24–43 行、`D2-f-T6b-plain.log` 第 41–46 行；T6c 见 `D2-f-T6c-gdb.log` 第 25–45 行、第 64–72 行，`D2-f-T6c-plain.log` 第 42–80 行。手册的行号是我按 `twoway_merge` 里各分支旁边的注释对出来的。

![T6a：两个文件都改了没 add，README.md 走 keep_entry，src/main.c 在 verify_uptodate_1 里被拒绝](pics/05-shot-ex2-t6a.svg)

从图上看：`README.md` 的三个对象名都是 `b303e74`，`same(old,new)=1`，下一行就是 `keep_entry`，中间没有 `verify_uptodate_1`。`src/main.c` 的 `same(old,new)=0`，走 `merged_entry`，接着 `verify_uptodate_1` 里 `CE_UPTODATE=0`、`changed=0x21`，然后 `add_rejected_path`，类型是 `ERROR_NOT_UPTODATE_FILE`。`docs/guide.md` 要被删，也调了 `verify_uptodate_1`，它带 `CE_UPTODATE`，直接放行。

![T6b：两个文件都 add 了，README.md 仍走 keep_entry，src/main.c 直接走 reject_merge](pics/05-shot-ex2-t6b.svg)

从图上看：`README.md` 在 index 里已经是新内容 `98c3977`，和两个提交都不同，但两个提交相同（`same(old,new)=1`），仍是 `keep_entry`。`src/main.c` 的三个对象名两两不同，三个 `same()` 全是 0，落到 `reject_merge`，类型是 `ERROR_WOULD_OVERWRITE`，这次没有 `verify_uptodate_1`。

![T6c：两个文件都提交了，都走 merged_entry，verify_uptodate_1 放行](pics/05-shot-ex2-t6c.svg)

从图上看：提交之后「当前提交」那一栏变成了新内容，index 和它相同；两个文件都是「index 等于当前提交、目标不同」，都走 `merged_entry`，`verify_uptodate_1` 看到 `CE_UPTODATE=1` 就返回。

为什么 `README.md` 在前两个时刻都不被检查。`twoway_merge` 里选 `keep_entry` 的条件有四条（§5.3.5 的代码，unpack-trees.c:2935–2942），其中一条是「当前提交和目标都有这个路径，而且两者相同」，注释写的是 `14 and 15`。这一条不看 index 条目等于谁，也不看工作目录。T6a 里 index 条目等于两个提交，T6b 里 index 条目和两个提交都不同，命中的是同一条。`keep_entry`（unpack-trees.c:2694）只是把 index 里现有的条目原样放进新 index，里面没有 `verify_uptodate` 的调用。所以两个提交相同的路径，不管你改到了哪一步，切换都不动它，改动原样留着。

为什么 `src/main.c` 在两个时刻被两个不同的地方拦下。没 add 时，index 条目还等于当前提交，目标不同，命中 `20 or 21` 那一条，进 `merged_entry`；`merged_entry` 要用目标版本覆盖工作目录里的文件，覆盖之前先调 `verify_uptodate` 问「工作目录里这个文件和 index 一样吗」，不一样就拒绝。add 之后，index 条目既不等于当前提交也不等于目标，`twoway_merge` 里前面几条都不成立，落到最后的 `else`：

```c
/* unpack-trees.c:2197-2201 */
static int reject_merge(const struct cache_entry *ce,
			struct unpack_trees_options *o)
{
	return add_rejected_path(o, ERROR_WOULD_OVERWRITE, ce->name);
}
```

`reject_merge` 由 unpack-trees.c:2971 调用。它不看工作目录，直接把路径记进拒绝名单：这时要被覆盖的是 index 里那份已经 add 的内容，光看三个对象名就能判定。

两处的错误类型不同，打印出来却是同一句话，原因在生成报错模板的地方：

```c
/* unpack-trees.c:143-144 */
	msgs[ERROR_WOULD_OVERWRITE] = msgs[ERROR_NOT_UPTODATE_FILE] =
		strvec_pushf(&opts->internal.msgs_to_free, msg, cmd, cmd);
```

两种类型共用同一个字符串。所以从报错上分不出改动是只在工作目录里，还是已经进了 index。第三篇 §6.4.2 里撤销之前和只撤 index 之后两次看到同一句报错，原因就是这两行。

commit 之后为什么能切过去，而且没有任何提示。提交之后，当前提交里这两个文件就是新内容，index 等于当前提交，工作目录等于 index。对 `twoway_merge` 来说这和 §5.3 的 `src/main.c` 是同一种情形：手册第 20 行，用目标版本替换。写入阶段 `write_entry` 依次写了 `README.md`、`src/main.c`、`src/net/socket.c`（`D2-f-T6c-gdb.log` 第 66–68 行），strace 里两个文件都是先 unlink 再新建。你的改动没有丢：`main:README.md` 是 57 字节，`main:src/main.c` 是 119 字节（`D2-f-T6c-plain.log` 第 76–80 行），切回 main 就回来。

合起来看这三个时刻：

1. 没 add 的改动只在工作目录那一个文件里。切换要覆盖这个文件时，Git 拒绝；不需要覆盖时，Git 不碰它。
2. add 了没 commit 的改动在 index 和对象库里。切换要换掉 index 里这一条时，Git 拒绝；不需要换时，index 条目和工作目录文件都原样带到新分支上。
3. commit 了的改动在提交里，有分支指着。切换可以放心覆盖工作目录和 index，因为内容随时能从提交里取回。

没有直接看到的：`refresh_index` 在 T6b、T6c 里对这两个文件除了 lstat 还各打开读了一次（`D2-f-T6b-strace.log` 第 48–49 行、第 55–56 行），T6a 里只有 lstat。我的理解是 add 和 commit 刚写过 index，文件的修改时间和 index 的写入时间落在同一秒，按第三篇 §3.3 的规则要重读内容来确认；这一点没有打印两个时间来核对。`git checkout -m` 在这三个时刻各会怎样，没有跑。

### §5.6 带着改动切过去

结论：T5 里 `README.md` 在 main 上被改了没 add，而它在两个提交里相同，切换成功。`twoway_merge` 对它走 `keep_entry`（第 14/15 行），既不检查它是不是干净，也不改它的 index 条目和磁盘文件；切换完成后 `show_local_changes` 把它列成 `M	README.md`。

1. `twoway_merge` 第 1 个路径 `README.md`：index 条目 flags=0x0（`refresh_index` 发现磁盘文件和 index 不一致，没有置 `CE_UPTODATE`），三个条目的对象名都是 b303e74，三个 `same()` 全为 1（`D2-c-T5.log` 第 21–25 行）。命中 unpack-trees.c:2938–2939 的「两个提交里相同」分支，2943 行调 `keep_entry`。
2. 因为没走 `merged_entry`，也没走 `deleted_entry`，就没调 `verify_uptodate`。日志里 `verify_uptodate` 只为 `docs/guide.md` 和 `src/main.c` 出现（`D2-c-T5.log` 第 35、43 行），没有为 `README.md` 出现。
3. `keep_entry`（unpack-trees.c:2694）把 index 条目连同统计信息原样复制进新 index（size=46，mtime，ino，`D2-c-T5.log` 第 26–27 行）。
4. `check_updates` 入口 `README.md` 的 flags=0x0，没有 `UPDATE`，也没有 `REMOVE`（第 65–66 行），两个循环都不碰它；写入阶段只有 `src/main.c` 和 `src/net/socket.c`（第 72–75 行）。strace 里 `README.md` 只出现两次 lstat（`D2-b-T5.log` 第 64、107 行），没有写，没有 unlink。
5. `write_locked_index` 停下来时，新 index 里 `README.md` 仍是 size=46、旧的 mtime 和 ino，而磁盘文件已经是 57 字节（`D2-c-T5.log` 第 77 行）。两者不一致，所以切换之后它仍被认为是被修改的。
6. `show_local_changes`（builtin/checkout.c:672）里的第二次 `unpack_trees` 用 `oneway_diff`（diff-lib.c:517） 逐个比较目标提交和新 index、工作目录（5 个路径，第 86–90 行），发现 `README.md` 不同，向 stdout 写 `M	README.md`，12 字节（`D2-b-T5.log` 第 143 行；`D2-a-plain-g2-run1.log` 第 116 行）。切换后 `git status --short --branch` 是 `## feature` 加 ` M README.md`（第 136–138 行）。

![T5：切换成功，stdout 多一行 M README.md，status 里 README.md 仍是 M](pics/05-shot-ex2-t5-carry.svg)

从图上看：命令输出两行 `Switched to branch 'feature'` 和 `M	README.md`，退出码 0（`D2-a-plain-g2-run1.log` 第 114–117 行）；切换前后 `git status --short --branch` 都带 ` M README.md`（第 100–102 行、第 136–138 行）。

手册里对 keep 的说明：

```text
/* Documentation/git-read-tree.adoc:213-216 */
In all "keep index" cases, the index entry stays as in the
original index file.  If the entry is not up to date,
'git read-tree' keeps the copy in the work tree intact when
operating under the -u flag.
```

意思是：所有「保持 index」的情形里，index 条目保持原样；条目不是最新的，`git read-tree` 在带 `-u` 时让工作目录里的那份拷贝保持原样。这和 T5 看到的一致。这对应 C3·一次改动跨多个文件：切换是一次动作，里面每个路径各按自己的规则，没被拒绝的都继续。

### §5.7 两边相同的整棵子目录：省掉的是什么

结论：两个提交里整棵子目录完全相同、而且 index 的 cache-tree 对这个目录有效时，`traverse_trees_recursive` 不去读这个目录的目录对象，改成直接用 index 里这个目录下的条目。省掉的是「读目录对象并逐项遍历」；这些路径各自仍会调一次 `twoway_merge`，结果是 `keep_entry`。T2、T3 里没有这样的目录，要用补充仓库才看得到。

先回看第三篇。§6.2 在 100 个文件、26 个目录的仓库里用 strace 数打开的对象：不在改动路径上的目录对象和其他文件对象一个也没打开（H3b-switch-objects.log 第 117–121、177–181 行）；§6.5 把它写成「目录对象相同就不用往下看」。那一次测的是打开了哪些对象，没有挂调试器，所以看不到逐路径的函数调没调。这里补上两点：不读的是目录对象；这个目录里的每个路径仍然各调一次判断函数。「不用往下看」只能理解成「不用读这个目录对象」，不能理解成「里面的路径不用判断」。第三篇那个结果和这条捷径一致，但那一次我没有验证它走的就是这条路径。

基础场景里捷径一次都没用上：3 次 `traverse_trees_recursive`（unpack-trees.c:866）之后 `all_trees_same_as_cache_tree`（unpack-trees.c:754） 返回的 `nr_entries` 都是 0（`D2-c-T2a.log` 第 123、144、159 行）。`docs` 只在 main，`src/net` 只在 feature，另一侧是空的；`src` 两边对象名不同（9e24f9d 和 4ae5f50）。条件在这里：

```c
/* unpack-trees.c:761-768 */
	if (!o->merge || dirmask != ((1 << n) - 1))
		return 0;

	for (i = 1; i < n; i++)
		if (!are_same_oid(names, names + i))
			return 0;

	return cache_tree_matches_traversal(o->src_index->cache_tree, names, info);
```

`all_trees_same_as_cache_tree`（unpack-trees.c:754）要求：`merge` 打开、每棵树里都有这个目录（761 行，`dirmask` 全 1）、各棵树里的对象名相同（764–766 行），最后 `cache_tree_matches_traversal`（cache-tree.c:886）确认 index 的 cache-tree 里这个目录的对象名也一样，返回这个目录下的 index 条目个数。

补充场景：在 B 之上多提交 `lib/`（`lib/a.h`、`lib/sub/b.h`），再做 C 的改动，`lib` 在 main 和 feature 上都是 07f460b（`D2-prep.log` 第 109–111 行）。在这个仓库里 `git checkout feature`（`D2-c-T2lib.log`）：

1. 第 33–35 行：`unpack_callback` 看到 `lib`（mask=3，dirmask=3），`traverse_trees_recursive` 里两棵树的 `lib` 都是 07f460b，`all_trees_same_as_cache_tree` 返回 `nr_entries=2`（`lib/a.h` 和 `lib/sub/b.h`）。
2. 第 36–43 行：进入 `traverse_by_cache_tree`（unpack-trees.c:802，894 行调用），用 index 条目，不进入 `lib/sub`。
3. 第 44–67 行：这 2 个路径仍各调一次 `twoway_merge`，调用栈是 `traverse_by_cache_tree`（unpack-trees.c:849）→ `call_unpack_fn` → `twoway_merge`；`oldtree` 和 `newtree` 是用 index 条目临时拷贝的（flags=0x0），结果 `keep_entry`。
4. strace（`D2-b-T2lib.log`）里打开的目录对象只有 db894d8、c56b098（两个根）、dcd15e9、9e24f9d、4ae5f50、da6def2；`lib` 的 07f460b 一次都没有出现（第 159–164 行；文件里搜 `07/f460` 无结果）。

我原先的预测：两边同名而且对象相同的子目录整棵跳过，它里面的路径根本不会到逐路径的判断函数。
实测：在 T2、T3 里没有任何目录触发这条捷径；用补充仓库触发时，只是不读目录对象 07f460b、不逐项遍历；子目录里的 2 个路径各调了一次 `twoway_merge`（`D2-c-T2lib.log` 第 44–67 行）。
结论改成：捷径省掉的是读目录对象和 `unpack_callback` 的逐项遍历，不省 `twoway_merge`；同名但对象不同的目录（`src`）没有任何捷径，必须读两边的目录对象逐项比。这对应 C1·相邻版本大多相同。

### §5.8 git switch 和 git checkout 在代码里的关系

结论：两个命令各有一个入口函数，`cmd_checkout`（builtin/checkout.c:1988）和 `cmd_switch`（builtin/checkout.c:2038），各自填一份 `struct checkout_opts`（builtin/checkout.c:62），然后都调同一个 `checkout_main`（builtin/checkout.c:1768）：`cmd_checkout` 在 2034 行，`cmd_switch` 在 2073 行（`D2-c-T2switch.log` 第 12–21 行的调用栈）。差别只在选项，路径选项和切换分支用同一份代码。

两个入口填的选项值（gdb 在 `checkout_main` 入口打印，`D2-c-T2a.log` 第 32 行和 `D2-c-T2switch.log` 第 18 行；赋值在 builtin/checkout.c:2007–2016 和 2057–2065）：

| 选项 | checkout | switch | 起作用的地方（我读源码得到） |
|---|---|---|---|
| `accept_pathspec` | 1 | 0 | 1386、1475 行：switch 不接受路径参数 |
| `switch_branch_doing_nothing_is_ok` | 1 | 0 | 1642–1644 行：switch 没给目标就 `die` |
| `only_merge_on_switching_branches` | 0 | 1 | 1214 行：没写目标名时 switch 不做合并 |
| `implicit_detach` | 1 | 0 | 1646–1652 行：switch 到不是分支的名字要报错 |
| `can_switch_when_in_progress` | 1 | 0 | 1654 行：switch 在合并进行中直接拒绝 |
| `orphan_from_empty_tree` | 0 | 1 | 803、1199 行：`--orphan` 从空树开始 |
| `empty_pathspec_ok` | 1 | 0 | 1959 行 |
| `accept_ref`、`dwim_new_local_branch`、`overlay_mode` | 1、1、-1 | 1、1、-1 | 两边相同 |

gdb 只验证了 `git switch feature` 这一次：`checkout_main → checkout_branch → switch_branches → merge_working_tree`，同样 6 次 `twoway_merge`，路径顺序和 `checkout` 的相同，输出同样是 `Switched to branch 'feature'`（`D2-c-T2switch.log` 第 22–38 行；`D2-a-plain-g1-run1.log` 第 155–162 行）。表最后一列的作用是读源码的结论，这些分支我没有逐个挂调试器走；`git switch` 也没有单独跑完整的 strace。

### §5.9 用 98 行程序预测一次切换

结论：`05-mini-switch.py` 只用 `git read-tree` 手册里的两树规则表，读出当前提交、index、目标提交里每个路径的条目，加上「工作目录文件和 index 是否一致」，打印每个路径的动作。对 T2 到 T5，它预测的写入、新建目录、删除目录、带过去的改动、退出码都和真实 git 一致；唯一不同是它没有算「git 在替换一个已存在的文件之前先 unlink 它」。

核心是 `decide`（05-mini-switch.py:35） 函数，输入是 H（当前提交）、I（index）、M（目标）的条目和工作目录状态，输出动作和手册里的行号：

```python
# 05-mini-switch.py:35-53
def decide(H, I, M, wt):
    """返回 (动作, 手册行号, 原因)。wt 为 'clean'/'missing' 时视为和 index 一致(verify_uptodate 对不存在的文件放行)。"""
    same = lambda a, b: a is not None and b is not None and a == b
    ok = wt in ("clean", "missing")
    if I is not None:
        if H is None and M is None: return "keep", "4/5", "只在 index 里"
        if H is None:                                           # M 存在
            return ("keep", "6/7", "index 已等于目标") if same(I, M) else ("refuse", "8/9", "index 里的新增和目标不同")
        if M is None:                                           # H 存在
            if same(I, H): return ("remove", "10", "目标里没有") if ok else ("refuse", "11", "要删除的文件有本地修改")
            return "refuse", "12/13", "index 和当前提交不同, 目标要删除"
        if same(H, M): return "keep", "14/15", "两个提交里相同: 保持 index, 工作区文件不动"
        if same(I, M): return "keep", "18/19", "index 已等于目标"
        if same(I, H): return ("write", "20", "目标版本替换当前版本") if ok else ("refuse", "21", "要替换的文件有本地修改")
        return "refuse", "16/17", "index 与两个提交都不同"
    if H is None and M is not None:                             # 行 1
        return ("refuse", "1+absent", "工作区有未跟踪的同名文件会被覆盖") if wt == "untracked-present" else ("write", "1", "目标新增")
    if H is not None and M is None: return "keep", "2", "index 里已暂存删除, 保持"
    return ("keep", "3", "两提交相同, 保持 index 的暂存删除") if same(H, M) else ("refuse", "3", "暂存删除但两提交不同")
```

程序全长 98 行（事实记录里写的是 96 行，我用 `wc -l` 数是 98）。读取只靠 `git ls-tree -r`、`git ls-files -s` 和 `git hash-object`；动作有四种：保持（keep）、写入（write）、删除（remove）、拒绝（refuse）。「clean」在这里用 `hash-object` 的结果和 index 里的对象名比，真实 git 用的是 lstat 和 `ie_match_stat`，两者在这几个用例里结果相同，但原理不同。这个程序不处理子模块、符号链接、目录和文件冲突、稀疏检出、unmerged 条目、`-m` 和 `-f`。

![程序在 T2 上的预测：6 个路径的 H、I、M、工作目录状态、动作、手册行号，以及写入、删除、建目录、删目录的预测](pics/05-shot-ex2-mini-predict.svg)

从图上看：`README.md`、`src/util.c`、`src/util.h` 是 14/15 行，保持；`docs/guide.md` 是第 10 行，删；`src/main.c` 是第 20 行，写；`src/net/socket.c` 是第 1 行，写；预测要删的目录是 `docs`，要建的目录是 `src/net`（`D2-e-mini.log` 第 5–21 行）。

和真实 git 对照（`D2-e-mini.log`，真实命令用 strace 记系统调用，`05-deep-ex2-compare.py` 比较）：

| 用例 | 程序的预测 | git 实际 | 一致吗 | 日志行 |
|---|---|---|---|---|
| T2 | 写 `src/main.c`、`src/net/socket.c`；删 `docs/guide.md`；删目录 `docs`；建目录 `src/net` | 写入、删目录、建目录相同；unlink 的是 `docs/guide.md` 和 `src/main.c` | 除 unlink 集合外一致 | 33–38 |
| T3 | 写 `docs/guide.md`、`src/main.c`；删 `src/net/socket.c`；删目录 `src/net`；建目录 `docs` | 同样，unlink 的是 `src/main.c` 和 `src/net/socket.c` | 除 unlink 集合外一致 | 74–79 |
| T4 | 拒绝 `src/main.c`，退出码 1，不写不删 | 退出码 1，没写没删，信息里的文件名相同 | 全部一致 | 115–121 |
| T5 | 同 T2，带过去 `README.md` | 同 T2，stdout 是 `M	README.md` | 除 unlink 集合外一致 | 159–164 |

不一致的原因：git 在 `checkout_entry_ca` 的 577 行把已存在的 `src/main.c` 先 unlink 再新建（§5.3.6），所以真实的 unlink 集合 = 程序预测的删除 + 程序预测要替换的已存在文件。程序在「写入」一栏用 `[file exists now: git replaces it]` 标出了这些文件（`D2-e-mini.log` 第 16 行），只是没有把它们算进删除。我没有为了让两边一致去改程序。

### §5.10 这一例动了什么、没动什么

结论：建分支只写引用；切分支读对象库、重写 index、改引用、改工作目录；被拒绝的切换只留下一个创建又删除的 `index.lock`。三次命令都没有写任何对象，对象库的个数始终是 17。

| 命令 | 对象库 | index | 引用 | 工作目录 |
|---|---|---|---|---|
| `git branch topic2`（T1） | 读 1 个提交对象（打开 2 次）；不写 | 不读，不创建 `index.lock` | 新增 `refs/heads/topic2`（41 字节）和 `logs/refs/heads/topic2`（151 字节）；HEAD、`logs/HEAD` 和别的分支不变 | 不动 |
| `git checkout feature`（T2） | 读 2 个提交对象、6 个目录对象、2 个文件对象；不写 | 创建 `index.lock`，读入，刷新，重写成 5 项（493 加 20 字节），改名成 `index` | 重写 `HEAD`（24 字节），往 `logs/HEAD` 追加 163 字节；两个分支文件不变 | 删 `docs/guide.md` 和空目录 `docs`；换 `src/main.c`；建 `src/net/` 和 `socket.c`；另 3 个文件不动 |
| `git checkout feature` 被拒绝（T4） | 读提交对象和 6 个目录对象；不读文件对象；不写 | 创建 `index.lock`，读入，退出时删掉；`index` 不变 | 不变 | 不变 |

依据：T1 见 §5.2；T2 见 §5.3（`D2-b-T2.log` 第 30–140 行，`D2-a-plain-g1-run1.log` 第 147–154 行）；T4 见 §5.5（`D2-b-T4.log` 第 62–89 行）。这三种命令分别对应第三篇 §9 里「建分支」「切分支」两站，这里补出了每一样结构里具体哪个文件、哪个函数。

## §6 例三：merge 和 rebase，同一段分叉历史各做一遍

结论：同一段分叉的历史，`git merge topic` 做一次三方合并，建一个有两个父提交的提交；`git rebase main` 把 topic 上的两个提交各重做一遍，每个新提交只有一个父提交。两条命令的入口函数、共同祖先的来源、动的引用都不同，但最后都落到同一个函数 `merge_ort_nonrecursive_internal`（merge-ort.c:5231），而且得到同一个根目录对象 `76926bd`。快进是第三种情形，合并代码一行都不进。

本节的实验在实验虚拟机里做：每次都从同一个原始仓库复制一份新的，时间固定，所以对象名每次相同（`D3-a-plain.log` 与 `D3-a-plain-run2.log` 逐字节相同，见 `D3-a-diff.log`）。调试器日志（`D3-c-merge.log`、`D3-c-rebase.log`）里的内存地址每次不同，对象名不变。两条命令各用调试器跟了一遍，另外用 strace 单独记录了写文件的顺序（`D3-b-merge.log`、`D3-b-rebase.log`）。

### §6.1 例子：分叉的历史和要用到的名字

结论：仓库里有两条分叉的线：main 从 B 往后有 M1、M2，topic 从 B 往后有 T1、T2。四个有改动的提交各改一个地方，只有 `src/main.c` 被两边都改了，而且改的是文件的两端，所以能自动合并。后面用到的所有对象名都在下面三张表里。

![同一段分叉历史：合并前、merge 之后、rebase 之后](pics/05-ex3-history.svg)

从图上能读出：

1. 合并前 main 指向 M2（`4f4995a`），topic 指向 T2（`8b65486`），两条线的共同祖先是 B（`b945320`）。
2. merge 之后 main 指向新提交 `9d364d2`，它有两个父提交 M2 和 T2；topic 不动，T1、T2 仍在原处。
3. rebase 之后 topic 指向 `9aaa672`，线性地接在 M2 后面；main 不动；旧的 T1、T2 不再被任何分支包含。
4. 两种做法的最后一个提交，目录对象是同一个 `76926bd`。

提交和它们改了什么（`D3-0-setup.log` 第 3–9 行、第 66–70 行；改动内容见第 26–64 行）：

| 名字 | 提交 | 根目录对象 | 这个提交改了什么 |
|---|---|---|---|
| B | `b945320` | `f6490b8` | 共同祖先，含 README.md、docs/guide.md、src/main.c、src/util.c、src/util.h |
| M1 | `cc94b12` | `7b5ea03` | 改 README.md |
| M2 | `4f4995a` | `d27157b` | 在 src/main.c 的 `return 0;` 前加 `puts("done");` |
| T1 | `06dd411` | `7840954` | 在 src/main.c 开头加 `#include <stdlib.h>` |
| T2 | `8b65486` | `b602c27` | 新增 src/extra.c（4 行） |

`src/main.c` 的三个版本，也就是三方合并的三个输入（`D3-0-setup.log` 第 26–64 行；大小 102、120、122 字节见 `D3-c-merge.log` 第 231 行）：

| 版本 | 文件对象 | 大小 | 内容与 B 相比 |
|---|---|---|---|
| 在 B | `703de1c` | 102 字节 | 原版 |
| 在 M2（我方） | `b88bb1b` | 120 字节 | 末尾多一行 `puts("done");` |
| 在 T1 和 T2（对方） | `33971ba` | 122 字节 | 开头多一行 `#include <stdlib.h>` |

其余路径用到的名字（`D3-c-merge.log` 第 158–206 行）：README.md 在 B 是 `b303e74`，在 M2 是 `1c42d6b`；docs 目录对象三边都是 `dcd15e9`；src 目录对象在 B、M2、T2 分别是 `9e24f9d`、`cfc5bb8`、`4d7bfd0`；src/util.c 是 `1d32fe6`，src/util.h 是 `6295ab9`，三边相同；src/extra.c 只在 T2 里，是 `184c0e1`。

两条命令之前和之后，磁盘上是什么样：

| | 开始前 | merge 之后 | rebase 之后 |
|---|---|---|---|
| 当前分支 | main | main | topic |
| main 文件 | `4f4995a` | `9d364d2` | `4f4995a` |
| topic 文件 | `8b65486` | `8b65486` | `9aaa672` |
| 松散对象数 | 26 | 30 | 33 |
| ORIG_HEAD | 没有 | `4f4995a` | `8b65486` |

来源：`D3-a-plain.log` 第 12–19 行、第 51–59 行、第 168–176 行。

### §6.2 git merge topic：一次三方合并，一个有两个父提交的提交

结论：`git merge topic` 在 main 上只进合并代码一次：以共同祖先 B 的目录对象为 base、M2 的为 ours、T2 的为 theirs，同时走三棵目录树，能靠名字定下来的路径当场定下，只剩 `src/main.c` 读内容做三方合并，写出一个新的文件对象。结果树换进工作目录和 index 之后，建一个有两个父提交的提交，最后改 main 分支文件。

#### §6.2.1 调用链全貌

结论：从 `cmd_merge` 到最后改引用共 31 个可数的步骤，下表合并成 16 行。前 7 行是合并之前的判断（找共同祖先、判断能不能快进），中间 6 行是合并代码本身，后 3 行是写结果、建提交、改引用。

| 第几步 | 函数（文件:行） | 做什么 | 证据 |
|---|---|---|---|
| 1 | `cmd_merge`（builtin/merge.c:1362） | 入口，参数 `topic -m 'merge topic'` | `D3-c-merge.log` 第 50 行 |
| 2 | `collect_parents`（builtin/merge.c:1282）→ `get_merge_parent`（commit.c:1850） | 把名字 `topic` 解析成提交 `8b65486`，并记下用户写的名字 | 第 54–59 行 |
| 3 | `reduce_parents`（builtin/merge.c:1183）→ `paint_down_to_common`（commit-reach.c:53） | 检查对方的头是否互相包含，不是求共同祖先 | 第 60–71 行 |
| 4 | `repo_get_merge_bases`（commit-reach.c:490）→ `merge_bases_many`（:136） | 求 HEAD 和 topic 的共同祖先，结果只有 `b945320` | 第 72–94 行 |
| 5 | `refs_update_ref`（builtin/merge.c:1633） | 在做任何判断之前先写 `ORIG_HEAD` = `4f4995a` | 第 85–88 行 |
| 6 | 判断链（builtin/merge.c:1638–1654） | 已是最新为假，快进条件最后一项为假，所以不能快进 | 第 95–100 行 |
| 7 | `save_state`（builtin/merge.c:341） | 先起一个子进程 `git stash create` 备份；只有 strace 看到 | `D3-b-merge.log` 第 57 行 |
| 8 | `try_merge_strategy`（builtin/merge.c:788）→ `merge_ort_recursive`（merge-ort-wrappers.c:54） | 策略是 ort；检查 index 与 HEAD 一致后进入 ort | `D3-c-merge.log` 第 104–128 行 |
| 9 | `merge_incore_recursive`（merge-ort.c:5415）→ `merge_ort_internal`（:5299）→ `merge_ort_nonrecursive_internal`（:5231） | 只有一个共同祖先，直接进三棵树合并 | 第 129–150 行 |
| 10 | `collect_merge_info`（:1719）→ `traverse_trees`（tree-walk.c:434）→ `collect_merge_info_callback`（:1245） | 三棵树同时走，每个名字调一次回调，能定的当场定 | 第 151–206 行 |
| 11 | `process_entries`（:4483）→ `process_entry`（:4064） | 路径倒序处理，没定的路径在这里定 | 第 208–218 行、第 247–251 行 |
| 12 | `handle_content_merge`（:2161）→ `merge_3way`（:2089）→ `ll_merge`（merge-ll.c:406）→ `xdl_merge`（xdiff/xmerge.c:684） | src/main.c 的内容级三方合并，写出 `a11cb3a` | 第 219–246 行 |
| 13 | `write_tree`（:3825） | 写 src 目录对象 `5eef27b` 和根目录对象 `76926bd` | 第 252–291 行 |
| 14 | `merge_switch_to_result`（:4913）→ `checkout`（:4590）→ `unpack_trees`（unpack-trees.c:1883） | 两棵树（旧 HEAD、结果）换进 index 和工作目录；写 `AUTO_MERGE` | 第 292–329 行 |
| 15 | `finish_automerge`（builtin/merge.c:1013）→ `commit_tree`（commit.c:1541）→ `commit_tree_extended`（:1713） | 建提交 `9d364d2`，父提交 M2、T2 | 第 330–350 行 |
| 16 | `finish`（builtin/merge.c:480）→ `remove_merge_branch_state`（branch.c:829） | 改 HEAD 经符号引用落到 main；删临时文件 | 第 351–358 行 |

#### §6.2.2 找共同祖先，判断能不能快进

结论：`cmd_merge` 先用 `repo_get_merge_bases` 求出共同祖先 B（`b945320`，目录对象 `f6490b8`，只有一个），立刻把 ORIG_HEAD 写成 M2，然后才判断。快进要求共同祖先正好等于 HEAD；这里共同祖先是 B，HEAD 是 M2，不相等，所以走真正的合并。

先看这一段源码：

```c
/* builtin/merge.c:1633-1654 */
    refs_update_ref(get_main_ref_store(the_repository),
            "updating ORIG_HEAD", "ORIG_HEAD",
            &head_commit->object.oid, NULL, 0,
            UPDATE_REFS_DIE_ON_ERR);
...
    } else if (!remoteheads ||
         (!remoteheads->next && !common->next &&
          common->item == remoteheads->item)) {
...
    } else if (fast_forward != FF_NO && !remoteheads->next &&
            !common->next &&
            oideq(&common->item->object.oid, &head_commit->object.oid)) {
```

这一段是第 4 到第 6 步：

1. 1633–1636 行写 `ORIG_HEAD`，值是 `head_commit` 的对象名，此时还没有做任何判断。调试器里这次写入的值是 `4f4995a`，消息 `updating ORIG_HEAD`（`D3-c-merge.log` 第 85 行）。所以 ORIG_HEAD 在 merge 里是判断之前写的，不管后面快进、合并还是已是最新，它都已经在了；rebase 里它是什么时候写的，见 §6.4.3。
2. 1643–1645 行是「对方已经被包含」：只有一个对方、只有一个共同祖先、共同祖先就是对方。调试器里这一项为 0（第 96 行）。
3. 1652–1654 行是快进条件：`fast_forward != FF_NO`（值 1）、只有一个对方（1）、只有一个共同祖先（1）、共同祖先等于 HEAD（0）（第 97–100 行）。最后一项为 0，条件为假。

![调试器里：共同祖先是 b945320，快进条件的最后一项为 0](pics/05-shot-ex3-merge-bases.svg)

从图上看：`common` 是 `b945320`，它的目录对象是 `f6490b8`；`common->next` 为空，说明只有一个共同祖先；`HEAD` 是 `4f4995a`，两者不相等。

`repo_get_merge_bases` 经 `get_merge_bases_many_0`（commit-reach.c:423）、`merge_bases_many` 调到 `paint_down_to_common`（`D3-c-merge.log` 第 79–84 行）；第 60–71 行另有两次调用，调用者是 `reduce_parents`，那是检查对方的头有没有互相包含，不是求共同祖先。`paint_down_to_common` 的循环体我没有逐行读。

这对应 C2·版本要记来源：提交对象里记着父提交，求共同祖先只需要顺着父提交往回走，不需要别的记录（见 03-how.md §7.1）。

#### §6.2.3 进入合并代码：三棵树是哪三棵

结论：`try_merge_strategy` 设好两个标签，把共同祖先列表反转后交给 `merge_ort_recursive`；它经 `merge_incore_recursive` 和 `merge_ort_internal` 才到 `merge_ort_nonrecursive_internal`，拿到的三棵树是 base `f6490b8`、ours `d27157b`、theirs `b602c27`。我原先以为会直接进 non-recursive 入口，实际多了三层。

先看 ort 的第一个入口：

```c
/* merge-ort-wrappers.c:60-70 */
    struct tree *head = repo_get_commit_tree(opt->repo, side1);
    struct merge_result tmp;
    int show_msgs;

    if (unclean(opt, head))
        return -1;

    show_msgs = !!opt->verbosity;
    memset(&tmp, 0, sizeof(tmp));
    merge_incore_recursive(opt, merge_bases, side1, side2, &tmp);
    merge_switch_to_result(opt, head, &tmp, 1, show_msgs);
```

这是第 8 步。60 行取 ours 提交（M2）的目录对象；64 行的 `unclean` 先用一次一棵树的 `unpack_trees`（`oneway_diff`）检查 index 和 HEAD 一致，调试器里看到这一次 `len=1`（`D3-c-merge.log` 第 117–128 行）；69 行是合并本身，不写工作目录；70 行把结果换进工作目录和 index，见 §6.2.6。

参数从 `try_merge_strategy` 来：builtin/merge.c:824–825 设 `o.branch1` 为 `HEAD`、`o.branch2` 为用户写的名字 `topic`；827–828 行把共同祖先列表反转；832 行调用 `merge_ort_recursive`。调试器里看到 `side1`=`4f4995a`、`side2`=`8b65486`、`merge_bases` 只有一项 `b945320`（第 113–116 行）。

`merge_ort_internal`（merge-ort.c:5299）在 5321 行取出第一个共同祖先；没有祖先才用空树，有多个才先合成虚拟祖先，这里只有一个，所以直接用它（`D3-c-merge.log` 第 134 行）。5335–5338 行用 `strbuf_add_unique_abbrev` 把它的名字缩成 `b945320` 当标签。随后到 `merge_ort_nonrecursive_internal`，调试器打印：

1. base 目录对象 `f6490b8`（B 的）；
2. ours 目录对象 `d27157b`（M2 的）；
3. theirs 目录对象 `b602c27`（T2 的）；
4. 标签 `ancestor=b945320 branch1=HEAD branch2=topic`（第 147–150 行）。

我原先的预测：merge 进 ort 代码一次，参数是（base=B，ours=M2，theirs=T2），入口直接是 non-recursive。
实测：进合并代码一次、三棵树和预测一致（`D3-c-merge.log` 第 140–150 行），但入口是 `merge_ort_recursive`，经三层才到 `merge_ort_nonrecursive_internal`（第 109–150 行）。
结论改成：三棵树的预测成立；入口改成 `merge_ort_recursive`（merge-ort-wrappers.c:54）。rebase 才是直接进 non-recursive 入口，见 §6.4.4。

#### §6.2.4 同时走三棵树，先用名字把能定的定下来

结论：`collect_merge_info` 用 `traverse_trees` 同时走 base、ours、theirs 三棵目录树，每个名字调一次回调 `collect_merge_info_callback`。回调只比较对象名和模式，不读文件内容：README.md、docs、src/util.c、src/util.h 四个路径当场定案，docs 整个目录不再往下走；src、src/extra.c、src/main.c 记成「未定」，留给后面的 `process_entry`。

回调的前半段（1272–1280 行）先算三个布尔值，再按下面这段算 `match_mask`：

```c
/* merge-ort.c:1313-1319 */
    /* Determine match_mask */
    if (side1_matches_mbase)
        match_mask = (side2_matches_mbase ? 7 : 3);
    else if (side2_matches_mbase)
        match_mask = 5;
    else if (sides_match)
        match_mask = 6;
```

`names[0]`、`names[1]`、`names[2]` 依次是 base、ours、theirs 在当前名字下的项（merge-ort.c:1251–1256 的注释）。`side1_matches_mbase` 是「ours 和 base 的模式、对象名都相同」；`side2_matches_mbase` 是「theirs 和 base 相同」；`sides_match` 是「ours 和 theirs 相同」。`match_mask` 把它们压成一个数：7 是三边相同，3 是只有 theirs 改了，5 是只有 ours 改了，6 是两边改成一样，0 是三边都不同。这里的 mask 位是 1 表示 base 有、2 表示 ours 有、4 表示 theirs 有。

后半段是当场定案的几条捷径：

```c
/* merge-ort.c:1339-1345 */
    if (side1_matches_mbase && side2_matches_mbase) {
        /* mbase, side1, & side2 all match; use mbase as resolution */
        setup_path_info(opt, &pi, dirname, info->pathlen, fullpath,
                names, names+0, mbase_null, 0 /* df_conflict */,
                filemask, dirmask, 1 /* resolved */);
        return mask;
    }
```

1339–1344 行：三边都一样，直接用 base 的，不再往下看，目录也不会被递归（递归在 1412 行，在这个 `return` 之后，走不到）。1353 行：ours 与 theirs 相同且三边都是文件，取 ours。1367 行：ours 与 base 相同且三边都是文件，取 theirs。1376–1381 行是对称的一条：theirs 与 base 相同且三边都是文件，取 ours。每条捷径都只是 `setup_path_info` 记一下结果，最后一个参数 `1` 表示已定案。其余路径落到 1404 行，记成「未定」。

![调试器里：README.md 当场定案，docs 当场定案，src 记成未定](pics/05-shot-ex3-merge-callback.svg)

从图上看：README.md 的 `match_mask=5`，落在 1378 行；docs 的 `match_mask=7`，落在 1341 行；src 的三边对象名各不相同，`match_mask=0`，落在 1404 行。

七个路径的完整结果（`D3-c-merge.log` 第 158–206 行）：

| 路径 | mask（dirmask） | base / ours / theirs（前 7 位） | match_mask | 定案位置 | 结果 |
|---|---|---|---|---|---|
| README.md | 7（0） | `b303e74` / `1c42d6b` / `b303e74` | 5 | :1378 | 当场定案，取 ours |
| docs | 7（7） | `dcd15e9` 三边相同 | 7 | :1341 | 当场定案，整个目录不再走 |
| src | 7（7） | `9e24f9d` / `cfc5bb8` / `4d7bfd0` | 0 | :1404 | 未定，递归进入 |
| src/extra.c | 4（0） | 无 / 无 / `184c0e1` | 0 | :1404 | 未定，留给 `process_entry` |
| src/main.c | 7（0） | `703de1c` / `b88bb1b` / `33971ba` | 0 | :1404 | 未定，三边都不同 |
| src/util.c | 7（0） | `1d32fe6` 三边相同 | 7 | :1341 | 当场定案 |
| src/util.h | 7（0） | `6295ab9` 三边相同 | 7 | :1341 | 当场定案 |

读这张表：

1. docs 目录三边的目录对象名相同，所以连目录下的 docs/guide.md 都没有被访问：调试器里「同时走 3 棵树」只出现两次，一次是根目录，一次是 src（第 152 行、第 176 行），没有 docs/guide.md 的回调。这对应 C8·文件上万操作频繁：目录对象名一样就整棵跳过，工作量只和有变化的路径成正比。
2. 7 个路径里，三边对象名相同的有 3 个（docs、src/util.c、src/util.h），theirs 与 base 相同的另有 README.md，合起来 4 个。这对应 C1·相邻版本大多相同：相邻版本之间没变的东西，比较的代价只是比较名字。
3. src 目录三边都不同，所以要进去再走一次 `traverse_trees`（merge-ort.c:1484，第 176–182 行），里面的 util.c、util.h 又当场定案；真正需要读文件内容的只有 src/main.c。

回调之后，`detect_and_process_renames`（merge-ort.c:3539）返回 clean=1，没有改名要处理（第 207 行）。`process_entries`（merge-ort.c:4483）把路径倒序处理，也就是先处理目录下的文件、再处理目录本身，这样写目录对象时子目录对象已经有了（循环的顺序是 src/util.h、src/util.c、src/main.c、src/extra.c、src、docs、README.md，第 212–274 行）。

我原先的预测：README.md 和 src/extra.c 都在遍历回调里只靠名字定案。
实测：README.md 在回调里定案（:1378），src/extra.c 没有：它只有 theirs 有，`filemask=4`，没有一条捷径适用，落到 :1404，之后在 `process_entry` 的 `filemask == 4` 分支（merge-ort.c:4407–4412）直接取 theirs 的 `184c0e1`，仍然没读内容（`D3-c-merge.log` 第 183–188 行、第 247–251 行）。
结论改成：README.md 在回调里定案；src/extra.c 只靠名字定案，但定案的位置是 `process_entry`，不是回调。

#### §6.2.5 剩下的一个文件：内容级的三方合并

结论：`process_entry` 对 `src/main.c`（`filemask=7`，三边都有且都不同）调 `handle_content_merge`，它读出 base、ours、theirs 三个文件对象，交给 xdiff 的 `xdl_merge`，得到 140 字节的干净结果，当场写成松散对象 `a11cb3a`。两处改动一个在开头、一个在末尾，不重叠，所以没有冲突。

`handle_content_merge`（merge-ort.c:2161）里，真正做内容合并之前先有一层和回调里同样的名字比较：

```c
/* merge-ort.c:2225-2258 */
    if (oideq(&a->oid, &b->oid) || oideq(&a->oid, &o->oid))
        oidcpy(&result->oid, &b->oid);
    else if (oideq(&b->oid, &o->oid))
        oidcpy(&result->oid, &a->oid);
...
        if (!ret && record_object &&
            odb_write_object(the_repository->objects, result_buf.ptr, result_buf.size,
                     OBJ_BLOB, &result->oid)) {
```

2225–2228 行：ours 和 theirs 相同，或 ours 和 base 相同，取 theirs；theirs 和 base 相同，取 ours。这里三个对象名两两不同，三条都不成立，走到 2231 行的普通文件分支。2242 行调 `merge_3way`（merge-ort.c:2089），它在 2139–2141 行用 `read_mmblob` 把三个文件对象读进内存，再调 `ll_merge`（merge-ll.c:406）；`ll_merge` 经 `ll_xdl_merge`（merge-ll.c:103）调到 `xdl_merge`（xdiff/xmerge.c:684）。2257 行用 `odb_write_object` 把结果写成文件对象，`record_object` 为 1 时才写（merge-ort.c:4327–4328）。

调试器里看到的值：

1. `process_entry` 收到 `path=src/main.c filemask=7 match_mask=0`，`stages[0..2]` 依次是 `703de1c`、`b88bb1b`、`33971ba`（`D3-c-merge.log` 第 215–218 行）。
2. `ll_merge` 的参数里，三个标签是 `b945320`、`HEAD`、`topic`（第 226 行）。它们是冲突标记里用的名字，§6.6 里 README.md 的 `<<<<<<< HEAD`、`>>>>>>> topic` 就是它们。
3. `xdl_merge` 收到的三个输入大小：base 102 字节、ours 120 字节、theirs 122 字节（第 231 行）。
4. 结果是 140 字节，`merge_status=0`，也就是干净；结果对象 `a11cb3a`，模式 100644（第 237–246 行）。

![调试器里：三个输入的对象名、xdl_merge 的输入大小、写出 140 字节的 a11cb3a](pics/05-shot-ex3-merge-content.svg)

从图上看：写对象的调用栈是 `write_loose_object` ← `odb_write_object` ← `handle_content_merge`（merge-ort.c:2257），也就是内容合并的结果在这一步就落盘了，不等到最后写树。

140 = 102 + 18 + 20：ours 比 base 多 18 字节，theirs 多 20 字节，结果两处改动都在；这个算式是我事后验算的。`xdl_merge` 内部怎么找出不重叠的改动，我没有读。合并后的文件开头有 `#include <stdlib.h>`，末尾有 `puts("done");`（`D3-a-plain.log` 第 84–94 行）。

#### §6.2.6 写出结果的目录对象，再把结果换进工作目录和 index

结论：`process_entries` 倒序处理时，每处理完一个目录就写它的目录对象：先写 src（4 项，137 字节，`5eef27b`），最后写根（3 项，98 字节，`76926bd`）。合并代码的结果只是这个根目录对象的名字；把它换进 index 和工作目录的是 `checkout`，它又调 `unpack_trees`，这次是两棵树：旧 HEAD 的 `d27157b` 和结果 `76926bd`。

src 的 4 项是 util.h、util.c、main.c（`a11cb3a`）、extra.c（`184c0e1`）；根的 3 项是 src（`5eef27b`）、docs（`dcd15e9`）、README.md（`1c42d6b`）（`D3-c-merge.log` 第 252–289 行）。`write_tree`（merge-ort.c:3825）由 `write_completed_directory`（:3882）调用，在 :3859 写对象。`process_entries` 结束时 `working_tree_oid` 是 `76926bd`，`clean=1`（第 290–291 行）。

`merge_switch_to_result`（merge-ort.c:4913）里的 `checkout` 是这样换的：

```c
/* merge-ort.c:4620-4629 */
    unpack_opts.fn = twoway_merge;
...
    ret = unpack_trees(2, trees, &unpack_opts);
```

4620 行把 `unpack_opts.fn` 设成 `twoway_merge`，4616–4617 行 `update` 和 `merge` 为 1，所以 index 和工作目录都要改；4629 行传入的两棵树是 `prev`（旧 HEAD 的目录对象 `d27157b`）和 `next`（结果 `76926bd`）。`unpack_trees` 本身和 `twoway_merge` 在 §5.3 讲过，这里只看这一次的结果：

1. README.md、docs/guide.md、src/util.c、src/util.h 三者相同（index、旧树、新树），不动（`D3-c-merge.log` 第 310–311 行、第 321–322 行）。
2. src/extra.c：index 没有，旧树没有，新树有 `184c0e1`，新增。
3. src/main.c：index 与旧树都是 `b88bb1b`，新树 `a11cb3a`，更新（第 319–320 行）。
4. 工作目录里 `write_entry`（entry.c:285）只写了 src/extra.c 和 src/main.c 两个文件（第 323–324 行）。

注意 docs/guide.md 在这里又出现了：这一步是按 index 里的路径逐项比较，和 §6.2.4 里按目录对象名整棵跳过是两套机制。接着 `merge_switch_to_result` 在 :4946 把引用 `AUTO_MERGE` 写成 `76926bd`（第 325–327 行，它指向的是目录对象），`try_merge_strategy` 在 builtin/merge.c:841 把 index 落盘，返回 0。

#### §6.2.7 建提交、改分支

结论：合并代码返回后，`finish_automerge` 从 index 重新算一次目录对象（还是 `76926bd`，没有新对象），再调 `commit_tree`，父提交链表里第一个是 M2、第二个是 T2，写出提交对象 `9d364d2`（258 字节）；`finish` 把 HEAD 经符号引用落到 main，reflog 里记 `merge topic: Merge made by the 'ort' strategy.`。

```c
/* builtin/merge.c:1024-1034 */
    write_tree_trivial(result_tree);
    free_commit_list(common);
    parents = remoteheads;
    if (!head_subsumed || fast_forward == FF_NO)
        commit_list_insert(head, &parents);
    prepare_to_commit(remoteheads);
    if (commit_tree(merge_msg.buf, merge_msg.len, result_tree, parents,
            &result_commit, NULL, sign_commit))
        die(_("failed to write commit object"));
    strbuf_addf(&buf, "Merge made by the '%s' strategy.", wt_strategy);
    finish(head, remoteheads, &result_commit, buf.buf);
```

1. 1024 行 `write_tree_trivial` 从 index 重算目录对象，调试器里仍是 `76926bd`，在第 334 行之后到第 343 行之间没有 `write_loose_object`，所以没有写新对象。
2. 1026–1028 行：先把对方的头放进 `parents`，再在最前面插入 HEAD。`commit_tree` 收到的 `parents` 是两项，#1 是 `4f4995a`（main、ours），#2 是 `8b65486`（topic、theirs）（第 339–340 行）。
3. 1029 行 `prepare_to_commit` 写出 `MERGE_HEAD`、`MERGE_MODE`、`MERGE_MSG`，供钩子和编辑器用（`D3-b-merge.log` 第 125–128 行，写在引用更新之前）。
4. 1030 行 `commit_tree`（commit.c:1541）→ `commit_tree_extended`（commit.c:1713）：`author` 和 `committer` 都传 NULL，函数用当前身份和环境变量里的时间，所以两行都是 `lab <lab@example.invalid> 1795313340 +0800`（`D3-c-merge.log` 第 342 行；`D3-a-plain.log` 第 67–74 行）。
5. 1034 行 `finish`（builtin/merge.c:480）→ `refs_update_ref`（builtin/merge.c:501）：对 `HEAD` 写新值，`HEAD` 是符号引用，实际改的是 `refs/heads/main`，`4f4995a` → `9d364d2`（第 351–354 行）。reflog 在 `logs/HEAD` 和 `logs/refs/heads/main` 各加一行；`logs/refs/heads/topic` 不动（`D3-a-plain.log` 第 101–112 行）。
6. 1037 行 `remove_merge_branch_state`（branch.c:829）删掉 `MERGE_HEAD`、`MERGE_MSG`、`MERGE_MODE`、`AUTO_MERGE`（`D3-b-merge.log` 第 175–186 行）；`ORIG_HEAD` 留下，是 `4f4995a`。

这对应 C5·历史必然分叉：分叉的两条线在提交对象里只留下一个有两个父提交的提交（03-how.md §7.4 讲过同一个文件不同行的合并；合并这个做法怎么来的见 04-origin.md §10.6、§10.7）。`9d364d2` 的内容（`D3-a-plain.log` 第 67–74 行）：

```
tree 76926bd11f6b9bf3472021e1eb21e088d48c8544
parent 4f4995a6a9f2280bbd22a9d79364bcbe79bcef1c
parent 8b65486821c56cbdf0761d9f5044d5bb9512fc04
author lab <lab@example.invalid> 1795313340 +0800
committer lab <lab@example.invalid> 1795313340 +0800

merge topic
```

这条命令动了三样结构和工作目录：对象库新增 4 个对象（文件对象 `a11cb3a`、目录对象 `5eef27b` 和 `76926bd`、提交对象 `9d364d2`，26 → 30，`D3-a-plain.log` 第 95–100 行）；index 改了两项（extra.c 新增、main.c 更新）并落盘；引用里 `refs/heads/main` 前进，`ORIG_HEAD` 新建，`AUTO_MERGE` 出现又消失；工作目录写了 src/extra.c 和 src/main.c。没动的：`refs/heads/topic`、`.git/HEAD` 的内容（仍是 `ref: refs/heads/main`）、README.md（它在 M1 就已经在工作目录里）。过程中还有子进程：`git stash create`（`D3-b-merge.log` 第 57 行）和 `git maintenance run --auto --no-quiet --detach`（第 148 行）。

### §6.3 快进：合并代码一行都不进

结论：main 停在 B、topic 在 T2 上，也就是 main 的提交正是 topic 的祖先时，`git merge topic` 走 `cmd_merge` 里的快进分支：只调 `checkout_fast_forward` 换工作目录和 index，再改 main 分支文件。调试器里合并代码和写对象的函数一次都没有触发，松散对象数 26 → 26。

这一节用的仓库是把例子里的仓库复制一份、把 main 重置到 B（`b945320`）得到的，topic 仍是 T2（`8b65486`）（`D3-d-ff.log` 第 7–11 行）。命令仍是 `git merge topic -m 'merge topic'`。快进分支的入口在 §6.2.2 已经读过，条件是 1652–1654 行；这次四项都成立，值是 1、1、1、1（`D3-d-ff.log` 第 123 行），进入分支（builtin/merge.c:1676–1686）之后：

1. 1676 行 `checkout_fast_forward`（merge.c:52）：在 merge.c:103 调 `unpack_trees`，两棵树是 B 的和 T2 的，`fn` 是 `twoway_merge`（`D3-d-ff.log` 第 124–131 行）。这和 §6.2.6 里 `checkout` 的做法相同：两棵树比较，只改不同的路径。
2. `write_entry` 写了 src/extra.c（`184c0e1`）和 src/main.c（`33971ba`）两个工作目录文件（第 132–133 行）。
3. 1685 行 `finish`（builtin/merge.c:480）：`refs_update_ref` 对 `HEAD` 写 `8b65486`，旧值 `b945320`，消息 `merge topic: Fast-forward (no commit created; -m option ignored)`（第 134–138 行）。
4. 1686 行 `remove_merge_branch_state` 只试着删 `MERGE_HEAD`、`AUTO_MERGE` 等，这次文件本来就不存在（`ENOENT`，第 90–98 行）。

![快进之前和之后：命令输出、两个分支文件、对象列表对比、reflog 一行](pics/05-shot-ex3-ff.svg)

从图上看：命令输出是 `Fast-forward (no commit created; -m option ignored)`；之后 main 和 topic 都是 `8b65486`；`ORIG_HEAD` 是 `b945320`；对象列表前后相同，所以「没有任何新对象」。

调试器里的对照（断点清单在 `05-deep-ex3-ff.gdb` 第 3–92 行）：命中的是 `cmd_merge`、`checkout_fast_forward`、`unpack_trees`（`len=2`、`twoway_merge`）、`write_entry` 两次、`finish`、`refs_update_ref`；没有命中的是 `try_merge_strategy`、`merge_ort_recursive`、`merge_ort_nonrecursive_internal`、`commit_tree`、`write_loose_object`、`write_tree`、`handle_content_merge`。

来源：`D3-d-ff.log` 第 117–146 行里只有前一组停靠点；后一组七个函数都设了断点，一次也没触发。strace 里 `objects/` 下唯一的 `O_CREAT` 是子进程 `git maintenance run --auto` 的 `objects/maintenance.lock`，不是对象文件（第 85 行、第 100 行）。

磁盘上：`refs/heads/main` 从 `b945320` 变成 `8b65486`；`ORIG_HEAD` 是 `b945320`；`logs/HEAD` 和 `logs/refs/heads/main` 各加一行；你写的 `-m 'merge topic'` 被丢弃；没有 `MERGE_HEAD`、`AUTO_MERGE`，也没有 `git stash create` 子进程。main 指向的提交的目录对象是 `b602c27`，和 topic 的相同（`D3-d-ff.log` 第 27–54 行）。这和 03-how.md §7.2 里「fast-forward 不新建任何对象」的结果一致，这里补上的是：函数层面，合并代码根本没有被调用。

### §6.4 git rebase main：一次搬一个提交，每个新提交一个父提交

结论：`git rebase main` 默认走 sequencer 这套实现：先列出待办清单（T1、T2 两行 `pick`），把 HEAD 分离着挪到 main 的 M2 上，然后对每个 `pick` 做一次三方合并加一次建提交：base 是被搬提交的父提交，ours 是当前 HEAD，theirs 是被搬的提交，新提交只有一个父提交、作者行照抄。两次都进同一个 non-recursive 入口；全部搬完才把 topic 分支文件指到新末端，再把 HEAD 挂回 topic。

#### §6.4.1 调用链全貌

结论：从 `cmd_rebase` 到收尾共 27 个可数的步骤，合成 16 行。第 1–9 行在重放之前：定三个提交、列清单、挪 HEAD；第 10–14 行是第一次 pick；第 15 行是第二次 pick（同样的几步）；第 16 行收尾。

| 第几步 | 函数（文件:行） | 做什么 | 证据 |
|---|---|---|---|
| 1 | `cmd_rebase`（builtin/rebase.c:1087） | 入口，参数 `main` | `D3-c-rebase.log` 第 49 行 |
| 2 | `lookup_commit_reference_by_name`（commit.c:90），调用处 :1644、:1713、:1741 | 依次解析 upstream 名字 `main`、`HEAD`、onto 名字 `main` | 第 53–64 行 |
| 3 | builtin/rebase.c:1779 | 三个提交名齐了：upstream、onto、orig_head | 第 70–75 行 |
| 4 | `can_fast_forward`（builtin/rebase.c:885） | 共同祖先不等于 onto，返回 0，不能整体快进 | 第 76–78 行 |
| 5 | `run_specific_rebase`（:731）→ `run_sequencer_rebase`（:337）→ `do_interactive_rebase`（:284） | 选 sequencer 后端，编辑器设成 `:` | 第 79–84 行 |
| 6 | `get_revision_ranges`（:237）→ `sequencer_make_script`（sequencer.c:6055） | 用 `upstream...orig_head` 列出要搬的提交，生成待办文本 | 第 85–95 行 |
| 7 | `init_basic_state`（builtin/rebase.c:264）→ `write_basic_state`（sequencer.c:3289） | 建 `.git/rebase-merge/`，写几个小文件 | 第 96–97 行 |
| 8 | `complete_action`（sequencer.c:6455）→ `skip_unnecessary_picks`（:6290）→ `todo_list_write_to_file`（:6531） | 过编辑器、略过不必要的 pick（这里一条都没略过）、写待办文件 | 第 98–108 行 |
| 9 | `checkout_onto`（sequencer.c:4804）→ `reset_head`（reset.c:89） | HEAD 分离着挪到 M2；写 `ORIG_HEAD`；工作目录换成 M2 的 | 第 109–132 行 |
| 10 | `pick_commits`（sequencer.c:4938）→ `pick_one_commit`（:4879）→ `do_pick_commit`（:2249） | 进入循环，第一次取 T1；快进捷径为假 | 第 138–198 行 |
| 11 | `do_recursive_merge`（sequencer.c:744）→ `merge_incore_nonrecursive`（merge-ort.c:5389）→ `merge_ort_nonrecursive_internal`（:5231） | 三棵树：T1 的父提交、当前 HEAD、T1 | 第 199–213 行 |
| 12 | 回调 → `process_entry` → `handle_content_merge`（:2161） | src/main.c 做内容合并，得 `a11cb3a`；写 `0dfbf55`、`a579997` | 第 214–243 行 |
| 13 | `merge_switch_to_result`（:4913）→ `checkout` → `unpack_trees` | 把结果换进 index 和工作目录；写 `AUTO_MERGE`、`CHERRY_PICK_HEAD` | 第 244–258 行 |
| 14 | `do_commit`（sequencer.c:1710）→ `try_to_commit`（:1519）→ `commit_tree_extended`（commit.c:1713）→ `update_head_with_reflog`（sequencer.c:1257） | 建 T1'（`43f3e3f`），挪分离的 HEAD | 第 259–276 行 |
| 15 | 第二次 pick，第 10–14 步再做一遍 | T2：三棵树不同，src/main.c 不再需要内容合并；建 T2'（`9aaa672`） | 第 277–357 行 |
| 16 | `refs_update_ref`（sequencer.c:5092）、`refs_update_symref`（:5100）、`sequencer_remove_state`（:427） | topic 指到 T2'；HEAD 挂回 topic；删 `rebase-merge/` | 第 358–375 行 |

#### §6.4.2 定三个提交，列出待办清单

结论：没有写 `--onto`，所以 onto 就是 upstream，都是 main 的 `4f4995a`；orig_head 是 topic 当前的 `8b65486`。`sequencer_make_script` 用 `4f4995a...8b65486` 这个范围列出 T1、T2，写成两行 `pick`；`init_basic_state` 同时建出 `.git/rebase-merge/` 目录。

![调试器里：upstream、onto、orig_head 三个名字，共同祖先，can_fast_forward 返回 0](pics/05-shot-ex3-rebase-names.svg)

从图上看：`upstream` 和 `onto` 都是 `4f4995a`；`orig_head` 是 `8b65486`；`branch_base` 是 `b945320`；`options.type=1` 即 `REBASE_MERGE`。

整体快进的条件（`can_fast_forward`，builtin/rebase.c:885）里，895–896 行的第一道比较是共同祖先要等于 onto；这里共同祖先 `b945320` 不等于 onto `4f4995a`，直接跳到结尾返回 0（`D3-c-rebase.log` 第 76–78 行）。所以不会整体快进。`run_specific_rebase`（builtin/rebase.c:731）里 `opts->type == REBASE_MERGE`，走 sequencer，不是 `git am`；735–738 行把 `GIT_SEQUENCE_EDITOR` 设成 `:`，也就是编辑待办清单时什么都不改（第 79–84 行）。

待办清单有三个版本：

1. 内存里，`sequencer_make_script`（sequencer.c:6055）返回后：`pick 06dd411ce16b…` 和 `pick 8b65486821c5…`（完整 40 位名字），后面 `# ` 加提交说明；这时磁盘上还没有 `rebase-merge` 目录（`D3-c-rebase.log` 第 91–95 行）。范围字符串是三个点的 `4f4995a...8b65486`（第 90 行）。
2. 在 `todo_list_write_to_file`（sequencer.c:6531）的断点处，磁盘上已有的文件里是 7 位名字：`pick 06dd411 # T1: include stdlib`、`pick 8b65486 # T2: add extra`（第 105–108 行）。
3. 进入 `pick_commits` 时，`git-rebase-todo` 里又是 40 位名字加说明（第 145–147 行），另有 `git-rebase-todo.backup`，内容是同样两行加一大段命令说明的注释（第 148–181 行）。两种写法是两次写入造成的，这是读源码得到的，没有在调试器里逐步跟：`edit_todo_list` 在 rebase-interactive.c:125–126 先写一份带 `TODO_LIST_SHORTEN_IDS` 标志的清单，名字缩成 7 位，后面附命令说明，这一份是给人在编辑器里改的；:130–132 再写一份 `.backup`，名字是 40 位。编辑器关掉之后，`complete_action` 在 sequencer.c:6517–6519 把名字展开回 40 位（那里的注释是 `Expand the commit IDs`），6531–6532 去掉这个标志再写一次。第 2 条的断点停在 6531 行、第二次写入之前，所以那时磁盘上还是 7 位的那一份。

`.git/rebase-merge/` 里此刻的文件（第 142–189 行）：`drop_redundant_commits`（空）、`end`（内容 `2`）、`git-rebase-todo`、`git-rebase-todo.backup`、`head-name`（`refs/heads/topic`）、`interactive`（空）、`no-reschedule-failed-exec`（空）、`onto`（`4f4995a…`）、`orig-head`（`8b65486…`）。strace 里这些文件先建出来，每次要改待办清单都是先写 `git-rebase-todo.lock` 再改名（`D3-b-rebase.log` 第 96–113 行）。这些文件加起来记下了「在把谁搬到哪里、搬到第几个」，所以进程被打断后 `git rebase --continue` 能接着做；这对应 C9·随时会被打断，是我的解读，日志没有直接验证中断恢复。

`skip_unnecessary_picks`（sequencer.c:6290）在写清单之前，把清单开头「父提交就是当前基点」的 pick 整段略过，因为那样的提交不用重做（sequencer.c:6312–6315 比较父提交和基点）。这里 T1 的父提交是 `b945320`，当前基点是 onto `4f4995a`，不相等，循环在 6314 行 `break`，一条都没略过（`D3-c-rebase.log` 第 102–104 行）。

我原先的预测：待办清单是两行 `pick <名字> <说明>`。
实测：每行是 `pick <40 位名字> # <说明>`，说明前有 `# `；磁盘上另有 `.backup` 文件和一大段注释；断点处还见过 7 位名字的写法（`D3-c-rebase.log` 第 92–93 行、第 106–107 行、第 146–147 行）。
结论改成：待办是两行 `pick <名字> # <说明>`。给人编辑的那一份名字是 7 位，编辑完之后重写成 40 位，之后执行用的是 40 位的这一份；旁边还有一个带注释的 `.backup`。

#### §6.4.3 先把 HEAD 挪到目标上

结论：重放之前，`checkout_onto` 调 `reset_head`，把 HEAD 分离着挪到 onto（M2，`4f4995a`），同时把工作目录和 index 换成 M2 的，并把 `ORIG_HEAD` 写成 topic 原来的头 `8b65486`。`ORIG_HEAD` 是在这一步、也就是开始的时候写的，不是结束的时候。

```c
/* sequencer.c:4808-4817 */
    struct reset_head_opts ropts = {
        .oid = onto,
        .orig_head = orig_head,
        .flags = RESET_HEAD_DETACH | RESET_ORIG_HEAD |
                RESET_HEAD_RUN_POST_CHECKOUT_HOOK,
        .head_msg = reflog_message(opts, "start", "checkout %s",
                       onto_name),
        .default_reflog_action = sequencer_reflog_action(opts)
    };
    if (reset_head(r, &ropts)) {
```

`ropts.flags` 是三个标志相或：`RESET_HEAD_DETACH`（1，分离 HEAD）、`RESET_HEAD_RUN_POST_CHECKOUT_HOOK`（4）、`RESET_ORIG_HEAD`（16），合起来 `0x15`；`head_msg` 是 `rebase (start): checkout main`（`D3-c-rebase.log` 第 113 行）。`reset_head` 里的顺序是：

```c
/* reset.c:52-70 */
            refs_update_ref(get_main_ref_store(the_repository),
                    reflog_orig_head, "ORIG_HEAD",
                    orig_head ? orig_head : head,
                    old_orig, 0, UPDATE_REFS_MSG_ON_ERR);
...
    if (!switch_to_branch)
        ret = refs_update_ref(get_main_ref_store(the_repository),
                      reflog_head, "HEAD", oid, head,
                      detach_head ? REF_NO_DEREF : 0,
                      UPDATE_REFS_MSG_ON_ERR);
```

1. 先 `unpack_trees`（reset.c:161），两棵树、`twoway_merge`：旧树是 T2 的，新树是 M2 的（第 118–124 行）。写出 README.md（`1c42d6b`）和 src/main.c（`b88bb1b`）；strace 里还看到删除 src/extra.c，因为 M2 里没有它（`D3-b-rebase.log` 第 129–137 行）。这一次和 §5.3 是同一套机制。
2. 再 reset.c:52 写 `ORIG_HEAD` = `8b65486`，消息 `rebase: updating ORIG_HEAD`（`D3-c-rebase.log` 第 125–128 行）。
3. 最后 reset.c:67 写 `HEAD` = `4f4995a`，旧值 `8b65486`；第 69 行 `detach_head` 为真所以带 `REF_NO_DEREF`，也就是直接改 HEAD 文件本身，不经过 topic 分支文件（第 129–132 行）。

我原先的预测：`ORIG_HEAD` 在 rebase 结束时写。
实测：`ORIG_HEAD` 在 `reset_head`（reset.c:52）里写，那是重放开始之前，值是 topic 的旧头 `8b65486`（`D3-c-rebase.log` 第 125–128 行）；之后到结束都没有再写，结束时读到的仍是 `8b65486`（第 369 行）。
结论改成：rebase 里 `ORIG_HEAD` 在开始时写，用来记「动手之前的头」。merge 里是在判断之前写（§6.2.2），两者都是动手之前就写好。

#### §6.4.4 搬第一个提交 T1

结论：`do_pick_commit` 先试快进捷径：T1 的父提交是 B，当前 HEAD 是 M2，不相等，所以不能直接把 T1 接过来。于是 `do_recursive_merge` 以 T1 的父提交（B）的目录对象为 base、当前 HEAD（M2）的为 ours、T1 的为 theirs，直接进 `merge_incore_nonrecursive`，src/main.c 做内容合并得 `a11cb3a`，建出只有一个父提交 M2、作者行照抄 T1 的新提交 T1'（`43f3e3f`）。

先是快进捷径：

```c
/* sequencer.c:2331-2337 */
    if (opts->allow_ff && !is_fixup(command) &&
        ((parent && oideq(&parent->object.oid, &head)) ||
         (!parent && unborn))) {
        if (is_rebase_i(opts))
            write_author_script(msg.message);
        res = fast_forward_to(r, &commit->object.oid, &head, unborn,
            opts);
```

`opts->allow_ff` 为 1（来自 builtin/rebase.c:180，没有 `--force-rebase`），`parent` 是 T1 的父提交 `b945320`，`head` 是 `4f4995a`，`oideq` 为假，整个条件为假（`D3-c-rebase.log` 第 197–198 行）。如果为真，会走 `fast_forward_to`（sequencer.c:644），直接把 HEAD 挪到被搬的提交，不建新提交、名字不变。这是第二处快进捷径；第一处是 §6.4.2 的 `can_fast_forward`。三处检查（`can_fast_forward`、`skip_unnecessary_picks`、这里）在本例里都不成立，原因相同：main 往前走了 M1、M2，T1 的父提交不再是 main 的头。

接着看 `do_recursive_merge`（sequencer.c:744）。763–765 行把三个标签设好：`ancestor` 是 `parent of 06dd411 (T1: include stdlib)`，`branch1` 是 `HEAD`，`branch2` 是 `06dd411 (T1: include stdlib)`（`D3-c-rebase.log` 第 212 行）。773–774 行取两个目录对象：`next_tree` 是 T1 的，`base_tree` 是 `base` 提交，也就是 T1 的父提交 B 的。780 行调用 non-recursive 入口，ours 的树是 `head_tree`，是当前 HEAD（M2）的。入口 `merge_incore_nonrecursive`（merge-ort.c:5389）很短：5399–5400 行做准备工作，5411 行调 `merge_ort_nonrecursive_internal`，也就是 merge 也进的那个函数。它没有「求共同祖先」这一步，也没有 `merge_incore_recursive` 的那几层，直接用传进来的三棵树。调试器里的三棵树：base `f6490b8`（B 的），ours `d27157b`（M2 的），theirs `7840954`（T1 的）（第 209–211 行）。

![调试器里：do_recursive_merge 的参数、merge_incore_nonrecursive 的三棵树和标签](pics/05-shot-ex3-rebase-t1.svg)

从图上看：`base` 是 `parent of 06dd411 …`，由提交的父提交指针给出，这次不需要求共同祖先；`ours` 就是刚检出的 `d27157b`。

这次三棵树和 merge 那次是同样的 base 和 ours，只是 theirs 换成了 T1 的 `7840954`。回调的结果（`D3-c-rebase.log` 第 214–221 行）：README.md 的 `match_mask=5`（取 ours）；docs 是 7；src 是 0，三边是 `9e24f9d`、`cfc5bb8`、`4a50ef4`；src/main.c 是 0，三边是 `703de1c`、`b88bb1b`、`33971ba`；src/util.c、src/util.h 是 7。src/main.c 进入 `handle_content_merge`，输入和 §6.2.5 完全相同，所以输出也相同：140 字节，`merge_status=0`，结果对象还是 `a11cb3a`（第 222–229 行）。写出的目录对象是 src 的 `0dfbf55`（3 项，102 字节）和根的 `a579997`（3 项，98 字节，T1' 的树）（第 230–243 行）。

之后 `merge_switch_to_result` 里的 `checkout` 又是两棵树的 `unpack_trees`：旧树是 HEAD 的 `d27157b`，新树是 `a579997`，只写了 src/main.c（第 244–250 行）；`AUTO_MERGE` 写成 `a579997`（第 251–254 行）。sequencer.c:2484 写 `CHERRY_PICK_HEAD` = `06dd411`（第 255–258 行），strace 里先有 `MERGE_MSG` 被写出，因为后面建提交要从它读说明（`D3-b-rebase.log` 第 237–244 行）。

建提交：

```c
/* sequencer.c:1675-1682 */
    if (commit_tree_extended(msg->buf, msg->len, &tree, parents, oid,
                 author, committer, opts->gpg_sign, extra)) {
...
    if (update_head_with_reflog(current_head, oid, reflog_action,
                    msg, &err)) {
```

1675 行 `commit_tree_extended`（commit.c:1713）收到的 `author` 是 `lab <lab@example.invalid> 1795313100 +0800`，是原 T1 的作者行原样传进来的（取自 `get_author(msg.message)`，sequencer.c:1042）；`committer` 传 NULL，由函数用当前身份和环境变量 `GIT_COMMITTER_DATE`，也就是 `1795313400`（10:10:00）。`parents` 只有一项，`4f4995a`（`D3-c-rebase.log` 第 259–269 行）。提交对象 `43f3e3f`，217 字节（第 270–274 行）。1681 行 `update_head_with_reflog`（sequencer.c:1257）用引用事务挪动分离的 HEAD，`4f4995a` → `43f3e3f`，消息 `rebase (pick): T1: include stdlib`；它不是 `refs_update_ref`（第 275 行）。最后 `record_in_rewritten`（sequencer.c:2175）把「旧 T1 → 新 T1'」记进 `rewritten-list`（第 276 行）。strace 里 `CHERRY_PICK_HEAD` 和 `MERGE_MSG` 在建提交之后被删（`D3-b-rebase.log` 第 263–271 行），每次 pick 开头 `REBASE_HEAD` 也被删一次（第 179–184 行）。

#### §6.4.5 搬第二个提交 T2

结论：第二次的三棵树是 base = T2 的父提交（旧 T1）的 `7840954`、ours = 刚建出的 T1' 的 `a579997`、theirs = T2 的 `b602c27`。这次 src/main.c 的 theirs 与 base 相同，回调就当场取 ours，不再做内容合并；只有 src/extra.c 需要 `process_entry`。T2' 是 `9aaa672`，目录对象 `76926bd`，只有一个父提交 T1'。

要点（`D3-c-rebase.log` 第 277–357 行）：

1. 快进捷径：`parent` 是 `06dd411`（旧 T1），`head` 是 `43f3e3f`（T1'），不相等（第 284–285 行）。`do_recursive_merge` 的 base 是 `06dd411`，标签 `parent of 8b65486 (T2: add extra)`（第 286 行）。
2. 三棵树：base `7840954`、ours `a579997`、theirs `b602c27`（第 296–299 行）。
3. 回调（第 301–309 行）：README.md `match_mask=5`；docs 7；src 0（`4a50ef4` / `0dfbf55` / `4d7bfd0`）；src/extra.c `mask=4`，是新增；src/main.c `match_mask=5`：base 是 `33971ba`，ours 是 `a11cb3a`，theirs 也是 `33971ba`，theirs 与 base 相同，取 ours；src/util.c、util.h 是 7。
4. 因为 T2 只新增了 src/extra.c，没动 src/main.c，T2 里的 src/main.c 就是 T1 里的；而 T1' 里的 src/main.c 是已经合并过的 `a11cb3a`。所以这一次 `process_entry` 只被调两次，路径是 src/extra.c 和 src（第 310 行、第 317 行），没有 `handle_content_merge`、没有 `xdl_merge`，也没有写新的文件对象。
5. 写目录对象：src 的 4 项 `5eef27b`（137 字节），根的 `76926bd`（98 字节）（第 311–324 行）。`checkout` 的两棵树是 `a579997` → `76926bd`，只写了 src/extra.c（第 325–331 行）。
6. 建提交：`parents` 是 `43f3e3f`，`author` 是原 T2 的 `1795313160`，`committer` 取环境变量；提交对象 `9aaa672`，212 字节（第 347–355 行）。`update_head_with_reflog`：`43f3e3f` → `9aaa672`（第 356 行）。

这对应 C1·相邻版本大多相同：第二次 pick 里回调看到 7 个路径，其中 5 个（README.md、docs、src/main.c、src/util.c、src/util.h）只比较名字就定了案；连 src/main.c 这个在第一次里要读内容的文件，这次也只比较了名字。

#### §6.4.5.1 搬 T2 时祖先如果用 B 会怎样

结论：搬 T2 用的共同祖先是 T2 自己的父提交旧 T1，不是最初的共同祖先 B。把祖先换成 B 重做这一步：原例子里 `src/main.c` 变成三边都不同，要读内容合并一次，结果碰巧一样；如果 T1' 里那一行被人手改过，祖先用旧 T1 仍然干净，祖先用 B 就报冲突。祖先取父提交，「祖先到对方」的差别才正好是被搬的那一个提交自己的改动。

这一节是你回答提问之后补的。提问是：rebase 搬第二个提交 T2 的时候，三方合并用的共同祖先是哪个提交，这一次 `src/main.c` 还要不要读内容做合并。你的回答原话：

> 最初签出来的那个祖先commit，不需要合并了。

后半句对，前半句不对。§6.4.5 的调试器日志里，这一步的祖先是旧 T1（`06dd411`，树 `7840954`），不是 B（`D3-c-rebase.log` 第 286 行、第 296–299 行）。而后半句成立，靠的正是这一点：T2 没动 `src/main.c`，所以 T2 和它的父提交旧 T1 里这个文件是同一个对象 `33971ba`，对方等于祖先，只比名字就取我方的。

为了看祖先换成 B 会怎样，我用 `git merge-tree --write-tree --merge-base=<祖先> <我方> <对方>` 把「搬 T2」这一步单独重做。这条命令只算出结果的树，不动分支、index 和工作目录。调试器里它走的入口和 rebase 相同，是 `merge_incore_nonrecursive`（调用处 builtin/merge-tree.c:468），再到 `merge_ort_nonrecursive_internal`。一共四次，对方都是旧 T2（`8b65486`）：

1. 1a：我方 T1'（`43f3e3f`），祖先旧 T1。这就是 rebase 实际做的。
2. 1b：我方 T1'，祖先 B。
3. 2a：我方 X，祖先旧 T1。X（`b369a08`）是在 T1' 上把 `#include <stdlib.h>` 这一行改成 `#include <stdlib.h> /* kept by hand */` 得到的提交，用来代表「搬 T1 时遇到冲突，人手改过」的情形。
4. 2b：我方 X，祖先 B。

我事先写的两条预测，结果都对：1b 要读内容合并，结果仍是 `76926bd`；2a 干净，2b 冲突。

| | 1a：T1'，祖先旧 T1 | 1b：T1'，祖先 B | 2a：X，祖先旧 T1 | 2b：X，祖先 B |
|---|---|---|---|---|
| 三棵树（祖先 / 我方 / 对方） | `7840954` / `a579997` / `b602c27` | `f6490b8` / `a579997` / `b602c27` | `7840954` / `bcb9f8c` / `b602c27` | `f6490b8` / `bcb9f8c` / `b602c27` |
| `src/main.c` 三边 | `33971ba` / `a11cb3a` / `33971ba` | `703de1c` / `a11cb3a` / `33971ba` | `33971ba` / `305edff` / `33971ba` | `703de1c` / `305edff` / `33971ba` |
| `match_mask` 和落到的行 | 5，:1378，当场取我方 | 0，:1404，未定 | 5，:1378，当场取我方 | 0，:1404，未定 |
| 进没进 `handle_content_merge` | 没进 | 进了 | 没进 | 进了 |
| `xdl_merge` 的输入字节数 | 没调用 | 102 / 140 / 122 | 没调用 | 102 / 159 / 122 |
| 内容合并的结果 | 无 | 干净，`a11cb3a` | 无 | 冲突，写出带冲突标记的 `619f481` |
| 结果的树 | `76926bd` | `76926bd` | `438d8a4` | `02992d0` |
| 退出码 | 0 | 0 | 0 | 1 |

出处：`D3-g-T7-1a-gdb.log` 第 10–31 行、`D3-g-T7-1b-gdb.log` 第 10–35 行、`D3-g-T7-2a-gdb.log`、`D3-g-T7-2b-gdb.log` 第 10–44 行；命令的输出和退出码在 `D3-g-T7-plain.log` 第 35–40 行、第 68–73 行、第 101–106 行、第 136–147 行。

![1b：祖先换成 B，src/main.c 三边都不同，进了 handle_content_merge 和 xdl_merge](pics/05-shot-ex3-t7-1b.svg)

从图上看：`src/main.c` 那一行是 `base=703de1c ours=a11cb3a theirs=33971ba match_mask=0`，落到 1404 行；后面出现了 `handle_content_merge` 和 `xdl_merge`（102 / 140 / 122 字节），`merge_status=0`，结果还是 `a11cb3a`。1a 的日志里同一行是 `base=33971ba ours=a11cb3a theirs=33971ba match_mask=5`，落到 1378 行，后面没有这两个函数（`D3-g-T7-1a-gdb.log` 第 20–21 行、第 26–28 行）。

![2b：我方是手改过的 X，祖先用 B，src/main.c 冲突，退出码 1](pics/05-shot-ex3-t7-2b.svg)

从图上看：`xdl_merge` 的输入是 102 / 159 / 122 字节，`merge_status=1`，写出了一个 219 字节的文件对象 `619f481`；命令打印 `CONFLICT (content): Merge conflict in src/main.c`，退出码 1。

2b 结果树里的 `src/main.c`（`D3-g-T7-plain.log` 第 163–176 行）：

```text
#include <stdio.h>
<<<<<<< b369a08
#include <stdlib.h> /* kept by hand */
=======
#include <stdlib.h>
>>>>>>> 8b65486
#include "util.h"

int main(void)
{
    printf("%d\n", add(1, 2));
    puts("done");
    return 0;
}
```

逐个情形说：

1. 1a（实际的做法）。祖先旧 T1 和对方旧 T2 的 `src/main.c` 都是 `33971ba`。「祖先到对方」在这个文件上没有差别，所以直接取我方的 `a11cb3a`，不读内容。
2. 1b（祖先换成 B）。B 里的 `src/main.c` 是原版 `703de1c`。这时「祖先到对方」的差别是多了 `#include <stdlib.h>` 一行，可这一行是 T1 加的，不是 T2 加的，而且搬 T1 的时候已经合进我方了。于是同一处改动被算了第二遍。这次没出事，是因为我方和对方加的是一模一样的一行，内容合并把两边相同的改动当成一处，结果仍是 `a11cb3a`，最后的树仍是 `76926bd`。多出来的代价是读了三个文件对象、跑了一次内容合并。
3. 2a（我方手改过，祖先旧 T1）。和 1a 一样，对方等于祖先，直接取我方手改过的 `305edff`，不读内容，手改的那一行原样保留。
4. 2b（我方手改过，祖先 B）。T1 的那一行又被算了一遍，但这次我方的那一行已经被改成别的写法，两边在同一个位置加了不同的内容，报冲突。这个冲突和 T2 做的事（新增 `src/extra.c`）没有关系，是 T1 的改动被重复算进来造成的。

所以 rebase 每搬一个提交，祖先都取这个提交的父提交（§6.4.4 里 `do_recursive_merge` 的 `base` 参数）。这样三方合并里「祖先到对方」只含这一个提交自己的改动，前面已经搬过的提交、搬的时候人手解决过的冲突，都不会再被翻出来。merge 不同：它是把对方整条线上的改动一次合进来，所以祖先要取两条线真正的共同祖先 B（§6.2.2）。§6.5 的对照表里「共同祖先从哪来」那一行说的就是这个区别。

没有直接看到的：2b 里调试器在 `process_entries` 结束处（merge-ort.c:5279）打印的 `result->clean` 是 1，而命令的退出码是 1、输出里有冲突信息；这个字段在那一行之后是不是还会被改，我没有查。X 是我造出来代表「人手改过」的提交，没有真的在 rebase 中途制造一次冲突再手工解决。

#### §6.4.6 收尾：分支挪到新末端，HEAD 挂回去，旧提交去哪了

结论：两次 pick 全做完之后，`pick_commits` 才把 `refs/heads/topic` 从 `8b65486` 改成 `9aaa672`，再把 HEAD 重新挂回 topic，最后删 `rebase-merge/`。旧的 T1、T2 的对象文件还在，没有分支包含它们，指着它们的是 topic 的 reflog 和 `ORIG_HEAD`；`git fsck --no-reflogs` 会把它们报成不可达。

```c
/* sequencer.c:5090-5100 */
            msg = reflog_message(opts, "finish", "%s onto %s",
                head_ref.buf, buf.buf);
            if (refs_update_ref(get_main_ref_store(the_repository), msg, head_ref.buf, &head, &orig,
...
            msg = reflog_message(opts, "finish", "returning to %s",
                head_ref.buf);
            if (refs_update_symref(get_main_ref_store(the_repository), "HEAD", head_ref.buf, msg)) {
```

5092 行 `refs_update_ref` 的新值是 `9aaa672`，旧值取自 `rebase-merge/orig-head` 里的 `8b65486`，如果这期间有人动过 topic，旧值对不上，更新会失败；`REF_NO_DEREF`；消息是 `rebase (finish): refs/heads/topic onto 4f4995a6…`（`D3-c-rebase.log` 第 358–361 行）。5100 行 `refs_update_symref` 把 HEAD 改回符号引用 `refs/heads/topic`，消息 `rebase (finish): returning to refs/heads/topic`（第 362–365 行）。随后 `sequencer_remove_state`（sequencer.c:427）删 `rebase-merge/`，调试器里在它之前列出的文件是 `author-script`、`done`、`end`、`git-rebase-todo`、`msgnum`、`rewritten-list` 等 13 个（第 372 行）。strace 里在这之间还有一个子进程 `git notes copy --for-rewrite=rebase`，从名字看是按 `rewritten-list` 里的「旧→新」配对拷备注，这是我的解读，没有读 `git notes` 的源码（`D3-b-rebase.log` 末尾）。

结束时的状态（`D3-c-rebase.log` 第 369–371 行；`D3-a-plain.log` 第 168–176 行）：`refs/heads/topic` 是 `9aaa672`（原来 `8b65486`），`.git/HEAD` 是 `ref: refs/heads/topic`，`ORIG_HEAD` 仍是开始时写的 `8b65486`，`AUTO_MERGE` 是 `76926bd`（最后一次 pick 的结果树，没被清掉），松散对象 26 → 33。

7 个新对象是 `0dfbf55`、`a579997`、`43f3e3f`、`5eef27b`、`76926bd`、`9aaa672` 和文件对象 `a11cb3a`（`D3-a-plain.log` 第 209–216 行）。reflog：`logs/HEAD` 新增 4 行 `rebase (start): checkout main`、两行 `rebase (pick)`、`rebase (finish): returning to refs/heads/topic`，`logs/refs/heads/topic` 新增 1 行 `rebase (finish)`（第 218–230 行）。

旧提交去哪了（`D3-a-plain.log` 第 242–290 行）：

1. `git cat-file -t` 对 `06dd411` 和 `8b65486` 都输出 `commit`，对象文件还在。
2. `git branch -a --contains 8b65486` 为空：没有分支包含它。
3. topic 的 reflog：`topic@{1}` 是 `8b65486`，`topic@{2}` 是 `06dd411`。
4. `ORIG_HEAD` 是 `8b65486`；它只直接指 T2，T1 靠 T2 的父提交链被带着。
5. `git fsck --unreachable --no-reflogs` 列出 `06dd411` 和 `8b65486`；不加 `--no-reflogs` 时数目是 0，也就是 reflog 把它们保住了。
6. `git range-diff main 8b65486 topic` 显示 `06dd411 = 43f3e3f`、`8b65486 = 9aaa672`，补丁内容相同，只是名字和父提交不同。

这和 03-how.md §8.4 的结论是同一个机制：被丢开的提交靠 reflog 保住；03-how.md §7.7 也已经看到 `ORIG_HEAD` 不是 fsck 保护它的原因。这里补上的是：`refs_update_ref` 写 topic 的新值时，reflog 里同时记下了旧值 `8b65486`（`D3-a-plain.log` 第 227 行）。

这条命令动了三样结构和工作目录：对象库新增 7 个对象；index 在每次 pick 里更新，最后和 T2' 的树一致；引用里 topic 前进，HEAD 先分离、最后挂回，`ORIG_HEAD` 新建；工作目录依次写了 README.md、src/main.c（先回到 M2，再合入 T1）、src/extra.c（T2）。没动的：`refs/heads/main`。

### §6.5 两者在代码上的区别

结论：merge 和 rebase 在代码上有三处不同：共同祖先的来源（merge 求出来，rebase 取被搬提交的父提交）、合并代码进入的次数和新提交的形状（merge 一次、两个父提交；rebase 每个提交一次、各一个父提交）、最后动的引用（merge 动当前分支，rebase 先动分离的 HEAD、最后动 topic）。一处相同：两者都落到同一个函数 `merge_ort_nonrecursive_internal`（merge-ort.c:5231），而且最后的目录对象是同一个 `76926bd`。

| 项 | merge | rebase 搬 T1 | rebase 搬 T2 |
|---|---|---|---|
| 进入合并代码的函数 | `merge_ort_recursive`（merge-ort-wrappers.c:54）→ `merge_incore_recursive` → `merge_ort_internal` | `do_recursive_merge`（sequencer.c:744）→ `merge_incore_nonrecursive`（merge-ort.c:5389） | 同左 |
| 共同祖先（base）从哪来 | `repo_get_merge_bases` 求出 B，树 `f6490b8` | T1 的父提交 B，树 `f6490b8`，不求 | T2 的父提交旧 T1，树 `7840954` |
| 我方的树（ours） | `d27157b`（M2） | `d27157b`（刚检出的 HEAD） | `a579997`（T1'） |
| 对方的树（theirs） | `b602c27`（T2） | `7840954`（T1） | `b602c27`（T2） |
| 结果的树 | `76926bd` | `a579997` | `76926bd` |
| 新提交的父提交个数 | 2：`4f4995a`、`8b65486`；提交 `9d364d2` | 1：`4f4995a`；提交 `43f3e3f` | 1：`43f3e3f`；提交 `9aaa672` |
| 最后动哪个引用 | `refs/heads/main`（经 HEAD）：`4f4995a` → `9d364d2` | 只动分离的 HEAD | 全部做完，`refs/heads/topic`：`8b65486` → `9aaa672`，HEAD 挂回 |
| 进合并代码几次 | 1 | 1 | 1（rebase 共 2 次） |
| 内容合并几次 | 1（src/main.c） | 1（src/main.c） | 0 |
| 新提交的作者信息 | 当前身份，`GIT_AUTHOR_DATE`（1795313340） | 原 T1 的作者行（1795313100） | 原 T2 的作者行（1795313160） |

来源：merge 一列 `D3-c-merge.log` 第 109–150 行、第 335–354 行；rebase 两列第 199–213 行、第 259–275 行、第 286–300 行、第 340–361 行；最终目录对象 `D3-a-plain.log` 第 126 行、第 291–294 行。

![merge 和 rebase 的调用链并排：从入口到引用更新，在 merge_ort_nonrecursive_internal 汇合](pics/05-ex3-callchains.svg)

从图上能读出：

1. merge 的链是一条直线，只走一次 `merge_ort_nonrecursive_internal`，前面多出 `repo_get_merge_bases` 和三层包装。
2. rebase 的链有一个循环：`pick_commits` 每个提交走一遍 `do_pick_commit` 到 `update_head_with_reflog`，本例走两遍。
3. 两条链在 `merge_ort_nonrecursive_internal` 汇合，往下的回调、`process_entry`、`handle_content_merge` 是同一份代码。
4. merge 用 `commit_tree`（commit.c:1541）建提交，rebase 用 `commit_tree_extended`（commit.c:1713）并传入作者行；`commit_tree` 本身也是调后者（`D3-c-merge.log` 第 347–348 行）。

![merge 和 rebase 每次合并的三棵树，以及结果树怎么接到下一步](pics/05-ex3-three-trees.svg)

从图上能读出：

1. merge 的三棵树是（B、M2、T2）的根目录对象，只用一次，结果 `76926bd` 直接是新提交的树。
2. rebase 第一次是（B、M2、T1），结果 `a579997` 是 T1' 的树。
3. rebase 第二次是（T1、T1'、T2），其中 ours 就是上一次的结果 `a579997`，结果 `76926bd` 是 T2' 的树。
4. 三次合并里 src/main.c 的三个版本：merge 和 rebase 第一次相同（`703de1c`、`b88bb1b`、`33971ba`）；第二次是（`33971ba`、`a11cb3a`、`33971ba`），theirs 等于 base。

三处不同，用平常的话说：

1. 共同祖先。merge 要先在提交图上求出共同祖先（B），再取它的树。rebase 不求：每搬一个提交，就拿这个提交的父提交当 base，所以第二次的 base 是旧 T1，不是 B。
2. 合并的次数和新提交的形状。merge 把 topic 的整个改动（T1 加 T2）当成一份 theirs，合并一次，建一个有两个父提交的提交，作者是当前身份。rebase 把 T1、T2 分开各合并一次，各建一个只有一个父提交的提交，作者行照抄原提交，所以历史变成一条线，旧 T1、T2 失去了分支。
3. 动哪个引用。merge 最后改当前分支（main）。rebase 中途只动分离的 HEAD，全部搬完才改 topic，再把 HEAD 挂回去；如果中途停下，topic 仍指着旧末端（§6.6）。

一处相同：两条命令都调 `merge_ort_nonrecursive_internal`，同一份遍历回调、同一套「名字能定就不读内容」的捷径。src/main.c 在 merge 里和在 rebase 第一次里的三个输入相同，所以输出也相同，都是 `a11cb3a`。

最终的目录对象也相同：merge 提交 `9d364d2` 的 `^{tree}` 和 rebase 之后 `topic^{tree}` 都是 `76926bd11f6b9bf3472021e1eb21e088d48c8544`，是同一个对象（`D3-a-plain.log` 第 126 行、第 291–294 行；调试器里也各自打印出 `76926bd`，`D3-c-merge.log` 第 290 行、`D3-c-rebase.log` 第 324 行）。这一例里 T1 改的是文件开头、M2 改的是文件末尾、T2 只新增文件，几处改动互不重叠，所以一次合并和拆成两次合并结果相同。有重叠改动、改名的情形两种做法是否一样，我没有测。我原先预测两者的树相同，在这一例里成立。

### §6.6 有冲突时各自停在什么状态

结论：两边都改 README.md 第 1 行时，merge 和 rebase 都在同一个文件上冲突、index 里都留下编号 1、2、3 三项（对应 03-how.md §7.5）。不同的是停下的位置：merge 停在合并还没提交，HEAD 和分支都没动，靠 `MERGE_HEAD` 记着；rebase 停在第三个 pick 上，HEAD 分离在已经重做好的提交上，topic 仍指着旧末端，靠 `.git/rebase-merge/` 记着进度。这一节只用了普通命令和 strace 记录，没有调试器跟踪；冲突时 `record_conflicted_index_entries`（merge-ort.c:4634）怎么写出三项，我没有逐步看到，只看到了结果。

冲突的情形是在 main 和 topic 各加一个提交，都改 README.md 第 1 行（main 的 M3 是 `de8f579`，topic 的 T3 是 `5d64452`）。

| 项 | `git merge topic` 冲突后 | `git rebase main` 冲突后 |
|---|---|---|
| 命令的退出码 | 1，输出 `CONFLICT (content): Merge conflict in README.md` | 1，先搬好 T1'、T2'，在第 3 个 pick 停下 |
| HEAD 与分支 | HEAD 仍是 `ref: refs/heads/main`，main 仍是 `de8f579` | HEAD 分离在 `b323168`（T2'）；topic 仍是 `5d64452` |
| index | README.md 三项：1=`b303e74`、2=`e662302`、3=`e07afc8`；src/extra.c、src/main.c 已是编号 0 | 同样三项（2 是 HEAD 一侧，3 是 T3 一侧） |
| 记着「正在做什么」的文件 | `MERGE_HEAD`（`5d64452`）、`MERGE_MODE`（空）、`MERGE_MSG`（带 `# Conflicts:` 段） | `REBASE_HEAD`（`5d64452`）、`MERGE_MSG`，整个 `rebase-merge/` |
| `AUTO_MERGE` | `77b0e54`，一个目录对象，其中 README.md 是带冲突标记的文件对象 `7354870` | `306a834`，同样是目录对象 |
| `ORIG_HEAD` | `de8f579` | `5d64452` |
| 工作目录 README.md | 带 `<<<<<<< HEAD`、`=======`、`>>>>>>> topic` | 带 `<<<<<<< HEAD`、`=======`、`>>>>>>> 5d64452 (T3: title on topic)` |

来源：merge 一列 `D3-f-conflict-merge.log` 第 26–113 行；rebase 一列 `D3-f-conflict-rebase.log` 第 12–168 行。merge 停下时新增 4 个对象，没有新提交（merge 日志第 32–36 行）；rebase 停下时已有两个新提交 `896feca`、`b323168`（rebase 日志第 23–32 行）。rebase 的 `CHERRY_PICK_HEAD` 在冲突后被删掉，没有留下（第 70–71 行）。

`.git/rebase-merge/` 里的文件和内容（`D3-f-conflict-rebase.log` 第 83–142 行）：`author-script`（作者名、邮箱、`GIT_AUTHOR_DATE='@1795313280 +0800'`）、`done`（已做的 3 行 pick）、`end`（内容 `3`）、`git-rebase-todo`（空，没有剩余命令）、`git-rebase-todo.backup`、`head-name`（`refs/heads/topic`）、`interactive`（空）、`message`（和 `MERGE_MSG` 相同）、`msgnum`（`3`）、`onto`（`de8f579…`）、`orig-head`（`5d64452…`）、`patch`（T3 的 diff）、`rewritten-list`（两行「旧→新」：`06dd411…` → `896feca…`、`8b65486…` → `b323168…`）、`stopped-sha`（`5d64452…`），另有两个空文件 `drop_redundant_commits`、`no-reschedule-failed-exec`。

怎么继续和中止：

1. merge 继续：改好 README.md，`git add README.md`（编号 1、2、3 合成编号 0，`c6a0f00`），`git commit --no-edit`，得到提交 `bb3ff63`，两个父提交 `de8f579`、`5d64452`，说明里保留 `# Conflicts:` 段；`MERGE_HEAD`、`MERGE_MODE`、`MERGE_MSG`、`AUTO_MERGE` 被删；reflog 是 `commit (merge): merge topic`（merge 日志第 133–168 行）。
2. merge 中止：`git merge --abort`（builtin/merge.c:1416–1445）在同一个进程里调 `cmd_reset("reset --merge")`，strace 里只有一个 `execve`；删 `MERGE_HEAD`、`MERGE_MSG`、`MERGE_MODE`、`AUTO_MERGE`，工作目录里 README.md、src/main.c 恢复，src/extra.c 删除；reflog 多一行 `reset: moving to HEAD`，HEAD 仍是 `de8f579`（第 170–218 行）。
3. rebase 继续：`git add README.md` 后 `git rebase --continue`（`sequencer_continue`，sequencer.c:5398）起一个子进程 `git commit -n --no-gpg-sign -F .git/rebase-merge/message -e --allow-empty`，编辑器是 `true`；新提交 `40b9c64` 一个父提交 `b323168`，作者时间保持原 T3 的 `1795313280`；reflog 是 `rebase (continue): T3: title on topic`；最后 `rebase (finish)`，`rebase-merge/` 删除。继续完成之后 `.git/REBASE_HEAD` 仍留着（第 172–214 行）。
4. rebase 中止：`git rebase --abort`（builtin/rebase.c:1378–1402）调 `reset_head` 回到 `rebase-merge/orig-head` 记的 `5d64452`，消息 `rebase (abort): returning to refs/heads/topic`，再删 `rebase-merge/`、`AUTO_MERGE`、`MERGE_MSG`、`REBASE_HEAD`；strace 里没有子进程。结束后 HEAD 是 `ref: refs/heads/topic`，topic 是 `5d64452`，已经搬好的 `896feca`、`b323168` 不再有分支指着（第 216–273 行）。

这两种停下的方式对应 C9·随时会被打断：merge 把「合并到一半」记在 `MERGE_HEAD` 和 index 的三项里；rebase 多记了一份「做到第几个、做完的对应关系」，所以它能在多个提交中间停下再继续。这是我的解读，没有单独验证。

### §6.7 用 115 行程序把 merge 和 rebase 各做一遍

结论：`05-mini-merge-rebase.py` 只用 git 的底层命令（读树、写文件对象、写目录对象、建提交），不动分支、index 和工作目录，把「逐路径三方合并」写成 `three_way`，再用两个循环分别做 merge 和 rebase。它得到的目录对象和提交名与 git 自己的完全相同：merge 提交 `9d364d2`，T1' 为 `43f3e3f`，T2' 为 `9aaa672`。

`three_way` 对每个路径取 base、ours、theirs 三个版本，按四条规则选：

```python
# 05-mini-merge-rebase.py:44-55
    B, O, T = flat(base_tree), flat(ours_tree), flat(theirs_tree)
    result = {}
    for path in sorted(set(B) | set(O) | set(T)):
        b, o, t = B.get(path), O.get(path), T.get(path)
        if o == t:                       # 两边一样(含两边都删)
            r, why = o, "两边相同"
        elif b == o:                     # 只有 theirs 改了(含新增/删除)
            r, why = t, "只有 theirs 改了, 取 theirs"
        elif b == t:                     # 只有 ours 改了
            r, why = o, "只有 ours 改了, 取 ours"
        elif b and o and t:              # 两边都改了同一个文件 -> 内容级三路合并
            r, why = (o[0], content_merge(b[1], o[1], t[1])), "两边都改了, 调 git merge-file"
```

1. 44 行 `flat` 把一棵树展开成「路径 → （模式，对象名）」的字典（20–27 行）。
2. 48 行：两边相同，取它；50 行：ours 等于 base，说明只有 theirs 改了，取 theirs；52 行：theirs 等于 base，取 ours；54 行：三边都在且都不同，才读内容，调 `content_merge`（64–74 行，`git merge-file -p` 合并，`git hash-object -w` 写成文件对象）。这四条就是 §6.2.4 里 `match_mask` 的几种取值加上 §6.2.5 的内容合并。
3. 其余情形（冲突、一边删一边改）程序直接退出，不处理。写出结果用 `write_tree`（29–40 行）逐层 `git mktree`。

两个循环：

```python
# 05-mini-merge-rebase.py:81-86
    ours, theirs = out("rev-parse", "main"), out("rev-parse", "topic")
    base = out("merge-base", ours, theirs)
    print("merge base =", base[:7], " ours =", ours[:7], " theirs =", theirs[:7])
    tree = three_way(tree_of(base), tree_of(ours), tree_of(theirs), print)
    c = out("commit-tree", tree, "-p", ours, "-p", theirs, "-m", "merge topic", env=env)
    return [("merge", tree, c)]
```

merge：求 `merge-base`，调一次 `three_way`，用 `git commit-tree -p ours -p theirs` 建有两个父提交的提交。

```python
# 05-mini-merge-rebase.py:92-103
    for c in out("rev-list", "--reverse", "--topo-order", "main..topic").split():
        parent = out("rev-parse", c + "^")
        print("pick %s: 三路合并 (base=%s的树, ours=当前%s的树, theirs=%s的树)" % (c[:7], parent[:7], cur[:7], c[:7]))
        tree = three_way(tree_of(parent), tree_of(cur), tree_of(c), print)
...
        cur = out("commit-tree", tree, "-p", cur, inp=(msg + "\n").encode(), env=e)
        res.append(("pick " + c[:7], tree, cur))
```

rebase：对 `main..topic` 里的每个提交 `c`（`rev-list --reverse --topo-order`），base 是 `c^`，ours 是当前提交 `cur`，theirs 是 `c`；建提交时只传一个 `-p cur`，作者名、邮箱和时间从 `c` 的 `author` 行抄来（98–101 行），所以 `cur` 每轮往前推一个新提交。

运行结果（`D3-e-mini.log` 第 1–71 行）：小程序和 git 自己的结果逐项比较，全部相同：merge 的目录对象 `76926bd`、提交 `9d364d2`；T1' 的目录对象 `a579997`、提交 `43f3e3f`；T2' 的目录对象 `76926bd`、提交 `9aaa672`，提交文本逐字节相同（`D3-e-mini.log` 第 64–71 行）。

逐路径的决定和调试器一致（第 7–13 行、第 31–43 行）：README.md「只有 ours 改了」；docs/guide.md、src/util.c、src/util.h「两边相同」；src/extra.c「只有 theirs 改了」；src/main.c「两边都改了，调 git merge-file」；rebase 第二次 src/main.c 变成「只有 ours 改了」。分支和 HEAD 运行前后不变；新写入的对象正好是 git 自己写的那 4 个（merge）和 7 个（rebase）（第 15–23 行、第 46–57 行）。

提交名能相同，是因为提交对象的内容只有五样：目录对象名、父提交、作者行、提交者行、说明；小程序把这五样都对上了（时间用同样的固定值，rebase 里作者行抄原提交、提交者行取环境），名字是内容算出来的，内容逐字节相同，名字必然相同（第 72–105 行的逐字节对照）。这对应 C6·版本名没人发号：名字由内容算出，不靠任何人发。小程序没有的：改名检测、冲突处理、index 和工作目录的更新、引用的移动；`git merge-file` 和 git 内部的 `xdl_merge` 是不是同一份代码，我没有核对，只看到这一例的结果相同。

## §7 三个例子合起来看：反复出现的几段代码

结论：七条命令用到的底层代码只有不多的几段。写对象只有一条路；写任何会被覆盖的文件只有「先写 `.lock` 再改名」一种办法；改引用都走同一个事务；例二里「两棵树加 index 逐路径判断」那一套，在例三里又被调用了好几次；merge 和 rebase 的区别不在合并的代码里，在调用它的那一层。

| 反复出现的代码 | 它做什么 | 例一 | 例二 | 例三 |
|---|---|---|---|---|
| `run_builtin` → `cmd_xxx`（git.c） | 找到仓库，进到命令自己的函数 | 每条命令一次；push 两头起的子进程各走一遍 | 每条命令一次 | 每条命令一次 |
| `odb_write_object_ext` → `write_loose_object` → `finalize_object_file_flags`（odb.c、object-file.c） | 写一个对象：拼头、算名字、写临时文件、建硬链接到最终名字、删临时名 | add 1 次；commit 3 次；push 的接收端 4 次 | 0 次 | merge 4 次；rebase 7 次；快进 0 次 |
| `hold_lock_file_for_update` … `commit_lock_file`（lockfile.c、tempfile.c） | 建 `<文件>.lock`，写完改名成正式文件 | index、分支文件、远端的分支文件 | 分支文件、index、HEAD | index、分支文件、HEAD、待办清单 |
| `ref_transaction_commit`（refs.c）和 files 后端 | 改一个引用：锁、写新值、追加日志、改名 | commit 改 main；push 两头各改一个 | branch 建分支；checkout 改 HEAD | merge 改 main 和 ORIG_HEAD；rebase 改 ORIG_HEAD、HEAD（多次）、topic |
| `cache_tree_update`（cache-tree.c） | 按 index 生成目录对象，没变的目录不重写 | commit 里 2 次，共写 2 个目录对象 | checkout 里 2 次，没有写新对象 | merge 建提交前从 index 重算一次根目录对象，没有写新对象 |
| `commit_tree_extended`（commit.c） | 拼出提交对象的文本并写出 | commit 1 次，1 个父提交 | 不用 | merge 1 次，2 个父提交；rebase 2 次，各 1 个父提交 |
| `unpack_trees` 加 `twoway_merge`（unpack-trees.c） | 两棵树加 index 逐路径判断，再按结果改工作目录 | 不用 | checkout 的主体 | merge 把结果换进工作目录时 1 次；rebase 开头挪 HEAD 时 1 次、每搬一个提交之后 1 次；快进时 1 次 |
| `traverse_trees`（tree-walk.c） | 同时按名字顺序走几棵树 | 不用 | 2 棵树 | 合并时 3 棵树；换进工作目录时 2 棵树 |
| `merge_ort_nonrecursive_internal`（merge-ort.c） | 三方合并：三棵树进去，一棵结果的树出来 | 不用 | 不用 | merge 1 次；rebase 2 次；快进 0 次 |

表里的次数都出自各例的日志，出处在对应的小节里。有一格我没有单独数：rebase 过程中 index.lock 建了几次。

读这张表：

1. 写对象只有一条路。不管是 add 写文件对象、commit 写目录对象和提交对象、合并写合并出来的文件对象，还是接收端把收到的包拆开，最后都落到 `write_loose_object`。所以对象的格式和名字的算法只在一处（§3.3、§4.2.3）。
2. 改名这一步是所有写操作的最后一步。index、分支文件、HEAD、远端的分支文件，都是先把新内容完整写进 `.lock`，再用一次改名换上。对象文件用的是「临时文件加硬链接」，效果相同：最终的名字出现时，内容已经写完（§3.7、§4.2.3）。这对应 C9·随时会被打断。
3. 引用总是最后才改。commit 是写完对象、写完 index 之后才改 main（§4.3.4）；checkout 是改完工作目录、写完 index 之后才改 HEAD（§5.3.7）；push 的接收端是对象入库之后才改它的 main（§4.4.4）；rebase 是全部提交搬完之后才改 topic（§6.4.6）。
4. 例二的那一套是例三的一部分。合并代码算出一棵结果的树之后，把它换进工作目录和 index 用的就是 `unpack_trees` 加 `twoway_merge`，和 `git checkout` 是同一段代码（§6.2.6）。所以第三篇 §6.3 那张规则表，管的不只是切分支。
5. merge 和 rebase 在最里面是同一个函数。区别在外面那一层：谁来挑三棵树，调几次，结果提交记几个父提交，最后挪哪个引用（§6.5）。

## §8 硬条件回扣

结论：九条硬条件在这一篇里都能落到具体的函数和行号上。下表每行一段代码、它回应的硬条件、调试器或系统调用里看到的依据。对应关系是我的解读，Git 的源码里没有这套编号。

| 代码 | 回应哪条硬条件 | 怎么回应的 | 在哪一节 |
|---|---|---|---|
| 写对象前拼头、算哈希（`write_object_file_prepare`、`format_object_header`，object-file.c） | C6·版本名没人发号 | 名字只由「类型 长度」的头加内容算出，不问任何别的机器。`docs/guide.md` 的 44 字节得到 `b87e30d`，手写程序算出同一个名字 | §3.3、§4.2.3、§4.5 |
| 对象已存在就不再写（`odb_freshen_object`） | C1·相邻版本大多相同 | 同样的内容只存一份 | §4.2.3 |
| `update_one` 里缓存有效就提前返回（cache-tree.c:293-296） | C1·相邻版本大多相同、C8·文件上万操作频繁 | 提交 B 时 `src` 目录没变，它的目录对象 `9e24f9d` 不重写；只写了 `docs` 和根两个 | §4.3.2 |
| 提交对象文本里的 tree 行和 parent 行（`commit_tree_extended`） | C2·版本要记来源、C3·一次改动跨多个文件 | 一个提交指向一整棵树；parent 行记着它从哪个提交来，merge 的提交有两行 | §4.3.3、§6.2.7 |
| index 记录里的大小和时间（`fill_stat_cache_info`） | C8·文件上万操作频繁 | add 时把文件的大小、时间、设备号、inode 抄进记录；切分支每写完一个文件立刻再抄一次 | §4.2.2、§5.3.6 |
| 锁文件加改名（lockfile.c、tempfile.c）；对象的临时文件加硬链接 | C9·随时会被打断 | 打断实验：收到终止信号时锁文件被清掉，index 没变；被强制杀死时 `index.lock` 留下，下一条命令报错，正式的 index 仍是完整的旧内容 | §3.7 |
| 引用最后才改 | C9·随时会被打断 | 系统调用的顺序里，改分支文件和改 HEAD 的改名都排在对象和 index 之后 | §4.3.4、§5.3.7 |
| push 只发新提交的树里有、旧提交的树里没有的对象（`pack-objects` 读入 `^旧` 和 `新`；这个算法偶尔会多发对方已有的，见 §4.4.3.1） | C1·相邻版本大多相同、C4·没有人人可写的服务器 | 新提交能走到 11 个对象，对方已有 7 个，只发 4 个，包 388 字节 | §4.4.3 |
| 接收端的隔离目录和连通性检查（`tmp_objdir_create`、`check_connected`、`tmp_objdir_migrate`） | C7·拿到的数据不可信 | 收到的对象先写进隔离目录，确认新提交能走到的对象都在，才搬进正式的对象库，之后才改引用 | §4.4.4 |
| 分支文件（`create_branch` 和引用事务） | C5·历史必然分叉 | 建分支只写一个 41 字节的文件和一行日志，不读 index，没有新对象 | §5.2 |
| `twoway_merge` 的逐路径判断；`verify_uptodate` | C8·文件上万操作频繁；宁可拒绝也不覆盖这一点九条里没有直接对应 | 只有两边不同的路径被打上要写或要删的标记；工作目录里有没提交的改动而目标要换掉它时，记下这个路径，整个切换不执行 | §5.3.5、§5.5 |
| 两边相同的子目录不读对象库（`all_trees_same_as_cache_tree`） | C1·相邻版本大多相同、C8·文件上万操作频繁 | 补充的例子里 `lib` 的目录对象一次都没被打开 | §5.7 |
| 三方合并先比名字（`collect_merge_info_callback`） | C1·相邻版本大多相同 | 7 个路径里只有 `src/main.c` 读了内容，`docs` 整个目录没有往下走 | §6.2.4 |
| 共同祖先（`repo_get_merge_bases`）；rebase 用父提交当共同祖先 | C2·版本要记来源、C5·历史必然分叉 | merge 沿 parent 行找到 `b945320`；rebase 每搬一个提交直接取它的父提交 | §6.2.2、§6.4.4 |

## §9 回到最初的问题

结论：你问的四件事，这一篇都落到了具体的函数上。建分支快，是因为那条代码路径上只有一个引用事务，没有任何一步和仓库里有多少文件有关。切分支快，是因为只有两边不同的路径会被打上标记，后面删和写只处理带标记的记录。还没有做的是打包文件的字节和差异怎么选基、index「按整秒比」那条规则在代码哪里、远端在另一台机器上时的传输。

你最初的问题是：「这次我想探索git如何维护版本，分支，操作文件的，想了解git用什么技术，什么核心原理来解决这些问题的。比如，如何快速创建分支，如何快速切换分支，怎么支持切换分支的时候 文件也快速的切换。三大区域的功能是什么，如何支持git完成这些工作的。」

| 问的是什么 | 这一篇从代码上答到哪 | 还剩什么 |
|---|---|---|
| 怎么维护版本 | add 把内容写成文件对象并在 index 里记一条（§4.2）；commit 按 index 写目录对象，只写变了的目录，再写提交对象，文本里有 tree 行和 parent 行（§4.3）；这些对象的名字都在 `write_object_file_prepare` 一处算出（§3.3） | 打包文件的字节格式、差异的基怎么选，这一篇没有进代码 |
| 如何快速创建分支 | `cmd_branch` → `create_branch` → 一个引用事务：建 `topic2.lock`，写 40 加 1 个字节，追加一行日志，改名（§5.2）。整条路径不读 index，不写对象，不碰工作目录 | 分支很多、存在 packed-refs 里时的路径没有跑 |
| 如何快速切换分支，文件怎么跟着换 | `unpack_trees` 同时走当前提交和目标提交的两棵树，`twoway_merge` 逐个路径判断；只有两边不同的路径被标成要删或要写；`check_updates` 先删后写，只处理带标记的记录；写回 index；最后 `refs_update_symref` 改 HEAD（§5.3）。例子里 6 个路径只动了 3 个，没有新对象 | 目标提交的对象文件被打开了两次，原因没有查；冲突和带 `-m` 的切换没有跟 |
| 三大区域的功能和怎么配合 | 代码里它们是挂在 `struct repository` 上的几样：对象库 `struct object_database`、index `struct index_state`、引用 `struct ref_store`，工作目录只是一个路径（§3.6）。每条命令动哪几处见 §1 的图和 §7 的表 | 无 |

你在动笔前补的两条要求：

| 要求 | 做到哪 | 在哪一节 |
|---|---|---|
| 顺着 add、commit、push、rebase、merge 讲源码，讲关键的数据结构和架构代码 | 七条命令各有调用链的步骤表、关键函数的源码段和调试器里的值；结构体集中在源码地图一节 | §3 到 §6 |
| 从代码上说清 rebase 和 merge 的区别 | 一张对照表：进合并代码的入口、共同祖先从哪来、三棵树各是哪棵、结果提交几个父提交、最后动哪个引用、进几次；最里面是同一个函数 | §6.5 |

留给后面的：

1. 和另一个系统的对比。第四篇 §5.7 提到同一个月出现的 Mercurial 是每个文件一份只追加的存储。
2. 这一篇没有进代码的几样：打包文件和差异、commit-graph、index 的「按整秒比」、远端在另一台机器上时的传输、合并时的改名检测。

## 没有直接看到的

结论：下面按章节列出这一篇里没有直接观察到、或者只看到结果没有看到过程的地方。正文里遇到时都写明了，这里汇总。

### §3 源码地图

- 对端子进程（`receive-pack`、`unpack-objects`、`rev-list`、`pack-objects`）没有放进 gdb，函数名来自源码和 `GIT_TRACE`（§3.1）。
- `struct tag` 和 `parse_tag_buffer` 没有运行，例子里没有标签对象；`parse_blob_buffer` 没有被调到（§3.3）。
- 读对象时校验哈希（`parse_object_with_flags`）只读了源码，日志里没有看到（§3.3）。
- 多线程读 index、`name_hash` 和 `dir_hash` 建好之后的内容，没有看（§3.4）。
- packed 后端的读写没有运行，例子里没有 `packed-refs` 文件；reftable 后端没看（§3.5）。
- `atexit` 处理函数 `remove_tempfiles_on_exit` 是否被调到，只由 `exit(3)` 之后锁没了推断，没有断点停在其中（§3.7）。
- 切换、提交、合并的其他步骤被打断之后的状态没有测，只测了 `git add` 写 index 这一步（§3.7）。
- 没有统计一次 `git commit` 总共读写了哪些文件。

### §4 例一

- receive-pack、unpack-objects、rev-list、pack-objects 的函数级细节（函数名、变量值、环境变量）没有在原来的 push 进程树里看到；调试器只跟了 git push 本身，其余是把 strace 录下的输入字节喂给单独启动的进程重放得到的。对端的系统调用顺序是在原进程树上用 strace 直接看到的。
- for-each-ref（rev-list 的子进程）和 maintenance（分离出去的后台进程）的内部没有单独跟。
- GIT_TRACE_PACKFILE 没有产生文件，包的原始字节靠 strace 还原。
- 没有看到 fsync 或 fdatasync；我没有去查 core.fsync 的默认值，只记录没有发生。
- 没有 hook：pre-commit、pre-receive、post-receive 只看到被调用后直接返回，没有看到 hook 执行。
- add_to_index 里 mode 走 create_ce_mode 还是 ce_mode_from_stat 分支，日志没有记录。
- index 的读取是 mmap，不在 strace 的 read 里，所以读 index 只看到 openat。

### §5 例二

- `post_checkout_hook`（builtin/checkout.c:1231）：实验仓库没有 hook，strace 里只有一个进程，hook 路径没有观察。
- `report_tracking`（builtin/checkout.c:952）：没有上游分支时不打印，有上游分支的情形没有观察。起点是远程分支的 `git branch`（`setup_tracking`（branch.c:252） 会写配置）没有跑。
- `git switch` 只用 gdb 追到 `twoway_merge`，并用 plain 日志确认结果相同，没有单独跑完整 strace；§5.8 表里「起作用的地方」是读源码的结论，没有逐个挂调试器走。
- index 文件内部格式没有解析，只记了写入的字节数（493、494 加 20）；T3 的 index 比 T2 多 1 字节，原因没有查。
- `core.fsync` 的默认值没有查，只看到 strace 里没有 fsync。
- 并行 checkout、稀疏检出、子模块、LFS 和过滤器、延迟检出没有走到。
- 本地改动和目标冲突的其他情形没有跑：没跟踪文件挡路（`verify_absent` 报错）、目录和文件冲突、`git checkout -m`。已经 add 的改动被拒绝这一种后来补跑了，见 §5.5.1。
- `branch.c` 里「分支已存在」的错误路径（refs/files-backend.c:2601–2605）只读了源码，T1 没走到。
- `write_entry` 走流式写（`streaming_write_entry`）是从源码和 strace 次序推出来的，没有在这个函数上设断点，也没有在 `read_blob_entry`（entry.c:92） 上设断点。
- `preserve_ignored` 和 `.git/info/exclude` 的对应（D2-b-T2.log 第 72 行）是从次序推的，没有在 `setup_standard_excludes`（dir.c:3480） 上设断点。
- 切换被打断时的情形（index 已写、HEAD 未改）没有实际打断过；锁文件被杀死时的行为见 §3.7。
- 提交对象被打开两次的原因、`refs/heads/feature` 被打开三次各来自哪一行，没有验证。
- 第三篇 §6.2 的 100 个文件的仓库没有挂调试器，它是否走了 `traverse_by_cache_tree` 没有验证，只验证了补充仓库里 `lib/` 走了。
- T1 没有在不开 strace 时测耗时。
- 事实记录和日志、源码对不上的地方：事实记录里 `verify_uptodate_1` 的 `ie_match_stat` 调用写成 unpack-trees.c:2231，源码里是 2241；事实记录里 `write_entry` 的步骤写成 `read_blob_entry` 后 `open_output_fd`，而 strace 里是先创建文件后读文件对象，源码里普通文件走 `streaming_write_entry`；事实记录里小程序是 96 行，`wc -l` 是 98 行；`D2-d-timeline.log` 第 6 行说 A 次总时长约 30 毫秒，同一份日志里 `execve` 到退出是 45.5 毫秒（第 29 行），`git command` 区域是 34.85 毫秒（第 68 行）。正文按日志里的数字写。

### §6 例三

- 冲突情形（§6.6）没有用调试器跟，`record_conflicted_index_entries`（merge-ort.c:4634）怎么写出三个编号只看到结果。
- 子进程（`git stash create`、`git maintenance run --auto`、`git notes copy --for-rewrite=rebase`、`--continue` 时的 `git commit`）只在 strace 里看到，没有在调试器里跟，它们内部做了什么没有展开。
- `traverse_trees`（tree-walk.c:434）内部的排序、`paint_down_to_common`（commit-reach.c:53）的循环体、`xdl_merge`（xdiff/xmerge.c:684）怎么找出不重叠的改动，都没有读；只看到调用顺序、输入和输出。
- `commit_tree_extended` 内部怎么拼出作者行和提交者行没有展开，只看到传入的参数和最后的提交文本。
- rebase 待办清单先写 7 位名字、编辑后重写成 40 位，这是读源码（rebase-interactive.c:125–132、sequencer.c:6517–6532）得到的，没有在调试器里逐步跟。
- `--onto`、`--rebase-merge`、`--fork-point`、autostash、`-X` 选项、改名检测的实际效果没有检查；本例没有改名，`detect_and_process_renames` 只确认返回 clean=1。
- 有重叠改动或改名时，merge 和 rebase 的最终目录对象是否仍相同，没有测。
- `--abort` 时 README.md、src/main.c 被写回的动作，rebase 那次 strace 只记录了删除类调用。

## 和预测不一样的地方

结论：下面按章节列出实测和我事先写下的预测不一样的地方，每条都是某一条预测里的一个细处。九条预测的总表和编号在 §2.4。

### §3 源码地图

- 盘上的 index 条目结构不在 `cache_entry` 旁边的头文件里，在 `read-cache.c:1663`（§3.4）。
- 锁文件除了 `atexit` 清理，还有五个信号的清理函数；SIGKILL 清不了（§3.7）。
- `struct commit` 里的树指针叫 `maybe_tree`，可能为 NULL，要经辅助函数读（§3.3）。

### §4 例一

- 预测：写对象的函数是 write_object_file。实测：2.53.0 里是 odb_write_object → odb_write_object_ext → odb_source_loose_write_object → write_loose_object（`D1-c-add.log` 第 106–129 行）。
- 预测：临时文件靠 rename 或 link 变成最终名。实测：link 加 unlink，没有 rename（`D1-b-add.log` 第 28–29 行）。
- 预测：事务锁 main.lock、追加两个 reflog、改名。实测：事务的名字是 HEAD，先取 HEAD.lock 再取 main.lock，reflog 先 HEAD 后 main，HEAD.lock 最后被删除，提交之后还有删除 AUTO_MERGE 的第二个事务（`D1-c-commit.log` 第 185–269 行）。
- 预测：先喂新值再喂 ^旧，参数里没有 -q。实测：先 ^旧 后新，参数末尾有 -q（`D1-c-push.log` 第 104–123 行）。

### §5 例二

- 预测（`check_updates` 先删后写，HEAD 最后改）：被替换的 `src/main.c` 不是在删除阶段删的，是写入阶段重新创建前 unlink 的（`D2-b-T2.log` 第 88、92 行）；HEAD 是三样结构里最后改的，但 HEAD 改名之后还有 `remove_branch_state` 对 `AUTO_MERGE.lock` 和 `packed-refs.lock` 的创建与删除（`D2-b-T2.log` 第 118–137 行）。已在 §5.3.6 写成三行。
- 预测（两边同名且对象相同的子目录整棵跳过，里面的路径不到判断函数）：基础场景里没有目录触发捷径；补充场景里只省了读目录对象和逐项遍历，里面的路径仍各调一次 `twoway_merge`（`D2-c-T2lib.log` 第 44–67 行）。已在 §5.7 写成三行。
- 预测（`index.lock` 在写 index 之前才创建）：它在 `merge_working_tree` 的第一条语句里创建（`D2-b-T2.log` 第 61 行）。已在 §5.3.3 写成三行。

### §6 例三

- 预测：merge 进 ort 一次，直接进 non-recursive 入口。实际是进一次，但入口是 `merge_ort_recursive`（merge-ort-wrappers.c:54），经 `merge_incore_recursive`、`merge_ort_internal` 才到 `merge_ort_nonrecursive_internal`；rebase 才是直接进 non-recursive 入口（§6.2.3、§6.4.4）。
- 预测：README.md 和 src/extra.c 都在遍历回调里定案。实际只有 README.md 在回调里定案；src/extra.c 在 `process_entry` 的 `filemask == 4` 分支取 theirs，仍然没读内容（§6.2.4）。
- 预测：待办清单是 `pick <名字> <说明>`。实际是 `pick <名字> # <说明>`，另有 `.backup` 文件和注释；给人编辑的那一份名字是 7 位，之后重写成 40 位（§6.4.2）。
- 预测：`ORIG_HEAD` 在 rebase 结束时写。实际在开始时由 `reset_head`（reset.c:52）写，值是旧 topic 头 `8b65486`，结束时没有再写（§6.4.3）。

## 待核

### 第三篇待核的几条，这一篇有了结果

| 第三篇待核的说法 | 这一篇的结果 | 在哪一节 |
|---|---|---|
| 第 5 条前半：切换结束前 `AUTO_MERGE.lock` 和 `packed-refs.lock` 各被创建又删除两次，用途没有查 | 切换的最后一步清理上次合并留下的状态，其中两处各删一次 AUTO_MERGE 这个引用。删引用也走引用事务，所以每次都先建这两个锁文件再删掉。AUTO_MERGE 本来不存在，两次都是空删 | §5.3.7 |
| 第 6 条前半：index 的锁文件为什么一开始就创建 | 在代码里的位置找到了：`merge_working_tree` 的第一件事就是拿 index 的锁，然后才读 index。为什么这样排，源码里没有注释说明，我的理解是整个「读、改、写」期间都要占着锁 | §5.3.3 |
| 第 8 条：`git switch` 内部是不是用同一套规则 | 是。`git switch` 和 `git checkout` 汇到同一个函数，里面调 `unpack_trees`，回调函数就是 `twoway_merge`，它的各个分支和手册那张表逐行对得上 | §5.3.5、§5.8 |
| 第 9 条：在每一步被打断之后仓库是什么状态，没有实测 | 测了一处：`git add` 拿着 index 的锁、还没写完时被打断，三种打断方式各留下什么。提交、切换、合并的中间各步没有逐个打断 | §3.7 |
| 第 10 条：`git merge-base` 怎么找共同祖先 | 找到了函数：`repo_get_merge_bases`，里面从两个提交同时往回走并给走到的提交做标记。算法本身这一篇没有展开 | §6.2.2 |
| 第 12 条：冲突那一刻写出的对象是什么，`.git/AUTO_MERGE` 里写了什么 | 冲突时写出的是带冲突标记的文件对象，和一个把它包含进去的根目录对象。AUTO_MERGE 里写的就是这个根目录对象的名字 | §6.6 |
| 第 14 条：`git merge` 内部是不是用 `git read-tree` 的那套编号 | 不是同一段代码。`git merge` 默认走 merge-ort.c，自己同时遍历三棵树；index 里的 1、2、3 号是它在有冲突时最后写进去的。写进去的那一步这次没有用调试器跟 | §6.2.4、§6.6 |

### 这一篇里不是日志直接给出的、是我推出来或没有看全的

1. 接收端的 `git receive-pack` 和它起的几个子进程，不是在原来那次 push 的进程里用调试器跟的。做法是用 strace 录下它们收到的字节，另起一个同样的进程在调试器下重放。重放时打包进程的输出和录下的包逐字节相同，其余几个进程只对了结果（§4.4.4）。
2. 三条命令的系统调用里都没有出现 fsync。Git 里控制这件事的配置默认值是什么，没有读源码确认（§4.2.5、§4.3.4）。
3. 「index 的锁为什么一开始就拿」是我的理解，源码里没有注释这样写（§5.3.3）。
4. 切换时目标提交的对象文件被打开了两次，原因没有查（§5.3.2）。
5. 冲突的两种情形只有前后记录和系统调用，没有调试器的跟踪。有冲突时 index 里的 1、2、3 号是哪个函数、哪一步写进去的，没有逐步看（§6.6）。
6. 合并里的改名检测只确认了这一例里它什么都不用做，没有专门做一个有改名的例子（§6.2.4）。
7. 「被强制杀死后留下 `index.lock`，正式的 index 仍是完整的旧内容」：前半句是实测，后半句是从「新内容只写进了锁文件」推出来的，杀死之后没有再用校验和验一遍旧 index（§3.7）。
8. 进程正常退出时锁文件由退出处理函数清掉：只看到锁文件确实没了，没有在那个函数上停下来（§3.7）。
9. 调试器的日志和带时间的日志各只跑了一遍。时间线上的数字是一台虚拟机上一次运行的结果，换一台机器会不同（§5.3.8）。
10. 各段代码对应哪条硬条件（§8 的表和各节里写「这对应」的地方）是我的解读。
11. 这一篇只跟了本机路径当远端的 push。远端在另一台机器上、走 ssh 或 http 时的代码路径没有跟（§4.4）。
12. 对照的只有 2.53.0 一个版本。文中说「2.53.0 里没有某个函数」的地方，没有去查它是哪个版本改的名字。
13. 切换结束时删 `AUTO_MERGE` 这个引用为什么要连 `packed-refs` 一起锁，是我的理解，没有读源码确认（§5.3.7）。
14. rebase 的待办清单先写 7 位名字、编辑之后重写成 40 位，是读源码得到的，没有在调试器里逐步跟（§6.4.2）。
15. 普通文件写进工作目录时「先创建文件、后读文件对象」是因为走了流式写，这是从源码和系统调用的次序推出来的，没有在那个函数上设断点（§5.3.6）。

## 修订记录

| 时间 | 修订摘要 | 触发原因 |
|---|---|---|
| 2026-11-22 | 初稿：源码地图；例一 add、commit、push；例二建分支和切分支；例三 merge 和 rebase；三个例子里反复出现的代码；硬条件回扣。十四张示意图，二十六张终端图，八十四段对照过原文的源码，四个手写小程序 | 按你重新定的写法：顺着命令讲源码，三个例子，讲关键的数据结构和架构代码，多用例子多用图；保留调试器实跑和小程序，不写「别的做法」 |
| 2026-11-22 22:55 | 新增 §5.5.1（两个文件都改了，在改完没 add、add 完没 commit、commit 完三个时刻各切一次：`README.md` 前两个时刻都走 `keep_entry` 不被检查；`src/main.c` 没 add 时被 `verify_uptodate_1` 拦、add 后被 `reject_merge` 拦，两种错误类型共用一句报错；commit 后两个文件都被换掉。实验 T6，三张终端图，两段源码）；§5.5 末尾和「没有直接看到的」里相应两句改掉 | 你对提问的回答「main.c会检查，readme应该不检查把 因为没改过」（前半句对；`README.md` 在题目里是改过的，不检查的原因是它在两个提交里相同） |
| 2026-11-22 23:20 | 新增 §6.4.5.1（搬 T2 时祖先如果用 B：原例子里要多做一次内容合并，结果碰巧相同；T1' 被手改过一行时，祖先用旧 T1 干净，祖先用 B 冲突；所以 rebase 的祖先取被搬提交的父提交。实验 T7，四次 `git merge-tree`，两张终端图） | 你对提问的回答「最初签出来的那个祖先commit，不需要合并了。」（后半句对；祖先不是最初的 B，是 T2 的父提交旧 T1） |
| 2026-11-22 23:45 | 新增 §4.4.3.1（push 发的是「新提交的树里有、旧提交的树里没有的对象」，不是严格的「对方没有的」：把文件改掉再改回原样连 push 两次，第二次发了 4 个对象，其中 3 个对方已有；接收端对已有对象只更新修改时间；两次的包里各有 2 个差异对象。实验 T8，两张终端图，三段源码）；§0、§4.4.3、§8 里「对方缺的」三处措辞改准 | 你对提问的回答「变化了的4个」（方向对；实验结果是你的说法比我原来写的「对方缺的」更接近代码的算法） |
| 2026-11-23 | 四处措辞改准：硬条件速查里 C1·相邻版本大多相同 一条、§4.4 的标题和结论里的「对方缺的」「对方没有的」改成和 §4.4.3.1 一致；§2.3 里对四个小程序的说明分开写（前两个不调用 Git，后两个调用底层命令）；§2.3 里核对过的源码段数从 84 改成现在的 88 | 写第七篇时通读前六篇，发现这几处和后来补的小节不一致 |
