# 补充场景: 两个分支上有一个完全相同的 lib/ 目录(lib/a.h, lib/sub/b.h), 观察"整棵相同的子树"的捷径
source /home/lima.guest/lab/deep/ex2/scripts/05-deep-ex2-common.gdb
# check_updates 之后 show_local_changes 里的 diff-index 也会走 unpack_trees, 不在本日志的关注范围, 所以之后置 quiet=1
set $quiet = 0
set $nm = 0
break traverse_trees_recursive if $quiet == 0
commands
  silent
  printf "=== STOP traverse_trees_recursive (unpack-trees.c:866) dirmask=0x%lx names[0]=%s %s names[1]=%s %s\n", dirmask, names[0].path, oid_to_hex(&names[0].oid), names[1].path, oid_to_hex(&names[1].oid)
  continue
end
break unpack-trees.c:881 if $quiet == 0
commands
  silent
  printf "    -> all_trees_same_as_cache_tree returned nr_entries=%d\n", nr_entries
  continue
end
break traverse_by_cache_tree if $quiet == 0
commands
  silent
  printf "=== STOP traverse_by_cache_tree (unpack-trees.c:802) pos=%d nr_entries=%d nr_names=%d\n", pos, nr_entries, nr_names
  printf "    first index entry used: %s ... last: %s\n", info->data == 0 ? "?" : ((struct unpack_trees_options *)info->data)->src_index->cache[pos]->name, ((struct unpack_trees_options *)info->data)->src_index->cache[pos+nr_entries-1]->name
  bt 6
  continue
end
break traverse_trees if $quiet == 0
commands
  silent
  printf "=== STOP traverse_trees (tree-walk.c:434) info->name='%s' (entered for this directory)\n", info->name
  continue
end
break unpack_callback if $quiet == 0
commands
  silent
  printf "=== STOP unpack_callback dir='%s' name=%s mask=%lu dirmask=%lu\n", info->traverse_path, names[0].path, mask, dirmask
  continue
end
break twoway_merge if $quiet == 0
commands
  silent
  set $nm = $nm + 1
  printf "=== STOP twoway_merge #%d path=%s\n", $nm, (src[2] ? src[2]->name : src[0]->name)
  show_ce "current" src[0]
  show_ce "oldtree" src[1]
  show_ce "newtree" src[2]
  if src[2] != 0
    if (int)strncmp(src[2]->name, "lib/", 4) == 0
      printf "    (caller chain for a lib/ path:)\n"
      bt 6
    end
  end
  continue
end
break keep_entry if $quiet == 0
commands
  silent
  printf "    -> keep_entry ce=%s\n", ce->name
  continue
end
break merged_entry if $quiet == 0
commands
  silent
  printf "    -> merged_entry ce=%s\n", ce->name
  continue
end
break deleted_entry if $quiet == 0
commands
  silent
  printf "    -> deleted_entry ce=%s\n", ce->name
  continue
end
break check_updates
commands
  silent
  printf "=== STOP check_updates (unpack-trees.c:424): traversal finished; later unpack_trees calls (show_local_changes) are not traced\n"
  set $quiet = 1
  continue
end
run
