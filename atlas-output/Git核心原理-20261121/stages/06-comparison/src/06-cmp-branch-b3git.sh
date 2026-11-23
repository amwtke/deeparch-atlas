#!/bin/bash
# B3 Git 对照: 同样的 (d)(e)(f)(g), git checkout feature。用法: bash 06-cmp-branch-b3git.sh <名字>
#   场景: main = B, feature = C(base.sh: mk_A mk_B mk_C_on_feature, 再 git switch main)。每个用例从原版仓库 cp -a 一份全新副本, 先 git update-index --refresh
. /home/lima.guest/lab/cmp/branch/tools/06-cmp-branch-lib.sh
RUN=$BR/runs/b3git-$1
rm -rf "$RUN"; mkdir -p "$RUN"
doit() { echo "\$ $1"; eval "$1" 2>&1; echo "# exit code: $?"; }
main() {
echo "# B3 Git 对照: (d)(e)(f)(g)。(a)(b)(c) 的 Git 版本见 05 的 FACTS-deep-ex2.md 第 5 节 T5 和第 12 节 T6a/T6b/T6c"
git_scene "$RUN/orig" mk_B mk_C_on_feature; ( cd "$RUN/orig"; . $GENV; git switch -q main )
. $GENV
for c in d e f g; do
  rm -rf "$RUN/c-$c"; cp -a "$RUN/orig" "$RUN/c-$c"; cd "$RUN/c-$c"; git update-index -q --refresh
  echo; echo "# ================= ($c) ================="
  echo "\$ git status --short --branch"; git status --short --branch
  case $c in
  d) echo "# src/main.c 本地改了分支也改的同一行(未 add)"
     doit 'printf "#include <stdio.h>\n#include \"util.h\"\n\nint main(void)\n{\n    printf(\"local=%%d\\\\n\", add(1, 2));\n    return 0;\n}\n" > src/main.c' ;;
  e) echo "# docs/guide.md 本地改动(未 add), 分支删掉了它"
     doit "echo 'local guide note' >> docs/guide.md" ;;
  f) echo "# 本地有未跟踪的 src/net/socket.c(内容和分支的不同), 分支要新增这个路径"
     doit "mkdir -p src/net && printf 'int local_socket(void)\n{\n    return 1;\n}\n' > src/net/socket.c" ;;
  g) echo "# 新文件 notes.txt 已 git add, 未提交"
     doit "echo notes > notes.txt"; doit "git add notes.txt" ;;
  esac
  echo "\$ git status --short --branch"; git status --short --branch
  cp .git/index $RUN/index.$c.before; find . -path ./.git -prune -o -type f -printf '%p %s\n' | sort > $RUN/w.$c.before
  echo "\$ git checkout feature"; git checkout feature 2>&1; echo "# exit code: $?"
  echo "\$ git status --short --branch"; git status --short --branch
  echo "\$ git rev-parse --abbrev-ref HEAD"; git rev-parse --abbrev-ref HEAD
  echo "# .git/index 前后: $(cmp -s $RUN/index.$c.before .git/index && echo 相同 || echo 不同)"
  echo "# 工作文件(不含 .git)前后差异(路径 字节; < 之前 > 之后):"
  find . -path ./.git -prune -o -type f -printf '%p %s\n' | sort > $RUN/w.$c.after; diff $RUN/w.$c.before $RUN/w.$c.after
  echo "\$ git diff"; git diff
  echo "\$ git diff --cached --stat"; git diff --cached --stat
  echo "# 工作区文件: $(find . -path ./.git -prune -o -type f -print | sort | tr '\n' ' ')"
done
}
main 2>&1 | scrub
