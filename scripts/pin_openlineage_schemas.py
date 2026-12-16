#!/usr/bin/env python3
"""Pin the OpenLineage JSON Schemas the projection's events name (#124).

``tests/unit/test_openlineage.py`` validates every event, and every facet, against the
schema its ``schemaURL`` or ``_schemaURL`` points to, offline, against these copies. The
URLs are not listed by hand: the script builds one event of each kind with the projection
itself, collects every schema URL in them, and fetches each, then every schema those
reference, into ``tests/unit/openlineage_schemas/`` (the path after the spec's base URL).
``PINNED.txt`` records each URL with the SHA-256 of what was read.

The platform's own facets are not fetched: their schemas are in this repository
(``docs/schemas/openlineage/``), and only the spec schemas they reference are pinned.

    uv run python scripts/pin_openlineage_schemas.py
"""

from __future__ import annotations

import hashlib
import json
import sys
import urllib.request
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from datamesh.adapters.standards import openlineage
from datamesh.domain.metadata import CompositionLineageEntry

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "tests" / "unit" / "openlineage_schemas"
OWN = ROOT / "docs" / "schemas" / "openlineage"
SPEC = "https://openlineage.io/spec/"


def _events() -> list[dict[str, Any]]:
    """One event of each kind and type the projection builds."""
    at = datetime(2026, 1, 1, tzinfo=UTC)
    lineage = [
        CompositionLineageEntry(
            base_data_id="x",
            reference_period="2026-01",
            version=1,
            timestamp_used=at,
            applicable_laws=["not_applicable"],
        )
    ]
    events = []
    for event_type in ("START", "COMPLETE"):
        common: dict[str, Any] = {
            "event_type": event_type,
            "base": "http://catalog",
            "namespace": "datamesh",
            "version": 1,
            "value": 1.0,
            "reference_period": "2026-01",
            "owner_domain": "d",
            "description": "d",
            "occurred_at": at,
        }
        events.append(
            openlineage.base_data_run_event(**common, base_data_id="x", source_system="s")
        )
        events.append(
            openlineage.product_run_event(
                **common,
                product_id="p",
                rule_id="r",
                rule_version="v1",
                lineage=lineage,
                triggered_by="x",
            )
        )
    return events


def _urls(node: Any, keys: frozenset[str]) -> Iterator[str]:
    """Every value of one of ``keys`` in a JSON document, without its fragment."""
    if isinstance(node, dict):
        for key, value in node.items():
            if key in keys and isinstance(value, str):
                yield value.split("#")[0]
            else:
                yield from _urls(value, keys)
    elif isinstance(node, list):
        for item in node:
            yield from _urls(item, keys)


def _fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "pin-openlineage"})
    with urllib.request.urlopen(request, timeout=60) as response:
        body: bytes = response.read()
    return body


def main() -> int:
    schema_urls = frozenset({"schemaURL", "_schemaURL"})
    pending = {url for event in _events() for url in _urls(event, schema_urls)}
    for path in sorted(OWN.rglob("*.json")):
        pending |= set(
            _urls(json.loads(path.read_text(encoding="utf-8")), frozenset({"$ref"}))
        )
    pending = {url for url in pending if url.startswith(SPEC)}

    pinned: dict[str, str] = {}
    while pending:
        url = pending.pop()
        body = _fetch(url)
        target = OUT / url.removeprefix(SPEC)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(body)
        pinned[url] = hashlib.sha256(body).hexdigest()
        references = set(_urls(json.loads(body), frozenset({"$ref"})))
        pending |= {u for u in references if u.startswith(SPEC)} - set(pinned)

    today = datetime.now(UTC).date().isoformat()
    lines = [
        f"# Pinned: {today} by scripts/pin_openlineage_schemas.py; do not edit by hand.",
        "# <url> <sha-256 of the bytes read>",
        *(f"{url} {digest}" for url, digest in sorted(pinned.items())),
    ]
    (OUT / "PINNED.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(pinned)} schemas pinned")
    return 0


if __name__ == "__main__":
    sys.exit(main())
