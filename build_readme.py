#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Rebuild the generated sections of the profile README.

Two sections of README.md sit between marker comments and are rewritten here:

    <!-- recent_posts starts --> ... <!-- recent_posts ends -->
    <!-- projects starts -->     ... <!-- projects ends -->

Recent posts come from the blog's Atom feed. Projects are the account's
public repos that are not forks, not archived, and not housekeeping repos,
most-starred first.

Without --apply the script prints the diff it would make and changes nothing.
It ends by printing one outcome: unchanged, would-update, or updated.
A failed fetch or a missing marker exits non-zero and leaves the file alone.
"""

from __future__ import annotations

import argparse
import difflib
import html
import json
import os
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Any

GITHUB_USER = "ryanspletzer"
FEED_URL = "https://www.spletzer.com/atom.xml"
PAGE_SIZE = 100
REPOS_URL = f"https://api.github.com/users/{GITHUB_USER}/repos?type=owner&per_page={PAGE_SIZE}"
POST_LIMIT = 5
# Repos that exist for GitHub's sake rather than as projects.
EXCLUDED_REPOS = frozenset({GITHUB_USER, ".github"})
ATOM = "{http://www.w3.org/2005/Atom}"
TIMEOUT_SECONDS = 30


@dataclass(frozen=True)
class Post:
    title: str
    url: str
    date: str


@dataclass(frozen=True)
class Project:
    name: str
    url: str
    description: str
    stars: int


def fetch(url: str, token: str | None = None) -> bytes:
    """GET a URL, sending the token as a bearer credential when there is one."""
    if not url.startswith("https://"):
        raise ValueError(f"refusing to fetch a non-https URL: {url}")
    headers = {"User-Agent": "profile-readme-builder"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, headers=headers)  # noqa: S310 - https only, checked above
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310 - same
        return response.read()


def parse_feed(feed: bytes, limit: int = POST_LIMIT) -> list[Post]:
    """Return the newest posts in an Atom feed, newest first."""
    # The feed is the owner's own site, fetched over https, and ElementTree
    # does not resolve external entities.
    root = ET.fromstring(feed)  # noqa: S314 - see the comment above
    posts = []
    for entry in root.iter(f"{ATOM}entry"):
        title = entry.findtext(f"{ATOM}title") or ""
        published = entry.findtext(f"{ATOM}published") or entry.findtext(f"{ATOM}updated") or ""
        url = ""
        for link in entry.iter(f"{ATOM}link"):
            if link.get("rel", "alternate") == "alternate":
                url = link.get("href", "")
                break
        if title and url and published:
            # Jekyll writes titles as escaped HTML (type="html").
            posts.append(Post(title=html.unescape(title), url=url, date=published[:10]))
    posts.sort(key=lambda post: post.date, reverse=True)
    return posts[:limit]


def fetch_repos(token: str | None) -> list[dict[str, Any]]:
    """Return every public repo the account owns."""
    repos: list[dict[str, Any]] = []
    page = 1
    while True:
        batch = json.loads(fetch(f"{REPOS_URL}&page={page}", token))
        repos.extend(batch)
        if len(batch) < PAGE_SIZE:
            return repos
        page += 1


def select_projects(repos: list[dict[str, Any]]) -> list[Project]:
    """Keep the active projects, most-starred first, then by name."""
    projects = [
        Project(
            name=repo["name"],
            url=repo["html_url"],
            description=repo.get("description") or "",
            stars=repo.get("stargazers_count", 0),
        )
        for repo in repos
        if not repo.get("fork")
        and not repo.get("archived")
        and not repo.get("private")
        and repo["name"] not in EXCLUDED_REPOS
    ]
    projects.sort(key=lambda project: (-project.stars, project.name.lower()))
    return projects


def escape(text: str) -> str:
    """Make free text safe to place inside a Markdown list item."""
    collapsed = " ".join(text.split())
    return re.sub(r"([\\\[\]<>*_`])", r"\\\1", collapsed)


def render_posts(posts: list[Post]) -> str:
    return "\n".join(f"- [{escape(post.title)}]({post.url}) - {post.date}" for post in posts)


def render_projects(projects: list[Project]) -> str:
    lines = []
    for project in projects:
        line = f"- [{escape(project.name)}]({project.url})"
        if project.description:
            line += f" - {escape(project.description)}"
        lines.append(line)
    return "\n".join(lines)


def replace_chunk(text: str, marker: str, chunk: str) -> str:
    """Replace what sits between a marker's start and end comments."""
    pattern = re.compile(
        rf"<!-- {re.escape(marker)} starts -->.*<!-- {re.escape(marker)} ends -->",
        re.DOTALL,
    )
    if len(pattern.findall(text)) != 1:
        raise ValueError(f"expected exactly one '{marker}' marker pair in the README")
    # Blank lines keep the list valid Markdown next to the comments.
    block = f"<!-- {marker} starts -->\n\n{chunk}\n\n<!-- {marker} ends -->"
    return pattern.sub(lambda _match: block, text)


def build(readme: str, posts: list[Post], projects: list[Project]) -> str:
    """Return the README with both generated sections refreshed."""
    if not posts:
        raise ValueError("the feed has no posts; refusing to empty the section")
    if not projects:
        raise ValueError("no projects were found; refusing to empty the section")
    readme = replace_chunk(readme, "recent_posts", render_posts(posts))
    return replace_chunk(readme, "projects", render_projects(projects))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--apply", action="store_true", help="write the README (default: show the diff)"
    )
    parser.add_argument(
        "--readme",
        type=Path,
        default=Path(__file__).resolve().parent / "README.md",
        help="file to rebuild (default: README.md beside this script)",
    )
    args = parser.parse_args()

    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    current = args.readme.read_text(encoding="utf-8")
    try:
        posts = parse_feed(fetch(FEED_URL))
        projects = select_projects(fetch_repos(token))
        rebuilt = build(current, posts, projects)
    except (OSError, ValueError, ET.ParseError) as error:
        print(f"outcome: failed ({error})", file=sys.stderr)
        return 1

    if rebuilt == current:
        print("outcome: unchanged")
        return 0

    diff = difflib.unified_diff(
        current.splitlines(keepends=True),
        rebuilt.splitlines(keepends=True),
        fromfile=f"{args.readme.name} (current)",
        tofile=f"{args.readme.name} (rebuilt)",
    )
    sys.stdout.writelines(diff)
    if not args.apply:
        print("outcome: would-update (re-run with --apply to write it)")
        return 0
    args.readme.write_text(rebuilt, encoding="utf-8")
    print("outcome: updated")
    return 0


if __name__ == "__main__":
    sys.exit(main())
