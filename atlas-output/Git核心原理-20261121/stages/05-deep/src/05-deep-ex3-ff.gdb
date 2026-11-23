# ex3 R3: 快进情形 (main=B, topic=T2), git merge topic 的调试器追踪
set breakpoint pending on
break cmd_merge
commands
  silent
  printf "=== [1] cmd_merge 入口\n"
  continue
end
break builtin/merge.c:1638
commands
  silent
  printf "=== [2] merge base 已求出: head=%s remote=%s common=%s common->next=%p\n", oid_to_hex(&head_commit->object.oid), oid_to_hex(&remoteheads->item->object.oid), oid_to_hex(&common->item->object.oid), common->next
  continue
end
break builtin/merge.c:1652
commands
  silent
  printf "=== [3] 快进条件 (builtin/merge.c:1652-1654): fast_forward != FF_NO (%d) && 单个对方 (%d) && 单个 merge base (%d) && merge base == HEAD (%d)\n", fast_forward != 0, remoteheads->next == 0, common->next == 0, (((int (*)(const void *, const void *, unsigned long))memcmp)(&common->item->object.oid, &head_commit->object.oid, 20) == 0)
  continue
end
break checkout_fast_forward
commands
  silent
  printf "=== [4] checkout_fast_forward (merge.c:52): head=%s remote=%s\n", oid_to_hex(head), oid_to_hex(remote)
  bt 3
  continue
end
break unpack_trees
commands
  silent
  printf "=== [5] unpack_trees len=%u fn=", len
  p o->fn
  bt 3
  continue
end
break write_entry
commands
  silent
  printf "    write_entry: 工作区写 %s (blob %s)\n", path, oid_to_hex(&ce->oid)
  continue
end
break finish
commands
  silent
  printf "=== [6] finish (builtin/merge.c:480): new_head=%s msg='%s'\n", oid_to_hex(new_head), msg
  continue
end
break refs_update_ref
commands
  silent
  printf "=== [R] refs_update_ref: refname=%s new=%s old=%s msg='%s'\n", refname, (new_oid ? oid_to_hex(new_oid) : "(null)"), (old_oid ? oid_to_hex(old_oid) : "(null)"), (msg ? msg : "(null)")
  bt 3
  continue
end
# 下面这些在快进时都不应被命中; 若命中会打印 [!]
break try_merge_strategy
commands
  silent
  printf "=== [!] try_merge_strategy 被调用\n"
  continue
end
break merge_ort_recursive
commands
  silent
  printf "=== [!] merge_ort_recursive 被调用\n"
  continue
end
break merge_ort_nonrecursive_internal
commands
  silent
  printf "=== [!] merge_ort_nonrecursive_internal 被调用\n"
  continue
end
break commit_tree
commands
  silent
  printf "=== [!] commit_tree 被调用\n"
  continue
end
break write_loose_object
commands
  silent
  printf "=== [!] write_loose_object 被调用: %s\n", oid_to_hex(oid)
  continue
end
break write_tree
commands
  silent
  printf "=== [!] write_tree 被调用\n"
  continue
end
break handle_content_merge
commands
  silent
  printf "=== [!] handle_content_merge 被调用\n"
  continue
end
run
