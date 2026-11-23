# T3: git checkout main (从 feature 回 main). 逐路径 + 删/写顺序 + HEAD
source /home/lima.guest/lab/deep/ex2/scripts/05-deep-ex2-common.gdb
set $quiet = 0
set $cu = 0
set $nm = 0
break merge_working_tree
commands
  silent
  printf "=== STOP merge_working_tree (builtin/checkout.c:789) old=%s(%s) new=%s(%s)\n", old_branch_info->name, oid_to_hex(&old_branch_info->commit->object.oid), new_branch_info->name, oid_to_hex(&new_branch_info->commit->object.oid)
  bt 4
  continue
end
break unpack_callback if $quiet == 0
commands
  silent
  printf "=== STOP unpack_callback dir='%s' mask=%lu dirmask=%lu  names[0]=%s %o %s | names[1]=%s %o %s\n", info->traverse_path, mask, dirmask, names[0].path, names[0].mode, oid_to_hex(&names[0].oid), names[1].path, names[1].mode, oid_to_hex(&names[1].oid)
  continue
end
break twoway_merge if $quiet == 0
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
break merged_entry if $quiet == 0
commands
  silent
  printf "    -> merged_entry ce=%s old=%s\n", ce->name, old ? old->name : "NULL"
  continue
end
break deleted_entry if $quiet == 0
commands
  silent
  printf "    -> deleted_entry ce=%s old=%s\n", ce->name, old ? old->name : "NULL"
  continue
end
break keep_entry if $quiet == 0
commands
  silent
  printf "    -> keep_entry ce=%s\n", ce->name
  continue
end
break check_updates if $cu == 0
commands
  silent
  set $cu = 1
  printf "=== STOP check_updates (unpack-trees.c:424) cache_nr=%u\n", index->cache_nr
  set $i = 0
  while $i < index->cache_nr
    printf "    [%d] %-18s oid=%s flags=0x%x%s%s%s%s\n", $i, index->cache[$i]->name, oid_to_hex(&index->cache[$i]->oid), index->cache[$i]->ce_flags, (index->cache[$i]->ce_flags & 0x10000) ? " UPDATE" : "", (index->cache[$i]->ce_flags & 0x20000) ? " REMOVE" : "", (index->cache[$i]->ce_flags & 0x400000) ? " WT_REMOVE" : "", (index->cache[$i]->ce_flags & 0x80000) ? " ADDED" : ""
    set $i = $i + 1
  end
  continue
end
break unlink_entry if $cu == 1
commands
  silent
  printf "=== STOP unlink_entry (entry.c:595) removal pass: %s\n", ce->name
  continue
end
break schedule_dir_for_removal if $cu == 1
commands
  silent
  printf "=== STOP schedule_dir_for_removal (symlinks.c:299) name=%s (already scheduled: '%s')\n", name, removal.buf
  continue
end
break do_remove_scheduled_dirs if $cu == 1
commands
  silent
  printf "=== STOP do_remove_scheduled_dirs (symlinks.c:283) new_len=%d removal.buf=%s   -> rmdir(removal.buf)\n", new_len, removal.buf
  continue
end
break checkout_entry_ca if $cu == 1
commands
  silent
  printf "=== STOP checkout_entry_ca (entry.c:482) write pass: %s flags=0x%x oid=%s\n", ce->name, ce->ce_flags, oid_to_hex(&ce->oid)
  continue
end
break create_directories if $cu == 1
commands
  silent
  printf "=== STOP create_directories (entry.c:19) path=%s\n", path
  continue
end
break write_entry if $cu == 1
commands
  silent
  printf "=== STOP write_entry (entry.c:285) %s\n", ce->name
  continue
end
break entry.c:278 if $cu == 1
commands
  silent
  printf "=== STOP update_ce_after_write (entry.c:272) %s : stat copied into the cache entry: size=%u mtime=%u ino=%u (file: size=%ld mtime=%ld ino=%lu)\n", ce->name, ce->ce_stat_data.sd_size, ce->ce_stat_data.sd_mtime.sec, ce->ce_stat_data.sd_ino, st->st_size, st->st_mtim.tv_sec, st->st_ino
  continue
end
break write_locked_index
commands
  silent
  set $cu = 2
  set $quiet = 1
  printf "=== STOP write_locked_index (read-cache.c:3321) cache_nr=%u lock=%s\n", istate->cache_nr, lock->tempfile->filename.buf
  continue
end
break update_refs_for_switch
commands
  silent
  printf "=== STOP update_refs_for_switch (builtin/checkout.c:963) old=%s new=%s path=%s\n", old_branch_info->name, new_branch_info->name, new_branch_info->path
  continue
end
break refs_update_symref
commands
  silent
  printf "=== STOP refs_update_symref (refs.c:2383) ref=%s target=%s logmsg=%s\n", ref, target, logmsg
  continue
end
break create_symref_lock
commands
  silent
  printf "=== STOP create_symref_lock (refs/files-backend.c:2130) lock=%s writes 'ref: %s'\n", lock->lk.tempfile->filename.buf, target
  continue
end
break files_log_ref_write
commands
  silent
  printf "=== STOP files_log_ref_write (refs/files-backend.c:1940) %s old=%s new=%s msg=%s\n", refname, oid_to_hex(old_oid), oid_to_hex(new_oid), msg
  continue
end
run
