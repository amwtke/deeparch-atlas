# 提取笔记 D：git-rebase-vs-merge-deeparch.md

源文件：<deeparch-video 仓库>/deeparch-video-output/zh/git-rebase-vs-merge/git-rebase-vs-merge-deeparch.md（3713 行，120677 字节）。
下文行号默认指这个 md；写「vmd L…」指同目录 git-rebase-vs-merge-video-script.vmd 的行号。
第 1–8、10 节只写文档里有的内容；第 9 节和第 11 节用了我自己的知识 / 实测。
重放环境：git version 2.54.0 (Apple Git-157)，临时仓库在 <临时目录>/git-scan/replay-D/ 下（脚本 g1.sh … g15.sh）。

---

## 1. 这篇回答什么问题；为什么这么长

### 1.1 回答什么问题
副标题（L3）：「共同点、区别、底层原理到实战 —— 从 three-way merge 算法到 cherry-pick 循环的完整剖析」。核心问题：把一个分支的工作合到另一个分支，merge 和 rebase 有什么区别、底层怎么实现、什么时候用哪个。主论点（L19、L36、L3683）：两者底层都靠 three-way merge，rebase 是「cherry-pick 循环」，每一步仍是 three-way merge；rebase 必须改 SHA 是因为 parent 变了（L1624–1673、L2765–2779）；merge 非破坏性，rebase 重写历史，所以公共分支用 merge、私有分支用 rebase（L2730–2763、L3461–3498）。
一句话总结原文（L3683）：「Merge 是保留历史的"记录者"，Rebase 是美化历史的"编辑者"——两者底层都依赖 three-way merge 算法，选择哪个取决于你对"历史"的态度。」
末尾声明（L3713）：「本文基于 Git 2.44 (2024) 版本分析。核心算法自 Git 2.34 (ort 策略默认化) 以来保持稳定。」

### 1.2 为什么这么长（实测行数统计）
- 三引号围栏内的行：2796 行，占全文 3713 行的约 75%。其中 ```bash 1251 行、无语言标记的文本块（ASCII 图、时间线、表格）1192 行、```c 353 行。围栏外非空行只有 332 行，空行 353 行。
- 按 H2 分：三层剖析（L311–1989）里 bash 616 行 + c 353 行 + 文本图 342 行；端到端场景时间线（L1991–2479）文本块 449 行；Q&A（L2728–3156）bash 260 + 文本 57 行；API 参考附录（L2481–2724）bash 208 行；架构全景图（L139–309）文本图 141 行；高级话题 99 行。
- 重复内容：同一事实多处重复。three-way merge 的「O/A/B 判定」在 L219–245、L979–1060、L2282–2285、L2857–2888 讲了四遍；「rebase 改 SHA」在 L31、L472–473、L1605–1608、L1624–1673、L2765–2779、L3696 讲了多遍；cherry-pick 循环在 L276–307、L1150–1246、L2105–2207、L3127–3154 讲了四遍；merge 与 rebase 的冲突对比在 L35、L113–115、L393–424、L487–514、L2273–2384 反复出现；时间线（L1991–2479）把前面章节的流程再演一遍。
- 内容性质：几乎所有「命令输出」都是手写的示意（哈希是 a1a1a1a、c0c0c0c0 这类占位，没有真实运行记录）；大段 C 代码是「简化版」伪代码（见第 6 节）；L2481–2724 是 git 选项/配置的清单式附录；L3608–3631 版本表、L3635–3677 延伸阅读是列表。
- 另有 5 处 `<!-- @facetime -->` 人物卡片（Scott Chacon L317、Junio Hamano L853、Elijah Newren L1426、Linus L1529、Jeff King L3162）和若干 `<!-- @video -->` 视频标注（L9、L49、L141、L315、L534、L851、L981、L1152、L1527、L1993、L2783、L3637），是给视频流水线用的元数据。

### 1.3 vmd 和 desc.txt 里有、md 里没有的内容（只列这些）
- vmd L294：Scott Chacon「也是 GitHub 的联合创始人」（md L320 只说 Pro Git 作者）。
- vmd L526：「2005 年 Linus Torvalds 创建了 Git，但很快就把维护权移交给了 Hamano。从那以后近二十年，Git 的每一个关键算法改进，包括 merge、rebase、rename detection，都经过了他的审核和把关。」（md L856 只说「长期维护者」）。
- vmd L1410：「Google 和 Facebook 的大型 monorepo 基本上就是这种模式」（trunk-based；md L3540–3554 没有）。
- vmd L1436：Peff「很多性能优化特性——commit-graph、partial clone——都有他的贡献」（md L3165 只说「性能优化有深入的研究」）。
- vmd L907：「cherry-pick，从 1.2 秒降到 0.03 秒，提速了四十倍」「升级到 2.34 以上就能自动享受这个性能红利」（md Q12 只有表，无「四十倍」）。
- vmd L501、L894、L880：反复说「ort 比 recursive 快五十倍」「Linux 内核七万个文件，差距高达五十倍」。（md 里同时有 500 倍 L1469 和 50x L3067/L3182，见第 9 节。）
- vmd L1494：「这二十年的演进史」，把版本表讲成叙事；vmd L936：rename detection「相似度超过百分之五十就认为是重命名……还会用匈牙利算法找全局最优匹配」（md L1390、L1397 有同样内容，只是 vmd 说得更肯定）。
- vmd L1214–1265、L1551–1574 等：把 md 的 Q&A、evil merge 改成口播，没有新增事实。
- vmd 删掉了 md 的全部 C 伪代码、5.x API 附录、7.x/8.x 大部分命令块、思维导图和延伸阅读。
- desc.txt：「merge-ort 如何实现 50 倍性能提升，Elijah Newren 的架构突破」；「安全机制全覆盖：reflog、rerere、force-with-lease、ORIG_HEAD 保你万无一失」。没有 md 里没有的事实。

---

## 2. 目录树（标题 + 行号范围）

```
L1-6    # Git Rebase vs Merge 深度架构分析（标题 + 副标题）
L7-46   ## 概览
  L26   ### 核心数据一览（7 行对比表）
  L38   ### 本文目标读者
L47-138 ## 生活类比：用一个故事理解 rebase 和 merge
  L51   ### 故事背景：两个厨师的菜谱
  L68   ### Merge 方式：开会合并
  L92   ### Rebase 方式：重新抄写
  L109  ### 当冲突出现时
  L117  ### 为什么不能 rebase 已发布的菜谱
  L127  ### 类比总结
L139-310 ## 架构全景图（ASCII Art）
  L143  ### 1. Git 分支整合全景
  L186  ### 2. Merge vs Rebase 分支图对比
  L219  ### 3. Three-Way Merge 算法概览
  L247  ### 4. Git 对象模型
  L276  ### 5. Rebase Cherry-Pick 循环
L311-1990 ## 三层剖析
  L313-848  ### 操作层
    L322  #### 3.1.1 git merge 基础用法（ff / 三路 / 冲突 / 历史）
    L450  #### 3.1.2 git rebase 基础用法（标准 / 冲突 / pull --rebase）
    L532  #### 3.1.3 交互式 Rebase（squash/reword/edit/drop/exec/reorder）
    L635  #### 3.1.4 git rebase --onto
    L696  #### 3.1.5 Merge 策略（recursive/ort/octopus/ours/subtree，-X 选项）
    L748  #### 3.1.6 实用工作流组合（feature / Gitflow / trunk-based）
    L820  #### 3.1.7 查看和比较历史
  L849-1524 ### 函数逻辑层
    L858  #### 3.2.1 Merge Base 计算（含 C 伪代码、criss-cross）
    L979  #### 3.2.2 Three-Way Merge 算法详解（含 diff3、ll_merge/xdl_merge 伪代码、tree 级 vs 文件级）
    L1150 #### 3.2.3 Rebase 的 Cherry-Pick 循环（含 do_rebase 伪代码、.git/rebase-merge/）
    L1285 #### 3.2.4 Merge Commit 的创建过程（cmd_merge 伪代码、MERGE_HEAD）
    L1360 #### 3.2.5 Rename Detection
    L1424 #### 3.2.6 ort vs recursive 策略对比
    L1483 #### 3.2.7 Reflog：安全网
  L1525-1990 ### 底层原理层
    L1534 #### 3.3.1 Git 对象模型（含 SHA-1 计算）
    L1624 #### 3.3.2 为什么 Rebase 必须改变 SHA
    L1675 #### 3.3.3 DAG 与分支拓扑
    L1724 #### 3.3.4 Pack 文件与对象存储
    L1760 #### 3.3.5 Git 引用机制（含 lock+rename）
    L1807 #### 3.3.6 Index 在 Merge/Rebase 中的角色（stage 0/1/2/3）
    L1861 #### 3.3.7 Diff 算法
    L1923 #### 3.3.8 rerere
L1991-2480 ## 端到端场景时间线
  L1995 ### 4.1 场景一：Feature Branch Merge
  L2105 ### 4.2 场景二：Feature Branch Rebase
  L2209 ### 4.3 场景三：Interactive Rebase Squash
  L2273 ### 4.4 场景四：Merge 冲突解决
  L2331 ### 4.5 场景五：Rebase 冲突解决
  L2386 ### 4.6 场景六：rebase --onto 精确变基
  L2433 ### 4.7 场景七：Octopus Merge
L2481-2727 ## API 参考附录
  L2483 5.1 git merge 参数 / L2523 5.2 git rebase 参数 / L2564 5.3 cherry-pick / L2586 5.4 merge-base
  L2599 5.5 rerere / L2613 5.6 Plumbing / L2657 5.7 关键配置项
L2728-3157 ## 常见问题 Q&A
  L2730 Q1 该用哪个 / L2765 Q2 SHA 为什么变 / L2781 Q3 重复提交 / L2829 Q4 merge --squash vs rebase+squash
  L2857 Q5 three-way vs two-way / L2890 Q6 preserve-merges vs rebase-merges / L2924 Q7 fork-point
  L2945 Q8 撤销 merge / L2969 Q9 pull --rebase / L2994 Q10 fixup!/squash! / L3023 Q11 拆分 commit
  L3052 Q12 ort 快多少 / L3079 Q13 evil merge / L3106 Q14 保留时间戳 / L3127 Q15 rebase 与 cherry-pick
L3158-3237 ## 常见问题 Q&A（进阶）
  L3160 Q16 monorepo 性能 / L3209 Q17 二进制文件 merge
L3238-3332 ## 危险操作与规避
  L3240 7.1 为什么不能 rebase 已推送分支 / L3275 7.2 force push 与 force-with-lease / L3301 7.3 rebase 后恢复
L3333-3460 ## 高级话题
  L3335 8.1 commit-graph / L3364 8.2 sparse checkout / L3381 8.3 partial clone / L3396 8.4 worktree / L3423 8.5 hooks
L3461-3501 ## 实战决策树
L3502-3557 ## 团队工作流对比（L3504 GitHub Flow / L3522 Gitflow / L3540 Trunk-Based）
L3558-3607 ## Merge vs Rebase 思维导图
L3608-3634 ## Git 版本演进中的 Merge/Rebase 里程碑
L3635-3678 ## 延伸阅读（书籍 / 源码文件 / 博客 / 视频 / 工具 / RFC）
L3679-3713 ## 总结（一句话总结 L3681；核心要点 L3685；版本声明 L3713）
```

---

## 3. 概念清单（术语 / 文档给的定义 / 行号）

| 术语 | 文档给的定义（尽量照抄） | 行号 |
|---|---|---|
| merge | 「一种非破坏性的操作。它创建一个新的"合并提交"（merge commit），这个提交有两个父节点，保留了完整的分支拓扑结构。」 | L13 |
| rebase | 「一种历史重写操作。它将一系列提交"移植"到新的基点上，生成全新的提交（新的 SHA），产生一条线性的历史记录。」 | L15 |
| merge commit | 有两个 parent；「merge commit 的关键特征：有两个 parent」 | L13、L390、L1326 |
| merge base | 「两个分支的最近公共祖先（merge base）」「（Lowest Common Ancestor, LCA）」 | L22、L860 |
| three-way merge | 「Git 合并操作的核心算法。无论是 git merge 还是 git rebase（的每一步 cherry-pick），底层都依赖这个算法。」输入 O=merge base、A=ours、B=theirs | L983、L1010–1015 |
| two-way merge | 「（只比较两个版本）无法区分"谁做了修改"」 | L987 |
| fast-forward | 「main 分支在 feature 分支创建之后没有新的提交时，merge 只需要把 main 指针向前移动即可，不需要创建 merge commit」 | L326 |
| --no-ff | 「强制创建 merge commit（即使可以 fast-forward）」 | L355–357、L785–786 |
| 冲突标记 | `<<<<<<< HEAD … ======= … >>>>>>> feature`（L414–418）；另一处写成 `<<<<<<< ours … >>>>>>> theirs`（L1036–1040） | L414、L1036、L2295 |
| diff3 冲突格式 | 「Git 支持 diff3 冲突格式，显示原始版本」；`git config merge.conflictstyle diff3` | L1046–1059、L2661 |
| criss-cross merge | 「当 DAG 中存在 criss-cross merge 时可能有多个 merge base」 | L870–871、L956–977 |
| 虚拟 merge base | 「用 merge 的结果作为新的 "虚拟" merge base」；「这就是 "recursive" 名称的由来」 | L972、L975 |
| cherry-pick | 「cherry-pick 本质上是一次 three-way merge，其中 merge base 是被 cherry-pick 的 commit 的 parent」；「选择性移植」 | L1173–1175、L3565–3567 |
| rebase = cherry-pick 循环 | 「Rebase 的核心机制是 cherry-pick 循环：对于 feature 分支上的每一个 commit，在新的基点上"重放"（replay）。」 | L1154 |
| 交互式 rebase | 「Git 中最强大的历史编辑工具，允许你对一系列提交进行重新排序、合并、修改、删除等操作。」 | L536 |
| todo list / 指令 | pick/reword/edit/squash/fixup/drop/exec，定义见 L549–555 | L543–555 |
| squash / fixup | 「squash = 合并 + 编辑消息；fixup = 合并 + 丢弃消息（更常用）」 | L570–575 |
| --onto | 「rebase 最灵活但也最容易混淆的用法。它允许你精确控制"从哪里开始"和"变基到哪里"。」`git rebase --onto <newbase> <upstream> <branch>` | L637–665 |
| 合并策略 -s / 策略选项 -X | 「与策略（-s）不同，选项是策略的参数」；「-s ours 忽略所有变更，-X ours 只在冲突时选择 ours」 | L730–736 |
| recursive | 「（默认，Git < 2.34）递归查找 merge base，处理 criss-cross merge」 | L701–703 |
| ort | 「"Ostensibly Recursive's Twin"」「性能更好，内存效率更高」「ort 是 recursive 的替代品，由 Elijah Newren 开发」「Git >= 2.34」默认 | L705–710、L1429、L1449 |
| octopus | 「一次合并多个分支，不能处理需要手动解决的冲突」 | L712–716、L2443–2444 |
| ours（策略） | 「忽略 feature 分支的所有变更，只是在历史中记录"已合并"」 | L718–722 |
| subtree | 「将一个项目作为子目录合并进来」 | L724–726 |
| resolve | 「简单的三路合并（不递归处理多 merge-base）」 | L2501 |
| tree-level / file-level merge | 「tree-level 处理文件的增删改名；file-level (ll_merge) 处理内容合并」 | L1131–1147 |
| ll_merge / xdl_merge | 「ll_merge 是文件级别的 three-way merge」；「xdl 是 libxdiff 库的前缀」 | L1068、L1077–1078 |
| rename detection | 「Git 不显式跟踪重命名，而是通过内容相似度来推断」；默认阈值 50% | L1367–1368、L1390 |
| MERGE_HEAD / MERGE_MSG / MERGE_MODE | 冲突时创建：「被合并分支的 tip SHA / 默认的 merge commit message / merge 模式标记」 | L1346–1348、L2301–2303 |
| Index stage 0/1/2/3 | 「Stage 0 = 已解决/无冲突；Stage 1 = merge base 版本；Stage 2 = 当前分支版本 (ours)；Stage 3 = 合并分支版本 (theirs)」 | L1822–1826 |
| reflog | 「记录了 HEAD 和分支指针的所有移动历史」 | L1486 |
| ORIG_HEAD | 「Git 在执行 merge/rebase/reset 等操作前自动保存的 HEAD 位置」 | L1502–1504、L1767 |
| rerere | 「Reuse Recorded Resolution」；「第一次遇到冲突并解决后 Git 记录冲突内容和解决方案；下次遇到相同的冲突 Git 自动应用」 | L1929–1935 |
| content-addressable store | 「Git 的底层是一个内容寻址的键值存储（content-addressable key-value store），所有数据都以四种对象类型存储」 | L1536 |
| 四种对象 | blob（文件内容，不含文件名）/ tree / commit / tag | L1541–1548 |
| DAG | 「节点 = commit 对象；边 = parent 引用（从子到父）」 | L1678–1681 |
| 分支 / HEAD | 「分支只是一个指向 commit 的指针」「HEAD 是一个指向当前分支的符号引用」 | L1707、L1711 |
| loose object / pack file | 松散对象 `.git/objects/xx/…` zlib 压缩；pack 用 delta 压缩 | L1729–1752 |
| Myers / Patience / Histogram / Minimal diff | 见 L1868–1887 | L1866–1891 |
| --rebase-merges | 「会重新创建 merge commit」，用 label/reset/merge 指令 | L2899–2921 |
| --preserve-merges | 「（Git 2.22 废弃）只是"保留" merge commit 的存在，但不会真正重新执行 merge」 | L2893–2897 |
| fork-point | 「考虑 reflog 的更智能的分叉点」 | L2928 |
| fixup!/squash! 前缀 + autosquash | 「fixup! 的 commit 自动排在对应 commit 后面」 | L2994–3014 |
| evil merge | 「一个包含了额外变更的 merge commit」 | L3082 |
| force-with-lease | 「只有当远端的 feature 和你上次 fetch 时一样才会 force push」 | L3284–3288 |
| commit-graph / generation number | 「缓存 commit 的拓扑信息，加速 merge-base 计算」「generation number（距 root 的最大距离）」 | L3338–3357 |
| 重复提交问题 | rebase 已 push 的分支后，别人拉取会「产生了重复的提交」 | L2781–2813、L3240–3273 |

---

## 4. 机制流程（按步骤，带行号）

### 4.1 merge 怎么找共同祖先
文档讲了（L858–977、L2013–2021）：
1. 「Git 使用 BFS（广度优先搜索）在 commit DAG 上查找 LCA」（L876）。
2. 从两个 tip 各自向 parent 方向走；一个节点同时被两边标记就是候选（L896–899、L929–935）。
3. 「实际的 paint_down_to_common 函数使用位标记（PARENT1, PARENT2）来标记可达性」，另有 STALE 位（L901–905）。
4. 代码伪码里用优先队列「按时间戳排序」（L912）。
5. 标记传播：「如果当前节点从分支 A 可达，那么它的所有祖先也从分支 A 可达」（L942–948）。
6. 时间线版（L2013–2021）：b2b2 标 PARENT1，a3a3 标 PARENT2，b1b1 ← PARENT1，a2a2 ← PARENT2，c0c0 同时有两个标记「交汇点」，merge_base = c0c0c0c0。
7. 多个 merge base（criss-cross）：recursive 策略 ①找到所有 merge base ②递归 merge 它们 ③结果当虚拟 base ④再做最终三路合并（L969–976）。
8. commit-graph 的 generation number 剪枝（L3354–3357）。
没讲：merge-base 返回多个时 ort 与 recursive 在虚拟 base 上具体怎么做（只在表里说「递归 merge（纯内存）」L1446–1447）。

### 4.2 三路合并怎么逐文件 / 逐行判定
- 文件级（tree-level，L1131–1147、L2030–2054）：对每个文件：只在 A 加→直接加入；只在 B 加→直接加入；只在 A/B 删→移除；A、B 都改→调用 ll_merge；A 改 + B 删→modify/delete 冲突；A 重命名 + B 修改→跟踪重命名；「... 更多情况」。
- 行级（L1010–1041）：Step 1 分块，「使用 diff 算法（patience diff / histogram diff）分别计算 diff(O, A) 和 diff(O, B)」；Step 2 逐区域比较，表 L1024–1033：三方相同→取原样；只有 A 改→取 A；只有 B 改→取 B；A、B 改法相同→取 xyz；改法不同→冲突；Step 3 对冲突区域写冲突标记。
- xdl_merge 伪码（L1092–1125）：对 O-A、O-B 各做 diff；遍历两组变更，检查重叠；「如果重叠且改动不同 → 冲突」；否则自动合并；返回冲突数。
- 与 L219–245 的简图一致，但简图的行 L240、L242 重复写了「O=A≠B → 取 B」（见第 9 节）。

### 4.3 merge 冲突时 index 和工作目录的状态（L393–424、L1807–1834、L2273–2329）
1. 输出 `Auto-merging src/config.py` / `CONFLICT (content): Merge conflict in src/config.py` / `Automatic merge failed; fix conflicts and then commit the result.`（L398–401）。
2. index：Stage 1/2/3 条目分别是 base/ours/theirs 的 blob（L2289–2292）；`git ls-files -u` 显示三行（L1830–1833）。
3. 工作目录：带冲突标记的文件（L2294–2299）。
4. 写 `.git/MERGE_HEAD`、`MERGE_MSG`、`MERGE_MODE`（L2301–2303）。
5. 用户编辑 → `git add`：计算新 blob，移除 Stage 1/2/3，写 Stage 0（L2313–2316）。
6. `git commit`：检测 MERGE_HEAD，读 MERGE_MSG 作默认消息，创建 parent1=HEAD、parent2=MERGE_HEAD、tree=当前 index 的 commit，更新分支，清理三个文件（L2318–2326）。
7. 解决冲突的本质：「将 stage 1/2/3 的条目替换为一个 stage 0 的条目」（L1857–1858）。

### 4.4 rebase 怎么一条条重放提交（L1150–1246、L2105–2207）
1. 解析参数：upstream=main，onto 默认 = upstream（L2114–2118）。
2. 算 merge base（L2119–2120）。
3. 收集要重放的 commits：「从 A3 向上遍历到 C0；排除从 B2 可达的 commits；按拓扑序排列（最旧 → 最新）」（L2122–2126；伪码 L1202–1205）。
4. 保存初始状态到 `.git/rebase-merge/`：head-name、orig-head、onto、git-rebase-todo（L2128–2132）。
5. detach HEAD 到 onto：「rebase 期间 HEAD 处于 detached 状态」（L1207–1209、L2134–2137）。
6. 逐个 cherry-pick：base=parent(commit)、ours=当前 HEAD、theirs=commit；创建新 commit：tree=merge 结果，parent=当前 HEAD，author=原 author（保留），committer=当前用户，message=原 message（L1177–1182、L2139–2160）。
7. 更新分支指针，re-attach HEAD（L2190–2193）。
8. 清理：删除 `.git/rebase-merge/` 目录（L2195–2196）。
9. 写 reflog：HEAD 和 feature 各一条 `rebase (finish): ...`（L2198–2200）；输出 `Successfully rebased and updated refs/heads/feature.`（L2203–2204）。
细节：每步 diff 写成「diff(C0, B2) = main 的变更」「diff(C0, A1) = A1 的变更」（L2147–2148）；第二步 base=parent(A2)=A1，ours=A1'（L2165–2167）。

### 4.5 交互式 rebase（L532–633、L2209–2271）
1. `git rebase -i HEAD~4`，编辑器显示 todo（L540–555）。
2. 修改指令：squash（合并并编辑消息）、fixup（合并并丢弃消息）、reword（保存后编辑器再次打开）、edit（在该 commit 暂停，可 `git commit --amend` 后 `--continue`）、drop、exec（每个 commit 后跑 `make test`）、改行序即重新排序（L558–633）。
3. 时间线（L2212–2271）：解析 todo → detach HEAD 到 upstream（C2）→ pick A1 → fixup A2：先 cherry-pick 产生临时 commit，再「Amend：将临时 commit 合并到 A1'」，生成 A1''，message 取 A1 的（L2244–2252）→ fixup A3 同理生成 A1'''→ 更新分支指针。
4. 其他拆 commit 方法（Q11，L3023–3050）：`edit` 停下后 `git reset HEAD~1`，分批 add/commit，再 `--continue`。
5. autosquash（Q10，L2994–3021）：`git rebase -i --autosquash main`；todo 里 fixup! commit 自动排到对应 commit 后面。

### 4.6 rebase 中断后继续 / 放弃
- 冲突时暂停：「保存进度到 .git/rebase-merge/」（L1219）；写 stopped-sha=A2、done=[pick A1]、git-rebase-todo=[pick A3]（L2354–2357）；输出 `error: could not apply a2a2a2a... Feature commit 2` 等（L496–498）。
- `git rebase --continue`：读 `.git/rebase-merge/` 状态；用解决后的 index 创建 A2'；继续 pick A3；更新 feature；清理（L2368–2381）。
- `git rebase --abort`：「恢复到 rebase 前的状态」（L509–510）；`--skip` 跳过当前冲突的 commit（L512–513）；`--quit`「放弃 rebase 但不恢复」（L2547）；`--edit-todo`（L2548）。
- 「这些文件让 rebase 可以在中断后恢复，--continue / --abort / --skip 都依赖这些文件」（L1265–1266）。
- 进度文件示例（L1270–1283）：git-rebase-todo 剩 A2、A3；done 有 A1；msgnum=1，end=3，「共 3 个 commit，已完成 1 个」。
- 其他恢复手段（L3301–3329）：`git reset --hard ORIG_HEAD`；reflog + `git reset --hard HEAD@{n}`；`git rebase --abort`（仅进行中有效）；先建备份分支。
- 未讲：`--abort` 具体回滚哪些文件/ref；rebase 冲突时 ours/theirs 方向相对 merge 是反的（见第 10 节，文档只在 L2343–2345 写了 ours=A1'、theirs=A2）。

### 4.7 其他流程
- merge commit 创建（cmd_merge 伪码 L1290–1338）：解析目标→找 merge base→判断 fast-forward→try_merge_strategy→冲突则写 MERGE_HEAD 返回→否则创建两个 parent 的 commit。
- 完整 merge 时间线（L1998–2102）：解析参数→解析 feature→当前 HEAD→merge base→检查 ff→选 ort→tree-level merge（Step A diff、B 分类、C ll_merge、D 构建结果 tree）→更新工作区和 index→创建 commit→lock+rename 更新 ref→写 reflog→输出 `Merge made by the 'ort' strategy.`
- ref 更新原子性（L1793–1805）：创建 `.lock`→写入→rename→失败则删 `.lock`。
- octopus（L2436–2477）：多个目标时自动选 octopus；预测有冲突就拒绝；依次合并每个分支；最后一个 commit 多个 parent。
- rerere（L1923–1987）：见第 3 节；存储 `.git/rr-cache/<conflict-id>/preimage|postimage`；匹配基于冲突内容 hash，不是文件名。
- --onto（L635–694、L2386–2431）：三个参数含义；replay 的是「从 D2 可达但从 T2 不可达的 commits」。
- --force-with-lease 检查（L3290–3294）：读 `.git/refs/remotes/origin/feature`，检查远端是否仍指向该 SHA；是则允许，否则拒绝。
- merge --abort 在 5.1 里列出（L2518）但没有流程描述。

---

## 5. 数字和格式（原文短句 + 行号）

- 路径：`.git/rebase-merge/` 下：head-name「原始分支名 (refs/heads/feature)」、orig-head「原始 HEAD (A3 的 SHA)」、onto「变基目标 (B2 的 SHA)」、interactive「是否是交互式 rebase」、git-rebase-todo「剩余待处理的 commits」、done「已处理完的 commits」、message「当前 commit 的消息」、author-script「当前 commit 的作者信息」、amend「是否正在 amend」、stopped-sha「冲突停止时的 commit SHA」、msgnum / end「进度 (第几个/共几个)」（L1252–1263）。
- L2129–2132 的时间线里 head-name 写成 `= feature`（不是 refs/heads/feature）。
- merge 冲突文件：`.git/MERGE_HEAD`、`.git/MERGE_MSG`、`.git/MERGE_MODE`（L1346–1348）。
- `.git/` 层次（L1765–1787）：HEAD、ORIG_HEAD、MERGE_HEAD、FETCH_HEAD、refs/{heads,remotes,tags,stash}、logs/{HEAD,refs/heads/...}、packed-refs。
- `.git/refs/heads/main` 内容「(40 个十六进制字符)」（L1709）；`.git/HEAD`：`ref: refs/heads/main`（L1713）。
- reflog 位置：`.git/logs/HEAD`、`.git/logs/refs/heads/...`（L1509–1510）。
- loose object：「SHA 前 2 位为目录」「每个文件 = zlib 压缩的 (header + content)」（L1731–1735）；pack：`.git/objects/pack/pack-<sha>.pack` 和 `.idx`（L1738–1740）。
- rerere：`.git/rr-cache/<conflict-id>/preimage、postimage`（L1938–1941）。
- commit-graph：`.git/objects/info/commit-graph`；内容含 commit OID、tree OID、parent 列表、generation number、commit date（L3345–3352）。
- SHA 计算：「SHA = SHA-1(header + content)；header = "<type> <size>\0"」（L1588–1590）；`SHA-1 = hash(type + size + content)`（L271）；`SHA-1("blob 14\0Hello, World!\n")`（L1593）。
- 示例 commit 原始格式（L1565–1570、L382–388）：tree / parent / author `Alice <alice@example.com> 1709283600 +0800` / committer / 空行 / message。tree 条目格式 `100644 blob 7a8b9c... README.md`、`040000 tree 9f0a1b... src`（L1574–1576）。
- `git ls-files -u` 格式：`100644 abc123 1  foo.py   ← base`（L1831）。
- index：`CE_STAGEMASK (0x3000)`、`CE_STAGESHIFT 12`；「stage = (ce_flags >> CE_STAGESHIFT) & 3」（L1850、L1854–1855）。
- 位标记：`PARENT1 (1u << 0)`、`PARENT2 (1u << 1)`、`STALE (1u << 2)`（L903–905）。
- 过期：「默认保留 90 天（gc.reflogExpire）」（L1495）；「可达的: gc.reflogExpire = 90 天；不可达的: gc.reflogExpireUnreachable = 30 天」（L1518–1519、L2719–2723）。
- 重命名：「默认阈值: 50%」（L1390）；`-X rename-threshold=50`（L742）；`rename-threshold=<n>`「（0-100）」（L2508）；`merge.renameLimit = 7000`（L2670）；`diff.renameLimit = 1000`（L2705）。
- 版本：recursive 默认「Git < 2.34」，ort 默认「Git >= 2.34」（L701、L705、L1449、L2496–2497）；commit-graph「Git 2.18+ 引入」（L3338）；`--preserve-merges（Git 2.22 废弃）`（L2893）；版本表 L3611–3630（见第 9 节）；文末「基于 Git 2.44 (2024)」（L3713）。
- 性能数字：ort「对大型仓库的性能提升可达 500 倍」（L1469）；性能表 O(n^2) 最坏 vs O(n) 典型（L1440）；Q12 表：merge 无冲突 18.4s→0.36s，有冲突 21.7s→0.41s，rebase 50 commits 60.1s→1.23s，cherry-pick 1.2s→0.03s，「speedup ≈ 50x」，仓库「~70000 文件」，声称「来自 Elijah Newren 的测试数据」（L3055–3067）；Q16「使用 ort 策略（50x 加速）」（L3182）；「基于 chromium 仓库量级」：~100,000 文件，merge (ort) ~0.5s，merge (recursive) ~25s，rebase 10 commits ~5s，rebase 100 commits ~50s（L3199–3206）；commit-graph「merge-base 查找速度提升 ~10x」「Linux 内核 ~100万 commits」（L3360–3361）；rename detection「O(n*m)」（L1442、L3171）。
- 时间线耗时：merge「总耗时: ~21ms」（L2102）；rebase「~28ms」（L2206）；squash 示例 T+23ms（L2265）；octopus T=16ms（L2471）。
- 源文件行数（L3645–3653）：merge-ort.c ~5000、merge-recursive.c ~3500、sequencer.c ~6000、builtin/merge.c ~1800、builtin/rebase.c ~2000、ll-merge.c ~500、libxdiff/xmerge.c ~600、diffcore-rename.c ~1500、commit.c ~2000。
- 其他数字：octopus 示例「结果的 merge commit 有 4 个 parent！」（L2473）；时间线 diff 「3 个 hunks / 2 个 hunks」（L2063–2064）；pull.rebase 配置值 `false | true | merges | interactive`（L2698）。
- 命令格式：`git rebase -i HEAD~4`（L540）；`git rebase --onto <newbase> <upstream> <branch>`（L640）；`git revert -m 1 <merge-commit-sha>`「-m 1 表示保留第一个 parent（main）的内容」（L2949–2950）；`git push --force-with-lease=feature:<expected-sha> origin feature`（L3297）。
- todo 指令文本（L549–555）：`p, pick = use commit as is` / `r, reword = use commit, but edit the commit message` / `e, edit = use commit, but stop for amending` / `s, squash = use commit, but meld into previous commit` / `f, fixup = like "squash", but discard commit message` / `d, drop = remove commit` / `x, exec = run command (the rest of the line)`。
- --rebase-merges todo 格式（L2904–2918）：`label onto`、`reset onto`、`pick …`、`label feature-A`、`merge -C m1m1 feature-B`。

---

## 6. 源码引用

文档没有声明具体的 git 源码版本。仅 L3713 说「基于 Git 2.44」（对分析而言，不是对代码片段）。所有 C 代码都被明确标成「简化」，没有一段来自真实源码的原文复制。逐个：

| 位置 | 声称 | 性质 |
|---|---|---|
| L878–954 | 「Git 源码简化版 (commit.c / merge-base 相关)」：`struct commit`、`struct commit_list`、`PARENT1/PARENT2/STALE`、`get_merge_bases()` | 示意性伪代码。L901 提到真实函数 `paint_down_to_common`，但给出的 `get_merge_bases` 主体是文档自写的循环 |
| L1064–1089 | 「Git 源码中的 ll-merge（low-level merge）文件：ll-merge.c」`ll_merge(...)`，调用 `xdl_merge` | 标「简化」。函数名 ll_merge/xdl_merge 是真实的；参数表和函数体是简化版 |
| L1091–1125 | 「xdl_merge 的核心逻辑（libxdiff/xmerge.c）」，含 `xdl_diff(orig, mf1, &xscr1)`、`emit_conflict_marker`、`emit_merged_content` | 示意性伪代码（代码里有 `// ...` 和 `...` 占位） |
| L1131 | 「Tree-Level Merge (merge-recursive.c / merge-ort.c)」 | ASCII 流程，不是代码 |
| L1187–1246 | 「简化的 rebase 流程 (sequencer.c / rebase.c)」：`do_rebase`、`get_merge_base`、`collect_commits`、`checkout_detach`、`do_cherry_pick`、`save_rebase_state`、`update_ref` | 示意性伪代码 |
| L1287–1338 | 「merge commit 的创建 (builtin/merge.c 简化)」：`cmd_merge`、`lookup_commit`、`get_merge_bases`、`is_ancestor`、`update_ref`、`try_merge_strategy`、`write_merge_head`、`create_commit` | 示意性伪代码 |
| L1364–1402 | 「rename detection 的核心 (diffcore-rename.c)」：`struct diff_rename_dst`、`diffcore_rename`、`estimate_similarity`、`record_rename`、`find_best_rename_matches`；「使用匈牙利算法找最优匹配」 | 示意性伪代码 |
| L1472–1481 | 「merge-ort.c 的核心结构」`struct merge_result {tree; conflicts; clean}` | 示意性 |
| L1585–1608 | SHA-1 计算（C 注释 + 伪式） | 说明性，非真实代码 |
| L1836–1859 | 「index entry 的 C 数据结构 (cache.h)」：`struct cache_entry`、`CE_STAGEMASK`、`CE_STAGESHIFT` | 字段列表看起来最接近真实结构，但没有声明「简化」 |
| L2014 | 时间线里提到 `paint_down_to_common(b2b2, a3a3)` | 函数名引用 |
| L3644–3653 | 「Git 源码关键文件」列表：merge-ort.c、merge-recursive.c、sequencer.c、builtin/merge.c、builtin/rebase.c、ll-merge.c、libxdiff/xmerge.c、diffcore-rename.c、commit.c，各带「~N 行」 | 文件清单（行数是文档自己的估计，无出处） |

---

## 7. 设计理由

### 7.1 点名的痛点 / 约束 / 取舍
- 「Merge 非破坏性」「Rebase 是历史重写（有风险）」（L13–15、L31–34）；安全性取舍写在 L34 表和 L129–135 类比表。
- 为什么必须 three-way：Two-way「无法区分"谁做了修改"」（L987–996、L2860–2888）；「有了原始版本，就能区分"谁做了修改"和"谁没改"」（L2885–2887）。
- 为什么 rebase 改 SHA：commit 对象包含 parent，parent 变了→输入变→SHA 变（L1605–1607、L1648–1650、L2767）；「这是 Git 内容寻址设计的直接结果」（L2779）。
- 为什么 merge 非破坏性：「所有已存在的 commit 对象都没有被修改」（L1671–1673）。
- 为什么不能 rebase 已发布分支：别人手里的 A1/A2/A3 与你的 A1'/A2'/A3' 是不同对象，导致「重复的提交」「历史混乱」（L119–125、L2781–2813、L3240–3273）。核心规则：「如果你的 commit 已经被别人使用就不要 rebase」（L3270–3272）。
- 冲突处理取舍：merge 一次解决，rebase 逐 commit 解决（L113–115、L506–507）；rerere 为此而设（L1943–1945）。
- ort 为什么出现：recursive 逐文件改工作区、重命名检测 O(n*m)；ort 在内存中构建完整结果（L1431–1481）。「ort 是 recursive 的替代品，由 Elijah Newren 开发」（L709–710）。
- recursive 名称由来：递归处理多个 merge base（L975–976）。
- ours vs -X ours（L735–736）：前者忽略所有变更，后者只在冲突时选 ours。
- exec 的用途：「确保每个中间状态都是可编译/可测试的」（L621）。
- 重排可能冲突：「后面的 commit 可能依赖前面的」（L631–632）。
- 为什么 Rebase 性能慢：每个 commit 都是一次 merge（L3185–3188）。
- 用 pull --rebase：避免「不必要的 merge commit」（L2990–2991）。
- merge --squash 的缺点：「merge --squash 后，Git 不知道 feature 已被合并，如果再次 merge feature，会尝试重新合并所有变更」（L2850–2851）。
- --rebase-merges 取代 --preserve-merges：后者「不会真正重新执行 merge，可能导致不一致的结果」（L2894–2897）。
- fork-point 动机：上游被 force-push 后 merge-base 找不对分叉点（L2930–2942）。
- evil merge：「merge commit 只解决冲突，不要在 merge commit 中加入其他改动」（L3102–3103）。
- 备份习惯：危险操作前先建备份分支（L3326–3328）。
- 二进制文件：「Git 对二进制文件不能做行级别的 merge，只能选择 ours 或 theirs」（L3212–3213）。
- Linus 2005 年设计 Git 的核心理念是「内容寻址的文件系统」，「这个设计决定了 merge 和 rebase 的所有行为」（L1532）。
- pack delta 压缩：「rebase 创建新 commit（新 SHA）但 pack file 的 delta 压缩意味着磁盘空间不会翻倍」（L1754–1757）。

### 7.2 什么时候用 merge、什么时候用 rebase
- 总原则（Q1，L2730–2763）：「公共/共享分支（main, develop）：用 merge；个人 feature 分支（未 push 或仅自己使用）：用 rebase」。看重「历史完整性 → merge」（审计追踪），看重「历史整洁性 → rebase」（线性易读、`git bisect` 更容易定位 bug、开源 maintainer 更喜欢干净 PR）。推荐混合：feature 上 rebase 同步 main，合并回 main 用 `merge --no-ff`（L2754–2762）。
- 决策树（L3463–3498）：已 push 且有人基于它→只 MERGE；否则看重历史完整→`MERGE --no-ff`、看重线性→`REBASE + FF MERGE`、最简洁→`REBASE -i SQUASH`；总结框：feature←main：rebase；main←feature：merge --no-ff；个人整理：rebase -i；已推送公共分支：只用 merge；已推送私有分支：rebase + force-with-lease。
- 三种工作流（L748–818、L3502–3554）：Feature Branch（rebase -i → rebase main → ff merge）、Gitflow（全部 `--no-ff`；适合「发布周期长」，「历史复杂但信息完整」）、Trunk-Based（短分支「不超过 1-2 天」，rebase + ff，要求「高频集成」，「适合持续部署的团队」）、GitHub Flow（「推荐 rebase」，最后 Squash merge，「每个 PR 变成 main 上的一个 commit」，「适合中小型团队」）。
- 类比表 L129–135：merge 适用「正式合并、团队协作」，rebase 适用「个人笔记整理、提交前的清理」。
- 总结要点 L3699–3703。
- 被否掉的替代方案：two-way merge（L987–1005）；`--preserve-merges`（L2893–2897）；裸 `git push --force`（L3278–3282，被 `--force-with-lease` 替代）。
- 历史/人物/年份：Scott Chacon / Pro Git（L320）；Junio C Hamano「Git 项目的长期维护者」（L856）；Elijah Newren 开发 ort（L710、L1429）；Linus 2005 年设计 Git（L1532）；Jeff King（L3165）；Linux 内核合并窗口用 octopus（L716、L2475–2476）；版本表 L3611–3630；延伸阅读 L3635–3677（Linus 2007 Google Tech Talk L3662；git-merge-ort RFC 2020 L3673；rebase --rebase-merges RFC 2018 L3674）。

---

## 8. 演示和实验（文档里的命令与输出，按小节归组）

说明：以下输出全部是文档手写的示意，哈希为占位值（a1a1a1a、c0c0c0c0…），没有真实运行记录。

- 8.1 操作层 merge（L322–448）
  - `git merge feature` →「输出: Fast-forward」；`git log --oneline --graph`（L328–353）；`git merge --no-ff feature`（L356）。
  - 三路合并、`git cat-file -p HEAD`（两个 parent，L381–388）。
  - 冲突：`git merge feature` → `Auto-merging src/config.py` / `CONFLICT (content)…`；`git status`（含 `both modified:`）；冲突标记；`git add` + `git commit`（L396–423）。
  - `git log --oneline --graph --all`、`git log --merges --oneline`、`git log --first-parent --oneline main`（L429–447）。
- 8.2 rebase 基础（L450–530）：`git rebase main`；`git checkout main && git merge feature`→Fast-forward；冲突输出 `Applying: A1 / Applying: A2 / CONFLICT… / error: could not apply a2a2a2a... Feature commit 2 / Resolve all conflicts manually…`；`git rebase --continue / --abort / --skip`；`git pull --rebase origin main`；`git config --global pull.rebase true`；`git config branch.feature.rebase true`。
- 8.3 交互式（L532–633）：`git rebase -i HEAD~4` 的 todo；squash、fixup、reword、edit（`git add forgotten-file.py; git commit --amend; git rebase --continue`）、drop、`exec make test`、重排。
- 8.4 --onto 三个场景（L635–694）：`git rebase --onto main topic feature`；`git rebase --onto C2 C4 main`；`git checkout -b extracted B3; git rebase --onto main A2 extracted`。
- 8.5 策略（L696–746）：`-s recursive/ort/octopus/ours/subtree`；`-X ours/theirs/rename-threshold=50/ignore-space-change`。
- 8.6 工作流（L748–818）：feature-branch、Gitflow（`merge --no-ff`）、trunk-based。
- 8.7 历史查看（L820–845）：`git log --graph --oneline --all --decorate`、`--merges`、`--no-merges`、`git show --stat`、`git diff <sha>^1 <sha>`、`^2`。
- 8.8 底层命令：`git merge-base main feature`「输出: c0c0c0c0...」、`--all`（L864–868）；`git config merge.conflictstyle diff3`（L1047）；`cat .git/rebase-merge/git-rebase-todo | done | msgnum | end`（L1271–1281）；`git reflog` / `git reset --hard ORIG_HEAD` / `HEAD@{3}`（L1487–1500）；`git reflog show feature`（L1513）；`git cat-file -p HEAD` / `HEAD^{tree}`（L1564–1579）；`echo -n "Hello, World!" | git hash-object --stdin` →「943da8e2...」；`printf "blob 14\0Hello, World!\n" | sha1sum`（L1612–1619）；`cat .git/refs/heads/main`、`.git/HEAD`（L1708–1717）；`git ls-files -u`（L1830–1833）；`git merge -X diff-algorithm=histogram`（L1890）；`git rerere status`、「Resolved 'foo.py' using previous resolution.」（L1961–1968）；rename 场景 `git merge --stat feature`→「utils.py => helpers.py | 5 +++--」（L1420–1421）。
- 8.9 时间线 7 个场景（L1995–2477）：全是手写的步骤树，带毫秒时间戳。
- 8.10 Q&A 命令：`git push --force origin feature`+`git pull origin feature`（Q3）；`git merge --squash feature`（Q4）；`--preserve-merges` 与 `--rebase-merges`（Q6）；`git rebase --fork-point origin/main`（Q7）；`git revert -m 1`、`git reset --hard HEAD~1`、`ORIG_HEAD`（Q8）；`git pull --rebase`（Q9）；`git commit -m "fixup! …"`、`git rebase -i --autosquash main`（Q10）；`edit` + `git reset HEAD~1`（Q11）；`git show --diff-merges=first-parent <merge-sha>`（Q13）；`git rebase main --committer-date-is-author-date`、`GIT_COMMITTER_DATE=…`（Q14）；`git checkout main; git cherry-pick A1…`（Q15）；`git checkout --ours/--theirs image.png`、`.gitattributes` 里的 `*.png merge=binary`、`*.psd merge=union-binary`（Q17）。
- 8.11 危险与高级：`git push --force-with-lease`（L3285、L3297）；`git branch feature-backup`（L3320）；`git commit-graph write --reachable`（L3342）；`git sparse-checkout init --cone / set`（L3368–3369）；`git clone --filter=blob:none`（L3385）；`git worktree add`（L3402–3403）；pre-rebase hook 脚本（L3441–3453）。

---

## 9. 存疑（照抄原句 + 行号 + 理由；只标记不改正；这一节用了我自己的知识 / 重放结果）

### 9.0 先答你点名的三项
- 默认合并策略名与版本：文档写「recursive（默认，Git < 2.34）」「ort（默认，Git >= 2.34）」（L701、L705、L1449、L2496–2497）。这个版本边界与我的知识一致（2.34 起 ort 为默认）。重放（git 2.54）：`git merge` 默认输出 `Merge made by the 'ort' strategy.`，reflog 为 `merge feature: Merge made by the 'ort' strategy.`（与 L2097、L2100 一致）。`git merge -s recursive` 仍被接受，但输出是 `Merge made by the 'recursive' strategy.`；`-s bogus` 的报错列表是 `octopus ours recursive resolve subtree`，不含 ort（文档 L2496–2501 的列表没有这个信息）。
- rebase 的默认后端（apply 还是 merge）：文档没有任何一处说默认后端是什么，也没提「apply 后端 / merge 后端」这两个词。文档的 `.git/rebase-merge/`（L1251、L2129）对应 merge 后端；但 L492 的输出 `Applying: A1`、`Applying: A2` 是 apply 后端的输出格式。重放（2.54）：默认 `git rebase main` 输出 `Rebasing (1/3)Rebasing (2/3)…Successfully rebased…`，并生成 `.git/rebase-merge/`；只有 `--apply` 才输出 `Applying: A1` 并使用 `.git/rebase-apply/`。我的知识：merge 后端从 2.26 起成为默认。所以 L490–498 的输出样例混合了两种后端（标「需要核对」）。
- 源码函数名是否真实：见 9.3。

### 9.1 确定有误
1. L1612–1616「echo -n "Hello, World!" | git hash-object --stdin # 943da8e2...」。重放：该命令实际输出 b45ef6fec89518d314f546fd6c3025367b721684；带换行的 "Hello, World!\n" 是 8ab686eafeb1f44702738c8b0f24f2567c36da6d。「943da8e2」两者都不是。另外同一段 L1612 用 `echo -n`（13 字节、无换行），L1619 却用 `printf "blob 14\0Hello, World!\n"`（14 字节含换行），两处对应的是不同内容，不会得到「相同的 SHA」（L1618）。
2. L1397–1400「Step 3: 使用匈牙利算法找最优匹配 … find_best_rename_matches()」（vmd L936 同）。我的知识：git 的 diffcore-rename 是按相似度分数排序后贪心匹配，没有匈牙利算法。
3. L3094–3100「git show --diff-merges=first-parent <merge-sha> # 如果输出包含了非冲突区域的改动，那就是 evil merge」。重放：first-parent diff 显示的是相对第一个 parent 的全部变更（包含 feature 带来的 a 文件和 sneaky.txt 两个），不是「额外」改动；`git show --cc` 才只显示 sneaky.txt。另 L3098–3100「bisect 通常沿 --first-parent 走」：我的知识是 bisect 默认遍历所有提交，`--first-parent` 是 2.29 加的可选项（vmd L1551 同）。
4. L3139–3143「git rebase main 等价于：git checkout main; git cherry-pick A1; A2; A3; 然后更新 feature 指针」。重放：这样做是在 main 分支上 cherry-pick，main 前进到 `A2 A1 B1 C0`，feature 不动；要等价需要 detached HEAD（`git checkout --detach main`）。
5. L3229「*.psd merge=union-binary」。我的知识：内置 merge driver 只有 text、binary、union，没有 union-binary。重放：把 `*.png merge=union-binary` 写进 .gitattributes 后二进制冲突行为与未设置时一致（仍报 `Cannot merge binary files`、`CONFLICT`），说明该名字没有被识别。
6. L3663「Scott Chacon: "Git from the Bottom Up"」。我的知识：「Git from the Bottom Up」是 John Wiegley 的文章；Scott Chacon 的是「Git Internals」（L3641 那条）。
7. L1905–1909「Myers diff 可能会错位匹配：- init(); + setup(); + init();」。该输入只是在第 2 行前插入一行，Myers（最小编辑）给出的就是单行插入，和 patience 结果一样；这个例子不能说明二者差别。
8. L1488–1491 reflog 示例：「a3a3a3a HEAD@{2}: rebase (start): …」「a3a3a3a HEAD@{3}: commit: Feature commit 3」，并在 L1500 用 `git reset --hard HEAD@{3}` 回到 rebase 前。重放（3 个 commit 的 rebase）：`rebase (start): checkout main` 的哈希是 onto（B2）而不是原 tip；每个 commit 一条 `rebase (pick): <subject>`，共 3 条，所以「rebase 前」应是 HEAD@{5}（含一个 checkout 条目）而不是 {3}；finish 行是 `rebase (finish): returning to refs/heads/feature`。L1514 `feature@{0}: rebase finished` 也和现版本不同：实际是 `rebase (finish): refs/heads/feature onto <sha>`。
9. L1272–1282 与 L2354–2357 对「冲突停下时 done / todo / msgnum」的描述互相矛盾，且与实际不符：L1272–1282 给 todo=[A2, A3]、done=[A1]、msgnum=1；L2354–2357 给 done=[pick A1]、todo=[pick A3]。重放（A2 冲突）：todo 只剩 `pick <A3>`，done 有两行（A1 和正在冲突的 A2），msgnum=2，end=3，stopped-sha=A2 的完整 SHA。
10. L3614–3629 版本表中以下几项与我的知识不符（均不是文档给出出处的内容）：
   - 「2007 Git 1.5.6: rebase --interactive」：rebase -i 是 1.5.3（2007）。
   - 「2008 Git 1.6.1: rerere」：rerere 在 2006 年的 1.4.x 就已有。
   - 「2012 Git 1.7.12: diff3 冲突格式」：merge.conflictstyle=diff3 是 1.6.1（2008）。
   - 「2013 Git 1.8.5: rebase --autosquash」：autosquash 是 1.7.4（2011）。
   - 「2016 Git 2.11: commit-graph（实验性）」：commit-graph 首次出现在 2.18（2018），文档自己在 L3338 也写 2.18。
   - 「2019 Git 2.22: --rebase-merges 替代 --preserve-merges」：--rebase-merges 在 2.18 引入，2.22 是 preserve-merges 被标废弃，2.34 才移除。
   - 「2022 Git 2.36: rebase --update-refs」：是 2.38。
   - 「2023 Git 2.40: zdiff3 冲突格式」：是 2.35（2022）。
   - 「2020 Git 2.29: ort merge 策略（实验性）」「2024 Git 2.44: SHA-256 过渡支持」：我记得 `-s ort` 最早可用是 2.33，SHA-256 实验性支持 2.29 起；这两条我标「需要核对」。
   - 「2010 Git 1.7.4: merge --no-ff 的普及」：--no-ff 在 1.5.x 就有，只能算「需要核对」。
   - 「2005 Git 0.99: 首个 merge 实现」「2006 Git 1.4: recursive merge 策略」：需要核对。

### 9.2 需要核对
11. L1469「ort 对大型仓库的性能提升可达 500 倍」，L3067「speedup ≈ 50x」，L3182「使用 ort 策略（50x 加速）」，简介和 vmd「50 倍」：同一篇给了 500 倍和 50 倍两个量级，互相矛盾；Q12 表格（L3055–3065）自称「来自 Elijah Newren 的测试数据」「Linux 内核仓库（~70000 文件）」，数字（18.4s、0.36s、60.1s、1.23s）无出处；L3199–3206「基于 chromium 仓库量级」同样无出处。视作无依据。
12. L1440「recursive: O(n^2) 最坏 / ort: O(n) 典型」、L1442「O(n*m) 暴力」、L3360「merge-base 查找速度提升 ~10x」、L3361「Linux 内核 ~100万 commits」：无出处。
13. L1362「这是很多版本控制系统没有的能力」：无依据。
14. L2102「总耗时: ~21ms」、L2206「~28ms」及各步 T=Nms：编造的示意数字，文中未声明是示意（只在 L2102 写「（典型中等规模项目）」）。
15. L876「Git 使用 BFS（广度优先搜索）」与 L912「使用优先队列（按时间戳排序）」、L2015「BFS 遍历 commit DAG」：自相矛盾（优先队列按时间排序不是 BFS）。L3591 又写「(BFS)」。
16. 源码引用的真实性（第 6 节所有代码都是伪码）。我的知识下：
   - L879「commit.c / merge-base 相关」：merge-base 的实现现在在 commit-reach.c（旧版本在 commit.c）。
   - L1091「libxdiff/xmerge.c」：git 里是 xdiff/xmerge.c（L3651 同）；L1102–1103 `xdl_diff(orig, mf1, &xscr1)` 的参数形式不是真实签名。
   - L1068–1076 `ll_merge` 少了 ancestor_label/our_label/their_label 参数和 istate。
   - L1837「cache.h」：struct cache_entry 现在在 read-cache-ll.h（2.4x 起），需要核对。
   - 真实存在的：get_merge_bases、paint_down_to_common、prio_queue_*、commit_list_insert、ll_merge、xdl_merge、diffcore_rename、estimate_similarity、cmd_merge、update_ref、lookup_commit（签名不同）。
   - 我认为不存在的（文档自拟）：do_rebase、collect_commits、checkout_detach、save_rebase_state、do_cherry_pick、do_merge（文档形式）、get_merge_base、try_merge_strategy（文档形式）、write_merge_head、create_commit（文档形式）、emit_conflict_marker、emit_merged_content、record_rename、find_best_rename_matches、REBASE_CONFLICT/REBASE_SUCCESS、MERGE_CONFLICT。`struct merge_result`（L1473）真实字段是 clean、tree、priv，文档的 `conflicts` 字段不对；`is_ancestor`（L1300）需要核对。
17. L1036–1040、L1050–1056 冲突标记用 `<<<<<<< ours … >>>>>>> theirs`、`||||||| merge base`，但 L414–418、L2295–2299 用 `<<<<<<< HEAD … >>>>>>> feature`，同文自相矛盾。重放：`git merge` 的实际标记是 `<<<<<<< HEAD … >>>>>>> feature`；diff3 样式下中间标记是 `||||||| <base 缩写哈希>`（criss-cross 时是 `||||||| merged common ancestors`）；`ours/base/theirs` 标签只出现在 `git checkout --conflict=…`；rebase 中冲突的结尾标记是 `>>>>>>> <sha> (<subject>)`。
18. L2533「--empty={drop,keep,ask}」：当前文档是 `drop|keep|stop`（ask 是旧名）。需要核对。
19. L2893「--preserve-merges（Git 2.22 废弃）」：文中未说明 2.34 已移除。重放（2.54）：`git rebase --preserve-merges main` 报 `fatal: --preserve-merges was replaced by --rebase-merges`。
20. L2617「git merge-tree <base> <head> <merge>」：重放（2.54）usage 是 `git merge-tree [--write-tree] [<options>] <branch1> <branch2>` 或 `git merge-tree [--trivial-merge] <base-tree> <branch1> <branch2>`；文档的参数形式需要核对，也没提 `--write-tree`。
21. L1017「分别计算 diff(O, A) 和 diff(O, B)，使用 diff 算法（patience diff / histogram diff）」与 L1868「Myers diff（默认）」：合并默认用的算法与此处所说不一致，需要核对。
22. L2063–2068：「diff(O, A) → 3 个 hunks；diff(O, B) → 2 个 hunks；hunk 1 不重叠；hunk 2 重叠但改动相同；hunk 3 不重叠」：3+2 个 hunk 减一处重叠应是 4 个区域，文中列出 3 个，数目对不上。
23. L240–242 简图：「O=A≠B → 取 B」出现两次（L240、L242），缺「O≠A≠B」之外的一行完整说明，属于笔误；L1029–1031 的表（5 种情况）才是完整的。
24. L1446–1447「recursive: 递归 merge (写入磁盘)」「ort: 递归 merge (纯内存)」：需要核对 recursive 的虚拟 base 是否「写入工作区」。
25. L3403「git worktree add ../rebase-worktree main」：如果主工作区已检出 main，该命令会失败（同一分支不能同时检出，文档在 L3419–3420 自己也这么说）；需要核对示例是否自洽。
26. L3436–3437「prepare-commit-msg / commit-msg：每个 cherry-pick 的 message / 验证」：rebase 重放时是否运行这些 hook，需要核对。
27. L3656–3659 博客标题（Elijah Newren: "merge-ort: A new merge strategy"、Julia Evans: "git merge explained"、Atlassian…）和 L3673–3674 的 RFC 条目：没有链接，无法确认存在；「Commits are snapshots, not diffs」我知道是 GitHub Blog 的真实文章。需要核对。
28. L3645–3653 各源文件「~N 行」数字：无出处，需要核对。
29. L3713「核心算法自 Git 2.34 以来保持稳定」与 L3629「2024 Git 2.44: SHA-256 过渡支持」放在同一份「基于 Git 2.44」的文章里；SHA-256 影响对象格式，L1593 的 SHA-1 描述没有提到 SHA-256 可能。需要核对。
30. L1635「time = 2024-03-01 10:00:00」与同文 L1567「1709283600 +0800」不一致：1709283600 在 +0800 是 17:00。小错误。
31. L1253 写 head-name 是「refs/heads/feature」，L2129 写「head-name = feature」；L1256「interactive: 是否是交互式 rebase」，而 L2116 非交互 rebase 时 `interactive = false`。重放：非交互的 `git rebase main` 也会有 `.git/rebase-merge/interactive`（0 字节文件），所以它不是「是否交互式」的开关。
32. L2351「不写 MERGE_HEAD（rebase 用不同机制）」：对。但重放显示 rebase 冲突时会有 `REBASE_HEAD`、`MERGE_MSG`、`AUTO_MERGE`、`ORIG_HEAD`，文档没说「不同机制」具体是什么。
33. L2820「Git 会检测到 A1≈A1'，自动跳过重复的」：重放确认有效（Bob 的 pull --rebase 丢弃了重复的 A1/A2/A3），但文档没说用什么机制检测，且标题称「内容几乎相同」，容易让人误以为按内容相似度判断。（只标记。）
34. L3495–3498 决策树的「已推送的私有分支：rebase + force with lease」与 L3466–3472、L3700–3703「已推送的分支：谨慎使用」松紧不一；L3504「GitHub Flow（推荐 rebase）」但 L3513 最后一步是 Squash merge，rebase 只是第 3 步。
35. L1523-1525 / L856 把 Hamano 说成「对这些算法的设计和演进有着最深刻的理解」「（vmd L526）每一个关键算法改进……都经过了他的审核和把关」：夸大，无依据。vmd L1436 说 commit-graph 和 partial clone 都有 Peff 贡献：commit-graph 主要是 Derrick Stolee，需要核对。vmd L294「Scott Chacon 也是 GitHub 的联合创始人」是真的。

---

## 10. 没讲到的（这个题目下明显重要、文档没涉及）

- rebase 默认后端是 merge 后端（以及 apply 后端、`--apply`、`rebase.backend`）：文档没提「后端」概念。
- rebase 中冲突时 ours/theirs 的方向和 merge 相反（`git checkout --ours/--theirs` 在 rebase 里含义对调）：文档只在 Q17 用了 `--ours/--theirs`，没提方向问题。
- merge 冲突时 `git checkout --merge` / `--conflict=` 重新生成标记、`git diff` 在冲突时显示的合并 diff、`git mergetool`（只在 5.7 配置里出现 merge.tool）。
- 「rebase 时丢弃已在上游的等价提交」的机制（patch-id / `git cherry` / `--reapply-cherry-picks`），以及 `--fork-point` 在 `git pull --rebase` 里默认启用。
- `git pull` 默认行为（`pull.rebase` 不设时的提示、`pull.ff`）。
- 合并方向（谁是 ours/谁是 theirs）的约定及 `-X ours` 在 rebase 中的方向。
- `git merge --abort` 的实现、`AUTO_MERGE` / `ORIG_HEAD` 在 merge 冲突时的作用（只在 L1767 目录树里列出 ORIG_HEAD）。
- `git rebase --update-refs` / `rebase.updateRefs` 的行为（只在 L2695 配置清单里出现一行，L3627 版本表出现一次）。
- `git rebase --autostash` 与工作区脏时的行为（L2539 一行选项）。
- `git range-diff`、`git cherry`。
- `git merge --squash` 与 GitHub 的 squash merge / rebase merge 按钮的关系。
- SHA-256 对象格式如何影响哈希（只在 L3629、L3675 点到）。
- 目录重命名检测（directory rename detection）及 ort 对它的支持。
- merge.directoryRenames、`-X find-renames`、`-X no-renames`。
- git replace、`git filter-repo` 之外的批量历史改写；submodule 在 merge/rebase 中的处理。
- rebase 与 signed commit / 提交签名失效。
- stash 与 merge/rebase 的交互（`--autostash` 之外）。
- 对 `rebase -i` 的 `--keep-base`、`break` 指令、`update-ref`、`label/reset/merge` 全部指令说明（L2904 只展示了一段 todo）。

---

## 11. 重放结果

环境：`git --version` = git version 2.54.0 (Apple Git-157)。全部命令在 <临时目录>/git-scan/replay-D/ 下新建的仓库里执行，环境变量 GIT_CONFIG_GLOBAL=/dev/null，用固定作者和递增时间戳。没有在 deeparch-video 或 deeparch-atlas 里运行任何 git 写操作。共 15 组。

### R1 fast-forward 与 --no-ff（文档 L328–358、L381–388、L441–447）
- 文档：`git merge feature` → 「输出: Fast-forward」；`--no-ff` 创建有两个 parent 的 merge commit；`git cat-file -p HEAD` 显示 tree / parent / parent / author / committer / 消息；`git log --merges --oneline` 列出 merge。
- 实际：
  ```
  Updating 96a7768..f46ad5e
  Fast-forward
   b.txt | 2 ++
  ```
  `--no-ff`：`Merge made by the 'ort' strategy.`；`git cat-file -p HEAD` 为 `tree … / parent 96a7768… / parent f46ad5e… / author Alice … +0800 / committer … / 空行 / Merge branch 'feature'`。`git log --merges --oneline` 只列该 merge。
- 一致。（文档把输出简写成「Fast-forward」，实际多了 `Updating a..b` 行和 diffstat。）

### R2 merge 冲突时的 index / 工作区 / MERGE_* 文件（L396–424、L1807–1834、L2273–2329）
- 文档：输出 `Auto-merging …` / `CONFLICT (content): Merge conflict in src/config.py` / `Automatic merge failed; fix conflicts and then commit the result.`；`git status` 含 `both modified:   src/config.py`；工作区冲突标记为 `<<<<<<< HEAD … ======= … >>>>>>> feature`；index 有 Stage 1/2/3；创建 MERGE_HEAD、MERGE_MSG、MERGE_MODE；`git add` 后只剩 Stage 0；`git commit` 清理 MERGE_*，生成两个 parent。
- 实际：三行输出与文档一致（exit=1）；`git status` 有 `You have unmerged paths.`、`(use "git merge --abort" to abort the merge)`、`both modified:   src/config.py`；文件内容
  ```
  <<<<<<< HEAD
  timeout = 30
  =======
  timeout = 60
  >>>>>>> feature
  ```
  `git ls-files -s`：
  ```
  100644 ff2f8c09… 1	src/config.py
  100644 9c42cb27… 2	src/config.py
  100644 368dcad2… 3	src/config.py
  100644 6a69f920… 0	src/f.py
  ```
  stage 1=`timeout = 20`（base），2=30（ours/HEAD），3=60（feature）；`.git` 下有 MERGE_HEAD（feature tip）、MERGE_MSG（`Merge branch 'feature'` + `# Conflicts:` 注释）、MERGE_MODE（0 字节）；另有文档没提的 AUTO_MERGE 和 ORIG_HEAD。`git add` 后 stage 0；`git commit` 后 MERGE_* 被清掉，生成两个 parent 的 commit。
- 一致（多出 AUTO_MERGE、ORIG_HEAD；MERGE_MODE 是空文件，文档只说「merge 模式标记」）。

### R3 diff3 标签与 criss-cross merge base（L1046–1059、L956–977、L864–871）
- 文档：diff3 冲突为 `<<<<<<< ours / ||||||| merge base / ======= / >>>>>>> theirs`；criss-cross 时 `git merge-base --all` 给出多个 base，recursive 用虚拟 base。
- 实际：`git -c merge.conflictstyle=diff3 merge feature` 的文件内容是
  ```
  <<<<<<< HEAD
  timeout = 30
  ||||||| 002af85
  timeout = 20
  =======
  timeout = 60
  >>>>>>> feature
  ```
  zdiff3 在该例中输出相同。criss-cross 仓库：`git merge-base main B` 只返回 1 个（A1），`git merge-base --all main B` 返回两个（A1、B1）；对 criss-cross 做有冲突的 merge 时 diff3 base 标签是 `||||||| merged common ancestors`。
- 部分不一致：标签文字与文档 L1050–1056 不同（实际是 HEAD / base 缩写哈希 / 分支名；criss-cross 时是 `merged common ancestors`）；`ours/base/theirs` 标签只出现在 `git checkout --conflict=diff3`。多 merge base 数量、虚拟 base 行为一致。

### R4 基础 rebase：SHA、parent、时间、reflog（L454–485、L1488–1505、L2105–2207、L2765–2779、L3109–3125）
- 文档：rebase 后 A1'、A2'、A3' 是新 commit，parent 变；author 保留，committer 更新；`Successfully rebased and updated refs/heads/feature.`；reflog 有 `rebase (start)`、`rebase (pick)`、`rebase (finish)`；`ORIG_HEAD` 是 rebase 前位置；结束后 `.git/rebase-merge/` 删除；再 `git merge feature` 是 Fast-forward 得线性历史。
- 实际：输出 `Rebasing (1/3)Rebasing (2/3)Rebasing (3/3)Successfully rebased and updated refs/heads/feature.`（文档 L492 写的是 `Applying: A1` 格式）；三个提交的 SHA 全变（如 3264f14→843b3a8），parent 链变为 B2←A1'←A2'←A3'；author date 保持（1709283840），committer date 变为当前（1709283960）；`ORIG_HEAD` 等于旧 tip；`.git/rebase-merge` 已删；ff merge 成功，`git rev-list --merges main` 为 0。
  HEAD reflog：
  ```
  843b3a8 HEAD@{0}: rebase (finish): returning to refs/heads/feature
  843b3a8 HEAD@{1}: rebase (pick): A3
  8976eb2 HEAD@{2}: rebase (pick): A2
  0640b23 HEAD@{3}: rebase (pick): A1
  22e541b HEAD@{4}: rebase (start): checkout main
  3264f14 HEAD@{5}: checkout: moving from main to feature
  ```
  feature reflog：`feature@{0}: rebase (finish): refs/heads/feature onto 22e541b…`。
- 部分不一致：SHA 变化、committer/author 日期、ORIG_HEAD、目录清理、reflog 条目种类一致；输出格式（`Rebasing (1/3)` vs 文档 `Applying:`）和 reflog 条目内容不一致（见 9.1 第 8 条）。另观察：ff merge 之后 ORIG_HEAD 被覆盖，`git reset --hard ORIG_HEAD` 会回到 B2 而不是 rebase 前（文档 L2964–2966 只说「merge 时自动保存」）。

### R5 rebase 冲突停下时 .git 下的状态（L1251–1283、L2331–2384）
- 文档：`.git/rebase-merge/` 有 head-name、orig-head、onto、interactive、git-rebase-todo、done、message、author-script、amend、stopped-sha、msgnum/end；不写 MERGE_HEAD；stopped-sha=A2，done=[pick A1]，todo=[pick A3]；msgnum=1，end=3；`--continue` 后创建 A2'、继续 A3、清理。
- 实际（A2 冲突）：输出
  ```
  Rebasing (1/3)Rebasing (2/3)Auto-merging src/config.py
  CONFLICT (content): Merge conflict in src/config.py
  error: could not apply 985dec5... Feature commit 2
  hint: Resolve all conflicts manually, mark them as resolved with
  hint: "git add/rm <conflicted_files>", then run "git rebase --continue".
  ```
  `.git/rebase-merge/` 内容：author-script、done、drop_redundant_commits、end(=3)、git-rebase-todo、git-rebase-todo.backup、head-name(`refs/heads/feature`)、interactive(0 字节)、message、msgnum(=2)、no-reschedule-failed-exec、onto、orig-head、patch、rewritten-list、stopped-sha(A2 完整 SHA)；没有 amend 文件（只在 `edit` 暂停时出现）。todo=`pick <A3> # A3`；done 有两行（A1、A2）。`.git` 下无 MERGE_HEAD，有 REBASE_HEAD、MERGE_MSG、AUTO_MERGE、ORIG_HEAD。HEAD 是 detached。`git ls-files -u`：stage1=`timeout = 20`、stage2=`timeout = 30`（onto 一侧）、stage3=`timeout = 60`（被重放的 A2）。工作区冲突标记结尾是 `>>>>>>> 985dec5 (Feature commit 2)`。解决后 `git add; git rebase --continue` → `Rebasing (3/3)Successfully rebased…`，目录被删，reflog 出现 `rebase (continue): Feature commit 2`。
- 部分不一致：文件名基本一致（实际多几个，amend 平时不存在；interactive 在非交互 rebase 里也存在）；不写 MERGE_HEAD 一致；stage1/2/3 内容一致；done/todo/msgnum 与文档 L1272–1282 和 L2354–2357 都不一致（见 9.1 第 9 条）。

### R6 --abort / --skip / --quit 与 apply 后端（L509–513、L2547、L1265）
- 文档：`--abort` 恢复到 rebase 前；`--skip` 跳过当前冲突 commit；`--quit` 放弃但不恢复。
- 实际：`--abort` → exit 0，HEAD 回到旧 tip，当前分支 feature，`.git/rebase-merge` 消失；`--skip` → 跳过 A2，最终历史 `A3 / A1 / B1 / C0`，config 为 30；`--quit` → exit 0，`.git/rebase-merge` 消失，但 HEAD 仍为 detached、index 仍有 Unmerged paths（未恢复）。`git rebase --apply main` 输出 `Applying: A1`、`Applying: Feature commit 2`、`Falling back to patching base and 3-way merge...`，目录是 `.git/rebase-apply/`（含 0001…0003、abort-safety、apply-opt、author-script、final-commit、head-name、onto、orig-head、patch、rebasing 等）。
- 一致（行为）；文档未提 apply 后端。

### R7 交互式 rebase：squash / fixup / exec（L538–575、L612–622、L2209–2271）
- 文档：todo 列出 pick a1 / pick b2 / pick c3 / pick d4 和 `Commands:` 注释；squash 会合并并编辑消息，fixup 丢弃消息；exec 在对应位置运行命令；最终 3 个 commit 变 1 个。
- 实际：编辑器看到的 todo 为 `pick ba757d1 # Add user authentication`（注释形式的标题），后跟 `# Rebase a2cf4c8..ae6bb1b onto a2cf4c8 (4 commands)` 和更长的指令表（含 `fixup [-C | -c]`、`break`、`label`、`reset`、`merge`、`update-ref`）。squash 时编辑器收到的消息是 `# This is a combination of 2 commits. / # This is the 1st commit message: … / # This is the commit message #2: …`。fixup 的 commit 消息被丢弃。`exec test -f profile.py && echo EXEC-RAN` 运行并输出 `EXEC-RAN`；进度显示 `Rebasing (2/5)` 把 exec 也算一步。最终 `02f0e4b Add user profile page / a88e803 Add user authentication`，a88e803 的消息含 squash 进来的 `Fix typo in auth module`。
- 部分不一致：行为一致；文档 L548–555 的指令文本是旧版措辞（实际是 `p, pick <commit> = use commit` 等，多了 fixup -C/-c、break、label、reset、merge、update-ref）。

### R8 edit / reword / drop / 重排冲突 / autosquash（L578–633、L2994–3021）
- 文档：edit 在该 commit 暂停，可 `git add` + `git commit --amend` + `--continue`；reword 再开编辑器；drop 删除；重排可能冲突；autosquash 把 `fixup!` commit 排到目标后面。
- 实际：`edit` 暂停时输出 `Stopped at 7bd301e...  x` 和 `You can amend the commit now, with git commit --amend`；此时 `.git/rebase-merge/amend` 存在，done 含 reword、edit 两行；`git commit --amend --no-edit` 加 `--continue` 后 `forgotten-file.py` 进入该 commit；`drop` 的 commit 消失。把相互依赖的两条 commit 重排，第一个 pick 就冲突（`Could not apply …`）。autosquash（`git rebase -i --autosquash HEAD~3`）todo 呈现为 `pick d90ceef # Add user login / fixup 9a2e31e # fixup! Add user login / pick c57bac2 # Something else`，最终历史 `Something else / Add user login / init`。
- 一致。

### R9 --onto 三个场景（L635–694、L2386–2431）
- 文档：`git rebase --onto main topic feature` 只移动 D1、D2，topic 不动；`git rebase --onto C2 C4 main` 删除 C3、C4，剩 C5'；`--onto main A2 extracted` 只留 B1'~B3'。
- 实际：场景 1 图为 D2←D1←M2，T2←T1←M1 另一支保持不动；场景 2 历史 `C5 / C2 / C1 / C0`（C3、C4 被删，C5 是新 SHA）；场景 3（A2 取 dev~3）extracted 为 `B3 / B2 / B1 / M1 / C0`。
- 一致。

### R10 对象哈希与 commit 哈希（L1583–1622、L1624–1673）
- 文档：`echo -n "Hello, World!" | git hash-object --stdin` →「943da8e2...」；`printf "blob 14\0Hello, World!\n" | sha1sum` 应得相同 SHA；parent 变 → SHA 变。
- 实际：`echo -n "Hello, World!" | git hash-object --stdin` = `b45ef6fec89518d314f546fd6c3025367b721684`；`-w` 写入后对象在 `.git/objects/b4/5ef6fe…`；带换行版本 = `8ab686eafeb1f44702738c8b0f24f2567c36da6d`；`printf "blob 14\0Hello, World!\n" | shasum -a 1` = `8ab686ea…`（与带换行版一致，与 `echo -n` 版不同）；`printf "blob 13\0Hello, World!" | shasum` = `b45ef6fe…`。rebase 后同一个 commit 内容（author、消息不变）因 parent 不同得到新 SHA，committer 时间也变（`committer 1709283780` vs author `1709283720`）。`.git/refs/heads/main` 内容为 41 字节（40 字符 + 换行）；`.git/HEAD` 为 `ref: refs/heads/other`，detach 后是裸 SHA。
- 部分不一致：「943da8e2...」错误（见 9.1 第 1 条）；「SHA 由 header+content 的 SHA-1 决定」一致；parent 变 SHA 变一致。

### R11 octopus、-s ours、-X ours/theirs（L712–722、L733–739、L2433–2477）
- 文档：多目标自动用 octopus；有冲突就拒绝；多个 parent；`-s ours` 忽略所有变更；`-X ours` 只在冲突时选 ours。
- 实际：`git merge feature1 feature2 feature3` 输出 `Fast-forwarding to: feature1 / Trying simple merge with feature2 / Trying simple merge with feature3 / Merge made by the 'octopus' strategy.`，commit 有 3 个 parent，消息 `Merge branches 'feature1', 'feature2' and 'feature3'`（该例 main 没有自己的提交，所以不是文档 L2473 的 4 个 parent）；有冲突时输出 `fatal: merge program failed / Automated merge did not work. / Should not be doing an octopus. / Merge with strategy octopus failed.`，工作区干净。`-s ours`：`f=main`，feature 新增的文件 g 不存在，commit 有 2 个 parent；`-X ours`：冲突处取 main，但 feature 新增的 g 仍被合入；`-X theirs` 冲突处取 feature。
- 一致。

### R12 策略名、merge-tree、merge-file（L701–710、L2496–2501、L2617–2623）
- 文档：recursive 在 <2.34 默认，ort 在 >=2.34 默认；`git merge-tree <base> <head> <merge>`；`git merge-file <current> <base> <other>`。
- 实际：默认与 `-s ort` 都输出 `Merge made by the 'ort' strategy.`；`-s recursive` 被接受并输出 `Merge made by the 'recursive' strategy.`；`-s resolve` 在有冲突场景 `fatal: merge program failed`；`-s bogus` → `Could not find merge strategy 'bogus'. Available strategies are: octopus ours recursive resolve subtree.`；`git merge-tree` usage 为 `git merge-tree [--write-tree] [<options>] <branch1> <branch2>` / `git merge-tree [--trivial-merge] <base-tree> <branch1> <branch2>`；`git merge-file -p cur base oth` 输出带 `<<<<<<< cur.txt … >>>>>>> oth.txt` 标记，exit=1。`git config --get merge.renameLimit` 未设置，man page 说 merge.renameLimit 默认 7000、diff.renameLimit 默认 1000（与文档 L2670、L2705 一致）。`git rebase --preserve-merges main` → `fatal: --preserve-merges was replaced by --rebase-merges`。
- 部分不一致：merge-tree 参数形式与文档不同；其他一致。

### R13 rename 检测与 rerere（L1404–1422、L1923–1987）
- 文档：A 重命名 utils.py→helpers.py，B 修改 utils.py，merge 后 helpers.py 含 B 的修改；`git merge --stat` 显示 `utils.py => helpers.py | 5 +++--`；默认相似度阈值 50%；rerere 第二次遇到相同冲突 `Resolved 'foo.py' using previous resolution.`；存储 `.git/rr-cache/<conflict-id>/preimage、postimage`。
- 实际：rename 场景 `Merge made by the 'ort' strategy.`，`helpers.py | 2 +-`，helpers.py 内容含 `def b_changed()`，只剩 helpers.py。重命名后把内容大幅替换（几乎无相似度）时报 `CONFLICT (modify/delete): utils.py deleted in HEAD and modified in B.`（说明低相似度不算重命名，未精确测 50% 阈值）。rerere：第一次冲突输出 `Recorded preimage for 'foo.py'`，`git rerere status` 列出 foo.py，`.git/rr-cache/<40位hash>/preimage`；`--continue` 后目录里有 preimage + postimage；从备份分支重做 rebase 时输出 `Resolved 'foo.py' using previous resolution.`，文件内容为上次的解决（x = 9），但状态仍是 `UU foo.py`，rebase 仍然停在该 commit 等待 `git add`。
- 一致（rerere 自动写入解决方案但不会自动 add/继续；文档只说「自动应用」）。

### R14 force-with-lease 与「重复提交」（L2781–2827、L3275–3299）
- 文档：Alice rebase + force push 后 Bob 的 `git pull` 产生重复提交；`git pull --rebase` 自动跳过重复的；`--force-with-lease` 在远端有新提交时失败。
- 实际：普通 `git push` → `! [rejected] feature -> feature (non-fast-forward)`；Carol 在 Alice 上次 fetch 之后 push 了新提交，Alice 的 `git push --force-with-lease origin feature` → `! [rejected] feature -> feature (stale info)`；Alice 先 `git fetch` 再用 `--force-with-lease`，则成功覆盖（`+ 99657d0...e22d97a feature -> feature (forced update)`，Carol 的提交被覆盖）。Bob 用 `git pull --no-rebase`：历史里出现 `A1 A2 A3` 各两份并有一个 merge commit；用 `git pull --rebase origin feature`：输出 `Rebasing (1/1)`，只重放 Bob 自己的提交，结果 `Bob work / A3 / A2 / A1 / B1 / C0`（重复的被丢弃）。
- 一致。

### R15 杂项：Q8、Q13、Q15、Q6、Q17（L2945–2967、L3079–3104、L3127–3154、L2899–2921、L3209–3234）
- 文档：`git revert -m 1 <merge>` 撤销 feature 引入的变更，再 revert 那个 revert 才能重新合并；evil merge 用 `--diff-merges=first-parent` 检测；`git checkout main; git cherry-pick …` 等价于 rebase；`--rebase-merges` 生成 label/reset/merge 指令；二进制冲突 `warning: Cannot merge binary files: image.png`。
- 实际：`git revert -m 1 --no-edit HEAD` 之后 feature 文件 `a` 消失，再 revert 一次后恢复（一致）；evil merge：first-parent 显示 `a` 和 `sneaky.txt` 两个文件，`--cc` 只显示 sneaky.txt（不一致，见 9.1 第 3 条）；`git checkout main; git cherry-pick feature~1 feature` 得到 main=`A2 A1 B1 C0`、feature 不变（不一致，见 9.1 第 4 条）；`git rebase -i --rebase-merges main` 的 todo 为
  ```
  label onto
  reset onto
  pick 7715eb6 # B1
  label Merge-fb
  reset onto
  pick 876ca14 # A1
  merge -C 3c34e3c Merge-fb # Merge fb
  ```
  （label/reset/pick/merge -C 形式一致；文档示例分支名不同）；二进制冲突输出 `warning: Cannot merge binary files: img.png (HEAD vs. feature)` / `CONFLICT (content): Merge conflict in img.png`（与文档一致，后缀多了 `(HEAD vs. feature)`）；`*.png merge=union-binary` 无效果（见 9.1 第 5 条）。

### 11.x 重放中所有不一致的汇总
1. R3：diff3/冲突标记的标签文字与 L1050–1056 不同（实际 `HEAD`、base 缩写哈希、分支名；criss-cross 时 `merged common ancestors`）。
2. R4：rebase 输出格式是 `Rebasing (n/m)` 不是文档 L492 的 `Applying:`；reflog 条目内容（start 的哈希、pick 数量、finish 文本）与 L1488–1491、L1514 不同。
3. R5：冲突停下时 done / git-rebase-todo / msgnum 与 L1272–1282 和 L2354–2357 都不符（done 包含冲突的那条，msgnum=2）；`.git/rebase-merge/` 实际多出 git-rebase-todo.backup、drop_redundant_commits、no-reschedule-failed-exec、patch、rewritten-list，`interactive` 在非交互 rebase 里也存在，`amend` 平时不存在。
4. R7：todo 里的指令说明文字与 L548–555 的旧措辞不同（多了 fixup -C/-c、break、label、reset、merge、update-ref）。
5. R10：`hash-object` 的值「943da8e2...」错误；`echo -n`（13 字节）与 `printf "blob 14…\n"`（14 字节）对应不同内容。
6. R12：`git merge-tree` 的参数形式与 L2617 不同。
7. R15：`--diff-merges=first-parent` 不能识别 evil merge；`git checkout main; git cherry-pick` 不等价于 rebase；`union-binary` 不是有效的 merge driver。
