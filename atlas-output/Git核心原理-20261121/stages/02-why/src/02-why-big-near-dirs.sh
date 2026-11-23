#!/bin/bash
# 用法: 02-why-big-near-dirs.sh <仓库路径> <日志文件> [A=v2.6.12-rc2] [终点=v2.6.12]
# 只读: 找出 A 在通往终点的路上的第一个孩子 B(与 02-why-big-branch-switch.sh 同样的方法),列出 A、B 之间 tree 名不同的目录。
set -u
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null GIT_CONFIG_NOSYSTEM=1
export LC_ALL=C TZ=Asia/Shanghai
export GIT_AUTHOR_NAME="Demo User" GIT_AUTHOR_EMAIL="demo@example.com"
export GIT_COMMITTER_NAME="Demo User" GIT_COMMITTER_EMAIL="demo@example.com"
note() { printf "# %s\n" "$*" >> "$LOG"; }
cmd()  { printf "\$ %s\n" "$*" >> "$LOG"; eval "$*" >> "$LOG" 2>&1; }
main() {
  exec </dev/null
  [ $# -ge 2 ] || { echo "用法: $0 <仓库路径> <日志文件> [A] [终点]" >&2; exit 2; }
  REPO=$(cd "$1" && pwd) || exit 2
  LOG=$(cd "$(dirname "$2")" && pwd)/$(basename "$2"); : > "$LOG"
  A=${3:-v2.6.12-rc2}; FAR=${4:-v2.6.12}
  SA=$(mktemp); SB=$(mktemp)
  cd "$REPO"
  note "仓库 $REPO; A=$A, 终点=$FAR; 只读命令,不改仓库"
  note "===== 找 A 在通往 $FAR 的路上的第一个孩子 ====="
  cmd "git rev-list --reverse --ancestry-path $A..$FAR | head -1"
  B=$(git rev-list --reverse --ancestry-path "$A..$FAR" | head -1)
  cmd "git log -1 --format='%h %s' $B"
  cmd "git rev-list --count $A..$B"
  cmd "git diff-tree -r --name-status $A $B"
  note "每个目录一行 <路径>TAB<tree 完整名>,根目录写作 (root);按路径合并比较,输出 路径 A的名字 B的名字(7 位)"
  dirs() { { printf '(root)\t%s\n' "$(git rev-parse "$1^{tree}")"; git ls-tree -r -t -d "$1" | awk -F'\t' '{split($1,a," "); print $2 "\t" a[3]}'; } | sort; }
  dirs "$A" > "$SA"; dirs "$B" > "$SB"
  cmd "wc -l < \$SA   # A 的目录数(含根)"
  cmd "wc -l < \$SB   # B 的目录数(含根)"
  cmd "awk -F'\t' 'NR==FNR{a[\$1]=\$2; next} {if(!(\$1 in a)) print \"only-in-B\", \$1; else if(a[\$1]!=\$2) print \$1, substr(a[\$1],1,7), substr(\$2,1,7)}' \$SA \$SB | sort"
  cmd "awk -F'\t' 'NR==FNR{a[\$1]=\$2; next} {t++; if(\$1 in a && a[\$1]==\$2) same++; else if(\$1 in a) diff++; else only++} END{print \"differ:\", diff+0; print \"identical:\", same+0; print \"only in B:\", only+0; print \"total (directories in B):\", t}' \$SA \$SB"
  rm -f "$SA" "$SB"
}
main "$@"
