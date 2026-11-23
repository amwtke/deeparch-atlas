set breakpoint pending on
set print frame-arguments none
break cmd_commit
commands
  silent
  printf "=== cmd_commit\n"
  bt 7
  continue
end
break repo_read_index_preload
commands
  silent
  printf "=== repo_read_index_preload\n"
  bt 7
  continue
end
break cache_tree_update
commands
  silent
  printf "=== cache_tree_update\n"
  bt 7
  continue
end
break write_index_as_tree
commands
  silent
  printf "=== write_index_as_tree\n"
  bt 7
  continue
end
break commit_tree_extended
commands
  silent
  printf "=== commit_tree_extended\n"
  bt 7
  continue
end
break odb_write_object_ext
commands
  silent
  printf "=== odb_write_object_ext\n"
  bt 7
  continue
end
break ref_transaction_commit
commands
  silent
  printf "=== ref_transaction_commit\n"
  bt 7
  continue
end
break run_commit_hook
commands
  silent
  printf "=== run_commit_hook\n"
  bt 7
  continue
end
break write_locked_index
commands
  silent
  printf "=== write_locked_index\n"
  bt 7
  continue
end
run
