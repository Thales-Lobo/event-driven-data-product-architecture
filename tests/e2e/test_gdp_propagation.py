"""A source change reaches the GDP indicator through all three planes (#16, #37).

The tests write only to the ingestion plane and read only from the catalog; the
orchestrator is never called, so the recomputation they observe can only have travelled
through Kafka. Expected values are Eq. 4.1 (0.4 I + 0.6 S).

The first test's change is a *revised* 2026-01 industrial figure: a new version of the
same period, the retroactive correction that #63 extends into the full scenario. The
second is ADR 0003's inverted case: a period for which one input has no reading gets no
GDP at all, rather than one mixing months.

Every assertion is relative to the versions the ingestions returned, never to absolute
version numbers, so the tests also hold on a stack that already has history. They wait for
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
JAN, FEB = "2026-01", "2026-02"
GDP = "/data-products/monthly_gdp"
GDP_JAN = f"{GDP}/periods/{JAN}"  # the current January value: its latest revision

Key = tuple[
    str, str, int
]  # (base_data_id, reference_period, version): one Base Data version
Pins = dict[str, tuple[str, int]]


def _ingest(ingestion: httpx.Client, connector: str) -> Key:
    response = ingestion.post(f"/ingest/{connector}")
    assert response.status_code == 202, response.text
    event = response.json()
    return event["base_data_id"], event["reference_period"], event["version"]


def _get(catalog: httpx.Client, path: str) -> Any:
    response = catalog.get(path)
    if response.status_code == 404:
        return None
    response.raise_for_status()
    return response.json()


def _pinned(*versions: Key) -> Pins:
    return {base_data_id: (period, version) for base_data_id, period, version in versions}


def _pins(product: dict[str, Any]) -> Pins:
    """The upstream version each input was pinned at."""
    return _pinned(
        *(
            (e["base_data_id"], e["reference_period"], e["version"])
            for e in product["composition_lineage"]
        )
    )


def _january_pinned_at(catalog: httpx.Client, pins: Pins) -> dict[str, Any]:
    product: dict[str, Any] = eventually(
        lambda: _get(catalog, GDP_JAN),
        lambda latest: latest is not None and _pins(latest) == pins,
        what=f"January GDP pinned at {pins}",
    )
    return product


def _caused_by(catalog: httpx.Client, trigger: Key) -> list[dict[str, Any]]:
    """GDP versions whose recalculation that Base Data event started (prov:wasStartedBy).

    An event for period P only recomputes P, so the trigger's period is the product's.
    """
    return [
        row
        for row in _get(catalog, f"{GDP}/history") or []
        if (row["triggered_by"], row["reference_period"], row["triggered_by_version"])
        == trigger
    ]


def _first_caused_by(catalog: httpx.Client, trigger: Key) -> list[dict[str, Any]]:
    caused: list[dict[str, Any]] = eventually(
        lambda: _caused_by(catalog, trigger),
        bool,
        what=f"a GDP version started by {trigger}",
    )
    return caused


def test_a_revised_reading_recomputes_gdp_pinned_to_the_revision(
    ingestion: httpx.Client, catalog: httpx.Client
) -> None:
    industrial = _ingest(ingestion, "csv_industrial")
    services = _ingest(ingestion, "txt_services")
    assert (industrial[:2], services[:2]) == ((I, JAN), (S, JAN))

    first = _january_pinned_at(catalog, _pinned(industrial, services))
    assert first["value"] == pytest.approx(249.48)  # 0.4 x 112.5 + 0.6 x 340.8

    revision = _ingest(ingestion, "api_industrial_revision")
    assert revision[:2] == (I, JAN)  # same series, same period: a revision
    assert revision[2] > industrial[2]

    second = _january_pinned_at(catalog, _pinned(revision, services))
    assert second["value"] == pytest.approx(249.68)  # 0.4 x 113.0 + 0.6 x 340.8
    assert (second["reference_period"], first["reference_period"]) == (JAN, JAN)
    assert second["version"] > first["version"]

    # Provenance: the revision's own event caused exactly one recomputation, pinned to the
    # version it announced. Waited for, not read once: the services event may already have
    # recomputed GDP with the revision before the revision's own event was consumed.
    caused = _first_caused_by(catalog, revision)
    assert [_pins(row) for row in caused] == [_pinned(revision, services)]

    # Immutability: the superseded version is still served, unchanged.
    assert _get(catalog, f"{GDP_JAN}/versions/{first['version']}") == first


def test_a_period_missing_an_input_gets_no_gdp(
    ingestion: httpx.Client, catalog: httpx.Client
) -> None:
    # No connector reads February services. If one ever does, a February GDP is
    # legitimate and this scenario has to move to a period that still lacks one.
    services_history = _get(catalog, f"/base-data/{S}/versions") or []
    assert FEB not in {row["reference_period"] for row in services_history}

    services = _ingest(ingestion, "txt_services")
    february = _ingest(ingestion, "api_industrial")
    assert february[:2] == (I, FEB)

    # A barrier instead of a sleep: the January revision has the February reading's key,
    # so it is on the same partition, and the orchestrator consumes a partition in order.
    # Once the revision's own recomputation is visible, February's event has been handled.
    barrier = _ingest(ingestion, "api_industrial_revision")
    assert barrier[:2] == (I, JAN)
    [january] = _first_caused_by(catalog, barrier)
    assert _pins(january) == _pinned(barrier, services)

    # Under latest-wins, February industrial production with January services would
    # have been published as a GDP value (D-010). Per period, there is none.
    history = _get(catalog, f"{GDP}/history")
    assert [row for row in history if row["reference_period"] == FEB] == []
    assert _get(catalog, f"{GDP}/periods/{FEB}") is None
