"""The register keeps every claim, what it cites, and each change of its status."""

from __future__ import annotations

import subprocess
from pathlib import Path

import check_claims as cc
import pytest

REPO = Path(__file__).resolve().parents[2]
ROW = (
    "| CL-001 | contribution | It holds | §4.6 | `tests/unit/test_x.py` | A failure "
    "| verified by test (2026-12-07) |"
)
CHANGE = "| 2026-12-16 | CL-001 | verified by test | narrowed | It said too much |"
NARROWED = ROW.replace("It holds", "Part of it holds").replace(
    "verified by test (2026-12-07)", "narrowed (2026-12-16)"
)


def _register(*rows: str, changes: tuple[str, ...] = ()) -> str:
    return "\n".join(
        [
            "## Claims",
            "",
            "| ID | Kind | Claim | Asserted in | Evidence | Refuted by | Status |",
            "|---|---|---|---|---|---|---|",
            *rows,
            "",
            "## Changes",
            "",
            "| Date | Row | From | To | Why |",
            "|---|---|---|---|---|",
            *changes,
            "",
        ]
    )


def _form(*rows: str) -> str:
    return "\n".join(problem.message for problem in cc.form_problems(_register(*rows)))


def _history(text: str, base: str | None = None) -> str:
    return "\n".join(problem.message for problem in cc.history_problems(text, base))


def test_the_committed_register_is_complete() -> None:
    text = (REPO / cc.REGISTER).read_text(encoding="utf-8")
    assert len(cc.parse(text)) == len(cc.claim_lines(text)) > 0
    assert cc.form_problems(text) == []
    assert cc.history_problems(text, None) == []


def test_a_complete_row_is_accepted() -> None:
    assert _form(ROW) == ""


@pytest.mark.parametrize(
    ("old", "new", "problem"),
    [
        ("CL-001", "CL-002", "out of sequence"),
        ("contribution", "result", "unknown kind"),
        ("| A failure ", "| ", "empty cell"),
        ("| A failure ", "| — ", "empty cell"),
        ("| A failure ", "", "6 cells"),
        ("verified by test (2026-12-07)", "verified by test", "the status is"),
        ("verified by test", "true", "unknown status"),
        ("2026-12-07", "2026-13-07", "not a date"),
        ("`tests/unit/test_x.py`", "a reading", "cites nothing of that kind"),
        ("verified by test", "verified by record", "cites nothing of that kind"),
        (
            "verified by test",
            "verified against the literature",
            "cites nothing of that kind",
        ),
        ("verified by test", "withdrawn", "cites nothing of that kind"),
    ],
)
def test_an_incomplete_row_is_reported(old: str, new: str, problem: str) -> None:
    assert problem in _form(ROW.replace(old, new))


def test_a_withdrawn_claim_cites_the_decision_that_withdrew_it() -> None:
    withdrawn = ROW.replace("verified by test (2026-12-07)", "withdrawn (2026-12-20)")
    assert _form(withdrawn.replace("`tests/unit/test_x.py`", "None since D-001")) == ""
    assert "cites nothing of that kind" in _form(
        withdrawn.replace("`tests/unit/test_x.py`", "F-001")
    )


def test_what_a_row_cites_exists(tmp_path: Path) -> None:
    test = tmp_path / "tests" / "unit" / "test_x.py"
    test.parent.mkdir(parents=True)
    test.write_text("async def test_it() -> None: ...\n", encoding="utf-8")

    def cited(evidence: str) -> list[str]:
        text = _register(ROW.replace("`tests/unit/test_x.py`", evidence))
        found = cc.citation_problems(tmp_path, text, {"D-001", "ADR 0001"})
        return [problem.message for problem in found]

    assert cited("ADR 0001, D-001; `tests/unit/test_x.py::test_it`") == []
    assert cited("D-002") == ["cites D-002, which does not exist"]
    assert cited("F-009") == ["cites F-009, which does not exist"]
    assert cited("`docs/NONE.md`") == ["cites docs/NONE.md, which does not exist"]
    assert cited("`tests/unit/test_x.py::test_i`") == [
        "cites tests/unit/test_x.py::test_i, which does not exist"
    ]


def test_a_claim_that_changes_says_so_under_changes() -> None:
    base = _register(ROW)
    assert "no line in Changes" in _history(_register(NARROWED), base)
    assert _history(_register(NARROWED, changes=(CHANGE,)), base) == ""


def test_an_old_line_does_not_cover_a_new_change() -> None:
    base = _register(NARROWED, changes=(CHANGE,))
    again = NARROWED.replace("Part of it holds", "Less of it holds")
    assert "no line in Changes" in _history(_register(again, changes=(CHANGE,)), base)


def test_new_evidence_is_not_a_change_of_the_claim() -> None:
    more = ROW.replace("`tests/unit/test_x.py`", "`tests/unit/test_y.py`")
    assert _history(_register(more), _register(ROW)) == ""


def test_a_row_is_never_removed() -> None:
    assert "CL-001 was removed" in _history(_register(), _register(ROW))


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param((), id="removed"),
        pytest.param((CHANGE.replace("too much", "a lot"),), id="edited"),
    ],
)
def test_a_line_of_changes_never_changes(changes: tuple[str, ...]) -> None:
    base = _register(NARROWED, changes=(CHANGE,))
    assert "only append" in _history(_register(NARROWED, changes=changes), base)


@pytest.mark.parametrize(
    ("lines", "problem"),
    [
        ((CHANGE.replace("CL-001", "CL-009"),), "CL-009 is not a row"),
        ((CHANGE.replace("| narrowed |", "| refuted |"),), "its last change says"),
        ((CHANGE.replace("2026-12-16", "2026-12-15"),), "its last change says"),
        ((CHANGE, CHANGE), "was 'narrowed' before this line"),
        ((CHANGE, CHANGE.replace("2026-12-16", "2026-12-01")), "earlier than the line"),
        ((CHANGE.replace("It said too much", ""),), "none of them empty"),
    ],
)
def test_the_changes_lead_to_the_status_each_row_has(
    lines: tuple[str, ...], problem: str
) -> None:
    assert problem in _history(_register(NARROWED, changes=lines))


def test_the_register_is_compared_with_the_branch_it_merges_into(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def git(*args: str) -> None:
        identity = ("-c", "user.name=t", "-c", "user.email=t@example.org")
        subprocess.run(["git", *identity, *args], cwd=tmp_path, check=True)

    register = tmp_path / cc.REGISTER
    test = tmp_path / "tests" / "unit" / "test_x.py"
    for path, text in ((register, _register(ROW)), (test, "")):
        path.parent.mkdir(parents=True)
        path.write_text(text, encoding="utf-8")
    git("init", "-q", "-b", "main")
    git("add", ".")
    git("commit", "-q", "--no-verify", "-m", "base")
    monkeypatch.chdir(tmp_path)

    assert cc.main(["--base", "main"]) == 0
    register.write_text(_register(NARROWED), encoding="utf-8")
    assert cc.main(["--base", "main"]) == 1
    assert "no line in Changes" in capsys.readouterr().out
