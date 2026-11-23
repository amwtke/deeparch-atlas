# 第二轮：放开时长，把内容讲清楚（主控写）

用户在第一轮起草之后新给的要求（原话）：「大电影视频 不要有时间约束。以讲清楚内容为首要目的。总体不太夸张都行。」

所以第一轮任务书里「篇幅」一节的分钟数全部作废。其余规则（硬禁令、白话、不用类比、三个时刻表、源码和实测逐字、旁白禁词、自检）全部照旧。

## 这一轮要做什么

在你已经写好的那一集上改，不是重写。目标：一个没读过原文的人，只看视频就能跟上每一步。

1. 把第一轮为了压时长而写得太紧的口播放开。现在很多段是一串结论和数字连着说，听的人跟不上。每个场景按这个顺序说够：这一步要回答什么问题 -> 做了什么（实验怎么设计、预期是什么）-> 看到了什么（数字指给观众看在画面哪里）-> 这说明什么、回应哪条硬条件。一句话只说一件事。
2. 手绘图逐区讲：先说图怎么读（横向是什么、纵向是什么、颜色或线型表示什么），再按区域一块一块讲，最后说从图上能得出什么。一张图的口播可以分成几段，也可以拆成连续两个场景（同一张图用两次，分别讲上半和下半）。
3. 终端留档图：先说这条命令在做什么、为什么要看它，再念关键的那一两行输出是什么意思。
4. 第一轮覆盖表里因为时长标成「不讲」「压缩」的原文必讲项，重新过一遍：对理解主线有帮助的，补回来；确实是枝节的，继续不讲，在覆盖表里写明理由不再是「时长不够」。
5. 新出现的词第一次说到时，用一句白话解释它是什么。
6. 每段口播仍不超过 150 字；讲不完就多分几段或多拆一个场景。场景数不限。
7. 长度没有上限，也不要为了长而加和主线无关的内容。大致范围：比现在长三成到一倍都可以。

## 读音（用户原话：「注意文中的专有词的读音 不要读错了」）

配音是中文音色，试听发现它读不准一批英文词。口播（`[narration]` 里的文字）请这样处理，画面上的文字不受影响、照常写英文：

1. 下面这些词不要出现在口播里，换成中文说法，英文留在画面上：
   - strace -> 系统调用跟踪；gdb -> 调试器；reflog -> 引用日志；zlib -> 压缩（或「压缩库」）
   - mtime -> 修改时间；ctime -> 状态变更时间；inode -> 文件编号（第一次说明「也就是 inode」可以省掉，直接说文件编号）；uid、gid -> 属主、属组；lstat、stat -> 读文件属性
   - openat、linkat、unlinkat、renameat、rename、link、unlink -> 打开、建硬链接、删名字、改名
   - fsync、fdatasync -> 强制落盘；SIGKILL、kill -9 -> 强制杀掉；SIGTERM -> 终止信号
   - dangling commit -> 没人指向的提交；trunk -> 主干；revision -> 版本；svnserve -> Subversion 的服务器程序
   - read-tree、write-tree、update-cache、commit-tree、receive-pack、pack-objects、rev-list、dircache、revprops、packed-refs -> 说它是做什么的（例如「把目录树读进 index 的那条命令」「接收对象的那个程序」「打包对象的程序」「汇总文件」），名字放画面上
   - Ubuntu、SHA-256、UUID、CRID、DIRC 这类 -> 不念，或者用中文说（「另一种哈希算法」）
2. 带下划线的长函数名（如 merge_ort_nonrecursive_internal、ref_transaction_commit、mark_edge_parents_uninteresting、verify_uptodate_1）：口播里说「这个函数」「逐个路径判断的函数」「检查文件有没有改的函数」，函数名放在画面标题或高亮说明里。全集口播里直接念出名字的函数不超过 5 个，只留最关键、最短的（如 twoway_merge、keep_entry、reject_merge）。
3. 人名：Linus Torvalds、Junio Hamano、Chris Mason、David Woodhouse、Karl Fogel、Larry McVoy 可以念。其余人名（Tridgell、Pitre、Baudis、Mackerras、Barkalow、Kuivinen、Riesen 等）口播里说「另一位开发者」「提出这个补丁的人」，名字写在画面上。
4. 文件路径和带点的文件名：口播里说「main 点 c 这个文件」不如直接说「主程序文件」「那个 README 文件」「index 的锁文件」「HEAD 的锁文件」；路径放画面上。
5. 可以照常念的英文：Git、git add、git commit、git status、git log、git branch、git switch、git checkout、git merge、git rebase、git push、git fetch、git gc、git fsck、git stash、index、HEAD、main、feature、topic、blob、tree、commit、parent、merge、rebase、push、Subversion、svn copy、svn switch、svn add、CVS、RCS、Monotone、BitKeeper、Btrfs、SHA-1、C1 到 C9。
6. 中文里容易读错的字尽量避开歧义：「记着」写成「记下了」或「记有」；数量后面的「行」（一行、第 23 行）可以照写。

## 注意：磁盘上的 vmd 已经被主控改过

你第一轮交回之后，主控直接改过 `D/video-notes/ascii-src/` 下你那一集的 vmd（具体改了什么见发给你的消息）。如果你是用临时脚本生成 vmd 的，重新生成会把这些改动冲掉。两种做法任选：直接编辑磁盘上的 vmd；或者先把主控的改动抄进你的脚本再生成。交回前确认这些改动还在。

## 交回

同样三个产物（vmd、总结卡、覆盖表）原地更新，自检四项重做，汇报 30 行以内：新的场景数、口播字数、估时；补回了哪些原文项；口播里还剩哪些英文词（列出来，方便主控送去试听）；主控的改动是否都还在。
