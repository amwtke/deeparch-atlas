# T6: 两个文件(README.md, src/main.c)同时有本地改动, git checkout feature. 每个函数入口只打印, 然后 continue
source /home/lima.guest/lab/deep/ex2/scripts/05-deep-ex2-common.gdb
define show7
  if $arg1 == 0
    printf "    %-8s NULL\n", $arg0
  else
    if $arg1 == o->df_conflict_entry
      printf "    %-8s D/F-conflict marker\n", $arg0
    else
      printf "    %-8s %.7s mode=%o flags=0x%x\n", $arg0, oid_to_hex(&((struct cache_entry *)$arg1)->oid), ((struct cache_entry *)$arg1)->ce_mode, ((struct cache_entry *)$arg1)->ce_flags
    end
  end
end
break twoway_merge
commands
  silent
  if src[0] != 0
    printf "=== STOP twoway_merge (unpack-trees.c:2910) path=%s\n", src[0]->name
  else
    if src[2] != 0
      printf "=== STOP twoway_merge (unpack-trees.c:2910) path=%s\n", src[2]->name
    else
      printf "=== STOP twoway_merge (unpack-trees.c:2910) path=%s\n", src[1]->name
    end
  end
  show7 "current" src[0]
  show7 "oldtree" src[1]
  show7 "newtree" src[2]
  printf "    current ce_flags=0x%x   same(cur,old)=%d same(cur,new)=%d same(old,new)=%d\n", src[0] ? src[0]->ce_flags : 0, same(src[0], src[1]), same(src[0], src[2]), same(src[1], src[2])
  continue
end
break keep_entry
commands
  silent
  printf "=== STOP keep_entry (unpack-trees.c:2694) path=%s\n", ce->name
  continue
end
break deleted_entry
commands
  silent
  printf "=== STOP deleted_entry (unpack-trees.c:2674) path=%s\n", ce->name
  continue
end
break merged_entry
commands
  silent
  printf "=== STOP merged_entry (unpack-trees.c:2558) path=%s\n", ce->name
  continue
end
break reject_merge
commands
  silent
  printf "=== STOP reject_merge (unpack-trees.c:2197) path=%s\n", ce->name
  continue
end
break verify_uptodate_1
commands
  silent
  printf "=== STOP verify_uptodate_1 (unpack-trees.c:2220) ce->name=%s CE_UPTODATE=%d ce_flags=0x%x error_type=%d\n", ce->name, (ce->ce_flags & 0x40000) != 0, ce->ce_flags, error_type
  continue
end
break unpack-trees.c:2251
commands
  silent
  printf "=== STOP verify_uptodate_1 after ie_match_stat (unpack-trees.c:2251) ce->name=%s changed=0x%x lstat size=%ld index entry size=%u\n", ce->name, changed, st.st_size, ce->ce_stat_data.sd_size
  continue
end
break add_rejected_path
commands
  silent
  printf "=== STOP add_rejected_path (unpack-trees.c:242) e=%d name=", e
  output e
  printf " path=%s\n", path
  continue
end
break display_error_msgs
commands
  silent
  printf "=== STOP display_error_msgs (unpack-trees.c:264) 到了\n"
  continue
end
break check_updates
commands
  silent
  printf "=== STOP check_updates (unpack-trees.c:424) 到了 o->update=%u\n", o->update
  continue
end
break unlink_entry
commands
  silent
  printf "=== STOP unlink_entry (entry.c:595) path=%s\n", ce->name
  continue
end
break write_entry
commands
  silent
  printf "=== STOP write_entry (entry.c:285) path=%s\n", ce->name
  continue
end
break write_locked_index
commands
  silent
  printf "=== STOP write_locked_index (read-cache.c:3321) 到了\n"
  continue
end
break update_refs_for_switch
commands
  silent
  printf "=== STOP update_refs_for_switch (builtin/checkout.c:963) 到了\n"
  continue
end
break show_local_changes
commands
  silent
  printf "=== STOP show_local_changes (builtin/checkout.c:672) 到了\n"
  continue
end
run
printf "=== gdb: the inferior has exited; $_exitcode = %d\n", $_exitcode
