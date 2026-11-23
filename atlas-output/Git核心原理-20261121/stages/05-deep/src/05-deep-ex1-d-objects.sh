#!/bin/bash
# 例一 d: push 发送的 pack 里有哪些对象, 为什么正好是这些
E=/home/lima.guest/lab/deep/ex1; . $E/lib.sh
fresh d-objs S2
echo "# pack 来自 D1-d-record.log: strace 录到的 push 真实流量里的 pack 部分 ($E/rec/pack.bin)"
run "ls -l $E/rec/pack.bin | awk '{print \$5, \"字节\"}'"
run "xxd -l 12 $E/rec/pack.bin   # 头: 'PACK' + 版本 2 + 对象数 4"
echo "# 在一个空的临时仓库里对这个 pack 做 index-pack + verify-pack -v"
SC=$E/runs/scratch-idx; rm -rf $SC; mkdir -p $SC; cd $SC; git init -q -b main .
cp $E/rec/pack.bin $SC/x.pack
run "git index-pack x.pack"
run "ls"
run "git verify-pack -v x.idx"
echo "# 上面一列是对象名, 第二列类型, 第三列原始大小, 第四列在 pack 里的大小, 第五列 pack 内偏移; 没有 'depth' 和 '基对象' 列 = 没有任何 delta"
echo "# 给 pack 里每个对象标上名字 (回到发送端仓库用 rev-list --objects 查路径):"
cd $E/runs/d-objs/work
git verify-pack -v $SC/x.idx | awk '$2 ~ /^(commit|tree|blob)$/ {print $1}' | sort > $E/runs/in_pack.txt
echo "$ git rev-list --objects b945320 ^1fc4a4e    # 新提交可达、但对方已有的提交 1fc4a4e 不可达的对象 (名字 路径)"
git rev-list --objects b945320 ^1fc4a4e
git rev-list --objects b945320 ^1fc4a4e | awk '{print $1}' | sort > $E/runs/revlist_new.txt
run "wc -l < $E/runs/in_pack.txt; wc -l < $E/runs/revlist_new.txt"
run "diff $E/runs/in_pack.txt $E/runs/revlist_new.txt && echo 'pack 里的对象集合 == rev-list 算出的集合'"
echo "# 反过来: 没有发送的对象 = 从对方现有提交 1fc4a4e 可达的对象"
run "git rev-list --objects 1fc4a4e"
echo "# 总共 b945320 可达的对象数 (应等于 发送 + 没发送):"
run "git rev-list --objects b945320 | wc -l; git rev-list --objects 1fc4a4e | wc -l; git rev-list --objects b945320 ^1fc4a4e | wc -l"
echo "# 新根树 f6490b8 的内容: 它引用了没发送的 src 树 9e24f9d 和 README 的 blob, 这些在对方已经有了"
run "git cat-file -p f6490b8"
echo "# 对方 remote.git 在 push 之前是否已经有 src 树 / README blob (有 => 不需要发送):"
run "git --git-dir=$E/S2/remote.git cat-file -t 9e24f9d; git --git-dir=$E/S2/remote.git cat-file -t b303e74"
echo "# 对方在 push 之前是否缺这 4 个新对象 (应全部 missing):"
for o in b945320 f6490b8 dcd15e9 b87e30d; do printf '%s: ' $o; git --git-dir=$E/S2/remote.git cat-file -e $o 2>&1 && echo present || echo missing; done
echo "# --thin 与 delta: pack-objects 的 trace2 里 written/delta:0 reused:0 (见 D1-d-push-trace.log), 即 4 个对象都整份存放, 没有用对方的树当 delta 基"
