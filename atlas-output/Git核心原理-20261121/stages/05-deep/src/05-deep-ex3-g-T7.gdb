# ex3 T7: git merge-tree --write-tree --merge-base=... 的调试器追踪
set breakpoint pending on
set print pretty off
break cmd_merge_tree
commands
  silent
  printf "=== [1] cmd_merge_tree 入口 (builtin/merge-tree.c:539)\n"
  continue
end
break real_merge
commands
  silent
  printf "=== [2] real_merge (builtin/merge-tree.c:422) merge_base=%s branch1=%s branch2=%s\n", merge_base, branch1, branch2
  continue
end
break merge_incore_nonrecursive
commands
  silent
  printf "=== [3] merge_incore_nonrecursive (merge-ort.c:5389) 被 merge-tree 调用 (builtin/merge-tree.c:468)\n"
  bt 3
  continue
end
break merge_incore_recursive
commands
  silent
  printf "=== [3x] merge_incore_recursive 被调用 (不应出现)\n"
  continue
end
break merge_ort_nonrecursive_internal
commands
  silent
  printf "=== [4] merge_ort_nonrecursive_internal (merge-ort.c:5231) trees: base=%s ours=%s theirs=%s\n", oid_to_hex(&merge_base->object.oid), oid_to_hex(&side1->object.oid), oid_to_hex(&side2->object.oid)
  printf "    labels: ancestor=%s branch1=%s branch2=%s\n", opt->ancestor, opt->branch1, opt->branch2
  continue
end
break merge-ort.c:1339
commands
  silent
  printf "    [cb] %s%s%s mask=%lu dirmask=%lu base=%.7s ours=%.7s theirs=%.7s match_mask=%u\n", dirname, (dirname[0] ? "/" : ""), (names[0].mode ? names[0].path : (names[1].mode ? names[1].path : names[2].path)), mask, dirmask, oid_to_hex(&names[0].oid), oid_to_hex(&names[1].oid), oid_to_hex(&names[2].oid), match_mask
  continue
end
break merge-ort.c:1341
commands
  silent
  printf "         -> 行 1341 (三边相同, 当场定案)\n"
  continue
end
break merge-ort.c:1355
commands
  silent
  printf "         -> 行 1355 (两边相同, 当场定案)\n"
  continue
end
break merge-ort.c:1369
commands
  silent
  printf "         -> 行 1369 (ours 同 base, 取 theirs, 当场定案)\n"
  continue
end
break merge-ort.c:1378
commands
  silent
  printf "         -> 行 1378 (theirs 同 base, 取 ours, 当场定案)\n"
  continue
end
break merge-ort.c:1404
commands
  silent
  printf "         -> 行 1404 (没有捷径, 留给 process_entry)\n"
  continue
end
break process_entry
commands
  silent
  printf "=== [5] process_entry path=%s filemask=%u match_mask=%u\n", path, ci->filemask, ci->match_mask
  continue
end
break handle_content_merge
commands
  silent
  printf "=== [6] handle_content_merge 入口 path=%s o=%s a=%s b=%s\n", path, oid_to_hex(&o->oid), oid_to_hex(&a->oid), oid_to_hex(&b->oid)
  continue
end
break merge-ort.c:2268
commands
  silent
  printf "=== [7] handle_content_merge 2268 行(内容合并之后): merge_status=%d result=%s clean=%d\n", merge_status, oid_to_hex(&result->oid), clean
  continue
end
break xdl_merge
commands
  silent
  printf "=== [8] xdl_merge 入口: orig/mf1/mf2 字节数 = %ld / %ld / %ld\n", orig->size, mf1->size, mf2->size
  continue
end
break write_loose_object
commands
  silent
  printf "=== [W] write_loose_object: %s (%s)\n", oid_to_hex(oid), hdr
  continue
end
break merge-ort.c:5279
commands
  silent
  printf "=== [9] process_entries 结束: 结果树=%s result->clean=%d\n", oid_to_hex(&working_tree_oid), result->clean
  continue
end
run
printf "$_exitcode = %d\n", $_exitcode
