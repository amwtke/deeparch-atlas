# git switch feature: 只看入口函数和 checkout_main 收到的选项, 与 git checkout feature 对比
source /home/lima.guest/lab/deep/ex2/scripts/05-deep-ex2-common.gdb
break cmd_switch
commands
  silent
  printf "=== STOP cmd_switch  (builtin/checkout.c:2038)\n"
  printf "argc=%d argv[1]=%s\n", argc, argv[1]
  bt 3
  continue
end
break checkout_main
commands
  silent
  printf "=== STOP checkout_main  (builtin/checkout.c:1768)\n"
  printf "opts as filled in by the caller (cmd_switch): accept_ref=%d accept_pathspec=%d switch_branch_doing_nothing_is_ok=%d only_merge_on_switching_branches=%d implicit_detach=%d can_switch_when_in_progress=%d orphan_from_empty_tree=%d empty_pathspec_ok=%d dwim_new_local_branch=%d overlay_mode=%d merge=%d\n", opts->accept_ref, opts->accept_pathspec, opts->switch_branch_doing_nothing_is_ok, opts->only_merge_on_switching_branches, opts->implicit_detach, opts->can_switch_when_in_progress, opts->orphan_from_empty_tree, opts->empty_pathspec_ok, opts->dwim_new_local_branch, opts->overlay_mode, opts->merge
  bt 3
  continue
end
break checkout_branch
commands
  silent
  printf "=== STOP checkout_branch  (builtin/checkout.c:1590)\n"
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
  continue
end
break twoway_merge
commands
  silent
  printf "=== STOP twoway_merge  path=%s\n", (src[2] ? src[2]->name : src[0]->name)
  continue
end
run
