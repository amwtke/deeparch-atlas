#!/bin/bash
# 用法: 03-how-mini-git.sh <空的工作目录> <日志目录> <03-mini-git.py 的路径>
# 用一个不调用 git 的 Python 程序手写 5 个对象,再让真正的 git 检查、并据此生成 index 和工作区
set -u
[ $# -eq 3 ] || { echo "用法: $0 <空的工作目录> <日志目录> <03-mini-git.py 的路径>" >&2; exit 2; }
WORK=$(cd "$1" && pwd) || exit 2
mkdir -p "$2"; LOGDIR=$(cd "$2" && pwd)
PY=$(cd "$(dirname "$3")" && pwd)/$(basename "$3")
[ -f "$PY" ] || { echo "找不到程序: $3" >&2; exit 2; }
[ -z "$(ls -A "$WORK")" ] || { echo "工作目录不是空的: $WORK" >&2; exit 2; }
if git -C "$WORK" rev-parse --git-dir >/dev/null 2>&1; then
  echo "工作目录在某个 git 仓库里,退出: $WORK" >&2; exit 2
fi

export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null GIT_CONFIG_NOSYSTEM=1
export LC_ALL=C TZ=Asia/Shanghai

note() { printf '# %s\n' "$*" >> "$LOG"; }
cmd()  { printf '$ %s\n' "$*" >> "$LOG"; eval "$*" >> "$LOG" 2>&1 < /dev/null; }

main() {
  exec </dev/null
  LOG="$LOGDIR/H6-mini-git.log"; : > "$LOG"
  cd "$WORK"
  cp "$PY" ./03-mini-git.py
  note "===== 1. 程序有多长,调用不调用 git ====="
  cmd "wc -l 03-mini-git.py"
  note "下面列出源码里出现 subprocess / os.system / os.popen / 'git ' 的行(带行号);匹配到的如果只是注释,就说明没有真的调用"
  cmd "grep -n -E 'subprocess|os\\.system|os\\.popen|git ' 03-mini-git.py; echo \"exit=\$?\""
  note "下面列出所有 import 行"
  cmd "grep -n -E '^(import|from) ' 03-mini-git.py"
  note "===== 2. 在空目录 repo 里运行 ====="
  cmd "python3 03-mini-git.py repo"
  cmd "find repo -type f | sort"
  cd repo
  note "===== 3. 真正的 git 检查这些手写的对象 ====="
  cmd "git fsck --no-progress --strict; echo \"exit=\$?\""
  cmd "git log --format='%H %an %ad %s' --date=iso; echo \"exit=\$?\""
  cmd "git cat-file -p HEAD"
  cmd "git cat-file -p 'HEAD^{tree}'"
  cmd "git cat-file -p HEAD:src"
  cmd "git cat-file -p HEAD:src/main.c"
  note "现在没有 index、没有工作区文件"
  cmd "git status --short; echo \"exit=\$?\""
  note "===== 4. 让真正的 git 从这些对象建出 index 和工作区 ====="
  cmd "git checkout -f HEAD -- .; echo \"exit=\$?\""
  cmd "find . -path ./.git -prune -o -type f -print | sort"
  cmd "cat README.md src/main.c"
  cmd "git status --short; echo \"exit=\$?\""
  cmd "git ls-files -s"
  note "===== 5. 程序打印的 5 个名字 和 真 git 的名字 逐个比较 ====="
  cd "$WORK"
  python3 03-mini-git.py cmp-tmp > "$WORK/printed.txt" < /dev/null
  rm -rf cmp-tmp
  cat > "$WORK/expected.txt" <<'EOT'
1a1d68ef1537738d7a47fa2ed5b6c588f7cf1420 blob
21c95519c0624784ddc4edbbd0057a6bf3db08a8 blob
ad2abc3ce46872d5b75f87e03951e5fde3aaa17e tree
f50ddd4220234df7fe7e3c446efacf9143496191 tree
5e79627c3727b78a3fa7acf0bb86864026214ae1 commit
EOT
  note "程序再跑一次(目录 cmp-tmp)取输出,逐行与上面的期望值比较;期望值来自第 1 步演示仓库里真 git 给出的名字"
  paste -d' ' "$WORK/printed.txt" "$WORK/expected.txt" | while read -r pn pk en ek; do
    if [ "$pn" = "$en" ] && [ "$pk" = "$ek" ]; then r=same; else r=different; fi
    echo "$pk $pn $r" >> "$LOG"
  done
}
main
