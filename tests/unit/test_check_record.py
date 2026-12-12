"""The record changes only forward (ADR 0008): accepted ADRs and the divergence log."""

from __future__ import annotations

import subprocess
from pathlib import Path

import check_record as cr
import pytest

PATH = "docs/adr/0009-example.md"
ADR = """\
# ADR 0009: An example

- Date: 2026-12-11
- Status: accepted.
- Implementation: #1, which
  wraps onto a second line.

## Decision

1. **Do the thing.**
"""
AMENDED = ADR + "\n## Amendments\n\n- 2026-12-12 (#2): A typo in decision 1.\n"


def _messages(problems: list[cr.Problem]) -> list[str]:
    return [problem.message for problem in problems]


# --- ADRs -----------------------------------------------------------------------------


def test_a_new_adr_and_a_draft_may_change_freely() -> None:
    assert cr.adr_problems(PATH, None, ADR) == []
    draft = ADR.replace("accepted.", "proposed.")
    assert cr.adr_problems(PATH, draft, draft.replace("the thing", "another thing")) == []
    assert cr.adr_problems(PATH, draft, None) == []


def test_the_status_block_may_change_and_grow() -> None:
    superseded = ADR.replace(
        "- Status: accepted.",
        "- Status: superseded by ADR 0010 (2026-12-12),\n  whose context says why.",
    )
    assert cr.adr_problems(PATH, ADR, superseded) == []


@pytest.mark.parametrize(
    "edit",
    [
        ("Do the thing.", "Do another thing."),  # a decision
        (
            "wraps onto a second line.",
            "wraps differently.",
        ),  # a continuation of another item
        ("## Decision\n", "## Decision\n\nA new paragraph.\n"),  # an insertion
    ],
)
def test_any_other_change_to_an_accepted_body_fails(edit: tuple[str, str]) -> None:
    for status in ("accepted.", "superseded by ADR 0010."):
        base = ADR.replace("accepted.", status)
        problems = cr.adr_problems(PATH, base, base.replace(*edit))
        assert any("body changed" in message for message in _messages(problems)), status


def test_amendments_are_appended() -> None:
    assert cr.adr_problems(PATH, ADR, AMENDED) == []
    second = AMENDED + "- 2026-12-13 (#3): A dead link.\n  Its replacement.\n"
    assert cr.adr_problems(PATH, AMENDED, second) == []


def test_an_earlier_amendment_never_changes() -> None:
    edited = AMENDED.replace("A typo in decision 1.", "Two typos in decision 1.")
    assert _messages(cr.adr_problems(PATH, AMENDED, edited)) == [
        "an earlier amendment changed: amendments are only appended"
    ]


def test_an_amendment_is_dated_and_names_its_pr() -> None:
    for item in ("- A typo.", "- 2026-12-12: A typo.", "- 2026-12-12 (PR 2): A typo."):
        problems = cr.adr_problems(PATH, ADR, ADR + f"\n## Amendments\n\n{item}\n")
        assert _messages(problems) == ["an amendment starts `- YYYY-MM-DD (#PR): `"], item


def test_amendments_are_the_last_section() -> None:
    after = AMENDED + "\n## Consequences\n\n- Changed.\n"
    assert "`## Amendments` is the last section" in _messages(
        cr.adr_problems(PATH, ADR, after)
    )


def test_an_accepted_adr_is_never_deleted() -> None:
    assert _messages(cr.adr_problems(PATH, ADR, None)) == [
        "an accepted ADR is never deleted or renamed: supersede it"
    ]


# --- The divergence log ---------------------------------------------------------------

RATIONALE = (
    "Per-key ordering makes the latest version win soundly, consumer groups scale the "
    "control "
    "plane horizontally, and the replayable log lets a new consumer rebuild its state"
)
ROW = (
    "| {id} | 2026-12-11 | M2, PR #171 (#167) | §4.6 (p. 24) leaves the broker open. | "
    "{implemented} | {rationale} | §4.6 can name Kafka with these reasons. |"
)
HEADER = (
    "| ID | Date | Milestone/PR | Qualification | Implemented | Rationale | Impact |\n"
    "|---|---|---|---|---|---|---|\n"
)


def _row(
    id: str = "D-001",
    implemented: str = "**Concretizes.** Apache Kafka.",
    rationale: str = RATIONALE,
    **cells: str,
) -> str:
    row = ROW.format(id=id, implemented=implemented, rationale=rationale)
    for old, new in cells.items():
        row = row.replace(old, new)
    return row


def _log(*rows: str) -> str:
    return "# Divergence log\n\n" + HEADER + "\n".join(rows) + "\n"


def test_a_well_formed_new_row_passes() -> None:
    assert cr.log_problems(None, _log(_row())) == []
    second = _row("D-002", rationale=RATIONALE.replace("Per-key", "Per-entity"))
    assert cr.log_problems(_log(_row()), _log(_row(), second)) == []


def test_rows_never_change_move_or_go() -> None:
    base = _log(_row(), _row("D-002", rationale=RATIONALE + " again"))
    changed = base.replace("Apache Kafka.", "Apache Kafka 4.", 1)
    assert "D-001 changed or moved" in _messages(cr.log_problems(base, changed))[0]
    removed = _log(_row())
    assert "D-002 was removed: the log is append-only" in _messages(
        cr.log_problems(base, removed)
    )


def test_ids_run_in_sequence() -> None:
    problems = cr.log_problems(
        None, _log(_row(), _row("D-003", rationale=RATIONALE + " too"))
    )
    assert _messages(problems) == ["D-003 is out of sequence: expected D-002"]


@pytest.mark.parametrize(
    ("rationale", "words"),
    [
        ("", 0),
        (
            "Prototype scope. Tracked in #36 (raw zone) and #34 (deduplication, drift).",
            5,
        ),
        (
            "TBD, see the PR and ADR 0004; as above for D-010 (`v_x`, §4.4.2).",
            2,
        ),
    ],
)
def test_a_rationale_says_why_in_its_own_words(rationale: str, words: int) -> None:
    (message,) = _messages(cr.log_problems(None, _log(_row(rationale=rationale))))
    assert message.startswith(f"D-001: the rationale has {words} words of its own")


def test_a_rationale_is_not_a_copy_of_another_rows() -> None:
    problems = cr.log_problems(_log(_row()), _log(_row(), _row("D-002")))
    assert _messages(problems) == ["D-002: the rationale copies D-001's"]


def test_a_row_cites_the_qualification_and_the_dissertation() -> None:
    row = _row(
        **{"§4.6 (p. 24) leaves": "The text leaves", "§4.6 can name": "It can name"}
    )
    messages = _messages(cr.log_problems(None, _log(row)))
    assert [message.split('"')[1] for message in messages] == [
        "What the qualification states",
        "Impact on the dissertation text",
    ]


def test_a_row_starts_with_its_kind() -> None:
    (message,) = _messages(cr.log_problems(None, _log(_row(implemented="Apache Kafka."))))
    assert "starts with its kind in bold" in message


def test_a_supersession_is_marked_so_the_view_can_read_it() -> None:
    first = _row()
    marked = [
        "**Refines.** **Supersedes D-001**: Kafka 4.",
        "**Refines.** **Supersedes part of D-001**: the partition count.",
    ]
    for implemented in marked:
        second = _row("D-002", implemented=implemented, rationale=RATIONALE + " again")
        assert cr.log_problems(_log(first), _log(first, second)) == [], implemented
    for implemented in (
        "**Refines** (supersedes D-001).",
        "**Refines.** Supersedes D-001.",
    ):
        second = _row("D-002", implemented=implemented, rationale=RATIONALE + " again")
        (message,) = _messages(cr.log_problems(_log(first), _log(first, second)))
        assert "mark a supersession as **Supersedes D-0NN**" in message, implemented


def test_a_partial_supersession_names_its_part() -> None:
    first = _row()
    for implemented in (
        "**Refines.** **Supersedes part of D-001**. Kafka 4.",
        "**Refines.** **Supersedes part of D-001**: . Kafka 4.",
    ):
        second = _row("D-002", implemented=implemented, rationale=RATIONALE + " again")
        (message,) = _messages(cr.log_problems(_log(first), _log(first, second)))
        assert "name the part after the marker" in message, implemented


def test_a_row_supersedes_only_an_earlier_row() -> None:
    row = _row(implemented="**Refines.** **Supersedes D-007**: a future row.")
    (message,) = _messages(cr.log_problems(None, _log(row)))
    assert message == "D-001: supersedes D-007, which is not an earlier row"


def test_a_row_has_every_column() -> None:
    row = _row().replace(" | §4.6 can name Kafka with these reasons.", "")
    assert _messages(cr.log_problems(None, _log(row))) == ["D-001: has 6 columns, not 7"]


def test_the_repository_record_is_well_formed() -> None:
    # The live log parses into complete rows in sequence. Its legacy rows are not held to
    # the rules for new rows, which apply from the row after the base.
    log = (Path(__file__).resolve().parents[2] / cr.LOG_PATH).read_text()
    rows = cr.parse_rows(log)
    assert len(rows) >= 37
    assert all(len(row.cells) == cr.COLUMNS for row in rows)
    assert cr.log_problems(log, log) == []


# --- The thesis map -----------------------------------------------------------------

EXPECTED = {"D-001", "D-002", "F-001", "ADR 0001"}


def test_every_record_is_placed_in_the_map() -> None:
    assert cr.map_problems("D-001, D-002, F-001 and ADR 0001", EXPECTED, ["F-001"]) == []
    assert _messages(
        cr.map_problems("D-001, F-001 and ADR 0001", EXPECTED, ["F-001"])
    ) == ["D-002 is not placed in the thesis map (ADR 0008)"]


def test_the_map_names_nothing_that_does_not_exist() -> None:
    text = "D-001, D-002, D-003, F-001, ADR 0001 and ADR 0009"
    assert _messages(cr.map_problems(text, EXPECTED, ["F-001"])) == [
        "names ADR 0009, which does not exist",
        "names D-003, which does not exist",
    ]


def test_findings_run_in_sequence() -> None:
    (problem,) = cr.map_problems(
        "D-001 D-002 F-001 ADR 0001", EXPECTED, ["F-001", "F-003"]
    )
    assert (problem.path, problem.message) == (
        cr.FINDINGS_PATH,
        "F-003 is out of sequence: expected F-002",
    )


def test_the_records_are_the_rows_the_findings_and_the_adrs() -> None:
    findings = (
        "# Findings\n\n```markdown\n## F-NNN: a template\n```\n\n"
        "## F-001: A claim.\n\nOnly a heading names a finding, not F-001 in its text.\n"
    )
    expected, ids = cr.records(_log(_row()), findings, {"0001-baseline.md"})
    assert (expected, ids) == ({"D-001", "F-001", "ADR 0001"}, ["F-001"])


def test_the_repository_map_places_every_record() -> None:
    root = Path(__file__).resolve().parents[2]
    adrs = {path.name for path in (root / cr.ADR_DIR).glob("*.md")}
    expected, ids = cr.records(
        (root / cr.LOG_PATH).read_text(), (root / cr.FINDINGS_PATH).read_text(), adrs
    )
    assert cr.map_problems((root / cr.MAP_PATH).read_text(), expected, ids) == []


# --- Against git ----------------------------------------------------------------------


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


def test_evaluate_compares_the_tree_with_the_merge_base(tmp_path: Path) -> None:
    _git(tmp_path, "init", "-q", "-b", "main")
    _git(tmp_path, "config", "user.email", "test@example.org")
    _git(tmp_path, "config", "user.name", "test")
    (tmp_path / "docs" / "adr").mkdir(parents=True)
    (tmp_path / PATH).write_text(ADR)
    (tmp_path / cr.LOG_PATH).write_text(_log(_row()))
    (tmp_path / cr.FINDINGS_PATH).write_text("# Findings\n\n## F-001: A claim.\n")
    (tmp_path / cr.MAP_PATH).write_text("D-001, F-001 and ADR 0009.\n")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-q", "-m", "base")
    _git(tmp_path, "checkout", "-q", "-b", "change")
    # main moves on after the branch forks: it amends the ADR. The branch, which never saw
    # that amendment, is compared with the fork point, not with main's tip.
    _git(tmp_path, "checkout", "-q", "main")
    (tmp_path / PATH).write_text(AMENDED)
    _git(tmp_path, "commit", "-q", "-am", "amend on main")
    _git(tmp_path, "checkout", "-q", "change")
    assert cr.evaluate(tmp_path, "main") == []

    (tmp_path / PATH).write_text(AMENDED)
    assert cr.evaluate(tmp_path, "main") == []

    (tmp_path / PATH).write_text(ADR.replace("the thing", "another thing"))
    (tmp_path / cr.LOG_PATH).unlink()
    assert [(p.path, p.message.split(":")[0]) for p in cr.evaluate(tmp_path, "main")] == [
        (PATH, "an accepted ADR's body changed"),
        (cr.LOG_PATH, "the divergence log is missing"),
    ]
