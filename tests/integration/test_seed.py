"""Seeding the product definitions (regression found by the #15 suite)."""

from __future__ import annotations

from sqlalchemy import func, select, text

from datamesh.api.seed import seed_definitions
from datamesh.infrastructure.models import DataProductDefinition

from .conftest import SessionFactory


async def _definitions(factory: SessionFactory) -> int:
    async with factory() as session:
        count = await session.scalar(
            select(func.count()).select_from(DataProductDefinition)
        )
        return int(count or 0)


async def test_seeding_is_idempotent_and_survives_a_reset(
    session_factory: SessionFactory,
) -> None:
    await seed_definitions(session_factory)
    await seed_definitions(session_factory)
    assert await _definitions(session_factory) == 1

    # Reusing one module-level ORM instance made this second seed insert nothing.
    async with session_factory() as session:
        await session.execute(text("TRUNCATE data_product_definition"))
        await session.commit()
    await seed_definitions(session_factory)
    assert await _definitions(session_factory) == 1
