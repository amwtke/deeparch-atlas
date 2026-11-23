# 例一 c: 单独重放 git receive-pack <远端目录> , stdin = strace 录下的 573 字节 (命令 + flush + pack)
set breakpoint pending on
set print pretty on
set print frame-arguments scalars
set follow-fork-mode parent
set detach-on-fork on

break cmd_receive_pack
commands
  silent
  printf "\n=== STOP cmd_receive_pack (builtin/receive-pack.c:2578)\n"
  bt 3
  printf "  argc=%d argv[0]=%s\n", argc, argv[0]
  continue
end

break write_head_info
commands
  silent
  printf "\n=== STOP write_head_info (先把自己的 ref 通告给发送端)\n"
  continue
end

break builtin/receive-pack.c:show_ref
commands
  silent
  printf "\n=== STOP show_ref  path=%s oid=%s\n", path, oid_to_hex(oid)
  continue
end

break read_head_info
commands
  silent
  printf "\n=== STOP read_head_info (读发送端的更新命令)\n"
  bt 3
  continue
end

break builtin/receive-pack.c:queue_command
commands
  silent
  printf "\n=== STOP queue_command  linelen=%d line(到第一个 NUL 为止)=%s\n", linelen, line
  printf "  能力串(第一个 NUL 之后): %s\n", line + 82 + 16
  continue
end

break unpack_with_sideband
commands
  silent
  printf "\n=== STOP unpack_with_sideband  use_sideband=%d\n", use_sideband
  continue
end

break receive-pack.c:2317
commands
  silent
  printf "\n=== STOP receive-pack.c:2317 unpack() 里, 准备建隔离目录之前\n"
  printf "  hdr.hdr_signature=0x%x hdr.hdr_version(网络序)=0x%x hdr.hdr_entries(网络序)=0x%x\n", hdr.hdr_signature, hdr.hdr_version, hdr.hdr_entries
  printf "  对象数(主机序)=%u   unpack_limit=%d (receive_unpack_limit=%d transfer_unpack_limit=%d)\n", ((hdr.hdr_entries & 0xff) << 24) | ((hdr.hdr_entries & 0xff00) << 8) | ((hdr.hdr_entries >> 8) & 0xff00) | (hdr.hdr_entries >> 24), unpack_limit, receive_unpack_limit, transfer_unpack_limit
  continue
end

break tmp_objdir_create
commands
  silent
  printf "\n=== STOP tmp_objdir_create  prefix=%s  r->objects->sources->path=%s\n", prefix, r->objects->sources->path
  bt 3
  continue
end

break receive-pack.c:2332
commands
  silent
  printf "\n=== STOP receive-pack.c:2332 判断 unpack-objects 还是 index-pack\n"
  printf "  child.env (传给子进程, 指向隔离目录):\n"
  set $i = 0
  while $i < child.env.nr
    printf "    %s\n", child.env.v[$i]
    set $i = $i + 1
  end
  printf "  条件: 对象数 %u < unpack_limit %d ?\n", ((hdr.hdr_entries & 0xff) << 24) | ((hdr.hdr_entries & 0xff00) << 8) | ((hdr.hdr_entries >> 8) & 0xff00) | (hdr.hdr_entries >> 24), unpack_limit
  continue
end

break start_command
commands
  silent
  printf "\n=== STOP start_command  git_cmd=%d use_shell=%d\n", cmd->git_cmd, cmd->use_shell
  set $i = 0
  while $i < cmd->args.nr
    printf "  args[%d]=%s\n", $i, cmd->args.v[$i]
    set $i = $i + 1
  end
  set $i = 0
  while $i < cmd->env.nr
    printf "  env[%d]=%s\n", $i, cmd->env.v[$i]
    set $i = $i + 1
  end
  bt 5
  continue
end

break builtin/receive-pack.c:execute_commands
commands
  silent
  printf "\n=== STOP execute_commands  unpacker_error=%s skip_connectivity_check=%d\n", unpacker_error ? unpacker_error : "(null: unpack 成功)", skip_connectivity_check
  continue
end

break check_connected
commands
  silent
  printf "\n=== STOP check_connected (connected.c:25)  opt->exclude_hidden_refs_section=%s opt->env 数组:\n", opt->exclude_hidden_refs_section
  set $i = 0
  while opt->env && opt->env[$i]
    printf "    %s\n", opt->env[$i]
    set $i = $i + 1
  end
  bt 3
  continue
end

break builtin/receive-pack.c:run_receive_hook
commands
  silent
  printf "\n=== STOP run_receive_hook  hook_name=%s (没有安装 hook, 会直接返回 0)\n", hook_name
  continue
end

break tmp_objdir_migrate
commands
  silent
  printf "\n=== STOP tmp_objdir_migrate  t->path=%s (把隔离目录里的对象搬进正式 objects/)\n", t->path.buf
  bt 3
  continue
end

break builtin/receive-pack.c:update
commands
  silent
  printf "\n=== STOP update (receive-pack.c:1464)  ref_name=%s old=%s new=%s\n", cmd->ref_name, oid_to_hex(&cmd->old_oid), oid_to_hex(&cmd->new_oid)
  bt 4
  continue
end

break ref_transaction_update
commands
  silent
  printf "\n=== STOP ref_transaction_update  refname=%s new=%s old=%s msg=%s\n", refname, new_oid ? oid_to_hex(new_oid) : "(null)", old_oid ? oid_to_hex(old_oid) : "(null)", msg ? msg : "(null)"
  continue
end

break ref_transaction_commit
commands
  silent
  printf "\n=== STOP ref_transaction_commit\n"
  bt 5
  continue
end

break write_ref_to_lockfile
commands
  silent
  printf "\n=== STOP write_ref_to_lockfile  ref=%s new=%s old=%s lockfile=%s\n", lock->ref_name, oid_to_hex(oid), oid_to_hex(&lock->old_oid), lock->lk.tempfile->filename.buf
  bt 8
  continue
end

break files_log_ref_write
commands
  silent
  printf "\n=== STOP files_log_ref_write  refname=%s flags=%d (bare 仓库默认不写 reflog, 看 log_ref_setup 是否真的开文件)\n", refname, flags
  continue
end

break commit_ref
commands
  silent
  printf "\n=== STOP commit_ref  lock=%s\n", lock->lk.tempfile->filename.buf
  continue
end

break builtin/receive-pack.c:report_v2
commands
  silent
  printf "\n=== STOP report_v2  unpack_status=%s\n", unpack_status ? unpack_status : "(null=ok)"
  continue
end

break run_update_post_hook
commands
  silent
  printf "\n=== STOP run_update_post_hook\n"
  continue
end

run receive-pack /home/lima.guest/lab/deep/ex1/runs/gdb-recv/remote.git < /home/lima.guest/lab/deep/ex1/rec/request.bin > /home/lima.guest/lab/deep/ex1/rec/recv.stdout
