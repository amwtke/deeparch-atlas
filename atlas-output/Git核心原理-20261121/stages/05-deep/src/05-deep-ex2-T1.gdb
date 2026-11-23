set breakpoint pending on
set print pretty off
break cmd_branch
commands
  silent
  printf "=== STOP cmd_branch  (builtin/branch.c:709)\n"
  printf "argc=%d argv[1]=%s\n", argc, argv[1]
  bt 3
  continue
end
break create_branch
commands
  silent
  printf "=== STOP create_branch  (branch.c:596)\n"
  printf "name=%s start_name=%s force=%d clobber_head_ok=%d reflog=%d quiet=%d track=%d dry_run=%d\n", name, start_name, force, clobber_head_ok, reflog, quiet, track, dry_run
  bt 4
  continue
end
break validate_new_branchname
commands
  silent
  printf "=== STOP validate_new_branchname  (branch.c:471)\n"
  printf "name=%s force=%d\n", name, force
  bt 4
  continue
end
break check_branch_ref
commands
  silent
  printf "=== STOP check_branch_ref (refs.c:779) name=%s\n", name
  bt 4
  continue
end
break dwim_branch_start
commands
  silent
  printf "=== STOP dwim_branch_start  (branch.c:539)\n"
  printf "start_name=%s track=%d\n", start_name, track
  bt 4
  continue
end
break ref_transaction_update
commands
  silent
  printf "=== STOP ref_transaction_update  (refs.c:1399)\n"
  printf "refname=%s flags=0x%x msg=%s\n", refname, flags, msg
  printf "new_oid=%s\n", oid_to_hex(new_oid)
  printf "old_oid=%s   (null oid = the ref must not exist yet)\n", oid_to_hex(old_oid)
  bt 5
  continue
end
break ref_transaction_commit
commands
  silent
  printf "=== STOP ref_transaction_commit  (refs.c:2604)  state=%d nr=%d\n", transaction->state, transaction->nr
  bt 4
  continue
end
break files_transaction_prepare
commands
  silent
  printf "=== STOP files_transaction_prepare  (refs/files-backend.c:2903)\n"
  bt 6
  continue
end
break lock_ref_for_update
commands
  silent
  printf "=== STOP lock_ref_for_update  (refs/files-backend.c:2640) refname=%s\n", update->refname
  bt 6
  continue
end
break lock_raw_ref
commands
  silent
  printf "=== STOP lock_raw_ref  (refs/files-backend.c:699) refname=%s\n", transaction->updates[update_idx]->refname
  continue
end
break lockfile.c:104
commands
  silent
  printf "=== STOP lock_file_timeout (lockfile.c:104) path=%s flags=%d\n", path, flags
  bt 8
  continue
end
break write_ref_to_lockfile
commands
  silent
  printf "=== STOP write_ref_to_lockfile  (refs/files-backend.c:1990)\n"
  printf "ref=%s lockfile=%s oid=%s hexsz=%d\n", lock->ref_name, lock->lk.tempfile->filename.buf, oid_to_hex(oid), refs->base.repo->hash_algo->hexsz
  bt 6
  continue
end
break files_transaction_finish
commands
  silent
  printf "=== STOP files_transaction_finish  (refs/files-backend.c:3270)\n"
  bt 4
  continue
end
break parse_and_write_reflog
commands
  silent
  printf "=== STOP parse_and_write_reflog  (refs/files-backend.c:3090)\n"
  printf "old_oid(lock->old_oid)=%s new=%s msg=%s\n", oid_to_hex(&lock->old_oid), oid_to_hex(&update->new_oid), update->msg
  bt 5
  continue
end
break files_log_ref_write
commands
  silent
  printf "=== STOP files_log_ref_write  (refs/files-backend.c:1940)\n"
  printf "refname=%s old=%s new=%s flags=0x%x msg=%s\n", refname, oid_to_hex(old_oid), oid_to_hex(new_oid), flags, msg
  bt 6
  continue
end
break log_ref_setup
commands
  silent
  printf "=== STOP log_ref_setup  (refs/files-backend.c:1844) refname=%s force_create=%d\n", refname, force_create
  continue
end
break log_ref_write_fd
commands
  silent
  printf "=== STOP log_ref_write_fd  (refs/files-backend.c:1918) fd=%d\n", fd
  printf "old=%s new=%s msg=%s\n", oid_to_hex(old_oid), oid_to_hex(new_oid), msg
  bt 6
  continue
end
break commit_ref
commands
  silent
  printf "=== STOP commit_ref  (refs/files-backend.c:1795) ref=%s\n", lock->ref_name
  bt 5
  continue
end
break commit_lock_file
commands
  silent
  printf "=== STOP commit_lock_file  (lockfile.c:206) path=%s\n", lk->tempfile->filename.buf
  bt 6
  continue
end
run
