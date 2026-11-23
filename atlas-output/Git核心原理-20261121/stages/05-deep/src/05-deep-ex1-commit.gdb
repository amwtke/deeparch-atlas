# 例一 c: git commit -m 'B: add guide' 的关键停靠点
set breakpoint pending on
set print pretty on
set print frame-arguments scalars

break cmd_commit
commands
  silent
  printf "\n=== STOP cmd_commit (builtin/commit.c)\n"
  bt 3
  printf "argc=%d argv[1]=%s argv[2]=%s\n", argc, argv[1], argv[2]
  continue
end

break prepare_to_commit
commands
  silent
  printf "\n=== STOP prepare_to_commit  index_file=%s\n", index_file
  bt 3
  continue
end

break prepare_index
commands
  silent
  printf "\n=== STOP prepare_index  is_status=%d (只是整理 index 用来建树的那一步)\n", is_status
  bt 3
  continue
end

break repo_hold_locked_index
commands
  silent
  printf "\n=== STOP repo_hold_locked_index (拿 index.lock) 调用者:\n"
  bt 3
  continue
end

break refresh_cache_or_die
commands
  silent
  printf "\n=== STOP refresh_cache_or_die  refresh_flags=%d\n", refresh_flags
  continue
end

break cache_tree_update
commands
  silent
  printf "\n=== STOP cache_tree_update  flags=%d  (WRITE_TREE_SILENT=%d)\n", flags, 8
  bt 4
  printf "  istate->cache_nr=%u  root cache_tree: entry_count=%d subtree_nr=%d\n", istate->cache_nr, istate->cache_tree->entry_count, istate->cache_tree->subtree_nr
  set $i = 0
  while $i < istate->cache_tree->subtree_nr
    printf "    已有子树[%d] name=%s entry_count=%d oid=%s\n", $i, istate->cache_tree->down[$i]->name, istate->cache_tree->down[$i]->cache_tree->entry_count, oid_to_hex(&istate->cache_tree->down[$i]->cache_tree->oid)
    set $i = $i + 1
  end
  continue
end

break update_one
commands
  silent
  printf "\n=== STOP update_one  base=\"%s\" baselen=%d (目录路径 = base 的前 baselen 个字符; baselen=0 是根)  entries=%d\n", base, baselen, entries
  printf "  it->entry_count=%d (负=无效)  it->subtree_nr=%d  it->oid=%s\n", it->entry_count, it->subtree_nr, oid_to_hex(&it->oid)
  printf "  cache[0]=%s\n", cache[0]->name
  continue
end

# cache-tree.c:296 = 缓存的树仍有效且对象存在, 直接返回, 不重写
break cache-tree.c:296
commands
  silent
  printf "\n=== STOP cache-tree.c:296 update_one 直接复用缓存 (不重写): base=\"%s\" baselen=%d entry_count=%d oid=%s\n", base, baselen, it->entry_count, oid_to_hex(&it->oid)
  continue
end

# cache-tree.c:458 = 即将把这一层的 tree 内容写成对象
break cache-tree.c:458
commands
  silent
  printf "\n=== STOP cache-tree.c:458 写 tree 对象前: base=\"%s\" baselen=%d  tree 内容长度 buffer.len=%lu  已扫过的 cache 条目数 i=%d\n", base, baselen, (unsigned long)buffer.len, i
  printf "  第一条 tree 条目: %s\n", buffer.buf
  bt 4
  continue
end

# cache-tree.c:464 = 写完, it->oid 已是新 tree 名
break cache-tree.c:464
commands
  silent
  printf "\n=== STOP cache-tree.c:464 tree 写完: base=\"%s\" baselen=%d  新 tree 名 it->oid=%s\n", base, baselen, oid_to_hex(&it->oid)
  continue
end

break odb_write_object_ext
commands
  silent
  printf "\n=== STOP odb_write_object_ext  type=%d(1=commit 2=tree 3=blob) len=%lu\n", type, len
  bt 2
  continue
end

break write_loose_object
commands
  silent
  printf "\n=== STOP write_loose_object  hdr=\"%s\" oid=%s\n", hdr, oid_to_hex(oid)
  continue
end

break finalize_object_file_flags
commands
  silent
  printf "\n=== STOP finalize_object_file_flags\n  tmpfile =%s\n  filename=%s\n", tmpfile, filename
  continue
end

break commit_tree_extended
commands
  silent
  printf "\n=== STOP commit_tree_extended  tree=%s\n", oid_to_hex(tree)
  bt 4
  printf "  author=%s\n  committer=%s (NULL=用环境变量/配置)\n  msg_len=%lu msg=%s", author, committer ? committer : "(null)", (unsigned long)msg_len, msg
  printf "  parents[0]=%s\n", oid_to_hex(&parents->item->object.oid)
  continue
end

# commit.c:1822 = commit 文本已拼好, 即将写成对象
break /home/lima.guest/lab/deep/git-2.53.0/commit.c:1822
commands
  silent
  printf "\n=== STOP commit.c:1822 commit 对象的内容 (buffer.len=%lu), 下面就是被写进对象的文本:\n", (unsigned long)buffer.len
  printf "%s", buffer.buf
  printf "---- (文本结束)\n"
  continue
end

# commit.c:1824 = 写完, *ret 是 commit 名
break /home/lima.guest/lab/deep/git-2.53.0/commit.c:1824
commands
  silent
  printf "\n=== STOP commit.c:1824 commit 写完, 新 commit 名 *ret=%s result=%d\n", oid_to_hex(ret), result
  continue
end

break update_head_with_reflog
commands
  silent
  printf "\n=== STOP update_head_with_reflog (sequencer.c)\n"
  bt 4
  printf "  old_head=%s\n  new_head=%s\n  action=%s msg=%s", oid_to_hex(&old_head->object.oid), oid_to_hex(new_head), action ? action : "(null)", msg->buf
  continue
end

break ref_transaction_update
commands
  silent
  printf "\n=== STOP ref_transaction_update  refname=%s new=%s old=%s flags=%u msg=%s\n", refname, new_oid ? oid_to_hex(new_oid) : "(null)", old_oid ? oid_to_hex(old_oid) : "(null)", flags, msg ? msg : "(null)"
  continue
end

break ref_transaction_commit
commands
  silent
  printf "\n=== STOP ref_transaction_commit  transaction->nr=%lu\n", (unsigned long)transaction->nr
  continue
end

break files_transaction_prepare
commands
  silent
  printf "\n=== STOP files_transaction_prepare (backend 的 prepare: 给每个 ref 拿 .lock)\n"
  bt 5
  continue
end

break lock_ref_for_update
commands
  silent
  printf "\n=== STOP lock_ref_for_update  update->refname=%s\n", update->refname
  continue
end

break lock_ref_oid_basic
commands
  silent
  printf "\n=== STOP lock_ref_oid_basic  refname=%s\n", refname
  bt 6
  continue
end

break write_ref_to_lockfile
commands
  silent
  printf "\n=== STOP write_ref_to_lockfile  ref=%s  写入 lockfile 的新名字=%s  (lock->old_oid=%s)\n", lock->ref_name, oid_to_hex(oid), oid_to_hex(&lock->old_oid)
  printf "  lockfile 路径=%s\n", lock->lk.tempfile->filename.buf
  bt 7
  continue
end

break files_transaction_finish
commands
  silent
  printf "\n=== STOP files_transaction_finish (backend 的 finish: 追加 reflog 并 rename lock)\n"
  bt 5
  continue
end

break files_log_ref_write
commands
  silent
  printf "\n=== STOP files_log_ref_write  refname=%s\n  old=%s\n  new=%s\n  msg=%s", refname, oid_to_hex(old_oid), oid_to_hex(new_oid), msg
  bt 6
  continue
end

break log_ref_write_fd
commands
  silent
  printf "\n=== STOP log_ref_write_fd  fd=%d  (追加这一行到 reflog 文件)  committer=%s\n", fd, committer ? committer : "(null: 稍后取 git_committer_info)"
  continue
end

break commit_ref_update
commands
  silent
  printf "\n=== STOP commit_ref_update  ref=%s\n", lock->ref_name
  continue
end

break commit_ref
commands
  silent
  printf "\n=== STOP commit_ref  lock path=%s (commit_lock_file 内 rename 到 %s)\n", lock->lk.tempfile->filename.buf, lock->ref_name
  bt 6
  continue
end

break commit_index_files
commands
  silent
  printf "\n=== STOP commit_index_files  commit_style=%d (名字见下一行; AS_IS 什么都不做, index 已在 prepare_index 里写完)\n", commit_style
  p commit_style
  continue
end

break run_auto_maintenance
commands
  silent
  printf "\n=== STOP run_auto_maintenance quiet=%d (会起 git maintenance run --auto 子进程)\n", quiet
  continue
end

break write_locked_index
commands
  silent
  printf "\n=== STOP write_locked_index  flags=0x%x cache_changed=0x%x\n", flags, istate->cache_changed
  bt 4
  continue
end

break do_write_index
commands
  silent
  printf "\n=== STOP do_write_index  cache_nr=%u  root cache_tree entry_count=%d subtree_nr=%d  oid=%s\n", istate->cache_nr, istate->cache_tree->entry_count, istate->cache_tree->subtree_nr, oid_to_hex(&istate->cache_tree->oid)
  continue
end

run
