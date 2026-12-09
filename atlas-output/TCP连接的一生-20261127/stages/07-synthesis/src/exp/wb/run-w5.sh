#!/bin/bash
# W5: 用 cgroup v2 的 io.max 把写盘限到每秒 10 MiB，看 write 会不会被卡住。
# 在实验机里以 root 运行；需要同目录的 wbwrite.c 和 sample.sh。
# 产物: logs/W5a-slow-default.run{1,2}.log, logs/W5b-slow-throttle.run{1,2}.log (+ .strace.log),
#       并往 logs/summary.txt (第一遍) 和 logs/summary.run2.txt (第二遍) 里追加 W5 的数。
HERE=$(cd "$(dirname "$0")" && pwd)
LOGS=$HERE/logs
DATA=/lab/wb/data
CG=/sys/fs/cgroup/wb-lab
mkdir -p "$LOGS" "$DATA"
cd "$HERE"
gcc -O2 -o wbwrite wbwrite.c || exit 1
chmod +x sample.sh

KEYS="vm.dirty_ratio vm.dirty_background_ratio vm.dirty_bytes vm.dirty_background_bytes vm.dirty_expire_centisecs vm.dirty_writeback_centisecs"
declare -A ORIG
for k in $KEYS; do ORIG[$k]=$(sysctl -n $k); done
MAJMIN=$(lsblk -dno MAJ:MIN /dev/vda | tr -d ' ')

defaults() { # 写 dirty_ratio 会把 dirty_bytes 清零（background 同理）
  if [ "${ORIG[vm.dirty_bytes]}" = 0 ]; then sysctl -q -w vm.dirty_ratio=${ORIG[vm.dirty_ratio]}; else sysctl -q -w vm.dirty_bytes=${ORIG[vm.dirty_bytes]}; fi
  if [ "${ORIG[vm.dirty_background_bytes]}" = 0 ]; then sysctl -q -w vm.dirty_background_ratio=${ORIG[vm.dirty_background_ratio]}; else sysctl -q -w vm.dirty_background_bytes=${ORIG[vm.dirty_background_bytes]}; fi
  sysctl -q -w vm.dirty_expire_centisecs=${ORIG[vm.dirty_expire_centisecs]} vm.dirty_writeback_centisecs=${ORIG[vm.dirty_writeback_centisecs]}
}
SAMPLER_PID=""
cg_restore() { # 恢复 io.max 并删掉 cgroup，打印结果
  echo "\$ echo '$MAJMIN wbps=max' > $CG/io.max"
  [ -d $CG ] && echo "$MAJMIN wbps=max" > $CG/io.max
  echo "\$ cat $CG/io.max"; [ -d $CG ] && cat $CG/io.max
  echo "\$ rmdir $CG"; rmdir $CG 2>&1
  echo "\$ ls -d $CG"; ls -d $CG 2>&1
}
cleanup() {
  [ -n "$SAMPLER_PID" ] && kill $SAMPLER_PID 2>/dev/null
  if [ -d $CG ]; then cg_restore > "$LOGS/W5-cleanup.log" 2>&1; fi
  defaults
  rm -f $DATA/* 2>/dev/null
}
trap cleanup EXIT
trap 'exit 130' INT TERM

# Dirty + Writeback: 脏页被限速写盘时先从 Dirty 挪到 Writeback，只看 Dirty 会误以为写完了
dirty_kb() { awk '/^Dirty:/{d=$2} /^Writeback:/{w=$2} END{print d+w}' /proc/meminfo; }
note() { echo "# $*"; }
sysctls() { for k in $KEYS; do echo "\$ sysctl $k"; echo "$k = $(sysctl -n $k)"; done; }
settle() {
  note "开始前: sync, drop_caches, 等 Dirty+Writeback < 1024 kB"
  echo "\$ sync"; sync
  echo "\$ echo 3 > /proc/sys/vm/drop_caches"; echo 3 > /proc/sys/vm/drop_caches
  local i=0
  while [ "$(dirty_kb)" -ge 1024 ] && [ $i -lt 100 ]; do sleep 0.5; i=$((i+1)); done
  echo "# 开始前 Dirty=$(dirty_kb) kB"
}
start_sampler() { "$HERE/sample.sh" > "$1" & SAMPLER_PID=$!; sleep 0.5; }
stop_sampler() { kill $SAMPLER_PID 2>/dev/null; wait $SAMPLER_PID 2>/dev/null; SAMPLER_PID=""; }
bootof() { awk -v tag="$2" '$1==tag{for(i=1;i<=NF;i++) if($i ~ /^boot_s=/){sub("boot_s=","",$i); print $i}}' "$1"; }
tms() { awk -v tag="$2" '$1==tag{for(i=1;i<=NF;i++) if($i ~ /^t_ms=/){sub("t_ms=","",$i); print $i}}' "$1"; }
stat_() { sed -n 's/^STATS .*'"$2"'=\([^ ]*\).*/\1/p' "$1"; }
analyze() {
  awk -v ts="$2" -v te="$3" '
    /^#/ {next}
    { n++; t[n]=$1; d[n]=$2; w[n]=$3; wr[n]=$5 }
    END {
      maxd=0
      for(i=1;i<=n;i++) if(t[i]>=ts && t[i]<=te+0.2 && d[i]>maxd){maxd=d[i]}
      maxall=0; for(i=1;i<=n;i++) if(t[i]>=ts && d[i]>maxall) maxall=d[i]
      e=0; for(i=1;i<=n;i++) if(t[i]>=te){e=i;break}
      s=0; for(i=1;i<=n;i++) if(t[i]>=ts){s=i;break}
      printf "max_dirty_during_write_kB=%d\n", maxd
      printf "max_dirty_whole_run_kB=%d\n", maxall
      printf "dirty_at_exit_kB=%d\n", d[e]
      printf "nr_written_during_write_MiB=%.1f\n", (wr[e]-wr[s])*4/1024
      printf "nr_written_after_exit_MiB=%.1f\n", (wr[n]-wr[e])*4/1024
      dr="not_reached"; for(i=e;i<=n;i++) if(d[i]+w[i]<1024){dr=sprintf("%.1f",t[i]-te);break}
      printf "dirty_plus_writeback_below_1MB_after_exit_s=%s\n", dr
      printf "dirty_plus_writeback_below_1MB_after_start_s=%s\n", (dr=="not_reached"?"not_reached":sprintf("%.1f",dr+te-ts))
    }' "$1"
}
persec() {
  awk -v te="$2" '/^#/{next} $1>=te && ($1-last>=1.0 || !seen){seen=1; last=$1; printf "t_after_exit=%.1fs Dirty=%d kB Writeback=%d kB nr_written=%d\n",$1-te,$2,$3,$5}' "$1"
}

cg_setup() { # 建 cgroup 并限速；任何一步失败就停，不换办法
  note "建 cgroup 并限速"
  echo "\$ cat /sys/fs/cgroup/cgroup.subtree_control"; cat /sys/fs/cgroup/cgroup.subtree_control
  for c in io memory; do
    grep -qw $c /sys/fs/cgroup/cgroup.subtree_control || { echo "\$ echo +$c > /sys/fs/cgroup/cgroup.subtree_control"; echo "+$c" > /sys/fs/cgroup/cgroup.subtree_control; }
  done
  echo "\$ mkdir $CG"; mkdir -p $CG
  echo "\$ cat $CG/cgroup.controllers"; cat $CG/cgroup.controllers
  echo "\$ echo '$MAJMIN wbps=10485760' > $CG/io.max"
  echo "$MAJMIN wbps=10485760" > $CG/io.max || return 1
  echo "\$ cat $CG/io.max"; cat $CG/io.max
}

# exp_run 名字 第几遍 setup函数
exp_run() {
  local name=$1 run=$2 setup=$3
  local log=$LOGS/$name.run$run.log sf=/lab/wb/samples.$name.$run.tmp err=/lab/wb/err.$name.$run.tmp
  {
    defaults
    note "实验 $name 第 $run 遍"
    echo "\$ uname -r"; uname -r
    note "当时的六个 sysctl"; sysctls
    $setup
    note "setup 之后的六个 sysctl"; sysctls
    settle
    echo "\$ cat $CG/io.stat   (开始前)"; cat $CG/io.stat
    start_sampler $sf
    echo "\$ sh -c 'echo \$\$ > $CG/cgroup.procs; exec ./wbwrite $DATA/f 268435456 65536 exit'   (标准错误如下)"
    sh -c "echo \$\$ > $CG/cgroup.procs; exec ./wbwrite $DATA/f 268435456 65536 exit" 2> $err
    cat $err
    local ts te i=0
    ts=$(bootof $err START); te=$(bootof $err EXIT)
    while [ "$(dirty_kb)" -ge 1024 ] && [ $i -lt 450 ]; do sleep 0.2; i=$((i+1)); done
    sleep 1
    stop_sampler
    echo "\$ cat $CG/io.stat   (结束后)"; cat $CG/io.stat
    note "采样原始数据(每 200ms 一行)"
    echo "\$ cat samples"; cat $sf
    note "退出之后每秒一个点"
    persec $sf $te
    note "下面是脚本用 awk 从采样算出的数 (ts=$ts te=$te)"
    {
      echo "last_write_return_ms=$(tms $err LAST_WRITE_RETURN)"
      echo "exit_ms=$(tms $err EXIT)"
      for f in max_write_ms slow_over_10ms_count slow_over_10ms_total_ms slow_over_150ms_count; do echo "$f=$(stat_ $err $f)"; done
      analyze $sf $ts $te
      echo "cgroup_wbytes_on_vda=$(awk -v m=$MAJMIN '$1==m{for(i=2;i<=NF;i++) if($i ~ /^wbytes=/){sub("wbytes=","",$i); print $i}}' $CG/io.stat)"
    } | tee $sf.sum | sed 's/^/# summary /'
    echo "\$ rm $DATA/f"; rm -f $DATA/f
    note "结束 $(date +%s)"
  } > "$log" 2>&1
  local sum=$LOGS/summary.txt; [ "$run" = 2 ] && sum=$LOGS/summary.run2.txt
  sed "s/^/$name./" $sf.sum >> $sum
  rm -f $sf $sf.sum $err
}
set_throttle() { sysctl -q -w vm.dirty_background_bytes=8388608 vm.dirty_bytes=16777216; }
nosetup() { :; }

w5b_strace() {
  local run=$1 log=$LOGS/W5b-slow-throttle.run$run.strace.log
  {
    defaults
    note "实验 W5b-slow-throttle-strace 第 $run 遍"
    echo "\$ uname -r"; uname -r
    set_throttle; sysctls
    settle
    echo "\$ sh -c 'echo \$\$ > $CG/cgroup.procs; exec strace -T -e trace=write -o /lab/wb/strace.tmp ./wbwrite $DATA/f 268435456 65536 exit'"
    sh -c "echo \$\$ > $CG/cgroup.procs; exec strace -T -e trace=write -o /lab/wb/strace.tmp ./wbwrite $DATA/f 268435456 65536 exit" 2>&1
    note "最慢的 5 次对文件的 write (按 <秒> 降序)"
    echo "\$ grep 'write(3,' strace.tmp | sort by time | head -5"
    grep 'write(3,' /lab/wb/strace.tmp | awk '{match($0,/<[0-9.]+>$/); print substr($0,RSTART+1,RLENGTH-2), $0}' | sort -rn | head -5 | cut -d' ' -f2-
    note "对文件的 write 总次数、超过 10 毫秒、超过 150 毫秒的次数 (strace 下)"
    grep 'write(3,' /lab/wb/strace.tmp | awk '{match($0,/<[0-9.]+>$/); v=substr($0,RSTART+1,RLENGTH-2)+0; n++; if(v>0.010){c++; s+=v} if(v>0.150)c150++} END{printf "writes=%d over_10ms=%d over_10ms_total_ms=%.1f over_150ms=%d\n", n, c, s*1000, c150}'
    echo "\$ rm $DATA/f"; rm -f $DATA/f /lab/wb/strace.tmp
    defaults
  } > "$log" 2>&1
}

{ cg_setup; } > "$LOGS/W5-cgroup-setup.log" 2>&1 || { echo "cgroup/io.max 设置失败，见 W5-cgroup-setup.log"; exit 1; }
for run in 1 2; do
  exp_run W5a-slow-default $run nosetup
  exp_run W5b-slow-throttle $run set_throttle
  w5b_strace $run
done

cg_restore > "$LOGS/W5-cleanup.log" 2>&1
cat "$LOGS/W5-cleanup.log"
defaults
rm -f $DATA/*
trap - EXIT
{
  echo "# W5 做完、改回原值以后的六个 sysctl"
  for k in $KEYS; do echo "$k = $(sysctl -n $k)"; done
} | tee "$LOGS/sysctl-final-w5.log"
