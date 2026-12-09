"""The ingestion route refuses a reading that breaks the ingestion contract (#133).

A connector builds its payload from the source, so a reading the domain rejects (here,
an update frequency outside the closed set) surfaces while the connector reads. That is
the source's fault, answered as unprocessable content, not as a server error.
"""

from __future__ import annotations

from typing import Any, cast

import httpx
from fastapi import FastAPI

from datamesh.adapters.sources.base import SourceConnector
from datamesh.api.dependencies import AppState
from datamesh.api.routes import router
from datamesh.application.ingestion_service import IngestionService
from datamesh.domain.ingestion import IngestionPayload


class _Source:
    """A source whose reading declares ``update_frequency``."""

    def __init__(self, name: str, update_frequency: str) -> None:
        self.name = name
        self._update_frequency = update_frequency

    def read(self) -> IngestionPayload:
        return IngestionPayload.model_validate(
            {
                "base_data_id": "base_x",
                "value": 1.0,
                "reference_period": "2026-01",
                "raw_data_pointer": "file:///x",
                "update_frequency": self._update_frequency,
                "technical": {"source_system": "test"},
                "business": {"domain": "test", "description": "a reading"},
                "governance": {"owner_domain": "test"},
            }
        )


class _NeverCalled:
    """The ingestion service: a refused reading must not reach it."""

    async def ingest(self, payload: IngestionPayload) -> Any:
        raise AssertionError(f"ingested a refused reading: {payload!r}")


def _client(*sources: SourceConnector) -> httpx.AsyncClient:
    app = FastAPI()
    app.include_router(router)
    app.state.app_state = AppState(
        ingestion_service=cast(IngestionService, _NeverCalled()),
        connectors={source.name: source for source in sources},
    )
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://ingestion.test"
    )


async def test_a_reading_with_an_unknown_update_frequency_is_unprocessable() -> None:
    async with _client(_Source("hourly_source", "hourly")) as client:
        response = await client.post("/ingest/hourly_source")

    assert response.status_code == 422
    [error] = response.json()["detail"]
    assert error["loc"] == ["update_frequency"]
    assert error["type"] == "literal_error"
