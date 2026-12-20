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
from enum import StrEnum
from typing import Annotated, Any, Literal, Self, get_args

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from datamesh.domain.scalars import Integer, Timestamp, not_text_or_boolean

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


#: The laws the platform knows (ADR 0010). A closed set, so an unknown law is rejected
#: here instead of published as a term nobody defined; the standards projection maps each
#: to the law's identifier.
Law = Literal["lgpd"]

#: What a version can declare: the laws that apply to it, or ``not_applicable``, that none
#: does. Absence is stated, never inferred from an empty list.
ApplicableLaw = Literal[Law, "not_applicable"]

#: ``not_applicable`` excludes any law, in the published schema too: JSON Schema can say
#: it, so the contract states the same rule the validator runs (F-003).
_NONE_EXCLUDES_LAWS: dict[str, Any] = {
    "uniqueItems": True,
    "if": {"contains": {"const": "not_applicable"}},
    "then": {"maxItems": 1},
}


def _declared_once(laws: list[ApplicableLaw]) -> list[ApplicableLaw]:
    if len(set(laws)) != len(laws):
        msg = f"applicable_laws repeats a law: {laws}"
        raise ValueError(msg)
    if "not_applicable" in laws and len(laws) > 1:
        msg = f"not_applicable excludes every law: {laws}"
        raise ValueError(msg)
    return laws


#: The laws of one version, as that version declares them and as a product's lineage
#: repeats them: at least one code, each once, ``not_applicable`` alone.
ApplicableLaws = Annotated[
    list[ApplicableLaw],
    AfterValidator(_declared_once),
    Field(min_length=1, json_schema_extra=_NONE_EXCLUDES_LAWS),
]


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
    last_refresh: Timestamp | None = None
    data_quality_score: (
        Annotated[float, Field(ge=0, le=100), BeforeValidator(not_text_or_boolean)] | None
    ) = None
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
    applicable_laws: ApplicableLaws = Field(
        description=(
            "The laws that apply to the version, never a claim that they are met."
            " not_applicable declares that none does."
        ),
    )


class Provenance(BaseModel):
    """Immutable pointer to raw origin -- the foundation of Traceability (TR)."""

    model_config = ConfigDict(extra="forbid")

    extraction_timestamp: Timestamp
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

    ``applicable_laws`` repeats what the pinned version declared. That version never
    changes, so the copy cannot go stale, and it lets one document show which input
    brought a law to the product (ADR 0011).
    """

    model_config = ConfigDict(extra="forbid")

    base_data_id: str
    reference_period: ReferencePeriod
    version: Integer
    timestamp_used: Timestamp
    applicable_laws: ApplicableLaws = Field(
        description="The laws that the pinned input version declares."
    )


class LawNotInherited(BaseModel):
    """A law that an input carries and the product does not, and why (ADR 0011).

    The reason is the domain's claim about the output, for instance that no person can be
    identified from it. The platform checks that it is given, never that it is true. Who
    makes it is the version's ``owner_domain``.
    """

    model_config = ConfigDict(extra="forbid")

    law: Law
    # A pattern rather than stripping, because the published schema can state a pattern.
    reason: str = Field(pattern=r"\S", description="Why the law stops at this product.")


def require_aligned(
    reference_period: str, lineage: Sequence[CompositionLineageEntry]
) -> None:
    """Every entry of a product's composition lineage refers to the product's own
    reference period.

    A value computed from January industrial production and February services revenue
    is not a GDP figure for either month (ADR 0003). Enforcing alignment in the model
    makes such a value impossible to persist or announce, whatever the caller does. The
    first paragraph is the rule's statement wherever it is published.
    """
    for entry in lineage:
        if entry.reference_period != reference_period:
            msg = (
                f"composition_lineage entry {entry.base_data_id} "
                f"{entry.reference_period} v{entry.version} does not refer to the "
                f"product's period {reference_period}"
            )
            raise ValueError(msg)


def laws_carried(lineage: Sequence[CompositionLineageEntry]) -> set[ApplicableLaw]:
    """Every law that at least one of the inputs is under."""
    carried = {law for entry in lineage for law in entry.applicable_laws}
    return carried - {"not_applicable"}


def require_explained(
    applicable: Sequence[ApplicableLaw],
    lineage: Sequence[CompositionLineageEntry],
    not_inherited: Sequence[LawNotInherited],
) -> None:
    """Reject laws that do not follow from the inputs' (ADR 0011, decision 5).

    The laws the inputs carry and the version does not are exactly those it gives a reason
    for. So a law cannot be lost by leaving it out, and a reason cannot be given for a law
    that was never there or that still applies.
    """
    dropped = laws_carried(lineage) - set(applicable)
    explained = [item.law for item in not_inherited]
    if unexplained := dropped - set(explained):
        msg = (
            f"the inputs are under {sorted(unexplained)}, and the product neither"
            " declares it nor says in laws_not_inherited why it does not apply"
        )
        raise ValueError(msg)
    if unneeded := set(explained) - dropped:
        msg = (
            f"laws_not_inherited explains {sorted(unneeded)}, which no input carries or"
            " the product still declares"
        )
        raise ValueError(msg)
    if len(explained) != len(dropped):
        msg = f"laws_not_inherited explains a law more than once: {explained}"
        raise ValueError(msg)


def compose_laws(
    added: Sequence[ApplicableLaw],
    lineage: Sequence[CompositionLineageEntry],
    breaks: Sequence[LawNotInherited],
) -> tuple[list[ApplicableLaw], list[LawNotInherited]]:
    """A product version's laws, and the inherited ones it drops (ADR 0011, decision 7).

    It is under every law an input carries and every law its definition adds, except those
    its definition breaks. Derived rather than declared: a definition that forgets a law
    inherits it, instead of being refused at an event that would then block its partition.
    A break for a law that no input carries took no effect and is not recorded.
    """
    carried = laws_carried(lineage)
    applying = (carried - {item.law for item in breaks}) | set(added)
    laws: list[ApplicableLaw] = [law for law in get_args(Law) if law in applying]
    return laws or ["not_applicable"], [item for item in breaks if item.law in carried]


def require_breakable(
    added: Sequence[ApplicableLaw], breaks: Sequence[LawNotInherited]
) -> None:
    """Reject a definition that adds and breaks one law, or breaks it twice.

    Checked when the definition is registered: whether a break is needed depends on the
    inputs' versions, but these contradictions do not.
    """
    laws = [item.law for item in breaks]
    if contradicted := set(laws) & set(added):
        msg = f"the definition both adds and breaks {sorted(contradicted)}"
        raise ValueError(msg)
    if len(set(laws)) != len(laws):
        msg = f"the definition breaks a law more than once: {laws}"
        raise ValueError(msg)


def _inherited_or_explained(law: str) -> dict[str, Any]:
    """``require_explained`` for one law, in JSON Schema.

    JSON Schema cannot relate two values of a document in general (F-003). It can here,
    because the laws are few and known: one clause per law, written by this function.
    """

    def laws_contain(code: str) -> dict[str, Any]:
        return {"properties": {"applicable_laws": {"contains": {"const": code}}}}

    explained = {"properties": {"law": {"const": law}}}
    return {
        "if": {
            "properties": {
                "composition_lineage": {"contains": laws_contain(law)},
                "governance": {"not": laws_contain(law)},
            }
        },
        "then": {
            "properties": {
                "laws_not_inherited": {"contains": explained, "maxContains": 1}
            }
        },
        "else": {"properties": {"laws_not_inherited": {"not": {"contains": explained}}}},
    }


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

    A law that an input carries applies to the product too, unless ``laws_not_inherited``
    says why it does not (ADR 0011).
    """

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "allOf": [_inherited_or_explained(law) for law in get_args(Law)]
        },
    )

    technical: TechnicalMetadata
    operational: OperationalMetadata
    business: BusinessMetadata
    governance: GovernanceMetadata
    # Absent from the qualification's Listing 4.2; ADR 0003 adds it, because a product
    # value is an observation of one period, exactly like the inputs it is computed from.
    reference_period: ReferencePeriod
    composition_lineage: list[CompositionLineageEntry] = Field(min_length=1)
    # Required even when empty, as "no law applies" is: a product that drops nothing says
    # so, and a reader never has to guess whether the question was asked.
    laws_not_inherited: list[LawNotInherited] = Field(
        description="The laws that an input carries and this version does not, and why."
    )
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
    triggered_by_version: Integer | None = Field(
        default=None, description="Exact version of the triggering base data."
    )

    @model_validator(mode="after")
    def _lineage_is_aligned(self) -> Self:
        require_aligned(self.reference_period, self.composition_lineage)
        return self

    @model_validator(mode="after")
    def _laws_follow_from_the_inputs(self) -> Self:
        require_explained(
            self.governance.applicable_laws,
            self.composition_lineage,
            self.laws_not_inherited,
        )
        return self
