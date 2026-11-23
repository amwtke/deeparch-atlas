# Git 核心原理 · 第一篇：Git 是什么

> 天天用 git，你真的知道 git 怎么存储代码文件，怎么维护它们的版本、分支、提交的吗？git 的三个核心对象你又了解多少？这部大电影就帮你一次性了解透彻。

这一篇不讲道理，先看东西。我们拿一个只有三个文件的小仓库，把常用的几条命令各跑一遍，每跑一条就打开 .git 目录，看它到底改了什么。文中每个说法都对应一份真实日志，步骤号（S00 到 S11）可以在 `src/logs/` 里找到原文。

## §0 先说结论

一句话说 Git 是什么：**Git 把每次提交存成一份完整快照，用哈希给内容编号，用分支名指向某次提交。**

展开成四条：

1. 版本存在对象库里。核心对象只有三种：**blob** 存一个文件的内容，**tree** 存一个目录里有哪些名字，**commit** 存一次提交。对象写进去以后不再修改。
2. 分支是一个 41 字节的文件，里面是一个提交的哈希。建分支就是写出这样一个文件。
3. **index** 是下一次提交的文件清单。`git add` 往里登记，`git commit` 按它生成提交，切分支时它和工作目录一起被更新。
4. 这个实验里，三次提交一共产生 13 个对象。没改过的 README.md 三次提交共用同一个 blob，只存了一份。

下面按实验的顺序，把这四条逐条找出证据。

## §1 一张总图：三个区域

结论：Git 管的东西分在三个区域里，每条常用命令都是把内容从一个区域写到另一个区域。

![三个区域：工作目录、index、版本库（对象库与引用）](pics/01-overview.svg)

从图上能读出五件事：

1. Git 管的东西分三个区域：工作目录、暂存区 index、版本库。版本库里有两样：对象库和引用。
2. index 在用法上是单独的一个区域，在磁盘上是一个文件 `.git/index`。
3. `git add` 做两件事：把文件内容存成 blob 放进对象库；在 index 里记下这个 blob 的哈希。
4. `git commit` 做两件事：按 index 生成 tree 和 commit 存进对象库；把当前分支改成指向新提交。add 和 commit 再往细拆一共五步，§2.5.3 逐步看。
5. 切分支是反方向：从引用查到目标提交，从对象库取出内容，更新 index 和工作目录。

四件事落在图上哪里：

| 要弄清的事 | 落在图上哪里 |
|---|---|
| 版本怎么存 | 对象库 |
| 分支怎么建、怎么切 | 引用 |
| 切分支时文件怎么换 | 引用、对象库、index、工作目录这条路径 |
| 三个区域各管什么 | 整张图 |

下面用一个真实的小仓库，把图上每个格子、每条箭头各看一遍。

## §2 拿一个小仓库实际走一遍

### §2.0 实验怎么做的

结论：整个实验是一个脚本，在一个空目录里连续跑 11 步，每步一个日志文件。

环境取自 S00：git 2.54.0（Apple Git-157），系统 Darwin 27.0.0。

![S00 环境](pics/01-shot-s00-env.svg)

仓库叫 demo，先后有三个文件：

- README.md，43 字节。
- src/main.c，第一版 76 字节，第二版 81 字节。第二版只把输出的字符串从 `hello` 改成 `hello, git`。
- src/util.c，44 字节。

三个文件的内容（取自脚本和 S02、S05、S08 的日志）。

README.md 一共两行：

```
# demo
A tiny repo for looking inside Git.
```

src/main.c 的两版和 src/util.c：

```c
/* src/main.c 第一版 */
#include <stdio.h>

int main(void) {
    printf("hello\n");
    return 0;
}
```

```c
/* src/main.c 第二版，只改了 printf 那一行 */
#include <stdio.h>

int main(void) {
    printf("hello, git\n");
    return 0;
}
```

```c
/* src/util.c */
int add(int a, int b) {
    return a + b;
}
```

读日志时要知道这几点：

1. 脚本固定了作者、邮箱和每次提交的时间，所以日志里 `git commit` 前面带着 `GIT_AUTHOR_DATE=… GIT_COMMITTER_DATE=…`。这样做是为了让结果可以复现：同一个脚本在本机先后跑了四遍，每遍都在一个新的空目录里，13 个对象的哈希每遍完全相同。
2. 日志里有三种行：`$ ` 开头是实际执行的命令；`# ` 开头是脚本加的说明；其余是命令的原始输出。
3. S01 到 S11 的每一步结尾都有一段「三个区域现在的样子」：工作目录的文件清单、`git ls-files -s`（index 里登记了什么）、HEAD 和各分支文件的内容、.git 里新增了哪些文件和哪些文件内容变了。
4. 最后那两个清单（新增、内容变了）是脚本对比前后两次快照算出来的，不是 git 的输出。
5. 图是把日志逐字渲染成终端样式，不是窗口截图。原始日志在 `src/logs/`，脚本在 `src/01-what-demo.sh`。
6. 第 5 步另有四份补充实验，都是先把仓库做到第一次提交之后再开始：
   - `src/01-what-stop-before-ref.sh`：五条底层命令只做前四条就停，日志 `src/logs/S05za-stop-before-ref.log`，见 §2.5.4。
   - `src/01-what-moments.sh`：把第 5 步拆成三个时刻分别打印，日志 `src/logs/S05x-moments.log`，见 §2.5.1。
   - `src/01-what-third.sh`：add 之后改成第三版、不再 add 就提交，日志 `src/logs/S05y-third-version.log`，见 §2.5.2。
   - `src/01-what-plumbing.sh`：用五条底层命令重做第 5 步，日志 `src/logs/S05z-plumbing.log`，见 §2.5.3。
7. 第 6 步另有一份补充实验，先把仓库做到第二次提交之后再开始：`src/01-what-branch-by-hand.sh`，建分支后看 `git log`，再手写两个分支文件，日志 `src/logs/S06x-branch-by-hand.log`，见 §2.6.1。

### §2.1 新建仓库（S01）

结论：`git init` 之后 .git 里已经有一批文件，但没有任何对象、没有分支文件、没有 index。

![S01 git init，第 1 张](pics/01-shot-s01-init-a.svg)

![S01 git init，第 2 张](pics/01-shot-s01-init-b.svg)

从输出里能读出：

1. .git 里已经有 HEAD、config、description、info/exclude，以及 hooks/ 下的 14 个示例脚本（`.sample` 结尾）。
2. objects/ 和 refs/ 下只有空目录：objects/info、objects/pack、refs/heads、refs/tags。
3. HEAD 的内容是 `ref: refs/heads/main`，但 `.git/refs/heads/main` 这个文件此时还不存在，因为还没有任何提交。
4. 此时没有 `.git/index` 这个文件。

### §2.2 写两个文件（S02）

结论：只在工作目录里写文件，Git 不保存任何东西。

![S02 写两个文件](pics/01-shot-s02-write.svg)

从输出里能读出：

1. 工作目录多了 README.md 和 src/main.c。
2. .git 里没有任何文件新增，也没有任何文件内容变化。
3. `git status --short` 显示 `?? README.md` 和 `?? src/`：Git 看到了它们，但没有登记。
4. `git ls-files -s` 没有输出，index 里什么都没有。

### §2.3 git add（S03）

结论：`git add` 之后，文件内容进了对象库，文件名登记在新出现的 index 里。

![S03 git add](pics/01-shot-s03-add.svg)

从输出里能读出：

1. .git 新增三个文件：`.git/index` 和两个对象文件。
2. 两个对象的类型都是 blob，大小 43 和 76 字节，正好等于两个文件的字节数；`git cat-file -p` 打出来的就是文件内容。
3. blob 里只有内容，没有文件名。文件名登记在 index 里：`git ls-files -s` 每行是 模式、blob 的哈希、一个 0、路径。（那个 0 的含义后面的篇章讲，这里只说它存在。）
4. 对象文件的存放位置：哈希的前 2 位是目录名，后 38 位是文件名，例如 `1a1d68e…` 存在 `.git/objects/1a/1d68ef…`。
5. 对象文件是压缩过的，`file` 命令的输出是 `zlib compressed data`，不能直接当文本打开，所以要用 `git cat-file` 看。
6. 此时还没有提交，refs/heads/ 下仍然没有文件。

README.md 对应的 blob 是 `1a1d68e`，src/main.c 第一版对应的 blob 是 `21c9551`。

### §2.4 第一次提交（S04）

结论：第一次提交新增了 3 个对象，并且第一次出现了分支文件 `.git/refs/heads/main`。

![S04 第一次提交，第 1 张](pics/01-shot-s04-commit1-a.svg)

![S04 第一次提交，第 2 张](pics/01-shot-s04-commit1-b.svg)

从输出里能读出：

1. 新增 3 个对象，加上 `.git/refs/heads/main`、两个日志文件（`.git/logs/HEAD`、`.git/logs/refs/heads/main`）和 `.git/COMMIT_EDITMSG`。
2. 3 个新对象是：一个 commit（`5e79627`）、一个根目录的 tree（`f50ddd4`）、一个 src 目录的 tree（`ad2abc3`）。
3. `.git/refs/heads/main` 出现了，41 字节，内容是这次提交的 40 位哈希加一个换行。
4. 到这里对象库里共 5 个对象：2 个 blob、2 个 tree、1 个 commit（`git count-objects -v` 的 count 是 5）。

commit `5e79627` 的内容（`git cat-file -p HEAD`）：

```
tree f50ddd4220234df7fe7e3c446efacf9143496191
author Demo User <demo@example.com> 1795226400 +0800
committer Demo User <demo@example.com> 1795226400 +0800

first commit
```

里面有根 tree 的哈希、作者、提交者、时间、提交说明。没有文件内容，也没有「改了哪几行」。时间写成「从 1970 年起的秒数加时区」，`1795226400 +0800` 就是脚本固定的 2026-11-21 10:00:00（北京时间）。

根 tree `f50ddd4` 有两行：README.md 对应 blob `1a1d68e`；src 对应另一个 tree `ad2abc3`。

```
100644 blob 1a1d68ef1537738d7a47fa2ed5b6c588f7cf1420	README.md
040000 tree ad2abc3ce46872d5b75f87e03951e5fde3aaa17e	src
```

src 这个 tree `ad2abc3` 只有一行：main.c 对应 blob `21c9551`。

```
100644 blob 21c95519c0624784ddc4edbbd0057a6bf3db08a8	main.c
```

每行开头的数字是模式：`100644` 表示普通文件，`040000` 表示目录。第二列写着这一行指向的对象是 blob 还是 tree。一个目录对应一个 tree；目录里还有子目录，就在 tree 里再登记一个 tree。

连接关系是这样的：main 这个文件里是 commit 的哈希；commit 里是根 tree 的哈希；根 tree 里是 blob 和子 tree 的哈希。从分支名出发，顺着哈希能找到这次提交的每一个文件。

### §2.5 改一个文件，第二次提交（S05）

结论：只改了 main.c，新提交仍然列出全部文件，没改的 README.md 复用原来的 blob。

![S05 第二次提交，第 1 张](pics/01-shot-s05-commit2-a.svg)

![S05 第二次提交，第 2 张](pics/01-shot-s05-commit2-b.svg)

从输出里能读出：

1. 改完 main.c、还没 add 时，`git status --short` 显示 ` M src/main.c`：工作目录和 index 不一样了。这一步中间的两个时刻（add 之前、add 之后）在 §2.5.1 拆开看。
2. add 加 commit 之后新增 4 个对象：main.c 第二版的 blob（`cb4f446`）、新的 src tree（`83494ae`）、新的根 tree（`8983cd7`）、新的 commit（`30dd457`）。对象库共 9 个。
3. 新 commit 比第一次多一行 `parent 5e79627…`，指向上一次提交。
4. 新的根 tree 里 README.md 仍然对应 blob `1a1d68e`，和第一次提交完全一样：README.md 没改，就没有再存一份。
5. 新的根 tree 仍然列出了全部条目（README.md 和 src），不是只列改动的部分。每次提交记录的是整个目录当时的样子，这就是「快照」。
6. main.c 第一版的 blob `21c9551` 还在对象库里，没有被修改也没有被删除。
7. `.git/refs/heads/main` 的内容从 `5e79627…` 变成 `30dd457…`。

把两次提交的根 tree 放在一起比：

| 条目 | 第一次提交的根 tree `f50ddd4` | 第二次提交的根 tree `8983cd7` | 变了吗 |
|---|---|---|---|
| README.md | blob `1a1d68e` | blob `1a1d68e` | 没变，同一个 blob |
| src | tree `ad2abc3` | tree `83494ae` | 变了，新的 tree |

只改了 main.c 一个文件，为什么新增的对象有 4 个？顺着目录往上看：

1. main.c 的内容变了，所以有一个新的 blob `cb4f446`。
2. src 这个 tree 里登记着 main.c 的 blob 哈希。哈希变了，src 的 tree 就是一个新对象 `83494ae`，它只有一行：main.c 对应 `cb4f446`。
3. 根 tree 里登记着 src 的 tree 哈希。这个哈希也变了，所以根 tree 也是一个新对象 `8983cd7`。
4. 再加上新的 commit `30dd457`。

也就是说：改一个文件，从它所在的目录到根目录，每一层的 tree 都换成新的；没改的文件和目录继续用原来的对象。

第二次提交的 commit：

```
tree 8983cd7ea0dbe7614427ad56dd1ba396ce9e4acd
parent 5e79627c3727b78a3fa7acf0bb86864026214ae1
author Demo User <demo@example.com> 1795226700 +0800
committer Demo User <demo@example.com> 1795226700 +0800

second commit
```

#### §2.5.1 把这一步拆成三个时刻：三处的 main.c 各是哪一版

结论：改完文件，只有工作目录是第二版。`git add` 之后，index 换成第二版，第二版的内容也已经存进对象库，但 main 指向的提交里还是第一版。`git commit` 之后三处才一致。

初稿写完后留了一个问题：第 5 步里，main.c 改成第二版、还没 `git add` 的那一刻，工作目录、index、版本库里的 main.c 各是哪一版？`git add` 之后、`git commit` 之前呢？

你的回答（原话）：

> 工作目录第二版，index与版本库都是第一版

这说的是第一个时刻，和实测一致。第二个时刻当时没有答，下面按实测补上。

主实验的 S05 是把改文件、add、commit 连着跑完才打印三个区域，中间两个时刻看不到。所以另写了一个脚本 `src/01-what-moments.sh`：先把仓库做到第一次提交之后（脚本检查过 HEAD 是 `5e79627`，和主实验相同），再把第 5 步拆成三个时刻，每个时刻打印同样几样东西。日志是 `src/logs/S05x-moments.log`，在两个新的空目录里各跑了一遍，两份日志逐字节相同。

![S05x 三个时刻，第 1 张](pics/01-shot-s05x-moments-a.svg)

![S05x 三个时刻，第 2 张](pics/01-shot-s05x-moments-b.svg)

把三个时刻放在一起：

| 看什么（用的命令） | 时刻 1：改完，没 add | 时刻 2：add 完，没 commit | 时刻 3：commit 完 |
|---|---|---|---|
| 工作目录里的 main.c | 第二版 | 第二版 | 第二版 |
| index 登记的 main.c（`git ls-files -s`） | `21c9551`，第一版 | `cb4f446`，第二版 | `cb4f446`，第二版 |
| 对象库里有没有第二版的 blob `cb4f446`（`git cat-file -t`） | 没有，命令报错 | 有，输出 `blob` | 有 |
| main 指向的提交里的 main.c（`git ls-tree -r HEAD`） | `21c9551`，第一版 | `21c9551`，第一版 | `cb4f446`，第二版 |
| `.git/refs/heads/main` 的内容 | `5e79627…` | `5e79627…` | `30dd457…` |
| 对象总数（`git count-objects`） | 5 | 6 | 9 |
| `git status --short` | ` M src/main.c` | `M  src/main.c` | 没有输出 |
| `git diff --name-only` | src/main.c | 没有输出 | 没有输出 |
| `git diff --cached --name-only` | 没有输出 | src/main.c | 没有输出 |

表里有四格不是那一刻直接打印出来的，依据如下：

- 工作目录那一行：时刻 1 用 `git hash-object src/main.c` 算过，结果是 `cb4f446`，就是第二版。时刻 2、时刻 3 没有再算，依据是这之后没有任何命令改过这个文件。
- 时刻 1 的 main 文件内容：这一刻没有打印这个文件，依据是脚本在这之前检查过 HEAD 等于 `5e79627`。
- 时刻 3 对象库里有 `cb4f446`：这一刻没有再查，依据是主实验 S11 的对象清单里有它。

从表里能读出：

1. 时刻 1 和你的回答一致。`git hash-object` 只算哈希、不写入：它算出工作目录里的 main.c 是 `cb4f446`，而 index 和 main 指向的提交里登记的都是 `21c9551`，对象库里也查不到 `cb4f446`。
2. 时刻 2 要把「版本库」拆成对象库和引用两样才能回答。
   - 对象库：第二版的 blob 已经在里面了。对象总数从 5 变成 6，多出来的就是它。
   - 引用：main 文件还是 `5e79627…`，这次提交里的 main.c 还是第一版。
   - 所以这一刻的准确说法是：第二版的内容已经存进版本库，但还没有任何提交记着它。
3. `git add` 做的两件事在这里分别看到了：把内容存成 blob（对象总数 5 → 6）；把 index 里 src/main.c 这一行的哈希从 `21c9551` 换成 `cb4f446`。
4. `git commit` 没有再存文件内容。时刻 2 到时刻 3 对象总数从 6 变成 9，新增的 3 个是 src tree `83494ae`、根 tree `8983cd7`、commit `30dd457`：S05 的新增清单一共 4 个对象，除去时刻 2 就已经存在的 blob，剩下这 3 个。另外 main 文件从 `5e79627…` 变成了 `30dd457…`。
5. `git status --short` 每行开头有两列。时刻 1 的 `M` 在第二列，这时不一样的是工作目录和 index。时刻 2 的 `M` 在第一列，这时不一样的是 index 和 main 指向的提交。
6. `git diff` 比的是工作目录和 index，`git diff --cached` 比的是 index 和当前提交。证据：
   - 时刻 2，工作目录（第二版）和提交（第一版）不一样，`git diff` 却没有输出，因为工作目录和 index 一样。
   - 时刻 1，工作目录和提交同样不一样，`git diff --cached` 却没有输出，因为 index 和提交一样。
   - 平时 add 完再敲 `git diff` 看不到刚才的改动，原因就在这里。
7. 时刻 3 用 `git cat-file -t` 查第一版的 blob `21c9551`，仍然是 `blob`：新版本存进来，旧版本原样留着。

合起来：`git add` 之后，index 和工作目录一致；`git commit` 之后，最新提交和 index 一致。

留一个问题：如果在时刻 2 之后又把 main.c 改了一次（第三版），没有再 add 就直接 commit，这次提交里的 main.c 是哪一版？回答和实测在 §2.5.2。

#### §2.5.2 提交只看 index：改成第三版、不 add 就提交

结论：`git commit` 按 index 生成提交，不读工作目录。add 之后再改的内容，不会进这次提交。

上一小节末尾的问题：add 之后又把 main.c 改成第三版，没有再 add 就直接 commit，这次提交里的 main.c 是哪一版？

你的回答（原话）：

> 答案，应该是第二版。

实测是第二版。脚本是 `src/01-what-third.sh`，日志是 `src/logs/S05y-third-version.log`，同样跑了两遍，两份日志逐字节相同。第三版只把 printf 那一行改成 `printf("hello, git v3\n");`。

![S05y 第三版不 add 就提交，第 1 张](pics/01-shot-s05y-third-version-a.svg)

![S05y 第三版不 add 就提交，第 2 张](pics/01-shot-s05y-third-version-b.svg)

| 看什么（用的命令） | 改成第三版之后，commit 之前 | commit 之后 |
|---|---|---|
| 工作目录里的 main.c（`git hash-object`） | `0d38494`，第三版 | `0d38494`，第三版 |
| index 登记的 main.c（`git ls-files -s`） | `cb4f446`，第二版 | `cb4f446`，第二版 |
| main 指向的提交里的 main.c（`git ls-tree -r HEAD`） | 第一版（这一刻没有打印，依据是当前提交还是 `5e79627`） | `cb4f446`，第二版 |
| 当前提交（`git rev-parse HEAD`） | `5e79627…`（这一刻没有打印，脚本开头检查过） | `30dd457…` |
| `git status --short` | `MM src/main.c` | ` M src/main.c` |

从输出里能读出：

1. commit 之前，三处是三个不同的版本：工作目录第三版，index 第二版，main 指向的提交第一版。`git status --short` 显示 `MM`：第一列的 M 是 index 和提交不一样，第二列的 M 是工作目录和 index 不一样，和 §2.5.1 第 5 条对得上。
2. commit 之后，提交里的 main.c 是 `cb4f446`。`git cat-file -p HEAD:src/main.c` 打印出来的那一行是 `printf("hello, git\n");`，是第二版。
3. 这次提交的哈希是 `30dd457…`，和主实验 S05 的第二次提交一模一样。主实验提交时工作目录里是第二版，这里是第三版，提交的哈希却相同。也就是说，提交里有什么由 index 决定，和提交那一刻工作目录里是什么没有关系。
4. 第三版的内容没有进对象库：拿它的哈希 `0d38494` 去查，`git cat-file -t` 报错；对象总数是 9，和主实验同一时刻一样。第三版这时只存在于工作目录。
5. commit 之后 `git status --short` 是 ` M src/main.c`，`git diff --name-only` 仍然列出 src/main.c：工作目录和 index 还是不一样。要让第三版进下一次提交，得再 add 一次。

commit 为什么不看工作目录，下一小节拆开看。

#### §2.5.3 这张表的原理：把 add 和 commit 拆成五步

结论：`git add` 对三个区域做的事可以拆成两步，`git commit` 可以拆成三步。五步里每一步只写一个地方，§2.5.1 那张表里每一格的变化都能对到其中一步。commit 的三步没有一步读工作目录。

你看了三个时刻的对照表之后说（原话）：

> 所以这个表的原理要讲透。

要看清 add 和 commit 各自改了哪里，需要把它们拆开，一步只做一件事。Git 除了平时用的命令，还带着一批这样的底层命令。在本机敲 `git help -a`，下面用到的五条都列在 Low-level Commands / Manipulators 这一组，`git add` 和 `git commit` 列在 Main Porcelain Commands 这一组（这条是写稿时直接敲的，没有进日志）。

脚本 `src/01-what-plumbing.sh` 不用 `git add` 和 `git commit`，改用五条底层命令把第 5 步重做一遍，每条命令之后列出 .git 里新增了哪些文件、哪些文件内容变了。日志是 `src/logs/S05z-plumbing.log`，跑了两遍，两份日志逐字节相同。

![git add 和 git commit 拆成五步，每一步只写一个地方](pics/01-add-commit-steps.svg)

从图上能读出：

1. 每一行只有一格是亮的：每一步只写一个地方。
2. 前两步合起来是 `git add`，后三步合起来是 `git commit`。
3. 第 ① 步是唯一碰工作目录的一步，而且只读不写。
4. 对象库在第 ①、③、④ 步各变大一次，依次存进 blob、tree、commit。
5. main 到第 ⑤ 步才改。

实际输出：

![S05z 用五条底层命令重做第 5 步，第 1 张](pics/01-shot-s05z-plumbing-a.svg)

![S05z 用五条底层命令重做第 5 步，第 2 张](pics/01-shot-s05z-plumbing-b.svg)

五步各做了什么（「新增」「内容变了」两列取自日志里脚本前后对比的清单）：

| 步 | 底层命令 | 做了什么 | .git 里新增 | .git 里内容变了 | 对象总数 |
|---|---|---|---|---|---|
| 1 | `git hash-object -w src/main.c` | 读工作目录里的文件，存成 blob，打印它的哈希 `cb4f446` | 1 个对象文件：`cb4f446` | 没有 | 5 → 6 |
| 2 | `git update-index --cacheinfo 100644,cb4f446…,src/main.c` | 把 index 里 src/main.c 这一行的哈希换成 `cb4f446` | 没有 | `.git/index` | 6 |
| 3 | `git write-tree` | 按 index 生成 tree：src 的 tree `83494ae` 和根 tree `8983cd7`，打印根 tree 的哈希 | 2 个对象文件：`83494ae`、`8983cd7` | `.git/index` | 6 → 8 |
| 4 | `git commit-tree 8983cd7… -p 5e79627… -m 'second commit'` | 生成 commit 对象，里面写着根 tree、parent、作者、时间、说明，打印它的哈希 `30dd457` | 1 个对象文件：`30dd457` | 没有 | 8 → 9 |
| 5 | `git update-ref refs/heads/main 30dd457…` | 把 main 文件的内容改成新提交的哈希 | 没有 | `.git/refs/heads/main`，以及 `.git/logs/` 下的两个日志文件 | 9 |

把五步对回 §2.5.1 那张表。时刻 1 是五步之前，时刻 2 是第 2 步做完，时刻 3 是第 5 步做完：

| 表里的变化 | 是哪一步造成的 |
|---|---|
| 时刻 1 到时刻 2，「对象库里有没有第二版」从没有变成有，对象总数 5 → 6 | 第 1 步存了 blob `cb4f446` |
| 时刻 1 到时刻 2，「index 登记的」从第一版变成第二版 | 第 2 步改了 `.git/index` |
| 时刻 2 到时刻 3，对象总数 6 → 9 | 第 3 步存了两个 tree，第 4 步存了一个 commit |
| 时刻 2 到时刻 3，「main 指向的提交里」从第一版变成第二版 | 第 5 步把 main 文件改成 `30dd457…` |
| 「工作目录」三个时刻都是第二版 | 五步里只有第 1 步碰工作目录，只读不写 |

有一处表里看不出来：第 4 步做完时，新的 commit 已经在对象库里了，但日志里这一步之后打印的 main 文件还是 `5e79627…`。要到第 5 步，main 才指向新提交。停在第 4 步时仓库是什么样，§2.5.4 单独看。

怎么知道这五步和 `git add` 加 `git commit` 做的是一回事：

- 五步做完，`git cat-file -p HEAD` 的全文和主实验 S05 日志里的第二次提交逐行相同。
- 根 tree 是 `8983cd7`，commit 是 `30dd457`，和主实验用 `git add`、`git commit` 得到的哈希完全相同。
- `git ls-tree -r HEAD` 列出的两个 blob 是 `1a1d68e` 和 `cb4f446`，也和主实验相同。
- 做完之后 `git status --short` 没有输出，三处一致。

这张表背后的原理，归成三条：

1. 文件内容只存在对象库里，别的地方只记哈希。index 里记的是 blob 的哈希（第 2 步），tree 里记的是 blob 和子 tree 的哈希，commit 里记的是根 tree 的哈希，main 里记的是 commit 的哈希（第 5 步）。所以第 2 步和第 5 步都没有新增对象，只改了一个小文件。
2. 存的顺序是固定的：先存被记哈希的，再存记它哈希的。依次是 blob、tree、commit，最后改 main。每一步用到的哈希都是前一步刚打印出来的：第 2 步用第 1 步的 blob 哈希，第 4 步用第 3 步的 tree 哈希，第 5 步用第 4 步的 commit 哈希。
3. commit 只读 index。第 3 步的输入是 index（`git help -a` 里 `git write-tree` 的说明就是 Create a tree object from the current index），第 4、5 步的输入是前一步打印的哈希，没有一步读工作目录。§2.5.2 里提交进去的是第二版而不是第三版，原因就在这里。

要说明的三点：

- 上面验证的是结果相同。`git add`、`git commit` 在程序内部是不是按这个顺序做的，这次没有看源码，列入待核。
- `git commit` 比后三步多改了一个文件：S05 的「内容变了」清单里有 `.git/COMMIT_EDITMSG`，五步的清单里没有。
- 第 3 步 `.git/index` 的内容也变了，但做完之后 `git status --short` 没有输出，说明登记的清单没有变。变的是什么这次没有查，列入待核。

这一节还留下两个「为什么」，放到后面回答：提交为什么要经过 index，而不是直接读工作目录？main 为什么放到最后一步才改？

#### §2.5.4 做完第 4 步就停：提交存进去了，git log 却列不出来

结论：`git log` 不带参数时，从当前分支记的那个提交出发，顺着 parent 往回列。新的 commit 已经存进对象库，但 main 还没有指向它，`git log` 就列不到它。第 5 步只改 main 一个文件，这个文件决定这次提交列不列得出来。

问题：五步里做完第 4 步、还没做第 5 步时电脑断电。重启后敲 `git log`，能看到第二次提交吗？

你的回答（原话）：

> 可以看到

实测：直接敲 `git log` 看不到；把这次提交的哈希交给 `git log`，才看得到。

- 你说对的一半：这次提交已经完整地存进对象库了，没有丢。
- 差的一半：`git log` 不是到对象库里找有哪些提交，而是从 main 记的哈希出发往回走。main 没改，它就走不到新提交。

脚本是 `src/01-what-stop-before-ref.sh`，日志是 `src/logs/S05za-stop-before-ref.log`，跑了两遍，两份日志逐字节相同。这个实验模拟的是命令做到第 4 步就不再往下做，不是真的断电。

![停在第 4 步和做完第 5 步的对比：差别只在 main 这一个文件](pics/01-unreachable-commit.svg)

从图上能读出：

1. 两边对象库里的东西完全一样，两个 commit 都在。
2. 左边 main 记的是 `5e79627`。从 main 出发只能走到第一次提交，它没有 parent，到此为止。
3. 左边的 `30dd457`（红色）有一条 parent 指向 `5e79627`，但没有任何引用指向它自己。
4. 右边 main 记的是 `30dd457`。从它出发先到第二次提交，再顺着 parent 到第一次提交。
5. 两边的差别只有 main 这一个 41 字节的文件。

实际输出：

![S05za 做完第 4 步就停](pics/01-shot-s05za-stop-before-ref.svg)

| 看什么 | 停在第 4 步 | 补上第 5 步之后 |
|---|---|---|
| `git log --oneline` | 一行：`5e79627 first commit` | 两行：`30dd457 second commit`、`5e79627 first commit` |
| `git status --short` | `M  src/main.c` | 没有输出 |
| `git fsck --no-progress` | 一行：`dangling commit 30dd457…` | 没有输出 |

从输出里能读出：

1. 停在第 4 步时，`git log --oneline` 只列出第一次提交。这时 `.git/HEAD` 是 `ref: refs/heads/main`，main 文件是 `5e79627…`，都和提交之前一样。
2. 新的 commit 没有丢：`git cat-file -t 30dd457…` 输出 `commit`，对象总数是 9。
3. 把哈希直接交给它，`git log --oneline 30dd457…` 列出了两次提交。所以 commit 本身是好的，只是从 main 出发走不到它。
4. `git status --short` 是 `M  src/main.c`，和 §2.5.1 的时刻 2（add 完、没 commit）一样。只看 `git log` 和 `git status`，这个仓库就是「add 过了，还没提交」的样子。
5. `git fsck` 是 git 自带的检查命令。它只报了一行 `dangling commit 30dd457…`，没有报别的问题。本机 `man git-fsck` 对 dangling 的说明是：这个对象在库里，但没有被直接用到。
6. 补上第 5 步之后，`git log` 列出两次提交，`git status` 和 `git fsck` 都没有输出。从头到尾只多改了 main 一个文件。

`git log` 的这个走法，本机 `man git-log` 的原话是：List commits that are reachable by following the parent links from the given commit(s)。意思是：从给定的提交出发，顺着 parent 能走到的提交，才会列出来。不给提交时用的是 HEAD，实验里两种情况都对上了。

合起来，在 §2.5.3 的三条原理后面再加一条：

4. commit 存进对象库，不等于在历史里列得出来。列得出来的条件是：从某个引用出发，顺着哈希能走到它。分支文件就是这个出发点。

要说明的两点：

- 真的断电还可能有文件没写到磁盘上，这个实验没有模拟那种情况。
- `git fsck` 只报了 commit，没有报第 3 步存的两个 tree。原因这次没有查，列入待核。那个没有引用指向的 commit 以后会不会被清掉，也没有验证。

### §2.6 建一个分支（S06）

结论：建分支只是新写一个文件，对象库一个对象都没有增加。

![S06 git branch feature](pics/01-shot-s06-branch.svg)

从输出里能读出：

1. `git branch feature` 之后 .git 只多了两个文件：`.git/refs/heads/feature` 和它的日志文件 `.git/logs/refs/heads/feature`。
2. feature 这个文件 41 字节，内容和 main 的一样，都是 `30dd457…`。
3. 对象数还是 9，没有新增任何对象。工作目录和 index 都没变。
4. HEAD 仍然是 `ref: refs/heads/main`：建分支不会切过去。

#### §2.6.1 分支文件是出发点：写完它，之前的提交就都列得出来

结论：分支文件里只有一个提交的哈希。`git log` 从这个提交出发顺着 parent 往回走，之前的提交就都列出来了。所以建分支不用复制任何东西。手写一个这样的文件，git 也把它当成分支。

问题（接着 §2.5.4）：`git branch feature` 只多写了一个 41 字节的文件，里面是 `30dd457`。写完那一刻敲 `git log feature`，能列出几次提交？

你的回答（原话）：

> 所有之前的提交

实测一致：列出两次，就是这时仓库里的全部提交。

脚本是 `src/01-what-branch-by-hand.sh`，日志是 `src/logs/S06x-branch-by-hand.log`，跑了两遍，两份日志逐字节相同。脚本先把仓库做到第二次提交之后（检查过 HEAD 是 `30dd457`），然后做三件事：

1. 用 `git branch` 建一个分支 feature。
2. 不用 `git branch`，直接手写一个文件 byhand，内容是 `30dd457…`。
3. 再手写一个文件 old，内容是第一次提交的哈希 `5e79627…`。

![S06x 建分支与手写分支文件，第 1 张](pics/01-shot-s06x-branch-by-hand-a.svg)

![S06x 建分支与手写分支文件，第 2 张](pics/01-shot-s06x-branch-by-hand-b.svg)

| 分支 | 怎么来的 | 文件内容 | `git log --oneline <分支名>` |
|---|---|---|---|
| feature | `git branch feature` | `30dd457…` | 两行：second commit、first commit |
| byhand | `echo 30dd457… > .git/refs/heads/byhand` | `30dd457…` | 两行，和 feature 一样 |
| old | `echo 5e79627… > .git/refs/heads/old` | `5e79627…` | 一行：first commit |

从输出里能读出：

1. `git branch feature` 前后对象总数都是 9。feature 文件里是 `30dd457…`，`git log --oneline feature` 列出两次提交。
2. 手写的 byhand 文件 41 字节：40 位哈希加一个换行。写完之后 `git branch` 的清单里就有了它，`git log --oneline byhand` 的输出和 feature 一样。对象总数还是 9。
3. 手写的 old 记的是第一次提交的哈希，`git log --oneline old` 只有一行。同一个对象库，分支文件里写哪个哈希，列出来的就是从那个提交往回的一段。
4. `git branch -v` 把四个分支和各自记的提交列在一起：byhand、feature、main 都是 `30dd457`，old 是 `5e79627`。
5. `git branch` 建的和手写的，差在日志文件：`.git/logs/refs/heads/` 下有 feature 和 main，没有 byhand 和 old。
6. 最后 `git fsck` 没有输出：手写这两个文件之后，git 自己检查没有报问题。

合起来：建分支的工作量是写一个 41 字节的文件。这个实验只有两次提交；仓库很大时耗时是不是也一样，这一篇没有测，列入待核。

这里手写文件只是为了看清分支是什么。平时用 `git branch`，它还会写日志文件。

### §2.7 切到 feature（S07）

结论：两个分支指向同一个提交时，切分支只改写 HEAD，工作目录和 index 都不动。

![S07 git switch feature](pics/01-shot-s07-switch-feature.svg)

从输出里能读出：

1. 用的命令是 `git switch feature`（`git checkout feature` 做的是同一件事，本实验没有跑它）。
2. .git 里内容变了的只有 `.git/HEAD`（变成 `ref: refs/heads/feature`）和 `.git/logs/HEAD`。
3. 两个分支指向同一个提交，所以工作目录没变，index 文件一个字节也没变。
4. `git status --short --branch` 输出 `## feature`，没有任何文件被列出。

### §2.8 在 feature 上提交（S08）

结论：在 feature 上提交，只有 feature 这个文件被改写，main 留在原处。

![S08 第三次提交，第 1 张](pics/01-shot-s08-commit3-a.svg)

![S08 第三次提交，第 2 张](pics/01-shot-s08-commit3-b.svg)

从输出里能读出：

1. 新增 4 个对象：util.c 的 blob（`59aab49`）、新的 src tree（`7a4a796`）、新的根 tree（`2ea1a64`）、新的 commit（`db00dc5`，parent 是 `30dd457`）。
2. 新的 src tree 有两行：main.c 仍对应 `cb4f446`（没改，共用第二次提交时的那个 blob），util.c 对应 `59aab49`。
3. `.git/refs/heads/feature` 的内容变成 `db00dc5…`；`.git/refs/heads/main` 还是 `30dd457…`。「分支往前走了一步」在磁盘上就是这个 41 字节的文件被改写。
4. 对象库共 13 个（count 是 13）。

src tree `7a4a796` 的内容：

```
100644 blob cb4f446986c1758b30302a94a80e1b3b7527dc3d	main.c
100644 blob 59aab49836dbe826582b38e6ac350f31ebd5ee60	util.c
```

### §2.9 切回 main，再切回 feature（S09、S10）

结论：切分支会改写 HEAD 和 index，并且让工作目录里的文件增减；对象库不变。

![S09 git switch main](pics/01-shot-s09-switch-main.svg)

![S10 git switch feature](pics/01-shot-s10-switch-back.svg)

从输出里能读出：

1. 切到 main（S09）：HEAD 变回 `ref: refs/heads/main`；`ls src` 只剩 main.c，util.c 从工作目录里没有了；`git ls-files -s` 只剩两条。
2. 切回 feature（S10）：util.c 回来了，`cat src/util.c` 出来的内容和当初写的一样；`git ls-files -s` 三条。
3. 两次切换，.git 里都没有新增文件，内容变了的只有 `.git/HEAD`、`.git/index` 和 `.git/logs/HEAD`。
4. util.c 的内容一直以 blob `59aab49` 的形式存在对象库里，所以能原样取回。

这里只记录现象。Git 怎么决定该动哪些文件，留到后面讲。

### §2.10 最后清点（S11）

结论：三次提交、两个分支，共 13 个对象：3 个 commit、6 个 tree、4 个 blob。

![S11 最后清点，第 1 张](pics/01-shot-s11-final-a.svg)

![S11 最后清点，第 2 张](pics/01-shot-s11-final-b.svg)

`git log --oneline --graph --all` 的输出：

```
* db00dc5 add util
* 30dd457 second commit
* 5e79627 first commit
```

13 个对象的清单（大小是 `git cat-file -s` 的结果，完整 40 位哈希见 `src/logs/FACTS.md` 第 3 节）：

| 哈希 | 类型 | 大小 | 产生于 | 它是什么 |
|---|---|---|---|---|
| `1a1d68e` | blob | 43 | S03 | README.md 的内容 |
| `21c9551` | blob | 76 | S03 | src/main.c 第一版的内容 |
| `ad2abc3` | tree | 34 | S04 | 第一次提交里 src 目录的 tree |
| `f50ddd4` | tree | 67 | S04 | 第一次提交的根 tree |
| `5e79627` | commit | 169 | S04 | 第一次提交 first commit |
| `cb4f446` | blob | 81 | S05 | src/main.c 第二版的内容 |
| `83494ae` | tree | 34 | S05 | 第二次提交里 src 目录的 tree |
| `8983cd7` | tree | 67 | S05 | 第二次提交的根 tree |
| `30dd457` | commit | 218 | S05 | 第二次提交 second commit |
| `59aab49` | blob | 44 | S08 | src/util.c 的内容 |
| `7a4a796` | tree | 68 | S08 | 第三次提交里 src 目录的 tree |
| `2ea1a64` | tree | 67 | S08 | 第三次提交的根 tree |
| `db00dc5` | commit | 213 | S08 | 第三次提交 add util（在 feature 上） |

![三次提交后 13 个对象和 2 个分支的关系](pics/01-example-objects.svg)

从关系图上能读出四件事：

1. 每个 commit 指向一个根 tree。
2. 后两个 commit 各有一个 parent，指向前一个 commit。
3. README.md 的 blob `1a1d68e` 被三个根 tree 共用。
4. main.c 第二版的 blob `cb4f446` 被两个 src tree（`83494ae` 和 `7a4a796`）共用。

## §3 三个核心对象

结论：blob、tree、commit 各存一种信息，并且都只靠哈希互相指向。

| 对象 | 里面存什么 | 里面没有什么 | 实验里的一个例子 |
|---|---|---|---|
| blob | 一个文件的内容，字节原样 | 没有文件名，没有权限 | `1a1d68e`，README.md 的 43 字节 |
| tree | 一个目录的清单，每行是 模式、类型、哈希、名字 | 没有文件内容，只有哈希 | `f50ddd4`，第一次提交的根目录，两行 |
| commit | 一次提交：根 tree 的哈希、上一次提交的哈希（parent）、作者、提交者、时间、说明 | 没有文件内容，也没有「改了什么」 | `5e79627` |

三者怎么连：分支 → commit → 根 tree → blob 或子 tree → blob。例如 S11 里 feature 文件写着 `db00dc5…`，commit `db00dc5` 里写着根 tree `2ea1a64`，根 tree 里写着 README.md 的 blob `1a1d68e` 和 src 的 tree `7a4a796`，src tree 里写着 main.c 和 util.c 的 blob。

哈希是什么：把一段内容算成一个 40 位的十六进制数。实验里看到两点：

1. 内容相同，哈希就相同。README.md 三次提交的 blob 都是 `1a1d68e`。
2. 同一个脚本重跑，13 个哈希完全一致。

Git 用哈希当对象的名字，也用它决定对象存在哪个目录下（S03 里看到的 `1a/1d68ef…`）。哈希具体是拿什么算的，后面讲。

还有第四种对象 tag，用来给某个提交起一个固定的名字并附上说明。这一期只提这一句，不展开。

## §4 三个区域各管什么

结论：三个区域各自保存一份内容，可以互不相同；Git 的命令负责在它们之间同步。

| 区域 | 在磁盘上的位置 | 管什么 | 实验里哪一步看到它变 |
|---|---|---|---|
| 工作目录 | demo/ 下除 .git 以外的文件 | 你正在编辑的那一份文件 | S02、S05、S08 写文件时变；S09、S10 切分支时变 |
| 暂存区 index | `.git/index` | 下一次提交的文件清单：每个路径对应哪个 blob | S03 第一次出现；S05、S08 的 add 之后清单变；S09、S10 切分支时变 |
| 版本库 | `.git/objects/`、`.git/refs/`、`.git/HEAD` | 对象库存所有版本的内容；引用记录每个分支指向哪次提交；HEAD 记录当前在哪个分支 | S03、S04、S05、S08 新增对象；S04 新建 main 文件，S05 改写 main，S08 改写 feature；S06 新增 feature 文件；S07、S09、S10 HEAD 被改写 |

三个区域的内容可以互不相同。实验里有四个时刻：

1. S02：工作目录有两个文件，index 和对象库都是空的（`git ls-files -s` 没有输出，.git 里没有任何新增）。
2. 第 5 步改完 main.c、还没 add 的时候：工作目录里是第二版，index 登记的是第一版 `21c9551`，main 指向的提交里也是第一版（§2.5.1 时刻 1）。
3. 第 5 步 add 之后、还没 commit 的时候：工作目录和 index 都是第二版 `cb4f446`，对象库里已经有第二版的 blob，main 指向的提交里还是第一版（§2.5.1 时刻 2）。
4. add 第二版之后又改成第三版、还没 commit 的时候：工作目录是第三版 `0d38494`，index 是第二版 `cb4f446`，main 指向的提交里是第一版。三处是三个不同的版本（§2.5.2）。

各条命令在三个区域之间怎么读、怎么写，§2.5.3 把 add 和 commit 拆成五步逐步看过。

## §5 关键词表

| 词 | 一句话说明 |
|---|---|
| 快照 | 一次提交记录的整个目录当时的样子：根 tree 列出全部条目（S05） |
| 哈希 | 把一段内容算成的 40 位十六进制数，内容相同哈希就相同，也是对象的名字 |
| blob | 存一个文件的内容，没有文件名（S03） |
| tree | 存一个目录里有哪些名字，每行对应一个 blob 或子 tree（S04） |
| commit | 存一次提交：根 tree、parent、作者、提交者、时间、说明（S04） |
| 分支 | 一个 41 字节的文件，里面是一个提交的哈希（S04、S06） |
| HEAD | `.git/HEAD` 文件，内容是 `ref: refs/heads/<分支名>`，记录当前在哪个分支（S01、S07） |
| index | `.git/index` 文件，下一次提交的文件清单，用 `git ls-files -s` 查看（S03） |
| 底层命令 | 一条只做一件事的 git 命令，比如 `git hash-object`、`git write-tree`；`git add`、`git commit` 做的事可以用它们一步一步重做（§2.5.3） |

## §6 Git 在系统里的位置

结论：Git 是一个命令行程序加一个 .git 目录。它下面只用到普通的文件系统，上面可以接各种工具。

1. 下面是文件系统。.git 里全是普通的文件和目录，S01 的 `find .git` 列出来的就是全部。对象是一个个压缩过的文件，分支是一个个文本文件，index 是一个文件。这里没有数据库，也没有常驻的后台服务：实验里每条 git 命令都是启动一个进程，读写 .git 下的文件，然后退出。
2. 上面是使用它的东西。包括你敲的 `git add`、`git commit`、`git switch` 这些命令，编辑器和图形界面里的 Git 面板，还有 GitHub 这类托管网站。它们操作的都是同样结构的仓库。
3. 旁边是其他版本控制工具，做法各不相同。这一篇不做比较。

## §7 Git 不是什么

1. 不是按差异存的。提交里记的是整个目录当时的清单（S05：新的根 tree 列出了全部条目）。平时看到的「改了哪几行」是拿两份快照比出来的。
2. 不是 GitHub。Git 是本机上的一个程序加一个 .git 目录。这个实验全程没有联网，也没有远程仓库。GitHub 是托管 Git 仓库的网站。
3. 不是把整个文件夹再复制一份。三次提交里 README.md 的内容只存了一份（`1a1d68e`）。

## §8 这一期讲什么、不讲什么

讲透四件事：

1. 版本怎么存。
2. 分支怎么建、怎么切。
3. 切分支时文件怎么换。
4. 三个区域各管什么、怎么配合。

讲到够用：

1. 合并与变基：讲到三方合并怎么用这三个区域为止。
2. 打包压缩：讲到「存完整快照为什么不占地方」为止。

只提一句：多工作目录（worktree）、远程同步（fetch、push）、tag。

## §9 留给后面的六个问题

1. 每次提交都是完整快照，仓库为什么不会越来越大？线索（S05、S11）：没改的内容不重复存，README.md 三次提交只有一个 blob。但 main.c 只改了一行，两版却是两个完整的 blob（76 字节和 81 字节）。
2. 分支只是一个 41 字节的文件，切分支时 Git 怎么知道该动哪些文件？线索（S07、S09）：S07 一个文件都没动，S09 删掉了 util.c。
3. 哈希是拿什么算出来的？为什么换个目录重跑，13 个哈希一个都不变？线索（S11 和两遍运行的对比）：两遍日志逐行相同。
4. S04 提交之后，`git ls-files -s` 的输出和提交前一样，但 `.git/index` 这个文件的内容变了。index 里除了清单还记了什么？线索（S03、S04、§2.5.3）：S03 到 S04 的输出一样，S04 的「内容变了」清单里有 `.git/index`；拆成五步后看到，改写它的是第 3 步 `git write-tree`。
5. 提交为什么要经过 index，而不是直接读工作目录？线索（§2.5.2、§2.5.3）：commit 的三步只读 index；add 之后再改的内容不进这次提交。
6. 五步里为什么最后才改 main？线索（§2.5.3、§2.5.4）：第 4 步做完，新提交已经在对象库里，main 还指向旧提交；停在这里时，`git log` 和 `git status` 看到的和「add 完、没 commit」一样，`git fsck` 只报了一个没被用到的 commit。

## §10 回到开头的问题

开头问的是 Git 怎么存代码文件、怎么维护版本和分支、三个核心对象是什么。这一篇用实验回答了「是什么」这一半：

1. 版本就是 commit、tree、blob 三种对象连成的一份快照。
2. 分支就是一个写着提交哈希的 41 字节文件，建分支只是多写一个这样的文件。
3. 工作目录、index、版本库三个区域各自保存什么，每条命令改了其中哪几个，都在实验里看到了。

还没回答的是「为什么要这样设计」和「怎么做到又省地方又快」，也就是 §9 的六个问题，后面逐个回答。

## 待核

本篇里没有被这次实验直接验证的说法：

1. 「同样的内容、作者和时间，在任何机器上算出的哈希都相同」：这次只在一台机器上重跑验证过。
2. 「平时看到的改动是拿两份快照比出来的」：这次实验没有演示。
3. hooks/ 下示例脚本的个数随 git 版本不同可能不同。
4. 「`git checkout feature` 和 `git switch feature` 做的是同一件事」：本实验只跑了 `git switch`。
5. 「切分支是从引用查到目标提交、从对象库取出内容、更新 index 和工作目录」（§1 第 5 条）：S09、S10 只看到了结果，没有看到过程。
6. 「tag 是给某个提交起一个固定的名字并附上说明」：本实验没有创建 tag。
7. 「没有常驻的后台服务，每条 git 命令都是启动一个进程、读写文件、然后退出」（§6）：实验里没有专门检查进程。
8. 「`100644` 表示普通文件，`040000` 表示目录」（§2.4）：实验里只看到这两种模式各自出现在 blob 行和 tree 行，没有查文档原文。
9. `git add`、`git commit` 在程序内部是不是就按 §2.5.3 的五步、同样的顺序做：这次只验证了两种做法的结果相同（commit 全文、tree 和 blob 的哈希都一样），没有看源码。
10. §2.5.3 第 3 步 `git write-tree` 改写了 `.git/index`，改的是什么没有查。
11. `git status --short` 两列各表示什么、`git diff` 和 `git diff --cached` 各比哪两处（§2.5.1、§2.5.2）：是由五个时刻的实际输出对上的，没有查文档原文。
12. §2.5.4 里 `git fsck` 只报了没被用到的 commit，没有报它下面的两个 tree：原因没有查。
13. 没有引用指向的 commit 以后会不会被清掉、什么时候清：没有验证。
14. 真的断电时文件可能没写到磁盘上：§2.5.4 只模拟了「命令做到第 4 步就停」。
15. 「建分支的工作量和仓库大小没有关系」（§2.6.1）：只在两次提交的小仓库上看到建分支不新增对象，没有在大仓库上测耗时。

## 修订记录

| 时间 | 修订摘要 | 触发原因 |
|---|---|---|
| 2026-11-21 | 初稿 | 按对齐结果写成 |
| 2026-11-21 | §0 标出一句话定义；§2.4 补时间和模式的说明、src tree 原文；§2.5 补两次根 tree 的对比表和「改一个文件为什么新增 4 个对象」；新增 §6「Git 在系统里的位置」，后面各节顺延；§10 改成三条；待核加两条 | 初稿审读 |
| 2026-11-21 14:05 | 新增 §2.5.1：把第 5 步拆成三个时刻，补充实验 S05x（脚本、日志、两张终端图）、三个时刻对照表、七条读法，文末留一个问题；§2.0 加第 6 点；§4「内容可以互不相同」从两个时刻改成三个，第 2 条换成实测的哈希 | 你对提问的回答：「工作目录第二版，index与版本库都是第一版」（第一个时刻答对，第二个时刻没答） |
| 2026-11-21 16:30 | 新增 §2.5.2（第三版不 add 就提交，实验 S05y，提交里是第二版，提交哈希与主实验相同）；新增 §2.5.3（把 add 和 commit 拆成五条底层命令，实验 S05z，一张五步图、五步表、对回三个时刻表、三条原理）；§1 第 4 条、§2.0 第 6 点、§4 加第 4 个时刻；关键词表加「底层命令」；§9 从四个问题加到六个；待核加三条 | 你的回答「答案，应该是第二版。」和要求「所以这个表的原理要讲透。」 |
| 2026-11-21 17:00 | 新增 §2.5.4（做完第 4 步就停，实验 S05za，一张对比图、一张终端图：直接 `git log` 列不出新提交，给哈希才列得出；补上第 5 步后正常；原理加第 4 条）；§2.0 第 6 点加一份脚本；§9 第 6 问补线索；待核加三条 | 你对提问的回答「可以看到」（对一半：提交确实存进去了；差一半：`git log` 从 main 出发，走不到它） |
| 2026-11-21 17:30 | 新增 §2.6.1（建分支后 `git log feature` 列出全部两次提交；手写 41 字节文件也被当成分支；实验 S06x，两张终端图）；§2.0 加第 7 点；待核加一条 | 你对提问的回答「所有之前的提交」（答对） |
