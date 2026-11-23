# ex3 (c): git rebase main (在 topic 上) 的调试器追踪
set breakpoint pending on
set print pretty off

break cmd_rebase
commands
  silent
  printf "=== [1] cmd_rebase 入口 (builtin/rebase.c:1087)\n"
  bt 3
  continue
end
# 上游/onto/分支 怎样被解析
break lookup_commit_reference_by_name
commands
  silent
  printf "=== [2] lookup_commit_reference_by_name(\"%s\") 调用者:\n", name
  bt 3
  continue
end
break builtin/rebase.c:1779
commands
  silent
  printf "=== [3] cmd_rebase 1779 行: 选项都解析完, 准备判断能否直接快进\n"
  printf "    options.upstream_name=%s  upstream=%s\n", options.upstream_name, oid_to_hex(&options.upstream->object.oid)
  printf "    options.onto_name=%s      onto=%s\n", options.onto_name, oid_to_hex(&options.onto->object.oid)
  printf "    options.head_name=%s   orig_head=%s\n", options.head_name, oid_to_hex(&options.orig_head->object.oid)
  printf "    branch_base (onto 和 orig_head 的 merge base) = %s\n", oid_to_hex(&branch_base)
  printf "    options.type=%d (REBASE_APPLY=0, REBASE_MERGE=1)  allow_preemptive_ff=%d  restrict_revision=%p\n", options.type, allow_preemptive_ff, options.restrict_revision
  continue
end
break can_fast_forward
commands
  silent
  printf "=== [4] can_fast_forward (builtin/rebase.c:885): onto=%s branch_base=%s\n", oid_to_hex(&onto->object.oid), oid_to_hex(branch_base)
  printf "    branch_base == onto ? %d  (不相等就直接 goto done, 返回 0: 不能整体快进)\n", (((int (*)(const void *, const void *, unsigned long))memcmp)(branch_base, &onto->object.oid, 20) == 0)
  continue
end
break builtin/rebase.c:1812
commands
  silent
  printf "=== [5] cmd_rebase 1812 行: can_fast_forward 返回 0, 走到这里, 继续真正的重放\n"
  continue
end
break run_specific_rebase
commands
  silent
  printf "=== [6] run_specific_rebase (builtin/rebase.c:~730): opts->type=%d (REBASE_MERGE=1 -> sequencer 后端; REBASE_APPLY=0 -> git am 后端)\n", opts->type
  continue
end
break run_sequencer_rebase
commands
  silent
  printf "=== [7] run_sequencer_rebase (builtin/rebase.c:337): action=%d (ACTION_NONE 即从头开始)\n", opts->action
  bt 3
  continue
end
break do_interactive_rebase
commands
  silent
  printf "=== [8] do_interactive_rebase (builtin/rebase.c:284)\n"
  continue
end
break get_revision_ranges
commands
  silent
  printf "=== [9] get_revision_ranges (builtin/rebase.c:237): upstream=%s onto=%s orig_head=%s\n", oid_to_hex(&upstream->object.oid), oid_to_hex(&onto->object.oid), oid_to_hex(orig_head)
  continue
end

# ---- todo 列表 ----
break sequencer_make_script
commands
  silent
  printf "=== [10] sequencer_make_script (sequencer.c:6055): 用 rev-list 风格的范围生成 todo 文本\n"
  bt 3
  printf "    argv[1] (范围) = %s\n", argv->v[1]
  continue
end
break builtin/rebase.c:308
commands
  silent
  printf "=== [11] builtin/rebase.c:308: sequencer_make_script 已返回, todo_list.buf 里的文本是:\n"
  printf "%s", todo_list.buf.buf
  printf "    ---(以上是 todo 文本; 此时磁盘上还没有 rebase-merge 目录)\n"
  shell ls .git/rebase-merge 2>&1 | head -3
  continue
end
break init_basic_state
commands
  silent
  printf "=== [12] init_basic_state (builtin/rebase.c:264): 建 .git/rebase-merge/ 并写 head-name onto orig-head 等\n"
  printf "    head_name=%s onto=%s orig_head=%s\n", head_name, oid_to_hex(&onto->object.oid), oid_to_hex(orig_head)
  continue
end
break complete_action
commands
  silent
  printf "=== [13] complete_action (sequencer.c:6455): 编辑 todo (GIT_SEQUENCE_EDITOR=:, 不改), 写盘, 切到 onto, 开始重放\n"
  bt 3
  continue
end
break skip_unnecessary_picks
commands
  silent
  printf "=== [14] skip_unnecessary_picks (sequencer.c:6290): 把开头 '父亲就是 onto' 的 pick 直接略过\n"
  printf "    base_oid(onto) = %s\n", oid_to_hex(base_oid)
  continue
end
break sequencer.c:6313
commands
  silent
  printf "    [14a] 第 %d 个 pick: 提交 %s 的父亲 = %s ; 当前 base = %s ; 相等=%d\n", i, oid_to_hex(&item->commit->object.oid), oid_to_hex(parent_oid), oid_to_hex(base_oid), (((int (*)(const void *, const void *, unsigned long))memcmp)(parent_oid, base_oid, 20) == 0)
  continue
end
break sequencer.c:6531
commands
  silent
  printf "=== [15] sequencer.c:6531: todo_list_write_to_file 写 %s\n", todo_file
  shell cat .git/rebase-merge/git-rebase-todo 2>&1 | head -3
  continue
end
break checkout_onto
commands
  silent
  printf "=== [16] checkout_onto (sequencer.c:4804): onto_name=%s onto=%s orig_head=%s\n", onto_name, oid_to_hex(onto), oid_to_hex(orig_head)
  bt 3
  continue
end
break reset_head
commands
  silent
  printf "=== [17] reset_head (reset.c:89): oid=%s flags=0x%x (DETACH(1)=%d RUN_POST_CHECKOUT_HOOK(4)=%d ORIG_HEAD(16)=%d) head_msg='%s'\n", oid_to_hex(opts->oid), opts->flags, (opts->flags & 1) != 0, (opts->flags & 4) != 0, (opts->flags & 16) != 0, opts->head_msg
  bt 4
  continue
end
break refs_update_ref
commands
  silent
  printf "=== [R] refs_update_ref: refname=%s new=%s old=%s msg='%s'\n", refname, (new_oid ? oid_to_hex(new_oid) : "(null)"), (old_oid ? oid_to_hex(old_oid) : "(null)"), (msg ? msg : "(null)")
  bt 3
  continue
end
break refs_update_symref
commands
  silent
  printf "=== [S] refs_update_symref: ref=%s target=%s logmsg='%s'\n", ref, target, (logmsg ? logmsg : "(null)")
  bt 3
  continue
end

# ---- pick 循环 ----
break pick_commits
commands
  silent
  printf "=== [18] pick_commits (sequencer.c:4938): todo_list->nr=%d current=%d allow_ff=%d\n", todo_list->nr, todo_list->current, opts->allow_ff
  bt 3
  shell cd .git/rebase-merge && for f in *; do echo "--- rebase-merge/$f"; cat $f; done
  continue
end
break do_pick_commit
commands
  silent
  printf "=== [19] do_pick_commit (sequencer.c:2249): 要重放的提交 commit=%s command=%d (TODO_PICK=0)\n", oid_to_hex(&item->commit->object.oid), item->command
  printf "    todo_list 里的第几项 -> commit 的父亲 = %s\n", oid_to_hex(&item->commit->parents->item->object.oid)
  continue
end
break sequencer.c:2331
commands
  silent
  printf "=== [20] sequencer.c:2331 快进捷径的判断: allow_ff=%d  parent=%s  head=%s\n", opts->allow_ff, oid_to_hex(&parent->object.oid), oid_to_hex(&head)
  printf "    parent == head ? %d   (相等才会走 fast_forward_to, 不创建新提交)\n", (((int (*)(const void *, const void *, unsigned long))memcmp)(&parent->object.oid, &head, 20) == 0)
  continue
end
break fast_forward_to
commands
  silent
  printf "=== [FF] fast_forward_to 被调用 (本场景不应出现)\n"
  continue
end
break do_recursive_merge
commands
  silent
  printf "=== [21] do_recursive_merge (sequencer.c:744): base=%s (%s)  next=%s (%s)  head=%s\n", oid_to_hex(&base->object.oid), base_label, oid_to_hex(&next->object.oid), next_label, oid_to_hex(head)
  bt 4
  continue
end
break merge_incore_nonrecursive
commands
  silent
  printf "=== [22] merge_incore_nonrecursive (merge-ort.c:5389) -- 与 merge 不同的入口\n"
  bt 4
  printf "    base tree   = %s\n    ours (HEAD) tree  = %s\n    theirs tree = %s\n", oid_to_hex(&merge_base->object.oid), oid_to_hex(&side1->object.oid), oid_to_hex(&side2->object.oid)
  printf "    labels: ancestor=%s branch1=%s branch2=%s\n", opt->ancestor, opt->branch1, opt->branch2
  continue
end
break merge_ort_nonrecursive_internal
commands
  silent
  printf "=== [23] merge_ort_nonrecursive_internal (merge-ort.c:5231) 第 N 次进入; trees: %s %s %s\n", oid_to_hex(&merge_base->object.oid), oid_to_hex(&side1->object.oid), oid_to_hex(&side2->object.oid)
  continue
end
break merge_ort_internal
commands
  silent
  printf "=== [23x] merge_ort_internal 被调用 (merge 走的路径, rebase 不应出现)\n"
  continue
end
break merge-ort.c:1339
commands
  silent
  printf "    [cb] %s%s%s mask=%lu dirmask=%lu match_mask=%u  base=%s ours=%s theirs=%s\n", dirname, (dirname[0] ? "/" : ""), (names[0].mode ? names[0].path : (names[1].mode ? names[1].path : names[2].path)), mask, dirmask, match_mask, oid_to_hex(&names[0].oid), oid_to_hex(&names[1].oid), oid_to_hex(&names[2].oid)
  continue
end
break merge-ort.c:1404
commands
  silent
  printf "         -> 未定案, 留给 process_entry\n"
  continue
end
break process_entry
commands
  silent
  printf "=== [24] process_entry path=%s filemask=%u\n", path, ci->filemask
  continue
end
break handle_content_merge
commands
  silent
  printf "=== [25] handle_content_merge path=%s o=%s a=%s b=%s\n", path, oid_to_hex(&o->oid), oid_to_hex(&a->oid), oid_to_hex(&b->oid)
  continue
end
break merge-ort.c:2268
commands
  silent
  printf "    [25a] 内容合并结果 merge_status=%d result blob=%s\n", merge_status, oid_to_hex(&result->oid)
  continue
end
break write_tree
commands
  silent
  printf "=== [26] write_tree (merge-ort.c:3825): %u 个条目\n", versions->nr - offset
  continue
end
break merge-ort.c:5279
commands
  silent
  printf "=== [27] process_entries 结束: 结果树 = %s clean=%d\n", oid_to_hex(&working_tree_oid), result->clean
  continue
end
break merge_switch_to_result
commands
  silent
  printf "=== [28] merge_switch_to_result: head tree=%s -> result tree=%s clean=%d\n", oid_to_hex(&head->object.oid), oid_to_hex(&result->tree->object.oid), result->clean
  continue
end
break unpack_trees
commands
  silent
  printf "=== [29] unpack_trees len=%u fn=", len
  p o->fn
  bt 4
  continue
end
break write_entry
commands
  silent
  printf "    write_entry: 工作区写 %s (blob %s)\n", path, oid_to_hex(&ce->oid)
  continue
end

# ---- 建新提交 ----
break do_commit
commands
  silent
  printf "=== [30] do_commit (sequencer.c:1710): author='%s' reflog_action='%s'\n", (author ? author : "(null)"), reflog_action
  continue
end
break commit_tree_extended
commands
  silent
  printf "=== [31] commit_tree_extended (commit.c:1713): tree=%s\n", oid_to_hex(tree)
  bt 5
  set $p = (struct commit_list *)parents
  set $k = 1
  while $p
    printf "      parent #%d = %s\n", $k, oid_to_hex(&$p->item->object.oid)
    set $p = $p->next
    set $k = $k + 1
  end
  printf "      author    = '%s'  (来自原提交)\n", (author ? author : "(null)")
  printf "      committer = '%s'  (NULL: 由 git_committer_info 取当前身份 + GIT_COMMITTER_DATE)\n", (committer ? committer : "(null)")
  printf "      msg = %s", msg
  continue
end
break write_loose_object
commands
  silent
  printf "=== [W] write_loose_object: %s (%s)\n", oid_to_hex(oid), hdr
  bt 4
  continue
end
break update_head_with_reflog
commands
  silent
  printf "=== [32] update_head_with_reflog (sequencer.c/commit.c): action='%s' new_head=%s old_head=%s\n", action, oid_to_hex(new_head), (old_head ? oid_to_hex(&old_head->object.oid) : "(null)")
  continue
end
break record_in_rewritten
commands
  silent
  printf "=== [33] record_in_rewritten (sequencer.c:2175): 记 '旧提交 %s -> 新提交' 配对到 rewritten-pending/list\n", oid_to_hex(oid)
  continue
end
break sequencer_remove_state
commands
  silent
  printf "=== [34] sequencer_remove_state (sequencer.c:427): 删除 .git/rebase-merge/\n"
  shell echo "ORIG_HEAD = $(cat .git/ORIG_HEAD)"; echo "HEAD = $(cat .git/HEAD)"; echo "topic = $(cat .git/refs/heads/topic)"; ls .git/rebase-merge | tr '\n' ' '; echo
  bt 3
  continue
end
run
