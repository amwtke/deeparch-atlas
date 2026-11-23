# ex3 (c): git merge topic (在 main 上) 的调试器追踪
# 运行: gdbrun.sh 本文件 -- git merge topic -m 'merge topic'   (环境变量固定时间,见 05-deep-ex3-c-merge.sh)
set breakpoint pending on
set print pretty off

# ---- 1. cmd_merge: 对方分支怎么解析 ----
break cmd_merge
commands
  silent
  printf "=== [1] cmd_merge 入口 (builtin/merge.c:1362)\n"
  bt 3
  continue
end
break commit.c:1862
commands
  silent
  printf "=== [2] get_merge_parent 返回 (commit.c:1862): 把名字 topic 解析成提交\n"
  bt 4
  printf "  name resolved: %s  -> commit %s\n", merge_remote_util(commit)->name, oid_to_hex(&commit->object.oid)
  continue
end

# ---- 2. 公共祖先 ----
break repo_get_merge_bases
commands
  silent
  printf "=== [3] repo_get_merge_bases (commit-reach.c:490): 找 merge base\n"
  bt 4
  printf "  one (HEAD side) = %s\n  two (topic)     = %s\n", oid_to_hex(&one->object.oid), oid_to_hex(&two->object.oid)
  continue
end
break paint_down_to_common
commands
  silent
  printf "=== [3a] paint_down_to_common (commit-reach.c:53): 从两边往下染色找公共祖先\n"
  bt 5
  continue
end
break builtin/merge.c:1638
commands
  silent
  printf "=== [4] cmd_merge 1638 行: merge base 已求出,还没做任何判断\n"
  printf "  head_commit   = %s\n  remoteheads   = %s\n", oid_to_hex(&head_commit->object.oid), oid_to_hex(&remoteheads->item->object.oid)
  printf "  common (merge base #1) = %s  (tree %s)\n", oid_to_hex(&common->item->object.oid), oid_to_hex(&common->item->maybe_tree->object.oid)
  printf "  common->next = %p  (NULL 表示只有一个 merge base)\n", common->next
  printf "  fast_forward = %d (FF_NO=0 FF_ALLOW=1 FF_ONLY=2)  allow_trivial = %d  option_commit = %d\n", fast_forward, allow_trivial, option_commit
  continue
end

# ---- 3. 快进判断 ----
break builtin/merge.c:1652
commands
  silent
  printf "=== [5] 快进判断 (builtin/merge.c:1638-1652 这一串 if / else if 走到快进那一支之前)\n"
  printf "  前一支  up-to-date 条件: common->item == remoteheads->item ?  %d  (merge base 就是对方 -> 已经是最新)\n", common->item == remoteheads->item
  printf "  本支    快进条件: fast_forward != FF_NO (%d) && 单个对方 (%d) && 单个 merge base (%d) && oideq(merge base, HEAD) (%d)\n", fast_forward != 0, remoteheads->next == 0, common->next == 0, (((int (*)(const void *, const void *, unsigned long))memcmp)(&common->item->object.oid, &head_commit->object.oid, 20) == 0)
  printf "      merge base = %s\n      HEAD       = %s\n", oid_to_hex(&common->item->object.oid), oid_to_hex(&head_commit->object.oid)
  printf "  结论: 最后一项为 0, 所以 main 不是 topic 的祖先, 不能快进\n"
  continue
end
break builtin/merge.c:1700
commands
  silent
  printf "=== [6] 1700 行: 'really trivial in-index merge' 的入口判断 allow_trivial = %d\n", allow_trivial
  printf "  (ort 策略的属性带 NO_TRIVIAL (builtin/merge.c:104), cmd_merge 在 1610 行把 allow_trivial 置 0, 所以这一块被跳过)\n"
  continue
end

# ---- 4. 策略分派 ----
break try_merge_strategy
commands
  silent
  printf "=== [7] try_merge_strategy (builtin/merge.c:788): strategy=%s\n", strategy
  bt 3
  printf "  head = %s   remoteheads->item = %s   common = %s\n", oid_to_hex(&head->object.oid), oid_to_hex(&remoteheads->item->object.oid), oid_to_hex(&common->item->object.oid)
  continue
end
break merge_ort_recursive
commands
  silent
  printf "=== [8] merge_ort_recursive (merge-ort-wrappers.c:54): cmd_merge 进入 ort 的入口\n"
  bt 3
  printf "  side1 (ours)   = %s\n  side2 (theirs) = %s\n  merge_bases->item = %s (next=%p)\n", oid_to_hex(&side1->object.oid), oid_to_hex(&side2->object.oid), oid_to_hex(&merge_bases->item->object.oid), merge_bases->next
  printf "  o.branch1=%s o.branch2=%s\n", opt->branch1, opt->branch2
  continue
end
break merge_incore_recursive
commands
  silent
  printf "=== [8a] merge_incore_recursive (merge-ort.c:5415)\n"
  bt 4
  continue
end
break merge_ort_internal
commands
  silent
  printf "=== [8b] merge_ort_internal (merge-ort.c:5299): 只有一个 merge base, 不需要先合并祖先\n"
  bt 5
  continue
end
break merge_ort_nonrecursive_internal
commands
  silent
  printf "=== [9] merge_ort_nonrecursive_internal (merge-ort.c:5231): 真正三棵树合并的入口\n"
  bt 6
  printf "  merge_base tree = %s\n  side1 (ours)  tree = %s\n  side2 (theirs) tree = %s\n", oid_to_hex(&merge_base->object.oid), oid_to_hex(&side1->object.oid), oid_to_hex(&side2->object.oid)
  printf "  labels: ancestor=%s branch1=%s branch2=%s\n", opt->ancestor, opt->branch1, opt->branch2
  continue
end

# ---- 5. 三棵树遍历 ----
break collect_merge_info
commands
  silent
  printf "=== [10] collect_merge_info (merge-ort.c:1719)\n"
  continue
end
break traverse_trees
commands
  silent
  printf "=== [10a] traverse_trees (tree-walk.c): 同时走 %d 棵树, 当前目录名长度 namelen=%d pathlen=%d\n", n, info->namelen, info->pathlen
  if info->namelen > 0
    printf "      目录名: "
    p *info->name@info->namelen
  end
  bt 5
  continue
end
break merge-ort.c:1339
commands
  silent
  printf "=== [11] collect_merge_info_callback 路径 '%s%s%s'  n=%d mask=%lu dirmask=%lu\n", dirname, (dirname[0] ? "/" : ""), (names[0].mode ? names[0].path : (names[1].mode ? names[1].path : names[2].path)), n, mask, dirmask
  printf "    base  : mode=%06o oid=%s\n", names[0].mode, oid_to_hex(&names[0].oid)
  printf "    ours  : mode=%06o oid=%s\n", names[1].mode, oid_to_hex(&names[1].oid)
  printf "    theirs: mode=%06o oid=%s\n", names[2].mode, oid_to_hex(&names[2].oid)
  printf "    filemask=%u side1_matches_mbase=%u side2_matches_mbase=%u sides_match=%u match_mask=%u\n", filemask, side1_matches_mbase, side2_matches_mbase, sides_match, match_mask
  continue
end
break merge-ort.c:1341
commands
  silent
  printf "    -> 1341: 三边都一样, 当场定案 (用 base 的), 不进 process_entry\n"
  continue
end
break merge-ort.c:1355
commands
  silent
  printf "    -> 1355: 两边一样且都是文件, 当场定案\n"
  continue
end
break merge-ort.c:1369
commands
  silent
  printf "    -> 1369: ours 和 base 一样, 三个都是文件: 当场定案, 用 theirs\n"
  continue
end
break merge-ort.c:1378
commands
  silent
  printf "    -> 1378: theirs 和 base 一样, 三个都是文件: 当场定案, 用 ours\n"
  continue
end
break merge-ort.c:1404
commands
  silent
  printf "    -> 1404: 没有任何捷径, 记成未定 (conflict_info), 留给 process_entry\n"
  continue
end

# ---- 6. process_entries / process_entry ----
break process_entries
commands
  silent
  printf "=== [12] process_entries (merge-ort.c:4483): 收集阶段结束, 开始按路径逆序处理\n"
  bt 3
  continue
end
break merge-ort.c:4547
commands
  silent
  printf "=== [13] process_entries 循环 路径=%s  mi->clean=%u (1: 收集阶段已定案, 直接 record_entry_for_tree; 0: 要调 process_entry)\n", path, mi->clean
  continue
end
break process_entry
commands
  silent
  printf "=== [14] process_entry (merge-ort.c:4064) path=%s filemask=%u match_mask=%u df_conflict=%u\n", path, ci->filemask, ci->match_mask, ci->df_conflict
  printf "    stages[0] base  : %06o %s\n    stages[1] ours  : %06o %s\n    stages[2] theirs: %06o %s\n", ci->stages[0].mode, oid_to_hex(&ci->stages[0].oid), ci->stages[1].mode, oid_to_hex(&ci->stages[1].oid), ci->stages[2].mode, oid_to_hex(&ci->stages[2].oid)
  continue
end
break handle_content_merge
commands
  silent
  printf "=== [15] handle_content_merge (merge-ort.c:2161) path=%s\n", path
  bt 3
  printf "    o(base)=%s a(ours)=%s b(theirs)=%s\n", oid_to_hex(&o->oid), oid_to_hex(&a->oid), oid_to_hex(&b->oid)
  continue
end
break merge_3way
commands
  silent
  printf "=== [16] merge_3way (merge-ort.c:2089) path=%s base-blob=%s ours-blob=%s theirs-blob=%s\n", path, oid_to_hex(o), oid_to_hex(a), oid_to_hex(b)
  continue
end
break ll_merge
commands
  silent
  printf "=== [17] ll_merge (merge-ll.c:406)\n"
  bt 4
  continue
end
break ll_xdl_merge
commands
  silent
  printf "=== [18] ll_xdl_merge (merge-ll.c:103)\n"
  continue
end
break xdl_merge
commands
  silent
  printf "=== [19] xdl_merge (xdiff/xmerge.c:684): orig/mf1/mf2 的大小 = %ld / %ld / %ld 字节\n", orig->size, mf1->size, mf2->size
  bt 5
  continue
end
break merge-ort.c:2268
commands
  silent
  printf "=== [20] handle_content_merge 2268 行 (内容合并之后, 已经 odb_write_object 写了结果 blob)\n"
  printf "    merge_status=%d (0=干净)  result blob = %s  result mode=%06o  clean(before)=%d\n", merge_status, oid_to_hex(&result->oid), result->mode, clean
  continue
end

# ---- 7. 写树 ----
break write_tree
commands
  silent
  printf "=== [21] write_tree (merge-ort.c:3825): 把一个目录的 %u 个条目写成 tree 对象\n", versions->nr - offset
  bt 3
  set $i = offset
  while $i < versions->nr
    printf "      entry %s  mode=%o  oid=%s\n", versions->items[$i].string, ((struct merged_info *)versions->items[$i].util)->result.mode, oid_to_hex(&((struct merged_info *)versions->items[$i].util)->result.oid)
    set $i = $i + 1
  end
  continue
end
break merge-ort.c:5265
commands
  silent
  printf "=== [21a] merge_ort_nonrecursive_internal 5265 行: collect_merge_info 和 detect_and_process_renames 已结束, process_entries 还没开始; result->clean=%d\n", result->clean
  continue
end
break merge-ort.c:5279
commands
  silent
  printf "=== [22] merge_ort_nonrecursive_internal 5279 行: process_entries 已结束\n"
  printf "    working_tree_oid (结果树) = %s   result->clean = %d\n", oid_to_hex(&working_tree_oid), result->clean
  continue
end

# ---- 8. 结果写回索引和工作区 ----
break merge_switch_to_result
commands
  silent
  printf "=== [23] merge_switch_to_result (merge-ort.c:4913): head tree = %s  result->tree = %s  clean=%d update_worktree_and_index=%d\n", oid_to_hex(&head->object.oid), oid_to_hex(&result->tree->object.oid), result->clean, update_worktree_and_index
  bt 4
  continue
end
break checkout
commands
  silent
  printf "=== [24] checkout (merge-ort.c:4590): prev(head)=%s next(result)=%s\n", oid_to_hex(&prev->object.oid), oid_to_hex(&next->object.oid)
  continue
end
break unpack_trees
commands
  silent
  printf "=== [25] unpack_trees (unpack-trees.c:1883) len=%u  o->merge=%u o->update=%u o->fn=", len, o->merge, o->update
  p o->fn
  bt 5
  continue
end
break twoway_merge
commands
  silent
  printf "    twoway_merge: path=%s  index=%s  tree1(old)=%s  tree2(new)=%s\n", (src[0] ? src[0]->name : (src[1] ? src[1]->name : src[2]->name)), (src[0] ? oid_to_hex(&src[0]->oid) : "-"), (src[1] ? oid_to_hex(&src[1]->oid) : "-"), (src[2] ? oid_to_hex(&src[2]->oid) : "-")
  continue
end
break write_entry
commands
  silent
  printf "=== [26] write_entry (entry.c:285): 往工作区写文件 %s (blob %s)\n", path, oid_to_hex(&ce->oid)
  continue
end
break refs_update_ref
commands
  silent
  printf "=== [R] refs_update_ref: refname=%s new=%s msg='%s'\n", refname, (new_oid ? oid_to_hex(new_oid) : "(null)"), (msg ? msg : "(null)")
  bt 3
  continue
end

# ---- 9. 回到 cmd_merge: 写提交 ----
break finish_automerge
commands
  silent
  printf "=== [27] finish_automerge (builtin/merge.c:1013): 干净合并, 现在要建提交\n"
  bt 3
  continue
end
break builtin/merge.c:1025
commands
  silent
  printf "=== [28] write_tree_trivial 之后 (builtin/merge.c:1025): 从索引重新算出的树 result_tree = %s\n", oid_to_hex(result_tree)
  continue
end
break write_loose_object
commands
  silent
  printf "=== [W] write_loose_object: 写对象 %s  header='%s'\n", oid_to_hex(oid), hdr
  bt 7
  continue
end
break commit_tree
commands
  silent
  printf "=== [29] commit_tree (commit.c:1541): tree=%s\n", oid_to_hex(tree)
  bt 3
  set $p = (struct commit_list *)parents
  set $k = 1
  while $p
    printf "      parent #%d = %s\n", $k, oid_to_hex(&$p->item->object.oid)
    set $p = $p->next
    set $k = $k + 1
  end
  printf "      msg = %s", msg
  continue
end
break commit_tree_extended
commands
  silent
  printf "=== [30] commit_tree_extended (commit.c:1713): author=%s committer=%s (NULL = 取当前身份和环境变量里的时间)\n", (author ? author : "(null)"), (committer ? committer : "(null)")
  continue
end
break finish
commands
  silent
  printf "=== [31] finish (builtin/merge.c:480): new_head=%s msg='%s' GIT_REFLOG_ACTION=%s\n", oid_to_hex(new_head), msg, ((char *(*)(const char *))getenv)("GIT_REFLOG_ACTION")
  continue
end
break remove_merge_branch_state
commands
  silent
  printf "=== [32] remove_merge_branch_state: 删 MERGE_HEAD / MERGE_MSG / MERGE_MODE / AUTO_MERGE\n"
  continue
end
run
