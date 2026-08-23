"""HTTP transport for OpenLineage events (Marquez / any OpenLineage backend).

Separation of concerns, mirroring the rest of the codebase: *what* an
OpenLineage event looks like is a standards concern and lives in
``adapters/standards/openlineage.py``; *how it gets shipped* is infrastructure
and lives here. Swapping Marquez for DataHub or an HTTP proxy touches only this
file.

**Fail-open is a hard requirement.** Lineage describes the data path; it must
never be able to break it. A dead or slow Marquez must degrade observability,
never reject an ingestion or abort a recalculation -- so every failure is logged
and swallowed. This is the opposite of the policy for Kafka events, which are
control-plane facts the platform depends on.
"""

from __future__ import annotations

import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)


class LineageClient:
    """Posts OpenLineage ``RunEvent`` documents to a compatible backend."""

    def __init__(
        self,
        *,
        base_url: str,
        endpoint: str = "/api/v1/lineage",
        enabled: bool = True,
        timeout_seconds: float = 5.0,
    ) -> None:
        self._url = f"{base_url.rstrip('/')}{endpoint}"
        self._enabled = enabled
        self._timeout = timeout_seconds
        self._client: httpx.AsyncClient | None = None

    async def start(self) -> None:
        """Open the shared connection pool (once per process)."""
        if self._enabled and self._client is None:
            self._client = httpx.AsyncClient(timeout=self._timeout)

    async def stop(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def emit(self, event: dict[str, Any]) -> bool:
        """Send one RunEvent. Returns whether the backend accepted it.

        Never raises: callers are on the data path and must not be coupled to the
        availability of the lineage backend.
        """
        if not self._enabled or self._client is None:
            return False
        try:
            response = await self._client.post(self._url, json=event)
            if response.status_code >= 400:
                logger.warning(
                    "Lineage backend rejected %s event (%s): %s",
                    event.get("eventType"),
                    response.status_code,
                    response.text[:300],
                )
                return False
            return True
        except Exception as exc:  # noqa: BLE001 - fail-open by design
            logger.warning("Lineage emission failed (%s): %s", type(exc).__name__, exc)
            return False
