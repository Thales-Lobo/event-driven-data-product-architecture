"""Persistence models: relational tables + JSONB active metadata.

Design rationale (mirroring the dissertation's storage discussion):
* The *shape* of an asset (ids, versions, numeric value) lives in typed columns
  so we get referential integrity and fast versioned queries.
* The rich, evolving 4-dimensional metadata lives in a ``JSONB`` column so the
  schema can evolve per-domain without DDL migrations -- Postgres gives us a
  single, consolidated, queryable metadata catalog.

We deliberately separate a static ``DataProductDefinition`` (the subscription:
which base data ids and rule compose a product) from the versioned
``DataProductRecord`` (each computed output). The orchestrator reads definitions
to know *what* to recompute; records store *what was computed and from what*.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Column, DateTime, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel


def _utcnow() -> datetime:
    """Timezone-aware UTC timestamp (avoids naive-datetime ambiguity)."""
    return datetime.now(UTC)


class BaseDataRecord(SQLModel, table=True):
    """An immutable, versioned Base Data reading.

    Identified by ``(base_data_id, reference_period, version)`` (ADR 0003): ``version``
    counts the revisions of one period, so a corrected January figure is "January,
    revision 2" rather than the next number of a series-wide sequence.
    """

    __tablename__ = "base_data"
    __table_args__ = (
        UniqueConstraint(
            "base_data_id",
            "reference_period",
            "version",
            name="uq_base_data_period_version",
        ),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    base_data_id: str = Field(index=True)
    reference_period: str
    version: int = Field(default=1, index=True)
    value: float
    # 4-dimensional BaseDataMetadata serialized as JSONB.
    asset_metadata: dict[str, Any] = Field(sa_column=Column(JSONB, nullable=False))
    # The $id of the JSON Schema the metadata was written at (ADR 0005, decision 5). A
    # reader refuses a schema or a major version it does not read before reading a member,
    # since a member it knows may mean something else there.
    metadata_schema: str = Field(sa_column=Column(Text, nullable=False))
    created_at: datetime = Field(
        sa_column=Column(DateTime(timezone=True), nullable=False, default=_utcnow)
    )


class DataProductDefinition(SQLModel, table=True):
    """Static declaration of a product: its dependencies and business rule.

    ``dependencies`` (a JSONB list of base_data_ids) is the subscription the
    orchestrator matches against when a ``base_data.updated`` event arrives.
    """

    __tablename__ = "data_product_definition"

    product_id: str = Field(primary_key=True)
    rule_id: str
    rule_version: str = Field(default="v1.0")
    dependencies: list[str] = Field(sa_column=Column(JSONB, nullable=False))
    business_metadata: dict[str, Any] = Field(sa_column=Column(JSONB, nullable=False))
    # Its ``applicable_laws`` are the laws the product adds to those of its inputs, which
    # it inherits (ADR 0011).
    governance_metadata: dict[str, Any] = Field(sa_column=Column(JSONB, nullable=False))
    # The inherited laws that stop at this product, each with its reason. They belong to
    # the definition because it fixes both the inputs and the rule version, and whether an
    # output is still under a law depends on the two together.
    laws_not_inherited: list[dict[str, Any]] = Field(
        sa_column=Column(JSONB, nullable=False)
    )


class DataProductRecord(SQLModel, table=True):
    """An immutable, versioned computed Data Product output.

    Identified by ``(product_id, reference_period, version)`` (ADR 0003), like the
    Base Data it is computed from: ``version`` counts the revisions of one period.
    """

    __tablename__ = "data_product"
    __table_args__ = (
        UniqueConstraint(
            "product_id",
            "reference_period",
            "version",
            name="uq_data_product_period_version",
        ),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    product_id: str = Field(index=True)
    # The period every input of this version refers to (ADR 0003). A column, not only
    # metadata, because it is part of the key and the catalog selects by it.
    reference_period: str = Field(index=True)
    version: int = Field(default=1, index=True)
    value: float
    # Full DataProductMetadata (including composition_lineage) as JSONB.
    asset_metadata: dict[str, Any] = Field(sa_column=Column(JSONB, nullable=False))
    # The $id of the JSON Schema the metadata was written at (ADR 0005, decision 5). A
    # reader refuses a schema or a major version it does not read before reading a member,
    # since a member it knows may mean something else there.
    metadata_schema: str = Field(sa_column=Column(Text, nullable=False))
    created_at: datetime = Field(
        sa_column=Column(DateTime(timezone=True), nullable=False, default=_utcnow)
    )
