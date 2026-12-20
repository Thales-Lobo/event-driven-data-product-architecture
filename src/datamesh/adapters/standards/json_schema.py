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

import types
from dataclasses import dataclass
from typing import Annotated, Any, Literal, Protocol, Union, get_args, get_origin

from pydantic import BaseModel

from datamesh.adapters.standards.namespaces import EVENT_TYPE_PREFIX
from datamesh.adapters.standards.schema_rules import KEYWORD, stated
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


def named_schema(uri: str) -> tuple[str, int] | None:
    """The schema name and major version an ``$id`` names; None if it names none here."""
    segment, _, file = uri.removeprefix(f"{REPOSITORY_URL}/{DIRECTORY}/").partition("/")
    numbers = segment.split("-")
    if not uri.startswith(f"{REPOSITORY_URL}/{DIRECTORY}/") or len(numbers) != 3:
        return None
    if not (file.endswith(".json") and all(n.isdigit() for n in numbers)):
        return None
    return file.removesuffix(".json"), int(numbers[0])


# --- Open reading (ADR 0005, decision 1; docs/SPEC.md, "Readers") -----------------------
# A reader of what another plane wrote discards the members it does not know, and
# validates the rest with the strict model. The models stay closed (``extra="forbid"``):
# the tolerance is one rule, applied where a document is deserialized.


def known_members(model: type[BaseModel], document: Any) -> Any:
    """``document`` without the members ``model`` does not declare, at any depth."""
    if not isinstance(document, dict):
        return document  # not an object: the strict model will say so
    return {
        name: _known(model.model_fields[name].annotation, value)
        for name, value in document.items()
        if name in model.model_fields
    }


def _known(annotation: Any, value: Any) -> Any:
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        return known_members(annotation, value)
    origin, arguments = get_origin(annotation), get_args(annotation)
    if origin is Annotated:
        return _known(arguments[0], value)
    if origin is list and isinstance(value, list):
        return [_known(arguments[0], item) for item in value]
    if origin in (Union, types.UnionType):
        models = [
            a for a in arguments if isinstance(a, type) and issubclass(a, BaseModel)
        ]
        if len(models) == 1 and isinstance(value, dict):
            return known_members(models[0], value)
    return value


def read_open[M: BaseModel](model: type[M], document: Any) -> M:
    """``document`` as an open reader reads it: unknown members discarded, rest strict."""
    return model.model_validate(known_members(model, document))


class UnknownSchemaError(ValueError):
    """A document whose named schema this reader cannot read: another schema, or another
    major version, in which a member it knows may have changed meaning."""


class StoredRecord(Protocol):
    """A stored Base Data or product version, as far as reading its metadata goes.

    Structural, so this package reads a record without importing the infrastructure
    that persists it.
    """

    @property
    def metadata_schema(self) -> str: ...

    @property
    def asset_metadata(self) -> dict[str, Any]: ...


def read_record[M: BaseModel](model: type[M], record: StoredRecord) -> M:
    """A stored record's metadata, read as an open reader reads it (``docs/SPEC.md``).

    The record names the schema its writer exported (ADR 0005, decision 5). Another
    schema, or another major version of this one, is refused before a member is read,
    since a member this reader knows may mean something else there.
    """
    expected = RECORD_SCHEMAS[model]
    if named_schema(record.metadata_schema) != (expected.name, expected.major):
        msg = (
            f"{record.metadata_schema}: this reader knows major version {expected.major}"
            f" of {expected.name} only"
        )
        raise UnknownSchemaError(msg)
    return read_open(model, record.asset_metadata)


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

    @property
    def major(self) -> int:
        return int(self.version.split(".")[0])

    @property
    def left_out(self) -> tuple[str, ...]:
        """The model's members that the schema does not publish."""
        return EVENT_ATTRIBUTES if self.event_data else ()

    def export(self) -> dict[str, Any]:
        """The schema document: the model's validation schema, under this name and id,
        stating at its root each rule of the model that it cannot express (ADR 0013)."""
        schema = self.model.model_json_schema()
        for annotation in ("title", "description"):
            schema.pop(annotation, None)
        for member in self.left_out:
            del schema["properties"][member]
        if self.left_out:
            schema["required"] = [
                member for member in schema["required"] if member not in self.left_out
            ]
        rules = [rule.entry() for rule in stated(self.model, self.left_out)]
        return {
            "$schema": DIALECT,
            "$id": self.id,
            "title": self.name,
            "description": self.description,
            **({KEYWORD: rules} if rules else {}),
            **schema,
        }


#: Every published schema, by name, at its current version (``docs/SPEC.md``, "What is
#: published"). A new version is declared here, never by editing a published file.
SCHEMAS: dict[str, Schema] = {
    schema.name: schema
    for schema in (
        Schema(
            "IngestionPayload",
            "2.0.0",
            "closed",
            IngestionPayload,
            "One Base Data reading, as a source connector hands it to the ingestion"
            " plane.",
        ),
        Schema(
            "BaseDataMetadata",
            "3.0.0",
            "open",
            BaseDataMetadata,
            "The metadata of one Base Data version, as the ingestion plane stores it.",
        ),
        Schema(
            "DataProductMetadata",
            "5.0.0",
            "open",
            DataProductMetadata,
            "The metadata of one Data Product version, as the control plane stores it.",
        ),
        Schema(
            "BaseDataUpdated",
            "1.0.1",
            "open",
            BaseDataUpdatedEvent,
            f"The data of an {EVENT_TYPE_PREFIX}base_data.updated CloudEvent: the key of"
            " the Base Data version it announces.",
            event_data=True,
        ),
        Schema(
            "DataProductRecalculated",
            "1.0.1",
            "open",
            DataProductRecalculatedEvent,
            f"The data of an {EVENT_TYPE_PREFIX}data_product.recalculated CloudEvent: the"
            " key of the Data Product version it announces.",
            event_data=True,
        ),
    )
}

#: The schema each kind of stored record's metadata is written at, by the model that
#: writes it. A record stores the schema's ``$id``, and ``read_record`` checks it.
RECORD_SCHEMAS: dict[type[BaseModel], Schema] = {
    BaseDataMetadata: SCHEMAS["BaseDataMetadata"],
    DataProductMetadata: SCHEMAS["DataProductMetadata"],
}
