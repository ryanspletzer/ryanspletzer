#!/usr/bin/env bash
# Land a rebuilt README.md on the default branch through a pull request.
#
# The protect-main ruleset takes no direct pushes: a change needs a pull
# request, signed commits, and a green CI Summary. So this script commits the
# rebuilt README to a new branch through the API (which signs it), opens a
# pull request, starts CI on the branch, waits for that run, reports its result
# as the CI Summary commit status, and merges.
#
# Without --apply it prints what it would do and changes nothing.
# It ends by printing one outcome:
#   unchanged         README.md has no uncommitted change
#   would-publish     dry run; a change is waiting
#   already-proposed  an open pull request already carries this exact README
#   merged            the pull request was opened, passed CI, and merged
# Anything else exits non-zero and leaves the pull request open to be read.
#
# Required environment:
#   GH_TOKEN           token with contents, pull-requests, actions, and
#                      statuses write
#   GITHUB_REPOSITORY  owner/name
#   DEFAULT_BRANCH     branch the pull request targets
# Optional environment:
#   CI_TIMEOUT_SECONDS how long to wait for the CI run (default 900)
set -euo pipefail

apply=false
if [[ "${1:-}" == "--apply" ]]; then
  apply=true
elif [[ $# -gt 0 ]]; then
  echo "usage: $0 [--apply]" >&2
  exit 2
fi

: "${GH_TOKEN:?}" "${GITHUB_REPOSITORY:?}" "${DEFAULT_BRANCH:?}"
export GH_REPO="$GITHUB_REPOSITORY"

readonly prefix="chore/update-readme-"
readonly message="docs: update the generated readme sections"
readonly required_check="CI Summary"
readonly ci_workflow="ci.yml"
ci_timeout="${CI_TIMEOUT_SECONDS:-900}"

cd "$(git rev-parse --show-toplevel)"

if git diff --quiet -- README.md; then
  echo "outcome: unchanged"
  exit 0
fi

if [[ "$apply" != true ]]; then
  echo "Would open a pull request from a new ${prefix}<stamp> branch and merge it once $required_check passes."
  echo "outcome: would-publish"
  exit 0
fi

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

# An earlier run's pull request stays open when its CI failed. Leave it alone
# when it already proposes this README, so a failure is reported once rather
# than on every run; replace it when the content has moved on.
while IFS=$'\t' read -r number branch; do
  [[ "$branch" == "$prefix"* ]] || continue
  gh api -H "Accept: application/vnd.github.raw" \
    "repos/$GITHUB_REPOSITORY/contents/README.md?ref=$branch" >"$work/proposed.md"
  if cmp -s "$work/proposed.md" README.md; then
    echo "Pull request #$number already proposes this README."
    echo "outcome: already-proposed"
    exit 0
  fi
  gh pr close "$number" --delete-branch --comment "Superseded by a newer rebuild of the README."
done < <(gh pr list --state open --json number,headRefName \
  --jq '.[] | [.number, .headRefName] | @tsv')

branch="${prefix}$(date -u +%Y%m%d-%H%M%S)"
gh api "repos/$GITHUB_REPOSITORY/git/refs" \
  -f ref="refs/heads/$branch" -f sha="$(git rev-parse HEAD)" --silent

git add README.md
BRANCH="$branch" COMMIT_MESSAGE="$message" "$(dirname "$0")/commit-staged-via-api.sh"

body="$(
  cat <<'EOF'
The scheduled build found that the blog feed or the list of public repos
changed, and rebuilt the generated sections of `README.md` with `build_readme.py`.

Opened and merged by the Build README workflow once CI Summary passes.
EOF
)"
url="$(gh pr create --head "$branch" --base "$DEFAULT_BRANCH" --title "$message" --body "$body")"
echo "Opened $url"

# A pull request opened with the workflow token does not start workflows,
# so CI is started on the branch by hand.
gh workflow run "$ci_workflow" --ref "$branch"

# Wait on the run itself, not on the pull request's checks: GitHub leaves the
# checks of a workflow_dispatch run out of the pull request. The branch is new,
# so its only dispatched run is the one just started.
deadline=$((SECONDS + ci_timeout))
while true; do
  # A failed lookup is retried until the deadline; its error stays in the log.
  run="$(gh run list --workflow "$ci_workflow" --branch "$branch" --event workflow_dispatch \
    --limit 1 --json status,conclusion,headSha,url \
    --jq '.[] | select(.status == "completed") | [.conclusion, .headSha, .url] | @tsv' || true)"
  [[ -z "$run" ]] || break
  if ((SECONDS >= deadline)); then
    echo "CI did not finish within ${ci_timeout}s; leaving $url open." >&2
    exit 1
  fi
  sleep 10
done
IFS=$'\t' read -r conclusion sha run_url <<<"$run"

if [[ "$conclusion" != success ]]; then
  echo "CI ended as '$conclusion' ($run_url); leaving $url open." >&2
  exit 1
fi

# For the same reason the run's own CI Summary check does not satisfy the
# ruleset, but a commit status of that name does. Report the result as one, on
# the commit CI tested.
gh api "repos/$GITHUB_REPOSITORY/statuses/$sha" --silent \
  -f state=success -f context="$required_check" \
  -f description="CI passed on this commit" -f target_url="$run_url"

# GitHub can take a moment to count the new status, so a refused merge is tried
# again a few times. The repo deletes head branches on merge.
for _ in 1 2 3 4 5; do
  if gh pr merge "$url" --merge; then
    echo "outcome: merged"
    exit 0
  fi
  sleep 5
done
echo "The merge was refused; leaving $url open." >&2
exit 1
