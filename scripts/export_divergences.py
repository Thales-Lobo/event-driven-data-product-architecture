#!/usr/bin/env python3
"""Write the divergence log in force (ADR 0008, decision 8).

``docs/DIVERGENCE_LOG.md`` is append-only, so a row that a later one supersedes stays as
written, and what holds now has to be read across a chain (D-010, D-021, D-022). This
writes ``docs/DIVERGENCES_IN_FORCE.md`` from the log:

- the rows in force, with what later rows superseded or corrected in each;
- the gaps still open;
- the rows superseded whole;
- an index by qualification section.

``--check`` fails when the file is stale, so the view never drifts from the log.

From D-038 on, a row marks a supersession as ``**Supersedes D-0NN**`` or ``**Supersedes
part of D-0NN**: the part``, which ``check_record.py`` enforces. Rows up to D-037 state
theirs in prose; they never change, so their relations are read once, from ``LEGACY``.
Stdlib only.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from check_record import LOG_PATH, Row, parse_rows

VIEW_PATH = "docs/DIVERGENCES_IN_FORCE.md"
WHOLE, PART, CORRECTS, CLOSES = "whole", "part", "corrects", "closes"
MARKER = re.compile(r"\*\*Supersedes (part of )?(D-\d{3})\*\*:?\s*([^.]*)")
KIND = re.compile(r"^\*\*([^*]+?)\.?\*\*")
SECTION = re.compile(
    r"§\s?\d+(?:\.\d+)*|Fig\. ?\d+(?:\.\d+)*|Listing ?\d+\.\d+|Table ?\d+(?:\.\d+)*"
    r"|Eq\. ?\d+(?:\.\d+)*|Ch\. ?\d+|Phase \d+"
)
LISTINGS = re.compile(r"Listings (\d+\.\d+)[\u2013-](\d+\.\d+)")
ISSUE = re.compile(r"#\d+")


@dataclass(frozen=True)
class Relation:
    earlier: str
    later: str
    kind: str  # WHOLE, PART, CORRECTS, or CLOSES (the row's gap)
    what: str = ""


# Rows up to D-037 state their relations in prose. Read once, from each later row's own
# words, and reviewed in #169; those rows never change, so this table changes only to
# correct a misreading of them. #173 found three: D-026 concretizes D-008's open
# question; D-033's "no forward compatibility" is ADR 0004's name for D-026's
# compatibility sentence, a phrase D-026 never uses; and D-001 says "consumes only".
LEGACY: tuple[Relation, ...] = (
    Relation(
        "D-001",
        "D-025",
        CORRECTS,
        '"consumes only": the orchestrator also publishes `data_product.recalculated`',
    ),
    Relation("D-008", "D-026", PART, '"No exported JSON Schema and no registry yet"'),
    Relation("D-010", "D-021", WHOLE),
    Relation(
        "D-012",
        "D-024",
        CORRECTS,
        "two views did not hold its claim, `v_lineage_edges` "
        "and `v_control_plane_timeline`",
    ),
    Relation(
        "D-016",
        "D-020",
        PART,
        "the first defect, a failed message skipped when a later one commits (#13)",
    ),
    Relation(
        "D-013",
        "D-027",
        CLOSES,
        "the Silva et al. extension, recorded as not implemented, is implemented",
    ),
    Relation("D-018", "D-022", WHOLE),
    Relation(
        "D-021",
        "D-022",
        PART,
        "the interim product numbering, versions counted across periods",
    ),
    Relation(
        "D-026",
        "D-033",
        PART,
        '"Evolution is backward compatible within a major version (only optional '
        'properties are added)", and the premise that one image runs every consumer',
    ),
    Relation(
        "D-027",
        "D-037",
        PART,
        "what the descriptors are: a DCAT 3 profile, not a "
        "Dublin Core extension or application profile",
    ),
    Relation("D-030", "D-034", PART, "the CloudEvents `type` prefix `org.w3id.edp`"),
    Relation(
        "D-032",
        "D-036",
        PART,
        '"each set member except `on_demand` is a concept of the '
        'EU Frequency authority table"',
    ),
)
LEGACY_LAST = 37
VERBS = {PART: "Superseded in part by", CORRECTS: "Corrected by", CLOSES: "Gap closed by"}

HEADER = """\
# Divergences in force

<!-- Generated from DIVERGENCE_LOG.md by scripts/export_divergences.py. Do not edit:
the record job fails when this file differs from what the script writes. -->

**Question:** what holds now, once later rows have superseded or corrected earlier
ones? **Reader:** the author writing a section of the dissertation, who needs the
current state without reading a chain.

[`DIVERGENCE_LOG.md`](DIVERGENCE_LOG.md) is the record, and it is append-only; this is
a view of it ([ADR 0008](adr/0008-the-record-changes-only-forward.md), decision 8).
Of its {rows} rows, {in_force} are in force and {whole} are superseded whole. A row in
force may still have a part superseded or corrected by a later row, or its gap closed,
and its entry says which. Each row's research question and dissertation section are
in [`THESIS_MAP.md`](THESIS_MAP.md).

"""


def _number(row_id: str) -> int:
    return int(row_id[2:])


def relations(rows: list[Row]) -> list[Relation]:
    """The legacy table, plus the markers of every row after it."""
    found = list(LEGACY)
    for row in rows:
        if _number(row.id) <= LEGACY_LAST:
            continue
        for part, earlier, what in MARKER.findall(row.cells[4]):
            found.append(Relation(earlier, row.id, PART if part else WHOLE, what.strip()))
    return found


def kind(row: Row) -> str:
    match = KIND.match(row.cells[4])
    return match.group(1) if match else ""


def sections(text: str) -> list[str]:
    """The qualification's sections a cell cites, in order, each once."""
    text = LISTINGS.sub(lambda m: f"Listing {m.group(1)} Listing {m.group(2)}", text)
    seen: dict[str, None] = {}
    for found in SECTION.findall(text):
        seen.setdefault(re.sub(r"\s+", " ", found).replace("§ ", "§"), None)
    return list(seen)


def _section_key(section: str) -> tuple[int, list[int], str]:
    order = ("§", "Ch.", "Fig.", "Listing", "Table", "Eq.", "Phase")
    prefix = next(i for i, p in enumerate(order) if section.startswith(p))
    return prefix, [int(n) for n in re.findall(r"\d+", section)], section


def _cell(text: str) -> str:
    return text.replace("\n", " ").strip()


def render(rows: list[Row]) -> str:
    ids = {row.id for row in rows}
    found = [r for r in relations(rows) if r.earlier in ids and r.later in ids]
    whole = {r.earlier: r.later for r in found if r.kind == WHOLE}
    in_force = [row for row in rows if row.id not in whole]
    anchored = {row.id for row in in_force}

    def link(row_id: str) -> str:
        return f"[{row_id}](#{row_id.lower()})" if row_id in anchored else row_id

    lines = [
        *HEADER.format(
            rows=len(rows), in_force=len(in_force), whole=len(whole)
        ).splitlines(),
        "## By qualification section",
        "",
        "| Section | Rows in force |",
        "|---|---|",
    ]
    index: dict[str, list[str]] = {}
    for row in in_force:
        for section in sections(row.cells[3]) or ["none cited"]:
            index.setdefault(section, []).append(row.id)
    keyed = sorted((s for s in index if s != "none cited"), key=_section_key)
    for section in [*keyed, *(["none cited"] if "none cited" in index else [])]:
        lines.append(f"| {section} | {', '.join(link(i) for i in index[section])} |")

    closed = {r.earlier for r in found if r.kind == CLOSES}
    lines += ["", "## Open gaps", "", "| Row | Kind | Tracked in |", "|---|---|---|"]
    for row in in_force:
        if "Gap" in kind(row) and row.id not in closed:
            issues = list(dict.fromkeys(ISSUE.findall(" ".join(row.cells[4:]))))
            lines.append(f"| {link(row.id)} | {kind(row)} | {', '.join(issues) or '—'} |")

    lines += ["", "## Rows in force"]
    for row in in_force:
        later = [r for r in found if r.earlier == row.id and r.kind != WHOLE]
        mention = re.compile(rf"\b{row.id}\b")
        cited_by = [
            other.id
            for other in rows
            if _number(other.id) > _number(row.id)
            and mention.search(other.cells[4])
            and other.id not in {r.later for r in later}
        ]
        lines += ["", f"### {row.id}", "", "| | |", "|---|---|"]
        lines.append(f"| Qualification | {_cell(row.cells[3])} |")
        lines.append(f"| What holds | {_cell(row.cells[4])} |")
        for relation in later:
            verb = VERBS[relation.kind]
            what = f": {relation.what}" if relation.what else ""
            lines.append(f"| {verb} | {link(relation.later)}{what} |")
        if cited_by:
            lines.append(
                f"| Cited by later rows | {', '.join(link(i) for i in cited_by)} |"
            )
        lines.append(f"| Impact | {_cell(row.cells[6])} |")
        lines.append(f"| Logged | {row.cells[1]}, {_cell(row.cells[2])} |")

    lines += ["", "## Superseded whole", "", "| Row | By |", "|---|---|"]
    for row in rows:
        if row.id in whole:
            lines.append(f"| {row.id} | {link(whole[row.id])} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="fail if the view is stale")
    args = parser.parse_args(argv)
    root = Path(__file__).resolve().parents[1]
    view = render(parse_rows((root / LOG_PATH).read_text(encoding="utf-8")))
    target = root / VIEW_PATH
    if args.check:
        current = target.read_text(encoding="utf-8") if target.exists() else ""
        if current != view:
            print(f"{VIEW_PATH} is stale: run scripts/export_divergences.py")
            return 1
        print(f"{VIEW_PATH} is current")
        return 0
    target.write_text(view, encoding="utf-8")
    print(f"wrote {VIEW_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
