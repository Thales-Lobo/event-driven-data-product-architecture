"""The read side over period-keyed versions, against real Postgres (ADR 0003, #37).

A Base Data version is ``(base_data_id, reference_period, version)``, so January and
February each have a v1. Every read that resolves a version, and every view that joins
one, has to use the period too, or it silently returns the other month's reading.
"""

from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy import text

from datamesh.api.seed import seed_definitions
from datamesh.application.catalog_service import CatalogService
from datamesh.application.ingestion_service import IngestionService
from datamesh.application.product_service import ProductRecalculationService
from datamesh.config import Settings
from datamesh.infrastructure.consumption_views import create_views
from datamesh.infrastructure.models import DataProductRecord

from .conftest import CommitCheckingProducer, SessionFactory, payload

I = "base_industrial_production"  # noqa: E741 - the qualification's symbol
S = "base_services_revenue"
GDP = "monthly_gdp"
JAN, FEB = "2026-01", "2026-02"


@pytest.fixture
async def history(
    session_factory: SessionFactory, producer: CommitCheckingProducer, settings: Settings
) -> None:
    """GDP v1 for January, v2 for February, then v3 for a correction of January."""
    await seed_definitions(session_factory)
    ingestion = IngestionService(session_factory, producer, settings)
    recalculation = ProductRecalculationService(session_factory, producer, settings)
    for reading in (
        payload(I, 112.5),
        payload(S, 340.8),
        payload(S, 352.1, period=FEB),
        payload(I, 121.7, period=FEB),
        payload(I, 113.0),
    ):
        await recalculation.recalculate_for_event(await ingestion.ingest(reading))


async def _products(factory: SessionFactory) -> dict[int, DataProductRecord]:
    async with factory() as session:
        versions = await CatalogService().list_product_versions(session, GDP)
    return {record.version: record for record in versions}


@pytest.mark.usefixtures("history")
async def test_the_latest_base_data_is_the_latest_period_not_the_latest_write(
    session_factory: SessionFactory,
) -> None:
    catalog = CatalogService()
    async with session_factory() as session:
        latest = await catalog.get_base_data(session, I)
        january = await catalog.get_base_data(session, I, JAN)
        exact = await catalog.get_base_data(session, I, FEB, 1)
        missing = await catalog.get_base_data(session, I, FEB, 2)

    # The January correction was written last; February is still the current reading.
    assert latest is not None and (latest.reference_period, latest.version) == (FEB, 1)
    assert january is not None and (january.version, january.value) == (2, 113.0)
    assert exact is not None and exact.value == 121.7
    assert missing is None


async def test_a_version_number_alone_does_not_identify_base_data(
    session_factory: SessionFactory,
) -> None:
    async with session_factory() as session:
        with pytest.raises(ValueError, match="only meaningful within a period"):
            await CatalogService().get_base_data(session, I, version=1)


@pytest.mark.usefixtures("history")
async def test_a_product_version_revises_the_previous_version_of_its_period(
    session_factory: SessionFactory,
) -> None:
    products = await _products(session_factory)
    assert {v: r.reference_period for v, r in products.items()} == {
        1: JAN,
        2: FEB,
        3: JAN,
    }

    async with session_factory() as session:
        previous = {
            version: await CatalogService().previous_product_version(session, record)
            for version, record in products.items()
        }
    # v3 corrects January, so it revises v1; v2 is February's first and revises nothing.
    assert previous == {1: None, 2: None, 3: 1}


@pytest.mark.usefixtures("history")
async def test_the_lineage_view_joins_each_input_in_its_own_period(
    session_factory: SessionFactory,
) -> None:
    async with session_factory() as session:
        await create_views(await session.connection())
        rows = (
            await session.execute(
                text(
                    "SELECT product_version, base_data_id, base_data_reference_period, "
                    "base_data_version, base_data_value FROM v_lineage_edges "
                    "ORDER BY product_version, base_data_id"
                )
            )
        ).all()
        timeline = (
            await session.execute(
                text(
                    "SELECT product_version, reference_period, triggered_by, "
                    "triggered_by_version, trigger_created_at IS NOT NULL "
                    "FROM v_control_plane_timeline ORDER BY product_version"
                )
            )
        ).all()

    expected: list[tuple[Any, ...]] = [
        (1, I, JAN, 1, 112.5),
        (1, S, JAN, 1, 340.8),
        (2, I, FEB, 1, 121.7),
        (2, S, FEB, 1, 352.1),
        (3, I, JAN, 2, 113.0),
        (3, S, JAN, 1, 340.8),
    ]
    assert [tuple(row) for row in rows] == expected
    assert [tuple(row) for row in timeline] == [
        (1, JAN, S, 1, True),
        (2, FEB, I, 1, True),
        (3, JAN, I, 2, True),
    ]
