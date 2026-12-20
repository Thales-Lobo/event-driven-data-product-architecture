"""The progress block (#244): counting, rendering and checking, on fixed responses."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import progress
import pytest

TITLES = (
    "M0 Baseline",
    "M1 Quality and CI",
    "M2 Metadata standards",
    "M3 Pluggable ingestion",
    "M4 Observability",
    "M5 Security and resilience",
    "M6 Evaluation",
)


def _milestones(closed: int = 2) -> tuple[progress.Milestone, ...]:
    return tuple(
        progress.Milestone(title, index < closed) for index, title in enumerate(TITLES)
    )


def _issue(
    number: int, milestone: str | None, closed: bool, withdrawn: bool = False
) -> progress.Issue:
    return progress.Issue(number, milestone, closed, withdrawn)


def _row(table: list[progress.Row], key: str) -> progress.Row:
    return next(row for row in table if row.title.startswith(key + " "))


def test_the_overall_bar_counts_closed_milestones_out_of_a_fixed_seven() -> None:
    block = progress.render(_milestones(closed=2), [])
    assert "**Milestones completed: 2 of 7** `██░░░░░`" in block
    # A new milestone on GitHub does not move the denominator: the plan's seven count.
    extra = (*_milestones(closed=2), progress.Milestone("M7 Later", closed=False))
    assert progress.plan_milestones(extra) == list(_milestones(closed=2))


def test_a_milestone_of_the_plan_missing_on_github_is_an_error() -> None:
    with pytest.raises(ValueError, match="M3"):
        progress.plan_milestones(m for m in _milestones() if not m.title.startswith("M3"))


def test_a_withdrawn_issue_is_neither_done_nor_known() -> None:
    issues = [
        _issue(1, "M6 Evaluation", closed=True, withdrawn=True),
        _issue(2, "M6 Evaluation", closed=False),
        _issue(3, "M6 Evaluation", closed=True),
        _issue(4, None, closed=True),  # no milestone: not counted anywhere
    ]
    m6 = _row(progress.rows(_milestones(), issues), "M6")
    assert (m6.done, m6.known) == (1, 2)


def test_an_issue_the_pr_closes_counts_as_closed_after_the_merge() -> None:
    issues = [_issue(10, "M2 Metadata standards", closed=False)]
    before = _row(progress.rows(_milestones(), issues), "M2")
    after = _row(progress.rows(_milestones(), issues, frozenset({10})), "M2")
    assert (before.done, after.done, after.known) == (0, 1, 1)


@pytest.mark.parametrize(
    ("done", "known", "bar"),
    [
        (0, 0, "`░░░░░░░░░░` 0 of 0"),
        (64, 65, "`█████████░` 64 of 65"),  # rounded down: full only when all are closed
        (65, 65, "`██████████` 65 of 65"),
        (1, 3, "`███░░░░░░░` 1 of 3"),
    ],
)
def test_a_milestone_bar_is_rounded_down(done: int, known: int, bar: str) -> None:
    block = progress.render(
        _milestones(), [progress.Row("M2 Metadata standards", done, known)]
    )
    assert f"| M2 Metadata standards | {bar} |" in block


def test_the_label_says_the_denominator_moves() -> None:
    block = progress.render(_milestones(), [])
    assert "Issues closed, of the issues known so far" in block
    assert "can move back when one is filed" in block
    assert block.startswith(progress.BEGIN)
    assert block.endswith(progress.END)


def _page(
    issues: list[dict[str, Any]], has_next: bool, pr: dict[str, Any] | None = None
) -> dict[str, Any]:
    repository: dict[str, Any] = {
        "milestones": {
            "nodes": [
                {"title": t, "state": "CLOSED" if i < 2 else "OPEN"}
                for i, t in enumerate(TITLES)
            ]
        },
        "issues": {
            "pageInfo": {"hasNextPage": has_next, "endCursor": "c"},
            "nodes": issues,
        },
    }
    if pr is not None:
        repository["pr"] = pr
    return {"data": {"repository": repository}}


def test_the_pages_are_read_into_milestones_issues_and_the_pr() -> None:
    first = _page(
        [
            {
                "number": 206,
                "state": "CLOSED",
                "stateReason": "NOT_PLANNED",
                "milestone": {"title": "M6 Evaluation"},
            },
            {
                "number": 5,
                "state": "CLOSED",
                "stateReason": "COMPLETED",
                "milestone": {"title": "M0 Baseline"},
            },
        ],
        has_next=True,
        pr={
            "headRefName": "chore/x",
            "closingIssuesReferences": {"nodes": [{"number": 244}]},
        },
    )
    second = _page(
        [{"number": 244, "state": "OPEN", "stateReason": None, "milestone": None}],
        has_next=False,
    )
    state = progress.parse_pages([first, second])
    assert [m.closed for m in state.milestones] == [
        True,
        True,
        False,
        False,
        False,
        False,
        False,
    ]
    assert state.issues == (
        _issue(206, "M6 Evaluation", closed=True, withdrawn=True),
        _issue(5, "M0 Baseline", closed=True),
        _issue(244, None, closed=False),
    )
    assert state.pr_closes == frozenset({244})
    assert not state.pr_is_release


def test_a_release_pr_is_recognized_by_its_branch() -> None:
    page = _page([], has_next=False, pr={"headRefName": "release-please--branches--main"})
    assert progress.parse_pages([page]).pr_is_release


def _texts(block: str, other: str | None = None) -> dict[str, str]:
    return {
        "README.md": f"# Readme\n\n{block}\n\nmore\n",
        "docs/PLAN.md": f"## Milestones\n\n{other if other is not None else block}\n",
    }


def test_the_check_passes_when_both_copies_are_the_computed_block() -> None:
    block = progress.render(_milestones(), [])
    assert progress.check(_texts(block), expected=block, pr=1) == []
    assert progress.check(_texts(block), expected=None, pr=None) == []


def test_the_check_fails_when_the_two_copies_differ() -> None:
    block = progress.render(_milestones(closed=2), [])
    stale = progress.render(_milestones(closed=1), [])
    (problem,) = progress.check(_texts(block, stale), expected=None, pr=None)
    assert "differ" in problem
    assert "progress.py --write" in problem


def test_the_check_on_a_pr_fails_when_the_block_is_not_the_post_merge_counts() -> None:
    expected = progress.render(
        _milestones(), [progress.Row("M2 Metadata standards", 2, 3)]
    )
    stale = progress.render(_milestones(), [progress.Row("M2 Metadata standards", 1, 3)])
    problems = progress.check(_texts(stale), expected=expected, pr=246)
    assert len(problems) == 2
    assert all("--write --pr 246" in problem for problem in problems)


@pytest.mark.parametrize(
    "text",
    [
        "no block here\n",
        f"{progress.BEGIN}\n{progress.END}\n{progress.BEGIN}\n{progress.END}\n",
        f"{progress.END}\n{progress.BEGIN}\n",
    ],
)
def test_a_file_without_exactly_one_block_is_a_problem(text: str) -> None:
    block = progress.render(_milestones(), [])
    problems = progress.check(
        {"README.md": text, "docs/PLAN.md": block}, expected=None, pr=None
    )
    assert any("README.md: expected exactly one progress block" in p for p in problems)


def test_write_puts_one_computation_in_both_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "docs").mkdir()
    placeholder = f"{progress.BEGIN}\n{progress.END}"
    (tmp_path / "README.md").write_text(
        f"top\n\n{placeholder}\n\nbottom\n", encoding="utf-8"
    )
    (tmp_path / "docs/PLAN.md").write_text(
        f"## Milestones\n\n{placeholder}\n", encoding="utf-8"
    )
    state = progress.GitHubState(
        milestones=_milestones(),
        issues=(_issue(1, "M2 Metadata standards", closed=False),),
        pr_closes=frozenset({1}),
    )
    monkeypatch.setattr(progress, "fetch", lambda repo, pr: state)
    assert (
        progress.main(["--write", "--pr", "9", "--repo", "o/n", "--root", str(tmp_path)])
        == 0
    )
    readme = (tmp_path / "README.md").read_text(encoding="utf-8")
    plan = (tmp_path / "docs/PLAN.md").read_text(encoding="utf-8")
    assert readme.startswith("top\n\n") and readme.endswith("\n\nbottom\n")
    block = progress.extract_block(readme, "README.md")
    assert block == progress.extract_block(plan, "docs/PLAN.md")
    assert "| M2 Metadata standards | `██████████` 1 of 1 |" in block
    assert (
        progress.main(["--check", "--pr", "9", "--repo", "o/n", "--root", str(tmp_path)])
        == 0
    )
    # Off a PR the check reads no GitHub state: the copies only have to agree.
    monkeypatch.setattr(
        progress, "fetch", lambda repo, pr: pytest.fail("fetched off a PR")
    )
    assert progress.main(["--check", "--root", str(tmp_path)]) == 0
