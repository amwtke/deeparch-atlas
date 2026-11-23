# 提取笔记 C：git-checkout 与 git-worktree 两篇文档

约定：行号指 md 原文行号（md 路径见下）。"vmd" 指同目录的 *-video-script.vmd。第 9 节允许用我自己的知识，其余节只写文档里有的内容。

- 文档 1：<deeparch-video 仓库>/deeparch-video-output/zh/git-checkout/git-checkout-deeparch.md（364 行）
- 文档 2：<deeparch-video 仓库>/deeparch-video-output/zh/git-worktree/git-worktree-deeparch.md（323 行）
- 重放环境：git version 2.54.0 (Apple Git-157)，macOS，临时仓库在 <临时目录>/git-scan/replay-C/{co,wt}。重放时设了 GIT_CONFIG_GLOBAL=/dev/null，默认分支 main。

---
---
# 文档 1：git-checkout-deeparch.md

## 1. 这篇回答什么问题

切分支（git checkout <branch>）时，几万个文件的工作区怎么能"瞬间"变成目标分支的样子（L7）。文档的回答：Git 只有 blob/tree/commit 三种对象，checkout 不是"撤销再前进"，而是拿 HEAD tree（A）、目标 tree（B）、工作区（W）做三方对比，只动有差异的文件（L145-175, L299-301）；再叠加 Index 的 stat cache（性能）和脏文件保护（安全）（L221-253）。文末用 Linux VFS 类比、五条关键洞察收尾。

## 2. 目录树（标题 + 行号范围）

- L1-4 H1 Git Checkout 深度架构分析：从对象库到工作区的文件恢复机制
- L5-17 ## 概览
- L23-36 ## 生活类比：用搬家公司理解 Git Checkout
- L42-83 ## 架构全景图：Git 对象模型
  - L69-83 ### 对象关系
- L87-253 ## 三层剖析
  - L91-117 ### 操作层（Operation Layer）
    - L99-117 #### 三个区域
  - L123-201 ### 函数逻辑层（Function Logic Layer）：Checkout 六步拆解
    - L125-131 #### Step 1 解析目标 commit → tree
    - L133-143 #### Step 2 递归摊平目标 tree
    - L145-175 #### Step 3 三方对比（核心算法）（含 L164-173 决策矩阵）
    - L177-187 #### Step 4 写文件
    - L189-191 #### Step 5 重写 index
    - L193-199 #### Step 6 移动 HEAD
  - L203-213 ### Plumbing 等价命令
  - L219-253 ### 底层原理层（Underlying Principle Layer）：性能与安全的工程实现
    - L223-246 #### 性能优化（优化一 L225、优化二 L229-242、优化三 L244-246）
    - L248-253 #### 安全机制：绝不丢用户数据
- L259-275 ## 端到端场景时间线：一次 git checkout feature 的完整执行
- L281-291 ## 与 Linux VFS 的类比
- L295-322 ## 常见问题 Q&A（Q1 L299, Q2 L303, Q3 L307, Q4 L311, Q5 L320）
- L326-339 （无标题）三位人物卡：Linus L326-329、Junio L331-334、Shawn Pearce L336-339
- L343-353 ## 关键洞察（5 条）
- L359-364 ## 延伸阅读（4 条）

## 3. 概念清单

| 术语 | 文档给的定义 | 行号 |
|---|---|---|
| blob | "文件内容快照，SHA-1 是地址（只存内容，不存文件名/权限）" | L81 |
| tree | "目录结构，记录'路径 → blob SHA + 权限位'的映射" | L82 |
| commit | "指向某个根 tree 的快照指针 + 元数据（作者、时间、parent）" | L83 |
| 内容寻址存储 | "内容寻址存储 + 路径映射 = 任意版本的文件系统快照" | L10 |
| Porcelain / Plumbing 层 | 图中：Porcelain 含 checkout/switch/restore/merge；Plumbing 含 read-tree/checkout-index/symbolic-ref（无文字定义） | L48-51 |
| HEAD tree | "当前分支最新 commit 指向的 tree"，存 `.git/objects/` | L105 |
| Index（暂存区） | "扁平的路径 → blob SHA 清单"，存 `.git/index`（二进制）；"不是 tree 对象，而是一个扁平的、按路径排序的条目列表"；"工作区和对象库之间的'缓存层'" | L106, L109, L117 |
| Working tree | "真实磁盘上的文件"，存项目目录 | L107 |
| A / B / W | A=当前 HEAD tree（从哪来）；B=目标 tree（到哪去）；W=工作区实际状态 | L149-151 |
| 三方对比 | "checkout 最关键的一步。Git 同时对比三份清单" | L145-147 |
| 最小 diff 操作 | "基于 A→B 的最小 diff 操作，而不是全量替换" | L32, L301 |
| 脏文件（dirty） | 工作区有未提交修改的文件（无独立定义，见 L34, L172-173） | L34 |
| 脏文件保护 | "绝不静默丢弃用户的未提交修改"；"是用户态实现的，不是文件系统层的" | L175, L253 |
| checkout -f | "强制覆盖的逃生口"；"跳过了三方对比中的脏文件保护检查" | L252, L309 |
| stat cache | Index 缓存文件的 `mtime`、`size`、`inode` 等 stat 信息，用来快速判断是否"干净" | L231 |
| pack file + delta | "对象库里 blob 以增量方式打包（`.git/objects/pack/`），对上层完全透明" | L246 |
| git switch / git restore | switch=切换分支；restore=恢复文件；checkout=两者兼具 | L313-316 |
| VFS 类比 | tree↔inode，Index↔dentry/page cache，Working tree↔用户看到的文件视图 | L285-289 |

## 4. 机制流程

### 4.1 checkout 六步（L123-199）
1. 解析：`feature → refs/heads/feature → commit(xxx) → tree(yyy)`，沿引用链找根 tree（L127-131）。
2. 递归摊平目标 tree，在内存中造"路径 → blob"扁平映射（L135-143）。
3. 三方对比 A/B/W，按决策矩阵（见 4.2）决定不动/覆盖/删除/创建/拒绝（L145-175）。
4. 写文件：read_object → zlib_inflate → write_file → chmod（L179-185）。
5. "用目标 tree 的内容整体重写 `.git/index`，使 index 与新的工作区一致"（L191）。
6. 改 `.git/HEAD`，"一行文本"：`ref: refs/heads/feature`（L195-199）。

### 4.2 决策矩阵（L164-173）
- A有/B有且 SHA 同/W干净 → 不动（"绝大多数文件走这条"）（L168）
- A有/B有 SHA 不同/W干净 → 覆盖，从 B 的 blob 解压写入（L169）
- A有/B没有/W干净 → 删除磁盘文件（L170）
- A没有/B有/W不存在 → 创建（L171）
- A有/B有 SHA 不同/W脏 → 拒绝切换（would be overwritten）（L172）
- A有/B没有/W脏 → 拒绝（L173）
- 最后两行是 `error: Your local changes would be overwritten` 的来源（L175）。

### 4.3 Plumbing 等价（L205-213）
`git checkout branch` "基本等价于"：`git read-tree <branch>^{tree}`（目标 tree 读进 index）→ `git checkout-index -a -f`（按 index 写工作区）→ `git symbolic-ref HEAD refs/heads/branch`（移动 HEAD）。

### 4.4 端到端时间线（L261-272）
T=0 输入命令 → T=1 读 `.git/refs/heads/feature` → T=2 加载 commit 解析 tree SHA → T=3 递归遍历目标 tree → T=5 读 `.git/index` → T=6 三方对比 → T=7 脏文件检查，冲突则报错退出 → T=8 差异文件读 blob/解压/写盘 → T=15 重写 `.git/index` → T=16 改 `.git/HEAD` → T=17 输出 "Switched to branch 'feature'"。

### 4.5 stat cache 判定（L233-242）
mtime 与 size 都等于 index 记录 → 判定未修改、跳过；否则读内容算 SHA 对比。把脏检测从 O(n × 文件大小) 降到 O(n × stat 系统调用)。

### 4.6 HEAD / index / 工作目录各自怎么变（文档的说法汇总）
- 工作目录：只改差异文件（L168-171, L227）。
- index：整体重写成目标 tree（L191）。
- HEAD：最后改写 `.git/HEAD` 一行（L195-199）。
- 对象库：不变；"旧的 inode 因为被其他 commit 引用，继续留在对象库里不会被回收（直到 git gc）"（L291）。

## 5. 数字和格式

- "Linux 内核仓库（7 万+文件）切分支几乎瞬间"（L223）；"Linux 内核仓库 7 万多文件，靠 stat cache 才能做到毫秒级响应"（L322）。
- "两个相邻分支通常只有几十个文件不同，其余几万个文件完全不碰磁盘"（L227）。
- 时间线毫秒值：T=0/1/2/3/5/6/7/8/15/16/17ms（L262-272）；"两个相邻分支切换通常 < 100ms"（L275）。
- "O(n * 文件大小)" 降到 "O(n * stat 系统调用)"，"性能提升数个数量级"（L242）。
- 权限位 100644 / 100755（L74-77, L112-114, L184）；Index 条目示例格式：`100644 blob a1b2c3...   src/main.c`（L112）。
- 路径：`.git/HEAD`、`.git/index`（二进制）、`.git/objects/`、`.git/objects/pack/`、`refs/heads/feature`（L105-106, L127, L246）。
- HEAD 内容：`ref: refs/heads/feature`（L198）。
- SHA：写作 SHA-1（L81）；示例哈希 a1b2c3、d4e5f6、f7g8h9、9a8b7c、x9y8（均为示意）。
- zlib 解压（L182）。
- Git 2.23 拆分 switch/restore（L313）。
- Linus "2005 年用两周时间写出了 Git 的第一版"（L329）；Junio "自 2005 年起接手 Git 维护至今"（L334）。
- 报错原文引用：`error: Your local changes would be overwritten`（L175）。

## 6. 源码引用

- 没有引用 Git 源码：没有版本号、文件名、函数名（没提 unpack-trees.c 等）。
- 代码片段全是示意：L179-185 明写 "// 伪代码：从对象库恢复文件到工作区"（read_object / zlib_inflate / write_file / chmod，并非 Git 真实函数名）；L233-240 的 stat cache `if` 判断没有标"伪代码"，但用的是虚构变量 `index_entry.mtime`/`file.mtime`；L207-211 是真实 plumbing 命令。
- L221 提到"Git 源码里 checkout 相关逻辑有几千行"，无出处、无文件名。
- vmd 里多了一个 `struct index_entry { char *path; unsigned char sha1[20]; time_t mtime; off_t size; ino_t inode; }`（vmd 约 L"优化二"一节），标注为 ARCH 注释，不是真实结构；md 里没有。

## 7. 设计理由

- 痛点：大仓库切分支要快（L223）；不能丢未提交修改（L175, L248-253）。
- 取舍：不全量替换，只做 A→B 最小 diff（L29-32, L301）。
- 被否掉的做法：笨办法"现在的东西全搬走，再从仓库里把去年的全搬回来"（L29）；"撤销再前进"（L299-301，Q1）。
- 为什么 blob 不存文件名：内容寻址，"同样内容的文件只存一份 blob"，文件名和权限在 tree 条目里，"内容与路径的解耦"（L305）。
- 为什么 Index 是性能关键：没有 stat cache 每次 status 要读全部文件算 SHA-1（L322, L349）。
- 为什么 Git 源码里 checkout 有几千行：核心模型朴素，复杂度来自性能层和安全层（L221, L353）。
- 脏文件保护为什么能被 -f 绕过：因为是用户态实现（L253, L351）。
- 为什么 Git 2.23 拆 checkout：checkout 有"切分支"和"恢复文件"两个职责，"语义不够清晰"（L313-316）；底层同一套 plumbing API（L318）。
- 历史/人物：Linus 2005 两周写出第一版，选"内容寻址 + 快照模型"而非"增量存储"（L329）；Junio 2005 起维护，提交量最多（L334）；Shawn Pearce 创建 JGit 和 Gerrit（L339）。vmd 另说 Shawn "已于 2018 年离世"。
- Linux VFS 类比：tree↔inode 等（L283-291）。

## 8. 演示和实验

文档里没有任何实际运行的命令输出，只有以下命令/输出文本（均为示意或描述）：
- L93-97：用户执行 `git checkout <branch>` 后的三个现象（文字）。
- L112-114：index 条目样例（文本样例，非真实命令输出）。
- L127-129：`feature → refs/heads/feature → commit(xxx) → tree(yyy)`。
- L137-143：摊平 tree 的示意图。
- L207-211：三条 plumbing 命令（见 4.3）。
- L175：报错 `error: Your local changes would be overwritten`。
- L271-272：`.git/HEAD → ref: refs/heads/feature`；输出 `Switched to branch 'feature'`。
- L34, L252, L309：`checkout -f`。

## 9. 存疑

1. 【需要核对】L164-173 决策矩阵只有 6 行，没有"A、B 相同但 W 脏"（该文件脏）这一行；也没有"目标有、工作区有未跟踪同名文件"。重放（R4、R5）显示：A=B 的文件有改动时 checkout 成功并保留改动（输出 `M scripts/build.sh`）；未跟踪同名文件会被拒绝（`untracked working tree files would be overwritten`）。矩阵没覆盖这两种常见情况。
2. 【需要核对】L145-151、L267 把第三方写成"工作区"，称"三方对比：HEAD tree vs 目标 tree vs 工作区"。我印象里真实实现（unpack-trees 的 two-way merge）比较的是 HEAD tree、目标 tree、index，再检查 index 与工作区是否一致；文档没有让 index 参与对比。我没在本次重放里直接验证源码，标"需要核对"。
3. 【确定有误】L205-213 "git checkout branch 在底层基本等价于三条 plumbing 命令"。重放 R6：`read-tree <tree>` + `checkout-index -a -f` + `symbolic-ref` 之后，目标分支里已删除的 `src/util.c` 仍留在磁盘上，变成未跟踪文件（`?? src/util.c`）；这三条也没有脏文件检查。"基本等价"不成立（缺删除和保护）。要等价需要 `read-tree -m -u`（我自己的知识；重放中 `read-tree -m -u` 结果正确）。
4. 【确定有误】L309 Q3 "这是唯一能绕过安全机制的方式"。重放 R5：`checkout -f` 还会静默覆盖未跟踪同名文件（与 L251 "未跟踪文件（untracked）原则上不动" 并存）；而且 `git reset --hard`、`git restore` 等同样丢改动，不是"唯一"。
5. 【确定有误】L289 / L287 "Tree 对象（不可变）↔ inode（不可变，按号寻址）"。VFS 的 inode 的 mtime、size、nlink 都会变，不是不可变的；L291 "旧的 inode 因为被其他 commit 引用，继续留在对象库里不会被回收（直到 git gc）"也矛盾：被其他 commit 引用（可达）的对象 gc 不会删，gc 只清不可达且过期的对象，而且 Git 靠可达性不是引用计数。
6. 【需要核对】L231, L234-236 stat cache 只写了 mtime/size/inode，代码只比 mtime 和 size（L234-235），两处自相矛盾；真实 index 条目存 ctime、mtime、dev、ino、mode、uid、gid、size（重放 R7 的 `git ls-files --debug` 输出：ctime、mtime、dev、ino、uid、gid、size、flags）。另外没提 racy git 问题（mtime 与 index 写入同一秒时仍要比内容）。
7. 【需要核对】L112-115 index 条目格式写成 `100644 blob a1b2c3...   src/main.c`。重放 R2：真实 `git ls-files -s` 输出是 `100644 <sha> 0<TAB>路径`，有 stage 号 0、没有 "blob" 字样；"blob" 字样是 `git ls-tree` 的格式。
8. 【需要核对】L139-142 摊平示意图自相矛盾：`tree(lib/)` 下写 `io.c`，而 `src/util.c` 直接列在根 tree 下（缺 src/ 子 tree）；`scripts/build → 9a8b7c`（L142）与 L114 `scripts/build.sh` 的 `f7g8h9` 不一致；L74-77 把 `lib/io.c` 的哈希写成 `f7g8h9`，同样示意性质。
9. 【需要核对】L191 "用目标 tree 的内容整体重写 .git/index"。重放 R3：切换后没改的文件（lib/io.c、scripts/build.sh）inode 不变，index 是否对未变条目保留旧 stat 我没直接验证；"整体重写"的字面说法不确定。
10. 【需要核对】L244-246 把 pack file + delta 列为 checkout 的第三个"性能优化"。它是存储层优化，对 checkout 速度的作用文档没论证；读 delta 对象还要额外解码成本。
11. 【没有依据】L262-272 的毫秒数和 L275 "< 100ms"、L223/L322 "7 万+文件"、"几十个文件不同"都没有测量来源，T=15ms/T=17ms 等是编出来的演示数字。L242 "数个数量级"同样无出处。
12. 【需要核对】L253/L351 "脏文件保护是用户态实现的……这也是 checkout -f 能强制覆盖的原因"。Git 整体都是用户态程序，"用户态所以能被 -f 绕过"推理不成立；-f 能绕过只是因为代码里有这个选项。
13. 【需要核对】L329 "Linus 在 2005 年用两周时间写出了 Git 的第一版"。worktree 那篇的 vmd 写"十天"，两篇说法不一致；另外 L329 说选"快照模型而非增量存储"，但 L246 又说 blob 用 delta 打包（存储层是增量，模型层是快照）——表述容易混淆。
14. 【需要核对】L334 "checkout 的三方对比算法、Index 的 stat cache 优化等关键实现都经过他的审查和完善"、L339 Shawn "对 pack file 协议和大仓库性能优化做出了重要贡献"：无出处，我记得 index 和 stat cache 最早由 Linus 设计，Junio 的具体贡献文档没给证据。
15. 【需要核对】L313 "Git 2.23 后把 checkout 的两个职责拆分了"：2.23 是引入 switch/restore 的版本，没问题；但 L318 "底层调用的是同一套 plumbing API" 含糊——两者在 builtin/checkout.c 里共用实现，不是 plumbing 命令。

## 10. 没讲到的

- index 文件的二进制格式（文档自己在 L361 列为延伸阅读）：头部、条目字段、extension 区。
- Sparse checkout / partial clone（L362 延伸阅读）。
- git switch / git restore 与 checkout 的具体参数对应（只有 L313-318 三行）。
- checkout 的其他形态：`git checkout -b`、detached HEAD、`git checkout <commit>`、`git checkout -- <path>`（恢复文件；文档 L311-316 提到 restore 管恢复文件，但没展示）、`-m` 合并模式、`--merge`。
- 有未提交改动但 A=B 的文件会被带到新分支（决策矩阵缺这种）。
- 未跟踪文件与目标冲突时的拒绝规则。
- reflog（切分支写 reflog）。
- index 里 staged（已 add 未提交）的内容在切换时怎么处理。
- 冲突（unmerged）条目的 stage 1/2/3。
- 子模块、符号链接、大小写不敏感文件系统、autocrlf。
- 为什么 checkout 前后 stat 信息要刷新（racy git）。

## 11. 重放结果（git version 2.54.0 (Apple Git-157)）

仓库：<临时目录>/git-scan/replay-C/co。main 有 src/main.c、src/util.c、lib/io.c（与 util.c 内容相同）、scripts/build.sh（可执行）；feature 分支修改 main.c、新增 src/new.c、删除 src/util.c。

R1 blob/tree/commit（L81-83）
- 文档：blob 只存内容；同内容两路径共用一个 blob；tree 存名字+权限。
- 实际：`git ls-tree -r HEAD` 中 `src/util.c` 和 `lib/io.c` 同为 `100644 blob 01e6138f…`；`git cat-file -p HEAD:lib` 输出 `100644 blob 01e6138f…<TAB>io.c`（名字与权限在 tree 里）；commit 含 `tree …`、author、committer。
- 一致。

R2 Index 是扁平清单、二进制（L106-115）
- 文档：`.git/index` 二进制；条目 `100644 blob a1b2c3... src/main.c`。
- 实际：`head -c 4 .git/index` 为 `DIRC`；`file` 报 "Git index, version 2, 4 entries"；`git ls-files -s` 输出 `100644 01e6138f… 0<TAB>lib/io.c` 等（按路径排序、带 stage 0、无 "blob" 字样）。
- 部分一致：扁平、按路径排序、二进制一致；条目文本格式不一致（文档多了 "blob"，少了 stage 号 0）。

R3 切分支正常路径、HEAD 内容、输出（L195-199, L271-272, L168-171）
- 文档：HEAD 变成 `ref: refs/heads/feature`；输出 `Switched to branch 'feature'`；目标缺的文件被删、新增的被创建。
- 实际：`git checkout main` 输出 `Switched to branch 'main'`，`.git/HEAD` 内容 `ref: refs/heads/main`；feature→main 后 src 里只剩 main.c、util.c（new.c 被删，util.c 恢复）。后面 `ls -li` 显示没变化的 lib/io.c、scripts/build.sh 在两次切换前后 inode 不变（67123985、67123986），main.c 的 inode 变了（被重写）。
- 一致。

R4 脏文件拒绝（L172-175）
- 文档：A≠B 且脏 → 拒绝；A有B无且脏 → 拒绝；错误形如 `error: Your local changes would be overwritten`。
- 实际（main 上改 src/main.c 后 `git checkout feature`）：
  `error: Your local changes to the following files would be overwritten by checkout:` / `\tsrc/main.c` / `Please commit your changes or stash them before you switch branches.` / `Aborting`，rc=1，HEAD 仍是 main。
  src/util.c（feature 里删除）改脏后同样被拒，同样的报错格式。
- 一致（报错全文比文档引用的更长）。
- 额外（文档矩阵没写的情况）：只改 scripts/build.sh（A、B 都有且相同）后 `git checkout feature` 成功，输出 `Switched to branch 'feature'` 和 `M\tscripts/build.sh`，改动被带到 feature 上。矩阵没覆盖这一行（见存疑 1）。

R5 未跟踪冲突与 -f（L251-253, L309）
- 文档：未跟踪文件原则上不动；-f 跳过脏文件保护。
- 实际：main 上新建未跟踪的 src/new.c（feature 里有同名跟踪文件）后 `git checkout feature`：`error: The following untracked working tree files would be overwritten by checkout:` / `src/new.c` / `Please move or remove them before you switch branches.` / `Aborting`，rc=1。
  脏 main.c 时 `git checkout -f feature` 成功，main.c 内容变为 feature 版 `feat main`，status 干净。
  另一次：未跟踪 src/new.c 内容 "mine"，`git checkout -f feature` 成功，src/new.c 被覆盖为 feature 版内容 "new"（-f 连未跟踪也覆盖）。
- 部分一致：-f 覆盖脏文件一致；"未跟踪文件原则上不动"对非 -f 一致，-f 下被覆盖，文档没说。

R6 plumbing 三条等价（L205-213）
- 文档：`read-tree <branch>^{tree}` + `checkout-index -a -f` + `symbolic-ref HEAD refs/heads/branch` 基本等价于 checkout。
- 实际（从 main 干净状态，目标 feature）：`ls src` 得 main.c、new.c、util.c（util.c 本应被删）；HEAD 为 `ref: refs/heads/feature`；`git status -s` 显示 `?? src/util.c`。
  改用 `read-tree -m -u 'feature^{tree}'` + symbolic-ref：`ls src` 得 main.c、new.c，status 干净。
- 不一致：文档那三条命令不会删除目标分支缺的文件，也不做脏检查。

R7 stat cache 字段（L231, L234-236）
- 文档：index 缓存 mtime、size、inode；比较 mtime 和 size。
- 实际：`git ls-files --debug` 每个条目输出 ctime、mtime、dev、ino、uid、gid、size、flags。`touch src/main.c`（内容不变）之后 `git status -s` 无输出（git 重新比较内容后判定干净）。
- 部分一致：缓存 stat 信息一致；字段比文档多（ctime、dev、uid、gid）。touch 后不误报脏，行为符合"不匹配才比内容"。

R8 switch / restore（L313-316）
- 文档：switch 切分支，restore 恢复文件。
- 实际：`git switch main` 输出 `Switched to branch 'main'`；`git switch -c tmp` 输出 `Switched to a new branch 'tmp'`；改 main.c 后 `git restore src/main.c`，status 干净；`git checkout -- src/main.c` 同样恢复。
- 一致。

R9 pack（L244-246）
- 文档：对象以 pack 存在 `.git/objects/pack/`。
- 实际：`git gc` 后 `.git/objects/pack/` 里有一个 pack-*.pack、.idx、.rev；`.git/objects/` 下剩 info、pack。
- 一致（只验证位置，没验证 delta，库太小）。

不一致汇总（文档 1）：R2 条目文本格式；R4 矩阵缺行；R5 -f 也覆盖未跟踪；R6 plumbing 不等价；R7 stat 字段更多。

---
---
# 文档 2：git-worktree-deeparch.md

## 1. 这篇回答什么问题

Git 默认"一个仓库对应一个工作目录"（L11），遇到 hotfix、长测试、双版本对照、IDE 双分支（L14-18）时，stash 和 clone 两条老路都不好（L20-23）。文档回答：`git worktree` 怎么让多个工作目录共享一个对象库、各自带私有 HEAD/index/reflog；`.git` 指针文件、`.git/worktrees/<name>/` 里放什么；为什么同一分支不能在两处 checkout；并把"共享 immutable + 私有 mutable"和线程模型、Docker、Btrfs/ZFS 等做类比（L3, L210-237）。

## 2. 目录树

- L1-5 H1 Git Worktree 深度解析:从机制到设计哲学 + 引言一句话（L3）
- L7-25 ## 一、问题的起点
- L29-49 ## 二、生活类比:用一个故事理解 Git Worktree（含 Linus 人物卡 L48-49）
- L53-88 ## 三、操作层:怎么用
  - L57-75 ### 3.1 核心命令
  - L77-88 ### 3.2 工作空间在哪里
- L92-118 ## 四、架构全景图
- L122-177 ## 五、函数逻辑层:数据是怎么组织的
  - L124-156 ### 5.1 主 worktree vs 链接 worktree
  - L158-171 ### 5.2 共享什么、私有什么
  - L173-177 ### 5.3 一条硬约束:同一分支不能在两个 worktree 同时 checkout
- L181-240 ## 六、底层原理层:为什么这套机制能成立
  - L183-198 ### 6.1 immutable object store 是基石（含 Rich Hickey 人物卡 L197-198）
  - L200-208 ### 6.2 mutable 的部分被精确隔离
  - L210-223 ### 6.3 与线程模型的同构
  - L225-240 ### 6.4 同一个模式在系统设计里随处可见（含 Junio 人物卡 L239-240）
- L244-268 ## 七、端到端场景时间线:hotfix 工作流
- L272-287 ## 八、API 参考附录
- L291-308 ## 九、常见问题 Q&A（Q1 L295, Q2 L298, Q3 L301, Q4 L304, Q5 L307）
- L312-319 ## 十、延伸阅读
- L323 脚注：文档结构遵循"操作层 → 函数逻辑层 → 底层原理层"三层框架

## 3. 概念清单

| 术语 | 文档给的定义 | 行号 |
|---|---|---|
| Git Worktree | "共享的 immutable object store + 独立的 mutable checkout 上下文" | L3 |
| 主 worktree | 主仓库 `.git/` 是"真正的对象库" | L128 |
| 链接 worktree（linked worktree） | 工作目录里只有一个 `.git` 文件（不是目录） | L149 |
| 指针文件 | "告诉 Git'我的私有元数据在那边，对象库也顺着 commondir 找过去'" | L156 |
| commondir | "指回主 .git 的相对路径" | L142 |
| gitdir | "指回 worktree 目录里那个 .git 文件" | L143 |
| `.git/worktrees/` | "所有链接 worktree 的私有元数据" | L138 |
| immutable object store | 三个性质：内容寻址、写一次永不修改、DAG 结构 | L187-191 |
| persistent data structure | "多个'视图'（worktree）可以无锁、无同步地共享同一份底层数据，因为没人能修改它" | L193 |
| 同分支不能双 checkout | "Git 在 ref 层面加了一把排他锁"；"用静态约束消灭一类并发 bug" | L175-177 |
| detached HEAD worktree | `--detach`，"用于 review 旧版本" | L66 |
| prune | "清理被手动删除目录的元数据" | L74 |
| lock | "锁定（防止误删）" | L286 |

## 4. 机制流程

### 4.1 worktree add 时发生什么（L250-258，T1）
`git worktree add ../myproj-hotfix -b hotfix-123 main`：
1. 在 `.git/worktrees/hotfix-123/` 创建私有元数据（L255）
2. 写入 `HEAD = refs/heads/hotfix-123`（L256）
3. 在 `../myproj-hotfix/` checkout main 的文件树（L257）
4. 创建 `../myproj-hotfix/.git` 指针文件（L258）

### 4.2 .git 目录结构（L130-147）
`.git/` 下：objects/、refs/、HEAD、index、config、hooks/、worktrees/；`worktrees/hotfix/` 下：HEAD、index、commondir、gitdir、logs/；`worktrees/feature-x/` 同构。

### 4.3 指针文件（L151-154）
`cat ~/code/myproj-hotfix/.git` → `gitdir: /home/jin/code/myproj/.git/worktrees/hotfix`。

### 4.4 共享/私有表（L160-169）
共享：objects/、大多数 refs/、config、hooks/（"⚠️ 改一处影响所有 worktree"）。私有：HEAD、index、logs/HEAD（reflog）、工作目录文件树。

### 4.5 hotfix 工作流（L250-266）
T0 在 feature-x 有未提交修改 → T1 add（见 4.1）→ T2 cd 进新目录 → T3 修复并提交，新 commit 写入主仓库 `.git/objects/`（共享）→ T4 `git push origin hotfix-123` → T5 回 `~/code/myproj`，"工作区状态完全没动过" → T6 `git worktree remove ../myproj-hotfix`。关键观察：回 feature-x 后 `git log hotfix-123` 立刻能看到，"fetch 都不用"（L268）。

### 4.6 同分支约束（L173-177, L301-302）
分支引用与 index 都是 mutable，两处同时写会互相覆盖；Git "在创建时就拒绝，比运行时加锁更简单可靠"。

### 4.7 创建开销（L200-208）
mutable 状态（HEAD、index、reflog、工作目录文件）体积小，"worktree 创建几乎是 O(1) 的（除了 checkout 文件这步本身）"。

## 5. 数字和格式

- "Git 2.5+ 原生支持 .git 文件"（L305）；"Git 2.36+ 改善了很多"（L308）。
- mutable 状态体积："几 KB 到几 MB"（L204）；"只多了几 KB 的元数据文件"（L299）。vmd 另有：HEAD 几十字节、index 几 KB~几 MB、reflog 几 KB。
- 路径：`.git/worktrees/hotfix/`、`.git/worktrees/hotfix-123/`（L255）、`/home/jin/code/myproj/.git/worktrees/hotfix`（L153）、`~/code/myproj-hotfix/`、`~/code/myproj-feature-x/`（L82-86）。
- `.git` 文件内容格式：`gitdir: <绝对路径>`（L153）。
- 文件列表：HEAD、index、commondir、gitdir、logs/（L140-144）。
- 命令选项：`-b`、`--detach`、`--porcelain`、`--force`、`--reason`（L61-74, L278-287）。
- "SHA-1/SHA-256"（L189）。
- 表格：线程模型对照 8 行（L212-221）；五系统对照（L229-235）。
- "Junio ... 15年如一日"（L239）。

## 6. 源码引用

- 只在延伸阅读提到 "Git 源码: `builtin/worktree.c`"（L317），无版本、无函数、无片段。
- 文中没有任何代码片段声称来自真实源码；L130-147 的目录树和 L151-154 的 `cat` 输出是示意（路径是作者机器 `/home/jin/...`，不是实测）。

## 7. 设计理由

- 痛点：单工作目录假设（L11）；四个场景（L14-18）；stash"状态易丢、上下文断裂"，clone"磁盘翻倍、网络翻倍、refs 不互通"（L22-23）。
- 取舍：共享不可变对象库，复制可变的小状态（L171, L202-208）。
- 被否掉的替代：`git stash` 来回切、`git clone` 一份（L20-23）；图书馆类比里"方案 A 再建一座图书馆（git clone）"（L41）。
- 硬约束理由：分支引用和 index 都是 mutable，两处写会数据竞争（L175, L302）；选择"用静态约束消灭一类并发 bug，比运行时检测便宜得多"（L177）。
- 为什么 object 可共享：内容寻址、写一次永不改、DAG（L187-193），类比 Clojure persistent vector、Haskell immutable list（L195）。
- 线程模型同构：`fork()`↔`git clone`，`pthread_create()`↔`git worktree add`（L212-223）；"在'完全隔离'和'完全共享'之间找一个中间态，以降低复制成本"（L223）。
- 跨系统模式：Linux 线程、JVM、Docker、Btrfs/ZFS（L227-237）。
- Q1 选择指引：短期任务选 worktree，长期独立项目或需要不同远端配置选 clone（L296）。
- 人物：Linus（L48，仅图）、Rich Hickey 作"Immutable 设计布道者"（L197）、Junio 作"Git 现任维护者·15年如一日"（L239）。vmd 另说：Linus "十天"写出 Git；Worktree 从 Git 2.5 引入；Rich Hickey 演讲 "Are We There Yet"。

## 8. 演示和实验

文档里没有真实运行的输出，只有命令与示意：
- L59-75 命令清单：`git worktree add ../feature-x feature-x`；`git worktree add -b hotfix-123 ../hotfix main`；`git worktree add --detach ../inspect abc1234`；`git worktree list`；`git worktree remove ../feature-x`；`git worktree prune`。
- L81-86 目录布局示意。
- L130-147 `.git` 内部目录树。
- L151-154 `$ cat ~/code/myproj-hotfix/.git` → `gitdir: /home/jin/code/myproj/.git/worktrees/hotfix`。
- L250-266 hotfix 时间线命令（add / commit / push / remove）。
- L276-287 API 表（add/list/remove/--force/prune/move/lock/unlock）。

## 9. 存疑

1. 【确定有误】L255 "在 .git/worktrees/hotfix-123/ 创建私有元数据"（命令 L252 是 `git worktree add ../myproj-hotfix -b hotfix-123 main`）。重放 W1：元数据目录名是路径最后一段 `myproj-hotfix`，不是分支名 hotfix-123。同文档里 L138-145、L153 写 `worktrees/hotfix`，三处命名互相不一致（L255 hotfix-123 / L138,153 hotfix / L84-85 目录 myproj-hotfix）。L153 的示例里目录 `myproj-hotfix` 配 `.git/worktrees/hotfix` 也与实测命名规则不符（实测会是 `.git/worktrees/myproj-hotfix`）。
2. 【确定有误】L98-103 把 `refs/`、`config`、`hooks/` 放在 "Shared (Immutable)" 框里，L3 一句话总结与 L229-235 表头也称共享部分是 immutable；但 L163 自己承认 refs 是 mutable（"一处 fetch，处处可见"），hooks 改一处影响全部（L165）。分支引用、config、hooks 都是可变的。L233-235 列的 `mm_struct`、`Metaspace` 同样是可变的共享状态，"共享(immutable)"这一列名不成立。
3. 【确定有误】L175、L302 用"index 也是 mutable，两处同时写会互相覆盖"解释同分支限制，但 L167 与 L198 明说 index 是每个 worktree 私有的（重放 W5：`rev-parse --git-path index` 指向 `.git/worktrees/<name>/index`），所以两处不会写同一个 index。该理由和自己的共享/私有表矛盾。
4. 【确定有误】L175 "Git 在 ref 层面加了一把排他锁"、L221 "ref 锁拒绝"，与 L177/L302 "用静态约束……比运行时加锁更简单可靠"互相矛盾；L302 "在创建时就拒绝"也不全：重放 W3 显示在另一个 worktree 里 `git checkout feature-x` 同样被拒（`fatal: 'feature-x' is already used by worktree at ...`），`git branch -f` 同样被拒（`cannot force update the branch ... used by worktree`），而且 `git worktree add -f` 可以强行建出两个 worktree 都在 hotfix-123 上（重放 W3，rc=0）。所以是各命令里的运行时检查，不是锁，也能被 `--force` 绕过。
5. 【需要核对】L296 Q1 "零磁盘开销" 与 L299 Q2 "唯一的开销是 checkout 时写工作目录文件"矛盾；每个 worktree 要有一整份工作区文件，不是零。
6. 【需要核对】L22 "git stash……状态易丢"、vmd "stash 的东西丢了一半"：没有依据，stash 条目在 refs/stash，不会丢；文中也没给场景。
7. 【需要核对】L305 "Git 2.5+ 原生支持 .git 文件"：我印象里 gitfile（`.git` 文件）在子模块里更早就有，2.5 是 worktree 命令引入的版本；这句话的因果存疑。L308 "Git 2.36+ 改善了很多"没有出处。
8. 【需要核对】L239 "Git 现任维护者·15年如一日"：从 2005 年算到 2026 年约 20 年，数字过时或不精确。
9. 【需要核对】L197-198 Rich Hickey 人物卡的照片 URL 来自 linuxjournal.com 的文章配图路径（`.../linuxjournal/articles/107/10708/10708f1.resized.jpg`），我没法确认这是 Rich Hickey 本人；vmd 把"一旦 immutable，共享就是免费的、安全的"归给 Hickey 的演讲 "Are We There Yet"，没有出处。
10. 【需要核对】L212-221 线程对照里 "TID / pthread_self() ↔ .git/worktrees/<name>/"、"共享 signal handler ↔ 共享 hooks" 是勉强类比；L189-191 "历史只增不改"没有提 gc/prune 会删不可达对象。
11. 【需要核对】L61 `git worktree add ../feature-x feature-x` 与 L248-251 的场景（当前就在 feature-x）并用：重放 W2 里在主 worktree 已 checkout feature-x 时执行这条会失败（`fatal: 'feature-x' is already used by worktree at ...`）。这条命令只在 feature-x 没被占用时可用，文档没交代。
12. 【需要核对】L142-144 的目录树漏列真实存在的文件：重放 W1 里 `worktrees/<name>/` 有 `HEAD、commondir、gitdir、index、logs/、ORIG_HEAD、refs/`（提交后还有 COMMIT_EDITMSG）。不算错，只是不全。
13. 【需要核对】L208 "worktree 创建几乎是 O(1)（除了 checkout 文件这步本身）"：checkout 文件是主要成本，随文件数线性增长，"O(1)"是限定词堆出来的。
14. 【需要核对】L308 / vmd "五个坑"之一"不要 remove 主 worktree，删了仓库就废了"：重放 W7 里 `git worktree remove .` 和 `../myproj` 都报 `fatal: ... is a main working tree`，命令本身就拒绝，vmd 的说法夸大了风险。

## 10. 没讲到的

- `git worktree add` 不带分支名时的行为（自动用路径名建分支）。
- `git worktree repair`、`list --verbose`、prunable/locked 状态、`worktree move` 实际会改什么。
- 元数据目录名的取名规则（路径最后一段，冲突时加序号）——文档甚至写错（见存疑 1）。
- `--force` 可绕开同分支检查；`git checkout`/`git branch -f` 在别的 worktree 里也受同一检查。
- per-worktree 的 refs（如 refs/bisect）、`config.worktree`/`extensions.worktreeConfig`。
- gc/prune 如何把所有 worktree 的 HEAD/index 当作根保护对象。
- bare 仓库 + worktree 的用法。
- 链接 worktree 里的 `git rev-parse --git-dir / --git-common-dir`。
- remove 对"有未跟踪文件"也会拒绝；`remove -f -f` 对 locked worktree。
- submodule 为什么出问题（只有 Q5 一句）。
- `.git/worktrees/<name>/locked` 文件的存在。
- 工作目录各自的 checkout（索引、stat cache）开销，hook 共享的具体路径（core.hooksPath）。

## 11. 重放结果（git version 2.54.0 (Apple Git-157)）

仓库：.../replay-C/wt/code/myproj（main 分支一个提交 c1，创建 feature-x 并切过去，工作区有未提交修改 `src/bug.c`）。下文路径用 S 代替 scratchpad 前缀。

W1 add -b：指针文件与元数据（L150-154, L250-258）
- 命令：`git worktree add ../myproj-hotfix -b hotfix-123 main`
- 文档：.git 是文件，内容 `gitdir: <绝对路径>/.git/worktrees/<名>`；元数据有 HEAD、index、commondir、gitdir、logs/；HEAD=refs/heads/hotfix-123。
- 实际：输出 `Preparing worktree (new branch 'hotfix-123')` / `HEAD is now at c122281 c1`；`file ../myproj-hotfix/.git` → "ASCII text"；内容 `gitdir: S/wt/code/myproj/.git/worktrees/myproj-hotfix`；`.git/worktrees/myproj-hotfix/` 里有 HEAD、commondir、gitdir、index、logs/、logs/HEAD、ORIG_HEAD、refs/；HEAD 内容 `ref: refs/heads/hotfix-123`；commondir 内容 `../..`；gitdir 内容 `S/wt/code/myproj-hotfix/.git`（绝对路径，指向 worktree 里的 .git 文件）。
- 基本一致：.git 是文件、字段含义一致、commondir 是相对路径。不一致：目录名是 `myproj-hotfix`（路径最后一段），不是文档 L255 的 `hotfix-123`；还多了 ORIG_HEAD、refs/。

W2 list（L70-71, L281）
- 实际：`git worktree list` 每行 `<路径>  <短哈希> [<分支>]`；`--porcelain` 输出 `worktree <路径>` / `HEAD <哈希>` / `branch refs/heads/...`，空行分隔。文档没给输出，无法比较。

W3 同一分支双 checkout（L173-177, L301-302）
- 文档：在 ref 层加排他锁/创建时拒绝。
- 实际：已在主 worktree 检出 feature-x 时 `git worktree add ../feature-x feature-x`（即文档 L61 的命令）→ `fatal: 'feature-x' is already used by worktree at 'S/wt/code/myproj'`，rc=128；`add ../dup2 hotfix-123` 同样被拒；`git -C ../h2 checkout feature-x` 被拒（同样信息）；`git branch -f feature-x HEAD` 被拒（`fatal: cannot force update the branch 'feature-x' used by worktree at ...`）；`git worktree add -f ../dup3 hotfix-123` 成功，rc=0，`list` 显示两个 worktree 都在 [hotfix-123]。
- 部分一致：确实拒绝，但不止创建时，且 `-f` 可绕过，不是锁。

W4 detach（L66）
- 实际：`git worktree add --detach ../inspect HEAD` → `Preparing worktree (detached HEAD c122281)`；`.git/worktrees/inspect/HEAD` 内容是一个 40 位哈希（不是 ref:）。
- 一致。

W5 共享对象、私有 HEAD/index/reflog（L158-171, L259-268）
- 实际：在 myproj-hotfix 里改 `src/bug.c` 并提交（哈希 36cedef）后，在主仓库 `git log --oneline hotfix-123` 立刻显示 `36cedef fix`，不需要 fetch；主仓库 `git status -s` 仍是 ` M src/bug.c`（feature-x 的未提交改动未动）。主 `.git/HEAD` 是 `ref: refs/heads/feature-x`，worktree 的是 `ref: refs/heads/hotfix-123`。
  `git -C ../myproj-hotfix rev-parse --git-path <x>`：index→`.git/worktrees/myproj-hotfix/index`；logs/HEAD→`.git/worktrees/myproj-hotfix/logs/HEAD`；HEAD→`.git/worktrees/myproj-hotfix/HEAD`；objects→`.git/objects`；hooks→`.git/hooks`；refs/heads/x→`.git/refs/heads/x`；config→`.git/config`。`--git-dir` 是 `.git/worktrees/myproj-hotfix`，`--git-common-dir` 是主 `.git`。
- 一致。

W6 hooks 与 config 共享（L165, L136-137）
- 实际：在主 `.git/hooks/pre-commit` 写入打印 `HOOK-RAN` 的脚本，在 myproj-hotfix 里提交时打印了 `HOOK-RAN`；主仓库 `git config demo.k v1` 后 worktree 里 `git config demo.k` 得 `v1`。
- 一致。

W7 remove 规则（L282-283, vmd 五个坑）
- 文档：remove 要求工作区 clean；--force 强制。
- 实际：worktree 里有改动 → `fatal: '../myproj-hotfix' contains modified or untracked files, use --force to delete it`；仅有一个未跟踪文件也同样被拒；`git worktree remove .` 和 `../myproj` 都报 `fatal: ... is a main working tree`；`git worktree lock ../inspect --reason usb` 后 `list` 行尾显示 `locked`，`remove` 报 `fatal: cannot remove a locked working tree, lock reason: usb` / `use 'remove -f -f' to override or unlock first`；元数据目录里多了 `locked` 文件，内容 `usb`。
- 一致（含"未跟踪也拒绝"，文档没细说）。

W8 prune（L74, L284）
- 实际：`rm -rf ../inspect` 后 `git worktree list` 行尾显示 `prunable`，`.git/worktrees/inspect` 仍在；`git worktree prune -v` 输出 `Removing worktrees/inspect: gitdir file points to non-existent location`，目录被清掉；全部 worktree 移除后 `.git/worktrees` 目录本身也消失。
- 一致。

W9 hotfix 完成后回到 feature-x（L263-268）
- 实际：移除 hotfix worktree 后，主仓库 `git status -s` 仍为 ` M src/bug.c`；`git log --oneline hotfix-123` 看到 `9358c95 z`、`36cedef fix`、`c122281 c1`；分支列表保留 hotfix-123（remove 不删分支）。
- 一致。

不一致汇总（文档 2）：W1 元数据目录名（实测路径最后一段，文档 L255 写分支名、L138/L153 写 hotfix）；W3 约束不是锁、非仅创建时、`-f` 可绕过；L61 命令在 feature-x 已被主 worktree 占用时失败；元数据文件比文档列的多。

---
---
# 两篇之间重复/相交的内容

- 同一套"操作层 → 函数逻辑层 → 底层原理层"模板、生活类比、端到端时间线、Q&A、人物卡（Linus、Junio 两篇都有，照片 URL 相同：checkout L326/L331，worktree L48/L239）。
- blob/tree/commit、内容寻址、对象不可变的叙述（checkout L81-83, L305；worktree L187-193）。
- "脏文件保护"与"同分支保护"都用"拒绝"来保护数据，但解释方式不同。
- 都把 Git 与操作系统概念类比：checkout 用 Linux VFS（L283-291），worktree 用线程模型（L210-223）。
- 两篇对 Linus 写 Git 用时说法不同：checkout L329 "两周"，worktree vmd "十天"。
- index 在两篇里的角色：checkout 里是扁平清单+stat cache（L109-117），worktree 里是"私有的暂存区"（L167）。
- Junio 在两篇的描述（"维护至今"/"15年如一日"）略有出入。
- vmd 只有而 md 没有的内容：checkout 的 `struct index_entry`、Shawn Pearce "2018 年离世"、"总共不到 20 毫秒"；worktree 的"Linus 十天"、"Rich Hickey 演讲 Are We There Yet"、HEAD/index/reflog 体积数字、"五个坑"（remove 主 worktree、rm -rf 后 prune、hooks 共享、submodule 历史 bug、同分支）、`worktree lock` 适合外置硬盘、"Git 2.5 引入"、"编译期检查"类比、"十五年如一日"。
