set breakpoint pending on
set print frame-arguments none
break cmd_add
commands
  silent
  printf "=== cmd_add\n"
  bt 7
  continue
end
break repo_hold_locked_index
commands
  silent
  printf "=== repo_hold_locked_index\n"
  bt 7
  continue
end
break fill_directory
commands
  silent
  printf "=== fill_directory\n"
  bt 7
  continue
end
break add_file_to_index
commands
  silent
  printf "=== add_file_to_index\n"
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
run
