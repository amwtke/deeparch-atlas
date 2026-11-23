set breakpoint pending on
set $n = 0
break refs_resolve_ref_unsafe
commands
  silent
  printf "=== STOP refs_resolve_ref_unsafe refname=%s resolve_flags=0x%x\n", refname, resolve_flags
  bt 5
  continue
end
break files_read_raw_ref
commands
  silent
  printf "=== STOP files_read_raw_ref refname=%s\n", refname
  bt 4
  continue
end
break parse_loose_ref_contents
commands
  silent
  set $n = $n + 1
  printf "=== STOP parse_loose_ref_contents (read #%d)  file content = [%s]\n", $n, buf
  bt 3
  if $n == 2
    printf "# two loose reads are enough (HEAD, then refs/heads/main); removing breakpoints, the rest is DWIM noise\n"
    delete
  end
  continue
end
run
