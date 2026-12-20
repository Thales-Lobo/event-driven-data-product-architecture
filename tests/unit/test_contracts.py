"""Each asset's data contract, in ODCS v3.2.0 (#26, ADR 0007, decision 4; no I/O).

Checked against Bitol's own JSON Schema, pinned in ``tests/unit/bitol_schemas/`` by
``scripts/pin_bitol_schemas.py``, so the expected answer does not come from this project.
A negative control shows that the validator rejects a contract that breaks the standard,
so a pass is not vacuous. The rest pins what the mapping promises: a version keyed by its
period and its revision, usage stated once (in DCAT), and a contract that does not change
when its asset gets a new version.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, datetime
from functools import cache
from pathlib import Path
from typing import Any, get_args

import pytest
from jsonschema import Draft201909Validator

from datamesh.adapters.standards import dcat, odcs
from datamesh.adapters.standards.namespaces import EU_FREQUENCY, LGPD
from datamesh.domain.metadata import (
    BaseDataMetadata,
    BusinessMetadata,
    CompositionLineageEntry,
    DataProductMetadata,
    GovernanceMetadata,
    LawNotInherited,
    OperationalMetadata,
    Provenance,
    TechnicalMetadata,
    UpdateFrequency,
)

PINNED = Path(__file__).parent / "bitol_schemas"
ODCS_SCHEMA = "odcs-json-schema-v3.2.0-20261029.json"
BASE = "http://catalog.test"
AT = datetime(2026, 3, 1, 8, 0, tzinfo=UTC)
I = "base_industrial_production"  # noqa: E741 - the qualification's symbol
GDP = "monthly_gdp"


def _base_data(period: str, frequency: UpdateFrequency = "monthly") -> BaseDataMetadata:
    return BaseDataMetadata(
        technical=TechnicalMetadata(source_system="FIESP_Inbound_API"),
        operational=OperationalMetadata(update_frequency=frequency),
        business=BusinessMetadata(
            domain="industry",
            description="Industrial production.",
            semantic_tags=["industry", "production"],
        ),
        governance=GovernanceMetadata(
            owner_domain="economic_indicators", applicable_laws=["not_applicable"]
        ),
        provenance=Provenance(
            extraction_timestamp=AT,
            reference_period=period,
            raw_data_pointer=f"https://mock-api.local/fiesp/industrial/{period}",
        ),
    )


def _product(period: str) -> DataProductMetadata:
    return DataProductMetadata(
        technical=TechnicalMetadata(source_system="internal_orchestrator"),
        operational=OperationalMetadata(),
        business=BusinessMetadata(domain="macro", description="Monthly GDP."),
        governance=GovernanceMetadata(
            owner_domain="economic_indicators", applicable_laws=["not_applicable"]
        ),
        reference_period=period,
        composition_lineage=[
            CompositionLineageEntry(
                base_data_id=I,
                reference_period=period,
                version=1,
                timestamp_used=AT,
                applicable_laws=["lgpd"],
            )
        ],
        laws_not_inherited=[
            LawNotInherited(law="lgpd", reason="No person can be identified.")
        ],
        rule_id="calc_gdp_weighted_avg",
        rule_version="v2.1",
    )


def _contracts() -> dict[str, dict[str, Any]]:
    return {
        "base data": odcs.contract(
            base=BASE, identifier=I, is_product=False, metadata=_base_data("2026-01")
        ),
        "product": odcs.contract(
            base=BASE, identifier=GDP, is_product=True, metadata=_product("2026-01")
        ),
    }


@cache
def _validator() -> Draft201909Validator:
    schema = json.loads((PINNED / ODCS_SCHEMA).read_text(encoding="utf-8"))
    Draft201909Validator.check_schema(schema)
    return Draft201909Validator(
        schema, format_checker=Draft201909Validator.FORMAT_CHECKER
    )


def _errors(document: dict[str, Any]) -> list[str]:
    return [error.message for error in _validator().iter_errors(document)]


def test_the_pinned_schemas_are_the_bytes_that_were_read() -> None:
    for line in (PINNED / "PINNED.txt").read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            continue
        name, _url, digest = line.split()
        assert hashlib.sha256((PINNED / name).read_bytes()).hexdigest() == digest, name


def _formats(node: Any) -> set[str]:
    """Every ``format`` a schema asks a validator to check, at any depth."""
    if isinstance(node, dict):
        found = {node["format"]} if isinstance(node.get("format"), str) else set()
        return found.union(*(_formats(value) for value in node.values()))
    if isinstance(node, list):
        return set().union(*(_formats(item) for item in node))
    return set()


@pytest.mark.parametrize("name", sorted(p.name for p in PINNED.glob("*.json")))
def test_the_format_checker_checks_every_format_a_pinned_schema_uses(name: str) -> None:
    # jsonschema passes a format it has no checker for, and its checkers for "uri" and
    # "date-time" come from optional packages. Without them, these tests asked for both
    # checks and got neither, silently.
    schema = json.loads((PINNED / name).read_text(encoding="utf-8"))
    assert _formats(schema) <= set(Draft201909Validator.FORMAT_CHECKER.checkers)


def test_every_contract_is_valid_odcs_3_2_0() -> None:
    assert {kind: _errors(c) for kind, c in _contracts().items()} == {
        "base data": [],
        "product": [],
    }


@pytest.mark.parametrize(
    ("change", "member"),
    [
        (lambda c: c.pop("id"), "id"),
        (lambda c: c.update(apiVersion="v9.9.9"), "apiVersion"),
        (
            lambda c: c["schema"][0]["properties"][1].update(logicalType="int"),
            "logicalType",
        ),
        (lambda c: c["team"].update(owner="economic_indicators"), "owner"),
    ],
)
def test_the_validator_rejects_a_contract_that_breaks_the_standard(
    change: Any, member: str
) -> None:
    # The negative control: without it, a schema that checked nothing would pass too.
    contract = _contracts()["base data"]
    change(contract)
    errors = _errors(contract)
    assert errors, member


def test_a_contract_keys_a_version_by_its_period_and_its_revision() -> None:
    (obj,) = _contracts()["product"]["schema"]
    keys = {
        p["name"]: p["primaryKeyPosition"]
        for p in obj["properties"]
        if p.get("primaryKey")
    }
    assert keys == {"reference_period": 1, "version": 2}
    # The promised format is the domain's own: a month, never a day or a free string.
    pattern = next(p for p in obj["properties"] if p["name"] == "reference_period")[
        "logicalTypeOptions"
    ]["pattern"]
    assert re.fullmatch(pattern, "2026-01")
    assert not re.fullmatch(pattern, "2026-13")
    assert not re.fullmatch(pattern, "2026-01-31")


def test_usage_is_stated_once_in_the_dcat_description_the_contract_names() -> None:
    contract = _contracts()["product"]
    series = dcat.dataset_series(
        base=BASE, identifier=GDP, is_product=True, description="d", versions=[]
    )
    (canonical,) = contract["authoritativeDefinitions"]
    assert canonical == {
        "type": "canonicalUrl",
        "url": series["@id"],
        "description": canonical["description"],
    }
    # The laws and the access rights are DCAT's to state, per version, and not repeated.
    assert LGPD not in json.dumps(contract)
    assert "restricted_internal" not in json.dumps(contract)


@pytest.mark.parametrize("frequency", get_args(UpdateFrequency))
def test_the_frequency_is_the_eu_concept_dcat_publishes(
    frequency: UpdateFrequency,
) -> None:
    contract = odcs.contract(
        base=BASE,
        identifier=I,
        is_product=False,
        metadata=_base_data("2026-01", frequency),
    )
    (sla,) = contract["slaProperties"]
    assert sla["property"] == "frequency"
    assert sla["value"].startswith(EU_FREQUENCY)
    assert _errors(contract) == []


def test_a_contract_does_not_change_when_its_asset_gets_a_new_version() -> None:
    # The contract's version is the version of the promise: a new period or revision of
    # the asset leaves it as it was.
    january, february = (
        odcs.contract(base=BASE, identifier=I, is_product=False, metadata=_base_data(p))
        for p in ("2026-01", "2026-02")
    )
    assert january == february
    assert january["version"] == odcs.CONTRACT_VERSION


def test_the_contract_id_is_where_the_catalog_serves_it_whatever_the_base() -> None:
    for base in (BASE, f"{BASE}/"):
        assert (
            odcs.contract_uri(base, I, is_product=False) == f"{BASE}/base-data/{I}/odcs"
        )
        assert (
            odcs.contract_uri(base, GDP, is_product=True)
            == f"{BASE}/data-products/{GDP}/odcs"
        )
