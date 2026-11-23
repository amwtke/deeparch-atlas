set breakpoint pending on
break do_write_index
commands
  silent
  printf "=== STOP do_write_index: lock is held\n"
  shell ls -l .git/index.lock
  printf "--- call exit(3) inside the process: runs atexit handlers (remove_tempfiles_on_exit)\n"
  call (void)exit(3)
  printf "(this line is not reached if the process exits)\n"
end
run
