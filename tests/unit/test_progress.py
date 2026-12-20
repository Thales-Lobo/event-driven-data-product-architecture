"""The progress view (#244, #248): counting, rendering and checking, on fixed data."""

from __future__ import annotations

import re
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


def _table(closed: int = 2, m2: tuple[int, int] = (53, 65)) -> list[progress.Row]:
    table = progress.rows(_milestones(closed), [])
    table[2] = progress.Row(TITLES[2], closed > 2, *m2)
    return table


def _issue(
    number: int, milestone: str | None, closed: bool, withdrawn: bool = False
) -> progress.Issue:
    return progress.Issue(number, milestone, closed, withdrawn)


def _row(table: list[progress.Row], key: str) -> progress.Row:
    return next(row for row in table if row.key == key)


def test_the_readme_holds_one_line_and_one_bar_and_no_caveat() -> None:
    block = progress.render_readme(_table(closed=2))
    assert block.startswith(progress.BEGIN)
    assert block.endswith(progress.END)
    assert "**Milestones completed: 2 of 7**" in block
    assert (
        "![Milestones completed: M0 and M1, of M0 to M6](docs/progress/overall.svg)"
        in block
    )
    # The fixed denominator needs no caveat, and the table is PLAN.md's.
    assert "move back" not in block
    assert "|" not in block


def test_the_overall_denominator_is_the_plans_seven() -> None:
    # A new milestone on GitHub does not move the denominator: the plan's seven count.
    extra = (*_milestones(closed=2), progress.Milestone("M7 Later", closed=False))
    assert progress.plan_milestones(extra) == list(_milestones(closed=2))


def test_a_milestone_of_the_plan_missing_on_github_is_an_error() -> None:
    with pytest.raises(ValueError, match="M3"):
        progress.plan_milestones(m for m in _milestones() if not m.title.startswith("M3"))


@pytest.mark.parametrize(
    ("closed", "words"),
    [
        (0, "Milestones completed: none, of M0 to M6"),
        (1, "Milestones completed: M0, of M0 to M6"),
        (3, "Milestones completed: M0, M1 and M2, of M0 to M6"),
    ],
)
def test_the_overall_bar_is_described_in_words(closed: int, words: str) -> None:
    assert progress.describe(_table(closed)) == words


def test_the_overall_bar_fills_one_segment_per_closed_milestone() -> None:
    svg = progress.render_overall(_table(closed=2))
    filled = re.findall(rf'fill="{progress.DONE_FILL}"', svg)
    outlined = re.findall(rf'stroke="{progress.TODO_STROKE}"', svg)
    assert (len(filled), len(outlined)) == (2, 5)
    assert re.findall(r">(M\d)</text>", svg) == list(progress.MILESTONES)
    assert '<title id="title">Milestones completed: M0 and M1, of M0 to M6' in svg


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


def _fill(svg: str) -> int:
    widths = re.findall(
        rf'width="(\d+)" height="\d+" rx="3" fill="{progress.DONE_FILL}"', svg
    )
    return int(widths[0]) if widths else 0


@pytest.mark.parametrize(
    ("done", "known", "fill"),
    [
        (0, 0, 0),
        (64, 65, 118),  # rounded down: full only when every issue is closed
        (65, 65, progress.BAR_WIDTH),
        (1, 3, 40),
        (4, 7, 68),  # 68.57: down, not to the nearest
    ],
)
def test_a_milestone_bar_is_rounded_down(done: int, known: int, fill: int) -> None:
    svg = progress.render_bar(progress.Row("M2 Metadata standards", False, done, known))
    assert _fill(svg) == fill
    assert f"M2 Metadata standards: {done} of {known} issues closed" in svg


def _luminance(colour: str) -> float:
    channels = [int(colour[index : index + 2], 16) / 255 for index in (1, 3, 5)]
    linear = [
        c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels
    ]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _contrast(first: str, second: str) -> float:
    lighter, darker = sorted((_luminance(first), _luminance(second)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


@pytest.mark.parametrize("background", progress.BACKGROUNDS)
@pytest.mark.parametrize("colour", [progress.DONE_FILL, progress.TODO_STROKE])
def test_every_bar_colour_reads_against_every_github_theme(
    colour: str, background: str
) -> None:
    # WCAG 2.2, 1.4.11: 3 to 1 for a shape. One image serves every theme only if both
    # of its colours keep it against each page.
    assert _contrast(colour, background) >= 3


def test_the_label_on_a_done_segment_reads() -> None:
    # Bold at 20 px is large text, for which WCAG 2.2 asks 3 to 1.
    assert _contrast(progress.DONE_LABEL, progress.DONE_FILL) >= 3


def test_the_contrast_check_can_fail() -> None:
    # The negative control (F-004): a light grey on white is refused.
    assert _contrast("#d0d7de", "#ffffff") < 3


def test_plan_holds_the_table_with_the_words_that_its_denominator_moves() -> None:
    block = progress.render_plan(_table())
    assert (
        "| Milestone | Completed | Issues closed, of the issues known so far |" in block
    )
    assert (
        "| M2 Metadata standards | no |"
        " ![M2: 53 of 65 issues closed](progress/M2.svg) 53 of 65 |"
    ) in block
    assert "can move back" in " ".join(block.splitlines())
    assert all(
        len(line) <= 120 for line in block.splitlines() if not line.startswith("|")
    )


def test_the_state_plan_records_renders_the_same_table() -> None:
    table = _table()
    assert progress.parse_state(progress.render_plan(table)) == table


@pytest.mark.parametrize(
    "block",
    [
        f"{progress.BEGIN}\n{progress.END}",
        f"{progress.BEGIN}\n{progress.STATE}\nnot json\n{progress.STATE_END}\n"
        f"{progress.END}",
        f'{progress.BEGIN}\n{progress.STATE}\n["M0 Baseline", true]\n'
        f"{progress.STATE_END}\n{progress.END}",
    ],
)
def test_a_plan_block_without_a_readable_state_is_an_error(block: str) -> None:
    with pytest.raises(ValueError, match="state"):
        progress.parse_state(block)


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


def _texts(table: list[progress.Row]) -> dict[str, str]:
    """Every file of the view as ``--write`` leaves it."""
    rendered = progress.render(table)
    texts = {
        path: part
        for path, part in rendered.items()
        if path not in (progress.README, progress.PLAN)
    }
    texts[progress.README] = f"# Readme\n\n{rendered[progress.README]}\n\nmore\n"
    texts[progress.PLAN] = f"## Milestones\n\n{rendered[progress.PLAN]}\n"
    return texts


def test_the_check_passes_when_every_part_is_one_computation() -> None:
    table = _table()
    assert progress.check(_texts(table), expected=table, pr=1) == []
    assert progress.check(_texts(table), expected=None, pr=None) == []


def test_off_a_pr_a_readme_not_rendered_from_plans_state_fails() -> None:
    texts = _texts(_table(closed=2))
    texts[progress.README] = progress.render(_table(closed=1))[progress.README]
    (problem,) = progress.check(texts, expected=None, pr=None)
    assert problem.startswith("README.md: not what the state docs/PLAN.md records")
    assert "progress.py --write" in problem


def test_off_a_pr_a_stale_or_missing_bar_fails() -> None:
    texts = _texts(_table(m2=(53, 65)))
    texts["docs/progress/M2.svg"] = progress.render_bar(
        progress.Row(TITLES[2], False, 52, 65)
    )
    texts["docs/progress/overall.svg"] = ""
    problems = progress.check(texts, expected=None, pr=None)
    assert sorted(problem.split(":")[0] for problem in problems) == [
        "docs/progress/M2.svg",
        "docs/progress/overall.svg",
    ]


def test_a_hand_edit_of_plans_table_fails_off_a_pr() -> None:
    texts = _texts(_table())
    texts[progress.PLAN] = texts[progress.PLAN].replace("53 of 65 |", "60 of 65 |")
    (problem,) = progress.check(texts, expected=None, pr=None)
    assert problem.startswith("docs/PLAN.md: not what the state docs/PLAN.md records")


def test_the_check_on_a_pr_fails_when_a_part_is_not_the_post_merge_counts() -> None:
    stale = _texts(_table(m2=(1, 3)))
    problems = progress.check(stale, expected=_table(m2=(2, 3)), pr=246)
    assert sorted(problem.split(":")[0] for problem in problems) == [
        "docs/PLAN.md",
        "docs/progress/M2.svg",
    ]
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
    texts = _texts(_table())
    texts[progress.README] = text
    problems = progress.check(texts, expected=None, pr=None)
    assert any("README.md: expected exactly one progress block" in p for p in problems)


def test_write_puts_one_computation_in_every_file(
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
    assert readme.startswith("top\n\n") and readme.endswith("\n\nbottom\n")
    assert "**Milestones completed: 2 of 7**" in readme
    plan = (tmp_path / "docs/PLAN.md").read_text(encoding="utf-8")
    assert "![M2: 1 of 1 issues closed](progress/M2.svg) 1 of 1 |" in plan
    bar = (tmp_path / "docs/progress/M2.svg").read_text(encoding="utf-8")
    assert _fill(bar) == progress.BAR_WIDTH
    assert sorted(p.name for p in (tmp_path / "docs/progress").iterdir()) == sorted(
        [f"{key}.svg" for key in progress.MILESTONES] + ["overall.svg"]
    )
    assert (
        progress.main(["--check", "--pr", "9", "--repo", "o/n", "--root", str(tmp_path)])
        == 0
    )
    # Off a PR the check reads no GitHub state: every part must be PLAN.md's state.
    monkeypatch.setattr(
        progress, "fetch", lambda repo, pr: pytest.fail("fetched off a PR")
    )
    assert progress.main(["--check", "--root", str(tmp_path)]) == 0
    (tmp_path / "docs/progress/M0.svg").unlink()
    assert progress.main(["--check", "--root", str(tmp_path)]) == 1


def test_the_repository_holds_one_computation() -> None:
    # The committed view itself, as the plan job checks it on main.
    texts = {
        path: (progress.ROOT / path).read_text(encoding="utf-8")
        for path in progress.files()
    }
    assert progress.check(texts, expected=None, pr=None) == []
