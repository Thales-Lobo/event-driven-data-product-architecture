#!/usr/bin/env python3
"""The links the link check skips (#250): each exclusion's links, and a check from here.

lychee skips what ``lychee.toml`` excludes, so every exclusion is a gap in the ``docs``
job: a link it skips is verified nowhere in CI. A checker that excludes whatever fails
converges on a green result that verifies nothing (F-004, maintainer, 2026-12-20). So
each exclusion is listed in docs/TESTING.md, in "Links the check skips", with why it
exists and how its links were checked instead, and this script is the way to check them:

- with no option, it prints each exclusion's links, the ones lychee skips;
- with ``--request``, it requests each link from where it runs, a workstation rather than
  GitHub's runners, and prints the status and where the link led, for that record;
- ``problems`` is what the unit tests run: an exclusion the record does not list, a row
  of the record that no exclusion has, or an exclusion that skips no link at all.

Links are found as lychee finds them, roughly: in Markdown text, not in code. Stdlib only.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import tomllib
import urllib.error
import urllib.request
from collections.abc import Iterable, Mapping
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = "lychee.toml"
RECORD = "docs/TESTING.md"
RECORD_HEADING = "### Links the check skips"
URL = re.compile(r"https?://[^\s<>()\[\]\"'`|]+")
# lychee reads no link inside code unless told to (--include-verbatim), and this config
# does not tell it to.
FENCE = re.compile(r"^(```|~~~).*?^\1", re.MULTILINE | re.DOTALL)
CODE_SPAN = re.compile(r"`[^`\n]+`")
# Generic, and naming no one: the request is a link check, not a visit.
USER_AGENT = "Mozilla/5.0 (compatible; link-check)"
# Never in a checkout CI reads: git's own files, local copies, and mutmut's.
PRUNED = frozenset({".git", ".venv", ".worktrees", "node_modules", "mutants"})


def exclusions(config: str) -> list[str]:
    """The URL patterns ``lychee.toml`` excludes."""
    return [str(pattern) for pattern in tomllib.loads(config).get("exclude", [])]


def excluded_paths(config: str) -> list[str]:
    return [str(path) for path in tomllib.loads(config).get("exclude_path", [])]


def links(texts: Mapping[str, str]) -> dict[str, set[str]]:
    """Every external link in the Markdown texts, outside code, and the files with it."""
    found: dict[str, set[str]] = {}
    for path, text in texts.items():
        prose = CODE_SPAN.sub(" ", FENCE.sub(" ", text))
        for match in URL.finditer(prose):
            found.setdefault(match.group(0).rstrip(".,;:*_"), set()).add(path)
    return found


def skipped(patterns: Iterable[str], found: Iterable[str]) -> dict[str, list[str]]:
    """Per exclusion, the links it skips."""
    urls = sorted(found)
    return {
        pattern: [url for url in urls if re.search(pattern, url)] for pattern in patterns
    }


def listed(record: str) -> list[str]:
    """The patterns the record's table lists, from the first cell of each row."""
    if RECORD_HEADING not in record:
        return []
    section = record.split(RECORD_HEADING, 1)[1].split("\n#", 1)[0]
    patterns = []
    for line in section.splitlines():
        cell = line.split(" | ", 1)[0].removeprefix("| ").strip()
        if cell.startswith("`") and cell.endswith("`"):
            # A pipe inside a table cell is escaped, code span or not.
            patterns.append(cell[1:-1].replace("\\|", "|"))
    return patterns


def problems(config: str, record: str, texts: Mapping[str, str]) -> list[str]:
    """What makes an exclusion a quiet gap rather than a known one."""
    configured, recorded = exclusions(config), listed(record)
    found: list[str] = [
        f"{CONFIG} excludes {pattern!r}, which {RECORD} does not list"
        for pattern in configured
        if pattern not in recorded
    ]
    found += [
        f"{RECORD} lists {pattern!r}, which {CONFIG} does not exclude"
        for pattern in recorded
        if pattern not in configured
    ]
    found += [
        f"{CONFIG} excludes {pattern!r}, which skips no link: remove it"
        for pattern, urls in skipped(configured, links(texts)).items()
        if not urls
    ]
    return found


def markdown(root: Path, config: str) -> dict[str, str]:
    """The Markdown files lychee reads (its glob is ``./**/*.md``), by path.

    A walk, not ``git ls-files``: mutmut runs the tests in an untracked copy of the
    repository, where git lists nothing (#223).
    """
    ignored = set(excluded_paths(config))
    texts: dict[str, str] = {}
    for directory, subdirectories, files in os.walk(root):
        here = Path(directory).relative_to(root)
        subdirectories[:] = sorted(
            name
            for name in subdirectories
            if name not in PRUNED and (here / name).as_posix() not in ignored
        )
        for name in sorted(files):
            path = (here / name).as_posix()
            if name.endswith(".md") and path not in ignored and name not in ignored:
                texts[path] = (root / path).read_text(encoding="utf-8")
    return texts


def request(url: str) -> tuple[str, str]:
    """The status a GET answers, and the URL it led to."""
    call = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(call, timeout=25) as response:
            return str(response.status), response.geturl()
    except urllib.error.HTTPError as error:
        return str(error.code), error.geturl() or url
    except (urllib.error.URLError, TimeoutError) as error:
        return f"no answer ({error})", url


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--request", action="store_true", help="request every link")
    parser.add_argument("--root", type=Path, default=ROOT, help="the repository's root")
    args = parser.parse_args(argv)

    config = (args.root / CONFIG).read_text(encoding="utf-8")
    texts = markdown(args.root, config)
    for pattern, urls in skipped(exclusions(config), links(texts)).items():
        print(f"{pattern}  ({len(urls)})")
        for url in urls:
            if args.request:
                status, final = request(url)
                led = f" -> {final}" if final != url else ""
                print(f"  {status} {url}{led}")
            else:
                print(f"  {url}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
