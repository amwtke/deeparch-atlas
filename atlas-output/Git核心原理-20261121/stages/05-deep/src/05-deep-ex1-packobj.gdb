# 例一 c/d: 单独重放 push 里发送端启动的 git pack-objects (stdin 用 strace 录下的 83 字节)
set breakpoint pending on
set print pretty on
set print frame-arguments scalars

break cmd_pack_objects
commands
  silent
  printf "\n=== STOP cmd_pack_objects (builtin/pack-objects.c)  argc=%d\n", argc
  set $i = 0
  while $i < argc
    printf "  argv[%d]=%s\n", $i, argv[$i]
    set $i = $i + 1
  end
  continue
end

break get_object_list
commands
  silent
  printf "\n=== STOP get_object_list (从 stdin 读修订, 再遍历)  pack_to_stdout=%d thin=%d allow_ofs_delta=%d\n", pack_to_stdout, thin, allow_ofs_delta
  bt 3
  continue
end

break handle_revision_arg
commands
  silent
  printf "\n=== STOP handle_revision_arg  arg=%s flags=0x%x (UNINTERESTING=0x%x, 即带 ^ 的是对方已有)\n", arg, flags, 1<<2
  continue
end

break mark_edges_uninteresting
commands
  silent
  printf "\n=== STOP mark_edges_uninteresting (把不感兴趣的提交的树标成'对方已有', thin=%d 时记录边界)\n", thin
  continue
end

break builtin/pack-objects.c:show_edge
commands
  silent
  printf "\n=== STOP show_edge  边界提交=%s (thin pack: 它的树里的对象可作为 delta 基)\n", oid_to_hex(&commit->object.oid)
  continue
end

break builtin/pack-objects.c:add_preferred_base
commands
  silent
  printf "\n=== STOP add_preferred_base  oid=%s\n", oid_to_hex(oid)
  continue
end

break builtin/pack-objects.c:show_commit
commands
  silent
  printf "\n=== STOP show_commit  commit=%s\n", oid_to_hex(&commit->object.oid)
  continue
end

break builtin/pack-objects.c:show_object
commands
  silent
  printf "\n=== STOP show_object  oid=%s type=%d(2=tree 3=blob) name=\"%s\"\n", oid_to_hex(&obj->oid), obj->type, name
  continue
end

break builtin/pack-objects.c:add_object_entry
commands
  silent
  printf "\n=== STOP add_object_entry  oid=%s type=%d exclude=%d name=\"%s\"\n", oid_to_hex(oid), type, exclude, name ? name : "(null)"
  continue
end

break builtin/pack-objects.c:create_object_entry
commands
  silent
  printf "\n=== STOP create_object_entry  oid=%s type=%d exclude(=preferred_base,不会被写出)=%d  found_pack=%p\n", oid_to_hex(oid), type, exclude, found_pack
  continue
end

break prepare_pack
commands
  silent
  printf "\n=== STOP prepare_pack  window=%d depth=%d  to_pack.nr_objects=%u nr_result=%u (nr_result=真正要写的个数)\n", window, depth, to_pack.nr_objects, nr_result
  continue
end

break try_delta
commands
  silent
  printf "\n=== STOP try_delta (有对象对被拿来试 delta)\n"
  continue
end

break write_pack_file
commands
  silent
  printf "\n=== STOP write_pack_file  nr_result=%u pack_to_stdout=%d\n", nr_result, pack_to_stdout
  bt 3
  continue
end

break builtin/pack-objects.c:write_object
commands
  silent
  printf "\n=== STOP write_object  oid=%s write_offset=%ld preferred_base=%u\n", oid_to_hex(&entry->idx.oid), write_offset, entry->preferred_base
  continue
end

break finish_tmp_packfile
commands
  silent
  printf "\n=== STOP finish_tmp_packfile (只有写到文件时才会走; pack 走 stdout 时不应该到这里)\n"
  continue
end

run pack-objects --all-progress-implied --revs --stdout --thin --delta-base-offset -q < /home/lima.guest/lab/deep/ex1/rec/packobj.in > /home/lima.guest/lab/deep/ex1/rec/pack.gdbrun
