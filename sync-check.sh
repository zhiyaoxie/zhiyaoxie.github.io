#!/usr/bin/env bash
# Compare the checked-out commit with the publishing branch without merging.
set -euo pipefail
cd "${WEBSITE_DIR:-$(dirname "$0")}"
branch=$(git symbolic-ref -q --short HEAD || echo 'detached HEAD')
echo "当前分支：${branch}，比较目标：origin/master"
changes=$(git status --short --untracked-files=all)
if [[ -n "$changes" ]]; then
  echo '有未提交的本地修改（不计入提交比较）：'
  echo "$changes"
else
  echo '工作区干净。'
fi

if ! git fetch --quiet --no-tags --no-recurse-submodules origin refs/heads/master; then
  echo '无法获取远端 master，未能判断是否最新。请检查网络及 Git 权限。' >&2
  exit 2
fi
if [[ $(git rev-parse --is-shallow-repository) == true ]] && ! git merge-base HEAD FETCH_HEAD >/dev/null; then
  echo '浅克隆的提交历史不完整，无法可靠判断领先或落后数量。' >&2
  exit 2
fi
counts=$(git rev-list --left-right --count HEAD...FETCH_HEAD)
read -r ahead behind <<< "$counts"
if (( behind == 0 && ahead == 0 )); then
  echo '本地提交与 GitHub master 完全一致。'
elif (( behind == 0 )); then
  echo "本地已包含远端最新提交，另有 $ahead 个本地提交未合入远端 master。"
elif (( ahead == 0 )); then
  echo "本地落后 $behind 个提交。"
  if [[ "$branch" == master && -z "$changes" ]]; then
    echo '可运行 bash sync-down.sh 更新。'
  fi
  exit 1
else
  echo "提交历史已分叉：本地领先 $ahead 个提交，落后 $behind 个提交。请先核对双方修改。"
  exit 1
fi
