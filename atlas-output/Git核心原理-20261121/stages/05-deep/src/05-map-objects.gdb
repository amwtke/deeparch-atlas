set breakpoint pending on
break create_object
commands
  silent
  printf "=== STOP create_object  oid=%s  type(set by alloc_*_node)=%d  nr_objs(before)=%d obj_hash_size=%d\n", oid_to_hex(oid), ((struct object *)o)->type, r->parsed_objects->nr_objs, r->parsed_objects->obj_hash_size
  bt 5
  continue
end
break commit.c:545
commands
  silent
  printf "=== STOP parse_commit_buffer done (commit.c:545, just before return 0)\n"
  bt 8
  printf "item=%p\n", item
  p *item
  p item->object
  printf "oid=%s  type=%d(1=OBJ_COMMIT)  parsed=%d  flags=0x%x\n", oid_to_hex(&item->object.oid), item->object.type, item->object.parsed, item->object.flags
  printf "date=%ld\n", (long)item->date
  printf "tree: maybe_tree=%p  tree oid=%s\n", item->maybe_tree, item->maybe_tree ? oid_to_hex(&item->maybe_tree->object.oid) : "(null)"
  p *item->maybe_tree
  printf "parents list head=%p\n", item->parents
  if item->parents
    p *item->parents
    printf "parent[0] oid=%s parsed=%d\n", oid_to_hex(&item->parents->item->object.oid), item->parents->item->object.parsed
  end
  continue
end
break tree.c:183
commands
  silent
  printf "=== STOP parse_tree_buffer (tree.c:183, parsed=1 and buffer/size stored)\n"
  bt 6
  printf "oid=%s  size=%lu  parsed=%d  buffer=%p\n", oid_to_hex(&item->object.oid), size, item->object.parsed, item->buffer
  p *item
  x/48xb item->buffer
  continue
end
run
