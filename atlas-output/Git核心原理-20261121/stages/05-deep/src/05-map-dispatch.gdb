set breakpoint pending on
break init_git
commands
  silent
  printf "=== STOP init_git (called from main in common-main.c)\n"
  bt 3
  continue
end
break initialize_repository
commands
  silent
  printf "=== STOP initialize_repository\n"
  bt 4
  printf "the_repository = %p ; ->parsed_objects=%p ->index=%p ->gitdir=%p\n", the_repository, the_repository->parsed_objects, the_repository->index, the_repository->gitdir
  continue
end
break cmd_main
commands
  silent
  printf "=== STOP cmd_main\n"
  bt 3
  continue
end
break run_argv
commands
  silent
  printf "=== STOP run_argv\n"
  bt 4
  continue
end
break handle_builtin
commands
  silent
  printf "=== STOP handle_builtin\n"
  bt 5
  continue
end
break run_builtin
commands
  silent
  printf "=== STOP run_builtin (before setup)\n"
  bt 6
  printf "p->cmd=%s  p->option=0x%x  argc=%d\n", p->cmd, p->option, argc
  printf "repo->gitdir=%s  repo->worktree=%s\n", repo->gitdir ? repo->gitdir : "(null)", repo->worktree ? repo->worktree : "(null)"
  printf "sizeof(commands)/sizeof(commands[0]) = %d\n", sizeof(commands)/sizeof(commands[0])
  continue
end
break setup_git_directory
commands
  silent
  printf "=== STOP setup_git_directory (repository discovery)\n"
  bt 5
  continue
end
break repo_set_gitdir
commands
  silent
  printf "=== STOP repo_set_gitdir  root=%s\n", root
  bt 8
  continue
end
break repo_set_worktree
commands
  silent
  printf "=== STOP repo_set_worktree  path=%s\n", path
  bt 8
  continue
end
break setup_work_tree
commands
  silent
  printf "=== STOP setup_work_tree (NEED_WORK_TREE)\n"
  bt 4
  continue
end
break cmd_commit
commands
  silent
  printf "=== STOP cmd_commit\n"
  bt 8
  printf "--- frame 1 = run_builtin: the table entry that was selected\n"
  frame 1
  p *p
  p/x p->option
  printf "RUN_SETUP=%d NEED_WORK_TREE=%d (option & 1)=%d (option & 8)=%d\n", 1, 8, p->option & 1, (p->option & 8) != 0
  printf "prefix=%s\n", prefix ? prefix : "(null)"
  printf "--- the_repository at this moment\n"
  printf "gitdir=%s\ncommondir=%s\nworktree=%s\nindex_file=%s\n", the_repository->gitdir, the_repository->commondir, the_repository->worktree, the_repository->index_file
  printf "hash_algo=%s  ref_storage_format=%d  refs_private=%p\n", the_repository->hash_algo->name, the_repository->ref_storage_format, the_repository->refs_private
  printf "objects->sources->path=%s\n", the_repository->objects->sources->path
  printf "index->cache_nr=%u index->initialized=%d (index not read yet)\n", the_repository->index->cache_nr, the_repository->index->initialized
  continue
end
run
