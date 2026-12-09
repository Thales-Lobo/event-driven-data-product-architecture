"""The platform's JSON Schemas, one per document that crosses a boundary (ADR 0005).

The Pydantic models in ``domain/`` validate at runtime. A schema here is one model's
export, in JSON Schema 2020-12, at the version this module declares for it: a projection,
like every standard in this package, so the models know nothing of it.

Why the version is declared here and not computed: a published version is immutable, so a
model change must be *named* as a new version, as a business rule's formula change must be
(``application/business_rules.py``). ``scripts/export_schemas.py`` writes the files, and
checks in CI that each declared version's file is exactly the model's export.
``docs/SPEC.md`` says which change needs which version.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel

from datamesh.domain.events import BaseDataUpdatedEvent, DataProductRecalculatedEvent
from datamesh.domain.ingestion import IngestionPayload
from datamesh.domain.metadata import BaseDataMetadata, DataProductMetadata

#: The dialect every schema declares in ``$schema``.
DIALECT = "https://json-schema.org/draft/2020-12/schema"
#: Where the repository's files are served from. A schema's ``$id`` is its file's URL here
#: (ADR 0005, decision 4), as the OpenLineage facets' already are (#124).
REPOSITORY_URL = "https://raw.githubusercontent.com/Thales-Lobo/event-driven-data-product-architecture/main"
#: The platform's own schemas: version X.Y.Z of ``Name`` is ``X-Y-Z/Name.json`` here.
DIRECTORY = "docs/schemas/edp"

#: The members of a domain event that its CloudEvent carries as context attributes
#: (``type`` and ``time``), so that the event's ``data`` and its schema leave them out.
EVENT_ATTRIBUTES = ("event_type", "occurred_at")

#: Who reads a schema's documents, which decides what breaks them (``docs/SPEC.md``).
Reader = Literal["closed", "open"]


def schema_id(name: str, version: str) -> str:
    """The ``$id`` of version ``version`` (``X.Y.Z``) of schema ``name``."""
    return f"{REPOSITORY_URL}/{schema_path(name, version)}"


def schema_path(name: str, version: str) -> str:
    """The repository path of version ``version`` of schema ``name``."""
    return f"{DIRECTORY}/{version.replace('.', '-')}/{name}.json"


@dataclass(frozen=True)
class Schema:
    """One published schema: its name, its current version, and the model it exports."""

    name: str
    version: str
    reader: Reader
    model: type[BaseModel]
    description: str
    #: The schema is of the ``data`` of the model's CloudEvent, not of the whole model.
    event_data: bool = False

    @property
    def id(self) -> str:
        return schema_id(self.name, self.version)

    @property
    def path(self) -> str:
        return schema_path(self.name, self.version)

    def export(self) -> dict[str, Any]:
        """The schema document: the model's validation schema, under this name and id."""
        schema = self.model.model_json_schema()
        for annotation in ("title", "description"):
            schema.pop(annotation, None)
        if self.event_data:
            for member in EVENT_ATTRIBUTES:
                del schema["properties"][member]
            schema["required"] = [
                member for member in schema["required"] if member not in EVENT_ATTRIBUTES
            ]
        return {
            "$schema": DIALECT,
            "$id": self.id,
            "title": self.name,
            "description": self.description,
            **schema,
        }


#: Every published schema, by name, at its current version (``docs/SPEC.md``, "What is
#: published"). A new version is declared here, never by editing a published file.
SCHEMAS: dict[str, Schema] = {
    schema.name: schema
    for schema in (
        Schema(
            "IngestionPayload",
            "1.0.0",
            "closed",
            IngestionPayload,
            "One Base Data reading, as a source connector hands it to the ingestion"
            " plane.",
        ),
        Schema(
            "BaseDataMetadata",
            "1.0.0",
            "open",
            BaseDataMetadata,
            "The metadata of one Base Data version, as the ingestion plane stores it.",
        ),
        Schema(
            "DataProductMetadata",
            "1.0.0",
            "open",
            DataProductMetadata,
            "The metadata of one Data Product version, as the control plane stores it.",
        ),
        Schema(
            "BaseDataUpdated",
            "1.0.0",
            "open",
            BaseDataUpdatedEvent,
            "The data of an org.w3id.edp.base_data.updated CloudEvent: the key of the"
            " Base Data version it announces.",
            event_data=True,
        ),
        Schema(
            "DataProductRecalculated",
            "1.0.0",
            "open",
            DataProductRecalculatedEvent,
            "The data of an org.w3id.edp.data_product.recalculated CloudEvent: the key"
            " of the Data Product version it announces.",
            event_data=True,
        ),
    )
}
