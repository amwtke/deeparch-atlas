#!/bin/bash
# 任务6: 写 env.sh / gdbrun.sh, 并用 gdb batch 冒烟测试 git add
run() { echo "\$ $*"; eval "$@" 2>&1; echo "# exit=$?"; }
L=/home/lima.guest/lab/deep
echo "# 写 tools/env.sh"
mkdir -p $L/tools
cat > $L/tools/env.sh <<'EOT'
# 用法: source env.sh  (给调试版 git 配置干净的环境, 不读任何全局配置)
export GIT_AUTHOR_NAME=lab GIT_AUTHOR_EMAIL=lab@example.invalid
export GIT_COMMITTER_NAME=lab GIT_COMMITTER_EMAIL=lab@example.invalid
mkdir -p /home/lima.guest/lab/deep/emptyhome
export HOME=/home/lima.guest/lab/deep/emptyhome
export GIT_CONFIG_NOSYSTEM=1
export PATH=/home/lima.guest/lab/deep/inst/bin:$PATH
EOT
echo "# 写 tools/gdbrun.sh"
cat > $L/tools/gdbrun.sh <<'EOT'
#!/bin/bash
# 用法: gdbrun.sh <gdb-command-file> -- git <args>
# 用调试版 git 在 gdb batch 模式下运行, 环境与 env.sh 相同, gdb 输出打印到 stdout
CMDS="$1"; shift
[ "$1" = "--" ] && shift
[ "$1" = "git" ] && shift
. /home/lima.guest/lab/deep/tools/env.sh
# 保证 gdb 不读用户配置里的东西, 不分页, 不开 debuginfod
GDB=/home/lima.guest/lab/deep/gdb16/bin/gdb   # apt 的 gdb 17.1 在本 VM 上 run 失败(SVE/SSVE), 改用自编 gdb 16.3
exec $GDB -nx -batch -iex 'set pagination off' \
  -iex 'set confirm off' -iex 'set print frame-arguments scalars' \
  -x "$CMDS" --args /home/lima.guest/lab/deep/inst/bin/git "$@" 2>&1
EOT
chmod +x $L/tools/gdbrun.sh
run "cat $L/tools/env.sh"
run "cat $L/tools/gdbrun.sh"
echo "# 准备 smoke 目录 (identity 只经环境变量)"
run "rm -rf $L/smoke $L/emptyhome; mkdir -p $L/smoke $L/emptyhome"
. $L/tools/env.sh
cd $L/smoke
run "git --version; which git"
run "git init -q -b main"
run "echo hello > a.txt; ls"
cat > $L/tools/smoke.gdb <<'EOT'
set breakpoint pending on
break cmd_add
commands
  silent
  printf "=== STOP cmd_add\n"
  bt 12
  continue
end
break write_loose_object
commands
  silent
  printf "=== STOP write_loose_object\n"
  bt 12
  continue
end
break odb_write_object_ext
commands
  silent
  printf "=== STOP odb_write_object_ext\n"
  bt 12
  continue
end
run
EOT
run "cat $L/tools/smoke.gdb"
run "$L/tools/gdbrun.sh $L/tools/smoke.gdb -- git add a.txt"
run "git status --short"
run "git ls-files -s"
run "find .git/objects -type f"
