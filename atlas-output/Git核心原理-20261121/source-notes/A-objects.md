# A 组提取笔记：Git 对象存储两篇文档

说明
- 文档甲 = git-object-storage-deeparch.md（以下简称「存储篇」，574 行）
- 文档乙 = git-blob-commit-tree-objects-deeparch.md（以下简称「对象篇」，805 行）
- 行号都指 md 文件的行号；vmd 行号会单独标「vmd:」。
- 第 1-8、10 节只写文档里有的内容；第 9 节可以用我自己的知识；第 11 节是真实 git 上的重放。
- 重放环境：git version 2.54.0 (Apple Git-157)，macOS，空 HOME 配置（GIT_CONFIG_GLOBAL=/dev/null），默认分支名 master。重放目录 <临时目录>/git-scan/replay-A/（r1…r6b、b2、b6、b7 各一个临时仓库）。

两篇的关系（先说在前面）
- 两篇讲的是同一批东西：blob/tree/commit 三种对象、loose 对象怎么落盘、packfile 与 delta、SHA-1 内容寻址、快照 vs 差异、SHA-1 到 SHA-256、gc。重叠很大。
- 存储篇重点在 packfile / delta 配对 / gc；对象篇重点在增删改时对象怎么变、index 结构、rename 检测、DAG。

======================================================================
# 一、文档甲：存储篇 git-object-storage-deeparch.md
======================================================================

## A.1 这篇回答什么问题
答「改一个字符，Git 是不是把整个文件重存一遍；如果是，仓库为什么不爆」。给出的答案是两层：逻辑层用 commit→tree→blob 的 Merkle 树存完整快照，靠 SHA-1 去重、校验（L5）；存储层用 packfile 的 delta 压缩省空间，delta 配对只看内容相似度，不看版本语义（L5, L244-264）。结论句：「语义在上层、优化在底层」（L5）。

## A.2 目录树（标题与行号）
- L1-3 H1 Git 文件变更历史存储机制 深度架构分析
- L4-28 概览（L7-8 Linus 头像）
- L13-27 生活类比：用一个故事理解 Git 对象存储（手稿仓库）
- L32-73 架构全景图（ASCII Art）
- L77 三层剖析
  - L80-136 操作层
    - L84-104 git add：创建 blob 对象
    - L106-123 git commit：创建 tree + commit 对象
    - L125-136 git gc：触发 packfile 压缩
  - L141-298 函数逻辑层
    - L145-173 三种核心对象的数据结构
    - L175-193 COW 子树复用机制
    - L195-242 Packfile 打包算法（4 步）
    - L244-264 Delta 配对的关键设计：内容相似度优先
    - L266-298 历史版本读取流程（场景 A loose / 场景 B pack）
  - L306-407 底层原理层（L303-304 Junio 头像）
    - L310-327 为什么选择完整快照而非差异存储？
    - L329-347 SHA-1 内容寻址的系统价值（4 点）
    - L350-375 写入优化：追加式设计 vs 原地更新
    - L377-407 Delta 编码 vs Diff 算法
- L412 端到端场景时间线
  - L414-482 场景一：从 git add 到 git gc 的完整生命周期
  - L484-511 场景二：跨文件 delta 配对（重命名场景）
- L519-534 API 参考附录（表，L515-516 Shawn Pearce 头像）
- L539-563 常见问题 Q&A（Q1 L541, Q2 L544, Q3 L547, Q4 L550, Q5 L553, Q6 L556, Q7 L559, Q8 L562）
- L568-574 延伸阅读（5 条）

## A.3 概念清单（术语 | 文档定义 | 行号）
- 内容寻址的对象数据库 | 「Git 的本质是一个内容寻址的对象数据库，叠加了两层存储策略」 | L5
- 逻辑层 / 存储层 | 「逻辑层以 commit → tree → blob 的 Merkle 树结构保存完整快照」；「存储层通过 packfile 的 delta 压缩实现极致空间优化」 | L5
- blob | 「存完整内容，按内容寻址」（类比）；「blob 只存内容，不含文件名，文件名记录在 tree 对象中」 | L17, L103
- tree | 「目录本」「记录'《README》在 95 号格子……'」；body「多条记录，每条: <mode> <filename>\0 <20字节SHA-1>」 | L19, L158-161
- commit | 「收据」「这次提交的目录本是 cc 号，上一张收据是 dd 号」 | L21
- loose object | 单个文件的对象；路径 .git/objects/xx/yyyy，zlib 压缩（见 L96-98, L277-279, L427）。文档没有单独定义这个词，只在 L131、L319、L369 使用。
- SHA-1 header | 「header = "blob #{content.length}\0"；sha1 = SHA1(header + content)」 | L93-94
- COW 语义 | 「未修改的子树 ──► 哈希复用（COW 语义）」；「只有从被修改文件到根的路径上的 tree 需要重建，其余子树通过哈希指针直接复用。这与 Linux 的 fork() + COW 页表机制如出一辙」 | L47-48, L193
- packfile | 「.pack 文件: 所有对象（全量+delta）」；「.idx 文件: SHA-1 → offset 索引」 | L236-239
- delta 编码 | 「留最新版全文 + 一条'旧版和新版差这一个字'的便签」；「面向机器存储、字节级粒度、输出: 一系列 COPY/INSERT 指令」 | L23, L387-390
- pack.window | 「滑动窗口大小」默认 10 | L25, L212, L531
- pack.depth | 「delta 链最大深度」默认 50 | L25, L226, L530
- pack.windowMemory | 「窗口最大内存」默认 0（不限） | L532
- gc.auto | 「自动 gc 阈值」默认 6700（loose objects），设 0 禁用 | L131, L533
- gc.autoPackLimit | 「超过 50 个 pack 文件」触发 | L132
- core.bigFileThreshold | 「大文件阈值」默认 512MB，「超过此值不做 delta」 | L534
- 差异存储（SVN 模式） | 「每次 commit 写入量小；读取任意版本需要从基线累加所有 diff → O(n)；分支切换代价大」 | L313-316
- 完整快照（Git 模式） | 「任意版本 O(1) 可读（loose 阶段）；分支切换 = 切换 tree 指针，极快；对象不可变，天然适合并发和分布式；缺点: 写入时空间占用大」 | L318-322
- 前台追加 + 后台压缩 | 「Git 的写入路径: git add → 创建新 blob（追加）…不修改任何已有对象，纯追加」；「这种'前台追加 + 后台压缩'的模式是存储系统的经典范式」 | L353-366
- thin/其他：Git LFS | 「将大文件内容存到外部对象存储，Git 仓库里只存指针」 | L560
- SHAttered | 「SHA-1 的碰撞攻击已被证实（SHAttered, 2017）」 | L557

## A.4 机制流程
1. git add（L84-99）
   - L92-94：对文件完整内容算 SHA-1，header = "blob #{content.length}\0"，sha1 = SHA1(header + content)
   - L96-98：zlib 压缩后存入 .git/objects/；路径例 .git/objects/95/d09f2b10159347eece71399a7e2e907ea3df4f，前 2 位是目录、剩余 38 位是文件名
   - L102-104：每次 add 都创建全新 blob；blob 不含文件名；内容相同的文件哈希相同只存一份
2. git commit（L106-123）
   - L112-115：根据暂存区创建 tree，每行 <mode> <type> <sha1> <filename>
   - L117-122：创建 commit，字段 tree / parent（首次无）/ author / committer / message
3. gc 触发（L125-136）：自动条件是 loose 超 6700 个（gc.auto）或超 50 个 pack（gc.autoPackLimit）；手动 git gc / git repack；「隐式触发：git push / git fetch（传输时必须打包）」
4. COW 子树复用（L177-193）：改 src/App.java，新建 blob App.java'、tree src/'、tree root' 共 3 个，复用 README、main.java 两个 blob（L189-190）
5. Packfile 打包四步（L197-241）
   - Step1 排序：优先级 1 文件名（basename / 路径后缀），2 文件大小（降序），目的让相似对象相邻（L201-207）
   - Step2 滑动窗口（pack.window=10）：「对每个对象，在窗口内找到使 delta 最小的基对象，如果 delta 比全量小则采用 delta 存储」（L212-219）
   - Step3 链深度限制（pack.depth=50）：「如果 delta 链已达上限: → 强制存全量，开始新的链」「保证任意对象最多 50 次 delta 即可还原，读取性能 O(1) 常数级」（L225-232）
   - Step4 输出：.pack + .idx，删除已被打包的 loose objects（L236-240）
6. 读历史版本（L268-297）
   - 场景 A loose：commit→root tree→src tree→blob 哈希→读 .git/objects/xx/yyyy→zlib 解压；复杂度 O(目录深度)（L271-280）
   - 场景 B pack：同上定位 SHA-1；.idx 二分查找得 offset；读 .pack 该 offset；全量则解压返回；delta 则递归读基对象、依次应用 delta，最多 50 层；复杂度 O(delta_chain_depth)（L282-297）
7. 场景一时间线（L418-481）
   - T=1 add：读内容、算 header、算 sha1、zlib、写 loose blob；磁盘上有新旧两个 App.java blob（L421-431）
   - T=2 commit：建 tree src/、建 tree root（README 复用）、建 commit、更新 .git/refs/heads/main；「新增对象: 1 blob + 2 tree + 1 commit = 4 个 loose objects」（L433-452）
   - T=4 gc：收集、按文件名后缀+大小排序、窗口配对（App.java@v2 全量「最新版优先」，App.java@v1 delta 30 字节）、写 .pack+.idx、删 loose（L456-472）
   - T=5 checkout 旧 commit 读 v1：idx 二分、读条目发现是 delta、读基对象 v2、应用 delta（L474-481）
8. 场景二（L486-510）：utils/Helper.java（200 行）移到 common/Helper.java 并改 package 声明；新 blob 全量，旧 blob delta「基于 common/Helper.java」，「大小: ~50 bytes vs 原始 ~5KB」，「空间节省: 5KB → 50 bytes（99% 压缩率）」
9. Delta 指令（L392-406）：COPY(offset,length) / INSERT(data)，示例见 A.8

## A.5 数字和格式
- 对象头：blob「header: "blob <size>\0"」L152；tree「header: "tree <size>\0"」L157；commit「header: "commit <size>\0"」L164
- tree 条目：「<mode> <filename>\0 <20字节SHA-1>」L159；例「"100644 README.md\0<sha1_bytes>"」「"040000 src\0<sha1_bytes>"」L160-161
- tree 行（显示形式）：「<mode> <type> <sha1> <filename>」，例「040000 tree a1b2c3d4... src/」L113-115
- commit 字段：「author: Jin <jin@example.com> 1710000000 +0800」L120
- 路径：「.git/objects/95/d09f2b10159347eece71399a7e2e907ea3df4f」前 2 位 / 剩余 38 位 L97-98
- 引用文件：「.git/refs/heads/main」L450
- 哈希：SHA-1，20 字节（L159）；「寻址机制: SHA-1（迁移中 → SHA-256）」L70；压缩「单个对象 zlib / Packfile delta 编码」L71
- 阈值：gc.auto 6700（L131, L533）；autoPackLimit 50（L132）；pack.window 10；pack.depth 50；pack.windowMemory 0（L531-532）；core.bigFileThreshold 512MB（L534）
- 「--aggressive」：「更大的窗口（250）和更深的链（250）」L563
- 示例数值：App.java@v1 1020 bytes / @v2 1025 bytes / README 500 bytes（L461-463）；delta 30 bytes（L467）；Helper 200 行、~50 bytes vs ~5KB、99%（L487, L504, L510）
- delta 阈值：「内容相似度 > 99%」L254
- 「git 2.13」加入 SHA-1 碰撞检测 L557；配置名 extensions.objectFormat = sha256 L557
- 「100MB 的文件改 10 次就是 1GB」L560
- idx：「SHA → offset」，二分查找 L58-62, L285

## A.6 源码引用
- 没有贴任何源码片段，也没写版本号。
- L570：「Git 源码 — pack-objects.c: 打包算法的核心实现，find_deltas() 函数是 delta 配对的入口」（只写了文件名和函数名，没写路径 builtin/，没写版本）
- L572：「Documentation/gitformat-pack.txt，pack 文件的二进制格式定义」
- L93-94 的 header = "blob #{content.length}\0" 是 Ruby 风格的示意伪代码，不是源码。
- L396-404 的 COPY/INSERT 是示意写法，不是 git 源码里的格式。
- 所以：全篇无「声称来自真实源码」的代码，只有伪代码和命令输出示意。

## A.7 设计理由
- 为什么存快照不存差异（L310-327）：差异存储读版本 O(n)、分支切换代价大；快照 O(1)、分支切换 = 切指针、对象不可变利于并发和分布式；缺点是写入占空间，所以「存储层用 packfile 弥补空间劣势 → 兼得」
- 为什么 SHA-1 内容寻址（L329-347）：四点——天然去重（无需额外去重索引）、完整性校验（类比 ZFS Merkle 树校验、TCP checksum）、不可变性（「commit 链 = 区块链式的不可变历史」）、分布式友好（「无需中心化的 ID 分配器」）
- 为什么 delta 不绑定版本语义（L244-264，Q3 L547-548）：基对象可以是任意对象，不受同文件/同目录/同 commit 限制，「纯粹按内容相似度配对，与版本语义完全解耦」；对比「传统 VCS (SVN): helpers.java 是'新文件' → 完整存储」（L249-250）
- 为什么限制链深度 50（L225-232, Q5 L553-554）：保证读取开销有常数上限；pack.depth 增大「压缩率↑ 读取↓」（L530）
- 为什么最新版放全量（L554）：「最新版本存全量，访问最频繁的版本零解码成本」
- 为什么 Git 比 SVN 小（Q4 L550-551）：去重 + 跨文件 delta
- 前台追加后台压缩（L349-375）：类比 LSM Tree 的 compaction、InnoDB 的 purge、Kafka log compaction
- delta ≠ diff（L377-407）：delta 面向机器、字节级；diff 面向人、行级
- 大文件不适合（Q7 L559-560）：每次修改全量 blob；二进制 delta 效果差；方案 Git LFS
- aggressive 何时用（Q8 L562-563）：导入外部仓库后一次性优化；大量 rebase/filter-branch 后
- SHA-1 安全（Q6 L556-557）：SHAttered 2017；Git 2.13 起碰撞检测；迁移 SHA-256
- 历史/人物：Linus Torvalds「Git创始人/Linux之父」（L7）；Junio C Hamano「Git核心维护者（2005年至今）」（L303）；Shawn Pearce「Git Packfile优化核心贡献者/JGit创始人」（L515）。正文没有展开他们的故事，只在头像注释里。
- 被否掉的替代方案：SVN 式差异存储（L310-327）；没有提 Mercurial 的理由，只在 L574 建议「对比学习: Mercurial 的 revlog 格式（线性 delta 链）」。

## A.8 演示和实验（文档里的命令与输出）
- L86-98 git add：`echo "hello world" > README.md` → `git add README.md`；注释里声称对象路径 `.git/objects/95/d09f2b10159347eece71399a7e2e907ea3df4f`
- L108-122 git commit：`git commit -m "initial commit"`；注释列 tree 行 `100644 blob 95d09f2b... README.md`、`040000 tree a1b2c3d4... src/`
- L128-135 `git gc`、`git repack`
- L177-191 COW 图：commit-1 / commit-2，新对象 3 个，复用 2 个
- L396-406 delta 示例：基对象 "Hello World, this is Git"；目标 "Hello Git, this is Git v2"；Delta = COPY(0, 6) → "Hello "；INSERT("Git, ")；COPY(13, 12) → "this is Git"；INSERT(" v2")
- L418-481 场景一时间线（sha 为占位 e7f3a1 / bb1122 / cc3344 / dd5566）
- L486-510 场景二
- L523-534 附录表里的命令：git hash-object -w --stdin；git cat-file -t/-p/-s；git ls-tree -r --name-only；git verify-pack -v；git count-objects -v；git gc --aggressive；git repack -a -d
- vmd 里还有一段「验证命令」（vmd 约 L610-620）：`git cat-file -t HEAD` 输出 commit；`git cat-file -p HEAD`；`git ls-tree HEAD`；`git count-objects -v`；`git verify-pack -v .git/objects/pack/*.idx`。md 里只有附录表，没有这段连续的命令块。
- 全篇没有任何真实命令输出（都是注释里的示意）。

## A.9 存疑
1. L93-98 + 引用的哈希「95d09f2b...」：命令是 `echo "hello world" > README.md`，echo 会追加换行，真实 blob 哈希是 3b18e512dba79e4c8300dd08aeb37f8e728b8dad；95d09f2b10159347eece71399a7e2e907ea3df4f 是不带换行的 "hello world" 的哈希。| 确定有误（重放已验证）
2. L113-115「040000 tree a1b2c3d4... src/」：真实 `git ls-tree`/`cat-file -p` 输出没有 src 后面的斜杠；sha 与文件名之间是 TAB。| 确定有误（格式；重放已验证）
3. L160-161「"040000 src\0<sha1_bytes>"」：tree 对象原始字节里目录模式写成 40000（没有前导 0），040000 只是显示形式。| 确定有误（重放用 xxd 看到「40000 src」）
4. L563「更大的窗口（250）和更深的链（250）」：gc --aggressive 的窗口是 250，深度默认 50（gc.aggressiveDepth 默认 50）。vmd 也写 pack.depth = 250。| 确定有误（重放 GIT_TRACE 看到 --depth=50 --window=250，man git-gc 同）
5. L554、L467、L502-503、L222-232 的「最新版本存全量，旧版 delta」：重放里文件越改越大时确实是最新版全量（r5）；但文件越改越小时最早版是全量（r4），改包名只多 1 字节的重命名里旧版是全量、新版是 delta（r6）。「最新版优先」不是固定规则。| 确定有误（作为通则）；见第 11 节
6. L405「COPY(13, 12) → "this is Git"」：基对象 "Hello World, this is Git" 共 24 字符，"this is Git" 是 11 个字符、起点偏移 13；长度 12 会越界一字节。| 确定有误（算术）
7. L135「隐式触发：git push / git fetch（传输时必须打包）」：把「传输时生成 pack」和「gc 触发」混在一起。push 在传输时现生成临时 pack，不等于本地 gc；fetch 后会跑 gc --auto 是另一回事。| 需要核对
8. L201-207「按以下优先级排序: 1. 文件名 2. 文件大小（降序）」：我记得真实排序是先按对象类型，再按路径的名字哈希（取路径末尾若干字符），再按大小降序；「basename / 路径后缀」是近似。文档没有提类型和名字哈希。| 需要核对
9. L249-250、vmd 同：「传统 VCS (SVN): helpers.java 是'新文件' → 完整存储」：SVN 的 svn mv/copy 是廉价拷贝并保留历史，存储也是 delta；这句对 SVN 的描述有依据缺失。| 需要核对
10. L551「packfile 的跨文件 delta 配对比 SVN 的按文件线性 diff 能找到更多压缩机会」和 L550「Git 仓库通常比 SVN 仓库小」：没有数据支持。| 需要核对
11. L193「这与 Linux 的 fork() + COW 页表机制如出一辙」：只是类比，Git 的子树复用是不可变数据结构的结构共享，不涉及写时复制的拷贝动作。| 需要核对（措辞）
12. L367-374 表里「InnoDB: Buffer Pool → Purge+Merge」「Kafka: Append Log → Log Compaction」：类比比较松（InnoDB purge 清理旧版本，不是把写入合并成大文件；Kafka compaction 按 key 保留最新值，语义不同）。| 需要核对
13. L189 说新对象「3 个」，L452 说「1 blob + 2 tree + 1 commit = 4 个」：前者没算 commit，不算矛盾但读者会混。| 需要核对（措辞）
14. L463-467 sizes（1020/1025 bytes、delta 30 bytes）、L504（~50 bytes vs ~5KB）：都是编造的示意数字，没有标明是假设。| 需要核对（标注缺失）
15. L450「更新 .git/refs/heads/main」：本机默认分支是 master；取决于 init.defaultBranch。对象篇用 master，两篇不一致。| 需要核对（两篇之间不一致）
16. L572「Documentation/gitformat-pack.txt」：新版本 git 里文档后缀可能已改为 .adoc。| 需要核对
17. L570「pack-objects.c」：真实路径是 builtin/pack-objects.c。| 需要核对（不影响主旨）
18. L560、L132 无依据项：L132 的「超过 50 个 pack」和 L131 的 6700，我用 man git-config 验证了默认值（6700、50），属于正确；这里仅提醒文档未说明 gc.auto 是「大约」阈值。| 不算存疑
19. 头像注释 L303「Junio ... Git核心维护者（2005年至今）」「org=Google」等（vmd L330-335）：vmd 里还写 Junio「设计了pack.window和pack.depth的配置化调优机制」「主导了Packfile delta编码的持续优化」（vmd 独有），我没有依据，且与我所知不符（delta/窗口机制更多是 Linus、Nicolas Pitre 等人的工作）。| 需要核对（vmd 独有的说法）
20. vmd 独有：「Git存储模型灵感来自文件系统的inode设计」。无依据。| 需要核对
21. vmd 独有：「Linus ... 两周内创建Git」「因为BitKeeper许可证风波」：通行说法，但「两周」常见表述是第一版自托管约十天，需核对。| 需要核对

## A.10 没讲到的
- loose 对象的具体写盘细节（临时文件+rename、对象文件只读等）；对象内容怎么 zlib 压缩（压缩级别）
- tree 条目的排序规则（目录按名字加斜杠排序）
- tag 对象（只在 L524 附录的 cat-file 里出现 type 一词，实际没提 tag 对象）；annotated tag
- index / 暂存区（存储篇几乎没讲 index，「根据暂存区创建 tree」L112 一句话带过）
- refs、HEAD、reflog、可达性、prune、不可达对象保留 2 周（存储篇没讲 gc 怎么判断无引用）
- packfile 二进制格式细节：条目头的类型+变长大小编码、OFS_DELTA / REF_DELTA、idx 的 fanout/crc32/校验和、pack 校验和
- delta 指令的真实二进制格式（文档只给了示意性 COPY/INSERT）
- 为什么选 SHA-1（历史原因）、SHA-256 的兼容方案（互操作表）
- 多个 pack 的合并、cruft pack、multi-pack-index、bitmap、commit-graph
- 网络传输的 pack（thin pack、协议）
- 对象存储里「大对象」的实际处理（只有 core.bigFileThreshold 一行）
- 如何亲自动手验证（只有一张命令表，没有一步步实验）

## A.11 重放结果（存储篇）
git --version = git version 2.54.0 (Apple Git-157)

组 1 | git add 的 blob 路径与哈希（L86-99）
- 文档命令：echo "hello world" > README.md; git add README.md
- 文档声称：对象路径 .git/objects/95/d09f2b10159347eece71399a7e2e907ea3df4f
- 实际：git ls-files -s 得 `100644 3b18e512dba79e4c8300dd08aeb37f8e728b8dad 0	README.md`；find .git/objects -type f 得 .git/objects/3b/18e512dba79e4c8300dd08aeb37f8e728b8dad；`printf 'hello world' | git hash-object --stdin` 得 95d09f2b10159347eece71399a7e2e907ea3df4f；`printf 'hello world\n' | ...` 得 3b18e512...。zlib 解压对象得 `b'blob 12\x00hello world\n'`；cat-file -t = blob，-s = 12。
- 一致？不一致。95d09f2b... 对应不带换行的内容，文档命令（echo）产生的是 3b18e512...。其余（前 2 位目录 + 38 位文件名、header 格式、zlib）一致。

组 2 | commit 对象与 tree 对象格式（L106-123, L157-169）
- 声称：tree 行 <mode> <type> <sha1> <filename>；commit 有 tree/parent/author/committer；首次提交无 parent
- 实际：`git cat-file -p HEAD` 得 `tree 54630ee...` / `author T <t@e.x> 1795227044 +0800` / `committer ...` / 空行 / `initial commit`，没有 parent 行。`git ls-tree HEAD` 得 `100644 blob 3b18e512...<TAB>README.md`、`040000 tree a4cde3f5...<TAB>src`。xxd 看 tree 原始字节：`100644 README.md\0<20字节>100644 main.java\0<20字节>40000 src\0<20字节>`，tree 对象大小 104。.git/HEAD = `ref: refs/heads/master`，refs/heads/master 为 40 字符哈希+换行。
- 一致？commit 结构一致；tree 显示行里「src/」带斜杠不一致（真实是 src，哈希与文件名之间是 TAB）；原始字节里目录模式是 40000 不是 040000（见 A.9 第 2、3 条）。

组 3 | COW 子树复用与对象计数（L177-191, L452）
- 声称：改 src/App.java，新对象 blob + tree src + tree root；加 commit 共 4 个 loose
- 实际：改后 git add 只新增 1 个对象文件（blob f2e9b09d…）；commit 后总共新增 4 个对象文件。`git ls-tree -r HEAD` 与 HEAD~1 对比：README.md（3b18e512）、main.java（ba2906d0）两个 blob 哈希不变，src/App.java 从 0344fa09 变成 f2e9b09d。
- 一致？一致。

组 4 | git gc 后 loose 变 pack、delta 方向（L125-136, L195-241, L418-481）
- r4：同一文件三个版本（逐版略变短）+ README，git gc 前 13 个 loose（count: 13），gc 后 count: 0, in-pack: 13, packs: 1。.git/objects 下只剩 info、pack 目录；pack 目录有 .idx .pack .rev（.rev 文档没提），objects/info 下有 commit-graph（文档没提）。
- verify-pack -v 显示：最早版 3e9c7e49 blob 1990 字节为全量，另外两个版本 340628ec（37 字节）、3b350859（19 字节）都是 `chain length = 1`、基对象 = 最早版；`non delta: 11 objects, chain length = 1: 2 objects`。
- 声称「最新版存全量，旧版是 delta」（L467, L554）
- 一致？部分不一致。r4 里最早版（也是最大的）是全量，新版是 delta。
- r5：文件每次追加一行（越改越大）：最新版 5b3094b（2050）全量，其余三个旧版都是 7 字节 delta、基对象指向最新版，深度都是 1（不是链）。此时与文档一致。
- 结论：「最新版存全量」只在文件越改越大时成立；基对象选择受大小排序影响。

组 5 | 跨文件 delta（重命名，L244-264, L484-511）
- r6：utils/Helper.java（7769 字节）git mv 到 common/Helper.java，只改第一行 package（新版 7770 字节），commit 后 gc。`git diff -M --summary` 显示 `rename {utils => common}/Helper.java (99%)`。verify-pack：旧版 7dbe1f04（7769）全量、新版 61ef2e95（delta 23 字节、深度 1、基对象=旧版）。
- 声称：新版全量，旧版 delta（L502-503），delta ~50 bytes，99%
- 一致？delta 配对本身（跨路径、按内容）成立；方向与文档相反（这里旧版是全量）。delta 大小 23 字节 vs 文档示意 ~50 字节，数字本来就是示意，不比。
- r6b：utils.java 与 helpers.java（文件名不同、内容相同除类名）同一 commit，gc：2d780bf0（7748）全量，6f112e65 为 19 字节 delta。文件名不同也能配对，与文档「纯按内容相似度」一致。（但文档说排序依据文件名后缀，这个样例里两个文件名后缀都是 .java。）

组 6 | .pack / .idx 格式（L236-239, 对象篇 L486-504 相关）
- 实际：xxd 看 .pack 开头 `PACK 00000002 0000000d`（版本 2、13 个对象）；.idx 开头 `ff744f63 00000002`，fanout[255] = 13（等于对象总数）。pack 内条目类型位：偏移 388 类型 3(blob)、1398 与 1813 类型 6（OFS_DELTA）、141 类型 1(commit)。
- 文档声称：.idx 是「SHA → offset」二分查找（存储篇 L285）；对象篇另有 fanout[256]、OFS_DELTA。
- 一致？一致（存储篇本身没写这么细）。

组 7 | gc 参数与默认值（L131-132, L212, L226, L530-534, L563）
- 实际：man git-config / git-pack-objects 写明 pack.window 默认 10、pack.depth 默认 50（最大 4095）、pack.windowMemory 未设置或 0 为不限、gc.auto 默认 6700（设 0 禁用，还会禁用 autoPackLimit）、gc.autoPackLimit 默认 50、core.bigFileThreshold 默认 512 MiB，超过则「Stored deflated in packfiles, without attempting delta compression」。
- GIT_TRACE=1 git gc --aggressive 实际执行：`git repack -d -l -f --depth=50 --window=250 --cruft --cruft-expiration=2.weeks.ago`。man git-gc：gc.aggressiveDepth 默认 50、gc.aggressiveWindow 默认 250。
- 一致？除 aggressive 的深度（文档 250，实际 50）外一致。

组 8 | 附录里的命令能用（L523-529）
- 实际：git hash-object --stdin（见组 1）、git cat-file -t/-p/-s、git ls-tree -r、git verify-pack -v、git count-objects -v（输出 count/size/in-pack/packs/size-pack/prune-packable/garbage/size-garbage）、git gc、git repack 均可用，行为与附录描述一致。
- 一致？一致。

组 9 | Q&A SHA-1 相关（L556-557）
- 只核对了 git 版本语义：2.13 起带 SHA-1 碰撞检测、extensions.objectFormat = sha256：本机 git 2.54.0 无法回溯验证 2.13 这个版本号，只验证了配置名存在并未实测启用 sha256。| 不确定（未实测）

组 10 | git push/fetch 隐式触发 gc（L135）
- 未重放（需要远端）。| 不确定

存储篇重放小结的不一致项：组 1（echo 哈希）、组 2（src/ 斜杠、040000 原始字节）、组 4/5（最新版全量不是固定规则）、组 7（aggressive 深度 250）。

======================================================================
# 二、文档乙：对象篇 git-blob-commit-tree-objects-deeparch.md
======================================================================

## B.1 这篇回答什么问题
答「文件增、删、改时，Git 到底创建了哪些新对象、哪些旧对象还在」（L8-10）。核心结论：Git 底层是内容寻址的快照系统，blob/tree/commit 一旦创建不可变，「修改文件不是'改对象'，而是'创建新对象 + 重新组装引用链'」（L89）；改一个深层文件，从该文件到根的整条 tree 链路重建，兄弟节点零拷贝复用（L397-404）。

## B.2 目录树（标题与行号）
- L1 H1 Git Blob/Tree/Commit 三大对象在文件增删改时的行为与数据结构变化 深度架构分析
- L4-21 概览（L12-20 Linus、Junio 头像与介绍）
- L25-50 生活类比：快递仓库
- L55-87 架构全景图
- L93 三层剖析
  - L96-189 操作层
    - L98-163 三种对象的数据结构（blob L100, tree L116, commit L141, mode 表 L134-139）
    - L165-189 关键操作命令
  - L195-404 函数逻辑层
    - L197-253 对象创建的核心流程（git add 调用链 L199-210, git commit 调用链 L212-225, 流程图 L229-253）
    - L255-294 场景一：新增文件
    - L296-332 场景二：修改文件
    - L334-367 场景三：删除文件
    - L369-404 场景四：多级目录的 tree 级联更新
  - L410-614 底层原理层
    - L412-440 SHA-1 内容寻址的设计哲学（去重 L416, 完整性 L426, 不可变 L434）
    - L442-464 快照存储 vs 差异存储
    - L466-505 Packfile 压缩机制
    - L507-536 Index（暂存区）的数据结构
    - L538-558 对象存储格式与压缩
    - L560-587 对象引用图（DAG）的拓扑特性
    - L589-612 重命名检测：tree diff 的智慧
- L617-715 端到端场景时间线
  - L619-693 场景：从空仓库到三次操作的完整对象变化
  - L697-715 对象的生命周期状态
- L719-736 API 参考附录
- L741-794 常见问题 Q&A（Q1 L743, Q2 L747, Q3 L751, Q4 L755, Q5 L759, Q6 L763, Q7 L767, Q8 L784, Q9 L788, Q10 L792）
- L799-805 延伸阅读（5 条）

## B.3 概念清单
- 内容寻址的快照系统 | 「Git 的底层存储并不是'保存差异'，而是内容寻址的快照系统」 | L6
- blob | 「文件内容」；「纯内容，无元数据」；格式 `blob <size>\0<file-content>` | L6, L100-103
- tree | 「目录结构」；「目录的映射表」；「记录文件名到 blob 的映射，以及子目录到子 tree 的映射」 | L6, L116, L33
- commit | 「快照元数据」；比喻出库单：指向 root tree、parent commit、author/committer、message | L6, L35-40
- 不可变（immutable） | 「所有对象一旦创建就不可变」 | L89
- index / 暂存区 | 「.git/index 二进制文件，记录：文件路径 → blob SHA-1 的映射」；「充当工作区和对象数据库之间的桥梁」 | L63-64, L509
- refs | 「.git/refs/heads/ 分支指针；.git/refs/tags/ 标签指针；.git/HEAD 当前分支」 | L83-85
- mode | 100644 普通文件、100755 可执行、040000 子目录、120000 符号链接、160000 gitlink（子模块） | L135-139
- DAG | 「Git 的三大对象构成一个有向无环图（Directed Acyclic Graph）」 | L562
- tree 级联更新 | 「修改一个文件，会导致从该文件到根目录的整条 tree 链路全部重建，但同级的兄弟节点全部零拷贝复用」 | L404
- loose / packed / prunable / deleted | 对象生命周期四态 | L699-713
- packfile | 「.git/objects/pack/pack-<sha>.pack」「…idx（索引）」；内部有 delta | L464, L477-478
- fanout | 「fanout[256]: 按 SHA-1 首字节分桶」 | L501
- OFS_DELTA | 「object 2: type=OFS_DELTA, base=obj1」 | L491
- gc.pruneExpire | 「超过 gc.pruneExpire（默认2周）」 | L706, L757
- 重命名检测 | 「运行时启发式检测」；「SHA-1 不同但内容相似度 > 50% → 重命名+修改」 | L600, L608
- thin pack | 「服务端…动态打包一个 'thin pack'（只包含客户端缺少的对象）」 | L790

## B.4 机制流程
1. git add 调用链（L199-210）：git add <file> → sha1_file.c: index_fd() → 读文件 → header="blob <size>\0"+content → SHA1 → 写 .git/objects/<前2位>/<后38位>（zlib）；→ read-cache.c: add_file_to_index() → 更新 .git/index 的 path→sha1
2. git commit 调用链（L212-225）：git commit → builtin/commit.c: cmd_commit() → write_tree()（遍历 index，按目录结构递归构建 tree，每个目录一个 tree，根目录为 root tree）→ commit_tree()（组装 tree SHA + parent SHA + author + message，算 SHA-1 写入）→ 更新 .git/refs/heads/<branch>
3. 流程图（L229-253）：add：读文件→SHA1→blob→写 objects（zlib）→更新 index；commit：读 index→递归建 tree→组装 commit→更新 refs/heads
4. 场景一 新增 hello.txt（L257-294）：新建 blob_H、index 加条目；commit 时新建 tree_2（README 复用 blob_R）、新建 commit_B（parent=commit_A）；统计：新 blob 1、新 tree 1、新 commit 1
5. 场景二 修改 hello.txt（L296-332）：新 blob_H2、index 更新；新 tree_3、新 commit_C；旧 blob_H 仍存在（被 commit_B 的 tree_2 引用）
6. 场景三 删除（L334-367）：git rm 从工作区和 index 移除；commit 新建 tree_4（只剩 README）、commit_D；新 blob 0；旧 blob 全在；「只有 git gc 才会清理无引用的松散对象——且默认保留 2 周的宽限期」（L367）
7. 场景四 多级目录（L371-404）：改 src/main.c → 新 blob_M2 → 新 src_tree_2 → 新 root_tree_2；README、util.c 复用
8. Packfile 打包（L468-482）：T=0 扫描 loose；T=1 按类型分组；T=2 同类型按大小排序找相似；T=3 算 delta（二进制差异）；T=4 写 .pack；T=5 写 .idx；T=6 删已打包 loose。「delta 与版本历史无关…blob_A3 可能以 blob_A1（而非 blob_A2）作为 delta base」（L482）
9. git status 优化（L534-536）：只比对 stat 信息（时间戳、inode）；一致则跳过，不一致才读内容算 SHA-1
10. loose 对象落盘（L540-554）：路径 .git/objects/<前2位>/<后38位>；内容 zlib_deflate("<type> <size>\0<content>")；tree 里的 SHA-1 是 20 字节二进制
11. 重命名检测（L603-610）：1 找 tree_A 有而 tree_B 无的条目→候选删除；2 反向→候选新增；3 比较候选 blob SHA-1：相同 → 100% 重命名；不同但相似度 > 50% → 重命名+修改；4 剩余才是真正删除/新增
12. 完整时间线（L621-693）：git init → 三次提交（新增 README.md、新增 src/main.c、修改 src/main.c），对象总数 3 → 7 → 11
13. 生命周期（L699-713）：loose → packed（git gc / git push）→ prunable（所有引用断开且超过 gc.pruneExpire）→ deleted（git gc --prune）
14. git clone/fetch 传输（Q9 L790）：服务端按客户端已有对象动态打 thin pack，客户端解包或直接存 packfile
15. 切分支（Q10 L794）：读目标 commit 的 root tree；diff 当前 tree 与目标 tree；只更新有差异的文件

## B.5 数字和格式
- blob 格式：`blob <size>\0<file-content>`（L103）
- tree 格式：`tree <size>\0` 后每条 `<mode> <filename>\0<20-byte-sha1>`（L119-122）。图里每条各占一行；L552 的示例则是连在一起写。
- commit 格式：`commit <size>\0` + tree/parent/author（含 timezone）/committer/空行/message（L144-150）
- 示例 commit：`author Linus <linus@example.com> 1113690000 +0200`；`tree 4b825dc6...`（L157-159）
- mode：100644 / 100755 / 040000 / 120000 / 160000（L135-139）
- 松散对象：路径 `.git/objects/<SHA1前2位>/<SHA1后38位>`；内容 `zlib_deflate("<type> <size>\0<content>")`（L543-544）
- blob 示例：`"blob 13\0Hello, Git!\n"`；路径 `.git/objects/8a/b686eaf...`（L547-549）
- tree 示例：`"tree 74\0100644 hello.txt\0<20字节SHA1>40000 src\0<20字节SHA1>"`（L552）；「tree 中的 SHA-1 是二进制格式（20字节），不是40字符的十六进制」（L553）
- 「分成 256 个子目录」（L558）
- 去重示例：`"hello world" → SHA-1: 95d09f2b...`（L419-420）
- index：header「DIRC + version(2/3/4) + 条目数」；条目含 ctime, mtime, dev, ino, mode (100644/100755/120000), uid, gid, file_size, sha1 (20 bytes), flags (name_length, stage, ...), path (变长, NUL 结尾)；extensions（tree cache 等）；checksum 为整个 index 文件的 SHA-1（L513-531）
- pack：「pack header: PACK + version + count」；对象条目 type/size/data；OFS_DELTA；「.idx：fanout[256]、sha1_list、offset_list」（L486-504）
- 时间线里的 header：`SHA1("blob 14\0# My Project\n")`（L633）、`SHA1("blob 14\0int main(){}")`（L653）、`SHA1("blob 24\0int main(){return 0;}")`（L677）
- 对象总数：3（L647）→ 7（L671）→ 11（L691）
- 时间戳 T=0ms…T=64ms（L624-688）
- gc.pruneExpire 默认 2 周（L706, L757）；「Git 2.29+ 开始实验性支持」SHA-256（L786）；SHAttered 2017（L786）
- 重命名阈值：相似度「> 50%」（L608）
- 分支文件：「内容就是 40 个字符」（L794）
- 空 tree 哈希出现在示例 commit：`tree 4b825dc6...`（L157）

## B.6 源码引用
- 提到源码文件/函数（都没给版本号，都没贴代码）：
  - L206「sha1_file.c: index_fd()」
  - L208「read-cache.c: add_file_to_index()」
  - L216「builtin/commit.c: cmd_commit()」
  - L217「write_tree()」、L221「commit_tree()」（没写在哪个文件）
  - L802「Git 源码 sha1-file.c」（连字符；与 L206 的 sha1_file.c 下划线写法不一致）
  - L803「read-cache.c」、L804「pack-objects.c」
- L199-225 的调用链是缩进式伪代码，不是源码；是否真实对应某个版本，文档没说明。我从文档里无法判断（见 B.9）。
- L102-105, L118-123 等「格式图」是文档自己画的，不是源码摘录。

## B.7 设计理由
- 不可变对象（L89, L434-440）：「'修改'本质上是创建新对象。这让并发操作天然安全——没有竞态条件」
- 天然去重（L416-424）：相同内容同一 blob；tree 通过不同文件名指向同一 blob
- 完整性（L426-432）：「传输对象时只需重新计算 SHA-1 并比对」
- 快照 vs 差异（L442-464）：快照读版本 O(1)；分支切换只换指针；劣势是松散对象占空间；弥补是 gc 打包成 packfile、内部 delta
- 为什么 blob 不存文件名（L612, Q2 L749）：重命名检测完全基于内容；同一 blob 可被多个 tree 以不同名字引用，「恰好解决了文件复制和重命名的追踪问题」
- 为什么 index 存 ctime/mtime/ino（L534-536）：性能优化，git status 不必比对每个文件内容；大仓库也能秒级
- 为什么按前两位分目录（L556-558）：「文件系统优化。如果几万个对象放在一个目录下，readdir() 系统调用会很慢」
- 为什么要 index（Q6 L763-765）：精确控制下一次 commit 的内容，git add -p；缓存 stat 信息
- 为什么路径级联重建（Q5 L759-761）：「这种'路径级联'是不可变数据结构的必然代价」；好处「只需对比两个 commit 的 root tree SHA，就能 O(1) 判断整个项目有没有变化」
- 为什么分支切换快（Q10 L794）：分支只是指向 commit 的文本文件；未修改文件不碰
- 旧 blob 何时清理（Q4 L757）：无任何 commit/tag/branch/reflog 引用 + 超过 gc.pruneExpire + 执行 git gc --prune
- 历史/人物：Linus 2005 年创造 Git，初衷管理 Linux 内核，「两周内写出第一个版本」（L15）；Junio C Hamano 自 2005 年接任（L20）；Shawn Pearce「推动 Git SHA-256 迁移计划的核心贡献者之一」（L786）
- 被否掉的替代方案：SVN/CVS 式差异存储（L442-458）

## B.8 演示和实验
- L108-113 `git cat-file -p <blob-sha1>`；`git cat-file -t <blob-sha1>   # → blob`；`git cat-file -s <blob-sha1>   # → 字节数`
- L127-131 `git cat-file -p <tree-sha1>`，示例输出三行：`100644 blob a1b2c3d... README.md`、`040000 tree e5f6a7b... src/`、`100644 blob c8d9e0f... Makefile`
- L155-162 `git cat-file -p HEAD`，示例输出：tree 4b825dc6... / parent a1b2c3d4... / author Linus <linus@example.com> 1113690000 +0200 / committer Junio <junio@example.com> 1113700000 +0200 / 空行 / Initial implementation of git
- L168-189 命令序列：
  - echo "hello" > hello.txt; git add hello.txt; git commit -m "add hello"
  - echo "world" > hello.txt; git add hello.txt; git commit -m "modify"
  - git rm hello.txt; git commit -m "delete"
  - find .git/objects -type f | head -20
  - git cat-file -p HEAD → <tree-sha1> → <blob-sha1>
- L593-598 `git rm old.txt; git add new.txt` 与 git mv 等价
- L621-693 端到端时间线：git init；echo "# My Project" > README.md; git add; git commit -m "init"；mkdir src && echo "int main(){}" > src/main.c; git add src/main.c; git commit -m "add main.c"；echo "int main(){return 0;}" > src/main.c; git add; git commit -m "fix main.c"。对象总数声称 3→7→11。
- L771-777 Q7 验证：echo "same content" > file_a.txt; echo "same content" > file_b.txt; git add file_a.txt file_b.txt; git ls-files -s；声称「file_a.txt 和 file_b.txt 指向同一个 SHA-1」
- 没有真实输出，都是示意（哈希用 a1b2c3d 等占位）。
- vmd 独有：结尾建议「下次你执行 git commit 的时候，不妨跑一句 git cat-file -p HEAD」（vmd L774）；Q 部分几乎照搬 md。

## B.9 存疑
1. L547-549「blob 13\0Hello, Git!\n」+ 路径「8a/b686eaf...」：Hello, Git!\n 是 12 字节，哈希是 670a2455...；8ab686eaf... 其实是 "Hello, World!\n"（14 字节）的哈希。例子里内容、大小、哈希三者互不对应。| 确定有误（重放验证）
2. L633「SHA1("blob 14\0# My Project\n")」：# My Project\n 是 13 字节，不是 14。| 确定有误（重放验证）
3. L653「SHA1("blob 14\0int main(){}")」：内容 12 字节（echo 写入则 13 字节），不是 14。| 确定有误
4. L677「SHA1("blob 24\0int main(){return 0;}")」：内容 21 字节（echo 写入则 22 字节），不是 24。| 确定有误
5. L552「tree 74\0100644 hello.txt\0<20字节SHA1>40000 src\0<20字节SHA1>」：这两个条目的内容大小是 37+30 = 67，不是 74。（重放里 README.md+src 的 tree 也是 67。）| 确定有误
6. L129-131、L119-122：tree 显示行里「src/」带斜杠；真实 ls-tree/cat-file -p 没有斜杠，且 sha 与文件名之间是 TAB。L119-122 的格式图每条一行，真实原始字节里条目之间没有换行（L552 的写法才对）。| 确定有误（格式；重放验证）
7. L157「tree 4b825dc6...」且还带 parent：4b825dc6 是空 tree 的哈希；用于带 parent 的示例 commit 不合理（只是占位示意）。| 需要核对
8. L206「sha1_file.c」与 L802「sha1-file.c」两种写法；真实文件名是连字符的 sha1-file.c，较新版本已改名 object-file.c。| 需要核对（具体改名版本我不确定）
9. L199-225 调用链：cmd_commit() 下面直接挂 write_tree()、commit_tree()。我所知 commit_tree 在 commit.c；builtin/commit.c 里是 prepare_index 与 cache_tree_update 等，write_tree 不是它直接调用的同名函数。调用链是简化的。| 需要核对
10. L367「只有 git gc 才会清理无引用的松散对象——且默认保留 2 周」：新版 git 里 gc 会把过期前的不可达对象写进 cruft pack，而不是留作松散对象（重放 B5：gc 后不可达 blob 被放进带 .mtimes 的 pack，count: 0）。2 周这个数字是对的（man git-gc）。| 需要核对（措辞过时）
11. L757 Q4「(3) 执行了 git gc --prune」：gc 默认就会 prune，不需要额外指定 --prune；--prune=now 才是跳过宽限期。| 需要核对
12. L439「这让并发操作天然安全——没有竞态条件」：对象不可变确实避免对象内容冲突，但 refs 更新、index 锁等仍有竞态（git 靠 lock 文件处理）。夸大。| 需要核对
13. L786「Shawn Pearce 是推动 Git SHA-256 迁移计划的核心贡献者之一」（vmd L722 写「推动 Git 从 SHA-1 向 SHA-256 迁移的核心人物」）：我所知 SHA-256 过渡的主要推动与实现者是 brian m. carlson，过渡设计文档有 Jonathan Nieder 的贡献；Shawn Pearce 于 2018 年初去世，早于 SHA-256 实现。| 需要核对（倾向有误）
14. L15「他在短短两周内写出了 Git 的第一个版本」：通行说法，但不是严格事实（需看「第一个版本」指什么）。| 需要核对
15. L790 Q9「git clone…动态打包一个 'thin pack'」：初次 clone 客户端没有任何对象，thin pack（引用对方已有对象作 delta 基）主要用于 fetch/push。clone 通常是完整 pack。| 需要核对
16. L794 Q10「内容就是 40 个字符」：文件是 41 字节（含换行）；另外 gc 之后分支引用会被收进 packed-refs，refs/heads 下的文件会消失（重放 B3/B4：gc 后 refs/heads 目录下无文件，packed-refs 有一行）。「整个过程的瓶颈是磁盘 I/O」无依据。| 需要核对
17. L608「内容相似度 > 50%」：默认阈值 50%，重放 55% 被识别、40% 不被识别；边界（等于 50%）文档没说清。| 需要核对（边界）
18. L761、L745 Q1「实际上 Git 仓库通常比等价的 SVN 仓库更小」：无依据。| 需要核对
19. L482「blob_A3 可能以 blob_A1（而非 blob_A2）作为 delta base」：重放（r4、r5）里确实出现过多个版本都以同一个版本为基，不是链状，符合这个说法。| 不算存疑
20. L487-495 pack 图：只写 pack header 与对象条目，没有 pack 末尾校验和；idx 图没有 crc32 和 pack/idx 校验和。省略，不算错。| 不算存疑
21. L2 两篇之间不一致：存储篇 L450 写 main，本篇 L567/L645 写 master；存储篇说「最新版存全量」（L554）而本篇没有这条。| 需要核对（两篇不一致）
22. L12、L17 头像与「org=Google」等：Junio 在 Google 的说法是对的；文档里没给来源。| 不算存疑
23. L134-139 mode 表：160000 gitlink 与重放一致（update-index --cacheinfo 160000 后 ls-tree 显示 `160000 commit`），文档里只写 gitlink（子模块），没写 ls-tree 里类型显示为 commit。| 不算存疑
24. L703-715 生命周期图：「已删除 ← git gc --prune」；「即使你 git rm 了…只要有 reflog 引用」：reflog 的默认过期（90 天/30 天）文档没提；「通常存活数周甚至更久」是模糊说法。| 需要核对（不精确）
25. L539-ref 仓库头 `git init` 之后「T=2ms HEAD → refs/heads/master」：与本机默认一致，但取决于 init.defaultBranch。| 需要核对（小）
26. L536 / Q6 L765 的「秒级」类断言：没有依据。| 需要核对（小）
27. L587「git gc 的本质就是'从所有 refs 出发做可达性遍历，不可达的对象标记为垃圾'」：gc 同时做 repack、prune、reflog expire、pack-refs、commit-graph 等；只讲 prune 一面。| 需要核对（不完整）

## B.10 没讲到的
- tag 对象（annotated tag）与其格式（API 表 L725 里只出现「blob/tree/commit/tag」）
- tree 条目的排序规则；空目录不能被 Git 存的原因
- 对象头里为什么写 size、为什么有 \0（只给了格式没给理由）
- 怎么用 git hash-object / commit-tree / write-tree / update-index 手工造一个 commit（API 表里列了命令，没有实操流程）
- merge commit 对对象创建的影响（DAG 一节只提「合并点」L585）
- rebase/amend 创建的新对象和 reflog 的关系
- refs 的 packed-refs、HEAD 的 detached 状态
- reflog 的机制（L715 只提救回数据）
- index 的 stage 号、冲突时 index 里的 1/2/3 stage
- 大文件与 loose/pack 的取舍；pack 条目格式的变长头编码；REF_DELTA
- 为什么用 SHA-1 而不是别的哈希（历史原因）
- 浅克隆、部分克隆
- 文件系统换行/权限变化对对象的影响（autocrlf、filemode）

## B.11 重放结果（对象篇）
git --version = git version 2.54.0 (Apple Git-157)

组 1 | 对象格式、blob 头大小（L100-103, L547-549, L633-677）
- 实际 `printf ... | git hash-object --stdin` 与 wc -c：
  - 'Hello, Git!\n'：12 字节，670a245535fe6316eb2316c1103b1a88bb519334
  - 'Hello, World!\n'：14 字节，8ab686eafeb1f44702738c8b0f24f2567c36da6d（即文档里的 8a/b686eaf）
  - '# My Project\n'：13 字节，a2beefd59223ea16000788d77e62f96bdaf23c7c
  - 'int main(){}'：12 字节（带换行 13），dbbd85ec… / 979a1cd7…
  - 'int main(){return 0;}'：21 字节（带换行 22）
- 文档声称 13 / 14 / 14 / 24。
- 一致？不一致（B.9 第 1-4 条）。blob 格式 `blob <size>\0<content>` 本身一致（zlib 解压得 `blob 12\0hello world\n`）。

组 2 | 空仓库与三次提交的对象数（L621-693）
- 实际：git init 后 `.git/HEAD` = `ref: refs/heads/master`；find .git/objects 只有目录 pack、info，没有文件（0 个对象文件）。第一次提交后 `count-objects` 为 3 objects；第二次提交后对象文件 7 个；第三次后 11 个。
- 文档声称 3 → 7 → 11。
- 一致？一致。

组 3 | tree 内容、大小（L552）
- 实际：根 tree（README.md + src）`git cat-file -s` = 67；src 子 tree = 34；`git cat-file -p 'HEAD^{tree}'`：`100644 blob a2beefd5…<TAB>README.md`、`040000 tree 82c71cc0…<TAB>src`。
- 文档声称 tree 74，显示形式 `040000 tree e5f6a7b... src/`。
- 一致？不一致（大小 67 ≠ 74；src/ 斜杠；TAB）。

组 4 | 增、改、删后旧 blob 还在；gc 后仍在（L296-367, L755-757）
- 实际：新增 hello.txt（hello）、改成 world、git rm 后再提交。`git cat-file -p 'HEAD^{tree}'` 只剩 README.md 与 src，没有 hello.txt；旧 blob（hello 和 world 的）git cat-file -t 仍为 blob；git gc 之后依然为 blob（它们仍被历史 commit 引用）。gc 后 count: 0、in-pack: 18、packs: 1。
- 一致？一致。

组 5 | add 之后 commit 之前 blob 已在库里（Q3 L751-753）
- 实际：r1 里 `git add README.md` 后马上 find .git/objects -type f 得 .git/objects/3b/18e512…，此时没有任何 commit。
- 一致？一致。

组 6 | 同内容两文件、mode、index（L134-139, L507-532, L767-779）
- 实际：file_a.txt、file_b.txt 内容相同，`git ls-files -s` 两行哈希同为 01e6138faef088714355b81759a88101ce07a1a3；5 个条目只有 4 个唯一 blob。链接文件 mode 120000，可执行 100755，普通 100644；用 update-index --cacheinfo 160000 建 gitlink，ls-tree 显示 `160000 commit 111…<TAB>sub`。
- .git/index：开头 `44495243 00000002 00000005`（DIRC、版本 2、5 个条目）；末尾 20 字节等于前面内容的 SHA-1（python 验证 checksum ok）；`git update-index --index-version 4` 后开头版本字段变成 00000004。
- 一致？一致（文档没说 ls-tree 里 160000 显示为 commit）。

组 7 | 重命名检测与阈值（L589-612）
- 实际：4 个相同内容的文件分别 mv：100% 相同改名 → `rename old1.txt => new1.txt (100%)`；改动后相似度 70% → `rename ... (70%)`；55% → `(55%)`；40% → 被显示为 create + delete。`git diff --cached --name-status -M50%` 得 R100 / R070 / R055 / A / D。提交后 `git log --follow --oneline new2.txt` 能追到前一个提交。git diff --stat 默认就会显示 `{utils => common}/Helper.java`（r6）。
- 文档声称：SHA 相同 → 100% 重命名；不同但相似度 > 50% → 重命名+修改；git log --follow 与 git diff --stat 能识别。
- 一致？一致（边界等于 50% 我没测）。

组 8 | 松散对象路径与 pack（L538-558, L466-505）
- 实际：路径 .git/objects/3b/18e512…（2 位 + 38 位）；zlib 解压内容符合 `<type> <size>\0<content>`；tree 里的 SHA-1 是 20 字节二进制（xxd 可见）。gc 之后 loose 目录只剩 info、pack；pack 里有 .idx、.pack、.rev，objects/info 有 commit-graph。.pack 以 `PACK` 开头 + 版本 2 + 对象数；.idx 以 ff744f63 + 版本 2 开头，fanout[255] = 对象总数；pack 内条目类型位 6 = OFS_DELTA。
- 一致？一致（文档没提 .rev / commit-graph / idx 的 crc 等）。

组 9 | 生命周期：不可达对象何时清理（L697-715, Q4）
- 实际：用 `git hash-object -w` 写一个没人引用的 blob（fsck --unreachable --no-reflogs 列出它）；`git gc` 后它还在（git cat-file -t 得 blob），但已经不在 loose 目录，而在带 .mtimes 的 cruft pack 中（packs: 2）；`git gc --prune=now` 后 `git cat-file -t` 报 `fatal: git cat-file: could not get object info`，count 回到 0。
- 文档声称：无引用 + 超过 gc.pruneExpire（2 周）+ gc --prune → 清理；gc 默认保留。
- 一致？基本一致（宽限期内保留、--prune=now 立即删）；存储形态是 cruft pack 而不是「松散对象」，文档没提。

组 10 | merge commit、branch 文件、gc 后的 refs（L570-587, L794）
- 实际：git merge 之后 `git cat-file -p HEAD` 有两行 parent；.git/refs/heads/master 大小 41 字节（40 字符 + 换行）；gc 之后 refs/heads 下无文件，packed-refs 含 `95bc9262… refs/heads/master`。
- 一致？merge 两 parent 一致；「40 个字符」差一个换行；gc 后分支不再是单独的文本文件（Q10 的说法在 gc 后不成立）。

对象篇重放不一致项：组 1（blob 头大小 13/14/14/24 与示例哈希）、组 3（tree 74 与 src/ 斜杠）、组 9（cruft pack，措辞过时）、组 10（41 字节、gc 后 packed-refs）。

======================================================================
# 三、两篇之间重复的内容
======================================================================
- 三种对象 blob/tree/commit 的格式与职责（存储篇 L145-173；对象篇 L98-163）
- git add / git commit 各创建什么（存储篇 L84-123；对象篇 L199-225, Q3 L751）
- loose 对象路径「前 2 位 + 后 38 位」、zlib（存储篇 L96-98；对象篇 L543）
- 快照 vs 差异：O(1) vs O(n)、分支切换（存储篇 L310-327；对象篇 L442-464）
- 去重 / 完整性 / 不可变性（存储篇 L329-347；对象篇 L412-440）
- packfile 里 delta 与版本语义无关（存储篇 L244-264, Q3；对象篇 L482）
- gc 把 loose 打成 pack、.pack/.idx（存储篇 L195-241；对象篇 L466-505）
- 路径级联 / COW 子树复用（存储篇 L175-193；对象篇 L369-404）
- SHA-1 → SHA-256 与 SHAttered（存储篇 Q6 L556；对象篇 Q8 L784）
- Linus / Junio / Shawn Pearce 头像与介绍；生活类比（手稿仓库 vs 快递仓库）
- 各自的 API 附录表几乎同样的命令集（hash-object、cat-file、ls-tree、verify-pack、count-objects、gc）
- 两篇独有：存储篇有 delta 指令示例、gc 参数表（window/depth/windowMemory/gc.auto/bigFileThreshold）、aggressive、LFS、LSM 类比；对象篇有增/删/改/多级目录四个场景、index 结构、DAG、rename 检测、对象生命周期、clone/切分支 Q&A。

======================================================================
# 四、vmd 里有、md 里没有的内容（快速过了一遍）
======================================================================
存储篇 vmd（git-object-storage-video-script.vmd）
- Linus 条目：「2005年因不满BitKeeper许可变更，两周内创建Git」「Git存储模型灵感来自文件系统的inode设计」（vmd L21-23）；旁白里 Linus 的话「先保证正确性和简洁性，空间的问题交给底层去优化」（vmd L26）。md 无。
- Junio 条目：「2005年从Linus手中接过Git维护权，至今已维护近20年」「主导了Packfile delta编码的持续优化」「设计了pack.window和pack.depth的配置化调优机制」（vmd L333-335）。md 只写「Git核心维护者（2005年至今）」。
- SHA-256 迁移一页：「160位哈希，40个十六进制字符」「256位哈希，64个十六进制字符」「对象寻址从四十个字符变成六十四个字符」（vmd L548-559）。md 没写位数。
- idx 的 fanout：「按 SHA 的第一个字节分成两百五十六个桶，查找时先定位桶再二分」（vmd 约 L540）。md 存储篇没有 fanout。
- 大文件边界页、gc aggressive 页（window=250, depth=250，「耗时：分钟到小时级」，「从SVN导入大仓库后的一次性优化」）与 md Q7/Q8 大体一致，但 vmd 多了「分钟到小时级」「从 SVN 导入」；md 写的是「导入了外部仓库后」。
- 「验证命令」一页（git cat-file -t HEAD / -p HEAD / ls-tree HEAD / count-objects -v / verify-pack -v）。
- 「delta 只有几字节（类名差异）」「空间节省率百分之九十九」「相似度超过百分之九十九」。

对象篇 vmd（git-blob-commit-tree-objects-video-script.vmd）
- Shawn Pearce 单独一节「Shawn Pearce 与 SHA-256」：「JGit（Java 版 Git）的创建者」「Gerrit 代码审查工具的创建者」「推动 Git 从 SHA-1 向 SHA-256 迁移的核心人物」（vmd L715-727）。md 只有「Shawn Pearce 是推动 Git SHA-256 迁移计划的核心贡献者之一」。
- Junio「二十年如一日守护 Git 代码质量」「如果说 Linus 是 Git 的父亲，那 Junio C Hamano 就是把这个孩子养大的人」（vmd L50, L53）。
- 结尾口播：「欢迎一键三连，我们下期见」（vmd L774）和建议跑 git cat-file -p HEAD。
- 其余（快照 vs 差异、rename 检测、Q3-Q6）与 md 一致，只是缩写。

两篇 desc.txt：
- 存储篇：7 个要点，含「动手验证：git cat-file/ls-tree/verify-pack 实操命令」「SHA-1 内容寻址的四重系统价值」。
- 对象篇：7 个要点，含「Index 暂存区的二进制结构与 git status 的性能优化秘密」。
- 两个简介和 md 范围一致，没有额外事实。

======================================================================
# 五、重放总汇（不一致）
======================================================================
存储篇：
1. echo "hello world" 的 blob 哈希：文档 95d09f2b…，实际 3b18e512…（95d09f2b 是不带换行的内容）
2. tree 显示行 src/ 斜杠、TAB；原始 tree 里目录 mode 是 40000
3. 「最新版本存全量」不是固定规则（r4、r6 里旧版是全量；r5 里最新版是全量）
4. gc --aggressive 深度：文档 250，实际 50（窗口 250）
对象篇：
5. blob 头大小 13/14/14/24 全部对不上内容；「Hello, Git!」例子的哈希其实是 "Hello, World!\n" 的
6. tree 74 实际 67
7. 不可达对象 gc 后进 cruft pack，不是留作 loose；refs 在 gc 后进 packed-refs；分支文件 41 字节
