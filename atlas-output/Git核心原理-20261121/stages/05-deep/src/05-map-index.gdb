set breakpoint pending on
break do_read_index
commands
  silent
  printf "=== STOP do_read_index  path=%s must_exist=%d\n", path, must_exist
  bt 9
  continue
end
break cache_tree_read
commands
  silent
  printf "=== STOP cache_tree_read (TREE extension, %lu bytes)\n", size
  bt 5
  x/40xb buffer
  continue
end
break post_read_index_from
commands
  silent
  printf "=== STOP post_read_index_from: the index is fully loaded\n"
  bt 8
  printf "version=%u cache_nr=%u cache_alloc=%u cache_changed=%u sparse_index=%d initialized=%d\n", istate->version, istate->cache_nr, istate->cache_alloc, istate->cache_changed, istate->sparse_index, istate->initialized
  printf "name_hash_initialized=%d (name hash is built lazily)  cache_tree=%p  resolve_undo=%p  split_index=%p  untracked=%p\n", istate->name_hash_initialized, istate->cache_tree, istate->resolve_undo, istate->split_index, istate->untracked
  printf "index file checksum (istate->oid) = %s\n", oid_to_hex(&istate->oid)
  printf "timestamp (mtime of .git/index) = %u.%09u\n", istate->timestamp.sec, istate->timestamp.nsec
  printf "--- *istate->cache[0]\n"
  p *istate->cache[0]
  printf "name=%s  namelen=%u  mode=0%o  flags=0x%x  stage=%d  oid=%s\n", istate->cache[0]->name, istate->cache[0]->ce_namelen, istate->cache[0]->ce_mode, istate->cache[0]->ce_flags, (istate->cache[0]->ce_flags & 0x3000) >> 12, oid_to_hex(&istate->cache[0]->oid)
  printf "--- all entries\n"
  set $i = 0
  while $i < istate->cache_nr
    printf "[%d] %-14s mode=0%o flags=0x%x size=%u ino=%u mtime=%u.%09u oid=%s\n", $i, istate->cache[$i]->name, istate->cache[$i]->ce_mode, istate->cache[$i]->ce_flags, istate->cache[$i]->ce_stat_data.sd_size, istate->cache[$i]->ce_stat_data.sd_ino, istate->cache[$i]->ce_stat_data.sd_mtime.sec, istate->cache[$i]->ce_stat_data.sd_mtime.nsec, oid_to_hex(&istate->cache[$i]->oid)
    set $i = $i + 1
  end
  printf "--- *istate->cache_tree (root of the TREE extension)\n"
  p *istate->cache_tree
  printf "root: entry_count=%d subtree_nr=%d oid=%s\n", istate->cache_tree->entry_count, istate->cache_tree->subtree_nr, oid_to_hex(&istate->cache_tree->oid)
  set $j = 0
  while $j < istate->cache_tree->subtree_nr
    printf "  sub[%d] name=%s entry_count=%d subtree_nr=%d oid=%s\n", $j, istate->cache_tree->down[$j]->name, istate->cache_tree->down[$j]->cache_tree->entry_count, istate->cache_tree->down[$j]->cache_tree->subtree_nr, oid_to_hex(&istate->cache_tree->down[$j]->cache_tree->oid)
    set $j = $j + 1
  end
  printf "--- name_hash / dir_hash\n"
  p istate->name_hash.tablesize
  p istate->dir_hash.tablesize
  continue
end
run
