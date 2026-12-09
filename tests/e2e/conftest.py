"""The running compose stack, reached exactly as a client outside it would reach it.

Nothing here imports the platform: these tests see only the ingestion plane (writes), the
publication plane (reads), and the control plane through what it announces on Kafka and
the metrics it reports. Nothing here polls either (CONTRIBUTING.md, "Waiting"):

- **Readiness** is Docker's: ``docker compose up --wait`` blocks on the healthchecks in
  ``docker-compose.yml``. A fixture asks each plane once and fails at once if it does not
  answer, rather than loop on a probe of its own.
- **The control plane's reaction** is its ``data_product.recalculated`` CloudEvent, read
  through the broker's host listener from the moment the session starts, with a bound.

The addresses default to the compose ports and can be overridden for another deployment.
"""

from __future__ import annotations

import asyncio
import json
import os
from collections.abc import Callable, Iterator
from typing import Any

import httpx
import pytest
from aiokafka import AIOKafkaConsumer, TopicPartition
from aiokafka.admin import AIOKafkaAdminClient

#: How long the control plane may take to announce a recalculation.
PROPAGATION_TIMEOUT = float(os.environ.get("E2E_PROPAGATION_TIMEOUT", "60"))
_START = (
    "start it with `docker compose up --build --detach --wait api orchestrator catalog`"
)


def _client(variable: str, default: str, probe: str | None) -> Iterator[httpx.Client]:
    with httpx.Client(base_url=os.environ.get(variable, default), timeout=30) as client:
        if probe is not None:
            try:
                ready = client.get(probe).status_code == 200
            except httpx.TransportError:
                ready = False
            if not ready:
                pytest.fail(f"{client.base_url} does not answer {probe}; {_START}.")
        yield client


@pytest.fixture(scope="session")
def ingestion() -> Iterator[httpx.Client]:
    """The ingestion plane (``api``): the only place a write enters the platform."""
    yield from _client("E2E_INGESTION_URL", "http://localhost:8000", "/health")


@pytest.fixture(scope="session")
def catalog() -> Iterator[httpx.Client]:
    """The publication plane (``catalog``): read-only."""
    yield from _client("E2E_CATALOG_URL", "http://localhost:8001", "/health")


@pytest.fixture(scope="session")
def control_plane() -> Iterator[httpx.Client]:
    """The control plane's metrics (``orchestrator``), the only HTTP it serves.

    Not probed: the orchestrator has no healthcheck, and a test reads its metrics only
    after it has announced a recalculation, which it does after serving them.
    """
    yield from _client("E2E_METRICS_URL", "http://localhost:9100", None)


class Announcements:
    """The control plane's ``data_product.recalculated`` events, as an outside consumer.

    An observer, not part of the pipeline: no consumer group, so it commits nothing and
    takes no partition from the orchestrator. Every partition's position is fixed at its
    end before a test that uses it writes, so nothing announced afterwards is missed. The
    tests are synchronous, so the consumer lives on a loop of its own that runs only
    while a test waits.
    """

    def __init__(self, bootstrap: str, topic: str) -> None:
        self._runner = asyncio.Runner()
        self._topic = topic
        self._consumer = self._runner.run(self._start(bootstrap))

    async def _start(self, bootstrap: str) -> AIOKafkaConsumer:
        admin = AIOKafkaAdminClient(bootstrap_servers=bootstrap)
        await admin.start()
        try:
            [topic] = await admin.describe_topics([self._topic])
        finally:
            await admin.close()
        if topic["error_code"] or not topic["partitions"]:
            pytest.fail(f"no topic {self._topic} on {bootstrap}; {_START}.")
        partitions = [
            TopicPartition(self._topic, partition["partition"])
            for partition in topic["partitions"]
        ]
        consumer = AIOKafkaConsumer(bootstrap_servers=bootstrap, enable_auto_commit=False)
        await consumer.start()
        try:
            consumer.assign(partitions)
            await consumer.seek_to_end(*partitions)
            for partition in partitions:
                await consumer.position(partition)
        except BaseException:
            await consumer.stop()
            raise
        return consumer

    def first(self, accept: Callable[[dict[str, Any]], bool], *, what: str) -> Any:
        """The ``data`` of the first announcement ``accept`` takes, within the bound."""
        return self._runner.run(self._first(accept, what))

    async def _first(self, accept: Callable[[dict[str, Any]], bool], what: str) -> Any:
        try:
            async with asyncio.timeout(PROPAGATION_TIMEOUT):
                while True:
                    message = await self._consumer.getone()
                    data = json.loads(message.value)["data"]
                    if accept(data):
                        return data
        except TimeoutError:
            pytest.fail(
                f"{what} was not announced on {self._topic} within "
                f"{PROPAGATION_TIMEOUT:.0f}s"
            )

    def close(self) -> None:
        self._runner.run(self._consumer.stop())
        self._runner.close()


@pytest.fixture(scope="session")
def announcements(ingestion: httpx.Client) -> Iterator[Announcements]:
    """The topic exists once ``api`` answers: it declares the topology before serving."""
    observer = Announcements(
        os.environ.get("E2E_KAFKA_BOOTSTRAP", "localhost:29092"),
        os.environ.get("E2E_RECALCULATED_TOPIC", "data_product.recalculated"),
    )
    yield observer
    observer.close()
