set breakpoint pending on
set print frame-arguments none
break cmd_merge
commands
  silent
  printf "=== cmd_merge\n"
  bt 7
  continue
end
break try_merge_strategy
commands
  silent
  printf "=== try_merge_strategy\n"
  bt 7
  continue
end
break merge_ort_recursive
commands
  silent
  printf "=== merge_ort_recursive\n"
  bt 7
  continue
end
break merge_ort_nonrecursive
commands
  silent
  printf "=== merge_ort_nonrecursive\n"
  bt 7
  continue
end
break merge_incore_nonrecursive
commands
  silent
  printf "=== merge_incore_nonrecursive\n"
  bt 7
  continue
end
break merge_switch_to_result
commands
  silent
  printf "=== merge_switch_to_result\n"
  bt 7
  continue
end
break unpack_trees
commands
  silent
  printf "=== unpack_trees\n"
  bt 7
  continue
end
break checkout_entry
commands
  silent
  printf "=== checkout_entry\n"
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
break write_locked_index
commands
  silent
  printf "=== write_locked_index\n"
  bt 7
  continue
end
break commit_tree
commands
  silent
  printf "=== commit_tree\n"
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
run
