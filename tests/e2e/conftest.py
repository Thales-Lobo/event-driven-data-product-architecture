"""The running compose stack, reached over HTTP exactly as a client would.

Nothing here imports the platform: these tests see only the ingestion plane (writes), the
publication plane (reads), and the control plane through what it causes and the metrics it
reports. The stack must already be up (``docker compose up -d api orchestrator catalog``);
the base URLs default to the compose ports and can be overridden for another deployment.
"""

from __future__ import annotations

import os
import time
from collections.abc import Callable, Iterator
from typing import Any

import httpx
import pytest

#: How long the stack may take to answer /health, and a product to reflect an event.
STARTUP_TIMEOUT = float(os.environ.get("E2E_STARTUP_TIMEOUT", "120"))
PROPAGATION_TIMEOUT = float(os.environ.get("E2E_PROPAGATION_TIMEOUT", "60"))
POLL_INTERVAL = 0.5


def _wait_until_healthy(client: httpx.Client, probe: str) -> None:
    deadline = time.monotonic() + STARTUP_TIMEOUT
    while True:
        try:
            if client.get(probe).status_code == 200:
                return
        except httpx.TransportError:
            pass
        if time.monotonic() > deadline:
            pytest.fail(
                f"{client.base_url} did not answer {probe} within {STARTUP_TIMEOUT:.0f}s;"
                " start the stack with `docker compose up -d api orchestrator catalog`."
            )
        time.sleep(POLL_INTERVAL)


def _client(
    variable: str, default: str, probe: str = "/health"
) -> Iterator[httpx.Client]:
    with httpx.Client(base_url=os.environ.get(variable, default), timeout=30) as client:
        _wait_until_healthy(client, probe)
        yield client


@pytest.fixture(scope="session")
def ingestion() -> Iterator[httpx.Client]:
    """The ingestion plane (``api``): the only place a write enters the platform."""
    yield from _client("E2E_INGESTION_URL", "http://localhost:8000")


@pytest.fixture(scope="session")
def catalog() -> Iterator[httpx.Client]:
    """The publication plane (``catalog``): read-only."""
    yield from _client("E2E_CATALOG_URL", "http://localhost:8001")


@pytest.fixture(scope="session")
def control_plane() -> Iterator[httpx.Client]:
    """The control plane's metrics (``orchestrator``), the only HTTP it serves.

    A recalculation the orchestrator skips leaves nothing in the catalog: its metrics are
    where a test sees that an event was handled, and what it decided.
    """
    yield from _client("E2E_METRICS_URL", "http://localhost:9100", probe="/metrics")


def eventually(
    probe: Callable[[], Any], until: Callable[[Any], bool], *, what: str
) -> Any:
    """Call ``probe`` until ``until`` accepts its result; fail with the last one seen.

    The control plane is asynchronous by design, so an end-to-end assertion is about
    what the platform converges to, within a bound, not about a fixed sleep.
    """
    deadline = time.monotonic() + PROPAGATION_TIMEOUT
    last = probe()
    while not until(last):
        if time.monotonic() > deadline:
            pytest.fail(
                f"{what} not observed within {PROPAGATION_TIMEOUT:.0f}s; last: {last!r}"
            )
        time.sleep(POLL_INTERVAL)
        last = probe()
    return last
