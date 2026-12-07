"""A source change reaches the GDP indicator through all three planes (#16).

The test writes only to the ingestion plane and reads only from the catalog; the
orchestrator is never called, so the recomputation it observes can only have travelled
through Kafka. Expected values are Eq. 4.1 (0.4 I + 0.6 S).

Every reading is for 2026-01, and the change is a *revised* 2026-01 industrial figure: a
new version of the same period. That makes the scenario mean the same thing under today's
latest-wins recalculation and under per-period products (ADR 0003, #37), so the
assertions survive that change; #63 extends this test into the full retroactive-correction
scenario.

Every assertion is relative to the versions the ingestions returned, never to absolute
version numbers, so the test also holds on a stack that already has history. It waits for
what the platform converges to rather than for a particular event order: the two series
are keyed differently, so their events may be consumed in either order.
"""

from __future__ import annotations

from typing import Any

import httpx
import pytest

from .conftest import eventually

I = "base_industrial_production"  # noqa: E741 - the qualification's symbol
S = "base_services_revenue"
# The catalog addresses a product without a period today; under ADR 0003 (#37) these paths
# gain the period segment, and they are the only part of this test that changes.
GDP = "/data-products/monthly_gdp"

Pins = dict[str, int]


def _ingest(ingestion: httpx.Client, connector: str) -> tuple[str, int]:
    response = ingestion.post(f"/ingest/{connector}")
    assert response.status_code == 202, response.text
    event = response.json()
    return event["base_data_id"], event["version"]


def _get(catalog: httpx.Client, path: str) -> Any:
    response = catalog.get(path)
    if response.status_code == 404:
        return None
    response.raise_for_status()
    return response.json()


def _pins(product: dict[str, Any]) -> Pins:
    """The upstream version each input was pinned at."""
    return {e["base_data_id"]: e["version"] for e in product["composition_lineage"]}


def _latest_pinned_at(catalog: httpx.Client, pins: Pins) -> dict[str, Any]:
    product: dict[str, Any] = eventually(
        lambda: _get(catalog, GDP),
        lambda latest: latest is not None and _pins(latest) == pins,
        what=f"GDP pinned at {pins}",
    )
    return product


def test_a_revised_reading_recomputes_gdp_pinned_to_the_revision(
    ingestion: httpx.Client, catalog: httpx.Client
) -> None:
    industrial = _ingest(ingestion, "csv_industrial")
    services = _ingest(ingestion, "txt_services")
    assert (industrial[0], services[0]) == (I, S)

    first = _latest_pinned_at(catalog, dict([industrial, services]))
    assert first["value"] == pytest.approx(249.48)  # 0.4 x 112.5 + 0.6 x 340.8

    revision = _ingest(ingestion, "api_industrial_revision")
    assert revision[0] == I
    assert revision[1] > industrial[1]

    second = _latest_pinned_at(catalog, dict([revision, services]))
    assert second["value"] == pytest.approx(249.68)  # 0.4 x 113.0 + 0.6 x 340.8
    assert second["version"] > first["version"]

    # Provenance: the revision's own event caused exactly one recomputation, pinned to the
    # version it announced (prov:wasStartedBy in the catalog's PROV projection).
    history = _get(catalog, f"{GDP}/history")
    candidates = [row["version"] for row in history if _pins(row) == _pins(second)]
    triggers = [
        (metadata["triggered_by"], metadata["triggered_by_version"])
        for metadata in (
            _get(catalog, f"{GDP}/versions/{version}")["metadata"]
            for version in candidates
        )
    ]
    assert triggers.count(revision) == 1

    # Immutability: the superseded version is still served, unchanged.
    assert _get(catalog, f"{GDP}/versions/{first['version']}") == first
