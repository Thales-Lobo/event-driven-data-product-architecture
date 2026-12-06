#!/usr/bin/env python3
"""Fail when docs/PLAN.md disagrees with GitHub (#67).

The maintainer reads docs/PLAN.md directly as the project's continuity mechanism, so it
must stay true. The convention, stated in its header:

- ``#N ✓`` asserts a closed issue or PR; a bare ``#N`` asserts an open one.
- ``- Last merged PR: #N`` names the most recent PR merged into ``main``.

On a pull request (``--pr``), PLAN.md is written for the state *after* the merge
(CLAUDE.md, working protocol): the PR must change PLAN.md, name itself as the last merged
PR, and may tick itself and the issues it closes. Anywhere else (push to ``main``,
schedule, a local run) the PR at the tip of ``main`` must be the last merged one; the
issues it closes count as closed even while GitHub's auto-close is still catching up.

Stdlib only, plus the ``gh`` CLI for a single GraphQL query.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

PLAN_PATH = "docs/PLAN.md"
# Not after a word character, "&" or "/": skips HTML entities and URL fragments.
_REF = re.compile(r"(?<![\w&/])#(\d+)\b( ✓)?")
_LAST_MERGED = re.compile(r"^- Last merged PR: #(\d+)\b")


@dataclass(frozen=True)
class Ref:
    number: int
    ticked: bool
    line: int


@dataclass(frozen=True)
class Plan:
    refs: tuple[Ref, ...]
    last_merged: int | None
    last_merged_line: int | None


@dataclass(frozen=True)
class GitHubState:
    states: Mapping[int, str]  # OPEN, CLOSED or MERGED; absent means no such number
    head_pr: int | None  # the PR whose squash commit is the tip of main
    head_pr_closes: frozenset[int]
    pr_files: frozenset[str] = frozenset()
    pr_closes: frozenset[int] = frozenset()


@dataclass(frozen=True)
class Problem:
    line: int | None
    message: str


def parse_plan(text: str) -> Plan:
    """Collect every ``#N`` reference; the last-merged line follows its own rule."""
    refs: list[Ref] = []
    last_merged: int | None = None
    last_merged_line: int | None = None
    for number, line in enumerate(text.splitlines(), start=1):
        match = _LAST_MERGED.match(line)
        if match:
            last_merged, last_merged_line = int(match.group(1)), number
            continue
        refs.extend(
            Ref(int(ref.group(1)), ref.group(2) is not None, number)
            for ref in _REF.finditer(line)
        )
    return Plan(tuple(refs), last_merged, last_merged_line)


def evaluate(plan: Plan, github: GitHubState, pr: int | None) -> list[Problem]:
    """Every way the plan contradicts GitHub; empty when they agree."""
    problems: list[Problem] = []
    if pr is not None:
        if PLAN_PATH not in github.pr_files:
            problems.append(
                Problem(
                    None,
                    f"PR #{pr} does not change {PLAN_PATH}: its last commit must write "
                    "the state after the merge",
                )
            )
        expected_last: int | None = pr
        done_on_merge = {pr} | github.pr_closes
    else:
        expected_last = github.head_pr
        done_on_merge = set(github.head_pr_closes)

    if plan.last_merged is None:
        problems.append(Problem(None, "no '- Last merged PR: #N' line"))
    elif expected_last is None:
        problems.append(
            Problem(plan.last_merged_line, "cannot tell which PR is the tip of main")
        )
    elif plan.last_merged != expected_last:
        problems.append(
            Problem(
                plan.last_merged_line,
                f"Last merged PR is #{plan.last_merged}, expected #{expected_last}",
            )
        )

    for ref in plan.refs:
        state = github.states.get(ref.number)
        if state is None:
            problems.append(Problem(ref.line, f"#{ref.number} does not exist"))
            continue
        done = state != "OPEN" or ref.number in done_on_merge
        if ref.ticked and not done:
            problems.append(Problem(ref.line, f"#{ref.number} ✓ but it is open"))
        elif not ref.ticked and done:
            problems.append(
                Problem(
                    ref.line,
                    f"#{ref.number} is closed or merged (or will be on this merge): "
                    f"write #{ref.number} ✓",
                )
            )
    return problems


def build_query(numbers: Iterable[int], pr: int | None) -> str:
    fields = [
        f"n{n}: issueOrPullRequest(number: {n}) "
        "{ ... on Issue { state } ... on PullRequest { state } }"
        for n in sorted(set(numbers))
    ]
    fields.append(
        'main: ref(qualifiedName: "refs/heads/main") { target { ... on Commit { '
        "history(first: 1) { nodes { associatedPullRequests(first: 1) { nodes { "
        "number closingIssuesReferences(first: 50) { nodes { number } } } } } } } } }"
    )
    if pr is not None:
        fields.append(
            f"pr: pullRequest(number: {pr}) {{ files(first: 100) {{ nodes {{ path }} }} "
            "closingIssuesReferences(first: 50) { nodes { number } } }"
        )
    return (
        "query($owner: String!, $name: String!) { "
        f"repository(owner: $owner, name: $name) {{ {' '.join(fields)} }} }}"
    )


def _numbers(connection: Mapping[str, Any] | None) -> frozenset[int]:
    if not connection:
        return frozenset()
    return frozenset(int(node["number"]) for node in connection["nodes"])


def parse_response(body: Mapping[str, Any]) -> GitHubState:
    """Turn the GraphQL body into state; unknown numbers come back as null."""
    repository: Mapping[str, Any] = (body.get("data") or {}).get("repository") or {}
    states = {
        int(key[1:]): str(value["state"])
        for key, value in repository.items()
        if key.startswith("n") and key[1:].isdigit() and value
    }
    head_pr: int | None = None
    head_pr_closes: frozenset[int] = frozenset()
    history = ((repository.get("main") or {}).get("target") or {}).get("history")
    if history and history["nodes"]:
        prs = history["nodes"][0]["associatedPullRequests"]["nodes"]
        if prs:
            head_pr = int(prs[0]["number"])
            head_pr_closes = _numbers(prs[0]["closingIssuesReferences"])
    pr_node: Mapping[str, Any] = repository.get("pr") or {}
    files = pr_node.get("files") or {"nodes": []}
    return GitHubState(
        states=states,
        head_pr=head_pr,
        head_pr_closes=head_pr_closes,
        pr_files=frozenset(str(node["path"]) for node in files["nodes"]),
        pr_closes=_numbers(pr_node.get("closingIssuesReferences")),
    )


def _fetch(repo: str, query: str) -> Mapping[str, Any]:
    owner, name = repo.split("/", 1)
    command = ["gh", "api", "graphql", "-f", f"query={query}"]
    command += ["-f", f"owner={owner}", "-f", f"name={name}"]
    # gh exits non-zero when any alias is unresolvable, but still prints the partial data.
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    try:
        body: Mapping[str, Any] = json.loads(result.stdout)
    except json.JSONDecodeError:
        sys.exit(f"gh api graphql failed: {result.stderr.strip()}")
    return body


def _default_repo() -> str:
    if repo := os.environ.get("GITHUB_REPOSITORY"):
        return repo
    command = ["gh", "repo", "view", "--json", "nameWithOwner", "-q", ".nameWithOwner"]
    return subprocess.run(
        command, capture_output=True, text=True, check=True
    ).stdout.strip()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--plan", default=PLAN_PATH, help="path, or - for stdin")
    parser.add_argument("--pr", type=int, help="check as the post-merge state of this PR")
    parser.add_argument("--repo", help="owner/name (default: the current repository)")
    args = parser.parse_args(argv)

    if args.plan == "-":
        text = sys.stdin.read()
    else:
        with open(args.plan, encoding="utf-8") as handle:
            text = handle.read()
    plan = parse_plan(text)
    numbers = {ref.number for ref in plan.refs}
    body = _fetch(args.repo or _default_repo(), build_query(numbers, args.pr))
    problems = evaluate(plan, parse_response(body), args.pr)

    in_actions = os.environ.get("GITHUB_ACTIONS") == "true"
    for problem in problems:
        where = f"{args.plan}:{problem.line}" if problem.line else args.plan
        print(f"{where}: {problem.message}")
        if in_actions:
            print(f"::error file={PLAN_PATH},line={problem.line or 1}::{problem.message}")
    if problems:
        return 1
    print(f"{args.plan} agrees with GitHub ({len(numbers)} issues and PRs referenced)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
