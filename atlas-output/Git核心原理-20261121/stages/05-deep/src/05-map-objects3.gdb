set breakpoint pending on
break lookup_blob
commands
  silent
  printf "=== STOP lookup_blob oid=%s\n", oid_to_hex(oid)
  bt 4
  continue
end
break parse_blob_buffer
commands
  silent
  printf "=== STOP parse_blob_buffer (blob.c): parsed before=%d\n", item->object.parsed
  bt 5
  p *item
  continue
end
break tree.c:183
commands
  silent
  printf "=== STOP parse_tree_buffer (tree.c:183)\n"
  bt 6
  printf "oid=%s  size=%lu  parsed=%d  buffer=%p\n", oid_to_hex(&item->object.oid), size, item->object.parsed, item->buffer
  p *item
  x/40xb item->buffer
  continue
end
run
