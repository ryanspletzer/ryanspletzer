# ryanspletzer/ryanspletzer

GitHub profile README repository.
The `README.md` in this repo renders on
[github.com/ryanspletzer](https://github.com/ryanspletzer).

## Purpose

This is a special GitHub repository whose sole purpose is to display
a profile README on Ryan Spletzer's GitHub profile page.
It contains the `README.md`, the script and workflow that keep parts of it current,
and this file.

## Generated sections

Two sections of `README.md` are generated, each between a pair of marker comments:
`recent_posts` (the newest posts in the blog's Atom feed)
and `projects` (public repos that are not forks, archived, or housekeeping repos, most-starred first).
Never edit between the markers by hand; the next build overwrites it.

- `build_readme.py` rebuilds both sections.
  `uv run --script build_readme.py` prints the diff it would make;
  add `--apply` to write it.
- The Build README workflow (`.github/workflows/readme.yml`) runs the script every hour.
  When the README changed, `.github/scripts/publish-readme.sh` commits it to a
  `chore/update-readme-<stamp>` branch through the API (so the commit is signed),
  opens a pull request, starts CI on the branch, and merges once that run passes.
  GitHub does not count the checks of a run started this way toward the ruleset,
  so the script reports the result as a commit status named CI Summary.
- When that CI fails, the pull request stays open and later runs leave it alone
  until the generated content changes again.
- GitHub disables a scheduled workflow after 60 days without repo activity;
  re-enable it from the Actions tab.

## Constraints

- **GitHub Markdown only** — the README renders on github.com,
  so only GitHub Flavored Markdown features are supported
  (no custom CSS, no JavaScript, no external iframes)
- **Images** must be hosted externally or committed to the repo
  and referenced via raw URLs
- GitHub profile READMEs support HTML subset:
  `<img>`, `<a>`, `<details>`, `<summary>`, `<picture>`, `<source>`,
  `<p>`, `<div>`, `<table>`, `<tr>`, `<td>`, `<th>`, alignment attributes
- SVG badges and shields.io URLs work well for dynamic content
- Keep the README concise — it's a profile introduction, not a resume
- Emojis are welcome here (profile READMEs are casual by convention)

## Owner Context

Ryan Spletzer is a software engineer.
Key interests and tools (drawn from his dotfiles repo):

- **Languages**: PowerShell, Python, TypeScript, Go, Rust, C#/.NET
- **Cloud**: Azure, AWS
- **Tools**: Neovim (LazyVim), tmux, Git, Docker, Homebrew
- **Shells**: zsh (primary), fish, bash, PowerShell
- **OS**: macOS
- Website: [spletzer.com](https://www.spletzer.com)

## Plans

Always write design plans and scratch docs to `plans/` in the repo root.
This directory is gitignored and will not be committed.

## Style

- Use semantic line breaks in source (sentences on new lines)
  for clean diffs, per global agent rules
- Markdown must pass markdownlint-cli2

## Checks

CI runs these on every pull request and push to `main`, along with markdownlint-cli2 and actionlint.

- Python lint and format: `uvx --exclude-newer "3 days" ruff@0.17.6 check .`
  and `uvx --exclude-newer "3 days" ruff@0.17.6 format --check .`.
- Python tests: `uv run --no-project --exclude-newer "3 days" --with pytest pytest`.
- Shell lint: `git ls-files -z '*.sh' '*.bash' | xargs -0 shellcheck`.

- Workflow audit (config in `.github/zizmor.yml`): `uvx --exclude-newer "3 days" zizmor@1.33.1 .github/`.
- Spelling (config in `.typos.toml`): `uvx --exclude-newer "3 days" typos@1.53.0`.
- Secret scan of the git history:
  `uvx --exclude-newer "3 days" --from betterleaks-cli@2.0.3 betterleaks git . --redact --no-banner`.

## House-rule exceptions

- Actions can create pull requests (2026-12-30):
  the Build README workflow opens and merges its own pull request,
  because `main` takes no direct pushes.
  The setting is `can_approve_pull_request_reviews`, which the baseline keeps off.
  Auto-merge stays off; the workflow merges explicitly after CI Summary passes.
