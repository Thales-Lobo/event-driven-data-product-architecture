"""§5.3's retroactive correction, end to end through all three planes (#16, #37, #63).

The test writes only to the ingestion plane and reads only the catalog and the
orchestrator's metrics. It never calls the orchestrator, so every recomputation it
observes can only have travelled through Kafka. Expected values are Eq. 4.1
(0.4 I + 0.6 S).

The scenario is the qualification's evaluation case (§5.3; §4.4.2) under ADR 0003, in
order. January's two inputs give January a GDP. February industrial production, with no
February services, gives February none: the skip is counted, and January is left alone.
A revised January industrial figure then gives January a new GDP version with no manual
step, and its lineage differs from the previous version's in exactly the revised input.

Every assertion is relative to the versions the ingestions returned and to differences in
the metrics, never to absolute version numbers or counts, so the test also holds on a
stack that already has history.
"""

from __future__ import annotations

from typing import Any

import httpx
import pytest
from prometheus_client.parser import text_string_to_metric_families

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


def _lineage_diff(old: dict[str, Any], new: dict[str, Any]) -> dict[str, tuple[Any, Any]]:
    """The whole lineage entries that differ between two versions, by Base Data id."""
    before = {e["base_data_id"]: e for e in old["composition_lineage"]}
    after = {e["base_data_id"]: e for e in new["composition_lineage"]}
    return {
        base_data_id: (before.get(base_data_id), after.get(base_data_id))
        for base_data_id in before.keys() | after.keys()
        if before.get(base_data_id) != after.get(base_data_id)
    }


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


def _metric(control_plane: httpx.Client, sample: str, **labels: str) -> float:
    """One sample of the orchestrator's metrics; 0 until its first observation."""
    response = control_plane.get("/metrics")
    response.raise_for_status()
    for family in text_string_to_metric_families(response.text):
        for observed in family.samples:
            if observed.name == sample and labels.items() <= observed.labels.items():
                return observed.value
    return 0.0


def _handled(control_plane: httpx.Client, base_data_id: str) -> float:
    """Events of this Base Data the orchestrator has finished, recomputed or skipped.

    It observes one recalculation duration per event, after committing what the event
    produced, if anything.
    """
    return _metric(
        control_plane,
        "datamesh_recalculation_duration_seconds_count",
        base_data_id=base_data_id,
    )


def _await_handled(control_plane: httpx.Client, base_data_id: str, count: float) -> None:
    eventually(
        lambda: _handled(control_plane, base_data_id),
        lambda handled: handled >= count,
        what=f"{count:g} {base_data_id} events handled",
    )


def _skipped(control_plane: httpx.Client) -> float:
    return _metric(
        control_plane,
        "datamesh_recalculations_skipped_total",
        product_id="monthly_gdp",
        reason="incomplete_dependencies",
    )


def test_a_retroactive_correction_yields_a_new_version_of_its_period(
    ingestion: httpx.Client, catalog: httpx.Client, control_plane: httpx.Client
) -> None:
    # No connector reads February services. If one ever does, a February GDP is
    # legitimate and step 2 has to move to a period that still lacks one.
    services_history = _get(catalog, f"/base-data/{S}/versions") or []
    assert FEB not in {row["reference_period"] for row in services_history}
    industrial_handled = _handled(control_plane, I)

    # 1. January's inputs: GDP for January.
    industrial = _ingest(ingestion, "csv_industrial")
    services = _ingest(ingestion, "txt_services")
    assert (industrial[:2], services[:2]) == ((I, JAN), (S, JAN))
    # The two series are keyed, hence partitioned, apart, so their events may be handled
    # in either order. Settle both before going on, or one could still recompute January
    # after the revision below and pin it. The services event always computes (industrial
    # was committed first); the industrial event may have been skipped, so it is counted.
    _first_caused_by(catalog, services)
    _await_handled(control_plane, I, industrial_handled + 1)
    first = _get(catalog, GDP_JAN)
    assert _pins(first) == _pinned(industrial, services)
    assert first["value"] == pytest.approx(249.48)  # 0.4 x 112.5 + 0.6 x 340.8

    # 2. February industrial production with no February services: no GDP for February.
    # Under latest-wins it would have been published mixed with January services (D-010).
    skipped = _skipped(control_plane)
    february = _ingest(ingestion, "api_industrial")
    assert february[:2] == (I, FEB)
    # An absence, proven once the event is handled rather than after a sleep: the
    # orchestrator handles one Base Data's events in order, as they share a partition.
    _await_handled(control_plane, I, industrial_handled + 2)
    assert _skipped(control_plane) == skipped + 1
    assert _get(catalog, f"{GDP}/periods/{FEB}") is None
    assert _get(catalog, GDP_JAN) == first  # January is left alone

    # 3. A revised January industrial figure: same series, same period.
    revision = _ingest(ingestion, "api_industrial_revision")
    assert revision[:2] == (I, JAN)
    assert revision[2] > industrial[2]

    # January gets its next revision with no manual step, caused by the revision's event.
    [caused] = _first_caused_by(catalog, revision)
    second = _get(catalog, GDP_JAN)
    assert (second["reference_period"], second["version"]) == (JAN, first["version"] + 1)
    assert (caused["reference_period"], caused["version"]) == (JAN, second["version"])
    assert second["value"] == pytest.approx(249.68)  # 0.4 x 113.0 + 0.6 x 340.8
    assert _pins(second) == _pinned(revision, services)
    trigger = (
        second["metadata"]["triggered_by"],
        second["metadata"]["triggered_by_version"],
    )
    assert trigger == (I, revision[2])

    # The lineage alone names the revision: the two versions' lineage differs in exactly
    # the industrial entry, which moved from the first reading to the revised one. The
    # services entry is identical, its timestamp_used included.
    diff = _lineage_diff(first, second)
    assert list(diff) == [I]
    before, after = diff[I]
    assert (before["reference_period"], before["version"]) == industrial[1:]
    assert (after["reference_period"], after["version"]) == revision[1:]

    # Immutability: the superseded version is still served, unchanged.
    assert _get(catalog, f"{GDP_JAN}/versions/{first['version']}") == first
    # And the correction of January gave February nothing either.
    assert [
        row for row in _get(catalog, f"{GDP}/history") if row["reference_period"] == FEB
    ] == []
