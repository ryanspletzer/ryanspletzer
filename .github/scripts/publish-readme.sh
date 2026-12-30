#!/usr/bin/env bash
# Land a rebuilt README.md on the default branch through a pull request.
#
# The protect-main ruleset takes no direct pushes: a change needs a pull
# request, signed commits, and a green CI Summary. So this script commits the
# rebuilt README to a new branch through the API (which signs it), opens a
# pull request, starts CI on the branch, waits for CI Summary, and merges.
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
#   GH_TOKEN           token with contents, pull-requests, and actions write
#   GITHUB_REPOSITORY  owner/name
#   DEFAULT_BRANCH     branch the pull request targets
# Optional environment:
#   CI_TIMEOUT_SECONDS how long to wait for CI Summary (default 900)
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
# so CI is started on the branch by hand. Its checks land on the same commit.
gh workflow run "$ci_workflow" --ref "$branch"

deadline=$((SECONDS + ci_timeout))
while true; do
  # gh exits non-zero while checks are pending or absent; only the JSON matters here.
  state="$(gh pr checks "$url" --json name,bucket \
    --jq ".[] | select(.name == \"$required_check\") | .bucket" 2>/dev/null | head -n 1 || true)"
  case "$state" in
    pass) break ;;
    fail | cancel | skipping)
      echo "$required_check ended as '$state'; leaving $url open." >&2
      exit 1
      ;;
  esac
  if ((SECONDS >= deadline)); then
    echo "$required_check did not finish within ${ci_timeout}s; leaving $url open." >&2
    exit 1
  fi
  sleep 10
done

# The repo deletes head branches on merge.
gh pr merge "$url" --merge
echo "outcome: merged"
