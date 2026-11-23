# T2 第一段: 从 cmd_checkout 到 unpack_trees 的两棵树比较(逐路径)
source /home/lima.guest/lab/deep/ex2/scripts/05-deep-ex2-common.gdb
# check_updates 之后 show_local_changes 里的 diff-index 也会走 unpack_trees, 不在本日志的关注范围, 所以之后置 quiet=1
set $quiet = 0
set $nt = 0
set $nc = 0
set $nm = 0
break cmd_checkout
commands
  silent
  printf "=== STOP cmd_checkout  (builtin/checkout.c:1988)\n"
  printf "argc=%d argv[1]=%s\n", argc, argv[1]
  bt 3
  continue
end
break checkout_main
commands
  silent
  printf "=== STOP checkout_main  (builtin/checkout.c:1768)\n"
  printf "opts as filled in by the caller (cmd_checkout): accept_ref=%d accept_pathspec=%d switch_branch_doing_nothing_is_ok=%d only_merge_on_switching_branches=%d implicit_detach=%d can_switch_when_in_progress=%d orphan_from_empty_tree=%d empty_pathspec_ok=%d dwim_new_local_branch=%d overlay_mode=%d merge=%d\n", opts->accept_ref, opts->accept_pathspec, opts->switch_branch_doing_nothing_is_ok, opts->only_merge_on_switching_branches, opts->implicit_detach, opts->can_switch_when_in_progress, opts->orphan_from_empty_tree, opts->empty_pathspec_ok, opts->dwim_new_local_branch, opts->overlay_mode, opts->merge
  bt 4
  continue
end
break setup_new_branch_info_and_source_tree
commands
  silent
  printf "=== STOP setup_new_branch_info_and_source_tree  (builtin/checkout.c:1259) arg=%s\n", arg
  bt 5
  continue
end
break setup_branch_path
commands
  silent
  printf "=== STOP setup_branch_path  (builtin/checkout.c:747) branch->name=%s\n", branch->name
  continue
end
break lookup_commit_reference_gently
commands
  silent
  printf "=== STOP lookup_commit_reference_gently oid=%s\n", oid_to_hex(oid)
  bt 3
  continue
end
break checkout_branch
commands
  silent
  printf "=== STOP checkout_branch  (builtin/checkout.c:1590)\n"
  printf "new_branch_info: name=%s path=%s refname=%s commit=%s\n", new_branch_info->name, new_branch_info->path, new_branch_info->refname, oid_to_hex(&new_branch_info->commit->object.oid)
  printf "opts after parse: merge=%d force=%d discard_changes=%d quiet=%d show_progress=%d overwrite_ignore=%d new_branch=%s pathspec.nr=%d\n", opts->merge, opts->force, opts->discard_changes, opts->quiet, opts->show_progress, opts->overwrite_ignore, opts->new_branch, opts->pathspec.nr
  bt 3
  continue
end
break switch_branches
commands
  silent
  printf "=== STOP switch_branches  (builtin/checkout.c:1173)\n"
  bt 4
  continue
end
break merge_working_tree
commands
  silent
  printf "=== STOP merge_working_tree  (builtin/checkout.c:789)\n"
  printf "old_branch_info: name=%s path=%s commit=%s\n", old_branch_info->name, old_branch_info->path, oid_to_hex(&old_branch_info->commit->object.oid)
  printf "new_branch_info: name=%s commit=%s\n", new_branch_info->name, oid_to_hex(&new_branch_info->commit->object.oid)
  bt 4
  continue
end
break init_topts
commands
  silent
  printf "=== STOP init_topts  (builtin/checkout.c:769) merge=%d show_progress=%d overwrite_ignore=%d old_commit=%s\n", merge, show_progress, overwrite_ignore, oid_to_hex(&old_commit->object.oid)
  continue
end
break unpack_trees
commands
  silent
  printf "=== STOP unpack_trees  (unpack-trees.c:1883)  len=%u\n", len
  printf "struct unpack_trees_options *o = %p\n", o
  printf "  merge=%u update=%u head_idx=%d initial_checkout=%u quiet=%u verbose_update=%u preserve_ignored=%u reset=%d skip_unmerged=%u trivial_merges_only=%u diff_index_cached=%u index_only=%u dry_run=%u\n", o->merge, o->update, o->head_idx, o->initial_checkout, o->quiet, o->verbose_update, o->preserve_ignored, o->reset, o->skip_unmerged, o->trivial_merges_only, o->diff_index_cached, o->index_only, o->dry_run
  printf "  internal.show_all_errors=%u (set by setup_unpack_trees_porcelain)\n", o->internal.show_all_errors
  printf "  fn=%p\n", o->fn
  info symbol o->fn
  printf "  src_index=%p dst_index=%p (same object: %d)  index file entries cache_nr=%u cache_tree=%p\n", o->src_index, o->dst_index, o->src_index == o->dst_index, o->src_index->cache_nr, o->src_index->cache_tree
  printf "  trees: t[0].size=%u t[1].size=%u\n", t[0].size, t[1].size
  if len == 2
    up
    printf "  (frame merge_working_tree) trees[0]=tree of current commit %s ; trees[1]=tree of target commit %s\n", oid_to_hex(&old_branch_info->commit->maybe_tree->object.oid), oid_to_hex(&new_tree->object.oid)
    down
  end
  bt 6
  continue
end
break traverse_trees if $quiet == 0
commands
  silent
  set $nt = $nt + 1
  printf "=== STOP traverse_trees #%d (tree-walk.c:434) n=%d  info->name='%s' info->pathlen=%d  t[0].size=%u t[1].size=%u  info->fn=", $nt, n, info->name, info->pathlen, t[0].size, t[1].size
  info symbol info->fn
  if $nt <= 2
    bt 6
  end
  continue
end
break traverse_trees_recursive if $quiet == 0
commands
  silent
  printf "=== STOP traverse_trees_recursive (unpack-trees.c:866) n=%d dirmask=0x%lx df_conflicts=0x%lx  names[0]=%s %s  names[1]=%s %s\n", n, dirmask, df_conflicts, names[0].path, oid_to_hex(&names[0].oid), names[1].path, oid_to_hex(&names[1].oid)
  continue
end
break unpack-trees.c:881 if $quiet == 0
commands
  silent
  printf "    -> all_trees_same_as_cache_tree returned nr_entries=%d (>0 would use traverse_by_cache_tree); src_index->cache_tree=%p\n", nr_entries, o->src_index->cache_tree
  continue
end
break unpack_callback if $quiet == 0
commands
  silent
  set $nc = $nc + 1
  printf "=== STOP unpack_callback #%d (unpack-trees.c:1501) dir='%s' mask=%lu dirmask=%lu\n", $nc, info->traverse_path, mask, dirmask
  printf "    names[0] (tree of current commit): path=%s mode=%o oid=%s\n", names[0].path, names[0].mode, oid_to_hex(&names[0].oid)
  printf "    names[1] (tree of target commit):  path=%s mode=%o oid=%s\n", names[1].path, names[1].mode, oid_to_hex(&names[1].oid)
  if $nc == 1
    bt 5
  end
  continue
end
break twoway_merge if $quiet == 0
commands
  silent
  set $nm = $nm + 1
  printf "=== STOP twoway_merge #%d (unpack-trees.c:2910)  merge_size=%d\n", $nm, o->internal.merge_size
  show_ce "current" src[0]
  show_ce "oldtree" src[1]
  show_ce "newtree" src[2]
  printf "    same(cur,old)=%d same(old,new)=%d same(cur,new)=%d\n", same(src[0], src[1]), same(src[1], src[2]), same(src[0], src[2])
  if $nm == 1
    bt 8
  end
  continue
end
break merged_entry if $quiet == 0
commands
  silent
  printf "    -> merged_entry (unpack-trees.c:2558)   ce=%s old=%s\n", ce->name, old ? old->name : "NULL"
  continue
end
break deleted_entry if $quiet == 0
commands
  silent
  printf "    -> deleted_entry (unpack-trees.c:2674)  ce=%s old=%s\n", ce->name, old ? old->name : "NULL"
  continue
end
break keep_entry if $quiet == 0
commands
  silent
  printf "    -> keep_entry (unpack-trees.c:2694)     ce=%s\n", ce->name
  continue
end
break reject_merge if $quiet == 0
commands
  silent
  printf "    -> reject_merge (unpack-trees.c:2197)   ce=%s\n", ce->name
  continue
end
break check_updates
commands
  silent
  printf "=== STOP check_updates (unpack-trees.c:424)   first call comes from unpack_trees (the real one); a second call comes later from show_local_changes -> diff_cache with update=0 and returns early; the rest of the real work is in T2b\n"
  bt 5
  set $quiet = 1
  continue
end
run
