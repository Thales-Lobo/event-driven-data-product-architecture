"""The consumption port read as ``bi_reader``: governance enforced, not described.

``sensitivity_level`` is a policy only if a BI tool cannot get past it (D-012). These
tests take the role Metabase connects as and read every view it is granted, after the
real write path has stored a restricted input and a restricted product. No restricted
Base Data value may appear in any cell, no row of a restricted product may appear at
all, and the versioned tables must refuse the role outright (#115, D-024).
"""

from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError

from datamesh.api.seed import gdp_definition, seed_definitions
from datamesh.application.ingestion_service import IngestionService
from datamesh.application.product_service import ProductRecalculationService
from datamesh.config import Settings
from datamesh.domain.metadata import GovernanceMetadata, SensitivityLevel
from datamesh.infrastructure.consumption_views import (
    CONSUMPTION_VIEWS,
    create_views,
    grant_bi_reader,
)

from .conftest import CommitCheckingProducer, SessionFactory, payload

I = "base_industrial_production"  # noqa: E741 - the qualification's symbol
S = "base_services_revenue"
GDP = "monthly_gdp"  # internal: bi_reader may see it
SECRET = "restricted_indicator"  # the same rule over the same inputs, declared restricted
JAN = "2026-01"
RESTRICTED_VALUES = (340.8, 352.9)  # services revenue, then its correction

Rows = dict[str, list[dict[str, Any]]]


@pytest.fixture
async def port(
    session_factory: SessionFactory, producer: CommitCheckingProducer, settings: Settings
) -> Rows:
    """Every consumption view as bi_reader sees it, after public and restricted writes."""
    await seed_definitions(session_factory)
    secret = gdp_definition()
    secret.product_id = SECRET
    secret.governance_metadata = GovernanceMetadata(
        owner_domain="macroeconomics",
        sensitivity_level=SensitivityLevel.RESTRICTED,
        applicable_laws=["not_applicable"],
    ).model_dump(mode="json")
    async with session_factory() as session:
        session.add(secret)
        await session.commit()

    ingestion = IngestionService(session_factory, producer, settings)
    recalculation = ProductRecalculationService(session_factory, producer, settings)
    for reading in (
        payload(I, 112.5, sensitivity=SensitivityLevel.PUBLIC),
        payload(S, RESTRICTED_VALUES[0], sensitivity=SensitivityLevel.RESTRICTED),
        payload(S, RESTRICTED_VALUES[1], sensitivity=SensitivityLevel.RESTRICTED),
    ):
        await recalculation.recalculate_for_event(await ingestion.ingest(reading))

    async with session_factory() as session:
        connection = await session.connection()
        await create_views(connection)
        await grant_bi_reader(connection, "bi_reader")
        await session.commit()

    rows: Rows = {}
    async with session_factory() as session:
        # LOCAL: the role ends with the transaction, which is rolled back on close.
        await session.execute(text("SET LOCAL ROLE bi_reader"))
        for view in CONSUMPTION_VIEWS:
            result = await session.execute(text(f"SELECT * FROM {view}"))
            rows[view] = [dict(row) for row in result.mappings()]
    return rows


def _cells(port: Rows) -> list[tuple[str, str, Any]]:
    return [
        (view, column, value)
        for view, rows in port.items()
        for row in rows
        for column, value in row.items()
    ]


def test_no_view_shows_a_restricted_value_or_a_restricted_product(port: Rows) -> None:
    assert [cell for cell in _cells(port) if cell[2] in RESTRICTED_VALUES] == []
    assert [cell for cell in _cells(port) if cell[2] == SECRET] == []
    # What is left is everything bi_reader may see, so the scan above is not vacuous: GDP
    # January v1 and v2 (internal), the public industrial reading, and GDP's lineage.
    assert {view: len(rows) for view, rows in port.items()} == {
        "v_base_data_internal": 1,
        "v_base_data_public": 1,
        "v_data_product_internal": 2,
        "v_data_product_public": 0,
        "v_lineage_edges": 4,
        "v_control_plane_timeline": 2,
    }


def test_a_restricted_input_stays_in_the_lineage_with_its_value_withheld(
    port: Rows,
) -> None:
    edges = sorted(
        port["v_lineage_edges"], key=lambda e: (e["product_version"], e["base_data_id"])
    )

    # The lineage keeps its shape: which input, which period, which version. Only the
    # restricted reading's value is withheld, and the label says why it is missing.
    assert [
        (
            e["product_version"],
            e["base_data_id"],
            e["base_data_reference_period"],
            e["base_data_version"],
            e["base_data_value"],
            e["base_data_sensitivity_level"],
        )
        for e in edges
    ] == [
        (1, I, JAN, 1, 112.5, "public"),
        (1, S, JAN, 1, None, "restricted"),
        (2, I, JAN, 1, 112.5, "public"),
        (2, S, JAN, 2, None, "restricted"),
    ]


@pytest.mark.parametrize(
    "table", ["base_data", "data_product", "data_product_definition"]
)
@pytest.mark.usefixtures("port")
async def test_bi_reader_is_refused_the_versioned_tables(
    session_factory: SessionFactory, table: str
) -> None:
    async with session_factory() as session:
        await session.execute(text("SET LOCAL ROLE bi_reader"))
        with pytest.raises(ProgrammingError, match="permission denied"):
            await session.execute(text(f"SELECT 1 FROM {table} LIMIT 1"))
