# ep6 Comparison 覆盖与证据矩阵（第二轮，放开时长）

输入原文 `Git核心原理-atlas.md` 第 11915~14355 行。产物：`ascii-src/git-ep6-comparison.vmd`（72 场景，第三轮收紧）、`pics/ep6-summary-card.json/png`。未改动原文、stages、原 SVG。

结构：开场 -> 怎么比、八项预告 -> Subversion 的几样东西（工作副本、数据库、原文副本、服务器版本文件、版本号怎么涨）-> 总图 -> 三件事（C4 是根）-> 出身、设计目标、2010 年定位、强项、短处、谁在用 -> 八项对照，每项按「要完成什么 -> Subversion 做法和实测 -> Git 做法和实测 -> 硬条件 -> 代价」-> 两边的人怎么说对方、迁走的项目、说法不一致 -> 九条硬条件回扣 -> 总括、回到最初的问题 -> 总结卡 -> 预告。

| 原文必讲项 | 画面载体 | 处理 |
|---|---|---|
| §0 三件事 + C4 是根 | ascii 三栏表 | 保留 |
| §1 总图 06-overview | html_slide，图后口播读图、左右分区讲 | 保留 |
| §2 方法、耗时是下限（§2.6） | text | 保留；预测对照表 P65~P73 不讲：是作者自检，不影响观众理解 |
| §3.1 初衷、设计目标三条、2010 年提案、官网定位 | timeline、layers、text | 补回：官网定位句、设计目标三条；self-hosting 日期保留，2004 年切出 1.0 分支的日期只在「说法不一致」里讲 |
| §3.2 擅长、§3.3 不擅长（含 Fogel 的话、开发者笔记、1.5 发行说明） | ascii + 口播引语 | 补回大部分；稀疏检出、svn:externals 不讲：原文自己说没有实测，与主线无关 |
| §3.4 谁在用 | ascii | 保留 |
| §4.1 各有哪几处存东西 | ascii「Subversion 的几样东西」+ 总图 | 保留（新增场景） |
| §4.2 三个时刻、svn add 不存内容、已跟踪文件 svn add 报错 | 06-three-moments 图、ascii 三个时刻表、两张终端图 | 保留；每个时刻一段口播 |
| §4.3 提交：客户端、服务器 9 步、7 次强制落盘、写锁 12 毫秒；Git 11 步 | 06-commit-server 图拆两场 + ascii 并排 | 保留；Git 一侧只说「没有看到」 |
| §4.4 没有暂存区时怎么挑改动 | ascii | 保留；只提交一个文件里的一部分改动两边没实验，如实说 |
| §4.5 200 KB 改一行、skip-delta、打包 | ascii、text | 补回：跳跃式差异、Subversion 打包和 Git 打包各一两句；rep-cache 不讲：原文说「靠它认出内容相同」只是读数字的解读 |
| §5 版本号：服务器定、被拒、主干缺号、Git 名字 | timeline、终端图、ascii | 保留；UUID 的建仓脚本细节不讲：与主线无关 |
| §6 建分支（读图、规模、5000 个文件的版本文件） | timeline、06-branch、ascii、终端图 | 保留；§6.4 标签用一句话并入「第三项要完成什么」 |
| §7.1~§7.2 切分支 | timeline、终端图、06-switch、ascii | 保留；图文数字不一致见下 |
| §7.3 七种情形 | 06-switch-local 拆四场（读图、a b、c d、e f g）+ 终端图 | 补回：逐格讲 |
| §7.3 三个时刻表、默认不同的理由 | ascii 四栏表（每个时刻一段口播）、layers | 保留；Subversion 的 commit 完那一格原文没测，写「没有测」 |
| §7.3.1 git checkout -m | 终端图 | 保留；已 add 的加 -m 拒绝（退出码 128）并入同一场 |
| §8.1~§8.4 合并、mergeinfo、再合并 | 06-merge 两场（读图；主控改写的合并结果场，保留其意思）、终端图、ascii | 保留；与下一场不再重复 |
| §8.5 冲突与收尾 | statemap、ascii | 补回：Subversion 收尾、Git 收尾 |
| §8.6 rebase、§8.7 对照、弱点引语 | text、ascii | 保留 |
| §9.1 服务器不在 | code_explain 实测、终端图、ascii | 保留；Git 离线终端图不上屏：与分类表重复 |
| §9.2 各占多大 | ascii | 保留；vacuum 前后终端图不上屏：数字已在口播 |
| §9.3 被打断 | 终端图、statemap、ascii | 保留；cleanup 之后的终端图不上屏：并入恢复一场 |
| §10.1 Linus 2007 | ascii | 保留 |
| §10.2 Karl Fogel、另一位开发者的话（原文是 Ben Collins-Sussman，口播不念名）、官方书序言 | text | 补回 |
| §10.3 迁走的项目 | ascii、text | 保留 |
| §10.4 说法不一致 | text | 补回：挑三处（Apache 是否已换、1.0 日期、来源等级） |
| §11 总表 | 各项 ascii 并排 + 总括 | 合并 |
| §12 硬条件回扣 | ascii（九行）一个场景 | 补回 |
| §13 回到最初的问题 | text | 保留 |
| 没有直接看到的、和预测不一样的地方、资料清单、待核 | — | 不讲：核对说明，与画面无关；其中「没有测」的几处已按原文口径带进口播 |
| 7 张手绘图 | 06-overview、06-three-moments、06-commit-server、06-branch、06-switch、06-switch-local、06-merge | 全部出现 |

终端留档图用了 10 张（第三轮删了 add-tracked、switch-nodes、tree-conflict、git-parents，并删去说法不一致、跳跃式差异、各项小结、迁走项目细节等）：svn-add、svn-add-tracked、svn-out-of-date、svn-log-gaps、branch-revfile-5000、switch-nodes、switch-conflict、switch-tree-conflict、switch-git-refuse、switch-git-m-d、merge-svn-prop、merge-git-parents、offline-svn、interrupt-state。

## 相对原文的事实修正

无。有一处原文自己前后不一致，口播避开了：§7.2 正文写 Git 切 5000 个文件时 newfstatat 有 5438 次，06-switch 图里写 5441 次，口播只说「五千多次」。

还有两处口径按原文收窄：Git 的 fsync 只说「这几条命令的跟踪里没有看到」；2011 年柏林笔记原文没写年份，口播不写年份。
