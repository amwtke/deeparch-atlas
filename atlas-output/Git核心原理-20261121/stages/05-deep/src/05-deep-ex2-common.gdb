# 共用的 gdb 小函数: show_ce <标签> <指针>  打印一个 cache_entry (在 twoway_merge 等有 o 参数的函数里用)
set breakpoint pending on
set print pretty off
define show_ce
  if $arg1 == 0
    printf "    %-8s NULL\n", $arg0
  else
    if $arg1 == o->df_conflict_entry
      printf "    %-8s D/F-conflict marker (o->df_conflict_entry)\n", $arg0
    else
      printf "    %-8s mode=%o oid=%s flags=0x%x name=%s\n", $arg0, ((struct cache_entry *)$arg1)->ce_mode, oid_to_hex(&((struct cache_entry *)$arg1)->oid), ((struct cache_entry *)$arg1)->ce_flags, ((struct cache_entry *)$arg1)->name
    end
  end
end
