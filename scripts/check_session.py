#!/usr/bin/env python3
"""Report what an unclean stop left behind, before a session reads anything else.

A session can be cut off between any two tool calls: the usage limit is enforced outside
it, and no hook is known to fire when it is (#182). So the stop is not prevented; it is
made recoverable, as the at-least-once consumer is. Work is committed locally as soon as
it is coherent, ``wip:`` when it is not, and ``/resume`` runs this check first. It
reports, and changes nothing unless asked to:

- a dirty working tree, a detached HEAD, or a merge, rebase, cherry-pick or revert in
  progress;
- commits on local ``main`` that are not on ``origin/main``;
- a ``wip:`` commit on a branch whose work is not merged;
- commits on no remote branch and in no pull request: never pushed, or made after the
  branch's PR merged;
- a branch with unmerged work whose own PLAN.md does not name it as the active branch;
- an open PR that no PLAN.md records, neither ``main``'s nor its own branch's;
- PLAN.md on ``origin/main`` disagreeing with GitHub (``check_plan_sync.py``), or naming
  an active branch that exists nowhere;
- local branches whose PR merged and whose every commit is on GitHub (#190).

Each finding names its reconciliation and whose it is: the agent's, or the maintainer's
when the commits are on ``main`` or the branch is not one the working protocol creates
(``<type>/m<N>-<slug>``). ``--delete-merged`` deletes the merged branches, which is the
one change this check makes. ``--pre-push`` is the pre-push hook: it refuses to push a
``wip:`` commit.

Stdlib only, plus git and the gh CLI.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from check_plan_sync import PLAN_PATH, RELEASE_BRANCH_PREFIX, parse_plan

MAIN = "main"
UPSTREAM = "origin/main"
WIP = re.compile(r"^wip(\([^)]*\))?!?:", re.IGNORECASE)
# The branches the working protocol creates (CLAUDE.md); any other is the maintainer's.
PROTOCOL_BRANCH = re.compile(r"^[a-z]+/m\d+-[a-z0-9-]+$")
_ACTIVE_BRANCH = re.compile(r"^- Active branch: `?([^`\s]+)`?", re.MULTILINE)
_OPERATIONS = {
    "MERGE_HEAD": "merge",
    "rebase-merge": "rebase",
    "rebase-apply": "rebase",
    "CHERRY_PICK_HEAD": "cherry-pick",
    "REVERT_HEAD": "revert",
}
_SHOWN = 6  # paths or subjects listed in one finding


@dataclass(frozen=True)
class Commit:
    sha: str
    subject: str


@dataclass(frozen=True)
class PullRequest:
    number: int
    head: str
    oid: str
    state: str  # OPEN, CLOSED or MERGED


@dataclass(frozen=True)
class Branch:
    name: str
    tip: str
    own: tuple[Commit, ...]  # not on origin/main
    unpushed: tuple[Commit, ...]  # on no remote branch and in no PR
    plan: str | None  # PLAN.md at its tip


@dataclass(frozen=True)
class GitState:
    current: str  # the checked-out branch, or "HEAD" when detached
    dirty: tuple[str, ...]  # `git status --porcelain` lines
    operations: tuple[str, ...]
    main_ahead: tuple[Commit, ...]
    branches: tuple[Branch, ...]
    remote_branches: frozenset[str]
    plan_main: str
    remote_plans: Mapping[str, str]  # PLAN.md at the tip of each remote branch read
    checked_out: frozenset[str] = frozenset()  # in any worktree, the current one included


@dataclass(frozen=True)
class Finding:
    kind: str
    subject: str
    message: str
    action: str
    owner: str = "agent"  # or "maintainer"


def is_wip(subject: str) -> bool:
    return WIP.match(subject) is not None


def active_branch(plan: str | None) -> str | None:
    match = _ACTIVE_BRANCH.search(plan or "")
    if match is None or match.group(1) == "none":
        return None
    return match.group(1)


def referenced(number: int, plan: str | None) -> bool:
    parsed = parse_plan(plan or "")
    return parsed.last_merged == number or any(r.number == number for r in parsed.refs)


def referenced_last(pr: PullRequest, plan: str | None) -> bool:
    """A PR's last commit writes the post-merge state: no active branch, itself merged."""
    return parse_plan(plan or "").last_merged == pr.number


def _listed(items: Sequence[str]) -> str:
    shown = ", ".join(items[:_SHOWN])
    return shown + (f" and {len(items) - _SHOWN} more" if len(items) > _SHOWN else "")


def _count(number: int, noun: str) -> str:
    return f"{number} {noun}" + ("" if number == 1 else "s")


def _owner(branch: str) -> str:
    return "agent" if PROTOCOL_BRANCH.match(branch) else "maintainer"


def _branches(number: int) -> str:
    return f"{number} local branch" + ("" if number == 1 else "es")


def merged(git: GitState, pulls: Sequence[PullRequest]) -> list[Branch]:
    """The local branches that can go: their PR merged, and nothing on them is local only.

    Squash-merging leaves a branch's tip outside ``main``'s history, so ``git branch -d``
    refuses every one of them. What makes deleting one lose nothing is that each of its
    commits is on GitHub: a merged PR's head stays at ``refs/pull/N/head`` after its
    branch is deleted, and the squash commit on ``main`` holds its content. These stay:
    a branch with an open PR, which is still in use; a branch the protocol did not
    create, which is the maintainer's; and a checked-out branch, whose worktree would be
    left on nothing.
    """
    found = []
    for branch in git.branches:
        prs = [p for p in pulls if p.head == branch.name]
        if (
            not branch.unpushed
            and any(p.state == "MERGED" for p in prs)
            and not any(p.state == "OPEN" for p in prs)
            and _owner(branch.name) == "agent"
            and branch.name != git.current
            and branch.name not in git.checked_out
        ):
            found.append(branch)
    return found


def evaluate(
    git: GitState, pulls: Sequence[PullRequest], plan_sync: Sequence[str]
) -> list[Finding]:
    """Every finding."""
    findings: list[Finding] = []
    if git.dirty:
        paths = [line[3:] for line in git.dirty]
        findings.append(
            Finding(
                "dirty",
                git.current,
                f"{_count(len(paths), 'uncommitted path')}: {_listed(paths)}",
                "inspect the diff and say whether it is finished, partial or scratch; "
                "then commit it (a Conventional Commit, or wip:) or discard the scratch",
            )
        )
    for operation in git.operations:
        findings.append(
            Finding(
                "in-progress",
                git.current,
                f"a {operation} is in progress",
                "inspect it, then finish it or abort it",
            )
        )
    if git.current == "HEAD":
        findings.append(
            Finding("detached", "HEAD", "no branch is checked out", "switch to a branch")
        )
    if git.main_ahead:
        findings.append(
            Finding(
                "main",
                MAIN,
                f"{_count(len(git.main_ahead), 'local commit')} not on {UPSTREAM}: "
                + _listed([c.subject for c in git.main_ahead]),
                "move them to a branch; main takes changes only through pull requests",
                "maintainer",
            )
        )

    for branch in git.branches:
        prs = sorted((p for p in pulls if p.head == branch.name), key=lambda p: -p.number)
        open_pr = next((p for p in prs if p.state == "OPEN"), None)
        if not branch.unpushed and prs and open_pr is None:
            continue  # wholly in a merged or closed PR: merged() says whether it can go
        if not branch.own and not branch.unpushed:
            continue  # nothing of its own yet
        owner = _owner(branch.name)
        # Its PR is merged or closed: what is left moves to a new branch, not this one.
        after = prs[0] if prs and open_pr is None else None
        wip = [c.subject for c in branch.own if is_wip(c.subject)]
        if wip:
            findings.append(
                Finding(
                    "wip",
                    branch.name,
                    f"{_count(len(wip), 'wip commit')}: {_listed(wip)}",
                    "the unit is unfinished: finish it, then reword the wip commit as a "
                    "Conventional Commit before pushing",
                    owner,
                )
            )
        if branch.unpushed:
            where = f", made after #{after.number} {after.state.lower()}" if after else ""
            findings.append(
                Finding(
                    "unpushed",
                    branch.name,
                    f"{_count(len(branch.unpushed), 'commit')} on no remote branch "
                    f"and in no PR{where}",
                    "carry them to a new branch from origin/main"
                    if after
                    else "push once the unit is coherent; never push a wip commit",
                    owner,
                )
            )
        named = active_branch(branch.plan)
        handed_over = open_pr is not None and referenced_last(open_pr, branch.plan)
        if named != branch.name and not handed_over and after is None:
            findings.append(
                Finding(
                    "pointer",
                    branch.name,
                    f"its PLAN.md names the active branch {named or 'none'}",
                    "commit docs(plan) naming it the active branch",
                    owner,
                )
            )

    for pr in pulls:
        if pr.state != "OPEN" or pr.head.startswith(RELEASE_BRANCH_PREFIX):
            continue
        own_plan = git.remote_plans.get(pr.head)
        if not referenced(pr.number, git.plan_main) and not referenced(
            pr.number, own_plan
        ):
            findings.append(
                Finding(
                    "untracked-pr",
                    f"#{pr.number}",
                    f"open PR from {pr.head} is recorded in no PLAN.md",
                    "record it in Current state or the work queue (docs(plan))",
                )
            )

    for problem in plan_sync:
        findings.append(
            Finding(
                "plan",
                f"{UPSTREAM}:{PLAN_PATH}",
                problem,
                "trust GitHub and fix Current state",
            )
        )
    named = active_branch(git.plan_main)
    local = {b.name for b in git.branches}
    if named and named not in git.remote_branches and named not in local:
        findings.append(
            Finding(
                "plan",
                f"{UPSTREAM}:{PLAN_PATH}",
                f"the active branch {named} exists nowhere",
                "trust GitHub and fix Current state",
            )
        )
    gone = [b.name for b in merged(git, pulls)]
    if gone:
        findings.append(
            Finding(
                "merged",
                _branches(len(gone)),
                f"their PR merged and every commit is on GitHub: {_listed(gone)}",
                "python3 scripts/check_session.py --delete-merged "
                "(a branch that moved since it was read is kept)",
            )
        )
    return findings


def delete(root: Path, branch: Branch) -> bool:
    """Delete ``branch`` only if its tip is still the one read: a compare-and-delete."""
    result = subprocess.run(
        ["git", "update-ref", "-d", f"refs/heads/{branch.name}", branch.tip],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    return result.returncode == 0


def report(findings: Sequence[Finding]) -> str:
    if not findings:
        return "check_session: clean"
    lines = [f"check_session: {_count(len(findings), 'finding')}"]
    for finding in findings:
        lines.append(
            f"[{finding.kind}] {finding.subject}: {finding.message}\n"
            f"    {finding.owner}: {finding.action}"
        )
    return "\n".join(lines)


def _git(root: Path, *args: str, check: bool = True) -> str:
    result = subprocess.run(
        ["git", *args], cwd=root, capture_output=True, text=True, check=check
    )
    return result.stdout if result.returncode == 0 else ""


def _commits(root: Path, *rev_args: str) -> tuple[Commit, ...]:
    out = _git(root, "log", "--format=%H%x09%s", *rev_args)
    return tuple(
        Commit(*line.split("\t", 1)) for line in out.splitlines() if "\t" in line
    )


def read_git(root: Path, pulls: Sequence[PullRequest]) -> GitState:
    """The local repository's state; `pulls` gives the PR heads that count as pushed."""
    current = _git(root, "rev-parse", "--abbrev-ref", "HEAD").strip()
    dirty = tuple(_git(root, "status", "--porcelain=v1").splitlines())
    operations = tuple(
        dict.fromkeys(
            name
            for marker, name in _OPERATIONS.items()
            if Path(root, _git(root, "rev-parse", "--git-path", marker).strip()).exists()
        )
    )
    heads = _git(
        root, "for-each-ref", "--format=%(refname:short) %(objectname)", "refs/heads"
    )
    tips = dict(line.split() for line in heads.splitlines())
    worktrees = _git(root, "worktree", "list", "--porcelain")
    checked_out = frozenset(
        line.removeprefix("branch refs/heads/")
        for line in worktrees.splitlines()
        if line.startswith("branch refs/heads/")
    )
    remotes = _git(
        root, "for-each-ref", "--format=%(refname:short)", "refs/remotes/origin"
    )
    remote_branches = frozenset(
        ref.removeprefix("origin/") for ref in remotes.split() if ref != "origin/HEAD"
    )
    # A PR head counts as pushed only if this clone has it: rev-list needs the object.
    batch = subprocess.run(
        ["git", "cat-file", "--batch-check=%(objectname) %(objecttype)"],
        cwd=root,
        input="\n".join(p.oid for p in pulls if p.oid),
        capture_output=True,
        text=True,
        check=False,
    )
    known = {
        line.split()[0] for line in batch.stdout.splitlines() if line.endswith(" commit")
    }
    on_github = sorted(known)
    branches = []
    for name, tip in tips.items():
        if name == MAIN:
            continue
        branches.append(
            Branch(
                name=name,
                tip=tip,
                own=_commits(root, f"{UPSTREAM}..{name}"),
                unpushed=_commits(root, name, "--not", "--remotes", *on_github),
                plan=_git(root, "show", f"{name}:{PLAN_PATH}", check=False) or None,
            )
        )
    open_heads = {p.head for p in pulls if p.state == "OPEN"} & remote_branches
    return GitState(
        current=current,
        dirty=dirty,
        operations=operations,
        main_ahead=_commits(root, f"{UPSTREAM}..{MAIN}") if MAIN in tips else (),
        branches=tuple(branches),
        remote_branches=remote_branches,
        plan_main=_git(root, "show", f"{UPSTREAM}:{PLAN_PATH}", check=False),
        remote_plans={
            head: _git(root, "show", f"origin/{head}:{PLAN_PATH}", check=False)
            for head in open_heads
        },
        checked_out=checked_out,
    )


def fetch_pulls(root: Path) -> list[PullRequest]:
    out = subprocess.run(
        [
            *("gh", "pr", "list", "--state", "all", "--limit", "1000"),
            *("--json", "number,headRefName,headRefOid,state"),
        ],
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return [
        PullRequest(int(p["number"]), p["headRefName"], p["headRefOid"], p["state"])
        for p in json.loads(out)
    ]


def plan_sync_problems(root: Path, plan: str) -> list[str]:
    result = subprocess.run(
        [
            sys.executable,
            str(Path(__file__).with_name("check_plan_sync.py")),
            "--plan",
            "-",
        ],
        cwd=root,
        input=plan,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode == 0:
        return []
    return [line for line in result.stdout.splitlines() if line] or [
        result.stderr.strip()
    ]


def pre_push(root: Path, env: Mapping[str, str]) -> list[Commit]:
    """The wip commits a push would publish; pre-commit passes the range in its env."""
    to_ref = env.get("PRE_COMMIT_TO_REF") or "HEAD"
    from_ref = env.get("PRE_COMMIT_FROM_REF")
    revs = [f"{from_ref}..{to_ref}"] if from_ref else [to_ref, "--not", "--remotes"]
    return [c for c in _commits(root, *revs) if is_wip(c.subject)]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--pre-push", action="store_true", help="refuse to push a wip commit"
    )
    parser.add_argument(
        "--delete-merged",
        action="store_true",
        help="delete the local branches whose PR merged and whose commits are on GitHub",
    )
    args = parser.parse_args(argv)
    root = Path(_git(Path.cwd(), "rev-parse", "--show-toplevel").strip() or ".")

    if args.pre_push:
        wip = pre_push(root, os.environ)
        for commit in wip:
            print(f"{commit.sha[:9]} {commit.subject}")
        if wip:
            print("a wip commit is never pushed: finish the unit and reword it first")
            return 1
        return 0

    # A stale origin/main would report the last session's state as this one's.
    subprocess.run(["git", "fetch", "--prune", "--quiet"], cwd=root, check=True)
    pulls = fetch_pulls(root)
    git = read_git(root, pulls)
    if args.delete_merged:
        for branch in merged(git, pulls):
            verb = "deleted" if delete(root, branch) else "kept, since it moved:"
            print(f"{verb} {branch.name} (was {branch.tip[:9]})")
        git = read_git(root, pulls)
    findings = evaluate(git, pulls, plan_sync_problems(root, git.plan_main))
    print(report(findings))
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
