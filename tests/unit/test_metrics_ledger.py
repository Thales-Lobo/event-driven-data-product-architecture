"""The ledger of measures keeps every measurement, and no milestone closes without one."""

from __future__ import annotations

import json
import subprocess
from dataclasses import replace
from pathlib import Path

import metrics_ledger as ml
import pytest

REPO = Path(__file__).resolve().parents[2]
ROW = ml.Row(
    date="2026-12-07",
    milestone="M1",
    at="close",
    commit="5316a7a2f7b3",
    metric="coverage",
    scope="domain",
    value="100.00",
    unit="percent",
    basis="measured",
    source="scripts/coverage_by_layer.py (unit)",
)
ON_BASE = {ROW.commit}
NOTHING_DONE = "| M1 Quality and CI | active | #65 |\n"


def _ledger(*rows: ml.Row) -> str:
    return ml.dump(rows, header=True)


def _problems(*rows: ml.Row, base: str | None = None, plan: str = NOTHING_DONE) -> str:
    return "\n".join(ml.problems(_ledger(*rows), base, plan, ON_BASE))


def test_the_committed_ledger_is_well_formed_and_its_rows_round_trip() -> None:
    text = (REPO / ml.LEDGER).read_text(encoding="utf-8")
    rows = ml.parse(text)
    assert [problem for row in rows for problem in ml.row_problems(row)] == []
    assert ml.dump(rows, header=True) == text


def test_a_new_row_is_accepted_after_those_of_the_base_branch() -> None:
    later = replace(ROW, at="#202", value="99.00")
    assert _problems(ROW, later, base=_ledger(ROW)) == ""


@pytest.mark.parametrize(
    "rows",
    [
        pytest.param([replace(ROW, value="99.00")], id="changed"),
        pytest.param([], id="removed"),
        pytest.param([replace(ROW, scope="application"), ROW], id="inserted-before"),
    ],
)
def test_a_row_of_the_base_branch_never_changes(rows: list[ml.Row]) -> None:
    assert "only append" in _problems(*rows, base=_ledger(ROW))


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        ({"metric": "velocity"}, "unknown metric"),
        ({"unit": "count"}, "coverage is in percent"),
        ({"basis": "estimated"}, "unknown basis"),
        ({"milestone": "soon"}, "not a milestone"),
        ({"at": "later"}, "`at` is"),
        ({"commit": "HEAD"}, "not a 12-character commit"),
        ({"commit": "0" * 12}, "not a commit of the base branch"),
        ({"value": "n/a"}, "not a value"),
        ({"date": "yesterday"}, "not a date"),
        ({"source": ""}, "names its scope and its source"),
    ],
)
def test_a_malformed_row_is_reported(change: dict[str, str], problem: str) -> None:
    assert problem in _problems(replace(ROW, **change))


def test_a_repeated_row_is_reported() -> None:
    assert "repeated row" in _problems(ROW, ROW)


def test_a_file_with_other_columns_is_refused() -> None:
    with pytest.raises(ValueError, match="the header is not"):
        ml.parse("date,value\n2026-12-07,1\n")
    with pytest.raises(ValueError, match="line 2 has 1 cells"):
        ml.parse(_ledger() + "2026-12-07\n")


def test_a_milestone_cannot_close_without_its_measures() -> None:
    done = "| M1 Quality and CI | **done** (2026-12-07) | #65 |\n"
    tests = replace(ROW, metric="tests", scope="unit", value="82", unit="count")
    assert "M1 is done" in _problems(ROW, plan=done)  # its tests were not counted
    assert _problems(ROW, tests, plan=done) == ""
    # From M2 on, every metric is due; a measurement during the milestone is no close.
    m2 = done.replace("M1 Quality and CI", "M2 Metadata standards")
    during = [replace(row, milestone="M2", at="#103") for row in (ROW, tests)]
    missing = _problems(*during, plan=m2)
    assert all(metric in missing for metric in ml.UNITS)


def test_m0_closed_with_nothing_to_measure() -> None:
    assert _problems(ROW, plan="| M0 Baseline | **done** (2026-12-06) | #3 |\n") == ""


def test_each_tool_s_output_becomes_rows(tmp_path: Path) -> None:
    mutants = tmp_path / "results.txt"
    mutants.write_text(
        "    datamesh.domain.metadata.x_a__mutmut_1: killed\n"
        "    datamesh.domain.metadata.x_a__mutmut_2: survived\n"
        "    datamesh.domain.metadata.x_a__mutmut_3: caught by type check\n"
    )
    assert [m[:3] for m in ml.mutation(mutants)] == [
        ("mutation_score", "domain.metadata", 50.0),
        ("mutants_scored", "domain.metadata", 2),
        ("mutation_score", "total", 50.0),
        ("mutants_scored", "total", 2),
    ]
    junit = tmp_path / "junit.xml"
    junit.write_text(
        '<testsuites><testsuite><properties><property name="conformance_vacuous:Cube"'
        ' value="12" /></properties><testcase classname="tests.unit.test_a" name="a" />'
        '<testcase classname="tests.unit.test_a" name="b"><skipped /></testcase>'
        '<testcase classname="tests.e2e.test_b" name="c" /></testsuite></testsuites>'
    )
    assert [m[:3] for m in ml.suite(junit)] == [
        ("tests", "e2e", 1),
        ("tests", "unit", 1),  # a skipped test checked nothing
        ("conformance_vacuous", "Cube", 12.0),
    ]
    summary = {"num_statements": 4, "covered_lines": 3}
    report = {
        "files": {"src/datamesh/domain/metadata.py": {"summary": summary}},
        "totals": {"percent_covered": 75.0},
    }
    measured = tmp_path / "coverage.json"
    measured.write_text(json.dumps(report))
    rows = list(ml.coverage(REPO / "pyproject.toml", measured, measured))
    assert ("coverage", "domain", 75.0) in [row[:3] for row in rows]
    assert rows[-1][:3] == ("coverage", "total", 75.0)


def test_a_table_shows_each_scope_at_each_point_and_the_last_correction() -> None:
    other = replace(ROW, milestone="M2", commit="f00e12c00000")
    rows = [
        replace(ROW, scope="total", value="43.15"),
        ROW,
        replace(other, scope="catalog", value="98.00"),
        replace(other, scope="catalog", value="98.09"),  # corrects the row above
    ]
    assert ml.table(rows, "coverage").splitlines() == [
        "| coverage | M1 close (`5316a7a`) | M2 close (`f00e12c`) |",
        "|---|---:|---:|",
        "| domain | 100.00% | — |",
        "| catalog | — | 98.09% |",
        "| total | 43.15% | — |",
    ]


def _git(root: Path, *args: str) -> None:
    identity = ["-c", "user.name=t", "-c", "user.email=t@example.org"]
    command = ["git", "-C", str(root), *identity, *args]
    subprocess.run(command, check=True, capture_output=True)


def test_a_measurement_is_appended_only_for_the_code_that_was_measured(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "docs/evaluation").mkdir(parents=True)
    (tmp_path / "src").mkdir()
    (tmp_path / "src/a.py").write_text("A = 1\n")
    _git(tmp_path, "init", "--quiet")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "--quiet", "--no-verify", "--message", "measured")
    junit = tmp_path / "junit.xml"
    junit.write_text(
        '<testsuite><testcase classname="tests.unit.test_a" name="a" /></testsuite>'
    )
    monkeypatch.chdir(tmp_path)
    command = ["append", "--milestone", "M2", "--commit", "HEAD", "--junit", str(junit)]

    assert ml.main(command) == 0
    assert ml.main([*command, "--at", "#202"]) == 0  # the header is written once
    rows = ml.parse((tmp_path / ml.LEDGER).read_text())
    assert [(r.milestone, r.at, r.metric, r.scope, r.value) for r in rows] == [
        ("M2", "close", "tests", "unit", "1"),
        ("M2", "#202", "tests", "unit", "1"),
    ]

    (tmp_path / "src/a.py").write_text("A = 2\n")
    with pytest.raises(SystemExit, match=r"src/a\.py differ"):
        ml.main(command)
