# E 组：deeparch-video 仓库全扫描（Git 技术内容）

仓库根：<deeparch-video 仓库>（下文路径均相对此根）。全程只读；只用了 grep、find、cat、`git log`/`git show --stat`。
排除：venv/ .git/ node_modules/ .render_cache/ .x-sync/ __pycache__/ 及 mp4/png/jpg。
附件：<临时目录>/git-scan/gitcount.tsv（449 个文件中 `git` 作为单词出现的次数，降序，格式「次数<TAB>路径」）。

## 总判断（先说结论）

- 除那 8 个目录外，整个仓库里「主题就是 Git 技术」的只有 2 个文件：scripts/stories/git_warehouse.py 和 scripts/storyboards/git_warehouse.py（一个动画插件的两个版本）。
- 没有任何 seeds/、topics/、online-seeds/、SEASONS.md、README.md 里的 Git 原理选题行。8 篇 Git 视频没有选题清单记录，也没有 BV 号和发布记录。
- 全仓库 `git` 一词命中很多，但绝大多数是 Linux 内核补丁的 commit 链接（kernel.googlesource.com、git.kernel.org）、`git clone` 命令、本仓库自己的提交规则，不是 Git 原理。
- 仓库里没有对 Git 内部机制有独立讲解、且不在那 8 个目录里的文章。(b) 类只是顺带提到。

---

## 1. 全仓库扫描

### 1.1 按文件名/目录名

命中项（去掉那 8 个目录及其内部文件后）：

- scripts/stories/git_warehouse.py、scripts/storyboards/git_warehouse.py：见 (a)。
- .gitignore：本仓库自己的忽略规则，属 (c)。
- 名字里带 merge 的：scripts/book_merge_plan.py、scripts/stories/cookbook_merge.py、scripts/storyboards/cookbook_merge.py、scripts/stories/gro_merge_station.py、scripts/stories/bpe_merge.py、book-output/agentic-ai-guide/plan/merges.json。看名字都与 Git 无关（书稿合并、BPE 合并、归并站点动画），我没有逐个打开确认内容，只据文件名和 `git` 词频（这几个文件在 gitcount.tsv 里不出现，即没有 `git` 一词）判断，所以「不是 Git」是推断。
- 名字里带 branch/分支 的：只命中「CPU 分支预测」类内核/数据库选题（online-seeds-output/zh/2026-07-16 01、2026-05-25 01），与 Git 无关。
- 名字里带 版本控制 的：online-seeds-output/zh/2026-04-06 01/[spring]Spring 7原生API版本控制…（API 版本控制，不是 Git）。
- 名字里带 commit 的：大量 online-seeds-output/zh/*/sources/**/commit.json、commit.txt（内核补丁素材缓存），不是 Git 原理。
- 带 rebase/worktree/reflog/packfile/blob/stash/cherry 的文件名：除那 8 个目录外未找到。

### 1.2 按内容

- `git` 作为单词的计数见 gitcount.tsv。除那 8 个目录外，排在前面的有：
  - seeds-output/zh/2026-08-13 01/tc 流量控制…-deeparch.md（52）、splice…-deeparch.md（29）：全是 git.kernel.org 的源码链接。
  - docs/codex-parity-matrix.md（52）、docs/superpowers/plans/*.md（几十次）、skills/*/SKILL.md、scripts/test_codex_*.py：本仓库用 git 的流程和测试。
  - online-seeds/online_topics_history.md（24）：全是 kernel.googlesource.com 的补丁 URL（行 258–318）。
  - blog-deepread-output/building-c-compiler/（32+18）：多 Claude 实例共享 git 仓库。
- 中文关键词（版本控制、暂存区、三方合并、变基、分支合并、对象库、松散对象、打包文件）+ 英文 packfile/reflog/cherry-pick/git stash/git rebase/git worktree/git bisect/git gc：除 8 个目录外命中 ~60 个文件，经抽查全是别的含义，不是 Git 原理：
  - 「暂存区」= eBPF 的 16 字暂存区（seeds-output/zh/2026-04-27 01/eBPF到底是什么-deeparch.md:94）。
  - 「对象库存」= slab 对象数量（seeds-output/zh/2026-09-01 01/shrinker 回调机制…-deeparch.md:362、978）。
  - 「版本控制」= Spring API 版本。
  - 其余命中集中在 seeds-output/online-seeds-output/skills 里，是「合并」「分支」「变基」等词的非 Git 用法（如 CPU 分支预测、ARM64 大页）。我没有逐个核对全部 ~60 个文件，只抽查了上面几处和前 20 个左右。
- 用精确 Git 命令/概念的正则（`.git/`、`git rebase|merge|stash|bisect|cherry|reflog|worktree|checkout|…`、`packfile`、`reflog`、`Merkle`、`BitKeeper`、`Linus…Git`）再扫一遍并排除 8 个目录，只剩 `git clone`、`git blame`、`git log`、`git rev-parse` 这类使用型命令。没有一处讲 Git 内部机制。「BitKeeper」「Merkle」无命中。

### (a) 类：主题就是 Git 技术本身

1. scripts/stories/git_warehouse.py（400 行）：「快递仓库」动画插件，Python/PIL 逐帧绘制。详见第 2 节。
2. scripts/storyboards/git_warehouse.py（145 行）：上面那个动画的声明式（storyboard）版本。详见第 2 节。

仅此两个。（另有 .x-sync/ 下 scan.json 里登记了这两个路径，属被排除目录，不算。）

### (b) 类：顺带讲到 Git 技术点

按「值得看」程度排序，行号为当前文件行号。

值得一看：

1. seeds-output/zh/2026-08-26 01/DMA-BUF如何让GPU与摄像头零拷贝共享一块内存-video-script.vmd:352 和 :660。不是讲 Git，而是把 git-warehouse 动画拿去类比 DMA-BUF：
   - 行 349–354：`[story: git-warehouse]`，「dma_buf_export_info -> 货主登记表」「struct dma_buf -> 公共货物台账」。
   - 行 656–662：「backing storage -> 同一编号的 blob 包裹」「dma_buf FD -> 外部出库单」。
   说明这个类比框架在仓库里被跨主题复用过。
2. youtube-deepread-output/matt-pocock-ai-coding-workflow/transcript-en.txt:1302：讲者说 work tree 里就是一个 Git branch，代码之后可以 merge 回来（Sandcastle 库里每次运行创建一个 worktree + Docker 沙箱）。同目录 matt-pocock-ai-coding-workflow.md:186 有中文转述，.vmd:282 有 `RECENT=$(git log -5 --oneline)`。是 git worktree 的真实应用场景，可做「worktree 为什么有用」的例子。
3. blog-deepread-output/building-c-compiler/building-c-compiler.md:116（「git 文件锁动态抢任务，冲突让 Claude 自己 merge」）、:128（bare git 仓库 /upstream 的架构图，含 current_tasks/ 任务锁）、:31/:33。用 git 仓库当多 agent 协作的锁与总线。
4. topics/zh/claude-code-internals/AI编程代理 第2期：Read、Edit、Grep、Bash — …工具箱与决策引擎.md:416–419（「Git 安全协议」：永远不要更新 git config、不要运行 push --force / reset --hard）和 :346（把最近 git 提交历史放进上下文）、:570。配套 .vmd 在「第1期…」.vmd:593–596。是 Git 破坏性命令清单的现成来源，可与 reflog 一节对照（说明为什么这些命令危险）。
5. topics/zh/macos-linux-vm/Mac里的Linux 第6期：Docker volume 真相…md:196、:997：Git 仓库的 `.git` 属于「高频随机小文件读写」负载，在 mac 的 bind mount 上慢，要用 named volume。说明 `.git` 目录由大量小文件（松散对象）组成这一事实，与 Git 存储层相关。（我没有核查该文是否解释了原因。）

其余（一般只是提到名字，可略）：

- blog-deepread-output/agent-harness/agent-harness.md:23、:88、:111、:168、:176：git history 作为 agent 交接状态、git 提交作检查点。
- youtube-deepread-output/karpathy-how-i-use-llms/ep2-tools-research-coding/karpathy-how-i-use-llms-ep2.md:183、:185（Git 当回滚/验收手段）、.vmd:327。
- deeparch-html-output/claude-code-review-at-scale/…-video-script.vmd:169、source.html:305：用 git blame 发现 59% 被标问题是旧代码。
- deeparch-html-output/sched-ext-socratic-journey/source.html:1727：「没有人能 git blame，因为代码不在主线」。
- deeparch-html-output/fable-multi-agent-teams/source.html:208：「Git 仓库：每人一条分支 → MR 进 main → grader 检查」。
- topics/zh/linux-vfs-to-block/文件落盘之旅 第2/7/10/11期（md 与 experiments/ep07-*.sh）：只用 `git rev-parse --show-toplevel` 找仓库根，与 Git 原理无关。
- seeds/linux_kernel_source_deep_500_bilibili.md:1796–1797（第 569 条选题「内核回归何时引入？二分定位如何避开坏样本」，关键词 git bisect）：这是内核选题清单里唯一一条把 git 功能（bisect）列进关键词的，没有对应成品，见第 4 节。
- topics/zh/openclaw/…第3期、topics/en/openclaw/…Ep3、topics/sched-ext/第2/4期：`git clone`、`.gitignore`、Git 版本要求，纯使用。
- deeparch-video-output/zh/cli-principles/…:1586–1587、source-analysis.md:19、21：Bash/dash 源码的 git 地址。
- 所有 online-seeds-output/zh/*/（sources 下 commit.json、*-source.json、*-deeparch.md 里的 commit 链接）：内核补丁素材。每个文件都含「commit」「git」是因为讲的是内核补丁，不是 Git 工具。

### (c) 类：本仓库自己怎么用 git（每文件一行）

- .gitignore：忽略规则（含 *.srt、*.scenes.json、frames/ 等，见提交 9a3ac9bb）。
- AGENTS.md:44：测试时跑 `git diff --check` 的约定。
- CLAUDE.md、AGENTS.md（分支纪律部分）：分支与提交规则；我没有逐行取行号。
- README.md:35、:52：`git clone` 安装说明。
- claude-memory/feedback_work_on_master.md:1–5：「Git 分支偏好」记忆文件。
- scripts/sync_claude_memory.sh:5、:27：把记忆镜像进仓库后手工 git add/commit/push 的提示。
- scripts/setup_claude_hook.sh、scripts/hooks/session_start.sh：SessionStart hook 里的 git pull 逻辑。
- scripts/setup_codex.sh、scripts/codex_skill_contract.py、scripts/test_codex_control_plane.py、scripts/test_codex_skill_contract.py、scripts/test_codex_docs.py、scripts/test_sync_agent_assets.py、scripts/book_finish.py：Codex 适配、同步脚本、测试里的 git 调用。
- skills/sync/SKILL.md:68–69：/sync 流程，`git pull --ff-only`、不得用无边界 `git add .`。
- skills/daily-video-gen/SKILL.md:619–631、:705–707：产物 add/commit/push 规则。
- skills/online-daily-gen、deeparch-video-gen、deeparch-video-script、socratic-video-gen、primer-to-deep-video-gen、book-video-gen、blog-deepread-video-gen、deeparch-html-video-gen、topic-gen-video、kernel-trace-gen-video 的 SKILL.md：同类提交/推送步骤。
- docs/codex-parity-matrix.md（52 次）、docs/codex-runbook.md、docs/codex-skill-evaluation.md：Codex 迁移的 git 流程说明。
- docs/superpowers/plans/*.md（约 15 个）、docs/superpowers/specs/*：各项目开发计划里的 commit 步骤。
- tests/fixtures/codex_skill_scenarios.json：Codex 技能场景用例里的 git 命令。
- online-seeds-output/zh/2026-09-15 01/sources/*/README.md、2026-10-18 01/sources/pagecache-rcu/README.md：素材缓存的取数来源说明。

---

## 2. git_warehouse 两个脚本

### 2.1 是什么

同一个动画的两个实现，STORY_ID 都是 `git-warehouse`：

- scripts/stories/git_warehouse.py：命令式插件，用 PIL 逐帧画像素风动画（render 生成器，默认 300 帧）。文档串（行 1–13）说明在 vmd 里用 `[visual: analogy title=快递仓库与Git四对象]` + `[story: git-warehouse]` 调用。
- scripts/storyboards/git_warehouse.py：声明式 Storyboard（演员 + 阶段 + 动作 + 字幕），第 4 行自述「迁移自 stories/git_warehouse.py 的声明式版本」。
- 创建与迁移（git log）：stories 版 0e9b3a70，2026-03-31 16:31「feat: add git-warehouse story plugin for analogy animation」；e6ce1533，2026-04-01 16:56「migrate 92 analogy stories to declarative storyboards」；38df312a，2026-06-30 改成绘制时读主题色。storyboard 版最早提交为 e6ce1533。

### 2.2 叙事方式

「快递仓库」整体类比：把 Git 的 4 个概念映射成仓库里的物件，分 6 个阶段（stories 版行 28–36 的 PHASES）：场景建立 → 包裹入库(blob) → 货架清单(tree) → 出库单(commit) → 标签贴纸(branch) → 总结。管理员 = 操作者；HEAD = 「你的手」。结论字幕：「Git 的秘密：用哈希做地址，用指针做分支」。

映射表：

| 仓库物件 | Git 概念 |
|---|---|
| 包裹 | blob |
| 货架清单 | tree |
| 出库单 | commit |
| 标签贴纸 | branch |
| 管理员的手 | HEAD |

使用情况：被 deeparch-video-output/zh/ 下 git-object-storage（vmd:33）、git-branch-tree-commit-blob（vmd:44）、git-internals-storage-and-branches（vmd:29）引用，也被 DMA-BUF 那期（见 (b) 第 1 项）复用。git-blob-commit-tree-objects、git-checkout、git-worktree、git-rebase-vs-merge、en 版：未在其 vmd 中找到该引用（用 `grep git-warehouse` 全仓库搜索得出，不排除其他写法）。

### 2.3 关于 Git 的事实性说法（逐条，带行号）

A. scripts/stories/git_warehouse.py

1. L4：「Git 四种底层对象」（blob/tree/commit/branch）。注意 branch 严格说不是对象而是引用；该脚本把它并列为「四对象」。真正的四种对象是 blob/tree/commit/tag（见 en 版 .desc.txt）。这是脚本的一个不严谨处。
2. L5、L123：blob 按内容编号，「内容寻址」，相同内容只存一份。
3. L131–134：示例包裹 A hello.txt / C copy.txt 内容相同，哈希均为 `95d09f`；B README.md 为 `3a4b5c`。
4. L149、L161：显示「SHA: 95d09f」「SHA相同 → 只存一份!」。
5. L170：存储结果只有 2 项：`95d09f → hello world(共享)`、`3a4b5c → # README`。（哈希只显示 6 位；`3a4b5c` 看起来是编的，不是真实 SHA-1，`95d09f` 我没核对是否真是 "hello world" 的哈希，不确定。）
6. L184、L214：tree 是目录结构，「清单记录：文件名 → 包裹编号」。
7. L193–198：tree 示例：根 tree `d4e5f6`，含 README.md → blob:3a4b5c、hello.txt → blob:95d09f、src/ → tree:7g8h9i（子 tree）；src 下 app.py → blob:a1b2c3、util.py → blob:d4e5f6。问题：`7g8h9i` 含 g/h/i，不是合法十六进制；`d4e5f6` 既是根 tree 又是 util.py 的 blob，重复，是占位。
8. L215：「子目录 → 另一张清单(子tree)」。
9. L216：「改一个文件 → 生成新清单」。（没说明未改部分会被复用。）
10. L228、L281：commit 是快照；「每张出库单 = 整个仓库的完整清单快照」。
11. L236–240：commit 链 C1:init（parent: --）→ C2:feat（parent: C1）→ C3:fix（parent: C2）；每个 commit 指向一个 tree（tree:aaa/bbb/ccc）。
12. L259、L261：commit 有 author 和日期字段（示例 `author: dev`、`2024-01-01`）。
13. L285：「通过 parent 指针形成链条 → 提交历史」。
14. L290、L351：branch 是指针；「创建分支 = 贴一张新标签 → 41字节文件」。（41 字节 = 40 位十六进制 + 换行，是 SHA-1 引用文件大小。）
15. L313–337：master 指向 C3，feature 指向 C2。
16. L344–352：HEAD 是「你的手」；「切换分支 = 把手移到另一张标签」。
17. L353：「所以 git branch 是秒级操作!」
18. L370–372：总结：blob = 内容寻址、相同内容只存一份；tree = 目录快照、文件名→包裹映射；commit = 完整快照 + parent 链 = 历史；branch = 41 字节指针、秒级创建。
19. L386：「Git 的秘密：用哈希做地址，用指针做分支」。

B. scripts/storyboards/git_warehouse.py

20. L9–14：同上，「类比 Git 四种底层对象」。
21. L21–26、L59–66、L70：包裹 A、C 内容重复，SHA 同为 `95d09f`，B 为 `3a4b5c`；「内容相同的包裹A和C共享同一个SHA，只存一份」。
22. L77–87：tree 记录 `hello.txt→blob:95d09f`、`README→blob:3a4b5c`；「货架清单记录文件名到包裹编号的映射，子目录是另一张清单」。
23. L94–106：commit C1→C2→C3 以 parent 连接；「每张出库单=完整快照」；「每次commit就是一张出库单，通过parent指针形成链条，构成提交历史」。
24. L113–124：master 指向 commit-3，feature 指向 commit-2；「41字节指针，秒级创建」；「创建分支就是贴一张标签，只有41字节，所以git branch是秒级操作」。
25. L140、L142：「Git的秘密：用哈希做地址，用指针做分支」；「blob内容寻址、tree目录快照、commit历史链、branch轻量指针，这就是Git的全部秘密」。

没有出现：packfile/delta、index/暂存区、merge/rebase、reflog、tag 对象、HEAD 实际文件内容。这些要靠那 8 篇补。

---

## 3. 8 个视频的 .desc.txt 要点

路径均为 deeparch-video-output/<lang>/<目录>/<目录>-video-script.desc.txt。

1. zh/git-object-storage
   - 钩子：改一个字符，Git 真的重存整个文件吗？逻辑层存完整快照，存储层却比差异存储还省。
   - 内容：三对象构成 Merkle 树；COW 子树复用（改一个文件只重建三个对象）；Packfile 四步（排序→滑动窗口→delta）；跨文件 delta 只看内容相似度；Git/LSM/InnoDB/Kafka 同一范式（前台追加+后台压缩）；SHA-1 内容寻址的四重价值；动手 cat-file/ls-tree/verify-pack。
2. zh/git-blob-commit-tree-objects
   - 钩子：每天 git commit，硬盘上到底创建了什么？Git 存快照不存差异，不浪费吗？
   - 内容：三对象结构；新增/修改/删除时创建与复用哪些对象；多级目录 tree 级联更新（叶到根重建，兄弟零拷贝）；快照 vs 差异的取舍；Packfile 逻辑快照/物理 delta；Index 暂存区二进制结构与 git status 性能；DAG 是分支、GC、同步的基础。
3. zh/git-branch-tree-commit-blob
   - 钩子：commit 不是你的代码变化，是一张完整快照的指纹。
   - 内容：四种底层对象（blob/tree/commit/branch）；内容寻址与自动去重；分支只需写 41 字节、O(1)；快照 vs 差异；Tree 复用与 Packfile；Commit DAG 与 rebase 为什么是重写历史；plumbing 命令 hash-object、cat-file。
4. zh/git-internals-storage-and-branches
   - 钩子：git add/commit/push 背后发生了什么？
   - 内容：四种对象（blob/tree/commit/tag）；SHA-1 去重与校验；分支 = 41 字节文件；Packfile 与 delta；三路合并（merge 与 rebase 的底层区别）；reflog 安全网（reset --hard 后能找回）；一次 add + commit 在磁盘上的完整过程。
5. zh/git-checkout
   - 钩子：几万个文件的 checkout 为什么「瞬间」完成？
   - 内容：blob/tree/commit；核心算法是三方对比（HEAD tree / 目标 tree / 工作区）；决策矩阵（覆盖/删除/创建/拒绝）；性能三板斧（跳过未变文件、Index stat cache、pack delta）；脏文件保护在用户态、`checkout -f` 绕过；Git 三区域 vs Linux VFS 的对应（tree/Index/WorkingTree ↔ inode/dentry/文件视图）；五个关键洞察。
6. zh/git-worktree
   - 钩子：一个仓库只能对应一个工作目录吗？
   - 内容：单工作目录痛点（stash 易丢、clone 磁盘翻倍）；图书馆类比（共享书库+独立阅览室）；add/list/remove/prune；`.git` 文件指针找共享对象库；immutable objects 共享、mutable 上下文隔离；同一分支不能双 checkout 的原因（静态约束消灭并发 bug）；线程、Docker、Btrfs 同一哲学。
7. zh/git-rebase-vs-merge
   - 钩子：Merge 和 Rebase 底层居然用同一个算法？
   - 内容：厨师改菜谱类比；Three-Way Merge（为何必须三方、diff3 逐区域比较与冲突判定）；Cherry-Pick 循环（rebase 逐个重放，SHA 必须变）；对象模型如何决定 merge 非破坏、rebase 重写历史；ort vs recursive（merge-ort 约 50 倍性能，Elijah Newren）；决策树（公共分支 merge、私有分支 rebase）；reflog、rerere、force-with-lease、ORIG_HEAD。
8. en/git-internals-storage-and-branches
   - 钩子：you run git commit every day, but do you know what happens when you hit enter? Git stores snapshots, not diffs.
   - 内容：content-addressable storage；四种对象；structural sharing；packfile delta；branches are 41-byte text files；HEAD、index、three-tree model；three-way merge；reflog；「按回车到 commit 完成之间的 25ms」端到端时间线；plumbing 命令从零手搭一个 commit。（与 zh 的 git-internals-storage-and-branches 对应，英文版。）

观察：#2、#3、#4 和 en 版大幅重叠（对象模型 + 41 字节分支 + packfile）；#1 偏存储层与跨系统类比；#5、#6、#7 是各自独立的命令级主题；#7 对 merge/rebase 讲得最深。

---

## 4. 选题与发布记录

结论：全部未找到。8 个 Git 视频没有任何选题清单行、BV 号、发布日期或合集记录。

逐处核对：

- topics/：没有 Git 子目录（zh：claude-code-internals、cpu-os-contract、distributed-cluster-core、epoll-vs-select、g1gc、juc-aqs-java-concurrency、kafka-why-fast、kernel-data-structures、linux-vfs-to-block、macos-linux-vm、openclaw、perf-essence、sched-ext、spring-request-hooks、url-to-page、vpn-deep-dive；en：openclaw；另 topics/sched-ext、topics/spring-aop）。
- seeds/：11 个清单（database/distributed/gpu/jvm/linux_kernel_source_deep_500/linux-system-depth/llm/middleware/networking/spring + hot_topics_history.md）。用 `\bgit\b` 与「rebase/cherry/worktree/版本控制/bisect/分支合并」搜索，只命中：
  - seeds/linux_kernel_source_deep_500_bilibili.md:1796–1797：`569. **内核回归何时引入？二分定位如何避开坏样本**` / `关键词：git bisect、可复现步骤、不可测试提交 | 难度：⭐⭐⭐`。这是计划中的内核选题，不是 Git 教学，也没发现它被做过。
  - seeds/linux_kernel_source_deep_500_bilibili.md:1560：`关键词：tracepoint、DECLARE_TRACE、jump_label、static_branch`（内核 static_branch，非 Git）。
  - seeds/gpu_100…、distributed_100…、llm_100… 里 `git` 的命中我只看到文件名，没有看具体行；抽查判断多为 URL 或工具名，不确定。
- seeds/hot_topics_history.md：搜 git 无命中。
- online-seeds/online_topics_history.md：24 行命中 git，全是 kernel.googlesource.com 的补丁链接（行 258–318），选题本身不是 Git。该文件里没有 Git 工具相关选题。
- SEASONS.md：没有 Git 合集。表格（行 1–14）只有 8 个合集；Git 视频按规则会落到「软件架构思维 | 7484674 | 以上都不匹配时的默认合集」（SEASONS.md:14），也可能被手工分配，不确定。
  - 原行：`| 软件架构思维 | 7484674 | 以上都不匹配时的默认合集 |`
- README.md：只有 `git clone`（行 35、52），无 Git 选题。
- deepread-sources/scouted_history.json、online-seeds-output 下的 bilibili-collection-check.json / remote-collection-verification.json：含 BV 号，但按 `git-` 关键词筛路径未发现 Git 视频条目；没有逐个打开核对每个 BV，所以只能说「文件名层面未找到」。
- 8 个目录内都只有 3 个文件（-deeparch.md、-video-script.vmd、-video-script.desc.txt），没有 .mp4.done、.mp4.publish.json、cover 文件。可对比 online-seeds-output 里已发布视频目录通常带 .mp4.done 和 .mp4.publish.json（如 2026-07-16 01）。说明这 8 篇在仓库里没有渲染/上传回执。
- 唯一的佐证是提交信息：b014fba4（2026-04-13 01:22）`daily-video-gen: rendered [git]切分支凭什么能瞬间完成？Git Checkout三方对比算法`。这是 git-checkout 的视频标题，「[git]」应是每日流水线里的分类标签，说明该篇走过 daily-video-gen 流水线并标记为 rendered（该提交只加了 3 个文本文件，没有 .mp4.done，所以「rendered」是否真的渲染并上传，不确定）。另 6439c56b 的提交信息为「feat: add git-worktree 深度架构分析视频产物」。

已做未做汇总：

- 已做（有内容产物、无发布记录）：8 篇（见第 3、5 节）。
- 计划中未做、与 Git 相关：仅 seeds/linux_kernel_source_deep_500_bilibili.md:1796–1797 第 569 条（git bisect 关键词，内核回归二分定位）。
- 其他想到但未在任何清单里找到的 Git 选题（如 reflog、packfile 单独成篇、submodule、stash、hooks）：未找到。

---

## 5. 8 篇的先后顺序与写作日期

文件 mtime 全部是 7 月 20 日 14:52（`ls -l` 显示 git-object-storage 为 `7月 20 14:52:12 2026`，这是 checkout/克隆时间，不是写作时间，不可用）。每个目录在 `git log` 中只有 1 个提交，所以日期以首次入库提交为准。入库提交可能晚于实际写作，只能给出「不晚于」。

| 顺序 | 目录 | 首次提交 | 提交号 | 提交信息 |
|---|---|---|---|---|
| 1 | zh/git-internals-storage-and-branches 与 en/git-internals-storage-and-branches（同一提交） | 2026-03-31 17:23 | a3c769c2 | chore: sync text artifacts (md/vmd/txt) — git-internals-storage-and-branches zh+en |
| 2 | zh/git-object-storage | 2026-03-31 21:14 | ff4f2b46 | chore: sync text artifacts (md/vmd/py/txt) |
| 3 | zh/git-rebase-vs-merge | 2026-04-01 00:53 | 281a10ad | chore: sync text artifacts (md/vmd/txt) — git-rebase-vs-merge --long |
| 4 | zh/git-branch-tree-commit-blob | 2026-04-01 06:32 | d0ef65cc | feat: add deeparch artifacts for git-branch-tree-commit-blob |
| 5 | zh/git-blob-commit-tree-objects | 2026-04-03 12:22 | 2f59a21c | feat: add deeparch artifacts for git-blob-commit-tree-objects |
| 6 | zh/git-checkout | 2026-04-13 01:22 | b014fba4 | daily-video-gen: rendered [git]切分支凭什么能瞬间完成？Git Checkout三方对比算法 |
| 7 | zh/git-worktree | 2026-04-13 14:15 | 6439c56b | feat: add git-worktree 深度架构分析视频产物 |

判断：
- 前 5 篇在 2026-03-31 至 04-03 这几天内连续入库，第 6、7 篇隔了 10 天（04-13，同一天）。
- git-warehouse 动画插件在 2026-03-31 16:31（0e9b3a70）创建，早于上述 internals 入库（17:23），晚于更早的常规内核素材；它被 internals、object-storage、branch-tree-commit-blob 引用，说明这三篇与动画是同一批做的。blob-commit-tree-objects、checkout、worktree、rebase-vs-merge、en 未引用。
- 前 5 篇的提交信息是「sync / add deeparch artifacts」这类批量同步，说明实际写作可能早于提交，具体先后不确定。
- 若 `--follow` 追到更早历史（如目录改名），我只用 `git log --format … -- <路径>` 查到各目录仅 1 个提交；没有重命名证据。
- 同一主题（blob/tree/commit）有 4 个先后几乎同期的版本（internals、object-storage、branch-tree-commit-blob、blob-commit-tree-objects）。这更像是同一选题在不同批次被重复生成/改写，而不是系列。没有找到说明这一点的文档，属推测。

---

## 附：我没做/没确定的事

- 没有打开 8 个目录内的正文（按要求）；第 3 节只读了 .desc.txt。
- 没有逐个核对中文关键词命中的 ~60 个文件，只抽查了前 20 个左右（均为非 Git 含义）。
- 没有读 CLAUDE.md、AGENTS.md 的分支纪律段落的具体行号。
- .x-sync/ 被排除，未看其中的 scan.json 内容（只作为存在记录提到）。
