#!/usr/bin/env python3
"""Pin the Bitol JSON Schemas the product contracts are validated against (#26).

ADR 0007, decision 4: products are described in ODPS and their ports' contracts in ODCS,
validated offline against pinned copies of Bitol's own schemas, as the OpenLineage events
are (#124). Each schema is read at a fixed commit of its repository, so the bytes cannot
change under the tests, and ``PINNED.txt`` records each URL with the SHA-256 of what was
read.

ODCS keeps dated corrections of a release's schema next to it. The pin is the latest
correction of v3.2.0, ``-20261029``: its name never changes meaning, and it is the schema
Bitol publishes for v3.2.0 today. The file of the release tag is older and differs.

    uv run python scripts/pin_bitol_schemas.py
"""

from __future__ import annotations

import hashlib
import sys
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "tests" / "unit" / "bitol_schemas"
RAW = "https://raw.githubusercontent.com/bitol-io"
#: The file name each schema is stored under, and the URL it is read from.
SCHEMAS = {
    "odcs-json-schema-v3.2.0-20261029.json": (
        f"{RAW}/open-data-contract-standard/d0a71fdc6da6731b0418ed24abd187aaffb99057"
        "/schema/odcs-json-schema-v3.2.0-20261029.json"
    ),
    "odps-json-schema-v1.1.0.json": (
        f"{RAW}/open-data-product-standard/e2e8acc7fe21bb3e743ceb1fbefde0f0c506a13e"
        "/schema/odps-json-schema-v1.1.0.json"
    ),
}


def _fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "pin-bitol"})
    with urllib.request.urlopen(request, timeout=60) as response:
        body: bytes = response.read()
    return body


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    today = datetime.now(UTC).date().isoformat()
    lines = [
        f"# Pinned: {today} by scripts/pin_bitol_schemas.py; do not edit by hand.",
        "# <file> <url> <sha-256 of the bytes read>",
    ]
    for name, url in sorted(SCHEMAS.items()):
        body = _fetch(url)
        (OUT / name).write_bytes(body)
        lines.append(f"{name} {url} {hashlib.sha256(body).hexdigest()}")
    (OUT / "PINNED.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(SCHEMAS)} schemas pinned")
    return 0


if __name__ == "__main__":
    sys.exit(main())
