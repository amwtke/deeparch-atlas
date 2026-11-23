#!/bin/bash
# 用法: 02-why-copy-small.sh <空的工作目录> <日志目录>
set -u
[ $# -eq 2 ] || { echo "用法: $0 <空的工作目录> <日志目录>" >&2; exit 2; }
WORK=$(cd "$1" && pwd) || exit 2
mkdir -p "$2"; LOGDIR=$(cd "$2" && pwd)
[ -z "$(ls -A "$WORK")" ] || { echo "工作目录不是空的: $WORK" >&2; exit 2; }
export LC_ALL=C TZ=Asia/Shanghai
cd "$WORK"

note() { printf '# %s\n' "$*" >> "$LOG"; }
cmd()  { printf '$ %s\n' "$*" >> "$LOG"; eval "$*" >> "$LOG" 2>&1; }

README_TXT='# demo
A tiny repo for looking inside Git.
'
MAIN_V1='#include <stdio.h>

int main(void) {
    printf("hello\n");
    return 0;
}
'
MAIN_V2='#include <stdio.h>

int main(void) {
    printf("hello, git\n");
    return 0;
}
'
UTIL_TXT='int add(int a, int b) {
    return a + b;
}
'
# 注意: 上面单引号里的 \n 是两个字符(反斜杠和 n),要原样写进 C 源码,所以用 printf '%s' 而不是 echo -e
wr() { mkdir -p "$(dirname "$1")"; printf '%s' "$2" > "$1"; }

export SVN_CONFIG_DIR="$WORK/.svnconf"; mkdir -p "$SVN_CONFIG_DIR"
S='svn --non-interactive'
U=svn://127.0.0.1:3691
MAIN_V3='#include <stdio.h>

int main(void) {
    printf("hello, svn\n");
    return 0;
}
'
PIDF="$WORK/svnserve.pid"
trap '[ -f "$PIDF" ] && kill "$(cat "$PIDF")" 2>/dev/null' EXIT

LOG="$LOGDIR/W3a-svn-small.log"; : > "$LOG"

note "工具版本"
cmd "svn --version --quiet"
cmd "svnserve --version | head -1"

note "步骤 1: 建仓库 repo1,允许匿名写,启动 svnserve(只监听 127.0.0.1:3691)"
cmd "svnadmin create repo1"
note "脚本把 repo1/conf/svnserve.conf 里注释掉的 anon-access 那一行改成 anon-access = write;下面是该文件里不是注释的行"
sed -i 's/^# anon-access = read$/anon-access = write/' repo1/conf/svnserve.conf
cmd "grep -vE '^(#|\$)' repo1/conf/svnserve.conf"
cmd "svnserve -d -r '$WORK' --listen-host 127.0.0.1 --listen-port 3691 --pid-file '$PIDF'"
for i in 1 2 3 4 5 6 7 8 9 10; do [ -s "$PIDF" ] && break; sleep 0.5; done

note "步骤 2: 工作副本 A: 建 trunk 和 branches,README.md 和 src/main.c(第一版)放进 trunk,提交"
cmd "$S checkout $U/repo1 A"
cmd "mkdir A/trunk A/branches A/trunk/src"
wr A/trunk/README.md "$README_TXT"
wr A/trunk/src/main.c "$MAIN_V1"
cmd "$S add --depth empty A/trunk A/branches A/trunk/src"
cmd "$S add A/trunk/README.md A/trunk/src/main.c"
cmd "cd A && $S commit -m 'first commit'; cd .."

note "步骤 3: 工作副本 B 取出 trunk"
cmd "$S checkout $U/repo1/trunk B"
cmd "$S info --show-item revision B"

note "步骤 4: 在 A 里把 src/main.c 改成第二版,提交"
wr A/trunk/src/main.c "$MAIN_V2"
cmd "cd A && $S commit -m 'second commit'; cd .."

note "步骤 5: B 还停在旧版本,改 printf 那一行,然后提交"
wr B/src/main.c "$MAIN_V3"
cmd "cd B && $S commit -m 'from B'; echo \"exit=\$?\"; cd .."
cmd "cd B && $S update --accept postpone; echo \"exit=\$?\"; cd .."
cmd "cd B && $S status; cd .."
cmd "cd B && cat src/main.c; cd .."
cmd "cd B && $S revert -R .; cd .."
cmd "cd B && $S update; cd .."

note "步骤 6: 在服务器上从 trunk 建分支"
cmd "$S copy $U/repo1/trunk $U/repo1/branches/feature -m 'create branch'"
cmd "$S log -v -r HEAD $U/repo1"
cmd "$S list -R $U/repo1"

note "步骤 7: 停掉服务器,再在 A 里做事"
cmd "kill \$(cat '$PIDF')"
for i in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do
  (exec 3<>/dev/tcp/127.0.0.1/3691) 2>/dev/null || break; sleep 0.5
done
cmd "(exec 3<>/dev/tcp/127.0.0.1/3691) 2>&1; echo \"exit=\$?\""
printf 'one more line\n' >> A/trunk/README.md
note "脚本给 A/trunk/README.md 追加了一行本地修改"
cmd "cd A && $S status; echo \"exit=\$?\"; cd .."
cmd "cd A && $S diff; echo \"exit=\$?\"; cd .."
cmd "cd A && $S log -l 3; echo \"exit=\$?\"; cd .."
cmd "cd A && $S commit -m 'offline commit'; echo \"exit=\$?\"; cd .."
cmd "cd A && $S update; echo \"exit=\$?\"; cd .."
cmd "cd A && $S copy ^/trunk ^/branches/offline -m x; echo \"exit=\$?\"; cd .."
cmd "cd A && $S revert -R .; cd .."

note "步骤 8: 两个互不相干的仓库,用 file:// 访问,不经过服务器"
cmd "svnadmin create repo2"
cmd "svnadmin create repo3"
cmd "$S checkout file://$WORK/repo2 C2"
cmd "$S checkout file://$WORK/repo3 C3"
printf 'written by alice\n' > C2/note.txt
printf 'written by bob\n' > C3/note.txt
cmd "$S add C2/note.txt"
cmd "cd C2 && $S commit -m 'alice note'; cd .."
cmd "$S add C3/note.txt"
cmd "cd C3 && $S commit -m 'bob note'; cd .."
cmd "$S cat -r1 file://$WORK/repo2/note.txt"
cmd "$S cat -r1 file://$WORK/repo3/note.txt"
