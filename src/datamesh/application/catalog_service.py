"""Use case: the read side of the platform (discovery, publication, audit).

Deliberately separated from ingestion and recalculation because it changes and
scales for different reasons: ingestion scales with the number and frequency of
sources, orchestration with product fan-out, and the catalog with the number of
*consumers* querying it. Isolating reads also guarantees that a harvester
crawling the catalog can never contend with, or block, the write path.

This service performs no writes. It exists to answer three distinct questions:
what assets exist (discovery), what did an asset hold at a point in time
(audit), and how does an external tool consume it (standards publication).
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import col

from datamesh.domain.metadata import BaseDataMetadata, DataProductMetadata
from datamesh.infrastructure.models import (
    BaseDataRecord,
    DataProductDefinition,
    DataProductRecord,
)


@dataclass(frozen=True)
class AssetSummary:
    """Lightweight discovery entry, used to build the DCAT catalog listing."""

    asset_id: str
    latest_version: int
    version_count: int
    description: str
    domain: str


class CatalogService:
    """Read-only queries over the versioned asset store."""

    # --- Base Data -----------------------------------------------------------

    async def list_base_data(self, session: AsyncSession) -> list[AssetSummary]:
        """Summarize every Base Data asset, one entry per logical id."""
        rows = (
            await session.execute(
                select(
                    col(BaseDataRecord.base_data_id),
                    func.max(col(BaseDataRecord.version)),
                    func.count(col(BaseDataRecord.version)),
                ).group_by(col(BaseDataRecord.base_data_id))
            )
        ).all()
        summaries: list[AssetSummary] = []
        for asset_id, latest, count in rows:
            record = await self.get_base_data(session, asset_id, latest)
            metadata = (
                BaseDataMetadata.model_validate(record.asset_metadata) if record else None
            )
            summaries.append(
                AssetSummary(
                    asset_id=asset_id,
                    latest_version=latest,
                    version_count=count,
                    description=metadata.business.description if metadata else "",
                    domain=metadata.business.domain if metadata else "",
                )
            )
        return summaries

    async def get_base_data(
        self, session: AsyncSession, base_data_id: str, version: int | None = None
    ) -> BaseDataRecord | None:
        """Return one Base Data version, or the latest when ``version`` is None."""
        query = select(BaseDataRecord).where(
            col(BaseDataRecord.base_data_id) == base_data_id
        )
        if version is None:
            query = query.order_by(col(BaseDataRecord.version).desc()).limit(1)
        else:
            query = query.where(col(BaseDataRecord.version) == version)
        record: BaseDataRecord | None = await session.scalar(query)
        return record

    async def list_base_data_versions(
        self, session: AsyncSession, base_data_id: str
    ) -> list[BaseDataRecord]:
        """Every immutable version of an asset, oldest first (the audit trail)."""
        return list(
            (
                await session.scalars(
                    select(BaseDataRecord)
                    .where(col(BaseDataRecord.base_data_id) == base_data_id)
                    .order_by(col(BaseDataRecord.version).asc())
                )
            ).all()
        )

    # --- Data Products -------------------------------------------------------

    async def list_products(self, session: AsyncSession) -> list[AssetSummary]:
        """Summarize every Data Product that has at least one computed version."""
        rows = (
            await session.execute(
                select(
                    col(DataProductRecord.product_id),
                    func.max(col(DataProductRecord.version)),
                    func.count(col(DataProductRecord.version)),
                ).group_by(col(DataProductRecord.product_id))
            )
        ).all()
        summaries: list[AssetSummary] = []
        for asset_id, latest, count in rows:
            record = await self.get_product(session, asset_id, latest)
            metadata = (
                DataProductMetadata.model_validate(record.asset_metadata)
                if record
                else None
            )
            summaries.append(
                AssetSummary(
                    asset_id=asset_id,
                    latest_version=latest,
                    version_count=count,
                    description=metadata.business.description if metadata else "",
                    domain=metadata.business.domain if metadata else "",
                )
            )
        return summaries

    async def get_product(
        self, session: AsyncSession, product_id: str, version: int | None = None
    ) -> DataProductRecord | None:
        """Return one Data Product version, or the latest when ``version`` is None."""
        query = select(DataProductRecord).where(
            col(DataProductRecord.product_id) == product_id
        )
        if version is None:
            query = query.order_by(col(DataProductRecord.version).desc()).limit(1)
        else:
            query = query.where(col(DataProductRecord.version) == version)
        record: DataProductRecord | None = await session.scalar(query)
        return record

    async def list_product_versions(
        self, session: AsyncSession, product_id: str
    ) -> list[DataProductRecord]:
        """Every computed version of a product, oldest first."""
        return list(
            (
                await session.scalars(
                    select(DataProductRecord)
                    .where(col(DataProductRecord.product_id) == product_id)
                    .order_by(col(DataProductRecord.version).asc())
                )
            ).all()
        )

    async def get_definition(
        self, session: AsyncSession, product_id: str
    ) -> DataProductDefinition | None:
        """Return a product's *prospective* specification (its subscription + rule).

        This is the record that drives the orchestrator, and therefore the one
        that becomes ``prov:Plan`` / ``provone:Program`` when published: the
        description is derived from the executable definition, never maintained
        separately, so the two cannot drift.
        """
        definition: DataProductDefinition | None = await session.scalar(
            select(DataProductDefinition).where(
                col(DataProductDefinition.product_id) == product_id
            )
        )
        return definition
