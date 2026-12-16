"""The four-dimensional metadata model: validation is the governance (no I/O)."""

from __future__ import annotations

import inspect
from datetime import UTC, datetime
from types import ModuleType
from typing import Any

import pytest
from pydantic import BaseModel, TypeAdapter, ValidationError

from datamesh.domain import events, ingestion, metadata
from datamesh.domain.metadata import (
    BaseDataMetadata,
    BusinessMetadata,
    CompositionLineageEntry,
    DataProductMetadata,
    GovernanceMetadata,
    OperationalMetadata,
    ProductStatus,
    Provenance,
    QualityStatus,
    ReferencePeriod,
    SensitivityLevel,
    TechnicalMetadata,
)

AT = datetime(2026, 3, 1, 8, 0, tzinfo=UTC)


def technical() -> dict[str, Any]:
    return {"source_system": "FIESP_Inbound_API", "storage_format": "csv"}


def operational() -> dict[str, Any]:
    return {"update_frequency": "monthly", "data_quality_score": 99.0}


def business() -> dict[str, Any]:
    return {"domain": "industry", "description": "Monthly industrial production index."}


def governance() -> dict[str, Any]:
    return {
        "owner_domain": "economic_indicators",
        "sensitivity_level": "public",
        "applicable_laws": ["not_applicable"],
    }


def provenance() -> dict[str, Any]:
    return {
        "extraction_timestamp": AT,
        "reference_period": "2026-01",
        "raw_data_pointer": "file:///data/industrial_production.csv",
    }


def lineage_entry(
    period: str = "2026-01", laws: list[str] | None = None
) -> dict[str, Any]:
    return {
        "base_data_id": "base_industrial_production",
        "reference_period": period,
        "version": 1,
        "timestamp_used": AT,
        "applicable_laws": laws or ["not_applicable"],
    }


def base_data() -> dict[str, Any]:
    return {
        "technical": technical(),
        "operational": operational(),
        "business": business(),
        "governance": governance(),
        "provenance": provenance(),
    }


def product() -> dict[str, Any]:
    return {
        "technical": technical(),
        "operational": operational(),
        "business": business(),
        "governance": governance(),
        "reference_period": "2026-01",
        "composition_lineage": [lineage_entry()],
        "laws_not_inherited": [],
        "rule_id": "calc_gdp_weighted_avg",
        "rule_version": "v2.1",
    }


def _error_types(exc: pytest.ExceptionInfo[ValidationError]) -> set[str]:
    return {error["type"] for error in exc.value.errors()}


VALID: list[tuple[type[BaseModel], dict[str, Any]]] = [
    (TechnicalMetadata, technical()),
    (OperationalMetadata, operational()),
    (BusinessMetadata, business()),
    (GovernanceMetadata, governance()),
    (Provenance, provenance()),
    (CompositionLineageEntry, lineage_entry()),
    (BaseDataMetadata, base_data()),
    (DataProductMetadata, product()),
]


@pytest.mark.parametrize(
    ("model", "payload"), VALID, ids=lambda v: getattr(v, "__name__", "")
)
def test_every_block_accepts_its_valid_payload(
    model: type[BaseModel], payload: dict[str, Any]
) -> None:
    assert model.model_validate(payload).model_dump(exclude_unset=True) == payload


@pytest.mark.parametrize(
    ("model", "payload"), VALID, ids=lambda v: getattr(v, "__name__", "")
)
def test_every_block_rejects_an_unknown_key(
    model: type[BaseModel], payload: dict[str, Any]
) -> None:
    with pytest.raises(ValidationError) as exc:
        model.model_validate({**payload, "undeclared": "x"})
    assert _error_types(exc) == {"extra_forbidden"}


def test_an_unknown_key_nested_in_a_dimension_is_rejected() -> None:
    payload = base_data()
    payload["governance"]["retention_days"] = 30
    with pytest.raises(ValidationError) as exc:
        BaseDataMetadata.model_validate(payload)
    assert exc.value.errors()[0]["loc"] == ("governance", "retention_days")


@pytest.mark.parametrize(
    "module", [metadata, events, ingestion], ids=lambda m: m.__name__
)
def test_every_domain_model_forbids_extra_keys(module: ModuleType) -> None:
    # Structural guard: a model added later cannot silently opt out of extra="forbid".
    models = [
        cls
        for _, cls in inspect.getmembers(module, inspect.isclass)
        if issubclass(cls, BaseModel) and cls.__module__ == module.__name__
    ]
    assert models
    assert {cls.__name__: cls.model_config.get("extra") for cls in models} == {
        cls.__name__: "forbid" for cls in models
    }


def test_a_product_without_lineage_cannot_exist() -> None:
    with pytest.raises(ValidationError) as exc:
        DataProductMetadata.model_validate({**product(), "composition_lineage": []})
    assert _error_types(exc) == {"too_short"}


def test_a_product_must_declare_its_lineage() -> None:
    payload = product()
    del payload["composition_lineage"]
    with pytest.raises(ValidationError) as exc:
        DataProductMetadata.model_validate(payload)
    assert _error_types(exc) == {"missing"}


@pytest.mark.parametrize(
    "field",
    ["base_data_id", "reference_period", "version", "timestamp_used", "applicable_laws"],
)
def test_a_lineage_entry_pins_its_input_the_time_and_the_inputs_laws(field: str) -> None:
    payload = lineage_entry()
    del payload[field]
    with pytest.raises(ValidationError) as exc:
        CompositionLineageEntry.model_validate(payload)
    assert exc.value.errors()[0]["loc"] == (field,)


@pytest.mark.parametrize("score", [0.0, 100.0])
def test_quality_score_accepts_its_bounds(score: float) -> None:
    assert OperationalMetadata(data_quality_score=score).data_quality_score == score


@pytest.mark.parametrize(
    ("score", "error"), [(-0.1, "greater_than_equal"), (100.1, "less_than_equal")]
)
def test_quality_score_rejects_values_outside_0_to_100(score: float, error: str) -> None:
    with pytest.raises(ValidationError) as exc:
        OperationalMetadata(data_quality_score=score)
    assert _error_types(exc) == {error}


def test_enum_vocabularies_are_closed() -> None:
    assert [level.value for level in SensitivityLevel] == [
        "public",
        "internal",
        "restricted",
    ]
    assert [status.value for status in QualityStatus] == [
        "pending",
        "validated",
        "failed",
    ]
    assert [status.value for status in ProductStatus] == [
        "stable",
        "stale",
        "recalculating",
    ]


def test_an_update_frequency_outside_the_closed_set_is_rejected() -> None:
    with pytest.raises(ValidationError) as exc:
        OperationalMetadata.model_validate(
            {**operational(), "update_frequency": "hourly"}
        )
    assert _error_types(exc) == {"literal_error"}


def test_a_reading_must_declare_its_update_frequency() -> None:
    reading = {
        "base_data_id": "base_x",
        "value": 1.0,
        "reference_period": "2026-01",
        "raw_data_pointer": "file:///x",
        "technical": technical(),
        "business": business(),
        "governance": governance(),
    }
    with pytest.raises(ValidationError) as exc:
        ingestion.IngestionPayload.model_validate(reading)
    assert _error_types(exc) == {"missing"}
    declared = ingestion.IngestionPayload.model_validate(
        {**reading, "update_frequency": "weekly"}
    )
    assert declared.update_frequency == "weekly"


def test_an_unknown_sensitivity_level_is_rejected() -> None:
    with pytest.raises(ValidationError) as exc:
        GovernanceMetadata.model_validate({**governance(), "sensitivity_level": "secret"})
    assert _error_types(exc) == {"enum"}


def test_defaults_are_conservative() -> None:
    # Undeclared sensitivity is internal (never public) and unchecked quality is pending.
    assert (
        GovernanceMetadata(
            owner_domain="x", applicable_laws=["not_applicable"]
        ).sensitivity_level
        is SensitivityLevel.INTERNAL
    )
    assert OperationalMetadata().quality_status is QualityStatus.PENDING


def test_trigger_fields_are_optional_for_records_written_before_they_existed() -> None:
    parsed = DataProductMetadata.model_validate(product())
    assert (parsed.triggered_by, parsed.triggered_by_version) == (None, None)


@pytest.mark.parametrize("period", ["2026-01", "2026-12", "1999-10"])
def test_a_reference_period_is_a_month(period: str) -> None:
    assert TypeAdapter(ReferencePeriod).validate_python(period) == period


@pytest.mark.parametrize(
    "period",
    [
        "2026-1",  # alignment is by equality: one spelling per month
        "2026-00",
        "2026-13",
        "2026-01-31",  # a day is not a month (ADR 0003, decision 6)
        "2026-Q1",
        "2026/01",
        "26-01",
        " 2026-01",
        "\uff12\uff10\uff12\uff16-01",  # full-width digits are not ASCII digits
        "",
    ],
)
def test_anything_but_yyyy_mm_is_rejected(period: str) -> None:
    with pytest.raises(ValidationError) as exc:
        TypeAdapter(ReferencePeriod).validate_python(period)
    assert _error_types(exc) == {"string_pattern_mismatch"}


@pytest.mark.parametrize(
    "module", [metadata, events, ingestion], ids=lambda m: m.__name__
)
def test_every_reference_period_in_the_domain_is_validated(module: ModuleType) -> None:
    # Structural guard: a model that adds a period cannot accept an unaligned spelling.
    pattern = TypeAdapter(ReferencePeriod).json_schema()["pattern"]
    models = [
        cls
        for _, cls in inspect.getmembers(module, inspect.isclass)
        if issubclass(cls, BaseModel)
        and cls.__module__ == module.__name__
        and "reference_period" in cls.model_fields
    ]
    assert models
    assert {
        cls.__name__: cls.model_json_schema()["properties"]["reference_period"].get(
            "pattern"
        )
        for cls in models
    } == {cls.__name__: pattern for cls in models}


def test_a_product_names_its_period() -> None:
    payload = product()
    del payload["reference_period"]
    with pytest.raises(ValidationError) as exc:
        DataProductMetadata.model_validate(payload)
    assert _error_types(exc) == {"missing"}


def test_a_product_cannot_be_computed_from_another_periods_input() -> None:
    payload = product()
    payload["composition_lineage"] = [lineage_entry(), lineage_entry("2026-02")]
    with pytest.raises(ValidationError) as exc:
        DataProductMetadata.model_validate(payload)
    assert _error_types(exc) == {"value_error"}
    assert "2026-02 v1 does not refer to the product's period 2026-01" in str(exc.value)


@pytest.mark.parametrize(
    ("laws", "error"),
    [
        pytest.param(["LGPD_compliant"], "literal_error", id="unknown"),
        pytest.param([], "too_short", id="empty"),
        pytest.param(["not_applicable", "lgpd"], "value_error", id="none-with-a-law"),
        pytest.param(["lgpd", "lgpd"], "value_error", id="repeated"),
    ],
)
def test_the_laws_a_version_declares_come_from_the_scheme_once_each(
    laws: list[str], error: str
) -> None:
    # ADR 0010: a tag names a law that applies, from a closed set, and "none" excludes
    # every law; the listing's LGPD_compliant, an attestation, is not a code.
    with pytest.raises(ValidationError) as exc:
        GovernanceMetadata.model_validate({**governance(), "applicable_laws": laws})
    assert _error_types(exc) == {error}


def test_a_version_that_declares_no_laws_at_all_is_rejected() -> None:
    # Absence is declared (not_applicable), never inferred from a missing member (R9).
    undeclared = {k: v for k, v in governance().items() if k != "applicable_laws"}
    with pytest.raises(ValidationError) as exc:
        GovernanceMetadata.model_validate(undeclared)
    assert _error_types(exc) == {"missing"}


@pytest.mark.parametrize("laws", [["lgpd"], ["not_applicable"]])
def test_a_law_or_the_declaration_that_none_applies_is_accepted(laws: list[str]) -> None:
    declared = GovernanceMetadata.model_validate(
        {**governance(), "applicable_laws": laws}
    )
    assert declared.applicable_laws == laws


LGPD_STOPS = {"law": "lgpd", "reason": "No person can be identified from the output."}


def product_under(
    laws: list[str], *, inputs: list[list[str]], not_inherited: list[dict[str, str]]
) -> dict[str, Any]:
    return {
        **product(),
        "governance": {**governance(), "applicable_laws": laws},
        "composition_lineage": [lineage_entry(laws=of_input) for of_input in inputs],
        "laws_not_inherited": not_inherited,
    }


@pytest.mark.parametrize(
    ("laws", "inputs", "not_inherited", "problem"),
    [
        pytest.param(
            ["not_applicable"],
            [["not_applicable"], ["lgpd"]],
            [],
            "the inputs are under",
            id="dropped-without-a-reason",
        ),
        pytest.param(
            ["not_applicable"],
            [["not_applicable"]],
            [LGPD_STOPS],
            "which no input carries",
            id="a-reason-for-a-law-no-input-carries",
        ),
        pytest.param(
            ["lgpd"],
            [["lgpd"]],
            [LGPD_STOPS],
            "still declares",
            id="declared-and-dropped",
        ),
        pytest.param(
            ["not_applicable"],
            [["lgpd"]],
            [LGPD_STOPS, LGPD_STOPS],
            "more than once",
            id="two-reasons-for-one-law",
        ),
        pytest.param(
            ["not_applicable"],
            [["lgpd"]],
            [{**LGPD_STOPS, "reason": "  "}],
            "string_pattern_mismatch",
            id="a-blank-reason",
        ),
        pytest.param(
            ["not_applicable"],
            [["not_applicable"]],
            [{**LGPD_STOPS, "law": "not_applicable"}],
            "literal_error",
            id="a-break-for-no-law",
        ),
    ],
)
def test_a_product_cannot_lose_a_law_without_saying_why(
    laws: list[str],
    inputs: list[list[str]],
    not_inherited: list[dict[str, str]],
    problem: str,
) -> None:
    # ADR 0011, decision 5: the laws the inputs carry and the version does not are exactly
    # those it gives a reason for.
    with pytest.raises(ValidationError, match=problem):
        DataProductMetadata.model_validate(
            product_under(laws, inputs=inputs, not_inherited=not_inherited)
        )


@pytest.mark.parametrize(
    ("laws", "inputs", "not_inherited"),
    [
        pytest.param(["lgpd"], [["not_applicable"], ["lgpd"]], [], id="inherited"),
        pytest.param(["not_applicable"], [["lgpd"]], [LGPD_STOPS], id="explained"),
        pytest.param(["lgpd"], [["not_applicable"]], [], id="added-by-the-product"),
    ],
)
def test_a_product_inherits_explains_or_adds_a_law(
    laws: list[str], inputs: list[list[str]], not_inherited: list[dict[str, str]]
) -> None:
    document = product_under(laws, inputs=inputs, not_inherited=not_inherited)
    DataProductMetadata.model_validate(document)


def test_a_product_that_drops_no_law_must_still_say_so() -> None:
    undeclared = {k: v for k, v in product().items() if k != "laws_not_inherited"}
    with pytest.raises(ValidationError) as exc:
        DataProductMetadata.model_validate(undeclared)
    assert _error_types(exc) == {"missing"}
