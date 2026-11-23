# Git 对照实验用的 Subversion 示例仓库构造函数。用法(在虚拟机里): source /home/lima.guest/lab/cmp/tools/svnbase.sh
# 文件内容、提交说明、改动顺序与 Git 一侧的 base.sh 逐字节相同。
# 日期无法像 Git 那样固定: svn:date 由服务器(或 file:// 时由客户端)在提交时打上,每次运行都不同,这里不伪造。
# 访问方式: 环境变量 SVN_MODE=svn(默认, 客户端经 svn://127.0.0.1:<端口>/ 访问 svnserve 守护进程,客户端与服务器是两个进程)
#           或 SVN_MODE=file(file:// , 客户端进程自己读写仓库目录)。SVN_MODE=file 时 svn_mk_server 不启动 svnserve。
# 目录约定: <dir>/repo 仓库,<dir>/wc 工作副本(trunk 的检出),<dir>/svnserve.pid, <dir>/port
. /home/lima.guest/lab/cmp/tools/svnenv.sh

SVN_UUID=5a9b1c2d-0000-4000-8000-0000000c0de1   # 固定的仓库 UUID,两次运行可比较

# svn_url [路径]: 当前仓库的 URL(svn://127.0.0.1:<端口>/路径 或 file://<dir>/repo/路径)。依赖 svn_mk_server 设置的 SVN_LAB_DIR
svn_url() {
  if [ "${SVN_MODE:-svn}" = file ]; then echo "file://$SVN_LAB_DIR/repo${1:+/$1}"
  else echo "svn://127.0.0.1:$(cat "$SVN_LAB_DIR/port")${1:+/$1}"; fi
}

# svn_stop_server <dir>: 停掉 <dir>/svnserve.pid 对应的 svnserve(没有则什么也不做)
svn_stop_server() {
  local d; d=$(realpath -m "$1")
  if [ -f "$d/svnserve.pid" ]; then
    kill "$(cat "$d/svnserve.pid")" 2>/dev/null
    for _ in 1 2 3 4 5 6 7 8 9 10; do kill -0 "$(cat "$d/svnserve.pid")" 2>/dev/null || break; sleep 0.2; done
    rm -f "$d/svnserve.pid"
  fi
}

# svn_mk_server <dir> [端口,默认 3690]: 删掉 <dir> 重建;<dir>/repo = 新仓库(默认后端,固定 UUID);
#   svnserve.conf: anon-access=read, auth-access=write, 密码文件里只有 lab / labpw(假密码)。
#   客户端带 --username lab --password labpw 提交,所以作者记为 lab。
#   SVN_MODE=svn 时启动 svnserve -d (只监听 127.0.0.1) 并把 pid 写到 <dir>/svnserve.pid。设置全局 SVN_LAB_DIR=<dir>。
svn_mk_server() {
  local d port=${2:-3690}
  d=$(realpath -m "$1")
  svn_stop_server "$d"
  rm -rf "$d"; mkdir -p "$d"
  svnadmin create "$d/repo" || return 1
  svnadmin setuuid "$d/repo" $SVN_UUID
  cat > "$d/repo/conf/svnserve.conf" <<EOC
[general]
anon-access = read
auth-access = write
password-db = passwd
realm = lab
EOC
  printf '[users]\nlab = labpw\n' > "$d/repo/conf/passwd"
  echo "$port" > "$d/port"
  export SVN_LAB_DIR=$d
  if [ "${SVN_MODE:-svn}" != file ]; then
    svnserve -d -r "$d/repo" --listen-host 127.0.0.1 --listen-port "$port" --pid-file "$d/svnserve.pid" || return 1
    for _ in $(seq 1 50); do
      (exec 3<>/dev/tcp/127.0.0.1/$port) 2>/dev/null && break; sleep 0.1
    done
  fi
}

# svn_mk_A <dir>: (先 svn_mk_server <dir>) r1 建 trunk branches tags; 检出 trunk 到 <dir>/wc; 提交 A 为下一个版本(r2)。结束时站在 wc 里
svn_mk_A() {
  local d; d=$(realpath -m "$1"); export SVN_LAB_DIR=$d
  svn mkdir -q -m 'layout: trunk branches tags' "$(svn_url trunk)" "$(svn_url branches)" "$(svn_url tags)" >/dev/null || return 1
  svn checkout -q "$(svn_url trunk)" "$d/wc" || return 1
  cd "$d/wc" || return 1
  mkdir src
  printf '# demo\n\nA small project used in the examples.\n' > README.md
  printf '#include <stdio.h>\n#include "util.h"\n\nint main(void)\n{\n    printf("%%d\\n", add(1, 2));\n    return 0;\n}\n' > src/main.c
  printf '#include "util.h"\n\nint add(int a, int b)\n{\n    return a + b;\n}\n' > src/util.c
  printf 'int add(int a, int b);\n' > src/util.h
  svn add -q README.md src
  svn commit -q -m 'A: first commit'
}

# svn_write_guide: 在工作副本里写出 docs/guide.md(只写文件,不 svn add)
svn_write_guide() {
  mkdir -p docs
  printf '# Guide\n\n1. Build with make.\n2. Run ./demo.\n' > docs/guide.md
}

# svn_mk_B: 在 wc(trunk)里提交 B: 新增 docs/guide.md(svn add + commit, 说明 'B: add guide')。需要站在 wc 里(svn_mk_A 结束时就是)
svn_mk_B() {
  svn_write_guide
  svn add -q docs
  svn commit -q -m 'B: add guide'
}

# svn_branch <名字> <说明>: 服务器端复制 ^/trunk -> ^/branches/<名字>(URL 到 URL,不动工作副本,不切换)。复制的是 trunk 的 HEAD
svn_branch() {
  svn copy -q -m "$2" "$(svn_url trunk)" "$(svn_url branches/$1)"
}

# svn_mk_C_on_feature: svn_branch feature 'branch feature';工作副本切到 feature;做与 Git 的 C 相同的改动(改 main.c 的 printf 行、新增 src/net/socket.c、删 docs/guide.md);提交 'C: feature work'
svn_mk_C_on_feature() {
  svn_branch feature 'branch feature' || return 1
  svn switch -q "$(svn_url branches/feature)"
  sed -i 's|printf("%d\\n", add(1, 2));|printf("sum=%d\\n", add(1, 2));|' src/main.c
  mkdir -p src/net
  printf 'int open_socket(void)\n{\n    return -1;\n}\n' > src/net/socket.c
  svn rm -q docs/guide.md
  svn add -q src/net
  svn commit -q -m 'C: feature work'
}

# svn_mk_diverged: 从 B 做出分叉。trunk: B - M1 - M2 ; topic: B - T1 - T2 (顺序与 Git 的 mk_diverged 相同: 先 T1 T2 再 M1 M2)。结束时 wc 在 trunk 上且已 update
#   M1 改 README.md(末尾加一行)  M2 改 src/main.c 末尾(return 前加一行)  T1 改 src/main.c 开头(加 include)  T2 新增 src/extra.c
svn_mk_diverged() {
  svn_branch topic 'branch topic' || return 1
  svn switch -q "$(svn_url branches/topic)"
  sed -i 's|#include <stdio.h>|#include <stdio.h>\n#include <stdlib.h>|' src/main.c
  svn commit -q -m 'T1: include stdlib'
  printf 'int extra(void)\n{\n    return 42;\n}\n' > src/extra.c
  svn add -q src/extra.c; svn commit -q -m 'T2: add extra'
  svn switch -q "$(svn_url trunk)"
  printf '\nSee docs/guide.md.\n' >> README.md
  svn commit -q -m 'M1: readme points to guide'
  sed -i 's|    return 0;|    puts("done");\n    return 0;|' src/main.c
  svn commit -q -m 'M2: print done'
  svn update -q
}

# svn_mk_conflict: 在 svn_mk_diverged 之后,两边各改 README.md 第一行(T3 在 topic, M3 在 trunk)。结束时 wc 在 trunk 上且已 update
svn_mk_conflict() {
  svn switch -q "$(svn_url branches/topic)"
  sed -i '1s|.*|# demo (topic)|' README.md
  svn commit -q -m 'T3: title on topic'
  svn switch -q "$(svn_url trunk)"
  sed -i '1s|.*|# demo (main)|' README.md
  svn commit -q -m 'M3: title on main'
  svn update -q
}

# _big_files <n>: 在当前目录生成 n 个小文件,放在每 50 个一组的目录 d000, d001, ... 里,内容固定: "file <i>\nline two of file <i>\n"
_big_files() {
  local i dd
  for ((i=0; i<$1; i++)); do
    dd=$(printf 'd%03d' $((i/50))); mkdir -p "$dd"
    printf 'file %d\nline two of file %d\n' $i $i > "$dd/f$(printf %05d $i).txt"
  done
}

# mk_big_git <dir> <n>: 新建 git 仓库(分支 main),n 个小文件,一次提交 'big: n files'(时间固定 2026-11-22 10:00:00 +0800,身份 lab)。用深度实验的 git 和 env.sh(在子 shell 里,不影响当前环境)。结束时站在 <dir>
mk_big_git() {
  local d; d=$(realpath -m "$1")
  rm -rf "$d"; mkdir -p "$d"; cd "$d" || return 1
  (
    . /home/lima.guest/lab/deep/tools/env.sh
    git init -q -b main
    _big_files "$2"
    git add -A
    GIT_AUTHOR_DATE=2026-11-22T10:00:00+08:00 GIT_COMMITTER_DATE=2026-11-22T10:00:00+08:00 git commit -q -m "big: $2 files"
  )
}

# mk_big_svn <dir> <n>: 在 <dir> 里 svn_mk_server(端口取环境变量 SVN_PORT,默认 3690;SVN_MODE 同上),r1 = trunk/branches/tags,检出 trunk 到 <dir>/wc,n 个小文件(同 mk_big_git),一次提交 'big: n files' 为 r2。结束时站在 <dir>/wc
mk_big_svn() {
  svn_mk_server "$1" "${SVN_PORT:-3690}" || return 1
  local d; d=$(realpath -m "$1")
  svn mkdir -q -m 'layout: trunk branches tags' "$(svn_url trunk)" "$(svn_url branches)" "$(svn_url tags)" >/dev/null || return 1
  svn checkout -q "$(svn_url trunk)" "$d/wc" || return 1
  cd "$d/wc" || return 1
  _big_files "$2"
  svn add -q d*
  svn commit -q -m "big: $2 files"
}
