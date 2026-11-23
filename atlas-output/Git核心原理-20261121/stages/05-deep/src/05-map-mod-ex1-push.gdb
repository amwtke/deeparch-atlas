set breakpoint pending on
set print frame-arguments none
break cmd_push
commands
  silent
  printf "=== cmd_push\n"
  bt 7
  continue
end
break transport_get
commands
  silent
  printf "=== transport_get\n"
  bt 7
  continue
end
break transport_push
commands
  silent
  printf "=== transport_push\n"
  bt 7
  continue
end
break git_transport_push
commands
  silent
  printf "=== git_transport_push\n"
  bt 7
  continue
end
break git_connect
commands
  silent
  printf "=== git_connect\n"
  bt 7
  continue
end
break send_pack
commands
  silent
  printf "=== send_pack\n"
  bt 7
  continue
end
break get_remote_heads
commands
  silent
  printf "=== get_remote_heads\n"
  bt 7
  continue
end
break finish_connect
commands
  silent
  printf "=== finish_connect\n"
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
