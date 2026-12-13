"""Idempotent seeding of Data Product *definitions*.

The orchestrator can only react to base-data events if it knows which products
subscribe to which base data. We register the ``monthly_gdp`` definition here so
the demo is self-contained. Real domains would self-register their products via
an authenticated endpoint.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlmodel import col

from datamesh.application.business_rules import get_rule
from datamesh.domain.metadata import (
    BusinessMetadata,
    GovernanceMetadata,
    SensitivityLevel,
)
from datamesh.infrastructure.models import DataProductDefinition


def gdp_definition() -> DataProductDefinition:
    """Return a fresh GDP definition.

    A new instance per call: an ORM object committed once stays bound to its identity,
    so adding it again after a reset would silently insert nothing.
    """
    return DataProductDefinition(
        product_id="monthly_gdp",
        rule_id="calc_gdp_weighted_avg",
        rule_version="v2.1",
        dependencies=["base_industrial_production", "base_services_revenue"],
        business_metadata=BusinessMetadata(
            domain="macroeconomics",
            description="Simplified Monthly GDP from industrial production and services.",
            semantic_tags=["gdp", "macroeconomics", "indicator"],
        ).model_dump(mode="json"),
        governance_metadata=GovernanceMetadata(
            owner_domain="macroeconomics",
            sensitivity_level=SensitivityLevel.INTERNAL,
            access_control="restricted_internal",
            # The consolidated indicator of §2.7's SE scenario: shared without exposing
            # the input under the LGPD. Declared by the definition, not checked against
            # its inputs (ADR 0010, decision 4).
            applicable_laws=["not_applicable"],
        ).model_dump(mode="json"),
    )


async def seed_definitions(session_factory: async_sessionmaker[AsyncSession]) -> None:
    """Insert the GDP product definition if it is not already present."""
    definition = gdp_definition()
    # Fail at startup, not at the first event: the definition must name executable code.
    get_rule(definition.rule_id, definition.rule_version)
    async with session_factory() as session:
        existing = await session.scalar(
            select(DataProductDefinition).where(
                col(DataProductDefinition.product_id) == definition.product_id
            )
        )
        if existing is None:
            session.add(definition)
            await session.commit()
