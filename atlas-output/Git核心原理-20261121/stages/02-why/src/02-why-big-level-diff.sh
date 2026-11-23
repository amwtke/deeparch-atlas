#!/bin/bash
# 用法: 02-why-big-level-diff.sh <仓库路径> <日志目录>
# 只读: 逐层比较 OLD 和 NEW 沿着改动文件那条路径上的树列表,每层有几项不同
set -u
[ $# -eq 2 ] || { echo "用法: $0 <仓库路径> <日志目录>" >&2; exit 2; }
REPO=$(cd "$1" && pwd) || exit 2
mkdir -p "$2"; LOGDIR=$(cd "$2" && pwd)
git -C "$REPO" rev-parse --git-dir >/dev/null 2>&1 || { echo "不是 git 仓库: $REPO" >&2; exit 2; }

export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null GIT_CONFIG_NOSYSTEM=1
export LC_ALL=C TZ=Asia/Shanghai
export GIT_AUTHOR_NAME="Demo User" GIT_AUTHOR_EMAIL="demo@example.com"
export GIT_COMMITTER_NAME="Demo User" GIT_COMMITTER_EMAIL="demo@example.com"
export GIT_OPTIONAL_LOCKS=0   # 只读: 连 git status 也不许顺手刷新索引文件

# 脚本是从标准输入读进来的,所以所有子进程都不能读标准输入
note() { printf '# %s\n' "$*" >> "$LOG"; }
cmd()  { printf '$ %s\n' "$*" >> "$LOG"; eval "$*" >> "$LOG" 2>&1 < /dev/null; }

S=/home/lima.guest/lab/supp
OLDC='v2.6.12-rc2^{commit}'; NEWC=a419e6d
# 按文件名配对: 两边都有且整行相同=相同; 两边都有但整行不同=不同; 只在一边=只一边
AWKP='FNR==NR{o[$2]=$0;next}{n[$2]=$0} END{for(k in o){if(k in n){if(o[k]==n[k])s++;else d++}else x++} for(k in n) if(!(k in o)) x++; print "identical=" s+0 " differ=" d+0 " one_side=" x+0}'
AWKT='{split($1,a,"=");split($2,b,"=");i+=a[2];d+=b[2]} END{print "identical_total=" i " differing_total=" d}'

main() {
  exec </dev/null
  mkdir -p "$S"; cd "$REPO" || exit 3
  LOG="$LOGDIR/W5b3-level-diff-2005.log"; : > "$LOG"
  rm -f $S/lvl-old.txt $S/lvl-new.txt $S/lvl-sum.txt

  note "===== 0. 起点 ====="
  cmd "git --version"
  cmd "git rev-parse --short=7 '$OLDC' $NEWC $NEWC^"
  cmd "git diff-tree -r --name-status '$OLDC' $NEWC"

  local lv o n
  for lv in "" drivers drivers/net drivers/net/e1000; do
    if [ -z "$lv" ]; then
      o="'v2.6.12-rc2^{tree}'"; n="'a419e6d^{tree}'"; note "===== 1. 层: 根目录 ====="
    else
      o="v2.6.12-rc2:$lv"; n="a419e6d:$lv"; note "===== 1. 层: $lv ====="
    fi
    cmd "git ls-tree $o | wc -l"
    cmd "git ls-tree $n | wc -l"
    cmd "git ls-tree $o > $S/lvl-old.txt; git ls-tree $n > $S/lvl-new.txt"
    cmd "diff $S/lvl-old.txt $S/lvl-new.txt; echo \"exit=\$?\""
    cmd "awk -F'\\t' '$AWKP' $S/lvl-old.txt $S/lvl-new.txt | tee -a $S/lvl-sum.txt"
    if [ -z "$lv" ]; then
      note "===== 2. 根目录 NEW 的完整列表 ====="
      cmd "git ls-tree 'a419e6d^{tree}'"
    fi
  done

  note "===== 3. 四层合计 ====="
  cmd "awk '$AWKT' $S/lvl-sum.txt"

  note "===== 4. 删临时文件、确认仓库没动 ====="
  cmd "rm -f $S/lvl-old.txt $S/lvl-new.txt $S/lvl-sum.txt; ls $S | wc -l"
  cmd "git -C $REPO status --short | wc -l"
  cmd "git -C $REPO rev-parse --abbrev-ref HEAD"
}
main
