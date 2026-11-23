#!/bin/bash
# 准备 ex2 的原版仓库:main=B(b945320), feature=C(916bdbc), 站在 main
. /home/lima.guest/lab/deep/ex2/scripts/05-deep-ex2-lib.sh
say "原版仓库: $PRISTINE"
mkdir -p $EX/work
r "mk_A $PRISTINE && mk_B && mk_C_on_feature && git switch -q main"
cd $PRISTINE
r 'git log --oneline --all --decorate --graph'
r 'for b in HEAD main feature; do echo $b $(git rev-parse --short $b); done'
r 'git ls-tree -r -t main'
r 'git ls-tree -r -t feature'
r 'git cat-file -p main; git cat-file -p feature'
r 'git ls-files --debug | head -12'
r 'git ls-tree -r --abbrev=7 main'
r 'git ls-tree -r --abbrev=7 feature'
r 'git diff --stat main feature'
r 'cat .git/HEAD; git status --short --branch'
r 'git ls-files -s'
say "补充场景: 在 B 之上再提交 lib/(两个文件, 含子目录 lib/sub), 然后在其上做 C 的改动, 使 lib/ 在两个分支上完全相同"
r "mk_A $PRISTINE_LIB && mk_B && mkdir -p lib/sub && printf 'int a(void);\n' > lib/a.h && printf 'int b(void);\n' > lib/sub/b.h && git add lib && commit_at 9 'L: add lib' && mk_C_on_feature && git switch -q main"
cd $PRISTINE_LIB
r 'git log --oneline --all --decorate --graph'
r 'git ls-tree -r --abbrev=7 main'
r 'git rev-parse main:lib feature:lib'
