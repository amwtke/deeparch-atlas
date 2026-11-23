set breakpoint pending on
set print frame-arguments none
break cmd_rebase
commands
  silent
  printf "=== cmd_rebase\n"
  bt 7
  continue
end
break run_sequencer_rebase
commands
  silent
  printf "=== run_sequencer_rebase\n"
  bt 7
  continue
end
break complete_action
commands
  silent
  printf "=== complete_action\n"
  bt 7
  continue
end
break pick_commits
commands
  silent
  printf "=== pick_commits\n"
  bt 7
  continue
end
break do_pick_commit
commands
  silent
  printf "=== do_pick_commit\n"
  bt 7
  continue
end
break do_recursive_merge
commands
  silent
  printf "=== do_recursive_merge\n"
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
break write_locked_index
commands
  silent
  printf "=== write_locked_index\n"
  bt 7
  continue
end
run
