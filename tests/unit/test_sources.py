"""The connector registry: the canned readings the demo and the e2e scenario rely on."""

from __future__ import annotations

from datamesh.adapters.sources.registry import build_registry


def test_every_connector_is_registered_under_its_own_name() -> None:
    registry = build_registry()

    assert {key: connector.name for key, connector in registry.items()} == {
        "csv_industrial": "csv_industrial",
        "txt_services": "txt_services",
        "api_industrial": "api_industrial",
        "api_industrial_revision": "api_industrial_revision",
    }


def test_the_revision_is_a_new_reading_for_the_csv_period() -> None:
    registry = build_registry()
    original = registry["csv_industrial"].read()
    revision = registry["api_industrial_revision"].read()

    # Same series and period, another value: a retroactive correction (ADR 0003), which
    # the e2e scenario relies on to hold under per-period products as well (#16, #63).
    assert (revision.base_data_id, revision.reference_period) == (
        original.base_data_id,
        original.reference_period,
    )
    assert revision.value != original.value
    assert revision.raw_data_pointer.endswith(f"/{revision.reference_period}")


def test_the_live_api_reading_points_at_its_own_period() -> None:
    reading = build_registry()["api_industrial"].read()

    assert (reading.reference_period, reading.value) == ("2026-02", 121.7)
    assert reading.raw_data_pointer == "https://mock-api.local/fiesp/industrial/2026-02"
