# 例一共用函数 (在虚拟机里 source)。目录布局: $E/S0 S1 S2 = 模板; $E/runs/<名字> = 每次跟踪用的新副本
. /home/lima.guest/lab/deep/tools/base.sh
E=/home/lima.guest/lab/deep/ex1
IDX=python3\ $E/idxdump.py
run() { echo "\$ $*"; eval "$@" 2>&1; echo "# exit=$?"; }
# fresh <名字> <模板>: 从模板 cp -a 一个新副本, 改好 origin 地址, 刷新 stat (不让 cp 造成的 ctime/ino 差异污染跟踪), 然后 cd 到 work
fresh() {
  rm -rf "$E/runs/$1"; mkdir -p "$E/runs"
  cp -a "$E/$2" "$E/runs/$1"
  git -C "$E/runs/$1/work" remote set-url origin "$E/runs/$1/remote.git"
  sleep 1
  git -C "$E/runs/$1/work" update-index -q --refresh
  cd "$E/runs/$1/work" || return 1
}
# 把仓库里除 hooks 样例外的所有文件和大小列出来 (不含时间)
files() { (cd "$1" && find . -type f -not -path './hooks/*' -printf '%p %s\n' | sort); }
# 列出松散对象: 名字 类型 内容大小 磁盘大小
loose() { (cd "$1" && for f in $(find objects -type f -path 'objects/??/*' | sort); do o=$(echo $f | sed 's|objects/\(..\)/|\1|'); printf '%s %s content=%s disk=%s\n' $o $(git --git-dir=. cat-file -t $o) $(git --git-dir=. cat-file -s $o) $(stat -c %s $f); done); }
