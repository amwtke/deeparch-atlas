# B 组提取笔记：Git 分支 / 对象存储（三篇文档）

文档缩写（行号均指各自 md 文件的行号）：
- D1 = zh/git-branch-tree-commit-blob/git-branch-tree-commit-blob-deeparch.md（495 行）
- D2 = zh/git-internals-storage-and-branches/git-internals-storage-and-branches-deeparch.md（524 行）
- D3 = en/git-internals-storage-and-branches/git-internals-storage-and-branches-deeparch.md（942 行）
- vmd 行号用 "D1-vmd / D2-vmd / D3-vmd" 标注（只记 md 里没有的内容）。

重放环境：`git version 2.54.0 (Apple Git-157)`，macOS。重放目录 `.../scratchpad/git-scan/replay-B/`（脚本 r1.sh / r2.sh / r3.sh，临时仓库在 d1 d2 d3 下）。用 `GIT_CONFIG_GLOBAL=/dev/null` 隔离用户配置。

## 0. 先回答：D3 是 D2 的翻译吗？

结论：D3 是 D2 的英文版并大幅扩写，不是纯翻译，也不是内容无关的另一篇。
- 证据一（同源）：开头 5 个类比段（blob=包裹、tree=货架清单、commit=出库单、branch=贴纸、HEAD=手/手指）、架构图、三棵树图、blob 四步存储代码（D2 125-144 / D3 152-171）、tree 示例、commit 示例（同一个 `d8329fc1...`、同一个 Linus/Junio 样例，D2 193-200 / D3 295-302）、delta 示例、Q&A、Linus/Junio/Scott 三张人物卡，章节顺序基本一一对应，句子几乎逐句对译。
- 证据二（不是逐字翻译）：D3 多了约 420 行（942 vs 524，且 D3 每行信息量不低），数字和细节有改动（见下表「同一处写法不同」）。
- 脚本 desc 也印证：zh desc 列 7 点，en desc 列 10 点，多出 index/三棵树、结构共享、端到端 25ms、从零建 commit 等。

### D3 比 D2 多出来的内容（带 D3 行号）

1. 三棵树「各阶段状态」演示：初始/编辑后/add 后/commit 后四行表格（D3 122-140）。D2 只有三棵树箭头图。
2. 三棵树图里 Index→Working Dir 的命令写作 `git restore`（D3 106-108）；D2 写 `git checkout`（D2 101）。
3. 说明 index 是「a proposed next commit」（D3 111）。
4. 验证命令多了 `hash-object -w`、`cat-file -t`、`cat-file -s`（D3 179-190）；D2 只有 hash-object 不带 -w + cat-file -p（D2 149-153）。
5. 内容寻址流程图（file.txt → "blob 12\0"+content → SHA-1 → 目录/文件名）（D3 216-233）。
6. tree 示例多了 120000 符号链接一行（D3 247）；新增 mode 列表，含 160000 gitlink（子模块）（D3 250-255）。D2 没有 mode 列表。
7. 递归 tree 图多了 `tests/` 子目录（D3 269-270）。
8. 结构共享 BEFORE/AFTER 对照图 + 「Five objects ... three new objects」的说明（D3 277-288）。D2 只有一段文字（D2 188）。
9. committer 与 author 可以不同，举例 cherry-pick、rebase（D3 308）。
10. checkout 流程 6 步，多了「Compare current index with target tree」「diff of files to update」（D3 365-384）；D2 是 5 步（D2 257-264）。
11. 「Branch operations visualized」四格图：git branch / checkout / 在 feature 上提交（D3 386-408）。D2 无。
12. loose 对象何时被打包：「Periodically (or when you run git gc, or during git push/git fetch)」（D3 435）。D2 只说 `git gc`。
13. delta 只有两种指令 copy/insert、没有 delete 指令（D3 471-475）。
14. 打包算法第 3 步补充「delta 比完整对象大就存为非 delta base」（D3 490-493）。
15. Pack index（.idx）结构：fanout 表 256×4 字节、SHA-1 表、CRC32 表、offset 表（>2GB 用 8 字节）、两个 checksum；fanout 做二分查找，O(log n)（D3 499-521）。D2 只提到「生成 .idx 索引」。
16. 整节「The Index (Staging Area) -- Binary Gatekeeper」：`DIRC` 头、版本 2 或 3、条目字段（ctime/mtime/dev/ino/mode/uid/gid/size/SHA-1/flags/name/padding）、扩展 TREE/REUC、尾部 SHA-1 校验（D3 523-557）；stat cache 解释（D3 559）；`git ls-files --stage` 输出与 stage 号 0/1/2/3（D3 561-572）。D2 完全没有。
17. reflog 示例由 3 行变 4 行（D3 598-603）；新增「reset 误操作后用 reflog 恢复」完整例子（D3 607-614）。
18. 三路合并：base 多一行 line 4（D3 619-650）；决策规则由列表改为 5 行表格，新增 A/B/B「双方做了同样修改」一行（D3 654-659）；新增 LCA 求 merge base（D3 662-673）；新增 merge commit 结构图（D3 675-688）。
19. 整节「Rebase vs. Merge」图示（D3 690-708）。D2 只有 DAG 小图。
20. 端到端：时间标注 T=0/15/25ms（D2 是 0/50/55ms）；多出 `.git/index.lock`、`.lock` + rename 原子写、HEAD reflog 单独追加、对象总数「1 blob + 2 trees + 1 commit = 4」（D3 712-774）。D2 只有笼统步骤且不数对象（D2 408-450）。
21. 新增「分支切换时间线」`git checkout feature`（D3 776-796）。
22. API 附录多 4 行：`cat-file -s`（D3 809）、`ls-files --stage`（811）、`fsck`（820）、`reflog`（821）。
23. 新增「Useful Inspection Recipes」：从零手建 commit 的完整命令、`verify-pack -v | head`、`count-objects -vH`、找最大对象的 rev-list/cat-file --batch-check 管道（D3 854-882）。
24. 对象格式速查里 commit/tag 逐行展开，并给 tree entry 示例 `"100644 README.md\0" + 20 raw bytes`（D3 825-852）。
25. Q2 SHA-1：多了「Git 2.13+ ... rejects known attack patterns」「Git 2.29+ ... experimental」「full backward compatibility planned」三条（D3 900-903）。
26. Q4 stash 展开为「两个或三个 commit」：index commit（parent=HEAD）、工作区 commit（两个 parent）、`--include-untracked` 的第三个 commit；`.git/refs/stash`（D3 909-916）。D2 Q5 只说两个 commit（D2 509）。
27. Q5 rebase 补充：「rebasing published/shared commits is dangerous」（D3 920）。
28. 新增 Q6「Git 怎样找 merge base」：双向回溯、criss-cross 时递归合并 LCA 得到 virtual merge base（D3 922-924）。
29. Q1 多了「200 个 commit 里未改的 LICENSE 只有一个 blob」（D3 892）。
30. 延伸阅读多 3 条：Git from the Bottom Up、Linus 2007 Google Tech Talk、Julia Evans「How Git Works」（D3 939-941）。
31. Linus 人物卡写明「April 2005」（D3 410）；Junio 写「nearly two decades」（D3 616）；Scott 写「co-founded GitHub」（D3 928）。D2 对应处无月份/年数（D2 266、361、513）。

### 同一处写法不同（D2 vs D3）

- 默认分支名：D2 全用 `master`，D3 全用 `main`。
- 100K 行文件被引用次数：D2「100 个 commit」（D2 158）；D3「500 commits」（D3 203）。
- delta 指令示例：D2 `insert 15 bytes`、`copy 4111, 1044465`、"new line content\n"（D2 312-318）；D3 `insert 23`、`copy 4119, 1044457`、"modified line content\n"（D3 463-467）。
- loose 存储合计：D2「2 × 1MB = 2MB（压缩后约 0.6MB）」（D2 296）；D3「Total: ~600 KB」（D3 445）。
- 端到端 commit 里的 reflog 步骤：D2 只写 logs/refs/heads/master（D2 446-447）；D3 同时写 logs/refs/heads/main 与 logs/HEAD（D3 763-770）。
- 提交示例作者行：D2 `author 从 git config 读取`（D2 438）；D3 给了具体 `Dev Name <dev@example.com> 1711843200 +0000`（D3 751）。
- D2 的 Q4 把 rebase 与 merge 放一起（D2 503-505）；D3 的 rebase 在 Q5（D3 918-920），没有单独的 merge 问答。
- D3 没有的：未发现 D2 有而 D3 缺失的实质内容。

---

# 第一部分：D1《Git 分支与 Tree/Commit/Blob 存储的关系》

## D1-1 这篇回答什么问题

回答「分支、tree、commit、blob 四者怎么关系」：Git 是内容寻址的对象数据库，commit 往里写 blob/tree/commit 三种对象，分支只是 41 字节文本文件，里面写一个 commit 的 SHA-1（L5）。借此解释分支创建为什么瞬间完成、相同内容为什么只存一份、rebase 与 merge 为什么本质不同（L7）。篇幅分「操作层/函数逻辑层/底层原理层」三层，外加端到端 commit 时间线、plumbing 命令表、7 个 Q&A。

## D1-2 目录树（行号范围）

- L1 标题：Git 分支与 Tree/Commit/Blob 存储的关系 — 深度架构分析
  - L3-12 概览（含 Linus 人物卡 L11-12）
  - L16-32 生活类比：快递仓库
  - L36-76 架构全景图（.git 目录 + 引用关系 ASCII 图）
  - L80-383 三层剖析
    - L82-150 操作层
      - L86-94 1. 创建分支的真相
      - L96-104 2. 切换分支的本质
      - L106-115 3. 提交的本质
      - L117-141 4. 查看对象的底层命令
      - L143-150 5. 暂存区（Index）的角色
    - L154-293 函数逻辑层
      - L158-180 1. 内容寻址存储
      - L182-225 2. 四种对象的数据结构
      - L227-248 3. Tree 的递归结构
      - L250-268 4. Commit 链与 DAG
      - L270-290 5. 分支的存储细节（Junio 人物卡 L292-293）
    - L297-384 底层原理层
      - L301-321 1. 快照 vs 差异
      - L323-340 2. SHA-1 哈希的安全性讨论
      - L342-351 3. 分支轻量化的设计哲学
      - L353-366 4. 不可变性与垃圾回收
      - L368-381 5. 对象共享与分支间复用（Scott 人物卡 L383-384）
  - L388-426 端到端场景时间线：一次 commit 的完整旅程
  - L430-449 API 参考附录：底层命令表
  - L453-483 常见问题 Q&A（Q1 L457、Q2 L461、Q3 L465、Q4 L469、Q5 L473、Q6 L477、Q7 L481）
  - L487-494 延伸阅读

## D1-3 概念清单

| 术语 | 文档定义（原句） | 行号 |
|---|---|---|
| Git | 「它是一个**内容寻址的对象数据库**」；commit 是「往一个键值仓库里塞入三种对象」 | 5 |
| blob | 「文件内容」；「只存内容，不存文件名」；格式 `"blob" SP <size> NUL <content>` | 5, 22, 186-190 |
| tree | 「目录结构」；「它把文件名和 blob 关联起来，子目录用嵌套的 tree 表示」；「一个 tree 对象对应一个目录」 | 5, 24, 229 |
| commit | 「快照指针」；出库单：author、timestamp、tree 指针、parent 指针 | 5, 26 |
| branch | 「一个 41 字节的文本文件，里面写着一个 commit 的 SHA-1 哈希」；「只是一个指向某张出库单的指针」 | 5, 28 |
| HEAD | 「指向当前分支的指针」；正常 `ref: refs/heads/main`，detached 时直接写 commit SHA-1 | 30, 278-281 |
| 暂存区 / index | 「`.git/index` 文件，它是一个**扁平化的 tree**——记录了当前"准备提交"的所有文件路径及其 blob SHA-1」 | 145 |
| 内容寻址 | 「对象的地址由内容决定」 | 160 |
| SHA-1 公式 | `SHA-1 = hash(对象类型 + 空格 + 内容长度 + \0 + 内容)` | 163 |
| 去重 | 「相同内容 → 相同 SHA-1 → 只存一份（自动去重）」 | 178 |
| 不可变 | 「对象一旦写入就不可变（immutable）」 | 180, 355 |
| tag 对象（附注标签） | 格式：object / type commit / tag / tagger / message | 214-223 |
| DAG | 「Commit 通过 parent 指针形成一个有向无环图（DAG）」；parent 指针从新到旧 | 252, 268 |
| merge commit | 「2+ 个 parent」；「唯一区别是 parent 数量」 | 212, 475 |
| packed-refs | 「当 refs 太多时，Git 将它们打包到 .git/packed-refs」 | 283-288 |
| 快照 vs 差异 | 「Git 反其道而行——每个 commit 存储的是**完整快照**」 | 303 |
| Packfile | 「`git gc` 会把松散对象打包成 `.pack` 文件，内部使用 delta 压缩——但这是**存储优化**，不影响对象模型语义」 | 321 |
| 悬空对象 | 「旧对象 abc123 仍然存在，只是没有引用指向它了」 | 359-363 |
| 垃圾回收 | 「`git gc` 会清理没有任何引用（分支、标签、reflog）指向的对象」 | 366 |
| detached HEAD | 「HEAD 直接写入一个 commit SHA-1。此时做的 commit 不属于任何分支」 | 471 |
| shallow clone | 「只拉取最新 N 个 commit 及其引用的对象」；`.git/shallow` 记录截断点 | 483 |
| rebase 重写历史 | 「为每个被移动的 commit 创建一个**全新的 commit 对象**（新 SHA-1），因为 parent 变了」 | 479 |

## D1-4 机制流程

**创建分支**（L88-94）
1. `git branch feature-x` 等价于 `echo "c3a2f1..." > .git/refs/heads/feature-x`（L89-91）
2. 写入 41 字节 = 40 字符 SHA-1 + 换行（L94）；不复制代码、不建快照。

**切换分支**（L98-104，三步）
1. HEAD 指向 refs/heads/feature-x；2. 读取该 commit 指向的 tree；3. 用 tree 内容更新工作区和暂存区。

**提交**（L108-115，四步）
1. 暂存区打包为 tree；2. 创建 commit（tree + parent + 元信息）；3. 当前分支指针指向新 commit；4. HEAD 不变（仍指向分支名）。

**git add**（L145-150）
1. 计算文件内容 SHA-1；2. 内容写入 `.git/objects/` 作为 blob；3. 更新 `.git/index` 中该路径 SHA-1。Q2（L463）强调「`git add` 已经在写对象了，不只是'标记'」。

**git commit**（L150）：将 index 转化为 tree 对象层级，然后创建 commit。

**对象写入**（L162-175）：SHA-1 = hash(类型 + 空格 + 长度 + \0 + 内容)；tree 每条 entry `<mode> <name>\0<20字节SHA-1>`；commit 文本含 tree/parent(s)/author/committer/message。

**对象目录布局**（L327-335）：SHA-1 前 2 字符作目录名，剩余作文件名；理由：避免单目录文件数过多，256 个子目录分散。

**分支查找**（L290）：「先查 `refs/heads/<name>` 文件，找不到再查 `packed-refs`」。

**tree 复用**（L248）：`src/` 没改，新 commit 的 root tree 直接复用原 `src/` tree。

**amend**（L357-364）：旧 commit A 不删除，变悬空对象；新建 A'；分支指针从 abc123 更新到 def456。

**垃圾回收**（L366）：gc 清理无引用对象；「默认 reflog 保留 90 天，所以'误操作'通常可以通过 `git reflog` 找回」。

**detached HEAD**（L471）：HEAD 写 SHA；此时 commit 不属于分支；切走后变悬空，「90 天后被 gc 清理」；救法 `git checkout -b new-branch`。

**端到端 commit**（L392-426，时间线）：
- T=0 写 README；T=1 `git add`；T=2 算 `hash("blob 6\0hello\n")` = `ce013625030ba8dba906f756967f9e9ca394464a`；T=3 写 `.git/objects/ce/0136...`；T=4 更新 index；
- T=10 `git commit -m "init"`；T=11 读 index 建 tree（`100644 blob ce0136... README.md`）；T=12 建 commit，写 objects；T=13 更新 `refs/heads/main`；T=14 完成，「共产生 3 个新对象: 1 blob + 1 tree + 1 commit」。

**rebase**（L479）：每个被移动的 commit 建新对象；旧 commit 变悬空。
**shallow clone**（L483）：只拉最新 N 个 commit 及其引用对象；`.git/shallow` 记截断点。

## D1-5 数字和格式

- 「一个 41 字节的文本文件」（L5）；「41 字节的文件（40 字符 SHA-1 + 换行符）」（L94）
- 「O(1) 的常量时间操作，而 SVN 分支是 O(n) 的拷贝操作」（L94）
- 「SHA-1（160 位 = 20 字节 = 40 个十六进制字符）」（L325）
- 「256 个子目录均匀分散对象」（L335）
- blob 示例：`SHA-1("blob 14\0Hello, World!\n") → 8ab686eafeb1f44702738c8b0f24f2567c36da6d`（L167-168）
- `SHA-1("blob 6\0hello\n") → ce013625030ba8dba906f756967f9e9ca394464a`（L400-401）
- mode：`100644=普通文件, 100755=可执行, 040000=子目录, 120000=符号链接`（L199-200）
- 路径：`.git/refs/heads/<name>`、`.git/HEAD`、`.git/packed-refs`、`.git/index`、`.git/objects/pack/`、`.git/shallow`、`refs/tags/`、`refs/remotes/origin/`
- 「1000 个文件，只改了 3 个，新 commit 只新增 3 个 blob + 若干个 tree」（L320）
- 「默认 reflog 保留 90 天」（L366）；「90 天后被 gc 清理」（L471）
- 「通常能压缩到原始大小的 10~30%」（L467）
- 「SHAttered 2017 年」「Git 2.13+ ... `sha1dc`」「`--object-format=sha256`」（L337-340）；「Git 2.29+ 开始支持 `--object-format=sha256`」（L494）
- 「维护 Git 超过 19 年」（L292）
- commit 样例：`author Linus Torvalds <torvalds@linux.org> 1113690468 -0700`（L128）
- `git cat-file -s abc123` → `234`（L439）
- 对象格式：`"blob" SP <size> NUL <content>`；tree `<mode> SP <name> NUL <20B-SHA1>`；commit 与 tag 字段见 L184-224
- 「Git 2.29+」「10 年历史」类数字仅在 D2/D3 的 Q&A，D1 无。

## D1-6 源码引用

没有引用 git 源码：没有版本号对应的文件名、没有函数名。`sha1dc` 只作为名词出现（L339），未指向文件。「延伸阅读」只给 github.com/git/git 链接（L492）。代码块均为命令演示或示意（如 L88-91 的 `echo ... > refs/heads/...` 是等价示意，不是 git 源码；L162-175 的公式与 L184-224 的格式框是格式说明，不是源码）。

## D1-7 设计理由

- 痛点/动机：分支创建要瞬间完成、相同内容只存一份、rebase 和 merge 本质不同（L7）。
- 内容寻址推论：自动去重、防篡改（「任何一个字节被篡改 → SHA-1 变化 → 整条链断裂」）、不可变（L178-180）。
- 快照 vs 差异：CVS、SVN、Perforce 存 delta（L303）；差异存储恢复 V3 要「V1 + diff2 + diff3（线性时间）」，快照「只需读 blob C（常量时间）」（L310-316）。
- 为什么快照不浪费：blob 去重 + Packfile 压缩（L319-321）；Packfile 是「存储优化，不影响对象模型语义」。
- 为什么前 2 字符分目录：避免单目录文件过多导致文件系统性能下降（L335）。
- SHA-1 碰撞为何仍可接受：类型和长度前缀、`sha1dc` 碰撞检测、迁移 SHA-256（L337-340）。
- SVN 对比表：创建 O(n) 拷贝 vs O(1) 写 41 字节；存储完整副本 vs 41 字节；切换「服务器网络请求」vs「本地文件操作」（L344-349）。「这个设计直接催生了 ... feature branch、git flow、trunk-based development」（L351）。
- 不可变性 → amend 是新建而非修改；reflog 90 天兜底（L353-366）。
- 对象共享：分支间 C 之前对象完全共享（L368-381）。
- 历史/人物：Linus 2005 年两周写出 Git 第一版（L11 人物卡）；Junio「接手 Linus 后维护 Git 超过 19 年，是 Git 提交次数最多的人」（L292）；Scott Chacon 写 Pro Git（L383）；SHAttered 2017 Google 与 CWI（L337）。
- vmd 独有的设计理由见 D1-vmd 小节。

## D1-8 演示和实验

1. L88-91：`git branch feature-x` ≡ `echo "c3a2f1..." > .git/refs/heads/feature-x`（示意）
2. L98-104：`git checkout feature-x` 三步（注释）
3. L108-115：`git commit -m "add feature"` 四步（注释）
4. L119-141：`git cat-file -t c3a2f1` → commit；`git cat-file -p c3a2f1` → tree/parent/author/committer/message；`git cat-file -p 5d8e3a` → `100644 blob 9f4b7c... README.md` / `040000 tree a3b2c1... src`；`git cat-file -p 9f4b7c` → 文件内容
5. L272-288：`cat .git/refs/heads/main`、`cat .git/HEAD`（两种）、`cat .git/packed-refs`
6. L357-363：`git commit --amend` 图示（abc123 → def456）
7. L392-426：`echo "hello" > README.md && git add . && git commit -m "init"` 的时间线（含 `ce013625...`）
8. L436-449：plumbing 表 14 行：hash-object、cat-file -t/-p/-s、ls-tree、ls-files -s、write-tree、commit-tree、update-ref、symbolic-ref、rev-parse、count-objects -vH、verify-pack -v、fsck --unreachable
9. L471：`git checkout -b new-branch`

## D1-9 存疑

1. L94「SVN 分支是 O(n) 的拷贝操作」；L344-349 表「SVN 创建 O(n) 拷贝目录 / 存储开销 完整副本」——确定有误。SVN 的 `svn copy` 是服务端廉价拷贝（cheap copy），创建分支不是按文件数线性、也不存完整副本（存储开销接近常数）。D2 L243、D3 L351 同样的说法也有此问题。
2. L128 样例 commit「author Linus Torvalds <torvalds@linux.org> 1113690468 -0700」、同时 D2 L196-197 与 D3 L298-299「committer Junio C Hamano ... 1113426296 +0200」——需要核对。时间戳换算：1113426296 = 2005-04-13 21:04:56 UTC；1113690468 = 2005-04-16 22:27:48 UTC（重放中用 python 换算）。Junio 2005 年 7 月才接手维护，2005-04 的 commit 不可能是 Junio 作为 committer，这是拼凑样例但呈现得像真实输出。另外 parent 哈希 `7b593b5e2a6d2b0e5a3e2b3d4c5f6a7b8c9d0e1f`（D2 195 / D3 297）明显是编造（`...d4c5f6a7b8c9d0e1f` 递增模式）；而同一行 `tree d8329fc1cc93...` 经重放确认是 Pro Git 里的真实 tree 哈希（内容为 `100644 blob 83baae61... test.txt`），不是 Git 初版的 commit。
3. L292 人物卡「接手 Linus 后维护 Git 超过 19 年」；D1-vmd 同样写 19 年，D2-vmd 写「超过20年」——前后矛盾且已过时（今天是 2026-11，自 2005 年 7 月起已超 21 年）。需要核对。
4. L366「默认 reflog 保留 90 天」、L471「切换分支后这些 commit 会变成悬空对象，90 天后被 gc 清理」——需要核对。我的认知：`gc.reflogExpire` 默认 90 天（作用于仍可从当前分支到达的 reflog 项），`gc.reflogExpireUnreachable` 默认 30 天，对象还要再过 `gc.pruneExpire`（默认 2 周）才被真正删除。detached 上的 commit 对应的是「不可达」reflog 项，应按 30 天算。未在本机重放中直接核实默认值（`git config --list` 看不到默认值）。D2 L359/501、D3 L605/907 同。
5. L359-363「旧 commit A ... 变成'悬空对象'」——需要核对。重放（r1.sh 第 7 组）里 amend 之后 `git fsck --unreachable` 没有列出旧 commit，因为 reflog 仍引用它；按 fsck 的定义它不是 dangling/unreachable。D1-vmd 的对象生命周期也有同样口径。
6. L96-104 切换分支「1. HEAD 指向 refs/heads/feature-x 2. 读 tree 3. 更新工作区和暂存区」——需要核对。顺序与 D2 L257-264（最后一步才写 HEAD）和 D3 L365-384（Step 6 写 HEAD）矛盾，且实际 git 是检出成功后才更新 HEAD。D1 vs D2/D3 前后矛盾。
7. L338「Git 在计算前加了类型和长度前缀，碰撞难度更高」——需要核对。SHAttered 是相同前缀碰撞；Git 的头部使两个 PDF 在 Git 里不再碰撞，但这不等于「碰撞难度更高」，攻击者可以对加了头部的数据重新生成碰撞。说法含糊。
8. L467「通常能压缩到原始大小的 10~30%」——需要核对，无依据。D1-vmd 同。我在 D2 的重放里用合成文本得到 35%（见 D2 重放第 7 组），仅说明比例取决于内容。
9. L11 / L383 人物卡的 role/org：D1-vmd 把 Junio 的 org 写成 Google、Linus 写 Linux Foundation——需要核对（Junio 目前在 Google 任职是公开信息，但文档未给出处）。
10. L94 / L28「撕掉便利贴、换一张新的，只要一秒钟」——只是类比，未给依据。无需标记。
11. L145「index 是一个扁平化的 tree」——不算错，但遗漏：index 还存 stat 信息（D3 523-559 才讲）。需要核对：「扁平化 tree」说法精简。
12. L168 `SHA-1("tree <len>\0" + entries)`、L170「每条 entry: <mode> <name>\0<20字节SHA-1>」✓；但 L241-243 的 `git ls-tree` 样式展示被标作 tree 内容——合理，仅是显示形式。

## D1-10 没讲到的

- 合并：三路合并算法、merge base、冲突怎么表示、index 的 stage 1/2/3（D1 只讲 merge commit 的 parent 数）。
- packfile 的细节：delta 方向、delta 指令、idx 结构、gc 触发条件、pack 内对象头格式。
- index 二进制格式与 stat cache（为什么 git status 快）。
- reflog 文件在哪（`.git/logs/`）、格式；HEAD 的 reflog 与分支 reflog 的区别。
- 附注 tag 与轻量 tag 的区别（只在 L214-223 给了格式，没讲创建方式）。
- 引用更新的原子性（`.lock` 文件）、并发写入。
- remote-tracking 分支（只在目录图里出现 L48-53，没解释 fetch 如何更新）；上游/追踪配置。
- 特殊引用：ORIG_HEAD / MERGE_HEAD / FETCH_HEAD。
- worktree、submodule（gitlink 160000）、符号链接 120000 的存储。
- rename 为什么不存（rename detection 在 diff 时推断）；空目录不能存的原因。
- 对象存储替代：alternates、partial clone、commit-graph、multi-pack-index（现代 git 的存储优化）。
- 分支名约束（`/` 在分支名里会变成子目录等）、`git branch -d` 的删除细节（D1-vmd 提到删文件，md 无）。
- hash 算法迁移的具体机制（只一句 L340、L494）。

## D1-vmd：vmd 里有、md 里没有的内容

（git-branch-tree-commit-blob-video-script.vmd，737 行，仅记差异）
- 起因：「2005 年因 BitKeeper 许可证争议，两周内写出 Git 第一版」「坚持分布式设计，每个开发者都拥有完整历史」（人物卡，约 L36-40）。md 只写「两周内写出」。
- Junio org 写「Google」；「主导了 packfile、reflog、gc 等核心子系统的演进」；Scott org 写「GitHub」。
- blob 去重演示：两个内容相同的文件 `file_a.txt`/`file_b.txt`，`git ls-files -s` 两行同哈希（示例写 `95d09f2b...`），`find .git/objects -type f | wc -l` → 1。（注意：该示例哈希对应 "hello world\n" 是错的，见 D2-9 第 1 条。）
- 手工验证：`printf "blob 6\0hello\n" | sha1sum` 得到与 `git hash-object` 相同的 `ce0136...`（md 只在时间线里给了结果）。
- tree 复用 ASCII 图：只改 README，src 树完全复用。
- 删除分支 = `rm .git/refs/heads/feature-x`；`git branch -d` 不删对象；`ls .git/refs/heads/` 看全部分支。
- HEAD 两种状态演示里多了 `git checkout c3a2f1e7` 与「赶紧给它一个分支名 `git checkout -b rescue-branch`」。
- `git commit --amend` 实例：abc123 → def456，`git reflog` 里 `amend:` 与 `commit:` 两行。
- 对象生命周期状态图：创建 → 被引用 → 引用移除 → 悬空 → gc（默认 90 天后）。
- Packfile ASCII 图：「共 10000 个文件」「delta 压缩，原始大小的 10~30%」。
- SHA-1 安全文字里多一句 `git init --object-format=sha256`。
- 手工创建对象的 plumbing 实战：`echo "hello git" | git hash-object -w --stdin`（→ `8d0e412...`）、`git update-index --add --cacheinfo 100644,8d0e412...,hello.txt`、`git write-tree`、`echo "manual commit" | git commit-tree`、`git update-ref refs/heads/manual`。
- rebase 的对象模型视角 ASCII 图（E'、F' 是新对象）。
- Q&A 额外两题：shallow clone 数据——「Linux 内核完整仓库: ~4.5 GB / shallow clone (depth=1): ~200 MB / 节省 95% 以上」（无来源）；「git add 后断电」——blob 已在 objects，最多 index 损坏，恢复用 `git fsck --unreachable`、`git show <blob-sha1>`、`git checkout-index -a`。
- 结语：「每次 commit 背后的三个对象」「一键三连」。
- 重放核对这条 vmd 声称：只要 index 里还有该 blob 的条目，`git fsck --unreachable` 不会列出它（本机 2.54 实测，见 D1 重放第 10 组补充），所以「用 fsck --unreachable 找到悬空 blob」只在 index 条目被丢弃后才成立。

desc.txt：7 点要点（四种对象 blob/tree/commit/branch、去重、41 字节 O(1)、快照 vs 差异、tree 复用与 Packfile、DAG 与 rebase、plumbing）。注意 desc 把 branch 列为「四种底层对象」之一，md 内部（L5）说三种对象，L186 又说「四种对象」含 tag，口径不一。

## D1-11 重放结果（git 2.54.0 (Apple Git-157)）

脚本：replay-B/r1.sh（输出在 d1/）。哈希随内容/时间不同，只比格式、对象类型、位置、大小、行为。

| # | 文档里的命令 | 文档声称 | 实际 | 一致？ |
|---|---|---|---|---|
| 1 | `echo "hello" \| git hash-object --stdin`；`printf "blob 6\0hello\n" \| sha1sum`（L400-401，vmd 同） | `ce013625030ba8dba906f756967f9e9ca394464a` | `ce013625030ba8dba906f756967f9e9ca394464a`；shasum 同值。另 `echo "Hello, World!" \| git hash-object --stdin` → `8ab686eafeb1f44702738c8b0f24f2567c36da6d`（L167-168，blob 14） | 一致，两个精确哈希均验证 |
| 2 | 两个同内容文件 `git add` + `git ls-files -s` + `find .git/objects -type f \| wc -l`（vmd） | 两条同哈希，objects 里只有 1 个文件 | ls-files 两行同哈希（`3b18e512...`），find 计数 `1` | 一致（哈希值不是 vmd 写的 95d09f2b，原因见 D2-9 第 1 条） |
| 3 | `git branch feature-x`（L89-94） | `.git/refs/heads/feature-x` 为 41 字节，内容是 commit SHA | `wc -c` = 41；`cat` 与 `git rev-parse HEAD` 同值 | 一致 |
| 4 | `echo hello > README.md; git add .; git commit`（L392-426；L463） | add 后 blob 已落盘；commit 后共 1 blob + 1 tree + 1 commit；tree 为 `100644 blob ce0136... README.md`；HEAD 仍是 `ref: refs/heads/main` | add 后 `objects/ce/013625...` 已存在；commit 后 3 个 loose 对象（`count-objects` count: 3）；`cat-file -p HEAD^{tree}` → `100644 blob ce0136...	README.md`；commit 193 字节；HEAD 内容 `ref: refs/heads/main`；`refs/heads/main` 为新 commit | 一致 |
| 5 | 只改 README，看 `src/` tree（L248，vmd） | root tree 复用原 `src/` tree | 改前后 `git rev-parse HEAD:src` 都是 `4b9792611b3b...`；`ls-tree` 输出 `040000 tree ...	src`（含前导 0） | 一致 |
| 6 | detached HEAD、`git checkout -b`（L278-281, L471） | HEAD 直接写 SHA；detached 上的 commit 切走后不在任何分支；`checkout -b` 救回 | `cat .git/HEAD` 在 detached 时是 40 位 SHA；切回 main 有警告「you are leaving 1 commit behind」；reflog 保存该 commit；`checkout -b rescue <sha>` 后 `branch --contains` 列出 rescue、HEAD 为 `ref: refs/heads/rescue`；此时 `git fsck --unreachable` 不列该 commit（reflog 引用） | 一致；「悬空」口径见 D1-9 第 5 条 |
| 7 | `git commit --amend`（L357-366） | 旧 commit 不删，分支指向新 commit；reflog 能找回 | 新旧哈希不同；`cat-file -t 旧哈希` = commit；`reflog` 首行 `commit (amend): new msg` | 一致 |
| 8 | plumbing 手建：`hash-object -w`、`update-index --add --cacheinfo 100644,<sha>,hello.txt`、`write-tree`、`commit-tree`、`update-ref`、`symbolic-ref`（L436-446，vmd） | 依次得到 blob / tree / commit，并建分支 | `echo "hello git" \| git hash-object -w` → `8d0e41234f24b6da...`（与 vmd 写的 `8d0e412...` 前缀一致）；逗号形式 `--cacheinfo` 可用；`write-tree`、`commit-tree` 得到 commit；`update-ref refs/heads/manual` 后 `git log manual` 有该 commit；`symbolic-ref HEAD refs/heads/manual` 后 HEAD 随之改变 | 一致 |
| 9 | merge commit 2 个 parent；`git branch -d`（L475；vmd） | 唯一区别是 parent 数；删分支只删文件，对象保留 | `cat-file -p HEAD` 出现两行 `parent`；`branch -d f2` 后 `ls .git/refs/heads` 少了 `f2`，`cat-file -t HEAD^2` = commit | 一致 |
| 10 | `packed-refs`、loose 优先、shallow（L283-290, L483）+ vmd 的 fsck 断电题 | 先查 loose 再查 packed-refs；`.git/shallow` 记录截断点；`fsck --unreachable` 能找悬空 blob | `git pack-refs --all` 后 `refs/heads/` 为空，`packed-refs` 首行 `# pack-refs with: peeled fully-peeled sorted` 然后 `<sha> refs/heads/manual`（文档 L286 示例没有这行头注释）；人为写一个不同 SHA 的 loose ref 后 `rev-parse` 取 loose 值；`clone --depth=1` 后 `.git/shallow` 内容为 tip SHA；fsck：blob 仍在 index 时 `--unreachable` 无输出，`git rm --cached` 之后才出现 `unreachable blob` | 基本一致；两处细节差异：packed-refs 有头注释行；fsck 对 index 里的 blob 不报 unreachable（vmd 的说法需加前提） |

没有发现重放中对象类型、文件位置、大小方面的不一致。

---

# 第二部分：D2《Git 底层存储与分支架构实现 深度架构分析》（中文）

## D2-1 这篇回答什么问题

回答「Git 怎么存文件修改、一次 commit 在磁盘上长什么样、分支为什么能秒切」（L5）。核心结论：「Git 不存储差异，它存储快照」（L7），再靠内容寻址 + 压缩缓解空间问题。从 `.git` 目录出发讲四种对象、内容寻址、packfile 压缩、分支和 HEAD、reflog、三路合并（L9）。

## D2-2 目录树（行号范围）

- L1 标题
  - L3-9 概览
  - L13-34 生活类比：用快递仓库理解 Git
  - L36-86 架构全景图
  - L88-... 三层剖析
    - L90-113 操作层（三棵树模型 L94-104；底层映射表 L106-113）
    - L115-267 函数逻辑层
      - L117-160 内容寻址存储（blob 存储过程 L123-144；验证 L146-154；trade-off L156-160）
      - L162-188 tree 对象
      - L190-220 commit 对象
      - L224-264 分支的实现——40字节的文本文件（HEAD L245-253；checkout L255-264）
    - L269-405 底层原理层
      - L271-327 Packfile（delta 算法 L291-305；指令格式 L307-320；打包步骤 L322-327）
      - L329-362 引用与 reflog
      - L364-404 合并的实现——三路合并算法
  - L408-450 端到端场景时间线
  - L454-481 API 参考附录（底层命令 L456-471；对象格式速查 L473-481）
  - L485-509 常见问题 Q&A（Q1-Q5）
  - L516-523 延伸阅读

## D2-3 概念清单

| 术语 | 定义（原句） | 行号 |
|---|---|---|
| 内容寻址 | 「文件内容相同 → SHA-1 哈希相同 → 只存一份 blob」；存储引擎是「内容寻址的键值数据库。你给它一段内容，它返回一个地址」 | 18, 121 |
| blob | 「每个文件就是一个包裹」；记录内容 | 17-18 |
| tree | 「就是目录结构——它记录文件名到 blob 的映射，以及子目录到子 tree 的映射」 | 21 |
| commit | 「指向一棵 tree（项目快照），加上作者、时间、提交信息，再加一个指向上一张出库单的指针（parent commit）」 | 24 |
| 分支 | 「分支不是一条'线'，它只是贴在某张出库单上的一张标签」；「一个分支就是一个文件，文件内容就是一个 SHA-1」 | 27, 226 |
| HEAD | 「就是你的手——它指着'你现在正在看哪张贴纸'」 | 30 |
| 三棵树模型 | Working Dir → Index → HEAD；`git add` / `git commit` / `git checkout` | 94-104 |
| 松散对象 | 「每个对象一个文件，zlib 单独压缩」 | 285-287 |
| Pack 文件 | 「所有对象压缩成一个文件 + 索引」 | 286-287 |
| delta 压缩 | 「在对象层面，确实多存了一份完整 blob。但在物理层面，Git 的 packfile 机制会用 delta 压缩来优化」 | 277 |
| base / delta 方向 | 「Git 把新版本存为 base，旧版本存为 delta」 | 305 |
| 三路合并 | base（共同祖先）、ours、theirs 四条决策规则 | 366-396 |
| reflog | 「记录所有引用的变动历史」；「默认保留 90 天」 | 350, 359 |
| merge commit | 「有两个 parent，形成了 DAG」 | 398 |
| stash | 「实际上创建了两个 commit 对象（一个存暂存区状态，一个存工作目录状态），然后用 `refs/stash` 引用保存」 | 509 |
| detached HEAD | 「HEAD 直接指向一个 commit SHA-1」 | 501 |

## D2-4 机制流程

**git add / commit / checkout / branch 映射表**（L108-113）
- add：1 算 SHA-1；2 压缩内容写 `.git/objects/`（创建 blob）；3 更新 `.git/index`
- commit：1 从 index 构建 tree；2 创建 commit（指向 tree + parent）；3 更新当前分支指针
- checkout：1 读目标分支指向的 commit；2 用 commit 的 tree 更新 index 和工作目录；3 移动 HEAD
- branch：1 创建 `.git/refs/heads/new-branch`；2 写入当前 commit 的 SHA-1（40字节）

**blob 存储四步**（L125-144）：构造 `"blob 12\0hello world\n"` → SHA1 → zlib.deflate → 写 `.git/objects/95/d09f2b...`（前2字符目录，后38字符文件名）。

**改一个文件**（L188）：新 blob → 新 `src/` tree → 新根 tree → 新 commit；没改的 blob 被新旧 tree 共享。

**HEAD**（L247-253）：正常 `ref: refs/heads/master`；detached 直接写 SHA。

**checkout master 五步**（L257-264）：读 HEAD；读 `refs/heads/master` 得 commit SHA；读 commit 得 tree SHA；用 tree 更新 index 和工作目录；写 `.git/HEAD`（如果切分支）。

**Packfile**（L279-327）：`git gc` 把 loose 对象打包；算法 4 步：按「文件名 + 大小」排序；滑动窗口（默认 10 个对象）两两算 delta；选最小；写 `.pack` 与 `.idx`。

**合并三路规则**（L392-396）：base=ours=theirs 保留；仅 ours 改取 ours；仅 theirs 改取 theirs；三方都不同冲突。

**reflog**（L350-359）：记录引用变动；`reset --hard` 后可用 reflog 找回，保留 90 天。

**端到端 add+commit**（L412-450）：
- T=0ms `git add src/main.py`：读文件→算 `blob <size>\0<content>` SHA-1→zlib→写 `.git/objects/3a/4b5c6d...`→更新 index（`src/main.py → 3a4b5c6d... mode=100644`）
- T=50ms `git commit -m "update main"`：从 index 建 tree（先建 `src/` 子 tree `7e8f9a...`，再建根 tree `d4e5f6...`，README 复用旧 blob）；建 commit（tree、parent=当前 HEAD、author/committer 从 git config 读、message）；写 `.git/refs/heads/master`；追加 `.git/logs/refs/heads/master`
- T=55ms 完成

**rebase vs merge**（L505）：merge 建两个 parent 的 commit；rebase「重新创建 commit 对象——对每个要变基的 commit，在新 base 上重新执行其 diff」，移动分支指针；旧 commit 仍在但无引用。

**stash**（L509）：两个 commit（index 状态、工作目录状态），`refs/stash`。

## D2-5 数字和格式

- 「40字符 SHA-1」（L54）；「一个 41 字节的文件（40 字符 SHA-1 + 换行符）」（L243）；标题「40字节的文本文件」（L224/236）；branch 映射「写入当前 commit 的 SHA-1（40字节）」（L113）
- blob 示例：`header = "blob 12\0"`；`SHA1(store)` → `"95d09f2b10159347eece71399a7e2e907ea3df4f"`（L129-135）；路径 `.git/objects/95/d09f2b10159347eece71399a7e2e907ea3df4f`（L142）
- 命令示例输出同值（L149-153）
- 「一个 10 万行的文件被 100 个 commit 引用，磁盘上只有一份」（L158）
- tree 格式：`mode SP filename \0 SHA-1(20字节二进制)`（L166）；mode 示例 100644/040000/100755（L168-171）
- commit 样例：`tree d8329fc1cc938780ffdd9f94e0d364e0ea74f579`、`parent 7b593b5e2a6d...`、`author Linus Torvalds <torvalds@linux-foundation.org> 1113426296 +0200`（L194-197）
- delta：v1.txt(1MB) v2.txt(1MB 改 3 行)；松散 2MB（压缩后约 0.6MB）；Pack：base ~1MB 压缩后 ~300KB，delta ~200 bytes，总计约 300KB（L294-303）
- delta 指令：`copy 0, 4096`、`insert 15 bytes`、`copy 4111, 1044465`（L312-318）
- 窗口「默认 10 个对象」（L325）
- reflog 默认 90 天（L359, L501）
- Q1：「一个有 10 年历史、100 万行代码的项目，.git 目录通常只有几百 MB」（L493）
- SHAttered 2017（L497）；「Git 2.29+ 已经开始支持 SHA-256」（L497）
- 时间线：T=0ms / 50ms / 55ms（L413, 423, 449）
- 文件树：`.git/` 下 HEAD、config、index、refs/heads、objects/pack/pack-*.idx/.pack、packed-refs、logs/HEAD、logs/refs/heads/*（L38-84, L331-348）

## D2-6 源码引用

没有引用 git 源码（无版本、无文件名、无函数名）。L125-144 的代码块标为 `c`，实际是示意伪代码（`header + content`、`zlib.deflate(store)`、`write(path, compressed)` 不是 C 语法也不是 git 实现）；L307-320 的 delta 指令是示意表格，不是 git delta 的真实二进制编码。L521 延伸阅读只给 GitHub 仓库链接。「sha1dc」未出现在 D2（出现在 D1 L339）。

## D2-7 设计理由

- 动机：快照看起来浪费空间，Git 用内容寻址 + 压缩解决（L7）。
- 为什么用 SHA-1 而不是路径做 key：1 天然去重、2 完整性校验、3 分布式友好（不依赖中央服务器分配 ID）（L156-160）。
- 分支轻量：对比 SVN 创建分支需要复制整个目录树（L243）。
- 为什么「快照」与「delta」不矛盾：对象层是完整快照，物理层是 delta 优化（L277）。
- 为什么新版本做 base：「因为你更常访问新版本（checkout 最新代码），把新版本作为 base 可以避免解压时需要递归应用 delta 链」（L305）。
- 为什么按「文件名+大小」排序：「同名文件大概率有 delta 关系」（L324）。
- reflog 是「安全网」：reset --hard 不删对象，只是没分支指向（L359）。
- SHA-1 被攻破仍可用：Git 用 SHA-1 做内容寻址与完整性校验「而非身份验证」，且有 SHAttered 专门检测代码、可选 SHA-256（L497）。
- 为什么 stash 不丢数据：创建的是普通 commit，机制一样（L509）。
- 历史/人物：Linus 2005 年两周写出 Git 初版（L266）；Junio 自 2005 年接手维护（L361）；Scott Chacon 写 Pro Git（L513）。

## D2-8 演示和实验

1. L148-154：`echo "hello world" | git hash-object --stdin` → `95d09f2b...`；`git cat-file -p 95d09f...` → `hello world`
2. L192-200：`# git cat-file -p HEAD` 的 commit 样例
3. L228-234：`cat .git/refs/heads/master`、`.../feature`
4. L238-241：`echo "a1b2..." > .git/refs/heads/new-feature`
5. L247-253：`cat .git/HEAD` 两种形态
6. L257-264：checkout 五步
7. L293-303：delta 压缩对比（数字示例）
8. L352-357：`git reflog` 样例三行
9. L412-450：add+commit 时间线
10. L456-471：plumbing 表 12 行（含 `git update-index --add --cacheinfo 100644,<sha>,file.txt`）
11. Q1-Q5（L487-509）

## D2-9 存疑

1. L135、L142、L150、L152（blob "hello world\n" 的哈希 `95d09f2b10159347eece71399a7e2e907ea3df4f`）——确定有误。重放（r2.sh 第 1 组）：`printf 'blob 12\0hello world\n' | shasum` 和 `echo "hello world" | git hash-object --stdin` 都得 `3b18e512dba79e4c8300dd08aeb37f8e728b8dad`；`95d09f2b...` 是不带换行的 `hello world`（11 字节）的哈希。D2 L125-131 自己写的 `blob 12` + `hello world\n` 与 `95d09f2b` 自相矛盾。D3 L162/169/177-190 同错；D1-vmd 去重演示里的 `95d09f2b...` 同错。
2. L149-153：先 `hash-object --stdin`（没有 `-w`）再 `git cat-file -p 95d09f...`——确定有误（即使哈希对，没有 `-w` 对象并未写入，`cat-file` 会报 not a valid object）。D3 L179 补了 `-w` 而修正了这一点，但哈希仍错。
3. L174「每个条目包含文件模式（权限）、对象类型、SHA-1、文件名」——确定有误。tree 条目的二进制格式只有 `<mode> <name>\0<20字节SHA-1>`，类型由 mode 推出；「blob/tree」一列是 `ls-tree`/`cat-file -p` 的显示。文档自己在 L166 和 L478 也只写了 mode、name、sha。同一段 L168-171 把显示形式标成「二进制格式」。
4. L380-396 与 D3 L623-650 的三路合并示例（ours 改 line 2，theirs 改 line 3，自动得到 line 2a + line 3b）——确定有误。重放（r3.sh 第 11 组）：git 报 `CONFLICT (content)`，index 出现 stage 1/2/3，因为相邻行的修改块相接就算冲突；中间隔一行（改 line 2 与 line 4）才自动合并成功（第 12 组）。另外 git 的合并粒度是修改块（hunk），不是逐行三方比较。
5. L396 规则「base ≠ ours ≠ theirs → 冲突」——需要核对。没有覆盖「ours = theirs ≠ base」（双方做了同样改动，git 直接采用，D3 表格 L659 有这一行，重放第 13 组 f 文件验证无冲突）。D2 的四条规则不完整，且 `≠ ≠` 写法含糊。
6. L305「Git 把新版本存为 base，旧版本存为 delta」——需要核对。重放（r2.sh 第 8 组与 r3.sh 第 14 组）：3 个逐版本变大的版本，gc 后最新版是 base（非 delta），v1/v2 都是对最新版的 delta（深度 1）✓；但当 v2 比 v1 小时（第 8 组，我把 3 行改成更短的行），gc 后 v1 是 base，v2 是对 v1 的 delta ✗。方向取决于对象大小/排序，不是「总是新版本做 base」。
7. L312-318 delta 示例：「insert 15 bytes」配「"new line content\n"」——确定有误：该字符串 17 字节（python 实测 len=17）；`4096+15+1044465 = 1048576` 算术自洽，但与字符串长度不符。D3 L463-467 写 `insert 23` 对应 "modified line content\n"（实际 22 字节）同类小错。此外 git 的真实 delta 编码里一条 copy 指令最多 64KB（diff-delta.c 的限制）、一条 insert 最多 127 字节，所以「copy 4111, 1044465」一条复制 1MB 的写法只是示意——需要核对（我的认知，未重放）。
8. L296-303：「压缩后约 0.6MB」「~300KB」「~200 bytes」——需要核对。重放里合成文本 1.89MB 压缩后 ~662KB（35%），3 行修改的 delta 为 89-98 字节（比 200 小）。比例依赖内容，文档没给依据。
9. L324「按文件名 + 大小排序所有对象」、L325「两两计算 delta」——需要核对。git 的实际排序按类型、路径名 hash、大小/新旧，窗口内对每个对象向前尝试若干候选；文档是简化版本。窗口默认 10 对应 `pack.window` 默认值；重放里 `git config --get pack.window` 未设置，未能在输出里直接核对数值。
10. L359、L501：reflog/悬空对象「90 天」——需要核对（理由同 D1-9 第 4 条）。
11. L493「10 年历史、100 万行代码的项目，.git 目录通常只有几百 MB」——需要核对，无依据。
12. L196-197 commit 样例 committer 为 Junio C Hamano、时间 2005-04-13——需要核对（理由同 D1-9 第 2 条）。
13. L243「SVN 创建分支需要复制整个目录树」——确定有误（理由同 D1-9 第 1 条）。
14. L113 「写入当前 commit 的 SHA-1（40字节）」vs L243「41 字节」——前后矛盾（40 vs 41）。
15. L224、L236 标题「40字节」，L243「41 字节」——前后矛盾。
16. L361「自2005年接手Git维护至今」；D2-vmd 写「超过20年」——需要核对（口径与 D1 的 19 年不一致）。
17. L509 stash 说「两个 commit」——需要核对：重放确认 refs/stash 指向的 WIP commit 有 parents（HEAD、index commit）；不带 `-u` 时共两个 commit ✓；带 `-u` 会有第三个（D3 L914 才讲）。D2 不算错，但遗漏。
18. L401-404 DAG 图：「C1 ← C2 ← C3 ← C5 (master) ↑ ╱ C4 ←╱」——需要核对。箭头方向与 L268 的「parent 指针从新到旧」约定一致，但 C4 的 parent 应是 C3，图里用 `↑` 表示，易误读。

## D2-10 没讲到的

- index 的二进制结构、stat cache（D3 有）。
- pack index 结构、fanout、object 在 pack 里的头格式、delta 链深度上限。
- merge base 怎么找、criss-cross merge、冲突时 index 的 stage 1/2/3 与工作区冲突标记（D3 有 stage 号）。
- 分支删除、重命名、`git branch` 的细节；`HEAD` 的 reflog。
- 引用原子更新（`.lock`）。
- tag 对象与分支的区别（只给了格式）。
- remote-tracking 分支如何更新、refspec、fetch 协议。
- 工作区文件状态（untracked/modified/staged）怎么判断。
- gc 触发时机（auto gc）、prune 过期时间。
- partial/shallow clone。

## D2-vmd：vmd 里有、md 里没有的内容

- Linus 人物卡：「因不满BitKeeper撤回免费授权而自己造轮子」、org=Linux Foundation（约 L260-280）。
- Junio：org=Google，「自2005年接手Git维护至今已超过20年」，「Linus写了初版，Hamano让Git变成了可靠的工业级工具」。
- Scott：org=GitHub；「Pro Git已被翻译为数十种语言」。
- 「merge vs rebase DAG」ASCII 图（merge 菱形；rebase 后 `C4'`，旧 C4 等 GC）。
- 对象层级 layers：HEAD(符号引用) / refs/heads / commit / tree / blob / objects/pack。
- 口播里的评价句：「这种面向访问模式的优化思路，值得学习」「选哪种？看团队风格，没有绝对的对错」。
- 结语：「用哈希做地址，用指针做分支」。

desc.txt：7 点（四种对象、内容寻址、41 字节分支、packfile delta、三路合并、reflog、端到端）。desc 与 md 一致，无额外事实。

## D2-11 重放结果（git 2.54.0 (Apple Git-157)）

脚本：replay-B/r2.sh、r3.sh（输出在 d2/、d3/）。

| # | 文档里的命令 | 文档声称 | 实际 | 一致？ |
|---|---|---|---|---|
| 1 | `echo "hello world" \| git hash-object --stdin`；`cat-file -p 95d09f...`（L148-153） | 输出 `95d09f2b10159347eece71399a7e2e907ea3df4f`；cat-file 得 `hello world` | 实际 `3b18e512dba79e4c8300dd08aeb37f8e728b8dad`；`printf 'hello world'`（无换行）才得到 `95d09f2b...`；`cat-file -p 95d09f...` → `fatal: Not a valid object name`；用真实哈希 `cat-file -t` = blob、`-s` = 12、`-p` = hello world | 不一致（哈希错） |
| 2 | blob 写盘四步（L125-144） | 路径 `.git/objects/95/d09f...`；zlib 压缩的 `"blob 12\0hello world\n"` | 路径为 `.git/objects/3b/18e512...`；用 python zlib 解压得 `b'blob 12\x00hello world\n'` | 机制一致，哈希不一致 |
| 3 | commit 样例里的 `tree d8329fc1cc938780ffdd9f94e0d364e0ea74f579`（L194） | 样例 commit 的 tree | 这个哈希可精确复现：先 `printf 'version 1\n' \| git hash-object -w --stdin` 得 `83baae61...`，再 `update-index --add --cacheinfo 100644,83baae61...,test.txt; write-tree` → `d8329fc1cc938780ffdd9f94e0d364e0ea74f579`，即它是「只含 test.txt」的 tree，不是 Git 初版的 tree | 哈希真实，但与 Linus 的故事无关 |
| 4 | 改一个文件后创建几个新对象（L188；D3 L288） | 新 blob + 新 `src/` tree + 新根 tree + 新 commit | 在含 README/main.py/src(app,util)/tests 的仓库改 `src/app.py` 后，`comm` 对比对象清单：新增 4 个——1 blob(3B)、2 tree(69B,134B)、1 commit；未改的 blob 与 `tests/` tree 未重建 | 一致 |
| 5 | 分支文件、HEAD、checkout、reflog（L228-264, L353-357） | 分支 41 字节；HEAD 为 `ref: refs/heads/...`；reflog 形如 `HEAD@{n}: checkout: moving from X to Y` | `wc -c refs/heads/feature` = 41；切分支后 HEAD 为 `ref: refs/heads/feature`；`git checkout --detach` 后 HEAD 是 SHA；reflog 行形如 `445bf97 HEAD@{0}: checkout: moving from feature to main` | 一致 |
| 6 | add+commit 时间线（L412-450） | commit 后追加 `.git/logs/refs/heads/master`；D3 还说 HEAD 的 log；D3 L772「1 blob + 2 trees + 1 commit」 | `.git/logs/HEAD` 与 `.git/logs/refs/heads/main` 都追加同一行（`commit: c3`）；add+commit 共新增 1 blob + 2 tree + 1 commit | 一致（D2 只写了分支 log，没写 HEAD log，不算错） |
| 7 | delta：新版本做 base（L277-305） | 新版本 base、旧版本 delta，delta ~200 字节，1MB 文件压缩后 ~300KB | 3 个逐渐变大的版本（r3.sh 第 14 组）：最新版 `1894995` 字节、pack 内 662910 字节，非 delta；v1、v2 为 delta，pack 内 98 与 89 字节，深度 1，base 均为最新版。但 v2 比 v1 短的情形（r2.sh 第 8 组）：v1 是 base，v2 是 delta（172 字节原始，139 字节 pack 内）。1.89MB 文本压缩后约 35% | 部分一致：方向取决于大小；比例和 delta 大小与文档数字不同 |
| 8 | `packed-refs` 与 refs 优先级（L283-288, L342） | 纯文本，格式 `<sha> <ref>` | `git pack-refs --all` 后内容首行 `# pack-refs with: peeled fully-peeled sorted`，随后 `<sha> refs/heads/main`、`<sha> refs/stash`（r2.sh 第 10 组）；loose 同名文件优先（D1 重放第 10 组） | 一致（多一行头注释） |
| 9 | 三路合并（L364-396） | 示例（ours 改 line 2、theirs 改 line 3）自动得 line 2a + line 3b | `git merge` 报 `CONFLICT (content): Merge conflict in file.txt`，工作区有 `<<<<<<<`，index 有 stage 1/2/3；隔一行（改 line 2 vs line 4）则自动合并 | 不一致 |
| 10 | stash（L507-509） | 「两个 commit 对象」，`refs/stash` | `stash -u` 后 `refs/stash` 的 commit 有 3 个 parent：HEAD、index commit、untracked commit；index commit 有 1 个 parent（HEAD），untracked commit 无 parent；`git reflog show stash` 有 `stash@{0}: WIP on main:...`；gc/pack-refs 后 `refs/stash` 进入 packed-refs | 与 D3 L909-916 一致；D2 的「两个」对应不带 `-u` |

---

# 第三部分：D3（英文版）与中文版 D2 的差异

D3 是 D2 的英文扩写版，完整的「多出内容」逐条见文首「0. 先回答」。本部分按 11 节的口径只补充 D3 独有的内容。

## D3-1 这篇回答什么问题

同 D2（L5-9）：Git 怎么存修改、commit 在磁盘上长什么样、为什么分支秒切；结论「Git does not store diffs. It stores snapshots.」（L7）。多回答了：index 为何让 `git status` 快（L559）、merge base 怎么找（L662-673, L922-924）、rebase 与 merge 的结构差异（L690-708）。

## D3-2 目录树（行号范围，只列与 D2 不同/新增的）

- L1 标题；L3-11 Overview；L13-39 Life Analogy；L41-91 Architecture Overview
- L93-140 Three-Layer / Operation Layer（含三棵树状态表 L122-140，D2 无）
- L142-... Function Logic Layer：CAS L144-233（流程图 L216-233 新增）；Tree L235-288（mode 列表 L250-255、结构共享对照 L273-288 新增）；Commit L290-331；Branches L335-411（分支操作图 L386-408 新增）
- L413-... Underlying Principle Layer：Packfiles L415-521（idx 结构 L499-521 新增）；**The Index (Staging Area) L523-572（整节新增）**；References and Reflog L574-614；Three-Way Merge L619-688（表格、LCA、merge commit 结构新增）；**Rebase vs. Merge L690-708（新增）**
- L712-796 End-to-End Scenario Timeline（commit L714-774；**branch switch L776-796 新增**）
- L800-882 API Reference Appendix（命令表 L802-821；对象格式 L823-852；**Useful Inspection Recipes L854-882 新增**）
- L886-924 FAQ（Q1-Q6，Q6 新增）；L931-941 Further Reading（7 条）

## D3-3 概念清单（D3 新增的术语）

| 术语 | 原句 | 行号 |
|---|---|---|
| gitlink | 「`160000` -- gitlink (submodule reference)」 | 255 |
| structural sharing | 「This structural sharing is why snapshots do not waste space.」 | 288 |
| stat cache | 「a performance optimization called **stat cache**: when you run `git status`, Git compares these filesystem metadata fields against the actual file. If they match, Git skips reading the file content entirely」 | 559 |
| DIRC / index 版本 | 「"DIRC" signature (4 bytes) / Version number (4 bytes, typically 2 or 3)」 | 530-532 |
| index 扩展 | 「TREE - cached tree (speeds up commit) / REUC - resolve undo (for merge conflicts)」 | 552-553 |
| stage number | 「0 = normal entry / 1 = base version (during merge conflict) / 2 = "ours" / 3 = "theirs"」 | 567-572 |
| fanout table | 「256 entries: fanout[i] = count of objects with first byte of SHA-1 <= i」 | 504-505 |
| merge base / LCA | 「It finds their **common ancestor** (the merge base)」；「Finding the merge base uses the Lowest Common Ancestor (LCA) algorithm on the commit DAG」 | 621, 662 |
| virtual merge base | 「Git recursively merges the LCAs first to produce a virtual merge base」 | 924 |
| copy / insert | 「The delta format uses only two instructions: copy(offset, length) / insert(length, data)」 | 471-473 |
| loose object | 「stored as individual compressed files -- "loose objects." This is fast for writes but wasteful for storage」 | 435 |

## D3-4 机制流程（D3 新增）

**checkout 6 步**（L368-384）：读 HEAD → 读目标分支 → 读 commit 取 tree → 用当前 index 与目标 tree 比较得出要更新的文件 → 更新 index 与工作区 → 写 HEAD。

**分支切换时间线**（L778-795）：T=0 读 HEAD；T=1 读 `refs/heads/feature`；T=2 读 commit→tree；T=3 diff 当前 index 与目标 tree（更新 `src/main.py`，新增 `docs/api.md`）；T=5 检查未提交修改是否会被覆盖（冲突则中止）；T=6 更新 index；T=8 更新工作区；T=12 写 HEAD；T=13 追加 `.git/logs/HEAD`；T=14 完成。

**commit 时间线**（L714-774）：
- add：读文件→加头→SHA-1→zlib→写 `.git/objects/3a/...`→更新 index，「binary update with locking via .git/index.lock」（L728）
- commit：读 index；自底向上建 tree（先 `src/` 再根）；读 HEAD 与 `refs/heads/main` 得 parent；建 commit；写 `a1/b2c3...`；更新分支引用「atomic write via .lock file + rename」（L761）；追加 `logs/refs/heads/main` 与 `logs/HEAD`
- 完成「1 blob + 2 trees + 1 commit = 4」；复用 README blob、util.py blob（L772-773）

**打包算法**（L479-497）：排序→窗口 10→每对象保留最小 delta（delta 比对象大则存非 delta base）→写 `.pack` 与 `.idx`。

**merge base 查找**（L673, L922-924）：从两个分支尖端同时向后遍历并记录已访问 commit，第一个两边都可达的 commit 为 merge base；多个最近公共祖先时递归合并出虚拟 base；有了 base 之后「file-level diff between base-ours and base-theirs for every file that differs，then applies the three-way rules」。

**rebase**（L699-707）：C4', C5', C6' 是新对象；旧的变悬空，过 reflog 过期后 gc。

**stash**（L909-916）：index commit（parent=HEAD）→ 工作区 commit（parent=HEAD 与 index commit）→ 可选 untracked commit；`refs/stash`（多个 stash 靠 reflog）。

## D3-5 数字和格式（D3 新增）

- 「`100644` -- regular file (non-executable) / `100755` / `040000` / `120000` / `160000`」（L251-255）
- 「Five objects exist in C1's tree. ... Git creates just three new objects」（L288）
- 「A 100K-line file referenced by 500 commits uses ONE blob on disk」（L203）
- 「If 200 commits all include an unchanged `LICENSE` file, there is one blob on disk, referenced 200 times」（L892）
- delta 示例：`copy 0, 4096`、`insert 23`、`copy 4119, 1044457`（L460-467）
- 「sliding window (default: 10 objects)」（L485）
- idx：fanout 256×4B、SHA-1 20B、CRC32 4B、offset 4B（>2GB 用 8B）、「O(log n) even in packfiles containing millions of objects」（L504-521）
- index 条目字段字节数：ctime 8、mtime 8、dev 4、ino 4、mode 4、uid 4、gid 4、size 4、SHA-1 20、flags 2、name 变长、padding 到 8 字节边界（L536-547）
- 端到端时间：T=0 / 15 / 25ms；commit 示例时间戳 `1711843200`（L751）；分支切换 T=0…14ms（L779-795）
- reflog 示例四行与 `HEAD@{0}`~`@{3}`（L599-602）
- 「recover "lost" commits for 90 days (the default reflog expiry)」（L605）；「remain ... in the reflog for 90 days」（L907）
- 「Git 2.13+」「Git 2.29+ ... experimental」（L901-902）
- `git cat-file -s a1b2c3` → `247`（L809）；`git cat-file -s 95d09f...` → `12`（L189-190）
- `git count-objects -vH` 注释 `size-pack`、`in-pack`（L874-876）；`git verify-pack -v` 输出列：「SHA-1, type, size, packed-size, offset, depth, base-SHA-1」（L871）
- 「a repository with 10 years of history and a million lines of code typically has a `.git` directory of only a few hundred megabytes」（L896）
- 「first version of Git in two weeks in April 2005」（L410）；「nearly two decades」（L616）；「original 2007 talk」（L940）

## D3-6 源码引用

和 D2 一样，没有引用 git 源码的版本/文件/函数。D3 L152-171 的 `c` 代码块是示意伪代码（`zlib.deflate`）；L439-451、L457-469 的 delta 数字与指令是示意；L499-557 的 idx 与 index 二进制布局是文件格式描述，不是源码（但与重放的 idx 头 `ff744f63 00000002`、index 头 `DIRC 00000002` 一致，见 D3-11）。「Git Source Code」仅作为延伸阅读链接（L936）。

## D3-7 设计理由（D3 新增）

- 为什么 index 存 ctime/mtime/dev/ino/size：做 stat cache，`git status` 只需对元数据变化的文件重新算哈希（L559）。
- 为什么 delta 只有 copy/insert：比传统 diff 简单；删除就是不被任何 copy 引用的区域（L475）。
- 为什么 fanout：让 SHA-1 前缀二分查找，O(log n)（L521）。
- 为什么 loose 对象之后要打包：loose「fast for writes but wasteful for storage」（L435）。
- committer 与 author 为什么可不同：cherry-pick、rebase（L308）。
- 为什么 rebase 已发布 commit 危险：其他协作者分支仍引用旧 SHA，产生分叉历史（L920）。
- 为什么 Git 的 SHA-1 问题可接受：威胁模型不是密码学认证，是内容寻址与意外损坏检测（L900）。
- 为什么 `git reset --hard` 不是真正破坏性：对象仍在，reflog 保留历史（L605）。
- 历史/人物：Linus 2005 年 4 月、两周（L410）；Junio 自 2005 年起、近二十年、最多产贡献者（L616）；Scott Chacon「co-founded GitHub」（L928）；Linus 2007 Google Tech Talk（L940）。

## D3-8 演示和实验（D3 新增）

1. L175-191：`echo "hello world" | git hash-object --stdin` / `-w --stdin` / `cat-file -p/-t/-s`
2. L563-572：`git ls-files --stage` 样例与 stage 号
3. L598-603 与 L609-613：`git reflog` 与 reset 后恢复
4. L856-882：Inspection Recipes——`git cat-file -p HEAD`、`git ls-tree -r HEAD`、`git log --graph --oneline --all`；手建 commit 5 行；`git verify-pack -v ... | head -20`；`git count-objects -vH`；`git rev-list --objects --all | git cat-file --batch-check='%(objecttype) %(objectname) %(objectsize) %(rest)' | sort -rnk3 | head -10`
5. L804-821：命令表 16 行（新增 `cat-file -s`、`ls-files --stage`、`fsck --full`、`reflog show main`）
6. L714-796：两条时间线（add+commit、checkout）

## D3-9 存疑（D3 独有或与 D2 不同的）

1. L162、L169、L177-190：`95d09f2b...` 对应 "hello world\n"——确定有误（同 D2-9 第 1 条）。D3 L189-190 `cat-file -s` → 12 本身正确，但对应的是真实哈希 `3b18e512...`，不是文中的哈希。
2. L623-650：三路合并示例（相邻 line 2 / line 3 被各改一处，自动合并）——确定有误（同 D2-9 第 4 条）。表格 L654-659 本身正确（A,B,B 双方同改取 B；A,B,C 冲突，重放验证）。
3. L288「Five objects exist in C1's tree」——确定有误。L277-285 的 BEFORE 图里有 root tree、README、main.py、`src/` tree、app.py、util.py 共 6 个对象（含 root）；若只算 blob 有 4 个，不是 5。「three new objects」（blob + 新 `src/` tree + 新 root tree）✓，重放验证新增 3 个对象 + 1 个 commit。
4. L463「insert 23 bytes: "modified line content\n"」——确定有误（该字符串 22 字节）；copy 指令一条复制 1MB 的写法只是示意（同 D2-9 第 7 条）。
5. L435「Periodically (or when you run `git gc`, or during `git push`/`git fetch`), Git packs loose objects」——需要核对。push/fetch 会生成用于传输的 pack，并可能触发 `gc --auto`；说成「在 push/fetch 时打包 loose 对象」不准确。未重放。
6. L531-532「Version number (4 bytes, typically 2 or 3)」——需要核对。index 还有版本 4（路径前缀压缩）。重放中新建仓库的 index 版本为 2 ✓（`DIRC` + `00000002` + 条目数）。
7. L521「look at `fanout[0xa1]` to determine the range」——需要核对。范围起点是 `fanout[0xa0]`，终点是 `fanout[0xa1]`，只看一个值不够。idx 的整体布局与重放核对一致：6 个对象的 idx 文件长 1240 字节 = 8 (头) + 1024 (fanout) + 6×20 + 6×4 + 6×4 + 40。
8. L699-701：rebase 图把重放后的链标成「(main)」——需要核对。rebase 后 `main` 仍指向 C3，被移动的 feature 分支才指向 C6'。D1-vmd 里用 `feature` 标注，D3 的标签有误。
9. L673「runs a file-level diff between base-ours and base-theirs for every file that differs」——需要核对。实际先在 tree 层面做三方比较，只对双方都改过的文件做内容级三方合并，说法简化。
10. L924「walks backward from both branch tips simultaneously ... The first commit reachable from both branches is the merge base」——需要核对。实际按提交时间优先队列并给 commit 打标记，存在多个候选时选择「最佳」公共祖先，说法简化；「recursive strategy」与 virtual merge base 对 recursive/ort 策略成立。
11. L605、L907「90 days」——需要核对（同 D1-9 第 4 条）。
12. L616「nearly two decades」——需要核对（过时，现为 21 年）。
13. L351「Git's branches are a dimensional leap in efficiency」/「SVN ... copying the entire directory tree on the server」——确定有误（SVN cheap copy，同 D1-9 第 1 条）。
14. L896 `.git` 几百 MB——需要核对，无依据。
15. L940「The original 2007 talk」、L941 Julia Evans 文章链接 `.../2024/01/26/inside-git/`——需要核对：URL 与日期我无法联网验证。
16. L108 `git restore` 代替 D2 的 `git checkout` 作为 index→working dir 命令——不算错，但 `git restore` 是 2019 年（Git 2.23）才有的命令，D3 并未提版本；两个版本命令不一致。需要核对（不一致而非错误）。
17. 沿用 D2 的错误（未再列）：L298-299 样例 commit 的 Junio/2005-04-13 不可能；L305 delta 方向「总是新版本做 base」不严谨——见 D2-9。

## D3-10 没讲到的

- index 的 stage 号如何在合并冲突里产生的完整过程；冲突标记在工作区的样子。
- delta chain 深度限制（`pack.depth`）、window 内存限制；bitmap/commit-graph/multi-pack-index。
- pack 内对象头（类型+变长大小）的编码；OFS_DELTA/REF_DELTA 区别。
- gc 触发阈值（auto gc 对象数）与 prune 过期（默认 2 周）。
- remote-tracking、fetch/push 协议与 refspec。
- worktree、submodule 的实际存储与 gitlink 使用。
- 轻量 tag vs 附注 tag 的实际差别（给了格式但没对比）。
- 为什么 hash 算法迁移要双算法兼容（只说 transition ongoing）。
- reftable 引用存储（现代 git 的新后端）。

## D3-vmd：vmd 里有、md 里没有的内容

- 人物卡 org：Linus=Linux Foundation、Junio=Google、Scott=GitHub Co-founder；Linus 卡里「Made branches just 41-byte pointer files」。
- Linus 口播：「He needed it for Linux kernel development after the BitKeeper situation blew up.」（vmd L38）；md 无 BitKeeper。
- Junio 口播：「Every major feature, ev...」（vmd L597）：评价句，无新事实。
- 其余章节与 md 一一对应；无新增技术数字。

desc.txt：10 点；其中「what happens in the 25ms between you hitting enter and the commit being done」对应 md 时间线 T=25ms（L772）。

## D3-11 重放结果（git 2.54.0 (Apple Git-157)）

与 D2-11 重叠的（hash 错、结构共享、delta 方向、stash、三路合并冲突、packed-refs）不再重复，下面只列 D3 独有的声称。

| # | 文档里的命令/声称 | 文档声称 | 实际 | 一致？ |
|---|---|---|---|---|
| 1 | `echo "hello world" \| git hash-object --stdin` 与 `-w --stdin`（L176-190） | `95d09f2b...`；写盘后 `.git/objects/95/d09f...` 存在；`cat-file -t` blob；`-s` 12 | 哈希 `3b18e512...`，路径 `.git/objects/3b/18e512...`；`-t` blob、`-s` 12 | 哈希/路径不一致，类型和大小一致 |
| 2 | tree mode（L247-255）：120000 符号链接、160000 gitlink | 120000 blob；160000 子模块 | `ln -s` 加入后 `ls-tree` 显示 `120000 blob`；`update-index --cacheinfo 160000,<sha>,sub` 后 `ls-tree` 显示 `160000 commit ... sub`；可执行文件 `100755` | 一致（160000 的类型显示为 commit，文中未写） |
| 3 | 结构共享计数（L277-288） | 新增 3 个对象（blob + src tree + root tree）+ commit | 实测新增 4 个：1 blob、2 tree、1 commit | 一致；但「Five objects」的计数有误（D3-9 第 3 条） |
| 4 | index 二进制格式（L527-557） | 头 `DIRC` + 版本 2 或 3 + 条目数；commit 后有 `TREE` 扩展 | `xxd -l 12 .git/index` → `4449 5243 0000 0002 0000 0007`（`DIRC`、版本 2、7 个条目）；commit 后文件里出现 `TREE`；`git ls-files --debug` 有 ctime/mtime/dev/ino/uid/gid/size/flags 字段 | 一致 |
| 5 | `git ls-files --stage` 与 stage 号（L561-572） | `<mode> <sha> 0 <name>`；冲突时 1/2/3 = base/ours/theirs | 无冲突时 stage 0；冲突时同一文件出现 1、2、3 三行，2 = ours（HEAD 一侧）、3 = theirs | 一致 |
| 6 | pack idx 结构（L499-521） | fanout 256×4B、SHA-1 表、CRC32、offset、两个 checksum | `xxd -l 8 pack-*.idx` → `ff74 4f63 0000 0002`（v2 idx 头）；6 对象 idx 1240 字节，等于 8+1024+120+24+24+40；同目录还有 `.rev` 文件（文中未提） | 一致 |
| 7 | 三路合并决策表（L654-659） | A,B,A→B；A,A,B→B；A,B,C→冲突；A,B,B→B | 两文件各一：f(base A, ours B, theirs B) 无冲突结果 B；g(base x, ours B, theirs C) 冲突，index 有 stage 1/2/3，工作区含 `<<<<<<< HEAD`/`=======`/`>>>>>>> t` | 一致 |
| 8 | 合并示例（L619-650，相邻行） | 自动得 line 1/2a/3b/4 | 冲突 | 不一致（见 D2-11 第 9 组） |
| 9 | 端到端对象计数与日志（L712-774） | 1 blob + 2 trees + 1 commit = 4；写 `logs/refs/heads/main` 与 `logs/HEAD` | 一致；`index.lock` 与 `.lock`+rename 在重放里观察不到（瞬时），不确定 | 一致（lock 细节不确定） |
| 10 | stash 与 SHA-256（L909-916, L900-903）；附注 tag 格式（L844-851） | stash 2 或 3 个 commit；`--object-format=sha256` 可用；tag 对象字段 object/type/tag/tagger/空行/message | `stash -u` 为 3 个 commit（上表）；`git init --object-format=sha256` 成功，`hash-object` 得 64 位十六进制哈希，`rev-parse --show-object-format` = sha256；`git tag -a` 后 `cat-file -p v1.0` 为 `object/type commit/tag v1.0/tagger/空行/tag msg` | 一致 |

重放中所有不一致汇总：
1. `hello world\n` 哈希 `95d09f2b...` 错（实为 `3b18e512...`）——D2 L135/142/150/152、D3 L162/169/177-190、D1-vmd 去重演示。
2. D2 L149-153 没有 `-w` 就 `cat-file -p`。
3. 三路合并相邻行示例：D2 L366-389、D3 L623-650，真实 git 报冲突。
4. delta「新版本做 base」在新版本更小的情形下不成立（D2 L305、D3 L453）。
5. packed-refs 文件首行有 `# pack-refs with: ...` 头注释，文档示例没有（D1 L285-288、D2 L342）。
6. `git fsck --unreachable` 不会列出仍在 index 中的 blob（D1-vmd 的断电恢复说法）。
7. 文档数字与实测不符：delta 约 200 字节（实测 89-98）、压缩比例（实测 35%）。
