"""Each product, in ODPS v1.1.0, its ports naming ODCS contracts (#26; no I/O).

Checked against Bitol's own JSON Schema, pinned in ``tests/unit/bitol_schemas/``, with a
negative control. The rest pins the dependency map: every input port names the contract
of one declared dependency, and the output port the product's own, by the ids the
contracts carry, so a reader can follow a product to what it consumes.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from functools import cache
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft201909Validator

from datamesh.adapters.standards import odcs, odps
from datamesh.domain.metadata import (
    BaseDataMetadata,
    BusinessMetadata,
    GovernanceMetadata,
    OperationalMetadata,
    Provenance,
    TechnicalMetadata,
)

PINNED = Path(__file__).parent / "bitol_schemas"
BASE = "http://catalog.test"
GDP = "monthly_gdp"
I = "base_industrial_production"  # noqa: E741 - the qualification's symbol
S = "base_services_revenue"
BUSINESS = BusinessMetadata(
    domain="macro", description="Monthly GDP.", semantic_tags=["gdp"]
)


def _document(base: str = BASE) -> dict[str, Any]:
    return odps.product(
        base=base,
        product_id=GDP,
        dependencies=[I, S],
        business=BUSINESS,
        owner_domain="economic_indicators",
    )


@cache
def _validator() -> Draft201909Validator:
    schema = json.loads(
        (PINNED / "odps-json-schema-v1.1.0.json").read_text(encoding="utf-8")
    )
    Draft201909Validator.check_schema(schema)
    return Draft201909Validator(
        schema, format_checker=Draft201909Validator.FORMAT_CHECKER
    )


def _errors(document: dict[str, Any]) -> list[str]:
    return [error.message for error in _validator().iter_errors(document)]


def test_every_product_document_is_valid_odps_1_1_0() -> None:
    assert _errors(_document()) == []


@pytest.mark.parametrize(
    ("change", "member"),
    [
        (lambda d: d.pop("id"), "id"),
        (lambda d: d.update(kind="DataContract"), "kind"),
        (lambda d: d["inputPorts"][0].pop("name"), "inputPorts.name"),
        (lambda d: d["outputPorts"][0].update(contract="x"), "outputPorts.contract"),
        # A format, not a structure: it fails only if the checker knows "uri".
        (
            lambda d: d["authoritativeDefinitions"][0].update(url="not a uri"),
            "authoritativeDefinitions.url",
        ),
    ],
)
def test_the_validator_rejects_a_document_that_breaks_the_standard(
    change: Any, member: str
) -> None:
    # The negative control: without it, a schema that checked nothing would pass too.
    document = _document()
    change(document)
    assert _errors(document), member


def test_each_input_port_names_the_contract_of_one_declared_dependency() -> None:
    def contract_id(identifier: str) -> str:
        return str(
            odcs.contract(
                base=BASE,
                identifier=identifier,
                is_product=False,
                metadata=_reading(identifier),
            )["id"]
        )

    ports = {p["name"]: p["contractId"] for p in _document()["inputPorts"]}
    assert ports == {I: contract_id(I), S: contract_id(S)}
    assert {p["version"] for p in _document()["inputPorts"]} == {odcs.CONTRACT_VERSION}


def test_the_output_port_is_governed_by_the_products_own_contract() -> None:
    (port,) = _document()["outputPorts"]
    assert port["name"] == GDP
    assert port["contractId"] == odcs.contract_uri(BASE, GDP, is_product=True)


def test_the_document_links_the_plan_that_runs_and_the_series_it_describes() -> None:
    links = {d["type"]: d["url"] for d in _document()["authoritativeDefinitions"]}
    assert links == {
        "canonicalUrl": f"{BASE}/data-products/{GDP}",
        "transformationImplementation": f"{BASE}/data-products/{GDP}/definition",
    }


def test_no_identifier_changes_with_a_trailing_slash_on_the_base() -> None:
    assert _document(f"{BASE}/") == _document(BASE)
    assert _document()["id"] == f"{BASE}/data-products/{GDP}/odps"


def _reading(identifier: str) -> BaseDataMetadata:
    return BaseDataMetadata(
        technical=TechnicalMetadata(source_system="test"),
        operational=OperationalMetadata(),
        business=BusinessMetadata(domain="d", description="d"),
        governance=GovernanceMetadata(
            owner_domain="o", applicable_laws=["not_applicable"]
        ),
        provenance=Provenance(
            extraction_timestamp=datetime(2026, 1, 1, tzinfo=UTC),
            reference_period="2026-01",
            raw_data_pointer=f"https://example.test/{identifier}",
        ),
    )
