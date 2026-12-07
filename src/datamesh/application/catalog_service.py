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
    latest_reference_period: str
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
                    col(BaseDataRecord.base_data_id), func.count(col(BaseDataRecord.id))
                ).group_by(col(BaseDataRecord.base_data_id))
            )
        ).all()
        summaries: list[AssetSummary] = []
        for asset_id, count in rows:
            record = await self.get_base_data(session, asset_id)
            if record is None:  # deleted between the two queries; never in practice
                continue
            metadata = BaseDataMetadata.model_validate(record.asset_metadata)
            summaries.append(
                AssetSummary(
                    asset_id=asset_id,
                    latest_reference_period=record.reference_period,
                    latest_version=record.version,
                    version_count=count,
                    description=metadata.business.description,
                    domain=metadata.business.domain,
                )
            )
        return summaries

    async def get_base_data(
        self,
        session: AsyncSession,
        base_data_id: str,
        reference_period: str | None = None,
        version: int | None = None,
    ) -> BaseDataRecord | None:
        """Return one Base Data version.

        A version is ``(reference_period, version)`` (ADR 0003): with both, that exact
        version; with only the period, its latest revision; with neither, the latest
        revision of the latest period. "Latest" orders by period, not by ingestion
        time, so a late correction of January never becomes the asset's current value
        once February exists.
        """
        query = select(BaseDataRecord).where(
            col(BaseDataRecord.base_data_id) == base_data_id
        )
        if reference_period is not None:
            query = query.where(col(BaseDataRecord.reference_period) == reference_period)
        elif version is not None:
            msg = "a Base Data version number is only meaningful within a period"
            raise ValueError(msg)
        if version is not None:
            query = query.where(col(BaseDataRecord.version) == version)
        record: BaseDataRecord | None = await session.scalar(
            query.order_by(
                col(BaseDataRecord.reference_period).desc(),
                col(BaseDataRecord.version).desc(),
            ).limit(1)
        )
        return record

    async def list_base_data_versions(
        self, session: AsyncSession, base_data_id: str
    ) -> list[BaseDataRecord]:
        """Every immutable version of an asset, by period then revision."""
        return list(
            (
                await session.scalars(
                    select(BaseDataRecord)
                    .where(col(BaseDataRecord.base_data_id) == base_data_id)
                    .order_by(
                        col(BaseDataRecord.reference_period).asc(),
                        col(BaseDataRecord.version).asc(),
                    )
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
            if record is None:  # deleted between the two queries; never in practice
                continue
            metadata = DataProductMetadata.model_validate(record.asset_metadata)
            summaries.append(
                AssetSummary(
                    asset_id=asset_id,
                    latest_reference_period=record.reference_period,
                    latest_version=latest,
                    version_count=count,
                    description=metadata.business.description,
                    domain=metadata.business.domain,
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

    async def previous_product_version(
        self, session: AsyncSession, record: DataProductRecord
    ) -> int | None:
        """The version a product version revises: the previous one *of its period*.

        Product versions still count across periods (#37), so ``version - 1`` may
        belong to another month; a January value is never a revision of February's.
        """
        previous: int | None = await session.scalar(
            select(func.max(col(DataProductRecord.version))).where(
                col(DataProductRecord.product_id) == record.product_id,
                col(DataProductRecord.reference_period) == record.reference_period,
                col(DataProductRecord.version) < record.version,
            )
        )
        return previous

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
