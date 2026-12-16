"""Real Postgres 16 and Kafka 3.9 (KRaft), started once per session with testcontainers.

The images are the ones in docker-compose.yml, so this layer exercises the same database
and broker as the running stack. Requires Docker. Each test gets truncated tables and its
own topics, so tests never see each other's rows or events.
"""

from __future__ import annotations

import asyncio
import json
import uuid
from collections.abc import AsyncIterator, Iterator, Mapping, Sequence
from typing import Any, Self

import pytest
from aiokafka import AIOKafkaConsumer
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlmodel import SQLModel, col
from testcontainers.community.postgres import PostgresContainer
from testcontainers.core.container import DockerContainer
from testcontainers.core.wait_strategies import LogMessageWaitStrategy

from datamesh.adapters.standards import cloudevents
from datamesh.api.seed import seed_definitions
from datamesh.application.ingestion_service import IngestionService
from datamesh.application.product_service import ProductRecalculationService
from datamesh.config import Settings
from datamesh.domain.events import BaseDataUpdatedEvent, DataProductRecalculatedEvent
from datamesh.domain.ingestion import IngestionPayload
from datamesh.domain.metadata import (
    ApplicableLaw,
    BusinessMetadata,
    GovernanceMetadata,
    SensitivityLevel,
    TechnicalMetadata,
    UpdateFrequency,
)
from datamesh.infrastructure.kafka_producer import EventProducer
from datamesh.infrastructure.kafka_topology import apply_topology, declared_topics
from datamesh.infrastructure.models import BaseDataRecord, DataProductRecord

POSTGRES_IMAGE = "postgres:16-alpine"
KAFKA_IMAGE = "apache/kafka:3.9.2"

I = "base_industrial_production"  # noqa: E741 - the qualification's symbol
S = "base_services_revenue"
GDP = "monthly_gdp"
JAN, FEB = "2026-01", "2026-02"

SessionFactory = async_sessionmaker[AsyncSession]


class KRaftKafkaContainer(DockerContainer):
    """Single-node apache/kafka in KRaft mode, reachable from the host.

    testcontainers' own KafkaContainer targets Confluent images. A client must be told the
    *host* port, which is only known after the container starts, so the container waits
    for a start script that exports the advertised listener and then runs the image's
    entrypoint. Broker-internal traffic stays on its own listener.
    """

    _SCRIPT = "/tmp/testcontainers_start.sh"

    def __init__(self, image: str = KAFKA_IMAGE) -> None:
        super().__init__(image)
        self.with_exposed_ports(9092)
        self.with_envs(
            KAFKA_NODE_ID="1",
            KAFKA_PROCESS_ROLES="broker,controller",
            KAFKA_CONTROLLER_QUORUM_VOTERS="1@localhost:9093",
            KAFKA_LISTENERS="PLAINTEXT://:9092,BROKER://:9094,CONTROLLER://:9093",
            KAFKA_LISTENER_SECURITY_PROTOCOL_MAP=(
                "CONTROLLER:PLAINTEXT,PLAINTEXT:PLAINTEXT,BROKER:PLAINTEXT"
            ),
            KAFKA_CONTROLLER_LISTENER_NAMES="CONTROLLER",
            KAFKA_INTER_BROKER_LISTENER_NAME="BROKER",
            KAFKA_OFFSETS_TOPIC_REPLICATION_FACTOR="1",
            KAFKA_TRANSACTION_STATE_LOG_REPLICATION_FACTOR="1",
            KAFKA_TRANSACTION_STATE_LOG_MIN_ISR="1",
            KAFKA_GROUP_INITIAL_REBALANCE_DELAY_MS="0",
            KAFKA_AUTO_CREATE_TOPICS_ENABLE="false",  # as in compose: topics are declared
        )
        self.with_command(
            f'sh -c "while [ ! -f {self._SCRIPT} ]; do sleep 0.1; done; '
            f'sh {self._SCRIPT}"'
        )

    def start(self) -> Self:
        super().start()
        advertised = (
            f"PLAINTEXT://{self.get_container_host_ip()}:{self.get_exposed_port(9092)},"
            "BROKER://localhost:9094"
        )
        script = (
            f"export KAFKA_ADVERTISED_LISTENERS={advertised}\n"
            "exec /etc/kafka/docker/run\n"
        )
        self.copy_into_container(script.encode(), self._SCRIPT)
        LogMessageWaitStrategy("Kafka Server started").with_startup_timeout(
            60
        ).wait_until_ready(self)
        return self

    @property
    def bootstrap_server(self) -> str:
        return f"{self.get_container_host_ip()}:{self.get_exposed_port(9092)}"


@pytest.fixture(scope="session")
def postgres_url() -> Iterator[str]:
    with PostgresContainer(POSTGRES_IMAGE, driver="asyncpg") as postgres:
        yield postgres.get_connection_url()


@pytest.fixture(scope="session")
def kafka_bootstrap() -> Iterator[str]:
    with KRaftKafkaContainer() as kafka:
        yield kafka.bootstrap_server


@pytest.fixture
async def session_factory(postgres_url: str) -> AsyncIterator[SessionFactory]:
    engine = create_async_engine(postgres_url)
    async with engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.create_all)
        await conn.execute(
            text("TRUNCATE base_data, data_product, data_product_definition")
        )
    yield async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    await engine.dispose()


@pytest.fixture
async def settings(kafka_bootstrap: str) -> Settings:
    """Settings with this test's own topics, declared as the planes declare theirs."""
    suffix = uuid.uuid4().hex[:8]
    settings = Settings(
        _env_file=None,
        kafka_bootstrap_servers=kafka_bootstrap,
        topic_base_data_updated=f"base_data.updated.{suffix}",
        topic_data_product_recalculated=f"data_product.recalculated.{suffix}",
        openlineage_enabled=False,
    )
    await apply_topology(kafka_bootstrap, declared_topics(settings))
    return settings


class CommitCheckingProducer(EventProducer):
    """The real producer, recording whether each announced version was already committed.

    The check runs in a separate session, which only sees committed rows: True means the
    event was published after the data it announces became durable.
    """

    def __init__(self, bootstrap_servers: str, session_factory: SessionFactory) -> None:
        super().__init__(bootstrap_servers)
        self._session_factory = session_factory
        self.committed_at_publish: list[bool] = []

    async def publish(
        self, topic: str, key: str, document: Mapping[str, Any], content_type: str
    ) -> None:
        self.committed_at_publish.append(await self._is_committed(document))
        await super().publish(topic, key, document, content_type)

    async def _is_committed(self, document: Mapping[str, Any]) -> bool:
        wire = json.dumps(document)
        event: BaseDataUpdatedEvent | DataProductRecalculatedEvent
        if document["type"].endswith("base_data.updated"):
            event = cloudevents.parse(wire, BaseDataUpdatedEvent)
        else:
            event = cloudevents.parse(wire, DataProductRecalculatedEvent)
        async with self._session_factory() as session:
            if isinstance(event, BaseDataUpdatedEvent):
                row: Any = await session.scalar(
                    select(BaseDataRecord).where(
                        col(BaseDataRecord.base_data_id) == event.base_data_id,
                        col(BaseDataRecord.reference_period) == event.reference_period,
                        col(BaseDataRecord.version) == event.version,
                    )
                )
            else:
                row = await session.scalar(
                    select(DataProductRecord).where(
                        col(DataProductRecord.product_id) == event.product_id,
                        col(DataProductRecord.reference_period) == event.reference_period,
                        col(DataProductRecord.version) == event.version,
                    )
                )
            return row is not None


@pytest.fixture
async def producer(
    kafka_bootstrap: str, session_factory: SessionFactory
) -> AsyncIterator[CommitCheckingProducer]:
    producer = CommitCheckingProducer(kafka_bootstrap, session_factory)
    await producer.start()
    yield producer
    await producer.stop()


async def consume(
    bootstrap: str, topic: str, count: int, timeout: float = 20.0
) -> list[Any]:
    """Read ``count`` records of ``topic`` from its start, or fail after ``timeout``."""
    consumer = AIOKafkaConsumer(
        topic,
        bootstrap_servers=bootstrap,
        auto_offset_reset="earliest",
        enable_auto_commit=False,
    )
    await consumer.start()
    records: list[Any] = []
    try:
        async with asyncio.timeout(timeout):
            while len(records) < count:
                batch = await consumer.getmany(timeout_ms=500)
                for messages in batch.values():
                    records.extend(messages)
    finally:
        await consumer.stop()
    return records


def payload(
    base_data_id: str,
    value: float,
    period: str = "2026-01",
    sensitivity: SensitivityLevel = SensitivityLevel.INTERNAL,
    update_frequency: UpdateFrequency = "monthly",
    laws: Sequence[ApplicableLaw] = ("not_applicable",),
) -> IngestionPayload:
    return IngestionPayload(
        base_data_id=base_data_id,
        value=value,
        reference_period=period,
        raw_data_pointer=f"file:///test/{base_data_id}/{period}",
        update_frequency=update_frequency,
        technical=TechnicalMetadata(source_system="integration_test"),
        business=BusinessMetadata(domain="test", description="integration test reading"),
        governance=GovernanceMetadata(
            owner_domain="test",
            sensitivity_level=sensitivity,
            applicable_laws=list(laws),
        ),
    )


@pytest.fixture
async def history(
    session_factory: SessionFactory, producer: CommitCheckingProducer, settings: Settings
) -> None:
    """GDP for January (v1), for February (v1), then a correction of January (v2).

    Written in this order, the latest write (January's correction) is not the latest
    period (February), which is what tells a read that resolves by period from one that
    resolves by insertion order.
    """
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
