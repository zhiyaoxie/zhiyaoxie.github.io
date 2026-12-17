#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ "${1:-}" == "cities" ]]; then
  shift
  exec python3 _tools/posthog-stats.py --table "$@"
fi
if [[ "${1:-}" == "--help" ]]; then
  echo "PostHog: bash visitor-stats.sh cities --help"
fi
exec python3 _tools/visitor-stats.py "$@"
