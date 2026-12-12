"""The integrity check /resume runs first (#182): its rules, then against real git."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import check_session as cs
import pytest

OWN = "docs/m2-thing"
PLAN_MAIN = """\
- Active branch: none
- Last merged PR: #10 docs: the last one
- Done: #9 ✓
"""


def _plan(active: str = OWN, last: int = 10) -> str:
    return f"- Active branch: `{active}`\n- Last merged PR: #{last} x\n"


def _commit(subject: str) -> cs.Commit:
    return cs.Commit("a" * 40, subject)


def _branch(**overrides: Any) -> cs.Branch:
    values: dict[str, Any] = {
        "name": OWN,
        "tip": "c" * 40,
        "own": (_commit("docs: a step"),),
        "unpushed": (),
        "plan": _plan(),
    }
    values.update(overrides)
    return cs.Branch(**values)


def _git_state(**overrides: Any) -> cs.GitState:
    values: dict[str, Any] = {
        "current": OWN,
        "dirty": (),
        "operations": (),
        "main_ahead": (),
        "branches": (_branch(),),
        "remote_branches": frozenset({"main", OWN}),
        "plan_main": PLAN_MAIN,
        "remote_plans": {},
    }
    values.update(overrides)
    return cs.GitState(**values)


def _pr(number: int, state: str = "OPEN", head: str = OWN) -> cs.PullRequest:
    return cs.PullRequest(number, head, "b" * 40, state)


def _kinds(
    git: cs.GitState, pulls: tuple[cs.PullRequest, ...] = (), sync: tuple[str, ...] = ()
) -> list[tuple[str, str, str]]:
    return [(f.kind, f.subject, f.owner) for f in cs.evaluate(git, pulls, sync)]


# --- Rules ----------------------------------------------------------------------------


def test_a_clean_session_has_no_findings() -> None:
    assert _kinds(_git_state()) == []


@pytest.mark.parametrize(
    ("subject", "wip"),
    [
        ("wip: half a script", True),
        ("WIP(scripts): half", True),
        ("wip!: half", True),
        ("wipe: the cache", False),
        ("feat: wip support", False),
    ],
)
def test_a_wip_commit_is_marked_by_its_type(subject: str, wip: bool) -> None:
    assert cs.is_wip(subject) is wip


def test_an_interrupted_unit_is_reported_dirty_in_progress_and_wip() -> None:
    git = _git_state(
        dirty=(" M scripts/a.py", "?? notes.txt"),
        operations=("merge",),
        branches=(_branch(own=(_commit("wip: half"), _commit("docs: a step"))),),
    )
    assert _kinds(git) == [
        ("dirty", OWN, "agent"),
        ("in-progress", OWN, "agent"),
        ("wip", OWN, "agent"),
    ]
    findings = cs.evaluate(git, (), ())
    assert findings[0].message == "2 uncommitted paths: scripts/a.py, notes.txt"


def test_a_merged_branch_wholly_on_github_is_the_agents_to_delete() -> None:
    # Its tip is the merged PR's head, so even its old wip commit is history.
    done = _branch(own=(_commit("wip: old"),), plan=PLAN_MAIN)
    git = _git_state(current="main", branches=(done,))
    [finding] = cs.evaluate(git, (_pr(8, "MERGED"),), ())
    assert (finding.kind, finding.subject, finding.owner) == (
        "merged",
        "1 local branch",
        "agent",
    )
    assert finding.message == f"their PR merged and every commit is on GitHub: {OWN}"
    assert finding.action.startswith("python3 scripts/check_session.py --delete-merged")
    assert cs.merged(git, (_pr(8, "MERGED"),)) == [done]


def test_a_branch_in_use_or_not_the_agents_is_never_deleted() -> None:
    done = _branch(plan=PLAN_MAIN)
    merged = (_pr(8, "MERGED"),)
    cases = {
        "checked out here": _git_state(branches=(done,)),
        "checked out in another worktree": _git_state(
            current="main", branches=(done,), checked_out=frozenset({OWN})
        ),
        "not the protocol's": _git_state(
            current="main", branches=(_branch(name="experiment", plan=PLAN_MAIN),)
        ),
    }
    for case, git in cases.items():
        assert cs.merged(git, (*merged, _pr(8, "MERGED", "experiment"))) == [], case
    elsewhere = _git_state(current="main", branches=(done,))
    assert cs.merged(elsewhere, (*merged, _pr(9))) == [], "a later PR is open"
    assert cs.merged(elsewhere, (_pr(8, "CLOSED"),)) == [], "closed, never merged"
    late = _branch(unpushed=(_commit("docs: a late fix"),), plan=PLAN_MAIN)
    assert cs.merged(_git_state(current="main", branches=(late,)), merged) == []


def test_commits_made_after_the_pr_merged_are_carried_forward() -> None:
    late = (_commit("docs: a late fix"),)
    git = _git_state(branches=(_branch(unpushed=late, plan=PLAN_MAIN),))
    findings = cs.evaluate(git, (_pr(8, "MERGED"),), ())
    assert [(f.kind, f.message) for f in findings] == [
        ("unpushed", "1 commit on no remote branch and in no PR, made after #8 merged")
    ]
    assert findings[0].action == "carry them to a new branch from origin/main"


def test_an_unpushed_branch_is_pushed_once_coherent() -> None:
    git = _git_state(branches=(_branch(unpushed=(_commit("docs: a step"),)),))
    findings = cs.evaluate(git, (), ())
    assert [(f.kind, f.action) for f in findings] == [
        ("unpushed", "push once the unit is coherent; never push a wip commit")
    ]


def test_a_branch_with_work_must_be_the_active_branch_of_its_plan() -> None:
    recorded = PLAN_MAIN + "- Open: #11\n"
    stale_pointer = _branch(plan=_plan(active="none"))
    git = _git_state(branches=(stale_pointer,), plan_main=recorded)
    assert _kinds(git, (_pr(11),)) == [("pointer", OWN, "agent")]
    # A PR's last commit writes the post-merge state: no active branch, itself merged.
    handed_over = _branch(plan=_plan(active="none", last=11))
    git = _git_state(branches=(handed_over,), plan_main=recorded)
    assert _kinds(git, (_pr(11),)) == []
    # A branch with nothing of its own yet has nothing to point at.
    empty = _branch(own=(), plan=PLAN_MAIN)
    assert _kinds(_git_state(branches=(empty,))) == []


def test_a_branch_the_protocol_did_not_create_is_the_maintainers() -> None:
    theirs = _branch(name="experiment", own=(_commit("wip: try"),), plan=None)
    assert [k[2] for k in _kinds(_git_state(branches=(theirs,)))] == [
        "maintainer",
        "maintainer",
    ]
    ahead = _git_state(main_ahead=(_commit("docs: on main"),))
    assert _kinds(ahead) == [("main", "main", "maintainer")]


def test_an_open_pr_must_be_recorded_in_a_plan() -> None:
    other = _pr(12, head="build/m2-deps")
    release = _pr(13, head="release-please--branches--main")
    pulls = (_pr(11), other, release)
    git = _git_state(remote_plans={OWN: _plan(last=11)})
    assert _kinds(git, pulls) == [("untracked-pr", "#12", "agent")]
    recorded = _git_state(plan_main=PLAN_MAIN + "- Open: #12\n")
    assert _kinds(recorded, (other, release)) == []


def test_main_plan_disagreeing_with_github_is_reported() -> None:
    gone = _git_state(plan_main=PLAN_MAIN.replace("none", "`fix/m2-gone`"))
    sync = ("-:2: Last merged PR is #10, expected #11",)
    assert [(f.kind, f.message) for f in cs.evaluate(gone, (), sync)] == [
        ("plan", sync[0]),
        ("plan", "the active branch fix/m2-gone exists nowhere"),
    ]


def test_the_report_names_each_finding_and_its_owner() -> None:
    findings = cs.evaluate(_git_state(dirty=("?? a",)), (), ())
    text = cs.report(findings)
    assert text.splitlines()[:2] == [
        "check_session: 1 finding",
        f"[dirty] {OWN}: 1 uncommitted path: a",
    ]
    assert cs.report([]) == "check_session: clean"


# --- Against git ----------------------------------------------------------------------


def _run(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


@pytest.fixture
def clone(tmp_path: Path) -> Path:
    origin, work = tmp_path / "origin.git", tmp_path / "work"
    _run(tmp_path, "init", "-q", "--bare", "-b", "main", str(origin))
    _run(tmp_path, "clone", "-q", str(origin), str(work))
    _run(work, "config", "user.email", "test@example.org")
    _run(work, "config", "user.name", "test")
    (work / "docs").mkdir()
    (work / "docs" / "PLAN.md").write_text(PLAN_MAIN)
    _run(work, "add", ".")
    _run(work, "commit", "-q", "-m", "docs: plan")
    _run(work, "push", "-q", "origin", "main")
    return work


def test_read_git_finds_what_an_unclean_stop_leaves(clone: Path) -> None:
    _run(clone, "switch", "-q", "--no-track", "-c", OWN, "origin/main")
    (clone / "docs" / "PLAN.md").write_text(_plan())
    _run(clone, "commit", "-q", "-am", "docs(plan): active")
    (clone / "a.py").write_text("x = 1\n")
    _run(clone, "add", "a.py")
    _run(clone, "commit", "-q", "-m", "wip: half")
    (clone / "a.py").write_text("x = 2\n")

    git = cs.read_git(clone, ())
    assert (git.current, git.dirty, git.operations) == (OWN, (" M a.py",), ())
    assert git.plan_main == PLAN_MAIN
    [branch] = git.branches
    assert [c.subject for c in branch.unpushed] == ["wip: half", "docs(plan): active"]
    assert [k[0] for k in _kinds(git)] == ["dirty", "wip", "unpushed"]

    assert cs.pre_push(clone, {}) == [branch.unpushed[0]]
    _run(clone, "push", "-q", "--no-verify", "origin", OWN)
    assert cs.read_git(clone, ()).branches[0].unpushed == ()
    assert cs.pre_push(clone, {}) == []
    head = _run(clone, "rev-parse", "HEAD")
    pushed = {"PRE_COMMIT_FROM_REF": "origin/main", "PRE_COMMIT_TO_REF": head}
    assert [c.subject for c in cs.pre_push(clone, pushed)] == ["wip: half"]


def test_a_merged_pr_head_counts_as_pushed_after_its_branch_is_deleted(
    clone: Path,
) -> None:
    _run(clone, "switch", "-q", "--no-track", "-c", OWN, "origin/main")
    (clone / "b.py").write_text("y = 1\n")
    _run(clone, "add", "b.py")
    _run(clone, "commit", "-q", "-m", "feat: b")
    _run(clone, "push", "-q", "origin", OWN)
    head = _run(clone, "rev-parse", "HEAD")
    _run(clone, "push", "-q", "origin", "--delete", OWN)
    _run(clone, "fetch", "-q", "--prune")

    assert len(cs.read_git(clone, ()).branches[0].unpushed) == 1
    merged = (cs.PullRequest(5, OWN, head, "MERGED"),)
    git = cs.read_git(clone, merged)
    assert git.branches[0].unpushed == ()
    assert cs.evaluate(git, merged, ()) == []  # checked out, so not yet deletable


def test_a_merged_branch_is_deleted_only_if_it_has_not_moved(clone: Path) -> None:
    pulls: list[cs.PullRequest] = []
    for name in (OWN, "docs/m2-other"):
        _run(clone, "switch", "-q", "--no-track", "-c", name, "origin/main")
        (clone / f"{name.rsplit('-', 1)[1]}.py").write_text("z = 1\n")
        _run(clone, "add", ".")
        _run(clone, "commit", "-q", "-m", f"feat: {name}")
        _run(clone, "push", "-q", "origin", name)
        head = _run(clone, "rev-parse", "HEAD")
        _run(clone, "push", "-q", "origin", "--delete", name)
        pulls.append(cs.PullRequest(len(pulls) + 5, name, head, "MERGED"))
    _run(clone, "switch", "-q", "main")
    _run(clone, "fetch", "-q", "--prune")

    git = cs.read_git(clone, pulls)
    assert git.checked_out == frozenset({"main"})
    gone, moved = cs.merged(git, pulls)
    # The second moves after it was read: the compare-and-delete must keep it.
    _run(clone, "branch", "-f", moved.name, gone.tip)
    assert (cs.delete(clone, gone), cs.delete(clone, moved)) == (True, False)
    assert [b.name for b in cs.read_git(clone, pulls).branches] == [moved.name]
