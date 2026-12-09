#!/bin/bash
# 每 200 毫秒打一行:
# t_s(/proc/uptime) Dirty_kB Writeback_kB nr_dirtied nr_written nr_dirty_threshold nr_dirty_background_threshold
# 用法: sample.sh  (被杀掉为止)
echo "# t_s Dirty_kB Writeback_kB nr_dirtied nr_written nr_dirty_threshold nr_dirty_background_threshold"
while :; do
  read -r up _ < /proc/uptime
  d=0; w=0
  while read -r k v _; do
    case $k in Dirty:) d=$v;; Writeback:) w=$v;; esac
  done < /proc/meminfo
  nd=0; nw=0; th=0; bg=0
  while read -r k v; do
    case $k in
      nr_dirtied) nd=$v;; nr_written) nw=$v;;
      nr_dirty_threshold) th=$v;; nr_dirty_background_threshold) bg=$v;;
    esac
  done < /proc/vmstat
  echo "$up $d $w $nd $nw $th $bg"
  sleep 0.2
done
