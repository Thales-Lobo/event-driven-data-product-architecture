"""The divergence log in force (ADR 0008, decision 8): a view generated from the log."""

from __future__ import annotations

import re
from pathlib import Path

import check_record as cr
import export_divergences as ed

ROOT = Path(__file__).resolve().parents[2]
RATIONALE = " ".join(["Because"] * 25)


def _row(
    row_id: str, implemented: str, qualification: str = "§4.6 (p. 24) says so."
) -> str:
    return (
        f"| {row_id} | 2026-12-11 | M2, PR #1 (#2) | {qualification} | {implemented} | "
        f"{RATIONALE} {row_id} | §4.6 changes. |"
    )


def _rows(*rows: str) -> list[cr.Row]:
    return cr.parse_rows("\n".join(rows))


def test_markers_from_d038_on_are_read_whole_or_in_part() -> None:
    rows = _rows(
        _row("D-038", "**Refines.** **Supersedes D-002**, and more."),
        _row(
            "D-039", "**Refines.** **Supersedes part of D-003**: the topic names. Rest."
        ),
    )
    new = [r for r in ed.relations(rows) if r not in ed.LEGACY]
    assert new == [
        ed.Relation("D-002", "D-038", ed.WHOLE, ", and more"),
        ed.Relation("D-003", "D-039", ed.PART, "the topic names"),
    ]


def test_a_row_superseded_whole_leaves_the_rows_in_force() -> None:
    rows = _rows(
        _row("D-038", "**Concretizes.** Kafka."),
        _row("D-039", "**Refines.** **Supersedes D-038**, now Kafka 4."),
    )
    view = ed.render(rows)
    assert "### D-038" not in view
    assert "### D-039" in view
    assert view.endswith("| D-038 | [D-039](#d-039) |\n")
    assert "Of its 2 rows, 1 are in force and 1 are superseded whole." in " ".join(
        view.split()
    )


def test_a_part_superseded_stays_in_force_with_the_part_named() -> None:
    rows = _rows(
        _row("D-038", "**Concretizes.** Kafka, three partitions."),
        _row(
            "D-039",
            "**Refines.** **Supersedes part of D-038**: the partition count. Six.",
        ),
    )
    view = ed.render(rows)
    entry = view.split("### D-038")[1].split("###")[0]
    assert "| Superseded in part by | [D-039](#d-039): the partition count |" in entry


def test_the_legacy_relations_read_as_the_rows_say() -> None:
    view = ed.render(cr.parse_rows((ROOT / cr.LOG_PATH).read_text()))
    for earlier, verb, later in [
        ("D-001", "Corrected by", "D-025"),
        ("D-016", "Superseded in part by", "D-020"),
        ("D-013", "Gap closed by", "D-027"),
    ]:
        entry = view.split(f"### {earlier}\n")[1].split("###")[0]
        assert f"| {verb} | [{later}](#{later.lower()}): " in entry
    assert "| D-010 | [D-021](#d-021) |" in view
    gaps = view.split("## Open gaps")[1].split("## Rows in force")[0]
    assert "D-013" not in gaps
    assert "[D-007](#d-007)" in gaps


def test_each_legacy_relation_is_in_the_later_rows_own_words() -> None:
    # The table restates prose that never changes, so every relation must name a row the
    # later row itself cites, and every informal "supersedes D-0NN" up to D-037 is in it.
    rows = {row.id: row for row in cr.parse_rows((ROOT / cr.LOG_PATH).read_text())}
    pairs = {(r.earlier, r.later) for r in ed.LEGACY}
    for relation in ed.LEGACY:
        assert relation.earlier < relation.later <= f"D-{ed.LEGACY_LAST:03d}"
        assert relation.earlier in rows[relation.later].cells[4], relation
    for row in rows.values():
        if int(row.id[2:]) > ed.LEGACY_LAST:
            continue
        for match in cr.INFORMAL_SUPERSEDES.finditer(row.cells[4]):
            earlier = match.group(0)[-5:]
            assert (earlier, row.id) in pairs, (row.id, match.group(0))


def test_a_legacy_quote_is_in_the_earlier_rows_own_words() -> None:
    # The view shows the quote as the part of the earlier row that no longer holds. A
    # phrase from the later row's paraphrase would point the author at words the earlier
    # row never wrote, as D-026's "no forward compatibility" did until #173. A fragment
    # quoted mid-sentence may change its first letter's case, as D-036 quotes D-032.
    rows = {row.id: row for row in cr.parse_rows((ROOT / cr.LOG_PATH).read_text())}
    quoted = [(r, q) for r in ed.LEGACY for q in re.findall(r'"([^"]+)"', r.what)]
    assert len(quoted) >= 4
    for relation, quote in quoted:
        text = " ".join(rows[relation.earlier].cells)
        forms = {quote, quote[0].swapcase() + quote[1:]}
        assert any(form in text for form in forms), (relation.earlier, quote)


def test_sections_are_read_once_each_with_listing_ranges_expanded() -> None:
    text = "Listings 4.1\u20134.2 (pp. 21\u201322), § 4.6 and §4.6 again; Fig. 4.1; Ch. 4"
    assert ed.sections(text) == [
        "Listing 4.1",
        "Listing 4.2",
        "§4.6",
        "Fig. 4.1",
        "Ch. 4",
    ]


def test_the_index_orders_sections_and_keeps_rows_without_one() -> None:
    rows = _rows(
        _row("D-038", "**Gap.** None yet (#36).", qualification="Fig. 4.1 and §4.10.1"),
        _row("D-039", "**Extends.** More.", qualification="Ch. 4, §4.2"),
        _row("D-040", "**Extends.** More.", qualification="The text is silent."),
    )
    index = ed.render(rows).split("## Open gaps")[0]
    order = [
        line.split(" | ")[0][2:] for line in index.splitlines() if line.startswith("| ")
    ]
    assert order[1:] == ["§4.2", "§4.10.1", "Ch. 4", "Fig. 4.1", "none cited"]
    assert "| [D-038](#d-038) | Gap | #36 |" in ed.render(rows)


def test_the_repository_view_is_current() -> None:
    log = (ROOT / cr.LOG_PATH).read_text()
    assert (ROOT / ed.VIEW_PATH).read_text() == ed.render(cr.parse_rows(log))
