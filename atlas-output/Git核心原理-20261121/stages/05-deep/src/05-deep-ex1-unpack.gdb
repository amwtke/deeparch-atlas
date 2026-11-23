# 例一 c: 单独重放接收端启动的 git unpack-objects (stdin = pack 去掉前 12 字节, 环境变量指向隔离目录)
set breakpoint pending on
set print pretty on
set print frame-arguments scalars

break cmd_unpack_objects
commands
  silent
  printf "\n=== STOP cmd_unpack_objects (builtin/unpack-objects.c)\n"
  set $i = 0
  while $i < argc
    printf "  argv[%d]=%s\n", $i, argv[$i]
    set $i = $i + 1
  end
  printf "  GIT_OBJECT_DIRECTORY=%s\n  GIT_ALTERNATE_OBJECT_DIRECTORIES=%s\n  GIT_QUARANTINE_PATH=%s\n", (char*)getenv("GIT_OBJECT_DIRECTORY"), (char*)getenv("GIT_ALTERNATE_OBJECT_DIRECTORIES"), (char*)getenv("GIT_QUARANTINE_PATH")
  continue
end

break unpack_all
commands
  silent
  printf "\n=== STOP unpack_all (进入时 nr_objects 还没赋值, 函数里才从 --pack_header=2,4 的头取出)\n"
  continue
end

break builtin/unpack-objects.c:unpack_one
commands
  silent
  printf "\n=== STOP unpack_one  nr=%u (共 nr_objects=%u 个)\n", nr, nr_objects
  continue
end

break unpack_non_delta_entry
commands
  silent
  printf "\n=== STOP unpack_non_delta_entry  type=%d size=%lu dry_run=%d\n", type, size, dry_run
  bt 4
  continue
end

break builtin/unpack-objects.c:write_object
commands
  silent
  printf "\n=== STOP write_object (unpack-objects.c)  nr=%u type=%d size=%lu\n", nr, type, size
  continue
end

break odb_write_object_ext
commands
  silent
  printf "\n=== STOP odb_write_object_ext  type=%d len=%lu  odb->sources->path=%s\n", type, len, odb->sources->path
  continue
end

break odb_write_object_stream
commands
  silent
  printf "\n=== STOP odb_write_object_stream  len=%lu odb->sources->path=%s\n", len, odb->sources->path
  continue
end

break write_loose_object
commands
  silent
  printf "\n=== STOP write_loose_object  hdr=\"%s\" oid=%s\n", hdr, oid_to_hex(oid)
  continue
end

break finalize_object_file_flags
commands
  silent
  printf "\n=== STOP finalize_object_file_flags\n  tmpfile =%s\n  filename=%s\n", tmpfile, filename
  continue
end

run unpack-objects --pack_header=2,4 -q < /home/lima.guest/lab/deep/ex1/rec/unpack.in
