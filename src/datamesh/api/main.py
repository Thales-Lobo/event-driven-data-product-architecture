"""FastAPI application entrypoint (the ingestion / write-side container).

Lifespan responsibilities:
* create tables (prototype convenience),
* seed the GDP product definition,
* start/stop the shared Kafka producer and the OpenLineage client.

This process deliberately does NOT run the Kafka consumer -- reactive
recalculation is isolated in the orchestrator container -- and no longer serves
the read side, which now lives in the catalog container (see compose).
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from datamesh.adapters.sources.registry import build_registry
from datamesh.api.dependencies import AppState
from datamesh.api.routes import router
from datamesh.api.seed import seed_definitions
from datamesh.application.ingestion_service import IngestionService
from datamesh.config import get_settings
from datamesh.infrastructure.database import async_session_factory, init_db
from datamesh.infrastructure.kafka_producer import EventProducer
from datamesh.infrastructure.kafka_topology import apply_topology, declared_topics
from datamesh.infrastructure.lineage_client import LineageClient


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()

    await init_db()
    await seed_definitions(async_session_factory)

    # Before the first publish: auto-creation is off, so an undeclared topic would fail.
    await apply_topology(settings.kafka_bootstrap_servers, declared_topics(settings))
    producer = EventProducer(settings.kafka_bootstrap_servers)
    await producer.start()

    lineage = LineageClient(
        base_url=settings.openlineage_url,
        endpoint=settings.openlineage_endpoint,
        enabled=settings.openlineage_enabled,
        timeout_seconds=settings.openlineage_timeout_seconds,
    )
    await lineage.start()

    app.state.app_state = AppState(
        ingestion_service=IngestionService(
            session_factory=async_session_factory,
            producer=producer,
            settings=settings,
            lineage=lineage,
        ),
        connectors=build_registry(),
    )
    try:
        yield
    finally:
        await producer.stop()
        await lineage.stop()


app = FastAPI(
    title="Event-Driven Data Product Platform -- Ingestion",
    version="0.2.0",
    lifespan=lifespan,
)
app.include_router(router)
