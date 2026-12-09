"""HTTP routes for the ingestion container (the write side).

Note the strict separation of concerns: routes only translate HTTP <-> domain
calls. Ingestion emits events; the *reactive recalculation* happens out-of-band
in the orchestrator container -- never inside a request cycle.

Read endpoints deliberately do NOT live here: discovery, audit and standards
publication are served by the catalog container, so query traffic can never
contend with the ingestion path.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, Response, status
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import ValidationError

from datamesh.api.dependencies import AppState
from datamesh.domain.events import BaseDataUpdatedEvent
from datamesh.infrastructure import metrics

router = APIRouter()


def _state(request: Request) -> AppState:
    """Retrieve the typed application state from the FastAPI app."""
    return request.app.state.app_state  # type: ignore[no-any-return]


@router.get("/health", tags=["system"])
async def health() -> dict[str, str]:
    """Liveness probe used by docker-compose healthchecks."""
    return {"status": "ok"}


@router.get("/metrics", tags=["system"], include_in_schema=False)
async def prometheus_metrics() -> Response:
    """Expose ingestion-side metrics for Prometheus to scrape."""
    return Response(generate_latest(metrics.REGISTRY), media_type=CONTENT_TYPE_LATEST)


@router.get("/connectors", tags=["ingestion"])
async def list_connectors(request: Request) -> dict[str, list[str]]:
    """Expose the available heterogeneous source connectors."""
    return {"connectors": sorted(_state(request).connectors.keys())}


@router.post(
    "/ingest/{connector_name}",
    tags=["ingestion"],
    status_code=status.HTTP_202_ACCEPTED,
    response_model=BaseDataUpdatedEvent,
)
async def ingest(connector_name: str, request: Request) -> BaseDataUpdatedEvent:
    """Run the named connector, persist a Base Data version, emit its event."""
    state = _state(request)
    connector = state.connectors.get(connector_name)
    if connector is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown connector '{connector_name}'.",
        )
    try:
        payload = connector.read()
    except ValidationError as exc:
        # The source's reading breaks the ingestion contract (an undeclared or unknown
        # update frequency, a malformed period): the content is unprocessable, which is
        # the source's fault, not the server's.
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=exc.errors(include_url=False, include_context=False),
        ) from exc
    return await state.ingestion_service.ingest(payload)
