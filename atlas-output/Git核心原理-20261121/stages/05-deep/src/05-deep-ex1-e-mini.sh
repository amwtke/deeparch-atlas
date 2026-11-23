#!/bin/bash
# 例一 e: 小程序 05-mini-add-commit.py 手工做 add + commit, 再让 git 来判断
E=/home/lima.guest/lab/deep/ex1; . $E/lib.sh
fresh mini S0
echo "# 起点: 复制出来的提交 A 仓库, docs/guide.md 只在工作目录里"
run "git log --oneline; git status --short"
run "ls -l .git/index | awk '{print \$5}'; find .git/objects -type f | wc -l"
echo "# 运行小程序"
run "python3 $E/mini.py $PWD"
echo
echo "# ===== 让 git 来判断 ====="
run "git status --short; echo '(上一行之后没有输出 = status 为空)'"
run "git fsck --strict; echo fsck-exit=\$?"
run "git rev-parse HEAD"
run "test \$(git rev-parse --short HEAD) = b945320 && echo 'HEAD == b945320, 与 git 自己提交的名字相同' || echo '不一致!'"
run "git log --oneline"
run "git ls-files -s"
run "git cat-file -p HEAD"
echo "# 对象文件和 git 自己写的逐字节比较 (git 自己的结果取自模板 S2):"
for o in b87e30dfd04be7970a7434deab6536d91f0eb16a dcd15e936bdb78e3e29f6240cc9971d208b077b1 f6490b8d72546f4f2792cab39876870c4a4ae936 b94532096b793414a890410382c536b0e2365421; do
  f=objects/${o:0:2}/${o:2}
  if cmp -s .git/$f $E/S2/work/.git/$f; then echo "$o 压缩后的文件字节完全相同 ($(stat -c %s .git/$f) 字节)"; else echo "$o 文件字节不同 (小程序 $(stat -c %s .git/$f) / git $(stat -c %s $E/S2/work/.git/$f)); 内容是否相同: $(cmp -s <(git cat-file -p $o) <(git --git-dir=$E/S2/work/.git cat-file -p $o) && echo 相同)"; fi
done
echo "# index 对比: 小程序没写 TREE 扩展, git 自己写了"
run "python3 $E/idxdump.py .git/index --stat --nosum"
run "python3 $E/idxdump.py $E/S2/work/.git/index --nosum"
echo "# 再让 git 自己刷新并比较 (都应该没有差异):"
run "git update-index --refresh; echo refresh-exit=\$?"
run "git diff --cached --stat; echo diff-cached-exit=\$?"
run "git diff --stat; echo diff-exit=\$?"
echo "# 与 git 自己做出来的结果 (模板 S2) 比较 .git 里的文件 (名字 字节数; < 小程序 > git):"
run "diff <(files .git) <(files $E/S2/work/.git)"
echo "# 说明: 差异应只有 config (origin 地址路径长度不同, 与本实验无关)、index 大小 (424 对 514: 小程序没写 TREE 扩展)、COMMIT_EDITMSG (S2 的 13 字节 B 信息, mini 的副本里仍是 A 的 16 字节, 小程序不写它)、logs/HEAD 与 logs/refs/heads/main (小程序没写 reflog)"
run "git reflog"
