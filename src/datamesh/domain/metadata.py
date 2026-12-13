"""Four-dimensional active-metadata model (the "connective tissue").

The dissertation categorizes metadata into four dimensions -- technical,
operational, business, and governance -- plus provenance/lineage. We model each
dimension as an isolated, strictly-validated Pydantic block (``extra="forbid"``)
so that malformed or unexpected fields are rejected *before* the record ever
reaches Postgres or the message broker. This is the computational enforcement
the paper argues cannot rely on "organizational discipline" alone.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from enum import StrEnum
from typing import Annotated, Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

#: The period an observation refers to (ADR 0003, decision 6): a month, ``YYYY-MM``.
#: It is the case study's frequency, ISO 8601, and a valid SDMX ``TIME_PERIOD``.
#: Products align their inputs by *equality* of this string, so one spelling per
#: month is enforced here rather than normalized later: ``2026-1`` or ``2026-01-31``
#: would otherwise be a different period.
ReferencePeriod = Annotated[str, StringConstraints(pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$")]

#: How often a producer publishes a new reading, declared by the producer (Listing 4.1).
#: A closed set, so an unknown value is rejected here instead of published as a term
#: nobody defined. ``on_demand`` is the absence of a schedule; the others name a
#: periodicity that an established vocabulary also has, which the standards projection
#: maps them to.
UpdateFrequency = Literal[
    "on_demand",
    "continuous",
    "daily",
    "weekly",
    "monthly",
    "quarterly",
    "annual",
    "irregular",
]


#: The laws a version can declare as applying to it (ADR 0010). A closed set, so an
#: unknown law is rejected here instead of published as a term nobody defined; the
#: standards projection maps each to the law's identifier. ``not_applicable`` declares
#: that none applies: absence is stated, never inferred from an empty list.
ApplicableLaw = Literal["lgpd", "not_applicable"]

#: ``not_applicable`` excludes any law, in the published schema too: JSON Schema can say
#: it, so the contract states the same rule the validator runs (F-003).
_NONE_EXCLUDES_LAWS: dict[str, Any] = {
    "uniqueItems": True,
    "if": {"contains": {"const": "not_applicable"}},
    "then": {"maxItems": 1},
}


class SensitivityLevel(StrEnum):
    """Governance sensitivity, driving API gateway routing/restriction."""

    PUBLIC = "public"
    INTERNAL = "internal"
    RESTRICTED = "restricted"


class QualityStatus(StrEnum):
    """Operational health signal exposed to downstream consumers."""

    PENDING = "pending"
    VALIDATED = "validated"
    FAILED = "failed"


class ProductStatus(StrEnum):
    """Lifecycle status of a computed data product version."""

    STABLE = "stable"
    STALE = "stale"
    RECALCULATING = "recalculating"


class TechnicalMetadata(BaseModel):
    """Schema/storage details that make an asset machine-readable."""

    model_config = ConfigDict(extra="forbid")

    source_system: str = Field(description="External system that produced the asset.")
    storage_format: str = Field(default="json")
    compression: str | None = None
    schema_version: str = Field(default="1.0.0")


class OperationalMetadata(BaseModel):
    """Freshness and observability metrics."""

    model_config = ConfigDict(extra="forbid")

    update_frequency: UpdateFrequency = "on_demand"
    last_refresh: datetime | None = None
    data_quality_score: float | None = Field(default=None, ge=0, le=100)
    quality_status: QualityStatus = QualityStatus.PENDING


class BusinessMetadata(BaseModel):
    """Contextual/semantic information bridging data and its real-world meaning."""

    model_config = ConfigDict(extra="forbid")

    domain: str
    description: str
    semantic_tags: list[str] = Field(default_factory=list)


class GovernanceMetadata(BaseModel):
    """Access control, ownership, and the laws that apply.

    ``applicable_laws`` is the qualification's ``compliance_tags`` (Listing 4.2), renamed
    for what it asserts: which laws bind the version, never that they are met (ADR 0010).
    The platform can validate and act on applicability; it could not verify compliance.
    """

    model_config = ConfigDict(extra="forbid")

    owner_domain: str
    sensitivity_level: SensitivityLevel = SensitivityLevel.INTERNAL
    access_control: str = "restricted_internal"
    applicable_laws: list[ApplicableLaw] = Field(
        min_length=1,
        description=(
            "The laws that apply to the version, never a claim that they are met."
            " not_applicable declares that none does."
        ),
        json_schema_extra=_NONE_EXCLUDES_LAWS,
    )

    @model_validator(mode="after")
    def _laws_are_declared_once(self) -> Self:
        laws = self.applicable_laws
        if len(set(laws)) != len(laws):
            msg = f"applicable_laws repeats a law: {laws}"
            raise ValueError(msg)
        if "not_applicable" in laws and len(laws) > 1:
            msg = f"not_applicable excludes every law: {laws}"
            raise ValueError(msg)
        return self


class Provenance(BaseModel):
    """Immutable pointer to raw origin -- the foundation of Traceability (TR)."""

    model_config = ConfigDict(extra="forbid")

    extraction_timestamp: datetime
    reference_period: ReferencePeriod
    raw_data_pointer: str = Field(
        description="Immutable pointer to the exact raw file/record ingested."
    )


class CompositionLineageEntry(BaseModel):
    """A single upstream dependency actually consumed by a product version.

    Captures not merely *which* base data was used, but the exact version -- the
    ``(reference_period, version)`` pair that identifies it (ADR 0003) -- and
    ``timestamp_used``. This is what enables re-runability: an auditor can prove
    why an indicator held value X at moment Y even after sources were revised.
    """

    model_config = ConfigDict(extra="forbid")

    base_data_id: str
    reference_period: ReferencePeriod
    version: int
    timestamp_used: datetime


def require_aligned(
    reference_period: str, lineage: Sequence[CompositionLineageEntry]
) -> None:
    """Reject lineage whose inputs refer to a period other than the product's.

    A value computed from January industrial production and February services revenue
    is not a GDP figure for either month (ADR 0003). Enforcing alignment in the model
    makes such a value impossible to persist or announce, whatever the caller does.
    """
    for entry in lineage:
        if entry.reference_period != reference_period:
            msg = (
                f"composition_lineage entry {entry.base_data_id} "
                f"{entry.reference_period} v{entry.version} does not refer to the "
                f"product's period {reference_period}"
            )
            raise ValueError(msg)


class BaseDataMetadata(BaseModel):
    """Full 4-dimensional metadata envelope for a Base Data asset.

    ``provenance`` + ``technical.source_system`` are mandatory, structurally
    guaranteeing that every Base Data record tracks its external source of origin.
    """

    model_config = ConfigDict(extra="forbid")

    technical: TechnicalMetadata
    operational: OperationalMetadata
    business: BusinessMetadata
    governance: GovernanceMetadata
    provenance: Provenance


class DataProductMetadata(BaseModel):
    """Full 4-dimensional metadata envelope for a Data Product.

    ``composition_lineage`` is enforced with ``min_length=1``: a product cannot
    be persisted without declaring at least one upstream dependency, making the
    lineage a hard structural invariant rather than optional documentation.
    Every entry must refer to the product's own ``reference_period``.
    """

    model_config = ConfigDict(extra="forbid")

    technical: TechnicalMetadata
    operational: OperationalMetadata
    business: BusinessMetadata
    governance: GovernanceMetadata
    # Absent from the qualification's Listing 4.2; ADR 0003 adds it, because a product
    # value is an observation of one period, exactly like the inputs it is computed from.
    reference_period: ReferencePeriod
    composition_lineage: list[CompositionLineageEntry] = Field(min_length=1)
    rule_id: str
    rule_version: str = "v1.0"
    # *Why* this version exists: the control-plane event that started the run.
    # Recorded because provenance is incomplete without it -- lineage says what a
    # value was computed from, the trigger says what caused it to be computed at
    # all, which is the distinguishing property of a reactive (vs scheduled)
    # architecture. Maps to ``prov:wasStartedBy``. Optional so records written
    # before this field existed still validate under ``extra="forbid"``.
    triggered_by: str | None = Field(
        default=None, description="base_data_id whose update started this recalculation."
    )
    triggered_by_version: int | None = Field(
        default=None, description="Exact version of the triggering base data."
    )

    @model_validator(mode="after")
    def _lineage_is_aligned(self) -> Self:
        require_aligned(self.reference_period, self.composition_lineage)
        return self
