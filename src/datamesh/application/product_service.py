"""Use case: reactively recompute Data Products for an updated Base Data.

This is the heart of the "active metadata" control plane. Given the
``base_data.updated`` event that just arrived, for its reference period P, it:
1. Finds every product *definition* that subscribes to that base data.
2. Loads each dependency's latest version *for P* and builds the composition
   lineage (exact versions + timestamps actually consumed).
3. Applies the product's registered business rule.
4. Persists a new immutable product version for P and emits a
   ``data_product.recalculated`` event naming its key.
5. Publishes the same execution as OpenLineage for external lineage tooling.

Only period P is recomputed (ADR 0003): an event says one period of one series
changed, so recomputing other periods would mint versions whose inputs did not
change, and the lineage could no longer explain why a version exists. Inputs are
aligned by equality of period, never by "latest": a product value for P is computed
from P's figures or not at all.

If a dependency has no data for P yet, the product is skipped for P (it cannot be
computed) -- an intentional, explicit gap rather than a silent zero or a value mixing
periods. The skip is counted in ``datamesh_recalculations_skipped_total`` so the
safety behaviour is observable rather than invisible.

The service takes the whole *event*, not just an id, because the event carries
the two facts provenance needs and the id alone cannot supply: when the change
occurred (for end-to-end control-plane latency) and which exact upstream version
triggered the run (``prov:wasStartedBy``).
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import UTC, datetime

from pydantic import TypeAdapter
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlmodel import col

from datamesh.adapters.standards import cloudevents, openlineage
from datamesh.adapters.standards.json_schema import RECORD_SCHEMAS, read_record
from datamesh.application.business_rules import get_rule
from datamesh.config import Settings
from datamesh.domain.events import BaseDataUpdatedEvent, DataProductRecalculatedEvent
from datamesh.domain.metadata import (
    BaseDataMetadata,
    BusinessMetadata,
    CompositionLineageEntry,
    DataProductMetadata,
    GovernanceMetadata,
    LawNotInherited,
    OperationalMetadata,
    QualityStatus,
    TechnicalMetadata,
    compose_laws,
)
from datamesh.infrastructure import metrics
from datamesh.infrastructure.kafka_producer import EventProducer
from datamesh.infrastructure.lineage_client import LineageClient
from datamesh.infrastructure.models import (
    BaseDataRecord,
    DataProductDefinition,
    DataProductRecord,
)

#: A definition's breaks, as its JSONB column stores them.
_BREAKS = TypeAdapter(list[LawNotInherited])


@dataclass(frozen=True)
class Recalculation:
    """One product version this process computed, and what it was computed from.

    The event it publishes names only the version's key (§4.6). The rest stays in the
    process, for the log line and the OpenLineage run that describe this execution.
    """

    product_id: str
    reference_period: str
    version: int
    value: float
    composition_lineage: list[CompositionLineageEntry]
    triggered_by: str
    occurred_at: datetime

    def event(self) -> DataProductRecalculatedEvent:
        """The ``data_product.recalculated`` notification for this version."""
        return DataProductRecalculatedEvent(
            product_id=self.product_id,
            reference_period=self.reference_period,
            version=self.version,
            occurred_at=self.occurred_at,
        )


class ProductRecalculationService:
    """Application service that recomputes products in reaction to events."""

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

    async def recalculate_for_event(
        self, trigger: BaseDataUpdatedEvent
    ) -> list[Recalculation]:
        """Recompute all products depending on the base data the event announces."""
        started = time.perf_counter()
        started_at = datetime.now(UTC)
        now = started_at
        base_data_id = trigger.base_data_id
        period = trigger.reference_period
        emitted: list[Recalculation] = []
        # Kept alongside the results so lineage can reference the rule and owner
        # without a second query after the session closes.
        contexts: list[tuple[Recalculation, DataProductDefinition]] = []

        async with self._session_factory() as session:
            # JSONB containment (@>) selects definitions whose dependency list
            # includes this base_data_id -- a proper indexed metadata query.
            definitions = (
                await session.scalars(
                    select(DataProductDefinition).where(
                        col(DataProductDefinition.dependencies).contains([base_data_id])
                    )
                )
            ).all()

            for definition in definitions:
                inputs: dict[str, float] = {}
                lineage: list[CompositionLineageEntry] = []
                complete = True

                for dependency_id in definition.dependencies:
                    latest = await self._latest_base_data(session, dependency_id, period)
                    if latest is None:
                        # No reading of this dependency for P: cannot compute P.
                        complete = False
                        break
                    inputs[dependency_id] = latest.value
                    declared = read_record(BaseDataMetadata, latest).governance
                    lineage.append(
                        CompositionLineageEntry(
                            base_data_id=latest.base_data_id,
                            reference_period=latest.reference_period,
                            version=latest.version,
                            timestamp_used=latest.created_at,
                            applicable_laws=declared.applicable_laws,
                        )
                    )

                if not complete:
                    metrics.RECALCULATIONS_SKIPPED.labels(
                        product_id=definition.product_id,
                        reason="incomplete_dependencies",
                    ).inc()
                    continue

                rule = get_rule(definition.rule_id, definition.rule_version)
                value = rule(inputs)
                next_version = await self._next_product_version(
                    session, definition.product_id, period
                )

                # An input under a law brings it here unless the definition says why not
                # (ADR 0011). A change in an input's laws needs no mechanism of its own:
                # it is a new version, whose event is what started this recalculation.
                governance = GovernanceMetadata.model_validate(
                    definition.governance_metadata
                )
                laws, not_inherited = compose_laws(
                    added=governance.applicable_laws,
                    lineage=lineage,
                    breaks=_BREAKS.validate_python(definition.laws_not_inherited),
                )

                metadata = DataProductMetadata(
                    technical=TechnicalMetadata(
                        source_system="internal_orchestrator",
                        schema_version="1.0.0",
                    ),
                    operational=OperationalMetadata(
                        last_refresh=now,
                        quality_status=QualityStatus.VALIDATED,
                        data_quality_score=98.5,
                    ),
                    business=BusinessMetadata.model_validate(
                        definition.business_metadata
                    ),
                    governance=GovernanceMetadata.model_validate(
                        {**governance.model_dump(), "applicable_laws": laws}
                    ),
                    reference_period=period,
                    composition_lineage=lineage,
                    laws_not_inherited=not_inherited,
                    rule_id=definition.rule_id,
                    rule_version=definition.rule_version,
                    triggered_by=base_data_id,
                    triggered_by_version=trigger.version,
                )

                record = DataProductRecord(
                    product_id=definition.product_id,
                    reference_period=period,
                    version=next_version,
                    value=value,
                    asset_metadata=metadata.model_dump(mode="json"),
                    metadata_schema=RECORD_SCHEMAS[DataProductMetadata].id,
                    created_at=now,
                )
                session.add(record)

                result = Recalculation(
                    product_id=definition.product_id,
                    reference_period=period,
                    version=next_version,
                    value=value,
                    composition_lineage=lineage,
                    triggered_by=base_data_id,
                    occurred_at=now,
                )
                emitted.append(result)
                contexts.append((result, definition))

            await session.commit()

        # Publish after commit so consumers never see phantom recalculations.
        for event in emitted:
            await self._producer.publish(
                topic=self._settings.topic_data_product_recalculated,
                key=event.product_id,
                document=cloudevents.envelope(
                    event.event(), self._settings.catalog_base_uri
                ),
                content_type=cloudevents.CONTENT_TYPE,
            )
            metrics.EVENTS_PUBLISHED.labels(
                topic=self._settings.topic_data_product_recalculated
            ).inc()
            metrics.RECALCULATIONS_TOTAL.labels(
                product_id=event.product_id, triggered_by=base_data_id
            ).inc()
            metrics.ASSET_VERSION.labels(
                kind="data_product",
                asset_id=event.product_id,
                reference_period=event.reference_period,
            ).set(event.version)
            # The claim being measured: how long after a source changed did the
            # dependent indicator actually become correct?
            metrics.CONTROL_PLANE_LATENCY.labels(product_id=event.product_id).observe(
                (event.occurred_at - trigger.occurred_at).total_seconds()
            )

        metrics.RECALCULATION_DURATION.labels(base_data_id=base_data_id).observe(
            time.perf_counter() - started
        )

        ended_at = datetime.now(UTC)
        for result, definition in contexts:
            await self._emit_lineage(
                result=result,
                definition=definition,
                started_at=started_at,
                ended_at=ended_at,
            )
        return emitted

    async def _emit_lineage(
        self,
        *,
        result: Recalculation,
        definition: DataProductDefinition,
        started_at: datetime,
        ended_at: datetime,
    ) -> None:
        """Publish START/COMPLETE OpenLineage events describing this execution."""
        if self._lineage is None:
            return
        business = BusinessMetadata.model_validate(definition.business_metadata)
        governance = GovernanceMetadata.model_validate(definition.governance_metadata)
        common = {
            "base": self._settings.catalog_base_uri,
            "namespace": self._settings.openlineage_namespace,
            "product_id": result.product_id,
            "reference_period": result.reference_period,
            "version": result.version,
            "value": result.value,
            "rule_id": definition.rule_id,
            "rule_version": definition.rule_version,
            "owner_domain": governance.owner_domain,
            "description": business.description,
            "lineage": result.composition_lineage,
            "triggered_by": result.triggered_by,
        }
        for event_type, moment in (("START", started_at), ("COMPLETE", ended_at)):
            ok = await self._lineage.emit(
                openlineage.product_run_event(
                    event_type=event_type,  # type: ignore[arg-type]
                    occurred_at=moment,
                    **common,  # type: ignore[arg-type]
                )
            )
            metrics.LINEAGE_EMISSIONS.labels(
                event_type=event_type, status="ok" if ok else "failed"
            ).inc()

    @staticmethod
    async def _latest_base_data(
        session: AsyncSession, base_data_id: str, reference_period: str
    ) -> BaseDataRecord | None:
        """Return the latest revision of a base data id for one period, if any."""
        record: BaseDataRecord | None = await session.scalar(
            select(BaseDataRecord)
            .where(
                col(BaseDataRecord.base_data_id) == base_data_id,
                col(BaseDataRecord.reference_period) == reference_period,
            )
            .order_by(col(BaseDataRecord.version).desc())
            .limit(1)
        )
        return record

    @staticmethod
    async def _next_product_version(
        session: AsyncSession, product_id: str, reference_period: str
    ) -> int:
        """Compute the next version of one period of a product (ADR 0003)."""
        current_max = await session.scalar(
            select(func.max(col(DataProductRecord.version))).where(
                col(DataProductRecord.product_id) == product_id,
                col(DataProductRecord.reference_period) == reference_period,
            )
        )
        return int(current_max or 0) + 1
