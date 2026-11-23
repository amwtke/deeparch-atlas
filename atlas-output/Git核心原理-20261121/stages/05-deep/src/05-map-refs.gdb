set breakpoint pending on
break files_ref_store_init
commands
  silent
  printf "=== STOP files_ref_store_init (lazily creating the ref store)\n"
  bt 8
  continue
end
break ref_transaction_commit
commands
  silent
  printf "=== STOP ref_transaction_commit\n"
  bt 5
  printf "transaction->nr=%zu state=%d flags=%u  ref_store->be->name=%s\n", transaction->nr, transaction->state, transaction->flags, transaction->ref_store->be->name
  printf "update[0]: refname=%s flags=0x%x msg=%s\n", transaction->updates[0]->refname ? transaction->updates[0]->refname : transaction->refnames.items[0].string, transaction->updates[0]->flags, transaction->updates[0]->msg
  printf "update[0]: new_oid=%s old_oid=%s\n", oid_to_hex(&transaction->updates[0]->new_oid), oid_to_hex(&transaction->updates[0]->old_oid)
  p *transaction->updates[0]
  continue
end
break lock_ref_for_update
commands
  silent
  printf "=== STOP lock_ref_for_update\n"
  bt 6
  continue
end
break lock_raw_ref
commands
  silent
  printf "=== STOP lock_raw_ref (takes refs/heads/x.lock with O_CREAT|O_EXCL)\n"
  bt 6
  continue
end
break write_ref_to_lockfile
commands
  silent
  printf "=== STOP write_ref_to_lockfile (writes '<hex>\\n' into refs/heads/x.lock)\n"
  bt 8
  printf "lock->ref_name=%s  lock path=%s  oid=%s\n", lock->ref_name, get_tempfile_path(lock->lk.tempfile), oid_to_hex(oid)
  continue
end
break log_ref_write_fd
commands
  silent
  printf "=== STOP log_ref_write_fd (formats one reflog line)\n"
  bt 8
  printf "old=%s\nnew=%s\ncommitter=%s\nmsg=%s\n", oid_to_hex(old_oid), oid_to_hex(new_oid), committer ? committer : "(null: git_committer_info(0) will be used)", msg
  continue
end
break rename_tempfile
commands
  silent
  printf "=== STOP rename_tempfile  from=%s  to=%s\n", (*tempfile_p)->filename.buf, path
  bt 8
  continue
end
break files_transaction_finish
commands
  silent
  printf "=== STOP files_transaction_finish\n"
  bt 5
  continue
end
break parse_and_write_reflog
commands
  silent
  printf "=== STOP parse_and_write_reflog (finish phase, before the loose ref is renamed)\n"
  bt 4
  continue
end
break commit_ref
commands
  silent
  printf "=== STOP commit_ref\n"
  bt 5
  continue
end
break files_transaction_prepare
commands
  silent
  printf "=== STOP files_transaction_prepare\n"
  bt 5
  continue
end
run
