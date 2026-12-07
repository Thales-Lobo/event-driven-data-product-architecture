"""The read side over period-keyed versions, against real Postgres (ADR 0003, #37).

Base Data and Data Product versions are ``(id, reference_period, version)``, so January
and February each have a v1. Every read that resolves a version, and every view that
joins one, has to use the period too, or it silently returns the other month's value.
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

from .conftest import CommitCheckingProducer, SessionFactory, payload

I = "base_industrial_production"  # noqa: E741 - the qualification's symbol
S = "base_services_revenue"
GDP = "monthly_gdp"
JAN, FEB = "2026-01", "2026-02"


@pytest.fixture
async def history(
    session_factory: SessionFactory, producer: CommitCheckingProducer, settings: Settings
) -> None:
    """GDP for January (v1), for February (v1), then a correction of January (v2)."""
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
async def test_product_versions_count_the_revisions_of_each_period(
    session_factory: SessionFactory,
) -> None:
    catalog = CatalogService()
    async with session_factory() as session:
        versions = await catalog.list_product_versions(session, GDP)
        january = await catalog.list_product_versions(session, GDP, JAN)
        latest = await catalog.get_product(session, GDP)
        current_january = await catalog.get_product(session, GDP, JAN)
        exact = await catalog.get_product(session, GDP, FEB, 1)
        with pytest.raises(ValueError, match="only meaningful within a period"):
            await catalog.get_product(session, GDP, version=1)

    # The correction of January is January's v2, not the product's third version.
    assert [(r.reference_period, r.version, r.value) for r in versions] == [
        (JAN, 1, 249.48),
        (JAN, 2, 249.68),
        (FEB, 1, 259.94),  # 0.4 x 121.7 + 0.6 x 352.1
    ]
    assert [r.version for r in january] == [1, 2]
    # Written last, the correction is still not the product's current value: February is.
    assert latest is not None and (latest.reference_period, latest.version) == (FEB, 1)
    assert current_january is not None and current_january.version == 2
    assert exact is not None and exact.reference_period == FEB


@pytest.mark.usefixtures("history")
async def test_the_lineage_view_joins_each_input_in_its_own_period(
    session_factory: SessionFactory,
) -> None:
    async with session_factory() as session:
        await create_views(await session.connection())
        rows = (
            await session.execute(
                text(
                    "SELECT product_reference_period, product_version, base_data_id, "
                    "base_data_reference_period, base_data_version, base_data_value "
                    "FROM v_lineage_edges "
                    "ORDER BY product_reference_period, product_version, base_data_id"
                )
            )
        ).all()
        timeline = (
            await session.execute(
                text(
                    "SELECT reference_period, product_version, triggered_by, "
                    "triggered_by_version, trigger_created_at IS NOT NULL "
                    "FROM v_control_plane_timeline "
                    "ORDER BY reference_period, product_version"
                )
            )
        ).all()

    expected: list[tuple[Any, ...]] = [
        (JAN, 1, I, JAN, 1, 112.5),
        (JAN, 1, S, JAN, 1, 340.8),
        (JAN, 2, I, JAN, 2, 113.0),
        (JAN, 2, S, JAN, 1, 340.8),
        (FEB, 1, I, FEB, 1, 121.7),
        (FEB, 1, S, FEB, 1, 352.1),
    ]
    assert [tuple(row) for row in rows] == expected
    assert [tuple(row) for row in timeline] == [
        (JAN, 1, S, 1, True),
        (JAN, 2, I, 2, True),
        (FEB, 1, I, 1, True),
    ]
