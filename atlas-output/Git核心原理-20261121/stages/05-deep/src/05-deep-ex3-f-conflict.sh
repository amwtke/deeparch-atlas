#!/bin/bash
# ex3 R4: 冲突情形。用法: bash -s -- merge|rebase < 本脚本
# 场景: mk_conflict 之后, main 和 topic 都改了 README.md 第 1 行 (M3 / T3)
. /home/lima.guest/lab/deep/ex3/lib.sh
W=${1:-merge}
EDITOR=true; export GIT_EDITOR=true
filt() { grep -E 'O_CREAT|O_WRONLY|O_RDWR|rename|unlink|mkdir|execve|clone|linkat' "$1" | grep -v -E '/lib/|/usr/lib|ld\.so|/proc/|locale|gconv|/dev/null|\.attributes|tmp_obj' | sed -e 's|^[0-9]* ||' -e "s|$E/[a-z0-9]*/||g" -e 's|AT_FDCWD, ||' -e 's|^[0-9.]* ||' | cut -c1-210; }
show_state() {
  run "git status | head -12"
  run "git status --short"
  run "echo HEAD: \$(cat .git/HEAD); echo main: \$(cat .git/refs/heads/main); echo topic: \$(cat .git/refs/heads/topic)"
  run "ls .git | tr '\n' ' '; echo"
  run "git ls-files -s"
  run "git ls-files -u"
}
show_file() { echo "--- .git/$1"; cat .git/$1 2>&1; }
resolve() { printf '# demo (resolved)\n\nA small project used in the examples.\n\nSee docs/guide.md.\n' > README.md; }

if [ $W = merge ]; then
  echo "################ R4-merge: git merge topic (冲突)"
  fresh cm conflict
  run git log --graph --oneline --all
  run "git cat-file -p main^{tree}:README.md; echo ----; git cat-file -p topic^{tree}:README.md; echo ----; git cat-file -p main~3:README.md"
  export GIT_AUTHOR_DATE=$T_MERGE GIT_COMMITTER_DATE=$T_MERGE
  objs > /tmp/ex3_cb
  run "git merge topic -m 'merge topic'; echo exit=\$?"
  echo "# 冲突停下来时新增的对象:"; objs | comm -13 /tmp/ex3_cb - 
  echo "# 冲突后的状态"
  show_state
  for f in MERGE_HEAD MERGE_MODE MERGE_MSG ORIG_HEAD AUTO_MERGE; do show_file $f; done
  run "git rev-parse --verify AUTO_MERGE; git ls-tree AUTO_MERGE"
  run "git cat-file -t AUTO_MERGE"
  echo "# 三个 stage 的内容"
  run "for s in 1 2 3; do echo \"stage \$s: \$(git rev-parse :\$s:README.md)\"; git cat-file -p :\$s:README.md | head -2; done"
  run "cat README.md"
  run "git diff | head -20"
  run "git log --oneline -1; git rev-list --count HEAD"
  echo
  echo "# 继续: 手工解决 -> git add -> git commit"
  resolve
  run "git add README.md"
  run "git ls-files -s README.md; git ls-files -u | wc -l"
  run "git commit --no-edit; echo exit=\$?"
  run "git log --graph --oneline --all"
  run "git cat-file -p HEAD"
  run "ls .git | tr '\n' ' '; echo"
  run "tail -2 .git/logs/HEAD | cut -c83-"
  echo
  echo "################ R4-merge: 中止 (git merge --abort), 另一份拷贝"
  fresh cm2 conflict
  export GIT_AUTHOR_DATE=$T_MERGE GIT_COMMITTER_DATE=$T_MERGE
  git merge topic -m 'merge topic' >/dev/null 2>&1
  run "ls .git | tr '\n' ' '; echo; git status --short"
  run "strace -f -e trace=execve,clone,unlinkat,openat -o /tmp/ex3_abort.raw git merge --abort; echo exit=\$?"
  echo "# --abort 的 strace (execve / clone / 写与删除):"
  filt /tmp/ex3_abort.raw
  run "git status --short; ls .git | tr '\n' ' '; echo"
  run "echo HEAD: \$(git rev-parse HEAD); cat README.md | head -2"
  run "tail -1 .git/logs/HEAD | cut -c83-"
  echo
  echo "################ R4-merge: 冲突那一次 merge 的 strace (写入类调用)"
  fresh cm3 conflict
  export GIT_AUTHOR_DATE=$T_MERGE GIT_COMMITTER_DATE=$T_MERGE
  strace -f -ttt -s 200 -e trace=openat,rename,renameat,renameat2,unlink,unlinkat,mkdirat,linkat,execve,clone -o /tmp/ex3_cm.raw git merge topic -m 'merge topic' >/dev/null 2>&1
  filt /tmp/ex3_cm.raw
else
  echo "################ R4-rebase: git rebase main (冲突)"
  fresh cr conflict
  GIT_COMMITTER_DATE=2026-11-22T10:08:30+08:00 git switch -q topic
  run git log --graph --oneline --all
  export GIT_COMMITTER_DATE=$T_REBASE
  objs > /tmp/ex3_cb
  run "git rebase main; echo exit=\$?"
  echo "# 冲突停下来时新增的对象:"; objs | comm -13 /tmp/ex3_cb - 
  echo "# 冲突后的状态"
  show_state
  for f in REBASE_HEAD CHERRY_PICK_HEAD MERGE_MSG ORIG_HEAD AUTO_MERGE; do show_file $f; done
  echo "# .git/rebase-merge/ 里的文件和内容"
  run "ls -la .git/rebase-merge | tail -n +4 | awk '{print \$5, \$9}'"
  for f in $(ls .git/rebase-merge); do echo "--- rebase-merge/$f"; head -5 .git/rebase-merge/$f; done
  run "for r in REBASE_HEAD HEAD ORIG_HEAD; do echo \$r=\$(git rev-parse --short \$r); done"
  run "git log --graph --oneline --all"
  run "cat README.md"
  echo
  echo "# 继续: 手工解决 -> git add -> git rebase --continue"
  resolve
  run "git add README.md"
  run "strace -f -e trace=execve,clone -o /tmp/ex3_cont.raw git rebase --continue; echo exit=\$?"
  echo "# --continue 的 strace (execve / clone):"
  grep -E 'execve|clone' /tmp/ex3_cont.raw | sed -e 's|^[0-9]* ||' -e 's|0x[0-9a-f]* /\* [0-9]* vars \*/||' | cut -c1-200
  run "git log --graph --oneline --all"
  run "git cat-file -p topic"
  run "echo HEAD: \$(cat .git/HEAD); ls .git | tr '\n' ' '; echo"
  run "tail -4 .git/logs/HEAD | cut -c83-"
  run "git cat-file -p ORIG_HEAD | head -1; echo ORIG_HEAD=\$(cat .git/ORIG_HEAD)"
  echo
  echo "################ R4-rebase: 中止 (git rebase --abort), 另一份拷贝"
  fresh cr2 conflict
  GIT_COMMITTER_DATE=2026-11-22T10:08:30+08:00 git switch -q topic
  export GIT_COMMITTER_DATE=$T_REBASE
  git rebase main >/dev/null 2>&1
  run "echo HEAD: \$(cat .git/HEAD); ls .git | tr '\n' ' '; echo; git status --short"
  run "strace -f -e trace=execve,clone,unlinkat -o /tmp/ex3_rabort.raw git rebase --abort; echo exit=\$?"
  echo "# --abort 的 strace (execve / clone / 删除):"
  grep -E 'execve|clone|unlinkat' /tmp/ex3_rabort.raw | sed -e "s|$E/[a-z0-9]*/||g" -e 's|AT_FDCWD, ||' -e 's|^[0-9]* ||' -e 's|0x[0-9a-f]* /\* [0-9]* vars \*/||' | grep -v -E '/lib/|ENOENT' | cut -c1-200
  run "echo HEAD: \$(cat .git/HEAD); echo topic: \$(cat .git/refs/heads/topic); ls .git | tr '\n' ' '; echo; git status --short"
  run "git log --graph --oneline --all"
  run "tail -4 .git/logs/HEAD | cut -c83-"
  echo
  echo "################ R4-rebase: 冲突那一次 rebase 的 strace (写入类调用, 只列 .git/rebase-merge 与 refs 相关和工作区)"
  fresh cr3 conflict
  GIT_COMMITTER_DATE=2026-11-22T10:08:30+08:00 git switch -q topic
  export GIT_COMMITTER_DATE=$T_REBASE
  strace -f -ttt -s 200 -e trace=openat,rename,renameat,renameat2,unlink,unlinkat,mkdirat,rmdir,linkat,execve,clone -o /tmp/ex3_cr.raw git rebase main >/dev/null 2>&1
  filt /tmp/ex3_cr.raw | grep -v -E 'objects/' > /tmp/ex3_cr.flt
  n=$(grep -n 'rebase-merge/msgnum' /tmp/ex3_cr.flt | tail -1 | cut -d: -f1)
  echo "# 过滤后共 $(wc -l < /tmp/ex3_cr.flt) 行; 前两个 pick 的调用序列与 D3-b-rebase.log 相同, 这里只列从第 3 个 pick (冲突的那个) 开始的部分 (第 $n 行起)"
  tail -n +$n /tmp/ex3_cr.flt
  echo "# (objects/ 下的创建已省略; 新对象数: $(grep -c '[^n]linkat(' /tmp/ex3_cr.raw))"
fi
