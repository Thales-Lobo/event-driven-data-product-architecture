"""The mutation report (#103): which mutants count, and how the score is computed."""

from __future__ import annotations

import subprocess
import tomllib
from pathlib import Path

import mutation_report as mr
import pytest

ROOT = Path(__file__).resolve().parents[2]
# What mutmut 3 copies into its copy of the repository whatever the configuration says.
MUTMUT_COPIES_ITSELF = {"tests", "pyproject.toml", "uv.lock"}

RESULTS = """\
    datamesh.adapters.standards.identity.x_agent_uri__mutmut_1: killed
    datamesh.adapters.standards.identity.x_agent_uri__mutmut_2: survived
    datamesh.adapters.standards.identity.x_plan_uri__mutmut_1: no tests
    datamesh.adapters.standards.identity.x_plan_uri__mutmut_2: caught by type check
    datamesh.adapters.standards.identity.x_plan_uri__mutmut_3: timeout
    datamesh.domain.metadata.xǁEntryǁcheck__mutmut_1: killed
    datamesh.domain.metadata.xǁEntryǁcheck__mutmut_2: caught by type check
"""


def test_a_mutant_counts_by_its_module_whether_function_or_method() -> None:
    tallies = mr.parse(RESULTS.splitlines())
    assert list(tallies) == [
        "datamesh.adapters.standards.identity",
        "datamesh.domain.metadata",
    ]


def test_stillborn_mutants_are_left_out_and_timeouts_count_as_detected() -> None:
    identity = mr.parse(RESULTS.splitlines())["datamesh.adapters.standards.identity"]
    # Detected: killed and timeout. Undetected: survived and no tests. Stillborn: out.
    assert (identity.detected, identity.undetected) == (2, 2)
    assert identity.score == 50.0
    metadata = mr.parse(RESULTS.splitlines())["datamesh.domain.metadata"]
    assert metadata.score == 100.0


def test_a_module_with_only_stillborn_mutants_has_no_score() -> None:
    tallies = mr.parse(["datamesh.domain.events.x_f__mutmut_1: caught by type check"])
    assert tallies["datamesh.domain.events"].score is None


@pytest.mark.parametrize(
    "line",
    [
        "datamesh.domain.events.x_f__mutmut_1: exploded",  # a status mutmut may add later
        "not a mutant name: killed",
    ],
)
def test_an_unknown_line_fails_instead_of_being_miscounted(line: str) -> None:
    with pytest.raises(ValueError):
        mr.parse([line])


def test_the_report_has_a_row_per_module_and_a_total(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    results = tmp_path / "results.txt"
    results.write_text(RESULTS)
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))

    assert mr.main([str(results)]) == 0
    out = capsys.readouterr().out
    assert "| `datamesh.adapters.standards.identity` | 5 | 2 | 1 | 1 | 1 | 50.0% |" in out
    assert "| `datamesh.domain.metadata` | 2 | 1 | 0 | 0 | 1 | 100.0% |" in out
    assert "| **Total** | 7 | 3 | 1 | 1 | 2 | 60.0% |" in out
    assert summary.read_text() == out.removesuffix("\n")


@pytest.mark.skipif(
    not (ROOT / ".git").exists(),
    reason="mutmut's own copy has no history; the check runs on the repository in CI",
)
def test_mutmuts_copy_holds_every_tracked_top_level_path() -> None:
    # The unit tests read files of the repository, not only its code. A path missing from
    # the copy fails the clean run, and the Mutation workflow, not a PR check, stays red
    # unseen: it did for nine days after #159.
    tracked = subprocess.run(
        ["git", "-C", str(ROOT), "ls-files", "-z"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    top_level = {path.split("/", 1)[0] for path in tracked.split("\0") if path}
    mutmut = tomllib.loads((ROOT / "pyproject.toml").read_text())["tool"]["mutmut"]
    copied = {path.rstrip("/") for path in mutmut["also_copy"]} | MUTMUT_COPIES_ITSELF
    mutated = {path.rstrip("/") for path in mutmut["source_paths"]}
    assert top_level - copied - mutated == set()
