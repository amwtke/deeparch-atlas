# Subversion 实验环境。用法(在虚拟机里): source /home/lima.guest/lab/cmp/tools/svnenv.sh
# 作用:
#   - HOME 指向空目录,svn 的配置目录(--config-dir)也指向一个全新的空目录,不读任何用户配置。
#     (svn 第一次运行会往配置目录里写出全部被注释掉的默认模板 README.txt/config/servers,没有生效的设置。)
#   - 语言固定英文: LC_ALL=C.UTF-8, LANGUAGE=C
#   - 每次 svn 调用: --non-interactive --no-auth-cache --username lab --password labpw
#     (labpw 是 svnserve 密码文件里 lab 的假密码;file:// 访问时密码被忽略。永远不会用 Unix 账号的真实姓名。)
#   - SVN_EDITOR=false: 万一漏写 -m,svn 直接失败而不是打开编辑器。
# 三种用法:
#   1. shell 函数 svn(): 在当前 shell 里直接敲 svn ...,自动带上上面的选项。(子 shell 和 bash -c 里同样有效,但 xargs/strace/timeout 看不到函数)
#   2. 变量 SVN_OPTS: 选项字符串(里面没有空格的路径),如 strace -f ... /usr/bin/svn $SVN_OPTS log ...
#   3. 可执行脚本 $SVN_LAB_TOOLS/svn-lab: 等价于带选项的 /usr/bin/svn,可被 strace、xargs、timeout 调用。
#   svnadmin / svnserve / sqlite3 不读用户配置,直接用。
export SVN_LAB_TOOLS=/home/lima.guest/lab/cmp/tools
export HOME=$SVN_LAB_TOOLS/emptyhome
export SVN_CONFIG_DIR=$HOME/svnconfig
mkdir -p "$SVN_CONFIG_DIR"
export LC_ALL=C.UTF-8 LANGUAGE=C
export SVN_EDITOR=false
unset SVN_PASSWORD SVN_SSH EDITOR VISUAL
export SVN_LAB_USER=lab SVN_LAB_PASS=labpw
export SVN_OPTS="--config-dir $SVN_CONFIG_DIR --non-interactive --no-auth-cache --username $SVN_LAB_USER --password $SVN_LAB_PASS"
svn() { command /usr/bin/svn $SVN_OPTS "$@"; }
if [ ! -x "$SVN_LAB_TOOLS/svn-lab" ]; then
  cat > "$SVN_LAB_TOOLS/svn-lab" <<'EOS'
#!/bin/bash
# svn with the lab options (see svnenv.sh)
export HOME=/home/lima.guest/lab/cmp/tools/emptyhome LC_ALL=C.UTF-8 LANGUAGE=C SVN_EDITOR=false
exec /usr/bin/svn --config-dir "$HOME/svnconfig" --non-interactive --no-auth-cache --username lab --password labpw "$@"
EOS
  chmod +x "$SVN_LAB_TOOLS/svn-lab"
fi
