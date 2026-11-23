#!/bin/bash
# 2e: 比较两次运行 (O3 在 play/, O3b 在 play-2/)。在 Mac 上运行本脚本 (只读 diff, 不涉及 git)。
# 先把第二次日志里的目录名 play-2 换成 play, 再 diff; 差异就是与时间/随机相关的行。
cd "$(dirname "$0")/logs" || exit 1
echo '$ diff <(cat O3-first-commit-run.log) <(sed "s/play-2/play/g" O3b-first-commit-run-2.log)'
diff <(cat O3-first-commit-run.log) <(sed 's/play-2/play/g' O3b-first-commit-run-2.log)
echo "exit=$?"
echo '# 以下: 两次运行中不随时间变化的关键值是否一致'
for k in 'bcaf36bf291377edeb6b24e6ff1fb9e95b462643' '73bbadfc2816d60f7d945638abaf48cddaf942b0' '3b18e512dba79e4c8300dd08aeb37f8e728b8dad' '15075f974ab213a11df1090a24868390d7791f38'; do
  echo "$k: run1=$(grep -c $k O3-first-commit-run.log) lines, run2=$(grep -c $k O3b-first-commit-run-2.log) lines"
done
