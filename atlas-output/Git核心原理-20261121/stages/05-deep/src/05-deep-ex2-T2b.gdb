# T2 第二段: check_updates(先删后写) -> 新 index 写出 -> update_refs_for_switch -> HEAD 与 reflog
source /home/lima.guest/lab/deep/ex2/scripts/05-deep-ex2-common.gdb
set $cu = 0
set $lt = 0
set $ue = 0
set $co = 0
set $we = 0
set $ul = 0
break check_updates if $cu == 0
commands
  silent
  set $cu = 1
  printf "=== STOP check_updates  (unpack-trees.c:424)  o->update=%u o->dry_run=%u  index=&o->internal.result? %d  cache_nr=%u\n", o->update, o->dry_run, index == &o->internal.result, index->cache_nr
  printf "    index entries and their flags  (CE_UPDATE=0x10000 CE_REMOVE=0x20000 CE_UPTODATE=0x40000 CE_ADDED=0x80000 CE_WT_REMOVE=0x400000):\n"
  set $i = 0
  while $i < index->cache_nr
    printf "    [%d] %-18s oid=%s flags=0x%x%s%s%s%s\n", $i, index->cache[$i]->name, oid_to_hex(&index->cache[$i]->oid), index->cache[$i]->ce_flags, (index->cache[$i]->ce_flags & 0x10000) ? " UPDATE" : "", (index->cache[$i]->ce_flags & 0x20000) ? " REMOVE" : "", (index->cache[$i]->ce_flags & 0x400000) ? " WT_REMOVE" : "", (index->cache[$i]->ce_flags & 0x80000) ? " ADDED" : ""
    set $i = $i + 1
  end
  bt 5
  continue
end
break unlink_entry if $cu == 1
commands
  silent
  set $ul = $ul + 1
  printf "=== STOP unlink_entry #%d (entry.c:595)  removal pass: ce->name=%s mode=%o\n", $ul, ce->name, ce->ce_mode
  if $ul == 1
    bt 5
  end
  continue
end
break schedule_dir_for_removal if $cu == 1
commands
  silent
  printf "=== STOP schedule_dir_for_removal (symlinks.c:299) name=%s len=%d  (already scheduled: '%s')\n", name, len, removal.buf
  continue
end
break do_remove_scheduled_dirs if $cu == 1
commands
  silent
  printf "=== STOP do_remove_scheduled_dirs (symlinks.c:283) new_len=%d removal.len=%d removal.buf=%s  -> rmdir(removal.buf) comes next\n", new_len, removal.len, removal.buf
  bt 4
  continue
end
break remove_marked_cache_entries if $cu == 1
commands
  silent
  printf "=== STOP remove_marked_cache_entries (read-cache.c:600) istate->cache_nr=%u: entries flagged CE_REMOVE are dropped from the in-memory index\n", istate->cache_nr
  continue
end
break checkout_entry_ca if $cu == 1
commands
  silent
  set $co = $co + 1
  printf "=== STOP checkout_entry_ca #%d (entry.c:482) write pass: ce->name=%s mode=%o flags=0x%x oid=%s state->force=%u state->refresh_cache=%u\n", $co, ce->name, ce->ce_mode, ce->ce_flags, oid_to_hex(&ce->oid), state->force, state->refresh_cache
  printf "    index stat data before: size=%u mtime=%u ino=%u\n", ce->ce_stat_data.sd_size, ce->ce_stat_data.sd_mtime.sec, ce->ce_stat_data.sd_ino
  if $co == 1
    bt 5
  end
  continue
end
break create_directories if $cu == 1
commands
  silent
  printf "=== STOP create_directories (entry.c:19) path=%s path_len=%d\n", path, path_len
  bt 4
  continue
end
break write_entry if $cu == 1
commands
  silent
  set $we = $we + 1
  printf "=== STOP write_entry #%d (entry.c:285) ce->name=%s path=%s to_tempfile=%d\n", $we, ce->name, path, to_tempfile
  if $we == 1
    bt 6
  end
  continue
end
break read_blob_entry if $cu == 1
commands
  silent
  printf "=== STOP read_blob_entry (entry.c:96) ce->name=%s oid=%s   (reads the blob object)\n", ce->name, oid_to_hex(&ce->oid)
  continue
end
break create_file if $cu == 1
commands
  silent
  printf "=== STOP create_file (entry.c:86) path=%s mode=%o   -> open(path, O_WRONLY|O_CREAT|O_EXCL, mode & 0100 ? 0777 : 0666)\n", path, mode
  continue
end
break fstat_checkout_output if $cu == 1
commands
  silent
  printf "=== STOP fstat_checkout_output (entry.c:120) fd=%d\n", fd
  continue
end
break entry.c:278 if $cu == 1
commands
  silent
  printf "=== STOP update_ce_after_write (entry.c:272), after fill_stat_cache_info: ce->name=%s\n", ce->name
  printf "    new index stat data: size=%u mtime=%u ino=%u flags=0x%x (UPTODATE=%d UPDATE_IN_BASE not yet set)\n", ce->ce_stat_data.sd_size, ce->ce_stat_data.sd_mtime.sec, ce->ce_stat_data.sd_ino, ce->ce_flags, (ce->ce_flags & 0x40000) != 0
  printf "    st (stat of the file just written): size=%ld mtime=%ld ino=%lu\n", st->st_size, st->st_mtim.tv_sec, st->st_ino
  bt 5
  continue
end
break unpack-trees.c:2085
commands
  silent
  printf "=== STOP unpack_trees (unpack-trees.c:2085) before the cache-tree check: result.cache_tree=%p", o->internal.result.cache_tree
  if o->internal.result.cache_tree != 0
    printf " root entry_count=%d subtree_nr=%d root oid=%s\n    cache_tree_fully_valid(result.cache_tree) = %d\n", o->internal.result.cache_tree->entry_count, o->internal.result.cache_tree->subtree_nr, oid_to_hex(&o->internal.result.cache_tree->oid), cache_tree_fully_valid(o->internal.result.cache_tree)
  else
    printf "\n"
  end
  continue
end
break builtin/checkout.c:940
commands
  silent
  printf "=== STOP merge_working_tree (builtin/checkout.c:940) before the second cache-tree check: cache_tree=%p", the_repository->index->cache_tree
  if the_repository->index->cache_tree != 0
    printf " root entry_count=%d subtree_nr=%d root oid=%s\n    cache_tree_fully_valid(index->cache_tree) = %d\n", the_repository->index->cache_tree->entry_count, the_repository->index->cache_tree->subtree_nr, oid_to_hex(&the_repository->index->cache_tree->oid), cache_tree_fully_valid(the_repository->index->cache_tree)
  else
    printf "\n"
  end
  continue
end
break cache_tree_update
commands
  silent
  printf "=== STOP cache_tree_update (cache-tree.c:474) flags=0x%x cache_nr=%u   [called from merge_working_tree because cache-tree is not fully valid]\n", flags, istate->cache_nr
  bt 4
  continue
end
break write_locked_index
commands
  silent
  set $cu = 2
  printf "=== STOP write_locked_index (read-cache.c:3321) flags=0x%x cache_nr=%u cache_changed=0x%x lock file=%s\n", flags, istate->cache_nr, istate->cache_changed, lock->tempfile->filename.buf
  bt 5
  continue
end
break do_write_index
commands
  silent
  printf "=== STOP do_write_index (read-cache.c:2810) tempfile=%s cache_nr=%u write_extensions=0x%x\n", tempfile->filename.buf, istate->cache_nr, write_extensions
  continue
end
break show_local_changes
commands
  silent
  printf "=== STOP show_local_changes (builtin/checkout.c:672): runs diff-index (name-status) between target commit and the new index\n"
  continue
end
break update_refs_for_switch
commands
  silent
  printf "=== STOP update_refs_for_switch (builtin/checkout.c:963) old=%s new->name=%s new->path=%s opts->quiet=%d opts->new_branch=%s\n", old_branch_info->name, new_branch_info->name, new_branch_info->path, opts->quiet, opts->new_branch
  bt 4
  continue
end
break refs_update_symref
commands
  silent
  printf "=== STOP refs_update_symref (refs.c:2383) ref=%s target=%s logmsg=%s\n", ref, target, logmsg
  bt 4
  continue
end
break ref_transaction_update
commands
  silent
  printf "=== STOP ref_transaction_update (refs.c:1399) refname=%s new_target=%s flags=0x%x msg=%s\n", refname, new_target, flags, msg
  continue
end
break lock_ref_for_update
commands
  silent
  printf "=== STOP lock_ref_for_update (refs/files-backend.c:2640) refname=%s new_target=%s head_ref=%s\n", update->refname, update->new_target, head_ref
  bt 6
  continue
end
break lock_file_timeout
commands
  silent
  printf "=== STOP lock_file_timeout (lockfile.c:104) path=%s\n", path
  if $lt <= 1
    bt 8
  end
  set $lt = $lt + 1
  continue
end
break create_symref_lock
commands
  silent
  printf "=== STOP create_symref_lock (refs/files-backend.c:2130) lock file=%s writes: 'ref: %s'\n", lock->lk.tempfile->filename.buf, target
  bt 5
  continue
end
break files_log_ref_write
commands
  silent
  printf "=== STOP files_log_ref_write (refs/files-backend.c:1940) refname=%s old=%s new=%s msg=%s flags=0x%x\n", refname, oid_to_hex(old_oid), oid_to_hex(new_oid), msg, flags
  bt 5
  continue
end
break log_ref_write_fd
commands
  silent
  printf "=== STOP log_ref_write_fd (refs/files-backend.c:1918) fd=%d : appends one line 'old new committer<TAB>msg' to the reflog\n", fd
  continue
end
break commit_lock_file
commands
  silent
  printf "=== STOP commit_lock_file (lockfile.c:206) renames %s\n", lk->tempfile->filename.buf
  bt 5
  continue
end
break remove_branch_state
commands
  silent
  printf "=== STOP remove_branch_state (branch.c:840) verbose=%d   (unlinks SQUASH_MSG, MERGE_HEAD, ... : the many failed unlink calls in strace)\n", verbose
  continue
end
run
