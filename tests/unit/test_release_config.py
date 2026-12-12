"""What the release notes show, and who may use the type they hide (ADR 0008, decision 2).

The notes record the engineering of the artifact: every type is shown except `style` and
`deps`, the type reserved for Dependabot's automated updates. Each test reads the file
that decides it.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
# Every type that changes behaviour, reproducibility or the recorded reasoning.
SHOWN = {
    "feat",
    "fix",
    "perf",
    "revert",
    "refactor",
    "docs",
    "test",
    "ci",
    "build",
    "chore",
}
HIDDEN = {"style", "deps"}
# A local commit's type that never reaches main (#182): the pre-push hook refuses to push
# it, and squash merges take the PR title, which the pr-title job checks.
LOCAL = {"wip"}


def _sections() -> list[dict[str, object]]:
    config = json.loads((ROOT / "release-please-config.json").read_text())
    sections: list[dict[str, object]] = config["packages"]["."]["changelog-sections"]
    return sections


def _pr_title_script() -> str:
    """The `run` block of the `pr-title` job, as the runner executes it."""
    lines = (ROOT / ".github" / "workflows" / "ci.yml").read_text().splitlines()
    job = lines.index("  pr-title:")
    start = next(i for i in range(job, len(lines)) if lines[i].strip() == "run: |")
    indent = len(lines[start]) - len(lines[start].lstrip())
    body = []
    for line in lines[start + 1 :]:
        if line.strip() and len(line) - len(line.lstrip()) <= indent:
            break
        body.append(line)
    return textwrap.dedent("\n".join(body))


def _title_passes(title: str, author: str) -> bool:
    env = {"PATH": os.environ["PATH"], "TITLE": title, "AUTHOR": author}
    result = subprocess.run(
        ["bash", "-c", _pr_title_script()], env=env, capture_output=True, check=False
    )
    return result.returncode == 0


def test_the_notes_hide_only_style_and_automated_updates() -> None:
    sections = _sections()
    hidden = {str(s["type"]) for s in sections if s.get("hidden")}
    shown = {str(s["type"]) for s in sections if not s.get("hidden")}
    assert (shown, hidden) == (SHOWN, HIDDEN)


def test_every_type_a_commit_may_carry_has_a_section() -> None:
    # A type with no section is dropped from the notes silently, so the commit-msg hook's
    # list and the notes must agree, except for the local type no merge can carry.
    hook = (ROOT / ".pre-commit-config.yaml").read_text()
    args = re.search(
        r"id: conventional-pre-commit\n.*\n\s+args: \[--strict, ([^\]]+)\]", hook
    )
    assert args is not None
    allowed = {kind.strip() for kind in args.group(1).split(",")}
    assert allowed == SHOWN | LOCAL
    assert {str(s["type"]) for s in _sections()} == (allowed - LOCAL) | HIDDEN


def test_dependabot_titles_every_update_with_the_hidden_type() -> None:
    config = (ROOT / ".github" / "dependabot.yml").read_text()
    ecosystems = config.split("  - package-ecosystem: ")[1:]
    assert len(ecosystems) == 5
    for ecosystem in ecosystems:
        assert "      prefix: deps\n" in ecosystem, ecosystem.splitlines()[0]
        # A scope would make the title `deps(deps): ...`.
        assert "include: scope" not in ecosystem, ecosystem.splitlines()[0]


@pytest.mark.parametrize(
    ("title", "author", "passes"),
    [
        ("feat(domain): a change", "Thales-Lobo", True),
        ("build(deps): the M2 dependency pass", "Thales-Lobo", True),
        ("deps: bump anyio from 4.14.1 to 4.14.2", "dependabot[bot]", True),
        # The hidden type is Dependabot's alone, and Dependabot uses nothing else.
        ("deps: bump anyio from 4.14.1 to 4.14.2", "Thales-Lobo", False),
        ("fix(deps): bump anyio from 4.14.1 to 4.14.2", "dependabot[bot]", False),
        ("style: reformat", "Thales-Lobo", False),
        ("wip: half a unit", "Thales-Lobo", False),
        ("Update the docs", "Thales-Lobo", False),
    ],
)
def test_the_pr_title_gate(title: str, author: str, passes: bool) -> None:
    assert _title_passes(title, author) is passes
