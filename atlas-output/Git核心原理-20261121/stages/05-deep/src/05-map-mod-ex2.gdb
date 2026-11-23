set breakpoint pending on
set print frame-arguments none
break cmd_checkout
commands
  silent
  printf "=== cmd_checkout\n"
  bt 7
  continue
end
break checkout_branch
commands
  silent
  printf "=== checkout_branch\n"
  bt 7
  continue
end
break switch_branches
commands
  silent
  printf "=== switch_branches\n"
  bt 7
  continue
end
break merge_working_tree
commands
  silent
  printf "=== merge_working_tree\n"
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
break twoway_merge
commands
  silent
  printf "=== twoway_merge\n"
  bt 7
  continue
end
break check_updates
commands
  silent
  printf "=== check_updates\n"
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
break write_locked_index
commands
  silent
  printf "=== write_locked_index\n"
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
