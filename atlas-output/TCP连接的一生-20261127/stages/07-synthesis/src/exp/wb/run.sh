#!/bin/bash
# 在实验机里以 root 运行。需要同目录的 wbwrite.c 和 sample.sh。
# 产物: logs/W?-*.run{1,2}.log, logs/summary.txt (第一遍), logs/summary.run2.txt (第二遍)
HERE=$(cd "$(dirname "$0")" && pwd)
LOGS=$HERE/logs
DATA=/lab/wb/data
mkdir -p "$LOGS" "$DATA"
cd "$HERE"
gcc -O2 -o wbwrite wbwrite.c || exit 1
chmod +x sample.sh

KEYS="vm.dirty_ratio vm.dirty_background_ratio vm.dirty_bytes vm.dirty_background_bytes vm.dirty_expire_centisecs vm.dirty_writeback_centisecs"
declare -A ORIG
for k in $KEYS; do ORIG[$k]=$(sysctl -n $k); done

SAMPLER_PID=""
restore() {
  [ -n "$SAMPLER_PID" ] && kill $SAMPLER_PID 2>/dev/null
  defaults
  rm -f $DATA/* 2>/dev/null
}
trap restore EXIT
trap 'exit 130' INT TERM

defaults() { # 把六个值设回原值。内核不接受把 dirty_bytes 写成 0；
  # 写 dirty_ratio 会自动把 dirty_bytes 清零（background 那一对同理），所以原来是 0 的就设 ratio
  if [ "${ORIG[vm.dirty_bytes]}" = 0 ]; then sysctl -q -w vm.dirty_ratio=${ORIG[vm.dirty_ratio]}; else sysctl -q -w vm.dirty_bytes=${ORIG[vm.dirty_bytes]}; fi
  if [ "${ORIG[vm.dirty_background_bytes]}" = 0 ]; then sysctl -q -w vm.dirty_background_ratio=${ORIG[vm.dirty_background_ratio]}; else sysctl -q -w vm.dirty_background_bytes=${ORIG[vm.dirty_background_bytes]}; fi
  sysctl -q -w vm.dirty_expire_centisecs=${ORIG[vm.dirty_expire_centisecs]} vm.dirty_writeback_centisecs=${ORIG[vm.dirty_writeback_centisecs]}
}

dirty_kb() { awk '/^Dirty:/{print $2}' /proc/meminfo; }
c() { echo "\$ $*"; "$@"; }          # 打印命令再执行
note() { echo "# $*"; }
hdr() {
  note "实验 $1 第 $2 遍"
  c uname -r
  note "当时的六个 sysctl"
  for k in $KEYS; do echo "$ sysctl $k"; echo "$k = $(sysctl -n $k)"; done
}
settle() {
  note "开始前: sync, drop_caches, 等 Dirty < 1024 kB"
  c sync
  echo "\$ echo 3 > /proc/sys/vm/drop_caches"; echo 3 > /proc/sys/vm/drop_caches
  local i=0
  while [ "$(dirty_kb)" -ge 1024 ] && [ $i -lt 100 ]; do sleep 0.5; i=$((i+1)); done
  echo "# 开始前 Dirty=$(dirty_kb) kB"
}
start_sampler() { "$HERE/sample.sh" > "$1" & SAMPLER_PID=$!; sleep 0.5; }
stop_sampler() { kill $SAMPLER_PID 2>/dev/null; wait $SAMPLER_PID 2>/dev/null; SAMPLER_PID=""; }

# 从 wbwrite 的记录里取 boot_s: tag 是行首单词
bootof() { awk -v tag="$2" '$1==tag{for(i=1;i<=NF;i++) if($i ~ /^boot_s=/){sub("boot_s=","",$i); print $i}}' "$1"; }
tms() { awk -v tag="$2" '$1==tag{for(i=1;i<=NF;i++) if($i ~ /^t_ms=/){sub("t_ms=","",$i); print $i}}' "$1"; }
stat_() { sed -n 's/^STATS .*'"$2"'=\([^ ]*\).*/\1/p' "$1"; }

# 分析采样: $1=采样文件 $2=T_start $3=T_exit  输出 name=value
analyze() {
  awk -v ts="$2" -v te="$3" '
    /^#/ {next}
    { n++; t[n]=$1; d[n]=$2; w[n]=$3; wr[n]=$5 }
    END {
      maxd=0; maxi=0
      for(i=1;i<=n;i++) if(t[i]>=ts && t[i]<=te+0.2 && d[i]>maxd){maxd=d[i]; maxi=i}
      e=0; for(i=1;i<=n;i++) if(t[i]>=te){e=i;break}
      printf "max_dirty_during_write_kB=%d\n", maxd
      printf "dirty_at_exit_kB=%d\n", d[e]
      printf "writeback_at_exit_kB=%d\n", w[e]
      printf "nr_written_after_exit_pages=%d\n", wr[n]-wr[e]
      printf "nr_written_after_exit_MiB=%.1f\n", (wr[n]-wr[e])*4/1024
      dr="not_reached"; for(i=e;i<=n;i++) if(d[i]<1024){dr=sprintf("%.1f",t[i]-te);break}
      printf "dirty_below_1MB_after_exit_s=%s\n", dr
      # 峰值之后第一次比峰值低 1 MB 以上
      fs="not_seen"; for(i=maxi;i<=n;i++) if(d[i]<=maxd-1024){fs=sprintf("%.1f",t[i]-te);fs2=sprintf("%.1f",t[i]-ts);break}
      printf "dirty_starts_falling_after_exit_s=%s\n", fs
      printf "dirty_starts_falling_after_start_s=%s\n", (fs=="not_seen"?"not_seen":fs2)
    }' "$1"
}
persec() { # 退出之后每秒一个点
  awk -v te="$2" '/^#/{next} $1>=te && $1-last>=1.0 || (!seen && $1>=te){seen=1; last=$1; printf "t_after_exit=%.1fs Dirty=%d kB Writeback=%d kB nr_written=%d\n",$1-te,$2,$3,$5}' "$1"
}

# 一个实验: $1=名字 $2=第几遍 $3=额外设置函数 $4..: wbwrite 参数(总字节 每次 模式) $5=退出后等待最多秒数
# $6 = 采样总时长(秒，从写开始算; 0=退出后等 Dirty<1MB)
exp_run() {
  local name=$1 run=$2 setup=$3 total=$4 chunk=$5 mode=$6 maxwait=$7 fixed=$8
  local log=$LOGS/$name.run$run.log sf=/lab/wb/samples.$name.$run.tmp err=/lab/wb/err.$name.$run.tmp
  {
    defaults
    hdr $name $run
    $setup
    note "setup 之后的六个 sysctl"
    for k in $KEYS; do echo "$ sysctl $k"; echo "$k = $(sysctl -n $k)"; done
    settle
    start_sampler $sf
    echo "\$ ./wbwrite $DATA/f $total $chunk $mode   (标准错误如下)"
    ./wbwrite $DATA/f $total $chunk $mode 2> $err
    cat $err
    local ts te
    ts=$(bootof $err START); te=$(bootof $err EXIT)
    if [ "$fixed" -gt 0 ]; then
      # 从 START 起采满 $fixed 秒
      local now up
      while :; do read -r up _ < /proc/uptime; awk -v u=$up -v s=$ts -v f=$fixed 'BEGIN{exit !(u-s>=f)}' && break; sleep 0.5; done
    else
      local i=0
      while [ "$(dirty_kb)" -ge 1024 ] && [ $i -lt $((maxwait*5)) ]; do sleep 0.2; i=$((i+1)); done
      sleep 1
    fi
    stop_sampler
    note "采样原始数据(每 200ms 一行)"
    echo "\$ cat samples"
    cat $sf
    note "退出之后每秒一个点"
    persec $sf $te
    note "下面是脚本用 awk 从采样算出的数 (ts=$ts te=$te)"
    {
      echo "last_write_return_ms=$(tms $err LAST_WRITE_RETURN)"
      [ "$mode" = fsync ] && { echo "fsync_start_ms=$(tms $err FSYNC_START)"; echo "fsync_return_ms=$(tms $err FSYNC_RETURN)"; }
      echo "exit_ms=$(tms $err EXIT)"
      for f in max_write_ms slow_over_10ms_count slow_over_10ms_total_ms; do echo "$f=$(stat_ $err $f)"; done
      analyze $sf $ts $te
      if [ "$mode" = fsync ]; then
        local fr; fr=$(bootof $err FSYNC_RETURN)
        echo "dirty_at_fsync_return_kB=$(awk -v t=$fr '/^#/{next} $1>=t{print $2;exit}' $sf)"
        echo "writeback_at_fsync_return_kB=$(awk -v t=$fr '/^#/{next} $1>=t{print $3;exit}' $sf)"
      fi
    } | tee $sf.sum | sed 's/^/# summary /'
    echo "\$ rm $DATA/f"; rm -f $DATA/f
    ls -la $DATA
    note "结束 $(date +%s)"
  } > "$log" 2>&1
  local sum=$LOGS/summary.txt; [ "$run" = 2 ] && sum=$LOGS/summary.run2.txt
  sed "s/^/$name./" $sf.sum >> $sum
  rm -f $sf $sf.sum $err
}

set_throttle() { sysctl -q -w vm.dirty_background_bytes=8388608 vm.dirty_bytes=16777216; }
set_expire5() { sysctl -q -w vm.dirty_expire_centisecs=500; }
nosetup() { :; }

# W3 的 strace 附加一遍(数以不带 strace 的那遍为准)
w3_strace() {
  local run=$1 log=$LOGS/W3-throttle.run$run.strace.log
  {
    defaults
    hdr W3-throttle-strace $run
    set_throttle
    settle
    echo "\$ strace -T -e trace=write -o /lab/wb/strace.tmp ./wbwrite $DATA/f 268435456 65536 exit"
    strace -T -e trace=write -o /lab/wb/strace.tmp ./wbwrite $DATA/f 268435456 65536 exit 2>&1 | grep -v '^$'
    note "最慢的 10 次对文件的 write (按 <秒> 降序)"
    echo "\$ grep 'write(3,' strace.tmp | sort by time | head"
    grep 'write(3,' /lab/wb/strace.tmp | awk '{match($0,/<[0-9.]+>$/); print substr($0,RSTART+1,RLENGTH-2), $0}' | sort -rn | head -10 | cut -d' ' -f2-
    note "对文件的 write 总次数和超过 10 毫秒的次数 (strace 下)"
    grep 'write(3,' /lab/wb/strace.tmp | awk '{match($0,/<[0-9.]+>$/); v=substr($0,RSTART+1,RLENGTH-2)+0; n++; if(v>0.010){c++; s+=v}} END{printf "writes=%d over_10ms=%d over_10ms_total_ms=%.1f\n", n, c, s*1000}'
    echo "\$ rm $DATA/f"; rm -f $DATA/f /lab/wb/strace.tmp
    defaults
  } > "$log" 2>&1
}

rm -f "$LOGS"/summary.txt "$LOGS"/summary.run2.txt
for run in 1 2; do
  exp_run W1-write-exit $run nosetup 268435456 65536 exit 60 0
  exp_run W2-write-fsync $run nosetup 268435456 65536 fsync 60 0
  exp_run W3-throttle $run set_throttle 268435456 65536 exit 60 0
  w3_strace $run
  exp_run W4-expire $run nosetup 8388608 65536 exit 0 50
  exp_run W4-expire-5s $run set_expire5 8388608 65536 exit 0 50
done

restore
trap - EXIT
{
  echo "# 全部做完、改回原值以后的六个 sysctl"
  for k in $KEYS; do echo "$k = $(sysctl -n $k)"; done
} | tee "$LOGS/sysctl-final.log"
