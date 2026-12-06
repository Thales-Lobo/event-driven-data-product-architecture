"""The four-dimensional metadata model: validation is the governance (no I/O)."""

from __future__ import annotations

import inspect
from datetime import UTC, datetime
from types import ModuleType
from typing import Any

import pytest
from pydantic import BaseModel, ValidationError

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
    return {"owner_domain": "economic_indicators", "sensitivity_level": "public"}


def provenance() -> dict[str, Any]:
    return {
        "extraction_timestamp": AT,
        "reference_period": "2026-01",
        "raw_data_pointer": "file:///data/industrial_production.csv",
    }


def lineage_entry() -> dict[str, Any]:
    return {
        "base_data_id": "base_industrial_production",
        "version": 1,
        "timestamp_used": AT,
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
        "composition_lineage": [lineage_entry()],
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


@pytest.mark.parametrize("field", ["base_data_id", "version", "timestamp_used"])
def test_a_lineage_entry_pins_id_version_and_time(field: str) -> None:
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


def test_an_unknown_sensitivity_level_is_rejected() -> None:
    with pytest.raises(ValidationError) as exc:
        GovernanceMetadata.model_validate({**governance(), "sensitivity_level": "secret"})
    assert _error_types(exc) == {"enum"}


def test_defaults_are_conservative() -> None:
    # Undeclared sensitivity is internal (never public) and unchecked quality is pending.
    assert (
        GovernanceMetadata(owner_domain="x").sensitivity_level
        is SensitivityLevel.INTERNAL
    )
    assert OperationalMetadata().quality_status is QualityStatus.PENDING


def test_trigger_fields_are_optional_for_records_written_before_they_existed() -> None:
    parsed = DataProductMetadata.model_validate(product())
    assert (parsed.triggered_by, parsed.triggered_by_version) == (None, None)
