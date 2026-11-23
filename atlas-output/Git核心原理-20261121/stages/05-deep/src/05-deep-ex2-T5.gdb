# T5: README.md(两边相同)有本地改动, git checkout feature
source /home/lima.guest/lab/deep/ex2/scripts/05-deep-ex2-common.gdb
set $quiet = 0
set $nm = 0
break unpack_trees if len == 2
commands
  silent
  printf "=== STOP unpack_trees (len=2)\n"
  continue
end
break twoway_merge if $quiet == 0
commands
  silent
  set $nm = $nm + 1
  printf "=== STOP twoway_merge #%d\n", $nm
  show_ce "current" src[0]
  show_ce "oldtree" src[1]
  show_ce "newtree" src[2]
  printf "    same(cur,old)=%d same(old,new)=%d same(cur,new)=%d\n", same(src[0], src[1]), same(src[1], src[2]), same(src[0], src[2])
  printf "    index stat data of current: size=%u mtime=%u ino=%u\n", src[0] ? src[0]->ce_stat_data.sd_size : 0, src[0] ? src[0]->ce_stat_data.sd_mtime.sec : 0, src[0] ? src[0]->ce_stat_data.sd_ino : 0
  continue
end
break merged_entry if $quiet == 0
commands
  silent
  printf "    -> merged_entry ce=%s old=%s\n", ce->name, old ? old->name : "NULL"
  continue
end
break deleted_entry if $quiet == 0
commands
  silent
  printf "    -> deleted_entry ce=%s\n", ce->name
  continue
end
break keep_entry if $quiet == 0
commands
  silent
  printf "    -> keep_entry (unpack-trees.c:2694) ce=%s ce_flags=0x%x stat: size=%u mtime=%u ino=%u   [add_entry() copies this entry, stat data included, into the new index]\n", ce->name, ce->ce_flags, ce->ce_stat_data.sd_size, ce->ce_stat_data.sd_mtime.sec, ce->ce_stat_data.sd_ino
  continue
end
break verify_uptodate
commands
  silent
  printf "=== STOP verify_uptodate !!! %s\n", ce->name
  continue
end
break check_updates if $quiet == 0
commands
  silent
  set $quiet = 1
  printf "=== STOP check_updates (unpack-trees.c:424): entries and flags (UPDATE=0x10000 REMOVE=0x20000 UPTODATE=0x40000 WT_REMOVE=0x400000)\n"
  set $i = 0
  while $i < index->cache_nr
    printf "    [%d] %-18s flags=0x%x%s%s%s\n", $i, index->cache[$i]->name, index->cache[$i]->ce_flags, (index->cache[$i]->ce_flags & 0x10000) ? " UPDATE" : "", (index->cache[$i]->ce_flags & 0x20000) ? " REMOVE" : "", (index->cache[$i]->ce_flags & 0x400000) ? " WT_REMOVE" : ""
    set $i = $i + 1
  end
  continue
end
break checkout_entry_ca
commands
  silent
  printf "=== STOP checkout_entry_ca (entry.c:482) %s\n", ce->name
  continue
end
break write_entry
commands
  silent
  printf "=== STOP write_entry %s\n", ce->name
  continue
end
break write_locked_index
commands
  silent
  printf "=== STOP write_locked_index (read-cache.c:3321) cache_nr=%u\n", istate->cache_nr
  set $i = 0
  while $i < istate->cache_nr
    printf "    [%d] %-18s oid=%s size=%u mtime=%u ino=%u flags=0x%x\n", $i, istate->cache[$i]->name, oid_to_hex(&istate->cache[$i]->oid), istate->cache[$i]->ce_stat_data.sd_size, istate->cache[$i]->ce_stat_data.sd_mtime.sec, istate->cache[$i]->ce_stat_data.sd_ino, istate->cache[$i]->ce_flags
    set $i = $i + 1
  end
  continue
end
break show_local_changes
commands
  silent
  printf "=== STOP show_local_changes (builtin/checkout.c:672): diff-index of target commit vs the new index + work tree, prints 'M<TAB>path' lines\n"
  bt 3
  continue
end
break oneway_diff
commands
  silent
  printf "=== STOP oneway_diff (diff-lib.c) path=%s\n", src[1] ? src[1]->name : src[0]->name
  continue
end
run
