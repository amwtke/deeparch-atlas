set breakpoint pending on
break format_object_header
commands
  silent
  printf "=== STOP format_object_header  type=%d objsize=%lu name=%s\n", type, (unsigned long)objsize, type_name(type)
  bt 8
  continue
end
break write_loose_object
commands
  silent
  printf "=== STOP write_loose_object  hdrlen=%d len=%lu oid=%s\n", hdrlen, len, oid_to_hex(oid)
  printf "hdr as string: %s\n", hdr
  x/12xb hdr
  p flags
  bt 8
  continue
end
run
