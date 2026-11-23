# ex2 共用函数。用法(VM 内): . /home/lima.guest/lab/deep/ex2/scripts/05-deep-ex2-lib.sh
. /home/lima.guest/lab/deep/tools/base.sh        # 环境(env.sh)+ 共享仓库构建函数
EX=/home/lima.guest/lab/deep/ex2
PRISTINE=$EX/pristine          # 场景:main=B, feature=C, 站在 main
PRISTINE_LIB=$EX/pristine-lib  # 补充场景:两边都有一个完全相同的 lib/ 目录
GDB=/home/lima.guest/lab/deep/tools/gdbrun.sh
G=/home/lima.guest/lab/deep/inst/bin/git

say() { printf '# %s\n' "$*"; }
# r '<命令>': 先打印 "$ 命令", 再执行(用 eval, 可以带管道), 然后打印退出码
r() { printf '$ %s\n' "$1"; eval "$1"; local rc=$?; printf '# exit=%d\n' "$rc"; return 0; }
# q '<命令>': 同 r, 但不打印退出码
q() { printf '$ %s\n' "$1"; eval "$1"; return 0; }

# fresh <名字> [原版目录]: 从原版 cp -a 一份全新副本并 cd 进去
fresh() {
  rm -rf "$EX/work/$1"; mkdir -p "$EX/work"
  cp -a "${2:-$PRISTINE}" "$EX/work/$1"; cd "$EX/work/$1" || return 1
  # cp -a 会改变 inode/ctime, 让 index 里的统计信息全部失效; 先刷新一次, 使场景是"稳定的干净工作区"
  git update-index -q --refresh
}

# 对象个数(松散对象文件数 + 包文件数)
objcount() { printf '# objects: loose=%s packs=%s\n' "$(find .git/objects -type f ! -path '*/pack/*' ! -path '*/info/*' | wc -l)" "$(find .git/objects/pack -type f -name '*.pack' | wc -l)"; }

# snap <标签>: 一份"前/后"记录
snap() {
  say "==== $1 ===="
  q 'cat .git/HEAD'
  q 'git ls-files -s'
  q 'find . -path ./.git -prune -o -print | sort'
  q 'git status --short --branch'
  objcount
  q 'ls .git | tr "\n" " "; echo'
}
# 记下 .git 里除对象外所有文件的校验和,供前后比较(不输出)
sig_save() { find .git -type f ! -path '.git/objects/*' | sort | xargs sha1sum > "$1"; }
sig_cmp() { # sig_cmp <前> <后>: 只打印哪些文件变了/新增/消失
  say "对比 .git 下(对象除外)文件校验和: $1 -> $2"
  diff <(awk '{print $2, $1}' "$1" | sort) <(awk '{print $2, $1}' "$2" | sort) | awk '/^[<>]/{print $2}' | sort -u | sed 's/^/# 变化: /'
  [ -z "$(diff "$1" "$2")" ] && say "无任何变化"
}

# 打印 .git/logs 下各 reflog 的行数 / 引用文件
show_refs() { q 'for f in $(find .git/refs -type f | sort); do echo "$f: $(cat $f)"; done'; }
show_logs_n() { q 'for f in $(find .git/logs -type f | sort); do echo "$f: $(wc -l < $f) 行"; done'; }
# trace_case <名字> <前置命令(可空)> <被跟踪的命令>: 一个完整的前/后记录
trace_case() {
  local name=$1 pre=$2 cmd=$3
  say "################ $name ################"
  fresh "plain-$name"
  [ -n "$pre" ] && { say "准备本地修改:"; r "$pre"; }
  snap "$name 之前"; show_refs; show_logs_n
  rm -rf /tmp/ex2-before; mkdir /tmp/ex2-before; tar -C .git --exclude=./objects -cf - . | tar -C /tmp/ex2-before -xf -
  say "---- 执行被跟踪的命令 ----"
  r "$cmd"
  snap "$name 之后"; show_refs; show_logs_n
  say "---- .git 里除对象库以外, 命令前后哪些文件变了(diff -rq) ----"
  q "diff -rq /tmp/ex2-before .git --exclude=objects"
  say "---- reflog 新增的行(diff, > 表示新增) ----"
  q "diff -r /tmp/ex2-before/logs .git/logs | grep '^[<>]' | sed 's/^/  /'"
  rm -rf /tmp/ex2-before
}
