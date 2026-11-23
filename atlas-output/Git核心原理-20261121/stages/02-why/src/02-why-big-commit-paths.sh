#!/bin/bash
# 用法: 02-why-big-commit-paths.sh <仓库路径> <日志文件> [新提交=a419e6d] [旧提交=v2.6.12-rc2^{commit}]
# 只读: 记下单行提交 a419e6d 前后,每一层目录和文件各自的对象名,以及哪些目录的 tree 名变了。
set -u
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null GIT_CONFIG_NOSYSTEM=1
export LC_ALL=C TZ=Asia/Shanghai
export GIT_AUTHOR_NAME="Demo User" GIT_AUTHOR_EMAIL="demo@example.com"
export GIT_COMMITTER_NAME="Demo User" GIT_COMMITTER_EMAIL="demo@example.com"
note() { printf "# %s\n" "$*" >> "$LOG"; }
cmd()  { printf "\$ %s\n" "$*" >> "$LOG"; eval "$*" >> "$LOG" 2>&1; }
main() {
  exec </dev/null
  [ $# -ge 2 ] || { echo "用法: $0 <仓库路径> <日志文件> [新提交] [旧提交]" >&2; exit 2; }
  REPO=$(cd "$1" && pwd) || exit 2
  LOG=$(cd "$(dirname "$2")" && pwd)/$(basename "$2"); : > "$LOG"
  NEW=${3:-a419e6d}; OLD=${4:-"v2.6.12-rc2^{commit}"}
  cd "$REPO"
  note "仓库 $REPO; 旧=$OLD 新=$NEW; 只读命令,不改仓库"
  cmd "git --version"
  cmd "git rev-parse --short=7 $NEW"
  cmd "git rev-parse --short=7 $NEW^"
  cmd "git rev-parse --short=7 '$OLD'"
  PATHS="drivers drivers/net drivers/net/e1000 drivers/net/e1000/e1000_main.c kernel"
  for C in "$OLD" "$NEW"; do
    note "===== 提交 $C: 各层对象名(短 7 位 / 完整) ====="
    cmd "git rev-parse --short=7 '$C^{tree}'"
    cmd "git rev-parse '$C^{tree}'"
    for P in $PATHS; do
      cmd "git rev-parse --short=7 '$C:$P'"
      cmd "git rev-parse '$C:$P'"
    done
  done
  note "===== $NEW 里四个目录各有多少项 ====="
  cmd "git ls-tree '$NEW^{tree}' | wc -l"
  for P in drivers drivers/net drivers/net/e1000 kernel; do cmd "git ls-tree '$NEW:$P' | wc -l"; done
  note "===== $NEW 新对象的大小(字节) ====="
  cmd "git cat-file -s '$NEW^{tree}'"
  for P in drivers drivers/net drivers/net/e1000 drivers/net/e1000/e1000_main.c; do cmd "git cat-file -s '$NEW:$P'"; done
  note "===== 两个提交之间哪些路径不同 ====="
  cmd "git diff-tree -r --name-status '$OLD' $NEW"
  note "每个目录一行: <路径>TAB<tree 完整名>(根目录写作 (root));两边按路径合并比较"
  dirs() { { printf '(root)\t%s\n' "$(git rev-parse "$1^{tree}")"; git ls-tree -r -t -d "$1" | awk -F'\t' '{split($1,a," "); print $2 "\t" a[3]}'; } | sort; }
  dirs "$OLD" > "$SCRATCH_A"; dirs "$NEW" > "$SCRATCH_B"
  cmd "wc -l < $SCRATCH_A"
  cmd "wc -l < $SCRATCH_B"
  cmd "awk -F'\t' 'NR==FNR{a[\$1]=\$2; next} {if(!(\$1 in a)) print \"only-in-new\", \$1; else if(a[\$1]!=\$2) print \$1, substr(a[\$1],1,7), \"->\", substr(\$2,1,7)}' $SCRATCH_A $SCRATCH_B | sort"
  cmd "awk -F'\t' 'NR==FNR{a[\$1]=\$2; next} {if(\$1 in a && a[\$1]==\$2) same++; else if(\$1 in a) diff++; else only++} END{print \"identical:\", same+0; print \"differ:\", diff+0; print \"only in new:\", only+0}' $SCRATCH_A $SCRATCH_B"
  rm -f "$SCRATCH_A" "$SCRATCH_B"
}
SCRATCH_A=$(mktemp /home/lima.guest/lab/supp/dirsA.XXXXXX 2>/dev/null || mktemp)
SCRATCH_B=$(mktemp /home/lima.guest/lab/supp/dirsB.XXXXXX 2>/dev/null || mktemp)
main "$@"
