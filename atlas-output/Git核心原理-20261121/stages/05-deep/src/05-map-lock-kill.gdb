set breakpoint pending on
break do_write_index
commands
  silent
  printf "=== STOP do_write_index: lock is held\n"
  shell ls -l .git/index.lock
  printf "--- now deliver SIGKILL (cannot be caught, no handler runs)\n"
  signal SIGKILL
end
run
