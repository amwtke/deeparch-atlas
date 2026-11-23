# 图清单（pics/ 下 PNG，宽x高 | 原文说明）


## 01 手绘图

pics/01-add-commit-steps.png | 1920x1280 | git add 和 git commit 拆成五步，每一步只写一个地方
pics/01-example-objects.png | 1920x1216 | 三次提交后 13 个对象和 2 个分支的关系
pics/01-overview.png | 1920x960 | 三个区域：工作目录、index、版本库（对象库与引用）
pics/01-unreachable-commit.png | 1920x768 | 停在第 4 步和做完第 5 步的对比：差别只在 main 这一个文件

## 01 终端留档图

pics/01-shot-s00-env.png | 1920x310 | S00 环境
pics/01-shot-s01-init-a.png | 1920x1520 | S01 git init，第 1 张
pics/01-shot-s01-init-b.png | 1920x949 | S01 git init，第 2 张
pics/01-shot-s02-write.png | 1920x1318 | S02 写两个文件
pics/01-shot-s03-add.png | 1920x1621 | S03 git add
pics/01-shot-s04-commit1-a.png | 1920x1453 | S04 第一次提交，第 1 张
pics/01-shot-s04-commit1-b.png | 1920x613 | S04 第一次提交，第 2 张
pics/01-shot-s05-commit2-a.png | 1920x1654 | S05 第二次提交，第 1 张
pics/01-shot-s05-commit2-b.png | 1920x882 | S05 第二次提交，第 2 张
pics/01-shot-s05x-moments-a.png | 1920x1654 | S05x 三个时刻，第 1 张
pics/01-shot-s05x-moments-b.png | 1920x546 | S05x 三个时刻，第 2 张
pics/01-shot-s05y-third-version-a.png | 1920x1654 | S05y 第三版不 add 就提交，第 1 张
pics/01-shot-s05y-third-version-b.png | 1920x344 | S05y 第三版不 add 就提交，第 2 张
pics/01-shot-s05z-plumbing-a.png | 1920x1621 | S05z 用五条底层命令重做第 5 步，第 1 张
pics/01-shot-s05z-plumbing-b.png | 1920x1285 | S05z 用五条底层命令重做第 5 步，第 2 张
pics/01-shot-s05za-stop-before-ref.png | 1920x1453 | S05za 做完第 4 步就停
pics/01-shot-s06-branch.png | 1920x1486 | S06 git branch feature
pics/01-shot-s06x-branch-by-hand-a.png | 1920x1688 | S06x 建分支与手写分支文件，第 1 张
pics/01-shot-s06x-branch-by-hand-b.png | 1920x210 | S06x 建分支与手写分支文件，第 2 张
pics/01-shot-s07-switch-feature.png | 1920x1083 | S07 git switch feature
pics/01-shot-s08-commit3-a.png | 1920x1587 | S08 第三次提交，第 1 张
pics/01-shot-s08-commit3-b.png | 1920x949 | S08 第三次提交，第 2 张
pics/01-shot-s09-switch-main.png | 1920x1184 | S09 git switch main
pics/01-shot-s10-switch-back.png | 1920x1352 | S10 git switch feature
pics/01-shot-s11-final-a.png | 1920x1554 | S11 最后清点，第 1 张
pics/01-shot-s11-final-b.png | 1920x1453 | S11 最后清点，第 2 张

## 02 手绘图

pics/02-branch-four-ways.png | 1920x906 | 建一条分支，四种办法各写了什么
pics/02-name-from-content.png | 1920x1005 | 名字是内容算出来的
pics/02-overview.png | 1920x994 | 从最笨的办法走到 Git：每一站坏在哪，逼出哪条硬条件
pics/02-shared-trees.png | 1920x1138 | 改一行再提交，只新增 6 个对象
pics/02-table-columns.png | 1920x1062 | 三个时刻那张表：每一列的来由
pics/02-write-order.png | 1920x1240 | git commit 实际的写文件顺序

## 02 终端留档图

pics/02-shot-w1a-files.png | 1920x982 | 三个副本：7 个文件、411 字节
pics/02-shot-w1a-one-byte.png | 1920x646 | sed 把 proj-v1 里的 hello 改成 hellO，diff 只说两个目录不同
pics/02-shot-w1a-same-content.png | 1920x646 | README.md 三份、main.c 第二版两份，内容完全相同
pics/02-shot-w1b-copy.png | 1920x1016 | 一份拷贝：17291 个文件、196,939,720 字节、复制 5 次
pics/02-shot-w2a-comma-v.png | 1920x1486 | src/main.c,v：1.2 的全文，到 1.1 的日志之前
pics/02-shot-w2a-hand-edit.png | 1920x882 | sed 直接改 ,v 里 1.1 的内容，co 照常返回改过的内容，退出码 0
pics/02-shot-w2a-interrupted.png | 1920x949 | 先 check in README.md，停下来读状态，再 check in src/main.c
pics/02-shot-w2a-numbers.png | 1920x1050 | README.md 的 head 是 1.1，src/main.c 的 head 是 1.2
pics/02-shot-w2a-version-name.png | 1920x1386 | 打 V3 之前和之后，两个 ,v 文件的 sha1 都变了
pics/02-shot-w2b-pack-types.png | 1920x310 | 打包后各类对象有多少个不是差异存储
pics/02-shot-w2b-rcs-times.png | 1920x747 | RCS 取 1.2000 和 1.1500：5 次的 real 秒
pics/02-shot-w2b-sizes.png | 1920x445 | 2000 份完整拷贝、RCS 的 ,v、Git 松散对象、Git 打包文件的字节数
pics/02-shot-w2c-ignore.png | 1920x1083 | 默认导入少 158 个文件，加 -I ! 后是 17291 个
pics/02-shot-w2c-rtag-fifth.png | 1920x1083 | 五个分支建完之后，sched.c,v 的 symbols 里有五行
pics/02-shot-w2c-rtag-first.png | 1920x1184 | 第一个分支：rtag 5.784 s，17291 个历史文件都比标记文件新，symbols 里多了一行
pics/02-shot-w2d-commit-tag.png | 1920x1150 | commit 一行改动、打标签 v2：0.913 s、5.502 s
pics/02-shot-w2d-rdiff-strace.png | 1920x915 | strace：成功打开 ,v 文件 34584 次，涉及 17291 个路径
pics/02-shot-w2d-rdiff.png | 1920x714 | rdiff -s：输出一行，5 次 0.227–0.239 s
pics/02-shot-w2d-update.png | 1920x1352 | 在已有工作副本里 update -r v1 与 update -r v2 来回，3 个来回
pics/02-shot-w3a-branch.png | 1920x579 | 在服务器上 svn copy 建分支，log 显示 A /branches/feature （from /trunk:2）
pics/02-shot-w3a-first-rev.png | 1920x848 | A 提交第一个版本：Committed revision 1.
pics/02-shot-w3a-offline.png | 1920x1520 | 停掉服务器：status 和 diff 照常，log、commit、update、copy 失败
pics/02-shot-w3a-refused.png | 1920x882 | B 在过期基础上提交被拒绝，更新时报告冲突
pics/02-shot-w3a-two-r1.png | 1920x1016 | repo2 和 repo3 的第一次提交都叫 revision 1，内容不同
pics/02-shot-w3b-status-switch.png | 1920x1117 | 没有改动时的 svn status，以及 trunk 与 b1 之间的 switch
pics/02-shot-w3b-svn-copy.png | 1920x982 | 第一个分支 b1：0.015 s，仓库 du -sb 从 92767324 增到 92768157，新的修订文件 757 字节
pics/02-shot-w3b-working-copy.png | 1920x982 | 检出 3.295 s；工作副本 403,297,359 字节，其中 .svn 206,357,639 字节
pics/02-shot-w4a-blob.png | 1920x613 | blob 的名字：头加内容的 sha1，三种算法结果相同
pics/02-shot-w4a-commit-tree.png | 1920x814 | commit 和 tree 的名字手算复现：5e79627 和 f50ddd4
pics/02-shot-w4a-one-byte.png | 1920x1318 | 第一版 main.c 的 hello 改成 hellO，13 个名字里 6 个变化、7 个不变
pics/02-shot-w4a-time-shift.png | 1920x646 | 同一棵 tree、同一条说明，只差 1 秒：5e79627 和 cdee9ee
pics/02-shot-w4a-two-repos.png | 1920x478 | 两个新建仓库，README.md 的名字都是 1a1d68e，bob.txt 是 601f463
pics/02-shot-w4b-after.png | 1920x1251 | fsck 报错，cat-file 照常打印改过的内容，log 正常，switch 成功
pics/02-shot-w4b-damage.png | 1920x546 | 改动前后文件都是 86 字节，解压后都是 84 字节
pics/02-shot-w4c-index-vs-file.png | 1920x949 | index 记着 21c9551，工作目录里文件的哈希是 b294f27，status 显示已修改
pics/02-shot-w4c-local-clone.png | 1920x1352 | 本地路径克隆：成功，fsck 仍报错，坏文件是硬链接
pics/02-shot-w4c-transfer.png | 1920x1016 | 走传输协议：克隆失败；往空仓库 fetch 失败，留下 13 个松散对象，没有引用
pics/02-shot-w4d-fsync-all-count.png | 1920x478 | grep 数到 5 行 fsync，没有 fdatasync 和 sync_file_range
pics/02-shot-w4d-fsync-all-events.png | 1920x1755 | core.fsync=all 时的事件：fd 4、fd 3 上共 5 次 fsync
pics/02-shot-w4d-ref-first-a.png | 1920x949 | 先写分支文件：cat-file、log、status 失败，branch 照常，fsck 报无效指针
pics/02-shot-w4d-ref-first-b.png | 1920x646 | 补上对象以后一切恢复正常
pics/02-shot-w4d-strace-events.png | 1920x1520 | strace 里 .git 下的事件，按先后；最后一条 grep 数 fsync 类调用为 0
pics/02-shot-w4e-conflict.png | 1920x1419 | git merge 报冲突，index 里 src/main.c 有三个条目，三个文件对象的内容分别是共同版本、bob、alice
pics/02-shot-w4e-graph.png | 1920x714 | bob 取回 alice 的提交：图里两个提交共用 parent 30dd457
pics/02-shot-w4e-resolve.png | 1920x1150 | 解决冲突后一个条目，合并提交有两个 parent
pics/02-shot-w4f-tree-after-first-commit.png | 1920x1016 | index 里的 TREE 扩展：第一次提交之前没有，提交之后出现
pics/02-shot-w4f-tree-invalid-then-valid.png | 1920x915 | 第二次 add 之后两条记录失效，write-tree 之后重新有效
pics/02-shot-w5a-hash-all.png | 1920x814 | git hash-object 0.365 s，sha1sum 0.156 s
pics/02-shot-w5a-index-stat.png | 1920x747 | git ls-files --debug 与 stat：ctime、mtime、inode、uid、gid、size 一一对应
pics/02-shot-w5a-opens.png | 1920x747 | 打开的都是目录：1076 个成功的 O_DIRECTORY，0 个跟踪文件被打开
pics/02-shot-w5a-stat-calls.png | 1920x613 | strace：工作目录路径上 18414 次 stat 类调用，其中 17291 个路径恰好是 index 里的文件
pics/02-shot-w5a-status-time.png | 1920x546 | index 有 17291 条，TREE 扩展 1076 个节点；git status 5 次 0.012 s
pics/02-shot-w5a-status-timing.png | 1920x848 | index 有 17291 条记录，查状态 5 次都是 0.012 秒
pics/02-shot-w5a-touch-slow-first.png | 1920x949 | 2005 年那棵树：touch 全部文件之后第 1 次查状态 0.402 秒，之后回到 0.013 秒
pics/02-shot-w5a-touch.png | 1920x1150 | touch 之后连续三次 git status：0.384、0.378、0.378 s
pics/02-shot-w5a2-case1.png | 1920x949 | 情形 1：第一次 0.402 s，之后 0.013、0.013、0.014 s
pics/02-shot-w5a2-case2-a.png | 1920x949 | 情形 2 的前两次：0.384 s 和 0.380 s
pics/02-shot-w5a2-case2-b.png | 1920x848 | 情形 2 的第 3、4 次：0.382 s，然后 0.013 s
pics/02-shot-w5a2-case3-a.png | 1920x1251 | 情形 3 的第一次：成功打开 17291 个非目录路径
pics/02-shot-w5a2-case3-b.png | 1920x1150 | 情形 3 的第二次：0 个
pics/02-shot-w5b-after-add.png | 1920x1016 | 改一行之后 git add:新增 1 个对象，4 个目录记录失效
pics/02-shot-w5b-after-commit.png | 1920x1150 | 提交之后：新增 6 个对象，没有失效的目录记录
pics/02-shot-w5b-before.png | 1920x915 | 改之前的状态：0 个松散对象，31622 个打包对象，1076 条目录记录全部有效
pics/02-shot-w5b2-entries-sizes.png | 1920x915 | 改之后四层目录各有多少项，新对象各多大
pics/02-shot-w5b2-old-new-names.png | 1920x848 | 提交前后名字不同的只有 4 个目录，另外 1072 个相同
pics/02-shot-w5b3-drivers-net.png | 1920x1318 | drivers 层 50 项里只有 net 不同；drivers/net 层 245 项里只有 e1000 不同
pics/02-shot-w5b3-e1000-total.png | 1920x882 | e1000 层 9 项里只有 e1000_main.c 不同；四层合计 322 项相同、4 项不同
pics/02-shot-w5b3-root-list.png | 1920x982 | 新提交的根目录对象的 22 项
pics/02-shot-w5b3-root.png | 1920x814 | 根目录：提交前后都是 22 项，diff 只有 drivers 一行不同
pics/02-shot-w5c-create-branch.png | 1920x1285 | 建 5 个分支：每次 0.001 秒，每个分支文件 41 字节，对象数不变
pics/02-shot-w5c-far-kinds.png | 1920x714 | 远的一对：默认设置下 git diff 报告 6 个改名
pics/02-shot-w5c-near-dirs.png | 1920x1117 | 近的一对：不同的路径、3 个目录对象不同，其余相同
pics/02-shot-w5c2-near-dirs.png | 1920x1016 | 相邻两个提交：只改了 drivers/char/mmtimer.c，名字不同的目录是根、drivers、drivers/char
pics/02-shot-w5d-full-copies.png | 1920x546 | 逐个提交累加：368.1 GB、34,250,426 个对象
pics/02-shot-w5d-loose-size.png | 1920x882 | 松散形式的大小：31622 个文件，表观 113,761,339 字节
pics/02-shot-w5d-new-objects.png | 1920x1419 | 整个历史上每个提交新增多少对象，以及中位数那个提交的 6 个对象
pics/02-shot-w5d-no-sharing.png | 1920x1285 | 如果每个提交都存成自己的一整份：对象总数和字节数
pics/02-shot-w5e-add-commit.png | 1920x1016 | 改一行之后的 git add 和等 2 秒之后的 git commit：各打开了哪些工作目录文件，各往 index.lock 写了多少字节
pics/02-shot-w5e-nowait-switch.png | 1920x1285 | 不等待的那次提交重读了刚 add 的文件；切到相邻提交时写 1 个文件，index 整个重写
pics/02-shot-w6a-census.png | 1920x1386 | 今天的内核（v7.4-rc1）：97348 个文件，index 10,511,656 字节，12,019,843 个对象，1,505,200 个提交
pics/02-shot-w6b-status-time.png | 1920x546 | 今天的内核上 git status：5 次都在 0.075 秒上下
pics/02-shot-w6b3-status-opens.png | 1920x781 | 今天的内核上 git status 打开的非目录文件，按文件名统计
pics/02-shot-w6c-add.png | 1920x1117 | 今天的内核上改一行后 git add：新增 1 个对象，6 条目录记录失效
pics/02-shot-w6c-commit.png | 1920x1184 | 今天的内核上 git commit：一共新增 8 个对象，失效的目录记录回到 0
pics/02-shot-w6d-branch.png | 1920x982 | 今天的内核上建 5 个分支：每次 0.001 秒，每个分支文件 41 字节
pics/02-shot-w6f-commit-graph.png | 1920x1050 | 写出 commit-graph 之后：数提交 0.615 秒，列标题仍是 15 秒
pics/02-shot-w6f-history.png | 1920x882 | 数完 150 万个提交 7.757 秒，列出全部标题 14.652 秒
pics/02-shot-w6g-add-commit.png | 1920x1117 | 今天的内核上：add 和 commit 各写出一份完整的 index，约 10.5 MB
pics/02-shot-w7a-after-commit.png | 1920x1218 | 新提交的目录对象里记的是第四版；第三版的对象给出名字还读得出来
pics/02-shot-w7a-commit.png | 1920x882 | 提交之后对象数 18；这一轮新建的 5 个对象
pics/02-shot-w7a-readd.png | 1920x781 | 改回第三版再 add：对象数还是 18，index 换回 0d38494，fsck 不再报没人指向的对象
pics/02-shot-w7a-recommit.png | 1920x1554 | 再提交一次：对象数 18 变成 21，多的是 2 个目录对象和 1 个提交对象
pics/02-shot-w7a-two-adds.png | 1920x1386 | 两次 add：对象数 13、14、15；提交之前 fsck 已经报出第三版的文件对象没人指向
pics/02-shot-w7b-new-content.png | 1920x1453 | 对照，库里没有的内容：建目录、写临时文件、linkat 成最终名字、删临时名
pics/02-shot-w7b-readd-events.png | 1920x781 | 库里已有的内容：.git/objects 下没有临时文件、没有 linkat，只有一次 utimensat
pics/02-shot-w7b-readd-stat.png | 1920x1083 | add 前后同一个对象文件：inode 和大小没变，只有修改时间变了
pics/02-shot-w7c-add-one-object.png | 1920x1083 | add 之前 0 个对象，add 之后 1 个对象；index 里 4 行记的是同一个名字
pics/02-shot-w7c-commit-trees.png | 1920x1251 | 提交后 5 个对象；根目录对象里 a.c 和 b.txt 两行指向同一个文件对象，只有文件名和模式不同
pics/02-shot-w7c-inside-object.png | 1920x680 | 对象文件解压后 84 字节：开头是 blob 76 和一个零字节，后面是文件内容；四个文件名都不在里面
pics/02-shot-w7c-one-byte.png | 1920x411 | 内容改一个字节，名字就变成 b294f27
pics/02-shot-w7c-rename.png | 1920x1453 | git mv 之后对象数不变；提交后多一个根目录对象和一个提交对象，文件对象还是那一个
pics/02-shot-w7c-same-name.png | 1920x915 | 同一份内容写成 4 个文件，名字相同；改了修改时间、加了可执行权限，名字还是相同
pics/02-shot-w7c-two-dirs-a.png | 1920x915 | add 了 x 和 y 两个目录之后对象数没变；提交后从 7 变成 10
pics/02-shot-w7c-two-dirs-b.png | 1920x915 | 根目录对象里 x 和 y 两行指向同一个目录对象 9b129a3

## 03 手绘图

pics/03-index-anatomy.png | 1920x1152 | index 文件里的三块内容
pics/03-merge-nine-cases.png | 1920x1032 | 合并时每个路径的九种情形
pics/03-overview.png | 1920x883 | 六站各读哪里、写哪里
pics/03-pack-and-cruft.png | 1920x1098 | git gc 之后对象在哪
pics/03-reachability.png | 1920x998 | 哪些对象算有人指向，过期的怎么被清掉
pics/03-switch-decision.png | 1920x1056 | 切分支时每个路径怎么决定
pics/03-switch-order.png | 1920x1059 | 一次 git switch 实际的读写顺序

## 03 终端留档图

pics/03-shot-h1a-debug-and-stat.png | 1920x1050 | git ls-files --debug 和 stat 的对照
pics/03-shot-h1a-index-header.png | 1920x478 | index 文件的头和 TREE 扩展
pics/03-shot-h1b-case-b.png | 1920x949 | H1b 情形 B：index 时间等于文件时间，打开 2 个文件，index 被重写
pics/03-shot-h1b-case-f.png | 1920x882 | H1b 情形 F：index 时间正好落在下一整秒，打开 0 个文件
pics/03-shot-h1b-case-g.png | 1920x949 | H1b 情形 G：比文件晚 1 纳秒，仍打开 2 个文件
pics/03-shot-h1c-inplace-trustctime.png | 1920x1285 | 原地改写，core.trustctime=false：status、diff 都没有输出，打开 0 个文件，--really-refresh 也没有输出
pics/03-shot-h1c-sed-trustctime.png | 1920x1486 | sed -i 换了 inode：即使 trustctime=false，status 仍打印 M，--really-refresh 打印 needs update
pics/03-shot-h1d-attempt-1-add.png | 1920x747 | 尝试 1：git add 之后 index 仍是 21c9551，对象数仍是 5，status 没有输出
pics/03-shot-h1d-attempt-4-diff.png | 1920x915 | 尝试 4：git diff 没有输出，直接比较内容能看到 1 行改动
pics/03-shot-h1d-attempt-5-touch.png | 1920x814 | 尝试 5：touch 之后 status 发现改动
pics/03-shot-h1d-attempt-7-default.png | 1920x546 | 尝试 7：默认配置的 status 发现改动
pics/03-shot-h1d-state-x.png | 1920x982 | 起点 X：改之前没跑过 status，改动被发现
pics/03-shot-h1d-state-y.png | 1920x1218 | 起点 Y：改之前跑过一次 status，改动没被发现
pics/03-shot-h2a-after-pack-commit.png | 1920x646 | pack-refs 之后再提交：feature 的单独文件重新出现
pics/03-shot-h2a-branch-trace.png | 1920x814 | 建分支 feature 时 strace 里的事件、之后的文件和对象数
pics/03-shot-h2a-main-state.png | 1920x882 | 只有 main 时的 HEAD、分支文件和两个日志文件
pics/03-shot-h2a-pack-refs.png | 1920x646 | pack-refs 之后：refs/heads 下没有文件，packed-refs 每个分支一行
pics/03-shot-h3a-merged-order.png | 1920x1352 | 一次切换里的全部事件，按 trace 顺序
pics/03-shot-h3b-census.png | 1920x714 | 100 个文件的仓库：每个提交 100 个文件对象、25 个目录对象，A 到 B 新增 5 个
pics/03-shot-h3b-fwd.png | 1920x848 | 切换时打开的对象，A 到 B 方向
pics/03-shot-h3c-case-2a.png | 1920x814 | 2a：没暂存的修改被带到 feature 上
pics/03-shot-h3c-case-3a.png | 1920x882 | 3a：本地修改会被覆盖，切换被拒绝，退出码 1
pics/03-shot-h3c-case-4b.png | 1920x915 | 4b：没跟踪的同名文件会被覆盖，切换被拒绝
pics/03-shot-h3c-case-6-fsck.png | 1920x512 | fsck 和 fsck --no-reflogs：后者才报 dangling commit
pics/03-shot-h3c-case-6-warning.png | 1920x613 | 离开时的警告，以及 log --all 看不到那个提交
pics/03-shot-h3d-row-1u.png | 1920x1285 | 额外情形 1u：index 里没有、工作目录有同名没跟踪文件，M 要写它，被拒绝
pics/03-shot-h3d-summary.png | 1920x1587 | 汇总表：手册写的结果和实测结果逐行对照
pics/03-shot-h3e-case-a.png | 1920x1386 | 两个文件都改了、都没 add：切换被拒，前后状态完全相同
pics/03-shot-h3e-case-b.png | 1920x1419 | 两个文件都改了、都 add 了：同样被拒
pics/03-shot-h3e-case-c.png | 1920x1285 | 对照，只改 README.md：切换成功，改动带到了 feature 上
pics/03-shot-h3e-stash-pop.png | 1920x1150 | 先 stash，切过去，再 stash pop：两处改动都回来了
pics/03-shot-h3e-switch-m.png | 1920x1117 | git switch -m：切过去的同时把改动合进去
pics/03-shot-h3f-u1.png | 1920x1386 | 一条命令两处都撤：切换成功，README.md 的改动还在 index 里
pics/03-shot-h3f-u2.png | 1920x1016 | 只撤 index：工作目录里还是改过的，切换被拒
pics/03-shot-h3f-u3.png | 1920x1083 | 只执行 git restore src/main.c：什么都没变，切换被拒
pics/03-shot-h3f-u4.png | 1920x915 | 老写法 git checkout HEAD -- src/main.c：两处都撤了
pics/03-shot-h3g-v1.png | 1920x1419 | 先撤 index 再撤工作目录：成功
pics/03-shot-h3g-v2.png | 1920x1520 | 先撤工作目录再撤 index：第一步没有效果，切换被拒
pics/03-shot-h3h-r1-add.png | 1920x1386 | 改文件、算名字、git add：对象是 add 这一步写进去的
pics/03-shot-h3h-r1-find.png | 1920x1184 | 知道名字和不知道名字时怎么找；再把内容放回去
pics/03-shot-h3h-r1-undo.png | 1920x1083 | 两处都撤之后：对象 32a29cb 还在对象库里
pics/03-shot-h3h-r2-find.png | 1920x1083 | 在整个仓库目录里找：对象库、fsck、日志、stash、全文搜索都没有
pics/03-shot-h3h-r2-undo.png | 1920x1150 | 没 add 的改动：git restore 之后工作目录回到提交里的版本
pics/03-shot-h3i-edit.png | 1920x1386 | 第二版 add 了，第三版只在工作目录里：status 是 MM
pics/03-shot-h3i-undo.png | 1920x1318 | 两处都撤之后：第二版的对象还在，第三版的对象从来没有过
pics/03-shot-h4a-fast-forward.png | 1920x781 | H4a 合并输出 Fast-forward，合并前后对象数都是 8，自标记以来新建的对象文件是 0 个
pics/03-shot-h4b-new-objects.png | 1920x680 | H4b 合并提交的内容，两行 parent；自标记以来新建的对象只有 1 个目录对象和 1 个提交对象
pics/03-shot-h4b-three-columns.png | 1920x378 | H4b 合并前三个文件各自在共同祖先、main、topic 里的文件对象名
pics/03-shot-h4c-merge-new-objects.png | 1920x512 | H4c 合并结果：story.txt 是新的文件对象，新对象共 3 个
pics/03-shot-h4c-three-names.png | 1920x310 | H4c story.txt 在共同祖先、main、topic 里的三个名字
pics/03-shot-h4d-abort.png | 1920x546 | H4d 放弃合并之后：状态干净，story.txt 回到编号 0，MERGE_HEAD 消失
pics/03-shot-h4d-conflict-index.png | 1920x747 | H4d 冲突后 index 里 story.txt 的三项
pics/03-shot-h4d-markers-merge-head.png | 1920x1285 | H4d 工作目录里的冲突标记，MERGE_HEAD 和 MERGE_MSG
pics/03-shot-h4d-resolve.png | 1920x680 | H4d 解决后 add：index 里只剩编号 0 的一项；提交有两行 parent
pics/03-shot-h4d-theirs.png | 1920x814 | H4d checkout --theirs 之后：只改工作目录，add 之后 index 才变
pics/03-shot-h4e-merge-index.png | 1920x949 | H4e 合并的输出和 index：f5、f7 有多个编号
pics/03-shot-h4e-per-file.png | 1920x546 | H4e 逐个文件：index 里的项、工作目录里有没有、第一行
pics/03-shot-h4f-rebase-result.png | 1920x982 | H4f 变基之后：两个新提交，作者时间不变，提交者时间和 parent 变了；fsck 的结果
pics/03-shot-h5a-after-gc.png | 1920x882 | H5a 默认 git gc 之后：两个打包文件和它们的文件
pics/03-shot-h5a-cruft-verify.png | 1920x445 | H5a 带 .mtimes 的打包文件里只有没人指向的那个文件对象
pics/03-shot-h5a-prune-now.png | 1920x982 | H5a git gc --prune=now 之后：只剩一个打包文件，那个文件对象读不出来
pics/03-shot-h5b-gc-survivors.png | 1920x579 | H5b 默认 git gc 之后：活下来的两个在带 .mtimes 的打包文件里
pics/03-shot-h5b-mtime-readd.png | 1920x915 | H5b 改修改时间，再 add 一次：refreshed 的修改时间变成现在，其余不变
pics/03-shot-h5b-prune.png | 1920x613 | H5b git prune --expire=2.weeks.ago 只删了 old
pics/03-shot-h5c-expire.png | 1920x646 | H5c 日志过期之后：fsck 报它，gc --prune=now 删掉它
pics/03-shot-h5c-gc-keeps.png | 1920x747 | H5c 日志还在时 gc --prune=now：提交仍在，被收进打包文件
pics/03-shot-h5c-reset-fsck.png | 1920x949 | H5c reset --hard 之后：分支上列不出，fsck 不报，fsck --no-reflogs 报
pics/03-shot-h5d-delta-table.png | 1920x445 | H5d kernel/sched.c 的 6 个版本在打包文件里怎么存
pics/03-shot-h5d-depth.png | 1920x579 | H5d 这几个版本的链深度，和整个打包文件的链长统计
pics/03-shot-h5d-read-times.png | 1920x982 | H5d 读两个版本的用时：单次都是 0.001 s，连读 100 次约 0.075 s
pics/03-shot-h5e-with-graph.png | 1920x1386 | H5e 有 commit-graph 的 4 个命令各 5 次计时
pics/03-shot-h5e-without-graph.png | 1920x1117 | H5e 不用 commit-graph 的 4 个命令各 3 次计时
pics/03-shot-h6-checkout.png | 1920x1016 | H6 git checkout -f HEAD -- . 之后：两个文件建出来，status 干净，index 里两项
pics/03-shot-h6-compare.png | 1920x411 | H6 五个名字的逐个比较
pics/03-shot-h6-run-and-checks.png | 1920x1083 | H6 程序打印的五个名字，创建的 7 个文件，真的 Git 的检查结果

## 04 手绘图

pics/04-first-vs-today.png | 1920x877 | 第一个提交和今天的 Git：哪些一样，哪些不一样
pics/04-index-names.png | 1920x928 | 同一个文件，名字和说法的变化
pics/04-overview.png | 1920x1166 | Git 是怎么来的：三段
pics/04-three-sources.png | 1920x989 | Linus 2006 年说的三个来源，各自给了 Git 什么

## 04 终端留档图

pics/04-shot-o2-attempts.png | 1920x680 | 四次尝试：前三次失败的原因
pics/04-shot-o2-build-ok.png | 1920x747 | 第四次编译通过，七个程序和源码未改的检查
pics/04-shot-o2-files.png | 1920x949 | 第一个提交里的文件和行数
pics/04-shot-o3-absent.png | 1920x680 | 没有 HEAD、refs、分支、标签、配置
pics/04-shot-o3-cat-file.png | 1920x1419 | cat-file 读 blob、tree、commit
pics/04-shot-o3-hash.png | 1920x915 | 名字等于存放的文件的 SHA-1
pics/04-shot-o3-index-xxd.png | 1920x613 | index 文件的十六进制
pics/04-shot-o3-init.png | 1920x1453 | init-db 之后的目录
pics/04-shot-o3-modern.png | 1920x1520 | 让今天的 git 读 2005 年的对象库
pics/04-shot-o3-objects.png | 1920x949 | 2005 年的对象库里的全部对象
pics/04-shot-o3-second.png | 1920x915 | 第二个提交：show-diff、update-cache、write-tree、commit-tree -p
pics/04-shot-o3-update-cache.png | 1920x1318 | update-cache 之后：两个对象文件和 index
pics/04-shot-o3-write-commit.png | 1920x1050 | write-tree 和 commit-tree

## 05 手绘图

pics/05-dispatch.png | 1920x1264 | 一条命令从 main 到 cmd_commit 的路径
pics/05-ex1-add.png | 1920x1440 | git add 的调用链：从 cmd_add 到 index 改名
pics/05-ex1-commit.png | 1920x1104 | git commit 的调用链：目录对象、提交对象、引用事务
pics/05-ex1-objects.png | 1920x1280 | push 发送哪些对象：新提交可达的 11 个对象，对方已有 7 个，发送 4 个
pics/05-ex1-push.png | 1920x1536 | git push 的进程树：本地一侧、对端一侧、管道上的数据
pics/05-ex2-flow.png | 1920x1558 | git checkout feature 的调用链：引用、index、两棵树、判断、工作目录、写 index、改 HEAD
pics/05-ex2-paths.png | 1920x1280 | T2 的六个路径：三个对象名一比，落到哪个结果函数，index 条目之后带什么标记
pics/05-ex2-timeline.png | 1920x1360 | T2 的时间线：index 加锁、遍历、改工作目录、写 index、改 HEAD
pics/05-ex3-callchains.png | 1920x1664 | merge 和 rebase 的调用链并排：从入口到引用更新，在 merge_ort_nonrecursive_internal 汇合
pics/05-ex3-history.png | 1920x1632 | 同一段分叉历史：合并前、merge 之后、rebase 之后
pics/05-ex3-three-trees.png | 1920x1056 | merge 和 rebase 每次合并的三棵树，以及结果树怎么接到下一步
pics/05-index-bytes.png | 1920x1152 | index 文件 514 字节的分段和各自对应的结构
pics/05-overview.png | 1920x1232 | 七条命令各动哪里
pics/05-structs.png | 1920x1696 | commit B 的内存对象和它指向的两个未解析节点

## 05 终端留档图

pics/05-shot-branch-strace.png | 1920x714 | git branch x 的 strace：锁文件、reflog、改名的顺序
pics/05-shot-commit-values.png | 1920x613 | gdb 里提交 B 和父提交 A 的结构值
pics/05-shot-d0-smoke.png | 1920x949 | 调试器停在 write_loose_object：从 cmd_add 到这里的十二层调用
pics/05-shot-dispatch-stack.png | 1920x714 | commit 入口处的调用栈和命令表项
pics/05-shot-ex1-add-strace.png | 1920x1184 | git add 的系统调用：锁、对象文件、index 改名
pics/05-shot-ex1-commit-strace.png | 1920x848 | 系统调用：HEAD.lock、main.lock、两个 reflog、改名
pics/05-shot-ex1-commit-tree-gdb.png | 1920x1184 | 调试器：update_one 写 docs 和根，src 提前返回
pics/05-shot-ex1-mini-result.png | 1920x1184 | 让 git 判断手写程序的结果：status、fsck、HEAD、对象文件比较
pics/05-shot-ex1-push-trace.png | 1920x1957 | GIT_TRACE 和 GIT_TRACE_PACKET：进程启动顺序和两头收发的行
pics/05-shot-ex1-recv-replay.png | 1920x949 | 调试器重放 receive-pack：包头、对象数、隔离目录的环境变量
pics/05-shot-ex1-t8-before.png | 1920x714 | 第二次 push 之前：N2 和 B 的根目录对象、src 目录对象、src/util.c 是同一批名字；要发的对象清单有 4 行
pics/05-shot-ex1-t8-pack2.png | 1920x646 | 第二次 push 发出的包：4 个对象，其中 3 个标着远端已有
pics/05-shot-ex2-mini-predict.png | 1920x747 | 程序在 T2 上的预测：6 个路径的 H、I、M、工作目录状态、动作、手册行号，以及写入、删除、建目录、删目录的预测
pics/05-shot-ex2-t1-after.png | 1920x714 | git branch topic2 之后：.git 里只多两个文件，index 没变，对象数 17 到 17
pics/05-shot-ex2-t1-strace.png | 1920x680 | git branch topic2 在 strace 里的完整顺序：读提交、建锁文件、写 40 和 1 字节、写日志 151 字节、改名
pics/05-shot-ex2-t2-order.png | 1920x1117 | git checkout feature 在 strace 里的读写顺序，从读提交到 HEAD.lock 改名
pics/05-shot-ex2-t2-twoway.png | 1920x949 | T2 里 docs/guide.md 和 src/main.c 两个路径在 gdb 里的三个条目和走到的函数
pics/05-shot-ex2-t4-verify.png | 1920x310 | T4：verify_uptodate_1 里 changed=0x21，工作目录文件 119 字节，index 条目 102 字节
pics/05-shot-ex2-t5-carry.png | 1920x344 | T5：切换成功，stdout 多一行 M README.md，status 里 README.md 仍是 M
pics/05-shot-ex2-t6a.png | 1920x949 | T6a：两个文件都改了没 add，README.md 走 keep_entry，src/main.c 在 verify_uptodate_1 里被拒绝
pics/05-shot-ex2-t6b.png | 1920x848 | T6b：两个文件都 add 了，README.md 仍走 keep_entry，src/main.c 直接走 reject_merge
pics/05-shot-ex2-t6c.png | 1920x882 | T6c：两个文件都提交了，都走 merged_entry，verify_uptodate_1 放行
pics/05-shot-ex3-ff.png | 1920x1117 | 快进之前和之后：命令输出、两个分支文件、对象列表对比、reflog 一行
pics/05-shot-ex3-merge-bases.png | 1920x579 | 调试器里：共同祖先是 b945320，快进条件的最后一项为 0
pics/05-shot-ex3-merge-callback.png | 1920x781 | 调试器里：README.md 当场定案，docs 当场定案，src 记成未定
pics/05-shot-ex3-merge-content.png | 1920x1856 | 调试器里：三个输入的对象名、xdl_merge 的输入大小、写出 140 字节的 a11cb3a
pics/05-shot-ex3-rebase-names.png | 1920x512 | 调试器里：upstream、onto、orig_head 三个名字，共同祖先，can_fast_forward 返回 0
pics/05-shot-ex3-rebase-t1.png | 1920x714 | 调试器里：do_recursive_merge 的参数、merge_incore_nonrecursive 的三棵树和标签
pics/05-shot-ex3-t7-1b.png | 1920x1117 | 1b：祖先换成 B，src/main.c 三边都不同，进了 handle_content_merge 和 xdl_merge
pics/05-shot-ex3-t7-2b.png | 1920x1419 | 2b：我方是手改过的 X，祖先用 B，src/main.c 冲突，退出码 1
pics/05-shot-head-two-reads.png | 1920x1251 | HEAD 解析时 files 后端读了两次文件
pics/05-shot-lock-kill.png | 1920x1050 | SIGKILL 之后锁文件留下、下一次 git add 被拒
pics/05-shot-mini-vs-cat.png | 1920x814 | 小程序和 git cat-file 对同一个根目录对象的输出

## 06 手绘图

pics/06-branch.png | 1920x1130 | 建分支：Subversion 写一个带 copyfrom 的版本文件，Git 写一个 41 字节的分支文件
pics/06-commit-server.png | 1920x1506 | svn commit 在服务器上的步骤，和 git commit 的写入顺序并排
pics/06-merge.png | 1920x1184 | 同一段分叉历史和合并之后：Subversion 的版本序列和 mergeinfo，Git 的提交图
pics/06-overview.png | 1920x1062 | Subversion 和 Git 各有哪几处存东西，哪些要经过网络
pics/06-switch-local.png | 1920x1360 | 带着本地改动切分支：七种情形两边各是什么结果
pics/06-switch.png | 1920x1024 | 切分支：两边各自随文件数增长的那一步
pics/06-three-moments.png | 1920x1075 | 同一个新文件在三个时刻存在哪里：Subversion 和 Git

## 06 终端留档图

pics/06-shot-branch-client.png | 1920x546 | svn copy 的客户端系统调用汇总：只读 wc.db，没有写任何文件
pics/06-shot-branch-copy.png | 1920x680 | 建分支的命令输出：Committed revision 4，svn log -v 显示 A /branches/feature (from /trunk:3)
pics/06-shot-branch-revfile-5000.png | 1920x1386 | 5000 个文件的项目建分支：新版本文件的文本部分
pics/06-shot-branch-revfile.png | 1920x478 | db/revs/0/4 的文本部分：copyfrom: 3 /trunk
pics/06-shot-branch-server-written.png | 1920x848 | svn copy 的服务器系统调用汇总：写 txn-protorevs/3-3.rev 共 759 字节、revprops/0/4 共 106 字节
pics/06-shot-branch-tag-commit.png | 1920x646 | 往标签里提交：svn commit 输出 Committed revision 7，退出码 0
pics/06-shot-git-loose.png | 1920x747 | Git 的三次提交：每次新增哪些松散对象，磁盘上多大
pics/06-shot-interrupt-cleanup.png | 1920x1150 | svn cleanup 之后：锁清掉了，服务器上的事务目录还在
pics/06-shot-interrupt-state.png | 1920x1117 | kill -9 之后：status 里的 L、WC_LOCK、服务器上的事务目录、再次提交被拒
pics/06-shot-merge-conflict.png | 1920x882 | 有冲突的 svn merge：输出、status 和旁边的文件
pics/06-shot-merge-first.png | 1920x579 | svn merge 的输出和 status
pics/06-shot-merge-git-again.png | 1920x714 | Git 重复合并：没有新内容时只打印 Already up to date，只有 ORIG_HEAD 变了
pics/06-shot-merge-git-parents.png | 1920x512 | Git 的合并提交：两行 parent
pics/06-shot-merge-mergeinfo.png | 1920x814 | 合并之后、提交之前的属性变化和 propget
pics/06-shot-merge-r9.png | 1920x848 | r9 在仓库里留下的变更路径和属性
pics/06-shot-merge-resolve.png | 1920x646 | 冲突的提交被拒、resolve 之后再提交
pics/06-shot-merge-svn-prop.png | 1920x378 | Subversion 的 r9：/trunk 目录上的 svn:mergeinfo 属性
pics/06-shot-merge-third.png | 1920x1016 | 第三次合并：topic 上没有新提交，属性仍然被改
pics/06-shot-offline-git.png | 1920x882 | 没有远端时 git fetch、push 的输出
pics/06-shot-offline-svn.png | 1920x1083 | 没有服务器时 svn log、commit、update、copy、switch 的输出
pics/06-shot-size-small.png | 1920x848 | 20 次提交之后、vacuum 前后的 .svn 大小
pics/06-shot-svn-add-tracked.png | 1920x646 | 对已经被跟踪、已经修改的文件执行 svn add：警告、退出码 1，status 仍是 M
pics/06-shot-svn-add.png | 1920x680 | svn add 之后：status 输出、NODES 两行、pristine 个数不变
pics/06-shot-svn-commit-server.png | 1920x915 | svn commit 服务器端：从取 write-lock 到 db/current 改名的系统调用
pics/06-shot-svn-layout.png | 1920x1050 | Subversion 服务器上的 db 目录：每个版本两个文件，另有 current、两个计数和锁文件
pics/06-shot-svn-log-gaps.png | 1920x1050 | svn log 看全仓库、只看主干、只看分支：三个列表的版本号
pics/06-shot-svn-number-order.png | 1920x613 | r9 这次提交里新号码 9 出现的先后：服务器的文件和套接字，客户端的输出
pics/06-shot-svn-out-of-date.png | 1920x814 | wc1 提交一个在服务器上已被别人改过的文件：被拒绝，号码不变
pics/06-shot-svn-revsizes.png | 1920x680 | 三个版本的版本文件大小，以及 r4 和 r6 的内容校验
pics/06-shot-switch-clean.png | 1920x1050 | svn switch 干净切换：输出、svn info 和 svn status
pics/06-shot-switch-client-sum.png | 1920x781 | svn switch 的客户端汇总：TCP 发 668 收 3661，写 wc.db 79 次，新建 4 个临时文件
pics/06-shot-switch-conflict.png | 1920x915 | svn switch 遇到同一行的本地改动：输出 C，留下三个多余文件，退出码 0
pics/06-shot-switch-git-m-b.png | 1920x714 | git checkout -m：末尾加一行的改动被合并过去
pics/06-shot-switch-git-m-b2.png | 1920x680 | git checkout -m：已经 add 的改动，加 -m 也被拒绝
pics/06-shot-switch-git-m-d.png | 1920x1419 | git checkout -m：改到同一行时切过去并留下冲突
pics/06-shot-switch-git-refuse.png | 1920x579 | git checkout 遇到同一个文件的本地改动：error、Aborting，退出码 1，index 不变
pics/06-shot-switch-nodes.png | 1920x1016 | wc.db 的 NODES 表切换前后：每一行的 repos_path 从 trunk 变成 branches/feature
pics/06-shot-switch-tree-conflict.png | 1920x915 | svn switch 遇到未纳入版本管理的同名文件：树冲突记在目录 src/net 上

## 07 手绘图

pics/07-btrfs-cow.png | 1920x1232 | 建快照前后，以及改了一个数据块之后：两个子卷各自的树根和共享的数据块
pics/07-overview.png | 1920x1184 | 一个前提，三件事，两个对照
pics/07-three-systems.png | 1920x1280 | 同一件事「不复制内容就得到一份可以各自改下去的副本」在三个系统里的做法

## 07 终端留档图

pics/07-shot-add-object.png | 1920x646 | add 之后：对象库多了一个 105 字节的文件
pics/07-shot-branch-41.png | 1920x915 | 在 17291 个文件的树上连建 5 个分支，每个分支文件 41 字节
pics/07-shot-change-one-block.png | 1920x982 | 改 50 字节之后：proj 的独占和共享，三段数据块
pics/07-shot-delete-sync.png | 1920x1419 | 删 proj：命令立刻返回，目录不见，sync 等了 29 秒
pics/07-shot-extents-shared.png | 1920x982 | 建快照后，medium.txt 和 big.txt 在两个子卷里的数据块
pics/07-shot-kill-snapshot-count.png | 1920x344 | 打断 snapshot：最后留下的快照个数和每个里面的文件数
pics/07-shot-kill-snapshot.png | 1920x1184 | 打断 snapshot：前 16 次的结果
pics/07-shot-lock-kill.png | 1920x1050 | SIGKILL 之后 index.lock 留下，下一次 git add 被拒绝
pics/07-shot-mini-git-names.png | 1920x411 | 44 行程序打印的五个名字，和 Git 的逐个比较
pics/07-shot-names-same.png | 1920x579 | 同一份 main.c 用三种办法得到同一个名字
pics/07-shot-never-added.png | 1920x1184 | 没 add 就撤销：对象库里从头到尾没有这个内容
pics/07-shot-no-merge.png | 1920x646 | 试 merge 和 ancestor 两个命令
pics/07-shot-revert-not-shared.png | 1920x1218 | 把内容改回原样之后：sha1 相同，但仍是三段，仍有 4.00KiB 独占
pics/07-shot-ro-errors.png | 1920x1083 | 只读快照：属性和各种写操作的报错
pics/07-shot-send-incremental-dump.png | 1920x747 | 增量流的全部 10 条命令
pics/07-shot-snap-create-list.png | 1920x478 | 建快照并列出子卷
pics/07-shot-snap-stat-inode-dev.png | 1920x445 | snap1 和 proj 里同一批文件的 inode 和设备号
pics/07-shot-status-time.png | 1920x546 | 没有改动时 git status 的耗时：5 次都是 0.012 秒
pics/07-shot-switch-m-stages.png | 1920x781 | git checkout -m：改到同一行时切过去，index 里有三项
pics/07-shot-switch-refused.png | 1920x613 | git checkout feature 被拒绝，什么都没变
pics/07-shot-two-parents.png | 1920x445 | 合并提交 9d364d2 的内容：一个 tree、两行 parent
