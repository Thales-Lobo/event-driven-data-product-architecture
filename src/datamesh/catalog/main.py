"""FastAPI application entrypoint (the catalog / publication container).

The third process in the topology, and the only one that is purely a *reader*.
Its responsibilities are discovery, audit and standards publication.

Two absences are deliberate and load-bearing:

* **No Kafka.** The catalog neither produces nor consumes control-plane events.
  It has no dependency on the broker at all, so a broker outage degrades
  reactivity without taking discovery or audit down with it.
* **No writes.** Nothing in this process can mutate an asset, so a harvester
  crawling the catalog can never contend with the ingestion path.

Splitting this out of the API container is what makes the three scaling axes
independent: ingestion scales with source frequency, orchestration with product
fan-out, and the catalog with consumer query volume.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from datamesh.catalog.routes import router
from datamesh.config import get_settings
from datamesh.infrastructure.consumption_views import create_consumption_views
from datamesh.infrastructure.database import init_db


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    # Tables may already exist (whichever container wins the startup race); the
    # consumption views and the restricted BI role are owned by this container
    # because this is the process that owns the consumption port.
    await init_db()
    await create_consumption_views(settings.bi_reader_password)
    yield


app = FastAPI(
    title="Event-Driven Data Product Platform -- Catalog",
    description=(
        "Read-only discovery, audit and standards publication: DCAT 3, Dublin Core, "
        "schema.org, W3C PROV-O and OpenLineage projections of the same records."
    ),
    version="0.2.0",
    lifespan=lifespan,
)
app.include_router(router)
