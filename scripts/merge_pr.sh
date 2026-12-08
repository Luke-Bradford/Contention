#!/usr/bin/env bash
# Squash-merge one PR of this repository, and nothing else (#240).
#
# Lane sessions may run this without a permission prompt (.claude/settings.json allows exactly this
# script). The script, not the caller, builds the gh argument list: the PR number is the only input,
# the repository is fixed, --admin can't be passed, and environment overrides that could point gh at
# another repository or host are cleared. Merge safety itself stays on GitHub: branch protection on
# main (enforce_admins, strict, the required checks and the review gate) refuses any merge that
# isn't green and approved on its latest commit.
#
# This is a convenience (no prompt for a routine merge), not a security boundary: a session with a
# shell can rewrite this file or call gh directly, and no allow/deny rule can stop that. The boundary
# is GitHub's branch protection.
set -euo pipefail

readonly REPO="Luke-Bradford/Contention"

if [[ $# -ne 1 || ! $1 =~ ^[1-9][0-9]{0,6}$ ]]; then
  echo "usage: scripts/merge_pr.sh <pr-number>" >&2
  exit 2
fi
readonly PR="$1"

unset GH_REPO GH_HOST GH_ENTERPRISE_TOKEN GITHUB_ENTERPRISE_TOKEN

head=$(gh pr view --repo "$REPO" --json headRefOid --jq .headRefOid -- "$PR")
# --match-head-commit: merge only the commit the checks and review ran on.
gh pr merge --repo "$REPO" --squash --match-head-commit "$head" -- "$PR"
