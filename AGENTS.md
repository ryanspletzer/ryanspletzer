# ryanspletzer/ryanspletzer

GitHub profile README repository.
The `README.md` in this repo renders on
[github.com/ryanspletzer](https://github.com/ryanspletzer).

## Purpose

This is a special GitHub repository whose sole purpose is to display
a profile README on Ryan Spletzer's GitHub profile page.
It contains only a `README.md` (and this file).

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

- Workflow audit (config in `.github/zizmor.yml`): `uvx --exclude-newer "3 days" zizmor@1.33.1 .github/`.
- Spelling (config in `.typos.toml`): `uvx --exclude-newer "3 days" typos@1.53.0`.
- Secret scan of the git history:
  `uvx --exclude-newer "3 days" --from betterleaks-cli@2.0.3 betterleaks git . --redact --no-banner`.
