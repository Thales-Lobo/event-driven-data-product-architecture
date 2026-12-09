"""Each source's producer declares how often it publishes, and the catalog says so (#133).

A Base Data version is committed before the ingestion plane answers, so the catalog can
be read straight away: nothing here waits on the control plane.
"""

from __future__ import annotations

import httpx
import pytest

MONTHLY = "http://publications.europa.eu/resource/authority/frequency/MONTHLY"


@pytest.mark.parametrize("connector", ["csv_industrial", "txt_services"])
def test_a_source_publishes_the_frequency_its_producer_declared(
    ingestion: httpx.Client, catalog: httpx.Client, connector: str
) -> None:
    response = ingestion.post(f"/ingest/{connector}")
    assert response.status_code == 202, response.text
    event = response.json()

    version = (
        f"/base-data/{event['base_data_id']}/periods/{event['reference_period']}"
        f"/versions/{event['version']}"
    )
    dataset = catalog.get(f"{version}/dcat")
    dataset.raise_for_status()
    # Not the platform's on-demand default: the EU Frequency concept for "monthly".
    assert dataset.json()["dct:accrualPeriodicity"] == {"@id": MONTHLY}
