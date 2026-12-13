#!/usr/bin/env bash
# Download master without overwriting local edits.
set -euo pipefail
cd "${WEBSITE_DIR:-$HOME/Documents/Codex/zhiyaoxie-website}"
expected='https://github.com/zhiyaoxie/zhiyaoxie.github.io.git'
if [[ "$(git remote get-url origin)" != "$expected" ]]; then
  echo '停止：origin 不是预期的网站仓库。' >&2; exit 1
fi
if [[ "$(git symbolic-ref --quiet --short HEAD)" != master ]]; then
  echo '停止：请先确认当前工作，并切换到 master。' >&2; exit 1
fi
if [[ -n "$(git status --porcelain --untracked-files=all)" ]]; then
  echo '停止：本地有未提交的修改，请先保存并提交；没有覆盖任何文件。' >&2
  git status --short; exit 1
fi
git fetch origin
git merge --ff-only origin/master
echo '同步完成：本地已包含远程 master 的最新内容。'
git status --short --branch
