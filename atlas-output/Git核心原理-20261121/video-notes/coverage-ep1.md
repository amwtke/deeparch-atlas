# ep1 What 覆盖与证据矩阵（第二轮）

输入原文 `Git核心原理-atlas.md` 第 92~835 行（第一篇 §0~§10 加待核、过渡段）。产物：`ascii-src/git-ep1-what.vmd`（41 场景）、`pics/ep1-summary-card.json/png`。未改原文、stages、原 SVG。

主线：开头的问题 -> 三个问题和前提 -> 实验设计 -> 总图（拆两场）-> init、写文件、add、第一次提交 -> 三种对象内容与连接 -> 第二次提交（4 个新对象、parent）-> 三个时刻表（逐格讲）和实测 -> 五步（拆两场）-> 第三版不 add 就提交 -> 停在第 4 步（图拆左右两场）-> 建分支与手写 -> 切分支（切到 feature、在 feature 上提交、切回 main、切回 feature）-> 13 个对象（图拆两场）-> 三种对象 -> 三个区域 -> Git 不是什么 -> 六个问题 -> 总结卡 -> 预告。

| 原文必讲项 | 画面载体 | 场景 | 处理 |
|---|---|---|---|
| 导读的问题原话；三个问题和一个前提 | text + text | 2、3 | 保留；用任务书统一说法 |
| §0 结论四条 | 分散到总图、三个时刻、建分支、13 个对象、总结卡 | 5~6、17、28、34~35、40 | 合并；不单独念四条 |
| §1 总图（01-overview）| html_slide 01-overview.png，同一张图用两次 | 5、6 | 逐区讲：先讲图怎么读（方框、实线、虚线），再讲工作目录、index；第二场讲对象库、引用、箭头上的命令、右边的切分支；右栏「四件事落在图上哪里」不逐条念，原因是四件事已在后面各实验里分别回答 |
| §2.0 实验怎么做的（三个文件、字节数、11 步、四遍哈希相同）| text 实验设计 | 4 | 保留；字节数放进画面和口播 |
| §2.0 日志三种行、补充脚本清单、S00 环境 | — | — | 不讲：属于读日志的技术说明，视频里每张图都有标题，观众不需要 |
| §2.1 git init | html_slide s01-init-a | 7 | 补回；说明刚建好的仓库里有什么、没有什么；hooks 示例脚本个数原文标待核，不讲 |
| §2.2 写两个文件 | html_slide s02-write | 8 | 补回；git 目录不变、git status 两个问号、index 为空 |
| §2.3 git add | html_slide s03-add | 9 | 保留；blob 大小等于文件字节数、文件名在 index、哈希前 2 位当目录名、压缩 |
| §2.4 第一次提交 | html_slide s04-commit1-a | 10 | 保留；3 个新对象、main 41 字节、共 5 个 |
| §2.4 commit/根 tree/src tree 内容 | code_explain 实测（逐行取自原文代码块）| 11 | 保留 |
| §2.4 连接关系 | ascii 框图 + sidebar | 12 | 保留 |
| §2.5 第二次提交 | html_slide s05-commit2-a + ascii 双栏 + code_explain 第二次提交的 commit | 13、14、15 | 补回终端图与 commit 内容；parent 一行单独讲；每层 tree 换新、快照、第一版 blob 保留 |
| §2.5.1 三个时刻那张表 | spotlight 报幕 + ascii 表 + html_slide s05x-moments-a | 16、17、18 | 保留；场景 17 先讲怎么读，再三个时刻各一段，逐格讲工作目录、index、对象库、main 指向的提交、总数，最后讲 git status 的 M；场景 18 讲实测和两种 git diff 的现象，只讲看到的输出，不引文档；表后四格依据说明不讲，原因是只是证据来源的备注 |
| §2.5.1 用户的回答原话 | — | — | 不讲：视频里不引用对话原话 |
| §2.5.3 五步拆分（01-add-commit-steps）| html_slide 同一张图用两次 + statemap | 19、20、21 | 整图保留，逐行讲；原文标待核的「内部是否按五步做」「第 3 步 index 改了什么」不讲 |
| §2.5.3 S05z 终端图 | — | — | 不上屏：五步的每一步已在整图里逐行讲过，终端图只是同一信息的日志形式，再放一遍重复；两张清单的对应关系已并入 19、20 的口播 |
| §2.5.2 第三版不 add 就提交 | html_slide s05y-third-version-a | 22 | 保留；status 两列 M 只用前面两个时刻的实测现象对照，不引文档 |
| §2.5.4 停在第 4 步 | html_slide 01-unreachable-commit 用两次（左、右）+ html_slide s05za | 23、24、25 | 整图逐半讲；git log、git fsck 实测；没人指向的提交；没人指向的提交以后会不会被清掉，原文标待核，不讲 |
| §2.6 建分支 | html_slide s06-branch | 27 | 补回 |
| §2.6.1 手写分支文件 | text 实验设计 + html_slide s06x-a | 26、28 | 保留；「仓库很大时耗时」原文标待核，不讲 |
| §2.7 切到 feature | html_slide s07 | 29 | 补回；git checkout 与 switch 是否等价原文标待核，不讲 |
| §2.8 在 feature 上提交 | html_slide s08-commit3-a | 30 | 补回；src tree 的两行内容并入 35 的共用讲解，不再单独放代码场景 |
| §2.9 切回 main、切回 feature | html_slide s09、s10 + timeline | 31、32、33 | 补回 s10；「Git 怎么决定动哪些文件」明确留后面 |
| §2.10 最后清点、13 个对象清单表 | 并入场景 34 开头 + 13 个对象图 | 34 | 终端图 s11-final-a 不上屏：内容是同一个 13 个对象的清单，已有关系图逐层讲；清单表的大小列不逐行念 |
| §2.10 13 个对象关系图（01-example-objects）| html_slide 同一张图用两次 | 34、35 | 整图逐层讲：引用、commit、根 tree、src tree、blob；谁指向谁；README 的 blob 被三个根 tree 共用、主程序文件第二版被两个 src tree 共用；回扣 C1·相邻版本大多相同、C2·版本要记来源 |
| §3 三种对象各存什么、哈希两点 | layers | 36 | 保留；tag 原文标待核，不讲；哈希用什么算留第 2 集 |
| §4 三个区域各管什么 + 四个互不相同的时刻 | ascii 表 + sidebar | 37 | 保留；「实验里哪一步看到它变」一列不上屏，原因是四个时刻已在旁白里逐个说 |
| §5 关键词表 | — | — | 不讲：各词在场景里已逐个解释 |
| §6 Git 在系统里的位置 | 并入场景 38 | 38 | 压缩：只留 git 目录里全是普通文件和目录；「没有常驻后台服务」原文标待核，不讲；上层工具（编辑器、图形界面、GitHub）与本集主线无关，不讲 |
| §7 Git 不是什么三条 | text + sidebar | 38 | 保留；「改动是拿两份快照比出来的」原文标待核，不讲 |
| §8 讲什么不讲什么 | — | — | 不讲：这一集的范围已在场景 1、3 交代 |
| §9 留给后面的六个问题 | text + sidebar（线索） | 39 | 保留；六个问题全列，线索带前三个 |
| §10 回到开头的问题 | 总结卡 + 场景 40 | 40 | 压缩：用总结卡收 |
| 待核清单 | — | — | 不讲（各条已在对应项里避开）|
| 第一篇末尾对第二篇的过渡 | spotlight 预告 | 41 | 保留 |

终端留档图上屏 14 张：s01-init-a、s02-write、s03-add、s04-commit1-a、s05-commit2-a、s05x-moments-a、s05y-third-version-a、s05za-stop-before-ref、s06-branch、s06x-branch-by-hand-a、s07-switch-feature、s08-commit3-a、s09-switch-main、s10-switch-back。手绘图 4 张全部完整上屏，其中 01-overview、01-add-commit-steps、01-unreachable-commit、01-example-objects 各用两次（分上下或左右讲）。源码：无 Git 源码；code_explain 两处都是实测输出（原文 §2.4、§2.5 代码块逐行）。

## 相对原文的事实修正

- 任务书「ep1 重点」里写的「6 个文件的小仓库」：原文是三个文件（README.md、src/main.c、src/util.c），视频按三个文件讲。
- 其余无。
