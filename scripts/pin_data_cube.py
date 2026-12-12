#!/usr/bin/env python3
"""Pin what the Data Cube checks read: the Recommendation's queries and SDMX-RDF (#27).

``tests/unit/test_datacube.py`` runs the W3C RDF Data Cube Recommendation's own integrity
constraints over the platform's cube (ADR 0009), without network access, against what
this script writes to ``tests/unit/data_cube/``:

- ``constraints.json``: the prefix bindings the constraints assume, the two phases of
  the normalization algorithm (section 10.1), and the SPARQL ASK queries of IC-1 to
  IC-19 (section 11.1), copied verbatim from the Recommendation, with its URL and the
  SHA-256 of what was read. IC-0 is not a query (datatype consistency), and IC-20 and
  IC-21 are templates for hierarchical code lists, which the cube does not use.
- ``sdmx-dimension.ttl`` and ``sdmx-measure.ttl``: the SDMX-RDF vocabularies the cube's
  terms come from, as their namespaces resolve. IC-4 needs them: a dimension's range
  is stated by its vocabulary, not by the cube.

Rerun it to re-pin and review the diff.

    uv run python scripts/pin_data_cube.py
"""

from __future__ import annotations

import hashlib
import html
import json
import re
import sys
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "tests" / "unit" / "data_cube"

RECOMMENDATION = "https://www.w3.org/TR/2014/REC-vocab-data-cube-20140116/"
#: Where each namespace resolves (purl.org, then its maintainer's repository).
VOCABULARIES = {
    "sdmx-dimension": "http://purl.org/linked-data/sdmx/2009/dimension",
    "sdmx-measure": "http://purl.org/linked-data/sdmx/2009/measure",
}
CONSTRAINTS = [f"IC-{n}" for n in range(1, 20)]

_PRE = re.compile(r"<pre[^>]*>(.*?)</pre>", re.DOTALL)
_HEADING = re.compile(r'<h3 id="ic-(\d+)">')


def _fetch(url: str) -> bytes:
    request = urllib.request.Request(
        url, headers={"User-Agent": "pin-data-cube", "Accept": "text/turtle"}
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        body: bytes = response.read()
    return body


def _blocks(fragment: str) -> list[str]:
    """The text of each ``<pre>`` block, as a reader of the page sees it."""
    return [
        html.unescape(re.sub(r"<[^>]+>", "", block)).strip()
        for block in _PRE.findall(fragment)
    ]


def _between(page: str, start: str, end: str) -> str:
    return page[page.index(start) : page.index(end)]


def extract(page: str) -> dict[str, object]:
    """The prefixes, the normalization phases, and each constraint's ASK queries."""
    prefixes = _blocks(_between(page, 'id="h3_wf-rules"', '<h3 id="ic-0">'))
    normalization = _blocks(_between(page, 'id="normalize-algorithm"', 'id="h2_wf"'))
    headings = list(_HEADING.finditer(page))
    constraints: dict[str, list[str]] = {}
    for i, heading in enumerate(headings):
        end = headings[i + 1].start() if i + 1 < len(headings) else len(page)
        name = f"IC-{heading.group(1)}"
        if name in CONSTRAINTS:
            text = "\n\n".join(_blocks(page[heading.end() : end]))
            # IC-19 gives two queries in one block, one per kind of code list.
            constraints[name] = [q.strip() for q in re.split(r"\n\s*\n(?=ASK)", text)]
    if len(prefixes) != 1 or len(normalization) != 2 or list(constraints) != CONSTRAINTS:
        raise SystemExit("the Recommendation's layout changed: review the extraction")
    return {
        "prefixes": prefixes[0],
        "normalization": normalization,
        "constraints": constraints,
    }


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    today = datetime.now(UTC).date().isoformat()
    body = _fetch(RECOMMENDATION)
    pinned = {
        "source": RECOMMENDATION,
        "sha256": hashlib.sha256(body).hexdigest(),
        "pinned": f"{today} by scripts/pin_data_cube.py; do not edit by hand",
        **extract(body.decode("utf-8")),
    }
    text = json.dumps(pinned, indent=2, ensure_ascii=False) + "\n"
    (OUT / "constraints.json").write_text(text, encoding="utf-8")
    for prefix, url in VOCABULARIES.items():
        vocabulary = _fetch(url)
        header = (
            f"# Source: {url}\n# SHA-256: {hashlib.sha256(vocabulary).hexdigest()}\n"
            f"# Pinned: {today} by scripts/pin_data_cube.py; do not edit by hand.\n"
        )
        # One final newline, as the repository's hooks require of every text file.
        text = header + vocabulary.decode("utf-8").rstrip() + "\n"
        (OUT / f"{prefix}.ttl").write_text(text, encoding="utf-8")
    print(f"pinned IC-1 to IC-19 and {len(VOCABULARIES)} vocabularies in {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
