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

PUSH=0
REMOTE_URL=""
while [ "$#" -gt 0 ]; do
  case "$1" in
    --push)
      if [ "$#" -lt 2 ]; then
        echo "--push requires a remote URL; rerun with --push <git-remote-url>" >&2
        exit 2
      fi
      PUSH=1
      REMOTE_URL="$2"
      shift 2
      ;;
    *)
      echo "unknown argument: $1; run without arguments for a dry run," \
        "or use --push <git-remote-url>" >&2
      exit 2
      ;;
  esac
done

echo "==> Running the test suite"
if command -v pytest >/dev/null 2>&1; then
  if ! pytest -q; then
    echo "tests failed; fix the failures shown above, then retry" >&2
    exit 1
  fi
elif python3 -c "import pytest" >/dev/null 2>&1; then
  if ! python3 -m pytest -q; then
    echo "tests failed; fix the failures shown above, then retry" >&2
    exit 1
  fi
else
  echo "pytest is not installed; run" \
    "'python3 -m pip install -e \".[dev]\"', then retry" >&2
  exit 1
fi

echo "==> Confirming the secret file is not tracked"
set +e
git ls-files --error-unmatch config.json >/dev/null 2>&1
TRACK_STATUS="$?"
set -e
case "$TRACK_STATUS" in
  0)
    echo "config.json is tracked by git; move its values to an untracked file" \
      "and run 'git rm --cached config.json', then retry" >&2
    exit 1
    ;;
  1)
    ;;
  *)
    echo "could not inspect tracked files; run this from a readable git checkout, then retry" >&2
    exit 1
    ;;
esac

echo "==> Scanning tracked files for leftover markers"
# Catch unfinished-work markers and an em-dash (U+2014), which this project's
# prose style avoids. The em-dash is matched by its UTF-8 bytes so this script
# holds no literal one itself.
EMDASH="$(printf '\xe2\x80\x94')"
set +e
HITS="$(
  git grep -nE "${EMDASH}|Co-Authored-By|TODO|FIXME|XXX" \
    -- ':!scripts/publish.sh' 2>/dev/null
)"
GREP_STATUS="$?"
set -e
if [ "$GREP_STATUS" -gt 1 ]; then
  echo "tracked-file scan failed; check git access and the search pattern, then retry" >&2
  exit 1
fi
if [ -n "$HITS" ]; then
  echo "found leftover markers that should not ship; remove them and rerun:" >&2
  echo "$HITS" >&2
  exit 1
fi
echo "    clean"

echo "==> Building the distribution"
if ! python3 -m build --no-isolation >/dev/null; then
  echo "distribution build failed; run" \
    "'python3 -m pip install -e \".[dev]\"', then retry" >&2
  exit 1
fi
echo "    built sdist and wheel under dist/"

if ! BRANCH="$(git rev-parse --abbrev-ref HEAD)"; then
  echo "could not read the current branch; run this from a git checkout, then retry" >&2
  exit 1
fi
if [ "$BRANCH" = "HEAD" ]; then
  echo "refusing to publish a detached commit; create a review branch, then retry" >&2
  exit 1
fi

if [ "$PUSH" -eq 0 ]; then
  cat <<EOF

All checks passed. Nothing was pushed.

To publish, review the history one more time and then run:

  scripts/publish.sh --push <git-remote-url>

EOF
  exit 0
fi

DEFAULT_BRANCH="$(
  git symbolic-ref --short refs/remotes/origin/HEAD 2>/dev/null || true
)"
DEFAULT_BRANCH="${DEFAULT_BRANCH#origin/}"
if [ -n "$DEFAULT_BRANCH" ] && [ "$BRANCH" = "$DEFAULT_BRANCH" ]; then
  echo "refusing to push the default branch ${BRANCH};" \
    "switch to a review branch, then retry" >&2
  exit 1
fi

if git remote get-url origin >/dev/null 2>&1; then
  CONFIGURED_URL="$(git remote get-url origin)"
  if [ "$CONFIGURED_URL" != "$REMOTE_URL" ]; then
    echo "origin is ${CONFIGURED_URL}, not ${REMOTE_URL};" \
      "review the target and pass the configured URL, then retry" >&2
    exit 1
  fi
else
  if ! git remote add origin "$REMOTE_URL"; then
    echo "could not add origin; check the remote URL and repository access, then retry" >&2
    exit 1
  fi
fi

echo "==> Pushing ${BRANCH} to ${REMOTE_URL}"
if ! git push -u origin "$BRANCH"; then
  echo "push failed; check network access, remote permission, and the branch, then retry" >&2
  exit 1
fi
echo "Done."
