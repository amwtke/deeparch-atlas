#!/bin/bash
# 用法: attach1.sh <模块> <函数> <entry|exit>：试着挂一次，打印 "<模块> <函数> <模式> <OK|NOT_LISTED|ATTACH_FAIL> [说明]"
mod=$1; fn=$2; mode=$3
kind=fentry; [ "$mode" = exit ] && kind=fexit
if ! bpftrace -l "$kind:$mod:$fn" </dev/null 2>/dev/null | grep -q .; then
  # 没有 BTF 登记，看 kprobe 能不能挂(同一个函数)
  if [ "$mode" = entry ] && bpftrace -l "kprobe:$fn" </dev/null 2>/dev/null | grep -q .; then
    out=$(timeout -s INT 3 bpftrace -e "kprobe:$fn { }" </dev/null 2>&1)
    if ! echo "$out" | grep -q "^Attached"; then echo "$mod $fn $mode ATTACH_FAIL kprobe: $(echo "$out" | head -1)"; else echo "$mod $fn kprobe OK 只能用 kprobe(fentry 没有登记)"; fi
  else
    echo "$mod $fn $mode NOT_LISTED fentry/fexit 与 kprobe 都没有这个符号(多半被内联)"
  fi
  exit 0
fi
out=$(timeout -s INT 3 bpftrace -e "$kind:$mod:$fn { }" </dev/null 2>&1)
if ! echo "$out" | grep -q "^Attached"; then echo "$mod $fn $mode ATTACH_FAIL $(echo "$out" | grep -i error | head -1)"; else echo "$mod $fn $mode OK"; fi
