"""Thin async Kafka producer wrapping aiokafka.

It sends a JSON document with the content type it is given; what the document is (a
CloudEvent, ADR 0004) is decided by the caller, so messaging stays free of any
standard. Keys are the entity id so all events for a given asset land on the same
partition, preserving per-entity ordering.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from aiokafka import AIOKafkaProducer


class EventProducer:
    """Lifecycle-managed singleton producer shared across a process."""

    def __init__(self, bootstrap_servers: str) -> None:
        self._bootstrap_servers = bootstrap_servers
        self._producer: AIOKafkaProducer | None = None

    async def start(self) -> None:
        self._producer = AIOKafkaProducer(
            bootstrap_servers=self._bootstrap_servers,
            enable_idempotence=True,  # exactly-once *produce* semantics
            acks="all",
        )
        await self._producer.start()

    async def stop(self) -> None:
        if self._producer is not None:
            await self._producer.stop()
            self._producer = None

    async def publish(
        self, topic: str, key: str, document: Mapping[str, Any], content_type: str
    ) -> None:
        """Publish a JSON document, blocking until the broker acknowledges."""
        if self._producer is None:  # pragma: no cover - guard rail
            raise RuntimeError("EventProducer.start() must be called first.")
        await self._producer.send_and_wait(
            topic,
            key=key.encode("utf-8"),
            value=json.dumps(document, separators=(",", ":")).encode("utf-8"),
            headers=[("content-type", content_type.encode("utf-8"))],
        )
