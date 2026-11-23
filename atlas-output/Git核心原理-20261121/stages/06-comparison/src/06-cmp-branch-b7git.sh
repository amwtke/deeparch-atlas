#!/bin/bash
# B7 Git: git checkout -m feature (带本地改动)。用法: bash 06-cmp-branch-b7git.sh <名字>
#   起点同 B3 git: mk_A mk_B mk_C_on_feature, git switch main; 每个用例每种命令都从原版 cp -a 新副本, 先 git update-index --refresh
. /home/lima.guest/lab/cmp/branch/tools/06-cmp-branch-lib.sh
RUN=$BR/runs/b7git-$1
rm -rf "$RUN"; mkdir -p "$RUN"
doit() { echo "\$ $1"; eval "$1" 2>&1; echo "# exit code: $?"; }
fresh() { rm -rf "$RUN/$1"; cp -a "$RUN/orig" "$RUN/$1"; cd "$RUN/$1"; git update-index -q --refresh; }
modify() { case $1 in
  b)  doit "echo '/* local edit */' >> src/main.c" ;;
  b2) doit "echo '/* local edit */' >> src/main.c"; doit "git add src/main.c" ;;
  d)  doit 'printf "#include <stdio.h>\n#include \"util.h\"\n\nint main(void)\n{\n    printf(\"local=%%d\\\\n\", add(1, 2));\n    return 0;\n}\n" > src/main.c' ;;
  esac; }
state() {
  doit "git status --short --branch"
  doit "cat .git/HEAD"
  doit "git ls-files -s src/main.c"
  doit "git stash list"
  echo "\$ ls .git"; ls .git | tr '\n' ' '; echo
}
main() {
echo "# B7 git checkout -m feature。(b) main.c 末尾追加; (b2) 同 (b) 但先 git add; (d) 与分支同一行不同改动。都从 main(B) 出发, feature = C"
git_scene "$RUN/orig" mk_B mk_C_on_feature; ( cd "$RUN/orig"; . $GENV; git switch -q main )
. $GENV
for c in b b2 d; do
  echo; echo "################ 用例 ($c) ################"
  echo "# ---- 对照: 不带 -m ----"
  fresh "p-$c"; modify $c
  doit "git status --short --branch"
  doit "git checkout feature"
  doit "git status --short --branch"
  doit "git ls-files -s src/main.c"
  echo "# ---- git checkout -m feature ----"
  fresh "m-$c"; modify $c
  doit "git status --short --branch"
  echo "\$ git ls-files -s src/main.c (切换前)"; git ls-files -s src/main.c
  echo "\$ git count-objects -v (之前)"; git count-objects -v | tr '\n' ' '; echo
  echo "\$ git checkout -m feature   (stdout 和 stderr 分开)"
  git checkout -m feature >$RUN/out.$c 2>$RUN/err.$c; rc=$?
  echo "# --- stdout ---"; cat $RUN/out.$c; echo "# --- stderr ---"; cat $RUN/err.$c; echo "# exit code: $rc"
  state
  echo "\$ git count-objects -v (之后)"; git count-objects -v | tr '\n' ' '; echo
  echo "\$ cat src/main.c"; cat src/main.c
  doit "git diff"
  doit "git diff --cached"
  doit "git ls-files -u"
  if [ $c = d ]; then
    echo; echo "# ---- (d) 收尾: 以下各在 -m 之后状态的 cp -a 副本里试 ----"
    for r in add checkout-- restore main; do
      rm -rf "$RUN/r-$r"; cp -a "$PWD" "$RUN/r-$r"; ( cd "$RUN/r-$r"
        echo; echo "# ---- 收尾 $r ----"
        case $r in
          add) doit "git add src/main.c" ;;
          checkout--) doit "git checkout -- src/main.c" ;;
          restore) doit "git restore src/main.c" ;;
          main) doit "git checkout main" ;;
        esac
        doit "git status --short --branch"; doit "git ls-files -s src/main.c"; doit "cat .git/HEAD"
        echo "\$ cat src/main.c"; cat src/main.c; doit "git diff"; doit "git diff --cached" )
    done
  fi
done
}
main 2>&1 | scrub
