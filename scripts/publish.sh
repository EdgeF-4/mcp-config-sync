#!/usr/bin/env bash
#
# Pre-publish gate for mcp-config-sync.
#
# It runs the tests, scans the tracked files for anything that should not ship
# in a public repository, confirms the secret file is not committed, and builds
# the distribution. By default it stops there and prints the publish commands
# without running them. Pass --push <git-remote-url> to actually create the
# remote and push, once you have read the plan and are happy with it.
#
# Usage:
#   scripts/publish.sh                         # dry run: check, build, print plan
#   scripts/publish.sh --push https://github.com/you/mcp-config-sync.git

set -euo pipefail

cd "$(dirname "$0")/.."
ROOT="$(pwd)"

PUSH=0
REMOTE_URL=""
while [ "$#" -gt 0 ]; do
  case "$1" in
    --push)
      PUSH=1
      REMOTE_URL="${2:-}"
      shift 2 || true
      ;;
    *)
      echo "unknown argument: $1" >&2
      exit 2
      ;;
  esac
done

echo "==> Running the test suite"
if command -v pytest >/dev/null 2>&1; then
  pytest -q
else
  python3 -m pytest -q
fi

echo "==> Confirming the secret file is not tracked"
if git ls-files --error-unmatch config.json >/dev/null 2>&1; then
  echo "config.json is tracked by git; it holds tokens and must stay untracked" >&2
  exit 1
fi

echo "==> Scanning tracked files for leftover markers"
# Catch unfinished-work markers and an em-dash (U+2014), which this project's
# prose style avoids. The em-dash is matched by its UTF-8 bytes so this script
# holds no literal one itself.
EMDASH="$(printf '\xe2\x80\x94')"
HITS="$(git ls-files \
  | grep -v '^scripts/publish.sh$' \
  | xargs grep -nE "${EMDASH}|Co-Authored-By|TODO|FIXME|XXX" 2>/dev/null || true)"
if [ -n "$HITS" ]; then
  echo "found leftover markers that should not ship:" >&2
  echo "$HITS" >&2
  exit 1
fi
echo "    clean"

echo "==> Building the distribution"
if ! python3 -m build >/dev/null; then
  echo "distribution build failed; install the development dependencies" >&2
  exit 1
fi
echo "    built sdist and wheel under dist/"

BRANCH="$(git rev-parse --abbrev-ref HEAD)"

if [ "$PUSH" -eq 0 ]; then
  cat <<EOF

All checks passed. Nothing was pushed.

To publish, review the history one more time and then run:

  scripts/publish.sh --push <git-remote-url>

or do it by hand:

  git remote add origin <git-remote-url>
  git push -u origin ${BRANCH}

EOF
  exit 0
fi

if [ -z "$REMOTE_URL" ]; then
  echo "--push needs a git remote url, for example https://github.com/you/repo.git" >&2
  exit 2
fi

echo "==> Pushing ${BRANCH} to ${REMOTE_URL}"
if ! git remote get-url origin >/dev/null 2>&1; then
  git remote add origin "$REMOTE_URL"
fi
git push -u origin "$BRANCH"
echo "Done."
