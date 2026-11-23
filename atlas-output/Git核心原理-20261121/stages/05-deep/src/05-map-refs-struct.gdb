set breakpoint pending on
break ref_transaction_commit
commands
  silent
  printf "=== STOP ref_transaction_commit: inspect the ref store\n"
  set $rs = (struct files_ref_store *)transaction->ref_store
  printf "base.be=%p (&refs_be_files=%p) name=%s\n", $rs->base.be, &refs_be_files, $rs->base.be->name
  printf "base.gitdir=%s  gitcommondir=%s\n", $rs->base.gitdir, $rs->gitcommondir
  printf "log_all_ref_updates=%d prefer_symlink_refs=%d store_flags=0x%x\n", $rs->log_all_ref_updates, $rs->prefer_symlink_refs, $rs->store_flags
  printf "loose=%p  packed_ref_store=%p  packed be name=%s\n", $rs->loose, $rs->packed_ref_store, $rs->packed_ref_store->be->name
  printf "the_repository->refs_private=%p  == $rs? %d\n", the_repository->refs_private, the_repository->refs_private == (struct ref_store *)$rs
  p *$rs
  p *transaction
  continue
end
run
