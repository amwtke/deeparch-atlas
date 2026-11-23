#!/bin/bash
# 用法: 03-how-twoway-table.sh <空的工作目录> <日志目录>
# 手册 git-read-tree 的 "Two Tree Merge" 规则表(第 0~21 行): 每一行在一条路径 f.txt 上造出情形,
# 真跑 git read-tree -m -u <H> <M>,对照手册写的结果
set -u
[ $# -eq 2 ] || { echo "用法: $0 <空的工作目录> <日志目录>" >&2; exit 2; }
WORK=$(cd "$1" && pwd) || exit 2
mkdir -p "$2"; LOGDIR=$(cd "$2" && pwd)
[ -z "$(ls -A "$WORK")" ] || { echo "工作目录不是空的: $WORK" >&2; exit 2; }
if git -C "$WORK" rev-parse --git-dir >/dev/null 2>&1; then
  echo "工作目录在某个 git 仓库里,退出: $WORK" >&2; exit 2
fi

export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null GIT_CONFIG_NOSYSTEM=1
export LC_ALL=C TZ=Asia/Shanghai
export GIT_AUTHOR_NAME="Demo User" GIT_AUTHOR_EMAIL="demo@example.com"
export GIT_COMMITTER_NAME="Demo User" GIT_COMMITTER_EMAIL="demo@example.com"

# 脚本是从标准输入读进来的,所以所有子进程都不能读标准输入
note() { printf '# %s\n' "$*" >> "$LOG"; }
cmd()  { printf '$ %s\n' "$*" >> "$LOG"; eval "$*" >> "$LOG" 2>&1 < /dev/null; }

# 内容字母: H -> "H\n", M -> "M\n", I -> "I\n", S -> "S\n"(H 和 M 里相同的内容), W -> 脏的工作区文件, U -> 未跟踪文件
content() { case $1 in W) printf 'W-edited\n';; *) printf '%s\n' "$1";; esac; }
# 哈希 -> 字母
blob_label() {
  local h=$1 l
  [ -n "$h" ] || { echo none; return; }
  for l in H M I S W U; do
    [ "$(content $l | git hash-object --stdin)" = "$h" ] && { echo $l; return; }
  done
  echo "?$h"
}
idx_label() { blob_label "$(git ls-files -s f.txt | awk '{print $2}')"; }
wt_label()  { if [ -e f.txt ]; then blob_label "$(git hash-object f.txt)"; else echo none; fi; }
# mk <字母或-> : 用临时索引造一棵含 keep.txt(和 f.txt)的树,打印树哈希
mk() {
  (
    export GIT_INDEX_FILE="$PWD/.git/tmp-idx"; rm -f "$GIT_INDEX_FILE"
    kb=$(printf 'keep\n' | git hash-object -w --stdin)
    git update-index --add --cacheinfo 100644,$kb,keep.txt
    if [ "$1" != - ]; then
      fb=$(content "$1" | git hash-object -w --stdin)
      git update-index --add --cacheinfo 100644,$fb,f.txt
    fi
    git write-tree; rm -f "$GIT_INDEX_FILE"
  )
}

SUMMARY="$WORK/summary.txt"
# row <编号> <I> <H> <M> <工作区: none|clean|dirty|untracked|init> <期望: keep|useM|remove|fail|na> <手册写的> [备注]
row() {
  local id=$1 I=$2 H=$3 M=$4 WT=$5 kind=$6 says=$7 remark=${8:-}
  local d="$WORK/row$id"
  git init -q "$d"; cd "$d"
  local HT MT
  HT=$(mk $H); MT=$(mk $M)
  note "===== row $id: I=$I H=$H M=$M 工作区=$WT ${remark:+($remark)} ====="
  note "手册写的结果: $says"
  note "(字母含义: -=路径不存在, H/M/I/S 是内容 \"H\\n\"/\"M\\n\"/\"I\\n\"/\"S\\n\", W=脏的工作区内容; 每棵树里都另有 keep.txt)"
  cmd "git ls-tree -r $HT"
  cmd "git ls-tree -r $MT"
  # ---- 造索引和工作区 ----
  cmd "printf 'keep\n' > keep.txt"
  if [ "$I" != - ]; then
    cmd "printf '%s\n' '$(content $I | tr -d '\n')' > f.txt"
    cmd "git update-index --add keep.txt f.txt"
  else
    cmd "git update-index --add keep.txt"
  fi
  case $WT in
    dirty)     cmd "printf 'W-edited\n' > f.txt" ;;
    untracked) cmd "printf 'U\n' > f.txt" ;;
    init)      cmd "rm -f keep.txt .git/index"; note "初次检出: 索引整个是空的(.git/index 已删),工作区也没有文件" ;;
  esac
  note "--- 之前 ---"
  cmd 'git ls-files -s f.txt; echo "exit=$?"'
  cmd 'cat f.txt 2>&1; echo "exit=$?"'
  cmd 'git status --short'
  local ib wb ia wa rc
  ib=$(idx_label); wb=$(wt_label)
  cmd "git read-tree -m -u $HT $MT; echo \"exit=\$?\""
  rc=$(tail -1 "$LOG" | sed -n 's/^exit=//p')
  note "--- 之后 ---"
  cmd 'git ls-files -s f.txt; echo "exit=$?"'
  cmd 'cat f.txt 2>&1; echo "exit=$?"'
  cmd 'git status --short'
  ia=$(idx_label); wa=$(wt_label)
  local mm; mm=$(content $M | tr -d '\n'); [ $M = - ] && mm=none
  note "脚本核对: 索引里 f.txt 之前=$ib 之后=$ia; 工作区文件之前=$wb 之后=$wa; 退出码=$rc"
  local verdict
  case $kind in
    na)     verdict="n/a (does not happen)";;
    keep)   [ "$rc" = 0 ] && [ "$ia" = "$ib" ] && [ "$wa" = "$wb" ] && verdict=yes || verdict=NO;;
    useM)   [ "$rc" = 0 ] && [ "$ia" = "$M" ] && [ "$wa" = "$M" ] && verdict=yes || verdict=NO;;
    remove) [ "$rc" = 0 ] && [ "$ia" = none ] && verdict=yes || verdict=NO;;
    fail)   [ "$rc" != 0 ] && verdict=yes || verdict=NO;;
  esac
  [ $kind = fail ] && [ "$rc" != 0 ] && { [ "$ia" = "$ib" ] && [ "$wa" = "$wb" ] && verdict="yes (nothing changed)" || verdict="yes (but state CHANGED)"; }
  [ -n "$remark" ] && verdict="$verdict [$remark]"
  printf '%-5s | %-4s | %-4s | %-4s | %-9s | %-34s | idx=%s wt=%s exit=%s | %s\n' \
    "$id" "$I" "$H" "$M" "$WT" "$says" "$ia" "$wa" "$rc" "$verdict" >> "$SUMMARY"
  cd "$WORK"
}

main() {
exec </dev/null
LOG="$LOGDIR/H3d-twoway-table.log"; : > "$LOG"; : > "$SUMMARY"
note "每一行都在全新的空仓库里造情形; H 和 M 是用临时索引 + git write-tree 造的树(不是提交), 命令是 git read-tree -m -u <H树> <M树>"
note "手册原文见 H3d-manual-twoway.txt; 下面'手册写的结果'抄自那份文本的结果列"
note "dirty = 工作区文件内容和索引项不同(内容 W-edited); clean = 相同; 手册规则 4~21 行的 I 列在手册里写成'索引里有这条路径'"

row 0   -  -  -  none      na     "(does not happen)"
row 1   -  -  M  none      useM   "use M"
row 1u  -  -  M  untracked useM   "use M" "extra: 手册没区分, 工作区有同名未跟踪文件"
row 2   -  H  -  none      remove "remove path from index"
row 2u  -  H  -  untracked remove "remove path from index" "extra: 手册没区分, 工作区有同名未跟踪文件"
row 3a  -  S  S  none      keep   'use M if "initial checkout", keep index otherwise' "H==M, 索引里别的路径还在, 不是初次检出"
row 3au -  S  S  untracked keep   'use M if "initial checkout", keep index otherwise' "extra: H==M, 未跟踪同名文件"
row 3i  -  S  S  init      useM   'use M if "initial checkout", keep index otherwise' "H==M, 索引整个是空的 = 初次检出"
row 3b  -  H  M  none      fail   "fail" "H!=M"
row 3bu -  H  M  untracked fail   "fail" "extra: H!=M, 未跟踪同名文件"
row 4   I  -  -  clean     keep   "keep index"
row 5   I  -  -  dirty     keep   "keep index"
row 6   M  -  M  clean     keep   "keep index"
row 7   M  -  M  dirty     keep   "keep index"
row 8   I  -  M  clean     fail   "fail"
row 9   I  -  M  dirty     fail   "fail"
row 10  H  H  -  clean     remove "remove path from index"
row 11  H  H  -  dirty     fail   "fail"
row 12  I  H  -  clean     fail   "fail"
row 13  I  H  -  dirty     fail   "fail"
row 14  S  S  S  clean     keep   "keep index" "I==H==M; 手册没写 I 的条件"
row 14b I  S  S  clean     keep   "keep index" "H==M, I 是第三种内容; 手册没写 I 的条件"
row 15  S  S  S  dirty     keep   "keep index" "I==H==M; 手册没写 I 的条件"
row 15b I  S  S  dirty     keep   "keep index" "H==M, I 是第三种内容; 手册没写 I 的条件"
row 16  I  H  M  clean     fail   "fail"
row 17  I  H  M  dirty     fail   "fail"
row 18  M  H  M  clean     keep   "keep index"
row 19  M  H  M  dirty     keep   "keep index"
row 20  H  H  M  clean     useM   "use M"
row 21  H  H  M  dirty     fail   "fail"

cd "$WORK"
{
  echo "# ===== 汇总表(脚本生成) ====="
  printf '# %-5s | %-4s | %-4s | %-4s | %-9s | %-34s | %s | %s\n' row I H M "work tree" "manual says" "observed (index entry after, work-tree file after, exit code)" "agrees?"
  sed 's/^/# /' "$SUMMARY"
} >> "$LOG"
echo "log: $LOG"
}
main "$@"
