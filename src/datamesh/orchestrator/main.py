"""Orchestrator container: the reactive control plane.

Runs in its OWN process/container (never inside the API). It subscribes to the
``base_data.updated`` topic and, for each event, triggers recomputation of every
dependent Data Product.

Resilience choices tied to the paper's fault-tolerance argument:
* ``enable_auto_commit=False`` + explicit commit *after* successful processing
  gives at-least-once delivery -- a crash mid-processing re-delivers the event
  rather than losing it, so a product is never "orphaned" from an update.
* ``auto_offset_reset="earliest"`` lets a freshly started orchestrator catch up
  on events produced before it joined.
* OpenLineage emission is fail-open: the lineage backend can be down without
  affecting recalculation, because lineage describes the data path and must
  never be able to break it.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime

from aiokafka import AIOKafkaConsumer
from prometheus_client import start_http_server

from datamesh.application.product_service import ProductRecalculationService
from datamesh.config import get_settings
from datamesh.domain.events import BaseDataUpdatedEvent
from datamesh.infrastructure import metrics
from datamesh.infrastructure.database import async_session_factory, init_db
from datamesh.infrastructure.kafka_producer import EventProducer
from datamesh.infrastructure.lineage_client import LineageClient

# Short HH:MM:SS timestamp, no redundant "[orchestrator]" tag -- the
# dedicated VS Code terminal running this container is already labeled,
# so repeating it on every line was just noise.
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-5s %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


async def _run() -> None:
    settings = get_settings()

    # Ensure schema exists even if the orchestrator wins the startup race.
    await init_db()

    if settings.metrics_enabled:
        # The orchestrator serves no HTTP of its own, so Prometheus gets a
        # dedicated scrape port rather than an application endpoint. The rule
        # that this container never serves the application API is unaffected.
        start_http_server(settings.orchestrator_metrics_port, registry=metrics.REGISTRY)
        logger.info("Metrics exposed on :%s/metrics", settings.orchestrator_metrics_port)

    producer = EventProducer(settings.kafka_bootstrap_servers)
    await producer.start()

    lineage = LineageClient(
        base_url=settings.openlineage_url,
        endpoint=settings.openlineage_endpoint,
        enabled=settings.openlineage_enabled,
        timeout_seconds=settings.openlineage_timeout_seconds,
    )
    await lineage.start()

    service = ProductRecalculationService(
        session_factory=async_session_factory,
        producer=producer,
        settings=settings,
        lineage=lineage,
    )

    consumer = AIOKafkaConsumer(
        settings.topic_base_data_updated,
        bootstrap_servers=settings.kafka_bootstrap_servers,
        group_id=settings.consumer_group_orchestrator,
        enable_auto_commit=False,
        auto_offset_reset="earliest",
    )
    await consumer.start()
    logger.info("Orchestrator listening on '%s'", settings.topic_base_data_updated)

    try:
        async for message in consumer:
            try:
                event = BaseDataUpdatedEvent.model_validate_json(message.value)
                # Broker/queueing delay, isolated from processing time so the
                # end-to-end latency metric can be attributed correctly.
                metrics.EVENT_CONSUME_LAG.labels(
                    topic=settings.topic_base_data_updated
                ).observe((datetime.now(UTC) - event.occurred_at).total_seconds())
                logger.info(
                    "Received update: %s v%s (value=%s)",
                    event.base_data_id,
                    event.version,
                    event.value,
                )
                results = await service.recalculate_for_event(event)
                for result in results:
                    logger.info(
                        "Recalculated %s -> v%s = %s (lineage: %s)",
                        result.product_id,
                        result.version,
                        result.value,
                        [
                            f"{e.base_data_id}@v{e.version}"
                            for e in result.composition_lineage
                        ],
                    )
                # Commit only after full, successful processing (at-least-once).
                await consumer.commit()
            except Exception:
                metrics.EVENTS_FAILED.labels(topic=settings.topic_base_data_updated).inc()
                logger.exception("Failed to process message; offset NOT committed.")
                # Offset is not committed: the broker will redeliver on restart.
    finally:
        await consumer.stop()
        await producer.stop()
        await lineage.stop()


def main() -> None:
    """Console entrypoint (``python -m datamesh.orchestrator.main``)."""
    asyncio.run(_run())


if __name__ == "__main__":
    main()
