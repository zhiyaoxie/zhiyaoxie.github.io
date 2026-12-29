#!/usr/bin/env bash
# Commit all non-ignored website changes and publish master.
set -euo pipefail
if [[ $# -gt 1 ]]; then
  echo '用法：bash sync-up.sh ["简短说明这次修改"]' >&2; exit 1
fi
message="${1:-}"
if [[ -z "${message//[[:space:]]/}" ]]; then
  message="Update website"
fi
cd "${WEBSITE_DIR:-$(dirname "$0")}"
is_website_remote() {
  local remote_url="${1%/}"
  remote_url="${remote_url%.git}"
  case "$remote_url" in
    https://github.com/zhiyaoxie/zhiyaoxie.github.io|git@github.com:zhiyaoxie/zhiyaoxie.github.io|ssh://git@github.com/zhiyaoxie/zhiyaoxie.github.io)
      return 0 ;;
    *) return 1 ;;
  esac
}
if ! is_website_remote "$(git remote get-url origin)" || ! is_website_remote "$(git remote get-url --push origin)"; then
  echo '停止：origin 不是预期的网站仓库。' >&2; exit 1
fi
if [[ "$(git symbolic-ref --quiet --short HEAD)" != master ]]; then
  echo '停止：此脚本只发布 master，请先检查当前分支。' >&2; exit 1
fi
if [[ -n "$(git ls-files -u)" ]]; then
  echo '停止：请先解决现有合并冲突。' >&2; exit 1
fi
for state in MERGE_HEAD CHERRY_PICK_HEAD REVERT_HEAD rebase-merge rebase-apply; do
  if [[ -e "$(git rev-parse --git-path "$state")" ]]; then
    echo '停止：请先完成正在进行的 Git 操作。' >&2; exit 1
  fi
done
git var GIT_AUTHOR_IDENT >/dev/null
git fetch origin
if ! git merge-base --is-ancestor origin/master HEAD; then
  if [[ -z "$(git status --porcelain --untracked-files=all)" ]] && git merge-base --is-ancestor HEAD origin/master; then
    git merge --ff-only origin/master
  else
    echo '停止：远程有本地尚未合入的提交。请先处理同步；没有提交、覆盖或强制推送。' >&2
    exit 1
  fi
fi
if [[ -f _tools/export-visitor-stats.py ]] && command -v python3 >/dev/null 2>&1; then
  echo '正在刷新首页访客基准数据 _data/visitor_stats.json ...'
  if ! python3 _tools/export-visitor-stats.py; then
    echo '提示：未能刷新 _data/visitor_stats.json（缺少密钥或网络不可用），将继续使用现有数据提交。' >&2
  fi
fi
echo '即将提交下面所有未忽略的修改，并推送 master，触发网站发布：'
git status --short
git add -A
if ! git diff --cached --quiet; then
  git commit -m "$message"
fi
git push origin HEAD:refs/heads/master
echo '推送完成。上线结果请查看 GitHub Actions 中的 Pages 部署状态。'
