"""§5.3's retroactive correction, end to end through all three planes (#16, #37, #63).

The test writes only to the ingestion plane, and reads the catalog, the orchestrator's
metrics and the control plane's announcements. It never calls the orchestrator, so every
recomputation it observes can only have travelled through Kafka. Expected values are
Eq. 4.1 (0.4 I + 0.6 S).

The scenario is the qualification's evaluation case (§5.3; §4.4.2) under ADR 0003, in
order. January's two inputs give January a GDP (services first, for the reason step 1
gives). February industrial production, with no February services, gives February none:
the skip is counted, and January is left alone. A revised January industrial figure then
gives January a new GDP version with no manual step, and its lineage differs from the
previous version's in exactly the revised input.

Every assertion is relative to the versions the ingestions returned and to differences in
the metrics, never to absolute version numbers or counts, so the test also holds on a
stack that already has history.

Every wait is for an announcement (``data_product.recalculated``). A skip announces
nothing, so it is proven by the next announcement on its partition: one Base Data's
events share a key, hence a partition, and the orchestrator handles them in order.
"""

from __future__ import annotations

from typing import Any

import httpx
import pytest
from prometheus_client.parser import text_string_to_metric_families

from .conftest import Announcements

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


def _announced_caused_by(
    announcements: Announcements, catalog: httpx.Client, trigger: Key
) -> dict[str, Any]:
    """The GDP version the trigger's event caused, once the control plane announces it.

    The event is thin: it names the version, and the catalog says what started it.
    """

    def caused(data: dict[str, Any]) -> bool:
        if (data["product_id"], data["reference_period"]) != ("monthly_gdp", trigger[1]):
            return False
        version = _get(catalog, f"{GDP}/periods/{trigger[1]}/versions/{data['version']}")
        metadata = version["metadata"]
        return (metadata["triggered_by"], metadata["triggered_by_version"]) == (
            trigger[0],
            trigger[2],
        )

    data = announcements.first(caused, what=f"a GDP version started by {trigger}")
    version: dict[str, Any] = _get(
        catalog, f"{GDP}/periods/{trigger[1]}/versions/{data['version']}"
    )
    return version


def _metric(control_plane: httpx.Client, sample: str, **labels: str) -> float:
    """One sample of the orchestrator's metrics; 0 until its first observation."""
    response = control_plane.get("/metrics")
    response.raise_for_status()
    for family in text_string_to_metric_families(response.text):
        for observed in family.samples:
            if observed.name == sample and labels.items() <= observed.labels.items():
                return observed.value
    return 0.0


def _skipped(control_plane: httpx.Client) -> float:
    return _metric(
        control_plane,
        "datamesh_recalculations_skipped_total",
        product_id="monthly_gdp",
        reason="incomplete_dependencies",
    )


def test_a_retroactive_correction_yields_a_new_version_of_its_period(
    ingestion: httpx.Client,
    catalog: httpx.Client,
    control_plane: httpx.Client,
    announcements: Announcements,
) -> None:
    # No connector reads February services. If one ever does, a February GDP is
    # legitimate and step 2 has to move to a period that still lacks one.
    services_history = _get(catalog, f"/base-data/{S}/versions") or []
    assert FEB not in {row["reference_period"] for row in services_history}

    # 1. January's inputs: GDP for January. Services first, so the industrial event always
    # computes: its announcement then proves every earlier industrial event handled (one
    # key, one partition, in order), and step 2 starts from a settled partition. The
    # services event may still compute or be skipped later; whatever it starts is its own.
    services = _ingest(ingestion, "txt_services")
    industrial = _ingest(ingestion, "csv_industrial")
    assert (industrial[:2], services[:2]) == ((I, JAN), (S, JAN))
    first = _announced_caused_by(announcements, catalog, industrial)
    assert _pins(first) == _pinned(industrial, services)
    assert first["value"] == pytest.approx(249.48)  # 0.4 x 112.5 + 0.6 x 340.8

    # 2. February industrial production with no February services: no GDP for February.
    # Under latest-wins it would have been published mixed with January services (D-010).
    # The orchestrator has announced a recalculation, so it serves its metrics.
    skipped = _skipped(control_plane)
    february = _ingest(ingestion, "api_industrial")
    assert february[:2] == (I, FEB)

    # 3. A revised January industrial figure: same series, same period.
    revision = _ingest(ingestion, "api_industrial_revision")
    assert revision[:2] == (I, JAN)
    assert revision[2] > industrial[2]

    # January gets its next revision with no manual step, caused by the revision's event.
    second = _announced_caused_by(announcements, catalog, revision)
    assert second["value"] == pytest.approx(249.68)  # 0.4 x 113.0 + 0.6 x 340.8
    assert _pins(second) == _pinned(revision, services)
    assert _get(catalog, GDP_JAN) == second  # the current January value

    # Step 2's absence, proven now: the revision's event shares February's partition and
    # was handled after it. February has no GDP, and its event recomputed nothing else:
    # every January version between the two announced ones was started by services,
    # never by industrial production, whose only event in between is February's.
    assert _get(catalog, f"{GDP}/periods/{FEB}") is None
    between = [
        row["triggered_by"]
        for row in _get(catalog, f"{GDP}/history")
        if row["reference_period"] == JAN
        and first["version"] < row["version"] < second["version"]
    ]
    assert set(between) <= {S}
    # At least February's skip is counted. Not exactly one: the services event may still
    # have been in flight when the count was read, and skipped since.
    assert _skipped(control_plane) >= skipped + 1

    # The lineage alone names the revision: the two versions' lineage differs in exactly
    # the industrial entry, which moved from the first reading to the revised one. The
    # services entry is identical, its timestamp_used included.
    diff = _lineage_diff(first, second)
    assert list(diff) == [I]
    before, after = diff[I]
    assert (before["reference_period"], before["version"]) == industrial[1:]
    assert (after["reference_period"], after["version"]) == revision[1:]
    trigger = (
        second["metadata"]["triggered_by"],
        second["metadata"]["triggered_by_version"],
    )
    assert trigger == (I, revision[2])

    # Immutability: the superseded version is still served, unchanged.
    assert _get(catalog, f"{GDP_JAN}/versions/{first['version']}") == first
    # And the correction of January gave February nothing either.
    assert [
        row for row in _get(catalog, f"{GDP}/history") if row["reference_period"] == FEB
    ] == []
