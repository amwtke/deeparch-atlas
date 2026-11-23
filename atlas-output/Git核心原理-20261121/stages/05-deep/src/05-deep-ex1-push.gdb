# 例一 c: git push origin main, 本地一侧 (git push 进程)。receive-pack 是子进程, gdb 默认不跟, 另见 05-deep-ex1-recv.gdb
set breakpoint pending on
set print pretty on
set print frame-arguments scalars
set follow-fork-mode parent
set detach-on-fork on

break cmd_push
commands
  silent
  printf "\n=== STOP cmd_push (builtin/push.c)\n"
  bt 3
  printf "argc=%d argv[1]=%s argv[2]=%s\n", argc, argv[1], argv[2]
  continue
end

break do_push
commands
  silent
  printf "\n=== STOP do_push  flags=0x%x remote=%s remote->url.v[0]=%s\n", flags, remote->name, remote->url.v[0]
  bt 3
  continue
end

break push_with_options
commands
  silent
  printf "\n=== STOP push_with_options  transport->url=%s\n", transport->url
  continue
end

break transport_push
commands
  silent
  printf "\n=== STOP transport_push (transport.c)\n"
  bt 4
  continue
end

break git_connect
commands
  silent
  printf "\n=== STOP git_connect  url=%s prog=%s flags=%u\n", url, prog, flags
  bt 6
  continue
end

break start_command
commands
  silent
  printf "\n=== STOP start_command  git_cmd=%d use_shell=%d stdin_fd=%d(-1=新建管道) out=%d\n", cmd->git_cmd, cmd->use_shell, cmd->in, cmd->out
  set $i = 0
  while $i < cmd->args.nr
    printf "  args[%d]=%s\n", $i, cmd->args.v[$i]
    set $i = $i + 1
  end
  bt 6
  continue
end

# transport.c:1417 = get_refs_list 返回之后: remote_refs 是对方通告的 ref 表 (还没和本地 ref 配对)
break transport.c:1417
commands
  silent
  printf "\n=== STOP transport.c:1417 对方通告的 ref (remote_refs, 刚从 get_refs_list 返回)\n"
  set $r = remote_refs
  while $r
    printf "  name=%s old_oid=%s\n", $r->name, oid_to_hex(&$r->old_oid)
    set $r = $r->next
  end
  continue
end

break git_transport_push
commands
  silent
  printf "\n=== STOP git_transport_push (transport.c:898)\n"
  bt 5
  continue
end

break send_pack
commands
  silent
  printf "\n=== STOP send_pack (send-pack.c:489)\n"
  bt 8
  printf "args: use_thin_pack=%u use_ofs_delta=%u quiet=%u progress=%u dry_run=%u atomic=%u stateless_rpc=%u\n", args->use_thin_pack, args->use_ofs_delta, args->quiet, args->progress, args->dry_run, args->atomic, args->stateless_rpc
  printf "fd[0](读对方)=%d fd[1](写对方)=%d\n", fd[0], fd[1]
  printf "对方通告的能力串 server_capabilities_v1=%s\n", server_capabilities_v1
  printf "配对后的 remote_refs (old=对方现有, new=本地要推的):\n"
  set $r = remote_refs
  while $r
    printf "  name=%s old_oid=%s new_oid=%s status=%d deletion=%d\n", $r->name, oid_to_hex(&$r->old_oid), oid_to_hex(&$r->new_oid), $r->status, $r->deletion
    set $r = $r->next
  end
  continue
end

# send-pack.c:702 = 要发给对方的 "更新命令" 已经拼进 req_buf, 马上 write
break send-pack.c:702
commands
  silent
  printf "\n=== STOP send-pack.c:702 即将把更新命令写给对方 (pkt-line 格式)\n"
  printf "req_buf.len=%lu\n", (unsigned long)req_buf.len
  printf "cap_buf(能力串)=\"%s\"\n", cap_buf.buf
  printf "req_buf 前半段(到第一个 NUL 为止): "
  x/s req_buf.buf
  printf "第一个 NUL 之后(能力串在命令行里的位置 = 4+40+1+40+1+len(refs/heads/main)=15 +1):\n"
  x/s req_buf.buf+102
  printf "req_buf 最后 4 个字节 (是能力串的结尾 'inux', 说明 flush 包 0000 不在 req_buf 里, write 之后由 packet_flush 另发):\n"
  x/4cb req_buf.buf+req_buf.len-4
  continue
end

break feed_object
commands
  silent
  printf "\n=== STOP feed_object (send-pack.c:45)  oid=%s negative=%d  (negative=1 表示写成 ^<oid>, 对方已有; 先判断本地是否有这个对象)\n", oid_to_hex(oid), negative
  continue
end

break pack_objects
commands
  silent
  printf "\n=== STOP pack_objects (send-pack.c:58)\n"
  bt 4
  continue
end

break send-pack.c:735
commands
  silent
  printf "\n=== STOP send-pack.c:735 pack_objects 失败后的 receive_status (正常路径不会到这里)\n"
  continue
end

break receive_status
commands
  silent
  printf "\n=== STOP receive_status (send-pack.c:164)  读取对方的 unpack 状态和每个 ref 的结果\n"
  bt 3
  continue
end

break receive_unpack_status
commands
  silent
  printf "\n=== STOP receive_unpack_status\n"
  continue
end

break transport_update_tracking_ref
commands
  silent
  printf "\n=== STOP transport_update_tracking_ref  ref->name=%s ref->old_oid=%s ref->new_oid=%s status=%d\n", ref->name, oid_to_hex(&ref->old_oid), oid_to_hex(&ref->new_oid), ref->status
  bt 3
  continue
end

break ref_transaction_update
commands
  silent
  printf "\n=== STOP ref_transaction_update  refname=%s new=%s old=%s msg=%s\n", refname, new_oid ? oid_to_hex(new_oid) : "(null)", old_oid ? oid_to_hex(old_oid) : "(null)", msg ? msg : "(null)"
  bt 5
  continue
end

break write_ref_to_lockfile
commands
  silent
  printf "\n=== STOP write_ref_to_lockfile  ref=%s new=%s old=%s lockfile=%s\n", lock->ref_name, oid_to_hex(oid), oid_to_hex(&lock->old_oid), lock->lk.tempfile->filename.buf
  continue
end

break files_log_ref_write
commands
  silent
  printf "\n=== STOP files_log_ref_write  refname=%s old=%s new=%s msg=%s\n", refname, oid_to_hex(old_oid), oid_to_hex(new_oid), msg
  continue
end

run
