# 例一 c: git add docs/guide.md 的关键停靠点。用法: gdbrun.sh 本文件 -- git add docs/guide.md
set breakpoint pending on
set print pretty on
set print frame-arguments scalars

break cmd_add
commands
  silent
  printf "\n=== STOP cmd_add (builtin/add.c)\n"
  bt 4
  printf "argc=%d argv[1]=%s argv[2]=%s prefix=%s\n", argc, argv[1], argv[2], prefix ? prefix : "(null)"
  continue
end

break repo_hold_locked_index
commands
  silent
  printf "\n=== STOP repo_hold_locked_index (拿 index.lock)\n"
  bt 4
  continue
end

break create_tempfile
commands
  silent
  printf "\n=== STOP create_tempfile  path=%s\n", path
  bt 6
  continue
end

break add_files
commands
  silent
  printf "\n=== STOP add_files: dir->nr=%d (要加的路径数)\n", dir->nr
  printf "dir->entries[0]->name=%s\n", dir->entries[0]->name
  bt 3
  continue
end

break add_file_to_index
commands
  silent
  printf "\n=== STOP add_file_to_index  path=%s flags=%d  istate->cache_nr=%u\n", path, flags, istate->cache_nr
  bt 5
  continue
end

break add_to_index
commands
  silent
  printf "\n=== STOP add_to_index  path=%s flags=%d\n", path, flags
  printf "struct stat (lstat 的结果, 下面几项会被抄进 cache_entry):\n"
  printf "  st_mode=0%o st_size=%ld st_dev=%lu st_ino=%lu st_uid=%u st_gid=%u\n", st->st_mode, st->st_size, st->st_dev, st->st_ino, st->st_uid, st->st_gid
  printf "  st_ctim=%ld.%09ld st_mtim=%ld.%09ld\n", st->st_ctim.tv_sec, st->st_ctim.tv_nsec, st->st_mtim.tv_sec, st->st_mtim.tv_nsec
  continue
end

break fill_stat_cache_info
commands
  silent
  printf "\n=== STOP fill_stat_cache_info (把 lstat 结果抄进 ce->ce_stat_data, 普通文件再置 CE_UPTODATE=0x40000)\n"
  bt 3
  printf "  ce->name=%s  调用前 ce_flags=0x%x\n", ce->name, ce->ce_flags
  continue
end

break index_path
commands
  silent
  printf "\n=== STOP index_path  path=%s  (此时调用者 add_to_index 里的 ce 已经填好 stat 和 mode, oid 还没有)\n", path
  frame 1
  printf "caller ce: name=%s ce_namelen=%u ce_mode=0%o ce_flags=0x%x oid(尚空)=%s\n", ce->name, ce->ce_namelen, ce->ce_mode, ce->ce_flags, oid_to_hex(&ce->oid)
  p ce->ce_stat_data
  printf "hash_flags(index_path 的 flags 参数)见下一行\n"
  frame 0
  printf "flags=0x%x (INDEX_WRITE_OBJECT=%d)\n", flags, 1
  bt 6
  continue
end

break index_fd
commands
  silent
  printf "\n=== STOP index_fd  path=%s type=%d(3=OBJ_BLOB) fd=%d st_size=%ld flags=0x%x\n", path, type, fd, st->st_size, flags
  continue
end

break index_core
commands
  silent
  printf "\n=== STOP index_core  size=%lu (文件小于 big_file_threshold 才走这里)\n", size
  continue
end

break index_mem
commands
  silent
  printf "\n=== STOP index_mem  path=%s size=%lu type=%d flags=0x%x\n", path, (unsigned long)size, type, flags
  printf "buf(文件内容, 44 字节):\n"
  p *(char (*)[44])buf
  continue
end

break odb_write_object_ext
commands
  silent
  printf "\n=== STOP odb_write_object_ext  len=%lu type=%d flags=0x%x\n", len, type, flags
  bt 8
  continue
end

break odb_source_loose_write_object
commands
  silent
  printf "\n=== STOP odb_source_loose_write_object  source->path=%s len=%lu type=%d\n", source->path, len, type
  continue
end

break odb_freshen_object
commands
  silent
  printf "\n=== STOP odb_freshen_object  oid=%s (已经有同名对象就不再写)\n", oid_to_hex(oid)
  continue
end

break write_loose_object
commands
  silent
  printf "\n=== STOP write_loose_object\n"
  bt 5
  printf "hdr=\"%s\" hdrlen=%d len=%lu\n", hdr, hdrlen, len
  printf "oid(对象名)=%s\n", oid_to_hex(oid)
  printf "source->path=%s\n", source->path
  continue
end

break create_tmpfile
commands
  silent
  printf "\n=== STOP create_tmpfile  filename(最终路径)=%s\n", filename
  continue
end

break close_loose_object
commands
  silent
  printf "\n=== STOP close_loose_object  fd=%d tmp filename=%s (压缩数据已写完)\n", fd, filename
  continue
end

break finalize_object_file_flags
commands
  silent
  printf "\n=== STOP finalize_object_file_flags  flags=%d\n  tmpfile  =%s\n  filename =%s\n  object_creation_mode=%d (0=用 link, 1=用 rename)\n", flags, tmpfile, filename, object_creation_mode
  bt 6
  continue
end

break add_index_entry
commands
  silent
  printf "\n=== STOP add_index_entry  option=0x%x  插入前 cache_nr=%u\n", option, istate->cache_nr
  bt 4
  printf "new cache_entry: name=%s namelen=%u ce_mode=0%o ce_flags=0x%x oid=%s\n", ce->name, ce->ce_namelen, ce->ce_mode, ce->ce_flags, oid_to_hex(&ce->oid)
  printf "  stat_data: ctime=%u.%09u mtime=%u.%09u dev=%u ino=%u uid=%u gid=%u size=%u\n", ce->ce_stat_data.sd_ctime.sec, ce->ce_stat_data.sd_ctime.nsec, ce->ce_stat_data.sd_mtime.sec, ce->ce_stat_data.sd_mtime.nsec, ce->ce_stat_data.sd_dev, ce->ce_stat_data.sd_ino, ce->ce_stat_data.sd_uid, ce->ce_stat_data.sd_gid, ce->ce_stat_data.sd_size
  printf "  插入前 root cache_tree: entry_count=%d subtree_nr=%d\n", istate->cache_tree->entry_count, istate->cache_tree->subtree_nr
  continue
end

break cache_tree_invalidate_path
commands
  silent
  printf "\n=== STOP cache_tree_invalidate_path  path=%s\n", path
  bt 4
  printf "  调用前 root: entry_count=%d subtree_nr=%d oid=%s\n", istate->cache_tree->entry_count, istate->cache_tree->subtree_nr, oid_to_hex(&istate->cache_tree->oid)
  continue
end

break write_locked_index
commands
  silent
  printf "\n=== STOP write_locked_index  flags=0x%x cache_changed=0x%x cache_nr=%u\n", flags, istate->cache_changed, istate->cache_nr
  bt 4
  continue
end

break do_write_index
commands
  silent
  printf "\n=== STOP do_write_index  write_extensions=0x%x flags=0x%x\n", write_extensions, flags
  bt 5
  printf "  istate->cache_nr=%u (写进 index 的条目数)  drop_cache_tree=%d\n", istate->cache_nr, istate->drop_cache_tree
  printf "  istate->cache_tree root: entry_count=%d (负数=无效) subtree_nr=%d\n", istate->cache_tree->entry_count, istate->cache_tree->subtree_nr
  set $i = 0
  while $i < istate->cache_tree->subtree_nr
    printf "    subtree[%d] name=%s entry_count=%d oid=%s\n", $i, istate->cache_tree->down[$i]->name, istate->cache_tree->down[$i]->cache_tree->entry_count, oid_to_hex(&istate->cache_tree->down[$i]->cache_tree->oid)
    set $i = $i + 1
  end
  set $i = 0
  while $i < istate->cache_nr
    printf "  cache[%d] %s oid=%s\n", $i, istate->cache[$i]->name, oid_to_hex(&istate->cache[$i]->oid)
    set $i = $i + 1
  end
  continue
end

break cache_tree_write
commands
  silent
  printf "\n=== STOP cache_tree_write (扩展 TREE 被写出)  root->entry_count=%d subtree_nr=%d\n", root->entry_count, root->subtree_nr
  bt 4
  continue
end

break commit_lock_file
commands
  silent
  printf "\n=== STOP commit_lock_file (index.lock -> index 的 rename 发生在这里面)  lock=%s\n", lk->tempfile->filename.buf
  bt 5
  continue
end

run
