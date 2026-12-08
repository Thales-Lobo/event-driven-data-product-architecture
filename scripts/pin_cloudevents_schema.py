#!/usr/bin/env python3
"""Pin the CloudEvents JSON Schema the control-plane messages are validated against (#24).

``tests/unit/test_cloudevents.py`` validates every message the platform writes, offline,
against the schema the CloudEvents specification publishes for its JSON event format,
at the release the platform implements. The script fetches it into
``tests/unit/cloudevents_schemas/`` and records the URL with the SHA-256 of what was
read in ``PINNED.txt``. Rerun it when the platform moves to another release.

    uv run python scripts/pin_cloudevents_schema.py
"""

from __future__ import annotations

import hashlib
import json
import sys
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

RELEASE = "v1.0.2"
URL = (
    "https://raw.githubusercontent.com/cloudevents/spec/"
    f"{RELEASE}/cloudevents/formats/cloudevents.json"
)
OUT = Path(__file__).resolve().parents[1] / "tests" / "unit" / "cloudevents_schemas"


def _fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "pin-cloudevents"})
    with urllib.request.urlopen(request, timeout=60) as response:
        body: bytes = response.read()
    return body


def main() -> int:
    body = _fetch(URL)
    json.loads(body)  # a schema that does not parse is not pinned
    target = OUT / RELEASE / "cloudevents.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(body)
    today = datetime.now(UTC).date().isoformat()
    lines = [
        f"# Pinned: {today} by scripts/pin_cloudevents_schema.py; do not edit by hand.",
        "# <path> <url> <sha-256 of the bytes read>",
        f"{RELEASE}/cloudevents.json {URL} {hashlib.sha256(body).hexdigest()}",
    ]
    (OUT / "PINNED.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"pinned {URL}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
