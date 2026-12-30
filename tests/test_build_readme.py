"""Tests for build_readme.py: parsing, selection, rendering, and replacement."""

from __future__ import annotations

import pytest

import build_readme
from build_readme import Post, Project

FEED = b"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>Blog</title>
  <link href="https://example.com/atom.xml" rel="self"/>
  <entry>
    <title type="html">Older &amp;amp; wiser</title>
    <link href="https://example.com/older/" rel="alternate" type="text/html"/>
    <published>2026-01-02T00:00:00+00:00</published>
  </entry>
  <entry>
    <title type="html">Newest</title>
    <link href="https://example.com/newest/" rel="alternate" type="text/html"/>
    <published>2026-03-04T00:00:00+00:00</published>
  </entry>
  <entry>
    <title type="html">No link</title>
    <published>2026-05-06T00:00:00+00:00</published>
  </entry>
</feed>
"""

README = """intro

<!-- recent_posts starts -->
stale
<!-- recent_posts ends -->

middle

<!-- projects starts -->
<!-- projects ends -->

outro
"""


def repo(name: str, **fields: object) -> dict[str, object]:
    base: dict[str, object] = {
        "name": name,
        "html_url": f"https://github.com/someone/{name}",
        "description": f"About {name}",
        "stargazers_count": 0,
        "fork": False,
        "archived": False,
        "private": False,
    }
    return base | fields


def test_parse_feed_orders_newest_first_and_unescapes_titles() -> None:
    posts = build_readme.parse_feed(FEED)

    assert posts == [
        Post(title="Newest", url="https://example.com/newest/", date="2026-03-04"),
        Post(title="Older & wiser", url="https://example.com/older/", date="2026-01-02"),
    ]


def test_parse_feed_honours_the_limit() -> None:
    assert [post.title for post in build_readme.parse_feed(FEED, limit=1)] == ["Newest"]


def test_select_projects_drops_forks_archives_and_housekeeping_repos() -> None:
    repos = [
        repo("kept"),
        repo("a-fork", fork=True),
        repo("old", archived=True),
        repo("hidden", private=True),
        repo(".github"),
        repo(build_readme.GITHUB_USER),
    ]

    assert [project.name for project in build_readme.select_projects(repos)] == ["kept"]


def test_select_projects_sorts_by_stars_then_name() -> None:
    repos = [
        repo("beta", stargazers_count=1),
        repo("Alpha", stargazers_count=1),
        repo("popular", stargazers_count=9),
    ]

    names = [project.name for project in build_readme.select_projects(repos)]

    assert names == ["popular", "Alpha", "beta"]


def test_select_projects_tolerates_a_missing_description() -> None:
    (project,) = build_readme.select_projects([repo("bare", description=None)])

    assert project.description == ""
    assert build_readme.render_projects([project]) == "- [bare](https://github.com/someone/bare)"


def test_escape_neutralises_markdown_and_collapses_whitespace() -> None:
    assert build_readme.escape("a [b]  *c*\n<d>") == r"a \[b\] \*c\* \<d\>"


def test_build_replaces_both_sections_and_keeps_the_rest() -> None:
    posts = [Post(title="Hello", url="https://example.com/hello/", date="2026-03-04")]
    projects = [
        Project(name="tool", url="https://github.com/someone/tool", description="A tool", stars=2)
    ]

    rebuilt = build_readme.build(README, posts, projects)

    assert (
        rebuilt
        == """intro

<!-- recent_posts starts -->

- [Hello](https://example.com/hello/) - 2026-03-04

<!-- recent_posts ends -->

middle

<!-- projects starts -->

- [tool](https://github.com/someone/tool) - A tool

<!-- projects ends -->

outro
"""
    )
    assert build_readme.build(rebuilt, posts, projects) == rebuilt


def test_replace_chunk_keeps_backslashes_in_the_chunk() -> None:
    rebuilt = build_readme.replace_chunk(README, "projects", r"- a \[b\] \1")

    assert r"- a \[b\] \1" in rebuilt


def test_replace_chunk_rejects_a_missing_marker() -> None:
    with pytest.raises(ValueError, match="nope"):
        build_readme.replace_chunk(README, "nope", "x")


def test_build_refuses_to_empty_a_section() -> None:
    project = Project(name="tool", url="https://github.com/someone/tool", description="", stars=0)

    with pytest.raises(ValueError, match="no posts"):
        build_readme.build(README, [], [project])
