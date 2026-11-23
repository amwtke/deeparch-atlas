# T4: 被拒绝的切换. main 上 src/main.c 被改动但没 add, git checkout feature
source /home/lima.guest/lab/deep/ex2/scripts/05-deep-ex2-common.gdb
set $nm = 0
break merge_working_tree
commands
  silent
  printf "=== STOP merge_working_tree (builtin/checkout.c:789)\n"
  continue
end
break unpack_trees if len == 2
commands
  silent
  printf "=== STOP unpack_trees (unpack-trees.c:1883) len=%u o->update=%u o->merge=%u internal.show_all_errors=%u (errors are collected, not printed at once)\n", len, o->update, o->merge, o->internal.show_all_errors
  continue
end
break twoway_merge
commands
  silent
  set $nm = $nm + 1
  printf "=== STOP twoway_merge #%d\n", $nm
  show_ce "current" src[0]
  show_ce "oldtree" src[1]
  show_ce "newtree" src[2]
  printf "    same(cur,old)=%d same(old,new)=%d same(cur,new)=%d\n", same(src[0], src[1]), same(src[1], src[2]), same(src[0], src[2])
  continue
end
break merged_entry
commands
  silent
  printf "    -> merged_entry ce=%s old=%s\n", ce->name, old ? old->name : "NULL"
  continue
end
break deleted_entry
commands
  silent
  printf "    -> deleted_entry ce=%s old=%s\n", ce->name, old ? old->name : "NULL"
  continue
end
break keep_entry
commands
  silent
  printf "    -> keep_entry ce=%s\n", ce->name
  continue
end
break verify_uptodate
commands
  silent
  printf "=== STOP verify_uptodate (unpack-trees.c:2267) ce->name=%s ce_flags=0x%x (CE_UPTODATE=0x40000 set? %d) o->reset=%d\n", ce->name, ce->ce_flags, (ce->ce_flags & 0x40000) != 0, o->reset
  printf "    index stat data: size=%u mtime=%u ino=%u\n", ce->ce_stat_data.sd_size, ce->ce_stat_data.sd_mtime.sec, ce->ce_stat_data.sd_ino
  bt 6
  continue
end
break unpack-trees.c:2251
commands
  silent
  printf "=== STOP verify_uptodate_1 (unpack-trees.c:2220) just after ie_match_stat: ce->name=%s changed=0x%x (MTIME=1 CTIME=2 OWNER=4 MODE=8 INODE=0x10 DATA=0x20 TYPE=0x40)\n", ce->name, changed
  printf "    work tree file (lstat): size=%ld mtime=%ld ino=%lu    index entry: size=%u mtime=%u ino=%u\n", st.st_size, st.st_mtim.tv_sec, st.st_ino, ce->ce_stat_data.sd_size, ce->ce_stat_data.sd_mtime.sec, ce->ce_stat_data.sd_ino
  printf "    error_type=%d (ERROR_NOT_UPTODATE_FILE=1)\n", error_type
  continue
end
break add_rejected_path
commands
  silent
  printf "=== STOP add_rejected_path (unpack-trees.c:242) e=%d path=%s o->quiet=%d show_all_errors=%u  -> appended to o->internal.unpack_rejects[%d], returns -1\n", e, path, o->quiet, o->internal.show_all_errors, e
  bt 8
  continue
end
break display_error_msgs
commands
  silent
  printf "=== STOP display_error_msgs (unpack-trees.c:264)  rejects[ERROR_NOT_UPTODATE_FILE].nr=%d  first=%s\n", o->internal.unpack_rejects[1].nr, o->internal.unpack_rejects[1].items[0].string
  printf "    message template o->internal.msgs[1] = %s\n", o->internal.msgs[1]
  bt 8
  continue
end
break error
commands
  silent
  printf "=== STOP error() (usage.c:291) format=%s\n", err
  bt 6
  continue
end
break unpack_failed
commands
  silent
  printf "=== STOP unpack_failed (unpack-trees.c:1260) message=%s o->quiet=%d o->exiting_early=%d\n", message, o->quiet, o->exiting_early
  bt 5
  continue
end
break check_updates
commands
  silent
  printf "=== STOP check_updates  !!! REACHED (it must not be)\n"
  continue
end
break write_locked_index
commands
  silent
  printf "=== STOP write_locked_index !!! REACHED (it must not be)\n"
  continue
end
break update_refs_for_switch
commands
  silent
  printf "=== STOP update_refs_for_switch !!! REACHED (it must not be)\n"
  continue
end
break unlink_entry
commands
  silent
  printf "=== STOP unlink_entry !!! REACHED\n"
  continue
end
break write_entry
commands
  silent
  printf "=== STOP write_entry !!! REACHED\n"
  continue
end
break remove_tempfiles_on_exit
commands
  silent
  printf "=== STOP remove_tempfiles_on_exit (tempfile.c:90): atexit handler deletes the still-held index.lock\n"
  bt 4
  continue
end
break cmd_checkout
commands
  silent
  printf "=== STOP cmd_checkout\n"
  continue
end
break checkout_branch
commands
  silent
  printf "=== STOP checkout_branch (builtin/checkout.c:1590)\n"
  continue
end
break switch_branches
commands
  silent
  printf "=== STOP switch_branches (builtin/checkout.c:1173)\n"
  continue
end
run
printf "=== gdb: the inferior has exited; return value is in $_exitcode = %d\n", $_exitcode
