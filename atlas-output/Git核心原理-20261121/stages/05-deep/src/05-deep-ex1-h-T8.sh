#!/bin/bash
# T8: 连着 push 两次, 第二次的新提交把 src/util.c 改回 B 里的原样。用法: bash -s -- <plain|progress|trace> < 本脚本
#  plain    : 两次 push 的前后记录 (不跟踪)                      -> t8out/plain.log
#  progress : 同样两次 push, 但加 --progress 以便看 Writing objects 行 -> t8out/progress.log
#  trace    : 两次 push 都在 GIT_TRACE/GIT_TRACE_PACKET/strace 下, 并拆出 pack -> t8out/push{1,2}-trace.log pack{1,2}.log
W=$1
E=/home/lima.guest/lab/deep/ex1; . $E/lib.sh
O=$E/t8out; mkdir -p $O $E/raw
B=b945320
commit_n1() { printf '/* n1 */\n' >> src/util.c; git add src/util.c; commit_at 20 'N1: touch util'; }
commit_n2() { git show $B:src/util.c > src/util.c; git add src/util.c; commit_at 21 'N2: restore util'; }
prep() {   # 起点: 本地 main 和远端 main 都在 B (例一 push 完之后); 这一次 push 不跟踪
  fresh "$1" S2; R=$E/runs/$1/remote.git; git push -q origin main
}
idline() { echo "\$ git rev-parse $1 '$1^{tree}' $1:src $1:src/util.c   # 依次: 提交 / 根树 / src 树 / src/util.c 的 blob"; git rev-parse $1 "$1^{tree}" $1:src $1:src/util.c; }
before() {   # $1=第几次
  NEW=$(git rev-parse HEAD); RM=$(git --git-dir=$R rev-parse main)
  echo "##### 第 $1 次 push 之前"
  run "git log --oneline"
  idline HEAD; idline $B
  echo "# 远端当前 main = $RM ; 本地 HEAD = $NEW"
  echo "\$ git rev-list --objects $NEW ^$RM"
  git rev-list --objects $NEW ^$RM | tee $O/list$1.txt
  run "git --git-dir=$R count-objects -v"
  echo "\$ (cd remote.git; find objects -type f | sort)"
  (cd $R; find objects -type f | sort) | tee $O/rf.before$1
  echo "# 对 rev-list 列出的每个对象, 在远端执行 git cat-file -e <名字> (push 之前):"
  while read oid name; do if git --git-dir=$R cat-file -e $oid 2>/dev/null; then echo "$oid 远端已有  ($(git cat-file -t $oid) ${name:-})"; else echo "$oid 远端没有  ($(git cat-file -t $oid) ${name:-})"; fi; done < $O/list$1.txt
}
after() {
  echo "##### 第 $1 次 push 之后"
  run "git --git-dir=$R count-objects -v"
  echo "\$ (cd remote.git; find objects -type f | sort)"
  (cd $R; find objects -type f | sort) > $O/rf.after$1; cat $O/rf.after$1
  echo "\$ diff <push 前列表> <push 后列表>"; diff $O/rf.before$1 $O/rf.after$1; echo "# diff exit=$?"
  run "git --git-dir=$R rev-parse main"
  run "git --git-dir=$R count-objects | head -1"
}

case $W in
plain|progress)
  prep t8$W
  FL=""; [ $W = progress ] && FL="--progress"
  echo "# 目录 <RUN>=$E/runs/t8$W ; 起点: 本地 main 与远端 main 都在 B=$B"
  run "git --git-dir=$R count-objects -v; git count-objects -v"
  echo "# ---- 提交 N1"
  commit_n1; run "git log --oneline -1; git show --stat --format=%s HEAD"
  before 1
  echo "##### 第 1 次 push: git push $FL origin main  (stdout 与 stderr 合并)"
  run "git push $FL origin main"
  after 1
  echo "# ---- 提交 N2: src/util.c 改回 $B 里的原样"
  commit_n2; run "git log --oneline -3; git diff --stat HEAD~2 HEAD; cmp <(git show $B:src/util.c) src/util.c && echo 'util.c 与 B 里的逐字节相同'"
  before 2
  echo "##### 第 2 次 push: git push $FL origin main"
  run "git push $FL origin main"
  after 2
  ;;
trace)
  prep t8trace
  echo "# T8 trace: 目录 $R 起" > /dev/null
  commit_n1
  for k in 1 2; do
    [ $k = 2 ] && commit_n2
    NEW=$(git rev-parse HEAD); RM=$(git --git-dir=$R rev-parse main)
    git rev-list --objects $NEW ^$RM > $O/tlist$k.txt
    rm -rf $E/runs/remote_pre$k; cp -a $R $E/runs/remote_pre$k
    GIT_TRACE=1 GIT_TRACE_PACKET=1 strace -f -ttt -y -s 100000 -e trace=read,write,execve,file,desc,process -o $E/raw/t8_$k.raw git push origin main > $O/push$k.stdout 2> $O/push$k.stderr; echo $? > $O/push$k.exit
    sed -E 's/^([0-9]+) +[0-9]+\.[0-9]+ /\1 /' $E/raw/t8_$k.raw > $E/raw/t8_$k.nt   # 去掉 -ttt 的时间戳, record.py 与下面的 grep 用
    rm -rf $O/rec$k; python3 $E/record.py $E/raw/t8_$k.nt $O/rec$k > $O/rec$k.out 2>&1
    {
      echo "# 第 $k 次 push 的 trace。本地 HEAD=$NEW, 推之前远端 main=$RM"
      echo "# 命令: GIT_TRACE=1 GIT_TRACE_PACKET=1 strace -f -ttt -y -s 100000 -e trace=read,write,execve,file,desc,process git push origin main"
      echo "# push 退出码: $(cat $O/push$k.exit)"
      echo "# push 的 stdout:"; sed "s|$E/runs/t8trace|<RUN>|g" $O/push$k.stdout
      echo "# ---- GIT_TRACE / GIT_TRACE_PACKET (stderr 原文, <RUN> 替换路径; remote: 开头的行是接收端经 sideband 转发回来的 trace)"
      sed "s|$E/runs/t8trace|<RUN>|g" $O/push$k.stderr | cut -c1-330
      echo
      echo "# ---- 用 strace 录下的管道字节还原 (record.py)"
      sed "s|$E/runs/t8trace|<RUN>|g" $O/rec$k.out | cut -c1-330
      echo
      echo "# ---- 所有 execve (进程树, 参数)"
      grep -E 'execve\(' $E/raw/t8_$k.nt | grep -v ENOENT | sed -E "s|^([0-9]+) +execve\(\"([^\"]*)\", (\[[^]]*\]).*|\1 \3|; s|$E/runs/t8trace|<RUN>|g; s|/home/lima.guest/lab/deep/inst/libexec/git-core/||g" | cut -c1-250
      echo
      echo "# ---- strace 精简清单 (只留落到仓库路径的 openat/link/rename/unlink/mkdir、写入字节数、clone/execve; linkat/rename 行末尾 = 返回值, 失败会带错误名)"
      python3 $E/strace-reduce.py $E/raw/t8_$k.raw | sed "s|$E/runs/t8trace|<RUN>|g"
      echo
      echo "# ---- 对已有对象的 utime 类调用 (tmp_objdir 里 odb_freshen_object 对远端已有对象做 touch), 原始 strace 行:"
      grep -E 'utimensat|utimes\(|utime\(' $E/raw/t8_$k.nt | sed "s|$E/runs/t8trace|<RUN>|g" | cut -c1-260
    } > $O/push$k-trace.log 2>&1
    # ---- 包的内容
    {
      echo "# 第 $k 次 push 发出的包 (strace 从管道上还原, $O/rec$k/pack.bin)"
      run "ls -l $O/rec$k/pack.bin | awk '{print \$5, \"字节\"}'"
      run "xxd -l 12 $O/rec$k/pack.bin   # PACK + 版本 + 对象数"
      echo "# 喂给 git pack-objects 的 stdin 原文 (cat -A, \$ 表示换行):"; cat -A $O/rec$k/packobj.in
      echo "# pack-objects 的完整参数:"; grep -E 'execve\(' $E/raw/t8_$k.nt | grep '"pack-objects"' | sed -E 's|^[0-9]+ +execve\("[^"]*", (\[[^]]*\]).*|\1|; s|/home/lima.guest/lab/deep/inst/libexec/git-core/||'
      SC=$E/runs/t8scratch$k; rm -rf $SC; mkdir -p $SC; cd $SC; git init -q -b main .
      cp $O/rec$k/pack.bin x.pack
      echo "# 先直接 index-pack (不带 --fix-thin):"
      run "git index-pack x.pack"
      if [ -f x.idx ]; then
        run "git verify-pack -v x.idx"
        git verify-pack -v x.idx | awk '$2 ~ /^(commit|tree|blob)$/ {print $1}' | sort > $O/inpack$k.txt
      else
        echo "# 失败 (thin pack: 里面的 delta 要用推送前远端已有的对象当基, 单独的包不完整)。改成在推送之前的远端副本里 --fix-thin:"
        rm -rf $SC/r; cp -a $E/runs/remote_pre$k $SC/r; cd $SC/r
        run "git index-pack --fix-thin --stdin < $O/rec$k/pack.bin"
        run "git verify-pack -v objects/pack/pack-*.idx"
        git verify-pack -v objects/pack/pack-*.idx | awk '$2 ~ /^(commit|tree|blob)$/ {print $1}' | sort > $O/inpack$k.txt
      fi
      cd $E/runs/t8trace/work
      PL=$(stat -c %s $O/rec$k/pack.bin)
      echo "# 包原始长度 $PL 字节; 包头里的对象数见上。verify-pack 的偏移 < $((PL-20)) 的是发送端真正发出的对象; 偏移 >= $((PL-20)) 的是 --fix-thin 在推送前远端的副本里追加的基对象 (不在发出去的包里)"
      echo "# 列: 名字 类型 原始大小 包内大小 偏移 [delta深度 基对象] | 来源 | 路径(rev-list --objects 的名字列) | 推送前远端有没有"
      if [ -f $SC/x.idx ]; then IDX=$SC/x.idx; else IDX=$(ls $SC/r/objects/pack/pack-*.idx); fi
      git verify-pack -v $IDX | awk -v L=$((PL-20)) '$2 ~ /^(commit|tree|blob)$/ {print ($5 < L ? "SENT" : "APPENDED"), $0}' > $O/vp$k.txt
      while read tag oid ty sz psz off rest; do
        nm=$(grep "^$oid" $O/tlist$k.txt | cut -s -d' ' -f2-)
        if git --git-dir=$E/runs/remote_pre$k cat-file -e $oid 2>/dev/null; then st=远端已有; else st=远端没有; fi
        echo "$oid $ty $sz $psz $off ${rest:-(非 delta)} | $tag | path='${nm}' | $st"
      done < $O/vp$k.txt
      echo "# git rev-list --objects <新> ^<推送前远端 main> 的输出 (比较):"; cat $O/tlist$k.txt
      echo "# 发出去的对象集合 (SENT) 与 rev-list 对象集合比较:"
      awk '$1=="SENT"{print $2}' $O/vp$k.txt | sort > $O/inpack$k.txt
      awk '{print $1}' $O/tlist$k.txt | sort > $O/tl_sorted$k.txt
      diff $O/inpack$k.txt $O/tl_sorted$k.txt && echo "两者相同"
    } > $O/pack$k.log 2>&1
    cd $E/runs/t8trace/work
  done
  ;;
esac
