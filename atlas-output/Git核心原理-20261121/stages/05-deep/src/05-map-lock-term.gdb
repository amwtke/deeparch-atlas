set breakpoint pending on
break create_tempfile_mode
commands
  silent
  printf "=== STOP create_tempfile_mode  path=%s mode=0%o\n", path, mode
  bt 7
  continue
end
break do_write_index
commands
  silent
  printf "=== STOP do_write_index: the new index is about to be written into the lock file\n"
  bt 6
  printf "lock path=%s  fd=%d  owner pid=%d\n", tempfile->filename.buf, tempfile->fd, tempfile->owner
  p *tempfile
  printf "--- ls of .git while the lock is held\n"
  shell ls -l .git/index .git/index.lock
  printf "--- now deliver SIGTERM to the process (tempfile.c installed a handler through sigchain_push_common)\n"
  signal SIGTERM
end
break remove_tempfiles_on_signal
commands
  silent
  printf "=== STOP remove_tempfiles_on_signal  signo=%d  (the handler runs; it unlinks every active tempfile this pid owns, then re-raises)\n", signo
  bt 4
  continue
end
handle SIGTERM nostop print pass
run
