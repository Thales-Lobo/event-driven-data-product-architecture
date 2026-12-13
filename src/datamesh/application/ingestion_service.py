"""Use case: ingest a normalized reading into the Base Data layer.

Responsibilities:
1. Compute the next version within the reading's period (ADR 0003).
2. Build & validate the full 4-dimensional BaseDataMetadata (provenance included).
3. Persist an immutable versioned record.
4. Emit a ``base_data.updated`` event so the control plane can react.
5. Publish the same fact as OpenLineage, for external lineage tooling.

The service never knows which products depend on the data -- that decoupling is
the whole point of the event-driven design.

Ordering is deliberate and load-bearing: **commit, then Kafka, then lineage**.
The Kafka event is a control-plane fact the platform depends on, so it is only
published once the data it announces is durable. OpenLineage is descriptive
observability, so it is emitted last and fail-open -- it carries accurate
start/end timestamps but is never allowed to delay or break the data path.
"""

from __future__ import annotations

import time
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlmodel import col

from datamesh.adapters.standards import cloudevents, openlineage
from datamesh.adapters.standards.json_schema import RECORD_SCHEMAS
from datamesh.config import Settings
from datamesh.domain.events import BaseDataUpdatedEvent
from datamesh.domain.ingestion import IngestionPayload
from datamesh.domain.metadata import (
    BaseDataMetadata,
    OperationalMetadata,
    Provenance,
    QualityStatus,
)
from datamesh.infrastructure import metrics
from datamesh.infrastructure.kafka_producer import EventProducer
from datamesh.infrastructure.lineage_client import LineageClient
from datamesh.infrastructure.models import BaseDataRecord


class IngestionService:
    """Application service orchestrating Base Data ingestion + event emission."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        producer: EventProducer,
        settings: Settings,
        lineage: LineageClient | None = None,
    ) -> None:
        self._session_factory = session_factory
        self._producer = producer
        self._settings = settings
        self._lineage = lineage

    async def ingest(self, payload: IngestionPayload) -> BaseDataUpdatedEvent:
        """Persist a new Base Data version and publish its update event."""
        started = time.perf_counter()
        started_at = datetime.now(UTC)
        now = started_at

        async with self._session_factory() as session:
            # Versions count the revisions of one period (ADR 0003), so the next one is
            # numbered within (base_data_id, reference_period), not across the series.
            current_max = await session.scalar(
                select(func.max(col(BaseDataRecord.version))).where(
                    col(BaseDataRecord.base_data_id) == payload.base_data_id,
                    col(BaseDataRecord.reference_period) == payload.reference_period,
                )
            )
            next_version = (current_max or 0) + 1

            metadata = BaseDataMetadata(
                technical=payload.technical,
                operational=OperationalMetadata(
                    update_frequency=payload.update_frequency,
                    last_refresh=now,
                    quality_status=QualityStatus.VALIDATED,
                    data_quality_score=99.0,
                ),
                business=payload.business,
                governance=payload.governance,
                provenance=Provenance(
                    extraction_timestamp=now,
                    reference_period=payload.reference_period,
                    raw_data_pointer=payload.raw_data_pointer,
                ),
            )

            record = BaseDataRecord(
                base_data_id=payload.base_data_id,
                version=next_version,
                value=payload.value,
                reference_period=payload.reference_period,
                asset_metadata=metadata.model_dump(mode="json"),
                metadata_schema=RECORD_SCHEMAS[BaseDataMetadata].id,
                created_at=now,
            )
            session.add(record)
            await session.commit()

        event = BaseDataUpdatedEvent(
            base_data_id=payload.base_data_id,
            reference_period=payload.reference_period,
            version=next_version,
            occurred_at=now,
        )
        # Publish only after the DB commit succeeds (outbox-lite ordering).
        await self._producer.publish(
            topic=self._settings.topic_base_data_updated,
            key=payload.base_data_id,
            document=cloudevents.envelope(event, self._settings.catalog_base_uri),
            content_type=cloudevents.CONTENT_TYPE,
        )
        metrics.EVENTS_PUBLISHED.labels(
            topic=self._settings.topic_base_data_updated
        ).inc()

        metrics.INGESTIONS_TOTAL.labels(
            base_data_id=payload.base_data_id,
            source_system=payload.technical.source_system,
        ).inc()
        metrics.ASSET_VERSION.labels(
            kind="base_data",
            asset_id=payload.base_data_id,
            reference_period=payload.reference_period,
        ).set(next_version)
        metrics.INGESTION_DURATION.labels(base_data_id=payload.base_data_id).observe(
            time.perf_counter() - started
        )

        await self._emit_lineage(
            payload=payload,
            metadata=metadata,
            version=next_version,
            started_at=started_at,
            ended_at=datetime.now(UTC),
        )
        return event

    async def _emit_lineage(
        self,
        *,
        payload: IngestionPayload,
        metadata: BaseDataMetadata,
        version: int,
        started_at: datetime,
        ended_at: datetime,
    ) -> None:
        """Publish START/COMPLETE OpenLineage events describing this ingestion."""
        if self._lineage is None:
            return
        common = {
            "base": self._settings.catalog_base_uri,
            "namespace": self._settings.openlineage_namespace,
            "base_data_id": payload.base_data_id,
            "version": version,
            "value": payload.value,
            "reference_period": payload.reference_period,
            "source_system": payload.technical.source_system,
            "owner_domain": payload.governance.owner_domain,
            "description": payload.business.description,
        }
        for event_type, moment in (("START", started_at), ("COMPLETE", ended_at)):
            ok = await self._lineage.emit(
                openlineage.base_data_run_event(
                    event_type=event_type,  # type: ignore[arg-type]
                    occurred_at=moment,
                    **common,  # type: ignore[arg-type]
                )
            )
            metrics.LINEAGE_EMISSIONS.labels(
                event_type=event_type, status="ok" if ok else "failed"
            ).inc()
