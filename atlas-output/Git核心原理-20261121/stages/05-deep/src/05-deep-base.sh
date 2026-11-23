# 三个例子共用的小仓库。用法(在虚拟机里): source /home/lima.guest/lab/deep/tools/base.sh
# 所有提交的时间都固定,所以同样的步骤在任何目录里得到的提交名都相同。
# 身份、HOME、PATH 由 env.sh 设定(调试版 git 2.53.0,不读任何全局配置)。
. /home/lima.guest/lab/deep/tools/env.sh

# commit_at <分钟> <说明>: 用固定时间提交(2026-11-22 10:<分钟>:00 +0800)
commit_at() {
  local t
  t="2026-11-22T10:$(printf %02d "$1"):00+08:00"
  GIT_AUTHOR_DATE="$t" GIT_COMMITTER_DATE="$t" git commit -q -m "$2"
}

# mk_A <目录>: 新建仓库并做第一个提交 A(README.md、src/main.c、src/util.c、src/util.h),结束时站在这个目录里
mk_A() {
  rm -rf "$1"; mkdir -p "$1"; cd "$1" || return 1
  git init -q -b main
  mkdir src
  printf '# demo\n\nA small project used in the examples.\n' > README.md
  printf '#include <stdio.h>\n#include "util.h"\n\nint main(void)\n{\n    printf("%%d\\n", add(1, 2));\n    return 0;\n}\n' > src/main.c
  printf '#include "util.h"\n\nint add(int a, int b)\n{\n    return a + b;\n}\n' > src/util.c
  printf 'int add(int a, int b);\n' > src/util.h
  git add README.md src
  commit_at 0 'A: first commit'
}

# write_guide: 写出例一要新增的文件 docs/guide.md(只写工作目录,不 add)
write_guide() {
  mkdir -p docs
  printf '# Guide\n\n1. Build with make.\n2. Run ./demo.\n' > docs/guide.md
}

# mk_B: 在 A 之上提交 B(新增 docs/guide.md)。例一要逐步跟踪的就是这一步;例二、例三直接调用它得到同样的 B
mk_B() {
  write_guide
  git add docs/guide.md
  commit_at 1 'B: add guide'
}

# mk_C_on_feature: 从 B 建分支 feature 并在上面提交 C:改 src/main.c 的一行,新增 src/net/socket.c(新目录),删掉 docs/guide.md(docs 目录随之消失)。结束时站在 feature 上
mk_C_on_feature() {
  git switch -q -c feature
  sed -i 's|printf("%d\\n", add(1, 2));|printf("sum=%d\\n", add(1, 2));|' src/main.c
  mkdir -p src/net
  printf 'int open_socket(void)\n{\n    return -1;\n}\n' > src/net/socket.c
  git rm -q docs/guide.md
  git add src/main.c src/net/socket.c
  commit_at 2 'C: feature work'
}

# mk_diverged: 从 B 做出例三的分叉历史。main: B - M1 - M2 ; topic: B - T1 - T2 。结束时站在 main 上
#   M1 改 README.md(末尾加一行)      M2 改 src/main.c 的末尾(return 之前加一行)
#   T1 改 src/main.c 的开头(加一行 include)  T2 新增 src/extra.c
# M2 和 T1 改的是同一个文件的不同位置。
mk_diverged() {
  git switch -q -c topic
  sed -i 's|#include <stdio.h>|#include <stdio.h>\n#include <stdlib.h>|' src/main.c
  git add src/main.c; commit_at 5 'T1: include stdlib'
  printf 'int extra(void)\n{\n    return 42;\n}\n' > src/extra.c
  git add src/extra.c; commit_at 6 'T2: add extra'
  git switch -q main
  printf '\nSee docs/guide.md.\n' >> README.md
  git add README.md; commit_at 3 'M1: readme points to guide'
  sed -i 's|    return 0;|    puts("done");\n    return 0;|' src/main.c
  git add src/main.c; commit_at 4 'M2: print done'
}

# mk_conflict: 在 mk_diverged 之后,再让两边各改 README.md 的第一行(同一行,内容不同)。结束时站在 main 上
mk_conflict() {
  git switch -q topic
  sed -i '1s|.*|# demo (topic)|' README.md
  git add README.md; commit_at 8 'T3: title on topic'
  git switch -q main
  sed -i '1s|.*|# demo (main)|' README.md
  git add README.md; commit_at 7 'M3: title on main'
}
