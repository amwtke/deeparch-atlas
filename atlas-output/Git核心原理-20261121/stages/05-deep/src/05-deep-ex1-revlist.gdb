# 例一 c: 单独重放接收端的连通性检查: git rev-list --objects --stdin --not --exclude-hidden=receive --all --quiet --alternate-refs
set breakpoint pending on
set print pretty on
set print frame-arguments scalars

break cmd_rev_list
commands
  silent
  printf "\n=== STOP cmd_rev_list (builtin/rev-list.c)\n"
  set $i = 0
  while $i < argc
    printf "  argv[%d]=%s\n", $i, argv[$i]
    set $i = $i + 1
  end
  printf "  GIT_OBJECT_DIRECTORY=%s\n  GIT_ALTERNATE_OBJECT_DIRECTORIES=%s\n", (char*)getenv("GIT_OBJECT_DIRECTORY"), (char*)getenv("GIT_ALTERNATE_OBJECT_DIRECTORIES")
  continue
end

break handle_revision_arg
commands
  silent
  printf "\n=== STOP handle_revision_arg  arg=%s flags=0x%x\n", arg, flags
  continue
end

break builtin/rev-list.c:show_commit
commands
  silent
  printf "\n=== STOP rev-list show_commit  %s\n", oid_to_hex(&commit->object.oid)
  continue
end

break builtin/rev-list.c:finish_object
commands
  silent
  printf "\n=== STOP finish_object  oid=%s type=%d(1=commit 2=tree 3=blob) name=\"%s\"  (--quiet 下只检查对象是否存在)\n", oid_to_hex(&obj->oid), obj->type, name
  continue
end

break builtin/rev-list.c:show_object
commands
  silent
  printf "\n=== STOP rev-list show_object  %s name=\"%s\"\n", oid_to_hex(&obj->oid), name
  continue
end

run rev-list --objects --stdin --not --exclude-hidden=receive --all --quiet --alternate-refs < /home/lima.guest/lab/deep/ex1/rec/revlist.in
